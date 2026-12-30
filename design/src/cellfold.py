"""How a part of sheet metal is cut and folded: thickness, flat pieces, folds and the corners that stay open. Worked out from its shapes, no part is named here.

The tables of a cell draw a folded sheet as walls, or as a block with a hollow. Both are cut here along every edge of their boxes into small blocks. A block belongs to the wall
that is thinnest there, blocks where two walls meet belong to the fold between them. Then the walls are laid flat one after the other, longest fold first, as long as they do
not lie on each other and the sheet to cut does not grow much. What cannot be folded is a second piece, or a corner that is closed by a seam.
"""

import collections as C, itertools, math

import numpy as np

STOCK = {  # mm, what a dealer of sheet has. Thinner ones come as spring strip and shims
    'aluminium': (0.5, 0.8, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10),
    'steel': (0.2, 0.3, 0.5, 0.8, 1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10),
}
WASTE = (
    1.25,
    1.12,
    1.05,
)  # walls stay on one sheet as long as it is no larger than this times all of them. The next one counts if too much is cut away
MUCH = 1.5  # the sheets to cut may be this much larger than the walls with their openings
SMALL = 4000  # mm2, a blank up to this size may waste as much as it likes: nobody welds two scraps
LIP = 4  # mm, a fold may stand this far inside the edge of its wall in the shapes. The workshop folds it at the edge
EDGE = 1.7  # mm, a hem: an edge folded back on its own sheet lies this near to it
O = [(1, 2), (0, 2), (0, 1)]


class Sheet:
    """t: thickness. pieces: [(width, length)] of the flat sheets. folds: [length]. seams: [length] of corners that no fold closes. round: rolled, not folded."""

    def __init__(s, t, pieces, folds=(), seams=(), round_=False, flat=False):
        s.t, s.pieces, s.folds, s.seams, s.round, s.flat = t, [tuple(sorted(p)) for p in pieces], list(folds), list(seams), round_, flat  # fmt: skip
        s.pieces.sort(key=lambda p: -p[0] * p[1])

    def area(s):
        return sum(a * b for a, b in s.pieces)


def stock(t, family):
    """The next thickness that a dealer has. A drawing may be a hair thicker than its sheet."""
    return next((v for v in STOCK['aluminium' if family == 'aluminium' else 'steel'] if v >= t - 0.06), t)


def cubes(add, cut):
    """The solid as a list of small boxes on the grid of all its edges. add and cut: [(lo, hi)]."""
    X = [sorted({round(float(v[k]), 3) for q in add + cut for v in q}) for k in range(3)]
    X = [[v for i, v in enumerate(x) if not i or v - x[i - 1] > 0.02] for x in X]
    mid = [np.array([(a + b) / 2 for a, b in zip(x, x[1:])]) for x in X]
    full = np.zeros([len(m) for m in mid], bool)
    where = lambda q: np.ix_(*[(mid[k] > q[0][k]) & (mid[k] < q[1][k]) for k in range(3)])
    for q in add:
        full[where(q)] = True
    for q in cut:
        full[where(q)] = False
    return X, full


def runs(full, X, k):
    """For every block how far the metal goes on in both directions along axis k."""
    L = np.zeros(full.shape)
    d = np.diff(X[k])
    for i in itertools.product(*(range(n) for j, n in enumerate(full.shape) if j != k)):
        at = [*i[:k], slice(None), *i[k:]]
        line, a = full[tuple(at)], None
        for n in range(len(line) + 1):
            on = n < len(line) and line[n]
            if on and a is None:
                a = n
            if not on and a is not None:
                L[(*i[:k], slice(a, n), *i[k:])] = d[a:n].sum()
                a = None
    return L


def groups(cells, near):
    """Blocks that hang together: near(a, b) for two neighbours on the grid."""
    left, out = set(cells), []
    while left:
        G, todo = [], [left.pop()]
        while todo:
            a = todo.pop()
            G.append(a)
            for k in range(3):
                for w in (-1, 1):
                    b = (*a[:k], a[k] + w, *a[k + 1 :])
                    if b in left and near(a, b, k):
                        left.remove(b)
                        todo.append(b)
        out.append(G)
    return out


