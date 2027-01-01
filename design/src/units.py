"""Housings, shafts, belts and motor mounts of the rotary drives. One frame for all: w runs along the turning axis, u and v are the two other
room axes measured from the centre. Every solid is checked against everything that stands or passes there in any recorded pose (unitspace.py)
and against the other pieces of its unit. Writes Units/*.step, units.csv, units_holes.csv, units_small.csv, units.json.
python units.py [--check] [--only=name]; feeds.py adds presses, feeders and conveyors to the same lists."""

import FreeCAD, Part
import sys, json, csv, math, re, pathlib, collections as C  # after FreeCAD: its start wipes earlier names

H = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / 'src'))
sys.dont_write_bytecode = True
OUT = H / 'Units'
from slideown import V, AX, box, cut, fuse, M

AL, ST, BU = 'EN AW-6082', 'steel S235', 'bought'


class F:
    """Frame of one unit."""

    def __init__(o, k, cu, cv):
        o.k = k
        o.o = [i for i in range(3) if i != k]
        o.c = (cu, cv)
        o.ax = 'xyz'[k]

    def p(o, u, v, w):
        q = [0, 0, 0]
        q[o.k] = w
        q[o.o[0]] = o.c[0] + u
        q[o.o[1]] = o.c[1] + v
        return q

    def cy(o, d, u, v, a, b):
        return Part.makeCylinder(d / 2, abs(b - a), V(*o.p(u, v, min(a, b))), AX[o.ax])

    def across(o, d, u, v, w, deep):
        """A hole from the middle of a shaft outwards, for a set screw."""
        a = V(*o.p(u, v, w))
        return Part.makeCylinder(d / 2, deep, a, V(*o.p(u + 1, v, w)) - a)

    def bx(o, u0, u1, v0, v1, a, b):
        p, q = o.p(u0, v0, min(a, b)), o.p(u1, v1, max(a, b))
        return Part.makeBox(*[y - x for x, y in zip(p, q)], V(*p))

    def poly(o, P, a, b):
        W = [V(*o.p(u, v, min(a, b))) for u, v in P]
        e = [0, 0, 0]
        e[o.k] = abs(b - a)
        return Part.Face(Part.makePolygon(W + W[:1])).extrude(V(*e))

    def slab(o, D, a, b, n=36):
        """Plate round discs (u, v, radius): their common outline."""
        import scipy.spatial as sp, numpy as np

        P = np.array(
            [
                (u + r * math.cos(2 * math.pi * i / n), v + r * math.sin(2 * math.pi * i / n))
                for u, v, r in D
                for i in range(n)
            ]
        )
        return o.poly([tuple(P[i]) for i in sp.ConvexHull(P).vertices], a, b)

    def rb(o, u, v, su, sv, th, a, b):
        t = math.radians(th)
        e, f = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
        return o.poly(
            [
                (u + i * su / 2 * e[0] + j * sv / 2 * f[0], v + i * su / 2 * e[1] + j * sv / 2 * f[1])
                for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ],
            a,
            b,
        )


def pol(d, th):
    return d * math.cos(math.radians(th)), d * math.sin(math.radians(th))


def sq(e, th, n=4):
    return [pol(e * math.sqrt(2), th + 45 + 90 * i) for i in range(n)]


CC = {'S3M': 3.0, '5M': 5.0}


def span(T, z1, z2, p=3.0):
    a, b = T - p * (z1 + z2) / 2, (p * (z2 - z1) / math.pi) ** 2 / 2
    return (a + math.sqrt(max(a * a - 4 * b, 0))) / 4  # centre distance of a closed belt


# motors: flange, body length, shaft, shaft length, half pitch of the screws, screw, pilot, gearhead length
MOT = {
    'S': (42.3, 52.0, 5, 24, 15.5, 3, 22, 0),
    'G10': (42.3, 107.0, 8, 21.5, 0, 4, 0, 55),
    'G5': (42.3, 107.0, 8, 21.5, 0, 4, 0, 55),
    'G20': (42.3, 119.0, 8, 21.5, 0, 4, 0, 67),
    'P5': (60.0, 149.5, 14, 35, 0, 5, 0, 73.5),
    'P20': (60.0, 165.5, 14, 35, 0, 5, 0, 89.5),
    'P': (42.3, 26.0, 5, 20, 15.5, 3, 22, 0),
    'N23': (56.4, 76.0, 8, 21, 23.57, 5, 38.1, 0),
    'V': (60.0, 118.0, 14, 30, 24.75, 5, 50, 0),
    'VB': (60.0, 160.0, 14, 30, 24.75, 5, 50, 0),
    'V5': (60.0, 213.0, 14, 35, 0, 5, 0, 95),
}


def motor(m, f, kind, u, v, w, s, th=0, shaft=None, tag=''):
    """Motor whose mounting face lies at w, body towards s, shaft the other way."""
    a, L, d, l, e, M_, pi, g = MOT[kind]
    l = l if shaft is None else shaft
    b = f.rb(u, v, a, a, th, w, w + s * L)
    m.add('motor' + tag, b, BU, '', buy=True)
    m.add('motor_shaft' + tag, f.cy(d, u, v, w - s * l, w - s * 0.01), BU, '', buy=True, group='turns')
    if pi:
        m.add(
            'motor_pilot' + tag,
            cut(f.cy(pi, u, v, w - s * 2, w - s * 0.01), f.cy(d + 0.2, u, v, w - s * 3, w)),
            BU,
            '',
            buy=True,
        )
    return d


GEARS = []


def head(f, kind, axis, plate, u, v, face, side, thick, deep=None, beyond=26):
    """What the front of a gearhead EG17 needs in its plate: 25H7 round its 2 mm high centring, and four countersunk holes for M4 on a 35 mm circle, on the axes of the motor.
    side: where the gearhead lies, seen from the plate. deep: the 25 mm bore ends there and goes on wider.
    Drawing: https://static.maritex.eu/file/display/l1h4Xp5GakUbRTROEAjuJoXW9Piq181v/EG17-G5.pdf"""
    GEARS.append(
        dict(
            axis=axis,
            plate=plate,
            gearhead='EG17-' + kind,
            bore_mm=25,
            fit='H7',
            deep_mm=deep or thick,
            circle_mm=35,
            screws='4 x M4',
        )
    )
    end = face - side * thick
    T = [f.cy(25, u, v, face + side, face - side * (deep or thick + 1))]
    if deep:
        T.append(f.cy(beyond, u, v, face - side * (deep - 0.01), end - side))
    for x, y in (pol(17.5, 90 * i) for i in range(4)):
        T.append(f.cy(4.5, u + x, v + y, face + side, end - side))
        T.append(Part.makeCone(4.41, 2.24, 2.17, V(*f.p(u + x, v + y, end - side * 0.01)), AX[f.ax] * side))
    return T


def seat(f, kind, u, v, w0, w1, th=0, slot=2.0, dirn=None):
    """Holes that a motor needs in its plate: pilot or shaft hole, and the screw holes, as slots along the belt."""
    a, L, d, l, e, M_, pi, g = MOT[kind]
    dirn = th if dirn is None else dirn
    T = []
    n = (-slot, 0.0, slot) if slot else (0.0,)
    for q in n:
        x, y = pol(q, dirn)
        if e:
            T += [f.cy(M_ + 0.4, u + x + i, v + y + j, w0, w1) for i, j in sq(e, th)]
        T.append(f.cy((pi + 0.3) if pi else d + 16, u + x, v + y, w0, w1))
    return T


def pulley(m, f, z, u, v, a, b, bore, name, p=3.0, hub=None, flanged=False, note='', grp='turns'):
    r = z * p / math.pi / 2 - (0.38 if p == 3 else 0.57)
    s = f.cy(2 * r, u, v, a, b)
    if flanged:
        s = fuse(s, f.cy(2 * r + 4, u, v, a, a + 1), f.cy(2 * r + 4, u, v, b - 1, b))
    if hub:
        s = fuse(s, f.cy(hub[0], u, v, hub[1], hub[2]))
    lo, hi = min([a, b] + list(hub[1:] if hub else [])), max([a, b] + list(hub[1:] if hub else []))
    m.add(name, cut(s, f.cy(bore, u, v, lo - 1, hi + 1)), BU, note, buy=True, group=grp)
    m.screws[f"pulley {'S3M' if p == 3 else 'HTD5M'} {z}T, belt {'10' if p == 3 else '15'} mm, bore {bore:g}"] += 1
    return r


def half(f, D, u, v, a, b, side):
    """Half a disc, side +1 or -1 of the line u: the flag of a home switch. The program of the control wants half a turn on and half a turn off (Control/simwire.py)."""
    return cut(f.cy(D, u, v, a, b), f.bx(*sorted((u, u - side * D)), v - D, v + D, a - 1, b + 1))


FLAG = 'EN AW-6082, turned, then half of the disc milled off'
SETS = 'Set it with its lamp: turn the axis 1.5 degrees from its home mark, turn the flag the way that the axis goes home until the lamp of the switch comes on, tighten.'


def belt(m, f, z1, z2, d, th, a, b, p=3.0, T=0, width=10):
    """z1 on the driven shaft in the centre, z2 on the motor at distance d in direction th."""
    r1, r2 = (z * p / math.pi / 2 - (0.38 if p == 3 else 0.57) for z in (z1, z2))
    u, v = pol(d, th)
    t = 1.9 if p == 3 else 3.0
    m.add(
        'belt',
        cut(
            f.slab([(0, 0, r1 + t), (u, v, r2 + t)], a, b, 60),
            f.slab([(0, 0, r1 + 0.02), (u, v, r2 + 0.02)], a - 1, b + 1, 60),
        ),
        BU,
        '',
        buy=True,
        group='turns',
    )
    m.screws[f"belt {'S3M' if p == 3 else 'HTD5M'} {T:g}x{width}"] += 1


BRG = {
    '6801': (12, 21, 5),
    '6802': (15, 24, 5),
    '688': (8, 16, 5),
    '6900': (10, 22, 6),
    '6800': (10, 19, 5),
    'MR106': (6, 10, 3),
    'MR128': (8, 12, 3.5),
    '6003': (17, 35, 10),
    '6006': (30, 55, 13),
    '6706': (30, 37, 4),
    '686': (6, 13, 5),
    '6001': (12, 28, 8),
    '51101': (12, 26, 9),
}


def bearing(m, f, k, w, u=0.0, v=0.0, tag='', group=None):
    d, D, b = BRG[k]
    m.add('bearing' + tag, cut(f.cy(D, u, v, w, w + b), f.cy(d, u, v, w - 1, w + b + 1)), BU, k, buy=True, group=group)
    m.screws[f'bearing {k}'] += 1


def bore(f, D, a, b, u=0.0, v=0.0):
    return f.cy(D + 0.02, u, v, a, b)


def post(m, f, M_, D, u, v, a, b, name, group=None):
    m.add(name, cut(f.cy(D, u, v, a, b), f.cy(M_, u, v, a - 1, b + 1)), BU, '', buy=True, group=group)
    m.screws[f'spacer M{M_} x {abs(b - a):g}, {D} mm'] += 1


def unit(name, machine, axis, item, group, why, rep, spin=()):
    m = M(name, machine, axis, item, group, '', 0, 1, why)
    m.replaces = [item, *rep]
    m.spin = spin
    return m


