"""Makes everything for the panels of T1 and G1 and checks it: python make.py T1|G1 [place] [route]

place: finds places for the parts anew. route: lays the tracks anew. Without either: files, lists and checks only. Ends with an error if a check fails.
"""

import sys

import kit
import lists
import shapely.geometry as G
from panel import Panel


def t1(unit):
    """Ten boards. Seven get parts, two panels make a factory's 13 and one spare."""
    turn, places = {'low': 270, 'up': 90}, []
    for row in ('up', 'low'):
        for i in range(5):
            x = -66.3 + 26.8 * i
            places.append((x + 25, 11.0, 90, 'T1') if row == 'up' else (x, -11.0, turn['low'], 'T1'))
    order = [0, 1, 2, 3, 5, 6, 7]
    places = [(x, y, t, v if k in order else '') for k, (x, y, t, v) in enumerate(places)]
    rails = [G.box(-80, -60, -68.3, 60), G.box(-69, -9, 80, 9), G.box(67.9, -60, 80, 60), G.box(-80, 57, 80, 60), G.box(-80, -60, 80, -57)]
    return Panel(unit, places, rails, 2, 4.0, {}, 'P10K', (60.0, 5.0), (40.0, 5.0))


def g1(unit, stuff):
    """33 boards: 12 senders, 12 receivers, 4 that look at a surface and 5 empty ones. Three panels make a factory's pieces and spares."""
    places = []
    kind = ['S'] * 8 + [''] * 3 + ['R'] * 9 + [''] * 2 + ['S'] * 4 + ['R'] * 3 + ['X'] * 4
    y1, y2, y3 = 23.5, 10.0, -51.0  # row 1 upwards from rail A, row 2 downwards from it, row 3 upwards from rail B
    for i in range(33):
        x = -65.5 + 12.0 * (i % 11)
        places.append([(x + 10, y1, 90), (x, y2, 270), (x + 10, y3, 90)][i // 11] + (kind[i],))
    rails = [G.box(-80, -60, -67.5, 60), G.box(-69, 12, 80, 21.5), G.box(-69, -60, 80, -53), G.box(66.5, -60, 80, 60), G.box(-80, 55, 80, 60)]
    return Panel(unit, places, rails, 3, 5.0, stuff, 'R1K5', (72.0, 16.0), (72.0, 19.0))


def pad_of(name, k):
    """Pad of the test field for the data wire of sensor k. G1: in the order in which the wires come around the corners, so that none crosses another."""
    if name == 'T1':
        return 20 + k
    return 57 + k if k < 8 else 52 - (k - 11) if 11 <= k < 20 else 33 + k - 22 if k >= 22 else 0


def main():
    name, *todo = sys.argv[1:]
    here = kit.ELEC / name
    circuit = kit.module(here / 'circuit.py', 'unit_circuit')
    if 'place' in todo:
        place = kit.module(kit.HERE / 'place.py', 'place')
        best = min((place.run(circuit.unit(), circuit.NEAR, 1_000_000, seed, weight=getattr(circuit, 'WEIGHT', None)) for seed in (1, 2, 3)), key=lambda r: (r[1] > 0.3, r[2]))  # fmt: skip
        place.write(here / 'places.csv', best[0])
    u = circuit.unit(here / 'places.csv')
    if 'route' in todo or 'place' in todo:
        u.route(here / 'tracks.json')
    u.load(here / 'tracks.json')
    p = t1(u) if name == 'T1' else g1(u, circuit.STUFF)
    p.field = {n: 'GND' for n in (3, 4, 5, 6)} | {7: 'P24', 8: 'P24', 16: 'SWCLK', 19: 'TYPE'}
    pad = lambda k: pad_of(name, k)  # noqa: E731
    p.field |= {pad(k): f'SWDIO{k + 1}' for k, q in enumerate(p.places) if q[3]}
    if 'route' in todo or 'rails' in todo or 'place' in todo:
        p.route(here / 'rails.json')
    p.load(here / 'rails.json')
    bad, least = p.check()
    drill, n = p.files(here / 'made')
    bad += lists.write(name, here, circuit, p, least, drill, pad)
    p.picture(here / 'made/panel.png')
    print(f'{name}: {len(p.places)} boards, {sum(drill.values())} holes, smallest gap {least:.3f} mm, {len(bad)} faults')
    print('\n'.join(bad[:40]))
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
