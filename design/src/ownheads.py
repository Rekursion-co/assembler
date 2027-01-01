"""What our own motors carry: pump heads, a worm gear, fan wheels, a gripper and the roller for labels. Every part with its shape, as in ownparts.py, which reads this file.

A kind here stands on one finished motor: the part 'motor' (how = 'own'). Its own parts have their papers in the PDF of the motor.
z runs along the shaft of the motor, 0 is its front face, and the shaft looks to -z. In a pump head x is the way of the rod: up, away from the shaft.

More shapes than in ownparts.py, for what does not lie along z:
('cylx', r, x0, x1, y, z)   ('cyly', r, y0, y1, x, z)   ('polyx', [(y, z), ...], x0, x1)   ('polyy', [(x, z), ...], y0, y1)
('turnx', [(r, x), ...], y, z)   ('turnz', [(r, z), ...], x, y)
"""

import math

ASA = 'ASA, printed'
POM = 'POM-C, milled'
AL = 'EN AW-6082-T6'
SUS = '1.4305, turned'
RUBBER = 'NBR 70 Shore with nylon cloth, sheet 1 mm'
THIN = 'NBR 70 Shore, sheet 0.5 mm'

cylx = lambda r, a, b, y=0.0, z=0.0: ('cylx', r, a, b, y, z)
cyly = lambda r, a, b, x=0.0, z=0.0: ('cyly', r, a, b, x, z)
box = lambda *v: ('box', *v)

# ---------------------------------------------------------------- the pump head

# throw: how far the pin stands beside the shaft. M36P pulls a vacuum. M36A presses air and water: about half the way, so that the motor can start against 1.5 bar
PUMP = {
    'M36P': dict(throw=1.8, plate=8.0, rpm=4400),
    'M36A': dict(throw=1.0, plate=7.0, rpm=3600, water=1400),
}
HEAD = dict(
    mid=-10.5,  # z of the rod, and of the middle of the head
    half=20.0,  # the head is a square of 40
    clamp=16.0,  # the diaphragm is held outside of this radius
    disc=8.5,  # radius of the two discs that hold its middle
    rod=25.0,  # from the axis of the pin to the lower face of the diaphragm
    soft=1.0,  # thickness of the diaphragm
    gap=0.5,  # air over the upper disc at the top of its way
    flap=0.5,  # thickness of the sheet of the valves
    screw=16.5,  # places of the four long screws
    valve=6.4,  # places of the two valves beside the middle
    grid=1.6,  # four holes stand on a square of twice this
    hole=1.1,  # their radius
)


def area():
    """mm2 on which the pressure works: between the held rim and the discs."""
    D, d = 2 * HEAD['clamp'], 2 * HEAD['disc']
    return math.pi / 12 * (D * D + D * d + d * d)


def dead(kind):
    """mm3 that stay in the chamber when the rod is up."""
    h, e = HEAD, PUMP[kind]['throw']
    disc = math.pi * h['disc'] ** 2 * h['gap']
    beside = math.pi * (9.0**2 - h['disc'] ** 2) * 2.0
    a, b = 9.0, h['clamp']
    rim = math.pi * (b * b - a * a) * (0.3 + 0.15) / 2
    pocket = 15.8 * 9.2 * 1.0 - 8.9 * 7.6 * h['flap']
    way = math.pi * 2.8**2 * (PUMP[kind]['plate'] - 1.0 - (e + 1.8))
    out = 4 * math.pi * h['hole'] ** 2 * (PUMP[kind]['plate'] - e - 2.5)
    return disc + beside + rim + pocket + way + out


