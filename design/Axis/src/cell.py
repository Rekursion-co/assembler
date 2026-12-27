"""Draws the axis cell: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv, axes.csv and on_shelf.csv.

python design/Axis/src/cell.py [--check]. World of the factory in mm: x along the aisle, y from the outside (0) into the aisle, z up.
The cell stands in the south-west above the tunnel of the board loader, on legs of its own over the bearers of the tunnel. A table with two
trays runs along x below a fixed portal. On the portal a carriage runs along y with a gripper, an upright driver, a driver that lies
along y, and a probe. The parts of an axis lie in line in the tray, so the cell only has to push them together and to turn the screws.
"""

import csv
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, block, box, rod, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'polyurethane': 1.2, 'polycarbonate': 1.2})
AL, ST, HARD, SHEET, POM, SOFT = 'EN AW-6082', 'S275', 'C45', 'EN AW-5754', 'POM-C', 'polyurethane'

XL = 1196.0  # middle of the tray at the lift, design/Lift/inputs/places.csv
XT = 1047.0  # line of the tools
R1, R2 = 185.0, 665.0  # rails of the table
YC = (R1 + R2) / 2  # its screw
C0, PLACE = (
    XL + 155,
    155.0,
)  # middle of the table as drawn: its first place stands at the lift. Places are this far from its middle
YS, YN = 80.0, 770.0  # ends of a tray in the cell
STRIP, PALLET = 2425.0, 2433.0  # lower side of a tray and the face on which the nests stand
SHAFT = 2466.0  # line of the shafts of a drive in its nests
TIP = 2505.0  # tips of all tools when they are up, and the highest place of a full tray
CY = 450.0  # the carriage as drawn: the line of the upright driver
PROBE, GRIP, UP, SIDE = -81.5, -48.0, 0.0, 48.0  # tools along y from there
OPEN, WAY = 46.0, 43.0  # half the way between the open jaws, and how far each one closes
BIT = 60.0  # point of the lying bit in front of its driver
BAR = 762.0  # hook bar of a tray in the cell
OUT = -862.0  # the hook goes this far to the lift
SHUT = 322.0  # way of the shutter


def bed(c):
    """Two tubes on four legs, and between them the sill of the portal."""
    g = 'base'
    tubes = {}
    for y, n in ((R1, 'south'), (R2, 'north')):
        for x0, x1, side in ((396, 866, 'west'), (986, 1752, 'east')):
            tubes[y, side] = c.add(f'Bed tube {side} {n}', g, box(x0, x1, y - 30, y + 30, 2341, 2381), 'bar', AL, cut=[box(x0 - 1, x1 + 1, y - 26, y + 26, 2345, 2373)], note='tube 60 x 40 x 4, the wall under the rail 8 mm')  # fmt: skip
    s = c.add('Sill', g, box(866, 986, 42, 858, 2341, 2381), 'bar', AL, cut=[box(872, 980, 76, 784, 2347, 2373)], note='tube with plugs welded in at both ends')  # fmt: skip
    for t in tubes.values():
        c.hold(t, s, 'welded, then the seats of the rails are milled')
    e = c.add('End beam', g, box(1700, 1752, R1 + 30, R2 - 30, 2341, 2375), 'bar', AL, cut=[box(1706, 1742, R1 + 29, 395, 2347, 2369), box(1706, 1742, 455, R2 - 29, 2347, 2369)])  # fmt: skip
    c.hold(e, tubes[R1, 'east'], 'welded')
    for y, n in ((R1, 'south'), (R2, 'north')):
        r = c.buy('Table rail', g, box(440, 1690, y - 7.5, y + 7.5, 2381, 2396), 'rail HGR15 long')
        for i in range(14):
            x = 470 + 91.5 * i
            on = tubes[y, 'west'] if x < 866 else s if x < 986 else tubes[y, 'east']
            c.screw('M4', 12, (x, y, 2396), (0, 0, -1), [r, on], sink=9)
        for x, side in ((831, 'west'), (1591, 'east')):
            k = c.add('Leg', g, box(x - 20, x + 20, y - 20, y + 20, 1999, 2341), 'bar', AL, cut=[box(x - 16, x + 16, y - 16, y + 16, 1998, 2342)], note='tube 40 x 40 x 4')  # fmt: skip
            c.hold(k, tubes[y, side], 'welded')
            f = c.buy('Foot', g, rod('z', x, y, 16, 1980, 1999), 'rubber foot low')
            c.hold(f, 'shelf', 'stands on the tunnel over one of its bearers, with a bolt through it')
            c.hold(k, f, 'set by its screw until all four carry')
            a = (x + 20, x + 90) if x < 1000 else (x - 90, x - 20)
            q = c.add('Leg gusset', g, box(*a, y - 3, y + 3, 2241, 2341), 'mill', AL, note='cut off at 45 degrees')
            c.hold(q, k, 'welded')
    for x in (831, 1591):
        b = c.add('Leg brace', g, box(x - 3, x + 3, R1 + 20, R2 - 20, 2241, 2341), 'mill', AL)
        c.hold(b, 'Leg' if x < 1000 else 'Leg 2', 'welded')
    return tubes, s, e


