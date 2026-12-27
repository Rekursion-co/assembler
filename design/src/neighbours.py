"""Machine against machine, and against the guard. Every recorded move of every machine is swept past the parts of all other machines that never move, and past the
frame. Such a hit is real whatever the timing. Moving against moving parts depends on timing and is left to the interlock (control.py).
"""

import json, pathlib, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np, guard, rails
from brackets import box

H = pathlib.Path(__file__).resolve().parents[1]


def main(quiet=False):
    d, M = rails.mounts()
    g = json.loads((H / 'data/source.json').read_text())
    fr = rails.frame()
    names = [r[0] for r in json.loads((H / 'data/frame_source.json').read_text())]
    F = []
    tag = [('FRAME', n) for n in names]
    F += [b for b in fr]

    def world(n, B):
        a, t = M[n], d[n]
        B = B * np.array(a['sign']) + np.array(a['offset'])
        if t['yaw']:
            B = np.stack([-B[..., 1], B[..., 0], B[..., 2]], -1)
        B = B + np.array(t['offset'])
        return np.stack([B.min(1), B.max(1)], 1)

    inst = [n for n in d if ('N02' if n.startswith('N02') else n) in g and n in M]
    mv = {}
    for n in inst:
        q = g['N02' if n.startswith('N02') else n]
        off = {
            k: np.array([(o.get(k) or [0, 0, 0])[:3] for o in q['poses']] or [[0, 0, 0]], float)
            for k in {p['group'] for p in q['parts']}
        }
        L = []
        T = []
        for p in q['parts']:
            v = off[p['group']]
            lo, hi = (np.array(x, float) for x in box(p))
            still = np.ptp(v, 0).max() < 0.05 and p['group'] not in q['spin']
            if still:
                if not p['payload']:
                    F.append(world(n, np.array([[lo + v[0], hi + v[0]]]))[0])
                    tag.append((n, p['name']))
            else:
                s = np.array([[np.minimum(v[i], v[j]), np.maximum(v[i], v[j])] for i, j in (q['moves'] or [(0, 0)])])
                s = np.unique(np.stack([lo + s[:, 0], hi + s[:, 1]], 1).round(2), axis=0)
                L.append(world(n, s))
                T += [(p['name'], p['payload'])] * len(s)
        if L:
            mv[n] = np.concatenate(L), T
    F = np.array(F)
    own = np.array([t[0] for t in tag])
    hits = C.defaultdict(lambda: [0.0, C.Counter()])
    tests = 0
    for n, (B, T) in mv.items():
        for z in range(0, len(B), 400):
            b = B[z : z + 400]
            dep = (np.minimum(b[:, None, 1], F[None, :, 1]) - np.maximum(b[:, None, 0], F[None, :, 0])).min(2)
            dep[:, own == n] = -1
            tests += dep.size
            for i, j in zip(*np.where(dep > 0.5)):
                h = hits[n, T[z + i][0], T[z + i][1], *tag[j]]
                h[0] = max(h[0], round(float(dep[i, j]), 1))
    return hits, tests, len(F)


def full(m):
    """Every part, stage body, bracket and motor of a machine in every recorded pose, in factory coordinates: pose, item, low and high corner."""
    import csv, re, bodies

    d, M = rails.mounts()
    q = json.loads((H / 'data/source.json').read_text())[m]
    L = [(p['name'], p['group'], *(np.array(v, float) for v in box(p))) for p in q['parts']]
    T = [(b['name'], b['group'], b['centre'], b['size']) for b in bodies.load(motors=False).get(m, [])]
    for v in csv.DictReader(open(H / 'data/motor_space.csv', encoding='utf-8')):
        if v['machine'] == m and v['box']:
            T.append(
                (
                    'motor ' + v['item'],
                    v.get('group')
                    or next(
                        p['group']
                        for p in q['parts']
                        if re.sub(r' wall ?\d', '', p['name']) == v['item'].split(' + ')[0]
                    ),
                    [float(k) for k in v['centre'].split()],
                    [float(k) for k in v['box'].split('x')],
                )
            )
    L += [
        (n, k, np.array(c, float) - np.array(s, float) / 2, np.array(c, float) + np.array(s, float) / 2)
        for n, k, c, s in T
    ]
    a, t = M[m], d[m]
    B = np.array(
        [
            [np.array([lo, hi]) + np.array((o.get(k) or [0, 0, 0])[:3]) for _, k, lo, hi in L]
            for o in q['poses'] or [{}]
        ],
        float,
    ) * np.array(a['sign']) + np.array(a['offset'])
    if t['yaw']:
        B = np.stack([-B[..., 1], B[..., 0], B[..., 2]], -1)
    B = B + np.array(t['offset'])
    return np.stack([B.min(2), B.max(2)], 2)


