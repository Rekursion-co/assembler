"""Draws the lathe cell: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv, axes.csv and on_shelf.csv.

python design/Lathe/src/cell.py [--check]. World of the factory in mm: x along the aisle, y from the back of the shelf to the aisle, z up.
The cell stands on the shelf at 1384 mm in the north-east bay, above the motor cell. The work turns round a line along x at y YC and z ZC.
Behind it runs a carriage on two rails. It carries a slide with the grinding spindle and a small tool turret, and in front of the
work a rest that holds thin shafts. The spindle tilts round a line through the middle of its wheel: flat for shafts, by the
lead angle for threads, upright, with its motor above, for the ways of a linear unit.
"""

import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, Place, block, box, cabinet_air, cable_entry, hatch_lock, rod, table, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'mineral': 2.3, 'magnet': 7.5, 'rubber': 1.2, 'polycarbonate': 1.2})
AL, ST, HARD, SHEET = 'EN AW-6082', 'S275', 'C45', 'EN AW-5754'

SHELF = 1384.0
YC, ZC = 560.0, 1660.0  # line of the work
XN = 4700.0  # face of the collet nut
PX, PY = 5000.0, 480.0  # middle of the wheel as drawn: it grinds a shaft of 10 mm
TT = 5450.0  # tip of the tail centre as drawn, its last place to the right
WHEEL, SMALL = 75.0, 18.0  # radius of a new wheel
BED = (4480.0, 5750.0, 95.0, 395.0, 1416.0, 1516.0)
RAILS = (120.0, 370.0)
SEAT = 1536.0  # lower side of the bed rails
ZS, YZ = 1541.0, 245.0  # screw of the carriage
TOP = 1566.0  # lower side of carriage and tail plate
DECK = TOP + 20  # their upper side, the rails of the cross slide stand on it
SLIDE = DECK + 28  # lower side of the cross slide
TOOL_X, TOOL_Y = -140.0, -85.0  # middle of the turret disc from the middle of the wheel
SHANK = -9.0  # middle of the round shanks in the turret disc: 5 mm of steel stay in front of them for a set screw
RING, REACH, DRILL = 60.0, 80.0, 50.0  # radius of the turret disc, of the tips of the tools and of the drill
STATIONS = ['free', 'turn', 'bore', 'drill', 'thread', 'probe']
FLAT = 45.0  # the free place is cut back to this, so that the disc stays away from the ways of a unit
DRESS = 40.0  # the diamond, from the tip of the tail
FOLDED = (4330, 4442, 60, 760, 1400, 1800)  # the cabinet with its lid
MORSE = ((5.8, 26, 44), (5.35, 44, 62), (4.9, 62, 80))  # cone MT1 in three steps: radius, from and to behind the tip of the centre


def bed(c):
    """Steel tube, half filled with mineral casting, and a short tube in front that carries the headstock."""
    g = 'base'
    x0, x1, y0, y1, z0, z1 = BED
    tray = c.add('Tray', g, [box(4444, 5944, 40, 863, 1384, 1386), box(4444, 5944, 40, 42, 1386, 1446), box(4444, 5944, 861, 863, 1386, 1446),
                             box(4444, 4446, 42, 861, 1386, 1446), box(5942, 5944, 42, 861, 1386, 1446)], 'sheet', SHEET,
                 note='holds 70 litres, eight times the coolant of the cell. The motor cell stands below. The walls stand inside its rim, so all coolant drips into it')  # fmt: skip
    c.hold(tray, 'shelf', 'lies on it with the weight of the whole cell')
    b = c.add('Bed', g, box(*BED), 'bar', ST, cut=[box(x0 - 1, x1 + 1, y0 + 6, y1 - 6, z0 + 6, z1 - 6)], note='tube 300 x 100 x 6. The rails are set on epoxy on the granite plate of the workshop: they lie on it with their upper faces, the bed lies on them. Their last 135 mm at both ends stand out over the plate, on two blocks set to its height within 0.01')  # fmt: skip
    f = c.add('Bed filling', g, box(x0, x1, y0 + 6, y1 - 6, z0 + 6, 1452), 'cast', 'mineral', note='damps the bed')
    c.hold(f, b, 'cast in')
    con = c.add('Console', g, box(4490, 4670, y1, 650, z0, z1), 'bar', ST, cut=[box(4496, 4664, y1 - 1, 651, z0 + 6, z1 - 6)], note='the same tube, 180 long, carries the headstock')  # fmt: skip
    c.hold(con, b, 'welded, then the seats are milled')
    q = c.add('Console filling', g, box(4496, 4664, y1, 650, z0 + 6, z1 - 6), 'cast', 'mineral')
    c.hold(q, con, 'cast in')

    def foot(on, x, y, until):
        p = c.buy('Foot', g, [rod('z', x, y, 20, 1386, 1416), rod('z', x, y, 5, 1416, 1421.5)], 'rubber foot M10')
        c.names[on]['cut'].append(rod('z', x, y, 5, 1415, 1422))
        c.hold(p, tray, 'stands on it')
        c.hold(on, p, f'thread M10 on the stud of the foot, turned until {until}, then its lock nut below')

    for x in (4520, 4850, 5157, 5567):
        for y in (130, 360):
            foot(b, x, y, 'all eight carry')
    foot(con, 4580, 620, 'it carries as much as the others')
    seats = []
    for y in RAILS:
        s = c.add('Rail seat', g, box(4630, x1, y - 20, y + 20, z1, SEAT), 'bar', ST, note='flat bar 40 x 20')
        c.hold(s, b, 'welded, then milled')
        r = c.buy('Bed rail', g, box(4630, x1, y - 10, y + 10, SEAT, SEAT + 17.5), 'rail HGR20')
        for k in range(19):  # every hole of the rail, 20 mm from both ends
            c.screw('M5', 20, (4650 + 60 * k, y, SEAT + 17.5), (0, 0, -1), [r, s], sink=9)
        seats.append(s)
    end = c.add('End plate', g, box(x1, x1 + 12, y0, y1, z0, z1), 'mill', ST, note='plate 12 mm, welded on')
    c.hold(end, b, 'welded')
    cap = c.add('Screw seat', g, box(4606, 4642, YZ - 26, YZ + 26, z1, ZS + 24), 'mill', ST, cut=[rod('x', YZ, ZS, 14, 4615, 4643), rod('x', YZ, ZS, 10.5, 4605, 4616)])  # fmt: skip
    c.hold(cap, b, 'welded')
    return tray, b, con, end, cap


def carriage_drive(c, end, cap):
    """Ball screw under the carriage, motor at the right end."""
    g, x = 'base', BED[1] + 12
    b = c.add('Z drive block', g, [box(x, x + 54, YZ - 38, YZ + 38, ZS - 32, ZS + 32), box(x, x + 20, YZ - 40, YZ + 40, 1430, ZS - 32)], 'mill', AL,
              cut=[box(x + 22, x + 55, YZ - 26, YZ + 26, ZS - 26, ZS + 33), rod('x', YZ, ZS, 14, x - 1, x + 16.5), rod('x', YZ, ZS, 12, x - 1, x + 23)])  # fmt: skip
    # the motor is screwed on this plate on the bench, where a key reaches its screws
    k = c.add('Z motor plate', g, box(x + 54, x + 62, YZ - 38, YZ + 38, ZS - 32, ZS + 32), 'mill', AL, cut=[rod('x', YZ, ZS, 19.2, x + 53, x + 63)])  # fmt: skip
    for y in (-33.5, 33.5):
        for z in (-20, 20):
            c.screw('M5', 20, (x + 62, YZ + y, ZS + z), (-1, 0, 0), [k, b])
    for y in (YZ - 32, YZ + 32):
        for z in (1444, 1490):
            c.screw('M6', 30, (x + 20, y, z), (-1, 0, 0), [b, end])
    m = c.motor('Z motor', g, 'M57', 'x', (YZ, ZS), x + 62, -1)
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 10, (x + 54, YZ + a, ZS + d), (1, 0, 0), [k, m], sink=5)
    k = c.buy('Z coupling', g, rod('x', YZ, ZS, 13, x + 26, x + 49.5, 5.05), 'coupling')
    c.hold(k, m, 'clamped on the shaft')
    s = c.buy('Z screw', g, [rod('x', YZ, ZS, 6, 4614, 4624), rod('x', YZ, ZS, 8, 4624, x + 0.5), rod('x', YZ, ZS, 6, x + 0.5, x + 20.5), rod('x', YZ, ZS, 5, x + 20.5, x + 38)], 'ball screw 1610', note=kit.ENDS)  # fmt: skip
    for u in (x + 0.5, x + 8.5):
        p = c.buy('Z bearing', g, rod('x', YZ, ZS, 14, u, u + 8, 6), 'bearing 7001 pair')
        c.hold(p, b, 'pressed in')
        c.hold(s, p, 'between its shoulder and the nut')
    n = c.buy('Z nut ring', g, rod('x', YZ, ZS, 11, x + 16.5, x + 20.5, 6), 'shaft nut M12 x 1')
    c.hold(n, s, 'its thread, turned with a socket with four teeth, thread lock of low strength, 9 Nm')
    c.cover('Z bearing cover', g, 'x', x, -1, (YZ, ZS), (20, 20, 20, 20), b)
    p = c.buy('Z end bearing', g, rod('x', YZ, ZS, 14, 4616, 4624, 6), 'bearing 6001')
    c.hold(p, cap, 'slides in its bore when the screw gets warm')
    c.hold(s, p, 'between its shoulder and a ring')
    n = c.buy('Z end ring', g, rod('x', YZ, ZS, 8, 4615, 4616, 6), 'retaining ring 12')
    c.hold(n, s, 'snaps into its groove')
    return s


