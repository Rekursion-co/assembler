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
from kit import Cell, Place, block, box, cable_entry, hatch_lock, raster, rod, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'polyurethane': 1.2, 'polycarbonate': 1.2})
AL, ST, HARD, SHEET, POM = 'EN AW-6082', 'S275', 'C45', 'EN AW-5754', 'POM-C'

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
BITS = (
    C0 - 332,
    270.0,
    30.0,
)  # rack of the bits: x and y of the first one with the table at home, and the way to the next
BIT_LOW = 2446.0  # so high stands the point of a bit in the rack
BIT_OUT = (
    13.0  # so far towards the lift the driver goes along the rack before the collar of a bit is clear of the latch
)
COLLAR = 11.0, 13.0  # lower and upper face of the collar on a bit, over its point
BAR = 762.0  # hook bar of a tray in the cell
OUT = -862.0  # the hook goes this far to the lift
SHUT = 322.0  # way of the shutter
BASE, SEAT, TOP = (
    2333.0,
    2373.0,
    2381.0,
)  # tubes of the bed: lower side, upper side, and the seats that are milled on them


def bed(c):
    """Two tubes on four legs, and between them the sill of the portal."""
    g = 'base'
    tubes, seats = {}, {}
    s = c.add('Sill', g, box(866, 986, 44, 856, BASE, SEAT), 'bar', AL, cut=[box(870, 982, 43, 857, BASE + 4, SEAT - 4)], note='tube 120 x 40 x 4')  # fmt: skip
    for n, a, b in (('south', 44, 76), ('north', 784, 856)):
        q = c.add(f'Sill plug {n}', g, box(870, 982, a, b, BASE + 4, SEAT - 4), 'mill', AL)
        c.hold(q, s, 'welded round the end of the tube')
    p = c.add('Sill plate', g, box(866, 986, 44, 856, SEAT, TOP), 'mill', AL)
    c.hold(p, s, 'welded, then the seats of the rails are milled')
    for y, n in ((R1, 'south'), (R2, 'north')):
        for x0, x1, side in ((396, 866, 'west'), (986, 1752, 'east')):
            t = c.add(f'Bed tube {side} {n}', g, box(x0, x1, y - 30, y + 30, BASE, SEAT), 'bar', AL, cut=[box(x0 - 1, x1 + 1, y - 26, y + 26, BASE + 4, SEAT - 4)], note='tube 60 x 40 x 4')  # fmt: skip
            c.hold(t, s, 'welded all round its end')
            q = c.add('Rail seat', g, box(x0, x1, y - 10, y + 10, SEAT, TOP), 'bar', AL)
            c.hold(q, t, 'welded, then the seats of the rails are milled')
            tubes[y, side], seats[y, side] = t, q
    # its two pockets are open below, a cutter reaches them
    e = c.add('End beam', g, box(1700, 1752, R1 + 30, R2 - 30, 2341, 2375), 'bar', AL, cut=[box(1706, 1742, 223, 390, 2340, 2369), box(1706, 1742, 460, 627, 2340, 2369)])  # fmt: skip
    c.hold(e, tubes[R1, 'east'], 'welded')
    c.hold(e, tubes[R2, 'east'], 'welded')
    for y in (R1, R2):
        r = c.buy('Table rail', g, box(440, 1690, y - 7.5, y + 7.5, TOP, TOP + 15), 'rail HGR15 long')
        for u in raster(1250, 60, 120):
            x = 440 + u
            on = seats[y, 'west'] if x < 866 else p if x < 986 else seats[y, 'east']
            c.screw('M4', 16, (x, y, TOP + 15), (0, 0, -1), [r, on], sink=5.3)
        for x, side in ((831, 'west'), (1591, 'east')):
            k = c.add('Leg', g, box(x - 20, x + 20, y - 20, y + 20, 2004, BASE), 'bar', AL, cut=[box(x - 16, x + 16, y - 16, y + 16, 2003, BASE + 1)], note='tube 40 x 40 x 4')  # fmt: skip
            c.hold(k, tubes[y, side], 'welded')
            q = c.add('Leg plug', g, box(x - 16, x + 16, y - 16, y + 16, 2004, 2022), 'mill', AL, cut=[rod('z', x, y, 4, 2003, 2023)], note='thread M8 for the foot')  # fmt: skip
            c.hold(q, k, 'welded round the end of the tube')
            f = c.buy('Foot', g, [rod('z', x, y, 15, 1980, 2000), rod('z', x, y, 4, 2000, 2020)], 'rubber buffer 30x20 M8', note='its lower stud is cut to 9 mm')  # fmt: skip
            c.hold(
                f,
                'shelf',
                'its lower stud stands in a hole of 9 mm in the plate of the tunnel. Its weight holds the cell there',
            )
            c.hold(q, f, 'thread M8 on the upper stud, turned until all four carry, then its lock nut below')
            a = (x + 20, x + 90) if x < 1000 else (x - 90, x - 20)
            q = c.add('Leg gusset', g, box(*a, y - 3, y + 3, BASE - 100, BASE), 'mill', AL, note='cut off at 45 degrees')  # fmt: skip
            c.hold(q, k, 'welded')
            c.hold(q, tubes[y, side], 'welded')
    for x in (831, 1591):
        b = c.add('Leg brace', g, box(x - 3, x + 3, R1 + 20, R2 - 20, BASE - 100, BASE), 'mill', AL)
        c.hold(b, 'Leg' if x < 1000 else 'Leg 2', 'welded')
        c.hold(b, 'Leg 3' if x < 1000 else 'Leg 4', 'welded')
    return tubes, s, p, e


def bit(x, y, z):
    """A bit of 25 mm that stands on its point."""
    return [rod('z', x, y, 2, z, z + 11), rod('z', x, y, 3.17, z + 11, z + 25)]


def collar(c, group, x, y, z, on):
    q = c.add(f'{on} collar' if group != 'X' else 'Bit collar', group, rod('z', x, y, 6, z + COLLAR[0], z + COLLAR[1]), 'sheet', ST, cut=[rod('z', x, y, 3.2, z, z + 25)], note='its hole is a hexagon of 6.45 across flats')  # fmt: skip
    c.hold(q, on, 'glued on the lower end of the hexagon with retaining compound, in a gauge')
    return q


