"""Lays the tracks of the board D4: a search on a grid of 0.2 mm over four layers.

A piece of a net that finds no way pushes others aside, and they look for a new one. Places that were fought over become
dear.
The search runs in seconds with the package numba and in hours without it: only the person who changes the board needs
it.
"""

import heapq
import sys
import time
from pathlib import Path

import numpy as np
import shapely.geometry as G

sys.path.insert(0, str(Path(__file__).parent / '../D4'))
import circuit as C  # noqa: E402

try:
    from numba import njit
except ImportError:

    def njit(*a, **k):
        return a[0] if a and callable(a[0]) else (lambda f: f)


STEP = 0.2
NX, NY = round(C.W / STEP) + 1, round(C.D / STEP) + 1
EDGE, GAP, FAR = C.RULE['edge.copper'], C.RULE['gap.copper'], C.RULE['gap.48V']
HOLE, RING = C.VIA
TOP, GROUND, INNER, BOTTOM = 0, 1, 2, 3
PLANES = {'GND'} | {n for n, _ in C.board().pours}  # nets with copper of their own on an inner layer
KEEP = ('48V', 'NX')  # inner areas that carry the motor current: no foreign track may cut them
SPARE = ('12V', 'VBT')  # narrow inner areas: a cut is dear


def poly(s):
    if s[0] == 'r':
        return G.box(s[1] - s[3], s[2] - s[4], s[1] + s[3], s[2] + s[4])
    if s[0] == 'p':
        return G.Polygon(s[1])
    if tuple(s[1:3]) == tuple(s[3:5]):
        return G.Point(s[1], s[2]).buffer(s[5], 16)
    return G.LineString([s[1:3], s[3:5]]).buffer(s[5], 12)


@njit(cache=True)
def stamp(mask, kind, a, pts, r, price=1):
    """Marks the points of the grid that are closer than r to a shape. kind 0 box, 1 stroke, 2 area. The highest price
    stays."""
    if kind == 0:
        x0, y0, x1, y1 = a[0] - a[2], a[1] - a[3], a[0] + a[2], a[1] + a[3]
    elif kind == 1:
        r = r + a[4]
        x0, y0, x1, y1 = min(a[0], a[2]), min(a[1], a[3]), max(a[0], a[2]), max(a[1], a[3])
    else:
        x0, y0, x1, y1 = pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()
    i0, i1 = max(0, int((x0 - r + 80) / STEP)), min(mask.shape[0] - 1, int((x1 + r + 80) / STEP) + 1)
    j0, j1 = max(0, int((y0 - r + 60) / STEP)), min(mask.shape[1] - 1, int((y1 + r + 60) / STEP) + 1)
    r2 = (r - 1e-6) * abs(r - 1e-6)
    for i in range(i0, i1 + 1):
        x = i * STEP - 80
        for j in range(j0, j1 + 1):
            y = j * STEP - 60
            if kind == 0:
                u, v = max(abs(x - a[0]) - a[2], 0.0), max(abs(y - a[1]) - a[3], 0.0)
                d2 = u * u + v * v
            elif kind == 1:
                dx, dy = a[2] - a[0], a[3] - a[1]
                q = dx * dx + dy * dy
                t = min(1.0, max(0.0, ((x - a[0]) * dx + (y - a[1]) * dy) / q)) if q else 0.0
                d2 = (x - a[0] - t * dx) ** 2 + (y - a[1] - t * dy) ** 2
            else:
                d2, inside, n = 1e9, False, pts.shape[0]
                for k in range(n):
                    px, py, qx, qy = pts[k, 0], pts[k, 1], pts[(k + 1) % n, 0], pts[(k + 1) % n, 1]
                    dx, dy = qx - px, qy - py
                    q = dx * dx + dy * dy
                    t = min(1.0, max(0.0, ((x - px) * dx + (y - py) * dy) / q)) if q else 0.0
                    d2 = min(d2, (x - px - t * dx) ** 2 + (y - py - t * dy) ** 2)
                    if (py > y) != (qy > y) and x < (qx - px) * (y - py) / (qy - py) + px:
                        inside = not inside
                if inside:
                    d2 = 0.0
            if d2 < r2 and mask[i, j] < price:
                mask[i, j] = price


