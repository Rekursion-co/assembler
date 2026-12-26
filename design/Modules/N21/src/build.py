"""Builds every solid of N21, looks for collisions in all its working places and with its neighbours, and writes STEP, parts, holes and joints:
"C:/Program Files/FreeCAD 26.3/bin/python.exe" build.py [--travel [1 | 2] | --write]

Millimetres. x = 0, y = 0 is the middle of the board on the cart of N18 while it stands at N16. z = 0 is the upper face of the sole plate of N18.
x runs away from the west end of the line, y along the cart towards the aisle, z up. In the line: x + 176, y + 339, z + 1980.
Everything is drawn with the nozzle at REF. Group y moves along y, group x along x and y, group z in all three directions.
"""

import FreeCAD  # isort: skip  (removes names that were imported before it)
import csv
import math
import pathlib
import sys

import Part

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(OUT.parent / 'tools'))
import solids  # noqa: E402
from solids import AL, PARTS, V, add, box, cut, cx, cy, cz, drill, fuse, screw, share, slab, table_of  # noqa: E402

LINE = (176.0, 339.0, 1980.0)

BOARD = 145.0  # upper side of the board after N18 has lowered it
REF = (131.0, 35.0, 179.0)  # nozzle in the middle of all three strokes
NX, NY, NZ = REF
YB = NY + 111  # back of the X unit
TRAVEL = 200.0  # height of the nozzle on all long ways
ZONES = ((-55.0, 62.0, -108.0, 102.0), (62.0, 318.0, -25.0, 184.0))  # x0 x1 y0 y1 where the nozzle may be
LANES = (12, 16, 16, 24, 24, 44)  # width of the tapes in the drawn cassette
RACK = 143.0  # height of the tip of a nozzle in the rack
SLOTS = (270.0, 292.0, 314.0)
PIN = (-33.0, 4.0)  # pin that pulls the tape, from the nozzle
SIDE = 8.0  # a lane is this much wider than its tape, because the reel is
FIRST = 122.0  # x where the lanes begin
#         pocket, hole to pocket, both from EIA-481-C, figures 5 and 6
TAPE = {12: (8.2, 5.5), 16: (12.1, 7.5), 24: (20.1, 11.5), 32: (23.0, 14.2), 44: (35.0, 20.2)}


def unit(name, rail, mid, base, along, up, buy, group, motor, who):
    """Linear unit KK60: rail length, middle of the rail on its base face, direction to the motor, direction from the base to the carriage. Carriage at mid."""
    a, u = V(*along), V(*up)
    side = a.cross(u)
    o = V(*mid)

    def block(a0, a1, half, u0, u1):
        p = [o + a * i + side * j + u * k for i in (a0, a1) for j in (-half, half) for k in (u0, u1)]
        lo, hi = [min(getattr(q, c) for q in p) for c in 'xyz'], [max(getattr(q, c) for q in p) for c in 'xyz']
        return box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])

    h = rail / 2
    body = fuse(block(-h, h, 30, 0, 24), block(-h - 11, -h, 29.8, 0, 44.5), block(h, h + 59, 29.8, 0, 44.5))
    add(name, body, group, 'bought', buy=buy)
    add(name + '_carriage', block(-41, 41, 21, 24, 33), base, 'bought', note='part of ' + name, count=0, buy='')
    add(name + '_motor', block(h + 59, h + 59 + motor[1], 21.2, 23 - 21.2, 23 + 21.2), group, 'bought', buy=motor[0], wire=who)


# ---------------------------------------------------------------- stand
def stand():
    x0, x1, y0, y1 = 366.0, 590.0, -30.0, 455.0
    outline = [(114, -308), (352, -308), (352, -30), (590, -30), (590, 440), (114, 440)]
    add('base', slab(outline, 'z', 0, 8), 'fixed', AL + ', plate 8 mm', 'Lies on the sole plate of N18. The whole module stands on it and is carried on it')
    for n, x in (('wall_west', 395.0), ('wall_east', 555.0)):
        add(n, box(x, x + 10, -30, 400, 8, 277), 'fixed', AL + ', plate 10 mm', 'Mill the lower and the upper edge of both walls in one clamping: 269.00 +-0.03 high')
    for n, y in (('end_south', -27.0), ('end_north', 387.0)):
        s = box(405, 555, y, y + 10, 8, 277)
        s = cut(s, box(430, 530, y - 1, y + 11, 60, 200)) if n == 'end_south' else cut(s, box(430, 530, y - 1, y + 11, 40, 120))
        add(n, s, 'fixed', AL + ', plate 10 mm', 'The opening lets cables and hoses through')
    add('deck', box(x0, x1, y0, y1, 277, 287), 'fixed', AL + ', plate 10 mm', 'Upper face flat within 0.05 over its length: it carries the Y unit and the rail')
    add('rail_bar', box(550, 570, -10, 390, 287, 307), 'fixed', AL + ', bar 20 x 20', 'Lifts the rail to the height of the Y unit. Mill to 20.00 +-0.03')
    add('y_rail', box(554, 566, -10, 390, 307, 315), 'fixed', 'bought', buy='rail MGN12, 400 mm')
    add('y_shoe', cut(box(546.5, 573.5, YB + 45 - 22.7, YB + 45 + 22.7, 310, 320), box(553, 567, -100, 500, 300, 315.2)), 'y', 'bought', buy='carriage MGN12H')
    for x in (400.0, 560.0):
        screw('M5', 20, ['base'], 'wall_west' if x == 400 else 'wall_east', [(x, y, 0) for y in (0.0, 120.0, 250.0, 370.0)], (0, 0, 1), sunk=True, deep=16)
        screw('M5', 25, ['deck'], 'wall_west' if x == 400 else 'wall_east', [(x, y, 287) for y in (-15.0, 180.0, 385.0)] if x == 560 else [(x, y, 287) for y in (-17.5, 395.5)], (0, 0, -1), sunk=True, deep=18)
    for n, y in (('end_south', -22.0), ('end_north', 392.0)):
        for x, w, way in ((395.0, 'wall_west', (1, 0, 0)), (565.0, 'wall_east', (-1, 0, 0))):
            screw('M5', 25, [w], n, [(x, y, z) for z in (40.0, 142.0, 245.0)], way, sunk=True, deep=18)
    mid = YB + 45
    unit('y_unit', 400, (400, mid, 287), 'y', (0, 1, 0), (0, 0, 1), 'JKK60-10-C-400-A1-F5', 'fixed', ('42CME06', 107), 'Y')
    screw('M5', 14, ['y_unit'], 'deck', [(400 + s * 15, mid - 200 + a, 291.7) for s in (-1, 1) for a in (50, 150, 250, 350)], (0, 0, -1), deep=10, note='head lies in the rail of the unit, 4.7 below its bed')
    screw('M4', 16, ['rail_bar'], 'deck', [(560, y, 295) for y in (15.0, 115.0, 240.0, 365.0)], (0, 0, -1), sink=12, deep=10, note='the rail covers the heads')
    screw('M3', 14, ['y_rail'], 'rail_bar', [(560, y, 310.5) for y in (5.0, 55.0, 105.0, 155.0, 205.0, 255.0, 305.0, 355.0, 380.0)], (0, 0, -1), deep=13, note='every second hole of the rail')
    # feet: through the sole plate of N18 into its deck panel. They need eight new holes there
    screw('M6', 16, ['base'], 'N18 sole plate', [(p, q, 6) for p, q in ((128, 420), (360, 420), (575, 428), (575, -18), (380, -18), (128, -276), (338, -276), (128, 200))], (0, 0, -1), sink=2, deep=10, note='M6 thread through the 10 mm sole plate of N18')


