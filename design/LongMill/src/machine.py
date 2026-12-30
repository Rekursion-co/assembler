"""Draws the long mill: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv and axes.csv.

python design/LongMill/src/machine.py. In mm: x across the bed, y along it, z up from the floor. The operator stands at large x.

Its head is the head of the mill cell (design/Mill): beam, carriage, slide, spindle and tool disc come from the same functions.
There a table moves below a fixed beam. Here the beam stands on two feet and runs along a bed for blanks of 2,400 x 600 mm.
Everything is drawn in the heights of the mill cell and moved to the floor at the end, see DOWN and FRONT.
"""

import importlib.util
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
MILL = HOME.parent / 'Mill'
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, Place, box, cable_entry, rod  # noqa: E402

_spec = importlib.util.spec_from_file_location('mill_cell', MILL / 'src/cell.py')
head = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(head)
kit.HOME = HOME

AL, ST = head.AL, head.ST
# the head of the mill cell on a longer beam
head.XP = head.XS = 0.0
head.LEFT, head.RIGHT = -488.0, 450.0
head.END, head.FAR, head.BOLTS = 422.0, 310.0, 15
head.LONGER = (head.RIGHT - head.LEFT) / 810.0
head.DISC = (head.LEFT - 15.0, head.YS - 70.0)
head.TAKE = head.DISC[0] + head.RING * math.cos(math.radians(head.PICK))
LEFT, RIGHT, YS, FACE, LOW, HIGH, NOSE = (head.LEFT, head.RIGHT, head.YS, head.FACE, head.LOW, head.HIGH, head.NOSE)  # fmt: skip

DOWN = 480.0  # height of the zero of these numbers above the floor
FRONT = 680.0  # y of these numbers at the front of the machine
RAILS = (LEFT + 40.0, RIGHT - 40.0)  # below the legs of the bridge
SCREWS = (RAILS[0] - 85.0, RAILS[1] + 85.0)  # ball screws that move the bridge
BACK, AHEAD = -1430.0, 1270.0  # ways of the bridge from where it is drawn
BLOCKS = (2465.0, 2724.0)
TABLE = 263.0  # upper side of the table
PLANE = 288.0  # upper side of a pallet or of the bars below a large blank
WORK = (-300.0, 300.0, 1192.0, 3592.0)  # room for blanks
PLATES = ((1182, 1702, (1232, 1467, 1682)), (1702, 2222, (1722, 1962, 2202)), (2222, 2742, (2242, 2482, 2680)), (2742, 3180, (2824, 3160)), (3180, 3602, (3200, 3536)))  # fmt: skip
# threads M8 between the strips for step clamps of two vices side by side, 50 mm from the left end of the blanks. The plan of the bed uses no vice today, the threads keep the way back open
VICES = [(x, WORK[2] + y) for y in (100, 220, 460, 580) for x in (-304.0, -131.5, 62.0)]
TUBES = (1232, 1467, 1702, 1962, 2222, 2482, 2680, 2824, 3180, 3536)
FIRST = 1036.0  # tube in front of the table that carries tool setter and rack
POSTS = (1030, 1950, 2880, 3460, 4000)
# posts with a cross tube for tall blanks, which stand below the table once its last two plates are out. No load uses this opening today, the plates shut it
PIT = (2880, 3460)
SETTER = (-300.0, 1105.0)
RACK_Y, RACK_Z = YS + BACK, 440.0  # spindle and height of its nose when it takes an angle head
# the spindle and its nozzle pass between the cones of two neighbours
HEADS = tuple(-214.0 + 74.0 * i for i in range(8))
HOUSE = (-700.0, 560.0, 690.0, 4110.0, -130.0, 920.0)
HATCH = (-335.0, 335.0, 250.0, 460.0)  # opening in the back wall for long blanks and bars: x and z
TAIL = 120.0  # so far the end of a bar of 3 m stands out of the wall, in a hood that closes over it
MIDDLE = 2400.0  # y between the two doors
OPEN = 1580.0  # way of a door
LOCK_Z = 256.0  # lower end of the locks of the doors
WHEEL = -93.0  # height of the axles of the doors
BRACKETS = (730, 1560, 2400, 3240, 4070)
SHEET, POM = 'EN AW-5754', 'POM-C'


def spread(a, b, n):
    return [round(a + (b - a) * i / (n - 1), 1) for i in range(n)]


def bridge(c):
    """Beam on two legs with their feet on the rails. Pressed together by four rods, as in the mill cell."""
    g = 'base'  # renamed in build(): the functions of the mill cell call the beam so
    rods = [(x, y) for x in RAILS for y in (2604, 2676)]
    legs = []
    for i, name in enumerate(('left', 'right')):
        r, s = RAILS[i], SCREWS[i]
        out = -1 if i == 0 else 1
        f = c.add(f'Foot {name}', g, box(r - out * 55, s + out * 35, 2420, 2770, 248, 273), 'mill', ST,
                  cut=[rod('z', r, y, 8, 247, 274) for y in (2604, 2676)], note='plate 25 mm, both seats of the blocks milled in one clamping')  # fmt: skip
        for y in BLOCKS:
            b = head.block(c, 'Y block', g, r, y, 248, 77.5, 44, 25.4, 'block HGH20CA', 'y', '-z', r)
            for a in (-16, 16):
                for d in (-18, 18):
                    c.screw('M5', 25, (r + a, y + d, 273), (0, 0, -1), [f, b], sink=6)
            c.hold(b, f'Y rail {name}', 'runs on it')
        h = c.add(f'Y nut housing {name}', g, box(s - 31, s + 31, 2560, 2620, 139, 248), 'mill', AL, cut=[rod('y', s, 170, 20.2, 2559, 2621)])  # fmt: skip
        for a in (-20, 20):
            for y in (2572, 2608):
                c.screw('M6', 45, (s + a, y, 273), (0, 0, -1), [f, h], sink=6)
        n = c.buy(f'Y nut {name}', g, [rod('y', s, 170, 20, 2547, 2620, 12.7), rod('y', s, 170, 31, 2620, 2632, 12.7)], 'nut 2525')  # fmt: skip
        for a in (-18, 18):
            for d in (-18, 18):
                c.screw('M6', 25, (s + a, 2632, 170 + d), (0, -1, 0), [n, h], sink=0)
        c.hold(n, f'Y screw {name}', 'runs on it')
        t = c.add(f'Leg {name}', g, box(r - 40, r + 40, 2580, 2700, 273, LOW), 'bar', ST, cut=[box(r - 32, r + 32, 2588, 2692, 272, LOW + 1)],
                  note='tube 120 x 80 x 8, ends milled square')  # fmt: skip
        q = c.add(f'Leg filling {name}', g, box(r - 32, r + 32, 2588, 2692, 273, LOW), 'cast', 'mineral',
                  cut=[rod('z', r, y, 8.6, 272, LOW + 1) for y in (2604, 2676)])  # fmt: skip
        c.hold(q, t, 'cast in')
        c.hold(t, f, 'welded, then the lower side of the foot is milled')
        k = c.add(f'Foot rib {name}', g, [box(r - 6, r + 6, 2420, 2490, 273, 338), box(r - 6, r + 6, 2490, 2580, 273, 412)], 'sheet', ST, note='plate 12 mm, keeps the foot from bending in front of the leg')  # fmt: skip
        c.hold(k, f, 'welded')
        c.hold(k, t, 'welded')
        legs.append(t)
    beam = c.add('Beam', g, [box(LEFT, RIGHT, FACE, FACE + 150, LOW, HIGH), box(LEFT - 12, LEFT, FACE, FACE + 150, LOW, HIGH)], 'bar', ST,
                 cut=[box(LEFT, RIGHT + 1, FACE + 8, FACE + 142, LOW + 8, HIGH - 8), *(rod('z', x, y, 8.6, LOW - 1, HIGH + 1) for x, y in rods)],
                 note='tube 250 x 150 x 8 with a welded plate of 12 mm at its left end, as in the mill cell but 128 mm longer')  # fmt: skip
    q = c.add('Beam filling', g, box(LEFT, RIGHT, FACE + 8, FACE + 142, LOW + 8, HIGH - 8), 'cast', 'mineral', cut=[rod('z', x, y, 8.6, LOW + 7, HIGH - 7) for x, y in rods])  # fmt: skip
    c.hold(q, beam, 'cast in')
    for i, (x, y) in enumerate(rods):
        r = c.buy('Tie rod', g, [rod('z', x, y, 8, 249, HIGH + 16), rod('z', x, y, 13, HIGH, HIGH + 14)], 'tie rod M16')
        c.hold(r, 'Foot left' if x < 0 else 'Foot right', 'thread M16 in the plate, 24 mm deep')
        c.hold(beam, r, 'nut with 40 kN')
    for t in legs:
        c.hold(beam, t, 'pressed on by the rods')
    for z in (LOW + 22, HIGH - 22):
        r = c.buy('X rail', g, box(LEFT + 10, RIGHT - 6, FACE - 17.5, FACE, z - 10, z + 10), 'rail HGR20', kg=1.72 * head.LONGER)  # fmt: skip
        for k in range(head.BOLTS):
            c.screw('M5', 16, (LEFT + 38 + 60 * k, FACE - 17.5, z), (0, 1, 0), [r, beam], sink=9)
    # carries the moving end of the cable chain below its lower shelf and that of the hoses below its upper one, inputs/cell_chains.csv
    arm = [(-690, -592, 184, 189), (-597, -592, 189, 365), (-690, -592, 365, 370), (-592, -545, 273, 278)]
    a = c.add('Chain arm', g, [box(x0, x1, 2640, 2700, z0, z1) for x0, x1, z0, z1 in arm], 'mill', ST, note='flat bar 60 x 5, welded from four pieces')  # fmt: skip
    for x in (-560, -550):
        c.screw('M5', 20, (x, 2650 if x == -560 else 2690, 278), (0, 0, -1), [a, 'Foot left'], sink=0)
    q = c.add('X chain strip', g, box(-90, 385, 2601, 2721, HIGH, HIGH + 5), 'bar', ST, note='flat bar 120 x 5, 26 mm of it behind the beam. Chain and hoses of the head lie on it')  # fmt: skip
    c.hold(q, beam, 'welded')
    return beam


