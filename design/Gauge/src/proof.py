"""Replays the moves of the gauge cell over the true shape of a part and measures what the tools do to it.

It shares no code with plan.py: own reading of data/part_shapes.csv, own search for sharp edges (it feels round each edge whether there is metal), own way
of the cone. The bodies of the cell and their axes come from design/src/cellclash.py, but only pairs that have to touch are left out, by their full names.
It does not read inputs/may_touch.csv: which body may touch what is written here again, in MUST.

python design/Gauge/src/proof.py part [part ...] replays the lists of these parts, --test plants faults. jobs.py asks it for every part.

Asked of every list of moves:
 1. the boxes in the tray are the part of the drawing, laid as the list says
 2. no axis leaves its limits, nor the ends of the cables that move with it
 3. jaws, pads and trays: a part is only let go when something else holds it, both pads lie on flat metal, and friction holds the part
 4. the cone breaks every edge that the list claims by 0.1 to 0.5 mm, and cuts nowhere else. Ring, brush and stem stay out of the metal
 5. the ball meets a wall that is really there, at a height where it is flat, and both sides, an end and the lower side are touched before the first cut
 6. nothing else in the cell meets the part, the jaws or the arm
"""

import collections as C
import csv
import math
import sys

import numpy as np
import shapely
import shapely.geometry as G

sys.dont_write_bytecode = True
import pathlib  # noqa: E402

HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'src'))
import cellclash as cc  # noqa: E402

LOW, HIGH = 0.1, 0.5  # mm, a broken edge
F = (np.arange(8) + 0.5) / 8
UNIT = np.stack(np.meshgrid(F, F, F, indexing='ij'), -1).reshape(-1, 3)  # 512 points in the space that two blocks share
MUST = {  # pairs that touch on purpose, by their whole names. The part is looked at with these tools in tools_in()
    ('Wrist worm', 'Wrist wheel'), ('Z belt', 'Z pulley'), ('Z belt', 'Z motor pulley'), ('Z screw', 'Z nut'), ('Grip belt', 'Jaw pulley'),
    ('Grip belt', 'Grip motor pulley'), ('Turner belt', 'Turner wheel'), ('Turner belt', 'Turner pulley'), ('Z belt 2', 'Z pulley'), ('Z belt 2', 'Z motor pulley'),
    ('Grip belt 2', 'Jaw pulley'), ('Grip belt 2', 'Grip motor pulley'), ('Turner belt 2', 'Turner wheel'), ('Turner belt 2', 'Turner pulley'),
}  # fmt: skip
TOOLS = 'Cutter', 'Ring', 'Brush', 'Probe', 'Front pad', 'Back pad face', 'Jaw pad', 'Jaw pad 2', 'Tray in', 'Tray out'
HOLD = {'C': ('Jaw pad', 'Jaw pad 2'), 'Turn': ('Front pad', 'Back pad face')}


