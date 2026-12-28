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
from kit import Cell, box, rod  # noqa: E402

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
TUBES = (1232, 1467, 1702, 1962, 2222, 2482, 2680, 2824, 3180, 3536)
FIRST = 1036.0  # tube in front of the table that carries tool setter and rack
POSTS = (1030, 1950, 2880, 3460, 4000)
# posts with a cross tube for tall blanks, which stand below the table once its last two plates are out
PIT = (2880, 3460)
SETTER = (-300.0, 1105.0)
RACK_Y, RACK_Z = YS + BACK, 440.0  # spindle and height of its nose when it takes an angle head
# the spindle and its nozzle pass between the cones of two neighbours
HEADS = tuple(-214.0 + 74.0 * i for i in range(8))
HOUSE = (-700.0, 560.0, 690.0, 4110.0, -130.0, 920.0)
HATCH = (-335.0, 335.0, 250.0, 460.0)  # opening in the back wall for long blanks and bars: x and z
TAIL = 120.0  # so far the end of a bar of 3 m stands out of the wall, in a hood that closes over it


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
    a = c.add('Chain arm', g, [box(-680, -545, 2640, 2700, 273, 281), box(-688, -680, 2640, 2700, 118, 281)], 'mill', AL)  # fmt: skip
    for x in (-560, -550):
        c.screw('M5', 20, (x, 2650 if x == -560 else 2690, 281), (0, 0, -1), [a, 'Foot left'], sink=0)
    x = c.buy('X cable chain', g, box(-425, 385, 2625, 2690, 682, 752), 'cable chain 1 m')
    c.hold(x, beam, 'clipped into its tray')
    return beam


def stop_for_heads(c):
    """An angle head must not turn with the spindle. Its pin enters this block beside the nose."""
    b = c.add('Head stop', 'Z', [box(10, 46, YS + 41, YS + 57, NOSE + 6, NOSE + 47), box(32, 46, YS + 34, YS + 49.5, NOSE + 6, NOSE + 50)], 'mill', ST,
              cut=[rod('z', 25, YS + 49, 4.05, NOSE + 5, NOSE + 24), rod('z', 39, YS + 41.5, 4.6, NOSE + 5, NOSE + 30)], note='hole 8 mm for the pin of an angle head')  # fmt: skip
    c.screw('M5', 32, (39, YS + 41.5, NOSE + 30), (0, 0, 1), [b, 'Spindle clamp'], sink=0)
    c.hold(b, 'Spindle clamp', 'and a pin of 4 mm')


