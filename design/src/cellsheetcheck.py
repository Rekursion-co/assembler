"""Reads the finished files in design/<cell>/build back and compares them with the tables of the cell. Shares no code with cellsheets.py and its helpers.

    python cellsheetcheck.py             all cells, our own linear unit and the pallets of the mill
    python cellsheetcheck.py Gauge       one cell
    python cellsheetcheck.py --test      plants faults, each has to be noticed

sheets      every made part on one page with the right number, material, mass and size. Every screw hole, thread, bore and slot in the table at its place, with a red cross on the
            drawing, and no line in the table that the cell does not know. The outline is drawn where the shapes have their edge, in all three views. No text beside the page
holes       the list has each hole of each screw and each bore once             cuts      stock is bigger than the part, enough mass, a maker that exists on the first day
sequence    each part, screw and fixing once, nothing that comes later is needed, torque, tool, the key and the way in of each part are tried again with own geometry
inspection  each fit has a line with the limits of ISO 286                       points    problems found again in another way have to be on the list
fixings     every fixing in words is a screw of the cell, a hole that is drawn, a line in marked.csv or a text on the sheet. The room behind each marked hole is measured again, and
            each seam in welds.csv
numbers     no part number stands for two different parts, over all sets that have a build folder, also when only one cell is asked for
patterns    rows of equal pieces that share one line: the places are worked out again from the words on the sheet, from the table of the cell and from the list, and all three have to
            agree. Each piece is on the drawing, each section shows its edges, and each limit of cell_limits.csv is on a sheet and in the measuring list
"""

import collections as C, concurrent.futures as cf, csv, fnmatch, io, json, math, pathlib, re, sys, types

sys.dont_write_bytecode = True
import cellsets
import lightparts
import fitz
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
CELLS = *cellsets.DRAWN, 'Linear', 'Mill/pallet', 'Mill/clip', 'LongMill/bed', 'LongMill/head', 'Axis/bench'
FILES = 'open_points.csv', 'cut_list.csv', 'holes.csv', 'inspection.csv', 'sequence.csv'
SOME = 'marked.csv', 'welds.csv', 'patterns.csv'  # a cell without a weld has no such file
FREE = {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9, 10: 11}  # ISO 273, medium
CORE = {2: 1.6, 3: 2.5, 4: 3.3, 5: 4.2, 6: 5, 8: 6.8, 10: 8.5}
HEADS = {3: 6.5, 4: 8, 5: 10, 6: 11, 8: 15, 10: 18}  # pocket for a cylinder head
HEX = {3: (2.5, 58, 20), 4: (3, 66, 23), 5: (4, 74, 29), 6: (5, 85, 33), 8: (6, 96, 38), 10: (8, 108, 44)}
NM = dict(alu={3: 1.0, 4: 2.4, 5: 4.8, 6: 8.2, 8: 19.8}, steel={3: 1.2, 4: 2.8, 5: 5.5, 6: 9.5, 8: 23})
WEIGHT = {
    'EN': 2.7,
    'S2': 7.85,
    'C4': 7.85,
    'Cf': 7.85,
    'PO': 1.41,
    'PE': 1.27,
    'mi': 2.3,
    'br': 8.45,
    'GP': 1.85,
    'PT': 2.2,
    'po': 1.2,
    'PU': 1.2,
    'pl': 1.6,
    'plywood': 0.65,
    'spring steel': 7.9,
    'bronze': 8.8,
}
# ISO 286-2, limits in micrometres: up to this diameter, H6, H7, N7, G7. h6 is H6 the other way round
ISO = [
    (3, (6, 0), (10, 0), (-4, -14), (12, 2)), (6, (8, 0), (12, 0), (-4, -16), (16, 4)), (10, (9, 0), (15, 0), (-4, -19), (20, 5)), (18, (11, 0), (18, 0), (-5, -23), (24, 6)),
    (30, (13, 0), (21, 0), (-7, -28), (28, 7)), (50, (16, 0), (25, 0), (-8, -33), (34, 9)), (80, (19, 0), (30, 0), (-9, -39), (40, 10)), (120, (22, 0), (35, 0), (-10, -45), (47, 12)),
    (180, (25, 0), (40, 0), (-12, -52), (54, 14)),
]  # fmt: skip
NUM = r'-?\d+(?:\.\d+)?'
ROW = re.compile(rf'^\s*(\d+) ([xyz])\s+([xyz]) ({NUM})\s+([xyz]) ({NUM})\s+({NUM})\s+({NUM})\s\s(.*)$')
PT = 72 / 25.4