def table(path):
    csv.field_size_limit(10**7)
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class Solid:
    """The part as its drawing shows it, in its own coordinates."""

    name, group = 'part', ''

    def __init__(s, row):
        s.size = np.array([float(v) for v in row['size'].split('x')])
        s.lo, s.hi = np.zeros(3), s.size
        s.k = 'xyz'.index(row['along'])
        s.a, s.b = (i for i in range(3) if i != s.k)
        s.layers = []
        for t in row['layers'].split('|'):
            ends, areas = t.split(':')
            polys = []
            for q in areas.split('/'):
                rings = [np.array(r.split(), float).reshape(-1, 2) for r in q.split(';')]
                polys.append(G.Polygon(rings[0], rings[1:]))
            A = G.MultiPolygon(polys)
            shapely.prepare(A)
            s.layers.append((*map(float, ends.split()), A))
        part = lambda k: [('xyz'.index(q[0]), *map(float, q[1:].split())) for q in row[k].split('|') if q]  # noqa: E731
        s.holes, s.sinks = part('holes'), part('sinks')

    def has(s, P, wider=0.0):
        """Is there metal at these places? wider: bores count so much wider. The tables draw arcs of an outline with short chords, and between
        such an arc and the bore on the same line would stay crumbs of a hundredth."""
        P = np.asarray(P, float)
        on = np.zeros(len(P), bool)
        z = P[:, s.k]
        for lo, hi, A in s.layers:
            w = np.flatnonzero((z >= lo) & (z < hi) & ~on)
            if len(w):
                on[w] = shapely.contains_xy(A, P[w, s.a], P[w, s.b])
        w = np.flatnonzero(on)
        for k, x, y, u, v, d in s.holes:
            if not len(w):
                break
            Q = P[w]
            a, b = (i for i in range(3) if i != k)
            on[
                w[
                    (Q[:, k] > u - 1e-6)
                    & (Q[:, k] < v + 1e-6)
                    & ((Q[:, a] - x) ** 2 + (Q[:, b] - y) ** 2 < (d / 2 + wider) ** 2)
                ]
            ] = False
        for k, x, y, at, way, big, small in s.sinks:
            if not len(w):
                break
            Q = P[w]
            a, b = (i for i in range(3) if i != k)
            deep = (Q[:, k] - at) * way
            on[w[(deep >= 0) & (deep < (big - small) / 2) & (np.hypot(Q[:, a] - x, Q[:, b] - y) < big / 2 - deep)]] = (
                False
            )
        return on

    def edges(s, step=1.0, d=0.06):
        """Points on every sharp outer edge: place, mm that it stands for, and the two directions out of the metal."""
        P, W, N, M = [], [], [], []

        def add(p, w, n, m):
            """Keep those with metal in only one of the four quarters."""
            p, n, m = (np.asarray(v, float).reshape(-1, 3) for v in (p, n, m))
            w = np.broadcast_to(np.asarray(w, float), len(p))
            q = [s.has(p + d * (e * n + f * m)) for e, f in ((-1, -1), (-1, 1), (1, -1), (1, 1))]
            ok = q[0] & ~q[1] & ~q[2] & ~q[3]
            for L, v in ((P, p), (W, w), (N, n), (M, m)):
                L.append(v[ok])

        axis = np.eye(3)
        for lo, hi, A in s.layers:
            for g in A.geoms:
                for ring, out in [(g.exterior, 1), *((r, -1) for r in g.interiors)]:
                    c = np.asarray(ring.coords)
                    if ring.is_ccw != (out > 0):
                        c = c[::-1]
                    a, b = c[:-1], c[1:]
                    long = np.hypot(*(b - a).T)
                    a, b, long = a[long > 1e-6], b[long > 1e-6], long[long > 1e-6]
                    way = (b - a) / long[:, None]
                    n = np.maximum(np.ceil(long / step).astype(int), 1)
                    i = np.repeat(np.arange(len(a)), n)
                    f = (np.concatenate([np.arange(v) for v in n]) + 0.5) / n[i]
                    p2 = a[i] + (b - a)[i] * f[:, None]
                    side = np.zeros((len(i), 3))
                    side[:, s.a], side[:, s.b] = way[i, 1], -way[i, 0]
                    for z, e in ((lo, -1), (hi, 1)):
                        p = np.zeros((len(i), 3))
                        p[:, s.a], p[:, s.b], p[:, s.k] = p2[:, 0], p2[:, 1], z
                        # over a layer of a few hundredths the same edge comes again, there it counts
                        w = np.ones(len(i), bool)
                        for lo2, hi2, B in s.layers:
                            if hi2 - lo2 < 2 * d and abs((lo2 if e > 0 else hi2) - z) < 1e-6:
                                w &= shapely.distance(B.boundary, shapely.points(p2)) > 0.01
                        add(p[w], (long[i] / n[i])[w], side[w], np.repeat(axis[s.k][None] * e, w.sum(), 0))
                    # corners between two walls. A round wall turns by less than 30 degrees from piece to piece
                    before = np.roll(way, 1, 0)
                    turn = np.degrees(
                        np.arctan2(before[:, 0] * way[:, 1] - before[:, 1] * way[:, 0], (before * way).sum(1))
                    )
                    m = max(1, math.ceil((hi - lo) / step))
                    for j in np.flatnonzero(turn > 30):
                        z = lo + (np.arange(m) + 0.5) / m * (hi - lo)
                        p, u, v = np.zeros((m, 3)), np.zeros((m, 3)), np.zeros((m, 3))
                        p[:, s.a], p[:, s.b], p[:, s.k] = a[j, 0], a[j, 1], z
                        u[:, s.a], u[:, s.b] = before[j, 1], -before[j, 0]
                        v[:, s.a], v[:, s.b] = way[j, 1], -way[j, 0]
                        add(p, (hi - lo) / m, u, v)
        for k, x, y, u, v, dia in s.holes:
            a, b = (i for i in range(3) if i != k)
            n = max(12, math.ceil(math.pi * dia / step))
            t = (np.arange(n) + 0.5) / n * 2 * math.pi
            r = np.zeros((n, 3))
            r[:, a], r[:, b] = np.cos(t), np.sin(t)
            if k == s.k:  # a wide bore stands in the outline too, and there its edge has been counted
                q = shapely.points(x + r[:, a] * dia / 2, y + r[:, b] * dia / 2)
                near = [A.boundary for lo, hi, A in s.layers if lo < v and hi > u]
                r = r[np.min([shapely.distance(A, q) for A in near], 0) > 0.05] if near else r
            same = [h for h in s.holes if h[0] == k and abs(h[1] - x) + abs(h[2] - y) < 0.05]
            for z, e in ((z, e) for z in {q for h in same for q in h[3:5] if u <= q <= v} for e in (-1, 1)):
                p = r * dia / 2
                p[:, a] += x
                p[:, b] += y
                p[:, k] = z
                add(p, math.pi * dia / n, -r, np.repeat(axis[k][None] * e, len(r), 0))
        return [np.concatenate(v) if v else np.zeros((0, 3)) for v in (P, W, N, M)]


def lay(text):
    """The matrix that takes the part from its drawing into the tray, from a text such as `-y +x +z`: what lies along x, y and z of the cell."""
    M = np.zeros((3, 3))
    for i, t in enumerate(text.split()):
        M[i, 'xyz'.index(t[1])] = 1 if t[0] == '+' else -1
    return M


class Stage:
    """The cell with its axes, once for all lists."""

    def __init__(s):
        s.c = cc.Cell('Gauge')
        s.names = [b.name for b in s.c.parts]
        s.group = [b.group for b in s.c.parts]
        s.at = {n: i for i, n in enumerate(s.names)}
        s.around = [cc.Body(f'{r["of"]} of the factory', 'base', [cc.Shape('box', [float(r[k]) for k in ('x0', 'y0', 'z0')], [float(r[k]) for k in ('x1', 'y1', 'z1')])], []) for r in s.c.T['around']]  # fmt: skip
        s.ends = {a.name: [a.low, a.high] for a in s.c.axes}
        if (HOME / 'data/loops.csv').exists():
            for r in table('data/loops.csv'):
                e = s.ends[r['axis']]
                e[0], e[1] = max(e[0], float(r['low'])), min(e[1], float(r['high']))
        s.speed = {r['axis']: (float(r['speed']), float(r['accel'])) for r in table('data/axes.csv')}
        s.P = {r['name']: float(r['value']) for r in table('inputs/process.csv')}
        box = lambda n: next(b for b in s.c.parts if b.name == n)  # noqa: E731
        s.ring = max(q.hi[2] for q in box('Ring').add)
        s.cut = box('Cutter').add[0].a[:2]
        s.brush = box('Brush').add[0]
        s.ball = np.array([*box('Probe').add[0].a[:2], max(q.hi[2] for q in box('Probe').add) - 1.0])
        s.known = {}


def poses(c, at):
    """Turn and shift of every group for a list of settings of the axes."""
    n, out = len(at), {}
    for g in ['base'] + [a.group for a in c.axes]:
        chain, k = [], c.carries.get(g)
        while k is not None:
            chain.append(k)
            k = c.carries.get(c.axes[k].on)
        R, t = np.repeat(np.eye(3)[None], n, 0), np.zeros((n, 3))
        for k in reversed(chain):
            a = c.axes[k]
            if a.turns:
                q, i = np.unique(at[:, k], return_inverse=True)
                m = [cc.turned(a.way, a.at, v) for v in q]
                r, u = np.array([v[0] for v in m])[i], np.array([v[1] for v in m])[i]
            else:
                r, u = np.repeat(np.eye(3)[None], n, 0), a.way * at[:, k : k + 1]
            t = np.einsum('nij,nj->ni', R, u) + t
            R = R @ r
        out[g] = R, t
    return out