def table(c, plate, end):
    """Plate on six rail blocks with two places for trays, moved by a ball screw."""
    g, m = 'base', 'X'
    lo, hi = 2409.0, 2419.0
    x0, x1 = C0 - 315, C0 + 315
    t = c.add('Table', m, box(x0, x1, 80, 782, lo, hi), 'mill', AL, cut=[box(C0 + s * PLACE - 90, C0 + s * PLACE + 90, 225, 625, lo - 1, hi + 1) for s in (-1, 1)])  # fmt: skip
    for y in (R1, R2):
        rail = 'Table rail' + (' 2' if y == R2 else '')
        for d in (-250, 0, 250):
            b = block(c, 'Table block', m, C0 + d, y, lo, 61.4, 34, 23.7, 'block HGH15CA', 'x', '-z', rail)
            c.hold(b, rail, 'runs on it')
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 10, (C0 + d + a, y + e, hi), (0, 0, -1), [t, b], sink=5)
    for s in (-1, 1):
        for d in (-130, 130):
            x = C0 + s * PLACE + d
            q = c.add('Table strip', m, box(x - 5, x + 5, 80, YN, hi, STRIP), 'mill', POM)
            for y in (100, 268, 425, 582, 750):
                c.screw('M3', 8, (x, y, STRIP), (0, 0, -1), [q, t], sink=3.5)
    # a tray lies between two of these with 1 mm play. Two balls in the outer one press it against the middle one
    for i, x in enumerate((C0 - 310.2, C0, C0 + 310.2)):
        q = c.add('Guide', m, box(x - 4.2, x + 4.2, 80, YN, hi, 2432), 'bar', AL)
        for y in (120, 320, 530, 730):
            c.screw('M3', 16, (x, y, lo), (0, 0, 1), [t, q], sink=3.4)
        for y in (160, 690) if i != 1 else ():
            way = 1 if i == 0 else -1
            c.names[q]['cut'].append(rod('x', y, 2428.5, 3, x - 5, x + 5))
            b = c.buy('Tray ball', m, rod('x', y, 2428.5, 3, x - way * 10.5, x + way * 4.8), 'spring plunger M6', note='15 N')  # fmt: skip
            c.hold(
                b,
                q,
                'turned into its thread M6 until the ball stands 1 mm out of the guide, thread lock of low strength',
            )
    s = c.add('Stop', m, box(C0 - 304, C0 + 304, YN, 782, hi, 2439), 'mill', AL)
    for d in (-294, -100, 100, 275):
        c.screw('M5', 20, (C0 + d, 776, lo), (0, 0, 1), [t, s], sink=5)
    for i in (-1, 1):
        x = C0 + i * PLACE + 110
        k = c.buy('Contact block', m, box(x - 33, x + 33, YN, 782, 2439, 2451), 'contact block', note='22 sprung pins in two rows, 5 mm apart. Motor, encoder and home switch of the axis are plugged into the tray')  # fmt: skip
        for d in (-30, 30):
            c.screw('M3', 20, (x + d, 776, 2451), (0, 0, -1), [k, s])
    # Bits wait at the left edge of the table. Each stands on its collar, and the narrow end of a keyhole over the collar holds
    # it back when the magnet of a driver goes up. The keyholes lie along the tray: sideways there is no room for the bracket
    # of the driver beside a full tray in the first place, and the table is at the end of its way.
    xb, low, top = BITS[0], BIT_LOW + COLLAR[0], BIT_LOW + COLLAR[0] + 4.0
    at = [BITS[1] + BITS[2] * i for i in range(5)]
    slot = lambda r, z0, z1: [
        q
        for y in at
        for q in (
            rod('z', xb, y, r, z0, z1),
            rod('z', xb, y - BIT_OUT, r, z0, z1),
            box(xb - r, xb + r, y - BIT_OUT, y, z0, z1),
        )
    ]  # noqa: E731
    r = c.add('Bit rack', m, [box(xb - 23, xb + 52, 240, 395, lo - 10, lo), box(xb - 23, x0 - 1, 240, 395, lo, low)], 'mill', AL,
              cut=[*slot(3, BIT_LOW - 4, low + 1), *(rod('z', xb - 6, y, 2.5, low - 3, low + 1) for y in at)])  # fmt: skip
    for y in (260, 375):
        c.screw('M5', 12, (xb + 44, y, hi), (0, 0, -1), [t, r], sink=5)
    f = c.add('Bit latch', m, box(xb - 23, x0 - 1, 240, 395, low, top), 'mill', AL, cut=[*slot(6.5, low - 1, low + 2.4), *slot(3.9, low + 2, top + 1), *(rod('z', xb, y - BIT_OUT, 6.5, low + 2, top + 1) for y in at)],
              note='a bit comes in at the wide end of its keyhole, the narrow end stands over its collar. Hard anodised')  # fmt: skip
    for y in (v - 15 for v in at):
        c.screw('M3', 12, (xb - 15, y, top), (0, 0, -1), [f, r])
    for y in at:
        i = c.buy('Bit rack magnet', m, rod('z', xb - 6, y, 2.5, low - 3, low), 'magnet 5x3')
        c.hold(i, r, 'glued into its hole, flush')
    for y in at[2:]:  # the bit of the first place is in the driver, the second place stays free for the change
        b = c.buy('Spare bit', m, bit(xb, y, BIT_LOW), 'bit')
        c.hold(b, r, 'its collar stands on the rack, the magnet beside it holds it')
        collar(c, m, xb, y, BIT_LOW, b)
    # ball screw 12 x 10
    y, z, u = YC, 2393.0, C0 + 249
    h = c.add('X nut housing', m, box(u, u + 30, y - 25, y + 25, 2378, lo), 'mill', AL, cut=[rod('x', y, z, 11.1, u - 1, u + 31)])  # fmt: skip
    for a in (-19, 19):
        for d in (13, 24):
            c.screw('M4', 16, (u + d, y + a, hi), (0, 0, -1), [t, h], sink=5)
    n = c.buy('X nut', m, [box(u - 8, u, y - 20, y + 20, z - 14.8, z + 14.8), rod('x', y, z, 11, u, u + 32)], 'nut 1210',
              cut=rod('x', y, z, 6.2, u - 9, u + 33))  # fmt: skip
    for a in (-15, 15):
        c.screw('M4', 16, (u - 8, y + a, z), (1, 0, 0), [n, h])
    s = c.buy(
        'X screw',
        g,
        [
            rod('x', y, z, 4, 965, 977),
            rod('x', y, z, 6, 977, 1702.5),
            rod('x', y, z, 5, 1702.5, 1723),
            rod('x', y, z, 4, 1723, 1737),
        ],
        'ball screw 1210',
        kg=0.7,
        note=kit.ENDS,
    )
    c.hold(n, s, 'runs on it')
    # the pair at the motor takes the push both ways, between a step and a cover. The one on the left slides in its bore
    a = c.add('X bearing block left', g, box(962, 980, y - 20, y + 20, TOP, 2407), 'mill', AL, cut=[rod('x', y, z, 8, 965, 981), rod('x', y, z, 7, 961, 966)])  # fmt: skip
    for d in (-14, 14):
        c.screw('M4', 30, (971, y + d, 2407), (0, 0, -1), [a, plate], sink=4)
    b = c.buy('X bearing left', g, rod('x', y, z, 8, 967, 977, 4), 'bearing 688 pair')
    c.hold(b, a, 'slides in its bore when the screw gets warm')
    c.hold(s, b, 'between its shoulder and a ring')
    i = c.buy('X end ring', g, rod('x', y, z, 5.8, 966.2, 967, 3.8), 'retaining ring 8')
    c.hold(i, s, 'snaps into its groove')
    a = c.add('X bearing block right', g, box(1702, 1722, y - 31, y + 31, 2375, 2411), 'mill', AL, cut=[rod('x', y, z, 13, 1701, 1718.5), rod('x', y, z, 11, 1717, 1723)])  # fmt: skip
    for d in (-25, 25):
        c.screw('M5', 50, (1712, y + d, 2411), (0, 0, -1), [a, end])
    b = c.buy('X bearing right', g, rod('x', y, z, 13, 1702.5, 1718.5, 5), 'bearing 7000 pair')
    c.hold(b, a, 'pressed in')
    c.cover('X bearing cover', g, 'x', 1702, -1, (y, z), (23, 23, 17, 15), a, at=(18.5, 6), ring=13.0)
    c.hold(s, b, 'between its shoulder and the nut')
    i = c.buy('X nut ring', g, rod('x', y, z, 9, 1718.5, 1722.5, 5), 'shaft nut M10 x 0.75')
    c.hold(i, s, 'its thread, 6 Nm with a socket with four teeth, thread lock of low strength')
    p = c.add('X motor plate', g, box(1752, 1760, y - 33, y + 33, 2341, 2424), 'mill', AL, cut=[rod('x', y, z, 19.2, 1751, 1761)])  # fmt: skip
    for d in (-24, 24):
        c.screw('M6', 20, (1760, y + d, 2351), (-1, 0, 0), [p, end])
    m2 = c.buy('X motor', g, [box(1760, 1835, y - 28.2, y + 28.2, z - 28.2, z + 28.2), rod('x', y, z, 4, 1739, 1760)], 'M57')  # fmt: skip
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 12, (1752, y + a, z + d), (1, 0, 0), [p, m2], sink=5)
    q = c.buy('X coupling', g, rod('x', y, z, 12.5, 1726, 1751, 4.05), 'coupling')
    c.hold(q, m2, 'clamped on the shaft')
    c.axis('X', m, g, 'slide', (1, 0, 0), (0, 0, 0), -599, 28, 0, 'M57', 10, 'table with the trays. It starts gently, so that the frame and the gauge cell on it stay quiet', speed=100, accel=100)  # fmt: skip
    p = tray(c, 'Tray', m, C0 + PLACE)
    c.hold(p, 'Table strip 3', 'lies on two strips, two balls and the stop hold it')


def tray(c, name, group, x):
    """A plate for the nests. The hook takes it at its bar, 22 pads touch the pins of the table."""
    # the ball of the lift snaps into the small hole, its sensor sees the pad of steel. Both as in design/Lift
    p = c.add(name, group, box(x - 150, x + 150, YS, YN, STRIP, PALLET), 'mill', AL, cut=[rod('z', x - 18, YS + 18, 2.5, STRIP - 1, PALLET + 1), rod('z', x + 15, YS + 18, 5, STRIP - 1, STRIP + 4),
                   *(rod('x', y, 2428.5, 1.6, *sorted((x + s * 148.8, x + s * 151))) for s in (-1, 1) for y in (160, 690))],
              note='both ends chamfered 2 mm below, as in inputs/process.csv. The balls of the guides snap into the four dents at the sides and press the pads against the pins')  # fmt: skip
    q = c.add(f'{name} pad', group, rod('z', x + 15, YS + 18, 5, STRIP, STRIP + 4), 'turn', ST)
    c.hold(q, p, 'pressed in, flush below')
    lugs = []
    for s in (-1, 1):
        k = c.add(f'{name} lug', group, box(x + s * 32, x + s * 38, 756, YN, PALLET, 2451), 'bar', AL, cut=[rod('x', BAR, STRIP + 20, 3, *sorted((x + s * 31, x + s * 39)))])  # fmt: skip
        c.screw('M3', 12, (x + s * 35, 763, STRIP), (0, 0, 1), [p, k], sink=3.4)
        lugs.append(k)
    b = c.add(f'{name} bar', group, rod('x', BAR, STRIP + 20, 3, x - 38, x + 38), 'turn', HARD)
    for k in lugs:
        c.hold(b, k, 'pressed in')
    k = c.add(f'{name} plug block', group, box(x + 77, x + 143, 758, 768.4, PALLET, 2451), 'mill', AL, cut=[box(x + 84, x + 136, 757, 769, 2438, 2452)])  # fmt: skip
    for d in (80.5, 139.5):
        c.screw('M3', 12, (x + d, 763, STRIP), (0, 0, 1), [p, k], sink=3.4)
    q = c.buy(f'{name} pad board', group, box(x + 77, x + 143, 768.4, YN, PALLET + 1, 2451), 'pad board', note='two rows of eleven pads of 4 mm, 5 mm apart. The wires of the two plugs are soldered to its back')  # fmt: skip
    c.hold(q, k, 'glued on, flush above')
    return p