def bed(c):
    """Two filled steel beams on posts, tubes across, and a table of five plates."""
    g = 'base'
    sides = []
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
            c.hold(q, b, 'welded')
        s_ = c.add(f'Y rail seat {name}', g, box(r - 20, r + 20, 984, 4048, 206, 218), 'bar', ST, note='flat bar 40 x 12')  # fmt: skip
        c.hold(s_, b, 'glued with epoxy while it is set level')
        q = c.buy(f'Y rail {name}', g, box(r - 10, r + 10, 986, 4046, 218, 235.5), 'rail HGR20 3 m')
        for k in range(51):
            c.screw('M5', 30, (r, 1016 + 60 * k, 235.5), (0, 0, -1), [q, s_, b], sink=9)
        # drive
        at = lambda a, b_, y0, y1, z0, z1: box(face + out * a, face + out * b_, y0, y1, z0, z1)
        d = c.add(f'Y drive block {name}', g, at(0, 72, 980, 1062, 130, 210), 'mill', AL,
                  cut=[box(s - 26, s + 26, 988, 1032, 144, 196), at(40, 73, 988, 1032, 144, 196), rod('y', s, 170, 19.2, 979, 989), rod('y', s, 170, 20, 1031, 1063)])  # fmt: skip
        for y in (984, 1054):
            for z in (136, 204):
                c.screw('M6', 45, (face + out * 72, y, z), (-out, 0, 0), [d, b], sink=36)
        m = c.buy(f'Y motor {name}', g, [box(s - 28.2, s + 28.2, 905, 980, 141.8, 198.2), rod('y', s, 170, 4, 980, 998)], 'M57')  # fmt: skip
        for a in (-23.57, 23.57):
            for z in (-23.57, 23.57):
                c.screw('M5', 16, (s + a, 988, 170 + z), (0, -1, 0), [d, m])
        q = c.buy(f'Y coupling {name}', g, rod('y', s, 170, 15, 990, 1026, 8.55), 'coupling 8 to 15')
        c.hold(q, m, 'clamped on the shaft')
        w = c.buy(f'Y screw {name}', g, [rod('y', s, 170, 8.5, 1006, 1064), rod('y', s, 170, 12.5, 1064, 3958), rod('y', s, 170, 7.5, 3958, 3982)], 'ball screw 2525 3 m')  # fmt: skip
        for y in (1034, 1047):
            p = c.buy('Y bearing', g, rod('y', s, 170, 20, y, y + 12, 8.5), 'bearing 7203 pair')
            c.hold(p, d, 'pressed in')
            c.hold(w, p, 'shoulder and nut')
        e = c.add(f'Y end block {name}', g, at(0, 66, 3960, 3984, 145, 195), 'mill', AL, cut=[rod('y', s, 170, 17.5, 3959, 3985)])  # fmt: skip
        for z in (150.5, 189.5):
            c.screw('M6', 45, (face + out * 66, 3972, z), (-out, 0, 0), [e, b], sink=30)
        p = c.buy('Y end bearing', g, rod('y', s, 170, 17.5, 3966, 3977, 7.5), 'bearing 6202')
        c.hold(p, e, 'pressed in')
        for y0, y1, y2 in ((976, 986, 989), (4056, 4046, 4041.5)):
            p = c.add('End stop', g, box(r - out * 25, r - out * 45, y0, y1, 206, 268), 'bar', ST)
            c.hold(p, b, 'welded')
            q = c.buy('Stop pad', g, box(r - out * 27, r - out * 43, y1, y2, 250, 266), 'rubber pad')
            c.hold(q, p, 'glued')
        sides.append(b)
        for y in POSTS:
            p = c.add('Post', g, box(r - 50, r + 50, y - 50, y + 50, -450, 6), 'bar', ST, cut=[box(r - 45, r + 45, y - 45, y + 45, -451, 7)], note='tube 100 x 100 x 5')  # fmt: skip
            c.hold(p, b, 'welded')
            q = c.add('Post plate', g, box(r - 60, r + 60, y - 60, y + 60, -462, -450), 'sheet', ST)
            c.hold(q, p, 'welded')
            v = c.buy('Levelling foot', g, rod('z', r, y, 30, -480, -462), 'levelling foot M16')
            c.hold(v, q, 'thread')
            c.hold(v, 'floor', 'stands on it')
        for y0, y1 in zip(POSTS, POSTS[1:]):
            q = c.add('Lower bar', g, box(r - 25, r + 25, y0 + 50, y1 - 50, -400, -350), 'bar', ST, cut=[box(r - 21, r + 21, y0 + 49, y1 - 49, -396, -354)], note='tube 50 x 50 x 4')  # fmt: skip
            c.hold(q, p, 'welded')
    inner = (RAILS[0] + 50, RAILS[1] - 50)
    for y in POSTS:
        q = c.add('Lower cross bar', g, box(*inner, y - 25, y + 25, -400, -350), 'bar', ST, cut=[box(inner[0] - 1, inner[1] + 1, y - 21, y + 21, -396, -354)])  # fmt: skip
        c.hold(q, 'Post', 'welded')
    for y in PIT:
        q = c.add('Pit tube', g, box(*inner, y - 40, y + 40, -80, 0), 'bar', ST, cut=[box(inner[0] - 1, inner[1] + 1, y - 34, y + 34, -74, -6)],
                  note='tube 80 x 80 x 6. Tall blanks stand on these two, on loose bars and spacers of 50 and 100 mm')  # fmt: skip
        c.hold(q, 'Post', 'welded')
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
        t = c.add('Table plate', g, box(-320, 310, y0 + 0.5, y1 - 0.5, 238, TABLE), 'mill', AL,
                  note='threads M8 every 40 mm. The mill faces its own table when everything is screwed down' + (', lifts out for tall blanks' if k > 2 else ''))  # fmt: skip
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
        plate = 1 + max(k for k, (y0, _, _) in enumerate(PLATES) if y0 < y - half / 2)
        for k in (0, 1):
            x0 = size['left'] + k * size['strip_long']
            q = c.add('Bed strip', g, box(x0 + 0.1, x0 + size['strip_long'] - 0.1, y - half, y + half, TABLE, top), 'mill', AL,
                      note=f'grooves and threads M5 every {size["raster"]:g} mm on both sides, not drawn. Two pins of 5 mm bring it back to its place')  # fmt: skip
            for x in (80, 200, 320) if k == 0 else (40, 160, 280):
                c.screw('M8', 30, (x0 + x, y, top), (0, 0, -1), [q, 'Table plate' if plate == 1 else f'Table plate {plate}'], sink=8.5)  # fmt: skip
    for x in (-384.5, 344.0):
        q = c.add('Chip wall', g, box(x, x + 1.5, 1182, 3602, 238, 340), 'sheet', ST, note='folded at its foot')
        c.hold(q, 'Table tube', 'two screws M4 in every second tube')
    for y0, y1 in ((1084, 1898), (2002, 2828), (2932, 3408), (3512, 3948)):
        q = c.add('Chip tray', g, box(-390, 350, y0, y1, -110, -50), 'sheet', ST, cut=[box(-389, 349, y0 + 1, y1 - 1, -109, -49)])  # fmt: skip
        c.hold(q, 'Post', 'slides on two angles, comes out below the doors')
    return sides