def pump(kind, Motor, screws, base):
    """M36P and M36A: one chamber with a diaphragm that a pin beside the shaft moves up and down, and a sheet of rubber with two tongues as valves."""
    M, h, q = Motor(kind), HEAD, PUMP[kind]
    M.base = base
    e, m, H = q['throw'], h['mid'], h['half']
    lo, hi = m - H, m + H
    s, L = h['screw'], h['rod']
    at4 = [(y, m + z) for y in (-s, s) for z in (-s, s)]
    M.add('motor', 'Motor M36, finished and tested, with its drive board', 1, 'own', 'M36')
    # the ring first: it carries the four screws, so that no head presses on plastic
    ring = -6.2
    M.add(
        'clamp_ring', 'Ring under the screws of the motor', 1, 'make', 'steel S235, plate',
        'It spreads the pull of the four screws on the printed floor. Countersinks 90 degrees: the heads stand flush or lower.',
        [(1, ('cyl', 16.2, ring, -3.2, 0, 0)), (-1, ('cyl', 6.5, ring, -3.2, 0, 0)), *[(-1, ('cyl', 1.7, ring, -3.2, x, y)) for x, y in ((12, 0), (0, 12), (-12, 0), (0, -12))],
         *[(-1, ('turnz', [(0, ring - 0.01), (3.3, ring - 0.01), (1.7, ring + 1.6), (0, ring + 1.6)], x, y)) for x, y in ((12, 0), (0, 12), (-12, 0), (0, -12))]],
        minutes=(4, 0.5), who='mill cell', stock=('S235 flat 40x3', 36), work='Mill',
        steps=['Saw flat bar 40 x 3, 38 long. Screw it on a board of waste through the middle', 'Drill the four holes Ø3.4, countersink them with 90 degrees until the head of a screw M3 lies flush', 'Mill the hole Ø13 and the outside Ø32.4, with a tab that is filed off', 'Take the burr off both faces'],
    )  # fmt: skip
    case = [
        (1, box(-20, L, -H, H, lo, 0)), (1, box(18.6, L, -H, H, -0.1, hi)),
        (-1, ('cyl', 16.5, lo, -3.2, 0, 0)), (1, ('cyl', 5.6, -5.4, -3.1, 0, 0)), (-1, ('cyl', 4.0, lo, 0.1, 0, 0)),
        *[(-1, ('cyl', 1.7, -3.3, 0.1, x, y)) for x, y in ((12, 0), (0, 12), (-12, 0), (0, -12))],
        (-1, cylx(h['clamp'], 21.6, L, 0, m)), (-1, cylx(9.5, 14, L, 0, m)), (-1, box(8, 22, -14, 14, -16, -6.2)),
        *[(-1, cylx(1.7, 15.0, L, y, z)) for y, z in at4],
        *[(-1, box(18.4, 21.5, *sorted((math.copysign(13.2, y), math.copysign(H, y))), z - 2.8, z + 2.8)) for y, z in at4],
        *[(-1, cylx(2.8, -20, -11.8, y, z)) for y in (-15.5, 15.5) for z in (-25.5, -5.5)],
        (-1, cylx(2.5, -20, -10, 0, -18.2)), (-1, cyly(2.0, -H, H, 0, -23.0)),
    ]  # fmt: skip
    M.add(
        'case', 'Case of the pump', 1, 'make', ASA,
        'Printed with the open side of the shaft down, four walls, 40 % filling. The collar round the shaft keeps water of a torn diaphragm away from the motor, the hole Ø5 below and the two Ø4 beside let it out: do not close them. '
        'Through the hole Ø5 goes the key for the set screws. Four brass inserts M4 go into the holes Ø5.6 below, with a soldering iron. Four nuts M3 slide into the slots from the side.',
        case, minutes=(150, 3), who='printer', mm3=26865,
    )  # fmt: skip
    M.add('inserts', 'Brass insert M4 for heat', 4, 'buy', 'insert M4x8', ops=[(1 if i % 2 == 0 else -1, cylx(r, -20, -12, y, z)) for y in (-15.5, 15.5) for z in (-25.5, -5.5) for i, r in enumerate((2.78, 1.65))])  # fmt: skip
    screws(M, 'motor_screws', 'Screws into the motor', 3, 10, [(12, 0), (0, 12), (-12, 0), (0, -12)], ring, 1, head=False, style='DIN 965', torque=0.6)  # fmt: skip
    # what turns
    near, step, back, far = -7.6, -13.2, -14.2, -22.2
    M.add(
        'eccentric', 'Pin beside the shaft, with its counterweight', 1, 'make', 'steel C45, turned',
        f'Three axes in one line, {e:g} from one to the next: flange Ø26, bore Ø5 H7, pin Ø12 k6 with a shoulder Ø14 that touches the inner ring only. Two threads M3 across, 90 degrees apart, for the set screws. The flange weighs against bearing and rod. Break all edges.',
        [(1, ('cyl', 13, far, back, -e, 0)), (1, ('cyl', 7, back, step, e, 0)), (1, ('cyl', 6, step, near, e, 0)), (-1, ('cyl', 2.5, far, near, 0, 0)), (-1, cyly(1.25, 0, 14, 0, -18.2)), (-1, cylx(1.25, -16, 0, 0, -18.2))],
        minutes=(14, 3), who='lathe cell', stock=('C45 round 30', far * -1 + near + 4), work='Lathe and mill',
        steps=['Round bar Ø30 in the four-jaw chuck, true within 0.02. Face it, turn the flange Ø26, 8 wide', f'Set it over by {e:g} with a dial gauge: centre, drill 4.8, ream Ø5 H7 through', f'Set it over by {e:g} more, to the same side: turn the shoulder Ø14 and the pin Ø12 k6, 5.6 long. The bore and the pin have to be parallel within 0.02', 'Cut it off, face the flange', 'At the mill: drill 2.5 and tap M3 across the flange at two places, 90 degrees apart. Take the burr out of the bore'],
    )  # fmt: skip
    M.add('set_screws', 'Set screw on the shaft', 2, 'buy', 'DIN 913 M3x8', ops=[(1, cyly(1.24, 2.5, 10.5, 0, -18.2)), (1, cylx(1.24, -10.5, -2.5, 0, -18.2))], torque=0.9)  # fmt: skip
    M.add('rod_bearing', 'Ball bearing of the rod', 1, 'buy', '6801ZZ', ops=[(1, ('cyl', 10.5, step, step + 5, e, 0)), (-1, ('cyl', 6, step, step + 5, e, 0))])  # fmt: skip
    a = L - 2.5 + e  # upper end of the rod in its highest place
    eye = [(e + 13.5 * math.cos(t), 13.5 * math.sin(t)) for t in [math.radians(v) for v in range(32, 329, 8)]]
    M.add(
        'rod', 'Rod', 1, 'make', AL,
        'Seat of the bearing Ø21 N7, 5.5 deep, the ring is pressed in against the edge of 0.9. The end face square to the bore within 0.05. Thread M4 in the middle of the end face.',
        [(1, ('poly', [*eye, (e + 13, -6.5), (a, -6.5), (a, 6.5), (e + 13, 6.5)], -13.7, -7.3)), (-1, ('cyl', 10.5, -14, -8.2, e, 0)), (-1, ('cyl', 9.2, -9, -7, e, 0)), (-1, cylx(1.65, a - 9.0, a, 0, m))],
        minutes=(12, 1), who='mill cell', stock=(f'{AL} flat 30x8', 39),
    )  # fmt: skip
    M.add('lower_disc', 'Lower disc of the diaphragm', 1, 'make', SUS, 'The upper edge, on the side of the rubber, rounded with R0.5.', [(1, cylx(h['disc'], a, a + 2.5, 0, m)), (-1, cylx(2.15, a, a + 2.5, 0, m))], minutes=(3, 0.3), who='lathe cell', stock=('1.4305 round 18', 5.5))  # fmt: skip
    top = a + 2.5
    M.add(
        'upper_disc', 'Upper disc with its thread', 1, 'make', SUS,
        'One piece with its thread, so that nothing can leak along it. M4 thread below the disc. Edge on the side of the rubber rounded with R0.5. Two blind holes Ø2 for the key.',
        [(1, cylx(h['disc'], top + 1, top + 3, 0, m)), (1, cylx(2.0, top - 10.5, top + 1, 0, m)), *[(-1, cylx(1.0, top + 1.8, top + 3, y, m)) for y in (-5, 5)]],
        minutes=(6, 0.5), who='lathe cell', stock=('1.4305 round 18', 16.5),
    )  # fmt: skip
    r, c = h['disc'], h['clamp']
    square = [(1, box(L, L + 1, -H, H, lo, hi))]
    holes = [(-1, cylx(1.7, L - 0.1, L + 1.1, y, z)) for y, z in at4]
    M.add(
        'diaphragm', 'Diaphragm', 1, 'make', RUBBER,
        'Cut with a knife along the valve plate or a steel template, holes with punches Ø3.4 and Ø4. No cut into the cloth inside the clamped ring. It is drawn flat, as it is cut.',
        [*square, (-1, cylx(c, L - 0.1, L + 1.1, 0, m)), (1, ('turnx', [(2, L + e), (r, L + e), (c + 0.01, L), (c + 0.01, L + 1), (r, L + 1 + e), (2, L + 1 + e)], 0, m)), *holes],
        flat=[*square, (-1, cylx(2.0, L - 0.1, L + 1.1, 0, m)), *holes],
        minutes=(0, 4), who='by hand', stock=('NBR-PA sheet 1 mm', 42), work='Cutting', steps=['Lay the template on the sheet, cut the square', 'Punch the four holes Ø3.4 and the one Ø4 on hard wood', 'Look at it against the light: no crack, no bubble'],
    )  # fmt: skip
    p0 = L + h['soft']
    p1 = p0 + q['plate']
    v, g_, d = h['valve'], h['grid'], h['hole']
    roof = p0 + e + 2 + h['gap']
    grid = lambda z, x0, x1: [(-1, cylx(d, x0, x1, -2 + y, z + w)) for y in (-g_, g_) for w in (-g_, g_)]
    M.add(
        'valve_plate', 'Valve plate', 1, 'make', POM,
        f'Below, the room of the diaphragm: a cone from Ø{2 * c:g} to Ø18 and a pocket Ø18. Above, the pocket of the inlet valve, 1 deep, with a hole Ø5.6 into the room, and beside it the four holes Ø2.2 of the outlet. The face round the holes is the seat of a valve: no scratch, Ra 1.6.',
        [(1, box(p0, p1, -H, H, lo, hi)), (-1, ('turnx', [(0, p0 - 0.1), (c, p0 - 0.1), (c, p0 + 0.15), (9, p0 + e + 0.3), (9, roof), (0, roof)], 0, m)),
         (-1, box(p1 - 1.0, p1, -7, 8.8, m - v - 4.6, m - v + 4.6)), (-1, cylx(2.8, p0, p1, 6, m - v)), *grid(m + v, p0, p1), *[(-1, cylx(1.7, p0, p1, y, z)) for y, z in at4]],
        minutes=(12, 1.5), who='mill cell', stock=('POM-C flat 45x10', 43),
    )  # fmt: skip
    p2 = p1 + h['flap']
    tongue = []
    for z in (m - v, m + v):
        tongue += [(-1, box(p1, p2, -7, 2.7, z - 4.6, z + 4.6)), (1, box(p1, p2, -7.01, 1.9, z - 3.8, z + 3.8))]
    M.add(
        'valve_sheet', 'Sheet with both valves', 1, 'make', THIN,
        'One sheet with two tongues, 7.6 wide and 8.9 long, a gap of 0.8 round them. The same way round for both: the hinge lies on the side y = 13 of the sheet. Cut with a new blade, no burr on the tongues.',
        [(1, box(p1, p2, -H, H, lo, hi)), *tongue, *[(-1, cylx(1.7, p1, p2, y, z)) for y, z in at4]],
        minutes=(0, 5), who='by hand', stock=('NBR sheet 0.5 mm', 42), work='Cutting', steps=['Lay the steel template on the sheet, cut the square and the gaps round both tongues with a new blade', 'Punch the four holes Ø3.4', 'Bend both tongues up and let go: they lie flat again'],
    )  # fmt: skip
    p3 = p2 + 14.0
    axis = p2 + 7.4
    M.add(
        'cover', 'Cover with both ports', 1, 'make', POM,
        'Two threads G1/8, 9 deep (drill 8.8), one from each side: IN beside the four small holes, OUT beside the pocket. Engrave IN and OUT. The lower face is the seat of the inlet valve: no scratch, Ra 1.6.',
        [(1, box(p2, p3, -H, H, lo, hi)), (-1, box(p2, p2 + 1.5, -7, 8.8, m + v - 4.6, m + v + 4.6)), (-1, cylx(2.5, p2, axis, 6, m + v)), *grid(m - v, p2, axis),
         (-1, ('cyl', 4.4, lo, m - 1.8, axis, -2)), (-1, ('cyl', 4.4, m + 1.8, hi, axis, 4)), *[(-1, cylx(1.7, p2, p3, y, z)) for y, z in at4]],
        minutes=(14, 2), who='mill cell', stock=('POM-C flat 45x15', 43),
    )  # fmt: skip
    wash = p3 + 0.5
    M.add('head_washers', 'Washer under the long screws', 4, 'buy', 'washer M3', ops=[(1 if i == 0 else -1, cylx(rr, p3, wash, y, z)) for y, z in at4 for i, rr in enumerate((3.5, 1.6))])  # fmt: skip
    M.add('head_screws', 'Screws through the head', 4, 'buy', 'DIN 912 M3x30', ops=[(1, o) for y, z in at4 for o in (cylx(1.48, wash - 30, wash, y, z), cylx(2.75, wash, wash + 3, y, z))], torque=0.6)  # fmt: skip
    M.add('nuts', 'Nut in the slot of the case', 4, 'buy', 'nut M3', ops=[(1 if i == 0 else -1, o) for y, z in at4 for i, o in enumerate((('polyx', [(y + 3.17 * math.cos(math.radians(a_)), z + 3.17 * math.sin(math.radians(a_))) for a_ in range(0, 360, 60)], 19.05, 21.45), cylx(1.55, 18.4, 21.5, y, z)))])  # fmt: skip
    M.add('lid', 'Lid of the case', 1, 'make', ASA, 'Pressed in with a thin bead of silicone, so that it can come off again. The notch is for a screwdriver.', [(1, ('cyl', 16.4, lo, lo + 3, 0, 0)), (-1, box(-17, -13, -4, 4, lo, lo + 1.5))], minutes=(12, 0.5), who='printer', mm3=2496)  # fmt: skip
    M.add('seals', 'Sealing washer G1/8', 2, 'buy', 'seal G1/8')
    if kind == 'M36P':
        M.add('hose_fitting', 'Push fitting at the inlet, for the hose of 6 mm', 1, 'buy', 'push-in G1/8-6')
        M.add('silencer', 'Silencer at the outlet', 1, 'buy', 'silencer G1/8')
        foot(M, m, H)
    else:
        M.add('hose_fitting', 'Hose tail', 2, 'buy', 'hose tail G1/8-6')
        M.add('clips', 'Hose clip', 2, 'buy', 'hose clip 9 mm')
        M.add('soft_hose', 'Soft hose behind the outlet, 300 mm: it takes the pulses of the water', 1, 'buy', 'silicone hose 6x9')  # fmt: skip
    M.add('feet', 'Rubber washer under the case', 4, 'buy', 'rubber washer M4', ops=[(1 if i == 0 else -1, cylx(rr, -23, -20, y, z)) for y in (-15.5, 15.5) for z in (-25.5, -5.5) for i, rr in enumerate((6.0, 2.1))])  # fmt: skip
    M.said = dict(long=hi - lo, high=p3 + 20, throw=e, swept=2 * e * area(), dead=dead(kind))
    return M


