"""A real shape for every small holder: the drawn block, a pocket for the real part, the planned screw holes, and an arm when the real part
stands beside the block. Everything is axis-parallel boxes and round holes, checked against the machine in every pose. Writes Holders/holders.csv
and Holders/shapes.json; holdersolid.py turns the shapes into one STEP file each."""

import csv, itertools, json, os, pathlib, re, sys, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
import aim, sight, watches
from brackets import swept, box

H = pathlib.Path(__file__).resolve().parents[1]
nm = lambda s: re.sub(r' wall ?\d', '', s)
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
WALL, FLOOR, ARM = 1.2, 1.5, 4.0
over = lambda a, b, e=0.0: np.all(a[0] + e < b[1]) and np.all(b[0] + e < a[1])
TH = {2.5: 3.0, 3.0: 3.3, 4.0: 4.2, 5.0: 5.0, 6.0: 6.0}  # floor under a sunk screw head


def screws(sc, holes, ids):
    """Screws of the joint plan that touch this block: ('head' or 'thread', entry point on the mating face, axis, direction into the block, M, thread length in the block, head size)."""
    by = C.defaultdict(list)
    out = []
    for h in holes:
        by[h['joint'], h['part'], h['kind']].append(h)
    for s in sc:
        M = float(s['M'])
        k = 'xyz'.index(s['axis'])
        o = [v for i, v in enumerate('xyz') if i != k]
        near = lambda L: next((h for h in L if all(abs(float(h[v]) - float(s[v])) < 0.02 for v in o)), None)
        if s['head_part'] in ids:
            h = near(by[s['joint'], s['thread_part'], 'tapped'])
            if h:
                out.append(
                    (
                        'head',
                        np.array([float(h[v]) for v in 'xyz']),
                        k,
                        -int(float(h['into'])),
                        M,
                        0.0,
                        float(s['head_dia']),
                    )
                )
        elif s['thread_part'] in ids:
            h = near(by[s['joint'], s['head_part'], 'clearance'])
            if h:
                d = int(float(h['into']))
                p = np.array([float(h[v]) for v in 'xyz'])
                p[k] += d * float(h['depth'])
                out.append(
                    (
                        'thread',
                        p,
                        k,
                        d,
                        M,
                        max(3.0, float(s['L']) - float(h['depth']) + float(h['cbore_depth'] or 0)),
                        0.0,
                    )
                )
    return out


def rod(p, k, d, r, a, b):
    lo, hi = p - r, p + r
    lo[k], hi[k] = sorted((p[k] + d * a, p[k] + d * b))
    return lo, hi


def holds(h, S, P, open_):
    """How this screw fits past the pocket: 'thread', 'sunk' (fitted before the real part goes in), 'bore' (reached from outside), or ''."""
    kind, p, k, d, M, pen, hd = h
    if kind == 'thread':
        return 'thread' if not over(rod(p, k, d, M / 2 + 0.8, 0, pen + 0.5), P) else ''
    t = TH.get(M, M)
    top = (S[1][k] - p[k]) if d > 0 else (p[k] - S[0][k])
    if not over(rod(p, k, d, hd / 2 + 0.4, 0, max(t, top)), P):
        return 'bore'
    return 'sunk' if open_ == (k, d) and not over(rod(p, k, d, hd / 2 + 0.4, 0, t), P) else ''


