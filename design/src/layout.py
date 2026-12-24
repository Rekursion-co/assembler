"""Move the machines that would run into a neighbour, the frame or a wall. The study spaced the stations by their resting outline.
Each listed machine is tried on every shelf, on both sides and turned by half a turn, always resting fully on shelf panels, inside the walls,
and clear of every fixed part with its own whole travel and clear of every neighbour's travel. Writes layout.json."""

import json, pathlib, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np, rails
from brackets import box

H = pathlib.Path(__file__).resolve().parents[1]
ROOM = json.loads((H / 'inputs/drive_room.json').read_text())['room']
STEP = 5
WEST = 2236
SHELF = (915.0, 1384.0, 1853.0, 2322.0)
ORDER = [
    'N14',
    'A-Regrip-cradle',
    'N09',
    'N03',
    'N15',
    'S-Service-cassette',
    'N10',
    'H-Polymer',
    'H-Datum-fixture',
    'H-Stock-saw',
    'C-Receiver-adapter',
    'N11',
    'S-Utility-witness',
]
FREE = [
    'N12',
    'C-Forge-verification',
    'E-Drive',
    'E-Linear',
    'H-Finger-jig',
    'L-Lot-gate',
    'S-Reference-witness',
]  # no work piece: these may stand where nobody can reach


def world(a, t, B):
    B = B * np.array(a['sign']) + np.array(a['offset'])
    if t['yaw']:
        B = np.stack([-B[..., 1], B[..., 0], B[..., 2]], -1)
    B = B + np.array(t['offset'])
    return np.stack([B.min(1), B.max(1)], 1)


def local(q):
    """Fixed boxes and travel boxes of one machine. Travel is kept move by move."""
    F, V = [], []
    for p in q['parts'] + [
        dict(
            shape='box',
            centre=[(a + b) / 2 for a, b in zip(lo, hi)],
            size=[b - a for a, b in zip(lo, hi)],
            group=gr,
            payload=False,
        )
        for gr, lo, hi in q.get('room', [])
    ]:
        v = np.array([(o.get(p['group']) or [0, 0, 0])[:3] for o in q['poses']] or [[0, 0, 0]], float)
        lo, hi = (np.array(x, float) for x in box(p))
        if np.ptp(v, 0).max() < 0.05 and p['group'] not in q['spin']:
            (V if p['payload'] else F).append([lo + v[0], hi + v[0]])
        else:
            V += list(
                np.unique(
                    np.array(
                        [
                            [lo + np.minimum(v[i], v[j]), hi + np.maximum(v[i], v[j])]
                            for i, j in (q['moves'] or [(0, 0)])
                        ]
                    ).round(1),
                    axis=0,
                )
            )
    return np.array(F).reshape(-1, 2, 3), np.array(V).reshape(-1, 2, 3)


def blocked(A, Q, x, y, GAP=3.0):
    """Grid of positions of the lower corner where any box of A meets any box of Q."""
    T = np.zeros((len(x) + 1, len(y) + 1), np.int32)
    A = np.unique(A.round(1), axis=0)
    for a in A:
        q = Q[(Q[:, 0, 2] < a[1, 2] - 0.5) & (Q[:, 1, 2] > a[0, 2] + 0.5)]
        if not len(q):
            continue
        x0, x1 = np.searchsorted(x, q[:, 0, 0] - a[1, 0] - GAP), np.searchsorted(x, q[:, 1, 0] - a[0, 0] + GAP)
        y0, y1 = np.searchsorted(y, q[:, 0, 1] - a[1, 1] - GAP), np.searchsorted(y, q[:, 1, 1] - a[0, 1] + GAP)
        for i, j, s in ((x0, y0, 1), (x1, y1, 1), (x0, y1, -1), (x1, y0, -1)):
            np.add.at(T, (i, j), s)
    return T.cumsum(0).cumsum(1)[:-1, :-1] > 0