def carriage(c, screw):
    """Steel plate on four blocks."""
    g, m = 'base', 'Z'
    p = c.add('Carriage', m, box(PX - 142, PX + 85, 75, 550, TOP, DECK), 'mill', ST,
              cut=[box(PX - 12, PX + 12, 340, 551, DECK - 8, DECK + 1), box(PX - 53, PX - 7, 74, 118, DECK - 14, DECK + 1)], note='plate 20 mm. The groove in front lets the wheel pass')  # fmt: skip
    for y in RAILS:
        for u in (-105, 45):
            q = block(c, 'Z block', m, PX + u, y, TOP, 77.5, 44, 25.4, 'block HGH20CA', 'x', '-z', y)
            for a in (-18, 18):
                for d in (-16, 16):
                    c.screw('M5', 20, (PX + u + a, y + d, DECK), (0, 0, -1), [p, q], sink=5.8)
            c.hold(q, 'Bed rail' if y == RAILS[0] else 'Bed rail 2', 'runs on it')
    h = c.add('Z nut housing', m, box(PX - 40, PX - 4, YZ - 26, YZ + 26, ZS - 22, TOP), 'mill', AL, cut=[rod('x', YZ, ZS, 14.2, PX - 41, PX - 3)])  # fmt: skip
    for a in (-32, -12):
        for d in (-20, 20):
            c.screw('M5', 30, (PX + a, YZ + d, DECK), (0, 0, -1), [p, h], sink=6)
    n = c.buy('Z nut', m, [rod('x', YZ, ZS, 14, PX - 40, PX - 4, 8.2), box(PX - 4, PX + 6, YZ - 24, YZ + 24, ZS - 20, ZS + 20)], 'nut 1610', cut=[rod('x', YZ, ZS, 8.2, PX - 41, PX + 7)])  # fmt: skip
    for d in (-19, 19):
        c.screw('M5', 25, (PX + 6, YZ + d, ZS), (-1, 0, 0), [n, h], sink=5)
    c.hold(n, screw, 'runs on it')
    # SINO KA300: 25 x 34.5 mm, its head runs above it on the front of the bed
    x, z = PX + 3, 1452.0
    s = c.buy('Glass scale', g, box(x + 145 - 438, x + 145 + 438, 395, 420, z, z + 34.5), 'glass scale', note='KA300-770, measures 770 mm, the carriage moves 690')  # fmt: skip
    for a in (-430, 430):  # into the wall of the tube, 6 mm
        c.screw('M4', 30, (x + 145 + a, 420, z + 15.9), (0, -1, 0), [s, 'Bed'], sink=1)
    q = c.buy('Reading head', m, box(x - 41, x + 41, 397, 418, z + 37.5, z + 62.5), 'reading head')
    r = c.add('Scale arm', m, [box(x - 41, x + 41, 418, 426, z + 40, TOP)], 'mill', AL)
    for a in (-34, 34):
        c.screw('M4', 16, (x + a, 426, z + 52.9), (0, -1, 0), [r, q], sink=4)
    for a in (-31, 27):
        c.screw('M4', 25, (x + a, 422, DECK), (0, 0, -1), [p, r], sink=8)
    c.axis('Z', m, g, 'slide', (1, 0, 0), (0, 0, 0), -200, 490, 0, 'M57', 10.0, 'carriage along the work, read by a glass scale', speed=150, accel=300)  # fmt: skip
    return p


def cross(c, car):
    """Cross slide with its screw and motor. It moves towards the aisle."""
    m, g = 'Z', 'X'
    x, z = PX - 30, 1600.0
    p = c.add('Cross slide', g, box(PX - 119, PX + 80, PY - 248, PY - 82, SLIDE, SLIDE + 16), 'mill', ST)
    for u in (-100, 60):
        r = c.buy('Cross rail', m, box(PX + u - 7.5, PX + u + 7.5, 128, 520, DECK, DECK + 15), 'rail HGR15')
        for k in range(7):
            c.screw('M4', 16, (PX + u, 155 + 60 * k, DECK + 15), (0, 0, -1), [r, car], sink=5.3)
        for d in (-217, -113):
            q = block(c, 'Cross block', g, PX + u, PY + d, SLIDE, 61.4, 34, 23.7, 'block HGH15CA', 'y', '-z', u)
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 16, (PX + u + a, PY + d + e, SLIDE + 16), (0, 0, -1), [p, q], sink=4.5)
            c.hold(q, r, 'runs on it')
    mo = c.motor('X motor', m, 'M42', 'y', (x, z), 109, 1)
    b = c.add('X motor plate', m, [box(x - 22, x + 22, 109, 117, DECK - 14, z + 21.5)], 'mill', AL, cut=[rod('y', x, z, 11.2, 108, 118)])  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 10, (x + a, 117, z + d), (0, -1, 0), [b, mo], sink=2.2)
    for a in (-18, 18):
        c.screw('M4', 12, (x + a, 112.2, TOP), (0, 0, 1), [car, b], sink=1)
    h = c.add('X bearing housing', m, box(x - 24, x + 24, 146, 158.5, DECK, SLIDE - 3), 'mill', AL, cut=[rod('y', x, z, 8, 148, 163), rod('y', x, z, 6.9, 145, 149)])  # fmt: skip
    for a in (-17, 17):
        c.screw('M4', 25, (x + a, 152, TOP), (0, 0, 1), [car, h], sink=2)
    s = c.buy(
        'X screw',
        m,
        [rod('y', x, z, 3, 134, 142), rod('y', x, z, 4, 142, 158), rod('y', x, z, 6, 158, 520)],
        'ball screw 1204',
        note=kit.ENDS,
    )
    q = c.buy('X bearing', m, rod('y', x, z, 8, 148, 158, 4), 'bearing 688 pair')
    c.hold(q, h, 'pressed in')
    c.hold(s, q, 'between its shoulder and the nut')
    c.cover('X bearing cover', m, 'y', 158.5, 1, (x, z), (17, 17, 12, 11.5), h, at=(11.5, 7.5), ring=8.0)
    n = c.sleeve('X sleeve', m, 'y', (x, z), 4.05, 6, 146, 148, s, 'pushed on it, the nut presses it on the bearing')
    n = c.buy('X nut ring', m, rod('y', x, z, 7, 142, 146, 4), 'nut M8 x 1 thin')
    c.hold(n, s, 'its thread, 4 Nm, thread lock of low strength')
    k = c.buy('X coupling', m, rod('y', x, z, 9.5, 121.5, 140.75, 3.05), 'coupling small')
    c.hold(k, mo, 'clamped')
    n0 = PY - 180
    h = c.add('X nut housing', g, box(x - 23, x + 23, n0 - 12, n0 + 20, DECK + 2, SLIDE), 'mill', AL, cut=[rod('y', x, z, 11.2, n0 - 13, n0 + 21)])  # fmt: skip
    for a in (-16, 16):
        for d in (-6, 4.5):  # from below: the housing of the tilt axis stands on the slide here
            c.screw('M5', 35, (x + a, n0 + d, DECK + 2), (0, 0, 1), [h, p], sink=5)
    n = c.buy('X nut', g, [rod('y', x, z, 11, n0 - 17, n0 + 20, 6.2), box(x - 20, x + 20, n0 + 20, n0 + 28, z - 12, z + 12)], 'nut 1204', cut=[rod('y', x, z, 6.2, n0 - 18, n0 + 29)])  # fmt: skip
    for a in (-15.5, 15.5):
        c.screw('M4', 16, (x + a, n0 + 28, z - 8), (0, -1, 0), [n, h])
    c.hold(n, s, 'runs on it')
    c.axis('X', g, m, 'slide', (0, 1, 0), (0, 0, 0), -100, 120, 0, 'M42', 4.0, 'wheel and turret towards the work', speed=100, accel=300)  # fmt: skip
    return p


def tilt(c, slide):
    """Bearing of the spindle arm, turned by a worm."""
    m, g = 'X', 'B'
    y0, y1 = PY - 188, PY - 94
    h = c.add('Tilt housing', m, box(PX - 45, PX + 45, y0, y1, SLIDE + 16, ZC + 42), 'mill', AL,
              cut=[rod('y', PX, ZC, 19.5, y0 - 1, y1 + 1), rod('y', PX, ZC, 23.5, y0 - 1, y0 + 13), rod('y', PX, ZC, 23.5, y1 - 13, y1 + 1)])  # fmt: skip
    for a in (-33, 33):
        for d in (-172, -106):
            c.screw('M6', 25, (PX + a, PY + d, SLIDE), (0, 0, 1), [slide, h], sink=6)
    s = c.add('Tilt shaft', g, [rod('y', PX, ZC, 12.5, y0 - 26, y1 + 2)], 'turn', HARD, note='turned and ground on the cell itself, end with thread M12')  # fmt: skip
    for u in (y0 + 1, y1 - 13):
        p = c.buy('Tilt bearing', m, rod('y', PX, ZC, 23.5, u, u + 12, 12.5), 'bearing 6005')
        c.hold(p, h, 'pressed in')
        c.hold(s, p, 'runs in it')
    w = c.buy('Tilt wheel', g, rod('y', PX, ZC, 22, y0 - 24, y0 - 12, 12.5), 'worm set 40:1')
    c.hold(w, s, 'key 5 x 5 x 12 DIN 6885 and retaining compound')
    # wheel, rings, bearings and arm stand in one stack, the two bearings lean on the steps between them
    c.sleeve('Tilt sleeve', g, 'y', (PX, ZC), 12.55, 15, y0 - 12, y0 + 1, s)
    c.sleeve(
        'Tilt sleeve',
        g,
        'y',
        (PX, ZC),
        12.55,
        15,
        y1 - 1,
        y1 + 2,
        s,
        note='ground to the length that is left, so that the tilt has no play',
    )
    yw, zw = y0 - 18, ZC + 29.2
    # it hangs on the side of the housing, because a rail block lies under it with its screws
    b = c.add('Tilt motor plate', m, [box(PX + 45, PX + 53, y0 - 41, y0 + 18, SLIDE + 17, zw + 21.5)], 'mill', AL, cut=[rod('x', yw, zw, 11.2, PX + 44, PX + 54)])  # fmt: skip
    for d in (-18, 8, 34):
        c.screw('M4', 16, (PX + 53, y0 + 10, ZC + d), (-1, 0, 0), [b, h], sink=2)
    mo = c.motor('Tilt motor', m, 'M42', 'x', (yw, zw), PX + 53, -1)
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 8, (PX + 45, yw + a, zw + d), (1, 0, 0), [b, mo], sink=3)
    k = c.buy('Tilt worm', m, rod('x', yw, zw, 6.5, PX - 20, PX + 42, 2.5), 'worm of the set')
    c.hold(k, mo, 'pinned on the shaft')
    # The nozzle stands here and not on the spindle: the wheel sits on the axis of the tilt, so the place where it cuts never moves
    k = c.add('Nozzle holder', m, [box(PX - 70, PX - 23, 369, 386, ZC + 42, ZC + 52), box(PX - 72, PX - 52, 361, 386, ZC + 52, ZC + 72)], 'mill', AL, cut=[rod('y', PX - 62, ZC + 62, 4, 360, 387), rod('y', PX - 62, ZC + 62, 6.85, 375.5, 387), rod('y', PX - 62, ZC + 62, 5.9, 360, 373)], note='a thread NPT 1/4 for the nozzle in front, one G1/4 for the hose behind')  # fmt: skip
    for a in (-39, -29):
        c.screw('M4', 16, (PX + a, 377.5, ZC + 52), (0, 0, -1), [k, h], sink=4)
    way = [(PX - 62, 386, ZC + 62), (PX - 62, 528, ZC + 62), (PX - 32, 549, ZC + 44), (PX - 15, 554, ZC + 25)]
    q = c.buy('Coolant nozzle', m, [rod('y', PX - 62, ZC + 62, 6.85, 376, 386), *(('rod', *a, *b, r, 0) for a, b, r in zip(way, way[1:], (7.5, 7.5, 4)))], 'segment hose', note='plastic segments that stay as a person bends them. Its nozzle of 1/8 inch is bored up to 5 mm. Drawn as it must stand: above the work and left of the wheel')  # fmt: skip
    c.hold(q, k, 'thread NPT 1/4')
    # arm: a plate behind the wheel that carries the spindle in two clamps beside it
    arm = c.add('Spindle arm', g, [rod('y', PX, ZC, 27, y1 + 2, PY - 79), box(PX, PX + 146, y1 + 2, PY - 79, ZC - 26, ZC + 40)], 'mill', ST, note='plate 13 mm')  # fmt: skip
    c.screw('M8', 25, (PX, PY - 79, ZC), (0, -1, 0), [arm, s], sink=6)
    c.hold(arm, s, 'cone and screw M8')
    c.axis('B', g, m, 'turn', (0, 1, 0), (PX, 0, ZC), -90, 3, 0, 'M42', 9.0, 'tilts the spindle: lead angle of a thread, upright for the ways of a unit', eff=0.35, speed=30, accel=60)  # fmt: skip
    return arm


