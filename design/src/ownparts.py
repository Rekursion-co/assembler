"""Every motor that the motor cell makes, as a set of real parts: shape, material, fit, and what is bought. Read by ownmotors.py, which draws and lists them.

The magnetic sizes come from Motors/inputs/step_motors.csv and magnet_motors.csv and are not changed here. What a shop sells comes from Motors/inputs/own_bought.csv.
z runs along the shaft. 0 is the front face, on which the motor is screwed. The shaft looks to -z.

A part has ops, a list of (+1 or -1, shape), done one after the other:
('cyl', r, z0, z1, x, y)   ('ring', inner r, outer r, z0, z1)   ('box', x0, x1, y0, y1, z0, z1)   ('poly', [(x, y), ...], z0, z1)
"""

import csv, math, pathlib

import ownheads

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
num = lambda r: {k: float(v) for k, v in r.items() if v and v.replace('.', '').replace('-', '').isdigit()}
MOTORS = {r['motor']: num(r) for p in ('step', 'magnet') for r in rd(f'Motors/inputs/{p}_motors.csv')}
STEP = {r['motor'] for r in rd('Motors/inputs/step_motors.csv')}
HEAD = {r['motor']: float(r['head']) for r in rd('Motors/data/pieces.csv') if r['piece'] == 'wound'}
SHEET = 0.35  # mm, with its varnish
FILL = 0.96

# bore, outside, wide
BEARING = {
    '608ZZ': (8, 22, 7),
    '688ZZ': (8, 16, 5),
    '625ZZ': (5, 16, 5),
    'MR115ZZ': (5, 11, 4),
    'MR95ZZ': (5, 9, 3),
    'MR85ZZ': (5, 8, 2.5),
    '6902ZZ': (15, 28, 7),
    '6901ZZ': (12, 24, 6),
    '693ZZ': (3, 8, 4),
    'MR52ZZ': (2, 5, 2.5),
}
WAVE = {
    16: 0.7,
    11: 0.7,
    9: 0.5,
    8: 0.5,
    24: 1.0,
}  # height of the wave washer in the finished motor, by the bore it lies in

ALU = 'EN AW-6082-T6'
SUS = '1.4305, turned'
CHIP, GAP, BOARD, MAGNET = (
    1.1,
    0.8,
    2.0,
    2.5,
)  # chip on its board, air over the magnet, the board (electronics/E1), the magnet of the encoder

# What stands at the front has to be the same as at the bought motor. pilot: diameter and height, holes: half pitch and thread, shaft: length outside.
# front, rear: the caps, where the table of the magnetic sizes cannot be made. body: half pitch or place of the screws that hold the motor together
FRONT = {
    'M42': dict(pilot=(22, 2.0), at=15.5, thread=3, shaft=24, wide=42.3, corner=5.2, fronts='625ZZ', rears='625ZZ', free=(0.8, 0.8)),
    'M42P': dict(pilot=(22, 2.0), at=15.5, thread=3, shaft=20, wide=42.3, corner=5.2, fronts='625ZZ', rears='MR115ZZ', free=(0.6, 0.4)),
    'M57': dict(pilot=(38.1, 1.6), at=23.57, thread=5, shaft=21, wide=56.4, corner=3.0, fronts='608ZZ', rears='688ZZ', free=(0.6, 0.5)),
    'M60': dict(pilot=(50, 3.0), at=24.75, thread=5, shaft=30, wide=60, corner=4.0, fronts='6902ZZ', rears='6901ZZ', free=(0.5, 0.5)),
    'M60F': dict(pilot=(22, 3.0), at=15.6, thread=4, shaft=38, wide=60, corner=4.0, fronts='6902ZZ', rears='6901ZZ', free=(0.5, 0.5), front=14),
    'M36': dict(pilot=None, at=12.0, thread=3, shaft=24, wide=36, corner=2.0, fronts='MR115ZZ', rears='MR95ZZ', free=(0.4, 0.4), front=8, axes=True),
    'M20': dict(pilot=None, at=8.0, thread=2, shaft=13.5, wide=20, corner=0.8, fronts='MR85ZZ', rears='MR85ZZ', free=(0.4, 0.4)),
}  # fmt: skip
CORE = {2: 1.6, 2.5: 2.05, 3: 2.5, 4: 3.3, 5: 4.2}
CLEAR = {2: 2.4, 2.5: 2.9, 3: 3.4, 4: 4.5}
HEADS = {2: (4.4, 2.0), 2.5: (5.0, 2.5), 3: (6.5, 3.0), 4: (8.0, 4.0)}  # pocket and height of the head DIN 912


def motor(kind):
    """The row of the magnetic sizes of a kind: M42B is an M42 with a brake."""
    return MOTORS[core(kind)]


def core(kind):
    k = {'A15': 'M15', 'A15L': 'M15L', 'A15G': 'M15'}.get(kind, kind)
    return k if k in MOTORS else k[:-1]


def stack(kind):
    m = motor(kind)
    return m['units'] * (2 * m['cap'] + m['apart']) if core(kind) in STEP else m['stack']


# ---------------------------------------------------------------- the sheets


def polar(r, a):
    return (r * math.cos(a), r * math.sin(a))


def arc(r, a, b, far=0.45):
    """Points on a circle, near enough that a chord leaves it by less than 0.002 mm."""
    n = max(1, math.ceil(abs(b - a) * r / max(0.1, min(far, math.sqrt(0.016 * r)))))
    return [polar(r, a + (b - a) * i / n) for i in range(n + 1)]


def square(half, corner):
    h, c = half, half - corner
    return [(h, -c), (h, c), (c, h), (-c, h), (-h, c), (-h, -c), (-c, -h), (c, -h)]


def lamination(kind):
    """Outline of one stator sheet and one rotor sheet: dict(outside, inside, holes=[(x, y, d)]), dict(outside, holes)."""
    m, k = motor(kind), core(kind)
    if k in STEP:
        bore, poles, wide = m['rotor'] + m['gap'], 8, m['pole']
        lip, bottom = bore + m['deep'] + m['shoe'], m['half'] - m['yoke']
        pitch, n = 2 * math.pi / m['pairs'], int(m['per_pole'])
        t = m['tooth_stator'] * pitch
        face = []
        for i in range(n):
            a = (i - (n - 1) / 2) * pitch
            face += arc(bore, a - t / 2, a + t / 2)
            if i < n - 1:
                face += arc(bore + m['deep'], a + t / 2, a + pitch - t / 2)
        edge = ((n - 1) * pitch + t) / 2
        # 3 % of the square are cut off at the corners, as in the sums of the mass
        out, holes = square(m['half'], round(2 * m['half'] * math.sqrt(0.015), 1)), body_holes(kind)
        u, q = m['tooth_rotor'] * pitch, m['rotor']
        rotor = []
        for i in range(int(m['pairs'])):
            a = i * pitch
            rotor += arc(q, a - u / 2, a + u / 2) + arc(q - m['deep'], a + u / 2, a + pitch - u / 2)
    else:
        bore, poles, wide = m['bore'], int(m['slots']), m['tooth']
        lip, bottom = bore + m['tip'], m['half'] - m['yoke']
        edge = math.pi / poles - m['mouth'] / 2 / bore
        face = arc(bore, -edge, edge)
        out, holes = arc(m['half'], 0, 2 * math.pi)[:-1], []
        n = int(m['poles'] * m['split'])
        hub = m['flat'] - m['magnet']
        rotor = [polar(hub / math.cos(math.pi / n), (2 * i + 1) * math.pi / n) for i in range(n)]
    inside, a_lip, a_low = [], math.asin(wide / 2 / lip), math.asin(wide / 2 / bottom)
    for i in range(poles):
        a = 2 * math.pi * i / poles
        side = arc(lip, -edge, -a_lip)[::-1]
        one = [polar(bottom, -a_low), *side, *face, *[(x, -y) for x, y in side[::-1]]]
        c, s = math.cos(a), math.sin(a)
        inside += [(x * c - y * s, x * s + y * c) for x, y in one]
        inside += arc(bottom, a + a_low, a + 2 * math.pi / poles - a_low)[:-1]
    rounds = lambda P: [(round(x, 4), round(y, 4)) for x, y in P]
    clean = lambda P: [p for i, p in enumerate(P) if math.dist(p, P[i - 1]) > 1e-3]
    return (
        dict(outside=clean(rounds(out)), inside=clean(rounds(inside)), holes=holes),
        dict(outside=clean(rounds(rotor)), holes=[(0.0, 0.0, m['shaft'])]),
    )


