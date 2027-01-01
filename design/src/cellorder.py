"""The order in which a cell is put together, worked out backwards from the finished cell. Read by cellsheets.py.

For every screw it is calculated which parts are in the way of a hex key: with the long arm in the screw, with the short arm in it, or with a straight driver. The key needs
60 degrees of room to turn. A part that is there does not get out of the way later, so a cell that can be taken apart piece by piece can be put together the other way round,
and if there is any such order this search finds one. Parts that cannot be parted in the cell come off together and are put together on the bench.
The straight ways in are looked at along the three axes only. A part that has none may still go in at an angle.

inputs/cell_order.csv has what the search does not see: a part that must go in after another one, or that is put together with it on the bench. A part with the rule
bends is a belt or a hose: it goes round corners and through slots, so it needs no straight way in. With the rule
bench the whole cell is put together on a stand beside the line, so nothing of the line is in the way.
"""

import collections as C, fnmatch, math, re, sys

sys.dont_write_bytecode = True
import numpy as np

import cellparts as cp

KEY = {
    2: (1.5, 50, 16),
    3: (2.5, 58, 20),
    4: (3, 66, 23),
    5: (4, 74, 29),
    6: (5, 85, 33),
    8: (6, 96, 38),
    10: (8, 108, 44),
}  # ISO 2936: across flats, long arm, short arm
BLADE, HANDLE, GRIPS = (
    100,
    100,
    14,
)  # straight driver: length of the blade, length and radius of the handle (assumption)
FIRM = re.compile(
    r'weld(?!ed nut)|cast|glue|press(?!ed on by)|solder|shoulder and|thread in|one piece'
)  # done on the bench, before the rest comes
FROM = {
    (0, 1): 'the right',
    (0, -1): 'the left',
    (1, 1): 'the back',
    (1, -1): 'the front',
    (2, 1): 'above',
    (2, -1): 'below',
}  # x, y, z of the drawing
GROUND = 0


class Ground:
    """Shelf, floor and frame of the line round the cell."""

    def __init__(s, cell, beside=False):
        s.name, s.box = 'the line', [] if beside else [q for q in cell.around]
        on = [cell.by[r['part']] for r in cell.held if r['by'] not in cell.by]
        for low in {round(min(p.lo[2] for p in on if p.lo[2] < q.lo[2] + 1), 1) for q in on} if on else ():
            for p in on:
                if abs(p.lo[2] - low) < 1:
                    s.box.append((*(p.lo[:2] - 40), low - 6, *(p.hi[:2] + 40), low))
        s.box = np.array(s.box) if s.box else np.zeros((0, 6))
        s.lo, s.hi = s.box[:, :3].min(0), s.box[:, 3:].max(0)

    def has(s, P, tight=0.0):
        out = np.zeros(len(P), bool)
        for b in s.box[np.all((s.box[:, :3] < P.max(0)) & (s.box[:, 3:] > P.min(0)), axis=1)]:
            out |= np.all((P > b[:3] + tight) & (P < b[3:] - tight), axis=1)
        return out


