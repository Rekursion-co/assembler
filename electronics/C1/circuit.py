"""The calibrator card C1: every part with its place and its nets, and the test pads.

C1 feeds one sensor in the nest of N22, asks it over the wire CAL, and measures its output beside the scale and the
reference load cells. Millimetres from the middle of the board, x to the right, y up, seen from the side with the parts.
"""

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'tools_coil'))
import board as B  # noqa: E402

RULE, W, D, VIA, MARKS, turned, pad_place = B.RULE, B.W, B.D, B.VIA, B.MARKS, B.turned, B.pad_place
LAND, TOP, GROUND, INNER, BOTTOM, ALL = B.LAND, B.TOP, B.GROUND, B.INNER, B.BOTTOM, B.ALL
NAME, TITLE = 'C1', 'CALIBRATOR C1'
HOLES = [(-76.0, 55.5), (75.8, 55.8), (-75.8, -55.8), (75.8, -55.8)]  # screws M3, at the places of R1
HOLE = (3.2, 6.4)  # hole, free circle for the head and the spacer
STEP, GAP, SECONDS = 0.25, 0.21, 400  # the grid fits the pins of the processor, as on R1

# kind: (land, value). Order numbers and prices stand in parts.csv
KIND = {
    'MCU': ('LQFP48', 'STM32G070CBT6'),
    'ADC': ('TSSOP16', 'ADS1220IPWR'),
    'REF': ('SOT235', 'REF2025AIDDCR'),
    'BUCK': ('ESOP8', 'LMR14030SDDAR'),
    'LDO33': ('SOT235', 'TLV75533PDBVR'),
    'DRV': ('ESOP8', 'DRV8870DDAR'),
    'RS485': ('SOP8', 'THVD1400DR'),
    'SM712': ('SOT23', 'SM712'),
    'PFET': ('SOT23', 'AO3401A'),
    'PNP': ('SOT23', 'MMBT5401'),
    'NPN': ('SOT23', 'MMBT3904'),
    'SCH': ('SMA', 'SS54'),
    'TVSB': ('SMB', 'SMBJ26A'),
    'PTC': ('1812', '1.1 A 33 V'),
    'IND': ('IND7', '22 uH'),
    'WIRE': ('WIRE3', '009296003202906'),
    'LED': ('0603', 'red'),
    'R0R1': ('1206', '0.1 ohm'),
    'R10': ('0603', '10 ohm'),
    'R100': ('0603', '100 ohm'),
    'R100R': ('0805', '100 ohm 0.1 %'),
    'R1K': ('0603', '1 k'),
    'R8K06': ('0603', '8.06 k'),
    'R10K': ('0603', '10 k'),
    'R47K': ('0603', '47 k 0.1 %'),
    'R100K': ('0603', '100 k 0.1 %'),
    'C470P': ('0603', '470 pF C0G 1 %'),
    'C100N': ('0603', '100 nF 50 V'),
    'C1U': ('0805', '1 uF 50 V'),
    'C10U': ('1206', '10 uF 50 V'),
}
LANES = {'MCU': 'P1', 'IND': 'L2', 'WIRE': 'L4'}
LOADS = {
    ('N08', 1): (('R10K', 'R100K', 'R47K', 'R8K06', 'C100N'), ('RS485', 'BUCK', 'DRV')),
    ('N08', 2): (('R1K', 'R10', 'R100', 'R100R', 'C470P'), ('ADC', 'SCH', 'PTC')),
    ('N08', 3): (('PNP', 'NPN', 'PFET', 'SM712', 'LED'), ('TVSB',)),
    ('N08', 4): (('REF', 'LDO33', 'C1U', 'C10U', 'R0R1'), ()),
    ('N21', 1): (('IND', 'WIRE'), ('MCU',)),
}
POWER = {
    'L24IN': 1.5, 'F24': 1.5, '24V': 1.0, '5V': 0.8, '5VS': 0.6, '3V3': 0.4, 'SW': 1.2, 'O1': 1.0, 'ISEN': 0.8,
    'NEST': 0.6, 'N24': 0.6, 'N5': 0.6, 'E24': 0.4, 'E5': 0.4, 'S24': 0.4, 'NGND': 0.6, 'A33': 0.4, 'A': 0.4, 'B': 0.4,
}  # fmt: skip
HEAVY = {'PTC', 'SCH', 'TVSB', 'BUCK', 'DRV', 'IND', 'C10U', 'WIRE', 'R0R1'}
MANY = {('BUCK', '7'): 2, ('SCH', '2'): 3, ('TVSB', '2'): 3, ('WIRE', '2'): 2, ('C10U', '2'): 2, ('R0R1', '2'): 2}
FLUSH = ('WIRE',)
WIDTH = {}
OUTLINE = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)]
BARE = [((TOP,), *m, 1.52) for m in MARKS]

