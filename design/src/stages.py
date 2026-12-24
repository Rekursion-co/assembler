"""A real linear unit for every driven stage: rail, carriage, screw or belt and end bearings, together with its motor, placed as one body.
Reads Parts/kits.csv (the units offered), Stages/plain.csv (the axes as drives.py sized them) and source.json. The motor sits on the end of the unit or folded beside it on a 1:1 toothed belt,
so every place found is one where the motor really turns the screw. Writes stages.csv and the motor places for room.py.
"""

import csv, itertools, json, math, pathlib, re, sys, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
from brackets import swept, box
import moments
from drives import MOTOR, TERM, ACC, MU, avail, slowest
from safety import lead as lead_

H = pathlib.Path(__file__).resolve().parents[1]
nm = lambda s: re.sub(r' wall ?\d', '', s)
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
MB = {m[0]: m for m in MOTOR}
COVER, SMALL = 28.0, 30  # length of the belt cover past the end, longest free way between carriage and driven part, mm
# the place of the stage includes these drawn parts as well
ENV = {('A-Regrip-cradle', 'Y belt servo'): ['Runner160'], ('E-Rotary', 'feed motor'): ['guided belt module']}
# the driven part already runs on guides, so only a screw line or rack is needed
GUIDED = {
    ('A-Datum-press', 'z'): 'crossed roller slide VRU2080',
    ('H-Turning', 'x'): 'crossed roller slide VRU2110',
    ('N03', 'z'): 'crossed roller slides VRU2110',
    ('N09', 'Gate servo'): 'gate guides on both sides',
    ('H-Form-press', 'z'): 'the two guides beside the ram',
}
guide = lambda m, x, it: GUIDED.get((m, x['dir'])) or GUIDED.get((m, it))
FACE = {
    ('A-Datum-press', 'Linear motor'): '+z'
}  # the carriage must face this way, because every other way is closed for its bracket
CUR = ['']
TELE = {
    ('H-Polymer', 1),
    ('N07', 1),
    ('N03', 2),
}  # no room for a rail over the full travel: the drawn middle stage is driven, a belt loop doubles its travel
TARGET = {
    ('N16', 'Lift stage L'): 'lift',
    ('N16', 'Lift stage R'): 'lift',
    ('E-Winder', 'Linear motor'): 'tow',
    ('N04', 'encoded belt brake'): 'drive',
    ('A-Service-holder', 'Z electric slide'): 'head',
    ('A-Regrip-cradle', 'Y belt servo'): 'slide',
}  # what it drives, where no joint is drawn
RAIL_ONLY = {
    ('E-Metrology', 'guided Z drive18'): 'guided Z drive-46',
    ('E-Rotary', 'braked Z guide16'): 'braked Z guide-40',
    ('H-Mill-drill', 'Y servo way1'): 'Y servo way-1',
    ('N16', 'Y linear motor L'): 'Y linear motor R',
}  # second rail of a pair, driven by the first
THROUGH = {}  # the drive reaches through a bore of this diameter in this part
import mechs

BELTC = np.array(
    [(v - 60) / 2 for v in mechs.LENG if v > 60]
)  # centre distances that a closed 3 mm belt on two 20 tooth pulleys can give


def side(size, f):
    c = size / 2 + 4 + f / 2
    return BELTC[np.searchsorted(BELTC, c)] - size / 2 - f / 2  # gap between the unit and the motor folded beside it


TOL = 0.15  # overlap that counts as touching, mm
GAP = 1.0  # running clearance to parts that move past, mm


def kits():
    out = []
    for x in rd(pathlib.Path(__import__('os').environ.get('KITS', H / 'Parts/kits.csv'))):
        rails = [(float(a), float(b), c) for a, b, c in (v.split(':') for v in x['rails'].split())]
        out.append(
            dict(
                x,
                rails=rails,
                **{
                    k: float(x[k] or 0) for k in ('W', 'H', 'lead', 'ends', 'flange', 'C_N', 'vmax', 'carriage', 'rank')
                },
            )
        )
    return out


def clear(lo, hi, ob):
    """True for every box (rows of lo, hi) that touches no obstacle. Obstacles come largest first, so most boxes drop out early."""
    live = np.arange(len(lo))
    a, b = lo + TOL, hi - TOL
    if len(lo) and len(ob):
        ob = ob[np.all((ob[:, 1] > a.min(0)) & (ob[:, 0] < b.max(0)), 1)]
    for i in range(0, len(ob), 48):
        if not len(live):
            break
        o = ob[i : i + 48]
        live = live[~np.any(np.all((a[live, None] < o[None, :, 1]) & (b[live, None] > o[None, :, 0]), 2), 1)]
    ok = np.zeros(len(lo), bool)
    ok[live] = True
    return ok


def outer(ob):
    """Leaves out every box that lies inside another one."""
    ob = np.unique(ob.round(1), axis=0)
    ob = ob[np.argsort(-np.prod(ob[:, 1] - ob[:, 0], 1), kind='stable')]
    keep = np.empty_like(ob)
    n = 0
    for b in ob:
        if not np.any(np.all((keep[:n, 0] <= b[0]) & (keep[:n, 1] >= b[1]), 1)):
            keep[n] = b
            n += 1
    return keep[:n]


def loose(q, ids, B, home, but=()):
    """Adds the running clearance to every part that moves against this group. Groups in but (the driven part itself) keep their true size."""
    P = q['poses'] or [{}]
    z = [0, 0, 0]
    off = lambda g: np.array([[o.get(g, z)[i] - o.get(home, z)[i] for i in range(3)] for o in P], float)
    mv = {
        g
        for g in {p['group'] for p in q['parts']}
        if g != home and g not in but and (np.ptp(off(g), 0).max() > 0.05 or q['spin'].get(home) != q['spin'].get(g))
    }
    hit = np.isin(ids, [p['id'] for p in q['parts'] if p['group'] in mv])
    B = B.copy()
    B[hit, 0] -= GAP
    B[hit, 1] += GAP
    return B


def carves(ob, parts):
    """carve() for every solid part of the drawn stage, not for the box around all of them."""
    for p in parts:
        ob = carve(ob, *(np.array(v, float) for v in box(p)))
    return ob


def carve(ob, a, b):
    """Takes the drawn place of the stage out of the obstacles. sweep.py has proved it free, but the box around a turn or a slanted move may cover it."""
    hit = np.all((ob[:, 0] < b - 0.5) & (ob[:, 1] > a + 0.5), 1)
    out = [ob[~hit]]
    for o in ob[hit]:
        lo, hi = o.copy()
        for i in range(3):
            if lo[i] < a[i]:
                t = np.array([lo, hi])
                t[1, i] = a[i]
                out.append(t[None])
                lo = lo.copy()
                lo[i] = a[i]
            if hi[i] > b[i]:
                t = np.array([lo, hi])
                t[0, i] = b[i]
                out.append(t[None])
                hi = hi.copy()
                hi[i] = b[i]
    return np.concatenate(out)


def travels(q, home):
    """Every part's travel boxes as seen from one group, with the part's id: the same boxes as brackets.swept, worked out per group and not per part."""
    z = [0, 0, 0]
    ids, out = [], []
    sh = {}
    for p in q['parts']:
        g = p['group']
        if q['spin'].get(g) != q['spin'].get(home):
            v = np.array(swept(q, p, home), float).reshape(-1, 2, 3)
        else:
            if g not in sh:
                if g == home:
                    sh[g] = np.zeros((1, 2, 3))
                else:
                    off = np.array(
                        [[o.get(g, z)[i] - o.get(home, z)[i] for i in range(3)] for o in q['poses']] or [z], float
                    )
                    rs = q.get('reset', {}).get(g, ())
                    mv = np.array([v for v in q['moves'] if list(v) not in rs] or [(0, 0)], int)
                    a, b = off[mv[:, 0]], off[mv[:, 1]]
                    S = np.stack([np.minimum(a, b), np.maximum(a, b)], 1)
                    S = np.unique(np.concatenate([np.zeros((1, 2, 3)), S]).round(2), axis=0)
                    keep = (
                        [
                            s
                            for n, s in enumerate(S)
                            if not any(
                                np.all(t[0] <= s[0]) and np.all(t[1] >= s[1]) for m_, t in enumerate(S) if m_ != n
                            )
                        ]
                        if len(S) < 400
                        else S
                    )
                    sh[g] = np.array(keep)
            v = np.array(box(p), float)[None] + sh[g]
        ids += [p['id']] * len(v)
        out.append(v)
    return np.array(ids), np.concatenate(out)


def drive(k, x, st, n):
    """The motor for this lead: the size chosen in axes.csv if it still turns the load, else the next. Returns name and margins."""
    F0 = (
        float(x['force_N'] or 0) / n
        + 20
        + MU * float(x['moved_kg']) / n * 9.81
        + (float(x['moved_kg']) / n * 9.81 if x['dir'] == 'z' else 0)
    )
    m = max(float(x['moved_kg']) / n, 0.1)
    lead = k['lead']
    t = math.sqrt(5.7735 * max(st, 0.5) / ACC)
    v = 1.875 * st / t
    v = min(v, float(x['motor_rpm'] or 0) * (lead_(x['gearing']) or 0) / 60 * 1.02 or v)
    rpm = v / lead * 60  # no faster than the axis list plans
    if v > k['vmax']:
        return None
    c = lead / 2 / math.pi / 1000
    Tc = F0 * c / 0.85
    Tp = (F0 + m * ACC / 1000) * c / 0.85
    base = next((i for i, M in enumerate(MOTOR) if M[0] == x['motor']), 0)
    for im, M in enumerate(MOTOR[:2]):  # only the step motors
        name, T0, Tn, rn, Tpk, I0, Ip, Jm, fl, *_ = M
        it, ip = TERM[name][1:]
        a, b = min(Tn, Tn * it / I0), min(Tpk, Tpk * ip / Ip)
        jl = m * c * c + math.pi / 32 * 7850 * (st + 80) * 1e-3 * (float(k['screw'] or 8) * 1e-3) ** 4
        Tq = Tp + (1.3 * Jm * 1e-4 + jl) * ACC / lead * 2 * math.pi
        w = slowest(name, rpm, Tc, Tq, 0.5)
        if w and jl / (Jm * 1e-4) <= 20:
            a, b = avail(name, w)
            return name, round(w), round(a / Tc, 1), round(b / Tq, 1), F0, 10 * max(im - base, 0)


def one(a):
    import time

    t = time.time()
    R = one__(a)
    print(a[0], round(time.time() - t, 1), 's', file=sys.stderr, flush=True)
    return R


def one__(a):
    """Places the stages of one machine in the listed order; if one finds no place, also in the reverse order, and keeps the better result."""
    m, q, xs = a[:3]
    mem = lambda x: {i for v in x['_with'].values() for i in v} | {
        p['id']
        for p in q['parts']
        for i_ in x['items'].split(', ')
        if nm(p['name']) in [i_.strip().split(' + ')[0]] + ENV.get((m, i_.strip()), [])
    }
    gone = set().union(*map(mem, xs))
    hollow = {p['group'] for p in q['parts'] if not p['payload']} - {
        p['group'] for p in q['parts'] if not p['payload'] and p['id'] not in gone
    }
    own = lambda x: {p['group'] for p in q['parts'] if nm(p['name']) == x['items'].split(', ')[0].split(' + ')[0]}
    a = (m, q, sorted(xs, key=lambda x: not own(x) & hollow), *a[3:])
    bad = lambda R: (
        sum(r['unit'] == 'NONE' for r in R),
        sum(float(r['way_mm'] or 0) + float(r['outside_mm'] or 0) for r in R),
    )
    R = one_(a)
    if any(r['unit'] == 'NONE' or float(r['way_mm']) > 45 for r in R) and len(a[2]) > 1:
        R = min(R, one_((*a[:2], a[2][::-1], *a[3:])), key=bad)
    return R


