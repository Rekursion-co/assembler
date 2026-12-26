"""The metal switch I1: one sensor, and its places on the panel.

Two equal coils lie in the board, one on the two upper layers, one on the two lower layers. Metal on one side takes more
inductance from the near coil than from the far one. The processor compares the two frequencies.
Millimetres from the middle of pad 3 on the bottom, x to the right, y up to the coils, seen from the side with the parts.
"""

import csv
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'tools_coil'))
import board as B  # noqa: E402

RULE, W, D, VIA, MARKS, turned, pad_place = B.RULE, B.W, B.D, B.VIA, B.MARKS, B.turned, B.pad_place
LAND, TOP, GROUND, INNER, BOTTOM, ALL = B.LAND, B.TOP, B.GROUND, B.INNER, B.BOTTOM, B.ALL
NAME, TITLE = 'I1', 'METAL SWITCH I1'
HOLES, HOLE = [], (0.6, 0.0)  # no screws. The holes along the tabs are in panel.py

# kind: (land, value). Order numbers and prices stand in parts.csv
KIND = {
    'MCU': ('TSSOP20', 'STM32G030F6P6'),
    'OSC': ('SOT235', 'SN74LVC1GU04DBVR'),
    'MUX': ('SOT236', 'TS5A3159DBVR'),
    'LDO': ('SOT89', 'LR8341A-M33'),
    'PFET': ('SOT23', 'AO3401A'),
    'PNP': ('SOT23', 'MMBT5401'),
    'NPN': ('SOT23', 'MMBT3904'),
    'DSS': ('SOD123', 'B5819W'),
    'TVS': ('SOD123F', 'SMF30A'),
    'WIRE': ('WIRE3', '009296003202906'),
    'LED': ('0603', 'red'),
    'R10': ('0603', '10 ohm'),
    'R100': ('0603', '100 ohm'),
    'R1K': ('0603', '1 k'),
    'R10K': ('0603', '10 k'),
    'R47K': ('0603', '47 k'),
    'R100K': ('0603', '100 k'),
    'C180P': ('0603', '180 pF C0G'),
    'C100N': ('0603', '100 nF 50 V'),
    'C1U': ('0805', '1 uF 50 V'),
}
LANES = {'MCU': 'L2', 'WIRE': 'L4'}
LOADS = {
    ('N08', 1): (('C180P', 'C100N', 'R100', 'R10', 'R1K'), ('LDO',)),
    ('N08', 2): (('R10K', 'R47K', 'R100K', 'LED', 'C1U'), ()),
    ('N08', 3): (('PFET', 'PNP', 'NPN', 'OSC', 'MUX'), ()),
    ('N08', 4): (('DSS', 'TVS'), ()),
    ('N21', 1): (('MCU', 'WIRE'), ()),
}
POWER = {'VIN': 0.4, 'VS': 0.4, '3V3': 0.3, 'OUT': 0.4, 'ES': 0.4, 'VOSC': 0.3, 'XA': 0.25, 'XB': 0.25, 'XO': 0.25}
WIDTH = {}

HALF, LOW, HIGH = 7.0, -25.0, 17.5
OUTLINE = [(-HALF, LOW), (HALF, LOW), (HALF, HIGH), (-HALF, HIGH)]
COIL = {r['coil'] + r['layer']: r for r in csv.DictReader(open(HERE / 'coil.csv', encoding='utf-8'))}
CY = 12.0  # middle of the coils
BARE = [(ALL, 0.0, CY, 5.2)]  # round places without poured copper: layers, x, y, radius
STUBS = ('SWDIO', 'GND', 'VIN', 'SWCLK', 'OUT')  # tracks through the tab at the wires, from left to right
STUB_X = (-2.4, -1.2, 0.0, 1.2, 2.4)
TABS = [(0.0, LOW, 0, 6), (0.0, HIGH, 0, 4)]  # middle on the edge, 0: edge along x, number of holes
WINDOWS = [(-66.5, 8.0, 63.5, 54.5), (-66.5, -54.5, 63.5, -8.0)]  # cut out of the panel except pieces and tabs
SPOTS = {'lever': (-2.0, -3.5, 2.0, 3.5), 'nozzle': (-2.0, 3.5, 2.0, 7.5)}
SHARED = {'GND': 'GND', 'VIN': '24V', 'SWCLK': 'SWCLK'}  # one net for the whole panel. All others belong to one piece