def head_arm(c, top):
    """Carries the moving ends of the chain and the hoses that lie on the beam. It passes behind the motor of the Z axis and 40 mm under the roof."""
    z = c.names[top]['hi'][2]
    q = c.add('Head chain arm', 'X', [box(-50, -25, 2530, 2573, z, z + 8), box(-50, -25, 2565, 2573, z + 8, 870.5), box(-50, -25, 2565, 2721, 870.5, 878.5)], 'mill', AL, note='one piece, or bent from flat bar 25 x 8')  # fmt: skip
    for y in (2536, 2556):  # beside the long screws of the plate below, which lie across
        c.screw('M4', 16, (-44, y, z + 8), (0, 0, -1), [q, top], sink=0)


def stop_for_heads(c):
    """An angle head must not turn with the spindle. Its pin enters this block beside the nose."""
    b = c.add('Head stop', 'Z', [box(10, 46, YS + 41, YS + 57, NOSE + 6, NOSE + 47), box(32, 46, YS + 34, YS + 49.5, NOSE + 6, NOSE + 50)], 'mill', ST,
              cut=[rod('z', 25, YS + 49, 4.05, NOSE + 5, NOSE + 24), rod('z', 39, YS + 41.5, 4.6, NOSE + 5, NOSE + 30)], note='hole 8 mm for the pin of an angle head')  # fmt: skip
    c.screw('M5', 30, (39, YS + 41.5, NOSE + 30), (0, 0, 1), [b, 'Spindle clamp'], sink=0)
    c.hold(b, 'Spindle clamp', 'and a pin of 4 mm')