def portal(c, sill, plate):
    """Two legs and a beam with the rails of the carriage on its right side."""
    g = 'base'
    south = c.add('Portal leg south', g, box(866, 956, 44, 74, TOP, 2650), 'mill', AL)
    north = c.add('Portal leg north', g, box(871, 951, 791, 851, 2393, 2638), 'bar', AL, cut=[box(876, 946, 796, 846, 2392, 2639)], note='tube 80 x 60 x 5')  # fmt: skip
    foot = c.add('Portal foot north', g, box(866, 956, 786, 856, TOP, 2393), 'mill', AL)
    head = c.add('Portal head north', g, box(866, 956, 786, 856, 2638, 2650), 'mill', AL)
    for q in (foot, head):
        c.hold(q, north, 'welded all round, then both ends are milled')
    for x in (886, 936):
        c.screw('M8', 50, (x, 59, BASE), (0, 0, 1), [sill, 'Sill plug south', plate, south], sink=10)
        for y in (799, 843):
            c.screw('M8', 50, (x, y, BASE), (0, 0, 1), [sill, 'Sill plug north', plate, foot], sink=10)
    b = c.add('Beam', g, box(898, 948, 60, 856, 2650, 2750), 'bar', AL, cut=[box(903, 943, 59, 857, 2655, 2745)], note='tube 100 x 50 x 5')  # fmt: skip
    for n, a, d in (('south', 60, 92), ('north', 776, 856)):
        q = c.add(f'Beam plug {n}', g, box(903, 943, a, d, 2655, 2745), 'mill', AL)
        c.hold(q, b, 'welded round the end of the tube')
    for x in (911.5, 934.5):
        c.screw('M6', 100, (x, 67, 2750), (0, 0, -1), [b, 'Beam plug south', south], sink=12)
        for y in (799, 843):
            c.screw('M8', 100, (x, y, 2750), (0, 0, -1), [b, 'Beam plug north', head], sink=12)
    for z in (2667, 2733):
        q = c.add('Beam rail seat', g, box(948, 956, 60, 856, z - 10, z + 10), 'bar', AL)
        c.hold(q, b, 'welded, then the seats of the rails are milled')
        r = c.buy('Beam rail', g, box(956, 971, 60, 852, z - 7.5, z + 7.5), 'rail HGR15 beam')
        for u in raster(792, 60, 120):
            c.screw('M4', 16, (971, 60 + u, z), (-1, 0, 0), [r, q], sink=5.3)
    # between the rails the bearing blocks of the ball screw stand on two pads as thick as the seats
    for n, a, d in (('south', 60, 88), ('north', 822, 850)):
        q = c.add(f'Beam pad {n}', g, box(948, 956, a, d, 2680, 2720), 'mill', AL)
        c.hold(q, b, 'welded, milled together with the seats')
    return b