def solve(order):
    """Takes all machines of the list out, then puts them back one after the other at the place with the least change."""
    d, M = (dict(v) for v in getattr(rails.mounts, 'real', rails.mounts)(False))
    g = json.loads((H / 'data/source.json').read_text())
    rows = json.loads((H / 'data/frame_source.json').read_text())
    names = [r[0] for r in rows]
    fr = rails.frame()
    keep = np.array([not n.startswith('Nose web') for n in names])  # the straps move out of the way later
    [q.update(room=ROOM.get(m, [])) for m, q in g.items()]
    inst = [n for n in d if ('N02' if n.startswith('N02') else n) in g and n in M and n != 'N01']
    L = {n: local(g['N02' if n.startswith('N02') else n]) for n in inst}
    pos = {n: (M[n], d[n]) for n in inst}
    G = {n: tuple(world(*pos[n], b) for b in L[n]) for n in inst}
    out = {}
    total = 0
    panel = np.array([b for b, n in zip(fr, names) if n == 'Shelf panel'])
    bar = fr[[not n.startswith(('Nose web', 'Tunnel riser')) for n in names]]
    fr = fr[keep]
    import openings

    real = getattr(rails.mounts, 'real', rails.mounts)
    rails.mounts = lambda moved=True: real(False)
    rails.mounts.real = real
    crane = rails.world()['N01'][0]
    openings.ways([])
    PC = dict(openings.PIECE)
    lane = {}  # everything as the study placed it

    def way(n, a, b, north, y=None):
        """Space in front of a work piece that has to stay free of neighbours: straight out, and on until a person fits."""
        a, b = np.array(a, float), np.array(b, float)
        if north:
            a[1] = min(a[1], openings.BODY[1])
        else:
            b[1] = max(b[1], openings.BODY[0])
        return np.array([[a, b]])

    for n in inst:
        if n in PC and n not in order:
            a, b, *_ = PC[n]
            lane[n] = way(n, a, b, (a[1] + b[1]) / 2 > 1500)
    todo = list(order)
    for n in order:
        rest = [m for m in inst if m not in todo]
        todo.remove(n)
        F = np.concatenate([fr, crane] + [G[m][0] for m in rest])
        V = np.concatenate([G[m][1] for m in rest])
        W = np.concatenate([np.zeros((0, 2, 3))] + [lane[m] for m in rest if m in lane])
        f0, v0 = G[n]
        c = (f0[:, 0].min(0) + f0[:, 1].max(0)) / 2
        best = None
        N = np.concatenate([bar] + [G[m][0] for m in rest])
        hit = lambda own, q: int(np.sum(np.all(own[:, 0] < q[1], 1) & np.all(own[:, 1] > q[0], 1)))
        for turn in (0, 1):
            f, v = f0 - c, v0 - c
            s = np.array([-1, -1, 1.0]) if turn else np.ones(3)
            spin = lambda b: np.stack([(b * s).min(1), (b * s).max(1)], 1)
            if turn:
                f, v = spin(f), spin(v)
            pc = None
            if n in PC:
                a, b, own, _ = PC[n]
                pc = np.array([a, b]) - c
                own = np.array(own) - c
                ln = pc.copy()
                ln[:, 1] = [-9e3, pc[1, 1]] if c[1] > 1500 else [pc[0, 1], 9e3]
                most = hit(own, ln)
                pc = spin(pc[None])[0]
                own = spin(own)  # no more of its own parts in the way than in the study
            z0 = f[:, 0, 2].min()
            base = f[f[:, 0, 2] < z0 + 1]
            blo, bhi = base[:, 0].min(0), base[:, 1].max(0)
            A = np.concatenate([f, v])
            lo, hi = A[:, 0].min(0), A[:, 1].max(0)
            for z in SHELF:
                x = np.arange(c[0] - 6000, c[0] + 6000, STEP)
                x = x[(x + lo[0] > 40) & (x + hi[0] < 5960)]
                y = np.arange(c[1] - 3000, c[1] + 3000, STEP)
                y = y[(y > -150) & (y < 3150)]
                dz = z - z0
                up = np.array([0, 0, dz])
                pan = panel[np.abs(panel[:, 1, 2] - z) < 1.5]
                ok = np.zeros((len(x), len(y)), bool)
                for y0, y1 in {(b[0, 1], b[1, 1]) for b in pan}:
                    ok |= ((x + blo[0] >= pan[:, 0, 0].min()) & (x + bhi[0] <= pan[:, 1, 0].max()))[:, None] & (
                        (y + blo[1] >= y0 - 10) & (y + bhi[1] <= y1 + 10)
                    )[
                        None
                    ]  # up to 10 mm of overhang
                ok &= ((y + lo[1] >= 10) & (y + hi[1] <= 2990))[None] & (x + (blo[0] + bhi[0]) / 2 < 5000)[:, None]
                if hi[2] + dz > 2790 or not ok.any():
                    continue
                rear = y > 1500
                if pc is not None:  # its work piece must come straight out to a person
                    mx = x + pc[:, 0].mean()
                    ok &= ~((mx < WEST) & (z > 1800))[:, None] | rear[None]
                    ok &= (mx < openings.LAST_X + 300)[
                        :, None
                    ]  # N18 hangs in front of the upper south shelves in the west. Nobody can stand behind the crane
                    for north in (False, True):
                        k = np.where(rear == north)[0]
                        e = [pc[0, 1], pc[1, 1]]
                        e = [-9e3, e[1]] if north else [e[0], 9e3]
                        ln = pc.copy()
                        ln[:, 1] = e
                        if not len(k):
                            continue
                        if hit(own, ln) > most:
                            ok[:, k] = False
                            continue
                        ln[:, 1] = (
                            [min(pc[0, 1], openings.BODY[1] - 2550), pc[1, 1]]
                            if north
                            else [pc[0, 1], max(pc[1, 1], openings.BODY[0] - 450)]
                        )
                        ok[:, k] &= ~blocked(ln[None] + up, N, x, y[k], 0.0)
                if not ok.any():
                    continue
                fl = f + up
                fl[:, 0, 2] += 0.6
                ok &= ~blocked(fl, F, x, y, 1.0) & ~blocked(v + up, F, x, y)
                if ok.any() and len(W):
                    ok &= ~blocked(fl, W, x, y, 0.0)
                if ok.any():
                    ok &= ~blocked(np.concatenate([fl, v + up]), V, x, y)
                if not ok.any():
                    continue
                cost = (
                    np.abs(x - c[0])[:, None]
                    + np.abs(y - c[1])[None] * 1.0
                    + 600 * (abs(z - (z0 + c[2])) > 2)
                    + 400 * turn
                    + np.where(rear == (c[1] > 1500), 0, 800)[None]
                )
                cost = np.where(ok, cost, 1e9)
                i, j = np.unravel_index(cost.argmin(), cost.shape)
                if best is None or cost[i, j] < best[0]:
                    best = (cost[i, j], turn, np.array([x[i], y[j], dz]))
        if best is None:
            return 1e9, {n: 'NO PLACE'}
        k, turn, p = best
        total += k + 300 * (k > 60)
        a, t = pos[n]
        s = -1 if turn else 1
        a2 = dict(
            a,
            sign=[a['sign'][0] * s, a['sign'][1] * s, a['sign'][2]],
            offset=[a['offset'][0] * s, a['offset'][1] * s, a['offset'][2]],
        )
        w = world(a2, t, L[n][0])
        c2 = (w[:, 0].min(0) + w[:, 1].max(0)) / 2
        t2 = dict(t, offset=[float(round(v, 2)) for v in np.array(t['offset']) + p - c2])
        pos[n] = (a2, t2)
        G[n] = tuple(world(a2, t2, b) for b in L[n])
        mv = (p - c).round(1).tolist()
        out[n] = dict(offset=t2['offset'], sign=a2['sign'], mount=a2['offset'], moved=mv, turned=bool(turn))
        if n in PC:
            q = np.array([PC[n][0], PC[n][1]]) - c
            q = q * ([-1, -1, 1] if turn else 1) + p
            lane[n] = way(n, q.min(0), q.max(0), p[1] > 1500)
    return total, out


def main():
    import concurrent.futures as cf, random

    big = ['N14', 'N09', 'H-Datum-fixture']
    O = []
    for i in range(14):
        r = random.Random(i)
        a, b = r.sample(big, 3), r.sample([n for n in ORDER if n not in big], len(ORDER) - 3)
        f = r.sample(FREE, r.choice((1, 2, 3, 4, 7)))
        O.append(a + (b + f if i % 2 else r.sample(b + f, len(b + f))))
    with cf.ProcessPoolExecutor(14) as ex:
        R = list(ex.map(solve, O))
    print(sorted(round(k) for k, _ in R), C.Counter(next(iter(o)) for k, o in R if k >= 1e9))
    k, out = min(R, key=lambda q: q[0])
    assert k < 1e9, out
    for n, x in out.items():
        print(f"{n:20} moved {x['moved']}", 'turned' if x['turned'] else '')
    (H / 'data/layout.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
