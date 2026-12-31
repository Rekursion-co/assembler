"""Draws the mill cell: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv and axes.csv.

python design/Mill/src/cell.py. World of the factory in mm: x along the aisle, y from the aisle into the bay, z up.
The cell stands on the floor in the south-east bay, below the shelf with the tray port N17. The aisle lies at small y,
the guard with the hatch at large y. An upright of the upper deck at x 5316 to 5348 stands behind the cell. The machine is drawn with its table in the middle, spindle over the pallet.
"""

import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
sys.path.append(str(HOME / 'src'))  # at the end: the long mill has programs of the same names
import clip  # noqa: E402
import kit  # noqa: E402
from kit import Cell, Place, block, box, cabinet_air, cable_entry, hatch_lock, rod, table  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'mineral': 2.3, 'magnet': 7.5, 'EPDM': 1.2, 'carbide': 14.5})
AL, ST = 'EN AW-6082', 'S275'

XP = 5606.0  # middle of the pallet: its hatch lies between two uprights of the upper deck
LEFT, RIGHT = (
    XP - 446.0,
    XP + 364.0,
)  # ends of bed and beam. Right of x 5900 a girder of the frame lies over the cell from z 793
YS = 2392.0  # line of the spindle, it never leaves it
YT = 2420.0  # middle of the table as drawn
NOSE = 450.0  # lower end of the spindle as drawn
XS = XP  # spindle as drawn
TOP = 283.0  # lower side of a pallet on the table
PALLET = 25.0
RAIL = 205.0  # table rails, from the middle: under the walls that hold the pallet
LOW, HIGH = (
    430.0,
    680.0,
)  # lower and upper side of the beam: just above the highest blank, so that the cut has a short lever
FACE = 2545.0  # front of the beam
DISC = (XP - 461.0, YS - 70.0)  # middle of the tool disc
RING = 138.0  # from there to a tool
PICK = math.degrees(math.asin(70.0 / RING))  # direction of the pocket that meets the line of the spindle
TAKE = DISC[0] + RING * math.cos(math.radians(PICK))  # x of the spindle when it takes a tool
POCKETS = 16
CHANGE = 490.0  # height of the nose when it takes or gives a tool
LEAVE = (12.0, 24.0)  # so far the spindle has gone at each stop while the disc turns with it


def follow(d):
    """Direction of the disc when the spindle has moved by d along x out of a clip: the tool leaves straight between the two arms, though the spindle passes beside the middle of the disc."""
    return math.degrees(math.atan2(YS - DISC[1], TAKE - DISC[0] + d))


STORE = 2825.0  # middle of the pallets in the store
PITCH = 130.0  # from shelf to shelf
SWAP = 2575.0  # middle of the table when a pallet changes over
SWING = 125.0  # arm that pulls the pallets
SETTER = -271.0  # tool setter, from the middle of the pallet
RODS = (LEFT + 40, RIGHT - 44)  # x of the tie rods
ANCHOR = (84.0, 109.0)  # height of the bars in the bed that hold the tie rods
FEET = [(x, y) for x in (LEFT + 30, RIGHT - 30) for y in (2180, 2650)]
FOLDED = (4800, 4912, 2180, 2908, 80, 780)  # the cabinet with its lid
END = 336.0  # block at the far end of the X screw, from the middle of the pallet
FAR = 240.0  # last place of the spindle along the beam, the same
BOLTS = 13  # screws in each X rail
NUT = 'its thread, turned with a socket with four teeth, thread lock of low strength, '
LONGER = 1.0  # beam of another machine that uses this head, over the beam of the cell
X = [(-1, 0, 0), (1, 0, 0)]
Y = [(0, -1, 0), (0, 1, 0)]
Z = [(0, 0, -1), (0, 0, 1)]


def base(c):
    """Bed, legs and beam: mineral casting and steel tube, pressed together by four rods."""
    g = 'base'
    b = c.add(
        'Bed', g, box(LEFT, RIGHT, 2146, 2702, 30, 150), 'cast', 'mineral',
        cut=[box(XP - 50, XP + 50, 2145, 2703, 118, 151), *(box(x - 20, x + 20, 2160, 2691, 138, 151) for x in (XP - RAIL, XP + RAIL))],
        note='cast upside down on the granite plate of the workshop, with the inserts of Mill/bed/README.md. It leaves its mould after 24 hours and carries load after 7 days',
    )  # fmt: skip
    for x, y in FEET:
        f = c.buy('Levelling foot', g, rod('z', x, y, 24, 0, 30), 'levelling foot M16', note='its stud cut to 50 mm above the ball')  # fmt: skip
        c.hold(f, 'floor', 'stands on it')
    for x in (XP - RAIL, XP + RAIL):
        s = c.add(
            'Y rail seat', g, box(x - 20, x + 20, 2160, 2688, 138, 150), 'bar', ST, note='flat bar 40 x 12, cast in'
        )
        c.hold(s, b, 'cast in')
        r = c.buy('Y rail', g, box(x - 10, x + 10, 2161, 2687, 150, 167.5), 'rail HGR20', kg=1.17)
        for k in range(9):
            c.screw('M5', 16, (x, 2184 + 60 * k, 167.5), (0, 0, -1), [r, s], sink=9)
    seat = c.add(
        'Y drive seat', g, box(XP - 48, XP + 48, 2160, 2688, 108, 118), 'bar', ST, note='flat bar 100 x 10, cast in'
    )
    c.names[b]['cut'].append(box(XP - 48.2, XP + 48.2, 2159, 2689, 107.9, 119))
    c.hold(seat, b, 'cast in')
    legs = []
    rods = [(x, y) for x in RODS for y in (2604, 2676)]
    for name, x0 in (('left', LEFT), ('right', RIGHT - 80)):
        t = c.add(f'Leg {name}', g, box(x0, x0 + 80, 2580, 2700, 150, LOW), 'bar', ST, cut=[box(x0 + 8, x0 + 72, 2588, 2692, 149, LOW + 1)],
                  note='tube 120 x 80 x 8, both ends milled square on the used mill of the workshop, both legs within 0.02 of the same length')  # fmt: skip
        f = c.add(f'Leg filling {name}', g, box(x0 + 8, x0 + 72, 2588, 2692, 150, LOW), 'cast', 'mineral',
                  cut=[rod('z', x, y, 8.6, 149, LOW + 1) for x, y in rods])  # fmt: skip
        c.hold(f, t, 'cast in')
        c.hold(t, b, 'pressed on by its two tie rods, a layer of filled epoxy levels it')
        legs.append(t)
    beam = c.add('Beam', g, [box(LEFT, RIGHT, FACE, FACE + 150, LOW, HIGH), box(LEFT - 12, LEFT, FACE, FACE + 150, LOW, HIGH)], 'bar', ST,
                 cut=[box(LEFT, RIGHT + 1, FACE + 8, FACE + 142, LOW + 8, HIGH - 8), *(rod('z', x, y, 8.6, LOW - 1, HIGH + 1) for x, y in rods)],
                 note='tube 250 x 150 x 8 with a welded plate of 12 mm at its left end. The rails are set on epoxy on the granite plate: they lie on it with their upper faces, the beam lies on them')  # fmt: skip
    f = c.add('Beam filling', g, box(LEFT, RIGHT, FACE + 8, FACE + 142, LOW + 8, HIGH - 8), 'cast', 'mineral', cut=[rod('z', x, y, 8.6, LOW + 7, HIGH - 7) for x, y in rods])  # fmt: skip
    c.hold(f, beam, 'cast in')
    for x, y in rods:
        r = c.buy('Tie rod', g, [rod('z', x, y, 8, ANCHOR[0], HIGH + 20), rod('z', x, y, 15, HIGH, HIGH + 3), rod('z', x, y, 13, HIGH + 3, HIGH + 17)], 'tie rod M16', note='with a hard washer and a nut above')  # fmt: skip
        c.names[b]['cut'].append(rod('z', x, y, 9, ANCHOR[1], 151))
        c.hold(beam, r, 'its nut with 120 Nm, oiled above and below: 43 kN')
        c.hold(beam, legs[0] if x < XP else legs[1], 'pressed on by the rods')
    for z in (LOW + 22, HIGH - 22):
        r = c.buy(
            'X rail', g, box(LEFT + 10, RIGHT - 6, FACE - 17.5, FACE, z - 10, z + 10), 'rail HGR20', kg=1.72 * LONGER
        )
        for k in range(BOLTS):
            c.screw('M5', 16, (LEFT + 38 + 60 * k, FACE - 17.5, z), (0, 1, 0), [r, beam], sink=9)
    return b, beam


def bed_inserts(c):
    """What lies in the mould before the bed is cast, drawn after all others so that no other part got a new number. Sums and casting sheet: bed.py."""
    g = 'base'
    for x in RODS:
        a = c.add('Tie rod anchor', g, box(x - 20, x + 20, 2586, 2694, *ANCHOR), 'bar', ST, cut=[rod('z', x, y, 8, ANCHOR[0] - 1, ANCHOR[1] + 1) for y in (2604, 2676)],
                  note='flat bar 40 x 25, two threads M16 through it. Each rod turns in until it is flush below')  # fmt: skip
        c.names['Bed']['cut'].append(box(x - 20, x + 20, 2586, 2694, *ANCHOR))
        c.hold(a, 'Bed', 'cast in')
        for p in c.parts:
            if p['base'] == 'Tie rod' and p['shapes'][0][1] == x:
                c.hold(p['name'], a, 'thread M16, 25 mm deep')
    for i, (x, y) in enumerate(FEET):
        n = c.buy('Foot nut', g, rod('z', x, y, 13, 30, 78, 8), 'long nut M16')
        c.names['Bed']['cut'].append(rod('z', x, y, 13, 29, 78))
        c.hold(n, 'Bed', 'cast in')
        foot = 'Levelling foot' + (f' {i + 1}' if i else '')
        c.hold(foot, n, 'thread M16, 24 mm deep at least, and a lock nut below')
        c.hold('Bed', foot, 'stands on it')