def foot(M, m, H):
    """Holds the pump on a mounting rail of 35 mm. One edge hooks behind the rail, a screw pulls a small plate against the other."""
    a, b = -31.0, -23.0
    edge = m + 17.5
    low = m - 17.5
    M.add(
        'foot', 'Foot for the mounting rail', 1, 'make', ASA,
        'Printed lying on its side. The hook goes behind one edge of the rail, the small plate with its screw M4 holds the other. Four screws M4 go through it from below into the case, over rubber washers.',
        [(1, box(a, b, -H, H, m - 25.5, m + 22)), (1, box(-35.5, a, -H, H, edge + 0.3, m + 22)), (1, box(-35.5, -32.4, -H, H, edge - 2.5, m + 22)),
         *[(-1, cylx(2.25, a, b, y, z)) for y in (-15.5, 15.5) for z in (-25.5, -5.5)], *[(-1, cylx(4.2, a, a + 4.4, y, z)) for y in (-15.5, 15.5) for z in (-25.5, -5.5)],
         (-1, cylx(2.25, a, b, 0, low - 4.0)), (-1, cylx(4.2, b - 4.4, b, 0, low - 4.0))],
        minutes=(95, 0.5), who='printer', mm3=14799,
    )  # fmt: skip
    M.add('foot_screws', 'Screws of the foot into the case', 4, 'buy', 'DIN 912 M4x12', ops=[(1, o) for y in (-15.5, 15.5) for z in (-25.5, -5.5) for o in (cylx(1.62, a + 4.4, a + 16.4, y, z), cylx(3.5, a + 0.4, a + 4.4, y, z))], torque=0.8)  # fmt: skip
    M.add('claw', 'Small plate behind the rail', 1, 'make', 'steel S235, plate', 'Thread M4 near one end. Turned along the rail while the pump goes on, then across it.', [(1, box(-36.2, -32.2, -5, 5, low - 9.0, low + 3.0)), (-1, cylx(1.65, -36.2, -32.2, 0, low - 4.0))], minutes=(2, 0.5), who='mill cell', stock=('S235 flat 12x4', 11))  # fmt: skip
    M.add('claw_screw', 'Screw of the small plate', 1, 'buy', 'DIN 912 M4x12', ops=[(1, cylx(1.62, b - 4.4 - 12, b - 4.4, 0, low - 4.0)), (1, cylx(3.5, b - 4.4, b - 0.4, 0, low - 4.0))], torque=0.8)  # fmt: skip


# ---------------------------------------------------------------- the gripper

GRIP = dict(
    travel=3.0,  # each jaw
    wedge=6.0,  # way of the wedge for it
    more=0.4,  # each jaw can close so much further than drawn
    place=5.5,  # the jaws stand so far beside the axis of the motor, in x: over the pocket in the plate of the machine
    guide=5.0,  # z of the two pins on which the jaws slide
    cross=14.0,  # z of the pins that run in the slots of the wedge
    tip=-34.0,  # z at which the fingers hold the lead
    bore=9.0,  # length of a jaw on its pins
)


CUT15, AXIS15 = (
    27.0,
    72.7,
)  # mm: here the strip A15 breaks into its two pieces, and here its two Hall sensors stand: CUT and AXIS of electronics/A15/circuit.py


def gripper(kind, Motor, screws, base):
    """A15G: the motor of the A15 with its screw. The nut is a wedge with two slanting slots, and each slot draws one jaw to the middle. Drawn closed."""
    import ownparts as P

    M, q = Motor(kind), GRIP
    m = P.motor(kind)
    F = 46.0 + m['front']  # as long as the A15, so that the same drive board fits beside it
    S, n = P.round_core(M, kind, F)
    B, E, head = m['back'], m['encoder'], P.HEAD[P.core(kind)]
    top, cyl, ring = F + S + B, P.cyl, P.ring
    lip, low = m['bore'] + m['tip'] - 0.4, m['half'] - m['yoke'] + 0.6
    C4 = P.body_places(P.core(kind))
    fb, rb = P.BEARING['693ZZ'], P.BEARING['MR52ZZ']
    lie = round(head + 0.4, 1)
    z0 = F - 0.3 - fb[2]
    pins = (-7.5, 7.5)
    x0, z5, zc = q['place'], q['guide'], q['cross']
    s0, place = P.in_actuator(
        top
    )  # the longer piece of the drive board lies as in the A15, the front piece is folded over onto its back
    fold = s0 + 2 * CUT15
    M.add(
        'body', 'Body', 1, 'make', AL,
        'Seat of the bearing 693ZZ Ø8 H7, glued in with 638. All rooms for wedge and jaws open to the face z = 0, milled in one clamping with the bore. Two bores Ø3 H7 across for the guide pins, parallel within 0.02. Two threads M3 in each side face for the holder of the machine, 6 deep on the side of the lower ones, 4.8 beside the pocket. Four threads M1.6 at the rear, 5 deep, two of them lower. For the drive board a pocket 14.2 wide from behind, open to one long side: 22.7 above the other side for the parts of the board, 0.2 less deep in the middle over the bearing.',
        [(1, box(-12, 12, -16, 16, 0, F)), (-1, cyl(4, z0, F)), (-1, cyl(3.0, z0 - 1.2, z0)), (-1, cyl(2.0, 30, z0)), (-1, cyl(5.2, 0, 32.2)), (-1, box(-2.3, 2.3, -11.6, 11.6, -0.1, 24.4)), (-1, box(-10.2, 10.2, -12.8, 12.8, -0.1, 17.4)),
         *[(-1, cyly(1.5, -16, 16, x, z5)) for x in pins], *[(-1, cylx(1.25, a, b, y, 38.0)) for y, t in ((-8, 6), (8, 7.2)) for a, b in ((-12, -t), (t, 12))],
         (-1, cyl(low, F - 0.3, F)), (-1, ring(lip, low, F - lie, F)), *[(-1, cyl(0.625, F - 5, F, *c)) for c in C4],
         (-1, box(-7.1, 7.1, 6.7, 16.1, s0 + CUT15 - 1.4, F + 0.1)), (1, box(-3.2, 3.2, 6.7, 6.9, 43.5, F - lie))],
        minutes=(44, 3), who='mill cell', stock=(f'{AL} flat 35x25', F + 3),
    )  # fmt: skip
    P.bearing(M, 'front_bearing', 'Ball bearing of the screw, takes the thrust', '693ZZ', z0)
    end = top + 0.2
    tip = zc + 2.4
    M.add(
        'shaft', 'Screw and shaft in one piece', 1, 'make', '1.4305, turned and ground',
        'Ø3 h6 for the bearing, Ø2 h6 for the rotor and the rear bearing. In front, Ø2.93, the thread M3-6g, turned or whirled, 0.5 pitch, 18 long from the front end, Ra 0.8 on its flanks, run-out 0.03.',
        [(1, cyl(1.465, tip, tip + 18)), (1, cyl(1.5, tip + 18, F - 0.2)), (1, cyl(1.0, F - 0.2, end))],
        minutes=(9, 1), who='lathe cell', stock=('1.4305 round 4', end - tip + 6),
        steps=['Saw round bar Ø4, face both ends, centre the front end', 'Hold it short in a collet. Turn Ø2 h6 in steps of 10 mm out of the collet, never the whole length free', 'Turn Ø3 h6 with the centre in the end, to 0.01 over, the front 18 mm to Ø2.93', 'Turn or whirl the thread M3-6g, 18 long', 'Grind or polish both seats to size. Run-out 0.03 between centres', 'Measure it only after it has cooled'],
    )  # fmt: skip
    # closed: pin at (5, 14). open: the wedge 6 lower, pin at (8, 20)
    k = q['travel'] / q['wedge']
    a, b = (5.0 - q['more'], zc - q['more'] / k), (8.1, zc + q['wedge'] + 0.2)
    r = 1.3
    u, w = r / math.sqrt(1 + k * k), r * k / math.sqrt(1 + k * k)  # square to the slot
    slots = []
    for s in (1, -1):
        slots += [(-1, cylx(r, -2, 2, s * a[0], a[1])), (-1, cylx(r, -2, 2, s * b[0], b[1])), (-1, ('polyx', [(s * (a[0] - u), a[1] + w), (s * (a[0] + u), a[1] - w), (s * (b[0] + u), b[1] - w), (s * (b[0] - u), b[1] + w)], -2, 2))]  # fmt: skip
    M.add(
        'wedge', 'Nut and wedge in one piece', 1, 'make', 'bronze CuSn8',
        'Thread M3-6H through the round end. Two slots 2.6 +0.03/0 wide, slanting 3 across on 6 along, both the same within 0.03. Sides Ra 0.8. Grease before assembly.',
        [(1, box(-2, 2, -10.9, 10.9, zc - 4.0, 23.0)), (1, cyl(5.0, 23.0, 31.0)), *slots, (-1, box(-2, 2, -1.9, 1.9, zc + 2.0, 23.0)), (-1, cyl(1.25, 23.0, 31.0))],
        minutes=(14, 1.5), who='mill cell', stock=('CuSn8 flat 22x10', 24),
    )  # fmt: skip
    for key, s, side in (('jaw_a', 1, 'on the side of +y'), ('jaw_b', -1, 'the mirror image of the other')):
        Y = lambda u, v: sorted((s * u, s * v))
        M.add(
            key, f'Jaw, {side}', 1, 'make', 'bronze CuSn8',
            'Two bores Ø3 F7 for the guide pins, parallel within 0.02, one bore across for the pin of the wedge, reamed to H7. Two threads M3 through the foot for the finger. The foot stands 5.5 beside the middle: this jaw is no copy of the other, but its mirror image.',
            [(1, box(-10, 10, *Y(0.45, 0.45 + q['bore']), 0.6, 17.0)), (1, box(0.5, 10, *Y(3, 7), -16, 1.0)), (-1, box(-2.25, 2.25, *Y(0, 10), 3.6, 17.0)),
             *[(-1, cyly(1.51, *Y(0, 10), x, z5)) for x in pins], (-1, cylx(1.265, -8, 8, s * 5.0, zc)), *[(-1, cyly(1.25, *Y(2, 8), x0, z)) for z in (-14, -8)]],
            minutes=(16, 1.5), who='mill cell', stock=('CuSn8 flat 20x10', 36),
        )  # fmt: skip
    M.add('guide_pins', 'Guide pin of the jaws', 2, 'buy', 'DIN 6325 3x32', ops=[(1, cyly(1.5, -16, 16, x, z5)) for x in pins])  # fmt: skip
    M.add('cross_pins', 'Pin in the slot of the wedge', 2, 'buy', 'DIN 6325 2.5x16', ops=[(1, cylx(1.25, -8, 8, y, zc)) for y in (-5.0, 5.0)])  # fmt: skip
    y0 = F + S + 0.2
    M.add(
        'rear_cap', 'Rear cap', 1, 'make', AL, 'Seat of the bearing MR52ZZ Ø5 H7. The ring slides. The drive board lies on both sides of its upper face, the middle is 1.4 deeper for the Hall sensors. The two upper holes stand lower than the others. The same cap as in the A15.',
        [*P.low_cap(F + S, top)[0], (-1, cyl(low, F + S, F + S + 0.2)), (-1, ring(lip, low, F + S, F + S + lie)), (-1, cyl(2.5, F + S, y0 + rb[2])), (-1, cyl(1.8, y0 + rb[2], top)), *[(-1, cyl(0.85, F + S, top, *c)) for c in C4], *P.low_cap(F + S, top)[1]],
        minutes=(9, 1), who='mill cell', stock=(f'{AL} flat 20x20', B + 3),
    )  # fmt: skip
    P.bearing(M, 'rear_bearing', 'Ball bearing, rear', 'MR52ZZ', y0)
    M.add('body_screws', 'Tie rod M1.6 with nut', 4, 'buy', 'rod M1.6', ops=[(1, cyl(0.78, F - 4, top + 1.3, *c)) for c in C4])  # fmt: skip
    M.add('sensor_magnet', 'Magnet of the angle sensor', 1, 'buy', 'magnet 4x2', ops=[(1, cyl(2.0, end, end + 2.0))])
    back = P.STRIP['face'] + 2.0 + 0.5  # behind the longer piece a foam tape of 0.5
    board = P.board_ops('A15', 'A15G', place, 'back') + P.board_ops(
        'A15', 'A15G', lambda x, y, z: (P.STRIP['half'] - y, back + 2.0 + z, fold - x), 'front'
    )
    M.add('board', 'Drive board in two pieces, with angle sensor', 1, 'buy', 'board A15', ops=board)
    M.add('cover', 'Cover over sensor and wires', 1, 'make', 'PETG, printed', 'Glued on with silicone, so that it can come off again. The same cover as in the A15.', P.strip_cover(top, E, C4), minutes=(8, 0.5), who='printer')  # fmt: skip
    M.add(
        'lid', 'Lid over the front piece of the drive board', 1, 'make', 'PETG, printed',
        'Its tongue closes the pocket of the body, its box stands over the front piece and the wires to the rear. Glued on with silicone. The cable leaves through the notch behind.',
        [(1, box(-8.1, 8.1, 8.5, 15.9, F + 0.1, top + E)), (-1, box(-7.1, 7.1, 8.4, 14.9, F, top + E - 1)), (1, box(-6.9, 6.9, 14.9, 15.9, s0 + CUT15 - 1.2, F + 0.2)), (-1, box(-7.6, 7.6, 8.4, 10.6, top - 0.1, top + E + 0.1)), (-1, box(-3, 3, 10, 13.5, top + E - 1.1, top + E + 0.1))],
        minutes=(12, 1), who='printer',
    )  # fmt: skip
    M.add('finger_screws', 'Screws of the fingers', 4, 'buy', 'DIN 965 M3x6', torque=0.6)
    M.add('leads', 'Cable with 6 wires, 300 mm', 1, 'buy', 'cable 6')
    M.said = dict(front=F, stack=S, rear=B, brake=0, encoder=E, long=top + E, table=82.0, sheets=n, stroke=q['travel'])
    return M


