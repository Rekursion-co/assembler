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
from kit import Cell, block, box, rod, table, write  # noqa: E402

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
RING, REACH, DRILL = 60.0, 80.0, 50.0  # radius of the turret disc, of the tips of the tools and of the drill
STATIONS = ['free', 'turn', 'bore', 'drill', 'thread', 'probe']
FLAT = 45.0  # the free place is cut back to this, so that the disc stays away from the ways of a unit
DRESS = 40.0  # the diamond, from the tip of the tail


def bed(c):
    """Steel tube, half filled with mineral casting, and a short tube in front that carries the headstock."""
    g = 'base'
    x0, x1, y0, y1, z0, z1 = BED
    tray = c.add('Tray', g, [box(4452, 5938, 44, 858, 1384, 1386), box(4452, 5938, 44, 46, 1386, 1446), box(4452, 5938, 856, 858, 1386, 1446),
                             box(4452, 4454, 46, 856, 1386, 1446), box(5936, 5938, 46, 856, 1386, 1446)], 'sheet', SHEET,
                 note='holds 70 litres, eight times the coolant of the cell. The motor cell stands below')  # fmt: skip
    c.hold(tray, 'shelf', 'lies on it, clips at the edge')
    b = c.add('Bed', g, box(*BED), 'bar', ST, cut=[box(x0 - 1, x1 + 1, y0 + 6, y1 - 6, z0 + 6, z1 - 6)], note='tube 300 x 100 x 6. The rails are set on epoxy with the jig N13')  # fmt: skip
    f = c.add('Bed filling', g, box(x0, x1, y0 + 6, y1 - 6, z0 + 6, 1452), 'cast', 'mineral', note='damps the bed')
    c.hold(f, b, 'cast in')
    con = c.add('Console', g, box(4490, 4670, y1, 650, z0, z1), 'bar', ST, cut=[box(4496, 4664, y1 - 1, 651, z0 + 6, z1 - 6)], note='the same tube, 180 long, carries the headstock')  # fmt: skip
    c.hold(con, b, 'welded, then the seats are milled')
    q = c.add('Console filling', g, box(4496, 4664, y1, 650, z0 + 6, z1 - 6), 'cast', 'mineral')
    c.hold(q, con, 'cast in')
    for x in (4520, 4850, 5157, 5567):
        for y in (130, 360):
            p = c.buy('Foot', g, rod('z', x, y, 20, 1386, 1416), 'rubber foot M10')
            c.hold(p, tray, 'stands on it')
            c.hold(b, p, 'set by its screw until all eight carry')
    p = c.buy('Foot', g, rod('z', 4580, 620, 20, 1386, 1416), 'rubber foot M10')
    c.hold(p, tray, 'stands on it')
    c.hold(con, p, 'set by its screw')
    seats = []
    for y in RAILS:
        s = c.add('Rail seat', g, box(4630, x1, y - 20, y + 20, z1, SEAT), 'bar', ST, note='flat bar 40 x 20')
        c.hold(s, b, 'welded, then milled')
        r = c.buy('Bed rail', g, box(4630, x1, y - 10, y + 10, SEAT, SEAT + 17.5), 'rail HGR20')
        for k in range(18):
            c.screw('M5', 20, (4662 + 63.5 * k, y, SEAT + 17.5), (0, 0, -1), [r, s], sink=9)
        seats.append(s)
    end = c.add('End plate', g, box(x1, x1 + 12, y0, y1, z0, z1), 'mill', ST, note='plate 12 mm, welded on')
    c.hold(end, b, 'welded')
    cap = c.add('Screw seat', g, box(4606, 4642, YZ - 26, YZ + 26, z1, ZS + 24), 'mill', ST, cut=[rod('x', YZ, ZS, 14, 4612, 4643), rod('x', YZ, ZS, 7, 4605, 4613)])  # fmt: skip
    c.hold(cap, b, 'welded')
    return tray, b, con, end, cap


