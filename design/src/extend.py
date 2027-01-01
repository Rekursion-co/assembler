"""Joints the bracket planner could not finish: too little face for screws, or too weak a grip. Adds one or two boxes to the bracket (or makes a new small angle piece) so that
both sides get a proper face, and proves it with fixings.py (screws or glue, load and moment) and stagecheck.py (nothing touches over the whole motion). Runs after joins.py, before the solids are built.
The result is kept in Stages/extensions.json by axis, item, role and group, and is tried first the next time. Exit code 1 if a joint stays open.
"""

import csv, functools, itertools, json, pathlib, sys, time, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
import types, bodies, fixings as X, stagecheck


class Serial:  # one machine at a time: a pool inside every worker only costs start-up time
    def __init__(s, *a):
        pass

    def __enter__(s):
        return s

    def __exit__(s, *a):
        pass

    def map(s, f, L, **k):
        return map(f, L)


stagecheck.sweep.cf = types.SimpleNamespace(ProcessPoolExecutor=Serial)
H = pathlib.Path(__file__).resolve().parents[1]
S = H / 'Stages'
LOAD, BODY = functools.cache(X.load), functools.cache(bodies.load)
key = lambda r: (r['axis'], r['item'], r['role'], r['group'])
# places found by hand where the search finds none, tried first and proven the same way: key: boxes
LIMIT = next(
    (float(a[8:]) for a in sys.argv if a[:8] == '--limit='), 70.0
)  # seconds of the processor for one joint: a busy computer must not leave a joint open
HAND = {
    ('E-Distribution/Z2', 'Braked guided ram', 'motor', 'reach'): [
        [[1028.15, 2131, 704, 1036.15, 2163, 746]],
        [[1028.15, 2133, 712, 1036.15, 2163, 746]],
        [[1028.15, 2133, 720, 1036.15, 2175, 746]],
    ],
    ('H-Finishing/Y2', 'Servo way1', 'carriage', 'Y'): [
        [[1087, 2480, 685, 1137, 2558, 693], [1125, 2480, 685, 1137, 2498, 720], [1125, 2540, 685, 1137, 2558, 720]],
        [[1087, 2480, 685, 1137, 2558, 693], [1127, 2478, 685, 1137, 2499, 720], [1127, 2539, 685, 1137, 2560, 720]],
        [[1087, 2470, 685, 1137, 2568, 693], [1121, 2470, 685, 1137, 2496, 720], [1121, 2542, 685, 1137, 2568, 720]],
    ],
    ('C-Forge-verification/Y2', 'Y servo -145', 'carriage', 'Y'): [[[885, 2225.6, 511, 895, 2254.5, 535]]],
    ('H-Mill-drill/Z4', 'Braked servo Z', 'carriage', 'quill'): [
        [[972, 2412, 645, 1012, 2420, 746], [965, 2412, 700, 1020, 2420, 746]],
        [[972, 2412, 645, 1012, 2420, 746], [965, 2412, 700, 1036, 2420, 746]],
    ],
    ('N07/Z8', 'shear drive', 'unit', 'fixed'): [
        [
            [846.5, 2363.9, 468, 852.35, 2423.9, 650],
            [843.5, 2363.9, 468, 852.35, 2386.5, 555],
            [838, 2363.9, 605, 852.35, 2423.9, 650],
            [838, 2400, 561.5, 852.35, 2423.9, 650],
            [846.5, 2423.9, 468, 876, 2446, 575],
            [846.5, 2423.9, 468, 878, 2466, 482],
        ]
    ],  # a plate behind the unit with a rib beside it, on the bed. The wire passes above the rib. The plate is thicker where the threads are, the motor of the feeder leaves 6 mm between them
    ('L-Issue-rack/X1', 'X motor guide-185', 'carriage', 'rack'): [[[919, 2130, 524.2, 967, 2185, 532.2]]],
    ('H-Polymer/Y2', 'transfer drive-1', 'carriage', 'mid'): [[[867.5, 2318, 664, 875.5, 2411.5, 678]]],
    ('H-Polymer/Y2', 'transfer drive1', 'carriage', 'mid'): [[[1124.5, 2318, 664, 1132.5, 2411.5, 678]]],
    ('N09/Z3', 'Servo wedge liftL', 'carriage', 'lift'): [[[897, 2619, 492, 905, 2647, 563]]],
    ('N14/Y2', '-408 linear motor', 'carriage', 'Y'): [
        [[559, 2520, 775, 591, 2620, 783], [559, 2562, 775, 608, 2570, 851], [559, 2562, 783, 591, 2611, 796]]
    ],
    ('N14/Y2', '408 linear motor', 'carriage', 'Y'): [
        [[1372, 2532, 773, 1402, 2608, 781]],  # J393 with the motor ends at x 1372
        [[1372, 2528, 773, 1402, 2612, 781]],
    ],
    ('N16/Z6', 'Lift stage R', 'carriage', 'lift'): [
        [
            [1115, 2296.2, 511, 1127, 2306.2, 524.5],
            [1120.6, 2296.2, 524, 1127, 2306.2, 554],
            [1115, 2266.2, 511, 1127, 2276.2, 524.5],
            [1120.6, 2266.2, 524, 1127, 2276.2, 554],
            [1115, 2266.2, 511, 1119.8, 2306.2, 524.5],
        ]
    ],  # ears on both sides of the carriage, see PROVEN in fixings.py
    ('N16/Z6', 'Lift stage L', 'carriage', 'lift'): [
        [
            [878.9, 2276.2, 514.5, 885, 2296.2, 525],
            [873, 2296.2, 511, 885, 2306.2, 524.5],
            [873, 2296.2, 524, 878.9, 2306.2, 554],
            [873, 2266.2, 511, 885, 2276.2, 524.5],
            [873, 2266.2, 524, 878.9, 2276.2, 554],
            [879, 2266.2, 511, 885, 2306.2, 524.5],
        ]
    ],  # the same on the other side
    ('N07/Z8', 'shear drive', 'carriage', 'cut'): [
        [
            [903, 2423, 554, 905, 2444, 558],
            [901.5, 2414.4, 537.5, 909.5, 2444.4, 554],
            [896.85, 2364.9, 545, 904.85, 2416, 590],
        ]
    ],  # ledge under the blade, a foot of 8 x 16.5 mm that takes the force straight to the carriage, and a plate over all four threads of the carriage
    ('H-Mill-drill/X2', 'Clamp drive', 'rail', 'table'): [
        [[1113, 2207, 560, 1154, 2215, 580], [1124, 2190, 550, 1133, 2223, 560]],
        [[1113, 2207, 560, 1154, 2215, 580], [1123, 2198, 550, 1133, 2223, 560], [1133, 2207, 560, 1154, 2215, 580]],
        [[1113, 2209, 560, 1154, 2215, 580], [1113, 2189, 560, 1133, 2215, 568]],
    ],
    ('N18/Z2', 'Lift drive inner', 'carriage', 'inner'): [
        [[1777.5, 2222.85, 695, 1823.5, 2228.85, 759], [1700, 2224, 797, 1797, 2232, 828]]
    ],
    ('N18/Z3', 'Lift drive outer', 'carriage', 'outer'): [
        [[1777.5, 2822.85, 695, 1823.5, 2828.85, 759], [1700, 2824, 797, 1797, 2832, 828]]
    ],
    ('N14/X1', 'X motor', 'unit', 'X'): [
        [
            [965, 2468, 806.5, 973, 2541, 838.5],
            [922, 2524, 739.5, 949.5, 2566, 747.5],
            [922, 2552.5, 739.5, 1006, 2566, 747.5],
        ]
    ],
    ('H-Stock-saw/Z5', 'Z screw column', 'unit', 'fixed'): [
        [[672, 2096, 675, 680, 2144, 704], [640, 2104, 476, 656, 2136, 640]]
    ],
    ('H-Finishing/Z3', 'Braked plunge', 'carriage', 'Z'): [[[990, 2144.5, 601.2, 1010, 2164, 608]]],
    ('A-Regrip-cradle/Y4', 'Y belt servo', 'carriage', 'slide'): [[[1160, 2391, 779, 1168, 2436, 838]]],
    ('H-Stock-saw/Y2', 'Lock screw-177', 'carriage', 'jaw'): [[[882.5, 2060, 622, 888.5, 2073.5, 651]]],
}
# bending of brackets whose extra piece takes the force past the arm that joins.py had worked out. 500 N, 28 mm out, steel 8 x 16.5 mm: F L3 / 3 E I = 0.006 mm, and as much again for the ledge and the plate
BEND = {('N07/Z8', 'shear drive', 'carriage', 'cut'): 0.012}