def body_places(kind):
    """The four screws that hold a motor together. The driver of the cell stands half x 0.73 x 1.414 beside the middle, or 35 mm at round motors."""
    k = core(kind)
    if k == 'M57':  # not in the line of the holes M5: both threads would run into each other
        r, a = 28.2 * 0.73 * math.sqrt(2), math.radians(33)
        P = [(r * math.cos(a), r * math.sin(a))]
        P += [(-P[0][1], P[0][0]), (-P[0][0], -P[0][1]), (P[0][1], -P[0][0])]
        return [(round(x, 2), round(y, 2)) for x, y in P]
    p = {'M36': 13.9, 'M15': 6.4, 'M15L': 6.4}.get(k) or FRONT[k]['at']
    p = 24.75 if k == 'M60F' else p
    if k in (
        'M15',
        'M15L',
    ):  # the drive board lies above the two upper rods. They stand 0.27 beside the stator, and a person tightens them, not the cell
        return [(p, STRIP['rods']), (-p, STRIP['rods']), (-p, -p), (p, -p)]
    return [(p, p), (-p, p), (-p, -p), (p, -p)]


def claw(stack):
    """Length of the two screws M4 that hold a stator on the ring of the grinding table: a washer of 1, then 4 to 14 mm of thread."""
    return next(v for v in (20, 25, 35, 55, 60) if 4 <= v - stack - 1 <= 14)


def body_holes(kind):
    return [(x, y, CLEAR[3]) for x, y in body_places(kind)] if core(kind) in STEP else []


# ---------------------------------------------------------------- parts


class Motor:
    """The parts of one kind. A part: key, name, pieces, how (cell, make, buy), material or key of the shop list, text for the sheet, ops."""

    def __init__(s, kind):
        s.kind, s.parts, s.said = kind, [], {}
        s.strip = []  # the drive board of a finished motor, where it lies on the gear or beside the label head

    def add(s, key, name, n, how, what, text='', ops=(), **k):
        assert not any(p['key'] == key for p in s.parts), key
        s.parts.append(dict(key=key, name=name, n=n, how=how, what=what, text=text, ops=list(ops), **k))

    def __getitem__(s, key):
        return next(p for p in s.parts if p['key'] == key)


# the strip A15 of electronics/: y of the side with its parts in the actuator, floors below it, height of the two upper tie rods, its length, how far it stands out behind the rear cap
STRIP = dict(face=8.4, floor=6.7, over=6.9, seat=7.0, rods=5.2, long=75.5, out=4.0, half=7.0)


def board_ops(board, kind, place, only=None):
    """A drive board as blocks, from the file that its own program writes: electronics/<board>/shape.csv. place: x, y, z of the board -> x, y, z of the motor. only: 'front' for the piece that breaks off, 'back' for the other one."""
    R = [
        r
        for r in csv.DictReader(open(H.parent / f'electronics/{board}/shape.csv', encoding='utf-8'))
        if r['kind'] == kind
    ]
    cut = max((float(r['x1_mm']) for r in R if r['part'] == 'front board'), default=0.0)
    out = []
    for r in sorted(R, key=lambda r: 'board' not in r['part']):
        a, b = ([float(r[f'{c}{i}_mm']) for c in 'xyz'] for i in (0, 1))
        if only and (only == 'front') != (b[0] <= cut):
            continue
        out.append((1, ('box', *(round(v, 3) for u, w in zip(place(*a), place(*b)) for v in sorted((u, w))))))
    return out


def in_actuator(top):
    """Where the strip lies in the body of the A15 and of the gripper: its parts look down to the motor, its rear end stands 4 mm behind the rear cap."""
    z0 = top + STRIP['out'] - STRIP['long']
    return z0, lambda x, y, z: (STRIP['half'] - y, STRIP['face'] - z, z0 + x)


def pocket(z0, F, wide):
    """What the strip takes out of a body: a floor on which its front end lies, a deeper one below its parts, a little less deep over the bearing."""
    q, top = STRIP, 30.0
    box = lambda x0, x1, y, a, b: (-1, ('box', x0, x1, y, top, a, b))
    return [
        box(-wide, wide, q['face'], z0 - 0.2, F + 0.1),
        box(3.2, wide, q['floor'], z0 + 3.4, F + 0.1),
        box(-wide, -3.2, q['floor'], z0 + 3.4, F + 0.1),
        box(-3.3, 3.3, q['over'], max(43.4, z0 + 3.4), F + 0.1),
    ]


def low_cap(a, b):
    """The rear cap below the strip: it lies on both sides, its Hall sensors stand in the middle."""
    q = STRIP
    return [(1, ('box', -7.5, 7.5, -7.5, q['face'], a, b))], [
        (-1, ('box', -5.0, 5.0, q['seat'], 20.0, a - 0.1, b + 0.1))
    ]


def strip_cover(top, E, P):
    """The cover behind the rear cap. The strip closes it above, the cable leaves behind."""
    q = STRIP
    return [
        (1, ('box', -7.5, 7.5, -7.5, 10.5, top, top + E)), (-1, ('box', -6.5, 6.5, -6.5, 9.5, top, top + E - 1)), (-1, ('box', -7.6, 7.6, q['face'], 20.0, top - 0.1, top + q['out'] + 0.1)),
        (-1, cyl(2.0, top + E - 1.1, top + E + 0.1, 0.0, 3.0)), *[(-1, cyl(1.8, top, top + 1.6, *p)) for p in P],
    ]  # fmt: skip


cyl = lambda r, a, b, x=0.0, y=0.0: ('cyl', r, a, b, x, y)
ring = lambda i, o, a, b: ('ring', i, o, a, b)


def bearing(M, key, name, no, a):
    d, D, w = BEARING[no]
    M.add(key, name, 1, 'buy', no, ops=[(1, ring(d / 2, D / 2, a, a + w))])


def screws(M, key, name, size, long, places, seat, way=1, head=True, style='DIN 912', **k):
    """Screws along z. seat: where the head lies, way: +1 when the tip looks to higher z."""
    d, h = HEADS[size][0] - 0.8, HEADS[size][1]
    ops = []
    for x, y in places:
        a, b = sorted((seat, seat + way * long))
        ops.append((1, cyl(size / 2 - 0.02, a, b, x, y)))
        if head:
            a, b = sorted((seat, seat - way * h))
            ops.append((1, cyl(d / 2, a, b, x, y)))
    M.add(key, name, len(places), 'buy', f'{style} M{size:g}x{long:g}', ops=ops, screw=dict(size=size, long=long, seat=seat, way=way, at=list(places)), **k)  # fmt: skip


def tail(M, brake=False):
    """Loose wires with the other half of the plugs MOTOR and ENC of the board D4. A person crimps them. The encoder sends pairs: A and its opposite, B and its opposite."""
    M.add('leads', 'Loose wires, 300 mm: phases 4 x 0.5 mm2, encoder 6 x 0.14 mm2' + (', brake 2 x 0.5 mm2' if brake else ''), 1, 'buy', 'lead set' + (' with brake' if brake else ''))  # fmt: skip
    M.add('plugs', 'Plug housing, 8 ways, for the motor and for the encoder', 2, 'buy', '43020-0801')
    M.add('pins', 'Pin for the plug', (4 if core(M.kind) in STEP else 3) + 6 + 2 * brake, 'buy', '43031-0001')


