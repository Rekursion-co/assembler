"""Draws the nests of the axis cell for a printer. Which trays there are, and what lies where on them, comes from lists.py alone.

python design/Axis/src/nests.py                    draws every tray of data/trays.csv: data/nests.csv and build/nests.pdf. Plays the changed ones, one to ten minutes each
python design/Axis/src/nests.py --again            plays all, more than an hour
python design/Axis/src/nests.py --check            says which drawing is old, missing, or has no tray any more. Half a minute
python design/Axis/src/nests.py --test             planted faults
python design/Axis/src/nests.py --stl "rails MGN9, three lanes" FOLDER    the nests of one set for the printer

Trays that differ only in lengths stand on the same nests: the column set of data/trays.csv has one name for them. The longest one is drawn, and every other one is played on its nests.
lists.py knows a nest as the blocks that carry the parts. A printer and a person need more: walls beside the parts, something under what would hang
in the air, and a foot with dowels and screws in the holes of the tray. This program adds that, and plays the moves of the tray against it.
What a tool or a part would hit is left out again. added() gives the additions of a tray to other programs.
"""

import collections
import concurrent.futures as cf
import csv
import hashlib
import io
import itertools
import json
import os
import pathlib
import struct
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE / 'src'), str(HERE.parent / 'src')]
import lists  # noqa: E402  first, because cell.py puts the folder of the motor cell before its own
from cell import CY, GRID, PALLET, SIDE, TIP, XL, XT  # noqa: E402
import numpy as np  # noqa: E402

WORKERS = int(os.environ.get('NEST_WORKERS', '3'))
TABLE, SHEETS = HERE / 'data/nests.csv', HERE / 'build/nests.pdf'
PRINT = 245.0  # longest print, mm
LIP, PLAY = 2.0, 0.15  # wall beside a part, and its play
SAME = 0.3  # nests of two trays that differ by less are the same ones: the motors of some drives stand a tenth of a millimetre further aside
FOOT, THIN = 5.0, 3.0  # foot plate, and the thinner one where a part hangs low
TALL = 8.0  # height of a wall over the seat of its part
JAWS = 25.5  # and the most over the tray: the jaws come down to 28 mm
WIDE, NEAR, FAR = 146.0, 80.0, 752.0  # what a tray may carry: left and right of its middle, and from the lift
CLOSE, REACH = (
    0.35,
    30.0,
)  # a part so near over a block lies on it. A block grows so far to get a wall at the end of its part
FILL, PETG = 0.45, 1.27e-3  # share of plastic in a print with three walls and a quarter filled (assumption), g/mm3
STEEL = {'straight edge': 7.85e-3, 'spring clips': 7.85e-3}  # these are not printed, g/mm3
THINNER = 'half of the foot of'  # a tool comes down beside this part, its foot is 3 mm thick and not 5
LOOSE = ('tray', 'tray beside', 'other axis in the tray')
SLIDES = 'rest of the screw'  # a person sets it to the end of the screw, so no wall may hold it
SIDES = {'left': (0, -1), 'right': (0, 1), 'lift': (1, -1), 'back': (1, 1)}
COLUMNS = ['tray', 'nest', 'material', 'holds', 'open', 'x', 'y', 'thick', 'grams', 'pins', 'screws', 'blocks', 'added', 'feet', 'left_out', 'sign']  # fmt: skip


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


# --- shapes: lo and hi in the frame of the tray, x from its middle, y from the lift, z from its top


def shape(text):
    kind, *v = text.split()
    v = [float(q) for q in v]
    r = v[6] if kind == 'rod' else 0.0
    thick = [0.0 if abs(v[k + 3] - v[k]) > 1e-6 else r for k in range(3)]
    lo = [min(v[k], v[k + 3]) - thick[k] for k in range(3)]
    hi = [max(v[k], v[k + 3]) + thick[k] for k in range(3)]
    return np.round([lo[0] - XL, lo[1], lo[2] - PALLET, hi[0] - XL, hi[1], hi[2] - PALLET], 3)


def shared(a, b):
    """How far two boxes share a space, for each direction. Negative: the gap between them."""
    return np.minimum(a[3:], b[3:]) - np.maximum(a[:3], b[:3])


def held(name):
    return name in lists.HOLDS or 'nest' in name


def cut(b):
    """A block that is too long for the printer, in two or three."""
    n = int(np.ceil((b[4] - b[1]) / 200)) if b[4] - b[1] > PRINT - 20 else 1
    y = np.linspace(b[1], b[4], n + 1)
    return [np.array([*b[:1], y[i] + (i > 0) * 0.5, b[2], b[3], y[i + 1] - (i < n - 1) * 0.5, b[5]]) for i in range(n)]


class Lies:
    """What a person lays on one tray, apart into what holds and what is held."""

    def __init__(s, p):
        P = {r['piece']: [shape(t) for t in r['bodies'].split('|')] for r in p.sizes}
        s.name, s.sign = p.name, lists.sign(p)
        s.nests = [(n, c) for n, B in P.items() if held(n) for b in B for c in (cut(b) if n not in STEEL else [b])]
        s.parts = {n: B for n, B in P.items() if not held(n) and n not in LOOSE}
        s.other = P.get('other axis in the tray', [])
        s.all = [b for B in s.parts.values() for b in B]
        s.way = [shape('box ' + ' '.join(f'{v:g}' for v in (*lo, *hi))) for _, lo, hi in lists.swept(p)]
        s.tools = heads(p)

    def on(s, b):
        """The parts that lie on this block: [(name, their bodies low enough for a wall)]."""
        out = []
        for n, B in s.parts.items():
            if any(abs(q[2] - b[5]) < CLOSE and min(shared(b, q)[:2]) > 0.1 for q in B):
                out.append((n, [q for q in B if q[2] < b[5] + TALL]))
        return out


def heads(p):
    """Where the head of the lying driver goes close over the tray: no foot may stand there."""
    at, out = dict(X=0.0, Y=0.0, Side=0.0), []
    for r in p.rows:
        was = dict(at)
        at |= {k: float(v) for k, v in (t.split('=') for t in r['to'].split(';') if t) if k in at}
        z = TIP + min(was['Side'], at['Side']) - PALLET
        if z < FOOT + 0.5:
            x, y = zip(*((XT - XL - q['X'], q['Y'] + CY + SIDE) for q in (was, at)))
            out.append(np.array([min(x) - 14, min(y) - 14, z, max(x) + 14, max(y) + 28, z + 28]))
    return out