def table(c, sill, end):
    """Plate on six rail blocks with two places for trays, moved by a ball screw."""
    g, m = 'base', 'X'
    x0, x1 = C0 - 310, C0 + 310
    t = c.add('Table', m, box(x0, x1, 78, 782, 2409, 2419), 'mill', AL, cut=[box(C0 + s * PLACE - 90, C0 + s * PLACE + 90, 225, 625, 2408, 2420) for s in (-1, 1)])  # fmt: skip
    for y in (R1, R2):
        rail = 'Table rail' + (' 2' if y == R2 else '')
        for d in (-250, 0, 250):
            b = block(c, 'Table block', m, C0 + d, y, 2409, 61.4, 34, 23.7, 'block HGH15CA', 'x', '-z', rail)
            c.hold(b, rail, 'runs on it')
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 12, (C0 + d + a, y + e, 2419), (0, 0, -1), [t, b], sink=5)
    for s in (-1, 1):
        for d in (-130, 130):
            q = c.add('Table strip', m, box(C0 + s * PLACE + d - 5, C0 + s * PLACE + d + 5, 78, YN, 2419, STRIP), 'mill', POM)  # fmt: skip
            c.hold(q, t, 'glued and pinned')
        k = c.buy('Contact block', m, box(C0 + s * PLACE + 90, C0 + s * PLACE + 130, YN, 782, 2439, 2451), 'contact block', note='motor and home switch of the axis are plugged into the tray')  # fmt: skip
        c.hold(k, 'Stop', 'two M3')
    for a, b in ((x0, x0 + 4), (C0 - 4.2, C0 + 4.2), (x1 - 4, x1)):
        q = c.add('Guide', m, box(a, b, 78, YN, 2419, 2432), 'mill', POM, note='a leaf spring in it presses the tray to the other side')  # fmt: skip
        c.hold(q, t, 'M3 from below')
    s = c.add('Stop', m, box(x0 + 5, x1 - 5, YN, 782, 2419, 2439), 'mill', AL)
    for d in (-280, -60, 60, 280):
        c.screw('M5', 20, (C0 + d, 776, 2409), (0, 0, 1), [t, s], sink=5)
    # bits wait at the left edge: upright ones in the first row, lying ones behind them
    r = c.add('Bit rack', m, [box(x0 - 45, x0 + 30, 240, 395, 2399, 2409), box(x0 - 45, x0 - 1, 240, 395, 2409, 2446)], 'mill', POM,
              cut=[rod('z', x0 - 22, 270 + 30 * i, 3.4, 2430, 2447) for i in range(5)])  # fmt: skip
    for y in (260, 375):
        c.screw('M5', 12, (x0 + 22, y, 2419), (0, 0, -1), [t, r], sink=5)
    for i in range(5):
        b = c.buy('Spare bit', m, rod('z', x0 - 22, 270 + 30 * i, 3.2, 2436, 2461), 'bit')
        c.hold(b, r, 'stands in it')
    # ball screw 12 x 10
    y, z = YC, 2393.0
    h = c.add('X nut housing', m, box(C0 + 285, C0 + 315, y - 25, y + 25, 2378, 2409), 'mill', AL, cut=[rod('x', y, z, 11.1, C0 + 284, C0 + 316)])  # fmt: skip
    for a in (-19, 19):
        for d in (298, 306):
            c.screw('M4', 16, (C0 + d, y + a, 2419), (0, 0, -1), [t, h], sink=5)
    n = c.buy('X nut', m, [box(C0 + 277, C0 + 285, y - 20, y + 20, z - 14.8, z + 14.8), rod('x', y, z, 11, C0 + 285, C0 + 317)], 'nut 1210',
              cut=rod('x', y, z, 6.2, C0 + 276, C0 + 318))  # fmt: skip
    for a in (-15, 15):
        c.screw('M4', 16, (C0 + 277, y + a, z), (1, 0, 0), [n, h])
    s = c.buy('X screw', g, [rod('x', y, z, 6, 984, 1737), rod('x', y, z, 4, 960, 984)], 'ball screw 1210', kg=0.7)
    c.hold(n, s, 'runs on it')
    a = c.add('X bearing block left', g, box(962, 980, y - 20, y + 20, 2381, 2407), 'mill', AL, cut=[rod('x', y, z, 8, 961, 981)])  # fmt: skip
    for d in (-14, 14):
        c.screw('M4', 30, (971, y + d, 2407), (0, 0, -1), [a, sill], sink=4)
    b = c.buy('X bearing left', g, rod('x', y, z, 8, 966, 976, 4), 'bearing 688 pair')
    c.hold(b, a, 'pressed in')
    c.hold(s, b, 'slides in it')
    a = c.add('X bearing block right', g, box(1702, 1722, y - 26, y + 26, 2375, 2408), 'mill', AL, cut=[rod('x', y, z, 14, 1701, 1723)])  # fmt: skip
    for d in (-20, 20):
        c.screw('M5', 40, (1712, y + d, 2408), (0, 0, -1), [a, end], sink=5)
    b = c.buy('X bearing right', g, rod('x', y, z, 14, 1703, 1721, 6), 'bearing 7001 pair')
    c.hold(b, a, 'pressed in, held by a ring')
    c.hold(s, b, 'shoulder and nut')
    p = c.add('X motor plate', g, box(1752, 1760, y - 33, y + 33, 2341, 2424), 'mill', AL, cut=[rod('x', y, z, 19.2, 1751, 1761)])  # fmt: skip
    for d in (-24, 24):
        c.screw('M6', 20, (1760, y + d, 2351), (-1, 0, 0), [p, end], sink=6)
    m2 = c.buy('X motor', g, [box(1760, 1835, y - 28.2, y + 28.2, z - 28.2, z + 28.2), rod('x', y, z, 4, 1739, 1760)], 'M57')  # fmt: skip
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 12, (1752, y + a, z + d), (1, 0, 0), [p, m2], sink=5)
    q = c.buy('X coupling', g, rod('x', y, z, 12.5, 1726, 1751, 6.05), 'coupling')
    c.hold(q, m2, 'clamped on the shaft')
    c.axis('X', m, g, 'slide', (1, 0, 0), (0, 0, 0), -599, 28, 0, 'M57', 10, 'table with the trays. It starts gently, so that the frame and the gauge cell on it stay quiet', speed=100, accel=100)  # fmt: skip
    p = pallet(c, 'Tray', m, C0 + PLACE)
    c.hold(p, t, 'lies on two strips, a spring and the stop hold it')


