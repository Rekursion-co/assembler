"""Laser distance sensors work only at the right distance from what they look at. The study drew most of them too close. Cameras are placed by sight.py.
This finds a place for the real body at its working distance, straight or folded once by a 45 degree mirror, clear of every part, motor and
neighbour in every recorded pose, with a free line of sight at the moment of measuring. fit.py uses it for every item in AIM.
"""

import itertools, re, sys

sys.dont_write_bytecode = True
import numpy as np, watches
from brackets import swept, box

nm = lambda s: re.sub(r' wall ?\d', '', s)
HG = dict(
    body=(31, 44, 20), near=26, far=34
)  # HG-C1030-P and our own T1: 25 mm deep, and 6 mm behind them for the wires
FINE = dict(body=(30, 46, 20), near=22, far=28)
MIDL = dict(body=(25, 44, 20), near=40, far=60)
LONG = dict(body=(25, 44, 20), near=70, far=130, best=85)
STEP = dict(body=(30, 46, 20), near=37, far=43)
TUBE = dict(
    HG, at=(990.0, 2240.0, 653.5), what='the tube in the chuck'
)  # between the cup that lifts it and the parting insert
LAMP = dict(body=(13, 28, 6.4), near=4, far=60, best=20, fold=False)
# machine, item: sensor, direction it looks in, what it looks at, brackets of its own that are replaced, how far the spot may move (x, y, z)
AIM = {
    ('E-Metrology', 'radial laser-80'): (FINE, '+x', 'upper pack', '', (0, 0, 7)),
    ('E-Metrology', 'radial laser60'): (FINE, '-x', 'upper pack', '', (0, 0, 7)),
    ('E-Metrology', 'face laser'): (FINE, '-z', 'upper pack', '', (4, 12, 0)),
    ('H-Datum-fixture', 'Comparator0'): (HG, '-z', 'Pallet', 'Stylus0', (12, 20, 0)),
    ('H-Datum-fixture', 'Comparator1'): (HG, '-z', 'Pallet', 'Stylus1', (12, 20, 0)),
    ('H-Datum-fixture', 'Comparator2'): (HG, '-z', 'Pallet', 'Stylus2', (30, 25, 0)),
    ('H-Assembly-jig', 'gap sensor-120'): (HG, '-y', 'coupon-120', '', (30, 0, 3)),
    ('H-Assembly-jig', 'gap sensor120'): (HG, '-y', 'coupon120', '', (30, 0, 3)),
    ('H-Form-press', 'Thickness laser'): (HG, '-z', 'Web', '', (10, 25, 0)),
    ('C-Forge-verification', 'depth gauge'): (HG, '-z', 'golden bridge', '', (10, 34, 0)),
    ('E-Distribution', 'Seat laser'): (LONG, '-z', 'Die', '', (10, 10, 0)),
    ('S-Reference-witness', 'Optical comparator'): (STEP, '-z', 'Step40', 'Objective', (5, 5, 0)),
    ('H-Turning', 'Optical gauge'): (TUBE, '+x', '', '', (0, 0, 1)),
    ('N05', 'laser15'): (LAMP, '-y', '.*bit', '', (0, 0, 10)),
}


MIRROR = 12.5, 2.0  # mm: side and thickness, Edmund Optics 43-790


def seat(M, E, D):
    """Room of a mirror at 45 degrees with the wedge behind it. M: middle of its face, E: towards the sensor, D: towards the target."""
    lo, hi = M - 6.5, M + 6.5
    for i in range(3):
        e = E[i] + D[i]
        if e:
            lo[i], hi[i] = M[i] - (7.5 if e > 0 else 4.6), M[i] + (4.6 if e > 0 else 7.5)
    return lo, hi


AIM.update(watches.aims())  # the eyes of the monitoring duties, inputs/watches.csv