def tower(m, f, zone, plate, tube, out, z, belt_T, d, th, kind, posts, shaft_top, D=36.0, p_=3.0):
    """Belt drive with a bearing tube on the motor side: pulley, plate, tube with two 6801 bearings, 12 mm shaft. All w values rise towards the output."""
    b0, (p0, p1), t1 = zone, plate, tube
    u, v = pol(d, th)
    r = z * 3 / 2 / math.pi
    pulley(
        m,
        f,
        z,
        0,
        0,
        b0 + 2.3,
        b0 + 13.3,
        12,
        'pulley_big',
        note='Bore 12H7, face turned flat. A 3 mm dowel half in the shaft and half in the pulley keeps it from turning.',
    )
    m.screws['dowel pin 3x10'] += 1
    pulley(m, f, 20, u, v, b0 + 2.3, b0 + 13.3, 5, 'pulley_small', hub=(15, b0 + 13.3, b0 + 18.8), flanged=True)
    belt(m, f, z, 20, d, th, b0 + 2.8, b0 + 12.8, T=belt_T)
    m.add(
        'end_washer',
        cut(f.cy(20, 0, 0, b0, b0 + 2.3), f.cy(5.2, 0, 0, b0 - 1, b0 + 5)),
        'steel 2.5 mm',
        'Countersunk. Holds the pulley, the spacers and both inner rings together.',
        group='turns',
    )
    m.screws['M5x16 countersunk'] += 1
    pl = f.slab(
        [(0, 0, D / 2 + 2), *((*q[:2], 7.0) for q in posts), *((u + a, v + b, 6.0) for a, b in sq(15.5, th))], p0, p1
    )
    pl = cut(
        pl,
        bore(f, D, p1 - 3, p1 + 1),
        f.cy(24, 0, 0, p0 - 1, p1 + 1),
        *seat(f, kind, u, v, p0 - 1, p1 + 1, th),
        *(f.cy(q[2] + 0.5, *q[:2], p0 - 1, p1 + 1) for q in posts),
        *(f.cy(3.4, *pol(14.6, 45 + 90 * i), p0 - 1, p1 + 1) for i in range(4)),
        *(f.cy(6.6, *pol(14.6, 45 + 90 * i), p0 - 1, p0 + 1.8) for i in range(4)),
    )
    m.add(
        'plate',
        pl,
        AL + ', plate 8 mm',
        'Carries tube and motor. The motor holes are slots, 4 mm long, to tension the belt.',
    )
    m.screws['M3x12 countersunk'] += 4
    m.screws['M3x12'] += 4
    tb = cut(
        f.cy(D, 0, 0, p1 - 3, t1),
        bore(f, 21, p1 - 3.1, p1 + 2),
        bore(f, 21, t1 - 5, t1 + 1),
        f.cy(18, 0, 0, p1 - 4, t1 + 1),
        *(f.cy(2.5, *pol(14.6, 45 + 90 * i), p1 - 3.1, p1 + 6) for i in range(4)),
    )
    m.add('tube', tb, AL + ', turned', 'Bearing seats 21H7 x 5 at both ends, in one clamping.')
    bearing(m, f, '6801', p1 - 3, tag='_1')
    bearing(m, f, '6801', t1 - 5, tag='_2')
    m.add(
        'sleeve_1',
        cut(f.cy(16, 0, 0, b0 + 13.3, p1 - 3), f.cy(12.02, 0, 0, b0, p1 + 9)),
        'steel, turned',
        'Spacer.',
        group='turns',
    )
    m.add(
        'sleeve_2',
        cut(f.cy(16, 0, 0, p1 + 2, t1 - 5), f.cy(12.02, 0, 0, b0, t1 + 9)),
        'steel, turned',
        'Spacer between the inner rings, 0.02 mm shorter than the land between the outer rings.',
        group='turns',
    )
    motor(m, f, kind, u, v, p1, 1, th, shaft=min(MOT[kind][3], p1 - b0 - 0.5))
    return u, v


def holding(m, part, f, at, a, b):
    """Two threads M3 in a plate of the unit, for the bracket of the home switch: electronics/I1/holders."""
    p = next(p for p in m.parts if p['name'] == part)
    p['s'] = cut(p['s'], *(f.cy(2.5, *c, a - 1, b + 1) for c in at))
    p['note'] += ' Two threads M3 for the bracket of the home switch.'


def e_drive():
    f = F(2, 1000.0, 2115.0)
    m = unit(
        'E-Drive_R2',
        'E-Drive',
        'E-Drive/R2',
        'M017 servo',
        'drawer',
        '3 to 1 belt, two bearings 45 mm apart. The spindle is one piece with the shaft of the drive.',
        ['Spindle'],
        ['spin'],
    )
    d = span(210, 60, 20)
    P = [(-30, -30, 4), (30, 30, 4), (30, -30, 4)]
    tower(m, f, 518.7, (533, 541), 594.0, 1, 60, 210, d, 180, 'S', P, 600.0)
    m.add(
        'spindle',
        cut(
            fuse(f.cy(12, 0, 0, 521, 620), f.cy(15, 0, 0, 594, 597)),
            f.cy(4.2, 0, 0, 520.9, 535),
            f.cy(2.5, 0, 0, 608, 620.1),
        ),
        'steel C45, turned and ground 12h6',
        'Shaft and spindle in one. M5 below, M3 above for the rotor under test.',
        group='spin',
    )
    for i, q in enumerate(P):
        post(m, f, 4, 8, *q[:2], 518, 533, f'post_{i + 1}')
    m.hole('Keyed pallet', 'z', f.p(30, -30, 518), 3.3, 10, 'M4 thread, 8 deep, third post of the motor plate')
    m.screws['M4x25'] += 3
    m.add(
        'home_flag',
        cut(
            fuse(f.cy(23, 0, 0, 597.2, 603), half(f, 48, 0, 0, 602.9, 607, 1)),
            f.cy(12.05, 0, 0, 590, 610),
            f.across(3.3, 0, 0, 600.1, 20),
            f.across(3.3, 0, 0, 600.1, 20).rotated(V(*f.p(0, 0, 600.1)), V(0, 0, 1), 120),
        ),
        FLAG,
        'Bore 12H7, slides on the spindle from above. Two threads M4 for set screws. ' + SETS,
        group='turns',
    )
    m.screws['set screw M4x5'] += 2
    holding(m, 'plate', f, [(-13.5, -29), (4, -29)], 533, 541)
    return [m]


def e_winder():
    f = F(2, 870.0, 2175.0)
    m = unit(
        'E-Winder_R7',
        'E-Winder',
        'E-Winder/R7',
        'Servo bearing pair',
        'cart',
        '3 to 1 belt. The flange on the shaft takes the key chuck with three M3 screws instead of one M2.5 screw in the middle.',
        ['Arbor'],
        ['spin'],
    )
    d = span(258, 60, 20)
    P = [(38, 38, 4), (38, -38, 4), (-38, 38, 4), (-38, -38, 4)]
    tower(m, f, 584.6, (599, 607), 625.8, 1, 60, 258, d, 180, 'S', P, 630.0)
    sh = fuse(f.cy(12, 0, 0, 586.9, 626), f.cy(24, 0, 0, 626.4, 630), f.cy(15, 0, 0, 625.8, 627))
    m.add(
        'shaft',
        cut(sh, f.cy(4.2, 0, 0, 586.8, 600), *(f.cy(2.5, *pol(8.5, 90 + 120 * i), 626, 631) for i in range(3))),
        'steel C45, turned',
        'Seats 12h6. Flange with three M3 threads for the key chuck.',
        group='spin',
    )
    for i, q in enumerate(P):
        post(m, f, 4, 8, *q[:2], 584, 599, f'post_{i + 1}')
        m.hole('Cassette', 'z', f.p(*q[:2], 584), 3.3, 8, 'M4 thread, through, post of the motor plate')
    [
        m.hole(
            'Key chuck', 'z', f.p(*pol(8.5, 90 + 120 * i), 636), 3.4, 6, 'through, countersunk from above: shaft flange'
        )
        for i in range(3)
    ]
    m.screws['M3x8 countersunk'] += 3
    m.screws['M4x25'] += 4
    return [m]


def capstan():
    f = F(2, 985.0, 2195.0)
    m = unit(
        'E-Winder_R9',
        'E-Winder',
        'E-Winder/R9',
        'Capstan drive',
        'feed',
        'The motor hangs 40 mm below its block, so that it passes under the rail of the lift. The pinch roll sits on an eccentric pin: turn the pin to set the pressure on the wire.',
        ['Feed roll', 'Pinch roll'],
        ['roller'],
    )
    b = f.bx(-20, 20, -20, 32, 618, 633)
    q = sq(15.5, 0)
    b = cut(
        b,
        bore(f, 16, 617, 623.5),
        bore(f, 16, 627.5, 634),
        f.cy(10, 0, 0, 617, 634),
        f.cy(10.02, 0, 20, 617, 634),
        *(f.cy(3.4, *c, 617, 634) for c in q),
        *(f.cy(6.5, *c, 629.6, 634) for c in q),
        *(Part.makeCylinder(1.65, 9, V(*f.p(20, v, 625.5)), V(-1, 0, 0)) for v in (-5, 10)),
        *(Part.makeCylinder(1.25, 8, V(*f.p(-20, v, 625.5)), V(1, 0, 0)) for v in (-2.35, 13.9)),
        Part.makeCylinder(1.25, 8, V(*f.p(0, 32, 625.5)), V(0, -1, 0)),
    )
    m.add('block', b, AL, 'Bearing seats 16H7. M3 grub screw from behind holds the pin of the pinch roll.')
    m.add(
        'capstan',
        fuse(f.cy(8, 0, 0, 603, 640), f.cy(14, 0, 0, 633.2, 646.5), f.cy(9.5, 0, 0, 632.6, 634)),
        'steel, turned, 8h6',
        'Shaft and core of the feed roll in one.',
        group='roller',
    )
    m.add(
        'tyre',
        cut(f.cy(20, 0, 0, 633.7, 646.5), f.cy(14, 0, 0, 630, 650)),
        'polyurethane tube 14x20',
        'Pressed on, then ground round on the running shaft.',
        group='roller',
    )
    bearing(m, f, '688', 618.5, tag='_1')
    bearing(m, f, '688', 627.5, tag='_2')
    m.add('ring', cut(f.cy(11, 0, 0, 617.2, 618.2), f.cy(8, 0, 0, 610, 620)), BU, '', buy=True, group='turns')
    m.screws['shaft ring 8x0.8'] += 1
    m.add(
        'pinch_pin',
        fuse(f.cy(10, 0, 20, 618, 633), f.cy(6, 0, 19, 633, 647)),
        'steel, turned',
        'Lower part 10h7, upper part 6h6, 1 mm off centre. Slot for a screwdriver below.',
    )
    m.add(
        'pinch_roll',
        cut(f.cy(18, 0, 19, 633.8, 646.6), bore(f, 13, 630, 650, 0, 19)),
        'polyurethane tube 13x18',
        'On two bearings 686.',
        group='turns',
    )
    for i, w in enumerate((634, 641.3)):
        bearing(m, f, '686', w, 0, 19, f'_{i + 3}')
    motor(m, f, 'S', 0, 0, 578, -1, 0)
    m.add(
        'coupling',
        cut(f.cy(19, 0, 0, 590, 615), f.cy(5, 0, 0, 589, 602.4), f.cy(8, 0, 0, 602.4, 616)),
        BU,
        '',
        buy=True,
        group='turns',
    )
    m.screws['coupling 19x25, 5 to 8 mm'] += 1
    for i, c in enumerate(q):
        post(m, f, 3, 5.5, *c, 578, 618, f'post_{i + 1}')
    m.screws['M3x20'] += 4
    m.screws['grub screw M3x6'] += 1
    m.may |= {('pinch_roll', 'tyre'), ('ring', 'capstan')}
    return [m]


def payoff():
    f = F(2, 1175.0, 2205.0)
    m = unit(
        'E-Winder_F11',
        'E-Winder',
        'E-Winder/F11',
        'Payoff brake',
        'fixed',
        'The reel lies on a turntable. A thrust needle bearing carries its weight, the gearhead only turns it.',
        [],
    )
    q = [(a, b) for a in (-50, 50) for b in (-50, 50)]
    p = f.bx(-55, 55, -55, 55, 579.5, 587.5)
    m.add(
        'plate',
        cut(p, *head(f, 'G5', 'E-Winder/F11', 'plate', 0, 0, 579.5, -1, 8, 2.3), *(f.cy(4.5, *c, 570, 590) for c in q)),
        AL + ', plate 8 mm',
        'Bore 25H7 from below, 2.3 mm deep, for the centring of the gearhead. Its four holes are countersunk from above.',
    )
    m.add(
        'turntable',
        cut(
            fuse(f.cy(98, 0, 0, 592, 600), f.cy(25, 0, 0, 582.5, 593)),
            f.cy(8.02, 0, 0, 570, 599),
            f.bx(-1.5, 1.5, 3, 5.4, 570, 599),
            f.cy(4.2, 38, 0, 590, 601),
        ),
        AL + ', turned',
        'Bore 8H7 with a 3 mm keyway. M5 thread at 38 mm for the driving pin of the reel. Turn the centring for the bore of the reel when the reel is there.',
        group='turns',
    )
    m.add('thrust_bearing', cut(f.cy(47, 0, 0, 587.5, 591.9), f.cy(30, 0, 0, 580, 595)), BU, '', buy=True)
    m.screws['thrust needle bearing AXK 3047 with 2 washers AS 3047'] += 1
    motor(m, f, 'G5', 0, 0, 579.5, -1, 0, shaft=19)
    for i, c in enumerate(q):
        post(m, f, 4, 10, *c, 470, 579.5, f'post_{i + 1}')
        m.hole('Bed', 'z', f.p(*c, 470), 3.3, 10, 'M4 thread, through: post of the motor plate')
    m.screws['M4x10'] += 4
    m.screws['M4x12 countersunk'] += 4
    m.screws['key 3x3x12'] += 1
    m.may |= {('turntable', 'motor_shaft')}
    return [m]