def pallet(c, name, group, x):
    lugs = [box(x + s * 32, x + s * 38, 756, YN, PALLET, 2450) for s in (-1, 1)]
    return c.add(name, group, [box(x - 150, x + 150, YS, YN, STRIP, PALLET), *lugs, rod('x', BAR, STRIP + 20, 3, x - 38, x + 38)], 'mill', AL, note='nests of a set are screwed to it')  # fmt: skip


def portal(c, sill):
    """Two legs and a beam with the rails of the carriage on its right side."""
    g = 'base'
    south = c.add('Portal leg south', g, box(866, 956, 44, 74, 2381, 2650), 'mill', AL)
    north = c.add('Portal leg north', g, box(866, 956, 786, 856, 2381, 2650), 'bar', AL, cut=[box(872, 950, 792, 850, 2402, 2618)], note='tube with plugs')  # fmt: skip
    for x in (886, 936):
        c.screw('M8', 50, (x, 59, 2341), (0, 0, 1), [sill, south], sink=8)
        for y in (800, 842):
            c.screw('M8', 50, (x, y, 2341), (0, 0, 1), [sill, north], sink=8)
    b = c.add('Beam', g, box(896, 956, 60, 856, 2650, 2750), 'bar', AL, cut=[box(901, 948, 84, 776, 2655, 2745)], note='tube 100 x 60 x 5 with plugs, the wall under the rails 8 mm')  # fmt: skip
    for x in (911, 941):
        c.screw('M8', 110, (x, 67, 2750), (0, 0, -1), [b, south], sink=8)
        for y in (800, 842):
            c.screw('M8', 110, (x, y, 2750), (0, 0, -1), [b, north], sink=8)
    for z in (2667, 2733):
        r = c.buy('Beam rail', g, box(956, 971, 60, 852, z - 7.5, z + 7.5), 'rail HGR15 beam')
        for i in range(10):
            c.screw('M4', 12, (971, 98 + 80 * i, z), (-1, 0, 0), [r, b], sink=9)
    return b


def carriage(c, beam):
    """Plate on four rail blocks with its ball screw."""
    g, m, x, z = 'base', 'Y', 972.0, 2700.0
    p = c.add('Carriage', m, box(984, 996, CY - 92, CY + 72, 2612, 2778), 'mill', AL, cut=[box(983, 987.5, CY - 13, CY - 3, 2679, 2721)])  # fmt: skip
    for w, n in ((2667, ''), (2733, ' 2')):
        for d in (-43, 43):
            b = block(
                c, 'Carriage block', m, 984, CY + d, w, 61.4, 34, 23.7, 'block HGH15CA', 'y', '-x', 'Beam rail' + n
            )
            c.hold(b, 'Beam rail' + n, 'runs on it')
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 12, (996, CY + d + a, w + e), (-1, 0, 0), [p, b], sink=5)
    n = c.buy('Y nut', m, [box(x - 14.8, x + 14.8, CY - 12, CY - 4, z - 20, z + 20), rod('y', x, z, 12, CY - 4, CY + 28)], 'nut 1204',
              cut=rod('y', x, z, 6.2, CY - 13, CY + 29))  # fmt: skip
    h = c.add('Y nut plate', m, box(958, 984, CY - 4, CY + 10, 2677, 2723), 'mill', AL, cut=[rod('y', x, z, 12.1, CY - 5, CY + 11)])  # fmt: skip
    for d in (-16, 16):
        c.screw('M5', 16, (x, CY - 12, z + d), (0, 1, 0), [n, h])
    for d in (-19.5, 19.5):
        c.screw('M4', 16, (996, CY + 3, z + d), (-1, 0, 0), [p, h], sink=4)
    s = c.buy('Y screw', g, [rod('y', x, z, 6, 78, 832), rod('y', x, z, 4, 44, 78), rod('y', x, z, 4, 832, 852)], 'ball screw 1204')  # fmt: skip
    c.hold(n, s, 'runs on it')
    for y, e in ((60, 'south'), (834, 'north')):
        b = c.add(f'Y bearing block {e}', g, box(956, 983, y, y + 16, 2686, 2714), 'mill', AL, cut=[rod('y', x, z, 8, y - 1, y + 17)])  # fmt: skip
        for d in (-11.2, 11.2):
            c.screw('M4', 30, (983, y + 8, z + d), (-1, 0, 0), [b, beam], sink=4)
        q = c.buy('Y bearing', g, rod('y', x, z, 8, y + 3, y + 13, 4), 'bearing 688 pair')
        c.hold(q, b, 'pressed in')
        c.hold(s, q, 'clamped between two nuts')
    xm = 874.5
    q = c.add('Y motor plate', g, box(852, 952, 54, 60, 2672, 2728), 'mill', AL, cut=[rod('y', xm, z, 11.2, 53, 61)])
    for d in (-20, 20):
        c.screw('M5', 14, (926, 54, z + d), (0, 1, 0), [q, beam], sink=5)
    o = c.buy('Y motor', g, [box(xm - 21.15, xm + 21.15, 60, 111.2, z - 21.15, z + 21.15), rod('y', xm, z, 2.5, 44, 60)], 'M42')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 10, (xm + a, 54, z + d), (0, 1, 0), [q, o], sink=0)
    a = c.buy('Y pulley', g, rod('y', x, z, 7, 45, 53, 4), 'pulley GT3 20')
    c.hold(a, s, 'clamped')
    e = c.buy('Y motor pulley', g, rod('y', xm, z, 7, 45, 53, 2.5), 'pulley GT3 20')
    c.hold(e, o, 'clamped')
    for d in (-1, 1):
        t = c.buy('Y belt', g, box(xm, x, 46, 52, z + d * 7.6 - 0.6, z + d * 7.6 + 0.6), 'belt GT3 6 mm')
        c.hold(t, a, 'runs on it')
    c.axis('Y', m, g, 'slide', (0, 1, 0), (0, 0, 0), 134 - CY, 748 - CY, 0, 'M42', 4, 'tools along a tray', speed=100, accel=200, eff=0.85)  # fmt: skip
    # shelf over the beam with the motors that lift the tools
    k = c.add('Motor shelf', m, box(938, 996, CY - 92, CY + 84, 2778, 2784), 'mill', AL, cut=[rod('z', 960, CY + t + 14, 11.2, 2777, 2785) for t in (GRIP, UP, SIDE)])  # fmt: skip
    for y in (-86, -30, 28, 66):
        c.screw('M4', 16, (990, CY + y, 2784), (0, 0, -1), [k, p], sink=3)
    return p, k