def bed(c):
    """Two filled steel beams on posts, tubes across, and a table of five plates."""
    g = 'base'
    sides, posts = [], []
    for i, name in enumerate(('left', 'right')):
        r, s = RAILS[i], SCREWS[i]
        out = -1 if i == 0 else 1
        face = r + out * 50  # outer side
        b = c.add(f'Side beam {name}', g, [box(r - 50, r + 50, 976, 4056, 6, 206)], 'bar', ST, cut=[box(r - 40, r + 40, 976, 4056, 16, 196)],
                  note='tube 200 x 100 x 10. Its rail seat is set level with the jig N13, on epoxy')  # fmt: skip
        f = c.add(f'Side beam filling {name}', g, box(r - 40, r + 40, 984, 4048, 16, 196), 'cast', 'mineral', note='sand, gravel and epoxy resin. The threads for rails and tubes are plugged while it sets')  # fmt: skip
        c.hold(f, b, 'cast in')
        for y in (976, 4048):
            q = c.add('Beam cap', g, box(r - 40, r + 40, y, y + 8, 16, 196), 'sheet', ST)
            c.hold(q, b, 'welded' if y == 976 else 'glued with epoxy after the beam has been filled')
        s_ = c.add(f'Y rail seat {name}', g, box(r - 20, r + 20, 984, 4048, 206, 218), 'bar', ST, note='flat bar 40 x 12')  # fmt: skip
        c.hold(s_, b, 'glued with epoxy while it is set level')
        q = c.buy(f'Y rail {name}', g, box(r - 10, r + 10, 986, 4046, 218, 235.5), 'rail HGR20 3 m')
        for k in range(51):
            c.screw('M5', 30, (r, 1016 + 60 * k, 235.5), (0, 0, -1), [q, s_, b], sink=9)
        # drive
        at = lambda a, b_, y0, y1, z0, z1: box(face + out * a, face + out * b_, y0, y1, z0, z1)
        corners = [(s + a, 170 + z) for a in (-23.57, 23.57) for z in (-23.57, 23.57)]
        # a lip lies on the beam: beside the coupling there is no room for screws in the upper half
        d = c.add(f'Y drive block {name}', g, [at(0, 72, 980, 1062, 126, 210), at(-29, 14, 980, 1062, 206, 218)], 'mill', AL,
                  cut=[box(s - 26, s + 26, 988, 1031, 144, 196), at(40, 73, 988, 1031, 144, 196), rod('y', s, 170, 19.2, 979, 989), rod('y', s, 170, 17, 1030, 1038), rod('y', s, 170, 20, 1037, 1063),
                       *(rod('y', x, z, 4.75, 988, 1031) for x, z in corners), *(rod('y', x, z, 3.25, 1030, 1063) for x, z in corners)])  # fmt: skip
        for y in (990, 1054):
            c.screw('M6', 45, (face + out * 72, y, 134), (-out, 0, 0), [d, b], sink=36)
            c.screw('M6', 16, (face - out * 16, y, 218), (0, 0, -1), [d, b], sink=5)
        m = c.buy(f'Y motor {name}', g, [box(s - 28.2, s + 28.2, 905, 980, 141.8, 198.2), rod('y', s, 170, 4, 980, 998)], 'M57')  # fmt: skip
        for x, z in corners:
            c.screw('M5', 16, (x, 988, z), (0, -1, 0), [d, m])
        q = c.buy(f'Y coupling {name}', g, rod('y', s, 170, 15, 990, 1026, 7.55), 'coupling 8 to 15')
        c.hold(q, m, 'clamped on the shaft')
        w = c.buy(f'Y screw {name}', g, [rod('y', s, 170, 7.5, 1006, 1030.5), rod('y', s, 170, 8.5, 1030.5, 1061), rod('y', s, 170, 12.5, 1061, 3966), rod('y', s, 170, 7.5, 3966, 3980)], 'ball screw 2525 3 m', note=kit.ENDS)  # fmt: skip
        for y in (1037, 1049):
            p = c.buy('Y bearing', g, rod('y', s, 170, 20, y, y + 12, 8.5), 'bearing 7203 pair')
            c.hold(p, d, 'pressed in')
            c.hold(w, p, 'between its shoulder and the nut')
        p = c.buy('Y nut ring', g, rod('y', s, 170, 14, 1032, 1037, 8.5), 'shaft nut M17 x 1')
        c.hold(p, w, 'its thread, 20 Nm with a hook, thread lock of low strength')
        c.cover(
            'Y bearing cover', g, 'y', 1062, 1, (s, 170), (28, 28, 28, 28), d, at=(24, 8), ring=20.0, deep=1.0
        )  # it also closes the holes for the key
        e = c.add(f'Y end block {name}', g, at(0, 66, 3960, 3984, 136, 204), 'mill', AL, cut=[rod('y', s, 170, 17.5, 3964.5, 3985), rod('y', s, 170, 14.5, 3959, 3965)])  # fmt: skip
        for z in (146.5, 193.5):
            c.screw('M6', 50, (face + out * 66, 3972, z), (-out, 0, 0), [e, b], sink=25)
        p = c.buy('Y end bearing', g, rod('y', s, 170, 17.5, 3966, 3977, 7.5), 'bearing 6202')
        c.hold(p, e, 'slides in its bore when the screw gets warm')
        c.hold(w, p, 'between its shoulder and a ring')
        p = c.buy('Y end ring', g, rod('y', s, 170, 10.5, 3977, 3978, 7.5), 'retaining ring 15 for a shaft')
        c.hold(p, w, 'snaps into its groove')
        for y0, y1, y2 in ((976, 986, 989), (4056, 4046, 4041.5)):
            p = c.add('End stop', g, box(r - out * 25, r - out * 45, y0, y1, 206, 268), 'bar', ST)
            c.hold(p, b, 'welded')
            q = c.buy('Stop pad', g, box(r - out * 27, r - out * 43, y1, y2, 250, 266), 'rubber pad')
            c.hold(q, p, 'glued')
        sides.append(b)
        row = []
        for y in POSTS:
            p = c.add('Post', g, box(r - 50, r + 50, y - 50, y + 50, -450, 6), 'bar', ST, cut=[box(r - 45, r + 45, y - 45, y + 45, -451, 7)], note='tube 100 x 100 x 5')  # fmt: skip
            c.hold(p, b, 'welded')
            row.append(p)
            q = c.add(
                'Post plate',
                g,
                box(r - 60, r + 60, y - 60, y + 60, -462, -450),
                'sheet',
                ST,
                cut=[rod('z', r, y, 7, -463, -449)],
                note='thread M16 for the levelling foot',
            )
            c.hold(q, p, 'welded')
            v = c.buy('Levelling foot', g, rod('z', r, y, 30, -480, -462), 'levelling foot M16')
            c.hold(v, q, 'thread M16')
            c.hold(v, 'floor', 'stands on it')
        posts.append(row)
        for k, (y0, y1) in enumerate(zip(POSTS, POSTS[1:])):
            q = c.add('Lower bar', g, box(r - 25, r + 25, y0 + 50, y1 - 50, -400, -350), 'bar', ST, cut=[box(r - 21, r + 21, y0 + 49, y1 - 49, -396, -354)], note='tube 50 x 50 x 4')  # fmt: skip
            c.hold(q, row[k], 'welded')
            c.hold(q, row[k + 1], 'welded')
    inner = (RAILS[0] + 50, RAILS[1] - 50)
    for y in POSTS:
        q = c.add('Lower cross bar', g, box(*inner, y - 25, y + 25, -400, -350), 'bar', ST, cut=[box(inner[0] - 1, inner[1] + 1, y - 21, y + 21, -396, -354)])  # fmt: skip
        c.hold(q, posts[0][POSTS.index(y)], 'welded')
        c.hold(q, posts[1][POSTS.index(y)], 'welded')
    for y in PIT:
        q = c.add('Pit tube', g, box(*inner, y - 40, y + 40, -80, 0), 'bar', ST, cut=[box(inner[0] - 1, inner[1] + 1, y - 34, y + 34, -74, -6)],
                  note='tube 80 x 80 x 6. Tall blanks could stand on these two, on loose bars and spacers of 50 and 100 mm. No load uses that today')  # fmt: skip
        c.hold(q, posts[0][POSTS.index(y)], 'welded')
        c.hold(q, posts[1][POSTS.index(y)], 'welded')
    for y in (FIRST, *TUBES):
        q = c.add('Table tube' if y != FIRST else 'Front tube', g, box(inner[0] + 10, inner[1] - 10, y - 40, y + 40, 158, 238), 'bar', ST,
                  cut=[box(inner[0] + 9, inner[1] - 9, y - 32, y + 32, 166, 230)], note='tube 80 x 80 x 8. The last three lift out with the last two plates' if y in TUBES else '')  # fmt: skip
        for i, x in enumerate(inner):
            out = -1 if i == 0 else 1
            e = c.add('Tube end', g, box(x, x - out * 10, y - 70, y + 70, 158, 238), 'mill', ST)
            c.hold(e, q, 'welded')
            for a in (-55, 55):
                for z in (170, 194):
                    c.screw('M6', 20, (x - out * 10, y + a, z), (out, 0, 0), [e, sides[i]], sink=0)
    for k, (y0, y1, rows) in enumerate(PLATES):
        vices = [(x, y) for x, y in VICES if y0 < y < y1]
        t = c.add('Table plate', g, box(-320, 310, y0 + 0.5, y1 - 0.5, 238, TABLE), 'mill', AL, cut=[rod('z', x, y, 3.4, 237, TABLE + 1) for x, y in vices],
                  note=f'{len(vices)} threads M8 for the clamps of two vices: spare, the plan of the bed uses none. ' * bool(vices) + 'The mill faces its own table when everything is screwed down' + ('. It could lift out for tall blanks, no load uses that today' if k > 2 else ''))  # fmt: skip
        for y in rows:
            q = min(TUBES, key=lambda v: abs(v - y))
            name = ['Table tube' if i == 0 else f'Table tube {i + 1}' for i in range(len(TUBES))][TUBES.index(q)]
            for x in (-280, -95, 95, 280):
                c.screw('M5', 25, (x, y, TABLE), (0, 0, -1), [t, name], sink=8)
    # strips across the bed, a slice of a pallet of the mill cell each: they carry the blanks and the blocks with the jaws. See src/bed.py
    size = {r['name']: float(r['value']) for r in kit.table(HOME / 'inputs/bed.csv')}
    half, top = size['strip_wide'] / 2, TABLE + size['strip_high']
    for i in range(int(size['strips'])):
        y = WORK[2] + size['first'] + size['strip_each'] * i
        plate = 1 + max(k for k, (y0, _, _) in enumerate(PLATES) if y0 < y)
        for k in (0, 1):
            x0 = size['left'] + k * size['strip_long']
            q = c.buy('Bed strip', g, box(x0 + 0.1, x0 + size['strip_long'] - 0.1, y - half, y + half, TABLE, top), 'bed strip',
                      note='our own part, its sheet is in bed/build. Grooves and threads are not drawn here. Two pins of 5 mm bring it back to its place')  # fmt: skip
            for x in (80, 200, 320) if k == 0 else (40, 160, 280):
                c.screw('M8', 30, (x0 + x, y, top), (0, 0, -1), [q, 'Table plate' if plate == 1 else f'Table plate {plate}'], sink=8.5)  # fmt: skip
    # the last piece on each side comes off with the plates of the pit
    names = ['Table tube' if i == 0 else f'Table tube {i + 1}' for i in range(len(TUBES))]
    for x, u in ((-384.5, -383.0), (344.0, 325.5)):
        for a, b in ((1182, 2222), (2222, 2742), (2742, 3602)):
            q = c.add(
                'Chip wall', g, [box(x, x + 1.5, a, b, 238, 340), box(u, u + 18.5, a, b, 238, 239.5)], 'sheet', ST
            )
            for y, n in zip(TUBES, names):
                if a < y - 20 and y + 20 < b:
                    c.screw('M4', 8, (u + 9, y, 239.5), (0, 0, -1), [q, n])
    return sides


def rack(c):
    """Comb at the front for eight angle heads, and the tool setter."""
    g = 'base'
    z = RACK_Z - 36
    comb = c.add('Rack comb', g, box(HEADS[0] - 40, HEADS[-1] + 40, 905, 990, z, z + 8), 'mill', AL, cut=[box(x - 22.2, x + 22.2, 930, 991, z - 1, z + 9) for x in HEADS],
                 note='each fork is 44.4 mm wide, the body of an angle head hangs in it')  # fmt: skip
    for x0, x1, foot in ((HEADS[0] - 40, HEADS[0] - 28, -1), (HEADS[-1] + 28, HEADS[-1] + 40, 1)):
        a, b = sorted((x0 if foot < 0 else x1, (x0 if foot < 0 else x1) + foot * 4))
        lo, hi = (x0 + 0.0, x1 + 25.0) if foot < 0 else (x0 - 25.0, x1 + 0.0)
        u = c.add('Rack upright', g, [box(x0, x1, 905, 1062, 248, z), box(lo, hi, 996, 1062, 238, 248)], 'mill', AL)
        for y in (915, 978):
            c.screw('M5', 25, ((x0 + x1) / 2, y, z + 8), (0, 0, -1), [comb, u], sink=0)
        mid = (x1 + 13) if foot < 0 else (x0 - 13)
        for y in (1006, 1052):
            c.screw('M5', 16, (mid, y, 248), (0, 0, -1), [u, 'Front tube'], sink=2)
    x, y = SETTER
    q = c.add('Setter post', g, [box(x - 7, x + 4, y - 9, y + 9, 248, 292), box(x - 7, x + 4, 1042, y + 9, 238, 248)], 'mill', AL)  # fmt: skip
    c.screw('M5', 16, (x - 1.5, 1056, 248), (0, 0, -1), [q, 'Front tube'], sink=2)
    k = c.buy('Tool setter', g, [box(x - 7, x + 4, y - 9, y + 9, 292, 304), rod('z', x, y, 3.5, 304, 310)], 'tool setter')  # fmt: skip
    for d in (-6, 6):
        c.screw('M3', 20, (x - 4, y + d, 304), (0, 0, -1), [k, q], sink=2)