def spindle(c, arm):
    """Grinding spindle, 74 mm round and 126 long. Its motor is the M60S."""
    g = 'B'

    def r(outer, a, b, inner=0.0):
        return rod('x', PY, ZC, outer, PX + a, PX + b, inner)

    # Two sensors look at the teeth of a disc behind the rear bearing, 90 degrees apart, on the side of the arm
    eyes = [(-math.sqrt(0.5), s * math.sqrt(0.5)) for s in (-1, 1)]
    look = lambda e, a, b, rad: (
        'rod',
        PX + 142.5,
        PY + e[0] * a,
        ZC + e[1] * a,
        PX + 142.5,
        PY + e[0] * b,
        ZC + e[1] * b,
        rad,
        0,
    )  # noqa: E731
    body = c.add('Grinding spindle', g, r(37, 29, 154), 'mill', HARD, cut=[r(21, 28, 51), r(18.5, 50, 53), r(30, 52.9, 126), r(31, 125.9, 147.5), r(32.5, 147.5, 155), *(look(e, 28, 40, 4.05) for e in eyes)],
                 note='housing, bored from behind in one clamping, turned on the used lathe, bearing seats ground on the cell itself later. Two threads M8 x 1 for the sensors, cut with the rear plate in place')  # fmt: skip
    for a, b in ((58, 82), (112, 136)):
        q = c.add('Spindle clamp', g, [box(PX + a, PX + b, PY - 79, PY, ZC - 48, ZC + 48)], 'mill', AL, cut=[r(37.05, a - 1, b + 1)])  # fmt: skip
        for d in (-19, 30):
            c.screw('M6', 30, (PX + (a + b) / 2, PY - 92, ZC + d), (0, 1, 0), [arm, q], sink=0)
        t = c.add('Spindle strap', g, [box(PX + a, PX + b, PY + 0.2, PY + 41, ZC - 48, ZC + 48)], 'mill', AL, cut=[r(37.05, a - 1, b + 1)], note='0.2 mm of air to the clamp')  # fmt: skip
        for d in (-41.5, 41.5):
            c.screw('M6', 50, (PX + (a + b) / 2, PY + 41, ZC + d), (0, -1, 0), [t, q], sink=6)
        c.hold(body, q, 'clamped round')
        front = q if a == 58 else front
    s = c.add('Wheel shaft', g, [r(8, 9, 21), r(10, 21, 51), r(12, 51, 56), r(10.2, 56, 127), r(7.5, 127, 136), r(6, 136, 146.5)], 'turn', HARD, note='turned and ground on the cell itself, end with a cone 1:10 and thread M10 inside')  # fmt: skip
    # The shaft comes in from the front: its magnets fit through the winding, the bearings do not
    for a in (27, 39):
        p = c.buy('Wheel bearing', g, r(21, a, a + 12, 10), 'bearing 7004 P5')
        c.hold(p, body, 'pressed in')
        c.hold(s, p, 'between its shoulder and the nut')
    q = c.buy('Wheel shaft nut', g, r(12.5, 21, 27, 10), 'own nut M20 x 1')
    c.hold(q, s, 'thread M20 x 1, 20 Nm with a key with two pins, thread lock of low strength')
    q = c.add('Spindle front lid', g, r(30, 24, 29), 'turn', HARD, kg=0.074, cut=[r(13, 23, 30), r(16.5, 26, 30), r(21.05, 27, 30)], note='the floor of its recess presses on the outer ring. Grind the rim until 0.02 to 0.05 mm of air stay under it. 0.5 mm of air round the nut')  # fmt: skip
    for i in range(6):
        turn = math.radians(30 + 60 * i)
        c.screw('M3', 12, (PX + 24, PY + 26 * math.cos(turn), ZC + 26 * math.sin(turn)), (1, 0, 0), [q, body], sink=3)
    m = c.buy('Spindle motor', g, [r(29.8, 67, 112, 14.5), r(28.5, 57, 67, 16), r(28.5, 112, 122, 16)], 'M60S', note='stack and winding, cast in filled epoxy')  # fmt: skip
    c.hold(m, body, 'glued in')
    q = c.add('Spindle magnets', g, r(13.35, 67, 112, 10.35), 'buy', 'magnet', kg=0.077, note='part of the M60S')
    c.hold(q, s, 'glued on flats and wound round')
    back = c.add('Spindle rear plate', g, r(31, 126, 147.5), 'turn', HARD, cut=[r(16, 125.9, 137), r(12, 125.9, 138), r(26, 137.5, 148), *(look(e, 24, 33, 4.05) for e in eyes)],
                 note='seat of the rear bearing. The two holes for the sensors are cut through housing and plate in one go')  # fmt: skip
    c.hold(back, body, 'lies against its shoulder, the cap presses on it')
    p = c.buy('Spindle rear bearing', g, r(16, 127, 136, 7.5), 'bearing 6002')
    c.hold(p, back, 'slides, pushed by a wave spring')
    c.hold(s, p, 'between its shoulder and the speed disc')
    c.sleeve('Speed disc sleeve', g, 'x', (PY, ZC), 6.05, 9, PX + 136, PX + 138.5, s, 'pushed on it before the disc')
    d = c.add('Speed disc', g, r(22, 138.5, 146.5), 'mill', HARD, cut=[r(6, 138, 147), *(box(PX + 138, PX + 147, PY + min(u * 13, u * 23), PY + max(u * 13, u * 23), ZC - 12.6, ZC + 12.6) for u in (-1, 1))],
              note='two teeth of 110 degrees with gaps of 70. In every position at least one of two sensors 90 degrees apart sees metal')  # fmt: skip
    c.hold(d, s, 'pressed on the shaft')
    for i, e in enumerate(eyes, 1):
        q = c.buy(f'Wheel speed sensor {i}', g, look(e, 23.2, 53.2, 4), 'inductive sensor M8', note='1.2 mm from the teeth, read by the safe speed module')  # fmt: skip
        c.hold(q, body, 'thread M8 x 1 and a nut')
    k = c.add(
        'Spindle cap', g, r(32.4, 147.5, 154), 'mill', AL, note='angle sensor, cable, 0.1 bar of air against coolant'
    )
    c.hold(k, body, 'thread M65 x 1')  # wider than the seat of the plate, which has to pass through it
    # The cables of the spindle leave on this bar past the tilt motor. Behind it they have room for a bow round the axis of the tilt
    k = c.add('Cable arm', g, [box(PX + 112, PX + 136, 216, PY - 79, ZC + 44, ZC + 52), box(PX + 112, PX + 136, PY - 92, PY - 79, ZC + 40, ZC + 44)], 'mill', AL, note='the cables of the spindle are tied to it')  # fmt: skip
    for a in (116.5, 131.5):  # beside the screw M6 of the clamp that lies across below
        c.screw('M4', 20, (PX + a, PY - 85.5, ZC + 52), (0, 0, -1), [k, arm], sink=0)
    eye = c.add('Small wheel switch', g, box(PX + 45, PX + 58, 403, 429, 1643, 1679), 'buy', 'coded magnetic switch', kg=0.1, note='MPC-114105, its price stands with the wiring. Its magnet sits in the cover of the small wheel, 6 mm in front of it')  # fmt: skip
    for z in (1650, 1672):
        c.screw('M4', 16, (PX + 45, 422, z), (1, 0, 0), [eye, front], sink=6)