def whole(B):
    B = np.array(B)
    return np.concatenate([B[:, :3].min(0), B[:, 3:].max(0)])


def hangs(B, solid):
    """How far these bodies hang over whatever is below them."""
    return min(
        (q[2] - b[5] for q in B for b in solid if b[5] < q[2] + 0.1 and min(shared(b, q)[:2]) > 0.1), default=99.0
    )


def under(s):
    """Blocks for what would hang in the air: [(name of the part or of the steel piece, box)]. A block that ends too low is filled up."""
    out = []
    all_ = [*s.parts.items(), *((n, [b]) for n, b in s.nests)]
    for n, B in all_:
        solid = [b for m, Q in all_ for b in Q if Q is not B]
        low = min(b[2] for b in B)
        if min(low - THIN - 0.5, hangs(B, solid) - 2) < 0:  # it lies on something, on a shaft, or on the tray
            continue
        feet = whole([b for b in B if b[2] < low + CLOSE])
        for y0, y1 in ((feet[1], feet[4]),) if feet[4] - feet[1] < 60 else ((feet[1], feet[1] + 15), (feet[4] - 15, feet[4])):  # fmt: skip
            for x0, x1 in ((feet[0], feet[3]),) if feet[3] - feet[0] < 40 else ((feet[0], feet[0] + 15), (feet[3] - 15, feet[3])):  # fmt: skip
                box = np.array([x0, y0, 0.0, x1, y1, low])
                box = free(box, solid)
                if box is not None:
                    out.append((n, box))
    return out


def free(box, solid):
    """The largest rest of a block beside everything that stands in its way, or nothing."""
    todo = [tuple(box)]
    for b in solid:
        rest = []
        for q in todo:
            q = np.array(q)
            if min(shared(q, b)) < 1e-6:
                rest.append(tuple(q))
                continue
            for k in (0, 1):
                for end, at in ((k, b[k + 3] + PLAY), (k + 3, b[k] - PLAY)):
                    cut = q.copy()
                    cut[end] = at
                    if cut[k + 3] - cut[k] > 4:
                        rest.append(tuple(cut))
            if b[5] <= q[2] + 0.01 or b[2] < 0.01 and b[5] < q[5] - 1:  # it may stand on a low block
                cut = q.copy()
                cut[2] = b[5]
                rest.append(tuple(cut))
        todo = rest
    todo.sort(key=lambda q: -(q[3] - q[0]) * (q[4] - q[1]))
    return np.round(todo[0], 3) if todo else None


def walls(s, blocks):
    """Walls beside the parts on each block: [(part, side, box)]. Each one goes down to the tray, so nothing has to be printed over air."""
    out = []
    for _, b in blocks:
        # under a high seat only a wall beside the jaws has a chance, and playing the moves shows which one
        top = min(b[5] + TALL, JAWS) if b[5] + 2 < JAWS else b[5] + TALL
        for n, B in s.on(b):
            u = whole(B)
            for side, (k, d) in SIDES.items() if n != SLIDES else ():
                face = u[k] if d < 0 else u[k + 3]
                end = b[k] if d < 0 else b[k + 3]
                if d * (face - end) > (REACH if k else 12.0) or d * (end - face) > 60:
                    continue
                o = 1 - k
                w = np.array([0.0, 0, 0, 0, 0, top])
                w[k], w[k + 3] = sorted((face + d * PLAY, face + d * (PLAY + LIP)))
                w[o], w[o + 3] = max(b[o], u[o]), min(b[o + 3], u[o + 3])
                if w[o + 3] - w[o] < 4 or w[0] < -WIDE or w[3] > WIDE or w[1] < NEAR or w[4] > FAR:
                    continue
                more = [w]
                if d * (face - end) > 0.01:  # the block grows below the part up to the wall
                    g = np.array([*w[:2], 0.0, *w[3:5], b[5]])
                    g[k if d > 0 else k + 3] = end
                    more.append(g)
                if not any(min(shared(m, q)) > 0.01 for m in more for q in s.all + s.other + s.way) and not any(min(shared(w, q)) > 0.01 and q[5] > b[5] + 0.1 for _, q in s.nests):  # fmt: skip
                    out.append((n, side, more))
    return out


def open_sides(s, solid):
    """Where a part could slide off: {part: sides with nothing within 3 mm}. Parts on other parts hold themselves."""
    out = {}
    for n, B in s.parts.items():
        rest = [*solid, *(b for m, Q in s.parts.items() if m != n for b in Q)]
        gone = []
        for side, (k, d) in SIDES.items():
            sweep = [b.copy() for b in B]
            for b in sweep:
                b[k + 3 if d > 0 else k] += d * 3
            if not any(min(shared(b, q)) > 0.05 for b in sweep for q in rest):
                gone.append(side)
        if gone:
            out[n] = gone
    return out


# --- the foot of each nest


def grid(areas):
    """The holes of the tray under these rectangles: for dowels, and for screws. They take turns."""
    pins, bolts = [], []
    step, first_x, first_y = GRID
    for i, j in itertools.product(range(6), range(15)):
        x, y = first_x + step * i, first_y + step * j
        if any(u[0] + 6 <= x <= u[1] - 6 and u[2] + 6 <= y <= u[3] - 6 for u in areas):
            (bolts if (i + j) % 2 else pins).append((x, y))
    return pins, bolts


def screwed(areas, boxes, thick, every=False):
    """The dowels and the screws of a foot, the outer ones or every screw. Over a screw nothing may stand: a driver of 9 mm goes there."""
    pins, bolts = grid(areas)
    clear = lambda x, y: not any(b[5] > thick + 0.01 and b[0] - 4.5 < x < b[3] + 4.5 and b[1] - 4.5 < y < b[4] + 4.5 for b in boxes)  # noqa: E731, E501  # fmt: skip
    bolts = [q for q in bolts if clear(*q)]
    ends = lambda Q: Q if len(Q) < 3 else [Q[0], Q[-1]]  # noqa: E731
    return ends(pins), bolts if every else ends(bolts)


def firm(areas, boxes, thick):
    pins, bolts = screwed(areas, boxes, thick)
    return len(pins) > 1 and len(bolts) > 0


