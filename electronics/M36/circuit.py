"""The board on the back of the motor M36: pumps and fans. It starts when it gets 24 V.

Frame: mm from the edge with the tab, x along, y across, parts upwards, away from the motor. The middle of the shaft is at (17, 13): there the magnet on its end stands under the board.
"""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1] / 'tools_drive')]
import core  # noqa: E402
import kit  # noqa: E402

W, D = 34.0, 26.0
TAB, TAIL = 13.0, 13.0
AXIS, SPREAD = (17.0, 13.0), 3.8  # mm: two Hall sensors at a right angle around the shaft
STUFF = {'M36': set()}
AT = {'U2': (17.4, 19.6, 0), 'C1': (13.0, 24.4, 0), 'C2': (17.4, 24.4, 0), 'C3': (21.8, 24.4, 0), 'F1': (2.2, 5.75, 90), 'D1': (8.1, 5.5, 180), 'Q4': (14.8, 6.0, 270), 'D3': (11.2, 9.15, 90)}
BRIDGES = {'B1': 9.0, 'B2': 11.6, 'B3': 14.2}  # solder bridges that say what the motor drives, x of each


def unit(places=None):
    """Nets: P24 and GND the supply, VF behind the fuse, VS behind the diode, VM behind the transistor Q4 that opens slowly. RUN (24 V to run, or 0 to 5 V for the speed) and TURNS (a pulse of 24 V each turn) as the motor drives of the cells have them."""
    u = kit.Unit('M36', W, D, TAB, ('SWDIO', 'SWCLK', 'GND', 'P24'), planes=('GND', 'VM'), wide=core.WIDE | {'P24': 1.0, 'VF': 1.0, 'VS': 0.3})
    core.common(u, AT, dict(p10='B1', p11='B2', p12='B3', p18='RUNM', p24='PULSE'), [13.0 + k * core.FET for k in (-1, 0, 1)], 28.6)
    x, y = AXIS
    u.add('U6', 'HALLR', 'SOT-23', x - SPREAD, y, 90, p1='V33', p2='HA', p3='GND')
    u.add('U7', 'HALLR', 'SOT-23', x, y - SPREAD, 0, p1='V33', p2='HB', p3='GND')
    u.bare += [('P24', 0, ('r', 2.0, 2.2, 1.2, 1.6)), ('GND', 0, ('r', 5.2, 2.2, 1.2, 1.6))]
    u.bare += [('RUN', 0, ('r', 2.0, 23.9, 1.2, 1.2)), ('TURNS', 0, ('r', 5.2, 23.9, 1.2, 1.2))]
    for net, bx in BRIDGES.items():
        u.bare += [(net, 0, ('r', bx - 0.5, 1.2, 0.4, 0.5)), ('GND', 0, ('r', bx + 0.5, 1.2, 0.4, 0.5))]
    u.nest = [(7.4 + 2.54 * i, 5.0, n) for i, n in enumerate(('P24', 'GND', 'RUN', 'TURNS', 'SWDIO', 'SWCLK'))]
    u.add('F1', 'FUSE3', '1206', *AT['F1'], p1='P24', p2='VF')
    u.add('D1', 'POWER', 'SMA', *AT['D1'], p1='VS', p2='VF')  # pin 1 is the cathode
    # empty capacitors take 38 A from a relay for a moment and make an output of R1 let go: Q4 opens within 50 ms and lets 2 A in. drive/inrush.py
    x, y, turn = AT['Q4']
    u.add('Q4', 'PAIR', 'PDFN-8', x, y, turn, p1='GND', p2='GND', p3='VS', p4='SLOW', p5='VM', p7='VM')
    u.pours += [('P24', 0, ('r', 2.2, 4.0, 0.9, 0.7)), ('VF', 0, ('r', 3.9, 6.95, 2.6, 0.7)), ('VF', 0, ('r', 6.0, 6.35, 0.9, 1.3)), ('GND', 0, ('r', 6.8, 2.6, 0.6, 1.0))]
    u.pours += [('VS', 0, ('r', 11.1, 6.9, 0.95, 1.7)), ('VS', 0, ('r', x - 2.6, y - 0.325, 1.45, 0.225)), ('VM', 0, ('r', x + 2.2, y, 2.7, 1.3)), ('GND', 0, ('r', x - 1.6, y + 0.8, 0.6, 0.5))]
    u.stitch += [('VM', x + a, y + b) for a in (3.6, 4.35) for b in (0.3, 1.0)] + [('GND', x - 1.8, y + 1.0), ('GND', 7.0, 2.1), ('GND', 7.0, 3.1)]  # four holes for the whole current, beside the round pads of the lower side
    u.add('D3', 'TVS', 'SOD-123FL', *AT['D3'], p1='VS', p2='GND')
    put = lambda ref, a, b, kind, shape='0402', at=(None, None, 0): core.two(u, ref, a, b, kind, shape, at)  # noqa: E731
    for ref in ('C11', 'C12', 'C13'):
        put(ref, 'VM', 'GND', 'CBULK', '1206')
    put('R30', 'VS', 'SLOW', 'R100K')
    put('R31', 'SLOW', 'GND', 'R100K')
    put('C19', 'VS', 'SLOW', 'C1U')
    put('R20', 'RUN', 'RUNM', 'R100K')
    put('R21', 'RUNM', 'GND', 'R10K')
    for ref, a in (('C14', 'V33'), ('C15', 'V33'), ('C16', 'RUNM'), ('C17', 'VM')):
        put(ref, a, 'GND', 'C100N')
    core.out24(u, 'T1', 'R24', 'PULSE', 'TURNS')
    core.keep(u)
    if places:
        kit.module(kit.HERE / 'place.py', 'place').read(places, u)
    return u


NEAR = [*core.NEAR, ('C14', '1', 'U6', '1', 2), ('C15', '1', 'U7', '1', 2), ('C17', '1', 'Q2', '3', 1), ('C16', '1', 'U1', '18', 1), ('C19', '2', 'Q4', '4', 1), ('R30', '2', 'Q4', '4', 1), ('R31', '1', 'Q4', '4', 1)]
WAY = ['Q4.5']  # from here the supply goes through the areas to the three bridges

PANELS = 4
STUFF_OF = ('M36',)
PANEL = ('M36',) * 10
PADS = tuple(range(33, 43))
TYPE = 1.0  # kOhm
PROGRAMS = {'M36': ('m36.bin', 'pump or fan, its solder bridges say which')}
SHOP, DAY, WORD = core.SHOP, core.DAY, core.WORD
AMPS = {'P24': 2.0, 'VF': 2.0, 'VS': 2.0, 'PA': 2.4, 'PB': 2.4, 'PC': 2.4, 'SA': 2.4, 'SB': 2.4, 'V5': 0.08, 'V33': 0.07}
FEED = {}


def count(needed, v):
    return needed[v]


def nest():
    return core.nest(unit(pathlib.Path(__file__).with_name('places.csv')), STUFF_OF, 3.9)
