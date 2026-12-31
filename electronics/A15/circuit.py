"""The strip board: drive of the small actuators A15 and A15L, of the gripper A15G and of the gear motor M20G. One board, four ways to stuff it.

Frame: mm from the front end (the end with the tab), x along the board, y across, parts upwards. In the actuator the parts look down to the motor.
z of the actuator = x + 5.5 in the A15 and x + 25.5 in the A15L. The A15G and the M20G need no sensors along a rod. Their front piece carries the parts for wires of 24 V instead.
It breaks off at x = 27 and lies beside or behind the other piece of 48.5 mm, with up to five short wires between the pads JOIN.
"""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1] / 'tools_drive')]
import core  # noqa: E402
import kit  # noqa: E402

W, D = 75.5, 14.0
CUT = 27.0  # mm: here the front piece of gripper and gear motor breaks off
JOIN = {'P24': 1.3, 'HR1': 2.9, 'HR2': 9.6, 'HR3': 11.15, 'GND': 12.7}  # y of the pads on both sides of the line
RODS = (31.0, 23.0, 15.0, 7.0)  # mm: Hall sensors of the rod
AXIS, SPREAD = 72.7, 3.2  # mm: middle of the magnet on the shaft along the board, and how far its two Hall sensors stand from the middle line
MID = D / 2
ROD = {'U8': 'HR1', 'U9': 'HR2', 'U10': 'HR3', 'U11': 'HR4'}
GRIP = {'T1', 'T2', 'R24', 'R25'}  # two answers of 24 V
SIDE = {'R26', 'R27'}  # an input of 24 V that says which way
TURN = {'D4', 'D5', 'D6', 'D7'}  # 24 V in either polarity, at the pads IN2 and OUT2
BACK = {'R21', 'R22', 'C12', 'C13'}  # the place as a voltage
RODS_ALL = {*ROD, 'C15', 'C16', 'C17', 'C18'}
STUFF = {  # what each kind leaves out
    'A15': {'R23', *GRIP, *SIDE, *TURN},
    'A15L': {'U8', 'U9', 'C15', 'C16', 'R23', *GRIP, *SIDE, *TURN},  # its stroke of 10 mm needs the two front sensors only
    'A15G': {*RODS_ALL, 'R19', *BACK, *TURN},
    'M20G': {*RODS_ALL, 'R19', 'R20', 'R23', 'C11', *BACK, *GRIP},
}
AT = {
    'U1': (45.5, MID, 0), 'U2': (55.0, MID, 0), 'C1': (54.6, 1.65, 0), 'C2': (54.6, 12.35, 0), 'C3': (49.6, 12.35, 0),
}  # fmt: skip