# ---------------------------------------------------------------- bridge
def bridge():
    y = YB
    add('foot', box(368, 590, y - 4, y + 85, 320, 330), 'y', AL + ', plate 10 mm', 'Bolted to the carriage first, then to the shoe of the rail. The shoe may find its place')
    add('back', box(116, 590, y, y + 10, 330, 412), 'y', AL + ', plate 10 mm', 'Holds the X unit. Front face flat within 0.05')
    for i, x in enumerate((372.0, 572.0)):
        add(f'gusset_{i + 1}', slab([(y + 10, 330), (y + 80, 330), (y + 80, 338), (y + 18, 404), (y + 10, 404)], 'x', x, x + 10), 'y', AL + ', plate 10 mm')
        screw('M5', 25, ['foot'], f'gusset_{i + 1}', [(x + 5, y + b, 320) for b in (42.0, 70.0)], (0, 0, 1), sunk=True, deep=18)
        screw('M5', 20, ['back'], f'gusset_{i + 1}', [(x + 5, y, z) for z in (345.0, 388.0)], (0, 1, 0), sunk=True, deep=13)
    screw('M5', 25, ['foot'], 'back', [(x, y + 5, 320) for x in (395.0, 450.0, 505.0, 555.0)], (0, 0, 1), sunk=True, deep=18)
    screw('M5', 16, ['foot'], 'y_unit_carriage', [(400 + s * 15, y + 45 + t * 15, 330) for s in (-1, 1) for t in (-1, 1)], (0, 0, -1), sunk=True, note='M5 thread of the carriage, 8 deep')
    screw('M3', 10, ['foot'], 'y_shoe', [(560 + s * 10, y + 45 + t * 10, 327) for s in (-1, 1) for t in (-1, 1)], (0, 0, -1), sink=3, note='M3 thread of the shoe, 3.5 deep')
    unit('x_unit', 500, (NX, y, 381), 'x', (1, 0, 0), (0, -1, 0), 'JKK60-10-C-500-A1-F5', 'y', ('42CME06', 107), 'X')
    screw('M5', 14, ['x_unit'], 'back', [(NX - 250 + a, y - 4.7, 381 + s * 15) for s in (-1, 1) for a in (250, 350, 450)], (0, 1, 0), deep=10, note='head lies in the rail of the unit. The first two pairs of holes hang free over the cart')