def rolled(p):
    """A sheet bent round, with or without tabs: a tube in the shapes. None if there is none."""
    R = [q for q in p.add if q.rod and not q.lean]
    if not R:
        return None
    q = max(R, key=lambda q: q.r)
    if not q.inner or q.long < 3 * (q.r - q.inner):  # a disc or a ring out of a flat sheet
        return Sheet(q.long, [(2 * q.r, 2 * q.r)], flat=True) if len(p.add) == 1 else None
    t, wide = q.r - q.inner, q.long
    n = 200  # how much of the circle is there
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    o = O[q.k]
    P = np.tile(q.c, (n, 1))
    P[:, o[0]] += (q.r + q.inner) / 2 * np.cos(a)
    P[:, o[1]] += (q.r + q.inner) / 2 * np.sin(a)
    share = float(np.mean(~np.any([c.has(P) for c in p.cut if not c.rod] or [np.zeros(n, bool)], axis=0)))
    long_ = share * math.pi * (q.r + q.inner)
    tabs = [b for b in p.add if not b.rod]
    folds = []
    if tabs and abs(tabs[0].size[q.k] - wide) < 0.1:  # ears as wide as the strip lie on the same strip
        long_ += sum(max(b.size[v] for v in o) for b in tabs)
        folds = [wide] * len(tabs)
    elif tabs:  # tabs at one end of the tube
        wide += max(max(b.size[v] for v in o) for b in tabs)
        folds = [sorted(b.size)[1] for b in tabs]
    return Sheet(t, [(wide, long_)], folds, [q.long] if share > 0.999 else [], True)