def fits(u, others, most):
    room = -WIDE <= u[0] and u[1] <= WIDE and NEAR <= u[2] and u[3] <= FAR
    e = PLAY
    apart = not any(u[0] < o[1] + e and o[0] < u[1] + e and u[2] < o[3] + e and o[2] < u[3] + e for o in others)
    return room and apart and u[1] - u[0] <= most and u[3] - u[2] <= most


def foot(area, boxes, others, most, thick):
    """The foot plate grows until two dowels and one screw stand in it, away from the nests beside it. One that grows to a single side is tried too."""
    tries = []
    for ways in ((0, 1, 2, 3), (0, 2, 3), (1, 2, 3), (0, 1, 2), (0, 1, 3)):
        best = list(area)
        for _ in range(60):
            if firm([best], boxes, thick):
                tries.append(((best[1] - best[0]) * (best[3] - best[2]), best))
                break
            for k in ways:
                u = list(best)
                u[k] += 3 if k % 2 else -3
                if fits(u, others, most):
                    best = u
    return min(tries)[1] if tries else None


def tongues(area, boxes, others, most, thick):
    """Strips of 14 mm from a crowded nest to the next free holes of the tray, straight or round one corner."""
    w, ways = 7.0, []
    step, first_x, first_y = GRID
    leg = lambda x0, x1, y0, y1: [min(x0, x1) - w, max(x0, x1) + w, min(y0, y1) - w, max(y0, y1) + w]  # noqa: E731
    for i, j in itertools.product(range(6), range(15)):
        x, y = first_x + step * i, first_y + step * j
        ax, ay = (min(max(v, area[k] + w), area[k + 1] - w) if area[k + 1] - area[k] >= 2 * w else (area[k] + area[k + 1]) / 2 for v, k in ((x, 0), (y, 2)))  # fmt: skip
        for path in ([leg(ax, x, ay, ay), leg(x, x, ay, y)], [leg(ax, ax, ay, y), leg(ax, x, y, y)]):
            path = [u for u in path if max(u[1] - u[0], u[3] - u[2]) > 2 * w + 0.1] or path[:1]
            if all(fits(u, others, most) for u in path):
                ways.append((sum(u[1] - u[0] + u[3] - u[2] for u in path), (i + j) % 2, path))
    out = []
    for _, odd, path in sorted(ways, key=lambda q: q[0]):
        got = screwed([area, *out], boxes, thick)
        all_ = [f(u[k] for u in (area, *out, *path)) for k, f in enumerate((min, max, min, max))]
        if all_[1] - all_[0] > most or all_[3] - all_[2] > most:
            continue
        if odd and not got[1] or not odd and len(got[0]) < 2:
            if len(screwed([area, *out, *path], boxes, thick)[odd]) > len(got[odd]):
                out += path
        if len(got[0]) > 1 and got[1]:
            break
    return out


def branches(area, boxes, others, most, thick):
    """Feet of a straight edge: arms to every screw beside it, so that it cannot bend aside, and to two dowels far apart. Nothing if there is no way to them."""
    (x0, x1, y0, y1), ways = area, []
    for i, j in itertools.product(range(6), range(15)):
        x, y = GRID[1] + GRID[0] * i, GRID[2] + GRID[0] * j
        arm = [min(x0, x - 7), max(x1, x + 7), y - 7, y + 7]
        path = [arm] if y0 <= arm[2] and arm[3] <= y1 else [[x0, x1, min(arm[2], y1), max(arm[3], y0)], arm]
        long = max(arm[3], y1) - min(arm[2], y0)
        if all(fits(u, others, most) for u in path) and long <= most and -50 < x - x1 and x - x0 < 75:
            ways.append((sum((u[1] - u[0]) * (u[3] - u[2]) for u in path), (i + j) % 2, y, path))
    far = [(a[0] + b[0], a[3] + b[3]) for a, b in itertools.combinations([w for w in ways if not w[1]], 2) if abs(a[2] - b[2]) > 0.6 * (y1 - y0)]  # fmt: skip
    if not far:
        return []
    out = [area, *min(far, key=lambda q: q[0])[1]]
    for _, odd, y, path in sorted(ways, key=lambda w: w[0]):
        done = [q[1] for q in screwed(out, boxes, thick, True)[1]]
        if (
            odd
            and y not in done
            and (len(path) == 1 or not done)
            and y in [q[1] for q in screwed([*out, *path], boxes, thick, True)[1]]
        ):
            out += path
    return out if firm(out, boxes, thick) else []


def settle(bodies, low):
    """Foot and thickness of each nest: [(rectangles, mm)]. What hangs close over the tray leaves room for a thin plate only."""
    feet = [[q['area']] for q in bodies]
    thin = [FOOT] * len(bodies)
    for i, q in sorted(
        enumerate(bodies), key=lambda v: v[1]['piece'] != 'straight edge'
    ):  # the edges first: they are what has to stand true
        most = min([THIN if q['thin'] else FOOT] + [b[5] for b in q['boxes'] if b[2] < 0.01])
        for thick in dict.fromkeys((most, min(most, THIN))):
            others = [u for j, F in enumerate(feet) if j != i for u in F] + [[b[0], b[3], b[1], b[4]] for b in low if b[2] < thick + 0.5]  # fmt: skip
            long = PRINT if q['material'] == 'PETG' else 600.0
            arms = (
                branches(q['area'], q['boxes'], others, FAR - NEAR, thick) if q['piece'] == 'straight edge' else []
            )  # its foot is sawn, not printed
            one = foot(q['area'], q['boxes'], others, long, thick) if not arms else None
            feet[i] = (
                arms or [one] if arms or one else [q['area'], *tongues(q['area'], q['boxes'], others, long, thick)]
            )
            thin[i] = thick
            if firm(feet[i], q['boxes'], thick):
                break
    return feet, thin


def volume(boxes):
    b = np.array(boxes)
    xs, ys, zs = (np.unique(b[:, [k, k + 3]]) for k in range(3))
    mid = lambda v: (v[1:] + v[:-1]) / 2  # noqa: E731
    X, Y, Q = np.meshgrid(mid(xs), mid(ys), mid(zs), indexing='ij')
    inside = np.zeros(X.shape, bool)
    for q in b:
        inside |= (q[0] < X) & (X < q[3]) & (q[1] < Y) & (Y < q[4]) & (q[2] < Q) & (Q < q[5])
    size = np.diff(xs)[:, None, None] * np.diff(ys)[None, :, None] * np.diff(zs)[None, None, :]
    return float((inside * size).sum())


