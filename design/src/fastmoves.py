"""Does an outline program move fast into metal? A second reader, with exact shapes instead of a grid.

    python design/src/fastmoves.py [NAME ...]     plays the programs in design/Outlines, or those with a name in it
    python design/src/fastmoves.py --test         plants faults in a small program, and each has to be noticed

For each fast move down it asks: how much of the disc under the cutter did no earlier move clear down to there? outlines.py asks the same
question for each program that it writes, so a fault stands in Outlines/index.csv. Its other reader works on a grid of 0.4 to 0.8 mm and
does not see a rest that is thinner. Foils under 0.1 mm do not count: they come from rounding.
"""

import math
import multiprocessing as mp
import pathlib
import re
import sys

import numpy as np
import shapely
import shapely.geometry as G

H = pathlib.Path(__file__).resolve().parents[1]
FOIL = 0.05  # mm, half as thick as the thinnest rest that counts
_a = np.arange(96) * math.tau / 96
DISC = np.concatenate(
    [np.stack([np.cos(_a), np.sin(_a)], 1) * k for k in (0.999, 0.93, 0.8, 0.5)] + [np.zeros((1, 2))]
)  # points to look at


def tools(text):
    return {int(n): float(d) for n, d in re.findall(r'\(T(\d+) MILL ([\d.]+)', text)}


def metal(cut, stock, way, z, r):
    """Area that a cutter of radius r meets on its way at the height z. First a look at points, then the exact shapes where one of them is not clear."""
    x0, y0, x1, y1 = way
    long = math.dist((x0, y0), (x1, y1))
    u = np.linspace(0, 1, max(1, math.ceil(long / 0.5)) + 1 if long else 1)
    P = np.concatenate([np.stack([x0 + (x1 - x0) * u + a, y0 + (y1 - y0) * u + b], 1) for a, b in DISC * r])
    b = stock.bounds
    P = P[(P[:, 0] > b[0]) & (P[:, 0] < b[2]) & (P[:, 1] > b[1]) & (P[:, 1] < b[3])]
    if not len(P):
        return 0.0
    q = cut
    lo, hi = P.min(0), P.max(0)
    q = q[
        (q[:, 5] <= z + 1e-6)
        & (np.minimum(q[:, 0], q[:, 2]) - q[:, 4] <= hi[0])
        & (np.maximum(q[:, 0], q[:, 2]) + q[:, 4] >= lo[0])
        & (np.minimum(q[:, 1], q[:, 3]) - q[:, 4] <= hi[1])
        & (np.maximum(q[:, 1], q[:, 3]) + q[:, 4] >= lo[1])
    ]
    open_ = np.ones(len(P), bool)
    for part in np.array_split(q, len(q) // 400 + 1):  # which points did no earlier move clear?
        if not len(part) or not open_.any():
            continue
        s, e = part[:, :2], part[:, 2:4] - part[:, :2]
        v = P[open_][:, None] - s
        k = np.clip((v * e).sum(2) / np.maximum((e * e).sum(1), 1e-12), 0, 1)
        open_[open_] = (((v - k[..., None] * e) ** 2).sum(2) > part[:, 4] ** 2 + 1e-9).all(1)
    if not open_.any():
        return 0.0
    line = lambda c: G.LineString([c[:2], c[2:4]]) if tuple(c[:2]) != tuple(c[2:4]) else G.Point(c[:2])
    foot = line(way).buffer(r, quad_segs=16).intersection(stock)
    foot = foot.difference(shapely.union_all([line(c).buffer(c[4]) for c in np.unique(q, axis=0)]))
    return foot.buffer(-FOIL).area


def faults(text, tool=None):
    """Says each fast move that meets metal: line, place, depth, area of the metal under the cutter."""
    tool = tool or tools(text)
    block = re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)\)', text)
    stock = G.box(0, 0, float(block[1]), float(block[2]))
    x, y, z, d, fast, bad = -20.0, -20.0, 50.0, 0.0, True, []
    cut, n = np.zeros((1024, 6)), 0  # x, y, x, y, radius, the higher of both ends
    for i, line in enumerate(text.splitlines(), 1):
        line = re.sub(r'\(.*?\)', '', line)
        w = {a: float(b) for a, b in re.findall(r'([A-Z])(-?[\d.]+)', line)}
        g = [float(b) for b in re.findall(r'G([\d.]+)', line)]
        if 91 in g:
            break
        if 'T' in w and 'M' in w:
            d = tool[int(w['T'])]
        fast = True if 0 in g else False if 1 in g else fast
        if not set(w) & set('XYZ'):
            continue
        nx, ny, nz = w.get('X', x), w.get('Y', y), w.get('Z', z)
        if fast and nz < 0 and (nz < z or (nx, ny) != (x, y)):
            left = metal(cut[:n], stock, (x, y, nx, ny), nz, d / 2 - FOIL)
            if left > 0.005:
                bad.append(f'line {i}: fast to X{nx:g} Y{ny:g} Z{nz:g} with {d:g} mm, {left:.2f} mm2 of metal below')
        if min(z, nz) < 0 and d:
            if n == len(cut):
                cut = np.concatenate([cut, np.zeros_like(cut)])
            cut[n] = x, y, nx, ny, d / 2, max(z, nz) if (x, y) != (nx, ny) else min(z, nz)
            n += 1
        x, y, z = nx, ny, nz
    return bad


