"""Writes data/around.csv: every body of the frame and of the other machines near the motor cell, as boxes in the world.

python design/Motors/src/around.py. Runs with the tools of design/src, which know where every machine stands.
"""

import json
import pathlib
import sys

import numpy as np

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'design/src'))
import layout  # noqa: E402
import lightparts  # noqa: E402
import rails  # noqa: E402
from kit import write  # noqa: E402

NEAR = np.array([[4150, 0, 0], [6030, 1000, 1420]], float)


def frame():
    """The bars of the frame. Its tubes are built up to 10 mm wider than the solid bars it was calculated with, so each box holds both."""
    P = lightparts.Lists()
    solid = {i: np.array([r[1:4], np.add(r[1:4], r[4:7])], float) for i, r in P.src.items()}
    built = {i: np.array([lo, np.add(lo, size)], float) for i, (lo, size, _) in P.box.items()}
    return np.array([[np.minimum(b[0], built[i][0]), np.maximum(b[1], built[i][1])] for i, b in solid.items()])


def main():
    source = json.loads((ROOT / 'design/data/source.json').read_text(encoding='utf8'))
    shifts, mounts = rails.mounts()
    groups = {'frame': frame()}
    for name in shifts:
        plain = 'N02' if name.startswith('N02') else name
        if plain not in source or name not in mounts:
            continue
        fixed, moving = layout.local(dict(source[plain], room=layout.ROOM.get(plain, [])))
        groups[name] = np.concatenate([layout.world(mounts[name], shifts[name], b) for b in (fixed, moving)])
    out = []
    for name, b in groups.items():
        b = b[(b[:, 0] < NEAR[1]).all(1) & (b[:, 1] > NEAR[0]).all(1)]
        for q in np.unique(b.reshape(-1, 6).round(1), axis=0):
            out.append(dict(zip(('of', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1'), (name, *(f'{v:g}' for v in q)))))
    write('data/around.csv', out)
    print(len(out), 'bodies near the cell, of', ', '.join(sorted({r['of'] for r in out})))


if __name__ == '__main__':
    main()