def piece():
    b = B.Sheet(KIND)
    B.nest(b, ('VIN', 'GND', 'OUT', 'CAL', ''))
    # supply: wrong polarity stops at the diode, surges at the arrester
    b.add('X', 'WIRE', 0.0, -21.25, 0, {1: 'VIN', 2: 'GND', 3: 'OUT'})
    b.pair('D', 'DSS', -5.6, -19.45, 90, 'VS', 'VIN')  # 1 cathode
    b.pair('D', 'TVS', 5.6, -19.38, 90, 'VS', 'GND')
    b.pair('C', 'C1U', 5.6, -23.1, 90, 'VS', 'GND')
    b.add('U', 'LDO', -4.0, -13.6, 0, {1: 'GND', 2: 'VS', 3: '3V3', 4: 'VS'})
    b.pair('C', 'C1U', -5.6, -23.1, 90, '3V3', 'GND')
    # processor
    b.add(
        'U',
        'MCU',
        0.0,
        -7.2,
        0,
        {4: '3V3', 5: 'GND', 6: 'NRST', 7: 'LEDP', 8: 'SNS', 9: 'CALM', 11: 'OSCN', 12: 'SEL', 13: 'YOUT', 14: 'ONP'}
        | {18: 'SWDIO', 19: 'SWCLK'},
    )
    b.pair('C', 'C100N', -5.5, -5.8, 270, '3V3', 'GND')
    b.pair('C', 'C100N', -5.5, -8.4, 270, 'NRST', 'GND')
    # oscillator: the inverter always runs, the switch joins one coil after the other
    b.add('U', 'OSC', -4.4, 5.6, 180, {2: 'XI', 3: 'GND', 4: 'YOUT', 5: 'VOSC'})
    b.add('U', 'MUX', 4.4, 5.6, 180, {1: 'XA', 2: 'GND', 3: 'XB', 4: 'XO', 5: '3V3', 6: 'SEL'})
    b.pair('C', 'C180P', -4.4, 3.1, 180, 'XI', 'GND')
    b.pair('R', 'R100', -4.4, 1.9, 180, 'XO', 'YOUT')
    b.pair('C', 'C180P', -4.4, 0.7, 180, 'XO', 'GND')
    b.pair('C', 'C100N', 4.4, 3.1, 0, 'VOSC', 'GND')
    b.add('Q', 'PFET', 4.4, 0.7, 180, {1: 'OSCN', 2: '3V3', 3: 'VOSC'})
    b.pair('R', 'R100K', 4.4, -1.8, 0, 'OSCN', '3V3')
    b.pair('C', 'C100N', 4.4, -3.0, 0, 'GND', '3V3')
    # output: PNP to 24 V. The second PNP takes the base away above 65 mA
    b.add('Q', 'NPN', -4.4, -2.0, 0, {1: 'BN', 2: 'GND', 3: 'CN'})
    b.add('Q', 'PNP', 0.4, -12.75, 90, {1: 'BP', 2: 'ES', 3: 'OUT'})
    b.add('Q', 'PNP', 3.6, -12.75, 90, {1: 'ES', 2: 'VS', 3: 'BP'})
    b.pair('R', 'R10', 6.0, -12.75, 90, 'VS', 'ES')
    b.pair('R', 'R100K', -0.9, -15.75, 90, 'VS', 'BP')
    b.pair('R', 'R10K', 0.4, -15.75, 90, 'BP', 'CN')
    b.pair('R', 'R10K', 1.7, -15.75, 90, 'ONP', 'BN')
    b.pair('R', 'R100K', 3.0, -15.75, 90, 'GND', 'BN')
    b.pair('R', 'R100K', 4.3, -15.75, 90, 'OUT', 'SNS')
    b.pair('R', 'R10K', 5.6, -15.75, 90, 'GND', 'SNS')
    # calibration wire and lamp
    b.pair('R', 'R100', 5.5, -8.4, 90, 'CAL', 'CALM')
    b.pair('R', 'R47K', 5.5, -5.8, 90, 'CALM', '3V3')
    b.pair('R', 'R1K', -5.3, -10.5, 0, 'LEDA', 'LEDP')
    b.pair('D', 'LED', 5.3, -10.5, 180, 'GND', 'LEDA')  # 1 cathode
    coils(b)
    return b