def service(c):
    """Air, water, suction and cabinet of the mill cell, on the floor at the left side."""
    t = Cell()
    t.names['x'] = None
    head.supply(t, 'Supply tray')
    keep = {p['name'] for p in t.parts if not p['name'].startswith(('Housing', 'Pallet', 'Chip hatch', 'Chip lock', 'Chip key', 'Cabinet door', 'Hinge', 'Hatch hinge', 'Pivot', 'Door tongue', 'Door nut', 'Rivets door'))}  # fmt: skip
    d = (-5907.0, 0.0, -DOWN)  # so far to the left that the chip bin passes the post of the house when it comes out
    for p in t.parts:
        if p['name'] in keep:
            p['shapes'], p['cut'] = [move(s, d) for s in p['shapes']], [move(s, d) for s in p['cut']]
            p['lo'], p['hi'] = ([v + e for v, e in zip(p[k], d)] for k in ('lo', 'hi'))
            c.parts.append(p)
            c.names[p['name']] = p
    for s in t.screws:
        if set(s['parts']) <= keep:
            c.screws.append(s | dict(at=[v + e for v, e in zip(s['at'], d)]))
    c.held += [h for h in t.held if h['part'] in keep]


def wall(c, name, sheet, thick, on, nut='Wall nut'):
    """Screws M4 that hold a sheet on the frame. on: (part, place of the screw in the plane of the sheet, way of the screw), way from the sheet into the part."""
    for part, at, way in on:
        k = next(i for i in range(3) if way[i])
        s, o = way[k], [i for i in range(3) if i != k]
        head = [v - w * thick for v, w in zip(at, way)]
        q = lambda a, b: rod(
            'xyz'[k], at[o[0]], at[o[1]], 3, *sorted((at[k] + s * a, at[k] + s * b))
        )  # noqa: B023, E731
        i = c.buy(nut, c.names[part]['group'], q(0, 10), 'rivet nut M4')
        c.names[part]['cut'].append(q(-0.1, 4))
        c.hold(i, part, 'squeezed into its hole of 6 mm')
        c.screw('M4', 10, head, way, [sheet, i])


def door_lock(c, k, post, face, s):
    """Lock of a sliding door on a plate at the post, with the straight key. face: x of the post, s: the way in which the door opens."""
    mid = MIDDLE - s * (MIDDLE - HOUSE[2] - 22)
    b = Place((face + 8, mid, LOCK_Z), '+z', '+y' if s > 0 else '-y', '+x').box
    plate = [box(face, face + 8, mid - 22, mid + 22, LOCK_Z - 6, LOCK_Z + 160), *(b(u - 5, u + 5, -21, 21, -0.1, 9) for u in (5.4, 149.4))]  # fmt: skip
    q = c.add(f'Door {k} lock plate', 'base', plate, 'mill', ST, note='one piece or welded from three')
    c.hold(q, post, 'welded')
    body = [b(0, 161.6, -21, 21, 9, 44), b(14, 134, -21, 21, 0, 9), b(161.6, 192, -15, 15, 10.6, 44)]
    lock = c.buy(f'Door {k} lock', 'base', body, 'guard lock', cut=[b(180.3, 187.1, -14, 16, 21.3, 31.7)], note='a spring locks it, 24 V open it. Also locked without power')  # fmt: skip
    for u in (5.4, 149.4):
        for v in (-15, 15):
            at = (face + 8 + 44, mid + v, LOCK_Z + u)
            c.screw('M5', 45, at, (-1, 0, 0), [lock, q])
    return b


