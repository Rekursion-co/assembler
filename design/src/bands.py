"""Gear motors of the rack drives: a gearhead has threads only round its shaft, where pinion and rack are in the way, and none in its sides. A worm drive band clamp, 12 mm wide,
goes round the gearhead and the 8 mm pad of its bracket. This script finds the place along the shaft, cuts the slots for the band into the bracket (Stages/shapes.json) and checks band and
clamp screw against everything else over the whole motion. Writes Stages/bands.json. Runs after extend.py. Exit code 1 if one has no place.
"""

import csv, json, pathlib, sys, itertools, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np, types, bodies, stagecheck

H = pathlib.Path(__file__).resolve().parents[1]
S = H / 'Stages'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
PAD, SLOT = 8.0, 4.2  # pad under the band, slot height for a 4 mm end mill
KIND = {
    'worm': (14.0, 12.0, 1.3, (26.0, 13.0), 1, 2000.0),
    'tie': (9.0, 7.9, 0.4, (13.0, 6.5), 1, 450.0),
    'two ties': (20.0, 7.9, 0.4, (13.0, 6.5), 2, 450.0),
}  # slot width, band width, thickness, lock: along the band and outwards, bands, pull in N


class Serial:
    def __init__(s, *a):
        pass

    def __enter__(s):
        return s

    def __exit__(s, *a):
        pass

    def map(s, f, L, **k):
        return map(f, L)


def minus(b, c):
    """Box b without box c, as boxes."""
    b, c = np.array(b, float).reshape(2, 3), np.array(c, float).reshape(2, 3)
    if np.any(np.minimum(b[1], c[1]) - np.maximum(b[0], c[0]) < 0.02):
        return [b.ravel().tolist()]
    out = []
    for i in range(3):
        for side in (0, 1):
            e = b.copy()
            if side == 0:
                e[1][i] = c[0][i]
                b[0][i] = max(b[0][i], c[0][i])
            else:
                e[0][i] = c[1][i]
                b[1][i] = min(b[1][i], c[1][i])
            if e[1][i] - e[0][i] > 0.3:
                out.append(e.ravel().round(2).tolist())
    return out


def pieces(L, least=40.0):
    """How many separate lumps, joined over at least this many mm2."""
    L = [np.array(b, float).reshape(2, 3) for b in L]
    left = set(range(len(L)))
    n = 0
    while left:
        st = [left.pop()]
        n += 1
        while st:
            i = st.pop()
            for j in list(left):
                d = np.sort(np.minimum(L[i][1], L[j][1]) - np.maximum(L[i][0], L[j][0]))
                if d[0] > -0.05 and d[1] * d[2] > least:
                    left.discard(j)
                    st.append(j)
    return n