def slide(c, plate, shelf, group, y, name, note):
    """Upright way for one tool: a rail with two blocks, and beside it a screw of our own that a belt drives from above."""
    m, xs, ys = 'Y', 1003.0, y + 14
    T = lambda s: f'{name} {s}'  # noqa: E731
    r = c.buy(T('rail'), m, box(996, 1004, y - 15, y - 3, 2612, 2786), 'rail MGN12')
    for z in (2626, 2696, 2766):
        c.screw('M3', 10, (1004, y - 9, z), (-1, 0, 0), [r, plate], sink=4.5)
    s = c.add(T('slide'), group, [box(1009, 1017, y - 23, y + 4.5, 2620, 2786), box(1009, 1017, y - 23, y + 23, 2586, 2700)], 'mill', AL)  # fmt: skip
    for z in (2703, 2768):
        b = c.buy(T('block'), group, box(999, 1009, y - 22.5, y + 4.5, z - 17.35, z + 17.35), 'block MGN12C', cut=[box(998, 1004.4, y - 15.3, y - 2.7, z - 18, z + 18)])  # fmt: skip
        c.hold(b, r, 'runs on it')
        for a in (-10, 10):
            for d in (-7.5, 7.5):
                c.screw('M3', 8, (1017, y - 9 + a, z + d), (-1, 0, 0), [s, b], sink=3.4)
    n = c.add(T('nut'), group, box(997, 1009, y + 5, y + 23, 2674, 2700), 'mill', AL, cut=[rod('z', xs, ys, 4.2, 2673, 2701)], note='cast thread of design/Linear')  # fmt: skip
    for d in (7.4, 20.6):
        c.screw('M3', 12, (1017, y + d, 2687), (-1, 0, 0), [s, n], sink=3.4)
    v = c.buy(T('screw'), m, [rod('z', xs, ys, 4, 2598, 2756), rod('z', xs, ys, 2.5, 2756, 2795)], 'own screw 8 x 2')
    c.hold(n, v, 'runs on it')
    h = c.add(T('bearing block'), m, box(996, 1010, y + 5, y + 23, 2746, 2772), 'mill', AL, cut=[rod('z', xs, ys, 5.5, 2756, 2773), rod('z', xs, ys, 4.2, 2745, 2757)])  # fmt: skip
    for d in (7.5, 20.5):
        c.screw('M3', 16, (984, y + d, 2750), (1, 0, 0), [plate, h], sink=3.4)
    q = c.buy(T('bearing'), m, rod('z', xs, ys, 5.5, 2757, 2767, 2.5), 'bearing 685 pair')
    c.hold(q, h, 'pressed in')
    c.hold(v, q, 'clamped between two nuts')
    o = c.buy(T('lift motor'), m, [box(938.9, 981.1, ys - 21.15, ys + 21.15, 2754, 2778), rod('z', 960, ys, 2.5, 2778, 2794)], 'M42P')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 8, (960 + a, ys + d, 2784), (0, 0, -1), [shelf, o], sink=2)
    a = c.buy(T('pulley'), m, rod('z', xs, ys, 6.8, 2786, 2794, 2.5), 'pulley GT3 20')
    c.hold(a, v, 'clamped')
    e = c.buy(T('motor pulley'), m, rod('z', 960, ys, 6.8, 2786, 2794, 2.5), 'pulley GT3 20')
    c.hold(e, o, 'clamped')
    for d in (-1, 1):
        t = c.buy(T('belt'), m, box(960, xs, ys + d * 7.4 - 0.6, ys + d * 7.4 + 0.6, 2787, 2793), 'belt GT3 6 mm')
        c.hold(t, a, 'runs on it')
    low = {'Gripper': -50, 'Upright': -60, 'Side': -70.3}[name]
    c.axis(name, group, m, 'slide', (0, 0, 1), (0, 0, 0), low, 0, 0, 'M42P', 2, note, speed=40, accel=300, eff=0.4)
    return s