# Catalogue parts that bolt on with their own threads or feet. The made piece is a flat aluminium plate, holes to the maker's drawing.
OWN = {
    ('S-Reference-witness', 'Runner'): 'plate 29 x 16 x 4 mm under the carriage, screws into its own M3 threads',
    ('S-Service-cassette', 'RShoe'): 'plate under the carriage, screws into its own M3 threads',
    ('H-Turning', 'Cross guide'): 'plate under the slide, its own holes',
    ('N01', 'Second lift brake'): 'unit N01_brake_plate: flange, Units/feeds.pdf',
    ('A-Datum-press', 'Driven slide'): 'plate under the slide, its own holes',
    ('N20', 'Level eye'): 'glued flat on the outside of End1 over a 10 mm hole, drilled at assembly',
    ('A-Datum-press', 'Load cell'): 'unit A-Datum-press_cell_seat: housing, plunger and cover, Units/feeds.pdf',
    (
        'S-Utility-witness',
        'Vacuum gauge and flow meter',
    ): 'unit S-Utility-witness_flow: block with both sensors, Units/feeds.pdf',
    ('N12', 'LWorm'): 'plate under the gearbox feet, its own holes',
    ('H-Polymer', 'heater'): 'unit H-Polymer_head: hot block, Units/feeds.pdf',
    ('H-Polymer', 'Shutter hoist motor'): 'unit H-Polymer_Z4: bracket, Units/feeds.pdf',
    ('N17', 'Outer leaf winch'): 'unit N17_Z2: bracket, Units/feeds.pdf',
    ('N17', 'Inner leaf winch'): 'unit N17_Z3: bracket, Units/feeds.pdf',
}
HOT = ('N09', 'H-Polymer')  # places with a heater of supply.py above 80 degrees: PETG would get soft there
# Holders drawn by hand: centre of the part they are drawn for, blocks (low corner, high corner), what they are glued to
HAND = {
    ('E-Metrology', 'face laser'): (
        (1050.5, 2238, 666),
        [
            (1041, 2185, 674, 1060, 2201, 702),
            (1027.5, 2223, 676, 1073.5, 2253, 680),
            (1041, 2199, 676, 1060, 2228, 680),
            (1041, 2198, 660, 1059.5, 2211.5, 680),
        ],
        'stalk60',
    ),
    ('E-Metrology', 'index camera'): (
        (1000, 2290, 668),
        [(986, 2275, 680.2, 1014, 2305, 684), (994, 2233, 680.2, 1012, 2280, 684), (990, 2288, 684, 1010, 2302, 753.8)],
        'boom',
    ),
    ('A-Regrip-cradle', 'Profile camera'): (
        (1000, 2056.5, 694.5),
        [
            (986, 2036, 684, 1014, 2044.3, 856),
            (986, 2036, 848.2, 1014, 2160, 856),
        ],
        'Boom',
    ),
    ('A-Service-holder', 'camera1'): (
        (1032, 2112.5, 677.2),
        [(1020, 2125.2, 648, 1044, 2132.4, 688.7), (1031.5, 2125.2, 680, 1043, 2132.4, 718)],
        'receiver',
    ),
    ('C-Offline-controls', 'Reader'): (
        (1000, 2065.9, 600),
        [(984, 2055, 612.7, 1016, 2077, 616), (984, 2055, 612.7, 1016, 2063, 668), (984, 2055, 656, 1016, 2114.8, 668)],
        'Offset',
    ),
}
WATCH = watches.holders()
for m_, y_, w_ in (
    ('A-Lead-comb', 2260.0, 'comb backplate'),
    ('E-Harness', 2291.5, 'beam'),
):  # grippers: a screwed aluminium angle on the web beside each
    HAND[m_, 'Electric gripper L'] = (
        (904.5, y_, 655),
        [
            (868, y_ - 13, 608, 892.4, y_ + 13, 614),
            (887.4, y_ - 13, 608, 892.4, y_ + 13, 664),
        ],  # 5 mm, the cover of the Y drive ends at 886.65
        w_ + ' web 0',
        True,
    )
    HAND[m_, 'Electric gripper R'] = (
        (1084.5, y_, 655),
        [(1096.6, y_ - 13, 608, 1121, y_ + 13, 614), (1096.6, y_ - 13, 608, 1103, y_ + 13, 664)],
        w_ + ' web 4',
        True,
    )


def carve(S, B, open_, sc):
    """Pocket for body B in block S, open to one side. A side wall thinner than 1.2 mm is left out."""
    lo, hi = B[0] - 0.2, B[1] + 0.2
    k, d = open_
    if d > 0:
        hi[k] = S[1][k] + 1
    else:
        lo[k] = S[0][k] - 1
    for i in range(3):
        if i == k:
            continue
        if lo[i] - S[0][i] < WALL:
            lo[i] = S[0][i] - 1
        if S[1][i] - hi[i] < WALL:
            hi[i] = S[1][i] + 1
    return lo, hi


def inside(S, dims, sc):
    best = None
    sz = S[1] - S[0]
    for d in sorted(set(itertools.permutations(dims))):
        d = np.array(d, float)
        if np.any(d > sz + 0.05):
            continue
        for k in range(3):
            for s in (1, -1):
                for off in itertools.product((0.5, 0, 1, 0.38, 0.62, 0.25, 0.75), repeat=2):
                    o = [i for i in range(3) if i != k]
                    lo = S[0].copy()
                    lo[k] = S[1][k] - d[k] if s > 0 else S[0][k]
                    for i, f in zip(o, off):
                        lo[i] += f * (sz[i] - d[i])
                    B = lo, lo + d
                    fl = sz[k] - d[k]
                    P = carve(S, B, (k, s), sc)
                    walls = sum((P[0][i] > S[0][i]) + (P[1][i] < S[1][i]) for i in o)
                    if fl < FLOOR and walls == 0:
                        continue
                    if fl < FLOOR:
                        continue
                    got = [holds(h, S, P, (k, s)) for h in sc]
                    bad = got.count('')
                    mate = any(h[2] == k and h[3] == -s for h in sc)
                    q = (bad, mate, -min(fl, 6), -walls, sum(abs(f - 0.5) for f in off))
                    if best is None or q < best[0]:
                        best = (q, B, P, (k, s), got, fl, walls)
    return best