def rack(c):
    """Comb at the front for eight angle heads, and the tool setter."""
    g = 'base'
    z = RACK_Z - 36
    comb = c.add('Rack comb', g, box(HEADS[0] - 40, HEADS[-1] + 40, 905, 990, z, z + 8), 'mill', AL, cut=[box(x - 22.2, x + 22.2, 930, 991, z - 1, z + 9) for x in HEADS],
                 note='each fork holds an angle head in the grooves of its body')  # fmt: skip
    for x0, x1, foot in ((HEADS[0] - 40, HEADS[0] - 28, -1), (HEADS[-1] + 28, HEADS[-1] + 40, 1)):
        a, b = sorted((x0 if foot < 0 else x1, (x0 if foot < 0 else x1) + foot * 4))
        lo, hi = (x0 + 0.0, x1 + 25.0) if foot < 0 else (x0 - 25.0, x1 + 0.0)
        u = c.add('Rack upright', g, [box(x0, x1, 905, 1062, 248, z), box(lo, hi, 996, 1062, 238, 248)], 'mill', AL)
        for y in (915, 978):
            c.screw('M5', 25, ((x0 + x1) / 2, y, z + 8), (0, 0, -1), [comb, u], sink=0)
        mid = (x1 + 13) if foot < 0 else (x0 - 13)
        for y in (1006, 1052):
            c.screw('M5', 18, (mid, y, 248), (0, 0, -1), [u, 'Front tube'], sink=0)
    x, y = SETTER
    q = c.add('Setter post', g, [box(x - 7, x + 4, y - 9, y + 9, 248, 292), box(x - 7, x + 4, 1042, y + 9, 238, 248)], 'mill', AL)  # fmt: skip
    c.screw('M5', 18, (x - 1.5, 1056, 248), (0, 0, -1), [q, 'Front tube'], sink=0)
    k = c.buy('Tool setter', g, [box(x - 7, x + 4, y - 9, y + 9, 292, 304), rod('z', x, y, 3.5, 304, 310)], 'tool setter')  # fmt: skip
    for d in (-6, 6):
        c.screw('M3', 20, (x - 4, y + d, 304), (0, 0, -1), [k, q], sink=2)


def service(c):
    """Air, water, suction and cabinet of the mill cell, on the floor at the left side."""
    t = Cell()
    t.names['x'] = None
    head.supply(t, 'Supply tray')
    keep = {p['name'] for p in t.parts if not p['name'].startswith(('Housing', 'Pallet', 'Chip hatch', 'Chip lock', 'Chip key', 'Cabinet door', 'Hinge', 'Hatch hinge', 'Pivot', 'Door tongue', 'Door nut', 'Rivets door'))}  # fmt: skip
    d = (-5899.0, 0.0, -DOWN)  # so far to the left that the chip bin passes the post of the house when it comes out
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