def one(m):
    stagecheck.sweep.cf = types.SimpleNamespace(ProcessPoolExecutor=Serial)
    ST = {
        (r['axis'], r['item'], s['role']): s
        for r in json.loads((H / 'data/stages.json').read_text())
        for s in r['_solids']
    }
    AD = [r for r in rd(S / 'adapters.csv') if r['machine'] == m]
    SH = json.loads((S / 'shapes.json').read_text())
    LOAD = bodies.load
    BASE = LOAD()
    done = []
    log = []
    cut = {}
    mine = [r['no'] for r in AD if r['no']]
    for r, kind in [(r, k_) for r in AD for k_ in ('worm', 'two ties')]:
        if (r['axis'], r['item']) in {(d['axis'], d['item']) for d in done}:
            continue
        WIDE, BAND, THICK, BUCKLE, NB, PULL = KIND[kind]
        if r['role'] != 'motor' or not r['no'] or r['axis'] == 'H-Datum-fixture/Z2':
            continue  # that one has a strap, see feeds.py
        s = ST[r['axis'], r['item'], 'motor']
        lo, hi = np.array(s['lo'], float), np.array(s['hi'], float)
        k, z0, z1 = int(s['zone'][0]), *s['zone'][1:]
        up = abs(z1 - hi[k]) < 0.1
        best = None
        seen = {}
        T = [np.array(b, float).reshape(2, 3) for b in SH[r['no']]['add']]
        F = [
            (i, sg, b)
            for b in T
            for i in range(3)
            if i != k
            for sg in (1, -1)
            if abs((b[0][i] - hi[i]) if sg > 0 else (lo[i] - b[1][i])) < 0.1
            and all(min(b[1][j], hi[j]) - max(b[0][j], lo[j]) > 5 for j in range(3) if j != i)
        ]
        if not F:
            log.append((r['axis'], r['item'], r['no'], 'the bracket does not touch the gearhead'))
            continue
        f, sg = F[0][:2]
        v = next(i for i in range(3) if i not in (k, f))
        face = hi[f] if sg > 0 else lo[f]
        zz = [(b[0][k], b[1][k]) for i, q, b in F if (i, q) == (f, sg) and b[1][f] - b[0][f] > 5.5]
        pad = min(PAD, max(b[1][f] - b[0][f] for i, q, b in F if (i, q) == (f, sg)))
        a0, a1 = max(min(z[0] for z in zz) if zz else z0, lo[k]), min(max(z[1] for z in zz) if zz else z1, hi[k])
        for a in (np.arange(a0 + 1, a1 - WIDE + 0.01, 1.0) if not up else np.arange(a1 - WIDE - 1, a0 - 0.01, -1.0)):

            def ring(t, w):  # four boxes round gearhead and pad
                o0, o1 = lo.copy(), hi.copy()
                (o1 if sg > 0 else o0)[f] = face + sg * pad
                o0[k], o1[k] = a + (WIDE - w) / 2, a + (WIDE + w) / 2
                out = []
                for i in (f, v):
                    for e in (0, 1):
                        b = np.array([o0, o1])
                        b[0][v if i == f else f] -= t
                        b[1][v if i == f else f] += t
                        if e:
                            b[0][i], b[1][i] = o1[i], o1[i] + t
                        else:
                            b[0][i], b[1][i] = o0[i] - t, o0[i]
                        out.append(b)
                return out

            new = {}
            for no in mine:
                L = cut.get(no, SH[no]['add'])
                for c in ring(SLOT, WIDE):
                    L = [q for b in L for q in minus(b, c)]
                if L != cut.get(no, SH[no]['add']):
                    new[no] = L
            if any(pieces(L) > pieces(cut.get(no, SH[no]['add'])) for no, L in new.items()):
                continue
            base = ring(THICK, BAND if NB == 1 else 2 * BAND + 3)
            bk = []
            for i, e in ((f, -sg), (v, 1), (v, -1)):  # clamp screw on one of the three free sides
                w = v if i == f else f
                m_ = (lo[w] + hi[w]) / 2
                for off in (0.0, 7.0, -7.0):
                    b = np.array([lo, hi])
                    b[0][k], b[1][k] = a + 1, a + WIDE - 1
                    x = hi[i] if e > 0 else lo[i]
                    b[0][i], b[1][i] = sorted((x + e * THICK, x + e * BUCKLE[1]))
                    b[0][w], b[1][w] = m_ + off - BUCKLE[0] / 2, m_ + off + BUCKLE[0] / 2
                    bk.append(b)
            for b in bk:
                extra = [
                    dict(
                        centre=((q[0] + q[1]) / 2).tolist(),
                        size=(q[1] - q[0]).tolist(),
                        id='',
                        group=r['group'],
                        name=f"band of {r['item']}",
                        role='band',
                        of=(r['axis'], r['item']),
                    )
                    for q in [*base, b]
                ]
                J = {**cut, **new}

                def load(*x, **y):
                    out = {m: [q for q in BASE[m] if not (q['role'] == 'piece' and q['name'].split()[0] in J)]}
                    for no, L in J.items():
                        h = next(q for q in BASE[m] if q['role'] == 'piece' and q['name'].split()[0] == no)
                        out[m] += [
                            dict(
                                h,
                                centre=[(p + q) / 2 for p, q in zip(c[:3], c[3:])],
                                size=[q - p for p, q in zip(c[:3], c[3:])],
                            )
                            for c in L
                        ]
                    out[m] += extra + [x_ for d in done for x_ in d['_bodies']]
                    return out

                bodies.load = load
                try:
                    hit = [h for h in stagecheck.main([m])[0] if 'band of' in h[1] + h[3]]
                finally:
                    bodies.load = LOAD
                if not hit:
                    best = a, b, new, base, extra
                    break
                seen[round(float(a), 1)] = min(
                    [
                        sorted({(h[1] if 'band of' in h[3] else h[3], h[5]) for h in hit}),
                        *([seen[round(float(a), 1)]] if round(float(a), 1) in seen else []),
                    ],
                    key=len,
                )
            if best:
                break
        if not best:
            log.append(
                (
                    r['axis'],
                    r['item'],
                    r['no'],
                    'NO PLACE',
                    kind,
                    str(dict(sorted(seen.items(), key=lambda v: len(v[1]))[:3]) or 'the bracket would fall apart')[
                        :260
                    ],
                )
            )
            continue
        a, b, new, base, extra = best
        cut.update(new)
        per = 2 * sum(hi[i] - lo[i] for i in (f, v)) + 2 * pad
        done.append(
            dict(
                machine=m,
                axis=r['axis'],
                item=r['item'],
                bracket=r['no'],
                group=r['group'],
                shaft='xyz'[k],
                at=round(float(a + WIDE / 2), 1),
                from_flange=round(float(abs((hi[k] if up else lo[k]) - a - WIDE / 2)), 1),
                length_of_band=round(float(per)),
                kind=kind,
                bands=NB,
                pull_N=PULL,
                clamp=(
                    f"worm drive band clamp 12 mm, for {round(float(per / np.pi) - 8)} to {round(float(per / np.pi) + 8)} mm diameter"
                    if kind == 'worm'
                    else f'{NB} stainless ball lock ties 7.9 mm, at least {round(float(per) + 60)} mm long, pulled with the tension tool'
                ),
                boxes=[q.ravel().round(2).tolist() for q in [*base, b]],
                _bodies=extra,
            )
        )
    return done, cut, log