# joints that need another body than the nearest one: key: (name, its key)
OTHER = {
    ('N16/Z6', 'Lift stage L', 'carriage', 'lift'): ('Lift plate body 1', ('p', 'A3a')),
    ('N07/Z8', 'shear drive', 'unit', 'fixed'): ('bed', ('p', '1')),
}  # the plate under the rail of the fork is 8 mm high, too low for the four holes of the carriage
# joints that nothing needs, because the same end is already held with a safety above 5: axis, item, body, to, joint: what holds it
SPARE = {
    ('H-Finishing/X1', 'X screw stage', 'rail', 'Beam-1', 'bolts straight on'): 'the bracket on the same beam',
    ('N01/X2', 'jaw drive-1', 'rail', 'guided catch-1', 'new holes'): 'two screws straight into the end of the plate',
}


# a box that joins.py does not know of, and the plain holes in it: axis, item, body -> box, holes as kind, place on the face, axis, direction out of the metal, diameter, depth
FIXED = {
    # the motor plate is one piece with the bracket beside it. joins.py left 5 mm between them, and nothing tests the metal there. This makes it 21 mm wide, 1 mm clear of the filament tube
    ('H-Polymer/X1', 'X stage', 'motor'): ([957.5, 2219.5, 847.5, 978.85, 2230.5, 856.5], []),
    # guide for the filament tube right above the barrel (F241). It keeps the tube upright, or it leans against the motor plate: filamentway.py
    ('H-Polymer/X1', 'X stage', 'rack'): ([992.0, 2228.0, 807.0, 1018.0, 2250.0, 831.0], [['tube', 1000.0, 2240.0, 831.0, 2, 1, 5.0, 24.0, 0.0, 0.0]]),
}  # fmt: skip