def c_dry():
    f = F(0, 2270.0, 560.0)
    m = unit(
        'C-Dry-pattern-bench_R4',
        'C-Dry-pattern-bench',
        'C-Dry-pattern-bench/R4',
        'servo reducer',
        'fixed',
        '3 to 1 belt on the journal of the drive roll, which is 25 mm longer and passes through the wall.',
        ['drive journal80'],
        ['drive'],
    )
    d = span(210, 60, 20)
    u, v = pol(d, 0)
    P = [(70, 22), (70, -22), (14, 35), (14, -35)]
    pulley(m, f, 60, 0, 0, 1111.5, 1122.5, 12, 'pulley_big', note='Bore 12H7, dowel 3 mm.')
    pulley(m, f, 20, u, v, 1111.5, 1122.5, 5, 'pulley_small', hub=(15, 1122.5, 1128), flanged=True)
    belt(m, f, 60, 20, d, 0, 1112, 1122, T=210)
    m.screws['dowel pin 3x10'] += 1
    m.add(
        'journal',
        cut(fuse(f.cy(12, 0, 0, 1080, 1122.5), f.cy(14.5, 0, 0, 1106, 1111.4)), f.cy(4.2, 0, 0, 1110, 1123)),
        'steel C45, turned 12h6',
        'Glued into the drive roll in place of the short journal. The collar sits outside the bearing in the wall.',
        group='drive',
    )
    m.add(
        'end_washer',
        cut(f.cy(20, 0, 0, 1122.5, 1124.8), f.cy(5.2, 0, 0, 1120, 1130)),
        'steel 2.5 mm',
        'Countersunk.',
        group='turns',
    )
    m.screws['M5x16 countersunk'] += 1
    pl = f.slab([*((a, b, 7.0) for a, b in P)], 1125, 1133)
    m.add(
        'plate',
        cut(pl, *seat(f, 'S', u, v, 1120, 1140, 0), *(f.cy(4.5, *c, 1120, 1140) for c in P)),
        AL + ', plate 8 mm',
        'Carries the motor, holes as slots to tension the belt.',
    )
    motor(m, f, 'S', u, v, 1133, 1, 0, shaft=21)
    for i, c in enumerate(P):
        post(m, f, 4, 8, *c, 1110, 1125, f'post_{i + 1}')
        m.hole('journal wall100', 'x', f.p(*c, 1110), 3.3, 10, 'M4 thread, through, post of the motor plate')
    m.hole(
        'journal wall100',
        'x',
        f.p(0, 0, 1110),
        16,
        5,
        'through to the bearing seat, H7 not needed: opening for the longer journal',
    )
    m.screws['M4x25'] += 4
    m.screws['M3x12'] += 4
    m.may |= {('journal', '# drive'), ('journal', '# journal wall100')}
    return [m]


def regrip():
    f = F(2, 1000.0, 2148.5)
    m = unit(
        'A-Regrip-cradle_R7',
        'A-Regrip-cradle',
        'A-Regrip-cradle/R7',
        'Quarter stop rotary drive',
        'lift',
        '3 to 1 belt inside the 24 mm that the drive has. Two thin bearings, set against each other, take the tilting load of the hooks.',
        [],
        ['head'],
    )
    d = span(237, 60, 20)
    u, v = pol(d, 270)
    q = [(a * 16.213, b * 16.213) for a in (-1, 1) for b in (-1, 1)]
    r = 60 * 3 / 2 / math.pi - 0.38
    m.add(
        'pulley_big',
        cut(f.cy(2 * r, 0, 0, 682, 693), f.cy(30.02, 0, 0, 680, 700)),
        BU,
        'Bored 30H7, glued and pinned to the hub.',
        buy=True,
        group='turns',
    )
    m.screws['pulley S3M 60T, belt 10 mm, bore 12'] += 1
    m.screws['dowel pin 3x10'] += 3
    m.add(
        'hub',
        cut(
            fuse(f.cy(30, 0, 0, 682, 704.2), f.cy(32.6, 0, 0, 693, 695.3)),
            *(f.cy(3.3, 0, b * 8.106, 681, 694) for b in (-1, 1)),
            *(f.cy(2.5, *pol(10, 90 + 120 * i + 30), 694, 705) for i in range(3)),
        ),
        'steel C45, turned',
        'Seat 30h6. Two M4 threads from below for the hook beam, three M3 threads above.',
        group='head',
    )
    m.add(
        'cap',
        cut(f.cy(32.8, 0, 0, 704.2, 705.6), *(f.cy(3.2, *pol(10, 90 + 120 * i + 30), 700, 710) for i in range(3))),
        'steel 1.5 mm',
        'Pulls both inner rings together.',
        group='turns',
    )
    m.screws['M3x6 countersunk, low'] += 3
    bearing(m, f, '6706', 695.3, tag='_1')
    bearing(m, f, '6706', 700.2, tag='_2')
    pl = f.slab([*((*c, 6.0) for c in q), *((u + a, v + b, 6.0) for a, b in sq(15.5, 0))], 694, 706)
    pl = cut(
        pl,
        bore(f, 37, 695.3, 707),
        f.cy(34, 0, 0, 690, 700),
        *seat(f, 'S', u, v, 690, 710, 0, dirn=270),
        *(f.cy(3.3, *c, 696, 707) for c in q),
    )
    m.add('plate', pl, AL + ', plate 12 mm', 'Seat 37H7. Four M4 threads for the index arm.')
    m.add(
        'shim',
        cut(f.cy(36.9, 0, 0, 699.3, 700.2), f.cy(34, 0, 0, 690, 710)),
        'shim steel',
        'Between the outer rings, 0.03 mm thicker than the one between the inner rings.',
    )
    m.add(
        'shim_inner',
        cut(f.cy(32.6, 0, 0, 699.3, 700.2), f.cy(30.02, 0, 0, 690, 710)),
        'shim steel',
        'Between the inner rings.',
        group='turns',
    )
    pulley(m, f, 20, u, v, 682.3, 693.5, 5, 'pulley_small', hub=(15, 693.5, 699), flanged=True)
    belt(m, f, 60, 20, d, 270, 682.6, 692.6, T=237)
    motor(m, f, 'S', u, v, 706, 1, 0, shaft=23.5)
    m.screws['M3x16'] += 4
    m.screws['M4x35'] += 2
    [
        m.hole('Index arm', 'z', f.p(a * 16.213, -a * 16.213, 734), 4.5, 28, 'through, counterbore 8 x 4: rotary drive')
        for a in (-1, 1)
    ]
    return [m]


def heads():  # E-Metrology/R3 and E-Rotary/R3: flat motor in a C-shaped block, the bearing below it takes the push
    out = []
    for mc, ax, it, cy, q, sp, tipn in (
        ('E-Metrology', 'E-Metrology/R3', 'hollow servo', 2193.0, 'quill', 'spin', 'live centre tip'),
        ('E-Rotary', 'E-Rotary/R3', 'encoder servo', 2173.0, 'guided quill', 'shoe', 'friction shoe'),
    ):
        f = F(2, 1000.0, cy)
        m = unit(
            ax.replace('/', '_'),
            mc,
            ax,
            it,
            'head',
            'The motor turns the tip without a gear: one step is 0.01 degrees with 4,000 lines of the encoder divided by the drive. The bearing carries the push of the lift.',
            [tipn],
            [sp],
        )
        z = 685.2
        rot = mc == 'E-Rotary'
        b = f.bx(-29, 29, -29, 25 if rot else 29, z, 723.0)
        if not rot:
            b = cut(
                fuse(
                    b,
                    box(951, 971.5, 2180, 2186, 687.6, 716.4),
                    box(1017.4, 1049, 2158, 2164.5, 687.6, 716.4),
                    box(1028.5, 1049, 2158, 2166, 687.6, 716.4),
                ),
                box(970, 972.6, 2186, 2230, 686.4, 717.6),
            )  # an ear for each of the two carriages, and room for the heads beside the wall
        b = cut(
            b,
            *(
                Part.makeCylinder(1.25, 10, V(1000 + a, 2198.1, c), V(0, -1, 0))
                for a in ((-25.3, 25.3) if rot else ())
                for c in (688.7, 700.0, 711.0)
            ),
            f.bx(-21.6, 21.6, -30, 30, 692.2, 719.5),
            bore(f, 19, z - 1, z + 5.1),
            f.cy(22.3, 0, 0, z + 5, 693),
            *(f.cy(3.4, *c, 680, 700) for c in sq(15.5, 0)),
            *(f.cy(6.4, *c, 680, z + 1.9) for c in sq(15.5, 0)),
            *(f.cy(4.5, s * 6.314, s * 6.314, 718, 728) for s in (-1, 1)),
            *(f.cy(8.4, s * 6.314, s * 6.314, 718, 721.7) for s in (-1, 1)),
        )
        m.add(
            'housing',
            b,
            AL + ', one block',
            'Slot 43.2 mm wide for the motor, right through. Bearing seat 19H7 from below. The two M4 screws to the quill go in first, from inside.',
        )
        if not rot:
            m.parts[-1]['at'] = (
                [951, 971, 972.6, 978.4, 1017.4, 1029, 1049],
                [2158, 2164, 2166, 2180, 2186, 2222],
                [685.2, 687.6, 692.2, 716.4, 719.5, 723.0],
            )
        bearing(m, f, '6800', z)
        motor(m, f, 'P', 0, 0, 692.2, 1, 0, shaft=9.8)
        c = fuse(f.cy(10, 0, 0, z - 0.5, z + 4.9), f.cy(12.5, 0, 0, z - 0.6, z))
        if mc == 'E-Metrology':
            c = fuse(c, f.cy(8, 0, 0, 680, z))
            m.add(
                'tip',
                cut(c, f.cy(5.01, 0, 0, 682, 700)),
                'steel C45, turned',
                'Seat 10h6 for the bearing, bore 5H7 for the shaft of the motor, glued with bearing adhesive. The rubber ring sits on it.',
                group=sp,
            )
        else:
            c = fuse(c, f.cy(42, 0, 0, 682, z - 0.5))
            m.add(
                'shoe',
                cut(c, f.cy(5.01, 0, 0, 682.4, 700)),
                'steel C45, turned',
                'Seat 10h6, bore 5H7 for the shaft of the motor, glued.',
                group=sp,
            )
            m.add('pad', f.cy(42, 0, 0, 680, 682), 'rubber, NBR 2 mm', 'Glued on, then ground flat.', group=sp)
        if (
            rot
        ):  # the two carriages stand back to back, 6 mm apart: each gets an angle of its own, screwed on before the angles go to the housing
            for n_, s in (('left', -1), ('right', 1)):
                X = lambda a: 1000 + s * a
                bx_ = lambda a, b, *w: box(*sorted((X(a), X(b))), *w)
                hc = [(y, c) for y in (2205.5, 2220.5) for c in (694.0, 710.0)]
                a_ = cut(
                    fuse(bx_(0, 3, 2198, 2223, 683, 721), bx_(0, 29, 2198, 2202, 683, 719.5)),
                    *(Part.makeCylinder(1.7, 6, V(X(-1), y, c), V(s, 0, 0)) for y, c in hc),
                    *(Part.makeCone(3.2, 1.7, 1.5, V(X(-0.01), y, c), V(s, 0, 0)) for y, c in hc),
                    *(Part.makeCylinder(1.7, 6, V(X(25.3), 2197, c), V(0, 1, 0)) for c in (688.7, 700.0, 711.0)),
                    *(Part.makeCone(1.7, 3.2, 1.5, V(X(25.3), 2200.51, c), V(0, 1, 0)) for c in (688.7, 700.0, 711.0)),
                )
                m.add(
                    f'angle_{n_}',
                    a_,
                    'steel, milled from flat bar 30x40',
                    'First screw it to its carriage from the inner side (M3x6, heads flush), then both to the housing. The rails are screwed to their brackets last.',
                )
            m.screws.update({'M3x6 countersunk': 8, 'M3x10 countersunk': 6})
        m.screws['M3x8 countersunk'] += 4
        m.screws['M4x8 countersunk'] += 2
        out.append(m)
    return out


