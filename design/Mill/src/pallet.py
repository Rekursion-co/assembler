"""Draws a pallet of the mill cell with three of its bars. Writes the tables in pallet/data and weights.json for plan.py.

python design/Mill/src/pallet.py. Sizes: inputs/pallet.csv. x along the pallet, y across it, both from its left front corner,
z from its top. A bar stands in the grooves of the pallet and is the stop for the row behind it. Its flat screws push
the row in front of it against the next bar, or against the fixed stop. The blanks are an example.
"""

import csv
import json
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod  # noqa: E402

kit.HOME = HOME / 'pallet'
AL, ST = 'EN AW-6082', 'C45'
with open(HOME / 'inputs/pallet.csv', encoding='utf8', newline='') as f:
    B = {r['name']: float(r['value']) for r in csv.DictReader(f)}
# an example: depth of each row, and its blanks as (left end, length, height, [clamps])
ROWS = (
    (60.0, ((20.0, 150.0, 25.0, [70, 130]), (190.0, 100.0, 12.0, [230]), (310.0, 172.0, 40.0, [350, 430]))),
    (45.0, ((20.0, 60.0, 45.0, [50]), (100.0, 60.0, 45.0, [130]), (180.0, 40.0, 30.0, [190]), (240.0, 240.0, 8.0, [270, 350, 450]))),
    (72.0, ((16.0, 300.0, 15.0, [70, 170, 250]), (335.0, 145.0, 50.0, [370, 450]))),
)  # fmt: skip
EDGE = (14.0, 7.8)  # the lips of the table lie on this lower edge
SINK = 5.3  # head of an M5
LEFT = (B['long'] - B['bar_long']) / 2
M5_KG = 0.0039


def ribs(front, deep):
    """Middle of each rib under a bar: a groove stands 3 mm behind the front of every place, and every 4 mm from there."""
    first, n = B['groove_first'], round(B['wide'] / B['raster'])
    return [v for v in (first + B['raster'] * i for i in range(n)) if front - deep + 1 < v < front - 1]


def pallet(c):
    long, wide, high = B['long'], B['wide'], B['high']
    grooves = [B['groove_first'] + B['raster'] * i for i in range(round(wide / B['raster']))]
    half = B['groove_wide'] / 2
    cut = [box(-1, EDGE[0], -1, wide + 1, -EDGE[1], 1), box(long - EDGE[0], long + 1, -1, wide + 1, -EDGE[1], 1), box(long / 2 - 131, long / 2 + 131, 6.7, 17.3, -high - 1, -high + 6)]  # fmt: skip
    cut += [box(EDGE[0], long - EDGE[0], v - half, v + half, -B['groove_deep'], 1) for v in grooves]
    rows = (wide - B['bar_deep'] / 2 - B['hole_first_v']) / B['raster'] + 1  # places of a bar
    holes = B['holes'] * rows / B['families'] + B['stop_screws']
    body = box(0, long, 0, wide, -high, 0)
    lo, hi = [0, 0, -high], [long, wide, 0]
    kg = (kit.volume(body) - sum(kit.volume(s, lo, hi) for s in cut) - holes * math.pi / 4 * 4.2**2 * (B['thread_mm'] + 2.5)) * 2.7e-6  # fmt: skip
    p = c.add('Pallet', 'base', body, 'mill', AL, cut, kg=round(kg, 3), note=f'about {holes:.0f} threads M5, not drawn')
    c.hold(p, 'floor', 'pressed up against the lips of the table')
    return p


def bar(c, name, deep, front, p):
    """The body of a stop or a bar whose stop face stands at y = front."""
    half = B['rib_wide'] / 2
    body = [box(LEFT, LEFT + B['bar_long'], front - deep, front, 0, B['bar_high'])]
    body += [box(LEFT, LEFT + B['bar_long'], v - half, v + half, -B['rib_high'], 0) for v in ribs(front, deep)]
    return body


