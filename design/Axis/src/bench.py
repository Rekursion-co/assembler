"""Draws what a person needs beside the axis cell: the levers with weights that tell its torque rings and motors what a newton metre is, the pen for the camera card, the sockets for the lock nuts, the keys, guides and rests for the drives, and the gauge for the collars of the bits.

python design/Axis/src/bench.py [--check | --test]. Writes the tables in bench/data. Sizes: inputs/bench.csv. What of it is made, and how often: bench/inputs/make.csv.
Drawn as it is used: the lever on the upright driver, with the first place of the table and its tray. x, y and z are those of the tray: x from its middle, y from the lift, z from its top.
design/src/cellclash.py does not play them with the cell, so this program does it: both levers have to turn by 25 degrees without a hit. --test plants faults.
"""

import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HOME / 'src'), str(HOME.parent / 'src'), str(HOME.parent / 'Motors/src')]
import lists  # noqa: E402  first, because cell.py puts the folder of the motor cell before its own
import cell  # noqa: E402
import kit  # noqa: E402
import program as pr  # noqa: E402
from cell import CY, GRID, PALLET, SIDE, TIP, UP, XL, XT, YN, YS  # noqa: E402
from kit import Cell, box, rod  # noqa: E402

AL, ST, POM = 'EN AW-6082', 'C45', 'POM-C'
V = {r['name']: float(r['value']) for r in kit.table(HOME / 'inputs/bench.csv')}
kit.HOME = HOME / 'bench'
EMPTY = {
    'data/axes.csv': 'axis,group,on,kind,way,at,low,high,home,motor,per_turn,speed,accel,gear,brake,eff,note,moved_kg'
}
plain = kit.write
kit.write = lambda path, rows, head=None: plain(path, rows, head or (None if rows else EMPTY[path].split(',')))

G = 9.80665
R = V['lever_mm']  # from the axis to the middle of the string
HALF, DEEP, THICK = 46.0, 2.0, 10.0  # half width of the lever, depth of its groove, its thickness
STRING = 1.0
AT = -100.0, 642.0 - YS  # axis of the upright driver over the tray, from its middle and from its end at the lift
DOWN = 32.0  # so far the upright driver goes down: then the lever turns below all other tools
LEVEL = TIP + 15.6 - DOWN + 1.5 - PALLET  # lower face of the lever on the holder of the upright driver
WAIST = 50.0, 25.0  # on the lying driver a cable of the upright one hangs over the lever, so its upper edge is lower so far to both sides of the axis
FOOT = 33.0, 26.0  # and the lower edge loses so much, half its width and its depth, that the lever still balances on its axis
HOLE = 60.0, -10.0, 20.0  # place and radius of the holes that make it light
ROLL = 12.0  # from the axis of the roll to the middle of the string
END = 43.0  # from the axis to where the lever lies on its rest


def grooved(axis, a, b, z0, z1, r, half=0.75):
    """A round plate with a groove round it, whose string lies on the radius r."""
    mid, low = (z0 + z1) / 2, r - STRING / 2
    return [
        rod(axis, a, b, low + DEEP, z0, mid - half),
        rod(axis, a, b, low, mid - half, mid + half),
        rod(axis, a, b, low + DEEP, mid + half, z1),
    ]


def plate(step=0.5):
    """Area of the lever in mm2, and how far it is out of balance about its axis in Nm, with its cap and two screws, while it is lifted by lift_deg."""
    r, n, area, off = R + DEEP - STRING / 2, 0, 0.0, 0.0
    for i in range(int(2 * r / step)):
        for j in range(int(2 * HALF / step)):
            u, v = -r + (i + 0.5) * step, -HALF + (j + 0.5) * step
            if not (
                u * u + v * v > r * r
                or u * u + v * v < 6.5**2
                or abs(u) < 17 and v > 0
                or abs(u) < WAIST[0] and v > WAIST[1]
                or abs(u) < FOOT[0] and v < -HALF + FOOT[1]
                or (abs(u) - HOLE[0]) ** 2 + (v - HOLE[1]) ** 2 < HOLE[2] ** 2
            ):
                area, off = area + step**2, off + v * step**2
    cap = 32 * 12.7 * 6.65 - 2 / 3 * 6.5**3  # its half of the bore is missing
    kgmm = (off + cap) * THICK * 2.7e-6 + 2 * 0.0026 * 6
    return area, kgmm * G / 1000 * math.sin(math.radians(V['lift_deg']))