def spots(q, p, d, pat, S={}):
    """Points on the target the sensor looks at, seen from the sensor's own group, one per distinct distance."""
    k = 'xyz'.index(d[1])
    s = 1 if d[0] == '+' else -1
    o = [i for i in range(3) if i != k]
    lo, hi = (np.array(v, float) for v in box(p))
    c = (lo + hi) / 2
    if 'face' in S:  # the place is given: from here, not from the drawn block
        lo = hi = c = np.array(S['face'], float)
    out = {}
    if 'at' in S:
        T = np.array(S['at'])
        return (
            [
                (
                    abs(T[k] - (hi[k] if s > 0 else lo[k])),
                    next((n for n, P in enumerate(q['poses']) if (P.get('bar') or [0, 0, 0])[2] > 50), 0),
                    T,
                    T - 25,
                    T + 25,
                    None,
                    S['what'],
                )
            ],
            k,
            s,
        )
    if pat[0] == '=':
        T = c.copy()
        T[k] = float(pat[1:])
        return (
            [
                (
                    abs(T[k] - (hi[k] if s > 0 else lo[k])),
                    0,
                    T,
                    c - 25,
                    c + 25,
                    None,
                    'the code, 9 mm below the drawn lens',
                )
            ],
            k,
            s,
        )
    for n, P in enumerate(q['poses'] or [{}]):
        a = np.array((P.get(p['group']) or [0, 0, 0])[:3], float)
        for t in q['parts']:
            if t['id'] == p['id'] or not re.fullmatch(pat, nm(t['name'])):
                continue
            v = np.array((P.get(t['group']) or [0, 0, 0])[:3], float) - a
            l, h = (np.array(u, float) + v for u in box(t))
            if not all(l[i] - 25 < c[i] < h[i] + 25 for i in o):
                continue
            f = l[k] if s > 0 else h[k]
            g = (f - (hi[k] if s > 0 else lo[k])) * s
            if g < -0.5:
                continue
            T = np.array(
                [np.clip(c[i], min(l[i] + 2, (l[i] + h[i]) / 2), max(h[i] - 2, (l[i] + h[i]) / 2)) for i in range(3)]
            )
            T[k] = f
            out.setdefault(tuple(T.round(0)), (g, n, T, l, h, t['id'], t['name']))
    return sorted(out.values(), key=lambda v: v[0])[:12], k, s


def one(a):
    m, item, q, ext, had = a
    S, d, pat, skip, free = AIM[m, item]
    dep, H_, W_ = S['body']
    mid = S.get('best', (S['near'] + S['far']) / 2)
    p = next(p for p in q['parts'] if nm(p['name']) == item)
    pts, k, s = spots(q, p, d, pat, S)
    g = p['group']
    if not pts:
        return dict(result='NO TARGET')
    gone = {t['id'] for t in q['parts'] if t['id'] == p['id'] or skip and re.fullmatch(skip, nm(t['name']))}
    tv = np.array([(P.get(g) or [0, 0, 0])[:3] for P in q['poses'] or [{}]], float)
    ob = np.array([b for t in [t for t in q['parts'] if t['id'] not in gone] + had for b in swept(q, t, g)], float)
    es = np.stack([ext[:, 0] - tv.max(0), ext[:, 1] - tv.min(0)], 1)
    c0 = np.array(p['centre'], float)
    ob = np.concatenate([ob, es])
    c0 = np.array(S.get('at', S.get('face', c0)), float)
    ob = ob[np.all((ob[:, 0] < c0 + 260) & (ob[:, 1] > c0 - 260), 1)]
    free_ = lambda lo, hi, O: not np.any(np.all((lo + 0.5 < O[:, 1]) & (hi - 0.5 > O[:, 0]), 1)) if len(O) else True
    D = np.zeros(3)
    D[k] = s
    o = [i for i in range(3) if i != k]
    steps = lambda r: sorted({0.0, *(x for v in range(2, int(r) + 1, 4) for x in (v, -v)), r, -r}, key=abs)
    for slot, fold in (
        (8, False),
        (8, True),
        (0, False),
        (0, True),
    ):  # straight views first, a mirror only where none fits
        if fold and S.get('fold') is False:
            continue
        #                                       # first try with room to slide the body 8 mm both ways, because the beam does not leave from the middle
        for gap, n, T0, l, h, tid, tname in pts:
            P = q['poses'][n] if q['poses'] else {}
            a = np.array((P.get(g) or [0, 0, 0])[:3], float)
            now = [
                (np.array(u) + np.array((P.get(t['group']) or [0, 0, 0])[:3]) - a)
                for t in q['parts'] + had
                if t['id'] not in gone and t['id'] != tid and t.get('material') != 'glass'
                for u in [box(t)]
            ]
            NW = np.array(now, float)
            for u0, u1 in sorted(
                itertools.product(steps(free[o[0]]), steps(free[o[1]])), key=lambda v: abs(v[0]) + abs(v[1])
            ):
                T = T0.copy()
                T[o[0]] += u0
                T[o[1]] += u1
                if any(not l[i] <= T[i] <= h[i] for i in o):
                    continue
                for r in sorted(
                    np.arange(S['near'], S['far'] + 0.1, 2 if S['far'] - S['near'] < 20 else 5),
                    key=lambda v: abs(v - mid),
                ):

                    def body(front, e, ax):
                        c = front + e * dep / 2
                        z = np.zeros(3)
                        z[ax] = dep
                        oo = [i for i in range(3) if i != ax]
                        return [
                            (
                                c,
                                np.array(
                                    [dep if i == ax else (H_ + 2 * slot if i == oo[f] else W_) for i in range(3)], float
                                ),
                                np.array([dep if i == ax else (H_ if i == oo[f] else W_) for i in range(3)], float),
                            )
                            for f in (0, 1)
                        ]

                    F = T - D * r
                    for c, big, real in (body(F, -D, k) if not fold else ()):
                        if free_(c - big / 2, c + big / 2, ob) and free_(
                            np.minimum(F, T - D) - 2 * (1 - abs(D)), np.maximum(F, T - D) + 2 * (1 - abs(D)), NW
                        ):
                            return dict(
                                result=f'looks from {r:.0f} mm', centre=c, size=real, slot=slot, target=tname, group=g
                            )
                    if not fold:
                        continue
                    for r1 in range(10, int(r) - 9, 3):
                        M = T - D * r1
                        for ax in o:
                            for e in (-1, 1):
                                E = np.zeros(3)
                                E[ax] = e
                                if not free_(*seat(M, E, D), ob):
                                    continue
                                F2 = M + E * (r - r1)
                                for c, big, real in body(F2, E, ax):
                                    if H_ > W_ and real[3 - k - ax] != H_:
                                        continue  # light goes out and comes back side by side along the mirror
                                    B = np.minimum(M, F2) - 2 * (1 - abs(E)), np.maximum(M, F2) + 2 * (1 - abs(E))
                                    A = np.minimum(M, T - D) - 2 * (1 - abs(D)), np.maximum(M, T - D) + 2 * (1 - abs(D))
                                    if free_(c - big / 2, c + big / 2, ob) and free_(*B, NW) and free_(*A, NW):
                                        return dict(
                                            result=f'looks from {r:.0f} mm through a mirror',
                                            centre=c,
                                            size=real,
                                            slot=slot,
                                            target=tname,
                                            group=g,
                                            mirror=M,
                                        )
    return dict(result='NO ROOM')


