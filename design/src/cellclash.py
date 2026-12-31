"""Looks for parts of a cell that stand in each other, screws that miss, parts that nothing holds, and plays all moves.

python design/src/cellclash.py [Cell ...] [--still] [--test]. Reads the tables of design/<Cell>/data and shares no code
with the scripts that wrote them. It asks the same questions as the model motorcell in verify/, for computers that
cannot run that program: two bodies collide if a point of a fine grid in the space that two of their shapes share lies more than
0.12 mm inside both. In inputs/may_touch.csv a name also stands for all names that begin with it: Jaw pad for Jaw pad 2. With = before it, it
stands for this one body: =Cutter is the cone, not the motor of the cutter. --still leaves the moves out. --test plants faults, each of them has to be noticed.
The cables and hoses of data/loops.csv bend while the cell plays its moves, and they are looked at like bodies.
"""

import csv
import math
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

import cellsets
import lightparts
import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[1]
CELLS = cellsets.ALL
REACH = 8.0  # mm between a part and what holds it: a washer, felt, or a belt that is drawn as a straight strip
TIGHT, GRID, STEP = 0.12, 11, 5.0  # mm, points a side, mm between two looks
I3 = np.eye(3)
F = (np.arange(GRID) + 0.5) / GRID
UNIT = np.stack(np.meshgrid(F, F, F, indexing='ij'), -1).reshape(-1, 3)


def rows(cell, name):
    path = HOME / cell / name
    if not path.exists():
        return []
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


# bodies of a tool holder: {name: (radius, mm of its upper and lower end below the nose)}. The control program of the mills reads the same table
HELD = {
    r['body']: tuple(float(r[k]) for k in ('radius_mm', 'from_mm', 'to_mm')) for r in rows('Mill', 'inputs/holder.csv')
}


def three(text):
    return np.array([float(v) for v in text.split()])


class Shape:
    def __init__(s, kind, lo, hi, r=0.0, inner=0.0):
        s.rod, s.a, s.b, s.r, s.inner = kind != 'box', np.array(lo, float), np.array(hi, float), r, inner
        s.lo, s.hi = s.a, s.b
        if s.rod:
            v = s.b - s.a
            s.long = float(np.linalg.norm(v))
            s.way = v / s.long
            side = r * np.sqrt(np.clip(1 - s.way**2, 0, None))
            s.lo, s.hi = np.minimum(s.a, s.b) - side, np.maximum(s.a, s.b) + side

    def has(s, P, tight):
        if not s.rod:
            return ((P > s.a + tight) & (P < s.b - tight)).all(1)
        v = P - s.a
        t = v @ s.way
        away = np.sqrt(np.maximum((v * v).sum(1) - t * t, 0))
        ok = (t > tight) & (t < s.long - tight) & (away < s.r - tight)
        return ok & (away > s.inner + tight) if s.inner else ok


class Lanes:
    """The free lanes in the slots of a stator, round a line along z. The first tooth points along x. It only cuts."""

    def __init__(s, x, y, slots, half, deep):
        s.x, s.y, s.step, s.half, s.deep = x, y, 2 * math.pi / slots, half, deep
        s.lo, s.hi = np.full(3, -np.inf), np.full(3, np.inf)

    def has(s, P, tight):
        x, y = P[:, 0] - s.x, P[:, 1] - s.y
        turn, r = np.arctan2(y, x) % s.step - s.step / 2, np.hypot(x, y)
        return (r * np.cos(turn) < s.deep - tight) & (np.abs(r * np.sin(turn)) < s.half - tight)


class Body:
    def __init__(s, name, group, add, cut):
        s.name, s.group, s.add, s.cut = name, group, add, cut
        s.each = np.array([q.lo for q in add]), np.array([q.hi for q in add])
        s.lo, s.hi = s.each[0].min(0), s.each[1].max(0)

    def has(s, P, tight=0.0):
        on = np.zeros(len(P), bool)
        for q in s.add:
            on |= q.has(P, tight)
        if on.any():
            for q in s.cut:
                on &= ~q.has(P, -tight)
        return on


def solid(text):
    """A body from a text such as `box 0 0 0 9 9 9` or `rod 0 0 0 9 0 0 4`."""
    kind, *v = text.split(' ')
    v = [float(x) for x in v]
    return Shape(kind, v[:3], v[3:6], v[6] if kind == 'rod' else 0)


def turned(way, at, degrees):
    a = math.radians(degrees)
    x, y, z = way
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    m = I3 * math.cos(a) + k * math.sin(a) + np.outer(way, way) * (1 - math.cos(a))
    return m, at - m @ at


def after(outer, inner):
    return outer[0] @ inner[0], outer[0] @ inner[1] + outer[1]


def bounds(pose, lo, hi):
    c, e = (lo + hi) / 2 @ pose[0].T + pose[1], (hi - lo) / 2 @ np.abs(pose[0]).T
    return c - e, c + e


