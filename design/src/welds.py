"""Which blocks are welded from plate and bar instead of milled from solid, and whether the welds hold. Writes welds.csv, read by programs.py, release.py, schedule.py and cost.py.

Build30 and Build31 called 92 stepped parts 'machined from one piece'. For 40 of them that meant 5.3 t of block for 0.3 t of parts, which nobody would do and which the price left out.
Rule: welded when the block would weigh more than three and a half times the finished part and 1.5 kg or more, with walls of 2 mm or more. Every seam is a fillet all round, throat 4 mm or 0.7 of the thinner wall.
Strength: the joint load acts at the far end of the upright, which is worse than in the machine. 6082-T6 beside a weld: 125 MPa, filler 5356 (EN 1999-1-1, strength of the seam 190 MPa,
partial factor 1.25, so 88 MPa in shear, 152 in bending). Steel S275: 233 MPa in the seam."""

import csv, math, pathlib, sys, collections as C

H = pathlib.Path(__file__).resolve().parents[1]
PORTAL = {
    ('N16', '027'): 0
}  # two columns under one bridge that is screwed and pinned to both: a side load along x bends each column like an S, half the moment at its foot
RHO = {'EN': 2.7e-6, 'al': 2.7e-6, 'S2': 7.85e-6}


def pick():
    import programs as P

    out = {}
    for m, r, lo, hi, hs, b in P.items(True):
        g = r['grade'][:2]
        if len(b) < 2 or g not in RHO:
            continue
        block = math.prod(hi[k] - lo[k] for k in range(3)) * RHO[g]
        net = float(r['kg'])
        if block > 3.5 * net + 1 and block > 1.5 and min(min(q['size']) for q in b) >= 2:
            out[m, r['no']] = (r, b, block, net)
    return out