def encoder(M, top, end, long, places, wide, corner):
    """Magnet, our board E1, holder and cover behind a cap or a brake. top: the face they stand on, end: end of the shaft, long: room up to the end of the motor."""
    up = end + (MAGNET if M.kind != 'M42P' else 1.5)
    chip = up + GAP
    under = chip + CHIP
    M.add('sensor_magnet', 'Magnet of the encoder', 1, 'buy', 'magnet 6x2.5' if M.kind != 'M42P' else 'magnet 6x1.5', ops=[(1, cyl(3, end, up))])  # fmt: skip
    hole = 10.3
    M.add(
        'encoder', 'Encoder board with the chip MT6835', 1, 'buy', 'MT6835 board',
        ops=[(1, ('box', -9, 9, -9, 9, under, under + (BOARD if M.kind != 'M42P' else 1.6))), (1, ('box', -2.2, 2.2, -2.5, 2.5, chip, under))],
    )  # fmt: skip
    M.add(
        'holder', 'Holder of the encoder board', 1, 'make', 'PETG, printed',
        f'The board is glued on its upper face, {under - top:g} above the cap. The chip stands over the middle of the shaft within 0.3 and {GAP:g} over the magnet. The board is 18 x 18, electronics/E1, and its wires leave on the side away from the magnet.',
        [(1, cyl(14, top, under)), (-1, ('box', -7.5, 7.5, -7.5, 7.5, top, under)), *[(-1, cyl(CLEAR[2] / 2, top, under, x, 0)) for x in (-hole, hole)], *[(-1, cyl(2.0, under - 1.2, under, x, 0)) for x in (-hole, hole)]],
        minutes=(10, 0.5), who='printer',
    )  # fmt: skip
    screws(M, 'holder_screws', 'Screws of the holder', 2, 8 if under - top > 2.6 else 5, [(-hole, 0), (hole, 0)], under, -1, head=False, style='DIN 965')  # fmt: skip
    roof = top + long
    wall = 1.4
    M.add(
        'cover', 'Cover of the encoder', 1, 'make', 'PETG, printed',
        'Black. The wires leave through the notch in the edge, a cable tie behind it takes the pull.' + ('' if places else ' No room for screws: it is glued on with silicone, so that it can come off again.'),
        [
            (1, ('poly', square(wide / 2 - 0.15, corner), top, roof)),
            (-1, ('poly', square(wide / 2 - 0.15 - wall, corner), top, roof - 1.3)),
            *[(1, cyl(2.5, top, roof, *p)) for p in places],
            *[(-1, cyl(CLEAR[2] / 2, top, roof, *p)) for p in places],
            *[(-1, cyl(2.0, roof - 1.2, roof, *p)) for p in places],
            (-1, ('box', -4, 4, -wide, -wide / 2 + 3, top, top + 3)),
            *[(-1, cyl(3.7, top, top + 1.2, *p)) for p in body_places(M.kind)],  # over the heads of the screws
        ],
        minutes=(14, 0.5), who='printer',
    )  # fmt: skip
    if places:
        size = next(v for v in (8, 10, 12, 16) if v >= long + 2.0)
        screws(M, 'cover_screws', 'Screws of the cover', 2, size, places, roof - 0.1, -1, head=False, style='DIN 965')
    return under