def nutrunners():  # A-Service-holder/R7: thin spindles in the jaws, both motors stand upright in front of the head
    out = []
    S = (('nutrunner-1', 985.0, 'jaw-1', 'spin-1', 129, 265), ('nutrunner1', 1015.0, 'jaw1', 'spin1', 150, 285))
    Z = (769.6, 780.6)
    for n, (it, cx, jaw, sp, T, th) in enumerate(S):
        f = F(2, cx, 2112.5)
        m = unit(
            'A-Service-holder_R7_' + jaw,
            'A-Service-holder',
            'A-Service-holder/R7',
            it,
            jaw,
            'Geared motor on the head, belt to the spindle in the jaw. The jaw moves by 1 mm across the belt, which the belt does not feel.',
            ['floating bit' + jaw[3:], 'M4 captive head' + jaw[3:]],
            [sp],
        )
        d = span(T, 20, 20)
        u, v = pol(d, th)
        b = fuse(f.bx(-7, 7, -9, 6.8, 713, 746), f.bx(-5, 5, -9, -4.2, 695, 714))
        m.add(
            'body',
            cut(
                b,
                f.cy(8.5, 0, 0, 712, 750),
                bore(f, 10, 714.2, 717.3),
                bore(f, 10, 740.8, 747),
                f.cy(9, 0, 0, 712, 714.3),
                *(f.cy(2.05, a, -6.5, 694, 703) for a in (-2.6, 2.6)),
            ),
            AL,
            'Stands on the jaw. Its flat back slides on the housing of the jaw drive with 0.1 mm of play and takes the turning force. Grease that face.',
        )
        sh = fuse(f.cy(6, 0, 0, 714, 786), f.cy(8, 0, 0, 706, 714.2))
        m.add(
            'spindle',
            cut(sh, f.cy(3.5, 0, 0, 705, 726)),
            'steel, 6h6',
            'Bore 3.5 below, 20 deep, for a 3 mm hexagon key cut to 29 mm, glued in with retaining compound: it stands out 9 mm.',
            group=sp,
        )
        m.add(
            'hexagon',
            f.poly([pol(3 / math.sqrt(3), 60 * i) for i in range(6)], 697, 726),
            'hexagon key 3 mm',
            'Straight end of a key, ground flat to 29 mm, glued in with retaining compound. It reaches 2 mm into the screw that waits in the jaw.',
            group=sp,
        )
        m.screws['hexagon key 3 mm'] += 1
        m.screws['M4x16'] += 1  # waits in the jaw and holds the finger
        bearing(m, f, 'MR106', 714.2, tag='_1')
        bearing(m, f, 'MR106', 740.8, tag='_2')
        m.add('ring', cut(f.cy(8.6, 0, 0, 743.9, 744.6), f.cy(6, 0, 0, 740, 750)), BU, '', buy=True, group='turns')
        m.screws['shaft ring 6x0.7'] += 1
        pulley(m, f, 20, 0, 0, *Z, 6, 'pulley_big', hub=(15, Z[1], 786), flanged=True)
        pulley(m, f, 20, u, v, *Z, 8, 'pulley_small', hub=(15, Z[1], 785), flanged=True, grp='head')
        belt(m, f, 20, 20, d, th, Z[0] + 1, Z[1] - 1, T=T)
        motor(m, f, 'G10', u, v, 787, 1, 0)
        m.parts[-1]['group'] = m.parts[-2]['group'] = 'head'
        m.add(
            'home_flag',
            cut(
                fuse(f.cy(17, u, v, 765.3, 769.4), half(f, 28, u, v, 761.4, 765.4, 1)),
                f.cy(8.05, u, v, 765.4, 770),
                f.across(2.5, u, v, 766.9, 12),
            ),
            FLAG,
            'Sits on the end of the shaft of the gearhead, below the pulley: both pulleys have 20 teeth, so it turns like the spindle. Bore 8H7, 4 deep. One thread M3 for a set screw on the flat of the shaft. '
            + SETS,
            group='head',
        )
        m.screws['set screw M3x4'] += 1
        [
            m.hole(jaw, 'z', f.p(a, -6.5, 685), 2.9, 10, 'through, countersunk from below: body of the nutrunner')
            for a in (-2.6, 2.6)
        ]
        m.screws['M2.5x16 countersunk'] += 2
        m.screws['M4x10 countersunk'] += 4
        m.may |= {('spindle', '# ' + jaw)}
        out.append(m)
    m = out[0]
    g = F(2, 1000.0, 2112.5)
    C1 = [(-15 + pol(span(129, 20, 20), 265)[0], pol(34.5, 265)[1]), (15 + pol(45, 285)[0], pol(45, 285)[1])]
    p = g.slab([(-35, -57, 6), (43, -65, 6), (-36, 22, 6), (43, 22, 6)], 781, 787)
    p = p.common(g.bx(-42, 49, -70, 28.5, 780, 790))
    p = fuse(
        p, g.bx(-42, 42, 24.5, 28.5, 746, 787), g.bx(-42, -15, 16, 28.5, 746, 750), g.bx(15, 42, 16, 28.5, 746, 750)
    )
    p = cut(
        p,
        g.bx(-15, 15, 20, 30, 740, 772),
        *(c for i, a in enumerate(C1) for c in head(g, 'G10', 'A-Service-holder/R7', f'hanger {i + 1}', *a, 787, 1, 6)),
        g.slab([(-15, 0, 12), (15, 0, 12)], 780, 790),
        *(g.cy(3.4, a, 22.1, 740, 752) for a in (-37, -20, 20, 37)),
        *(g.cy(5.8, a, 22.1, 748.4, 752) for a in (-37, -20, 20, 37)),
    )
    p = cut(p, *(g.cy(2.5, a, -60.3, 780, 788) for a in (-9, 17)))
    m.add(
        'hanger',
        p,
        'steel S235, 6 and 4 mm sheet, welded',
        'Stands on the receiver and carries both motors. Two bores 25H7 for the centring of the gearheads, their holes are countersunk from below. Two threads M3 for the bracket of the home switches.',
        group='head',
    )
    [
        m.hole('receiver', 'z', g.p(a, 22.1, 746), 2.5, 12, 'M3 thread, 10 deep: hanger of the motors')
        for a in (-37, -20, 20, 37)
    ]
    m.screws['M3x10 countersunk'] += 4
    return out


def assembly():  # H-Assembly-jig/R7: two screwdriver spindles through the beam, motors above it
    out = []
    P = [(0, 10, 3), (0, -10, 3), (-25, -33, 3), (25, -33, 3)]
    g = F(2, 1000.0, 2155.0)
    d = span(165, 40, 20)
    cc = [(-25 - d, 0), (25 + d, 0)]
    for s, it in ((-1, 'feed spindle-25'), (1, 'feed spindle25')):
        n = it[-3:] if s < 0 else '25'
        f = F(2, 1000.0 + 25 * s, 2155.0)
        m = unit(
            f'H-Assembly-jig_R7_{n}',
            'H-Assembly-jig',
            'H-Assembly-jig/R7',
            it,
            'plunge',
            '2 to 1 belt above the beam, the spindle passes through a hole in it.',
            ['quill' + n, 'socket' + n, 'index' + n],
            ['feed' + n],
        )
        th = 0 if s > 0 else 180
        q = [(a * 5.091, b * 5.091) for a in (-1, 1) for b in (-1, 1)]
        (
            m.add(
                'body',
                cut(
                    f.bx(-9, 9, -9, 9, 538, 580),
                    f.cy(9, 0, 0, 530, 590),
                    bore(f, 12, 537, 542),
                    bore(f, 12, 571.5, 575),
                    *(f.cy(1.6, *c, 575.6, 581) for c in q),
                ),
                AL,
                'Bearing seats 12H7. Bore the upper one from below with a boring bar.',
            )
            if False
            else m.add(
                'body',
                cut(
                    f.bx(-9, 8.6, -9, 9, 538, 580),
                    f.cy(9.2, 0, 0, 530, 590),
                    bore(f, 12, 537, 542),
                    bore(f, 12, 555, 558.5),
                    f.cy(12.02, 0, 0, 537, 558.5),
                    *(f.cy(1.6, *c, 572, 581) for c in q),
                ),
                AL,
                'Bore 12H7 from below, 20.5 deep: both bearings with a spacer ring between.',
            )
        )
        bearing(m, f, 'MR128', 538.4, tag='_1')
        bearing(m, f, 'MR128', 555, tag='_2')
        m.add(
            'spacer',
            cut(f.cy(11.9, 0, 0, 541.9, 555), f.cy(10.6, 0, 0, 530, 560)),
            'aluminium tube',
            'Between the outer rings.',
        )
        m.add(
            'sleeve',
            cut(f.cy(9.6, 0, 0, 541.9, 555), f.cy(8.02, 0, 0, 530, 560)),
            'steel, turned',
            'Between the inner rings.',
            group='turns',
        )
        m.add(
            'spindle',
            cut(
                fuse(f.cy(8, 0, 0, 527, 609.3), f.cy(9.6, 0, 0, 537.4, 538.4), f.cy(6, 0, 0, 520, 527.1)),
                f.cy(3.3, 0, 0, 597, 610),
                f.cy(2.9, 0, 0, 519, 540),  # a key of 2.5 mm measures 2.89 across its corners
            ),
            'steel, 8h6',
            'M4 thread above. Bore 2.9 below, 20 deep, for a 2.5 mm hexagon key cut to 23 mm, glued in with retaining compound: it stands out 3 mm.',
            group='feed' + n,
        )
        m.add(
            'sleeve_2',
            cut(f.cy(9, 0, 0, 558.5, 598.4), f.cy(8.02, 0, 0, 550, 600)),
            'steel tube 9x8',
            'Between bearing and pulley.',
            group='turns',
        )
        u, v = pol(d, th)
        pulley(m, f, 40, 0, 0, 598.4, 609.4, 8, 'pulley_big')
        pulley(m, f, 20, u, v, 598.4, 609.4, 5, 'pulley_small', hub=(15, 609.4, 615), flanged=True)
        belt(m, f, 40, 20, d, th, 599, 609, T=165)
        m.add(
            'home_flag',
            cut(
                fuse(f.cy(14, 0, 0, 609.4, 624.1), half(f, 28, 0, 0, 624, 628, 1)),
                f.cy(4.2, 0, 0, 600, 640),
                f.cy(8.6, 0, 0, 621, 640),
            ),
            FLAG,
            'Holds the pulley and goes up through the plate. Bore 4.2, countersunk at the ground of the bore of 8.6. '
            + SETS,
            group='turns',
        )
        m.screws['M4x20 countersunk'] += 1
        motor(m, f, 'S', u, v, 620, 1, 0, shaft=23)
        m.may |= {
            ('home_flag', '# H-Assembly-jig_R7_-25 plate')
        }  # through its bore of 16. Its disc turns 4 mm above it: src/switchholder.py
        m.hole('beam', 'z', f.p(0, 0, 596), 10, 16, 'through, opening for the spindle')
        m.screws['M3x12'] += 4
        m.screws['hexagon key 2.5 mm'] += 1
        out.append(m)
    m = out[0]
    pl = g.slab([*((c[0] + a, b, 6.0) for c in cc for a, b in sq(15.5, 0)), *((a, b, 7.0) for a, b, _ in P)], 612, 620)
    pl = cut(
        pl,
        *(t for c in cc for t in seat(g, 'S', *c, 610, 622, 0)),
        *(g.cy(3.4, a, b, 610, 622) for a, b, _ in P),
        *(g.cy(16, a, 0, 611, 621) for a in (-25, 25)),
        *(g.cy(2.5, a, 17.4, 611, 621) for a in (-12, 12)),
    )
    m.add(
        'plate',
        pl,
        AL + ', plate 8 mm',
        'Carries both motors, holes as slots to tension the belts. Two bores of 16 for the flags of the home switches, two threads M3 for their bracket.',
    )
    for i, (a, b, _) in enumerate(P):
        post(m, g, 3, 6, a, b, 596, 612, f'post_{i + 1}')
        m.hole('beam', 'z', g.p(a, b, 596), 2.5, 12, 'M3 thread, 10 deep, post of the motor plate')
    m.screws['M3x30'] += 4
    return out


def form_press():  # H-Form-press/R4: geared motor straight on the folding shaft
    f = F(1, 1055.0, 579.0)
    m = unit(
        'H-Form-press_R4',
        'H-Form-press',
        'H-Form-press/R4',
        'Brake servo',
        'fixed',
        '20 to 1 gearhead straight on the folding leaf. A belt would have been overloaded by the 8.4 Nm.',
        ['Shaft'],
        ['fold'],
    )
    h = cut(f.cy(30, 0, 0, 2433.1, 2445.4), f.cy(14.02, 0, 0, 2430, 2450), f.bx(-2.5, 2.5, 5, 9.3, 2430, 2450))
    m.add(
        'hub',
        h,
        'steel C45',
        'Bore 14H7 with 5 mm keyway. Welded to the cheek, fillet 3 mm where the cheek lies behind it.',
        group='fold',
    )
    motor(m, f, 'P20', 0, 0, 2454, 1, 0, shaft=20)
    q = [(a, b) for a in (-15, 20) for b in (-45, -65)]
    m.add(
        'plate',
        cut(f.bx(-30, 30, -75, 30, 2446, 2454), f.cy(44, 0, 0, 2440, 2460), *(f.cy(5.5, *c, 2440, 2460) for c in q)),
        'steel S235, 8 mm',
        'In front of the stand. Mark the four holes of the gearhead from the gearhead that was delivered.',
    )
    [m.hole('Gear stand', 'y', f.p(*c, 2454), 4.2, 15, 'M5 thread, 13 deep: plate of the gearhead') for c in q]
    m.screws['M5x20'] += 8
    m.screws['key 5x5x12'] += 1
    m.may |= {('hub', 'motor_shaft')}
    return [m]