def build():
    c = Cell()
    g = 'base'
    x, y = AT
    tray = c.add('Tray', g, box(-150, 150, 0, YN - YS, -8, 0), 'mill', AL, note='one of the trays of the cell')
    c.hold(tray, 'floor', 'lies on the table')
    # the big lever, clamped on the holder of a bit
    add = grooved(
        'z', x, y, LEVEL, LEVEL + THICK, R
    )  # only a band of the plate is left: one half carries the string, the other one is its counterweight
    cut = [box(x - 200, x + 200, *sorted((y + d * HALF, y + d * 200)), LEVEL - 1, LEVEL + THICK + 1) for d in (-1, 1)]
    mid = LEVEL + THICK / 2
    bore = rod('z', x, y, 6.5, LEVEL - 1, LEVEL + THICK + 1)
    cut += [
        bore,
        box(x - 17, x + 17, y, y + HALF + 1, LEVEL - 1, LEVEL + THICK + 1),
    ]  # open towards one edge for the cap
    lies = LEVEL - 1, LEVEL + THICK + 1
    cut += [box(x - WAIST[0], x + WAIST[0], y + WAIST[1], y + HALF + 1, *lies), box(x - FOOT[0], x + FOOT[0], y - HALF - 1, y - HALF + FOOT[1], *lies)]  # fmt: skip
    cut += [rod('z', x + d * HOLE[0], y + HOLE[1], HOLE[2], *lies) for d in (-1, 1)]
    a = math.radians(156)
    cut += [rod('z', x + (R - 8) * math.cos(a), y + (R - 8) * math.sin(a), 1, LEVEL - 1, LEVEL + THICK + 1)]
    area, _ = plate()
    lever = c.add(
        'Bit lever',
        g,
        add,
        'mill',
        AL,
        cut=cut,
        kg=area * THICK * 2.7e-6,
        note='for both drivers. The end of the string is tied through the hole of 2 mm',
    )
    c.hold(lever, 'floor', 'clamped by its cap on the holder of the bit, bore Ø13 H7/h9')
    cap = c.add('Bit lever cap', g, box(x - 16, x + 16, y + 0.3, y + 13, LEVEL, LEVEL + THICK), 'mill', AL, cut=[bore], note='bored together with the lever, a sheet of 0.3 mm between them')  # fmt: skip
    for d in (-11, 11):
        c.screw('M4', 20, (x + d, y + 13, mid), (0, -1, 0), [cap, lever])
    # one block carries the rest for both drivers and the roll of the upright one
    e, top = y - HALF, LEVEL + THICK - 2
    bx = x - END - 7, x - END + 7
    low = SIDE_AXIS - HALF  # lower edge of the lever on the lying driver
    b = c.add('Bit lever rest', g, [box(bx[0], bx[1], e - 40, e, 0, top), box(bx[0], bx[1], e - 64, e - 40, 0, low), box(bx[0], -60, e - 88, e + 26, 0, 8)], 'mill', AL,
              cut=[rod('x', y - ROLL_Y, LEVEL + THICK / 2 - ROLL, 4, bx[0] - 1, bx[1] + 1)], note='its side carries the lever of the upright driver, its low step the one of the lying driver')  # fmt: skip
    c.hold(b, 'floor', 'stands on a tray, with three screws M4 x 16 in its threads')
    grid, x0, y0 = GRID
    for i, j in ((0, 9), (0, 11), (1, 10)):
        c.names[b]['cut'].append(rod('z', x0 + grid * i, y0 + grid * j - YS, 2.25, -1, 9))
    for i, j in ((1, 9), (0, 10)):
        p = c.buy('Bit lever pin', g, rod('z', x0 + grid * i, y0 + grid * j - YS, 3, -5, 9), 'dowel pin 6x14')
        for part in (b, tray):
            c.names[part]['cut'].append(rod('z', x0 + grid * i, y0 + grid * j - YS, 3, -5, 9.5))
        c.hold(p, b, 'pressed in, it slides into its hole in the tray')
    s = c.buy(
        'Bit lever axle', g, rod('x', y - ROLL_Y, LEVEL + THICK / 2 - ROLL, 4, x - R - 7, bx[1]), 'dowel pin 8x70'
    )
    c.hold(s, b, 'pressed into its hole, Ø8 N7')
    i = c.buy(
        'Bit lever bearing',
        g,
        rod('x', y - ROLL_Y, LEVEL + THICK / 2 - ROLL, 8, x - R - 2.5, x - R + 2.5, 4),
        'bearing 688',
    )
    c.hold(i, s, 'glued on the axle with retaining compound, its middle under the string')
    axle = y - ROLL_Y, LEVEL + THICK / 2 - ROLL
    side = rod('x', *axle, ROLL + 1.5, x - R - 3.5, x - R - 2.5, 7)  # the step that holds the bearing
    q = c.add(
        'Bit lever roll',
        g,
        [side, *(z[:-1] + (8,) for z in grooved('x', *axle, x - R - 2.5, x - R + 2.5, ROLL))],
        'turn',
        POM,
    )
    c.hold(q, i, 'pressed on against its step, Ø16 P7 in plastic')
    # weights hang beside the table, on a knot below them. The first one is drawn beside the second
    w, h, yw = V['weight_wide'], V['weight_high'], y - ROLL_Y - ROLL
    for n, xw in ((1, x - R - 60), (2, x - R)):
        long = V[f'weight_{n}_mm']
        k = c.add(f'Bit lever weight {n}', g, box(xw - w / 2, xw + w / 2, yw - long / 2, yw + long / 2, HANG, HANG + h), 'bar', ST,
                  cut=[rod('z', xw, yw, 2, HANG - 1, HANG + h + 1), rod('z', xw, yw, 4, HANG - 1, HANG + 8)], note='weighed on a scale to 1 g, and its number stamped on')  # fmt: skip
        c.hold(k, 'floor', 'hangs on the string, on a knot with a washer M3 in its lower hole')
    # the small lever for the shaft of a motor. Its weight sits on its arm
    x, y, z = 60.0, 200.0, 0.0
    m, arm, d = V['motor_weight_mm'], V['motor_arm_mm'], V['motor_deep_mm']
    h = c.add('Motor lever', g, [rod('y', x, SHAFT, 12, y - 4, y + 4), box(x - arm - m / 2, x, y - 4, y + 4, SHAFT - 8, SHAFT + 8), box(x, x + 20, y - 4, y + 4, SHAFT - 8, SHAFT + 8)], 'mill', AL,
              cut=[rod('y', x, SHAFT, 4, y - 5, y + 5), box(x, x + 21, y - 5, y + 5, SHAFT - 0.5, SHAFT + 0.5)], note='clamped on a shaft of 8 mm, with its sleeve on one of 5 mm')  # fmt: skip
    c.screw('M3', 16, (x + 15, y, SHAFT + 8), (0, 0, -1), [h])
    for n, u in ((1, -1), (2, 1)):
        k = c.add(
            'Motor lever weight',
            g,
            box(x - arm - m / 2, x - arm + m / 2, y + 4 * u, y + (4 + d) * u, SHAFT - 14, SHAFT + 14),
            'bar',
            ST,
        )
        if n == 1:
            first = k
    for e in (-12, 12):
        c.screw('M4', 35, (x - arm + e, y - 4 - d, SHAFT), (0, 1, 0), [first, h, k])
    c.hold(h, 'floor', 'clamped on the shaft of the motor, bore Ø8 H7/h6')
    q = c.add(
        'Motor lever sleeve',
        g,
        rod('y', x, SHAFT, 4, y - 4, y + 4, 2.5),
        'turn',
        AL,
        cut=[box(x, x + 5, y - 5, y + 5, SHAFT - 0.5, SHAFT + 0.5)],
    )
    c.hold(q, h, 'clamped in its bore Ø8 H7, slit on slit')
    q = c.add(
        'Motor lever rest',
        g,
        box(x - arm - 35, x - arm + 35, y - 25, y + 25, 0, V['motor_rest_mm']),
        'mill',
        POM,
        note='lies loose on the tray',
    )
    c.hold(q, 'floor', 'lies on the tray')
    # pen for the camera card
    x, y = 60.0, 60.0
    b = c.add(
        'Card pen',
        g,
        [rod('z', x, y, 4, 1.5, 11), rod('z', x, y, 3.17, 11, 25)],
        'turn',
        ST,
        cut=[rod('z', x, y, 1.65, 1, 20)],
        note='a piece of a hexagon bar 6.35, turned to Ø8 below. Drawn round',
    )
    k = c.buy(
        'Card pen tip', g, [rod('z', x, y, 0.75, 0, 1.5), rod('z', x, y, 1.65, 1.5, 16.5)], 'spring plunger M4 with pin'
    )
    c.hold(k, b, 'thread M4, thread lock of low strength')
    c.hold(b, 'floor', 'the magnet of the driver holds it in the hexagon, in place of a bit')
    # what the drivers take up like a bit, and what a person lays beside a drive. The sizes are those of program.py
    for size, x in ((10, -40.0), (8, -75.0)):
        socket(c, g, x, 60.0, size)
    keys(c, g)
    for size, x in ((10, -40.0), (8, -90.0)):
        guide(c, g, x, 140.0, size)
    for b, size, x in ((20.0, 10, 20.0), (15.5, 8, 75.0), (14.0, 8, 125.0)):
        rest(c, g, x, 100.0, b, size)
    # gauge for the collars
    x, y = -40.0, 100.0
    k = c.add(
        'Collar gauge',
        g,
        rod('z', x, y, 10, 0, cell.COLLAR[0], 3.6),
        'turn',
        POM,
        note='the bit stands on its point on a flat plate, the collar on the gauge',
    )
    c.hold(k, 'floor', 'stands on a flat plate')
    return c