def door(c, k, s):
    """A sliding door: aluminium on a frame of square tube, with a pane. It stands on two wheels, two pegs guide it above. s: +1 opens towards large y."""
    g, x1 = f'Door {k}', HOUSE[1]
    off = x1 + 40.0 * (k - 1)
    Y = lambda y: y if s > 0 else 2 * MIDDLE - y  # noqa: E731
    X = lambda a, b, y0, y1, z0, z1: box(off + a, off + b, *sorted((Y(y0), Y(y1))), z0, z1)  # noqa: E731
    a, b, low, high = 738.0, 2440.0, -122.0, 902.0
    pane = (1000.0, 1900.0, 500.0, 800.0)
    q = c.add(f'Door {k}', g, X(45, 47, a, b, low, high), 'sheet', SHEET, cut=[X(44, 48, *pane)], note='2 mm. Its edges run behind the strips at the posts')  # fmt: skip
    tube = 'square tube 20 x 20 x 2'
    F = {}
    for n, y0, y1, z0, z1 in (
        ('front stile', a, a + 20, -64, 900),
        ('rear stile', b - 20, b, -64, 900),
        ('middle stile', 1960, 1980, -24, 880),
        ('foot rail', a + 20, b - 20, -64, -24),
        ('head rail', a + 20, b - 20, 880, 900),
    ):
        up = 'stile' in n
        t = [(47, 67), (y0, y1), (z0, z1)]
        hole = X(49, 65, y0 + 2, y1 - 2, z0 - 1, z1 + 1) if up else X(49, 65, y0 - 1, y1 + 1, z0 + 2, z1 - 2)
        F[n] = c.add(f'Door {k} {n}', g, X(*t[0], *t[1], *t[2]), 'bar', AL, cut=[hole], note=tube if n != 'foot rail' else 'tube 40 x 20 x 2')  # fmt: skip
        if up:
            pts = [(Y((y0 + y1) / 2), z) for z in spread(z0 + 30, z1 - 30, 9 if n != 'middle stile' else 8)]
        else:
            z = z1 - 8 if n == 'foot rail' else (z0 + z1) / 2
            pts = [(Y(y), z) for y in spread(y0 + 40, y1 - 40, 15) if not 1955 < y < 1985]
        c.rivets(f'Rivets {n}', g, q, F[n], 'x', pts, off + 45, 1, 4)  # fmt: skip
    # the pane lies between the sheet and a frame of flat bar, clamped all round, and laps 25 mm over the opening
    y0, y1, z0, z1 = pane
    w = c.buy(f'Door {k} pane', g, X(47, 53, y0 - 25, y1 + 25, z0 - 25, z1 + 25), 'pane 6 mm', note='polycarbonate')
    for i, t in enumerate(((y0 - 25, y1 + 25, z0 - 25, z0), (y0 - 25, y1 + 25, z1, z1 + 25), (y0 - 25, y0, z0, z1), (y1, y1 + 25, z0, z1))):  # fmt: skip
        r = c.add(f'Door {k} pane bar', g, X(53, 61, *t), 'bar', ST, note='flat bar 25 x 8')
        n = 7 if i < 2 else 3
        for y, z in [(y, (t[2] + t[3]) / 2) for y in spread(t[0] + 12, t[1] - 12, n)] if i < 2 else [((t[0] + t[1]) / 2, z) for z in spread(t[2] + 40, t[3] - 40, n)]:  # fmt: skip
            c.screw('M4', 16, (off + 45, Y(y), z), (1, 0, 0), [q, w, r])
    for y in (a + 120, b - 120):
        p = c.add(f'Door {k} wheel plate', g, X(67, 73, y - 30, y + 30, -122, -24), 'mill', ST, note='flat bar 60 x 6')
        for u in (-20, 20):
            for z in (-55, -33):
                i = c.buy('Door nut', g, rod('x', Y(y + u), z, 3.4, off + 54, off + 67), 'rivet nut M5')
                c.names[F['foot rail']]['cut'].append(rod('x', Y(y + u), z, 3.5, off + 64, off + 67.1))
                c.hold(i, F['foot rail'], 'squeezed into its hole of 7 mm')
                c.screw('M5', 12, (off + 73, Y(y + u), z), (-1, 0, 0), [p, i])
        e = c.add('Door wheel', g, [rod('x', Y(y), WHEEL, 25, off + 49, off + 53.4), rod('x', Y(y), WHEEL, 19, off + 53.4, off + 60.6), rod('x', Y(y), WHEEL, 25, off + 60.6, off + 65)], 'turn', POM,
                  cut=[rod('x', Y(y), WHEEL, 11, off + 48, off + 60.5), rod('x', Y(y), WHEEL, 9.5, off + 60, off + 66)], note='runs on the rail 20 x 6')  # fmt: skip
        r = c.buy('Door bearing', g, rod('x', Y(y), WHEEL, 11, off + 53.5, off + 60.5, 4), 'bearing 608')
        c.hold(r, e, 'pressed in')
        d = c.add('Door axle', g, [rod('x', Y(y), WHEEL, 6, off + 60.5, off + 67), rod('x', Y(y), WHEEL, 4, off + 51.5, off + 60.5)], 'turn', ST)  # fmt: skip
        c.screw('M5', 16, (off + 73, Y(y), WHEEL), (-1, 0, 0), [p, d])
        c.hold(r, d, 'between the shoulder of the axle and a ring')
        n = c.buy('Door axle ring', g, rod('x', Y(y), WHEEL, 5.8, off + 52.7, off + 53.5, 3.8), 'retaining ring 8')
        c.hold(n, d, 'snaps into its groove')
        t = c.add('Door peg', g, rod('z', off + 57, Y(y), 9, 900, 918), 'turn', POM)
        i = c.buy('Peg nut', g, rod('z', off + 57, Y(y), 3, 890, 900), 'rivet nut M4')
        c.names[F['head rail']]['cut'].append(rod('z', off + 57, Y(y), 3, 897, 900.1))
        c.hold(i, F['head rail'], 'squeezed into its hole of 6 mm')
        c.screw('M4', 20, (off + 57, Y(y), 918), (0, 0, -1), [t, i], sink=6)
    # its key. The bar is also what a hand pushes
    top = LOCK_Z + 183.7 - 1.5
    h = c.add(f'Door {k} key bar', g, X(67, 82, a, a + 38, 250, top), 'bar', AL, note='flat bar, also the handle')
    for z in (280, 400):
        i = c.buy('Door nut', g, rod('x', Y(a + 10), z, 3.4, off + 54, off + 67), 'rivet nut M5')
        c.names[F['front stile']]['cut'].append(rod('x', Y(a + 10), z, 3.5, off + 64, off + 67.1))
        c.hold(i, F['front stile'], 'squeezed into its hole of 7 mm')
        c.screw('M5', 20, (off + 82, Y(a + 10), z), (-1, 0, 0), [h, i], sink=5)
    m, u = a - 26 + 0.0, off + 74.5
    pins = [(Y(m + 41), u - 4.5), (Y(m + 57), u + 4.5)]
    e = c.buy(f'Door {k} key', g, [X(69.65, 79.35, m - 11.4, m + 16, top - 1.5, top + 4.5), X(67, 82, m + 16, m + 60.1, top, top + 3)], 'lock key',
              cut=[rod('z', x, y, 1.5, top - 1, top + 4) for y, x in pins], note='ACS-1. Its screws get heads that only turn one way, the holes for the pins are drilled when it is set')  # fmt: skip
    for y in (m + 35, m + 49):
        c.screw('M4', 12, (u, Y(y), top + 3), (0, 0, -1), [e, h])
    for y, x in pins:
        i = c.buy('Key pin', g, rod('z', x, y, 1.5, top - 7, top + 3), 'dowel pin 3x10')
        c.names[h]['cut'].append(rod('z', x, y, 1.5, top - 7.1, top + 0.1))
        c.hold(i, h, 'pressed in')
    r = c.add(f'Door {k} lip', g, X(67, 79, b - 20, b, -20, 878), 'bar', AL, note='flat bar 20 x 12. It narrows the gap between the two doors')  # fmt: skip
    for z in (20, 440, 850):
        i = c.buy('Door nut', g, rod('x', Y(b - 10), z, 3, off + 57, off + 67), 'rivet nut M4')
        c.names[F['rear stile']]['cut'].append(rod('x', Y(b - 10), z, 3, off + 64, off + 67.1))
        c.hold(i, F['rear stile'], 'squeezed into its hole of 6 mm')
        c.screw('M4', 16, (off + 79, Y(b - 10), z), (-1, 0, 0), [r, i], sink=4)
    c.hold(q, 'Door rail' if k == 1 else 'Door rail 2', 'stands on it with two wheels')
    c.axis(g, g, 'base', 'slide', (0, 1, 0), (0, 0, 0), *((0, OPEN) if s > 0 else (-OPEN, 0)), 0, 'none', 1.0, 'opened by a person while the lock allows it', speed=400, accel=800)  # fmt: skip


