"""Draws the long mill from data/shapes.csv without its housing, with bars on the bed: docs/media/long-mill.jpg.

python design/LongMill/src/draw.py"""

import importlib.util
import math

import machine as m
from machine import DOWN, FRONT, HOME, PLANE, RACK_Y, RACK_Z

HIDE = ('housing', 'house', 'door', 'cabinet', 'chain arm', 'cable chain', 'hatch')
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
    for i in range(3):  # pallets of the mill cell with small blanks
        y = 1322 + 262 * i
        more.append((box(-250, 250, y - 120, y + 120, 263, 288), ALU))
        for k in range(4 + i):
            w = 460 / (4 + i)
            more.append((box(-230 + w * k, -230 + w * k + w - 14, y - 100, y + 60 + 20 * i, 293, 310 + 18 * i), BLANK))
    for x, w, h in ((-250, 60, 40), (-160, 60, 40), (-70, 80, 50), (30, 80, 50), (130, 40, 80), (200, 40, 80)):  # bars
        more.append((box(x, x + w, 2050, 2650, 313, 313 + h), BLANK))
        more += [(box(x - 5, x + w + 5, y, y + 30, 263, 313), ALU) for y in (2120, 2540)]
    more.append((box(-280, 270, 2860, 3490, PLANE, PLANE + 25), BLANK))  # a large plate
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
        (at(0, 1500, 480), 'nine pallets of the mill cell fit'), (at(0, 3150, 460), 'blanks up to 2.4 m, bars up to 3 m'), (at(-900, 2500, 360), 'suction, water and air'),
    ]  # fmt: skip
    tool.draw(HOME.parents[1] / 'docs/media/long-mill.jpg', HIDE, texts, HOME, (-38, 30), more, halo=True)


if __name__ == '__main__':
    main()
