"""Corner blocks for parts the study left touching only at an edge. Each block sits in free space in every pose.

Writes brackets.json, which amend.py folds into source.json. The blocks are then solved like any other part.
"""

import json, itertools, math, pathlib, subprocess, sys

H = pathlib.Path(__file__).resolve().parents[1]
# machine, part a, part b, how many, section choices, reason
P1, P2 = 'Guard panel met the base only on its 4 to 6 mm edge.', 'Two guard panels met only at a corner.'
WANT = [
    ('E-Drive', 'Shield wall-143', 'Bed', 2, P1),
    ('E-Drive', 'Shield wall137', 'Bed', 2, P1),
    ('E-Drive', 'Front', 'Bed', 2, P1),
    ('E-Drive', 'Lid', 'Shield wall-143', 2, P2),
    ('E-Drive', 'Lid', 'Shield wall137', 2, P2),
    ('H-Polymer', 'back', 'frame', 2, P1),
    ('H-Polymer', 'wall-1', 'frame', 2, P1),
    ('H-Polymer', 'wall1', 'frame', 2, P1),
    ('H-Polymer', 'lid', 'wall-1', 2, P2),
    ('H-Polymer', 'lid', 'wall1', 2, P2),
    ('H-Polymer', 'header', 'lid', 2, P2),
    ('H-Turning', 'Door', 'Bed', 2, P1),
    ('H-Turning', 'Shield -169', 'Bed', 2, P1),
    ('H-Turning', 'Shield 164', 'Bed', 2, P1),
    ('S-Reference-witness', 'Screen-130', 'Bed', 2, P1),
    ('S-Reference-witness', 'Screen126', 'Bed', 2, P1),
    ('S-Reference-witness', 'Side-210', 'Bed', 2, P1),
    ('S-Reference-witness', 'Side206', 'Bed', 2, P1),
    ('N09', 'Rear baffle', 'Roof1', 2, 'The rear baffle lost its post, which stood in the slide path.'),
    ('E-Metrology', 'gauge spine', 'boom', 2, 'The laser gauge frame met the boom only along an edge.'),
]


def box(p):
    return [c - s / 2 for c, s in zip(p['centre'], p['size'])], [c + s / 2 for c, s in zip(p['centre'], p['size'])]


def meet(a, b, e):
    return all(a[0][i] + e < b[1][i] and b[0][i] + e < a[1][i] for i in range(3))


def swept(q, p, home):
    """Boxes a part passes through as seen from the block's own group, travel included."""
    lo, hi = box(p)
    z = [0, 0, 0]
    g = p['group']
    if g == home:
        return [(lo, hi)]
    off = [[o.get(g, z)[i] - o.get(home, z)[i] for i in range(3)] for o in q['poses']] or [z]
    if q['spin'].get(home) != q['spin'].get(
        g
    ):  # one of the two turns; parts that turn together do not turn against each other
        t = g if g in q['spin'] else home
        ax, c = q['spin'][t]
        deg = q.get('angle', {}).get(t, 360.0)
        o = [i for i in range(3) if i != ax]
        r = max(
            ((x - c[o[0]]) ** 2 + (y - c[o[1]]) ** 2) ** 0.5 for x in (lo[o[0]], hi[o[0]]) for y in (lo[o[1]], hi[o[1]])
        )
        if {'x': 0, 'y': 1, 'z': 2, 'ring': 2}.get(p.get('shape'), -1) == ax:
            r = (
                sum(((lo[i] + hi[i]) / 2 - c[i]) ** 2 for i in o) ** 0.5 + max(hi[i] - lo[i] for i in o) / 2
            )  # round about a parallel axis: no corners
        if 3 < deg <= 15:
            # a sheet that only bends a little: its corners at both ends of the turn, not the whole circle
            t = [(math.cos(w), math.sin(w)) for w in [math.radians(deg * n / 4) for n in range(-4, 5)]]
            v = [(x - c[o[0]], y - c[o[1]]) for x in (lo[o[0]], hi[o[0]]) for y in (lo[o[1]], hi[o[1]])]
            u = [x * a - y * b for x, y in v for a, b in t], [x * b + y * a for x, y in v for a, b in t]
            for i, w in zip(o, u):
                lo[i], hi[i] = c[i] + min(w), c[i] + max(w)
        else:
            for i in o:
                lo[i], hi[i] = (
                    (lo[i] - r * deg / 57.29, hi[i] + r * deg / 57.29) if deg <= 3 else (c[i] - r, c[i] + r)
                )  # the turned shape first, then its travel
    out = {tuple(lo + hi)}
    rs = q.get('reset', {}).get(g, ())
    for i, j in q['moves'] or [(0, 0)]:
        if [i, j] in rs:
            continue
        a, b = off[i], off[j]
        out.add(tuple([lo[k] + min(a[k], b[k]) for k in range(3)] + [hi[k] + max(a[k], b[k]) for k in range(3)]))
    return [(list(t[:3]), list(t[3:])) for t in out]