# ---------------------------------------------------------------- head
def head():
    x, y, t = REF
    front = YB - 33  # face of the X carriage
    add('saddle', box(x - 35, x + 35, front - 10, front, 316, 446), 'x', AL + ', plate 10 mm')
    screw('M5', 16, ['saddle'], 'x_unit_carriage', [(x + a, front - 10, 381 + b) for a in (-15, 15) for b in (-15, 15)], (0, 1, 0), sunk=True, note='M5 thread of the carriage, 8 deep')
    unit('z_unit', 200, (x, front - 10, 381), 'z', (0, 0, 1), (0, -1, 0), 'JKK60-5-C-200-A1-F5', 'x', ('42CME08-BZ', 139), 'Z')
    screw('M5', 14, ['z_unit'], 'saddle', [(x + a, front - 14.7, 381 + b) for a in (-15, 15) for b in (-50, 50)], (0, 1, 0), deep=10, note='head lies in the rail of the unit')
    face = front - 43  # face of the Z carriage
    add('packer', box(x - 25, x + 25, face - 15, face, 351, 411), 'z', AL + ', bar 60 x 15', 'Brings the head plate in front of the end cap of the unit')
    pl = slab([(x - 25, 416), (x + 25, 416), (x + 46, 330), (x + 46, 199), (x - 46, 199), (x - 46, 330)], 'y', face - 23, face - 15)
    add('head_plate', pl, 'z', AL + ', plate 8 mm', 'Flat within 0.05. The lower edge is the datum of the head')
    screw('M5', 30, ['head_plate', 'packer'], 'z_unit_carriage', [(x + a, face - 23, 381 + b) for a in (-15, 15) for b in (-15, 15)], (0, 1, 0), sunk=True, note='M5 thread of the carriage, 8 deep')
    p0, p1 = face - 23, face - 15  # front and back of the head plate
    # turning motor with the nozzle
    add('motor_ledge', cut(fuse(box(x - 14, x + 14, p0 - 24, p0, t + 41, t + 45), box(x - 14, x + 14, p0 - 8, p0, t + 24, t + 45)), cz(15.2, x, y, t + 20, t + 50)), 'z', AL + ', bar 30 x 25, milled')
    screw('M3', 14, ['head_plate'], 'motor_ledge', [(x + a, p1, t + 35.5) for a in (-10.5, 10.5)], (0, -1, 0), deep=8)
    motor = fuse(box(x - 10, x + 10, y - 10, y + 10, t + 45, t + 83), cz(5, x, y, t + 38, t + 97))
    add('theta_motor', motor, 'z', 'bought', buy='NEMA 8 hollow shaft', wire='R')
    screw('M2', 6, ['motor_ledge'], 'theta_motor', [(x + a, y + b, t + 41) for a in (-8, 8) for b in (-8, 8)], (0, 0, 1), note='mark the holes from the delivered motor')
    add('nozzle_holder', cz(12, x, y, t + 16, t + 38), 'z', 'bought', note='length assumed', buy='holder for Juki 500 nozzles, 5 mm shaft')
    add('nozzle', fuse(cz(5, x, y, t, t + 10), cz(10, x, y, t + 10, t + 16)), 'z', 'bought', note='length assumed', buy='Juki 505, 506, 508')
    # camera that looks down
    lens = t + 22
    arm = fuse(box(x + 15, x + 23, y - 46, p0, lens + 26, lens + 34), box(x + 15, x + 23, p0 - 9, p0, lens + 10, lens + 34), box(x - 14, x + 23, y - 46, y - 18, lens + 30, lens + 34))
    add('camera_arm', cut(arm, box(x - 9, x + 9, y - 41, y - 23, lens + 29, lens + 35)), 'z', 'PETG, printed', 'Four outlines, 40 % filling')
    screw('M3', 16, ['head_plate'], 'camera_arm', [(x + 19, p1, t + b) for b in (36.0, 46.0)], (0, -1, 0), deep=8, note='thread insert M3 in the printed part')
    add('camera_down', fuse(cz(14, x, y - 32, lens, lens + 16), box(x - 12.5, x + 12.5, y - 44, y - 20, lens + 16, lens + 23)), 'z', 'bought', buy='IMX335-USB', wire='USB')
    screw('M2', 10, ['camera_arm'], 'camera_down', [(x + a, y - 32 + b, lens + 34) for a in (-10.5, 10.5) for b in (-10, 10)], (0, 0, -1), note='with a sleeve of 7 mm and a nut below the camera')
    add('light_down', box(x - 25, x - 17, y - 46, y - 18, lens + 14, lens + 18), 'z', 'bought', note='glued to the camera arm', buy='LED-BAR-28', wire='24 V switched')
    # pin that pulls the tape
    add('pin_magnet', fuse(box(x - 40, x - 26, p0 - 16, p0, t + 25, t + 55), cz(1.3, x - 33, p0 - 8, t + 6, t + 25)), 'z', 'bought', note='push magnet, 10 mm stroke, spring return. Pin 1.3 mm, hardened', buy='push magnet 24 V, 10 mm', wire='24 V switched')
    screw('M3', 12, ['head_plate'], 'pin_magnet', [(x - 33, p1, t + b) for b in (36.0, 46.0)], (0, -1, 0), note='shim with washers to the thread of the delivered magnet')
    # probes: 64 in two rows, the same pads on every board
    py = y + 36
    b0, b1 = t + 21, t + 57
    low = cut(box(x - 45, x + 45, p1, py + 9, b0, b0 + 10), *(cz(1.32, x + s * 2.54 - 39.37, py + r, b0 - 1, b0 + 11) for s in range(32) for r in (-1.27, 1.27)))
    high = cut(box(x - 45, x + 45, p1, py + 9, b1 - 6, b1), *(cz(1.32, x + s * 2.54 - 39.37, py + r, b1 - 7, b1 + 1) for s in range(32) for r in (-1.27, 1.27)))
    add('probe_plate_low', low, 'z', 'PEEK or FR4, plate 10 mm', 'Drill all 64 holes of both plates together, 1.32 +0.02, place within 0.05. Clear of static')
    add('probe_plate_high', high, 'z', 'PEEK or FR4, plate 6 mm')
    for i, a in enumerate((-41.5, 41.5)):
        add(f'probe_post_{i + 1}', box(x + a - 3.5, x + a + 3.5, p1 + 0.0, p1 + 9, b0 + 10, b1 - 6), 'z', AL + ', bar 10 x 10')
        screw('M2.5', 12, ['probe_plate_low'], f'probe_post_{i + 1}', [(x + a, p1 + 4.5, b0 + 4)], (0, 0, 1), sink=4, deep=8)
        screw('M2.5', 12, ['probe_plate_high'], f'probe_post_{i + 1}', [(x + a, p1 + 4.5, b1)], (0, 0, -1), deep=8)
    screw('M4', 16, ['head_plate'], 'probe_plate_low', [(x + a, p0, b0 + 5.5) for a in (-36, 0, 36)], (0, 1, 0), sunk=True, deep=11)
    pins = [cz(1.32, x + s * 2.54 - 39.37, py + r, b0, b1 + 6) for s in range(32) for r in (-1.27, 1.27)] + [cz(1.0, x + s * 2.54 - 39.37, py + r, t + 12, b0) for s in range(32) for r in (-1.27, 1.27)]
    add('probes', Part.makeCompound(pins), 'z', 'bought', count=64, buy='P75-B1 with receptacle R75', wire='64 wires 0.25 mm2')


