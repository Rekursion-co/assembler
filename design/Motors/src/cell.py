"""The motor cell: seven stations on shelf 915 in the north-east corner of the factory and their supplies on the floor.

python design/Motors/src/cell.py writes data/parts.csv, shapes.csv, screws.csv, held.csv and axes.csv.
"""

import math
import sys

from kit import HOME, Cell, Place, box, cabinet_air, raster, rod, table

sys.path.append(str(HOME.parent / 'src'))
import ownparts

Y = 430.0  # every work piece stands on this line
FLOOR = 915.0  # top of the shelf
DECK = 927.0  # top of the base plates
SMOKE = 1233.0  # height of the pipe for the smoke of the laser: over the back channel, and below the bend of the fibre
WIND = 1016.0  # here the stator stands while it is wound, the needle passes below it
NEST = 1000.0  # where the work pieces stand
RISER = 40.0  # a motor stands so much higher on the joining table, on a ring with room for its shaft: the longest one reaches 38 mm out
STUB = 14.0  # the ring that carries a stator on the grinding table, the wheel runs out below the bore
ARBOR = 17.0  # so high over the table begins a rotor on its arbor, the wheel runs out below it and stays over the ring
PADS = 384.0  # y of the six pads of the test station that the spring pins meet
TESTS = 1050.0  # upper side of the test nest
FEED_ACCEL = 3000.0  # degrees/s2 of the feed roll, that is 0.5 m/s2 of the strip
TOP = 1355.0  # the next shelf begins at 1362
ARM = 380.0  # mm, length of the runner's arm
PIVOT = 770.0  # y of its shoulder
AL = 'EN AW-6082'
# x of the work piece in every station
HEAD_Y = 340.0  # y at which the laser waits while the stacking arm works
AT = dict(
    rotor=4485.0,
    stator=4570.0,
    press=4772.0,
    coat=4930.0,
    oven=5052.0,
    grind=5212.0,
    wind=5408.0,
    join=5610.0,
    test=5787.0,
)


# Screws of the base plates into the shelf. Those at y below 76 find the bar in the rear edge of the panel, the others a rivet nut in its sheet, between two ribs
FEET = dict(
    Cut=[(4354, 60), (4564, 60), (4600, 580), (4348, 636), (4348, 756)],
    Press=[(4692, 68), (4848, 68), (4698, 500), (4836, 540)],
    Coat=[(4881, 68), (5103, 68), (4881, 476), (5103, 572)],
    Grind=[(5130, 68), (5294, 68), (5130, 540), (5294, 540)],
    Wind=[(5328, 68), (5484, 68), (5328, 540), (5484, 548)],
    Join=[(5525, 68), (5695, 68), (5525, 540), (5695, 540)],
    Test=[(5742, 68), (5832, 68), (5742, 540), (5826, 540)],
    Cooling=[(5041, 601), (5041, 665)],
)


def deck(c, name, x0, x1, y0=60.0, y1=560.0, more=()):
    """Base plate of a station, screwed to the shelf."""
    p = c.add(f'{name} deck', 'base', [box(x0, x1, y0, y1, FLOOR, DECK), *more], 'mill', AL)
    c.through(p, 'M6', 'z', FEET[name], FLOOR - 1, DECK + 1, (DECK - 6, DECK + 1))
    c.hold(p, 'shelf', f'{len(FEET[name])} M6 into the shelf panel, Frame/light.csv')
    return p


def column(c, name, x, back, plate, top=1304.0):
    """Two cheeks behind the base plate of a standing stage, and a tie. back: y of the back of that plate."""
    d = f'{name} deck'
    front = back
    for side in (-1, 1):
        x0, x1 = sorted((x + side * 54, x + side * 42))
        cheek = c.add(f'{name} cheek', 'base', box(x0, x1, front - 130, front, DECK, top), 'mill', AL)
        for y in (front - 115, front - 65, front - 15):
            c.screw('M5', 25, ((x0 + x1) / 2, y, FLOOR), (0, 0, 1), [d, cheek], sink=5)
        for z in (960, 1060, 1160, top - 20 if top < 1290 else 1250):
            c.screw('M5', 25, ((x0 + x1) / 2, front + 12, z), (0, -1, 0), [plate, cheek], sink=5)
    tie = c.add(f'{name} tie', 'base', box(x - 42, x + 42, front - 130, front - 118, 1180, top), 'mill', AL)
    cheeks = [f'{name} cheek', f'{name} cheek 2']
    for side, cheek in zip((-1, 1), cheeks):
        for z in (1195, top - 15):
            c.screw('M4', 25, (x + side * 54, front - 124, z), (-side, 0, 0), [cheek, tie], sink=4)


def tower(c, name, x, back, motor, stroke, note, **more):
    """Standing stage: motor on top, the carriage waits up there and works downwards."""
    p = Place((x, back, TOP), '-z', '+x', '+y')
    base, car = c.stage(f'{name} Z', 'base', f'{name} head', p, motor, stroke, brake=True, note=note, **more)
    column(c, name, x, back, base, 1355 - (111 if motor == 'M57B' else 81.2))
    return base, car


def sideways(c, name, x, front, z, shift, stroke, on, bolts, carriage=48.0, note=''):
    """Short stage along x on the carriage of a tower. shift: x of the middle of its carriage at the start.
    bolts: screws that hold it, x and z from the middle and their size. They lie where a key reaches them past the finished stage.
    """
    p = Place((x + shift - 72 - carriage / 2, front, z), '+x', '+z', '+y')
    base, car = c.stage(f'{name} X', f'{name} head', f'{name} tool', p, 'M42P', stroke, carriage=carriage, note=note)
    for dx, dz, size in bolts:
        for s in (-1, 1):
            c.screw(size, 16, (x + dx, front + 12, z + s * dz), (0, -1, 0), [base, on], sink=float(size[1:]))
    return car, front + 53


BESIDE = (-38, 30, 'M5'), (38, 20, 'M5')  # left of the rails, and between rail and ball screw


def turntable(c, name, x, note):
    """Work piece table: step motor below, thrust ring between table and disc."""
    d = f'{name} deck'
    top = c.add(
        f'{name} table',
        'base',
        box(x - 50, x + 50, Y - 50, Y + 50, 980, 988),
        'mill',
        AL,
        cut=rod('z', x, Y, 11.1, 979, 989),
    )
    for sx in (-1, 1):
        x0, x1 = sorted((x + sx * 50, x + sx * 36))
        wall = c.add(f'{name} table wall', 'base', box(x0, x1, Y - 50, Y + 50, DECK, 980), 'mill', AL)
        for y in (Y - 38, Y + 38):
            c.screw('M5', 25, ((x0 + x1) / 2, y, FLOOR), (0, 0, 1), [d, wall], sink=5)
            c.screw('M4', 16, ((x0 + x1) / 2, y, 988), (0, 0, -1), [top, wall], sink=4)
    m = c.motor(f'{name} table motor', 'base', 'M42', 'z', (x, Y), 980, 1, shaft=18)
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            c.screw('M3', 10, (x + sx, Y + sy, 988), (0, 0, -1), [top, m], sink=2)
    ring = c.buy(f'{name} thrust ring', 'base', rod('z', x, Y, 35, 988, 991, 25), 'needle thrust ring AXK5070')
    c.hold(ring, top, 'lies on the table')
    disc = c.add(
        f'{name} disc',
        f'{name} table',
        rod('z', x, Y, 45, 991, NEST),
        'mill',
        'C45',
        cut=rod('z', x, Y, 2.55, 990, 1001),
    )
    c.hold(disc, m, 'glued on the shaft with retaining compound, 250 °C take it off')
    c.axis(
        f'{name} C',
        f'{name} table',
        'base',
        'turn',
        (0, 0, 1),
        (x, Y, 0),
        -360,
        360,
        0,
        'M42',
        360,
        note,
        eff=1.0,
        speed=720,
        accel=3600,
    )
    return disc