def flat(boxes):
    """What a nest covers of the tray. What stands out over it higher up does not count."""
    b = whole([b for b in boxes if b[2] < 0.1] or boxes)
    return [b[0], b[3], b[1], b[4]]


def nests(s, left_out=()):
    """The nests of a tray as they are printed. left_out: walls and blocks that something would hit."""
    more = [(f'under {n} {i}', n, [b]) for i, (n, b) in enumerate(under(s), 1)]
    more = [q for q in more if q[0] not in left_out]
    blocks = [(n, b) for n, b in s.nests if n not in STEEL and b[2] < 0.1] + [(q[1], q[2][0]) for q in more if q[1] not in STEEL]  # fmt: skip
    more += [q for q in ((f'wall {side} of {n} {i}', n, m) for i, (n, side, m) in enumerate(walls(s, blocks), 1)) if q[0] not in left_out]  # fmt: skip
    bodies = []
    for n, b in s.nests:
        if b[2] > 0.1 and (n in STEEL and n != 'straight edge'):
            continue  # a clip is screwed on the post below it
        touch = next((q for q in bodies if q['piece'] == n and min(shared(whole(q['boxes']), b) + 0.2) > 0), None)
        if touch and (b[2] > 0.1 or n in STEEL):  # it stands on the block before it
            touch['boxes'].append(b)
        else:
            bodies.append(dict(piece=n, material='steel' if n in STEEL else 'PETG', boxes=[b], added=[], names=[]))
    for name, _, boxes in more:  # a wall belongs to the block that it touches
        near = lambda q: -min((np.maximum(0, -shared(b, m)[:2]).sum() for b in q['boxes'] for m in boxes))  # noqa: E731
        plastic = [q for q in bodies if q['material'] == 'PETG' and near(q) > -0.2]
        if plastic and not name.startswith('under spring'):
            q = max(plastic, key=near)
        else:
            bodies.append(q := dict(piece='', material='PETG', boxes=[], added=[], names=[]))
        q['boxes'] += boxes
        q['added'] += boxes
        q['names'].append(name)
    for q in bodies:
        q['area'] = flat(q['boxes'])
    low = [b for b in s.all + s.other + s.tools if b[2] < FOOT + 0.5]

    def join(bodies, i, j):
        """The bodies with these two as one, or nothing: the printer is too small, or a part is in the way of the foot."""
        group = {i, j}
        while True:  # whatever lies between the two comes along
            u = [f(bodies[k]['area'][n] for k in group) for n, f in enumerate((min, max, min, max))]
            new = {k for k, q in enumerate(bodies) if u[0] < q['area'][1] and q['area'][0] < u[1] and u[2] < q['area'][3] and q['area'][2] < u[3]}  # fmt: skip
            if new <= group:
                break
            group |= new
        way = any(b[2] < THIN + 0.5 and u[0] < b[3] and b[0] < u[1] and u[2] < b[4] and b[1] < u[3] for b in low)
        if u[1] - u[0] > PRINT or u[3] - u[2] > PRINT or way or any(bodies[k]['material'] != 'PETG' for k in group):
            return None
        G = [bodies[k] for k in sorted(group)]
        one = dict(piece=' '.join(q['piece'] for q in G), material='PETG', area=u, **{k: sum((q[k] for q in G), []) for k in ('boxes', 'added', 'names')})  # fmt: skip
        return [q for k, q in enumerate(bodies) if k not in group] + [one]

    apart = lambda a, b: (max(a[0], b[0]) - min(a[1], b[1]), max(a[2], b[2]) - min(a[3], b[3]))  # noqa: E731
    close = lambda a, b: (lambda d: d[0] <= 7 and d[1] <= 60)(apart(a['area'], b['area']))  # noqa: E731
    while True:
        pairs = itertools.combinations(range(len(bodies)), 2)
        got = next((g for i, j in pairs if close(bodies[i], bodies[j]) and (g := join(bodies, i, j))), None)
        if got is None:  # a nest too crowded for its dowels goes with the next one
            for q in bodies:
                q['thin'] = any(f'{THINNER} {n}' in left_out for b in q['boxes'] for n, _ in s.on(b))
            feet, thin = settle(bodies, low)
            weak = [i for i, u in enumerate(feet) if not firm(u, bodies[i]['boxes'], thin[i])]
            far = lambda i, j: sum(max(0, v) for v in apart(bodies[i]['area'], bodies[j]['area']))  # noqa: E731
            tries = sorted((far(i, j), i, j) for i in weak for j in range(len(bodies)) if j != i)
            got = next((g for _, i, j in tries if (g := join(bodies, i, j))), None)
        if got is None:
            break
        bodies = got
    solid = [b for q in bodies for b in q['boxes']] + [b for _, b in s.nests]
    slides = open_sides(s, solid)
    out = []
    for q, u, thick in zip(bodies, feet, thin):
        plates = [np.round([v[0], v[2], 0.0, v[1], v[3], thick], 3) for v in u]
        pins, bolts = screwed(u, q['boxes'], thick, q['piece'] == 'straight edge')
        on = dict.fromkeys(n for b in q['boxes'] for n, _ in s.on(b))
        weight = volume([*q['boxes'], *plates]) * (FILL * PETG if q['material'] == 'PETG' else STEEL['straight edge'])
        out.append(dict(q, holds=[*on] or [n for n in dict.fromkeys(q['piece'].split('  ')) if n], open={n: slides[n] for n in on if n in slides}, plates=plates, thick=thick, pins=pins, bolts=bolts, grams=weight))  # fmt: skip
    return sorted(out, key=lambda q: (q['area'][2], q['area'][0]))


# --- the moves of the tray against what this program adds