# ---------------------------------------------------------------- tapes
def cassette():
    """All tapes, their reels and the winder of the cover films. It lifts out as one piece, so a second one can be loaded beside the line."""
    xw, xe = 114.0, 344.0
    side = [(-212, 8), (66, 8), (66, 117), (-70, 117), (-84, 176), (-108, 176), (-120, 126), (-212, 126)]
    for n, a in (('cheek_west', xw), ('cheek_east', xe)):
        s = slab(side, 'x', a, a + 6)
        s = cut(s, box(a - 1, a + 7, -206, -194, 106, 127), cx(12, -200, 106, a - 1, a + 7), cx(16, -96, 162, a - 1, a + 7), box(a - 1, a + 7, -170, -110, 30, 100), box(a - 1, a + 7, -30, 26, 30, 90))
        add(n, s, 'fixed', AL + ', plate 6 mm', 'Bearing seat 16H7. The rod of the reels lies in the open slot')
    for n, y0 in (('bar_south', -72.0), ('bar_north', 34.0)):
        add(n, box(xw + 6, xe, y0, y0 + 16, 97, 117), 'fixed', AL + ', bar 20 x 16')
        for a, way in ((xw, (1, 0, 0)), (xe + 6, (-1, 0, 0))):
            screw('M5', 20, ['cheek_west' if way[0] > 0 else 'cheek_east'], n, [(a, y0 + 5, 107)], way, deep=16)
    for n, y0 in (('foot_bar_south', -104.0), ('foot_bar_north', 34.0)):
        add(n, box(xw + 6, xe, y0, y0 + 16, 8, 24), 'fixed', AL + ', bar 16 x 16')
        for a, way in ((xw, (1, 0, 0)), (xe + 6, (-1, 0, 0))):
            screw('M5', 20, ['cheek_west' if way[0] > 0 else 'cheek_east'], n, [(a, y0 + 8, 16)], way, deep=16)
        screw('M5', 16, [n], 'base', [(xx, y0 + 8, 16.5) for xx in (160.0, 304.0)], (0, 0, -1), sink=7.5, deep=8, note='these four screws hold the whole cassette. Hand screws with a knob do as well')
    add('reel_rod', cx(12, -200, 106, xw - 2, xe + 8), 'fixed', 'steel, rod 12h9')
    x = FIRST
    spool = []
    for i, w in enumerate(LANES):
        wide = w + SIDE
        pocket, off = TAPE[w]
        c = x + wide / 2  # middle of the tape
        hole = c - w / 2 + 1.75  # row of round holes, on the west side of the tape
        pc = hole + off
        s = box(x + 0.1, x + wide - 0.1, -80, 60, 117, 145.2)
        s = cut(s, box(c - w / 2 - 0.2, c + w / 2 + 0.2, -81, 61, 144.4, 146), box(pc - pocket / 2 - 0.4, pc + pocket / 2 + 0.4, -81, 61, 120.5, 145), box(hole - 1.2, hole + 1.2, -20, 56, 138, 145))
        s = cut(s, *(cy(1.0, 0, 0, 0, 1) for _ in ()))
        n = f'lane_{i + 1}_{w}mm'
        add(n, s, 'fixed', AL + f', bar {math.ceil(wide)} x 30', f'Lane for tape of {w} mm. The ledge of the tape is 0.8 below the upper face')
        cover = cut(
            box(x + 0.1, x + wide - 0.1, -76, 60, 145.2, 146.0),
            box(pc - pocket / 2 - 0.6, pc + pocket / 2 + 0.6, 14, 14 + min(28, max(12, pocket + 3)), 145, 147),
            box(hole - 1.4, min(hole + 1.4, pc - pocket / 2 + 2), -20, 56, 145, 147),
            box(c - w / 2 + 3.2, c + w / 2 - 0.4, 9.5, 11.5, 145, 147),
        )
        add(f'cover_{i + 1}_{w}mm', cover, 'fixed', 'stainless steel 0.8 mm', 'Window for the part, slot for the pin, slot for the cover film. Break all edges')
        q = [(x + 2.1, yy, 146) for yy in (-60.0, 5.0)] + [(x + wide - 2.1, yy, 146) for yy in (-60.0, 5.0)]
        screw('M2', 6, [f'cover_{i + 1}_{w}mm'], n, q, (0, 0, -1), deep=8)
        for b, yy in (('bar_south', -60.0), ('bar_north', 46.0)):
            screw('M4', 30, [b], n, [(x + 3.3, yy, 97)] + ([(x + wide - 4.0, yy, 97)] if w > 32 else []), (0, 0, 1), deep=12, note='from below')
        reel = cut(cx(178, -200, 106, x + 0.6, x + wide - 0.6), cx(13, -200, 106, x, x + wide))
        add(f'reel_{i + 1}', reel, 'fixed', 'work', note='comes with the parts. Larger reels are wound over', count=0)
        spool.append(fuse(cx(16, -96, 162, x + 1, x + wide - 1), cx(26, -96, 162, x + 1, x + 2.5), cx(26, -96, 162, x + wide - 2.5, x + wide - 1)))
        x += wide
    assert x <= 342.0, x
    add('film_shaft', cx(8, -96, 162, xw, xe + 24), 'fixed', 'steel, rod 8h6', 'Grooves 1.4 deep for O-rings 6 x 2 under each spool. The spools slip on them')
    add('film_spools', cut(Part.makeCompound(spool), cx(8.3, -96, 162, 100, 400)), 'fixed', 'PETG, printed', 'One spool for each lane, as wide as the lane less 2 mm', count=len(LANES))
    for n, a in (('film_bearing_west', xw + 0.5), ('film_bearing_east', xe + 0.5)):
        add(n, cut(cx(16, -96, 162, a, a + 5), cx(8, -96, 162, a - 1, a + 6)), 'fixed', 'bought', buy='688-2RS')
    m0 = xe + 6
    add('film_bracket', cut(fuse(box(m0, m0 + 3, -126, -66, 128, 140), box(m0, m0 + 40, -126, -66, 128, 131), box(m0 + 27, m0 + 30, -126, -66, 131, 176)), cx(14, -96, 162, m0 + 20, m0 + 40)), 'fixed', 'steel 3 mm, bent', 'Mark the holes of the motor from the delivered motor')
    screw('M4', 10, ['film_bracket'], 'cheek_east', [(m0 + 3, y, 135.5) for y in (-104.0, -88.0)], (-1, 0, 0), deep=6, out=1.0)
    add('film_motor', fuse(box(m0 + 30, m0 + 43, -112, -80, 146, 178), cx(6, -96, 162, m0 + 18, m0 + 30)), 'fixed', 'bought', note='the drum of the motor stands up behind its gears', buy='RM-ASMO-05Y', wire='24 V switched')
    screw('M3', 8, ['film_bracket'], 'film_motor', [(m0 + 27, -96 + a, 162 + b) for a in (-9, 9) for b in (-9, 9)], (1, 0, 0))