def turret(c, slide):
    """Disc with six places. A worm turns it, a pin locks it. Springs pull it against four bronze pads far outside, its shaft alone would be too soft."""
    m, g = 'X', 'Turret'
    x, y = PX + TOOL_X, PY + TOOL_Y
    # the chamber is open to the right, so that the wheel gets in. The key for one screw of the rail block goes through the hole along z
    h = c.add('Turret housing', m, [box(PX - 110, PX - 60, y - 28, y + 28, SLIDE + 16, ZC + 24), box(PX - 75, PX - 60, y - 28, y + 28, ZC + 24, ZC + 30), box(PX - 60, PX - 47, y - 42, y - 16, SLIDE + 16, SLIDE + 30), box(PX - 110, PX - 92, y - 14, y + 14, ZC + 24, ZC + 37.5)], 'mill', AL,
              cut=[rod('x', y, ZC, 21, PX - 117, PX - 103), rod('x', y, ZC, 23, PX - 95, PX - 74), rod('x', y, ZC, 24, PX - 75, PX - 46), rod('x', y, ZC, 11, PX - 104, PX - 94), box(PX - 91, PX - 75, y - 29, y + 29, ZC + 21.5, ZC + 25), rod('z', PX - 87, y - 15, 2.5, SLIDE + 15, ZC + 25)])  # fmt: skip
    for a, d, long in ((-99, -22, 25), (-99, -5, 25), (-53.5, -36, 20), (-53.5, -22, 20)):
        c.screw('M5', long, (PX + a, y + d, SLIDE), (0, 0, 1), [slide, h], sink=5)
    seat = c.add('Turret bearing seat', m, rod('x', y, ZC, 24, PX - 75, PX - 60), 'turn', AL, cut=[rod('x', y, ZC, 21, PX - 72, PX - 59), rod('x', y, ZC, 17, PX - 76, PX - 59)], kg=0.021)  # fmt: skip
    c.hold(seat, h, 'pressed in')
    f = c.add('Turret front plate', m, box(PX - 116, PX - 110, y - 45, y + 45, SLIDE + 16, ZC + 37.5), 'mill', ST, cut=[rod('x', y, ZC, 21, PX - 117, PX - 109)])  # fmt: skip
    for a in (-24, 24):
        for d in (-22, 18):
            c.screw('M4', 10, (PX - 116, y + a, ZC + d), (1, 0, 0), [f, h], sink=2)
    q = c.buy(
        'Turret pads',
        m,
        [rod('x', y + a, ZC + d, 4, PX - 120, PX - 116) for a in (-40, 40) for d in (-26, 30)],
        'bronze pads',
    )
    c.hold(q, f, 'glued into flat holes, then faced in one clamping')
    d_ = c.add('Turret disc', g, rod('x', y, ZC, RING, x - 20, x + 20), 'mill', ST, cut=[box(x - 21, x + 21, y + FLAT, y + RING + 1, ZC - RING - 1, ZC + RING + 1)], note='84 mm of its middle is relieved behind. The ring outside runs on four pads', kg=1.92)  # fmt: skip
    end = PX - 46.6
    s = c.add('Turret shaft', g, [rod('x', y, ZC, 21, x + 11, x + 19.5), rod('x', y, ZC, 10, x + 19.5, PX - 52.6), rod('x', y, ZC, 10, PX - 52.6, end)], 'turn', HARD, cut=[rod('x', y, ZC, 3, x + 10, end), rod('x', y, ZC, 6.15, end - 17.2, end + 1)], note='the wires of the touch probe run through it. Measure the slip ring before its bore is turned')  # fmt: skip
    c.names[d_]['cut'] += [
        rod('x', y, ZC, 3, x - 14, x + 21),
        rod('x', y, ZC, 21, x + 11, x + 21),
        rod('x', y, ZC, 42, x + 19.5, x + 21),
    ]
    for a in (45, 135, 225, 315):  # the flange lies in the disc: the front plate stands 4 mm behind it
        c.screw(
            'M5',
            12,
            (x + 19.5, y + 15.5 * math.cos(math.radians(a)), ZC + 15.5 * math.sin(math.radians(a))),
            (-1, 0, 0),
            [s, d_],
            sink=5,
        )
    ring = c.buy('Turret slip ring', g, rod('x', y, ZC, 6, end - 17, end), 'slip ring 6 wires', note='the disc turns by 300 degrees and no loop of cable has room')  # fmt: skip
    c.hold(ring, s, 'a drop of soft glue, so that it can be pulled out')
    tab = c.add('Slip ring tab', m, [box(PX - 60, PX - 43, y + 20.5, y + 28, ZC - 30, ZC + 30), box(PX - 45, PX - 43, y - 6, y + 28, ZC - 8, ZC + 12)], 'mill', AL,
                cut=[rod('x', y, ZC, 22, PX - 61, PX - 45), rod('x', y, ZC, 3.5, PX - 46, PX - 42), box(PX - 46, PX - 42, y - 3.5, y + 3.5, ZC - 9, ZC)],
                kg=0.023, note='holds the still half of the slip ring. Its wires leave downwards, because the spindle arm passes 3 mm away above the middle when the spindle stands upright')  # fmt: skip
    for d in (-25.5, 25.5):
        c.screw('M3', 25, (PX - 43, y + 24, ZC + d), (-1, 0, 0), [tab, h], sink=0)
    q = c.buy('Turret springs', g, [rod('x', y, ZC, 13, PX - 60, PX - 59.2, 10.2), rod('x', y, ZC, 20, PX - 59.2, PX - 52.6, 10.2)], 'disc springs 20', note='three of 40 x 20.4 x 1.5, one against the other, the first with its small end on the bearing, so that it does not rub on the outer ring. Each gives way by 0.2 mm under 800 N, calculated after DIN 2092')  # fmt: skip
    c.hold(q, s, 'pushed on, 800 N')
    q = c.buy('Turret nut', g, rod('x', y, ZC, 14, PX - 52.6, PX - 46.6, 10), 'shaft nut M20')
    c.hold(q, s, 'thread M20 x 1')
    for u in (-115, -72):
        p = c.buy('Turret bearing', m, rod('x', y, ZC, 21, PX + u, PX + u + 12, 10), 'bearing 6004')
        c.hold(p, h if u < -100 else seat, 'pressed in')
        c.hold(s, p, 'the springs pull it against the step' if u < -100 else 'the springs press on it')
    c.sleeve(
        'Turret sleeve',
        g,
        'x',
        (y, ZC),
        10.05,
        14,
        x + 19.5,
        PX - 115,
        s,
        'pushed on it, between the flange and the bearing',
    )
    w = c.buy('Turret wheel', g, rod('x', y, ZC, 22, PX - 88, PX - 76, 10), 'worm set 40:1')
    c.hold(w, s, 'key 5 x 5 x 12 DIN 6885 and retaining compound')
    xw, zw = PX - 82, ZC + 29.2  # the shaft of the motor stays beside the hole for the key
    b = c.add('Turret motor plate', m, [box(xw - 22, xw + 22, y - 35, y - 28, SLIDE + 16, zw + 21.5)], 'mill', AL, cut=[rod('y', xw, zw, 11.2, y - 36, y - 27)])  # fmt: skip
    for a in (-16, 16):
        c.screw('M4', 25, (xw + a, y - 31.5, SLIDE), (0, 0, 1), [slide, b], sink=4)
    mo = c.motor('Turret motor', m, 'M42', 'y', (xw, zw), y - 35, 1)
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 8, (xw + a, y - 28, zw + d), (0, -1, 0), [b, mo], sink=3)
    k = c.buy('Turret worm', m, rod('y', xw, zw, 6.5, y - 24, y + 20, 2.5), 'worm of the set')
    c.hold(k, mo, 'pinned on the shaft')
    e = c.buy('Turret lock', m, [box(PX - 116, PX - 84, y - 14, y + 14, ZC + 37.5, ZC + 65), rod('x', y, ZC + 50, 4, PX - 119.5, PX - 116)], 'lock solenoid', note='its pin goes into a hole of the disc')  # fmt: skip
    c.hold(e, h, 'two M4 into the block on the housing')

    def fix(
        tool, size, a, b
    ):  # set screw in the disc, its place from the rim or from the front, so that a key reaches it
        q = c.buy('Set screw', g, ('rod', *a, *b, float(size[1:]) / 2, 0), f'set screw {size}x5')
        c.names[d_]['cut'].append(('rod', *a, *b, float(size[1:]) / 2, 0))
        c.hold(q, d_, f'thread {size}, a drop of thread lock of low strength')
        c.hold(q, tool, 'presses on a flat')

    for i, name in enumerate(STATIONS):
        w = math.radians(60 * i)  # 0 points at the work

        def at(rad, dx):
            return (x + dx, y + rad * math.cos(w), ZC + rad * math.sin(w))

        if name in ('turn', 'thread'):
            a, b = at(40, SHANK), at(REACH, SHANK)
            q = c.add(f'Tool {name}', g, [('rod', *a, *b, 6, 0), *(('rod', *at(REACH - 6, d), *at(REACH, d), 2.5, 0) for d in (-20.5, -16.5))], 'buy', HARD, item='tool holder', kg=0.05)  # fmt: skip
            c.names[d_]['cut'].append(('rod', *a, *b, 6.05, 0))
            c.hold(q, d_, 'Ø12 in its bore, held by two set screws')
            for rad in (46, 55):
                fix(q, 'M5', at(rad, -20), at(rad, SHANK - 6))
        elif name in ('drill', 'bore'):
            a = at(DRILL, 0)
            q = c.buy(f'Tool {name}', g, [rod('x', a[1], a[2], 5.5, x - 50, x + 20), rod('x', a[1], a[2], 2 if name == 'drill' else 4, x - 70, x - 50)], 'drill sleeve' if name == 'drill' else 'boring bar')  # fmt: skip
            c.names[d_]['cut'].append(rod('x', a[1], a[2], 5.55, x - 21, x + 21))
            c.hold(q, d_, 'Ø11 in its bore, held by two set screws')
            for d in (-10, 10):
                fix(q, 'M4', at(RING - 0.1, d), at(DRILL + 5.5, d))
        elif name == 'probe':
            a, b = at(42, SHANK), at(REACH - 4, SHANK)
            q = c.add('Touch probe', g, [('rod', *a, *b, 6, 0), ('rod', *b, *at(REACH, SHANK), 1.5, 0)], 'buy', AL, item='touch probe', kg=0.05, note='for turned parts')  # fmt: skip
            c.names[d_]['cut'] += [
                ('rod', *a, *b, 6.05, 0),
                ('rod', x + SHANK, y, ZC, *a, 2, 0),
            ]  # its wires go to the middle
            c.hold(q, d_, 'Ø12 in its bore, held by one set screw')
            fix(q, 'M5', at(50, -20), at(50, SHANK - 6))
    c.axis('Turret', g, m, 'turn', (1, 0, 0), (0, y, ZC), -185, 125, 0, 'M42', 9.0, 'six places. The free one faces the work while the wheel is at work. A slip ring takes the wires of the probe', eff=0.35, speed=60, accel=120)  # fmt: skip


