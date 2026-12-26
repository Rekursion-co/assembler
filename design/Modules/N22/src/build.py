"""Builds every solid of N22, looks for collisions on all its ways, with N21 around it and with the neighbours of N21, and writes STEP, parts, holes and joints:
"C:/Program Files/FreeCAD 26.3/bin/python.exe" build.py [--with-n21 nest | --with-n21 travel | --write]

Millimetres, in the coordinates of N21 (see N21/src/build.py), because N22 stands on its base plate where the tape cassette stands otherwise.
Everything is drawn with the sled at PAD and the press at rest. Group sled moves along y, group press down, group lever turns with the sled.
"""

import FreeCAD  # isort: skip  (removes names that were imported before it)
import csv
import importlib.util
import math
import pathlib
import sys

import Part

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(OUT.parent / 'tools'))
import solids  # noqa: E402
from solids import AL, PARTS, V, add, box, cut, cx, cy, cz, drill, fuse, rod, screw, share, slab, table_of  # noqa: E402

ST = 'steel S235'
X = 234.0  # rail, nest and press stand on one line
PLANE = 137.0  # the bottom of a sensor lies here
PAD = -60.0  # y of contact 3 in the drawing
LOAD, FAR = 33.0, -173.0  # y of contact 3 where a sensor is laid in, and the other end of the way
WHITE = 61.0  # front of the white target
PRESS = -124.0  # y of the middle tip
TIPS = {'force_1000': 0.0, 'force_50': -32.0, 'metal': 32.0}  # y of the three tips from the middle one
REST = 172.0  # lower ends of the two force tips at rest
LOW = 169.0  # lower side of the steel target and of the white card at rest. Lower than the force tips, so that these stay clear of the wire terminal of a metal switch
CARD = -85.0  # y of the middle of the white card
BEAM = X - 11.65  # x of the light of a gate in the nest, electronics/G1/nest.csv
LAMP, EYE = PRESS + 16.0, PRESS - 16.0  # y of the two light gates that look down as a reference: a sender and a receiver
DOWN = 33.0  # way of the press
ANVIL = 15.0  # middle of the steel disc from contact 3. Force buttons stand on it
PIVOT = (270.0, 151.0)  # x and z of the axle of the lever
FINGER, CRANK = 36.0, 9.0  # from the axle to the spot on the sensor, and to the pin that the cam pushes
SCREW = (200.0, 93.0)  # x and z of the screw that moves the sled
SCALE = -22.0  # middle of the reading head from contact 3
PUSHED = 10.7  # from the back of a home switch to the face that pushes it, at rest. It clicks at 11.7, 1 mm earlier
SET = 'set the switch so that it clicks 1.0 mm before the place at rest: slip a leaf of 1 mm in, then mark the holes from the switch'
TIP_Z = {'force_1000': REST, 'force_50': REST, 'metal': LOW}
CONTACTS = [X + (i - 2) * 2.54 for i in range(5)]


# ---------------------------------------------------------------- box with the boards, and the deck
def stand():
    for n, a in (('wall_west', 118.0), ('wall_east', 342.0)):
        s = box(a, a + 8, -304, 63.5, 8, 68)
        add(n, cut(s, box(a - 1, a + 9, -284, -124, 26, 56), box(a - 1, a + 9, -74, 26, 26, 56)), 'fixed', AL + ', plate 8 mm', 'The windows let air and cables through')
    for n, y in (('foot_bar_south', -104.0), ('foot_bar_north', 34.0)):
        add(n, box(126, 342, y, y + 16, 8, 24), 'fixed', AL + ', bar 16 x 16', 'The same bar as in the tape cassette, so N22 takes its place on the same threads')
        for a, way in ((118.0, (1, 0, 0)), (350.0, (-1, 0, 0))):
            screw('M5', 25, ['wall_west' if way[0] > 0 else 'wall_east'], n, [(a, y + 8, 16)], way, deep=19)
        screw('M5', 16, [n], 'N21 base', [(x, y + 8, 16.5) for x in (160.0, 304.0)], (0, 0, -1), sink=7.5, deep=8, note='the four screws of the cassette. They hold the whole cartridge')
    add('floor', cut(box(128, 340, -300, 60, 24, 27), *(cz(12, x, y, 23, 28) for x in (160.0, 304.0) for y in (-96.0, 42.0))), 'fixed', AL + ', sheet 3 mm', 'Four holes for the key of the screws below')
    screw('M4', 10, ['floor'], 'foot_bar_south', [(x, -96.0, 27) for x in (182.0, 286.0)], (0, 0, -1), deep=9)
    screw('M4', 10, ['floor'], 'foot_bar_north', [(x, 42.0, 27) for x in (182.0, 286.0)], (0, 0, -1), deep=9)
    for n, y in (('step_drive', -292.0), ('calibrator', -128.0)):
        add(n, box(174, 294, y, y + 160, 30, 32), 'fixed', 'made here', 'On four spacers of 3 mm, with a sheet of insulation below')
        add(n + '_parts', box(178, 290, y + 4, y + 156, 32, 54), 'fixed', 'work', 'highest part of the board, 22 mm', count=0)
        screw('M3', 10, ['floor'], n, [(x, y + d, 24) for x in (178.2, 289.8) for d in (4.2, 155.8)], (0, 0, 1), note='from below, nut M3 on the board')
    notch = box(176, 224, -305, -262, 67, 81)
    holes = [cz(16, x, y, 60, 90) for x, y in ((140.0, -230.0), (140.0, -30.0), (328.0, -230.0), (328.0, -30.0))]
    add('deck', cut(box(118, 350, -304, 66, 68, 80), box(117, 270, 63.5, 67, 67, 81), notch, *holes), 'fixed', AL + ', plate 12 mm', 'Upper face flat within 0.05 along the rail. Four holes for cables')
    for n, x in (('wall_west', 122.0), ('wall_east', 346.0)):
        screw('M4', 20, ['deck'], n, [(x, y, 80) for y in (-290.0, -190.0, -60.0, 50.0)], (0, 0, -1), deep=11)