def carriage_drive(c, end, cap):
    """Ball screw under the carriage, motor at the right end."""
    g, x = 'base', BED[1] + 12
    b = c.add('Z drive block', g, [box(x, x + 62, YZ - 32, YZ + 32, ZS - 32, ZS + 32), box(x, x + 20, YZ - 40, YZ + 40, 1430, ZS - 32)], 'mill', AL,
              cut=[box(x + 22, x + 52, YZ - 26, YZ + 26, ZS - 26, ZS + 33), rod('x', YZ, ZS, 14, x - 1, x + 23), rod('x', YZ, ZS, 19.2, x + 51, x + 63)])  # fmt: skip
    for y in (YZ - 32, YZ + 32):
        for z in (1444, 1490):
            c.screw('M6', 30, (x + 20, y, z), (-1, 0, 0), [b, end])
    m = c.buy('Z motor', g, [box(x + 62, x + 137, YZ - 28.2, YZ + 28.2, ZS - 28.2, ZS + 28.2), rod('x', YZ, ZS, 4, x + 42, x + 62)], 'M57')  # fmt: skip
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 16, (x + 52, YZ + a, ZS + d), (1, 0, 0), [b, m])
    k = c.buy('Z coupling', g, rod('x', YZ, ZS, 12.5, x + 25, x + 49, 6.05), 'coupling')
    c.hold(k, m, 'clamped on the shaft')
    s = c.buy('Z screw', g, [rod('x', YZ, ZS, 6, 4616, 4642), rod('x', YZ, ZS, 8, 4642, x), rod('x', YZ, ZS, 6, x, x + 38)], 'ball screw 1610')  # fmt: skip
    for u in (x + 1.5, x + 11.5):
        p = c.buy('Z bearing', g, rod('x', YZ, ZS, 14, u, u + 9, 6), 'bearing 7001 pair')
        c.hold(p, b, 'pressed in')
        c.hold(s, p, 'shoulder and nut')
    p = c.buy('Z end bearing', g, rod('x', YZ, ZS, 14, 4616, 4624, 6), 'bearing 6001')
    c.hold(p, cap, 'pressed in')
    return s


