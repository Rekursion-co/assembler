"""Follows the two jets of the tool nozzle from the mouth to the tool. Writes data/jets.csv.

python design/Lathe/src/jets.py [--check | --test]. The flow of the tool pump comes from Motors/made/duty.csv, the two bores share it by their area,
the water falls on its way, and at each place of the turret the first thing in its way has to be the tool that works there. Every planned hole of
data/turned.json is drilled once more: does the jet meet the drill, or the face of the work beside it? --check: is the file old? --test plants
faults. Calculated, no water has flowed yet.
"""

import csv
import io
import json
import math
import pathlib
import sys

import numpy as np

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
for d in (DESIGN / 'src', HOME / 'src'):
    sys.path.insert(0, str(d))
import cell  # noqa: E402  first, because each cell has a file of this name
import cellclash  # noqa: E402

OUT = HOME / 'data/jets.csv'
THROUGH = 0.8  # share of a bore that the water fills, as in src/ownduty.py
FLOWS = (0.7, 1.0, 1.2)  # the pump gives less or more than calculated
NEAR = 3.0  # mm from the middle of the jet to the tip: the water spreads on the tool
SERVES = dict(turn='turn', thread='turn', drill='drill', bore='drill')
PLACE = {n: (-60.0 * i if i <= 3 else 360.0 - 60.0 * i) for i, n in enumerate(cell.STATIONS)}


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def flow():
    return next(float(r['gives']) for r in rows(DESIGN / 'Motors/made/duty.csv') if r['key'] == 'coolant_tools')


def fall(p, w, v, step=0.5):
    """Places of the middle of the jet, mm, one for each half millimetre that it falls."""
    p, w = np.array(p, float), np.array(w, float) * v * 1000
    out, t = [], 0.0
    for z in np.arange(p[2], cell.ZC - 1.0, -step):
        t = (w[2] + math.sqrt(w[2] ** 2 + 2 * 9810 * (p[2] - z))) / 9810
        out.append(p + w * t - np.array([0, 0, 4905.0 * t * t]))
    return np.array(out)


def first(c, path, half, station):
    """What stands in the way of a jet at one place of the turret: the first part, and the height."""
    at = list(c.home)
    at[c.number['Turret']] = PLACE[station]
    ring = [(half * math.cos(a), half * math.sin(a), 0) for a in np.arange(0, 2 * math.pi, math.pi / 4)] + [(0, 0, 0)]
    P = (path[4:, None] + np.array(ring)[None]).reshape(-1, 3)  # its first 2 mm lie at the mouth
    best = (-1e9, '')
    for b in c.parts:
        turn, move = c.pose(b.group, at)
        on = b.has((P - move) @ turn, 0.0)
        if on.any():
            best = max(best, (float(P[on][:, 2].max()), b.name))
    return best


def holes(path, sleeve, change=1.0):
    """Share of the way of each planned hole on which the jet meets the drill or the face of the work, worst hole first."""
    out = []
    lists = json.loads((HOME / 'data/turned.json').read_text(encoding='utf-8'))['lists']
    ahead, up = sleeve - path[:, 0], path[:, 2] - cell.ZC  # mm in front of the sleeve, and above the middle of the drill
    for name, x in lists.items():
        for s in x['sides']:
            rim = next((o['line'][0][1] for o in s['ops'] if o['do'] == 'turn'), x['bar'] / 2)
            for o in s['ops']:
                if o['at'] == 'turn':
                    continue
                deep, free = o.get('deep', o.get('z')), -o['tip'] - cell.DRILL
                r = (o['bar'] if o['do'] == 'bore' else o['d']) / 2
                face = free - deep * (np.arange(24) + 0.5) / 24  # the work comes nearer to the sleeve
                lands = ahead[np.argmax(up <= r)]
                # it is on the drill before it comes to the work, or it runs down the face
                good = [lands <= f or np.interp(f, ahead, up) <= rim for f in face]
                out.append((sum(good) / len(good), f"{o['tool']} in {name}"))
    return sorted(out)