# ---------------------------------------------------------------- the worm gear

WORM = dict(size=8.0, mid=7.188, root=6.466, pitch=1.25, teeth=40, off=11.55, at=-21.5, wide=8.8)


def worm(kind, Motor, screws, base):
    """M20G: a thread M8 on the hollow shaft of the M20 turns a wheel of POM. The wheel is cut with a tap M8, so nobody needs a hob."""
    M, q = Motor(kind), WORM
    M.base = base
    a, z, lo = q['off'], q['at'], -34.0
    M.add('motor', 'Motor M20, finished and tested, with its drive board', 1, 'own', 'M20')
    lids = [(19.5, -31.5), (19.5, -11.5), (11.5, -5.0)]
    M.add(
        'case', 'Case of the gear', 1, 'make', AL,
        'Bore Ø9 from the side of the motor, behind it the seat Ø8 H7 of the bearing, blind. The pocket Ø17.8 of the wheel runs into it, that is meant. Bore Ø10 H7 of the bush square to the bore of the worm within 0.03, distance of both axes 11.55 +0.03/0. Four threads M3 in the face of the shaft, 6 deep, for the machine.',
        [(1, box(-12.5, 12.5, -10, 22, lo, 0)), (-1, box(4.5, 12.6, 2, 22.1, lo - 0.1, 0.1)), (-1, ('cyl', 4.5, -28.7, 0.1, 0, 0)), (-1, ('cyl', 4.0, -31.2, -28.6, 0, 0)), (-1, ('cyl', 2.9, -32.4, -31.1, 0, 0)),
         (-1, cylx(8.9, -4.5, 4.6, a, z)), (-1, cylx(5.0, -12.6, -4.4, a, z)), *[(-1, cylx(1.25, -4, 4.6, *p)) for p in lids], *[(-1, cylx(1.25, -12.6, -6.5, y, w)) for y in (2.55, 18.55) for w in (z - 10, z + 10)],
         *[(-1, ('cyl', 2.2, lo - 0.1, -3, x, -8)) for x in (-8, 8)], *[(-1, ('cyl', 1.2, -3.1, 0.1, x, -8)) for x in (-8, 8)]],
        minutes=(24, 2), who='mill cell', stock=(f'{AL} flat 35x30', 37),
    )  # fmt: skip
    M.add(
        'lid', 'Lid of the gear', 1, 'make', AL,
        'Bore Ø10 H7 for the bush. Put a rod Ø6 through both bushes before the three screws are tightened.',
        [(1, box(4.5, 12.5, 2, 22, lo, 0)), (-1, cylx(5.0, 4.4, 12.6, a, z)), *[(-1, cylx(1.7, 4.4, 12.6, *p)) for p in lids], *[(-1, cylx(3.25, 9.0, 12.6, *p)) for p in lids]],
        minutes=(8, 1), who='mill cell', stock=(f'{AL} flat 25x10', 37),
    )  # fmt: skip
    M.add('lid_screws', 'Screws of the lid', 3, 'buy', 'DIN 912 M3x12', ops=[(1, o) for p in lids for o in (cylx(1.48, -3, 9, *p), cylx(2.75, 9, 12, *p))], torque=1.0)  # fmt: skip
    M.add('motor_screws', 'Screws into the motor', 2, 'buy', 'DIN 912 M2x5', ops=[(1, o) for x in (-8, 8) for o in (('cyl', 0.98, -3, 2, x, -8), ('cyl', 1.9, -5, -3, x, -8))], torque=0.25)  # fmt: skip
    M.add(
        'worm', 'Worm', 1, 'make', 'steel C45, turned',
        f"M8 thread outside, over 14 mm: this is the worm, pitch {q['pitch']:g}. Flanks polished, Ra 0.8. Spigot Ø2.58 0/-0.02 for the hollow shaft of the motor, spigot Ø5 h6 for the bearing. All three run true within 0.02.",
        [(1, ('cyl', 1.29, -13.6, -2.0, 0, 0)), (1, ('cyl', 4.0, -28.5, -13.6, 0, 0)), (1, ('cyl', 3.1, -28.7, -28.5, 0, 0)), (1, ('cyl', 2.5, -31.2, -28.7, 0, 0))],
        minutes=(12, 1), who='lathe cell', stock=('C45 round 10', 32),
        steps=['Round bar Ø10 in a collet: face it, centre it', 'Turn the spigot Ø5 h6, 2.5 long, and the shoulder Ø6.2', 'Turn Ø7.95 over 15 mm, cut the thread M8-6g with its relief at both ends, polish the flanks with paste on wood', 'Turn it round in the collet on the outside of the thread, centre it, turn the spigot Ø2.58 0/-0.02, 11.6 long, with light cuts', 'Run-out of both spigots 0.02'],
    )  # fmt: skip
    M.add('worm_bearing', 'Ball bearing at the end of the worm, takes its thrust', 1, 'buy', 'MR85ZZ', ops=[(1, ('cyl', 4.0, -31.2, -28.7, 0, 0)), (-1, ('cyl', 2.5, -31.2, -28.7, 0, 0))])  # fmt: skip
    flat = lambda x0, x1: (-1, box(x0, x1, a + 2.5, a + 4, z - 4, z + 4))
    M.add(
        'wheel', f"Worm wheel, {q['teeth']} teeth", 1, 'make', POM,
        f"Outside Ø16.4, {q['wide']:g} wide, bore Ø6 H7 with one flat, 5.5 +0.05/0 from flat to far side. {q['teeth']} teeth, cut with a tap M8 as in the steps. It has to run with the worm at 11.55 without play that can be felt and without a tight place.",
        [(1, cylx(8.2, -4.4, 4.4, a, z)), (-1, cylx(3.0, -4.5, 4.5, a, z)), (1, box(-4.4, 4.4, a + 2.5, a + 3.4, z - 2.2, z + 2.2))],
        minutes=(18, 4), who='mill cell', stock=('POM-C round 20', 12), work='Mill',
        steps=['Turn the blank Ø16.4 with its bore Ø6 H7. Leave the bore round for now', f"On the fourth axis: {q['teeth']} notches with an engraving cutter of 60 degrees, 0.6 deep, slanting by 3.2 degrees like a thread to the right. They give the number of teeth", 'Put the blank on a pin Ø6 in the vice, free to turn. A tap M8 in the spindle, 200 rpm, its middle at the height of the wheel', 'Bring the tap nearer by 0.05 a turn of the wheel until the axes stand 11.55 apart. The tap turns the wheel. Count the teeth: 40', 'Cut the flat of the bore with a cutter Ø2 and square the corners with a file', 'Blow the chips out, run it with its worm by hand'],
    )  # fmt: skip
    M.add(
        'out_shaft', 'Shaft of the gear', 1, 'make', '1.4305, turned and ground',
        'Ø6 h6. One flat 0.5 deep over 13 mm at the outer end, as at the gear motor that it stands for, one flat 0.5 deep in the wheel. Both flats on the same side.',
        [(1, cylx(3.0, -26.5, 12.0, a, z)), flat(-26.6, -13.5), flat(-4.4, 4.4)],
        minutes=(5, 1), who='mill cell', stock=('1.4305 round 6 h8', 41), work='Mill',
        steps=['Saw ground bar Ø6, face both ends, break the edges', 'In a V-block: both flats 0.5 deep in one clamping', 'Take the burr off, the bushes have to slide over it'],
    )  # fmt: skip
    M.add('bushes', 'Bush 6x10x10, cut to 8', 2, 'buy', 'bush 6x10x10', ops=[(1, cylx(5.0, -12.5, -4.5, a, z)), (1, cylx(5.0, 4.5, 12.5, a, z)), (-1, cylx(3.0, -13, 13, a, z))])  # fmt: skip
    import ownparts as P

    mid = 24.0 + P.RING20[3] - P.RING20[2] / 2  # middle of the ring magnet: the two Hall sensors stand over it
    face, z0 = -13.4, mid - AXIS15
    M.strip = P.board_ops('A15', 'M20G', lambda x, y, w: (y - P.STRIP['half'], face + w, z0 + x), 'back')
    M.strip += P.board_ops('A15', 'M20G', lambda x, y, w: (P.STRIP['half'] - y, 12.2 + w, CUT15 + 0.3 - x), 'front')
    M.add(
        'tray', 'Frame below the drive board', 1, 'make', 'PETG, printed',
        'The longer piece of the drive board lies on its rim with the parts into the frame, so that its two Hall sensors stand over the ring magnet of the motor. 3.4 high: 0.3 more or less changes nothing, because the board learns its sensors. Glued to motor and case with silicone.',
        [(1, box(-7.5, 7.5, face, -10.0, z0 + CUT15, 24.0)), (-1, box(-6.45, 6.45, face - 0.1, -9.9, z0 + CUT15 + 2.6, 24.1))],
        minutes=(9, 0.5), who='printer',
    )  # fmt: skip
    M.add('resistor', 'Resistor in the wire P24 between both pieces of the drive board', 1, 'buy', 'resistor 10R 2W')
    M.said = dict(long=-lo, ratio=q['teeth'])
    return M


