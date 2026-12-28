"""Where every camera stands, through which lens it looks, and the proof that what it checks is in the picture at that step.
inputs/sights.csv names for each of the 52 checks the target, the step and, where a machine must go to a better place for the look, that place.
fit.py calls one() to place a camera: the lens and the field of view fix the distance, the target fixes the line.
python src/sight.py           reads the places in Parts/choice.csv, proves every look in every recorded sequence, writes Control/sight.csv (checks) and Parts/lenses.csv (cameras)
python src/sight.py --test    spoils the table and the places in several ways and must find each fault
"""

import collections as C, csv, functools, itertools, json, math, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np
import aim, trace
from brackets import box, swept

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
nm = lambda s: re.sub(r' wall ?\d', '', s)
vec = lambda e: np.array([float(v) for v in ([] if e is None else list(e)[:3])] or [0.0, 0.0, 0.0])
# sensor: width and height in mm, pixels across. IMX335: 2592 x 1944 of 2.0 micrometres. IMX708: 4608 x 2592 of 1.4 micrometres
CHIP = {'IMX335-USB': (5.18, 3.89, 2592), 'IMX708-M12': (6.45, 3.63, 4608)}
# lenses: focal length, f-number, part number, price in US dollars as in Parts/low.csv and Parts/second_*.csv. 0 = comes with the camera
LENS = {
    'IMX335-USB': [
        (3.25, 2.4, 'lens of the camera', 0),
        (16.0, 2.8, 'M2016ZH01', 7.78),
        (8.0, 2.8, 'M2508ZH02', 7.78),
        (12.0, 2.8, 'M2512ZH03', 12.97),
        (25.0, 2.8, 'M2025ZH01', 7.78),
    ],
    'IMX708-M12': [
        (8.0, 2.8, 'CIL083-F2.8-M12A650', 18.8),
        (12.0, 2.0, 'CIL122-F2.0-M12A650', 59),
        (16.0, 2.0, 'CIL162-F2.0-M12A650', 70.02),
    ],
}
FRONT = 7.0  # assumed: from the main plane of a lens to its front, mm. The first sharp picture shows the true value, the slotted holes take it up
BACK = 4.0  # assumed: from the sensor to the back of the camera board with its plug
NEAR = 18.0  # nearest front of a lens to its target, mm: light must reach the target
HOT = {'N09': 45.0}  # over the hearth the lens stays farther away
EDGE = 0.92  # the target must lie within this share of the picture
BLUR = 0.006  # largest blur in the picture that counts as sharp, mm: three pixels, as Control/vision.py asks


@functools.lru_cache(None)
def table(teach=False):
    """One row for each look. teach: also the looks of the teaching list."""
    return [r for r in rd(H / 'inputs/sights.csv') if teach or r['nth'] != 'teach']


@functools.lru_cache(None)
def checks():
    return {(r['machine'], r['camera'], r['check']): r for r in rd(H / 'Control/vision.csv')}


@functools.lru_cache(None)
def axes():
    return {x['axis']: x for x in rd(H / 'data/axes.csv')}


def distance(f, sees, chip):
    """From the front of the lens to the target when the picture is so many mm wide."""
    return f * (1 + sees / chip[0]) - FRONT


def choice(chip, sees):
    """Lenses in the order in which they are tried: the one that comes with the camera, then the one that stands about 45 mm away, a dear one later."""
    key = lambda v: (v[3] > 0, abs(distance(v[0], sees, CHIP[chip]) - 45) + 2 * v[3])
    return [v[:3] for v in sorted(LENS[chip], key=key)]


def field(f, d, chip):
    return chip[0] * ((d + FRONT) / f - 1)


def depth(f, no, sees, chip):
    """How far the target may be before or behind the sharp place, mm."""
    m = chip[0] / sees
    return no * BLUR * (1 + m) / m**2


def body(f, sees, chip, lamp):
    """Camera with its lens: how deep, high, wide."""
    return (
        max(23.0, round(BACK + f * (1 + chip[0] / sees) + FRONT, 1)),
        38.0 if lamp else 25.0,
        25.0 if lamp else 24.0,
    )


@functools.lru_cache(None)
def moves(m):
    return {n: [s for s in t if 'move' in s] for n, t in trace.run(m)['traces'].items()}