def gripper(c, s, y):
    """Two jaws along x on one screw with a left and a right thread."""
    g = 'Gripper'
    b = c.add('Gripper body', g, [box(XT - 78, XT + 78, y - 20, y + 20, 2578, 2586), box(1017, 1025, y - 22, y + 22, 2578, 2640)], 'mill', AL)  # fmt: skip
    for a in (-17, 17):
        for z in (2596, 2630):
            c.screw('M4', 12, (1009, y + a, z), (1, 0, 0), [s, b], sink=4)
    r = c.buy('Jaw rail', g, box(XT - 77, XT + 77, y - 6, y + 6, 2570, 2578), 'rail MGN12')
    for a in (-70, -45, -20, 5, 45, 70):
        c.screw('M3', 10, (XT + a, y, 2570), (0, 0, 1), [r, b], sink=4.5)
    z = 2555.0
    v = c.buy('Jaw screw', g, rod('x', y, z, 4, XT - 89, XT + 88), 'screw 8 x 2 left and right')
    # the bearings at the left end hold the screw along x: they say where the middle of the jaws is
    h = c.add('Jaw screw block', g, box(XT - 88, XT - 78, y - 14, y + 14, 2544, 2586), 'mill', AL, cut=[rod('x', y, z, 8, XT - 89, XT - 77)])  # fmt: skip
    c.hold(h, b, 'two M4 along x into the body')
    e = c.buy('Jaw screw bearing', g, rod('x', y, z, 8, XT - 88, XT - 78, 4), 'bearing 688 pair')
    c.hold(e, h, 'pressed in, held by a lid')
    c.hold(v, e, 'clamped between a shoulder and a nut, without play')
    h = c.add('Jaw screw bush', g, box(XT + 78, XT + 82, y - 10, y + 10, 2544, 2586), 'mill', POM, cut=[rod('x', y, z, 4.05, XT + 77, XT + 83)], note='plain bearing')  # fmt: skip
    c.hold(h, b, 'two M3 in its end')
    q = c.add('Grip motor plate', g, [box(XT + 82, XT + 104, y - 22, y + 22, 2578, 2586), box(XT + 100, XT + 104, y - 22, y + 22, 2534, 2578)], 'mill', AL, cut=[rod('x', y, z, 11.2, XT + 99, XT + 105)])  # fmt: skip
    c.hold(q, 'Jaw screw bush', 'two M4 along x into the body')
    o = c.buy('Grip motor', g, [box(XT + 104, XT + 128, y - 21.15, y + 21.15, z - 21.1, z + 21.1), rod('x', y, z, 2.5, XT + 90, XT + 104)], 'M42P')  # fmt: skip
    c.hold(o, q, 'four M3')
    k = c.buy('Grip coupling', g, rod('x', y, z, 7, XT + 83, XT + 99, 4.05), 'coupling small')
    c.hold(k, o, 'clamped')
    for i, (n, d) in enumerate((('Jaw A', 1), ('Jaw B', -1))):
        X = lambda a, e: sorted((XT + d * a, XT + d * e))  # noqa: B023, E731
        x0, x1 = X(OPEN - 3, OPEN + 31.7)
        u = c.buy('Jaw block', n, box(x0, x1, y - 13.5, y + 13.5, 2565, 2575), 'block MGN12C', cut=[box(x0 - 1, x1 + 1, y - 6.3, y + 6.3, 2569.6, 2576)])  # fmt: skip
        c.hold(u, r, 'runs on it')
        j0, j1 = X(OPEN, OPEN + 8)
        w = c.add('Jaw', n, [box(x0, x1, y - 16, y + 16, 2547, 2565), box(j0, j1, y - 8, y + 8, TIP, 2547)], 'mill', AL, cut=[rod('x', y, z, 4.2, x0 - 1, x1 + 1)], note='with a cast thread, tips anodised hard. The middle between the tips stands 0.2 mm beside the line of the driver')  # fmt: skip
        mid = (x0 + x1) / 2
        for a in (-7.5, 7.5):
            for e in (-10, 10):
                c.screw('M3', 16, (mid + a, y + e, 2547), (0, 0, 1), [w, u], sink=5)
        c.hold(w, v, 'runs on it')
        c.axis('Grip' if i == 0 else 'Grip B', n, g, 'slide', (-d, 0, 0), (0, 0, 0), 0, WAY, 0, 'M42P', 2, 'one motor and one screw move both jaws', speed=30, accel=300, eff=0.3)  # fmt: skip


def driver(c, s, g, y, name):
    """Own motor with a bought gear 10:1. A thin ring with foil gauges measures the torque."""
    T = lambda q: f'{name} {q}'  # noqa: E731
    b = c.add(T('bracket'), g, [box(1017, 1025, y - 22, y + 22, 2577, 2640), box(1025, XT + 22, y - 22, y + 22, 2577, 2585)], 'mill', AL, cut=[rod('z', XT, y, 5, 2576, 2586)])  # fmt: skip
    for a in (-17, 17):
        for z in (2596, 2630):
            c.screw('M4', 12, (1009, y + a, z), (1, 0, 0), [s, b], sink=4)
    q = c.buy(T('gear'), g, [box(XT - 21, XT + 21, y - 21, y + 21, 2585, 2625), rod('z', XT, y, 4, 2542, 2585)], 'planetary gear 10:1')  # fmt: skip
    for a in (-14, 14):
        for d in (-14, 14):
            c.screw('M3', 10, (XT + a, y + d, 2577), (0, 0, 1), [b, q], sink=2)
    o = c.buy(T('motor'), g, box(XT - 21, XT + 21, y - 21, y + 21, 2625, 2676.2), 'M42')
    c.hold(o, q, 'four long M3')
    r = c.buy(T('torque ring'), g, rod('z', XT, y, 12, 2565, 2577, 4.2), 'torque ring')
    c.hold(r, b, 'three M3')
    return q, r