# ---------------------------------------------------------------- the feed roller


def roller(kind, Motor, screws, base):
    """M20F: the roller that pulls the paper of the labels, straight on the shaft of the M20."""
    M = Motor(kind)
    M.base = base
    face = -2.0  # the cheek of the label head stands between motor and roller
    M.add('motor', 'Motor M20, finished and tested, with its drive board', 1, 'own', 'M20')
    three = ((-8, 8), (8, 8), (-8, -8))  # the fourth screw would stand in the block of the label head
    M.add(
        'cheek', 'Right cheek of the label head', 1, 'make', 'steel S235, sheet 2 mm',
        'In place of the right cheek of design/Units/feeds.pdf, N19/F8: the same outline and holes, but Ø8 for the shaft and three holes Ø2.4 for the motor. The two holes M3 are countersunk from the side of the motor, so that it lies flat. 0 is the axis of the roller, x looks to the label head plate, y up.',
        [(1, box(-14, 31.5, -13, 26, face, 0)), (-1, ('cyl', 4.0, face, 0, 0, 0)), *[(-1, ('cyl', 1.2, face, 0, *p)) for p in three],
         *[(-1, ('cyl', 1.7, face, 0, x, -10)) for x in (0.5, 23.5)], *[(-1, ('turnz', [(0, 0.01), (3.2, 0.01), (1.7, -1.5), (0, -1.5)], x, -10)) for x in (0.5, 23.5)],
         (-1, ('cyl', 2.525, face, 0, 14.5, 12)), (-1, ('cyl', 2.025, face, 0, -8.9, 3.5))],
        minutes=(6, 1), who='mill cell', stock=('S235 flat 50x2', 42), work='Laser and mill', steps=['Cut the outline and all holes with the laser, or drill them', 'Countersink the two holes Ø3.4 to Ø6.4, on the side of the motor', 'Take the burr off'],
    )  # fmt: skip
    M.add('motor_screws', 'Screws into the motor', 3, 'buy', 'DIN 912 M2x4', ops=[(1, o) for p in three for o in (('cyl', 0.98, face, 2, *p), ('cyl', 1.9, face - 2, face, *p))], torque=0.25)  # fmt: skip
    M.add(
        'block_screws',
        'Screws of the cheek into the block of the label head, before the motor goes on',
        2,
        'buy',
        'DIN 965 M3x6',
        torque=0.6,
    )
    a, b = -37.0, -4.5  # the roller from end to end, without its journal
    M.add(
        'roller', 'Core of the roller', 1, 'make', 'steel C45, turned',
        'Bore Ø5 H7, 9.5 deep, for the shaft of the motor, glued with 638. Ø6.4 with a rough face below the rubber, Ø9.4 beside it. Journal Ø4 h7 for the left cheek. Run-out 0.03.',
        [(1, ('cyl', 3.2, a, b - 8, 0, 0)), (1, ('cyl', 4.7, b - 8.5, b, 0, 0)), (1, ('cyl', 2.0, a - 3.5, a, 0, 0)), (-1, ('cyl', 2.5, b - 9.5, b, 0, 0))],
        minutes=(9, 1), who='lathe cell', stock=('C45 round 10', 39),
    )  # fmt: skip
    M.add(
        'tyre', 'Rubber of the roller', 1, 'make', 'polyurethane 70 Shore A, cast',
        'Cast round the core in a printed mould, then ground or turned to Ø9.4 with a sharp tool. The paper of the labels must not slip: 4 N at least with the finger roller on it.',
        [(1, ('cyl', 4.7, a + 0.5, b - 8.5, 0, 0)), (-1, ('cyl', 3.2, a, b, 0, 0))],
        minutes=(0, 12), who='by hand', stock=('PUR 70A cast', 0), work='Casting', steps=['Print the mould once: bore Ø10.4, split, with the core standing in both ends', 'Sand the core, clean it with alcohol, primer for metal', 'Mix 5 g, take the air out in the vacuum of the workshop, pour from below', 'Leave it 24 hours, open the mould', 'Turn it to Ø9.4 with a razor blade or grind it with grain 120'],
    )  # fmt: skip
    import ownparts as P

    # the drive board stands over the motor and looks away from the label head, because rolls and cheeks fill the other side
    mid = 24.0 + P.RING20[3] - P.RING20[2] / 2
    low, end = 13.4, mid + AXIS15  # height of the side with the parts, z of the end x = 0 of the whole strip
    M.strip = P.board_ops('A15', 'A15G', lambda x, y, w: (y - P.STRIP['half'], low - w, end - x), 'back')
    M.strip += P.board_ops(
        'A15', 'A15G', lambda x, y, w: (y - P.STRIP['half'], low + 7.2 + w, end - 2 * CUT15 + x), 'front'
    )
    M.add(
        'arm', 'Arm for the drive board', 1, 'make', 'PETG, printed',
        'Its foot is glued on both caps of the motor, with a cable tie round motor and foot. The longer piece of the drive board is glued below the arm with its parts down, its two Hall sensors over the ring magnet. The front piece lies on the arm, five short wires go round the end.',
        [(1, box(-7.5, 7.5, 10.0, 18.5, 0.5, 23.2)), (1, box(-7.5, 7.5, low + 2.0, 18.5, 0.5, end - CUT15 + 0.5)), (-1, box(-7.6, 7.6, 12.0, 14.0, 10.0, 13.0))],
        minutes=(24, 1), who='printer',
    )  # fmt: skip
    M.add('leads', 'Cable with 6 wires, 300 mm', 1, 'buy', 'cable 6')
    M.said = dict(long=-(a - 3.5))
    return M


# ---------------------------------------------------------------- fans