def one_(a):
    m, q, xs, ext, K, taken = a
    out = []
    taken = list(taken)
    poses = q['poses'] or [{}]
    al = travels(q, None)[1]
    LO, HI = al[:, 0].min(0), al[:, 1].max(0)
    seen = {}
    held_in = C.defaultdict(list)
    prev = []
    mems = [
        set(x['_with'].get(i_, []))
        | {p['id'] for p in q['parts'] if nm(p['name']) in [i_.split(' + ')[0]] + ENV.get((m, i_), [])}
        for x in xs
        for i_ in (v.strip() for v in x['items'].split(', '))
    ]
    for x in xs:
        its = [i.strip() for i in x['items'].split(', ')]
        k = 'xyz'.index(x['dir'])
        st = float(x['stroke'])
        nd = sum((m, i_) not in RAIL_ONLY for i_ in its) if 'ganged' in x['note'] else 1  # motors that share the load
        real = {}  # carriage centres of the rails of this axis that already have their place
        like = ''  # both sides of a pair should get the same mechanism
        for it in its:
            st = float(x['stroke'])
            own = [p for p in q['parts'] if nm(p['name']) in [it.split(' + ')[0]] + ENV.get((m, it), [])]
            g = own[0]['group']
            olo = np.min([box(p)[0] for p in own], 0).astype(float)
            ohi = np.max([box(p)[1] for p in own], 0).astype(float)
            mem = set(x['_with'].get(it, [])) | {p['id'] for p in own}
            if g not in seen:
                seen[g] = travels(q, g)
            tv = np.array([(P.get(g) or [0, 0, 0])[:3] for P in poses], float)
            es = np.stack([ext[:, 0] - tv.max(0), ext[:, 1] - tv.min(0)], 1)
            es = es[~np.all((es[:, 0] < ohi - 0.5) & (es[:, 1] > olo + 0.5), 1)]
            reach = 460 + st
            near__ = lambda v: v[np.all((v[:, 0] < ohi + reach) & (v[:, 1] > olo - reach), 1)]
            ob = np.unique(
                near__(np.concatenate([loose(q, *seen[g], g)[~np.isin(seen[g][0], list(mem))], es])).round(1), axis=0
            )
            placed = near__(np.array([b for t in taken for b in swept(q, t, g)], float).reshape(-1, 2, 3))
            # the driven part: moves by the full stroke relative to the item, and is the nearest such part
            rel = {
                h: np.array([(P.get(h) or [0, 0, 0])[k] - (P.get(g) or [0, 0, 0])[k] for P in poses])
                for h in {p['group'] for p in q['parts']}
            }
            near = lambda p: float(
                np.linalg.norm(np.maximum(np.maximum(olo - box(p)[1], np.array(box(p)[0]) - ohi), 0))
            )
            mates = sorted(
                (
                    p
                    for p in q['parts']
                    if not p['payload']
                    and p['id'] not in {o['id'] for o in own}
                    and abs(np.ptp(rel[p['group']]) - st) < 6
                ),
                key=lambda p: (p['id'] not in mem, near(p)),
            )
            # the joint drawn between the stage and its moving neighbour says what it drives, and whether a middle stage lies between (telescopic)
            idx = {p['id']: p for p in q['parts']}
            oid = {p['id'] for p in own}
            near_g = [
                idx[i]['group']
                for S_ in (oid, mem)
                for l in q['links']
                if len(set(l['parts']) & S_) == 1
                for i in l['parts']
                if i not in S_ and i in idx and idx[i]['group'] != g and not idx[i]['payload']
            ]
            trav = lambda h_: float(np.ptp(rel[h_]))
            tele = ''
            pick_ = (
                next((h_ for h_ in near_g if abs(trav(h_) - st) < max(12, 0.09 * st)), None)
                if (m, k) not in TELE
                else None
            )
            half = next((h_ for h_ in near_g if 0.28 * st < trav(h_) < 0.72 * st), None)
            if (m, it) in TARGET:
                pick_ = TARGET[m, it]
                st = trav(pick_)
                mates = sorted((p for p in q['parts'] if p['group'] == pick_), key=near)
            elif half and (m, k) in TELE:
                tele = half
                full = st
                st = trav(half)
                pick_ = half
                mates = sorted((p for p in q['parts'] if p['group'] == half), key=near)
            mate = next((p for p in mates if p['group'] == pick_), None) or next(
                (p for p in mates if p['id'] not in mem), mates[0] if mates else None
            )
            MT = np.array(
                [
                    box(p)
                    for p in q['parts']
                    if mate
                    and p['group'] == mate['group']
                    and not p['payload']
                    and p['id'] not in {o_['id'] for o_ in own}
                ],
                float,
            ).reshape(-1, 2, 3)
            r_ = rel[mate['group']] if mate else np.zeros(1)
            mb = [np.array(v, float) for v in box(mate)] if mate else [olo, ohi]
            h = mate['group'] if mate else g
            tv_ = {g: tv, h: np.array([(P.get(h) or [0, 0, 0])[:3] for P in poses], float)}
            memo = {}

            def obs(home):
                if home not in memo:
                    T = tv_[home]
                    ids, B = travels(q, home) if home not in seen else seen[home]
                    seen[home] = ids, B
                    e = np.stack([ext[:, 0] - T.max(0), ext[:, 1] - T.min(0)], 1)
                    e = e[~np.all((e[:, 0] < ohi - 0.5) & (e[:, 1] > olo + 0.5), 1)]
                    tk = np.array([b for t in taken for b in swept(q, t, home)], float).reshape(-1, 2, 3)
                    B = np.concatenate([loose(q, ids, B, home, (g, h))[~np.isin(ids, list(mem))], e])
                    W_ = 260 + st
                    nr = lambda v: v[
                        np.all((v[:, 0] < np.maximum(ohi, mb[1]) + W_) & (v[:, 1] > np.minimum(olo, mb[0]) - W_), 1)
                    ]
                    B = outer(nr(B))
                    memo[home] = outer(
                        np.concatenate([carves(B, [p for p in own if p['group'] == g]) if home == g else B, nr(tk)])
                    )
                return memo[home]

            rng = lambda a_, b_: (float((R_(a_) - R_(b_)).min()), float((R_(a_) - R_(b_)).max()))
            R_ = lambda a_: np.array([(P.get(a_) or [0, 0, 0])[k] for P in poses], float)
            rels = {(a_, b_): rng(a_, b_) for a_, b_ in ((g, h), (h, g))}
            open_ = tele if tele and not guide(m, x, it) else ''
            mid_ = [{p['id'] for p in q['parts'] if p['group'] == open_ and not p['payload']}] if open_ else []
            gone_ = set().union(*mems, *mid_)
            same = mounts(
                q,
                gone_,
                held_in,
                joined(q, mems),
                {g: own[0]['id'], h: mate['id'] if mate else own[0]['id']},
                open_,
                float(x['force_N'] or 0) / nd + 9.81 * float(x['moved_kg'] or 0) / nd + 10,
            )
            force_ = float(x['force_N'] or 0)
            ratio = full / st if tele else 1.0
            ldc = {}
            offs = [
                np.mean([p['centre'] for p in q['parts'] if nm(p['name']) == j_.split(' + ')[0]], 0)
                - np.mean([p['centre'] for p in q['parts'] if nm(p['name']) == it.split(' + ')[0]], 0)
                for j_ in its
                if j_ != it and j_ not in real
            ]
            tight = 1.15 if offs else 1.0

            def hold(cc, turn, face, name, limit=1 / moments.NEED, unit=''):
                """Can this carriage carry the tilting moment, at this place, with twice the load in hand?"""
                f_ = g if turn else h
                R = moments.rating(unit, name)
                if f_ not in ldc:
                    ldc[f_] = moments.loads(q, m, h, g, f_, k, ratio)
                return (
                    R is not None
                    and moments.use(
                        ldc[f_],
                        force_,
                        [cc] + [cc + v for v in offs] + list(real.values()),
                        0,
                        face,
                        k,
                        R,
                        moments.PAIR.get(name, 0.0),
                    )[0]
                    <= limit / tight
                )

            def reach_ok(best_, sp_):
                L_ = solids_(None, best_, sp_, k, g, h, (r_.max() + r_.min()) / 2)
                if best_:
                    c_ = next(v for v in L_ if v['role'] == 'carriage')
                    return hold(
                        (np.array(c_['lo']) + np.array(c_['hi'])) / 2, 0, c_['faces'][0][0], '', unit=best_[1]['name']
                    ) and reach_(L_)
                return reach_(L_)

            def reach_(L_):
                if L_:
                    L_[0]['rel'] = rels
                v_ = access(L_, obs, same, k)
                L_ and L_[0].pop('rel')
                return v_ and (
                    not any(s_['role'] not in ('rail', 'carriage') for s_ in L_)
                    and (m, it) not in RAIL_ONLY
                    or still(q, prev, L_)
                )  # a guide alone is only a first look

            ob = outer(np.concatenate([carves(outer(ob), [p for p in own if p['group'] == g]), placed]))
            best = None
            o = [i for i in range(3) if i != k]
            brake = x['brake'] in ('brake', 'self-locking')
            cand = []
            info = []
            mine_ = [
                K_ for K_ in K if x['axis'] in (K_.get('only') or '').split()
            ]  # a slimmer unit kept for the few axes where the standard one leaves no room for its brackets
            for K_ in mine_ or [K_ for K_ in K if not K_.get('only')]:
                L = next((v for v in K_['rails'] if v[1] >= st + 4), None)
                D = drive(K_, x, st, nd) if L else None
                if not D or D[4] * 2.8 > K_['C_N']:
                    continue  # screw rated for at least 2.8 times the load: 22 million turns
                fit_ = {f_: hold((olo + ohi) / 2, 0, f_, '', 0.8, K_['name']) for f_ in o}
                if not any(fit_.values()):
                    continue
                M = MB[D[0]]
                Lu = L[0] + K_['ends']
                slack = L[1] - st
                mid = (mb[0][k] + mb[1][k]) / 2 + (r_.max() + r_.min()) / 2
                info.append((K_, L, D, M[8], M[10] if brake else M[9]))  # mid: centre of the carriage travel
                own_ = (olo[k] + ohi[k]) / 2
                m2 = (r_.max() + r_.min()) / 2
                at_ = [own_, own_ + max((ohi - olo)[k] - Lu, 0) / 2, own_ - max((ohi - olo)[k] - Lu, 0) / 2] + [
                    (t[0, k] + t[1, k]) / 2 + m2 for t in MT
                ]
                at_ = [
                    v for i_, v in enumerate(at_) if all(abs(v - w) > 4 for w in at_[:i_]) and abs(v - own_) < 150 + st
                ]
                along = np.array(
                    sorted(
                        {round(v + d, 1) for v in at_[:9] for d in ((-slack / 2, 0, slack / 2) if slack > 8 else (0,))}
                    )
                )
                for wa, ha in (o, o[::-1]):  # width along one cross axis, height along the other
                    if not fit_[ha]:
                        continue
                    s = np.zeros(3)
                    s[k], s[wa], s[ha] = Lu, K_['W'], K_['H']
                    ax = [
                        np.unique(
                            np.concatenate(
                                [
                                    np.linspace(olo[a] - s[a] / 2, ohi[a] + s[a] / 2, 11),
                                    [olo[a] + s[a] / 2, ohi[a] - s[a] / 2],
                                ]
                            )
                        )
                        for a in (wa, ha)
                    ]
                    G = np.stack(np.meshgrid(along, *ax, indexing='ij'), -1).reshape(-1, 3)
                    ce = np.zeros((len(G), 3))
                    ce[:, k], ce[:, wa], ce[:, ha] = G.T
                    ce = ce[clear(ce - s / 2, ce + s / 2, ob)]
                    if not len(ce):
                        continue
                    u0, u1 = ce - s / 2, ce + s / 2
                    ins = np.prod(np.clip(np.minimum(u1, ohi) - np.maximum(u0, olo), 0, None), 1) / np.prod(s)
                    far = np.maximum(np.maximum(LO - u0 - tv.min(0), u1 + tv.max(0) - HI), 0).max(1)
                    for up in (1, -1):  # which way the carriage faces
                        if (m, it) in FACE and FACE[m, it] != '-+'[up > 0] + 'xyz'[ha]:
                            continue
                        top = u1[:, ha] if up > 0 else u0[:, ha]
                        c0, c1 = u0.copy(), u1.copy()
                        c0[:, k] = ce[:, k] - m2 - K_['carriage'] / 2 - slack / 2
                        c1[:, k] = ce[:, k] - m2 + K_['carriage'] / 2 + slack / 2
                        c0[:, ha] = top - 1
                        c1[:, ha] = top + 1
                        way = near_(c0, c1, MT) if mate else np.zeros(len(ce))
                        sp = (
                            far * 0.5
                            + way
                            + (1 - ins) * 40
                            + K_['rank']
                            + (30 if like and like != K_['name'] else 0)
                            + D[5]
                            + np.maximum(way - SMALL, 0) * 3
                        )
                        n = len(ce)
                        cand.append(
                            np.column_stack(
                                [sp, np.full(n, len(info) - 1), np.full(n, up), np.full(n, ha), u0, u1, way, ins]
                            )
                        )
            if (
                cand
            ):  # cheapest first; sp is a lower bound of the final score, so the search may stop early and still be exact
                cand = np.concatenate(cand)
                cand = cand[np.argsort(cand[:, 0], kind='stable')]
                F, ML, FL = (np.array([v[i] if i != 0 else v[0]['flange'] for v in info], float) for i in (3, 4, 0))
                for i0 in range(0, len(cand), 256):
                    c = cand[i0 : i0 + 256]
                    if best and c[0, 0] >= best[0]:
                        break
                    q_ = c[:, 1].astype(int)
                    f, ml, fl = F[q_], ML[q_], FL[q_]
                    u0, u1 = c[:, 4:7], c[:, 7:10]
                    ce = (u0 + u1) / 2
                    for e, w_, z in [(e, None, 0) for e in (1, -1)] + [
                        (e, w_, z) for e in (1, -1) for w_ in o for z in (1, -1)
                    ]:
                        ends = u1[:, k] if e > 0 else u0[:, k]
                        mlo, mhi = ce - f[:, None] / 2, ce + f[:, None] / 2
                        far = ends + e * (fl + ml) if w_ is None else ends - e * ml
                        mlo[:, k], mhi[:, k] = np.minimum(ends, far), np.maximum(ends, far)
                        al_, ah_ = np.minimum(u0, mlo), np.maximum(u1, mhi)
                        if w_ is not None:
                            sg_ = side(u1[:, w_] - u0[:, w_], f)
                            b0 = u1[:, w_] + sg_ if z > 0 else u0[:, w_] - sg_ - f
                            mlo[:, w_], mhi[:, w_] = b0, b0 + f
                            al_, ah_ = np.minimum(u0, mlo), np.maximum(u1, mhi)
                            clo, chi = al_.copy(), ah_.copy()
                            far = ends + e * COVER
                            clo[:, k], chi[:, k] = np.minimum(ends, far), np.maximum(ends, far)
                            al_, ah_ = np.minimum(al_, clo), np.maximum(ah_, chi)
                        over = np.maximum(np.maximum(LO - al_ - tv.min(0), ah_ + tv.max(0) - HI), 0).max(1)
                        far = np.maximum(np.maximum(LO - u0 - tv.min(0), u1 + tv.max(0) - HI), 0).max(1)
                        sc = c[:, 0] + (over - far) * 0.5 + (0 if w_ is None else 6)
                        t_ = np.flatnonzero(sc < (best[0] if best else 1e9))
                        if not len(t_):
                            continue
                        t_ = t_[clear(mlo[t_], mhi[t_], ob)]
                        if w_ is not None and len(t_):
                            t_ = t_[clear(clo[t_], chi[t_], ob)]
                        if not len(t_):
                            continue
                        for i in t_[np.argsort(sc[t_])][:24]:
                            K_, L, D = info[q_[i]][:3]
                            b_ = (
                                float(sc[i]),
                                K_,
                                L,
                                D,
                                (None, e, w_, z),
                                u0[i].copy(),
                                u1[i].copy(),
                                mlo[i].copy(),
                                mhi[i].copy(),
                                None if w_ is None else (clo[i].copy(), chi[i].copy()),
                                float(c[i, 10]),
                                float(c[i, 11]),
                                float(over[i]),
                                int(c[i, 2]),
                                'xyz'[int(c[i, 3])],
                            )
                            if reach_ok(b_, None):
                                best = b_
                                break
            sp = None
            CUR[0] = FACE.get((m, it), '')
            if (m, it) in RAIL_ONLY or bool(guide(m, x, it)):
                best = None
            if mate and (best is None or best[10] > SMALL or best[12] > 40):
                sp = split(
                    q,
                    x,
                    st,
                    nd,
                    k,
                    g,
                    h,
                    olo,
                    ohi,
                    mb,
                    MT,
                    obs,
                    r_,
                    tv_,
                    (LO, HI),
                    brake,
                    bool(guide(m, x, it)),
                    (m, it) in RAIL_ONLY,
                    lambda s_: reach_ok(None, s_),
                    hold=hold,
                    like=like,
                )
                if not sp and not best:  # nothing with a reachable mount among the best few: look much further
                    TOP[0] = 400
                    sp = split(
                        q,
                        x,
                        st,
                        nd,
                        k,
                        g,
                        h,
                        olo,
                        ohi,
                        mb,
                        MT,
                        obs,
                        r_,
                        tv_,
                        (LO, HI),
                        brake,
                        bool(guide(m, x, it)),
                        (m, it) in RAIL_ONLY,
                        lambda s_: reach_ok(None, s_),
                        60,
                        hold,
                        like,
                    )
                    TOP[0] = 10
                if not sp and not best:  # last: let the guide hold on to the screw line or motor of its own stage
                    STRICT[0] = False
                    sp = split(
                        q,
                        x,
                        st,
                        nd,
                        k,
                        g,
                        h,
                        olo,
                        ohi,
                        mb,
                        MT,
                        obs,
                        r_,
                        tv_,
                        (LO, HI),
                        brake,
                        bool(guide(m, x, it)),
                        (m, it) in RAIL_ONLY,
                        lambda s_: reach_ok(None, s_),
                        hold=hold,
                        like=like,
                    )
                    STRICT[0] = True
                if sp and best and sp[0] > best[0]:
                    sp = None
            r = dict(
                machine=m,
                axis=x['axis'],
                item=it,
                stroke=round(st, 1),
                load_N='',
                drawn_mm='x'.join(f'{v:.0f}' for v in ohi - olo),
                unit='NONE',
                maker='',
                part_number='',
                rail_mm='',
                unit_stroke='',
                lead='',
                motor='',
                rpm='',
                torque_SF='',
                peak_SF='',
                arrangement='',
                centre='',
                box='',
                motor_centre='',
                motor_box='',
                cover_centre='',
                cover_box='',
                carriage_faces='',
                drives=mate['name'] if mate else '',
                way_mm='',
                inside='',
                outside_mm='',
                source_url='',
                rail='',
                line='',
                pieces='',
            )
            if best:
                _, K_, L, D, arr, u0, u1, m0, m1, cv, way, ins, ou, up, ha = best
                c = lambda a, b: ' '.join(f'{v:.1f}' for v in (a + b) / 2)
                z = lambda a, b: 'x'.join(f'{v:.1f}' for v in b - a)
                r.update(
                    load_N=round(D[4]),
                    unit=K_['name'],
                    maker=K_['maker'],
                    part_number=L[2],
                    rail_mm=L[0],
                    unit_stroke=L[1],
                    lead=K_['lead'],
                    motor=D[0],
                    rpm=D[1],
                    torque_SF=D[2],
                    peak_SF=D[3],
                    arrangement='motor on the end' if arr[2] is None else 'motor folded beside it, 1:1 belt',
                    centre=c(u0, u1),
                    box=z(u0, u1),
                    motor_centre=c(m0, m1),
                    motor_box=z(m0, m1),
                    carriage_faces=('+' if up > 0 else '-') + ha,
                    way_mm=round(way, 1),
                    inside=round(ins, 2),
                    outside_mm=round(ou, 1),
                    source_url=K_['source_url'],
                )
                if cv:
                    r.update(cover_centre=c(*cv), cover_box=z(*cv))
                taken += [
                    dict(centre=[float(v) for v in (a + b) / 2], size=[float(v) for v in b - a], group=g)
                    for a, b in [(u0, u1), (m0, m1)] + ([cv] if cv else [])
                ]
            if sp:
                B, F_ = sp[1:]
                D = F_['D']
                c = lambda v: ' '.join(f'{t:.1f}' for t in (v[1] + v[2]) / 2)
                z = lambda v: 'x'.join(f'{t:.1f}' for t in v[2] - v[1])
                r.update(
                    load_N=round(D[4]),
                    unit=(
                        ('rail and ' if not guide(m, x, it) else '') + F_['kind']
                        if F_['kind'] != 'rail only'
                        else 'rail only'
                    ),
                    maker='made here',
                    part_number='',
                    rail_mm=round(st + 8 + next(t[3] for t in RAIL if t[0] == F_['rail']), 1),
                    unit_stroke=round(st, 1),
                    lead=F_['lead'],
                    motor=D[0],
                    rpm=D[1],
                    torque_SF=D[2],
                    peak_SF=D[3],
                    arrangement=F_['arr'],
                    centre='',
                    box='',
                    motor_centre=c(B['motor']) if 'motor' in B else '',
                    motor_box=z(B['motor']) if 'motor' in B else '',
                    cover_centre='',
                    cover_box='',
                    carriage_faces=F_['face'],
                    way_mm=F_['way'],
                    inside='',
                    outside_mm=F_['out'],
                    source_url='',
                    rail='' if bool(guide(m, x, it)) else F_['rail'] + (' rail travels' if F_['turn'] else ''),
                    line=F_['line'],
                    pieces=' | '.join(f'{a}: {v[0]}: {z(v)} @ {c(v)}' for a, v in B.items()),
                )
                taken += [
                    dict(centre=[float(t) for t in (v[1] + v[2]) / 2], size=[float(t) for t in v[2] - v[1]], group=v[0])
                    for v in B.values()
                ]
            r['telescopic'] = f'{full:.0f}, middle stage {tele}' if tele else ''
            r['_tele'] = tele
            r['guided_by'] = guide(m, x, it) or ''
            r['_solids'] = solids_(r, best, sp, k, g, mate['group'] if mate else g, (r_.max() + r_.min()) / 2)
            r['_mem'] = sorted(mem)
            r['_k'] = k
            r['_g'] = g
            r['_h'] = h
            r['_ratio'] = ratio
            r['_beam'] = round(same.F, 1)
            out.append(r)
            c_ = next((v for v in r['_solids'] if v['role'] == 'carriage'), None)
            real.update({it: (np.array(c_['lo']) + np.array(c_['hi'])) / 2} if c_ else {})
            like = (
                best[1]['name']
                if best and not sp
                else f"{sp[2]['kind']} {sp[2]['lead']}" if sp and sp[2]['kind'] in ('screw', 'rack') else like
            )
            r['_solids'] and note(q, prev, r['_solids'], obs, same, k, rels)
            if tele:
                out.append(
                    second(
                        r, q, x, m, k, tele, full, own, g, seen, ext, taken, poses, LO, HI, offs, mems, held_in, prev
                    )
                )
            keep(held_in, r['_solids'], same, open_)
    return out