def unfold(p):
    """The Sheet of a part, or None if it has no walls: then it is no sheet."""
    s = rolled(p)
    if s:
        return s
    size = p.hi - p.lo
    X, full = cubes([(q.lo, q.hi) for q in p.add if not q.rod], [(q.lo, q.hi) for q in p.cut if not q.rod])
    d = [np.diff(x) for x in X]
    vol = np.einsum('i,j,k->ijk', *d) * full
    run = np.stack([runs(full, X, k) for k in range(3)])
    thin = np.where(full, run.min(axis=0), 0)
    # the sheet is as thick as most of its walls. A hem is thicker, a corner looks thicker
    by = C.Counter()
    for t, v in zip(np.round(thin[full], 2), vol[full]):
        by[float(t)] += float(v) / max(float(t), 0.05)  # counted by area
    t = max(by, key=by.get)
    if t >= 0.98 * min(size):  # one flat sheet, whatever is cut out of it
        return Sheet(float(min(size)), [sorted(size)[1:]], flat=True)
    wall = {}
    for c in map(tuple, np.argwhere(full & (thin < EDGE * t + 0.7) & (thin > 0.4 * t))):
        k = int(np.argmin(run[(slice(None), *c)]))
        wall[c] = k
    plates = []
    for k in range(3):
        for G in groups([c for c, n in wall.items() if n == k], lambda a, b, m: True):
            lo = [min(X[v][c[v]] for c in G) for v in range(3)]
            hi = [max(X[v][c[v] + 1] for c in G) for v in range(3)]
            plates.append(dict(k=k, cells=G, lo=lo, hi=hi))
    of = {c: i for i, q in enumerate(plates) for c in q['cells']}
    beside = lambda c, k, w: of.get((*c[:k], c[k] + w, *c[k + 1 :]))
    rest = [c for c in map(tuple, np.argwhere(full)) if c not in of]
    for c in rest:  # a wall goes on under another one that stands on it
        for k in range(3):
            i, j = beside(c, k, -1), beside(c, k, 1)
            if None in (i, j) or i == j or k == plates[i]['k'] or plates[i]['k'] != plates[j]['k']:
                continue
            a, b, n = plates[i], plates[j], plates[i]['k']
            if abs(a['lo'][n] - b['lo'][n]) + abs(a['hi'][n] - b['hi'][n]) < 0.05:
                a['cells'] += b['cells']
                a['lo'], a['hi'] = [min(u) for u in zip(a['lo'], b['lo'])], [max(u) for u in zip(a['hi'], b['hi'])]
                of.update(dict.fromkeys(b['cells'], i))
                b['cells'] = []
    # blocks beside two walls at once are the fold between them
    joint = C.defaultdict(list)
    for c in rest:
        near = C.defaultdict(set)
        for k in range(3):
            for w in (-1, 1):
                i = beside(c, k, w)
                if i is not None and plates[i]['k'] != k:
                    near[i].add(k)
        for a, b in itertools.combinations(sorted(near), 2):
            if plates[a]['k'] in near[b] and plates[b]['k'] in near[a]:
                joint[a, b].append(c)
    # a wall that ends on the face of another one without a block between them: drawn edge to edge
    for c, i in of.items():
        for k in range(3):
            for w in (-1, 1):
                j = beside(c, k, w)
                if j is not None and j != i and plates[i]['k'] != k and plates[j]['k'] == k:
                    joint[min(i, j), max(i, j)].append(c)
    edges = []
    for (a, b), L in joint.items():
        m = 3 - plates[a]['k'] - plates[b]['k'] if plates[a]['k'] != plates[b]['k'] else None
        if m is None:
            continue
        cells = {c[m] for c in L}

        def past(c, i, k):
            """How far wall i goes on behind the fold, on its shorter side."""
            far = []
            for w in (-1, 1):
                e, x = list(c), 0.0
                e[k] += w
                while of.get(tuple(e)) == i:
                    x += d[k][e[k]]
                    e[k] += w
                far.append(x)
            return min(far)

        rib = {c[m] for c in L if past(c, a, plates[b]['k']) > LIP or past(c, b, plates[a]['k']) > LIP}
        whole = float(sum(d[m][i] for i in cells))
        edges.append((whole, a, b, m, float(sum(d[m][i] for i in rib)) > 0.5 * whole))
    keep = {i: n for n, i in enumerate(i for i, q in enumerate(plates) if q['cells'])}
    plates, edges = [plates[i] for i in keep], [(L, keep[a], keep[b], m, r) for L, a, b, m, r in edges]
    return lay(plates, edges, t, X)


def closed(plate, X):
    """Area of a wall with its openings filled: what is cut out of the middle has to be bought as well."""
    o = O[plate['k']]
    M = {(c[o[0]], c[o[1]]) for c in plate['cells']}
    I, J = ([min(c[n] for c in M), max(c[n] for c in M)] for n in (0, 1))
    air, todo = set(), [(I[0] - 1, J[0] - 1)]
    while todo:
        i, j = c = todo.pop()
        if c in air or c in M or not (I[0] - 2 < i < I[1] + 2 and J[0] - 2 < j < J[1] + 2):
            continue
        air.add(c)
        todo += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    d = [np.diff(X[k]) for k in o]
    return float(
        sum(d[0][i] * d[1][j] for i in range(I[0], I[1] + 1) for j in range(J[0], J[1] + 1) if (i, j) not in air)
    )


def lay(plates, edges, t, X):
    full = sum(closed(q, X) for q in plates)
    for w in WASTE:
        s = flat(plates, edges, t, X, w)
        if s.area() < MUCH * full:
            break
    return s


