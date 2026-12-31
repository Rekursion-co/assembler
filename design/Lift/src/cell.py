"""Draws the tray lift: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv and axes.csv.

python design/Lift/src/cell.py [--check]. World of the factory in mm, z up. The lift stands outside the guard and brings
a tray from the height of the hands up to a cell high in the line, so nobody opens the line or climbs with a load.
inputs/places.csv says where it stands and how long and heavy its tray is. Another row there draws another lift, in front or at the right end. In the drawing of a lift u runs from the inner end of the
tray away from the line, v across, w up.
"""

import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, Place, hatch_lock, table, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'plywood': 0.65, 'bronze': 8.8})
AL, ST, POM, PLY = 'EN AW-6082', 'S275', 'POM-C', 'plywood'

GUARD = {'front': -92.0, 'right end': 6092.0}  # where the inner end of a tray stands: 11 mm outside the guard
LOW = 900.0  # underside of the tray at the bottom
STRIP = 130.0  # middle of the strips on which a tray slides
MAST = (215.0, 295.0)  # v of the mast
WALL = 9.0  # thickness of the plywood
SEAT = LOW - 13.0  # upper face of the arms: strip of 12 mm and a shim of 1 mm
RIVET_NUT = 15.5  # length of a rivet nut M6
LOCK = 217.0  # v of the seat of the door lock, it stands upright between the way of the tray and this
TUBE = 25.0  # side of the tubes of the shaft, their walls are 2.5 mm thick
GAP = 8.0  # between the walls and the floor. A finger gets 20 mm deep through it (ISO 13857), an arm through 30 mm
CAR = (-20.0, 64.0)  # v of the car that fetches a tray for the axis cell. It comes 30 mm into the shaft, above the tray
FRONT = -130.0  # u where the mouth of the shaft ends, 2 mm before the housing of the axis cell


def place(r):
    """Drawing of one lift in the world."""
    at, mid = GUARD[r['side']], float(r['middle_mm'])
    return Place((mid, at, 0), '-y', '+x', '+z') if r['side'] == 'front' else Place((at, mid, 0), '+x', '+y', '+z')


def within(p, at, u, v, w):
    """A place inside another one. u, v, w: its directions in those of p."""
    turn = lambda t: (lambda k, s: ('+' if s * (1 if t[0] == '+' else -1) > 0 else '-') + 'xyz'[k])(*p.to['uvw'.index(t[1])])  # noqa: E731  # fmt: skip
    return Place(p.point(*at), turn(u), turn(v), turn(w))


class Draw:
    """Short words for one lift: every part carries its name."""

    def __init__(s, c, p, name):
        s.c, s.p, s.n = c, p, name

    def add(s, name, group, shapes, make, mat, **k):
        return s.c.add(f'{s.n} {name}', group, shapes, make, mat, **k)

    def buy(s, name, group, shapes, item, **k):
        return s.c.buy(f'{s.n} {name}', group, shapes, item, **k)

    def screw(s, size, long, at, way, parts, sink=0.0):
        s.c.screw(size, long, s.p.point(*at), [(1 if way[0] == '+' else -1) * x for x in s.p.way(way[1])], parts, sink)

    def cut(s, part, *shapes):
        s.c.names[part]['cut'] += shapes

    def tube(s, name, group, b, along, t, mat, make='bar', note=''):
        """Square or flat tube. b: its six sides, along: its open direction, t: thickness of its walls."""
        k = 'uvw'.index(along)
        i = [x for j in range(3) for x in ((b[2 * j] - 1, b[2 * j + 1] + 1) if j == k else (b[2 * j] + t, b[2 * j + 1] - t))]  # fmt: skip
        return s.add(name, group, s.p.box(*b), make, mat, cut=[s.p.box(*i)], note=note)

    def nut(s, name, on, at, way, item, deep, r):
        """Rivet nut in a hole of a tube. at: middle of the hole on the outer face, way: into the tube."""
        a = 'uvw'.index(way[1])
        o = [x for j, x in enumerate(at) if j != a]
        to = at[a] + (deep if way[0] == '+' else -deep)
        s.cut(on, s.p.rod(way[1], *o, r, *sorted((at[a] - (0.1 if way[0] == '+' else -0.1), at[a] + (4 if way[0] == '+' else -4)))))  # fmt: skip
        k = s.buy(name, s.c.names[on]['group'], s.p.rod(way[1], *o, r - 0.1, *sorted((at[a], to))), item)
        s.c.hold(k, on, f'squeezed into its hole of {2 * r:g} mm')
        return k