def carriage(c, beam):
    """Plate on four rail blocks with its ball screw."""
    g, m, x, z = 'base', 'Y', 972.0, 2700.0
    p = c.add('Carriage', m, box(984, 996, CY - 92, CY + 74, 2612, 2778), 'mill', AL, cut=[box(983, 987.5, CY - 13, CY + 1, 2679, 2721), box(983, 984.5, CY - 1, CY + 34, 2687, 2713)])  # fmt: skip
    for w, n in ((2667, ''), (2733, ' 2')):
        for d in (-43, 43):
            b = block(c, 'Carriage block', m, 984, CY + d, w, 61.4, 34, 23.7, 'block HGH15CA', 'y', '-x', 'Beam rail' + n)  # fmt: skip
            c.hold(b, 'Beam rail' + n, 'runs on it')
            for a in (-13, 13):
                for e in (-13, 13):
                    c.screw('M4', 12, (996, CY + d + a, w + e), (-1, 0, 0), [p, b], sink=5)
    n = c.buy('Y nut', m, [box(x - 14.8, x + 14.8, CY - 8, CY, z - 20, z + 20), rod('y', x, z, 12, CY, CY + 32)], 'nut 1204',
              cut=rod('y', x, z, 6.2, CY - 9, CY + 33))  # fmt: skip
    h = c.add('Y nut plate', m, [box(958, 984, CY, CY + 12, 2676, 2724), box(973, 984, CY, CY + 12, 2672, 2728)], 'mill', AL, cut=[rod('y', x, z, 12.1, CY - 1, CY + 13)])  # fmt: skip
    for d in (-16, 16):
        c.screw('M4', 16, (x, CY - 8, z + d), (0, 1, 0), [n, h])
    for d in (-24, 24):
        c.screw('M4', 20, (996, CY + 6, z + d), (-1, 0, 0), [p, h], sink=3)
    # the southern pair takes the push both ways, between a shoulder of the screw, a step and a ring. The northern one slides in its bore
    s = c.buy('Y screw', g, [rod('y', x, z, 6, 75, 836), rod('y', x, z, 3, 44, 56.5), rod('y', x, z, 4, 56.5, 75), rod('y', x, z, 4, 836, 849)], 'ball screw 1204', note=kit.ENDS)  # fmt: skip
    c.hold(n, s, 'runs on it')
    for y, e in ((60, 'south'), (822, 'north')):
        up = e == 'south'
        cut = [rod('y', x, z, 8, 59, 75), rod('y', x, z, 6.6, 74, 89), rod('y', x, z, 8.4, 63.8, 64.9, 8)] if up else [rod('y', x, z, 8, 835, 851), rod('y', x, z, 6.6, 821, 836)]  # fmt: skip
        b = c.add(f'Y bearing block {e}', g, box(956, 983, y, y + 28, 2685, 2715), 'mill', AL, cut=cut)
        for d in (-10, 10):
            c.screw('M4', 45, (983, 82 if up else 828, z + d), (-1, 0, 0), [b, f'Beam pad {e}', beam, f'Beam plug {e}'], sink=4)  # fmt: skip
        q = c.buy('Y bearing', g, rod('y', x, z, 8, *((65, 75) if up else (836, 846)), 4), 'bearing 688 pair')
        c.hold(q, b, 'pressed in' if up else 'slides in its bore when the screw gets warm')
        c.hold(s, q, 'between its shoulder and the nut' if up else 'between its shoulder and a ring')
        if up:
            c.sleeve('Y sleeve', g, 'y', (x, z), 4.05, 6, 61, 65, s, 'pushed on it, the nut presses it on the bearing')
            i = c.buy('Y nut ring', g, rod('y', x, z, 7, 57, 61, 4), 'nut M8 x 1 thin')
            c.hold(i, s, 'its thread, 4 Nm, thread lock of low strength')
        else:
            i = c.buy('Y end ring', g, rod('y', x, z, 5.8, 846, 846.8, 3.8), 'retaining ring 8')
            c.hold(i, s, 'snaps into its groove')
        if up:
            q = c.buy('Y bearing ring', g, rod('y', x, z, 8.3, 63.8, 64.8, 6.5), 'retaining ring 16')
            c.hold(q, b, 'snaps into its groove')
    xm = 874.5
    q = c.add('Y motor plate', g, box(850, 943, 54, 60, 2672, 2728), 'mill', AL, cut=[rod('y', xm, z, 11.2, 53, 61)])
    for d in (-20, 20):
        c.screw('M5', 16, (922, 54, z + d), (0, 1, 0), [q, 'Beam plug south'])
    o = c.buy('Y motor', g, [box(xm - 21.15, xm + 21.15, 60, 111.2, z - 21.15, z + 21.15), rod('y', xm, z, 2.5, 44, 60)], 'M42')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 10, (xm + a, 54, z + d), (0, 1, 0), [q, o], sink=0)
    a = c.buy('Y pulley', g, rod('y', x, z, 7, 45, 53, 3), 'pulley GT3 20')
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
    for u in raster(174, 25, 75):
        c.screw('M3', 10, (1004, y - 9, 2612 + u), (-1, 0, 0), [r, plate], sink=4.5)
    s = c.add(T('slide'), group, [box(1009, 1017, y - 23, y + 5, 2700, 2786), box(1009, 1017, y - 23, y + 24, 2586, 2700)], 'mill', AL)  # fmt: skip
    for z in (2703, 2768):
        b = c.buy(T('block'), group, box(999, 1009, y - 22.5, y + 4.5, z - 17.35, z + 17.35), 'block MGN12C', cut=[box(998, 1004.4, y - 15.3, y - 2.7, z - 18, z + 18)])  # fmt: skip
        c.hold(b, r, 'runs on it')
        for a in (-10, 10):
            for d in (-7.5, 7.5):
                c.screw('M3', 8, (1017, y - 9 + a, z + d), (-1, 0, 0), [s, b], sink=3.4)
    n = c.add(T('nut'), group, box(997, 1009, y + 5, y + 23, 2674, 2700), 'mill', AL, cut=[rod('z', xs, ys, 4.2, 2673, 2701)], note='cast thread of design/Linear')  # fmt: skip
    for d in (7.4, 20.6):
        c.screw('M3', 16, (1017, y + d, 2687), (-1, 0, 0), [s, n])
    v = c.buy(
        T('screw'),
        m,
        [rod('z', xs, ys, 4, 2598, 2757), rod('z', xs, ys, 2.5, 2757, 2795)],
        'own screw 8 x 2',
        note='upper end turned to our drawing',
    )
    c.hold(n, v, 'runs on it')
    # it stands over the screws of the carriage. The step is below, a ring above
    h = c.add(T('bearing block'), m, box(996, 1010, y + 5.5, y + 23, 2751, 2773), 'mill', AL, cut=[rod('z', xs, ys, 5.5, 2757, 2774), rod('z', xs, ys, 4.2, 2750, 2758), rod('z', xs, ys, 5.8, 2767.1, 2768.2, 5.5)])  # fmt: skip
    for d in (7.9, 20.1):
        c.screw('M3', 16, (984, y + d, 2754), (1, 0, 0), [plate, h], sink=3.4)
    q = c.buy(T('bearing'), m, rod('z', xs, ys, 5.5, 2757, 2767, 2.5), 'bearing 685 pair')
    c.hold(q, h, 'pressed in')
    i = c.buy(T('bearing ring'), m, rod('z', xs, ys, 5.7, 2767.1, 2768.1, 4.2), 'retaining ring 11')
    c.hold(i, h, 'snaps into its groove')
    c.hold(v, q, 'between its shoulder and the sleeve')
    c.sleeve(
        T('sleeve'),
        m,
        'z',
        (xs, ys),
        2.55,
        4,
        2767,
        2786,
        v,
        'pushed on it with 0.1 mm of play. Hold the pulley down on it while the pulley is tightened',
    )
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
    for u in raster(154, 25, 25):
        c.screw('M3', 10, (XT - 77 + u, y, 2570), (0, 0, 1), [r, b], sink=4.5)
    z = 2555.0
    v = c.buy(
        'Jaw screw',
        g,
        [rod('x', y, z, 3, XT - 93, XT - 81), rod('x', y, z, 4, XT - 81, XT + 88)],
        'screw 8 x 2 left and right',
        note='left end turned to our drawing',
    )
    # the bearings at the left end hold the screw along x: they say where the middle of the jaws is
    h = c.add('Jaw screw block', g, box(XT - 93, XT - 78, y - 11.5, y + 11.5, 2544, 2586), 'mill', AL,
              cut=[rod('x', y, z, 7.5, XT - 91, XT - 77), rod('x', y, z, 6.2, XT - 94, XT - 90), rod('x', y, z, 7.9, XT - 81, XT - 79.9, 7.5)])  # fmt: skip
    for d in (-7, 7):
        c.screw('M4', 25, (XT - 93, y + d, 2581), (1, 0, 0), [h, b], sink=4)
    e = c.buy('Jaw screw bearing', g, rod('x', y, z, 7.5, XT - 91, XT - 81, 3), 'bearing 696 pair')
    c.hold(e, h, 'pressed in')
    i = c.buy('Jaw screw ring', g, rod('x', y, z, 7.8, XT - 81, XT - 80, 6), 'retaining ring 15')
    c.hold(i, h, 'snaps into its groove')
    c.hold(v, e, 'between its shoulder and a ring')
    i = c.buy('Jaw screw end ring', g, rod('x', y, z, 4.5, XT - 91.7, XT - 91, 2.85), 'retaining ring 6')
    c.hold(i, v, 'snaps into its groove, 0.02 to 0.05 mm of play with shim rings DIN 988')
    bush = c.add('Jaw screw bush', g, box(XT + 78, XT + 82, y - 20, y + 20, 2544, 2586), 'mill', POM, cut=[rod('x', y, z, 4.05, XT + 77, XT + 83)], note='plain bearing')  # fmt: skip
    q = c.add('Grip motor plate', g, [box(XT + 82, XT + 104, y - 22, y + 22, 2578, 2586), box(XT + 100, XT + 104, y - 22, y + 22, 2534, 2578)], 'mill', AL, cut=[rod('x', y, z, 11.2, XT + 99, XT + 105)])  # fmt: skip
    for d in (-14, 14):
        c.screw('M4', 40, (XT + 104, y + d, 2582), (-1, 0, 0), [q, bush, b])
    o = c.buy('Grip motor', g, [box(XT + 104, XT + 128, y - 21.15, y + 21.15, z - 21.1, z + 21.1), rod('x', y, z, 2.5, XT + 90, XT + 104)], 'M42P')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 8, (XT + 100, y + a, z + d), (1, 0, 0), [q, o])
    k = c.buy('Grip coupling', g, rod('x', y, z, 7, XT + 83, XT + 99, 4.05), 'coupling small')
    c.hold(k, o, 'clamped')
    for i, (n, d) in enumerate((('Jaw A', 1), ('Jaw B', -1))):
        X = lambda a, e: sorted((XT + d * a, XT + d * e))  # noqa: B023, E731
        x0, x1 = X(OPEN - 3, OPEN + 31.7)
        u = c.buy('Jaw block', n, box(x0, x1, y - 13.5, y + 13.5, 2565, 2575), 'block MGN12C', cut=[box(x0 - 1, x1 + 1, y - 6.3, y + 6.3, 2569.6, 2576)])  # fmt: skip
        c.hold(u, r, 'runs on it')
        j0, j1 = X(OPEN, OPEN + 8)
        # the finger is narrower than the body, so that a key reaches the screws beside it
        w = c.add('Jaw', n, [box(x0, x1, y - 16, y + 16, 2547, 2565), box(j0, j1, y - 6.5, y + 6.5, TIP, 2547)], 'mill', AL, cut=[rod('x', y, z, 4.2, x0 - 1, x1 + 1)], note='with a cast thread, tips anodised hard. The middle between the tips stands 0.2 mm beside the line of the driver')  # fmt: skip
        mid = (x0 + x1) / 2
        for a in (-7.5, 7.5):
            for e in (-10, 10):
                c.screw('M3', 16, (mid + a, y + e, 2547), (0, 0, 1), [w, u], sink=5)
        c.hold(w, v, 'runs on it')
        c.axis('Grip' if i == 0 else 'Grip B', n, g, 'slide', (-d, 0, 0), (0, 0, 0), 0, WAY, 0, 'M42P', 2, 'one motor and one screw move both jaws', speed=30, accel=300, eff=0.3)  # fmt: skip