def one(p):
    return p.name, faults(p.read_text(encoding='utf-8'))


def test():
    """A pocket in two layers. A wide cutter leaves a rest in the upper one, and a small cutter has to work below it."""
    head = '(OUTLINE, SIDE x+, BLOCK 40 X 30 X 20)\n(T1 MILL 10)\n(T2 MILL 2)\nT1 M6\nG0 X-20. Y-20.\nG0 Z5.\n'
    wide = 'G0 X-6. Y10.\nG0 Z-4.\nG1 X20. Y10. F500\nG0 Z5.\n'  # in at the open side, clears Y 5 to 15 down to 4 mm
    small = 'T2 M6\nG0 X{x} Y{y}\nG0 Z{z}\nG1 Z-6. F200\nG0 Z5.\n'
    ok = [
        ('over cleared ground', head + wide + small.format(x=10, y=10, z=-3.9)),
        ('close to the wall, but beside it', head + wide + small.format(x=10, y=13.95, z=-3.9)),
        ('down slowly', head + wide + 'T2 M6\nG0 X10. Y16.\nG0 Z0.5\nG1 Z-6. F100\nG0 Z5.\n'),
        ('beside the block', head + wide + small.format(x=-3, y=10, z=-8)),
    ]
    wrong = [
        ('a rest of 1 mm beside the cleared ground', head + wide + small.format(x=10, y=15, z=-3.9)),
        ('0.3 mm of rest', head + wide + small.format(x=10, y=14.3, z=-3.9)),
        ('deeper than cleared', head + wide + small.format(x=10, y=10, z=-4.5)),
        ('nothing cleared at all', head + small.format(x=10, y=10, z=-1)),
        ('sideways while low', head + wide + 'T2 M6\nG0 X10. Y10.\nG0 Z-3.9\nG0 X10. Y20.\nG0 Z5.\n'),
    ]
    out = [f'{n}: {faults(t)}' for n, t in ok if faults(t)] + [f'{n}: not noticed' for n, t in wrong if not faults(t)]
    print(
        '\n'.join(
            out + [f'fast moves: planted faults noticed: {sum(bool(faults(t)) for _, t in wrong)} of {len(wrong)}']
        )
    )
    return bool(out)


def main():
    if '--test' in sys.argv:
        return test()
    only = [a for a in sys.argv[1:] if not a.startswith('-')]
    P = sorted(p for p in (H / 'Outlines').glob('*_o_*.nc') if not only or any(o in p.name for o in only))
    with mp.Pool(6) as pool:
        all_ = list(pool.imap_unordered(one, P, 8))
    assert len(all_) == len(P), f'{len(P) - len(all_)} programs ended without a result'
    got = [q for q in all_ if q[1]]
    for n, b in sorted(got):
        print(f'  {n}: {len(b)} | {b[0]}')
    print(f'fast moves: {len(P)} programs played, {len(got)} with a fast move into metal')
    return bool(got)


if __name__ == '__main__':
    sys.exit(main())