if __name__ == '__main__':
    import csv, json, pathlib, time, rails, bodies, concurrent.futures as cf

    H = pathlib.Path(__file__).resolve().parents[1]
    t = time.time()
    g = json.loads((H / 'data/source.json').read_text())
    W = rails.world()
    fr = rails.frame()
    mb = rails.motor_boxes()
    jobs = []
    for m, i in AIM:
        had = [
            dict(
                centre=[float(k) for k in v['centre'].split()],
                size=[float(k) for k in v['box'].split('x')],
                group=v.get('group')
                or next(p['group'] for p in g[m]['parts'] if nm(p['name']) == v['item'].split(' + ')[0]),
                id='',
            )
            for v in csv.DictReader(open(H / 'data/motor_space.csv', encoding='utf-8'))
            if v['machine'] == m and v['box']
        ] + bodies.load(motors=False).get(m, [])
        jobs.append(
            (
                m,
                i,
                g[m],
                rails.outside(
                    {**W, **{f'motor {n}': (np.array([v[3:]]), {}) for n, v in enumerate(mb) if v[0] != m}}, fr, m
                ),
                had,
            )
        )
    with cf.ProcessPoolExecutor(8) as ex:
        for j, r in zip(jobs, ex.map(one, jobs)):
            print(
                j[0],
                '|',
                j[1],
                '|',
                r['result'],
                '|',
                r.get('target'),
                '| slot',
                r.get('slot'),
                '| moved',
                (
                    round(
                        float(
                            np.linalg.norm(
                                r['centre']
                                - np.array(next(p for p in j[2]['parts'] if nm(p['name']) == j[1])['centre'])
                            )
                        )
                    )
                    if 'centre' in r
                    else ''
                ),
                '| mirror' if 'mirror' in r else '',
            )
    print(round(time.time() - t, 1), 's')
