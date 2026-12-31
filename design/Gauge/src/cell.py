"""Draws the gauge cell: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv, axes.csv and on_shelf.csv.

python design/Gauge/src/cell.py [--check]. World of the factory in mm: x along the aisle, y from the aisle (2136) to the back wall, z up.
The cell stands on the shelf at 1384 mm in the north-east bay. An arm takes a part out of a tray and holds it over tools that stand
still: a cone that breaks edges, a brush, and a probe that measures. A clamp with two pads turns the part over.
Steel webs of the frame stand every 245 mm at the aisle. Everything that goes in or out passes the 173 mm between two of them.
"""

import csv
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, Place, block, box, cable_entry, raster, rod, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'polyurethane': 1.2, 'polycarbonate': 1.2})
AL, ST, HARD, SHEET, POM = 'EN AW-6082', 'S275', 'C45', 'EN AW-5754', 'POM-C'

FOOT = {'in': 30.0, 'out': 40.0}  # screws in the legs of the docks, from the middle
LONG, WIDE, THICK, HEAVY = 320.0, 160.0, 60.0, 4.0  # largest part, mm and kg
LONG2, WIDE2, THICK2 = 492.0, 140.0, 40.0  # longer parts must be slimmer and lower
TRAY_IN, TRAY_OUT, FLOOR = 4863.5, 5108.5, 1445.0  # middle of the trays, and where the parts lie
HOSE_X, HOSE_Z = 4986.0, 1410.0  # the hose between both trays, and how high it lies under the first one
HOSE = 20.0  # its radius outside
XP, YP, TIP = 5355.0, 2400.0, 1499.0  # probe: its ball, lower than the cutter so that long parts pass over it
XM, YM, ZM = 5445.0, 2460.0, 1440.0  # plate with the master rings, its lower side
XE, RING, CONE = 5530.0, 1502.0, 1505.0  # cutter for edges: x, the ring that touches the part, the point of the cone
# lift spring of the cutter: its middle, the end of its bore, and the way up to the stop
YL, LID, STOP = 2422.0, 1448.4, 0.3
BALL = 1.0  # radius of the ball
with open(HOME.parents[1] / 'electronics/C1/gauge/inputs.csv', encoding='utf-8') as f:
    STAR = {r['name']: float(r['value']) for r in csv.DictReader(f)}  # sizes with which the probe is calculated
XB, YB, ZB, RB = 5640.0, 2205.0, (1471.0, 1483.0), 30.0  # brush
XT, ZT, PAD = 5802.0, 1505.0, 2228.0  # line round which a part is turned over, and the front pad
OPEN = 496.0  # way between the pads when they are open
XC, YC = XP, 2560.0  # the arm as drawn
TOP = 1776.0  # upper side of the base plate of the arm as drawn, its highest place
JAW = 1575.0  # tip of the jaws as drawn
WAY = 79.0  # each jaw closes by this
JW = 22.0  # half the width of a jaw
BED = (4716.0, 5936.0, 2745.0, 2945.0, 1403.0, 1503.0)
RAILS = (2770.0, 2920.0)
SCREW = 2878.0  # y of the ball screw. The scale lies beside it between the rails
PLATE = 1415.0  # upper side of the tool plate
DECK = 1539.0  # lower side of the carriage


def bearing(c, name, group, shape, item, by, how='pressed in'):
    p = c.buy(name, group, shape, item)
    c.hold(p, by, how)
    return p


def bed(c):
    """Aluminium tube at the back with the rails of the arm, and in front of it the plate that carries the tools."""
    g = 'base'
    x0, x1, y0, y1, z0, z1 = BED
    b = c.add('Bed', g, box(*BED), 'bar', AL, cut=[box(x0 - 1, x1 + 1, y0 + 6, y1 - 6, z0 + 6, z1 - 6)], note='tube 200 x 100 x 6')  # fmt: skip
    for n, x in (('left', x0), ('right', x1 - 12)):
        e = c.add(f'Bed web {n}', g, box(x, x + 12, y0 + 6, y1 - 6, z0 + 6, z1 - 6), 'mill', AL)
        c.hold(e, b, 'welded, then the seats of the rails are milled')
    # a pocket of 8 mm below each M36 for its drive board, with a groove for its wires
    pit = [box(x - 18.6, x + 18.6, y - 18.6, y + 18.4, PLATE - 8, PLATE + 1) for x, y in ((XE, YP), (XB, YB))]
    pit += [box(x - 40, x - 18, y - 4, y + 4, PLATE - 6, PLATE + 1) for x, y in ((XE, YP), (XB, YB))]
    t = c.add('Tool plate', g, box(5210, x1, 2165, y0, z0, PLATE), 'mill', AL, cut=pit)
    k = c.add('Tool plate bar', g, box(5215, 5890, y0 - 20, y0, PLATE, PLATE + 25), 'bar', AL)
    c.hold(k, b, 'welded, then milled')
    for x in range(5240, 5890, 90):
        c.screw('M6', 25, (x, y0 - 10, z0), (0, 0, 1), [t, k], sink=6)
    for i, x in enumerate((5385, 5490)):  # the plate alone would bend under the probe
        q = c.add('Tool plate rib', g, box(x, x + 10, 2190, y0 - 20, PLATE, PLATE + 32), 'bar', AL)
        for y in range(2215 + 12 * i, 2720, 98):
            c.screw('M5', 25 if y < 2680 else 20, (x + 5, y, z0), (0, 0, 1), [t, q], sink=5)  # the last one ends below the hose
    for x, y in ((4780, 2845), (5170, 2845), (5530, 2845), (5890, 2845), (5250, 2215), (5880, 2215)):
        f = c.buy('Foot', g, [rod('z', x, y, 16, 1384, 1403), rod('z', x, y, 4, 1403, 1413)], 'rubber foot low')
        c.names[b if y > y0 else t]['cut'].append(rod('z', x, y, 4, z0 - 1, z0 + (7 if y > y0 else 11)))
        c.hold(f, 'shelf', 'stands on it')
        c.hold(
            b if y > y0 else t,
            f,
            'thread M8 on the stud of the foot, turned until all six carry, then its lock nut below',
        )
    for y in RAILS:
        s = c.add('Rail seat', g, box(4745, 5930, y - 10, y + 10, z1, z1 + 8), 'bar', AL)
        c.hold(s, b, 'welded, then milled')
        r = c.buy('Bed rail', g, box(4745, 5930, y - 7.5, y + 7.5, z1 + 8, z1 + 23), 'rail HGR15 long')
        for u in raster(
            5930 - 4745, 60, 120
        ):  # every second hole. The seat is welded to the bed, so its 8 mm carry the thread
            c.screw('M4', 16, (4745 + u, y, z1 + 23), (0, 0, -1), [r, s], sink=5.3)
    return b, t


def travel(c, b):
    """Carriage with its ball screw, and the column on it."""
    g, m, z, y = 'base', 'X', 1524.0, SCREW  # the flange of the nut stays 1 mm above the bed
    p = c.add('X motor plate', g, box(4704, 4716, y - 45, y + 45, 1440, 1555), 'mill', AL, cut=[rod('x', y, z, 19.2, 4703, 4717)])  # fmt: skip
    for a in (y - 33, y + 33):
        for d in (1455, 1485):
            c.screw('M6', 16, (4704, a, d), (1, 0, 0), [p, 'Bed web left'], sink=8)
    mo = c.motor('X motor', g, 'M57', 'x', (y, z), 4704, 1)
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 12, (4716, y + a, z + d), (-1, 0, 0), [p, mo], sink=5)  # flush: the bed stands behind them
    q = c.buy('X coupling', g, rod('x', y, z, 13, 4712.5, 4736, 4.05), 'coupling')
    c.hold(q, mo, 'clamped on the shaft')
    # between thread and seat it is turned to 13 mm, below the ground of its grooves: a closed shoulder that touches the inner ring only
    s = c.buy('X screw', g, [rod('x', y, z, 4, 4726, 4741), rod('x', y, z, 5, 4741, 4761.5), rod('x', y, z, 6.5, 4761.5, 4764), rod('x', y, z, 8, 4764, 5912), rod('x', y, z, 6.5, 5912, 5915), rod('x', y, z, 5, 5915, 5930)], 'ball screw 1610', kg=1.6,
              note=kit.ENDS)  # fmt: skip
    # The pair on the left takes the push both ways, between a step and a cover, and a nut holds it on the shoulder of the screw. The
    # one on the right sits between shoulder and ring and slides in its bore, because the screw gets longer when it is warm
    for n, x in enumerate((4742, 5912)):
        cut = [rod('x', y, z, 13, x + 3.5, x + 21) if n == 0 else rod('x', y, z, 13, x - 1, x + 12.5), rod('x', y, z, 11, x - 1, x + 21)]  # fmt: skip
        h = c.add('X bearing block', g, box(x, x + 20, y - 31, y + 31, 1503, 1541), 'mill', AL, cut=cut)
        for a in (-26, 26):
            c.screw('M4', 40, (x + 10, y + a, 1541), (0, 0, -1), [h, b], sink=4)
        where = (x + 3.5, x + 19.5) if n == 0 else (x + 3, x + 11)
        r = bearing(c, 'X bearing', g, rod('x', y, z, 13, *where, 5), 'bearing 7000 pair' if n == 0 else 'bearing 6000', h, 'pressed in' if n == 0 else 'slides in its bore when the screw gets warm')  # fmt: skip
        c.hold(s, r, 'between its shoulder and the nut' if n == 0 else 'between its shoulder and a ring')
        if n == 0:
            c.cover('X bearing cover', g, 'x', x + 20, 1, (y, z), (23, 23, 17, 16), h, at=(18.5, 6), ring=13.0)
            v = c.buy('X nut ring', g, rod('x', y, z, 9, x - 0.5, x + 3.5, 5), 'shaft nut M10 x 0.75')
            c.hold(v, s, 'its thread, 6 Nm with a socket with four teeth, thread lock of low strength')
        else:
            v = c.buy('X end ring', g, rod('x', y, z, 7.5, x + 11, x + 12, 4.8), 'retaining ring 10')
            c.hold(v, s, 'snaps into its groove')
    k = c.add('Carriage', m, box(XC - 95, XC + 95, 2750, 2942, DECK, DECK + 14), 'mill', AL, cut=[box(XC - 23, XC - 11, y - 25.5, y + 25.5, DECK - 1, DECK + 6)])  # fmt: skip
    for r, y1 in enumerate(RAILS):
        rail = 'Bed rail' + (' 2' if r else '')
        for d in (-60, 60):
            q = block(c, 'Carriage block', m, XC + d, y1, DECK, 61.4, 34, 23.7, 'block HGH15CA', 'x', '-z', rail)
            c.hold(q, rail, 'runs on it')
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 12, (XC + d + a, y1 + e, DECK + 14), (0, 0, -1), [k, q], sink=6)
    # the body of a nut 1610 is 35 to 57 mm long, depending on its maker. It may stand out at the back of the housing
    h = c.add('X nut housing', m, box(XC - 12, XC + 28.5, y - 24.5, y + 24.5, 1507, DECK), 'mill', AL, cut=[rod('x', y, z, 14.1, XC - 13, XC + 30)])  # fmt: skip
    for a in (-20, 20):
        for d in (-4, 22):
            c.screw('M4', 16, (XC + d, y + a, DECK + 14), (0, 0, -1), [k, h], sink=6)
    n = c.buy('X nut', m, [box(XC - 22, XC - 12, y - 24, y + 24, z - 20, z + 20), rod('x', y, z, 14, XC - 12, XC + 24)], 'nut 1610',
              cut=rod('x', y, z, 8.2, XC - 23, XC + 25))  # fmt: skip
    c.hold(n, s, 'runs on it')
    for a in (-19, 19):
        c.screw('M5', 25, (XC - 22, y + a, z), (1, 0, 0), [n, h], sink=5)
    c.axis('X', m, g, 'slide', (1, 0, 0), (0, 0, 0), TRAY_IN - XC, XT - XC, 0, 'M57', 10, 'along the cell, glass scale at the bed', speed=120, accel=300)  # fmt: skip
    # SINO KA300: 25 x 34.5 mm, its head runs beside it. It lies on the bed under the carriage, where no chip and no long part comes
    x, y0 = (TRAY_IN + XT) / 2, 2790.0
    r = c.buy('X scale', g, box(x - 538, x + 538, y0, y0 + 34.5, 1503, 1528), 'glass scale 1 m', note='KA300-970, measures 970 mm in steps of 1 um')  # fmt: skip
    for a in (x - 530, x + 530):
        c.screw('M4', 30, (a, y0 + 15.9, 1528), (0, 0, -1), [r, b], sink=1)
    q = c.buy('X reading head', m, box(XC - 41, XC + 41, y0 + 37.5, y0 + 62.5, 1505, 1526), 'reading head')
    e = c.add('X scale arm', m, box(XC - 41, XC + 41, y0 + 43, y0 + 62.5, 1526, DECK), 'bar', AL, note='set its thickness until the head runs free')  # fmt: skip
    for a in (-34, 34):
        c.screw('M4', 30, (XC + a, y0 + 52.9, DECK + 14), (0, 0, -1), [k, e, q], sink=6)
    return k


