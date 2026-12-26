"""The mechanism round every small actuator. The study drew these as bought slides and grippers; here only the actuator (Actuonix L12) is bought and the rest is made: a housing in the place of the
drawn block, a slider that runs in a channel under two steel keeper strips (or on two guide pins, if the part moves out of the end), and a lug from the slider to the rod. The screws of the
neighbours stay where they are: what holds the block goes into the housing, what moves goes into the slider.
python slides.py          plans everything, checks free travel against all bodies in all recorded poses, writes Slides/plan.json and Slides/slides.csv, then builds the solids with FreeCAD
Exit code 1 if a screw has no material, a part does not hang together, a wall is thinner than 2 mm, or something meets.
"""

import sys

sys.dont_write_bytecode = True
if '--build' in sys.argv:
    import FreeCAD, Part
import csv, json, math, pathlib, re, subprocess, collections as C

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Slides'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
TAP = {2.0: 1.6, 2.5: 2.05, 3.0: 2.5, 4.0: 3.3, 5.0: 4.2}
CLR = {2.0: 2.4, 2.5: 2.9, 3.0: 3.4, 4.0: 4.5, 5.0: 5.5}
HEAD = {2.0: 4.4, 2.5: 5.0, 3.0: 6.4, 4.0: 8.0, 5.0: 9.5}
ROD = 8.0  # length of the lug along the travel: the M4 rod end is screwed through it with two nuts
THICK, FL, KEEP = 8.0, 3.0, 3.0  # slider, its side flanges, keeper strips, mm
DIRECT = {
    'A-Regrip-cradle/X1',
    'A-Regrip-cradle/X2',
    'C-Passive-scanner/Z3',
    'C-Passive-scanner/Z4',
    'C-Passive-scanner/Z5',
    'C-Passive-scanner/Z6',
    'C-Dry-pattern-bench/Z2',
    'E-Winder/Y5',
    'H-Polymer/Z6',
    'H-Finger-jig/X1',
    'H-Finger-jig/X2',
    'H-Finger-jig/Y4',
    'N20/Z3',
}  # the driven part has a guide of its own: the rod only needs a lug
PAIR = {'N10/Z7', 'N16/F8'}  # two actuators side by side
FRIEND = {
    'N06/X1': 'N06_R4',
    'H-Stock-saw/X1': 'H-Stock-saw_R6',
    'A-Service-holder/X1': 'A-Service-holder_R7',
    'N16/F8': 'N16_print_bar',
}  # units that are drawn round this mechanism. units.py --check and feeds.py --check compare the two
PIN = {
    ('A-Service-holder/X1', 'parallel servo'): (1000.0, 2127.4, 758.7),
    ('H-Stock-saw/X1', 'Index motor'): (800.3, 2168.2, 644.5),
}  # the unit round it was drawn for this place of the actuator
PRESS = {
    'N16/F8': ('Enclosed print bar', 2, (-3.0, 0.0))
}  # presses without moving in the recorded poses: part, axis, way
OWN = {
    'N07/Y3',
    'N16/R7',
    'N17/Z4',
    'N16/Z5',
    'H-Polymer/Z6',
}  # drawn by hand: slideown.py      # wedges, turntable and spring: special() below
bx = lambda p: (
    [p['centre'][i] - p['size'][i] / 2 for i in range(3)],
    [p['centre'][i] + p['size'][i] / 2 for i in range(3)],
)


def hull(L):
    return [min(a[0][i] for a in L) for i in range(3)], [max(a[1][i] for a in L) for i in range(3)]


def grow(b, d):
    return [v - e for v, e in zip(b[0], d)], [v + e for v, e in zip(b[1], d)]


def meet(a, b, t=0.02):
    return all(a[0][i] < b[1][i] - t and a[1][i] > b[0][i] + t for i in range(3))


def shift(b, k, d):
    c = [*b[0]], [*b[1]]
    c[0][k] += min(d)
    c[1][k] += max(d)
    return c


DEBUG = {}
TURNED = {
    'A-Regrip-cradle/X1': 1,
    'A-Regrip-cradle/X2': 1,
}  # the head stands turned by 90 degrees when these move: in the drawing they run along y
THROUGH = {
    'H-Form-press/Z3': ('Bridge',),
    'H-Assembly-jig/X1': ('sole',),
}  # the lug or slider passes through a new opening in this part, see openings
PART = {
    ('N06/X1', 'Closing slide-1'): 'Braked rotary-1',
    ('N06/X1', 'Closing slide1'): 'Braked rotary1',
}  # what the slider is screwed to, if not the nearest
SUNK = {
    ('N06/X1', 'Closing slide-1'): [(1, 2060.5, 723.0), (1, 2094.5, 699.0)],
    ('N06/X1', 'Closing slide1'): [(1, 2060.5, 723.0), (1, 2094.5, 699.0)],
}  # screws from inside the slider into the bearing block, clear of its bore: y, z
SIDE_OF = {
    'N13/X1': (2, 1),
    'C-Dry-pattern-bench/Z3': (1, -1),
}  # moves out of the end but runs as a bar in a channel of this face: no room for two pins
THIN = {
    'N07/Z7': (5.0, 2.0),  # block of 8 mm: thinner slider and keepers
    'H-Stock-saw/X1': (5.5, 2.5),  # between the bar and the housing of the arbor
}
CABLE = {
    'A-Service-holder/X1': (-1, 1),
    'C-Forge-verification/Z3': (1,),
    'braked lift1': (1,),
}  # no room for a lug: a 1.5 mm brake cable pulls each slider this way, a spring brings it back
SHORT = {'H-Stock-saw/X1': 18.0}  # may only grow away from its neighbour
LONG = {
    'A-Datum-press/X1': 40.0,
    'C-Forge-verification/Z3': 41.5,
}  # longer sliders: more than a third stays in the housing at the end of the way
RAIL = {('N06/X1', 'Closing slide-1'): 2072.0, ('N06/X1', 'Closing slide1'): 2084.0}
# The housing is only 15 mm deep, too short for pins. An MGN7 rail under the jaw guides it, at this y. Its carriage sits on an arm of the housing
NOSE = {
    'H-Stock-saw/X1': ([835.0, 2109.2, 625.9], [858.8, 2159.0, 637.4])
}  # the housing also guides the lug: 42 instead of 18 mm of guide


def rail(e):
    """Bodies of the rail under a jaw of N06: (name, group, box). Written for the left jaw, the right one is its mirror image about x = 1000."""
    y = RAIL[e['axis'], e['item']]
    s = e['sliders'][0]
    out = []
    for n, h, x0, x1, y0, y1, z0, z1 in (
        ('rail', s['group'], 855.5, 888.0, y - 3.5, y + 3.5, 686.2, 691.0),
        ('carriage', e['group'], 865.5, 888.0, y - 8.5, y + 8.5, 683.0, 689.5),
        ('arm', e['group'], 855.0, 890.5, y - 20, y + 20, 677.0, 683.0),
        ('foot_1', e['group'], 855.0, 870.0, y - 20, y - 10, 683.0, 690.0),
        ('foot_2', e['group'], 855.0, 870.0, y + 10, y + 20, 683.0, 690.0),
    ):
        x = sorted((x0, x1) if s['sd'] > 0 else (2000 - x0, 2000 - x1))
        out.append((n, h, [[x[0], y0, z0], [x[1], y1, z1]]))
    return out


def bushes(g, depth):
    """Length of the guide pins and where their bronze bushes lie, from the face of the slider inwards. A second bush far behind keeps a push from the side from jamming the slide."""
    ln = min(g + 26, depth - THICK - 1.5)
    far = ln - g  # so deep the pins still reach at the end of the way
    return ln, [(0.0, 10.0)] + ([(far - 10.0, far)] if far >= 20.5 else [])


def fmt(b):
    return [[round(v, 2) for v in b[0]], [round(v, 2) for v in b[1]]]


FOOT = [None]


def saddle(c, B, k, across):
    """Printed piece that carries an actuator beside the housing: a ring round its middle, a foot on the housing and what lies between."""
    b = [c[1 + i] - c[4 + i] / 2 for i in range(3)], [c[1 + i] + c[4 + i] / 2 for i in range(3)]
    lo, hi = max(b[0][k], B[0][k]), min(b[1][k], B[1][k])
    w = 24.0
    if hi - lo >= w:
        z0 = min(max((b[0][k] + b[1][k]) / 2 - w / 2, lo), hi - w)
        zf = (z0, z0 + w)
    else:
        up = (b[0][k] + b[1][k]) > (B[0][k] + B[1][k])
        z0 = b[0][k] + 2 if up else b[1][k] - 2 - w
        zf = (max(B[0][k], B[1][k] - w), B[1][k]) if up else (B[0][k], min(B[1][k], B[0][k] + w))
    ring = [*b[0]], [*b[1]]
    ring[0][k], ring[1][k] = z0, z0 + w
    for i in across:
        ring[0][i] -= 3.0
        ring[1][i] += 3.0
    out = max(across, key=lambda i: max(b[0][i] - B[1][i], B[0][i] - b[1][i]))
    j = next(i for i in across if i != out)
    s = 1 if b[0][out] > B[0][out] else -1
    face = B[1][out] if s > 0 else B[0][out]  # the side of the housing it stands on
    ring[0 if s > 0 else 1][out] = (
        face if abs(ring[0 if s > 0 else 1][out] - face) < 3.3 else ring[0 if s > 0 else 1][out]
    )
    FOOT[0] = out, s
    foot = [0.0] * 3, [0.0] * 3
    foot[0][k], foot[1][k] = min(zf[0], z0), max(zf[1], z0 + w)
    foot[0][out], foot[1][out] = (face, max(face + 6, ring[0][out])) if s > 0 else (min(face - 6, ring[1][out]), face)
    mid = (
        min(max((b[0][j] + b[1][j]) / 2, B[0][j] + 8), B[1][j] - 8)
        if B[1][j] - B[0][j] > 16
        else (B[0][j] + B[1][j]) / 2
    )
    foot[0][j], foot[1][j] = min(mid - 8, ring[0][j]), max(mid + 8, ring[1][j])
    slim = B[1][j] - B[0][j] <= 16 and min(ring[1][j], B[1][j]) - max(ring[0][j], B[0][j]) >= 8
    if slim:
        foot[0][j], foot[1][j] = B[0][j], B[1][j]
    f2 = [*foot[0]], [*foot[1]]
    f2[0 if s < 0 else 1][out] = face + s * 6
    gap = abs(ring[0 if s > 0 else 1][out] - face)
    if gap < 0.5:
        return [ring] if hi - lo >= w else [ring, f2]
    web = [*foot[0]], [*foot[1]]
    web[0][k], web[1][k] = z0, z0 + w
    web[0][j], web[1][j] = (ring[0][j], ring[1][j]) if not slim else (B[0][j], B[1][j])
    return [ring, f2, web]


