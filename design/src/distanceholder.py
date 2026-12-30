"""Heads for our own distance sensor T1 at the four places of the first line. Writes electronics/T1/holders.

The bought sensors are as large, but nobody knows where along their front the light leaves. Of T1 it is known: 9 mm beside its middle, and it comes back
6.4 mm on the other side. The head puts that spot where the machine measures. A mirror stands in the middle between both ways. Two screws M3 x 25 go
through the sensor and through slots of 4 mm in the plate, with a nut behind it. Everything else is found and checked as in src/holders.py.
--check writes nothing. Then, for the solids: "$FREECAD_PYTHON" -B src/holdersolid.py 0 1 ../electronics/T1/holders
"""

import csv, io, json, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np

import aim, holders
from brackets import box, swept

D = pathlib.Path(__file__).resolve().parents[1]
E = D.parent / 'electronics'
SLOT, NUT = 2.0, (
    7.0,
    6.0,
)  # mm: way to each side (the slots are open at the ends of the plate), room for a nut and a key
WIRE = (
    (-4.6, 7.6),
    (3.0, 6.6),
    6.0,
)  # mm: the opening for the wires from the middle and from the base, electronics/tools_light/shell.py, and the room behind it


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sensor(kind):
    """From the tables of T1, all from the middle of its body: where the light leaves and comes back, the two screws, its size."""
    nest = {r['what']: r for r in rd(E / 'T1/nest.csv') if r['variant'] == kind}
    lo, hi = (np.array([float(nest[k][c]) for c in ('x_mm', 'y_mm', 'z_mm')]) for k in ('corner_low', 'corner_high'))
    base = next(r for r in rd(E / 'T1/shell.csv') if r['part'] == 'base')
    lo[2] = float(base['z0'])
    mid = (lo + hi) / 2
    beam = np.array([float(nest['beam'][c]) for c in ('x_mm', 'y_mm', 'z_mm')])
    back = float(re.search(r'comes back at x = ([\d.]+)', nest['beam']['note'])[1])
    far = [float(v) for v in re.search(r'range (\d+) to (\d+) mm', nest['beam']['note']).groups()]
    return dict(size=hi - lo, beam=beam - mid, back=back - mid[0], range=far, screws=[(-18.5, -9.0), (18.5, 9.0)])