def housing(c):
    """Closed all round and down to the floor. Two doors at the side of the operator and a hatch in the back, each with its own lock."""
    g = 'base'
    x0, x1, y0, y1, z0, z1 = HOUSE
    end, foot, top = z1 + 40, -DOWN + 8, z1 + 40
    tube = 'square tube 40 x 40 x 3'

    def pipe(name, x, y, z, along, note=tube):
        w = [list(x), list(y), list(z)]
        for i in range(3):
            w[i] = [w[i][0] - 1, w[i][1] + 1] if 'xyz'[i] == along else [w[i][0] + 3, w[i][1] - 3]
        return c.add(name, g, box(*x, *y, *z), 'bar', ST, cut=[box(*w[0], *w[1], *w[2])], note=note)

    mids = (y0 + 20, 1830, 2960, y1 - 20)
    left, right = [], []
    for y in mids:
        q = pipe('House post', (x0 - 40, x0), (y - 20, y + 20), (foot, z1), 'z')
        p = c.add('House foot', g, box(x0 - 90, x0, y - 30, y + 30, -DOWN, foot), 'mill', ST, note='flat bar 60 x 8')
        c.through(p, 'M8', 'z', [(x0 - 65, y - 15), (x0 - 65, y + 15)], -DOWN - 1, foot + 1)
        c.hold(p, 'floor', 'two anchors M8')
        c.hold(q, p, 'welded')
        left.append(q)
    for y in (mids[0], mids[-1]):
        q = pipe('House post', (x1, x1 + 40), (y - 20, y + 20), (foot, z1 - 40), 'z')
        s = 1 if y == mids[0] else -1  # its anchors stand beside the rail
        p = c.add(
            'House foot',
            g,
            box(x1 - 50, x1 + 40, *sorted((y - s * 30, y + s * 60)), -DOWN, foot),
            'mill',
            ST,
            note='flat bar 90 x 8',
        )
        c.through(p, 'M8', 'z', [(x1 - 35, y + s * 42), (x1 - 5, y + s * 42)], -DOWN - 1, foot + 1)
        c.hold(p, 'floor', 'two anchors M8')
        c.hold(q, p, 'welded')
        right.append(q)
    beam = pipe('House beam', (x0 - 40, x0), (y0, y1), (z1, end), 'y')
    for q in left:
        c.hold(beam, q, 'welded')
    # two doors hang on nothing, but the roof and their guides rest on this one, and no post stands between the doors
    high = pipe('House beam', (x1, x1 + 40), (y0, y1), (z1 - 40, end), 'y', 'tube 80 x 40 x 3')
    for q in right:
        c.hold(high, q, 'welded')
    cross = []
    for y in mids:
        b = pipe('House cross beam', (x0, x1), (y - 20, y + 20), (z1, end), 'x')
        for x, s, on in ((x0, 1, beam), (x1, -1, high)):
            p = c.add('Cross plug', g, box(*sorted((x, x + s * 15)), y - 16.9, y + 16.9, z1 + 3.1, end - 3.1), 'mill', ST, note='two threads M6 right through')  # fmt: skip
            c.hold(p, b, 'welded into its end')
            for z in (z1 + 11, end - 11):
                c.screw('M6', 16, (x - s * 3, y, z), (s, 0, 0), [on, p], sink=0)
                c.names[on]['cut'].append(
                    rod('x', y, z, 6, *sorted((x - s * 36, x - s * 41)))
                )  # its head lies inside the tube
        cross.append(b)
    low = -470.0
    foots = [pipe('House rail', (x0 - 40, x0), (a + 20, b - 20), (low, low + 40), 'y') for a, b in zip(mids, mids[1:])]
    for r, q in zip(foots, left[1:]):
        c.hold(r, q, 'welded')
    ends = {}
    for name, y, q, p in (('front', y0, left[0], right[0]), ('back', y1 - 40, left[-1], right[-1])):
        r = pipe('House rail', (x0, x1), (y, y + 40), (low, low + 40), 'x')
        c.hold(r, q, 'welded')
        c.hold(r, p, 'welded')
        ends[name] = r
    a, b, z_lo, z_hi = HATCH
    # the two tubes at the hatch carry its hinge and its lock
    over = pipe('Hatch rail', (x0, x1), (y1 - 40, y1), (z_hi + 10, z_hi + 50), 'x')
    under = pipe('Hatch rail', (x0, x1), (y1 - 40, y1), (z_lo - 135, z_lo - 95), 'x')
    for r in (over, under):
        c.hold(r, left[-1], 'welded')
        c.hold(r, right[-1], 'welded')

    # walls of 1.5 mm, screwed on the frame from inside or with their screws outside. They end 20 mm over the floor
    heights = (-400.0, -130.0, 140.0, 410.0, 680.0, 890.0)
    bottom, lip = low + 10, 20.0
    for i, (u, v) in enumerate(((y0, 1830), (1830, 2960), (2960, y1))):
        first, last = left[i], left[i + 1]
        notch = [box(x0 - 1, x0 + 3, *w, z1 - 1, top) for w in ((u - 1, u + (41 if i == 0 else 21)), (v - (41 if i == 2 else 21), v + 1))]  # fmt: skip
        if i != 1:  # the ends of the tubes across
            w = (u - 1, u + 41) if i == 0 else (v - 41, v + 1)
            for z in (low, *(() if i == 0 else (z_lo - 135, z_hi + 10))):
                notch.append(box(x0 - 1, x0 + 3, *w, z - 1, z + 41))
        q = c.add('Housing left', g, box(x0, x0 + 1.5, u + 0.5, v - 0.5, bottom, z1 + lip), 'sheet', ST, cut=notch, note='felt at the edges')  # fmt: skip
        on = [(p, (x0, y, z), (-1, 0, 0)) for p, y in ((first, u + 10 + 10 * (i == 0)), (last, v - 10 - 10 * (i == 2))) for z in (heights if p != left[-1] else (*heights[:2], 195.0, *heights[3:]))]  # fmt: skip
        on += [(beam, (x0, y, z1 + 10), (-1, 0, 0)) for y in spread(u + 200, v - 200, 3)]
        on += [(foots[i], (x0, y, low + 25), (-1, 0, 0)) for y in spread(u + 200, v - 200, 3)]
        wall(c, 'left', q, 1.5, on)
    for name, y, way, posts in (('front', y0, 1, (left[0], right[0])), ('back', y1, -1, (left[-1], right[-1]))):
        cut = [box(a, b, y1 - 1, y1 + 2.5, z_lo, z_hi)] if name == 'back' else []
        q = c.add(f'Housing {name}', g, box(x0 - 40, x1 + 40, *sorted((y, y - 1.5 * way)), bottom, z1 + lip), 'sheet', ST, cut=cut, note='felt at the edges')  # fmt: skip
        on = [(p, (x, y, z), (0, way, 0)) for p, x in zip(posts, (x0 - 20, x1 + 20)) for z in heights[:5]]
        on += [(cross[0 if name == 'front' else -1], (x, y, z1 + 10), (0, way, 0)) for x in (-500, -70, 360)]
        on += [(ends[name], (x, y, low + 25), (0, way, 0)) for x in (-500, -70, 360)]
        if name == 'back':
            on += [(over, (x, y, z_hi + 38), (0, way, 0)) for x in (-500, 0, 400)]
            on += [(under, (x, y, z_lo - 115), (0, way, 0)) for x in (-500, -150, 400)]
        wall(c, name, q, 1.5, on)
    for u, v in ((y0, 1830), (1830, 2960), (2960, y1)):
        q = c.add('Housing roof', g, box(x0 - 40, x1 + 40, u + 0.5, v - 0.5, top, top + 1.5), 'sheet', ST, note='felt at the edges')  # fmt: skip
        on = [(p, (x, y, top), (0, 0, -1)) for p, x in ((beam, x0 - 20), (high, x1 + 20)) for y in spread(u + 150, v - 150, 4)]  # fmt: skip
        on += [(cross[i], (x, y, top), (0, 0, -1)) for i, m in enumerate(mids) for y in [u + 10 if abs(m - u) < 21 else v - 10 if abs(m - v) < 21 else 0] if y for x in (-500, -70, 360)]  # fmt: skip
        wall(c, 'roof', q, 1.5, on)

    # the sill carries both doors on two rails and closes the way below them
    sill = pipe('Door sill', (x1 + 40, x1 + 120), (y0, y1), (-172, -132), 'y', 'tube 80 x 40 x 3, flat')
    for p, y in zip(right, (mids[0], mids[-1])):
        for u in (-8, 8):
            i = c.buy('Sill nut', g, rod('x', y + u, -152, 4.4, x1 + 40, x1 + 54), 'rivet nut M6')
            c.names[sill]['cut'].append(rod('x', y + u, -152, 4.5, x1 + 39.9, x1 + 44))
            c.hold(i, sill, 'squeezed into its hole of 9 mm')
            c.screw('M6', 50, (x1, y + u, -152), (1, 0, 0), [p, i])
    for y in (mids[0] + 400, MIDDLE, mids[-1] - 400):
        q = pipe('Sill post', (x1 + 60, x1 + 100), (y - 20, y + 20), (foot, -172), 'z')
        p = c.add(
            'House foot', g, box(x1 + 60, x1 + 150, y - 30, y + 30, -DOWN, foot), 'mill', ST, note='flat bar 60 x 8'
        )
        c.through(p, 'M8', 'z', [(x1 + 125, y - 15), (x1 + 125, y + 15)], -DOWN - 1, foot + 1)
        c.hold(p, 'floor', 'two anchors M8')
        c.hold(q, p, 'welded')
        c.hold(q, sill, 'welded')
    for i, (u, v) in enumerate(((y0 + 41, MIDDLE), (MIDDLE, y1 - 41))):
        q = c.add('Sill apron', g, box(x1 + 38.5, x1 + 40, u + 0.5, v - 0.5, bottom, -134), 'sheet', ST, note='felt at the lower edge. Nobody reaches in under the doors')  # fmt: skip
        c.rivets('Rivets apron', g, q, sill, 'x', [(y, -152) for y in spread(u + 60, v - 60, 9)], x1 + 38.5, 1, 4.5)  # fmt: skip
    for k, x in ((1, x1 + 54), (2, x1 + 94)):
        r = c.add('Door rail', g, box(x, x + 6, 760, 2 * MIDDLE - 760, -132, -112), 'bar', ST, note='flat bar 20 x 6 on its edge. Chips fall off it')  # fmt: skip
        c.hold(r, sill, 'welded')
        q = c.add('Door guide', g, box(x - 9.5, x + 15.5, y0, y1, 905, 930), 'bar', AL, cut=[box(x - 7.5, x + 13.5, y0 - 1, y1 + 1, 904, 928)], note='U 25 x 25 x 2')  # fmt: skip
        for y in BRACKETS:
            c.screw('M4', 8, (x + 3, y, 928), (0, 0, 1), [q, f'Guide bracket{"" if y == BRACKETS[0] else f" {BRACKETS.index(y) + 1}"}'])  # fmt: skip
        s = 1 if k == 1 else -1
        for y, w in ((823, -1), (3935.5, 1)):  # its ways end at rubber, not in the lock
            y, w = (y, w) if s > 0 else (2 * MIDDLE - y, -w)
            p = c.add('Door stop', g, box(x + 10, x + 20, *sorted((y, y + w * 20)), -132, -97), 'bar', ST)
            c.hold(p, sill, 'welded')
            i = c.buy('Stop pad', g, box(x + 10, x + 20, *sorted((y, y - w * 5)), -114, -97), 'rubber pad')
            c.hold(i, p, 'glued')
    for y in BRACKETS:
        q = c.add('Guide bracket', g, box(x1 + 40, x1 + 112, y - 15, y + 15, 930, 936), 'bar', ST, note='flat bar 30 x 6')  # fmt: skip
        c.hold(q, high, 'welded')
    for u, v in ((y0, MIDDLE), (MIDDLE, y1)):
        q = c.add('Guide cover', g, box(x1 + 40.5, x1 + 112, u, v, 936, 937.5), 'sheet', SHEET, note='closes the gap above the doors')  # fmt: skip
        for i, y in enumerate(BRACKETS):
            for w in (-9, 9):
                if u < y + w < v:
                    c.screw('M4', 8, (x1 + 77, y + w, 937.5), (0, 0, -1), [q, f'Guide bracket{"" if i == 0 else f" {i + 1}"}'])  # fmt: skip
    # the edge of each closed door lies behind a strip at its post
    p2 = pipe('Door post', (x1 + 40, x1 + 80), (y1 - 40, y1), (-132, 905), 'z')
    c.hold(p2, right[-1], 'welded')
    c.hold(p2, sill, 'welded')
    for k, (post, face, s) in enumerate(((right[0], x1 + 40, 1), (p2, x1 + 80, -1)), 1):
        door_lock(c, k, post, face, s)
        Y = lambda y: y if s > 0 else 2 * MIDDLE - y  # noqa: B023, E731
        q = c.add('Door strip', g, box(face, face + 2, *sorted((Y(700), Y(794))), -120, 900), 'sheet', ST, cut=[box(face - 1, face + 3, *sorted((Y(699), Y(738))), LOCK_Z - 8, LOCK_Z + 196)])  # fmt: skip
        wall(c, 'strip', q, 2, [(post, (face, Y(712), z), (-1, 0, 0)) for z in (-90, 90, 225, 480, 680, 860)])
        door(c, k, s)

    hatch(c, over, under)
    trays(c)
    chain(c)
    # valves and buttons
    for y in (2185, 2375):
        q = c.add('Valve block', g, box(-747, x0, y - 12, y + 12, -400, -300), 'mill', AL)
        for z in (-385, -315):
            c.screw('M5', 25, (x0 + 1.5, y, z), (-1, 0, 0), ['Housing left 2', q])
        c.hold('Air valves', q, 'two M4')
    c.held = [h for h in c.held if not (h['part'] == 'Air valves' and h['by'] == 'Supply tray')]
    cable_entry(c, 'Housing left 2', Place((x0, 2600, -330), '+y', '+z', '-x'), 120, 3, 1.5)
    # suction, water and air come in here and go straight into their tray
    c.names['Housing left 2']['cut'].append(rod('x', 2505, 221.5, 35, x0 - 1, x0 + 2.5))
    c.names['Housing left 2']['note'] += '. Edge strip round the hole of 70 mm for the hoses'
    buttons(c)