def column(c, k):
    """Upright plate with two rails. A slide on it lifts the arm by 130 mm."""
    m, g, yb = 'X', 'Z', 2785.0  # the rails stand on the front of the plate
    lo, hi = DECK + 14, 1818.0
    p = c.add('Column', m, box(XC - 80, XC + 80, yb, yb + 20, lo, hi), 'mill', AL, cut=[box(XC - 14, XC + 14, yb - 1, yb + 21, 1556, 1573)])  # fmt: skip
    for a in (-66, -35, 35, 66):  # a head and its key pass behind the blocks
        c.screw('M6', 30, (XC + a, yb + 13, DECK), (0, 0, 1), [k, p], sink=6)
    for s in (-1, 1):
        r = c.add('Column rib', m, [box(XC + s * 60, XC + s * 72, yb + 20, 2935, lo, 1640), box(XC + s * 60, XC + s * 72, yb + 20, 2870, 1640, 1720), box(XC + s * 60, XC + s * 72, yb + 20, 2835, 1720, hi)], 'mill', AL)  # fmt: skip
        for z in (1600, 1690, 1780):
            c.screw('M6', 30, (XC + s * 66, yb, z), (0, 1, 0), [p, r], sink=7)
        c.screw('M6', 30, (XC + s * 66, 2880, DECK), (0, 0, 1), [k, r], sink=6)
        rail = c.buy('Column rail', m, box(XC + s * 55 - 7.5, XC + s * 55 + 7.5, yb - 15, yb, 1556, 1816), 'rail HGR15')
        for u in raster(260, 60, 60):
            c.screw('M4', 25, (XC + s * 55, yb - 15, 1556 + u), (0, 1, 0), [rail, p], sink=5.3)
    f = 2757.0  # back of the slide
    q = c.add('Z slide', g, box(XC - 85, XC + 85, f - 12, f, 1688, 1816), 'mill', AL)
    for s in (-1, 1):
        rail = 'Column rail' + (' 2' if s > 0 else '')
        for z in (1720, 1783.5):
            b = block(c, 'Z block', g, XC + s * 55, f, z, 61.4, 34, 23.7, 'block HGH15CA', 'z', '+y', rail)
            c.hold(b, rail, 'runs on it')
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 12, (XC + s * 55 + a, f - 12, z + e), (0, 1, 0), [q, b], sink=5)
    # own screw 8 x 2 with its cast nut, in the 28 mm between slide and column
    y = 2771.0
    s = c.buy('Z screw', m, [rod('z', XC, y, 2.5, 1557, 1572), rod('z', XC, y, 3, 1572, 1587), rod('z', XC, y, 4, 1587, 1805), rod('z', XC, y, 3, 1805, 1815)], 'own screw 8 x 2', note='both ends turned to our drawing. Its shoulders push the bearings against the steps in the blocks')  # fmt: skip
    for z, n in ((1576, 'low'), (1804, 'high')):
        h = c.add(f'Z bearing block {n}', m, box(XC - 22, XC + 22, yb - 24, yb, z, z + 12), 'mill', AL, cut=[rod('z', XC, y, 7.5, z + 1, z + 13) if n == 'low' else rod('z', XC, y, 7.5, z - 1, z + 11), rod('z', XC, y, 6, z - 1, z + 13)])  # fmt: skip
        for a in (-15, 15):
            c.screw('M4', 30, (XC + a, yb + 20, z + 6), (0, -1, 0), [p, h], sink=4)
        b = bearing(c, 'Z bearing', m, rod('z', XC, y, 7.5, z + 1, z + 11, 3), 'bearing 696 pair', h)
        c.hold(s, b, kit.PLAY if n == 'high' else kit.SEAT)
    n = c.add('Z nut', g, box(XC - 20, XC + 20, f, f + 24, 1736, 1760), 'mill', AL, cut=[rod('z', XC, y, 4.2, 1735, 1761)], note='cast thread of design/Linear')  # fmt: skip
    for a in (-13, 13):
        c.screw('M4', 25, (XC + a, f - 12, 1748), (0, 1, 0), [q, n], sink=4)
    c.hold(n, s, 'runs on it')
    ym = yb + 20 + 22.0
    mp = c.add('Z motor plate', m, box(XC - 27, XC + 27, yb + 20, yb + 66, 1573, 1579), 'mill', AL, cut=[rod('z', XC, ym, 11.2, 1572, 1580)])  # fmt: skip
    for a in (-22.5, 22.5):
        c.screw('M4', 30, (XC + a, yb, 1576), (0, 1, 0), [p, mp], sink=5)
    mo = c.motor('Z motor', m, 'M42B', 'z', (XC, ym), 1579, -1)
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 10, (XC + a, ym + d, 1573), (0, 0, 1), [mp, mo], sink=0)
    a = c.buy('Z pulley', m, rod('z', XC, y, 7, 1558, 1570, 2.5), 'pulley GT3 20')
    c.hold(a, s, 'clamped')
    e = c.buy('Z motor pulley', m, rod('z', XC, ym, 7, 1558, 1570, 2.5), 'pulley GT3 20')
    c.hold(e, mo, 'clamped')
    for d in (-1, 1):
        t = c.buy('Z belt', m, box(XC + d * 7.6 - 0.6, XC + d * 7.6 + 0.6, y, ym, 1559.5, 1568.5), 'belt GT3 9 mm')
        c.hold(t, a, 'runs on it')
    c.axis('Z', g, m, 'slide', (0, 0, 1), (0, 0, 0), -130, 0, 0, 'M42B', 2, 'lifts the arm', brake=True, speed=50, accel=300, eff=0.4)  # fmt: skip
    return q


def arm(c, slide):
    """Beam towards the aisle with a hanging linear unit, and a glass scale beside it: all diameters are measured along this axis."""
    g = 'Z'
    p = Place((XC, YC + 149.2, TOP), '-y', '+x', '-z')
    base, car = c.stage('Y', g, 'Y', p, 'M42', LONG + 8, start=4, lead=4, speed=100, accel=300, note='towards the aisle, glass scale beside it')  # fmt: skip
    c.names['Y motor']['note'] = 'its shaft cut to 20 mm'
    for s in (-1, 1):
        x0, x1 = sorted((XC + s * 44, XC + s * 54))
        r = c.add('Arm rib', g, [box(x0, x1, 2178, 2745, TOP, 1816), box(x0, x1, 2706, 2745, 1690, TOP)], 'mill', AL)
        for z in (1697, 1752, 1806):
            c.screw('M5', 30, ((x0 + x1) / 2, 2757, z), (0, -1, 0), [slide, r], sink=5)
        for i in range(6):
            c.screw('M4', 30, ((x0 + x1) / 2, 2200 + 86 * i, TOP - 12), (0, 0, 1), [base, r], sink=4)
    # cap and floor make a closed tube of it. An open channel twists thirty times as easily, and the part hangs 200 mm below
    k = c.add('Arm cap', g, box(XC - 44, XC + 44, 2178, 2745, 1808, 1816), 'mill', AL)
    f = c.add('Arm floor', g, box(XC - 44, XC + 44, 2584, 2706, TOP, TOP + 7), 'mill', AL)
    for s in (-1, 1):
        rib = f'Arm rib{" 2" if s > 0 else ""}'
        for y in range(2195, 2745, 75):
            c.screw('M4', 20, (XC + s * 54, y, 1811.5), (-s, 0, 0), [rib, k], sink=2)
        for y in (2600, 2650, 2690):
            c.screw('M3', 16, (XC + s * 54, y, TOP + 3.8), (-s, 0, 0), [rib, f], sink=2)
    # SINO KA200: 16 x 16 mm, its head runs below it
    y, zt = YC + 4 - (LONG + 8) / 2, TOP - 18.8  # the head stays 0.5 mm above the wrist motor
    s = c.buy('Y scale', g, box(XC + 62, XC + 78, y - 231.5, y + 231.5, zt - 16, zt), 'glass scale 370', note='KA200-360, measures 360 mm in steps of 1 um')  # fmt: skip
    for d, a in ((-1, -231.5), (1, 200)):
        q = c.add('Y scale foot', g, box(XC + 54, XC + 62, y + a, y + a + 31.5, zt - 16, TOP), 'mill', AL)
        for u in (12.5, 23.5) if d < 0 else (8, 19):
            c.screw('M4', 16, (XC + 62, y + a + u, TOP - 6), (-1, 0, 0), [q, base], sink=4)
        c.screw('M3', 20, (XC + 78, y + d * 227.5, zt - 7.5), (-1, 0, 0), [s, q], sink=3)
    h = c.buy('Y reading head', 'Y', box(XC + 63, XC + 77, YC - 37, YC + 37, zt - 32.5, zt - 19.5), 'reading head')
    q = c.add('Y head block', 'Y', box(XC + 54, XC + 63, YC - 37, YC + 37, zt - 32.5, zt - 23), 'bar', AL)
    for a in (-28, 28):
        c.screw('M4', 30, (XC + 77, YC + a, zt - 27.6), (-1, 0, 0), [h, q, car])
    return car