# The wheel of 108 is the one of the radiators in mill and lathe cell, wheel() in Motors/src/kit.py. round: outside of the wheel, hub, deep, middle: z of the wheel, blades: number, (long, degrees) at the hub and at the tip, rpm: how fast it turns in its place
FAN = {
    'M36F': dict(
        round=108.0,
        hub=34.0,
        deep=12.0,
        z=-22.0,
        blades=7,
        foot=(15.0, 40.0),
        tip=(26.0, 22.0),
        way=1,
        thick=2.4,
        rpm=5000,
    ),
    'M36C': dict(
        round=108.0,
        hub=34.0,
        deep=12.0,
        z=-22.0,
        blades=7,
        foot=(15.0, 40.0),
        tip=(26.0, 22.0),
        way=1,
        thick=2.4,
        rpm=6000,
    ),
    'M36D': dict(
        round=90.0,
        hub=34.0,
        deep=12.0,
        z=-22.0,
        blades=7,
        foot=(15.0, 40.0),
        tip=(24.0, 24.0),
        way=1,
        thick=2.2,
        rpm=7000,
        minutes=520,
        mm3=102800,
    ),
    'M36B': dict(
        round=55.0,
        hub=26.0,
        deep=12.0,
        z=-18.0,
        blades=6,
        foot=(12.0, 45.0),
        tip=(17.0, 30.0),
        way=-1,
        thick=1.8,
        rpm=7500,
    ),
}
# Grille of a cabinet. mat: wide, high and thick. flange: half wide and half high. holes: x and y of its four screws. sheet: opening in the door or lid.
# bars: how many level bars of the sheet stay across that opening, and how high. Behind the door of the mill cell lie its axes, and a kick breaks a printed grille. Then no arm gets through the steel
GRILLE = {
    'M36C': dict(
        mat=(116.0, 116.0, 9.0),
        flange=(74.0, 74.0),
        holes=(66.0, 66.0),
        sheet=(124.0, 124.0),
        thick=1.5,
        minutes=350,
        mm3=82572,
    ),
    'M36D': dict(
        mat=(92.0, 150.0, 9.0),
        flange=(55.0, 98.0),
        holes=(40.0, 92.0),
        sheet=(88.0, 146.0),
        thick=2.0,
        minutes=345,
        mm3=81900,
        bars=(5, 6.0),
    ),
}
GRILLE['V120'] = GRILLE['M36C'] | dict(sheet=(125.0, 125.0))
RIM, WALL = 3.0, 2.4  # mm: the rim that lies on the sheet, the walls round the mat
SLAT = dict(
    pitch=6.1, thick=1.2, deep=9.0
)  # slats like small roofs, all with the same distance. No straight wire passes: see wire()


def slots(kind):
    """Lower and upper edge of each opening in the sheet behind a grille, from its middle. More than one where bars of the sheet stay across it."""
    q = GRILLE[kind]
    n, bar = q.get('bars', (0, 0.0))
    high = (q['sheet'][1] - n * bar) / (n + 1)
    return [(-q['sheet'][1] / 2 + i * (high + bar), -q['sheet'][1] / 2 + i * (high + bar) + high) for i in range(n + 1)]


def slats(kind):
    """How the slats of a grille stand: number, distance, high in the drawing, clear way between two of them."""
    q = GRILLE[kind]
    high = SLAT['thick'] * math.sqrt(2)
    rise = SLAT['deep'] / 2
    way = (
        q['mat'][1] - 2 + 0.6 - rise - high
    )  # the lowest one starts in the lower wall, the top of the highest one ends in the upper wall
    n = math.ceil(way / SLAT['pitch'])
    return n + 1, way / n, high, way / n - high


def wire(kind):
    """mm by which the top of a slat stands over the lower edge of the next one. Over 0 no straight wire gets through, however thin, and nobody sees the mat."""
    return SLAT['deep'] / 2 - slats(kind)[3]


def between(kind):
    """mm2 across the air between the slats of a grille."""
    n, _, _, clear = slats(kind)
    return (n - 1) * clear / math.sqrt(2) * (GRILLE[kind]['mat'][0] - 4)


def grille(M, kind, door, n=1):
    """Grille, mat and its screws outside of a door or lid. door: z of the outer face of the sheet. The same part for fan and exhaust filter."""
    q = GRILLE[kind]
    w, h, t = q['mat'][0] / 2, q['mat'][1] / 2, q['mat'][2]
    a, b = door - t - SLAT['deep'], door - t
    x, y = q['holes']
    N, pitch, high, _ = slats(kind)
    rise = SLAT['deep'] / 2
    P = [-h + 1 - 0.3 + i * pitch for i in range(N)]
    roof = [('polyx', [(v, a), (v + rise, (a + b) / 2), (v, b), (v + high, b), (v + rise + high, (a + b) / 2), (v + high, a)], -w - 1, w + 1) for v in P]  # fmt: skip
    M.add(
        'grille', 'Grille with the seat of the mat', n, 'make', ASA,
        f'Stands outside of the sheet, its slats level like small roofs. The mat {2 * w:g} x {2 * h:g} lies in it behind four noses and comes out when the four screws are open. {N} slats {SLAT["thick"]:g} thick, {pitch:.2f} apart, up at 45 degrees to the middle of the {SLAT["deep"]:g} and down again: each covers the gap of the next one, so no finger and no straight wire gets through, and drops run off to the front. Print it on its front, with support below the rim only. It is no IP54.',
        [(1, box(-w - 0.5 - WALL, w + 0.5 + WALL, -h - 0.5 - WALL, h + 0.5 + WALL, a, door)), (1, box(-q['flange'][0], q['flange'][0], -q['flange'][1], q['flange'][1], door - RIM, door)), (-1, box(-w - 0.5, w + 0.5, -h - 0.5, h + 0.5, b, door + 0.1)), (-1, box(-w + 1, w - 1, -h + 1, h - 1, a - 0.1, b + 0.1)),
         *[(1, v) for v in roof], (1, box(-1, 1, -h + 0.5, h - 0.5, a, b)), *[(1, box(-8, 8, *sorted((s * (h - 1.5), s * (h + 1))), door - 1.2, door)) for s in (-1, 1)], *[(1, box(*sorted((s * (w - 1.5), s * (w + 1))), -8, 8, door - 1.2, door)) for s in (-1, 1)],
         *[(-1, ('cyl', 2.25, door - RIM - 0.1, door + 0.1, u, v)) for u in (-x, x) for v in (-y, y)]],
        minutes=(q['minutes'], 3), who='printer', mm3=q['mm3'], slats='^(slanted face|face slanted)',
    )  # fmt: skip
    M.add(
        'mat',
        f'Filter mat {2 * w:g} x {2 * h:g}',
        n,
        'buy',
        'filter mat G3',
        ops=[(1, box(-w, w, -h, h, b, door - 1.3))],
    )


def wheel(M, kind):
    q = FAN[kind]
    a, b, R, h = q['z'], q['z'] + q['deep'], q['round'] / 2, q['hub'] / 2
    mid = (a + b) / 2 + 0.6
    s = q['way']
    M.add(
        'wheel', 'Fan wheel', 1, 'make', 'PETG, printed',
        f"Printed with the closed side of the hub down, five walls, blades full. {q['blades']} blades {q['thick']:g} thick. Bore Ø5 H7, reamed after printing. A nut M3 lies in the slot of the hub, the key comes through the hole Ø3.4 between two blades. Balance it on two edges: cut from the rim of the hub until it stays in every place.",
        [(1, ('cyl', h, a, b, 0, 0)), (-1, ('cyl', h - 2, a + 2.4, b + 0.1, 0, 0)), (1, ('cyl', 7.5, a, b, 0, 0)), (1, ('fan', q['blades'], h - 1.0, R, (a + b) / 2, (q['foot'][0], s * q['foot'][1]), (q['tip'][0], s * q['tip'][1]), q['thick'])),
         (-1, ('cyl', 60.0, b, b + 9, 0, 0)), (-1, ('cyl', 60.0, a - 9, a, 0, 0)), (-1, ('cyl', 2.5, a - 1, b + 1, 0, 0)), (-1, cyly(1.7, 0, h + 0.5, 0, mid)), (-1, box(-2.85, 2.85, 3.9, 6.5, mid - 3.3, b + 0.1))],
        minutes=({108: 110, 90: 95, 55: 45}[2 * R], 4), who='printer', mm3={108: 16256, 90: 13664, 55: 6495}[2 * R],
    )  # fmt: skip
    M.add('wheel_nut', 'Nut in the hub', 1, 'buy', 'nut M3', ops=[(1, ('polyy', [(3.17 * math.sin(math.radians(v)), mid + 3.17 * math.cos(math.radians(v))) for v in range(0, 360, 60)], 4.0, 6.4)), (-1, cyly(1.55, 3, 7, 0, mid))])  # fmt: skip
    M.add('wheel_screw', 'Set screw of the wheel', 1, 'buy', 'DIN 913 M3x6', ops=[(1, cyly(1.48, 2.5, 8.5, 0, mid))], torque=0.5)  # fmt: skip


def hexagon(x, y, r, a, b):
    return (
        'poly',
        [(x + r * math.cos(math.radians(v)), y + r * math.sin(math.radians(v))) for v in range(0, 360, 60)],
        a,
        b,
    )


def bolt(p, seat, way=1):
    """M4 x 12: shank and head. seat: where the head lies."""
    return ('cyl', 1.96, *sorted((seat, seat + 12 * way)), *p), ('cyl', 3.5, *sorted((seat, seat - 4 * way)), *p)


CHANNEL = dict(
    screws=(44.0, 78.0),
    fan=(88.0, 110.0),
    outlet=(88.0, 140.0),
    wide=50.0,
    high=84.0,
    long=43.0,
    soft=2.0,
    apart=440.0,
    minutes=260,
    mm3=57100,
)  # its screws and its two openings in the end wall of the cabinet, half width, half height and length of the two boxes between cabinet and door, the foam of 3 mm pressed between box and door, height of the outlet over the fan