# ---------------------------------------------------------------- sled with nest and lever
def ways():
    add('rail_bar', box(X - 10, X + 10, -236, 64, 80, 92), 'fixed', AL + ', bar 20 x 12', 'Lifts the rail. Mill to 12.00 +-0.02, both faces parallel')
    screw('M4', 14, ['rail_bar'], 'deck', [(X, y, 87) for y in (-211.0, -111.0, -11.0, 39.0)], (0, 0, -1), sink=5, deep=10, note='the rail covers the heads')
    add('rail', box(X - 6, X + 6, -236, 64, 92, 100), 'fixed', 'bought', buy='rail MGN12 300 mm with carriage MGN12H')
    screw('M3', 12, ['rail'], 'rail_bar', [(X, -223.5 + 25 * i, 95.5) for i in range(12)], (0, 0, -1), deep=10)
    add('shoe', cut(box(X - 13.5, X + 13.5, PAD - 22.7, PAD + 22.7, 95, 105), box(X - 7, X + 7, -400, 200, 90, 100.2)), 'sled', 'bought', note='comes with the rail', count=0)
    # screw that is the shaft of its motor
    sx, sz = SCREW
    add('sled_motor', box(sx - 21.15, sx + 21.15, -304, -270, sz - 21.15, sz + 21.15), 'fixed', 'bought', buy='17LS13-0404E-300G', wire='motor 1')
    add('sled_screw', cy(8, sx, sz, -270, 30), 'fixed', 'bought', note='shaft of the motor, Tr8x8', count=0)
    foot = box(156, 244, -262, -238, 80, 88)
    plate = cut(fuse(box(177, 223, -270, -262, 72, 115), foot), cy(22.4, sx, sz, -271, -261), box(sx - 12, sx + 12, -262, -237, 79, 89))
    plate = cut(plate, *(cy(3.4, sx + a, sz + b, -271, -261) for a in (-15.5, 15.5) for b in (-15.5, 15.5)), *(cy(6.5, sx + a, sz - 15.5, -262, -237) for a in (-15.5, 15.5)))
    add('motor_foot', plate, 'fixed', AL + ', angle 50 x 50 x 8', 'Bore 22.4 for the ring of the motor, four holes 3.4 on a square of 31 mm. Two of them go on through the foot, 6.5 wide, for the key')
    screw('M4', 16, ['motor_foot'], 'deck', [(x, y, 88) for x in (162.0, 238.0) for y in (-256.0, -244.0)], (0, 0, -1), deep=10)
    add('end_block', cut(box(sx - 16, sx + 16, 22, 32, 80, 104), cy(8.2, sx, sz, 21, 33), cy(16, sx, sz, 26, 33)), 'fixed', AL + ', bar 25 x 10', 'Seat 16H7, 6 deep, from the north')
    add('end_bearing', cut(cy(16, sx, sz, 26, 31), cy(8, sx, sz, 25, 32)), 'fixed', 'bought', buy='688-2RS')
    screw('M4', 20, ['deck'], 'end_block', [(sx + a, 27.0, 68) for a in (-12.0, 12.0)], (0, 0, 1), deep=12)
    # sled
    p = PAD
    add('sled', cut(box(180, 275, p - 56, p + 30, 105, 115), box(214, 220, p - 12, p + 12, 104, 116)), 'sled', AL + ', plate 10 mm', 'Slot for the five wires of the nest')
    screw('M3', 10, ['sled'], 'shoe', [(X + a, p + b, 112) for a in (-10, 10) for b in (-10, 10)], (0, 0, -1), sink=3, note='M3 thread of the carriage, 3.5 deep')
    add('nut_block', cut(box(182, 218, p - 29, p - 19, 81, 105), cy(11, sx, sz, p - 30, p - 18)), 'sled', AL + ', bar 25 x 10')
    screw('M4', 25, ['sled'], 'nut_block', [(sx + a, p - 24, 115) for a in (-14.0, 14.0)], (0, 0, -1), sunk=True, deep=18)
    nut = cut(fuse(cy(22, sx, sz, p - 19, p - 15.5), cy(10.2, sx, sz, p - 34, p - 19)), cy(8.1, sx, sz, p - 40, p - 10))
    add('sled_nut', nut, 'sled', 'bought', note='comes with the motor. Size assumed, measure it before the holes are drilled', count=0)
    screw('M3', 12, ['sled_nut'], 'nut_block', [(sx + a, p - 15.5, sz + b) for a, b in ((8, 0), (-8, 0), (0, 8), (0, -8))], (0, -1, 0), deep=10, out=0.0)
    # glass scale
    s0 = 65.5 - 323.0
    add('scale', box(277, 293, s0, 65.5, 90, 106), 'fixed', 'bought', buy='SINO KA200-220 1 um TTL', wire='scale')
    add('scale_head', box(261, 274, p + SCALE - 37, p + SCALE + 37, 91, 105), 'sled', 'bought', note='part of the scale', count=0)
    for n, y in (('scale_pad_south', s0 + 4.0), ('scale_pad_north', 61.5)):
        add(n, box(280, 294, y - 4, y + 4, 80, 90), 'fixed', AL + ', bar 14 x 10', 'Shim until the head has the gap that its maker asks for')
        screw('M4', 35, ['scale', n], 'deck', [(287.6, y, 106)], (0, 0, -1), deep=11)
    screw('M4', 16, ['sled'], 'scale_head', [(267.5, p + SCALE + a, 115) for a in (-28.0, 28.0)], (0, 0, -1), sunk=True, note='M4 thread of the reading head')