# a stage too slim, too short or too long for a bought unit: a small rail with its carriage, and beside it a screw line or a rack, each placed on its own
BAR = 8  # aluminium bar behind each small rail
RAIL = [
    ('MGN5C', 12, 6 + BAR, 16, 540, 3),
    ('MGN7C', 17, 8 + BAR, 22.5, 980, 2),
    ('MGN9C', 20, 10 + BAR, 28.9, 1860, 0),
    ('MGN9H', 20, 10 + BAR, 39.9, 2550, 0.5),
    ('MGN12H', 27, 13 + BAR, 45.4, 3720, 0.5),
    ('MGN15H', 32, 16 + BAR, 58.8, 6370, 2),
    ('MGN7C pair', 17, 8 + BAR, 62.5, 1960, 3),
    ('MGN9C pair', 20, 10 + BAR, 78.9, 3720, 2),
    ('MGN12H pair', 27, 13 + BAR, 115.4, 7440, 3),
    ('MGN15H pair', 32, 16 + BAR, 148.8, 12740, 4),
]  # HIWIN: carriage width, height over rail with the bar, length of the carriage or of both on one plate, dynamic load N, rank
LINE = [
    ('8 x 5', 31, 5, 8, 58, 40, 500, 365, 1850),
    ('8 x 2', 28, 2, 8, 48, 40, 200, 500, 2177),
    ('8 x 10', 31, 10, 8, 54, 40, 700, 365, 2200),
    ('10 x 10', 40, 10, 10, 60, 40, 700, 550, 3300),
]  # screw line: section of nut flange and bearing blocks, lead, screw, nut and bearings along the screw, coupling and motor plate, mm/s, longest stroke, dynamic load N
GEARED = 67.5 + 26 + 3
PITCH = (
    21.0  # 5:1 gearbox, its shaft and a gap; back of the rack to the pinion's axis (module 1, 20 teeth, rack 12 high)
)
TOP = [10]
FAIL = ['']  # FAIL: the last body no bracket could reach
STRICT = [True]
FIX = lambda k: not k.startswith(
    ('slide', 'spin', 'rest', 'clamp', 'contact', 'carried', 'detent', 'captured', 'opposed', 'preloaded')
)


