"""Tilting moments on every stage carriage. For each recorded step in which the carriage moves, everything that moves with it is taken as its load, at both ends
of the step. Weight acts at the centre of gravity, the process force at the centre of the driven group. A pair of carriages shares the load, and takes the
moment across their spacing as a force couple. Needed: at least twice the load against the static ratings in Parts/unit_moments.csv. Writes Stages/moments.csv.
"""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
NEED = 2.0
RATE = {
    r['family']: {k: float(r[k]) for k in ('Mp_Nm', 'My_Nm', 'Mr_Nm', 'C0_N')} for r in rd(H / 'Parts/unit_moments.csv')
}


def rating(unit, rail=''):
    """Static ratings of a unit from stages.csv, or of its small rail."""
    if rail:
        return RATE['HIWIN ' + rail.split()[0]]
    f = unit.split(' lead')[0]
    l = unit.split('lead ')[-1]
    return RATE.get(f) or RATE.get(
        'NSK MCM03 lead 1/2'
        if f == 'NSK MCM03' and l in ('1', '2')
        else 'NSK MCM03 lead 5/10/12' if f == 'NSK MCM03' else f
    )


PAIR = {
    'MGN7C pair': 40.0,
    'MGN9C pair': 50.0,
    'MGN12H pair': 70.0,
    'MGN15H pair': 90.0,
}  # two carriages on one rail: distance between their centres


def loads(q, m, h, base, frame, k, ratio=1.0):
    """Load cases on the stage that moves group h against group base along axis k: list of (mass, centre of gravity) and the centre of the driven group, seen from the
    group that holds the carriage. Whatever moves with h along k is its load; ratio: how much further the last part of a telescopic drive goes than h.
    """
    import trace

    V = lambda s, g: np.array([float(v) for v in (s.get(g) or [0, 0, 0])[:3]])
    G = C.defaultdict(list)
    out = {}
    for p in q['parts']:
        G[p['group']].append((p['product_g'] / 1000, np.array(p['centre'], float)))
    G = {
        g: (sum(m_ for m_, _ in v), sum(m_ * c for m_, c in v) / max(sum(m_ for m_, _ in v), 1e-9))
        for g, v in G.items()
    }
    tools = {}
    for t in trace.run(m)['traces'].values():
        seq = [s['move'] for s in t if 'move' in s]
        for a, b in zip(seq, seq[1:]):
            D = {g: (V(b, g) - V(a, g) - V(b, base) + V(a, base))[k] for g in G}
            d = D.get(h, 0.0)
            if abs(d) < 0.5:
                continue
            ride = [g for g in G if abs(D[g] - d) < 0.05 or (ratio != 1 and abs(D[g] - ratio * d) < 0.1)]
            for s in (a, b):
                key = (tuple(ride), tuple((V(s, g) - V(s, frame)).round(1).tobytes() for g in ride))
                if key not in out:
                    M = sum(G[g][0] for g in ride)
                    out[key] = (
                        M,
                        sum(G[g][0] * (G[g][1] + V(s, g) - V(s, frame)) for g in ride) / max(M, 1e-9),
                        G[h][1] + V(s, h) - V(s, frame),
                    )
    return list(out.values()) or [(*G[h], G[h][1])]


MEMO = {}


def use(L, force, P, me, face, k, R, s=0.0):
    """Worst share of the static rating used by the carriage at P[me]. P: carriage centres of the rails that share the load. s: spacing of a pair of carriages on each rail."""
    key = id(L), force, k
    if key not in MEMO:  # moment about the origin and force of every case, once
        tr = np.zeros(3)
        tr[k] = 1
        M = np.repeat([c[0] for c in L], 3 if force else 1)
        cg = np.repeat([c[1] for c in L], 3 if force else 1, 0)
        tool = np.repeat([c[2] for c in L], 3 if force else 1, 0)
        W = np.zeros((len(M), 3))
        W[:, 2] = -9.81 * M
        F = np.outer(np.tile([0, 1, -1] if force else [0], len(L)) * force, tr)
        MEMO[key] = L, np.cross(cg, W) + np.cross(tool, F), W + F, M, cg
    _, A, B, M, cg = MEMO[key]
    mid = sum(P) / len(P)
    mo = (A - np.cross(mid[None], B)) / 1000
    side = B.copy()
    side[:, k] = 0
    tot = np.linalg.norm(side, axis=1) / len(P)
    o = 3 - face - k  # the screw takes the force along the travel
    ln = (P[0] - P[1]) if len(P) == 2 else None
    gap = np.linalg.norm(ln) if ln is not None else 0
    if gap > 40:
        ln = ln / gap
        al = (mo @ ln)[:, None] * ln[None]
        tot = tot + np.linalg.norm(mo - al, axis=1) * 1000 / gap
        mo = al / 2
    else:
        mo = mo / len(P)
    pi, ya, ro = np.abs(mo[:, o]), np.abs(mo[:, face]), np.abs(mo[:, k])
    u = (
        (pi + ya) * 1000 / s / R['C0_N'] + ro / 2 / R['Mr_Nm'] + tot / 2 / R['C0_N']
        if s
        else pi / R['Mp_Nm'] + ya / R['My_Nm'] + ro / R['Mr_Nm'] + tot / R['C0_N']
    )
    i = int(np.argmax(u))
    return (
        float(u[i]),
        float(pi[i]),
        float(ya[i]),
        float(ro[i]),
        float(tot[i]),
        float(M[i]),
        [round(float(t)) for t in cg[i] - P[me]],
    )


