"""Holes in the ends of bars on the long mill (finding F155): a bar lies along the bed, and an angle head drills into its ends from the side.

design/LongMill/src/work.py writes these programs like all others: X and Y in the end face, the longer side of the face along X, Z out of the metal. Here they are laid on the bed:
the bar lies on its wider side, on second strips, because the head has to come below the holes. Of two ends the one whose program ends in n lies in front, the other one behind.
A single end lies behind: there the drill at the front of the head works, and the spindle turns the usual way round. Only a bar that is too long for that has it in front. Both drills of a head sit on one shaft, so the one at its back
needs the spindle the other way round. Each end of a bar is a way of its own. After a stop the head goes straight out of the metal, and this end is drilled once more from its beginning.
"""

import math
import re

import neighbours as nb
import probing

# the axes along x and along y of a program and their direction, as VIEW in design/src/programs.py, which writes them. build_cells.py --test compares both
VIEW = {('z', 'n'): ((0, 1), (1, 1)), ('z', 'p'): ((0, 1), (1, -1)), ('y', 'n'): ((0, 1), (2, -1)), ('y', 'p'): ((0, 1), (2, 1)), ('x', 'n'): ((1, 1), (2, 1)), ('x', 'p'): ((1, 1), (2, -1))}  # fmt: skip
NAME = re.compile(r'_([xyz])([pn])\.\w+$')
ORDER = (
    'HC',
    'H2.5',
    'H3.3',
    'H4.2',
    'H4.5',
    'H5.5',
    'H8',
    'HT3',
    'HT4',
    'HT6',
)  # a point for the drills first, a core before its wider drill and before its thread
CLEAR = 4.0  # mm in front of the end of a bar: here a head comes down, goes from hole to hole and goes up
KEEP = 2.0  # mm between the nut of a head and the end of the bar when its drill is all the way in


def axes(name):
    m = NAME.search(name)
    if not m:
        raise ValueError(f'{name}: its name does not say which end of the bar this is')
    return m[1], m[2]


def body(key, size, x, y):
    """The place in the end face, along both other axes of the part, of a point of the program. size: of the block along x and y of the program."""
    (_, sa), (_, sb) = VIEW[key]
    return key, size, x, y, sa, sb


def turn(key, dims):
    """How a program sees its end face: point -> (along the first other axis of the part, along the second). dims: of the part along these two axes.
    The programs of the line put the longer side along X, so a face that is higher than wide is seen turned by a quarter.
    """
    (_, sa), (_, sb) = VIEW[key]
    W, D = dims

    def to(x, y):
        u, v = (W - y, x) if D > W else (x, y)
        return u if sa > 0 else W - u, v if sb > 0 else D - v

    return to


def back(key, dims):
    """The way back: from a place in the part to the point of the program."""
    (_, sa), (_, sb) = VIEW[key]
    W, D = dims

    def to(a, b):
        u, v = a if sa > 0 else W - a, b if sb > 0 else D - b
        return (v, W - u) if D > W else (u, v)

    return to


def behind(q, far, unit='LongMill'):
    """Does the longest angle head come to an end that lies so far back (mm along the bed)? A single end of a longer bar lies in front."""
    v = q['values']
    return (
        v['corner_y'] + far + CLEAR + v['angle_nut'] + max(h[0] for h in v['angle'].values())
        <= q['units'][unit][f'{unit}/Y']['limits'][1]
    )


def lay(names, dims, front=False):
    """Which end lies where: {name: ('front' or 'behind', function from a point of the program to (mm from the left side of the lying bar, mm over its underside))}.
    dims: of the part along both other axes, in their order. front: a single end lies there."""
    keys = {n: axes(n) for n in names}
    if len({k[0] for k in keys.values()}) > 1:
        raise ValueError(f"{' and '.join(names)}: these are not the two ends of one bar")
    if len(set(keys.values())) < len(names):
        raise ValueError(f"{' and '.join(names)}: twice the same end")
    if len(names) == 1 and front:
        return {names[0]: ('front', lambda x, y: (x, y))}
    if len(names) == 1:  # seen from behind, the left side of the bed is on the right
        return {names[0]: ('behind', lambda x, y: (max(dims) - x, y))}
    front, rear = (next(n for n in names if keys[n][1] == s) for s in 'np')
    a, b = turn(keys[rear], dims), back(keys[front], dims)
    return {front: ('front', lambda x, y: (x, y)), rear: ('behind', lambda x, y: b(*a(x, y)))}