def rest(c, car):
    """Holds a thin shaft against the wheel and from below. Hangs on the carriage, so it is always beside the wheel."""
    m, g = 'Z', 'Rest'
    arm = c.add('Rest arm', m, box(PX + 46, PX + 82, 420, 836, TOP - 20, TOP), 'bar', ST, cut=[box(PX + 45, PX + 53, 621, 656, TOP - 0.5, TOP + 1)], note='flat bar 36 x 20 under the right prong. The motor of the rest reaches over a pocket 0.5 deep')  # fmt: skip
    for y in (440, 480, 530):
        c.screw('M6', 30, (PX + 49.5 + 1.5, y, TOP - 20), (0, 0, 1), [arm, car], sink=0)
    b = c.add('Rest base', m, [box(PX - 20, PX + 82, 655, 836, TOP, TOP + 14)], 'mill', AL)
    for y in (670, 730, 790):
        c.screw('M5', 25, (PX + 64, y, TOP + 14), (0, 0, -1), [b, arm], sink=5)
    r = c.buy('Rest rail', m, box(PX - 12, PX, 656, 834, TOP + 14, TOP + 22), 'rail MGN12')
    for k in range(7):
        c.screw('M3', 10, (PX - 6, 670 + 25 * k, TOP + 22), (0, 0, -1), [r, b], sink=4.5)
    q = c.buy('Rest block', g, box(PX - 19.5, PX + 7.5, 656, 701.4, TOP + 17, TOP + 27), 'block MGN12H', cut=box(PX - 12.3, PX + 0.3, 655, 703, TOP + 16, TOP + 22.4))  # fmt: skip
    c.hold(q, r, 'runs on it')
    s = c.add('Rest slide', g, [box(PX - 20.5, PX + 48, 656, 706, TOP + 27, TOP + 37), box(PX - 20.5, PX + 7.5, 640, 656, TOP + 27, ZC + 14)], 'mill', AL)  # fmt: skip
    for a in (-16, 4):
        for d in (-10, 10):
            c.screw('M3', 10, (PX + a, 678.7 + d, TOP + 37), (0, 0, -1), [s, q], sink=3.4)
    f = c.add('Rest fork', g, [box(PX - 8, PX + 8, 565, 640, ZC - 4, ZC + 12), box(PX - 8, PX + 8, 572, 640, ZC - 18, ZC - 4), box(PX - 8, PX + 8, 557, 572, ZC - 18, ZC - 5)], 'mill', 'brass', note='bronze pads, set for 8 or 10 mm with two screws, or an exchange fork')  # fmt: skip
    for z in (ZC - 12, ZC + 6):
        c.screw('M4', 30, (PX, 656, z), (0, -1, 0), [s, f], sink=0)
    x, z = PX + 30, TOP + 27 - 2
    h = c.add('Rest nut', g, box(x - 9, x + 9, 670, 698, TOP + 15, TOP + 27), 'cast', AL, cut=[rod('y', x, TOP + 21, 4.1, 669, 699)], note='own nut, cast round its screw')  # fmt: skip
    for y in (674, 690):
        c.screw('M3', 16, (x + 6.5, y, TOP + 37), (0, 0, -1), [s, h], sink=4)
    z = TOP + 21
    # the motor stands before the base and looks away from the work
    w = c.add('Rest motor plate', m, [box(x - 22, x + 22, 649, 655, TOP + 0.5, TOP + 44), box(x - 30, x + 30, 649, 655, TOP + 0.5, TOP + 13)], 'mill', AL, cut=[rod('y', x, z, 11.2, 648, 656)])  # fmt: skip
    for a in (-26, 26):  # beside the motor
        c.screw('M3', 16, (x + a, 649, TOP + 6.5), (0, 1, 0), [w, b], sink=0)
    mo = c.motor('Rest motor', m, 'M42P', 'y', (x, z), 649, 1, shaft=12.3, note='Under a cover against coolant')
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):  # before the plate is fixed
            c.screw('M3', 6, (x + a, 655, z + d), (0, -1, 0), [w, mo], sink=3)
    # rigid, because only the motor holds the screw. There is no room for a bought coupling of 19 x 19
    k = c.add('Rest coupling', m, rod('y', x, z, 6, 656, 667.5), 'turn', HARD, cut=[rod('y', x, z, 2.5, 655, 661.5), rod('y', x, z, 4, 661.5, 668)], note='both bores in one clamping: Ø5 H7 for the motor, Ø8 H7 for the screw')  # fmt: skip
    c.hold(k, mo, 'pushed on the shaft with retaining compound')
    p = c.buy('Rest screw', m, [rod('y', x, z, 4, 661.5, 830)], 'own screw 8 x 2', note='6 mm of its end turned to Ø8 h6 without thread')  # fmt: skip
    c.hold(p, k, 'pushed into it with retaining compound, the bearings of the motor hold it')
    c.hold(h, p, 'runs on it')
    # gauge: two spring fingers above and below the shaft
    e = c.add('Gauge', g, [box(PX + 9, PX + 15, 556, 650, ZC + 5, ZC + 11), box(PX + 9, PX + 15, 556, 650, ZC - 11, ZC - 5), box(PX + 7.5, PX + 22, 640, 664, ZC - 26, ZC + 14)], 'buy', AL, item='diameter gauge', kg=0.12,
              note='own body with leaf springs, two small inductive probes. Shows the diameter while the wheel cuts')  # fmt: skip
    for d in (-20, -3):  # beside the screws of the fork
        c.screw('M4', 20, (PX + 22, 648, ZC + d), (-1, 0, 0), [e, s], sink=4)
    c.axis(
        'Rest',
        g,
        m,
        'slide',
        (0, 1, 0),
        (0, 0, 0),
        0,
        126,
        0,
        'M42P',
        2.0,
        'fork of the rest, with the gauge',
        speed=40,
        accel=400,
    )


def headstock(c, con):
    """Spindle for collets up to 26 mm. A belt 4:1 from an M60F turns it, and holds it like an axis."""
    g, w = 'base', 'C'
    ZM = ZC + 99.4  # the motor: 119 teeth of 3 mm run round 20 and 80 teeth at this distance
    x0, x1, y0, y1 = 4500.0, 4645.0, YC - 70, YC + 70
    seat = c.add('Head seat', g, box(4495, 4650, y0 - 5, y1 + 5, 1516, 1531), 'mill', ST, note='plate 15 mm, welded to the console and milled')  # fmt: skip
    c.hold(seat, con, 'welded')
    base = c.add('Head base', g, box(x0, x1, y0, y1, 1531, 1546), 'mill', AL)
    for x in (4545, 4595):
        for y in (y0 + 18, y1 - 18):  # a key passes beside the sides
            c.screw('M6', 20, (x, y, 1546), (0, 0, -1), [base, seat], sink=6)
    front = c.add('Head plate front', g, box(4609, x1, y0, y1, 1546, 1722), 'mill', AL, cut=[rod('x', YC, ZC, 40, 4608, 4642), rod('x', YC, ZC, 33, 4641, x1 + 1)])  # fmt: skip
    rear = c.add('Head plate rear', g, [box(x0, 4528, y0, y1, 1546, 1722), box(x0, x0 + 8, YC - 40, YC + 40, 1722, 1790)], 'mill', AL,
                 cut=[rod('x', YC, ZC, 40, 4499, 4527), rod('x', YC, ZC, 36, 4526, 4529), rod('x', YC, ZM, 12, 4499, 4509)])  # fmt: skip
    for q, x in ((front, 4627), (rear, 4514)):
        for y in (y0 + 20, YC - 20, YC + 20, y1 - 20):
            c.screw('M6', 40, (x, y, 1531), (0, 0, 1), [base, q], sink=6)
    for y in (y0, y1 - 10):
        s = c.add('Head side', g, box(4528, 4609, y, y + 10, 1546, 1722), 'mill', AL)
        for z in (1575, 1630, 1700):
            c.screw('M4', 45, (4645, y + 5, z), (-1, 0, 0), [front, s], sink=5)
            c.screw('M4', 40, (4500, y + 5, z), (1, 0, 0), [rear, s], sink=2)
    sp = c.add('Work spindle', w, [rod('x', YC, ZC, 24, 4466, 4497), rod('x', YC, ZC, 25, 4497, 4642), rod('x', YC, ZC, 32, 4642, 4650), rod('x', YC, ZC, 25, 4650, 4690)], 'turn', HARD, cut=rod('x', YC, ZC, 13.5, 4465, 4691),
               note='bore of 27 mm for bars. Turned on the used lathe, the cone for collets ground on the cell itself')  # fmt: skip
    for u, n, on in (
        (4610, 'bearing 7010 P5', front),
        (4626, 'bearing 7010 P5', front),
        (4508, 'bearing 6010', rear),
    ):
        p = c.buy('Work spindle bearing', g, rod('x', YC, ZC, 40, u, u + 16, 25), n)
        c.hold(p, on, 'pressed in' if on == front else 'slides in its bore when the spindle gets warm')
        c.hold(sp, p, 'between its collar and the nut at the rear')
    # The cover stands behind, because the turret passes 2 mm in front of the plate
    q = c.add('Head cover', g, [rod('x', YC, ZC, 50, 4604, 4609), rod('x', YC, ZC, 39.9, 4609, 4610)], 'turn', AL, cut=rod('x', YC, ZC, 33, 4603, 4611),
              note='its collar presses on the outer ring. Skim the flange until 0.02 to 0.05 mm of air stay under it. Screwed on before the head is put together')  # fmt: skip
    for i in range(4):
        turn = math.radians(45 + 90 * i)
        c.screw('M4', 12, (4604, YC + 45 * math.cos(turn), ZC + 45 * math.sin(turn)), (1, 0, 0), [q, front], sink=3)
    c.sleeve(
        'Work spindle tube',
        w,
        'x',
        (YC, ZC),
        25.05,
        29,
        4524,
        4610,
        sp,
        'pushed on it from the rear, the nut presses it on the front bearings',
        note='both faces ground in one clamping',
    )
    q = c.buy('Work spindle nut', w, rod('x', YC, ZC, 35, 4497, 4508, 25), 'spindle nut M50 x 1.5')
    c.hold(q, sp, 'thread M50 x 1.5, 60 Nm with a hook, locked by its washer')
    n = c.buy(
        'Collet nut', w, rod('x', YC, ZC, 31.5, 4676, XN, 13.5), 'collet nut ER40', cut=rod('x', YC, ZC, 25, 4675, 4690)
    )
    c.hold(n, sp, 'thread M50 x 1.5, pulled with 170 Nm on the collet')
    p = c.buy('Work pulley', w, rod('x', YC, ZC, 38, 4472, 4492, 24), 'pulley GT3 80', note='sold with a bore of 8 mm. Turn it out to 48 H7 and glue it to the spindle')  # fmt: skip
    c.hold(p, sp, 'glued with retaining compound')
    m = c.motor('Work motor', g, 'M60F', 'x', (YC, ZM), 4508, -1, note='push it up until the belt gives way by 2 mm under 5 N of a finger, then turn its screws')  # fmt: skip
    for a in (-15.6, 15.6):
        for d in (-15.6, 15.6):
            c.screw('M4', 12, (4500, YC + a, ZM + d), (1, 0, 0), [rear, m])

    q = c.buy('Motor pulley', g, rod('x', YC, ZM, 9.5, 4472, 4492, 7), 'pulley GT3 20')
    c.hold(q, m, 'clamped')
    b = c.buy('Work belt', g, box(4477, 4487, YC - 9, YC + 9, 1700, 1746), 'belt GT3 9 mm', note='357 mm long, 119 teeth of 3 mm. Drawn as the space between the pulleys')  # fmt: skip
    c.hold(b, q, 'runs on it')
    c.axis('C', w, g, 'turn', (1, 0, 0), (0, YC, ZC), -1e6, 1e6, 0, 'M60F', 90.0, 'work, up to 3000 rpm, and an axis for threads', gear=4.0, speed=18000, accel=36000)  # fmt: skip


