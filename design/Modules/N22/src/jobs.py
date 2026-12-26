"""Job lists of N22 for every sensor in recipes.csv, once for a bench and once for N21, whose head lays the sensors into the nest. python jobs.py writes ../plan.json.

On a bench: a person lays one sensor in, closes the lid and presses the button of the page. N22 calibrates it and waits for the next.
In N21: an insert with the pockets of one kind lies in the pocket plate, tray.csv. The head takes a sensor, lays it into the nest, waits, and puts it back into its own pocket. The records say which pocket holds a sensor that failed.
"""

import csv
import importlib.util
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parents[1]
SLED, PRESS = 'N22/Y1', 'N22/Z2'
MOST = 700.0  # s: longest wait for one sensor. A distance sensor warms up and is read at 600 places


def read(name):
    with open(HERE / name, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def n21():
    s = importlib.util.spec_from_file_location('n21_jobs', HERE.parent / 'N21/src/jobs.py')
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def axes():
    """All stands at 0 while a sensor is laid in: sled in the north, press up. led: the program calibrator.py moves them, never a list."""
    H = {r['axis']: r for r in read('home.csv')}
    per = {SLED: 4000 / 8.0, PRESS: 4000 * 5 / 2.0}  # 4000 counts a turn, leads of 8 and 2 mm, gearbox 5
    return {a: dict(drives=[f'D3-02.{i + 1}'], kind='servo', per_mm=per[a], limits=[float(H[a]['limit_low']), float(H[a]['limit_high'])], edge=float(H[a]['edge_mm']), unit='mm', led=True) for i, a in enumerate((SLED, PRESS))}


def look(sensor, nr):
    return dict(by='meter', camera='', check='calibrate', nr=nr, board=sensor, most_s=MOST)


def bench(R):
    names = [f'calibrate {r["sensor"]}' for r in R]
    return dict(
        axes=axes(),
        moves={n + w: [] if w else [dict(to={SLED: 0.0}, seconds=0.1)] for n in names for w in ('', ' (way back)')},
        names={n: ['Lay the next sensor in'] for n in names},
        acts={},
        looks={n: {'0': [look(r['sensor'], 1)]} for n, r in zip(names, R)},
        products=names,
        brakes=[],
        watches=[],
        outputs=[],
        inputs=[],
    )


def pockets(t):
    """Places of the pockets of one insert, from the south west: x, y of contact 3 of the sensor in it, z of its bottom."""
    x, y, px, py, z = (float(t[k]) for k in ('x', 'y', 'pitch_x', 'pitch_y', 'bottom_z'))
    return [(x + i * px, y + k * py, z) for i in range(int(t['columns'])) for k in range(int(t['rows']))]


def inside(J, R):
    """The lists for N21: nozzle 3 holds every sensor by its flat spot."""
    G = {r['name']: float(r['value']) for r in read('geometry.csv')}
    P = {r['place']: r for r in read('places.csv')}
    trays = {r['sensor']: r for r in read('tray.csv')}
    lists = []
    for r in R:
        t = trays.get(r['sensor'])
        if not t:
            continue
        L = J.List(f'calibrate {r["sensor"]}')
        dx, dy, high = float(r['nozzle_x_mm']), float(r['nozzle_y_mm']), float(r['nozzle_z_mm'])
        nest = float(P['load']['x']) + dx, G['load_y'] + dy, G['plane_z'] + high
        L.act(J.on('pump'))
        have = J.nozzle(L, r['nozzle'], '')
        for n, (x, y, z) in enumerate(pockets(t)):
            L.go('Over the sensor', x=x + dx, y=y + dy, turn=0.0)
            L.go('Touch the sensor', z=z + high)
            L.act(J.on('vacuum', level=J.LEVEL))
            L.up('Lift the sensor')
            L.go('Over the nest', x=nest[0], y=nest[1])
            L.go('Lay it in', z=nest[2] - J.PRESS)
            L.act(J.off('vacuum'))
            L.up()
            L.looks.setdefault(str(len(L.moves)), []).append(look(r['sensor'], n + 1))
            L.go('Touch the sensor', z=nest[2])
            L.act(J.on('vacuum', level=J.LEVEL))
            L.up('Lift the sensor')
            L.go('Back over its pocket', x=x + dx, y=y + dy)
            L.go('Put it down', z=z + high)
            L.act(J.off('vacuum'))
            L.up()
        J.nozzle(L, '', have)
        L.act(J.off('pump'))
        L.go('Home', x=J.PARK[0], y=J.PARK[1], turn=0.0)
        lists.append(L)
    return lists


def reach(lists):
    """How far the axes of N21 go in these lists. Control/modules.py widens their limits to it."""
    out = {}
    for L in lists:
        for m in L.moves:
            for a, z in m['to'].items():
                lo, hi = out.get(a, (0.0, 0.0))
                out[a] = [min(lo, round(z - 0.02, 3)), max(hi, round(z + 0.02, 3))]
    return out


def main():
    R, J = read('recipes.csv'), n21()
    lists = inside(J, R)
    host = {k: {} for k in ('moves', 'acts', 'looks', 'names')}
    for L in lists:
        host['moves'][L.name], host['moves'][L.name + ' (way back)'] = L.moves, []
        host['acts'][L.name], host['looks'][L.name], host['names'][L.name] = L.acts, L.looks, L.names
    plan = dict(
        aim={},
        cameras=[],
        machines=dict(N22=bench(R)),
        inside=dict(N21=dict(axes=axes(), reach=reach(lists), products=[L.name for L in lists], **host)),
        more={},
        address=[],
        drives=[dict(drive=f'D3-02.{i + 1}', machine='N22', axis=a, motor=m, brake='no') for i, (a, m) in enumerate(((SLED, '17LS13'), (PRESS, '17HS19E')))],
    )
    (HERE / 'plan.json').write_text(json.dumps(plan, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    # the head of N21 only goes where the solids of N21 have been looked at: between the places of its places.csv
    span = {a: [min(p[i] for p in J.PLACES.values()) - J.PARK[i], max(p[i] for p in J.PLACES.values()) - J.PARK[i]] for i, a in enumerate((J.X, J.Y, J.Z))}
    bad = [f'{L.name}: {a} goes to {z}, places from {span[a]}' for L in lists for m in L.moves for a, z in m['to'].items() if a in span and not span[a][0] <= z <= span[a][1]]
    print('\n'.join(sorted(set(bad))) or f'{len(R)} sensors on the bench, {len(lists)} in N21')
    return len(bad)


if __name__ == '__main__':
    raise SystemExit(main())
