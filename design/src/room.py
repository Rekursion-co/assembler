"""Does each motor physically fit? For every driven item, look for a place for its motor and gearbox that touches the item and stays
clear of everything else in every recorded pose. The motors of the driven stages come from stages.csv; the others keep clear of
them and of every stage body and bracket. Rotary and feed drives are placed by units.py. Writes motor_space.csv."""

import csv, json, sys, re, itertools, pathlib, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
from brackets import swept, box

H = pathlib.Path(__file__).resolve().parents[1]
from drives import MOTOR
import bodies

MB = {m[0]: (m[8], m[9], m[10]) for m in MOTOR}
# Beckhoff AG2250 (Neugart PLE) gearbox on each motor: length of a one-stage and a two-stage unit, output shaft, mm. Right-angle WPLE40: length and size across.
UNIT = {40: (67.5, 80.5, 26), 60: (71.0, 83.5, 35), 42.3: (45.0, 57.0, 20), 57: (60.0, 75.0, 25)}
ANGLE = (84.0, 63)


def extra(gearing, frame):
    """Length in front of the motor: gearbox and its shaft, or a 15 mm coupling."""
    if 'strain wave' in gearing:
        return 53.5  # 33.5 mm gear, 20 mm motor adapter
    r = re.search(r'(\d+):1 gearbox', gearing)
    a, b, s = UNIT[frame]
    return 15.0 if not r else (a if int(r[1]) in (3, 4, 5, 8, 10) else b) + s


def dims(x):
    if 'dims' in x:
        return [x['dims']]  # any bought part, see fit.py
    if x['motor'].startswith('Actuonix'):
        return [
            (
                (18, 20, 122)
                if 'L16-50' in x['motor']
                else (
                    15,
                    18,
                    (
                        152
                        if 'L12-100' in x['motor']
                        else 102 if 'L12-50' in x['motor'] else 62 if 'L12-10-' in x['motor'] else 82
                    ),
                )
            )
        ]
    if x['type'] == 'gear':
        return [(40, 40, 60)]
    f, L, Lb = MB[x['motor']]
    L = Lb if x['brake'] in ('brake', 'self-locking') else L
    if x.get('angle'):
        return [(f, ANGLE[1], L + ANGLE[0])]
    return [
        (
            max(f, 75) if 'strain wave' in x['gearing'] else f,
            max(f, 75) if 'strain wave' in x['gearing'] else f,
            L + extra(x['gearing'], f),
        )
    ]


ROLL = {
    'transfer belt': 'x',
    'Payoff brake': 'z',
    'drive base': 'z',
    'index peel': 'x',
    'Heater fan': 'y',
    'Powered belt': 'y',
    'Powered track': 'x',
    'Receiver belt': 'x',
    'Pickup belt': 'x',
    'Transfer screw': 'x',
    'Bucket drive': 'xy',
    'dry feed encoder': 'xy',
    'applicator': 'z',
}  # direction of the roller, reel or screw that a feed motor turns


def turns(x, q, d):
    """Can a motor lying this way drive the motion? A screw or a rod points along the travel. A belt pulley or pinion lies across it. A wedge is pushed level."""
    if 'dims' in x:
        return True
    if x.get('angle'):
        return not turns(dict(x, angle=False), q, d)
    if x['items'].startswith('Hook actuator'):
        return int(np.argmax(d)) == 1  # moves along y, recorded after the quarter turn as x
    k = int(np.argmax(d))
    a = x['dir']
    w = re.search('wedge|cam ', x['items'] + ' ' + x['note'], re.I)
    if x['type'] == 'gear':
        return True
    if a not in ('x', 'y', 'z'):
        if x['group'] in q['spin']:
            return (k == q['spin'][x['group']][0]) != x['motor'].startswith(
                'Actuonix'
            )  # a small actuator pushes a lever, a motor turns the shaft
        return 'xyz'[k] in next((v for n, v in ROLL.items() if n in x['items']), 'xyz')
    a = 'xyz'.index(a)
    if w:
        return k != a
    return k != a if re.search('belt 60|rack|pinion', x['gearing']) else k == a