def hatch(c, over, under):
    """Hood over the end of a long bar. It hangs on two hinges at its upper edge, its lock lies below."""
    g, y = 'base', HOUSE[3] + 1.5
    a, b, low, top = HATCH
    a, b, low, top, e = a - 15, b + 15, low - 15, top + 15, y + TAIL
    q = c.add('Hatch', 'Hatch', box(a, b, y + 0.5, e, low, top), 'sheet', ST, cut=[box(a + 1.5, b - 1.5, y - 1, e - 1.5, low + 1.5, top - 1.5)], note='folded, corners riveted, a rubber edge towards the wall')  # fmt: skip
    for x in (-220, 220):
        s = c.buy('Hatch hinge', g, box(x - 60, x + 60, y, y + 2, top + 1, top + 13), 'hatch hinge')
        w = c.add('Hatch hinge leaf', 'Hatch', box(x - 60, x + 60, y + 2.2, y + 15, top, top + 2), 'buy', ST, kg=0.02, note='the other leaf of the same hinge')  # fmt: skip
        for u in (x - 45, x + 45):
            i = c.buy('Hinge nut', g, rod('y', u, top + 7, 3, y - 11.5, y - 1.5), 'rivet nut M4')
            c.names[over]['cut'].append(rod('y', u, top + 7, 3, y - 5, y - 1.4))
            c.hold(i, over, 'squeezed into its hole of 6 mm')
            c.screw('M4', 12, (u, y + 2, top + 7), (0, -1, 0), [s, 'Housing back', i])
        c.rivets('Rivets hinge', 'Hatch', w, q, 'z', [(u, y + 9) for u in (x - 45, x, x + 45)], top + 2, -1, 3.5)
        c.hold(w, s, 'turns on the wire of the hinge')
    base, mid = low - 71, 0.0
    k = Place((mid + 183.7, y + 26, base), '-x', '+y', '+z')
    plate = [
        box(mid + 29, mid + 183.7, y, y + 47, base - 8, base + 0.1),
        box(mid + 29, mid + 183.7, y, y + 8, base - 50, base - 8),
    ]
    arm = [
        box(mid - 20, mid + 20, y + 26, y + 72, low - 10, low),
        box(mid - 20, mid + 20, y + 64, y + 72, base + 4, low - 10),
    ]
    kit.hatch_lock(c, 'Hatch lock', k, g, plate, under, ST, None, 'Hatch', 38, ('Hatch key arm', arm, 12))
    c.names['Hatch lock'].update(item='guard lock', material='guard lock')
    c.held = [h for h in c.held if h['part'] != 'Hatch lock plate']
    for x in (mid + 50, mid + 160):
        i = c.buy('Lock nut', g, rod('y', x, base - 29, 4.4, y - 15.5, y - 1.5), 'rivet nut M6')
        c.names[under]['cut'].append(rod('y', x, base - 29, 4.5, y - 5, y - 1.4))
        c.hold(i, under, 'squeezed into its hole of 9 mm')
        c.screw('M6', 20, (x, y + 8, base - 29), (0, -1, 0), ['Hatch lock plate', 'Housing back', i])
    for x in (mid - 12, mid + 12):
        i = c.buy('Arm nut', 'Hatch', rod('z', x, y + 45, 3.5, low + 1.5, low + 5.5), 'lock nut M4')
        c.screw('M4', 16, (x, y + 45, low - 10), (0, 0, 1), ['Hatch key arm', q, i])
        c.hold(i, q, 'pulled against it')
    c.axis('Hatch', 'Hatch', g, 'turn', (1, 0, 0), (0, y + 2, top), 0, 100, 0, 'none', 1.0, 'opened by a person while the lock allows it', speed=90, accel=200)  # fmt: skip


def trays(c):
    """Four trays below the bed, one set for aluminium and one for steel. The rim at the back has a notch: each set presses the other one of two switches."""
    g = 'base'
    x = RAILS[0] + 58.0
    for i, (a, b) in enumerate(zip(POSTS, POSTS[1:])):
        angles = []
        for s, y, n in ((1, a + 50, i + 1), (-1, b - 50, i + 2)):
            q = c.add('Tray angle', g, [box(RAILS[0] - 50, RAILS[1] + 50, *sorted((y, y + s * 25)), -113, -110), box(RAILS[0] - 50, RAILS[1] + 50, *sorted((y, y + s * 3)), -135, -113)], 'bar', ST, note='angle 25 x 25 x 3')  # fmt: skip
            c.hold(q, 'Post' if n == 1 else f'Post {n}', 'welded')
            c.hold(q, f'Post {n + 5}', 'welded')
            angles.append(q)
        spots = a + 61.9, a + 85.9
        cut = [
            box(x + 1, RAILS[1] - 61, a + 53, b - 53, -109, -49),
            box(x - 1, x + 2, spots[1] - 12, spots[1] + 12, -66, -49),
        ]
        t = c.add('Chip tray', g, box(x, RAILS[1] - 60, a + 52, b - 52, -110, -50), 'sheet', ST, cut=cut,
                  note='of the set for aluminium. The set for steel has its notch 24 mm nearer to the front of the mill')  # fmt: skip
        for q in angles:
            c.hold(t, q, 'slides on it, comes out below the bed when its door is open')
        k = c.add('Tray switch block', g, box(x - 13, x - 0.5, a + 50, a + 98, -110, -60), 'mill', AL, note='the tray stops at it')  # fmt: skip
        for w in (8, 19):
            c.screw('M4', 12, (x - 7, a + 50 + w, -113), (0, 0, 1), [angles[0], k])
        nr = sum(p['base'] == 'Chip tray' for p in c.parts)
        for i, (y, metal) in enumerate(zip(spots, ('aluminium', 'steel'))):
            n = c.buy(f'Tray {nr} code {i + 1}', g, box(x - 12.7, x - 2.5, y - 9.9, y + 9.9, -60, -53.6), 'micro switch', note=f'pressed by a tray for {metal}')  # fmt: skip
            c.hold(n, k, 'two M2 x 10 through its body')