# ---------------------------------------------------------------- table behind the tapes
def table():
    x0, x1, y0, y1 = 118.0, 342.0, 78.0, 192.0
    cam = (300.0, 158.0)
    add('table', cut(box(x0, x1, y0, y1, 125, 133), cz(34, *cam, 120, 140)), 'fixed', AL + ', plate 8 mm')
    posts = [(x0 + 8, y0 + 8), (x1 - 8, y0 + 8), (x0 + 8, y1 - 8), (x1 - 8, y1 - 8)]
    add('table_posts', Part.makeCompound([cz(16, *p, 8, 125) for p in posts]), 'fixed', AL + ', rod 16', 'Four pieces, all 117.00 +-0.05 long. M5 threads at both ends, 14 deep', count=4)
    screw('M5', 20, ['table'], 'table_posts', [(*p, 133) for p in posts], (0, 0, -1), sunk=True, deep=14)
    screw('M5', 20, ['base'], 'table_posts', [(*p, 0) for p in posts], (0, 0, 1), sunk=True, deep=14)
    plate = box(x0 + 2, x0 + 142, y0 + 2, y1 - 2, 133, 145)
    add('pocket_plate', cut(plate, *(box(x0 + 5 + 35 * i, x0 + 34 + 35 * i, y0 + 13, y1 - 13, 135, 146) for i in range(4))), 'fixed', AL + ', plate 12 mm', 'Four channels of 29 x 88 mm. A printed insert with the pockets of one kind of part lies in each')
    screw('M4', 12, ['pocket_plate'], 'table', [(x0 + 19.5 + 35 * i, y, 139) for i in (0, 3) for y in (y0 + 7.5, y1 - 7.5)], (0, 0, -1), sink=6, deep=8)
    # a nozzle comes in from the south below the lip. The head lifts, the lip holds the flange. RACK is the height of its tip then
    rack = box(261, 324, 88, 108, 133, RACK + 18)
    slots = [box(c - 6.5, c + 6.5, 87, 104.5, RACK + 9.5, RACK + 16.3) for c in SLOTS] + [box(c - 5.3, c + 5.3, 87, 103.3, 132, RACK + 20) for c in SLOTS]
    add('nozzle_rack', cut(rack, *slots, box(279, 283, 87, 105, RACK + 4, RACK + 20)), 'fixed', AL + ', bar 60 x 30, sawn', 'Cut the slots to the delivered nozzles. The narrow slot lets the pin of the head pass')
    screw('M4', 16, ['table'], 'nozzle_rack', [(x, 96.0, 125.0) for x in (281.0, 303.0)], (0, 0, 1), deep=11, note='from below')
    cup = cut(box(cam[0] - 20, cam[0] + 20, cam[1] - 20, cam[1] + 20, 50, 125), box(cam[0] - 16, cam[0] + 16, cam[1] - 16, cam[1] + 16, 53, 126), box(cam[0] - 8, cam[0] + 8, cam[1] - 21, cam[1] - 10, 49, 60))
    ears = fuse(cup, box(cam[0] - 32, cam[0] + 32, cam[1] - 7, cam[1] + 7, 119, 125))
    add('camera_cup', cut(ears, box(cam[0] - 16, cam[0] + 16, cam[1] - 16, cam[1] + 16, 53, 126)), 'fixed', 'PETG, printed, black', 'Matt black inside')
    screw('M4', 20, ['table', 'camera_cup'], 'nut', [(cam[0] + a, cam[1], 133) for a in (-26, 26)], (0, 0, -1), sunk=True, note='nut M4 below the ear')
    add('camera_up', fuse(box(cam[0] - 12.5, cam[0] + 12.5, cam[1] - 12, cam[1] + 12, 53, 60), cz(14, *cam, 60, 78)), 'fixed', 'bought', buy='IMX335-USB', wire='USB')
    add('lights_up', Part.makeCompound([box(cam[0] + s * 24 - 4, cam[0] + s * 24 + 4, cam[1] - 14, cam[1] + 14, 133, 137) for s in (-1, 1)]), 'fixed', 'bought', note='glued to the table', count=2, buy='LED-BAR-28', wire='24 V switched')
    add('mark', cz(12, 300, 128, 133, 134.5), 'fixed', 'glass disc 12 x 1.5 with a printed cross', 'Both cameras see it: the upper one directly, the lower one through a copy under the nozzle. It ties their pictures together')
    bin_ = cut(box(124, 262, 64, 186, 8.5, 110), box(126, 260, 66, 184, 10.5, 111), box(125, 261, 63, 70, 40, 112))
    add('scrap_box', cut(bin_, cz(17, *posts[0], 0, 130), cz(17, *posts[2], 0, 130)), 'fixed', 'PETG, printed', 'Takes the empty tape and rejected parts. Draw it out to the north')