def carriage(c, screw):
    """Steel plate on four blocks."""
    g, m = 'base', 'Z'
    p = c.add('Carriage', m, box(PX - 144, PX + 85, 75, 550, TOP, DECK), 'mill', ST,
              cut=[box(PX - 12, PX + 12, 340, 551, DECK - 8, DECK + 1), box(PX - 53, PX - 7, 74, 118, DECK - 14, DECK + 1)], note='plate 20 mm. The groove in front lets the wheel pass')  # fmt: skip
    for y in RAILS:
        for u in (-105, 45):
            q = block(c, 'Z block', m, PX + u, y, TOP, 77.5, 44, 25.4, 'block HGH20CA', 'x', '-z', y)
            for a in (-18, 18):
                for d in (-16, 16):
                    c.screw('M5', 25, (PX + u + a, y + d, DECK), (0, 0, -1), [p, q], sink=6)
            c.hold(q, 'Bed rail', 'runs on it')
    h = c.add('Z nut housing', m, box(PX - 40, PX - 4, YZ - 26, YZ + 26, ZS - 22, TOP), 'mill', AL, cut=[rod('x', YZ, ZS, 14.2, PX - 41, PX - 3)])  # fmt: skip
    for a in (-32, -12):
        for d in (-20, 20):
            c.screw('M5', 30, (PX + a, YZ + d, DECK), (0, 0, -1), [p, h], sink=6)
    n = c.buy('Z nut', m, [rod('x', YZ, ZS, 14, PX - 40, PX - 4, 8.2), box(PX - 4, PX + 6, YZ - 24, YZ + 24, ZS - 20, ZS + 20)], 'nut 1610', cut=[rod('x', YZ, ZS, 8.2, PX - 41, PX + 7)])  # fmt: skip
    for d in (-19, 19):
        c.screw('M5', 25, (PX + 6, YZ + d, ZS), (-1, 0, 0), [n, h], sink=5)
    c.hold(n, screw, 'runs on it')
    s = c.buy(
        'Glass scale', g, box(4676, 5745, 398, 414, 1486, 1512), 'glass scale', note='on the front of the bed, sealed'
    )
    c.hold(s, 'Bed', 'four M4')
    r = c.add('Scale arm', m, [box(PX + 48, PX + 80, 396, 412, 1520, TOP)], 'mill', AL, note='carries the reading head')
    for d in (56, 72):
        c.screw('M4', 25, (PX + d, 404, DECK), (0, 0, -1), [p, r], sink=8)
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
            c.screw('M4', 16, (PX + u, 150 + 60 * k, DECK + 15), (0, 0, -1), [r, car], sink=7)
        for d in (-217, -113):
            q = block(c, 'Cross block', g, PX + u, PY + d, SLIDE, 61.4, 34, 23.7, 'block HGH15CA', 'y', '-z', u)
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 20, (PX + u + a, PY + d + e, SLIDE + 16), (0, 0, -1), [p, q], sink=6)
            c.hold(q, r, 'runs on it')
    mo = c.buy(
        'X motor', m, [box(x - 21.2, x + 21.2, 58, 109, z - 21.2, z + 21.2), rod('y', x, z, 2.5, 109, 131)], 'M42'
    )
    b = c.add('X motor plate', m, [box(x - 22, x + 22, 109, 117, DECK - 14, z + 21.5)], 'mill', AL, cut=[rod('y', x, z, 11.2, 108, 118)])  # fmt: skip
    for a in (-15.5, 15.5):
        c.screw('M3', 12, (x + a, 117, z + 15.5), (0, -1, 0), [b, mo])
        c.screw('M3', 12, (x + a, 117, z - 15.5), (0, -1, 0), [b, mo])
    for a in (-18, 18):
        c.screw('M4', 12, (x + a, 113, TOP), (0, 0, 1), [car, b], sink=1)
    h = c.add('X bearing housing', m, box(x - 24, x + 24, 146, 162, DECK, SLIDE - 3), 'mill', AL, cut=[rod('y', x, z, 8, 148, 163), rod('y', x, z, 5, 145, 149)])  # fmt: skip
    for a in (-17, 17):
        c.screw('M4', 25, (x + a, 154, TOP), (0, 0, 1), [car, h], sink=2)
    s = c.buy('X screw', m, [rod('y', x, z, 4, 134, 164), rod('y', x, z, 6, 164, 520)], 'ball screw 1204')
    q = c.buy('X bearing', m, rod('y', x, z, 8, 148, 162, 4), 'bearing 688 pair')
    c.hold(q, h, 'pressed in')
    c.hold(s, q, 'shoulder and nut')
    k = c.buy('X coupling', m, rod('y', x, z, 9, 120, 144, 4.05), 'coupling small')
    c.hold(k, mo, 'clamped')
    n0 = PY - 180
    h = c.add('X nut housing', g, box(x - 21, x + 21, n0, n0 + 20, DECK + 2, SLIDE), 'mill', AL, cut=[rod('y', x, z, 11.2, n0 - 1, n0 + 21)])  # fmt: skip
    for a in (-16, 16):
        c.screw('M5', 25, (x + a, n0 + 10, SLIDE + 16), (0, 0, -1), [p, h], sink=5)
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
              cut=[rod('y', PX, ZC, 15, y0 - 1, y1 + 1), rod('y', PX, ZC, 23.5, y0 - 1, y0 + 13), rod('y', PX, ZC, 23.5, y1 - 13, y1 + 1)])  # fmt: skip
    for a in (-33, 33):
        for d in (-172, -106):
            c.screw('M6', 30, (PX + a, PY + d, SLIDE), (0, 0, 1), [slide, h], sink=0)
    s = c.add('Tilt shaft', g, [rod('y', PX, ZC, 12.5, y0 - 26, y1 + 2)], 'turn', HARD, note='turned and ground on the cell itself, end with thread M12')  # fmt: skip
    for u in (y0 + 0.5, y1 - 12.5):
        p = c.buy('Tilt bearing', m, rod('y', PX, ZC, 23.5, u, u + 12, 12.5), 'bearing 6005')
        c.hold(p, h, 'pressed in')
        c.hold(s, p, 'runs in it')
    w = c.buy('Tilt wheel', g, rod('y', PX, ZC, 22, y0 - 24, y0 - 12, 12.5), 'worm set 40:1')
    c.hold(w, s, 'key')
    yw, zw = y0 - 18, ZC + 29.2
    b = c.add('Tilt motor plate', m, [box(PX + 46, PX + 53, y0 - 41, y0, SLIDE + 16, zw + 21.5)], 'mill', AL, cut=[rod('x', yw, zw, 11.2, PX + 45, PX + 54)])  # fmt: skip
    for d in (-32, -10):
        c.screw('M4', 25, (PX + 49.5, y0 + d, SLIDE), (0, 0, 1), [slide, b], sink=0)
    mo = c.buy('Tilt motor', m, [box(PX + 53, PX + 104, yw - 21.2, yw + 21.2, zw - 21.2, zw + 21.2), rod('x', yw, zw, 2.5, PX + 32, PX + 53)], 'M42')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 12, (PX + 46, yw + a, zw + d), (1, 0, 0), [b, mo])
    k = c.buy('Tilt worm', m, rod('x', yw, zw, 6.5, PX - 20, PX + 42, 2.5), 'worm of the set')
    c.hold(k, mo, 'pinned on the shaft')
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

    body = c.add('Grinding spindle', g, r(37, 24, 150), 'mill', HARD, cut=[r(21, 27, 53), r(13, 23, 28), r(30, 52.9, 126), r(16, 125.9, 138), r(30, 137.9, 151)],
                 note='housing, turned on the used lathe, bearing seats ground on the cell itself later')  # fmt: skip
    for a, b in ((58, 82), (120, 144)):
        q = c.add('Spindle clamp', g, [box(PX + a, PX + b, PY - 79, PY, ZC - 47, ZC + 47)], 'mill', AL, cut=[r(37.05, a - 1, b + 1)])  # fmt: skip
        for d in (-19, 30):
            c.screw('M6', 30, (PX + (a + b) / 2, PY - 92, ZC + d), (0, 1, 0), [arm, q], sink=0)
        t = c.add('Spindle strap', g, [box(PX + a, PX + b, PY + 0.5, PY + 41, ZC - 47, ZC + 47)], 'mill', AL, cut=[r(37.05, a - 1, b + 1)])  # fmt: skip
        c.hold(t, q, 'two screws M6 x 50 from the front, gap 0.5 mm')
        c.hold(body, q, 'clamped round')
    s = c.add('Wheel shaft', g, [r(8, 9, 24), r(12.5, 24, 27), r(10, 27, 56), r(10.2, 56, 124), r(7.5, 124, 139)], 'turn', HARD, note='turned and ground on the cell itself, end with a cone 1:10 and thread M10 inside')  # fmt: skip
    for a in (27.5, 40):
        p = c.buy('Wheel bearing', g, r(21, a, a + 12, 10), 'bearing 7004 P5')
        c.hold(p, body, 'pressed in')
        c.hold(s, p, 'shoulder and nut')
    m = c.buy('Spindle motor', g, [r(29.8, 67, 112, 14.5), r(28.5, 57, 67, 16), r(28.5, 112, 122, 16)], 'M60S', note='stack and winding, cast in filled epoxy')  # fmt: skip
    c.hold(m, body, 'glued in')
    q = c.add('Spindle magnets', g, r(13.35, 67, 112, 10.35), 'buy', 'magnet', kg=0.077, note='part of the M60S')
    c.hold(q, s, 'glued on flats and wound round')
    p = c.buy('Spindle rear bearing', g, r(16, 127, 136, 7.5), 'bearing 6002')
    c.hold(p, body, 'slides, pushed by a wave spring')
    k = c.add(
        'Spindle cap', g, r(29.9, 141, 150), 'mill', AL, note='angle sensor, cable, 0.1 bar of air against coolant'
    )
    c.hold(k, body, 'thread M60 x 1')


