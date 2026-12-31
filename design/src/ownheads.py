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

# throw: how far the pin stands beside the shaft. M36P pulls a vacuum. M36A presses air and water: half the way, so that the motor can start against 1.5 bar
PUMP = {
    'M36P': dict(throw=2.0, plate=8.0, rpm=3900),
    'M36A': dict(throw=1.0, plate=7.0, rpm=3000),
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
        minutes=(4, 0.5), who='mill cell', stock=('S235 flat 40x3', 36),
    )  # fmt: skip
    case = [
        (1, box(-20, L, -H, H, lo, 0)), (1, box(18.6, L, -H, H, -0.1, hi)),
        (-1, ('cyl', 16.5, lo, -3.2, 0, 0)), (1, ('cyl', 5.6, -5.4, -3.1, 0, 0)), (-1, ('cyl', 4.0, lo, 0.1, 0, 0)),
        *[(-1, ('cyl', 1.7, -3.3, 0.1, x, y)) for x, y in ((12, 0), (0, 12), (-12, 0), (0, -12))],
        (-1, cylx(h['clamp'], 21.6, L, 0, m)), (-1, cylx(9.5, 14, L, 0, m)), (-1, box(8, 22, -14, 14, -16, -6.2)),
        *[(-1, cylx(1.7, 15.0, L, y, z)) for y, z in at4],
        *[(-1, box(18.4, 21.0, *sorted((math.copysign(13.2, y), math.copysign(H, y))), z - 2.8, z + 2.8)) for y, z in at4],
        *[(-1, cylx(2.8, -20, -11.8, y, z)) for y in (-15.5, 15.5) for z in (-25.5, -5.5)],
        (-1, cylx(2.5, -20, -10, 0, -18.2)), (-1, cyly(2.0, -H, H, 0, -23.0)),
    ]  # fmt: skip
    M.add(
        'case', 'Case of the pump', 1, 'make', ASA,
        'Printed with the open side of the shaft down, four walls, 40 % filling. The collar round the shaft keeps water of a torn diaphragm away from the motor, the hole Ø5 below and the two Ø4 beside let it out: do not close them. '
        'Through the hole Ø5 goes the key for the set screws. Four brass inserts M4 go into the holes Ø5.6 below, with a soldering iron. Four nuts M3 slide into the slots from the side.',
        case, minutes=(150, 3), who='printer',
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
    M.add('nuts', 'Nut in the slot of the case', 4, 'buy', 'nut M3', ops=[(1 if i == 0 else -1, o) for y, z in at4 for i, o in enumerate((('polyx', [(y + 3.17 * math.cos(math.radians(a_)), z + 3.17 * math.sin(math.radians(a_))) for a_ in range(0, 360, 60)], 18.55, 20.95), cylx(1.55, 18.4, 21, y, z)))])  # fmt: skip
    M.add('lid', 'Lid of the case', 1, 'make', ASA, 'Pressed in with a thin bead of silicone, so that it can come off again. The notch is for a screwdriver.', [(1, ('cyl', 16.4, lo, lo + 3, 0, 0)), (-1, box(-17, -13, -4, 4, lo, lo + 1.5))], minutes=(12, 0.5), who='printer')  # fmt: skip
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
        minutes=(95, 0.5), who='printer',
    )  # fmt: skip
    M.add('foot_screws', 'Screws of the foot into the case', 4, 'buy', 'DIN 912 M4x12', ops=[(1, o) for y in (-15.5, 15.5) for z in (-25.5, -5.5) for o in (cylx(1.62, a + 4.4, a + 16.4, y, z), cylx(3.5, a + 0.4, a + 4.4, y, z))], torque=0.8)  # fmt: skip
    M.add('claw', 'Small plate behind the rail', 1, 'make', 'steel S235, plate', 'Thread M4 near one end. Turned along the rail while the pump goes on, then across it.', [(1, box(-36.2, -32.2, -5, 5, low - 9.0, low + 3.0)), (-1, cylx(1.65, -36.2, -32.2, 0, low - 4.0))], minutes=(2, 0.5), who='mill cell', stock=('S235 flat 12x4', 11))  # fmt: skip
    M.add('claw_screw', 'Screw of the small plate', 1, 'buy', 'DIN 912 M4x12', ops=[(1, cylx(1.62, b - 4.4 - 12, b - 4.4, 0, low - 4.0)), (1, cylx(3.5, b - 4.4, b - 0.4, 0, low - 4.0))], torque=0.8)  # fmt: skip


BUILD = {'M36P': (pump, 'M36'), 'M36A': (pump, 'M36')}