def light_way(x, c, B, looks):
    """The room that the light needs from the body B to the target, the seat of the mirror and how the mirror lies."""
    k, f = 'xyz'.index(looks[1]), 1 if looks[0] == '+' else -1
    mi = re.search(r'Mirror at ([-\d.]+) ([-\d.]+) ([-\d.]+)', x['note'])
    if not mi:
        L = (B[0] + B[1]) / 2 - 4.0, (B[0] + B[1]) / 2 + 4.0
        L[0 if f > 0 else 1][k] = B[1 if f > 0 else 0][k]
        L[1 if f > 0 else 0][k] = B[1 if f > 0 else 0][k] + f * 40
        return [L], None, None
    M, E, D = np.array([float(v) for v in mi.groups()]), np.zeros(3), np.zeros(3)
    i = int(np.argmax(np.abs(c - M)))
    E[i], D[k] = np.sign(c[i] - M[i]), f
    out = []
    for j, way, far in ((i, E[i], (B[0] if E[i] > 0 else B[1])[i]), (k, f, M[k] + f * 34)):
        L = M - 4.6, M + 4.6  # as wide as the mirror
        L[0][3 - i - k] -= 2.1
        L[1][3 - i - k] += 2.1
        L[0 if way > 0 else 1][j] = M[j] + way * 4.6
        L[1 if way > 0 else 0][j] = far
        if (L[1] - L[0])[j] > 0:
            out.append(L)
    return out, aim.seat(M, E, D), [[*map(float, v)] for v in (M, E, D)]