def channel(M, kind, screws, ways):
    """The mill cell: behind the narrow end of its cabinet stands the sheet that closes the cell, 45 mm away. Two printed boxes bridge that gap, so that no air and no chip of the cell gets into the cabinet.
    The lower one holds the fan. Both have the same grille outside. z: door, foam, box, end wall of the cabinet."""
    c, q = CHANNEL, FAN[kind]
    X, Y, R = c['wide'], c['high'], q['round'] / 2
    front = -33.0
    back, door = (
        front + c['long'],
        front - c['soft'] - GRILLE[kind]['thick'],
    )  # face on the cabinet, outer face of the door
    at = [(x, y) for x in (-c['screws'][0], c['screws'][0]) for y in (-c['screws'][1], c['screws'][1])]
    t = 2.4

    def shell(up=0.0):
        """Box, its four seats for the nuts, with the slots for them from the side, and the holes for the screws."""
        ends = [
            (1, box(*sorted((s * 38, s * X)), up + min(v * 72, v * Y), up + max(v * 72, v * Y), back - 13, back))
            for s in (-1, 1)
            for v in (-1, 1)
        ]
        out = [
            (1, box(-X, X, up - Y, up + Y, front, back)),
            (-1, box(t - X, X - t, up + t - Y, up + Y - t, front - 0.1, back + 0.1)),
            *ends,
        ]
        cut = [(-1, ('cyl', 2.25, back - 13.1, back + 0.1, x, up + y)) for x, y in at]
        return out, cut + [
            (
                -1,
                box(
                    *sorted((math.copysign(39.8, x), math.copysign(X + 0.1, x))),
                    up + y - 3.65,
                    up + y + 3.65,
                    back - 9.9,
                    back - 6.5,
                ),
            )
            for x, y in at
        ]

    add, cut = shell()
    arm = [
        box(*v)
        for v in ((16, 47, -7, 7, -4, 0), (-47, -16, -7, 7, -4, 0), (-5, 5, 16, 47, -4, 0), (-5, 5, -47, -16, -4, 0))
    ]
    M.add(
        'frame', 'Box with the seat of the motor', 1, 'make', ASA,
        f'Between the end wall of the cabinet and the door of the cell, screwed to the cabinet. Printed on its face towards the door, with support below plate and arms. The wheel runs in the ring Ø{2 * R + 3:g}: 1.5 of air all round. Its edge towards the door presses 1 mm into the foam there.',
        [*add, (1, box(-X, X, -Y, Y, -25, -22.6)), (1, ('cyl', R + 3.9, -25, 0, 0, 0)), (-1, ('cyl', R + 1.5, -25.1, 0.1, 0, 0)), *[(1, v) for v in arm], (1, ('cyl', 18.5, -4, 0, 0, 0)), (-1, ('cyl', 5.0, -4.1, 0.1, 0, 0)),
         *[(-1, ('cyl', 1.7, -4.1, 0.1, *p)) for p in ways], *[(-1, ('turnz', [(0, -4.01), (3.3, -4.01), (1.7, -2.4), (0, -2.4)], *p)) for p in ways], *cut],
        minutes=(q['minutes'], 4), who='printer', mm3=q['mm3'],
    )  # fmt: skip
    up = c['apart']
    add, cut = shell(up)
    M.add('outlet', 'Box of the outlet', 1, 'make', ASA, f'The same box without the fan, {up:g} above it. Its edge towards the door presses 1 mm into the foam there.', [*add, *cut], minutes=(c['minutes'], 2), who='printer', mm3=c['mm3'])  # fmt: skip
    grille(M, kind, door, 2)
    M.add('foam', 'Foam strip round both openings, inside on the door, 1.2 m', 1, 'buy', 'foam strip 3x10')
    x, y = GRILLE[kind]['holes']
    P = [(u, v + w) for w in (0, up) for u in (-x, x) for v in (-y, y)]
    M.add('door_screws', 'Screws of the two grilles', 8, 'buy', 'DIN 912 M4x12', ops=[(1, o) for p in P[:4] for o in bolt(p, door - RIM)], torque=0.8)  # fmt: skip
    M.add('door_nuts', 'Rivet nut in the door', 8, 'buy', 'rivet nut M4', ops=[(1, ('cyl', 3.0, door, door + 11, *p)) if i == 0 else (-1, ('cyl', 2.05, door - 1, door + 12, *p)) for p in P[:4] for i in (0, 1)])  # fmt: skip
    wall = back + 1.5
    M.add('box_screws', 'Screws from the inside of the cabinet into the two boxes', 8, 'buy', 'DIN 912 M4x12', ops=[(1, o) for p in at for o in bolt(p, wall, -1)], torque=0.8)  # fmt: skip
    M.add('box_nuts', 'Nut in its slot in the box', 8, 'buy', 'nut M4', ops=[(1, hexagon(*p, 4.04, back - 9.8, back - 6.6)) if i == 0 else (-1, ('cyl', 2.05, back - 11, back - 5, *p)) for p in at for i in (0, 1)])  # fmt: skip
    M.said = dict(long=31 - door + 18, rpm=f"{q['rpm']:,}", up=f'{up:g}')


def vent(kind, Motor, screws, base):
    """The way out for the air of a cabinet: grille and mat of the fan M36C in an opening of 125 x 125, where the STEGO EF 118 sits today. It has no motor."""
    M = Motor(kind)
    M.plain = True
    grille(M, kind, 0.0)
    x, y = GRILLE[kind]['holes']
    ear, t = [(u, v) for u in (-x, x) for v in (-y, y)], GRILLE[kind]['thick']
    M.add('door_screws', 'Screws through the door', 4, 'buy', 'DIN 912 M4x12', ops=[(1, o) for p in ear for o in bolt(p, -RIM)], torque=0.8)  # fmt: skip
    M.add('door_nuts', 'Nut behind the door', 4, 'buy', 'nut M4', ops=[(1, hexagon(*p, 4.04, t, t + 3.2)) if i == 0 else (-1, ('cyl', 2.05, t - 1, t + 5, *p)) for p in ear for i in (0, 1)])  # fmt: skip
    M.said = dict(long=18.0)
    return M


def fan(kind, Motor, screws, base):
    """M36F: only the wheel, for the radiators and boxes of the cells. M36C: with frame, grille and mat, for the door of a cabinet. M36B: for the cooling inlet of the oven N09. M36D: fan and outlet in the narrow end of the cabinet of the mill cell."""
    M, q = Motor(kind), FAN[kind]
    M.base = base
    M.add('motor', 'Motor M36, finished and tested, with its drive board', 1, 'own', 'M36')
    R = q['round'] / 2
    ways = ((12, 0), (0, 12), (-12, 0), (0, -12))
    if kind == 'M36C':
        door = -28.0  # outer face of the door, 1.5 thick
        inn = door + 1.5
        ear = [(x, y) for x in (-66, 66) for y in (-66, 66)]
        arm = [box(*v) for v in ((16, 58, -5, 5, -4, 0), (-58, -16, -5, 5, -4, 0), (-5, 5, 16, 58, -4, 0), (-5, 5, -58, -16, -4, 0))]  # fmt: skip
        M.add(
            'frame', 'Frame with the seat of the motor', 1, 'make', ASA,
            'Stands inside the door. Printed on its flange, with support below the four arms. The wheel runs in the ring Ø111: 1.5 of air all round. The thin cross keeps the mat away from the wheel.',
            [(1, box(-74, 74, -74, 74, inn, inn + 4)), (1, ('cyl', 58.5, inn, 0, 0, 0)), (-1, ('cyl', R + 1.5, inn - 0.1, 0.1, 0, 0)), *[(1, v) for v in arm], (1, box(-57, 57, -1, 1, inn, inn + 2)), (1, box(-1, 1, -57, 57, inn, inn + 2)), (1, ('cyl', 18.5, -4, 0, 0, 0)), (-1, ('cyl', 5.0, -4.1, 0.1, 0, 0)),
             *[(-1, ('cyl', 1.7, -4.1, 0.1, *p)) for p in ways], *[(-1, ('turnz', [(0, -4.01), (3.3, -4.01), (1.7, -2.4), (0, -2.4)], *p)) for p in ways], *[(-1, ('cyl', 2.25, inn - 0.1, inn + 4.1, *p)) for p in ear], *[(-1, ('poly', [(p[0] + 4.1 * math.cos(math.radians(v)), p[1] + 4.1 * math.sin(math.radians(v))) for v in range(0, 360, 60)], inn + 1.6, inn + 4.1)) for p in ear]],
            minutes=(424, 4), who='printer', mm3=83156,
        )  # fmt: skip
        grille(M, kind, door)
        M.add('door_screws', 'Screws through the door', 4, 'buy', 'DIN 912 M4x12', ops=[(1, o) for p in ear for o in bolt(p, door - RIM)], torque=0.8)  # fmt: skip
        M.add('door_nuts', 'Nut in the frame', 4, 'buy', 'nut M4', ops=[(1 if i == 0 else -1, o) for p in ear for i, o in enumerate((('poly', [(p[0] + 4.04 * math.cos(math.radians(v)), p[1] + 4.04 * math.sin(math.radians(v))) for v in range(0, 360, 60)], inn + 1.6, inn + 4.8), ('cyl', 2.05, inn, inn + 6, *p)))])  # fmt: skip
        M.said = dict(long=31 - door + 18, rpm=f"{q['rpm']:,}")
    elif kind == 'M36D':
        channel(M, kind, screws, ways)
    elif kind == 'M36B':
        lo, hi = -21.0, 43.0
        arm = [
            box(*v)
            for v in (
                (16, 29, -3, 3, -4, 0),
                (-29, -16, -3, 3, -4, 0),
                (-3, 3, 16, 29, -4, 0),
                (-3, 3, -29, -16, -4, 0),
            )
        ]
        M.add(
            'frame', 'Housing 60 x 60 x 64', 1, 'make', ASA,
            'As large as the place that is kept free for the bought fan in its holder, 64 high with the filter. Printed with the wheel side down, support below the four arms. The wheel runs in the bore Ø56.6: 0.8 of air all round.',
            [(1, box(-29.9, 29.9, -29.9, 29.9, lo, hi - 5)), (-1, ('cyl', R + 0.8, lo - 0.1, 0.0, 0, 0)), (-1, box(-28.2, 28.2, -28.2, 28.2, 0, hi)), *[(1, v) for v in arm], (1, ('cyl', 17.0, -4, 0, 0, 0)), (-1, ('cyl', 5.0, -4.1, 0.1, 0, 0)),
             *[(-1, ('cyl', 1.7, -4.1, 0.1, *p)) for p in ways], *[(-1, ('turnz', [(0, -4.01), (3.3, -4.01), (1.7, -2.4), (0, -2.4)], *p)) for p in ways], (-1, box(-4, 4, 28, 30, 30, hi))],
            minutes=(210, 3), who='printer', mm3=41353,
        )  # fmt: skip
        M.add(
            'grille', 'Grille over the mat', 1, 'make', ASA, 'Clicks over the edge of the housing with a drop of silicone. It comes off to change the mat.',
            [(1, box(-29.9, 29.9, -29.9, 29.9, hi - 5, hi)), (-1, box(-28.2, 28.2, -28.2, 28.2, hi - 5.1, hi - 2)), (-1, box(-26, 26, -26, 26, hi - 2.1, hi + 0.1)), *[(1, box(-27, 27, y, y + 1.6, hi - 2, hi)) for y in (-19.8, -11.8, -3.8, 4.2, 12.2, 20.2)]],
            minutes=(35, 1), who='printer', mm3=3928,
        )  # fmt: skip
        M.add('mat', 'Filter mat 56 x 56, pressed to 8', 1, 'buy', 'filter mat G3', ops=[(1, box(-28, 28, -28, 28, 33, hi - 2))])  # fmt: skip
        M.said = dict(long=hi - lo)
    else:
        M.said = dict(long=-q['z'])
    wheel(M, kind)
    if kind != 'M36F':
        screws(M, 'motor_screws', 'Screws into the motor', 3, 8, list(ways), -4.0, 1, head=False, style='DIN 965', torque=0.6)  # fmt: skip
    return M