def place(q, a, b, n, taken):
    A, B = box(a), box(b)
    others = [(p, swept(q, p, a['group'])) for p in q['parts']]
    best = []
    for (ka, sa), (kb, sb) in itertools.product(itertools.product(range(3), (-1, 1)), repeat=2):
        if ka == kb:
            continue
        t = 3 - ka - kb
        lo, hi = max(A[0][t], B[0][t]), min(A[1][t], B[1][t])
        for w, L in ((20, 40), (16, 30), (12, 24), (10, 16)):
            if hi - lo < L:
                continue
            fa = A[1][ka] if sa > 0 else A[0][ka]
            fb = B[1][kb] if sb > 0 else B[0][kb]
            bl, bh = [0] * 3, [0] * 3
            bl[ka], bh[ka] = sorted((fa, fa + sa * w))
            bl[kb], bh[kb] = sorted((fb, fb + sb * w))
            if (
                min(bh[ka], B[1][ka]) - max(bl[ka], B[0][ka]) < w - 0.01
                or min(bh[kb], A[1][kb]) - max(bl[kb], A[0][kb]) < w - 0.01
            ):
                continue
            span = hi - lo - L
            ok = []
            for f in [i / 24 for i in range(25)]:
                bl[t] = lo + f * span
                bh[t] = bl[t] + L
                c = (bl[:], bh[:])
                if any(meet(c, s, 0.02 if p['group'] == a['group'] else -1.0) for p, S in others for s in S) or any(
                    meet(c, u, -0.5) for u in taken
                ):
                    continue
                ok.append((f, c))
            if ok:
                pick = (
                    [ok[0]]
                    if n == 1
                    else [min(ok, key=lambda x: abs(x[0] - 0.08)), min(ok, key=lambda x: abs(x[0] - 0.92))]
                )
                if n == 1 or pick[1][0] - pick[0][0] > 0.2:
                    best.append((w, pick[-1][0] - pick[0][0], [c for _, c in pick], ka, kb))
    return max(best, key=lambda x: (x[0], x[1])) if best else None


def part(q, name):
    """A part by its name. One with a recess has bodies, then the whole of them with its old number: amend.py finds the body that a block lies on."""
    L = [p for p in q['parts'] if p['name'] == name] or [p for p in q['parts'] if p['name'].startswith(name + ' body ')]
    if L[0]['name'] == name:
        return L[0]
    lo, hi = [min(box(p)[0][i] for p in L) for i in range(3)], [max(box(p)[1][i] for p in L) for i in range(3)]
    return dict(L[0], id=L[0]['id'][:-1], name=name, size=[h - l for l, h in zip(lo, hi)], centre=[(l + h) / 2 for l, h in zip(lo, hi)])  # fmt: skip


def main():
    subprocess.run([sys.executable, '-B', str(H / 'src/amend.py'), '--bare'], check=True, stdout=subprocess.DEVNULL)
    src = json.loads((H / 'data/source.json').read_text())
    out = {}
    bad = 0
    taken = {}
    for m, na, nb, n, why in WANT:
        q = src[m]
        a, b = part(q, na), part(q, nb)
        r = place(q, a, b, n, taken.setdefault(m, []))
        x = out.setdefault(m, dict(parts=[], links=[], why=[]))
        if not r:
            print('NO ROOM', m, na, nb)
            bad += 1
            continue
        for i, (lo, hi) in enumerate(r[2]):
            k = f'K{len(x["parts"]) + 1:02}'
            s = [round(h - l, 3) for l, h in zip(lo, hi)]
            taken[m].append((lo, hi))
            x['parts'].append(
                dict(
                    id=k,
                    name=f'Corner block {na} {nb} {i + 1}',
                    shape='box',
                    size=s,
                    centre=[round((l + h) / 2, 4) for l, h in zip(lo, hi)],
                    material='aluminium',
                    group=a['group'],
                    payload=False,
                    product_g=round(s[0] * s[1] * s[2] * 2.7e-3, 2),
                )
            )
            x['links'] += [
                dict(parts=sorted([k, p['id']]), kind='rebated flange', key=f'{m}-{k}-{p["id"]}', axis=ax)
                for p, ax in ((a, r[3]), (b, r[4]))
            ]
            x['why'].append((x['parts'][-1]['name'], why))
    (H / 'data/brackets.json').write_text(json.dumps(out))
    print(sum(len(x['parts']) for x in out.values()), 'blocks,', bad, 'without room')
    subprocess.run([sys.executable, '-B', str(H / 'src/amend.py')], check=True, stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