def pins(AD, SH):
    """The two idlers of a belt loop fill their whole room: no screw passes beside them. Each one turns on a 5 mm pin in its bracket. Puts the hole there, and metal round it where there is too little."""
    ST = json.loads((H / 'data/stages.json').read_text())
    for r in ST:
        blocks = [s for s in r['_solids'] if s['role'] == 'pulley block']
        mine = [a for a in AD if (a['axis'], a['item'], a['role']) == (r['axis'], r['item'], 'pulley block')]
        done = set()
        for s in blocks:
            lo, hi = np.array(s['lo']), np.array(s['hi'])
            w = int(np.argmin(hi - lo))
            box = np.array([lo, hi])
            touch = []
            for a in mine:
                if a['no'] in SH and a['no'] not in done:
                    for b in SH[a['no']]['add']:
                        b = np.array([b[:3], b[3:]], float)
                        for d in (1, -1):
                            if abs((hi if d > 0 else lo)[w] - (b[0] if d > 0 else b[1])[w]) < 0.06:
                                size = np.minimum(b[1], hi) - np.maximum(b[0], lo)
                                size[w] = 1
                                if size.min() > 0:
                                    touch.append((float(np.prod(size)), a['no'], d))
            if not touch:
                continue
            _, no, d = max(touch)
            done.add(no)
            q = SH[no]
            p = (lo + hi) / 2
            p[w] = (hi if d > 0 else lo)[w]
            boxes_ = lambda: [np.array([b[:3], b[3:]], float) for b in q['add']]
            full = lambda t_: all(
                X.solid(c, boxes_()) for t in (0.5, t_) for c in X.ring(p + d * t * np.eye(3)[w], w, 4.4)
            )
            if not full(8.0):
                rest = [
                    np.array([v['lo'], v['hi']], float)
                    for o in ST
                    if o['machine'] == r['machine']
                    for v in o['_solids']
                    if v['role'] != 'belt loop'
                ] + [
                    np.array([b[:3], b[3:]], float)
                    for a in AD
                    if a['machine'] == r['machine'] and a['no'] in SH and a['no'] != no
                    for b in SH[a['no']]['add']
                ]
                for half, high in ((7.0, 10.0), (7.0, 8.5), (6.0, 10.0), (6.0, 8.5), (5.0, 8.5)):
                    b = np.array([p - half, p + half])
                    b[:, w] = sorted((p[w], p[w] + high * d))
                    if not any((np.minimum(b[1], c[1]) - np.maximum(b[0], c[0])).min() > 0.05 for c in rest):
                        break
                q['add'].append([round(float(v), 2) for v in b.ravel()])
            deep = X.run(p, w, d, boxes_())
            q['holes'] = [h for h in q['holes'] if h[0] != 'pin']
            q['holes'].append(
                ['pin', *(round(float(v), 2) for v in p), w, d, 5.0, float(deep if deep < 13.5 else 12), 0.0, 0.0]
            )
    return SH


TRIM = {
    # two plates beside each other on the crosshead of N01 that ran into each other by 11 mm
    ('N01/X3', 'jaw drive1', 'fixed block'): (
        [1084.0, 2259.5, 642.0, 1130.0, 2307.5, 650.0],
        [1094.0, 2259.5, 642.0, 1130.0, 2307.5, 650.0],
    ),
    ('N01/Y5', 'linear motor1', 'free block'): (
        [1045.0, 2291.5, 642.0, 1095.0, 2453.5, 650.0],
        [1045.0, 2291.5, 642.0, 1093.5, 2453.5, 650.0],
    ),
}  # a box of a bracket that is in the way of a screw, and what it becomes
MORE = {
    # the plate beside the rail touched the bracket of the rail on 6 x 8 mm only: 453 MPa. The wall of that bracket goes up behind it now
    ('H-Turning/Z4', 'Guided electric lift', 'rail'): (
        [949.0, 2207.0, 475.0, 981.0, 2215.0, 521.93],
        [941.0, 2207.0, 475.0, 955.0, 2215.0, 568.0],  # the nut of the lift comes down to 572
    ),
}  # a box of a bracket, and the box it gets beside it