def coils(b):
    """Upper coil on the layers 1 and 2 from XI to XA, lower coil on 3 and 4 from XB to XI."""
    low, seen = CY - 4.95, set()
    for coil, layers, hole, ends in (
        ('upper', (TOP, GROUND), -0.4, ((-1.2, 'XI'), (0.0, 'XA'))),
        ('lower', (BOTTOM, INNER), 0.4, ((-1.2, 'XI'), (1.2, 'XB'))),
    ):
        for layer, way, (x, end) in zip(layers, (1, -1), ends):
            r = COIL[f'{coil}{layer + 1}']
            inner, turns = float(r['inner_mm']), int(r['turns'])
            # the copper of a coil is a net of its own that touches both of its ends
            a, z = b.coil(f'~{coil}', layer, 0.0, CY, inner, turns, float(r['pitch_mm']), float(r['track_mm']), way)
            b.line(f'~{coil}', layer, [a, (hole, CY)], 0.2)
            b.line(end, layer, [z, (x, low)], 0.2)
            if (end, x) not in seen:
                b.via(end, (x, low))
                seen.add((end, x))
        b.via(f'~{coil}', (hole, CY))


def places():
    """Two rows of eight. The ends with the wires face the rail in the middle."""
    rows = [(1, 35.0, 0), (2, -35.0, 180)]
    return [(round(-57.5 + 16.0 * k, 3), y, turn) for _, y, turn in rows for k in range(8)]


def stub(x, frame=False):
    """Ends of a track through the tab at the wires: inside the piece, or in the frame of the panel."""
    return (x, LOW - 2.8) if frame else (x, LOW + 0.75)


def field():
    """Test pad -> net. Every sensor has its own SWDIO and OUT."""
    out = {n: 'GND' for n in (3, 4, 5, 6)} | {7: '24V', 8: '24V', 16: 'SWCLK'}
    n = len(places())
    return out | {21 + i: f'SWDIO_{i + 1}' for i in range(n)} | {21 + n + i: f'OUT_{i + 1}' for i in range(n)}


def distance(a, b):
    """At most 30 V on this board: IPC-2221B table 6-1 asks for 0.1 mm, the rules for 0.15 mm. A coil touches its ends."""
    ends = {'~upper': ('XI', 'XA'), '~lower': ('XI', 'XB')}
    for n, m in ((a, b), (b, a)):
        if m.split('_')[0] in ends.get(n.split('_')[0], ()):
            return 0.0
    return RULE['gap.copper']


def words():
    """What is printed on the panel: (text, x, y, size, turn)."""
    out = [(f'{TITLE}   NOT TESTED   NOT FOR SAFETY', -10.0, 57.6, 2.2, 0)]
    for i, (x, y, turn) in enumerate(places(), 1):
        for text, u, v, size in (('I1', -5.2, 14.8, 1.6), ('+', -4.0, -17.15, 0.8), ('0', 0.0, -17.15, 0.8), ('S', 3.6, -17.15, 0.8)):
            a, b = turned(u, v, turn)
            out.append((text, x + a, y + b, size, turn))
        out.append((str(i), x, 55.6 if y > 0 else -55.6, 1.2, 0))
    return out


def meaning(net):
    if not net:
        return 'empty'
    fixed = {'GND': '0 V', '24V': '24 V for all sensors of the panel', 'SWCLK': 'program, shared by all sensors'}
    if net in fixed:
        return fixed[net]
    what, i = net.split('_')
    return {'SWDIO': 'program', 'OUT': 'output, 24 V when metal is near'}[what] + f', sensor {i}'