def housing(c):
    """Closed all round. Two doors at the side of the operator, each with its own lock."""
    g = 'base'
    x0, x1, y0, y1, z0, z1 = HOUSE
    mids = (y0 + 20, 1830, 2960, y1 - 20)
    for x in (x0 - 40, x1):
        for y in mids if x < 0 else (mids[0], mids[-1]):
            q = c.add('House post', g, box(x, x + 40, y - 20, y + 20, -480, z1), 'bar', ST, cut=[box(x + 3, x + 37, y - 17, y + 17, -481, z1 + 1)], note='tube 40 x 40 x 3')  # fmt: skip
            c.hold(q, 'floor', 'plate and anchor')
        b = c.add('House beam', g, box(x, x + 40, y0, y1, z1, z1 + 40), 'bar', ST, cut=[box(x + 3, x + 37, y0 - 1, y1 + 1, z1 + 3, z1 + 37)])  # fmt: skip
        c.hold(b, q, 'welded')
    for y in (y0, y1 - 40):
        b = c.add('House cross beam', g, box(x0, x1, y, y + 40, z1, z1 + 40), 'bar', ST, cut=[box(x0 - 1, x1 + 1, y + 3, y + 37, z1 + 3, z1 + 37)])  # fmt: skip
        c.hold(b, 'House beam', 'welded')
    for name, s in (
        ('left', box(x0, x0 + 1.5, y0, y1, z0, z1 - 1.5)),
        ('front', box(x0, x1, y0 - 1.5, y0, z0, z1)),
        ('back', box(x0, x1, y1, y1 + 1.5, z0, z1)),  # with the hatch for long blanks
        ('roof', box(x0, x1, y0, y1, z1 - 1.5, z1)),
        ('sill', box(x1 - 1.5, x1, y0, y1, -20, 250)),
    ):
        q = c.add(f'Housing {name}', g, s, 'sheet', ST, cut=[box(*HATCH[:2], y1 - 1, y1 + 2.5, *HATCH[2:])] if name == 'back' else [], note='sheet 1.5 mm, felt at the edges')  # fmt: skip
        c.hold(q, 'House post', 'screws M4 every 200 mm')
    # The doors open one half of the bed at a time. Whatever is longer than one of them comes in through the back, along the bed.
    a, b, low, top = HATCH
    a, b, low, top, e = a - 15, b + 15, low - 15, top + 15, y1 + 1.5 + TAIL
    q = c.buy('Hatch', g, [box(a, b, e - 1.5, e, low, top), box(a, a + 1.5, y1 + 1.5, e - 1.5, low, top), box(b - 1.5, b, y1 + 1.5, e - 1.5, low, top),
                           box(a + 1.5, b - 1.5, y1 + 1.5, e - 1.5, low, low + 1.5), box(a + 1.5, b - 1.5, y1 + 1.5, e - 1.5, top - 1.5, top)], 'hatch with lock')  # fmt: skip
    c.hold(q, 'Housing back', 'hangs on two hinges at its upper edge, held shut by its lock. Drawn closed')
    rail = c.add('Door rail', g, [box(x1 + 40, x1 + 44, y0, y1, 200, 246), box(x1 + 40, x1 + 80, y0, y1, 196, 200)], 'bar', ST, note='the doors roll on it')  # fmt: skip
    c.hold(rail, 'House post 5', 'screwed')
    for k, (a, b, x) in enumerate(((y0, 2410.0, 46.0), (2390.0, y1, 60.0)), 1):
        q = c.buy(f'Door {k}', f'Door {k}', [box(x1 + x, x1 + x + 6, a + 20, b - 20, 220, 890), *(box(x1 + x, x1 + x + 12, u, u + 20, 220, 890) for u in (a, b - 20))], 'door with lock')  # fmt: skip
        c.hold(q, rail, 'hangs on two rollers, held shut by its lock')
        w = b - a - 60
        c.axis(f'Door {k}', f'Door {k}', g, 'slide', (0, 1, 0), (0, 0, 0), *((0, w) if k == 1 else (-w, 0)), 0, 'none', 1.0, 'opened by a person while the lock allows it', speed=400, accel=800)  # fmt: skip
    q = c.buy('Y cable chain', g, box(-690, -600, 1200, 4000, 0, 110), 'cable chain 3 m')
    c.hold(q, 'Side beam left', 'its tray stands on three arms')
    c.hold('Air valves', 'Housing left', 'four M4')
    c.held = [h for h in c.held if not (h['part'] == 'Air valves' and h['by'] == 'Supply tray')]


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


def build():
    kit.HOME = MILL  # the functions of the mill cell read its tables
    c = Cell()
    kit.HOME = HOME
    c.prices |= {r['item']: r for r in kit.table('inputs/prices.csv')}
    kit.HOME = MILL
    beam = bridge(c)
    car, top = head.x_axis(c, beam)
    head.z_axis(c, car, top)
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
    housing(c)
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