def bar(r, a, b, u, v, w, step=0.8):  # sheets of 1 mm must not slip between two points
    """Points of a round bar from a to b (3-vectors in the frame of the screw)."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    n = max(2, int(L / step) + 1)
    d = (b - a) / L
    e = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    p = np.cross(d, e)
    p /= np.linalg.norm(p)
    q = np.cross(d, p)
    rings = (
        [(r, 6)] if r < 5 else [(r, 24), (r / 2, 12)]
    )  # a ball screw of 12 mm slips between six points round a handle
    turns = [np.zeros(3)] + [
        c * (math.cos(g) * p + math.sin(g) * q) for c, m in rings for g in np.arange(m) * 2 * math.pi / m
    ]
    line = a + (b - a) * np.linspace(0, 1, n)[:, None]
    P = np.concatenate([line + t for t in turns])
    return P[:, :1] * u + P[:, 1:2] * v + P[:, 2:] * w


class Reach:
    """Bit masks: which parts are in the way of each screw, and of each part when it moves out along an axis."""

    def __init__(s, cell):
        s.rules = [r for r in cp.rd('inputs/cell_order.csv') if fnmatch.fnmatchcase(cell.name, r['cell'])]
        s.bench = next((r for r in s.rules if r['rule'] == 'bench'), None)
        s.cell, s.ground = cell, Ground(cell, bool(s.bench))
        s.P = [s.ground] + cell.parts
        s.no = {p.name: i for i, p in enumerate(s.P)}
        s.lo, s.hi = np.array([p.lo for p in s.P]), np.array([p.hi for p in s.P])
        s.keys()
        s.ways()
        if s.bench:  # in the end it stands in its place, and no head of a screw may touch the line there
            s.P[GROUND] = s.ground = Ground(cell)
            s.lo[GROUND], s.hi[GROUND] = s.ground.lo, s.ground.hi

    def near(s, P, tight=0.05):
        a, b = P.min(0), P.max(0)
        return [i for i in np.nonzero(np.all((s.lo < b) & (s.hi > a), axis=1))[0]]

    def keys(s):
        for q in s.cell.screws:
            flats, long, short = KEY[q.M]
            r = flats / 2 / math.cos(math.pi / 6) + 0.1
            w = np.zeros(3)
            w[q.k] = -q.w  # out of the hole
            u = np.roll(w, 1)
            v = np.cross(w, u)
            seat = q.to(q.sink)
            out = q.sink + 0.05  # the pocket of the head is free
            S = []  # name, points
            up = lambda top: ([0, 0, out], [0, 0, top])
            for name, reach, turn in (
                ('long arm in the screw', q.M / 2 + long, short),
                ('short arm in the screw', q.M / 2 + short, long),
            ):
                stem = bar(r, *up(max(reach, out + 1)), u, v, w)
                arms = [
                    bar(r, [0, 0, reach], [turn * math.cos(g), turn * math.sin(g), reach], u, v, w)
                    for g in np.radians(np.arange(0, 360, 15))
                ]
                S.append((name, stem, arms))
            blade = np.concatenate(
                [
                    bar(r, *up(q.M / 2 + BLADE), u, v, w),
                    bar(GRIPS, [0, 0, q.M / 2 + BLADE], [0, 0, q.M / 2 + BLADE + HANDLE], u, v, w),
                ]
            )
            S.append(('straight driver', blade, None))
            q.ways = []
            for name, stem, arms in S:
                block = s.mask(stem + seat)
                if arms is None:
                    q.ways.append((block, name))
                    continue
                A = [s.mask(a + seat) for a in arms]
                for i in range(24):
                    q.ways.append(
                        (block | A[i] | A[(i + 1) % 24] | A[(i + 2) % 24] | A[(i + 3) % 24] | A[(i + 4) % 24], name)
                    )
            best = {}
            for m, name in q.ways:
                best.setdefault(m, name)
            q.ways = [(m, n) for m, n in best.items() if not any(o != m and o & m == o for o in best)]
            q.in_way = s.mask(
                bar(cp.HEAD[q.M] / 2, *up(q.sink + q.long + q.M), u, v, w) + seat
            )  # the screw itself on its way in

    def mask(s, P):
        m = 0
        for i in s.near(P):
            if s.P[i].has(P, 0.05).any():
                m |= 1 << int(i)
        return m

    def free(s, q, S):
        return next((n for m, n in q.ways if not m & S), None)

    def ways(s):
        """s.stop[i][k, +1 or -1]: parts that part i would run into while it moves out by its own length. After that it is free to go round corners."""
        s.stop = [C.defaultdict(int) for _ in s.P]
        dots = [[s.columns(p, k) for k in range(3)] if i != GROUND else None for i, p in enumerate(s.P)]
        room = [p.size + 2.0 if i != GROUND else np.zeros(3) for i, p in enumerate(s.P)]
        for i, p in enumerate(s.P):
            if i == GROUND:
                continue
            for k in range(3):
                Q = dots[i][k]
                if not len(Q):
                    continue
                o = [v for v in range(3) if v != k]
                a, b = Q[:, o].min(0), Q[:, o].max(0)
                hit = np.all((s.lo[:, o] < b) & (s.hi[:, o] > a), axis=1)
                for j in np.nonzero(hit)[0]:
                    go = max(room[i][k], room[j][k])
                    for w in (1, -1) if j != i else ():
                        if (s.lo[j][k] - p.hi[k] if w > 0 else p.lo[k] - s.hi[j][k]) > go:
                            continue
                        if s.lo[j][k] > p.hi[k] and w < 0 or s.hi[j][k] < p.lo[k] and w > 0:
                            continue
                        way = s.meets(Q, s.P[j], k, w, go)
                        # one goes up or the other one down, that is the same meeting. The points of a small part find a large one,
                        # those of the large one miss the small one
                        if way < room[i][k]:
                            s.stop[i][k, w] |= 1 << int(j)
                        if way < room[j][k]:
                            s.stop[j][k, -w] |= 1 << i
        s.rivets = {}
        for i, p in enumerate(s.P):
            if i != GROUND and p.material.startswith('blind rivet'):
                s.rivet(i, p)

    def rivet(s, i, p):
        """Rivets go in last and hold their two sheets together from then on. Their closed ends do not pass the holes again."""
        head = next(q for q in p.add if q.r > 3)
        stem = next(q for q in p.add if q.r < 2)
        s.rivets[i] = [(stem.k, 1 if head.c[stem.k] > stem.c[stem.k] else -1), 0]  # side of the heads, its own sheets
        o = [v for v in range(3) if v != stem.k]
        for j, b in enumerate(s.P):
            if (
                j == GROUND
                or j == i
                or not any(
                    q.rod
                    and q.k == stem.k
                    and q.r < 2.4
                    and np.hypot(*(q.c - stem.c)[o]) < 0.2
                    and q.lo[q.k] < stem.hi[q.k]
                    and q.hi[q.k] > stem.lo[q.k]
                    for q in b.cut
                )
            ):
                continue
            s.rivets[i][1] |= 1 << j
            for d in WAYS:
                s.stop[i][d] |= 1 << j
                s.stop[j][d] |= 1 << i

    @staticmethod
    def columns(p, k):
        """Points in the metal of a part, spread over its view along axis k."""
        o = [v for v in range(3) if v != k]
        out = []
        for q in p.add:
            g = []
            for v in range(3):
                a, b = q.min[v] + 0.15, q.max[v] - 0.15
                if v == k or b - a < 0.1:
                    g.append(np.array([a, (a + b) / 2, b]) if b - a > 0.1 else np.array([(a + b) / 2]))
                else:
                    g.append(np.linspace(a, b, int(np.clip((b - a) / 4, 3, 14)) + 1))
            M = np.array(np.meshgrid(*g, indexing='ij')).reshape(3, -1).T
            if q.lean:
                e = np.cross(q.d, [1.0, 0, 0] if abs(q.d[0]) < 0.9 else [0, 1.0, 0])
                e /= np.linalg.norm(e)
                a = np.radians(np.arange(0, 360, 30))[:, None]
                R = (q.r - 0.15) * (np.cos(a) * e + np.sin(a) * np.cross(q.d, e))
                M = np.concatenate([M] + [q.lo + q.d * t + R for t in np.linspace(0.15, q.long - 0.15, 9)])
            elif q.rod:
                # a grid misses the edge of a round, there it has to be exact. The edge of its bore stops a ring on the same axis
                i, j = [v for v in range(3) if v != q.k]
                t = np.linspace(q.lo[q.k] + 0.15, q.hi[q.k] - 0.15, 5)
                a = np.radians(np.arange(0, 360, 20))
                for r in (q.r - 0.15, q.inner + 0.15) if q.inner else (q.r - 0.15,):
                    R = np.zeros((len(t) * len(a), 3))
                    R[:, q.k] = np.repeat(t, len(a))
                    R[:, i], R[:, j] = q.c[i] + r * np.tile(np.cos(a), len(t)), q.c[j] + r * np.tile(np.sin(a), len(t))
                    M = np.concatenate([M, R])
            out.append(M)
        P = np.concatenate(out)
        return P[p.has(P, 0.02)]

    @staticmethod
    def meets(Q, b, k, w, go):
        """How far the points Q move along k until they are in the metal of b, infinite if they do not meet it on the first `go` mm."""
        o = [v for v in range(3) if v != k]
        best = math.inf
        if isinstance(b, Ground):
            low, high = b.box[:, :3], b.box[:, 3:]
            on = np.all((low[:, o] < Q[:, o].max(0)) & (high[:, o] > Q[:, o].min(0)), axis=1)
            shapes = [(low[i], high[i], None) for i in np.nonzero(on)[0]]
        else:
            shapes = [(q.min, q.max, q) for q in b.add + b.cut]
        for low, high, q in shapes:
            P = Q[((Q[:, o] > low[o]) & (Q[:, o] < high[o])).all(1)]  # the others pass beside this end
            if not len(P):
                continue
            near, far = P[:, k] + w * 0.35, P[:, k] + w * go
            a, z = np.minimum(near, far), np.maximum(near, far)
            e = -0.15 if q is not None and any(q is c for c in b.cut) else 0.15
            if q is None:
                ends = [low[k] + e, high[k] - e]
            elif q.lean:
                ends = np.linspace(q.min[k] + e, q.max[k] - e, 9)
            elif q.rod and q.k != k:
                m = next(v for v in range(3) if v not in (k, q.k))
                h = np.sqrt(np.maximum(q.r**2 - (P[:, m] - q.c[m]) ** 2, 0))
                ends = [q.c[k] - h + e, q.c[k] + h - e]
                if q.inner:
                    g = np.sqrt(np.maximum(q.inner**2 - (P[:, m] - q.c[m]) ** 2, 0))
                    ends += [q.c[k] - g - e, q.c[k] + g + e]
            else:
                ends = [q.lo[k] + e, q.hi[k] - e]
            for t in ends:
                T = P.copy()
                T[:, k] = np.clip(t, a, z)
                on = b.has(T, 0.1)
                if on.any():
                    best = min(best, float(np.abs(T[on, k] - P[on, k]).min()))
        return best


class Joint:
    def __init__(s, parts, screw=None, how='', by=''):
        s.parts, s.screw, s.how, s.by = parts, screw, how, by
        s.mask = 0
        for i in parts:
            s.mask |= 1 << i
        s.firm = bool(how and FIRM.search(how))
        s.cast = bool(how and re.match(r'cast in\b', how))
        s.weld = bool(how and re.search('weld(?!ed nut)', how))


def clamped(held, name):
    """What a part holds in its bore by a clamp."""
    pairs = [(r['part'], r['by']) for r in held if 'clamped' in r['how'] and name in (r['part'], r['by'])]
    return [a if b == name else b for a, b in pairs]


def joints(cell, R):
    J = []
    for q in cell.screws:
        P = {R.no[n] for n in q.names}
        if len(P) == 1:  # it closes a slit, and that is worth something as soon as the round part is in the bore
            P |= {R.no[n] for n in clamped(cell.held, q.names[0]) if n in R.no}
        J.append(Joint(sorted(P), screw=q))
    for r in cell.held:
        J.append(Joint([R.no[r['part']], R.no.get(r['by'], GROUND)], how=r['how'], by=r['by']))
    return J


def loose(n, J):
    """Parts that no chain of screws and holds ties to the line."""
    tie = C.defaultdict(set)
    for j in J:
        for a in j.parts:
            tie[a] |= set(j.parts)
    seen, todo = {GROUND}, [GROUND]
    while todo:
        for b in tie[todo.pop()] - seen:
            seen.add(b)
            todo.append(b)
    return [i for i in range(n) if i not in seen]


def groups(S, J, locked):
    top = {i: i for i in S}

    def find(i):
        while top[i] != i:
            top[i] = top[top[i]]
            i = top[i]
        return i

    for j in J:
        if locked(j):
            for i in j.parts[1:]:
                top[find(i)] = find(j.parts[0])
    out = C.defaultdict(list)
    [out[find(i)].append(i) for i in S]
    return {i: g for g in out.values() for i in g}, list(out.values())


def needed(G, of, J):
    """Groups that hold the rest together: without them something would hang in the air."""
    tie = C.defaultdict(set)
    for j in J:
        k = {id(of[i]) for i in j.parts}
        for a in k:
            tie[a] |= k - {a}
    low, num, out, n = {}, {}, set(), 0
    root = id(G[0])
    num[root] = low[root] = 0
    todo = [(root, None, iter(tie[root]))]
    kids = 0
    while todo:
        a, up, it = todo[-1]
        for b in it:
            if b == up:
                continue
            if b in num:
                low[a] = min(low[a], num[b])
            else:
                n += 1
                num[b] = low[b] = n
                todo.append((b, a, iter(tie[b])))
                break
        else:
            todo.pop()
            if up is not None:
                low[up] = min(low[up], low[a])
                if up == root:
                    kids += 1
                elif low[a] >= num[up]:
                    out.add(up)
    if kids > 1:
        out.add(root)
    return out, set(num)


def adrift(G, of, J, met):
    """Groups that nothing holds any more once a part of their screws is off. Those that are screwed to each other stay together: a bench is their place."""
    out = []
    left = {id(g): g for g in G if id(g) not in met}
    tie = C.defaultdict(list)
    for j in J if left else ():
        k = [id(of[i]) for i in j.parts]
        for a in {*k}:
            tie[a] += k
    while left:
        todo = [left.pop(next(iter(left)))]
        g = []
        while todo:
            a = todo.pop()
            g += a
            todo += [left.pop(b) for b in tie[id(a)] if b in left]
        out.append(sorted(g))
    return out


WAYS = (2, 1), (1, -1), (0, 1), (0, -1), (1, 1), (2, -1)  # axis and direction, the easiest for two hands first


def order(cell):
    """The steps, first to last. Each: parts that come (the first one names them), where, the joints that are made, the way in, screws that no key reaches."""
    R = Reach(cell)
    J = joints(cell, R)
    free_parts = loose(len(R.P), J)
    J += [Joint([i, GROUND], how='', by='') for i in free_parts]
    deep = depth(len(R.P), J)
    kg = [0.0] + [p.listed_kg for p in cell.parts]
    rules = [r for r in R.rules if r['rule'] not in ('bench', 'bends')]
    soft = {R.no[r['part']] for r in R.rules if r['rule'] == 'bends'}
    after, bench_too = (
        [(R.no[r['part']], R.no[r['other']]) for r in rules if r['rule'] == k] for k in ('after', 'with')
    )
    if len(after) + len(bench_too) != len(rules):
        sys.exit('inputs/cell_order.csv: a rule is neither after nor with nor bends nor bench')
    for j in J:
        j.firm = j.firm or any(a in j.parts and b in j.parts for a, b in bench_too)
    why = {}  # screw that no key reaches: the parts in its way, and what keeps those from coming later

    def way_out(g, rest):
        if len(g) == 1 and g[0] in soft:
            return WAYS[0]
        if len(g) == 1 and g[0] in R.rivets:
            # drilled open from the side of the heads, if nothing but its own sheets is there
            d, sheets = R.rivets[g[0]]
            return None if R.stop[g[0]][d] & rest & ~sheets else d
        return next((d for d in WAYS if not any(R.stop[i][d] & rest for i in g)), None)

    def strands(g, G, of, J, met, m):
        """Would something hang loose and shut in once this is off? A hatch behind a bar needs its hinge until the bar is gone."""
        if id(g) not in met:
            return False
        G, J = [h for h in G if h is not g], [j for j in J if not any(of[i] is g for i in j.parts)]
        m &= ~sum(1 << i for i in g)
        for h in adrift(G, of, J, needed(G, of, J)[1]):
            if any(id(of[i]) in met for i in h) and way_out(h, m & ~sum(1 << i for i in h)) is None:
                return True
        return False

    def together(g, G, of, J, met, m):
        """What has to come off with a group that has no way of its own: a wheel in its track leaves with the whole carriage. The smallest set that moves
        straight out without touching what stays and leaves nothing hanging, or None."""
        best = None
        for d in WAYS:
            U, rest = {id(g): g}, m
            while True:
                own = sum(1 << i for h in U.values() for i in h)
                rest = m & ~own
                wall = sum_or(R.stop[i][d] & rest for h in U.values() for i in h)
                more = {id(of[i]): of[i] for i in range(len(R.P)) if wall >> i & 1}
                if not more:
                    G2, J2 = [h for h in G if id(h) not in U], [
                        j for j in J if not any(id(of[i]) in U for i in j.parts)
                    ]
                    lost = [i for h in adrift(G2, of, J2, needed(G2, of, J2)[1]) for i in h if id(of[i]) in met]
                    more = {id(of[i]): of[i] for i in lost}
                if id(G[0]) in more:
                    break
                U |= more
                if not more:
                    tied, todo = set(), [g]
                    while todo:
                        h = todo.pop()
                        if id(h) not in tied:
                            tied.add(id(h))
                            todo += [
                                of[i] for j in J if any(of[i] is h for i in j.parts) for i in j.parts if id(of[i]) in U
                            ]
                    if len(tied) == len(U) and (best is None or bin(own).count('1') < len(best[0])):
                        best = sorted(i for h in U.values() for i in h), d
                    break
        return best

    def pick(G, of, live, base, m):
        """The group that comes off next, its way, and whether that is a clean way."""
        G.sort(key=lambda g: base not in g)
        stay, met = needed(G, of, live)
        picks = []
        off = [g for g in G[1:] if id(g) in met and id(g) not in stay] + adrift(G, of, live, met)
        # what goes in later comes off earlier
        early = [g for g in off if not any(b in g and a not in g and m >> a & 1 for a, b in after)]
        bears = C.defaultdict(list)  # what heavy parts stand on a part without a screw
        for j in live:
            for i in j.parts if j.screw is None else ():
                if i != GROUND:
                    bears[i] += [
                        q
                        for q in j.parts
                        if q not in (i, GROUND) and kg[q] >= 5 and abs(R.P[q].lo[2] - R.P[i].hi[2]) < 1.0
                    ]
        for g in early or off:
            gm = sum(1 << i for i in g)
            rest = m & ~gm
            way = way_out(g, rest)
            # what carries another part comes off after it: nobody balances a bed on one foot out of nine
            under = any(q not in g for i in g for q in bears[i])
            score = (
                under,
                way is None and id(of[g[0]]) in met,
                id(of[g[0]]) in met,  # what nothing holds yet is put in place just before the part that holds it
                len(g) > 1,
                -min(deep[i] for i in g),
                len(g),
                -max(R.P[i].lo[2] for i in g),
                min(g),
            )
            picks.append((score, g, way))
        picks.sort(key=lambda c: c[0])
        _, g, way = next(
            (c for c in picks if c[0][:2] == picks[0][0][:2] and not strands(c[1], G, of, live, met, m)), picks[0]
        )
        if way is None and id(of[g[0]]) in met:
            g, way = together(of[g[0]], G, of, live, met, m) or (g, way)
        return g, way, way is not None or id(of[g[0]]) not in met

    def take(S, base, J, bench):
        """Takes S apart down to the base. Returns the steps in the order of building."""
        J = [j for j in J if all(i in S for i in j.parts)]
        out, S, given = [], set(S), set()
        while len(S) > 1:
            m = sum(1 << i for i in S)
            live = [j for j in J if all(i in S for i in j.parts)]
            reach = {id(j): j.screw is None or R.free(j.screw, m) for j in live}
            tries = []
            # pressed, glued and welded joints are opened last, so they are made first. Resin burns beside a seam: a tube is welded, then
            # filled, and only then anything else is fixed to it. What is cast in belongs together from the first day
            ties = [lambda j: j.firm or j.cast, lambda j: False]
            full = {
                i for j in live if j.cast for i in j.parts
            }  # only seams on what is filled wait for each other, all other welds are opened as before
            if full:
                ties[1:1] = [lambda j: j.cast or j.weld and full & {*j.parts}, lambda j: j.weld and full & {*j.parts}]
            for level, tied in enumerate(ties):
                if level > 1 and tries:  # nobody takes a casting apart to get round a corner
                    break
                of, G = groups(S, live, lambda j: id(j) not in given and (not reach[id(j)] or tied(j)))
                if len(G) > 1:
                    tries.append(pick(G, of, live, base, m))
                    if tries[-1][
                        2
                    ]:  # it comes off without a trick. A spacer between two pressed bearings does not, before one of them is out
                        break
            if not tries:  # nothing comes off: the screw with the fewest parts in its way is given up
                bad = [j for j in live if not reach[id(j)] and id(j) not in given]
                j = min(bad, key=lambda j: (min(bin(w & m).count('1') for w, _ in j.screw.ways), j.screw.i))
                wall = min((w & m for w, _ in j.screw.ways), key=lambda w: bin(w).count('1'))
                for q in bad:
                    if q.parts == j.parts:
                        given.add(id(q))
                        why[q.screw.i] = [
                            (
                                i,
                                sorted(
                                    {
                                        min((w & m for w, _ in e.screw.ways), key=lambda w: bin(w).count('1'))
                                        for e in bad
                                        if i in e.parts
                                    }
                                ),
                            )
                            for i in range(len(R.P))
                            if wall >> i & 1 and i not in q.parts
                        ]
                continue
            g, way, _ = next((t for t in tries if t[2]), tries[0])
            cross = [j for j in live if any(i in g for i in j.parts) and any(i not in g for i in j.parts)]
            filled = {R.no[j.by] for j in live if j.cast and all(i in g for i in j.parts)}
            alone = all(j.cast for j in live if j.screw is None and all(i in g for i in j.parts))
            head = max(g, key=lambda i: (alone and i in filled, sum(i in j.parts for j in live), kg[i], -i))
            what = dict(head=head, parts=sorted(g), joints=cross, way=way, bench=bench, base=base)
            what['reach'] = {j.screw.i: R.free(j.screw, m) for j in cross if j.screw}
            what['wall'] = {
                j.screw.i: min((w & m for w, _ in j.screw.ways), key=lambda w: bin(w).count('1'))
                for j in cross
                if j.screw and not reach[id(j)]
            }
            what['early'] = {j.screw.i: j.screw.in_way & m for j in cross if j.screw}
            what['there'] = m & ~sum(1 << i for i in g)
            what['blocks'] = (
                0
                if way
                else min(
                    (sum_or(R.stop[i][d] & m & ~sum(1 << q for q in g) for i in g) for d in FROM),
                    key=lambda w: bin(w).count('1'),
                )
            )
            out.append((what, take(g, head, J, True) if len(g) > 1 else []))
            S -= set(g)
        steps = []
        if base != GROUND:
            steps.append(
                dict(
                    head=base,
                    parts=[base],
                    joints=[],
                    way=None,
                    bench=bench,
                    base=base,
                    reach={},
                    wall={},
                    early={},
                    blocks=0,
                    first=True,
                )
            )
        for what, before in reversed(out):
            steps += before + [what]
        return steps

    return R, poured(R, take(range(len(R.P)), GROUND, J, False)), free_parts, why


def poured(R, steps):
    """A casting comes after what lies in its mould: the inserts are set first, then it is poured round them."""
    for s in [s for s in steps if 'first' in s and R.P[s['head']].make == 'cast']:
        b = s['head']
        L = [
            q
            for q in steps
            if len(q['parts']) == 1 and q['joints'] and all(j.cast and b in j.parts for j in q['joints'])
        ]
        if not L:
            continue
        s['joints'] = [j for q in L for j in q['joints']]
        s['poured'] = s.pop('first')
        for q in L:
            q.update(joints=[], reach={}, wall={}, early={}, way=None, blocks=0, first=True, mould=b)
        moved = {id(q) for q in L}
        rest = [q for q in steps if id(q) not in moved]
        at = next(i for i, q in enumerate(rest) if q is s)
        steps = rest[:at] + L + rest[at:]
    return steps


def sum_or(L):
    m = 0
    for v in L:
        m |= v
    return m


def depth(n, J):
    d, todo = {GROUND: 0}, C.deque([GROUND])
    tie = C.defaultdict(set)
    for j in J:
        for a in j.parts:
            tie[a] |= set(j.parts)
    while todo:
        a = todo.popleft()
        for b in tie[a] - d.keys():
            d[b] = d[a] + 1
            todo.append(b)
    return [d.get(i, 0) for i in range(n)]


def names(R, m):
    return [R.P[i].name for i in range(len(R.P)) if m >> i & 1]


if __name__ == '__main__':
    import time

    for n in sys.argv[1:] or cp.CELLS:
        t = time.time()
        c = cp.Cell(n)
        R, steps, free, why = order(c)
        print(f'== {n}: {len(steps)} steps, {time.time() - t:.0f} s, held by nothing', [R.P[i].name for i in free])
        bad = [i for s in steps for i in s['wall']]
        print(
            'screws without a key',
            len(bad),
            'parts without a straight way in',
            sum(s['way'] is None and 'first' not in s for s in steps),
        )
        for s in steps:
            for i, w in s['wall'].items():
                q = c.screws[i - 1]
                print('  ', q.text, q.names, 'blocked by', names(R, w))
            if s['way'] is None and 'first' not in s:
                print('   no way in:', R.P[s['head']].name, len(s['parts']), 'parts, blocked by', names(R, s['blocks']))