def job(a):
    m, q, rows, holes, scr, had, LOAD = a
    out = []
    for x in rows:
        own = [p for p in q['parts'] if nm(p['name']) == x['item']]
        ids = {p['id'] for p in own}
        S = np.min([box(p)[0] for p in own], 0).astype(float), np.max([box(p)[1] for p in own], 0).astype(float)
        sc = screws(scr, holes, ids)
        n = max(1, int(np.ceil(float(x['quantity'] or 1))))
        dims = [float(v) for v in x['body_mm'].split('x')] if x['body_mm'] else None
        r = dict(
            machine=m,
            item=x['item'],
            part_number=x['part_number'],
            holder=x['how'],
            result='',
            size='',
            wall='',
            screws=len(sc),
            fixing='',
            load_N='',
            material='',
        )
        add, cut, slant = [S], [], None
        g = own[0]['group']
        light = float(LOAD.get((m, x['item']), 0) or 0) <= 35  # a glued foot is enough: at least 150 mm2
        own_ = next((v for (a_, b_), v in OWN.items() if a_ == m and x['item'].startswith(b_)), '')
        if own_:
            unit = own_.startswith('unit ')
            r.update(
                result='unit of its own' if unit else 'flat plate, own holes',
                fixing=own_,
                size='x'.join(f'{v:.0f}' for v in S[1] - S[0]),
            )
            out.append((r, None))
            continue
        if dims is None:
            r['result'] = 'part size not published'
            out.append((r, None))
            continue
        if m == 'A-Service-holder' and x['item'].startswith(
            'spring lock'
        ):  # drawn by hand: back wall 4.1 mm further back, so that the free length and the stroke of the spring fit
            a_, b_ = S
            bk = a_[1] - 4.1
            add = [
                (np.array([a_[0], bk, a_[2]]), np.array([b_[0], a_[1] - 1.55, b_[2]])),
                (np.array([a_[0], bk, a_[2]]), np.array([b_[0], b_[1], a_[2] + 3.8])),
                (np.array([a_[0], bk, b_[2] - 3.8]), b_.copy()),
            ]
            c_ = (a_ + b_) / 2
            r.update(result='spring body', fixing='thread 1', size='x'.join(f'{v:.0f}' for v in b_ - add[0][0]))
            out.append(
                (
                    r,
                    dict(
                        add=[[*map(float, u), *map(float, v)] for u, v in add],
                        cut=[],
                        holes=[
                            ['thread', *map(float, h[1]), h[2], h[3], h[4], h[5], h[6], TH.get(h[4], h[4])] for h in sc
                        ],
                        body=[
                            float(c_[0] - 3.05),
                            float(a_[1] - 1.55),
                            float(c_[2] - 3.05),
                            float(c_[0] + 3.05),
                            float(a_[1] + 13.5),
                            float(c_[2] + 3.05),
                        ],
                    ),
                )
            )
            continue
        if not x['centre']:
            if n > 1:
                dims = pack(dims, n, S[1] - S[0])
            b = inside(S, dims, sc) if dims else None
            if b is None or b[0][0]:  # no room for floor or screws inside the drawn block: thicken it
                b0 = b
                b = (
                    grow(S, dims or [float(v) for v in x['body_mm'].split('x')], sc, q, own, g, had)
                    or (b0 and light and (*b0, S))
                    or (light and grow(S, dims or [float(v) for v in x['body_mm'].split('x')], [], q, own, g, had))
                    or None
                )
                if b is None and light and dims:  # keep the part where it was drawn and glue it to what is next to it
                    ob = np.array(
                        [v for p in q['parts'] if p['id'] not in ids for v in swept(q, p, g)]
                        + [v for p in had for v in swept(q, p, g)],
                        float,
                    )
                    c = (S[0] + S[1]) / 2
                    for d in sorted(set(itertools.permutations(dims))):
                        d = np.array(d, float)
                        if np.any(d > S[1] - S[0] + 0.05):
                            continue
                        z = pad((c - d / 2, c + d / 2), q, own, g, ob, '')
                        if z and z[1] is None:
                            r['result'] = 'taped on'
                            r['fixing'] = f'1 mm mounting tape to {z[2]}'
                            out.append((r, None))
                            break
                        if z:
                            r['result'] = 'glued pad'
                            r['fixing'] = f'glued to {z[2]}'
                            out.append(
                                (
                                    r,
                                    dict(
                                        add=[[*map(float, z[1][0]), *map(float, z[1][1])]],
                                        cut=[],
                                        holes=[],
                                        body=[*map(float, c - d / 2), *map(float, c + d / 2)],
                                    ),
                                )
                            )
                            break
                    if r['result']:
                        continue
                if b is None:
                    r['result'] = 'NEEDS A HAND DESIGN'
                    out.append((r, None))
                    continue
                S = b[7]
                add = [S]
            cut = [b[2]]
            r['result'] = 'pocket block'
            got = [holds(h, S, b[2], b[3]) or 'bond' for h in sc]
            B = b[1]
        else:
            c, s = np.array([float(v) for v in x['centre'].split()]), np.array([float(v) for v in x['box'].split('x')])
            B = c - s / 2, c + s / 2
            gone = set(ids)
            if x['part_number'][:3] == 'IMX':  # what was drawn for its lens goes too, but not the other cameras
                cams = {
                    p['id']
                    for p in q['parts']
                    if any(nm(p['name']) == r_['camera'] for r_ in sight.table() if r_['machine'] == m)
                }
                gone |= sight.own(q, m, x['item']) - cams
            ob = np.array(
                [v for p in q['parts'] if p['id'] not in gone for v in swept(q, p, g)]
                + [v for p in had if tuple(p['centre']) != tuple(c) for v in swept(q, p, g)],
                float,
            )
            looks = x['looks'].split('|')[0] if x['looks'] else ''
            way, seat, slant = light_way(x, c, B, looks) if x['looks'] else ([], None, None)
            round_ = np.concatenate([ob, np.array(way, float).reshape(-1, 2, 3)])  # an arm keeps out of the light
            eye = WATCH.get((m, x['item']))
            a_ = (
                None
                if (m, x['item']) in HAND or eye
                else arm(S, B, round_, looks, sc)
                or (light and (arm(S, B, round_, looks, sc, True) or arm(S, B, round_, looks, sc, True, 2.0)))
            )
            if eye:
                # the eyes of the monitoring duties: foot with the screws of the plan, arm from inputs/watches.csv, checked like the others
                a_ = [(np.array(u, float), np.array(v, float)) for u, v in eye[0]]
                got = [holds(h, S, (B[0] - 0.2, B[1] + 0.2), None) for h in sc]
                if '' in got or any(np.any(np.all((u + 0.3 < ob[:, 1]) & (v - 0.3 > ob[:, 0]), 1)) for u, v in a_):
                    r['fixing'] = 'the arm in inputs/watches.csv hits something, or a screw of the foot is covered'
                    a_ = None
                else:
                    a_ = [S, *a_], got
            if not a_ and not eye and (m, x['item']) not in HAND and light and (z := pad(B, q, own, g, ob, looks)):
                if z[1] is None:
                    r['result'] = 'taped on'
                    r['fixing'] = f'1 mm mounting tape to {z[2]}'
                    out.append((r, None))
                    continue
                a_ = [z[1]], ['bond']
                x['_on'] = z[2]
            if (
                not a_ and (h_ := HAND.get((m, x['item']))) and np.all(abs(c - h_[0]) < 1)
            ):  # drawn by hand, checked like the others
                a_ = [(np.array(v[:3], float), np.array(v[3:], float)) for v in h_[1]], ['bond']
                if any(np.any(np.all((l_ + 0.3 < ob[:, 1]) & (u_ - 0.3 > ob[:, 0]), 1)) for l_, u_ in a_[0]):
                    r['fixing'] = 'the hand drawing hits something'
                    a_ = None
                else:
                    x['_on'] = h_[2]
            if not a_:
                r['result'] = 'NEEDS A HAND DESIGN'
                out.append((r, None))
                continue
            add, got = a_
            cut = [(B[0] - 0.2, B[1] + 0.2)]
            r['result'] = 'block with arm'
            if x['looks']:  # nothing of the holder may stand in the line of sight
                cut += way
                if seat:
                    hit = np.all((seat[0] + 0.5 < ob[:, 1]) & (seat[1] - 0.5 > ob[:, 0]), 1)
                    joined, links = any(over(a, seat, 1.0) for a in add), []  # the seat must hang on the holder
                    for a in () if joined else add:
                        gap = np.maximum(a[0] - seat[1], seat[0] - a[1])
                        far = [i for i in range(3) if gap[i] > -1.0]
                        if len(far) != 1:
                            continue
                        i = far[0]
                        n = np.maximum(seat[0], a[0]), np.minimum(seat[1], a[1])
                        n[0][i], n[1][i] = seat[0][i], seat[1][i]  # no wider than the block it hangs on
                        if min(n[1] - n[0]) < 5:
                            continue
                        if a[0][i] > seat[1][i]:
                            n[1][i] = a[0][i] + 2
                        else:
                            n[0][i] = a[1][i] - 2
                        if not np.any(np.all((n[0] + 0.5 < ob[:, 1]) & (n[1] - 0.5 > ob[:, 0]), 1)):
                            links.append((gap[i], n))
                    add.append(seat)
                    if links:
                        add.append(min(links, key=lambda v: v[0])[1])
                    if np.any(hit) or not joined and not links:
                        r['result'] = 'NEEDS A HAND DESIGN'
                        r['fixing'] = (
                            f'the mirror hits {ob[hit][0].round(1).tolist()}'
                            if np.any(hit)
                            else 'mirror seat not joined'
                        )
                if eye:
                    sc, got = (
                        sc + [('thread', np.array(p), a, d, 2.0, 4.5, 0.0) for p, a, d in eye[1]],
                        got + ['thread'] * 2,
                    )
        r['fixing'] = (
            r['fixing'] if r['result'][:5] == 'NEEDS' else ' '.join(f'{k} {v}' for k, v in C.Counter(got).items())
        ) or 'bonded or clamped with its part'
        if '_on' in x:
            r['result'] = 'glued pad'
            r['fixing'] = f"glued to {x['_on']}"
        if len(HAND.get((m, x['item']), ())) > 3:
            r['result'] = 'screwed angle'
            r['material'] = 'aluminium 6082'
            r['fixing'] = (
                f"2 M4 x 12 into {x['_on']}, 2 screws into the threads in the side of the gripper: take their places from the gripper"
            )
        r['size'] = r['size']
        lo = np.min([v[0] for v in add], 0)
        hi = np.max([v[1] for v in add], 0)
        r['size'] = 'x'.join(f'{v:.0f}' for v in hi - lo)
        out.append(
            (
                r,
                dict(
                    **(dict(slant=slant) if slant else {}),
                    add=[[*map(float, v[0]), *map(float, v[1])] for v in add],
                    cut=[[*map(float, v[0]), *map(float, v[1])] for v in cut],
                    holes=[
                        [v, *map(float, h[1]), h[2], h[3], h[4], h[5], h[6], TH.get(h[4], h[4])]
                        for v, h in zip(got, sc)
                    ],
                    body=[*map(float, B[0]), *map(float, B[1])],
                ),
            )
        )
    return out


