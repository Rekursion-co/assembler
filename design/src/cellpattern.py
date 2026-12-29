"""Rows of equal holes, pockets and grooves that a part has too many of for a line each: the thread field of a pallet, the grooves of a bed. Read by cellparts.py and cellsheets.py.

data/patterns.csv says each of them once, as a rule. x y z is the first one: the lower corner of a box, or the middle of a hole where the tool goes in. Then there are n of them every
step, and m rows of these every step2. After each `families` pieces along the first way the shift begins again, so that columns can stand further back one after the other. What
lies beyond `until` falls away. way: the way of the tool. nm: torque of the screws in it, where the joint needs more than usual. The shapes and screws of the cell keep their places. Here they are found again in the rule, and one that is missing
in the shapes stops the program.
data/details.csv: sections at a larger scale that the sheet of a part shows. at: where it is cut, from ... to: the window in the two other directions. All in the drawing of the cell.
inputs/make.csv of a cell: what of it a workshop makes, and how many. The rest is there to show how it is used.
inputs/cell_limits.csv: limits that no fit and no slot gives, with the reason and what to do if a piece is outside. They go on the sheet and into the measuring list.
"""

import collections as C, csv, fnmatch, math, pathlib, sys

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
N = lambda v: f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) > 0.004 else '0'
BLUE, RED = (0, 0, 0.55), (0.72, 0, 0)


def some(p):
    return list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline=''))) if (H / p).exists() else []


def vec(t):
    return np.array([float(v) for v in t.split()]) if t else np.zeros(3)


class Pattern:
    def __init__(s, r):
        s.part, s.id, s.kind, s.what = r['part'], r['id'], r['kind'], r['what']
        s.first, s.size = np.array([float(r[k]) for k in 'xyz']), vec(r['size'])
        s.screw, s.dia, s.deep, s.thread = r['screw'], float(r['dia'] or 0), float(r['deep'] or 0), float(r['thread_mm'] or 0)  # fmt: skip
        s.head, s.sunk = float(r['head_dia'] or 0), float(r['head_deep'] or 0)
        s.nm = float(r['nm']) if r['nm'] else None
        s.way = vec(r['way'])
        s.k = int(np.argmax(np.abs(s.way)))
        n, m, s.fam = int(r['n']), int(r['m'] or 1), int(r['families'] or 1)
        s.n, s.m, s.step, s.step2, s.shift = n, m, vec(r['step']), vec(r['step2']), vec(r['shift'])
        s.until = (('xyz'.index(r['until'][0]), float(r['until'][1:])) if r['until'] else None)  # fmt: skip
        L = [s.first + i * s.step + j * s.step2 + (i % s.fam) * s.shift for i in range(n) for j in range(m)]
        s.at = [p for p in L if not s.until or p[s.until[0]] < s.until[1] + 0.001]
        s.box = bool(s.size.any())

    def volume(s):
        one = float(np.prod(s.size)) if s.box else math.pi / 4 * (s.dia**2 * s.deep + (s.head**2 - s.dia**2) * s.sunk)
        return one * len(s.at)

    def rule(s, org):
        """The line on the sheet, in the measures of the part."""
        T = [f'{s.id}: {len(s.at)} {s.what}.']
        a, p = s.first - org, 'xyz'
        far = np.max(s.at, 0) - org
        if s.box:
            T.append('Each is ' + ', '.join(f'{N(v)} along {p[k]}' for k, v in enumerate(s.size)) + '.')
            T.append('First ' + ', '.join(f'{p[k]} {N(a[k])} to {N(a[k] + s.size[k])}' for k in range(3)))
        else:
            o = [k for k in range(3) if k != s.k]
            T.append('First at ' + ' '.join(f'{p[k]} {N(a[k])}' for k in o))
        go = lambda v: ' and '.join(f'{N(abs(v[k]))} along {p[k]}' for k in range(3) if abs(v[k]) > 1e-6)
        T[-1] += f', then one every {go(s.step)}'
        if s.m > 1:
            T[-1] += f'. Rows of these every {go(s.step2)}'
        T[-1] += '.'
        if s.fam > 1:
            T.append(
                f'Each of these stands {go(s.shift)} further on than the one before it, and after {s.fam} the shift begins again at nothing'
                + (f', as long as {p[s.until[0]]} is not over {N(s.until[1] - org[s.until[0]])}.' if s.until else '.')
            )
        k = [k for k in range(3) if s.step[k] or s.step2[k] or s.shift[k]]
        T.append('Last ' + ' '.join(f'{p[v]} {N(far[v])}' for v in k) + '. Every place is in patterns.csv')
        return ' '.join(T)

    def sort(s):
        """What one of them is, for the list."""
        if s.box:
            return 'x'.join(N(v) for v in s.size)
        if s.thread:
            return f'{s.screw}-6H, thread {N(s.thread)} long, drill {N(s.dia)} x {N(s.deep)}'
        return f'Ø{N(s.dia)}' + (f' and Ø{N(s.head)} x {N(s.sunk)} for the head' if s.head else '') + f', {N(s.deep)} deep'  # fmt: skip