def nest():
    p, (px, pz) = PAD, PIVOT
    ear = cut(box(255, 278, p - 31, p - 26, 115, pz + 4.5), box(254, 262, p - 32, p - 25, PLANE, 170))
    body = fuse(box(204, 262, p - 31, p + 24, 115, PLANE), ear)
    holes = [cz(1.32, x, p, 119, 140) for x in CONTACTS] + [box(213, 242, p - 3, p + 3, 114, 121)]
    body = cut(body, *holes, box(257, 263, p - 26, p + 11, PLANE - 4, 170), cy(4.2, px, pz, p - 32, p - 25), cz(20.2, X, p + ANVIL, PLANE - 2.05, PLANE + 1), cz(5, X, p + ANVIL, 114, PLANE))
    add('nest', body, 'sled', 'PETG, printed', 'Print it standing as drawn, solid. Ream the five holes to 1.32, 2.54 apart, place within 0.05. Thread M5 in the ear. The upper face carries the sensors: scrape it flat. The recess for the disc is 2.05 deep: the ring of a force button hangs 0.05 to 0.45 below its board and has to stand on the disc. The hole in it lets a pin push the disc out')
    screw('M4', 16, ['nest'], 'sled', [(208.0, p + b, 124) for b in (-26.0, 19.0)] + [(252.0, p + 19, 124)], (0, 0, -1), sink=13, deep=10)
    pins = [fuse(cz(1.32, x, p, 121, 136.2), cz(1.0, x, p, 136.2, PLANE)) for x in CONTACTS]
    add('contacts', Part.makeCompound(pins), 'sled', 'bought', count=5, buy='P75-B1 with receptacle R75', wire='nest', note='pushed down as far as they are below a sensor')
    add('anvil', cz(20, X, p + ANVIL, PLANE - 2.05, PLANE - 0.05), 'sled', 'bought', buy='steel disc 20 x 2, hardened and ground', note='lies loose in the nest, only while force buttons are calibrated. Metal switches need the recess empty')
    q = crank(0.0)
    hub = fuse(cy(24, px, pz, p - 5, p + 10), cy(12, px, pz, p - 25.5, p - 5), box(px - FINGER - 2, px, p - 3.5, p + 3.5, pz - 4, pz + 4), box(px - FINGER - 2, px - FINGER + 2, p - 2, p + 2, pz - 6, pz - 4))
    add('lever', cut(hub, cy(5.2, px, pz, p - 26, p + 11), cy(4, *q, p - 2, p + 11)), 'lever', 'PETG, printed', 'Pushes the sensor down with about 5 N. Hole 3.9 for the pin, 9.0 from the axle, 12 deep. Hole 1.6 for the leg of the spring')
    add('lever_pin', cy(4, *q, p - 2, p + 24), 'lever', 'steel, dowel pin 4 x 26', 'Round and polish the free end. Grease it')
    add('axle', fuse(cy(5, px, pz, p - 31, p + 10), cy(8.5, px, pz, p + 10, p + 14)), 'sled', 'bought', buy='screw M5x45, shank 40 plain', note='the lever runs on the plain part, the thread sits in the ear')
    add('lever_spring', cut(cy(15.4, px, pz, p - 24.5, p - 6), cy(12.6, px, pz, p - 25, p - 5)), 'sled', 'bought', buy='torsion spring, wire 1.4, 14 mean, 13 turns', note='one leg in the lever, one on the nest. Turned 160 degrees when the lever is closed')


def crank(turn):
    """x and z of the pin that the cam pushes. turn: degrees that the finger stands above level."""
    a = math.radians(45 - turn)
    return PIVOT[0] + CRANK * math.sin(a), PIVOT[1] - CRANK * math.cos(a)


def level(high):
    """Turn of the lever in degrees when its finger lies on a sensor that is so high."""
    return math.degrees(math.asin((PLANE + high + 6 - PIVOT[1]) / FINGER))


def cam(y):
    """x of the face of the cam at y."""
    a, b = CAM
    return a[0] + (b[0] - a[0]) * min(max((y - a[1]) / (b[1] - a[1]), 0.0), 1.0)


def opened(pad, high):
    """Turn of the lever with contact 3 at pad and a sensor of this height, or an empty nest: the cam or the sensor holds it."""
    low = level(high)
    tip = pad + 24
    if tip < CAM[0][1]:
        return low
    most = cam(tip) - 2.0  # the pin is 4 thick
    if crank(low)[0] <= most:
        return low
    return 45 - math.degrees(math.asin((most - PIVOT[0]) / CRANK))


CAM = ((281.0, 43.5), (265.3, 56.0))  # x and y where the slanted face of the cam begins and ends. At rest the pin stands 1 mm farther, on the flat part: without current nothing pushes the sled away