def settle(AD, SH):
    """Applies OTHER, SPARE and TRIM to the list of joints. Numbers of brackets stay as they are."""
    out = []
    for r in AD:
        if (old := TRIM.get((r['axis'], r['item'], r['role']))) and r['no'] in SH:
            boxes = SH[r['no']]['add']
            for b in boxes:
                if max(abs(p - q) for p, q in zip(b, old[0])) < 0.1:
                    b[:] = old[1]
            assert old[1] in boxes, ('TRIM no longer fits', r['axis'], r['item'], boxes)
        if (r['axis'], r['item'], r['role']) in MORE and r['no'] in SH:
            old, new = MORE[r['axis'], r['item'], r['role']]
            boxes = SH[r['no']]['add']
            if old in boxes and new not in boxes:
                boxes.append(new)
                r['boxes'] = len(boxes)
        if (r['axis'], r['item'], r['role'], r['to'], r['joint']) in SPARE:
            SH.pop(r['no'], None)
            continue
        if key(r) in OTHER:
            name, k = OTHER[key(r)]
            r.update(to=name, _t=repr(k), joint='new holes')
        out.append(r)
    pins(out, SH)
    for k, (w, holes) in FIXED.items():
        near = [r['no'] for r in out if (r['axis'], r['item'], r['role']) == k and r['no'] in SH and any(all(min(b[i + 3], w[i + 3]) - max(b[i], w[i]) > 5 for i in range(3)) for b in SH[r['no']]['add'] if b != w)]  # fmt: skip
        assert len(near) == 1, ('FIXED no longer fits', k, near)
        q = SH[near[0]]
        q['add'] = [b for b in q['add'] if b != w] + [list(w)]
        q['holes'] = [h for h in q['holes'] if h[0] != 'tube'] + [list(h) for h in holes]
        next(r for r in out if r['no'] == near[0])['boxes'] = len(q['add'])
    return out


def share(R, SH, boxes):
    """Several brackets carry one body and have the same key. Each new box belongs to the bracket whose metal it shares, else to the one it touches most, directly or over other new boxes, the rest to the first one."""
    if len(R) == 1:
        return {0: list(boxes)}
    have = {
        i: [np.array([b[:3], b[3:]], float) for b in (SH.get(r['no'], {}).get('add') or [])] for i, r in enumerate(R)
    }
    out = {i: [] for i in have}
    todo = list(boxes)
    while todo:
        best = max(
            (
                (
                    sorted(reach(np.array([b[:3], b[3:]], float), f))[0] > 0.1,
                    float(np.prod(sorted(reach(np.array([b[:3], b[3:]], float), f))[1:])),
                    j,
                    i,
                )
                for j, b in enumerate(todo)
                for i, L in have.items()
                for f in L
                if sorted(reach(np.array([b[:3], b[3:]], float), f))[0] > -0.05
                and sorted(reach(np.array([b[:3], b[3:]], float), f))[1] > 1
            ),
            default=None,
        )
        if best is None:
            out[0] += todo
            break
        *_, j, i = best
        b = todo.pop(j)
        out[i].append(b)
        have[i].append(np.array([b[:3], b[3:]], float))
    return out


def whole(m, ext, k_):
    """Do the new boxes and the bracket they belong to make one piece?"""
    from bands import pieces

    _, SH, AD, *_ = LOAD()
    R = [r for r in AD if key(r) == k_ and r['joint'] != 'base of its group']
    R = [r for r in R if r['no']] or R[:1]
    return (
        all(
            pieces([*(SH.get(R[j]['no'], {}).get('add') or []), *bx], 25.0) == 1
            for j, bx in share(R, SH, ext[k_]).items()
            if bx
        )
        if R
        else True
    )