def cut(c):
    """Strip from a coil, cut by laser, and an arm that stacks the sheets on two nests."""
    d = deck(c, 'Cut', 4333.6, 4636, 44.6, 640, [box(4333.6, 4460, 640, 780, FLOOR, DECK), box(4636, 4637.9, 44.6, 525, FLOOR, DECK)])  # fmt: skip
    x = 4400.0
    # coil on a pin between two cheeks
    coil = c.buy('Strip coil', 'coil', rod('x', 690, 1190, 150, x - 31, x + 31, 75), 'strip coil')
    hub = c.add('Coil hub', 'coil', [rod('x', 690, 1190, 74.8, x - 31, x + 31, 9)], 'print', 'PETG', kg=0.35)
    c.hold(coil, hub, 'pushed on the hub, between two discs')
    pin = c.add(
        'Coil pin',
        'base',
        rod('x', 690, 1190, 8, 4354, 4446),
        'bar',
        'C45',
        note='flat of the pin upwards, for the point of its screw',
    )
    c.hold(hub, pin, 'turns on the pin, its bore of 18 leaves 1 mm of play all round')
    for x0, x1 in ((4354, 4364), (4436, 4446)):
        cheek = c.add(
            'Coil cheek',
            'base',
            box(x0, x1, 650, 730, DECK, 1215),
            'mill',
            AL,
            cut=[
                rod('x', 690, 1190, 8, x0 - 1, x1 + 1),
                rod('x', 690, 1145, 10, *((4356, 4365) if x0 < x else (4435, 4444))),
            ],
        )
        c.screw('M5', 25, ((x0 + x1) / 2, 665, FLOOR), (0, 0, 1), [d, cheek], sink=5)
        c.screw('M5', 25, ((x0 + x1) / 2, 715, FLOOR), (0, 0, 1), [d, cheek], sink=5)
        c.hold(pin, cheek, 'lies in the bore, Ø16 H7/h9')
        if x0 < x:  # one screw to loosen when the coil is empty
            q = c.buy('Coil pin screw', 'base', rod('z', (x0 + x1) / 2, 690, 2, 1198, 1210), 'set screw M4x12')
            c.names[cheek]['cut'].append(rod('z', (x0 + x1) / 2, 690, 2, 1190, 1216))
            c.hold(q, cheek, 'thread M4, presses on a flat of the pin')
    for s in (-1, 1):
        coil_brake(c, x, s, hub, f'Coil cheek{" 2" if s > 0 else ""}')
    c.axis(
        'Coil',
        'coil',
        'base',
        'turn',
        (1, 0, 0),
        (0, 690, 1190),
        -360,
        360,
        0,
        'none',
        360,
        'pulled by the strip, two felt shoes keep it tight',
        speed=120,
        accel=400,
    )
    # feed
    strip = c.buy(
        'Strip',
        'base',
        box(x - 31, x + 31, 110, 690, 1039.6, 1040),
        'strip coil',
        kg=0.1,
        note='the skeleton is cut into pieces behind the table',
    )
    feed(c, d, strip)
    mb = c.add(
        'Feed motor plate',
        'base',
        box(4464, 4472, 497, 560, DECK, 999),
        'mill',
        AL,
        cut=rod('x', 520, 971.1, 12.6, 4463, 4473),
        note='its four holes for the motor are long, to pull the belt tight',
    )
    foot = c.add('Feed motor foot', 'base', box(4472, 4490, 497, 560, DECK, 945), 'mill', AL)
    c.screw('M4', 20, (4464, 503, 936), (1, 0, 0), [mb, foot], sink=4)
    c.screw('M4', 20, (4464, 554, 936), (1, 0, 0), [mb, foot], sink=4)
    for y in (518, 538):
        c.screw('M5', 20, (4481, y, FLOOR), (0, 0, 1), [d, foot], sink=5)
    m = c.motor('Feed motor', 'base', 'M42', 'x', (520, 971.1), 4472, -1, shaft=19)
    for y in (504.5, 535.5):
        strip = c.add('Motor strip', 'base', box(4460, 4464, y - 5, y + 5, 949, 993.2), 'bar', 'S275', note='covers two long holes, the screws press on it')  # fmt: skip
        for z in (955.6, 986.6):
            c.screw('M3', 16, (4460, y, z), (1, 0, 0), [strip, mb, m])
    k = c.buy(
        'Feed belt',
        'base',
        box(4453, 4461, 512, 528, 963.1, 1038.1),
        'belt drive set GT2',
        cut=[rod('x', 520, 1030.1, 4, 4452, 4462), rod('x', 520, 971.1, 2.55, 4452, 4462)],
        note='belt 158 long, two pulleys with 20 teeth, bores 8 and 5',
    )
    c.hold(k, m, 'two pulleys, clamped on the shafts')
    c.axis(
        'Cut feed',
        'rolls',
        'base',
        'turn',
        (1, 0, 0),
        (0, 520, 1030.1),
        -1e6,
        1e6,
        0,
        'M42',
        360,
        'one turn feeds 59.7 mm of strip. A slow start: the coil of 24 kg hangs on it',
        speed=1200,
        accel=FEED_ACCEL,
    )
    # table
    grid = c.add(
        'Cut grid',
        'base',
        box(4362, 4438, 392, 468, 1030, 1039.4),
        'mill',
        'brass',
        cut=[box(4368, 4432, 398, 462, 1029, 1037.5)],
        note='pins under the sheet, wear part',
    )
    for x0, x1 in ((4350, 4362), (4438, 4450)):
        w = c.add('Cut table wall', 'base', box(x0, x1, 380, 480, DECK, 1039.4), 'mill', AL)
        for y in (392, 468):
            c.screw('M5', 25, ((x0 + x1) / 2, y, FLOOR), (0, 0, 1), [d, w], sink=5)
        s = 1 if x0 < x else -1
        for y in (410, 450):
            c.screw('M3', 16, (x0 if s > 0 else x1, y, 1034), (s, 0, 0), [w, grid], sink=2)
    funnel = c.add(
        'Cut funnel',
        'base',
        box(4362, 4438, 393, 467, 1000, 1029.5),
        'sheet',
        'S275',
        cut=box(4363, 4437, 394, 466, 999, 1031),
    )
    # from inside, before the grid is on
    c.screw('M3', 8, (4363, 430, 1015), (-1, 0, 0), [funnel, 'Cut table wall'])
    c.screw('M3', 8, (4437, 430, 1015), (1, 0, 0), [funnel, 'Cut table wall 2'])
    # scrap and slag fall into a drawer. It comes out to the front below the coil, where a person can reach it.
    # its floor also stops the beam, which is 9 mm wide down there
    plate = c.add(
        'Drawer floor',
        'base',
        box(4366, 4434, 100, 493.7, 928, 936),
        'mill',
        AL,
        note='stops the beam, its end stands in the opening of the wall',
    )
    tray = c.add(
        'Scrap drawer',
        'base',
        [box(4366, 4434, 100, 488, 936, 998), box(4366, 4379, 110, 380, 936, 937), box(4421, 4434, 110, 380, 936, 937)],
        'sheet',
        'S275',
        cut=[box(4367, 4433, 101, 487, 937, 999), box(4379, 4421, 101, 487, 935, 938), box(4367, 4433, 101, 110, 935, 938), box(4367, 4433, 380, 487, 935, 938)],
        note='open below. Its folded edges end before the place where the beam lands',
    )  # fmt: skip
    for y in (120, 205, 290, 370):
        for dx in (-27, 27):
            c.screw('M3', 6, (x + dx, y, 937), (0, 0, -1), [tray, plate])
    front = c.add('Drawer front', 'base', box(4362.5, 4437.5, 493.7, 505.7, 927.5, 1003), 'mill', AL, cut=box(4361, 4439, 497, 502, 927, 928.9), note='Groove for the felt')  # fmt: skip
    q = c.buy(
        'Drawer felt',
        'base',
        box(4362.5, 4437.5, 497, 502, 927, 928.9),
        'felt 5x2x75',
        note='wool, black. It slides on the deck and closes the slit under the front',
    )
    c.hold(q, front, 'glued in its groove')
    for dx in (-22, 22):
        c.screw('M4', 20, (x + dx, 505.7, 932), (0, -1, 0), [front, plate], sink=4)
    # The switch stands behind the drawer, its magnet on the back of it. Sizes of the maker: 36 x 26 x 13, holes 22 mm apart, 19 mm from one edge
    foot = c.add('Drawer switch foot', 'base', box(4374, 4426, 58, 68, DECK, 955), 'mill', AL)
    eye = c.add('Scrap drawer switch', 'base', box(4382, 4418, 68, 81, 929, 955), 'buy', 'coded magnetic switch', kg=0.1, note='MPC-114105, its price stands with the wiring')  # fmt: skip
    mag = c.add('Scrap drawer magnet', 'base', box(4382, 4418, 87, 100, 929, 955), 'buy', 'coded magnet', kg=0.03, note='comes with the switch, 6 mm in front of it')  # fmt: skip
    nut = c.add('Drawer magnet bar', 'base', box(4380, 4420, 101, 109, 940, 956), 'bar', AL, note='inside the drawer')
    for dx in (-21, 21):
        c.screw('M5', 25, (x + dx, 63, FLOOR), (0, 0, 1), [d, foot], sink=5)
    for dx in (-11, 11):
        c.screw('M4', 16, (x + dx, 81, 948), (0, -1, 0), [eye, foot], sink=6)
        c.screw('M4', 16, (x + dx, 87, 948), (0, 1, 0), [mag, tray, nut], sink=6)
    grip = c.add('Drawer handle', 'base', box(4380, 4420, 505.7, 525, 950, 962), 'print', 'POM-C', note='black')
    for dx in (-12, 12):  # from outside, so that the thread lies in the front and not in plastic
        c.screw('M4', 25, (x + dx, 525, 956), (0, -1, 0), [grip, front], sink=4)
    c.hold(plate, d, 'slides on it between the walls of the table')
    c.hold(front, 'Front wall', 'two magnets hold it shut, a switch in the safety circuit knows it')
    # head: stage along y, on it a short one along x
    # its motor stands out by 2.4 behind the end of the base plate, 1 mm in front of the back wall
    p = Place((x, 48, 1152), '+y', '+x', '+z')
    base, car = c.stage(
        'Cut Y',
        'base',
        'Cut bridge',
        p,
        'M42P',
        124,
        carriage=48,
        long_block=True,
        speed=80,
        accel=4000,
        note='path of the laser and way out of the light',
    )
    for x0, x1 in ((4346, 4356), (4444, 4454)):
        w = c.add('Cut head wall', 'base', box(x0, x1, 80, 305, DECK, 1152), 'mill', AL)
        for y in (90, 190, 295):
            c.screw('M4', 20, ((x0 + x1) / 2, y, 1164), (0, 0, -1), [base, w], sink=4)
        for y in (95, 190, 290):
            c.screw('M5', 25, ((x0 + x1) / 2, y, FLOOR), (0, 0, 1), [d, w], sink=5)
    c0 = 48 + 24 + 48  # south end of the bridge
    east = 4535.5
    p = Place((east, c0 + 24, 1205), '-x', '+y', '+z')
    base2, car2 = c.stage(
        'Cut X',
        'Cut bridge',
        'Cut head',
        p,
        'M42P',
        64,
        carriage=48,
        long_block=True,
        start=32,
        speed=80,
        accel=4000,
        note='path of the laser',
    )
    for dx in (-38, 38):  # between rail and ball screw, beside the carriage
        for dy in (-15, 15):
            c.screw('M5', 16, (x + dx, c0 + 24 + dy, 1217), (0, 0, -1), [base2, car], sink=5)
    # carriage of the x stage in the drawn place
    xm = east - (24 + 48 + 32 + 24)
    hy = HEAD_Y  # the head waits here, outside of the way of the stacking arm
    arm = c.add(
        'Head arm',
        'Cut head',
        [box(xm - 24, xm + 24, c0 - 30, hy - 26, 1258, 1274), box(x - 33, x + 35, hy - 60, hy + 20, 1258, 1274)],
        'mill',
        AL,
        cut=box(x - 25.2, x + 25.2, hy - 25.2, hy + 27, 1257, 1275),
    )
    for dx in (-17, 17):
        for dy in (-10, 58):
            c.screw('M4', 16, (xm + dx, c0 + dy, 1274), (0, 0, -1), [arm, car2], sink=8)
    # The fibre does not move: it would need a bend of 200 mm and the box has 50 mm above the head. The beam leaves
    # its fixed lens parallel, 7 mm wide, and three mirrors bring it to the lens of the head:
    # from the lens to the west, along y to the bridge, along x to the head, down
    head = c.buy(
        'Laser head',
        'Cut head',
        [box(x - 25, x + 25, hy - 25, hy + 25, 1075, 1276), rod('z', x, hy, 6, 1041, 1075)],
        'laser cutting head',
        note='lens, window, nozzle and height sensor, without its collimator',
    )
    lug = c.add('Head clamp', 'Cut head', box(x - 25, x + 25, hy - 40, hy - 25, 1236, 1258), 'mill', AL)
    for dx in (-15, 15):
        c.screw('M4', 20, (x + dx, hy - 33, 1274), (0, 0, -1), [arm, lug], sink=8)
        c.screw('M4', 20, (x + dx * 0.4, hy - 40, 1244), (0, 1, 0), [lug, head], sink=2)
    bx, by, bz = 4497.0, 100.0, 1300.0  # the beam turns here
    bend = 'beam bender with mirror 25 mm'
    m3 = c.buy('Head mirror', 'Cut head', box(x - 23, x + 23, hy - 23, hy + 23, 1277, 1323), bend)
    c.hold(m3, head, 'four M4 into the flange on top of the head')
    marm = c.add(
        'Mirror arm',
        'Cut bridge',
        [box(4474, 4511, 167, 195, 1217, 1277), box(4474, 4511, 195, hy + 23, 1261, 1277)],
        'mill',
        AL,
        note='carries the second mirror beside the head',
    )
    for dx in (4482, 4503):
        c.screw('M5', 25, (dx, 181, 1205), (0, 0, 1), [base2, marm], sink=0)
    m2 = c.buy('Bridge mirror', 'Cut bridge', box(bx - 23, bx + 23, hy - 23, hy + 23, 1277, 1323), bend)
    for dy in (-14, 14):
        c.screw('M4', 20, (4492.5, hy + dy, 1261), (0, 0, 1), [marm, m2], sink=6)
    post = c.add('Optics post', 'base', box(4545, 4585, 75, 125, DECK, 1265), 'mill', AL)
    table = c.add('Optics plate', 'base', box(4474, 4634, 75, 125, 1265, 1277), 'mill', AL)
    for y in (85, 115):
        c.screw('M5', 25, (4565, y, FLOOR), (0, 0, 1), [d, post], sink=5)
        c.screw('M5', 25, (4552, y, 1277), (0, 0, -1), [table, post], sink=6)
    m1 = c.buy('Fixed mirror', 'base', box(bx - 23, bx + 23, by - 23, by + 23, 1277, 1323), bend)
    for dy in (-14, 14):
        c.screw('M4', 16, (bx, by + dy, 1265), (0, 0, 1), [table, m1], sink=4)
    col = c.buy('Collimator', 'base', rod('x', by, bz, 17.5, 4530, 4655), 'collimator of the laser cutting head')
    low = c.add(
        'Collimator seat',
        'base',
        box(4592, 4622, 72, 128, 1277, 1299.9),
        'mill',
        AL,
        cut=rod('x', by, bz, 17.5, 4591, 4623),
    )
    cap = c.add(
        'Collimator cap',
        'base',
        box(4592, 4622, 72, 128, 1300.1, 1323),
        'mill',
        AL,
        cut=rod('x', by, bz, 17.5, 4591, 4623),
    )
    for y in (76.5, 123.5):
        c.screw('M4', 40, (4607, y, 1323), (0, 0, -1), [cap, low], sink=6)
    for px_, dy in ((4597, -15), (4617, 15)):  # beside the lowest line of the bore, where the seat is thick enough
        c.screw('M4', 16, (px_, by + dy, 1265), (0, 0, 1), [table, low], sink=4)
    c.hold(col, low, 'clamped by its cap')
    fibre = c.buy(
        'Laser fibre',
        'base',
        [
            rod('x', by, bz, 15, 4655, 4730),
            box(4730, 4830, by - 5, by + 5, 1268, 1305),
            box(4830, 4840, by - 5, by + 5, 1261, 1280),
            box(4840, 4852, by - 5, by + 5, 1252, 1272),
            box(4852, 4880, by - 5, by + 5, 1226, 1264),
            box(4880, 4903, by - 5, by + 5, 1190, 1238),
            box(4898, 4935, by - 5, by + 5, 1100, 1200),
            box(4925, 4935, 70, by + 5, 1000, 1100),
            box(4925, 4935, 26, 80, 928, 1000),
            box(4925, 4935, 15, 35, 640, 928),
        ],
        'beam delivery',
        note='plug and fibre in its way behind the press: two bends of 200 mm, then down behind the shelf. It never moves',
    )
    c.hold(fibre, col, 'plug of the maker')
    # stacking arm
    px, py = 4485.0, 300.0
    post = c.add(
        'Stacker table',
        'base',
        box(px - 30, px + 32, py - 30, py + 26, 1056, 1064),
        'mill',
        AL,
        cut=rod('z', px, py, 11.1, 1055, 1065),
    )
    for y0, y1 in ((py - 40, py - 30), (py + 26, py + 36)):
        w = c.add('Stacker wall', 'base', box(px - 28, px + 32, y0, y1, DECK, 1064), 'mill', AL)
        s = 1 if y0 < py else -1
        for dx in (-22, 26):
            c.screw('M5', 25, (px + dx, (y0 + y1) / 2, FLOOR), (0, 0, 1), [d, w], sink=5)
            c.screw('M4', 20, (px + dx, y0 if s > 0 else y1, 1059.4), (0, s, 0), [w, post], sink=3)
    m = c.motor('Stacker motor', 'base', 'M42', 'z', (px, py), 1056, 1, shaft=19)
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            c.screw('M3', 10, (px + sx, py + sy, 1064), (0, 0, -1), [post, m], sink=2)
    # the arm waits over the nest of the stators: 85 mm to the side and 130 mm forward
    hub = c.add(
        'Stacker hub', 'Stacker', rod('z', px, py, 14, 1066, 1082), 'mill', AL, cut=rod('z', px, py, 2.55, 1065, 1083)
    )
    c.hold(hub, m, 'glued on the shaft with retaining compound, 250 °C take it off')
    r = math.hypot(85, 130)
    # drawn pointing along +y, the axis turns it to its places
    bar = c.add('Stacker arm', 'Stacker', box(px - 12, px + 12, py - 14, py + r + 12, 1082, 1090), 'mill', AL)
    for dx, dy in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
        c.screw('M3', 16, (px + dx, py + dy, 1090), (0, 0, -1), [bar, hub], sink=2)
    clamp = c.add(
        'Stacker lift clamp', 'Stacker', box(px - 12, px + 12, py + r - 32, py + r - 24, 1090, 1130), 'mill', AL
    )
    c.screw('M3', 16, (px, py + r - 28, 1082), (0, 0, 1), [bar, clamp])
    f = py + r - 14  # the rail lies on this side of the foot, the seat of its block is 10 mm away from it
    rail = c.buy('Stacker slide rail', 'Stacker lift', box(px - 4.5, px + 4.5, f - 6.5, f, 1097, 1190), 'rail MGN9')
    sb = c.buy(
        'Stacker slide block',
        'Stacker',
        box(px - 10, px + 10, f - 10, f - 1.5, 1098, 1126.9),
        'block MGN9C',
        cut=box(px - 4.7, px + 4.7, f - 6.7, f, 1097, 1128),
    )
    for dx in (-7.5, 7.5):  # the four holes of the maker. They go in before the drive covers them
        for dz in (-5, 5):
            c.screw('M3', 8, (px + dx, py + r - 32, 1112.45 + dz), (0, 1, 0), [clamp, sb], sink=3)
    c.hold(rail, sb, 'slides in the block')
    foot = c.add('Stacker foot', 'Stacker lift', box(px - 12, px + 12, f, py + r + 12, 1182, 1190), 'mill', AL)
    c.screw('M3', 12, (px, f - 6.5, 1186), (0, 1, 0), [rail, foot], sink=3.5)
    rodm = c.add('Stacker rod', 'Stacker lift', rod('z', px, py + r, 5, 1075, 1182), 'bar', 'C45')
    c.screw('M4', 16, (px, py + r, 1190), (0, 0, -1), [foot, rodm])
    stacker_lever(c, bar, foot, px, py + r)
    c.names['Stacker arm']['cut'] += [
        rod('z', px, py + r, 6, 1081, 1091),
        box(px - 5, px + 5, py + r - 21.5, py + r - 13, 1081, 1091),
    ]
    mag = c.buy('Stacker magnet', 'Stacker lift', rod('z', px, py + r, 30, 1062, 1075), 'electromagnet 60 mm')
    c.screw('M4', 25, (px, py + r, 1062), (0, 0, 1), [mag, rodm], sink=4)
    c.axis(
        'Stacker turn',
        'Stacker',
        'base',
        'turn',
        (0, 0, 1),
        (px, py, 0),
        -40,
        40,
        -33.18,
        'M42',
        360,
        '+33.2 degrees: over the strip. 0: rotors. -33.2: stators',
        eff=1.0,
        speed=240,
        accel=1200,
    )
    c.axis(
        'Stacker lift',
        'Stacker lift',
        'Stacker',
        'slide',
        (0, 0, -1),
        (0, 0, 0),
        0,
        58,
        0,
        'A15',
        round(0.4 * LEVER[0] / LEVER[1], 3),
        'downwards. A lever makes 3 mm of 1 mm of the rod, so one turn of the screw M2 x 0.4 moves it by 1.2',
        speed=42,
        accel=1000,
        eff=0.2,
    )
    y, z, _ = lever_at(py + r)
    c.axis('Stacker lever', 'Stacker lever', 'Stacker', 'turn', (1, 0, 0), (0, y, z), -28, 27, round(lever_turn(0), 3), 'none', 360, 'turned by the rod of the lift', speed=200, accel=5000)  # fmt: skip
    c.axis('Stacker pull', 'Stacker pull', 'Stacker', 'slide', (0, -1, 0), (0, 0, 0), 0, round(58 * LEVER[1] / LEVER[0], 3), 0, 'none', 1, 'rod of the lift', speed=42 * LEVER[1] / LEVER[0], accel=1000 * LEVER[1] / LEVER[0])  # fmt: skip
    # nests
    for name, nx, ny, r0 in (('Rotor nest', AT['rotor'], 455.0, 22.0), ('Stator nest', AT['stator'], Y, 40.0)):
        n = c.add(name, 'base', rod('z', nx, ny, r0, DECK, NEST + 5), 'mill', AL)
        for a0 in (-0.6, 0.6):
            c.screw('M5', 25, (nx + r0 * a0, ny, FLOOR), (0, 0, 1), [d, n], sink=5)
    # Light-tight walls. The coil and the feed stand outside, the strip comes in through a slit. Every corner has a folded edge with rivets, whose heads
    # lie outside where a rivet gun has room. The roof slides under the fold of the back wall before corner wall and door are on: the next shelf leaves only 6 mm
    note = 'matt black paint with soot inside, closes the light of the laser in. Black silicone in each corner and along the lower edge'
    wall = lambda n, s, cut=(): c.add(n, 'base', s, 'sheet', 'S275', cut=cut, note=note)
    w1 = wall('West wall', [box(4332, 4333.5, 43, 493.5, FLOOR, 1354), box(4333.5, 4345.5, 44.5, 46, DECK, 1354), box(4333.5, 4345.5, 490.5, 492, DECK, 1314)])  # fmt: skip
    w2 = wall(
        'East wall',
        [box(4638, 4639.5, 43, 525, FLOOR, 1354), box(4626, 4638, 44.5, 46, DECK, 1354), box(4639.5, 4651.5, 523.5, 525, DECK, 1342)],
        cut=[
            rod('x', by, bz, 18, 4637, 4641),
            rod('x', 78, SMOKE, 25.3, 4637, 4641),
            box(4637, 4641, 128, 162, 1060, 1200),
        ],
    )  # fmt: skip
    # its upper edge is folded over the rear edge of the roof
    w3 = wall('Back wall', [box(4333.5, 4638, 43, 44.5, FLOOR, 1357.1), box(4333.5, 4638, 44.5, 55, 1355.6, 1357.1)])
    w5 = wall(
        'Front wall',
        [box(4333.5, 4449, 492, 493.5, DECK, 1354), box(4333.5, 4351, 493.5, 507, DECK, 928.5)],
        cut=[
            box(4367, 4433, 491, 494, 1038.5, 1041.5),
            box(4365, 4435, 491, 494, 926, 999),
            box(4333, 4366, 491, 494, 1316, 1355),  # the magnet under the roof passes here
        ],
    )
    w6 = wall(
        'Feed side wall',
        [box(4449, 4450.5, 490.5, 602.5, DECK, 1354), box(4437, 4449, 490.5, 492, DECK, 1354), box(4450.5, 4462.5, 494, 600, DECK, 928.5)],
        cut=rod('x', 520, 1030, 6, 4448, 4452),
    )  # fmt: skip
    w7 = wall('Corner wall', [box(4638, 4700, 525, 526.5, DECK, 1354), box(4641, 4675, 526.5, 539, DECK, 928.5), box(4641, 4698, 526.5, 538, 1352.4, 1353.9)])  # fmt: skip
    w8 = wall('Press side wall', [box(4700, 4701.5, 523.5, 602.5, DECK, 1354), box(4688, 4700, 523.5, 525, DECK, 1342), box(4688, 4700, 562, 594, DECK, 928.5)])  # fmt: skip
    w9 = wall('Door frame', [box(4441, 4709, 602.5, 604, DECK, 1354), box(4465, 4640, 604, 616, DECK, 928.5)], cut=box(4452, 4699, 602, 605, 1012, 1166))  # fmt: skip
    w4 = c.add(
        'Roof',
        'base',
        [
            box(4330.5, 4641, 44.6, 525, 1354, 1355.5),
            box(4447.5, 4703, 525, 605.5, 1354, 1355.5),
            box(4330.5, 4332, 41.5, 495, 1343, 1354),
            box(4639.5, 4641, 41.5, 522.5, 1343, 1354),
            box(4332, 4447.5, 493.5, 495, 1338, 1354),
            box(
                4330.5, 4372, 493.5, 495, 1306, 1338
            ),  # covers the notch of the front wall and grips round the end of the west wall
            box(4330.5, 4332, 480, 495, 1306, 1343),
            box(4447.5, 4449, 493.5, 602.4, 1343, 1354),  # it ends behind the door frame
            box(4701.5, 4703, 528, 602.4, 1343, 1354),
            box(4449, 4701.5, 604, 605.5, 1338, 1354),
        ],
        'sheet',
        'S275',
        cut=[box(4329, 4447.4, 495, 526, 1337, 1356), box(4644.5, 4666.5, 603.9, 606, 1330, 1356)],
        note='matt black paint with soot inside. Its folded edges reach 11 mm over the walls. It goes on before corner wall and door frame and comes off after them, with the deck on a bench. A switch in the safety circuit knows whether it is there',
    )
    zs = (950, 1050, 1150, 1250)
    c.rivets('Rivets', 'base', w3, w1, 'y', [(4339.5, z) for z in (*zs, 1335)], 43, 1, 3)
    c.rivets('Rivets', 'base', w3, w2, 'y', [(4632, z) for z in (*zs, 1335)], 43, 1, 3)
    c.rivets('Rivets', 'base', w5, w1, 'y', [(4339.5, z) for z in (*zs, 1300)], 493.5, -1, 3)
    c.rivets('Rivets', 'base', w6, w5, 'y', [(4443, z) for z in (975, 1090, 1170, 1250, 1325)], 490.5, 1, 3)
    c.rivets('Rivets', 'base', w2, w7, 'y', [(4646, z) for z in (*zs, 1330)], 523.5, 1, 3)
    c.rivets('Rivets', 'base', w8, w7, 'y', [(4694, z) for z in (*zs, 1330)], 523.5, 1, 3)
    for y in (70, 150, 230, 310, 390, 470):
        c.screw('M3', 8, (4332, y, 921), (1, 0, 0), [w1, d])
        c.screw('M3', 8, (4639.5, y, 921), (-1, 0, 0), [w2, d])
    for px_ in (4365, 4440, 4545, 4610):
        c.screw('M3', 8, (px_, 43, 921), (0, 1, 0), [w3, d])
    c.screw('M3', 8, (4342, 500.5, 928.5), (0, 0, -1), [w5, d])
    for y in (500, 580):
        c.screw('M3', 8, (4456.5, y, 928.5), (0, 0, -1), [w6, d])
    for px_ in (4480, 4552, 4625):
        c.screw('M3', 8, (px_, 610, 928.5), (0, 0, -1), [w9, d])

    def nut(on, px_, z, y):
        """The roof comes off from outside: its screws end in rivet nuts."""
        i = c.buy('Roof nut', 'base', rod('y', px_, z, 3, y - 11.5, y - 1.5), 'rivet nut M4')
        c.names[on]['cut'].append(rod('y', px_, z, 3, y - 3.5, y - 1.4))
        c.hold(i, on, 'squeezed into its hole of 6 mm')
        c.screw('M4', 10, (px_, y, z), (0, -1, 0), [w4, i])

    for px_ in (4385, 4430):
        nut(w5, px_, 1346, 495)
    for px_ in (4470, 4550, 4625):
        nut(w9, px_, 1346, 605.5)
    for w in (w1, w2, w7):
        c.hold(w4, w, 'lies on its upper edge')
    c.hold(w4, w3, 'pushed under its folded edge')
    # a bar in each corner beside the door takes the threads of guide, frame and side wall. The sheets alone are too thin for one
    for x0, x1, side, sx, px_ in ((4441, 4449, w6, -1, 4444), (4701.5, 4709, w8, 1, 4706)):
        q = c.add('Corner bar', 'base', box(x0, x1, 595.5, 602.5, 929, 1342.8), 'bar', 'S275', note='black')
        for z in (960, 1035, 1125, 1215, 1305):
            c.screw('M3', 6, (4450.5 if sx < 0 else 4700, 599, z), (sx, 0, 0), [side, q])
        c.screw('M3', 8, (px_, 604, 945), (0, -1, 0), [w9, q])
    traps(c, d, w2, w5, w7, w8)
    leaf = c.add(
        'Door leaf',
        'door',
        [box(4447, 4703, 606, 607.5, 1006, 1170), box(4447, 4703, 604.4, 606, 1168.2, 1170)],
        'sheet',
        'EN AW-5754',
        note='slides up in front of the frame. Its folded upper edge closes the gap for the light. Matt black paint',
    )
    for x0, x1, lip, px_, q in ((4441, 4447, (4447, 4451), 4444, 'Corner bar'), (4703, 4709, (4699, 4703), 4706, 'Corner bar 2')):  # fmt: skip
        # The arm of the runner reaches in at z 1118 to 1148, close to the right side: no lip and no head of a screw there
        lips = [
            box(*lip, 608.5, 612, u, v) for u, v in (((1012, 1106), (1160, 1342)) if x0 > 4700 else ((1012, 1342),))
        ]
        g = c.add('Door guide', 'base', [box(x0, x1, 604, 612, 990, 1342), *lips], 'mill', 'POM-C', note='black. Its lip reaches 4 mm over the leaf' + (', with a gap for the arm. Break the edges of the gap, so that the leaf cannot catch' if len(lips) > 1 else ''))  # fmt: skip
        for z in (1000, 1050, 1100, 1165, 1245, 1325):
            c.screw('M3', 16, (px_, 612, z), (0, -1, 0), [g, w9, q])
    c.hold(leaf, g, 'slides in the guide')
    sill = c.add(
        'Door sill',
        'base',
        [box(4447, 4703, 604, 611, 996, 1005), box(4447, 4703, 608.5, 611, 1005, 1011)],
        'mill',
        AL,
        note='matt black paint. The leaf ends in its groove, so no light comes out below',
    )
    for px_ in (4490, 4575, 4660):
        c.screw('M3', 6, (px_, 602.5, 999), (0, 1, 0), [w9, sill])
    dm = c.motor(
        'Door motor', 'base', 'M20', 'x', (621, 1343), 4669, 1, shaft=10, note='Lifts the leaf with a cord on its drum'
    )
    q = c.add('Door drum', 'base', [rod('x', 621, 1343, 3.75, 4670, 4679), rod('x', 621, 1343, 6, 4670, 4671), rod('x', 621, 1343, 6, 4678, 4679)], 'turn', AL,
              cut=[rod('x', 621, 1343, 2.5, 4669, 4680)], note='takes seven turns of a braided cord of 0.5 mm in one layer, so one turn lifts 25.1 mm. The cord is knotted through a hole of 0.8 mm in the rim')  # fmt: skip
    c.hold(q, dm, 'glued on the shaft with retaining compound, 250 °C take it off')
    # the holes in its four corners take the radius that a cutter would leave, 0.95 of wall stays under them
    corner = [rod('x', b, z, 1.5, 4644, 4667) for b in (611.95, 630.05) for z in (1333.95, 1352.05)]
    q = c.add('Door motor clamp', 'base', box(4645, 4666, 604, 643, 1331.5, 1356), 'mill', AL, cut=[box(4644, 4667, 610.95, 631.05, 1332.95, 1353.05), box(4644, 4667, 630, 644, 1342.5, 1343.5), *corner], note='drill the four corners of the square hole first')  # fmt: skip
    c.hold(dm, q, 'clamped in its square hole of 20.1, 0.1 of play before the screw is tight')
    c.screw('M3', 20, (4655.5, 637, 1356), (0, 0, -1), [q], sink=3)  # closes the slit
    for px_, z in ((4650, 1338), (4661, 1348)):
        c.screw('M3', 6, (px_, 602.5, z), (0, 1, 0), [w9, q])
    c.axis(
        'Door',
        'door',
        'base',
        'slide',
        (0, 0, 1),
        (0, 0, 0),
        0,
        160,
        0,
        'M20',
        25.1,
        'cord on a drum of 7.5 mm. The leaf hangs on a motor of 20 mm, so the drum is small',
        speed=150,
        accel=500,
        eff=0.8,
    )
    cam = c.buy('Camera', 'base', box(4600, 4630, 300, 330, 1300, 1340), 'camera', note='sees both nests')
    q = c.add('Camera foot', 'base', box(4630, 4638, 298, 332, 1286, 1342), 'mill', AL)
    c.hold(cam, q, 'two M3')
    for y in (304, 326):
        c.screw('M3', 8, (4639.5, y, 1292), (-1, 0, 0), [w2, q])
    # Two switches of the laser stand still, only their magnets go with leaf and roof. So no cable goes to anything a person or a motor moves
    foot = c.add('Door switch foot', 'base', box(4660, 4698, 604, 638, 983, 995), 'mill', AL)
    pair(c, 'Door leaf switch', 'Door magnet', (4679, 612, 995), 'x', foot, 'base', 'door')
    bar = c.add(
        'Door magnet bar',
        'door',
        [box(4660, 4698, 607.5, 638, 1027, 1036), box(4660, 4698, 607.5, 611, 1013, 1027)],
        'mill',
        AL,
        cut=[rod('z', 4674.5, 617, 0.75, 1026, 1037), rod('z', 4674.5, 617, 2, 1026, 1031)],
        note='the cord of the door goes through the small hole before the magnet is screwed on, which covers its knot in the pocket below. A drop of glue on the knot',
    )
    c.hold(bar, leaf, 'epoxy glue: behind the leaf 2 mm are free, no head of a screw has room')
    foot2 = c.add('Cover switch foot', 'base', box(4333.5, 4363.5, 59, 97, 1300, 1312), 'mill', AL)
    pair(c, 'Laser cover switch', 'Cover magnet', (4336, 78, 1312), 'y', foot2, 'base', 'base')
    bar2 = c.add('Cover magnet bar', 'base', box(4335, 4363, 59, 97, 1344, 1354), 'mill', AL)
    for d in (-11, 11):
        c.screw('M4', 16, (4679 + d, 602.5, 989), (0, 1, 0), [w9, foot])
        c.screw('M4', 16, (4679 + d, 631, 1014), (0, 0, 1), ['Door magnet', bar], sink=6)
        c.screw('M4', 16, (4332, 78 + d, 1306), (1, 0, 0), [w1, foot2])
        c.screw('M4', 16, (4355, 78 + d, 1331), (0, 0, 1), ['Cover magnet', bar2], sink=6)
        c.screw('M4', 10, (4341, 78 + d, 1355.5), (0, 0, -1), [w4, bar2])


def coil_brake(c, x, s, hub, cheek):
    """Disc beside the coil and the felt shoe that rubs on it. s: -1 left, +1 right.

    When the strip stops, the coil of 24 kg must stop with it: 1.1 Nm at 0.5 m/s2. The hub on its pin gives 0.6 of it, the shoes the rest.
    """
    at = lambda p, q: (x + s * p, x + s * q) if s > 0 else (x + s * q, x + s * p)
    disc = c.add(
        'Coil disc',
        'coil',
        rod('x', 690, 1190, 110, *at(31, 33), 9),
        'sheet',
        'EN AW-5754',
        cut=[rod('x', 690 + 50 * dy, 1190 + 50 * dz, 2.1, *at(30, 34)) for dy, dz in PINS],
        note='comes off without a tool when a new coil goes on',
    )
    for dy, dz in PINS:
        q = c.buy('Disc pin', 'coil', rod('x', 690 + 50 * dy, 1190 + 50 * dz, 2, *at(20.8, 32.8)), 'dowel pin 4x12')
        c.names[hub]['cut'].append(rod('x', 690 + 50 * dy, 1190 + 50 * dz, 2, *at(20.5, 31.5)))
        c.hold(q, hub, 'pressed in')
    c.hold(disc, hub, 'hangs on three pins Ø4 x 12')
    shoe = c.add(
        'Brake shoe',
        'base',
        rod('x', 690, 1145, 9.8, *at(35, 42)),
        'bar',
        AL,
        cut=rod('x', 690, 1145, 5.5, *at(37, 43)),
        note='slides easily in the cheek',
    )
    felt = c.buy('Brake felt', 'base', rod('x', 690, 1145, 9.8, *at(33, 35)), 'felt disc 20x2')
    q = c.buy('Brake spring', 'base', rod('x', 690, 1145, 5, *at(37, 44), 3.9), 'compression spring 1.1x10x10')
    c.hold(shoe, cheek, 'stands in its bore, the spring presses it against the disc')
    c.hold(felt, shoe, 'glued on')
    c.hold(disc, felt, 'the felt presses it against the hub and brakes it')
    c.hold(q, cheek, 'stands in the bore behind the shoe, 7 long: 25 N')


PINS = (0.0, 1.0), (-0.866, -0.5), (0.866, -0.5)


LEVER = (57.0, 19.0)  # mm from the pivot to the roller at the magnet and to the roller at the rod, both square to their ways: so 1 mm of the rod is always 3 mm of the magnet