def step(kind):
    """A step motor with a magnet in its rotor: M42, M42B, M42P, M57, M57B."""
    M, k, brake = Motor(kind), core(kind), kind.endswith('B')
    m, q = MOTORS[k], FRONT[k]
    F, S, B = m['front'], stack(k), m['back']
    top = F + S + B
    a, d, head = q['wide'], m['shaft'], HEAD[k]
    low, high = (
        m['half'] - m['yoke'] + 0.6,
        m['rotor'] + m['gap'] + 0.5,
    )  # room of the winding heads: outside and inside
    lie = round(head + 0.6, 1)
    fb, rb = BEARING[q['fronts']], BEARING[q['rears']]
    pd, ph = q['pilot']
    places, at = body_places(k), [(x * q['at'], y * q['at']) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    same = abs(places[0][0] - q['at']) < 0.01
    washer = 'front' if k == 'M42P' else 'rear'
    stator, rotor = lamination(k)
    n = round(S * FILL / SHEET)
    M.add('stator', f'Stator stack of {n} sheets', 1, 'cell', 'M270-35A with bonding varnish, 0.35 mm', f'Pressed and bonded {S:g} high. Bore ground to Ø{2 * (m["rotor"] + m["gap"]):g} +0.010/0.', [(1, ('poly', stator['outside'], F, F + S)), (-1, ('poly', stator['inside'], F - 1, F + S + 1)), *[(-1, cyl(h[2] / 2, F - 1, F + S + 1, h[0], h[1])) for h in stator['holes']]])  # fmt: skip
    cups, z = [], F
    for _ in range(int(m['units'])):
        cups += [z, z + m['cap'] + m['apart']]
        z += 2 * m['cap'] + m['apart']
    M.add(
        'rotor', f"Rotor cup of {round(m['cap'] * FILL / SHEET)} sheets", len(cups), 'cell', 'M270-35A with bonding varnish, 0.35 mm',
        f"Pressed and bonded {m['cap']:g} high, {len(cups)} cups. Outside ground to Ø{2 * m['rotor']:g} 0/-0.010. The teeth of cup 2 stand over the gaps of cup 1" + (', cups 3 and 2 in line, 4 and 1 in line.' if len(cups) > 2 else '.'),
        [(1, ('poly', rotor['outside'], c, c + m['cap'])) for c in cups] + [(-1, cyl(d / 2, F - 1, F + S + 1))],
    )  # fmt: skip
    M.add('magnet', 'Ring magnet of the rotor', int(m['units']), 'buy', f"ring {2 * m['magnet_out']:g}x{2 * m['magnet_in']:g}x{m['apart']:g}", ops=[(1, ring(m['magnet_in'], m['magnet_out'], c + m['cap'], c + m['cap'] + m['apart'])) for c in cups[::2]])  # fmt: skip
    coil = (m['rotor'] + m['gap'] + m['deep'] + m['shoe'], m['half'] - m['yoke'])
    M.add('winding', f"Winding, 8 coils of {m['turns']:g} turns, wire {m['wire']:g} mm", 1, 'cell', f"enamelled copper wire {m['wire']:g} mm, class 155", 'Two phases of four coils. Insulation of the slots: epoxy powder 0.25.', [(1, ring(coil[0] + 0.2, coil[1] - 0.2, F - head, F)), (1, ring(coil[0] + 0.2, coil[1] - 0.2, F + S, F + S + head))])  # fmt: skip
    # front cap
    z1 = F - q['free'][0]
    z0 = z1 - fb[2]
    low_seat = z0 - (WAVE[fb[1]] if washer == 'front' else 0)
    land = fb[1] - 4.8 if fb[1] < 20 else fb[1] - 6
    tap = CORE[q['thread']] / 2
    fit = 'H7' if washer == 'front' else 'N7'
    M.add(
        'front_cap', 'Front cap', 1, 'make', ALU,
        f"Seat of the bearing {q['fronts']} Ø{fb[1]} {fit}" + (', the wave washer lies on its floor' if washer == 'front' else ', the ring is pressed in')
        + f". Pilot Ø{pd:g} 0/-0.05, true to the seat within 0.05. Seat square to the face of the stack within 0.02. Four threads M{q['thread']} for the machine at {2 * q['at']:g} square"
        + (f', the screws M3 of the motor end in the same threads {F - body_tip(k):.1f} deep from behind: a screw of the machine may enter {body_tip(k) - 0.2:.1f} at most.' if same else ', and four threads M3 for the motor itself.'),
        [
            (1, ('poly', square(a / 2, q['corner']), 0, F)), (1, cyl(pd / 2, -ph, 0)),
            (-1, cyl(low, F - 0.5, F)), (-1, ring(high, low, F - lie, F)),
            (-1, cyl(fb[1] / 2, low_seat, F)), (-1, cyl(land / 2, -ph, low_seat)),
            *[(-1, cyl(tap, 0, F, *p)) for p in at], *([] if same else [(-1, cyl(CORE[3] / 2, 0, F, *p)) for p in places]),
        ],
        minutes=(11, 1.5), who='mill cell', stock=(f'{ALU} flat {flat(a)}x10', a + 3),
    )  # fmt: skip
    bearing(M, 'front_bearing', 'Ball bearing, front', q['fronts'], z0)
    # rear cap
    y0 = F + S + q['free'][1]
    y1 = y0 + rb[2]
    y2 = y1 + (WAVE[rb[1]] if washer == 'rear' else 0)
    land = rb[1] - 4.8 if rb[1] > 11 else 8.4
    long, seat = body_screw(k)
    end = {'M42': top - 0.5, 'M57': top - 0.8, 'M42P': y1 + 0.1}[k]
    corner = [(17.0, 0.0), (-17.0, 0.0)] if same else [(23.5, 23.5), (-23.5, -23.5)]
    fit = 'H7' if washer == 'rear' else 'N7'
    deep = min(3.2, B - lie - 0.1) if same else 5.0
    threads = [((x, 0.0), 4.4 if k != 'M42P' else 3.2) for x in (-10.3, 10.3)] + (
        [] if brake or k == 'M42P' else [(p, deep) for p in corner]
    )
    cap = [
        (1, ('poly', square(a / 2, q['corner']), F + S, top)),
        (-1, cyl(low, F + S, F + S + 0.4)), (-1, ring(high, low, F + S, F + S + lie)),
        (-1, cyl(rb[1] / 2, F + S, y2)), (-1, cyl(land / 2, y2, top)),
        *[(-1, cyl(CLEAR[3] / 2, F + S, top, *p)) for p in places], *[(-1, cyl(HEADS[3][0] / 2, seat, top, *p)) for p in places],
        (-1, ('box', -3, 3, -a, -low + 2, F + S, F + S + 2)),
    ]  # fmt: skip
    kb = brake_sizes(kind) if brake else None
    if brake and not kb['own']:
        cap += [(-1, cyl(CORE[kb['M']] / 2, top - kb['bite'], top, *p)) for p in kb['at']]
    elif brake:
        cap += [(-1, cyl(CORE[3] / 2, top - 5.5, top, *p)) for p in kb['corners']]
    else:
        cap += [(-1, cyl(CORE[2] / 2, top - h, top, *p)) for p, h in threads]
    M.add(
        'rear_cap', 'Rear cap', 1, 'make', ALU,
        f"Seat of the bearing {q['rears']} Ø{rb[1]} {fit}" + (', the ring slides, the wave washer lies on the floor of the seat' if washer == 'rear' else ', the ring is pressed in')
        + '. Seat square to the face of the stack within 0.02. The phases leave through the notch in the edge.'
        + (f" Threads M{kb['M']:g} for the brake." if brake else ' Threads M2 for the holder and the cover of the encoder.'),
        cap, minutes=(10, 1.5), who='mill cell', stock=(f'{ALU} flat {flat(a)}x10', a + 3),
    )  # fmt: skip
    bearing(M, 'rear_bearing', 'Ball bearing, rear', q['rears'], y0)
    D = fb[1] if washer == 'front' else rb[1]
    w0 = low_seat if washer == 'front' else y1
    M.add('wave_washer', 'Wave washer', 1, 'buy', f'wave washer {D}', ops=[(1, ring(D / 2 - 2.0, D / 2 - 0.2, w0, w0 + WAVE[D]))])  # fmt: skip
    screws(M, 'body_screws', 'Screws through the motor', 3, long, places, seat, -1, torque=0.8)
    face = top + (kb['long'] if brake else 0)
    stop = end + (kb['long'] if brake else 0)
    M.add(
        'shaft', 'Shaft', 1, 'make', SUS,
        f"Ø{d:g} h6 over its whole length, run-out 0.01, Ra 0.8: turned 0.2 over, then ground on the lathe cell, or cut from bought ground bar h6. Not magnetic: test it with a magnet, a shaft of hard steel would lead the flux of the ring magnets past the teeth. Chamfer 0.3 at both ends, no flat: couplings and pulleys clamp it. {q['shaft']:g} stand out of the front face.",
        [(1, cyl(d / 2, -q['shaft'], stop))], minutes=(6, 0.5), who='lathe cell', stock=(f'1.4305 round {bar(d)}', q['shaft'] + stop + 4),
    )  # fmt: skip
    if brake:
        add_brake(M, kb, top, a, q['corner'], d)
        corner = [(kb['cover'], kb['cover']), (-kb['cover'], -kb['cover'])]
    E = m['encoder'] + (2.4 if k == 'M42P' else 0)
    encoder(M, face, stop, E, corner if k != 'M42P' else [], a, q['corner'])
    tail(M, brake)
    M.said = dict(front=F, stack=S, rear=B, brake=kb['long'] if brake else 0, encoder=E, long=face + E, table=F + S + B + m['encoder'] + (kb['long'] if brake else 0), sheets=n)  # fmt: skip
    return M


def flat(a):
    return next(v for v in (20, 25, 40, 45, 60, 65) if v >= a)


def bar(d):
    return next(v for v in (3, 4, 5, 6, 8, 10, 12, 15, 16, 20, 30, 45, 60) if v >= d + 0.9)


def body_screw(k):
    """Length and seat of the screws that hold the motor together. The tip stays in the front cap and leaves room for the screws of the machine."""
    m, q = MOTORS[k], FRONT[k]
    F = q.get('front', m['front'])
    top = F + stack(k) + m['back']
    M = {'M60': 4, 'M60F': 4, 'M20': 2, 'M36': 2.5}.get(k, 3)
    want = {'M42': 4.7, 'M42P': 3.2, 'M57': 2.5, 'M60': 5.5, 'M60F': 6.0, 'M36': 3.5, 'M20': 2.2}[k]
    for long in (12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70):
        seat = want + long
        if top - 0.5 >= seat >= top - HEADS[M][1] - 2.0:
            return long, seat
    raise ValueError(f'no screw for {k}')


def body_tip(k):
    long, seat = body_screw(k)
    return seat - long


# ---------------------------------------------------------------- the brake


def brake_sizes(kind):
    """Spring brake behind the motor. Sizes in mm from its front face. All of it is calculated, nobody has built one."""
    small = kind == 'M42B'
    k = dict(long=30.0, need=0.45, half=21.0, hole=3.5, inner=8.5, coil=14.8, r=18.2, M=2.5, bite=3.0, sleeve=2.5, disc=15.2, lining=9.0, plate=2.0, lined=3.0, armature=3.5, deep=14.0, wire=0.15, coat=0.173, springs=6, spring_r=17.9, hub=8.0, cover=13.4) if small else dict(long=36.0, need=2.2, half=28.0, hole=5.0, inner=12.0, coil=20.5, r=24.6, M=3, bite=5.5, sleeve=3.0, disc=21.2, lining=12.0, plate=4.0, lined=3.5, armature=5.0, deep=16.0, wire=0.20, coat=0.226, springs=6, spring_r=24.3, hub=12.0, cover=17.0)  # fmt: skip
    if kind == 'M60B':
        k.update(long=38.0, need=1.6, hole=6.6, lining=13.0, hub=15.0, plate=2.5)
    k['gap'] = 0.25
    # behind an M57 the winding heads leave no room for threads in the cap: the plate has them, and is screwed on at its corners
    k['own'] = kind == 'M57B'
    k['tip'] = 0.3 if k['own'] else 0.3 - k['bite']  # end of the long screws, from the face of the cap
    k['screw'] = max(v for v in (20, 25, 30, 35, 40) if k['tip'] + v <= k['long'] - HEADS[k['M']][1] - 0.1)
    k['corners'] = [(23.57, 23.57), (-23.57, 23.57), (-23.57, -23.57), (23.57, -23.57)]
    k['at'] = [(k['r'], 0.0), (0.0, k['r']), (-k['r'], 0.0), (0.0, -k['r'])]
    k['body'] = k['long'] - k['plate'] - k['lined'] - k['armature'] - k['gap']
    mu = 0.35  # lining on steel, dry: assumption
    ro, ri = k['disc'], k['lining']
    arm = 2 / 3 * (ro**3 - ri**3) / (ro**2 - ri**2) / 1000
    k['push'] = 1.10 * k['need'] / (2 * mu * arm)  # N of all springs together, with 10 % in hand
    k['each'] = math.ceil(k['push'] / k['springs'])
    k['push'] = k['each'] * k['springs']
    k['holds'] = 2 * mu * arm * k['push']
    wide, deep = k['coil'] - k['inner'] - 1.0, k['deep'] - 1.0
    k['turns'] = int(wide * deep * 0.70 / k['coat'] ** 2 / 10) * 10
    mean = math.pi * (k['coil'] + k['inner']) / 1000
    k['ohm'] = 1.75e-8 * k['turns'] * mean / (math.pi / 4 * k['wire'] ** 2 * 1e-6)
    k['grams'] = k['turns'] * mean * math.pi / 4 * (k['wire'] / 10) ** 2 * 100 * 8.96
    one, two = math.pi * (k['inner'] ** 2 - k['hole'] ** 2), math.pi * (k['half'] ** 2 - k['coil'] ** 2)
    two -= k['springs'] * math.pi * 2.3**2 + 4 * math.pi * 3.0**2
    k['pull'] = {}
    for gap in (0.25, 0.35):
        for hot in (1.0, 1.35):  # the wire at 20 degrees and at 110
            amps = 24 / k['ohm'] / hot
            flux = min(4e-7 * math.pi * k['turns'] * amps / (gap * 1e-3 * (1e6 / one + 1e6 / two)), 1.4 * one * 1e-6)
            k['pull'][gap, hot] = flux**2 / (2 * 4e-7 * math.pi) * (1e6 / one + 1e6 / two)
    k['amps'], k['watts'] = 24 / k['ohm'], 24**2 / k['ohm']
    return k


def add_brake(M, k, top, wide, corner, d):
    """Counter plate, disc with linings, armature, magnet body with its coil. The disc turns with the shaft, the springs press the armature on it."""
    z = top
    P, D, A = z + k['plate'], z + k['plate'] + k['lined'], z + k['plate'] + k['lined'] + k['armature']
    body, back = A + k['gap'], top + k['long']
    pass_, sleeve = CLEAR[k['M']] / 2, k['sleeve']
    heads = [(-1, cyl(3.6, z, P, *p)) for p in body_places(M.kind)]
    own = [(-1, cyl(pass_, z, P, *p)) for p in k['at']]
    if k['own']:
        own = [(-1, cyl(CORE[3] / 2, z, P, *p)) for p in k['at']] + [(-1, cyl(CLEAR[3] / 2, z, P, *p)) for p in k['corners']] + [(-1, cyl(3.1, P - 2.2, P, *p)) for p in k['corners']]  # fmt: skip
        screws(
            M,
            'plate_screws',
            'Screws of the counter plate',
            3,
            8,
            k['corners'],
            P - 0.4,
            -1,
            head=False,
            style='DIN 965',
        )
    M.add('counter_plate', 'Counter plate of the brake', 1, 'make', 'steel S235, plate', f"The lining runs on its rear face: flat within 0.03, Ra 1.6. The disc moves freely behind it. Oil is only for the store: wipe the face dry with alcohol before the brake goes together. Four pockets clear the heads of the screws of the motor.", [(1, ('poly', square(wide / 2, corner), z, P)), (-1, cyl(d / 2 + 1.7, z, P)), *heads, *own], minutes=(5, 1), who='mill cell', stock=(f"S235 flat {flat(wide)}x{3 if k['plate'] < 3 else 5}", wide + 3))  # fmt: skip
    h = k['hub'] / 2
    M.add('hub', 'Hub of the brake', 1, 'make', 'steel C45, square bar', f"Bore Ø{d:g} H7, glued on the shaft with retaining compound 638. The disc slides on the square {k['hub']:g} 0/-0.05: 0.1 of play, the motor can turn by {math.degrees(0.1 / k['hub'] * 1.4):.1f} degrees against the closed brake.", [(1, ('box', -h, h, -h, h, P + 0.1, D + 1.0)), (-1, cyl(d / 2, P - 1, D + 2))], minutes=(3, 0.5), who='lathe cell', stock=(f"C45 square {k['hub']:g}", k['lined'] + 1.5 + 3), steps=[f"Square bar {k['hub']:g} in a square collet or the four-jaw chuck, true within 0.02", f'Face it, centre, drill, ream line 1: Ø{d:g} H7', 'Cut it off, face the other end, break the edges'])  # fmt: skip
    g = h + 0.05
    M.add('disc', 'Disc of the brake', 1, 'make', 'steel S235, 1 mm, with linings on both sides', f"Lining Ø{2 * k['disc']:g} / Ø{2 * k['lining']:g}, {(k['lined'] - 1) / 2:g} thick, glued with DP420 and pressed flat for 24 hours. Together {k['lined']:g} within 0.05. The disc moves freely on the square of the hub. No oil on the linings.", [(1, cyl(k['disc'], P, D)), (-1, ('box', -g, g, -g, g, P, D)), (-1, cyl(k['lining'], P, P + (k['lined'] - 1) / 2)), (-1, cyl(k['lining'], D - (k['lined'] - 1) / 2, D))], minutes=(3, 3), who='mill cell', stock=('S235 sheet 1 mm', 2 * k['disc'] + 3), work='Work', steps=[f"Mill the disc of 1 mm sheet, Ø{2 * k['disc']:g}, with the square hole {2 * g:g}, corners R0.5 at most", f"Cut two rings of the friction sheet, Ø{2 * k['disc']:g} / Ø{2 * k['lining']:g}", 'Roughen, degrease and glue both rings on, press them flat between two plates for 24 hours', f"Face both linings on a mandrel until the disc is {k['lined']:g} thick within 0.05"])  # fmt: skip
    M.add('lining', 'Lining, ring', 2, 'buy', f"lining {(k['lined'] - 1) / 2:g} mm")
    M.add('sleeve', 'Spacer sleeve', 4, 'make', 'steel C45, turned', f"All four of one motor the same length within 0.01: they set the gap of {k['gap']:g}. The armature slides on them.", [(1, op) for p in k['at'] for op in [cyl(sleeve, P, body, *p)]] + [(-1, cyl(pass_, P, body, *p)) for p in k['at']], minutes=(6, 0.5), who='lathe cell', stock=(f'C45 round {2 * sleeve:g}', 4 * (body - P + 3)))  # fmt: skip
    M.add('armature', 'Armature of the brake', 1, 'make', 'steel S235, turned', 'Both faces ground or turned flat within 0.02, side of the disc Ra 1.6. It must slide on the four sleeves by its own weight. Oil is only for the store: wipe it dry with alcohol before the brake goes together.', [(1, cyl(k['half'], D, A)), (-1, cyl(h + 3.5, D, A)), *[(-1, cyl(sleeve + 0.15, D, A, *p)) for p in k['at']]], minutes=(5, 1), who='lathe cell', stock=(f"S235 round {bar(2 * k['half'])}", k['armature'] + 4))  # fmt: skip
    a45 = [polar(k['spring_r'], math.radians(v)) for v in ((30, 60, 150, 210, 240, 330) if k['springs'] == 6 else ())]
    a45 = [(round(x, 2), round(y, 2)) for x, y in a45]
    M.said_brake = k
    seat = top + k['tip'] + k['screw']
    hole = 10.3
    M.add('magnet_body', 'Magnet body of the brake', 1, 'make', 'steel 11SMn30, turned', f"Pocket of the coil Ø{2 * k['inner']:g} to Ø{2 * k['coil']:g}, {k['deep']:g} deep. Pole faces in one plane within 0.02. Six holes Ø4.6 for the springs, 8 deep.", [(1, cyl(k['half'], body, back)), (-1, cyl(k['hole'], body, back)), (-1, ring(k['inner'], k['coil'], body, body + k['deep'])), *[(-1, cyl(2.3, body, body + 8, *p)) for p in a45], *[(-1, cyl(pass_, body, back, *p)) for p in k['at']], *[(-1, cyl(HEADS[k['M']][0] / 2, seat, back, *p)) for p in k['at']], *[(-1, cyl(CORE[2] / 2, back - 4.4, back, *p)) for p in ((-hole, 0.0), (hole, 0.0), (k['cover'], k['cover']), (-k['cover'], -k['cover']))]], minutes=(14, 1.5), who='lathe cell', stock=(f"11SMn30 round {bar(2 * k['half'])}", back - body + 4))  # fmt: skip
    M.add('coil', f"Coil of the brake, {k['turns']} turns, wire {k['wire']:g} mm", 1, 'make', f"enamelled copper wire {k['wire']:g} mm, class 155", f"{k['ohm']:.0f} ohm at 20 degrees within 8 %, {k['amps']:.2f} A at 24 V. Wound on a mandrel Ø{2 * k['inner'] + 0.8:g}, {k['deep'] - 1:g} wide, wrapped in polyimide tape, cast into the body with epoxy.", [(1, ring(k['inner'] + 0.3, k['coil'] - 0.3, body + 0.5, body + k['deep'] - 0.3))], minutes=(0, 6), who='by hand', wire=(k['wire'], k['grams']), work='Winding', steps=[f"Mandrel Ø{2 * k['inner'] + 0.8:g}, {k['deep'] - 1:g} between its cheeks, with release film", f"Wind {k['turns']} turns of {k['wire']:g} mm, layer on layer, with 1 N of pull at most. Lead wires 0.14 mm2, soldered and taped", 'Wrap it in polyimide tape, measure the resistance', 'Set it into the magnet body, cast it in with epoxy that stands 130 °C, 0.3 below the pole faces', '500 V to the body for a minute'])  # fmt: skip
    M.add('springs', f"Compression spring, {k['each']} N each", 6, 'buy', 'spring 0.5x4x12' if k['each'] < 15 else 'spring 0.7x4x12', ops=[(1, cyl(2.0, A, body + 8, *p)) for p in a45])  # fmt: skip
    screws(M, 'brake_screws', 'Screws of the brake', k['M'], k['screw'], k['at'], seat, -1, torque=0.4 if k['M'] < 3 else 0.8)  # fmt: skip


# ---------------------------------------------------------------- motors with magnets on the rotor


def blocks(kind, a, b):
    """The magnets of a round motor, one polygon for each, from a to b."""
    m = motor(kind)
    n = int(m['poles'] * m['split'])
    hub, w = m['flat'] - m['magnet'], m['block'] / 2
    out = []
    for i in range(n):
        c, s = math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)
        P = [(hub, -w), (m['flat'], -w), (m['flat'], w), (hub, w)]
        out.append((1, ('poly', [(x * c - y * s, x * s + y * c) for x, y in P], a, b)))
    return out