def mast(d, mid, top):
    """Tube that carries the lift, with its foot, the plate at its head and the bracket of the motor."""
    c, p, g = d.c, d.p, 'base'
    v0, v1 = MAST
    foot = d.add('foot', g, p.box(mid - 150, mid + 150, v0 - 110, v1 + 92, 0, 10), 'bar', ST,
                 cut=[p.rod('w', mid + a, b, 5.5, -1, 11) for a in (-125, 125) for b in (v0 - 85, v1 + 70)])  # fmt: skip
    c.hold(foot, 'floor', 'four anchors M10')
    m = d.tube('mast', g, (mid - 40, mid + 40, v0, v1, 10, top), 'w', 3, ST, note='tube 80 x 80 x 3')
    c.hold(m, foot, 'welded all round')
    vs = v1 + 44.0
    head = d.add('head', g, p.box(mid - 40, mid + 40, v0, 390, top, top + 12), 'mill', ST, cut=[p.rod('w', mid, vs, 14.5, top - 1, top + 13)])  # fmt: skip
    c.hold(head, m, 'welded all round')
    shelf = d.add('motor bracket', g, p.box(mid - 32, mid + 32, v1, vs + 30, 268, 276), 'mill', ST, cut=[p.rod('w', mid, vs, 19.2, 267, 277)])  # fmt: skip
    c.hold(shelf, m, 'welded')
    # home switch: a sensor below the slide sees a flag of steel on it
    hook = d.add('home bracket', g, [p.box(mid + 40, mid + 43, v0 + 3, v1 - 3, 500, 540), p.box(mid + 40, mid + 81, 245, 265, 500, 503), p.box(mid + 78, mid + 81, 245, 265, 500, 574)],
                 'sheet', ST, cut=[p.rod('u', 255, 558, 4.2, mid + 77, mid + 82), p.box(mid + 77, mid + 82, 250.8, 259.2, 558, 575)])  # fmt: skip
    c.hold(hook, m, 'welded')
    eye = d.buy('home', g, [p.rod('u', 255, 558, 4, mid + 63, mid + 93), *(p.rod('u', 255, 558, 7.5, a, a + 3.5) for a in (mid + 74.5, mid + 81))],
                'inductive sensor M8', note='PR08-2DP. Its face stands 1 mm in front of the flag')  # fmt: skip
    c.hold(eye, hook, 'stands in a slot of 8.4 in the sheet, its own two nuts, 13 across flats, hold it there')
    return m, head, shelf, vs