HOLD = C.defaultdict(list)
WALL = {
    'A-Regrip-cradle': [(([873.0, 1826.0, 0.0], [945.0, 1838.0, 3000.0]), 'fixed', 'panel of the frame')],
    'N20': [(([1268.5, 0.0, 0.0], [1500.0, 5000.0, 3000.0]), 'fixed', 'N06 stands beside it')],
}  # what stands close beside the machine, in its own coordinates


def load_holders():
    R = {r['no']: r for r in rd(H / 'Holders/holders.csv')}
    S = json.loads((H / 'data/source.json').read_text())
    for n, v in json.loads((H / 'Holders/shapes.json').read_text()).items():
        m = R[n]['machine']
        g = next((p['group'] for p in S[m]['parts'] if p['name'] == R[n]['item']), 'fixed')
        [HOLD[m].append(((b[:3], b[3:]), g, f'holder {n}')) for b in v['add']]


def plan(only=''):
    import numpy as np, stages, stagecheck

    S = json.loads((H / 'data/source.json').read_text())
    MS = C.defaultdict(list)
    [MS[r['axis'], r['item']].append(r) for r in rd(H / 'data/motor_space.csv')]
    G, _ = stagecheck.build(units=True)
    out = []
    bad = []
    T = C.defaultdict(list)
    for x in rd(H / 'data/axes.csv'):
        if 'Actuonix' in x['motor'] and x['axis'] not in OWN and only in x['axis']:
            [T[x['machine']].append((x, it)) for it in x['items'].split(', ')]
    for m, L in T.items():
        q = S[m]
        P = q['parts']
        idn = {p['id']: p for p in P}
        poses = q['poses'] or [{}]
        scr = rd(H / f'Machines/{m}/screws.csv')
        act = []  # what this program has placed already: (box, group, name)
        todo = [(x, it, 1.0) for x, it in L]
        while todo:
            x, it, gf = todo.pop(0)
            CK = it if it in CABLE else x['axis']
            pr = PRESS.get(x['axis'])
            k = pr[1] if pr else TURNED.get(x['axis'], 'xyz'.index(x['dir']))
            two = x['axis'] in PAIR
            own = [p for p in P if p['name'] == it or p['name'].startswith((it + ' wall', it + ' body'))]
            ids = {p['id'] for p in own}
            g = own[0]['group']
            B = hull([bx(p) for p in own])
            st = pr[2][1] - pr[2][0] if pr else float(x['stroke'])
            off = lambda h: [(p.get(h) or [0, 0, 0])[k] - (p.get(g) or [0, 0, 0])[k] for p in poses]
            name = f"{x['axis'].replace('/', '_')}_{re.sub('[^A-Za-z0-9-]+', '_', it)}"
            e = dict(name=name, machine=m, axis=x['axis'], item=it, group=g, k=k, stroke=st, box=fmt(B))
            why = []
            fix, mov = [], C.defaultdict(list)
            for r in scr:
                a, b = r['head_part'] in ids, r['thread_part'] in ids
                if a == b:
                    continue
                o = idn.get(r['thread_part'] if a else r['head_part'])
                ax = 'xyz'.index(r['axis'])
                p = [float(r[c]) for c in 'xyz']
                M = float(r['M'])
                h = o['group'] if o else g
                Bo = bx(o) if o else None
                sd = (
                    (1 if (Bo[0][ax] + Bo[1][ax]) / 2 > (B[0][ax] + B[1][ax]) / 2 else -1)
                    if o
                    else -int(r['driver_side'])
                )
                face = B[1][ax] if sd > 0 else B[0][ax]
                p[ax] = face
                s = dict(p=p, ax=ax, sd=sd, M=M, tap=b, L=float(r['L']), to=o['name'] if o else 'rubber or land')
                (
                    mov[h] if (o and pr and o['name'] == pr[0]) or h != g and max(off(h)) - min(off(h)) > 0.3 else fix
                ).append(s)
            if x['axis'] == 'N16/F8' and not mov:
                mov['head'] = [
                    dict(p=[x_, 2269.0, B[0][2]], ax=2, sd=-1, M=5.0, tap=False, L=20.0, to='Enclosed print bar')
                    for x_ in (809.0, 841.0)
                ]  # its bar is drawn in Units/, so the old joint has gone
            if (x['axis'], it) in PART:
                mov = C.defaultdict(list)
            if not mov:  # nothing screwed on yet: the driven part itself, two new screws
                near = lambda p: sum(max(0, B[0][i] - bx(p)[1][i], bx(p)[0][i] - B[1][i]) ** 2 for i in range(3)) ** 0.5
                c = [
                    p
                    for p in P
                    if p['group'] != g
                    and not p['payload']
                    and max(off(p['group'])) - min(off(p['group'])) > 0.6 * st
                    and (p['group'] == x['group'] or near(p) < 0.5 or p['name'] == PART.get((x['axis'], it)))
                ]
                if not c:
                    bad.append((name, 'nothing to move'))
                    continue
                o = min(
                    c, key=lambda p: (p['name'] != PART.get((x['axis'], it)), round(near(p)), p['group'] != x['group'])
                )
                Bo = bx(o)
                gap = [max(Bo[0][i] - B[1][i], B[0][i] - Bo[1][i]) for i in range(3)]
                ax = max(range(3), key=lambda i: gap[i])
                sd = 1 if Bo[0][ax] > B[0][ax] else -1
                f = [i for i in range(3) if i != ax]
                lo = [max(B[0][i], Bo[0][i]) for i in range(3)]
                hi = [min(B[1][i], Bo[1][i]) for i in range(3)]
                if gap[ax] > 25 or min(hi[i] - lo[i] for i in f) < 3.5:
                    bad.append((name, 'driven part not beside it', o['name'], [round(v, 1) for v in gap]))
                    continue
                M = 4.0 if min(hi[i] - lo[i] for i in f) >= 12 else 3.0 if min(hi[i] - lo[i] for i in f) >= 7 else 2.0
                lg = max(f, key=lambda i: hi[i] - lo[i])
                d = min((hi[lg] - lo[lg]) / 2 - 1.6 * M, 14.0)
                for t in ((-d, d) if d > 1.5 * M else (0,)):
                    p = [(a + b) / 2 for a, b in zip(lo, hi)]
                    p[lg] += t
                    p[ax] = B[1][ax] if sd > 0 else B[0][ax]
                    mov[o['group']].append(
                        dict(
                            p=p,
                            ax=ax,
                            sd=sd,
                            M=M,
                            tap=True,
                            L=16.0,
                            to=o['name'],
                            new=True,
                            gap=round(max(gap[ax], 0), 1),
                        )
                    )
            for v_ in SUNK.get((x['axis'], it), ())[:1]:
                h_, V0 = next(iter(mov.items()))
                mov[h_] = [
                    dict(V0[0], p=[V0[0]['p'][0], y_, z_], sunk=True, tap=False, L=16.0)
                    for _, y_, z_ in SUNK[x['axis'], it]
                ]
            A = MS[x['axis'], it]
            e['act'] = [
                [
                    [round(float(c) + s * float(z) / 2, 2) for c, z in zip(r['centre'].split(), r['box'].split('x'))]
                    for s in (-1, 1)
                ]
                for r in A
                if r['centre']
            ]
            inside = all(all(B[0][i] - 0.6 <= a[0][i] and a[1][i] <= B[1][i] + 0.6 for i in range(3)) for a in e['act'])
            obst = {}

            def ob(h):
                """Everything else, seen from group h in all poses, but for the pieces of this mechanism and what is screwed to it."""
                if h not in obst:
                    i_, b_ = stages.travels(G.get(m, q), h)
                    no = ids | {
                        p['id'] for p in P if p['group'] == h and p['name'] in {s['to'] for s in mov.get(h, [])}
                    }
                    keep = [j for j, v in enumerate(i_) if v not in no]
                    nm_ = {p['id']: p['name'] for p in G.get(m, q)['parts']}
                    X = [
                        ([*b_[j][0]], [*b_[j][1]], nm_.get(i_[j], '?'))
                        for j in keep
                        if not nm_.get(i_[j], '?').startswith(FRIEND.get(x['axis'], '-'))
                    ]
                    for b, h2, n2 in act + HOLD.get(m, []) + WALL.get(m, []):
                        D2 = [
                            [(p_.get(h2) or [0, 0, 0])[i] - (p_.get(h) or [0, 0, 0])[i] for i in range(3)]
                            for p_ in poses
                        ]
                        X += [
                            ([v + w for v, w in zip(b[0], d2)], [v + w for v, w in zip(b[1], d2)], n2)
                            for d2 in {tuple(round(v, 1) for v in d2) for d2 in D2}
                        ]
                    if h != g:
                        ob(g)
                        no2 = obst[
                            'shared'
                        ]  # what already shares the room of the drawn block is no obstacle: flexible film, wells
                    else:
                        no2 = obst['shared'] = {v[2] for v in X if meet(B, v, 0.3)}
                    obst[h] = [v for v in X if v[2] not in no2 and v[2] not in THROUGH.get(x['axis'], ())]
                return obst[h]

            direct = (x['axis'], it) in DIRECT or x['axis'] in DIRECT
            sl = []
            groups = list(mov.items())[:2]
            for h, V in groups:
                D = off(h)
                d = pr[2] if pr else (min(D), max(D))
                ax, sd = V[0]['ax'], V[0]['sd']
                V = [v for v in V if (v['ax'], v['sd']) == (ax, sd)]
                r = lambda i, w: (min(v['p'][i] - w(v) for v in V), max(v['p'][i] + w(v) for v in V))
                big = lambda v: 0.95 * v['M'] + 0.3 if x['axis'] != 'A-Service-holder/X1' else 0.8 * v['M']
                o = [i for i in range(3) if i != ax]
                lo, hi = [0.0] * 3, [0.0] * 3
                for i in o:
                    lo[i], hi[i] = r(i, big)
                TH, KP = THIN.get(x['axis'], (THICK, KEEP))
                lo[ax], hi[ax] = (B[1][ax] - TH, B[1][ax]) if sd > 0 else (B[0][ax], B[0][ax] + TH)
                kind = 'end' if ax == k else 'side'
                ends = ax
                if x['axis'] in SIDE_OF:
                    ax, sd2 = SIDE_OF[x['axis']]
                    kind = 'side'
                    w = next(i for i in range(3) if i not in (k, ax))
                    c0_ = (lo[w] + hi[w]) / 2
                    lo[w], hi[w] = c0_ - 4.5, c0_ + 4.5
                    (hi if sd2 > 0 else lo)[ax] = B[1][ax] if sd2 > 0 else B[0][ax]
                    TH = hi[ax] - lo[ax]
                    ln = min(36.0, B[1][k] - B[0][k] - 2)
                    (lo if sd > 0 else hi)[k] = hi[k] - ln if sd > 0 else lo[k] + ln
                    sd = sd2
                    e['flange'] = 1.2
                elif kind == 'side':
                    w = next(i for i in o if i != k)
                    c = (lo[k] + hi[k]) / 2
                    ln = max(
                        hi[k] - lo[k],
                        1.3 * (hi[w] - lo[w]) if x['axis'] not in SHORT else 0.0,
                        SHORT.get(x['axis'], 16.0),
                    )
                    room_ = B[1][k] - B[0][k] - (d[1] - d[0] if x['axis'] not in SHORT else 1.0)
                    ln = min(ln, max(hi[k] - lo[k], room_))
                    u0, u1 = B[0][k] - d[0] + ln / 2, B[1][k] - d[1] - ln / 2
                    u0, u1 = max(u0, hi[k] - ln / 2), min(u1, lo[k] + ln / 2)
                    c = min(max(c, u0), u1) if u0 <= u1 else u1 if x['axis'] in SHORT else c
                    lo[k], hi[k] = min(lo[k], c - ln / 2), max(hi[k], c + ln / 2)
                    if x['axis'] in LONG:  # longer on the side that stays in the housing
                        if d[1] > -d[0]:
                            lo[k] = hi[k] - LONG[x['axis']]
                        else:
                            hi[k] = lo[k] + LONG[x['axis']]
                    e['flange'] = 2.0 if x['axis'] != 'A-Service-holder/X1' else 0.9  # gripper only 10 mm thick
                sl.append(
                    dict(t=TH, keep=KP, ends=ends, group=h, kind=kind, ax=ax, sd=sd, body=(lo, hi), way=d, screws=V)
                )
            free = lambda b, h: stages.clear(
                np.array([b[0]], float), np.array([b[1]], float), np.array([(v[0], v[1]) for v in ob(h)], float)
            )[0]
            for s in sl:  # a plate that moves out of the end becomes as large as the housing and the room allow
                if s['kind'] != 'end' or direct:
                    continue
                for i in range(3):
                    if i == k:
                        continue
                    for u, sg in ((0, -1), (1, 1)):
                        for _ in range(20):
                            q0, q1 = [*s['body'][0]], [*s['body'][1]]
                            (q0, q1)[u][i] += sg * 2.0
                            if (
                                (B[1][i] - q1[i] if u else q0[i] - B[0][i]) < 3.0
                                or q1[i] - q0[i] > 46
                                or not free((q0, q1), s['group'])
                            ):
                                break
                            s['body'] = (q0, q1)
            B0 = B
            B = [*B[0]], [*B[1]]
            for i in range(3):
                end_ = sl[0]['kind'] == 'end'
                far_ = i == (k if end_ else sl[0]['ax'])
                u_ = 0 if sl[0]['sd'] > 0 else 1
                if direct or i == k and not end_:
                    continue
                want = (
                    (
                        lambda u: (
                            (st + THICK + 17 if end_ else sl[0]['t'] + 6.5 + (4 if len(sl) > 1 else 0))
                            - (B0[1][i] - B0[0][i])
                            if u == u_
                            else 0
                        )
                    )
                    if far_
                    else lambda u: (
                        max([(s['body'][u][i] - B0[u][i]) * (1 if u else -1) + e.get('flange', FL) + 7.0 for s in sl])
                        if sl[0]['kind'] == 'side'
                        else (44 - (B0[1][i] - B0[0][i])) / 2
                    )
                )
                for u, sg in ((0, -1), (1, 1)):
                    for gr in np.arange(max(0.0, want(u) * (1 if far_ else max(gf, 0))), 0.0, -1.0):
                        q0, q1 = [*B[0]], [*B[1]]
                        (q0, q1)[u][i] += sg * gr
                        if free((q0, q1), g):
                            B = (q0, q1)
                            break
            e['box'] = fmt(B)
            e['grown'] = [round(abs(a - b), 1) for a, b in zip(B[0] + B[1], [*B0[0], *B0[1]])]
            core = [
                (
                    [
                        v - (f['M'] * 0.5 + 1.2 if i != f['ax'] else (2.4 * f['M'] if f['sd'] > 0 else 0))
                        for i, v in enumerate(f['p'])
                    ],
                    [
                        v + (f['M'] * 0.5 + 1.2 if i != f['ax'] else (2.4 * f['M'] if f['sd'] < 0 else 0))
                        for i, v in enumerate(f['p'])
                    ],
                )
                for f in fix
                if f['tap']
            ] + [
                (
                    [
                        v - (HEAD[f['M']] / 2 + 0.3 if i != f['ax'] else (5.5 if f['sd'] > 0 else 0))
                        for i, v in enumerate(f['p'])
                    ],
                    [
                        v + (HEAD[f['M']] / 2 + 0.3 if i != f['ax'] else (5.5 if f['sd'] < 0 else 0))
                        for i, v in enumerate(f['p'])
                    ],
                )
                for f in fix
                if not f['tap']
            ]
            # the actuator: every place flat against the housing (or in it, under the slider), both ways round, and bodies that lead from its rod to the slider. The shortest free one counts
            s0 = sl[0]
            if direct:
                s0['kind'] = 'direct'
                s0['body'] = bx(next(p for p in P if p['name'] == s0['screws'][0]['to'] and p['group'] == s0['group']))
            lo, hi = s0['body']
            across = [i for i in range(3) if i != k]
            S_ = float(re.search(r'L12-(\d+)', x['motor'])[1])
            LB = 52.0 + S_
            n_ = len(A) if len(A) > 1 else 1
            own_ = [(s['body'][0], s['body'][1]) for s in sl]
            best = None
            C_ = []
            for wa, ha in (across, across[::-1]):  # 15 mm along wa, 18 mm along ha
                sz = [0.0] * 3
                sz[k] = LB
                sz[wa] = 31.0 if two else 15.0
                sz[ha] = 18.0
                wide = 40.0 if CK in CABLE and gf < 0 else 0.0
                ks = np.arange(
                    (lo[k] + hi[k]) / 2 - LB / 2 - S_ - 30 - wide,
                    (lo[k] + hi[k]) / 2 + LB / 2 + S_ + 31 + wide,
                    4.0 if not wide else 8.0,
                )
                for i, gap_ in (
                    (i, d_)
                    for i in across
                    for d_ in (
                        (0.0, 6.0, 14.0, 22.0, 32.0)
                        if gf >= 0
                        else (0.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 72.0) if CK not in CABLE else range(0, 60, 5)
                    )
                ):  # farther out it stands on an arm of the housing
                    j_ = next(v for v in across if v != i)
                    for sd_ in (1, -1):
                        if (i, sd_) == (s0['ax'], s0['sd']) and s0['kind'] == 'side':
                            continue  # the slider and its keepers lie there
                        f_ = B[1][i] + sz[i] / 2 + 0.2 + gap_ if sd_ > 0 else B[0][i] - sz[i] / 2 - 0.2 - gap_
                        for u in np.arange(
                            B[0][j_] - sz[j_] / 2 + 8 - (40 if CK not in CABLE else 30) * (gf < 0),
                            B[1][j_] + sz[j_] / 2 - 7.9 + (40 if CK not in CABLE else 30) * (gf < 0),
                            3.0 if gf >= 0 else 5.0 if CK not in CABLE else 4.0,
                        ):
                            for v in ks:
                                c = [0.0] * 3
                                c[k], c[i], c[j_] = v, f_, u
                                C_.append((0, *c, *sz))
                if all(B[1][i] - B[0][i] >= sz[i] + 5 + (s0['t'] if i == s0['ax'] else 0) for i in across):
                    for u in np.arange(B[0][wa] + sz[wa] / 2 + 2.5, B[1][wa] - sz[wa] / 2 - 2.4, 3.0):
                        for w in np.arange(B[0][ha] + sz[ha] / 2 + 2.5, B[1][ha] - sz[ha] / 2 - 2.4, 3.0):
                            for v in ks:
                                c = [0.0] * 3
                                c[k], c[wa], c[ha] = v, u, w
                                C_.append((1, *c, *sz))
            C_ = np.array(C_)
            ce, sz = C_[:, 1:4], C_[:, 4:7]
            O_ = np.array([(v[0], v[1]) for v in ob(g)], float)
            fr = np.array([(v[0], v[1]) for v in own_], float)
            bl, bh = ce - sz / 2, ce + sz / 2
            ov = np.minimum(bh[:, k], B[1][k]) - np.maximum(bl[:, k], B[0][k])
            C_ = C_[(ov >= (-20 if gf >= 0 else -70 if CK not in CABLE else -180)) & stages.clear(bl, bh, O_)]
            cab = CABLE.get(CK)
            if (x['axis'], it) in PIN:
                C_ = [c for c in C_ if all(abs(c[1 + i] - PIN[x['axis'], it][i]) < 3.1 for i in range(3))]
            swp = [shift(v['body'], k, v['way']) for v in sl]
            C_ = [
                c
                for c in C_
                if not any(
                    meet((c[1:4] - c[4:7] / 2, c[1:4] + c[4:7] / 2), v, -0.4) for v in swp + (core if c[0] else [])
                )
            ]
            tried = []
            for c in C_:
                for en in (1, -1):
                    rest = s0['way'][0] if en > 0 else s0['way'][1]
                    tip = c[1 + k] + en * LB / 2
                    q0 = tip + en * 1.5 - rest
                    z = sorted((q0, q0 + en * ROD))
                    far = max(0.0, lo[k] - z[0], z[1] - hi[k])
                    d_ = [max(0.0, lo[i] + 5 - c[1 + i], c[1 + i] - hi[i] + 5) for i in across]
                    tried.append(
                        (
                            far
                            + (0 if not two or c[0] else 30)
                            + sum(d_)
                            + (0 if c[0] else 3)
                            + (0 if min(c[1 + k] + LB / 2, B[1][k]) - max(c[1 + k] - LB / 2, B[0][k]) >= 24 else 15)
                            + 0.02 * abs(c[1 + k] - (lo[k] + hi[k]) / 2),
                            en,
                            tuple(z),
                            tuple(c),
                        )
                    )
            if cab:  # any free place near by, with 45 mm for the rod and the end of the cable
                pad = lambda c, en: (
                    [c[1 + i] - c[4 + i] / 2 - (min(45, st + 18) if i == k and en < 0 else 0) for i in range(3)],
                    [c[1 + i] + c[4 + i] / 2 + (min(45, st + 18) if i == k and en > 0 else 0) for i in range(3)],
                )
                O3 = np.array([(v[0], v[1]) for v in ob(g)], float)
                got = None
                for sc, en, z, c in sorted(
                    tried, key=lambda v: sum((v[3][1 + i] - (B[0][i] + B[1][i]) / 2) ** 2 for i in range(3))
                ):
                    b_ = pad(c, en)
                    sa = saddle(c, B, k, across)
                    if (
                        stages.clear(np.array([b_[0]], float), np.array([b_[1]], float), O3)[0]
                        and stages.clear(
                            np.array([v[0] for v in sa], float), np.array([v[1] for v in sa], float), O3
                        ).all()
                        and not any(meet(b_, v, 0) for v in swp)
                    ):
                        got = (sc, c, en, sa)
                        break
                if not got and gf >= 0:
                    todo.insert(0, (x, it, gf - 0.5))
                    continue
                if not got:
                    bad.append((name, 'no place for the actuator, even with a cable'))
                    continue
                sc, c, en, sa = got
                body = (np.array(c[1:4]) - np.array(c[4:7]) / 2, np.array(c[1:4]) + np.array(c[4:7]) / 2)
                e['act'] = [fmt(body)]
                e['saddle'] = [fmt(v) for v in sa]
                e['rod'] = en
                e['cable'] = cab
                s0['lug'] = []
                for s, d_ in zip(sl, cab):  # the end wall takes the cable housing
                    s['pull'] = d_
                    end = (s['body'][1][k] + max(s['way']) + 5.0) if d_ > 0 else (s['body'][0][k] + min(s['way']) - 5.0)
                    e['box'][1 if d_ > 0 else 0][k] = round(
                        max(e['box'][1][k], end) if d_ > 0 else min(e['box'][0][k], end), 2
                    )
                act += [
                    (body, g, 'actuator ' + it),
                    *((v, g, 'saddle ' + it) for v in sa),
                    *((v['body'], v['group'], 'slider ' + it) for v in sl),
                ]
                e.update(sliders=sl, fix=fix, inside=False, why=why)
                out.append(e)
                [bad.append((name, w_)) for w_ in why]
                continue
            tried.sort()
            OB = {}
            arr = lambda h: OB.setdefault(h, np.array([(v[0], v[1]) for v in ob(h)], float))
            if tried:
                l_ = np.array([[z[0] if i == k else c[1 + i] - 5.0 for i in range(3)] for _, _, z, c in tried])
                u_ = np.array([[z[1] if i == k else c[1 + i] + 5.0 for i in range(3)] for _, _, z, c in tried])
                tried = [v for v, y_ in zip(tried, stages.clear(l_, u_, arr(s0['group']))) if y_]
            for sc, en, z, c in tried[:9000]:
                body = (np.array(c[1:4]) - np.array(c[4:7]) / 2, np.array(c[1:4]) + np.array(c[4:7]) / 2)
                done = False
                for order in (across, across[::-1]):
                    h_ = 5.0
                    p0 = ([0.0] * 3, [0.0] * 3)
                    p0[0][k], p0[1][k] = z
                    for i in across:
                        hp = 13.0 if two and c[4 + i] > 30 else h_
                        p0[0][i], p0[1][i] = c[1 + i] - hp, c[1 + i] + hp
                    L_ = [p0]
                    at = [*c[1:4]]
                    for i in order:
                        hw = min(h_, (hi[i] - lo[i]) / 2)
                        t = min(max(at[i], lo[i] + hw), hi[i] - hw)
                        p1 = ([0.0] * 3, [0.0] * 3)
                        p1[0][k], p1[1][k] = z
                        j = next(v for v in across if v != i)
                        p1[0][i], p1[1][i] = min(at[i], t) - (h_ if at[i] <= t else hw), max(at[i], t) + (
                            h_ if at[i] >= t else hw
                        )
                        p1[0][j], p1[1][j] = at[j] - h_, at[j] + h_
                        if abs(at[i] - t) > 0.1:
                            L_.append(p1)
                        at[i] = t
                    p2 = ([0.0] * 3, [0.0] * 3)
                    p2[0][k], p2[1][k] = min(z[0], lo[k]), max(z[1], hi[k])
                    for i in across:
                        hw = min(h_, (hi[i] - lo[i]) / 2)
                        p2[0][i], p2[1][i] = at[i] - hw, at[i] + hw
                    if p2[1][k] - p2[0][k] > hi[k] - lo[k] + 0.1 and not direct:
                        L_.append(p2)
                    if direct and (min(z[1], hi[k]) - max(z[0], lo[k]) < 5):
                        p2[0][k], p2[1][k] = (z[0], lo[k]) if z[0] < lo[k] else (hi[k], z[1])
                        L_.append(p2)
                    l_, u_ = np.array([v[0] for v in L_], float), np.array([v[1] for v in L_], float)
                    if not stages.clear(l_, u_, arr(s0['group'])).all():
                        if len(tried) and '-v' in sys.argv:
                            [
                                DEBUG.setdefault(name, C.Counter()).update([w_[2]])
                                for w_ in {
                                    v[2]: v for v in ob(s0['group']) if any(meet(b, v, 0.05) for b in L_)
                                }.values()
                            ]
                        continue
                    w0, w1 = l_.copy(), u_.copy()
                    w0[:, k] += min(s0['way'])
                    w1[:, k] += max(s0['way'])
                    if ((w0 < body[1] - 0.3) & (w1 > body[0] + 0.3)).all(1).any():
                        continue
                    if any(
                        meet((a_, b_), shift(v['body'], k, v['way']), 0.1) for a_, b_ in zip(w0, w1) for v in sl[1:]
                    ):
                        continue
                    if any(meet(a_b, v, 0.1) for a_b in zip(w0, w1) for v in core):
                        continue
                    sa = saddle(c, B, k, across)
                    if not c[0] and s0['kind'] == 'side' and FOOT[0] == (s0['ax'], s0['sd']):
                        continue
                    sl_, sh_ = np.array([v[0] for v in sa], float), np.array([v[1] for v in sa], float)
                    if '-v' in sys.argv and not c[0]:
                        [
                            DEBUG.setdefault(name + ' saddle', C.Counter()).update([w_])
                            for w_ in {v[2] for v in ob(g) if any(meet(b, v, 0.05) for b in sa)}
                        ]
                    if not c[0] and (
                        not stages.clear(sl_, sh_, O_).all()
                        or any(
                            meet(v, w_, 0.1)
                            for v in sa
                            for w_ in [*zip(w0, w1), *(shift(v2['body'], k, v2['way']) for v2 in sl if not direct)]
                        )
                    ):
                        continue
                    done = True
                    break
                if done:
                    best = (sc, L_, en, ())
                    e['act'] = [fmt(body)]
                    inside = bool(c[0])
                    e['saddle'] = [] if c[0] else [fmt(v) for v in sa]
                    act += [
                        (body, g, 'actuator ' + it),
                        *((v, g, 'saddle ' + it) for v in ([] if c[0] else sa)),
                        *((v, s0['group'], 'lug ' + it) for v in L_),
                        *((v['body'], v['group'], 'slider ' + it) for v in sl if not direct),
                    ]
                    break
            if not best and gf >= 0:
                todo.insert(0, (x, it, gf - 0.5))
                continue  # smaller housing, at last farther away
            if not best:
                bad.append((name, 'no free place for the actuator with a way to the slider', len(C_), 'places'))
                e.update(sliders=sl, fix=fix, inside=inside)
                out.append(e)
                continue
            s0['lug'] = best[1]
            e['rod'] = best[2]
            if best[3]:
                why.append(f'lug {[fmt(b) for b in best[1]]} meets {sorted(best[3])[:6]}')
            e.update(sliders=sl, fix=fix, inside=inside)
            for s in sl:
                if s['kind'] == 'end' and (x['axis'], it) in RAIL:
                    e['rail'] = rail(e)
                    for n_, h_, b_ in e['rail']:
                        X = {v[2] for v in ob(h_) if meet(b_, v, 0.05)} - {s['screws'][0]['to']}
                        if X:
                            why.append(f'{n_} of the rail meets {sorted(X)[:6]}')
                elif s['kind'] == 'end' and not direct:
                    s['pins'], s['bushes'] = bushes(st, B[1][k] - B[0][k])
            if x['axis'] in NOSE:
                e['nose'] = fmt(NOSE[x['axis']])
                X = {v[2] for v in ob(g) if meet(e['nose'], v, 0.05)}
                if X:
                    why.append(f'nose of the housing meets {sorted(X)[:6]}')
            e['why'] = why
            out.append(e)
            for s in sl:
                if direct:
                    continue
                X = {v[2] for v in ob(s['group']) if meet(s['body'], v, 0.05) and not v[2].endswith(it)}
                if X:
                    why.append(f"slider {fmt(s['body'])} meets {sorted(X)[:6]}")
            [bad.append((name, w)) for w in why]
    return out, bad