FIELD = {n: 'GND' for n in (3, 4, 5, 6)} | {
    7: 'L24IN', 8: 'L24IN', 12: '5V', 13: '3V3', 14: 'NRST', 15: 'SWDIO', 16: 'SWCLK', 17: 'A', 18: 'B', 19: 'TYPE',
    20: 'NEST', 21: 'SIG', 22: 'CAL', 23: 'LOOP', 24: 'O1', 25: '5VS', 26: 'SA', 27: 'SB', 28: 'SZ', 29: 'A33',
    30: 'S1P', 31: 'S1N', 32: 'S2P', 33: 'S2N', 34: 'X1', 35: 'X2', 36: 'NGND', 37: 'VREF', 38: 'TERM',
}  # fmt: skip


def field():
    return FIELD


def piece():
    b = B.Sheet(KIND, sorted(FIELD))
    b.field = FIELD
    # terminals. Right side: feed, bus, output, nest, scale. Lower side: the two reference cells
    xr, yb = 75.75, -55.75
    for y, nets in (
        (40.0, ('L24IN', 'GND', 'X1')),
        (30.0, ('A', 'B', 'GND')),
        (20.0, ('A', 'TERM', 'GND')),
        (10.0, ('O1', 'GND', 'X2')),
        (0.0, ('NEST', 'NGND', 'SIG')),
        (-10.0, ('CAL', 'LOOP', 'NGND')),
        (-20.0, ('5VS', 'GND', 'SA')),
        (-30.0, ('SB', 'SZ', 'GND')),
    ):
        b.add('X', 'WIRE', xr, y, 90, dict(enumerate(nets, 1)))
    for x, nets in (
        (-40.0, ('A33', 'GND', 'S1P')),
        (-30.0, ('S1N', 'GND', 'GND')),
        (0.0, ('A33', 'GND', 'S2P')),
        (10.0, ('S2N', 'GND', 'GND')),
    ):
        b.add('X', 'WIRE', x, yb, 0, dict(enumerate(nets, 1)))
    feed(b, 24.0, 40.0)
    processor(b, -22.0, 8.0)
    bus(b, 52.0, 27.0)
    output(b, 52.0, 11.0)
    nest(b, 26.0, 8.0)
    signals(b, 40.0, -14.0)
    scale(b, 58.0, -30.0)
    cells(b, -16.0, -36.0)
    return b