def lever_at(ym):
    """y and z of the pivot, and z of the roller at the magnet when the lift is up. ym: middle of the magnet."""
    return ym - 17 - LEVER[0], 1126.5, 1155.0


def long_hole(k, a, b, one, two, r=4.02):
    """A long hole with round ends for a roller of 8, along the axis k from a to b. one, two: where it begins and ends."""
    v = 0 if one[1] == two[1] else 1  # the direction in which it is long
    ends = [list(one), list(two)]
    ends[0][v] += r
    ends[1][v] -= r
    lo, hi = list(ends[0]), list(ends[1])
    lo[1 - v] -= r
    hi[1 - v] += r
    middle = box(a, b, lo[0], hi[0], lo[1], hi[1]) if k == 'x' else box(lo[0], hi[0], lo[1], hi[1], a, b)
    return [*(rod(k, *e, r, a, b) for e in ends), middle]


def lever_turn(down):
    """Degrees of the lever when the magnet is so many mm down. 0: its long arm lies level."""
    return math.degrees(math.atan((1155.0 - 1126.5 - down) / LEVER[0]))


def stacker_lever(c, bar, foot, px, ym):
    """The small actuator has 30 mm of stroke and 15 mm/s, the magnet goes down by 57. So the actuator lies on the arm, close to where it turns, and pulls the short end of a lever."""
    y, z, top = lever_at(ym)
    x, long, short = px + 18, *LEVER
    pad = c.add('Stacker drive foot', 'Stacker', box(px - 12, px + 26, 315, 343, 1090, 1100), 'mill', AL)
    for dx, y_ in ((-8, 320), (-8, 338), (5, 329)):
        c.screw('M3', 12, (px + dx, y_, 1082), (0, 0, 1), [bar, pad], sink=2)
    pin = y + short * (top - z) / long  # the roller in the fork, when the lift is up and the rod is out
    a = c.buy('Stacker lift', 'Stacker', box(x - 7.5, x + 7.5, 264.5, 346.5, 1100, 1118), 'A15')
    for y_ in (320, 338):
        c.screw('M3', 10, (x, y_, 1090), (0, 0, 1), [pad, a], sink=3)
    post = c.add('Stacker lever post', 'Stacker', [box(px, px + 9.5, y - 8, y + 8, 1090, 1135), rod('x', y, z, 2.6, px + 9.5, px + 16)], 'mill', AL)  # fmt: skip
    for d in (-4.5, 4.5):
        c.screw('M3', 16, (px + 6, y + d, 1082), (0, 0, 1), [bar, post], sink=2)
    q = c.add(
        'Stacker lever', 'Stacker lever',
        [box(px + 16.2, px + 19.8, y - 8, y + 72, z - 7, z + 7), box(px + 16.2, px + 19.8, y - 7, y + 7, z - 29, z), box(px + 19.8, px + 20.8, y - 7, y + 7, z - 7, z + 7)],
        'mill', AL,
        cut=[rod('x', y, z, 4, px + 15, px + 20), rod('x', y, z, 3.1, px + 19, px + 21), *long_hole('x', px + 15, px + 21, (y + 52.5, z), (y + 68.5, z)), *long_hole('x', px + 15, px + 21, (y, z - 26), (y, z - 14.5))],
        note='3.6 thick beside the fork, 4.6 round the bearing. The bearing is pressed into Ø8 N7 against the rim of 0.8. A roller of 8 runs in each long hole, 8.04 wide: smooth. Grease',
    )  # fmt: skip
    b = c.buy('Lever bearing', 'Stacker lever', rod('x', y, z, 4, px + 16, px + 20), 'bearing 693')
    c.hold(b, q, 'pressed into the lever')
    c.screw('M3', 16, (px + 20, y, z), (-1, 0, 0), [b, post])
    fork = c.add('Stacker rod fork', 'Stacker pull', [box(px + 9.9, px + 23, pin - 20, pin - 11, 1102.5, 1112.5), box(px + 9.9, px + 15.95, pin - 11, pin + 5, 1102.5, 1112.5)], 'mill', 'C45',
                 cut=rod('y', x, 1107.5, 1.65, pin - 21, pin - 10),
                 note='M4 for the rod of the actuator, 8 deep, thread lock 222')  # fmt: skip
    c.hold(fork, q, 'turned 8 mm onto the thread M4 of its rod. The roller of the fork runs in the slot of the lever')
    roll = c.buy('Lever roller', 'Stacker pull', rod('x', pin, 1107.5, 4, px + 16, px + 20), 'bearing 693')
    c.screw('M3', 10, (px + 20, pin, 1107.5), (-1, 0, 0), [roll, fork])
    link = c.add('Stacker link', 'Stacker lift', [box(px + 10.4, px + 15, ym - 22, ym - 12, 1149, 1181.9), box(px + 12, px + 15, ym - 22, ym + 8, 1181.9, 1190), rod('x', ym - 17, top, 2.6, px + 15, px + 16)], 'mill', AL)  # fmt: skip
    for y_ in (ym - 9, ym + 4.5):
        c.screw('M3', 8, (px + 15, y_, 1186), (-1, 0, 0), [link, foot])
    roll = c.buy('Lever roller', 'Stacker lift', rod('x', ym - 17, top, 4, px + 16, px + 20), 'bearing 693')
    c.screw('M3', 10, (px + 20, ym - 17, top), (-1, 0, 0), [roll, link])


def feed_sums():
    """Pull of the strip, grip of the rolls, torque and bending. The numbers that go in stand in inputs/process.csv."""
    p = {r['name']: float(r['value']) for r in table('inputs/process.csv') if r['name'].startswith('feed_')}
    out, inside, radius, start = 0.150, 0.075, 0.0095, math.radians(FEED_ACCEL) * 0.0095  # m, m/s2
    inertia = p['feed_coil_kg'] / 2 * (out**2 + inside**2)
    pull = inertia * start / out**2  # to start the full coil
    pull += p['feed_coil_kg'] * 9.81 * p['feed_hub_friction'] * 0.009 / out  # hub on its pin
    pull += 2 * p['feed_brake_N'] * p['feed_felt_friction'] * 0.045 / out  # two shoes
    stop = inertia * start / out  # Nm that the coil needs to stop with the strip
    stops = (
        p['feed_coil_kg'] * 9.81 * p['feed_hub_friction'] * 0.009
        + 2 * p['feed_brake_N'] * p['feed_felt_friction'] * 0.045
    )
    pull += p['feed_straighten_N'] + 2 * p['feed_light_felt_N'] * p['feed_felt_friction']
    press = 2 * p['feed_spring_N']
    grip = press * p['feed_grip']  # the feed roll alone drives, the press roll turns with the strip
    turn = pull * radius + 2 * press * 0.002 * 0.004  # Nm, four bearings
    bend = 5 * press * 83**3 / (384 * 210000 * math.pi / 64 * 19**4)  # mm, one roll between its bearings
    return dict(pull=pull, grip=grip, margin=grip / pull, turn=turn, bend=bend, stop=stop, stops=stops, press=press)


def feed(c, d, strip):
    """Feed roll and press roll, the rolls that make the strip straight, and what presses and holds them.

    The strip must be pulled with 21 N. Two springs of 221 N press the rolls together, and with friction of 0.12 between
    oiled steel the driven roll pulls 53 N before it slips. The strip only bends straight at the end of a coil: outside, at a
    radius of 150 mm, the coil is not yet bent for good, inside, at 75 mm, a sheet stays 0.5 mm hollow. It is hollow above,
    so the roll in the middle stands below. Three rolls are enough for that, and one of them is set by hand.
    """
    sums = feed_sums()
    assert sums['margin'] > 2 and sums['stops'] > sums['stop'] and sums['bend'] < 0.01, sums
    walls = []
    # y, z, does its bearing stand in a slot that is open above?
    places = [(520, 1030.1, None), (520, 1049.5, 1048.8), (547, 1046, None), (562, 1033.6, None), (577, 1046, 1043.3)]
    for s in (-1, 1):
        at = lambda p, q: (4400 + s * p, 4400 + s * q) if s > 0 else (4400 + s * q, 4400 + s * p)
        x0, x1 = at(38, 48)
        cut = []
        for y, z, low in places:
            cut += [rod('x', y, low or z, 8, *at(37, 44.5)), rod('x', y, z, 5.5, *at(37, 49))]
            if low:
                cut.append(box(*at(37, 44.5), y - 8, y + 8, low, 1081))
        cut.append(rod('z', 4400 + s * 41.8, 520, 5.3, 1078.5, 1081))  # the washer of the spring moves in it
        w = c.add(
            'Feed wall',
            'base',
            box(x0, x1, 500, 595, DECK, 1080),
            'mill',
            AL,
            cut=[*cut, *([] if s < 0 else [box(4437, 4442.9, 499, 601, 949, 961)])],
            note='' if s < 0 else 'groove for the earth spring of the drawer and its wire',
        )
        walls.append(w)
        if s > 0:  # the front of the drawer passes 0.5 mm beside the wall
            q = c.add('Drawer earth spring', 'base', [box(4442.6, 4442.9, 503, 523, 950, 960), box(4437.7, 4442.6, 503, 503.3, 951, 959), box(4437.5, 4437.8, 498, 503, 951, 959)],
                      'sheet', 'bronze', note='strip 0.3 mm, hard, bent. Its tongue presses on the bare edge of the drawer front')  # fmt: skip
            k = c.add('Drawer spring plate', 'base', box(4441.1, 4442.6, 510, 523, 950, 960), 'sheet', 'EN AW-5754', note='the ring terminal of the wire lies between plate and strip')  # fmt: skip
            c.screw('M3', 6, (4441.1, 517, 955), (1, 0, 0), [k, q, w])
        for y in (515, 585):
            c.screw('M5', 25, ((x0 + x1) / 2, y, FLOOR), (0, 0, 1), [d, w], sink=5)
    turned = lambda name, group, y, z, r, end, note: c.add(
        name,
        group,
        [
            rod('x', y, z, r, 4364, 4436),
            *(rod('x', y, z, 5.2, *q) for q in ((4360.8, 4364), (4436, 4439.2))),
            *(rod('x', y, z, 4, *q) for q in ((4356, 4360.8), (4439.2, end))),
        ],
        'bar',
        'C45',
        note=note,
    )
    low = turned('Feed roll', 'rolls', 520, 1030.1, 9.5, 4461, 'round within 0.01, ground or turned fine, never polished: it pulls the strip')  # fmt: skip
    high = turned('Press roll', 'base', 520, 1049.5, 9.5, 4444, 'turns with the strip, round within 0.01')
    line = [turned('Straightener roll', 'base', y, z, 6, 4444, 'turns with the strip') for y, z, _ in places[2:]]
    c.hold(strip, low, f'pinched between the two rolls with {sums["press"]:.0f} N')
    for roll, (y, z, slot), name in zip(
        [low, high, *line], places, ['Feed bearing'] * 2 + ['Straightener bearing'] * 3
    ):
        for s, w in zip((-1, 1), walls):
            a, b = sorted((4400 + s * 39.3, 4400 + s * 44.3))
            q = c.buy(name, 'base', rod('x', y, z, 8, a, b, 4), 'bearing 688')
            c.hold(q, roll, 'pressed on its end, 8 k5')
            c.hold(q, w, 'slides up and down in its slot, 16 H8' if slot else 'stands in its bore, 16 H7')
    s = c.add(
        'Light disc',
        'rolls',
        rod('x', 520, 1030.1, 14, 4451, 4452.7, 4),
        'print',
        'POM-C',
        note='black, covers the hole of the shaft in the wall',
    )
    c.hold(s, low, 'pushed on the shaft')
    for s, w in zip((-1, 1), walls):
        side = lambda p, q: tuple(sorted((4400 + s * p, 4400 + s * q)))
        mid, spring = 4400 + s * 43, 4400 + s * 41.8
        shoe = c.add('Press shoe', 'base', box(*side(38.1, 44.3), 512.1, 527.9, 1057.5, 1079.5), 'mill', 'C45')
        ring = c.buy('Press shoe washer', 'base', rod('z', spring, 520, 5, 1079.5, 1080.5, 2.65), 'hard washer M5')
        q = c.buy(
            'Feed spring', 'base', rod('z', spring, 520, 5, 1080.5, 1099.5, 2.5), 'die spring 10x5x25 extra heavy'
        )
        cap = c.add(
            'Feed spring cap',
            'base',
            box(*side(34.6, 48.6), 499, 541, 1080, 1105),
            'mill',
            AL,
            cut=rod('z', spring, 520, 5.3, 1079, 1099.5),
            note='stands on the wall, so the springs are always pressed to 19 long',
        )
        for y in (505.5, 534.5):
            c.screw('M4', 20, (mid, y, 1105), (0, 0, -1), [cap, w], sink=13)
        c.hold(shoe, 'Feed bearing 3' if s < 0 else 'Feed bearing 4', 'lies on it, in the slot of the wall')
        c.hold(ring, shoe, 'lies on it')
        c.hold(q, cap, 'stands in its bore, pressed by 6 mm: 221 N')
        shoe = c.add('Straightener shoe', 'base', box(*side(38.1, 44.3), 569.1, 584.9, 1054, 1076), 'mill', 'C45')
        cap = c.add('Straightener cap', 'base', box(*side(37, 48), 558.5, 595, 1080, 1092), 'mill', AL)
        for y in (563.5, 590):
            c.screw('M4', 16, (mid, y, 1092), (0, 0, -1), [cap, w], sink=5)
        here = 4400 + s * 41.5
        q = c.buy('Straightener screw', 'base', rod('z', here, 577, 3, 1076, 1101), 'set screw M6x25', note='drawn at the height where the strip runs straight. 1.5 turns down for the end of a coil')  # fmt: skip
        c.names[cap]['cut'].append(rod('z', here, 577, 3, 1079, 1093))
        nut = c.buy('Straightener nut', 'base', rod('z', here, 577, 5, 1092, 1097, 3), 'nut M6')
        c.hold(
            shoe, 'Straightener bearing 5' if s < 0 else 'Straightener bearing 6', 'lies on it, in the slot of the wall'
        )
        c.hold(q, cap, 'thread M6, its end stands on the shoe')
        c.hold(nut, q, 'thread M6, locks it on the cap')
    bar = c.add(
        'Strip sensor bar',
        'base',
        box(4362, 4438, 530, 544, 1058, 1068),
        'mill',
        AL,
        cut=rod('z', 4400, 536.5, 4.2, 1057, 1069),
        note='also holds the two walls apart',
    )
    for s, w in zip((-1, 1), walls):
        for y in (533.5, 540.5):
            c.screw('M3', 16, (4400 + s * 48, y, 1063), (-s, 0, 0), [w, bar], sink=4)
    eye = near_switch(c, 'Strip sensor', 'base', 4400, 536.5, 1041.5, 1, 1058, 1068, 'its face 1.5 mm above the strip')
    c.hold(eye, bar, 'stands in Ø8.4 in the bar, its own two nuts, 13 across flats, hold it there')


def pair(c, switch, magnet, at, along, foot, g, moves):
    """Coded switch lying on its foot, and its magnet 6 mm above it. Sizes of the maker: 36 x 26 x 13, holes 22 mm apart, 19 mm from one edge."""
    x, y, z = at
    flat = (x - 18, x + 18, y, y + 26) if along == 'x' else (x, x + 26, y - 18, y + 18)
    eye = c.add(
        switch,
        g,
        box(*flat, z, z + 13),
        'buy',
        'coded magnetic switch',
        kg=0.1,
        note='MPC-114105, its price stands with the wiring',
    )
    c.add(
        magnet,
        moves,
        box(*flat, z + 19, z + 32),
        'buy',
        'coded magnet',
        kg=0.03,
        note='comes with the switch, 6 mm above it',
    )
    for d in (-11, 11):
        c.screw(
            'M4',
            16,
            (x + d, y + 19, z + 13) if along == 'x' else (x + 19, y + d, z + 13),
            (0, 0, -1),
            [eye, foot],
            sink=6,
        )


def traps(c, d, east, front, corner, side):
    """What keeps the light in where strip, pipes, cables and fibre go through the walls."""
    lips = [box(4352, 4366.5, 493.5, 499.7, 1010, 1041), box(4433.5, 4448, 493.5, 499.7, 1010, 1041)]
    lips += [box(4362.3, 4366.5, 499.7, 519, 1010, 1041), box(4433.5, 4437.7, 499.7, 519, 1010, 1041)]
    rolls = [rod('x', 520, 1030.1, 10, 4350, 4450), rod('x', 520, 1049.5, 10, 4350, 4450)]
    low = c.add(
        'Slit block',
        'base',
        [box(4366.5, 4433.5, 493.5, 519, 1010, 1038.9), *lips],
        'mill',
        AL,
        cut=[*rolls, box(4364, 4436, 503.5, 508.5, 1035.6, 1042)],
        note='matt black paint, black anodising shines at 1080 nm. Groove for the felt',
    )
    up = c.add(
        'Slit cover',
        'base',
        [box(4352, 4448, 493.5, 499.7, 1041, 1066), box(4362.3, 4437.7, 499.7, 520, 1041, 1066)],
        'mill',
        AL,
        cut=[rolls[1], box(4364, 4436, 503.5, 508.5, 1040, 1044.4)],
        note='matt black paint. Groove for the felt',
    )
    felts = [
        ('Slit felt', low, [box(4366.5, 4433.5, 503.5, 508.5, 1035.6, 1039.6)]),
        ('Slit felt', up, [box(4366.5, 4433.5, 503.5, 508.5, 1040, 1044.4), *(box(x0, x1, 503.5, 508.5, 1039.6, 1040) for x0, x1 in ((4366.5, 4369), (4431, 4433.5)))]),
    ]  # fmt: skip
    for name, body, shape in felts:
        q = c.buy(
            name,
            'base',
            shape,
            'felt 5x5x67',
            note='wool, black. Cut it so that it stands 0.5 mm higher than drawn: the two press on each other and on the strip and close the way of the light',
        )
        c.hold(q, body, 'glued in its groove')
    for b, z in ((low, 1022), (up, 1058)):
        for x in (4380, 4420):
            c.screw('M3', 12, (x, 492, z), (0, 1, 0), [front, b])
    fill = c.add(
        'Deck filler',
        'base',
        [box(4636.2, 4676.8, 525.2, 606, FLOOR, DECK), box(4676.8, 4709, 560.3, 606, FLOOR, DECK)],
        'mill',
        AL,
        note='closes the floor below the walls',
    )
    c.through(fill, 'M5', 'z', [(4661, 556), (4680, 583)], FLOOR - 1, DECK + 1, (DECK - 5, DECK + 1))
    c.hold(fill, 'shelf', 'two M5 into the shelf panel')
    c.screw('M3', 8, (4652, 533, 928.5), (0, 0, -1), [corner, fill])
    for y in (569, 587):
        c.screw('M3', 8, (4694, y, 928.5), (0, 0, -1), [side, fill])
    hood = c.add(
        'Light hood',
        'base',
        [box(4588, 4638, 50, 170, 980, 1263), box(4636.5, 4638, 170, 182, 980, 1263), box(4636.5, 4638, 50, 170, 1263, 1274)],
        'sheet',
        'S275',
        cut=box(4589.5, 4639, 51.5, 168.5, 979, 1261.5),
        note='black inside, open below. Smoke, cables and air hose turn twice in it',
    )  # fmt: skip
    c.rivets('Rivets', 'base', east, hood, 'x', [*((176, z) for z in (995, 1080, 1165, 1250)), (62, 1268), (140, 1268), (160, 1268)], 4639.5, -1, 3)  # fmt: skip
    ring = [
        c.add(
            'Fibre ring',
            'base',
            b,
            'print',
            'POM-C',
            cut=rod('x', 100, 1300, 17.5, 4639, 4652),
            note='black, two halves that close round the collimator',
        )
        for b in (box(4639.5, 4651.5, 72, 128, 1272, 1300), box(4639.5, 4651.5, 72, 128, 1300, 1328))
    ]
    for y, y0, y1 in ((78, 72.5, 82), (122, 118, 127.5)):  # the wall is too thin for a thread
        bar = c.add(
            'Ring nut bar', 'base', box(4632, 4638, y0, y1, 1277.2, 1323), 'bar', 'S275', note='two threads M3, black'
        )
        for r, z in zip(ring, (1281.5, 1318.5)):
            c.screw('M3', 16, (4651.5, y, z), (-1, 0, 0), [r, east, bar], sink=3)
    # one hole for each cable, or light gets through beside it. Which one goes where: electrical/gland.csv
    bores, z = [], 1062.0
    for wide in (8.2, 7, 7, 7, 7, 6.4, 6.4, 6.4, 6.4, 6.4, 6.4, 5.4):
        bores.append(rod('x', 145, round(z + 4.3 + wide / 2, 1), wide / 2, 4639, 4652))
        z += 4.3 + wide
    bores += [rod('x', 134, 1082 + 24 * i, 2.5, 4639, 4652) for i in range(5)]  # thin cables without a plug
    bores.append(rod('x', 134, 1067.5, 3.2, 4639, 4652))  # cable of a switch, it has no plug either
    bars = [
        c.add(
            'Gland nut bar',
            'base',
            box(4632, 4638, 124, 166, z - 6, z + 6),
            'bar',
            'S275',
            note='two threads M3, black',
        )
        for z in (1057, 1203)
    ]
    for y0, y1 in ((122, 145), (145, 168)):
        g = c.add(
            'Cable gland',
            'base',
            box(4639.5, 4651.5, y0, y1, 1052, 1208),
            'print',
            'POM-C',
            cut=[b for b in bores if y0 <= b[2] + b[7] and b[2] - b[7] <= y1],
            note='black, two halves with 12 holes in their seam, the first one with 6 more. One cable in each, foam rubber round it',
        )
        for z, bar in zip((1057, 1203), bars):
            c.screw('M3', 16, (4651.5, (y0 + y1) / 2, z), (-1, 0, 0), [g, east, bar], sink=3)