def tail(c, end):
    """Fixed centre on a long snout. A belt moves the tail to the length of the work, a spring presses."""
    g, m = 'base', 'Tail'
    x0, x1 = TT + 205, TT + 305  # so far back that the grinding spindle passes when it dresses beside the shortest work
    p = c.add('Tail plate', m, box(x0, x1, 90, 400, TOP, DECK), 'mill', ST)
    for y in RAILS:
        q = block(c, 'Tail block', m, x0 + 50, y, TOP, 77.5, 44, 25.4, 'block HGH20CA', 'x', '-z', y)
        for a in (-18, 18):
            for d in (-16, 16):
                c.screw('M5', 20, (x0 + 50 + a, y + d, DECK), (0, 0, -1), [p, q], sink=5.8)
        c.hold(q, 'Bed rail' if y == RAILS[0] else 'Bed rail 2', 'runs on it')
    b = c.add('Tail body', m, box(x0, x1, 250, 600, DECK, DECK + 120), 'bar', ST, cut=[box(x0 + 6, x1 - 6, 249, 601, DECK + 6, DECK + 114)], note='tube 120 x 100 x 6')  # fmt: skip
    f = c.add('Tail filling', m, box(x0 + 6, x1 - 6, 250, 600, DECK + 6, DECK + 114), 'cast', 'mineral')
    c.hold(b, p, 'welded, then milled')
    c.hold(f, b, 'cast in')
    s = c.add('Snout', m, rod('x', YC, ZC, 20, TT + 16, x1, 9), 'turn', HARD, note='bored in line with the work spindle by the cell itself')  # fmt: skip
    for q in (b, f):
        c.names[q]['cut'].append(rod('x', YC, ZC, 20.02, x0 - 1, x1 + 1))
    c.hold(s, b, 'glued in, in line with the headstock')
    nose = [rod('x', YC, ZC, r, TT + a, TT + b) for r, a, b in ((1.5, 0, 2.6), (3, 2.6, 5.2), (4.5, 5.2, 7.8), (6.1, 7.8, 26))]  # fmt: skip
    c.buy('Tail centre', m, nose + [rod('x', YC, ZC, r, TT + a, TT + b) for r, a, b in MORSE], 'fixed centre', note='carbide tip, cone MT1. Push it out from behind through the bore of its quill')  # fmt: skip
    # the diamond shapes the large wheel. The small wheel has its own prism on the beam for units
    u = TT + DRESS
    k = c.add('Dresser holder', m, [box(u - 7, u + 7, 514, 567, ZC - 58, ZC - 48), box(u - 7, u + 7, 546, 567, ZC - 48, ZC - 18)], 'mill', ST, cut=[rod('x', YC, ZC, 20.02, u - 8, u + 8)])  # fmt: skip
    c.names[k]['cut'].append(rod('y', u, ZC - 53, 3, 513, 526.5))
    d = c.buy('Diamond', m, [rod('y', u, ZC - 53, 3, 505, 526)], 'diamond dresser')
    c.hold(d, k, 'thread M6, a drop of thread lock of low strength')
    c.screw('M5', 40, (u, YC, ZC - 58), (0, 0, 1), [k, s], sink=5)  # it ends 2 mm before the bore of the centre
    # belt
    yb, zb = 180.0, 1541.5
    x = BED[1] + 12
    xp = x + 33  # shaft of the gearbox: it hangs free of the bracket
    e = c.add('Belt bracket', g, [box(x, x + 56, yb - 24, yb + 24, 1508, 1516), box(x, x + 10, yb - 24, yb + 24, 1470, 1508)], 'mill', AL, cut=[rod('z', xp, yb, 11.2, 1507, 1517)])  # fmt: skip
    for y in (yb - 15, yb + 15):
        c.screw('M5', 16, (x + 10, y, 1498), (-1, 0, 0), [e, end], sink=5)
    n = c.buy('Tail gearbox', g, [box(xp - 21.2, xp + 21.2, yb - 21.2, yb + 21.2, 1460, 1507.9), rod('z', xp, yb, 4, 1507.9, 1538)], 'planetary gearbox 10:1')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 12, (xp + a, yb + d, 1516), (0, 0, -1), [e, n])
    mo = c.motor('Tail motor', g, 'M42', 'z', (xp, yb), 1460, 1, shaft=0)
    c.hold(mo, n, 'four M3')
    q = c.buy('Tail pulley', g, rod('z', xp, yb, 12, 1518, 1538, 4), 'pulley GT3 24')
    c.hold(q, n, 'clamped')
    i = c.buy('Tail idler', g, rod('z', 4652, yb, 12, 1518, 1538, 4), 'pulley GT3 24')
    a = c.add(
        'Idler pin',
        g,
        [rod('z', 4652, yb, 4, 1516, 1542), rod('z', 4652, yb, 3, 1510, 1516)],
        'turn',
        HARD,
        note='two flats of 7 mm at its upper end for a key',
    )
    c.names['Bed']['cut'].append(rod('z', 4652, yb, 3, 1509, 1517))
    c.hold(a, 'Bed', 'thread M6 through the wall of the tube, with thread lock of high strength')
    c.hold(i, a, 'two small ball bearings inside')
    for y in (yb - 13, yb + 12):
        v = c.buy('Tail belt', g, box(4652, xp, y, y + 1, 1524, 1533), 'belt GT3 long')
        c.hold(v, q, 'runs on it')
    # one piece with a slot for the belt from above. Two screws over the belt close it
    k = c.add('Belt clamp', m, [box(x0 + 30, x0 + 70, yb + 14, yb + 26, 1518.5, TOP), box(x0 + 30, x0 + 70, yb + 9, yb + 14, 1518.5, 1543)], 'mill', AL, cut=[box(x0 + 29, x0 + 71, yb + 11.9, yb + 14, 1523, 1544)])  # fmt: skip
    for d in (38, 62):
        c.screw('M3', 12, (x0 + d, yb + 9, 1538.5), (0, 1, 0), [k])
    c.hold(v, k, 'clamped in the slot')
    for d in (38, 62):
        c.screw('M4', 30, (x0 + d, yb + 20, DECK), (0, 0, -1), [p, k], sink=8)
    c.axis('Tail', m, g, 'slide', (1, 0, 0), (0, 0, 0), -580, 0, 0, 'M42', 7.2, 'to the length of the work', gear=10.0, speed=60, accel=300)  # fmt: skip