def build():
    c = Cell()
    p = pallet(c)
    stop = c.add('Front stop', 'base', bar(c, 'stop', B['stop_deep'], B['stop_deep'], p), 'mill', ST, note='stays on the pallet')  # fmt: skip
    for i in range(int(B['stop_screws'])):
        x = B['hole_first_u'] + 2 * B['hole_each'] * i
        c.screw('M5', 20, (x, B['stop_deep'] / 2, B['bar_high']), (0, 0, -1), [stop, p], sink=SINK)
    at = B['stop_deep']
    for deep, blanks in ROWS:
        end = at + deep
        front = at + math.ceil((deep + B['bar_deep'] + B['play']) / B['raster']) * B['raster']
        back = front - B['bar_deep']
        out = back - end  # how far the jaws stand out
        for u, long, high, tight in blanks:
            board = c.add('Board', 'base', box(u + 2, u + long - 2, at, end - 5, 0, B['board']), 'sheet', 'POM-C')
            work = c.add('Blank', 'base', box(u, u + long, at, end, B['board'], B['board'] + high), 'mill', AL)
            c.hold(board, 'Pallet', 'lies on it')
            c.hold(work, board, 'pressed by the clamps against the bar in front of it')
        used = {t for q in blanks for t in q[3]}
        cut = []
        clamps = [B['clamp_first'] + B['clamp_each'] * i for i in range(int(B['clamps']))]
        for x in clamps:
            w = B['pocket_wide'] / 2
            cut.append(box(x - w, x + w, back - 1, back + B['pocket_deep'], -2, B['bar_high'] + 1))
            cut.append(rod('y', x, B['screw_axis'], 3.02, back, front + 1))
        b = c.add('Bar', 'base', bar(c, 'bar', B['bar_deep'], front, p), 'mill', ST, cut=cut)
        group = f'Jaws at {front:g}'
        for x in clamps:
            face = end if x in used else back
            w, z, tip = B['jaw_wide'] / 2, B['screw_axis'], face + B['jaw_deep'] - B['dog_mm']
            jaw = c.add('Jaw', group, box(x - w, x + w, face, face + B['jaw_deep'], 0.3, B['jaw_top']), 'mill', ST, cut=rod('y', x, z, 2.1, tip, face + 5))  # fmt: skip
            s = c.buy('Clamp screw', group, [rod('y', x, z, 2, tip, tip + 3), rod('y', x, z, 3, tip + 3, tip + B['screw_long'])], 'screw M6x12 with pin')  # fmt: skip
            c.hold(s, b, 'thread M6')
            c.hold(jaw, s, 'its pin turns in the jaw, a drop of silicone keeps it from falling off')
        # one turn of the key moves a jaw by the lead of M6
        c.axis(group, group, 'base', 'slide', (0, -1, 0), (0, 0, 0), 0, B['stroke'] - out, 0, 'none', 1.0, 'each jaw by itself, by hand', speed=2, accel=20)  # fmt: skip
        step = round((front - B['bar_deep'] / 2 - B['hole_first_v']) / B['raster']) % int(B['families'])
        for i in range(step, int(B['holes']), int(B['families'])):
            x = B['hole_first_u'] + B['hole_each'] * i
            c.screw('M5', 20, (x, front - B['bar_deep'] / 2, B['bar_high']), (0, 0, -1), [b, p], sink=SINK)
        print(f'{b}: stop face at {front:g}, jaws {out:g} mm out')
        at = front
    return c


if __name__ == '__main__':
    cell = build()
    cell.save()
    kg = {n: sum(p['kg'] for p in cell.parts if p['base'] in n) for n in (('Pallet', 'Front stop'), ('Bar', 'Jaw', 'Clamp screw'))}  # fmt: skip
    whole, bars = kg.values()
    # less what the holes for the screws M5 with their heads take out of a bar, 22 in each. The screws themselves count too
    holes = B['holes'] * math.pi / 4 * (5.4**2 * (B['bar_high'] - SINK) + 9**2 * SINK) * 7.85e-6
    out = dict(pallet=round(whole + B['stop_screws'] * M5_KG, 2), bar=round(bars / len(ROWS) - holes + 6 * M5_KG, 2))
    (HOME / 'pallet/data/weights.json').write_text(json.dumps(out) + '\n', encoding='utf8', newline='\n')
    print(len(cell.parts), 'parts |', out)
