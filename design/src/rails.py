"""Find room in the frame for every control rail. World positions come from the study's station transforms.
A place counts only if the box is clear of the frame, of every machine in every recorded pose and of all other rails."""

import json, pathlib, sys, itertools, functools

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'


def world(src=None):
    d, M = mounts()
    now = json.loads((H / 'data/source.json').read_text())
    g = json.loads(src.read_text()) if src else now
    W = {}

    def f(n, lo, hi):
        a, t = M[n], d[n]
        p = [np.array([v * s + o for v, s, o in zip(c, a['sign'], a['offset'])]) for c in (lo, hi)]
        if t['yaw']:
            p = [np.array([-q[1], q[0], q[2]]) for q in p]
        p = [q + np.array(t['offset']) for q in p]
        return np.minimum(*p), np.maximum(*p)

    for n in d:
        m = 'N02' if n.startswith('N02') else n
        if m not in g or n not in M:
            continue
        q = g[m]
        B = []
        home = {}
        poses = now[m]['poses']
        for p in q['parts']:
            c, s = np.array(p['centre']), np.array(p['size']) / 2
            v = np.array([(P.get(p['group']) or [0, 0, 0])[:3] for P in poses] or [[0, 0, 0]], float)
            B.append(f(n, c - s + v.min(0), c + s + v.max(0)))
            a, b = f(n, c - s, c + s)
            home[p['id']] = (a + b) / 2
        W[n] = (np.array(B), home)
    return W


def frame():
    return np.array(
        [
            [r[1:4], [r[i] + r[i + 3] for i in (1, 2, 3)]]
            for r in json.loads((H / 'data/frame_source.json').read_text())
        ],
        float,
    )


G = 20.0  # mm grid; any cell touched by anything counts as full


def place(need, W, fr):
    """need: {name: (stations served, length)}. Returns {name: (lo, hi, distance)} for the free spot nearest to the machine."""
    N = np.array([300, 150, 140])
    occ = np.zeros(N, np.uint8)
    out = {}

    def fill(lo, hi):
        a = np.clip(np.floor((lo + 0.5) / G).astype(int), 0, N)
        b = np.clip(np.ceil((hi - 0.5) / G).astype(int), 0, N)
        occ[a[0] : b[0], a[1] : b[1], a[2] : b[2]] = 1

    for b in np.concatenate([fr] + [b for b, _ in W.values()]):
        fill(*b)
    for n, (st, L) in sorted(need.items(), key=lambda v: -v[1][1]):
        mid = np.mean([c for s in st for c in W[s][1].values()], 0)
        best = None
        D, Z = 110.0, 120.0
        for reach in (700.0, 1400.0, 6000.0):  # look close by first
            if best is not None:
                break
            w0 = np.clip(((mid - reach - L) / G).astype(int), 0, N)
            w1 = np.clip(((mid + reach + L) / G).astype(int), 0, N)
            part = occ[w0[0] : w1[0], w0[1] : w1[1], w0[2] : w1[2]]
            best = near(part, w0, mid, (L, D, Z), best, reach)
        out[n] = best
        if best is not None:
            fill(best[0], best[1])
    return out


def near(occ, w0, mid, dims, best, reach):
    N = np.array(occ.shape)
    S = np.zeros(N + 1, np.int32)
    S[1:, 1:, 1:] = occ.cumsum(0, dtype=np.int32).cumsum(1).cumsum(2)
    for size in sorted(set(itertools.permutations(dims))):
        k = np.ceil(np.array(size) / G).astype(int)
        a = [N[i] + 1 - k[i] for i in range(3)]
        if min(a) < 1:
            continue
        t = lambda x, y, z: S[
            (slice(k[0], None) if x else slice(0, a[0])),
            (slice(k[1], None) if y else slice(0, a[1])),
            (slice(k[2], None) if z else slice(0, a[2])),
        ]
        v = t(1, 1, 1) - t(0, 1, 1) - t(1, 0, 1) - t(1, 1, 0) + t(0, 0, 1) + t(0, 1, 0) + t(1, 0, 0) - t(0, 0, 0)
        free = np.argwhere(v == 0) + w0
        if not len(free):
            continue
        d = np.abs(free * G + np.array(size) / 2 - mid).sum(1)
        i = int(np.argmin(d))
        if d[i] <= 3 * reach and (best is None or d[i] < best[2]):
            best = (free[i] * G, free[i] * G + np.array(size), float(d[i]))
    return best