def patched(m, ext, near=None):
    """fixings and stagecheck see the machine with these extra boxes. ext: {key: [box]}."""

    def ld():
        ST, SH, AD, G, info, mom = LOAD()
        SH = dict(SH)
        AD = [dict(r) for r in AD]
        for k_, L_ in ext.items():
            R = [
                (i, r)
                for i, r in enumerate(AD)
                if key(r) == k_ and r['machine'] == m and r['joint'] != 'base of its group'
            ]
            R = [v for v in R if v[1]['no']] or R[:1]
            for j, bx in share([r for _, r in R], SH, L_).items() if R else ():
                i, r = R[j]
                if not bx:
                    continue
                if not r['no']:
                    r['no'] = 'NEW%d' % i
                    r['joint'] = 'new holes'
                    SH[r['no']] = dict(add=[], cut=[], holes=[], body=None)
                elif r['joint'] == 'spacer plate':
                    r['joint'] = 'new holes'
                SH[r['no']] = dict(SH[r['no']], add=[*SH[r['no']]['add'], *bx])
        if near:
            AD = [
                r
                for r in AD
                if r['machine'] == m
                and r['item'].replace(' second stage', '') == near[1].replace(' second stage', '')
                and r['axis'] == near[0]
            ]  # the search looks at this stage only, the last word has the whole machine
        return ST, SH, AD, G, info, mom

    def bd(*a, **k):
        B = BODY(*a, **k)
        return {
            m: B[m]
            + [
                dict(
                    centre=[(p + q) / 2 for p, q in zip(b[:3], b[3:])],
                    size=[q - p for p, q in zip(b[:3], b[3:])],
                    id='',
                    group=k_[3],
                    name=f'NEW {k_[1]} {k_[2]}',
                    role='piece',
                    of=k_[:2],
                )
                for k_, L in ext.items()
                for b in L
            ]
        }

    X.load, bodies.load = ld, bd


def judge(m, ext, move=True, near=None):
    patched(m, ext, near)
    try:
        bad = X.machine(m)[2]
        hit = stagecheck.main([m])[0] if move else []
    finally:
        X.load, bodies.load = LOAD, BODY
    return bad, hit


def slabs(S_, near):
    """Plates of 6 to 10 mm lying on every face of these boxes, whole or in part, no farther than 45 mm from the other body."""
    out = []
    c = np.array([near[:, 0].min(0), near[:, 1].max(0)])
    for b in S_:
        for k in range(3):
            o = [i for i in range(3) if i != k]
            cut = []
            for i in o:
                L = [(b[0][i], b[1][i])]
                for w in (16, 24, 36):
                    if b[1][i] - b[0][i] > w + 4:
                        p = min(
                            max((max(b[0][i], c[0][i]) + min(b[1][i], c[1][i])) / 2, b[0][i] + w / 2), b[1][i] - w / 2
                        )
                        L += [(b[0][i], b[0][i] + w), (b[1][i] - w, b[1][i]), (p - w / 2, p + w / 2)]
                for q in (c[0][i], c[1][i]):
                    for w in (20, 30):
                        for lo in (q - w, q, q - 6, q - w + 6):
                            lo_, hi_ = max(lo, b[0][i]), min(lo + w, b[1][i])
                            if hi_ - lo_ >= 9:
                                L.append((lo_, hi_))
                cut.append(sorted({(round(p, 2), round(q, 2)) for p, q in L}))
            for d, t, (p, q), (r, s) in itertools.product((-1, 1), (6, 8, 10), *cut):
                e = np.zeros((2, 3))
                x = b[1][k] if d > 0 else b[0][k]
                e[0][k], e[1][k] = sorted((x, x + d * t))
                e[0][o[0]], e[1][o[0]], e[0][o[1]], e[1][o[1]] = p, q, r, s
                if np.all(np.maximum(e[0] - c[1], c[0] - e[1]) < 45):
                    out.append((e, k))
    return out


def strong(e, L, F, Mo, most=80.0):
    """Is a new box held well enough by one of these: shear and bending in the face they share, MPa, the moment over its short side."""
    for f in L:
        d, p, q = sorted(reach(e, f))
        if d > -0.05 and p > 3 and 2 * F / (p * q) + 6 * Mo / (p * p * q) <= most:
            return True
    return False


def rows(m, name, axis):
    """The maker's holes of a bought unit or carriage: side (axis, sign), plane, list of points. Its own item first, then the same name on another axis."""
    role, _, it = name.split(' with J')[0].partition(' of ')
    ST, _, _, _, info, _ = LOAD()
    L = sorted((r for r in ST if r['machine'] == m and r['item'] == it), key=lambda r: r['axis'] != axis)
    for r in L:
        for s in r['_solids']:
            if s['role'] != role:
                continue
            q = info[r['axis'], it]
            fam = X.unit_(q) or (q['rail'] or '-').split()[0]
            lo, hi = np.array(s['lo'], float), np.array(s['hi'], float)
            c = (lo + hi) / 2
            K = r['_k']
            out = []
            if role == 'unit' and fam in X.BASE:
                pi, ac, M = X.BASE[fam]
                W = float(q['rail_mm'])
                at = np.arange(X.FIRST[fam].get(int(W), 50), W - X.FIRST[fam].get(int(W), 50) + 1, pi) - W / 2
                rad = 9.0
            elif role == 'carriage' and fam in X.OWN:
                al, ac, M, _d = X.OWN[fam]
                two = X.PAIR.get(' '.join(q['rail'].split()[:2]), 0.0) if q['rail'] and not X.unit_(q) else 0.0
                at = [s1 * al / 2 + s3 * two / 2 for s3 in ((-1, 1) if two else (0,)) for s1 in (-1, 1)]
                rad = {2: 3.6, 3: 5.0, 4: 6.5, 5: 8.0}[M]
            else:
                continue
            for k, sg in s['faces']:
                k = int(k)
                if k == K:
                    continue
                w = next(i for i in range(3) if i not in (k, K))
                out.append((k, int(sg), (hi if sg > 0 else lo)[k], K, w, [c[K] + a for a in at], c[w], ac, rad, lo, hi))
            return out
    return []