def north():
    """Post with the white target and the cam that opens the lever."""
    add('post', box(296, 314, 40, 72, 80, 122), 'fixed', AL + ', bar 45 x 18')
    screw('M4', 30, ['deck'], 'post', [(305.0, y, 68) for y in (46.0, 60.0)], (0, 0, 1), sunk=True, deep=20)
    arm = cut(box(216, 314, 57.5, 72, 122, 134), box(X - 14.1, X + 6.1, WHITE, WHITE + 2.1, 126, 135), cy(2.5, X - 4, 130, WHITE, 73))
    add('target_arm', arm, 'fixed', AL + ', bar 15 x 12', 'The slot holds the target. Its middle is 4 mm west of the rail, because T1 sends its light 8 mm west. Thread M3 from the north for a set screw with a soft tip')
    screw('M4', 25, ['target_arm'], 'post', [(x, 64.75, 134) for x in (301.0, 309.0)], (0, 0, -1), sunk=True, deep=15)
    add('white', box(X - 14, X + 6, WHITE, WHITE + 2, 126, 155), 'fixed', 'bought', buy='aluminium oxide plate 20 x 29 x 2, matt', note='white target, no paint on it')
    (a, b), (c, d) = CAM
    face = slab([(a, b), (c, d), (c, 57.4), (314, 57.4), (314, b)], 'z', 122, 150)
    add('cam', cut(face, box(200, 295.9, 0, 100, 121, 139)), 'fixed', AL + ', bar 50 x 15', 'Polish the slanted face and grease it')
    screw('M4', 40, ['cam'], 'post', [(x, 50.5, 150) for x in (301.0, 309.0)], (0, 0, -1), sunk=True, deep=16)


