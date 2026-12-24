"""Drive every machine through its recorded motion and look for parts that run into each other. Independent of finalise.py.

Each recorded step is split so that nothing moves more than 8 mm or turns more than 6 degrees between tests. Two groups that turn
together are tested in their own frame. Other turned parts use the box around the turned shape, which can only over-report.
"""

import trace, json, sys, math, pathlib, collections as C, concurrent.futures as cf
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
A75 = H.parents[1] / 'A75/Replication/Autonomy/Cell'
BORE = json.loads((H / 'study/R3/Handoff/cuts.json').read_text())
# Contacts that are the process itself, or live inside one purchased item. machine, name a, name b, reason
EXPECT = [
    ('A-Datum-press', 'Socket', 'Insert', 'press fit being made'),
    ('H-Form-press', 'Bend', '', 'the sheet being bent'),
    ('H-Form-press', 'Lip', '', 'the sheet being bent'),
    ('H-Mill-drill', 'Coupon', 'Drill', 'the hole being drilled'),
    ('H-Polymer', 'nest envelope', '', 'outline of the print being built, not a solid'),
    ('N11', 'thread coupon', 'M3 root', 'thread'),
    ('N11', 'socket', 'hex envelope', 'bit in its socket'),
    ('N12', 'Screw', 'NutSleeve', 'thread'),
    ('H-Datum-fixture', 'Round', 'Seat lug', 'pin in its hole'),
    ('H-Datum-fixture', 'Relieved', 'Seat lug', 'pin in its hole'),
    ('H-Turning', 'Guided electric lift', 'Ram', 'rod inside its purchased actuator'),
    ('N03', 'sheet', 'cup', 'cup lips flex while the sheet is peeled'),
    (
        'A-Regrip-cradle',
        'hook',
        'Keyed square pallet',
        'hooks and pallet turn as one; the study left the hook offset unturned between 15 and 75 degrees',
    ),
    (
        'A-Regrip-cradle',
        'Hook tab',
        'Hook beam',
        'hooks and head turn as one; the study left the hook offset unturned during the turn. Along the rail itself nothing touches, checked in 1 mm steps',
    ),
    (
        'A-Regrip-cradle',
        'Hook tab',
        'Hook rail',
        'hooks and head turn as one; the study left the hook offset unturned during the turn. Along the rail itself nothing touches, checked in 1 mm steps',
    ),
    (
        'A-Regrip-cradle',
        'Hook carriage',
        'probe',
        'hooks and head turn as one; the study left the hook offset unturned during the turn. Along the rail itself nothing touches, checked in 1 mm steps',
    ),
    ('N03', 'cup', 'platen', 'bellows of the cup flexes while the sheet is peeled'),
    ('N20', 'Transfer screw', 'Rotary feeder', 'swivel of the purchased auger'),
]
OWN = {('E-Rotary', 'shoe')}  # round shoe turning on its own centre while pressed to the rotor


def solid(m, p):
    c, s = np.array(p['centre'], float), np.array(p['size'], float)
    lo, hi = c - s / 2, c + s / 2
    if p['shape'] != 'ring':
        return [(lo, hi)]
    q = BORE.get(m + '_' + p['id'], {}).get('dia', s[0] * 0.6) / 2 / math.sqrt(2)
    out = []
    for ax in (0, 1):
        a, b = lo.copy(), hi.copy()
        b[ax] = c[ax] - q
        out.append((a, b))
        a, b = lo.copy(), hi.copy()
        a[ax] = c[ax] + q
        out.append((a, b))
    return out


def rotm(ax, t):
    c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
    return np.array(
        [[[1, 0, 0], [0, c, -s], [0, s, c]], [[c, 0, s], [0, 1, 0], [-s, 0, c]], [[c, -s, 0], [s, c, 0], [0, 0, 1]]][ax]
    )


