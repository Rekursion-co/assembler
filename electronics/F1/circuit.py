"""The force button F1: one sensor, and its places on the panel.

A cap of copper alloy stands over the round head of the board. The force bends its plate towards two coils on the layers
1 and 2: one under the middle, one under the rim. The processor compares their frequencies.
Millimetres from the middle of pad 3 on the bottom, x to the right, y up to the head, seen from the side with the parts.
"""

import csv
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'tools_coil'))
import board as B  # noqa: E402

RULE, W, D, VIA, MARKS, turned, pad_place = B.RULE, B.W, B.D, B.VIA, B.MARKS, B.turned, B.pad_place
TOP, GROUND, INNER, BOTTOM, ALL = B.TOP, B.GROUND, B.INNER, B.BOTTOM, B.ALL
NAME, TITLE = 'F1', 'FORCE BUTTON F1'
HOLES, HOLE = [], (0.6, 0.0)  # no screws. The holes along the tabs are in panel.py
METAL = list(csv.DictReader(open(HERE / 'metal.csv', encoding='utf-8')))[0]
COIL = {r['coil'] + r['layer']: r for r in csv.DictReader(open(HERE / 'coil.csv', encoding='utf-8'))}
RIM = float(METAL['ring_out_mm'])
LAND = B.LAND
assert LAND['CAP'][1] == RIM

# kind: (land, value). Order numbers and prices stand in parts.csv
KIND = {
    'MCU': ('TSSOP20', 'STM32G030F6P6'),
    'OSC': ('SOT235', 'SN74LVC1GU04DBVR'),
    'MUX': ('SOT236', 'TS5A3159DBVR'),
    'AMP': ('SOT235', 'TLV9301IDBVR'),
    'LDO': ('SOT89', 'LR8341A-M33'),
    'PFET': ('SOT23', 'AO3401A'),
    'PREV': ('SOT23', 'LBSS84'),
    'ZEN': ('SOD123', 'BZT52C15'),
    'TVS': ('SOD123F', 'SMF30A'),
    'WIRE': ('WIRE3', '009296003202906'),
    'CAP': ('CAP', 'cap F1, CuNi2SiCr'),
    'LED': ('0603', 'red'),
    'R100': ('0603', '100 ohm'),
    'R1K': ('0603', '1 k'),
    'R5K1': ('0603', '5.1 k'),
    'R10K': ('0603', '10 k'),
    'R47K': ('0603', '47 k'),
    'R100K': ('0603', '100 k'),
    'C470P': ('0603', '470 pF C0G 1 %'),
    'C100N': ('0603', '100 nF 50 V'),
    'C1U': ('0805', '1 uF 50 V'),
}
LANES = {'MCU': 'L2', 'WIRE': 'L4', 'CAP': 'P1'}
LOADS = {
    ('N08', 1): (('C470P', 'C100N', 'R100', 'R10K', 'R5K1'), ('LDO',)),
    ('N08', 2): (('R1K', 'R47K', 'R100K', 'LED', 'C1U'), ()),
    ('N08', 3): (('PFET', 'PREV', 'AMP', 'OSC', 'MUX'), ()),
    ('N08', 4): (('ZEN', 'TVS'), ()),
    ('N21', 1): (('MCU', 'WIRE'), ('CAP',)),
}
POWER = {'VIN': 0.4, 'VS': 0.4, '3V3': 0.3, 'OUT': 0.3, 'VOSC': 0.3, 'XA': 0.25, 'XB': 0.25, 'XO': 0.25}
WIDTH = {}
CAPS = ('CAP',)  # stands over the edge of the board

HALF, LOW, HIGH = 9.0, -19.0, 5.0
CY, HEAD, NECK = 15.0, 7.7, 3.0  # middle and radius of the head, half the width of the neck
_a = math.asin(NECK / HEAD)
OUTLINE = [(-HALF, LOW), (HALF, LOW), (HALF, HIGH), (NECK, HIGH)]
OUTLINE += [
    (round(HEAD * math.sin(t), 4), round(CY - HEAD * math.cos(t), 4))
    for t in (_a + (2 * math.pi - 2 * _a) * i / 72 for i in range(73))
]
OUTLINE += [(-NECK, HIGH), (-HALF, HIGH)]
BARE = [((TOP, GROUND, INNER), 0.0, CY, 8.4)]  # on layer 4 the poured 0 V shields the coils from below
STUBS = ('SWDIO', 'GND', 'VIN', 'SWCLK', 'OUT')
STUB_X = (-2.4, -1.2, 0.0, 1.2, 2.4)
# middle on the edge, direction of the edge, number of holes. The tabs at the sides join neighbours
TABS = [(0.0, LOW, 0, 6), (-HALF, 0.0, 90, 4), (HALF, 0.0, 90, 4)]
WINDOWS = [(-66.5, 8.0, 65.5, 55.0), (-66.5, -55.0, 65.5, -8.0)]
SPOTS = {'lever': (-2.0, -3.5, 2.0, 3.5)}
SHARED = {'GND': 'GND', 'VIN': '5V', 'SWCLK': 'SWCLK'}