def slide(d, mid, m):
    """Four plates round the mast. Shoes of POM lie in pockets between them and the mast."""
    c, p, g = d.c, d.p, d.n
    v0, v1 = MAST
    z0, z1 = LOW - 350.0, LOW - 10.0
    shoes = (z0 + 35, z1 - 35)
    pocket = lambda a, b, w: p.box(mid - 25.1, mid + 25.1, a, b, w - 25.1, w + 25.1)  # noqa: E731
    front = d.add('slide front', g, p.box(mid - 60, mid + 60, v0 - 14, v0 - 4, z0, z1), 'mill', AL, cut=[pocket(v0 - 7, v0 - 3, w) for w in shoes])  # fmt: skip
    back = d.add('slide back', g, p.box(mid - 60, mid + 60, v1 + 4, v1 + 14, z0, z1), 'mill', AL, cut=[pocket(v1 + 3, v1 + 7, w) for w in shoes])  # fmt: skip
    # the corners of a shoe are cut away, so that a cutter of 20 mm can mill its pocket
    cross = (-25, 25, -16.5, 16.5), (-16.5, 16.5, 16.5, 25), (-16.5, 16.5, -25, -16.5)
    lies = 'lies with 0.1 mm play in a pocket 3 mm deep, the mast keeps it in. Foil under it sets 0.1 mm to the mast'
    for s, t in ((-1, 'left'), (1, 'right')):
        u = lambda a, b: sorted((mid + s * a, mid + s * b))  # noqa: E731
        side = d.add(f'slide {t}', g, p.box(*u(44, 60), v0 - 4, v1 + 4, z0, z1), 'mill', AL,
                     cut=[p.box(*u(43, 47), (v0 + v1) / 2 - 25.1, (v0 + v1) / 2 + 25.1, w - 25.1, w + 25.1) for w in shoes])  # fmt: skip
        # the beam lies over the upper end of the front plate, so its last screws stand below it
        for plate, v, way, rows in ((front, v0 - 14, '+v', (z0 + 25, 700, 835)), (back, v1 + 14, '-v', (z0 + 25, 720, z1 - 25))):  # fmt: skip
            for w in rows:
                d.screw('M5', 25, (mid + s * 52, v, w), way, [plate, side], sink=5)
        for w in shoes:
            k = d.add('shoe', g, [p.box(*u(40.1, 47), (v0 + v1) / 2 + e, (v0 + v1) / 2 + f, w + a, w + b) for e, f, a, b in cross], 'mill', POM)  # fmt: skip
            c.hold(k, side, lies)
        if s > 0:
            flag = d.add('home flag', g, p.box(mid + 60, mid + 62, 235, 275, z0, z0 + 40), 'sheet', ST, note='steel, so that the sensor sees it from 1 mm')  # fmt: skip
            for v in (243, 267):
                d.screw('M3', 8, (mid + 62, v, z0 + 30), '-u', [flag, side])
    for w in shoes:  # these two pairs take the load of the arms
        for plate, a, b in ((front, v0 - 7, v0 - 0.1), (back, v1 + 0.1, v1 + 7)):
            k = d.add('shoe', g, [p.box(mid + e, mid + f, a, b, w + i, w + j) for e, f, i, j in cross], 'mill', POM)
            c.hold(k, plate, lies)
    return front, back, (z0 + z1) / 2


def platform(d, long, front):
    """A tube along the tray, arms under the tray, two strips on them, and at the outer end a ball that holds the tray and a sensor that sees it."""
    c, p, g = d.c, d.p, d.n
    v0 = MAST[0]
    beam = d.tube('beam', g, (6, long - 28, v0 - 54, v0 - 14, SEAT - 40, SEAT), 'u', 3, AL, note='tube 40 x 40 x 3')
    c.hold(beam, front, 'welded')
    n = 4 if long > 500 else 2
    arms = []
    strips = [d.add('strip', g, p.box(-1, long - 6, s * STRIP - 10, s * STRIP + 10, LOW - 12, LOW), 'mill', POM) for s in (-1, 1)]  # fmt: skip
    for i in range(n):
        u = 36 + (long - 86) * i / (n - 1)
        a = d.tube('arm', g, (u - 20, u + 20, -152, v0 - 54, SEAT - 30, SEAT), 'v', 3, AL, note='tube 40 x 30 x 3')
        c.hold(a, beam, 'welded')
        arms.append(a)
        for s, k in zip((-1, 1), strips):
            r = d.buy('shim', g, p.rod('w', u, s * STRIP, 5, SEAT, SEAT + 1), 'shim ring 5x10x1')
            t = d.nut('strip nut', a, (u, s * STRIP, SEAT), '-w', 'rivet nut M5 long', 14, 3.5)
            d.screw('M5', 16, (u, s * STRIP, LOW), '-w', [k, r, t], sink=6)
            c.hold(r, k, 'one of the shim rings of 0.1 to 1 mm that set both strips level with those of the cell')
    for s in (-1, 1):
        k = d.add('side guide', g, p.box(6, long - 6, *sorted((s * 152, s * 156)), SEAT if s > 0 else SEAT - 25, LOW + 22), 'bar', AL)  # fmt: skip
        for a in arms:
            c.hold(k, a, 'welded')
    # the sensor of the tray looks at a pad of steel in its floor, 10 mm wide. Aluminium it sees only from half that distance
    x = long - 18.0
    k = d.add('ball stop', g, p.box(long - 30, long - 6, -30, 30, SEAT - 14, SEAT + 10), 'mill', AL,
              cut=[p.rod('w', x, -18, 3, SEAT - 15, SEAT + 11), p.rod('w', x, 15, 4, SEAT - 15, SEAT + 11)],
              note='threads M6 for the ball and M8 x 1 for the sensor')  # fmt: skip
    c.hold(k, arms[-1], 'welded')
    b = d.buy('ball', g, p.rod('w', x, -18, 3, LOW - 15, LOW), 'spring plunger M6', note='its ball snaps into a hole in the floor of the tray and holds it with 15 N')  # fmt: skip
    c.hold(b, k, 'turned into the thread M6 until the ball stands 1 mm above the strips, thread lock of low strength')
    e = d.buy('tray sensor', g, [p.rod('w', x, 15, 4, LOW - 31.5, LOW - 1.5), p.rod('w', x, 15, 7.5, SEAT - 17.5, SEAT - 14)],
              'inductive sensor M8', note='PR08-2DP. The lift goes up only while it sees the pad of steel in the floor of the tray')  # fmt: skip
    c.hold(e, k, 'turned into the thread M8 x 1, 1.5 mm under the tray, its nut holds it')


