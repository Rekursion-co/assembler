"""Can every step motor axis go alone from home over its home switch (2.2 mm or degrees) without touching anything? Proven either by a recorded list that begins with exactly that move,
or by moving the boxes of everything that rides on the axis. Writes Electrical/home_switches.csv (what to mount and where it changes). An axis that is blocked on the side of its travel gets its switch on the other
side of home (Control/home_side.json, read by build_plant.py). Exit code 1 if an axis is free on neither side."""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np
import bodies
from homeswitch import FAST, near
from control import trace

H = pathlib.Path(__file__).resolve().parents[1]
FAR = 2.2
vec = lambda e: [0.0] * 5 if not e else [*map(float, e[:3]), 0.0, float(e[4]) if len(e) > 4 else 0.0]


def inside(a, r):
    """A thin part on the axis of a bearing or a ring stands in its bore."""
    return bool(re.search(r' (bearing_\d+|ring)$', r['name'])) and all(
        abs(a['centre'][i] - r['centre'][i]) < 0.1 and a['size'][i] < 0.65 * r['size'][i] for i in range(2)
    )


def main(seed=False):
    plant = json.loads((H / 'Control/plant.json').read_text(encoding='utf-8'))
    g = json.loads((H / 'data/source.json').read_text())
    X = {x['axis']: x for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8'))}
    B = bodies.load()
    REP = bodies.replaced()
    rows = []
    bad = []
    how = C.Counter()
    turn = {}
    f_ = H / 'Control/home_side.json'
    fixed = json.loads(f_.read_text()) if f_.exists() else {}
    for m, c in plant['machines'].items():
        q = g[m]
        P = [p for p in q['parts'] if p['id'] not in REP.get(m, ()) or p['payload']] + [
            dict(b, name=b['name']) for b in B.get(m, [])
        ]
        lo = np.array([p['centre'] for p in P], float) - np.array([p['size'] for p in P], float) / 2
        hi = lo + np.array([p['size'] for p in P], float)
        G = [p['group'] for p in P]
        tr = trace.run(m)['traces']
        for n, a in c['axes'].items():
            if 'edge' not in a:
                continue
            x = X[n]
            s = 1 if a['edge'] > 0 else -1
            k = 'xyz'.find(x['dir'])
            first = False
            ride = None
            also = None
            for L in tr.values():
                pos = C.defaultdict(lambda: [0.0] * 5)
                one = True
                for st in L:
                    if 'move' not in st:
                        continue
                    mv = {h: [v - w for v, w in zip(vec(e), pos[h])] for h, e in st['move'].items()}
                    for h, e in pos.items():
                        if h not in st['move'] and any(e):
                            mv[h] = [-v for v in e]
                    d = mv.get(x['group'])
                    j = k if k >= 0 else 4
                    if d and abs(d[j]) > 1e-3:
                        w = {h for h, e in mv.items() if abs(e[j] - d[j]) < 1e-3}
                        also = w if also is None else also & w  # the axis may never move alone in the lists
                    if d and abs(d[j]) > 1e-3 and all(abs(v) < 1e-3 for i, v in enumerate(d[:3]) if i != j):
                        w = {h for h, e in mv.items() if abs(e[j] - d[j]) < 1e-3}
                        ride = w if ride is None else ride & w
                        if (
                            one
                            and d[j] * s > 0
                            and all(
                                h in w and all(abs(v) < 1e-3 for i, v in enumerate(e[:3]) if i != j)
                                for h, e in mv.items()
                                if any(abs(v) > 1e-3 for v in e)
                            )
                        ):
                            first = True
                    one = False if any(any(abs(v) > 1e-3 for v in e) for e in mv.values()) else one
                    for h in set(mv) | set(st['move']):
                        pos[h] = vec(st['move'].get(h))
            ride = (ride or also or set()) | {x['group']}
            hit = []
            if not first and k >= 0:
                I = np.array([h in ride for h in G])
                A, Z = np.flatnonzero(I), np.flatnonzero(~I)
                D = np.zeros(3)
                D[k] = s * (abs(a['edge']) + 0.7 * min(1.0, abs(a['edge']) / 1.5) if not seed else 40)
                dep = lambda t: (
                    np.minimum(hi[A][:, None] + t, hi[Z][None]) - np.maximum(lo[A][:, None] + t, lo[Z][None])
                ).min(2)

                def meets(D):
                    d0, d1 = dep(0 * D), dep(D)
                    return [
                        (P[A[i]]['name'], P[Z[j]]['name'], round(float(d1[i, j]), 1))
                        for i, j in zip(*np.where((d1 > 0.5) & (d1 > d0 + 0.4) & (d0 < 0.3)))
                        if not inside(P[A[i]], P[Z[j]])
                    ]

                hit = meets(D)
                if hit and not seed and not meets(-D):
                    turn[n] = -s
                    hit = []
                if hit and '-v' in sys.argv:
                    print(
                        n,
                        'rides',
                        sorted(ride),
                        'other side',
                        meets(-D)[:2],
                        [(p['name'], p['group']) for p in P if p['name'] in hit[0][:2]],
                    )
            w = (
                'first move of a recorded list'
                if first
                else 'boxes moved' if k >= 0 else 'turns 2.2 degrees, its lists turn it from the same place'
            )
            how[w] += 1
            if hit:
                bad.append((n, hit[:3]))
            for d in a['drives']:
                rows.append(
                    dict(
                        axis=n,
                        drive=d,
                        item=x['items'],
                        home_side='+' if s > 0 else '-',
                        changes_at=a['edge'],
                        unit=a['unit'],
                        free=('NO: ' + str(hit[0])) if hit else w,
                        mount=(
                            near(n)
                            if n in FAST
                            else 'micro switch SS-5GL on the bearing block at the home end, 3 mm steel flag on the moving part; slotted flag on the output shaft for a turning axis. The bench test measures the exact place, so 0.5 mm is good enough'
                        )
                        + (
                            ' - here 0.2 mm, this axis has only 1 mm of room: mount it in a slot'
                            if abs(a['edge']) < 1
                            else ''
                        ),
                    )
                )
    if seed:
        return bad
    if turn:
        f_.write_text(json.dumps({**fixed, **turn}, indent=0))
        print('switch moved to the other side of home, run Control/build_plant.py again:', turn)
    with open(H / 'Electrical/home_switches.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    s_ = main(True)
    print(
        f'home switches {len(rows)} on {sum(how.values())} axes {dict(how)} | not free {len(bad)} | with a 40 mm move put in, {len(s_)} axes are found blocked'
    )
    [print('  ', b) for b in bad]
    return bad or not s_


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