def when(events, r):
    """Numbers of the steps, from 1, at which this row looks."""
    if r['step'] == 'END':
        return [len(events)]
    hit = [i for i, e in enumerate(events, 1) if re.search(r['step'], e, re.I)]
    if r['nth'] == 'teach':
        return hit[:1]
    if r['nth'][-1] == '*':  # every such step, 5* = from the fifth on
        return hit[int(r['nth'][:-1] or 1) - 1 :]
    a, _, b = r['nth'].partition('-')  # 1-3 = the first three
    return hit[int(a) - 1 : int(b or a)]


@functools.lru_cache(None)
def source():
    return json.loads((H / 'data/source.json').read_text())


@functools.lru_cache(None)
def pieces(m):
    return {p['group'] for p in source()[m]['parts'] if p['payload']}


def riders(m, name, i, group, k):
    """Groups that go along when this axis moves at step i: those that went along when it moved last."""
    L = moves(m)[name]
    for n in [*range(i, 0, -1), *range(i + 1, len(L) + 1)]:
        a, b = (L[n - 2]['move'] if n > 1 else {}), L[n - 1]['move']
        d = {g: vec(b.get(g)) - vec(a.get(g)) for g in set(a) | set(b)}
        if group in d and abs(d[group][k]) > 1e-3:
            ride = {g for g, v in d.items() if abs(v[k] - d[group][k]) < 1e-3}
            for j in range(n + 1, i + 1):  # a piece that stayed behind in a later step has been put down
                a, b = L[j - 2]['move'], L[j - 1]['move']
                go = {g: vec(b.get(g)) - vec(a.get(g)) for g in ride}
                hold = [v for g, v in go.items() if g not in pieces(m) or g == group]
                ride -= {g for g in ride & pieces(m) if all(np.abs(go[g] - v).max() > 0.9 for v in hold)}
            return ride
    return {group}


def places(r):
    """The places a machine goes to for one look: [[(axis, place), ...], ...]. None written: it stays where the step ends."""
    return [
        [(a.split('=')[0], float(a.split('=')[1])) for a in p.split()]
        for p in (r['at'].split(';') if r['at'] else [''])
    ]