def grub(c, g, name, holder, x, y, z):
    """A set screw M5x6 whose hexagon takes the bit, and the magnet of the bit holds its steel. z: its end with the hexagon, up."""
    s = c.buy(name, g, rod('z', x, y, 2.1, z - 6, z), 'set screw M5x6', cut=[rod('z', x, y, 1.25, z - 3, z + 0.2)], note='its hexagon of 2.5 takes the bit')  # fmt: skip
    c.hold(s, holder, 'thread M5, turned in until it stands 3.2 below the end, with retaining compound')


def socket(c, g, x, y, size):
    """The socket for one size of lock nut, on its wide end."""
    q, d = pr.ENDS[size], pr.DEEP
    nut, across, deep, (wide, slim) = (
        {10: 'of 8 mm with a fine thread of 1 mm', 8: 'of 6 mm with a fine thread of 0.75 mm'}[size],
        {10: 13.1, 8: 10.1}[size],
        q['nh'] - 0.8,
        q['body'],
    )
    name, top = 'Lock nut socket' + ('' if size == 10 else ' M6'), deep + d + 9.3
    k = c.add(name, g, [rod('z', x, y, wide, 0, deep + pr.WEB), rod('z', x, y, slim, deep + pr.WEB, top)], 'turn', ST, cut=[rod('z', x, y, across / 2 / math.cos(math.pi / 6), -1, deep), rod('z', x, y, q['through'], deep - 1, deep + d), rod('z', x, y, 2.1, deep + d - 0.7, top + 1)],
              note=f'for lock nuts {nut}. Its wide end is a hexagon of {across:g} across flats, {deep:g} deep, with a hole of 2 mm in each corner, drawn round. The nut stands 0.8 out of it. Behind it up to 22 mm of the screw have to go in')  # fmt: skip
    grub(c, g, name + ' set screw', k, x, y, top - 3.2)
    c.hold(k, 'floor', 'waits in its nest, the bit of the lying driver takes it along')