def skin(q, inset, fine=1.2):
    """Points on the surface of a box or a rod that is made smaller by `inset` all round."""
    if not q.rod:
        a, b = q.a + inset, q.b - inset
        ax = [np.linspace(u, v, max(2, math.ceil((v - u) / fine) + 1)) for u, v in zip(a, b)]
        out = []
        for k in range(3):
            for e in (0, -1):
                g = [ax[i] if i != k else ax[i][[e]] for i in range(3)]
                out.append(np.stack(np.meshgrid(*g, indexing='ij'), -1).reshape(-1, 3))
        return np.concatenate(out)
    way = q.way
    u = np.eye(3)[int(np.argmin(np.abs(way)))]
    u = u - way * (u @ way)
    u /= np.linalg.norm(u)
    v, R, out = np.cross(way, u), max(q.r - inset, 0.05), []
    zs = np.linspace(inset, q.long - inset, max(2, math.ceil(q.long / fine) + 1))
    for r in [R] + ([q.inner + inset] if q.inner else []):
        n = max(8, math.ceil(2 * math.pi * r / fine))
        t = np.arange(n) / n * 2 * math.pi
        ring = r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v)
        out.append((ring[None] + (q.a + zs[:, None] * way)[:, None]).reshape(-1, 3))
    for r in np.arange(q.inner + inset if q.inner else 0.0, R, fine):
        n = max(1, math.ceil(2 * math.pi * r / fine))
        t = np.arange(n) / n * 2 * math.pi
        ring = r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v)
        out += [ring + q.a + z * way for z in (zs[0], zs[-1])]
    return np.concatenate(out)


def spans(R, t, lo, hi):
    """Boxes along the axes of the cell round m boxes in n places."""
    m, e = np.einsum('nij,mj->nmi', R, (lo + hi) / 2) + t[:, None], np.einsum('nij,mj->nmi', np.abs(R), (hi - lo) / 2)
    return m - e, m + e


def both_in(a, pa, b, pb):
    """For each of n places: is there a point more than 0.12 mm inside both bodies? A grid in the space that two of their blocks share."""
    plain = lambda q: (np.array([v.lo for v in q.add]), np.array([v.hi for v in q.add])) if hasattr(q, 'add') else (q.lo[None], q.hi[None])  # noqa: E731  # fmt: skip
    (alo, ahi), (blo, bhi) = spans(*pa, *plain(a)), spans(*pb, *plain(b))
    out = np.zeros(len(pa[0]), bool)
    lo, hi = np.maximum(alo[:, :, None], blo[:, None]), np.minimum(ahi[:, :, None], bhi[:, None])
    todo = np.argwhere((hi - lo > 2 * cc.TIGHT).all(3))
    for i in range(0, len(todo), 200):
        q = todo[i : i + 200]
        q = q[~out[q[:, 0]]]
        u, v = lo[tuple(q.T)], hi[tuple(q.T)]
        P = (u[:, None] + (v - u)[:, None] * UNIT).reshape(-1, 3)
        k = np.repeat(q[:, 0], len(UNIT))
        for c, (R, t) in ((a, pa), (b, pb)):
            on = c.has(np.einsum('nj,nji->ni', P - t[k], R[k]), cc.TIGHT)
            P, k = P[on], k[on]
        out[k] = True
    return out