def side_open(B, body, k, s0):
    """Side of the housing through which a buried actuator is put in: the nearest one that is not the face of the slider."""
    c = [
        (i, s, (B[1][i] - body[1][i]) if s > 0 else body[0][i] - B[0][i])
        for i in range(3)
        if i != k
        for s in (1, -1)
        if (i, s) != (s0['ax'], s0['sd'])
    ]
    return min(c, key=lambda v: v[2])[:2]


def top_(B, ax, sd):
    return B[1][ax] if sd > 0 else B[0][ax]


def lever(E, out, notes, screws, bad, bxs, cyl, H_):
    """Makes two sliders move against each other: each has a tail that reaches past the middle, a lever on a shoulder screw between them turns one way into the other."""
    k, B = E['k'], E['box']
    s1, s2 = E['sliders']
    ax, sd = s1['ax'], s1['sd']
    j = next(i for i in range(3) if i not in (k, ax))
    top = top_(B, ax, sd)
    base = top - sd * s1['t']
    g = max(abs(v) for v in s1['way'])
    mid = lambda s: (s['body'][0][k] + s['body'][1][k]) / 2
    ck = (mid(s1) + mid(s2)) / 2
    cj = (s1['body'][0][j] + s1['body'][1][j]) / 2
    r = 10.0
    arm = math.hypot(r, g / 2) + 4.5
    hs = H_[0]
    box = lambda k0, k1, j0, j1, a0, a1: ([0.0] * 3, [0.0] * 3)

    def mk(k0, k1, j0, j1, a0, a1):
        lo, hi = [0.0] * 3, [0.0] * 3
        lo[k], hi[k] = sorted((k0, k1))
        lo[j], hi[j] = sorted((j0, j1))
        lo[ax], hi[ax] = sorted((base + sd * a0, base + sd * a1))
        return lo, hi

    c = [0.0] * 3
    c[k], c[j], c[ax] = ck, cj, base
    hs = hs.cut(
        cyl(
            2 * math.hypot(arm, 5) + 1,
            3.4 + s1['t'],
            [v - (sd * 3.4 if i == ax else 0) for i, v in enumerate(c)],
            ax,
            sd,
        )
    )
    for s, u in ((s1, -1), (s2, 1)):
        n = next(i for i, v in enumerate(out) if v[0].endswith('_slider_' + s['group']))
        up = mid(s) > ck
        near = s['body'][0][k] if up else s['body'][1][k]
        m = -(s['way'][0] + s['way'][1]) / 2  # the pin stands over the pivot in the middle of the way
        t = mk(near + (2 if up else -2), ck + m + (-4 if up else 4), cj + u * r - 3.5, cj + u * r + 3.5, 0.05, 4.9)
        p = [0.0] * 3
        p[k], p[j], p[ax] = ck + m, cj + u * r, base - sd * 3.0
        q = out[n][1].fuse(bxs(t)).fuse(cyl(4, 6, p, ax, sd)).removeSplitter()
        out[n] = (out[n][0], q, out[n][2], out[n][3] + ' The 4 mm pin in the tail is pressed in.')
        sw = shift(t, k, s['way'])
        hs = hs.cut(bxs(grow(sw, [0.4] * 3))).cut(
            bxs(
                (
                    lambda b: (
                        [min(a, top) if i == ax else a for i, a in enumerate(b[0])],
                        [max(a, top) if i == ax else a for i, a in enumerate(b[1])],
                    )
                )(grow(sw, [0.4] * 3))
            )
        )
        s['tail'] = [t]
    # drawn half way, where it stands straight across
    L = bxs(mk(ck - 5, ck + 5, cj - arm, cj + arm, -2.95, -0.05)).cut(
        cyl(5.02, 9, [v - (sd * 4 if i == ax else 0) for i, v in enumerate(c)], ax, sd)
    )
    for u in (-1, 1):
        L = L.cut(bxs(mk(ck - 2.05, ck + 2.05, cj + u * (r - 2.2), cj + u * (arm - 1.5), -4, 1)))
    out.append(
        (
            E['name'] + '_lever',
            L,
            'steel 3 mm',
            f'Lever between the two sliders, on a shoulder screw 5 mm. Turns {2 * math.degrees(math.atan(g / 2 / r)):.0f} degrees.',
        )
    )
    screws.append(('shoulder screw 5x4 M4', 1))
    hs = hs.cut(cyl(3.3, 9, [v - (sd * 3.4 if i == ax else 0) for i, v in enumerate(c)], ax, -sd))
    H_[0] = hs