def pads(m, name, axis, other):
    """Plates on that side which reach at least two of the maker's holes: from the edge of the other piece to the row, or lying on the row alone."""
    out = []
    for k, sg, x, K, w, at, cw, ac, rad, lo, hi in rows(m, name, axis):
        T = [
            b
            for b in other
            if abs((b[0] if sg > 0 else b[1])[k] - x) < 0.6 and min(b[1][K], hi[K]) > max(b[0][K], lo[K]) - 30
        ]
        j0, j1 = (min(b[0][K] for b in T), max(b[1][K] for b in T)) if T else (None, None)
        A_ = [(max(cw - ac / 2 - rad, lo[w]), min(cw + ac / 2 + rad, hi[w])), (lo[w], hi[w])]
        L = []
        for g in at:
            L += [(g - rad, g + rad), (g - rad - 6, g + rad + 6), (g - rad, g + rad + 14), (g - rad - 14, g + rad)]
            if T:
                L += [(j1, g + rad)] if g + rad > j1 + 1 else []
                L += [(g - rad, j0)] if g - rad < j0 - 1 else []
                L += [(min(g - rad, j0), max(g + rad, j1))]
        if name[:4] == 'carr':
            L += [(min(at) - rad, max(at) + rad), (lo[K], hi[K])]
            A_ += [(cw + s * ac / 2 - rad, cw + s * ac / 2 + rad) for s in (-1, 1)]
        for (p, q), (r, s), t in itertools.product(
            sorted({(round(max(a, lo[K]), 2), round(min(b, hi[K]), 2)) for a, b in L}), A_, (8, 10, 6, 12)
        ):
            if q - p < 8 or q - p > 170:
                continue
            e = np.zeros((2, 3))
            e[0][K], e[1][K], e[0][w], e[1][w] = p, q, r, s
            e[0][k], e[1][k] = sorted((x, x + sg * t))
            out.append((e, k))
    return out


def reach(e, f):
    return np.minimum(e[1], f[1]) - np.maximum(e[0], f[0])