def x_axis(c, beam):
    """Carriage on the front of the beam. The screw runs between the rails, in front of the beam."""
    g, m = 'base', 'X'
    y, z = 2524.0, (LOW + HIGH) / 2
    e, end = LEFT - 20, LEFT - 12  # end: outside of the plate that closes the beam
    body = [
        box(e - 24, end, y - 32, y + 42, z - 42, z + 32),
        box(end - 18, end, y + 42, 2602, z - 32, z + 32),
        box(end, e + 21, y - 18, FACE - 0.5, z - 20, z + 20),
    ]
    b = c.add('X drive block', g, body, 'mill', AL,
              cut=[box(e - 25, e + 2.5, y - 26, y + 26, z - 26, z + 33), rod('x', y, z, 12, e + 2, e + 22), rod('x', y, z, 14, e + 4.5, e + 22)])  # fmt: skip
    # the motor is screwed on this plate on the bench, where a key reaches its screws
    k = c.add('X motor plate', g, box(e - 32, e - 24, y - 32, y + 42, z - 42, z + 32), 'mill', AL, cut=[rod('x', y, z, 19.2, e - 33, e - 23)])  # fmt: skip
    for u, w in ((35, -22), (35, 22), (-20, -37), (20, -37)):
        c.screw('M5', 20, (e - 32, y + u, z + w), (1, 0, 0), [k, b], sink=0)
    for u in (2572, 2592):
        for d in (-20, 20):
            c.screw('M5', 25, (end - 18, u, z + d), (1, 0, 0), [b, beam], sink=0)
    mo = c.motor('X motor', g, 'M57', 'x', (y, z), e - 32, 1)
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 10, (e - 24, y + a, z + d), (-1, 0, 0), [k, mo], sink=5)
    q = c.buy('X coupling', g, rod('x', y, z, 12.5, e - 24.5, e - 0.5, 5.05), 'coupling')
    c.hold(q, mo, 'clamped on the shaft')
    f = XP + END  # end block, right of the last place of the carriage
    s = c.buy(
        'X screw',
        g,
        [
            rod('x', y, z, 5, e - 10.5, e + 0.5),
            rod('x', y, z, 6, e + 0.5, e + 20.5),
            rod('x', y, z, 8, e + 20.5, f + 3),
            rod('x', y, z, 6, f + 3, f + 13),
        ],
        'ball screw 1610',
        kg=1.25 * LONGER,
        note=kit.ENDS,
    )
    for x0 in (e + 4.5, e + 12.5):
        p = c.buy('X bearing', g, rod('x', y, z, 14, x0, x0 + 8, 6), 'bearing 7001 pair')
        c.hold(p, b, 'pressed in')
        c.hold(s, p, 'between its shoulder and the nut')
    n = c.buy('X nut ring', g, rod('x', y, z, 11, e + 0.5, e + 4.5, 6), 'shaft nut M12 x 1')
    c.hold(n, s, NUT + '9 Nm')
    c.cover('X bearing cover', g, 'x', e + 21, 1, (y, z), (18, 20.5, 20, 20), b)
    e = c.add('X end block', g, [box(f, f + 14, y - 18, FACE, z - 22, z + 22), box(f, f + 14, FACE - 9, FACE, z - 48, z + 48)], 'mill', AL,
              cut=[rod('x', y, z, 14, f - 1, f + 12), rod('x', y, z, 12, f - 1, f + 15)])  # fmt: skip
    for k in (-1, 1):
        c.screw('M5', 16, (f + 7, FACE - 9, z + 42 * k), (0, 1, 0), [e, beam])
    p = c.buy('X end bearing', g, rod('x', y, z, 14, f + 3, f + 11, 6), 'bearing 6001')
    c.hold(p, e, 'slides in its bore when the screw gets warm')
    c.hold(s, p, 'between its shoulder and a ring')
    q = c.buy('X end ring', g, rod('x', y, z, 8, f + 11, f + 12, 6), 'retaining ring 12')
    c.hold(q, s, 'snaps into its groove')
    # carriage: a thick steel plate that stands in front of the beam
    f0, f1 = FACE - 55, FACE - 30
    body = [box(XS - 94, XS + 94, f0, f1, 420, 770), box(XS - 50, XS + 50, f0, f1, 770, 806)]
    pocket = [box(XS - 24, XS + 47, f1 - 12, f1 + 1, z - 30, z + 30)]
    pocket += [rod('y', XS - 22.5, z + 28.5 * i, 2.6, f1 - 12, f1 + 1) for i in (-1, 1)]  # free corners for the housing
    car = c.add('X carriage', m, body, 'mill', ST, cut=[box(XS - 14, XS + 14, f0 - 1, f1 + 1, 755, 771), *pocket])
    for zr in (LOW + 22, HIGH - 22):
        for x in (XS - 55, XS + 55):
            q = block(c, 'X block', m, x, f1, zr, 77.5, 44, 25.4, 'block HGH20CA', 'x', '+y', zr)
            for a in (-18, 18):
                for d in (-16, 16):
                    c.screw('M5', 25, (x + a, f0, zr + d), (0, 1, 0), [car, q], sink=6)
            c.hold(q, 'X rail' if zr == LOW + 22 else 'X rail 2', 'runs on it')
    top = c.add(
        'X carriage top',
        m,
        box(XS - 50, XS + 50, f1, 2600, 770, 785),
        'mill',
        AL,
        cut=[rod('z', XS, 2550, 11.1, 769, 786), box(XS - 21.4, XS + 21.4, 2528.6, 2571.4, 782, 786)],
        note='the motor stands 3 mm deep in it, so that its shaft reaches through the pulley',
    )
    for a in (-36, 36):
        c.screw('M5', 50, (XS + a, f0, 777.5), (0, 1, 0), [car, top], sink=5)
    for a in (-66, 66):
        r = c.add('X gusset', m, box(XS + a - 6, XS + a + 6, f1, 2572, 754, 770), 'mill', AL)
        c.screw('M5', 40, (XS + a, f0, 762), (0, 1, 0), [car, r], sink=5)
    hs = c.add(
        'X nut housing',
        m,
        box(XS - 24, XS + 24, f1 - 12, FACE - 1, z - 30, z + 30),
        'mill',
        AL,
        cut=[rod('x', y, z, 14.2, XS - 25, XS + 25)],
    )
    for a in (-17, -3):
        for d in (-23, 23):
            c.screw('M5', 25, (XS + a, f0, z + d), (0, 1, 0), [car, hs], sink=6)
    n = c.buy(
        'X nut',
        m,
        [rod('x', y, z, 14, XS - 23, XS + 24, 8.2), box(XS + 24, XS + 34, y - 20, y + 20, z - 24, z + 24)],
        'nut 1610',
        cut=[rod('x', y, z, 8.2, XS - 24, XS + 35)],
    )
    for d in (-19, 19):
        c.screw('M5', 25, (XS + 34, y, z + d), (-1, 0, 0), [n, hs], sink=5)
    c.hold(n, s, 'runs on it')
    c.axis(
        'X',
        m,
        g,
        'slide',
        (1, 0, 0),
        (0, 0, 0),
        TAKE - XS,
        XP + FAR - XS,
        0,
        'M57',
        10.0,
        'spindle along the beam',
        speed=200,
        accel=2000,
    )
    return car, top


def z_axis(c, car, top):
    """Slide with the spindle. Its rails move, the blocks stand on the carriage."""
    m, g = 'X', 'Z'
    lo, hi = NOSE + 48, NOSE + 270
    f0 = FACE - 55  # front of the carriage
    back = f0 - 28
    s = c.add('Z slide', g, box(XS - 52, XS + 52, back - 20, back, lo, hi), 'mill', AL)
    for a in (-34, 34):
        r = c.buy('Z rail', m, box(XS + a - 7.5, XS + a + 7.5, f0 - 15, f0, 422, 806), 'rail HGR15', kg=0.56)
        for k in range(6):
            c.screw('M4', 16, (XS + a, f0 - 15, 452 + 60 * k), (0, 1, 0), [r, car], sink=5.3)
        for z in (NOSE + 92, NOSE + 235):
            b = block(c, 'Z block', g, XS + a, back, z, 61.4, 34, 23.7, 'block HGH15CA', 'z', '+y', a)
            for i in (-13, 13):
                for j in (-13, 13):
                    c.screw('M4', 20, (XS + a + i, back - 20, z + j), (0, 1, 0), [s, b], sink=4.5)
            c.hold(b, r, 'runs on it')
    y = f0 - 14
    sc = c.buy(
        'Z screw',
        m,
        [rod('z', XS, y, 6, 512, 755), rod('z', XS, y, 5, 755, 793)],
        'ball screw 1204',
        kg=0.2,
        note=kit.ENDS,
    )
    h = c.add(
        'Z bearing housing',
        m,
        box(XS - 16.5, XS + 16.5, back + 0.5, f0, 768.5, 806),
        'mill',
        AL,
        cut=[
            rod('z', XS, y, 13, 768, 788),
            rod('z', XS, y, 13.6, 770.7, 772),
            rod('z', XS, y, 9.5, 787, 793.5),
            rod('z', XS, y, 6.5, 793, 807),
        ],
        note='the screw is put together with its bearings and its nut first, and pushed in from below',
    )
    for a in (-11.5, 11.5):
        c.screw('M5', 40, (XS + a, f0 + 25, 797), (0, -1, 0), [car, h], sink=5)
    p = c.buy('Z bearing', m, rod('z', XS, y, 13, 772, 788, 5), 'bearing 7000 pair')
    c.hold(p, h, 'pressed in')
    c.hold(sc, p, 'between its shoulder and the nut')
    q = c.buy('Z bearing ring', m, rod('z', XS, y, 13.5, 770.7, 771.9, 10.6), 'retaining ring 26')
    c.hold(q, h, 'snaps into its groove, the slide hangs on it')
    for a, e in ((755, 757), (768, 772)):  # below and above the pulley
        c.sleeve(
            'Z sleeve',
            m,
            'z',
            (XS, y),
            5.05,
            7,
            a,
            e,
            sc,
            'pushed on it, the nut presses pulley and rings on the shoulder',
        )
    q = c.buy('Z nut ring', m, rod('z', XS, y, 9, 788, 792, 5), 'shaft nut M10 x 0.75')
    c.hold(q, sc, NUT + '6 Nm')
    nz = NOSE + 165
    h = c.add(
        'Z nut bracket',
        g,
        box(XS - 20, XS + 20, back, f0 - 1, nz, nz + 20),
        'mill',
        AL,
        cut=[rod('z', XS, y, 11.2, nz - 1, nz + 21)],
    )
    for a in (-14, 14):
        c.screw('M5', 30, (XS + a, back - 20, nz + 5), (0, 1, 0), [s, h], sink=5)
    n = c.buy('Z nut', g, [rod('z', XS, y, 11, nz - 17, nz + 20, 6.2), box(XS - 20, XS + 20, y - 12, y + 12, nz + 20, nz + 28)], 'nut 1204',
              cut=[rod('z', XS, y, 6.2, nz - 18, nz + 29)])  # fmt: skip
    for a in (-16, 16):
        c.screw('M4', 16, (XS + a, y, nz + 28), (0, 0, -1), [n, h], sink=0)
    c.hold(n, sc, 'runs on it')
    mo = c.motor('Z motor', m, 'M42B', 'z', (XS, 2550), 782, -1)
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M3', 16, (XS + a, 2550 + d, 770), (0, 0, 1), [top, mo], sink=0)
    for yy, h_ in ((y, sc), (2550, mo)):
        q = c.buy('Z pulley', m, rod('z', XS, yy, 12, 757, 768, 5 if yy == y else 2.5), 'pulley GT3 24')
        c.hold(q, h_, 'clamped')
    b = c.buy('Z belt', m, box(XS - 12, XS + 12, y + 12.5, 2550 - 12.5, 758, 767), 'belt GT3 9 mm', kg=0.01)
    c.hold(b, q, 'runs on it')
    # spindle
    sp = spindle(c, g)
    for z0, z1 in ((NOSE + 50, NOSE + 85), (NOSE + 222, NOSE + 257)):
        k = c.add('Spindle clamp', g, [box(XS - 50, XS + 50, YS - 20, 2442, z0, z1), rod('z', XS, YS, 50, z0, z1), box(XS - 12, XS + 12, YS - 62, YS - 45, z0, z1)], 'mill', AL, cut=[rod('z', XS, YS, 40, z0 - 1, z1 + 1), box(XS - 1, XS + 1, YS - 63, YS - 39, z0 - 1, z1 + 1), *(box(XS + d * 38, XS + d * 51, YS - 60, YS - 20, z0 - 1, z1 + 1) for d in (-1, 1))])  # fmt: skip
        for a in (-45, 45):
            c.screw('M6', 80, (XS + a, YS - 20, (z0 + z1) / 2), (0, 1, 0), [k, s], sink=0)
        for z in (z0 + 9, z1 - 9):  # across the slit
            c.screw('M5', 16, (XS + 12, YS - 56, z), (-1, 0, 0), [k], sink=5)
        c.hold(sp, k, 'clamped round')
    q = c.buy('Chip nozzle', g, box(XS + 41, XS + 60, YS - 25, YS + 25, NOSE + 6, NOSE + 48), 'suction nozzle')
    c.hold(q, sp, 'clamped')
    c.axis(
        'Z',
        g,
        m,
        'slide',
        (0, 0, 1),
        (0, 0, 0),
        361 - NOSE,
        537 - NOSE,
        0,
        'M42B',
        4.0,
        'spindle up and down',
        brake=True,
        speed=100,
        accel=1500,
    )


