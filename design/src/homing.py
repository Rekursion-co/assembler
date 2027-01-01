"""Can every step motor axis go alone from home over its home switch, and as far behind it as the program does (Control/ethercat.py, swing), without touching anything? Proven either by a recorded list
that begins with exactly that move and goes as far, or by moving the boxes of everything that rides on the axis. A turning axis is turned in small steps with the test of sweep.py. Writes Electrical/home_switches.csv (what to mount and where it changes). An axis that is blocked on the side of its travel gets its switch on the other
side of home (Control/home_side.json, read by build_plant.py). Exit code 1 if an axis is free on neither side."""

import csv, itertools, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np
import bodies, sweep
from homeswitch import FAST, INDUCTIVE, LEVER, PLUNGER, near
from control import trace
from rewrite import changed

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'Control'))
from ethercat import swing

H = pathlib.Path(__file__).resolve().parents[1]
vec = lambda e: [0.0] * 5 if not e else [*map(float, e[:3]), 0.0, float(e[4]) if len(e) > 4 else 0.0]


def inside(a, r):
    """A thin part on the axis of a bearing or a ring stands in its bore."""
    return bool(re.search(r' (bearing_\d+|ring)$', r['name'])) and all(
        abs(a['centre'][i] - r['centre'][i]) < 0.1 and a['size'][i] < 0.65 * r['size'][i] for i in range(2)
    )


def spins(m, q, tr, group, by, gone, block=False):
    """Turns what this axis turns from home by so many degrees, everything else at home. What it meets that it did not touch before. None: no list turns it.
    block: puts a cube of 1.6 mm in the way of the corner that swings furthest, which has to be found. 'round' where every part is so round or so near to the centre that nothing can stand in the way.
    """
    ride = place = None
    for L in tr.values():
        for st in L:
            mv = st.get('move') or {}
            e = mv.get(group)
            if not e or len(e) < 8 or abs(float(e[4])) < 1e-6:
                continue
            place = place or (e[3], *map(float, e[5:8]))
            w = {h for h, v in mv.items() if len(v) >= 8 and v[3:8] == e[3:8]}
            ride = w if ride is None else ride & w
    if ride is None:
        return None
    q = dict(q, parts=[p for p in q['parts'] if p['id'] not in gone.get(m, ())])
    if block:
        at, k = np.array(place[1:]) + np.array(q['offset'], float), 'xyz'.find(place[0])
        solids = [b for p in q['parts'] if p['group'] in ride for b in sweep.solid(m, p)]
        turns = [
            b
            for p in q['parts']
            if p['group'] in ride
            for b in [sweep.solid(m, p)]
            if sweep.turned(p, b, k, at, by, (m, p['group']) in sweep.OWN) is not b
        ]
        R, best = sweep.rotm(k, by), None
        for l, u in (b for L in turns for b in L):  # a disc on the axis has no corners
            for c in (
                c for i in (0.05, 0.2) for c in itertools.product(*zip(l * (1 - i) + u * i, l * i + u * (1 - i)))
            ):
                z = R @ (np.array(c) - at) + at
                clear = min(max((a - 0.9 - z).max(), (z - b - 0.9).max()) for a, b in solids)
                if clear > 0 and (best is None or clear > best[0]):
                    best = clear, z
        if best is None:
            return 'round'
        q = dict(
            q,
            parts=[p for p in q['parts'] if p['group'] in ride]
            + [
                dict(
                    q['parts'][0],
                    id='planted',
                    name='planted',
                    group='planted',
                    centre=list(best[1]),
                    size=[1.6] * 3,
                    payload=False,
                )
            ],
        )
    N = {p['id']: p['name'] for p in q['parts']}
    pose = lambda b: {'move': {h: [0, 0, 0, place[0], b, *place[1:]] for h in ride}}
    go = lambda *L: sweep.run((m, q, 0.3, dict(traces=dict(home=[pose(b) for b in L]))))[1]
    rest, far = go(0.0), go(0.0, by)
    known = lambda a, b: any(c[0] == m and (c[1] in a and c[2] in b or c[1] in b and c[2] in a) for c in sweep.EXPECT)
    return [(N[a], N[b], d) for (a, b), d in far.items() if d > rest.get((a, b), 0.0) + 0.4 and not known(N[a], N[b])]


def main(seed=False):
    plant = json.loads((H / 'Control/plant.json').read_text(encoding='utf-8'))
    g = json.loads((H / 'data/source.json').read_text())
    X = {x['axis']: x for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8'))}
    B = bodies.load()
    REP = bodies.replaced()
    gone = sweep.built()
    rows = []
    bad = []
    how = C.Counter()
    turn = {}
    spun = {}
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
            far = abs(a['edge']) + swing(a)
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
                            and d[j] * s >= far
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
                D[k] = s * (far if not seed else 40)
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
            if k < 0:
                hit = spins(m, q, tr, x['group'], s * far, gone, seed)
                if seed:
                    spun[n] = (
                        'round'
                        if hit == 'round'
                        else 'found' if any('planted' in h[:2] for h in hit or ()) else 'missed'
                    )
                    hit = []
                elif hit is None:
                    hit = [('no list turns it, so nothing is known about its centre', '', 0)]
                elif hit and not seed and not spins(m, q, tr, x['group'], -s * far, gone):
                    turn[n] = -s
                    hit = []
            w = (
                'first move of a recorded list'
                if first and k >= 0
                else 'boxes moved' if k >= 0 else f'turned by {far:g} degrees in small steps'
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
                        switch=INDUCTIVE if n in FAST else PLUNGER if abs(a['edge']) < 1 else LEVER,
                        home_side='+' if s > 0 else '-',
                        changes_at=a['edge'],
                        unit=a['unit'],
                        free=('NO: ' + str(hit[0])) if hit else w,
                        mount=(
                            near(n)
                            if n in FAST
                            else f"micro switch {'SS-01, with a pin and no lever,' if abs(a['edge']) < 1 else 'SS-01GL'} on the bearing block at the home end, 3 mm steel flag on the moving part; slotted flag on the output shaft for a turning axis, its edge at least 10 mm from the centre. The bench test measures the exact place, so 0.5 mm is good enough"
                        )
                        + (
                            ' - here 0.2 mm, this axis has only 1 mm of room: mount it in a slot'
                            if abs(a['edge']) < 1
                            else (
                                ' - here 0.2 mm, the slide has only 3 mm behind its home: look that the carriage can go 2.8 mm past home before you turn the motor on'
                                if 'room' in a
                                else ''
                            )
                        ),
                    )
                )
    if seed:
        return bad, C.Counter(spun.values())
    if turn:
        f_.write_text(json.dumps({**fixed, **turn}, indent=0))
        print('switch moved to the other side of home, run Control/build_plant.py again:', turn)
    with changed(H / 'Electrical/home_switches.csv') as f:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    s_, spun = main(True)
    print(
        f'home switches {len(rows)} on {sum(how.values())} axes {dict(how)} | not free {len(bad)} | with a 40 mm move put in, {len(s_)} axes are found blocked | a block in the way of a turning axis: {dict(spun)}'
    )
    [print('  ', b) for b in bad]
    return bad or not s_ or spun['missed'] or not spun['found']


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