def wrist(c, car):
    """Upright axis that turns the gripper: a worm wheel between two bearings, no play because the worm is sprung."""
    g, m = 'Y', 'C'
    lo, hi, zw = 1681.0, TOP - 53, 1703.0
    h = c.add('Wrist', g, box(XC - 54, XC + 54, YC - 46, YC + 46, lo, hi), 'mill', AL,
              cut=[rod('z', XC, YC, 23.5, lo + 2.5, hi + 1), rod('z', XC, YC, 16, lo - 1, lo + 3), rod('x', YC + 29, zw, 11, XC - 46, XC + 55), *(box(XC + 48.5, XC + 55, YC + 9, YC + 47, zw + d - 3.6, zw + d + 3.6) for d in (-15.5, 15.5))],
              note='the worm lies in a bore from the side. The four round pockets beside it are for the heads of the screws of the motor')  # fmt: skip
    for a, d in (
        (-47, 0),
        (47, 0),
        (-38, -40.5),
        (38, -40.5),
    ):  # from below, because the wrist hides the screws of the blocks
        c.screw('M5', 45, (XC + a, YC + d, lo), (0, 0, 1), [h, car], sink=5)
    # The gripper turns by 280 degrees and no loop of cable has room. A slip ring sits in the shaft from above, its turning wires leave below
    # through a groove in the gripper plate, its still ones through a groove on the underside of the carriage
    s = c.add('Wrist shaft', m, rod('z', XC, YC, 12.5, 1669, hi - 1, 5), 'turn', HARD, cut=[rod('z', XC, YC, 6.15, hi - 21.2, hi), box(XC - 3.5, XC + 3.5, YC, YC + 13, 1674, 1679)],
              note='hollow, for the wires of the gripper. Measure the slip ring before its bore is turned. The groove below is milled together with the gripper plate')  # fmt: skip
    ring = c.buy('Wrist slip ring', m, rod('z', XC, YC, 6, hi - 21, hi - 1), 'slip ring 12 wires', note='four wires of the grip motor, six of its encoder, two of the home switch')  # fmt: skip
    c.hold(ring, s, 'a drop of soft glue, so that it can be pulled out')
    c.names[car]['cut'] += [rod('z', XC, YC, 9, hi - 1, hi + 5), box(XC - 4, XC + 4, YC, YC + 47, hi - 1, hi + 5)]
    q = c.add('Slip ring holder', g, rod('z', XC, YC, 8.9, hi, hi + 4.9), 'print', 'PETG', cut=[rod('z', XC, YC, 3, hi - 1, hi + 5), box(XC - 3, XC + 3, YC, YC + 10, hi - 1, hi + 5)], note='its slot holds the still wires, so that this half of the slip ring does not turn')  # fmt: skip
    c.hold(q, car, 'pressed into the round pocket under it, with a drop of glue')
    for z in (lo + 2.5, hi - 13):
        b = bearing(c, 'Wrist bearing', g, rod('z', XC, YC, 23.5, z, z + 12, 12.5), 'bearing 6005', h)
        c.hold(s, b, 'runs in it')
    w = c.buy('Wrist wheel', m, rod('z', XC, YC, 21, zw - 6.4, zw + 6.4, 12.5), 'worm set 40:1')
    c.hold(
        w,
        s,
        'key 5 x 5 x 12 DIN 6885 and retaining compound. The bore of the slip ring leaves no metal for a deeper groove',
    )
    # Plate, rings, wheel and bearings stand in one stack on the shaft. The ring on top holds the outer ring below the carriage
    p = c.sleeve('Wrist ring', m, 'z', (XC, YC), 12.55, 15.0, 1679, lo + 2.5, s)
    c.sleeve('Wrist ring', m, 'z', (XC, YC), 12.55, 15.0, lo + 14.5, zw - 6.4, s)
    c.sleeve(
        'Wrist ring',
        m,
        'z',
        (XC, YC),
        12.55,
        15.0,
        zw + 6.4,
        hi - 13,
        s,
        note='ground to the length that is left, so that the stack has no play',
    )
    q = c.add(
        'Wrist shim',
        g,
        rod('z', XC, YC, 23.4, hi - 1, hi, 20.5),
        'turn',
        'C45',
        note='ground until the wrist turns without play and without force',
    )
    c.hold(q, car, 'the carriage presses it on the upper bearing')
    yw, xm = (
        YC + 29,
        XC + 55.5,
    )  # the motor hangs on a plate of spring steel that lets the worm swing towards the wheel: no play
    q = c.add('Wrist motor plate', g, box(XC + 54, xm, YC - 38, yw + 21.15, lo + 0.5, zw + 19.9), 'sheet', HARD, cut=rod('x', yw, zw, 11.2, XC + 53, xm + 1),
              note='spring steel C75S, 1.5 mm. Between its four screws and the motor 12 mm are free to bend')  # fmt: skip
    mo = c.motor('Wrist motor', g, 'M42P', 'x', (yw, zw), xm, -1)
    for d in (-15.5, 15.5):  # it spreads the force on the thin spring, and the screws end 3 mm deep in the motor
        s = c.add('Wrist motor strip', g, box(XC + 52.5, XC + 54, yw - 19, yw + 19, zw + d - 3, zw + d + 3), 'bar', HARD)
        for a in (-15.5, 15.5):
            c.screw('M3', 6, (XC + 52.5, yw + a, zw + d), (1, 0, 0), [s, q, mo])
    for a in (-32, -14):
        for d in (-13, 11):
            c.screw('M3', 10, (xm, YC + a, zw + d), (-1, 0, 0), [q, h])
    v = c.buy('Wrist worm', g, rod('x', yw, zw, 9, XC - 40, XC + 48, 2.5), 'worm of the set')
    c.hold(v, mo, 'clamped on the shaft, the far end runs in a bush')
    cam = c.buy('Camera', g, [box(XC - 16, XC + 16, YC - 74, YC - 46, 1692, 1722), rod('z', XC, YC - 60, 8, 1684, 1692)], 'camera with ring light')  # fmt: skip
    c.hold(cam, h, 'two M3 into the wrist')
    c.axis('C', m, g, 'turn', (0, 0, 1), (XC, YC, 0), -95, 185, 0, 'M42P', 9, 'turns the gripper, angle sensor on the wheel. A slip ring takes its wires', gear=40.0, speed=90, accel=400, eff=0.5)  # fmt: skip


def gripper(c):
    """Two jaws on one screw with a left and a right thread. They open to 162 mm."""
    m, z1, z0 = 'C', 1679.0, 1669.0
    p = c.add('Gripper plate', m, box(XC - 121, XC + 121, YC - 18, YC + 38, z0, z1), 'mill', AL, cut=[rod('z', XC, YC, 12.5, z0 - 1, z1 + 1), box(XC - 3.5, XC + 3.5, YC + 11, YC + 20, 1674, z1 + 1), box(XC - 3.5, XC + 97, YC + 13, YC + 20, 1674, z1 + 1), box(XC + 95.5, XC + 122, YC + 3.5, YC + 39, z1 - 0.5, z1 + 1)], note='the groove above leads the wires to the grip motor, which stands over a pocket 0.5 deep')  # fmt: skip
    c.hold(p, 'Wrist shaft', 'glued with retaining compound, bore 25 H7/h6, and two pins 3 x 10 in the joint')
    for x in (XC - 12.5, XC + 12.5):  # half in the shaft, half in the plate, drilled together when the glue is hard
        for n in (p, 'Wrist shaft'):
            c.names[n]['cut'].append(rod('z', x, YC, 1.5, z0, z1 + 1))
        q = c.buy('Wrist pin', m, rod('z', x, YC, 1.5, z0, z1), 'dowel pin 3x10')
        c.hold(q, p, 'glued with retaining compound')
    r = c.buy('Jaw rail', m, box(XC - 118, XC + 118, YC - 6, YC + 6, z0 - 8, z0), 'rail MGN12')
    for u in raster(236, 25, 25):
        if abs(u - 118) > 20:  # the shaft ends between the two in the middle
            c.screw('M3', 12, (XC - 118 + u, YC, z0 - 8), (0, 0, 1), [r, p], sink=4.5)
    y, z = YC + 26, 1658.0
    s = c.buy('Jaw screw', m, rod('x', y, z, 4, XC - 122, XC + 135.5), 'screw 8 x 2 left and right')
    for a in (-120, 120):
        x0, x1 = (XC + a - 1, XC + a + 5) if a < 0 else (XC + a - 5, XC + a + 1)
        h = c.add('Jaw screw bearing', m, box(x0, x1, y - 9, y + 9, z - 9, z0), 'mill', POM, cut=[rod('x', y, z, 4.05, x0 - 1, x1 + 1)], note='plain bearing')  # fmt: skip
        for d in (-6.5, 6.5):
            c.screw('M3', 25, ((x0 + x1) / 2, y + d, z - 9), (0, 0, 1), [h, p])
        c.hold(s, h, 'runs in it')
    b = c.add('Grip motor plate', m, box(XC + 121, XC + 126.5, YC - 18, YC + 48, z0, 1721), 'mill', AL, cut=[rod('x', y, 1700, 11.2, XC + 120, XC + 128), rod('x', y, z, 6, XC + 120, XC + 128), box(XC + 120, XC + 123.5, y - 21.4, y + 23, 1678.6, 1722)], note='the motor stands 2.5 mm deep in it, so that its back passes the wrist motor')  # fmt: skip
    for a in (-13, 7):
        c.screw('M3', 16, (XC + 126.5, YC + a, 1674), (-1, 0, 0), [b, p], sink=3.5)
    mo = c.motor('Grip motor', m, 'M42P', 'x', (y, 1700), XC + 123.5, 1, shaft=12)
    for a in (-15.5, 15.5):
        c.screw('M3', 6, (XC + 126.5, y + a, 1715.5), (-1, 0, 0), [b, mo])
    a = c.buy('Grip motor pulley', m, rod('x', y, 1700, 6.5, XC + 127.5, XC + 135.5, 2.5), 'pulley GT3 20')
    c.hold(a, mo, 'clamped')
    e = c.buy('Jaw pulley', m, rod('x', y, z, 15.9, XC + 127.5, XC + 135.5, 4), 'pulley GT3 50')
    c.hold(e, s, 'clamped')
    for d in (-1, 1):
        t = c.buy('Grip belt', m, box(XC + 128.5, XC + 134.5, y + d * 11 - 0.6, y + d * 11 + 0.6, z, 1700), 'belt GT3 6 mm')
        c.hold(t, e, 'runs on it')
    for k, (n, side) in enumerate((('Jaw A', 1), ('Jaw B', -1))):
        X = lambda a, b: sorted((XC + side * a, XC + side * b))  # noqa: B023, E731
        x0, x1 = X(79.5, 114.2)
        q = c.buy('Jaw block', n, box(x0, x1, YC - 13.5, YC + 13.5, z0 - 13, z0 - 3), 'block MGN12C', cut=[box(x0 - 1, x1 + 1, YC - 6.3, YC + 6.3, z0 - 8.4, z0 + 1)])  # fmt: skip
        c.hold(q, r, 'runs on it')
        u = c.add('Jaw carrier', n, [box(x0, x1, YC - 16, YC + 35, 1646, 1656), box(x0, x1, YC + 18, YC + 34, 1656, 1667), box(*X(94, 100.9), YC - 16, YC + 22, 1628, 1646)], 'mill', AL, cut=[rod('x', y, z, 4.2, x0 - 1, x1 + 1)], note='with a cast thread')  # fmt: skip
        mid = (x0 + x1) / 2
        for a in (-7.5, 7.5):
            for d in (-10, 10):
                c.screw('M3', 10, (mid + a, YC + d, 1646), (0, 0, 1), [u, q], sink=3.4)
        c.hold(u, s, 'runs on it')
        x0, x1 = X(82, 94)
        j = c.add('Jaw', n, box(x0, x1, YC - JW, YC + JW, JAW, 1646), 'mill', AL, note='a second pair is only 10 mm wide at the tip, for parts shorter than 48 mm')  # fmt: skip
        for d in (-10, 14):  # from outside, so that a jaw is changed without taking the block off its rail
            c.screw('M4', 12, (XC + side * 100.9, YC + d, 1639), (-side, 0, 0), [u, j], sink=2.5)
        x0, x1 = X(81, 82)
        f = c.add('Jaw pad', n, box(x0, x1, YC - JW, YC + JW, JAW, JAW + 60), 'mill', 'polyurethane', note='1 mm, 90 Shore A, glued, changed when worn')  # fmt: skip
        c.hold(f, j, 'glued')
        c.axis('Grip' if k == 0 else 'Grip B', n, m, 'slide', (-side, 0, 0), (0, 0, 0), 0, WAY, 0, 'M42P', 0.8, 'one motor and one screw move both jaws', gear=2.5, speed=40, accel=300, eff=0.32)  # fmt: skip