def spindle(c, g):
    """Own spindle in the outside sizes of a bought one with 2.2 kW: 80 mm round, 300 mm long. Its motor is the M60S.
    From below: nut, three bearings, motor in its water sleeve, two bearings, disc springs that hold the tool, two
    air pistons that let it go. It runs in a steel box before it goes into the cell (trial P20)."""

    def r(outer, z0, z1, inner=0.0):
        return rod('z', XS, YS, outer, NOSE + z0, NOSE + z1, inner)

    body = c.add('Spindle', g, r(40, 0, 300), 'mill', 'C45',
                 cut=[r(36, -1, 5.5), r(31, 5.4, 59), r(28.5, 58.9, 66), r(34.5, 65.9, 216), r(36, 215.9, 285), r(37.5, 284.9, 301), box(XS - 12, XS + 12, YS - 41, YS - 34, NOSE + 92, NOSE + 135)],
                 note='housing, bearing seats ground in one clamping. Its shoulder behind the front bearings presses their outer rings against the nut')  # fmt: skip
    nut = c.add(
        'Spindle nut',
        g,
        r(36, 0.5, 5.4, 25.5),
        'mill',
        'C45',
        note='holds the bearings, narrow gap of 0.5 mm against chips',
    )
    c.hold(nut, body, 'thread M72 x 1.5, glued with thread lock of middle strength')
    shaft = c.add('Spindle shaft', g, [r(float(q['outer']) / 2, float(q['from']), float(q['to']), 3.5) for q in table('inputs/spindle_shaft.csv')],
                  'buy', 'C45', item='spindle shaft', cut=[r(11.05, -1, 34), r(8.25, 33.9, 60), r(4.0, 59.9, 65)], note='turns. Hardened. Its cone 7:24 is drawn as a round hole. Grind it until a bought holder ISO 20 stands with its flange 2.2 mm below the nose')  # fmt: skip
    for i, z in enumerate((5.5, 20, 45)):
        b = c.buy('Spindle bearing', g, r(31, z, z + 14, 17.5), 'bearing 7007 hybrid')
        c.hold(b, body, 'pressed in')
        c.hold(shaft, b, 'between its nose and the nut behind the third one')
    for n, r0, r1 in (('inner', 17.6, 20), ('outer', 28.5, 31)):
        q = c.add(f'Spindle spacer {n}', g, r(r1, 34, 45, r0), 'mill', 'C45', note='both ground to one length')
        c.hold(q, b, 'between the bearings')
    ring = c.add('Spindle spacer front', g, r(31, 19.5, 20, 28.5), 'sheet', ST)
    c.hold(ring, 'Spindle bearing', 'between the first two bearings')
    ring = c.add(
        'Spindle spacer front inner',
        g,
        r(20, 19.5, 20, 17.6),
        'sheet',
        ST,
        note='from the same sheet as the one outside, so both are equally thick',
    )
    c.hold(ring, 'Spindle bearing', 'between the first two bearings')
    ring = c.add(
        'Spindle shaft nut',
        g,
        r(24, 59, 65, 17.5),
        'turn',
        'C45',
        note='thread M35 x 1.5 and the face in front cut in one clamping, face true within 0.005. Four holes of 4 mm behind for the key',
    )
    c.hold(ring, shaft, 'thread M35 x 1.5, 25 Nm, glued with thread lock of middle strength')
    sleeve = c.add(
        'Water sleeve',
        g,
        r(34.45, 66, 131, 29.85),
        'mill',
        AL,
        note='groove of 8 x 2.5 mm in 5.5 turns for the water, two O-rings',
    )
    c.hold(sleeve, body, 'pushed in from behind, two O-rings')
    m = c.buy('Spindle motor', g, [r(29.8, 75, 120, 14.5), r(28.5, 66, 75, 16), r(28.5, 120, 130, 16)], 'M60S', note='stack and winding, cast in filled epoxy inside the sleeve')  # fmt: skip
    c.hold(m, sleeve, 'glued in, as in the other own motors')
    mag = c.add('Spindle magnets', g, r(13.35, 76, 121, 10.35), 'buy', 'magnet', item='magnets of the M60S', note='eight blocks 9 x 3 x 45 mm, glued on the flats, wound round with 0.3 mm of glass fibre')  # fmt: skip
    c.hold(mag, shaft, 'glued and wound round')
    back = c.add('Spindle back plate', g, r(34.45, 131, 159.5, 17.5), 'mill', 'C45')
    c.hold(back, body, 'clamped by the tube behind it')
    tube = c.add('Spindle tube', g, r(34.45, 159.5, 216, 31), 'mill', AL, note='0.05 longer than its space, so the lid presses cylinder, tube, back plate and sleeve together')  # fmt: skip
    c.hold(tube, back, 'pressed on it by the floor of the cylinder')
    for z in (139, 149.2):
        b = c.buy('Spindle rear bearing', g, r(17.4, z, z + 10, 8.5), 'bearing 7003 hybrid')
        c.hold(b, back, 'slides in it, pushed by a wave spring')
        c.hold(shaft, b, 'the disc springs press it on its shoulder')
    ring = c.add(
        'Spindle spring ring',
        g,
        r(10.5, 159.2, 160.2, 7.05),
        'turn',
        'C45',
        note='hardened. It leads the force of the disc springs into the inner rings, the end of the seat stays 0.1 mm below it',
    )
    c.hold(ring, shaft, 'pushed on it')
    eye = c.add('Spindle sensor', g, box(XS - 6, XS + 6, YS - 16, YS - 11.5, NOSE + 132, NOSE + 138), 'buy', 'GPO-3', item='angle sensor', note='reads a magnet ring on the shaft')  # fmt: skip
    c.hold(eye, back, 'glued in a pocket')
    spring = c.buy('Disc springs', g, r(14, 160.2, 203.2, 7.1), 'disc springs')
    c.hold(spring, shaft, 'sit on the shaft')
    bar = c.add('Drawbar', g, [r(3.3, 34, 214), r(14, 205, 212), r(3.8, 34.2, 60)], 'mill', 'C45', note='pulls the stud of the holder with a gripper of four fingers')  # fmt: skip
    c.hold(bar, spring, 'nut on the springs')
    low = c.add('Cylinder floor', g, [r(36, 216, 226, 10.1), r(36, 226, 250, 34.0)], 'mill', AL)
    mid = c.add('Cylinder wall', g, [r(36, 250, 258, 10.1), r(36, 258, 280, 34.0)], 'mill', AL)
    top = c.add('Cylinder lid', g, [r(36, 280, 285), r(37.5, 285, 300)], 'mill', AL, note='connections for air')
    for q, on, how in (
        (low, body, 'shoulder in the housing'),
        (mid, low, 'pressed on it by the lid, a film of silicone between'),
        (top, body, 'thread M75 x 1.5, a film of silicone on the edge of the wall below'),
    ):
        c.hold(q, on, how)
    for z in (232, 264):
        q = c.add('Piston', g, [r(33.9, z, z + 12), r(10, 215 if z < 250 else 244.2, z)], 'mill', AL, note='1 mm away from the drawbar while the spindle turns, a light wave spring below lifts it')  # fmt: skip
        c.hold(q, low if z < 250 else mid, 'runs in it, one O-ring 60 x 3.5 round it and one 20 x 2.5 round its rod')
    plug = c.add('Spindle connections', g, [box(XS - 11.5, XS + 11.5, YS - 52, YS - 34.6, NOSE + 92.5, NOSE + 134.5)], 'mill', AL, cut=box(XS - 12, XS + 12, YS - 53, YS - 38.2, NOSE + 107, NOSE + 120), note='water in and out, plug of the motor and of the sensor')  # fmt: skip
    c.hold(plug, body, 'a band clip of 12 mm round the housing presses it on its O-ring')
    # no screw here: the wall is 5.5 mm thin, and behind it the water runs
    q = c.buy(
        'Plug band',
        g,
        [r(41, 107.5, 119.5, 40), box(XS + 41, XS + 53, YS - 8, YS + 8, NOSE + 107, NOSE + 120)],
        'band clip 80 to 100',
    )
    c.hold(q, body, 'pulled round it')
    return body