def main():
    W = pick()
    rows = []
    J = {}
    for (m, no), (r, b, block, net) in W.items():
        if m not in J:
            J[m] = list(
                csv.DictReader(
                    open(H / ('Frame' if m == 'Frame' else f'Machines/{m}') / 'joints.csv', encoding='utf-8')
                )
            )
        B = {q['id']: q for q in b}
        seen = 0
        f = lambda q: (
            [q['centre'][k] - q['size'][k] / 2 for k in range(3)],
            [q['centre'][k] + q['size'][k] / 2 for k in range(3)],
        )
        known = {frozenset((j['part_a'], j['part_b'])): j for j in J[m] if j['part_a'] in B and j['part_b'] in B}
        top = max([float(j['design_N'] or 0) for j in known.values()] + [50.0])
        for pr in sorted(
            {frozenset((x, y)) for x in B for y in B if x < y}, key=sorted
        ):  # every pair that touches gets a seam, also where the study named no joint. Sorted, so that each run writes the same table
            j = known.get(pr) or dict(zip(('part_a', 'part_b'), sorted(pr)), design_N=top)
            p, q = B[j['part_a']], B[j['part_b']]
            (a0, a1), (b0, b1) = f(p), f(q)
            ov = [min(a1[k], b1[k]) - max(a0[k], b0[k]) for k in range(3)]
            k = min(range(3), key=lambda i: ov[i])
            if abs(ov[k]) > 0.6 or min(ov[i] for i in range(3) if i != k) < 1:
                continue
            s = sorted(ov[i] for i in range(3) if i != k)
            up = min((p, q), key=lambda z: math.prod(z['size'][i] for i in range(3) if i != k))
            far = up['size'][k]
            wall = min(min(p['size']), min(q['size']))
            t = min(4.0, 0.7 * wall)
            if pr not in known:  # no joint in the study: what the upright passes on from its other joints
                j['design_N'] = max(
                    [float(q_['design_N'] or 0) for q_ in J[m] if up['id'] in (q_['part_a'], q_['part_b'])] + [top]
                )
            w, l = s
            Iz = 2 * l * t * (w / 2) ** 2 + 2 * t * w**3 / 12
            Wm = Iz / (w / 2)
            F = float(j['design_N'] or 10)
            lim = 233.0 if r['grade'][:2] == 'S2' else 88.0
            A_ = 2 * (w + l) * t
            sig = F * far / Wm
            tau = F / A_
            sf = lim / math.hypot(sig, math.sqrt(3) * tau)
            seen += 1
            rows.append(
                dict(
                    machine=m,
                    part=no,
                    name=r['name'],
                    piece_a=p['name'],
                    piece_b=q['name'],
                    id_a=p['id'],
                    id_b=q['id'],
                    seam_mm=round(2 * (w + l)),
                    throat_mm=round(t, 1),
                    load_N=round(F),
                    lever_mm=round(far),
                    stress_MPa=round(sig, 1),
                    safety=round(sf, 1),
                    block_kg=round(block, 1),
                    net_kg=round(net, 2),
                    dowels='',
                )
            )
        # ribs beside an upright on the same plate share its moment: one section made of all their seams
        here = [x for x in rows if (x['machine'], x['part']) == (m, no)]
        up_ = C.defaultdict(list)
        for x in here:
            p, q = B[x['id_a']], B[x['id_b']]
            (a0, a1), (b0, b1) = f(p), f(q)
            ov = [min(a1[i], b1[i]) - max(a0[i], b0[i]) for i in range(3)]
            k = min(range(3), key=lambda i: ov[i])
            up = min((p, q), key=lambda z: math.prod(z['size'][i] for i in range(3) if i != k))
            base = q if up is p else p
            x_ = dict(
                row=x, up=up['id'], lo=[max(a0[i], b0[i]) for i in range(3)], hi=[min(a1[i], b1[i]) for i in range(3)]
            )
            up_[base['id'], k].append(x_)
        touch = {frozenset((x['id_a'], x['id_b'])) for x in here}
        for (_, k), L in up_.items():
            for x_ in L:
                G = [y for y in L if y is x_ or frozenset((x_['up'], y['up'])) in touch]
                if len(G) < 2:
                    continue
                W_ = []
                for i in (i for i in range(3) if i != k):  # bending in both directions
                    j = 3 - k - i
                    S_ = []
                    for y in G:
                        li, lj, t, c = (
                            y['hi'][i] - y['lo'][i],
                            y['hi'][j] - y['lo'][j],
                            y['row']['throat_mm'],
                            (y['hi'][i] + y['lo'][i]) / 2,
                        )
                        S_ += [
                            (2 * li * t, c, 2 * t * li**3 / 12),
                            (lj * t, y['lo'][i], 0.0),
                            (lj * t, y['hi'][i], 0.0),
                        ]
                    m0 = sum(a * c for a, c, _ in S_) / sum(a for a, *_ in S_)
                    W_.append(
                        sum(i0 + a * (c - m0) ** 2 for a, c, i0 in S_)
                        / max(max(y['hi'][i] for y in G) - m0, m0 - min(y['lo'][i] for y in G))
                        * (2 if PORTAL.get((m, no)) == i else 1)
                    )
                x = x_['row']
                F, far = max(y['row']['load_N'] for y in G), max(y['row']['lever_mm'] for y in G)
                sig = F * far / min(W_)
                if (233.0 if r['grade'][:2] == 'S2' else 88.0) / sig > x['safety']:
                    x.update(
                        stress_MPa=round(sig, 1), safety=round((233.0 if r['grade'][:2] == 'S2' else 88.0) / sig, 1)
                    )
        ids = set(B)
        link = {i: i for i in ids}

        def root(i):
            while link[i] != i:
                i = link[i]
            return i

        for x in rows:
            if (x['machine'], x['part']) == (m, no):
                link[root(x['id_a'])] = root(x['id_b'])
        if len({root(i) for i in ids}) > 1:
            rows.append(
                dict(
                    rows[-1],
                    piece_a='LOOSE PIECES',
                    piece_b=' '.join(B[i]['name'] for i in ids),
                    seam_mm=0,
                    safety=0,
                    id_a='',
                    id_b='',
                    machine=m,
                    part=no,
                    name=r['name'],
                )
            )
    with open(H / 'data/welds.csv', 'w', newline='', encoding='utf-8') as f_:
        w = csv.DictWriter(f_, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    weak = [x for x in rows if x['safety'] < 2]
    print(
        f"welded parts {len(W)} | seams {len(rows)}, {sum(x['seam_mm'] for x in rows) / 1000:.1f} m | block saved {sum(v[2] - v[3] for v in W.values()):.0f} kg | lowest safety {min(x['safety'] for x in rows)} | below 2: {len(weak)}"
    )
    [
        print(
            '  ',
            x['machine'],
            x['part'],
            x['piece_a'],
            '+',
            x['piece_b'],
            x['load_N'],
            'N',
            x['lever_mm'],
            'mm',
            x['stress_MPa'],
            'MPa SF',
            x['safety'],
        )
        for x in weak
    ]
    return bool(weak)


if __name__ == '__main__':
    sys.exit(main())
