"""The square board on the back of the motor M36: pumps, fans and worm gears. It starts when it gets 24 V, and turns the other way when the two wires are changed over.

Frame: mm from the edge with the tab, x along, y across, parts upwards, away from the motor. The middle of the shaft is at (17, 16.5): there the magnet on its end stands under the board.
"""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1] / 'tools_drive')]
import core  # noqa: E402
import kit  # noqa: E402

W, D = 34.0, 33.0
TAB, TAIL = 16.5, 16.5
AXIS, SPREAD = (17.0, 16.5), 3.8  # mm: two Hall sensors at a right angle around the shaft
STUFF = {'FAN': set(), 'PUMP': set(), 'GEAR': {'T1', 'R24', 'R25', 'R26', 'R27'}}  # a gear motor on the rail board gives no pulses
AT = {'U1': (9.4, 23.6, 0)}


def unit(places=None):
    """Nets: LA and LB the two wires of the supply in either polarity, VF behind the diodes, VM behind the fuse, RUN and TURNS as the motor drives of the cells have them."""
    wide = core.WIDE | {'LA': 1.2, 'LB': 1.2, 'VF': 1.2}
    u = kit.Unit('M36', W, D, TAB, ('SWDIO', 'SWCLK', 'GND', 'P24'), planes=('GND', 'VM'), wide=wide)
    pins = dict(p10='RUNM', p11='POL', p28='PULSE')
    core.common(u, AT, pins, [16.5 + k * core.FET for k in (-1, 0, 1)], 28.6)
    x, y = AXIS
    u.add('U6', 'HALLR', 'SOT-23', x - SPREAD, y, 90, p1='V33', p2='HA', p3='GND')
    u.add('U7', 'HALLR', 'SOT-23', x, y - SPREAD, 0, p1='V33', p2='HB', p3='GND')
    u.bare += [('LA', 0, ('r', 3.2, 2.7, 1.6, 2.0)), ('LB', 0, ('r', 9.2, 2.7, 1.6, 2.0))]
    u.bare += [('RUN', 0, ('r', 13.6, 2.0, 0.9, 1.3)), ('TURNS', 0, ('r', 16.6, 2.0, 0.9, 1.3))]
    u.bare += [(n, 0, ('s', 14.0 + 2.54 * i, 31.6, 14.0 + 2.54 * i, 31.6, 0.8)) for i, n in enumerate(('GND', 'SWDIO', 'SWCLK'))]
    u.stitch += [('GND', 14.0, 30.2)]
    u.pours += [('GND', 0, ('r', 14.0, 30.7, 0.3, 0.8))]
    # the supply: two diodes to the plus side, two transistors to the minus side, so that both wires at 0 V do not empty the store
    u.add('D1', 'POWER', 'SMA', p1='VF', p2='LA')  # pin 1 is the cathode
    u.add('D4', 'POWER', 'SMA', p1='VF', p2='LB')
    u.add('Q4', 'NFET', 'SOT-23', p1='GLA', p2='GND', p3='LA')
    u.add('Q5', 'NFET', 'SOT-23', p1='GLB', p2='GND', p3='LB')
    u.add('F1', 'FUSE', '1206', p1='VF', p2='VM')
    u.add('D3', 'TVS', 'SOD-123FL', p1='VM', p2='GND')
    u.add('D5', 'SCH', 'SOD-323', p1='VF', p2='P24')  # only the panel feeds here
    put = lambda ref, a, b, kind, shape='0402', at=(None, None, 0): core.two(u, ref, a, b, kind, shape, at)  # noqa: E731
    for ref in ('C11', 'C12', 'C13'):
        put(ref, 'VM', 'GND', 'CBULK', '1206')
    for ref, a, b in (('R19', 'LB', 'GLA'), ('R20', 'GLA', 'GND'), ('R21', 'LA', 'GLB'), ('R22', 'GLB', 'GND')):
        put(ref, a, b, 'R10K')
    put('R23', 'LA', 'POL', 'R100K')
    put('R28', 'POL', 'GND', 'R10K')
    put('R29', 'RUN', 'RUNM', 'R100K')
    put('R30', 'RUNM', 'GND', 'R10K')
    for ref, a, b in (('C14', 'V33', 'GND'), ('C15', 'V33', 'GND'), ('C16', 'RUNM', 'GND'), ('C17', 'VM', 'GND')):
        put(ref, a, b, 'C100N')
    # pulses of 24 V: one transistor pulls the base of the other
    u.add('T1', 'NPNP', 'SOT-363', p1='GND', p2='PULB', p3='TURN', p4='VM', p5='PNPB', p6='PULL')
    put('R24', 'PULSE', 'PULB', 'R10K')
    put('R25', 'PULL', 'PNPB', 'R10K')
    put('R26', 'VM', 'PNPB', 'R10K')
    put('R27', 'TURN', 'TURNS', 'R1K2', '1206')
    core.keep(u)
    if places:
        kit.module(kit.HERE / 'place.py', 'place').read(places, u)
    return u


NEAR = [*core.NEAR, ('C14', '1', 'U6', '1', 2), ('C15', '1', 'U7', '1', 2), ('C17', '1', 'Q2', '3', 1), ('C16', '1', 'U1', '10', 1), ('Q4', '3', 'D1', '2', 0.5), ('Q5', '3', 'D4', '2', 0.5)]  # fmt: skip

PANELS = 3
STUFF_OF = ('PUMP', 'GEAR', 'FAN')
PANEL = ('PUMP',) * 5 + ('GEAR',) * 2 + ('FAN',)
PADS = (33, 34, 35, 36, 37, 38, 39, 40)
TYPE = 1.0  # kOhm
PROGRAMS = {'PUMP': ('m36_pump.bin', 'pump'), 'GEAR': ('m36_gear.bin', 'worm gear, both directions'), 'FAN': ('m36_fan.bin', 'fan')}
AMPS = {'LA': 2.0, 'LB': 2.0, 'VF': 2.0, 'PA': 2.4, 'PB': 2.4, 'PC': 2.4, 'SA': 0.1, 'SB': 0.1, 'V5': 0.08, 'V33': 0.07}
FEED = {}


def count(needed, v):
    return needed[v]