def keys(c, g):
    """The long key goes through the guide to the four screws in the housing of a coupling, the short one through its window."""
    for name, x, wide, (body, out), why in (('Long key', -110.0, 4.0, pr.KEY, 'for the lying driver'), ('Short key', -130.0, 3.4, pr.SHORT, 'for the upright driver')):  # fmt: skip
        y, top = 60.0, out + body + (9.7 if out > 20 else 8.0)
        k = c.add(name, g, rod('z', x, y, wide, out, top), 'turn', ST, cut=[rod('z', x, y, 2.1, top - 12.5, top + 1), rod('z', x, y, 1.15, out - 1, top - 12.4)], note=f'{why}. In the lower hole sits a piece of a hexagon key of 2 mm')  # fmt: skip
        grub(c, g, name + ' set screw', k, x, y, top - 7.0)
        s = c.buy(name + ' tip', g, rod('z', x, y, 1.15, 0, top - 13), 'hexagon key 2', note='cut from a long key of 2 mm across flats, both ends ground square. Drawn round')  # fmt: skip
        c.hold(s, k, f'{top - 13 - out:.1f} mm deep in its hole, with retaining compound')
        c.hold(k, 'floor', 'waits in its nest, the bit takes it along')


def guide(c, g, x, y, size):
    """The printed guide in the housing of a coupling holds the four screws in place and leads the long key to their heads."""
    q, (near, far, stud) = pr.ENDS[size], pr.GUIDE
    r, high = q['bore'] - 0.3, far - near
    turn = [math.radians(45 + 90 * n + q['turned']) for n in range(4)]
    cut = [rod('z', x + q['circle'] * math.cos(a), y + q['circle'] * math.sin(a), 1.6, -1, high + 1) for a in turn] + [rod('z', x, y, q['tip'] + 0.6, -1, 18 - near)]  # fmt: skip
    k = c.add(f'Screw guide {size}', g, [rod('z', x, y, r, 0, high), box(x - 5, x + 5, y - 5, y + 5, high, high + stud - far)], 'print', 'PETG', cut=cut,
              note=f'for the housing with a bore of {2 * q["bore"]:g}. The four holes open into funnels of 6 mm at the stud, 2 mm deep, so that a key which hangs a little finds them')  # fmt: skip
    c.hold(k, 'floor', 'waits in the housing, the jaws pull it out')