def mill():  # H-Mill-drill/R5: collet chuck with a straight shank in the drawn spindle housing, servo beside it
    f = F(2, 1000.0, 2240.0)
    m = unit(
        'H-Mill-drill_R5',
        'H-Mill-drill',
        'H-Mill-drill/R5',
        'Spring draw spindle',
        'quill',
        'Collet chuck C10-ER11 in two bearings, 1 to 1 belt with 30 teeth, which leaves enough wall round the 14 mm motor shaft.',
        [],
        ['bit'],
    )
    d = span(180, 30, 30)
    th = 220
    u, v = pol(d, th)
    P = [(15, 15), (15, -15), (-15, 15)]
    m.add(
        'chuck',
        fuse(f.cy(19, 0, 0, 617, 639), f.cy(12.6, 0, 0, 638, 641), f.cy(10, 0, 0, 640, 694)),
        BU,
        'C10-ER11, shank cut to 53 mm',
        buy=True,
        group='bit',
    )
    m.screws['collet chuck C10-ER11 100 mm with 5 mm collet'] += 1
    bearing(m, f, '6900', 641, tag='_1')
    bearing(m, f, '6900', 666, tag='_2')
    m.add(
        'sleeve_1',
        cut(f.cy(13, 0, 0, 647, 666), f.cy(10.02, 0, 0, 640, 670)),
        'steel, turned',
        'Between the inner rings.',
        group='turns',
    )
    m.add(
        'sleeve_2',
        cut(f.cy(13, 0, 0, 672, 675.5), f.cy(10.02, 0, 0, 670, 680)),
        'steel, turned',
        'Between bearing and pulley.',
        group='turns',
    )
    H_ = 'Drill spindle housing'
    m.hole(H_, 'z', f.p(0, 0, 640), 22, 7, 'H7, 7 deep: bearing seat')
    m.hole(H_, 'z', f.p(0, 0, 673), 22, 7, 'H7, 7 deep: bearing seat')
    m.hole(H_, 'z', f.p(0, 0, 673), 16, 33, 'through, opening between the seats')
    [m.hole(H_, 'z', f.p(*c, 673), 3.3, 14, 'M4 thread, 12 deep: post of the motor plate') for c in P]
    pulley(m, f, 30, 0, 0, 675.5, 686.5, 10, 'pulley_big', hub=(20, 686.5, 693), flanged=True)
    pulley(m, f, 30, u, v, 675.5, 686.5, 14, 'pulley_small', hub=(22, 686.5, 692), flanged=True)
    belt(m, f, 30, 30, d, th, 676, 686, T=180)
    motor(m, f, 'V', u, v, 696, 1, 0, shaft=24)
    pl = f.slab(
        [(0, 0, 16), *((*c, 7.0) for c in P), (28, 14, 7), *((u + a, v + b, 7.0) for a, b in sq(24.75, 0))], 688, 696
    )
    m.add(
        'plate',
        cut(
            pl,
            f.cy(26, 0, 0, 680, 700),
            *seat(f, 'V', u, v, 680, 700, 0, dirn=th),
            *(f.cy(4.5, *c, 680, 700) for c in P),
            *(f.cy(4.5, a, 14, 680, 700) for a in (10, 25)),
        ),
        AL + ', plate 8 mm',
        'Holes as slots to tension the belt.',
    )
    lug = f.bx(-9, 31, 8, 20, 696, 746)
    m.add(
        'lug',
        cut(
            lug,
            *(f.cy(3.3, a, 14, 690, 708) for a in (10, 25)),
            *(Part.makeCylinder(2.75, 20, V(*f.p(0, 5, w)), V(0, 1, 0)) for w in (706.25, 739.75)),
        ),
        AL,
        'Ties the motor plate to the ram.',
    )
    [post(m, f, 4, 8, *c, 673, 688, f'post_{i + 1}') for i, c in enumerate(P)]
    m.screws['M4x25'] += 3
    m.screws['M4x16 countersunk'] += 2
    m.screws['M5x16'] += 4
    return [m]


def saw():  # H-Stock-saw/R6: arbor in two 6003 bearings, servo with gearhead behind it
    f = F(0, 2120.0, 725.0)
    m = unit(
        'H-Stock-saw_R6',
        'H-Stock-saw',
        'H-Stock-saw/R6',
        'Head',
        'head',
        '5 to 1 gearhead and a 1 to 1 belt HTD5M 15 mm wide: a 3 mm belt was overloaded by the cutting torque.',
        ['Arbor'],
        ['spin'],
    )
    d = span(225, 20, 20, 5.0)
    u, v = pol(d, 180)
    b = fuse(f.bx(-33, 33, -31, 31, 769, 817), f.bx(-32, 33, -31, -22, 725, 770))
    b = cut(
        b,
        bore(f, 35, 803.2, 818),
        bore(f, 35, 768, 781.2),
        f.cy(29, 0, 0, 760, 820),
        *(f.cy(4.2, a, 25, 768, 785) for a in (-26, 26)),
        *(f.bx(-60, 40, -22.01, -22, 0, 0) for _ in ()),
        *(Part.makeCylinder(2.75, 12, V(*f.p(a, -32, 741)), V(0, 0, 1)) for a in (-22, 22)),
    )
    b = cut(b, f.bx(-34, 34, -31.5, -30.2, 814, 818))
    m.add(
        'housing',
        b,
        AL + ', one block',
        'Step of 0.8 mm at the lower front edge, clear of the index drive. Bearing seats 35H7. The floor carries the carriage of the lift, its holes stay as drawn for the head.',
    )
    sh = fuse(
        f.cy(20, 0, 0, 816, 868),
        f.cy(44, 0, 0, 862, 868),
        f.cy(20, 0, 0, 867, 869.4),
        f.cy(24, 0, 0, 813.2, 817),
        f.cy(17, 0, 0, 770.5, 814),
        f.cy(15, 0, 0, 748.9, 771),
    )
    m.add(
        'arbor',
        cut(sh, f.cy(5.0, 0, 0, 740, 765), f.cy(6.8, 0, 0, 846, 871)),
        'steel C45, turned and ground',
        'Seats 17h6 and 15h6, nose 20h6 for the bore of the blade. M6 thread behind, M8 thread in front. Turn the flange for the blade in the same clamping as the seats.',
        group='spin',
    )
    m.add(
        'flange',
        cut(
            f.cy(44, 0, 0, 870, 876),
            f.cy(8.4, 0, 0, 869, 877),
            Part.makeCone(4.2, 8.2, 4.0, V(*f.p(0, 0, 872.05)), V(1, 0, 0)),
            f.cy(20.4, 0, 0, 869, 870.6),
            f.cy(30, 0, 0, 869, 870.3),
        ),
        'steel C45, turned',
        'Presses the blade with a ring 30 to 44 mm. Countersunk M8 screw, the pull of 10 kN holds five times the cutting torque.',
        group='spin',
    )
    m.screws['M8x25 countersunk'] += 1
    m.may |= {('flange', '# Slitting blade'), ('arbor', '# Slitting blade')}
    bearing(m, f, '6003', 803.2, tag='_1')
    bearing(m, f, '6003', 771.2, tag='_2')
    m.add(
        'sleeve',
        cut(f.cy(21, 0, 0, 781.2, 803.2), f.cy(17.02, 0, 0, 780, 810)),
        'steel, turned',
        'Between the inner rings.',
        group='turns',
    )
    pulley(m, f, 20, 0, 0, 749, 766, 15, 'pulley_big', p=5.0)
    pulley(m, f, 20, u, v, 749, 766, 14, 'pulley_small', p=5.0)
    belt(m, f, 20, 20, d, 180, 750, 765, p=5.0, T=225, width=15)
    m.add(
        'sleeve_2',
        cut(f.cy(20, 0, 0, 766, 771.2), f.cy(17.02, 0, 0, 770.5, 775), f.cy(15.02, 0, 0, 760, 775)),
        'steel, turned',
        'Between pulley and bearing.',
        group='turns',
    )
    m.add(
        'end_washer',
        cut(f.cy(22, 0, 0, 746, 748.8), f.cy(6.2, 0, 0, 740, 750)),
        'steel 3 mm',
        'Countersunk.',
        group='turns',
    )
    pl = cut(
        fuse(f.bx(-94, 33, -21.9, 31, 737, 745), f.bx(-94, -33.2, -31, -21, 737, 745)),
        f.cy(26, 0, 0, 730, 750),
        f.slab([(u - 2, 0, 15), (u + 2, 0, 15)], 730, 750),
        *(f.cy(5.5, a, 25, 730, 750) for a in (-26, 26)),
        *(Part.makeCylinder(2.1, 12, V(*f.p(a, -22, 741)), V(0, 0, 1)) for a in (-22, 22)),
    )
    m.add(
        'plate',
        pl,
        'steel S235, 8 mm',
        'Carries gearhead and motor. Mark the four holes of the gearhead from the gearhead that was delivered, 4 mm long slots along the belt.',
    )
    motor(m, f, 'V5', u, v, 737, -1, 0, shaft=31)
    [post(m, f, 5, 10, a, 25, 745, 769, f'post_{i + 1}') for i, a in enumerate((-26, 26))]
    m.screws['M5x45'] += 2
    m.screws['M5x20'] += 6
    m.screws['M6x16 countersunk'] += 1
    m.screws['dowel pin 3x10'] += 1
    return [m]


def lathe():  # H-Turning/R5: spindle in two 6006 bearings, servo beside it, 3 to 1 belt under the head
    f = F(2, 1000.0, 2240.0)
    m = unit(
        'H-Turning_R5',
        'H-Turning',
        'H-Turning/R5',
        'Servo spindle',
        'fixed',
        '3 to 1 belt HTD5M 9 mm. The spindle carries the chuck on a flange, two bearings 48 mm apart.',
        [],
        ['spin'],
    )
    d = span(425, 60, 20, 5.0)
    th = 30
    u, v = pol(d, th)
    P = [(a, b) for a in (-41, 41) for b in (-41, 41)]
    b = cut(
        f.bx(-48, 48, -48, 48, 725.2, 800),
        f.cy(80, 0, 0, 720, 738.4),
        bore(f, 55, 738, 751.4),
        bore(f, 55, 787, 801),
        f.cy(47, 0, 0, 730, 801),
        *(f.cy(5, *c, 780, 801) for c in P),
    )
    m.add('housing', b, AL + ', one block', 'Bearing seats 55H7 in one clamping. Four M6 threads above, 18 deep.')
    sp = fuse(f.cy(74, 0, 0, 725, 736), f.cy(37, 0, 0, 735, 738.4), f.cy(30, 0, 0, 738, 821.8))
    q = [(s * 21.327, s * 21.327) for s in (-1, 1)]
    m.add(
        'spindle',
        cut(sp, *(f.cy(4.2, *c, 720, 740) for c in q), f.cy(6.8, 0, 0, 800, 822)),
        'steel C45, turned and ground',
        'Seats 30h6. Two M5 threads for the chuck, M8 thread above. Runs true within 0.01 mm at the flange.',
        group='spin',
    )
    bearing(m, f, '6006', 738.4, tag='_1')
    bearing(m, f, '6006', 787, tag='_2')
    m.add(
        'sleeve',
        cut(f.cy(37, 0, 0, 751.4, 787), f.cy(30.02, 0, 0, 750, 790)),
        'steel, turned',
        'Between the inner rings.',
        group='turns',
    )
    m.add(
        'sleeve_2',
        cut(f.cy(37, 0, 0, 800, 811), f.cy(30.02, 0, 0, 790, 820)),
        'steel, turned',
        'Between bearing and pulley.',
        group='turns',
    )
    pulley(m, f, 60, 0, 0, 811, 822, 30, 'pulley_big', p=5.0)
    pulley(m, f, 20, u, v, 811, 822, 14, 'pulley_small', p=5.0)
    belt(m, f, 60, 20, d, th, 812, 821, p=5.0, T=425, width=9)
    m.add(
        'end_washer',
        cut(f.cy(44, 0, 0, 822, 824.4), f.cy(8.2, 0, 0, 820, 830)),
        'steel 2.5 mm',
        'Countersunk.',
        group='turns',
    )
    pl = f.slab([*((*c, 7.0) for c in P), *((u + a, v + b, 8.0) for a, b in sq(24.75, 0))], 800, 808)
    m.add(
        'plate',
        cut(
            pl,
            f.bx(-60, 51, 71, 110, 790, 810),
            f.cy(41, 0, 0, 790, 810),
            *seat(f, 'VB', u, v, 790, 810, 0, dirn=th),
            *(f.cy(6.6, *c, 790, 810) for c in P),
        ),
        'steel S235, 8 mm',
        'Closes the upper bearing seat and carries the motor, holes as slots to tension the belt.',
    )
    motor(m, f, 'VB', u, v, 800, -1, 0, shaft=26)
    [post(m, f, 6, 12, *c, 808, 825, f'post_{i + 1}') for i, c in enumerate(P)]
    [m.hole('Head', 'z', f.p(*c, 850), 6.6, 25, 'through, counterbore: spindle housing') for c in P]
    m.screws['M6x65'] += 4
    m.screws['M5x20'] += 4
    m.screws['M8x20 countersunk'] += 1
    m.screws['dowel pin 3x10'] += 1
    return [m]