def trays(c):
    """Two docks between the webs of the frame. The first tray brings parts, the second takes only good ones."""
    g = 'base'
    for x, n in ((TRAY_IN, 'in'), (TRAY_OUT, 'out')):
        d = c.add(f'Dock {n}', g, box(x - 70, x + 70, 2166, 2672, 1431, 1439), 'mill', AL)
        for y in (2180, 2652):
            q = c.add(f'Dock leg {n}', g, box(x - 70, x + 70, y - 6, y + 6, 1384, 1431), 'mill', AL)
            c.hold(q, 'shelf', 'two M5x16 with washers from below')
            for a in (-50, 50):
                c.screw('M5', 25, (x + a, y, 1439), (0, 0, -1), [d, q], sink=5)
            for a in (-FOOT[n], FOOT[n]):  # beside the ribs of the shelf panel
                c.names[q]['cut'].append(rod('z', x + a, y + (1.5 if y < 2400 else 0), 2.1, 1383, 1398))
        t = c.add(f'Tray {n}', g, box(x - 74, x + 74, 2168, 2670, 1439, FLOOR), 'mill', AL, note='sheet with a rubber mat. Parts may stand 6 mm over its sides')  # fmt: skip
        c.hold(t, d, 'slides in from the aisle, two pins 5 x 16 stop it in the slots of its rear edge')
        for a in (-55, 55):
            c.names[d]['cut'].append(rod('z', x + a, 2666.5, 2.5, 1430, 1440))
            c.names[t]['cut'].append(box(x + a - 2.6, x + a + 2.6, 2664, 2671, 1438, FLOOR + 1))
            c.hold(c.buy('Tray pin', g, rod('z', x + a, 2666.5, 2.5, 1431, 1444), 'dowel pin 5x16'), d, 'pressed in')


def probe(c, t):
    """Our own touch probe. A star of thin spring steel lies between two rings, its hub between two plates, and the stem stands on the hub.

    Star, rings, plates, strip and board have outlines that boxes and bars cannot show. They are drawn as the room that they take, and the shop
    cuts them from electronics/C1/gauge/parts/*.dxf. electronics/C1/gauge/chain.py compares this drawing with the sizes that it calculates with.
    """
    g, q = 'base', STAR
    z, half, p, r = q['star_z_mm'], q['arm_thick_mm'] / 2, q['plate_mm'], q['body_r_mm']
    # lower side of the lower ring, upper side of the upper one. The plates of the hub are as high
    low, top = z - half - p, z + half + p
    floor, end = low - q['stop_mm'], 1462.0
    roof = floor - 4.85  # of the lower room. The board hangs under it, and the strip under the board
    hang = roof - 1.6
    at = lambda u, v, deg: (u * math.cos(math.radians(deg)) - v * math.sin(math.radians(deg)), u * math.sin(math.radians(deg)) + v * math.cos(math.radians(deg)))  # noqa: E731  # fmt: skip
    bar = lambda a, b, *size: rod('z', XP + a, YP + b, *size)  # noqa: E731
    arms = [q['arm_first_deg'] + 120 * k for k in range(3)]
    s = c.add('Probe stand', g, rod('z', XP, YP, 20, PLATE, 1440), 'turn', AL)
    c.screw('M6', 25, (XP, YP, 1403), (0, 0, 1), [t, s], sink=6)
    cut = [bar(0, 0, 12.6, floor, low + 1), bar(0, 0, 4.2, roof - 1, floor + 1), bar(0, 0, 12.6, 1439, roof)]
    cut += [bar(*at(9.0, 2.2, a), 0.8, roof - 1, floor + 1) for a in arms]  # wires of the gauges
    # the passage is lower than the cable is thick, so the stand holds it: no pull reaches the board
    cut.append(box(XP - r - 1, XP - 10, YP - 2.7, YP + 2.7, 1439, 1444.6))
    body = c.add('Probe body', g, bar(0, 0, r, 1440, low), 'turn', AL, cut=cut, note='the upper recess is the stop of the star: turn it in one go with the seat of the ring, 0.95 +0/-0.05 deep. The passage below is 4.6 high and the cable 4.9 to 5.2 mm thick, so the stand holds it')  # fmt: skip
    flat = 'electronics/C1/gauge/parts/'
    below = c.buy('Probe ring', g, bar(0, 0, r, low, z - half, 12), 'ring of the probe', note=f'cut from {flat}ring.dxf')  # fmt: skip
    star = c.buy('Probe star', g, [bar(0, 0, r, z - half, z + half, 12), bar(0, 0, 10.5, z - half, z + half, 1.6)], 'star of the probe', note=f'cut from {flat}star.dxf')  # fmt: skip
    above = c.buy('Probe ring', g, bar(0, 0, r, z + half, top, 12), 'ring of the probe', note=f'cut from {flat}ring.dxf')  # fmt: skip
    lid = c.add('Probe cover', g, bar(0, 0, r, top, end), 'turn', AL, cut=[bar(0, 0, 11.3, top - 1, top + 1.4), bar(0, 0, 2.6, top, end + 1)])  # fmt: skip
    for beside, long, last in ((q['screw_beside_deg'], 10, [body]), (60, 25, [body, s])):
        for a in arms:
            u, v = at(q['screw_r_mm'], 0, a + beside)
            c.screw('M3', long, (XP + u, YP + v, end), (0, 0, -1), [lid, above, star, below, *last], sink=3)
    stem = c.add('Probe stem', g, [bar(0, 0, 1.5, low - 2.8, top), bar(0, 0, 3.5, top, top + 0.8), bar(0, 0, 2, top + 0.8, 1478)], 'turn', HARD,
                 cut=[bar(0, 0, 1, 1474, 1479), *(box(XP + d * 1.6, XP + d * 3, YP - 3, YP + 3, 1467, 1471) for d in (-1, 1))], note='two flats for a spanner of 3.2 mm: hold it there when the stylus is screwed in, or the star takes the torque')  # fmt: skip
    for a, b in ((low, z - half), (z + half, top)):
        h = c.buy('Probe hub plate', g, bar(0, 0, 10.5, a, b, 1.6), 'hub plate of the probe', note=f'cut from {flat}hub.dxf')  # fmt: skip
        c.hold(h, star, 'glued with epoxy of two parts, edge on edge with the lugs of the star')
    c.hold(stem, h, 'its collar of 7 mm stands on it and the nut below pulls it down')
    n = c.buy('Probe nut', g, bar(0, 0, 3, low - 2.4, low, 1.5), 'nut M3')
    c.hold(n, stem, 'thread M3')
    k = c.buy('Probe', g, [bar(0, 0, 1, 1474.8, 1478), bar(0, 0, 1.5, 1478, 1484), bar(0, 0, 0.7, 1484, TIP - 1.5), bar(0, 0, BALL, TIP - 1.5, TIP)], 'stylus M2 with a ball of 2 mm')  # fmt: skip
    c.hold(k, stem, 'thread M2 x 0.4, 3.2 mm long')
    # it stands on the stem, so chips and drops fall beside the hole of the cover. The hub may go down by the way to its stop
    k = c.add('Probe cap', g, bar(0, 0, 6, end + 1.2, end + 2.7), 'turn', POM, cut=bar(0, 0, 2, end, end + 4))
    c.hold(k, stem, 'Ø4 H7/h6 and a drop of retaining compound')
    m = c.buy('Probe board', g, bar(0, 0, 12.2, hang, roof), 'board of the probe', cut=[box(XP + 3.6, XP + 9.8, YP - 2.6, YP + 13, hang - 1, roof + 1), *(bar(*at(9.0, 2.2, a), 0.8, hang - 1, roof + 1) for a in arms)], note=f'cut and milled from {flat}board.dxf')  # fmt: skip
    x, wide = q['rest_x_mm'], q['arm_wide_mm'] / 2
    rest = c.buy('Probe strip', g, box(XP + x - wide, XP + x + wide, YP + q['rest_from_mm'], YP + q['rest_to_mm'], hang - 2 * half, hang), 'strip of the probe', note=f'cut from {flat}strip.dxf, out of the sheet of the star')  # fmt: skip
    c.screw('M3', 6, (XP + x, YP + q['rest_screw_mm'], hang - 2 * half), (0, 0, 1), [rest, m, body])
    c.screw('M3', 6, (XP - 2.5, YP + 8.8, hang), (0, 0, 1), [m, body])
    # a disc for each gauge of 7.1 x 4.5 mm, on top and below
    spots = [(*at(q['grid_at_mm'] - q['arm_back_mm'], q['arm_beside_mm'], a), z) for a in arms]
    spots.append((x, q['rest_to_mm'] - 3.8, hang - half))
    e = c.buy('Probe gauges', g, [bar(a, b, 2.2, h + w * half, h + w * (half + 0.1)) for a, b, h in spots for w in (1, -1)], 'eight strain gauges')  # fmt: skip
    for o in (star, rest):
        c.hold(e, o, 'glued with cyanoacrylate for strain gauges, on both sides at the same place')