def common(a, pa, b, pb):
    """For each shape of a and each shape of b that share a room: (points of a fine grid there, which of them lie in both bodies, size of the room).
    It goes shape by shape. One grid over the common room of two whole bodies has its points up to some centimetres apart, and a thin overlap slips through between them.
    """
    (alo, ahi), (blo, bhi) = bounds(pa, a.lo, a.hi), bounds(pb, b.lo, b.hi)
    if (np.minimum(ahi, bhi) - np.maximum(alo, blo) < 2 * TIGHT).any():
        return
    (alo, ahi), (blo, bhi) = bounds(pa, *a.each), bounds(pb, *b.each)
    lo, hi = np.maximum(alo[:, None], blo[None]), np.minimum(ahi[:, None], bhi[None])
    for i, j in np.argwhere((hi - lo >= 2 * TIGHT).all(2)):
        wide = (hi - lo)[i, j]
        P = lo[i, j] + wide * UNIT
        A, B = (P - pa[1]) @ pa[0], (P - pb[1]) @ pb[0]
        on = a.add[i].has(A, TIGHT)
        if on.any():
            on &= b.add[j].has(B, TIGHT)
        for body, Q in ((a, A), (b, B)):
            for q in body.cut:
                if not on.any():
                    break
                on &= ~q.has(Q, -TIGHT)
        if on.any():
            yield P, on, wide


def clash(a, pa, b, pb):
    """A point that lies in both bodies, or None."""
    return next((P[on][0] for P, on, _ in common(a, pa, b, pb)), None)


class Axis:
    def __init__(s, r):
        s.name, s.group, s.on, s.turns = r['axis'], r['group'], r['on'], r['kind'] == 'turn'
        s.way, s.at = three(r['way']), three(r['at'])
        s.low, s.high, s.home = float(r['low']), float(r['high']), float(r['home'])


class Cell:
    def __init__(s, name, change=None):
        s.name = name
        T = {k: rows(name, f'data/{k}.csv') for k in ('parts', 'shapes', 'screws', 'held', 'axes', 'around')}
        if change:
            change(T)
        s.T = T
        by = {r['no']: Body(r['name'], r['group'], [Shape('box', (0,) * 3, (1,) * 3)], []) for r in T['parts']}
        for b in by.values():
            b.add = []
        for r in T['shapes']:
            q = Shape(r['shape'], [float(r[k]) for k in ('x0', 'y0', 'z0')], [float(r[k]) for k in ('x1', 'y1', 'z1')], float(r['r'] or 0), float(r['inner'] or 0))  # fmt: skip
            (by[r['no']].add if r['what'] == 'add' else by[r['no']].cut).append(q)
        s.parts = [Body(b.name, b.group, b.add, b.cut) for b in by.values()]
        s.by = {b.name: b for b in s.parts}
        s.make = {r['name']: r['make'] for r in T['parts']}
        s.axes = [Axis(r) for r in T['axes']]
        s.number = {a.name: i for i, a in enumerate(s.axes)}
        s.carries = {a.group: i for i, a in enumerate(s.axes)}
        s.home = [a.home for a in s.axes]
        s.may = [(r['a'], r['b']) for r in rows(name, 'inputs/may_touch.csv')]

    def pose(s, group, at, known=None):
        known = {} if known is None else known
        if group not in known:
            i = s.carries.get(group)
            if i is None:
                known[group] = (I3, np.zeros(3))
            else:
                a = s.axes[i]
                own = turned(a.way, a.at, at[i]) if a.turns else (I3, a.way * at[i])
                known[group] = after(s.pose(a.on, at, known), own)
        return known[group]

    def values(s, text):
        return [(s.number[k], float(v)) for k, v in (q.split('=') for q in text.split(';') if '=' in q)]

    def allowed(s, a, b):
        fits = lambda n, rule: rule == '*' or n == rule or n.startswith(rule + ' ') or '=' + n == rule
        return any(fits(a, p) and fits(b, q) or fits(b, p) and fits(a, q) for p, q in s.may)


def pairs(lo, hi, other_lo, other_hi):
    """Numbers of the boxes that share a space."""
    on = np.ones((len(lo), len(other_lo)), bool)
    for k in range(3):
        on &= (lo[:, None, k] < other_hi[None, :, k] - TIGHT) & (other_lo[None, :, k] < hi[:, None, k] - TIGHT)
    return np.argwhere(on)


def standing(c):
    known = {}
    poses = [c.pose(b.group, c.home, known) for b in c.parts]
    lo, hi = map(np.array, zip(*(bounds(p, b.lo, b.hi) for p, b in zip(poses, c.parts))))
    bad = []
    for i, j in pairs(lo, hi, lo, hi):
        if i < j and not c.allowed(c.parts[i].name, c.parts[j].name):
            p = clash(c.parts[i], poses[i], c.parts[j], poses[j])
            if p is not None:
                bad.append(f'{c.parts[i].name} in {c.parts[j].name} at {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}')
    return bad