def screw(d, mid, top, vs, head, shelf, back, zn):
    """Threaded rod behind the mast. It hangs in the upper bearings, so the load pulls it straight. The nut hangs loose in its housing: a slide that rests on a hand presses with its weight only."""
    c, p, g = d.c, d.p, 'base'
    t = top - 24.0  # shoulder under the bearings
    block = d.add('head block', g, p.box(mid - 26, mid + 26, vs - 24, vs + 26, top - 26, top), 'mill', AL,
                  cut=[p.rod('w', mid, vs, 14, t, top + 1), p.rod('w', mid, vs, 10, top - 27, t), p.rod('w', mid, vs, 14.7, top - 8, top - 6.7, 14)])  # fmt: skip
    for a in (-19, 19):
        for b in (-17, 19):
            d.screw('M5', 25, (mid + a, vs + b, top + 12), '-w', [head, block], sink=5)
    pair = []
    for i in range(2):
        b = d.buy('head bearing', g, p.rod('w', mid, vs, 14, t + 8 * i, t + 8 + 8 * i, 6.0), 'bearing 7001 pair')
        c.hold(b, block, 'pressed in, the pair back to back')
        pair.append(b)
    k = d.buy('bearing ring', g, p.rod('w', mid, vs, 14.6, top - 8, top - 6.8, 11.5), 'retaining ring 28')
    c.hold(k, block, 'snaps into its groove')
    rod = d.add('screw', g, [p.rod('w', mid, vs, 6, 293, 308), p.rod('w', mid, vs, 8, 308, t), p.rod('w', mid, vs, 6, t, top - 8), p.rod('w', mid, vs, 6, top - 8, top + 6), p.rod('w', mid, vs, 4, top + 6, top + 16)],
                'turn', ST, item='threaded rod M16', note='M12 x 1 at its upper end, above it a hexagon for a socket: with it a person brings a stuck tray down')  # fmt: skip
    for b in pair:
        c.hold(rod, b, 'the nut above pulls its shoulder against them')
    k = d.buy('screw nut', g, p.rod('w', mid, vs, 10.5, top - 8, top - 1, 6.05), 'nut M12 x 1')
    c.hold(k, rod, 'turned on its thread M12 x 1 until the pair has no play, its ring locks it')
    motor = d.buy('motor', g, [p.box(mid - 28.2, mid + 28.2, vs - 28.2, vs + 28.2, 157, 268), p.rod('w', mid, vs, 4, 268, 290)], 'M57B')  # fmt: skip
    for a in (-23.57, 23.57):
        for b in (-23.57, 23.57):
            d.screw('M5', 12, (mid + a, vs + b, 276), '-w', [shelf, motor], sink=3.0)  # 7 mm into the motor, which has room for 7.4
    q = d.buy('coupling', g, p.rod('w', mid, vs, 12.5, 280, 306, 6.05), 'coupling')
    c.hold(q, motor, 'clamped on the shaft')
    c.hold(rod, q, 'clamped on the shaft')
    # housing on the slide: a slot that both nuts cannot turn in, and a step on the bronze nut
    m = d.n
    house = d.add('nut housing', m, p.box(mid - 28, mid + 28, MAST[1] + 14, vs + 24, zn - 40, zn + 46), 'mill', AL,
                  cut=[p.box(mid - 12.1, mid + 12.1, vs - 18, vs + 18, zn - 41, zn + 38), p.rod('w', mid, vs, 10, zn + 37, zn + 47), p.rod('u', vs, zn - 3.3, 4, mid + 12, mid + 29)],
                  note='thread M8 x 1 for the sensor')  # fmt: skip
    for a in (-20, 20):
        for b in (-28, 28):
            d.screw('M5', 25, (mid + a, MAST[1] + 4, zn + b), '+v', [back, house], sink=5)
    nut = d.add('nut', m, p.rod('w', mid, vs, 14, zn + 14, zn + 38, 8.0), 'turn', 'bronze', cut=[p.box(mid + a, mid + b, vs - 15, vs + 15, zn + 13, zn + 39) for a, b in ((-15, -12), (12, 15))],
                item='bronze nut M16', note='two flats 24 apart')  # fmt: skip
    c.hold(nut, house, 'stands in a slot 24.2 wide with 0.1 mm play, the step above it rests on the nut')
    c.hold(nut, rod, 'runs on its thread M16')
    catch = d.buy('catch nut', m, [p.box(mid - 12, mid + 12, vs - 6.9, vs + 6.9, zn - 4.8, zn + 10)]
              + [p.box(mid - a, mid + a, *sorted((vs + s * e, vs + s * f)), zn - 4.8, zn + 10) for s in (-1, 1) for a, e, f in ((9, 6.9, 8.6), (6, 8.6, 10.3), (3, 10.3, 12.1))], 'catch nut M16', cut=[p.rod('w', mid, vs, 8.0, zn - 6, zn + 11)], note='hexagon 24 across flats, 4 mm under the bronze nut. A sensor sees when the gap gets smaller than 2.5 mm')  # fmt: skip
    c.hold(catch, house, 'stands in the same slot with 0.1 mm play and cannot turn')
    c.hold(catch, rod, 'runs on its thread M16')
    e = d.buy('gap switch', m, [p.rod('u', vs, zn - 3.3, 4, mid + 13, mid + 43), p.rod('u', vs, zn - 3.3, 7.5, mid + 28, mid + 31.5)],
              'inductive sensor M8', note='PR08-2DP. It sees the lower edge of the catch nut. When the bronze has worn by 1.5 mm the edge has passed it')  # fmt: skip
    c.hold(e, house, 'turned into the thread M8 x 1 until 1 mm is left to the catch nut, its nut holds it')