def tools(c, t):
    """Probe, stand of the master rings, cutter on a sprung slide and brush."""
    g = 'base'
    probe(c, t)
    r = c.add('Master stand', g, box(XM - 20, XM + 20, YM - 70, YM + 70, PLATE, ZM), 'mill', AL)
    for y in (-50, 50):
        c.screw('M5', 25, (XM, YM + y, 1403), (0, 0, 1), [t, r], sink=5)
    # cutter
    y = 2439.0  # back of its rail
    st = c.add('Cutter stand', g, [box(XE - 30, XE + 30, y, y + 12, PLATE, 1482), box(XE - 30, XE + 30, y + 12, y + 40, PLATE, 1428)], 'mill', AL)  # fmt: skip
    for a in (-20, 20):
        c.screw('M5', 20, (XE + a, y + 26, 1403), (0, 0, 1), [t, st], sink=5)
    rl = c.buy('Cutter rail', g, box(XE - 6, XE + 6, y - 8, y, 1416, 1476), 'rail MGN12')
    for u in raster(60, 25, 50):
        c.screw('M3', 12, (XE, y - 8, 1416 + u), (0, 1, 0), [rl, st], sink=4.5)
    zb = 1437.2  # middle of the block: all four screws lie under the shelf of the holder, behind the motor, and the drill for their heads passes below it
    bl = c.buy('Cutter block', g, box(XE - 13.5, XE + 13.5, y - 13, y - 3, zb - 17.35, zb + 17.35), 'block MGN12C', cut=[box(XE - 6.3, XE + 6.3, y - 8.4, y - 2, 1415, 1470)])  # fmt: skip
    c.hold(bl, rl, 'runs on it. The lift spring pushes it up to the head of the stop screw')
    h = c.add('Cutter holder', g, [box(XE - 22, XE + 22, y - 21, y - 13, 1424, 1448), box(XE - 19.5, XE + 19.5, YP - 19.5, y - 13, 1448, 1460)], 'mill', AL, cut=[box(XE - 18.6, XE + 18.6, y - 22, y - 20.4, 1423, 1448), rod('z', XE, YP, 8, 1447, 1461), rod('z', XE, YP, 16, 1451, 1461), rod('z', XE, YL, 2.5, 1423, LID), rod('z', XE, YL, 1.7, LID - 1, LID + 3), rod('z', XE, YL, 3, LID + 2.5, 1461)], note='Ø5 from below for the lift spring, 24.4 deep, its end flat. Ø6 from above for the head of the stop screw. No burr where Ø3.4 meets the two')  # fmt: skip
    for a in (-10, 10):
        for z in (zb - 7.5, zb + 7.5):
            c.screw('M3', 8, (XE + a, y - 20.4, z), (0, 1, 0), [h, bl], sink=2.8)  # the head lies 0.4 mm behind the motor
    lift(c, t, h)
    m = c.motor('Cutter motor', g, 'M36', 'z', (XE, YP), 1448, 1)
    for a, d in kit.corners('M36'):  # their heads lie below the thread of the ring holder
        c.screw('M3', 6, (XE + a, YP + d, 1451), (0, 0, -1), [h, m])
    q = c.add('Cutter collet', g, rod('z', XE, YP, 6.5, 1461, 1484), 'turn', HARD, cut=[rod('z', XE, YP, 2.5, 1460, 1472.5), rod('z', XE, YP, 4, 1472.5, 1485)], note='Ø5 H7 for the motor and Ø8 H7 for the cutter, bored in one clamping, in line within 0.01')  # fmt: skip
    c.hold(q, m, 'clamped on the shaft from one side')
    k = c.buy('Cutter', g, [rod('z', XE, YP, 4, 1472.5, 1501), rod('z', XE, YP, 3.6, 1501, 1501.4), rod('z', XE, YP, 2.8, 1501.4, 1502.2), rod('z', XE, YP, 2, 1502.2, 1503), rod('z', XE, YP, 1, 1503, CONE - 1), rod('z', XE, YP, 0.4, CONE - 1, CONE)], 'cone cutter', note='its shank of 8 mm cut to 32.5 mm in all with a diamond disc, and a flat of 6 mm for the set screw')  # fmt: skip
    c.hold(k, q, 'clamped from one side')
    v = c.add(
        'Ring holder', g, [rod('z', XE, YP, 16, 1454.5, 1460.5, 9), rod('z', XE, YP, 12.8, 1460.5, 1494, 9)], 'turn', AL
    )
    c.hold(v, h, 'thread M32 x 1, sets how far the cone stands out, then a drop of thread lock of low strength')
    w = c.add('Ring', g, rod('z', XE, YP, 9, 1494, RING, 5.5), 'turn', POM, note='touches the part, so the cone always cuts to the same depth')  # fmt: skip
    c.hold(w, v, 'pressed in')
    c.parts[-1]['shapes'].append(rod('z', XE, YP, 13, 1494, 1496, 5.5))
    # brush
    s = c.add('Brush stand', g, box(XB - 25, XB + 25, YB - 25, YB + 25, PLATE, 1452), 'mill', AL, cut=[box(XB - 18.2, XB + 18.2, YB - 18.2, YB + 18.2, PLATE - 1, 1445), rod('z', XB, YB, 8, 1444, 1453), *(rod('z', XB + 17.5 * a, YB + 17.5 * d, 1.5, PLATE - 1, 1445) for a in (-1, 1) for d in (-1, 1))])  # fmt: skip
    for a, d in ((-21.4, -21.4), (21.4, 21.4)):
        c.screw('M4', 20, (XB + a, YB + d, 1403), (0, 0, 1), [t, s], sink=4)
    m = c.motor('Brush motor', g, 'M36', 'z', (XB, YB), 1445, 1, shaft=16)
    for a, d in kit.corners('M36'):
        c.screw('M3', 8, (XB + a, YB + d, 1452), (0, 0, -1), [s, m], sink=3)
    q = c.add('Brush collet', g, rod('z', XB, YB, 7, 1454, ZB[0]), 'turn', HARD, cut=[rod('z', XB, YB, 2.5, 1453, 1461), rod('z', XB, YB, 3, 1461, ZB[0] + 1)], note='Ø5 H7 for the motor and Ø6 H7 for the shank of the brush, bored in one clamping')  # fmt: skip
    c.hold(q, m, 'clamped on the shaft from one side')
    b = c.buy('Brush', g, [rod('z', XB, YB, RB, ZB[0], ZB[1], 0), rod('z', XB, YB, 3, 1461.5, ZB[0])], 'nylon brush', note='the one in the shop is 75 mm wide: cut its hairs to 60 mm while it turns, and its shank of 6 mm to 9 mm')  # fmt: skip
    c.hold(b, q, 'its shank clamped from one side')


def lift(c, t, h):
    """Spring that lifts the slide of the cutter, and the screw that stops it.

    The slide weighs 2.9 N and the ring shall press with 2 N, so the spring needs 4.9 N. It stands in a bore of the holder, closed all round.
    The screw passes through the spring into a foot on the tool plate. Its head stands over a rim in the holder: there the slide stops.
    So spring and stop pull at the same foot, and the weight of the slide alone keeps the foot down. The tool plate needs no hole.
    As drawn the ring touches a part, and the head stands STOP above the rim: by so much the slide rises when the part leaves.
    One turn of the screw is 0.5 mm. Sums: cutterspring.py.
    """
    g = 'base'
    # the back edge stands 0.4 mm before the rail, so the foot cannot turn with the screw
    f = c.add('Stop foot', g, [box(XE - 12, XE + 12, 2418.6, 2425.6, PLATE, 1420), box(XE - 12, XE + 12, 2425.6, 2430.6, PLATE, 1418.8)], 'mill', ST, cut=rod('z', XE, YL, 1.5, PLATE - 1, 1421), note='thread M3 right through, square to the lower face')  # fmt: skip
    c.hold(f, t, 'stands on it, the weight of the slide keeps it down. The rail behind it keeps it from turning')
    n = c.buy('Stop nut', g, rod('z', XE, YL, 2.75, 1420, 1421.8, 1.5), 'nut M3 thin')
    c.hold(n, f, 'thread M3, locks the stop screw on it. Flat spanner 5.5, at most 3.5 mm thick, from the front')
    under = n
    for z in (1421.8, 1422.3):
        r = c.buy('Spring shim', g, rod('z', XE, YL, 3, z, z + 0.5, 1.5), 'shim ring 3x6x0.5', note='215 g laid on the ring must press it down, 120 g must not. If 215 g do not, take out one shim or both: 0.15 N each')  # fmt: skip
        c.hold(r, under, 'lies on it, the lift spring keeps it down')
        under = r
    s = c.add('Spring seat', g, rod('z', XE, YL, 2.4, 1422.8, 1426.5, 1.6), 'turn', POM, note='closes the bore of the spring from below, so no chip comes in')  # fmt: skip
    c.hold(s, under, 'lies on it, the lift spring keeps it down')
    q = c.buy('Lift spring', g, rod('z', XE, YL, 2.285, 1426.5, LID, 1.83), 'compression spring 0.457x4.57x38.1')
    c.hold(q, s, 'stands on it, in the bore of the holder, 21.9 long instead of 38.1: 4.8 N')
    up = LID + 2.5 + STOP
    v = c.buy('Stop screw', g, [rod('z', XE, YL, 1.5, up - 35, up), rod('z', XE, YL, 2.75, up, up + 3)], 'screw M3x35', note='sets the ring 87.3 mm above the tool plate when no part is there, 87.1 to 87.5 allowed. Hex key 2.5 from above')  # fmt: skip
    c.hold(v, f, 'thread M3, locked by the stop nut')
    d = c.add('Stop cover', g, rod('z', XE, YL, 3, 1456.8, 1459.8), 'turn', POM, cut=rod('z', XE, YL, 0.8, 1458, 1460), note='keeps chips off the stop screw. A thin self-tapping screw in its hole pulls it out')  # fmt: skip
    c.hold(d, h, 'pressed in by hand until it is flush')