def rest(c, g, x, y, b, size):
    """The loose rest under the end of a screw."""
    v = [[float(q) for q in t.split()[1:7]] for t in pr.slide(0.0, 0.0, b, size / 2)]
    low = min(q[2] for q in v)
    k = c.add(f'Screw rest {2 * b:g}', g, [box(x + q[0], x + q[3], y + q[1], y + q[4], q[2] - low, q[5] - low) for q in v], 'print', 'PETG', note=f'slides on the bar under a drive with a block of {2 * b:g} mm')  # fmt: skip
    c.hold(k, 'floor', 'stands on its two feet')


SHAFT = cell.SHAFT - PALLET
SIDE_AXIS = TIP + 15 - PALLET  # line of the lying bit with its driver up
ROLL_Y = 72.0  # the roll stands so much nearer to the lift than the axis
HANG = V['hang_mm']  # lower face of a weight while its lever lies on its rest


# --- is there room for both levers? Played on the shapes of the cell


def band(axis, a, b, z0, z1, turn=0.0):
    """The lever as strips, in the frame of the cell. axis z: on the upright driver, y: on the lying one."""
    r, out = R + DEEP - STRING / 2, []
    low, high = -HALF + FOOT[1], WAIST[1]
    edges = sorted({-HALF, *(-HALF + 4 * i for i in range(24)), -8.0, 8.0, low, high})
    for u0, u1 in zip(edges, edges[1:]):
        x, mid = math.sqrt(r * r - min(abs(u0), abs(u1), 0 if u0 * u1 < 0 else r) ** 2), (u0 + u1) / 2
        gap = WAIST[0] if mid > high else FOOT[0] if mid < low else 7 if abs(mid) < 8 else 0
        for x0, x1 in ((-x, -gap), (gap, x)) if gap else ((-x, x),):
            out.append(
                pr.box(a + x0, a + x1, b + u0, b + u1, z0, z1)
                if axis == 'z'
                else pr.box(a + x0, a + x1, z0, z1, b + u0, b + u1)
            )
    return out