def round_core(M, kind, F):
    """Stator, rotor core, magnets and winding of a motor with three phases."""
    m, k = motor(kind), core(kind)
    S = m['stack']
    n = round(S * FILL / SHEET)
    stator, rotor = lamination(k)
    M.add('stator', f'Stator stack of {n} sheets', 1, 'cell', 'M270-35A with bonding varnish, 0.35 mm', f"Pressed and bonded {S:g} high. Bore ground to Ø{2 * m['bore']:g} +0.015/0.", [(1, ('poly', stator['outside'], F, F + S)), (-1, ('poly', stator['inside'], F - 1, F + S + 1))])  # fmt: skip
    M.add('rotor', f'Rotor core of {n} sheets', 1, 'cell', 'M270-35A with bonding varnish, 0.35 mm', f"Pressed and bonded {S:g} high, {int(m['poles'] * m['split'])} flats for the magnets.", [(1, ('poly', rotor['outside'], F, F + S)), (-1, cyl(m['shaft'] / 2, F - 1, F + S + 1))])  # fmt: skip
    long = {'M15': 6.35, 'M15L': 6.35, 'M60': 22.5, 'M60F': 22.5, 'M60S': 22.5}.get(k, S)
    across = 3.175 if k.startswith('M15') else m['block']
    rows, sides = max(1, int(S / long + 0.02)), int(m['poles'] * m['split'])
    what = 'block 6.35x3.18x1.59' if k.startswith('M15') else f"block {long:g}x{m['block']:g}x{m['magnet']:g}"
    a = F + (S - rows * long) / 2
    M.add('magnet', f'Block magnet, {rows} in a row on each of {sides} flats', rows * sides, 'buy', what, ops=blocks(kind, a, a + rows * long), across=across)  # fmt: skip
    lip, low, head = m['bore'] + m['tip'], m['half'] - m['yoke'], HEAD[k]
    M.add('winding', f"Winding, {int(m['slots'])} coils of {m['turns']:g} turns, wire {m['wire']:g} mm", 1, 'cell', f"enamelled copper wire {m['wire']:g} mm, class 155", 'Three phases in star. Insulation of the slots: epoxy powder 0.25.', [(1, ring(lip + 0.2, low - 0.2, F - head, F)), (1, ring(lip + 0.2, low - 0.2, F + S, F + S + head))])  # fmt: skip
    return S, n