def turret(c, slide):
    """Disc with six places. A worm turns it, a pin locks it. Springs pull it against four bronze pads far outside, its shaft alone would be too soft."""
    m, g = 'X', 'Turret'
    x, y = PX + TOOL_X, PY + TOOL_Y
    h = c.add('Turret housing', m, box(PX - 110, PX - 60, y - 28, y + 28, SLIDE + 16, ZC + 24), 'mill', AL,
              cut=[rod('x', y, ZC, 21, PX - 117, PX - 102), rod('x', y, ZC, 21, PX - 73, PX - 59), rod('x', y, ZC, 23, PX - 96, PX - 70), box(PX - 102, PX - 73, y - 11, y + 11, ZC - 11, ZC + 11), box(PX - 96, PX - 80, y - 29, y + 29, ZC + 21.5, ZC + 25)])  # fmt: skip
    for a in (-97, -66):
        for d in (-22, -4):
            c.screw('M5', 20, (PX + a, y + d, SLIDE), (0, 0, 1), [slide, h], sink=3)
    f = c.add('Turret front plate', m, box(PX - 116, PX - 110, y - 45, y + 45, SLIDE + 16, ZC + 37.5), 'mill', ST, cut=[rod('x', y, ZC, 21, PX - 117, PX - 109)])  # fmt: skip
    for a in (-24, 24):
        for d in (-22, 18):
            c.screw('M4', 12, (PX - 116, y + a, ZC + d), (1, 0, 0), [f, h], sink=2)
    q = c.buy(
        'Turret pads',
        m,
        [rod('x', y + a, ZC + d, 4, PX - 120, PX - 116) for a in (-40, 40) for d in (-26, 30)],
        'bronze pads',
    )
    c.hold(q, f, 'glued into flat holes, then faced in one clamping')
    d_ = c.add('Turret disc', g, rod('x', y, ZC, RING, x - 20, x + 20), 'mill', ST, cut=[box(x - 21, x + 21, y + FLAT, y + RING + 1, ZC - RING - 1, ZC + RING + 1)], note='84 mm of its middle is relieved behind. The ring outside runs on four pads', kg=2.0)  # fmt: skip
    s = c.add('Turret shaft', g, rod('x', y, ZC, 10, x + 20, PX - 47), 'turn', HARD)
    c.hold(d_, s, 'one piece with a flange, four M5')
    q = c.buy('Turret springs', g, rod('x', y, ZC, 14, PX - 60, PX - 53, 10), 'disc springs 20')
    c.hold(q, s, 'pushed on, 800 N')
    q = c.buy('Turret nut', g, rod('x', y, ZC, 14, PX - 53, PX - 47, 10), 'shaft nut M20')
    c.hold(q, s, 'thread M20 x 1')
    for u in (-115, -72):
        p = c.buy('Turret bearing', m, rod('x', y, ZC, 21, PX + u, PX + u + 12, 10), 'bearing 6004')
        c.hold(p, h, 'pressed in')
        c.hold(s, p, 'runs in it')
    w = c.buy('Turret wheel', g, rod('x', y, ZC, 22, PX - 94, PX - 82, 10), 'worm set 40:1')
    c.hold(w, s, 'key')
    xw, zw = PX - 88, ZC + 29.2
    b = c.add('Turret motor plate', m, [box(xw - 22, xw + 22, y - 35, y - 28, SLIDE + 16, zw + 21.5)], 'mill', AL, cut=[rod('y', xw, zw, 11.2, y - 36, y - 27)])  # fmt: skip
    for a in (-16, 16):
        c.screw('M4', 25, (xw + a, y - 31.5, SLIDE), (0, 0, 1), [slide, b], sink=0)
    mo = c.buy('Turret motor', m, [box(xw - 21.2, xw + 21.2, y - 86, y - 35, zw - 21.2, zw + 21.2), rod('y', xw, zw, 2.5, y - 35, y - 14)], 'M42')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 12, (xw + a, y - 28, zw + d), (0, -1, 0), [b, mo])
    k = c.buy('Turret worm', m, rod('y', xw, zw, 6.5, y - 24, y + 20, 2.5), 'worm of the set')
    c.hold(k, mo, 'pinned on the shaft')
    e = c.buy('Turret lock', m, [box(PX - 116, PX - 84, y - 14, y + 14, ZC + 37.5, ZC + 65), rod('x', y, ZC + 50, 4, PX - 119.5, PX - 116)], 'lock solenoid', note='its pin goes into a hole of the disc')  # fmt: skip
    c.hold(e, f, 'two M4')
    for i, name in enumerate(STATIONS):
        w = math.radians(60 * i)  # 0 points at the work

        def at(rad, dx):
            return (x + dx, y + rad * math.cos(w), ZC + rad * math.sin(w))

        if name in ('turn', 'thread'):
            a, b = at(40, -12), at(REACH, -12)
            q = c.add(f'Tool {name}', g, [('rod', *a, *b, 6, 0), ('rod', *at(REACH - 6, -20.5), *at(REACH, -20.5), 2.5, 0)], 'buy', HARD, item='tool holder', kg=0.05)  # fmt: skip
            c.names[d_]['cut'].append(('rod', *a, *b, 6.05, 0))
            c.hold(q, d_, 'two M5')
        elif name in ('drill', 'bore'):
            a = at(DRILL, 0)
            q = c.buy(f'Tool {name}', g, [rod('x', a[1], a[2], 5.5, x - 50, x + 20), rod('x', a[1], a[2], 2 if name == 'drill' else 4, x - 70, x - 50)], 'drill sleeve' if name == 'drill' else 'boring bar')  # fmt: skip
            c.names[d_]['cut'].append(rod('x', a[1], a[2], 5.55, x - 21, x + 21))
            c.hold(q, d_, 'one M5')
        elif name == 'probe':
            a, b = at(42, -12), at(REACH - 4, -12)
            q = c.add('Touch probe', g, [('rod', *a, *b, 6, 0), ('rod', *b, *at(REACH, -12), 1.5, 0)], 'buy', AL, item='touch probe', kg=0.05, note='for turned parts')  # fmt: skip
            c.names[d_]['cut'].append(('rod', *a, *b, 6.05, 0))
            c.hold(q, d_, 'one M4')
    c.axis('Turret', g, m, 'turn', (1, 0, 0), (0, y, ZC), -360, 360, 0, 'M42', 9.0, 'six places. The free one faces the work while the wheel is at work', eff=0.35, speed=60, accel=120)  # fmt: skip