def find(par, i):
    par.setdefault(i, i)
    while par[i] != i:
        i = par[i]
    return i


def joined(q, mems):
    """Which parts the drawn design joined to one piece: the parent table. mems: the parts of each drawn stage, which was one bought unit."""
    P = {p['id']: p for p in q['parts']}
    old = {}
    for l in q['links']:
        a = [i for i in l['parts'] if i in P and not P[i]['payload']]
        for i, j in zip(a, a[1:]):
            if P[i]['group'] == P[j]['group'] and FIX(l['kind']):
                old[find(old, i)] = find(old, j)
    for mem in mems:
        by = C.defaultdict(list)
        [by[P[i]['group']].append(i) for i in sorted(mem) if i in P]
        for v in by.values():
            for i in v[1:]:
                old[find(old, v[0])] = find(old, i)
    return old


def mounts(q, gone, held_in, old, who, tele='', F=60.0):
    """same(group): what a body of this group can be bolted to: the drawn parts that stay, and the stages placed before. same.base(group): nothing of the piece that this
    stage belongs to is left, so its first rail or unit is the piece. who: a drawn part of the piece for each group. tele: the middle stage, which second() proves.
    """
    par = {p['id']: p for p in q['parts']}
    stay = C.defaultdict(list)
    [stay[p['group']].append(p) for p in q['parts'] if not p['payload'] and p['id'] not in gone]
    memo = {}

    def same(home):
        if home not in memo:
            memo[home] = np.array([box(p) for p in stay[home]] + [b for b, _ in held_in[home]], float).reshape(-1, 2, 3)
        return memo[home]

    pc = lambda home: find(old, who[home]) if who.get(home) in par else None
    seen_ = {}

    def base(home):  # as it was when this stage was placed
        if home not in seen_:
            seen_[home] = not any(find(old, p['id']) == pc(home) for p in stay[home]) and not any(
                c == pc(home) for _, c in held_in[home]
            )
        return seen_[home]

    same.base = base
    same.F = F
    same.tele = tele
    same.piece = pc
    return same


def bodies(q, L, home):
    """The room these bodies of a stage take up over all moves, seen from one group."""
    return np.array(
        [
            b
            for s in L
            for b in swept(
                q,
                dict(
                    centre=[(a + b) / 2 for a, b in zip(s['lo'], s['hi'])],
                    size=[b - a for a, b in zip(s['lo'], s['hi'])],
                    group=s['group'],
                ),
                home,
            )
        ],
        float,
    ).reshape(-1, 2, 3)


def still(q, prev, L):
    """Can every stage placed before still be bolted on when these bodies stand there too? prev: what note() kept."""
    lo, hi = np.min([s['lo'] for s in L], 0), np.max([s['hi'] for s in L], 0)
    for v in prev:
        if not all(
            np.min([s['lo'] for s in v['L']], 0)[i] < hi[i] + 250
            and np.max([s['hi'] for s in v['L']], 0)[i] > lo[i] - 250
            for i in range(3)
        ):
            continue
        memo = {}

        def obs_(home, v=v, memo=memo):
            if home not in memo:
                memo[home] = np.concatenate([v['obs'][home], bodies(q, L, home)])
            return memo[home]

        T = [dict(s) for s in v['L']]
        T[0]['rel'] = v['rel']
        if not access_(T, obs_, v['same'], v['k']):
            FAIL[0] = 'takes the way of an earlier stage'
            return False
    return True


def note(q, prev, L, obs, same, k, rel):
    """Keeps what this stage saw when it was placed, and shows its bodies to the stages before it."""
    for v in prev:
        v['obs'] = {h: np.concatenate([o, bodies(q, L, h)]) for h, o in v['obs'].items()}
    prev.append(
        dict(L=[dict(s) for s in L], obs={h: obs(h).copy() for h in {s['group'] for s in L}}, same=same, k=k, rel=rel)
    )
    [(same(h), same.base(h)) for h in prev[-1]['obs']]


def keep(held_in, L, same, tele=''):
    """Notes the bodies of a placed stage as something the later ones can hold on to. Of a rail only the bar behind it."""
    for s in L:
        if (
            not s['faces']
            or s['group'] == tele
            or s['role'] in ('belt clamp', 'gearbox', 'fixed block', 'free block', 'pulley block')
        ):
            continue
        b = np.array([s['lo'], s['hi']], float)
        if s['role'] == 'rail':
            h_, u_ = s['faces'][0]
            b[(0, h_) if u_ > 0 else (1, h_)] = b[1, h_] - 8 if u_ > 0 else b[0, h_] + 8
        held_in[s['group']].append((b, same.piece(s['group'])))


def access(L, obs, same, k):
    """access_(), but first for the guide and its carriage alone, once for each place: most places fail there, whatever the motor does."""
    if STRICT[0]:
        G_ = [s for s in L if s['role'] in ('rail', 'unit', 'carriage')]
        key = tuple((s['role'], s['group'], *s['lo'], *s['hi'], *s['faces'][0]) for s in G_)
        pre = obs.__dict__.setdefault('pre', {})
        if key not in pre:
            G_ and L[0].get('rel') and G_[0].setdefault('rel', L[0]['rel'])
            pre[key] = access_(G_, obs, same, k) or FAIL[0]
        if pre[key] is not True:
            FAIL[0] = pre[key]
            return False
        if len(G_) == len(L):
            return True
    return access_(L, obs, same, k)


LONG = ('rail', 'unit', 'rack')
BEND = 0.1  # bodies that must not bend more than this between or beyond their supports, mm
BAR_AL = 300.0  # mm: a longer rail lies on a drawn steel flat instead of an aluminium bar, three times as stiff at the same price
STEEL = {
    12: (5, 3.6),
    17: (7, 4.8),
    20: (9, 6.5),
    27: (12, 8),
    32: (15, 10),
}  # carriage width: width and height of the steel rail on its aluminium bar


def spans(s, k):
    """Where along a body a bracket may take hold: the axis, and the pieces of it to look at."""
    if s.get('zone'):
        a, lo, hi = s['zone']
        return a, [(lo, hi)]
    lo, hi = s['lo'][k], s['hi'][k]
    n = hi - lo
    return k, (
        [(lo + n * i / 4, lo + n * (i + 1) / 4) for i in range(4)] if s['role'] in LONG and n >= 120 else [(lo, hi)]
    )


def zones_(s, k):
    """The same for a bar that runs further: both ends of a long body, or all of a short one."""
    a, c = spans(s, k)
    lo, hi = c[0][0], c[-1][1]
    return a, [(lo, hi)] if len(c) == 1 else [(lo, lo + (hi - lo) * 0.4), (hi - (hi - lo) * 0.4, hi)]


def beam(s, k, sup, F):
    """Largest bending in mm of a long body that is held on these stretches, with this force in N at the worst place: past the last support, or half way between two."""
    d = np.array(s['hi'], float) - np.array(s['lo'], float)
    x = sorted(v for i, v in enumerate(d) if i != k)
    if s['role'] == 'unit':
        EI = 206e3 * (x[0] * x[1] ** 3 - (x[0] - 10) * (x[1] - 6) ** 3) / 36
    elif s['role'] == 'rack':
        tall = max(v for i, v in enumerate(d) if i != k)
        EI = 206e3 * (1000.0 if tall < 13 else x[0] * (tall - 2) ** 3 / 12)
        F = 0.36 * F + 5  # only the force that pushes the teeth apart bends it, tan 20 degrees of the drive force
    else:
        h_ = s['faces'][0][0]
        wd = next(d[i] for i in range(3) if i not in (k, h_))
        a, b = STEEL[int(round(wd))]
        bar = d[h_] - (6 if wd < 13 else 8 if wd < 18 else 10 if wd < 21 else 13 if wd < 28 else 16)
        Eb = 206e3 if d[k] > BAR_AL else 69e3
        E1, E2, y = Eb * wd * bar, 206e3 * a * b, (bar + b) / 2
        EI = Eb * wd * bar**3 / 12 + 206e3 * a * b**3 / 12 + E1 * E2 / (E1 + E2) * y * y
    v = sorted(sup)
    lo, hi = s['lo'][k], s['hi'][k]
    out = max(v[0][0] - lo, hi - max(b for _, b in v), 0.0)
    gap = 0.0
    end = v[0][1]
    for a, b in v[1:]:
        gap = max(gap, a - end)
        end = max(end, b)
    return max(F * out**3 / 3, F * gap**3 / 48) / EI