class Replay:
    """One list of moves. bad: what is wrong, in words. The rest are measured numbers."""

    def __init__(s, stage, rows, sizes, solid, lies, metal, clash=True):
        s.g, s.rows, s.solid, s.metal = stage, rows, solid, metal
        s.bad, s.places, s.cuts = [], 0, []
        s.done = s.total = s.brushed = 0.0
        s.form = {}  # bodies that this list has fitted, with their shape
        s.narrow, s.wide = 9.0, 0.0
        s.touched, s.last = {}, None
        s.wide_as, s.high_as = (
            C.Counter(),
            C.Counter(),
        )  # touches for each diameter, and for each height over the lowest point
        s.weight = float(sizes[0]['kg'])
        s.bodies = list(stage.c.parts)
        s.boxes([cc.solid(t) for t in sizes[0]['bodies'].split('|')], lay(lies))
        s.tools = {}
        s.play(clash)
        s.edges()
        s.seconds()

    def no(s, text):
        if text not in s.bad:
            s.bad.append(text)

    # 1
    def boxes(s, B, M):
        lo, hi = np.min([q.lo for q in B], 0), np.max([q.hi for q in B], 0)
        size = np.abs(M) @ s.solid.size
        if np.abs(hi - lo - size).max() > 0.05 or np.linalg.det(M) < 0:
            s.no(f'1 the boxes in the tray are {np.round(hi - lo, 2)}, the part is {np.round(size, 2)}')
        s.M, s.t = M, lo - np.minimum(M @ s.solid.size, 0)
        A = shapely.STRtree([G.box(*q.lo[:2], *q.hi[:2]) for q in B])
        rng = np.random.default_rng(7)
        P = lo + (hi - lo) * rng.random((20000, 3))
        extra = []
        for k, x, y, u, v, _ in s.solid.holes:
            p = np.zeros(3)
            p[[i for i in range(3) if i != k]] = x, y
            p[k] = (u + v) / 2
            if k == int(np.argmax(np.abs(M[2]))):
                extra.append(M @ p + s.t)
        P = np.concatenate([P, np.array(extra).reshape(-1, 3)])
        i, j = A.query(shapely.points(P[:, :2]), predicate='intersects')
        zlo, zhi = np.array([q.lo[2] for q in B]), np.array([q.hi[2] for q in B])
        on = np.zeros(len(P), bool)
        on[i[(P[i, 2] > zlo[j]) & (P[i, 2] < zhi[j])]] = True
        own = (P - s.t) @ M
        true = s.solid.has(own)
        full = sum(np.prod(q.hi - q.lo) for q in B)
        for k, x, y, u, v, d in s.solid.holes:  # the boxes leave holes across out
            if k != int(np.argmax(np.abs(M[2]))):
                a, b = (i for i in range(3) if i != k)
                true |= on & (np.hypot(own[:, a] - x, own[:, b] - y) < d / 2) & (own[:, k] > u) & (own[:, k] < v)
        for k, x, y, at, way, big, small in s.solid.sinks:
            a, b = (i for i in range(3) if i != k)
            true |= on & (np.hypot(own[:, a] - x, own[:, b] - y) < big / 2)
        if (on & ~true).mean() > 0.003 or (true & ~on).mean() > 0.04 or len(extra) and on[-len(extra) :].any():
            s.no(
                f'1 the boxes in the tray are not the part: {(on & ~true).mean():.3f} too much, {(true & ~on).mean():.3f} too little'
            )
        s.full = full

    # the play: 2, 3, 5 and 6
    def play(s, clash):
        c = s.g.c
        at, own, holder = np.array(c.home, float), None, None
        run, start = [], at.copy()
        s.after = []  # settings of the axes after each row
        s.stays = []  # who holds the part during each row, and where it sits in the hand
        s.felt = set()
        s.cutting = False
        for r in s.rows:
            to = c.values(r['to'])
            old = at.copy()
            for k, v in to:
                a = c.axes[k]
                lo, hi = s.g.ends[a.name]
                if not lo - 0.002 <= v <= hi + 0.002:
                    s.no(f'2 {a.name} to {v:g}, but it ends at {lo:g} and {hi:g}')
                at[k] = v
            s.after.append((old, at.copy(), holder, own))
            moved = {c.axes[k].name for k in np.flatnonzero(np.abs(at - old) > 1e-9)}
            if holder == 'C' and moved & {'Grip', 'Grip B'} or holder == 'Turn' and 'Pad' in moved:
                s.no(f'3 {r["what"]}: it lets go of the part and nothing else holds it')
            if moved:
                run.append((old, at.copy(), f'{r["station"]}: {r["what"]}', r['station']))
            if r['act'] == 'fit':
                s.look(run, holder, own, clash)
                run = []
                i = s.g.at[r['piece']]
                s.bodies[i] = cc.Body(r['piece'], s.g.group[i], [cc.solid(t) for t in r['by'].split('|')], [])
                s.form[i] = r['by']
                s.tools = {}
            elif r['act'] == 'make':
                own, holder = (s.M, s.t), 'base'
            elif r['act'] == 'put':
                s.look(run, holder, own, clash)
                run = []
                world = cc.after(c.pose(holder, at), own)
                s.held(r, world, at)
                if r['by'] == 'C' and holder in ('base', 'Turn'):
                    s.felt = set()
                holder = r['by']
                m, t = c.pose(holder, at)
                own = m.T @ world[0], m.T @ (world[1] - t)
            elif r['act']:
                s.no(f'3 {r["act"]} is not known')
            if r['what'].startswith('touches'):
                s.ball(r, old, at, holder, own)
            if r['station'] == 'cutter' and r['what'] in ('along the edge', 'into the hole'):
                need = {'side +', 'side -', 'end'} | (set() if s.rests(at, own) else {'lower'})
                if not need <= s.felt:
                    s.no(f'5 it cuts, but has not touched: {", ".join(sorted(need - s.felt))}')
        s.look(run, holder, own, clash)
        if holder != 'base':
            s.no('3 the part does not lie in a tray at the end')

    def rests(s, at, own):
        """Does the part lie on the ring here? Then the ring sets the depth of the cut, else only the height of the arm."""
        t = np.arange(48) / 48 * 2 * math.pi
        P = np.concatenate([np.stack([s.g.cut[0] + r * np.cos(t), s.g.cut[1] + r * np.sin(t), np.full(48, s.g.ring + 0.06)], 1) for r in (5.7, 7.2, 8.8)])  # fmt: skip
        world = cc.after(s.g.c.pose('C', at), own)
        return s.solid.has((P - world[1]) @ world[0]).sum() > 5

    # 3
    def held(s, r, world, at):
        c, by = s.g.c, r['by']
        mid = world[0] @ s.centre() + world[1]
        load = s.weight * 9.81
        if by == 'base':
            lo, hi = cc.bounds(world, s.solid.lo, s.solid.hi)
            over = np.array([6.05, 0.05])  # a wide part may stand 6 mm over the long sides of a tray
            for n in ('Tray in', 'Tray out'):
                b = s.bodies[s.g.at[n]]
                if (
                    (b.lo[:2] - over < lo[:2]).all()
                    and (hi[:2] < b.hi[:2] + over).all()
                    and abs(lo[2] - b.hi[2]) < 0.02
                ):
                    return
            s.no('3 it is laid down where no tray is')
            return
        spots, push = [], s.g.P['grip_N'] if by == 'C' else 60.0
        for n, way in zip(HOLD[by], ((-1.0, 0, 0), (1.0, 0, 0)) if by == 'C' else ((0, 1.0, 0), (0, -1.0, 0))):
            b, pose = s.bodies[s.g.at[n]], c.pose(s.g.group[s.g.at[n]], at)
            w = pose[0] @ np.array(way) if by == 'C' else np.array(way)
            i = int(np.argmax(np.abs(way)))
            P = []
            for q in b.add:
                lo, hi = cc.bounds(pose, q.lo, q.hi)
                j = [v for v in range(3) if v != int(np.argmax(np.abs(w)))]
                g = [np.arange(lo[v] + 0.25, hi[v], 0.5) for v in j]
                p = np.zeros((len(g[0]) * len(g[1]), 3))
                p[:, j[0]], p[:, j[1]] = (v.ravel() for v in np.meshgrid(*g, indexing='ij'))
                k = int(np.argmax(np.abs(w)))
                p[:, k] = hi[k] if w[k] > 0 else lo[k]
                if q.rod:
                    m = (lo + hi) / 2
                    p = p[np.hypot(p[:, j[0]] - m[j[0]], p[:, j[1]] - m[j[1]]) < q.r]
                P.append(p)
            P = np.concatenate(P)
            f = lambda d: s.solid.has((P + d * w - world[1]) @ world[0])  # noqa: E731, B023
            on = f(0.06) & ~f(-0.06)
            if f(-0.06).any():
                s.no(f'3 {r["what"]}: the {n.lower()} is pressed into the part')
            if on.sum() * 0.25 < 8:
                s.no(f'3 {r["what"]}: the {n.lower()} touches only {on.sum() * 0.25:.1f} mm2')
                return
            spots.append(P[on])
            del i
        rub = s.g.P['friction'] * push
        load += s.weight * s.g.P['accel_ms2'] + (s.g.P['ring_N'] if by == 'C' else 0)
        if by == 'C':
            a, b = ({tuple(v) for v in np.round(q[:, 1:], 1)} for q in spots)
            both = np.array(sorted(a & b)).reshape(-1, 2)
            if len(both) * 0.25 < 8:
                s.no(f'3 {r["what"]}: the jaws press on different heights')
                return
            m = both.mean(0)
            lever = np.hypot(*(both - m).T).mean()
            lo, hi = cc.bounds(world, s.solid.lo, s.solid.hi)
            tilt = s.weight * 9.81 * abs(mid[1] - m[0]) + s.g.P['ring_N'] * max(hi[1] - m[0], m[0] - lo[1])
            use = math.hypot(tilt / (2 * rub * lever), load / (2 * rub))
        else:
            y = [q[:, 1].mean() for q in spots]
            m = np.mean([q[:, [0, 2]].mean(0) for q in spots], 0)
            lever = min(np.hypot(*(q[:, [0, 2]] - q[:, [0, 2]].mean(0)).T).mean() for q in spots)
            share = max(abs(mid[1] - v) for v in y) / abs(y[1] - y[0])
            use = math.hypot(
                share * s.weight * 9.81 / rub, s.weight * 9.81 * np.hypot(*(mid[[0, 2]] - m)) / (2 * rub * lever)
            )
        s.safe = min(getattr(s, 'safe', 99), 1 / use)
        if use * 1.2 > 1:
            s.no(f'3 {r["what"]}: friction is only {1 / use:.2f} times the load')

    def centre(s):
        if not hasattr(s, 'mid'):
            n = 24
            g = (np.arange(n) + 0.5) / n
            P = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3) * s.solid.size
            s.mid = P[s.solid.has(P)].mean(0)
        return s.mid

    # 5
    def ball(s, r, old, at, holder, own):
        c, what = s.g.c, r['what']
        if holder != 'C':
            s.no('5 it touches the ball with nothing in the jaws')
            return
        world = cc.after(c.pose('C', at), own)
        before = c.pose('C', old)[1] - c.pose('C', at)[1]  # how the arm came: against the way of the ball into the wall
        if np.linalg.norm(before) < 0.5:
            s.no(f'5 {what}: it does not move')
            return
        w = before / np.linalg.norm(before)
        ball = s.g.ball
        side = np.array([-w[1], w[0], 0]) if abs(w[2]) < 0.5 else np.array([1.0, 0, 0])
        up = np.cross(w, side)
        has = lambda P: s.solid.has((np.atleast_2d(P) - world[1]) @ world[0])  # noqa: E731
        at_wall = ball + w
        if not (has(at_wall + 0.05 * w)[0] and not has(at_wall - 0.05 * w)[0]):
            s.no(f'5 {what}: no wall where the ball stops, step {r["step"]}')
            return
        wide = {'touches the hole': 0.0, 'touches the floor': 0.25}.get(what, 0.8)
        spots = [(e, f) for e in (-wide, 0, wide) for f in (-min(wide, 0.4) or -0.4, 0, min(wide, 0.4) or 0.4)]
        Q = np.array([at_wall + e * side + f * up for e, f in spots])
        if not has(Q + 0.05 * w).all() or has(Q - 0.05 * w).any():
            s.no(f'5 {what}: the wall is not flat there, step {r["step"]}')
        # in the coordinates of the part, so that the same wall is known again
        n = world[0].T @ w
        if what == 'touches the lower side':
            s.felt.add('lower')
        else:
            arm = c.pose('C', at)[0].T @ w
            if what == 'touches a side':
                s.felt.add('side +' if arm[0] > 0 else 'side -')
            elif what == 'touches an end':
                s.felt.add('end')
        p = (at_wall - world[1]) @ world[0]
        if what == 'touches the hole':  # two touches against each other give the diameter
            if s.last and s.last[0] @ w < -0.99 and abs((s.last[1] - p) @ (world[0].T @ side)) < 0.01:
                s.wide_as[round(float(np.linalg.norm(s.last[1] - p)), 1)] += 2
                s.last = None
            else:
                s.last = w, p
        if what in ('touches the floor', 'touches the lower side'):
            s.high_as[round(float(ball[2] + 1 - cc.bounds(world, s.solid.lo, s.solid.hi)[0][2]), 1)] += 1
        s.touched.setdefault(what, set()).add((*np.round(n, 2), *np.round(p, 1)))

    # 4 for the metal, 6 for the bodies
    def look(s, run, holder, own, clash):
        if not run:
            return
        c = s.g.c
        fine, words, coarse = [], [], []
        for a, b, what, _ in run:
            way = np.abs(b - a)
            turn = any(way[i] > 0 for i, x in enumerate(c.axes) if x.turns)
            n = max(1, math.ceil(max(way) / (1.0 if not turn else 0.5)))
            f = np.arange(1, n + 1)[:, None] / n
            m = max(1, math.ceil(max(way) / (5.0 if not turn else 1.5)))
            fine.append(a + (b - a) * f)
            words += [what] * n
            coarse += [len(words) - n + math.ceil(n * i / m) - 1 for i in range(1, m + 1)]
        A = np.concatenate(fine)
        s.places += len(coarse)
        if holder:
            for i in range(0, len(A), 4000):
                s.tools_in(A[i : i + 4000], words[i : i + 4000], holder, own)
        if clash:
            coarse = np.array(coarse)
            for i in range(0, len(coarse), 300):
                w = coarse[i : i + 300]
                s.meet(A[w], [words[j] for j in w], holder, own)

    def tool(s, n):
        """Points of a tool that must stay out of the metal. The cone may cut half a millimetre, bristles bend."""
        if n not in s.tools:
            b = s.bodies[s.g.at[n]]
            if n == 'Cutter':
                P = [skin(q, 0.1) for q in b.add if q.hi[2] < s.g.ring - 1.5]
                for h in np.arange(0.05, s.g.P['cone_mm'] - HIGH - 0.1, 0.3):
                    r = s.g.P['cone_mm'] - h - HIGH - 0.03
                    t = np.arange(24) / 24 * 2 * math.pi
                    for f in (1.0, 0.5, 0.0):
                        P.append(np.stack([s.g.cut[0] + f * r * np.cos(t), s.g.cut[1] + f * r * np.sin(t), np.full(24, s.g.ring + h)], 1))  # fmt: skip
                P = np.concatenate(P)
            elif n == 'Brush':
                q = b.add[0]
                P = skin(cc.Shape('rod', q.a, q.b, q.r - 2.6), 0.1, 2.5)
            else:
                P = np.concatenate([skin(q, 0.08, dict(T=8.0, J=2.0, R=1.5).get(n[0], 1.2)) for q in b.add])
            s.tools[n] = P
        return s.tools[n]

    def tools_in(s, A, words, holder, own):
        pose = poses(s.g.c, A)
        R, t = pose[holder]
        R, t = R @ own[0], np.einsum('nij,j->ni', R, own[1]) + t
        mid, half = s.solid.size / 2, s.solid.size / 2
        cen = np.einsum('nij,j->ni', R, mid) + t
        ext = np.einsum('nij,j->ni', np.abs(R), half)
        for n in TOOLS:
            P, g = s.tool(n), s.g.group[s.g.at[n]]
            Q, u = pose[g]
            lo, hi = P.min(0), P.max(0)
            c2 = np.einsum('nij,j->ni', Q, (lo + hi) / 2) + u
            e2 = np.einsum('nij,j->ni', np.abs(Q), (hi - lo) / 2)
            near = np.flatnonzero((np.abs(cen - c2) < ext + e2).all(1))
            if g == holder:  # they do not move against each other
                near = near[:1]
            if not len(near):
                continue
            # the tool as the part sees it: few different turns, many places
            M = np.einsum('nji,njk->nik', Q[near], R[near])
            v = np.einsum('nj,nji->ni', (u - t)[near], R[near])
            _, one, back = np.unique(M.reshape(-1, 9).round(9), axis=0, return_index=True, return_inverse=True)
            for j, k in enumerate(one):
                D, w = P @ M[k], np.flatnonzero(back.ravel() == j)
                D = D[((D + v[w].max(0) > 0) & (D + v[w].min(0) < s.solid.size)).all(1)]
                for i in range(0, len(w) if len(D) else 0, 400):
                    X = D[None] + v[w[i : i + 400]][:, None]
                    on = ((X > 0) & (X < s.solid.size)).all(2)
                    k = np.argwhere(on)
                    if len(k):
                        hit = s.solid.has(X[on], 0.02)
                        for m in {words[near[w[i + q]]] for q in k[hit, 0]}:
                            s.no(f'4 the {n.lower()} is in the metal: {m}')

    def meet(s, A, words, holder, own):
        c, st = s.g.c, s.g
        pose = poses(c, A)
        B = s.bodies + st.around
        group = st.group + ['base'] * len(st.around)
        lo, hi = np.empty((len(A), len(B) + 1, 3)), np.empty((len(A), len(B) + 1, 3))
        if not hasattr(s, 'raw') or s.raw_of != [id(b) for b in s.bodies]:
            s.raw = np.array([(b.lo, b.hi) for b in B])
            s.raw_of = [id(b) for b in s.bodies]
        for g in set(group):
            w = np.array([i for i, q in enumerate(group) if q == g])
            R, t = pose[g]
            m = np.einsum('nij,kj->nki', R, s.raw[w].mean(1)) + t[:, None]
            e = np.einsum('nij,kj->nki', np.abs(R), (s.raw[w, 1] - s.raw[w, 0]) / 2)
            lo[:, w], hi[:, w] = m - e, m + e
        n = len(B)
        if holder:
            R, t = pose[holder]
            R, t = R @ own[0], np.einsum('nij,j->ni', R, own[1]) + t
            m, e = np.einsum('nij,j->ni', R, s.solid.size / 2) + t, np.einsum('nij,j->ni', np.abs(R), s.solid.size / 2)
            lo[:, n], hi[:, n] = m - e, m + e
        else:
            lo[:, n], hi[:, n] = 1e9, 1e9
        I, J = s.pairs(group, holder)
        L, H = lo.min(0), hi.max(0)
        T = 2 * cc.TIGHT
        near = (np.minimum(H[I], H[J]) - np.maximum(L[I], L[J]) > T).all(1)
        I, J = I[near], J[near]
        on = (np.minimum(hi[:, I], hi[:, J]) - np.maximum(lo[:, I], lo[:, J]) > T).all(2)
        same = {}
        for k in np.flatnonzero(on.any(0)):
            a, b = I[k], J[k]
            Ra, ta = pose[group[a]]
            Rb, tb = (R, t) if b == n else pose[group[b]]
            pair = group[a], 'part' if b == n else group[b]
            if pair not in same:  # how the one stands to the other. Many settings of the axes give the same
                q = np.c_[
                    np.einsum('nki,nkj->nij', Ra, Rb).reshape(-1, 9).round(3), np.einsum('nki,nk->ni', Ra, tb - ta)
                ]
                # two bodies of the cell are looked at once for each quarter of a millimetre, for all lists together
                q[:, 9:] = q[:, 9:].round(2) if b == n else (q[:, 9:] * 4).round() / 4
                _, first, back = np.unique(q, axis=0, return_index=True, return_inverse=True)
                same[pair] = q, first, back.ravel()
            q, first, back = same[pair]
            w = first[np.unique(back[on[:, k]])]
            if b != n:
                key = a, s.form.get(a, ''), b, s.form.get(b, '')
                old = [st.known.get((*key, *q[i])) for i in w]
                for i, v in zip(w, old):
                    if v:
                        s.no(f'6 {B[a].name} hits {B[b].name}, {words[i]}')
                w = w[[v is None for v in old]]
            if not len(w):
                continue
            hit = both_in(B[a], (Ra[w], ta[w]), s.solid if b == n else B[b], (Rb[w], tb[w]))
            for i, v in zip(w, hit):
                if b != n:
                    st.known[(*key, *q[i])] = bool(v)
                if v:
                    s.no(f'6 {B[a].name} hits {"part" if b == n else B[b].name}, {words[i]}')

    def pairs(s, group, holder):
        """All pairs of bodies of which one moves against the other. The part comes last."""
        key = holder
        if not hasattr(s.g, 'pair'):
            s.g.pair = {}
        if key not in s.g.pair:
            names = [b.name for b in s.bodies] + [b.name for b in s.g.around]
            may = MUST | {(b, a) for a, b in MUST}
            n = len(names)
            I, J = np.triu_indices(n, 1)
            g = np.array(group)
            ok = (g[I] != g[J]) & np.array([(names[i], names[j]) not in may for i, j in zip(I, J)])
            mine = np.array([i for i in range(n) if names[i] not in TOOLS]) if holder else np.zeros(0, int)
            s.g.pair[key] = np.r_[I[ok], mine].astype(int), np.r_[J[ok], np.full(len(mine), n)].astype(int)
        return s.g.pair[key]

    # 4 for the edges
    def edges(s):
        c, P = s.g.c, s.g.P
        X, W, N, M = s.solid.edges()
        s.total = W.sum()
        best = np.full(len(X), -9.0)
        brushed = np.zeros(len(X), bool)
        stays = {}
        for r, (a, b, holder, own) in zip(s.rows, s.after):
            if holder != 'C' or r['station'] not in ('cutter', 'brush'):
                continue
            if r['what'] != 'down along the corner' and (r['station'] == 'brush' or np.array_equal(a, b)):
                continue
            stays.setdefault((id(own), a[c.number['C']], b[c.number['C']], r['station']), (own, []))[1].append((a, b))
        for (_, turn, turn2, station), (own, moves) in stays.items():
            if turn != turn2:
                continue
            at = np.array([v for m in moves for v in m])
            R, t = poses(c, at)['C']
            Q = own[0], own[1]
            rot = R[0] @ Q[0]
            p0 = X @ rot.T + R[0] @ Q[1]
            n, m = N @ rot.T, M @ rot.T
            A, B = t[0::2], t[1::2]
            if station == 'cutter':
                down = ((n[:, 2] < -0.99) & (np.abs(m[:, 2]) < 0.01)) | ((m[:, 2] < -0.99) & (np.abs(n[:, 2]) < 0.01))
                w = np.flatnonzero(down)
                level = np.abs(A[:, 2] - B[:, 2]) < 1e-6
                A = np.where(level[:, None], A, B)  # going down, only the end counts
                for i in range(0, len(A), 200):
                    a, b = A[i : i + 200], B[i : i + 200]
                    high = p0[w, 2][None] + b[:, 2:3] - s.g.ring  # over the ring
                    k = np.flatnonzero(((high > -0.03) & (high < P['cone_mm'])).any(1))
                    if not len(k):
                        continue
                    a, b, high = a[k], b[k], high[k]
                    g = s.g.cut - a[:, :2]  # the tool seen from the arm goes from g to h
                    v = a[:, :2] - b[:, :2]
                    q = p0[w, :2][None] - g[:, None]
                    f = np.clip((q * v[:, None]).sum(2) / np.maximum((v * v).sum(1), 1e-12)[:, None], 0, 1)
                    d = np.hypot(*np.moveaxis(q - f[..., None] * v[:, None], 2, 0))
                    cut = np.where((high > -0.03) & (high < P['cone_mm']), P['cone_mm'] - np.maximum(high, 0) - d, -9)
                    best[w] = np.maximum(best[w], cut.max(0))
            else:
                up = np.flatnonzero((np.abs(n[:, 2]) < 0.01) & (np.abs(m[:, 2]) < 0.01))
                br = s.g.brush
                for a, b in zip(A, B):
                    if np.hypot(*(a - b)[:2]) > 1e-6:
                        continue
                    d = np.hypot(*(p0[up, :2] + a[:2] - br.a[:2]).T)
                    z0, z1 = sorted((a[2], b[2]))
                    ok = (d < br.r - 1.0) & (d > br.r - 2.6)
                    # the bristles pass the place while the arm goes from one end to the other
                    ok &= (p0[up, 2] + z1 > br.lo[2]) & (p0[up, 2] + z0 < br.hi[2])
                    brushed[up[ok]] = True
        ok = (best >= LOW) & (best <= HIGH + 1e-6)
        s.done, s.brushed = W[ok].sum(), W[brushed].sum()
        some = best > 0.02
        s.thin = W[some & (best < LOW)].sum()
        if (best > HIGH + 1e-6).any():
            s.no(f'4 {W[best > HIGH].sum():.0f} mm of edge cut too deep, up to {best.max():.2f} mm')
        if ok.any():
            s.narrow, s.wide = best[ok].min(), best[ok].max()

    def seconds(s):
        out, c = 0.0, s.g.c
        for r, (a, b, *_) in zip(s.rows, s.after):
            way = np.abs(b - a)
            if r['what'].startswith('along'):
                out += np.linalg.norm(way) / s.g.P['feed_steel' if s.metal == 'steel' else 'feed_alu']
                continue
            long = 0.0
            for i, x in enumerate(c.axes):
                v, k = s.g.speed[x.name]
                long = max(long, 2 * math.sqrt(way[i] / k) if way[i] < v * v / k else way[i] / v + v / k)
            out += long
        s.time = out