def rest(c, car):
    """Holds a thin shaft against the wheel and from below. Hangs on the carriage, so it is always beside the wheel."""
    m, g = 'Z', 'Rest'
    arm = c.add('Rest arm', m, box(PX + 46, PX + 82, 420, 836, TOP - 20, TOP), 'bar', ST, note='flat bar 36 x 20 under the right prong')  # fmt: skip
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
    s = c.add('Rest slide', g, [box(PX - 19.5, PX + 48, 656, 706, TOP + 27, TOP + 37), box(PX - 19.5, PX + 7.5, 640, 656, TOP + 27, ZC + 14)], 'mill', AL)  # fmt: skip
    for a in (-16, 4):
        for d in (-10, 10):
            c.screw('M3', 12, (PX + a, 678.7 + d, TOP + 37), (0, 0, -1), [s, q], sink=5)
    f = c.add('Rest fork', g, [box(PX - 8, PX + 8, 565, 640, ZC - 4, ZC + 12), box(PX - 8, PX + 8, 572, 640, ZC - 18, ZC - 4), box(PX - 8, PX + 8, 557, 572, ZC - 18, ZC - 5)], 'mill', 'brass', note='bronze pads, set for 8 or 10 mm with two screws, or an exchange fork')  # fmt: skip
    for z in (ZC - 12, ZC + 6):
        c.screw('M4', 30, (PX, 656, z), (0, -1, 0), [s, f], sink=0)
    x, z = PX + 30, TOP + 27 - 2
    h = c.add('Rest nut', g, box(x - 9, x + 9, 670, 698, TOP + 15, TOP + 27), 'cast', AL, cut=[rod('y', x, TOP + 21, 4.1, 669, 699)], note='own nut, cast round its screw')  # fmt: skip
    for y in (674, 690):
        c.screw('M3', 16, (x + 6.5, y, TOP + 37), (0, 0, -1), [s, h], sink=4)
    z = TOP + 21
    # the motor stands before the base and looks away from the work
    w = c.add('Rest motor plate', m, box(x - 22, x + 22, 649, 655, TOP + 0.5, TOP + 44), 'mill', AL, cut=[rod('y', x, z, 11.2, 648, 656)])  # fmt: skip
    for a in (-13, 13):
        c.screw('M3', 16, (x + a, 649, TOP + 6), (0, 1, 0), [w, b], sink=0)
    mo = c.buy('Rest motor', m, [box(x - 21.2, x + 21.2, 625, 649, z - 21.2, z + 21.2), rod('y', x, z, 2.5, 649, 666)], 'M42P', note='under a cover against coolant')  # fmt: skip
    c.hold(mo, w, 'four M3 x 10 from the side of the base, before the plate is fixed')
    k = c.buy('Rest coupling', m, rod('y', x, z, 6, 656, 667.5, 4.05), 'coupling small')
    c.hold(k, mo, 'clamped')
    p = c.buy('Rest screw', m, [rod('y', x, z, 4, 667.5, 830)], 'own screw 8 x 2')
    c.hold(p, k, 'clamped, the bearings of the motor hold it')
    c.hold(h, p, 'runs on it')
    # gauge: two spring fingers above and below the shaft
    e = c.add('Gauge', g, [box(PX + 9, PX + 15, 556, 650, ZC + 5, ZC + 11), box(PX + 9, PX + 15, 556, 650, ZC - 11, ZC - 5), box(PX + 8.2, PX + 22, 640, 664, ZC - 14, ZC + 14)], 'buy', AL, item='diameter gauge', kg=0.12,
              note='own body with leaf springs, two small inductive probes. Shows the diameter while the wheel cuts')  # fmt: skip
    c.hold(e, s, 'two M4')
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
    x0, x1, y0, y1 = 4500.0, 4645.0, YC - 70, YC + 70
    seat = c.add('Head seat', g, box(4495, 4650, y0 - 5, y1 + 5, 1516, 1531), 'mill', ST, note='plate 15 mm, welded to the console and milled')  # fmt: skip
    c.hold(seat, con, 'welded')
    base = c.add('Head base', g, box(x0, x1, y0, y1, 1531, 1546), 'mill', AL)
    for x in (4545, 4595):
        for y in (y0 + 12, y1 - 12):
            c.screw('M6', 25, (x, y, 1546), (0, 0, -1), [base, seat], sink=0)
    front = c.add('Head plate front', g, box(4609, x1, y0, y1, 1546, 1722), 'mill', AL, cut=[rod('x', YC, ZC, 40, 4611, x1 + 1), rod('x', YC, ZC, 33, 4608, 4612)])  # fmt: skip
    rear = c.add('Head plate rear', g, [box(x0, 4528, y0, y1, 1546, 1722), box(x0, x0 + 8, YC - 40, YC + 40, 1722, 1790)], 'mill', AL,
                 cut=[rod('x', YC, ZC, 40, 4505, 4529), rod('x', YC, ZC, 33, 4499, 4506), rod('x', YC, 1757, 12, 4499, 4509)])  # fmt: skip
    for q, x in ((front, 4627), (rear, 4514)):
        for y in (y0 + 20, YC - 20, YC + 20, y1 - 20):
            c.screw('M6', 40, (x, y, 1531), (0, 0, 1), [base, q], sink=5)
    for y in (y0, y1 - 10):
        s = c.add('Head side', g, box(4528, 4609, y, y + 10, 1546, 1722), 'mill', AL)
        for z in (1575, 1630, 1700):
            c.screw('M4', 45, (4645, y + 5, z), (-1, 0, 0), [front, s], sink=5)
            c.screw('M4', 40, (4500, y + 5, z), (1, 0, 0), [rear, s], sink=2)
    sp = c.add('Work spindle', w, [rod('x', YC, ZC, 24.95, 4466, 4645), rod('x', YC, ZC, 32, 4645, 4650), rod('x', YC, ZC, 25, 4650, 4676)], 'turn', HARD, cut=rod('x', YC, ZC, 13.5, 4465, 4678),
               note='bore of 27 mm for bars. Turned on the used lathe, the cone for collets ground on the cell itself')  # fmt: skip
    for u, n, on in (
        (4611.5, 'bearing 7010 P5', front),
        (4628, 'bearing 7010 P5', front),
        (4508, 'bearing 6010', rear),
    ):
        p = c.buy('Work spindle bearing', g, rod('x', YC, ZC, 40, u, u + 16, 25), n)
        c.hold(p, on, 'pressed in')
        c.hold(sp, p, 'shoulder and nut')
    n = c.buy('Collet nut', w, rod('x', YC, ZC, 31.5, 4676, XN, 13.5), 'collet nut ER40')
    c.hold(n, sp, 'thread')
    p = c.buy('Work pulley', w, rod('x', YC, ZC, 38, 4472, 4492, 24.95), 'pulley GT3 80')
    c.hold(p, sp, 'clamped')
    m = c.buy('Work motor', g, [rod('x', YC, 1757, 29.8, 4508, 4585), rod('x', YC, 1757, 7, 4470, 4508)], 'M60F')
    for a in (-15.6, 15.6):
        for d in (-15.6, 15.6):
            c.screw('M4', 14, (4500, YC + a, 1757 + d), (1, 0, 0), [rear, m], sink=1)
    q = c.buy('Motor pulley', g, rod('x', YC, 1757, 9.5, 4472, 4492, 7), 'pulley GT3 20')
    c.hold(q, m, 'clamped')
    b = c.buy('Work belt', g, box(4477, 4487, YC - 9, YC + 9, 1700, 1746), 'belt GT3 9 mm', note='drawn as the space between the pulleys')  # fmt: skip
    c.hold(b, q, 'runs on it')
    c.axis('C', w, g, 'turn', (1, 0, 0), (0, YC, ZC), -1e6, 1e6, 0, 'M60F', 90.0, 'work, up to 3000 rpm, and an axis for threads', gear=4.0, speed=18000, accel=36000)  # fmt: skip