def piece():
    b = B.Sheet(KIND)
    B.nest(b, ('VIN', 'GND', 'OUT', 'CAL', ''))
    b.add('M', 'CAP', 0.0, CY, 0, {})
    # supply: the P transistor stops wrong polarity and drops 0.1 V, a diode would drop 0.4 V
    b.add('X', 'WIRE', 0.0, -15.25, 0, {1: 'VIN', 2: 'GND', 3: 'OUT'})
    b.add('Q', 'PREV', -6.6, -17.0, 0, {1: 'GP', 2: 'VS', 3: 'VIN'})
    b.pair('D', 'ZEN', -7.5, -13.2, 90, 'VS', 'GP')  # 1 cathode
    b.pair('R', 'R100K', -5.7, -13.2, 90, 'GND', 'GP')
    b.pair('D', 'TVS', 7.5, -14.0, 90, 'VS', 'GND')
    b.pair('C', 'C1U', 5.6, -13.3, 90, 'VS', 'GND')
    b.add('U', 'LDO', -5.9, -6.6, 0, {1: 'GND', 2: 'VS', 3: '3V3', 4: 'VS'})
    b.pair('C', 'C1U', -7.0, -9.95, 0, '3V3', 'GND')
    b.pair('C', 'C1U', -4.0, -9.95, 180, 'VS', 'GND')
    # processor
    b.add(
        'U',
        'MCU',
        -5.35,
        0.9,
        90,
        {4: '3V3', 5: 'GND', 6: 'NRST', 7: 'LEDP', 9: 'CALM', 11: 'OSCN', 12: 'SEL', 13: 'YOUT', 14: 'PWM'}
        | {18: 'SWDIO', 19: 'SWCLK'},
    )
    b.pair('C', 'C100N', -7.1, -3.4, 0, '3V3', 'GND')
    b.pair('C', 'C100N', -4.4, -3.4, 180, 'NRST', 'GND')
    # oscillator: the inverter always runs, the switch joins one coil after the other
    b.add('U', 'OSC', 3.7, 2.6, 90, {2: 'XI', 3: 'GND', 4: 'YOUT', 5: 'VOSC'})
    b.add('U', 'MUX', 6.9, 2.6, 90, {1: 'XA', 2: 'GND', 3: 'XB', 4: 'XO', 5: '3V3', 6: 'SEL'})
    b.pair('C', 'C470P', 3.5, 0.1, 0, 'XI', 'GND')
    b.pair('C', 'C470P', 6.9, 0.1, 180, 'XO', 'GND')
    b.pair('R', 'R100', 3.5, -1.1, 0, 'YOUT', 'XO')
    b.pair('C', 'C100N', 6.9, -1.1, 180, 'VOSC', 'GND')
    b.pair('R', 'R100K', 3.5, -2.3, 0, 'OSCN', '3V3')
    b.pair('C', 'C100N', 6.9, -2.3, 0, '3V3', 'GND')
    b.add('Q', 'PFET', 6.0, -5.2, 0, {1: 'OSCN', 2: '3V3', 3: 'VOSC'})
    # output: the pulses are smoothed twice and made 1.51 times larger
    b.add('U', 'AMP', 0.6, -6.0, 0, {1: 'DRV', 2: 'GND', 3: 'SM2', 4: 'FB', 5: 'VS'})
    for (kind, one, two), (x, y) in zip(
        (
            ('R10K', 'PWM', 'SM1'), ('C100N', 'SM1', 'GND'), ('R10K', 'SM1', 'SM2'), ('C100N', 'SM2', 'GND'),
            ('R10K', 'GND', 'FB'), ('R5K1', 'FB', 'DRV'), ('R100', 'DRV', 'OUT'), ('C100N', 'VS', 'GND'),
            ('R100', 'CAL', 'CALM'), ('R47K', 'CALM', '3V3'), ('R1K', 'LEDP', 'LEDA'), ('LED', 'GND', 'LEDA'),
        ),
        [(-1.1 + 2.65 * i, y) for y in (-8.3, -9.5, -10.7) for i in range(4)],
    ):  # fmt: skip
        b.pair(kind[0] if kind != 'LED' else 'D', kind, round(x, 3), y, 0, one, two)
    coils(b)
    return b


def ring(r, deg):
    a = math.radians(deg)
    return round(r * math.cos(a), 4), round(CY + r * math.sin(a), 4)