RING20 = (
    10.0,
    5.0,
    4.0,
    4.3,
)  # the magnet behind the M20: outside, inside, long, and where it ends behind the rear cap


def servo(kind):
    """M60, M60B, M60F, M36 and M20: a round stack between two square caps, held by four screws outside the stack."""
    M, k, brake = Motor(kind), core(kind), kind.endswith('B')
    m, q = MOTORS[k], FRONT[k]
    F = q.get('front', m['front'])
    S, n = round_core(M, kind, F)
    B, a, head = m['back'], q['wide'], HEAD[k]
    top = F + S + B
    low, high = m['half'] - m['yoke'] + 0.6, m['bore'] + m['tip'] - 0.5
    lie = round(head + (0.6 if k != 'M20' else 0.4), 1)
    fb, rb = BEARING[q['fronts']], BEARING[q['rears']]
    pd, ph = q['pilot'] or (0, 0)
    ways = ((1, 0), (0, 1), (-1, 0), (0, -1)) if q.get('axes') else ((1, 1), (-1, 1), (-1, -1), (1, -1))
    at, places = [(x * q['at'], y * q['at']) for x, y in ways], body_places(k)
    same = abs(places[0][0] - at[0][0]) + abs(places[0][1] - at[0][1]) < 0.01
    size = {'M60': 4, 'M60F': 4, 'M20': 2, 'M36': 2.5}[k]
    long, seat = body_screw(k)
    d = m['shaft']
    # shaft: with a collar of 15 at the big ones, plain at the small ones
    big = d > 10
    z1 = F - q['free'][0]
    z0 = z1 - fb[2]
    land = fb[1] - 5 if fb[1] > 11 else {11: 8.4, 9: 7.2, 8: 6.8}[fb[1]]
    tap = CORE[q['thread']] / 2
    deep = {'M60': 5.0, 'M60F': 6.5, 'M36': F - lie - 0.4, 'M20': F}[k]
    holes = [(-1, cyl(tap, 0, deep, *p)) for p in at]
    if not same or size != q['thread']:
        holes += [(-1, cyl(CORE[size] / 2, F - (F - deep) if same else 1.0, F, *p)) for p in places]
    # a small pilot leaves room for the shaft only: the floor of the seat is cut free around the inner ring
    neck = (
        [(-1, cyl(land / 2, -ph, z0))]
        if not pd or land < pd - 3
        else [(-1, cyl(land / 2, z0 - 0.8, z0)), (-1, cyl(d / 2 + 1.5, -ph, z0))]
    )
    M.add(
        'front_cap', 'Front cap', 1, 'make', ALU,
        f"Seat of the bearing {q['fronts']} Ø{fb[1]} N7, the ring is pressed in." + (f' Pilot Ø{pd:g} h7, true to the seat within 0.05.' if pd else '') + f" Seat square to the face of the stack within 0.02. Four threads M{q['thread']} for the machine, {deep:.1f} deep. Four threads M{size:g} for the motor itself from behind.",
        [(1, ('poly', square(a / 2, q['corner']), 0, F)), *([(1, cyl(pd / 2, -ph, 0))] if pd else []), (-1, cyl(low, F - 0.3, F)), (-1, ring(high, low, F - lie, F)), (-1, cyl(fb[1] / 2, z0, F)), *neck, *holes],
        minutes=(13, 1.5), who='mill cell', stock=(f"{ALU} flat {flat(a)}x{next(v for v in (10, 12, 15, 20) if v >= F + ph + 0.8)}", a + 3),
    )  # fmt: skip
    bearing(M, 'front_bearing', 'Ball bearing, front', q['fronts'], z0)
    y0 = F + S + q['free'][1]
    y1 = y0 + rb[2]
    y2 = y1 + WAVE[rb[1]]
    land = rb[1] - 5 if rb[1] > 11 else {9: 7.2, 8: 6.8}[rb[1]]
    kb = brake_sizes(kind) if brake else None
    beside = 26.0 if k == 'M60F' else 23.0  # over the pocket of the winding heads, or outside of it
    back = [(beside, 0.0), (-beside, 0.0)] if big else []
    # the encoder needs a cover from M36 up; M20 has no encoder
    cap = [
        (1, ('poly', square(a / 2, q['corner']), F + S, top)), (-1, cyl(low, F + S, F + S + 0.3)), (-1, ring(high, low, F + S, F + S + lie)),
        (-1, cyl(rb[1] / 2, F + S, y2)), (-1, cyl(land / 2, y2, top)),
        *[(-1, cyl(CLEAR[size] / 2, F + S, top, *p)) for p in places], *[(-1, cyl(HEADS[size][0] / 2, seat, top, *p)) for p in places],
        (-1, ('box', -2, 2, -a, -low + 1.5, F + S, F + S + 1.5)),
    ]  # fmt: skip
    if brake:
        cap += [(-1, cyl(CORE[kb['M']] / 2, top - kb['bite'], top, *p)) for p in kb['at']]
    elif big:
        cap += [(-1, cyl(CORE[2] / 2, top - 3.0, top, x, 0)) for x in (-14.3, 14.3)]
        cap += [(-1, cyl(CORE[2] / 2, top - 5.0, top, *p)) for p in back]
    M.add('rear_cap', 'Rear cap', 1, 'make', ALU, f"Seat of the bearing {q['rears']} Ø{rb[1]} H7, the ring slides, the wave washer lies on the floor of the seat. Seat square to the face of the stack within 0.02. The phases leave through the notch in the edge.", cap, minutes=(11, 1.5), who='mill cell', stock=(f'{ALU} flat {flat(a)}x{12 if B > 9 else 10}', a + 3))  # fmt: skip
    bearing(M, 'rear_bearing', 'Ball bearing, rear', q['rears'], y0)
    M.add('wave_washer', 'Wave washer', 1, 'buy', f'wave washer {rb[1]}', ops=[(1, ring(rb[1] / 2 - 1.4, rb[1] / 2 - 0.1, y1, y1 + WAVE[rb[1]]))])  # fmt: skip
    screws(M, 'body_screws', 'Screws beside the stack', size, long, places, seat, -1, torque={2: 0.25, 2.5: 0.4, 4: 1.5}[size])  # fmt: skip
    extra = kb['long'] if brake else 0
    end = top - 0.8 + extra
    if big:
        ops = [(1, cyl(7, -q['shaft'], z0)), (1, cyl(7.5, z0, F - 0.2)), (1, cyl(7, F - 0.2, F + S + 0.2)), (1, cyl(6, F + S + 0.2, end))]  # fmt: skip
        mat = 'steel C45, turned and ground' if k == 'M60F' else '1.4305, turned and ground'
        text = 'Ø14 h6 at the front and in the rotor, Ø15 m6 for the front bearing, Ø12 h6 for the rear one. The rotor comes from behind up to the collar.'
        stock = (f"{'C45' if k == 'M60F' else '1.4305'} round 16", q['shaft'] + end + 4)
    elif k == 'M20':
        end = top + (
            m['encoder'] + 3.4 if kind == 'M20A' else RING20[3]
        )  # a ring magnet for the Hall sensors sits on it
        ops, mat = [(1, cyl(2.5, -q['shaft'], end)), (-1, cyl(1.3, -q['shaft'], end))], '1.4305, turned'
        text, stock = 'Hollow, Ø5 h6 outside, Ø2.6 inside: air goes through it. Run-out 0.01.', (
            '1.4305 round 6',
            q['shaft'] + end + 4,
        )
    else:
        ops, mat = [(1, cyl(d / 2, -q['shaft'], end))], SUS
        text, stock = f'Ø{d:g} h6 over its whole length, run-out 0.01. Ground, or cut from ground bar h6. Not magnetic. Chamfer 0.3 at both ends.', (f'1.4305 round {bar(d)}', q['shaft'] + end + 4)  # fmt: skip
    M.add('shaft', 'Shaft', 1, 'make', mat, text, ops, minutes=(9 if big or k == 'M20' else 6, 0.5), who='lathe cell', stock=stock)  # fmt: skip
    if brake:
        add_brake(M, kb, top, a, q['corner'], 12.0)
    if big:
        servo_encoder(
            M,
            top + extra,
            end,
            m['encoder'],
            back if not brake else [(kb['cover'], kb['cover']), (-kb['cover'], -kb['cover'])],
            a,
            q['corner'],
            14.3 if not brake else 10.3,
        )
        tail(M, brake)
    else:
        if (
            k == 'M36'
        ):  # the board stands over the end of the shaft, with its parts on the far side: 1.2 from the middle of the magnet to its lower face
            up = end + 0.75 + 1.2
            M.add(
                'sensor_magnet',
                'Magnet of the angle sensor',
                1,
                'buy',
                'magnet 6x1.5',
                ops=[(1, cyl(3.0, end, end + 1.5))],
            )
            M.add('seat', 'Frame below the drive board', 1, 'make', 'PETG, printed', f'{up - top:.2f} high: it keeps the board {up - end - 1.5:.2f} over the magnet. Glued to cap and board with silicone. The six round pads below the board stay free.', [(1, ('box', -17, 17, -13, 13, top, up)), (-1, ('box', -14.5, 14.5, -10.5, 10.5, top, up)), (-1, ('box', -3, 3, -13.1, -10, top, up)), *[(-1, cyl(2.8, top, up, *p)) for p in places]], minutes=(8, 0.5), who='printer')  # fmt: skip
            ops = board_ops('M36', 'M36', lambda x, y, z: (x - 17.0, y - 13.0, up + 2.0 + z))
            M.add('board', 'Drive board with three phases, 24 V', 1, 'buy', 'board M36', ops=ops)
            behind = max(o[6] for _, o in ops) - top
        else:
            a, b = top + RING20[3] - RING20[2], top + RING20[3]
            M.add('sensor_magnet', 'Ring magnet of the angle sensor', 1, 'buy', 'ring 10x5x4', ops=[(1, ring(RING20[1] / 2, RING20[0] / 2, a, b))])  # fmt: skip
            M.add('board', 'Drive board, two pieces of the strip A15: it lies on the gear or on the label head, see there', 1, 'buy', 'board M20')  # fmt: skip
            behind = m['encoder']
        M.add('leads', 'Loose wires, 300 mm', 1, 'buy', 'lead set')
    M.said = dict(front=F, stack=S, rear=B, brake=extra, encoder=m['encoder'], long=round(top + extra + (m['encoder'] if big else behind), 2), table=m['front'] + S + B + extra + m['encoder'], sheets=n)  # fmt: skip
    return M


