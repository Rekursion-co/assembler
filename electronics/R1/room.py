"""Finds a place for the boards R1 of every rail, as near as possible to the old one, and writes room.csv.

python room.py      about half a minute. Reads the places of all machines through design/src/rails.py

A box holds the board with 5 mm around it and is 60 mm deep for each board: spacers, board, sockets of 12 mm, plugs and the bend of their wires.
Boards of one rail lie on top of each other or side by side. verify/src/models/rail_room.rs looks at the result without this program.
"""

import csv
import itertools
import json
import pathlib
import sys
from collections import Counter

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
DESIGN = HERE.parents[1] / 'design'
sys.path.insert(0, str(DESIGN / 'src'))
import numpy as np  # noqa: E402
import rails  # noqa: E402

LONG, WIDE, DEEP, STEP, FAR = 170.0, 130.0, 60.0, 20.0, 400.0
HOT = {
    'N17': (240.0, 200.0, 60.0)
}  # 10.6 W for its winches: this box has 0.1 m2 to the air and stays below 60 C, rail_board.new_box


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def shapes(n, rail=''):
    """All ways to lay n boards: beside each other along the length or the width, or one above the other."""
    if rail in HOT:
        assert n == 1
        yield from itertools.permutations(HOT[rail])
        return
    for a, b, c in itertools.product(range(1, n + 1), repeat=3):
        if a * b * c == n:
            yield from itertools.permutations((LONG * a, WIDE * b, DEEP * c))


def main():
    lanes = json.loads((DESIGN / 'data/lanes.json').read_text())
    solid = [rails.frame()] + [b for b, _ in rails.world().values()]
    solid.append(np.array([[a, b] for *_, a, b in rails.motor_boxes()], float))
    solid.append(np.array([lanes['aisle'], *lanes['way'].values()], float))
    solid = np.concatenate(solid)
    count = Counter(r['rail'] for r in read(HERE / 'boards.csv'))
    old = {}
    for r in read(DESIGN / 'Electrical/rails.csv'):
        low, size = np.array([float(r[k]) for k in 'xyz']), np.array([float(v) for v in r['box'].split('x')])
        old[r['rail']] = (low, size)
    place, out = {}, []
    for n in sorted(old, key=lambda n: -count[n]):
        middle = old[n][0] + old[n][1] / 2
        others = [place.get(k, (v[0], v[0] + v[1])) for k, v in old.items() if k != n]
        near = np.concatenate([solid, np.array(others)])
        best = None
        for size in sorted(set(shapes(count[n], n))):
            size = np.array(size)
            way = np.arange(-FAR, FAR + 1, STEP)
            p = np.stack(np.meshgrid(way, way, way, indexing='ij'), -1).reshape(-1, 3)
            p = p[np.abs(p).sum(1) <= (best[0] if best else FAR) + 0.1] + middle - size / 2
            for low, high in near[((near[:, 0] < middle + FAR + size) & (near[:, 1] > middle - FAR - size)).all(1)]:
                p = p[~((p < high - 0.5) & (p + size > low + 0.5)).all(1)]
            if len(p):
                d = np.abs(p + size / 2 - middle).sum(1)
                k = int(d.argmin())
                if best is None or d[k] < best[0] - 0.1:
                    best = (float(d[k]), p[k], size)
        if best is None:
            print('NO ROOM', n, count[n])
            continue
        place[n] = (best[1], best[1] + best[2])
        out.append(
            (
                n,
                count[n],
                *(round(float(v), 1) for v in best[1]),
                'x'.join(f'{v:g}' for v in best[2]),
                round(best[0]),
                'x'.join(f'{v:g}' for v in old[n][1]),
            )
        )
    with open(HERE / 'room.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('rail boards x y z box moved_mm old_box'.split())
        w.writerows(sorted(out))
    print(
        len(out),
        'of',
        len(old),
        'rails have room. Farthest',
        max(r[6] for r in out),
        'mm from the old place,',
        sum(r[6] > 0 for r in out),
        'move at all',
    )


if __name__ == '__main__':
    main()