def one(todo, row, use):
    """The head at one place, or the reasons why there is none."""
    m, item, kind = row['machine'], row['item'], use['sensors']
    T = sensor(kind)
    job = next(j for j in todo if j[0] == m)
    q, had = job[1], job[5]
    x = next(r for r in job[2] if r['item'] == item)
    c, b = (np.array([float(v) for v in re.split('[ x]', x[k])]) for k in ('centre', 'box'))
    sign, target, far = x['looks'].split('|')
    D_ = np.zeros(3)
    D_['xyz'.index(sign[1])] = 1 if sign[0] == '+' else -1
    mirror = re.search(r'Mirror at ([-\d.]+) ([-\d.]+) ([-\d.]+)', x['note'])
    M = np.array([float(v) for v in mirror.groups()]) if mirror else None
    L = D_
    if mirror:
        i = int(np.argmax(np.abs(c - M)))
        L = np.zeros(3)
        L[i] = np.sign(M[i] - c[i])
    i = int(np.argmax(np.abs(L)))
    front = c + L * b[i] / 2
    long_ = int(np.argmax(b))
    thick = 3 - i - long_
    far = float(far)
    if not T['range'][0] <= far <= T['range'][1]:
        return None, [f'{m} {item}: {far:g} mm is out of the range of {kind}']
    gap = abs(front[i] - M[i]) if mirror else 0.0
    group = next(p for p in q['parts'] if holders.nm(p['name']) == item)['group']
    drawn = aim.AIM[m, item][3]  # a part of the study that the sensor replaces
    others = [
        p
        for p in q['parts']
        if holders.nm(p['name']) != item and not (drawn and re.fullmatch(drawn, holders.nm(p['name'])))
    ]
    near = [p for p in had if tuple(p['centre']) != tuple(c)]
    ob = np.array([v for p in others + near for v in swept(q, p, group)], float)
    hits = lambda lo, hi: np.any(np.all((lo + 0.3 < ob[:, 1]) & (hi - 0.3 > ob[:, 0]), 1))
    why, best = [], None
    for side in (1, -1):  # the side on which the plate stands
        N = np.zeros(3)
        N[thick] = -side
        X = np.cross(L, N)
        turn = np.array([X, L, N]).T  # the axes of the sensor in the machine
        out, back = T['beam'][0], T['back']
        aside = (out - back) / 2 * (1 - gap / far) if mirror else 0.0  # out and back on both sides of the mirror
        spot = front + X * aside
        centre = spot - turn @ T['beam']
        size = np.abs(turn @ T['size'])
        lo, hi = centre - size / 2, centre + size / 2
        name = f'{m} {item}, plate on side {side:+d}'
        if hits(lo - np.abs(X) * SLOT, hi + np.abs(X) * SLOT):
            why.append(f'{name}: no room for the sensor')
            continue
        (x0, x1), (z0, z1), deep = WIRE
        ends = [
            centre + turn @ np.array([a_, -T['size'][1] / 2 - b_, d_ - T['size'][2] / 2])
            for a_, b_, d_ in ((x0, 0, z0), (x1, deep, z1))
        ]
        if hits(np.minimum(*ends), np.maximum(*ends)):
            why.append(f'{name}: no room for the wires')
            continue
        walls = []  # nothing of the head may stand on another face than the one with the screws
        for k in range(3):
            for d in (1, -1):
                if (k, d) in ((i, int(L[i])), (thick, side)):
                    continue
                w, at = size.copy(), centre.copy()
                w[k], at[k] = 1.0, centre[k] + d * (size[k] / 2 + 1.5)
                walls.append(dict(centre=[*map(float, at)], size=[*map(float, w)], group=group, id=''))
        y = dict(x, centre=' '.join(f'{v:.3f}' for v in centre), box='x'.join(f'{v:g}' for v in size))
        y.pop('_on', None)
        r, s = holders.job((m, q, [y], job[3], job[4], near + walls, job[6]))[0]
        if not s or r['result'][:5] == 'NEEDS':
            why.append(f"{name}: {r['fixing'] or r['result']}")
            continue
        face = centre[thick] + side * size[thick] / 2
        near_face = lambda a: abs(a[thick + (0 if side > 0 else 3)] - face) < 0.01
        holds = lambda a, p: all(a[k] <= p[k] - 1.7 and a[k + 3] >= p[k] + 1.7 for k in (i, long_))
        places = [centre + X * u + L * v for u, v in T['screws']]
        plate = max((a for a in s['add'] if near_face(a)), key=lambda a: sum(holds(a, p) for p in places), default=None)
        places = [p for p in places if plate and holds(plate, p)]
        area = float(np.prod([plate[k + 3] - plate[k] for k in (i, long_)])) if plate else 0.0
        if not places or len(places) == 1 and area < 400:
            why.append(f'{name}: no plate behind the screws')
            continue
        # light only where T1 needs it: the old window of 8 mm is too narrow for a way out and a way back
        window = [a for a in s['cut'][1:] if not mirror]
        for a in window:
            for k in (long_,):
                a[k], a[k + 3] = float(centre[k] - 13), float(centre[k] + 13)
        behind = plate[thick + (3 if side > 0 else 0)]
        for p in places:
            a, z = p - 1.7, p + 1.7
            a[long_] -= SLOT
            z[long_] += SLOT
            a[thick], z[thick] = sorted((face - side * 1.0, behind + side * 1.0))
            s['cut'].append([*map(float, a), *map(float, z)])
            a, z = p - NUT[0] / 2, p + NUT[0] / 2
            a[long_] -= SLOT
            z[long_] += SLOT
            a[thick], z[thick] = sorted((behind, behind + side * NUT[1]))
            if hits(a, z):
                why.append(f'{name}: a nut has no room')
                break
            s['cut'].append([*map(float, a), *map(float, z)])
        else:
            t = [box(p) for p in others if p['name'] == target]
            inside = lambda P: any(all(l[k] - 0.1 <= P[k] <= h[k] + 0.1 for k in range(3) if D_[k] == 0) for l, h in t)
            for P in q['poses'] or [{}]:
                g = lambda n: np.array((P.get(n) or [0, 0, 0])[:3], float)
                t += [
                    (np.array(l) + g(p['group']) - g(group), np.array(h) + g(p['group']) - g(group))
                    for p in others
                    if p['name'] == target
                    for l, h in [box(p)]
                ]
            at = (M if mirror else front) + X * aside
            if not inside(at):
                why.append(f'{name}: the light misses {target}')
                continue
            solid = sum(float(np.prod(np.array(a[3:]) - np.array(a[:3]))) for a in s['add'])
            rank = -len(places), solid
            if best is None or rank < best[0]:
                best = rank, r, dict(s), side, at
    if best is None:
        return None, why
    _, r, s, side, at = best
    s['add'] = [[round(float(v), 3) for v in a] for a in s['add']]
    s['cut'] = [[round(float(v), 3) for v in a] for a in s['cut']]
    s['body'] = [round(float(v), 3) for v in s['body']]
    if 'slant' in s:
        s['slant'] = [[round(float(v), 3) for v in a] for a in s['slant']]
    screws = '2 screws M3 x 25 with nuts' if best[0][0] == -2 else '1 screw M3 x 25 with a nut, and glue on the plate,'
    hold = f"{screws} through slots of {2 * SLOT:g} mm, plate at {'+' if side > 0 else '-'}{'xyz'[thick]}"
    return (
        dict(kind=kind, size=r['size'], fixing=r['fixing'], hold=hold, light=' '.join(f'{v:.1f}' for v in at)),
        s,
    ), []