def y_axis(c, bed):
    """Table under the beam, with a clamp for the pallet and an arm that pulls it in."""
    g, m = 'base', 'Table'
    z = 150.0
    b = c.add('Y drive block', g, [box(XP - 42, XP + 42, 2244, 2270.5, 121, 179), box(XP - 32, XP + 32, 2270.5, 2289, 121, 179), box(XP - 47, XP + 47, 2272, 2289, 118, 129)], 'mill', AL,
              cut=[box(XP - 26, XP + 26, 2243, 2270.5, 124, 180), rod('y', XP, z, 12, 2270, 2290), rod('y', XP, z, 14, 2272.5, 2290)])  # fmt: skip
    k = c.add(
        'Y motor plate',
        g,
        box(XP - 42, XP + 42, 2236, 2244, 120.8, 179.2),
        'mill',
        AL,
        cut=[rod('y', XP, z, 19.2, 2235, 2245)],
    )
    for a in (-35, 35):
        for d in (-20, 20):
            c.screw('M5', 20, (XP + a, 2236, z + d), (0, 1, 0), [k, b], sink=0)
    for a in (-40, 40):
        c.screw('M5', 16, (XP + a, 2281, 129), (0, 0, -1), [b, 'Y drive seat'], sink=3)
    mo = c.motor('Y motor', g, 'M57', 'y', (XP, z), 2236, 1)
    for a in (-23.57, 23.57):
        for d in (-23.57, 23.57):
            c.screw('M5', 10, (XP + a, 2244, z + d), (0, -1, 0), [k, mo], sink=5)
    q = c.buy('Y coupling', g, rod('y', XP, z, 12.5, 2243.5, 2267.5, 5.05), 'coupling')
    c.hold(q, mo, 'clamped on the shaft')
    s = c.buy(
        'Y screw',
        g,
        [
            rod('y', XP, z, 5, 2257.5, 2268.5),
            rod('y', XP, z, 6, 2268.5, 2288.5),
            rod('y', XP, z, 8, 2288.5, 2676),
            rod('y', XP, z, 6, 2676, 2686),
        ],
        'ball screw 1610',
        kg=0.62,
        note=kit.ENDS,
    )
    for y0 in (2272.5, 2280.5):
        p = c.buy('Y bearing', g, rod('y', XP, z, 14, y0, y0 + 8, 6), 'bearing 7001 pair')
        c.hold(p, b, 'pressed in')
        c.hold(s, p, 'between its shoulder and the nut')
    n = c.buy('Y nut ring', g, rod('y', XP, z, 11, 2268.5, 2272.5, 6), 'shaft nut M12 x 1')
    c.hold(n, s, NUT + '9 Nm')
    c.cover('Y bearing cover', g, 'y', 2289, 1, (XP, z), (20, 20, 20, 20), b)
    e = c.add('Y end block', g, [box(XP - 22, XP + 22, 2672, 2688, 118, 172), box(XP - 47, XP + 47, 2672, 2688, 118, 129)], 'mill', AL,
              cut=[rod('y', XP, z, 14, 2671, 2685), rod('y', XP, z, 12, 2671, 2689)])  # fmt: skip
    for a in (-40, 40):
        c.screw('M5', 16, (XP + a, 2680, 129), (0, 0, -1), [e, 'Y drive seat'], sink=3)
    p = c.buy('Y end bearing', g, rod('y', XP, z, 14, 2676, 2684, 6), 'bearing 6001')
    c.hold(p, e, 'slides in its bore when the screw gets warm')
    c.hold(s, p, 'between its shoulder and a ring')
    q = c.buy('Y end ring', g, rod('y', XP, z, 8, 2684, 2685, 6), 'retaining ring 12')
    c.hold(q, s, 'snaps into its groove')
    # table
    t = c.add('Table plate', m, box(XP - 250, XP + 250, YT - 110, YT + 110, 180, 205), 'mill', AL)
    for i, x in enumerate((XP - RAIL, XP + RAIL)):
        for y in (YT - 66, YT + 66):
            q = block(c, 'Y block', m, x, y, 180, 77.5, 44, 25.4, 'block HGH20CA', 'y', '-z', x)
            for a in (-16, 16):
                for d in (-18, 18):
                    c.screw('M5', 25, (x + a, y + d, 205), (0, 0, -1), [t, q], sink=6)
            c.hold(q, 'Y rail 2' if i else 'Y rail', 'runs on it')
    ny = YT + 45  # the housing stands behind the bridge of the arm, so that a key reaches its screws
    h = c.add(
        'Y nut housing',
        m,
        box(XP - 26, XP + 26, ny + 14, ny + 40, 124, 180),
        'mill',
        AL,
        cut=[rod('y', XP, z, 14.2, ny - 1, ny + 41)],
    )
    for a in (-20, 20):
        for d in (19.5, 34):
            c.screw('M5', 35, (XP + a, ny + d, 205), (0, 0, -1), [t, h], sink=5)
    n = c.buy(
        'Y nut', m, [rod('y', XP, z, 14, ny, ny + 40, 8.2), rod('y', XP, z, 23.5, ny + 40, ny + 50, 8.2)], 'nut 1610'
    )
    for a in (-19, 19):
        c.screw('M5', 25, (XP + a, ny + 50, z), (0, -1, 0), [n, h], sink=5)
    c.hold(n, s, 'runs on it')
    CZ = 251.2  # clamp shafts
    # walls that guide and hold the pallet at its two short sides
    for s_ in (-1, 1):
        f = lambda a, b_, y0, y1, z0, z1: box(XP + s_ * a, XP + s_ * b_, YT + y0, YT + y1, z0, z1)
        w = c.add('Table wall', m, [f(250, 266, -110, 110, 180, 308), f(236, 250, -110, 110, TOP - 16, TOP), f(236, 250, -110, 110, 300.3, 308)], 'mill', ST,
                  note='strip and lip are hard steel strips, ground')  # fmt: skip
        for d in (-78, -28, 28, 74):
            c.screw('M6', 30, (XP + s_ * 266, YT + d, 192.5), (-s_, 0, 0), [w, t], sink=6)
        # clamp: a shaft with two cams lifts a bar against the pallet
        sh = c.add('Clamp shaft', m, rod('y', XP + s_ * 218, CZ, 10, YT - 104, YT + 105), 'turn', 'C45')
        for y0 in (-104, 89):  # beside the screws of the rail blocks
            k = c.add('Clamp bearing block', m, f(203, 233, y0, y0 + 16, 205, 265), 'mill', AL, cut=[rod('y', XP + s_ * 218, CZ, 10.05, YT + y0 - 1, YT + y0 + 17)])  # fmt: skip
            for u in (208, 228):
                c.screw('M4', 30, (XP + s_ * u, YT + y0 + 8, 180), (0, 0, 1), [t, k], sink=5)
            c.hold(sh, k, 'runs in it')
        bar = c.add('Clamp bar', 'Clamp', f(209, 228, -86, 82, 264.2, TOP - 0.5), 'mill', ST)
        for d in (-87, 73):
            q = c.add(
                'Clamp cam',
                m,
                rod('y', XP + s_ * 218, CZ, 10.8, YT + d, YT + d + 10, 10),
                'turn',
                'C45',
                note='radius 12.3, 1.5 mm out of the middle. Drawn is what stands above the shaft at every angle',
            )
            c.hold(q, sh, 'one pin 3 x 20 through both')
            for n in (q, sh):
                c.names[n]['cut'].append(rod('x', YT + d + 5, CZ, 1.5, XP + s_ * 218 - 11, XP + s_ * 218 + 11))
            i = c.buy(
                'Cam pin', m, rod('x', YT + d + 5, CZ, 1.5, XP + s_ * 218 - 10, XP + s_ * 218 + 10), 'dowel pin 3x20'
            )
            c.hold(i, sh, 'pressed in')
        c.names[bar]['note'] = 'the cams lift it, its own weight lets it down'
        for d in (-74, 68):  # its slots are open below, so that it goes on from above
            i = c.buy(
                'Clamp pin', m, rod('x', YT + d, 273, 2.5, *sorted((XP + s_ * 222, XP + s_ * 246))), 'dowel pin 5x24'
            )
            c.names[w]['cut'].append(rod('x', YT + d, 273, 2.5, *sorted((XP + s_ * 235, XP + s_ * 246.5))))
            c.names[bar]['cut'].append(f(221.4, 229, d - 2.6, d + 2.6, 263, 278.5))
            c.hold(i, w, 'pressed in')
            c.hold(bar, i, 'slides up and down on two pins 5 x 24 in its slots')
        g1 = c.buy('Clamp worm wheel', m, rod('y', XP + s_ * 218, CZ, 16, YT - 60, YT - 50, 10), 'worm set 30:1')
        c.names[bar]['cut'].append(f(200, 240, -62, -48, 259, 270))
        c.hold(g1, sh, 'key 5 x 5 x 10 DIN 6885 and retaining compound')
        mo = c.motor('Clamp motor', m, 'M42', 'x', (YT - 55, 230.2), XP + s_ * 191.2, s_)
        k = c.add(
            'Clamp motor plate',
            m,
            [f(191.2, 199.2, -86, -24, 205, 252)],
            'mill',
            AL,
            cut=[rod('x', YT - 55, 230.2, 11.2, XP + s_ * 190, XP + s_ * 201)],
        )
        for d in (-15.5, 15.5):
            for u in (-15.5, 15.5):
                c.screw('M3', 12, (XP + s_ * 199.2, YT - 55 + d, 230.2 + u), (-s_, 0, 0), [k, mo], sink=0)
        for d in (-62, -29):  # beside the screws of the rail block and of the motor
            c.screw('M4', 30, (XP + s_ * 195.2, YT + d, 180), (0, 0, 1), [t, k], sink=5)
        wo = c.buy('Clamp worm', m, rod('x', YT - 55, 230.2, 6, XP + s_ * 204, XP + s_ * 232, 2.5), 'worm of the set')
        c.hold(wo, mo, 'pinned on the shaft')
    # arm that moves a pallet between table and store. Its pin runs in a groove across the pallet
    px, py = XP, YT + 17
    wheel = c.buy('Arm worm wheel', m, rod('z', px, py, 22, 218, 230, 8), 'worm set 40:1')
    sh = c.add('Arm shaft', m, rod('z', px, py, 8, 186, 276), 'turn', 'C45')
    c.names[t]['cut'] += [rod('z', px, py, 11, 187, 206), rod('z', px, py, 9, 184, 188)]  # the bearing stands on a step
    lb = c.buy('Arm lower bearing', m, rod('z', px, py, 11, 187, 199, 8), 'needle bearing HK1612')
    c.hold(lb, t, 'pressed in with retaining compound')
    c.hold(sh, lb, 'runs in it')
    c.hold(wheel, sh, 'key 5 x 5 x 12 DIN 6885 and retaining compound')
    br = c.add('Arm bridge', m, [box(px - 34, px + 34, py - 62, py + 40, 246, 260), box(px - 34, px + 34, py + 26, py + 40, 205, 246), box(px - 34, px + 34, py - 62, py - 50, 205, 246)],
               'mill', AL, cut=[rod('z', px, py, 9.5, 245, 261), rod('z', px, py, 11, 247, 261)])  # fmt: skip
    for a in (-26, 26):
        for d in (33, -56):
            c.screw('M5', 40, (px + a, py + d, 180), (0, 0, 1), [t, br], sink=0)
    ub = c.buy('Arm upper bearing', m, rod('z', px, py, 11, 248, 260, 8), 'needle bearing HK1612')
    c.hold(ub, br, 'pressed in with retaining compound')
    for a, e in (
        (205, 218),
        (230, 246),
    ):  # the needles let the shaft slide, these two hold the worm wheel at its height
        c.sleeve(
            'Arm thrust ring',
            m,
            'z',
            (px, py),
            8.1,
            13.5,
            a,
            e,
            sh,
            'pushed on it, 0.1 mm of play between table and bridge',
            'POM-C',
        )
    mo = c.motor('Arm motor', m, 'M42', 'x', (py - 29.2, 226.7), px - 40.8, 1)
    k = c.add(
        'Arm motor plate',
        m,
        [
            box(px - 40.8, px - 34, py - 52, py - 6, 205, 249),
            box(px - 48, px - 34, py - 62, py - 51, 205, 216),
            box(px - 48, px - 34, py - 7, py + 5, 205, 216),
        ],
        'mill',
        AL,
        cut=[rod('x', py - 29.2, 226.7, 11.2, px - 42, px - 33)],
    )
    for d in (-15.5, 15.5):
        for u in (-15.5, 15.5):
            c.screw('M3', 10, (px - 34, py - 29.2 + d, 226.7 + u), (-1, 0, 0), [k, mo], sink=0)
    for d in (-56.5, -1):  # beside the motor
        c.screw('M4', 30, (px - 41, py + d, 180), (0, 0, 1), [t, k], sink=5)
    # it stands 8 mm out of the middle, so that 15 mm of the shaft are in it
    wo = c.buy('Arm worm', m, rod('x', py - 29.2, 226.7, 6.5, px - 32, px + 12, 2.5), 'worm of the set')
    c.hold(wo, mo, 'pinned on the shaft')
    arm = c.add('Arm', 'Arm', [box(px - 13, px + 13, py - 133, py + 19, 264, 274), rod('z', px, py - SWING, 5, 274, TOP + 5)], 'mill', ST,
                cut=[rod('z', px, py, 8, 263, 275), box(px - 0.75, px + 0.75, py + 6, py + 20, 263, 275)], note='the pin is pressed in and hard')  # fmt: skip
    c.screw('M4', 20, (px + 13, py + 13.5, 269), (-1, 0, 0), [arm], sink=4)
    c.hold(arm, sh, 'key 5 x 5 x 10 DIN 6885, clamped across its slit')
    c.axis(
        'Arm',
        'Arm',
        m,
        'turn',
        (0, 0, 1),
        (px, py, 0),
        0,
        180,
        0,
        'M42',
        9.0,
        'pulls the pallet in and out',
        eff=0.35,
        speed=70,
        accel=140,
    )
    c.axis(
        'Clamp',
        'Clamp',
        m,
        'slide',
        (0, 0, 1),
        (0, 0, 0),
        -2.2,
        0.8,
        -2.2,
        'none',
        0.2,
        'both bars press the pallet up against the lips. A motor M42 and a worm on each side',
        speed=2,
        accel=20,
    )
    c.axis(
        'Pallet',
        'Pallet',
        m,
        'slide',
        (0, 1, 0),
        (0, 0, 0),
        0,
        250,
        0,
        'none',
        1.0,
        'not a drive: the way of a pallet that the arm pulls',
        speed=200,
        accel=1000,
    )
    # length and wear of the cutters. It stands on the bed, between tool disc and table
    x = XP + SETTER
    q = c.add(
        'Setter post',
        g,
        [box(x - 7, x + 4, YS - 9, YS + 9, 150, 292), box(x - 40, x + 4, YS - 9, YS + 9, 150, 160)],
        'mill',
        AL,
    )
    c.screw('M5', 20, (x - 30, YS, 160), (0, 0, -1), [q, bed], sink=0)
    k = c.buy(
        'Tool setter', g, [box(x - 7, x + 4, YS - 9, YS + 9, 292, 304), rod('z', x, YS, 3.5, 304, 310)], 'tool setter'
    )
    c.screw('M3', 20, (x - 4, YS - 6, 304), (0, 0, -1), [k, q], sink=2)
    c.screw('M3', 20, (x - 4, YS + 6, 304), (0, 0, -1), [k, q], sink=2)
    c.axis(
        'Y', m, g, 'slide', (0, 1, 0), (0, 0, 0), 2266 - YT, SWAP - YT, 0, 'M57', 10.0, 'table', speed=200, accel=2000
    )


def magazine(c):
    """Disc with sixteen tools beside the beam. The spindle fetches them itself."""
    x, y = DISC
    e = LEFT - 12
    arm = c.add('Disc arm', 'base', [box(x - 37, x + 24, y - 40, 2485, 600, 615), box(x - 37, e, 2485, 2690, 600, 615), box(e - 12, e, 2604, 2690, 500, 600)], 'mill', AL,
                cut=[rod('z', x, y, 18, 599, 616)])  # fmt: skip
    for d in (2620, 2672):
        for z in (516, 580):
            c.screw('M5', 20, (e - 12, d, z), (1, 0, 0), [arm, 'Beam'], sink=0)
    gear = c.buy(
        'Disc gearbox',
        'base',
        [box(x - 21, x + 21, y - 21, y + 21, 615, 660), rod('z', x, y, 4, 586, 615)],
        'planetary gearbox 10:1',
    )
    for a in (-15.5, 15.5):
        for d in (-15.5, 15.5):
            c.screw('M4', 20, (x + a * 0.99, y + d * 0.99, 600), (0, 0, 1), [arm, gear], sink=0)
    mo = c.motor('Disc motor', 'base', 'M42', 'z', (x, y), 660, -1, shaft=0)
    c.hold(mo, gear, 'four M3 of the set')
    hub = c.add('Disc hub', 'Disc', rod('z', x, y, 17, 486, 598, 4), 'turn', AL)
    c.hold(hub, gear, 'on its shaft of 8 mm, bore H7/h6, two set screws press on it')
    for s in (-1, 1):
        q = c.buy('Hub set screw', 'Disc', rod('x', y, 592, 2.5, *sorted((x + 4 * s, x + 16 * s))), 'set screw M5x12')
        c.names[hub]['cut'].append(rod('x', y, 592, 2.5, *sorted((x + 3 * s, x + 18 * s))))
        c.hold(q, hub, 'thread M5, a drop of thread lock of low strength')
    d = c.add('Tool disc', 'Disc', rod('z', x, y, 124, 474, 486), 'mill', AL, note='one piece')
    for a in (-9, 9):
        for b in (-9, 9):
            c.screw('M5', 25, (x + a, y + b, 474), (0, 0, 1), [d, hub], sink=3)
    for i in range(POCKETS):
        w = 2 * math.pi * i / POCKETS
        px, py = x + RING * math.cos(w), y + RING * math.sin(w)
        ex, ey = math.cos(w), math.sin(w)
        f = c.buy('Tool clip', 'Disc', clip.in_cell(px, py, w, 480), 'tool clip ISO 20', note='our own, drawn in clip/. It opens to the outside')  # fmt: skip
        c.names[d]['cut'].append(rod('z', px, py, 20.05, 473, 487))
        # The two screws lean against the axes of the disc, so they are drawn as a part. A key comes from outside through the open fork
        ends = lambda t, b: (x + t * ex - b * ey, y + t * ey + b * ex, 480)  # noqa: B023, E731
        shapes, u = [], RING - clip.V['head_seat']  # low heads, sunk in the plastic, so that the tool passes them
        for b in (-5, 5):
            shapes += [('rod', *ends(u - 16, b), *ends(u, b), 1.5, 0), ('rod', *ends(u, b), *ends(u + 1.6, b), 2.85, 0)]
            c.names[d]['cut'].append(('rod', *ends(u - 17, b), *ends(RING - 18, b), 1.5, 0))
            c.names[f]['cut'].append(('rod', *ends(RING - 21, b), *ends(u, b), 1.7, 0))
            c.names[f]['cut'].append(('rod', *ends(u - 0.05, b), *ends(RING, b), 2.9, 0))
        q = c.buy('Clip screws', 'Disc', shapes, 'screw M3x16', kg=0.002, note='2 pieces, button head ISO 7380')
        c.names[q]['pieces'] = 2
        c.hold(f, d, 'in its round pocket, two button heads clamp it there')
        c.hold(q, f, 'their heads clamp it')
        c.hold(q, d, 'thread M3, a drop of thread lock of low strength')
    c.axis(
        'Disc', 'Disc', 'base', 'turn', (0, 0, 1), (x, y, 0), 0, 360, 0, 'M42', 36.0, 'tool disc', speed=180, accel=360
    )