def tools(c, plate, shelf):
    y = CY + GRIP
    gripper(c, slide(c, plate, shelf, 'Gripper', y, 'Gripper', 'lifts the jaws'), y)
    # upright driver
    y = CY + UP
    q, _ = driver(c, slide(c, plate, shelf, 'Upright', y, 'Upright', 'lifts the upright driver'), 'Upright', y, 'Upright')  # fmt: skip
    h = c.buy('Upright bit holder', 'Bit U', rod('z', XT, y, 6.5, 2524, 2562, 4.05), 'bit holder')
    c.hold(h, q, 'clamped on the shaft of the gear')
    b = c.buy('Upright bit', 'Bit U', rod('z', XT, y, 2, TIP, 2533), 'bit')
    c.hold(b, h, 'magnet and ball')
    c.axis('Upright turn', 'Bit U', 'Upright', 'turn', (0, 0, 1), (XT, y, 0), -72000, 72000, 0, 'M42', 36, 'turns the bit, 100 turns a minute', gear=10.0, speed=600, accel=4000, eff=0.8)  # fmt: skip
    # driver that lies along y
    y = CY + SIDE
    q, r = driver(c, slide(c, plate, shelf, 'Side', y, 'Side', 'lifts the lying driver'), 'Side', y, 'Side')
    z = TIP + 15
    k = c.add('Side head', 'Side', [box(XT - 14, XT + 14, y - 14, y + 14, TIP, 2535), rod('z', XT, y, 11, 2535, 2565)], 'mill', AL,
              cut=[rod('z', XT, y, 10.4, 2508, 2536), rod('z', XT, y, 7, 2535, 2566), rod('y', XT, z, 6, y, y + 15)])  # fmt: skip
    c.hold(k, r, 'screwed to the ring')
    e = c.buy('Side bevel gears', 'Side', rod('z', XT, y, 10, 2510, 2532), 'bevel gears 1:1')
    c.hold(e, k, 'on two small bearings each')
    h = c.buy('Side bit holder', 'Bit S', rod('y', XT, z, 6.5, y + 15, y + 37, 3.3), 'bit holder')
    c.hold(h, e, 'on the shaft of the second wheel')
    b = c.buy('Side bit', 'Bit S', rod('y', XT, z, 2, y + 24, y + BIT), 'bit')
    c.hold(b, h, 'magnet and ball')
    c.axis('Side turn', 'Bit S', 'Side', 'turn', (0, 1, 0), (XT, 0, z), -72000, 72000, 0, 'M42', 36, 'turns the lying bit', gear=10.0, speed=600, accel=4000, eff=0.75)  # fmt: skip
    # probe on a small actuator of our own
    y, m = CY + PROBE, 'Probe'
    h = c.add('Probe holder', 'Y', box(996, 1078, y - 9, y + 9, 2614, 2634), 'mill', AL, cut=[rod('z', XT, y, 4.05, 2613, 2635), rod('z', 1067, y, 2.3, 2613, 2635)])  # fmt: skip
    for z in (2618.5, 2629.5):
        c.screw('M4', 25, (984, y, z), (1, 0, 0), [plate, h], sink=4)
    a = c.buy('Probe actuator', 'Y', box(1058, 1076, y - 7.5, y + 7.5, 2634, 2734), 'A15')
    c.hold(a, h, 'two M3')
    p = c.add('Probe rod', m, [rod('z', XT, y, 4, 2545, 2712), box(1043, 1071, y - 5, y + 5, 2545, 2553), rod('z', 1067, y, 2, 2553, 2640)], 'turn', HARD, kg=0.09)  # fmt: skip
    c.hold(p, h, 'slides in a bush')
    b = c.buy('Probe body', m, rod('z', XT, y, 10, 2523, 2545), 'own strain gauge probe')
    c.hold(b, p, 'thread M6')
    s = c.add('Probe', m, [rod('z', XT, y, 0.75, 2507, 2523), rod('z', XT, y, 1, TIP, 2507)], 'turn', HARD, note='ruby ball of 2 mm')  # fmt: skip
    c.hold(s, b, 'thread M3')
    c.axis('Probe', m, 'Y', 'slide', (0, 0, 1), (0, 0, 0), -50, 0, 0, 'A15', 1, 'lets the probe down', speed=20, accel=200)  # fmt: skip
    # camera
    a = c.add('Camera arm', 'Y', box(984, 1111, CY + 72, CY + 78, 2636, 2662), 'mill', AL)
    for z in (2641, 2657):
        c.screw('M4', 16, (990, CY + 78, z), (0, -1, 0), [a, plate], sink=2)
    q = c.buy('Camera', 'Y', [box(1079, 1111, CY + 40, CY + 72, 2636, 2662), rod('z', 1095, CY + 56, 8, 2628, 2636)], 'camera with ring light')  # fmt: skip
    c.hold(q, a, 'two M3')


