"""The strip board: drive of the small actuators A15 and A15L, and of the motor M20. One board, three ways to stuff it.

Frame: mm from the front end (the end with the tab), x along the board, y across, parts upwards. In the actuator the parts look down to the motor.
z of the actuator = x + 5.5 in the A15 and x + 25.5 in the A15L. For the M20 the board is cut at x = 26 and lies along the side of the motor.
"""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1] / 'tools_drive')]
import core  # noqa: E402
import kit  # noqa: E402

W, D = 75.5, 14.0
CUT = 26.0  # mm: the M20 gets the part behind this line
RODS = (31.0, 23.0, 15.0, 7.0)  # mm: Hall sensors of the rod
AXIS, SPREAD = 72.7, 3.2  # mm: middle of the magnet on the shaft along the board, and how far its two Hall sensors stand from the middle line
MID = D / 2
ROD = {'U8': 'HR1', 'U9': 'HR2', 'U10': 'HR3', 'U11': 'HR4'}
STUFF = {  # what each kind leaves out
    'A15': set(),
    'A15L': {'U8', 'U9', 'C15', 'C16'},  # its stroke of 10 mm needs the two front sensors only
    'M20': {*ROD, 'C15', 'C16', 'C17', 'C18'},
}
AT = {
    'U2': (55.0, MID, 0), 'C1': (54.6, 1.65, 0), 'C2': (54.6, 12.35, 0), 'C3': (49.6, 12.35, 0),
}  # fmt: skip


def unit(places=None):
    """Nets: P24 supply (12 V in the actuators, 24 V at the M20), VF behind the fuse, VM of the bridges, IN 4 to 20 mA, OUT 0 to 3.3 V."""
    wide = core.WIDE | {'OUT': 0.2, 'IN': 0.3}
    u = kit.Unit('A15', W, D, MID, ('SWDIO', 'SWCLK', 'GND', 'P24'), planes=('GND', 'VM'), wide=wide)
    core.common(u, AT, dict(p10='HR1', p11='HR2', p12='HR3', p27='HR4', p18='INM', p24='OUTM'), [MID + k * core.FET for k in (-1, 0, 1)], 66.0)
    for ref, s in (('U6', -1), ('U7', 1)):
        u.add(ref, 'HALLS', 'SOT-23', AXIS, MID + s * SPREAD, 0, p1='V33', p2='HA' if s < 0 else 'HB', p3='GND')
    for (ref, net), x in zip(ROD.items(), RODS):
        u.add(ref, 'HALLR', 'SOT-23', x, MID, 0, p1='V33', p2=net, p3='GND')
    for y, h, net in ((1.3, 0.75, 'P24'), (6.2, 0.55, 'GND'), (7.8, 0.55, 'IN'), (12.7, 0.75, 'OUT')):
        u.bare.append((net, 0, ('r', 73.5, y, 1.4, h)))
    u.nest = [(28.0 + 2.54 * i, MID, n) for i, n in enumerate(('P24', 'GND', 'IN', 'OUT', 'SWDIO', 'SWCLK'))]
    u.add('F1', 'FUSE', '1206', p1='P24', p2='VF')
    u.add('D1', 'SCH', 'SOD-323', p1='VM', p2='VF')  # pin 1 is the cathode
    u.add('D3', 'TVS', 'SOD-123FL', p1='VM', p2='GND')
    put = lambda ref, a, b, kind, shape='0402', at=(None, None, 0): core.two(u, ref, a, b, kind, shape, at)  # noqa: E731
    put('R19', 'IN', 'GND', 'R120', '0603')
    put('R20', 'IN', 'INM', 'R10K')
    put('C11', 'INM', 'GND', 'C100N')
    put('R21', 'OUTM', 'OUTF', 'R470')
    put('R22', 'OUTF', 'OUT', 'R470')
    put('C12', 'OUTF', 'GND', 'C1U')
    put('C13', 'OUT', 'GND', 'C1U')
    put('C14', 'V33', 'GND', 'C100N', at=(69.6, 4.8, 90))
    for (ref, x), c in zip(zip(ROD, RODS), ('C15', 'C16', 'C17', 'C18')):
        put(c, 'V33', 'GND', 'C100N', at=(x + 0.1, MID - 2.6, 0))
    core.keep(u)
    u.keep += [kit.G.box(0, 0, CUT + 0.6, D)]  # the strip with the sensors of the rod stays free of the rest
    u.tall = {r: [kit.G.box(30, MID - 2.6, 70, MID + 2.6)] for r in ('U3', 'U4', 'U5', 'D1', 'D2', 'D3')}  # the stator stands highest in the middle
    if places:
        kit.module(kit.HERE / 'place.py', 'place').read(places, u)
    return u


NEAR = [*core.NEAR, ('R19', '1', 'R20', '1', 1), ('C11', '1', 'U1', '18', 2), ('R21', '1', 'U1', '24', 1), ('D3', '1', 'D1', '1', 1)]


def room(kind, x, y):
    """mm from the board down to the next thing in the actuator, at one point of the board. The pocket of the body and the lowered rear cap are part of it: see README.md."""
    d = abs(y - MID)
    z = x + (5.5 if kind == 'A15' else 25.5)
    stack = 25.0 if kind == 'A15' else 45.0
    F = 49.0
    if z > F + stack:
        return 4.0 if z > F + stack + 3.0 else 1.5  # behind the rear cap, or over it: its top is lowered to y = 6.9
    if z > F:
        return 8.4 - (max(0.0, 7.2**2 - d**2)) ** 0.5  # over the stator, 14.4 mm across
    if z > 43.5:
        return 3.0  # over the front bearing
    return 2.5 if d < 3.4 else 4.1 if d < 5.0 else 1.5  # over the nut with its magnets, beside them, over the wall of the channel

PANELS = 6
STUFF_OF = ('A15', 'A15L', 'M20')
PANEL = ('A15',) * 6 + ('A15L',) + ('M20',)
PADS = (33, 34, 35, 36, 37, 38, 39, 40)  # of the test field, one data wire for each board
TYPE = 0.75  # kOhm
PROGRAMS = {'A15': ('a15.bin', 'actuator, 30 mm'), 'A15L': ('a15l.bin', 'actuator, 10 mm'), 'M20': ('m20.bin', 'motor M20')}
AMPS = {'P24': 0.5, 'VF': 0.5, 'PA': 2.4, 'PB': 2.4, 'PC': 2.4, 'SA': 0.1, 'SB': 0.1, 'V5': 0.08, 'V33': 0.07}  # A: PA to PC are copper areas, SA and SB only feel
FEED = {}


def count(needed, v):
    return needed[v]