def access_(L, obs, same, k):
    """True if every body of the stage can be bolted on: it lies right beside a part of its group, or a bar can run from it to such a part or to a body that holds on already.
    Long bodies need this at enough places that they do not bend."""
    held, wait = [], []  # bodies that surely hold on to something, and those that still need a way
    for s in L:
        if not s['faces'] or s['group'] == same.tele:
            continue
        B = np.array([s['lo'], s['hi']], float)
        ob = obs(s['group'])
        add = []
        for t in L:
            if (
                t is s
                or t['role'] in ('rail', 'unit')
                and s['role'] == 'carriage'
                or s['role'] in ('rail', 'unit')
                and t['role'] == 'carriage'
            ):
                continue
            b = np.array([t['lo'], t['hi']], float)
            if t['group'] != s['group']:
                d = L[0]['rel'].get((t['group'], s['group']), (0, 0))
                b[0, k] += min(d[0], 0)
                b[1, k] += max(d[1], 0)
            add.append(b)
        ob = np.concatenate([ob, np.array(add).reshape(-1, 2, 3)])
        ok = False
        near = []
        kz, cut = spans(s, k)
        long_ = len(cut) > 1
        T = same(s['group'])
        for ax, sd in faces_(s, k):
            for c0, c1 in (cut if ax != kz else cut[:1]):
                b = B.copy()
                if ax != kz:
                    b[0, kz], b[1, kz] = c0 + 0.1, c1 - 0.1
                if s['role'] == 'rail' and (ax, sd) != tuple(s['faces'][0]):
                    h_, u_ = s['faces'][0]
                    b[0, h_], b[1, h_] = (b[1, h_] - 8, b[1, h_]) if u_ > 0 else (b[0, h_], b[0, h_] + 8)
                b[0, ax], b[1, ax] = (B[1, ax] + 0.5, B[1, ax] + 6) if sd > 0 else (B[0, ax] - 6, B[0, ax] - 0.5)
                if not ok and clear(b[None, 0], b[None, 1], ob)[0]:
                    ok = True
                if not len(T):
                    continue
                c = b.copy()
                c[0, ax], c[1, ax] = (B[1, ax] - 0.5, B[1, ax] + 14) if sd > 0 else (B[0, ax] - 14, B[0, ax] + 0.5)
                w = np.minimum(c[1], T[:, 1]) - np.maximum(c[0], T[:, 0])
                j = [i for i in range(3) if i != ax]
                hit = (w[:, ax] > 0) & (w[:, j].min(1) >= 6) & (w[:, j].prod(1) >= 100)
                for t in T[hit]:  # the slot up to that part must be free
                    d = np.array([np.maximum(b[0], t[0]), np.minimum(b[1], t[1])])
                    d[0, ax], d[1, ax] = (B[1, ax], t[0, ax]) if sd > 0 else (t[1, ax], B[0, ax])
                    if d[1, ax] - d[0, ax] < 0.6 or clear(d[None, 0], d[None, 1], ob)[0]:
                        ok = True
                        near.append((max(b[0, k], t[0, k]), min(b[1, k], t[1, k])))
                        break
                if near and not long_:
                    break
            if near and not long_:
                break
        if not ok:
            FAIL[0] = s['role'] + ' ' + s['group']
            return False
        if (
            s['role'] in ('rail', 'unit')
            and same.base(s['group'])
            and not any(t['group'] == s['group'] for t in held)
            or near
            and (not long_ or beam(s, k, near, same.F) <= BEND)
        ):
            held.append(s)
        else:
            wait.append((s, B, ob, near))
    while wait:
        ok = next((v for v in wait if way_(*v, held, same, k)), None)
        if not ok:
            FAIL[0] = 'way ' + wait[0][0]['role'] + ' ' + wait[0][0]['group']
            return False
        held.append(ok[0])
        wait = [v for v in wait if v is not ok]
    return True


def way_(s, B, ob, near, L, same, k):
    """Not enough of the group lies right beside this body: do the held bodies of the stage, or bars to anything of the group, carry the rest? Uses the free space that joins.py builds the brackets in."""
    import joins

    T = [np.array(t, float) for t in same(s['group'])]
    sup = list(near)
    kz, zones = zones_(s, k)
    long_ = len(zones) > 1
    good = lambda: bool(sup) and (not long_ or beam(s, k, sup, same.F) <= BEND)
    for t in L:  # lies right against it, or up to 14 mm away with a free slot between
        if t is s or t['group'] != s['group'] or not t['faces']:
            continue
        b = np.array([t['lo'], t['hi']], float)
        if t['role'] == 'rail':
            i, d = t['faces'][0]
            b[(0, i) if d > 0 else (1, i)] = b[1, i] - 8 if d > 0 else b[0, i] + 8
        for ax, sd in faces_(s, k):
            d = np.array([np.maximum(B[0], b[0]), np.minimum(B[1], b[1])])
            d[0, ax], d[1, ax] = (B[1, ax], b[0, ax]) if sd > 0 else (b[1, ax], B[0, ax])
            w = np.delete(d[1] - d[0], ax)
            if (
                -0.6 < d[1, ax] - d[0, ax] <= 14
                and w.min() >= 6
                and w.prod() >= 100
                and (d[1, ax] - d[0, ax] < 0.6 or clear(d[None, 0], d[None, 1], ob)[0])
            ):
                sup.append((d[0, k], d[1, k]))
                break
        if t['role'] in ('pinion', 'cover'):
            continue
        i, d = t['faces'][0]
        b = np.array([t['lo'], t['hi']], float)
        b[0, i], b[1, i] = (b[1, i], b[1, i] + 6) if d > 0 else (b[0, i] - 6, b[0, i])
        T.append(b)  # or to the bracket on another body of this stage that holds on already
    if good():
        return True
    bar = B.copy()
    if s['role'] == 'rail':
        h_, u_ = s['faces'][0]
        bar[0, h_], bar[1, h_] = (B[1, h_] - 8, B[1, h_]) if u_ > 0 else (B[0, h_], B[0, h_] + 8)
    F = faces_(s, k)
    key0 = (
        s['role'],
        s['group'],
        tuple(np.round(B, 1).ravel()),
        tuple(sorted(tuple(np.round(t, 1).ravel()) for t in T)),
        len(ob),
        round(float(ob.sum()), 1),
    )
    joins.REACH[0] = 90.0
    for z in zones:
        if long_ and any(b > z[0] and a < z[1] for a, b in sup):
            continue
        key = (*key0, z)
        if key not in WAY:
            if len(WAY) > 20000:
                WAY.clear()
            WAY[key] = way__(s, B, T, ob, F, bar, [z], kz)
        if WAY[key]:
            sup.append((sum(z) / 2 - 10, sum(z) / 2 + 10))
        elif not long_:
            break
    joins.REACH[0] = 110.0
    return good()


WAY = {}


def way__(s, B, T, ob, F, bar, zones, k):
    import joins

    for w in ((14.0, 14.0, 6.0), (14.0, 6.0, 14.0), (6.0, 14.0, 14.0), (9.0, 9.0, 9.0)):
        if joins.linked(B, F[:1] if s['role'] == 'rail' else F, T, ob, w, zones, k) or (
            s['role'] == 'rail' and joins.linked(bar, F[1:], T, ob, w, zones, k)
        ):
            return True
    return False


def faces_(s, k):
    """The faces a bracket may use: the bar behind a small rail and the body of a rack are made or drilled here, so their sides count too."""
    if s['role'] == 'rail':
        return [tuple(s['faces'][0])] + [(i, d) for i in range(3) if i != s['faces'][0][0] for d in (1, -1)]
    if s['role'] == 'rack':
        return [tuple(s['faces'][0])] + [(i, d) for i in range(3) if i not in (k, s['faces'][0][0]) for d in (1, -1)]
    return [tuple(f) for f in s['faces']]


def near_(lo, hi, T):
    """Shortest way from each box (rows) to any of the boxes T."""
    out = np.full(len(lo), 1e9)
    for t in T:
        out = np.minimum(out, np.linalg.norm(np.maximum(np.maximum(t[0] - hi, lo - t[1]), 0), axis=1))
    return out


def snap(a, b, size, ob, i, step, mid, most=64):
    """Places to try along one axis for a body of this size: an even grid from a to b, and every place where the body just touches something."""
    f = np.concatenate([ob[:, 0, i] - size / 2, ob[:, 1, i] + size / 2])
    f = np.round(f[(f >= a) & (f <= b)], 1)
    f = f[np.unique(np.round(f * 2), return_index=True)[1]]
    f = f[np.argsort(abs(f - mid))][:most]
    return np.unique(np.concatenate([np.arange(a, b + 0.1, step), f]))


def spread(best, n, step=8, ok=lambda r: True):
    """The n best rows that pass this test, none within one step of a better one."""
    out = []
    for r in best:
        if all(np.abs(r[1] - t[1]).max() > step or r[-1] != t[-1] or r[3] != t[3] for t in out) and ok(r):
            out.append(r)
        if len(out) == n:
            break
    return out


MOST = [30]  # places tried for a screw line along each axis, nearest first


def split(*a, **k):
    """split_(), and once more with every place along each axis if nothing was found."""
    r = split_(*a, **k)
    if r is None:
        MOST[0] = 120
        try:
            r = split_(*a, **k)
        finally:
            MOST[0] = 30
    return r