def shaft(ob, olo, ohi, f, LO, HI, may):
    """Motor up to 160 mm away, joined to the item by a straight 16 mm clear corridor for a shaft or toothed belt."""
    best = None
    for d in sorted(set(itertools.permutations(f))):
        if not may(d):
            continue
        d = np.array(d, float)
        for k in range(3):
            o = [i for i in range(3) if i != k]
            for sg in (-1, 1):
                for gap in range(10, 161, 10):
                    if best is not None and gap >= best[0]:
                        break
                    ax = [None] * 3
                    ax[k] = [ohi[k] + gap + d[k] / 2 if sg > 0 else olo[k] - gap - d[k] / 2]
                    for i in o:
                        ax[i] = np.linspace(olo[i] - d[i] / 2 + 8, ohi[i] + d[i] / 2 - 8, 15)
                    C = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
                    lo, hi = C - d / 2, C + d / 2
                    cl, ch = lo.copy(), hi.copy()
                    if sg > 0:
                        cl[:, k] = ohi[k]
                        ch[:, k] = lo[:, k]
                    else:
                        cl[:, k] = hi[:, k]
                        ch[:, k] = olo[k]
                    for i in o:
                        m = np.clip(
                            C[:, i], olo[i] + min(8, (ohi[i] - olo[i]) / 2), ohi[i] - min(8, (ohi[i] - olo[i]) / 2)
                        )
                        cl[:, i] = m - 8
                        ch[:, i] = m + 8
                    ok = np.ones(len(C), bool)
                    for u_, w_ in ((lo + 0.5, hi - 0.5), (cl + 0.5, ch - 0.5)):
                        ok &= ~np.all((u_[:, None] < ob[None, :, 1]) & (w_[:, None] > ob[None, :, 0]), 2).any(1)
                    if not ok.any():
                        continue
                    out_ = np.maximum(np.maximum(LO - lo, hi - HI), 0).max(1)
                    s = np.where(ok, out_ * 10 + gap, 1e9)
                    i = int(np.argmin(s))
                    if best is None or s[i] < best[0]:
                        best = (s[i], out_[i], 0.0, lo[i], hi[i])
    return best


# Placed by hand: centre, size, parts to ignore. The leaves are ignored for the tote lift because its recess lies inside the solid that sweep.py
# already drives past them in fine steps; the coarse travel box used here cannot see the order of the moves.
MANUAL = {
    ('N09', 'Heater fan'): ((1000, 2523, 709), (40, 112, 40), ()),  # behind the hot box, 24 mm air gap, not inside it
    ('E-Drive', 'Brake screw stage'): ((1088, 2436, 505), (40, 112, 40), ()),
    ('N17', 'Guided lift'): ((798, 2208, 753), (82, 18, 15), ('inner leaf 3', 'inner leaf 4')),
    ('N17', 'Guided lift', 2): ((798, 2272, 753), (82, 18, 15), ('inner leaf 3', 'inner leaf 4')),
}