def stop(E, hs, out, notes, screws, bad, cyl):
    """Hard stops where the position of the small actuator (0.25 mm) is not good enough: the slider is pressed against a screw that is set once."""

    def bore(s, d, l, p, i, sd, who):
        c = cyl(d, l, p, i, sd)
        f = s.common(c).Volume / c.Volume
        if f < 0.9:
            bad.append(f'{who}: only {f:.0%} material round the stop screw')
        return s.cut(c)

    if E['axis'] == 'N07/X1':  # outer end of the pull: from outside through the housing, the screw ends in the channel
        sg = 1 if E['item'][0] == '1' else -1
        x0 = E['box'][1][0] if sg > 0 else E['box'][0][0]
        p = lambda t: (x0 - sg * t, 2339.0, 532.0)
        hs = bore(hs, 3.3, 36.8, p(0), 0, -sg, 'housing').cut(cyl(4.5, 24, p(-1), 0, -sg))
        notes.append(
            'stop: M4 threaded rod, 46 long, slot sawn in the outer end, lock nut outside. Turn it in until the blades just draw the insulation off, then lock it'
        )
        screws.extend([('M4 threaded rod, 46 mm', 1), ('nut M4', 1)])
    if E['axis'] == 'C-Dry-pattern-bench/Z3':  # lowest point: a rod in the lug hangs with two nuts on the saddle
        for i, (n, s, mat, txt) in enumerate(out):
            if '_slider_' in n:
                out[i] = (
                    n,
                    bore(s, 2.5, 8.0, (931.4, 2143.5, 612.5), 2, 1, 'lug'),
                    mat,
                    txt + ' M3 thread in the lug for the rod of the depth stop.',
                )
            if n.endswith('_saddle'):
                out[i] = (
                    n,
                    bore(s, 3.4, 24.0, (931.4, 2143.5, 623.0), 2, 1, 'saddle'),
                    mat,
                    txt + ' The hole of 3.4 guides the rod of the depth stop.',
                )
        notes.append(
            'depth stop: M3 threaded rod, 46 long, glued into the lug, goes up through the saddle. Washer and two nuts on top set the lowest point'
        )
        screws.extend([('M3 threaded rod, 46 mm', 1), ('nut M3', 2), ('washer M3', 1)])
    return hs