def press(c):
    """Hot press that bonds the sheets of a stack."""
    x = AT['press']
    d = deck(c, 'Press', x - 95, x + 95)
    back = 290.0
    _, car = tower(c, 'Press', x, back, 'M57B', 158, 'bonds with 2.6 kN', lead=2.0, speed=40, accel=300)
    front = back + 53
    z = 1355 - 111 - 48  # top of the waiting carriage
    beam = c.add('Press beam', 'Press head', box(x - 40, x + 40, front, Y + 40, 1188, 1216), 'mill', AL)
    rib = c.add('Press foot plate', 'Press head', box(x - 48, x + 48, front, front + 12, 1106, 1188), 'mill', AL)
    for dx in (-30, 30):
        for zz in (z - 23, z - 69):
            c.screw('M5', 16, (x + dx * 38 / 30, front + 12, zz), (0, -1, 0), [rib, car], sink=6)
        c.screw('M5', 40, (x + dx, front + 6, 1216), (0, 0, -1), [beam, rib], sink=6)
    iso = c.add('Press insulation', 'Press head', box(x - 40, x + 40, Y - 40, Y + 40, 1180, 1188), 'mill', 'GPO-3')
    hot = c.add(
        'Upper hot plate',
        'Press head',
        box(x - 40, x + 40, Y - 40, Y + 40, 1164, 1180),
        'mill',
        'C45',
        cut=[rod('x', Y + s * 20, 1172, 5, x - 41, x + 41) for s in (-1, 1)],
    )
    for dx in (-33, 33):
        for dy in (-33, 33):
            c.screw('M4', 45, (x + dx, Y + dy, 1216), (0, 0, -1), [beam, iso, hot], sink=4)
    # lower side
    foot = spring_foot(c, x, d)
    iso = c.add('Lower insulation', 'base', box(x - 40, x + 40, Y - 40, Y + 40, 976, 984), 'mill', 'GPO-3')
    low = c.add(
        'Lower hot plate',
        'base',
        box(x - 40, x + 40, Y - 40, Y + 40, 984, NEST),
        'mill',
        'C45',
        cut=[rod('x', Y + s * 20, 992, 5, x - 41, x + 41) for s in (-1, 1)],
    )
    for dx in (-33, 33):
        for dy in (-33, 33):
            c.screw('M4', 30, (x + dx, Y + dy, NEST), (0, 0, -1), [low, iso, foot], sink=4.2)
    for g, zz, h in (('Press head', 1172, hot), ('base', 992, low)):
        for s in (-1, 1):
            q = c.buy('Heater', g, rod('x', Y + s * 20, zz, 4.95, x - 30, x + 30), 'heater cartridge')
            c.hold(q, h, 'in its bore of 10 H7, a drop of heat paste')
            y0, y1 = sorted((Y + s * 25, Y + s * 37))
            t = c.buy('Heater screw', g, rod('y', x, zz, 2, y0, y1), 'set screw M4x12')
            c.names[h]['cut'].append(rod('y', x, zz, 2, *sorted((Y + s * 22, Y + s * 41))))
            c.hold(t, h, 'thread M4, turned in by hand until it touches, the heater grows when it is hot')
    lc = c.buy('Press thermocouple', 'base', rod('x', Y, 992, 1.5, x + 20, x + 60), 'thermocouple')
    c.names[low]['cut'].append(rod('x', Y, 992, 1.6, x + 20, x + 41))
    c.hold(lc, low, '20 mm deep in its bore of 3.2, silicone for 250 °C')


def spring_foot(c, x, d):
    """Pedestal on four stacks of disc springs, and the switch that says that the press force is reached.

    No drive of the cell can tell the force of the press, so the springs give it: 20 x 10.2 x 0.8 DIN 2093, by the sums of Almen and Laszlo 600 N at
    0.31 mm. Eight in a row are pressed together by 2.5 mm and give 2.4 kN together, 2.6 kN after 0.28 mm more and 3.0 kN after 0.8 mm.
    There the pedestal lies on the deck, with 75 % of the way of each spring used, which is the most that they stand for long.
    """
    air, web, hard, long = (
        0.8,
        3.0,
        2.0,
        8.3,
    )  # gap, deck left above the screw heads, thickness of a washer, height of a stack
    top = DECK + 2 * hard + long  # end of the bores in the pedestal
    foot = c.add(
        'Press pedestal',
        'base',
        box(x - 40, x + 40, Y - 40, Y + 40, DECK + air, 976),
        'mill',
        AL,
        note='stands on springs with 0.8 mm of air above the deck. All four bores alike within 0.02. Put it together upside down: washers, springs and sleeves into the bores, the deck on top, then the four screws',
    )
    for dx in (-26, 26):
        for dy in (-26, 26):
            a, b = x + dx, Y + dy
            c.names[d]['cut'] += [rod('z', a, b, 5.15, FLOOR - 1, DECK + 1), rod('z', a, b, 9.5, FLOOR - 1, DECK - web)]
            c.names[foot]['cut'].append(rod('z', a, b, 10.5, DECK, top))
            low = c.buy('Press spring washer', 'base', rod('z', a, b, 10, DECK, DECK + hard, 5.25), 'hard washer M10')
            q = c.buy('Press spring', 'base', rod('z', a, b, 10, DECK + hard, top - hard, 5.1), 'disc springs 20x10.2x0.8, 8 pieces', note='turned about one by one, a wide rim at both ends. A thin film of grease')  # fmt: skip
            up = c.buy('Press spring washer', 'base', rod('z', a, b, 10, top - hard, top, 5.25), 'hard washer M10')
            sleeve = c.add('Press spring sleeve', 'base', rod('z', a, b, 5, DECK - web, top), 'bar', 'C45', note='all four alike within 0.02. Its length sets the force: weigh each stack at 8.3 mm, 600 N within 60, and correct with shim rings')  # fmt: skip
            wide = c.buy('Press head washer', 'base', rod('z', a, b, 9, DECK - web - 1.6, DECK - web), 'wide washer M6')
            c.hold(low, d, 'lies on it')
            c.hold(q, low, 'lies on it')
            c.hold(up, q, 'lies on it')
            c.hold(foot, up, 'the springs carry it')
            c.hold(wide, d, 'the springs pull it up against the deck. It moves down by 0.8 mm at most')
            c.screw('M6', 30, (a, b, DECK - web - 1.6), (0, 0, 1), [wide, sleeve, foot])
    flag = c.add('Press flag', 'base', [box(x + 40, x + 42, Y - 10, Y + 10, 958, 976), box(x + 42, x + 62, Y - 10, Y + 10, 974, 976)], 'sheet', 'S275', note='bent once. Its lip goes down with the pedestal')  # fmt: skip
    for dy in (-6, 6):
        c.screw('M3', 8, (x + 42, Y + dy, 965), (-1, 0, 0), [flag, foot])
    e = x + 54
    hang = c.add(
        'Press spring switch bracket',
        'base',
        [box(e + 16, e + 36, Y - 12, Y + 12, DECK, DECK + 3), box(e + 13, e + 16, Y - 12, Y + 12, DECK, 957), box(e - 9, e + 13, Y - 12, Y + 12, 954, 957)],
        'sheet',
        'EN AW-5754',
        cut=rod('z', e, Y, 4.2, 953, 958),
        note='bent twice',
    )  # fmt: skip
    for dy in (-7, 7):
        c.screw('M4', 10, (e + 26, Y + dy, DECK + 3), (0, 0, -1), [hang, d])
    eye = near_switch(
        c,
        'Press spring switch',
        'base',
        e,
        Y,
        971.7,
        -1,
        954,
        957,
        'lay strips of 0.55 mm under the pedestal and press it down on them: then its lamp must just light',
    )
    c.hold(eye, hang, 'stands in Ø8.4 in the sheet, its own two nuts, 13 across flats, hold it there')
    return foot


def near_switch(c, name, group, x, y, face, way, low, high, note):
    """Switch that sees steel without contact, upright in a sheet. Sizes of the maker: M8x1, 30 long, nuts 13 across flats and 3.5 thick.
    face: where it looks from. way: from the face to its cable. low, high: both sides of the sheet that holds it."""
    body = rod('z', x, y, 4, *sorted((face, face + way * 30)))
    nuts = [rod('z', x, y, 7.5, low - 3.5, low), rod('z', x, y, 7.5, high, high + 3.5)]
    return c.add(
        name,
        group,
        [body, *nuts],
        'buy',
        'inductive sensor M8',
        kg=0.02,
        note=f'PR08-2DP, its price stands with the wiring. {note[0].upper()}{note[1:]}',
    )


CARRIERS = [4898.0, 4938.0, 4978.0, 5018.0]
RACK_Y = 535.0
STRIP = (5080.0, 529.0, 985.0)  # low nest where the plugs go into the bores and come out again
COOLER = (4995.0, 633.0, 966.0)  # here a stator from the oven gets cold on a block, before the grinding table needs it. The open fingers at the strip nest pass it by 11 mm


def coat(c):
    """Hot stacks are dipped in floating epoxy powder and then cured."""
    x, o = AT['coat'], AT['oven']
    holes = [rod('z', a, RACK_Y, 19, FLOOR - 1, 950) for a in CARRIERS]
    d = deck(c, 'Coat', x - 58, o + 62, y1=585)
    c.names[d]['cut'] += holes
    pot = c.add('Powder pot', 'base', [rod('z', x, Y, 55, DECK, 1020, 52), rod('z', x, Y, 55, DECK, 940, 44)], 'mill', AL, note='one piece. Thread G1/8 for the air through the thick ring at its foot, silicone under it')  # fmt: skip
    for a in (90, 210, 330):
        dx, dy = 49.5 * math.cos(math.radians(a)), 49.5 * math.sin(math.radians(a))
        c.screw('M4', 16, (x + dx, Y + dy, FLOOR), (0, 0, 1), [d, pot], sink=4)
    por = c.buy('Porous plate', 'base', rod('z', x, Y, 51.8, 940, 945), 'porous plate')
    c.hold(por, pot, 'lies on a step, sealed')
    pow_ = c.buy(
        'Powder',
        'powder',
        rod('z', x, Y, 51.8, 945, 1003),
        'powder',
        note='floats while air flows, a stack may enter it',
    )
    c.hold(pow_, por, 'lies on it')
    rim = c.add(
        'Powder rim', 'base', rod('z', x, Y, 57.9, 1002, 1018, 55.1), 'print', 'PETG', note='sucks the dust away'
    )
    c.hold(rim, pot, 'slides on it with 0.1 mm of play, a drop of silicone for 250 °C holds it')
    tabs = [box(o + dx - 6, o + dx + 6, *sorted((Y + s * 55.3, Y + s * 67)), DECK, 928.5) for dx, s in ((-25, -1), (25, -1), (25, 1))]  # fmt: skip
    oven = c.add('Oven wall', 'base', [rod('z', o, Y, 60, DECK, 1020, 58.5), *tabs], 'sheet', 'S275', cut=rod('z', o, Y, 58.4, 926, 929), note='three tabs folded out at its foot')  # fmt: skip
    for dx, s in ((-25, -1), (25, -1), (25, 1)):
        c.screw('M3', 8, (o + dx, Y + s * 63, 928.5), (0, 0, -1), [oven, d])
    wool = c.buy('Oven wool', 'base', [rod('z', o, Y, 58.3, DECK, 1020, 45), rod('z', o, Y, 45, DECK, 935)], 'ceramic fibre insulation')  # fmt: skip
    c.hold(wool, oven, 'pressed in')
    liner = c.add('Oven liner', 'base', rod('z', o, Y, 44.8, 935, 1020, 43.6), 'sheet', 'S275')
    c.hold(liner, wool, 'stands in the wool')
    foot = c.add('Oven floor', 'base', rod('z', o, Y, 43.4, 935, 941), 'mill', 'S275', note='the heaters stand in it')
    c.hold(foot, wool, 'lies on it, inside the liner')
    for a in (0, 90, 180, 270):
        q = c.buy(
            'Heater',
            'base',
            rod(
                'z',
                o + 41 * math.cos(math.radians(a)) * 0.92,
                Y + 41 * math.sin(math.radians(a)) * 0.92,
                4.95,
                936,
                996,
            ),
            'heater cartridge',
        )
        c.names[foot]['cut'].append(
            ('rod', *c.names[q]['shapes'][0][1:3], 936, *c.names[q]['shapes'][0][4:6], 942, 5.05, 0)
        )
        c.hold(q, foot, 'stands 5 mm deep in it, in a bore of 10.1')
    q = c.buy('Oven thermocouple', 'base', rod('z', o + 38.3, Y + 15.9, 1.5, 936, 1000), 'thermocouple')
    c.names[foot]['cut'].append(rod('z', o + 38.3, Y + 15.9, 1.6, 936, 942))
    c.hold(q, foot, 'stands 5 mm deep in it, in a bore of 3.2')
    # carriers: plugs that keep the bore free of powder, with a handle that stays above the pot
    ledges = [box(x - 55, 5030, y0, y1, DECK, 989) for y0, y1 in ((489.5, 497.5), (572.5, 580.5))]
    notches = [rod('y', a, 989, 2.1, 488, 582) for a in CARRIERS]
    rack = c.add('Carrier rack', 'base', [box(x - 55, 5030, 497.5, 572.5, DECK, 939), *ledges], 'mill', AL, cut=[*holes, *notches], note='each carrier hangs with its cross rod in two notches. It comes hot from the oven')  # fmt: skip
    for dx in (4918.0, 4998.0):  # from above, so that the thread lies in the deck and not in plastic
        for y in (517, 553):
            c.screw('M4', 16, (dx, y, 939), (0, 0, -1), [rack, d], sink=4)
    nest = c.add(
        'Strip nest',
        'base',
        box(STRIP[0] - 32, STRIP[0] + 32, STRIP[1] - 31, STRIP[1] + 31, DECK, STRIP[2]),
        'mill',
        'C45',
        note='magnets hold a stack while its plug goes in or out',
    )
    c.names[nest]['cut'].append(rod('z', STRIP[0], STRIP[1], 19, DECK + 10, STRIP[2] + 1))
    for sx in (-26, 26):
        c.screw('M4', 16, (STRIP[0] + sx, STRIP[1], FLOOR), (0, 0, 1), [d, nest], sink=4)
    for i, a in enumerate(CARRIERS, 1):
        k = c.add(
            'Carrier',
            f'carrier {i}',
            [
                rod('z', a, RACK_Y, 8, 917, 991),
                rod('z', a, RACK_Y, 14, 991, 1017),
                rod('y', a, 989, 2, RACK_Y - 46, RACK_Y + 46),
            ],
            'bar',
            AL,  # rubber slides on PTFE, and the fingers hold a stack of 0.72 kg by this head
            note='one for each bore. Head knurled. Spray the lower 60 mm with PTFE, again as soon as powder sticks to it',
        )
        c.hold(k, rack, 'its cross rod lies in two notches of 4.2 mm')


def grind(c):
    """Grinds the bore of the stators and the outside of the rotors."""
    x = AT['grind']
    d = deck(c, 'Grind', x - 95, x + 95)
    _, car = tower(c, 'Grind', x, 240, 'M42B', 190, 'moves the wheel along the bore')
    turntable(c, 'Grind', x, 'turns the work piece while it is ground')
    tool, front = sideways(c, 'Grind', x, 293, 1180, 0, 40, car, BESIDE, note='feeds the wheel')
    arm = c.add('Spindle back', 'Grind tool', box(x - 24, x + 24, front, front + 10, 1134, 1300), 'mill', AL)
    for dx in (-17, 17):
        for dz in (-34, 34):
            c.screw('M4', 16, (x + dx, front + 10, 1180 + dz), (0, -1, 0), [arm, tool], sink=4)
    top = c.add(
        'Spindle plate',
        'Grind tool',
        box(x - 24, x + 24, front + 10, Y + 22, 1288, 1300),
        'mill',
        AL,
        # below: room for the rim of a motor with a frame of 42 mm, and its four holes. The first cell starts with a bought one
        cut=[
            rod('z', x, Y, 9, 1287, 1301),
            rod('z', x, 378, 6, 1287, 1301),
            rod('z', x, 378, 11.5, 1287, 1290.5),
            *(
                rod('z', x + a, 378 + b, r, z, 1301)
                for a in (-15.5, 15.5)
                for b in (-15.5, 15.5)
                for r, z in ((1.7, 1287), (3.2, 1296))
            ),
        ],
        note='two motors fit under it: our M36 with two screws M3 x 12 (24 mm apart), and a bought one with a frame of 42 mm with four (31 mm apart) and a rim of 22 mm. Neither is centred: push the motor until the belt is tight, then turn its screws',
    )
    for dx in (-8, 8):  # between the holes of the larger motor
        c.screw('M4', 25, (x + dx, front, 1294), (0, 1, 0), [arm, top], sink=2)
    # both bearings lean on the ring between them
    seats = [rod('z', x, Y, 11, 1243, 1253), rod('z', x, Y, 11, 1278, 1289)]
    hou = c.add('Spindle housing', 'Grind tool', rod('z', x, Y, 17, 1244, 1288, 9.5), 'mill', AL, cut=seats)
    for dx in (-14, 14):
        c.screw('M3', 20, (x + dx, Y, 1300), (0, 0, -1), [top, hou], sink=3)
    for z in (1246, 1278):
        b = c.buy('Spindle bearing', 'Grind tool', rod('z', x, Y, 10.95, z, z + 7, 4.05), 'bearing 608')
        c.hold(b, hou, 'pressed in')
    # its collar lifts the lower bearing and the nut on top presses the upper one down, both against the ring between them
    q = c.add('Quill', 'Grind wheel', [rod('z', x, Y, 4, 1190, 1244.2), rod('z', x, Y, 5.5, 1244.2, 1246), rod('z', x, Y, 4, 1246, 1315)], 'turn', 'C45',
              note='turned and ground, thread M8 x 1 on the upper 5 mm')  # fmt: skip
    c.hold(q, 'Spindle bearing', 'its collar presses on the inner ring from below')
    c.sleeve(
        'Quill sleeve',
        'Grind wheel',
        'z',
        (x, Y),
        4.05,
        5.6,
        1285,
        1303,
        q,
        'pushed on it, the nut on top presses it on the bearing',
    )
    n = c.buy('Quill nut', 'Grind wheel', rod('z', x, Y, 7, 1310, 1314, 4), 'nut M8 x 1 thin')
    c.hold(n, q, 'its thread, turned until the bearings have no play, 0.3 Nm, with thread lock of low strength')
    w = c.buy('Grinding wheel', 'Grind wheel', rod('z', x, Y, 8, 1177, 1190), 'grinding wheels CBN')
    c.hold(w, q, 'soldered')
    m = c.motor('Spindle motor', 'Grind tool', 'M36', 'z', (x, 378), 1288, 1)
    for dx in (-12, 12):
        c.screw('M3', 12, (x + dx, 378, 1300), (0, 0, -1), [top, m], sink=4)
    b = c.buy('Spindle belt', 'Grind tool', [box(x - 17, x + 17, 361, 395, 1303, 1310), box(x - 7, x + 7, 395, Y + 7, 1303, 1310)], 'belt drive set GT2',
              cut=[rod('z', x, Y, 4.05, 1302, 1311), rod('z', x, 378, 2.55, 1302, 1311)])  # fmt: skip
    c.hold(b, m, 'pulley clamped on the shaft')
    c.axis(
        'Grind spindle',
        'Grind wheel',
        'Grind tool',
        'turn',
        (0, 0, 1),
        (x, Y, 0),
        -1e9,
        1e9,
        0,
        'M36',
        1080,
        'belt 3 to 1 up',
        speed=144000,
        accel=1e5,
    )
    hood = c.add(
        'Grind hood',
        'base',
        box(x + 52, x + 60, Y - 40, Y + 40, 1000, 1060),
        'print',
        'PETG',
        note='sucks the dust away',
    )
    leg = c.add('Grind hood leg', 'base', [box(x + 52, x + 60, Y - 20, Y + 20, DECK, 1000), box(x + 60, x + 66, Y - 20, Y + 20, 975, 1025)], 'mill', AL)  # fmt: skip
    c.screw('M4', 25, (x + 56, Y, FLOOR), (0, 0, 1), [d, leg], sink=4)
    for y in (Y - 12, Y + 12):
        c.screw('M3', 12, (x + 52, y, 1012), (1, 0, 0), [hood, leg], sink=2)


def wind(c):
    """Lays the wire round the teeth with a hollow needle."""
    x = AT['wind']
    d = deck(c, 'Wind', x - 95, x + 95)
    _, car = tower(c, 'Wind', x, 240, 'M42B', 190, 'lifts the needle through the slots')
    turntable(c, 'Wind', x, 'turns the stator from slot to slot')
    tool, front = sideways(
        c, 'Wind', x, 293, 1180, 0, 40, car, BESIDE, note='moves the needle from the bore into the slot'
    )
    arm = c.add('Needle back', 'Wind tool', box(x - 24, x + 24, front, front + 10, 1134, 1270), 'mill', AL)
    for dx in (-17, 17):
        for dz in (-34, 34):
            c.screw('M4', 16, (x + dx, front + 10, 1180 + dz), (0, -1, 0), [arm, tool], sink=4)
    top = c.add(
        'Needle arm',
        'Wind tool',
        [box(x - 12, x + 12, front + 10, Y + 12, 1252, 1264), box(x - 18, x - 12, Y - 13, Y + 10, 1252, 1264)],
        'mill',
        AL,
        cut=[rod('z', x - 11.35, Y - 1.3, 2, 1251, 1265)],
        note='the wire comes down through the hole of 4 without touching it, along the back of the bar and into the needle',
    )
    for dx in (-6, 6):
        c.screw('M4', 25, (x + dx, front, 1258), (0, 1, 0), [arm, top], sink=2)
    bar = c.add('Needle bar', 'Wind tool', box(x - 8, x - 3, Y - 6, Y + 6, 1180, 1252), 'mill', 'C45')
    c.screw('M3', 20, (x - 5.5, Y, 1264), (0, 0, -1), [top, bar], sink=2)
    n = c.buy(
        'Needle',
        'Wind tool',
        [rod('x', Y, 1182, 0.65, x - 3, x + 8, 0.42), box(x - 3, x + 7, Y - 0.65, Y + 0.65, 1182.6, 1186)],
        'needle set',
        note='drawn for the M42. Each motor has its own needle',
    )
    c.hold(n, bar, 'soldered, wire runs through the bar')
    rise = c.add(
        'Wind riser',
        'Wind table',
        rod('z', x, Y, 44, NEST, WIND, 26),
        'mill',
        AL,
        note='holds the stator by its outer edge, so that the needle can pass below it. A person changes it with the size of the motor',
    )
    for s in (-1, 1):
        q = c.buy('Wind riser pin', 'Wind table', rod('z', x + s * 35, Y, 2, 993, 1005), 'dowel pin 4x12')
        c.names['Wind disc']['cut'].append(rod('z', x + s * 35, Y, 2, 993, 1001))
        c.names[rise]['cut'].append(rod('z', x + s * 35, Y, 2.05, 999, 1006))
        c.hold(q, 'Wind disc', 'pressed in, 7 mm deep')
        q = c.buy('Wind riser magnet', 'Wind table', rod('z', x, Y + s * 35, 6, NEST, 1005), 'magnet 12x5')
        c.names[rise]['cut'].append(rod('z', x, Y + s * 35, 6.1, 999, 1005))
        c.hold(q, rise, 'epoxy, 0.1 mm below its face')
    c.hold(rise, 'Wind disc', 'on two pins Ø4, held down by two magnets 12 x 5')
    # wire: spool in the column, brake and guide pulleys
    for i, z in enumerate((975, 1062)):
        s = c.buy('Wire spool', 'base', rod('z', x, 172, 40, z, z + 80, 8.2), 'wire spool')
        c.hold(s, 'Spool pin', 'stands on a felt disc')
    pin = c.add('Spool pin', 'base', rod('z', x, 172, 8, DECK, 1150), 'bar', 'C45')
    c.screw('M5', 25, (x, 172, FLOOR), (0, 0, 1), [d, pin], sink=5)
    for z in (972, 1059):
        f = c.buy('Spool felt', 'base', rod('z', x, 172, 20, z, z + 3, 8.05), 'felt disc 40x3')
        c.hold(f, pin, 'clamp ring under it')
    g = c.buy('Wire guide', 'Wind tool', rod('x', Y - 8, 1290, 8, x - 14, x - 8), 'wire guide pulley')
    stem = c.add(
        'Wire guide post',
        'Wind tool',
        [box(x - 8, x - 2, Y - 27, Y - 3.5, 1264, 1296), box(x - 17, x - 8, Y - 27, Y - 23, 1264, 1302)],
        'mill',
        AL,
        cut=rod('y', x - 11, 1296.5, 2.55, Y - 28, Y - 22),
    )
    for y in (Y - 22.5, Y - 14):
        c.screw('M3', 20, (x - 5, y, 1252), (0, 0, 1), [top, stem])
    c.screw('M3', 12, (x - 14, Y - 8, 1290), (1, 0, 0), [g, stem])
    c.hold(g, stem, 'turns on the shank of its M3, which has thread lock')
    c.hold(eye(c, 'Wind tool', 'y', x - 11, 1296.5, Y - 27, 1), stem, 'glued into its hole')
    wire_way(c, x)
    wire_cutter(c, d, x)