def table(c=None, jets=None, share=1.0):
    c, jets = c or cellclash.Cell('Lathe'), jets or cell.jets()
    total = sum(math.pi * j[2] ** 2 for j in jets.values())
    sleeve = cell.PX + cell.TOOL_X - 50.0
    bad, out = [], []
    for name, (p, w, half, aim) in jets.items():
        part = math.pi * half**2 / total
        speed = flow() * share / 6e4 / (total * 1e-6) / THROUGH
        off, stops, holed = 0.0, set(), ''
        for k in FLOWS:
            path = fall(p, w, speed * k)
            off = max(off, float(np.linalg.norm((path[-1] if name == 'turn' else path[-3])[:2] - np.array(aim)[:2])))
            for station in (s for s, j in SERVES.items() if j == name):
                z, what = first(c, path, half, station)
                stops.add(what or 'nothing')
                if what != f'Tool {station}':
                    bad.append(f'{name} at the station {station}, {k:g} of the flow: meets {what or "nothing"} at {z - cell.ZC:.0f} mm above the tool')
            if name == 'drill':
                H = holes(path, sleeve)
                holed = min(holed or 1.0, H[0][0])
                bad += [f'{name}, {k:g} of the flow: misses {n} on {1 - g:.0%} of its way' for g, n in H if g < 0.9]
        if off > NEAR:
            bad.append(f'{name}: lands {off:.1f} mm beside its aim')
        out.append(dict(jet=name, bore_mm=round(2 * half, 2), l_min=round(flow() * share * part, 3), m_s=round(speed, 2), falls_mm=round(p[2] - cell.ZC, 1), beside_mm=round(off, 1),
                        meets=' and '.join(sorted(stops)), planned_holes=len(holes(path, sleeve)) if name == 'drill' else '', least_met=round(holed, 2) if holed != '' else ''))  # fmt: skip
    P = {r['name']: r['value'] for r in rows(HOME / 'inputs/process.csv')}
    for name, key in (('turn', 'coolant_turn_mm'), ('drill', 'coolant_drill_mm')):
        if abs(float(P[key]) - 2 * jets[name][2]) > 1e-6:
            bad.append(f'{name}: the drawing has a bore of {2 * jets[name][2]:g} mm, inputs/process.csv {P[key]}')
    return out, bad


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def test():
    """Faults that the table has to notice."""
    whole = cell.jets()

    def bent(name, axis, degrees):
        J = dict(whole)
        p, w, r, aim = J[name]
        a, (x, y, z) = math.radians(degrees), w
        w = (x * math.cos(a) - z * math.sin(a), y, x * math.sin(a) + z * math.cos(a)) if axis == 'x' else (x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a))
        return J | {name: (p, w, r, aim)}

    def moved(name, by):
        p, w, r, aim = whole[name]
        return dict(whole) | {name: (tuple(a + b for a, b in zip(p, by)), w, r, aim)}

    def changed(name, by):
        c = cellclash.Cell('Lathe')
        b = c.by[name]
        for q in b.add:
            q.lo, q.hi, q.a, q.b = q.lo + by, q.hi + by, q.a + by, q.b + by
        b.lo, b.hi = b.lo + by, b.hi + by
        return c

    # name: (the cell, the jets, share of the flow)
    F = {'the nozzle as it is': (None, whole, 1.0), 'the bore for turning 6 degrees off': (None, bent('turn', 'y', 6), 1.0), 'the same to the side': (None, bent('turn', 'x', 6), 1.0),
         'the bore for drills 12 degrees flatter': (None, bent('drill', 'x', 12), 1.0), 'the bore for drills 12 degrees steeper': (None, bent('drill', 'x', -25), 1.0),
         'a third of the flow': (None, whole, 0.33), 'the mouth over the sleeve': (None, moved('drill', (18, 0, 0)), 1.0), 'the mouth 8 mm to the side': (None, moved('drill', (0, 8, 0)), 1.0),
         'the lock stands under the nozzle': (changed('Turret lock', np.array([-50.0, 40.0, 0.0])), whole, 1.0), 'a bore that is not the one of the pump': (None, {k: (*v[:2], v[2] * 1.3, v[3]) for k, v in whole.items()}, 1.0)}  # fmt: skip
    n = 0
    for name, (c, j, k) in F.items():
        ok = bool(table(c, j, k)[1]) != (name == 'the nozzle as it is')
        n += ok
        if not ok:
            print('  not noticed:', name)
    print(f'jets: {n} of {len(F)} as expected')
    return n == len(F)


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(0 if test() else 1)
    R, bad = table()
    if '--check' in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding='utf-8') != text(R):
            bad.append('data/jets.csv is old: python Lathe/src/jets.py')
    else:
        OUT.write_text(text(R), encoding='utf-8', newline='\n')
    for b in bad:
        print('  ', b)
    print(f"jets of the tool nozzle: {', '.join(r['jet'] + ' ' + str(r['l_min']) + ' l/min, ' + str(r['beside_mm']) + ' mm beside its aim' for r in R)} | faults {len(bad)}")
    sys.exit(1 if bad else 0)