@functools.lru_cache(None)
def mounts(moved=True):
    """Station positions: the study's, with the moves in layout.json (written by layout.py) put on top."""
    d, M = json.loads((F / 'R7/run.json').read_text())['transforms'], json.loads(
        (F / 'R6/Landing/mount.json').read_text()
    )
    f = H / 'data/layout.json'
    for n, x in (json.loads(f.read_text()) if moved and f.exists() else {}).items():
        d[n] = dict(d[n], offset=x['offset'])
        M[n] = dict(M[n], sign=x['sign'], mount=None, offset=x['mount'])
    return d, M


def outside(W, fr, m):
    """Frame and all other machines, in every pose, seen from machine m in its own coordinates."""
    d, M = mounts()
    B = np.concatenate([fr] + [b for k, (b, _) in W.items() if k != m]).copy()
    a, t = M[m], d[m]
    B = B - np.array(t['offset'])
    if t['yaw']:
        B = np.stack([B[..., 1], -B[..., 0], B[..., 2]], -1)
    B = (B - np.array(a['offset'])) * np.array(a['sign'])
    return np.stack([B.min(1), B.max(1)], 1)


def motor_boxes(moves=False):
    """Every placed motor, stage body and bracket over its whole travel, in factory coordinates. moves: over each single move."""
    import csv, re

    d, M = mounts()
    g = json.loads((H / 'data/source.json').read_text())
    out = []
    import bodies

    X = list(csv.DictReader(open(H / 'data/motor_space.csv', encoding='utf-8')))
    X += [
        dict(
            machine=m,
            axis=b['of'][0],
            item=b['name'],
            group=b['group'],
            centre=' '.join(map(str, b['centre'])),
            box='x'.join(map(str, b['size'])),
        )
        for m, L in bodies.load(motors=False).items()
        for b in L
    ]
    for x in X:
        if not x['box']:
            continue
        m = x['machine']
        q = g[m]
        c = np.array([float(v) for v in x['centre'].split()])
        s = np.array([float(k) for k in x['box'].split('x')])
        a, t = M[m], d[m]
        gr = x.get('group') or next(
            p['group'] for p in q['parts'] if re.sub(r' wall ?\d', '', p['name']) == x['item'].split(' + ')[0]
        )
        v = np.array([(P.get(gr) or [0, 0, 0])[:3] for P in q['poses']] or [[0, 0, 0]], float)
        if moves:  # the space of each single move between two poses
            w = np.array([[np.minimum(v[i], v[j]), np.maximum(v[i], v[j])] for i, j in (q['moves'] or [(0, 0)])])
        else:
            w = np.array([[v.min(0), v.max(0)]])
        B = np.stack([c - s / 2 + w[:, 0], c + s / 2 + w[:, 1]], 1)
        B = np.unique(B.round(2), axis=0) if moves else B
        B = B * np.array(a['sign']) + np.array(a['offset'])
        if t['yaw']:
            B = np.stack([-B[..., 1], B[..., 0], B[..., 2]], -1)
        B = np.sort(B + np.array(t['offset']), axis=1)
        out.append((m, x['axis'], x['item'], B) if moves else (m, x['axis'], x['item'], *B[0]))
    return out


