"""Does the housing of the long mill stop a broken cutter? Writes data/guard.csv.

python design/LongMill/src/guard.py [--check | --test]. The thickness of each wall comes from data/shapes.csv, the method and its sources from inputs/guard.csv.
The formula is made for steel plates and small hard bodies. We hold it against the impact tests of the IFA, see the first row of the table.
It says nothing about old polycarbonate: oil and coolant make it brittle, so a pane has a date after which it is changed.
"""

import csv
import io
import math
import pathlib
import sys

HOME = pathlib.Path(__file__).resolve().parents[1]
FILE = HOME / 'data/guard.csv'
INCH, FOOT_POUND = 25.4, 1.35582
WALLS = ('Housing left', 'Housing front', 'Housing back', 'Housing roof', 'Guide cover', 'Hatch', 'Door 1', 'Door 2')


def table(path):
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def pierced(P, joule, dia):
    """Steel in mm that such a body just pierces."""
    return (joule / FOOT_POUND / (P['threshold'] * P['steel_grade'] * (dia / INCH) ** 1.5)) ** (2 / 3) * INCH


def bodies(P, cutters):
    """What can fly: (words, gram, m/s, diameter of the end that hits)."""
    turn = lambda n: n * 2 * math.pi / 60  # noqa: E731
    big = max(cutters, key=lambda r: (float(r['dia']), float(r['out'])))
    d, out = float(big['dia']), float(big['out'])
    rim = turn(P['rpm']) * d / 2000
    gram = lambda long: math.pi / 4 * d**2 * long * P['carbide'] / 1000  # noqa: E731
    bent = P['carbide_bend'] * out**2 / (3 * P['carbide_E'] * d / 2)  # way of its tip when it breaks at the collet
    rolls = turn(P['rpm']) * P['holder_r'] / 1000 / 3  # a turning cylinder that lands on the bed keeps a third as speed
    return [
        (f'edge of a cutter of {d:g} mm, broken off at its full speed', gram(2.2 * d), rim, d),
        (f'cutter {big["id"]}, {out:g} mm long, whirls and breaks at the collet', gram(out), turn(P['rpm']) * bent / 1000, d),
        ('projectile of the test at the speed of the largest cutter', P['test_g'], rim, 30.0),
        ('tool holder with its cutter comes loose, lands on the bed and rolls, the cutter hits first', P['holder_kg'] * 1000, rolls, d),
        ('drill of an angle head, broken', P['head_g'], turn(P['head_rpm']) * P['head_r'] / 1000, 8.0),
    ]  # fmt: skip


def thick(S):
    """Of a sheet: its shortest side. A folded one is drawn as a box with a pocket, and what the pocket leaves is the metal."""
    q = next(r for r in S if r['what'] == 'add')
    t = min(float(q[k + '1']) - float(q[k + '0']) for k in 'xyz')
    if t < 10:
        return t
    w = next(r for r in S if r['what'] == 'cut' and r['shape'] == 'box')
    left = [d for k in 'xyz' for d in (float(w[k + '0']) - float(q[k + '0']), float(q[k + '1']) - float(w[k + '1']))]
    return min(d for d in left if d > 0.1)


def walls(shapes, parts):
    """The thinnest sheet of each wall: {name: (material, mm)}."""
    out = {}
    for r in parts:
        name = next((w for w in WALLS if r['name'] == w or r['name'].rstrip(' 0123456789') == w), None)
        if name:
            t = thick([s for s in shapes if s['name'] == r['name']])
            if name not in out or t < out[name][1]:
                out[name] = r['material'], t
    return out


def rows(P, cutters, shapes, parts):
    out = []

    def line(what, wall, material, t, gram, speed, dia):
        joule = gram / 2000 * speed**2
        if material == 'polycarbonate':
            need, have, unit = joule, P['pane_J'], 'J'
        else:
            need = P['design'] * pierced(P, joule, dia)
            have, unit = t * (P['aluminium'] if material.startswith('EN') else 1), 'mm of steel'
        out.append(dict(body=what, gram=round(gram), m_s=round(speed, 1), joule=round(joule, 1), wall=wall, material=material, mm=round(t, 2),
                        needs=round(need, 2), has=round(have, 2), unit=unit, reserve=round(have / need, 2)))  # fmt: skip

    line('impact test of the IFA: 3 mm of steel stopped it', 'test plate', 'steel', 3, P['test_g'], 115, 30)
    for body, gram, speed, dia in bodies(P, cutters):
        for wall, (material, t) in walls(shapes, parts).items():
            line(body, wall, material, t, gram, speed, dia)
        line(body, 'pane of a door', 'polycarbonate', 6, gram, speed, dia)
    return out


def faults(R):
    bad = [f'{r["wall"]}: {r["body"]}: reserve {r["reserve"]}' for r in R if r['reserve'] < 1]
    have = {r['wall'] for r in R}
    return bad + [f'no {w} in the table' for w in WALLS if w not in have]


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def read():
    P = {r['name']: float(r['value']) for r in table('inputs/guard.csv')}
    return P, table('inputs/cutters.csv') + table('../Mill/inputs/cutters.csv'), table('data/shapes.csv'), table('data/parts.csv')  # fmt: skip


def test():
    """Planted faults: each has to be noticed."""

    def paper(X):
        q = next(r for r in X[2] if r['name'] == 'Housing left')
        q['x1'] = float(q['x0']) + 0.6

    def soft(X):
        for r in X[2]:
            if r['name'] == 'Door 1' and r['what'] == 'add':
                r['x1'] = float(r['x0']) + 1

    plant = (
        ('a spindle with 60,000 rpm', lambda X: X[0].update(rpm=60000)),
        ('a tool holder of 3 kg', lambda X: X[0].update(holder_kg=3)),
        ('a wall of 0.6 mm', paper),
        ('no hood at the hatch', lambda X: X[3].remove(next(r for r in X[3] if r['name'] == 'Hatch'))),
        ('doors of aluminium of 1 mm', soft),
    )
    seen = 0
    for name, do in plant:
        X = read()
        assert not faults(rows(*X)), 'faults before anything was planted'
        do(X)
        bad = faults(rows(*X))
        seen += bool(bad)
        print('noticed' if bad else 'MISSED ', name, bad[:1])
    print(f'planted faults noticed: {seen} of {len(plant)}')
    return seen < len(plant)


def main():
    if '--test' in sys.argv:
        return test()
    R = rows(*read())
    bad, new = faults(R), text(R)
    if '--check' not in sys.argv:
        FILE.write_text(new, encoding='utf-8', newline='\n')
    elif not FILE.exists() or FILE.read_text(encoding='utf-8') != new:
        bad.append('data/guard.csv is old')
    least = min(R[1:], key=lambda r: r['reserve'])
    print(f'{len(R)} rows, least reserve {least["reserve"]}: {least["wall"]}, {least["body"]}. faults {len(bad)}')
    for b in bad:
        print('   ', b)
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