def turner(c, t):
    """Two pads press on the ends of a part and turn it over. The front one is driven, the back one follows the length."""
    g, m = 'base', 'Turn'
    f = c.add('Turner block', g, box(XT - 25, XT + 25, 2175, 2219, PLATE, 1530), 'mill', AL, cut=[rod('y', XT, ZT, 13, 2174, 2216), rod('y', XT, ZT, 11.5, 2174, 2220)])  # fmt: skip
    for a in (-15, 15):
        c.screw('M6', 25, (XT + a, 2197, 1403), (0, 0, 1), [t, f], sink=6)
    xm = XT - 58
    p = c.add('Turner plate', g, box(xm - 24, XT + 25, 2169, 2175, PLATE, 1530), 'mill', AL, cut=[rod('y', XT, ZT, 11.5, 2168, 2176), rod('y', xm, ZT, 11.2, 2168, 2176)], note='holds the front bearing in its bore')  # fmt: skip
    for a in (-18, 18):
        for z in (1440, 1524):
            c.screw('M4', 16, (XT + a, 2169, z), (0, 1, 0), [p, f], sink=4)
    s = c.add('Turner shaft', m, [rod('y', XT, ZT, 5, 2156, 2223), rod('y', XT, ZT, 8, 2223, PAD - 2)], 'turn', HARD)
    for y in (2175, 2208):
        b = bearing(c, 'Turner bearing', g, rod('y', XT, ZT, 13, y, y + 8, 5), 'bearing 6000', f)
        c.hold(s, b, 'between the sleeves')
    for a, e in ((2167, 2175), (2183, 2208), (2216, 2223)):  # from the wheel to the collar of the shaft, one stack
        c.sleeve(
            'Turner sleeve',
            m,
            'y',
            (XT, ZT),
            5.05,
            7.0,
            a,
            e,
            s,
            'pushed on it, the wheel presses the stack against the collar',
        )
    q = c.add('Front pad', m, rod('y', XT, ZT, 7, PAD - 2, PAD), 'mill', 'polyurethane')
    c.hold(q, s, 'glued')
    mo = c.motor('Turner motor', g, 'M42', 'y', (xm, ZT), 2175, -1, shaft=20)
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 10, (xm + a, 2169, ZT + d), (0, 1, 0), [p, mo], sink=0)
    w = c.buy('Turner wheel', m, rod('y', XT, ZT, 25.4, 2156, 2167, 5), 'pulley GT3 80')
    c.hold(w, s, 'clamped')
    e = c.buy('Turner pulley', g, rod('y', xm, ZT, 6.5, 2156, 2167, 2.5), 'pulley GT3 20')
    c.hold(e, mo, 'clamped')
    for d in (-1, 1):
        b = c.buy('Turner belt', g, box(xm, XT, 2157, 2166, ZT + d * 15 - 0.6, ZT + d * 15 + 0.6), 'belt GT3 9 mm')
        c.hold(b, e, 'runs on it')
    c.axis('Turn', m, g, 'turn', (0, 1, 0), (XT, 0, ZT), 0, 180, 0, 'M42', 90, 'turns a part over', gear=4.0, speed=120, accel=240)  # fmt: skip
    # back pad: rail and screw at a wall beside the part. Everything lies in front of the bed, also for the longest part
    k, F = 'Pad', PAD + OPEN
    x = 5924.0
    a = c.add('Side wall', g, box(x, x + 12, 2184, 2745, PLATE, 1545), 'mill', AL)
    for y in range(2215, 2745, 100):
        c.screw('M5', 25, (x + 6, y, 1403), (0, 0, 1), [t, a], sink=5)
    r = c.buy('Pad rail', g, box(x - 8, x, 2212, 2743, 1519, 1531), 'rail MGN12 long')
    for u in raster(2743 - 2212, 25, 75):
        c.screw('M3', 12, (x - 8, 2212 + u, 1525), (1, 0, 0), [r, a], sink=4.5)
    y0, y1 = F - 28, F + 17.4
    b = c.buy('Pad block', k, box(x - 13, x - 3, y0, y1, 1511.5, 1538.5), 'block MGN12H', cut=[box(x - 8.4, x - 2, y0 - 1, y1 + 1, 1518.7, 1531.3)])  # fmt: skip
    c.hold(b, r, 'runs on it')
    s = c.add('Pad carriage', k, [box(x - 24, x - 13, y0, F + 18, 1488, 1539), box(x - 32, x - 13, F - 18, F + 5, 1440, 1488)], 'mill', AL, cut=[rod('y', x - 22, 1450, 4.2, F - 20, F + 6)], note='with a cast thread')  # fmt: skip
    for d in (-10, 10):
        for z in (-10, 10):
            c.screw('M3', 10, (x - 24, F - 5.3 + d, 1525 + z), (1, 0, 0), [s, b], sink=4)
    h = c.add('Pad arm', k, box(XT - 13, x - 24, F + 6.5, F + 18, 1490, 1520), 'mill', AL, cut=[rod('y', XT, ZT, 8, F + 6, F + 17), rod('y', XT, ZT, 6.9, F + 16, F + 19)])  # fmt: skip
    for z in (1494, 1504):
        c.screw('M4', 25, (x - 13, F + 12.2, z), (-1, 0, 0), [s, h], sink=2)
    j = c.buy('Pad bearing', k, rod('y', XT, ZT, 8, F + 7, F + 17, 4), 'bearing 688 pair')
    c.hold(j, h, 'pushed against the step with retaining compound, which holds it when the pad goes back')
    q = c.add('Back pad', k, [rod('y', XT, ZT, 7.5, F + 2, F + 6), rod('y', XT, ZT, 5.5, F + 6, F + 7), rod('y', XT, ZT, 4, F + 7, F + 19.9)], 'turn', HARD, note='turns freely')  # fmt: skip
    c.hold(q, j, 'between its shoulder and a ring')
    c.sleeve('Pad sleeve', k, 'y', (XT, ZT), 4.05, 5.5, F + 17, F + 18.2, q, 'pushed on it')
    v = c.buy('Pad ring', k, rod('y', XT, ZT, 5.8, F + 18.2, F + 19, 3.8), 'retaining ring 8')
    c.hold(v, q, 'snaps into its groove')
    v = c.add('Back pad face', k, rod('y', XT, ZT, 7, F, F + 2), 'mill', 'polyurethane')
    c.hold(v, q, 'glued')
    xs, zs = x - 22, 1450.0
    s2 = c.buy('Pad screw', g, [rod('y', xs, zs, 2.5, 2206, 2224), rod('y', xs, zs, 4, 2224, 2731), rod('y', xs, zs, 2.5, 2731, 2741)], 'own screw 8 x 2', note='both ends turned to our drawing. Its shoulders push the bearings against the steps in the blocks')  # fmt: skip
    for n, y in enumerate((2213, 2731)):
        e = c.add('Pad screw block', g, box(xs - 12, x, y, y + 11, zs - 14, zs + 14), 'mill', AL, cut=[rod('y', xs, zs, 5.5, y + 1 - 2 * n, y + 12 - 2 * n), rod('y', xs, zs, 4.4, y - 1, y + 12)])  # fmt: skip
        for d in (-9, 9):
            c.screw('M4', 20, (x + 12, y + 5.5, zs + d), (-1, 0, 0), [a, e], sink=3)
        i = bearing(c, 'Pad screw bearing', g, rod('y', xs, zs, 5.5, y + 1 - n, y + 11 - n, 2.5), 'bearing 685 pair', e)
        c.hold(s2, i, kit.PLAY if n else kit.SEAT)
    n = c.add('Pad motor plate', g, box(xs - 22, x, 2184, 2190, zs - 22, zs + 22), 'mill', AL, cut=[rod('y', xs, zs, 11.2, 2183, 2191)])  # fmt: skip
    c.hold(n, a, 'welded')
    mo = c.motor('Pad motor', g, 'M42P', 'y', (xs, zs), 2184, 1)
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 6, (xs + a, 2190, zs + d), (0, -1, 0), [n, mo], sink=3)
    u = c.buy('Pad coupling', g, rod('y', xs, zs, 9.5, 2192.5, 2211.75, 2.5), 'coupling small')
    c.hold(u, mo, 'clamped')
    c.axis('Pad', k, g, 'slide', (0, -1, 0), (0, 0, 0), 0, OPEN - 15, 0, 'M42P', 2, 'presses with 60 N, seen in the current of its motor', speed=50, accel=300, eff=0.35)  # fmt: skip


def supply(c, t):
    """Suction with two filter cassettes, air, control and housing."""
    g = 'base'
    x0, x1 = 4626, 4764
    f = c.buy('Filter box', g, box(x0, x1, 2172, 2330, 1390, 1500), 'filter box', note='one cassette for aluminium, one for steel. A pin tells the control which one is in')  # fmt: skip
    a = c.motor('Fan', g, 'M36', 'y', (x0 + 69, 1445), 2356, -1, item='M36F')
    c.hold(f, 'shelf', 'stands on it, slides out')
    b = c.add('Control box', g, box(x0, x1, 2396, 2715, 1390, 1500), 'sheet', SHEET, cut=box(x0 + 1.5, x1 - 1.5, 2397.5, 2713.5, 1391.5, 1501), note='input board and terminals. The drives stand in the cells cabinet')  # fmt: skip
    c.hold(b, 'shelf', 'four rubber-coated magnets 22 x 6 under it, 40 N each, on the steel sheet')
    # the card lies flat. Its lower edge with the terminals of the probe looks along +x, its right edge with the others along +y
    x, y, z = x0 + 64, 2560, 1403.5
    e = c.buy('Input board', g, [box(x - 60, x + 60, y - 80, y + 80, z, z + 1.6), box(x - 50, x + 50, y - 80, y + 80, z + 1.6, z + 15), box(x - 60, x + 60, y - 70, y + 70, z + 1.6, z + 15)], 'card C1', note='electronics/C1/gauge, its price stands in inputs/more.csv')  # fmt: skip
    for u, v in ((-76, 55.5), (75.8, 55.8), (-75.8, -55.8), (75.8, -55.8)):  # its holes, electronics/C1
        i = c.buy('Board spacer', g, rod('z', x - v, y + u, 2.75, 1391.5, z), 'board spacer M3x12')
        c.screw('M3', 5, (x - v, y + u, 1390), (0, 0, 1), [b, i])
        c.screw('M3', 5, (x - v, y + u, z + 1.6), (0, 0, -1), [e, i])
    a, d = x0 + 1.5, (y - 80, y + 40)  # rail of 35 x 7.5, sheet of 1 mm
    i = c.buy('Terminal rail', g, box(a, a + 7.5, *d, 1450, 1485), 'terminal rail', cut=[box(a + 1, a + 9, *d, 1455, 1480), *(box(a - 1, a + 6.5, *d, z, z + 4) for z in (1450, 1481))])  # fmt: skip
    c.rivets('Rivets terminal rail', g, b, i, 'x', [(y - 65, 1467.5), (y + 25, 1467.5)], x0, 1, 2.5)
    # from the nozzle along the back, down between both trays, and under the first one into the side of the filter box
    # 40 mm outside, the largest that one of 32 mm inside has. The rings of its clips are printed to the hose that is there
    # its top stays at 1475: a part comes down to 1479 over it when the ball goes into a hole
    r, up, xh, yh = HOSE, 1475 - HOSE, 5581, 2704
    way = [rod('x', yh, up, r, HOSE_X, xh + r), rod('y', xh, up, r, 2470, yh), rod('y', xh, up, r, 2440, 2470, 16), rod('z', HOSE_X, yh, r, HOSE_Z, up)]
    way += [rod('y', HOSE_X, HOSE_Z, r, 2250, yh), rod('x', 2250, HOSE_Z, r, x1, HOSE_X)]
    h = c.buy('Hose', g, way, 'hose 32 mm')
    c.hold(h, f, 'plugged into its side, under the first tray')
    for i, x in enumerate((5385, 5490)):
        rib = f'Tool plate rib{" 2" if i else ""}'
        c.names[rib]['cut'].append(box(x - 1, x + 11, 2680, 2726, 1432.5, 1448))  # the last 45 mm of the rib are lower, the hose lies there
        q = c.add('Hose clip', g, [box(x, x + 10, 2660, 2681, 1447, 1455), box(x, x + 10, 2680, 2725, 1432.5, 1470), box(x, x + 10, 2725, 2728, 1440, 1470)], 'print', 'PETG', cut=rod('x', yh, up, r + 0.05, x - 1, x + 11), note='open above, the hose snaps into it')  # fmt: skip
        c.screw('M3', 16, (x + 5, 2667.5, 1455), (0, 0, -1), [q, rib], sink=0)
        c.hold(h, q, 'pressed into its open ring of 40.1 mm')
    n = c.add('Nozzle', g, [box(XE + 15, XE + 22, YP - 20, YP + 20, 1470, 1496), rod('y', xh, up, 15.95, 2440, 2470), box(xh - 16, xh + 16, 2412, 2440, 1436, 1483.5), box(5552, xh - 16, 2412, 2438.5, 1436, 1475), box(XE + 15, 5560, YP - 20, 2412, 1462, 1470)], 'print', 'PETG', note='beside the cutter, a second branch goes to the brush')  # fmt: skip
    c.hold(n, h, 'plugged in')
    w = c.add('Brush nozzle', g, [box(5600, 5607, 2178, 2232, 1440, 1494), box(5560, 5600, 2190, 2220, 1418, 1444), box(5560, 5588, 2220, 2412, 1418, 1444)], 'print', 'PETG')  # fmt: skip
    c.hold(w, n, 'plugged in')
    # its cover looks to the side: standing up it would reach 5 mm into the way of the largest part
    k, at = c.pump('Air pump', g, (5275, 2624, PLATE + 26), '+x', '+y', inlet=False, note='1.2 litres of air a minute at 1.5 bar and 3,600 rpm')
    q = c.add('Air pump bracket', g, [box(5229, 5327, 2599, 2601, PLATE, PLATE + 46), box(5229, 5327, 2599, 2619, PLATE, PLATE + 2)], 'sheet', AL, note='folded from 2 mm. Screw the pump to it before it goes on the plate')
    c.pump_screws(k, at, q, 12, 2)
    for x in (5236, 5320):
        c.screw('M4', 10, (x, 2610, PLATE + 2), (0, 0, -1), [q, t])
    m = c.buy('Air pump silencer', g, at.rod('w', 40.9, -2, 6.5, -55.5, -30.5), 'silencer G1/8', note='it lets the air in and keeps dust out')
    c.hold(m, k, 'thread G1/8, turned in by hand')
    for n, x in (('Puff valve', 5228), ('Cutter air valve', 5253)):
        v = c.add(n, g, box(x, x + 15, 2545, 2590, PLATE, PLATE + 50), 'buy', 'valve 24 V 5 mm hose', kg=0.06, note='its price stands with the wiring. Its size is an assumption, the drawing of the maker has not been seen')  # fmt: skip
        c.hold(v, t, 'two M3 through its body into the plate')
    v = c.add('Shake sensor', g, box(XP - 58, XP - 34, YP - 12, YP + 12, PLATE, PLATE + 10), 'buy', 'acceleration sensor on a board', kg=0.01, note='beside the probe, its price stands with the wiring. Its size of 24 x 24 mm with a cover is an assumption')  # fmt: skip
    c.hold(v, t, 'glued flat on the plate: on a soft stand it would feel itself')
    lo, hi = 1386, 1822
    doors = [(4777, 4950), (5022, 5195), (5267, 5440), (5512, 5685)]
    # Every wall has folded edges of 14 mm. The one on the shelf takes M4 screws. At the right it points outwards, under the tool plate no key would reach it
    e, t = 14, 1.5
    walls = {
        'left': ([box(4616, 4617.5, 2152, 2950, lo, hi), box(4617.5, 4617.5 + e, 2166, 2930, lo, lo + t), box(4617.5, 4617.5 + e, 2166, 2930, hi - t, hi),
                  box(4617.5, 4617.5 + e, 2152, 2152 + t, lo + 20, hi - 20), box(4617.5, 4617.5 + e, 2950 - t, 2950, lo + 20, hi - 20)], [(4626.5, y) for y in (2358, 2740, 2910)]),
        'right': ([box(5942, 5943.5, 2152, 2950, lo, hi), box(5943.5, 5943.5 + e, 2166, 2930, lo, lo + t), box(5942 - e, 5942, 2166, 2930, hi - t, hi),
                   box(5942 - e, 5942, 2152, 2152 + t, lo + 20, hi - 20), box(5942 - e, 5942, 2950 - t, 2950, lo + 20, hi - 20)], [(5951.5, y) for y in (2200, 2560, 2900)]),
        'back': ([box(4617.5, 5942, 2950, 2951.5, lo, hi), box(4640, 4710, 2950 - e, 2950, lo, lo + t), box(4640, 5920, 2950 - e, 2950, hi - t, hi)], [(4655, 2942), (4695, 2942)]),
        'roof': ([box(4616, 5943.5, 2152, 2951.5, hi, hi + t)], []),
        'front': ([box(4616, 5943.5, 2150, 2152, lo, hi), box(4640, 5920, 2152, 2152 + e, lo, lo + 2), box(4640, 5920, 2152, 2152 + e, hi - 2, hi)], [(x, 2160) for x in (4785, 4990, 5230, 5476, 5724, 5880)]),
    }  # fmt: skip
    for n, (s, feet) in walls.items():
        q = c.add(f'Housing {n}', g, s, 'sheet', SHEET, cut=openings(doors) if n == 'front' else [])
        if feet:
            c.hold(q, 'shelf', f'{len(feet)} M4 through its folded edge, a strip of felt 2 mm under it')
            c.through(q, 'M4', 'z', feet, lo - 1, lo + t + 1)
        if n == 'front':
            hatches(c, g, q, doors)
    row = lambda a, b, k: [a + (b - a) * i / (k - 1) for i in range(k)]  # noqa: E731
    for n, x in (('left', 4625.5), ('right', 5934.0)):
        c.rivets(
            'Rivets roof',
            g,
            'Housing roof',
            f'Housing {n}',
            'z',
            [(x, y) for y in row(2190, 2910, 5)],
            hi + t,
            -1,
            2 * t,
        )
        c.rivets(
            'Rivets back',
            g,
            'Housing back',
            f'Housing {n}',
            'y',
            [(x, z) for z in row(lo + 40, hi - 40, 4)],
            2951.5,
            -1,
            2 * t,
        )
        c.rivets(
            'Rivets front',
            g,
            'Housing front',
            f'Housing {n}',
            'y',
            [(x, z) for z in row(lo + 40, hi - 40, 4)],
            2150,
            1,
            2 + t,
        )
    c.rivets(
        'Rivets roof',
        g,
        'Housing roof',
        'Housing back',
        'z',
        [(x, 2942) for x in row(4660, 5900, 7)],
        hi + t,
        -1,
        2 * t,
    )
    c.rivets(
        'Rivets roof',
        g,
        'Housing roof',
        'Housing front',
        'z',
        [(x, 2160) for x in row(4660, 5900, 7)],
        hi + t,
        -1,
        2 + t,
    )