def supply(c, tray):
    """Coolant, mist, current and housing."""
    g = 'base'
    pan = c.add(
        'Pan',
        g,
        [box(4676, 5746, 422, 640, 1448, 1450), box(4724, 5396, 640, 650, 1448, 1450)],
        'sheet',
        SHEET,
        note='drawn flat. Bent, it slopes by 2 degrees to the tank',
    )
    for x in (4760, 5660):
        q = c.add('Pan foot', g, box(x - 8, x + 16, 395, 442, 1430, 1448), 'bar', AL)
        c.screw('M4', 45, (x, 442, 1439), (0, -1, 0), [q, 'Bed'], sink=8)  # it ends flush in the wall of the tube
        c.screw('M4', 10, (x + 10, 431, 1450), (0, 0, -1), [pan, q])
    k = c.add('Coolant tank', g, box(4720, 5400, 640, 850, 1388, 1450), 'sheet', SHEET, cut=[box(4722, 5398, 642, 848, 1390, 1451), box(4722, 5398, 639, 643, 1440.5, 1451)], note='8 litres at 60 mm, water with 4 % of synthetic concentrate')  # fmt: skip
    c.hold(k, tray, 'stands on it, comes out to the aisle when the front is off')
    p, at = c.pump('Coolant pump', g, (5466, 735, 1419), '+x', '+z', note='One of two side by side for the wheel, 1,400 rpm. Together they give 2.3 litres a minute through the filter and the nozzle. The first 300 mm of hose behind it have to be the soft one of silicone 6 x 9')
    # one bracket for both pumps: 44 mm from one to the other leave 4 mm between them. The second pump comes at the end, see more_pumps()
    q = c.add('Pump bracket', g, [box(5430, 5472, 662, 764, 1394, 1396), box(5430, 5472, 660, 662, 1386, 1396), box(5430, 5472, 764, 766, 1386, 1396), box(5430, 5472, 644, 660, 1386, 1388), box(5430, 5472, 766, 782, 1386, 1388)], 'sheet', AL, cut=[rod('z', 5447.8, y, 6, 1393, 1397) for y in (735, 691)], note='folded from 2 mm, carries both pumps. The holes in its middle let coolant of a torn diaphragm drip into the tray')  # fmt: skip
    c.pump_screws(p, at, q, 12, 2)
    # A person unscrews its bowl downwards and takes it out to the aisle with the cartridge in it
    xf, yf = 5826.5, 776  # in the middle between two webs of the shelf, which leave 139 mm
    f = c.buy('Coolant filter', g, [rod('z', xf, yf, 65, 1512, 1812), box(xf - 40, xf + 40, 705, 740, 1772, 1802)], 'coolant filter', note='housing of 10 inch with a cartridge of 20 um')  # fmt: skip
    back = c.add('Filter bracket', g, box(xf - 60, xf + 60, 697, 705, 1386, 1806), 'sheet', AL)
    q = c.add('Filter foot', g, box(xf - 60, xf + 60, 705, 745, 1386, 1394), 'sheet', AL)
    c.hold(back, q, 'welded')
    for x in (xf - 40, xf + 40):
        i = c.buy('Filter stud', g, rod('z', x, 725, 3, 1384, 1402), 'clinch stud M6x16')
        c.names[tray]['cut'].append(rod('z', x, 725, 3, 1383, 1387))
        c.hold(i, tray, 'pressed in from below, its head flush and sealed')
        n = c.buy('Filter nut', g, rod('z', x, 725, 6, 1394, 1400, 3), 'nut M6')
        c.hold(n, i, 'thread M6, with a washer')
    c.through(q, 'M6', 'z', [(xf - 40, 725), (xf + 40, 725)], 1385, 1395)
    c.hold(q, tray, 'stands on it, its two studs pull it down')
    for x in (xf - 25, xf + 25):
        c.screw('M6', 20, (x, 697, 1787), (0, 1, 0), [back, f], sink=0)
    r = c.buy('Radiator', g, box(5600, 5720, 690, 718, 1390, 1510), 'radiator 120 mm')
    v = c.motor('Radiator fan', g, 'M36', 'y', (5660, 1450), 744, -1, item='M36F')
    c.hold(r, tray, 'on foam rubber')
    cab = c.cabinet(
        'Cabinet',
        g,
        FOLDED,
        -1,
        [box(4440, 4443, 75, 135, 1690, 1790)],
        note='drives, bus, supplies 48 V, stop relay. A rubber edge round its opening, which stands in line with the one in the housing. All cables from outside come up into it from below. Close its open corners with sealant, then paint it. Its tightness against dust and water is not tested',
    )
    # dry air against the coolant. All of it stands still beside the cabinet, only one hose of 4 mm goes to the spindle
    i = c.buy('Seal air set', g, box(4350, 4422, 760, 822, 1420, 1500), 'seal air set', note='filter with regulator, set to 3 bar, a throttle that leaves 0.1 bar in the spindle. Its hose comes from the tank of the motor cell. Its size is an assumption')  # fmt: skip
    c.hold(i, cab, 'its holder is screwed to the wall of the cabinet')
    v = c.add('Seal air valve', g, box(4366, 4406, 762, 800, 1500, 1555), 'buy', 'valve 24 V 5 mm hose', kg=0.1, note='between regulator and throttle. Its price stands with the wiring. Its size is an assumption')  # fmt: skip
    c.hold(v, i, 'screwed into it')
    s = c.add('Seal air switch', g, box(4372.5, 4399.5, 765, 792, 1555, 1620), 'buy', 'pressure switch G1/4', kg=0.1, note='in a tee between valve and throttle, set to 2 bar. Its price stands with the wiring. Its size is an assumption')  # fmt: skip
    c.hold(s, v, 'in its tee G1/4')
    # The shelf above leaves 7 mm over the roof. So the roof slides in from the aisle on the folded edges of three walls, and the front with its four screws holds it
    for n, s in (('left', [box(4446, 4448, 43.5, 859.5, 1386, 1822), box(4448, 4462, 60, 840, 1820, 1822)]), ('right', [box(5940, 5942, 43.5, 859.5, 1386, 1822), box(5926, 5940, 60, 840, 1820, 1822)]),
                 ('back', [box(4446, 5942, 42, 43.5, 1386, 1822), box(4448, 4449.5, 43.5, 57.5, 1450, 1800), box(5938.5, 5940, 43.5, 57.5, 1450, 1800), box(4470, 5918, 43.5, 57.5, 1820.5, 1822)]),
                 ('roof', [box(4446, 5942, 42, 861, 1822, 1823.5), *(box(a, b, 858, 859.5, 1808, 1822) for a, b in ((4470, 4790), (4935, 5040), (5180, 5285), (5425, 5750)))]),
                 ('front', box(4446, 5942, 859.5, 861, 1386, 1822))):  # fmt: skip
        cut = [box(x + 3, x + 170, 859, 862, 1450, 1800) for x in (4779, 5024, 5269)] if n == 'front' else []
        if n == 'front':  # window in front of the coolant filter
            cut.append(box(xf - 67, xf + 67, 859, 862, 1478, 1800))
        q = c.add(f'Housing {n}', g, s, 'sheet', SHEET, cut=cut, note='sheet, holds the pieces of a burst wheel' if n == 'front' else 'sheet')  # fmt: skip
        if n in ('left', 'right', 'back'):
            c.hold(q, tray, 'stands inside its rim, sealed with silicone')
        if n == 'roof':
            for w in ('left', 'right', 'back'):
                c.hold(q, f'Housing {w}', 'lies on its folded edge with its weight, a strip of felt 2 mm wide between')
        if n == 'front':

            def nut(on, z, y, xs):
                """The front comes off without a second person inside: every screw ends in a rivet nut."""
                for x in xs:
                    i = c.buy('Front nut', g, rod('y', x, z, 3, y - 10, y), 'rivet nut M4')
                    c.names[on]['cut'].append(rod('y', x, z, 3, y - 2, y + 0.1))
                    c.hold(i, on, 'squeezed into its hole of 6 mm')
                    c.screw('M4', 10, (x, 863 if on == q else 861, z), (0, -1, 0), [tray if on == q else q, i])

            nut(q, 1436, 861, (4560, 4650, 4805, 5050, 5295, 5560, 5830))
            nut('Housing roof', 1814, 859.5, (4560, 4660, 5560, 5660))
            c.hold(q, tray, 'stands inside its rim')
            for x in (4779, 5024, 5269):
                d = c.buy('Hatch', g, box(x + 3.5, x + 169.5, 857.5, 862.5, 1450.5, 1799.5), 'hatch with lock')
                m = x + 86.5  # it swings up between two posts of the shelf. Hinge as in the gauge cell
                s = c.buy('Hatch hinge', g, box(m - 60, m + 60, 862.5, 864.5, 1790.75, 1810.75), 'hatch hinge')
                e = c.add('Hinge strip', g, box(m - 60, m + 60, 861, 862.5, 1802, 1812), 'sheet', SHEET)
                i = c.add('Hinge bar', g, box(m - 60, m + 60, 851.5, 859.5, 1802, 1812), 'bar', AL)
                o = c.add('Hinge plate', g, box(m - 60, m + 60, 851.5, 857.5, 1789.5, 1799), 'bar', AL)
                for u in (m - 50, m - 18, m + 18, m + 50):
                    c.screw('M3', 12, (u, 864.5, 1807), (0, -1, 0), [s, e, q, i])
                    c.screw('M3', 12, (u, 864.5, 1794.5), (0, -1, 0), [s, d, o])
                # The rest passes above 1546 and leaves no room there. So the lock lies in the lower edge of the opening, over the tank
                k = Place((x + 213, 820, 1460), '-x', '+y', '+z')
                leg = box(x + 58, x + 213, 851.5, 859.5, 1400, 1449.5)
                hatch_lock(
                    c,
                    'Hatch lock',
                    k,
                    g,
                    leg,
                    q,
                    SHEET,
                    d,
                    g,
                    37.5,
                    ('Hatch key bar', k.box(173.7, 193.7, 42.5, 52.5, 6.5, 46.5), 20),
                    shelf=box(x + 58, x + 213, 799, 856, 1449.5, 1459.5),
                )
            # The heads lie inside: outside stand the cabinet, the posts and the wall of the hall
            c.rivets('Rivets tray', g, 'Housing left', tray, 'x', [(y, 1436) for y in (52, 775, 830)], 4448, -1, 4)
            c.rivets(
                'Rivets tray', g, 'Housing right', tray, 'x', [(y, 1436) for y in (100, 300, 500, 670, 820)], 5940, 1, 4
            )
            c.rivets(
                'Rivets tray',
                g,
                'Housing back',
                tray,
                'y',
                [(x, 1436) for x in (4600, 4850, 5100, 5350, 5600, 5830)],
                43.5,
                -1,
                3.5,
            )
            c.rivets(
                'Rivets back',
                g,
                'Housing back',
                'Housing left',
                'x',
                [(51, z) for z in (1470, 1575, 1680, 1785)],
                4449.5,
                -1,
                3.5,
            )
            c.rivets(
                'Rivets back',
                g,
                'Housing back',
                'Housing right',
                'x',
                [(51, z) for z in (1470, 1575, 1680, 1785)],
                5938.5,
                1,
                3.5,
            )
            # a guard with screws and not a hatch: nobody has to come here while the cell works
            w = c.add('Housing filter cover', g, box(xf - 69, xf + 69, 861, 863, 1456, 1820), 'sheet', SHEET, note='its screws stay in it')  # fmt: skip
            for z in (1468, 1808):
                i = c.add('Filter cover bar', g, box(xf - 66, xf + 66, 851.5, 859.5, z - 8, z + 8), 'bar', AL)
                for x in (xf - 50, xf, xf + 50):
                    c.screw('M4', 10, (x, 863, z), (0, -1, 0), [w, q, i])


def last(c, tray):
    """Small parts drawn after all others, so that no other part got a new number: shroud and feet of the radiator, feet of the cabinet."""
    g = 'base'
    c.shroud(g, 'Radiator', 'Radiator fan', 5660, 718, 1450, [(u, w) for u in (-52.5, 52.5) for w in (-52.5, 52.5)])
    for x in (5607.5, 5712.5):
        q = c.add('Radiator bracket', g, [box(x - 7.5, x + 7.5, 688, 690, 1386, 1404), box(x - 7.5, x + 7.5, 664, 690, 1386, 1388)], 'sheet', AL, note='folded from 2 mm')  # fmt: skip
        c.screw('M3', 8, (x, 688, 1397.5), (0, 1, 0), [q, 'Radiator'])
        i = c.buy('Radiator stud', g, rod('z', x, 674, 2, 1384, 1398), 'clinch stud M4x12')
        c.names[tray]['cut'].append(rod('z', x, 674, 2, 1383, 1387))
        c.hold(i, tray, 'pressed in from below, its head flush and sealed')
        n = c.buy('Radiator nut', g, rod('z', x, 674, 4, 1388, 1391.2, 2), 'nut M4')
        c.hold(n, i, 'thread M4, with a washer')
        c.through(q, 'M4', 'z', [(x, 674)], 1385, 1389)
        c.hold(q, tray, 'stands on it, its stud pulls it down')
    q = 'Pump bracket'
    for y in (652, 774):
        i = c.buy('Pump stud', g, rod('z', 5451, y, 2, 1384, 1398), 'clinch stud M4x12')
        c.names[tray]['cut'].append(rod('z', 5451, y, 2, 1383, 1387))
        c.hold(i, tray, 'pressed in from below, its head flush and sealed')
        n = c.buy('Pump nut', g, rod('z', 5451, y, 4, 1388, 1391.2, 2), 'nut M4')
        c.hold(n, i, 'thread M4, with a washer')
    c.through(q, 'M4', 'z', [(5451, 652), (5451, 774)], 1385, 1389)
    c.hold(q, tray, 'stands on it, its two studs pull it down')
    # over the rim of the tank and down into the coolant
    h = c.buy('Suction hose', g, [rod('x', 737, 1459.9, 4.5, 5380.5, 5410.5), rod('z', 5380.5, 737, 4.5, 1400, 1459.9)], 'silicone hose 6 x 9', note='100 mm at most, with a sieve of 0.5 mm at its lower end. Lift it out before the tank comes out')
    c.hold(h, 'Coolant pump', 'pushed on its hose tail')
    for x in (4342, 4434):
        q = c.add('Cabinet foot', g, box(x - 8, x + 8, 42, 790, 1384, 1400), 'bar', AL, note='flat bar 16 x 16')
        c.through(q, 'M6', 'z', [(x, 50), (x, 778)], 1383, 1401, head=(1393, 1401))
        c.hold(q, 'shelf', 'two M6 into the shelf panel')
        for y in (200, 620):  # from inside, before the plate comes in
            c.screw('M6', 16, (x, y, 1401.5), (0, 0, -1), ['Cabinet', q], sink=0)


