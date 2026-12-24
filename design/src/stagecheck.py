"""Independent check of stages.py and joins.py: takes the drawn stages out of every machine, puts the real bodies and their brackets in, and drives the
recorded motion again in fine steps with sweep.py. Also tests every new body against the parts of its own group. Exit code 1 if anything meets.
"""

import copy, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np
import bodies, sweep

H = pathlib.Path(__file__).resolve().parents[1]
# contacts that are the mechanism itself: role a, role b, within one stage
MESH = [
    {'rail', 'carriage'},
    {'unit', 'carriage'},
    {'screw line', 'nut'},
    {'rack', 'pinion'},
    {'belt loop', 'belt clamp'},
    {'motor', 'cover'},
    {'screw line', 'cover'},
    {'unit', 'cover'},
    {'gearbox', 'pinion'},
    {'gearbox', 'motor'},
    {'pinion', 'motor'},
    {'fixed block', 'cover'},
    {'fixed block', 'motor'},
    {'free block', 'cover'},
    {'pulley block', 'belt loop'},
    {'piece'},
]


def build(only=None, seed=None, units=False):
    g = json.loads((H / 'data/source.json').read_text())
    B, out = bodies.load(units=units), bodies.replaced()
    G = {}
    new = {}
    for m, L in B.items():
        if only and m not in only:
            continue
        q = copy.deepcopy(g[m])
        q['parts'] = [p for p in q['parts'] if p['id'] not in out[m] or p['payload']]
        gr = {p['group'] for p in g[m]['parts']}
        for i, b in enumerate(L):
            p = dict(b, id=f'~{i}', shape='box', material='stage', payload=False, product_g=0, family='')
            if seed and seed == (m, i):
                p['centre'] = [p['centre'][0] + 25, p['centre'][1] + 25, p['centre'][2] + 25]  # seeded fault
            q['parts'].append(p)
            new[m, p['id']] = p
        G[m] = q
    return G, new


def main(only=None, seed=None):
    G, new = build(only, seed)
    out, n = sweep.main(G)
    bad = []
    ok = 0
    for m, L in out.items():
        for a, b, d, why in L:
            x, y = new.get((m, a['id'])), new.get((m, b['id']))
            if not x and not y:
                continue
            if (
                x
                and y
                and x['of'] == y['of']
                and any({x['role'], y['role']} <= k and (len(k) == 1 or x['role'] != y['role']) for k in MESH)
            ):
                ok += 1
                continue
            if (
                x
                and y
                and x['of'][0] == y['of'][0]
                and x['of'][1].replace(' second stage', '') == y['of'][1].replace(' second stage', '')
                and {'belt clamp', 'carriage'} & {x['role'], y['role']}
                and d < 0.6
            ):
                ok += 1
                continue
            bad.append((m, a['name'], a['group'], b['name'], b['group'], round(float(d), 2)))
    worst = {}
    for b in bad:
        worst[b[:5]] = max(worst.get(b[:5], 0), b[5])
    bad = [(*k, v) for k, v in worst.items()]
    for m, q in G.items():  # standing together in one group
        by = C.defaultdict(list)
        [by[p['group']].append(p) for p in q['parts']]
        for gr, P in by.items():
            lo = np.array([p['centre'] for p in P], float) - np.array([p['size'] for p in P], float) / 2
            hi = lo + np.array([p['size'] for p in P], float)
            for i, p in enumerate(P):
                if p['id'][0] != '~':
                    continue
                o = (np.minimum(hi[i], hi) - np.maximum(lo[i], lo)).min(1)
                for j in np.flatnonzero(o > 0.3):
                    r = P[j]
                    if j == i or (r['id'][0] == '~' and j < i):
                        continue
                    if r['id'][0] == '~' and (r['of'] == p['of'] or {p['role'], r['role']} == {'piece'}):
                        continue  # pieces of one stage are one part or bolted together
                    if r.get('payload') or r['shape'] == 'ring':
                        continue
                    bad.append((m, p['name'], gr, r['name'], gr, round(float(o[j]), 2)))
    return bad, n, ok, len(new)


if __name__ == '__main__':
    import time

    t = time.time()
    only = [a for a in sys.argv[1:] if a[0] != '-'] or None
    bad, n, ok, k = main(only)
    print(
        k,
        'bodies and brackets |',
        f'{n / 1e6:.1f} million box tests |',
        ok,
        'working contacts | COLLISIONS',
        len(bad),
        round(time.time() - t, 1),
        's',
    )
    for b in bad[:80]:
        print('  ', *b[:1], '|', b[1], '@' + b[2], '|', b[3], '@' + b[4], b[5])
    sys.exit(1 if bad else 0)