def shaft(d, long, up, high, head, top, screw):
    """Frame of square tube in one piece, plywood all round, and a door for the tray at the outer end. The guard is the inner wall, above it a sheet closes the shaft."""
    c, p, g, n = d.c, d.p, 'base', d.n
    a0, a1, b0, b1, zt = -10.0, long + 50.0, -200.0, 399.0, top + 37.0
    ui, uo = a0 + 1.5, a1 - WALL - TUBE  # inner sides of the posts
    vl, vr = b0 + WALL, b1 - WALL - TUBE
    half = TUBE / 2
    posts = {}
    for u, i in ((ui, 'in'), (uo, 'out')):
        for v, s in ((vl, 'left'), (vr, 'right')):
            q = d.tube('post', g, (u, u + TUBE, v, v + TUBE, 6, zt), 'w', 2.5, ST, note='tube 25 x 25 x 2.5')
            a, b = u if i == 'in' else u + TUBE - 70, v if s == 'left' else v + TUBE - 70
            f = d.add('post foot', g, p.box(a, a + 70, b, b + 70, 0, 6), 'bar', ST, cut=[p.rod('w', a + (48 if i == 'in' else 22), b + (48 if s == 'left' else 22), 5.5, -1, 7)])  # fmt: skip
            c.hold(q, f, 'welded all round')
            c.hold(f, 'floor', 'one anchor M10')
            posts[i, s] = q
    rail = lambda b, along: d.tube('rail', g, b, along, 2.5, ST, note='tube 25 x 25 x 2.5')  # noqa: E731
    inner, outer = (ui + TUBE, uo), (vl + TUBE, vr)
    over = (zt - TUBE, zt)
    rails = {}
    for s, v in (('left', vl), ('right', vr)):
        rails[s] = rail((*inner, v, v + TUBE, *over), 'u')
        c.hold(rails[s], posts['in', s], 'welded all round')
        c.hold(rails[s], posts['out', s], 'welded all round')
    gate = (LOW - 40, LOW + high + 90)
    for k, w in (('top', over), ('over', (gate[1] + 5, gate[1] + 5 + TUBE)), ('under', (gate[0] - 115, gate[0] - 90))):  # fmt: skip
        rails[k] = rail((uo, uo + TUBE, *outer, *w), 'v')
        for s in ('left', 'right'):
            c.hold(rails[k], posts['out', s], 'welded all round')
    rails['lock'] = rail((uo, uo + TUBE, LOCK + 8, LOCK + 8 + TUBE, gate[0] - 90, gate[1] + 5), 'w')
    for k in ('over', 'under'):
        c.hold(rails['lock'], rails[k], 'welded all round')
    # the head of the mast hangs on the frame, so the frame and the mast hold each other
    mid = long / 2
    for u in (mid - 25, mid + 25):
        t = d.nut('head nut', rails['right'], (u, vr + half, zt - TUBE), '+w', 'rivet nut M6', RIVET_NUT, 4.5)
        d.screw('M6', 20, (u, vr + half, top), '+w', [head, t])
    # walls
    # it is wider than the tray needs: behind its right edge stands the lock
    door = (-154.0, LOCK - 5, gate[0] + 1, gate[1] - 1)
    hole = p.box(a1 - WALL - 1, a1 + 1, door[0] - 1, door[1] + 1, *gate)
    walls = {
        'wall out': (p.box(a1 - WALL, a1, b0, b1, GAP, zt), [hole]),
        'wall left': (p.box(a0, a1 - WALL, b0, vl, GAP, zt), []),
        'wall right': (p.box(a0, a1 - WALL, b1 - WALL, b1, GAP, zt), []),
        'roof': (
            p.box(a0, a1, b0, b1, zt, zt + WALL),
            [
                p.rod('w', mid, screw, 15, zt - 1, zt + 10),
                *([p.box(a0 - 1, a0 + 40, *CAR, zt - 1, zt + 10)] if zt > 2200 else []),
            ],
        ),
    }
    walls = {
        k: d.add(k, g, b, 'sheet', PLY, cut=q, note='a wide washer M6 under every head') for k, (b, q) in walls.items()
    }

    # below this hole the screw turns, so its plug comes out with a tool only
    k = d.add('plug plate', g, p.box(mid - 42, mid + 42, screw - 25, screw + 25, zt - 10, zt), 'bar', AL, cut=[p.rod('w', mid, screw, 15, zt - 11, zt + 1)])  # fmt: skip
    q = d.add('roof plug', g, [p.rod('w', mid, screw, 14.9, zt, zt + WALL), p.box(mid - 30, mid + 30, screw - 20, screw + 20, zt + WALL, zt + WALL + 2)], 'print', 'PETG', note='comes out when the screw has to be turned by hand')  # fmt: skip
    for s in (-1, 1):
        d.screw('M4', 12, (mid + 36 * s, screw, zt + WALL), '-w', [walls['roof'], k], sink=4)
        d.screw('M4', 20, (mid + 22 * s, screw, zt + WALL + 2), '-w', [q, walls['roof'], k])

    def fix(wall, on, at, way):
        t = d.nut('wall nut', on, at, way, 'rivet nut M6', RIVET_NUT, 4.5)
        k = 'uvw'.index(way[1])
        face = [x - (WALL if way[0] == '+' else -WALL) if j == k else x for j, x in enumerate(at)]
        d.screw('M6', 20, face, way, [walls[wall], t])

    rows = [80 + (zt - 45 - 80) * i / 5 for i in range(6)]
    for w in rows:
        for i, u in (('in', ui + half), ('out', uo + half)):
            fix('wall left', posts[i, 'left'], (u, vl, w), '+v')
            fix('wall right', posts[i, 'right'], (u, vr + TUBE, w), '-v')
        for s, v in (('left', vl + half), ('right', vr + half)):  # not at the same height as those from the side
            fix('wall out', posts['out', s], (uo + TUBE, v, w - 40 if w > 100 else w + 40), '-u')
    for u in (150.0, long - 130):
        fix('roof', rails['left'], (u, vl + half, zt), '-w')
        fix('roof', rails['right'], (u, vr + half, zt), '-w')
    fix('roof', rails['top'], (uo + half, (vl + vr + TUBE) / 2, zt), '-w')
    axis = p.to[0][0]
    riveted = lambda name, a, b, points, at, grip: c.rivets(f'{n} {name}', g, a, b, 'xyz'[axis], [tuple(q[j] for j in range(3) if j != axis) for q in points], points[0][axis], p.to[0][1], grip)  # noqa: E731  # fmt: skip
    # the guard of the line ends 30 mm above the floor. This strip closes the shaft there
    k = d.add('wall foot', g, p.box(a0, a0 + 1.5, vl, vr + TUBE, GAP, GAP + 60), 'sheet', ST)
    for s, v in (('left', vl + half), ('right', vr + half)):
        riveted('foot rivets', k, posts['in', s], [p.point(a0, v, w) for w in (GAP + 14, GAP + 46)], a0, 4)
    if zt > 2200:  # the guard is the inner wall. Above it a sheet closes the shaft
        k = d.add('wall in', g, p.box(a0, a0 + 1.5, vl, vr + TUBE, 2170, zt), 'sheet', ST, cut=[p.box(a0 - 1, a0 + 2, -160, 160, up - 32, up + high + 12), p.box(a0 - 1, a0 + 2, *CAR, up + high, zt + 1)])  # fmt: skip
        for s, v in (('left', vl + half), ('right', vr + half)):
            riveted('wall rivets', k, posts['in', s], [p.point(a0, v, w) for w in (2230, 2320, 2410, zt - 25)], a0, 4)
        for s, v in (('left', vl + half), ('right', vr + half)):
            d.cut(posts['in', s], p.rod('u', v, 2187, 3.3, ui - 1, ui + TUBE + 1))
            d.cut(k, p.rod('u', v, 2187, 3.3, a0 - 1, ui))
            c.hold(posts['in', s], 'floor', 'on the guard of the line: one screw M6 x 40 through the post into the thread M6 of a rivet nut in the top tube of the guard, washers in the gap')  # fmt: skip
        mouth(d, a0, k, up, zt, riveted)
    return posts, rails, walls, door, a1