def turners():  # N06: one bearing block on each jaw, 2 to 1 belt between block and cheek
    out = []
    f = F(0, 2077.5, 710.0)
    d = span(264, 40, 20)
    for s, it, jaw, sp, ck in (
        (-1, 'Braked rotary-1', 'jaw-1', 'turn-1', 'Cheek-1'),
        (1, 'Braked rotary1', 'jaw1', 'turn1', 'Cheek1'),
    ):
        W = lambda a: a if s < 0 else 2000.0 - a
        o = lambda a, b: (min(W(a), W(b)), max(W(a), W(b)))
        m = unit(
            'N06_R4_' + jaw,
            'N06',
            'N06/R4',
            it,
            jaw,
            '2 to 1 belt between bearing block and cheek. The closing force goes through the pulley into the inner rings.',
            [],
            [sp],
        )
        th = 90 if s < 0 else 0
        yr = -5.5 if s < 0 else 6.5  # middle of the guide rail under the jaw
        u, v = pol(d, th)
        b = fuse(
            f.bx(-20, 20, -20, 20, *o(871, 884.5)),
            f.bx(-22, 22, 0, v + 22, *o(871, 884.5)) if s < 0 else f.bx(0, u + 22, -20, 22, *o(871, 884.5)),
        )
        b = cut(
            b,
            bore(f, 24, *o(871.9, 885)),
            f.cy(20, 0, 0, *o(870, 873)),
            *(
                [f.cy(3.4, u + a, v + c, *o(870, 886)) for a, c in sq(15.5, 0)]
                if s < 0
                else seat(f, 'S', u, v, *o(870, 886), 0, dirn=0)
            ),
            *([f.cy(9, u, v, *o(870, 886))] if s < 0 else []),
            *(f.cy(3.3, a, c, *o(870, 880.5)) for a, c in ((-17, 13), (17, -11))),
            f.bx(
                yr - 3.8, yr + 3.8, -20.5, -19.0, *o(870, 885)
            ),  # seat of the rail MGN7 that guides the jaw, see slides.py
            Part.makeCylinder(0.8, 6, FreeCAD.Vector(W(881), 2077.5 + yr, 690.5), FreeCAD.Vector(0, 0, 1)),
        )
        m.add(
            'block',
            b,
            AL + ', plate 15 mm milled to 13.5',
            'Bearing seat 24H7 for two bearings. Two M4 threads for the closing slide, 9 deep, two shim washers of 1 mm between them. Groove 7.6 wide and 1 deep in the bottom for the rail MGN7, with one thread M2, 5 deep.'
            + (
                ' Holes of the motor as slots.'
                if s > 0
                else ' The motor stands on four spacers: put a shim under them to tension the belt, or turn the block of the motor by hand and tighten.'
            ),
        )
        for i, w in enumerate((871.9, 879.4)):
            bearing(m, f, '6802', o(w, w + 5)[0], tag=f'_{i + 1}')
        m.add(
            'spacer',
            cut(f.cy(23.9, 0, 0, *o(876.9, 879.4)), f.cy(21, 0, 0, *o(870, 880))),
            'steel, turned',
            'Between the outer rings.',
        )
        m.add(
            'sleeve',
            cut(f.cy(18, 0, 0, *o(876.9, 879.4)), f.cy(15.02, 0, 0, *o(870, 880))),
            'steel, turned',
            'Between the inner rings.',
            group='turns',
        )
        m.add(
            'sleeve_2',
            cut(f.cy(18, 0, 0, *o(884.4, 885)), f.cy(15.02, 0, 0, *o(870, 890))),
            'shim steel',
            '',
            group='turns',
        )
        pulley(
            m,
            f,
            40,
            0,
            0,
            *o(885, 896),
            15,
            'pulley_big',
            note='Two M3 threads at 13 mm from the centre for the cheek.',
        )
        m.add(
            'shaft',
            cut(
                fuse(f.cy(15, 0, 0, *o(872, 897)), f.cy(34, 0, 0, *o(896, 898))),
                f.cy(5, 0, 0, *o(870, 888)),
                *(f.cy(3.4, a, 0, *o(890, 899)) for a in (-13, 13)),
            ),
            'steel C45, turned 15h6',
            'Flange for the cheek, M6 thread behind.',
            group=sp,
        )
        m.add(
            'end_washer',
            cut(f.cy(19, 0, 0, *o(870.4, 871.9)), f.cy(6.2, 0, 0, *o(860, 880))),
            'steel 1.5 mm',
            'Countersunk, low head.',
            group='turns',
        )
        if s < 0:
            motor(m, f, 'S', u, v, 898, 1, 0, shaft=14)
            pulley(
                m,
                f,
                20,
                u,
                v,
                884.9,
                895.9,
                5,
                'pulley_small',
                flanged=True,
                note='Without hub, glued and with one grub screw between two teeth.',
            )
            [post(m, f, 3, 5, u + a, v + c, 884.5, 898, f'post_{i + 1}') for i, (a, c) in enumerate(sq(15.5, 0))]
            m.screws['M3x30 countersunk'] += 4
        else:
            motor(m, f, 'S', u, v, W(871), 1, 0, shaft=23.5)
            pulley(m, f, 20, u, v, *o(885, 896), 5, 'pulley_small', hub=(15, *o(879, 885)), flanged=True)
            m.screws['M3x18'] += 4
        belt(m, f, 40, 20, d, th, *o(885.6, 895.6), T=264)
        [m.hole(ck, 'x', f.p(a, 0, W(908)), 3.4, 10, 'through, countersunk from the grip side') for a in (-13, 13)]
        m.screws['M3x20 countersunk'] += 2
        m.screws['M6x12 countersunk, low'] += 1
        out.append(m)
    return out


def wire_reel():  # N07/R11
    f = F(1, 690.0, 585.0)
    m = unit(
        'N07_R11',
        'N07',
        'N07/R11',
        'payoff cartridge',
        'fixed',
        'The gearhead is bolted behind the pedestal, its shaft carries the mandrel of the reel.',
        [],
        ['payoff'],
    )
    motor(m, f, 'P5', 0, 0, 2319.5, -1, 0)
    s = fuse(
        f.cy(23, 0, 0, 2322, 2353),
        f.cy(70, 0, 0, 2352, 2358),
        f.cy(20, 0, 0, 2357, 2436),
        f.cy(16, 0, 0, 2436, 2452) if False else f.cy(20, 0, 0, 2430, 2436),
    )
    m.add(
        'mandrel_hub',
        cut(
            s,
            f.cy(14.02, 0, 0, 2320, 2356),
            f.bx(-2.5, 2.5, 5, 9.3, 2320, 2356),
            f.cy(6.8, 0, 0, 2414, 2437),
            f.cy(5.2, 25, 0, 2350, 2360),
        ),
        'steel C45, turned',
        'Bore 14H7 with keyway 5 mm, 34 deep. Turn the 20 mm mandrel to the bore of the reel that is delivered. M8 thread in the end, hole for a driving pin at 25 mm.',
        group='payoff',
    )
    m.add(
        'reel',
        cut(f.cy(178, 0, 0, 2358.2, 2426), f.cy(20.2, 0, 0, 2350, 2430)),
        BU,
        'the reel as delivered',
        buy=True,
        group='payoff',
    )
    m.screws['M8x25'] += 1
    m.screws['washer 8x40, large'] += 1
    m.screws['key 5x5x28'] += 1
    m.screws['M5x35'] += 4
    m.may |= {('mandrel_hub', 'motor_shaft'), ('mandrel_hub', '# lead')}
    return [m]


def tip():  # N08/R5: hollow-shaft motor under the lift
    f = F(2, 1000.0, 2343.75)
    m = unit(
        'N08_R5',
        'N08',
        'N08/R5',
        'theta drive',
        'z',
        'Hollow-shaft motor size 8 with the suction nozzle in its shaft. The tip only turns by 90 degrees, so the hose bends along.',
        ['vacuum tip'],
        ['theta'],
    )
    b = fuse(
        f.bx(-10.5, 10.5, -12, 12, 698, 700),
        f.bx(-10.5, 10.5, -12, -10.2, 659.5, 700),
        f.bx(-10.5, 10.5, 10.2, 12, 659.5, 700),
        f.bx(-10.5, 10.5, -12, 12, 659.5, 661.5),
    )
    m.add(
        'bracket',
        cut(b, f.cy(4.5, 0, 0, 690, 705), f.cy(15.2, 0, 0, 650, 662), *(f.cy(2.2, *c, 650, 662) for c in sq(8, 0))),
        'steel sheet 1.8 mm, bent and closed by a weld',
        'Frame for the motor.',
    )
    m.add('motor', f.bx(-10, 10, -10, 10, 661.5, 691.5), BU, 'NEMA 8 hollow shaft 5/2.5 mm, 30 mm long', buy=True)
    m.add('hollow_shaft', f.cy(5, 0, 0, 648, 661.4), BU, '', buy=True, group='theta')
    m.add('nozzle', f.cy(0.9, 0, 0, 641, 648), BU, 'suction nozzle Juki 502, 503, 504', buy=True, group='theta')
    m.add(
        'elbow',
        cut(
            f.bx(-14, 5, -5, 5, 691.8, 697.6),
            f.cy(5, 0, 0, 690, 695),
            Part.makeCylinder(1.5, 16, V(*f.p(-15, 0, 694.8)), V(1, 0, 0)),
        ),
        'PETG, printed',
        'Pushed on the rear end of the hollow shaft with an O-ring 5x1, the hose leaves sideways. Brush it once with thin epoxy, a printed wall lets air through.',
        group='theta',
    )
    m.add(
        'hose_tail',
        cut(
            Part.makeCylinder(1.48, 15, V(*f.p(-22, 0, 694.8)), V(1, 0, 0)),
            Part.makeCylinder(1.0, 17, V(*f.p(-23, 0, 694.8)), V(1, 0, 0)),
        ),
        BU,
        'Brass tube 3 x 0.5 mm, 15 mm long, glued 7 mm deep into the elbow with epoxy. The hose 4 x 2.5 is pushed over the other 8 mm.',
        buy=True,
        group='theta',
    )
    m.screws['brass tube 3x0.5 mm, 15 mm'] += 1
    m.screws['M2x5 countersunk'] += 4
    m.screws['O-ring 5x1'] += 1
    m.screws['suction nozzle Juki 502, 503, 504 with holder for a 5 mm hollow shaft'] += 1
    m.screws['M4x8 countersunk'] += 1
    m.may |= {('elbow', '# Z servo')}
    # The tip stands in the tape and through the window of the cover: src/feeds.py makes both openings, heights() in src/product.py checks how deep
    m.may |= {('nozzle', f'# N08_F6 {p}') for p in ('grooved_plate', 'cover_plate')}
    return [m]