def bars(q, one, found, gcode, read_=None):
    """The bars of a load: [dict(f: names, box: (name, x0, y0, x1, y1, top) over the board, up, ends: [(program, front or behind, function, blocks of the heads, size of the end)])]. found, gcode: of jobs.py.
    read_: gives (size, blocks, does the program lie turned) of a program from holes(), for a planner that has no milling programs.
    """
    out = []
    for name in one['programs']:
        f, _, at = name.partition('@')
        x0, y0, wide, long = (float(v) for v in at.split(',')[:4])
        names, read, dims = f.split('+'), {}, None
        for n in names:
            if read_:
                *read[n], turned = read_(n)
            else:
                path = found(one['nc'], n)
                read[n] = gcode(path, q['values']['angle'])
                turned = ' TURNED, BLOCK ' in path.read_text(encoding='ascii', errors='replace')
            x, y, _ = read[n][0]
            if (
                abs(x - wide) > 0.05 or x < y - 0.05
            ):  # an underside of 0.1 mm less than the side would still lie, but nobody would see how
                raise ValueError(f"{one['name']}, {n}: the end of this bar is {x:g} x {y:g} mm, and in the list it lies {wide:g} mm wide")  # fmt: skip
            d = (y, x) if turned else (x, y)
            if dims and max(abs(a - b) for a, b in zip(dims, d)) > 0.05:
                raise ValueError(f"{one['name']}: {f} are not the ends of the same bar")
            dims = d
        up, high = one.get('up', 0), read[names[0]][0][1]
        own = [(n, *w, read[n][1], read[n][0]) for n, w in lay(names, dims, not behind(q, y0 + long)).items()]
        out.append(dict(f=f, box=(f, x0, y0, x0 + wide, y0 + long, up + high), up=up, ends=own))
    return out


def spots(bar, rows, ball, least, may):
    """The touches of one bar as probing.spots() gives them, over the board. rows: {program: {upper side as the program sees it: {x0, x1, y0, y1, top}}} from touch_ends.csv.
    In such a program Z runs along the bar. So its face is the end, which the ball meets from the side, and one of its sides is what the probe meets from above.
    """
    _, x0, y0, _, y1, _ = bar['box']
    up, got, found = bar['up'], {}, {}
    for n, where, to, _, (X, Y, _) in bar['ends']:
        s, face = (1, y1) if where == 'behind' else (-1, y0)
        side = 'y1' if to(0.0, 1.0)[1] > to(0.0, 0.0)[1] else 'y0'
        row = rows[n].get(side) or {}
        if row.get('top'):
            a, b, *deep = (float(v) for v in row['top'].split(':'))
            u, h = to(a, b)
            found[where] = (x0 + u, face - s * sum(deep), 0, s, up + h - ball)
        for f, (nx, ny) in probing.OUT.items():
            if not row.get(f):
                continue
            a, t, d = (float(v) for v in row[f].split(':'))
            x, y = dict(x0=(d, a), x1=(X - d, a), y0=(a, d), y1=(a, Y - d))[f]
            (u, h), (v, k) = to(x, y), to(x + nx, y + ny)
            if round(k - h) == 1:
                got.setdefault('top', (x0 + u, face - s * t, 0, 0, up + h))
            elif k - h > -0.5:
                found.setdefault('left' if v < u else 'right', (x0 + u, face - s * t, round(v - u), 0, up + h - ball))
    found = {n: q for n, q in found.items() if q[4] >= up + (probing.ABOVE if n in probing.ENDS['v'] else least) - 0.01}
    return got | probing.picked({n: q for n, q in found.items() if may(n, q)}, 'v')


def needed(heads, places):
    """The heads of a load in the order in which they work, in groups that the rack holds: [[head, ...], ...]."""
    L = [h for h in ORDER if h in heads]
    if len(L) < len(set(heads)):
        raise ValueError(f"nobody knows the angle head {', '.join(sorted(set(heads) - set(ORDER)))}")
    return [L[i : i + places] for i in range(0, len(L), places)]


def rack(group, usual):
    """Where the heads of this group hang: {head: place from 1}. What usually hangs there stays, and a head that has no place of its own takes that of one that has nothing to do."""
    at = {h: k + 1 for k, h in enumerate(usual) if h in group}
    free = [k + 1 for k, h in enumerate(usual) if h not in group][::-1]
    for h in group:
        if h not in at:
            at[h] = free.pop(0)
    return at