def main(check):
    todo, _ = holders.jobs()
    ours = [r for r in rd(D.parent / 'planning/first_sensors.csv') if r['kind'] == 'T1' and r['first_line'] == 'ours']
    use = {(r['machine'], r['item']): r for r in rd(E / 'T1/use.csv')}
    was = {(r['machine'], r['item']): r['no'] for r in rd(D / 'Holders/holders.csv')}
    rows, shapes, bad = [], {}, []
    for n, r in enumerate(ours, 1):
        k = r['place'], r['item']
        got, why = one(todo, dict(machine=k[0], item=k[1]), use[k])
        bad += why if not got else []
        if got:
            h, s = got
            shapes[f'T{n}'] = s
            rows.append(dict(no=f'T{n}', instead_of=was[k], machine=k[0], item=k[1], variant=h['kind'], result='head with a plate', size=h['size'], fixing=h['fixing'], hold=h['hold'], material='nylon PA12 black, printed', quantity=1, light=h['light']))  # fmt: skip
    f = io.StringIO()
    if rows:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    out = E / 'T1/holders'
    for file, text in (('holders.csv', f.getvalue()), ('shapes.json', json.dumps(shapes, indent=1) + '\n')):
        if check:
            if not (out / file).exists() or (out / file).read_text(encoding='utf-8') != text:
                bad.append(f'{file} is old, run src/distanceholder.py')
        else:
            out.mkdir(exist_ok=True)
            (out / file).write_text(text, encoding='utf-8', newline='\n')
    print(f'{len(rows)} heads for T1 of {len(ours)} places | faults {len(bad)}', *bad, sep='\n' if bad else ' ')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main('--check' in sys.argv) else 0)