def driver():  # N11/R4: screwdriver spindle, geared motor above in front of the slide
    f = F(2, 1070.0, 2217.5)
    m = unit(
        'N11_R4',
        'N11',
        'N11/R4',
        'torque spindle',
        'Z',
        'The motor stands in front of the slide and drives the spindle over a short belt through a pocket in the slide.',
        ['rotor', 'hex envelope', 'encoder index', 'vacuum seal'],
        ['bit'],
    )
    d = span(153, 20, 20)
    th = 304
    u, v = pol(d, th)
    q = [(a * 7.4, b * 7.4) for a in (-1, 1) for b in (-1, 1)]
    air = q[1:3]  # two corners hold the sleeve that leads the vacuum to the screw
    m.add(
        'nose',
        (
            cut(
                f.bx(-10, 10, -10, 10, 675.2, 720),
                f.cy(9.5, 0, 0, 670, 725),
                bore(f, 16, 676.8, 682),
                f.cy(12, 0, 0, 670, 677),
                bore(f, 16, 676.8, 711),
                *(f.cy(2.5, *c, 712, 721) for c in q),
            )
            if False
            else cut(
                f.bx(-10, 10, -10, 10, 675.2, 720),
                f.cy(9.5, 0, 0, 670, 725),
                bore(f, 16, 674, 682),
                bore(f, 16, 706, 721),
                *(f.cy(2.5, *c, 711.5, 721) for c in q),
                *(f.cy(2.5, *c, 674, 682.2) for c in air),
            )
        ),
        'steel S235, 20x20',
        'Bearing seats 16H7. Four M3 threads above, screwed on through the pocket of the slide. Two M3 threads below, 6 deep, for the vacuum sleeve.',
    )
    m.add(
        'vacuum_sleeve',
        cut(
            f.bx(-11, 11, -11, 11, 660.25, 675.2),
            f.cy(8.02, 0, 0, 663.5, 676),
            f.cy(3.6, 0, 0, 659, 664),
            f.cy(5.6, 0, 0, 659, 661),
            Part.makeCylinder(2.1, 8, V(*f.p(0, -11.5, 664.3)), V(0, 1, 0)),
            *(f.cy(3.4, *c, 659, 676) for c in air),
            *(f.cy(6.2, *c, 659, 664) for c in air),
        ),
        'POM-C, milled',
        'Leads the vacuum to the head of the screw that the key holds. Bore 8G7 for the spindle, which turns in it without touching a seal. Groove below 5.6 wide and 0.75 deep for an O-ring 3.5x1, glued in with two dots of cyanoacrylate. Thread M5 in front, 6 deep, for the hose. Push it up over the spindle, then the two screws M3x16: turn the spindle by hand while you tighten them.',
    )
    m.add(
        'hose_fitting',
        fuse(
            Part.makeCylinder(4.0, 14.7, V(*f.p(0, -25.7, 664.3)), V(0, 1, 0)),
            Part.makeCylinder(2.0, 6, V(*f.p(0, -31.7, 664.3)), V(0, 1, 0)),
        ),
        BU,
        'Push-in fitting M5 for the hose 4 x 2.5, SMC KQ2H04-M5, and the first 6 mm of the hose.',
        buy=True,
    )
    m.screws['O-ring 3.5x1'] += 1
    m.screws['push-in fitting M5, 4 mm hose'] += 1
    m.screws['M3x16'] += 2
    m.may |= {('spindle', 'vacuum_sleeve'), ('hexagon', 'vacuum_sleeve')}
    bearing(m, f, '688', 677, tag='_1')
    bearing(m, f, '688', 706, tag='_2')
    m.add(
        'spindle',
        cut(
            fuse(f.cy(8, 0, 0, 665, 746.8), f.cy(9.6, 0, 0, 675.8, 677)),
            f.cy(3.3, 0, 0, 735, 747),
            f.cy(2.9, 0, 0, 660, 685),
        ),
        'steel, 8h6',
        'M4 thread above. Bore 2.9 below, 20 deep, for a 2.5 mm hexagon key cut to 27 mm.',
        group='bit',
    )
    m.add(
        'hexagon',
        cut(f.poly([pol(2.5 / math.sqrt(3), 60 * i) for i in range(6)], 658, 684.9)),
        'hexagon key 2.5 mm',
        'Straight end of a key, ground flat to 27 mm, glued in with retaining compound.',
        group='bit',
    )
    m.may |= {('spindle', 'hexagon'), ('hexagon', '# socket')}
    m.screws['hexagon key 2.5 mm'] += 1
    m.add(
        'sleeve_1',
        cut(f.cy(9.4, 0, 0, 682, 706), f.cy(8.02, 0, 0, 680, 710)),
        'steel tube',
        'Between the inner rings.',
        group='turns',
    )
    m.add(
        'sleeve_2',
        cut(f.cy(11, 0, 0, 711, 736), f.cy(8.02, 0, 0, 710, 740)),
        'steel, turned',
        'Between bearing and pulley.',
        group='turns',
    )
    pulley(m, f, 20, 0, 0, 736, 747, 8, 'pulley_big', flanged=True, note='Glued.')
    pulley(m, f, 20, u, v, 736, 747, 8, 'pulley_small', hub=(15, 747, 754), flanged=True)
    belt(m, f, 20, 20, d, th, 737, 746, T=153)
    m.add(
        'end_washer',
        cut(f.cy(12, 0, 0, 747, 748.6), f.cy(4.2, 0, 0, 740, 750)),
        'steel 1.5 mm',
        'Countersunk.',
        group='turns',
    )
    motor(m, f, 'G10', u, v, 758.5, 1, 0)
    q2 = [(u + a, v + b) for a, b in (pol(6, 130), pol(6, 230))]
    m.add(
        'home_flag',
        cut(
            fuse(half(f, 24, u, v, 731, 736, -1), f.cy(7.9, u, v, 735, 736.8)),
            *(f.cy(2.2, *c, 725, 740) for c in q2),
        ),
        FLAG,
        'Under the pulley of the motor, centred in its bore: both pulleys have 20 teeth, so it turns like the spindle. Two screws M2x10, countersunk and flush, go into the pulley: drill and tap it M2, 6 deep, through the holes of the flag. '
        + SETS.replace('turn the flag', 'loosen the pulley on the shaft and turn it'),
        group='turns',
    )
    m.screws['M2x10 countersunk'] += 2
    p = fuse(f.bx(u - 21, u + 21, v - 21, -10.05, 750.5, 758.5), f.bx(-12.8, 21, -17, -10.05, 750.5, 784))
    r_ = [(a, w) for a in (-9, 9) for w in (764, 777)]
    m.add(
        'angle',
        cut(
            p,
            *head(f, 'G10', 'N11/R4', 'angle', u, v, 758.5, 1, 8),
            *(Part.makeCylinder(2.25, 12, V(*f.p(a, -19, w)), V(0, 1, 0)) for a, w in r_),
            *(f.cy(2.5, a, -55.4, 750, 757.5) for a in (11, 41)),
        ),
        'steel S235, 8 mm, welded',
        'Carries the gearhead in front of the slide. Bore 25H7 for its centring, its four holes are countersunk from below. Countersink the four M4 holes behind: the motor passes 2 mm in front of them. Two threads M3 from below, 7 deep, for the bracket of the home switch.',
    )
    [m.hole('Z slide body 3', 'y', f.p(a, -10, w), 3.3, 12, 'M4 thread, 10 deep: angle of the motor') for a, w in r_]
    for i, a in enumerate(
        (11, 41)
    ):  # steel grows a fifth as much as the printed bracket, electronics/I1/holders/flags.csv
        post(m, f, 3, 6, a, -55.4, 738.5, 750.5, f'home_post_{i + 1}')
    m.hole('Z slide body 2', 'z', f.p(0, 0, 735), 12.5, 15, 'through, opening for the spindle')
    [
        m.hole('Z slide body 2', 'z', f.p(*c, 735), 3.4, 15, 'through, countersunk from above: nose of the spindle')
        for c in q
    ]
    m.screws['M3x22 countersunk'] += 4
    m.screws['M4x16 countersunk'] += 4
    m.screws['M4x10 countersunk'] += 1
    m.screws['M4x12 countersunk'] += 4
    m.may |= {('angle', '# Z slide body 2')}
    return [m]


def keyhead(m, f, body, u, v, screws=(0, 90, 180, 270)):
    """Centring and screws of a gearhead behind the 15 mm key beam."""
    GEARS.append(
        dict(
            axis=m.axis,
            plate=body,
            gearhead='EG17-G20',
            bore_mm=25,
            fit='H7',
            deep_mm=2.3,
            circle_mm=35,
            screws='4 x M4',
        )
    )
    m.hole(body, 'x', f.p(u, v, 1166), 25, 2.3, 'H7, 2.3 deep: centring of the gearhead')
    for x, y in (pol(17.5, a) for a in screws):
        m.hole(body, 'x', f.p(u + x, v + y, 1166), 4.5, 15, 'through, countersunk from the front: gearhead')
    m.screws['M4x20 countersunk'] += len(screws)


def keys():  # N19: three keys, each on its own geared motor behind the plate
    out = []
    for it, ck, sp, c, bd in (
        ('outer brake servo', 'outer clutch', 'outerkey', (2194.5, 782.0), 'Key beam body 1'),
        ('inner brake servo', 'inner clutch', 'innerkey', (2386.5, 782.0), 'Key beam body 2'),
    ):
        f = F(0, *c)
        m = unit(
            'N19_' + sp,
            'N19',
            'N19/' + ('R6' if 'outer' in it else 'R7'),
            it,
            'down',
            'The key is one piece with a sleeve on the shaft of the gearhead. Gearhead and motor hold it without current; check on the first machine.',
            [ck],
            [sp],
        )
        motor(m, f, 'G20', 0, 0, 1166, 1, 0)
        k = cut(
            fuse(f.cy(4, 0, 0, 1120, 1141), f.cy(14, 0, 0, 1140, 1160)),
            f.cy(8.02, 0, 0, 1144, 1161),
            Part.makeCylinder(1.25, 9, V(*f.p(0, 0, 1147)), V(0, 0, 1)),
        )
        m.add(
            'key',
            k,
            'steel C45, turned',
            'Bore 8H7, M3 grub screw in front of the plate. File the key at the end as drawn.',
            group=sp,
        )
        m.hole(bd, 'x', f.p(0, 0, 1166), 16, 15, 'through, opening for the sleeve of the key')
        m.screws['grub screw M3x4'] += 1
        keyhead(m, f, bd, 0, 0)
        out.append(m)
    f = F(0, 2290.5, 778.0)
    m = unit(
        'N19_camkey',
        'N19',
        'N19/R5',
        'cam brake servo',
        'down',
        'The carriage of the label head stands behind this key, so its motor sits 52 mm beside it and drives it over a belt in front of the plate.',
        ['cam clutch'],
        ['camkey'],
    )
    d = span(165, 20, 20)
    u, v = pol(d, 0)
    k = cut(
        fuse(f.cy(4, 0, 0, 1120, 1138), f.cy(8, 0, 0, 1134, 1137.4), f.cy(5, 0, 0, 1137, 1163.2)),
        f.cy(2.5, 0, 0, 1153, 1164),
    )
    m.add('key', k, 'steel C45, turned 5h6', 'M3 thread behind. File the key at the end as drawn.', group='camkey')
    pulley(m, f, 20, 0, 0, 1137.6, 1148.6, 5, 'pulley_big', hub=(12, 1148.6, 1150.8), note='Glued and pinned.')
    pulley(m, f, 20, u, v, 1137.6, 1148.6, 8, 'pulley_small', hub=(18, 1148.6, 1162))
    belt(m, f, 20, 20, d, 0, 1138, 1148, T=165)
    motor(m, f, 'G20', u, v, 1166, 1, 0)
    m.add(
        'bush',
        cut(f.cy(8, 0, 0, 1151, 1163.1), f.cy(5.02, 0, 0, 1150, 1165)),
        'bronze bush 5x8x12',
        'Pressed into the plate.',
    )
    m.add(
        'washer',
        cut(f.cy(9, 0, 0, 1163.2, 1164.4), f.cy(3.2, 0, 0, 1160, 1166)),
        'steel 1.2 mm',
        'Countersunk, sunk into the back of the plate.',
        group='turns',
    )
    m.screws['M3x8 countersunk'] += 1
    m.hole('Key beam body 3', 'x', f.p(0, 0, 1151), 8, 15, 'through, H7: bush of the cam key')
    m.hole('Key beam body 3', 'x', f.p(0, 0, 1166), 10, 3, 'opening, 3 deep, for the washer')
    m.hole('Key beam body 2', 'x', f.p(u, v, 1166), 22, 15, 'through, opening for the pulley of the cam key')
    keyhead(m, f, 'Key beam body 2', u, v, (0, 90, 270))  # the fourth would sit on the joint of the beam
    out.append(m)
    return out


def main(makers=None, tag='units'):
    import unitspace as U, concurrent.futures as cf

    only = next((a[7:] for a in sys.argv if a.startswith('--only=')), '')
    L = [m for g in (makers or ROT) for m in g() if only in m.name]
    bad = []
    SOL.update({f"{m.name} {p['name']}": p['s'] for m in L for p in m.parts})
    for m in L:
        bad += check(m, U)
    print(
        f'{tag}: {len(L)} units | made {sum(not p["buy"] for m in L for p in m.parts)}, bought {sum(p["buy"] for m in L for p in m.parts)} | new holes in other parts {sum(len(m.holes) for m in L)} | faults {len(bad)}'
    )
    [print('  ', *b) for b in bad]
    if not only and '--check' not in sys.argv:
        write(L, tag)
    return bool(bad)


from brackets import box as box_

HOLDER = {r['no']: (r['machine'], r['item']) for r in csv.DictReader(open(H / 'Holders/holders.csv', encoding='utf-8'))}
SOL = {}  # solids of all units of this run, for the exact check between two of them


def exact(q, a, ga, b, gb):
    """Largest common volume of two units' solids over all recorded positions."""
    z = [0, 0, 0]
    T = {tuple(round(o.get(gb, z)[i] - o.get(ga, z)[i], 2) for i in range(3)) for o in q['poses'] or [{}]}
    v = 0.0
    for t in T | {(0.0, 0.0, 0.0)}:
        c = b.translated(V(*t)) if any(t) else b
        if a.BoundBox.intersect(c.BoundBox):
            v = max(v, a.common(c).Volume)
    return v