def servo_encoder(M, top, end, long, places, wide, corner, hole):
    """As encoder(), for the caps of 60 mm. The holder is wider because the rear bearing leaves no room for its screws at 10.3."""
    encoder(M, top, end, long, places, wide, corner)
    if hole != 10.3:
        p = M['holder']
        r = hole + 3.5
        p['ops'] = [(1, cyl(r, *p['ops'][0][1][2:4])) if i == 0 else (g, (*o[:4], math.copysign(hole, o[4]), 0.0)) if o[0] == 'cyl' else (g, o) for i, (g, o) in enumerate(p['ops'])]  # fmt: skip
        s = M['holder_screws']
        s['ops'] = [(g, (*o[:4], math.copysign(hole, o[4]), 0.0)) for g, o in s['ops']]
        s['screw']['at'] = [(-hole, 0.0), (hole, 0.0)]


def spindle(kind='M60S'):
    """The inside of a spindle: stack with its winding, cast in epoxy, and a rotor. Shaft, bearings and housing are parts of the spindle, not of the motor."""
    M = Motor(kind)
    m = MOTORS[kind]
    head = HEAD[kind]
    F = 10.0
    S, n = round_core(M, kind, F)
    p = M['rotor']
    M.add('band', 'Band round the rotor', 1, 'make', 'glass fibre with epoxy', f"{m['band']:g} thick, wound wet with 20 N of pull over the magnets, cured, then balanced with the shaft of the spindle. Outside at most Ø{2 * (m['flat'] ** 2 + (m['block'] / 2) ** 2) ** 0.5 + 2 * m['band']:.1f}.", [(1, ring(math.hypot(m['flat'], m['block'] / 2), math.hypot(m['flat'], m['block'] / 2) + m['band'], F, F + S))], minutes=(0, 15), who='by hand', work='Winding', steps=['Degrease the magnets, warm the rotor to 40 °C on a stub Ø14 with release film', 'Wet the glass roving with epoxy, wind it with 20 N of pull, layer beside layer, from end to end and back', 'Wipe off what drips, let it cure while it turns, then as the data sheet says', f'Measure the outside at three places. The bore of the stator is Ø{2 * m["bore"]:g}'])  # fmt: skip
    lip = m['bore'] + m['tip']
    M.add('casting', 'Casting of the winding heads', 1, 'make', 'epoxy, filled', f'Cast in a printed mould with a PTFE plug Ø{2 * m["bore"]:g} in the bore and a collar Ø32 on each side, 10 high at both ends. One ring at each end. Cured as its data sheet says.', [(1, ring(16.0, 28.5, 0, F)), (1, ring(16.0, 28.5, F + S, F + S + 10)), (-1, ring(lip + 0.2, m['half'] - m['yoke'] - 0.2, F - head, F)), (-1, ring(lip + 0.2, m['half'] - m['yoke'] - 0.2, F + S, F + S + head))], minutes=(0, 20), who='by hand', work='Casting', steps=['Print the mould in PETG, wax it', 'Warm the wound stack to 50 °C, set the plug and both halves of the mould', 'Stir the epoxy slowly, pour it from one side, let the bubbles rise for 10 minutes', 'Cure it as its data sheet says, then pull the plug', '500 V from the winding to the stack for a minute'])  # fmt: skip
    M.said = dict(front=F, stack=S, rear=10.0, brake=0, encoder=0, long=S + 20, table=S + 20, sheets=n)
    return M


# ---------------------------------------------------------------- the small actuator