def screws(c):
    bad, lines = [], []
    lo, hi = np.array([b.lo for b in c.parts]), np.array([b.hi for b in c.parts])
    T = (np.arange(-20, 1200) + 0.5) * 0.1
    for r in c.T['screws']:
        at, way = np.array([float(r[k]) for k in 'xyz']), three(r['way'])
        dia, long, sink = float(r['size'].lstrip('M')), float(r['long']), float(r['sink'])
        names = r['parts'].split(' + ')
        who = f'{r["size"]}x{r["long"]} {r["parts"]}'
        spans = []
        for n in names:
            on = c.by[n].has(at + T[:, None] * way)
            spans.append((T[on][0] - 0.05, T[on][-1] + 0.05) if on.any() else None)
        if None in spans:
            bad.append(f'{who}: passes beside {names[spans.index(None)]}')
            continue
        if abs(spans[0][0]) > 0.3:
            bad.append(f'{who}: its head stands {spans[0][0]:.1f} mm off')
        outer = spans[:1]
        for q in spans[1:]:
            if q[0] < outer[-1][0] - 0.3 or q[1] > outer[-1][1] + 0.3:
                outer.append(q)
        gaps = [q[0] - p[1] for p, q in zip(outer, outer[1:])]
        if len(outer) < len(
            spans
        ):  # a plug in a tube: the screw has to stand in metal all the way, or it would squeeze the tube
            t = T[(T > spans[0][0]) & (T < min(sink + long, spans[-1][1]))]
            empty = ~np.any([c.by[n].has(at + t[:, None] * way) for n in names], 0)
            gaps.append(empty.sum() * 0.1)
        if any(abs(g) > 0.3 for g in gaps):
            bad.append(f'{who}: gap of {", ".join(f"{g:.1f}" for g in gaps)} mm between the parts')
            continue
        last, tip = spans[-1], sink + long
        bite = min(tip, last[1]) - last[0]
        if bite < (0.95 if c.make[names[-1]] == 'buy' else 1.35) * dia:
            bad.append(f'{who}: only {bite:.1f} mm of thread')
        if tip > last[1] + 0.5:
            bad.append(f'{who}: {tip - last[1]:.1f} mm too long')
        P = at + np.arange(sink, tip - 0.3, 1.0)[:, None] * way
        near = ((lo < P.max(0) + 0.1) & (hi > P.min(0) - 0.1)).all(1)
        for i in np.flatnonzero(near):
            if c.parts[i].name not in names and c.parts[i].has(P, 0.05).any():
                bad.append(f'{who}: goes into {c.parts[i].name}')
        lines.append((at + way * sink, at + way * tip, dia / 2, who))
    if lines:
        A, B = np.array([q[0] for q in lines]), np.array([q[1] for q in lines])
        lo, hi = np.minimum(A, B) - 6, np.maximum(A, B) + 6
        f = np.arange(25) / 24
        for i, j in pairs(lo, hi, lo, hi):
            if i < j:
                P, Q = A[i] + (B[i] - A[i]) * f[:, None], A[j] + (B[j] - A[j]) * f[:, None]
                near = np.sqrt(((P[:, None] - Q[None]) ** 2).sum(2)).min()
                if near < lines[i][2] + lines[j][2] + 0.2:
                    bad.append(f'{lines[i][3]} meets {lines[j][3]}')
    return bad


def tubes():
    """The steel of the frame as it is built. Its tubes are up to 10 mm wider than the solid bars in the calculation of the line, whose places data/frame_source.json has."""
    if not TUBES:
        L = lightparts.Lists()
        for i, r in L.src.items():
            (lo, size, wall), inside = L.box[i], []
            if r[7] == 'steel':
                lo, hi = np.array(lo, float), np.array(lo, float) + size
                if wall:  # a tube is open from end to end
                    k = int(np.argmax(size))
                    t = np.where(np.arange(3) == k, -1.0, wall)
                    inside = [Shape('box', lo + t, hi - t)]
                TUBES.append(Body(f'{r[0]} {i}', '', [Shape('box', lo, hi)], inside))
    return TUBES


TUBES = []


