"""The circuit that the drive boards A15 and M36 share: processor, driver, three half bridges, two current amplifiers, a trip that works without the program, 3.3 V.

Only outline, wires, supply and Hall sensors differ. The layouts, the panel and the lists come from ../tools_light, whose frame is used here: mm, x along the board from the tab, y across.
Each half bridge, its shunt and its copper areas have the same place to each other on every board: power(u, x) says where.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tools_light')]
import kit  # noqa: E402

rows = kit.rows


def qfn16():
    out = []
    for i in range(16):
        side, k = divmod(i, 4)
        s = -0.75 + 0.5 * k
        x, y, w, h = ((-1.5, -s, 0.7, 0.28), (s, -1.5, 0.28, 0.7), (1.5, s, 0.7, 0.28), (-s, 1.5, 0.28, 0.7))[side]
        out.append((str(i + 1), x, y, w, h))
    return [*out, ('17', 0, 0, 1.6, 1.6)]


def pair33():
    """N and P transistor in one package of 3.3 x 3.3 mm (PDFN3x3-8L-D). 1 S and 2 G of the N, 3 S and 4 G of the P, 7 its drain N, 5 its drain P."""
    out = [(str(i + 1), -0.975 + 0.65 * i, -1.5, 0.45, 0.7) for i in range(4)]
    return [*out, ('5', 0.725, 0.625, 1.15, 2.45), ('7', -0.725, 0.625, 1.15, 2.45)]


kit.LAND |= {'QFN-16': (qfn16(), (3.0, 3.0)), 'PDFN-8': (pair33(), (3.1, 3.3))}

SHOP = HERE / 'shop.csv'  # one list of parts and prices for both boards
DAY, WORD = '2026-12-31', 'board'
FET = 4.4  # mm from one half bridge to the next
VALUE = {
    'R1': 'SHUNT', 'R2': 'SHUNT',
    **{f'R{i}': 'R1K' for i in (3, 4, 5, 6, 11, 13, 17)}, **{f'R{i}': 'R10K' for i in (7, 8, 9, 10, 14, 16, 18)}, 'R12': 'R750',
    'C1': 'CBULK', 'C2': 'CBULK', 'C3': 'CBULK', 'C4': 'C1U', 'C5': 'C1U', 'C6': 'C100N', 'C7': 'C100N', 'C8': 'C100N', 'C9': 'C100N',
}  # fmt: skip
SHAPE = {'R1': '1206', 'R2': '1206', 'C1': '1206', 'C2': '1206', 'C3': '1206'}
NAMES = 'ABC'


def two(u, ref, a, b, kind, shape='0402', at=(None, None, 0)):
    u.add(ref, kind, shape, *at, p1=a, p2=b)


def out24(u, ref, series, pin, wire, plus='VM'):
    """An output of 24 V: two transistors with their resistors inside switch the plus side to the wire. 2.2 kOhm keep a short circuit cool."""
    u.add(ref, 'NPNP', 'SOT-363', p1='GND', p2=pin, p3=f'{ref}O', p4=plus, p5=f'{ref}B', p6=f'{ref}B')
    two(u, series, f'{ref}O', wire, 'R2K2', '1206')


def power(u, x, ys):
    """Three half bridges in a column at x. The wires of the motor lie on the +x side, the driver on the other. Copper areas carry the current, fixed holes take it to the planes."""
    for i, (n, y) in enumerate(zip(NAMES, ys)):
        source = f'S{n}' if i < 2 else 'GND'
        u.add(f'Q{i + 1}', 'PAIR', 'PDFN-8', x, y, 270, p1=source, p2=f'LO{n}', p3='VM', p4=f'HO{n}', p5=f'P{n}', p7=f'P{n}')
        u.bare.append((f'P{n}', 0, ('r', x + 3.6, y, 1.1, 1.2)))
        u.pours.append((f'P{n}', 0, ('r', x + 2.1, y, 2.6, 1.3)))
        u.pours.append(('VM', 0, ('r', x - 2.825, y - 0.325, 1.675, 0.225)))
        u.keep.append(kit.G.box(x - 9.4, y - 1.2, x - 2, y + 0.55))  # the way of the two gate wires
        u.stitch += [('VM', x - 4.1, y - 0.35), ('VM', x - 3.2, y - 0.35)]
        if i < 2:
            two(u, f'R{i + 1}', source, 'GND', 'SHUNT', '1206', (x - 5.1, y + 1.55, 180))
            u.pours.append((source, 0, ('r', x - 2.6, y + 1.425, 1.45, 0.625)))
            u.pours.append(('GND', 0, ('r', x - 7.0, y + 1.55, 0.9, 0.9)))
            u.stitch += [('GND', x - 7.5, y + 1.95), ('GND', x - 7.5, y + 1.15)]
        else:
            u.pours.append(('GND', 0, ('r', x - 2.8, y + 1.425, 1.65, 0.625)))
            u.stitch += [('GND', x - 4.0, y + 1.6), ('GND', x - 3.1, y + 1.6), ('GND', x - 2.2, y + 1.6)]


def common(u, at, pins, ys, x):
    """at: places that are fixed, ref: (x, y, turn). pins: what the free pins of the processor do on this board."""
    spot = lambda ref: at.get(ref, (None, None, 0))  # noqa: E731
    power(u, x, ys)
    u.add('U1', 'MCU', 'QFN-28', *spot('U1'), p1='BK', p3='V33', p4='GND', p6='IA', p7='IB', p8='HA', p9='HB', p13='LINA', p14='LINB', p15='LINC', p16='HINA', p23='HINB', p26='HINC', p20='SWDIO', p21='SWCLK', p19='VMM', **pins)  # fmt: skip
    u.add('U2', 'DRIVER', 'QFN-16', *spot('U2'), p1='HINA', p2='LINC', p3='LINB', p4='LINA', p5='V5', p6='VM', p7='VM', p8='HOA', p9='LOA', p10='HOB', p11='LOB', p12='HOC', p13='LOC', p14='GND', p15='HINC', p16='HINB', p17='GND')  # fmt: skip
    x, y, _ = at['U2']
    u.stitch += [('GND', x - 0.4, y - 0.4), ('GND', x + 0.4, y + 0.4)]  # its heat goes into the areas inside
    u.pours.append(('GND', 0, ('r', x + 0.25, y + 1.0, 0.14, 0.3)))
    u.add('U3', 'LDO', 'SOT-23', *spot('U3'), p1='GND', p2='V33', p3='V5')
    u.add('U4', 'OPAMP', 'MSOP-8', *spot('U4'), p1='IA', p2='NA', p3='PLA', p4='GND', p5='PLB', p6='NB', p7='IB', p8='V33')
    u.add('U5', 'COMP', 'SOT-23-5', *spot('U5'), p1='TRIP', p2='GND', p3='MOST', p4='BK', p5='V33')
    u.add('D2', 'ORD', 'SOT-23', *spot('D2'), p1='IA', p2='IB', p3='MOST')
    nets = {
        'R3': ('SA', 'PLA'), 'R4': ('GND', 'NA'), 'R5': ('SB', 'PLB'), 'R6': ('GND', 'NB'),
        'R7': ('PLA', 'VREF'), 'R8': ('NA', 'IA'), 'R9': ('PLB', 'VREF'), 'R10': ('NB', 'IB'),
        'R11': ('V33', 'TRIP'), 'R12': ('TRIP', 'VREF'), 'R13': ('VREF', 'GND'),
        'R14': ('MOST', 'GND'), 'R16': ('VM', 'VMA'), 'R18': ('VMA', 'VMM'), 'R17': ('VMM', 'GND'),  # 1/21, fast enough for the converter without a capacitor
        'C1': ('VM', 'GND'), 'C2': ('VM', 'GND'), 'C3': ('VM', 'GND'), 'C4': ('V5', 'GND'), 'C5': ('V33', 'GND'),
        'C6': ('V33', 'GND'), 'C7': ('V33', 'GND'), 'C8': ('VM', 'GND'), 'C9': ('VREF', 'GND'),
    }  # fmt: skip
    for ref, (a, b) in nets.items():
        two(u, ref, a, b, VALUE[ref], SHAPE.get(ref, '0402'), spot(ref))
    u.air = {'U1': 0.8, 'U2': 0.5, 'U4': 0.2}


NEAR = [
    ('U4', '1', 'U1', '6', 0.5), ('U4', '7', 'U1', '7', 0.5),
    ('C6', '1', 'U1', '3', 3), ('C6', '2', 'U1', '4', 3), ('C7', '1', 'U4', '8', 2), ('C8', '1', 'U2', '7', 3), ('C4', '1', 'U2', '5', 2), ('C5', '1', 'U3', '2', 2),
    ('R3', '1', 'R1', '1', 2), ('R4', '1', 'R1', '2', 2), ('R5', '1', 'R2', '1', 2), ('R6', '1', 'R2', '2', 2), ('R8', '1', 'U4', '2', 1), ('R10', '1', 'U4', '6', 1),
    ('C9', '1', 'R13', '1', 1), ('R17', '1', 'U1', '19', 1),
]  # fmt: skip
WIDE = {'V33': 0.3, 'V5': 0.4, 'P24': 0.8, 'VF': 0.8, **{f'{a}O{n}': 0.25 for a in 'HL' for n in NAMES}, **{f'P{n}': 1.2 for n in NAMES}, 'SA': 0.3, 'SB': 0.3}


def keep(u, more=0.2):
    """Where no loose part may stand: copper areas and pads for wires."""
    u.keep += [kit.r1.poly(sh).buffer(more, join_style=2) for _, q, sh in [*u.pours, *u.bare] if q == 0]
    u.keep += [kit.G.Point(x, y).buffer(0.45) for _, x, y in u.stitch]


def nest(u, variants, high):
    """Places for the fixture in which a motor learns its Hall sensors: the round pads below the board, seen from above."""
    out = []
    for v in variants:
        out += [[v, f'pad {n}', round(x, 2), round(y, 2), 0, 'round pad of 1.6 mm on the lower side, frame of circuit.py'] for x, y, n in u.nest]
        x = u.cut if v in u.short else 0
        out += [[v, 'corner_low', x, 0, 0, 'corner of the board'], [v, 'corner_high', u.w, u.d, high, 'the corner across, top of the highest part']]
    return out