def bodies(head, heads):
    """What moves with this head, from the nose of the spindle: as in neighbours.cutter(), but a head hangs to both sides. head: [out, reach, radius of the drill]."""
    out, _, r = head
    return [
        ('body of the head', 'box', -25.0, -32.0, 25.0, 32.0, -64.0),
        ('nut of the head', 'box', -11.0, -54.0, 11.0, 54.0, -59.0),
        ('drill', 'box', -r, -54.0 - out, r, 54.0 + out, -48.0 - r),
        ('pin of the head', 'box', 12.0, 25.0, 38.0, 58.0, -12.0),
        *heads,
    ]


def strikes(v, bars, stood, i, head, P):
    """'' or what this head would hit on its places P at an end of bar i, in words that follow after the name of its program. bars: the clamps of the load."""
    hang, L = bodies(v['angle'][head], v['heads']), nb.levels(P)
    hit = nb.meets(L, 0.0, hang, [o['box'] for j, o in enumerate(stood) if j != i], v['free_side'], v['free_up'])
    hit += nb.meets(L, 0.0, hang, bars, v['bar_side'], v['bar_up'])
    hit += nb.meets(L, 0.0, [b for b in hang if b[0] != 'drill'], [stood[i]['box']], KEEP - 0.01, v['free_up'])
    if hit:
        what, other, low = max(hit, key=lambda h: h[2])
        return f'while {head} drills, the {what.lower()} comes {low:g} mm too low beside {other}'
    low = min(p[2] for p in P) + min(b[6] for b in hang) - v['free_up'] + v['spoil']
    return '' if low >= 0 else f'{head} comes {-low:.1f} mm too low over the strips. This bar needs second strips'


def place(v, bar, side, to, p, long):
    """Where the nose of the spindle stands with a head of this length while its tip is at the point p of the program. side: front or behind. Its height is that of the axis of the head, as the bodies of a head count from there."""
    (a, h), _, x0, y0, _, y1, _ = to(*p[:2]), *bar['box']
    face, s = (y1, 1) if side == 'behind' else (y0, -1)
    return x0 + a, face + s * (min(p[2], CLEAR) + long), bar['up'] + h + v['angle_axis']