def feed(b, x, y):
    """24 V in: fuse, diode against wrong polarity, arrester. Then 5.1 V by a converter (as on R1) and 3.3 V."""
    b.pair('F', 'PTC', x + 38.0, y + 2.0, 180, 'L24IN', 'F24')
    b.pair('D', 'SCH', x + 30.0, y + 2.0, 0, '24V', 'F24')  # 1 cathode
    b.pair('D', 'TVSB', x + 30.0, y - 3.0, 0, '24V', 'GND')
    b.pair('C', 'C10U', x + 23.0, y - 2.0, 90, '24V', 'GND')
    b.pair('R', 'R100K', x + 38.0, y - 3.0, 180, '24V', 'FEEDM')
    b.pair('R', 'R10K', x + 38.0, y - 5.0, 0, 'FEEDM', 'GND')
    b.pair('C', 'C100N', x + 38.0, y - 7.0, 0, 'FEEDM', 'GND')
    u = x - 3.0
    b.add('U', 'BUCK', u, y, 0, {1: 'BOOT', 2: '24V', 3: '24V', 4: 'RT', 5: 'FBK', 6: 'SOFT', 7: 'GND', 8: 'SW', 9: 'GND'})
    b.via('GND', *[(u + p, y + q) for p in (-0.75, 0.75) for q in (-1.1, 0.0, 1.1)])
    b.pair('C', 'C10U', u - 5.75, y + 1.25, 270, '24V', 'GND')
    b.pair('C', 'C10U', u - 8.25, y + 1.25, 270, '24V', 'GND')
    b.pair('C', 'C100N', u, y + 4.0, 0, 'BOOT', 'SW')
    b.pair('D', 'SCH', u + 7.5, y + 4.5, 0, 'SW', 'GND')
    b.pair('L', 'IND', u + 9.5, y - 0.75, 0, 'SW', '5V')
    for i in range(3):
        b.pair('C', 'C10U', u + 15.25 + 2.5 * i, y - 1.0, 270, '5V', 'GND')
    b.pair('C', 'C100N', u + 4.25, y - 3.5, 270, 'SOFT', 'GND')
    b.pair('R', 'R100K', u - 5.25, y - 3.5, 0, 'RT', 'GND')  # two side by side: 500 kHz
    b.pair('R', 'R100K', u - 5.25, y - 5.25, 0, 'RT', 'GND')
    b.pair('R', 'R47K', u + 6.0, y - 6.0, 0, 'FBK', '5V')  # 0.75 V x (1 + 47 / 8.06) = 5.12 V
    b.pair('R', 'R8K06', u + 1.25, y - 4.75, 270, 'FBK', 'GND')
    v = u - 22.0
    b.add('U', 'LDO33', v, y, 0, {1: '5V', 2: 'GND', 3: '5V', 5: '3V3'})
    b.pair('C', 'C1U', v - 4.5, y, 90, 'GND', '5V')
    b.pair('C', 'C1U', v + 4.5, y, 90, 'GND', '3V3')
    b.pair('C', 'C10U', v, y - 4.0, 180, 'GND', '3V3')


def processor(b, x, y):
    pins = {4: '3V3', 5: '3V3', 6: '3V3', 7: 'GND', 10: 'NRST', 11: 'NESTM', 12: 'SIGM', 13: 'CALM', 14: 'FEEDM', 15: 'CS1'}
    pins |= {16: 'SCK', 17: 'MISO', 18: 'MOSI', 19: 'ZM', 20: 'CS2', 21: 'RDY1', 22: 'RDY2', 23: 'OM', 24: 'EN24'}
    pins |= {25: 'EN5', 26: 'ONO', 27: 'LP1', 28: 'LP2', 29: 'TXD', 30: 'AM', 31: 'BM', 32: 'RXD', 34: 'DE', 35: 'SWDIO'}
    pins |= {36: 'SWCLK', 47: 'XM1', 48: 'XM2'}
    b.add('U', 'MCU', x, y, 0, pins)
    b.pair('C', 'C100N', x - 8.0, y + 1.0, 180, '3V3', 'GND')
    b.pair('C', 'C1U', x - 8.0, y + 3.5, 180, '3V3', 'GND')
    b.pair('C', 'C100N', x - 8.0, y - 2.0, 180, 'NRST', 'GND')
    b.pair('R', 'R47K', x - 8.0, y + 8.0, 180, 'GND', 'TYPE')
    for i, net in enumerate(('LP1', 'LP2')):
        b.pair('R', 'R1K', x + 10.0, y - 8.0 - 2.0 * i, 0, net, f'{net}A')
        b.pair('D', 'LED', x + 13.5, y - 8.0 - 2.0 * i, 180, 'GND', f'{net}A')
    for i in (1, 2):  # inputs for 24 V: high above 14 V
        b.pair('R', 'R47K', x + 1.0, y + 9.0 + 2.0 * i, 180, f'X{i}', f'XM{i}')
        b.pair('R', 'R8K06', x - 3.0, y + 9.0 + 2.0 * i, 0, 'GND', f'XM{i}')