def eye(c, group, axis, a, b, face, way):
    """Ceramic ring for the wire, glued into a hole of 5.1. face: here lies its flange, way: from there into the hole."""
    lie = lambda s, e: sorted((face + way * s, face + way * e))  # noqa: E731
    return c.buy(
        'Wire eye',
        group,
        [rod(axis, a, b, 3.5, *lie(-1.6, 0), 1), rod(axis, a, b, 2.5, *lie(-1.6, 2), 1)],
        'ceramic wire eye',
    )


CUT_AT = 1127.0  # z of the plane in which the wire is cut, above the palm of the hand and below the needle
CUT_ARMS = (10.0, 100 / 3)  # mm from the pivot to the thickest wire and to the rod: 10 to 3


def wire_cutter(c, d, x):
    """Cuts the end of the wire, and holds the end that comes from the needle until the first tooth of the next stator is wound.

    The needle goes out over the edge of the stator and down until it stands 5 mm above the cut. The wire goes up to it through the open jaw. A copper wire of 0.8 mm needs 100 N,
    and the small actuator gives 41. So it pushes the long end of a lever, like the one of the lift. The rod goes 25 mm, the lever turns by 37 degrees and its edge passes the edge of the fixed blade by 2 mm.
    Then the wire above the cut lies between lever and pad. The screw of the actuator holds it there without current.
    """
    px, z = x + 56, CUT_AT
    rx = px + CUT_ARMS[1]
    bar = lambda x0, x1, v0, v1, z0, z1: box(x0, x1, Y + v0, Y + v1, z0, z1)
    post = c.add('Cutter post', 'base', [bar(x + 68, x + 81.5, 2, 38, DECK, z - 4), bar(x + 68, x + 97, 22, 55, z - 18, z - 5.7)], 'mill', AL)  # fmt: skip
    for v in (10, 30):
        c.screw('M5', 25, (x + 75, Y + v, FLOOR), (0, 0, 1), [d, post], sink=5)
    blade = c.add('Cutter blade', 'base', [bar(x + 39, x + 68, 1.5, 22, z - 4, z), bar(x + 68, x + 81.5, 1.5, 28, z - 4, z), bar(x + 50.5, x + 62, -6, 6, z - 6, z), bar(x + 39, x + 50, 10, 14, z, z + 3.5)], 'mill', 'C45',
                  cut=rod('z', px, Y, 4.4, z - 0.3, z + 0.1, 2.6),
                  note='the edge on the side of the lever is hardened to 58 HRC over 12 mm from its free end, then ground. The ring of 0.3 round the pivot lets the outer ring of the bearing go free')  # fmt: skip
    for v in (12, 22):  # their heads stand 1.5 mm beside the lever
        c.screw('M4', 16, (x + 75, Y + v, z), (0, 0, -1), [blade, post])
    lever = c.add('Cutter lever', 'base', [bar(px - 6, px + 8, -10, 7, z, z + 3.6), bar(x + 38, px - 6, -10, -3, z, z + 3.6), bar(px + 8, rx + 14, -7, 7, z, z + 3.6)], 'mill', 'C45',
                  cut=[rod('z', px, Y, 4, z - 1, z + 5), *long_hole('z', z - 1, z + 5, (rx - 4.5, Y), (rx + 13, Y))],
                  note='the edge that looks to the fixed blade is hardened to 58 HRC, then ground. Its lower face slides on the blade. The bearing is pressed into Ø8 N7, with a drop of retaining compound. A roller of 8 runs in the long hole, 8.04 wide: smooth. Grease')  # fmt: skip
    b = c.buy('Lever bearing', 'base', rod('z', px, Y, 4, z, z + 4), 'bearing 693')
    c.hold(b, lever, 'pressed into the lever')
    c.screw('M3', 10, (px, Y, z + 4), (0, 0, -1), [b, blade])
    pad = c.buy('Cutter pad', 'base', [bar(x + 43.5, x + 50, 4, 10, z, z + 3.5), bar(x + 39, x + 43.5, 7, 10, z, z + 3.5)], 'rubber block NBR 11x6x3.5', note='its front is cut parallel to the closed lever')  # fmt: skip
    c.hold(pad, blade, 'glued on the blade and against its wall')
    a = c.buy('Cutter drive', 'base', bar(rx - 7.5, rx + 7.5, 20, 102, z - 5.7, z + 12.3), 'A15')
    for v in (28.5, 46.5):
        c.screw('M3', 10, (rx, Y + v, z - 18), (0, 0, 1), [post, a], sink=5.3)
    fork = c.add('Cutter rod fork', 'base', [bar(rx - 3.5, rx + 5, 11.5, 20, z - 6.3, z + 6.8), bar(rx - 5, rx + 5, -5, 11.5, z - 6.3, z - 0.25)], 'mill', 'C45',
                 cut=rod('y', rx, z + 1.8, 1.65, Y + 11, Y + 21),
                 note='M4 for the rod of the actuator, 8 deep, thread lock 222')  # fmt: skip
    c.hold(fork, a, 'turned 8 mm onto the thread M4 of its rod. Its roller runs in the slot of the lever')
    roll = c.buy('Lever roller', 'base', rod('z', rx, Y, 4, z - 0.2, z + 3.8), 'bearing 693')
    c.screw('M3', 10, (rx, Y, z + 3.8), (0, 0, -1), [roll, fork])


# The force button F1 of electronics/F1, measured from the floor that its ring stands on: cap 3.05 high, button to 4.95, a board of 2 mm whose tail of 18 x 24 mm
# lies 0.25 above the floor and carries the terminal of the three wires. It takes the place of the FX29 of TE, which comes after 36 weeks. That one has 19.7 mm across
# and is 5.45 high, so it still goes into both pockets, with a pad without a recess.
BUTTON, TALL, MOST, FLAT = 'force button F1 44 N', 4.95, 66.0, 0.02
PAD = 3.0  # mm that the hard pad stands above the button
PLUNGER = (
    57.0,
    23.5,
)  # N at which its ball gives way, and N for each mm more. The page of the maker says 57 to 104 N over 2 mm
LIP = 0.25  # mm that the arm of the torque disc may go on before it meets the lip of the seat
PAD_NOTE = 'hardened. Below a recess Ø4.25, 0.5 deep, on top a centre of 120° with Ø3.4: so the force meets the button within 0.3 mm of its middle. A pad without the recess fits the bought button'


def along(axis, at, a, b, r, inner=0):
    """A rod along x or z round a middle."""
    return rod('z', *at, r, a, b, inner) if axis == 'z' else rod('x', *at, r, a, b, inner)


def button(axis, at, floor):
    """Shapes of a force button. Its tail looks towards smaller y."""
    f = floor
    wide = lambda half, y0, y1, a, b: box(at[0] - half, at[0] + half, at[1] - y1, at[1] - y0, f + a, f + b) if axis == 'z' else box(f + a, f + b, at[0] - y1, at[0] - y0, at[1] - half, at[1] + half)  # fmt: skip
    return [along(axis, at, f, f + 3.05, 9.525), along(axis, at, f + 3.05, f + TALL, 2), wide(3, 9, 10, 0.25, 2.25), wide(9, 10, 34, 0.25, 2.25), wide(8, 11, 34, 2.25, 4.8)]  # fmt: skip


def pad_on(axis, at, floor):
    """The pad on the button: a recess goes over it by 0.5 mm."""
    a = floor + TALL
    return [along(axis, at, a - 0.5, a, 4, 2.125), along(axis, at, a, a + PAD, 4)]


def wire_way(c, x):
    """Brake, spring arm and load cell for the wire, in the gap between the towers of grinder and winder.

    The spool stands still, the wire comes off over its upper end. Two felts keep it tight in front of the wheel. It lies three turns round the wheel on the shaft of the
    brake, goes up to a pulley at the end of a leaf spring, down again to a second pulley and from there to the pulley on the head. The brake cannot take wire back when the
    needle has passed a tooth, the leaf can: the pulley goes up by as much as 14 mm. The leaf is clamped on an arm that lies on a load cell. The pulley is 47 mm from the
    hinge of the arm and the cell 67 mm, so the cell feels 1.4 N for each newton in the wire (design/Control/pull.py).
    The soft strip gives way by 1 mm for 0.45 N at the pulley. After 7.5 mm, at 3.5 N, the holder lies on the stiff strip below it: 4.7 N for a millimetre. After 17 mm, at
    48 N, a screw stops it. The thickest wire pulls with 12 N, 24 N at the pulley: 11.8 mm down, 590 MPa in the soft strip and 450 in the stiff one. With its
    rated 0.5 Nm the brake pulls with 20.6 N: 15.5 mm, 730 and 830. When its control fails it may give 0.85 Nm, 35 N. Then the holder lies on the screw, which takes the rest: 790 and
    980, below the 1,200 at which such a strip stays bent.
    One line has 372 motors with 80,000 turns of the needle, and the leaf moves twice in each. The stress goes up and down by 113 MPa at most round a middle of 383 (M36). That is
    1.6 times below what the strip bears for ever, with 1,500 MPa of strength, a rolled surface and a factor of 1.5 for its clamp, all assumed. So it lasts for ten lines too.
    All calculated, trial P14 has to show it.
    """
    r, y, low, up = (
        x - 54,
        195.0,
        1160.0,
        1264.0,
    )  # outer face of the cheek, plane of the wire, shaft of the brake, upper pulley without pull
    axle = r - 44
    cheek = 'Wind cheek'
    hollow = c.names[cheek]['cut']
    plate = c.add(
        'Wire plate',
        'base',
        box(r - 87, r, 175, 183, 1122, 1211),
        'mill',
        AL,
        cut=rod('y', axle, low, 10, 174, 184),
        note='first measure the brake that was bought: shaft, its four threads, its length. Only then make this plate and the wheel. The plate takes the heat of the brake too, at most 9 W',
    )
    for z in (1152, 1201):
        c.screw('M4', 20, (x - 42, 179, z), (-1, 0, 0), [cheek, plate], sink=4)
    brake = c.buy(
        'Wire brake',
        'base',
        [box(axle - 35, axle + 35, 130, 175, 1125, 1195), rod('y', axle, low, 3, 175, 195)],
        'wire brake',
        note='drawn from the ZKG-5YN. Assumed: shaft 6 mm thick and 20 long, four threads M4 in a square of 54. Its shaft has to lie level, or the powder runs to one side',
    )
    for dx in (-27, 27):
        for dz in (-27, 27):
            c.screw('M4', 12, (axle + dx, 183, low + dz), (0, -1, 0), [plate, brake], sink=4)
    wheel = c.add(
        'Wire wheel',
        'base',
        [
            rod('y', axle, low, 28, 185, 186),
            rod('y', axle, low, 22, 186, 198),
            rod('y', axle, low, 28, 198, 199),
            rod('y', axle, low, 8, 177, 197),
        ],
        'turn',
        AL,
        cut=[
            rod('y', axle, low, 3.02, 176, 200),
            rod('y', axle, low, 19, 193, 200, 8),
            rod('y', axle, low, 19, 184, 191, 8),
            rod('y', axle, low, 9, 197, 200),
            rod('x', 188, low, 2, axle + 3.02, axle + 9),
            rod('x', 188, low, 2.2, axle + 8, axle + 24),
        ],
        note='thin between hub and rim, so that the wire can start it quickly. The key for the set screw goes through a hole in the rim, below the rings',
    )
    c.hold(wheel, brake, 'slides on its shaft without play, one set screw M4')
    q = c.buy('Wheel screw', 'base', rod('x', 188, low, 2, axle + 3, axle + 8), 'set screw M4x5')
    c.hold(q, wheel, 'thread M4, presses on the shaft')
    for k in range(4):
        q = c.buy('Wheel ring', 'base', rod('y', axle, low, 25, 186 + 3 * k, 189 + 3 * k, 22), 'O-ring 44x3')
        c.hold(q, wheel, 'stretched over the rim into the groove, the four fill it')
    # from the spool through the cheek: 189 is the first valley between two rings, the wire leaves the wheel in the third, at 195
    hollow += [rod('x', 189, 1195, 2.55, r - 1, r + 3), rod('x', 189, 1195, 6, r + 2.5, r + 13)]
    c.hold(eye(c, 'base', 'x', 189, 1195, r, 1), cheek, 'glued into its hole')
    arm = c.add(
        'Spool eye arm',
        'base',
        [box(r + 12, r + 13.5, 162, 182, 1164, 1181.5), box(r + 12, r + 60, 162, 182, 1180, 1181.5)],
        'sheet',
        AL,
        cut=rod('z', x, 172, 2.55, 1179, 1182),
        note='take it off with its two screws when a new spool comes',
    )
    for y_ in (167, 177):
        c.screw('M3', 10, (r + 13.5, y_, 1172), (-1, 0, 0), [arm, cheek])
    c.hold(eye(c, 'base', 'z', x, 172, 1181.5, -1), arm, 'glued into its hole')
    a, b = axle + 31, low + 20
    post = c.add('Felt post', 'base', [rod('y', a, b, 3, 183, 200), rod('y', a, b, 7, 183, 187)], 'turn', AL)
    under = post
    for y0 in (187, 189):
        q = c.buy('Wire felt', 'base', rod('y', a, b, 8, y0, y0 + 2, 3.1), 'felt disc 16x2')
        c.hold(q, post, 'slides on it, the spring presses the wire between the two felts')
    disc = c.add('Felt disc', 'base', rod('y', a, b, 7, 191, 192, 3.1), 'turn', AL)
    c.hold(disc, post, 'slides on it, pressed by the spring')
    q = c.buy('Felt spring', 'base', rod('y', a, b, 4.5, 192, 200, 4.1), 'compression spring 0.3x9x12')
    c.hold(q, disc, 'stands on it, pressed from 12 to 8 mm under the cap, 0.12 N')
    cap = c.add('Felt cap', 'base', rod('y', a, b, 6, 200, 201.5), 'turn', AL)
    c.screw('M3', 25, (a, 201.5, b), (0, -1, 0), [cap, under, plate])
    # force button on the plate, arm above it. The tail of its board looks away from the wire
    seat = c.add(
        'Load cell seat',
        'base',
        [box(r - 86.5, r - 49, 171, 194, 1211, 1219), box(r - 86.5, r - 67.5, 139, 171, 1211, 1215.5)],
        'mill',
        AL,
        cut=[rod('z', r - 77, 181, 9.93, 1216, 1220), box(r - 87, r - 66.5, 138, 171.6, 1215.5, 1220), *(rod('z', r - 77 + s, 142.5, 1.6, 1210, 1216) for s in (-5, 5))],
        note=f'floor of the round pocket flat within {FLAT:g}: the ring of the force button stands on it. A cable tie through the two small holes holds the three wires',
    )  # fmt: skip
    for dx in (-61, -53):
        c.screw('M3', 16, (r + dx, 179, 1219), (0, 0, -1), [seat, plate], sink=3)
    cell = c.buy(
        'Wire load cell',
        'base',
        button('z', (r - 77, 181), 1216),
        BUTTON,
        note='calibrated on the bench N22 before it comes here. Its zero is taken without wire. Then hang 1 kg on the wire behind the second pulley: it has to show 13.7 N within 0.4',
    )
    c.hold(
        cell,
        seat,
        'stands with its ring on the floor of the pocket, a drop of silicone beside it and one under its tail',
    )
    top = 1216 + TALL + PAD
    pad = c.add('Wire pad', 'base', pad_on('z', (r - 77, 181), 1216), 'turn', 'C45', cut=rod('z', r - 77, 181, 1.7, top - 1, top + 1), note=PAD_NOTE)  # fmt: skip
    c.hold(pad, cell, 'its recess sits on the button, a thin drop of epoxy')
    foot = c.add('Wire hinge block', 'base', box(r - 9.7, r, 185, 205, 1205, 1220), 'mill', AL)
    lever = c.add(
        'Wire arm',
        'base',
        [
            box(r - 86, r - 0.5, 174, 184.5, 1226, 1236),
            box(r - 66, r - 52, 184, 190, 1226, 1236),
            box(r - 9.7, r - 0.5, 174, 205, 1223, 1236),
            box(r - 7, r - 0.5, 185, 205, 1236, 1250.7),
        ],
        'mill',
        AL,
        cut=[rod('z', r - 77, 181, 2, 1225, 1237), rod('z', r - 59, 187, 2, 1225, 1237)],
    )
    q = c.buy('Arm screw', 'base', [rod('z', r - 77, 181, 2, top, top + 11), rod('z', r - 77, 181, 0.6, top - 1, top)], 'set screw M4x12 with a cone', note='its point stands in the centre of the Wire pad. Close the arm while the silicone is wet: the point pulls the button into the middle')  # fmt: skip
    c.hold(q, lever, 'thread M4, which has thread lock, turned until the arm lies level on the load cell')
    q = c.buy('Leaf stop', 'base', rod('z', r - 59, 187, 2, 1229, 1241), 'set screw M4x12')
    c.hold(q, lever, 'thread M4, which has thread lock, 17 mm below the holder without a wire')
    strip = c.add('Wire hinge', 'base', box(r - 10.1, r - 9.7, 185, 205, 1206, 1236), 'sheet', 'spring steel', note='strip of 0.4 mm and no other. 3 mm of it bend, between block and arm')  # fmt: skip
    for z0, z1, z, long, on in ((1206, 1220, 1213, 20, [foot, cheek]), (1223, 1236, 1230, 10, [lever])):
        k = c.add('Hinge clamp', 'base', box(r - 13.1, r - 10.1, 185, 205, z0, z1), 'mill', AL)
        for y_ in (189, 201):
            c.screw('M3', long, (r - 13.1, y_, z), (1, 0, 0), [k, strip, *on])
    # the leaf: a soft strip, 12.5 mm below it a stiff one with a slot for the wire that comes down
    stiff = c.add(
        'Wire leaf stiff',
        'base',
        box(r - 52, r - 0.5, 185, 205, 1250.7, 1251.5),
        'sheet',
        'spring steel',
        cut=box(r - 53, r - 38, 191, 199, 1250, 1252),
        note='strip of 0.8 mm and no other: its stiffness counts. Polish the edges, a scratch across them breaks a spring',
    )
    space = c.add('Leaf spacer', 'base', box(r - 7, r - 0.5, 185, 205, 1251.5, up), 'mill', AL)
    leaf = c.add(
        'Wire leaf',
        'base',
        box(r - 41, r - 0.5, 187.5, 202.5, up, up + 0.4),
        'sheet',
        'spring steel',
        note='strip of 0.4 mm and no other: 0.5 mm pull twice as hard. Polish the edges, a scratch across them breaks a spring',
    )
    k = c.add('Leaf clamp', 'base', box(r - 7, r - 0.5, 185, 205, up + 0.4, up + 3.4), 'mill', AL)
    for y_ in (190.5, 199.5):
        c.screw('M3', 25, (r - 3.75, y_, up + 3.4), (0, 0, -1), [k, leaf, space, stiff, lever])
    fork = c.add(
        'Wire pulley holder',
        'base',
        [box(r - 41, r - 32, 185, 205, up - 6, up), box(r - 64, r - 41, 185, 205, up - 6, up + 6)],
        'mill',
        AL,
        cut=box(r - 65, r - 42, 191, 199, up - 7, up + 7),
    )
    k = c.add('Leaf plate', 'base', box(r - 41, r - 32, 187.5, 202.5, up + 0.4, up + 2.4), 'mill', AL)
    for y_ in (190.5, 199.5):
        c.screw('M3', 8, (r - 36.5, y_, up + 2.4), (0, 0, -1), [k, leaf, fork])
    ring = lambda axis, a, b, m: dict(shapes=[rod(axis, a, b, 14, m - 3.5, m + 3.5), rod(axis, a, b, 3, m - 4, m + 4)], cut=[rod(axis, a, b, 15, m - 1.5, m + 1.5, 12), *([rod(axis, a, b, 1.52, m - 5, m + 5)] if axis == 'y' else [])])  # noqa: E731  # fmt: skip
    q = c.buy('Wire pulley', 'base', item='wire pulley', **ring('y', r - 57, up, y))
    pin = c.buy('Wire pulley pin', 'base', rod('y', r - 57, up, 1.5, 185.5, 204.5), 'dowel pin 3x20')
    c.names[fork]['cut'].append(rod('y', r - 57, up, 1.5, 184, 206))
    c.hold(pin, fork, 'pressed into both cheeks, Ø3 N7/m6')
    c.hold(q, fork, 'its ball bearing turns on the pin with a little play, Ø3 G7/m6')
    lug = c.add(
        'Wire pulley post',
        'base',
        [
            box(r - 41, r - 16.5, 183, 191, 1199, 1211),
            box(r - 41, r - 33, 183, 227, 1199, 1211),
            box(r - 41, r - 33, 199, 215, 1211, 1224),
            box(r - 50, r - 41, 223, 227, 1199, 1211),
        ],
        'mill',
        AL,
        cut=rod('y', r - 45, 1205, 2.55, 222, 228),
    )
    for dx in (-29, -21):
        c.screw('M4', 16, (r + dx, 191, 1205), (0, -1, 0), [lug, plate])
    q = c.buy('Wire pulley', 'base', item='wire pulley', **ring('x', 207, 1217, r - 45))
    c.screw('M3', 16, (r - 49, 207, 1217), (1, 0, 0), [q, lug])
    c.hold(q, lug, 'turns on the shank of its M3, which has thread lock')
    c.hold(eye(c, 'base', 'y', r - 45, 1205, 227, -1), lug, 'glued into its hole')


def join(c):
    """Puts rotors and motors together: press pin, screwdriver and glue on one head."""
    x = AT['join']
    d = deck(c, 'Join', x - 100, x + 100)
    _, car = tower(c, 'Join', x, 240, 'M42B', 190, 'presses with 0.5 kN', lead=2.0, speed=50, accel=300)
    turntable(c, 'Join', x, 'turns the motor from screw to screw and sets the half tooth between the rotor halves')
    tool, front = sideways(
        c,
        'Join',
        x,
        293,
        1180,
        -20,
        64,
        car,
        ((-47.5, 26, 'M4'), (10, 20, 'M5'), (44, 20, 'M5')),
        carriage=40.0,
        note='brings pin, driver or glue over the middle',
    )
    xm = x - 20
    arm = c.add('Joiner back', 'Join tool', box(xm - 20, xm + 20, front, front + 10, 1134, 1262), 'mill', AL)
    for dx in (-14, 14):
        for dz in (-34, 34):
            c.screw('M4', 16, (xm + dx, front + 10, 1180 + dz), (0, -1, 0), [arm, tool], sink=4)
    # tools in the drawn place, where the driver works 24 mm beside the middle: pin at -24, driver at +21, glue at -64
    a, b, g = x - 24, x + 21, x - 64
    top = c.add(
        'Joiner plate',
        'Join tool',
        box(g - 20, b + 23, front + 10, Y + 23, 1250, 1262),
        'mill',
        AL,
        cut=[
            rod('z', b, Y, 6, 1249, 1263),
            rod('z', g, Y, 8.1, 1249, 1263),
            box(g - 21, g, Y - 1, Y + 1, 1249, 1263),
            rod('z', a, Y, 6, 1249, 1263),
        ],
    )
    for dx in (-12, 12):
        c.screw('M4', 25, (xm + dx, front, 1256), (0, 1, 0), [arm, top], sink=2)
    spring_pin(c, a, top)
    gear = c.buy('Driver gearbox', 'Join tool', rod('z', b, Y, 20.5, 1262, 1300), 'planetary gearbox 10:1')
    for dx in (-13, 13):
        c.screw('M3', 16, (b + dx, Y, 1250), (0, 0, 1), [top, gear])
    m = c.motor('Driver motor', 'Join tool', 'M42', 'z', (b, Y), 1300, -1, shaft=0)
    c.hold(m, gear, 'four M3 of the gearbox')
    bit = c.buy('Driver bit', 'Driver bit', rod('z', b, Y, 4, 1205, 1262), 'bit')
    c.hold(bit, gear, 'magnetic holder on the shaft')
    c.axis(
        'Join driver',
        'Driver bit',
        'Join tool',
        'turn',
        (0, 0, 1),
        (b, Y, 0),
        -1e9,
        1e9,
        0,
        'M42',
        36,
        'screws up to M4 with 2 Nm',
        gear=10,
        eff=0.85,
        speed=360,
        accel=5000,
    )
    s = c.buy('Glue syringe', 'Join tool', rod('z', g, Y, 8, 1210, 1300), 'syringe 10 ml')
    c.screw('M3', 30, (g - 14, Y + 23, 1256), (0, -1, 0), [top], sink=5)  # closes the slit
    c.hold(s, top, 'clamped in its bore')
    force_block(c, d)