# The bar that locks all four hatches. A person pushes it to the left with its knob. Then two hooks stand in front of each hatch, and the
# key at its end is in the lock. Drawn locked. Pushed back to the right by SLIDE, the hooks stand in front of notches and every hatch opens.
SLIDE = 30.0
BAR = (2138.0, 2144.0)  # the webs of the frame end at 2136 and carry the pull on a hatch
PIN = 122.5  # from the middle of a hatch to the next web, where a pin carries the bar
LOCK, LTOP = 4660.0, 1696.0  # middle and upper end of the lock. It hangs head down
KEY = (2178.5, LTOP - 183.7)  # y and z of the key: 17.5 mm from the back of the lock, 34.3 mm beyond its upper holes
CONTACT = [1 + 6 * i for i in range(6)]  # spring contacts, from the middle of the hatch
ZC = 1410.75  # their height: the middle of the bridge board
STUDS = (-7, 39)  # they hold the contact block
CARRIER = ((4687.5, 1519.5), (4697.2, 1524.5))  # x and z of the screws between the key arm and its carrier


def openings(doors):
    cut = []
    for p, q in doors:
        m = (p + q) / 2
        cut += [box(p + 3, q - 3, 2149, 2153, 1425, 1800), box(m - 1, m + 33, 2149, 2153, 1408, 1420)]
        cut += [rod('y', m + x, 1414, 1.5, 2149, 2153) for x in STUDS]
    # the neck of the key carrier passes here, and a key for the release of the lock when there is no power
    return cut + [box(4680.5, 4732.5, 2149, 2153, 1515.5, 1531), rod('y', LOCK, LTOP - 83.4, 8, 2149, 2153)]