# ---------------------------------------------------------------- press
def press():
    y0, y1 = PRESS - 45, PRESS + 45
    for n, a in (('column_west', X - 84), ('column_east', X + 72)):
        add(n, box(a, a + 12, y0, y1, 80, 353), 'fixed', AL + ', plate 12 mm', 'Mill the ends of both columns in one clamping: 273.00 +-0.03 long')
        screw('M5', 30, ['deck'], n, [(a + 6, PRESS + b, 68) for b in (-34.0, 0.0, 34.0)], (0, 0, 1), sunk=True, deep=20)
        screw('M5', 35, ['top_plate'], n, [(a + 6, PRESS + b, 368) for b in (-34.0, 0.0, 34.0)], (0, 0, -1), sunk=True, deep=22)
    top = cut(box(X - 84, X + 84, y0, y1, 353, 368), cz(8.6, X, PRESS, 352, 369), cz(16, X, PRESS, 363, 369))
    add('top_plate', top, 'fixed', AL + ', plate 15 mm', 'Seat 16H7, 5 deep, from above. The lower face takes the push of the press')
    # screw, its bearings and its drive
    add('press_screw', cz(8, X, PRESS, 276, 382), 'fixed', 'steel, screw Tr8x2, 106 long', 'Cut from the bought screw. Bore 3H7 across, 63.0 from the lower end, together with the collar')
    add('collar', cut(cz(16, X, PRESS, 339, 347), cz(8, X, PRESS, 338, 348)), 'fixed', 'bought', buy='collar DIN 705 A8 with dowel pin ISO 8734 3x16', note='bored through together with the screw. The pin has to be a hardened one')
    add('push_bearing', cut(cz(16, X, PRESS, 347.8, 352.8), cz(8, X, PRESS, 347, 354)), 'fixed', 'bought', buy='F8-16M')
    add('side_bearing', cut(cz(16, X, PRESS, 363, 368), cz(8, X, PRESS, 362, 369)), 'fixed', 'bought', buy='688-2RS')
    add('coupling', cut(cz(19, X, PRESS, 369, 395), cz(8, X, PRESS, 368, 382), cz(8, X, PRESS, 383, 396)), 'fixed', 'bought', buy='CXJH-C-D19-d8-e8')
    for n, a in (('tower_west', X - 33), ('tower_east', X + 23)):
        add(n, box(a, a + 10, PRESS - 16, PRESS + 16, 368, 400), 'fixed', AL + ', bar 32 x 10')
        screw('M4', 25, ['top_plate'], n, [(a + 5, PRESS + b, 353) for b in (-10.0, 10.0)], (0, 0, 1), sunk=True, deep=13)
    gear = cut(box(X - 33, X + 33, PRESS - 22, PRESS + 22, 400, 408), cz(12, X, PRESS, 399, 409), cz(25, X, PRESS, 406, 409))
    add('gear_plate', gear, 'fixed', AL + ', plate 8 mm', 'Seat 25H7, 2 deep, for the ring of the gearbox')
    for n, a in (('tower_west', X - 28), ('tower_east', X + 28)):
        screw('M4', 20, ['gear_plate'], n, [(a, PRESS + b, 408) for b in (-10.0, 10.0)], (0, 0, -1), sunk=True, deep=14)
    h = 17.5 * math.sqrt(0.5)
    screw('M4', 12, ['gear_plate'], 'gearbox', [(X + a, PRESS + b, 400) for a in (-h, h) for b in (-h, h)], (0, 0, 1), sunk=True, note='thread M4 of the gearbox on a circle of 35 mm')
    add('gearbox', fuse(box(X - 21, X + 21, PRESS - 21, PRESS + 21, 408, 463), cz(25, X, PRESS, 406, 408), cz(8, X, PRESS, 384, 406)), 'fixed', 'bought', buy='EG17-G5')
    add('press_motor', box(X - 21, X + 21, PRESS - 21, PRESS + 21, 463, 514.5), 'fixed', 'bought', buy='17HS19-2004-ME1K', wire='motor 2')
    # guide on the west column
    add('guide_rail', box(X - 72, X - 64, PRESS - 6, PRESS + 6, 223, 323), 'fixed', 'bought', buy='rail MGN12 100 mm with carriage MGN12H')
    screw('M3', 12, ['guide_rail'], 'column_west', [(X - 67.5, PRESS, 235.5 + 25 * i) for i in range(4)], (-1, 0, 0), deep=10)
    g0, g1 = 268.0, 313.4
    add('guide_shoe', cut(box(X - 69, X - 59, PRESS - 13.5, PRESS + 13.5, g0, g1), box(X - 80, X - 63.8, PRESS - 7, PRESS + 7, 208, 338)), 'press', 'bought', note='comes with the rail', count=0)
    # crosshead
    add('cross_side', box(X - 59, X - 49, PRESS - 20, PRESS + 20, 256, 325), 'press', AL + ', bar 40 x 10')
    screw('M3', 10, ['cross_side'], 'guide_shoe', [(X - 52, PRESS + a, (g0 + g1) / 2 + b) for a in (-10, 10) for b in (-10, 10)], (-1, 0, 0), sink=3, note='M3 thread of the carriage, 3.5 deep')
    add('cross_low', fuse(box(X - 49, X + 50, PRESS - 40, PRESS + 40, 256, 268), box(X + 50, X + 69, PRESS - 9, PRESS + 9, 256, 268)), 'press', AL + ', plate 12 mm', 'The tongue presses the home switch')
    add('cross_top', cut(box(X - 49, X + 32, PRESS - 20, PRESS + 20, 313, 325), cz(11, X, PRESS, 312, 326)), 'press', AL + ', plate 12 mm')
    add('cross_post', box(X + 18, X + 30, PRESS - 8, PRESS + 8, 268, 313), 'press', AL + ', bar 16 x 12', '45.00 +-0.03 long')
    for z, n in ((262.0, 'cross_low'), (319.0, 'cross_top')):
        screw('M4', 25, ['cross_side'], n, [(X - 59, PRESS + b, z) for b in (-15.0, 15.0)], (1, 0, 0), sunk=True, deep=17)
    screw('M4', 25, ['cross_low'], 'cross_post', [(X + 24, PRESS, 256)], (0, 0, 1), sunk=True, deep=16)
    screw('M4', 25, ['cross_top'], 'cross_post', [(X + 24, PRESS, 325)], (0, 0, -1), sunk=True, deep=16)
    nut = cut(fuse(cz(22, X, PRESS, 325, 328.5), cz(10.2, X, PRESS, 310, 325)), cz(8.1, X, PRESS, 308, 338))
    add('press_nut', nut, 'press', 'bought', buy='screw Tr8x2, 200 mm, with brass nut')
    screw('M3', 14, ['press_nut'], 'cross_top', [(X + a, PRESS + b, 328.5) for a, b in ((8, 0), (-8, 0), (0, 8), (0, -8))], (0, 0, -1), deep=11)
    # three tips
    y = PRESS + TIPS['force_1000']
    s = cut(box(X - 25, X + 25, y - 6.25, y + 6.25, 194, 256), box(X - 26, X + 15, y - 7, y + 7, 237.6, 246), box(X - 15, X + 26, y - 7, y + 7, 204, 212.4), cz(6, X, y, 193, 205))
    add('cell_1000', fuse(s, cx(11.4, y, 225, X - 43, X - 25)), 'press', 'bought', buy='Phidgets 3138, S type, 100 kg', wire='cell 1')
    screw('M6', 20, ['cross_low'], 'cell_1000', [(X, y, 268)], (0, 0, -1), note='M6 thread of the cell. Glue it: the cell may not turn')
    add('tip_1000', fuse(cz(6, X, y, 178, 200), Part.makeSphere(6, V(X, y, 178)), cz(10, X, y, 182, 194)), 'press', 'bought', buy='thrust screw M6x20, ball with a flat face', note='ball of 12 mm that turns, flat face of 5 mm')
    y = PRESS + TIPS['force_50']
    beam = cut(box(X - 7.5, X + 47.5, y - 6.33, y + 6.33, 202, 214.65), cy(9, X + 17, 208.3, y - 7, y + 7), cy(9, X + 23, 208.3, y - 7, y + 7), cz(5, X, y, 201, 216))
    add('cell_50', beam, 'press', 'bought', buy='Phidgets 3133, beam, 5 kg', wire='cell 2')
    add('cell_post', box(X + 34, X + 46, y - 6, y + 6, 214.65, 256), 'press', AL + ', bar 12 x 12', '41.35 +-0.03 long')
    screw('M5', 25, ['cell_50'], 'cell_post', [(X + 40, y, 202)], (0, 0, 1), deep=16, note='M5 thread of the cell is drilled out to 5.5 on this side')
    screw('M5', 25, ['cross_low'], 'cell_post', [(X + 40, y, 268)], (0, 0, -1), sunk=True, deep=16)
    add('tip_50', fuse(cz(5, X, y, 176, 212), Part.makeSphere(5, V(X, y, 177)), cz(8, X, y, 181, 202)), 'press', 'bought', buy='ball ended thrust screw M5x30', note='with a nut against the cell')
    y = PRESS + TIPS['metal']
    add('metal_rod', cz(12, X, y, LOW + 3, 256), 'press', 'PETG, printed, black', 'Or a rod of black POM. No metal but the target near a sensor')
    screw('M4', 25, ['cross_low'], 'metal_rod', [(X, y, 268)], (0, 0, -1), sunk=True, deep=16)
    add('metal_target', box(X - 4, X + 4, y - 4, y + 4, LOW, LOW + 1), 'press', ST + ', sheet 1 mm', 'Exactly 8.0 x 8.0, flat, not magnetic, glued into the card, flush with it within 0.02')
    card = cut(box(X - 24, X + 12, CARD - 13, CARD + 13, LOW, LOW + 3), box(X - 4.1, X + 4.1, y - 4.1, y + 4.1, LOW - 1, LOW + 1))
    add('card', card, 'press', 'PETG, printed, white', 'Glued to the rod. Lower side flat within 0.05 and matt white, no paint on the steel. For light gates that look at a surface. A metal switch does not feel it')
    # two light gates of our own that look down. The film that holds them is 0.2 thick
    for n, at, note in (('lamp_ref', LAMP, 'a sender'), ('eye_ref', EYE, 'a receiver')):
        add(n, box(BEAM - 3.1, BEAM + 26.4, at - 5, at + 5, 251, 255.8), 'press', 'bought', buy=f'light gate G1, {note}', wire=n, note='from the first panel, chosen in trial S9. Held by its film, light to the west')
    # home switches, pushed straight on at rest. The runtime goes 1.5 mm away and back to read them, so they stand where the axes rest
    top = 268.0 + PUSHED  # back of the switch above the tongue
    add('home_press', box(X + 65.6, X + 72, PRESS - 10, PRESS + 10, 268.5, top), 'fixed', 'bought', buy='SS-01GL micro switch', wire='home 2')
    screw('M2', 12, ['home_press'], 'column_east', [(X + 65.6, PRESS + b, top - 2.9) for b in (-4.75, 4.75)], (1, 0, 0), deep=8, note=SET)
    back = LOAD + SCALE + 37 + PUSHED  # the sled pushes with the body of the reading head
    add('home_block', box(250, 264, 49, 63.4, 80, 104), 'fixed', AL + ', bar 25 x 15')
    screw('M3', 20, ['deck'], 'home_block', [(253.5, 53.0, 68), (260.5, 59.5, 68)], (0, 0, 1), deep=10)
    add('home_sled', box(264, 270.4, back - PUSHED + 0.5, back, 83, 103), 'fixed', 'bought', buy='SS-01GL micro switch', wire='home 1')
    screw('M2', 12, ['home_sled'], 'home_block', [(270.4, back - 2.9, z) for z in (88.25, 97.75)], (-1, 0, 0), deep=8, note=SET)