def poses(m, r, name='nominal'):
    """[(step, number of the place, pose at the step, [poses on the way], pose at the look)]"""
    L = moves(m)[name]
    out = []
    for i in when([s.get('event', '') for s in L], r):
        P0 = {g: vec(e) for g, e in L[i - 1]['move'].items()}
        for n, at in enumerate(places(r)):
            P = {g: v.copy() for g, v in P0.items()}
            way = []
            for a, z in at:
                x = axes()[a]
                k = 'xyz'.index(x['dir'])
                g = x['group']
                d = z - P.get(g, np.zeros(3))[k]
                ride = riders(m, name, i, g, k)
                A = {h: v.copy() for h, v in P.items()}
                for t in np.linspace(0, 1, 2 + int(abs(d) // 10))[1:]:
                    P = {h: v.copy() for h, v in A.items()}
                    for h in ride:
                        P.setdefault(h, np.zeros(3))[k] += d * t
                    way.append(P)
            out.append((i, n, P0, way, P))
    return out


def aimed(q, r, P, cam):
    """Boxes of the target at this pose, seen from the group of the camera: [(low, high, part)]"""
    a = P.get(cam, np.zeros(3))
    out = []
    if (
        r['target'][0] == '='
    ):  # a thing that comes from another machine and is not drawn in this one: its box, low and high corner
        v = np.array([float(x) for x in r['target'][1:].split()])
        return [(v[:3] - a, v[3:] - a, dict(id='', name=r['target'][1:]))]
    for t in q['parts']:
        if re.fullmatch(r['target'], nm(t['name'])):
            v = P.get(t['group'], np.zeros(3)) - a
            lo, hi = box(t)
            out.append((np.array(lo) + v, np.array(hi) + v, t))
    return out


def spot(r, lo, hi, c, d, P, cam, n=0):
    """The place on one target box that must be in the middle, as seen from the camera at c. None if it does not lie there."""
    k = 'xyz'.index(d[1])
    s = 1 if d[0] == '+' else -1
    o = [i for i in range(3) if i != k]
    T = np.array(c, float)
    w = r['point'].split(';')
    w = w[min(n, len(w) - 1)].split()
    T[k] = lo[k] if s > 0 else hi[k]
    if w[0] in ('here', 'axis'):  # axis: the outline of a round part is sharp in the plane of its axis
        T[k] = (lo[k] + hi[k]) / 2 if w[0] == 'axis' else T[k]
        return T if all(lo[i] <= T[i] <= hi[i] for i in o) else None
    if w[0] == 'any':
        for i in o:
            T[i] = np.clip(T[i], min(lo[i] + 7, (lo[i] + hi[i]) / 2), max(hi[i] - 7, (lo[i] + hi[i]) / 2))
        return T if max(abs(T[i] - c[i]) for i in o) <= float(w[1]) else None
    if w[0] == 'mark':  # the corner mark of a board that is nearest: so far from the middle of the board
        for i, u in zip(o, w[1:]):
            m = (lo[i] + hi[i]) / 2
            T[i] = min((m - float(u), m + float(u)), key=lambda x: abs(x - c[i]))
        return T if max(abs(T[i] - c[i]) for i in o) < 3 else None
    if w[0] == '@':
        T = np.array([float(v) for v in w[1:4]]) - P.get(cam, np.zeros(3))
        return T if all(l - 0.6 <= v <= h + 0.6 for l, v, h in zip(lo, T, hi)) else None
    for i in o:  # +32: fixed to the camera, 32 mm from where it was drawn; otherwise from the middle of the target
        T[i] = c[i] + float(w[i]) if w[i][0] == '+' else (lo[i] + hi[i]) / 2 + float(w[i])
        if w[i][0] == '+' and not lo[i] <= T[i] <= hi[i]:
            return None
    T[k] += float(w[k])
    return T


def need(r, k):
    """Half the size of what must be seen, across the line of sight, x before y before z."""
    o = [i for i in range(3) if i != k]
    return dict(zip(o, (float(v) / 2 for v in r['need_mm'].split('x'))))


def ways(off, half, sees, chip):
    """Which ways round the camera shows all of it: 0 the long side of the picture along the first axis, 1 along the second."""
    a, b = half
    w, h = sees / 2 * EDGE, sees / 2 * chip[1] / chip[0] * EDGE
    x, y = half[a] + abs(off[a]), half[b] + abs(off[b])
    return {j for j, (u, v) in enumerate(((w, h), (h, w))) if x <= u and y <= v}


def seen(F, T, half, o, k, W):
    """Is the way from the lens to the target free? The view widens from the lens to the size of the target."""
    if not len(W):
        return True
    n = 60  # slices of the view
    t = np.linspace(0, 1, n + 1)[:, None]
    c = F + (T - F) * t
    e = np.zeros((n + 1, 3))
    for i, h in zip(o, half):
        e[:, i] = 3 + (h - 3) * t[:, 0]
    lo, hi = np.minimum((c - e)[:-1], (c - e)[1:]), np.maximum((c + e)[:-1], (c + e)[1:])
    g = np.sign(F[k] - T[k])  # the last half millimetre belongs to the target and what it lies on
    lo[:, k], hi[:, k] = (
        (np.maximum(lo[:, k], T[k] + 0.5), hi[:, k]) if g > 0 else (lo[:, k], np.minimum(hi[:, k], T[k] - 0.5))
    )
    ok = hi[:, k] - lo[:, k] > 0
    lo, hi = lo[ok], hi[ok]
    x = 0.3 * (np.arange(3) != k)
    return not np.any(np.all((lo[:, None] + x < W[None, :, 1]) & (hi[:, None] - x > W[None, :, 0]), 2))


def around(q, r, P, cam, gone, had=()):
    """Everything that could stand in the line of sight at this pose, seen from the camera."""
    a = P.get(cam, np.zeros(3))
    out = []
    for t in [*q['parts'], *had]:
        n = nm(t.get('name', ''))
        if t.get('id') in gone or t.get('material') == 'glass' or r['through'] and re.fullmatch(r['through'], n):
            continue
        if re.fullmatch(r['target'], n):
            continue
        lo, hi = box(t)
        v = P.get(t['group'], np.zeros(3)) - a
        out.append((np.array(lo) + v, np.array(hi) + v))
    return np.array(out) if out else np.zeros((0, 2, 3))


def mine(m, item):
    return [r for r in table() if (r['machine'], r['camera']) == (m, item)]


def own(q, m, item, more=''):
    L = [r['own'] for r in mine(m, item) if r['own']] + [more] * bool(more)
    cams = {r['camera'] for r in table() if r['machine'] == m}  # none stays where it was drawn, all get a new place
    return {t['id'] for t in q['parts'] if nm(t['name']) in cams or any(re.fullmatch(p, nm(t['name'])) for p in L)}


def sweep(q, t, cam, m):
    """Boxes a part passes through, seen from the camera. A part that turns by less than a right angle and a bit is followed along its arc, brackets.py takes the full circle."""
    g = t['group']
    if g not in q['spin'] or q.get('angle', {}).get(g, 360) > 100 or cam in q['spin']:
        return swept(q, t, cam)
    ax, c = q['spin'][g]
    i, j = [(1, 2), (2, 0), (0, 1)][ax]
    lo, hi = box(t)
    P = np.array(list(itertools.product(*zip(lo, hi)))) - c
    out = []
    for L in moves(m).values():
        last = None
        for s in L:
            v = s['move'].get(g) or [0, 0, 0]
            w = math.radians(float(v[4])) if len(v) > 4 else 0.0
            X = P.copy()
            X[:, i], X[:, j] = P[:, i] * math.cos(w) - P[:, j] * math.sin(w), P[:, i] * math.sin(w) + P[
                :, j
            ] * math.cos(w)
            X = X + c + vec(v) - vec(s['move'].get(cam))
            b = X.min(0), X.max(0)
            u = b if last is None else (np.minimum(b[0], last[0]), np.maximum(b[1], last[1]))
            out.append((list(map(float, u[0])), list(map(float, u[1]))))
            last = b
    return list(dict.fromkeys((tuple(np.round(a, 1)), tuple(np.round(b, 1))) for a, b in out))


def one(a, chip='IMX335-USB', lamp=False):
    """Place, lens and direction of one camera. a: machine, item, its study, bodies of neighbours, bodies already placed (as in aim.py)."""
    m, item, q, ext, had = a
    R = mine(m, item)
    ch = CHIP[chip]
    p = next(p for p in q['parts'] if nm(p['name']) == item)
    cam = p['group']
    c0 = np.array(p['centre'], float)
    gone = own(q, m, item)
    looks = [(r, *v) for r in R for v in poses(m, r)]
    if not looks:
        return dict(result='NO TARGET')
    extra = [P for _, _, _, _, way, P in looks for P in [*way[::3], P] if way]
    q2 = dict(q, poses=[*(q['poses'] or [{}]), *[{g: [float(x) for x in v] for g, v in P.items()} for P in extra]])
    tv = np.array([vec(P.get(cam)) for P in q2['poses']])
    ob = [b for t in [*[t for t in q['parts'] if t['id'] not in gone], *had] for b in sweep(q2, t, cam, m)]
    ob = np.array(ob, float).reshape(-1, 2, 3)
    ob = np.concatenate([ob, np.stack([ext[:, 0] - tv.max(0), ext[:, 1] - tv.min(0)], 1)])
    free = lambda lo, hi: not np.any(np.all((lo + 0.5 < ob[:, 1]) & (hi - 0.5 > ob[:, 0]), 1))
    sees = {float(checks()[m, item, r['check']]['sees_mm']) for r in R}
    assert len(sees) == 1, (m, item, 'one camera has one field', sees)
    sees = sees.pop()
    why = C.Counter()
    for fold, slot in (
        (False, 8),
        (False, 0),
        (True, 8),
        (True, 0),
    ):  # straight views first, a mirror only where none fits
        for d in R[0]['looks'].split() if not (fold and R[0]['aside']) else ():
            k = 'xyz'.index(d[1])
            D = np.zeros(3)
            D[k] = 1 if d[0] == '+' else -1
            o = [i for i in range(3) if i != k]
            Ts = []
            for r, i, n, P0, way, P in looks:
                L = [(t, spot(r, lo, hi, c0, d, P, cam, n)) for lo, hi, t in aimed(q, r, P, cam)]
                L = [(t, T) for t, T in L if T is not None]
                if not L:
                    break
                Ts.append(min(L, key=lambda v: abs(v[1] - c0).sum()) + (r, P))
            if len(Ts) < len(looks):
                why['the target is not there'] += 1
                continue
            mid = np.array([(min(T[i] for _, T, *_ in Ts) + max(T[i] for _, T, *_ in Ts)) / 2 for i in range(3)])
            aside = np.array(
                [float(v) for v in (R[0]['aside'] or '0 0 0').split()]
            )  # the camera stands so far beside the target
            for f, no, part in choice(chip, sees):
                for w in (1, 0.95, 1.05, 0.9, 1.1):
                    S = sees * w
                    r_ = distance(f, S, ch)
                    dof = depth(f, no, S, ch)
                    if r_ < HOT.get(m, NEAR):
                        continue
                    if max(abs(T[k] - mid[k]) for _, T, *_ in Ts) > dof:
                        why['targets at different distances'] += 1
                        continue
                    ok = []
                    for t, T, r, P in Ts:
                        ok.append(ways(T - mid - aside, need(r, k), S, ch))
                    ok = set.intersection(*ok)
                    if not ok:
                        why['picture too small'] += 1
                        continue
                    dep, hh, ww = body(f, S, ch, lamp)

                    def bodies(front, e, ax):
                        oo = [i for i in range(3) if i != ax]
                        for j in (0, 1):
                            z = np.zeros(3)
                            z[ax], z[oo[j]], z[oo[1 - j]] = dep, hh, ww
                            big = z.copy()
                            big[oo[j]] += 2 * slot
                            yield front + e * dep / 2, big, z

                    def clear(F, legs):
                        for t, T, r, P in Ts:
                            W = around(q, r, P, cam, gone, had)
                            h = list(need(r, k).values())
                            if not all(
                                seen(a_ + (T - mid) * e_, b_ + (T - mid), h, o_, k_, W) for a_, b_, o_, k_, e_ in legs
                            ):
                                return False
                        return True

                    F = mid + aside - D * r_
                    if not fold:
                        fits = [b for b in bodies(F, -D, k) if free(b[0] - b[1] / 2, b[0] + b[1] / 2)]
                        if not fits:
                            why['no room for the body'] += 1
                            continue
                        if not clear(F, [(F, mid, o, k, 0)]):
                            why['something stands in the way'] += 1
                            continue
                        return dict(
                            result=f'looks from {r_:.0f} mm',
                            centre=fits[0][0],
                            size=fits[0][2],
                            slot=slot,
                            target=Ts[0][0]['name'],
                            group=cam,
                            dir=d,
                            lens=part,
                            focal=f,
                            far=r_,
                            sees=S,
                        )
                    for r1 in np.arange(12, r_ - 11, 3):
                        M = mid - D * r1
                        if not clear(F, [(M, mid, o, k, 0)]):
                            continue
                        for ax in o:
                            for e in (-1, 1):
                                E = np.zeros(3)
                                E[ax] = e
                                if not free(*aim.seat(M, E, D)):
                                    continue
                                F2 = M + E * (r_ - r1)
                                for c, big, z in bodies(F2, E, ax):
                                    B = np.minimum(M, F2) - 5 * (1 - abs(E)), np.maximum(M, F2) + 5 * (1 - abs(E))
                                    if free(c - big / 2, c + big / 2) and free(*B):
                                        return dict(
                                            result=f'looks from {r_:.0f} mm through a mirror',
                                            centre=c,
                                            size=z,
                                            slot=slot,
                                            target=Ts[0][0]['name'],
                                            group=cam,
                                            mirror=M,
                                            dir=d,
                                            lens=part,
                                            focal=f,
                                            far=r_,
                                            sees=S,
                                        )
                    why['no room with a mirror'] += 1
    return dict(result='NO ROOM', why=dict(why))


def places_of(choice):
    """Place, lens and direction of every camera as Parts/choice.csv has them. Nothing is taken over from the search above."""
    out = {}
    cat = {v[2]: v for L in LENS.values() for v in L}
    for x in choice:
        if x['part_number'] not in CHIP:
            continue
        k = x['machine'], x['item']
        chip = CHIP[x['part_number']]
        lens = next((cat[v] for v in cat if v in x['also']), LENS[x['part_number']][0])
        if not x['looks'] or not x['centre']:
            out[k] = dict(fault='it has no place that was found for what it looks at')
            continue
        d, target, far = x['looks'].split('|')
        i = 'xyz'.index(d[1])
        D = np.zeros(3)
        D[i] = 1 if d[0] == '+' else -1
        c, s = (np.array([float(v) for v in re.split('[ x]', x[n])]) for n in ('centre', 'box'))
        mir = re.search(r'Mirror at ([-\d.]+) ([-\d.]+) ([-\d.]+)', x['note'])
        if mir:
            M = np.array([float(v) for v in mir.groups()])
            a = int(np.argmax(np.abs(c - M)))
            E = np.zeros(3)
            E[a] = np.sign(M[a] - c[a])
            F, leg = c + E * s[a] / 2, abs(c[a] - M[a]) - s[a] / 2
            start = M
        else:
            F, leg, start = c + D * s[i] / 2, 0.0, c + D * s[i] / 2
        far = float(far)
        out[k] = dict(
            dir=d, D=D, k=i, centre=c, size=s, front=F, start=start, leg=leg, far=far, focal=lens[0], no=lens[1], lens=lens[2],
            chip=chip, body=x['part_number'], sees=field(lens[0], far, chip), mirror=bool(mir),
        )  # fmt: skip
    return out


def boxes(m, had):
    q = source()[m]
    P = [p for p in q['parts']] + list(had)
    lo = np.array([box(p)[0] for p in P], float)
    hi = np.array([box(p)[1] for p in P], float)
    return P, lo, hi


def meets_on_the_way(m, P0, way, P, lo, hi, skip):
    """Pairs of parts that run into each other when the machine goes from the step to the place for the look."""
    at = lambda S: np.array([S.get(p['group'], np.zeros(3)) for p in P])
    a0 = at(P0)
    go = np.array([np.abs(at(S) - a0).max(1) for S in way]).max(0) > 0.01
    A, Z = np.flatnonzero(go & ~skip), np.flatnonzero(~skip)
    dep = lambda a: (np.minimum((hi + a)[A][:, None], (hi + a)[Z][None]) - np.maximum((lo + a)[A][:, None], (lo + a)[Z][None])).min(2)  # fmt: skip
    d0 = dep(a0)
    bad = {}
    for S in way:
        a = at(S)
        d = dep(a)
        for i, j in zip(*np.where((d > 0.5) & (d > d0 + 0.4) & (d0 < 0.3))):
            u, v = (re.sub(r'^J\d+ ', '', P[n].get('name', '?')) for n in (A[i], Z[j]))
            if P[A[i]]['group'] != P[Z[j]]['group'] and not (
                u.startswith(v) or v.startswith(u)
            ):  # a carriage lies on its own rail
                bad[u, v] = round(float(d[i, j]), 1)
    return bad


def prove(rows, vis, choice, had, names=None):
    """Every look of every sequence: is the named target there, in the picture, sharp and in free sight, and can the machine go there? Gives (faults, one line per check)."""
    cams = places_of(choice)
    faults, out = [], []
    named = {(r['machine'], r['camera'], r['check']) for r in rows}
    for k in sorted(set(vis) - named):
        faults.append((*k, 'has no named target'))
    for k in sorted(named - set(vis)):
        faults.append((*k, 'is not in Control/vision.csv'))
    turned = {}
    for r in rows:
        m, item, chk = key = r['machine'], r['camera'], r['check']
        if key not in vis:
            continue
        cam = cams.get((m, item), dict(fault='is not among the bought parts'))
        line = dict(
            machine=m,
            camera=item,
            check=chk,
            list='teach' if r['nth'] == 'teach' else 'work',
            target=r['target'],
            looks=0,
        )
        if 'fault' in cam:
            faults.append((*key, cam['fault']))
            continue
        q = source()[m]
        p = next(p for p in q['parts'] if nm(p['name']) == item)
        g = p['group']
        gone = own(q, m, item, r['own'])
        k, D, S = cam['k'], cam['D'], cam['sees']
        o = [i for i in range(3) if i != k]
        axis = cam['start'].copy()
        dof = depth(cam['focal'], cam['no'], S, cam['chip'])
        real = [
            dict(centre=list(c['centre']), size=list(c['size']), group=next(t['group'] for t in q['parts'] if nm(t['name']) == i2), id='', name='camera ' + i2)
            for (m2, i2), c in cams.items()
            if m2 == m and 'fault' not in c
        ]  # fmt: skip
        P_, lo_, hi_ = boxes(m, [*had.get(m, []), *real])
        skip = np.array([t.get('id') in gone and bool(t.get('id')) for t in P_])
        far = []
        bad = set()
        for name in ['nominal'] if r['nth'] == 'teach' else names or moves(m):
            for i, n, P0, way, P in poses(m, r, name):
                line['looks'] += 1
                drawn = np.array(p['centre'], float) if '+' in r['point'] else axis
                L = [(t, spot(r, lo, hi, drawn, cam['dir'], P, g, n)) for lo, hi, t in aimed(q, r, P, g)]
                L = [(t, T) for t, T in L if T is not None]
                if not L:
                    bad.add(f'{r["target"]} is not where the camera looks at step {i} of {name}')
                    continue
                t, T = min(L, key=lambda v: abs(v[1] - axis).sum())
                half = need(r, k)
                w = ways(T - axis, half, S, cam['chip'])
                turned[m, item] = turned.get((m, item), {0, 1}) & w
                if not w:
                    bad.add(
                        f'{t["name"]} is not wholly in the picture at step {i} of {name}: '
                        f'{" and ".join(f"{T[j] - axis[j]:.1f}" for j in o)} mm beside the middle'
                    )
                elif not turned[m, item]:
                    bad.add('no way round of the camera shows all its targets')
                d = cam['leg'] + (T[k] - axis[k]) * D[k]
                far.append(d)
                if abs(d - cam['far']) > dof + 0.06:
                    bad.add(
                        f'{t["name"]} is {d:.1f} mm away at step {i} of {name}, sharp is {cam["far"]:.1f} +/- {dof:.2f}'
                    )
                W = around(q, r, P, g, gone, [*had.get(m, []), *(c for c in real if c['name'] != 'camera ' + item)])
                if not seen(cam['start'], T, list(half.values()), o, k, W):
                    bad.add(f'something stands before {t["name"]} at step {i} of {name}')
                if way:
                    for (a, b), v in meets_on_the_way(m, P0, way, P_, lo_, hi_, skip).items():
                        bad.add(f'{a} meets {b} by {v} mm on the way to the look at step {i} of {name}')
        if not line['looks']:
            bad.add('is never asked')
        if len(r['point'].split(';')) > len(places(r)):
            bad.add('looks at fewer places than it has targets')
        want = float(vis[key]['sees_mm'])
        if not 0.88 <= S / want <= 1.12:
            bad.add(f'the picture is {S:.1f} mm wide, Control/vision.csv says {want:g}')
        short = {}  # the same fault in several sequences is told once
        for b in sorted(bad):
            short.setdefault(re.sub(r' of [\w ()/,.-]+$', '', b), b)
        bad = set(short.values())
        faults += [(*key, b) for b in sorted(bad)]
        line.update(
            at=r['at'],
            distance_mm=f'{cam["far"]:.1f}',
            found_mm=f'{min(far):.1f} to {max(far):.1f}' if far else '',
            sharp_mm=f'{dof:.2f}',
            field_mm=f'{S:.1f} x {S * cam["chip"][1] / cam["chip"][0]:.1f}',
            must_see_mm=r['need_mm'],
            sees_mm=f'{S:.2f}',
            result='; '.join(sorted(bad)) or 'in the picture',
        )
        out.append(line)
    return faults, out, cams


def write(p, rows):
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def test(had, choice):
    """Each planted fault must be found."""
    run = lambda rows=table(), vis=checks(), ch=choice: prove(rows, vis, ch, had, ['nominal'])[0]
    cam = [x for x in choice if x['part_number'] in CHIP]
    left, tried = [], []

    def must(what, faults, m=None, i=None):
        tried.append(what)
        ok = any((m is None or f[0] == m) and (i is None or f[1] == i) for f in faults)
        if not ok:
            left.append(what)

    if run():
        left.append('the unspoilt table has faults')
    for n, r in enumerate(table()):  # a check without a target
        must(f'no target: {r["machine"]} {r["check"]}', run([v for v in table() if (v['machine'], v['camera'], v['check']) != (r['machine'], r['camera'], r['check'])]), r['machine'])  # fmt: skip
    for x in cam:  # each camera set beside its place by half its picture, and one drawn with the wrong lens
        k = 'xyz'.index(x['looks'][1])
        own_ = [r for r in table() if (r['machine'], r['camera']) == (x['machine'], x['item'])]
        vis = {k_: v for k_, v in checks().items() if k_[:2] == (x['machine'], x['item'])}
        c = [float(v) for v in x['centre'].split()]
        w = (
            0.5 * places_of([x])[x['machine'], x['item']]['sees']
            + 3
            + sum(abs(float(v)) for v in own_[0]['aside'].split())
        )
        for j in range(3):
            if j != k and 'Mirror' not in x['note']:
                b = list(c)
                b[j] += w
                y = dict(x, centre=' '.join(map(str, b)))
                if '+' not in own_[0]['point'] and not own_[0]['point'].startswith(('here', 'axis', 'any')):
                    must(f'{x["machine"]} {x["item"]} moved {w:.0f} mm', run(own_, vis, [y]))
        far = float(x['looks'].split('|')[2])
        y = dict(x, looks='|'.join([*x['looks'].split('|')[:2], str(far * 1.4)]))
        must(f'{x["machine"]} {x["item"]} sharp at the wrong distance', run(own_, vis, [y]))
        other = 'CIL162-F2.0-M12A650' if 'CIL083' in x['also'] else 'CIL083-F2.8-M12A650' if x['part_number'] == 'IMX708-M12' else 'M2025ZH01' if 'M2025' not in x['also'] else 'M2508ZH02'  # fmt: skip
        must(f'{x["machine"]} {x["item"]} with the lens {other}', run(own_, vis, [dict(x, also=other)]))
    old = [  # the steps and places as they were when finding F19 was written
        ('N08', 'part turn', dict(step='Align R1')),
        ('N14', 'panel corner', dict(at='')),
        ('N07', 'stripped end', dict(step='Encoder vs tip')),
        ('H-Stock-saw', 'code', dict(step='Verify reservations')),
        ('A-Lead-comb', 'wire order', dict(at='')),
        ('E-Harness', 'wire order', dict(at='', step='Trace identity')),
        ('N11', 'thread hole', dict(at='', step='Transfer under vacuum')),
        ('A-Regrip-cradle', 'pallet edge', dict(at='', step='Straddle')),
        ('N16', 'board mark', dict(at='')),
        ('N16', 'board mark', dict(at='N16/X1=-143 N16/Z6=26.5')),  # one mark only: no turn can be found
    ]
    for m, c, new in old:
        must(f'{m} {c} as it was: {new}', run([dict(r, **new) if (r['machine'], r['check']) == (m, c) else r for r in table()]), m)  # fmt: skip
    drawn = []
    for x in cam:  # all cameras where the study had drawn them
        p = next(p for p in source()[x['machine']]['parts'] if nm(p['name']) == x['item'])
        drawn.append(dict(x, centre=' '.join(map(str, p['centre'])), note=''))
    n = len({f[:3] for f in run(ch=drawn)})
    if n < 30:
        left.append(f'only {n} checks fail with the cameras where the study drew them')
    print(
        f'planted faults: {len(tried)}, not found: {left or "none"} | with the cameras where the study drew them {n} of 52 checks fail'
    )
    return left


def main():
    import bodies

    had = {}
    for v in rd(H / 'data/motor_space.csv'):
        if v['box']:
            g = v.get('group') or next(p['group'] for p in source()[v['machine']]['parts'] if nm(p['name']) == v['item'].split(' + ')[0])  # fmt: skip
            had.setdefault(v['machine'], []).append(
                dict(centre=[float(k) for k in v['centre'].split()], size=[float(k) for k in v['box'].split('x')], group=g, id='', name='motor ' + v['item'])
            )  # fmt: skip
    for m, L in bodies.load(motors=False).items():
        had.setdefault(m, []).extend(L)
    choice = rd(H / 'Parts/choice.csv')
    if '--test' in sys.argv:
        return test(had, choice)
    faults, rows, cams = prove(table(True), checks(), choice, had)
    write(H / 'Control/sight.csv', rows)
    L = []
    for (m, i), c in sorted(cams.items()):
        if 'fault' in c:
            continue
        s, h, px = c['chip']
        L.append(
            dict(
                machine=m,
                camera=i,
                body=c['body'],
                lens=c['lens'],
                focal_mm=f'{c["focal"]:g}',
                distance_mm=f'{c["far"]:.1f}',
                field_mm=f'{c["sees"]:.1f} x {c["sees"] * h / s:.1f}',
                um_per_pixel=f'{c["sees"] / px * 1000:.1f}',
                sharp_mm=f'+/- {depth(c["focal"], c["no"], c["sees"], c["chip"]):.2f}',
                lens_out_mm=f'{c["focal"] * s / c["sees"]:.1f}',
                looks=c['dir'] + (' through a mirror' if c['mirror'] else ''),
                checks=' + '.join(dict.fromkeys(r['check'] for r in table() if (r['machine'], r['camera']) == (m, i))),
            )
        )
    write(H / 'Parts/lenses.csv', L)
    for f in faults:
        print('  ', ' | '.join(f))
    n = len({(r['machine'], r['camera'], r['check']) for r in rows})
    print(
        f'cameras {len(L)} | checks with a target {n} of {len(checks())} | looks {sum(r["looks"] for r in rows)} | faults {len(faults)}'
    )
    return faults


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