def pack(d, n, s):
    b = None
    for o in itertools.permutations(d):
        for c in itertools.product(range(1, n + 1), repeat=3):
            if c[0] * c[1] * c[2] >= n:
                v = [a * k for a, k in zip(o, c)]
                if all(x <= y + 0.05 for x, y in zip(v, s)) and (
                    b is None or (np.prod(v), max(v)) < (np.prod(b), max(b))
                ):
                    b = v
    return b


def grow(S, dims, sc, q, own, g, had):
    """The same pocket in a block up to 14 mm larger on one or two sides, where that is clear in every pose."""
    ids = {p['id'] for p in own}
    ob = np.array(
        [v for p in q['parts'] if p['id'] not in ids for v in swept(q, p, g)]
        + [v for p in had for v in swept(q, p, g)],
        float,
    )
    best = None
    face = [(k, d) for k in range(3) for d in (1, -1)]
    for t in (2, 4, 6, 9, 14):
        for sides in (
            [(f,) for f in face] + list(itertools.combinations(face, 2)) + list(itertools.combinations(face, 3))
        ):
            G = S[0].copy(), S[1].copy()
            for k, d in sides:
                G[1 if d > 0 else 0][k] += d * t
            if np.any(
                np.all((G[0] + 0.5 < ob[:, 1]) & (G[1] - 0.5 > ob[:, 0]), 1)
                & ~np.all((S[0] + 0.5 < ob[:, 1]) & (S[1] - 0.5 > ob[:, 0]), 1)
            ):
                continue
            b = inside(G, dims, sc)
            if b and not b[0][0] and (best is None or b[0] < best[0]):
                best = (*b, G)
        if best:
            return best