def check(m, U):
    """Pieces against each other, and against everything that passes, seen from the group that carries the piece."""
    bad = []
    n = len(m.parts)
    ENV = {}
    for i in range(n):
        for j in range(i):
            a, b = m.parts[i], m.parts[j]
            if a['s'].BoundBox.intersect(b['s'].BoundBox):
                v = a['s'].common(b['s']).Volume
                k = (a['name'], b['name'])
                if (
                    v > 0.6
                    and k not in m.may
                    and k[::-1] not in m.may
                    and not ('belt' in k[0] + k[1] and 'pulley' in k[0] + k[1])
                ):
                    bad.append((m.name, *k, round(v, 1)))
        if len(m.parts[i]['s'].Solids) != 1:
            bad.append((m.name, m.parts[i]['name'], 'is not one piece:', len(m.parts[i]['s'].Solids)))
        if not m.parts[i]['s'].isValid():
            bad.append((m.name, m.parts[i]['name'], 'is not a valid solid'))
    if getattr(m, 'free', False):
        return bad  # drawn without its place: sizes only
    P = {p['name']: p for p in U.S[m.machine]['parts']}
    spin = set(getattr(m, 'spin', ()))
    miss = [r for r in m.replaces if r not in {U.base(x) for x in P} | set(P)]
    if miss:
        bad.append((m.name, 'replaces parts that do not exist:', miss))
    for h in m.holes:
        if h['part'] not in P:
            bad.append((m.name, 'hole in a part that does not exist:', h['part']))
            continue
        p = P[h['part']]
        k = 'xyz'.index(h['axis'])
        if any(
            abs(h['xyz'[i]] - p['centre'][i]) > p['size'][i] / 2 - (h['diameter'] / 2 + 0.8 if i != k else -0.05)
            for i in range(3)
        ):
            bad.append((m.name, 'hole outside the part:', h['part'], h['x'], h['y'], h['z']))
    old = [(P[r]['group'], box_(P[r])) for r in P if r in m.replaces or U.base(r) in m.replaces]
    stale = {f'holder {h}' for h, i in HOLDER.items() if i[0] == m.machine and i[1] in m.replaces}
    for p in m.parts:
        g = p['group'] if p['group'] not in ('turns', *spin) else m.group
        g = getattr(m, 'ride', {}).get(p['group'], g)
        turning = p['group'] in ('turns', *spin)
        if g not in ENV:
            ENV[g] = [
                e
                for e in {
                    (*[round(float(x), 2) for x in a], *[round(float(x), 2) for x in b], n_, h_)
                    for a, b, n_, h_ in U.space(m.machine, g, set(m.replaces))
                }
            ]
        bb = p['s'].BoundBox
        lo, hi = (bb.XMin, bb.YMin, bb.ZMin), (bb.XMax, bb.YMax, bb.ZMax)
        hit = {}
        for e in ENV[g]:
            if not all(e[i] < hi[i] - 0.05 and e[i + 3] > lo[i] + 0.05 for i in range(3)):
                continue
            if turning and e[7] in spin or e[6] in stale or e[6].startswith(m.name + ' '):
                continue  # turns with it, or was the holder of the old item
            if (e[6] in P or e[7] == 'outside') and any(
                g_ == g and all(min(e[i + 3], b[1][i]) - max(e[i], b[0][i]) > 1 for i in range(3)) for g_, b in old
            ):
                continue  # hull of a long move: the drawn item stood in it too
            q = P.get(e[6])
            s = box(e[0], e[3], e[1], e[4], e[2], e[5])
            if (
                q
                and q.get('shape') in ('x', 'y', 'z')
                and len({round(x, 1) for i, x in enumerate(q['size']) if 'xyz'[i] != q['shape']}) == 1
                and abs((e[3] - e[0]) - q['size'][0]) < 0.1
                and abs((e[4] - e[1]) - q['size'][1]) < 0.1
                and abs((e[5] - e[2]) - q['size'][2]) < 0.1
            ):
                k = 'xyz'.index(q['shape'])
                c = [(e[i] + e[i + 3]) / 2 for i in range(3)]
                c[k] = e[k]
                s = Part.makeCylinder((e[(k + 1) % 3 + 3] - e[(k + 1) % 3]) / 2, e[k + 3] - e[k], V(*c), AX[q['shape']])
            for h in m.holes:
                if h['part'] == e[6]:
                    d_ = h['diameter'] * (1.3 if 'thread' in h['what'] else 1.0)
                    q0 = [h['x'], h['y'], h['z']]
                    ka = 'xyz'.index(h['axis'])
                    dp = h['depth'] + (300 if 'through' in h['what'] and e[ka + 3] - e[ka] > q['size'][ka] + 0.1 else 0)
                    q0[ka] -= dp + 0.1
                    s = s.cut(Part.makeCylinder(d_ / 2 + 0.01, 2 * dp + 0.2, V(*q0), AX[h['axis']]))
            v = p['s'].common(s).Volume
            if (
                v > 0.6
                and e[6] in SOL
                and (not turning or round_(p['s']))
                and (e[7] not in U.S[m.machine]['spin'] or round_(SOL[e[6]]))
            ):
                v = exact(U.S[m.machine], p['s'], g, SOL[e[6]], e[7])
            if v > 0.6 and (p['name'], '# ' + e[6]) not in m.may:
                hit[e[6], e[7]] = max(hit.get((e[6], e[7]), (0,)), (round(v, 1), *[round(x, 1) for x in e[:6]]))
        bad += [(m.name, p['name'], '#', *k, *v) for k, v in hit.items()]
    return bad


def round_(s):
    """'x', 'y' or 'z' if the solid stays inside the cylinder of that direction that fits its box."""
    B = s.BoundBox
    lo, d = (B.XMin, B.YMin, B.ZMin), (B.XLength, B.YLength, B.ZLength)
    for k in range(3):
        i, j = [v for v in range(3) if v != k]
        if abs(d[i] - d[j]) < 0.3:
            c = [lo[v] + d[v] / 2 for v in range(3)]
            c[k] = lo[k] - 1
            if s.cut(Part.makeCylinder(max(d[i], d[j]) / 2 + 0.1, d[k] + 2, V(*c), AX['xyz'[k]])).Volume < 0.5:
                return 'xyz'[k]
    return ''


def cells(s, at=None):
    """The solid as a few boxes: one if it fills its box, else the filled fields of a grid over its two longest sides. at: own dividing lines for each axis."""
    B = s.BoundBox
    lo, hi = (B.XMin, B.YMin, B.ZMin), (B.XMax, B.YMax, B.ZMax)
    d = [b - a for a, b in zip(lo, hi)]
    r = lambda b: [
        [round(b.XMin, 2), round(b.YMin, 2), round(b.ZMin, 2)],
        [round(b.XMax, 2), round(b.YMax, 2), round(b.ZMax, 2)],
    ]
    if not at and (s.Volume / max(1e-6, d[0] * d[1] * d[2]) > 0.5 or round_(s)):
        return [r(B)]
    o = sorted(range(3), key=lambda i: -d[i])
    n = [1, 1, 1]
    for i in o[:2]:
        n[i] = max(1, min(9, round(d[i] / 12)))
    if d[o[2]] > 24:
        n[o[2]] = 2
    E = (
        [sorted({lo[i], hi[i], *(v for v in at[i] if lo[i] < v < hi[i])}) for i in range(3)]
        if at
        else [[lo[i] + d[i] * j / n[i] for j in range(n[i] + 1)] for i in range(3)]
    )
    n = [len(e) - 1 for e in E]
    out = []
    for ix in range(n[0]):
        for iy in range(n[1]):
            for iz in range(n[2]):
                k = (ix, iy, iz)
                p = [E[i][k[i]] for i in range(3)]
                c = s.common(Part.makeBox(*[E[i][k[i] + 1] - p[i] for i in range(3)], V(*p)))
                if c.Volume > 0.5:
                    out.append(r(c.BoundBox))
    go_ = True
    while go_:  # join fields that make a full box together
        go_ = False
        for i in range(len(out)):
            for j in range(i):
                a, b = out[i], out[j]
                df = [k for k in range(3) if abs(a[0][k] - b[0][k]) > 0.02 or abs(a[1][k] - b[1][k]) > 0.02]
                if len(df) == 1 and (abs(a[1][df[0]] - b[0][df[0]]) < 0.03 or abs(b[1][df[0]] - a[0][df[0]]) < 0.03):
                    k = df[0]
                    out[j] = [[min(x, y) for x, y in zip(a[0], b[0])], [max(x, y) for x, y in zip(a[1], b[1])]]
                    out.pop(i)
                    go_ = True
                    break
            if go_:
                break
    return out


def drill(m, p):
    """Holes for the screws of the brackets (Stages/fixings.csv) in this piece."""
    import slidein

    n = f"{m.name} {p['name']}"
    C_ = []
    to = C.Counter()
    for _, other, q, k, d, M_, t, sk, kind in slidein.bracket_screws({n}, m.machine):
        D_ = slidein.TAP[M_] if kind == 'tapped' else slidein.CLEAR[M_]
        a = [*q]
        a[k] -= d * (0.2 if kind == 'tapped' else 0.0)
        e = V(*[d if i == k else 0 for i in range(3)])
        C_.append(Part.makeCylinder(D_ / 2, t + 0.2, V(*a), e))
        to[f"M{M_:g} {'thread' if kind == 'tapped' else 'through'}, {re.sub(' of .*', '', other)}"] += 1
        if sk > 0.3:
            C_.append(Part.makeCylinder(slidein.HEAD_[M_] / 2, sk, V(*q), e))
    return (
        (cut(p['s'], *C_), 'Bracket holes: ' + ', '.join(f'{v} {k}' for k, v in to.items()) + '.')
        if C_
        else (p['s'], '')
    )


def write(L, tag):
    """Solids and tables. The drawings are made from them by sheets.py."""

    OUT.mkdir(exist_ok=True)
    rows = []
    [f_.unlink() for f_ in OUT.glob(f'{tag}_*.step')]
    for m in L:
        for p in m.parts:
            if p['buy']:
                continue
            nm = f"{tag}_{m.name}_{p['name']}"
            p['cells'], p['s'], by_ = cells(p['s'], p.get('at')), *drill(m, p)
            p['note'] = ' '.join(v for v in (p['note'], by_) if v)
            p['s'].exportStep(str(OUT / f'{nm}.step'))
            b = p['s'].BoundBox
            rows.append(
                dict(
                    name=nm,
                    machine=m.machine,
                    axis=m.axis,
                    item=m.item,
                    material=p['mat'],
                    size='x'.join(f'{v:.1f}' for v in (b.XLength, b.YLength, b.ZLength)),
                    volume_cm3=round(p['s'].Volume / 1000, 2),
                    block_cm3=round(b.XLength * b.YLength * b.ZLength / 1000, 1),
                    note=p['note'],
                    number=p['n'],
                )
            )

    def save(n, R, F_=None):
        with open(OUT / n, 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, F_ or list(R[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(R)

    save(f'{tag}.csv', rows)
    save(
        f'{tag}_holes.csv',
        [h for m in L for h in m.holes],
        ['machine', 'part', 'axis', 'x', 'y', 'z', 'diameter', 'depth', 'what'],
    )
    sc = C.Counter()
    [sc.update(m.screws) for m in L]
    GEARS and save(f'{tag}_gearheads.csv', GEARS)
    save(f'{tag}_small.csv', [dict(part=k, quantity=v) for k, v in sorted(sc.items())])
    bb = lambda s: [
        [round(x, 2) for x in (s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin)],
        [round(x, 2) for x in (s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax)],
    ]
    import unitspace as U

    GR = {m: {p['group'] for p in q['parts']} for m, q in U.S.items()}
    real_ = lambda m, g: g if g != 'turns' and g in GR[m.machine] else m.group
    (OUT / f'{tag}.json').write_text(
        json.dumps(
            [
                dict(
                    name=m.name,
                    machine=m.machine,
                    axis=m.axis,
                    item=m.item,
                    group=m.group,
                    free=getattr(m, 'free', False),
                    why=m.why,
                    replaces=m.replaces,
                    holes=sorted({h['part'] for h in m.holes}),
                    boxes=[
                        dict(
                            name=p['name'],
                            group=real_(m, p['group']),
                            turns=p['group'] in m.spin,
                            buy=p['buy'],
                            mat=p['mat'],
                            n=p['n'],
                            box=bb(p['s']),
                            round=round_(p['s']),
                            cells=p.get('cells') or cells(p['s']),
                        )
                        for p in m.parts
                    ],
                    small=dict(m.screws),
                    notes=m.notes,
                )
                for m in L
            ],
            indent=1,
        )
    )


ROT = [
    e_drive,
    e_winder,
    capstan,
    payoff,
    c_dry,
    regrip,
    heads,
    nutrunners,
    assembly,
    form_press,
    mill,
    saw,
    lathe,
    turners,
    wire_reel,
    tip,
    driver,
    keys,
]
if __name__ == '__main__':
    sys.exit(main())