def played(job):
    """(set, tray, what was left out, what lists.py --play would find too). Plays one tray on the nests of its set, leaves out what something hits, and plays again."""
    import cellclash

    set_, drawn, mine, out = job
    s, p = Lies(program(drawn)), program(mine)
    me, out = Lies(p), sorted(out)
    old = [r for r in p.rows if r['piece'] == 'nest' or r['piece'] in lists.HOLDS][:2]
    names = lambda box: [m for m, _, B in everything(s) if any(np.array_equal(b, box) for b in B)]  # noqa: E731
    for _ in range(5):
        N = nests(s, out)
        new = [m for q in N for b in q['added'] if any(min(shared(b, v)) > 0.01 for v in me.all + me.way) for m in names(b)]  # fmt: skip
        if new:
            out = sorted({*out, *new})
            continue
        bodies = {}
        for i, q in enumerate(N):
            bodies[f'foot {i + 1}'] = q['plates']
        for i, q in enumerate(N):
            for k, b in enumerate(q['added']):
                bodies[f'more {i + 1}.{k + 1}'] = [b]
        rows_, sizes = lists.moves(p), [{k: str(v) for k, v in r.items()} for r in p.sizes]
        at = next(i for i, r in enumerate(rows_) if r['act'] == 'make') + 2
        for n, B in bodies.items():
            rows_[at:at] = [{k: str(v) for k, v in r.items()} | dict(piece=n) for r in old]
            text = '|'.join('box ' + ' '.join(f'{v:g}' for v in (b[0] + XL, b[1], b[2] + PALLET, b[3] + XL, b[4], b[5] + PALLET)) for b in B)  # fmt: skip
            sizes.append(dict(motor=p.name, piece=n, shape='bodies', bodies=text, kg='0.1'))
        q = cellclash.Play(lists.bare(), p.name, False, rows_, sizes)
        hits = [k for k in q.hits if 'foot ' in k or 'more ' in k]
        rest = [f'{k} ({v})' for k, v in q.hits.items() if k not in hits]
        if not hits:
            return set_, mine['name'], out, rest
        for k in hits:
            for n in (t for t in k.split(' hits ') if t.startswith('more ')):
                i, j = (int(v) - 1 for v in n[5:].split('.'))
                new += names(N[i]['added'][j])
            for n in (t for t in k.split(' hits ') if t.startswith('foot ')):
                new += [f'{THINNER} {m}' for m in N[int(n[5:]) - 1]['holds'][:1]]
        if not set(new) - set(out):
            return set_, mine['name'], out, [f'{k} ({q.hits[k]})' for k in hits]
        out = sorted({*out, *new})
    return set_, mine['name'], out, ['after five rounds something still hits a wall']


def settled(left, T, new):
    """Plays every tray of the new sets until no tray hits the nests that are left: set -> what was left out. First the drawn tray alone, that is quicker."""
    out, bad, go = {n: [] for n in new}, {}, {n: [T[n]] for n in new}
    with cf.ProcessPoolExecutor(WORKERS) as ex:
        while go:
            todo = [(n, T[n], r, out[n]) for n, Q in go.items() for r in Q]
            was, seen = {n: [*out[n]] for n in go}, {n: len(Q) for n, Q in go.items()}
            for n, name, less, rest in ex.map(played, todo):
                out[n] = sorted({*out[n], *less})
                bad[n, name] = rest
                print(n, '|', name, '| left out:', '; '.join(less) or 'nothing', '|', *rest[:2], flush=True)
            go = {n: T[n]['many'] for n in go if len(T[n]['many']) > 1 and (seen[n] < len(T[n]['many']) or out[n] != was[n])}  # fmt: skip
    return left | out, [f'{n}: {m}: {h}' for (n, m), H in bad.items() for h in H]


def everything(s):
    """Every wall and block that this program would add: [(name, part, boxes)]."""
    U = [(f'under {n} {i}', n, [b]) for i, (n, b) in enumerate(under(s), 1)]
    blocks = [(n, b) for n, b in s.nests if n not in STEEL and b[2] < 0.1] + [(q[1], q[2][0]) for q in U if q[1] not in STEEL]  # fmt: skip
    return U + [(f'wall {side} of {n} {i}', n, m) for i, (n, side, m) in enumerate(walls(s, blocks), 1)]


# --- tables and sheets


def trays():
    """The sets of nests: name -> row of the tray that is drawn, with all trays that stand on them. lists.py wrote them."""
    by = collections.defaultdict(list)
    for r in rows(HERE / 'data/trays.csv'):
        if int(r['nests']):
            by[r['set']].append(r)
    out = {}
    for n, Q in by.items():
        if not any(r['for'] or r['template'] == 'card' for r in Q):  # no axis of the line lies on it: nobody prints it
            continue
        most = max(Q, key=lambda r: volume([b for B in Lies(program(r)).parts.values() for b in map(whole, [B])])) if len(Q) > 1 else Q[0]  # fmt: skip
        out[n] = most | {
            'many': Q,
            'sign': joined(r['sign'] for r in Q),
            'for': '; '.join(r['for'] for r in Q if r['for']),
        }
    return out


def joined(signs):
    """One tray keeps its sign, several have one together."""
    signs = [*signs]
    return signs[0] if len(signs) == 1 else hashlib.sha256(' '.join(sorted(signs)).encode()).hexdigest()[:12]


def program(r):
    return lists.make(r['name'], r['template'], json.loads(r['values']))


def numbers(B):
    return '|'.join(' '.join(f'{v:g}' for v in b) for b in B)


def letters(i):
    return chr(65 + i)


def table(s, N, out):
    """The rows of one tray. The sign is the one of lists.py: it changes with every move, hole and nest of the tray."""
    R, name = [], next((n for n, v in LIES.items() if v is s), s.name)
    for i, q in enumerate(N):
        a = [f(v[k] for v in q['plates']) for k, f in ((0, min), (3, max), (1, min), (4, max))]
        R.append(dict(tray=name, nest=letters(i), material=q['material'], holds=' + '.join(q['holds']), open='; '.join(f'{n}: {" ".join(v)}' for n, v in q['open'].items()),
                      x=f'{a[0]:g} {a[1]:g}', y=f'{a[2]:g} {a[3]:g}', thick=f'{q["thick"]:g}', grams=round(q['grams']), pins=numbers(q['pins']), screws=numbers(q['bolts']),
                      blocks=numbers([b for b in q['boxes'] if not any(b is m for m in q['added'])]), added=numbers(q['added']), feet=numbers(q['plates']), left_out='; '.join(out) if not i else '', sign=T_[name]['sign']))  # fmt: skip
    return R


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, COLUMNS, lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def boxes(text_):
    return [np.array([float(v) for v in q.split()]) for q in text_.split('|') if q]