def slabs(S, B):
    """What is left of the block round the real part, as slabs of 1.5 mm or more."""
    if not over(S, B):
        return [S]
    out = []
    for k in range(3):
        for d in (1, -1):
            b = S[0].copy(), S[1].copy()
            b[0 if d > 0 else 1][k] = (B[1][k] + 0.2) if d > 0 else (B[0][k] - 0.2)
            if b[1][k] - b[0][k] >= 1.5:
                out.append(b)
    return out


def arm(S, B, ob, looks, sc, bond=False, ARM=ARM):
    """The arm starts from the slab that carries the screws or the glued foot."""
    on = lambda b: sum(bool(np.all(h[1] >= b[0] - 0.3) and np.all(h[1] <= b[1] + 0.3)) for h in sc)
    L = slabs(S, B)
    L.sort(key=lambda b: (-on(b), -np.prod(b[1] - b[0])))
    for b in L:
        if sc and not on(b):
            continue
        v = arm1(b, B, ob, looks, sc, bond, ARM, S)
        if v:
            keep = [b] + [c for c in L if c is not b and np.all(np.minimum(b[1], c[1]) - np.maximum(b[0], c[0]) > 1.0)]
            return keep + v[0][1:], v[1]
    if (
        bond and not L or bond and not any(on(b) for b in L)
    ):  # the real part takes the whole block: a plate glued to the machine carries it
        for k in range(3):
            for d in (1, -1):
                if looks and 'xyz'.index(looks[1]) == k and (1 if looks[0] == '+' else -1) == d:
                    continue
                P = np.maximum(B[0], S[0] - 2.0), np.minimum(B[1], S[1] + 2.0)
                P = P[0].copy(), P[1].copy()
                P[0][k], P[1][k] = (B[1][k], B[1][k] + 2.5) if d > 0 else (B[0][k] - 2.5, B[0][k])
                if sc and not any(h[2] == k and abs(h[1][k] - (P[1][k] if d > 0 else P[0][k])) < 3.5 for h in sc):
                    continue
                if min(P[1][i] - P[0][i] for i in range(3) if i != k) < 5:
                    continue  # the part stands away from the block
                t = np.prod([P[1][i] - P[0][i] for i in range(3) if i != k])
                if t >= 150 and not np.any(np.all((P[0] + 0.5 < ob[:, 1]) & (P[1] - 0.5 > ob[:, 0]), 1)):
                    return [P], ['bond'] * max(1, len(sc))


def pad(B, q, own, g, ob, looks):
    """Last way for a light part: fill the gap between the real part and the nearest face of a machine part that moves with it, and glue that pad on."""
    best = None
    ids = {p['id'] for p in own}
    for p in q['parts']:
        if (
            p['group'] != g
            or p['payload']
            or p['id'] in ids
            or p['material'] in ('rubber', 'glass', 'pcb')
            or p['material'] == 'bought'
            and not re.search('drive|servo|rail|manifold', p['name'], re.I)
        ):
            continue
        T = [np.array(v, float) for v in box(p)]
        for k in range(3):
            for d in (1, -1):
                if looks and 'xyz'.index(looks[1]) == k and (1 if looks[0] == '+' else -1) == d:
                    continue
                o = [i for i in range(3) if i != k]
                for m in (6.0, 0.0):  # with a 6 mm rim round the part if there is room
                    lo, hi = np.maximum(B[0] - m, T[0]), np.minimum(B[1] + m, T[1])
                    a, b = (B[1][k], T[0][k]) if d > 0 else (T[1][k], B[0][k])
                    if (
                        not -0.6 <= b - a <= 70
                        or 1.2 < b - a < 2
                        or any(hi[i] - lo[i] < 6 for i in o)
                        or np.prod([hi[i] - lo[i] for i in o]) < 150
                    ):
                        continue
                    if min(np.minimum(hi, B[1])[i] - np.maximum(lo, B[0])[i] for i in o) < 5:
                        continue
                    if b - a <= 1.2:
                        best = min([v for v in (best, (0.0, None, nm(p['name']))) if v], key=lambda v: v[0])
                        continue  # it already touches: tape
                    lo[k], hi[k] = a, b
                    if np.any(np.all((lo + 0.5 < ob[:, 1]) & (hi - 0.5 > ob[:, 0]), 1)):
                        continue
                    if best is None or b - a < best[0]:
                        best = (b - a, (lo, hi), nm(p['name']))
    return best