BLOCK = (AT['join'], 528.0, 967.0)  # here the force block stands on its post
BLOCK_HALF, BLOCK_HIGH = 28.2, 35.5  # as wide as the M57, so the hand holds it like a motor


def force_block(c, d):
    """A block with springs of a known force. The hand puts it under the press and under the pin of the joining head once a month.

    The springs under the press and in the head may break or settle, and their switches do not show that. The block gives way by 2.07 mm under the 2.6 kN of the
    press and by 2.03 mm under the 513 N of the pin, by the sums of Almen and Laszlo. Under half the force it is 0.9 mm. So the height at which the switch
    comes shows the force. The same disc springs as there: four stacks carry the block, the fifth one in the middle carries only its pin.
    """
    x, y, z = BLOCK
    g, h, top = 'carrier block', BLOCK_HALF, z + BLOCK_HIGH
    post = c.add('Force block post', 'base', box(x - 27, x + 27, y - 12, y + 12, DECK, z), 'mill', AL)
    for dx in (-9, 9):
        c.screw('M5', 25, (x + dx, y, FLOOR), (0, 0, 1), [d, post], sink=5)
    foot = c.add('Force block foot', g, box(x - h, x + h, y - h, y + h, z, z + 8), 'mill', AL)
    for dx in (-22, 22):
        q = c.buy('Force block pin', 'base', rod('z', x + dx, y, 2, z - 7, z + 5), 'dowel pin 4x12')
        c.names[post]['cut'].append(rod('z', x + dx, y, 2, z - 8, z + 1))
        c.names[foot]['cut'].append(rod('z', x + dx, y, 2.15, z - 1, z + 5.5))
        c.hold(q, post, 'pressed in, 7 mm deep')
    rest, bore = (
        z + 24.9,
        z + 22.65,
    )  # the head hangs here under the washers of its screws, and the bores for the springs end here
    head = c.add(
        'Force block head',
        g,
        box(x - h, x + h, y - h, y + h, z + 11, top),
        'mill',
        AL,
        cut=[rod('z', x, y, 10.5, z + 10, z + 23.7), rod('z', x, y, 8.1, z + 23, top + 1)],
        note='3 mm of air to the foot. All five bores alike within 0.02',
    )
    for dx in (-16, 16):
        for dy in (-16, 16):
            a, b = x + dx, y + dy
            c.names[head]['cut'] += [
                rod('z', a, b, 10.5, z + 10, bore),
                rod('z', a, b, 3.7, bore - 1, top),
                rod('z', a, b, 5.5, rest, top + 1),
            ]
            low = c.buy('Force block washer', g, rod('z', a, b, 10, z + 8, z + 10, 5.25), 'hard washer M10')
            q = c.buy('Force block spring', g, rod('z', a, b, 10, z + 10, bore - 2, 5.1), 'disc springs 20x10.2x0.8, 8 pieces', note='turned about one by one, a wide rim at both ends. A thin film of grease')  # fmt: skip
            up = c.buy('Force block washer', g, rod('z', a, b, 10, bore - 2, bore, 5.25), 'hard washer M10')
            s = c.add('Force block sleeve', g, [rod('z', a, b, 5, z + 8, z + 19.2), rod('z', a, b, 3.6, z + 19.2, rest)], 'bar', 'C45', note='all four alike within 0.02. The head slides on it')  # fmt: skip
            c.hold(low, foot, 'lies on it')
            c.hold(q, low, 'lies on it')
            c.hold(up, q, 'lies on it')
            c.hold(head, up, 'the springs carry it')
            cap = c.buy('Force block cap', g, rod('z', a, b, 5, rest, rest + 1), 'hard washer M5')
            c.screw('M5', 25, (a, b, rest + 1), (0, 0, -1), [cap, s, foot])
    low = c.buy('Force block washer', g, rod('z', x, y, 10, z + 8, z + 10, 5.25), 'hard washer M10')
    q = c.buy('Force block spring', g, rod('z', x, y, 10, z + 10, z + 20.7, 5.1), 'disc springs 20x10.2x0.8, 8 pieces', note='turned about one by one, a wide rim at both ends. A thin film of grease')  # fmt: skip
    pin = c.add(
        'Force block plunger',
        g,
        [
            rod('z', x, y, 5, z + 11.5, z + 20.7),
            rod('z', x, y, 10, z + 20.7, z + 23.65),
            rod('z', x, y, 8, z + 23.65, top - 0.05),
        ],
        'bar',
        'C45',
        note='ends 0.05 to 0.1 mm below the upper face of the head',
    )
    c.hold(low, foot, 'lies on it')
    c.hold(q, low, 'lies on it')
    c.hold(pin, q, 'its spring presses it up against the head')
    c.hold(foot, post, 'stands on two pins Ø4')


def spring_pin(c, a, top):
    """Press pin on six disc springs, and the switch that says that it presses with 0.5 kN.

    The same springs as under the press: 456 N at 0.22 mm each, 513 N after 0.2 mm more of the pin. After 1.1 mm the stop ring touches the plate.
    """
    low = 1250 - 2 * 2.0 - 6.78  # upper side of the shoulder
    pin = c.add('Press pin', 'Join tool', [rod('z', a, Y, 8, 1205, low - 6), rod('z', a, Y, 12.5, low - 6, low), rod('z', a, Y, 5, low, 1262)], 'bar', 'C45',
                note='22.78 within 0.02 from the rim that carries the springs to the upper end: this sets their force. A film of grease on the stem')  # fmt: skip
    bush = c.buy('Pin bush', 'Join tool', rod('z', a, Y, 6, 1250, 1262, 5), 'plain bush 10x12x12')
    c.hold(bush, top, 'pressed in, 12 H7')
    ring = c.buy('Pin spring washer', 'Join tool', rod('z', a, Y, 10, low, low + 2, 5.25), 'hard washer M10')
    q = c.buy('Pin spring', 'Join tool', rod('z', a, Y, 10, low + 2, 1248, 5.1), 'disc springs 20x10.2x0.8, 6 pieces', note='turned about one by one, a wide rim at both ends')  # fmt: skip
    up = c.buy('Pin spring washer', 'Join tool', rod('z', a, Y, 10, 1248, 1250, 5.25), 'hard washer M10')
    stop = c.add('Pin stop ring', 'Join tool', rod('z', a, Y, 12.5, low, 1248.9, 10.5), 'bar', 'C45', note='1.1 mm of air to the plate, so the springs never go flat')  # fmt: skip
    cap = c.add(
        'Pin cap',
        'Join tool',
        rod('z', a, Y, 14, 1262, 1271),
        'bar',
        'C45',
        note='flat within 0.05, the switch looks at its rim',
    )
    c.screw('M6', 16, (a, Y, 1271), (0, 0, -1), [cap, pin], sink=6)
    c.hold(ring, pin, 'lies on its shoulder')
    c.hold(q, ring, 'lies on it')
    c.hold(up, q, 'lies on it')
    c.hold(up, top, 'the springs press it against the plate')
    c.hold(stop, pin, 'lies on its shoulder')
    c.hold(cap, top, 'the springs pull it down on the plate')
    b = Y - 9.5
    hang = c.add(
        'Join spring switch bracket',
        'Join tool',
        [box(a - 12, a + 12, 376, 397, 1262, 1265), box(a - 12, a + 12, 397, 400, 1262, 1289), box(a - 12, a + 12, 400, 429, 1286, 1289)],
        'sheet',
        'EN AW-5754',
        cut=rod('z', a, b, 4.2, 1285, 1290),
        note='bent twice',
    )  # fmt: skip
    for dx in (-7, 7):
        c.screw('M4', 10, (a + dx, 386, 1265), (0, 0, -1), [hang, top])
    eye = near_switch(
        c,
        'Join spring switch',
        'Join tool',
        a,
        b,
        1273.2,
        1,
        1286,
        1289,
        'lay strips of 0.9 mm between stop ring and plate and press the pin up against them: then its lamp must just light',
    )
    c.hold(eye, hang, 'stands in Ø8.4 in the sheet, its own two nuts, 13 across flats, hold it there')


def test(c):
    """Turns every motor against a load, sets its encoder and measures it."""
    x = AT['test']
    d = deck(c, 'Test', x - 60, x + 60)
    # its whole shaft would meet the one of an M60F
    m = c.motor('Load motor', 'base', 'M57', 'z', (x, Y), 1003.7, 1, shaft=14.3, note='Hangs on the torque disc with 0.3 mm of air under the plate. Its collar runs in the bore of the plate')  # fmt: skip
    pl = c.add(
        'Load plate',
        'base',
        box(x - 45, x + 45, Y - 45, Y + 45, 1004, 1012),
        'mill',
        AL,
        cut=rod('z', x, Y, 19.2, 1003, 1013),
    )
    for sx in (-1, 1):
        x0, x1 = sorted((x + sx * 45, x + sx * 33))
        w = c.add('Test wall', 'base', box(x0, x1, Y - 45, Y + 45, DECK, 1004), 'mill', AL)
        w2 = c.add('Test upper wall', 'base', box(x0, x1, Y - 45, Y + 45, 1012, 1042), 'mill', AL)
        for y in (Y - 36, Y + 36):
            c.screw('M5', 25, ((x0 + x1) / 2, y, FLOOR), (0, 0, 1), [d, w], sink=5)
            c.screw('M4', 16, ((x0 + x1) / 2, Y + (y - Y) / 3, 1012), (0, 0, -1), [pl, w], sink=4)
            c.screw('M4', 50, ((x0 + x1) / 2, Y + (y - Y) * 0.9, 1042), (0, 0, -1), [w2, pl, w], sink=4)
    # The torque of a motor on the nest goes through the load motor. So this one may turn by a degree, and a load button 59 mm beside its shaft stops it: 16.9 N for each Nm
    ring = c.buy('Torque ring', 'base', rod('z', x, Y, 26, 1012, 1016, 17.5), 'needle thrust ring AXK3552')
    c.hold(ring, pl, 'lies on it')
    td = c.add(
        'Torque disc',
        'base',
        [box(x - 30, x + 30, Y - 32, Y + 32, 1016, 1024), box(x + 6.4, x + 18.4, 358, 400, 1016, 1024), box(x + 6.4, x + 18.4, 358, 383, 1003, 1016)],
        'mill',
        AL,
        cut=[rod('z', x, Y, 11, 1015, 1025), rod('x', 371, 1009.5, 5, x + 5, x + 19)],
        note='carries the load motor and turns by a degree at most. Its arm presses on the load button. It feels only a load motor that is pushed with the clock, seen from above',
    )  # fmt: skip
    c.hold(td, ring, 'lies on it, the weight of the motor holds it down')
    for sx in (-23.57, 23.57):
        for sy in (-23.57, 23.57):
            c.names[pl]['cut'].append(rod('z', x + sx, Y + sy, 6, 1003, 1013))
            q = c.add('Torque sleeve', 'base', rod('z', x + sx, Y + sy, 4, 1003.7, 1016), 'bar', AL, note='all four alike within 0.02')  # fmt: skip
            c.screw('M5', 25, (x + sx, Y + sy, 1024), (0, 0, -1), [td, q, m], sink=2.5)
    # a person clamps the upper half on the shaft of the motor outside of the cell, and it drops on the two pins of the lower one. So a motor needs no key in here, and a half millimetre beside the axis does no harm
    k = c.add(
        'Load hub',
        'load',
        [rod('z', x, Y, 10, 1006.5, 1025.5), rod('z', x, Y, 15, 1025.5, HUB - 1)],
        'bar',
        AL,
        cut=[rod('z', x, Y, 4, 1005, 1021), rod('z', x, Y, 7.5, 1020, HUB)],
        note='its small bore Ø8 H7, 11.5 mm long, goes on the shaft of the load motor. The wide one leaves room for the end of a long shaft',
    )
    c.hold(k, m, 'glued on the shaft with retaining compound 638')
    c.axis(
        'Test load',
        'load',
        'base',
        'turn',
        (0, 0, 1),
        (x, Y, 0),
        -1e9,
        1e9,
        0,
        'M57',
        360,
        'brakes or drives the motor under test',
        eff=1.0,
        speed=14400,
        accel=20000,
    )
    top = c.add(
        'Test nest',
        'base',
        box(x - 45, x + 45, Y - 45, Y + 45, 1042, 1050),
        'mill',
        AL,
        cut=rod('z', x, Y, 19.5, 1041, 1051),
        note='carries the Test plate of the motor that is tested, two pins hold the plate',
    )
    for sx in (-39, 39):
        for sy in (-20, 20):
            c.screw(
                'M4', 16, (x + sx, Y + sy, 1050), (0, 0, -1), [top, f'Test upper wall{"" if sx < 0 else " 2"}'], sink=4
            )
    # an ear beside the drive on top, another one for the seat of the load button
    post = c.add('Contact post', 'base', [box(x - 12, x + 12, 270, 300, DECK, 1078), box(x - 15.5, x - 7.5, 270, 300, 1055, 1096), box(x - 18, x - 8, 270, 332, 990, 1024)], 'mill', AL)  # fmt: skip
    seat = c.add(
        'Load seat',
        'base',
        [box(x - 8, x, 302, 383.5, 997.5, 1024), box(x, x + 6.4 - LIP, 358, 383.5, 1020.5, 1024)],
        'mill',
        'C45',
        cut=[rod('x', 371, 1009.5, 9.93, x - 3, x + 1), box(x - 3.7, x + 1, 334.5, 361.6, 999.8, 1019.2)],
        note=f'floor of the round pocket flat within {FLAT:g}: the ring of the force button stands on it. Its lip stops the arm after {LIP:g} mm, before the button gets more than {PLUNGER[0] + PLUNGER[1] * LIP:.0f} N',
    )  # fmt: skip
    for y in (310, 324):
        c.screw('M5', 12, (x, y, 1010), (-1, 0, 0), [seat, post], sink=3)
    lc = c.buy(
        'Load cell',
        'base',
        button('x', (371, 1009.5), x - 3),
        BUTTON,
        note='our own button for 44 N, calibrated on the bench N22. It measures the torque of the motor on the nest. The tail of its board lies in the slot towards the post, its three wires are tied to the post',
    )
    c.hold(
        lc, seat, 'stands with its ring on the floor of the pocket, a drop of silicone beside it and one under its tail'
    )
    pad = c.add(
        'Load pad',
        'base',
        pad_on('x', (371, 1009.5), x - 3),
        'turn',
        'C45',
        cut=rod('x', 371, 1009.5, 1.7, x - 4 + TALL + PAD, x - 2 + TALL + PAD),
        note=PAD_NOTE,
    )
    c.hold(
        pad,
        lc,
        'its recess sits on the button, a thin drop of epoxy. The ball of the plunger stands in its centre and does not dent the button',
    )
    ball = c.buy(
        'Load plunger',
        'base',
        [rod('x', 371, 1009.5, 5, x + 6.4, x + 25.4), rod('x', 371, 1009.5, 1.6, x - 3.5 + TALL + PAD, x + 6.4)],
        'spring plunger M10',
        note=f'GN 615-M10-KS with the blue coating. Its ball gives way at {PLUNGER[0]:g} N, more than the button measures and less than the {MOST:g} N that it stands',
    )
    c.hold(
        ball,
        td,
        f'thread M10, turned in until the arm touches the button and a strip of {LIP:g} mm just goes between arm and lip',
    )
    c.screw('M5', 25, (x - 6, 285, FLOOR), (0, 0, 1), [d, post], sink=5)
    c.screw('M5', 25, (x + 6, 285, FLOOR), (0, 0, 1), [d, post], sink=5)
    t = c.add(
        'Leak test',
        'base',
        box(x + 12, x + 27, 272, 298, 1000, 1040),
        'buy',
        'resistors of the leak test',
        kg=0.02,
        note='a small box with two resistors and a capacitor of 10 uF over the 20 kohm, their price stands with the wiring. Its size is an assumption',
    )
    for z in (1005, 1035):
        c.screw('M3', 20, (x + 27, 285, z), (-1, 0, 0), [t, post], sink=3)
    a = c.buy('Contact drive', 'base', box(x - 7.5, x + 7.5, 270, 352, 1078, 1096), 'A15')
    for y in (277, 293):
        c.screw('M3', 8, (x - 15.5, y, 1087), (1, 0, 0), [post, a], sink=3)
    pins = [rod('y', x + dx, z, 0.9, 357, 366) for dx in (-5, 5) for z in (1081.5, 1087, 1092.5)]
    s = c.add('Contact block', 'contacts', box(x - 8, x + 8, 354, 364, 1078, 1096), 'print', 'POM-C', cut=[*pins, rod('z', x, 359, 3.05, 1077, 1082)], note='holds the six spring pins. The pocket below is a hexagon 5.5 across for the nut')  # fmt: skip
    c.hold(s, a, 'on the rod of the drive')
    q = c.buy('Spring contacts', 'contacts', pins, 'spring contacts', note='six pins')
    c.hold(q, s, 'pressed in, they stand 2 mm out of it')
    tail = c.add(
        'Contact tail',
        'contacts',
        [
            box(x - 8, x + 8, 354, 364, 1096, 1097.5),
            box(x - 8, x + 8, 354, 355.5, 1097.5, 1103),
            box(x - 8, x + 8, 316, 355.5, 1103, 1104.5),
        ],
        'sheet',
        'EN AW-5754',
        note='bent twice. Carries the cable of the contacts back over the drive, away from the motor',
    )
    n = c.buy('Contact nut', 'contacts', rod('z', x, 359, 3, 1078, 1082), 'lock nut M3')
    c.screw('M3', 20, (x, 359, 1097.5), (0, 0, -1), [tail, s, n])
    c.axis(
        'Test contacts',
        'contacts',
        'base',
        'slide',
        (0, 1, 0),
        (0, 0, 0),
        0,
        28,
        0,
        'A15',
        0.4,
        'presses on the plug of the motor',
        speed=8,
        accel=100,
        eff=0.25,
    )


COIL = 17.5  # radius of the pocket in the arm end for the wires of the hand