# ---------------------------------------------------------------- boards, air and the cover to the outside
def inside():
    for i, y in enumerate((10.0, 60.0)):
        add(('io_board', 'load_board')[i], box(412, 532, y, y + 24, 26, 178), 'fixed', 'made here', 'Boards of the factory, 160 x 120 mm, on edge in two printed combs', buy='')
    comb = cut(box(410, 534, 0, 100, 8, 26), *(box(411, 533, y - 1.2, y + 1.2, 18, 27) for y in (11.0, 61.0)), *(box(409, 535, y, y + 12, 14, 27) for y in (38.0, 88.0)))
    add('combs', comb, 'fixed', 'PETG, printed')
    screw('M4', 12, ['combs'], 'base', [(x, y, 14) for x in (420.0, 524.0) for y in (44.0, 94.0)], (0, 0, -1), deep=8)
    add('pump', box(420, 480, 150, 260, 12, 62), 'fixed', 'bought', note='on four rubber feet', buy='24 V vacuum pump 3-6 L/min', wire='24 V switched')
    add('valve', box(500, 545, 160, 220, 12, 70), 'fixed', 'bought', buy='VT307V-5G1-01', wire='24 V switched')
    screw('M4', 14, ['pump'], 'base', [(x, y, 15) for x in (428.0, 472.0) for y in (160.0, 250.0)], (0, 0, -1), deep=8, note='rubber feet between')
    screw('M4', 25, ['valve'], 'base', [(522.0, y, 27) for y in (170.0, 210.0)], (0, 0, -1), deep=8)
    add('window', box(-134, 654, -338, -335, 0, 760), 'fixed', 'polycarbonate 3 mm', 'Closes the bay to the outside. Held by screws that need a tool, so it is a fixed guard')
    screw('M5', 12, ['window'], 'edge standard', [(x, -338, z) for x in (-120.0, 640.0) for z in (30.0, 380.0, 730.0)], (0, 1, 0), note='rivet nuts M5 in the two edge standards of the line, six new holes')


# ---------------------------------------------------------------- moving cables and home switches
def cables():
    """Two drag chains, 15 x 40 mm inside, bend radius 38. The solids of the chains are the whole space that they sweep."""
    # along X, on the beam. One end is fixed at x = 116, the other goes with the saddle
    add('x_tray', box(116, 372, 146, 214, 412, 415), 'y', AL + ', sheet 3 mm', 'Mark the holes for the end of the chain from the delivered chain')
    screw('M4', 10, ['x_tray'], 'back', [(x, 151, 415) for x in (125.0, 180.0, 240.0, 300.0, 360.0)], (0, 0, -1), deep=12)
    add('x_chain', box(-75, 370, 159, 213, 415, 515), 'y', 'bought', note='330 mm long and its two ends. Outside 24 x 54 mm assumed', buy='drag chain 15 x 40 mm, R38')
    arm = fuse(box(99, 163, 113, 119, 418, 515), box(111, 151, 113, 213, 515, 521))
    add('x_chain_arm', arm, 'x', AL + ', angle 100 x 100 x 6', 'Mark the two holes for the end of the chain from the delivered chain')
    screw('M4', 12, ['x_chain_arm'], 'saddle', [(104.0, 119, 424), (104.0, 119, 440), (158.0, 119, 440)], (0, -1, 0), deep=8)
    # along Y, on a tray above the beam. One end is fixed at y = 100, the other goes with the beam
    add('y_post', box(444, 484, 395, 415, 287, 440), 'fixed', AL + ', bar 40 x 20')
    screw('M5', 25, ['deck'], 'y_post', [(x, 405, 277) for x in (454.0, 474.0)], (0, 0, 1), sunk=True, deep=18)
    add('y_tray', box(436, 492, 90, 420, 440, 446), 'fixed', AL + ', flat 60 x 6', 'The cables run to the south end below this tray, tied to its edge')
    screw('M5', 20, ['y_tray'], 'y_post', [(x, 405, 446) for x in (454.0, 474.0)], (0, 0, -1), sunk=True, deep=17)
    add('y_chain', box(437, 491, 13, 375, 446, 546), 'fixed', 'bought', note='355 mm long and its two ends', buy='drag chain 15 x 40 mm, R38')
    add('y_chain_arm', fuse(box(496, 526, 156, 164, 340, 552), box(444, 526, 156, 186, 546, 552)), 'y', AL + ', flat 30 x 8 and 30 x 6', 'Two pieces, welded or screwed with two M5. Mark the holes for the end of the chain from the delivered chain')
    screw('M5', 16, ['y_chain_arm'], 'back', [(511.0, 164, z) for z in (358.0, 398.0)], (0, -1, 0), deep=10)


SWITCH = dict(long=19.8, wide=6.4, foot=2.9, top=7.3, pins=6.4, hole=2.35, first=5.1, pitch=9.5, op=8.8, spread=0.8, free=13.6)  # Omron data sheet SS, hinge lever. Heights from the line of the two holes
SET, EDGE, RAMP, SLOPE = 0.5, 1.5, 6.5, math.tan(math.radians(30))  # mm behind the click, click beside home, height and slope of the ramp of the flag
HOMES = []


def switch(axis, group, flat, along, up, side, wall, wire, behind):
    """One home switch. flat = end of the flat face of the flag when the axis is parked, in the middle of the lever.
    along = from the tip of the lever to its hinge, up = from the switch to the flag, side = to the wall that holds it. wall = solid of its block, still without slots."""
    a, u, s, w = V(*along), V(*up), V(*side), SWITCH
    high = w['op'] - SET
    tip = V(*flat) - u * high + a * (SET / SLOPE - EDGE)  # on the line of the holes, straight below the tip

    def block(a0, a1, u0, u1, s0, s1):
        p = [tip + a * i + u * j + s * k for i in (a0, a1) for j in (u0, u1) for k in (s0, s1)]
        return box(*(f(q[k] for q in p) for k in range(3) for f in (min, max)))

    h = w['wide'] / 2
    n = f'home_{axis}'
    add(n, fuse(block(0, w['long'], -w['foot'], w['top'], -h, h), block(1.5, 18.3, -w['foot'] - w['pins'], -w['foot'], -h / 2, h / 2)), group, 'bought', note='two screws M2x12 with nuts in the slots of the block. Turn them to 0.23 Nm at most', buy='SS-01GL micro switch', wire=wire)
    holes = []
    for x in (w['long'] - w['first'], w['long'] - w['first'] - w['pitch']):
        for wide, s0, s1 in ((2.4, h - 0.1, h + 6.1), (4.2, h + 4, h + 6.1)):  # slot for the screw, pocket for the nut
            wall = cut(wall, block(x - wide / 2, x + wide / 2, -1 - wide / 2, 1 + wide / 2, s0, s1))
        holes.append((*(tip + a * x + s * h), side, 2.4, 6.0, 'slot 2.4 x 4.4, nut pocket 4.2 x 6.2', 'M2'))
    add(n + '_block', wall, group, 'PETG, printed', 'Set the switch in its slots: it has to click 0.5 mm before the flat face of the flag is over the tip of the lever. The pocket for the nuts is 2 deep, on the far side')
    PARTS[n + '_block']['holes'] = holes
    HOMES.append((axis, high, RAMP, round(RAMP / SLOPE, 2), behind, EDGE, 1.0))