def chain(c):
    """Two trays over each other for all that goes to the bridge: the cable chain below, the hoses above. Both are clamped in the middle of the way, so only the rear half needs a tray.

    Where the clamps stand and how far the bends go is in inputs/cell_chains.csv and data/loops.csv."""
    g, r = 'base', RAILS[0] - 50
    lower, upper = [], []
    for y, by in ((2880, 'Post 3'), (3460, 'Post 4'), (3990, 'Post 5')):
        q = c.add('Tray arm', g, box(-692, r, y - 5, y + 5, -33, -3), 'bar', ST, note='flat bar 30 x 10 on its edge')
        c.hold(q, by, 'welded')
        lower.append((y, q))
    for y, by in ((2960, 'House post 3'), (4072, 'House post 4')):
        q = c.add(
            'Hose arm',
            g,
            box(-700, -620, y - 10, y + 10, 191, 197),
            'bar',
            ST,
            note='flat bar 20 x 6. It passes through a slot of the housing',
        )
        c.hold(q, by, 'welded')
        for sheet in ('Housing left 2', 'Housing left 3'):
            if y - 11 < c.names[sheet]['hi'][1] and y + 11 > c.names[sheet]['lo'][1]:
                c.names[sheet]['cut'].append(box(-701, -697, y - 11, y + 11, 190, 198))
        upper.append((y, q))
    tub = lambda x0, x1, a, b, z: [
        box(x0, x1, a, b, z, z + 1.5),
        box(x0, x0 + 1.5, a, b, z + 1.5, z + 20),
        box(x1 - 1.5, x1, a, b, z + 1.5, z + 20),
    ]  # noqa: E731
    for name, x1, z, arms, ends in (
        ('Chain tray', -612, -3, lower, ((2560, 3200), (3200, 4060))),
        ('Hose tray', -622, 197, upper, ((2560, 4105),)),
    ):
        for a, b in ends:
            q = c.add(name, g, tub(-692, x1, a, b, z), 'sheet', ST)
            for y, on in arms:
                if a < y < b:
                    c.hold(q, on, 'welded')


def buttons(c):
    """The buttons in boxes of their own: four on the roof between the doors, three beside the hatch. Whoever shuts the hatch confirms it there."""
    g = 'base'
    x, y, z = HOUSE[1] - 40, HOUSE[3], HOUSE[5] + 40
    doors = ('Stop button', 'Reset button', 'Open button', 'Open button 2')
    back = ('Stop button 2', 'Seen button', 'Open button 3')
    for i, name in enumerate((*doors, *back)):
        if name in doors:
            v = MIDDLE - 148 + 76 * i
            q = c.buy(name, g, box(x - 68, x, v, v + 68, z + 1.5, z + 54.5), 'button box')
            wall_, spots = 'Housing roof 2', [(rod('z', x - 34 + u, v + 34 + u, 3, z - 9, z + 1.5), rod('z', x - 34 + u, v + 34 + u, 3, z - 0.5, z + 2)) for u in (-19, 19)]  # fmt: skip
        else:
            v = 340 + 76 * (i - len(doors))
            q = c.buy(name, g, box(v, v + 68, y + 1.5, y + 54.5, 560, 628), 'button box')
            wall_, spots = 'Housing back', [(rod('y', v + 34 + u, 594 + u, 3, y - 9, y + 1.5), rod('y', v + 34 + u, 594 + u, 3, y - 0.5, y + 2)) for u in (-19, 19)]  # fmt: skip
        for body, hole in spots:
            n = c.buy('Button nut', g, body, 'rivet nut M4')
            c.names[wall_]['cut'].append(hole)
            c.hold(n, wall_, 'squeezed into its hole of 6 mm')
        c.hold(q, wall_, 'two M4 through its floor into two rivet nuts')


def homes(c):
    """One home switch for each side of the bridge: the foot wipes over its lever at the front end. The two marks decide how square the bridge stands, so each one can be set along the way."""
    g = 'base'
    for i, (side, s) in enumerate((('left', -1), ('right', 1))):
        out = SCREWS[i]
        at = lambda a, b, y0, y1, z0, z1: box(
            *sorted((out + s * a, out + s * b)), y0 + FRONT, y1 + FRONT, z0 - DOWN, z1 - DOWN
        )  # noqa: B023, E731
        q = c.add('Y home bracket', g, [at(-16, 26, 300, 336, 690, 694), at(-16, -12, 300, 336, 694, 724)], 'mill', AL)
        for a in (4, 19):
            c.screw('M4', 12, (out + s * a, 318 + FRONT, 694 - DOWN), (0, 0, -1), [q, f'Y drive block {side}'])
        n = c.buy(f'Y home {i + 1}', g, at(-12, -5.6, 309, 328.8, 716.7, 726.9), 'micro switch', note='its lever looks up, its hinge to the middle of the machine')  # fmt: skip
        c.hold(n, q, 'two M2 x 10 through its body')


def bin_code(c):
    """Two bins, one for each metal. A tab on the bin presses one of two switches behind the rack."""
    g = 'base'
    at = lambda a, b, y0, y1, z0, z1: box(a, b, y0 + FRONT, y1 + FRONT, z0 - DOWN, z1 - DOWN)  # noqa: E731
    k = c.add('Bin switch block', g, at(-973, -877, 2001, 2020, 96, 108), 'mill', AL)
    for x in (-967, -925, -883):
        c.screw('M4', 25, (x, 2001 + FRONT, 102 - DOWN), (0, 1, 0), [k, 'Chip rack'])
    for i, (x, metal) in enumerate(((-945, 'aluminium'), (-905, 'steel'))):
        c.names['Chip rack']['cut'].append(at(x - 15, x + 15, 2019, 2027, 108, 126))
        n = c.buy(f'Bin code {i + 1}', g, at(x - 9.9, x + 9.9, 2012.8, 2023, 108, 114.4), 'micro switch', note=f'pressed by the bin for {metal}')  # fmt: skip
        c.hold(n, k, 'two M2 x 10 through its body')
    q = c.add('Chip bin tab', g, at(-955, -935, 2024, 2027, 109, 125), 'sheet', ST, note='on the bin for aluminium. The bin for steel has it 40 mm further to the right')  # fmt: skip
    c.hold(q, 'Chip bin', 'spot welded')


def DISC_AT(w):
    """Place of a tool in the disc."""
    return head.DISC[0] + head.RING * math.cos(w), head.DISC[1] + head.RING * math.sin(w)


def move(s, d):
    """A shape somewhere else."""
    v = list(s)
    for i in range(3):
        v[1 + i] += d[i]
        v[4 + i] += d[i]
    return tuple(v)


def receiver(c):
    """Takes the infrared light of the touch probe. Seen from the front wall nothing comes between them, wherever the bridge stands, see design/src/cellsight.py. Its size is an assumption."""
    x, y, z = 150.0, HOUSE[2], 720.0
    i = c.buy('Probe', 'base', box(x - 25, x + 25, y, y + 31, z - 25, z + 25), 'receiver of the infrared touch probe')
    c.hold(i, 'Housing front', 'glued with contact glue')


def build():
    kit.HOME = MILL  # the functions of the mill cell read its tables
    c = Cell()
    kit.HOME = HOME
    c.prices |= {r['item']: r for r in kit.table('inputs/prices.csv')}
    kit.HOME = MILL
    beam = bridge(c)
    car, top = head.x_axis(c, beam)
    head.z_axis(c, car, top)
    head_arm(c, top)
    head.magazine(c)
    stop_for_heads(c)
    for p in c.parts:
        p['group'] = 'Bridge' if p['group'] == 'base' else p['group']
    for a in c.axes:
        a['on'] = 'Bridge' if a['on'] == 'base' else a['on']
    c.axis('Y', 'Bridge', 'base', 'slide', (0, 1, 0), (0, 0, 0), BACK, AHEAD, 0, 'M57', 25.0, 'bridge along the bed. Two motors, one on each side', speed=100, accel=800)  # fmt: skip
    bed(c)
    rack(c)
    service(c)
    homes(c)
    bin_code(c)
    housing(c)
    receiver(c)  # last, so that no other part gets a new number
    kit.HOME = HOME
    d = (0.0, -FRONT, DOWN)  # down to the floor
    for p in c.parts:
        p['shapes'], p['cut'] = [move(s, d) for s in p['shapes']], [move(s, d) for s in p['cut']]
        p['lo'], p['hi'] = ([v + e for v, e in zip(p[k], d)] for k in ('lo', 'hi'))
    for s in c.screws:
        s['at'] = [round(v + e, 3) for v, e in zip(s['at'], d)]
    for a in c.axes:
        if a['kind'] == 'turn':
            a['at'] = ' '.join(f'{float(v) + e:g}' for v, e in zip(a['at'].split(), d))
    return c


if __name__ == '__main__':
    cell = build()
    rows = cell.save()
    print(f'{len(rows)} parts, {len(cell.screws)} screws, {len(cell.axes)} axes, {sum(float(r["kg"]) for r in rows):.0f} kg, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors')  # fmt: skip