def bus(b, x, y):
    b.add('U', 'RS485', x, y, 0, {1: 'RXD', 2: 'GND', 3: 'DE', 4: 'TXD', 5: 'GND', 6: 'A', 7: 'B', 8: '3V3'})
    b.pair('C', 'C100N', x, y + 4.0, 0, 'GND', '3V3')
    b.add('D', 'SM712', x + 8.0, y + 1.5, 270, {1: 'A', 2: 'B', 3: 'GND'})
    b.pair('R', 'R100R', x + 8.0, y - 5.0, 0, 'B', 'TERM')


def output(b, x, y):
    """General output 24 V: half of a bridge with its own limits of current and heat. ISEN with 0.1 ohm: 3 V / 10 / 0.1 is above both."""
    b.add('U', 'DRV', x, y, 0, {1: 'GND', 2: 'GND', 3: 'ONO', 4: '3V3', 5: '24V', 6: 'O1', 7: 'ISEN', 9: 'GND'})
    b.via('GND', *[(x + p, y + q) for p in (-0.75, 0.75) for q in (-1.1, 0.0, 1.1)])
    b.pair('R', 'R0R1', x + 7.0, y + 2.5, 0, 'ISEN', 'GND')
    b.line('ISEN', TOP, [(x + 2.65, y + 0.635), (x + 4.4, y + 0.635), (x + 5.54, y + 2.0)], 0.5)
    b.pair('C', 'C10U', x + 7.0, y - 4.0, 0, '24V', 'GND')
    b.pair('C', 'C100N', x + 1.0, y - 4.5, 180, '24V', 'GND')
    b.pair('R', 'R100K', x + 13.0, y - 2.0, 180, 'O1', 'OM')
    b.pair('R', 'R10K', x + 13.0, y - 4.0, 180, 'GND', 'OM')


def nest(b, x, y):
    """Feed of contact 1: 24 V or 5 V, each through a limit of 65 mA made of two PNP. The P transistor keeps 24 V away from the 5 V."""
    for i, (rail, en, out) in enumerate((('24V', 'EN24', 'N24'), ('5V', 'EN5', 'N5'))):
        v = y - 9.0 * i
        e, p, q, g = f'E{out}', f'P{out}', f'Q{out}', f'G{out}'
        b.pair('R', 'R10', x + 1.0, v + 4.0, 180, e, rail)
        b.add('Q', 'PNP', x, v, 0, {1: p, 2: e, 3: out})
        b.add('Q', 'PNP', x - 5.0, v, 0, {1: e, 2: rail, 3: p})
        b.pair('R', 'R100K', x - 5.0, v + 4.0, 180, p, rail)
        b.pair('R', 'R10K', x - 9.5, v + 1.0, 0, q, p)
        b.add('Q', 'NPN', x - 14.0, v, 0, {1: g, 2: 'GND', 3: q})
        b.pair('R', 'R10K', x - 14.0, v + 3.0, 0, en, g)
        b.pair('R', 'R100K', x - 14.0, v - 3.0, 0, 'GND', g)
    b.pair('D', 'SCH', x + 8.0, y + 1.0, 180, 'NEST', 'N24')
    v = y - 9.0
    b.add('Q', 'PFET', x + 7.0, v, 180, {1: 'GN5', 2: 'NEST', 3: 'N5'})
    b.pair('R', 'R100K', x + 7.0, v - 3.5, 0, 'GN5', 'NEST')
    b.add('Q', 'NPN', x, v - 6.0, 0, {1: 'BN5', 2: 'GND', 3: 'GN5'})
    b.pair('R', 'R10K', x - 4.5, v - 5.0, 0, 'EN5', 'BN5')
    b.pair('C', 'C1U', x + 12.5, y - 4.0, 0, 'NEST', 'NGND')
    b.pair('R', 'R100K', x + 13.0, v, 0, 'NEST', 'NESTM')
    b.pair('R', 'R10K', x + 13.0, v - 2.0, 180, 'GND', 'NESTM')
    b.pair('C', 'C100N', x + 13.0, v - 4.0, 180, 'GND', 'NESTM')