def store(c, bed, beam):
    """Lift with three pallets at the hatch."""
    g, m = 'base', 'Lift'
    y0, y1 = STORE - 118, STORE + 118
    sides = []
    for s in (-1, 1):
        f = lambda a, b, u0, u1, z0, z1: box(XP + s * a, XP + s * b, u0, u1, z0, z1)
        po = c.add(
            'Store post',
            g,
            f(292, 342, 2707, 2757, 10, 700),
            'bar',
            ST,
            cut=[f(296, 338, 2711, 2753, 9, 701)],
            note='tube 50 x 50 x 4',
        )
        sp = c.add('Post spacer', g, f(294, 340, FACE + 150, 2707, 560, 670), 'sheet', ST)
        for z in (572, 600):  # below the rib of the motor bracket
            c.screw('M5', 70, (XP + s * 317, 2757, z), (0, -1, 0), [po, sp, beam], sink=0)
        foot = c.add('Post foot', g, f(280, 346, 2700, 2790, 0, 10), 'mill', ST)
        c.through(foot, 'M8', 'z', [(XP + s * u, 2775) for u in (296, 332)], -1, 11)
        c.hold(po, foot, 'welded')
        c.hold(foot, 'floor', 'two anchors M8')
        r = c.buy('Store rail', g, f(277, 292, 2724.5, 2739.5, 40, 690), 'rail HGR15', kg=0.94)
        for k in range(11):
            c.screw('M4', 16, (XP + s * 277, 2732, 60 + 60 * k), (s, 0, 0), [r, po], sink=5.3)
        side = c.add('Store side', m, f(252, 264, y0, y1, 11, 430), 'mill', AL)
        for z in (70, 360):
            b = block(
                c,
                'Store block',
                m,
                XP + s * 264,
                2732,
                z,
                61.4,
                34,
                23.7,
                'block HGH15CA',
                'z',
                '+x' if s > 0 else '-x',
                s,
            )
            for a in (-13, 13):
                for d in (-13, 13):
                    c.screw('M4', 12, (XP + s * 252, 2732 + a, z + d), (s, 0, 0), [side, b], sink=4)
            c.hold(b, r, 'runs on it')
        for k in range(3):
            top = TOP - PITCH * k
            q = c.add(
                'Shelf ledge',
                m,
                f(236, 252, y0, y1, top - 10, top),
                'bar',
                ST,
                note='flat bar 16 x 10, the inner edge rounded',
            )
            for d in (-90, 0, 90):
                c.screw('M4', 20, (XP + s * 264, STORE + d, top - 5), (-s, 0, 0), [side, q], sink=0.5)
        # screw and motor
        yy = 2790.0
        nb = c.add(
            'Lift nut bracket',
            m,
            f(264, 304, yy - 21, yy + 21, 200, 216),
            'mill',
            AL,
            cut=[rod('z', XP + s * 286, yy, 11.2, 199, 217)],
        )
        for d in (-15.5, 15.5):
            c.screw('M5', 20, (XP + s * 252, yy + d, 208), (s, 0, 0), [side, nb], sink=5)
        n = c.buy(
            'Lift nut',
            m,
            [rod('z', XP + s * 286, yy, 11, 176, 216, 6.2), f(271, 301, yy - 21, yy + 21, 216, 224)],
            'nut 1204',
            cut=[rod('z', XP + s * 286, yy, 6.2, 175, 225)],
        )
        for d in (-16, 16):
            c.screw('M4', 16, (XP + s * 286, yy + d, 224), (0, 0, -1), [n, nb], sink=0)
        mb = c.add(
            'Lift motor bracket',
            g,
            [f(268, 342, 2757, 2829, 651, 670)],
            'mill',
            AL,
            cut=[rod('z', XP + s * 286, yy, 13, 654, 671), rod('z', XP + s * 286, yy, 11, 650, 655)],
            note='the store hangs on the step below the bearing',
        )
        po_ = c.add('Lift bracket rib', g, f(302, 338, 2757, 2790, 610, 651), 'mill', ST)
        c.hold(po_, po, 'welded')
        c.screw('M5', 30, (XP + s * 317, 2770, 670), (0, 0, -1), [mb, po_], sink=0)
        c.screw('M5', 30, (XP + s * 332, 2782, 670), (0, 0, -1), [mb, po_], sink=0)
        sw = c.buy('Lift screw', g, [rod('z', XP + s * 286, yy, 6, 24, 654), rod('z', XP + s * 286, yy, 5, 654, 674), rod('z', XP + s * 286, yy, 4, 674, 683.5)], 'ball screw 1204', kg=0.55, note=kit.ENDS)  # fmt: skip
        p = c.buy('Lift bearing', g, rod('z', XP + s * 286, yy, 13, 654, 670, 5), 'bearing 7000 pair')
        c.hold(p, mb, 'pressed in')
        c.hold(sw, p, 'between its shoulder and the nut')
        q = c.buy('Lift nut ring', g, rod('z', XP + s * 286, yy, 9, 670, 674, 5), 'shaft nut M10 x 0.75')
        c.hold(q, sw, NUT + '6 Nm')
        c.hold(n, sw, 'runs on it')
        # feet outside of the walls, and holes through the floor in line with the screws of the motor: for the key
        holes = [rod('z', XP + s * 286 + a, yy + d, 2.25, 669, 675) for a in (-15.5, 15.5) for d in (-15.5, 15.5)]
        lan = c.add('Lift motor stand', g, [f(266, 306, yy - 29, yy + 38, 670, 674), f(306, 320, yy, yy + 38, 670, 674), f(266, 306, yy - 29, yy - 24, 674, 702.5), f(266, 306, yy + 24, yy + 29, 674, 702.5), f(266, 306, yy - 29, yy + 29, 702.5, 708.5)],
                    'mill', AL, cut=[rod('z', XP + s * 286, yy, 11.2, 669, 711), *holes])  # fmt: skip
        for a, d in ((274, 33.5), (298, 33.5), (313, 12)):
            c.screw('M4', 12, (XP + s * a, yy + d, 674), (0, 0, -1), [lan, mb], sink=0)
        mo = c.motor('Lift motor', g, 'M42B', 'z', (XP + s * 286, yy), 708.5, -1)
        for a in (-15.5, 15.5):
            for d in (-15.5, 15.5):
                c.screw('M3', 10, (XP + s * 286 + a, yy + d, 702.5), (0, 0, 1), [lan, mo], sink=0)
        q = c.buy('Lift coupling', g, rod('z', XP + s * 286, yy, 8, 676, 694, 4.05), 'coupling small')
        c.hold(q, mo, 'clamped')
        sides.append(side)
    yoke = c.add(
        'Store yoke',
        m,
        box(XP - 264, XP + 264, STORE + 80, STORE + 118, 430, 442),
        'bar',
        ST,
        note='flat bar 40 x 12, keeps both sides square',
    )
    for s in (-1, 1):
        for d in (90, 108):
            c.screw('M5', 25, (XP + s * 258, STORE + d, 442), (0, 0, -1), [yoke, sides[0 if s < 0 else 1]], sink=1)
    c.axis(
        'Out',
        'Out',
        m,
        'slide',
        (0, 1, 0),
        (0, 0, 0),
        0,
        260,
        0,
        'none',
        1.0,
        'not a drive: a person pulls a pallet out through the hatch',
        speed=300,
        accel=1000,
    )
    c.axis(
        'Lift',
        m,
        g,
        'slide',
        (0, 0, 1),
        (0, 0, 0),
        0,
        268,
        0,
        'M42B',
        4.0,
        'store of the pallets, a motor on each side',
        brake=True,
        speed=50,
        accel=300,
    )


def cooler(c, g, tray):
    """Water for the spindle: tank, pump, radiator and fan. Fan and pump have own motors."""
    tank = c.add('Water tank', g, box(4922, 5042, 2404, 2554, 14, 62), 'print', 'PETG', cut=[box(4924, 5040, 2406, 2552, 26, 48), box(4924, 5040, 2406, 2490, 47.9, 60), box(4998, 5040, 2489.9, 2552, 47.9, 60)],
                 note='0.5 litres of water with inhibitor. The thick floor and the block above take brass inserts')  # fmt: skip
    c.hold(tank, tray, 'stands on it')
    rad = c.buy(
        'Radiator',
        g,
        box(4922, 5042, 2404, 2432, 62, 190),
        'radiator 120 mm',
        note='holes for the screws of a fan of 120 mm on both sides: a square of 105 mm',
    )

    def insert(at, way):
        """Brass insert M4, melted into the plastic. at: the middle of its outer end."""
        to = [a + 8 * b for a, b in zip(at, way)]
        q = c.buy('Tank insert', g, ('rod', *map(min, at, to), *map(max, at, to), 2.8, 0), 'brass insert M4')
        c.names[tank]['cut'].append(('rod', *map(min, at, to), *map(max, at, to), 2.8, 0))
        c.hold(q, tank, 'melted into its hole of 5.6 mm')
        return q

    for x in (4945, 5019):
        for y in (2428, 2535):
            c.screw('M4', 10, (x, y, 10), (0, 0, 1), [tray, insert((x, y, 14), (0, 0, 1))])
    for x in (4929.5, 5034.5):
        q = c.add('Radiator bracket', g, box(x - 7.5, x + 7.5, 2402, 2404, 14.5, 80), 'sheet', ST)
        c.screw('M4', 8, (x, 2402, 20), (0, 1, 0), [q, insert((x, 2404, 20), (0, 1, 0))])
        c.screw('M3', 8, (x, 2402, 73.5), (0, 1, 0), [q, rad])
    c.motor('Radiator fan', g, 'M36', 'y', (4982, 126), 2458, -1, item='M36F')
    c.shroud(g, rad, 'Radiator fan', 4982, 2432, 126, [(a, b) for a in (-52.5, 52.5) for b in (-52.5, 52.5)])
    # the motor stands out over the back of the tank, so that nothing drips on it. The water is at most 100 mm below the pump
    p, at = c.pump('Water pump', g, (4946, 2551, 87), '+y', '+z', note='1.4 litres a minute at 1,400 rpm. The first 300 mm of hose behind it have to be the soft one of silicone 6 x 9')
    q = c.add('Pump plate', g, box(4924, 4994, 2500, 2553, 62, 64), 'sheet', ST, cut=box(4941, 4951, 2527.8, 2554, 61, 65), note='water of a torn diaphragm runs out through the opening at the back')
    c.pump_screws(p, at, q, 12, 2)
    for x, y in ((4930.5, 2525.5), (4930.5, 2545.5), (4961.5, 2525.5), (4961.5, 2545.5)):
        c.names[tank]['cut'].append(rod('z', x, y, 4.5, 57, 63))  # room for the heads
    for x, y in ((4934, 2507), (4984, 2507), (4984, 2546)):
        c.screw('M4', 8, (x, y, 64), (0, 0, -1), [q, insert((x, y, 62), (0, 0, -1))])
    x, y, z = at.point(40.9, -2, -85.5)
    h = c.buy('Suction hose', g, [rod('y', x, z, 4.5, y, y + 30), rod('z', x, y, 4.5, 30, z)], 'silicone hose 6 x 9', note='100 mm at most, with a sieve of 0.5 mm at its lower end')
    c.names[tank]['cut'].append(rod('z', x, y, 4.75, 59, 63))
    c.hold(h, p, 'pushed on its hose tail')