def ramp(end, step, down):
    """Two corners of a flag: end of its flat face and end of its ramp."""
    return [end, (end[0] + step[0] * RAMP / SLOPE + down[0] * RAMP, end[1] + step[1] * RAMP / SLOPE + down[1] * RAMP)]


def switches():
    """A small switch with lever for X, Y and Z. The flag comes from the side of the tip, its ramp of 30 degrees presses the lever down 1.5 mm beside the parking place."""
    # Y: on the deck under the foot. Parked as drawn
    add('home_y_flag', slab([(192.5, 320), (192.5, 311), *ramp((207.5, 311), (1, 0), (0, 1)), (218.76, 320)], 'x', 495, 505), 'y', AL + ', flat 10 x 10')
    screw('M3', 16, ['foot'], 'home_y_flag', [(500.0, y, 330) for y in (197.0, 208.0)], (0, 0, -1), deep=7)
    wall = fuse(box(490, 509.2, 199, 234, 287, 292), box(503.2, 509.2, 199, 234, 287, 308))
    switch('y', 'fixed', (500, 207.5, 311), (0, 1, 0), (0, 0, 1), (1, 0, 0), wall, 'drive Y', 15.0)
    screw('M3', 12, ['home_y_block'], 'deck', [(496.5, y, 292) for y in (202.0, 231.0)], (0, 0, -1), deep=9)
    # X: on the beam, beside the tray. Parked 44 mm east of the drawn place
    add('home_x_flag', slab([(145, 119), (145, 127), *ramp((160, 127), (1, 0), (0, -1)), (171.26, 119)], 'z', 420, 429), 'x', AL + ', flat 10 x 10')
    screw('M3', 12, ['x_chain_arm'], 'home_x_flag', [(x, 113, 424.5) for x in (151.5, 158.5)], (0, 1, 0), sunk=True, deep=7)
    switch('x', 'y', (204, 127, 424.2), (1, 0, 0), (0, -1, 0), (0, 0, -1), box(200, 226, 130, 157, 415, 421), 'drive X', 15.0)
    screw('M3', 14, ['home_x_block', 'x_tray'], 'back', [(x, 152, 421) for x in (206.0, 218.0)], (0, 0, -1), deep=8)
    # Z: beside the saddle. Parked 21 mm above the drawn place
    add('home_z_flag', slab([(55, 314), (63, 314), *ramp((63, 326), (0, 1), (-1, 0)), (55, 337.26)], 'x', 168, 180), 'z', AL + ', flat 12 x 8')
    screw('M3', 14, ['head_plate'], 'home_z_flag', [(174.0, 47, z) for z in (317.0, 323.0)], (0, 1, 0), deep=7)
    switch('z', 'x', (175.2, 63, 347), (0, 0, 1), (0, -1, 0), (-1, 0, 0), fuse(box(166, 172, 64.5, 113, 345, 368), box(166, 172, 95, 113, 333, 368)), 'drive Z', 12.0)
    screw('M3', 14, ['home_z_block'], 'saddle', [(172.0, 108, z) for z in (337.5, 347.5)], (-1, 0, 0), deep=10)


for f in (stand, bridge, head, cassette, table, inside, cables, switches):
    f()
WRONG = drill()


def moved(name, at):
    """Solid of a part with the nozzle at the place at."""
    d = [a - b for a, b in zip(at, REF)]
    m = {'fixed': (0, 0, 0), 'y': (0, d[1], 0), 'x': (d[0], d[1], 0), 'z': tuple(d)}[PARTS[name]['group']]
    s = PARTS[name]['solid'].copy()
    s.translate(V(*m))
    return s


def lanes():
    """number, width of the tape, x of the round holes, x of the pockets, largest pocket"""
    x, out = FIRST, []
    for i, w in enumerate(LANES):
        c = x + (w + SIDE) / 2
        hole = c - w / 2 + 1.75
        out.append((i + 1, w, hole, hole + TAPE[w][1], TAPE[w][0]))
        x += w + SIDE
    return out


def places():
    """Every place where the nozzle works, lowest height included."""
    p = {'park': (175.0, 35.0, 200.0), 'probe': (0.0, -108.0, BOARD - 12 - 4.3), 'probe above': (0.0, -108.0, 200.0)}
    p |= {'mark 1': (50.0, -38.0, TRAVEL), 'mark 2': (50.0, 102.0, TRAVEL), 'mark 3': (-50.0, 102.0, TRAVEL), 'glass mark': (300.0, 160.0, TRAVEL)}  # the camera is 32 mm south of the nozzle
    for i, (a, b) in enumerate(((-55, -75), (55, -75), (55, 75), (-55, 75))):
        p[f'board corner {i + 1}'] = (a, b, BOARD + 0.5)
    for n, w, hole, pocket, wide in lanes():
        p[f'pick {n}'] = (pocket, 14 + min(28, max(12, wide + 3)) / 2, BOARD - 1.0)
        p[f'pull {n} from'] = (hole - PIN[0], -16.0 - PIN[1], BOARD + 2)
        p[f'pull {n} to'] = (hole - PIN[0], 52.0 - PIN[1], BOARD + 2)
    p['camera up'] = (300.0, 158.0, 165.0)
    for i, c in enumerate(SLOTS):
        p[f'nozzle {i + 1}'] = (c, 98.0, RACK)
        p[f'nozzle {i + 1} before'] = (c, 78.0, RACK)
    for i in range(4):
        p[f'pocket {i + 1}'] = (118 + 19.5 + 35 * i, 184.0, BOARD - 5)
    return p


