"""The encoder board of our own motors: chip MT6835 over the magnet at the end of the shaft, 5 V in, A, B and Z out as pairs.

Frame: mm from the edge with the tab, x along, y across, parts upwards. The middle of the chip is the middle of the board and stands over the shaft.
In the motor the parts look down to the magnet. All pads for wires are on the other side.
"""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1] / 'tools_drive')]
import core  # noqa: E402
import kit  # noqa: E402

W = D = 18.0  # its corners stand on a circle of 25.5 mm
TAB = TAIL = MID = 9.0
STUFF = {'E1': set()}
kit.LAND |= {'TSSOP-16': (kit.rows(16, 0.65, 2.9, 1.4, 0.4), (4.4, 5.0))}
WIRES = ('V5', 'ZN', 'BN', 'AN', 'AP', 'BP', 'ZP', 'GND')  # from left to right, seen from the side with the parts


def unit(places=None):
    """Nets: QA to QZ and their opposites QAN to QZN at the chip, AP to ZP and AN to ZN behind 100 Ohm at the wires."""
    u = kit.Unit('E1', W, D, TAB, ('SCK', 'MOSI', 'GND', 'V5', 'MISO', 'CSN'), planes=('GND', 'V5'), wide={})
    two = lambda ref, a, b, kind, x, y, turn, shape='0402': core.two(u, ref, a, b, kind, shape, (x, y, turn))  # noqa: E731
    u.add('U1', 'ANGLE', 'TSSOP-16', MID, MID, 0, p1='QAN', p2='QBN', p3='QZN', p4='GND', p5='MISO', p6='MOSI', p7='SCK', p8='CSN', p9='V5', p10='PWM', p11='GND', p12='GND', p13='GND', p14='QZ', p15='QB', p16='QA')  # fmt: skip
    for i, (a, b) in enumerate((('QZN', 'ZN'), ('QBN', 'BN'), ('QAN', 'AN'), ('QA', 'AP'), ('QB', 'BP'), ('QZ', 'ZP'))):
        two(f'R{i + 1}', a, b, 'R100', 4.0 + 2.0 * i, 13.7, 90)
    two('R7', 'V5', 'CSN', 'R10K', 4.0, 3.2, 0)  # nothing may talk to the chip in the motor
    two('R8', 'V5', 'SCK', 'R10K', 7.0, 3.2, 0)
    two('R9', 'GND', 'MOSI', 'R10K', 10.0, 3.2, 0)
    two('C1', 'V5', 'GND', 'C100N', 14.2, 6.6, 90)
    two('C2', 'V5', 'GND', 'C1U', 15.6, 6.6, 90)
    u.add('D1', 'TVS5', 'SOD-123FL', 14.0, 3.2, 0, p1='V5', p2='GND')
    u.bare = [(n, 3, ('r', 2.0 + 2.0 * i, 16.0, 0.7, 1.1)) for i, n in enumerate(WIRES)] + [('PWM', 3, ('r', 16.0, 2.0, 0.7, 1.1))]
    u.nest = [(MID + 2.54 * i, MID + 2.54 * k, n) for (i, k), n in zip([(i, k) for k in (0.5, -0.5) for i in (-1, 0, 1)], ('V5', 'SCK', 'MOSI', 'GND', 'CSN', 'MISO'))]
    return u


PANELS = 7
STUFF_OF = ('E1',)
PANEL = ('E1',) * 26
PADS = tuple(range(33, 59))
TYPE = 0.1  # kOhm
PROGRAMS = {}
SHOP, DAY, WORD = pathlib.Path(__file__).with_name('shop.csv'), core.DAY, core.WORD
AMPS = {}
FIELD = {'V5': '5 V of all boards on the panel, never 24 V', 'SCK': 'clock of all boards', 'MOSI': 'data to all boards', 'MISO': 'data from the board that is asked'}
FEED = {}


def count(needed, v):
    return needed[v]


def nest():
    return core.nest(unit(), STUFF_OF, 3.2)