def solve(m):
    saved = (
        {tuple(k): v for k, v in json.loads((S / 'extensions.json').read_text())}
        if (S / 'extensions.json').exists()
        else {}
    )
    AX = {r['axis']: 1 for r in X.rd(H / 'data/stages.csv') if r['machine'] == m}
    ext = {}
    log = []
    base, _ = judge(m, {}, False)
    for k, v in saved.items():
        if k[0] in AX and k not in HAND and any(b[:3] == k[:3] for b in base):
            bad, hit = judge(m, {**ext, k: v})
            if k not in HAND and len(bad) < len(judge(m, ext, False)[0]) and not hit:
                ext[k] = v
    for k, T in HAND.items():
        if k[0] in AX and k not in ext:
            for v in T:
                bad, hit = judge(m, {**ext, k: v})
                if '-v' in sys.argv:
                    print('    hand', k[:3], [b[:8] for b in bad], hit[:3], flush=True)
                if (len(bad) < len(judge(m, ext, False)[0]) or k[:3] in {q[:3] for q in X.PROVEN}) and not hit:
                    ext[k] = v
                    break
    g = bodies.real({m: json.loads((H / 'data/source.json').read_text())[m]})[m]
    gone = bodies.replaced().get(m, ())
    tried = set()
    while True:
        patched(m, ext)
        try:
            miss = [x for x in X.machine(m)[5] if (key(x), x['side'], x['an'], x['bn']) not in tried]
            allb = [
                np.array(
                    [
                        np.array(p['centre'], float) - np.array(p['size'], float) / 2,
                        np.array(p['centre'], float) + np.array(p['size'], float) / 2,
                    ]
                )
                for p in [q for q in g['parts'] if q['id'] not in gone and not q['payload']] + bodies.load()[m]
            ]
        finally:
            X.load, bodies.load = LOAD, BODY
        if not miss:
            break
        x = miss[0]
        tried.add((key(x), x['side'], x['an'], x['bn']))
        A, B = [np.array(b) for b in x['A']], [np.array(b) for b in x['B']]
        W = np.array(allb)
        near = key(x)[:2]
        now = len(judge(m, ext, False, near)[0])
        allnow = len(judge(m, ext, False)[0])
        t0 = time.process_time()
        isj = lambda n: 'J' == n[:1] or 'NEW' == n[:3]
        own = A if isj(x['an']) else B[:1] if ' with J' in x['bn'] or isj(x['bn']) else []
        if not len(A) or not len(B):
            log.append((*key(x)[:3], x['side'], 'OPEN, nothing on the other side'))
            continue
        mine = ~np.array([any(np.allclose(w, a) for a in own) for w in W]) if len(own) else np.ones(len(W), bool)

        def free(L):
            out = []
            for e, k in L:
                o = (np.minimum(W[:, 1], e[1]) - np.maximum(W[:, 0], e[0])).min(1) > 0.05
                if not (o & mine).any():
                    out.append((e, k))
            return out

        fa, fb = free(slabs(A, np.array(B))), free(slabs(B, np.array(A)))
        C_ = []
        C0 = []
        bought = lambda n: n.startswith(('unit of ', 'carriage of '))
        jn = lambda n: n[:1] == 'J' or n[:3] == 'NEW'
        for n_, me, ot, fo in (
            (x['an'], A, B, fb),
            (x['bn'], B, A, fa),
        ):  # pads that reach the maker's holes come first
            if x.get('why') == 0 or not bought(n_):
                continue
            Q = free(pads(m, n_, x['axis'], ot))
            for e, k in Q:
                a_ = max(
                    (sorted(reach(e, a))[1] * sorted(reach(e, a))[2] for a in ot if sorted(reach(e, a))[0] > -0.05),
                    default=0,
                )
                if a_ > 60 and (jn(n_) or strong(e, ot, x['F'], x['Mo'])):
                    C0.append((float(np.prod(e[1] - e[0])) / min(a_, 400) * 400, [e]))
            if Q and fo:
                EB = np.array([e for e, _ in fo])
                wb = np.array([(e[1] - e[0]).prod() for e in EB])
                for e, _k in Q:
                    o = np.sort(np.minimum(e[1], EB[:, 1]) - np.maximum(e[0], EB[:, 0]), axis=1)
                    ok = np.flatnonzero((o[:, 0] > -0.05) & (o[:, 1] >= 5.9) & (o[:, 2] >= 11.9))
                    s = (e[1] - e[0]).prod() + wb[ok]
                    got_ = 0
                    for j in np.argsort(s)[:60]:
                        if strong(e, [EB[ok[j]]], x['F'], x['Mo']) and strong(EB[ok[j]], ot, x['F'], x['Mo']):
                            C0.append((float(s[j]) + 4000, [e, EB[ok[j]]]))
                            got_ += 1
                        if got_ == 4:
                            break
        for e, k in fa + fb:  # one box that lies on both
            v = float(np.prod(e[1] - e[0]))
            a_ = max(
                (sorted(reach(e, a))[1] * sorted(reach(e, a))[2] for a in A if sorted(reach(e, a))[0] > -0.05),
                default=0,
            )
            b_ = max(
                (sorted(reach(e, b))[1] * sorted(reach(e, b))[2] for b in B if sorted(reach(e, b))[0] > -0.05),
                default=0,
            )
            if min(a_, b_) > (45 if len(own) else 90):
                C_.append((v / min(a_, b_, 500), [e]))
        if fa and fb:
            EA, EB = np.array([e for e, _ in fa]), np.array([e for e, _ in fb])
            wa, wb = np.array([(e[1] - e[0]).prod() for e in EA]), np.array([(e[1] - e[0]).prod() for e in EB])
            for i in range(len(EA)):
                o = np.sort(np.minimum(EA[i, 1], EB[:, 1]) - np.maximum(EA[i, 0], EB[:, 0]), axis=1)
                ok = np.flatnonzero((o[:, 0] > -0.05) & (o[:, 1] >= 5.9) & (o[:, 2] >= 11.9))
                area = lambda e, v: v / np.min(e[..., 1, :] - e[..., 0, :], axis=-1)
                if len(ok):
                    s = (wa[i] + wb[ok]) / np.minimum(np.minimum(area(EA[i], wa[i]), area(EB[ok], wb[ok])), 700.0)
                    C_ += [(float(s[j]), [EA[i], EB[ok[j]]]) for j in np.argsort(s)[:3]]
        C0.sort(key=lambda c: c[0])
        C_.sort(key=lambda c: c[0])
        C_ = C0[:300] + C_
        done = False
        seen = []
        n = 0
        for s, E in C_:
            sig = tuple(tuple(np.round((e[0] + e[1]) / 14).ravel()) for e in E)
            if sig in seen:
                continue
            seen.append(sig)
            n += 1
            if n > 2000 or time.process_time() - t0 > LIMIT:
                break
            v = [[round(float(q), 2) for q in e.ravel()] for e in E]
            t = {**ext, key(x): [*ext.get(key(x), []), *v]}
            if not whole(m, t, key(x)):
                continue
            bad, _ = judge(m, t, False, near)
            if len(bad) >= now:
                continue
            try:
                patched(m, t)
                hit = stagecheck.main([m])[0]
            finally:
                X.load, bodies.load = LOAD, BODY
            if hit or len(judge(m, t, False)[0]) >= allnow:
                continue
            ext = t
            done = True
            break
        if '-v' in sys.argv:
            print(
                '   ',
                m,
                *key(x)[1:3],
                'candidates',
                len(C_),
                'tried',
                n,
                round(time.process_time() - t0, 1),
                's',
                flush=True,
            )
        log.append(
            (
                *key(x)[:3],
                x['side'],
                (
                    'solved with ' + ' + '.join('x'.join(f'{q:.0f}' for q in e[1] - e[0]) for e in E)
                    if done
                    else f'OPEN after {n} of {len(C_)}, plates {len(fa)} and {len(fb)}'
                ),
            )
        )
    return m, ext, log, len(judge(m, ext, False)[0])