def split_(
    q,
    x,
    st,
    n,
    k,
    g,
    h,
    olo,
    ohi,
    mb,
    MT,
    obs,
    rel,
    tv,
    LIM,
    brake,
    guided=False,
    only=False,
    good=lambda sp: True,
    wide=14,
    hold=lambda *a: True,
    like='',
):
    """obs(group) gives the obstacles seen from that group. Returns the best set of rail, drive and motor: (score, dict of boxes with their group, facts)."""
    MT = (
        MT[near_(MT[:, 0], MT[:, 1], np.array([[olo - st * (np.arange(3) == k), ohi + st * (np.arange(3) == k)]])) < 90]
        if len(MT)
        else MT
    )
    MT = MT if len(MT) else np.array([mb])
    mb = [np.maximum(MT[:, 0].min(0), olo - 60), np.minimum(MT[:, 1].max(0), ohi + 60)]
    o = [i for i in range(3) if i != k]
    LO, HI = LIM
    tot = float(x['moved_kg']) / n
    cent = (olo + ohi) / 2
    mc = (mb[0] + mb[1]) / 2
    rail = []
    mid = (rel.max() + rel.min()) / 2
    far = lambda lo, hi, T: np.maximum(np.maximum(LO - lo - T.min(0), hi + T.max(0) - HI), 0).max(-1)
    # rail on the item's side, carriage on the driven part (0), or the rail travels with the driven part and the carriage stands still (1)
    for name, Wc, Hc, Lc, Cd, rk in RAIL:
        if (float(x['force_N'] or 0) / n + tot * 9.81) * 3 > Cd or st + Lc + 8 > {'MGN5C': 250, 'MGN7C': 595}.get(
            name.split()[0], 1195
        ):
            continue
        for turn, home, oth in ((0, g, h), (1, h, g)):
            T = tv[home]
            ob = obs(home)
            Lr = st + Lc + 8
            a, b = (olo, ohi) if turn == 0 else (mb[0], mb[1])
            sl = max((ohi - olo)[k] - Lr, 0) / 2
            along = np.unique(
                np.round(
                    [cent[k], cent[k] - sl, cent[k] + sl]
                    + [
                        (t[0, k] + t[1, k]) / 2 + mid
                        for t in MT
                        if abs((t[0, k] + t[1, k]) / 2 + mid - cent[k]) < 150 + st
                    ][:12]
                    if turn == 0
                    else list(cent[k] - mid + np.linspace(-(ohi - olo)[k] / 2, (ohi - olo)[k] / 2, 5))
                )
            )
            for wa, ha in (o, o[::-1]):
                s = np.zeros(3)
                s[k], s[wa], s[ha] = Lr, Wc, Hc
                ax = [
                    snap(min(olo[i], mb[0][i]) - 24, max(ohi[i], mb[1][i]) + 24, s[i], ob, i, 6.0, cent[i], 40)
                    for i in (wa, ha)
                ]
                G = np.stack(np.meshgrid(along, *ax, indexing='ij'), -1).reshape(-1, 3)
                ce = np.zeros((len(G), 3))
                ce[:, k], ce[:, wa], ce[:, ha] = G.T
                lo, hi = ce - s / 2, ce + s / 2
                for up in (
                    1,
                    -1,
                ):  # the side the carriage faces: towards the driven part, or towards the drawn place if the rail travels
                    if CUR[0] and CUR[0] != '-+'[up > 0] + 'xyz'[ha]:
                        continue
                    l_, h_ = lo.copy(), hi.copy()
                    f_ = hi[:, ha] if up > 0 else lo[:, ha]
                    b_ = lo[:, ha] if up > 0 else hi[:, ha]
                    l_[:, ha], h_[:, ha] = f_ - 1, f_ + 1
                    c_ = ce[:, k] - mid if turn == 0 else ce[:, k] + mid
                    l_[:, k], h_[:, k] = c_ - Lc / 2, c_ + Lc / 2
                    l2, h2 = lo.copy(), hi.copy()
                    l2[:, ha], h2[:, ha] = b_ - 1, b_ + 1
                    IT = np.array([[olo, ohi]])
                    w, v = (
                        (near_(l_, h_, MT), near_(l2, h2, IT)) if turn == 0 else (near_(l2, h2, MT), near_(l_, h_, IT))
                    )
                    sc = w + v + rk + 14 * turn + far(lo, hi, T) * 0.5
                    order = np.argsort(sc, kind='stable')[:8000]
                    ok = order[clear(lo[order], hi[order], ob)]
                    n_ = 0
                    for i in ok[:400]:
                        cc = np.zeros(3)
                        cc[k] = c_[i]
                        cc[wa] = ce[i][wa]
                        cc[ha] = f_[i] - 3 * up
                        if not hold(cc, turn, ha, name):
                            continue
                        n_ += 1
                        if n_ > 40:
                            break
                        rail.append(
                            (
                                float(sc[i]),
                                ce[i],
                                s.copy(),
                                home,
                                turn,
                                name,
                                float(w[i] + v[i]),
                                ('+' if up > 0 else '-') + 'xyz'[ha],
                            )
                        )
    if guided:
        rail = [(0.0, cent, np.zeros(3), g, 0, 'MGN5C', 0.0, '+' + 'xyz'[o[0]])]
    rail.sort(key=lambda r: r[0])
    rail = spread(
        rail,
        wide,
        ok=lambda r: guided
        or not STRICT[0]
        or good(
            (
                0.0,
                dict(rail=(r[3], r[1] - r[2] / 2, r[1] + r[2] / 2)),
                dict(kind='rail only', rail=r[5], turn=r[4], face=r[7]),
            )
        ),
    )
    best = None
    if only == 2:
        return rail
    if only and rail:
        rs, rc, rz, rhome, turn, rname, rway, face = rail[0]
        return (
            rs,
            dict(rail=(rhome, rc - rz / 2, rc + rz / 2)),
            dict(
                kind='rail only',
                rail=rname,
                turn=turn,
                line='',
                lead='',
                D=('', '', '', '', 0),
                way=round(rway, 1),
                out=0.0,
                arr='runs with the other rail',
                face=face,
            ),
        )
    for rs, rc, rz, rhome, turn, rname, rway, face in rail:
        block = np.array([rc - rz / 2, rc + rz / 2])
        cb = block.copy()
        Lc = next(r[3] for r in RAIL if r[0] == rname)

        def ob_(home):
            v = obs(home)
            if guided:
                return v
            if home == rhome:
                return np.concatenate([v, block[None]])
            d = rel if rhome == h else -rel
            e = np.stack([block[0] + 0, block[1] + 0])
            e[0, k] += min(d.min(), 0)
            e[1, k] += max(d.max(), 0)
            return np.concatenate([v, e[None]])  # the rail seen from the other side sweeps by the stroke

        # screw line on the rail's side
        if turn == 0:
            ob = ob_(g)
            T = tv[g]
            for name, sec, lead, dia, nut, cp, vmax, far_st, Ca in LINE:
                D = drive(dict(lead=lead, vmax=vmax, screw=dia), x, st, n) if st <= far_st else None
                if not D or D[4] * 2.8 > Ca or D[1] > 0.8 * 1.51e8 * dia * 0.82 / (st + nut) ** 2:
                    continue  # 80% of the speed at which the screw would whip, fixed and supported ends
                M = MB[D[0]]
                f, ml = M[8], M[10] if brake else M[9]
                Ls = st + nut
                s = np.full(3, float(sec))
                s[k] = Ls
                at = np.unique(
                    np.round(
                        [
                            (t[0, k] + t[1, k]) / 2 + mid
                            for t in MT
                            if abs((t[0, k] + t[1, k]) / 2 + mid - cent[k]) < 150 + st
                        ][:12]
                        + [cent[k], rc[k], cent[k] - 20, cent[k] + 20, cent[k] + 45, cent[k] - 45]
                    )
                )
                ax = [
                    snap(min(olo[i], mb[0][i]) - 44, max(ohi[i], mb[1][i]) + 44, s[i], ob, i, 10.0, cent[i], MOST[0])
                    for i in o
                ]
                G = np.stack(np.meshgrid(at, *ax, indexing='ij'), -1).reshape(-1, 3)
                ce = np.zeros((len(G), 3))
                ce[:, k], ce[:, o[0]], ce[:, o[1]] = G.T
                lo, hi = ce - s / 2, ce + s / 2
                l_, h_ = lo.copy(), hi.copy()
                l_[:, k], h_[:, k] = ce[:, k] - mid - 15, ce[:, k] - mid + 15
                w = near_(l_, h_, MT)
                sc = w * 0.7 + far(lo, hi, T) * 0.5
                order = np.argsort(sc, kind='stable')[: 8000 if MOST[0] == 30 else None]
                order = order[clear(lo[order], hi[order], ob)][: 400 if MOST[0] == 30 else 8000]
                if not len(order):
                    continue
                lo, hi, ce, sc, w = lo[order], hi[order], ce[order], sc[order], w[order]
                for e, w_, z in [(e, None, 0) for e in (1, -1)] + [
                    (e, w_, z) for e in (1, -1) for w_ in o for z in (1, -1)
                ]:
                    ends = hi[:, k] if e > 0 else lo[:, k]
                    mlo, mhi = ce - f / 2, ce + f / 2
                    t = ends + e * (cp + ml) if w_ is None else ends - e * ml
                    mlo[:, k], mhi[:, k] = np.minimum(ends, t), np.maximum(ends, t)
                    boxes = [(mlo, mhi)]
                    if w_ is not None:
                        sg_ = side(hi[:, w_] - lo[:, w_], f)
                        b0 = hi[:, w_] + sg_ if z > 0 else lo[:, w_] - sg_ - f
                        mlo[:, w_], mhi[:, w_] = b0, b0 + f
                        clo, chi = np.minimum(lo, mlo), np.maximum(hi, mhi)
                        t = ends + e * COVER
                        clo[:, k], chi[:, k] = np.minimum(ends, t), np.maximum(ends, t)
                        boxes.append((clo, chi))
                    out_ = np.max([far(a, b, T) for a, b in boxes], 0)
                    tot_ = (
                        rs
                        + sc
                        + out_ * 0.5
                        + (0 if w_ is None else 6)
                        + (0 if lead == 5 else 1)
                        + D[5]
                        + (30 if like and like != f'screw {lead}' else 0)
                    )
                    ok = tot_ < (best[0] if best else 1e9)
                    for a, b in boxes:
                        ok[ok] = clear(a[ok], b[ok], ob)
                    if not ok.any():
                        continue
                    for i in (lambda f_: f_[np.argsort(tot_[f_])][: TOP[0]])(np.flatnonzero(ok)):
                        B = dict(rail=(rhome, *block), screw=(g, lo[i], hi[i]), motor=(g, mlo[i], mhi[i]))
                        if w_ is not None:
                            B['cover'] = (g, clo[i], chi[i])
                        cd_ = (
                            float(tot_[i]),
                            {a: (b[0], b[1].copy(), b[2].copy()) for a, b in B.items()},
                            dict(
                                kind='screw',
                                rail=rname,
                                turn=turn,
                                line=name,
                                lead=lead,
                                D=D,
                                way=round(rway + float(w[i]), 1),
                                out=round(float(out_[i]), 1),
                                arr='motor on the end' if w_ is None else 'motor folded beside it, 1:1 belt',
                                face=face,
                            ),
                        )
                        if good(cd_):
                            best = cd_
                            break
        # rack on the moving or standing side, geared motor across it on the other
        gn, ld = '5:1', 12.57
        D = drive(dict(lead=12.566, vmax=700, screw=8), x, st, n)
        if not D:
            gn, ld = '10:1', 6.28
            D = drive(dict(lead=6.283, vmax=350, screw=8), x, st, n)  # same gearbox size with twice the reduction
        if not D or D[4] > 120:
            continue
        M = MB[D[0]]
        f, ml = M[8], M[10] if brake else M[9]
        for rk_home, mo_home, pen in ((h, g, 12), (g, h, 20)):
            Tr, Tm = tv[rk_home], tv[mo_home]
            obr, obm = ob_(rk_home), ob_(mo_home)
            sgn = 1 if rk_home == h else -1
            at = (
                np.linspace(olo[k], ohi[k], 7) if mo_home == g else np.linspace(MT[:, 0, k].min(), MT[:, 1, k].max(), 7)
            )
            for a_, b_ in (o, o[::-1]):  # a_: from rack to pinion, b_: along the motor
                for za in (1, -1):
                    ax = [
                        snap(
                            min(olo[a_], mb[0][a_]) - 40,
                            max(ohi[a_], mb[1][a_]) + 40,
                            2 * PITCH,
                            obr,
                            a_,
                            10.0,
                            cent[a_],
                            30,
                        ),
                        snap(
                            min(olo[b_], mb[0][b_]) - 40,
                            max(ohi[b_], mb[1][b_]) + 40,
                            10.0,
                            obr,
                            b_,
                            10.0,
                            cent[b_],
                            30,
                        ),
                    ]
                    G = np.stack(np.meshgrid(at, *ax, indexing='ij'), -1).reshape(-1, 3)
                    pc = np.zeros((len(G), 3))
                    pc[:, k], pc[:, a_], pc[:, b_] = G.T  # centre of the pinion
                    rlo, rhi = pc.copy(), pc.copy()
                    L_ = st + 24
                    rlo[:, k] += -sgn * mid - L_ / 2
                    rhi[:, k] += -sgn * mid + L_ / 2
                    rlo[:, b_] -= 5
                    rhi[:, b_] += 5
                    b0 = pc[:, a_] - za * PITCH
                    b1 = b0 + za * 12
                    rlo[:, a_], rhi[:, a_] = np.minimum(b0, b1), np.maximum(b0, b1)
                    tgt = MT if rk_home == h else np.array([[olo, ohi]])
                    w = near_(rlo, rhi, tgt)
                    sc = w * 0.7 + far(rlo, rhi, Tr) * 0.5
                    order = np.argsort(sc, kind='stable')[: 8000 if MOST[0] == 30 else None]
                    order = order[clear(rlo[order], rhi[order], obr)][: 400 if MOST[0] == 30 else 8000]
                    if not len(order):
                        continue
                    P_ = pc[order]
                    plo, phi = P_ - 11, P_ + 11
                    plo[:, b_] = P_[:, b_] - 8
                    phi[:, b_] = P_[:, b_] + 8
                    fine = clear(plo, phi, obm)
                    for zb, u, zu in [(zb, None, 0) for zb in (1, -1)] + [
                        (zb, u, zu) for zb in (1, -1) for u in (a_, k) for zu in (1, -1)
                    ]:
                        mlo, mhi = P_ - f / 2, P_ + f / 2
                        b0 = P_[:, b_] + zb * 8
                        if u is None:
                            b1 = b0 + zb * (GEARED - 13 + ml)
                            mlo[:, b_], mhi[:, b_] = np.minimum(b0, b1), np.maximum(b0, b1)
                            boxes = [(mlo, mhi)]
                        else:  # right-angle gearbox: 84 mm along the shaft, 63 mm across, motor square to the shaft
                            if f > 40:
                                continue
                            b1 = b0 + zb * (84 + 13)
                            glo, ghi = P_ - 20, P_ + 20
                            glo[:, b_], ghi[:, b_] = np.minimum(b0, b1), np.maximum(b0, b1)
                            far1 = P_[:, u] + zu * 43
                            glo[:, u], ghi[:, u] = np.minimum(P_[:, u] - zu * 20, far1), np.maximum(
                                P_[:, u] - zu * 20, far1
                            )
                            b2 = b1 - zb * 40
                            mlo[:, b_], mhi[:, b_] = np.minimum(b1, b2), np.maximum(b1, b2)
                            far2 = far1 + zu * (ml + 10)
                            mlo[:, u], mhi[:, u] = np.minimum(far1, far2), np.maximum(far1, far2)
                            boxes = [(mlo, mhi), (glo, ghi)]
                        out_ = np.max([far(a, b, Tm) for a, b in boxes], 0)
                        tot_ = (
                            rs
                            + sc[order]
                            + out_ * 0.5
                            + pen
                            + (0 if u is None else 6)
                            + D[5]
                            + (30 if like and like != f'rack {ld}' else 0)
                        )
                        ok = fine & (tot_ < (best[0] if best else 1e9))
                        for a, b in boxes:
                            ok[ok] = clear(a[ok], b[ok], obm)
                        if not ok.any():
                            continue
                        for i in (lambda f_: f_[np.argsort(tot_[f_])][: TOP[0]])(np.flatnonzero(ok)):
                            j = order[i]
                            B = dict(
                                rail=(rhome, *block),
                                rack=(rk_home, rlo[j].copy(), rhi[j].copy()),
                                pinion=(mo_home, plo[i].copy(), phi[i].copy()),
                                motor=(mo_home, mlo[i].copy(), mhi[i].copy()),
                            )
                            if u is not None:
                                B['gearbox'] = (mo_home, glo[i].copy(), ghi[i].copy())
                            cd_ = (
                                float(tot_[i]),
                                B,
                                dict(
                                    kind='rack',
                                    rail=rname,
                                    turn=turn,
                                    line='rack',
                                    lead=ld,
                                    D=D,
                                    way=round(rway + float(w[j]), 1),
                                    out=round(float(out_[i]), 1),
                                    arr=gn
                                    + ' '
                                    + ('right-angle ' if u is not None else '')
                                    + 'geared motor across the rack'
                                    + ('' if mo_home == g else ', travelling'),
                                    face=face,
                                ),
                            )
                            if good(cd_):
                                best = cd_
                                break
    return best