def tail(c, end):
    """Fixed centre on a long snout. A belt moves the tail to the length of the work, a spring presses."""
    g, m = 'base', 'Tail'
    x0, x1 = TT + 200, TT + 300
    p = c.add('Tail plate', m, box(x0, x1, 90, 400, TOP, DECK), 'mill', ST)
    for y in RAILS:
        q = block(c, 'Tail block', m, x0 + 50, y, TOP, 77.5, 44, 25.4, 'block HGH20CA', 'x', '-z', y)
        for a in (-18, 18):
            for d in (-16, 16):
                c.screw('M5', 25, (x0 + 50 + a, y + d, DECK), (0, 0, -1), [p, q], sink=6)
        c.hold(q, 'Bed rail', 'runs on it')
    b = c.add('Tail body', m, box(x0, x1, 250, 600, DECK, DECK + 120), 'bar', ST, cut=[box(x0 + 6, x1 - 6, 249, 601, DECK + 6, DECK + 114)], note='tube 120 x 100 x 6')  # fmt: skip
    f = c.add('Tail filling', m, box(x0 + 6, x1 - 6, 250, 600, DECK + 6, DECK + 114), 'cast', 'mineral')
    c.hold(b, p, 'welded, then milled')
    c.hold(f, b, 'cast in')
    s = c.add('Snout', m, rod('x', YC, ZC, 20, TT + 16, x1, 9), 'turn', HARD, note='bored in line with the work spindle by the cell itself')  # fmt: skip
    for q in (b, f):
        c.names[q]['cut'].append(rod('x', YC, ZC, 20.02, x0 - 1, x1 + 1))
    c.hold(s, b, 'glued in, in line with the headstock')
    t = c.buy('Tail centre', m, [rod('x', YC, ZC, 1.5, TT, TT + 5), rod('x', YC, ZC, 5, TT + 5, TT + 16), rod('x', YC, ZC, 8.95, TT + 16, TT + 130)], 'fixed centre', note='slides 6 mm against a spring with 60 N')  # fmt: skip
    c.hold(t, s, 'slides in it')
    # the diamond shapes the large wheel. The small wheel has its own prism on the beam for units
    u = TT + DRESS
    k = c.add('Dresser holder', m, [box(u - 7, u + 7, 514, 567, ZC - 58, ZC - 48), box(u - 7, u + 7, 546, 567, ZC - 48, ZC - 18)], 'mill', ST, cut=[rod('x', YC, ZC, 20.02, u - 8, u + 8)])  # fmt: skip
    d = c.buy('Diamond', m, [rod('y', u, ZC - 53, 3, 505, 514)], 'diamond dresser')
    c.hold(d, k, 'M6')
    c.hold(k, s, 'clamped by a band round the snout')
    # belt
    yb, zb = 180.0, 1541.5
    x = BED[1] + 12
    e = c.add('Belt bracket', g, [box(x, x + 48, yb - 24, yb + 24, 1508, 1516), box(x, x + 10, yb - 24, yb + 24, 1470, 1508)], 'mill', AL, cut=[rod('z', x + 25, yb, 11.2, 1507, 1517)])  # fmt: skip
    for y in (yb - 15, yb + 15):
        c.screw('M5', 20, (x + 10, y, 1498), (-1, 0, 0), [e, end], sink=0)
    n = c.buy('Tail gearbox', g, [box(x + 3.8, x + 46.2, yb - 21.2, yb + 21.2, 1460, 1507.9), rod('z', x + 25, yb, 4, 1507.9, 1538)], 'planetary gearbox 10:1', cut=box(x, x + 10.5, yb - 25, yb + 25, 1459, 1509))  # fmt: skip
    c.hold(n, e, 'four M3 from above')
    mo = c.buy('Tail motor', g, box(x + 12, x + 54.4, yb - 21.2, yb + 21.2, 1409, 1460), 'M42')
    c.hold(mo, n, 'four M3')
    q = c.buy('Tail pulley', g, rod('z', x + 25, yb, 12, 1518, 1538, 4), 'pulley GT3 24')
    c.hold(q, n, 'clamped')
    i = c.buy('Tail idler', g, rod('z', 4652, yb, 12, 1518, 1538, 4), 'pulley GT3 24')
    a = c.add('Idler pin', g, rod('z', 4652, yb, 4, 1516, 1542), 'turn', HARD, note='shoulder screw M6 in the bed')
    c.hold(a, 'Bed', 'thread in a welded nut')
    c.hold(i, a, 'two small ball bearings inside')
    for y in (yb - 13, yb + 12):
        v = c.buy('Tail belt', g, box(4652, x + 25, y, y + 1, 1524, 1533), 'belt GT3 long')
        c.hold(v, q, 'runs on it')
    k = c.add('Belt clamp', m, [box(x0 + 30, x0 + 70, yb + 14, yb + 26, 1520, TOP), box(x0 + 30, x0 + 70, yb + 9.5, yb + 11.9, 1520, 1536)], 'mill', AL)  # fmt: skip
    for d in (38, 62):
        c.screw('M4', 30, (x0 + d, yb + 20, DECK), (0, 0, -1), [p, k], sink=8)
    c.axis('Tail', m, g, 'slide', (1, 0, 0), (0, 0, 0), -580, 0, 0, 'M42', 7.2, 'to the length of the work', gear=10.0, speed=60, accel=300)  # fmt: skip