def puller(c, tubes):
    """A hook over the first place fetches the tray from the lift and pushes it back."""
    g, m, h, tube = 'base', 'Pull', 'Hook', tubes[R1, 'east']
    for x in (XL - 130, XL + 130):
        a = c.add('Porch arm', g, [box(x - 10, x + 10, -85, 74, 2397, 2419), box(x - 10, x + 10, 50, 74, 2351, 2397), box(x - 10, x + 10, 74, R1 - 30, 2351, 2381)], 'mill', AL, note='carries the strip over the guard up to the lift')  # fmt: skip
        c.hold(a, tube, 'welded')
        s = c.add('Porch strip', g, box(x - 5, x + 5, -85, 74, 2419, STRIP), 'mill', POM)
        c.hold(s, a, 'glued and pinned')
    b = c.add('Puller beam', g, box(1181, 1211, -68, 856, 2530, 2560), 'bar', AL, cut=[box(1184, 1206, -69, 857, 2533, 2557)], note='tube 30 x 30 x 3, the wall under the rail 5 mm')  # fmt: skip
    # the south post reaches over the way of the car and holds the beam on its left side
    a = c.add('Puller post south', g, [box(1350, 1370, 48, 64, 2351, 2590), box(1350, 1370, 64, R1 - 30, 2351, 2381), box(1171, 1350, 48, 64, 2574, 2590), box(1171, 1181, 48, 64, 2530, 2574)], 'mill', AL)  # fmt: skip
    c.hold(a, tube, 'welded')
    n = c.add('Puller post north', g, [box(1350, 1370, 840, 856, 2351, 2555), box(1350, 1370, R2 + 30, 840, 2351, 2381), box(1211, 1350, 840, 856, 2535, 2555)], 'mill', AL)  # fmt: skip
    c.hold(n, tubes[R2, 'east'], 'welded')
    for q in (a, n):
        c.hold(b, q, 'two M5 into nuts in the tube')
    r = c.buy('Puller rail', g, box(1211, 1219, -64, 838, 2539, 2551), 'rail MGN12 long')
    for i in range(12):
        c.screw('M3', 8, (1219, -50 + 79 * i, 2545), (-1, 0, 0), [r, b], sink=4.5)
    yc = 818.0
    k = c.buy('Puller block', m, box(1214, 1224, yc - 17.35, yc + 17.35, 2531.5, 2558.5), 'block MGN12C', cut=[box(1213, 1219.4, yc - 18, yc + 18, 2538.7, 2551.3)])  # fmt: skip
    c.hold(k, r, 'runs on it')
    p = c.add('Puller car', m, [box(1224, 1232, 750, 838, 2499, 2571), box(1184, 1224, 750, 774, 2487, 2517), box(1205, 1224, 811, 831, 2561.5, 2571)], 'mill', AL,
              cut=[box(1189.8, 1202.2, 754.3, 769.7, 2486, 2518)])  # fmt: skip
    for a in (-7.5, 7.5):
        for d in (-10, 10):
            c.screw('M3', 8, (1232, yc + a, 2545 + d), (-1, 0, 0), [p, k], sink=3.4)
    c.axis('Pull', m, g, 'slide', (0, 1, 0), (0, 0, 0), OUT, 0, 0, 'M42', 40, 'fetches a tray', speed=150, accel=100, eff=0.85)  # fmt: skip
    a = c.buy('Hook actuator', m, box(1232, 1250, 772, 854, 2500, 2518), 'A15')
    c.hold(a, p, 'two M3')
    k = c.add('Hook', h, [box(1190, 1202, 754.5, 769.5, 2463, 2525), box(1190, 1202, 754.5, 758.4, 2453, 2463), box(1190, 1202, 765.6, 769.5, 2453, 2463),
                          box(1202, 1246, 758, 766, 2474, 2480), box(1236, 1246, 758, 766, 2480, 2518)], 'mill', HARD, note='a fork that comes down over the bar of the tray. The actuator pushes a pin in a slot at 45 degrees')  # fmt: skip
    c.hold(k, p, 'slides in its slot')
    c.axis('Hook', h, m, 'slide', (0, 0, 1), (0, 0, 0), -13, 0, 0, 'A15', 1, 'lets the fork down', speed=15, accel=200)
    # belt over the tube: one run on each side of its middle
    f = c.add('Pull motor bracket', g, [box(1174, 1218, 812, 856, 2574, 2580), box(1174, 1181, 812, 856, 2530, 2574)], 'mill', AL, cut=[rod('z', XL, 834, 11.2, 2573, 2581)])  # fmt: skip
    c.hold(f, b, 'two M4 from the side')
    o = c.buy('Pull motor', g, [box(XL - 21.15, XL + 21.15, 834 - 21.15, 834 + 21.15, 2580, 2631.2), rod('z', XL, 834, 2.5, 2562, 2580)], 'M42')  # fmt: skip
    c.hold(o, f, 'four M3 from below')
    a = c.buy('Pull pulley', g, rod('z', XL, 834, 6.5, 2562, 2571, 2.5), 'pulley GT3 20')
    c.hold(a, o, 'clamped')
    e = c.buy('Pull idler', g, rod('z', XL, -58, 6.5, 2562, 2571), 'idler GT3 20')
    c.hold(e, b, 'on a pin')
    for d in (-1, 1):
        t = c.buy('Pull belt', g, box(XL + d * 7.1 - 0.6, XL + d * 7.1 + 0.6, -58, 834, 2563, 2569), 'belt GT3 long')
        c.hold(t, a, 'runs on it, clamped to the car')