def second(r, q, x, m, k, mid, full, base, g, seen, ext, taken, poses, LO, HI, offs, mems, held_in, prev):
    """The last stage of a telescopic drive: a small rail on the middle stage, and a belt loop around it, clamped to the base on one run and to the last stage on the other.
    Where the first stage runs on a bought slide, that slide stays and carries the second rail."""
    P_ = {h: np.array([(P.get(h) or [0, 0, 0])[:3] for P in poses], float) for h in {p['group'] for p in q['parts']}}
    own = [p for p in q['parts'] if p['group'] == mid and not p['payload']]
    b0 = np.min([box(p)[0] for p in base], 0), np.max([box(p)[1] for p in base], 0)
    d_ = [float(np.linalg.norm(np.maximum(np.maximum(b0[0] - box(p)[1], np.array(box(p)[0]) - b0[1]), 0))) for p in own]
    own = [p for p, v in zip(own, d_) if v < min(d_) + 5]
    stays = bool(guide(m, x, r['item']))
    mem = (set() if stays else {p['id'] for p in own}) | set(r['_mem'])
    olo = np.min([box(p)[0] for p in own], 0).astype(float)
    ohi = np.max([box(p)[1] for p in own], 0).astype(float)
    trav = lambda a, b: P_[a][:, k] - P_[b][:, k]
    near = lambda p: float(np.linalg.norm(np.maximum(np.maximum(olo - box(p)[1], np.array(box(p)[0]) - ohi), 0)))
    C_ = sorted(
        (
            p
            for p in q['parts']
            if not p['payload']
            and p['id'] not in mem
            and abs(np.ptp(trav(p['group'], g)) - full) < max(12, 0.06 * full)
        ),
        key=near,
    )
    last = C_[0]['group']
    mems.append(mem)
    same = mounts(
        q,
        set().union(*mems),
        held_in,
        joined(q, mems),
        {g: base[0]['id'], mid: own[0]['id'], last: C_[0]['id']},
        '',
        float(x['force_N'] or 0) + 9.81 * float(x['moved_kg'] or 0) + 10,
    )
    before = [s for s in r['_solids'] if s['group'] == mid and s['faces'] and not stays]
    st = float(np.ptp(trav(last, mid)))
    rel = trav(last, mid)
    MT = np.array([box(p) for p in q['parts'] if p['group'] == last and not p['payload'] and p['id'] not in mem], float)
    GT = np.array([box(p) for p in base], float)
    memo = {}

    def obs(home):
        if home not in memo:
            ids, B = travels(q, home)
            T = P_[home]
            e = np.stack([ext[:, 0] - T.max(0), ext[:, 1] - T.min(0)], 1)
            e = e[~np.all((e[:, 0] < ohi - 0.5) & (e[:, 1] > olo + 0.5), 1)]
            tk = np.array([b for t in taken for b in swept(q, t, home)], float).reshape(-1, 2, 3)
            nr = lambda v: v[np.all((v[:, 0] < ohi + 260 + st) & (v[:, 1] > olo - 260 - st), 1)]
            B = outer(nr(np.concatenate([loose(q, ids, B, home, (g, mid, last))[~np.isin(ids, list(mem))], e])))
            memo[home] = outer(np.concatenate([carves(B, own) if home == mid and not stays else B, nr(tk)]))
        return memo[home]

    CUR[0] = ''
    mb = [np.array(v, float) for v in box(C_[0])]
    ldc = {}

    def hold(cc, turn, face, name):
        f_ = mid if turn else last
        if f_ not in ldc:
            ldc[f_] = moments.loads(q, m, last, mid, f_, k)
        return (
            moments.use(
                ldc[f_],
                float(x['force_N'] or 0),
                [cc] + [cc + v for v in offs],
                0,
                face,
                k,
                moments.rating('', name),
                moments.PAIR.get(name, 0.0),
            )[0]
            <= 1 / moments.NEED
        )

    rails_ = split(
        q, x, st, 1, k, mid, last, olo, ohi, mb, MT, obs, rel, P_, (LO, HI), False, False, 2, wide=60, hold=hold
    )
    o = [i for i in range(3) if i != k]
    best = None
    cent = (olo + ohi) / 2
    row = dict(
        r,
        item=r['item'] + ' second stage',
        stroke=round(st, 1),
        unit='NONE',
        _solids=[],
        _mem=sorted(mem),
        _k=k,
        _g=mid,
        _h=last,
        _ratio=1.0,
        _beam=round(same.F, 1),
        _tele='',
        telescopic='driven by the belt loop of the first stage',
        maker='made here',
        part_number='',
        motor='',
        rpm='',
        torque_SF='',
        peak_SF='',
        centre='',
        box='',
        motor_centre='',
        motor_box='',
        cover_centre='',
        cover_box='',
        source_url='',
        way_mm='',
        outside_mm='0',
        drives=C_[0]['name'],
        pieces='',
        drawn_mm='x'.join(f'{v:.0f}' for v in ohi - olo),
    )
    r_b = trav(g, mid)
    m_l, m_b = (rel.max() + rel.min()) / 2, (r_b.max() + r_b.min()) / 2
    Lb = max(st, float(np.ptp(r_b))) + 20 + 44  # belt loop with two 20 tooth pulleys (3 mm pitch, 9 mm belt)
    why = C.Counter()
    for rs, rc, rz, home, turn, name, way, face in rails_:
        if turn:
            continue
        block = np.array([rc - rz / 2, rc + rz / 2])
        ob = np.concatenate([obs(mid), block[None]])
        for a_, b_ in (o, o[::-1]):  # a_: across the two runs (24 mm), b_: belt width with flanges (14 mm)
            s = np.zeros(3)
            s[k], s[a_], s[b_] = Lb, 24, 14
            G = np.stack(
                np.meshgrid(
                    np.unique([rc[k], cent[k], rc[k] - 40, rc[k] + 40, cent[k] - 40, cent[k] + 40]),
                    snap(olo[a_] - 90, ohi[a_] + 90, 24, ob, a_, 5.0, rc[a_], 60),
                    snap(olo[b_] - 90, ohi[b_] + 90, 14, ob, b_, 5.0, rc[b_], 60),
                    indexing='ij',
                ),
                -1,
            ).reshape(-1, 3)
            c = np.zeros((len(G), 3))
            c[:, k], c[:, a_], c[:, b_] = G.T
            c = c[clear(c - s / 2, c + s / 2, ob)]
            why['loops', len(c) > 0] += 1
            sc = near_(c - s / 2, c + s / 2, block[None]) + near_(c - s / 2, c + s / 2, MT) * 0.3 + rs
            for i in np.argsort(sc, kind='stable')[:60]:
                if best and sc[i] >= best[0]:
                    break
                run_ = lambda sg: sum(
                    float(near_((c[i] - s / 2 + d)[None], (c[i] + s / 2 + d)[None], M_)[0])
                    for d, M_ in ((np.eye(3)[a_] * 16 * sg, GT), (-np.eye(3)[a_] * 16 * sg, MT))
                )  # each clamp on the run next to its own part, so that no bracket has to cross the belt
                for sg in sorted((1, -1), key=run_):
                    B = []
                    ha = 'xyz'.index(face[1])
                    up = 1 if face[0] == '+' else -1
                    Lc = next(t[3] for t in RAIL if t[0] == name)
                    cl, ch = block[0].copy(), block[1].copy()
                    cl[k], ch[k] = rc[k] - m_l - Lc / 2, rc[k] - m_l + Lc / 2
                    cl[ha], ch[ha] = (ch[ha] - 6, ch[ha]) if up > 0 else (cl[ha], cl[ha] + 6)
                    add = lambda role, gr, lo, hi, faces: B.append(
                        dict(
                            role=role,
                            group=gr,
                            lo=[round(float(v), 2) for v in lo],
                            hi=[round(float(v), 2) for v in hi],
                            faces=faces,
                        )
                    )
                    add('rail', mid, *block, [(ha, -up)])
                    add('carriage', last, cl, ch, [(ha, up)])
                    add('belt loop', mid, c[i] - s / 2, c[i] + s / 2, [])
                    ok = True
                    for z in (1, -1):
                        b0, b1 = c[i] - s / 2, c[i] + s / 2
                        b0[k], b1[k] = (b1[k] - 22, b1[k]) if z > 0 else (b0[k], b0[k] + 22)
                        add('pulley block', mid, b0, b1, [(b_, 1), (b_, -1)])
                    for gr, m_, sd in ((g, m_b, sg), (last, m_l, -sg)):
                        lo, hi = c[i] - s / 2, c[i] + s / 2
                        lo[k], hi[k] = c[i][k] - m_ - 10, c[i][k] - m_ + 10
                        lo[a_], hi[a_] = (hi[a_], hi[a_] + 8) if sd > 0 else (lo[a_] - 8, lo[a_])
                        own_ = [np.array(b_, float) for h_, b_ in ((mid, block), (last, [cl, ch])) if h_ != gr]
                        [
                            (
                                b_[0].__setitem__(k, b_[0][k] + min(trav(h_, gr).min(), 0)),
                                b_[1].__setitem__(k, b_[1][k] + max(trav(h_, gr).max(), 0)),
                            )
                            for (h_, _), b_ in zip([v for v in ((mid, 0), (last, 0)) if v[0] != gr], own_)
                        ]
                        ok = ok and clear(lo[None], hi[None], np.concatenate([obs(gr), np.array(own_)]))[0]
                        add('belt clamp', gr, lo, hi, [(a_, sd), (b_, 1), (b_, -1)])
                    why['clamps', bool(ok)] += 1
                    if not ok:
                        continue
                    B[0]['rel'] = {
                        (a, b): (float(trav(a, b).min()), float(trav(a, b).max()))
                        for a in (g, mid, last)
                        for b in (g, mid, last)
                        if a != b
                    }
                    if not access(B + before, obs, same, k) or not still(q, prev, B):
                        why['no reach', FAIL[0]] += 1
                        continue
                    B[0].pop('rel')
                    best = (
                        float(sc[i]),
                        B,
                        name,
                        way + float(near_((c[i] - s / 2)[None], (c[i] + s / 2)[None], block[None])[0]),
                    )
                    break
                if best and best[0] == sc[i]:
                    break
        if best and best[0] <= rs + 12:
            break
    if not best:
        row['pieces'] = f'rails {len(rails_)} {dict(why)}'
    if best:
        taken += [
            dict(
                centre=[(a + b) / 2 for a, b in zip(v['lo'], v['hi'])],
                size=[b - a for a, b in zip(v['lo'], v['hi'])],
                group=v['group'],
            )
            for v in best[1]
        ]
        keep(held_in, best[1], same)
        note(
            q,
            prev,
            best[1] + before,
            obs,
            same,
            k,
            {
                (a, b): (float(trav(a, b).min()), float(trav(a, b).max()))
                for a in (g, mid, last)
                for b in (g, mid, last)
                if a != b
            },
        )
        row.update(
            unit='rail and belt loop',
            rail=best[2],
            rail_mm=round(st + 8 + next(t[3] for t in RAIL if t[0] == best[2]), 1),
            unit_stroke=round(st, 1),
            way_mm=round(best[3], 1),
            arrangement='belt loop 3 mm pitch, 9 mm wide, two 20 tooth pulleys',
            _solids=best[1],
            pieces=' | '.join(
                f"{v['role']}: {v['group']}: "
                + 'x'.join(f'{b - a:.1f}' for a, b in zip(v['lo'], v['hi']))
                + ' @ '
                + ' '.join(f'{(a + b) / 2:.1f}' for a, b in zip(v['lo'], v['hi']))
                for v in best[1]
            ),
        )
    return row