def railed(E, s, q, hs, out, notes, screws, bad, bxs, cyl):
    """Jaw of N06 on a rail MGN7: rail under slider and bearing block, carriage on an arm of the housing."""
    R = {n: b for n, _, b in E['rail']}
    y = RAIL[E['axis'], E['item']]
    X = lambda v: v if s['sd'] > 0 else 2000 - v
    z_ = lambda x, d, a, b: cyl(d, b - a, (X(x), y, a), 2, 1)
    lo, hi = s['body']
    way = shift((lo, hi), 0, s['way'])
    foot = [*lo], [*hi]
    foot[0][1], foot[1][1], foot[0][2], foot[1][2] = y - 6, y + 6, 691.0, lo[2] + 1
    q = q.fuse(bxs(foot)).cut(z_(866, 1.6, 690, 698))
    room = grow(shift(foot, 0, s['way']), [0.3, 0.3, 0.0])
    room[0][2] = 680
    r0, r1 = R['rail']
    slot = grow(shift((r0, r1), 0, s['way']), [0.3, 0.4, 0.4])
    hs = hs.cut(bxs(room)).cut(bxs(slot))
    arm = bxs(R['arm']).fuse([bxs(R['foot_1']), bxs(R['foot_2'])]).removeSplitter()
    for a in (-6, 6):
        for b in (-4, 4):
            arm = arm.cut(cyl(2.4, 20, (X(876.75 + b), y + a, 670), 2, 1))
    for a in (-15, 15):
        for x in (858.5, 866.5):
            p = (X(x), y + a, 670)
            arm = arm.cut(cyl(3.4, 30, p, 2, 1)).cut(cyl(6.5, 12.5, p, 2, 1))
            c = cyl(4.2, 4.5, (X(x), y + a, 690), 2, 1)
            if hs.common(c).Volume < 0.85 * c.Volume:
                bad.append(
                    f'arm: thread M3 at {X(x):.1f} {y + a:.1f} has only {hs.common(c).Volume / c.Volume:.0%} material'
                )
            hs = hs.cut(cyl(2.5, 5.0, (X(x), y + a, 689.9), 2, 1))
    out.append(
        (
            E['name'] + '_arm',
            arm,
            'EN AW-6082',
            'Carries the carriage MGN7C. Set it with the jaw moving free, then tighten. Both seats in one clamping.',
        )
    )
    notes.append(
        'rail MGN7, 32.5 long, first hole 10.5 from the end: one screw M2x6 into the slider, one into the bearing block. No guide pins'
    )
    screws.extend([('rail MGN7, 32.5 mm', 1), ('carriage MGN7C', 1), ('M2x6', 2), ('M2x8', 4), ('M3x12', 4)])
    return q, hs