def suction(c, g, rack):
    """Fan over the chip bin. The air rises at the back, goes through the filter to the front and leaves through the hatch side.
    Filter, wheel and motor stand in one line along y."""
    x0, x1, y0, y1, z0, z1, xm, zm = 4920, 5154, 2706, 2940, 566, 746, 5037, 656
    case = c.add('Suction case', g, box(x0, x1, y0, y1, z0, z1), 'sheet', ST,
                 cut=[box(x0 + 1.5, x1 - 1.5, y0 + 1.5, y1 + 1, z0 + 1.5, z1 - 1.5), box(x0 + 5, x1 - 5, 2912, 2937, z0 - 1, z0 + 2), box(4977, 5097, 2816, 2856, z1 - 2, z1 + 1),
                      *(rod('z', xm + 14 * i, 2745 + 14 * j, 5, z1 - 2, z1 + 1) for i in range(-3, 4) for j in range(-1, 3))])  # fmt: skip
    # Everything inside is mounted on the bench through the open back. Then the whole unit is screwed to the rack from the side of the bed
    for x in (x0 + 16, x1 - 16):
        for z in (z0 + 16, z1 - 16):
            q = c.buy('Suction nut', g, rod('y', x, z, 3.5, y0, y0 + 13), 'rivet nut M5')
            c.names[case]['cut'].append(rod('y', x, z, 3.5, y0 - 1, y0 + 2))
            c.hold(q, case, 'squeezed into its hole of 7 mm')
            c.screw('M5', 16, (x, 2700, z), (0, 1, 0), [rack, q])
    q = c.add('Suction lid', g, [box(x0, x1, y1, y1 + 1.5, z0, z1), box(x0 + 1.5, x0 + 3, y1 - 12, y1, z0 + 20, z1 - 20), box(x1 - 3, x1 - 1.5, y1 - 12, y1, z0 + 20, z1 - 20)], 'sheet', ST, note='comes off without a tool for the filter')  # fmt: skip
    c.hold(q, case, 'snaps into it with its two folded sides, felt between')
    f = c.buy('Chip bin felt', g, box(x0 + 1, x1 - 1, 2870, y1, 563, z0), 'felt strip', cut=box(x0 + 5, x1 - 5, 2912, 2937, 562, z0 + 1), note='seals the lid of the bin')  # fmt: skip
    c.hold(f, case, 'glued')
    f = c.buy(
        'Suction filter',
        g,
        box(x0 + 2, x1 - 2, 2875, 2910, z0 + 2, z1 - 2),
        'filter panel',
        note='with a wire mesh against sparks in front',
    )
    c.hold(f, case, 'slides in from the hatch')
    s = c.add('Filter thermometer', g, rod('x', 2872.5, 716, 2, 5022, 5052), 'buy', 'PT1000 4x30', kg=0.02, note='in the warm air just behind the filter. Its price stands with the wiring')  # fmt: skip
    c.hold(s, f, 'two wire clips on the mesh')
    lip = c.add('Suction inlet', g, [box(x0 + 1.5, x1 - 1.5, 2857, 2860, z0 + 2, z1 - 2), rod('y', xm, zm, 39.5, 2846, 2857), box(x0 + 1.5, x0 + 4.5, 2860, 2870, z0 + 2, z1 - 2), box(x1 - 4.5, x1 - 1.5, 2860, 2870, z0 + 2, z1 - 2)], 'print', 'PETG', cut=rod('y', xm, zm, 36.5, 2845, 2861))  # fmt: skip
    for x, s in ((x0, 1), (x1, -1)):
        c.rivets('Rivets inlet', g, case, lip, 'x', [(2865, z) for z in (z0 + 30, zm, z1 - 30)], x, s, 4.5)
    plate = c.add('Suction motor plate', g, box(x0 + 1.5, x1 - 1.5, 2805, 2813, z0 + 2, z1 - 2), 'mill', AL, cut=rod('y', xm, zm, 12, 2804, 2814), note='the air of the wheel sweeps it and cools motor and drive')  # fmt: skip
    for x, s in ((x0, 1), (x1, -1)):
        for z in (z0 + 30, z1 - 30):
            c.screw('M4', 10, (x, 2809, z), (s, 0, 0), [case, plate])
    m = c.motor('Suction motor', g, 'M60F', 'y', (xm, zm), 2805, 1, shaft=27, note='A thread M5, 16 deep, in its end for the washer of the wheel')
    for a in (-15.6, 15.6):
        for b in (-15.6, 15.6):
            c.screw('M4', 10, (xm + a, 2813, zm + b), (0, -1, 0), [plate, m], sink=2.5)
    w = c.add('Suction wheel', g, [rod('y', xm, zm, 59, 2816, 2820), rod('y', xm, zm, 12, 2820, 2832), rod('y', xm, zm, 59, 2845, 2848, 41), rod('y', xm, zm, 44, 2848, 2855, 41),
              *(rod('y', xm + 50 * math.cos(k * math.pi / 3.5), zm + 50 * math.sin(k * math.pi / 3.5), 4, 2820, 2845) for k in range(7))], 'mill', AL,
              cut=rod('y', xm, zm, 7.02, 2815, 2835), kg=0.24, note='turns. Seven blades, drawn as rods. Milled like the wheel of design/Extractor, balanced to G6.3')  # fmt: skip
    c.hold(w, m, 'glued with retaining compound on the shaft, bore 14 H7/h6')
    q = c.add('Suction washer', g, rod('y', xm, zm, 11, 2832, 2834), 'turn', ST)
    c.screw('M5', 16, (xm, 2834, zm), (0, -1, 0), [q, m])
    d = c.buy('Suction drive', g, box(x0 + 8, x0 + 58, 2789, 2805, 600, 666), 'drive 48 V 40 A')
    c.hold(d, plate, 'four M3 into the plate, heat paste between')
    o = c.add('Suction outlet', g, [box(4975, 5099, 2814, 2949, z1, 788), box(4962, 4975, 2794, 2940, z1, z1 + 1.5), box(5099, 5112, 2794, 2940, z1, z1 + 1.5), box(4975, 5099, 2794, 2814, z1, z1 + 1.5)], 'sheet', ST, cut=[box(4976.5, 5097.5, 2815.5, 2950, z1 - 1, 786.5)], note='leads the air out of the cell at its back')  # fmt: skip
    c.rivets(
        'Rivets outlet',
        g,
        o,
        case,
        'z',
        [(4990, 2799), (5084, 2799), *((x, y) for x in (4968, 5106) for y in (2825, 2845, 2925))],
        z1 + 1.5,
        -1,
        3,
    )


def bin_lid(c, g, b):
    """The bin is never open. Its lid lies loose on it: it smothers a fire of chips, and a flash of dust lifts it. The slot for the
    air has a slide, and the strap of that slide is the only thing to pull at. So it shuts the slot before the bin moves.
    """
    x0, x1, y1, z = 4920, 5154, 2940, 560
    lid = c.add('Chip bin lid', g, [box(x0, x1, 2707, y1, z, z + 1.5), box(x0 + 2, x1 - 2, 2710, y1 - 2, z - 15, z)], 'sheet', ST,
                cut=[box(x0 + 3.5, x1 - 3.5, 2711.5, y1 - 3.5, z - 16, z), box(x0 + 5, x1 - 5, 2912, y1 - 3.5, z - 1, z + 2)], note='make two, one for each bin')  # fmt: skip
    c.hold(lid, b, 'lies in it with its edge')
    q = c.add('Chip bin guide', g, box(x0, x1, 2870, y1 + 3, z + 1.5, z + 3), 'sheet', ST, cut=[box(x0 + 3, x1 - 3, 2876, y1 - 0.8, z + 1, z + 4), box(x0 + 8, x1 - 8, y1 - 1, y1 + 4, z + 1, z + 4)], note='its two teeth at the back stop the slide. Make two')  # fmt: skip
    c.hold(q, lid, 'spot welded')
    s = c.add('Chip bin slide', g, [box(x0 + 3.5, x1 - 3.5, 2877, 2910, z + 1.5, z + 3), box(x0 + 9, x0 + 21, 2910, y1 + 5.5, z + 1.5, z + 3), box(x1 - 21, x1 - 9, 2910, y1 + 5.5, z + 1.5, z + 3), box(x0 + 9, x1 - 9, y1 + 5.5, y1 + 7, z - 35, z + 3)], 'sheet', ST, note='drawn open. A pull of 29 mm shuts the lid. Make two')  # fmt: skip
    c.hold(s, q, 'slides in it, under the felt')
    v = c.buy('Chip bin strap', g, box(5022, 5052, y1 + 7, y1 + 9, z - 90, z - 5), 'strap loop')
    c.rivets('Rivets strap', g, s, v, 'y', [(5030, z - 20), (5044, z - 20)], y1 + 5.5, 1, 3.5)