def arm1(S, B, ob, looks, sc, bond, ARM, S0):
    """Plate against one face of the body, joined to the drawn block directly or by one or two straight bars."""
    pock = B[0] - 0.2, B[1] + 0.2
    got = [holds(h, S0, pock, None) for h in sc]
    if '' in got and not bond:
        return None
    got = [v or 'bond' for v in got]
    free = lambda b: not np.any(np.all((b[0] + 0.5 < ob[:, 1]) & (b[1] - 0.5 > ob[:, 0]), 1))
    vol = lambda b: float(np.prod(b[1] - b[0]))
    best = None
    for (u, v_), k, d in itertools.product(
        ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)), range(3), (1, -1)
    ):  # whole face first, then half or a quarter of it
        if best is not None and (u or v_):
            break
        if True:
            if looks and 'xyz'.index(looks[1]) == k and (1 if looks[0] == '+' else -1) == d:
                continue
            P = B[0].copy(), B[1].copy()
            for i_, h_ in zip([i for i in range(3) if i != k], (u, v_)):
                if h_:
                    P[0 if h_ > 0 else 1][i_] = (B[0][i_] + B[1][i_]) / 2
            if d > 0:
                P[0][k], P[1][k] = B[1][k], B[1][k] + ARM
            else:
                P[0][k], P[1][k] = B[0][k] - ARM, B[0][k]
            if not free(P):
                continue
            if (
                np.all(P[0] < S[1] - 1.5)
                and np.all(S[0] < P[1] - 1.5)
                or sum((np.minimum(P[1], S[1]) - np.maximum(P[0], S[0])) > 3.9) >= 2
                and np.all(np.minimum(P[1], S[1]) - np.maximum(P[0], S[0]) > -0.01)
            ):
                c = [S, P]
                s = vol(P)
            else:
                c = None
                s = 1e18
                for o, W in itertools.product(
                    itertools.permutations(range(3)), (12.0, 8.0, 5.0)
                ):  # walk from the plate to the block one axis at a time
                    at = P[0].copy(), P[1].copy()
                    w = [min(W, P[1][i] - P[0][i]) for i in range(3)]
                    mid = (np.maximum(P[0], np.minimum(P[1] - w, S[0])), None)
                    a0 = np.clip(S[0], P[0], P[1] - w)
                    cur = a0, a0 + w
                    bars = []
                    ok = True
                    for i in o:
                        need = (
                            S[0][i] + 2 - cur[1][i]
                            if cur[1][i] < S[0][i] + 2
                            else S[1][i] - 2 - cur[0][i] if cur[0][i] > S[1][i] - 2 else 0.0
                        )
                        if abs(need) < 1e-6:
                            continue
                        n = cur[0].copy(), cur[1].copy()
                        n[1 if need > 0 else 0][i] += need
                        bars.append(n)
                        if not free(n):
                            ok = False
                            break
                        cur = (
                            (n[1] - (cur[1] - cur[0]), n[1].copy())
                            if need > 0
                            else (n[0].copy(), n[0] + (cur[1] - cur[0]))
                        )
                    if ok and len(bars) <= 3 and not any(over(b, B, 0.3) for b in bars):
                        v = vol(P) + sum(map(vol, bars)) * (1 + sum(over(b, B, 0.5) for b in bars))
                        if v < s:
                            s, c = v, [S, P, *bars]
            if c is not None and (best is None or s < best[0]):
                best = (s, c)
    return (best[1], got) if best else None