def driver(c, s, g, y, name):
    """Own motor with a bought gear 10:1. The gear stands on a thin ring, whose foil gauges feel the torque of the screw."""
    T = lambda q: f'{name} {q}'  # noqa: E731
    low, ring = 2561.0, 2569.0
    b = c.add(T('bracket'), g, [box(1017, 1025, y - 22, y + 22, low, 2640), box(1025, XT + 22, y - 22, y + 22, low, ring)], 'mill', AL, cut=[rod('z', XT, y, 11.2, low - 1, ring + 1)])  # fmt: skip
    for a in (-17, 17):
        for z in (2596, 2630):
            c.screw('M4', 12, (1009, y + a, z), (1, 0, 0), [s, b], sink=4)
    q = c.buy(T('gear'), g, [box(XT - 21, XT + 21, y - 21, y + 21, 2585, 2625), rod('z', XT, y, 4, 2560, 2585)], 'planetary gear 10:1')  # fmt: skip
    # flanges of 5 and 4 mm and between them a tube of 0.8 mm
    r = c.add(T('ring body'), g, [box(XT - 21, XT + 21, y - 21, y + 21, ring, ring + 5), box(XT - 21, XT + 21, y - 21, y + 21, 2581, 2585), rod('z', XT, y, 12.8, ring + 5, 2581, 12)], 'turn', AL,
              cut=[rod('z', XT, y, 12, ring - 1, ring + 5), rod('z', XT, y, 12, 2581, 2586), *(rod('z', XT + a, y + d, 3.25, ring - 1, ring + 6) for a in (-14, 14) for d in (-14, 14))])  # fmt: skip
    for a in (-14, 14):
        for d in (-14, 14):
            c.screw('M3', 8, (XT + a, y + d, 2581), (0, 0, 1), [r, q])
    for a, d in ((-17.5, -6), (17.5, -6), (-17.5, 6), (17.5, 6)):
        c.screw('M3', 10, (XT + a, y + d, low), (0, 0, 1), [b, r], sink=3.4)
    i = c.buy(T('torque ring'), g, rod('z', XT, y, 13.4, ring + 6, 2580, 12.8), 'torque ring')
    c.hold(i, r, 'four foil gauges glued on the thin tube at 45 degrees, wired as a full bridge')
    o = c.buy(T('motor'), g, box(XT - 21, XT + 21, y - 21, y + 21, 2625, 2676.2), 'M42')
    c.hold(o, q, 'four long M3')
    return q, b


def tools(c, plate, shelf):
    y = CY + GRIP
    gripper(c, slide(c, plate, shelf, 'Gripper', y, 'Gripper', 'lifts the jaws'), y)
    # upright driver
    y = CY + UP
    q, _ = driver(c, slide(c, plate, shelf, 'Upright', y, 'Upright', 'lifts the upright driver'), 'Upright', y, 'Upright')  # fmt: skip
    hexagon = 'its hexagon is 6.35 across flats'
    h = c.add('Upright bit holder', 'Bit U', rod('z', XT, y, 6.5, 2520.6, 2583), 'turn', HARD, cut=[rod('z', XT, y, 4, 2560, 2584), rod('z', XT, y, 3.3, 2519, 2533)], note=hexagon)  # fmt: skip
    c.hold(h, q, 'glued on the shaft with retaining compound, 250 °C take it off')
    i = c.buy('Upright bit magnet', 'Bit U', rod('z', XT, y, 2.5, 2530, 2533), 'magnet 5x3')
    c.hold(i, h, 'glued into the bottom of the hexagon')
    b = c.buy('Upright bit', 'Bit U', bit(XT, y, TIP), 'bit')
    c.hold(b, h, 'the magnet holds it in the hexagon')
    collar(c, 'Bit U', XT, y, TIP, b)
    c.axis('Upright turn', 'Bit U', 'Upright', 'turn', (0, 0, 1), (XT, y, 0), -72000, 72000, 0, 'M42', 36, 'turns the bit, 100 turns a minute', gear=10.0, speed=600, accel=4000, eff=0.8)  # fmt: skip
    # driver that lies along y. Its head is bored from above for the shaft of the gear and from the end for the second shaft
    y = CY + SIDE
    q, r = driver(c, slide(c, plate, shelf, 'Side', y, 'Side', 'lifts the lying driver'), 'Side', y, 'Side')
    z = TIP + 15
    k = c.add('Side head', 'Side', [box(XT - 14, XT + 14, y - 14, y + 14, TIP, 2561), box(XT - 14, XT + 14, y + 14, y + 17, TIP, z + 14)], 'mill', AL, cut=[rod('z', XT, y, 11, 2507, 2562), rod('y', XT, z, 11, y, y + 18)])  # fmt: skip
    for a in (-11.3, 11.3):
        for d in (-11.3, 11.3):
            c.screw('M3', 12, (XT + a, y + d, 2569), (0, 0, -1), [r, k], sink=3.4)
    wheel = lambda way, a, b, o: [rod(way, a, b, r_, o + u, o + v, 4) for r_, u, v in ((8, 8, 9.5), (9.5, 9.5, 10.7), (10.7, 10.7, 13), (7, 13, 16))]  # noqa: E731  # fmt: skip
    h = c.add('Side shaft', 'Side', [rod('z', XT, y, 6.5, 2543, 2583), rod('z', XT, y, 4, z + 8, 2543)], 'turn', HARD, cut=[rod('z', XT, y, 4, 2560, 2584)])  # fmt: skip
    c.hold(h, q, 'glued on the shaft with retaining compound, 250 °C take it off')
    b = c.buy('Side shaft bearing', 'Side', rod('z', XT, y, 11, 2536, 2543, 4), 'bearing 608')
    c.hold(b, k, 'pushed in together with the shaft')
    c.hold(h, b, 'runs in it')
    i = c.buy('Side bevel wheel', 'Side', wheel('z', XT, y, z), 'bevel wheel 1:1')
    c.hold(i, h, 'glued on the shaft with retaining compound, 250 °C take it off')
    i = c.buy('Side shaft ring', 'Side', rod('z', XT, y, 11.4, 2543.1, 2544.2, 8.5), 'retaining ring 22')
    c.names[k]['cut'].append(rod('z', XT, y, 11.5, 2543, 2544.3, 11))
    c.hold(i, k, 'snaps into its groove')
    e = c.add('Side head cover', 'Side', [box(XT - 14, XT + 14, y + 17, y + 28, z - 14, z + 14), rod('y', XT, z, 10.95, y + 13.5, y + 17)], 'mill', AL, cut=[rod('y', XT, z, 8, y + 13, y + 26), rod('y', XT, z, 7, y + 25, y + 29)])  # fmt: skip
    for a in (-10.8, 10.8):
        for d in (-10.8, 10.8):
            c.screw('M3', 16, (XT + a, y + 28, z + d), (0, -1, 0), [e, k])
    b = c.buy('Side bit bearing', 'Side', rod('y', XT, z, 8, y + 16, y + 26, 4), 'bearing 688 pair')
    c.hold(b, e, 'pressed in')
    h = c.add('Side bit holder', 'Bit S', [rod('y', XT, z, 6.5, y + 26.2, y + 46), rod('y', XT, z, 4, y + 8, y + 26.2)], 'turn', HARD, cut=[rod('y', XT, z, 3.3, y + 33, y + 47)], note=hexagon)  # fmt: skip
    c.hold(h, b, 'shoulder on one side, the bevel wheel on the other')
    i = c.buy('Side bevel wheel', 'Bit S', wheel('y', XT, z, y), 'bevel wheel 1:1')
    c.hold(i, h, 'glued on the shaft with retaining compound, 250 °C take it off')
    i = c.buy('Side bit magnet', 'Bit S', rod('y', XT, z, 2.5, y + 33, y + 36), 'magnet 5x3')
    c.hold(i, h, 'glued into the bottom of the hexagon')
    b = c.buy('Side bit', 'Bit S', [rod('y', XT, z, 2, y + 50, y + BIT), rod('y', XT, z, 3.17, y + 36, y + 50)], 'bit')
    c.hold(b, h, 'the magnet holds it in the hexagon')
    c.axis('Side turn', 'Bit S', 'Side', 'turn', (0, 1, 0), (XT, 0, z), -72000, 72000, 0, 'M42', 36, 'turns the lying bit', gear=10.0, speed=600, accel=4000, eff=0.75)  # fmt: skip
    # probe on a small actuator of our own
    y, m = CY + PROBE, 'Probe'
    h = c.add('Probe holder', 'Y', box(996, 1079, y - 9, y + 9, 2614, 2634), 'mill', AL, cut=[rod('z', XT, y, 7, 2613, 2635), rod('z', 1067, y, 2.3, 2613, 2635)])  # fmt: skip
    for z in (2618.5, 2629.5):
        c.screw('M4', 25, (984, y, z), (1, 0, 0), [plate, h], sink=4)
    i = c.add('Probe bush', 'Y', rod('z', XT, y, 7, 2614, 2634, 4.05), 'turn', POM)
    c.hold(i, h, 'pressed in')
    a = c.buy(
        'Probe actuator',
        'Y',
        box(1058, 1076, y - 7.5, y + 7.5, 2634, 2716),
        'A15',
        cut=rod('z', 1067, y, 2.1, 2633, 2717),
    )
    for d in (-6, 6):
        c.screw('M3', 25, (1067 + d, y, 2614), (0, 0, 1), [h, a])
    p = c.add('Probe stem', m, [rod('z', XT, y, 4, 2553, 2712), rod('z', XT, y, 3, 2537, 2553)], 'turn', HARD)
    c.hold(p, i, 'slides in it')
    k = c.add('Probe arm', m, box(1039, 1073, y - 7, y + 7, 2545, 2553), 'mill', AL, cut=[rod('z', XT, y, 3.05, 2544, 2554), rod('z', 1067, y, 2, 2544, 2554)])  # fmt: skip
    b = c.buy('Probe body', m, rod('z', XT, y, 10, 2523, 2545), 'own strain gauge probe', cut=[rod('z', XT, y, 3, 2537, 2546)])  # fmt: skip
    c.hold(b, p, 'thread M6, it clamps the arm against the shoulder of the stem')
    c.hold(k, p, 'clamped between the shoulder of the stem and the probe')
    i = c.add('Probe push rod', m, rod('z', 1067, y, 2, 2545, 2640), 'turn', HARD, note='M4 at both ends. It takes the place of the rod of the actuator')  # fmt: skip
    c.hold(i, k, 'thread M4, thread lock of middle strength')
    s = c.add('Probe', m, [rod('z', XT, y, 0.75, 2507, 2523), rod('z', XT, y, 1, TIP, 2507)], 'buy', 'stylus with a ball of ruby, 2 mm', kg=0.001, note='in the price of the probe')  # fmt: skip
    c.hold(s, b, 'thread M3')
    c.axis('Probe', m, 'Y', 'slide', (0, 0, 1), (0, 0, 0), -50, 0, 0, 'A15', 1, 'lets the probe down', speed=20, accel=200)  # fmt: skip
    # camera
    a = c.add('Camera arm', 'Y', [box(984, 1111, CY + 74, CY + 80, 2636, 2673), box(1076, 1111, CY + 71, CY + 74, 2662.1, 2665), box(1076, 1078.9, CY + 71, CY + 74, 2636, 2662.1)], 'mill', AL, note='two edges for the housing of the camera')  # fmt: skip
    for z in (2642, 2667):
        c.screw('M4', 16, (990, CY + 80, z), (0, -1, 0), [a, plate], sink=2)
    for z in (2648, 2661):  # a new camera looks at the same place again
        i = c.buy('Camera stop', 'Y', rod('y', 990, z, 1.5, CY + 64, CY + 80), 'dowel pin 3x16')
        for part in (a, plate):
            c.names[part]['cut'].append(rod('y', 990, z, 1.5, CY + 63.5, CY + 81))
        c.hold(i, a, 'pressed in, it slides into its hole in the tool plate')
    q = c.buy('Camera', 'Y', [box(1079, 1111, CY + 42, CY + 74, 2636, 2662), rod('z', 1095, CY + 58, 8, 2628, 2636)], 'camera with ring light')  # fmt: skip
    c.hold(q, a, 'two M3, pushed against both edges of the arm')


