"""Draws the mill cell from data/shapes.csv, without housing and cabinet, with a real pallet of data/pallets.csv: docs/media/mill-cell.jpg."""

import csv
import importlib.util
import math

from cell import CHANGE, DISC, HOME, PALLET, POCKETS, RING, STORE, TOP, XP, YT
from pallet import B

HIDE = ('housing', 'hatch', 'hinge', 'cabinet')
ALU, IRON, BLANK, TOOL = (0.70, 0.76, 0.86), (0.55, 0.57, 0.62), (0.95, 0.72, 0.30), (0.35, 0.37, 0.42)


def shape(kind, a, b, r=0.0):
    return dict(shape=kind, r=r) | {k + e: v for e, p in (('0', a), ('1', b)) for k, v in zip('xyz', p)}


def table(name):
    with open(HOME / name, encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def pallet(row, high, bars, y, z):
    """A pallet with its blanks and bars. high: size of each blank. Places count from the left front corner of the pallet."""
    x0, y0, up = XP - 250, y - 120, z + PALLET
    out = [(shape('box', (x0, y0, z), (XP + 250, y + 120, up)), ALU)]
    out.append((shape('box', (x0 + 20, y0, up), (x0 + 480, y0 + 10, up + B['bar_high'])), IRON))
    for q in bars:
        back = y0 + float(q['bar'])  # the next row leans on this face
        out.append((shape('box', (x0 + 20, back - B['bar_deep'], up), (x0 + 480, back, up + B['bar_high'])), IRON))
    for q in row['programs'].split('|'):
        name, at = q.split('@')
        a, b, c = high[name]
        u, v, *turned = (float(w) for w in at.split(','))
        a, b = (b, a) if turned else (a, b)
        lo = up + B['board']
        out.append((shape('box', (x0 + u, y0 + v, lo), (x0 + u + a, y0 + v + b, lo + c)), BLANK))
    return out


def main():
    spec = importlib.util.spec_from_file_location('motor_draw', HOME.parent / 'Motors/src/draw.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    thicker = {r['program']: float(r['thicker'] or 0) for r in table('data/flanks.csv')}
    high = {}
    for r in table('data/work.csv'):
        x, y = float(r['x']), float(r['y'])
        high[r['program']] = max(x, y), min(x, y), float(r['z']) + thicker.get(r['program'], 0.0)
    good = sorted(table('data/pallets.csv'), key=lambda r: (abs(int(r['blanks']) - 9), -float(r['covered'])))
    bars, more = table('data/clamps.csv'), []
    for row, y, z in zip(good, (YT, STORE, STORE), (TOP, TOP - 130, TOP - 260)):
        more += pallet(row, high, [q for q in bars if q['pallet'] == row['pallet']], y, z)
    for i in range(POCKETS):
        w = 2 * math.pi * i / POCKETS
        x, y = DISC[0] + RING * math.cos(w), DISC[1] + RING * math.sin(w)
        more += [
            (shape('rod', (x, y, CHANGE - 30), (x, y, CHANGE + 28), 13), TOOL),
            (shape('rod', (x, y, CHANGE - 80), (x, y, CHANGE - 30), 5), TOOL),
        ]
    texts = [
        ((XP, 2392, 880), 'spindle'), ((DISC[0], DISC[1], 715), 'tool disc'), ((XP + 200, YT - 100, 420), 'pallet on the table'),
        ((XP + 330, STORE, 790), 'store for three pallets'), ((5037, 2825, 750), 'chips'),
    ]  # fmt: skip
    # seen from the aisle, from above and from the right
    tool.draw(HOME.parents[1] / 'docs/media/mill-cell.jpg', HIDE, texts, HOME, (180 + 28, 34), more, halo=True)


if __name__ == '__main__':
    main()