# ---------------------------------------------------------------- covers. On a bench a lid keeps hands away, in N21 its own window does
def covers():
    y0, y1 = PRESS - 45, PRESS + 45
    pc = 'polycarbonate 3 mm'
    add('cover_south', cut(box(118, 350, -304, y0, 80, 200), box(121, 347, -301, y0 + 1, 79, 197), box(174, 226, -305, -300, 79, 117)), 'fixed', pc, 'Four sheets, glued. The motor of the sled looks out. Stays on in N21')
    feet = [box(x, x + 12, y, y + 12, 80, 92) for x in (121.0, 335.0) for y in (-301.0, y0 - 12)]
    add('cover_feet', Part.makeCompound(feet), 'fixed', 'PETG, printed', 'Glued into the corners of the cover, one insert M3 each', count=4)
    screw('M3', 20, ['deck'], 'cover_feet', [(x + 6, y + 6, 68) for x in (121.0, 335.0) for y in (-301.0, y0 - 12)], (0, 0, 1), deep=9)
    for n, y in (('cover_front', y1), ('cover_back', y0 - 3)):
        add(n, box(X - 84, X + 84, y, y + 3, 201, 353), 'fixed', pc)
        way, seat = ((0, -1, 0), y + 3) if y > PRESS else ((0, 1, 0), y)
        for c, x in (('column_west', X - 78), ('column_east', X + 78)):
            screw('M4', 12, [n], c, [(x, seat, z) for z in (208.0, 322.0)], way, deep=10)
    add('lid', cut(box(118, 350, y1 + 3, 79, 80, 200), box(121, 347, y1 + 2, 76, 79, 197)), 'bench', pc, 'Five sheets, glued, on two hinges at the west wall. Only for work on a bench: two switches at its front edge, each with a relay of its own, cut the 48 V of both motors. Taken off in N21')


for f in (stand, ways, nest, north, press, covers):
    f()
solids.JOINTS[:] = [j for j in solids.JOINTS if j['points']]
WRONG = drill()


def turned(name, degrees):
    s = PARTS[name]['solid'].copy()
    s.rotate(V(PIVOT[0], 0, PIVOT[1]), V(0, 1, 0), degrees)
    return s


def pose(pad, down=0.0, high=2.0):
    """All moving parts with contact 3 at pad, the press that far down and a sensor of this height in the nest."""
    out = {}
    turn = opened(pad, high)
    for n, q in PARTS.items():
        if q['group'] in ('fixed', 'bench'):
            continue
        s = turned(n, turn) if q['group'] == 'lever' else q['solid'].copy()
        s.translate(V(0, 0, -down) if q['group'] == 'press' else V(0, pad - PAD, 0))
        out[n] = s
    return out


# what is meant to touch or to dive into the other
TOUCH = [{'lever', 'axle'}, {'lever', 'lever_spring'}, {'lever', 'lever_pin'}, {'sled_nut', 'sled_screw'}, {'press_nut', 'press_screw'}, {'nest', 'axle'}]


def hits(live, still, what):
    bad = []
    names = list(live)
    for i, a in enumerate(names):
        for b in names[i + 1 :] + list(still):
            v = share(live[a], live[b] if b in live else still[b])
            if v > 0.5 and {a, b} not in TOUCH:
                bad.append(f'{what}: {a} hits {b}, {v:.0f} mm3')
    return bad