def ways(q, one, unit, head, stood, nodes, quick):
    """The ways of one angle head at all ends of bars of this load: [(way, rpm, program)]. Those behind come first, then the spindle turns the other way round once.
    stood: of bars(). nodes: places over the bed (x, y) where the spindle stood with a head when the list was played. To the first one it came from the rack, from the last one it went back,
    and each way ends at one of them. So after a stop there is always a played way home.
    The setter knows no angle head, so what it told about the last cutter counts for none of these ways: they have no `zero`.
    """
    v, names, load = q['values'], [f'{unit}/{n}' for n in 'XYZ'], one['name']
    lim = q['units'][unit]
    out_, reach, _ = v['angle'][head]
    long, top = v['angle_nut'] + out_, lim[names[2]]['limits'][1]
    todo = []
    for side in ('behind', 'front'):
        for i, bar in enumerate(stood):
            todo += [(side, i, bar, f, to, tools) for f, where, to, tools, _ in bar['ends'] if where == side and any(b['tool'] == head for b in tools)]  # fmt: skip
    out, a = [], (*nodes[0], top)
    for nr, (side, i, bar, f, to, tools) in enumerate(todo, 1):
        s = 1 if side == 'behind' else -1  # so the head stands in front of this end of the bar
        _, x0, y0, _, y1, _ = bar['box']
        face, P, F, speeds, holes = y1 if s > 0 else y0, [], [], set(), []
        for b in tools:
            if b['tool'] != head:
                continue
            speeds.add(b['speed'])
            holes += [to(*p[:2]) for p in b['spots']] or [to(*b['way'][0][:2])]
            for x, y, z, feed in b['way']:
                if -z > min(reach, out_ - KEEP) + 0.01:
                    raise ValueError(
                        f'{load}, {f}: {head} goes {-z:.1f} mm deep and reaches {min(reach, out_ - KEEP):g}'
                    )
                at = place(v, bar, side, to, (x, y, z), long)
                if not P or math.dist(at, P[-1]) > 1e-6:
                    P.append(at)
                    F.append(feed)
        if len(speeds) > 1 or not v['spindle_rpm_min'] - 1 <= max(speeds) <= v['head_rpm'] + 1:
            raise ValueError(f"{load}, {f}: {head} turns with {sorted(speeds)}, and an angle head may do {v['head_rpm']:g} at most")  # fmt: skip
        if why := strikes(v, [tuple(b) for b in one.get('bars', ())], stood, i, head, P):
            raise ValueError(f'{load}, {f}: {why}')
        Z = v['angle_Z'] - v['angle_axis']
        U = [(v['corner_x'] + x, v['corner_y'] + y, z + Z) for x, y, z in P]
        off = v['corner_y'] + face + s * (CLEAR + long)
        e = (*(nodes[-1] if nr == len(todo) else min(nodes, key=lambda n: math.dist(n, (U[-1][0], off)))), top)
        pts = [a, (U[0][0], off, top), (U[0][0], off, U[0][2]), *U, (U[-1][0], off, U[-1][2]), (U[-1][0], off, top), e]
        F = [0, 0, *F, 0, 0, 0]
        same = {k for k in range(2, len(pts) - 1) if math.dist(pts[k], pts[k - 1]) < 1e-6}
        pts, F = ([q for k, q in enumerate(L_) if k not in same] for L_ in (pts, [None, *F]))
        by = v['probe']['shift']  # so much a bar may lie beside its place
        for u in pts:
            for n, z in zip(names, u):
                lo, hi = lim[n]['limits']
                more = 0.0 if n == names[2] else by
                if not lo + more <= z <= hi - more + 0.01 * (n == names[2]):
                    raise ValueError(f'{load}, {f}: {head} would need {n} at {z:.1f}, and this axis ends at {lo:g} and {hi:g}')  # fmt: skip
        feeds, accel = quick(lim, names, pts, F[1:])
        w = dict(names=names, points=pts, feeds=feeds, accel=accel, corner=v['corner'], to=dict(zip(names, e)))  # fmt: skip
        w |= dict(whose=[None, *[[i, 1]] * (len(pts) - 2), None], found=load, whole=1, leave=dict(zip(names, a)))
        w['out'] = [{names[1]: off}, {names[2]: top}, {names[0]: a[0], names[1]: a[1]}]
        w['holes'] = dict(blank=i, axis=names[1], start=off, way=-s, at=[(round(v['corner_x'] + x0 + x, 3), round(bar['up'] + h + v['angle_Z'], 3)) for x, h in dict.fromkeys(holes)])  # fmt: skip
        w['room'] = [
            {n: max(min(p[k] for p in pts) - by, lim[n]['limits'][0]) for k, n in enumerate(names)},
            {n: min(max(p[k] for p in pts) + (by if k < 2 else 0.0), lim[n]['limits'][1]) for k, n in enumerate(names)},
        ]
        out.append((w, max(speeds) * s, f))
        a = e
    return out


# --- the same for the planner of the bed, which has a table and no milling programs ---
def holes(path, angle, gcode):
    """One row of end_holes.csv: what the heads do at this end of a bar."""
    (x, y, _), tools = gcode(path, angle)
    text = path.read_text(encoding='ascii', errors='replace')
    does = []
    for b in tools:
        spots = list(dict.fromkeys(tuple(p[:2]) for p in b['spots'] or b['way'][:1]))
        wide = max(min(math.dist(p[:2], s) for s in spots) for p in b['way'])  # a thread is cut on a small circle
        at = ','.join(f'{u:g}/{w:g}' for u, w in spots)
        does.append(f"{b['tool']}:{-min(p[2] for p in b['way']):g}:{round(wide, 2):g}:{at}")
    return dict(x=x, y=y, turned=int(' TURNED, BLOCK ' in text), heads=' '.join(does))


def reader(rows):
    """read_ of bars() from the rows of end_holes.csv."""
    of = {r['program']: r for r in rows}

    def read(name):
        r, tools = of[name], []
        for text in r['heads'].split():
            head, deep, wide, at = text.split(':')
            c = float(wide)
            spots = [tuple(float(v) for v in p.split('/')) for p in at.split(',')]
            way = []
            for x, y in spots:
                way += [(x, y, CLEAR, 0.0)]
                way += [
                    (x + a, y + b, -float(deep), 0.0) for a, b in ((0, 0), (c, 0), (0, c), (-c, 0), (0, -c), (0, 0))
                ]
                way += [(x, y, CLEAR, 0.0)]
            tools.append(dict(tool=head, speed=0.0, spots=spots, way=way))
        return (float(r['x']), float(r['y']), 0.0), tools, r['turned'] == '1'

    return read