def fixed(names, up=0.0, to=(0.0, 0.0)):
    """Parts of the set where the table stands while the lever is used. up: the same bodies so much higher as well."""
    out = []
    for p in build().parts:
        if p['base'] in names or p['name'] in names:
            for q in p['shapes']:
                x0, y0, z0, x1, y1, z1 = (v + d for v, d in zip(q[1:7], (XT - AT[0] + to[0], YS + to[1], PALLET) * 2))
                if q[0] == 'box':
                    out.append(pr.box(x0, x1, y0, y1, z0, z1 + up))
                else:
                    k = next(i for i in range(3) if (x0, y0, z0)[i] != (x1, y1, z1)[i])
                    way, mid = 'xyz'[k], [(x0, y0, z0)[i] for i in range(3) if i != k]
                    out.append(pr.rod(way, *mid, q[7], (x0, y0, z0)[k], (x1, y1, z1)[k]))
    return out


LIES = 'Bit lever rest', 'Bit lever axle', 'Bit lever roll'


def played(degrees, side=False):
    """Everything that meets while the lever turns so far. Negative: the way in which a screw is tightened, seen from the driver."""
    p = pr.start('lever on the lying driver' if side else 'lever on the upright driver')
    lift, x = R * math.radians(max(0, -degrees)), XT - XL - AT[0]
    y = YS + AT[1]
    if side:
        plane = y - HALF - 52  # the middle of the low step of the rest
        p.do('table and tools to the lever', 'bench', {'X': x, 'Y': plane - 36 - CY - SIDE})
        lever, on, turn = band('y', XT, TIP + 15, plane - THICK / 2, plane + THICK / 2), 'Bit S', 'Side turn'
        down = plane - (y - ROLL_Y - ROLL)
    else:
        p.do('table and tools to the lever', 'bench', {'X': x, 'Y': y - CY - UP})
        p.do('driver goes down', 'bench', {'Upright': -DOWN})
        lever, on, turn, down = band('z', XT, y, LEVEL + PALLET, LEVEL + PALLET + THICK), 'Bit U', 'Upright turn', 0.0
    p.lay('rest', fixed(LIES), 1.5)
    p.lay('weight', fixed(('Bit lever weight 2',), lift, (0, down)), 2.6)
    p.lay('lever', lever, 0.4, on)
    p.do(
        'motor lifts the weight', 'bench', {turn: -degrees if side else degrees}
    )  # one axis points up, the other one away from its driver
    p.do('motor lets it down', 'bench', {turn: 0.0})
    return hits(p, on, side)


def hits(p, on, side):
    import cellclash

    sizes = [{k: str(v) for k, v in r.items()} for r in p.sizes]
    q = cellclash.Play(lists.bare(), p.name, False, lists.moves(p), sizes)
    return [f'{p.name}: {k} ({v})' for k, v in q.hits.items() if not any(f'{on} ' in k or n in k for n in HELD[side])]


def mounted(side=False, away=-599.0, front=-120.0, up=3.0):
    """The way of a lever: a person clamps it on with the table away and the tools near the hatch, then its rest comes under it."""
    p = pr.start('mounting on the lying driver' if side else 'mounting on the upright driver')
    x, plane = XT - XL - AT[0], YS + AT[1] - (HALF + 52 if side else 0)
    p.do('table away, tools to the hatch', 'bench', {'X': away, 'Y': front})
    if side:
        at = 36 + CY + SIDE + front
        lever, on, turn = band('y', XT, TIP + 15, at - THICK / 2, at + THICK / 2), 'Bit S', 'Side turn'
    else:
        p.do('driver goes down', 'bench', {'Upright': -DOWN})
        at = CY + UP + front
        lever, on, turn = band('z', XT, at, LEVEL + PALLET, LEVEL + PALLET + THICK), 'Bit U', 'Upright turn'
    p.lay('lever', lever, 0.4, on)
    p.lay('rest', fixed(LIES, to=(away - x, 0)), 1.5)
    if not side:  # on the lying driver the cap points up, and a whole turn would meet the table
        p.do('its cap was turned to the hatch', 'bench', {turn: 180.0})
    p.do('the lever stands a little over its rest', 'bench', {turn: up if side else -up})
    p.do('tools over the place of the rest', 'bench', {'Y': front + plane - at})
    p.do('the rest comes under the lever', 'bench', {'X': x})
    p.do('the lever lies down on it', 'bench', {turn: 0.0})
    return hits(p, on, side)


HELD = {False: ('Upright bit holder',), True: ('Side bit holder',)}  # the lever is clamped round them