def save(AD):
    with open(S / 'adapters.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, AD[0], lineterminator='\n')
        w.writeheader()
        w.writerows(AD)


def inside(AD, SH):
    """Two brackets of one machine that fill the same space. stagecheck.py takes the pieces of one drive as one body, so it does not see them."""
    of = {r['no']: r['machine'] for r in AD if r['no']}
    bad = []
    for a, b in itertools.combinations(SH, 2):
        if of[a] != of[b]:
            continue
        cuts = [*SH[a]['cut'], *SH[b]['cut']]
        for p, q in itertools.product(SH[a]['add'], SH[b]['add']):
            lo, hi = np.maximum(p[:3], q[:3]), np.minimum(p[3:], q[3:])
            gone = any(np.all(np.array(c[:3]) <= lo + 0.1) and np.all(np.array(c[3:]) >= hi - 0.1) for c in cuts)
            if np.all(hi - lo >= 0.1) and np.prod(hi - lo) >= 1.0 and not gone:
                bad.append((of[a], a, b, *(hi - lo).round(2).tolist()))
                break
    return bad


def main():
    AD = X.rd(S / 'adapters.csv')
    SH = json.loads((S / 'shapes.json').read_text())
    AD = settle(AD, SH)
    (S / 'shapes.json').write_text(json.dumps(SH))
    save(AD)
    M = sorted({r['machine'] for r in AD})
    only = next((a[7:].split(',') for a in sys.argv if a[:7] == '--only='), M)
    with cf.ProcessPoolExecutor(13) as ex:
        R = list(ex.map(solve, only))
    ext = {k: v for _, e, _, _ in R for k, v in e.items()}
    left = sum(r[3] for r in R)
    for _, _, L, _ in R:
        for l in L:
            print('  ', *l, sep=' | ')
    if '--dry' in sys.argv:
        print(ext)
        return left
    no = max(int(r['no'][1:]) for r in AD if r['no'])
    todo = []
    for k_, L_ in ext.items():
        R_ = [r for r in AD if key(r) == k_ and r['joint'] != 'base of its group']
        R_ = [r for r in R_ if r['no']] or R_[:1]
        todo += [(R_[j], bx) for j, bx in share(R_, SH, L_).items() if bx] if R_ else []
    for r, bx in todo:
        if not r['no']:
            no += 1
            r['no'] = f'J{no}'
            r['joint'] = 'new holes'
            SH[r['no']] = dict(add=[], cut=[], holes=[])
            r['material'] = r['material'] or 'aluminium'
        elif r['joint'] == 'spacer plate':
            r['joint'] = 'new holes'
        SH[r['no']]['add'] += bx
        r['boxes'] = len(SH[r['no']]['add'])
        if key(r) in BEND:  # the value was worked out for steel
            r['bend_mm'], r['material'] = BEND[key(r)], 'steel'
    (S / 'shapes.json').write_text(json.dumps(SH))
    (S / 'extensions.json').write_text(json.dumps([[list(k), v] for k, v in ext.items()], indent=0))
    save(AD)
    both = inside(AD, SH)
    for b in both:
        print('   fill the same space:', *b)
    print(len(ext), 'brackets extended | open', left, '| pairs in the same space', len(both))
    return left + len(both)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