def patterns(name):
    return [Pattern(r) for r in some(f'{name}/data/patterns.csv')]


def take(cell):
    """Leaves only the parts in the cell that a workshop makes, if a table says which, and tells them how many."""
    R = some(f'{cell.name}/inputs/make.csv')
    for p in cell.parts:
        r = next((r for r in R if fnmatch.fnmatchcase(p.name, r['part']) and p.group == r['group']), None)
        if r:
            p.pieces, p.grade, p.stock = int(r['pieces']), r['grade'], r['stock']
    if R:
        cell.parts = [p for p in cell.parts if p.pieces]
    return R


def limits(name):
    return [r for r in some('inputs/cell_limits.csv') if fnmatch.fnmatchcase(name, r['cell'])]


def pull(cell):
    """Finds the pieces of every pattern in the shapes and holes of its part. The sheet shows them as one, in the order of assembly they stay what they are."""
    for s in cell.patterns:
        p = cell.by[s.part]
        p.patterns.append(s)
        for at in s.at:
            hit = 0
            if s.box:
                same = [q for q in p.cut if not q.rod and _same(p, q, at, s)]
                hit += len(same)
                for q in same:
                    q.row = s
            else:
                o = [k for k in range(3) if k != s.k]
                near = lambda c: max(abs(c[k] - at[k]) for k in o) < 0.02
                same = [q for q in p.cut if q.rod and q.k == s.k and near(q.c)]
                holes = [h for h in p.holes if h.k == s.k and near(h.c)]
                hit += len(same) + len(holes)
                for q in same:
                    q.row = s
                for h in holes:
                    _holds(cell, s, h)
                    h.screw.nm = s.nm or h.screw.nm
                    p.holes.remove(h)
            if not hit and s.box:
                sys.exit(f'{cell.name}, {p.name}, pattern {s.id}: the shapes have nothing at {at}')


def _same(p, q, at, s):
    """A box of the drawing may stick out of the part, so only what lies in the part counts."""
    in_ = lambda v: np.clip(v, p.lo, p.hi)
    return max(np.abs(in_(q.lo) - in_(at)).max(), np.abs(in_(q.hi) - in_(at + s.size)).max()) < 0.02


def _holds(cell, s, h):
    """Does the hole of the pattern do what the screw needs?"""
    if h.kind == 'thread' and (not s.thread or h.M != float(s.screw[1:]) or h.thread > s.thread + 0.001 or s.deep < s.thread + 1.5 * 0.8):  # fmt: skip
        sys.exit(f'{cell.name}, {s.part}, pattern {s.id}: {h.screw.text} needs a thread {N(h.thread)} long, the pattern has {N(s.thread)}')  # fmt: skip
    if h.kind == 'clear' and s.dia + 0.001 < h.d or h.kind == 'head' and s.sunk + 0.001 < h.b - h.a:
        sys.exit(f'{cell.name}, {s.part}, pattern {s.id}: too small for {h.screw.text}')


def places(cell, page):
    """patterns.csv of the sheets: every place, for the program of a machine."""
    out = []
    for p in cell.parts:
        for s in p.patterns:
            for i, at in enumerate(s.at, 1):
                a = at - p.org
                out.append(dict(part=p.name, page=page[p.name], pattern=s.id, piece=i, x=N(a[0]), y=N(a[1]), z=N(a[2]), way=' '.join(f'{v + 0.0:g}' for v in s.way), what=s.sort()))  # fmt: skip
    return [dict(no=i, **r) for i, r in enumerate(out, 1)]


# ---------------------------------------------------------------- on the sheet