def actuator(kind):
    """A15 and A15L: the motor M15 on a screw M2 x 0.4 (finer than the M3 x 0.5 of the gripper, because friction takes most of the torque and grows with the diameter), in the 15 x 18 mm of the bought actuator. The rod looks to -z, 0 is the front face of its body."""
    M = Motor(kind)
    m = motor(kind)
    stroke = 30.0 if kind == 'A15' else 10.0
    nose = 46.0  # body in front of the motor
    F = nose + m['front']
    S, n = round_core(M, kind, F)
    B, E, head = m['back'], m['encoder'], HEAD[core(kind)]
    top = F + S + B
    lip, low = m['bore'] + m['tip'] - 0.4, m['half'] - m['yoke'] + 0.6
    P = body_places(core(kind))
    fb, rb = BEARING['693ZZ'], BEARING['MR52ZZ']
    lie = round(head + 0.4, 1)
    z1 = F - 0.3
    z0 = z1 - fb[2]
    nut = 8.0
    start = z0 - 1.2  # the nut stands here when the rod is in
    far = start - nut - 30.0  # and its front face here when the rod is out by 30
    box = lambda a, b: ('box', -7.5, 7.5, -7.5, 10.5, a, b)
    s0, place = in_actuator(top)
    M.add(
        'body', 'Body', 1, 'make', ALU,
        'Seat of the bearing 693ZZ and bore for the bush Ø8 H7, both true to each other within 0.03. The bearing is glued in with 638. The channel guides the nut: 10.2 +0.05/0 wide, sides Ra 1.6. Four threads M1.6 at the rear, 5 deep: the two upper ones stand lower than the others. '
        'For the drive board the body is lower towards the rear, over its whole width: first a floor 15.9 above the lower face, on which the front end of the board lies, then 14.2 below its parts and 14.4 in the middle over the bearing.',
        [(1, box(0, F)), (-1, cyl(4, z0, F)), (-1, cyl(3.0, z0 - 1.2, z0)), (-1, ('box', -5.1, 5.1, -4.1, 10.5, far - 0.5, start)), (-1, cyl(4, 0, far)), (-1, cyl(low, F - 0.3, F)), (-1, ring(lip, low, F - lie, F)), *[(-1, cyl(0.625, F - 5, F, *p)) for p in P], *pocket(s0, F, 7.6)],
        minutes=(28, 2), who='mill cell', stock=(f'{ALU} flat 20x20', F + 3),
    )  # fmt: skip
    M.add('bush', 'Bush of the rod', 1, 'make', 'POM, turned', f'Outside Ø8 n6, pressed into the body, bore Ø6 F7 after pressing.', [(1, ring(3.0, 4.0, 0, far))], minutes=(3, 0.3), who='lathe cell', stock=('POM-C round 10', far + 3))  # fmt: skip
    bearing(M, 'front_bearing', 'Ball bearing of the screw, takes the thrust', '693ZZ', z0)
    end = top + 0.2
    M.add(
        'shaft', 'Screw and shaft in one piece', 1, 'make', '1.4305, turned and ground',
        f'Ø3 h6 for the bearing, Ø2 h6 for the rotor and the rear bearing. In front M2-6g, turned or rolled, 0.4 pitch, {start - far - 0.6:g} long from the front end, Ra 0.8 on its flanks, run-out 0.03.',
        [(1, cyl(1.0, far + 1, start + 0.4)), (1, cyl(1.5, start + 0.4, F - 0.2)), (1, cyl(1.0, F - 0.2, end))],
        minutes=(10, 1), who='lathe cell', stock=('1.4305 round 4', end - far + 6),
        steps=['Saw round bar Ø4, face both ends, centre the end z = 0', 'Hold it short in a collet. Turn Ø2 h6 in steps of 10 mm out of the collet, never the whole length free', f'Turn Ø3 h6 with the centre in the end, to 0.01 over from z = {start - far - 0.6:g} on, the front to Ø1.98 with the live centre in its end, cuts of 0.2 at most', f'Roll or whirl the thread M2-6g from 0 to {start - far - 0.6:g}: no die, it bends a screw this thin', 'Grind or polish both seats to size. Run-out 0.03 between centres', 'Measure it only after it has cooled. The bearing passes over the thread'],
    )  # fmt: skip
    M.add('nut', 'Nut', 1, 'make', 'bronze CuSn8', 'Thread M2-6H, 4.5 long, drilled Ø1.6 and tapped in one go with the bore Ø6 H7 for the rod. 10.15 0/-0.03 wide: it slides in the channel of the body and keeps the rod from turning. Grease before assembly.', [(1, ('box', -5.07, 5.07, -4.0, 4.0, start - nut, start)), (-1, cyl(0.8, start - nut, start)), (-1, cyl(3.0, start - nut, start - nut + 3.5))], minutes=(6, 0.5), who='mill cell', stock=('CuSn8 flat 12x10', nut + 3))  # fmt: skip
    mid, high = start - nut / 2, 4.0
    M.add('nut_magnets', 'Magnets on the nut, for the place of the rod', 2, 'buy', 'block 6.35x3.18x1.59', ops=[(1, ('box', -3.175, 3.175, high, high + 1.588, mid + s * 2.4 - 1.587, mid + s * 2.4 + 1.587)) for s in (-1, 1)])  # fmt: skip
    tip = -10.0
    M.add('rod', 'Rod', 1, 'make', '1.4305, ground', 'Outside Ø6 h8, bore 3.5 for the screw. Glued into the nut with retaining compound 638. In front a thread M4 for the rod end of the bought actuator.', [(1, cyl(3.0, tip + 8, start - nut + 3.5)), (1, cyl(2.0, tip, tip + 8)), (-1, cyl(1.75, tip + 12, start - nut + 3.5))], minutes=(9, 0.5), who='lathe cell', stock=('1.4305 round 6 h8', start - nut - tip + 6))  # fmt: skip
    y0 = F + S + 0.2
    M.add(
        'rear_cap', 'Rear cap', 1, 'make', ALU, 'Seat of the bearing MR52ZZ Ø5 H7. The ring slides. 2.1 lower than the body: the drive board lies on both sides of its upper face, the middle is 1.4 deeper for the Hall sensors. The two upper holes stand lower than the others.',
        [*low_cap(F + S, top)[0], (-1, cyl(low, F + S, F + S + 0.2)), (-1, ring(lip, low, F + S, F + S + lie)), (-1, cyl(2.5, F + S, y0 + rb[2])), (-1, cyl(1.8, y0 + rb[2], top)), *[(-1, cyl(0.85, F + S, top, *p)) for p in P], *low_cap(F + S, top)[1]],
        minutes=(9, 1), who='mill cell', stock=(f'{ALU} flat 20x20', B + 3),
    )  # fmt: skip
    bearing(M, 'rear_bearing', 'Ball bearing, rear', 'MR52ZZ', y0)
    M.add('body_screws', 'Tie rod M1.6 with nut', 4, 'buy', 'rod M1.6', ops=[(1, cyl(0.78, F - 4, top + 1.3, *p)) for p in P])  # fmt: skip
    M.add('sensor_magnet', 'Magnet of the angle sensor', 1, 'buy', 'magnet 4x2', ops=[(1, cyl(2.0, end, end + 2.0))])
    M.add(
        'board',
        'Drive board with the sensors of angle and place',
        1,
        'buy',
        'board A15',
        ops=board_ops('A15', kind, place),
    )
    M.add('cover', 'Cover over sensor and wires', 1, 'make', 'PETG, printed', 'Glued on with silicone, so that it can come off again. The rear end of the drive board closes it above.', strip_cover(top, E, P), minutes=(8, 0.5), who='printer')  # fmt: skip
    M.add('leads', 'Cable with 4 wires, 300 mm', 1, 'buy', 'cable 4')
    M.said = dict(front=F, stack=S, rear=B, brake=0, encoder=E, long=top + E, table={'A15': 82.0, 'A15L': 102.0}[kind], sheets=n, stroke=stroke)  # fmt: skip
    return M


BUILD = {
    **{k: step for k in ('M42', 'M42B', 'M42P', 'M57', 'M57B')},
    **{k: actuator for k in ('A15', 'A15L')},
    **{k: servo for k in ('M60', 'M60B', 'M60F', 'M36', 'M20')},
    'M60S': spindle,
    'M20A': servo,  # the M20 with a longer end of its hollow shaft behind, for the hose of a suction tip
}
BUILD |= ownheads.BUILD  # what the motors carry: pump heads, gears, fans, the gripper


def build(kind):
    return BUILD[kind](kind)


def all_kinds():
    return {k: build(k) for k in BUILD}