def against_guard():
    """Every machine with its rails, brackets and motors through every recorded move, and every cell as it stands, against the guard with its hoods."""
    import csv

    G = guard.bodies()
    lo, hi = (np.array([b[k] for b in G], float) for k in (1, 2))
    g = json.loads((H / 'data/source.json').read_text())
    d, M = rails.mounts()
    bad, tests = {}, 0
    for m in sorted(n for n in g if n in d and n in M):
        V = full(m)
        i, j = np.array(g[m]['moves'] or [(0, 0)]).T
        a, b = np.minimum(V[i, :, 0], V[j, :, 0]).reshape(-1, 3), np.maximum(V[i, :, 1], V[j, :, 1]).reshape(-1, 3)
        # only what comes near the guard at all
        near = (a[:, 0] < guard.outline()[0] + 95) | (b[:, 0] > guard.outline()[1] - 95) | (a[:, 1] < guard.outline()[2] + 95) | (b[:, 1] > guard.outline()[3] - 95)  # fmt: skip
        a, b = a[near], b[near]
        for z in range(0, len(a), 20000):
            dep = (np.minimum(b[z : z + 20000, None], hi) - np.maximum(a[z : z + 20000, None], lo)).min(2)
            tests += dep.size
            for k in np.unique(np.where(dep > 0.5)[1]):
                bad[m, G[k][0]] = max(bad.get((m, G[k][0]), 0), round(float(dep[:, k].max()), 1))
    for cell in ('Motors', 'Mill', 'Lathe', 'Gauge', 'Axis'):
        L = []
        for r in csv.DictReader(open(H / cell / 'data/shapes.csv', encoding='utf-8')):
            if r['what'] == 'add':
                p, q = (np.array([float(r[k + e]) for k in 'xyz']) for e in '01')
                R = 0.0 if r['shape'] == 'box' else float(r['r'] or 0) * (np.abs(q - p) < 1e-6)
                L.append((np.minimum(p, q) - R, np.maximum(p, q) + R))
        a, b = (np.array([v[k] for v in L]) for k in (0, 1))
        dep = (np.minimum(b[:, None], hi) - np.maximum(a[:, None], lo)).min(2)
        tests += dep.size
        for k in np.unique(np.where(dep > 0.5)[1]):
            bad[cell + ' cell', G[k][0]] = round(float(dep[:, k].max()), 1)
    return bad, tests, len(G)


def parked(a, b):
    """Positions in which a is clear of everything b ever reaches, and the other way round."""
    A, B = full(a), full(b)
    env = lambda V: np.stack([V[:, :, 0].min(0), V[:, :, 1].max(0)], 1)
    hit = lambda X, Y: (
        (np.minimum(X[:, None, 1], Y[None, :, 1]) - np.maximum(X[:, None, 0], Y[None, :, 0])).min(2) > 0.5
    ).any()
    return (
        [i for i, v in enumerate(A) if not hit(v, env(B))],
        len(A),
        [i for i, v in enumerate(B) if not hit(v, env(A))],
        len(B),
    )


def shared():
    """Pairs of machines whose travels cross. Each needs a permission from the site controller before either enters the shared space."""
    import layout as Y, csv

    d, M = rails.mounts()
    g = json.loads((H / 'data/source.json').read_text())
    inst = [n for n in d if ('N02' if n.startswith('N02') else n) in g and n in M]
    V = {}
    for n in inst:
        b = Y.local(g['N02' if n.startswith('N02') else n])[1]
        if len(b):
            V[n] = np.unique(Y.world(M[n], d[n], b).round(1), axis=0)
    out = []
    K = list(V)
    for i, a in enumerate(K):
        for b in K[i + 1 :]:
            A, B = V[a], V[b]
            if np.any(A[:, 0].min(0) > B[:, 1].max(0)) or np.any(B[:, 0].min(0) > A[:, 1].max(0)):
                continue
            dep = (np.minimum(A[:, None, 1], B[None, :, 1]) - np.maximum(A[:, None, 0], B[None, :, 0])).min(2)
            if (dep > 0.5).any():
                pa, na, pb, nb = parked(a, b)
                out.append(
                    dict(
                        machine_a=a,
                        machine_b=b,
                        overlap_mm=round(float(dep.max()), 1),
                        clear_positions_a=f'{len(pa)} of {na}',
                        clear_positions_b=f'{len(pb)} of {nb}',
                        wait_a=' '.join(str(i) for i in range(na) if i not in pa),
                        wait_b=' '.join(str(i) for i in range(nb) if i not in pb),
                        rule='one machine at a time: the site controller gives one permission, dropped on any stop. A machine may only enter its listed positions (numbered as in source.json) with the permission, and the other must stand in a clear one',
                    )
                )
    with open(H / 'Electrical/interlocks.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(
            f,
            [
                'machine_a',
                'machine_b',
                'overlap_mm',
                'clear_positions_a',
                'clear_positions_b',
                'wait_a',
                'wait_b',
                'rule',
            ],
            lineterminator='\n',
        )
        w.writeheader()
        w.writerows(out)
    return out


if __name__ == '__main__':
    h, t, f = main()
    print(f'{t / 1e6:.1f} million box tests | fixed parts {f} | part pairs that meet {len(h)}')
    by = C.defaultdict(list)
    for (n, p, w, m, q), v in h.items():
        by[n, m].append((v[0], p + (' (work)' if w else ''), q))
    for k, v in sorted(by.items(), key=lambda x: -len(x[1])):
        v.sort(reverse=True)
        print(k, len(v), v[:3])
    s = shared()
    print(
        'pairs that share space and need an interlock',
        len(s),
        [(x['machine_a'], x['machine_b'], x['overlap_mm']) for x in s][:12],
    )
    none = [x for x in s if x['clear_positions_a'][:2] == '0 ' or x['clear_positions_b'][:2] == '0 ']
    print(
        'clear positions',
        [(x['machine_a'], x['clear_positions_a'], x['machine_b'], x['clear_positions_b']) for x in s],
        '| pairs with nowhere to wait',
        len(none),
    )
    past, tests, n = against_guard()
    print(f'guard: {n} bodies, {tests / 1e6:.1f} million box tests | meets', past or 'nothing')
    sys.exit(1 if h or none or past else 0)