def runner(c):
    """Carries every part from station to station: beam, column, arm, gripper."""
    x = 4720.0  # drawn here
    BACK = 864.0  # rear face of the column. It stands behind the screws of the slide blocks
    ends = (4600.0, 5860.0)
    beam = c.add('Runner beam', 'base', box(*ends, 790, 850, FLOOR, 945), 'bar', AL)
    # between the rails, before the belt is on, and clear of the ribs of the shelf
    c.through(
        beam, 'M6', 'z', [(u, 816) for u in (4630, 4830, 5030, 5230, 5430, 5630, 5815)], FLOOR - 1, 946, (935, 946)
    )
    c.hold(beam, 'shelf', 'seven M6 into the shelf panels')
    for y in (802, 838):
        end = ends[1] - (
            28 if y < 820 else 0
        )  # the first one leaves room for a roller of the belt, its blocks end at 5792
        r = c.buy('Runner rail', 'base', box(ends[0], end, y - 6, y + 6, 945, 953), 'rail MGN12', kg=0.8)
        for u in raster(end - ends[0], 25, 125):
            c.screw('M3', 12, (ends[0] + u, y, 953), (0, 0, -1), [r, beam], sink=4.5)
    plate = c.add('Runner plate', 'runner', box(x - 62, x + 62, 772, BACK, 958, 968), 'mill', AL)
    for y in (802, 838):
        for dx in (-61.5, 16.1):
            b = c.buy(
                'Runner block',
                'runner',
                box(x + dx, x + dx + 45.4, y - 13.5, y + 13.5, 948, 958),
                'block MGN12H',
                cut=box(x + dx - 1, x + dx + 47, y - 6.3, y + 6.3, 947, 953.4),
            )
            c.hold(b, 'Runner rail' if y < 820 else 'Runner rail 2', 'runs on it')
            for k in (-10, 10):
                for d in (-10, 10):
                    c.screw('M3', 10, (x + dx + 22.7 + k, y + d, 968), (0, 0, -1), [plate, b], sink=3.4)
    c.axis(
        'Runner X',
        'runner',
        'base',
        'slide',
        (1, 0, 0),
        (0, 0, 0),
        -50,
        1010,
        round(5090 + 373.5 - x, 1),
        'M42',
        60,
        'belt GT3, pulley with 20 teeth',
        eff=0.92,
        speed=800,
        accel=1500,
    )
    # The belt runs to the plate between the slide blocks, where 9 mm are free, and back beside them. Three rollers lead it there
    mx, there, back = (
        ends[1] + 32,
        820.0,
        785.6,
    )  # the motor stands with its shaft down over the end of the beam. y of both strands
    my, roll = back + 9.55, 7.64  # radius to the middle of the belt: 20 teeth of 3 mm at the motor, 16 at the rollers
    rollers = ((ends[0] - 10, there - roll), (ends[0] - 10, back + roll), (ends[1] - 12, there - roll))
    strand = lambda x0, x1, y: box(x0, x1, y - 1.2, y + 1.2, 947.5, 956.5)  # noqa: E731
    turns = [
        box(ends[0] - 19.6, ends[0] - 17.4, back + roll, there - roll, 947.5, 956.5),
        box(mx + 8.4, mx + 10.8, my - 4, my + 4, 947.5, 956.5),
    ]
    down = [strand(ends[1] - 12, ends[1] + 1, 819), strand(ends[1], ends[1] + 11, 815), strand(ends[1] + 10, mx - 8, 810.5), strand(mx - 9, mx, 806.5)]  # fmt: skip
    teeth = [
        rod('z', u, v, r, 947, 957) for u, v, r in ((mx, my, 9.55), *((*q, roll - 0.35) for q in rollers))
    ]  # they sit in those of the wheels
    belt = c.buy('Runner belt', 'base', [strand(ends[0] - 10, ends[1] - 12, there), strand(ends[0] - 10, mx, back), *turns, *down], 'belt GT3 9 mm', cut=teeth, note='2.6 m, open. Its way down to the motor is drawn in steps')  # fmt: skip
    k = c.add('Runner belt clamp', 'runner', box(x - 14.5, x + 14.5, 813, 829, 946.5, 958), 'mill', AL, cut=box(x - 15, x + 15, there - 1.3, there + 1.3, 946, 957), note='its slot has the teeth of the belt on one side, HTD 3M: every 3 mm, 1.2 mm deep, printed or milled with a cutter of 1.5 mm. Both ends of the belt are pushed into it from below, 14 mm each, and the beam 1.5 mm under it keeps them there')  # fmt: skip
    for u, v in ((-8, 815.8), (8, 825.2)):
        c.screw('M3', 16, (x + u, v, 968), (0, 0, -1), [plate, k], sink=3.4)
    c.hold(
        belt,
        k,
        'both ends in its toothed slot. Lay it round the three rollers and the pulley first, then pull it tight at the plate of the motor',
    )
    # the belt passes the upright part of this plate in two slots
    slots = [box(ends[1] - 1, ends[1] + 11, a, b, 946, 960) for a, b in ((back - 4, back + 4), (808.5, 821.5))]
    em = c.add('Runner motor plate', 'base', [box(ends[1], ends[1] + 10, 776, 850, FLOOR, 968), box(ends[1], mx + 22, my - 22, 838, 960, 968)], 'mill', AL, cut=[rod('z', mx, my, 11.1, 959, 969), *slots], note='one piece. Its four holes for the motor are 5.4 mm long and the one for its collar 24.2 mm, to pull the belt tight: 40 N, then a weight of 200 g in the middle of the strand of 1.2 m moves it by 15 mm')  # fmt: skip
    for y in (797, 843):
        c.screw('M5', 25, (ends[1] + 10, y, 930), (-1, 0, 0), [em, beam], sink=5)
    mm = c.motor('Runner motor', 'base', 'M42', 'z', (mx, my), 968, -1, shaft=22)
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            c.screw('M3', 10, (mx + sx, my + sy, 960), (0, 0, 1), [em, mm], sink=2)
    q = c.buy('Runner pulley', 'base', rod('z', mx, my, 9.5, 946, 958, 2.5), 'pulley', note='20 teeth')
    c.hold(q, mm, 'clamped on the shaft')
    ip = c.add('Runner idler plate', 'base', box(ends[0] - 20, ends[0], 782, 832, FLOOR, 945), 'mill', AL)
    for y in (797, 825):
        c.screw('M5', 40, (ends[0] - 20, y, 925), (1, 0, 0), [ip, beam], sink=5)
    for i, (u, v) in enumerate(rollers):
        q = c.buy(
            'Runner roller',
            'base',
            [rod('z', u, v, roll - 0.4, 946, 958), rod('z', u, v, 4, 945, 946)],
            'belt roller 3M',
        )
        c.screw('M5', 25, (u, v, 958), (0, 0, -1), [q, beam if i == 2 else ip])
        c.hold(
            q, beam if i == 2 else ip, 'turns on its ball bearings, the M5 in its bore has thread lock of low strength'
        )
    # column
    p = Place((x, BACK, TOP), '-z', '+x', '-y')
    base, car = c.stage('Runner Z', 'runner', 'runner lift', p, 'M42B', 150, brake=True, note='lifts the arm')
    for dx in (-45, 0, 45):
        c.screw('M4', 25, (x + dx, BACK - 6, 958), (0, 0, 1), [plate, base], sink=4)
    for s in (-1, 1):
        x0, x1 = sorted((x + s * 54, x + s * 62))
        g = c.add('Runner gusset', 'runner', box(x0, x1, 780, BACK, 968, 1060), 'mill', AL)
        for y in (820, BACK - 10):  # beside the slide blocks
            c.screw('M3', 20, ((x0 + x1) / 2, y, 958), (0, 0, 1), [plate, g], sink=3)
        for z in (1000, 1025, 1050):
            c.screw('M4', 12, (x + s * 62, BACK - 6, z), (-s, 0, 0), [g, base], sink=4)
    # shoulder
    a0 = 1211.0  # lower side of the arm at the top
    f = BACK - 53  # front of the carriage
    bk = c.add('Shoulder back', 'runner lift', box(x - 46, x + 46, f - 10, f, 1136, 1263), 'mill', AL, cut=rod('z', x, PIVOT, 35.6, 1240, 1253))  # fmt: skip
    top = 1355 - 81.2 - 48
    for dx in (-38, 38):
        for z in (top - 23, top - 69):
            c.screw('M5', 12, (x + dx, f - 10, z), (0, 1, 0), [bk, car], sink=5)
    sh = c.add(
        'Shoulder plate',
        'runner lift',
        box(x - 37, x + 37, PIVOT - 37, f - 10, 1253, 1263),
        'mill',
        AL,
        cut=[rod('z', x, PIVOT, 9, 1252, 1264), rod('z', x, PIVOT, 11.1, 1260, 1264)],
    )
    for dx in (-22, 22):
        c.screw('M4', 25, (x + dx, f, 1258), (0, -1, 0), [bk, sh], sink=4)
    ring = c.buy('Shoulder bearing', 'runner lift', rod('z', x, PIVOT, 35, 1241, 1253, 10), 'crossed roller ring RU42')
    # holes of the maker: six of 3.4 on a circle of 57 mm in the outer ring, six M3 on 28 mm in the inner one
    for a in range(0, 360, 60):
        dx, dy = 28.5 * math.cos(math.radians(a)), 28.5 * math.sin(math.radians(a))
        c.screw('M3', 16, (x + dx, PIVOT + dy, 1241), (0, 0, 1), [ring, sh], sink=3.3)
    gb = c.buy(
        'Shoulder gearbox',
        'runner lift',
        [rod('z', x, PIVOT, 21, 1263, 1301), rod('z', x, PIVOT, 4, 1238, 1263)],
        'planetary gearbox 10:1',
        note='its shaft of 8 x 25 is an assumption',
    )
    for dy in (-14, 14):
        c.screw('M3', 12, (x, PIVOT + dy * 1.0, 1253), (0, 0, 1), [sh, gb], sink=3)  # the ring lies over the heads
    m = c.motor('Shoulder motor', 'runner lift', 'M42', 'z', (x, PIVOT), 1301, -1, shaft=0)
    c.hold(m, gb, 'four M3 of the gearbox')
    # arm, drawn along +x
    tip = x + ARM
    arm = c.add(
        'Arm',
        'arm',
        [
            box(x, tip - 24, PIVOT - 15, PIVOT + 15, a0, a0 + 30),
            rod('z', x, PIVOT, 18.4, a0, a0 + 30),
            rod('z', x, PIVOT, 9.9, a0 + 30, a0 + 40),
        ],
        'mill',
        AL,
        cut=[
            box(x + 24, tip - 44, PIVOT - 11, PIVOT + 11, a0 + 4, a0 + 30),
            rod('z', x, PIVOT, 4.05, a0 + 26, a0 + 41),
            box(x + 18.4, x + 37, PIVOT - 16, PIVOT + 16, a0 + 29, a0 + 30),
            box(tip - 68, tip - 52, PIVOT - 2.5, PIVOT + 2.5, a0 - 1, a0 + 5),
            *(rod('z', tip - 78, PIVOT + dy, 1.5, a0 - 1, a0 + 5) for dy in (-5, 5)),
        ],
        note='the wires of the hand come up through the long hole in its floor, a cable tie through the two small holes behind it holds them. Break the edges there',
    )
    for a in range(0, 360, 60):  # from below, deep in the hub, which carries the inner ring only
        dx, dy = 14 * math.cos(math.radians(a)), 14 * math.sin(math.radians(a))
        c.screw('M3', 16, (x + dx, PIVOT + dy, a0), (0, 0, 1), [arm, ring], sink=20)
    c.hold(arm, gb, 'its shaft glued in the hub, 14 mm deep, with retaining compound, 250 °C take it off')
    end = c.add(
        'Arm end',
        'arm',
        box(tip - 48, tip + 23, PIVOT - 22, PIVOT + 22, a0 - 8, a0),
        'mill',
        AL,
        # The wires of the hand lie as a loose coil in the pocket. It ends 1.2 mm in front of the head pockets of the motor screws
        cut=[
            rod('z', tip, PIVOT, 11.1, a0 - 9, a0 + 1),
            rod('z', tip, PIVOT, COIL, a0 - 9, a0 - 2.3),
            box(tip - 49, tip - 14, PIVOT - 1.8, PIVOT + 1.8, a0 - 9, a0 - 4.4),
        ],
        note='the round pocket below takes the coil of the seven wires of the hand, they leave it straight towards the arm. Break all edges there',
    )
    for dy in (-9, 9):
        c.screw('M4', 16, (tip - 40, PIVOT + dy, a0 - 8), (0, 0, 1), [end, arm], sink=2)
        c.screw('M4', 16, (tip - 30, PIVOT + dy, a0 - 8), (0, 0, 1), [end, arm], sink=2)
    w = c.motor('Wrist motor', 'arm', 'M42P', 'z', (tip, PIVOT), a0, -1, shaft=18)
    for sx in (-15.5, 15.5):
        for sy in (-15.5, 15.5):
            c.screw('M3', 8, (tip + sx, PIVOT + sy, a0 - 8), (0, 0, 1), [end, w], sink=3)
    c.axis(
        'Runner arm',
        'arm',
        'runner lift',
        'turn',
        (0, 0, 1),
        (x, PIVOT, 0),
        -180,
        0,
        -169.4,
        'M42',
        36,
        'drawn along the aisle, turns over the stations',
        gear=10,
        eff=0.85,
        speed=120,
        accel=240,
    )
    # hand
    h = a0 - 10
    palm = c.add(
        'Palm',
        'hand',
        box(tip - 52, tip + 52, PIVOT - 24, PIVOT + 28, h - 8, h),
        'mill',
        AL,
        cut=[
            rod('z', tip, PIVOT, 2.55, h - 9, h + 1),
            rod('z', tip, PIVOT + 8.2, 1.8, h - 4.2, h + 1),
            box(tip - 1.8, tip + 1.8, PIVOT + 6, PIVOT + 29, h - 9, h - 4.2),
        ],
        note='the wires go down through the small hole and then above the drive to its side. Break the edges, a drop of silicone in the hole holds the wires',
    )
    c.hold(palm, w, 'glued on the shaft with retaining compound, 250 °C take it off')
    hub = c.add('Wrist hub', 'hand', rod('z', tip, PIVOT, 6, h, h + 7.2), 'turn', AL,
                cut=rod('z', tip, PIVOT, 2.55, h - 1, h + 8),
                note='seven silicone wires in a thin sleeve, 3 mm together, lie round it as a loose coil: 120 mm from the small hole of the palm to the way out of the round pocket, seen from above with the clock from the hub outwards. Both ends stand 585 degrees of winding apart in the middle of the turn. Break both edges')  # fmt: skip
    c.hold(
        hub,
        w,
        'glued on the shaft with retaining compound together with the palm. Coil the wires with the wrist in the middle of its turn (-45 degrees), half full: 1.6 turns from the hole of the palm to the way out of the pocket. Then turn by hand to both ends before closing',
    )
    c.hold(hub, palm, 'lies on it')
    c.axis(
        'Runner wrist',
        'hand',
        'arm',
        'turn',
        (0, 0, 1),
        (tip, PIVOT, 0),
        -175,  # the programs need -170 to 80, and the cables have to follow
        85,
        -10.6,
        'M42P',
        360,
        'keeps the hand square to the stations',
        eff=1.0,
        speed=360,
        accel=1500,
    )
    rail = c.buy('Hand rail', 'hand', box(tip - 52, tip + 52, PIVOT - 4.5, PIVOT + 4.5, h - 14.5, h - 8), 'rail MGN9')
    for dx in (-45, -20, 20, 45):
        c.screw('M3', 10, (tip + dx, PIVOT, h - 14.5), (0, 0, 1), [rail, palm], sink=3.5)
    act = c.buy('Hand drive', 'hand', box(tip - 29, tip + 53, PIVOT + 12, PIVOT + 27, h - 26, h - 8), 'A15', note='saw 4 mm off the thread M4 of its rod')  # so its rear end passes the magnet of the door, and its rod stays inside the laser box
    c.screw('M3', 12, (tip - 18, PIVOT + 19, h), (0, 0, -1), [palm, act], sink=2)
    c.screw('M3', 12, (tip + 42, PIVOT + 19, h), (0, 0, -1), [palm, act], sink=2)
    post = c.add('Pinion post', 'hand', [rod('z', tip, PIVOT - 19, 3.5, h - 17.8, h - 8), rod('z', tip, PIVOT - 19, 2.5, h - 22.5, h - 17.8)], 'turn', 'C45')  # fmt: skip
    pinion = c.add('Hand pinion', 'hand', rod('z', tip, PIVOT - 19, 4, h - 22.3, h - 18), 'turn', 'bronze', cut=rod('z', tip, PIVOT - 19, 2.52, h - 24, h - 17),
                   note='module 0.5, 16 teeth, 20 degrees, Ø9 outside, drawn as its pitch circle. Bore Ø5 F7, grease. Turned and milled tooth by tooth')  # fmt: skip
    c.hold(pinion, post, 'turns on it')
    ring = c.buy('Pinion washer', 'hand', rod('z', tip, PIVOT - 19, 3.5, h - 23, h - 22.5), 'washer M3')  # the head alone would hardly reach over the bore
    c.screw('M3', 20, (tip, PIVOT - 19, h - 23), (0, 0, 1), [ring, post, palm])
    for i, s in enumerate((-1, 1), 1):
        inner = 24.0  # half of the opening as drawn
        fx = sorted((tip + s * inner, tip + s * (inner + 8)))
        bx = sorted((tip + s * (inner - 2), tip + s * (inner + 26.9)))
        bl = c.buy(
            'Hand block',
            f'finger {i}',
            box(*bx, PIVOT - 10, PIVOT + 10, h - 18, h - 9.5),
            'block MGN9C',
            cut=box(bx[0] - 1, bx[1] + 1, PIVOT - 4.7, PIVOT + 4.7, h - 14.7, h - 7),
        )
        # a narrow tab carries the finger, so that a key reaches the four screws of the block before the finger is on
        tab = box(tip + s * (inner + 8), tip + s * (inner + 14), PIVOT - 4, PIVOT + 4, h - 42, h - 24)
        foot = c.add(
            'Finger foot', f'finger {i}', [box(*bx, PIVOT - 11.5, PIVOT + 11.5, h - 24, h - 18), tab], 'mill', AL
        )
        for dx in (-5, 5):  # the four holes of the maker
            for dy in (-7.5, 7.5):
                c.screw('M3', 6, (sum(bx) / 2 + dx, PIVOT + dy, h - 24), (0, 0, 1), [foot, bl], sink=3)
        c.hold(bl, rail, 'runs on it')
        fin = c.add('Finger', f'finger {i}', box(*fx, PIVOT - 10, PIVOT + 10, h - 85, h - 24), 'mill', AL)
        for z in (h - 30, h - 38):
            c.screw('M3', 10, (tip + s * (inner + 14), PIVOT, z), (-s, 0, 0), [foot, fin], sink=2)
        # two racks and a pinion between them join the fingers, the rod of the drive moves the first one
        teeth = ((-15, -12), (-26, -23))[i - 1]
        rk = c.add(
            'Hand rack', f'finger {i}',
            [
                box(*sorted((tip + s * 39, tip + s * (57 if i == 1 else 51))), PIVOT + teeth[0], PIVOT + 11.5, h - 27, h - 24),
                box(*sorted((tip + s * 51, tip - s * 11)), PIVOT + teeth[0], PIVOT + teeth[1], h - 23, h - 18),
                box(*sorted((tip + s * 39, tip + s * 51)), PIVOT + teeth[0], PIVOT + teeth[1], h - 24, h - 23),
                *([box(tip - 57, tip - 53, PIVOT + 6, PIVOT + 25, h - 27, h - 13)] if i == 1 else []),
            ],
            'mill', 'C45',
            cut=rod('x', PIVOT + 19.5, h - 18.5, 1.65, tip - 58, tip - 52) if i == 1 else (),
            note='teeth of module 0.5 along the side that looks to the pinion, 62 long, drawn to the pitch line. ' + ('The rod of the drive goes into the thread M4 of its upright lug, flush with the outside, thread lock 222: set it so that the fingers are shut 0.1 before the rod is in' if i == 1 else 'Set it with the first one so that both fingers meet in the middle within 0.1'),
        )  # fmt: skip
        for y_ in (PIVOT - 7, PIVOT + 5):
            c.screw('M3', 8, (tip + s * 46.5, y_, h - 27), (0, 0, 1), [rk, foot], sink=1)
        c.hold(pinion, rk, 'teeth in mesh')
        c.axis(
            f'Runner finger {i}',
            f'finger {i}',
            'hand',
            'slide',
            (s, 0, 0),
            (0, 0, 0),
            -22,
            7.8,
            0,
            'A15',
            0.4,
            'both fingers on one drive with two racks and a pinion',
            speed=14,
            accel=200,
            eff=0.25,
        )


def port(c):
    """Rack that a person fills from the walkway and empties again."""
    t = c.add(
        'Port tray',
        'base',
        box(4470, 4576, 650, 846, FLOOR, 940),
        'print',
        'PETG',
        kg=0.55,
        note='kits for eight motors: caps, shafts, magnets, bearings, boards, screws',
    )
    c.through(t, 'M5', 'z', [(4481, 836), (4565, 664)], FLOOR - 1, 941, (921, 941))
    c.hold(t, 'shelf', 'two M5 into the shelf panel')


def floor(c):
    """What makes noise, heat and dust stands on the floor below the shelf."""
    g = 'floor'
    p = c.add('Floor plate', 'base', box(4806, 5894, 90, 800, 20, 28), 'mill', AL)
    c.hold(p, 'floor', 'on six rubber feet')
    # a source made for welding, set to 300 W. Its fans blow along y, so 100 mm stay free on both sides
    s = c.buy('Laser source', 'base', box(4850, 5138, 200, 457, 28, 157.5), 'fibre laser 800 W')
    cab = c.buy('Cell cabinet', 'base', box(4830, 5430, 120, 320, 230, 630), 'cabinet 600x400x200')
    for x0 in (4810, 5430):
        q = c.add('Cabinet frame', 'base', box(x0, x0 + 20, 110, 340, 28, 640), 'mill', AL)
        out = (x0 - 1, x0 + 6) if x0 < 5000 else (x0 + 14, x0 + 21)
        c.through(q, 'M6', 'x', [(y, z) for y in (145, 305) for z in (270, 590)], x0 - 1, x0 + 21, out)
        c.hold(cab, q, 'four M6 from the side')
        for y in (130, 225, 320):  # from below, before the plate gets its feet
            c.screw('M5', 25, (x0 + 10, y, 20), (0, 0, 1), [p, q], sink=5)
    c.hold(s, p, 'four M5 from below')
    f = c.buy('Filter box', 'base', box(5480, 5820, 100, 440, 28, 528), 'filter box', note='room for the cartridge of 320 x 320. Up to 420 x 380 fit, with the hose cut shorter')  # fmt: skip
    c.hold(f, p, 'four M5')
    fan = c.buy('Filter fan', 'base', box(5570, 5690, 210, 330, 528, 568), 'M36', note='M36F, printed wheel')
    c.hold(fan, f, 'four M4')
    h = c.buy('Air pump head', 'base', box(5480, 5640, 450, 570, 60, 220), 'air pump head')
    m = c.buy('Air pump motor', 'base', box(5640, 5717, 480, 540, 110, 170), 'M60')
    sk = c.add('Air pump cradle', 'base', box(5478, 5730, 446, 574, 30, 60), 'mill', AL)
    c.hold(sk, p, 'on four rubber feet')
    c.hold(h, sk, 'four M5')
    c.hold(m, h, 'flange with four M4')
    t = c.buy('Air tank', 'base', rod('x', 690, 132, 100, 5480, 5880), 'air tank 11 l')
    for x0 in (5512, 5828):
        q = c.add(
            'Tank saddle',
            'base',
            box(x0, x0 + 25, 590, 790, 28, 60),
            'mill',
            AL,
            cut=rod('x', 690, 132, 100.05, x0 - 1, x0 + 26),
        )
        for y in (612, 768):
            c.screw('M5', 25, (x0 + 12.5, y, 20), (0, 0, 1), [p, q], sink=5)
        c.hold(t, q, 'lies in it')
        s = c.add('Tank strap', 'base', [rod('x', 690, 132, 101.6, x0 + 2.5, x0 + 22.5, 100.1), box(x0 + 2.5, x0 + 22.5, 588.4, 589.9, 34, 132), box(x0 + 2.5, x0 + 22.5, 790.1, 791.6, 34, 132)],
                  'sheet', 'S275', cut=box(x0, x0 + 25, 589.9, 790.1, 20, 132), kg=0.121, note='bent from a strip of 20 x 1.5. Rubber of 0.5 mm under it if the tank is painted')  # fmt: skip
        for y, w in ((588.4, 1), (791.6, -1)):
            c.screw('M5', 16, (x0 + 12.5, y, 44), (0, w, 0), [s, q])
        c.hold(t, s, 'pressed into the saddle')
    sv = c.buy(
        'Safety valve', 'base', rod('z', 5560, 690, 10, 232, 282), 'safety valve 8.5 bar', note='cannot be shut off'
    )
    c.hold(sv, t, 'screwed into the tank')
    dr = c.buy(
        'Tank drain',
        'base',
        box(5880, 5893, 683, 697, 32, 60),
        'drain valve G1/4',
        note='a person lets the water out once a week',
    )
    c.hold(dr, t, 'at its lowest place')
    v = c.buy('Air dryer and valves', 'base', box(5740, 5860, 450, 560, 60, 260), 'air dryer and valve set')
    for n, y in (('Powder air switch', 480), ('Glue air switch', 530)):
        s = c.add(n, 'base', box(5786.5, 5813.5, y - 13.5, y + 13.5, 260, 325), 'buy', 'pressure switch G1/4', kg=0.1, note='in a tee behind its valve and before its throttle, set to 2 bar. Its price stands with the wiring. Its size is an assumption')  # fmt: skip
        c.hold(s, v, 'screwed into its tee G1/4')
    b = c.buy(
        'Air branch',
        'base',
        box(5862, 5890, 480, 530, 100, 150),
        'air branch',
        note='ball valve and hose to the mill cell',
    )
    c.hold(b, v, 'screwed into its last block')

    # cables, hoses and smoke go up behind the shelf, where 32 mm are free between the posts and before the guard
    def rear(part, xs, y):
        """Three M4 through the inner wall into the rear edge of the shelf panel. The key comes through a wider hole in the outer wall."""
        c.through(part, 'M4', 'y', [(u, 904) for u in xs], y - 1, 37)
        c.names[part]['cut'] += [rod('y', u, 904, 5, 5, 8) for u in xs]
        c.hold(part, 'shelf', 'three M4 into its rear bar')

    sheet = 'EN AW-5754'
    for x0, x1 in ((5025, 5193), (5350, 5438)):
        r = c.add(
            'Riser',
            'base',
            box(x0, x1, 6, 36, 640, 1100),
            'sheet',
            sheet,
            cut=box(x0 + 1, x1 - 1, 7, 35, 639, 1101),
            note='cables and air hoses of the stations. Rubber plugs close the three holes of 10 mm for the key',
        )
        rear(r, (5045, 5109, 5173) if x0 < 5100 else (5376, 5400, 5424), 35)
    ch = c.add(
        'Back channel',
        'base',
        box(4660, 5880, 42, 58, 1010, 1205),  # 1,220 mm: the longest fold of the workshop
        'sheet',
        sheet,
        cut=[
            box(4659, 5881, 43, 57, 1011, 1204),
            box(5025, 5193, 41, 44, 1020, 1100),
            box(5350, 5438, 41, 44, 1020, 1100),
            box(4665, 5875, 56, 59, 1190, 1206),
        ],
        note='cables run to the stations behind them and come out at the upper edge. Four rubber plugs close the holes of 10 mm for the key',
    )
    # four M4 into the upright ties behind the stations. The key comes through a wider hole in its front
    c.through(ch, 'M4', 'y', [(u, 1150) for u in (4741, 5231, 5476, 5721)], 41, 44)
    c.names[ch]['cut'] += [rod('y', u, 1150, 5, 56, 59) for u in (4741, 5231, 5476, 5721)]
    c.hold(
        ch,
        'shelf',
        'four M4 into threads cut through the upright ties of the frame, a washer of 2 mm behind the sheet at each',
    )
    s = c.add(
        'Smoke duct',
        'base',
        [
            box(4800, 4900, 6, 36, 454, SMOKE + 27),
            box(4800, 4836, 36, 105, SMOKE - 27, SMOKE + 27),
            box(4800, 4900, 36, 92, 454, 508),
        ],
        'sheet',
        sheet,
        cut=[
            box(4801, 4899, 7, 35, 455, SMOKE + 26),
            box(4801, 4835, 34, 104, SMOKE - 26, SMOKE + 26),
            box(4801, 4899, 34, 91, 455, 507),
            rod('x', 78, SMOKE, 25, 4799, 4802),
            rod('x', 64, 481, 25, 4898, 4901),
        ],
        note='flat duct behind the shelf, 27 cm2, its upper end 17 cm2: the fibre of the laser bends down close beside it. Rubber plugs close the three holes of 10 mm for the key',
    )
    rear(s, (4815, 4850, 4885), 35)
    a = c.buy(
        'Smoke hose',
        'base',
        rod('x', 78, SMOKE, 25, 4638, 4801, 23.5),
        'aluminium pipe 50 mm, flexible',
        note='from the laser box to the duct',
    )
    c.hold(a, s, 'pushed into its hole of 50 mm, aluminium tape round the joint, the same in the wall')
    b = c.buy(
        'Smoke hose',
        'base',
        [rod('x', 64, 481, 25, 4899, 5505, 23.5), rod('y', 5480 + 50, 481, 25, 39, 100, 23.5)],
        'aluminium pipe 50 mm, flexible',
        note='from the duct to the filter box',
    )
    c.hold(b, f, 'pushed into its hole of 50 mm, aluminium tape round the joint, the same in the duct')