def unit(places=None):
    """Nets: P24 supply (12 V in the actuators, 24 V in the gripper), VF behind the fuse, VM of the bridges. Wires IN and OUT:
    A15, A15L  place wanted, 4 to 20 mA; place back, 0 to 3.3 V
    A15G       IN is start. Its wires direction, in position and ready have the pads IN2, OUT2 and READY on the front piece
    M20G       only two wires, the supply in either polarity, at IN2 and OUT2 on the front piece
    """
    wide = core.WIDE | {'IN2': 0.4, 'OUT2': 0.4, 'VM': 0.3}  # VM: where a track has to join two pieces of its plane
    u = kit.Unit('A15', W, D, MID, ('SWDIO', 'SWCLK', 'GND', 'P24'), planes=('GND', 'VM'), wide=wide)
    u.cut, u.short = CUT, ('A15G', 'M20G')
    u.gap, u.fair = kit.RULE['gap.copper'] + 0.005, True  # a slanting track passes a corner a little nearer than its points on the grid
    core.common(u, AT, dict(p10='HR1', p11='HR2', p12='HR3', p27='HR4', p18='INM', p24='OUTM'), [MID + k * core.FET for k in (-1, 0, 1)], 66.0)
    for ref, s in (('U6', -1), ('U7', 1)):
        u.add(ref, 'HALLS', 'SOT-23', AXIS, MID + s * SPREAD, 0, p1='V33', p2='HA' if s < 0 else 'HB', p3='GND')
    for (ref, net), x in zip(ROD.items(), RODS):
        u.add(ref, 'HALLR', 'SOT-23', x, MID, 0, p1='V33', p2=net, p3='GND')
    for y, h, net in ((1.3, 0.75, 'P24'), (6.2, 0.55, 'GND'), (7.8, 0.55, 'IN'), (12.7, 0.75, 'OUT')):
        u.bare.append((net, 0, ('r', 73.5, y, 1.4, h)))
    u.bare += [(n, 0, ('r', 2.0, y, 1.2, 0.8)) for n, y in (('IN2', 1.6), ('OUT2', 12.4), ('READY', 10.1))]
    u.bare += [(n, 0, ('r', x, y, 0.5, 0.5)) for x in (24.2, 28.4) for n, y in JOIN.items()]
    u.nest = [(x, y, n) for (x, y), n in zip([(29.4 + 2.54 * i, MID + 4.6 * k) for k in (1, 0, -1) for i in (0, 1)], ('SWDIO', 'SWCLK', 'OUT', 'IN', 'GND', 'P24'))]
    u.add('F1', 'FUSE2', '1206', p1='P24', p2='VF')
    u.add('D1', 'SCH2', 'SOD-323', p1='VM', p2='VF')  # pin 1 is the cathode. An A15L takes 1.5 A while it pushes with all its force
    u.add('D3', 'TVS', 'SOD-123FL', p1='VM', p2='GND')
    put = lambda ref, a, b, kind, shape='0402', at=(None, None, 0): core.two(u, ref, a, b, kind, shape, at)  # noqa: E731
    put('R19', 'IN', 'GND', 'R120', '0603')
    put('R20', 'IN', 'INM', 'R10K')
    put('C11', 'INM', 'GND', 'C100N')
    put('R23', 'INM', 'GND', 'R1K5')
    put('R26', 'IN2', 'HR3', 'R10K')
    put('R27', 'HR3', 'GND', 'R1K5')
    core.out24(u, 'T1', 'R24', 'HR1', 'READY', 'P24')
    core.out24(u, 'T2', 'R25', 'HR2', 'OUT2', 'P24')
    for ref, a, b in (('D4', 'P24', 'IN2'), ('D5', 'P24', 'OUT2'), ('D6', 'IN2', 'GND'), ('D7', 'OUT2', 'GND')):
        u.add(ref, 'SCH2', 'SOD-323', p1=a, p2=b)  # they could be smaller, but N08 has no lane left for one more kind
    put('R21', 'OUTM', 'OUTF', 'R1K')
    put('R22', 'OUTF', 'OUT', 'R1K')
    put('C12', 'OUTF', 'GND', 'C1U')
    put('C13', 'OUT', 'GND', 'C1U')
    put('C14', 'V33', 'GND', 'C100N', at=(69.6, 4.8, 0))
    for (ref, x), c in zip(zip(ROD, RODS), ('C15', 'C16', 'C17', 'C18')):
        put(c, 'V33', 'GND', 'C100N', at=(x + 0.1, MID - 2.6, 0))
    core.keep(u)
    front = GRIP | SIDE | TURN
    u.main = CARRY
    u.lanes = [kit.G.box(45, 11.8, 63.0, 12.9), kit.G.box(62.0, 2.0, 63.0, 12.9)]  # the way of the supply from the diode D1 to the three half bridges
    u.tall = {p['ref']: [kit.G.box(CUT - 2.4, 0, W, D) if p['ref'] in front else kit.G.box(0, 0, CUT + 0.6, D)] for p in u.parts}
    for r in ('U3', 'U4', 'U5', 'D1', 'D2', 'D3'):
        u.tall[r].append(kit.G.box(30, MID - 2.6, 70, MID + 2.6))  # the stator stands highest in the middle
    u.tall['U5'] += [kit.G.box(CUT, 0, 38.2, 2.05), kit.G.box(CUT, D - 2.05, 38.2, D)]  # the regulator is too high for the walls beside the nut
    u.air |= {p['ref']: 0.1 for p in u.parts if p['shape'] == '0402' and p['ref'] not in front}
    if places:
        kit.module(kit.HERE / 'place.py', 'place').read(places, u)
    return u