def motors(W, fr):
    """Every motor against the frame, the control rails, all other machines in all their poses and their motors. Space that the machine's own
    study parts already swept is not new, so it is left out."""
    import csv

    R = {
        x['rail']: np.array(
            [[float(x[k]) for k in 'xyz'], [float(x[k]) + float(v) for k, v in zip('xyz', x['box'].split('x'))]]
        )
        for x in csv.DictReader(open(H / 'Electrical/rails.csv', encoding='utf-8'))
    }
    Q = motor_boxes()
    single = motor_boxes(moves=True)
    bad = []
    old = world(F / 'R3/keyed.json')
    f = H / 'Electrical/interlocks.csv'
    lock = {
        frozenset((x['machine_a'], x['machine_b']))
        for x in (csv.DictReader(open(f, encoding='utf-8')) if f.exists() else ())
        if x.get('clear_positions_a', '0 ')[:2] != '0 ' and x['clear_positions_b'][:2] != '0 '
    }  # pairs that take turns, each proved to have a place to wait
    # all boxes in one table: label, machine it belongs to, low and high corner
    G_ = (
        [('frame', '', fr)]
        + [('rail ' + k, '', b[None]) for k, b in R.items()]
        + [(k, k, b) for k, (b, _) in W.items()]
        + [('motor ' + v[1], v[0], np.array([v[3:]])) for v in Q]
    )
    name = [k for k, _, _ in G_]
    index = np.concatenate([np.full(len(b), i) for i, (_, _, b) in enumerate(G_)])
    boxes = np.concatenate([b for _, _, b in G_])
    owner = np.array([o for _, o, _ in G_], object)
    # where a unit goes down through a shelf: the frame is a block here, filamentway.py looks at the real hole and the ribs beside it
    f = H / 'inputs/shelf_holes.csv'
    down = [
        (x['unit'], np.array([float(x[k]) for k in 'xyz']))
        for x in (csv.DictReader(open(f, encoding='utf-8')) if f.exists() else ())
        if x['kind'] == 'opening'
    ]
    apart = {m: np.array([o != m and frozenset((o, m)) not in lock for o in owner])[index] for m in {v[0] for v in Q}}
    for (m, ax, it, lo, hi), (*_, each) in zip(Q, single):
        own = old[m][0]
        hit = np.flatnonzero(np.all((lo + 1 < boxes[:, 1]) & (hi - 1 > boxes[:, 0]), 1) & apart[m])
        told = set()
        for h in hit:
            k, b = name[index[h]], boxes[h]
            if index[h] in told:
                continue
            # a group that goes sideways only above the frame fills less than one box round its whole way
            if not np.any(np.all((each[:, 0] + 1 < b[1]) & (each[:, 1] - 1 > b[0]), 1)):
                continue
            if k == 'frame' and any(
                it.startswith(u + ' ')
                and np.all((b[0][:2] < p[:2]) & (b[1][:2] > p[:2]))
                and abs(b[1][2] - p[2]) < 0.1
                and np.all((lo[:2] > p[:2] - 40) & (hi[:2] < p[:2] + 40))
                for u, p in down
            ):
                continue
            x0, x1 = np.maximum(lo, b[0]) + 1, np.minimum(hi, b[1]) - 1
            if k[:5] == 'rail ' or not np.any(np.all((own[:, 0] <= x0) & (own[:, 1] >= x1), 1)):
                bad.append((ax, it, k))
                told.add(index[h])
    return len(Q), bad


if __name__ == '__main__' and '--motors' in sys.argv:
    n, b = motors(world(), frame())
    [print('  ', x) for x in b]
    print('motors placed', n, '| conflicts', len(b))
    sys.exit(1 if b else 0)
if __name__ == '__main__':
    W = world()
    fr = frame()
    a = np.concatenate([b for b, _ in W.values()])
    print(len(W), a[:, 0].min(0).round(), a[:, 1].max(0).round(), fr[:, 0].min(0), fr[:, 1].max(0))
    for n in ('N01', 'H-Finishing', 'N17', 'N02-47'):
        b = W[n][0]
        print(n, b[:, 0].min(0).round(), b[:, 1].max(0).round())