JOINED = ('M42', 'M57', 'M60', 'M60F')  # frames with a riser of their own. M42P stands on the one of the M42
GROUND = ('M42', 'M57', 'M60', 'M60F', 'M15', 'M36', 'M20')  # one for each bore
ARBORS = dict(
    M42=3, M42P=1, M57=1
)  # rotors that are ground, and how many arbors: the glue of a rotor needs two hours on one
FOIL = 0.1  # mm, ring of PTFE between two cups of a rotor, so that they come apart after the press
FOILS = dict(M42=6, M57=6)  # two sets each, those of the M42 fit the M42P
CUP_PINS = dict(
    M42=20.0, M42P=8.0, M57=45.0
)  # length of the pin that holds the loose cups in line under the press, shorter than they are high
HUB, HUB_HIGH, HUB_PINS = (
    1035.5,
    8.5,
    11.0,
)  # mm: lower face and height of the half coupling on the shaft of a motor at the test, and its two holes beside the axis
HUBS = dict(M42='M42, M42P, M36 and M20', M57='M57', M60='M60 and M60F')  # one for each shaft: 5, 8 and 14 mm
# mm that the front face of a motor stands over the test nest. Its shaft has to end between 1020 and 1035.5: there the bore of the load hub ends, and the half coupling begins
SEATS = dict(M42=6.0, M57=6.0, M60=10.0, M60F=10.0, M36=6.0, M20=-1.0)  # the M42P stands on the plate of the M42
EDGE = 32.3  # mm from the middle of a test plate to its sides: the pad block begins at 32.5
WALL = 2.0  # mm that the edge round a motor stands up. It centres the motor and holds it against its own drag


def frame(k):
    """The sizes of a motor that its loose parts need, from its own tables."""
    m, step = ownparts.MOTORS[k], k in ownparts.STEP
    q = ownparts.FRONT.get(k) or dict(pilot=None, shaft=0.0)
    return dict(
        half=m['half'],
        bore=m['rotor'] + m['gap'] if step else m['bore'],
        pocket=round(m['half'] - m['yoke'] + 0.6, 2),  # inside of the rim on which the caps sit
        stack=m['units'] * (2 * m['cap'] + m['apart']) if step else m['stack'],
        shaft=m['shaft'],
        out=float(q['shaft']),
        pilot=q['pilot'],
    )


def exchange(c, disc, name, where):
    """Two pins in the disc of a table and the way in which each ring sits on them."""
    x, y, z = where
    for s in (-1, 1):
        q = c.buy(f'{name} pin', disc.replace('disc', 'table'), rod('z', x + s * 24.75, y + s * 24.75, 2, z - 7, z + 5), 'dowel pin 4x12')  # fmt: skip
        c.names[disc]['cut'].append(rod('z', x + s * 24.75, y + s * 24.75, 2, z - 7, z + 1))
        c.hold(q, disc, 'pressed in, 7 mm deep')


def ring_for(c, name, group, x, y, z, high, inner, by, pins=(24.75, 24.75), **more):
    """A ring of 88 mm that a person sets on the two pins of a table. Two magnets hold it down. pins: one of the two from the middle, the magnets stand square to them."""
    p = c.add(name, group, rod('z', x, y, 44, z, z + high), 'mill', cut=inner, **more)
    for s in (-1, 1):
        a, b = s * pins[0], s * pins[1]
        c.names[p]['cut'].append(rod('z', x + a, y + b, 2.05, z - 1, z + 6))
        q = c.buy('Ring magnet', group, rod('z', x + b, y - a, 6, z, z + 5), 'magnet 12x5')
        c.names[p]['cut'].append(rod('z', x + b, y - a, 6.1, z - 1, z + 5))
        c.hold(q, p, 'epoxy, 0.1 mm below its face')
    c.hold(p, by, 'on two pins Ø4, held down by its two magnets' if 'disc' in by else 'lies on it')
    return p


def grind_stub(c, k, x, y, z, group, by):
    """Carries a stator by its rim only, so the wheel can run out below the bore. The same bore of the ring centres plug and arbor."""
    f = frame(k)
    a = f['half'] + 4
    cut = [rod('z', x, y, f['pocket'], z - 1, z + STUB + 1)]
    cut += [rod('z', x, y + s * a, 1.65, z - 1, z + STUB + 1) for s in (-1, 1)]
    note = f"its bore stays 0.05 smaller on the radius when it is turned. Then the wheel of the cell grinds it on its own table to {2 * f['pocket']:g} H7, so it runs true. Two threads M4 through it for the claws"
    if k in ARBORS:  # a set screw from the side holds the arbor
        cut += [rod('x', y, z + 7, 2, x + f['pocket'] - 1, x + f['pocket'] + 13), rod('x', y, z + 7, 2.25, x + f['pocket'] + 13, x + 45)]  # fmt: skip
        note += '. The thread M4 from the side is 13 long and takes the set screw that holds the arbor'
    p = ring_for(c, f'Grind stub {k}', group, x, y, z, STUB, cut, by, material='C45', note=note)
    if k in ARBORS:
        s = c.buy('Arbor screw', group, rod('x', y, z + 7, 2, x + f['pocket'] + 0.5, x + f['pocket'] + 12.5), 'set screw M4x12')  # fmt: skip
        c.hold(s, p, 'thread M4, turned in only when an arbor stands in the ring')
    return p


def riser(c, k, x, y, z, group, by):
    """Carries a motor with its shaft down. The rim of the front cap centres it, two pins beside its flat sides hold it against the screwdriver."""
    f = frame(k)
    r, deep = f['pilot'][0] / 2 + 0.05, f['pilot'][1] + 0.7
    top = z + RISER
    p = ring_for(c, f'Join riser {k}', group, x, y, z, RISER, [rod('z', x, y, r - 3, z - 1, top + 1), rod('z', x, y, r, top - deep, top + 1)], by, material=AL, note='a person changes it with the size of the motor. The front cap of the motor sits in it with its rim')  # fmt: skip
    for s in (-1, 1):
        a, b = x + s * 10, y + s * (f['half'] + 2.1)
        q = c.buy(f'Riser stop {k}', group, rod('z', a, b, 2, top - 6, top + 6), 'dowel pin 4x12')
        c.names[p]['cut'].append(rod('z', a, b, 2, top - 6, top + 1))
        c.hold(q, p, 'pressed in, 6 mm deep')
    return p


def test_plate(c, k, x, y, z, group, by):
    """Carries a motor over the test nest. Its spigot fits the hole of the nest, a square seat takes the motor by its four sides, and two pins of the nest hold it against turning.
    z: the face that lies on the nest."""
    f, seat = frame(k), SEATS[k]
    half, top = f['half'] + 0.1, max(seat, 2.0) + WALL
    cut = [
        rod('z', x, y, max(f['shaft'] / 2 + 2, 12.0 if seat > 0 else 0), z - 6, z + top + 1),
        box(x - half, x + half, y - half, y + half, z + seat, z + top + 1),
    ]
    if f['pilot']:
        cut.append(rod('z', x, y, f['pilot'][0] / 2 + 0.15, z + seat - f['pilot'][1] - 0.5, z + seat + 1))
    cut += [rod('z', x, y + s * 26, 2.1, z - 1, z + 4.5) for s in (-1, 1)]
    p = c.add(f'Test plate {k}', group, [rod('z', x, y, 19.45, z - 5, z), box(x - EDGE, x + EDGE, y - EDGE, y + EDGE, z, z + top)], 'mill', AL, cut=cut,
              note=f"for the {k}{' and the M42P' if k == 'M42' else ''}. Drill the four corners of the square seat 4 mm wide, so that the edges of the motor go in. Seat and spigot in one clamping")  # fmt: skip
    c.hold(p, by, 'its spigot sits in the hole, two pins Ø4 hold it' if by == 'Test nest' else 'lies on it')
    return p


def test_hub(c, k, x, y, z, group, by):
    """The upper half of the coupling at the test. A screw across its slit clamps it on the shaft of a motor without a mark. z: its lower face."""
    r, top = frame(k)['shaft'] / 2, z + HUB_HIGH
    # the slit goes beyond the bore, so that the rest behind it bends
    beyond = 5.0 if r < 5 else 3.0
    cut = [
        rod('z', x, y, r, z - 1, top + 1),
        box(x - r - beyond, x + 16, y - 0.75, y + 0.75, z - 1, top + 1),
        box(x + 6.3, x + 16, y - 16, y - 5, z - 1, top + 1),
    ]
    cut += [rod('z', x, y + s * HUB_PINS, 2.5, z - 1, top + 1) for s in (-1, 1)]
    p = c.add(f'Test hub {k}', group, rod('z', x, y, 15, z, top), 'bar', AL, cut=cut, note=f'bore Ø{2 * r:g} H7 for the shaft of the {HUBS[k]}. Bore first, then the screw, the slit last')  # fmt: skip
    c.screw('M3', 12, (x + 9.8, y - 5, z + HUB_HIGH / 2), (0, 1, 0), [p])
    c.hold(
        p,
        by,
        ('lies on it, two pins Ø4 turn it' if by == 'Load hub' else 'lies on it, its weight keeps the foils flat')
        + '. Its screw is loose until it is clamped on the shaft of a motor',
    )
    return p


def loose(c):
    """What a person changes with the size of the motor, and the box below the shelf in which it lies."""
    xg, xj, xt = AT['grind'], AT['join'], AT['test']
    exchange(c, 'Grind disc', 'Grind ring', (xg, Y, NEST))
    exchange(c, 'Join disc', 'Join ring', (xj, Y, NEST))
    grind_stub(c, 'M42', xg, Y, NEST, 'Grind table', 'Grind disc')
    riser(c, 'M42', xj, Y, NEST, 'Join table', 'Join disc')
    # the force block stands on the riser too, so the two stops of the smallest one need room in its foot
    s = frame('M42')['half'] + 2.1
    x, y, z = BLOCK
    c.names['Force block foot']['cut'] += [rod('z', x + k * 10, y + k * s, 3, z - 1, z + 6.5) for k in (-1, 1)]

    # the port: caps and pressed cups stand here for the hand
    r = c.add('Port rest', 'base', box(4492, 4552, 660, 720, 940, 966), 'mill', AL, note='caps wait on it, and rotor cups that come hot from the press. It takes their heat, the tray below is plastic')  # fmt: skip
    for dx in (-24, 24):
        c.screw('M4', 35, (4522 + dx, 690, 966), (0, 0, -1), [r, 'Port tray'], sink=5)

    # the test station: six pads that never move, and a lead from them to the plug of the motor
    b = c.add(
        'Pad block',
        'base',
        [
            box(xt - 9, xt + 9, PADS + 1.5, PADS + 9, TESTS, 1097),
            box(xt - 17, xt + 17, PADS + 1.5, PADS + 13.5, TESTS, TESTS + 6),
        ],
        'print',
        'POM-C',
        cut=[rod('y', xt + dx, z, 1.1, PADS, PADS + 10) for dx in (-5, 5) for z in (1081.5, 1087, 1092.5)],
        note='six holes 2.2 in the pattern of the spring pins',
    )
    for dx in (-13, 13):
        c.screw('M3', 12, (xt + dx, PADS + 7.5, TESTS + 6), (0, 0, -1), [b, 'Test nest'])
    q = c.buy(
        'Contact pads',
        'base',
        [
            s
            for dx in (-5, 5)
            for z in (1081.5, 1087, 1092.5)
            for s in (rod('y', xt + dx, z, 1.9, PADS, PADS + 1.5), rod('y', xt + dx, z, 1, PADS + 1.5, PADS + 12))
        ],
        'brass screws M2x12, 6 pieces',
        note='the spring pins press on the six heads. Turn off the slots until they are flat',
    )
    c.hold(q, b, 'through its holes, a nut and a solder tag behind each')
    w = c.buy(
        'Test lead',
        'base',
        [
            box(xt + 6.1, xt + 38, PADS + 9.5, PADS + 13, 1085, 1089),
            box(xt + 34, xt + 38, PADS + 9.5, PADS + 13, TESTS, 1085),
            box(xt + 34, xt + 38, PADS + 13, 462, TESTS, TESTS + 3),
            box(xt + 34, xt + 47, 462, 474.5, TESTS, TESTS + 12),
        ],
        'test lead set',
        note='socket for the plug of the motor, two clips for two screws of the motor, and an adapter for motors with three phases. Way 4 to pad A+, 3 to A-, 2 to B+, 1 to B-. The adapter joins U to A+, V to A- and W to both B',
    )
    c.hold(w, 'Contact pads', 'soldered to the six solder tags')

    # the box: it stands on the floor plate below the winder, where a person reaches it from the walkway
    x0, y0, z0 = 5145.0, 385.0, 28.0
    b = c.buy('Change box', 'base', box(x0, x0 + 300, y0, y0 + 400, z0, z0 + 120), 'box 400x300x120', cut=box(x0 + 4, x0 + 296, y0 + 4, y0 + 396, z0 + 4, z0 + 121), note='open above. Everything in it carries the name of its motor, scratched or written')  # fmt: skip
    c.hold(b, 'Floor plate', 'double-sided tape')
    z = z0 + 4
    low = b
    for i, k in enumerate(GROUND[1:]):
        x, y = x0 + 52 + 97 * (min(i, 3) % 3), y0 + 51 + 93 * (i // 3)
        s = low = grind_stub(c, k, x0 + 52 if i > 3 else x, y0 + 144 if i > 3 else y, z + STUB * max(i - 3, 0), 'base', low if i > 3 else b)  # fmt: skip
        if k in JOINED:
            riser(c, k, x, y, z + STUB, 'base', s)
    for sy in (-26, 26):
        q = c.buy('Test nest pin', 'base', rod('z', xt, Y + sy, 2, TESTS - 8, TESTS + 4), 'dowel pin 4x12')
        c.names['Test nest']['cut'].append(rod('z', xt, Y + sy, 2, TESTS - 9, TESTS + 1))
        c.hold(q, 'Test nest', 'pressed in, 8 mm deep')
    test_plate(c, 'M42', xt, Y, TESTS, 'base', 'Test nest')
    last, up = b, z + 5
    for k in list(SEATS)[1:]:
        last = test_plate(c, k, x0 + 149, y0 + 144, up, 'base', last)
        up += max(SEATS[k], 2.0) + WALL + 5
    for k, (dx, dy) in dict(
        M42=(28, 285), M57=(28, 225), M60=(88, 225), M60F=(146, 225), M15=(262, 285), M36=(27, 345), M20=(262, 350)
    ).items():
        f = frame(k)
        x, y, g = x0 + dx, y0 + dy, f['bore'] - 0.05
        top = z + STUB + f['stack'] + 12
        p = c.add(f'Centring plug {k}', 'base', [rod('z', x, y, f['pocket'] - 0.01, z, z + 13), rod('z', x, y, g - 0.01, z + 13, z + STUB + 10), rod('z', x, y, g - 0.5, z + STUB + 10, top)], 'bar', 'C45',
                  note=f"both steps turned in one go, they run true to each other within 0.01. The lower one fits the ring, the upper one the bore as the laser leaves it. A person pulls it out before the wheel comes")  # fmt: skip
        c.hold(p, b, 'lies in it')
    at = [(k, i) for k, n in ARBORS.items() for i in range(n)]
    for (k, _), (dx, dy) in zip(at, ((72, 285), (116, 285), (160, 285), (204, 285), (206, 225))):
        f = frame(k)
        x, y, r = x0 + dx, y0 + dy, f['shaft'] / 2
        M = {5: 4, 8: 6}[f['shaft']]
        end = z + ARBOR + f['stack']
        p = c.add(f'Rotor arbor {k}', 'base', [rod('z', x, y, f['pocket'] - 0.01, z, z + 13), rod('z', x, y, r + 2.5, z + 13, z + ARBOR), rod('z', x, y, r - 0.01, z + ARBOR, end - 1), rod('z', x, y, M / 2, end - 1, end + 8)], 'bar', 'C45',
                  note=f"turned in one go, the long step runs true to the lowest one within 0.01. Thread M{M} on the upper 9 mm, with a nut and a washer smaller than the rotor. A film of PTFE spray, so that the rotor comes off again")  # fmt: skip
        c.hold(p, b, 'lies in it')
    for i, (k, long) in enumerate(CUP_PINS.items()):
        d = frame(k)['shaft']
        q = c.buy(f'Cup pin {k}', 'base', rod('z', x0 + 240 + 14 * i, y0 + 245, d / 2, z, z + long), f'parallel pin {d:g}x{long:g}')  # fmt: skip
        c.hold(q, b, 'lies in it')
    for (k, n), dx in zip(FOILS.items(), (165, 215)):
        r, d = ownparts.MOTORS[k]['rotor'] + 0.5, frame(k)['shaft'] + 0.4
        for i in range(n):
            q = c.buy(f'Cup foil {k}', 'base', rod('z', x0 + dx, y0 + 350, r, z + i * FOIL, z + (i + 1) * FOIL, d / 2), 'PTFE foil 0.1 mm, disc', note=f'Ø{2 * r:g} with a hole of {d:g}, no thicker than 0.1 mm. A person cuts it with scissors and punches its hole. It lies between two cups of a rotor under the press, 225 °C. Used again until it tears')  # fmt: skip
            c.hold(q, last if i else b, 'lies on it' if i else 'lies in it')
            last = q
    for i, k in enumerate(GROUND[1:]):  # the winder has a ring for each size too
        x, y, h = x0 + 246, y0 + 144, WIND - NEST
        w = ring_for(c, f'Wind riser {k}', 'base', x, y, z + i * h, h, rod('z', x, y, frame(k)['pocket'], z + i * h - 1, z + i * h + h + 1), w if i else b, pins=(35, 0), material=AL, note='holds the stator by its rim, so that the needle can pass below it')  # fmt: skip
    q = c.buy('Claw set', 'base', box(x0 + 60, x0 + 120, y0 + 320, y0 + 370, z, z + 15), 'claw set M4', note='two screws hold the rim of a stator on its ring: M4 x 20 for the M42P, x 35 for M42 and M15, x 55 for M60, M60F and M15L, x 60 for the M57, x 20 for the M36, x 25 for the M20. A wide washer under each head')  # fmt: skip
    c.hold(q, b, 'lies in it')
    # the coupling of the test, its two spare halves on the two piles of foils
    for sy in (-HUB_PINS, HUB_PINS):
        q = c.buy('Load hub pin', 'load', rod('z', xt, Y + sy, 2, HUB - 7, HUB + 5), 'dowel pin 4x12')
        c.names['Load hub']['cut'].append(rod('z', xt, Y + sy, 2, HUB - 7.5, HUB))
        c.hold(q, 'Load hub', 'pressed in, 6 mm deep')
    test_hub(c, 'M42', xt, Y, HUB, 'load', 'Load hub')
    test_hub(c, 'M57', x0 + 165, y0 + 350, z + FOILS['M42'] * FOIL, 'base', f"Cup foil M42 {FOILS['M42']}")
    test_hub(c, 'M60', x0 + 215, y0 + 350, z + FOILS['M57'] * FOIL, 'base', f"Cup foil M57 {FOILS['M57']}")


def cooler(c):
    """A cold block in front of the oven. A stator from the oven stands on it until the wheel may touch it, src/cooling.py, and the grinding table stays free for the one before.
    The hand sets it down there on its way, without a new axis. The whole block lies on one shelf panel. Its screws stand beside the stator, between two ribs of the panel."""
    P = {r['name']: float(r['value']) for r in table('inputs/process.csv')}
    x, (_, y, z) = 5003.0, COOLER  # the panel begins at 4952
    a, b, high = P['block_x'] / 2, P['block_y'] / 2, P['block_z']
    p = c.add('Cooling block', 'base', box(x - a, x + a, y - b, y + b, z - high, z), 'mill', AL,
              note='both large faces flat within 0.05 and bare. Label "hot surface" on its front: a stator with 200 °C stands on it')  # fmt: skip
    c.through(p, 'M6', 'z', FEET['Cooling'], FLOOR - 1, z + 1, (DECK - 6, z + 1))
    c.hold(p, 'shelf', '2 M6 into the shelf panel, Frame/light.csv')


def build():
    c = Cell()
    for part in (cut, press, coat, grind, wind, join, test, runner, port, floor):
        part(c)
    # last, so that no other part got a new number
    for y in (467, 543):
        q = c.add('Dryer foot', 'base', box(5740, 5860, y - 8, y + 8, 28, 60), 'mill', AL)
        for x in (5760, 5840):
            c.screw('M5', 25, (x, y, 20), (0, 0, 1), ['Floor plate', q], sink=5)
        c.hold('Air dryer and valves', q, 'two M4 into the bar')
    loose(c)
    cooler(c)
    # fan and exhaust filter of the bought cabinet, in its door towards the aisle. It is drawn as a full block, so only the grilles show
    x1, front, z0 = 5430, 320, 230
    for (kind, x, y), what in zip(cabinet_air('Motors: Cell cabinet'), ('fan', 'outlet')):
        c.cabinet_fan('base', 'Cell cabinet', 'Cell cabinet', kind, Place((x1 - x, front, z0 + y), '+x', '+z', '-y'), what, inside=False)
    return c


if __name__ == '__main__':
    cell = build()
    rows = cell.save()
    print(
        f'{len(rows)} parts, {len(cell.screws)} screws, {len(cell.axes)} axes, {sum(float(r["kg"]) for r in rows):.0f} kg, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors'
    )