def more_pumps(c, tray):
    """Grinding the ways of our linear units puts 222 W into the coolant: one pump gives 1.4 litres a minute, 2.3 are needed. So two of them feed the wheel, and the tools
    of the turret have a pump of their own: no valve has to divide the coolant. Last of all parts, so that no other one got a new number."""
    g, soft = 'base', '100 mm at most, with a sieve of 0.5 mm at its lower end. Lift it out before the tank comes out'
    p, at = c.pump('Coolant pump', g, (5466, 691, 1419), '+x', '+z', note='The second one for the wheel. Both hoses meet in front of the filter. Its tongues of rubber let nothing back, so there is no other valve')
    c.pump_screws(p, at, 'Pump bracket', 12, 2)
    h = c.buy('Suction hose', g, [rod('x', 693, 1459.9, 4.5, 5380.5, 5410.5), rod('z', 5380.5, 693, 4.5, 1400, 1459.9)], 'silicone hose 6 x 9', note=soft)
    c.hold(h, p, 'pushed on its hose tail')
    p, at = c.pump('Tool coolant pump', g, (4654, 735, 1419), '-x', '+z', note='For the tools of the turret alone, 1,400 rpm, without a filter. The first 300 mm of hose behind it have to be the soft one of silicone 6 x 9')
    q = c.add('Tool pump bracket', g, [box(4648, 4690, 706, 764, 1394, 1396), box(4648, 4690, 704, 706, 1386, 1396), box(4648, 4690, 764, 766, 1386, 1396), box(4648, 4690, 688, 704, 1386, 1388), box(4648, 4690, 766, 782, 1386, 1388)], 'sheet', AL, cut=rod('z', 4672.2, 735, 6, 1393, 1397), note='folded from 2 mm. The hole in its middle lets coolant of a torn diaphragm drip into the tray')  # fmt: skip
    c.pump_screws(p, at, q, 12, 2)
    for y in (696, 774):
        i = c.buy('Tool pump stud', g, rod('z', 4669, y, 2, 1384, 1398), 'clinch stud M4x12')
        c.names[tray]['cut'].append(rod('z', 4669, y, 2, 1383, 1387))
        c.hold(i, tray, 'pressed in from below, its head flush and sealed')
        n = c.buy('Tool pump nut', g, rod('z', 4669, y, 4, 1388, 1391.2, 2), 'nut M4')
        c.hold(n, i, 'thread M4, with a washer')
    c.through(q, 'M4', 'z', [(4669, 696), (4669, 774)], 1385, 1389)
    c.hold(q, tray, 'stands on it, its two studs pull it down')
    h = c.buy('Suction hose', g, [rod('x', 733, 1459.9, 4.5, 4709.5, 4739.5), rod('z', 4739.5, 733, 4.5, 1400, 1459.9)], 'silicone hose 6 x 9', note=soft)
    c.hold(h, p, 'pushed on its hose tail')


def jets():
    """The two jets of the tool nozzle: (place of the mouth, way, half of the bore, what it has to meet). The tip of a turning tool and the front of the drill sleeve
    always stand at the same place from the turret. The water comes with 1.9 m/s, so it falls on its way: src/jets.py follows both down."""
    x, y = PX + TOOL_X, PY + TOOL_Y
    a, b = math.radians(25), math.radians(12)
    # no bores of 3.2 to 3.5 mm: the sheets take them for a thread M4 or a screw M3
    turn = ((x - 23, y + 42 + 9 * math.tan(a), ZC + 81), (0, math.sin(a), -math.cos(a)), 1.55, (x - 23, y + REACH, ZC))
    drill = ((x - 41.5, y + DRILL, ZC + 64.5), (-math.sin(b), 0, -math.cos(b)), 1.5, (x - 54, y + DRILL, ZC))
    return dict(turn=turn, drill=drill)


def tool_nozzle(c):
    """The end of the hose of the tool pump: one printed part behind the front plate of the turret reaches over the disc. One bore looks at the tip of a turning tool in its working place,
    the other one comes down in front of the disc and looks at drills and boring bars. Both stand outside of everything that turns with the disc."""
    m = 'X'
    x, y = PX + TOOL_X, PY + TOOL_Y
    zb = ZC + 90  # middle of the channel
    bores = []
    for (p, w, r, _), up in zip(jets().values(), (9 / math.cos(math.radians(25)), 25)):
        bores.append(('rod', *(p[i] - w[i] * up for i in range(3)), *(p[i] + w[i] * 3 for i in range(3)), r, 0))
    q = c.add(
        'Tool nozzle',
        m,
        [
            box(PX - 110, PX - 102, y + 28.3, y + 45, ZC - 18, ZC + 37.5),  # foot behind the front plate
            box(PX - 116, PX - 102, y + 28.3, y + 45, ZC + 37.5, ZC + 81),  # it stands on the edge of the plate too
            box(x - 46, PX - 96, y + 33, y + 51, ZC + 81, ZC + 99),  # arm over the disc
            box(PX - 116, PX - 96, y + 14, y + 33, ZC + 81, ZC + 99),  # socket of the hose
            box(x - 46, x - 30, y + 44, y + 56, ZC + 64.5, ZC + 99),  # down in front of the disc, above the front plate of the head: the carriage passes it when a short unit is ground
        ],
        'print',
        'PETG',
        cut=[
            rod('x', y + 42, zb, 2.75, x - 39.5, PX - 106),
            rod('y', PX - 106, zb, 2.75, y + 29, y + 44.7),
            rod('y', PX - 106, zb, 4.1, y + 13, y + 30),
            rod('y', x - 37, zb, 2.5, y + 42, y + 52),
            *bores,
        ],
        note='two bores share the 1.5 litres a minute of the tool pump, 3.1 mm for turning and threads, 3.0 mm for drills and boring bars. Clear both with a drill after the print, no thread. Never bend or turn it: its place is the aim',
    )
    for z in (-10, 12):
        c.screw('M4', 10, (PX - 102, y + 36.5, ZC + z), (-1, 0, 0), [q, 'Turret front plate'], sink=4)
    way = [(PX - 106, y + 29.5, zb), (PX - 106, y - 12, zb), (PX - 101, y - 42, zb - 2), (PX - 78, y - 66, zb - 5), (PX + 55, y - 72, zb - 8), (PX + 87, y - 82, zb - 24), (PX + 100, y - 89, zb - 48)]  # inside of the circle of the cable arm  # fmt: skip
    h = c.buy('Tool hose', m, [('rod', *a, *b, 4, 0) for a, b in zip(way, way[1:])], 'PU hose 8 x 5.5', kg=0.02, note='its last 300 mm, over the lock and the motors to the strap of the loop. It goes 15 mm deep into the socket, with silicone round it and a cable tie over both')  # fmt: skip
    c.hold(h, q, 'pushed into its socket, silicone round it, almost no pressure in it')


def build():
    c = Cell()
    tray, _, con, end, cap = bed(c)
    headstock(c, con)
    car = carriage(c, carriage_drive(c, end, cap))
    slide = cross(c, car)
    spindle(c, tilt(c, slide))
    turret(c, slide)
    rest(c, car)
    tail(c, end)
    supply(c, tray)
    # from the cabinet, behind the head and over the coolant
    cable_entry(c, 'Housing left', Place((4448, 105, 1740), '+y', '+z', '+x'), 60, 4, 2)
    last(c, tray)
    q = c.add('Tail quill', 'Tail', rod('x', YC, ZC, 8.95, TT + 26, TT + 130), 'turn', HARD, cut=[*(rod('x', YC, ZC, r, TT + a - (a == 26), TT + b) for r, a, b in MORSE), rod('x', YC, ZC, 3.25, TT + 80, TT + 131)],
              note='slides 6 mm in the snout against a spring with 60 N. Cone MT1 in front, bored and ground in line with the outside within 0.005')  # fmt: skip
    c.hold(q, 'Snout', 'slides in it')
    c.hold('Tail centre', q, 'its cone MT1, pushed in by hand and by the work')
    c.cabinet_rest('Cabinet', 'base', FOLDED, -1, (210, 640), [box(4430, 4445, 87, 140, 1680, 1769)])
    # its lid lies outside of the housing: the air comes from the dry side
    for kind, x, y in cabinet_air('Lathe: Cabinet'):
        c.opening('Cabinet lid', kind, 'x', (FOLDED[3] - x, FOLDED[4] + y), FOLDED[0], 1.5)
    c.names['Cabinet lid']['note'] += '. Openings of 124 x 124 for our own fan M36C and of 125 x 125 for our exhaust filter V120, four holes round each'
    more_pumps(c, tray)
    tool_nozzle(c)
    for (kind, x, y), what in zip(cabinet_air('Lathe: Cabinet'), ('fan', 'outlet')):
        c.cabinet_fan('base', 'Cabinet', 'Cabinet lid', kind, Place((FOLDED[0], FOLDED[3] - x, FOLDED[4] + y), '+y', '+z', '+x'), what)
    return c


def on_shelf(c):
    """What each shelf panel carries: the bed rests on nine feet, and is far stiffer than the panels, so all feet carry alike.
    The mean over x is kept: the load falls or rises evenly from left to right."""
    stands = (
        'Tray',
        'Pan',
        'Coolant tank',
        'Pump',
        'Coolant filter',
        'Filter',
        'Radiator',
        'Cabinet',
        'Housing',
        'Hatch',
        'Hinge',
        'Rivets',
        'Front nut',
    )
    mid = lambda p, k: (p['lo'][k] + p['hi'][k]) / 2  # noqa: E731
    own = [p for p in c.parts if p['name'].startswith(stands)]
    rest_ = [p for p in c.parts if not p['name'].startswith(stands)]
    feet = [p for p in c.parts if p['base'] == 'Foot']
    kg = sum(p['kg'] for p in rest_)
    at = sum(p['kg'] * mid(p, 0) for p in rest_) / kg
    xs = [mid(p, 0) for p in feet]
    m = sum(xs) / len(xs)
    lean = (at - m) / sum((x - m) ** 2 for x in xs)
    rows = [dict(name=f['name'], x=mid(f, 0), y=mid(f, 1), kg=round(kg * (1 / len(xs) + lean * (x - m)), 3)) for f, x in zip(feet, xs)]  # fmt: skip
    for p in own:  # spread over their length
        n = max(1, round((p['hi'][0] - p['lo'][0]) / 200))
        for k in range(n):
            x = p['lo'][0] + (k + 0.5) * (p['hi'][0] - p['lo'][0]) / n
            rows.append(dict(name=p['name'], x=round(x, 1), y=round(mid(p, 1), 1), kg=round(p['kg'] / n, 4)))
    rows.append(dict(name='coolant', x=5060, y=745, kg=8.0))
    write('data/on_shelf.csv', rows)
    return kg


def main():
    c = build()
    rows = c.save()
    on_shelf(c)
    kg = sum(float(r['kg']) for r in rows)
    print(f'{len(rows)} parts, {len(c.screws)} screws, {len(c.axes)} axes, {kg:.0f} kg, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors')  # fmt: skip


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes', 'on_shelf')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the lathe cell that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
