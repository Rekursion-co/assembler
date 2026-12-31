"""Builds parts from boxes and round bars, moving groups, screws and axes, and writes them as tables for the checks.

World of the factory in mm: x along the aisle, y into the aisle, z up. A part is a list of shapes and a list of cuts.
Every part belongs to a group. A group stands still or hangs on an axis, which hangs on another group.
"""

import csv
import io
import math
import pathlib
import sys

HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(HOME.parent / 'src'))
import ownheads  # noqa: E402  the sizes of our own fans and exhaust filters
# g/cm³
DENSITY = {
    'EN AW-6082': 2.70, 'S275': 7.85, 'C45': 7.85, 'Cf53': 7.85, 'brass': 8.5, 'copper': 8.9, 'PETG': 1.27, 'POM-C': 1.41,
    'GPO-3': 1.85, 'EN AW-5754': 2.67, 'glass wool': 0.12, 'polycarbonate': 1.2, 'PTFE': 2.2, 'bronze': 8.8,
    'spring steel': 7.9,
}  # fmt: skip


def table(path):
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


# sizes of our own motors from their drawings: src/ownmotors.py writes this table
FRONT = {r['motor']: r for r in table('made/front.csv')}
PUMP = [(v, w) for v in (-15.5, 15.5) for w in (-25.5, -5.5)]  # the four threads M4 below our own pump, src/ownheads.py
SHAFT = 20.0  # mm that a stage takes of the shaft of its motor, a longer one meets the ball screw in the coupling
AIR = {r['cabinet']: r for r in table('inputs/cabinet_air.csv')}  # which cabinet has which fan of our own, and where
# openings for our own fans and exhaust filters: half the opening, places of the four holes. src/ownheads.py has them, src/headfit.py compares
OPENING = {'M36C': (62, 62, 66, 66), 'V120': (62.5, 62.5, 66, 66), 'M36D': (44, 73, 40, 92), 'M36D wall fan': (44, 55, 44, 78), 'M36D wall outlet': (44, 70, 44, 78)}
BOARD = 17.0, 5.45  # half width of the drive board on the back of an M36, and how much of the length of the motor it is, with the air below it


def cabinet_air(cabinet):
    """Which own fan and filter a cabinet has and where: [(kind, x, y)], first the fan, seen from outside, from the lower left corner of its door or lid."""
    r = AIR[cabinet]
    return [(r[k] or r['fan'], float(r[f'{k}_x']), float(r[f'{k}_y'])) for k in ('fan', 'filter')]


def corners(kind):
    """The four threads in the front of one of our own motors, from its shaft."""
    a = float(FRONT[kind]['half_pitch'])
    return [(a, 0), (-a, 0), (0, a), (0, -a)] if 'axes' in FRONT[kind]['holes'] else [(u, w) for u in (-a, a) for w in (-a, a)]


def write(path, rows, head=None):
    f = io.StringIO()
    w = csv.DictWriter(f, head or list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    to, new = HOME / path, f.getvalue().encode('utf8')
    to.parent.mkdir(exist_ok=True)
    if not to.exists() or to.read_bytes() != new:  # a table that is the same stays untouched, another check may be reading it
        to.write_bytes(new)


def box(x0, x1, y0, y1, z0, z1):
    return ('box', min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1), 0, 0)


def rim(place, out, inn, a, b):
    """A frame as four boxes. out, inn: half width and half height outside and inside, a to b: along w."""
    (u, v), (x, y) = out, inn
    return [place.box(*sorted((i * x, i * u)), -v, v, a, b) for i in (-1, 1)] + [place.box(-x, x, *sorted((j * y, j * v)), a, b) for j in (-1, 1)]


def rod(axis, a, b, r, start, end, inner=0):
    """Round bar or tube along x, y or z. a, b: the two other coordinates of its middle, in the order x, y, z."""
    start, end = min(start, end), max(start, end)
    p = {'x': (start, a, b, end, a, b), 'y': (a, start, b, a, end, b), 'z': (a, b, start, a, b, end)}[axis]
    return ('rod', *p, r, inner)


def edges(s):
    """Lowest and highest corner of a shape."""
    lo, hi = list(s[1:4]), list(s[4:7])
    if s[0] == 'rod':
        along = max(range(3), key=lambda i: hi[i] - lo[i])
        for i in range(3):
            if i != along:
                lo[i], hi[i] = lo[i] - s[7], hi[i] + s[7]
    return lo, hi


def volume(s, lo=None, hi=None):
    a, b = list(s[1:4]), list(s[4:7])
    if lo:  # a cut may be longer than its part
        a, b = [max(p, q) for p, q in zip(a, lo)], [min(p, q) for p, q in zip(b, hi)]
    d = [max(q - p, 0) for p, q in zip(a, b)]
    if s[0] == 'box':
        return d[0] * d[1] * d[2]
    k = max(range(3), key=lambda i: abs(s[4 + i] - s[1 + i]))
    i, j = (q for q in range(3) if q != k)
    if lo and any(
        s[1 + q] - s[7] < lo[q] - 1e-6 or s[1 + q] + s[7] > hi[q] + 1e-6 for q in (i, j)
    ):  # part of the circle lies outside
        return d[k] * (inside(s[7], s[1 + i], s[1 + j], lo[i], hi[i], lo[j], hi[j]) - inside(s[8], s[1 + i], s[1 + j], lo[i], hi[i], lo[j], hi[j]))  # fmt: skip
    return math.pi * (s[7] ** 2 - s[8] ** 2) * max(d)


def inside(r, x, y, x0, x1, y0, y1, n=400):
    """Area of a circle that lies in a rectangle, in n strips."""
    a, b = max(x0, x - r), min(x1, x + r)
    if r <= 0 or b <= a:
        return 0.0
    w, area = (b - a) / n, 0.0
    for k in range(n):
        h = math.sqrt(max(r * r - (a + (k + 0.5) * w - x) ** 2, 0))
        area += w * max(min(y1, y + h) - max(y0, y - h), 0)
    return area