def put(r, **to):
    """A row with other places of some axes."""
    v = dict(q.split('=') for q in r['to'].split(';') if q)
    v |= {k: f'{float(v.get(k, 0)) + d:g}' for k, d in to.items() if k in v}
    r['to'] = ';'.join(f'{k}={x}' for k, x in v.items())


def test(names):
    """Plants faults in sound lists. Each has to be named under the right number, and the sound lists must pass."""
    import copy

    import jobs
    import plan

    stage, forms = Stage(), {r['shape']: r for r in table('data/part_shapes.csv')}
    good = 0

    def look(p, rows, sizes=None, lies=None, st=None, q=None, clash=True):
        r = Replay(st or stage, rows, sizes or p.sizes, Solid(forms[p.shape]), lies or p.lies, p.metal, clash)
        return r.bad + jobs.claims(q or p.q, jobs.numbers(r))

    lists = []
    for n in names:
        p = plan.job(n)
        p.q = jobs.planned(p.name)
        lists.append(p)
        bad = look(p, p.rows)
        print(f'  sound list {n}: {bad or "no fault"}')
        good += not bad
    p = lists[0]

    near = [False]  # only the questions with number 6 need all bodies of the cell

    def change(f, p=p, **more):
        rows = copy.deepcopy(p.rows)
        f(rows)
        return look(p, rows, clash=near[0], **more)

    def first(rows, what, nth=0):
        return [i for i, r in enumerate(rows) if r['what'] == what][nth]

    def shift(rows, what, nth=0, **to):
        i = first(rows, what, nth)
        put(rows[i], **to)

    def run(rows, **to):  # a whole way along an edge, moved a little
        i = first(rows, 'along the edge')
        put(rows[i - 2], **{k: v for k, v in to.items() if k != 'Z'})
        put(rows[i - 1], **{k: v for k, v in to.items() if k == 'Z'})
        while rows[i]['what'] == 'along the edge':
            put(rows[i], **{k: v for k, v in to.items() if k != 'Z'})
            i += 1

    def leave_out(rows, what):
        i = first(rows, what)
        j = i
        while rows[j]['what'] == what:
            j += 1
        del rows[i:j]

    def low_touch(rows):
        rows[:] = [r for r in rows if r['what'] != 'touches a side' or r['step'] > len(rows) // 2]

    tight = copy.copy(stage)
    tight.ends = {k: list(v) for k, v in stage.ends.items()}
    tight.ends['Z'][0] = -60.0
    oil = copy.copy(stage)
    oil.P = dict(stage.P, friction=stage.P['friction'] / 10)
    turned = ' '.join(p.lies.split()[i] for i in (1, 0, 2))
    small = copy.deepcopy(p.sizes)
    q = small[0]['bodies'].split('|')[0].split(' ')  # a corner of the first box is gone
    small[0]['bodies'] += '|' + ' '.join([*q[:4], f'{(float(q[1]) + float(q[4])) / 2:g}', *q[5:]])
    small[0]['bodies'] = small[0]['bodies'].replace(' '.join(q), ' '.join([*q[:2], f'{float(q[2]) + 12:g}', *q[3:]]), 1)
    most = dict(p.q, cone=p.q['cone'] + 40)
    more = dict(p.q, sizes=[*p.q['sizes'], ['bore', 'bore', '99', '0', '0', '']])
    faults = {
        'the part lies the other way round': ('1', lambda: change(lambda r: None, lies=turned)),
        'a box of the piece is missing': ('1', lambda: change(lambda r: None, sizes=small)),
        'an axis goes 9 mm too far': ('2', lambda: change(lambda r: shift(r, 'over the second tray', Y=400))),
        'a cable of the Z axis is shorter': ('2', lambda: change(lambda r: None, st=tight)),
        'the jaws close 1 mm too little': ('3', lambda: change(lambda r: shift(r, 'takes it from the first tray', Grip=-1, **{'Grip B': -1}))),
        'the jaws open while they carry': ('3', lambda: change(lambda r: r.insert(first(r, 'beside the ball'), dict(r[first(r, 'lets go')], station='probe')))),
        'the pads close 2 mm too little': ('3', lambda: change(lambda r: shift(r, 'pads close', Pad=-2))),
        'the jaws hold the outermost end': ('3', lambda: change(lambda r: [shift(r, 'over the part', Y=-p.plan.A.l / 2 + 1), shift(r, 'down', Y=0)])),
        'it lays the part down half beside the tray': ('3', lambda: change(lambda r: shift(r, 'over the second tray', X=80))),
        'oil on the jaws, a tenth of the friction': ('3', lambda: change(lambda r: None, st=oil)),
        'the way along an edge is 0.35 mm too far out': ('4', lambda: change(lambda r: run(r, X=0.35, Y=0.35))),
        'the way along an edge is 0.35 mm too far in': ('4', lambda: change(lambda r: run(r, X=-0.35, Y=-0.35))),
        'the part comes down 1 mm too low on the ring': ('4', lambda: change(lambda r: run(r, Z=-1.0))),
        'the way along an edge is left out': ('4', lambda: change(lambda r: leave_out(r, 'along the edge'))),
        'the brush stays 3 mm away': ('4', lambda: change(lambda r: [put(q, Y=-3.0, X=0) for q in r if q['what'] == 'into the bristles'])),
        'the list counts 40 mm too much': ('4', lambda: change(lambda r: None, q=most)),
        'the ball stops 0.3 mm before the wall': ('5', lambda: change(lambda r: shift(r, 'touches a side', X=0, Y=-0.3))),
        'the ball touches 0.3 mm deep in the wall': ('5', lambda: change(lambda r: shift(r, 'touches a side', X=0, Y=0.3))),
        'the ball passes under the part': ('5', lambda: change(lambda r: shift(r, 'down', 1, Z=6))),
        'it cuts before it has touched the sides': ('5', lambda: change(low_touch)),
        'a size is counted that nobody has touched': ('5', lambda: change(lambda r: None, q=more)),
        'the stem goes 12 mm deeper than the ball needs': ('4', lambda: change(lambda r: shift(r, 'down', 1, Z=-12))),
        'it goes over the cutter without going up': ('6', lambda: change(lambda r: [put(q, Z=-30) for q in r if q['what'] == 'up'])),
        'the arm goes low over the pads': ('6', lambda: change(lambda r: shift(r, 'over the pads', X=30, Y=0))),
    }  # fmt: skip
    found = 0
    for what, (no, f) in faults.items():
        near[0] = no == '6'
        bad = f()
        ok = any(b.startswith(no) for b in bad)
        found += ok
        print(f'  {"yes" if ok else "NO "} {what}: {next((b for b in bad if b.startswith(no)), bad[:2])}', flush=True)
    print(f'planted faults noticed: {found} of {len(faults)}, sound lists that pass: {good} of {len(lists)}')
    return found < len(faults) or good < len(lists)


def show(name):
    import time

    import plan  # only for its list

    p = plan.job(name)
    stage = Stage()
    began = time.process_time()
    forms = {r['shape']: r for r in table('data/part_shapes.csv')}
    q = Replay(stage, p.rows, p.sizes, Solid(forms[p.shape]), p.lies, p.metal)
    print(f'{name}: {q.places} places, {q.total:.0f} mm of edges, {q.done:.0f} by the cone ({q.narrow:.2f} to {q.wide:.2f} mm wide), {q.brushed:.0f} by the brush, {q.thin:.0f} too thin, friction {q.safe:.1f} times the load, {q.time:.0f} s. Looked at in {time.process_time() - began:.1f} s')  # fmt: skip
    print('   touched:', {k: len(v) for k, v in q.touched.items()})
    for b in q.bad:
        print('  ', b)
    return q


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(test(['N08_061', 'A-Datum-press_Y2_Linear_motor_fixed_block', 'feeds_N07_press_b_head']))
    sys.exit(sum(bool(show(n).bad) for n in sys.argv[1:]))