def check():
    bad = [f'{n} is not a valid solid' for n in PARTS if not PARTS[n]['solid'].isValid()]
    still = {n: q['solid'] for n, q in PARTS.items() if q['group'] in ('fixed', 'bench')}
    bad += hits(still, {}, 'fixed')
    big = {'sensor of the largest size': lambda pad: box(X - 23, X + 23, pad - 25, pad + 25, PLANE, PLANE + 21)}
    for i in range(9):
        pad = FAR + (LOAD - FAR) * i / 8
        for high in (2.0, 21.0):
            live = pose(pad, 0.0, high)
            if high > 20:
                live |= {n: f(pad) for n, f in big.items()}
                del live['anvil']  # only force buttons stand on the disc. They are lower than the largest size
            bad += [b for b in hits(live, still, f'sled at {pad:.0f}, sensor {high:.0f} high') if not ('sensor of the largest size' in b and ('lever' in b or 'contacts' in b))]
    button = cz(19.05, X, LOAD + ANVIL, PLANE + 0.05, PLANE + 5.0).fuse(box(X - 9.53, X + 9.53, LOAD - 12.5, LOAD + ANVIL, PLANE + 0.3, PLANE + 2.3))
    bad += hits(pose(LOAD, 0.0, 2.3) | {'force button on the disc': button}, still, 'sled at the place for laying in')
    for tip, dy in TIPS.items():
        for off in (12.0, 15.0):  # the spot to press lies that far north of contact 3, see electronics/sensors.md
            pad = PRESS + dy - off
            if FAR > pad:
                bad.append(f'{tip}: the sled does not reach a spot {off} mm from contact 3')
            else:
                bad += hits(pose(pad, DOWN - (REST - TIP_Z[tip]), 2.0), still, f'{tip} down on a sensor {off:+.0f} mm from contact 3')
    return bad + real(still)


def body(kind, variant):
    """A real sensor around contact 3 at 0, 0 on the nest at 0, from its nest.csv: its box, and for flat ones the board, the highest place south of the lever and the button."""
    with open(OUT.parents[2] / f'electronics/{kind}/nest.csv', encoding='utf-8-sig') as f:
        at = {r['what']: [float(r[k]) for k in ('x_mm', 'y_mm', 'z_mm')] for r in csv.DictReader(f) if r['variant'] == variant}
    (x0, y0, z0), (x1, y1, z1) = at['corner_low'], at['corner_high']
    if kind in ('T1', 'G1'):
        return box(x0, x1, y0, y1, 0, z1), at
    board = fuse(box(x0, x1, y0, y1 if kind == 'I1' else 5.0, 0.05, at['clamp'][2]), box(x0, x1, y0, -4.0, 0.05, max(z1, 4.5)))
    return (board if kind == 'I1' else fuse(board, cz(x1 - x0, 0, at['middle'][1], 0.06, z1))), at


def real(still):
    """Every sensor of recipes.csv at the places where it is measured, with its light on the way. Nothing may stand there."""
    bad = []
    with open(OUT / 'recipes.csv', encoding='utf-8-sig') as f:
        R = list(csv.DictReader(f))
    for r in R:
        s, at = body(r['kind'], r['nest'])
        top, run, light = at['clamp'][2], [], None
        a, b = sorted((float(r['from'] or 0), float(r['to'] or 0)))
        if r['how'] == 'distance':
            bx, by, bz = at['beam']
            light = lambda pad, down, by=by, bz=bz: box(X - 11, X + 15, pad + by + 0.1, WHITE - 0.1, PLANE + bz - 4, PLANE + bz + 4)
            run = [(WHITE - by - d, 0.0) for d in (a, (a + b) / 2, b)]
        elif r['how'] == 'force':
            pad, touch = PRESS + TIPS[r['tip']] - at['middle'][1], REST - PLANE - at['middle'][2]
            run = [(pad, touch - 3.0), (pad, touch - 0.2)]
        elif r['how'] == 'metal':
            pad, zero = PRESS + TIPS['metal'] - at['middle'][1], LOW - PLANE - at['middle'][2]
            run = [(pad, zero - h) for h in (6.0, 0.2)]
        elif r['how'] in ('beam', 'lamp'):
            y = LAMP if r['how'] == 'beam' else EYE
            down = 251.0 - PLANE - at['beam'][2] - 100.0
            light = lambda pad, down, y=y, z=at['beam'][2]: cz(6, BEAM, y, PLANE + z + 0.1, 250.9 - down)
            run = [(y, down)]
        elif r['how'] == 'card':
            light = lambda pad, down, z=at['beam'][2]: cz(12, BEAM, CARD, PLANE + z + 0.1, LOW - down - 0.1)
            run = [(CARD, LOW - PLANE - at['beam'][2] - d) for d in (15.0, 25.0)]
        for pad, down in [(LOAD, 0.0), *run]:
            if not FAR <= pad <= LOAD or not 0 <= down <= DOWN:
                bad.append(f'{r["sensor"]}: place {pad:.1f}, press {down:.1f} is out of reach')
                continue
            live = pose(pad, down, top)
            if r['how'] != 'force':
                del live['anvil']
            it = s.copy()
            it.translate(V(X, pad, PLANE))
            live['sensor'] = it
            if light and (pad, down) != (LOAD, 0.0):
                live['light'] = light(pad, down)
            own = ({'sensor', 'lever'}, {'sensor', 'contacts'}, {'sensor', 'anvil'}, {'sensor', 'nest'} if r['how'] == 'force' else set())
            bad += [h for h in hits(live, still, f'{r["sensor"]}, sled {pad:.1f}, press {down:.1f}') if not any(o and all(n in h.split(': ')[1].split(', ')[0].split(' hits ') for n in o) for o in own)]
    return bad