def test():
    """A lever that turns the wrong way has to meet its rest, one that turns too far the roll or the weight."""
    global FOOT, WAIST
    seen = []
    foot, FOOT = FOOT, (FOOT[0], 10.0)
    seen.append(bool(tilted()))
    FOOT = foot
    print('noticed' if seen[-1] else 'MISSED ', 'its lower edge is cut by 10 mm only, so it is out of balance')
    waist, WAIST = WAIST, (WAIST[0], HALF)
    found = played(-V['free_deg'], True)
    seen.append(any('Loop' in h for h in found))
    WAIST = waist
    print('noticed' if seen[-1] else 'MISSED ', 'no room for the cable over the lever', found[:1])
    for side in (False, True):
        for name, d in (('turned 3 degrees the wrong way', 3.0), ('turned by 60 degrees', -60.0)):
            found = played(d, side)
            seen.append(any('lever' in h.split(':', 1)[1] for h in found))
            print('noticed' if seen[-1] else 'MISSED ', 'lying driver' if side else 'upright driver', name, found[:1])
        found = mounted(side, up=-3.0)
        seen.append(bool(found))
        print(
            'noticed' if found else 'MISSED ',
            'lying driver' if side else 'upright driver',
            'lever 3 degrees too low when its rest comes',
            found[:1],
        )
    print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
    return not all(seen)


def tilted():
    """The lever may add a thousandth of the smaller torque that it shows, as much as an error of 0.1 mm of its length."""
    off, most = plate()[1], small_torque() / 1000
    return [f'the big lever is out of balance by {off:.4f} Nm, and {most:.4f} are allowed'] if abs(off) > most else []


def small_torque():
    """Nm of the lighter weight at the big lever."""
    return V['weight_wide'] * V['weight_high'] * V['weight_1_mm'] * 7.85e-6 * G * R / 1000


def small(kg):
    """The lever for a motor: degrees below level while it lies on its rest, and Nm once the motor has lifted it."""
    arm, m, z = V['motor_arm_mm'], V['motor_weight_mm'] / 2, 14.0
    low = lambda a: min(-r * math.sin(a) + h * math.cos(a) for r in (arm - m, arm + m) for h in (-z, z))  # noqa: E731
    rest = next(i / 10 for i in range(450) if SHAFT + low(math.radians(i / 10)) <= V['motor_rest_mm'])
    bar = (arm + m) * 8 * 16 * 2.7e-6 * (arm + m) / 2 - 20 * 8 * 16 * 2.7e-6 * 10
    return rest, G * (kg * arm + bar) / 1000 * math.cos(math.radians(V['lift_deg'] - rest))


def main():
    kit.HOME.joinpath('data').mkdir(parents=True, exist_ok=True)
    folder = kit.HOME / 'data'
    was = {f.name: f.read_bytes() for f in folder.glob('*.csv')}
    rows = build().save()
    now = {f.name: f.read_bytes() for f in folder.glob('*.csv')}
    old = [n for n in now if now[n] != was.get(n)] if '--check' in sys.argv else []
    kg = {r['name']: float(r['kg']) for r in rows}
    for n in (1, 2):
        m = kg[f'Bit lever weight {n}']
        print(f'weight {n}: {m:.3f} kg, {m * G * R / 1000:.2f} Nm at the bit')
    rest, nm = small(kg['Motor lever weight'] + kg['Motor lever weight 2'])
    print(
        f'small lever: it lies {rest:.0f} degrees below level, and gives {nm:.3f} Nm {V["lift_deg"]:.0f} degrees higher'
    )
    bad = played(-V['free_deg']) + played(-V['free_deg'], True) + mounted() + mounted(True)
    print(f'big lever: {plate()[1]:+.4f} Nm out of balance about its axis')
    bad += tilted()
    for b in bad:
        print('   ', b)
    print(
        f'{len(rows)} parts, {sum(float(r["kg"]) for r in rows):.2f} kg, bought US${sum(float(r["usd"] or 0) for r in rows):.2f}'
    )
    if '--check' in sys.argv:
        print('files of the bench set that were old:', ', '.join(old) or 'none')
    return bool(old or bad)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else main())