def hatches(c, g, front, doors):
    middle = [(p + q) / 2 for p, q in doors]
    y0, y1 = BAR
    pins = [middle[0] - PIN, *(m + PIN for m in middle)]
    shapes = [box(4643, pins[-1] + 8.5, y0, y1, 1386.5, 1405)]
    shapes += [box(x - 38.5, x + 6.8, y0, y1, 1405, 1424) for x in pins]
    shapes += [box(m + d - 10, m + d + 10, y0, y1, 1405, 1418) for m in middle for d in (-55, 55)]
    slots = [box(x - SLIDE - 4.5, x + 4.5, y0 - 1, y1 + 1, 1407.7, 1416.3) for x in pins]
    # one plunge of a cutter of 20 mm takes 2 mm off the back of each hook at its left edge, 6 mm long: so it pulls a hatch shut
    slots += [rod('z', m + d - 10, y1 + 8, 10, 1405, 1419) for m in middle for d in (-55, 55)]
    pinned = [(4676, 1395.7), (4690, 1395.7)]
    slots += [rod('y', x, h, 2, y0 - 1, y1 + 1) for x, h in pinned]
    bar = c.add('Lock bar', g, shapes, 'sheet', ST, cut=slots, note='cut from one sheet of 6 mm, then the back of its hooks is milled')  # fmt: skip
    for x in pins:
        n = c.add('Lock bar pin', g, [rod('y', x, 1412, 4, 2137, 2150), rod('y', x, 1412, 7, 2144.3, 2150)], 'turn', ST)  # fmt: skip
        c.screw('M5', 12, (x, 2152, 1412), (0, -1, 0), [front, n])
        c.hold(bar, n, 'hangs on the five pins and slides')
    c.names[bar]['cut'].append(rod('y', 4655, 1396, 2.5, y0 - 1, y1 + 1))
    k = c.buy(
        'Lock bar knob',
        g,
        [rod('y', 4655, 1396, 10, 2118, 2138), rod('y', 4655, 1396, 2.5, 2138, y1)],
        'ball knob 20',
        note='with a stud M5x16',
    )
    c.hold(k, bar, 'thread M5 on its stud, glued with thread lock of high strength')
    for m in middle:
        h = c.buy('Hatch', g, box(m - 83, m + 83, 2148.5, 2153.5, 1425.5, 1799.5), 'hatch sheet')
        # the front lies 1.5 mm behind the hatch, a strip fills that. Bars inside carry the threads: front and hatch are too soft or thin
        s = c.buy('Hatch hinge', g, box(m - 60, m + 60, 2146.5, 2148.5, 1790.75, 1810.75), 'hatch hinge')
        q = c.add('Hinge strip', g, box(m - 60, m + 60, 2148.5, 2150, 1802, 1812), 'sheet', SHEET)
        i = c.add('Hinge bar', g, box(m - 60, m + 60, 2152, 2160, 1802, 1812), 'bar', AL)
        o = c.add('Hinge plate', g, box(m - 60, m + 60, 2153.5, 2159.5, 1789.5, 1799), 'bar', AL)
        for x in (m - 50, m - 18, m + 18, m + 50):
            c.screw('M3', 12, (x, 2146.5, 1807), (0, 1, 0), [s, q, front, i])
            c.screw('M3', 12, (x, 2146.5, 1794.5), (0, 1, 0), [s, h, o])
        # one rail stiffens the lower edge, is the handle, and stands behind the hooks. Notches let the hooks through when the bar is open
        r = c.add('Hatch rail', g, [box(m - 83, m + 83, 2124, 2148.5, 1420, 1440), box(m - 83, m - 38, 2145.5, 2148.5, 1406, 1420),
                                    box(m - 12, m + 72, 2145.5, 2148.5, 1406, 1420), box(m - 10, m + 43, 2136.5, 2145.5, 1406, 1420)], 'mill', AL,
                  cut=[box(m - 3, m + 35, 2146.9, 2149, 1405, 1421), box(m - 3, m + 35, 2145.9, 2149, 1415.8, 1421), box(m - 60, m + 60, 2128, 2143, 1428, 1441)])  # fmt: skip
        for x in (m - 72, m - 24, m + 24, m + 72):
            c.screw('M4', 10, (x, 2153.5, 1433 if abs(x - m) < 50 else 1430), (0, -1, 0), [h, r], sink=1.5)
        # six springs touch a small board in the rail. Which pads belong together differs from hatch to hatch and cannot be seen
        e = c.buy('Bridge board', g, box(m - 3, m + 35, 2146.9, 2148.5, 1406, 1415.5), 'bridge board', note='own board, design/Gauge/bridge. The number of the board is the number of the hatch')  # fmt: skip
        c.hold(e, r, 'glued into its pocket, flush with the lower edge')
        # the lip above the springs goes into a pocket of the rail. Chips that fall past an open hatch land on it
        o = c.add('Contact block', g, [box(m - 11.5, m + 43.5, 2152, 2162, 1405, 1424), box(m - 0.5, m + 32.5, 2150, 2152, 1408.5, 1419.5), box(m - 0.5, m + 32.5, 2146.3, 2150, 1416.5, 1419.5)], 'mill', POM,
                  cut=[*(rod('y', m + x, ZC, 0.7, 2149, 2163) for x in CONTACT), *(rod('y', m + x, 1414, 1.6, 2151, 2163) for x in STUDS)])  # fmt: skip
        for x in STUDS:  # nothing may stand out of the front here
            i = c.buy('Contact stud', g, rod('y', m + x, 1414, 1.5, 2150, 2165), 'press-in stud M3x15')
            c.hold(i, front, 'pressed in, flush outside')
            n = c.buy('Contact nut', g, rod('y', m + x, 1414, 3, 2162, 2164.4, 1.5), 'nut M3')
            c.hold(n, i, 'thread M3')
            c.hold(o, n, 'pressed against the front')
        for x in CONTACT:
            i = c.buy('Spring contact', g, rod('y', m + x, ZC, 0.66, 2148.5, 2163.6), 'spring contact')
            c.hold(i, o, 'pressed in')
        i = c.buy('Contact board', g, box(m - 2, m + 34, 2162, 2163.6, 1405.5, 1417.5), 'contact board', cut=[rod('y', m + x, ZC, 0.7, 2161, 2164) for x in CONTACT])  # fmt: skip
        c.hold(i, o, 'soldered to the six springs')
    # the lock hangs behind the front. Its release can be turned from outside with a key when there is no power
    y, z = KEY
    top, low = LTOP - 5.4, LTOP - 149.4
    body = [box(LOCK - 21, LOCK + 21, 2161, 2196, LTOP - 161.6, LTOP), box(LOCK - 21, LOCK + 21, 2152, 2161, LTOP - 134, LTOP - 14), box(LOCK - 15, LOCK + 15, 2162.6, 2196, LTOP - 192, LTOP - 161.6)]  # fmt: skip
    key = [
        box(LOCK + 16, LOCK + 16 - 27.4, y - 4.85, y + 4.85, z - 3, z + 3),
        box(LOCK + 16, LOCK + 60.1, y - 7.5, y + 7.5, z - 1.5, z + 1.5),
    ]
    lock = c.buy('Lock', g, body, 'guard lock', cut=[box(LOCK + 16, LOCK - 14, y - 5.2, y + 5.2, z - 3.4, z + 3.4)], note='locked by a spring, 24 V open it. Also locked without power')  # fmt: skip
    for h in (low, top):
        s = c.add('Lock spacer', g, box(LOCK - 21, LOCK + 21, 2152, 2161, h - 5, h + 5), 'mill', AL)
        n = c.add(
            'Lock nut bar', g, box(LOCK - 21, LOCK + 21, 2196, 2210.5, h - 7, h + 5), 'mill', ST, note='two threads M5'
        )
        for x in (-15, 15):
            c.screw('M5', 60, (LOCK + x, 2150, h), (0, 1, 0), [front, s, lock, n])
    # Nobody may take the key off its bar and leave it in the lock. So its screws have heads that a usual tool does not turn, those of
    # the carrier cannot be reached from outside, and two pins stand beside the screws of the arm and of the key
    # Its upper end covers the slot in the front, locked and open, or a finger would reach the gripper through it
    arm = c.add('Key arm', g, [box(4660, 4700, y1 + 0.2, 2149.2, 1388, 1536), box(4646, 4738, y1 + 0.2, 2149.2, 1510, 1536)], 'mill', ST, cut=[rod('y', x, h, 2, 2143, 2150) for x, h in pinned], note='drill it for its pins together with the bar')  # fmt: skip
    for x in (4669, 4683, 4697):
        for h in (1391.3, 1400.2):
            c.screw('M3', 8, (x, y0, h), (0, 1, 0), [bar, arm], sink=3)
    for x, h in pinned:
        i = c.buy('Key arm pin', g, rod('y', x, h, 2, y0 + 0.5, y0 + 10.5), 'dowel pin 4x10')
        c.hold(i, arm, 'pressed in')
    holes = [(4710, y - 4.5), (4710, y + 4.5)]
    carrier = c.add('Key carrier', g, [box(4682, 4700, 2149.2, 2165, z + 4, 1530), box(4683, 4721, 2165, 2187, z + 1.5, 1530)], 'mill', AL,
                    cut=[rod('z', a, b, 1.5, z + 1, z + 9) for a, b in holes], note='all screws of the key, its carrier and its arm get heads that only turn one way. Drill it for the pins when the key is set')  # fmt: skip
    for x, h in CARRIER:
        c.screw('M3', 20, (x, 2187, h), (0, -1, 0), [carrier, arm], sink=22)
    q = c.buy('Lock key', g, key, 'lock key', cut=[rod('z', a, b, 1.5, z - 2, z + 2) for a, b in holes])
    for x in (4705, 4715):
        c.screw('M4', 12, (x, y, z - 1.5), (0, 0, 1), [q, carrier])
    for a, b in holes:
        i = c.buy('Key pin', g, rod('z', a, b, 1.5, z - 1.5, z + 8.5), 'dowel pin 3x10')
        c.hold(i, carrier, 'pressed in')


def hose_clip(c):
    """Holds the hose between both trays, on the side of the first dock."""
    x, y = TRAY_IN + 70, 2652
    q = c.add('Hose clip low', 'base', [box(x, x + 8, y - 6, y + 6, 1385, 1431), box(x + 8, HOSE_X + 16, y - 6, y + 6, HOSE_Z - 8, HOSE_Z + 8), rod('y', HOSE_X, HOSE_Z, HOSE + 2.5, y - 6, y + 6)], 'print', 'PETG', cut=rod('y', HOSE_X, HOSE_Z, HOSE + 0.05, y - 7, y + 7))  # fmt: skip
    for z in (1390, 1426):
        c.screw('M3', 16, (x + 8, y, z), (-1, 0, 0), [q, 'Dock leg in 2'], sink=0)
    c.hold('Hose', q, 'pushed through its ring of 40.1 mm')


def last(c):
    """Small parts drawn after all others, so that no other part got a new number: set screws of cutter and brush, lid of the control box."""
    g = 'base'
    for item, on, x, y, z, r in (
        ('M3x4', 'Cutter collet', XE, YP, 1465.75, 2.5),
        ('M3x3', 'Cutter collet', XE, YP, 1474.0, 4.0),
        ('M3x3', 'Cutter collet', XE, YP, 1480.0, 4.0),
        ('M3x4', 'Brush collet', XB, YB, 1457.5, 2.5),
        ('M3x4', 'Brush collet', XB, YB, 1466.0, 3.0),
    ):
        long = float(item[3:])
        s = c.buy('Collet screw', g, rod('x', y, z, 1.5, x + r, x + r + long), f'set screw {item}')
        c.names[on]['cut'].append(rod('x', y, z, 1.5, x + r - 0.5, x + r + long))
        c.hold(s, on, 'thread M3 in its side, 0.6 Nm, with thread lock of low strength')
    x0, x1, y0, y1, z = 4626, 4764, 2396, 2715, 1500
    v = c.add('Control box lid', g, [box(x0 - 1.5, x1 + 1.5, y0, y1, z, z + 1.5), box(x0 - 1.5, x0, y0, y1, z - 14, z), box(x1, x1 + 1.5, y0, y1, z - 14, z)], 'sheet', SHEET)  # fmt: skip
    for x, w in ((x0, 1), (x1, -1)):
        for y in (y0 + 20, y1 - 20):
            n = c.buy('Control box nut', g, rod('x', y, z - 7, 3, *sorted((x, x + 11 * w))), 'rivet nut M4')
            c.names['Control box']['cut'].append(rod('x', y, z - 7, 3, x - 2, x + 2))
            c.hold(n, 'Control box', 'squeezed into its hole of 6 mm')
            c.screw('M4', 8, (x - 1.5 * w, y, z - 7), (w, 0, 0), [v, n])


def build():
    c = Cell()
    b, t = bed(c)
    wrist(c, arm(c, column(c, travel(c, b))))
    gripper(c)
    trays(c)
    tools(c, t)
    turner(c, t)
    supply(c, t)
    # between two webs of the frame, over the motor of X. Nobody gets there from the aisle
    cable_entry(c, 'Housing back', Place((4664, 2951.5, 1606), '+x', '+z', '+y'), 60, 4, 1.5)
    hose_clip(c)  # these two last, so that no other part gets a new number
    c.shroud('base', 'Filter box', 'Fan', 4695, 2330, 1445, [(u, w) for u in (-54, 54) for w in (-48, 48)], 54.5, 'four M3x12 into brass inserts of the printed box', radial=True)
    last(c)
    return c


def on_shelf(c):
    """What each shelf panel carries: the bed with all that hangs on it rests on six feet, and is far stiffer than the panels."""
    stands = (
        'Dock',
        'Tray',
        'Filter',
        'Fan',
        'Control',
        'Housing',
        'Hatch',
        'Hinge',
        'Lock',
        'Key',
        'Hose',
        'Bridge',
        'Contact',
        'Spring',
        'Rivets',
    )
    mid = lambda p, k: (p['lo'][k] + p['hi'][k]) / 2  # noqa: E731
    own = [p for p in c.parts if p['name'].startswith(stands)]
    rest = [p for p in c.parts if not p['name'].startswith(stands)]
    feet = [p for p in c.parts if p['base'] == 'Foot']
    kg = sum(p['kg'] for p in rest)
    at = [sum(p['kg'] * mid(p, k) for p in rest) / kg for k in (0, 1)]
    n = len(feet)
    m = [sum(mid(p, k) for p in feet) / n for k in (0, 1)]
    # plane through six springs of the same strength
    a = [[sum((mid(f, i) - m[i]) * (mid(f, j) - m[j]) for f in feet) for j in (0, 1)] for i in (0, 1)]
    d = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    e = [at[0] - m[0], at[1] - m[1]]
    s = [(a[1][1] * e[0] - a[0][1] * e[1]) / d, (a[0][0] * e[1] - a[1][0] * e[0]) / d]
    rows = [dict(name=f['name'], x=mid(f, 0), y=mid(f, 1), kg=round(kg * (1 / n + s[0] * (mid(f, 0) - m[0]) + s[1] * (mid(f, 1) - m[1])), 3)) for f in feet]  # fmt: skip
    for p in own:
        k = max(1, round((p['hi'][0] - p['lo'][0]) / 200))
        for i in range(k):
            x = p['lo'][0] + (i + 0.5) * (p['hi'][0] - p['lo'][0]) / k
            # bar, hatches and lock hang on the front, which stands on the edge of the shelf at 2151
            rows.append(
                dict(name=p['name'], x=round(x, 1), y=round(max(mid(p, 1), 2151.0), 1), kg=round(p['kg'] / k, 4))
            )
    rows.append(dict(name='parts in the trays', x=TRAY_IN, y=2390, kg=6.0))
    rows.append(dict(name='parts in the trays', x=TRAY_OUT, y=2390, kg=6.0))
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
    print('files of the gauge cell that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