def mouth(d, a0, wall, up, zt, riveted):
    """A short tunnel of sheet between the shaft and the axis cell: a trough below and a lid over it. Nobody reaches past it to the tray or to the car that fetches it."""
    c, p, g = d.c, d.p, 'base'
    t, low, high, side = (
        1.0,
        up - 41.0,
        up + 167.0,
        166.0,
    )  # the arms of the cell lie 28 mm under the tray, its car ends 146 mm above
    trough = d.add('mouth', g, [p.box(FRONT, a0, -side, side, low, low + t), p.box(a0 - t, a0, -side, side, low - 20, low), p.box(a0 - t, a0, side, side + 18, low, zt)]
                   + [p.box(FRONT, a0, *sorted((s * side, s * (side - t))), low + t, high) for s in (-1, 1)], 'sheet', ST)  # fmt: skip
    riveted('mouth rivets', trough, wall, [p.point(a0 - t, v, low - 10) for v in (-135, -45, 45, 135)], a0 - t, 2.5)
    riveted(
        'mouth rivets', trough, wall, [p.point(a0 - t, side + 10, w) for w in (up - 20, up + 30, up + 80)], a0 - t, 2.5
    )
    b = a0 + 48.0  # over the roof the lid ends behind the cut for the car
    wide = side + t
    lid = d.add('mouth lid', g, [p.box(FRONT, b, -wide, wide, high, high + t), p.box(b - t, b, -wide, wide, zt + WALL, high)]
                + [q for s in (-1, 1) for q in (p.box(a0, b - t, *sorted((s * side, s * wide)), zt + WALL, high), p.box(FRONT, a0, *sorted((s * side, s * wide)), high - 20, high))], 'sheet', ST)  # fmt: skip
    k = p.to[1][0]
    for s in (-1, 1):
        q = [p.point(u, s * wide, high - 10) for u in (FRONT + 15, FRONT + 60, a0 - 15)]
        c.rivets(f'{d.n} lid rivets', g, lid, trough, 'xyz'[k], [tuple(x[j] for j in range(3) if j != k) for x in q], q[0][k], -s * p.to[1][1], 2)  # fmt: skip