def puller(c, tubes):
    """A hook over the first place fetches the tray from the lift and pushes it back."""
    g, m, h, tube = 'base', 'Pull', 'Hook', tubes[R1, 'east']
    for x in (XL - 130, XL + 130):
        a = c.add('Porch arm', g, [box(x - 10, x + 10, -85, 74, 2397, 2419), box(x - 10, x + 10, 50, 74, 2351, 2397), box(x - 10, x + 10, 74, R1 - 30, 2351, 2373)], 'mill', AL, note='carries the strip over the guard up to the lift')  # fmt: skip
        c.hold(a, tube, 'welded')
        s = c.add('Porch strip', g, box(x - 5, x + 5, -85, 74, 2419, STRIP), 'mill', POM)
        for y in (-72, 0, 61):
            c.screw('M3', 8, (x, y, STRIP), (0, 0, -1), [s, a], sink=3.5)
    b = c.add('Puller beam', g, box(1181, 1211, -68, 856, 2530, 2560), 'bar', ST, cut=[box(1185, 1207, -69, 857, 2534, 2556)], note='tube 30 x 30 x 4')  # fmt: skip
    groove = box(1206, 1208, -69, 857, 2542, 2548)  # room for the tips of the screws of the rail
    south = c.add('Puller plug south', g, box(1185, 1207, -68, -38, 2534, 2556), 'mill', AL, cut=groove)
    north = c.add('Puller plug north', g, box(1185, 1207, 806, 856, 2534, 2556), 'mill', AL, cut=groove)
    middle = c.add('Puller plug middle', g, box(1185, 1207, 42, 72, 2534, 2556), 'mill', AL, cut=groove)
    for q in (south, middle, north):
        c.hold(q, b, 'pushed into the tube, the screws hold it')
    # the southern post stands behind the shutter. Its arm reaches over the way of the car and holds the beam on its left side
    a = c.add('Puller post south', g, box(1350, 1370, 60, 76, 2351, 2574), 'bar', AL)
    f = c.add('Puller foot south', g, box(1350, 1370, 76, R1 - 30, 2351, 2373), 'bar', AL)
    q = c.add('Puller arm south', g, [box(1171, 1370, 48, 64, 2574, 2590), box(1330, 1370, 64, 76, 2574, 2590), box(1171, 1181, 48, 64, 2530, 2574)], 'mill', AL)  # fmt: skip
    c.hold(a, f, 'welded')
    c.hold(f, tube, 'welded')
    c.hold(q, a, 'welded all round')
    for z in (2539, 2551):
        c.screw('M5', 25, (1171, 56, z), (1, 0, 0), [q, b, middle], sink=5)
    n = c.add('Puller post north', g, [box(1350, 1370, 840, 856, 2351, 2570), box(1221, 1350, 840, 856, 2558, 2570), box(1211, 1221, 840, 856, 2530, 2570)], 'mill', AL)  # fmt: skip
    f = c.add('Puller foot north', g, box(1350, 1370, R2 + 30, 840, 2351, 2373), 'bar', AL)
    c.hold(n, f, 'welded')
    c.hold(f, tubes[R2, 'east'], 'welded')
    for z in (2538.5, 2552):
        c.screw('M5', 25, (1221, 848, z), (-1, 0, 0), [n, b, north])
    r = c.buy('Puller rail', g, box(1211, 1219, -64, 838, 2539, 2551), 'rail MGN12 long')
    for u in raster(902, 25, 75):
        c.screw('M3', 8, (1219, u - 64, 2545), (-1, 0, 0), [r, b], sink=4.5)
    yc = 818.0
    k = c.buy('Puller block', m, box(1214, 1224, yc - 17.35, yc + 17.35, 2531.5, 2558.5), 'block MGN12C', cut=[box(1213, 1219.4, yc - 18, yc + 18, 2538.7, 2551.3)])  # fmt: skip
    c.hold(k, r, 'runs on it')
    p = c.add('Puller car', m, [box(1224, 1232, 750, 838, 2499, 2571), box(1184, 1224, 750, 774, 2487, 2517), box(1203.7, 1224, 811, 826.5, 2561.5, 2571)], 'mill', AL,
              cut=[box(1189.8, 1202.2, 754.3, 769.7, 2486, 2518)])  # fmt: skip
    for a in (-7.5, 7.5):
        for d in (-10, 10):
            c.screw('M3', 8, (1232, yc + a, 2545 + d), (-1, 0, 0), [p, k], sink=3.4)
    c.axis('Pull', m, g, 'slide', (0, 1, 0), (0, 0, 0), OUT, 0, 0, 'M42', 40, 'fetches a tray', speed=150, accel=100, eff=0.85)  # fmt: skip
    a = c.buy(
        'Hook actuator', m, box(1232, 1250, 754.5, 769.5, 2490, 2572), 'A15', cut=rod('z', 1241, 762, 2.1, 2489, 2573)
    )
    for z in (2526, 2556):
        c.screw('M3', 12, (1224, 762, z), (1, 0, 0), [p, a])
    # the corners of the stem are cut away, so that a cutter of 6 mm can mill its slot
    k = c.add('Hook', h, [box(1190, 1202, 757.7, 766.3, 2463, 2525), box(1193.2, 1198.8, 754.5, 757.7, 2463, 2525), box(1193.2, 1198.8, 766.3, 769.5, 2463, 2525), box(1190, 1202, 754.5, 758.4, 2453, 2463), box(1190, 1202, 765.6, 769.5, 2453, 2463),
                          box(1202, 1246, 758, 766, 2474, 2480)], 'mill', HARD, cut=rod('z', 1241, 762, 2, 2473, 2481), note='a fork that comes down over the bar of the tray')  # fmt: skip
    c.hold(k, p, 'slides in its slot')
    i = c.add('Hook rod', h, rod('z', 1241, 762, 2, 2474, 2500), 'turn', HARD, note='M4 at both ends. It takes the place of the rod of the actuator')  # fmt: skip
    c.hold(i, k, 'thread M4, thread lock of middle strength')
    c.axis('Hook', h, m, 'slide', (0, 0, 1), (0, 0, 0), -13, 0, 0, 'A15', 1, 'lets the fork down', speed=15, accel=200)
    # belt over the tube: one run on each side of its middle, both ends clamped to the car
    f = c.add('Pull motor bracket', g, [box(1160, 1172, 812, 856, 2530, 2574), box(1172, 1181, 812, 856, 2530, 2568)], 'mill', AL)  # fmt: skip
    for y in (818, 833):
        c.screw('M4', 35, (1160, y, 2545), (1, 0, 0), [f, b, north], sink=0)
    q = c.add('Pull motor plate', g, box(1160, 1218, 812, 856, 2574, 2580), 'mill', AL, cut=[rod('z', XL, 834, 11.2, 2573, 2581)])  # fmt: skip
    for y in (822, 846):
        c.screw('M4', 16, (1166, y, 2580), (0, 0, -1), [q, f])
    o = c.buy('Pull motor', g, [box(XL - 21.15, XL + 21.15, 834 - 21.15, 834 + 21.15, 2580, 2631.2), rod('z', XL, 834, 2.5, 2562, 2580)], 'M42')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 10, (XL + a, 834 + d, 2574), (0, 0, 1), [q, o])
    a = c.buy('Pull pulley', g, rod('z', XL, 834, 6.5, 2562, 2571, 2.5), 'pulley GT3 20')
    c.hold(a, o, 'clamped')
    e = c.buy('Pull idler', g, rod('z', XL, -58, 6.5, 2562, 2571), 'idler GT3 20')
    i = c.buy('Pull idler shim', g, rod('z', XL, -58, 5, 2560, 2562), 'shim ring 5x10x1', note='two of them')
    c.screw('M5', 25, (XL, -58, 2571), (0, 0, -1), [e, i, b, south])
    for d in (-1, 1):
        t = c.buy('Pull belt', g, box(XL + d * 7.1 - 0.6, XL + d * 7.1 + 0.6, -58, 834, 2563, 2569), 'belt GT3 long')
        c.hold(t, a, 'runs on it, clamped to the car')
    k = c.add('Pull belt clamp', m, box(1198.4, 1202.5, 811, 826.5, 2562, 2570.5), 'mill', ST, note='toothed on the side of the belt: 1 mm deep, 1 mm wide, every 2 mm. The two ends of the belt lie on both sides of its screw')  # fmt: skip
    c.screw('M3', 30, (1232, 818.75, 2566.2), (-1, 0, 0), [p, 'Pull belt 2', k], sink=4)