def turned(p, bx, ax, c, t, own=False):
    o = [i for i in range(3) if i != ax]
    axial = {'x': 0, 'y': 1, 'z': 2, 'ring': 2}.get(p['shape'], -1)
    mid = (min(b[0][i] for b in bx) / 2 + max(b[1][i] for b in bx) / 2 for i in o)
    if axial == ax and (own or all(abs(v - c[i]) < 0.05 for v, i in zip(mid, o))):
        return bx
    R = rotm(ax, t)
    out = []
    for lo, hi in bx:
        P = (
            np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - c
        ) @ R.T + c
        out.append((P.min(0), P.max(0)))
    return out


def run(a):
    m, q, tol, *given = a
    at = np.array(q['offset'])
    r = given[0] if given else trace.run(m)
    G = C.defaultdict(list)
    hits = {}
    seen = set()
    tests = 0
    for p in q['parts']:
        G[p['group']].append((p, solid(m, p)))
    names = sorted(G)
    lock = q.get('lock', {})

    def pose(mv, g):
        if len(lock.get(g, ())) == 3:
            o_, ax, f = lock[g]
            d = np.zeros(3)
            d[ax] = f * float((mv.get(o_) or [0, 0, 0])[ax])
            return d, None  # second stage pulled along by a belt loop
        v = mv.get(g)
        if v is None:
            return np.zeros(3), None
        d = np.array([float(x) for x in v[:3]])
        if g in lock:
            d[lock[g][0]] = lock[g][1]
        if len(v) < 8 or abs(float(v[4])) < 1e-9:
            return d, None
        return d, ('xyz'.find(v[3]), tuple(float(x) for x in v[5:8]), float(v[4]))

    pack = {
        g: (
            np.array([b[0] for _, bx in v for b in bx]),
            np.array([b[1] for _, bx in v for b in bx]),
            [p['id'] for p, bx in v for _ in bx],
        )
        for g, v in G.items()
    }
    memo = {}

    def boxes(g, rot):
        if rot is None:
            return pack[g][:2]
        k = (g, rot[0], rot[1], round(rot[2] % 360, 2))
        if k not in memo:
            bx = [b for p, bb in G[g] for b in turned(p, bb, rot[0], np.array(rot[1]) + at, rot[2], (m, g) in OWN)]
            memo[k] = np.array([b[0] for b in bx]), np.array([b[1] for b in bx])
        return memo[k]

    def test(g, h, dg, rg, dh, rh):
        nonlocal tests
        if rg and rh and rg == rh:
            R = rotm(rg[0], -rg[2])
            d = R @ (dg - dh)
            A, B = pack[g][:2], pack[h][:2]
            A = (A[0] + d, A[1] + d)
        else:
            A, B = boxes(g, rg), boxes(h, rh)
            A = (A[0] + dg - dh, A[1] + dg - dh)
        lap = lambda A, B: (np.minimum(A[1][:, None], B[1][None]) - np.maximum(A[0][:, None], B[0][None])).min(2)
        o = lap(A, B)
        tests += o.size
        if o.max() > tol and (rg is None) != (
            rh is None
        ):  # look again from the turning group's own frame; a real hit shows in both
            x, y, dd, ro = (g, h, dh - dg, rg) if rg else (h, g, dg - dh, rh)
            c = np.array(ro[1]) + at
            bx = [b for p, bb in G[y] for b in turned(p, [(l + dd, u + dd) for l, u in bb], ro[0], c, -ro[2])]
            o2 = lap(pack[x][:2], (np.array([b[0] for b in bx]), np.array([b[1] for b in bx])))
            o = np.minimum(o, o2 if rg else o2.T)
        if o.max() > tol:
            for x, y in zip(*np.nonzero(o > tol)):
                k = pack[g][2][x], pack[h][2][y]
                hits[k] = max(hits.get(k, 0), round(float(o[x, y]), 2))

    for t in r['traces'].values():
        prev = None
        for mv in (s['move'] for s in t if 'move' in s):
            for i, g in enumerate(names):
                d1, r1 = pose(mv, g)
                for h in names[i + 1 :]:
                    e1, s1 = pose(mv, h)
                    now = (g, h, tuple(d1 - e1), r1, s1)
                    d0, r0, e0, s0 = (*pose(prev, g), *pose(prev, h)) if prev else (d1, r1, e1, s1)
                    was = (tuple(d0 - e0), r0, s0)
                    if (now, was) in seen:
                        continue
                    seen.add((now, was))
                    turn = max(
                        abs((r1 or (0, 0, 0))[2] - (r0 or (0, 0, 0))[2]),
                        abs((s1 or (0, 0, 0))[2] - (s0 or (0, 0, 0))[2]),
                    )
                    n = max(
                        1, int(np.abs((d1 - e1) - (d0 - e0)).max() / 8) + 1, min(60, int(turn / 6) + 1) if turn else 1
                    )
                    full = turn > 360
                    for k in range(1, n + 1):
                        f = k / n
                        mixr = lambda a, b: (
                            None
                            if not (a or b)
                            else (
                                (b or a)[0],
                                (b or a)[1],
                                ((a or (0, 0, 0))[2] * (1 - f) + (b or (0, 0, 0))[2] * f) if not full else 360 * f,
                            )
                        )
                        test(g, h, d0 + (d1 - d0) * f, mixr(r0, r1), e0 + (e1 - e0) * f, mixr(s0, s1))
            prev = mv
    return m, hits, tests