@njit(cache=True)
def search(no, hole, soft, softhole, dear, goal, starts, box, viacost):
    """Shortest way from the start points to any goal point. All arrays are [layer, i, j]. Gives the points in order."""
    nl, nx, ny = no.shape
    size = nl * nx * ny
    best = np.full(size, 1e9, np.float32)
    came = np.full(size, -2, np.int32)
    done = np.zeros(size, np.bool_)
    heap = [(0.0, 0.0, 0)]
    heap.pop()

    def guess(i, j):
        dx, dy = max(box[0] - i, 0, i - box[2]), max(box[1] - j, 0, j - box[3])
        return max(dx, dy) + 0.41 * min(dx, dy)

    for c in starts:
        best[c] = 0.0
        came[c] = -1
        heapq.heappush(heap, (guess((c // ny) % nx, c % ny), 0.0, c))
    end = -1
    while heap:
        _, g, c = heapq.heappop(heap)
        if done[c]:
            continue
        done[c] = True
        q, i, j = c // (nx * ny), (c // ny) % nx, c % ny
        if goal[q, i, j]:
            end = c
            break
        if q != 1:
            for k in range(8):
                di = (1, -1, 0, 0, 1, 1, -1, -1)[k]
                dj = (0, 0, 1, -1, 1, -1, 1, -1)[k]
                a, b = i + di, j + dj
                if a < 0 or b < 0 or a >= nx or b >= ny:
                    continue
                n = c + di * ny + dj
                if done[n] or (no[q, a, b] and not goal[q, a, b]):
                    continue
                if k > 3 and (no[q, a, j] or no[q, i, b]):  # a slanted step would cut a corner
                    continue
                h = g + (1.0 if k < 4 else 1.41) * dear[q, a, b] + soft[q, a, b]
                if h < best[n]:
                    best[n] = h
                    came[n] = c
                    heapq.heappush(heap, (h + guess(a, b), h, n))
        if not hole[i, j]:
            for p in range(nl):
                if p == q or (p != 1 and no[p, i, j]) or (p == 1 and not goal[1, i, j]):
                    continue
                n = p * nx * ny + i * ny + j
                h = g + viacost + softhole[i, j]
                if not done[n] and h < best[n]:
                    best[n] = h
                    came[n] = c
                    heapq.heappush(heap, (h + guess(i, j), h, n))
    out = [0]
    out.pop()
    while end >= 0:
        out.append(end)
        end = came[end]
    return out[::-1]


@njit(cache=True)
def label(free):
    """Numbers the pieces of an area, from 1."""
    nx, ny = free.shape
    out, last = np.zeros(free.shape, np.int32), 0
    for i in range(nx):
        for j in range(ny):
            if free[i, j] and not out[i, j]:
                last += 1
                out[i, j] = last
                stack = [(i, j)]
                while stack:
                    a, b = stack.pop()
                    for u, v in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                        if 0 <= u < nx and 0 <= v < ny and free[u, v] and not out[u, v]:
                            out[u, v] = last
                            stack.append((u, v))
    return out


NONE = np.zeros((1, 2))


def packed(s):
    if s[0] == 'r':
        return 0, np.array([s[1], s[2], s[3], s[4], 0.0], np.float64), NONE
    if s[0] == 's':
        return 1, np.array(s[1:6], np.float64), NONE
    return 2, np.zeros(5), np.array(s[1], np.float64)


class Heap:
    """Many shapes in a few arrays, so that all of them are marked in one call."""

    def __init__(s, items):
        """items: (net, layers, shape, pad)"""
        packs = [packed(i[2]) for i in items]
        s.nets = [i[0] for i in items]
        s.kind = np.array([p[0] for p in packs], np.int64)
        s.a = np.array([p[1] for p in packs], np.float64).reshape(-1, 5)
        s.start = np.cumsum([0] + [len(p[2]) for p in packs]).astype(np.int64)
        s.pts = np.concatenate([p[2] for p in packs]) if packs else NONE
        s.layer = np.array([sum(1 << q for q in i[1]) for i in items], np.int64)
        s.pad = np.array([i[3] for i in items], np.bool_)


@njit(cache=True)
def mark(no, hole, kind, a, start, pts, layer, pad, need, half, ring, price):
    """Cells where the middle of a track may not run, and where no hole may stand. need below 0: copper of the same
    net."""
    for n in range(len(kind)):
        p = pts[start[n] : start[n + 1]]
        through = layer[n] == 15
        if need[n] < 0:
            if pad[n]:
                stamp(hole, kind[n], a[n], p, ring / 2 + 0.05)  # no hole in a pad: the paste would run away
            elif through:
                stamp(hole, kind[n], a[n], p, 0.55 - ring / 2)
            continue
        for q in range(4):
            if q != 1 and layer[n] >> q & 1:
                stamp(no[q], kind[n], a[n], p, need[n] + half, price[n])
        stamp(hole, kind[n], a[n], p, max(need[n] + ring / 2, 0.55 - ring / 2 if through else 0.0), price[n])


@njit(cache=True)
def apart(p, q):
    """Distance between two strokes with round ends."""

    def d(x, y, a0, a1, b0, b1):
        vx, vy = b0 - a0, b1 - a1
        m = vx * vx + vy * vy
        t = min(1.0, max(0.0, ((x - a0) * vx + (y - a1) * vy) / m)) if m else 0.0
        return ((x - a0 - t * vx) ** 2 + (y - a1 - t * vy) ** 2) ** 0.5

    def side(a0, a1, b0, b1, c0, c1):
        return (b0 - a0) * (c1 - a1) - (b1 - a1) * (c0 - a0)

    if side(p[0], p[1], p[2], p[3], q[0], q[1]) * side(p[0], p[1], p[2], p[3], q[2], q[3]) < 0 and side(
        q[0], q[1], q[2], q[3], p[0], p[1]
    ) * side(q[0], q[1], q[2], q[3], p[2], p[3]) < 0:
        return -1.0
    return min(
        d(p[0], p[1], q[0], q[1], q[2], q[3]),
        d(p[2], p[3], q[0], q[1], q[2], q[3]),
        d(q[0], q[1], p[0], p[1], p[2], p[3]),
        d(q[2], q[3], p[0], p[1], p[2], p[3]),
    ) - p[4] - q[4]


@njit(cache=True)
def clash(new, new_layer, a, layer, need):
    """Which of the old strokes are too close to the new ones."""
    out = np.zeros(len(a), np.bool_)
    for i in range(len(a)):
        if need[i] < 0:
            continue
        for k in range(len(new)):
            if new_layer[k] & layer[i]:
                least = need[i]
                if new_layer[k] == 15 and layer[i] == 15:
                    least = max(least, 0.55 - new[k, 4] - a[i, 4])
                if apart(new[k], a[i]) < least - 1e-6:
                    out[i] = True
                    break
    return out


class Router:
    def __init__(s, board, tracks=None):
        s.board, s.pads = board, board.pads()
        hard = [(p[2] or f'{p[0]}.{p[1]}', p[3], p[4], True) for p in s.pads] + [
            (n, ls, sh, False) for n, ls, sh in board.fixed
        ]
        s.hard = hard + [('', (TOP,), ('s', *m, *m, 1.5 - GAP), False) for m in C.MARKS]
        s.hard += [('', (0, 1, 2, 3), ('s', *m, *m, C.HOLE[1] / 2 - GAP), False) for m in C.HOLES]
        s.heap = Heap(s.hard)
        s.one = np.ones(len(s.hard), np.float32)
        s.old = np.zeros((4, NX, NY), np.float32)
        s.narrow, s.keep, s.far, s.lost = {}, None, {}, {}
        s.groups = {net: [s.cells(c) for c in s.clusters(net)] for net in sorted({h[0] for h in s.hard if h[0]})}
        s.paths = {n: [] for n in s.groups}  # net -> pieces, each a list of (layers, shape)
        for n, t in (tracks or {}).items():
            if n in s.paths:
                s.paths[n] = [[(tuple(ls), tuple(sh)) for ls, sh in p] for p in t]
        s.pour = {}
        for net, pts in board.pours:
            m = s.pour.setdefault(net, np.zeros((NX, NY), bool))
            stamp(m, *packed(('p', pts)), 1e-3)
            inner = np.zeros((NX, NY), bool)
            for a, b in zip(pts, pts[1:] + pts[:1]):
                stamp(inner, *packed(('s', *a, *b, 0.0)), 0.45)
            m &= ~inner

    @property
    def tracks(s):
        return {n: [i for p in t for i in p] for n, t in s.paths.items() if t}

    def clusters(s, net):
        """Pads and fixed copper of a net that touch each other already."""
        items = [(ls, sh, poly(sh)) for n, ls, sh, _ in s.hard if n == net]
        root = list(range(len(items)))

        def top(i):
            while root[i] != i:
                i = root[i]
            return i

        for i, a in enumerate(items):
            for j in range(i):
                if set(a[0]) & set(items[j][0]) and a[2].distance(items[j][2]) < 1e-3:
                    root[top(i)] = top(j)
        out = {}
        for i, a in enumerate(items):
            out.setdefault(top(i), []).append(a[:2])
        return list(out.values())

    def cells(s, shapes):
        out = set()
        for ls, sh in shapes:
            if sh[0] == 's':  # the middle line, which always lies on the grid if the router has laid it
                n = max(1, round(max(abs(sh[3] - sh[1]), abs(sh[4] - sh[2])) / STEP * 2))
                spots = {
                    (
                        round((sh[1] + (sh[3] - sh[1]) * k / n + 80) / STEP),
                        round((sh[2] + (sh[4] - sh[2]) * k / n + 60) / STEP),
                    )
                    for k in range(n + 1)
                }
                spots = {
                    (i, j)
                    for i, j in spots
                    if np.hypot(i * STEP - 80 - near(sh, i, j)[0], j * STEP - 60 - near(sh, i, j)[1]) < 0.02 + sh[
                        5
                    ] * 0.4
                }
            else:
                m = np.zeros((NX, NY), bool)
                stamp(m, *packed(sh), 0.01)
                spots = set(zip(*(k.tolist() for k in np.nonzero(m))))
            if not spots:
                x, y = poly(sh).centroid.coords[0]
                spots = {(round((x + 80) / STEP), round((y + 60) / STEP))}
            for q in ls:
                out |= {q * NX * NY + i * NY + j for i, j in spots}
        return out

    def need(s, net, nets):
        out = np.empty(len(nets))
        for i, n in enumerate(nets):
            k = (net, n)
            v = s.far.get(k)
            if v is None:
                v = s.far[k] = -1.0 if n == net and n else C.distance(net, n) if n else GAP
            out[i] = v
        return out

    def dear(s, net):
        d = np.ones((4, NX, NY), np.float32)
        d[BOTTOM] = 1.1
        d[INNER] = 1.3
        block = np.zeros((NX, NY), bool)
        for n, m in s.pour.items():
            if n != net and n.startswith(KEEP):
                block |= m
            elif n != net:
                d[INNER][m] = 6.0 if n.startswith(SPARE) else 2.0
        return d + s.old, block

    def pieces(s, net):
        """What hangs together: pads with their fixed copper, and the tracks between them. Tracks without any pad go."""
        nodes = [(c, True) for c in s.groups[net]] + [(s.cells(p), False) for p in s.paths[net]]
        owner, root = {}, list(range(len(nodes)))

        def top(i):
            while root[i] != i:
                i = root[i]
            return i

        for i, (cells, _) in enumerate(nodes):
            for c in cells:
                if c in owner:
                    root[top(i)] = top(owner[c])
                else:
                    owner[c] = i
        out = {}
        for i, (cells, pad) in enumerate(nodes):
            e = out.setdefault(top(i), [set(), False, []])
            e[0] |= cells
            e[1] |= pad
            if not pad:
                e[2].append(i - len(s.groups[net]))
        dead = {k for e in out.values() if not e[1] for k in e[2]}
        if dead:
            s.paths[net] = [p for k, p in enumerate(s.paths[net]) if k not in dead]
        return [e[0] for e in out.values() if e[1]]

    def groups_of(s, net):
        """The pieces of a net that hang together, the largest first. An inner area counts as it is after others have
        cut it."""
        rest = s.pieces(net)
        if net not in PLANES:
            return sorted(rest, key=len, reverse=True)
        if net == 'GND':
            area = np.ones((NX, NY), np.int32)
            at = GROUND
        else:
            no, hole = s.rim(0.15)
            mark(no, hole, *s.args(s.heap), s.need(net, s.heap.nets), 0.15, RING, s.one)
            others = Heap([(n, ls, sh, False) for n, t in s.paths.items() if n != net for p in t for ls, sh in p])
            if len(others.kind):
                mark(
                    no,
                    hole,
                    *s.args(others),
                    s.need(net, others.nets),
                    0.15,
                    RING,
                    np.ones(len(others.nets), np.float32),
                )
            area, at = label(s.pour[net] & ~no[INNER]), INNER
            area[np.bincount(area.ravel())[area] < 1.5 / STEP**2] = 0  # make.py leaves out the smallest pieces
        n = int(area.max())
        up = list(range(n + 1 + len(rest)))

        def top(i):
            while up[i] != i:
                i = up[i]
            return i

        flat = area.ravel()
        for k, r in enumerate(rest):
            for v in {int(flat[c % (NX * NY)]) for c in r if c // (NX * NY) == at} - {0}:
                up[top(v)] = top(n + 1 + k)
        out = {}
        for k, r in enumerate(rest):
            out.setdefault(top(n + 1 + k), set()).update(r)
        size = np.bincount(flat, minlength=n + 1)
        for v in range(1, n + 1):
            if top(v) in out or size[v] == size[1:].max():
                out.setdefault(top(v), set()).update((np.nonzero(flat == v)[0] + at * NX * NY).tolist())
        return sorted(out.values(), key=len, reverse=True)

    def join(s, net):
        """Joins all pieces of a net. Gives the nets that had to make room, or None."""
        rest = s.groups_of(net)
        pushed = set()
        plane = net in PLANES
        tree = set(rest.pop(0))
        if not rest:
            return pushed
        dear, block = s.dear(net)
        wide = C.WIDTH.get(net, 0.2)
        widths = sorted({wide, min(wide, 0.6), min(wide, 0.4), min(wide, 0.2)}, reverse=True)
        hard_need = s.need(net, s.heap.nets)
        while rest:
            others = [(n, ls, sh, False) for n, t in s.paths.items() for p in t for ls, sh in p]
            where = [(n, k) for n, t in s.paths.items() for k, p in enumerate(t) for _ in p]
            heap, own = Heap(others), Heap([o for o in others if o[0] == net])
            need = s.need(net, heap.nets)
            price = np.array([s.push * (1 + 0.5 * s.lost.get(n, 0)) for n in heap.nets], np.float32)
            goal = np.zeros((4, NX, NY), bool)
            if plane:  # from the pad to anywhere in the plane or to what hangs on it
                now = start = rest.pop(0)
                goal.ravel()[list(tree)] = True
            else:  # the nearest piece
                t = np.array([[(c // NY) % NX, c % NY] for c in list(tree)[:: max(1, len(tree) // 400)]])
                far = []
                for r in rest:
                    m = np.array([[(c // NY) % NX, c % NY] for c in list(r)[:: max(1, len(r) // 12)]])
                    far.append(np.min(np.abs(t[:, None] - m[None]).max(axis=2)))
                now = rest.pop(int(np.argmin(far)))
                start = tree
                goal.ravel()[list(now)] = True
            path, walls, fight = None, {}, None

            def wall(w):
                no, hole = s.rim(w / 2)
                mark(no, hole, *s.args(s.heap), hard_need, w / 2, RING, s.one)
                no[INNER] |= block
                tn, th = np.zeros((4, NX, NY), np.float32), np.zeros((NX, NY), np.float32)
                if len(heap.kind):
                    mark(tn, th, *s.args(heap), need, w / 2, RING, price)
                if len(own.kind):
                    mark(
                        no,
                        hole,
                        *s.args(own),
                        np.full(len(own.kind), -1.0),
                        w / 2,
                        RING,
                        np.ones(len(own.kind), np.float32),
                    )
                g = goal & ~no
                return no, hole, tn, th, g if g.any() or w > widths[-1] else goal

            for w in widths:
                no, hole, tn, th, g = walls[w] = wall(w)
                path = s.seek(no | (tn > 0), hole | (th > 0), ZERO, ZERO[0], dear, g, start, w == widths[-1])
                if path:
                    break
            if not path:
                for w in widths[-2:]:
                    no, hole, tn, th, g = walls[w]
                    path = s.seek(no, hole, tn, 2.5 * th, dear, g, start, w == widths[-1])
                    if path:
                        fight = [c for c in path if tn.ravel()[c]]
                        break
                if not path:
                    return None
            if w < wide:
                s.narrow[net] = min(w, s.narrow.get(net, 9))
            new = s.shapes(path, w / 2)
            if len(others) and new:
                n = Heap([(net, ls, sh, False) for ls, sh in new])
                bad = clash(n.a, n.layer, heap.a, heap.layer, need)
                gone = {where[i] for i in np.nonzero(bad)[0]}
                if gone and fight:
                    s.old.ravel()[fight] += 1.5
                for m in {g[0] for g in gone}:
                    s.paths[m] = [p for k, p in enumerate(s.paths[m]) if (m, k) not in gone]
                    s.lost[m] = s.lost.get(m, 0) + 1  # who was often pushed aside gets dearer
                    pushed.add(m)
            if new:
                s.paths[net].append(new)
            tree |= now | s.cells(new)
        return pushed

    push = 6.0  # price of a cell that belongs to somebody else

    @staticmethod
    def args(h):
        return h.kind, h.a, h.start, h.pts, h.layer, h.pad

    def rim(s, half):
        no, hole = np.zeros((4, NX, NY), bool), np.zeros((NX, NY), bool)
        x, y = np.abs(np.arange(NX) * STEP - C.W / 2), np.abs(np.arange(NY) * STEP - C.D / 2)
        no[:, x > C.W / 2 - EDGE - half, :] = True
        no[:, :, y > C.D / 2 - EDGE - half] = True
        hole[x > C.W / 2 - EDGE - RING / 2, :] = True
        hole[:, y > C.D / 2 - EDGE - RING / 2] = True
        return no, hole

    def seek(s, no, hole, soft, softhole, dear, goal, start, last):
        clear = no.ravel()  # a track may not leave a pad too close to its neighbour. The narrowest one has to
        start = [c for c in start if not clear[c]] or (start if last else [])
        if not start or not goal.any():
            return []
        ends = np.nonzero(goal.any(axis=0))
        box = (int(ends[0].min()), int(ends[1].min()), int(ends[0].max()), int(ends[1].max()))
        return list(search(no, hole, soft, softhole, dear, goal, np.array(sorted(start), np.int64), box, 9.0))

    def shapes(s, path, half):
        out, k = [], 0
        cell = [(c // (NX * NY), (c // NY) % NX, c % NY) for c in path]
        at = lambda c: (round(c[1] * STEP - C.W / 2, 4), round(c[2] * STEP - C.D / 2, 4))  # noqa: E731
        while k < len(cell) - 1:
            a, b = cell[k], cell[k + 1]
            if a[0] != b[0]:
                out.append(((0, 1, 2, 3), ('s', *at(a), *at(a), RING / 2)))
                k += 1
                continue
            step, e = (b[1] - a[1], b[2] - a[2]), k + 1
            while e + 1 < len(cell) and cell[e + 1][0] == a[0] and (
                cell[e + 1][1] - cell[e][1], cell[e + 1][2] - cell[e][2]
            ) == step:
                e += 1
            out.append(((a[0],), ('s', *at(a), *at(cell[e]), half)))
            k = e
        return out

    def order(s):
        def rank(n):
            pair = n[:3] in ('TAP', 'TAN', 'TBP', 'TBN', 'RAP', 'RAN', 'RBP', 'RBN') or n[0] == 'W' and len(n) == 4
            strong = n[:2] in ('SW', 'IS', 'IM', 'BT', 'CG') or n in ('VINL', '48IN', 'CLAMP', 'BS', 'BZ')
            local = n in ('XI', 'XO', 'VTA', 'VTB', 'VBI', 'RBI', '1V2', '1V2A') or n[:2] in (
                'CT', 'PB', 'PC', 'TB', 'EN', 'EE', 'FB', 'FC', 'VB', 'RB'
            ) or n[:1] in 'MP' and len(n) == 3
            return 0 if pair else 1 if local else 2 if strong else 3 if n[:2] in (
                'BR', '24'
            ) else 4 if n in PLANES and n != 'GND' else 5 if n == 'GND' else 6

        return sorted(s.groups, key=lambda n: (rank(n), len(s.groups[n]), n))

    def run(s, names=None, most=20000, limit=1e9):
        todo, tries, t0 = names or s.order(), 0, time.time()
        total = len(todo)
        while tries < most and time.time() - t0 < limit:
            if not todo:  # has anybody cut an inner area since?
                todo = [n for n in s.groups if n in PLANES and len(s.groups_of(n)) > 1]
                if not todo:
                    break
            n = todo.pop(0)
            tries += 1
            got = s.join(n)
            if got is None:
                print('no way for', n, flush=True)
                return False
            if tries % 100 == 0:
                print(
                    f'{time.time() - t0:.0f} s, {tries} tries, {len(todo)} waiting: {" ".join(todo[:12])}', flush=True
                )
                if s.keep:
                    s.keep(s)
            todo += [g for g in sorted(got) if g not in todo]
        print(
            total,
            'nets,',
            tries,
            'tries,',
            f'{time.time() - t0:.0f} s,',
            'left over: ' + ' '.join(todo) if todo else 'all joined',
            '| narrower than asked:',
            s.narrow,
            flush=True,
        )
        return not todo

    def tidy(s):
        """Takes away every piece without which all pads still hang together."""
        for net in s.paths:
            whole, k = len(s.groups_of(net)), 0
            while k < len(s.paths[net]):
                p = s.paths[net].pop(k)
                kept = list(s.paths[net])
                if len(s.groups_of(net)) > whole or len(s.paths[net]) < len(kept):
                    s.paths[net] = kept
                    s.paths[net].insert(k, p)
                    k += 1


def near(sh, i, j):
    """Point of a stroke that is nearest to a point of the grid."""
    x, y = i * STEP - 80, j * STEP - 60
    dx, dy = sh[3] - sh[1], sh[4] - sh[2]
    q = dx * dx + dy * dy
    t = min(1.0, max(0.0, ((x - sh[1]) * dx + (y - sh[2]) * dy) / q)) if q else 0.0
    return sh[1] + t * dx, sh[2] + t * dy


ZERO = np.zeros((4, NX, NY), np.float32)
if __name__ == '__main__':
    import json

    def keep(r):
        Path(sys.argv[1]).write_text(json.dumps({'tracks': r.tracks, 'paths': r.paths}) + '\n', encoding='utf-8')
        np.save(sys.argv[1] + '.npy', r.old)

    old = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))['paths'] if len(sys.argv) > 2 else None
    r = Router(C.board(), old)
    r.keep = keep
    r.run()
    r.tidy()
    keep(r)