WHEEL = 1399.0, 72.2  # axis of the wheel that moves the shutter


def shutter(c, front):
    """A sheet that hangs in a rail over the hatch and runs along the wall. A rubber tyre moves it."""
    g = 'base'
    r = c.add('Shutter rail', g, box(1256, 1728, 41.5, 57, 2513.8, 2523.5), 'mill', AL, cut=[box(1255, 1729, 46.5, 52, 2513, 2516.5)])  # fmt: skip
    for x in (1275, 1345, 1430, 1500, 1715):
        c.screw('M3', 10, (x, 40, 2520), (0, 1, 0), [front, r])
    ledge = []  # in two pieces: between them turns the wheel that moves the sheet
    for x0, x1, places in ((1256, 1390.5, (1270, 1350)), (1407.5, 1728, (1440, 1530, 1620, 1715))):
        e = c.add('Shutter ledge', g, box(x0, x1, 48.8, 57, 2510.8, 2513.8), 'mill', POM, cut=[rod('z', *WHEEL, 24.9, 2510, 2515)], note='both ends chamfered 1 mm above: the shutter comes back onto it')  # fmt: skip
        for x in places:
            c.screw('M3', 8, (x, 54.5, 2510.8), (0, 0, 1), [e, r])
        ledge.append(e)
    s = c.add('Shutter', 'Shutter', [box(1036, 1404, 46.8, 48.3, 2427, 2515.5), box(1076, 1404, 48.3, 51.3, 2514, 2515.5)], 'sheet', SHEET)  # fmt: skip
    c.hold(s, ledge[0], 'hangs on it with its folded edge')
    # closed, it hangs over the end of the rail. This foot takes its other end
    f = c.add('Shutter foot', g, box(1014, 1044, 41.5, 53, 2412, 2432), 'mill', AL, cut=[box(1030, 1045, 46.3, 48.8, 2426.8, 2433), box(1040, 1045, 45, 50.1, 2426.8, 2433)])  # fmt: skip
    for x in (1019, 1035):
        c.screw('M3', 10, (x, 40, 2417.5), (0, 1, 0), [front, f])
    x, y = WHEEL
    b = c.add('Shutter bracket', g, box(1370, 1421, 50, 96, 2524.5, 2530), 'mill', AL, cut=[rod('z', x, y, 11.2, 2523, 2531)])  # fmt: skip
    c.hold(b, 'Puller post south', 'welded')
    o = c.buy('Shutter motor', g, [box(x - 21.1, x + 21.1, y - 21.15, y + 21.15, 2530, 2581.2), rod('z', x, y, 2.5, 2510, 2530)], 'M42')  # fmt: skip
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 6, (x + a, y + d, 2524.5), (0, 0, 1), [b, o], sink=2.9)
    w = c.add(
        'Shutter wheel',
        g,
        [rod('z', x, y, 22.4, 2505.4, 2513.4), rod('z', x, y, 8, 2513.4, 2519)],
        'turn',
        AL,
        cut=[rod('z', x, y, 2.5, 2509, 2520)],
    )  # fmt: skip  over the highest load of a tray
    c.hold(w, o, 'glued on the shaft with retaining compound, 250 °C take it off')
    t = c.buy('Shutter tyre', g, rod('z', x, y, 23.9, 2507.9, 2510.9, 22.4), 'O-ring 42x3')
    c.hold(t, w, 'stretched into its groove')
    c.axis('Shutter', 'Shutter', g, 'slide', (1, 0, 0), (0, 0, 0), 0, SHUT, 0, 'M42', 150, 'closes the way to the lift, a switch at each end', speed=150, accel=300, eff=0.8)  # fmt: skip


def hatch(c, front, floor):
    """The hatch hangs outside in front of the wall, left of the post of the frame. From here a hand reaches the tools and each tray. Its lock
    lies under the table."""
    g, m = 'base', 615.0
    d = c.buy('Hatch', g, box(436, 794, 35, 40, 2340, 2513), 'hatch with lock')
    s = c.buy('Hatch hinge', g, box(m - 60, m + 60, 33, 35, 2503.5, 2523.5), 'hatch hinge')
    e = c.add('Hinge strip', g, box(m - 60, m + 60, 35, 40, 2514, 2523.5), 'bar', AL)
    o = c.add('Hinge plate', g, box(m - 60, m + 60, 40, 45, 2501.5, 2510.5), 'bar', AL)
    for x in (m - 50, m - 18, m + 18, m + 50):
        c.screw('M3', 20, (x, 33, 2519.75), (0, 1, 0), [s, e, front, 'Hinge bar'])
        c.screw('M3', 12, (x, 33, 2507.25), (0, 1, 0), [s, d, o])
    k = Place((799, 77.5, 2341), '-x', '-y', '+z')
    plate = [box(644, 799, 56.5, 98.5, 2327.5, 2341)]
    bar = ('Hatch key bar', k.box(173.7, 193.7, 42.5, 52.5, 6.5, 46.5), 20)
    hatch_lock(c, 'Hatch lock', k, g, plate, floor, AL, d, g, 37.5, bar)
    c.held = [h for h in c.held if h['part'] != 'Hatch lock plate']  # screws and no weld: the floor is thin
    for x in (659, 784):
        for y in (65, 90):
            c.screw('M4', 12, (x, y, 2326), (0, 0, 1), [floor, 'Hatch lock plate'])