def housing(c, tubes):
    g = 'base'
    x0, x1, y0, y1, lo, low, hi, h0, h1 = 390, 1842, 41.5, 858, 2326, 2524, 2797, 847.5, 1424
    y00, t = y0 - 1.5, 1.5
    cuts = [box(x - 20.4, x + 20.4, y - 20.4, y + 20.4, lo - 1, lo + 2) for x in (831, 1591) for y in (R1, R2)]
    cuts += [box(x - 3.2, x + 3.2, R1, R2, lo - 1, lo + 2) for x in (831, 1591)]
    cuts += [box(a, a + 71, y - 3.2, y + 3.2, lo - 1, lo + 2) for a in (851, 1501) for y in (R1, R2)]
    f = c.add('Housing floor', g, box(x0, x1, y0, y1, lo, lo + t), 'sheet', SHEET, cut=cuts)
    c.hold(f, tubes[R1, 'west'], 'angles and rivets')
    front = c.add('Housing front', g, [box(x0, x1, y00, y0, lo, low + t), box(h0 - t, h1 + t, y00, y0, low + t, hi + t)], 'sheet', SHEET,
                  cut=[box(1041, 1351, y00 - 1, y0 + 1, 2396, 2512), box(1168, 1254, y00 - 1, y0 + 1, 2512, 2592), box(1440, 1820, y00 - 1, y0 + 1, 2340, 2510)], note='a brush closes the slot round the beam of the hook')  # fmt: skip
    back = c.add('Housing back', g, [box(x0, x1, y1, y1 + t, lo, low + t), box(h0 - t, h1 + t, y1, y1 + t, low + t, hi + t)], 'sheet', SHEET)  # fmt: skip
    for q in (front, back):
        c.hold(q, f, 'rivets and a felt edge')
    for n, s in (('left', box(x0 - t, x0, y00, y1 + t, lo, low + t)), ('right', box(x1, x1 + t, y00, y1 + t, lo, low + t)), ('roof left', box(x0, h0 - t, y0, y1, low, low + t)), ('roof right', box(h1 + t, x1, y0, y1, low, low + t)),
                 ('hood', box(h0, h1, y0, y1, hi, hi + t)), ('hood left', box(h0 - t, h0, y0, y1, low, hi + t)), ('hood right', box(h1, h1 + t, y0, y1, low, hi + t))):  # fmt: skip
        q = c.add(f'Housing {n}', g, s, 'sheet', SHEET)
        c.hold(q, front, 'rivets')
    d = c.buy('Hatch', g, box(1441, 1819, y00, y0 - 0.1, 2341, 2509), 'hatch with lock')
    c.hold(d, front, 'hinge above, opened from outside with a ladder')
    # shutter: a sheet that a rubber wheel moves along the wall
    s = c.add('Shutter', 'Shutter', box(1036, 1404, 42, 44, 2427, 2516), 'sheet', SHEET)
    c.hold(s, front, 'runs in two plastic guides')
    for x, w, z in ((1036, 1166, 2516.3), (1256, 1728, 2516.3), (1406, 1728, 2420)):
        q = c.add('Shutter guide', g, box(x, w, y0, 47, z, z + 6), 'mill', POM)
        c.hold(q, front, 'rivets')
    b = c.add('Shutter bracket', g, box(1370, 1421, 48, 92, 2520.5, 2524), 'mill', AL, cut=[rod('z', 1399, 68, 5, 2520, 2525)])  # fmt: skip
    c.hold(b, 'Puller post south', 'welded')
    o = c.buy(
        'Shutter motor', g, [box(1377.9, 1420.1, 46.9, 89.1, 2524, 2575.2), rod('z', 1399, 68, 2.5, 2508, 2524)], 'M42'
    )
    c.hold(o, b, 'four M3 from below')
    w = c.add('Shutter wheel', g, rod('z', 1399, 68, 23.9, 2508, 2515.8, 2.5), 'turn', SOFT)
    c.hold(w, o, 'clamped on the shaft')
    c.axis('Shutter', 'Shutter', g, 'slide', (1, 0, 0), (0, 0, 0), 0, SHUT, 0, 'M42', 150, 'closes the way to the lift, a switch at each end', speed=150, accel=300, eff=0.8)  # fmt: skip
    b = c.buy('Control box', g, box(1080, 1218, 250, 603, 2205, 2315), 'control box', note='bus, drives for nine step motors and three small ones, drive for the motor of the axis, supply 48 V, stop relay')  # fmt: skip
    c.hold(b, 'Bed tube east south', 'two straps')


def build():
    c = Cell()
    tubes, sill, end = bed(c)
    table(c, sill, end)
    plate, shelf = carriage(c, portal(c, sill))
    tools(c, plate, shelf)
    puller(c, tubes)
    housing(c, tubes)
    return c


FULL = 7.0, 11.5  # kg that lie on the drawn tray, and the other tray with all that lies on it


def on_shelf(c):
    """What the tunnel carries: the whole cell stands on four legs."""
    mid = lambda p, k: (p['lo'][k] + p['hi'][k]) / 2  # noqa: E731
    feet = [p for p in c.parts if p['base'] == 'Foot']
    load = [(p['kg'], mid(p, 0), mid(p, 1)) for p in c.parts] + [
        (FULL[0], C0 + PLACE, 425.0),
        (FULL[1], C0 - PLACE, 425.0),
    ]
    kg = sum(q[0] for q in load)
    at = [sum(q[0] * q[k + 1] for q in load) / kg for k in (0, 1)]
    n = len(feet)
    m = [sum(mid(p, k) for p in feet) / n for k in (0, 1)]
    s = [(at[k] - m[k]) / sum((mid(p, k) - m[k]) ** 2 for p in feet) for k in (0, 1)]
    rows = [dict(name=f['name'], x=mid(f, 0), y=mid(f, 1), kg=round(kg * (1 / n + s[0] * (mid(f, 0) - m[0]) + s[1] * (mid(f, 1) - m[1])), 3)) for f in feet]  # fmt: skip
    write('data/on_shelf.csv', rows)
    return kg


def main():
    c = build()
    rows = c.save()
    axes = list(csv.DictReader(open(HOME / 'data/axes.csv', encoding='utf8')))
    axes[0]['moved_kg'] = round(float(axes[0]['moved_kg']) + sum(FULL), 3)  # the frame feels the full trays as well
    write('data/axes.csv', axes)
    all_kg = on_shelf(c)
    kg = sum(float(r['kg']) for r in rows)
    print(f'{len(rows)} parts, {len(c.screws)} screws, {len(c.axes)} axes, {kg:.0f} kg, {all_kg:.0f} kg with two full trays, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors')  # fmt: skip


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes', 'on_shelf')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the axis cell that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
