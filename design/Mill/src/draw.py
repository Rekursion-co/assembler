"""Draws the mill cell from data/shapes.csv, without housing and cabinet, with a real pallet of data/pallets.csv: docs/media/mill-cell.jpg."""

import csv
import importlib.util
import math

from cell import CHANGE, DISC, HOME, PALLET, POCKETS, RING, STORE, TOP, XP, YT

HIDE = ('housing', 'hatch', 'cabinet')
ALU, IRON, BLANK, TOOL = (0.70, 0.76, 0.86), (0.55, 0.57, 0.62), (0.95, 0.72, 0.30), (0.35, 0.37, 0.42)


def shape(kind, a, b, r=0.0):
    return dict(shape=kind, r=r) | {k + e: v for e, p in (('0', a), ('1', b)) for k, v in zip('xyz', p)}


def pallet(row, high, y, z):
    """A pallet with its blanks. high: height of each blank."""
    x0, y0 = XP - 234, y - 118
    out = [(shape('box', (XP - 250, y - 120, z), (XP + 250, y + 120, z + PALLET)), ALU)]
    for q in row['programs'].split('|'):
        name, at = q.split('@')
        a, b, c = high[name]
        dx, dy = (float(v) for v in at.split(','))
        out.append(
            (shape('box', (x0 + dx, y0 + dy, z + PALLET + 5), (x0 + dx + a, y0 + dy + b, z + PALLET + 5 + c)), BLANK)
        )
    return out


def main():
    spec = importlib.util.spec_from_file_location('motor_draw', HOME.parent / 'Motors/src/draw.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    with open(HOME / 'data/work.csv', encoding='utf8', newline='') as f:
        high = {r['program']: (max(float(r['x']), float(r['y'])), min(float(r['x']), float(r['y'])), float(r['z'])) for r in csv.DictReader(f)}  # fmt: skip
    with open(HOME / 'data/pallets.csv', encoding='utf8', newline='') as f:
        good = sorted(csv.DictReader(f), key=lambda r: (abs(int(r['blanks']) - 9), -float(r['covered'])))
    more = (
        pallet(good[0], high, YT, TOP)
        + pallet(good[1], high, STORE, TOP - 130)
        + pallet(good[2], high, STORE, TOP - 260)
    )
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