def cases(r, q, force=0.0):
    """Load cases of a finished stage row, with its carriage."""
    c = next(s for s in r['_solids'] if s['role'] == 'carriage')
    return loads(q, r['machine'], r['_h'], r['_g'], c['group'], r['_k'], r.get('_ratio', 1.0)), c


def main():
    g = json.loads((H / 'data/source.json').read_text())
    S = json.loads((H / 'data/stages.json').read_text())
    T = {(r['axis'], r['item']): r for r in rd(H / 'data/stages.csv')}
    by = C.defaultdict(list)
    X = {r['axis']: r for r in rd(H / 'data/axes.csv')}
    out = []
    for r in S:
        t = T[r['axis'], r['item']]
        if r['unit'] in ('screw', 'rack', 'NONE') or not any(s_['role'] == 'carriage' for s_ in r['_solids']):
            continue  # the machine's own ways carry these
        r['_rate'] = rating(r['unit'], t['rail'].split()[0] if t['rail'] else '')
        r['_sp'] = PAIR.get(' '.join(t['rail'].split()[:2]), 0.0)
        by[r['axis'], 'second' in r['item']].append(r)
    for (ax, _), L in sorted(by.items()):
        P = [
            (np.array(c['lo']) + np.array(c['hi'])) / 2
            for c in (next(s_ for s_ in r['_solids'] if s_['role'] == 'carriage') for r in L)
        ]
        for i, r in enumerate(L):
            ld, c = cases(r, g[r['machine']])
            w = use(ld, float(X[ax]['force_N'] or 0), P, i, c['faces'][0][0], r['_k'], r['_rate'], r['_sp'])
            out.append(
                dict(
                    machine=r['machine'],
                    axis=ax,
                    item=r['item'],
                    unit=r['unit'],
                    rail=T[ax, r['item']]['rail'],
                    rails_sharing=len(L),
                    load_kg=round(w[5], 2),
                    centre_from_carriage_mm=' '.join(map(str, w[6])),
                    pitch_Nm=round(w[1], 2),
                    yaw_Nm=round(w[2], 2),
                    roll_Nm=round(w[3], 2),
                    side_force_N=round(w[4]),
                    use=round(w[0], 3),
                    safety=round(1 / max(w[0], 1e-9), 1),
                )
            )
    return out


if __name__ == '__main__':
    import time

    t = time.time()
    R = main()
    (H / 'Stages').mkdir(exist_ok=True)
    with open(H / 'Stages/moments.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, R[0], lineterminator='\n')
        w.writeheader()
        w.writerows(R)
    bad = [r for r in R if r['safety'] < NEED]
    print(
        len(R),
        'carriages |',
        len(bad),
        'below',
        NEED,
        '| lowest',
        min(r['safety'] for r in R),
        round(time.time() - t, 1),
        's',
    )
    for r in sorted(bad, key=lambda r: r['safety']):
        print(
            '  ',
            r['axis'],
            '|',
            r['item'],
            '|',
            r['unit'],
            r['rail'],
            '| n',
            r['rails_sharing'],
            '|',
            r['load_kg'],
            'kg at',
            r['centre_from_carriage_mm'],
            '| pitch',
            r['pitch_Nm'],
            'yaw',
            r['yaw_Nm'],
            'roll',
            r['roll_Nm'],
            '| safety',
            r['safety'],
        )
    sys.exit(1 if bad else 0)