def supply(c, tray):
    """Coolant, mist, current and housing."""
    g = 'base'
    pan = c.add(
        'Pan', g, [box(4676, 5746, 418, 640, 1448, 1450)], 'sheet', SHEET, note='slopes by 2 degrees to the tank'
    )
    k = c.add('Coolant tank', g, box(4720, 5400, 640, 850, 1388, 1450), 'sheet', SHEET, cut=[box(4722, 5398, 642, 848, 1390, 1451)], note='8 litres at 60 mm, water with 4 % of synthetic concentrate')  # fmt: skip
    c.hold(k, tray, 'stands on it, slides out to the aisle')
    c.hold(pan, k, 'hangs on its rim and on the bed')
    p = c.buy('Pump head', g, box(5420, 5500, 700, 770, 1390, 1450), 'pump head')
    m = c.buy('Pump motor', g, rod('x', 735, 1420, 18, 5500, 5527), 'M36P')
    f = c.buy('Coolant filter', g, rod('x', 820, 1425, 28, 5420, 5560), 'coolant filter')
    r = c.buy('Radiator', g, box(5600, 5720, 690, 718, 1390, 1510), 'radiator 120 mm')
    v = c.buy('Radiator fan', g, [rod('y', 5660, 1450, 54, 722, 734), rod('y', 5660, 1450, 18, 734, 761)], 'M36F')
    for q in (p, f, r):
        c.hold(q, tray, 'on rubber')
    c.hold(m, p, 'four M3')
    c.hold(v, r, 'printed shroud')
    cab = c.buy(
        'Cabinet',
        g,
        box(4330, 4442, 60, 760, 1400, 1800),
        'cabinet flat',
        note='drives, bus, supplies 48 V, stop relay',
    )
    c.hold(cab, 'shelf', 'two feet, clamped to the frame')
    for n, s in (('left', box(4446, 4448, 44, 858, 1386, 1822)), ('right', box(5940, 5942, 44, 858, 1386, 1822)), ('back', box(4448, 5940, 42, 43.5, 1386, 1822)),
                 ('roof', box(4448, 5940, 44, 858, 1822, 1823.5)), ('front', box(4448, 5940, 859.5, 861, 1386, 1822))):  # fmt: skip
        cut = [box(x + 3, x + 170, 859, 862, 1450, 1815) for x in (4779, 5024, 5269)] if n == 'front' else []
        q = c.add(f'Housing {n}', g, s, 'sheet', SHEET, cut=cut, note='sheet, holds the pieces of a burst wheel' if n == 'front' else 'sheet')  # fmt: skip
        c.hold(q, tray, 'rivets and a felt edge')
        if n == 'front':
            for x in (4779, 5024, 5269):
                d = c.buy('Hatch', g, box(x + 3.5, x + 169.5, 857.5, 862.5, 1450.5, 1814.5), 'hatch with lock')
                c.hold(d, q, 'hinge above, between two webs of the shelf')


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
    return c


def on_shelf(c):
    """What each shelf panel carries: the bed rests on nine feet, and is far stiffer than the panels, so all feet carry alike.
    The mean over x is kept: the load falls or rises evenly from left to right."""
    stands = ('Tray', 'Pan', 'Coolant tank', 'Pump', 'Coolant filter', 'Radiator', 'Cabinet', 'Housing', 'Hatch')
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