def built():
    """Drawn boxes that a real drive, slide or unit has replaced: the real bodies are tested in every position by stagecheck.py, slideown.py, units.py and feeds.py."""
    import bodies, slidein

    R = {m: set(v) for m, v in bodies.replaced().items()}
    S = json.loads((H / 'data/source.json').read_text())
    names = C.defaultdict(set)
    for e in json.loads((H / 'Slides/plan.json').read_text()):
        names[e['machine']].add(e['item'])
    for e in json.loads((H / 'Slides/own.json').read_text()):
        names[e['machine']] |= set(e['replaces'])
    for m, L in names.items():
        R.setdefault(m, set()).update(
            p['id'] for p in S[m]['parts'] if not p['payload'] and (p['name'] in L or slidein.bare(p['name']) in L)
        )
    return R


def main(src=None, tol=0.3, names=None):
    g = src or json.loads((H / 'data/source.json').read_text())
    out = {}
    n = 0
    real = src is None
    gone = built() if real else {}
    if gone:
        g = {m: dict(q, parts=[p for p in q['parts'] if p['id'] not in gone.get(m, ())]) for m, q in g.items()}
    with cf.ProcessPoolExecutor(8) as ex:
        for m, h, k in ex.map(run, [(m, g[m], tol) for m in (names or g)]):
            N = {p['id']: p for p in g[m]['parts']}
            n += k
            L = []
            for (a, b), d in sorted(h.items()):
                A, B = N[a], N[b]
                why = next(
                    (
                        w
                        for mm, x, y, w in EXPECT
                        if mm == m and ((x in A['name'] and y in B['name']) or (x in B['name'] and y in A['name']))
                    ),
                    '',
                )
                if (
                    not why
                    and A['material'] == B['material'] == 'bought'
                    and A.get('family')
                    and A.get('family') == B.get('family')
                ):
                    why = 'inside one purchased item'
                L.append((A, B, d, why))
            out[m] = L
    return out, n


if __name__ == '__main__':
    out, n = main(names=sys.argv[1:] or None)
    bad = 0
    for m, L in out.items():
        for a, b, d, why in L:
            bad += not why
            if not why or '-v' in sys.argv:
                print(m, '|', a['name'], f"@{a['group']}", '|', b['name'], f"@{b['group']}", d, why)
    print(
        len(out),
        'machines',
        f'{n / 1e6:.1f} million box tests',
        'expected contacts',
        sum(bool(w) for L in out.values() for *_, w in L),
        'COLLISIONS',
        bad,
    )
    sys.exit(1 if bad else 0)