def raster(long, pitch, apart, edge=5.0):
    """Places of the rail screws along a rail. The maker drills a hole every `pitch` mm, and the rail is cut so that both ends are alike.
    Only so many holes are used that no two screws stand more than `apart` mm from each other."""
    n = int((long - 2 * edge) // pitch)
    first = (long - n * pitch) / 2
    m = max(1, math.ceil(n / max(1, apart // pitch) - 1e-9))
    return [first + pitch * k for k in sorted({round(i * n / m) for i in range(m + 1)})]


def block(c, name, group, x, y, z, long, wide, high, item, along, up, rail):
    """Rail block. x, y, z: middle of its lower side. along: axis of travel, up: axis that points away from the rail, with its sign."""
    i, k, s = 'xyz'.index(along), 'xyz'.index(up[1]), 1 if up[0] == '+' else -1
    j = 3 - i - k
    lo, hi = [0.0] * 3, [0.0] * 3
    at = (x, y, z)
    lo[i], hi[i] = at[i] - long / 2, at[i] + long / 2
    lo[j], hi[j] = at[j] - wide / 2, at[j] + wide / 2
    lo[k], hi[k] = sorted((at[k], at[k] + s * high))
    r = 10.2 if 'HGH20' in item else 7.7
    cl, ch = list(lo), list(hi)
    cl[i], ch[i] = lo[i] - 1, hi[i] + 1
    cl[j], ch[j] = at[j] - r, at[j] + r
    free = 12.3 if 'HGH20' in item else 12.8  # from the seat of the block to the top of the rail
    cl[k], ch[k] = sorted((at[k] + s * free, at[k] + s * (high + 1)))
    return c.buy(name, group, box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), item, cut=[box(cl[0], ch[0], cl[1], ch[1], cl[2], ch[2])])  # fmt: skip


class Place:
    """Turns a drawing with its own directions u, v, w into the world. Example: Place((0, 0, 0), '+z', '+x', '+y')."""

    def __init__(self, at, u, v, w):
        self.at, self.to = at, [('xyz'.index(d[1]), 1 if d[0] == '+' else -1) for d in (u, v, w)]

    def point(self, u, v, w):
        p = list(self.at)
        for value, (i, sign) in zip((u, v, w), self.to):
            p[i] += sign * value
        return p

    def way(self, name):
        i, sign = self.to['uvw'.index(name)]
        return [sign if k == i else 0 for k in range(3)]

    def box(self, u0, u1, v0, v1, w0, w1):
        p, q = self.point(u0, v0, w0), self.point(u1, v1, w1)
        return box(p[0], q[0], p[1], q[1], p[2], q[2])

    def rod(self, axis, a, b, r, start, end, inner=0):
        others = [n for n in 'uvw' if n != axis]
        ends = []
        for t in (start, end):
            c = {axis: t, others[0]: a, others[1]: b}
            ends.append(self.point(c['u'], c['v'], c['w']))
        lo, hi = [min(p) for p in zip(*ends)], [max(p) for p in zip(*ends)]
        return ('rod', *lo, *hi, r, inner)


def hatch_lock(c, name, place, group, plate, wall, material, hatch, moving, far, bar, shelf=None):
    """Lock of a hatch that swings, with its key. The price of the lock stands with the hatch.

    place: u along the lock from its cable end to its head, v out of its mouth towards the key, w away from its plate. far: v of the face that carries
    the key. bar: (name, shapes, long) of the part that takes the threads of the key. hatch: the part between key and bar, or nothing.
    shelf: shapes of a plate of its own, 0.5 mm under the lock, welded to the first one. Then loose spacers lie between lock and shelf: cheaper than an angle cut out of a block.
    A hatch turns, so it needs the radius actuator ACR-1. The straight ACS-1 is made for 800 mm and more. The maker's drawing of the ACR-1 has not been
    seen: its body here is the room that it may take."""
    b, r, key, high = place.box, place.rod, 183.7, 26.5
    body = [b(0, 161.6, -21, 21, 9, 44), b(14, 134, -21, 21, 0, 9), b(161.6, 192, -15, 15, 10.6, 44)]
    mouth = b(key - 3.4, key + 3.4, -14, 16, high - 5.2, high + 5.2)
    lock = c.add(name, group, body, 'buy', 'guard lock body', cut=[mouth], kg=0.484, note='SLC-F-024-11/11-R4, in the price of the hatch. A spring locks it, 24 V open it')  # fmt: skip
    pads = [b(u - 5, u + 5, -21, 21, -0.5 if shelf else -0.1, 9) for u in (5.4, 149.4)]
    q = c.add(f'{name} plate', group, plate if shelf else [*pads, *plate], 'sheet' if shelf else 'mill', material, note='' if shelf else 'one piece or welded from three')  # fmt: skip
    c.hold(q, wall, 'welded')
    if shelf:
        s = c.add(f'{name} shelf', group, shelf, 'sheet', material)
        c.hold(s, q, 'welded')
    for u, pad in zip((5.4, 149.4), pads):
        under = [c.add(f'{name} spacer', group, pad, 'mill', material), s] if shelf else [q]
        for v in (-15, 15):
            c.screw('M5', 55 if shelf else 45, place.point(u, v, 44), [-n for n in place.way('w')], [lock, *under])
    title, shapes, long = bar
    pins = [high - 8.5, high + 8.5]
    holes = [r('v', key, w, 1.5, far - 7, far + (11.1 if hatch else 5.1)) for w in pins]
    k = c.add(title, moving, shapes, 'mill', 'EN AW-6082', cut=holes)
    if hatch:
        c.names[hatch]['cut'] += [r('v', key, w, 1.5, far - 7, far + 6.1) for w in pins]
    e = c.buy(f'{name} key', moving, [b(key - 3, key + 3, -11.4, far - 6, high - 4.85, high + 4.85), b(key - 10, key + 10, far - 6, far, high - 20, high + 20)],
              'radius actuator', cut=holes, note='ACR-1. Take the places of its screws from the part itself. The screws get heads that only turn one way, the holes for the pins are drilled when it is set')  # fmt: skip
    for w in (high - 15, high + 15):
        c.screw('M4', long, place.point(key, far - 6, w), place.way('v'), [e, *([hatch] if hatch else []), k])
    for w in pins:
        t = 11 if hatch else 5
        i = c.buy(f'{name} key pin', moving, r('v', key, w, 1.5, far - 5, far + t), f'dowel pin 3x{t + 5}')
        c.hold(i, k, 'pressed in')
    return lock, k


SEAT = 'its shoulder pushes the bearing against the step in the block'
PLAY = SEAT + '. Push this block outwards with about 50 N while its screws are tightened, then no play is left'
ENDS = (
    'both ends turned to our drawing'  # the standard ends of the makers are 54 mm long, and there is room for 11 to 33
)
FOAM = 25.0  # a strip of foam is 25 mm high and 20 mm deep


def cable_entry(c, wall, place, wide, layers, thick, through=()):
    """Opening for the cables that come into a cell from outside, with strips of soft foam between two bars. The cables lie between the strips.

    place: the middle of the opening on that face of the wall where the bars stand, u along the bars, v up, w away from the wall. thick: of the wall.
    through: (part, from, to) of other sheets with the same opening, measured along w. The strips fill the opening without cables. With them
    they are pressed together by up to a third. The upper bar comes off, so plugs up to the size of the opening go through.
    """
    h = layers * FOAM / 2
    for n, a, b in ((wall, -thick - 1, 1), *through):
        c.names[n]['cut'].append(place.box(-wide / 2, wide / 2, -h, h, a, b))
    bars = []
    for s in (-1, 1):
        v = sorted((s * h, s * (h + 10)))
        q = c.add('Cable bar', 'base', place.box(-wide / 2 - 4, wide / 2 + 4, *v, 0, 20), 'bar', 'EN AW-6082', note='The upper one comes off: lay the cables between the strips of foam, then screw it on again')  # fmt: skip
        for u in (-wide / 2 + 3, wide / 2 - 3):
            c.screw('M3', 10, place.point(u, s * (h + 5), -thick), place.way('w'), [wall, q])
        bars.append(q)
    under = bars[0]
    for i in range(layers):
        f = c.buy('Cable foam', 'base', place.box(-wide / 2, wide / 2, i * FOAM - h, (i + 1) * FOAM - h, 0, 20), 'foam strip 25x20')  # fmt: skip
        c.hold(f, under, 'clamped between the two bars')
        under = f
    return bars


class Cell:
    def __init__(self):
        self.parts, self.screws, self.held, self.axes, self.names = [], [], [], [], {}
        self.fronts = {}  # own motors: along which axis, where their front face lies, and how deep a screw may go into it
        self.prices = {r['item']: r for r in table('inputs/prices.csv')}

    def add(self, name, group, shapes, make, material, cut=(), item='', kg=None, note=''):
        """make: mill, bar, sheet, print, laser (cut by the cell itself) or buy. item: line of inputs/prices.csv."""
        assert isinstance(group, str), f'{name}: group {group}'  # a loop variable took the name of the group once
        n = sum(1 for p in self.parts if p['base'] == name) + 1
        full = name if n == 1 else f'{name} {n}'
        shapes = [shapes] if isinstance(shapes[0], str) else list(shapes)
        cut = [cut] if cut and isinstance(cut[0], str) else list(cut)
        lo = [min(edges(s)[0][i] for s in shapes) for i in range(3)]
        hi = [max(edges(s)[1][i] for s in shapes) for i in range(3)]
        if kg is None:
            v = sum(volume(s) for s in shapes) - sum(volume(s, lo, hi) for s in cut)
            kg = max(v, 0) * DENSITY[material] * 1e-6
        self.parts.append(
            dict(
                name=full,
                base=name,
                group=group,
                shapes=shapes,
                cut=cut,
                make=make,
                material=material,
                item=item,
                kg=kg,
                note=note,
                lo=lo,
                hi=hi,
            )
        )
        self.names[full] = self.parts[-1]
        return full

    def buy(self, name, group, shapes, item, cut=(), kg=None, note=''):
        r = self.prices[item]
        return self.add(name, group, shapes, 'buy', r['item'], cut, item, float(r['kg']) if kg is None else kg, note)

    def motor(self, name, group, kind, axis, mid, face, out, shaft=None, item='', note='', hole=()):
        """One of our own motors as it is drawn in Motors/made. mid: its shaft in the two other directions. face: where its front lies.
        out: +1 or -1, the way its shaft points. shaft: mm that are left of it where the place is too short, 0 if it ends in a gearbox.
        hole: room for a shaft that is a part of its own, because it turns in the check of the moves."""
        r, k = FRONT[kind], 'xyz'.index(axis)
        half, full, end = float(r['wide']) / 2, float(r['shaft_out']), BOARD[1] if kind == 'M36' else 0.0
        back = face - out * (float(r['long']) - end)  # the length in the table counts the drive board
        shaft = full if shaft is None else shaft
        assert shaft <= full, f'{name}: the shaft of an {kind} is {full:g} mm long'

        def body(h, a, b):
            lo, hi = [m - h for m in mid], [m + h for m in mid]
            lo.insert(k, min(a, b))
            hi.insert(k, max(a, b))
            return box(*(v for q in zip(lo, hi) for v in q))

        S = [body(half, back, face)]
        if kind == 'M36':
            S.append(body(BOARD[0], back - out * end, back))
        if shaft:
            S.append(rod(axis, *mid, float(r['shaft']) / 2, *sorted((face, face + out * shaft))))
        cut = f'its shaft cut to {shaft:g} mm' if 0 < shaft < full else ''
        self.fronts[name] = k, face, float(r['screw_in'])
        return self.buy(name, group, S, item or kind, cut=hole, note='. '.join(t for t in (cut, note) if t))

    def pump(self, name, group, at, along, up, inlet=True, note=''):
        """Our own pump M36A, motor and head as one unit, sizes from src/ownheads.py. at: middle of the shaft at the front face of the motor.
        along: from there to the back of the motor. up: from the shaft to the cover with the two ports. The four rubber washers of 3 mm below it, and
        25 mm of hose straight before each port, belong to its shape: so nothing else can stand there. Returns its number and its place in the world."""
        i, k = 'xyz'.index(along[1]), 'xyz'.index(up[1])
        j = 3 - i - k
        turn = 1 if (i, k, j) in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1
        turn *= (1 if along[0] == '+' else -1) * (1 if up[0] == '+' else -1)
        p = Place(at, up, ('+' if turn > 0 else '-') + 'xyz'[j], along)
        r = FRONT['M36']
        half, long = float(r['wide']) / 2, float(r['long']) - BOARD[1]
        S = [p.box(-20, 47.5, -20, 20, -30.5, 0), p.box(18.6, 47.5, -20, 20, 0, 9.5), p.box(-half, half, -half, half, 0, long), p.box(-BOARD[0], BOARD[0], -BOARD[0], BOARD[0], long, long + BOARD[1])]
        S += [p.rod('u', v, w, 2.75, 47.5, 51) for v in (-16.5, 16.5) for w in (-27, 6)] + [p.rod('u', v, w, 6, -23, -20) for v, w in PUMP]
        S += [p.rod('w', 40.9, 4, 4.5, 9.5, 34.5)] + ([p.rod('w', 40.9, -2, 4.5, -55.5, -30.5)] if inlet else [])
        return self.buy(name, group, S, 'M36A', note=note), p

    def opening(self, part, kind, axis, mid, start, thick, hole=2.25):
        """Opening and four holes in a sheet for one of our own fans or filters. mid: its middle in the two other directions. start: a face of the sheet, thick: how thick it is, with its sign."""
        u, w, x, y = OPENING[kind]
        a, b = mid
        q, ends = self.names[part], sorted((start - thick, start + 2 * thick))
        for low, high in ownheads.slots(kind) if kind in ownheads.GRILLE else [(-w, w)]:
            q['cut'].append(box(*ends, a - u, a + u, b + low, b + high) if axis == 'x' else box(a - u, a + u, *ends, b + low, b + high))
            q['kg'] -= 2 * u * (high - low) * abs(thick) * DENSITY[q['material']] * 1e-6
        q['cut'] += [rod(axis, a + i, b + j, hole, *ends) for i in (-x, x) for j in (-y, y)]

    def cabinet_fan(self, group, cabinet, sheet, kind, place, what='fan', inside=True):
        """One of our own fans or exhaust filters where it stands in the door, lid or end wall of a cabinet, sizes from src/ownheads.py. sheet: the part with its opening.
        place: its origin is the middle of the opening on the outer face of that sheet, u across, v up, w into the cabinet. The grille outside is one part, with its mat and the
        heads of its screws. Its slats are drawn as one block, no finger gets between them. What stands inside is the other one, unless the cabinet is a bought one that is drawn as a block. Screws and nuts are in the parts list of the fan."""
        q, own = ownheads.GRILLE[kind], f'Motors/made/{kind}.pdf'
        w, h = (v / 2 + 0.5 + ownheads.WALL for v in q['mat'][:2])
        x, y = q['holes']
        s = [place.box(-w, w, -h, h, -q['mat'][2] - ownheads.SLAT['deep'], 0)]
        s += [place.box(-q['flange'][0], q['flange'][0], -q['flange'][1], q['flange'][1], -ownheads.RIM, 0)]
        s += [place.rod('w', i, j, 3.5, -ownheads.RIM - 4, -ownheads.RIM) for i in (-x, x) for j in (-y, y)]
        clear = ownheads.slats(kind)[3]
        g = self.buy(f'Cabinet {what} grille', group, s, f'grille of the {kind}', note=f'part of the {kind}: grille and filter mat. {clear:.1f} mm are free between two of its slats, and each one covers the gap of the next')
        self.hold(g, sheet, f'its own four screws, see {own}')
        R, motor = ownheads.FAN[kind]['round'] / 2 if kind in ownheads.FAN else 0, FRONT['M36']
        half, long = float(motor['wide']) / 2, float(motor['long'])

        def drive(face):
            """Motor with its board, and the wheel. face: w of the front of the motor."""
            f = ownheads.FAN[kind]
            return [place.box(-half, half, -half, half, face, face + long), place.box(-BOARD[0], BOARD[0], -BOARD[0], BOARD[0], face + long, face + long + BOARD[1]), place.rod('w', 0, 0, R, face + f['z'], face + f['z'] + f['deep'])]

        if kind == 'M36C' and inside:  # the frame lies on the door
            t, face = q['thick'], 28.0
            s = [*rim(place, (74, 74), (R + 1.5, R + 1.5), t, t + 4), place.rod('w', 0, 0, R + 4.5, t, face, R + 1.5)]
            s += [place.box(-58, 58, -5, 5, face - 4, face), place.box(-5, 5, -58, 58, face - 4, face), *drive(face)]
            i = self.buy(f'Cabinet {what}', group, s, kind, note='our own fan as one unit: frame, wheel and motor with its board')
            self.hold(i, sheet, f'its own four screws, see {own}')
        elif kind == 'M36D':  # a box between the door of the cell and the cabinet, with the fan in the lower one
            c, t = ownheads.CHANNEL, 2.4
            a = q['thick'] + c['soft']
            b, X, Y = a + c['long'], c['wide'], c['high']
            s = rim(place, (X, Y), (X - t, Y - t), a, b)
            s += [place.box(*sorted((i * 38, i * (X - t))), *sorted((j * 72, j * (Y - t))), b - 13, b) for i in (-1, 1) for j in (-1, 1)]
            if what == 'fan':
                face = b - 10
                s += [*rim(place, (X - t, Y - t), (R + 1.5, R + 1.5), face - 25, face - 22.6), place.rod('w', 0, 0, R + 3.9, face - 25, face, R + 1.5)]
                s += [place.box(-47, 47, -7, 7, face - 4, face), place.box(-5, 5, -47, 47, face - 4, face), *drive(face)]
            i = self.buy(f'Cabinet {what}', group, s, kind if what == 'fan' else f'outlet of the {kind}', note=f'part of the {kind}: printed box between the cabinet and the door, ' + ('with the fan' if what == 'fan' else 'the way out for the air') + '. Foam of 3 mm on the door closes its edge')
            self.hold(i, cabinet, f'its own four screws from the inside of the cabinet, see {own}')

    def pump_screws(self, pump, place, under, long, thick, sink=0.0):
        """Four M4 from below through the part under a pump and its rubber washers. thick: of that part. The brass inserts in the pump are 8 deep."""
        assert 6 <= long - (thick - sink) - 3 <= 7.5, f'{long} mm are not right for {thick} mm'
        for v, w in PUMP:
            self.screw('M4', long, place.point(-23 - thick, v, w), place.way('u'), [under, pump], sink=sink)

    def screw(self, size, long, at, way, parts, sink=0.0):
        """at: where the head sits before it is sunk. way: direction of the screw. parts: in the order that it meets them."""
        if parts[-1] in self.fronts:  # a longer one runs into the winding of the motor
            k, face, most = self.fronts[parts[-1]]
            deep = long + sink - abs(face - at[k])
            assert deep <= most + 0.05, f'{parts[-1]}: a screw {size}x{long} goes {deep:.1f} mm into it, {most:g} are allowed'
        self.screws.append(
            dict(size=size, long=long, at=[round(float(v), 3) for v in at], way=way, parts=parts, sink=sink)
        )

    def hold(self, part, by, how):
        """Held without a screw: pressed, clamped, glued, hung in."""
        self.held.append(dict(part=part, by=by, how=how))

    def through(self, part, size, axis, pts, start, end, head=None):
        """Holes of a part for screws into something that is no part of the cell: a panel of the shelf or the floor. pts: middle of each hole in the two
        other directions. head: from and to of the pocket for the head."""
        free, pocket = {'M4': (2.25, 4.0), 'M5': (2.75, 5.0), 'M6': (3.3, 5.5), 'M8': (4.5, 7.5)}[size]
        for a, b in pts:
            self.names[part]['cut'].append(rod(axis, a, b, free, start, end))
            if head:
                self.names[part]['cut'].append(rod(axis, a, b, pocket, *head))

    def rivets(self, name, group, first, second, axis, pts, at, way, grip):
        """A row of blind rivets 3.2 as one part, 6 long up to a grip of 3.5 mm, 8 long above. at: the outer face of the first sheet, where the heads lie. way: +1 or -1, from there through both sheets.
        grip: thickness of the two together."""
        shapes, long = [], 6 if grip <= 3.5 else 8
        for a, b in pts:
            to = lambda t: at + way * t  # noqa: E731
            shapes += [
                rod(axis, a, b, 3.2, to(-1), to(0)),
                rod(axis, a, b, 1.6, to(0), to(grip)),
                rod(axis, a, b, 2.4, to(grip), to(grip + 3)),
            ]
            for p in (first, second):
                self.names[p]['cut'].append(rod(axis, a, b, 1.65, to(-0.5), to(grip + 0.5)))
        r = self.prices[f'blind rivet 3.2x{long}']
        n = self.add(
            name,
            group,
            shapes,
            'buy',
            r['item'],
            item=r['item'],
            kg=float(r['kg']) * len(pts),
            note=f'{len(pts)} pieces',
        )
        self.names[n]['pieces'] = len(pts)
        self.hold(n, first, 'closed in its holes')
        self.hold(first, second, f'{len(pts)} blind rivets 3.2 x {long}')
        return n

    def wheel(self, name, group, x, z, y, radial=False):
        """Printed wheel of an M36F round the axis y, y: its lowest place, the side where the air comes in. Each blade is a row of bars that grow
        into each other: what is drawn is what the printer gets.
        Axial: seven twisted blades of 108 mm, for much air and little pressure. radial: six blades that lean back, between a disc and a ring,
        for a hose and a filter. The sums of the radial one stand in verify/src/models/fast.rs, duty gauge."""
        S, bar = [rod('y', x, z, 17, y, y + 12, 2.5)], 1.2
        if radial:
            S = [rod('y', x, z, 54, y, y + 2, 26), rod('y', x, z, 54, y + 12, y + 14.5, 2.5), rod('y', x, z, 9, y + 4, y + 12, 2.5)]
        for k in range(6 if radial else 7):
            a = 2 * math.pi * k / (6 if radial else 7)
            if radial:  # from a radius of 27 to 52.5, at every place 45 degrees behind the radius
                for i in range(16):
                    r = 27 + 1.7 * i
                    t = a - math.log(r / 27)
                    S.append(rod('y', x + r * math.cos(t), z + r * math.sin(t), bar, y + 1, y + 13))
                continue
            u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
            for i in range(16):  # chord of 15 mm at 40 degrees on the hub, 26 mm at 22 degrees at the tip
                f = i / 15 - 0.5
                p = [(r, f * c * math.cos(math.radians(b)), f * c * math.sin(math.radians(b))) for r, c, b in ((15, 15, 40), (52.6, 26, 22))]
                S.append(('rod', *(v for r, t, h in p for v in (x + u[0] * r + w[0] * t, y + 6 + h, z + u[1] * r + w[1] * t)), bar, 0))
        how = 'its open ring towards the filter. The outer end of a blade is the last to come' if radial else 'the board of the motor says which way it turns'
        return self.add(name, group, S, 'print', 'PETG', kg=0.058 if radial else 0.029, note=f'100 % filled, {"disc side down" if radial else "lying flat, supported from below"}. Balance it on two edges. It goes on after the screws of the motor, {how}')  # fmt: skip

    def shroud(self, group, behind, fan, x, y, z, screws, high=60, how=None, radial=False):
        """Printed holder of a fan M36F in front of a radiator or a filter, with a bar across it that carries the motor, 26 mm from y. y: the face it
        lies on, x and z: the middle of the wheel. screws: from there to each of its four screws M3. high: from there to its upper edge. how: None if
        they turn into threads of the part behind it. radial: the air leaves the wheel at its rim, so two posts take the place of the ring. The heads of the screws of the motor stand 1 mm behind the wheel."""
        ring = lambda r, a, b, inner=0: rod('y', x, z, r, y + a, y + b, inner)  # noqa: E731
        bar = [box(x - 58, x + 58, y + 22, y + 26, z - 5, z + 5), ring(18, 22, 26)]
        if radial:  # two feet, two posts and the bar. The wheel goes in from the front, then the plate with the inlet closes it
            front = self.add('Fan inlet', group, box(x - 47.8, x + 47.8, y, y + 2, z - high, z + high), 'print', 'PETG', cut=[ring(24, -1, 3)], note='put it in after the wheel')
            S = [box(a, b, y, y + 6, z - high, z + high) for a, b in ((x - 60, x - 44), (x + 44, x + 60))]
            S += [box(a, b, y + 5, y + 26, z - 8, z + 8) for a, b in ((x - 60, x - 55.5), (x + 55.5, x + 60))]
            cut = [ring(56, -1, 21), box(x - 48, x + 48, y - 1, y + 2, z - high - 1, z + high + 1)]
        else:
            S, cut = [box(x - 60, x + 60, y, y + 4, z - high, z + high), ring(58, 4, 26, 56)], [ring(56, -1, 21)]
        q = self.add('Fan shroud', group, [*S, *bar], 'print', 'PETG', cut=[*cut, ring(3.6, 20, 27)], kg=0.029 if radial else 0.05)
        if radial:
            self.hold(front, q, 'lies in the step of its two feet, which press it on the box')
        for u, w in screws:
            if how:
                self.names[q]['cut'].append(rod('y', x + u, z + w, 1.7, y - 1, y + 7))
            else:
                self.screw('M3', 10, (x + u, y + 4, z + w), (0, -1, 0), [q, behind])
        if how:
            self.hold(q, behind, how)
        self.hold(self.wheel(f'{fan} wheel', group, x, z, y + (3.5 if radial else 5.5), radial), fan, 'pushed on the shaft with retaining compound')
        for u, w in corners('M36'):
            self.screw('M3', 8, (x + u, y + 22, z + w), (0, 1, 0), [q, fan])
        return q

    def sleeve(
        self, name, group, axis, mid, inner, outer, a, b, shaft, how='pushed on the shaft', material='C45', note=''
    ):
        """Turned ring on a shaft that passes a push on from one part to the next. a, b: its two faces, along the axis."""
        s = self.add(name, group, rod(axis, *mid, outer, a, b, inner), 'turn', material, note=note)
        self.hold(s, shaft, how)
        return s

    def cover(self, name, group, axis, end, way, mid, half, block, at=(13.5, 15.0), ring=14.0, deep=0.5):
        """Ring that presses the two bearings of a drive against the step in their block. axis: the ball screw. end: where the
        block ends on it, the bearings end "deep" below that. ring: radius of the bearings. way: +1 or -1, from the block to the cover. mid: the ball screw in the two
        other directions. half: from there to the four sides of the cover. at: from there to its screws."""
        k = 'xyz'.index(axis)
        i, j = (q for q in range(3) if q != k)

        def to(t, u, v):
            p = [0.0] * 3
            p[k], p[i], p[j] = t, u, v
            return p

        near = to(end, mid[0] - half[0], mid[1] - half[2])
        far = to(end + 5 * way, mid[0] + half[1], mid[1] + half[3])
        sides = [v for q in zip(near, far) for v in sorted(q)]
        part = self.add(name, group, [box(*sides), rod(axis, *mid, ring - 0.1, *sorted((end, end - deep * way)))], 'mill', 'EN AW-6082',
                        cut=rod(axis, *mid, ring - (2.0 if ring > 13 else 1.2), end - 6, end + 6), note='its collar presses on the outer ring. Skim the flange until 0.02 to 0.05 mm of air stay under it')  # fmt: skip
        for u in (-at[0], at[0]):
            for v in (-at[1], at[1]):
                self.screw(
                    'M3',
                    10,
                    to(end + 5 * way, mid[0] + u, mid[1] + v),
                    [int(q) for q in to(-way, 0, 0)],
                    [part, block],
                    sink=3,
                )
        return part

    def cabinet(self, name, group, size, lid, holes=(), note=''):
        """A flat cabinet folded from 1.5 mm steel sheet, because nobody sells one so flat. size: (x0, x1, y0, y1, z0, z1) with its lid. lid: +1 or -1, the side in x where it opens.
        holes: openings for the cables. Its other parts come from cabinet_rest, which a cell calls at its end, so that no other part gets a new number."""
        x0, x1, y0, y1, z0, z1 = size
        t, f, end = 1.5, 21.5, x1 - x0 - 2.5  # sheet, inner edge of the rim, depth without lid and seal
        at = lambda a, b, *q: box(*sorted((x0 + a, x0 + b) if lid > 0 else (x1 - a, x1 - b)), *q)  # noqa: E731
        shapes = [at(0, t, y0, y1, z0, z1)]
        shapes += [at(t, end, y, y + t, z0, z1) for y in (y0, y1 - t)]
        shapes += [at(t, end, y0 + t, y1 - t, z, z + t) for z in (z0, z1 - t)]
        shapes += [at(end - t, end, *q, z0 + f, z1 - f) for q in ((y0 + t, y0 + f), (y1 - f, y1 - t))]
        shapes += [at(end - t, end, y0 + t, y1 - t, *q) for q in ((z0 + t, z0 + f), (z1 - f, z1 - t))]
        return self.add(name, group, shapes, 'sheet', 'S275', cut=list(holes), note=note)

    def cabinet_rest(self, name, group, size, lid, strips, notch=()):
        """Lid, seal, strips, plate and nuts of a cabinet. strips: (y, y) where its two strips begin. notch: what is cut out of the plate."""
        x0, x1, y0, y1, z0, z1 = size
        end, way = x1 - x0 - 2.5, (-lid, 0, 0)
        X = lambda a: x0 + a if lid > 0 else x1 - a  # noqa: E731
        at = lambda a, b, *q: box(*sorted((X(a), X(b))), *q)  # noqa: E731
        front = self.add(f'{name} lid', group, at(end + 1, end + 2.5, y0, y1, z0, z1), 'sheet', 'S275', note='1.5 mm. Painted, bare metal below one screw, and a wire to the earth of the plate')  # fmt: skip
        seal = self.buy(f'{name} seal', group, at(end, end + 1, y0 + 12, y1 - 12, z0 + 12, z1 - 12), 'sealing strip 9x3', cut=at(end - 1, end + 2, y0 + 21, y1 - 21, z0 + 21, z1 - 21), kg=0.02)  # fmt: skip
        self.hold(seal, name, 'glued on its rim, pressed from 3 to 1 mm by the lid')
        rim = [(y, z) for z in (z0 + 7, z1 - 7) for y in (y0 + 7, (y0 + y1) / 2, y1 - 7)] + [(y, (z0 + z1) / 2) for y in (y0 + 7, y1 - 7)]  # fmt: skip
        for y, z in rim:
            # its head is 1 mm high: the lid lies on the heads, and the seal is pressed to that height
            n = self.buy(f'{name} nut', group, [rod('x', y, z, 3, *sorted((X(end - 11), X(end)))), rod('x', y, z, 4.5, *sorted((X(end), X(end + 1))))], 'rivet nut M4')  # fmt: skip
            self.names[name]['cut'].append(rod('x', y, z, 3, *sorted((X(end - 2), X(end + 0.5)))))
            self.hold(n, name, 'squeezed into its hole of 6 mm')
            self.screw('M4', 10, (X(end + 2.5), y, z), way, [front, n])
        plate = self.add(f'{name} plate', group, at(7.5, 9.5, y0 + 28, y1 - 28, z0 + 32, z1 - 32), 'sheet', 'S275', cut=list(notch), note='2 mm, zinc plated. It is drilled and wired on the bench and goes in through the open front')  # fmt: skip
        for y in strips:
            s = self.add(f'{name} strip', group, at(1.5, 7.5, y, y + 15, z0 + 40, z1 - 40), 'bar', 'S275', note='flat bar 15 x 6')  # fmt: skip
            self.hold(s, name, 'welded')
            for z in (z0 + 60, (z0 + z1) / 2, z1 - 60):
                self.screw('M4', 8, (X(9.5), y + 7.5, z), way, [plate, s])

    def axis(
        self,
        name,
        group,
        on,
        kind,
        way,
        at,
        low,
        high,
        home,
        motor,
        per_turn,
        note='',
        gear=1.0,
        brake=False,
        eff=0.9,
        speed=100.0,
        accel=500.0,
    ):
        """per_turn: mm or degrees for one turn of the motor, after its gears. speed, accel: mm or degrees and seconds. low, high, home: how far the group moves from where it is drawn."""
        self.axes.append(
            dict(axis=name, group=group, on=on, kind=kind, way=' '.join(map(str, way)), at=' '.join(f'{v:g}' for v in at), low=low, high=high, home=home,
                 motor=motor, per_turn=per_turn, speed=speed, accel=accel, gear=gear, brake='yes' if brake else 'no', eff=eff, note=note)
        )  # fmt: skip

    def stage(
        self,
        name,
        fixed,
        moving,
        p,
        motor,
        stroke,
        carriage=92.0,
        half=54.0,
        start=0.0,
        lead=4.0,
        brake=False,
        note='',
        long_block=None,
        speed=100.0,
        accel=500.0,
    ):
        """Linear stage with two rails and a ball screw. p: its place, u along the travel, w from the base to the carriage.
        start: free way left at the motor end in the drawn position. Gives the names of base plate and carriage."""
        size, long = {
            'M42': (21.15, 51.2),
            'M42B': (21.15, 81.2),
            'M42P': (21.15, 24.0),  # the plate stands 24 in front of the end of the base. The motor is longer and stands out there
            'M57': (28.2, 75.0),
            'M57B': (28.2, 111.0),
        }[motor]
        big = size > 25
        um = long
        c0 = um + 48 + start
        # the heads in the flange of the nut stay 1 mm away from the first bearing block, and its far end from the second one
        n0 = max(c0 + carriage / 2 - 21, um + 51 + start)
        end = um + 48 + stroke + carriage + max(2, n0 + 41 - c0 - carriage) + 14
        mid = 27.5
        T = lambda s: f'{name} {s}'
        base = self.add(T('base plate'), fixed, p.box(um, end, -half, half, 0, 12), 'mill', 'EN AW-6082')
        r = FRONT[motor]
        shaft = f'its shaft cut to {SHAFT:g} mm' if float(r['shaft_out']) > SHAFT else ''
        m = self.buy(
            T('motor'),
            fixed,
            [p.box(um - float(r['long']), um, -size, size, mid - size, mid + size), p.rod('u', 0, mid, 4 if big else 2.5, um, um + SHAFT)],
            motor,
            note=shaft,
        )
        k = next(i for i, c in enumerate(p.way('u')) if c)
        self.fronts[m] = k, p.point(um, 0, 0)[k], float(r['screw_in'])
        # length and how deep the head is sunk, so that as much thread carries as the motor has
        long_, sunk = (12, 3) if big else (12, 0.0) if float(r['screw_in']) >= 4 else (10, 1)
        top = mid + size + 1
        hole = 19.2 if big else 11.1
        plate = self.add(
            T('motor plate'),
            fixed,
            p.box(um, um + 8, -size - 1, size + 1, 12, top),
            'mill',
            'EN AW-6082',
            # the coupling is 23.5 long. Behind a small hole it needs a recess in the plate
            cut=[p.rod('u', 0, mid, hole, um - 1, um + 9), *([] if big else [p.rod('u', 0, mid, 13.5, um + 5.5, um + 9)])],
        )
        self.buy(T('coupling'), fixed, p.rod('u', 0, mid, 13, um + 6, um + 29.5, 5.05), 'coupling')
        self.hold(self.parts[-1]['name'], m, 'clamped on the shaft')
        spindle = self.buy(
            T('ball screw'),
            fixed,
            # both ends turned down for their bearings. The two shoulders between them face outwards
            [
                p.rod('u', 0, mid, 5, um + 22, um + 41),
                p.rod('u', 0, mid, 6, um + 41, end - 10),
                p.rod('u', 0, mid, 5, end - 10, end - 2),
            ],
            f'ball screw 120{lead:g}',
            kg=(end - um) * 0.00089,
            note=ENDS,
        )
        for i, (a, b) in enumerate(((um + 30, um + 46), (end - 14, end))):
            # The bore ends in a step on the outer side of each block. The shoulders of the screw push both bearings against them.
            step, seat = (a + 3, a + 3) if i == 0 else (b - 2, b - 10)
            free = (step, b + 1) if i == 0 else (a - 1, step)
            cut = [p.rod('u', 0, mid, 13, *free), p.rod('u', 0, mid, 11, a - 1, b + 1)]
            groove = (seat + 8, seat + 9.3) if i == 0 else (seat - 1.3, seat)
            if big:
                cut.append(p.rod('u', 0, mid, 13.6, *groove))
            top = 46 if big else 43 if i == 0 else 42
            block = self.add(T('bearing block'), fixed, p.box(a, b, -22, 22, 12, top), 'mill', 'EN AW-6082', cut=cut)
            bearing = self.buy(
                T('bearing'),
                fixed,
                p.rod('u', 0, mid, 13, seat, seat + 8, 5.0),
                'bearing 6000' if not big else 'bearing 7000 AC',
            )
            self.hold(bearing, block, 'pressed in')
            self.hold(spindle, bearing, PLAY if i else SEAT)
            if big:  # a ring keeps the bearing on its step when the load turns round
                ring = self.buy(T('bearing ring'), fixed, p.rod('u', 0, mid, 13.5, groove[0], groove[0] + 1.2, 10.6), 'retaining ring 26')  # fmt: skip
                self.hold(ring, block, 'snaps into its groove')
            for v in (-16.5, 16.5):
                self.screw('M5', 25, p.point((a + b) / 2, v, 0), p.way('w'), [base, block], sink=5)
        for v in (-size + 5, size - 5):
            self.screw('M4', 20, p.point(um + 4.6, v, 0), p.way('w'), [base, plate], sink=4)
        d = 23.57 if big else 15.5
        for v in (-d, d):
            for w in (mid - d, mid + d):
                if w > 14:  # the lower two would lie in the base plate, the pilot of the motor takes the load
                    self.screw(
                        'M5' if big else 'M3',
                        long_,
                        p.point(um + 8, v, w),
                        [-c for c in p.way('u')],
                        [plate, m],
                        sink=sunk,
                    )
        car = self.add(T('carriage'), moving, p.box(c0, c0 + carriage, -half, half, 43, 53), 'mill', 'EN AW-6082')
        long_block = carriage >= 91 if long_block is None else long_block
        size_b = 45.4 if long_block else 34.7
        for v in (-38, 38):
            bar = self.add(T('rail bar'), fixed, p.box(um + 47, end, v - 8, v + 8, 12, 30), 'bar', 'EN AW-6082')
            rail = self.buy(
                T('rail'), fixed, p.box(um + 47, end, v - 6, v + 6, 30, 38), 'rail MGN12', kg=(end - um - 47) * 0.00065
            )
            for k, u in enumerate(raster(end - um - 47, 25, 75)):
                self.screw('M3', 10, p.point(um + 47 + u, v, 38), [-c for c in p.way('w')], [rail, bar], sink=4.5)
                # the screws from below stand beside those of the rail
                self.screw('M4', 20, p.point(um + 47 + u + (-6 if k else 6), v, 0), p.way('w'), [base, bar], sink=4)
            blocks = (
                (c0 + 0.3, c0 + carriage - size_b - 0.3) if carriage >= 2 * size_b else (c0 + (carriage - size_b) / 2,)
            )
            for u in blocks:
                b = self.buy(T('block'), moving, p.box(u, u + size_b, v - 13.5, v + 13.5, 33, 43), 'block MGN12H' if long_block else 'block MGN12C',
                             cut=p.box(u - 1, u + size_b + 1, v - 6.3, v + 6.3, 32, 38.4))  # fmt: skip
                self.hold(b, rail, 'runs on it')
                for du in (-1, 1):
                    for dv in (-10, 10):
                        self.screw(
                            'M3',
                            10,
                            p.point(u + size_b / 2 + du * (10 if long_block else 7.5), v + dv, 53),
                            [-c for c in p.way('w')],
                            [car, b],
                            sink=3.4,
                        )
        house = self.add(
            T('nut housing'),
            moving,
            p.box(n0 + 8, n0 + 38, -21, 21, 14.5, 43),
            'mill',
            'EN AW-6082',
            cut=p.rod('u', 0, mid, 12.1, n0, n0 + 40),
        )
        nut = self.buy(
            T('nut'),
            moving,
            [p.box(n0, n0 + 8, -20, 20, mid - 14.8, mid + 14.8), p.rod('u', 0, mid, 12, n0 + 8, n0 + 40)],
            'nut 1204',
            cut=p.rod('u', 0, mid, 6.2, n0 - 1, n0 + 41),
        )
        self.hold(nut, spindle, 'runs on it')
        for v in (-16, 16):
            self.screw('M4', 16, p.point(n0, v, mid), p.way('u'), [nut, house])  # holes of 4.5 in the flange
            for u in (n0 + 14, n0 + 32):
                self.screw('M4', 16, p.point(u, v, 53), [-c for c in p.way('w')], [car, house], sink=4)
        self.axis(
            name,
            moving,
            fixed,
            'slide',
            p.way('u'),
            (0, 0, 0),
            -start,
            stroke - start,
            0,
            motor,
            lead,
            note,
            brake=brake,
            speed=speed,
            accel=accel,
        )
        return base, car

    def moved(self, group):
        """Mass that hangs on a group, kg."""
        own = sum(p['kg'] for p in self.parts if p['group'] == group)
        return own + sum(self.moved(a['group']) for a in self.axes if a['on'] == group)

    def save(self):
        rows, shapes = [], []
        for i, p in enumerate(self.parts, 1):
            size = 'x'.join(f'{b - a:.1f}'.rstrip('0').rstrip('.') for a, b in zip(p['lo'], p['hi']))
            price = self.prices[p['item']]['usd'] if p['item'] else ''
            if p.get('pieces'):  # a row of rivets is one part
                price = round(float(price) * p['pieces'], 3)
            rows.append(
                dict(
                    no=i,
                    name=p['name'],
                    group=p['group'],
                    make=p['make'],
                    material=p['material'],
                    size=size,
                    kg=round(p['kg'], 4),
                    usd=price,
                    note=p['note'],
                )
            )
            for kind, group in (('add', p['shapes']), ('cut', p['cut'])):
                for s in group:
                    v = [f'{x:.3f}'.rstrip('0').rstrip('.') for x in s[1:]]
                    shapes.append(
                        dict(
                            no=i,
                            name=p['name'],
                            what=kind,
                            shape=s[0],
                            x0=v[0],
                            y0=v[1],
                            z0=v[2],
                            x1=v[3],
                            y1=v[4],
                            z1=v[5],
                            r=v[6],
                            inner=v[7],
                        )
                    )
        write('data/parts.csv', rows)
        write('data/shapes.csv', shapes)
        write(
            'data/screws.csv',
            [
                dict(
                    size=s['size'],
                    long=s['long'],
                    x=s['at'][0],
                    y=s['at'][1],
                    z=s['at'][2],
                    way=' '.join(map(str, s['way'])),
                    sink=s['sink'],
                    parts=' + '.join(s['parts']),
                )
                for s in self.screws
            ],
        )
        write('data/held.csv', self.held)
        write('data/axes.csv', [a | dict(moved_kg=round(self.moved(a['group']), 3)) for a in self.axes])
        # for the frame: what stands on the shelf, and where
        mid = lambda p, k: round((p['lo'][k] + p['hi'][k]) / 2, 1)
        up = [
            dict(name=p['name'], x=mid(p, 0), y=mid(p, 1), kg=round(p['kg'], 4)) for p in self.parts if p['lo'][2] > 910
        ]
        if up:
            write('data/on_shelf.csv', up)
        return rows