def door(d, rails, wall, b, a1):
    """The door of the tray swings to the left on a hinge that stands upright. Its key goes into the lock on the right, beside the way of the tray."""
    c, p, g, m = d.c, d.p, 'base', f'{d.n} door'
    q = d.add('door', m, p.box(a1 - 6, a1, *b), 'sheet', 'polycarbonate')
    v, at = b[0] - 0.5, (b[2] + b[3]) / 2
    low = d.add('hinge bar', g, p.box(a1 - WALL - 8, a1 - WALL, v - 10.5, v - 0.5, at - 60, at + 60), 'bar', AL)
    up = d.add('hinge plate', m, p.box(a1 - 14, a1 - 6, v + 1, v + 11, at - 60, at + 60), 'bar', AL)
    k = d.buy('door hinge', g, p.box(a1, a1 + 2, v - 10.5, v - 0.2, at - 60, at + 60), 'hatch hinge')
    e = d.add('door hinge leaf', m, p.box(a1, a1 + 2, v + 0.6, v + 10.4, at - 60, at + 60), 'buy', ST, kg=0.02, note='the other leaf of the same hinge')  # fmt: skip
    for w in (at - 50, at - 18, at + 18, at + 50):
        d.screw('M3', 16, (a1 + 2, v - 5.5, w), '-u', [k, wall, low])
        d.screw('M3', 16, (a1 + 2, v + 6, w), '-u', [e, q, up])
    c.hold(e, k, 'turns on the wire of the hinge')
    c.axis(m, m, g, 'turn', p.way('w'), p.point(a1 + 2.5, v, at), -110, 0, 0, 'none', 1.0, 'opened by a person while the lock allows it', speed=90, accel=200)  # fmt: skip
    k = within(p, (a1 - 44, LOCK, at - 184), '+w', '+u', '-v')
    lock, _ = hatch_lock(c, f'{d.n} door lock', k, g, [k.box(0, 160, -21, 21, -8, 0)], rails['lock'], ST, q, m, 38, (f'{d.n} door handle', k.box(173.7, 193.7, 44, 74, 6.5, 46.5), 20))  # fmt: skip
    c.names[lock]['item'] = 'door lock'