def cells(solid, k, x, window):
    """A section across axis k at x: edges along the two other axes and which fields between them are metal. Rounds along k come back as circles."""
    i, j = [v for v in range(3) if v != k]
    A, B, rings = [], [], []

    def flat(q):
        """The rectangle that a body has in this section, or nothing."""
        kind, lo, hi, r, inner = q
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        if kind == 'box':
            return [(lo[i], hi[i], lo[j], hi[j])] if lo[k] < x < hi[k] else []
        a = int(np.argmax(hi - lo))
        if a == k:
            if lo[k] < x < hi[k]:
                rings.append((lo[i], lo[j], r))
            return []
        d = r * r - (x - lo[k]) ** 2
        if d <= 0:
            return []
        w, c = math.sqrt(d), ((lo[i] + hi[i]) / 2, (lo[j] + hi[j]) / 2)
        return [(lo[i], hi[i], c[1] - w, c[1] + w)] if a == i else [(c[0] - w, c[0] + w, lo[j], hi[j])]

    for q in solid['add']:
        A += flat(q)
    ring0 = len(rings)
    for q in solid['cut']:
        B += flat(q)
    u0, u1, v0, v1 = window
    clip = lambda L, a, b: sorted({a, b, *(v for v in L if a < v < b)})
    U = clip([v for q in A + B for v in q[:2]], u0, u1)
    V = clip([v for q in A + B for v in q[2:]], v0, v1)
    inside = lambda L, a, b: any(q[0] < a < q[1] and q[2] < b < q[3] for q in L)
    on = [[inside(A, (a + b) / 2, (c + d) / 2) and not inside(B, (a + b) / 2, (c + d) / 2) for c, d in zip(V, V[1:])] for a, b in zip(U, U[1:])]  # fmt: skip
    return U, V, np.array(on), rings[ring0:]


def whole(p):
    """The shape of a part with the pieces of its patterns, in the measures of the part."""
    out = dict(add=[list(q) for q in p.solid['add']], cut=[list(q) for q in p.solid['cut']])
    off = p.org - p.lo  # the solid counts from the corner of the shapes, the sheet from the corner that is left
    for L in out.values():
        for q in L:
            q[1], q[2] = list(np.array(q[1]) - off), list(np.array(q[2]) - off)
    for s in p.patterns:
        for at in s.at:
            a = at - p.org
            if s.box:
                b = a + s.size
                b[s.k], a[s.k] = (b[s.k], a[s.k] - 1) if s.way[s.k] > 0 else (b[s.k] + 1, a[s.k])
                out['cut'].append(['box', list(a), list(b), 0, 0])
                continue
            for d, t in ((s.dia, s.deep), (s.head, s.sunk)):
                if d:
                    out['cut'].append(['rod', list(a - s.way), list(a + t * s.way), d / 2, 0])
    return out