def flat(plates, edges, t, X, waste):
    """Lays the walls flat, longest fold first."""
    home = {i: i for i in range(len(plates))}  # wall -> piece
    spot = {}  # wall -> {axis: (direction in the plane, start)}: u = sign * x + start
    turn = {(i, k): 0 for i in home for k in range(3)}  # quarter turns round each axis from the flat sheet to the wall
    for i, q in enumerate(plates):
        spot[i] = {k: (n, 1.0, 0.0) for n, k in enumerate(O[q['k']])}

    def rects(i):
        q, m = plates[i], spot[i]
        out = np.zeros((len(q['cells']), 4))
        for k, (n, s, o) in m.items():
            a = np.array([s * X[k][c[k]] + o for c in q['cells']])
            b = np.array([s * X[k][c[k] + 1] + o for c in q['cells']])
            out[:, n], out[:, n + 2] = np.minimum(a, b), np.maximum(a, b)
        return out

    def box(L):
        R = np.concatenate([rects(i) for i in L])
        lo, hi = R[:, :2].min(axis=0), R[:, 2:].max(axis=0)
        return float(np.prod(hi - lo)), hi - lo

    net = [box([i])[0] for i in range(len(plates))]
    folds, seams = [], []
    for long_, a, b, m, rib in sorted(edges, reverse=True):
        P, Q = ([i for i in home if home[i] == home[v]] for v in (a, b))
        if rib or home[a] == home[b]:  # it stands on the middle of the other wall, or a way round to it is folded
            seams.append(long_)
            continue
        A, B = plates[a], plates[b]
        ka, kb = A['k'], B['k']  # the wall a runs along kb to the fold, the wall b along ka
        up = 1 if (B['lo'][kb] + B['hi'][kb]) > (A['lo'][kb] + A['hi'][kb]) else -1  # where on a the fold is
        out = 1 if (B['lo'][ka] + B['hi'][ka]) > (A['lo'][ka] + A['hi'][ka]) else -1  # where b goes to from there
        way = up * out * (1 if (kb, ka, m) in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1)
        new = {i: turn[i, m] - turn[b, m] + turn[a, m] + way for i in Q}
        round_ = [*new.values(), *(turn[i, m] for i in P)]
        edge = A['hi'][kb] if up > 0 else A['lo'][kb]
        foot = B['lo'][ka] if out > 0 else B['hi'][ka]
        n, s, o = spot[a][kb]
        new_b = {m: spot[a][m], ka: (n, s * up * out, s * (edge + up * t) + o - s * up * out * foot)}
        old = {k: v for k, v in spot.items()}
        # the walls that already hang on b go with it: the move that takes the old place of b to the new one
        M, shift = np.zeros((2, 2)), np.zeros(2)
        for k in (m, ka):
            (n0, s0, o0), (n1, s1, o1) = old[b][k], new_b[k]
            M[n1, n0] = s1 * s0
            shift[n1] = o1 - s1 * s0 * o0
        for i in Q:
            for k, (n0, s0, o0) in old[i].items():
                n1 = int(np.argmax(np.abs(M[:, n0])))
                spot[i] = {**spot[i], k: (n1, M[n1, n0] * s0, M[n1, n0] * o0 + shift[n1])}
        RP, RQ = (np.concatenate([rects(i) for i in L]) for L in (P, Q))
        over = np.minimum(RP[:, None, 2:], RQ[None, :, 2:]) - np.maximum(RP[:, None, :2], RQ[None, :, :2])
        clash = np.any(np.all(over > 0.05, axis=2))
        alone = box(P)[0]
        spot_new = {i: spot[i] for i in Q}
        both = box(P + Q)[0]
        spot.update({i: old[i] for i in Q})
        # no folder closes a tube: after two folds the sheet hits its beam
        if (
            clash
            or max(round_) - min(round_) > 2
            or both > max(alone + box(Q)[0], waste * sum(net[i] for i in P + Q), SMALL)
        ):
            seams.append(long_)
            continue
        spot.update(spot_new)
        for i in Q:
            home[i], turn[i, m] = home[a], new[i]
        folds.append(long_)
    pieces = []
    for h in sorted(set(home.values())):
        L = [i for i in home if home[i] == h]
        pieces.append(tuple(map(float, box(L)[1])))
    return Sheet(t, pieces, folds, [v for v in seams if v > t + 0.1])