def lift(c, r):
    p, n = place(r), r['place']
    long, up = float(r['tray_long_mm']), float(r['tray_up_mm'])
    d = Draw(c, p, n)
    mid = long / 2  # the mast stands beside the middle of the tray
    # the head plate of the mast reaches under the frame of the shaft, 100 mm above the lower side of a tray
    top = up + 63.0
    m, head, shelf, vs = mast(d, mid, top)
    front, back, zn = slide(d, mid, m)
    platform(d, long, front)
    screw(d, mid, top, vs, head, shelf, back, zn)
    _, rails, walls, b, a1 = shaft(d, long, up, float(r['tray_high_mm']), head, top, vs)
    door(d, rails, walls['wall out'], b, a1)
    c.axis(n, n, 'base', 'slide', (0, 0, 1), (0, 0, 0), 0, up - LOW, 0, 'M57B', 2, 'brings the tray up, catch nut under the nut', speed=10, accel=50, brake=True, eff=0.19)  # fmt: skip
    return p


def build():
    c = Cell()
    for r in table('inputs/places.csv'):
        lift(c, r)
    return c


def main():
    c = build()
    rows = c.save()
    (HOME / 'data/on_shelf.csv').unlink(missing_ok=True)  # they stand on the floor
    for r in table('inputs/places.csv'):
        own = [q for q in rows if q['name'].startswith(r['place'])]
        print(f"{r['place']}: {len(own)} parts, {sum(q['kg'] for q in own):.0f} kg, US${sum(float(q['usd'] or 0) for q in own):.0f} bought or own motors")  # fmt: skip
    print(f'{len(rows)} parts, {len(c.screws)} screws, {len(c.axes)} axes')


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the lift that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