def table(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def weight(material):
    return WEIGHT.get(material) or WEIGHT[material[:2]]


def iso(d, code):
    row = next(r for r in ISO if d <= r[0])
    if code == 'h6':
        return 0, -row[1][0]
    return row[1 + ('H6', 'H7', 'N7', 'G7').index(code)]


# ---------------------------------------------------------------- the cell, from its tables


class Body:
    """One box or round of shapes.csv."""

    def __init__(s, r):
        s.a = np.array([float(r['x0']), float(r['y0']), float(r['z0'])])
        s.b = np.array([float(r['x1']), float(r['y1']), float(r['z1'])])
        s.round, s.r, s.inner = r['shape'] == 'rod', float(r['r'] or 0), float(r['inner'] or 0)
        v = s.b - s.a
        s.len = float(np.linalg.norm(v))
        s.v = v / s.len
        side = s.r * np.sqrt(np.clip(1 - s.v**2, 0, 1)) if s.round else 0
        s.lo, s.hi = np.minimum(s.a, s.b) - side, np.maximum(s.a, s.b) + side
        s.axis = next((k for k in range(3) if abs(abs(s.v[k]) - 1) < 1e-9), None) if s.round else None

    def within(s, P, e=0.0):
        if not s.round:
            return ((P > s.a + e) & (P < s.b - e)).all(1)
        t = (P - s.a) @ s.v
        d2 = ((P - s.a) ** 2).sum(1) - t * t
        ok = (t > e) & (t < s.len - e) & (d2 < max(0, s.r - e) ** 2)
        return ok & (d2 > (s.inner + e) ** 2) if s.inner else ok


def inside(L, P, e=0.0):
    """Which points lie in one of these bodies. A body only meets the points beside it: a plate can have hundreds of holes."""
    out = np.zeros(len(P), bool)
    if not len(P) or not L:
        return out
    room = 2 * abs(e) + 1e-9
    X = [P[:, k] for k in range(3)]
    lo, hi = np.array([x.min() for x in X]), np.array([x.max() for x in X])
    A, B = np.array([q.lo for q in L]) - room, np.array([q.hi for q in L]) + room
    near = np.flatnonzero(((A <= hi) & (B >= lo)).all(1))
    if len(near) < 4:
        for n in near:
            out |= L[n].within(P, e)
        return out
    k = int(np.argmax(hi - lo))
    o = np.argsort(X[k], kind='stable')
    Q, row, on = P[o], X[k][o], np.zeros(len(P), bool)
    for n, a, b in zip(near, np.searchsorted(row, A[near, k]), np.searchsorted(row, B[near, k], 'right')):
        if a < b:
            on[a:b] |= L[n].within(Q[a:b], e)
    out[o] = on
    return out


class Item:
    def __init__(s, r):
        s.__dict__.update(no=int(r['no']), name=r['name'], make=r['make'], material=r['material'], note=r['note'])
        s.plus, s.minus, s.ends, s.kept = [], [], None, None
        s.lone, s.sets = s.minus, []  # cuts that belong to no pattern, and the patterns

    def done(s):
        s.lo, s.hi = np.min([q.lo for q in s.plus], 0), np.max([q.hi for q in s.plus], 0)
        s.corner = s.lo

    def metal(s, P, e=0.0, minus=None):
        out = np.zeros(len(P), bool)
        near = ((P > s.lo - 1e-9) & (P < s.hi + 1e-9)).all(1)
        Q = P[near]
        if len(Q):
            out[near] = inside(s.plus, Q, e) & ~inside(s.minus if minus is None else minus, Q, -e)
        return out

    def edge(s):
        """Lowest and highest place that still has metal. A cut can take a corner away."""
        s.ends = s.ends or s.look()
        return s.ends

    def look(s):
        lo, hi = s.lo.copy(), s.hi.copy()
        for k in range(3):
            if not any(c.lo[k] <= s.lo[k] + 0.01 or c.hi[k] >= s.hi[k] - 0.01 for c in s.minus):
                continue
            low = high = None
            i, j = [v for v in range(3) if v != k]
            for q in s.plus + s.minus:
                P = []
                if low is not None and q.lo[k] >= low and q.hi[k] <= high:
                    continue  # no point of it can lie further out than what has been found
                if q.round and q.axis is not None and q.axis != k:
                    g = np.linspace(0, 2 * math.pi, 14401)
                    o = 3 - k - q.axis
                    for t in np.linspace(q.a[q.axis] + 0.01, q.b[q.axis] - 0.01, 5):
                        T = np.zeros((len(g), 3))
                        T[:, q.axis], T[:, k], T[:, o] = t, q.a[k] + q.r * np.cos(g), q.a[o] + q.r * np.sin(g)
                        P.append(T)
                else:
                    U, V = np.meshgrid(
                        np.linspace(q.lo[i] + 0.01, q.hi[i] - 0.01, 60), np.linspace(q.lo[j] + 0.01, q.hi[j] - 0.01, 60)
                    )
                    for t in (q.lo[k], q.hi[k]):
                        T = np.zeros((U.size, 3))
                        T[:, i], T[:, j], T[:, k] = U.ravel(), V.ravel(), t
                        P.append(T)
                P = np.concatenate(P)
                up, down = P.copy(), P.copy()
                up[:, k] += 0.02
                down[:, k] -= 0.02
                z = P[s.metal(up) | s.metal(down), k]
                if len(z):
                    low, high = (z.min(), z.max()) if low is None else (min(low, z.min()), max(high, z.max()))
            if low is None:
                raise ValueError(f'{s.name}: the cuts leave nothing of it')
            lo[k], hi[k] = low, high
        return lo, hi

    def volume(s, holes=(), n=150000, minus=None):
        """Boxes exactly, cell by cell between all their faces. With rounds by random points inside each shape, each counted once where shapes overlap."""
        minus = s.minus if minus is None else minus
        if not any(q.round for q in s.plus + minus):
            Z = [
                sorted({float(v) for q in s.plus + minus for v in (q.a[k], q.b[k]) if s.lo[k] <= v <= s.hi[k]})
                for k in range(3)
            ]
            M = [(np.array(z[1:]) + np.array(z[:-1])) / 2 for z in Z]
            on = s.metal(np.array(np.meshgrid(*M, indexing='ij')).reshape(3, -1).T, 0, minus)
            big = np.multiply.outer(np.multiply.outer(np.diff(Z[0]), np.diff(Z[1])), np.diff(Z[2])).ravel()
            return float(big[on].sum()) - sum(math.pi / 4 * d * d * (b - a) for *_, a, b, d in holes)
        g = np.random.default_rng(7)
        whole = 0.0
        for q in s.plus:
            if q.round:
                a, r = g.uniform(0, 2 * math.pi, n), np.sqrt(g.uniform(q.inner**2, q.r**2, n))
                e = np.cross(q.v, [1.0, 0, 0] if abs(q.v[0]) < 0.9 else [0, 1.0, 0])
                e /= np.linalg.norm(e)
                P = (
                    q.a
                    + np.outer(g.uniform(0, q.len, n), q.v)
                    + (r * np.cos(a))[:, None] * e
                    + (r * np.sin(a))[:, None] * np.cross(q.v, e)
                )
                v = math.pi * (q.r**2 - q.inner**2) * q.len
            else:
                P = g.uniform(q.a, q.b, (n, 3))
                v = float(np.prod(q.b - q.a))
            times = sum(o.within(P).astype(int) for o in s.plus)
            out = inside(minus, P)
            for k, c, a, b, d in holes:
                o = [i for i in range(3) if i != k]
                out |= (P[:, k] > a) & (P[:, k] < b) & (np.hypot(P[:, o[0]] - c[o[0]], P[:, o[1]] - c[o[1]]) < d / 2)
            part = float(np.mean((~out) / np.maximum(times, 1)))
            if n < 1e6 and 0 < part < 0.1:  # thin walls: few of the points hit metal
                return s.volume(holes, 20 * n, minus)
            whole += v * part
        return whole


class Bolt:
    def __init__(s, i, r):
        s.i, s.m, s.long, s.sink = i, int(float(r['size'][1:])), float(r['long']), float(r['sink'])
        s.at = np.array([float(r[k]) for k in 'xyz'])
        s.way = np.array([float(v) for v in r['way'].split()])
        s.k = int(np.argmax(abs(s.way)))
        s.names = r['parts'].split(' + ')
        s.text = f"{r['size']}x{float(r['long']):g}"
        s.nm = None  # a torque that a pattern asks for


class Many:
    """A row of patterns.csv: many equal pieces and where they stand."""

    def __init__(s, r):
        s.r, s.id, s.part = r, r['id'], r['part']
        v = lambda k: np.array([float(x) for x in r[k].split()] or [0.0] * 3)
        s.size, s.way, s.k = v('size'), v('way'), int(np.argmax(abs(v('way'))))
        s.hole = not s.size.any()
        s.at = field(np.array([float(r[k]) for k in 'xyz']), int(r['n']), v('step'), int(r['m'] or 1), v('step2'), int(r['families'] or 1), v('shift'), r['until'])  # fmt: skip

    def bodies(s):
        """What each piece takes away."""
        f = lambda k: float(s.r[k] or 0)
        out = []
        for p in s.at:
            if s.hole:
                for d, t in ((f('dia'), f('deep')), (f('head_dia'), f('head_deep'))):
                    if d:
                        a, b = p - 0.5 * s.way, p + t * s.way
                        out.append(Body(dict(zip(('x0', 'y0', 'z0', 'x1', 'y1', 'z1'), (*a, *b)), shape='rod', r=d / 2, inner=0)))  # fmt: skip
            else:
                a, b = p.copy(), p + s.size
                (a if s.way[s.k] > 0 else b)[s.k] += -0.5 if s.way[s.k] > 0 else 0.5
                out.append(Body(dict(zip(('x0', 'y0', 'z0', 'x1', 'y1', 'z1'), (*a, *b)), shape='box', r=0, inner=0)))
        return out


def field(first, n, step, m, step2, fam, shift, until):
    out = []
    for i in range(n):
        for j in range(m):
            p = first + i * step + j * step2 + i % fam * shift
            if not until or p['xyz'.index(until[0])] <= float(until[1:]) + 1e-6:
                out.append(p)
    return np.array(out)


class Tables:
    def __init__(s, name, change=None):
        s.name = name
        T = {f: table(H / name / 'data' / f'{f}.csv') for f in ('parts', 'shapes', 'screws', 'held')}
        for f, p in (('around', 'data'), ('patterns', 'data'), ('details', 'data'), ('make', 'inputs')):
            f_ = H / name / p / f'{f}.csv'
            T[f] = table(f_) if f_.exists() else []
        if change:
            change(T)
        s.order = {}  # part: the row that says how many of it a workshop makes
        for r in T['parts']:
            for q in T['make']:
                if fnmatch.fnmatchcase(r['name'], q['part']) and r['group'] == q['group']:
                    s.order[r['name']] = q
        s.items = [Item(r) for r in T['parts'] if not T['make'] or r['name'] in s.order]
        s.by = {p.name: p for p in s.items}
        for r in T['shapes']:
            if r['name'] in s.by:
                (s.by[r['name']].plus if r['what'] == 'add' else s.by[r['name']].minus).append(Body(r))
        [p.done() for p in s.items]
        s.bolt = {i: Bolt(i, r) for i, r in enumerate(T['screws'], 1)}
        s.bolts = [b for b in s.bolt.values() if all(n in s.by for n in b.names)]
        s.held = [r for r in T['held'] if r['part'] in s.by]
        s.details, s.lost = T['details'], []
        for r in T['patterns']:
            q, p = Many(r), s.by[r['part']]
            p.sets.append(q)
            p.lone = [c for c in p.lone if not s.stands(p, q, c)]
        for b in s.bolts:
            b.grips = {r['part'] for r in s.held if len(b.names) == 1 and r['by'] == b.names[0]}
            b.grips |= {r['by'] for r in s.held if len(b.names) == 1 and r['part'] == b.names[0]}
        s.walls = [[float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1')] for r in T['around']]
        s.facts = table(H / 'inputs/cell_bought.csv')
        s.made = [p for p in s.items if p.make != 'buy']
        s.drawn = [
            p for p in s.items if p.make == 'buy' and 'to our drawing' in p.note
        ]  # the maker works to a sheet of ours
        s.holes = C.defaultdict(list)
        [s.follow(b) for b in s.bolts]
        for p in s.items:
            for q in p.sets:
                s.holes[p.name] = [h for h in s.holes[p.name] if not s.serves(p, q, h)]

    def stands(s, p, q, c):
        """Is this cut of the shapes a piece of the pattern? If it nearly is, somebody has moved one of the two."""
        o = [k for k in range(3) if k != q.k]
        if q.hole:
            if not c.round or c.axis != q.k:
                return False
            d = np.abs(q.at[:, o] - c.a[o]).max(1).min()
        else:
            if c.round:
                return False
            a, b = np.maximum(c.a, p.lo), np.minimum(c.b, p.hi)
            if np.abs(b - a - q.size).max() > 0.02:
                return False
            d = np.abs(q.at - a).max(1).min()
        if 0.02 < d < 2:
            s.lost.append(f'{p.name} {q.id}: the shapes have a piece {d:.2f} mm beside its place')
        return d < 2

    def serves(s, p, q, h):
        """Does a hole of the pattern take this screw?"""
        b, r = h['bolt'], q.r
        if not q.hole or b.k != q.k:
            return False
        o = [k for k in range(3) if k != q.k]
        if np.abs(q.at[:, o] - b.at[o]).max(1).min() > 0.02:
            return False
        if h['kind'] == 'thread':
            long = min(h['z'], h['tip']) - h['a']
            if r['screw'] != f'M{b.m}' or float(r['thread_mm']) < long + 0.5 or float(r['deep']) < float(r['thread_mm']) + 2 or not near(float(r['dia']), CORE[b.m]):  # fmt: skip
                s.lost.append(f'{p.name} {q.id}: screw {b.i} needs {long:.1f} mm of M{b.m}')
        elif h['kind'] == 'clearance' and not near(float(r['dia']), FREE[b.m]):
            s.lost.append(f'{p.name} {q.id}: wrong hole for screw {b.i}')
        elif h['kind'] == 'counterbore' and not (float(r['head_dia']) >= 1.7 * b.m + 0.4 and near(float(r['head_deep']), b.sink)):  # fmt: skip
            s.lost.append(f'{p.name} {q.id}: no room for the head of screw {b.i}')
        b.nm = float(r['nm']) if r['nm'] else b.nm
        return True

    def follow(s, b):
        """Where the middle line of a screw runs in the metal of its parts: holes it needs, in the world."""
        T = (
            np.arange(-1.0, b.sink + b.long + 60, 0.02) + 0.0073
        )  # never just on the face where two bodies of one part touch
        P = b.at + np.outer(T, b.way)
        b.span = {}
        reach, hull = -1.0, None
        slit = len(b.names) == 1  # head and thread in one part, with a slit between them
        walk = b.names * 2 if slit else b.names
        for n, name in enumerate(walk):
            last = n == len(walk) - 1
            on = s.by[name].metal(P)
            e = np.diff(np.concatenate([[0], on.astype(int), [0]]))
            R = [(T[a], T[z - 1]) for a, z in zip(np.nonzero(e > 0)[0], np.nonzero(e < 0)[0])]
            R = [q for q in R if q[1] - q[0] > 0.1]
            # a plug in a tube: the screw meets it between the two walls of the part before
            plug = bool(R and hull and hull[0] + 0.3 < R[0][0] and R[-1][1] < hull[1] - 0.3)
            first_ = plug and n == 1
            if R and not plug:
                hull = (R[0][0], R[-1][1]) if s.by[name].make == 'bar' else None
            R = [q for q in R if q[0] < b.sink + b.long and (plug or q[1] > reach)]
            if not R:
                continue
            if last or slit:
                R = R[:1]
            b.span[name] = R
            reach = max(reach if plug else -1.0, R[-1][1] + (0.05 if slit else -0.05))
            for a, z in R:
                if last:
                    s.holes[name].append(dict(kind='thread', bolt=b, a=a, z=z, tip=b.sink + b.long))
                    continue
                if (n == 0 or first_) and b.sink > 0.05 and a < b.sink - 0.05:
                    s.holes[name].append(dict(kind='counterbore', bolt=b, a=a, z=min(z, b.sink)))
                    a = b.sink
                if z - a > 0.05:
                    s.holes[name].append(dict(kind='clearance', bolt=b, a=a, z=z))


# ---------------------------------------------------------------- the drawings, read back


class Page:
    """What one page says and shows."""

    def __init__(s, page):
        s.number = page.number + 1
        s.rows, s.other, s.text, s.off = [], [], [], []
        w, h = page.rect.width, page.rect.height
        spans = []
        for b in page.get_text('dict', flags=fitz.TEXT_PRESERVE_WHITESPACE, clip=fitz.Rect(-3000, -3000, 6000, 6000))[
            'blocks'
        ]:
            for l in b.get('lines', ()):
                t = ''.join(q['text'] for q in l['spans'])
                q = l['spans'][0]
                spans.append((t, q['size'], q['font'], q['origin'], l['bbox']))
                x = l['bbox']
                if t.strip() and (x[0] < 2 or x[1] < 2 or x[2] > w - 2 or x[3] > h - 2):
                    s.off.append(t.strip()[:60])
        s.title = (
            next((t for t, z, f, *_ in spans if 'Bold' in f and 'Courier' not in f and (z > 11.5 or o_top(_))), '')
            if spans
            else ''
        )
        column = sorted(
            (q for q in spans if q[3][0] > 700 or s.title.endswith(', continued')),
            key=lambda q: (q[3][0] > 550 and s.title.endswith(', continued'), q[3][1]),
        )
        last = None
        for t, *_ in column:
            m = ROW.match(t)
            if m:
                g = m.groups()
                last = dict(
                    n=int(g[0]),
                    k='xyz'.index(g[1]),
                    at={'xyz'.index(g[2]): float(g[3]), 'xyz'.index(g[4]): float(g[5])},
                    a=float(g[6]),
                    b=float(g[7]),
                    what=g[8],
                )
                s.rows.append(last)
                continue
            m = re.match(r'^\s*(\d+) -\s+(.*)$', t)
            if m:
                last = dict(n=int(m[1]), what=m[2])
                s.other.append(last)
                continue
            m = re.match(r'^\s*\| (.*)$', t)
            if m and last:
                last['what'] += ' ' + m[1]
                continue
            last = None
            s.text.append(t)
        s.said = ' '.join(s.text)
        s.names = {t: o for t, z, f, o, _ in spans if t in ('from above', 'from the front', 'from the right')}
        s.black, s.red, s.blue, s.dark = [], [], [], []
        s.spans = [(t.strip(), o) for t, z, f, o, _ in spans]
        for d in page.get_drawings():
            c, wide = d['color'], d['width'] or 0
            blue = c and c[2] > 0.4 and c[0] < 0.1
            if blue:  # pieces of a pattern are thin, the edges of a section are thick
                ring = [v for q in d['items'] if q[0] == 'c' for v in q[1:]]
                for n in range(0, len(ring), 16):  # a circle is four curves of four points
                    x, y = [v.x for v in ring[n : n + 16]], [v.y for v in ring[n : n + 16]]
                    e = (min(x) + max(x)) / 2, (min(y) + max(y)) / 2, (max(x) - min(x)) / 2
                    s.blue.append(e[:2]) if wide < 0.5 else None
                    if wide > 0.5:
                        g = np.linspace(0, 2 * math.pi, 61)
                        X, Y = e[0] + e[2] * np.cos(g), e[1] + e[2] * np.sin(g)
                        s.dark += list(zip(X, Y, X[1:], Y[1:]))
                for q in d['items']:
                    if q[0] == 're' and wide < 0.5:
                        s.blue.append(((q[1].x0 + q[1].x1) / 2, (q[1].y0 + q[1].y1) / 2))
                    if q[0] == 'l' and wide > 0.5:
                        s.dark.append((q[1].x, q[1].y, q[2].x, q[2].y))
            for q in d['items']:
                if q[0] != 'l':
                    continue
                e = (q[1].x, q[1].y, q[2].x, q[2].y)
                if c and max(c) < 0.01 and wide > 0.6:
                    s.black.append(e)
                elif c and c[0] > 0.6 and c[1] < 0.1:
                    s.red.append(e)
        s.black, s.red = np.array(s.black).reshape(-1, 4), np.array(s.red).reshape(-1, 4)
        s.blue, s.dark = np.array(s.blue).reshape(-1, 2), np.array(s.dark).reshape(-1, 4)


def o_top(rest):
    return rest[0][1] < 40


def pages(doc):
    """Pages that belong together, by the title."""
    out = []
    for p in doc:
        q = Page(p)
        if q.title == 'General notes':  # the last page of every set, finishcheck.py reads it
            continue
        if q.title.endswith(', continued') and out and out[-1].title == q.title[: -len(', continued')]:
            out[-1].rows += q.rows
            out[-1].other += q.other
            out[-1].off += q.off
        else:
            out.append(q)
    return out


def near(a, b, e=0.06):
    return abs(a - b) <= e


FIT = r'Ø(\d+(?:\.\d+)?) ([A-Za-z]\d+)'


def two_fits(s, rows, wrong=None):
    """The words of a sheet and the lines of its table have to name the same fit for the same diameter."""
    fits_ = lambda text: [(float(d), c[0].isupper(), c) for d, c in re.findall(FIT, text)]
    said = fits_(re.sub(r'(Ø[\d.]+) ([A-Z]\d+)/([a-z]\d+)', r'\1 \2 \1 \3', s.said))
    out = []
    for r in rows:
        for d, hollow, code in fits_(r['what']):
            named = {c for e, h, c in said if (e, h) == (d, hollow)}
            if named and (wrong or code) not in named:
                out.append(f"Ø{d:g} is {code} in the table and {' or '.join(sorted(named))} in the words")
    line = {r['n']: re.findall(FIT, r['what']) for r in rows if re.search(FIT, r['what'])}
    for n, d, code in (
        [] if wrong else re.findall(rf'[Ll]ine (\d+)[^:;.]*: {FIT}', s.said)
    ):  # a step at the lathe repeats the fit of its line
        if int(n) in line and (d, code) not in line[int(n)]:
            out.append(f"line {n} is {' '.join(line[int(n)][0])} in the table and {d} {code} in a step")
    return out


def sheet(t, s):
    """Everything wrong with one sheet."""
    bad = []
    say = lambda x: bad.append(f'sheet {s.number} {s.title}: {x}')
    m = re.match(rf'{t.name} (\d+) (.+)$', s.title)
    if not m or m[2] not in t.by:
        return [f'sheet {s.number}: "{s.title}" is no part of the cell']
    p = t.by[m[2]]
    if p.no != int(m[1]):
        say('wrong number in the title')
    for x in s.off:
        say(f'text beside the page: {x}')
    m = re.search(r'(\d+) off\. Parts: (.*?)\. (?:Mass|\d)', s.said)
    group = [x.split(' ', 1) for x in m[2].split(', ')] if m else []
    n = int(t.order[p.name]['pieces']) if t.order else len(group)
    if (
        not m
        or int(m[1]) != n
        or t.order
        and {x for _, x in group} != {q for q, r in t.order.items() if r is t.order[p.name]}
    ):
        say('the quantity does not fit the parts')
    s.group = [t.by.get(n) for _, n in group]
    if any(q is None or q.no != int(no) for q, (no, _) in zip(s.group, group)):
        return bad + [f'sheet {s.number}: a part that the cell does not have']
    if not s.said.startswith(f"{s.title} {t.order[p.name]['grade'] if t.order else p.material}"):
        say(f'material {p.material} is not on it')
    # equal parts have equal shapes
    form = lambda q: sorted(
        (b.round, *np.round(np.concatenate([b.a - q.lo, b.b - q.lo]), 2) + 0.0, b.r, b.inner, w)
        for w, L in ((1, q.plus), (0, q.lone))
        for b in L
    )
    for q in s.group[1:]:
        if form(q) != form(p) or q.material != p.material or len(t.holes[q.name]) != len(t.holes[p.name]):
            say(f'{q.name} is not the same part')
    lo, hi = p.edge()
    m = re.search(rf'Size ({NUM}) x ({NUM}) x ({NUM})', s.said)
    size = [float(v) for v in m.groups()] if m else [0, 0, 0]
    if any(abs(a - b) > 0.12 for a, b in zip(size, hi - lo)):
        say(f'size {size}, the shapes give {np.round(hi - lo, 2)}')
    cuts = [(h['bolt'].k, h['bolt'].at, *sorted((h['bolt'].at + h['bolt'].way * e)[h['bolt'].k] for e in (h['a'], min(h['z'], h.get('tip', 1e9) + 2))), {'thread': CORE, 'clearance': FREE, 'counterbore': HEADS}[h['kind']][h['bolt'].m]) for h in t.holes[p.name]]  # fmt: skip
    for q in (q for q in p.sets if q.hole):  # head and hole one after the other, or their common part counts twice
        sunk, deep = float(q.r['head_deep'] or 0), float(q.r['deep'])
        for a in q.at:
            for d, t0, t1 in ((q.r['head_dia'], 0, sunk), (q.r['dia'], sunk, deep)):
                if d:
                    cuts.append((q.k, a, *sorted(((a + t0 * q.way)[q.k], (a + t1 * q.way)[q.k])), float(d)))
    solid = p.lone + [c for c in p.minus if c not in p.lone and not c.round]
    kg = 0 if p.make == 'buy' else p.volume(cuts, minus=solid) * weight(p.material) * 1e-6
    m = re.search(rf'Mass ({NUM}(?:e-\d+)?) kg', s.said)
    if p.make != 'buy' and (not m or abs(float(m[1]) - kg) > 0.025 * kg + 0.0005):
        say(f'mass {m and m[1]}, the shapes give {kg:.3g} kg')
    # ---- the table against the screws, bores and slots
    used = set()
    for q in s.group[:1]:
        for h in t.holes[q.name]:
            b = h['bolt']
            a, z = sorted((b.at + b.way * h[e])[b.k] - lo[b.k] for e in 'az')
            word = {
                'thread': f'M{b.m}-6H',
                'clearance': f'Ø{FREE[b.m]:g} for M{b.m}',
                'counterbore': f'Ø{HEADS[b.m]:g} for the head of M{b.m}',
            }[h['kind']]
            fit = [
                r
                for r in s.rows
                if r['k'] == b.k
                and all(near(r['at'][k], b.at[k] - lo[k], 0.09) for k in r['at'])
                and r['what'].startswith(word)
            ]
            # a screw may run through two walls: each has a line of its own
            over = [r for r in fit if min(r['b'], z) - max(r['a'], a) > 0.6 * min(z - a, r['b'] - r['a'])]
            if not over:
                say(
                    f"no line for the {h['kind']} of screw {b.i} ({b.text}), {word} at {', '.join('xyz'[k] + f' {b.at[k] - lo[k]:.2f}' for k in range(3) if k != b.k)}"
                )
                continue
            used |= {r['n'] for r in over}
            if h['kind'] == 'thread':
                m = re.search(rf'thread ({NUM}) long, drill ({NUM})', over[0]['what'])
                bite = min(h['z'], h['tip']) - h['a']
                if (
                    not m
                    or float(m[1]) < bite - 0.3
                    or not near(float(m[2]), CORE[b.m])
                    or over[0]['b'] - over[0]['a'] < min(float(m[1]), h['z'] - h['a']) - 0.1
                ):
                    say(f"thread of screw {b.i} is too short or has the wrong drill: {over[0]['what']}")
        rounds = (
            [(c, c.r) for c in q.lone if c.round]
            + [(c, c.inner) for c in q.plus if c.round and c.inner]
            + [
                (c, -c.inner) for c in q.lone if c.round and c.inner
            ]  # what stands in the middle of a ring that is milled away
            + [(c, -c.r) for c in q.plus if c.round]
        )
        # small bars of a printed part may stand in one line with their number: they come out of the STEP file
        free = p.make == 'print' and next(
            (m for x in s.other if (m := re.match(r'(\d+) small bars make its free shape', x['what']))), None
        )
        small = sum(c.round and c.r < 2.5 for c in q.plus)
        if free and int(free[1]) != small:
            say(f'{free[1]} small bars on the sheet, the cell has {small}')
        for c, r in rounds:
            if c.axis is None:
                P = c.a + np.outer(np.linspace(0, c.len, 50), c.v) + (abs(r) + 0.1) * np.cross(c.v, np.eye(3)[int(np.argmin(abs(c.v)))]) / np.linalg.norm(np.cross(c.v, np.eye(3)[int(np.argmin(abs(c.v)))]))  # fmt: skip
                if (
                    r > 0
                    and q.metal(P).any()
                    and not any(
                        'leans' in x['what']
                        and re.search(rf'Ø({NUM})', x['what'])
                        and abs(float(re.search(rf'Ø({NUM})', x['what'])[1]) - 2 * r) < 0.12
                        for x in s.other
                    )
                ):
                    say(f'no line for a leaning bore Ø{2 * r:g}')
                continue
            fit = [x for x in s.rows if x['k'] == c.axis and all(near(x['at'][k], c.a[k] - lo[k], 0.09) for k in x['at']) and (m := re.search(rf'[ØR]({NUM})', x['what'])) and (near(float(m[1]), 2 * abs(r), 0.12) or near(float(m[1]), abs(r), 0.06) and 'round R' in x['what'])]  # fmt: skip
            for x in s.rows:  # the end of a slot: its line names both middles
                if x['k'] == c.axis and x['what'].startswith(f'slot {2 * r:g} wide, round ends'):
                    ends = [{'xyz'.index(k): float(v) for k, v in re.findall(rf'([xyz]) ({NUM})', e)} for e in x['what'].partition(' at ')[2].split(' and ')]  # fmt: skip
                    fit += [x for e in ends if all(near(v, c.a[k] - lo[k], 0.09) for k, v in e.items())]
            used |= {x['n'] for x in fit}
            g = np.linspace(0, 2 * math.pi, 48, endpoint=False) + 0.03
            i, j = [k for k in range(3) if k != c.axis]
            P = np.zeros((48, 3))
            seen = False
            for z in np.linspace(max(c.lo[c.axis], q.lo[c.axis]) + 0.05, min(c.hi[c.axis], q.hi[c.axis]) - 0.05, 9):
                P[:, i], P[:, j], P[:, c.axis] = c.a[i] + (r + 0.05) * np.cos(g), c.a[j] + (r + 0.05) * np.sin(g), z
                on = q.metal(P)
                if r > 0:
                    P[:, i], P[:, j] = c.a[i] + (r - 0.05) * np.cos(g), c.a[j] + (r - 0.05) * np.sin(g)
                    on &= ~q.metal(P)
                else:  # the outside of a round: metal inside the edge, none outside
                    P[:, i], P[:, j] = c.a[i] + (r - 0.05) * np.cos(g), c.a[j] + (r - 0.05) * np.sin(g)
                    on &= ~q.metal(P)
                seen |= on.mean() > 0.55
            if seen and not fit and not (free and -2.5 < r < 0):
                say(f"no line for the {'bore' if r > 0 else 'round'} Ø{2 * abs(r):g} along {'xyz'[c.axis]}")
        for c in q.lone:
            if c.round:
                continue
            a, z = np.maximum(c.a, q.lo) - lo, np.minimum(c.b, q.hi) - lo
            if (z - a < 0.02).any():
                continue
            text = ', '.join(f"{'xyz'[k]} {a[k]:.2f} to {z[k]:.2f}" for k in range(3))
            hit = [x for x in s.other if (m := re.findall(rf'[xyz] ({NUM}) to ({NUM})', x['what'])) and len(m) == 3 and all(near(float(m[k][0]), a[k], 0.09) and near(float(m[k][1]), z[k], 0.09) for k in range(3))]  # fmt: skip
            if not hit:
                say(f'no line for the pocket {text}')
    for r in s.rows:
        if r['n'] not in used and re.search(r'M\d+-6H|for M\d|for the head|^Ø|^outside Ø', r['what']):
            say(f"line {r['n']} belongs to nothing in the cell: {r['what']}")
        m = re.search(rf'Ø({NUM}) ([HNGh][67]) \(([+-]?[\d.]+)/([+-]?[\d.]+)\)', r['what'])
        if m and any(abs(1000 * float(a) - b) > 0.51 for a, b in zip(m.groups()[2:], iso(float(m[1]), m[2]))):
            say(f"limits in line {r['n']} are not those of ISO 286: {r['what']}")
    for x in two_fits(s, s.rows):
        say(x)
    n = sorted(r['n'] for r in s.rows + s.other)
    if n != list(range(1, len(n) + 1)):
        say('the lines of the table are not numbered through')
    # ---- the drawing
    m = re.search(rf'Scale ({NUM}):({NUM}),', s.said)
    scale = float(m[1]) / float(m[2]) * PT if m else 1.0
    if len(s.names) != 3 or not len(s.black):
        return bad + [f'sheet {s.number} {s.title}: a view is missing']
    left = {'from above': (0, 1), 'from the front': (0, 2), 'from the right': (1, 2)}
    zero = {}
    x0, x1 = s.names['from the front'][0], s.names['from the right'][0]
    L, X, Y = hi - lo, (s.black[:, 0] + s.black[:, 2]) / 2, np.maximum(s.black[:, 1], s.black[:, 3])
    front = s.names['from the front'][1]
    for name, (i, j) in left.items():
        in_ = {
            'from above': (X < x1 - 3) & (Y < front),
            'from the front': (X < x1 - 3) & (Y > front),
            'from the right': (X > x1 - 3) & (Y > front),
        }[name]
        B = s.black[in_]
        if not len(B):
            say(f'nothing drawn {name}')
            continue
        box = B[:, [0, 2]].min(), B[:, [1, 3]].min(), B[:, [0, 2]].max(), B[:, [1, 3]].max()
        if (
            abs(box[2] - box[0] - L[i] * scale) > 0.8 + 0.12 * scale
            or abs(box[3] - box[1] - L[j] * scale) > 0.8 + 0.12 * scale
        ):  # a circle is drawn with straight pieces
            say(f'view {name} is not drawn to scale')
            continue
        zero[i, j] = box[0], box[3]
        for w in outline(p, lo, L, i, j, (B - [box[0], box[3], box[0], box[3]]) / scale * [1, -1, 1, -1]):
            say(f'{name}: {w}')
    for r in s.rows:
        v = tuple(sorted(r['at']))
        if v in zero:
            x, y = zero[v][0] + r['at'][v[0]] * scale, zero[v][1] - r['at'][v[1]] * scale
            R = s.red
            flat = len(R) and (
                (abs((R[:, 0] + R[:, 2]) / 2 - x) < 0.35 + 0.03 * scale)
                & (abs((R[:, 1] + R[:, 3]) / 2 - y) < 0.35 + 0.03 * scale)
            )
            if not len(R) or flat.sum() < 2:
                say(f"no cross on the drawing for line {r['n']}")
    return bad


def outline(p, lo, L, i, j, B):
    """Scan lines through a view: wherever the shape begins or ends, a black line has to be there. Holes of screws are left out."""
    k = 3 - i - j
    g = np.random.default_rng(3)
    z = sorted(
        {round(float(v), 3) for q in p.plus + p.lone for v in (q.lo[k], q.hi[k])} | {float(lo[k]), float(lo[k] + L[k])}
    )
    z = [v for v in z if lo[k] <= v <= lo[k] + L[k]]
    deep = {(a + b) / 2 for a, b in zip(z, z[1:])}
    if any(q.round for q in p.plus + p.lone):  # a round has its widest place anywhere between two faces
        deep |= {v + e for v in z for e in (-0.03, 0.03)} | {
            float(v)
            for q in p.plus
            if q.round
            for v in np.linspace(q.lo[k] + 0.05, q.hi[k] - 0.05, 241 if q.inner or len(p.lone) else 41)
        }
    deep = sorted(deep)
    out = []
    for along, across in ((i, j), (j, i)):
        for c in g.uniform(0.02, 0.98, 6) * L[across]:
            T = np.linspace(-0.01 * L[along], 1.01 * L[along], 400)
            on = np.zeros(len(T), bool)
            for n in range(8):  # every eighth depth first. Where one of them has metal, the others need no look
                some, left = deep[n::8], np.flatnonzero(~on)
                if not len(some) or not len(left):
                    continue
                P = np.zeros((len(left) * len(some), 3))
                P[:, along], P[:, across], P[:, k] = (
                    np.tile(lo[along] + T[left], len(some)),
                    lo[across] + c,
                    np.repeat(some, len(left)),
                )
                on[left] = p.metal(P, 0, p.lone).reshape(len(some), -1).any(0)
            for n in np.nonzero(np.diff(on.astype(int)))[0]:
                q = np.array([(T[n] + T[n + 1]) / 2, c] if along == i else [c, (T[n] + T[n + 1]) / 2])
                a, b = B[:, :2], B[:, 2:]
                v = b - a
                t = np.clip(((q - a) * v).sum(1) / np.maximum((v * v).sum(1), 1e-12), 0, 1)
                if np.hypot(*(a + t[:, None] * v - q).T).min() > (T[1] - T[0]) + 0.15 + 0.004 * L.max():
                    out.append(f"no edge drawn at {'xyz'[i]} {q[0]:.1f} {'xyz'[j]} {q[1]:.1f}")
    return out[:2]


def all_sheets(t, S):
    bad = [x for s in S for x in sheet(t, s)]
    return bad + whole(t, S)


def whole(t, S):
    n = C.Counter(q.name for s in S for q in getattr(s, 'group', ()) if q)
    return [
        f'{p.name}: on {n[p.name]} sheets' for p in (t.items if t.order else t.made + t.drawn) if n[p.name] != 1
    ] + [
        f'{q}: a bought part has a sheet' for q in n if t.by[q].make == 'buy' and not t.order and t.by[q] not in t.drawn
    ]


# ---------------------------------------------------------------- the lists


def holes(t, F, S):
    bad = []
    R = F['holes.csv']
    page = {q.name: s.number for s in S for q in s.group if q}
    got = C.defaultdict(list)
    for r in R:
        got[r['part'], r['kind'], r['screw_row']].append(r)
        p = t.by.get(r['part'])
        if not p or p.no != int(r['part_no']) or (r['who'] == 'make') != (p.make != 'buy'):
            bad.append(f"holes.csv {r['no']}: wrong part")
        elif p.make != 'buy' and int(r['page'] or 0) != page.get(p.name):
            bad.append(f"holes.csv {r['no']}: {p.name} is not on page {r['page']}")
        if r['fit'] and r['fit'] not in ('H6', 'H7', 'N7', 'G7'):
            bad.append(f"holes.csv {r['no']}: fit {r['fit']}")
    lows = {}
    n = 0
    for name, L in t.holes.items():
        p = t.by[name]
        lo = lows.setdefault(name, p.edge()[0] if p.make != 'buy' else p.lo)
        for h in L:
            b = h['bolt']
            n += 1
            at = b.at + b.way * h['a'] - lo
            G = [
                r
                for r in got[name, h['kind'], str(b.i)]
                if all(near(float(r['xyz'[k]]), at[k], 0.12) for k in range(3))
            ]
            if not G:
                bad.append(f"holes.csv: no {h['kind']} for screw {b.i} in {name} at {np.round(at, 2)}")
                continue
            r = G[0]
            d = {'thread': CORE, 'clearance': FREE, 'counterbore': HEADS}[h['kind']][b.m]
            if (
                not near(float(r['dia']), d)
                or r['way'] != ('+' if b.way[b.k] > 0 else '-') + 'xyz'[b.k]
                or (h['kind'] == 'thread') != (r['thread'] == f'M{b.m}')
            ):
                bad.append(f"holes.csv {r['no']}: wrong size or way for screw {b.i}")
            deep = float(r['depth'])
            if h['kind'] != 'thread' and abs(deep - (h['z'] - h['a'])) > 0.12 or h['kind'] == 'thread' and (float(r['thread_mm']) < min(h['z'], h['tip']) - h['a'] - 0.3 or deep > h['z'] - h['a'] + 0.12):  # fmt: skip
                bad.append(f"holes.csv {r['no']}: wrong depth for screw {b.i}")
    if sum(r['kind'] != 'bore' for r in R) != n:
        bad.append(f"holes.csv: {sum(r['kind'] != 'bore' for r in R)} holes for screws, the cell needs {n}")
    for p in t.made:  # bores that are cut into a part, by the middle and the size
        lo = lows.setdefault(p.name, p.edge()[0])
        turned = [types.SimpleNamespace(ring=True, round=True, axis=q.axis, a=q.a, r=q.inner, lo=q.lo, hi=q.hi) for q in p.plus if q.round and q.inner]  # fmt: skip
        for c in p.lone + turned:  # a turned part is drawn as a ring
            if not c.round or c.axis is None:
                continue
            o = [k for k in range(3) if k != c.axis]
            G = [
                r
                for r in got[p.name, 'bore', '']
                if r['way'].endswith('xyz'[c.axis])
                and all(near(float(r['xyz'[k]]), c.a[k] - lo[k], 0.09) for k in o)
                and near(float(r['dia']), 2 * c.r, 0.12)
            ]
            g = np.linspace(0, 2 * math.pi, 24, endpoint=False) + 0.1
            P = np.concatenate([np.column_stack([np.full(24, z) if k == c.axis else c.a[k] + (c.r + 0.09) * (np.cos(g) if k == o[0] else np.sin(g)) for k in range(3)]) for z in np.linspace(max(c.lo[c.axis], p.lo[c.axis]) + 0.05, min(c.hi[c.axis], p.hi[c.axis]) - 0.05, 9)])  # fmt: skip
            if not G and not hasattr(c, 'ring') and p.metal(P).mean() > 0.1:
                bad.append(f'holes.csv: no bore Ø{2 * c.r:g} in {p.name}')
            for q in t.items:  # what sits in it decides whether it needs a fit
                if q.make == 'buy' and 'bearing' in q.material and q.plus[0].round and q.plus[0].axis == c.axis and all(near(q.plus[0].a[k], c.a[k]) for k in o) and -0.06 < c.r - q.plus[0].r <= 0.06 and min(q.hi[c.axis], c.hi[c.axis]) - max(q.lo[c.axis], c.lo[c.axis]) > 1:  # fmt: skip
                    ends = lambda r: sorted(float(r['xyz'[c.axis]]) + u * float(r['depth']) for u in (0, 1 if r['way'][0] == '+' else -1))  # fmt: skip
                    a, b = q.lo[c.axis] - lo[c.axis], q.hi[c.axis] - lo[c.axis]
                    here = [r for r in G if min(ends(r)[1], b) - max(ends(r)[0], a) > 1]  # one line can hold two seats
                    if G and not any(r['fit'] for r in here):
                        bad.append(f'holes.csv: the seat of {q.name} in {p.name} has no fit')
    return bad


def wall(p):
    """Thickness of most of the walls of a sheet: how far the metal goes on in the shortest direction, from many points inside. And is it one flat sheet?"""
    if not hasattr(p, 'wall'):
        rolled = [q.r - q.inner for q in p.plus if q.round and q.inner and q.len > 3 * (q.r - q.inner)]
        lo, hi = p.edge()
        if rolled:
            p.wall = min(rolled), False
        elif min(hi - lo) < 0.7:
            p.wall = float(min(hi - lo)), True
        else:
            g, P, W = np.random.default_rng(3), [], []
            while sum(map(len, P)) < 400:
                for q in p.plus:
                    Q = g.uniform(q.lo, q.hi, (4000, 3))
                    Q = Q[p.metal(Q)]
                    P.append(Q[:100])
                    W += [len(Q) * float(np.prod(q.hi - q.lo)) / max(len(P[-1]), 1)] * len(P[-1])
            P, W = np.concatenate(P), np.array(W)
            best = np.full(len(P), 1e9)
            for k in range(3):
                far = np.zeros(len(P))
                for w in (-1, 1):
                    on = np.arange(len(P))
                    for n in range(1, 320):  # 16 mm in steps of 0.05
                        Q = P[on]
                        Q[:, k] += w * 0.05 * n
                        on = on[p.metal(Q)]
                        far[on] += 0.05
                best = np.minimum(best, far)
            by = np.argsort(best)  # the thickness that half of the metal does not reach
            half = np.searchsorted(np.cumsum(W[by]), W.sum() / 2)
            t = float(best[by][half]) + 0.05  # half a step is missing at each end
            p.wall = t, min(hi - lo) < t + 0.15
    return p.wall


def openings(p, t):
    """mm3 that were cut out of the walls and have to be bought with them. The hollow between the walls is thicker than they are and does not count."""
    out = sum(math.pi * q.inner**2 * q.len for q in p.plus if q.round and q.len < q.inner)
    g = np.random.default_rng(5)
    for c in p.minus:
        lo, hi = np.maximum(c.lo, p.lo), np.minimum(c.hi, p.hi)
        if (hi - lo).min() <= 0:
            continue
        P = g.uniform(lo, hi, (6000, 3))
        P = P[c.within(P) & p.metal(P, minus=[q for q in p.minus if q is not c])]
        if len(P) > 5 and np.ptp(P, axis=0).min() < 1.3 * t + 0.2:
            out += len(P) / 6000 * float(np.prod(hi - lo))
    return out


SHOP = C.defaultdict(dict)
for _r in table(H / 'inputs/cell_makers.csv'):
    SHOP[_r['machine']][_r['key']] = float(_r['value'])


def seat(t, p):
    """Bought bearing of a fast spindle, hybrid or of a class such as P5, that has metal of this part all round, inside or at one end.
    Only steel is ground. Soft metal would load the wheel, it is turned in one clamping."""
    if not re.match('C45|S275', p.material):
        return ''
    for b in t.items:
        if b.make != 'buy' or not re.match(r'bearing \d+ (hybrid|P\d)', b.material):
            continue
        q = next(q for q in b.plus if q.round)
        u = np.cross(q.v, [0.6, 0.48, 0.64])
        u /= np.linalg.norm(u)
        v, g = np.cross(q.v, u), np.linspace(0, 2 * math.pi, 24, endpoint=False)
        ring = lambda r, along: q.a + along * q.v + r * (np.outer(np.cos(g), u) + np.outer(np.sin(g), v))
        r = [q.inner + s * (q.r - q.inner) for s in (0.1, 0.9)]
        for P in (ring(q.r + 0.15, q.len / 2), ring(q.inner - 0.15, q.len / 2), *(ring(x, z) for x in r for z in (-0.2, q.len + 0.2))):  # fmt: skip
            if p.metal(P).mean() > 0.6:
                return b.name
    return ''


def maker(t, p, r, a, flat, page):
    """Is the first maker on the line one who can do it?"""
    first, bad = r['first_line'], []
    fits_ = lambda size, k: all(x <= y for x, y in zip(sorted(size), sorted(SHOP[k].values())))
    if r['form'] == 'filament':
        small = fits_(p.edge()[1] - p.edge()[0], 'printer of the workshop')
        if small != ('printer of the workshop' in first and 'larger' not in first):
            bad.append('the printer of the workshop is ' + ('large enough' if small else 'too small'))
    s = SHOP['bench lathe of the workshop']
    if ('lathe' in first or 'turning' in first) and not p.note.startswith(
        'hardened bar'
    ):  # that one is ground and never turned
        d = a[0] if r['form'] == 'round' else max(a)
        on = seat(t, p)
        big = d > s['over_bed'] or r['form'] == 'round' and a[1] > s['between'] and d > s['bore']
        if big == first.startswith('bench lathe'):  # the other maker is called larger than the bench lathe
            bad.append('it is too large for the bench lathe' if big else 'the bench lathe can turn it')
        if bool(on) != ('grinding' in first):
            bad.append(
                f'{on} needs a ground seat'
                if on
                else 'no bearing of a fast spindle sits on it, nothing has to be ground'
            )
        if on and page and not re.search(r'Ground outside.*(bore|outside|face)', page.said):
            bad.append('its drawing does not say what is ground')
        if on and not re.search(r'round bar Ø[\d.]+ x [\d.]+', r['cut']):
            bad.append('the list does not say what the dealer delivers')
    if r['form'] == 'sheet' and not r['first_line'].startswith('timber'):
        folds = re.search(r'folds? of ([\d, ]+)', r['cut'])
        if not flat and not folds and 'bent round' not in r['cut']:
            bad.append('it is folded, and the list names no fold')
        if folds and 'bent round' not in r['cut']:
            s, f = SHOP['hand folder of the workshop'], next(v for k, v in SHOP['yield strength'].items() if r['material'].startswith(k))  # fmt: skip
            long_ = max(float(v) for v in folds[1].replace(' ', '').split(',') if v)
            much = long_ > s['wide'] or a[0] ** 2 * long_ * f > s['sheet'] ** 2 * s['wide'] * s['steel']
            if much == ('hand folder' in first) or much != ('sheet metal shop' in first):
                bad.append(f'a fold of {long_:g} mm in {a[0]:g} mm is ' + ('too much' if much else 'a job') + ' for the hand folder')  # fmt: skip
    return bad


def cuts(t, F, S):
    bad = []
    R = F['cut_list.csv']
    seen = C.Counter()
    for r in R:
        names = r['parts'].split(' + ')
        seen.update(names)
        P = [t.by.get(n) for n in names]
        say = lambda x: bad.append(f"cut_list.csv {r['no']} {names[0]}: {x}")
        n = int(t.order[names[0]]['pieces']) if t.order and None not in P else len(P)
        if None in P or n != int(r['pieces']):
            say('wrong parts or pieces')
            continue
        p = P[0]
        if not any(s.number == int(r['page']) and p in s.group for s in S):
            say('wrong page')
        if not r['material'].startswith(p.material):
            say(f"material {r['material']}")
        p.kept = p.kept or p.volume()
        kg = p.kept * weight(p.material) * 1e-6
        done, buy = float(r['finished_kg']), float(r['buy_kg'])
        # the shapes know no holes for screws: in a sleeve they are half of it
        lost = sum(math.pi / 4 * float(h['dia']) ** 2 * float(h['depth']) for h in F['holes.csv'] if h['part'] == p.name and h['kind'] != 'bore') * weight(p.material) * 1e-6  # fmt: skip
        if done > kg * 1.04 + 0.001 or done < min(kg * 0.6, (kg - lost) * 0.95):
            say(f'finished mass {done}, the shapes give {kg:.3g} kg')
        if buy < done * n * 0.999:
            say(f'{buy} kg to buy is less than the finished parts')
        a = [float(r[k]) for k in ('thickness_or_diameter_mm', 'width_mm', 'length_mm') if r[k]]
        L = sorted(p.edge()[1] - p.edge()[0])
        if r['form'] in ('plate', 'flat') and any(x < y - 0.12 for x, y in zip(sorted(a), L)):
            say(f'blank {a} is smaller than the part {np.round(L, 2)}')
        if r['form'] == 'round' and (
            len(a) != 2 or a[1] < L[2] - 0.12 and a[1] < L[0] or a[0] < sorted(L)[1] - 0.12 and a[0] < L[2] - 0.12
        ):
            say(f'bar {a} is smaller than the part {np.round(L, 2)}')
        flat = True
        if r['form'] == 'sheet':
            thick, flat = wall(p)
            if a[0] > thick + 0.2 or a[0] < thick - 0.07:
                say(f'sheet of {a[0]:g} mm, its walls are {thick:.2f}')
            if flat and any(x < y - 0.12 for x, y in zip(sorted(a), L)):
                say(f'sheet {a} is smaller than the part')
            rho = weight(p.material) * 1e-6
            most = 1.03 * math.prod(a) * rho if flat else 1.6 * (done + openings(p, thick) * rho)
            if buy > most * n and buy > 0.02:  # a few grams of strip are not worth a second piece
                say(f'{buy} kg to buy for {done * n:.4g} kg of parts, {most * n:.4g} would do')
            page = next((s for s in S if s.number == int(r['page'])), None)
            if page and f'sheet {a[0]:g} mm' not in page.said:
                say(f'its drawing does not say that the sheet has {a[0]:g} mm')
            if page and not flat and not re.search(r'Cut from sheet of .*(fold|bent round)', page.said):
                say('its drawing does not name the folds')
        for x in maker(t, p, r, a, flat, next((s for s in S if s.number == int(r['page'])), None)):
            say(x)
        # the lathe cell grinds the screws of our own linear units weeks before the line stands. No other cell or machine is there yet
        ground = t.name == 'Linear' and p.note.startswith('hardened bar') and r['first_line'].startswith('lathe cell')
        if not r['first_line'] or re.search(r'cell|H-|N\d\d', r['first_line']) and not ground:
            say('the first line cannot make its own parts')
        if not r['later_lines']:
            say('nobody makes it later')
        if (
            any(re.search('weld(?!ed nut)', h['how']) for h in t.held if p.name in (h['part'], h['by']))
            and 'weld' not in r['first_line']
        ):
            say('it is welded, and the list does not say so')
    return bad + [f'cut_list.csv: {p.name} is on {seen[p.name]} lines' for p in t.made if seen[p.name] != 1]


# ---------------------------------------------------------------- the order


def thin(a, b, r, n=6, step=0.9):
    """Points of a thin round bar between two places."""
    v = b - a
    L = np.linalg.norm(v)
    v = v / L
    e = np.cross(v, [1.0, 0, 0] if abs(v[0]) < 0.9 else [0, 1.0, 0])
    e /= np.linalg.norm(e)
    f = np.cross(v, e)
    line = a + np.outer(np.linspace(0, L, max(2, int(L / step) + 1)), v)
    return np.concatenate(
        [line] + [line + r * (math.cos(g) * e + math.sin(g) * f) for g in np.arange(n) * 2 * math.pi / n]
    )


def on_bench(t):
    """Is the whole cell put together beside the line? And all rules for its order."""
    R = [r for r in table(H / 'inputs/cell_order.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
    return any(r['rule'] == 'bench' for r in R), R


class World:
    """Tries the key on a screw while certain parts are there."""

    def __init__(s, t):
        s.t, s.memo, s.roads, s.dots = t, {}, {}, {}
        s.lo, s.hi = np.array([p.lo for p in t.items]), np.array([p.hi for p in t.items])
        s.walls = np.array(t.walls) if t.walls and not on_bench(t)[0] else np.zeros((0, 6))

    def hit(s, P):
        a, b = P.min(0), P.max(0)
        close = np.nonzero(((s.lo < b) & (s.hi > a)).all(1))[0]
        out = {s.t.items[i].name for i in close if s.t.items[i].metal(P, 0.05).any()}
        for w in s.walls[((s.walls[:, :3] < b) & (s.walls[:, 3:] > a)).all(1)]:
            if ((P > w[:3] + 0.05) & (P < w[3:] - 0.05)).all(1).any():
                out.add('the line')
        return out

    def tries(s, b):
        """For each way to hold the key: the parts it would meet."""
        if b.i in s.memo:
            return s.memo[b.i]
        flats, long, short = HEX[b.m]
        r = flats / math.sqrt(3) + 0.1
        up = -b.way
        seat = b.at + b.way * b.sink
        e = np.roll(up, 1)
        f = np.cross(up, e)
        out = {}
        for name, stem, arm in (('long arm in the screw', long, short), ('short arm in the screw', short, long)):
            top = seat + up * (b.m / 2 + stem)
            foot = seat + up * min(b.sink + 0.05, b.m / 2 + stem - 1)
            line = s.hit(thin(foot, top, r))
            arms = [
                s.hit(thin(top, top + arm * (math.cos(g) * e + math.sin(g) * f), r))
                for g in np.radians(np.arange(0, 360, 15))
            ]
            out[name] = [line | set().union(*(arms[(i + n) % 24] for n in range(5))) for i in range(24)]
        top = seat + up * (b.m / 2 + 100)
        foot = seat + up * min(b.sink + 0.05, b.m / 2 + 99)
        out['straight driver'] = [s.hit(np.concatenate([thin(foot, top, r), thin(top, top + up * 100, 14, 12)]))]
        s.memo[b.i] = out
        return out


SIDES = {
    'the right': (0, 1),
    'the left': (0, -1),
    'the back': (1, 1),
    'the front': (1, -1),
    'above': (2, 1),
    'below': (2, -1),
}


def dots(p):
    """Points in the metal of a part: a grid in each block, rings at the skin and at the bore of each round."""
    out, rivet = [], p.material.startswith('blind rivet')
    for q in p.plus:
        if rivet and 2 < q.r < 3:  # its closed end, there is none while it goes in
            continue
        if q.round:
            e = np.cross(q.v, [1.0, 0, 0] if abs(q.v[0]) < 0.9 else [0, 1.0, 0])
            e /= np.linalg.norm(e)
            f, g = np.cross(q.v, e), np.arange(18) * math.pi / 9
            ring = np.cos(g)[:, None] * e + np.sin(g)[:, None] * f
            way = np.linspace(0.25, q.len - 0.25, 5) if q.len > 0.6 else [q.len / 2]
            out += [q.a + q.v * w + ring * k for w in way for k in {q.r - 0.25, (q.r + q.inner) / 2, q.inner + 0.25}]
        else:
            g = [
                np.linspace(a + 0.25, b - 0.25, int(np.clip((b - a) / 5, 2, 12))) if b - a > 0.6 else [(a + b) / 2]
                for a, b in zip(q.lo, q.hi)
            ]
            out.append(np.array(np.meshgrid(*g, indexing='ij')).reshape(3, -1).T)
    P = np.concatenate(out)
    return P[p.metal(P, 0.1)]


def road(world, names, there, side):
    """Parts that are met when a group comes straight in from one side, tried by its own geometry in steps of 0.7 mm."""
    key = frozenset(names), frozenset(there), side
    if key not in world.roads:
        k, w = SIDES[side]
        t, hit = world.t, set()
        for n in names:
            p = t.by[n]
            if n not in world.dots:
                world.dots[n] = dots(p)
            P = world.dots[n]
            if not len(P):
                continue
            a, b = P.min(0), P.max(0)
            o = [i for i in range(3) if i != k]
            for m in there:
                q = t.by.get(m)
                if q is None or m in hit or (q.lo[o] > b[o]).any() or (q.hi[o] < a[o]).any():
                    continue
                Q = P[((P[:, o] > q.lo[o]) & (P[:, o] < q.hi[o])).all(1)]
                if not len(Q):
                    continue
                # only the part of the road on which the two can meet. It ends where the group is out by its own length
                far = p.hi[k] - p.lo[k] + 2
                near = (
                    sorted(((q.lo[k] - Q[:, k].max()) * w, (q.hi[k] - Q[:, k].min()) * w))
                    if w > 0
                    else sorted(((Q[:, k].min() - q.hi[k]), (Q[:, k].max() - q.lo[k])))
                )
                for go in np.arange(max(0.5, near[0]), min(far, near[1]) + 0.1, 0.7):
                    M = Q.copy()
                    M[:, k] += w * go
                    if q.metal(M, 0.15).any():
                        hit.add(m)
                        break
        world.roads[key] = hit
    return world.roads[key]


def sequence(t, F, S, world):
    bad = []
    R = F['sequence.csv']
    team = {}  # part: the set it is already joined to
    cell = {'the line'}
    page = {q.name: s.number for s in S for q in s.group if q}
    screws, ties = C.Counter(), C.Counter()
    blocked = {
        int(n)
        for r in F['open_points.csv']
        if r['kind'] == 'no key reaches'
        for n in re.findall(r'row (\d+) of screws', r['place'])
    }
    shut = {r['parts'] for r in F['open_points.csv'] if r['kind'] == 'no straight way in'}
    there = {}  # part: the step after which it stands in the cell
    rules = [r for r in on_bench(t)[1] if r['rule'] not in ('bench', 'bends')]
    soft = {r['part'] for r in on_bench(t)[1] if r['rule'] == 'bends'}  # these go round corners
    for x in soft:
        if x not in t.by or not re.match(r'belt |hose', t.by[x].material):
            bad.append(f'inputs/cell_order.csv: {x} is neither a belt nor a hose, so it does not bend')
    tied, met = {}, {}  # part: the step that first joins it to something. Two parts of a rule: the step that joins them
    for n, r in enumerate(R, 1):
        say = lambda x: bad.append(f"sequence.csv step {r['step']} {r['part']}: {x}")
        if int(r['step']) != n:
            say('steps are not numbered through')
        names = [r['part']] + (r['with_parts'].split(' + ') if r['with_parts'] else [])
        if any(x not in t.by for x in names):
            say('unknown part')
            continue
        p = t.by[r['part']]
        if r['item'] != (p.material if p.make == 'buy' else f'drawings.pdf, page {page.get(p.name)}'):
            say(f"item {r['item']}")
        group = team.get(p.name)
        if group is None:
            if len(names) > 1:
                say('a group that was never put together')
            group = {p.name}
            team[p.name] = group
        elif group & cell:
            say('comes a second time')
        elif set(names) != group:
            say('the group is not what was put together before')
        on = r['fastened_to'].split(' + ') if r['fastened_to'] else []
        if not on and r['do'] not in ('lay down', 'set in the mould'):
            say('is fastened to nothing')
        for x in on:
            if x not in t.by:
                other = cell
            else:
                other = team.get(x)
            if other is None:
                say(f'needs {x}, which comes later')
                continue
            if other is not group:
                other |= group
                for y in group:
                    team[y] = other
                group = other
        if 'the line' in group:
            there.update((x, n) for x in group if x not in there)
        tied.update((x, n) for x in group if len(group) > 1 and x not in tied)
        for q in rules:
            k = q['part'], q['other']
            if k not in met and k[0] in group and k[1] in group:
                met[k] = n
        if (r['where'] == 'cell') != ('the line' in group):
            say(f"is at the {r['where']}, but it is not")
        if r['comes_from']:
            hit = p.name not in soft and road(world, names, group - set(names), r['comes_from'])
            if hit:
                say(f"cannot come from {r['comes_from']}, {' and '.join(sorted(hit)[:4])} in the way")
        elif r['do'] not in ('lay down', 'set in the mould', 'pour') and r['part'] not in shut:
            say('no way in is named, and open_points.csv does not say so')
        rows = [int(x) for x in r['screw_rows'].split()]
        screws.update(rows)
        nm, tools, free, text = set(), set(), 0, C.Counter()
        for i in rows:
            if t.bolt.get(i) not in t.bolts:
                say(f'no screw {i}')
                continue
            b = t.bolt[i]
            text[b.text] += 1
            if any(x not in group for x in b.names):
                say(f'screw {i} needs {[x for x in b.names if x not in group]}, which comes later')
            if not {*b.names, *b.grips} & set(names):
                say(f'screw {i} has nothing to do with it')
            q = t.by[b.names[-1]].material
            own = t.by[b.names[-1]].make != 'buy'
            hard = own and re.match(r'S\d|C\d', q) or not own and re.match(r'rail|block|S\d|C\d', q)
            nm.add(f"{b.nm or NM['steel' if hard else 'alu'][b.m]:g}")
            tools.add(f'hex key {HEX[b.m][0]:g}')
            way = {k for k, L in world.tries(b).items() if any(not (x & group) for x in L)}
            free += i not in blocked
            if i not in blocked and not way:
                say(f'no key reaches screw {i}, and the list says one does')
            if i in blocked and way:
                say(f'the key reaches screw {i}, and the list says none does')
            if i not in blocked and not way & set(r['key_way'].split(', ')):
                say(f"screw {i} is reached by {' or '.join(way)} and not by {r['key_way']}")
        said = C.Counter()
        for m in re.findall(r'(\d+) x (M\d+x[\d.]+)', r['screws']):  # one size may stand there twice, with two torques
            said[m[1]] += int(m[0])
        if text != said:
            say(f"screws {r['screws']}, the rows give {dict(text)}")
        if set(r['torque_Nm'].split(' / ')) - {''} != nm:
            say(f"torque {r['torque_Nm']}, it should be {sorted(nm)}")
        if set(r['tool'].split(', ')) - {''} != tools:
            say(f"tool {r['tool']}")
        if rows and r['key_reaches'] != (
            'yes' if free == len(rows) else 'no' if not free else f'{free} of {len(rows)}'
        ):
            say(f"key_reaches {r['key_reaches']}, {free} of {len(rows)} are free")
        for x in filter(None, r['held_by'].split('; ')):
            hits = [q for q in t.held if f"{q['by']}: {q['how']}" == x and (q['part'] in names or q['by'] in names)]
            ties.update((q['part'], q['by'], q['how']) for q in hits)
    for r in rules:
        k = r['part'], r['other']
        a, b = there.get(k[0], 0), there.get(k[1], 9**9)
        late = (
            a < b or a == b and tied[k[1]] >= met[k]
        )  # both in one group from the bench: the other one was on it first
        if late if r['rule'] == 'after' else a != b:
            bad.append(f"sequence.csv: {r['part']} does not come {r['rule']} {r['other']}: {r['why']}")
    for p in t.items:
        if p.name not in team:
            bad.append(f'sequence.csv: {p.name} is never mounted')
        elif 'the line' not in team[p.name]:
            bad.append(f'sequence.csv: {p.name} never gets into the cell')
    bad += castings(t, R)
    bad += [f'sequence.csv: screw {b.i} is put in {screws[b.i]} times' for b in t.bolts if screws[b.i] != 1]
    bad += [
        f"sequence.csv: nobody holds {r['part']} on {r['by']}" for r in t.held if not ties[r['part'], r['by'], r['how']]
    ]
    return bad


def castings(t, R):
    """Inserts lie in the mould before it is poured. A tube is filled on the bench, after its seams: their heat burns the resin."""
    J = [(r['part'], r['by'], 'cast' if re.match(r'cast in\b', r['how']) else 'weld') for r in t.held if re.match(r'cast in\b', r['how']) or re.search('weld(?!ed nut)', r['how'])]  # fmt: skip
    if not any(k == 'cast' for *_, k in J):
        return []
    bad, met, team, does = [], {}, {}, {}
    for n, r in enumerate(R):
        g = {r['part'], *r['with_parts'].split(' + ')} - {''}
        for x in [*g, *r['fastened_to'].split(' + ')]:
            g |= team.get(x, set())
        team.update(dict.fromkeys(g, g))
        does.setdefault(r['part'], r)
        for q in J:
            if q[0] in g and q[1] in g:
                met.setdefault(q, (n, r))
    for q in [q for q in J if q[2] == 'cast' and q in met]:
        a, b, _ = q
        n, r = met[q]
        if t.by[b].make == 'cast':
            if does[a]['do'] != 'set in the mould' or r['part'] != b or r['do'] != 'pour':
                bad.append(f'sequence.csv: {a} has to lie in the mould before {b} is poured')
            continue
        if r['do'] != 'pour in' or r['where'] != 'bench':
            bad.append(f'sequence.csv: {a} is not poured into {b} on the bench')
        if r['fastened_to'] != b:
            bad.append(f"sequence.csv: {a} is poured into {r['fastened_to']}, not into {b}")
        bad += [
            f'sequence.csv: {x} is welded to {y} after {a} was poured in'
            for x, y, k in met
            if k == 'weld' and b in (x, y) and met[x, y, k][0] > n
        ]
    return bad


# ---------------------------------------------------------------- the sizes to measure, the open points, the text


def inspection(t, F, S):
    bad = []
    R = F['inspection.csv']
    by = {s.number: s for s in S}
    has = C.defaultdict(list)
    for r in R:
        m = re.match(r'drawings.pdf, page (\d+)(?:, line (\d+))?$', r['sheet'])
        say = lambda x: bad.append(f"inspection.csv {r['no']} {r['part']}: {x}")
        if m:
            s = by.get(int(m[1]))
            if not s or r['part'].split(' + ')[0] not in [q.name for q in s.group]:
                say('wrong page')
                continue
            if m[2]:
                has[int(m[1]), int(m[2])].append(r)
        elif r['sheet'] != 'after assembly':
            say(f"sheet {r['sheet']}")
        if not r['tool'] or not r['if_wrong'] or not float(r['lower_mm']) <= float(r['upper_mm']):
            say('no tool, no advice or limits the wrong way round')
        for x in re.split(r' \+ ', r['part']):
            if x not in t.by:
                say(f'unknown part {x}')
    for s in S:
        for x in s.rows + s.other:
            m = re.search(rf'Ø({NUM}) ([HNGh][67]) ', x['what'])
            if not m:
                continue
            r = has.get((s.number, x['n']))
            if not r:
                bad.append(f"inspection.csv: nobody measures line {x['n']} of page {s.number}, {x['what']}")
                continue
            up, low = iso(float(m[1]), m[2])
            if not any(
                near(float(q['size']), float(m[1]), 0.011)
                and near(1000 * float(q['upper_mm']), up, 0.51)
                and near(1000 * float(q['lower_mm']), low, 0.51)
                for q in r
            ):
                bad.append(f"inspection.csv {r[0]['no']}: wrong size or limits for {x['what']}")
            if any(int(q['pieces']) != len(s.group) for q in r):
                bad.append(f"inspection.csv {r[0]['no']}: wrong number of pieces")
    for b in {
        n: b for b in t.bolts for n in b.names if t.by[n].material.startswith('rail')
    }.values():  # each rail on a made part
        rail = next((n for n in b.names if t.by[n].material.startswith('rail')), None)
        if (
            rail
            and any(t.by[n].make != 'buy' for n in b.names)
            and not any(re.search(rf'under ([^:]*, )?{rail},', r['what']) for r in R)
        ):
            bad.append(f'inspection.csv: nobody measures the face under {rail}')
    return bad


PEOPLE = 'buyer', 'assembler', 'machinist', 'electrician', 'laser safety officer', 'inspector for pressure vessels', 'engineer for structures', 'safety person for grinding machines'  # fmt: skip


def gates(t, F):
    """Each point that is not settled names what waits for it, who settles it, and what is done if the answer is bad."""
    bad, used = [], set()
    L = [r for r in table(H / 'inputs/cell_gates.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
    tasks = {r['task'] for r in table(H / 'FirstLine/Plan/before.csv')}
    for r in F['open_points.csv']:
        if r['weight'] not in ('1', '2'):
            continue
        say = lambda x: bad.append(f"open_points.csv {r['no']} {r['parts'][:60]}: {x}")
        m = re.fullmatch(r'(order|make|mount|task) (.+?)(?: and \d+ more)?(?:, step (\d+))?', r['gate'])
        if not m or not r['fallback'] or r['person'] not in PEOPLE:
            say('no gate: nothing waits for it, or nobody settles it, or no way out is named')
            continue
        row = next((n for n, q in enumerate(L) if fnmatch.fnmatchcase(r['kind'], q['kind']) and fnmatch.fnmatchcase(r['parts'], q['parts'])), None)  # fmt: skip
        used.add(row)
        if row is None or (L[row]['person'], L[row]['fallback']) != (r['person'], r['fallback']) or L[row]['gate'] not in (f'{m[1]} *', f'{m[1]} {m[2]}'):  # fmt: skip
            say('its gate is not the one of inputs/cell_gates.csv')
        what, name, step = m.groups()
        if what == 'task':
            if name not in tasks:
                say(f'the plan has no task {name}')
        elif name not in t.by:
            say(f'its gate names {name}, which is no part of this cell')
        elif (t.by[name].make == 'buy') != (what == 'order') and what != 'mount':
            say(f"{name} is {'bought' if what == 'make' else 'made here'}, so its gate is not to {what} it")
        elif what == 'mount':
            at = next(
                (q['step'] for q in F['sequence.csv'] if name in (q['part'], *q['with_parts'].split(' + '))), None
            )
            if at != step:
                say(f'{name} comes in step {at}, not {step}')
    bad += [f"inputs/cell_gates.csv: no open point of {t.name} is meant by {q['kind']}, {q['parts']}" for n, q in enumerate(L) if n not in used and q['cell'] == t.name]  # fmt: skip
    return bad


def points(t, F):
    bad = []
    R = F['open_points.csv']
    asks = [r for r in table(H / 'inputs/cell_questions.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
    for q in asks:
        L = [r for r in R if r['kind'] == f"question for a {q['kind']}" and r['parts'] == q['parts'] and bare(q['question'])[:-1] in bare(r['what']) + '?']  # fmt: skip
        if not any(r['weight'] == '2' and bare(q['whom']) in bare(r['proposal']) and bare(q['until']) in bare(r['proposal']) for r in L):  # fmt: skip
            bad.append(f"open_points.csv: the question about {q['parts']} is missing, or whom to ask")
    n = sum(r['kind'].startswith('question for a') for r in R)
    if n != len(asks):
        bad.append(f'open_points.csv: {n} questions, the table has {len(asks)}')
    bad += gates(t, F)
    L = [(r, set(r['parts'].split(' + '))) for r in R]
    listed = lambda kinds, names: any(re.search(kinds, r['kind']) and set(names) <= q for r, q in L)
    for r, q in L:
        if not r['proposal'] or r['weight'] not in ('1', '2', '3'):
            bad.append(f"open_points.csv {r['no']}: no proposal or weight")
        bad += [
            f"open_points.csv {r['no']}: unknown part {x}"
            for x in q
            if x not in t.by and not re.match(r'\d+ more$|shelf|floor|shelves', x)
        ]
    for b in t.bolts:
        last = t.by[b.names[-1]]
        seat = b.span.get(last.name)
        if not seat:
            if not listed('beside its part|hole lost', [last.name]):
                bad.append(f'open_points.csv: screw {b.i} never meets {last.name}')
            continue
        bite = min(seat[0][1], b.sink + b.long) - seat[0][0]
        need = (0.95 if last.make == 'buy' else 1.0 if re.match(r'[SC]f?\d', last.material) else 1.35) * b.m
        if bite < need - 0.1 and not listed('thread too short', b.names):
            bad.append(f'open_points.csv: screw {b.i} has only {bite:.1f} mm of thread')
        if b.sink + b.long > seat[0][1] + 0.6 and not listed('screw too long', b.names):
            bad.append(f'open_points.csv: screw {b.i} sticks out')
    for p in t.items:  # holes of rails
        f = next((f for f in t.facts if p.make == 'buy' and p.material.startswith(f['item']) and f['head_mm']), None)
        if not f:
            continue
        k = int(np.argmax(p.hi - p.lo))
        X = sorted(b.at[k] for b in t.bolts if p.name in b.names)
        w = float(f['pitch'])
        if X and max(abs((x - X[0] + w / 2) % w - w / 2) for x in X) > 0.35 and not listed('rail holes', [p.name]):
            bad.append(f'open_points.csv: the screws of {p.name} do not fit its holes')
    for h in t.held:  # a clamp has to give way somewhere round what it holds
        if not re.search(r'clamped( round| on the shafts?| in its bore)?$', h['how']):
            continue
        for p, q in ((t.by.get(h['part']), t.by.get(h['by'])), (t.by.get(h['by']), t.by.get(h['part']))):
            if p is None or q is None or p.make == 'buy':
                continue
            for c in p.minus:
                if c.axis is None:
                    continue
                k, r = c.axis, c.r
                turn = np.linspace(0, 2 * math.pi, 180, endpoint=False)
                zs = np.arange(max(c.lo[k], p.lo[k]) + 0.7, min(c.hi[k], p.hi[k]), 1.3)
                P = np.empty((len(zs), len(turn), 3))
                i, j = [v for v in range(3) if v != k]
                shut = np.zeros(2, bool)
                for n, (who, far) in enumerate(((p, r + 0.25), (q, r - 0.8))):
                    P[..., i], P[..., j], P[..., k] = (
                        c.a[i] + far * np.cos(turn),
                        c.a[j] + far * np.sin(turn),
                        zs[:, None],
                    )
                    on = who.metal(P.reshape(-1, 3)).reshape(P.shape[:2]).all(1)
                    shut[n] = len(zs) > 0 and (on.all() if n == 0 else on.any())
                if shut.all() and not listed('clamp without a slit', [p.name, q.name]):
                    bad.append(f'open_points.csv: {p.name} cannot clamp {q.name}, its bore is a closed ring')
    tied = {'the line'}
    more = [(r['part'], r['by'] if r['by'] in t.by else 'the line') for r in t.held] + [
        (a, b.names[0]) for b in t.bolts for a in b.names[1:]
    ]
    while True:
        new = {x for q in more for x in q if (q[0] in tied) != (q[1] in tied)} - tied
        if not new:
            break
        tied |= new
    bad += [
        f'open_points.csv: nothing holds {p.name}'
        for p in t.items
        if p.name not in tied and not listed('held by nothing', [p.name])
    ]
    return bad


NAMED = re.compile(
    r'\bM\d+|\b(screws?|rivets?|anchors?|straps?|brackets?|angles?|hinge|pins?|pinned|key|clips?|clipped|thread|band)\b'
)
BLIND = {2: 0.4, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25}  # pitch: the drill needs more depth than the thread
SHEAR = {'EN': 88 / 1.732, 'S2': 233 / 1.732, 'C4': 233 / 1.732}  # MPa in a seam, src/welds.py


def bare(x):
    return re.sub(r'\s+', '', x).lower()


def least_wall(o, a, k, at, box):
    """Metal of o behind the face at `at`, looked at from the side where a lies, over the whole box: least depth, points behind it, share of the box where the two lie on each other."""
    i, j = [v for v in range(3) if v != k]
    U, V = np.meshgrid(
        np.linspace(box[i][0] + 0.7, box[i][1] - 0.7, 23), np.linspace(box[j][0] + 0.7, box[j][1] - 0.7, 23)
    )
    P = np.zeros((U.size, 3))
    P[:, i], P[:, j] = U.ravel(), V.ravel()
    best = None
    for w in (1, -1):
        on = np.zeros(len(P), bool)
        for e in (0.35, 1.4):
            P[:, k] = at - w * e
            on |= a.metal(P)
        P[:, k] = at + w * 0.35
        on &= o.metal(P)
        if best is None or on.sum() > best[1].sum():
            best = w, on
    w, on = best
    Q = P[on]
    if not len(Q):
        return 0.0, Q, 0.0
    deep = np.full(len(Q), np.inf)
    for e in np.arange(0.35, max(o.hi - o.lo) + 1, 0.25):
        Q[:, k] = at + w * e
        out = ~o.metal(Q) & np.isinf(deep)
        deep[out] = e
        if not np.isinf(deep).any():
            break
    Q[:, k] = at + w * deep
    return float(deep.min()), np.concatenate([Q + np.eye(3)[k] * w * e for e in (0.4, 1.5, 3.0)]), float(on.mean())


NUT = {4: 6, 5: 7, 6: 9, 8: 11}  # hole for a rivet nut
INSERT = {3: (4.0, 5.7, 0.5), 4: (5.6, 8.1, 1.0), 5: (6.4, 9.5, 1.8)}  # hole, length, Nm of a brass insert in plastic
WASHER = {4: 9, 5: 10, 6: 12}  # ISO 7089


def panels():
    """The shelf panels of the line: from and to along x and y, upper side, middle of the ribs under the sheet."""
    ribs = {r['id']: int(re.search(r'(\d) ribs', r['now'])[1]) for r in table(H / 'Frame/light.csv') if 'ribs' in r['now']}  # fmt: skip
    out = {}
    for name, x, y, z, a, b, h, *_, i in json.loads((H / 'data/frame_source.json').read_text()):
        if name.startswith('Shelf panel'):
            n = ribs[str(i)] + 1
            out[f'shelf panel {i}'] = x, x + a, y, y + b, z + h, [x + a * k / n for k in range(1, n)]
    return out


def bored(p, d, k=None, along=False):
    """Places across the axis of every round hole of this width: (axis, two numbers). along: with the place on the axis as well."""
    return {(c.axis, *(round(float(v), 1) for i, v in enumerate((c.lo + c.hi) / 2) if along or i != c.axis)) for c in p.minus if c.round and c.axis is not None and near(2 * c.r, d) and k in (None, c.axis)}  # fmt: skip


def tubes():
    """The steel of the frame as it is built, by its number in the drawing of the frame: two corners and the thickness of its wall. A flat bar is a wall and nothing else."""
    now = {r['id']: r['now'] for r in table(H / 'Frame/light.csv')}
    out = {}
    for name, x, y, z, a, b, h, metal, *_, i in json.loads((H / 'data/frame_source.json').read_text()):
        if metal != 'steel':
            continue
        lo, size, wall = (x, y, z), (a, b, h), 0
        if str(i) in now:
            lo, size, wall = lightparts.outside(name, lo, size)
            if not (tube := re.match(r'[RS]HS (\d+)x(\d+)x(\d+)', now[str(i)])) or sorted(size)[:2] != sorted(map(float, tube.groups()[:2])) or wall != float(tube[3]):  # fmt: skip
                sys.exit(f'Frame/light.csv and the place of {name} {i} name two different tubes')
        lo = np.array(lo, float)
        out[f'{name.lower()} {i} of the frame'] = lo, lo + np.array(size, float), wall or min(size)
    return out


def on_the_frame(r, a, B, say, world, there):
    """Screws into threads through the wall of a bar of the frame: each in a hole of the part, in front of enough steel, off the corners of the tube, with a head that a key reaches."""
    m = int(r['screw'][1:])
    at = [np.array([float(v) for v in q]) for q in re.findall(rf'x ({NUM}) y ({NUM}) z ({NUM})', r['face'])]
    if len(at) != int(r['how_many']):
        say(f"{len(at)} places for {r['how_many']} holes")
    if r['holes_in'] not in B:
        return say(f"there is no {r['holes_in']}")
    lo, hi, wall = B[r['holes_in']]
    if r['hole'] != 'thread' or r['drill_mm'] != f'{CORE[m]:g}' or r['hole_deep_mm'] != 'through' or not r['behind']:
        say(
            f"a thread {r['screw']} right through the wall needs a drill of {CORE[m]:g} and a word on what is behind it"
        )
    if wall < m - 0.01:
        say(f"the wall of {wall:g} mm is too thin for {r['screw']}")
    for c in at:
        where = ' '.join(f'{k} {v:g}' for k, v in zip('xyz', c))
        mine = [q for q in a.minus if q.round and q.axis is not None and near(2 * q.r, FREE[m]) and all(abs((q.lo[i] + q.hi[i]) / 2 - c[i]) < 0.15 for i in range(3) if i != q.axis)]  # fmt: skip
        k = next((q.axis for q in mine if q.lo[q.axis] - 0.1 <= c[q.axis] <= q.hi[q.axis] + 0.1), None)
        if k is None:
            say(f'the part has no hole at {where}')
            continue
        if any(not lo[i] + 1.5 * m - 0.01 <= c[i] <= hi[i] - 1.5 * m + 0.01 for i in range(3) if i != k):
            say(f"the hole at {where} is beside the {r['holes_in']}")
        w = 1.0 if c[k] > (lo[k] + hi[k]) / 2 else -1.0  # from the bar to the part
        face = hi[k] if w > 0 else lo[k]
        turn = [(math.cos(g) * (FREE[m] / 2 + 0.4), math.sin(g) * (FREE[m] / 2 + 0.4)) for g in np.arange(8) * math.pi / 4]  # fmt: skip
        i, j = (v for v in range(3) if v != k)

        def metal(e):  # of the part round the hole, e in front of the bar
            P = np.zeros((8, 3))
            P[:, i], P[:, j], P[:, k] = c[i] + [u for u, _ in turn], c[j] + [v for _, v in turn], face + w * e
            return a.metal(P).any()

        foot = next((e for e in np.arange(0.05, 3.2, 0.1) if metal(e)), None)
        if foot is None:
            say(f"the part does not lie on the {r['holes_in']} at {where}")
            continue
        seat = next(e for e in np.arange(foot, 200, 0.1) if not metal(e))
        into = num_(r['long_mm']) - seat
        if into < min(wall, 1.5 * m) - 0.2:
            say(f"a screw of {r['long_mm']} mm goes {into:.1f} mm into a wall of {wall:g}")
        if (room := hi[k] - lo[k] - 2 * wall) > 0 and into > wall + room:
            say(f"a screw of {r['long_mm']} mm meets the far wall of the tube")
        spot = c.copy()
        spot[k] = face + w * seat
        q = types.SimpleNamespace(i=(a.name, *c), m=m, at=spot, way=np.eye(3)[k] * -w, sink=0.0)
        ways = [(h & there) - {a.name} for L in world.tries(q).values() for h in L]
        if all(ways):
            say(f"no key reaches the screw at {where}: {' and '.join(sorted(min(ways, key=len))[:3])} in the way")


def num_(v):
    return float(v) if re.fullmatch(NUM, v or '') else -1.0


def on_the_line(t, F, M, bad, world):
    """Holes into the shelf and the floor. Every place must lie on a hole of the part, over metal that takes the screw, clear of the ribs, and a key must reach it."""
    P, B = panels(), tubes()
    num = num_
    for n, r in enumerate(M, 1):
        if r['holes_in'] in t.by or r['marked_from'] not in t.by:
            continue
        say = lambda x: bad.append(f"marked.csv {r['no']} {r['marked_from']}: {x}")
        a, m = t.by[r['marked_from']], int(r['screw'][1:])
        at = [(float(x), k, float(v)) for x, k, v in re.findall(rf'x ({NUM}) ([yz]) ({NUM})', r['face'])]
        if len(at) != int(r['how_many']) and not r['holes_in'].endswith('of the frame'):
            say(f"{len(at)} places for {r['how_many']} holes")
        below = r['hole'] == 'clear'
        step = int(r['step'])
        there = {x for q in F['sequence.csv'] if int(q['step']) == step or int(q['step']) < step and q['where'] == 'cell' for x in [q['part'], *filter(None, q['with_parts'].split(' + '))]}  # fmt: skip
        if r['holes_in'].endswith('of the frame'):
            on_the_frame(r, a, B, say, world, there | {'the line'})
            continue
        for x, k, v in at:
            rear = k == 'z'  # from behind into the edge of the panel
            way, i = (1, 2) if rear else (2, 1)
            if not any(math.hypot(x - h[1], v - h[2]) < 0.15 for h in bored(a, CORE[m] if below else FREE[m], way)):
                say(f'the part has no hole at x {x:g} {k} {v:g}')
            if r['holes_in'] == 'floor slab':
                if r['hole'] != 'anchor' or not near(num(r['drill_mm']), m) or num(r['hole_deep_mm']) < 5 * m:
                    say(f"anchor {r['screw']} in a hole {r['drill_mm']} x {r['hole_deep_mm']}")
            elif r['holes_in'] not in P:
                say(f"there is no {r['holes_in']}")
                continue
            else:
                x0, x1, y0, y1, top, ribs = P[r['holes_in']]
                metal, bar = 40 if rear else 20, rear or v < y0 + 40 or v > y1 - 40
                if rear and not (x0 + 1.4 * m < x < x1 - 1.4 * m and top - 22 + 1.4 * m < v < top - 1.4 * m):
                    say(f"x {x:g} z {v:g} is not in the rear edge of {r['holes_in']}")
                if not rear and not (x0 < x < x1 and y0 < v < y1 and abs(a.lo[2] - top) < 4):
                    say(f"x {x:g} y {v:g} is not on {r['holes_in']}")
                want = {'clear': FREE[m], 'thread': CORE[m], 'rivet nut': NUT[m]}.get(r['hole'], -1)
                if not near(num(r['drill_mm']), want) or not below and (r['hole'] == 'thread') != bar:
                    say(f"{r['hole']} {r['screw']} drilled {r['drill_mm']} in the {'end bar' if bar else 'thin sheet'}")
                if r['hole'] == 'thread' and not m <= num(r['thread_mm']) <= num(r['hole_deep_mm']) - 2 * BLIND[m] <= metal - 2 * BLIND[m]:  # fmt: skip
                    say(f"hole {r['hole_deep_mm']} deep, thread {r['thread_mm']} in a bar of {metal} mm")
                wide = WASHER[m] / 2 if below else NUT[m] / 2 + 1
                if not bar and min(abs(x - u) - 2.5 for u in ribs) < wide:
                    say(f'a rib of the shelf is at x {x:g}')
                if not rear and min(abs(v - u) for u in (y0 + 40, y1 - 40)) < (CORE[m] / 2 + 1.9 if bar else wide):
                    say(f'the edge of the end bar is at y {v:g}')
            if below:
                into = num(r['long_mm']) - (22 if bar else 2) if r['holes_in'] in P else 99
                if into < 1.35 * m:
                    say(f"screw of {r['long_mm']} mm: {into:g} mm of thread")
                continue
            up = [float(c.hi[2]) for c in a.plus if c.lo[0] <= x <= c.hi[0] and c.lo[i] <= v <= c.hi[i]]
            dirs = [(math.cos(g) * (FREE[m] / 2 + 0.4), math.sin(g) * (FREE[m] / 2 + 0.4)) for g in np.arange(8) * math.pi / 4]  # fmt: skip
            if rear:  # the wall that lies on the panel, and the free side of it
                foot, w = P[r['holes_in']][2], -1.0
                ring = lambda e: np.array([[x + p, foot - e - 0.1, v + q] for p, q in dirs])
                tall = foot - a.lo[1]
            else:
                foot, w = a.lo[2], 1.0
                ring = lambda e: np.array([[x + p, v + q, foot + e + 0.1] for p, q in dirs])
                tall = a.hi[2] - foot
            seat = next((e for e in np.arange(0, tall + 1, 0.25) if not a.metal(ring(e)).any()), None)
            if not up or not seat:
                say(f'the part has nothing for a head to press on at x {x:g} {k} {v:g}')
                continue
            into = num(r['long_mm']) - seat
            most = {'thread': num(r['thread_mm']), 'rivet nut': 2 + {4: 11, 5: 13.5, 6: 15.5, 8: 18}.get(m, 0)}.get(r['hole'], 99)  # fmt: skip
            if r['hole'] != 'anchor' and not (1.3 * m if r['hole'] == 'thread' else 2 + m) <= into <= most + 0.3:
                say(f"a screw of {r['long_mm']} mm goes {into:g} mm into the shelf")
            spot = np.array([x, foot + w * seat, v]) if rear else np.array([x, v, foot + w * seat])
            q = types.SimpleNamespace(i=(a.name, x, v), m=m, at=spot, way=np.eye(3)[way] * -w, sink=0.0)
            if not any(not (h & there) for L in world.tries(q).values() for h in L):
                say(f'no key reaches the screw at x {x:g} {k} {v:g}')


def fixings(t, F, S, world):
    bad = []
    rule = [r for r in table(H / 'inputs/cell_fixings.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
    text = {q.name: bare(s.said) for s in S for q in s.group if q}
    M, W = F['marked.csv'], F['welds.csv']
    listed = [
        set(r['parts'].split(' + '))
        for r in F['open_points.csv']
        if r['kind'] in ('fixing only in words', 'marked hole has no room', 'weld without a drawing')
    ]
    pairs = [set(b.names) for b in t.bolts]
    for h in t.held:
        a, b = t.by[h['part']], t.by.get(h['by'])
        two = {a.name, h['by']}
        R = [r for r in rule if fnmatch.fnmatchcase(a.name, r['part']) and fnmatch.fnmatchcase(h['by'], r['by'])]
        if len(R) > 1:
            bad.append(f"inputs/cell_fixings.csv: {len(R)} rows for {' + '.join(sorted(two))}")
        if re.search('weld(?!ed nut)', h['how']) and b:
            if not any({w['part_a'], w['part_b']} == two for w in W) and not any(q & two for q in listed):
                bad.append(f'welds.csv: no seam between {a.name} and {b.name}')
            continue
        if not R and (not NAMED.search(h['how']) or b and a.make == b.make == 'buy' or 'cast in' in h['how']):
            continue
        if any(two <= q for q in pairs) or two in listed:
            continue
        if not R:
            bad.append(
                f"{a.name} on {h['by']}: \"{h['how']}\" is no screw of the cell, and no table says how it is made"
            )
        elif R[0]['way'] == 'none':
            bad += [f'the sheet of {p.name} does not say how it is held on {(two - {p.name}).pop()}' for p in (a, b) if p and p.make != 'buy' and bare(h['how']) not in text.get(p.name, '')]  # fmt: skip
        elif R[0]['way'] == 'holes':
            kind, want = R[0]['hole'], int(R[0]['count'])
            if kind == 'rivet':
                n = len(bored(a, 3.3, along=True) & bored(b, 3.3, along=True))
                if n != want or not any(p.material.startswith('blind rivet') and sum(c.round for c in p.plus) >= want for p in t.items if any(h['part'] == p.name and h['by'] == a.name for h in t.held)):  # fmt: skip
                    bad.append(f"{a.name} on {b.name}: {n} holes for rivets go through both, {want} are needed, or the rivets are missing")  # fmt: skip
                continue
            m = int(R[0]['screw'][1:])
            n = len(
                bored(
                    a,
                    CORE[m] if kind == 'from below' else FREE[m],
                    {'': None, 'frame': None, 'rear bar': 1}.get(kind, 2),
                )
            )
            if n != want:
                bad.append(f"{a.name}: {n} holes for {R[0]['screw']} are drawn, {want} are needed")
            n = sum(int(r['how_many']) for r in M if r['marked_from'] == a.name and r['holes_in'] not in t.by)
            if kind and n != want:
                bad.append(f"marked.csv: {n} holes into the shelf or the floor for {a.name}, {want} are needed")
        elif not any({r['marked_from'], r['holes_in']} == two for r in M):
            bad.append(f"marked.csv: no line for {a.name} on {h['by']}")
    on_the_line(t, F, M, bad, world)
    for n, r in enumerate(M, 1):
        say = lambda x: bad.append(f"marked.csv {r['no']} {r['marked_from']}: {x}")
        m, o, a = int(r['screw'][1:]), t.by.get(r['holes_in']), t.by.get(r['marked_from'])
        if int(r['no']) != n or a is None or not r['measure_after'] or int(r['how_many']) < 1:
            say('wrong number, unknown part, or nothing to measure')
            continue
        q = next((q for q in F['sequence.csv'] if q['step'] == r['step']), None)
        if q is None or not re.search(rf'marked\.csv, line (\d+ and )*{n}\b', q['note']):
            say(f"step {r['step']} does not send anybody to this line")
        if o is None:  # a panel of the line or the floor, see on_the_line
            continue
        # equal parts share a sheet, and that names the bought part of the first one: Tray 1 code 2 for Tray 3 code 2
        named = re.escape(bare(f"{r['how_many']} holes {r['screw']} marked from ")) + re.sub(r'\d+', r'\\d+', re.escape(bare(a.name)))  # fmt: skip
        if o.make != 'buy' and not re.search(named, text.get(o.name, '')):
            say(f'the sheet of {o.name} does not name these holes')
        lo = o.edge()[0] if o.make != 'buy' else o.lo
        f, g = re.match(rf'across ([xyz]) at ({NUM})', r['face']), re.findall(rf'([xyz]) ({NUM}) to ({NUM})', r['area'])
        k = 'xyz'.index(f[1])
        box = {'xyz'.index(v): (float(c) + lo['xyz'.index(v)], float(d) + lo['xyz'.index(v)]) for v, c, d in g}
        wall, P, share = least_wall(o, a, k, lo[k] + float(f[2]), box)
        if share < 0.05:
            say(f'{a.name} does not lie on this face')
            continue
        if abs(wall - float(r['free_behind_mm'])) > 0.6:
            say(f"{wall:.1f} mm of metal are behind the face, the list says {r['free_behind_mm']}")
        steel = re.match(r'[SC]f?\d', o.material)
        if r['hole'] == 'thread':
            need = m if steel else 1.35 * m
            if not near(float(r['drill_mm']), CORE[m]):
                say(f"drill {r['drill_mm']} for a thread {r['screw']}")
            if r['hole_deep_mm'] == 'through':
                if wall < need - 0.3:
                    say(f'{wall:.1f} mm of thread, {need:.1f} are needed')
            elif (
                float(r['thread_mm']) < need
                or float(r['hole_deep_mm']) < float(r['thread_mm']) + 2 * BLIND[m]
                or float(r['hole_deep_mm']) > wall - 0.7
            ):
                say(
                    f"hole {r['hole_deep_mm']} deep, thread {r['thread_mm']}: {wall:.1f} mm of metal are there, {need:.1f} of thread are needed"
                )
        elif r['hole'] == 'insert':
            hole, long, nm = INSERT[m]
            if not near(float(r['drill_mm']), hole) or not long < float(r['hole_deep_mm']) <= wall - 0.7 or not near(float(r['torque_Nm']), nm):  # fmt: skip
                say(f"insert {r['screw']} in a hole {r['drill_mm']} x {r['hole_deep_mm']}, {wall:.1f} mm of plastic")
            continue
        elif not near(float(r['drill_mm']), NUT[m] if r['hole'] == 'rivet nut' else FREE[m]):
            say(f"hole of {r['drill_mm']} mm for {r['screw']}")
        if r['hole_deep_mm'] == 'through':
            if len(r['behind']) < 8:
                say('it comes out, and nobody says where')
            hit = [p.name for p in t.items if p.make == 'buy' and re.search('bearing|^rail|^block|ball screw|spindle', p.material) and p is not a and np.all((p.lo < P.max(0)) & (p.hi > P.min(0))) and p.metal(P).any()]  # fmt: skip
            if hit:
                say(f'it comes out at {hit[0]}')
        if r['torque_Nm'] != 'ask' and not near(float(r['torque_Nm']), NM['steel' if steel else 'alu'].get(m, -1)):
            say(f"torque {r['torque_Nm']}")
    for n, r in enumerate(W, 1):
        say = lambda x: bad.append(f"welds.csv {r['no']} {r['part_a']} + {r['part_b']}: {x}")
        a, b = t.by.get(r['part_a']), t.by.get(r['part_b'])
        if (
            a is None
            or b is None
            or not any({h['part'], h['by']} == {r['part_a'], r['part_b']} and 'weld' in h['how'] for h in t.held)
        ):
            say('the cell does not weld these two')
            continue
        most = 0.0
        for e in a.plus:
            for f in b.plus:
                g = np.minimum(e.hi, f.hi) - np.maximum(e.lo, f.lo)
                k = int(np.argmin(g))
                if abs(g[k]) <= 0.6 and np.delete(g, k).min() > 0:
                    most = max(most, 2 * float(np.delete(g, k).sum()))
        for p, o in ((a, b), (b, a)):  # one in the opening of the other
            for c in o.minus:
                for e in p.plus:
                    g = np.maximum(abs(e.lo - c.lo), abs(e.hi - c.hi))
                    two = np.sort(g)[1] <= 0.6 and (np.minimum(e.hi, c.hi) > np.maximum(e.lo, c.lo)).all()
                    most = max(most, 2 * float((e.hi - e.lo)[np.argsort(g)[:2]].sum()) if two else 0.0)
        if not 0 < float(r['length_mm']) <= most + 1.5:
            say(f"seam of {r['length_mm']} mm, the two touch along {most:.0f}")
        thin = min(float((e.hi - e.lo).min()) for p in (a, b) for e in p.plus if not e.round)
        if not 0 < float(r['throat_mm']) <= 0.7 * thin + 0.05:
            say(f"seam of {r['throat_mm']} mm on a wall of {thin:.1f}")
        if abs(
            float(r['holds_kN']) - float(r['length_mm']) * float(r['throat_mm']) * SHEAR[a.material[:2]] / 2000
        ) > 0.06 + 0.01 * float(r['holds_kN']):
            say(f"holds_kN {r['holds_kN']}")
        if not (r['where'] and r['against_warping'] and r['filler'] and r['check']):
            say('where, order, filler or check is missing')
        for p in (a, b):
            if f'welds.csv,line{n})' not in text.get(p.name, '') and not re.search(
                rf'welds\.csv,line(s|\d|,|and|;)*{n}\b', text.get(p.name, '')
            ):
                say(f'the sheet of {p.name} does not name it')
    for r in table(H / 'inputs/cell_sizes.csv'):
        if r['cell'] == t.name:
            P = [p for p in (t.items if t.order else t.made + t.drawn) if fnmatch.fnmatchcase(p.name, r['part'])]
            if (
                not P
                or r['words']
                and not any(
                    r['words'] in p.note + ''.join(h['how'] for h in t.held if p.name in (h['part'], h['by']))
                    for p in P
                )
            ):
                bad.append(f"inputs/cell_sizes.csv: \"{r['words']}\" is not in the cell any more")
            bad += [f"the sheet of {p.name} does not give the sizes for \"{r['words']}\"" for p in P if bare(r['sizes']) not in text.get(p.name, '')]  # fmt: skip
    return bad


def readme(t, F, S):
    bad = []
    x = F['README.md']
    W = C.Counter(r['weight'] for r in F['open_points.csv'])
    want = [f'**{W["1"]} points stop', f'- {W["2"]} points have', f'{W["3"]} are worth a look', f'{len(F["sequence.csv"])} steps to put {len(t.items)} parts', f'{len(F["inspection.csv"])} sizes to measure', f'{len(S)} sheets for {len(t.items if t.order else t.made + t.drawn)} parts', f'{len(F["open_points.csv"])} places', 'signed', 'Nothing has been built']  # fmt: skip
    bad += [f'README.md does not say "{w}"' for w in want if w not in x]
    bad += [
        f'README.md: {f} is not linked'
        for f in (*FILES, 'drawings.pdf', *(f for f in SOME if F[f]))
        if f'({f})' not in x
    ]
    if re.search('[\u2013\u2014]', x + ''.join(v for f in (*FILES, *SOME) for r in F[f] for v in r.values())):
        bad.append('a long dash in a file')
    return bad


def said(x):
    """The places that a line P1, P2 ... on a sheet names, worked out from its words alone."""
    m = re.match(r'P\d+: (\d+) ', x)
    first = re.search(r'First (?:at )?(.*?), then one every (.*?)(?:\. |$)', x)
    last = re.search(r'Last (.*?)\. Every', x)
    if not (m and first and last):
        return 0, None
    p, end = np.zeros(3), {}
    for k, v in re.findall(rf'([xyz]) ({NUM})', first[1]):
        p['xyz'.index(k)] = float(v)
    for k, v in re.findall(rf'([xyz]) ({NUM})', last[1]):
        end['xyz'.index(k)] = float(v)

    def go(t):
        v = np.zeros(3)
        for a, k in re.findall(rf'({NUM}) along ([xyz])', t or ''):
            v['xyz'.index(k)] = float(a)
        return v

    find = lambda pat: (re.search(pat, x) or [None, ''])[1]
    step, step2, shift = go(first[2]), go(find(r'Rows of these every (.*?)\. ')), go(find(r'Each of these stands (.*?) further'))  # fmt: skip
    fam = int(find(r'after (\d+) the shift') or 1)
    many = lambda v: 1 if not v.any() else int(max((end[k] - p[k]) / v[k] for k in range(3) if v[k]) + 1.001)
    until = find(rf'as long as ([xyz] is not over {NUM})').replace(' is not over ', '')
    A = field(p, many(step), step, many(step2), step2, fam, shift, until)
    return int(m[1]), A[[all(q[k] <= v + 0.01 for k, v in end.items()) for q in A]]


def alike(A, B, o, e=0.011):
    """Two lists of places, whatever their order."""
    if A is None or len(A) != len(B):
        return False
    key = lambda P: P[np.lexsort(np.round(P[:, o], 1).T)][:, o]
    return np.abs(key(A) - key(B)).max() < e


def patterns(t, F, S):
    bad = list(t.lost)
    R, L = F['patterns.csv'], [r for r in table(H / 'inputs/cell_limits.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
    page = {q.name: s for s in S for q in s.group if q}
    n = 0
    for p in t.items:
        lo, s = p.edge()[0] if p.sets else None, page.get(p.name)
        for q in p.sets:
            here = [r for r in R if r['part'] == p.name and r['pattern'] == q.id]
            n += len(here)
            o = [k for k in range(3) if q.hole is False or k != q.k]
            say = lambda x: bad.append(f'{p.name} {q.id}: {x}')
            if not s:
                continue
            if not here or not alike(np.array([[float(r[k]) for k in 'xyz'] for r in here]), q.at - lo, o):
                say(f'{len(here)} places in patterns.csv, the cell has {len(q.at)} or has them somewhere else')
            size = f"{q.r['screw']}-6H, thread {q.r['thread_mm']} long, drill {q.r['dia']} x {q.r['deep']}" if q.r['thread_mm'] else f"Ø{q.r['dia']}{' ' if q.r['head_dia'] else ', '}" if q.hole else 'x'.join(f'{v:g}' for v in q.size)  # fmt: skip
            if any(int(r['page']) != s.number or not r['what'].startswith(size) or r['way'].split() != q.r['way'].split() for r in here):  # fmt: skip
                say('wrong page, size or way in patterns.csv')
            x = next((x['what'] for x in s.other if x['what'].startswith(f'{q.id}: ')), '')
            count, A = said(x)
            if count != len(q.at) or not alike(A, q.at - lo, [k for k in range(3) if k != q.k]):
                say(f'the words on the sheet name {count} places, the cell has {len(q.at)} or has them somewhere else')
            words = [f"{q.r['screw']}-6H", f"{q.r['dia']}"] if q.r['thread_mm'] else [f"Ø{q.r['dia']}", *([f"Ø{q.r['head_dia']}", f"{q.r['head_deep']} deep"] if q.r['head_dia'] else [f"{q.r['deep']} deep"])] if q.hole else [f"{v:g} along {'xyz'[k]}" for k, v in enumerate(q.size)]  # fmt: skip
            bad += [f'{p.name} {q.id}: "{w}" is not on the sheet' for w in words if w not in x]
            miss = drawn(p, lo, q, s)
            if miss:
                say(f'{miss} pieces are not on the drawing')
        if s and t.order:
            mine = [r for r in L if r['part'] == p.name]
            for r in mine:
                if r['part'] != s.group[0].name:
                    continue
                line = next((x for x in s.other if re.match(r'T\d+ ', x['what']) and r['what'] in x['what']), None)
                size = f"{r['size']} {r['upper']}/{r['lower']}" if r['size'] else f"within {r['upper']}" if r['lower'] == '0' else f"{r['upper']}/{r['lower']}"  # fmt: skip
                if not line or not re.search(rf"{re.escape(r['what'])}: {re.escape(size)}\. ", line['what']) or r['why'] not in line['what']:  # fmt: skip
                    bad.append(f"{p.name}: the limit of \"{r['what']}\" is not on its sheet, with its reason")
                elif not any(measured(r, q) and q['sheet'] == f"drawings.pdf, page {s.number}, line {line['n']}" for q in F['inspection.csv']):  # fmt: skip
                    bad.append(f"{p.name}: nobody measures \"{r['what']}\", or with other limits")
    bad += [f"nobody tries \"{r['what'][:60]}\"" for r in L if ' + ' in r['part'] and not any(measured(r, q) and q['sheet'] == 'after assembly' for q in F['inspection.csv'])]  # fmt: skip
    if n != len(R):
        bad.append(f'patterns.csv: {len(R) - n} places of no pattern')
    for r in t.details:
        p = t.by[r['part']]
        bad += section(p, p.edge()[0], r, page[p.name]) if p.name in page else []
    if t.name == 'Mill/pallet':
        bad += planned(t, R)
    if t.name == 'LongMill/bed':
        bad += planned_bed(t, R)
    return bad


def measured(r, q):
    same = lambda a, b: a.strip('+') == b.strip('+')
    return all(same(r[a], q[b]) for a, b in (('part', 'part'), ('what', 'what'), ('size', 'size'), ('upper', 'upper_mm'), ('lower', 'lower_mm'), ('tool', 'tool'), ('if_wrong', 'if_wrong')))  # fmt: skip


def drawn(p, lo, q, s):
    """How many pieces of a pattern have no mark in the view along the tool."""
    m = re.search(rf'Scale ({NUM}):({NUM}),', s.said)
    scale = float(m[1]) / float(m[2]) * PT
    i, j = [k for k in range(3) if k != q.k]
    x0 = s.names['from the right' if (i, j) == (1, 2) else 'from the front'][0]
    B = s.black
    front = s.names['from the front'][1]
    side = s.names['from the right'][0] - 3
    X, Y = (B[:, 0] + B[:, 2]) / 2, np.maximum(B[:, 1], B[:, 3])
    in_ = {(0, 1): (X < side) & (Y < front), (0, 2): (X < side) & (Y > front), (1, 2): (X > side) & (Y > front)}[i, j]
    x0, y0 = B[in_][:, [0, 2]].min(), B[in_][:, [1, 3]].max()
    half = np.zeros(3) if q.hole else q.size / 2
    out = 0
    for a in q.at - lo + half:
        x, y = x0 + a[i] * scale, y0 - a[j] * scale
        out += not len(s.blue) or np.hypot(s.blue[:, 0] - x, s.blue[:, 1] - y).min() > 0.35
    return out


def section(p, lo, r, s):
    """A section at a larger scale, read back: a line where metal ends, and the number of each edge beside it."""
    say = lambda x: [f"{p.name}, {r['title']}: {x}"]
    k, at = 'xyz'.index(r['cut'][0]), float(r['cut'][1:])
    head = f"{r['title']}, section at {r['cut'][0]} {f'{at - lo[k]:.2f}'.rstrip('0').rstrip('.')}, scale {r['scale']}:1"
    o = next((o for t, o in s.spans if t == head), None)
    if o is None:
        return say(f'"{head}" is not on the sheet')
    i, j = [v for v in range(3) if v != k]
    a, b, c, d = (float(v) for v in r['window'].split())
    m = float(r['scale']) * PT
    zero = o[0], o[1] + 10 + (d - c) * m  # the title stands 4 over the box, the box begins 6 lower
    B = s.dark
    M = p.lone + [x for q in p.sets for x in q.bodies()]
    out = []
    edges = ({}, {})
    for side, (u0, u1, v0, v1) in enumerate(((a, b, c, d), (c, d, a, b))):
        for v in np.linspace(v0 + 0.13, v1 - 0.17, 37):
            U = np.linspace(u0 + 0.03, u1 - 0.03, int((u1 - u0) / 0.05))
            P = np.zeros((len(U), 3))
            P[:, k], P[:, (i, j)[side]], P[:, (j, i)[side]] = at, U, v
            on = p.metal(P, 0, M)
            for n in np.nonzero(np.diff(on.astype(int)))[0]:
                u = (U[n] + U[n + 1]) / 2
                x, y = (u, v) if side == 0 else (v, u)
                x, y = zero[0] + (x - a) * m, zero[1] - (y - c) * m
                w = B[:, 2:] - B[:, :2]
                t = np.clip(((np.array([x, y]) - B[:, :2]) * w).sum(1) / np.maximum((w * w).sum(1), 1e-9), 0, 1)
                if not len(B) or np.hypot(*(B[:, :2] + t[:, None] * w - [x, y]).T).min() > 0.12 * m:
                    out.append(f'no edge drawn at {u - lo[(i, j)[side]]:.1f}')
                e = edges[side].setdefault(round(float(u - lo[(i, j)[side]]), 1), 0)
                edges[side][round(float(u - lo[(i, j)[side]]), 1)] = e + 1
    w, h = (b - a) * m, (d - c) * m
    numbers = [[float(t) for t, (x, y) in s.spans if re.fullmatch(NUM, t) and (zero[0] - 20 < x < zero[0] + w + 20 and zero[1] + 8 < y < zero[1] + 45 if side == 0 else zero[0] - 45 < x < zero[0] - 10 and zero[1] - h - 12 < y < zero[1] + 24)] for side in (0, 1)]  # fmt: skip
    for side in (0, 1):  # an edge that many lines cross at the same place is a straight one, and needs its number
        out += [f"no number {e:g} beside it" for e, n in edges[side].items() if n > 9 and not any(abs(e - x) < 0.13 for x in numbers[side])]  # fmt: skip
    return say(out[0]) if out else []


SMALL = (
    'LongMill/head',
    'Axis/bench',
    'Mill/clip',
)  # sets of a few parts: a planted fault that needs a screw or a seam may find none there
ORDERS = {  # units that are ordered by the piece: the part with the grooves, the one that stands on it, and what the planted faults change
    'Mill/pallet': dict(base='Pallet', top='Bar', along='y', step='0 4.02 0', more='23', x='20', groove=('y', '5.95', '6.05', '8.15'), pieces='33',
                        section=('D2 edge for the lips, between two grooves', 'x140'), grooves=59, threads=292, first=('y 1.95 to 4.05', 'y 2 to 4.1'),
                        pitch=('one every 4 along y', 'one every 4.01 along y'), shift=('stands 4 along y', 'stands 8 along y'),
                        limit=('17.2 0/-0.1', '17.2 0/-0.2'), reason=('They slide into a slot of 17.3 mm', 'They slide'),
                        pocket=('then one every 20 along x', 'then one every 19 along x')),
    'LongMill/bed': dict(base='Strip left', top='Block', along='x', step='8.02 0 0', more='46', x='12', groove=('x', '6.95', '7.05', '9.15'), pieces='76',
                         section=('D1 grooves and threads, cut through a row of threads', 'y-10'), grooves=44, threads=90, first=('First x 6.85', 'First x 6.9'),
                         pitch=('one every 8 along x. Last x 350.85', 'one every 8.01 along x. Last x 350.85'), shift=('every 41 along y. Last x 355.9', 'every 40 along y. Last x 355.9'),
                         limit=('2.1 +0.05/0', '2.1 +0.1/0'), reason=('A rib of 1.9 mm goes in', 'A rib goes in'),
                         pocket=('then one every 15', 'then one every 14')),
}  # fmt: skip


def planned_bed(t, R):
    """Each block and finger in the plan of the long mill has to find its threads and grooves in these lists."""
    size = {r['name']: float(r['value']) for r in table(H / 'LongMill/inputs/bed.csv')}
    P = lambda part, n: [float(r['x']) for r in R if r['part'] == part and r['pattern'] in n]
    long = size['strip_long']
    rows = {False: ('Strip left', 'Strip right'), True: ('Second strip', 'Second strip')}  # one of these on each half
    holes = {s: {round(x + 0.1 + k * long, 2) for k, n in enumerate(N) for x in P(n, ('P2',))} for s, N in rows.items()}  # fmt: skip
    grooves = {s: {round(x + 0.1 + size['groove_wide'] / 2 + k * long, 2) for k, n in enumerate(N) for x in P(n, ('P1',))} | {0.0, long, 2 * long} for s, N in rows.items()}  # fmt: skip
    b, f = t.by['Block'], t.by['Finger']
    screw = b.hi[0] - b.lo[0] - P('Block', ('P1',))[0]
    ribs = [b.hi[0] - (q.lo[0] + q.hi[0]) / 2 for q in b.plus if near(q.hi[0] - q.lo[0], size['rib_wide'])]
    slots = [f.hi[0] - size['finger_lip'] - (q.lo[0] + q.hi[0]) / 2 for q in f.minus if near(q.hi[1] - q.lo[1], 5.5)]
    bad = [] if len(ribs) == 2 and len(slots) == 2 else ['a block has two ribs, and a finger two slots']
    for r in table(H / 'LongMill/data/bed_clamps.csv'):
        left, wide, on = size['start'] + float(r['x']), float(r['wide']), float(r['up']) > 0
        if r['held'] == 'vice':  # it stands on the table
            continue
        if r['held'] == 'finger':
            for edge, w in ((left, -1), (left + wide, 1)):
                if not any(abs(h - (edge + w * slots[0])) < 4.01 for h in holes[on]):
                    bad.append(f"load {r['load']}: a finger at {edge:g} finds no thread")
            continue
        first = left + math.ceil((wide + size['play'] + size['block_deep']) / size['raster'] - 1e-9) * size['raster']
        for face in (left, first):
            if round(face - screw, 2) not in holes[on] or any(round(face - v, 2) not in grooves[on] for v in ribs):
                bad.append(f"load {r['load']}: no thread or no groove for the block at {face:g}")
    return bad[:5]


def planned(t, R):
    """Each bar and clamp in the plan of the mill has to find its thread and its place in these lists."""
    size = {r['name']: float(r['value']) for r in table(H / 'Mill/inputs/pallet.csv')}
    P = lambda part, n: {(float(r['x']), float(r['y'])) for r in R if r['part'] == part and r['pattern'] == n}
    holes, free, clamps = P('Pallet', 'P2'), {x for x, _ in P('Bar', 'P1')}, {x for x, _ in P('Bar', 'P3')}
    grooves = {y for _, y in P('Pallet', 'P1')}
    left = (size['long'] - size['bar_long']) / 2
    ribs = [b.lo[1] - t.by['Bar'].hi[1] + 0.95 for b in t.by['Bar'].plus if near(b.hi[1] - b.lo[1], size['rib_wide'])]
    bad = []
    for r in table(H / 'Mill/data/clamps.csv'):
        front = float(r['bar'])
        for u in r['screws'].split():
            if (float(u), front - size['bar_deep'] / 2) not in holes or float(u) - left not in free:
                bad.append(f"the bar at {front:g} on pallet {r['pallet']} finds no thread at {u}")
        for q in r['clamps'].split():
            if float(q.split(':')[1]) - left not in clamps:
                bad.append(f"no clamp at {q.split(':')[1]} for pallet {r['pallet']}")
        for v in ribs:
            if not any(abs(front + v - size['groove_wide'] / 2 - g) < 0.06 for g in grooves):
                bad.append(f"no groove for a rib of the bar at {front:g} on pallet {r['pallet']}")
    return bad[:5]


def read(name):
    d = H / name / 'build'
    F = {f: table(d / f) if f in FILES or (d / f).exists() else [] for f in (*FILES, *SOME)}
    F['README.md'] = (d / 'README.md').read_text(encoding='utf-8')
    return F, (d / 'drawings.pdf').read_bytes()


def check(name):
    t = Tables(name)
    F, pdf = read(name)
    S = pages(fitz.open(stream=pdf, filetype='pdf'))
    world = World(t)
    G = dict(sheets=all_sheets(t, S))
    G.update(
        holes=holes(t, F, S),
        cuts=cuts(t, F, S),
        sequence=sequence(t, F, S, world),
        inspection=inspection(t, F, S),
        points=points(t, F),
        fixings=fixings(t, F, S, world),
        readme=readme(t, F, S),
        patterns=patterns(t, F, S),
    )
    return G


def cut_lists():
    """The cut list of every set on the disk, also of one that no table of ours names."""
    return {p.parents[1].relative_to(H).as_posix(): table(p) for p in sorted(H.glob('**/build/cut_list.csv'))}


def numbers(L):
    """Part numbers that stand for two different parts, in one set or in two."""
    owner, bad = {}, []
    for name, rows in L.items():
        for r in rows:
            who = f"{r['parts']} of {name}"
            if not re.fullmatch(r'[A-Z]{2}\d{3}', r['no']):
                bad.append(f"{who}: {r['no']!r} is no part number")
            elif owner.setdefault(r['no'], who) != who:
                bad.append(f"{r['no']} is {owner[r['no']]} and also {who}")
    return bad


def number_faults(L):
    """(what, faults that numbers() finds) for lists with a planted fault."""
    a, b = [n for n, rows in L.items() if rows][:2]
    was = L[a][0]['no'][:2]
    out = []
    for what, name, change in (
        ('two sets number their parts with the same letters', b, lambda i, r: was + r['no'][2:]),
        ('one number twice in one set', a, lambda i, r: L[a][0]['no'] if i == 1 else r['no']),
        ('a part without a number', a, lambda i, r: '' if i == 0 else r['no']),
    ):
        new = {n: [dict(r) for r in rows] for n, rows in L.items()}
        for i, r in enumerate(new[name]):
            r['no'] = change(i, r)
        out.append((what, sorted(set(numbers(new)) - set(numbers(L)))))
    return out


# ---------------------------------------------------------------- planted faults


def swap(doc, n, old, new):
    """Changes a text on page n of the drawing file itself."""
    a = old.encode('latin-1').hex().encode()
    raw = doc[n].read_contents()
    return a in raw and rewrite(doc, n, raw.replace(a, new.encode('latin-1').hex().encode(), 1))


def rewrite(doc, n, raw):
    """The drawing of page n anew. A page can have two streams, and read_contents() gives both as one."""
    first_, *rest = doc[n].get_contents()
    doc.update_stream(first_, raw)
    for x in rest:
        doc.update_stream(x, b' ')
    return True


def stroke(doc, n, end, change):
    """Changes the first drawn block of page n whose colour line is `end`."""
    page = doc[n]
    raw = page.read_contents()
    j = raw.find(end)
    if j < 0:
        return False
    i = raw.rfind(b'\nq\n', 0, j)
    new = change(raw[i : j + len(end)])
    return rewrite(doc, n, raw[:i] + new + raw[j + len(end) :])


def no_line(block):
    """Takes the longest straight line out of a block."""
    L = re.findall(rb'[-.\d]+ [-.\d]+ m\n[-.\d]+ [-.\d]+ l\n(?=[-.\d]+ [-.\d]+ m|[-.\d]+ w)', block)

    def long(q):
        a = [float(v) for v in re.findall(rb'-?[\d.]+', q)]
        return math.dist(a[:2], a[2:])

    return block.replace(max(L, key=long), b'') if L else block


def first(S, pattern, where='rows'):
    return next(((s, r) for s in S for r in getattr(s, where) if re.search(pattern, r['what'])), (None, None))


def one_more(s):
    a = re.search(r'(\d+) off', s.said)
    return a[0], f'{int(a[1]) + 1} off'


def straight(block):
    """How long the first line of a drawn block is, in points."""
    m = re.match(rb'([-.\d]+) ([-.\d]+) m\n([-.\d]+) ([-.\d]+) l\n', block)
    return math.dist(*[[float(v) for v in m.groups()[i : i + 2]] for i in (0, 2)]) if m else 0.0


def pattern_faults(S, O):
    """The same for a set that has rows of equal pieces and limits with a reason."""
    s, r = first(S, r'^P1: \d+ grooves', 'other')
    n = s.number - 1
    say = lambda old, new: (s, lambda d: swap(d, n, old, new))
    yield 'one groove too few in the words', *say(f"P1: {O['grooves']} ", f"P1: {O['grooves'] - 1} ")
    yield 'the first groove 0.05 mm beside its place', *say(*O['first'])
    yield 'a wrong pitch of the grooves', *say(*O['pitch'])
    yield 'a groove 0.1 mm too deep', *say('1.2 along z', '1.3 along z')
    yield 'the step from one row of threads to the next is wrong', *say(*O['shift'])
    yield 'the wrong thread in a row', *say(f"{O['threads']} threads M5-6H", f"{O['threads']} threads M6-6H")
    yield 'a wider limit on a sheet', *say(*O['limit'])
    yield 'a limit without its reason', *say(*O['reason'])
    yield 'the wrong quantity', *say(*one_more(s))
    yield 'the wrong material', *say('EN AW-6082-T651. ', 'EN AW-5754-H111. ')
    m = re.search(r'Mass [\d.]+ kg', s.said)[0]
    yield 'the wrong mass', *say(m, 'Mass 7.99 kg')
    scale = re.search(r'Scale [\d.]+:[\d.]+', s.said)[0]
    yield 'the wrong scale', *say(scale, 'Scale 7:9')
    circle = rb'[-.\d]+ [-.\d]+ m\n(?:(?:[-.\d]+ ){6}c\n){4}'
    cut = lambda pat, new=b'': lambda d: rewrite(d, n, re.sub(pat, new, d[n].read_contents(), count=1))  # fmt: skip
    yield 'a thread that is not on the drawing', s, cut(circle)
    yield 'a groove that is not on the drawing', s, cut(rb'(?:[-.\d]+ ){4}re\n(?=[-.\d]+ [-.\d]+ [-.\d]+ [-.\d]+ re\n)')

    def edge(d):
        x = d[n].read_contents()
        L = [b for b in x.split(b'\nq\n') if b'.7 w\nh' in b]
        k = min(L, key=lambda b: (straight(b) < 50, b.count(b' l\n')))  # not the piece of a circle at the rim of a view
        open_ = re.sub(rb' m\n([^\n]*) l\n', rb' m\n\1 m\n', k, count=1).replace(b'\nh\n', b'\n', 1)
        return open_ != k and rewrite(d, n, x.replace(k, open_, 1))

    yield 'an edge missing in a section', s, edge
    yield 'a section with the wrong scale', *say('scale 2:1', 'scale 3:1')
    b, _ = first(S, r'^P2: \d+ pockets', 'other')
    yield 'a pocket of the bar at the wrong place', b, lambda d: swap(d, b.number - 1, *O['pocket'])  # fmt: skip
    j = next(q for q in S if q.group[0].name == 'Jaw')
    yield 'a jaw too many', j, lambda d: swap(d, j.number - 1, *one_more(j))
    yield 'a hole of the jaw that is not where the table says', j, lambda d: swap(d, j.number - 1, 'z 6.3 ', 'z 6.8 ')


def drawn_faults(S, t):
    """(what is wrong, page, change of the file)"""
    if t.name in ORDERS:
        yield from pattern_faults(S, ORDERS[t.name])
        return
    s, r = first(S, r'^M\d-6H')
    big = {'3': '4', '4': '5', '5': '6', '6': '8', '8': '6'}
    if s:
        yield 'a thread one size too big on a sheet', s, lambda d: swap(
            d, s.number - 1, r['what'][:5], 'M' + big[r['what'][1]] + r['what'][2:5]
        )
    s2, r2 = first(S, r'^Ø[\d.]+ for M')
    if not s2:  # an angle head has bores and no screws
        s2, r2 = first(S, r'^Ø')
    k = min(r2['at'])
    a = f"{'xyz'[k]} {r2['at'][k]:g} "
    yield 'a hole 1 mm beside its place in the table', s2, lambda d: swap(
        d, s2.number - 1, a, f"{'xyz'[k]} {r2['at'][k] + 1:g} "
    )
    yield 'a clearance hole of the wrong size', s2, lambda d: swap(
        d, s2.number - 1, r2['what'], r2['what'].replace('Ø', 'Ø1')
    )
    yield 'a hole without a cross on the drawing', s2, lambda d: rewrite(
        d, s2.number - 1, d[s2.number - 1].read_contents().replace(b'.72 0 0 RG S', b'.45 .45 .45 RG S')
    )
    s9 = next((s for s in S if re.search(r'\d+ small bars make', ' '.join(x['what'] for x in s.other))), None)
    if s9:
        n = re.search(r'(\d+) small bars make', ' '.join(x['what'] for x in s9.other))[1]
        yield 'a printed wheel with one bar too few', s9, lambda d: swap(d, s9.number - 1, f'{n} small bars', f'{int(n) - 1} small bars')  # fmt: skip
    # not one whose number stands at the end of a line, alone
    some = [s for s in S if len(s.group) > 1 and any(one_more(s)[0] in x for x, _ in s.spans)]
    s3 = (some or S)[0]
    yield 'the wrong quantity', s3, lambda d: swap(d, s3.number - 1, *one_more(s3))
    s4, mat = next((s, m) for m in ('EN AW-6082', 'POM-C') for s in S if m in s.said)  # the tool clip is of plastic
    yield 'the wrong material', s4, lambda d: swap(d, s4.number - 1, mat, 'EN AW-5754')
    m = re.search(r'Mass ([\d.]+) kg', s4.said)[0]
    yield 'the wrong mass', s4, lambda d: swap(d, s4.number - 1, m, 'Mass 9.99 kg')
    m5 = re.search(r'Scale [\d.]+:[\d.]+', s4.said)[0]
    yield 'the wrong scale', s4, lambda d: swap(d, s4.number - 1, m5, 'Scale 7:9')
    m6 = re.search(r'Size [\d.]+', s4.said)[0]
    yield 'the wrong size', s4, lambda d: swap(d, s4.number - 1, m6, 'Size 1' + m6[5:])
    s7 = next(
        (s for s in S if len(s.group[0].plus) == 1 and not s.group[0].plus[0].round and not s.group[0].minus), S[0]
    )
    yield 'an edge that is not drawn', s7, lambda d: stroke(d, s7.number - 1, b'0 0 0 RG S', no_line)
    yield 'a text beside the page', s7, lambda d: d[s7.number - 1].insert_text(
        (1170, 300), 'a line that nobody can read'
    ) > 0
    s8, r8 = first(S, r'\(\+[\d.]+/0\)')
    if s8:
        yield 'wrong limits of a fit', s8, lambda d: swap(d, s8.number - 1, '(+0.0', '(+0.1')
    nine = lambda r: re.search(FIT, r['what'])[2][:-1] + '9'  # noqa: E731  # not where the words name that one too
    s10, r10 = next(((s, r) for s in S for r in s.rows if re.search(FIT, r['what']) and two_fits(s, (r,), nine(r))), (None, None))  # fmt: skip
    if s10:
        code = re.search(FIT, r10['what'])[0]
        yield 'a line and the words name two fits', s10, lambda d: swap(
            d, s10.number - 1, f'{code} (', f'{code[:-1]}9 ('
        )
    s9, r9 = first(S, r'(pocket|opening|hollow).*[xyz] [\d.]+ to [\d.]+', 'other')
    if s9:
        m9 = re.search(r'x [\d.]+ to', r9['what'])[0]
        yield 'a pocket at the wrong place', s9, lambda d: swap(d, s9.number - 1, m9, f'x {float(m9[2:-3]) + 1:g} to')


def list_faults(t, F):
    """(what is wrong, file or group, change of the rows)"""

    def put(f, find, **new):
        def go(F):
            i = next(i for i, r in enumerate(F[f]) if find(r))
            F[f][i] = {**F[f][i], **{k: v(F[f][i]) if callable(v) else v for k, v in new.items()}}

        return go

    def drop(f, find):
        return lambda F: F[f].pop(next(i for i, r in enumerate(F[f]) if find(r)))

    more = lambda k, by: lambda r: f'{float(r[k]) + by:g}'
    if t.name in ORDERS:
        O = ORDERS[t.name]
        yield 'a hole missing in the list', 'holes', drop('holes.csv', lambda r: True)
        yield 'a thread missing in the list of places', 'patterns', drop('patterns.csv', lambda r: r['pattern'] == 'P2')
        yield 'a groove 0.05 mm beside its place in the list', 'patterns', put('patterns.csv', lambda r: r['part'] == O['base'] and r['pattern'] == 'P1', **{O['along']: more(O['along'], 0.05)})  # fmt: skip
        yield 'a thread that is too short in the list of places', 'patterns', put('patterns.csv', lambda r: 'thread' in r['what'], what=lambda r: r['what'].replace('14.5 long', '12 long'))  # fmt: skip
        yield 'a place on the wrong side of the part', 'patterns', put('patterns.csv', lambda r: True, way='0 0 1')
        yield 'a place of a pattern that nobody knows', 'patterns', lambda F: F['patterns.csv'].append({**F['patterns.csv'][0], 'pattern': 'P9'})  # fmt: skip
        yield 'a limit that nobody measures', 'patterns', drop('inspection.csv', lambda r: 'width of the ribs' in r['what'])  # fmt: skip
        yield 'a wrong limit in the measuring list', 'patterns', put('inspection.csv', lambda r: r['lower_mm'] == '-0.05', lower_mm='-0.5')  # fmt: skip
        yield 'nobody tries a bar in its pallet', 'patterns', drop('inspection.csv', lambda r: r['part'] == f"{O['top']} + {O['base']}")  # fmt: skip
    else:
        yield 'a hole missing in the list', 'holes', drop('holes.csv', lambda r: r['kind'] == 'thread')
        yield 'a hole 0.5 mm beside its place in the list', 'holes', put(
            'holes.csv', lambda r: r['kind'] == 'clearance' and r['way'][1] != 'x', x=more('x', 0.5)
        )
        yield 'a thread that is too short in the list', 'holes', put(
            'holes.csv', lambda r: r['kind'] == 'thread', thread_mm='1'
        )
        yield 'the first cell makes itself', 'cuts', put(
            'cut_list.csv', lambda r: 'used mill' in r['first_line'], first_line='mill cell'
        )
    if any(r['fit'] in ('H6', 'N7') and r['who'] == 'make' and 'bearing' in r['use'] for r in F['holes.csv']):

        def seat(F):  # a groove round the outside cuts one seat into several lines
            q = next(r for r in F['holes.csv'] if r['fit'] in ('H6', 'N7') and 'bearing' in r['use'])
            for r in F['holes.csv']:
                if (r['part'], r['use']) == (q['part'], q['use']):
                    r['fit'] = ''

        yield 'a bearing seat without a fit', 'holes', seat
    yield 'a blank thinner than the part', 'cuts', put(
        'cut_list.csv',
        lambda r: r['form'] in ('plate', 'flat'),
        thickness_or_diameter_mm=more('thickness_or_diameter_mm', -4),
    )
    yield 'one piece too few', 'cuts', put('cut_list.csv', lambda r: int(r['pieces']) > 1, pieces=more('pieces', -1))
    yield 'too little material', 'cuts', put(
        'cut_list.csv', lambda r: float(r['buy_kg']) > 0.05, buy_kg=lambda r: f"{0.97 * float(r['finished_kg']):.4g}"
    )
    has = lambda f: any(f(r) for r in F['cut_list.csv'])
    folded = lambda r: r['form'] == 'sheet' and 'fold' in r['cut'] and 'bent' not in r['cut'] and float(r['buy_kg']) > 0.05  # fmt: skip
    sheet_ = folded if has(folded) else lambda r: r['form'] == 'sheet' and float(r['buy_kg']) > 0.05
    times = lambda k, x: lambda r: f'{x * float(r[k]):.4g}'
    if has(sheet_):  # the linear unit has no sheet of more than 50 g any more
        yield 'a sheet as thick as a whole box', 'cuts', put('cut_list.csv', sheet_, thickness_or_diameter_mm='30', buy_kg=times('buy_kg', 20))  # fmt: skip
        yield 'a sheet half a millimetre too thick', 'cuts', put('cut_list.csv', sheet_, thickness_or_diameter_mm=more('thickness_or_diameter_mm', 0.5))  # fmt: skip
        yield 'twice the sheet that it takes', 'cuts', put('cut_list.csv', sheet_, buy_kg=times('buy_kg', 2.2))
    if has(folded):
        yield 'a folded sheet without a fold', 'cuts', put('cut_list.csv', folded, cut='cut to size')
    for what, words, wrong in (
        ('a fold too strong for the hand folder', 'sheet metal shop', 'dealer cuts it to size, hand folder of the workshop'),
        ('a fold sent away for nothing', 'hand folder', 'sheet metal shop: cut and folded'),
        ('a print larger than the printer', 'larger than the printer', 'printer of the workshop'),
        ('a small print sent away', 'printer of the workshop', 'workshop outside: 3D printing, larger than the printer of the workshop'),
        ('the seat of a spindle bearing left as it comes from the bench lathe', 'grinding', 'bench lathe of the workshop'),
        ('a simple round part sent to the grinder', 'bench lathe', 'bench lathe of the workshop, workshop outside: grinding'),
        ('a round part turned outside for nothing', 'bench lathe', 'workshop outside: turning, larger than the bench lathe'),
    ):  # fmt: skip
        ok = lambda r, words=words: words in r['first_line'] and all(
            w in words or w not in r['first_line'] for w in ('larger', 'grinding')
        )
        if has(ok):
            yield what, 'cuts', put('cut_list.csv', ok, first_line=wrong)
    yield 'a part missing in the cut list', 'cuts', drop('cut_list.csv', lambda r: True)

    def early(F):
        R = F['sequence.csv']
        near = [
            i
            for i, r in enumerate(R)
            if i > (0 if t.order else 3) and R[i - 1]['part'] in r['fastened_to'].split(' + ')
        ]
        i = next((i for i in near if R[i]['screw_rows']), near[0])
        R[i - 1], R[i] = {**R[i], 'step': R[i - 1]['step']}, {**R[i - 1], 'step': R[i]['step']}

    yield 'a part is mounted on one that comes later', 'sequence', early
    yield 'a step is missing', 'sequence', drop('sequence.csv', lambda r: r['do'] == 'mount')
    yield 'a screw that nobody puts in', 'sequence', put(
        'sequence.csv', lambda r: ' ' in r['screw_rows'], screw_rows=lambda r: r['screw_rows'].rsplit(' ', 1)[0]
    )
    yield 'the wrong torque', 'sequence', put('sequence.csv', lambda r: r['torque_Nm'], torque_Nm='9.9')
    other = {a: next(b for b, (k, w) in SIDES.items() if (k, -w) == SIDES[a]) for a in SIDES}

    def through(F):
        if len(F['sequence.csv']) < 2:
            raise StopIteration  # one part alone may come from any side
        for q in F['sequence.csv']:
            q['comes_from'] = other.get(q['comes_from'], '')

    yield 'the parts come in from the wrong side', 'sequence', through

    def moved(R, i, j):
        R.insert(j, R.pop(i))
        for n, r in enumerate(R, 1):
            r['step'] = str(n)

    def steps(R, pair):
        return [next(n for n, r in enumerate(R) if x in (r['part'], *r['with_parts'].split(' + ')) and r['where'] == 'cell') for x in pair]  # fmt: skip

    after = [(r['part'], r['other']) for r in table(H / 'inputs/cell_order.csv') if r['cell'] == t.name and r['rule'] == 'after']  # fmt: skip
    R = F['sequence.csv']
    for pair in [p for p in after if len(set(steps(R, p))) == 2][:1]:
        yield 'a part goes in before the one that has to be there first', 'sequence', lambda F: moved(F['sequence.csv'], *steps(F['sequence.csv'], pair))  # fmt: skip
    for pair in [p for p in after if len(set(steps(R, p))) == 1][:1]:

        def late(F):  # the group is put together without it, and it is added at the end
            R = F['sequence.csv']
            i = next(n for n, r in enumerate(R) if r['part'] == pair[1])
            j = next(n for n, r in enumerate(R) if pair[1] in r['with_parts'].split(' + '))
            R[j]['with_parts'] = ' + '.join(x for x in R[j]['with_parts'].split(' + ') if x != pair[1])
            moved(R, i, j)

        yield 'on the bench a part is added too late', 'sequence', late
    if any(r['weight'] == '2' for r in F['open_points.csv']):
        two = lambda r: r['weight'] == '2'
        yield 'an open point for which nothing waits', 'points', put('open_points.csv', two, gate='')
        yield 'an open point that nobody settles', 'points', put('open_points.csv', two, person='somebody')
        yield 'an open point without a way out', 'points', put('open_points.csv', two, fallback='')
        yield 'a gate at a part that this cell has not', 'points', put(
            'open_points.csv', two, gate='mount Moon, step 3'
        )
    if any(r['gate'].startswith('mount') for r in F['open_points.csv']):
        yield 'a gate at a step after the part is mounted', 'points', put('open_points.csv', lambda r: r['gate'].startswith('mount'), gate=lambda r: r['gate'] + '9')  # fmt: skip
    if any(r['gate'].startswith('task') for r in F['open_points.csv']):
        yield 'a gate at a task that nobody planned', 'points', put('open_points.csv', lambda r: r['gate'].startswith('task'), gate='task Holiday')  # fmt: skip
    cast = next((n for n, r in enumerate(R) if r['do'] == 'pour'), None)
    if cast:
        yield 'a bed is poured before its inserts lie in the mould', 'sequence', lambda F: moved(F['sequence.csv'], cast, next(n for n, r in enumerate(R) if r['do'] == 'set in the mould'))  # fmt: skip
        yield 'the inserts are put into a bed that is poured already', 'sequence', put('sequence.csv', lambda r: r['do'] == 'set in the mould', do='pour in')  # fmt: skip
    fill = next((n for n, r in enumerate(R) if r['do'] == 'pour in' and any(q['do'] == 'weld on' and q['fastened_to'] == r['fastened_to'] for q in R[:n])), None)  # fmt: skip
    if fill:
        yield 'a tube is filled before its seams are welded', 'sequence', lambda F: moved(F['sequence.csv'], fill, next(n for n, r in enumerate(R) if r['do'] == 'weld on' and r['fastened_to'] == R[fill]['fastened_to']))  # fmt: skip
    yield 'the wrong key', 'sequence', put('sequence.csv', lambda r: r['tool'], tool='hex key 9')

    def blind(F):
        r = next(r for r in F['open_points.csv'] if r['kind'] == 'no key reaches')
        rows = re.findall(r'row (\d+)', r['place'])
        F['open_points.csv'].remove(r)
        for q in F['sequence.csv']:
            if set(rows) & set(q['screw_rows'].split()):
                q['key_reaches'], q['key_way'] = 'yes', 'long arm in the screw'

    if any(r['kind'] == 'no key reaches' for r in F['open_points.csv']):
        yield 'a screw that no key reaches is called good', 'sequence', blind
    fit = lambda r: re.search(r' [HNG]\d, ', r['what'])
    if t.name not in ORDERS:
        yield 'a wrong limit in the measuring list', 'inspection', put(
            'inspection.csv', fit, upper_mm=more('upper_mm', 0.01)
        )
        yield 'a fit that nobody measures', 'inspection', drop('inspection.csv', fit)
    # two rails side by side have equal rows, and a rail may lie on two parts: one whose name stands in a single row
    seats = [r['what'] for r in F['inspection.csv'] if 'face under' in r['what']]
    once = [
        w for w in seats if any(sum(n in v for v in seats) == 1 for n in re.findall(r'(?:under|,) ([A-Z][^,]*)', w))
    ]
    if once:
        yield 'a rail seat that nobody measures', 'inspection', drop('inspection.csv', lambda r: r['what'] == once[0])
    known = 'rail holes do not match', 'thread too short', 'screw too long'
    if any(r['kind'] in known for r in F['open_points.csv']):
        yield 'a problem kept quiet', 'points', drop('open_points.csv', lambda r: r['kind'] in known)
    shut = lambda r: r['kind'] == 'clamp without a slit'
    if any(shut(r) for r in F['open_points.csv']):
        yield 'a clamp that cannot close, kept quiet', 'points', drop('open_points.csv', shut)
    if any(r['kind'].startswith('question for a') for r in F['open_points.csv']):
        yield 'a question for a maker kept quiet', 'points', drop(
            'open_points.csv', lambda r: r['kind'].startswith('question for a')
        )
        yield 'a question that names nobody to ask', 'points', put(
            'open_points.csv', lambda r: r['kind'].startswith('question for a'), proposal='Ask somebody'
        )
    if F['open_points.csv']:
        yield 'an open point without a proposal', 'points', put('open_points.csv', lambda r: True, proposal='')
    here = lambda f, find: any(find(r) for r in F[f])
    ours = lambda r: r['holes_in'] in t.by
    if here('marked.csv', ours):
        yield 'a hole to mark that nobody lists', 'fixings', drop('marked.csv', ours)
        yield 'too few holes to mark', 'fixings', put('marked.csv', ours, how_many=more('how_many', 1))
        yield 'a wrong wall behind a marked hole', 'fixings', put(
            'marked.csv', ours, free_behind_mm=more('free_behind_mm', 3)
        )
        yield 'a marked hole with the wrong drill', 'fixings', put('marked.csv', ours, drill_mm=more('drill_mm', 0.5))
    blind_ = lambda r: ours(r) and r['hole'] == 'thread' and r['hole_deep_mm'] != 'through'
    if here('marked.csv', blind_):
        yield 'a marked hole that comes out', 'fixings', put(
            'marked.csv', blind_, hole_deep_mm=lambda r: r['free_behind_mm']
        )
    out_ = lambda r: ours(r) and r['hole_deep_mm'] == 'through'
    if here('marked.csv', out_):
        yield 'nobody says where a marked hole comes out', 'fixings', put('marked.csv', out_, behind='')
    shelf = lambda r: r['holes_in'].startswith('shelf panel')
    if here('marked.csv', shelf):
        yield 'a hole in the shelf that nobody lists', 'fixings', drop('marked.csv', shelf)
        yield 'a hole in the shelf beside the hole of the part', 'fixings', put('marked.csv', shelf, face=lambda r: re.sub(rf'x ({NUM})', lambda m: f'x {float(m[1]) + 3:g}', r['face'], count=1))  # fmt: skip
        yield 'the wrong drill for a hole in the shelf', 'fixings', put(
            'marked.csv', shelf, drill_mm=more('drill_mm', 1)
        )
        yield 'a screw into the shelf that is too short', 'fixings', put('marked.csv', shelf, long_mm='6')
        yield 'a screw into the shelf that is too long', 'fixings', put(
            'marked.csv', lambda r: shelf(r) and r['hole'] != 'clear', long_mm='60'
        )
    frame = lambda r: r['holes_in'].endswith('of the frame')
    if here('marked.csv', frame):
        yield 'a hole in the frame that nobody lists', 'fixings', drop('marked.csv', frame)
        yield 'a hole in the frame beside the hole of the part', 'fixings', put('marked.csv', frame, face=lambda r: re.sub(rf'x ({NUM})', lambda m: f'x {float(m[1]) + 3:g}', r['face'], count=1))  # fmt: skip
        yield 'the wrong drill for a hole in the frame', 'fixings', put(
            'marked.csv', frame, drill_mm=more('drill_mm', 1)
        )
        yield 'a screw into the frame that is too short', 'fixings', put('marked.csv', frame, long_mm='4')
        yield 'a hole in a bar of the frame that stands elsewhere', 'fixings', put('marked.csv', frame, holes_in='edge standard 30 of the frame')  # fmt: skip
    for kind, other in (('thread', 'rivet nut'), ('rivet nut', 'thread')):
        if here('marked.csv', lambda r: shelf(r) and r['hole'] == kind):
            yield f'a {other} where the shelf takes a {kind}', 'fixings', put('marked.csv', lambda r: shelf(r) and r['hole'] == kind, hole=other)  # fmt: skip
    if F['welds.csv']:
        yield 'a seam that is missing', 'fixings', drop('welds.csv', lambda r: True)
        yield 'a seam thicker than the wall allows', 'fixings', put('welds.csv', lambda r: True, throat_mm='15')
        yield 'a seam longer than the two parts touch', 'fixings', put('welds.csv', lambda r: True, length_mm='99999')
    yield 'a wrong number in the README', 'readme', lambda F: F.update(
        {'README.md': re.sub(r'\*\*(\d+) points', lambda m: f'**{int(m[1]) + 7} points', F['README.md'])}
    )


def cell_faults(t):
    """The cell has changed and nobody has made the files again."""

    def screw(T):
        r = next(r for r in T['screws'] if r['way'].split()[2] != '0')
        r['x'] = str(float(r['x']) + 2)
        return r['parts'].split(' + ')

    def part(T):
        T['parts'].append({**next(r for r in T['parts'] if r['make'] == 'mill'), 'no': '9999', 'name': 'New plate'})
        T['shapes'].append({**next(r for r in T['shapes'] if r['shape'] == 'box'), 'name': 'New plate'})
        return ['New plate']

    def longer(T):
        mill = next(
            r['name']
            for r in T['parts']
            if r['name'] in {p.name for p in t.made}
            and r['make'] == 'mill'
            and sum(q['name'] == r['name'] and q['what'] == 'add' for q in T['shapes']) == 1
        )
        r = next(r for r in T['shapes'] if r['name'] == mill and r['what'] == 'add')
        r['z1'] = str(float(r['z1']) + 1.5)
        return [mill]

    def loose(T):
        joined = [set(r['parts'].split(' + ')) for r in T['screws']]
        r = next(
            r
            for r in T['held']
            if not NAMED.search(r['how'])
            and not any({r['part'], r['by']} <= q for q in joined)
            and any(p.name == r['part'] and p.make != 'buy' for p in t.items)
        )
        r['how'] = 'two M9'
        return [r['part']]

    def rib(T):
        """A hole into the shelf and its part move onto a rib."""
        x, a = rib.at
        for f in ('shapes',):
            for r in T[f]:
                if r['name'] == a:
                    r['x0'], r['x1'] = (str(float(r[k]) + x) for k in ('x0', 'x1'))
        return [a]

    def rivets(T):
        a, b = rivets.of
        r = next(
            r for r in T['shapes'] if r['name'] == b and r['what'] == 'cut' and r['r'] and near(float(r['r']), 1.65)
        )
        T['shapes'].remove(r)
        return [b]

    def high(T):
        for r in T['shapes']:
            if r['name'] == high.of and r['what'] == 'cut' and r['r'] and near(float(r['r']), 2.25):
                r['z0'], r['z1'] = (str(float(r[k]) + 12) for k in ('z0', 'z1'))
        return [high.of]

    if t.name in ORDERS:
        O = ORDERS[t.name]
        base, top = O['base'], O['top']
        row = lambda T, f, **k: next(r for r in T[f] if all(r[a] == b for a, b in k.items()))

        def turn(f, key, new, out, **k):
            return lambda T: row(T, f, **k).update({key: new}) or [out]

        def beside(T):
            k, was, r0, r1 = O['groove']
            r = row(T, 'shapes', name=base, what='cut', **{f'{k}0': was})
            r[f'{k}0'], r[f'{k}1'] = r0, r1
            return [base]

        def screwed(T):
            r = next(r for r in T['screws'] if r['parts'] == f'{top} + {base}')
            r['x'] = str(float(r['x']) + 0.5)
            return [top, base]

        yield 'the grooves have another pitch', turn('patterns', 'step', O['step'], base, part=base, id='P1'), ('sheets', 'patterns')  # fmt: skip
        yield 'one column of threads more', turn('patterns', 'n', O['more'], base, part=base, id='P2'), ('patterns',)
        yield 'the columns of threads begin at another place', turn('patterns', 'x', O['x'], base, part=base, id='P2'), ('patterns',)  # fmt: skip
        yield 'threads as short as they were before', turn('patterns', 'thread_mm', '13', base, part=base, id='P2'), ('patterns',)  # fmt: skip
        yield 'a groove of the shapes beside its row', beside, ('patterns',)
        yield 'a screw of a bar beside its thread', screwed, ('holes',)
        yield 'the workshop makes more bars', turn('make', 'pieces', O['pieces'], top, part=top), ('sheets', 'cuts')
        yield 'another steel for the bars', turn('make', 'grade', 'C60+QT', top, part=top), ('sheets',)
        yield 'a section at another place', turn('details', 'cut', O['section'][1], base, title=O['section'][0]), ('patterns',)  # fmt: skip
        yield 'a part has become 1.5 mm longer', longer, ('sheets',)
        return
    yield 'a new fixing in words only', loose, ('fixings',)
    R = [r for r in table(H / 'inputs/cell_fixings.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
    pair = lambda kinds: next(((h['part'], h['by']) for r in R if r['way'] == 'holes' and r['hole'] in kinds for h in t.held if fnmatch.fnmatchcase(h['part'], r['part']) and fnmatch.fnmatchcase(h['by'], r['by'])), None)  # fmt: skip
    if pair(('rivet',)):
        rivets.of = pair(('rivet',))
        yield 'a hole for a rivet missing in one sheet', rivets, ('fixings',)
    if pair(('rear bar',)):
        high.of = pair(('rear bar',))[0]
        yield 'a hole for the rear edge of a panel 12 mm too high', high, ('fixings',)
    if pair(('shelf', 'from below')):
        rib.at = 7.0, pair(('shelf', 'from below'))[0]
        yield 'a part on the shelf has moved by 7 mm', rib, ('fixings',)
    yield 'a screw has moved by 2 mm', screw, ('sheets', 'holes')
    yield 'a new part has no sheet', part, ('sheets', 'cuts', 'sequence')
    yield 'a part has become 1.5 mm longer', longer, ('sheets',)


def test(name):
    t = Tables(name)
    F, pdf = read(name)
    S = pages(fitz.open(stream=pdf, filetype='pdf'))
    W = World(t)
    group = dict(
        holes=lambda t, F: holes(t, F, S), cuts=lambda t, F: cuts(t, F, S), sequence=lambda t, F: sequence(t, F, S, W),
        inspection=lambda t, F: inspection(t, F, S), points=points, fixings=lambda t, F: fixings(t, F, S, W), readme=lambda t, F: readme(t, F, S),
        patterns=lambda t, F: patterns(t, F, S),
    )  # fmt: skip
    before = {}

    def was(s):
        return before.setdefault(s.number, None) or before.__setitem__(s.number, set(sheet(t, s))) or before[s.number]

    for s in S:  # who is on which sheet, without looking at the drawings
        m = re.search(r'\d+ off\. Parts: (.*?)\. (?:Mass|\d)', s.said)
        s.group = [t.by.get(x.split(' ', 1)[1]) for x in m[1].split(', ')]
    base = {g: set(f(t, F)) for g, f in group.items()}
    out = []
    for what, s, change in drawn_faults(S, t):
        doc = fitz.open(stream=pdf, filetype='pdf')
        if not change(doc):
            out.append((what, []))
            continue
        new = fitz.open(stream=doc.tobytes(), filetype='pdf')
        some = [new[s.number - 1]]
        while some[-1].number + 1 < len(new) and ', continued' in new[some[-1].number + 1].get_text():
            some.append(new[some[-1].number + 1])
        q = pages(some)[0]
        bad = set(sheet(t, q)) - was(s)
        if t.order:
            q.group, q.number = s.group, s.number
            bad |= set(patterns(t, F, [q if x is s else x for x in S])) - base['patterns']
        out.append((what, sorted(bad)))
    doc = fitz.open(stream=pdf, filetype='pdf')
    more = [', continued' in q.get_text() for q in doc] + [False]
    alone = [
        i for i in range(min(3, len(doc) - 2), len(doc) - 1) if not more[i] and not more[i + 1]
    ]  # the last page has the notes
    if len(doc) > 1 and alone:  # the tool clip has one sheet
        doc.delete_page(alone[0])
        again = pages(fitz.open(stream=doc.tobytes(), filetype='pdf'))
        for q in again:
            q.group = next(s.group for s in S if s.title == q.title)
        out.append(('a sheet is missing', whole(t, again)))
    for what, g, change in list_faults(t, F):
        G = {k: [dict(r) for r in v] if isinstance(v, list) else v for k, v in F.items()}
        try:
            change(G)
        except (StopIteration, IndexError):
            out.append((what, None if t.name in SMALL else []))
            continue
        out.append((what, sorted(set(group[g](t, G)) - base[g])))
    for what, change, look in cell_faults(t):
        hit = []
        try:
            u = Tables(name, lambda T: hit.extend(change(T)))
        except (StopIteration, IndexError):
            out.append((what, None if t.name in SMALL else []))
            continue
        V = World(u)
        V.memo = W.memo  # only the new part is not in these, and no screw belongs to it
        bad = []
        for g in look:
            if g == 'sheets':
                keep = [s.group for s in S]
                bad += [x for s in S if {q.name for q in s.group} & set(hit) for x in set(sheet(u, s)) - was(s)]
                bad += set(whole(u, S)) - set(whole(t, S))
                for s, q in zip(S, keep):
                    s.group = q
            else:
                bad += set(sequence(u, F, S, V) if g == 'sequence' else group[g](u, F)) - base[g]
        out.append((what, sorted(bad)))
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    todo = [a for a in sys.argv[1:] if not a.startswith('--')] or CELLS
    if '--test' in sys.argv:
        good = total = 0
        with cf.ProcessPoolExecutor(min(2, len(todo))) as ex:
            for name, L in zip(todo, ex.map(test, todo)):
                none = [what for what, b in L if b is None]
                L = [x for x in L if x[1] is not None]
                if none:
                    print(f"{name}: nothing here that could have these faults: {', '.join(none)}")
                print(f'{name}: {sum(bool(b) for _, b in L)} of {len(L)} planted faults noticed', flush=True)
                for what, b in L:
                    print(f"    {'yes' if b else 'NO '} {what}" + (f'  ->  {b[0][:150]}' if b else ''), flush=True)
                good, total = good + sum(bool(b) for _, b in L), total + len(L)
        L = number_faults(cut_lists())
        [print(f"    {'yes' if b else 'NO '} {what}" + (f'  ->  {b[0][:150]}' if b else '')) for what, b in L]
        good, total = good + sum(bool(b) for _, b in L), total + len(L)
        print(f'planted faults noticed: {good} of {total}')
        return good != total
    n = 0
    with cf.ProcessPoolExecutor(min(2, len(todo))) as ex:
        out = list(ex.map(check, todo))
    for name, G in zip(todo, out):
        n += sum(map(len, G.values()))
        print(f'{name}: ' + ', '.join(f'{k} {len(v)}' for k, v in G.items()))
        for L in G.values():
            for x in L[:40]:
                print('   ', x)
    bad = numbers(L := cut_lists())
    print(f'part numbers: {sum(map(len, L.values()))} in {len(L)} sets, {len(bad)} faults')
    [print('   ', x) for x in bad[:40]]
    return n + len(bad) > 0


if __name__ == '__main__':
    sys.exit(main())