def added(name):
    """Feet, walls and blocks of the nests of a tray, as bodies in the frame of the cell: for lists.py and its moves."""
    on = next((r['set'] for r in rows(HERE / 'data/trays.csv') if r['name'] == name), name)
    B = [b for r in rows(TABLE) if r['tray'] == on for b in boxes(r['added']) + boxes(r['feet'])]
    return ['box ' + ' '.join(f'{v:g}' for v in (b[0] + XL, b[1], b[2] + PALLET, b[3] + XL, b[4], b[5] + PALLET)) for b in B]  # fmt: skip


def faults(R, T, signs):
    """What is wrong between the drawings R and the trays T of lists.py. signs: name -> sign of the tray as lists.py makes it now."""
    bad, by = [], collections.defaultdict(list)
    for r in R:
        by[r['tray']].append(r)
    bad += [f'{n}: this tray has no drawing' for n in T if n not in by]
    bad += [f'{n}: this drawing has no tray in data/trays.csv' for n in by if n not in T]
    for n, Q in by.items():
        if n not in T:
            continue
        if {q['sign'] for q in Q} != {signs[n]} or T[n]['sign'] != signs[n]:
            bad.append(f'{n}: the drawing shows an older tray')
        feet = [(q['nest'], b) for q in Q for b in boxes(q['feet'])]
        for q in Q:
            pins, bolts = boxes(q['pins']), boxes(q['screws'])
            F = boxes(q['feet'])
            real = grid([[b[0], b[3], b[1], b[4]] for b in F])
            if len(pins) < 2 or not bolts:
                bad.append(f'{n}, nest {q["nest"]}: {len(pins)} dowels and {len(bolts)} screws do not hold it')
            if any(tuple(v) not in real[0] for v in pins) or any(tuple(v) not in real[1] for v in bolts):
                bad.append(f'{n}, nest {q["nest"]}: a dowel or a screw stands beside the holes of the tray')
            (x0, x1), (y0, y1) = ([float(v) for v in q[k].split()] for k in 'xy')
            if q['material'] == 'PETG' and max(x1 - x0, y1 - y0) > PRINT + 0.01:
                bad.append(f'{n}, nest {q["nest"]}: too long for the printer')
            if x0 < -WIDE - 0.01 or x1 > WIDE + 0.01 or y0 < NEAR - 0.01 or y1 > FAR + 0.01:
                bad.append(f'{n}, nest {q["nest"]}: its foot stands over the edge of the tray')
            if any(o != q['nest'] and min(shared(a, b)) > 0.01 for o, b in feet for a in F + boxes(q['added'])):
                bad.append(f'{n}, nest {q["nest"]}: stands in the foot of another nest')
        s = LIES[n]
        solid = [b for q in Q for b in boxes(q['blocks']) + boxes(q['added'])] + [b for _, b in s.nests]
        new = [b for q in Q for b in boxes(q['added']) + boxes(q['feet'])]
        bad += share(n, solid, new)
    return bad


LIES, MEMBERS = {}, {}  # the drawn tray of each set, and every tray that stands on the same nests


def now(T):
    """Every tray as lists.py makes it now: name -> sign."""
    signs = {}
    for n, r in T.items():
        MEMBERS[n] = {q['name']: Lies(program(q)) for q in r['many']}
        LIES[n] = MEMBERS[n][r['name']]
        signs[n] = joined(s.sign for s in MEMBERS[n].values())
    return signs


def share(n, blocks, new):
    """Do all trays of a set stand on the nests that are drawn? blocks: everything that is printed or bought for it. new: walls and feet."""
    bad, mine = [], [b for _, b in LIES[n].nests]
    for m, s in MEMBERS[n].items():
        off = [b for _, b in s.nests if not any(np.abs(b - q).max() < SAME for q in mine)]
        if off or len(s.nests) != len(mine):
            bad.append(f'{n}: {m} asks for other nests than those that are drawn')
        for k, B in s.parts.items():
            if any(min(shared(a, b)) > 0.01 for a in new for b in B):
                bad.append(f'{n}: a wall or a foot stands in the {k} of {m}')
            if min(b[2] for b in B) > 0.1 and hangs(B, blocks + [b for o, Q in s.parts.items() if o != k for b in Q]) > 2:  # fmt: skip
                bad.append(f'{n}: nothing carries the {k} of {m}')
        if any(min(shared(a, b)) > 0.01 for a in new for b in s.way):
            bad.append(f'{n}: a wall or a foot stands in the way of the axis when {m} runs in')
    return bad