def supply(c, bed):
    """Air, water, chips, current and the housing."""
    g = 'base'
    tray = c.add('Supply tray', g, box(4918, 5166, 2150, 2560, 10, 14), 'sheet', ST)
    c.hold(tray, 'floor', 'on four rubber feet')
    # the pump of the motor cell feeds this cell too. The check valve keeps the air here when that cell takes much at once
    i = c.buy('Air inlet', g, box(4930, 5040, 2158, 2208, 24, 104), 'air inlet set', note='ball valve to lock, check valve, pressure regulator')  # fmt: skip
    k = c.add('Air inlet foot', g, box(4928, 5042, 2156, 2210, 14, 24), 'mill', AL)
    for x in (4945, 5025):
        c.screw('M5', 12, (x, 2183, 10), (0, 0, 1), [tray, k])
    c.hold(i, k, 'two M5 into its foot')
    h = c.buy('Air hose', g, rod('x', 2165, 64, 4, 4790, 4930), 'air hose 10 m', note='from the tank of the motor cell, with the cables over the frame')  # fmt: skip
    c.hold(h, i, 'plugged in')
    # a stop shuts it and lets the air out behind it. It stands between inlet and valves
    k = c.add('Air vent foot', g, box(5056, 5086, 2185, 2265, 14, 40), 'mill', AL)
    for y in (2197, 2253):
        c.screw('M5', 16, (5071, y, 10), (0, 0, 1), [tray, k])
    e = c.add('Air vent', g, box(5060, 5082, 2170, 2290, 40, 102), 'buy', 'valve 3/2 G1/4 24 V', kg=0.3, note='its price stands with the wiring. Its size of 22 x 120 x 62 mm is an assumption, the drawing of the maker has not been seen')  # fmt: skip
    c.hold(e, k, 'two M4 through its body into the foot')
    cooler(c, g, tray)
    v = c.buy('Air valves', g, box(5110, 5160, 2160, 2400, 60, 200), 'valve set')
    # one switch looks at two valves: the shuttle lets through whichever of the two has air
    w = c.buy('Blow air shuttle', g, box(5124, 5146, 2230, 2275, 200, 222), 'shuttle valve 6 mm', note='in the hoses 6 x 4 of cone air and seal air, behind their valves and before the throttles. Its size is an assumption')  # fmt: skip
    c.hold(w, v, 'two M3 through its body into a strip on the valves')
    s = c.add('Blow air switch', g, box(5121.5, 5148.5, 2186, 2213, 200, 265), 'buy', 'pressure switch G1/4', kg=0.1, note='at the way out of the shuttle, set to 2 bar. Its price stands with the wiring. Its size is an assumption')  # fmt: skip
    c.hold(s, v, 'in a block G1/4 that is screwed to the strip on the valves')
    o = c.buy('Oil mist unit', g, box(5050, 5160, 2410, 2550, 14, 174), 'oil mist unit')
    c.hold(o, tray, 'two M4 into the tray')
    xi, zi = 5037, 490  # the hose of the nozzle ends here
    b = c.add('Chip bin', g, box(4920, 5154, 2707, 2940, 40, 560), 'sheet', ST, cut=[box(4921, 5153, 2708, 2939, 41, 561), rod('y', xi, zi, 17.5, 2706, 2709)], note='28 litres, comes out through its own hatch. Make two, one for aluminium and one for steel, each with its own lid')  # fmt: skip
    # flat pieces and a weld: a fold in 6 mm is too much for the hand folder of the workshop
    rk = c.add('Chip rack', g, box(4916, 5158, 2700, 2706, 0, 750), 'sheet', ST, cut=rod('y', xi, zi, 19, 2699, 2707))
    ft = c.add('Chip rack foot', g, box(4916, 5158, 2650, 2700, 0, 6), 'sheet', ST)
    c.through(ft, 'M8', 'z', [(4945, 2675), (5129, 2675)], -1, 7)
    c.hold(ft, 'floor', 'two anchors M8')
    c.hold(rk, ft, 'welded')
    sh = c.add('Chip rack shelf', g, box(4916, 5158, 2706, 2944, 34, 40), 'sheet', ST)
    c.hold(sh, rk, 'welded')
    c.hold(b, sh, 'slides on it')
    i = c.add('Chip inlet', g, rod('y', xi, zi, 19, 2650, 2706.5, 17.5), 'turn', ST, note='tube 38 x 1.5 for the hose. The bin only touches it')  # fmt: skip
    c.hold(i, rk, 'welded')
    f = c.add('Chip bin flap', g, box(xi - 24, xi + 24, 2708, 2709, zi - 22, zi + 26), 'sheet', ST, note='falls shut when the air stops. Make two, one for each bin')  # fmt: skip
    c.hold(f, b, 'hangs on two wire rings at its upper edge, the air pushes it open')
    bin_lid(c, g, b)
    suction(c, g, rk)
    # its plate stands on the left, so it opens to the right when it is rolled out
    cab = c.cabinet('Cabinet', g, FOLDED, 1, [box(4822, 4882, 2300, 2450, 79, 82)], note='a rubber edge round the opening in its floor. All cables come up through it out of the foot, with a loop of 700 mm for rolling it out. Close its open corners with sealant, then paint it. Its tightness against dust and water is not tested')  # fmt: skip
    ft = c.add('Cabinet foot', g, box(4802, 4910, 2190, 2898, 0, 3), 'sheet', ST)
    c.through(ft, 'M8', 'z', [(x, y) for x in (4822, 4890) for y in (2215, 2873)], -1, 4)
    for x in (4802, 4907):
        q = c.add('Cabinet foot side', g, box(x, x + 3, 2190, 2898, 3, 80), 'sheet', ST)
        c.hold(q, ft, 'welded')
        c.hold(cab, q, 'rolls out to the back on two rails')
    for y in (2190, 2895):
        e = c.add('Cabinet foot end', g, box(4805, 4907, y, y + 3, 3, 80), 'sheet', ST)
        c.hold(e, q, 'welded')
    c.hold(ft, 'floor', 'four anchors M8')
    # housing: closes the cell against the line. In the back it has a hatch for pallets, one for chips and one for the cabinet
    for n, s in (
        ('front', box(4798, 5990, 2141, 2142.5, 10, 790)),
        # the tubes of the frame are up to 10 mm wider than its solid bars (src/lightparts.py). The air hose passes through the left wall
        ('left', box(4796.5, 4798, 2143, 2912, 10, 791)),
        ('right', box(5990, 5991.5, 2141, 2912, 10, 790)),
        ('roof', box(4799, 5897, 2187, 2913, 888.5, 890)),
        ('low roof', box(5899, 5990, 2143, 2912, 791, 792.5)),
    ):
        cut = rod('x', 2165, 64, 5, 4796, 4800) if n == 'left' else []
        p = c.add(f'Housing {n}', g, s, 'sheet', ST, cut=cut, note='sheet 1.5 mm with a felt edge')
    for n, s, cut in (
        (
            'back left',
            box(4798, 5350, 2950, 2953, 3, 790),
            [
                box(5178, 5223, 2949, 2954, 376, 402),  # the key of the chip hatch
                box(4918, 5162, 2949, 2954, 36, 744),
                box(4977, 5097, 2949, 2954, 748, 786),
                box(4800, 4912, 2949, 2954, 78, 782),
            ],
        ),
        ('back right', box(5862, 5898, 2950, 2953, 3, 790), []),
        ('back low', box(5350, 5862, 2950, 2953, 3, 270), []),
        ('back high', box(5350, 5862, 2950, 2953, 430, 790), []),
    ):
        # people stand behind it while the cell works, and the store of the pallets moves 7 mm behind it: no finger may get in below
        p = c.add(f'Housing {n}', g, s, 'sheet', ST, cut=cut, note='ends 3 mm over the floor, a rubber edge closes the rest' if s[3] < 10 else '')  # fmt: skip
    a = c.add(
        'Pallet hatch', 'Hatch', box(5349.5, 5864, 2954, 2960, 266, 434), 'buy', 'polycarbonate', item='hatch with lock'
    )
    for x in (XP - 170, XP + 170):  # hinge above: one leaf on a bar on the wall, the other on the hatch
        q = c.add('Hinge bar', g, box(x - 60, x + 60, 2953, 2960, 434.5, 446), 'bar', AL)
        s = c.buy('Hatch hinge', g, box(x - 60, x + 60, 2960, 2962, 434.5, 446), 'hatch hinge')
        e = c.add(
            'Hatch hinge leaf',
            'Hatch',
            box(x - 60, x + 60, 2960, 2962, 420, 433.5),
            'buy',
            ST,
            kg=0.02,
            note='the other leaf of the same hinge',
        )
        for u in (x - 45, x + 45):
            c.screw('M4', 10, (u, 2950, 440), (0, 1, 0), ['Housing back high', q])
        for u in (x - 50, x, x + 50):
            c.screw('M3', 8, (u, 2962, 440), (0, -1, 0), [s, q])
            i = c.buy('Hinge nut', 'Hatch', rod('y', u, 426.5, 3, 2950, 2954), 'lock nut M3')
            c.screw('M3', 12, (u, 2962, 426.5), (0, -1, 0), [e, a, i])
            c.hold(i, a, 'pulled against it')
        c.hold(e, s, 'turns on the wire of the hinge')
    # The store leaves no room behind the wall. So this lock lies outside below the hatch, inside the mouth of the guard
    k = Place((XP + 183.7, 2979, 195), '-x', '+y', '+z')
    arm = [box(XP - 20, XP + 20, 2960, 3025, 268, 288), box(XP - 20, XP + 20, 3017, 3025, 199, 268.1)]
    _, q = hatch_lock(c, 'Pallet lock', k, g, [box(XP + 29, XP + 183.7, 2953, 3000, 187, 195.1)], 'Housing back low', ST, None, 'Hatch', 38, ('Pallet key arm', arm, 12))  # fmt: skip
    for x in (XP - 14, XP + 14):
        c.screw('M4', 16, (x, 2954, 278), (0, 1, 0), [a, q])
    c.axis(
        'Hatch',
        'Hatch',
        g,
        'turn',
        (1, 0, 0),
        (0, 2960, 434),
        0,
        100,
        0,
        'none',
        1.0,
        'opened by a person while the lock allows it',
        speed=90,
        accel=200,
    )
    a = c.add('Chip hatch', g, box(4916, 5228, 2954, 2960, 32, 746), 'buy', 'polycarbonate', item='hatch with lock')
    # Beside its left edge the wall is 6 mm wide, too narrow for a hinge. So it turns on two pins, above and below its opening
    for z0, z1, e0, e1, p0 in ((748, 762, 716, 747, 730), (16, 30, 31, 62, 16)):
        b = c.add(
            'Pivot block',
            g,
            box(4914, 4946, 2953, 2972, z0, z1),
            'mill',
            AL,
            cut=rod('z', 4921, 2965, 2.5, z0 - 1, z1 + 1),
        )
        e = c.add(
            'Pivot ear',
            g,
            box(4914, 4946, 2960, 2972, e0, e1),
            'mill',
            AL,
            cut=rod('z', 4921, 2965, 2.55, e0 - 1, e1 + 1),
        )
        for x in (4930, 4940):
            c.screw('M4', 12, (x, 2950, (z0 + z1) / 2), (0, 1, 0), ['Housing back left', b])
            c.screw('M4', 16, (x, 2954, (e0 + e1) / 2), (0, 1, 0), [a, e])
        i = c.buy('Pivot pin', g, rod('z', 4921, 2965, 2.5, p0, p0 + 32), 'dowel pin 5x32')
        c.hold(i, b, 'pressed in')
        c.hold(e, i, 'turns on it')
    k = Place((5174, 2916.5, 572.7), '-z', '+y', '+x')
    hatch_lock(c, 'Chip lock', k, g, [box(5166, 5174.1, 2895.5, 2950, 418, 572.7)], 'Housing back left', ST, a, g, 37.5, ('Chip key bar', k.box(173.7, 193.7, 43.5, 53.5, 6.5, 46.5), 20))  # fmt: skip
    # Above its opening the wall is only 8 mm high. So two tongues behind the wall hold the door there, and two screws below
    a = c.add('Cabinet door', g, box(4799, 4913, 2953, 2955, 54, 789), 'sheet', ST)
    for x in (4836, 4876):
        q = c.add(
            'Door tongue',
            g,
            [
                box(x - 10, x + 10, 2951.5, 2953, 748, 778),
                box(x - 10, x + 10, 2947, 2951.5, 776.5, 778),
                box(x - 10, x + 10, 2947, 2948.5, 778, 788),
            ],
            'sheet',
            ST,
        )
        c.rivets('Rivets door', g, a, q, 'y', [(x, 754), (x, 767)], 2955, -1, 3.5)
        i = c.buy('Door nut', g, rod('y', x, 66, 3, 2942, 2953), 'rivet nut M4')
        c.names['Housing back left']['cut'].append(rod('y', x, 66, 3, 2949, 2954))
        c.hold(i, 'Housing back left', 'squeezed into its hole of 6 mm')
        c.screw('M4', 10, (x, 2955, 66), (0, -1, 0), [a, i])


def valve_feet(c):
    """Two blocks on the supply tray carry the valves beside the bed."""
    for y in (2185, 2375):
        q = c.add('Valve foot', 'base', box(5115, 5155, y - 12, y + 12, 14, 60), 'mill', AL)
        c.screw('M5', 16, (5135, y, 10), (0, 0, 1), ['Supply tray', q])
        c.hold('Air valves', q, 'two M4 into the block')