def housing(c, tubes):
    """Floor, two ends, roof and hood are riveted into one frame. Front and back come off with their screws, the back from the aisle."""
    g, t, n0 = 'base', 1.5, 40.0
    x0, x1, y0, y1, lo, low, hi, h0, h1 = 390.0, 1842.0, 41.5, 858.0, 2326.0, 2524.0, 2797.0, 847.5, 1424.0
    cuts = [box(x - 20.4, x + 20.4, y - 20.4, y + 20.4, lo - 1, lo + 2) for x in (831, 1591) for y in (R1, R2)]
    cuts += [box(x - 3.2, x + 3.2, R1, R2, lo - 1, lo + 2) for x in (831, 1591)]
    cuts += [box(a, a + 71, y - 3.2, y + 3.2, lo - 1, lo + 2) for a in (851, 1501) for y in (R1, R2)]
    up = lo + t, lo + 13.5
    f = c.add('Housing floor', g, [box(x0, x1, y0, y1, lo, lo + t), box(x0, x0 + t, 60, 840, *up), box(x1 - t, x1, 60, 840, *up), box(410, 1822, y0, y0 + t, *up), box(410, 1822, y1 - t, y1, *up)], 'sheet', SHEET, cut=cuts)  # fmt: skip
    for (y, side), tube in tubes.items():
        for x in (440, 760) if side == 'west' else (1050, 1400, 1700):
            q = c.add('Floor spacer', g, rod('z', x, y, 6, lo + t, BASE), 'turn', AL)
            i = c.buy('Floor nut', g, rod('z', x, y, 3.4, BASE, BASE + 14), 'rivet nut M5 long')
            c.names[tube]['cut'].append(rod('z', x, y, 3.5, BASE - 0.1, BASE + 4))
            c.hold(i, tube, 'squeezed into its hole of 7 mm')
            c.screw('M5', 16, (x, y, lo), (0, 0, 1), [f, q, i])
    side = [(60, 840, low - t, low)]
    ends = {}
    for name, a, s in (('left', x0, 1), ('right', x1, -1)):
        X = lambda u, v: sorted((a + s * u, a + s * v))  # noqa: B023, E731
        q = c.add(f'Housing {name}', g, [box(*X(-t, 0), y0, y1, lo, low), box(*X(0, 14), 60, 840, low - t, low), box(*X(0, 14), y0, y0 + t, 2345, 2510), box(*X(0, 14), y1 - t, y1, 2345, 2510)], 'sheet', SHEET)  # fmt: skip
        c.rivets('Rivets floor', g, q, f, 'x', [(y, lo + 8) for y in (90, 290, 560, 800)], a - s * t, s, 3)
        ends[name] = q
    roofs = {}
    for name, a, b in (('left', x0 - t, h0 - t), ('right', h1 + t, x1 + t)):
        fold = [box(1736, 1822, y0, y0 + t, low - 14, low)] if name == 'right' else []
        q = c.add(f'Housing roof {name}', g, [box(a, b, y0, y1, low, low + t), *fold, box(*((410, 830) if name == 'left' else (1445, 1822)), y1 - t, y1, low - 14, low)], 'sheet', SHEET)  # fmt: skip
        x = x0 + 7 if name == 'left' else x1 - 7
        c.rivets('Rivets roof', g, q, ends[name], 'z', [(x, y) for y in (90, 290, 560, 800)], low + t, -1, 3)
        roofs[name] = q
    # it carries the hatch and the upper edge of the front there
    q = c.add('Hinge bar', g, box(406, 830, y0, y0 + 11.5, 2512, low), 'bar', AL)
    for x in (430, 620, 810):
        c.screw('M4', 10, (x, y0 + 6, low + t), (0, 0, -1), [roofs['left'], q])
    k = c.add('Housing hood', g, [box(h0 - t, h1 + t, y0, y1, hi, hi + t), box(880, 1390, y0, y0 + t, 2785.5, hi), box(880, 1390, y1 - t, y1, 2785.5, hi)], 'sheet', SHEET)  # fmt: skip
    hoods = {}
    for name, a, s in (('left', h0, 1), ('right', h1, -1)):
        X = lambda u, v: sorted((a + s * u, a + s * v))  # noqa: B023, E731
        q = c.add(f'Housing hood {name}', g, [box(*X(-t, 0), y0, y1, low, hi), box(*X(-15.5, -t), 60, 840, low + t, low + 2 * t), box(*X(0, 14), 60, 840, hi - t, hi), box(*X(0, 14), y0, y0 + t, 2540, 2780), box(*X(0, 14), y1 - t, y1, 2540, 2780)], 'sheet', SHEET)  # fmt: skip
        c.rivets('Rivets hood', g, q, roofs[name], 'z', [(a - s * 8.5, y) for y in (90, 290, 560, 800)], low + 2 * t, -1, 3)  # fmt: skip
        c.rivets('Rivets top', g, k, q, 'z', [(a + s * 7, y) for y in (90, 290, 560, 800)], hi + t, -1, 3)
        hoods[name] = q
    top = [box(h0 - t, h1 + t, n0, y0, low + t, hi + t)]
    front = c.add('Housing front', g, [box(x0 - t, x1 + t, n0, y0, lo, low + t), *top], 'sheet', SHEET,
                  cut=[box(1041, 1351, n0 - 1, y0 + 1, 2422, 2512), *(box(x - 11, x + 11, n0 - 1, y0 + 1, 2396, 2423) for x in (XL - 130, XL + 130)), box(1168, 1254, n0 - 1, y0 + 1, 2511, 2592), box(444, 786, n0 - 1, y0 + 1, 2346, 2511)],
                  note='The upper opening is for the beam and the car of the hook. From the door of the lift it is 1.5 m away')  # fmt: skip
    back = c.add('Housing back', g, [box(x0 - t, x1 + t, y1, y1 + t, lo, low + t), box(h0 - t, h1 + t, y1, y1 + t, low + t, hi + t)], 'sheet', SHEET, note='comes off from the aisle, where the floor lies 1.4 m under the cell')  # fmt: skip
    for wall, face, way, bottom, right in ((front, y0, 1, (450, 700, 990, 1200, 1400, 1700), (1780,)), (back, y1, -1, (450, 700, 990, 1200, 1500, 1750), (1500, 1650, 1780))):  # fmt: skip
        spots = [(f, x, lo + 7.5) for x in bottom]
        spots += [(ends[e], x, z) for e, x in (('left', x0 + 7), ('right', x1 - 7)) for z in (2370, 2490)]
        spots += [(roofs['left'], x, low - 6) for x in (450, 620, 800) if wall != front] + [
            (roofs['right'], x, low - 6) for x in right
        ]
        spots += [(hoods[e], x, z) for e, x in (('left', h0 + 7), ('right', h1 - 7)) for z in (2600, 2750)]
        spots += [(k, x, 2791) for x in (900, 1135, 1370)]
        for on, x, z in spots:
            i = c.buy('Wall nut', g, rod('y', x, z, 3, *sorted((face, face + way * 10))), 'rivet nut M4')
            c.names[on]['cut'].append(rod('y', x, z, 3, *sorted((face - way * 0.1, face + way * 2))))
            c.hold(i, on, 'squeezed into its hole of 6 mm')
            c.screw('M4', 10, (x, face - way * 1.5, z), (0, way, 0), [wall, i])
    return front, f


def build():
    c = Cell()
    tubes, sill, plate, end = bed(c)
    table(c, plate, end)
    plate, shelf = carriage(c, portal(c, sill, plate))
    tools(c, plate, shelf)
    puller(c, tubes)
    front, floor = housing(c, tubes)
    shutter(c, front)
    hatch(c, front, floor)
    # behind the motor of the table, over the way of its cable down to the floor
    cable_entry(c, 'Housing right', Place((1843.5, 690, 2440), '+y', '+z', '+x'), 120, 3, 1.5)
    return c


GRID = 45.0, -112.5, 115.0  # step of the holes for the nests in a tray, the first one from its middle and from the lift


def nest_holes():
    """Holes for dowels and threads take turns. src/nests.py puts every nest on them."""
    step, x, y = GRID
    head = dict(part='Tray', x=C0 + PLACE + x, y=y, z=PALLET, size='', head_dia='', head_deep='', nm='', way='0 0 -1', n=15, step=f'0 {step:g} 0', m=3, step2=f'{2 * step:g} 0 0', families=2, until='')  # fmt: skip
    more = [dict(id='P1', kind='hole', what='holes Ø6 H7, 5 deep, reamed, for the dowels of the nests. Each within 0.03 of its place', screw='', dia=6, deep=5, thread_mm='', shift=f'{step:g} 0 0'),
            *(dict(id=i, kind='thread', what='threads M4-6H right through, drill 3.3, for the screws of the nests', x=C0 + PLACE + a, y=b, n=n, step=f'0 {2 * step:g} 0', families=1, screw='M4', dia=3.3, deep=8, thread_mm=8, shift='')
              for i, a, b, n in (('P2', x + step, y, 8), ('P3', x, y + step, 7)))]  # fmt: skip
    names = 'part,id,kind,what,x,y,z,size,screw,dia,deep,thread_mm,head_dia,head_deep,nm,way,n,step,m,step2,families,shift,until'
    write('data/patterns.csv', [{k: (head | r)[k] for k in names.split(',')} for r in more])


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
    nest_holes()
    axes = list(csv.DictReader(open(HOME / 'data/axes.csv', encoding='utf8')))
    axes[0]['moved_kg'] = round(float(axes[0]['moved_kg']) + sum(FULL), 3)  # the frame feels the full trays as well
    write('data/axes.csv', axes)
    all_kg = on_shelf(c)
    kg = sum(float(r['kg']) for r in rows)
    print(f'{len(rows)} parts, {len(c.screws)} screws, {len(c.axes)} axes, {kg:.0f} kg, {all_kg:.0f} kg with two full trays, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors')  # fmt: skip


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes', 'on_shelf', 'patterns')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the axis cell that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