# The two sides mirror each other, but the search gave the left one a place in which joins.py finds no bracket. It takes the mirrored place of the right one;
# joins.py and stagecheck.py then prove it like every other. axis, item: twin, middle plane x in mm
TWIN = {('H-Polymer/Y2', 'transfer drive-1 second stage'): ('transfer drive1 second stage', 1000.0)}
BACKED = {
    ('N06/Y2', 'Y belt way-1'): 6.0
}  # a steel strip this thick, screwed to the back of a rack that would bend between its brackets


def mirrored(R):
    at = {(r['axis'], r['item']): r for r in R}
    for a, th in BACKED.items():
        for s in at[a]['_solids'] if a in at else ():
            if (
                s['role'] == 'rack'
                and max(v - u for i, (u, v) in enumerate(zip(s['lo'], s['hi'])) if i != at[a]['_k']) < 13
            ):
                i, d = s['faces'][0]
                s['hi' if d > 0 else 'lo'][i] = round(s['hi' if d > 0 else 'lo'][i] + d * th, 2)
    for (a, i), (t, x) in TWIN.items():
        if (a, i) not in at or at[a, t]['unit'] == 'NONE':
            continue
        r, o = at[a, i], at[a, t]
        r['_solids'] = [
            dict(
                s,
                lo=[round(2 * x - s['hi'][0], 2), *s['lo'][1:]],
                hi=[round(2 * x - s['lo'][0], 2), *s['hi'][1:]],
                faces=[(f[0], -f[1] if f[0] == 0 else f[1]) for f in s['faces']],
            )
            for s in o['_solids']
        ]
        for k in ('unit', 'rail', 'rail_mm', 'unit_stroke', 'way_mm', 'arrangement'):
            r[k] = o[k]
        r['pieces'] = ' | '.join(
            f"{v['role']}: {v['group']}: "
            + 'x'.join(f'{b - a_:.1f}' for a_, b in zip(v['lo'], v['hi']))
            + ' @ '
            + ' '.join(f'{(a_ + b) / 2:.1f}' for a_, b in zip(v['lo'], v['hi']))
            for v in r['_solids']
        )
    return R


def want(x):
    return (
        x['axis'] not in ('N07/Z5', 'N07/Z6')
        and x['type'] == 'servo'
        and x['dir'] in ('x', 'y', 'z')
        and 'screw' in x['gearing']
    )  # the wedge lifts became plain vertical stages: several had to rise further than a wedge of their height can


def flange(s, pc):
    """Faces and place where a gearbox can be bolted on: its flange beside the pinion."""
    a = max(range(3), key=lambda i: max(s['lo'][i] - pc[i], pc[i] - s['hi'][i]))
    d = 1 if pc[a] > s['hi'][a] - 1 else -1
    return dict(
        faces=[(i, v) for i in range(3) if i != a for v in (1, -1)],
        zone=[a, s['hi'][a] - 30, s['hi'][a]] if d > 0 else [a, s['lo'][a], s['lo'][a] + 30],
    )


def solids_(r, best, sp, k, g, h, m2):
    """Bodies of one stage for joins.py: role, group, box, and the faces a bracket may bolt to (axis, side)."""
    sd = [(i, s) for i in range(3) if i != k for s in (1, -1)]
    out = []
    add = lambda role, gr, lo, hi, faces: out.append(
        dict(role=role, group=gr, lo=[round(float(v), 2) for v in lo], hi=[round(float(v), 2) for v in hi], faces=faces)
    )
    if sp:
        B, F_ = sp[1:]
        ha = 'xyz'.index(F_['face'][1])
        up = 1 if F_['face'][0] == '+' else -1
        gr, lo, hi = B['rail']
        gd = np.ptp([lo, hi]) < 1 or float(np.max(hi - lo)) < 1
        Lc = next(t[3] for t in RAIL if t[0] == F_['rail'])
        gd or add('rail', gr, lo, hi, [(ha, -up)])
        c = lo.copy(), hi.copy()
        at = (lo[k] + hi[k]) / 2 + (-m2 if gr == g else m2)
        c[0][k], c[1][k] = at - Lc / 2, at + Lc / 2
        c[0][ha], c[1][ha] = (hi[ha] - 6, hi[ha]) if up > 0 else (lo[ha], lo[ha] + 6)
        gd or add('carriage', h if gr == g else g, c[0], c[1], [(ha, up)])
        if 'motor' not in B:
            return out
        if 'screw' in B:
            _, lo, hi = B['screw']
            add('screw line', g, lo, hi, [])
            m_ = B.get('cover') or B['motor']
            e = 1 if (m_[1][k] + m_[2][k]) > lo[k] + hi[k] else -1
            for role, z, ln in (('fixed block', e, 20), ('free block', -e, 10)):
                if role == 'free block' and hi[k] - lo[k] <= 130:
                    continue
                b0, b1 = lo.copy(), hi.copy()
                b0[k], b1[k] = (hi[k] - ln, hi[k]) if z > 0 else (lo[k], lo[k] + ln)
                add(role, g, b0, b1, sd)
            n = lo.copy(), hi.copy()
            at = (lo[k] + hi[k]) / 2 - m2 - 5 * e
            n[0][k], n[1][k] = at - 8, at + 8
            add('nut', h, n[0], n[1], sd)
        else:
            gr, lo, hi = B['rack']
            pc = (B['pinion'][1] + B['pinion'][2]) / 2
            t = [i for i in range(3) if i != k and abs(hi[i] - lo[i] - 12) < 0.1][0]
            add('rack', gr, lo, hi, [(t, -1 if pc[t] > hi[t] - 1 else 1)])
            add('pinion', B['pinion'][0], *B['pinion'][1:], [])
            if 'gearbox' in B:
                add('gearbox', B['gearbox'][0], *B['gearbox'][1:], [(i, s) for i in range(3) for s in (1, -1)])
            pc = (B['pinion'][1] + B['pinion'][2]) / 2
            if 'gearbox' in B:
                out[-1].update(flange(out[-1], pc))
        gr, lo, hi = B['motor']
        add('motor', gr, lo, hi, [])
        if F_['kind'] == 'rack' and 'gearbox' not in B:
            out[-1].update(flange(out[-1], pc))
        if 'cover' in B:
            add('cover', B['cover'][0], *B['cover'][1:], [])
    elif best:
        K_ = best[1]
        u0, u1 = best[5:7]
        up, ha = best[13], 'xyz'.index(best[14])
        add('unit', g, u0, u1, [(ha, -up)])
        c = u0.copy(), u1.copy()
        at = (u0[k] + u1[k]) / 2 - m2
        c[0][k], c[1][k] = at - K_['carriage'] / 2, at + K_['carriage'] / 2
        c[0][ha], c[1][ha] = (u1[ha] - 6, u1[ha]) if up > 0 else (u0[ha], u0[ha] + 6)
        add('carriage', h, c[0], c[1], [(ha, up)])
        add('motor', g, *best[7:9], [])
        if best[9]:
            add('cover', g, *best[9], [])
    return out


def main(only=()):
    import rails, bodies

    g = json.loads((H / 'data/source.json').read_text())
    by = C.defaultdict(list)
    K = kits()
    xs_all = C.defaultdict(list)
    for x in rd(H / 'Stages/plain.csv'):
        xs_all[x['machine']].append(x)
        if want(x) and (not only or x['machine'] in only):
            by[x['machine']].append(x)
    for m, xs in by.items():  # drawn carriages and trucks that belong to the same bought unit
        own = {i: y for y in rd(H / 'Machines' / m / 'parts.csv') for i in y['ids'].split()}
        P = {p['id']: p for p in g[m]['parts']}
        for x in xs:
            x['_with'] = {}
            for it in x['items'].split(', '):
                p = next(p for p in g[m]['parts'] if nm(p['name']) == it.split(' + ')[0])
                o = own.get(p['id'])
                others = {nm(i_.split(' + ')[0]) for y in xs_all[m] for i_ in y['items'].split(', ') if i_ != it}
                x['_with'][it] = (
                    [i for i in o['ids'].split() if i in P and not P[i]['payload'] and nm(P[i]['name']) not in others]
                    if o and o['make'] == 'BUY'
                    else []
                )
    W = rails.world()
    fr = rails.frame()
    with cf.ProcessPoolExecutor(14) as ex:
        R = [
            r
            for v in ex.map(
                one,
                [
                    (m, g[m], xs, rails.outside(W, fr, m), K, bodies.reserved(m))
                    for m, xs in sorted(by.items(), key=lambda v: -len(v[1]) * (1 + len(g[v[0]]['moves']) / 40))
                ],
            )
            for r in v
        ]
    R.sort(key=lambda r: (r['axis'], r['item']))
    return mirrored(R)


if __name__ == '__main__':
    import time

    t = time.time()
    only = [a for a in sys.argv[1:] if a[0] != '-']
    R = main(only)
    KEYS = ('_solids', '_mem', '_k', '_tele', '_g', '_h', '_ratio', '_beam')
    if (
        only and '--dry' not in sys.argv and (H / 'data/stages.csv').exists()
    ):  # only some machines: keep the others as they are
        old = {(r['axis'], r['item']): r for r in json.loads((H / 'data/stages.json').read_text())}
        want_ = {x['axis'] for x in rd(H / 'Stages/plain.csv') if want(x)}
        R += [
            dict(
                {k: r.get(k, '') for k in R[0] if k not in KEYS},
                **{k: old[r['axis'], r['item']].get(k, 60.0) for k in KEYS},
            )
            for r in rd(H / 'data/stages.csv')
            if r['machine'] not in only and r['axis'] in want_
        ]
        R.sort(key=lambda r: (r['axis'], r['item']))
    if '--dry' not in sys.argv:
        (H / 'data/stages.json').write_text(
            json.dumps([{k: r[k] for k in ('machine', 'axis', 'item', 'stroke', 'load_N', 'unit', *KEYS)} for r in R])
        )
        for r in R:
            [r.pop(k) for k in KEYS]
        with open(H / 'data/stages.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, R[0], lineterminator='\n')
            w.writeheader()
            w.writerows(R)
    print(
        len(R),
        'stages |',
        C.Counter(r['unit'] for r in R),
        '|',
        C.Counter(r['arrangement'] for r in R),
        round(time.time() - t, 1),
        's',
    )
    for r in R:
        if r['unit'] == 'NONE' or float(r['way_mm']) > SMALL or float(r['outside_mm']) > 40:
            print(
                '  ',
                r['axis'],
                '|',
                r['item'],
                r['drawn_mm'],
                '| stroke',
                r['stroke'],
                '|',
                r['unit'],
                '| way',
                r['way_mm'],
                '| outside',
                r['outside_mm'],
                '| drives',
                r['drives'],
            )