def one(a):
    m, q, xs, ext, *had = a
    out = []
    taken = (list(had[0]) if had else []) + bodies.reserved(m)
    seen = {}
    nm = lambda s: re.sub(r' wall ?\d', '', s)
    poses = q['poses'] or [{}]
    al = np.array([v for p in q['parts'] for v in swept(q, p, None)], float)
    LO, HI = al[:, 0].min(0), al[:, 1].max(0)
    for x in xs:
        for nth, it in enumerate(
            [i.strip() for i in re.split(r', ', x['items'])] * (2 if '2:1 wedge' in x['note'] else 1), 1
        ):
            own = [p for p in q['parts'] if nm(p['name']) == it.split(' + ')[0]]
            g = next((t['group'] for t in taken if 'dims' not in x and t.get('drive') == it), own[0]['group'])
            ids = {p['id'] for p in own}

            if g not in seen:
                v_ = [(p['id'], swept(q, p, g)) for p in q['parts']]
                seen[g] = np.array([i_ for i_, v in v_ for _ in v]), np.array(
                    [b for _, v in v_ for b in v], float
                ).reshape(-1, 2, 3)
            ob = np.concatenate(
                [
                    seen[g][1] if x.get('solid') else seen[g][1][~np.isin(seen[g][0], list(ids))],
                    np.array([b for t in taken if t.get('drive', '') != it for b in swept(q, t, g)], float).reshape(
                        -1, 2, 3
                    ),
                ]
            )
            f = dims(x)[0]
            RES = next((t for t in taken if t.get('drive') == it), None) if 'dims' not in x else None
            hit = None
            olo = np.min([box(p)[0] for p in own], 0)
            ohi = np.max([box(p)[1] for p in own], 0)
            tv = np.array([(P.get(g) or [0, 0, 0])[:3] for P in poses], float)
            es = np.stack([ext[:, 0] - tv.max(0), ext[:, 1] - tv.min(0)], 1)
            own_ob = ob

            def cull(ob):
                ob = np.unique(ob[np.all((ob[:, 0] < ohi + 260) & (ob[:, 1] > olo - 260), 1)].round(1), axis=0)
                big = ob[np.argsort(-np.prod(ob[:, 1] - ob[:, 0], 1))]
                n_ = len(big)
                inn = np.zeros(n_, bool)  # drop boxes that lie inside a larger one
                for z in range(0, n_, 256):
                    inn[z : z + 256] = (
                        np.all(
                            (big[None, :, 0] <= big[z : z + 256, None, 0])
                            & (big[None, :, 1] >= big[z : z + 256, None, 1]),
                            2,
                        )
                        & (np.arange(n_)[None] < np.arange(z, min(z + 256, n_))[:, None])
                    ).any(1)
                ob = big[~inn]
                return ob

            shared = np.all((es[:, 0] < ohi - 0.5) & (es[:, 1] > olo + 0.5), 1)
            tries = [cull(np.concatenate([own_ob, es]))] + (
                [cull(np.concatenate([own_ob, es[~shared]]))] if shared.any() else []
            )  # second try: the item already shares that space with a neighbour, by sequence
            trav = np.array([(P.get(g) or [0, 0, 0])[:3] for P in poses], float)
            tlo, thi = trav.min(0), trav.max(0)
            best = None
            for p in (
                own if not x.get('solid') else []
            ):  # a motor that fits inside the bought unit is the vendor's own layout
                lo, hi = (np.array(v) for v in box(p))
                d = next(
                    (
                        np.array(d)
                        for d in itertools.permutations(f)
                        if turns(x, q, d) and all(d[i] <= hi[i] - lo[i] for i in range(3))
                    ),
                    None,
                )
                if d is not None:
                    best = (0.0, 0.0, 1.0, (lo + hi) / 2 - d / 2, (lo + hi) / 2 + d / 2)
                    break
            if (m, it) in MANUAL and 'dims' not in x:
                c, d, skip = MANUAL.get((m, it, nth), MANUAL[m, it])
                lo, hi = np.array(c) - np.array(d) / 2, np.array(c) + np.array(d) / 2
                hit = [
                    p['name']
                    for p in q['parts']
                    if p['id'] not in ids and p['name'] not in skip
                    for b in swept(q, p, g)
                    if np.all(lo + 0.5 < b[1]) and np.all(hi - 0.5 > b[0])
                ]
                assert not hit and all(a <= b + 2.5 for a, b in zip(sorted(f), sorted(d))), (it, hit, f)
                best = (0.0, 0.0, 0.0, lo, hi)
            if RES:  # a place kept free for this drive, see reserve.txt
                d = [float(v) for v in RES['size']]
                c = np.array(RES['centre'], float)
                lo, hi = c - np.array(d) / 2, c + np.array(d) / 2
                fits = lambda f_: all(
                    a <= b + 2.5 for a, b in zip(sorted(map(float, f_)), sorted(d))
                )  # the place was kept for a servo; a smaller step motor stands in its middle
                if not fits(f):
                    x = dict(x, angle=True)
                    f = dims(x)[0]
                    assert fits(f), (it, d, f)
                rk = np.argsort(np.argsort(d))
                d_ = np.array(sorted(map(float, f)))[rk]
                lo, hi = c - d_ / 2, c + d_ / 2
                free_ = seen[g][1][
                    ~np.isin(seen[g][0], list(ids | {p['id'] for p in q['parts'] if p['name'] in RES['skip']}))
                ]
                O_ = np.concatenate(
                    [
                        free_,
                        es,
                        np.array([b for t in taken if t is not RES for b in swept(q, t, g)], float).reshape(-1, 2, 3),
                    ]
                )
                hit = O_[np.all((lo + 0.5 < O_[:, 1]) & (hi - 0.5 > O_[:, 0]), 1)]
                assert not len(hit), (m, it, 'the reserved place is taken', hit.round(1).tolist()[:3])
                best = (0.0, float(np.maximum(np.maximum(LO - lo - tlo, hi + thi - HI), 0).max()), 0.0, lo, hi)
            far = False
            for ob in tries if best is None else []:
                for d in [d for d in sorted(set(itertools.permutations(f))) if turns(x, q, d)] if best is None else []:
                    d = np.array(d, float)
                    ax = [
                        np.unique(
                            np.concatenate(
                                [
                                    np.linspace(olo[i] - d[i] / 2, ohi[i] + d[i] / 2, 15),
                                    [olo[i] + d[i] / 2, ohi[i] - d[i] / 2],
                                ]
                            )
                        )
                        for i in range(3)
                    ]
                    C = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
                    lo, hi = C - d / 2, C + d / 2
                    ok = np.ones(len(C), bool)
                    for b in ob:
                        ok &= ~np.all((lo + 0.5 < b[1]) & (hi - 0.5 > b[0]), 1)
                    if not ok.any():
                        continue
                    out_ = np.maximum(np.maximum(LO - lo - tlo, hi + thi - HI), 0).max(1)
                    touch = np.all((lo <= ohi + 0.01) & (hi >= olo - 0.01), 1)
                    ok &= touch
                    if not ok.any():
                        continue
                    ins = np.prod(np.clip(np.minimum(hi, ohi) - np.maximum(lo, olo), 0, None), 1) / np.prod(d)
                    s = np.where(ok, out_ * 10 - ins, 1e9)
                    i = int(np.argmin(s))
                    if best is None or s[i] < best[0]:
                        best = (s[i], out_[i], ins[i], lo[i], hi[i])
                if best is None and not x.get('solid'):
                    best = shaft(ob, olo, ohi, f, LO - tlo, HI - thi, lambda d: turns(x, q, d))
                    far = best is not None  # a computer must stand on its own part
                if best is not None:
                    break
            if (
                'dims' not in x
                and x['motor'].startswith(('A6-', 'CS-'))
                and not x.get('angle')
                and (best is None or best[1] > 40)
            ):  # nowhere to stand in the right direction: turn the drive with a right-angle head
                y = one((m, q, [dict(x, items=it, angle=True)], ext, taken))
                if y[0]['result'] != 'NO ROOM' and (best is None or float(y[0]['outside_mm']) < best[1]):
                    out += y
                    b_ = [float(v) for v in y[0]['centre'].split()]
                    taken.append(dict(centre=b_, size=[float(v) for v in y[0]['box'].split('x')], group=g))
                    continue
            if best is None:
                out.append(
                    dict(
                        machine=m,
                        axis=x['axis'],
                        item=it,
                        motor=x['motor'],
                        size='x'.join(map(str, f)),
                        result='NO ROOM',
                        outside_mm='',
                        inside_fraction='',
                        centre='',
                        box='',
                        item_size='x'.join(f'{v:.0f}' for v in ohi - olo),
                    )
                )
                continue
            _, o, ins, lo, hi = best
            RES and taken.remove(RES)
            taken.append(dict(centre=[float(v) for v in (lo + hi) / 2], size=[float(v) for v in hi - lo], group=g))
            out.append(
                dict(
                    machine=m,
                    axis=x['axis'],
                    item=it,
                    motor=x['motor'],
                    size='x'.join(map(str, f)),
                    result=('right-angle head, ' if x.get('angle') else '')
                    + (
                        'beside it on a short shaft or belt'
                        if far
                        else (
                            'inside the item'
                            if ins > 0.999
                            else 'beside the item' if o < 0.5 else 'past the machine outline'
                        )
                    ),
                    outside_mm=round(float(o), 1),
                    inside_fraction=round(float(ins), 2),
                    centre=' '.join(f'{v:.1f}' for v in (lo + hi) / 2),
                    box='x'.join(f'{v:g}' for v in hi - lo),
                    item_size='x'.join(f'{v:.0f}' for v in ohi - olo),
                    group=RES['group'] if RES else '',
                )
            )
    return out