NEAR = [*core.NEAR, ('D1', '1', 'C3', '1', 4), ('F1', '2', 'D1', '2', 2), ('R19', '1', 'R20', '1', 1), ('C11', '1', 'U1', '18', 2), ('R21', '1', 'U1', '24', 1), ('D3', '1', 'D1', '1', 1), ('R23', '1', 'C11', '1', 1), ('R27', '1', 'R26', '2', 1)]


FACE, FLOOR, SEAT, BESIDE = 8.4, 6.7, 7.0, 6.9  # y in the actuator: the side of the board with the parts, floor of the pocket, floor in the rear cap, floor over the bearing
RODS_AT = (6.4, 5.2, 0.78)  # beside the middle, height and radius of the two upper tie rods


def room(kind, x, y):
    """mm from the board down to the next thing in the actuator, at one point of the board. The numbers are those of actuator() in design/src/ownparts.py, and design/src/stripfit.py compares the two."""
    d = abs(y - MID)
    z = x + (5.5 if kind == 'A15' else 25.5)
    F = 49.0
    S = F + (25.0 if kind == 'A15' else 45.0)
    side, up, r = RODS_AT
    free = 9.0
    if F <= z <= S + 4.3 and abs(d - side) < (r if z <= S + 3.0 else 1.7):
        q = r if z <= S + 3.0 else 1.7  # a rod, or the nut on its end
        free = FACE - up - (q * q - (d - side) ** 2) ** 0.5
    if z > S + 3.0:
        return min(free, 4.0)  # behind the rear cap
    if z > S:
        return FACE - SEAT if d < 5.0 else 0.0  # over the rear cap. Beside the middle the board lies on it
    if z > F:
        return min(free, FACE - (max(0.0, 7.2**2 - d**2)) ** 0.5)  # over the stator, 14.4 mm across
    if z > 43.5:
        return FACE - (BESIDE if d < 3.2 else FLOOR)  # over the front bearing
    if d > 5.0 and x < 3.4:
        return 0.0  # here the front end of the board lies on the body
    return 2.5 if d < 3.4 else 4.1 if d < 5.0 else FACE - FLOOR  # over the nut with its magnets, beside them, over the wall of the channel


PANELS = 7
STUFF_OF = ('A15', 'A15L', 'A15G', 'M20G')
PANEL = ('A15',) * 5 + ('A15L', 'A15G', 'M20G')
PADS = (33, 34, 35, 36, 37, 38, 39, 40)  # of the test field, one data wire for each board
TYPE = 0.75  # kOhm
PROGRAMS = {
    'A15': ('a15.bin', 'actuator, 30 mm'),
    'A15L': ('a15l.bin', 'actuator, 10 mm'),
    'A15G': ('a15g.bin', 'gripper'),
    'M20G': ('m20g.bin', 'gear motor'),
}
OTHER = {(PANELS, 7): ('m20f.bin', 'label roller')}  # panel and place: the one label roller of the line takes a strip that is stuffed for the gripper
SHOP, DAY, WORD = core.SHOP, core.DAY, core.WORD
# P24 and VF: an A15L takes 1.5 A while it pushes with all its force, at most half of the time, because its way back is free. That warms a track as 1.1 A do that never stop
AMPS = {'P24': 1.2, 'VF': 1.2, 'PA': 2.6, 'PB': 2.6, 'PC': 2.6, 'SA': 2.6, 'SB': 2.6, 'V5': 0.08, 'V33': 0.07}  # A
CARRY = {'P24': [('W4.1', 'W16.1', 'F1.1'), ('D4.1', 'D5.1', 'W11.1')]}  # what has to hang together by tracks that are wide enough. The others of this net feed the test and the outputs
FEED = {}


def count(needed, v):
    return needed[v]


def nest():
    return core.nest(unit(pathlib.Path(__file__).with_name('places.csv')), STUFF_OF, 3.85)