def hot(kind, Motor, screws, base):
    """M36H: the fan of the oven N09. Only a steel shaft and a steel wheel are in the hot air. The motor stands 40 over the roof."""
    M = Motor(kind)
    M.base = base
    # z = 0 is the face of the motor. The roof of the oven lies 40 lower, its inner face 64 lower, as the bought fan has it
    roof, inside = -40.0, -64.0
    plate = inside - 1.6
    P4 = [(x, y) for x in (-46, 46) for y in (-33, 33)]
    M.add('motor', 'Motor M36, finished and tested, with its drive board', 1, 'own', 'M36')
    M.add(
        'stand', 'Stand of the motor', 1, 'make', 'steel S235, sheet 1.5 mm',
        'One strip, bent twice to a bridge. Two feet with two holes Ø4.5 each, on the same four screws as the plate in the roof. Top with a hole Ø12 for the shaft, square to it within 0.3.',
        [(1, box(-52, 52, -20, 20, -1.5, 0)), (1, box(-52, -50.5, -20, 20, roof + 1.5, 0)), (1, box(50.5, 52, -20, 20, roof + 1.5, 0)), (1, box(-52, -40, -39, 39, roof + 1.5, roof + 3)), (1, box(40, 52, -39, 39, roof + 1.5, roof + 3)),
         (-1, ('cyl', 6.0, -2, 0.1, 0, 0)), *[(-1, ('cyl', 1.7, -2, 0.1, x, y)) for x, y in ((12, 0), (0, 12), (-12, 0), (0, -12))], *[(-1, ('cyl', 2.25, roof, roof + 4, *p)) for p in P4]],
        minutes=(14, 5), who='mill cell', stock=('S235 flat 80x1.5', 215), work='Sheet', steps=['Cut the strip: feet 78 wide, bridge 40 wide', 'Drill or cut all holes in the flat strip', 'Bend four times by 90 degrees with 1.5 inside', 'Check the top against the feet: parallel within 0.3'],
    )  # fmt: skip
    M.add('motor_screws', 'Screws into the motor', 4, 'buy', 'DIN 912 M3x5', ops=[(1, o) for x, y in ((12, 0), (0, 12), (-12, 0), (0, -12)) for o in (('cyl', 1.48, -1.5, 3.5, x, y), ('cyl', 2.75, -4.5, -1.5, x, y))], torque=0.8)  # fmt: skip
    M.add(
        'sleeve', 'Sleeve with cooling fins', 1, 'make', AL,
        'Joins both shafts. Bore Ø5 H7 from above, 16 deep, bore Ø6 H7 from below, 12 deep, both true within 0.02. Four fins Ø40 give the heat of the shaft to the air before it reaches the motor. Two set screws M3 on each shaft, the lower two between the fins.',
        [(1, ('cyl', 7.0, -36, -7, 0, 0)), *[(1, ('cyl', 20.0, w, w + 1.5, 0, 0)) for w in (-34, -30, -26, -22)], (-1, ('cyl', 2.5, -24, -6.9, 0, 0)), (-1, ('cyl', 3.0, -36.1, -24, 0, 0)), (-1, cyly(1.25, 0, 8, 0, -11)), (-1, cylx(1.25, 0, 8, 0, -11)), (-1, cyly(1.25, 0, 8, 0, -27.25)), (-1, cylx(1.25, 0, 8, 0, -27.25))],
        minutes=(16, 1.5), who='lathe cell', stock=(f'{AL} round 45', 32), work='Lathe and mill',
        steps=['Round bar Ø45: face it, drill and ream Ø5 H7 through', 'Turn Ø14 above, the four fins 1.5 thick with grooves 2.5 wide down to Ø14', 'Bore Ø6 H7 from the other end, 12 deep, in the same clamping of the outside', 'Four threads M3 across, two and two, 90 degrees apart'],
    )  # fmt: skip
    M.add('sleeve_screws', 'Set screw of the sleeve', 4, 'buy', 'DIN 913 M3x4', ops=[(1, cyly(1.24, 2.5, 6.5, 0, -11)), (1, cylx(1.24, 2.5, 6.5, 0, -11)), (1, cyly(1.24, 3.0, 7.0, 0, -27.25)), (1, cylx(1.24, 3.0, 7.0, 0, -27.25))], torque=0.9)  # fmt: skip
    low = inside - 24.0
    M.add('hot_shaft', 'Shaft in the hot air', 1, 'make', '1.4305, turned and ground', 'Cut from ground bar Ø6 h8. Straight within 0.03. Thread M4 at the lower end, 8 long, for the wheel.', [(1, ('cyl', 3.0, low + 8, -24.2, 0, 0)), (1, ('cyl', 2.0, low, low + 8, 0, 0))], minutes=(6, 0.5), who='lathe cell', stock=('1.4305 round 6 h8', -24.2 - low + 3))  # fmt: skip
    M.add(
        'plate', 'Plate in the roof', 1, 'make', '1.4301, sheet 1.5 mm',
        'In place of the plate of design/Units/feeds.pdf, N09/F4: the same outline and the four holes Ø4.5, but no holes for a fan. Hole Ø8 for the shaft.',
        [(1, box(-54, 54, -44, 44, plate, plate + 1.6)), (-1, ('cyl', 4.0, plate - 1, inside + 1, 0, 0)), *[(-1, ('cyl', 2.25, plate - 1, inside + 1, *p)) for p in P4]],
        minutes=(5, 1), who='mill cell', stock=('1.4301 flat 90x1.6', 110), work='Laser or mill', steps=['Cut the outline and the five holes', 'Take the burr off'],
    )  # fmt: skip
    w1 = low + 7.2
    n, inner, outer, tall = 8, 17.0, 38.0, 12.0
    turned = lambda x, y, i: (x * math.cos(2 * math.pi * i / n) - y * math.sin(2 * math.pi * i / n), x * math.sin(2 * math.pi * i / n) + y * math.cos(2 * math.pi * i / n))  # fmt: skip
    quad = lambda P, i, a, b: ('poly', [turned(*p, i) for p in P], a, b)
    disc = [(1, ('cyl', 18.0, w1, w1 + 0.8, 0, 0)), (-1, ('cyl', 2.05, w1 - 1, w1 + 2, 0, 0))]
    M.add(
        'wheel', 'Wheel in the hot air', 1, 'make', '1.4301, sheet 0.8 mm',
        f'{n} blades, bent up by 90 degrees out of a star. Ø76 outside, blades {tall:g} high, as the wheel of the bought fan. It is drawn flat, as it is cut. Balance it on two edges with a file.',
        [*disc[:1], *[(1, quad([(inner - 1, 0), (outer, 0), (outer, 0.8), (inner - 1, 0.8)], i, w1, w1 + tall)) for i in range(n)], disc[1]],
        flat=[*disc[:1], *[(1, quad([(inner - 1, 0), (outer, 0), (outer, tall - 0.6), (inner + 3, tall - 0.6)], i, w1, w1 + 0.8)) for i in range(n)], disc[1]],
        minutes=(4, 8), who='mill cell', stock=('1.4301 flat 80x0.8', 82), work='Sheet', steps=['Cut the star out of the sheet with the laser of the motor cell, or saw and file it', 'Bend the eight blades up by 90 degrees over a steel block, all to the same side', 'Put it on a rod Ø4 between two edges and file the heavy side until it stays in every place'],
    )  # fmt: skip
    M.add('wheel_nuts', 'Nut below the wheel, and one more to lock it', 2, 'buy', 'nut M4 A2', ops=[(1, ('cyl', 3.4, low + 1.2, w1, 0, 0)), (-1, ('cyl', 2.05, low, w1 + 1, 0, 0))])  # fmt: skip
    M.add('roof_screws', 'Screws through the roof', 4, 'buy', 'screw M4x40 A2 with nut', ops=[(1, ('cyl', 1.96, plate - 3, roof + 6.5, *p)) for p in P4])  # fmt: skip
    M.said = dict(long=-low)
    return M


HEADS = {'M36P': (pump, 'M36'), 'M36A': (pump, 'M36'), 'A15G': (gripper, None), 'M20G': (worm, 'M20'), 'M20F': (roller, 'M20'), 'M36F': (fan, 'M36'), 'M36C': (fan, 'M36'), 'M36D': (fan, 'M36'), 'M36B': (fan, 'M36'), 'V120': (vent, None), 'M36H': (hot, 'M36')}  # fmt: skip


def maker(kind):
    """The function of ownparts.BUILD for one kind."""

    def make(k):
        import ownparts

        fn, base = HEADS[k]
        return fn(k, ownparts.Motor, ownparts.screws, base)

    return make


BUILD = {k: maker(k) for k in HEADS}