# --- the proof, against the program of the line that wrote where each hole is ---
def rigid(seen):
    """Can one turn of the bar bring all these points of the part to their places on the bed? seen: [(point of the part, place on the bed)]. A mirror is no turn."""
    import numpy as np

    A, B = (np.array([q[k] for q in seen], float) for k in (0, 1))
    a, b = A - A.mean(0), B - B.mean(0)
    U, _, V = np.linalg.svd(a.T @ b)
    R = U @ V
    return bool(np.abs(a @ R - b).max() < 1e-6 and np.linalg.det(R) > 0.5)


def test():
    import pathlib
    import random
    import sys

    sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / 'src'))
    import programs

    R, seen = random.Random(3), []

    def way(names, size, one_turn=None, front=False):
        """Points of both ends of a bar, once in the drawing and once where they lie. The bar may be one of a long one: along runs from the front end to the one behind."""
        k = 'xyz'.index(axes(names[0])[0])
        others, out = [i for i in range(3) if i != k], []
        dims = [size[i] for i in others]
        for n, (where, to) in lay(names, dims, front).items():
            key = axes(n)[0], 1 if axes(n)[1] == 'p' else -1
            for _ in range(4):
                p = [R.uniform(0, v) for v in size]
                deep = R.uniform(0, 30)
                p[k] = (
                    deep if key[1] > 0 else size[k] - deep
                )  # the letter says which way the drill goes: with p it comes in at the low end
                x, y = programs.flat_xy(p, key, [0.0] * 3, size)
                if one_turn == 'mirror' and where == 'behind':
                    x = max(dims) - x
                if one_turn == 'upside down' and where == 'behind':
                    x, y = max(dims) - x, min(dims) - y
                a, h = to(x, y)
                out.append((p, (a, size[k] - deep if where == 'behind' else deep, h)))
        return out

    both = [[f'B_{a}{s}.nc' for s in 'np'] for a in 'xyz']
    sizes = [(700.0, 80.0, 40.0), (700.0, 40.0, 80.0)]
    shape = lambda k, q: [*q[1 : k + 1], q[0], *q[k + 1 :]]  # noqa: E731. The long side runs along this axis
    seen.append(('VIEW is that of the programs of the line', {(a, -1 if s == 'n' else 1): v for (a, s), v in VIEW.items()} == programs.VIEW))  # fmt: skip
    good = [rigid(way(N, shape(k, q))) for k, N in enumerate(both) for q in sizes for _ in range(20)]
    seen.append((f'{len(good)} bars: both ends belong to one bar that was only turned', all(good)))
    one = [
        rigid(way([n], shape(k, q), front=f))
        for k, N in enumerate(both)
        for n in N
        for q in sizes
        for f in (False, True)
        for _ in range(10)
    ]
    seen.append((f'{len(one)} bars with holes in one end', all(one)))
    inside = [0 <= h <= 40.0 and 0 <= a <= 80.0 for k, N in enumerate(both) for q in sizes for _, (a, _, h) in way(N, shape(k, q))]  # fmt: skip
    seen.append(('they lie on their wider side', all(inside)))
    for what in ('mirror', 'upside down'):
        bad = [rigid(way(N, shape(k, q), what)) for k, N in enumerate(both) for q in sizes]
        seen.append((f'planted: the end behind as {what}', not any(bad)))
    for what, names in (('two ends of different axes', ['A_xn.nc', 'A_zp.nc']), ('twice the same end', ['A_xn.nc', 'B_xn.nc'])):  # fmt: skip
        try:
            lay(names, (80.0, 40.0))
            seen.append((f'planted: {what}', False))
        except ValueError:
            seen.append((f'planted: {what}', True))
    usual = [f'H{i}' for i in range(8)]
    at = rack(['H3', 'X1', 'H7', 'X2'], usual)
    seen.append(('a head without a place takes one whose head has nothing to do', at['H3'] == 4 and at['H7'] == 8 and len(set(at.values())) == 4))  # fmt: skip
    for what, ok in seen:
        print(f"  {'yes' if ok else 'NO '} {what}")
    print(f'ends.py: {sum(ok for _, ok in seen)} of {len(seen)} right')
    return not all(ok for _, ok in seen)


if __name__ == '__main__':
    import sys

    sys.exit(test())