def build(E):
    """Solids of one mechanism. Gives (list of (name, solid, material, text)), faults."""
    V = FreeCAD.Vector
    k = E['k']
    B = E['box']
    g = E['stroke']
    bad = []
    out = []
    bxs = lambda b: Part.makeBox(*[max(q - p, 0.01) for p, q in zip(*b)], V(*b[0]))
    ex = lambda i, s=1: V(*[s if a == i else 0 for a in range(3)])
    cyl = lambda d, l, p, i, s: Part.makeCylinder(d / 2, l, V(*p), ex(i, s))
    direct = E['sliders'][0]['kind'] == 'direct'
    hs = bxs(B)
    body = E['act'][0]
    notes = []
    screws = []
    spots = []  # screws of the keeper strips
    threads = []  # of the housing, looked at again when everything is cut

    def tap(solid, p, i, s, M, deep, who):
        """A thread in from the face at p along -s. The material must be there."""
        core = cyl(M + 1.2, deep, p, i, -s)
        f = solid.common(core).Volume / core.Volume
        short = solid is hs and f < 0.8 and firm(p, i, s, M, 0.85)
        if short:  # whole at the mouth, open farther in
            deep = 1.1 * M
            notes.append(
                f"{who} at {p[0]:.1f} {p[1]:.1f} {p[2]:.1f}: take the screw 2 mm shorter, its end may not reach the slider"
            )
        elif f < 0.8:
            bad.append(f'{who}: thread M{M:g} has only {f:.0%} material')
        if solid is hs:
            threads.append(([*p], i, s, M, deep + 0.8 * M, who))
        return solid.cut(cyl(TAP[M], deep + 0.8 * M, p, i, -s))

    later = []  # holes for the neighbours are cut last. Everything else keeps clear of them
    for f in E['fix']:
        ax, sd = f['ax'], f['sd']
        H_ = B[1][ax] - B[0][ax]
        at = lambda d: [v - (sd * d if i == ax else 0) for i, v in enumerate(f['p'])]
        if any(
            v['ax'] == ax
            and v['sd'] == -sd
            and v['tap'] != f['tap']
            and all(abs(v['p'][i] - f['p'][i]) < 3 for i in range(3) if i != ax)
            for v in E['fix']
        ):
            later.append(cyl(CLR[f['M']], H_ + 1, at(-0.5), ax, -sd))
        elif f['tap']:
            later.append(cyl(TAP[f['M']], min(2.2 * f['M'], H_ - 0.5) + 0.8 * f['M'], at(0), ax, -sd))
        else:
            seat = max(3.5, min(5.0, f['L'] - 1.6 * f['M']))
            later.append(cyl(CLR[f['M']], H_ + 1, at(-0.5), ax, -sd))
            if H_ > seat + 1:
                later.append(cyl(HEAD[f['M']], H_ - seat + 1, at(seat), ax, -sd))

    def firm(p, i, s, M, need=0.97):
        """Is there metal all round a thread from this point of the face, on 1.1 times its size?"""
        core = cyl(M + 1.2, 1.1 * M, p, i, -s)
        left_ = hs.common(core)
        near_ = [c for c in later if c.BoundBox.intersect(core.BoundBox)]
        left_ = left_.cut(near_) if near_ else left_
        return left_.Volume > need * core.Volume

    if not direct:
        for s in E['sliders']:
            lo, hi = s['body']
            ax, sd = s['ax'], s['sd']
            T_, K_ = s['t'], s['keep']
            q = bxs((lo, hi))
            w = shift((lo, hi), k, s['way'])
            lug = [bxs(b) for b in s.get('lug', [])]
            if s['kind'] == 'side':
                j = next(i for i in range(3) if i not in (k, ax))
                fl = E.get('flange', FL)
                a0, a1 = [*lo], [*hi]
                a0[j] -= fl
                a1[j] += fl
                base = lo[ax] if sd > 0 else hi[ax]
                a0[ax], a1[ax] = sorted((base, base + sd * (T_ - K_ - 0.1)))
                q = q.fuse(bxs((a0, a1)))
                c0, c1 = shift((a0, a1), k, s['way'])
                c0, c1 = [*c0], [*c1]
                c0[j] -= 0.1
                c1[j] += 0.1
                c0[ax], c1[ax] = sorted((base - sd * 0.05, base + sd * (T_ - K_)))
                d0, d1 = grow(w, [0.15 if i == j else 0.3 if i == k else 0.0 for i in range(3)])
                d0[ax], d1[ax] = sorted((base - sd * 0.05, base + sd * (T_ + 1)))
                for u in (
                    0,
                    1,
                ):  # the channel runs out of an end the slider comes near to, else it is closed 0.5 mm behind the way
                    e_ = (c0, c1)[u]
                    near_ = abs(e_[k] - B[u][k]) < 6 or (e_[k] - B[u][k]) * (1 if u else -1) > 0
                    e_[k] = B[u][k] + (1 if u else -1) * 1.0 if near_ else e_[k] + (0.5 if u else -0.5)
                    (d0, d1)[u][k] = e_[k]
                isl = [
                    grow((f['p'], f['p']), [f['M'] / 2 + 2.4 if i != ax else 0 for i in range(3)])
                    for f in E['fix']
                    if f['tap']
                    and f['ax'] == ax
                    and f['sd'] == sd
                    and meet(
                        grow((f['p'], f['p']), [f['M'] / 2 if i != ax else 1 for i in range(3)]),
                        (c0, d1) if sd > 0 else (d0, c1),
                        0,
                    )
                ]
                cc = bxs((c0, c1)).fuse(bxs((d0, d1)))
                for b in isl:
                    b[0][ax], b[1][ax] = min(b[0][ax], top_(B, ax, sd) - sd * (T_ + 1), top_(B, ax, sd)), max(
                        b[1][ax], top_(B, ax, sd) - sd * (T_ + 1), top_(B, ax, sd)
                    )
                    cc = cc.cut(bxs(b))
                    q = q.cut(
                        bxs(grow(shift(b, k, [-v for v in s['way']]), [0.3] * 3))
                    )  # a neighbour is screwed down in the middle of the channel: it keeps an island, the slider a slot
                if len(E['sliders']) > 1:
                    o2 = next(v for v in E['sliders'] if v is not s)['body']
                    half = (lo[k] + hi[k] + o2[0][k] + o2[1][k]) / 4
                    up_ = lo[k] + hi[k] > 2 * half
                    (c0 if up_ else c1)[k] = half + (0.6 if up_ else -0.6)
                hs = hs.cut(cc)
                k0, k1 = [*c0], [*c1]
                k0[k], k1[k] = max(c0[k], B[0][k]), min(c1[k], B[1][k])
                top = B[1][ax] if sd > 0 else B[0][ax]
                for u in (0, 1):  # keeper strips lie in a step on both sides
                    wall = (lo[j] - B[0][j]) if u == 0 else (B[1][j] - hi[j])
                    if wall < fl + 4.7 and wall >= fl + 0.9:
                        notes.append(
                            'one side of the channel is undercut with a T-slot cutter, the slider goes in from the end'
                        )
                        continue  # no room for a screwed strip: the housing keeps a lip
                    e0, e1 = [*k0], [*k1]
                    e0[ax], e1[ax] = sorted((top - sd * K_, top + sd * 0.01))
                    e0[j], e1[j] = (
                        (max(B[0][j], lo[j] - fl - 7.5), lo[j] - 0.15)
                        if u == 0
                        else (hi[j] + 0.15, min(B[1][j], hi[j] + fl + 7.5))
                    )
                    wd = e1[j] - e0[j]
                    M = 3.0 if wd - fl > 5.4 else 2.0
                    q_ = [0.0] * 3
                    q_[j] = (e0[j] + (wd - fl) / 2) if u == 0 else (e1[j] - (wd - fl) / 2)
                    q_[ax] = top - sd * K_
                    good = []
                    for v in range(int(e0[k] + 4.6), int(e1[k] - 3.5)):
                        q_[k] = v
                        if firm(q_, ax, sd, M, 0.85):
                            good.append(v)
                    if wd >= fl + 3 and (not good or good[-1] - good[0] < 10):
                        notes.append(
                            'one side of the channel is undercut with a T-slot cutter, the slider goes in from the end'
                        )
                        continue  # a hole for a neighbour runs under the strip: the housing keeps a lip here
                    st = bxs((e0, e1))
                    hs = hs.cut(
                        bxs(
                            (e0, [v + (sd if i == ax and sd > 0 else 0) for i, v in enumerate(e1)])
                            if sd > 0
                            else ([v - (1 if i == ax else 0) for i, v in enumerate(e0)], e1)
                        )
                    )
                    n = max(2, round((e1[k] - e0[k]) / 30))
                    if wd < fl + 3:
                        bad.append('no room beside the slider for a keeper strip')
                        continue
                    for a in range(n):
                        p = [0.0] * 3
                        p[k] = e0[k] + 5 + (e1[k] - e0[k] - 10) * a / (n - 1)
                        p[j] = (e0[j] + (wd - fl) / 2) if u == 0 else (e1[j] - (wd - fl) / 2)
                        p[ax] = top
                        spots.append((len(out), [*p], ax, sd, k, M, K_, e0[k] + 3.6, e1[k] - 3.6))
                        screws.append((f'M{M:g}x8 countersunk', 1))
                    for b in [b for s2 in E['sliders'] for b in s2.get('lug', []) + s2.get('tail', [])]:
                        st = st.cut(bxs(grow(shift(b, k, s['way']), [0.4] * 3)))
                    st = max(st.Solids, key=lambda v: v.Volume)
                    out.append(
                        (
                            f"{E['name']}_keeper_{s['group']}_{u + 1}",
                            st,
                            'steel 3 mm',
                            'Keeper strip. Shim with foil until the slider runs without play.',
                        )
                    )
            else:  # two pins of 6 mm, pressed into the slider, in bronze bushes 6x10x10
                o = [i for i in range(3) if i != k]
                cv = shift((lo, hi), k, s['way'])
                inw = [grow((lo, hi), [0.3 if i != k else 0 for i in range(3)])]
                hs = hs.cut(bxs(grow(cv, [0.3] * 3)).common(bxs(grow(B, [1 if i == ax else 0 for i in range(3)]))))
                ln, BU = bushes(g, B[1][k] - B[0][k])
                P2 = []
                hit = [
                    cyl(12, 400, [v - (200 if i == k else 0) for i, v in enumerate(f['p'])], k, 1)
                    for f in E['fix'] + s['screws']
                    if f['ax'] == k
                ]
                no = [bxs(grow(b, [2] * 3)) for b in [body] + s['lug']]
                cand = [
                    (a, b)
                    for a in range(int(lo[o[0]] + 5), int(hi[o[0]] - 4))
                    for b in range(int(lo[o[1]] + 5), int(hi[o[1]] - 4))
                ]
                base = lo[k] if sd > 0 else hi[k]
                fr = []
                for a, b in cand[:: max(1, len(cand) // 160)]:
                    p = [0.0] * 3
                    p[o[0]], p[o[1]], p[k] = a, b, base
                    c = cyl(12, ln, p, k, -sd)
                    if (
                        all(c.distToShape(z)[0] > 0.2 for z in no)
                        and hs.common(c).Volume > 0.8 * c.Volume - 340 * g / 3
                        and all(
                            math.hypot(a - f['p'][o[0]], b - f['p'][o[1]]) > 6 + f['M'] / 2
                            for f in s['screws'] + [f for f in E['fix'] if f['ax'] == k]
                        )
                    ):
                        fr.append(p)
                if E.get('rail'):
                    fr = []
                if len(fr) > 1:
                    P2 = max(((p, q_) for i, p in enumerate(fr) for q_ in fr[i + 1 :]), key=lambda v: math.dist(*v))
                if E.get('rail'):
                    P2 = ()
                    q, hs = railed(E, s, q, hs, out, notes, screws, bad, bxs, cyl)
                elif not P2 or math.dist(*P2) < 12:
                    bad.append('no room for two guide pins')
                    P2 = ()
                for p in P2:
                    q = q.cut(cyl(5.98, THICK, p, k, sd))
                    hs = hs.cut(cyl(6.5, ln + 1 + 0.5, p, k, -sd))
                    in_ = max(
                        0.0, -min(s['way'], key=lambda z: z * sd) * sd
                    )  # way that goes inwards from the drawn place
                    a_ = [*p]
                    a_[k] -= sd * in_
                    hs = hs.cut(cyl(10, BU[-1][1], a_, k, -sd))
                if not E.get('rail'):
                    notes.append(
                        f'two pins 6h6 x {ln:.0f} pressed into the slider, bushes 6x10x10 sintered bronze'
                        + (f', one at each end of the bore of 10H7 x {BU[-1][1]:.0f}' if len(BU) > 1 else '')
                    )
                    screws.append((f'pin 6h6x{ln:.0f}', 2))
                    screws.append(('bush 6x10x10', 2 * len(BU)))
            for b in s.get('lug', []):
                hs = hs.cut(bxs(grow(shift(b, k, s['way']), [0.6] * 3)))
            for z in lug:
                q = q.fuse(z)
            if lug:
                c = [(a + b) / 2 for a, b in zip(*s['lug'][0])]
                c[k] = s['lug'][0][0][k]
                wd_ = max((i for i in range(3) if i != k), key=lambda i: s['lug'][0][1][i] - s['lug'][0][0][i])
                two = s['lug'][0][1][wd_] - s['lug'][0][0][wd_] > 25
                q = [
                    q := q.cut(cyl(4.3, ROD, [v + (o_ if i == wd_ else 0) for i, v in enumerate(c)], k, 1))
                    for o_ in ((-8.0, 8.0) if two else (0.0,))
                ][-1]
            for f in s['screws']:
                if f.get('sunk'):
                    b_ = [
                        v - (f['sd'] * (hi[f['ax']] - lo[f['ax']]) if i == f['ax'] else 0) for i, v in enumerate(f['p'])
                    ]
                    q = q.cut(cyl(CLR[f['M']], 20, f['p'], f['ax'], -f['sd'])).cut(
                        Part.makeCone(
                            HEAD[f['M']] / 2 + 0.2,
                            CLR[f['M']] / 2,
                            HEAD[f['M']] / 2 + 0.2 - CLR[f['M']] / 2,
                            V(*b_),
                            ex(f['ax'], f['sd']),
                        )
                    )
                    screws.append((f"M{f['M']:g}x{f['L']:g} countersunk", 1))
                    screws.append((f"shim washer {f['M']:g}x{2 * f['M']:g}x1", 1))
                    continue
                q = tap(q, f['p'], f['ax'], f['sd'], f['M'], 8.0 if f['ax'] != ax else T_, f"slider to {f['to']}")
            q = q.removeSplitter()
            out.append(
                (
                    f"{E['name']}_slider_{s['group']}",
                    q,
                    'steel, bright flat',
                    'Slider with lug for the M4 rod end. Faces that run: Ra 0.8.',
                )
            )
    else:
        s = E['sliders'][0]
        z = [bxs(b) for b in s['lug']]
        if z:
            q = z[0].fuse(z[1:]) if len(z) > 1 else z[0]
            c = [(a + b) / 2 for a, b in zip(*s['lug'][0])]
            c[k] = s['lug'][0][0][k]
            wd_ = max((i for i in range(3) if i != k), key=lambda i: s['lug'][0][1][i] - s['lug'][0][0][i])
            two = s['lug'][0][1][wd_] - s['lug'][0][0][wd_] > 25
            q = (
                [
                    q := q.cut(cyl(4.3, ROD, [v + (o_ if i == wd_ else 0) for i, v in enumerate(c)], k, 1))
                    for o_ in ((-8.0, 8.0) if two else (0.0,))
                ][-1]
                .cut(bxs(s['body']))
                .removeSplitter()
            )
            q = max(q.Solids, key=lambda v: v.Volume)
            out.append(
                (
                    f"{E['name']}_lug",
                    q,
                    'steel, bright flat',
                    f"Lug from the M4 rod end to {s['screws'][0]['to']}: glue with DP420 and one M2.5 through both, drilled together.",
                )
            )
        for b in s['lug']:
            hs = hs.cut(bxs(grow(shift(b, k, s['way']), [0.6] * 3)))
        hs = hs.cut(bxs(grow(shift(s['body'], k, s['way']), [0.5] * 3)))
    if len(E['sliders']) > 1 and not E.get('cable'):
        lever(E, out, notes, screws, bad, bxs, cyl, hs_ := [hs])
        hs = hs_[0]
    for s in E['sliders'] if E.get('cable') else ():
        lo, hi = s['body']
        d_ = s['pull']
        c = [(p + q) / 2 for p, q in zip(lo, hi)]
        end = B[1 if d_ > 0 else 0][k]
        p = [*c]
        p[k] = end
        hs = hs.cut(cyl(1.9, 60, p, k, -d_)).cut(cyl(5.2, 2.5, p, k, -d_))
        n = next((i for i, v in enumerate(out) if v[0].endswith('_slider_' + s['group'])), None)
        q_ = [*c]
        q_[k] = lo[k]
        if n is None:
            notes.append(f"the cable nipple hooks into {s['screws'][0]['to']}: 2 mm cross hole 5 mm from its end")
            continue
        f = out[n][1].cut(cyl(1.9, hi[k] - lo[k], q_, k, 1))
        out[n] = (
            out[n][0],
            f,
            out[n][2],
            'Slider. The brake cable runs through it and ends in a clamp nipple on its far side.',
        )
    if E.get('cable'):
        notes += [
            'pull cable 1.5 mm in a 5 mm bicycle brake housing, bends not tighter than 40 mm, from the M4 rod end to the slider',
            'return spring 5x0.6 beside or behind the slider, 3 to 5 N, cut to length on the bench',
        ]
        screws += [('brake cable 1.5 mm with housing 0.4 m', len(E['sliders'])), ('spring 5x0.6x30', len(E['sliders']))]
    if E['inside']:
        i, s_ = side_open(B, body, k, E['sliders'][0])
        p0, p1 = grow(body, [0.25] * 3)
        (p1 if s_ > 0 else p0)[i] = (B[1] if s_ > 0 else B[0])[i] + s_
        hs = hs.cut(bxs((p0, p1)))
        cv = [*body[0]], [*body[1]]
        j = next(a for a in range(3) if a not in (i, k))
        mid = (body[0][k] + body[1][k]) / 2
        cv[0][k], cv[1][k] = mid - 6, mid + 6
        cv[0][j], cv[1][j] = body[0][j] - 9, body[1][j] + 9
        face = (B[1] if s_ > 0 else B[0])[i]
        cv[0][i], cv[1][i] = sorted((face, face + s_ * 2))
        st = bxs(cv)
        ok = 0
        for u in (-1, 1):
            p = [0.0] * 3
            p[k] = mid
            p[j] = (body[0][j] if u < 0 else body[1][j]) + u * 4.7
            p[i] = face
            co = cyl(4.2, 6.0, p, i, -s_)
            if B[0][j] + 2.5 <= p[j] <= B[1][j] - 2.5 and firm(p, i, s_, 3.0):
                ok += 1
                hs = tap(hs, p, i, s_, 3.0, 6.0, 'strap')
                st = st.cut(cyl(3.4, 4, [v - (s_ if a == i else 0) for a, v in enumerate(p)], i, s_))
        if ok < 2:
            notes.append('actuator held by a pin 4 mm through its rear eye: drill it with the actuator in place')
        else:
            out.append(
                (E['name'] + '_strap', st, 'steel 2 mm', 'Holds the actuator in its pocket. 0.3 mm rubber under it.')
            )
            screws.append(('M3x6', 2))
    else:
        L = [bxs(b) for b in E['saddle']]
        sd_ = L[0].fuse(L[1:]) if len(L) > 1 else L[0]
        ch = [*body[0]], [*body[1]]
        ch[0][k] -= 40
        ch[1][k] += 40
        sd_ = sd_.cut(bxs(grow(ch, [0.2 if i != k else 0 for i in range(3)])))
        o = [i for i in range(3) if i != k]
        f2 = E['saddle'][1] if len(E['saddle']) > 1 else E['saddle'][0]
        out_ = max(o, key=lambda i: max(body[0][i] - B[1][i], B[0][i] - body[1][i]))
        s_ = 1 if body[0][out_] > B[0][out_] else -1
        j = next(i for i in o if i != out_)
        face = B[1][out_] if s_ > 0 else B[0][out_]
        l0, l1 = max(f2[0][k], B[0][k]) + 4, min(f2[1][k], B[1][k]) - 4
        w0, w1 = max(f2[0][j], B[0][j]) + 4, min(f2[1][j], B[1][j]) - 4
        P2 = ()
        for need in (0.97, 0.9, 0.85):
            C_ = []
            for a in range(9):
                for b in range(9):
                    p = [0.0] * 3
                    p[k], p[j], p[out_] = l0 + (l1 - l0) * a / 8, w0 + (w1 - w0) * b / 8, face
                    if firm(p, out_, s_, 3.0, need):
                        C_.append(p)
            P2 = max(
                ((p, p2) for a, p in enumerate(C_) for p2 in C_[a + 1 :]), key=lambda v: math.dist(*v), default=None
            )
            if P2 and math.dist(*P2) >= 6.9:
                break
        if not P2 or math.dist(*P2) < 6.9:
            bad.append('no place for the two screws of the saddle')
            P2 = ()
        for p in P2:
            hs = tap(hs, p, out_, s_, 3.0, 6.0, 'saddle')
            sd_ = sd_.cut(cyl(3.4, 40, p, out_, s_)).cut(
                cyl(6.5, 60, [v + (s_ * 4 if i == out_ else 0) for i, v in enumerate(p)], out_, s_)
            )
        sd_ = sd_.cut(bxs(grow(B, [0.0] * 3)))
        for s in E['sliders']:
            for b in s.get('lug', []):
                sd_ = sd_.cut(bxs(grow(shift(b, k, s['way']), [0.6] * 3)))
        # the M3 thread of the grub screw, in a wall over the actuator, as near to its middle as there is full material all round
        mid = [(body[0][i] + body[1][i]) / 2 if i != k else (f2[0][k] + f2[1][k]) / 2 for i in range(3)]
        for a, w_, d in (
            (a, w_, q / 2) for a, w_ in ((out_, s_), (j, 1), (j, -1)) for q in sorted(range(-40, 41), key=abs)
        ):
            wall = body[1][a] if w_ > 0 else body[0][a]
            p = [wall if i == a else mid[i] + (d if i == k else 0) for i in range(3)]
            ring = cyl(6.0, 40, p, a, w_).common(sd_)
            thick = max((abs(v.Point[a] - wall) for v in ring.Vertexes), default=0)
            if thick >= 2.0 and ring.Volume > 0.97 * math.pi * 9 * (thick - 0.25):  # 0.2 play over the actuator
                sd_ = sd_.cut(cyl(2.5, 40, [v - (w_ if i == a else 0) for i, v in enumerate(p)], a, w_))
                screws.append(('grub screw M3x4', 1))
                break
        else:
            bad.append('no place for the grub screw of the saddle')
        top = [*body[0]], [*body[1]]
        top[0][k] -= 40
        top[1][k] += 40
        (top[1] if s_ > 0 else top[0])[out_] += s_ * 10
        out.append(
            (
                E['name'] + '_saddle',
                sd_.removeSplitter(),
                'PETG, printed',
                'Carries the actuator. Slide it in from the end, clamp with one M3 grub screw and a rubber pad.',
            )
        )
        screws.append(('M3x10', 2))
    for f in E['fix']:
        ax, sd = f['ax'], f['sd']
        H_ = B[1][ax] - B[0][ax]
        if any(
            v['ax'] == ax
            and v['sd'] == -sd
            and v['tap'] != f['tap']
            and all(abs(v['p'][i] - f['p'][i]) < 3 for i in range(3) if i != ax)
            for v in E['fix']
        ):  # neighbours on both sides at the same place: one long screw through both
            if f['tap']:
                hs = hs.cut(
                    cyl(CLR[f['M']], H_ + 1, [v + (sd * 0.5 if i == ax else 0) for i, v in enumerate(f['p'])], ax, -sd)
                )
                notes.append(f"one screw M{f['M']:g} x {H_ + 12:.0f} clamps {f['to']} and the part opposite")
                screws.append((f"M{f['M']:g}x{H_ + 12:.0f}", 1))
            continue
        if f['tap']:
            hs = tap(hs, f['p'], ax, sd, f['M'], min(2.2 * f['M'], H_ - 0.5), f"housing to {f['to']}")
        else:
            seat = max(3.5, min(5.0, f['L'] - 1.6 * f['M']))
            hs = hs.cut(
                cyl(CLR[f['M']], H_ + 1, [v + (sd * 0.5 if i == ax else 0) for i, v in enumerate(f['p'])], ax, -sd)
            )
            if H_ > seat + 1:
                hs = hs.cut(
                    cyl(
                        HEAD[f['M']],
                        H_ - seat + 1,
                        [v - (sd * seat if i == ax else 0) for i, v in enumerate(f['p'])],
                        ax,
                        -sd,
                    )
                )
            ring = cyl(
                HEAD[f['M']] - 0.6,
                0.4,
                [v - (sd * (seat - 0.5) if i == ax else 0) for i, v in enumerate(f['p'])],
                ax,
                sd,
            ).cut(cyl(CLR[f['M']] + 0.1, 9, [v - (sd * seat if i == ax else 0) for i, v in enumerate(f['p'])], ax, sd))
            if hs.common(ring).Volume < 0.55 * ring.Volume and sum(not v['tap'] for v in E['fix']) > 2:
                notes.append(f"one screw to {f['to']} left out, the slider passes there")
            elif hs.common(ring).Volume < 0.55 * ring.Volume:
                bad.append(f"no seat for the screw to {f['to']} ({hs.common(ring).Volume / ring.Volume:.0%})")
    if E.get('nose'):
        n0, n1 = E['nose']
        s = E['sliders'][0]
        nose = bxs((n0, n1))
        for b in s['lug']:
            c0, c1 = shift(b, k, s['way'])
            side_ = [0.15 if i == 1 else 0.4 for i in range(3)]
            nose = nose.cut(bxs(grow((c0, c1), side_)))
        hs = hs.fuse(nose)
        notes.append('the nose of the housing guides the lug too: 0.1 to 0.2 mm wider than the lug')
    hs = stop(E, hs, out, notes, screws, bad, cyl)
    took, lost = [], C.Counter()
    for n_, p, ax, sd, kk, M, K_, a0, a1 in spots:
        way_ = sorted((a0 + 0.5 * v for v in range(int((a1 - a0) / 0.5) + 1)), key=lambda v: abs(v - p[kk]))
        for need, v in ((need, v) for need in (0.97, 0.85) for v in way_):
            q_ = [v if i == kk else w for i, w in enumerate(p)]
            low = [w - (sd * K_ if i == ax else 0) for i, w in enumerate(q_)]
            if all(math.dist(q_, w) > 2 * M + 1 for w in took) and firm(low, ax, sd, M, need):
                break
        else:
            if sum(w[0] == n_ for w in spots) - lost[n_] > 2:  # two are enough for a strip
                lost[n_] += 1
                screws.remove((f'M{M:g}x8 countersunk', 1))
                continue
            q_, low = p, [w - (sd * K_ if i == ax else 0) for i, w in enumerate(p)]
        took.append(q_)
        nm, st, *more = out[n_]
        st = st.cut(cyl(CLR[M], K_ + 1, [v + (sd * 0.5 if i == ax else 0) for i, v in enumerate(q_)], ax, -sd)).cut(
            Part.makeCone(HEAD[M] / 2 * 0.95, CLR[M] / 2, HEAD[M] / 2 - CLR[M] / 2, V(*q_), ex(ax, -sd))
        )
        out[n_] = nm, st, *more
        hs = tap(hs, low, ax, sd, M, 7.0, 'keeper')
    hs = hs.removeSplitter()
    S = sorted(hs.Solids, key=lambda v: -v.Volume)
    loose = sum(v.Volume for v in S[1:])
    if loose > 60:
        bad.append(f'housing falls into {len(S)} pieces, {loose:.0f} mm3 loose')
    out.insert(
        0,
        (
            E['name'] + '_housing',
            S[0],
            'EN AW-6060, sawn block',
            'Housing. Channel for the slider: +0.1/+0.2 mm wider than the slider.',
        ),
    )
    for p, i, s, M, deep, who in threads:
        long_ = best = 0
        for a in range(int(deep / 0.4)):
            at = [v - (s * (0.4 * a + 0.05) if j == i else 0) for j, v in enumerate(p)]
            ring_ = cyl(TAP[M] + 0.8, 0.3, at, i, -s).cut(
                cyl(TAP[M] + 0.1, 9, [v + (s if j == i else 0) for j, v in enumerate(at)], i, -s)
            )
            long_ = long_ + 0.4 if S[0].common(ring_).Volume > 0.93 * ring_.Volume else 0
            best = max(best, long_)
        if best < M:
            bad.append(f'{who}: thread M{M:g} at {p[0]:.1f} {p[1]:.1f} {p[2]:.1f} is closed on {best:.1f} mm only')
    for n, s, *_ in out[1:]:
        if len(s.Solids) != 1:
            bad.append(f"{n.split(E['name'])[-1]} is {len(s.Solids)} pieces")
        if not s.isValid():
            bad.append(n + ' not valid')
    for a in range(len(out)):
        for b in range(a):
            if '_lever' in out[a][0] + out[b][0] and '_slider' in out[a][0] + out[b][0]:
                continue  # drawn half way: its pins stand in the slots
            v = out[a][1].common(out[b][1]).Volume
            if v > 1.0:
                bad.append(f"{out[a][0].split(E['name'])[-1]} runs into {out[b][0].split(E['name'])[-1]}: {v:.0f} mm3")
    for s in E['sliders']:
        if s['kind'] == 'side':
            j = next(i for i in range(3) if i not in (k, s['ax']))
            a, b = s['body'][1][k] - s['body'][0][k], s['body'][1][j] - s['body'][0][j]
            if a < 0.7 * b:
                bad.append(f'slider only {a:.0f} long for {b:.0f} wide: it would jam')
    A = bxs(body)
    [
        bad.append(f"actuator runs into {n.split(E['name'])[-1]}: {A.common(s).Volume:.0f} mm3")
        for n, s, *_ in out
        if A.common(s).Volume > 2.0
    ]
    return out, bad, notes, screws


def draw(i, n):
    """Solids and tables. The drawings are made from them by sheets.py."""

    P = json.loads((OUT / 'plan.json').read_text())[i::n]
    R = []
    for E in P:
        try:
            out, bad, notes, scr = build(E)
        except Exception as x:
            R.append(dict(name=E['name'], bad=[f'{type(x).__name__}: {x}'], parts=[], screws=[]))
            continue
        rows = []
        notes = list(dict.fromkeys(notes))
        for nm, s, mat, txt in out:
            s.exportStep(str(OUT / f'{nm}.step'))
            b = s.BoundBox
            rows.append(
                dict(
                    name=nm,
                    machine=E['machine'],
                    axis=E['axis'],
                    item=E['item'],
                    material=mat,
                    size='x'.join(f'{v:.1f}' for v in (b.XLength, b.YLength, b.ZLength)),
                    volume_cm3=round(s.Volume / 1000, 2),
                    block_cm3=round(b.XLength * b.YLength * b.ZLength / 1000, 1),
                    note=txt,
                    remarks=' '.join(notes),
                )
            )
        R.append(dict(name=E['name'], bad=bad, parts=rows, screws=scr))
    (OUT / f'r{i}.json').write_text(json.dumps(R))


def main():
    import concurrent.futures as cf, time

    t0 = time.time()
    only = next((a[7:] for a in sys.argv if a.startswith('--only=')), '')
    OUT.mkdir(exist_ok=True)
    load_holders()
    M = sorted(
        {
            x['machine']
            for x in rd(H / 'data/axes.csv')
            if 'Actuonix' in x['motor'] and x['axis'] not in OWN and only in x['axis']
        }
    )
    P, bad = [], []
    with cf.ProcessPoolExecutor(14, initializer=load_holders) as ex:
        for p, b in ex.map(plan, [only if only else m + '/' for m in M]):
            P += p
            bad += b
    P = [e for e in P if e.get('act') and 'saddle' in e]
    [
        f.unlink()
        for f in [*OUT.glob('*.step'), *OUT.glob('*.pdf'), *OUT.glob('r*.json')]
        if not f.name.startswith('own')
    ]
    (OUT / 'plan.json').write_text(json.dumps(P, default=float))
    t1 = time.time()
    n = min(14, len(P))
    Q = [
        subprocess.Popen([sys.executable, '-B', '-W', 'ignore', __file__, '--build', str(i), str(n)]) for i in range(n)
    ]
    rc = [q.wait() for q in Q]
    R = [r for i in range(n) if (OUT / f'r{i}.json').exists() for r in json.loads((OUT / f'r{i}.json').read_text())]
    [(OUT / f'r{i}.json').unlink(missing_ok=True) for i in range(n)]
    bad += [(r['name'], b) for r in R for b in r['bad']]
    rows = [p for r in R for p in r['parts']]
    sc = C.Counter()
    [sc.update({k: n_}) for r in R for k, n_ in r['screws']]
    if rows:
        with open(OUT / 'slides.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, rows[0], lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        with open(OUT / 'small.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['part', 'quantity'])
            w.writerows(sorted(sc.items()))
    print(
        f'mechanisms {len(P)} planned, {len(R)} built | parts {len(rows)} {dict(C.Counter(r["name"].split("_")[-1] if r["name"].split("_")[-1] in ("housing", "saddle", "strap", "lug") else "slider or keeper" for r in rows))} | kg {sum(r["volume_cm3"] * (7.85 if "steel" in r["material"] else 2.7 if "AW" in r["material"] else 1.27) for r in rows) / 1000:.1f} | plan {t1 - t0:.0f} s, build {time.time() - t1:.0f} s | faults {len(bad)}',
        rc if any(rc) else '',
    )
    [print('  ', *b) for b in bad]
    return bool(bad)


if __name__ == '__main__':
    if '--build' in sys.argv:
        draw(int(sys.argv[2]), int(sys.argv[3]))
    else:
        sys.exit(main())