def check():
    bad = list(WRONG)
    names = list(PARTS)
    for n in names:
        if not PARTS[n]['solid'].isValid():
            bad.append(f'{n} is not a valid solid')
    # parts among each other, as drawn. Screwed bought parts may touch
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            v = share(PARTS[a]['solid'], PARTS[b]['solid'])
            if v > 0.5:
                bad.append(f'{a} and {b} share {v:.0f} mm3')
    groups = {g: [n for n in names if PARTS[n]['group'] == g] for g in ('fixed', 'y', 'x', 'z')}
    for what, at in places().items():
        live = {n: moved(n, at) for g in 'yxz' for n in groups[g]}
        for a, s in live.items():
            for b in names:
                if PARTS[b]['group'] == PARTS[a]['group'] or (b in live and b < a):
                    continue
                v = share(s, live.get(b) or PARTS[b]['solid'])
                if v > 0.5 and not allowed(what, a, b):
                    bad.append(f'{what}: {a} hits {b}, {v:.0f} mm3')
    near = [(r['name'], r['when'], box(*(float(r[k]) for k in ('x0', 'x1', 'y0', 'y1', 'z0', 'z1')))) for r in csv.DictReader(open(OUT / 'neighbours.csv', encoding='utf-8'))]
    for what, at in places().items():
        for n in names:
            if PARTS[n]['group'] == 'fixed' and what != 'park':
                continue
            s = moved(n, at)
            for m, when, b in near:
                if when not in ('always', 'lowered') and what != 'park':
                    continue
                v = share(s, b)
                if v > 0.5 and not allowed(what, n, m):
                    bad.append(f'{what}: {n} hits {m} ({when}), {v:.0f} mm3')
    return bad


def allowed(what, a, b):
    """Meant to touch: the unit and its own carriage, a nozzle in the rack or in a pocket."""
    pair = {a, b}
    if any(p.endswith('_carriage') and p[:6] in q for p in pair for q in pair if p != q):
        return True
    if what == 'probe' and 'probes' in pair and pair & {'N18 PCB', 'N18 Skid-1'}:  # the tips give way by 4.3 mm, they are drawn at full length
        return True
    return ('nozzle' in pair or 'nozzle_holder' in pair) and what.startswith(('nozzle', 'pocket', 'pick'))


def travel(zones):
    """Carries a part of 25 x 25 x 22 mm at travel height over the whole working area, above a board full of parts of 22 mm."""
    bad = []
    cargo = box(NX - 12.5, NX + 12.5, NY - 12.5, NY + 12.5, TRAVEL - 22, TRAVEL)
    z = [s for n, s in ((n, moved(n, (NX, NY, TRAVEL))) for n in PARTS if PARTS[n]['group'] == 'z')] + [cargo]
    rest = {g: [PARTS[n]['solid'] for n in PARTS if PARTS[n]['group'] == g] for g in 'xy'}
    still = [(n, PARTS[n]['solid']) for n in PARTS if PARTS[n]['group'] == 'fixed'] + [('parts on the board', box(-57, 57, -77, 77, BOARD, BOARD + 22))]
    for r in csv.DictReader(open(OUT / 'neighbours.csv', encoding='utf-8')):
        if r['when'] in ('always', 'lowered'):
            still.append((r['name'], box(*(float(r[k]) for k in ('x0', 'x1', 'y0', 'y1', 'z0', 'z1')))))
    grid = [(a, b) for x0, x1, y0, y1 in zones for a in steps(x0, x1) for b in steps(y0, y1)]
    seen = set()
    for a, b in grid:
        d = V(a - NX, b - NY, 0)
        live = [(s, d) for s in z] + [(s, d) for s in rest['x']] + [(s, V(0, d.y, 0)) for s in rest['y']]
        for s, m in live:
            q = s.BoundBox
            q = FreeCAD.BoundBox(q.XMin + m.x, q.YMin + m.y, q.ZMin, q.XMax + m.x, q.YMax + m.y, q.ZMax)
            for n, f in still:
                if n not in seen and q.intersect(f.BoundBox):
                    c = s.copy()
                    c.translate(m)
                    if share(c, f) > 0.5:
                        seen.add(n)
                        bad.append(f'travel at {a:.0f}, {b:.0f} touches {n}')
    return bad, len(grid)


def steps(a, b, most=25.0):
    n = max(1, math.ceil((b - a) / most))
    return [a + (b - a) * i / n for i in range(n + 1)]


def write():
    solids.write(OUT)
    table_of(OUT / 'home.csv', 'axis flag_over_holes ramp_high ramp_long flat_long edge slot'.split(), HOMES)
    table_of(OUT / 'places.csv', 'place x y z'.split(), [(k, *(round(c, 2) for c in v)) for k, v in places().items()])
    table_of(OUT / 'lanes.csv', 'lane tape_mm holes_x pocket_x pocket_max pick_y'.split(), [(n, w, round(h, 2), round(p, 2), b, 14 + min(28, max(12, b + 3)) / 2) for n, w, h, p, b in lanes()])


if __name__ == '__main__':
    if '--travel' in sys.argv:
        which = [int(a) - 1 for a in sys.argv[2:]] or range(len(ZONES))
        bad, n = travel([ZONES[i] for i in which])
        print('\n'.join(bad) or f'travel is free at {n} places')
    elif '--write' in sys.argv:
        bad = list(WRONG)
        write()
    else:
        bad = check()
        print('\n'.join(sorted(set(bad))) or f'nothing collides at {len(places())} places')
    sys.exit(bool(bad))