def draw(doc, n, p, F, sheets):
    """The pieces of the patterns in the three views of page n, and the sections above them."""
    import fitz

    L = F['size']
    sc = next((s for s, _ in sheets.SCALES if (L[0] + L[1]) * s * sheets.PT <= sheets.WIDE - 130 and (L[2] + L[1]) * s * sheets.PT <= sheets.HIGH - 130), None)  # fmt: skip
    if sc is None:
        sys.exit(f'{p.name}: too large for a sheet with patterns')
    k = sc * sheets.PT
    ox, oy = sheets.X0 + 38, sheets.Y1 - 44
    place = {(0, 2): (ox, oy), (0, 1): (ox, oy - L[2] * k - 62), (1, 2): (ox + L[0] * k + 58, oy)}
    sh = doc[n - 1].new_shape()
    for m, s in enumerate(p.patterns):
        i, j = [v for v in range(3) if v != s.k]
        x0, y0 = place[i, j]
        at = lambda a, b: fitz.Point(x0 + a * k, y0 - b * k)
        for q in s.at:
            a = q - p.org
            if s.box:
                sh.draw_rect(fitz.Rect(at(a[i], a[j] + s.size[j]), at(a[i] + s.size[i], a[j])))
            else:
                for d in filter(None, (s.dia, s.head)):
                    sh.draw_circle(at(a[i], a[j]), d / 2 * k)
        sh.finish(width=0.25, color=BLUE)
        a = s.at[max(-1 - 2 * m, -len(s.at))] - p.org  # not all at the same piece, and away from the name of the view
        c = at(a[i] + (s.size[i] / 2 if s.box else 0), a[j] + (s.size[j] if s.box else (s.head or s.dia) / 2))
        sh.draw_line(c, c + (6, -10))
        sh.finish(width=0.35, color=RED)
        sh.insert_text(c + (5, -12), s.id, fontsize=6.5, color=RED)
    x, y, row = ox, 48, 0
    top = place[0, 1][1] - L[1] * k - 34
    shape = whole(p)
    for t in p.details:
        a, place_ = 'xyz'.index(t['cut'][0]), float(t['cut'][1:]) - p.org['xyz'.index(t['cut'][0])]
        i, j = [v for v in range(3) if v != a]
        W = [float(v) for v in t['window'].split()]
        W = [W[0] - p.org[i], W[1] - p.org[i], W[2] - p.org[j], W[3] - p.org[j]]
        m = float(t['scale']) * sheets.PT
        w, h = (W[1] - W[0]) * m, (W[3] - W[2]) * m
        if x > ox and x + w > sheets.X0 + sheets.WIDE:
            x, y, row = ox, y + row, 0
        if y + h + 14 > top or x + w > sheets.X0 + sheets.WIDE:
            sys.exit(f"{p.name}: no room on the sheet for {t['title']}")
        sh.insert_text((x, y - 4), f"{t['title']}, section at {t['cut'][0]} {N(place_)}, scale {t['scale']}:1", fontsize=7, color=(0, 0, 0))  # fmt: skip
        U, V, on, rings = cells(shape, a, place_, W)
        at = lambda u, v: fitz.Point(x + (u - W[0]) * m, y + 6 + h - (v - W[2]) * m)
        for u in range(len(U) - 1):
            for v in range(len(V) - 1):
                if on[u][v]:
                    sh.draw_rect(fitz.Rect(at(U[u], V[v + 1]), at(U[u + 1], V[v])))
        sh.finish(width=0, color=None, fill=(0.9, 0.9, 0.93))
        g = np.pad(on, 1)
        for u in range(len(U)):  # an edge stands wherever metal ends, but not where the window ends
            for v in range(len(V) - 1):
                if g[u][v + 1] != g[u + 1][v + 1] and W[0] < U[u] < W[1]:
                    sh.draw_line(at(U[u], V[v]), at(U[u], V[v + 1]))
        for v in range(len(V)):
            for u in range(len(U) - 1):
                if g[u + 1][v] != g[u + 1][v + 1] and W[2] < V[v] < W[3]:
                    sh.draw_line(at(U[u], V[v]), at(U[u + 1], V[v]))
        sh.finish(width=0.7, color=BLUE)
        g = np.radians(np.arange(0, 363, 3))
        rings = [(c, c[0] + c[2] * np.cos(g), c[1] + c[2] * np.sin(g)) for c in rings]
        rings = [
            q for q in rings if q[1].min() < W[1] and q[1].max() > W[0] and q[2].min() < W[3] and q[2].max() > W[2]
        ]
        for _, u, v in rings:  # one at the rim of the window is cut off there
            sh.draw_polyline([at(*q) for q in zip(np.clip(u, *W[:2]), np.clip(v, *W[2:]))])
            sh.finish(width=0, color=None, fill=(1, 1, 1))
            in_ = (u > W[0]) & (u < W[1]) & (v > W[2]) & (v < W[3])
            for n in range(len(g) - 1):
                if in_[n] and in_[n + 1]:
                    sh.draw_line(at(u[n], v[n]), at(u[n + 1], v[n + 1]))
            sh.finish(width=0.7, color=BLUE)
        edge = lambda L, lo, hi, on: [v for n, v in enumerate(L) if lo + 1e-6 < v < hi - 1e-6 and (on[n - 1] != on[n]).any()]  # fmt: skip
        mid = lambda q: [c[q] for c, *_ in rings if W[2 * q] < c[q] < W[2 * q + 1]]
        for side, E in ((0, sorted({round(v, 3) for v in edge(U, W[0], W[1], on) + mid(0)})), (1, sorted({round(v, 3) for v in edge(V, W[2], W[3], on.T) + mid(1)}))):  # fmt: skip
            if side == 0:
                new = sheets.spread([at(e, W[2]).x for e in E], 6.3, x - 12, x + w + 14)
                for e, b in zip(E, new or ()):
                    f = at(e, W[2])
                    sh.draw_polyline([(f.x, f.y + 1.5), (f.x, f.y + 4), (b, f.y + 9), (b, f.y + 11)])
                    sh.insert_text((b + 1.8, f.y + 12 + fitz.get_text_length(N(e), 'helv', 5.4)), N(e), fontsize=5.4, rotate=90)  # fmt: skip
            else:
                E = E[::-1]
                new = sheets.spread([at(W[0], e).y for e in E], 6.3, y - 4, y + h + 14)
                for e, b in zip(E, new or ()):
                    f = at(W[0], e)
                    sh.draw_polyline([(f.x - 1.5, f.y), (f.x - 4, f.y), (f.x - 9, b), (f.x - 11, b)])
                    sh.insert_text((f.x - 12.5 - fitz.get_text_length(N(e), 'helv', 5.4), b + 1.9), N(e), fontsize=5.4)
            if new is None:
                sys.exit(f"{p.name}: too many edges in {t['title']}")
            sh.finish(width=0.25, color=(0.45, 0.45, 0.45), closePath=False)
        x, row = x + w + 46, max(row, h + 48)
    sh.commit()