def housing_joints(c):
    """Holds the housing on the legs and beams of the frame, so that a broken cutter cannot push a wall away. Angles are riveted to the walls on the
    bench. Screws M5 go from inside into threads that are cut through the wall of the leg or the beam."""
    g, into = 'base', 'M5 into threads cut through the wall of the frame'
    H = 'Housing '
    # The hand folder of the workshop folds this steel up to 586 mm in one go. A longer angle is made in two pieces, with 2 mm between them
    FOLD, CUT = 580, dict(front=5385, roof=5385, right=2600, rear=440)
    RIGHT = 2250, 2550, 2650, 2850
    # name, its two legs, the wall that it is riveted to: axis, places, outer face, way in, thickness. Then its screws into the frame: axis, places, from and to
    for n, legs, wall, (ax, at, face, way, grip), (sx, pts, a, b) in (
        ('front', [box(4810, 5890, 2142.5, 2144.5, 763, 793), box(4810, 5890, 2142.5, 2172, 791, 793)], 'front',
         ('y', [(x, 773) for x in range(4830, 5871, 208)], 2141, 1, 3.5), ('z', [(x, 2160) for x in (4850, 5100, 5350, 5600, 5850)], 790, 794)),
        ('right', [box(5988, 5990, 2200, 2900, 760, 791), box(5960, 5990, 2200, 2900, 789, 791)], 'right',
         ('x', [(y, 770) for y in (2220, 2440, 2660, 2880)], 5991.5, -1, 3.5), ('z', [(5972, y) for y in RIGHT], 788, 793)),
        ('rear', [box(5988, 5990, 2882, 2914, 40, 740), box(5960, 5990, 2912, 2914, 40, 740)], 'right',
         ('x', [(2892, z) for z in (60, 280, 500, 720)], 5991.5, -1, 3.5), ('y', [(5972, z) for z in (100, 390, 490, 680)], 2911, 2915)),
        ('roof', [box(4820, 5880, 2186, 2188, 858, 888.5), box(4820, 5880, 2186, 2216, 886.5, 888.5)], 'roof',
         ('z', [(x, 2206) for x in range(4840, 5861, 204)], 890, -1, 3.5), ('y', [(x, 870) for x in (4860, 5105, 5350, 5595, 5840)], 2185, 2189)),
        ('roof', [box(4820, 5880, 2912, 2914, 858, 888.5), box(4820, 5880, 2884, 2914, 886.5, 888.5)], 'roof',
         ('z', [(x, 2894) for x in range(4840, 5861, 204)], 890, -1, 3.5), ('y', [(x, 870) for x in (4860, 5105, 5350, 5595, 5840)], 2911, 2915)),
        ('back', [box(5110, 5340, 2948, 2950, 763, 793), box(5110, 5340, 2926, 2950, 791, 793)], 'back left',
         ('y', [(x, 773) for x in (5125, 5225, 5325)], 2953, -1, 5), ('z', [(x, 2938) for x in (5140, 5310)], 790, 794)),
        ('back', [box(4918, 4972, 2948, 2950, 763, 793), box(4918, 4972, 2926, 2950, 791, 793)], 'back left',
         ('y', [(x, 776) for x in (4926, 4964)], 2953, -1, 5), ('z', [(4945, 2938)], 790, 794)),
        ('back', [box(5374, 5838, 2948, 2950, 763, 793), box(5374, 5838, 2926, 2950, 791, 793)], 'back high',
         ('y', [(x, 773) for x in (5390, 5530, 5670, 5822)], 2953, -1, 5), ('z', [(x, 2938) for x in (5410, 5606, 5802)], 790, 794)),
        ('back', [box(5868, 5898, 2948, 2950, 280, 430), box(5896, 5898, 2926, 2950, 280, 430)], 'back right',
         ('y', [(5880, z) for z in (295, 415)], 2953, -1, 5), ('x', [(2936, z) for z in (320, 390)], 5895, 5899)),
    ):  # fmt: skip
        k = max(range(3), key=lambda i: legs[0][4 + i] - legs[0][1 + i])  # along the fold
        lo, hi = legs[0][1 + k], legs[0][4 + k]
        for u, v in [(lo, CUT[n] - 1), (CUT[n] + 1, hi)] if hi - lo > FOLD else [(lo, hi)]:
            part = [tuple(u if i == 1 + k else v if i == 4 + k else w for i, w in enumerate(q)) for q in legs]
            here = lambda P, a: [e for e in P if u < e['xyz'.replace(a, '').index('xyz'[k])] < v]  # noqa: B023, E731
            q, own = c.add(f'{H}angle {n}', g, part, 'sheet', ST, note='folded from 2 mm'), here(pts, sx)
            c.rivets(f'Rivets angle {n}', g, H + wall, q, ax, here(at, ax), face, way, grip)
            c.through(q, 'M5', sx, own, a, b)
            c.hold(q, 'floor', f'{len(own)} {into}')
    # the left wall ends flush with the beam and the leg of the frame. Two flat strips join them, above and below the cabinet
    for s, way, at, pts in (
        (box(4798, 4800, 2200, 2900, 781, 825), 'long', [(y, 786) for y in (2220, 2390, 2560, 2730, 2880)], [(y, 810) for y in (2230, 2550, 2870)]),
        (box(4798, 4800, 2899, 2948, 14, 76), 'low', [(2905, 24), (2905, 66)], [(2936, 45)]),
    ):  # fmt: skip
        q = c.add(f'{H}strip {way}', g, s, 'sheet', ST, note='flat, 2 mm')
        c.rivets(f'Rivets strip {way}', g, 'Housing left', q, 'x', at, 4796.5, 1, 3.5)
        c.through(q, 'M5', 'x', pts, 4797, 4801)
        c.hold(q, 'floor', f'{len(pts)} {into}')
    # the low roof lies between the angle of the right wall and the beam
    c.names['Housing low roof']['cut'] += [rod('z', 5972, y, 3, 790, 793) for y in RIGHT]
    c.through('Housing low roof', 'M5', 'z', [(5916, y) for y in (2250, 2550, 2850)], 790, 793)
    c.hold('Housing low roof', 'floor', f'3 {into}, four more come through the angles of the right wall')
    # both corners of the front wall. Its nuts stand out of it on the side of the calibrator, where 25 mm are free above its foot
    for n, x, legs, face, way in (
        ('left', 4814, [box(4798, 4800, 2142.5, 2172, 200, 750), box(4798, 4828, 2142.5, 2144.5, 200, 750)], 4796.5, 1),
        ('right', 5974, [box(5988, 5990, 2142.5, 2172, 200, 750), box(5960, 5990, 2142.5, 2144.5, 200, 750)], 5991.5, -1),
    ):  # fmt: skip
        q = c.add(f'{H}corner {n}', g, legs, 'sheet', ST, note='folded from 2 mm')
        c.rivets(f'Rivets corner {n}', g, H + n, q, 'x', [(2160, z) for z in (220, 390, 560, 730)], face, way, 3.5)
        for z in (240, 475, 710):
            i = c.buy('Front nut', g, rod('y', x, z, 3, 2131.5, 2142.5), 'rivet nut M4')
            c.names['Housing front']['cut'].append(rod('y', x, z, 3, 2140, 2143))
            c.hold(i, 'Housing front', 'squeezed into its hole of 6 mm')
            c.screw('M4', 10, (x, 2144.5, z), (0, -1, 0), [q, i])
    # bars inside join the back walls, three of them can be taken off from behind
    for n, x0, x1, xr, xs, z0, z1, low in (
        ('left', 5330, 5370, 5340, 5360, 455, 755, 'high'),
        ('left', 5330, 5370, 5340, 5360, 40, 250, 'low'),
        ('right', 5842, 5898, 5880, 5852, 455, 755, 'high'),
        ('right', 5842, 5898, 5880, 5852, 40, 250, 'low'),
    ):
        q = c.add(f'{H}splice {n}', g, box(x0, x1, 2945, 2950, z0, z1), 'bar', AL, note='flat bar 5 mm')
        half = (z1 - z0) / 2
        for z in (z0 + 35, z0 + half, z1 - 35):
            c.screw('M3', 8, (xr, 2953, z), (0, -1, 0), [f'{H}back {n}', q])
            c.screw('M3', 8, (xs, 2953, z), (0, -1, 0), [f'{H}back {low}', q])


def bin_code(c):
    """Two bins, one for each metal, so that aluminium and steel dust never meet (finding F112). A tab on the bin stands in one of two windows of the rack, in front of one of
    two metal switches of our own, electronics/I1. Two pads on the hatch press the bin against the tube. There the tab stands 0.8 mm in
    front of the cover, drawn, 0.5 mm before the tube, it is 1.3: the switch sees it from 0.4 to 1.4 mm. verify looks at it, millcell.bin_code. Last of all parts, so that no other one got a new number."""
    g, tab, z = 'base', 2697, 300
    lower = tab - 1.6  # the lower side of the board. 0.3 mm of cover lie on it
    low = lower - 10.7  # the outer face of the holder
    places = ((4990, 'aluminium'), (5060, 'steel'))
    c.names['Chip rack']['cut'] += [box(x - 23, x + 23, 2699, 2707, z - 23, z + 23) for x, _ in places]
    # bar, legs and the two posts beside each cable, sizes of the tongue from electronics/tools_coil/parts.py
    k = c.add('Bin code holder', g, [box(4966, 5084, low, lower - 7.2, z - 49.2, z - 37.2), box(4966, 4979, lower - 7.2, 2700, z - 49.2, z - 37.2), box(5071, 5084, lower - 7.2, 2700, z - 49.2, z - 37.2),
              *(box(x + a, x + a + 5.6, lower - 7.2, lower - 2.2, z - 49.2, z - 37.2) for x, _ in places for a in (-8.8, 3.2))], 'print', 'PETG',
              cut=[rod('y', x + a, z - 45.7, 1.05, low + 0.7, lower - 2) for x, _ in places for a in (-5, 5)] + [rod('y', x, z - 43.2, 4.5, low - 0.1, 2686) for x in (4972.5, 5077.5)], note='carries both switches. Its small holes of 2.1 mm are for screws M2.5, which cut their own thread')  # fmt: skip
    for x in (4972.5, 5077.5):
        c.screw('M4', 20, (x, 2686, z - 43.2), (0, 1, 0), [k, 'Chip rack'])
    for i, (x, metal) in enumerate(places):
        n = c.buy(f'Bin code {i + 1}', g, [box(x - 8.8, x + 8.8, lower - 2.2, lower + 0.3, z - 49.2, z - 37.2), box(x - 8.8, x + 8.8, lower - 4.5, lower + 0.3, z - 37.2, z + 7.3)], 'metal switch I1',
                  note=f'on while the bin for {metal} stands in. Its coil lies behind the middle of the window, its cable leaves downwards')  # fmt: skip
        c.hold(n, k, 'two countersunk M2.5 x 10 through its tongue cut their own thread M2.5, one cable tie')
    x = places[0][0]
    q = c.add('Chip bin tab', g, [box(x - 15, x + 15, tab, tab + 1.5, z - 10, z + 10), box(x - 15, x + 15, tab + 1.5, 2705.5, z - 10, z - 8.5), box(x - 15, x + 15, tab + 1.5, 2705.5, z + 8.5, z + 10),
              box(x - 15, x + 15, 2705.5, 2707, z - 20, z - 8.5), box(x - 15, x + 15, 2705.5, 2707, z + 8.5, z + 20)], 'sheet', ST, note='folded from 1.5 mm. Drawn on the bin for aluminium. The bin for steel has it 70 mm further to the right. Make two')  # fmt: skip
    c.hold(q, 'Chip bin', 'spot welded')
    for x in (4987, 5087):  # as far to the left as to the right of the tube, so that the bin does not turn
        q = c.buy('Chip hatch pad', g, box(x - 15, x + 15, 2940, 2954, z - 12.5, z + 12.5), 'foam strip 25x20', note='30 mm of the strip, 20 high and pressed to 14 when the hatch is shut: it holds the bin at the tube')  # fmt: skip
        c.hold(q, 'Chip hatch', 'glued')


def build():
    c = Cell()
    bed, beam = base(c)
    car, top = x_axis(c, beam)
    z_axis(c, car, top)
    y_axis(c, bed)
    magazine(c)
    store(c, bed, beam)
    supply(c, bed)
    # into the foot of the cabinet. There the cables make a loop, so that the cabinet can roll out, and go on to the machine at its other side
    cable_entry(
        c, 'Housing left', Place((4796.5, 2630, 45), '+y', '+z', '-x'), 60, 2, 1.5, [('Cabinet foot side', -9.5, -4.5)]
    )
    c.names['Cabinet foot side 2']['cut'].append(box(4906, 4911, 2565, 2635, 20, 81))
    # A high blank would hide the probe from a receiver at the end of the bed. From the wall across the bed, above the blanks, it is seen at every touch: design/src/cellsight.py
    r = c.buy(
        'Probe',
        'base',
        box(XP - 25, XP + 25, 2143.5, 2174.5, 515, 565),
        'receiver of the infrared touch probe',
        note='only its receiver, the probe itself stands in the tool disc. Its size is an assumption, so it needs no holes in the wall',
    )
    c.hold(r, 'Housing front', 'contact glue, on a strip of felt 1 mm')
    valve_feet(c)
    housing_joints(c)
    bed_inserts(c)
    c.cabinet_rest('Cabinet', 'base', FOLDED, 1, (2300, 2773))
    # Its lid faces the chips. So fan and outlet M36D stand in its narrow end, and their grilles outside on the door behind it
    for (kind, x, y), what in zip(cabinet_air('Mill: Cabinet'), ('fan', 'outlet')):
        mid = FOLDED[1] - x, FOLDED[4] + y
        c.opening('Cabinet', f'{kind} wall {what}', 'y', mid, FOLDED[3], -1.5)
        c.opening('Cabinet door', kind, 'y', mid, 2953, 2.0, hole=3.0)
    c.names['Cabinet']['note'] += '. Two openings and eight holes in its narrow end for our own fan M36D'
    c.names['Cabinet door']['note'] += 'Two openings for the grilles of our own fan M36D, each with five level bars of the sheet, 6 mm high, left across it: they hold a kick that breaks the printed grille, and an arm does not get through the slots of 19.3 mm. Eight holes of 6 mm for rivet nuts M4'
    bin_code(c)
    # Both openings of the door are closed by the two grilles outside and by the two boxes that stand between door and cabinet
    for (kind, x, y), what in zip(cabinet_air('Mill: Cabinet'), ('fan', 'outlet')):
        c.cabinet_fan('base', 'Cabinet', 'Cabinet door', kind, Place((FOLDED[1] - x, 2955, FOLDED[4] + y), '+x', '+z', '-y'), what)
    return c


if __name__ == '__main__':
    cell = build()
    rows = cell.save()
    print(f'{len(rows)} parts, {len(cell.screws)} screws, {len(cell.axes)} axes, {sum(float(r["kg"]) for r in rows):.0f} kg, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors')  # fmt: skip
