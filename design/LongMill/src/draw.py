"""Draws the long mill from data/shapes.csv without its housing, with bars on the bed: docs/media/long-mill.jpg.

python design/LongMill/src/draw.py"""

import importlib.util
import math

import machine as m
from machine import DOWN, FRONT, HOME, RACK_Y, RACK_Z

HIDE = ('housing', 'house', 'door', 'guide cover', 'guide bracket', 'button', 'wall nut', 'cross plug', 'cabinet', 'chain arm', 'cable chain', 'hatch')
ALU, BLANK, TOOL = (0.70, 0.76, 0.86), (0.95, 0.72, 0.30), (0.35, 0.37, 0.42)


def shape(kind, a, b, r=0.0):
    d = (0.0, -FRONT, DOWN)
    a, b = ([v + e for v, e in zip(p, d)] for p in (a, b))
    return dict(shape=kind, r=r) | {k + e: v for e, p in (('0', a), ('1', b)) for k, v in zip('xyz', p)}


def box(x0, x1, y0, y1, z0, z1):
    return shape('box', (x0, y0, z0), (x1, y1, z1))


def main():
    spec = importlib.util.spec_from_file_location('motor_draw', HOME.parent / 'Motors/src/draw.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    more = []
    # what lies on the strips of the bed: pallets of the mill cell, bars on second strips, and a long plate between blocks
    size = {r['name']: float(r['value']) for r in m.kit.table(HOME / 'inputs/bed.csv')}
    low, left = m.TABLE + size['strip_high'], size['left'] + size['start']
    strip = lambda i: m.WORK[2] + size['first'] + size['strip_each'] * i
    for x, y in ((left, 1200), (left + 264, 1200), (left, 1720)):
        more.append((box(x, x + 240, y, y + 500, low, low + 25), ALU))
        for k in range(4):
            v = y + 18 + 118 * k
            more += [(box(x + 30, x + 190, v, v + 100, low + 30, low + 52 + 16 * (k % 3)), BLANK), (box(x + 194, x + 212, v, v + 100, low + 25, low + 37), TOOL)]  # fmt: skip
    block = lambda x, i, z: (
        box(x, x + size['block_deep'], strip(i) - 26, strip(i) + 26, z, z + size['block_high']),
        TOOL,
    )
    top = low + size['riser_high']
    for i in (10, 12):
        more.append((box(size['left'], size['left'] + 440, strip(i) - 27, strip(i) + 27, low, top), ALU))
        more += [block(left + 80 * k - 18.2, i, top) for k in range(6)]
    more += [(box(left + 80 * k, left + 80 * k + 60, 2330, 2700, top + 5, top + 45), BLANK) for k in range(5)]
    more.append((box(left, left + 440, 2790, 3590, low + 5, low + 30), BLANK))
    more += [block(x, i, low) for i in (14, 16, 18) for x in (left - 18.2, left + 440.2)]
    for i in range(m.head.POCKETS):
        w = 2 * math.pi * i / m.head.POCKETS
        x, y = m.DISC_AT(w)
        c = m.head.CHANGE
        more += [(shape('rod', (x, y, c - 30), (x, y, c + 28), 13), TOOL), (shape('rod', (x, y, c - 80), (x, y, c - 30), 5), TOOL)]  # fmt: skip
    for x in m.HEADS:
        more += [(box(x - 25, x + 25, RACK_Y - 32, RACK_Y + 32, RACK_Z - 64, RACK_Z - 4), TOOL), (shape('rod', (x, RACK_Y, RACK_Z - 4), (x, RACK_Y, RACK_Z + 28), 10), TOOL),
                 (shape('rod', (x, RACK_Y - 90, RACK_Z - 48), (x, RACK_Y + 90, RACK_Z - 48), 4), TOOL)]  # fmt: skip
    at = lambda x, y, z: (x, y - FRONT, z + DOWN)
    texts = [
        (at(0, 2392, 900), 'head of the mill cell'), (at(-503, 2150, 640), 'tool disc'), (at(40, 940, 500), 'rack with eight angle heads'),
        (at(-60, 1330, 400), 'pallets on 20 strips'), (at(0, 3150, 460), 'blanks up to 2.4 m, bars up to 3 m'), (at(-900, 2500, 360), 'suction, water and air'),
    ]  # fmt: skip
    tool.draw(HOME.parents[1] / 'docs/media/long-mill.jpg', HIDE, texts, HOME, (-38, 30), more, halo=True)


if __name__ == '__main__':
    main()