def jobs():
    """For every machine: its study, its items, its holes and screws and what stands round them."""
    g = json.loads((H / 'data/source.json').read_text())
    R = C.defaultdict(list)
    ms = rd(H / 'data/motor_space.csv')
    allr = rd(H / 'Parts/choice.csv')
    for x in allr:
        if int(x['made_pieces'] or 0) and x['how'] in ('in', 'beside') and not x['item'].startswith('Vision computer'):
            R[x['machine']].append(x)
    todo = []
    import bodies

    BOD = bodies.load(motors=False)
    for m, L in R.items():
        gr = lambda it: next(p['group'] for p in g[m]['parts'] if nm(p['name']) == it)
        had = (
            [
                dict(
                    centre=[float(k) for k in v['centre'].split()],
                    size=[float(k) for k in v['box'].split('x')],
                    group=v.get('group') or gr(v['item'].split(' + ')[0]),
                    id='',
                )
                for v in ms
                if v['machine'] == m and v['box']
            ]
            + BOD.get(m, [])
            + [
                dict(
                    centre=[float(k) for k in v['centre'].split()],
                    size=[float(k) for k in v['box'].split('x')],
                    group=gr(v['note'].split('Fixed to ')[1] if 'Fixed to ' in v['note'] else v['item']),
                    id='',
                )
                for v in allr
                if v['machine'] == m and v['centre']
            ]
        )
        todo.append(
            (
                m,
                g[m],
                L,
                rd(H / 'Machines' / m / 'holes.csv')
                + rd(H / f'data/drawn_holes/{m}.csv'),  # also the patterns of drawn drives: a bracket may take one over
                rd(H / 'Machines' / m / 'screws.csv'),
                had,
                {(m, y['name']): y['mount_load_N'] for y in rd(H / 'Machines' / m / 'purchased.csv')},
            )
        )
    return todo, R


def numbers(places, path=H / 'inputs/holder_numbers.csv'):
    """(machine, item) -> number. A holder keeps its number for good, a new one gets the next, and the number of one that is gone is never used again:
    sheets, programs and the lists of our own sensors name it."""
    with open(path, newline='', encoding='utf-8') as f:
        no = {(r['machine'], r['item']): r['no'] for r in csv.DictReader(f)}
    new = [p for p in places if p not in no]
    top = max(int(n[1:]) for n in no.values())
    no.update({p: f'H{top + i:03d}' for i, p in enumerate(new, 1)})
    if new:
        with open(path, 'a', newline='', encoding='utf-8') as f:
            csv.writer(f, lineterminator='\n').writerows((no[p], *p) for p in new)
    return no


def main():
    todo, R = jobs()
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 8))) as ex:
        out = [v for r in ex.map(job, sorted(todo, key=lambda j: -len(j[2]))) for v in r]
    out = [(r, s) for r, s in out]
    load = {(m, y['name']): y for m in R for y in rd(H / 'Machines' / m / 'purchased.csv')}
    qty = {(x['machine'], x['item']): x for v in R.values() for x in v}
    for r, s in out:
        x = qty[r['machine'], r['item']]
        r['load_N'] = load.get((r['machine'], r['item']), {}).get('mount_load_N', '')
        r['quantity'] = 32 if r['machine'] == 'N02' else 1
        r['material'] = (
            'see the unit'
            if r['result'] == 'unit of its own'
            else (
                'aluminium 6082, milled'
                if float(r['load_N'] or 0) > 45
                or r['result'] == 'screwed angle'
                or r['result'][:4] == 'flat'
                or x['type'] in ('M10', 'M14', 'L1', 'L2', 'L3', 'L4', 'H20')
                else 'none, nothing to make' if not s else 'ASA, printed' if r['machine'] in HOT else 'PETG, printed'
            )
        )
    D = H / 'Holders'
    D.mkdir(exist_ok=True)
    out.sort(key=lambda v: (v[0]['machine'], v[0]['item']))
    shapes = {}
    number = numbers([(r['machine'], r['item']) for r, _ in out])
    for r, s in out:
        r['no'] = number[r['machine'], r['item']]
        shapes.update({r['no']: s} if s else {})
    with open(D / 'holders.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, ['no', *[k for k in out[0][0] if k != 'no']], lineterminator='\n')
        w.writeheader()
        w.writerows(r for r, _ in out)
    for (
        r,
        *_,
    ) in (
        out
    ):  # the made probe foot (Units/E-Linear_foot) has two M3 screws beside its bore, not the one M4 of the study
        if (r['machine'], r['item']) == ('E-Linear', 'optical gap and Hall head') and r['no'] in shapes:
            s_ = shapes[r['no']]
            keep = [h for h in s_['holes'] if h[4] != 0]
            s_['holes'] = keep + [['thread', 917.0, y, 645.0, 0, -1, 3.0, 8.0, 0.0, 9.0] for y in (2267.5, 2278.5)]
    t = json.dumps(shapes)
    f = D / 'shapes.json'
    if not f.exists() or f.read_text() != t:
        f.write_text(t)  # other checks read it at the same time
    return [r for r, _ in out]


if __name__ == '__main__':
    import time

    t = time.time()
    o = main()
    print(C.Counter(r['result'] for r in o), C.Counter(r['fixing'][:9] for r in o), round(time.time() - t, 1), 's')
    [
        print('  ', r['machine'], '|', r['item'], r['part_number'], r['holder'], r['load_N'], r['result'], r['fixing'])
        for r in o
        if r['result'][:5] in ('NEEDS', 'part ') or 'bond ' in r['fixing']
    ]