def main():
    if (S / 'bands.json').exists():
        (S / 'bands.json').unlink()  # bodies.py must not see the old ones
    M = sorted({r['machine'] for r in rd(S / 'adapters.csv') if r['role'] == 'motor' and r['no']})
    with cf.ProcessPoolExecutor(12) as ex:
        R = list(ex.map(one, M))
    SH = json.loads((S / 'shapes.json').read_text())
    D = [{k: v for k, v in d.items() if k[0] != '_'} for q in R for d in q[0]]
    for _, cut, _ in R:
        for no, L in cut.items():
            SH[no]['add'] = L
    (S / 'shapes.json').write_text(json.dumps(SH))
    (S / 'bands.json').write_text(json.dumps(D, indent=0))
    ok = {(d['axis'], d['item']) for d in D}
    bad = [l for q in R for l in q[2] if tuple(l[:2]) not in ok]
    print(
        'gearheads',
        len(D) + len({l[:2] for l in bad}),
        '| band clamps',
        sum(d['kind'] == 'worm' for d in D),
        '| with ties',
        sum(d['kind'] != 'worm' for d in D),
        '| brackets with slots',
        sum(len(q[1]) for q in R),
        '| without a place',
        len(bad),
    )
    [print('  ', *l, sep=' | ') for l in bad]
    return 0  # those without a place are glued, fixings.py reports a joint that glue cannot hold


if __name__ == '__main__':
    sys.exit(main())