def signals(b, x, y):
    """OUT, the current of T1 and the current of the nest, against a reference of 2.5 V. And the wire CAL."""
    b.add(
        'U', 'ADC', x, y, 0,
        {1: 'SCK', 2: 'CS2', 3: 'GND', 4: 'GND', 5: 'GND', 6: 'LOOPF', 7: 'SHF', 8: 'GND', 9: 'VREF', 10: 'NGF', 11: 'SIGF'}
        | {12: 'A33', 13: '3V3', 14: 'RDY2', 15: 'MISO', 16: 'MOSI'},
    )  # fmt: skip
    b.add('U', 'REF', x - 14.0, y - 2.0, 0, {2: 'GND', 3: 'A33', 4: 'A33', 5: 'VREF'})
    b.pair('C', 'C1U', x - 9.0, y - 2.0, 270, 'VREF', 'GND')
    b.pair('C', 'C1U', x - 19.0, y - 2.0, 270, 'A33', 'GND')
    b.pair('C', 'C100N', x, y + 4.5, 0, 'A33', 'GND')
    b.pair('C', 'C100N', x + 0.0, y - 4.5, 0, '3V3', 'GND')
    # OUT: 50 k (twice 100 k) over 47 k. Full scale 5.16 V, load 97 k
    b.pair('R', 'R100K', x + 21.0, y + 14.0, 180, 'SIG', 'SIGD')
    b.pair('R', 'R100K', x + 21.0, y + 12.0, 180, 'SIG', 'SIGD')
    b.pair('R', 'R47K', x + 16.0, y + 13.0, 180, 'NGND', 'SIGD')
    b.pair('R', 'R10K', x + 16.0, y + 11.0, 180, 'SIGD', 'SIGF')
    b.pair('C', 'C100N', x + 11.0, y + 10.0, 180, 'SIGF', 'NGF')
    b.pair('R', 'R10K', x + 11.0, y + 8.0, 180, 'NGND', 'NGF')
    # the same voltage for the processor, fast, up to 30 V
    b.pair('R', 'R100K', x + 21.0, y + 10.0, 180, 'SIG', 'SIGX')
    b.pair('R', 'R100K', x + 21.0, y + 8.0, 0, 'SIGX', 'SIGY')
    b.pair('R', 'R10K', x + 16.0, y + 6.0, 180, 'GND', 'SIGM')
    b.pair('R', 'R10K', x + 21.0, y + 6.0, 180, 'SIGY', 'SIGM')
    # current loop of T1, and current of the nest in its 0 V
    b.pair('R', 'R100R', x + 21.0, y + 3.0, 180, 'LOOP', 'NGND')
    b.pair('R', 'R10K', x + 16.0, y + 2.0, 180, 'LOOP', 'LOOPF')
    b.pair('C', 'C100N', x + 11.0, y + 2.0, 0, 'LOOPF', 'GND')
    b.pair('R', 'R0R1', x + 21.0, y - 0.5, 180, 'NGND', 'GND')
    b.pair('R', 'R10K', x + 11.0, y - 1.0, 180, 'GND', 'SHF')
    # wire CAL: two of 10 k are the pull-up of 5 k
    b.pair('R', 'R100', x + 21.0, y - 4.0, 180, 'CAL', 'CALM')
    b.pair('R', 'R10K', x + 16.0, y - 4.0, 180, 'CALM', '3V3')
    b.pair('R', 'R10K', x + 16.0, y - 6.0, 180, 'CALM', '3V3')


def scale(b, x, y):
    """Glass scale: 5 V behind a fuse, three lines with 1 k and 470 pF: 0.5 us, the shortest step at 200 mm/s takes 5 us."""
    b.pair('F', 'PTC', x + 3.0, y + 5.5, 180, '5VS', '5V')
    b.pair('C', 'C10U', x - 4.0, y + 5.5, 180, '5V', 'GND')
    for i, (a, m) in enumerate((('SA', 'AM'), ('SB', 'BM'), ('SZ', 'ZM'))):
        v = y - 0.0 - 2.0 * i
        b.pair('R', 'R1K', x, v, 180, a, m)
        b.pair('C', 'C470P', x - 5.0, v, 180, m, 'GND')
        b.pair('R', 'R10K', x + 5.0, v, 0, a, '5VS')