def n21():
    """The parts of N21 without its tape cassette, and its function that moves them."""
    ours = dict(PARTS), list(solids.JOINTS)
    PARTS.clear()
    solids.JOINTS.clear()
    path = OUT.parent / 'N21/src/build.py'
    spec = importlib.util.spec_from_file_location('n21', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    before = dict(PARTS)
    PARTS.clear()
    m.cassette()
    tapes = set(PARTS)
    PARTS.clear()
    PARTS.update(ours[0])
    solids.JOINTS[:] = ours[1]
    return {n: q for n, q in before.items() if n not in tapes}, m


def with_n21(half):
    """N21 travels over N22 and lays sensors of every height into the nest. The neighbours in the line are looked at too."""
    theirs, m = n21()
    bad = []
    lay = pose(LOAD, 0.0, 2.0)
    fixed = {n: q['solid'] for n, q in PARTS.items() if q['group'] == 'fixed'}
    here = fixed | lay
    if half == 'nest':
        bad += hits(fixed, {'N21 ' + n: q['solid'] for n, q in theirs.items() if q['group'] == 'fixed'}, 'standing in N21')
    near = {}
    for r in csv.DictReader(open(m.OUT / 'neighbours.csv', encoding='utf-8')):
        near[f'{r["name"]} {len(near)}'] = box(*(float(r[k]) for k in ('x0', 'x1', 'y0', 'y1', 'z0', 'z1')))
    if half == 'nest':
        bad += hits(here, near, 'in the line')
    places = [(f'nozzle over the nest, sensor {h:.0f} high, spot {a:+.0f} {b:+.0f}', (X + a, LOAD + b, PLANE + h)) for h in (2.0, 5.5, 21.0) for a, b in ((0, -1), (-8, 5), (8, 5), (0, 16))]
    x0, x1, y0, y1 = m.ZONES[1]
    ways = [(a, b, m.TRAVEL) for a in m.steps(x0, x1, 50.0) for b in m.steps(y0, y1, 50.0)] + [(a, b, m.TRAVEL) for a in (62.0, 30.0, 0.0) for b in (-108.0, -60.0, 0.0)]
    if half == 'travel':
        places = [(f'travel at {a:.0f}, {b:.0f}', (a, b, c)) for a, b, c in ways]
    for what, at in places:
        d = [a - b for a, b in zip(at, m.REF)]
        way = {'y': (0, d[1], 0), 'x': (d[0], d[1], 0), 'z': tuple(d)}
        live = {}
        for n, q in theirs.items():
            if q['group'] != 'fixed':
                s = q['solid'].copy()
                s.translate(V(*way[q['group']]))
                live['N21 ' + n] = s
        if what.startswith('travel'):
            live['N21 cargo'] = box(at[0] - 12.5, at[0] + 12.5, at[1] - 12.5, at[1] + 12.5, at[2] - 22, at[2])
        for a, s in live.items():
            for b, q in here.items():
                v = share(s, q)
                if v > 0.5 and not (b == 'lever' and a == 'N21 nozzle'):
                    bad.append(f'{what}: {a} hits {b}, {v:.0f} mm3')
    return bad


def write():
    solids.write(OUT)
    rows = [('contact 3', X, 'sled', PLANE), ('load', X, LOAD, PLANE), ('south end', X, FAR, PLANE), ('white target', X, WHITE, PLANE + 10)]
    rows += [(n, X, PRESS + dy, TIP_Z[n]) for n, dy in TIPS.items()] + [('white card', BEAM, CARD, LOW), ('lamp above', BEAM, LAMP, 251.0), ('eye above', BEAM, EYE, 251.0), ('press down', 0, 0, DOWN), ('axle of the lever', PIVOT[0], 'sled', PIVOT[1])]
    table_of(OUT / 'places.csv', 'place x y z'.split(), rows)
    rows = [('load_y', LOAD, 'place of contact 3 while a sensor is laid in. The sled rests here'), ('white_y', WHITE, 'front of the white target'), ('plane_z', PLANE, 'nest, bottom of the sensors'), ('far_y', FAR, 'place of contact 3 at the other end of the way'), ('press_way', DOWN, 'way of the press')]
    for n, dy in TIPS.items():
        rows += [(f'{n}_y', PRESS + dy, 'middle of the tip'), (f'{n}_z', TIP_Z[n], 'its lower end with the press up. Measure it with a gauge block on the nest after building and put it in here')]
    rows += [('card_y', CARD, 'place of contact 3 with a light gate below the white card'), ('card_z', LOW, 'lower side of the white card with the press up. As metal_z'), ('lamp_y', LAMP, 'place of contact 3 with a receiver below the sender that looks down'), ('eye_y', EYE, 'place of contact 3 with a sender below the receiver that looks down'), ('ref_z', 251.0, 'window of both with the press up'), ('lamp_light', 4080.0, 'light of the sender above at 100 mm, nW on each mm2: 40 mW/sr at 100 mA and 102 mA, data sheet of the lamp. Trial S9 puts the measured value here')]
    rows += [('force_1000_most_N', 981.0, 'range of the cell, Phidgets 3138'), ('force_50_most_N', 49.0, 'range of the cell, Phidgets 3133')]
    rows += [('cam_in', CAM[0][0] - CAM[1][0], 'the cam pushes the pin of the lever so far to the west'), ('cam_long', CAM[1][1] - CAM[0][1], 'on this way of the sled'), ('crank', CRANK, 'from the axle of the lever to its pin'), ('finger', FINGER, 'from the axle to the spot on the sensor')]
    table_of(OUT / 'geometry.csv', 'name value note'.split(), rows)
    table_of(OUT / 'home.csv', 'axis pushed_from_back edge_mm limit_low limit_high'.split(), [('N22/Y1', PUSHED, -1.0, FAR - LOAD, 0.0), ('N22/Z2', PUSHED, 1.0, 0.0, DOWN)])


if __name__ == '__main__':
    if '--write' in sys.argv:
        write()
        found = list(WRONG)
    else:
        found = WRONG + (with_n21(sys.argv[-1]) if '--with-n21' in sys.argv else check())
        print('\n'.join(sorted(set(found))) or 'nothing collides')
    sys.exit(bool(found))
