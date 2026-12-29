"""Reads the finished files in design/<cell>/build back and compares them with the tables of the cell. Shares no code with cellsheets.py and its helpers.

    python cellsheetcheck.py             all four cells
    python cellsheetcheck.py Gauge       one cell
    python cellsheetcheck.py --test      plants faults, each has to be noticed

sheets      every made part on one page with the right number, material, mass and size. Every screw hole, thread, bore and slot in the table at its place, with a red cross on the
            drawing, and no line in the table that the cell does not know. The outline is drawn where the shapes have their edge, in all three views. No text beside the page
holes       the list has each hole of each screw and each bore once             cuts      stock is bigger than the part, enough mass, a maker that exists on the first day
sequence    each part, screw and fixing once, nothing that comes later is needed, torque, tool, the key and the way in of each part are tried again with own geometry
inspection  each fit has a line with the limits of ISO 286                       points    problems found again in another way have to be on the list
fixings     every fixing in words is a screw of the cell, a hole that is drawn, a line in marked.csv or a text on the sheet. The room behind each marked hole is measured again, and
            each seam in welds.csv
"""

import collections as C, concurrent.futures as cf, csv, fnmatch, io, json, math, pathlib, re, sys, types

sys.dont_write_bytecode = True
import cellsets
import fitz
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
CELLS = *cellsets.ALL, 'Linear'
FILES = 'open_points.csv', 'cut_list.csv', 'holes.csv', 'inspection.csv', 'sequence.csv'
SOME = 'marked.csv', 'welds.csv'  # a cell without a weld has no such file
FREE = {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9, 10: 11}  # ISO 273, medium
CORE = {3: 2.5, 4: 3.3, 5: 4.2, 6: 5, 8: 6.8, 10: 8.5}
HEADS = {3: 6.5, 4: 8, 5: 10, 6: 11, 8: 15, 10: 18}  # pocket for a cylinder head
HEX = {3: (2.5, 58, 20), 4: (3, 66, 23), 5: (4, 74, 29), 6: (5, 85, 33), 8: (6, 96, 38), 10: (8, 108, 44)}
NM = dict(alu={3: 1.0, 4: 2.4, 5: 4.8, 6: 8.2}, steel={3: 1.2, 4: 2.8, 5: 5.5, 6: 9.5, 8: 23})
WEIGHT = {
    'EN': 2.7,
    'S2': 7.85,
    'C4': 7.85,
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


class Item:
    def __init__(s, r):
        s.__dict__.update(no=int(r['no']), name=r['name'], make=r['make'], material=r['material'], note=r['note'])
        s.plus, s.minus, s.ends, s.kept = [], [], None, None

    def done(s):
        s.lo, s.hi = np.min([q.lo for q in s.plus], 0), np.max([q.hi for q in s.plus], 0)
        s.corner = s.lo

    def metal(s, P, e=0.0):
        out = np.zeros(len(P), bool)
        near = ((P > s.lo - 1e-9) & (P < s.hi + 1e-9)).all(1)
        Q = P[near]
        if len(Q):
            m = np.zeros(len(Q), bool)
            for q in s.plus:
                m |= q.within(Q, e)
            for q in s.minus:
                m &= ~q.within(Q, -e)
            out[near] = m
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
            P = []
            for n, q in enumerate(s.plus + s.minus):
                i, j = [v for v in range(3) if v != k]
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
            on = s.metal(up) | s.metal(down)
            lo[k], hi[k] = P[on, k].min(), P[on, k].max()
        return lo, hi

    def volume(s, holes=(), n=150000):
        """Boxes exactly, cell by cell between all their faces. With rounds by random points inside each shape, each counted once where shapes overlap."""
        if not any(q.round for q in s.plus + s.minus):
            Z = [
                sorted({float(v) for q in s.plus + s.minus for v in (q.a[k], q.b[k]) if s.lo[k] <= v <= s.hi[k]})
                for k in range(3)
            ]
            M = [(np.array(z[1:]) + np.array(z[:-1])) / 2 for z in Z]
            on = s.metal(np.array(np.meshgrid(*M, indexing='ij')).reshape(3, -1).T)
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
            out = np.zeros(n, bool)
            for c in s.minus:
                out |= c.within(P)
            for k, c, a, b, d in holes:
                o = [i for i in range(3) if i != k]
                out |= (P[:, k] > a) & (P[:, k] < b) & (np.hypot(P[:, o[0]] - c[o[0]], P[:, o[1]] - c[o[1]]) < d / 2)
            part = float(np.mean((~out) / np.maximum(times, 1)))
            if n < 1e6 and 0 < part < 0.1:  # thin walls: few of the points hit metal
                return s.volume(holes, 20 * n)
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


class Tables:
    def __init__(s, name, change=None):
        s.name = name
        T = {f: table(H / name / 'data' / f'{f}.csv') for f in ('parts', 'shapes', 'screws', 'held', 'around')}
        if change:
            change(T)
        s.items = [Item(r) for r in T['parts']]
        s.by = {p.name: p for p in s.items}
        for r in T['shapes']:
            (s.by[r['name']].plus if r['what'] == 'add' else s.by[r['name']].minus).append(Body(r))
        [p.done() for p in s.items]
        s.bolts = [Bolt(i, r) for i, r in enumerate(T['screws'], 1)]
        s.held = T['held']
        for b in s.bolts:
            b.grips = {r['part'] for r in s.held if len(b.names) == 1 and r['by'] == b.names[0]}
            b.grips |= {r['by'] for r in s.held if len(b.names) == 1 and r['part'] == b.names[0]}
        s.walls = [[float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1')] for r in T['around']]
        s.facts = table(H / 'inputs/cell_bought.csv')
        s.made = [p for p in s.items if p.make != 'buy']
        s.holes = C.defaultdict(list)
        [s.follow(b) for b in s.bolts]

    def follow(s, b):
        """Where the middle line of a screw runs in the metal of its parts: holes it needs, in the world."""
        T = (
            np.arange(-1.0, b.sink + b.long + 60, 0.02) + 0.0073
        )  # never just on the face where two bodies of one part touch
        P = b.at + np.outer(T, b.way)
        b.span = {}
        reach = -1.0
        slit = len(b.names) == 1  # head and thread in one part, with a slit between them
        walk = b.names * 2 if slit else b.names
        for n, name in enumerate(walk):
            last = n == len(walk) - 1
            on = s.by[name].metal(P)
            e = np.diff(np.concatenate([[0], on.astype(int), [0]]))
            R = [(T[a], T[z - 1]) for a, z in zip(np.nonzero(e > 0)[0], np.nonzero(e < 0)[0])]
            R = [q for q in R if q[1] - q[0] > 0.1 and q[0] < b.sink + b.long and q[1] > reach]
            if not R:
                continue
            if last or slit:
                R = R[:1]
            b.span[name] = R
            reach = R[-1][1] + (0.05 if slit else -0.05)
            for a, z in R:
                if last:
                    s.holes[name].append(dict(kind='thread', bolt=b, a=a, z=z, tip=b.sink + b.long))
                    continue
                if n == 0 and b.sink > 0.05 and a < b.sink - 0.05:
                    s.holes[name].append(dict(kind='counterbore', bolt=b, a=a, z=min(z, b.sink)))
                    a = b.sink
                if z - a > 0.05:
                    s.holes[name].append(dict(kind='clearance', bolt=b, a=a, z=z))


# ---------------------------------------------------------------- the drawings, read back


class Page:
    """What one page says and shows."""

    def __init__(s, page):
        s.number = page.number + 1
        s.rows, s.other, s.text, s.off, s.title = [], [], [], [], ''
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
        s.black, s.red = [], []
        for d in page.get_drawings():
            c, wide = d['color'], d['width'] or 0
            for q in d['items']:
                if q[0] != 'l':
                    continue
                e = (q[1].x, q[1].y, q[2].x, q[2].y)
                if c and max(c) < 0.01 and wide > 0.6:
                    s.black.append(e)
                elif c and c[0] > 0.6 and c[1] < 0.1:
                    s.red.append(e)
        s.black, s.red = np.array(s.black).reshape(-1, 4), np.array(s.red).reshape(-1, 4)


def o_top(rest):
    return rest[0][1] < 40


def pages(doc):
    """Pages that belong together, by the title."""
    out = []
    for p in doc:
        q = Page(p)
        if q.title.endswith(', continued') and out and out[-1].title == q.title[: -len(', continued')]:
            out[-1].rows += q.rows
            out[-1].other += q.other
            out[-1].off += q.off
        else:
            out.append(q)
    return out


def near(a, b, e=0.06):
    return abs(a - b) <= e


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
    if not m or int(m[1]) != len(group):
        say('the quantity does not fit the parts')
    s.group = [t.by.get(n) for _, n in group]
    if any(q is None or q.no != int(no) for q, (no, _) in zip(s.group, group)):
        return bad + [f'sheet {s.number}: a part that the cell does not have']
    if not s.said.startswith(f'{s.title} {p.material}'):
        say(f'material {p.material} is not on it')
    # equal parts have equal shapes
    form = lambda q: sorted(
        (b.round, *np.round(np.concatenate([b.a - q.lo, b.b - q.lo]), 2) + 0.0, b.r, b.inner, w)
        for w, L in ((1, q.plus), (0, q.minus))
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
    kg = p.volume(cuts) * weight(p.material) * 1e-6
    m = re.search(rf'Mass ({NUM}(?:e-\d+)?) kg', s.said)
    if not m or abs(float(m[1]) - kg) > 0.025 * kg + 0.0005:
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
            [(c, c.r) for c in q.minus if c.round]
            + [(c, c.inner) for c in q.plus if c.round and c.inner]
            + [(c, -c.r) for c in q.plus if c.round]
        )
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
            if seen and not fit:
                say(f"no line for the {'bore' if r > 0 else 'round'} Ø{2 * abs(r):g} along {'xyz'[c.axis]}")
        for c in q.minus:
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
        {round(float(v), 3) for q in p.plus + p.minus for v in (q.lo[k], q.hi[k])} | {float(lo[k]), float(lo[k] + L[k])}
    )
    z = [v for v in z if lo[k] <= v <= lo[k] + L[k]]
    deep = {(a + b) / 2 for a, b in zip(z, z[1:])}
    if any(q.round for q in p.plus + p.minus):  # a round has its widest place anywhere between two faces
        deep |= {v + e for v in z for e in (-0.03, 0.03)} | {
            float(v)
            for q in p.plus
            if q.round
            for v in np.linspace(q.lo[k] + 0.05, q.hi[k] - 0.05, 241 if q.inner or len(p.minus) else 41)
        }
    deep = sorted(deep)
    out = []
    for along, across in ((i, j), (j, i)):
        for c in g.uniform(0.02, 0.98, 6) * L[across]:
            T = np.linspace(-0.01 * L[along], 1.01 * L[along], 400)
            P = np.zeros((len(T) * len(deep), 3))
            P[:, along], P[:, across], P[:, k] = (
                np.tile(lo[along] + T, len(deep)),
                lo[across] + c,
                np.repeat(deep, len(T)),
            )
            on = p.metal(P).reshape(len(deep), -1).any(0)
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
    return [f'{p.name}: on {n[p.name]} sheets' for p in t.made if n[p.name] != 1] + [
        f'{q}: a bought part has a sheet' for q in n if t.by[q].make == 'buy'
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
        for c in p.minus:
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
            if not G and p.metal(P).mean() > 0.1:
                bad.append(f'holes.csv: no bore Ø{2 * c.r:g} in {p.name}')
            for q in t.items:  # what sits in it decides whether it needs a fit
                if q.make == 'buy' and 'bearing' in q.material and q.plus[0].round and q.plus[0].axis == c.axis and all(near(q.plus[0].a[k], c.a[k]) for k in o) and -0.06 < c.r - q.plus[0].r <= 0.06 and min(q.hi[c.axis], c.hi[c.axis]) - max(q.lo[c.axis], c.lo[c.axis]) > 1:  # fmt: skip
                    if G and not any(r['fit'] for r in G):
                        bad.append(f'holes.csv: the seat of {q.name} in {p.name} has no fit')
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
        if None in P or len(P) != int(r['pieces']):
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
        if buy < done * len(P) * 0.999:
            say(f'{buy} kg to buy is less than the finished parts')
        a = [float(r[k]) for k in ('thickness_or_diameter_mm', 'width_mm', 'length_mm') if r[k]]
        L = sorted(p.edge()[1] - p.edge()[0])
        if r['form'] in ('plate', 'flat') and any(x < y - 0.12 for x, y in zip(sorted(a), L)):
            say(f'blank {a} is smaller than the part {np.round(L, 2)}')
        if r['form'] == 'round' and (
            len(a) != 2 or a[1] < L[2] - 0.12 and a[1] < L[0] or a[0] < sorted(L)[1] - 0.12 and a[0] < L[2] - 0.12
        ):
            say(f'bar {a} is smaller than the part {np.round(L, 2)}')
        if r['form'] == 'sheet' and (
            a[0] < L[0] - 0.12 and len(p.plus) == 1 and not p.minus or a[1] * a[2] < 0.98 * L[1] * L[2]
        ):
            say(f'sheet {a} is smaller than the part')
        if not r['first_line'] or re.search(r'cell|H-|N\d\d', r['first_line']):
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


class World:
    """Tries the key on a screw while certain parts are there."""

    def __init__(s, t):
        s.t, s.memo, s.roads, s.dots = t, {}, {}, {}
        s.lo, s.hi = np.array([p.lo for p in t.items]), np.array([p.hi for p in t.items])
        s.walls = np.array(t.walls) if t.walls else np.zeros((0, 6))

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
    rules = [r for r in table(H / 'inputs/cell_order.csv') if fnmatch.fnmatchcase(t.name, r['cell'])]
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
        if not on and r['do'] != 'lay down':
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
            hit = road(world, names, group - set(names), r['comes_from'])
            if hit:
                say(f"cannot come from {r['comes_from']}, {' and '.join(sorted(hit)[:4])} in the way")
        elif r['do'] != 'lay down' and r['part'] not in shut:
            say('no way in is named, and open_points.csv does not say so')
        rows = [int(x) for x in r['screw_rows'].split()]
        screws.update(rows)
        nm, tools, free, text = set(), set(), 0, C.Counter()
        for i in rows:
            if not 1 <= i <= len(t.bolts):
                say(f'no screw {i}')
                continue
            b = t.bolts[i - 1]
            text[b.text] += 1
            if any(x not in group for x in b.names):
                say(f'screw {i} needs {[x for x in b.names if x not in group]}, which comes later')
            if not {*b.names, *b.grips} & set(names):
                say(f'screw {i} has nothing to do with it')
            q = t.by[b.names[-1]].material
            own = t.by[b.names[-1]].make != 'buy'
            hard = own and re.match(r'S\d|C\d', q) or not own and re.match(r'rail|block|S\d|C\d', q)
            nm.add(f"{NM['steel' if hard else 'alu'][b.m]:g}")
            tools.add(f'hex key {HEX[b.m][0]:g}')
            way = {k for k, L in world.tries(b).items() if any(not (x & group) for x in L)}
            free += i not in blocked
            if i not in blocked and not way:
                say(f'no key reaches screw {i}, and the list says one does')
            if i in blocked and way:
                say(f'the key reaches screw {i}, and the list says none does')
            if i not in blocked and not way & set(r['key_way'].split(', ')):
                say(f"screw {i} is reached by {' or '.join(way)} and not by {r['key_way']}")
        if text != C.Counter({m[1]: int(m[0]) for m in re.findall(r'(\d+) x (M\d+x[\d.]+)', r['screws'])}):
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
    bad += [f'sequence.csv: screw {b.i} is put in {screws[b.i]} times' for b in t.bolts if screws[b.i] != 1]
    bad += [
        f"sequence.csv: nobody holds {r['part']} on {r['by']}" for r in t.held if not ties[r['part'], r['by'], r['how']]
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
        need = (0.95 if last.make == 'buy' else 1.0 if re.match(r'[SC]\d', last.material) else 1.35) * b.m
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
BLIND = {3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25}  # pitch: the drill needs more depth than the thread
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


def on_the_line(t, F, M, bad, world):
    """Holes into the shelf and the floor. Every place must lie on a hole of the part, over metal that takes the screw, clear of the ribs, and a key must reach it."""
    P = panels()
    num = lambda v: float(v) if re.fullmatch(NUM, v or '') else -1.0
    for n, r in enumerate(M, 1):
        if r['holes_in'] in t.by or r['marked_from'] not in t.by:
            continue
        say = lambda x: bad.append(f"marked.csv {r['no']} {r['marked_from']}: {x}")
        a, m = t.by[r['marked_from']], int(r['screw'][1:])
        at = [(float(x), k, float(v)) for x, k, v in re.findall(rf'x ({NUM}) ([yz]) ({NUM})', r['face'])]
        if len(at) != int(r['how_many']):
            say(f"{len(at)} places for {r['how_many']} holes")
        below = r['hole'] == 'clear'
        step = int(r['step'])
        there = {x for q in F['sequence.csv'] if int(q['step']) == step or int(q['step']) < step and q['where'] == 'cell' for x in [q['part'], *filter(None, q['with_parts'].split(' + '))]}  # fmt: skip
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
            n = len(bored(a, CORE[m] if kind == 'from below' else FREE[m], {'': None, 'rear bar': 1}.get(kind, 2)))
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
        if o.make != 'buy' and bare(f"{r['how_many']} holes {r['screw']} marked from {a.name}") not in text.get(
            o.name, ''
        ):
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
        steel = re.match(r'[SC]\d', o.material)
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
            P = [p for p in t.made if fnmatch.fnmatchcase(p.name, r['part'])]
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
    want = [f'**{W["1"]} points stop', f'- {W["2"]} points have', f'{W["3"]} are worth a look', f'{len(F["sequence.csv"])} steps to put {len(t.items)} parts', f'{len(F["inspection.csv"])} sizes to measure', f'{len(S)} sheets for {len(t.made)} parts', f'{len(F["open_points.csv"])} places', 'signed', 'Nothing has been built']  # fmt: skip
    bad += [f'README.md does not say "{w}"' for w in want if w not in x]
    bad += [
        f'README.md: {f} is not linked'
        for f in (*FILES, 'drawings.pdf', *(f for f in SOME if F[f]))
        if f'({f})' not in x
    ]
    if re.search('[\u2013\u2014]', x + ''.join(v for f in (*FILES, *SOME) for r in F[f] for v in r.values())):
        bad.append('a long dash in a file')
    return bad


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
    )
    return G


# ---------------------------------------------------------------- planted faults


def swap(doc, n, old, new):
    """Changes a text on page n of the drawing file itself."""
    page = doc[n]
    x = page.get_contents()[0]
    a = old.encode('latin-1').hex().encode()
    raw = page.read_contents()
    if a not in raw:
        return False
    doc.update_stream(x, raw.replace(a, new.encode('latin-1').hex().encode(), 1))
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
    doc.update_stream(page.get_contents()[0], raw[:i] + new + raw[j + len(end) :])
    return True


def no_line(block):
    """Takes the longest straight line out of a block."""
    L = re.findall(rb'[-.\d]+ [-.\d]+ m\n[-.\d]+ [-.\d]+ l\n(?=[-.\d]+ [-.\d]+ m|[-.\d]+ w)', block)

    def long(q):
        a = [float(v) for v in re.findall(rb'-?[\d.]+', q)]
        return math.dist(a[:2], a[2:])

    return block.replace(max(L, key=long), b'') if L else block


def first(S, pattern, where='rows'):
    return next(((s, r) for s in S for r in getattr(s, where) if re.search(pattern, r['what'])), (None, None))


def drawn_faults(S):
    """(what is wrong, page, change of the file)"""
    s, r = first(S, r'^M\d-6H')
    big = {'3': '4', '4': '5', '5': '6', '6': '8', '8': '6'}
    yield 'a thread one size too big on a sheet', s, lambda d: swap(
        d, s.number - 1, r['what'][:5], 'M' + big[r['what'][1]] + r['what'][2:5]
    )
    s2, r2 = first(S, r'^Ø[\d.]+ for M')
    k = min(r2['at'])
    a = f"{'xyz'[k]} {r2['at'][k]:g} "
    yield 'a hole 1 mm beside its place in the table', s2, lambda d: swap(
        d, s2.number - 1, a, f"{'xyz'[k]} {r2['at'][k] + 1:g} "
    )
    yield 'a clearance hole of the wrong size', s2, lambda d: swap(
        d, s2.number - 1, r2['what'], r2['what'].replace('Ø', 'Ø1')
    )
    yield 'a hole without a cross on the drawing', s2, lambda d: d.update_stream(
        d[s2.number - 1].get_contents()[0],
        d[s2.number - 1].read_contents().replace(b'.72 0 0 RG S', b'.45 .45 .45 RG S'),
    ) is None
    s3 = next(s for s in S if len(s.group) > 1)
    yield 'the wrong quantity', s3, lambda d: swap(d, s3.number - 1, f'{len(s3.group)} off', f'{len(s3.group) + 1} off')
    s4 = next(s for s in S if 'EN AW-6082' in s.said)
    yield 'the wrong material', s4, lambda d: swap(d, s4.number - 1, 'EN AW-6082', 'EN AW-5754')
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
    yield 'a hole missing in the list', 'holes', drop('holes.csv', lambda r: r['kind'] == 'thread')
    yield 'a hole 0.5 mm beside its place in the list', 'holes', put(
        'holes.csv', lambda r: r['kind'] == 'clearance' and r['way'][1] != 'x', x=more('x', 0.5)
    )
    yield 'a thread that is too short in the list', 'holes', put(
        'holes.csv', lambda r: r['kind'] == 'thread', thread_mm='1'
    )
    if any(r['fit'] in ('H6', 'N7') and r['who'] == 'make' and 'bearing' in r['use'] for r in F['holes.csv']):
        yield 'a bearing seat without a fit', 'holes', put(
            'holes.csv', lambda r: r['fit'] in ('H6', 'N7') and 'bearing' in r['use'], fit=''
        )
    yield 'a blank thinner than the part', 'cuts', put(
        'cut_list.csv',
        lambda r: r['form'] in ('plate', 'flat'),
        thickness_or_diameter_mm=more('thickness_or_diameter_mm', -1),
    )
    yield 'one piece too few', 'cuts', put('cut_list.csv', lambda r: int(r['pieces']) > 1, pieces=more('pieces', -1))
    yield 'the first cell makes itself', 'cuts', put(
        'cut_list.csv', lambda r: 'milling' in r['first_line'], first_line='mill cell'
    )
    yield 'too little material', 'cuts', put(
        'cut_list.csv', lambda r: float(r['buy_kg']) > 0.05, buy_kg=lambda r: f"{0.97 * float(r['finished_kg']):.4g}"
    )
    yield 'a part missing in the cut list', 'cuts', drop('cut_list.csv', lambda r: True)

    def early(F):
        R = F['sequence.csv']
        near = [i for i, r in enumerate(R) if i > 3 and R[i - 1]['part'] in r['fastened_to'].split(' + ')]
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
    yield 'a wrong limit in the measuring list', 'inspection', put(
        'inspection.csv', fit, upper_mm=more('upper_mm', 0.01)
    )
    yield 'a fit that nobody measures', 'inspection', drop('inspection.csv', fit)
    if any('face under' in r['what'] for r in F['inspection.csv']):
        yield 'a rail seat that nobody measures', 'inspection', drop(
            'inspection.csv', lambda r: 'face under' in r['what']
        )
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
            if r['make'] == 'mill' and sum(q['name'] == r['name'] and q['what'] == 'add' for q in T['shapes']) == 1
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
            and any(p['name'] == r['part'] and p['make'] != 'buy' for p in T['parts'])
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
    )  # fmt: skip
    before = {}

    def was(s):
        return before.setdefault(s.number, None) or before.__setitem__(s.number, set(sheet(t, s))) or before[s.number]

    for s in S:  # who is on which sheet, without looking at the drawings
        m = re.search(r'\d+ off\. Parts: (.*?)\. (?:Mass|\d)', s.said)
        s.group = [t.by.get(x.split(' ', 1)[1]) for x in m[1].split(', ')]
    base = {g: set(f(t, F)) for g, f in group.items()}
    out = []
    for what, s, change in drawn_faults(S):
        doc = fitz.open(stream=pdf, filetype='pdf')
        if not change(doc):
            out.append((what, None))
            continue
        new = fitz.open(stream=doc.tobytes(), filetype='pdf')
        some = [new[s.number - 1]]
        while some[-1].number + 1 < len(new) and ', continued' in new[some[-1].number + 1].get_text():
            some.append(new[some[-1].number + 1])
        out.append((what, sorted(set(sheet(t, pages(some)[0])) - was(s))))
    doc = fitz.open(stream=pdf, filetype='pdf')
    more = [', continued' in q.get_text() for q in doc] + [False]
    alone = [i for i in range(3, len(doc)) if not more[i] and not more[i + 1]]
    doc.delete_page(alone[0])
    again = pages(fitz.open(stream=doc.tobytes(), filetype='pdf'))
    for q in again:
        q.group = next(s.group for s in S if s.title == q.title)
    out.append(('a sheet is missing', whole(t, again)))
    for what, g, change in list_faults(t, F):
        G = {k: [dict(r) for r in v] if isinstance(v, list) else v for k, v in F.items()}
        change(G)
        out.append((what, sorted(set(group[g](t, G)) - base[g])))
    for what, change, look in cell_faults(t):
        hit = []
        u = Tables(name, lambda T: hit.extend(change(T)))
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
                print(f'{name}: {sum(bool(b) for _, b in L)} of {len(L)} planted faults noticed')
                for what, b in L:
                    print(f"    {'yes' if b else 'NO '} {what}" + (f'  ->  {b[0][:150]}' if b else ''))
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
    return n > 0


if __name__ == '__main__':
    sys.exit(main())