def cells(b, x, y):
    """Two bridges on one converter. The bridge supply is also its reference, so its changes cancel."""
    b.add('U', 'LDO33', x - 31.0, y + 2.0, 0, {1: '5V', 2: 'GND', 3: '5V', 5: 'A33'})
    b.pair('C', 'C1U', x - 35.5, y + 2.0, 90, 'GND', '5V')
    b.pair('C', 'C1U', x - 26.5, y + 2.0, 90, 'GND', 'A33')
    b.pair('C', 'C10U', x - 22.0, y + 2.0, 90, 'GND', 'A33')
    b.add(
        'U', 'ADC', x, y, 90,
        {1: 'SCK', 2: 'CS1', 3: 'GND', 4: 'GND', 5: 'GND', 6: 'F2N', 7: 'F2P', 8: 'GND', 9: 'A33', 10: 'F1N', 11: 'F1P'}
        | {12: 'A33', 13: '3V3', 14: 'RDY1', 15: 'MISO', 16: 'MOSI'},
    )  # fmt: skip
    b.pair('C', 'C100N', x - 5.5, y + 1.0, 90, 'GND', 'A33')
    b.pair('C', 'C100N', x - 7.5, y + 1.0, 90, 'GND', '3V3')
    for i, u in ((1, x - 17.0), (2, x + 17.0)):
        b.pair('R', 'R1K', u, y - 7.0, 90, f'S{i}P', f'F{i}P')
        b.pair('R', 'R1K', u + 3.0, y - 7.0, 90, f'S{i}N', f'F{i}N')
        b.pair('C', 'C100N', u + 1.5, y - 3.5, 0, f'F{i}P', f'F{i}N')


def distance(a, b):
    """At most 30 V on this board: IPC-2221B table 6-1 asks for 0.1 mm, the rules for 0.15 mm."""
    return RULE['gap.copper']


def words():
    """What is printed on the board: (text, x, y, size, turn)."""
    out = [('CALIBRATOR C1', -40.0, 40.0, 3.0, 0), ('NOT TESTED', -40.0, 36.0, 1.8, 0)]
    for y, text in (
        (40.0, '+24V  0  X1'), (30.0, 'A  B  0'), (20.0, 'A  T  0'), (10.0, 'OUT  0  X2'), (0.0, '1  2  3'),
        (-10.0, '4  5  2'), (-20.0, '+5V  0  A'), (-30.0, 'B  Z  0'),
    ):  # fmt: skip
        out.append((text, 70.6, y, 1.2, 90))
    for y, text in ((25.0, 'RS485'), (-5.0, 'NEST'), (-25.0, 'SCALE')):
        out.append((text, 67.9, y, 1.2, 90))
    for x, text in ((-40.0, 'E+  E-  S+'), (-30.0, 'S-  0'), (0.0, 'E+  E-  S+'), (10.0, 'S-  0')):
        out.append((text, x, -50.6, 1.1, 0))
    return out + [('981 N', -35.0, -48.2, 1.4, 0), ('49 N', 5.0, -48.2, 1.4, 0)]


MEANING = {
    'GND': '0 V', 'L24IN': '24 V as it comes in', '5V': '5.1 V', '3V3': 'logic', 'NRST': 'reset, low', 'SWDIO': 'program',
    'SWCLK': 'program', 'A': 'RS485 A', 'B': 'RS485 B', 'TYPE': 'type of the board: 47 k to 0 V', 'NEST': 'contact 1, feed',
    'SIG': 'contact 3, OUT', 'CAL': 'contact 4, wire for calibration', 'LOOP': 'contact 5, 4 to 20 mA', 'O1': 'general output',
    '5VS': 'feed of the scale', 'SA': 'scale A', 'SB': 'scale B', 'SZ': 'scale Z', 'A33': 'supply of the cells and of the converters',
    'S1P': 'cell 981 N, signal +', 'S1N': 'cell 981 N, signal -', 'S2P': 'cell 49 N, signal +', 'S2N': 'cell 49 N, signal -',
    'X1': 'input 24 V', 'X2': 'input 24 V', 'NGND': 'contact 2, 0 V behind the shunt', 'VREF': 'reference 2.5 V',
    'TERM': 'closing resistor of the bus',
}  # fmt: skip


def meaning(net):
    return MEANING.get(net, 'empty')