def frame(c):
    """Parts that stand in a tube of the frame, and tubes that the tables of the cell do not know, so that no move was played against them."""
    if c.name == 'LongMill':  # it stands beside the line
        return []
    known = {}
    poses = [c.pose(b.group, c.home, known) for b in c.parts]
    lo, hi = map(np.array, zip(*(bounds(p, b.lo, b.hi) for p, b in zip(poses, c.parts))))
    around = np.array([[float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1')] for r in c.T['around']])
    bad = []
    for t in tubes():
        near = np.nonzero((lo < t.hi - TIGHT).all(1) & (hi > t.lo + TIGHT).all(1))[0]
        for i in near:
            p = clash(c.parts[i], poses[i], t, (I3, np.zeros(3)))
            if p is not None:
                bad.append(f'{c.parts[i].name} stands in the {t.name} of the frame at {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}')
        if len(near):  # it passes through the room of a part, so the cell has to know it there
            a, b = np.maximum(t.lo, lo[near].min(0)), np.minimum(t.hi, hi[near].max(0))
            P = a + (b - a) * UNIT[:: GRID // 2]
            on = ((P[:, None] >= around[None, :, :3] - 0.1) & (P[:, None] <= around[None, :, 3:] + 0.1)).all(2).any(1)
            if not on.all():
                q = P[~on][0]
                bad.append(f'around.csv does not know the {t.name} of the frame at {q[0]:.0f} {q[1]:.0f} {q[2]:.0f}')
    return bad


def loose(c):
    near = {}  # who holds whom. A bearing holds the shaft by its shoulder, but the shaft holds no bearing and no block
    ties = [(*q, True) for r in c.T['screws'] for n in [r['parts'].split(' + ')] for q in zip(n, n[1:])]
    for a, b, both in ties + [(r['by'], r['part'], 'shoulder' not in r['how']) for r in c.T['held']]:
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).extend([a] if both else [])
    seen, todo = {'shelf', 'floor'}, ['shelf', 'floor']
    while todo:
        new = [n for n in near.get(todo.pop(), []) if n not in seen]
        seen |= set(new)
        todo += new
    far = []  # said to be held by something that it does not come near
    for r in c.T['held']:
        if r['part'] in c.by and r['by'] in c.by:
            (a, b), (d, e) = c.by[r['part']].each, c.by[r['by']].each
            gap = np.linalg.norm(np.maximum(0, np.maximum(a[:, None] - e, d - b[:, None])), axis=2).min()
            if gap > REACH:
                far.append(f"{r['part']} is {gap:.0f} mm away from {r['by']}, which should hold it")
    return (
        [f'nothing holds {b.name}' for b in c.parts if b.name not in seen]
        + [f'{n} is no part' for n in sorted(seen - {'shelf', 'floor'}) if n not in c.by]
        + far
    )


def piece(name, r, p):
    """The body of a work piece that stands on p."""
    f = lambda k: float(r.get(k) or 0)
    block = lambda x, y0, y1, z0, z1: Shape('box', p + (-x, y0, z0), p + (x, y1, z1))
    bar = lambda r_, z0, z1: Shape('rod', p + (0, 0, z0), p + (0, 0, z1), r_)
    kind = r['shape']
    if kind == 'bodies':
        return Body(name, '', [solid(t) for t in r['bodies'].split('|')], [])
    if kind == 'pallet':
        x, y, high, edge, g = f('x') / 2, f('y') / 2, f('high'), f('edge'), f('groove')
        add = [block(x, -y, y, 0, high - edge), block(x - 14.5, -y, y, high - edge, high)]
        return Body(name, '', add, [block(131, g - 5.3, g + 5.3, -1, 6)])
    if kind == 'work':
        x, y = f('x') / 2, f('y') / 2
        return Body(name, '', [block(x, f('strip') - y, y, 0, f('high')), block(x, -y, f('strip') - y, 0, f('low'))], [])  # fmt: skip
    if kind in ('tool', 'corner'):
        cone, holder, long, neck = f('cone'), f('holder'), f('long'), f('reach') - f('long')
        if kind == 'tool':
            add = [*(bar(r_, -low, -up) for r_, up, low in HELD.values()), bar(f('r'), -long, neck)]
            if neck < -holder:
                add.append(bar(f('shank'), neck, -holder))
        else:
            side = lambda r_, y0, y1: Shape('rod', p + (0, y0, -48), p + (0, y1, -48), r_)
            add = [
                block(25, -32, 32, -64, -36.5), block(22, -32, 32, -36.5, -27.5), block(25, -32, 32, -27.5, -4),
                bar(HELD['ring'][0], -4, -HELD['ring'][1]), side(11, 32, 54), side(11, -54, -32), side(f('r'), 54, long), side(f('r'), -long, -54),
                Shape('rod', p + (25, 49, -4), p + (25, 49, 16), 4), Shape('box', p + (12, 25, -12), p + (38, 58, -4)),
            ]  # fmt: skip
        return Body(name, '', add + ([bar(10, -1, cone)] if cone > 0 else []), [])
    h, high, inner, head = f('half'), f('high'), f('inner'), f('head')
    add, cut = [block(h, -h, h, 0, high) if kind == 'square' else bar(h, 0, high)], []
    if inner:
        cut.append(bar(inner, -9, high + 9))
    if head:
        add.append(Shape('rod', p + (0, 0, -head), p + (0, 0, high + head), f('deep'), f('lip')))
    if f('slots'):
        cut.append(Lanes(p[0], p[1], f('slots'), f('lane'), f('deep')))
    return Body(name, '', add, cut)


def bundles(name):
    """The cables and hoses that bend beside a moving group: Control/loops.py gives their boxes for every place."""
    if str(HOME / 'Control') not in sys.path:
        sys.path.append(str(HOME / 'Control'))
    from loops import Loop

    at = {r['group']: three(r['at']) for r in rows(name, 'data/axes.csv') if r['kind'] == 'turn'}
    return [Loop(r, at.get(r['group'])) for r in rows(name, 'data/loops.csv')]


def far_out(c, a):
    """Largest distance of a body from the line round which its axis turns, with a piece in the hand."""
    groups = [a.group]
    for g in groups:
        groups += [x.group for x in c.axes if x.on == g]
    m, t = c.pose(a.on, c.home)
    line, way, far = m @ a.at + t, m @ a.way, 30.0
    for b in c.parts:
        if b.group in groups:
            lo, hi = bounds(c.pose(b.group, c.home), b.lo, b.hi)
            for q in range(8):
                v = np.where([q >> i & 1 for i in range(3)], hi, lo) - line
                far = max(far, math.sqrt(max(v @ v - (v @ way) ** 2, 0)))
    return far


class Play:
    """Plays the moves of one program. busy: the tools of the other stations stand where they are most in the way."""

    def __init__(s, c, motor, busy, moves=None, sizes=None, loops=None):
        """moves, sizes, loops: rows that are not in the files of the cell, for programs that somebody has just made."""
        s.loops, s.bent = bundles(c.name) if loops is None else loops, {}
        s.moves = rows(c.name, 'data/moves.csv') if moves is None else moves
        s.sizes = rows(c.name, 'data/pieces.csv') if sizes is None else sizes
        s.c, s.motor, s.bodies, s.pieces = c, motor, {b.name: b for b in c.parts}, {}
        around = [Body(f'{r["of"]} of the factory', '', [Shape('box', [float(r[k]) for k in ('x0', 'y0', 'z0')], [float(r[k]) for k in ('x1', 'y1', 'z1')])], []) for r in c.T['around']]  # fmt: skip
        s.around, s.known, s.last = around, {}, {}
        s.alo, s.ahi = (np.array([getattr(b, k) for b in around]).reshape(-1, 3) for k in ('lo', 'hi'))
        s.hits, s.beyond, s.empty, s.poses, s.may = {}, set(), set(), 0, {}
        s.stand()
        s.run(busy)

    def stand(s):
        s.names = [n for n, b in s.bodies.items()]
        s.groups = np.array([b.group for b in s.bodies.values()])
        s.lo, s.hi = (np.array([getattr(b, k) for b in s.bodies.values()]) for k in ('lo', 'hi'))
        s.last = {}

    def run(s, busy):
        c, at, sizes = s.c, list(s.c.home), s.sizes
        work = [(r['station'], c.values(r['to'])) for r in rows(c.name, 'data/busy.csv') if r['motor'] == s.motor]
        reach = [math.radians(far_out(c, a)) if a.turns else 1.0 for a in c.axes]
        for r in s.moves:
            if r['motor'] != s.motor:
                continue
            when, to = f'{s.motor} {r["station"]}: {r["what"]}', c.values(r['to'])
            for k, v in to:
                a = c.axes[k]
                if v < a.low - 0.01 or v > a.high + 0.01:
                    s.beyond.add(f'{when}: {a.name} to {v:.1f} but it ends at {a.low:g} and {a.high:g}')
            if to and (not busy or any(c.axes[k].name.startswith('Runner') for k, _ in to)):
                way = max((min(abs(v - at[k]), 360) if c.axes[k].turns else abs(v - at[k])) * reach[k] for k, v in to)
                n = max(1, math.ceil(way / STEP))
                for q in range(1, n + 1):
                    now = list(at)
                    for k, v in to:
                        now[k] += (v - at[k]) * q / n
                    if busy:
                        for station, places in work:
                            if station != r['station']:
                                for k, v in places:
                                    now[k] = v
                    s.look(now, when)
            for k, v in to:
                at[k] = v
            if r['act'] == 'fit':
                old = s.bodies[r['piece']]
                s.bodies[r['piece']] = Body(old.name, old.group, [solid(t) for t in r['by'].split('|')], [])
                s.known.clear()
                s.stand()
            elif r['act'] in ('make', 'gone', 'take', 'put'):
                s.event(r, sizes, at, when)

    def hit(s, a, b, p, when):
        if not s.c.allowed(a, b):
            s.hits.setdefault(f'{a} hits {b}', f'{when} at {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}')

    def meet(s, a, pa, b, pb, turn):
        if a.name in s.pieces or b.name in s.pieces:
            return clash(a, pa, b, pb)
        key = a.name, b.name, turn, *np.round(pa[0].T @ (pb[1] - pa[1]), 3)
        if key not in s.known:
            s.known[key] = clash(a, pa, b, pb)
        return s.known[key]

    def look(s, at, when):
        s.poses += 1
        pose, first = {}, not s.last
        if first:  # pieces come and go, so the list of bodies is made again
            s.all = [
                (s.bodies[n], g, None) for n, g in zip(s.names, s.groups) if n not in s.pieces and g not in s.pieces
            ]
            s.all += [(b, g, own) for b, g, own in s.pieces.values()]
            s.of = sorted({q[1] for q in s.all})
            s.group = np.array([s.of.index(q[1]) for q in s.all])
            s.size = len(s.all) - len(s.pieces)
            s.raw = np.array([(q[0].lo, q[0].hi) for q in s.all])
            s.wlo, s.whi = np.empty((len(s.all), 3)), np.empty((len(s.all), 3))
        moved = []
        for n, g in enumerate(s.of):
            p = s.c.pose(g, at, pose)
            if first or not (np.array_equal(p[0], s.last[g][0]) and np.array_equal(p[1], s.last[g][1])):
                moved.append(n)
                on = np.flatnonzero(s.group[: s.size] == n)
                s.wlo[on], s.whi[on] = bounds(p, s.raw[on, 0], s.raw[on, 1])
                for i in range(s.size, len(s.all)):
                    if s.group[i] == n:
                        s.wlo[i], s.whi[i] = bounds(after(p, s.all[i][2]), *s.raw[i])
        goes = np.isin(s.group, moved)
        A = np.flatnonzero(goes)
        near = pairs(s.wlo[A], s.whi[A], s.wlo, s.whi)
        near[:, 0] = A[near[:, 0]]
        a, b = near.T
        near = near[(s.group[a] != s.group[b]) & ~(goes[b] & (b < a))]
        place = lambda i: pose[s.all[i][1]] if s.all[i][2] is None else after(pose[s.all[i][1]], s.all[i][2])
        turn = {g: tuple(np.round(p[0], 5).ravel()) for g, p in pose.items()}
        for i, j in near:
            a, b = s.all[i], s.all[j]
            if not s.fine(a[0].name, b[0].name):
                p = s.meet(a[0], place(i), b[0], place(j), (turn[a[1]], turn[b[1]]))
                if p is not None:
                    s.hit(a[0].name, b[0].name, p, when)
        if len(s.around):
            for i, j in pairs(s.wlo[A], s.whi[A], s.alo, s.ahi):
                p = s.meet(s.all[A[i]][0], place(A[i]), s.around[j], (I3, np.zeros(3)), (turn[s.all[A[i]][1]], int(j)))
                if p is not None:
                    s.hit(s.all[A[i]][0].name, s.around[j].name, p, when)
        s.bend(at, pose, goes, place, first, when)
        s.last = pose

    def bend(s, at, pose, goes, place, first, when):
        """Looks at the cables that bend, and at those that stand still beside something that moves."""
        known, now = dict(pose), []
        for n, q in enumerate(s.loops):
            own, on = s.c.pose(q.group, at, known), s.c.pose(q.on, at, known)
            key = n, *np.round(on[0].T @ own[0], 4).ravel(), *np.round(on[0].T @ (own[1] - on[1]), 2)
            if key not in s.bent:
                s.bent[key] = Body(q.name, q.on, [Shape('box', a, b) for a, b in q.boxes(own, on)], [])
            b = s.bent[key]
            now.append((key, on, b, *bounds(on, b.lo, b.hi)))
        was, s.were = {} if first else s.were, {w[0][0]: (w[0], w[1]) for w in now}
        for n, (key, on, b, lo, hi) in enumerate(now):
            same = lambda w: w is not None and w[0] == key and all(map(np.array_equal, w[1], on))
            moved = not same(was.get(n))
            near = (np.minimum(s.whi, hi) - np.maximum(s.wlo, lo) > 2 * TIGHT).all(1) & (moved | goes)
            other = [(s.all[i][0], place(i)) for i in np.flatnonzero(near)]
            if moved:
                far = (np.minimum(s.ahi, hi) - np.maximum(s.alo, lo) > 2 * TIGHT).all(1)
                other += [(s.around[i], (I3, np.zeros(3))) for i in np.flatnonzero(far)]
                other += [(w[2], w[1]) for w in now if w[0][0] != n and (np.minimum(w[4], hi) - np.maximum(w[3], lo) > 2 * TIGHT).all()]  # fmt: skip
            for a, there in other:
                if not s.fine(a.name, b.name):
                    p = clash(a, there, b, on)
                    if p is not None:
                        s.hit(a.name, b.name, p, when)

    def fine(s, a, b):
        if (a, b) not in s.may:
            s.may[a, b] = s.c.allowed(a, b)
        return s.may[a, b]

    def event(s, r, sizes, at, when):
        name, c, pose = r['piece'], s.c, {}
        zero = I3, np.zeros(3)
        if r['act'] == 'make':
            size = next(q for q in sizes if q['motor'] == r['motor'] and q['piece'] == name)
            s.pieces[name] = [piece(name, size, three(r['by']) if r['by'] else np.zeros(3)), 'base', zero]
        elif r['act'] == 'gone':
            s.pieces.pop(name, None)
            s.last = {}
            return
        else:
            if name.startswith('carrier') and name not in s.pieces:
                s.pieces[name] = [next(b for b in s.bodies.values() if b.group == name), 'base', zero]
            q = s.pieces[name]
            world = after(c.pose(q[1], at, pose), q[2])
            q[1] = 'hand' if r['act'] == 'take' else r['by']
            m, t = c.pose(q[1], at, pose)
            q[2] = m.T @ world[0], m.T @ (world[1] - t)
            if r['act'] == 'take' and 'plug' not in r['what']:
                s.grip(q[0], at, world, when)
        b, g, own = s.pieces[name]
        base = c.pose(g, at, pose)
        for n, h in zip(s.names, s.groups):
            if h == g and n != b.name:
                p = clash(b, after(base, own), s.bodies[n], base)
                if p is not None:
                    s.hit(name, n, p, when)
        s.last = {}

    def grip(s, b, at, world, when):
        lo, hi = bounds(world, b.lo, b.hi)
        half = (hi[0] - lo[0]) / 2
        if b.name.startswith('Carrier'):
            lo, half = np.array([lo[0], lo[1], hi[2] - 26]), 14.0
        mid = (lo + hi) / 2
        for f in s.bodies.values():
            if f.name.startswith('Finger') and 'foot' not in f.name:
                x, y = bounds(s.c.pose(f.group, at), f.lo, f.hi)
                off = (x + y) / 2 - mid
                i = 0 if abs(off[0]) > abs(off[1]) else 1
                gap = (x[i] - mid[i] if x[i] > mid[i] else mid[i] - y[i]) - half
                deep = min(hi[2], y[2]) - max(lo[2], x[2])
                if abs(gap) > 0.5 or deep < 4 or abs(off[1 - i]) > 1:
                    s.empty.add(f'{when}: gap {gap:.1f} mm and {deep:.0f} mm deep')


def played(job):
    name, motor, busy = job
    p = Play(Cell(name), motor, busy)
    return p.hits, p.beyond, p.empty, p.poses


def check(name, still, pool):
    c = Cell(name)
    found = {'in each other': standing(c), 'screws': screws(c), 'held': loose(c), 'frame': frame(c)}
    poses = 0
    if not still:
        motors = list(dict.fromkeys(r['motor'] for r in rows(name, 'data/moves.csv')))
        ways = (False, True) if rows(name, 'data/busy.csv') else (False,)
        hits, beyond, empty = {}, set(), set()
        for h, b, e, n in pool.map(played, [(name, m, w) for m in motors for w in ways]):
            hits.update(h)
            beyond |= b
            empty |= e
            poses += n
        found |= {
            'moves': [f'{k} ({v})' for k, v in hits.items()],
            'beyond the end': sorted(beyond),
            'empty grip': sorted(empty) if any(b.name == 'Finger' for b in c.parts) else [],
        }
    said = ', '.join(f'{k} {len(v)}' for k, v in found.items())
    print(f'{name}: {len(c.parts)} parts, {len(c.T["screws"])} screws, {poses} positions. {said}', flush=True)
    for k, v in found.items():
        for line in v[:60]:
            print(f'    {k}: {line}')
    return sum(map(len, found.values()))


def test(name):
    """Plants faults in the tables of a cell. Each has to add a line to the right list."""

    def nudge(T):  # parts of a weld may stand in each other
        weld = {r[k] for r in T['held'] if 'weld' in r['how'] for k in ('part', 'by')}
        r = next(r for r in T['shapes'] if r['shape'] == 'box' and float(r['x1']) - float(r['x0']) > 60 and r['name'] not in weld)  # fmt: skip
        for k in ('x1', 'z1'):
            r[k] = str(float(r[k]) + 3)

    def short(T):
        T['screws'][5]['long'] = '6'

    def long(T):
        T['screws'][5]['long'] = '118'

    def aside(T):
        r = T['screws'][8]
        k = 'xyz'[next(i for i, w in enumerate(r['way'].split()) if float(w) == 0)]
        r[k] = str(float(r[k]) + 5000)

    def cross(T):
        T['screws'].append(dict(T['screws'][3]))

    def free(T):
        T['held'][:] = [r for r in T['held'] if 'motor' not in r['part'].lower() and 'motor' not in r['by'].lower()]

    def far(T):  # the words name a part at the other end of the cell
        at = {r['name']: float(r['x0']) + float(r['y0']) for r in T['shapes'] if r['what'] == 'add'}
        r = next(r for r in T['held'] if r['part'] in at and r['by'] in at)
        r['by'] = max(at, key=lambda n: abs(at[n] - at[r['part']]))

    def inside(T):  # the part that comes nearest to the wall of a tube goes on until it stands 10 mm behind that face
        best = None
        for r in T['shapes']:
            if r['what'] != 'add' or r['shape'] != 'box':
                continue
            a, b = (np.array([float(r[f'{k}{e}']) for k in 'xyz']) for e in '01')
            for t in tubes():
                for k in range(3):
                    o = [v for v in range(3) if v != k]
                    if t.cut and (a[o] < t.hi[o] - 5).all() and (b[o] > t.lo[o] + 5).all():
                        for gap, way in ((t.lo[k] - b[k], 1), (a[k] - t.hi[k], -1)):
                            if gap > -0.1 and (best is None or gap < best[0]):
                                best = gap, way, k, r
        gap, way, k, r = best
        for e in '01':
            r['xyz'[k] + e] = str(float(r['xyz'[k] + e]) + way * (gap + 10))

    looks = standing, screws, loose, frame
    before = [set(f(Cell(name))) for f in looks]
    good = 0
    faults = dict(nudge=0, short=1, long=1, aside=1, cross=1, free=2, far=2)
    if name != 'LongMill':  # it stands beside the line
        faults['inside'] = 3
    for (what, k), change in zip(faults.items(), (nudge, short, long, aside, cross, free, far, inside), strict=False):
        ok = bool(set(looks[k](Cell(name, change))) - before[k])
        good += ok
        print(f'  {"yes" if ok else "NO "} {name}: {what}')
    exact = [(a, b) for a, b in Cell(name).may if a.startswith('=')]
    if exact:  # the exception for one body must not hide its neighbours
        c = Cell(name)
        # a neighbour that has a line of its own for the same body is no proof
        kin = [
            (b.name, q)
            for p, q in exact
            for b in c.parts
            if b.name.startswith(p[1:] + ' ') and ('=' + b.name, q) not in exact
        ]
        ok = bool(kin) and all(c.allowed(p[1:], q) for p, q in exact) and not any(c.allowed(a, q) for a, q in kin)
        good += ok
        print(f'  {"yes" if ok else "NO "} {name}: {len(kin)} neighbours of a body that may touch')
    hang = bundles(name)
    if hang:  # all cables stand 60 mm further down or to a side, over the first moves of one program
        moves = rows(name, 'data/moves.csv')[:150]
        c = Cell(name)
        play = lambda L: set(Play(c, moves[0]['motor'], False, moves=moves, loops=L).hits)
        was, ok = play(hang), False
        for by in 60.0 * np.array([(0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]):
            aside_ = bundles(name)
            for q in aside_:
                q.moving, q.still = q.moving + by, q.still + by
                if q.kind == 'bow':
                    q.at, q.v[3] = q.at + by, q.v[3] + by[q.k]
            ok = bool(play(aside_) - was)
            if ok:
                break
        good += ok
        print(f'  {"yes" if ok else "NO "} {name}: the cables stand 60 mm beside their place')
    return good, len(faults) + bool(exact) + bool(hang)


def thin():
    """A block that stands 1 mm deep in one leg of a large angle. A single grid over both bodies has no point there, so a look that takes them whole does not see it."""
    I, Z = np.eye(3), np.zeros(3)
    angle = Body('angle', '', [Shape('box', (0, 0, 0), (300, 300, 10)), Shape('box', (0, 0, 0), (10, 300, 300))], [])
    block = Body('block', '', [Shape('box', (9, 100, 100), (200, 200, 200))], [])
    beside = Body('beside', '', [Shape('box', (10, 100, 100), (200, 200, 200))], [])
    P = np.array([9, 100, 100]) + np.array([191, 100, 100]) * UNIT
    whole = (angle.has(P, TIGHT) & block.has(P, TIGHT)).any()
    good = (
        not whole and clash(angle, (I, Z), block, (I, Z)) is not None and clash(angle, (I, Z), beside, (I, Z)) is None
    )
    print(f'  {"yes" if good else "NO "} a block 1 mm deep in a large angle')
    return good, 1


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or CELLS
    if '--test' in sys.argv:
        got = [thin(), *(test(n) for n in names)]
        print(f'planted faults noticed: {sum(g for g, _ in got)} of {sum(n for _, n in got)}')
        sys.exit(any(g < n for g, n in got))
    with ProcessPoolExecutor(2) as pool:
        sys.exit(sum(check(n, '--still' in sys.argv, pool) for n in names) > 0)