def main(only):
    import collections, rails, slidein

    mech_ = slidein.mechanisms()
    own_ = {(e['axis'], e['item']) for e in mech_}
    BOD = bodies.load()
    SR = (
        [r for r in csv.DictReader(open(H / 'data/stages.csv', encoding='utf-8'))]
        if (H / 'data/stages.csv').exists()
        else []
    )
    done = {r['axis'] for r in SR}
    g = json.loads((H / 'data/source.json').read_text())
    X = [
        x
        for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8'))
        if (not only or x['machine'] in only)
        and (x['motor'].startswith('Actuonix') or x['type'] == 'gear')
        and x['axis'] not in done
        and (x['axis'], x['items'].split(', ')[0]) not in own_
    ]
    for e in mech_:
        [
            BOD.setdefault(e['machine'], []).append(
                dict(
                    centre=[(p + q) / 2 for p, q in zip(*b)],
                    size=[q - p for p, q in zip(*b)],
                    id='',
                    group=e['group'],
                    name='mechanism ' + e['item'],
                    of=(e['axis'], e['item']),
                    role='mechanism',
                )
            )
            for b in [*([e['box']] if e.get('box') else []), *e['act'], *(e.get('saddle') or [])]
        ]
    by = collections.defaultdict(list)
    [by[x['machine']].append(x) for x in X]
    W = rails.world()
    fr = rails.frame()
    if only:
        W.update(
            {f'motor {n}': (np.array([v[3:]]), {}) for n, v in enumerate(rails.motor_boxes()) if v[0] not in only}
        )  # a second pass also keeps clear of the neighbours' motors
    with cf.ProcessPoolExecutor(8) as ex:
        R = [
            r
            for v in ex.map(
                one,
                [
                    (m, g[m], xs, rails.outside(W, fr, m), BOD.get(m, []))
                    for m, xs in sorted(by.items(), key=lambda v: -len(v[1]))
                ],
            )
            for r in v
        ]
    if only:
        R = [
            r for r in csv.DictReader(open(H / 'data/motor_space.csv', encoding='utf-8')) if r['machine'] not in only
        ] + R
    for r in R:
        r.setdefault('group', '')
    if not only:
        J = {(b['of'], b['role']): b['group'] for L in BOD.values() for b in L}
        for r in SR:
            if r['motor']:
                R.append(
                    dict(
                        machine=r['machine'],
                        axis=r['axis'],
                        item=r['item'],
                        motor=r['motor'],
                        size=r['motor_box'],
                        result='part of its stage: ' + r['arrangement'],
                        outside_mm=r['outside_mm'],
                        inside_fraction='',
                        centre=r['motor_centre'],
                        box=r['motor_box'],
                        item_size=r['drawn_mm'],
                        group=J[(r['axis'], r['item']), 'motor'],
                    )
                )
    R.sort(key=lambda r: r['axis'])
    with open(H / 'data/motor_space.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, R[0], lineterminator='\n')
        w.writeheader()
        w.writerows(R)
    return R


if __name__ == '__main__':
    import time, collections

    t = time.time()
    only = set(sys.argv[1:])
    R = main(only)
    if not only:
        R = main({'N14'})
        import slidein

        slidein.places()  # its motors stand beside those of H-Stock-saw, which has no other place
    print(collections.Counter(r['result'] for r in R), round(time.time() - t, 1), 's')
    for r in R:
        if r['result'] == 'NO ROOM' or (float(r['outside_mm'] or 0) > 40 and r['result'][:4] != 'part'):
            print(r['axis'], r['item'], r['item_size'], '|', r['motor'], r['size'], r['result'], r['outside_mm'])