def coils(b):
    """The coil for the force from XI (layer 1) to XA (layer 2), the coil at the rim from XI (layer 1) to XB (layer 2)."""

    def spiral(coil, layer, way, at):
        r = COIL[f'{coil}{layer + 1}']
        return b.coil(
            f'~{coil}', layer, 0.0, CY, float(r['inner_mm']), int(r['turns']), float(r['pitch_mm']),
            float(r['track_mm']), way, at,
        )  # fmt: skip

    low = 6.4
    # force: joined in the middle. Its ends go down through holes between the coils and leave on layer 3
    b.via('~force', (0.0, CY))
    for layer, way, net, deg, x in ((TOP, -1, 'XI', -100.0, -1.8), (GROUND, 1, 'XA', -80.0, 0.6)):
        a, z = spiral('force', layer, way, -90.0)
        b.line('~force', layer, [a, (0.0, CY)], 0.2)
        spot = ring(4.11, deg)
        b.line(net, layer, [z, spot], 0.15)
        b.via(net, spot)
        b.line(net, INNER, [spot, (x, low)], 0.25)
        b.via(net, (x, low))
    # rim: joined between the coils, its ends leave on their own layers
    joint = ring(4.11, -117.0)
    b.via('~rim', joint)
    for layer, way, net, x in ((TOP, -1, 'XI', -1.8), (GROUND, 1, 'XB', -0.6)):
        a, z = spiral('rim', layer, way, -115.0)
        b.line('~rim', layer, [a, joint], 0.15)
        b.line(net, layer, [z, (x, low)], 0.2)
    b.via('XB', (-0.6, low))
    # three pads under the tabs of the cap, each with a hole to the shield on layer 4
    r0, r1, half = float(METAL['tab_r_mm']), float(METAL['tab_out_mm']), float(METAL['tab_deg']) / 2
    for i, deg in enumerate(METAL['tabs_deg'].split()):
        deg = float(deg)
        arc = [deg - half + 2 * half * k / 8 for k in range(9)]
        b.extra.append((f'M1p{i + 1}', '1', 'GND', ('p', [ring(r0, t) for t in arc] + [ring(r1, t) for t in arc[::-1]])))
        for side in (-1, 1):
            spot = ring(6.85, deg + side * (half + 5.5))
            b.line('GND', TOP, [ring(6.85, deg + side * (half - 2)), spot], 0.3)
            b.via('GND', spot)


def places():
    """Two rows of six. The ends with the wires face the rail in the middle."""
    return [(round(-54.6 + 21.6 * k, 3), y, turn) for y, turn in ((29.0, 0), (-29.0, 180)) for k in range(6)]


def stub(x, frame=False):
    """Ends of a track through the tab at the wires: inside the piece, or in the frame of the panel."""
    return (x, LOW - 2.8) if frame else (x, LOW + 0.75)


def field():
    """Test pad -> net. Every sensor has its own SWDIO and OUT."""
    out = {n: 'GND' for n in (3, 4, 5, 6)} | {12: '5V', 16: 'SWCLK'}
    n = len(places())
    return out | {21 + i: f'SWDIO_{i + 1}' for i in range(n)} | {21 + n + i: f'OUT_{i + 1}' for i in range(n)}


def distance(a, b):
    """5 V on this board, 24 V in the nest: IPC-2221B table 6-1 asks for 0.1 mm, the rules for 0.15 mm. A coil touches its ends."""
    ends = {'~force': ('XI', 'XA'), '~rim': ('XI', 'XB')}
    for n, m in ((a, b), (b, a)):
        if m.split('_')[0] in ends.get(n.split('_')[0], ()):
            return 0.0
    return RULE['gap.copper']


def words():
    """What is printed on the panel: (text, x, y, size, turn)."""
    out = [(f'{TITLE}   NOT TESTED   NOT FOR SAFETY', 0.0, 0.0, 2.2, 0)]
    for i, (x, y, turn) in enumerate(places(), 1):
        for text, u, v, size in (('F1', 0.0, -3.0, 1.2), ('+', -5.0, -11.4, 0.8), ('0', 0.0, -11.35, 0.5), ('S', 4.6, -11.4, 0.8)):
            a, b = turned(u, v, turn)
            out.append((text, x + a, y + b, size, turn))
        out.append((str(i), x, 57.0 if y > 0 else -57.0, 1.2, 0))
    return out


def meaning(net):
    if not net:
        return 'empty'
    fixed = {'GND': '0 V', '5V': '5 V for all sensors of the panel', 'SWCLK': 'program, shared by all sensors'}
    if net in fixed:
        return fixed[net]
    what, i = net.split('_')
    return {'SWDIO': 'program', 'OUT': 'output, 0.5 to 4.5 V'}[what] + f', sensor {i}'


def draw(kind, x, y, turn, paint):
    """The cap in the picture."""
    if kind != 'CAP':
        return False
    import shapely.geometry as G

    slot = float(METAL['slot_mm']) / 2
    ring_ = G.Point(x, y).buffer(RIM / 2, 48)
    u, v = turned(0, -RIM / 2, turn)
    paint(ring_, (196, 148, 92))
    paint(G.box(x - slot, min(y + v, y + v * 0.84), x + slot, max(y + v, y + v * 0.84)), (150, 108, 64))
    paint(G.Point(x, y).buffer(float(METAL['bore_mm']) / 2, 48), (206, 160, 104))
    paint(G.Point(x, y).buffer(float(METAL['button_mm']) / 2, 48), (226, 184, 130))
    return True