def draw(R, stamp):
    """One page for each tray: seen from above, with every nest and its holes, and the list of the nests."""
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    by = collections.defaultdict(list)
    for r in R:
        by[r['tray']].append(r)
    plt.rcParams['pdf.fonttype'] = 42
    with PdfPages(SHEETS, metadata={'CreationDate': None, 'Keywords': stamp, 'Title': 'Nests of the axis cell'}) as pdf:
        for n, Q in by.items():
            s = LIES[n]
            f = plt.figure(figsize=(16.54, 11.69))
            a = f.add_axes([0.02, 0.36, 0.96, 0.57])
            a.set_xlim(70, 780)
            a.set_ylim(-155, 155)
            a.set_aspect('equal')
            a.axis('off')
            box = lambda b, **k: a.add_patch(
                Rectangle((b[1], -b[3]), b[4] - b[1], b[3] - b[0], **k)
            )  # noqa: E731, B023
            a.add_patch(Rectangle((80, -150), 690, 300, fill=False, lw=1))
            for m, k in itertools.product(range(6), range(15)):
                a.plot([GRID[2] + GRID[0] * k], [-GRID[1] - GRID[0] * m], marker='x' if (m + k) % 2 else 'o', ms=2.5, color='0.75', mfc='none', lw=0)  # fmt: skip
            for q in Q:
                steel = q['material'] == 'steel'
                for b in boxes(q['feet'])[::-1]:
                    box(b, fc='#e4e4e4' if steel else '#dce9f7', ec='#2b5d8c', lw=0.8)
                for b in sorted(boxes(q['blocks']), key=lambda b: b[5]):
                    box(b, fc='#b5b5b5' if steel else '#a9c8e8', ec='#2b5d8c', lw=0.4)
                for b in sorted(boxes(q['added']), key=lambda b: b[5]):
                    box(b, fc='#5f93c4', ec='#2b5d8c', lw=0.4)
                b = boxes(q['feet'])[0]
                a.text((b[1] + b[4]) / 2, -b[3] - 1, q['nest'], fontsize=9, color='#17406a', ha='center', va='top', weight='bold')  # fmt: skip
                a.plot([y for _, y in boxes(q['pins'])], [-x for x, _ in boxes(q['pins'])], 'o', ms=5, color='#17406a')
                a.plot([y for _, y in boxes(q['screws'])], [-x for x, _ in boxes(q['screws'])], 'x', ms=5, color='#b02020')  # fmt: skip
            for m, B in s.parts.items():
                for b in B:
                    box(b, fill=False, ec='0.25', lw=0.5)
                u = whole(B)
                a.text((u[1] + u[4]) / 2, -(u[0] + u[3]) / 2, m, fontsize=5, ha='center', va='center', rotation=0 if u[4] - u[1] > 30 else 90)  # fmt: skip
            f.text(0.03, 0.955, f'Nests of the tray: {n}', fontsize=13, weight='bold')
            axes = [t for t in T_[n]['for'].split('; ') if t]
            f.text(0.03, 0.937, (f'For {len(axes)} axes: ' + ', '.join(axes[:9]) + (' and others' if len(axes) > 9 else '') if axes else 'Not for an axis of the line') + '. Seen from above, the lift is on the left. All numbers in mm, x from the middle of the tray, y from the lift, z from its top.', fontsize=8)  # fmt: skip
            lines = ['   material  holds                                              foot x         foot y         thick  grams  seats and tops of the blocks']  # fmt: skip
            for q in Q:
                z = sorted({round(b[5], 2) for b in boxes(q['blocks']) + boxes(q['added'])})
                lines.append(f'{q["nest"]}  {q["material"]:9} {q["holds"][:50]:51}{q["x"]:15}{q["y"]:15}{q["thick"]:>5}{q["grams"]:>7}  {" ".join(f"{v:g}" for v in z)}')  # fmt: skip
            f.text(0.03, 0.345, '\n'.join(lines), fontsize=7, family='monospace', va='top')
            lines = ['each block and wall: x from to, y from to, z from to']
            for q in Q:
                for k in ('blocks', 'added'):
                    lines += [f'{q["nest"]} {"wall" if k == "added" else "block"} {b[0]:g} {b[3]:g}, {b[1]:g} {b[4]:g}, {b[2]:g} {b[5]:g}' for b in boxes(q[k])]  # fmt: skip
            for c in range(0, len(lines), 34):
                f.text(0.60 + 0.13 * (c // 34), 0.345, '\n'.join(lines[c : c + 34]), fontsize=5.5, family='monospace', va='top')  # fmt: skip
            slides = '; '.join(q['open'] for q in Q if q['open'])
            f.text(0.03, 0.05, f'Nothing holds these parts to the named side, so lay them down with care: {slides}.' if slides else '', fontsize=7)  # fmt: skip
            f.text(0.03, 0.02, 'PETG: three walls, a quarter filled. Steel: bar and strip on a foot plate, screwed with M3. A clip of spring steel is screwed on its post. Dot: hole 6 mm for a dowel 6 x 10 pressed into the foot, 5 mm deep in the tray.\nCross: screw M4x10 from above. A wall stands 0.15 mm beside its part. Written by src/nests.py from the trays of src/lists.py. Calculated, not built.', fontsize=7)  # fmt: skip
            pdf.savefig(f)
            plt.close(f)


T_ = {}


def stamp(t):
    return hashlib.sha256(t.encode()).hexdigest()[:16]


def rebuilt(R):
    """The rows again from lists.py, with the walls left out that the last playing left out."""
    left = {r['tray']: r['left_out'].split('; ') if r['left_out'] else [] for r in R if r['nest'] == 'A'}
    return [q for n, s in LIES.items() for q in table(s, nests(s, left.get(n, [])), left.get(n, []))]


def pages():
    import fitz

    with fitz.open(SHEETS) as f:
        return f.metadata.get('keywords'), [q.get_text().split('Nests of the tray: ')[-1].split('\n')[0] for q in f]


def check():
    T_.update(trays())
    R, signs = rows(TABLE), now(T_)
    bad = faults(R, T_, signs)
    if not bad and text(R) != text([{k: str(v) for k, v in r.items()} for r in rebuilt(R)]):
        bad.append('data/nests.csv is old')
    key, names = pages()
    if key != stamp(text(R)):
        bad.append('build/nests.pdf is older than data/nests.csv')
    if names != [*dict.fromkeys(r['tray'] for r in R)]:
        bad.append('build/nests.pdf has not one page for each tray')
    for b in bad[:20]:
        print('   ', b)
    summary(R, bad)
    return bool(bad)


def summary(R, bad):
    kg = sum(float(r['grams']) for r in R if r['material'] == 'PETG') / 1000
    print(f'{len({r["tray"] for r in R})} trays, {len(R)} nests, {kg:.1f} kg of PETG, {sum(bool(r["open"]) for r in R)} with a part that could slide, {len(bad)} faults')  # fmt: skip


def main():
    T_.update(trays())
    signs, R = now(T_), []
    # what was left out stands with the first nest of a tray
    old = {r['tray']: r for r in rows(TABLE) if r['nest'] == 'A'} if TABLE.exists() and 'sign' in rows(TABLE)[0] else {}
    left = {n: r['left_out'].split('; ') if r['left_out'] else [] for n, r in old.items() if r['sign'] == signs.get(n)}
    if '--again' in sys.argv:  # after a change of this program: play all
        left = {}
    left, bad = settled(left, T_, [n for n in T_ if n not in left])
    for n in T_:
        R += table(LIES[n], nests(LIES[n], left[n]), left[n])
    t = text(R)
    TABLE.write_text(t, encoding='utf-8', newline='\n')
    draw(rows(TABLE), stamp(t))
    bad += faults(rows(TABLE), T_, signs)
    for b in bad[:30]:
        print('   ', b)
    summary(rows(TABLE), bad)
    return bool(bad)


# --- planted faults, and the printer


def test():
    """Every kind of mistake is planted once and has to be noticed."""
    T_.update(trays())
    signs, R = now(T_), rows(TABLE)
    seen, n = [], 'rail MGN12 373 mm'
    if start := faults(R, T_, signs):
        print('faults before anything was planted:', start[:3])
        return 1

    def plant(name, bad, word):
        found = [b for b in bad if word in b]
        seen.append(bool(found))
        print('noticed' if found else 'MISSED ', name, found[:1])

    copy = lambda: [dict(r) for r in R]  # noqa: E731

    def one(tray, nest, **new):
        Q = copy()
        next(r for r in Q if r['tray'] == tray and r['nest'] == nest).update(new)
        return Q

    # a tray in the list that is not the drawn one: its rail is 2 mm longer
    other = lists.make(n, 'rail_unit', json.loads(T_[n]['values']) | dict(long=375.0))
    plant('a tray of the list with a longer rail than the drawn one', faults(R, T_, signs | {n: lists.sign(other)}), 'older tray')  # fmt: skip
    plant('a new tray in the list that nobody drew', faults(R, T_ | {'rail 500 mm': T_[n]}, signs | {'rail 500 mm': signs[n]}), 'has no drawing')  # fmt: skip
    plant('a drawing whose tray has gone from the list', faults(R, {k: v for k, v in T_.items() if k != n}, signs), 'has no tray')  # fmt: skip
    a = next(r for r in R if r['tray'] == n and 'bar' in r['holds'])
    plant('a nest on one dowel', faults(one(n, a['nest'], pins=a['pins'].split('|')[0]), T_, signs), 'do not hold it')
    plant('a dowel 3 mm beside its hole', faults(one(n, a['nest'], pins='-64.5 160|-67.5 250'), T_, signs), 'beside the holes')  # fmt: skip
    plant('a foot longer than the printer', faults(one(n, a['nest'], x='-84 -56', y='200 460'), T_, signs), 'printer')
    plant('a foot over the edge of the tray', faults(one(n, a['nest'], x='-150 -56'), T_, signs), 'over the edge')
    plant('a wall that stands in the bar', faults(one(n, a['nest'], added='-79 300 0 -77 320 25'), T_, signs), 'stands in the bar')  # fmt: skip
    b = next(r for r in R if r['tray'] == n and r['nest'] != a['nest'] and r['material'] == 'PETG')
    plant('two feet in one place', faults(one(n, a['nest'], feet=b['feet']), T_, signs), 'foot of another nest')
    d = 'screw drive, block 40, motor 45 aside'
    keep = {q['nest'] for q in R if q['tray'] == d and 'cover' in q['holds']}
    Q = copy()
    for r in Q:
        if r['tray'] == d and r['nest'] in keep:
            r['added'] = ''
    plant('a cover that hangs in the air', faults(Q, T_, signs), 'nothing carries the cover')
    c = next(r for r in R if r['tray'] == d and r['added'] and r['nest'] not in keep)
    plant('a wall in the way of the nut holder when the axis runs in', faults(one(d, c['nest'], added=c['added'] + '|20 450 0 24 454 40'), T_, signs), 'way of the axis')  # fmt: skip
    # the shorter trays of a set
    lanes = 'rails MGN9, three lanes'
    for m in [q for q in MEMBERS[lanes] if q != T_[lanes]['name']][:1]:
        s = MEMBERS[lanes][m]
        keep, s.nests = s.nests, [(k, b + np.array([0, 2.0, 0, 0, 2.0, 0])) for k, b in s.nests]
        plant(
            'a short tray whose nests stand 2 mm beside those of the long one',
            faults(R, T_, signs),
            'asks for other nests',
        )
        s.nests, keep = keep, s.parts['bar 1']
        s.parts['bar 1'] = [b + np.array([0, 0, 6.0, 0, 0, 6.0]) for b in keep]
        plant('a short rail that nothing carries', faults(R, T_, signs), 'nothing carries the bar 1')
        s.parts['bar 1'] = keep
    # a block in the way of the jaws, for the moves themselves
    global walls
    real = walls
    walls = lambda s, blocks: real(s, blocks) + [('bar', 'left', [np.array([-84.0, 440, 0, -80.15, 460, 60])])]  # noqa: E731, E501  # fmt: skip
    try:
        plant('a wall 60 mm high beside a bar that the jaws hold', played((n, T_[n], T_[n], []))[2], 'wall left of bar')  # fmt: skip
    finally:
        walls = real
    print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
    return not all(seen)


def stl(name, folder):
    to = pathlib.Path(folder)
    to.mkdir(parents=True, exist_ok=True)
    for r in rows(TABLE):
        if r['tray'] == name and r['material'] == 'PETG':
            f = to / f'{name} {r["nest"]}.stl'
            f.write_bytes(solid(boxes(r['blocks']) + boxes(r['added']) + boxes(r['feet'])))
            print(f)


def solid(B):
    """The outside of all boxes together, as triangles. Holes for dowels (6 mm) and screws (4.4 mm, head 8 mm) are drilled after printing."""
    b = np.array(B)
    grid_ = tuple(np.unique(np.round(b[:, [k, k + 3]], 3)) for k in range(3))
    full = np.zeros([len(g) + 1 for g in grid_], bool)
    for v in np.round(b, 3):
        i, j, k = ((np.searchsorted(g, v[n]) + 1, np.searchsorted(g, v[n + 3]) + 1) for n, g in enumerate(grid_))
        full[i[0] : i[1], j[0] : j[1], k[0] : k[1]] = True
    tri = []
    for d in range(3):
        u, v = (d + 1) % 3, (d + 2) % 3
        step = np.diff(full.astype(int), axis=d)
        for at in np.argwhere(step):
            c = np.zeros((4, 3))
            c[:, d] = grid_[d][at[d]]
            c[:, u] = grid_[u][[at[u] - 1, at[u], at[u], at[u] - 1]]
            c[:, v] = grid_[v][[at[v] - 1, at[v] - 1, at[v], at[v]]]
            if step[tuple(at)] > 0:
                c = c[::-1]
            tri += [(c[0], c[1], c[2]), (c[0], c[2], c[3])]
    out = [b'nest'.ljust(80), struct.pack('<I', len(tri))]
    for t in tri:
        out.append(struct.pack('<12fH', 0, 0, 0, *np.concatenate(t), 0))
    return b''.join(out)


if __name__ == '__main__':
    if '--stl' in sys.argv:
        sys.exit(stl(*sys.argv[sys.argv.index('--stl') + 1 :][:2]))
    sys.exit(test() if '--test' in sys.argv else check() if '--check' in sys.argv else main())
