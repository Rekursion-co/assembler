"""The circuit of the rail board R1: which part, where it stands and which net each pin is on. All parts on top.

Millimetres from the middle of the board, seen from the side with the parts, y up. Turns are counted anticlockwise.
Layers: 0 top, 1 whole plane of 0 V, 2 supplies in zones, 3 bottom.
"""

import csv, pathlib

from plugs import PLUGS

HERE = pathlib.Path(__file__).resolve().parent
RULE = {r['name']: r['value'] for r in csv.DictReader(open(HERE.parent / 'rules.csv', encoding='utf-8'))}
W, D = float(RULE['board.x']), float(RULE['board.y'])


def pair(d, w, h):
    return [('1', -d / 2, 0, w, h), ('2', d / 2, 0, w, h)]


def rows(n, pitch, x, w, h, first=1):
    """Pins on two sides, 1 at the top left, counted anticlockwise."""
    k, top = n // 2, (n // 2 - 1) * pitch / 2
    out = [(str(i + 1), -x, top - i * pitch, w, h) for i in range(k)]
    return out + [(str(k + i + 1), x, i * pitch - top, w, h) for i in range(k)]


def lqfp48():
    out = []
    for i in range(48):
        side, k = divmod(i, 12)
        s = -2.75 + 0.5 * k
        x, y, w, h = ((-4.25, -s, 1.2, 0.3), (s, -4.25, 0.3, 1.2), (4.25, s, 1.2, 0.3), (-s, 4.25, 0.3, 1.2))[side]
        out.append((str(i + 1), x, y, w, h))
    return out


def socket(n):
    """Upright socket for the oven, 3.0 mm pitch, two rows of n. Pin 1 below on the right, pin n + 1 across from it."""
    a = 3.0 * (n - 1)
    out = [(str(i + 1), a / 2 - 3.0 * i, -4.7, 1.27, 2.54) for i in range(n)]
    out += [(str(n + i + 1), a / 2 - 3.0 * i, 4.7, 1.27, 2.54) for i in range(n)]
    return out + [('T1', -a / 2 - 3.9, 0, 3.4, 1.65), ('T2', a / 2 + 3.9, 0, 3.4, 1.65)]


SOT23 = [('1', -0.95, -1.0, 0.8, 0.9), ('2', 0.95, -1.0, 0.8, 0.9), ('3', 0, 1.0, 0.8, 0.9)]
LAND = {  # shape: pads as (pin, x, y, width, height), body as (x, y)
    '0603': (pair(1.6, 0.8, 0.95), (1.6, 0.8)),
    '0805': (pair(1.9, 1.0, 1.4), (2.0, 1.25)),
    '1206': (pair(3.0, 1.1, 1.8), (3.2, 1.6)),
    '1812': (pair(4.3, 1.5, 3.4), (4.5, 3.2)),
    'SOT-23': (SOT23, (2.9, 1.3)),
    'SOT-23-5': (
        [(str(i + 1), -1.3, 0.95 * (1 - i), 1.1, 0.6) for i in range(3)]
        + [('4', 1.3, -0.95, 1.1, 0.6), ('5', 1.3, 0.95, 1.1, 0.6)],
        (1.6, 2.9),
    ),
    'SOD-123': (pair(3.3, 1.0, 1.2), (2.7, 1.6)),
    'SMA': (pair(4.2, 2.0, 1.8), (4.3, 2.6)),
    'SMB': (pair(4.3, 2.2, 2.3), (4.6, 3.9)),
    'SO-8': (rows(8, 1.27, 2.7, 1.5, 0.6), (3.9, 4.9)),
    'SO-8-EP': (rows(8, 1.27, 2.7, 1.5, 0.6) + [('9', 0, 0, 2.6, 3.3)], (3.9, 4.9)),
    'SO-16': (rows(16, 1.27, 2.7, 1.5, 0.6), (3.9, 9.9)),
    'LQFP-48': (lqfp48(), (7.0, 7.0)),
    'IND-7': (pair(6.05, 2.35, 3.5), (7.1, 6.6)),
    'GZP': (
        [(str(i + 1), -4.7, 2.54 * (1 - i), 1.7, 1.4) for i in range(3)]
        + [(str(i + 4), 4.7, 2.54 * (i - 1), 1.7, 1.4) for i in range(3)],
        (7.0, 7.0),
    ),
} | {f'MF2x{n}': (socket(n), (3.0 * (n - 1) + 8.45, 8.76)) for n in range(2, 7)}

KIND = {  # letter of the reference, shape
    'R8K06': ('R', '0603'),
    'R1K5': ('R', '0603'),
    'R2K7': ('R', '0603'),
    'R10K': ('R', '0603'),
    'R47K': ('R', '0603'),
    'R100K': ('R', '0603'),
    'R100R': ('R', '0805'),
    'R0R1': ('R', '1206'),
    'C100N': ('C', '0603'),
    'C1U': ('C', '0603'),
    'C10U': ('C', '1206'),
    'LED': ('H', '0603'),
    'NPN': ('T', 'SOT-23'),
    'NFET': ('T', 'SOT-23'),
    'PFET': ('T', 'SO-8'),
    'BAV199': ('D', 'SOT-23'),
    'SM712': ('D', 'SOT-23'),
    'DSW': ('D', 'SOD-123'),
    'ZEN': ('D', 'SOD-123'),
    'SCH': ('D', 'SMA'),
    'TVS': ('D', 'SMB'),
    'PTC': ('F', '1812'),
    'PTC2': ('F', '1812'),
    'PTCS': ('F', '1206'),
    'LDO': ('U', 'SOT-23-5'),
    'AMP': ('U', 'SO-8'),
    'RS485': ('U', 'SO-8'),
    'DRV': ('U', 'SO-8-EP'),
    'BUCK': ('U', 'SO-8-EP'),
    'HC165': ('U', 'SO-16'),
    'HC595': ('U', 'SO-16'),
    'MCU': ('U', 'LQFP-48'),
    'IND': ('L', 'IND-7'),
    'VAC': ('B', 'GZP'),
} | {f'J2x{n}': ('J', f'MF2x{n}') for n in range(2, 7)}

ZONES = {  # layer 2: net -> outline
    'S24': [
        (-79.5, 29.3),
        (-79.5, 59.5),
        (24.4, 59.5),
        (24.4, 14.2),
        (20.6, 14.2),
        (20.6, 29.3),
        (-19.8, 29.3),
        (-19.8, 43.6),
        (-62.6, 43.6),
        (-62.6, 29.3),
    ],
    'L24': [(-62.0, 4.3), (20.0, 4.3), (20.0, 28.7), (-20.4, 28.7), (-20.4, 43.0), (-62.0, 43.0)],
    'V33': [
        (-79.5, -59.5),
        (79.5, -59.5),
        (79.5, 59.5),
        (25.0, 59.5),
        (25.0, 13.6),
        (20.6, 13.6),
        (20.6, 3.7),
        (-62.6, 3.7),
        (-62.6, 28.7),
        (-79.5, 28.7),
    ],
}
WIDE = {
    'L24IN': 2.0,
    'S24IN': 2.0,
    'V12': 1.0,
    'V12A': 0.8,
    'V12B': 0.8,
    'V5': 0.8,
    'V5F': 0.8,
    'SW12': 1.5,
    'SW5': 1.0,
    'S24X': 1.0,
}
WIDE |= {f'L24{k}': 0.8 for k in 'ABCDEF'} | {f'S24{k}': 0.8 for k in 'FG'}
WIDE |= {f'{f}{i}{h}': 0.8 for f in 'SL' for i in range(1, 5) for h in 'AB'} | {
    f'SEN{f}{i}': 0.8 for f in 'SL' for i in range(1, 5)
}
WIDE |= {'BUSA': 0.4, 'BUSB': 0.4, 'BPA': 0.4, 'BPB': 0.4}
HOLES = [(-76.0, 55.5), (75.8, 55.8), (-75.8, -55.8), (75.8, -55.8), (-6.0, 13.0)]  # screws M3
HOLE = (3.2, 6.4)  # hole, free circle for the head

FIELD = {  # pads of the test field. 1 to 19 are the same on all boards
    3: 'GND', 4: 'GND', 5: 'GND', 6: 'GND', 7: 'L24IN', 8: 'L24IN', 9: 'S24IN', 10: 'S24IN', 11: 'V12', 12: 'V5', 13: 'V33',
    14: 'NRST', 15: 'SWDIO', 16: 'SWCLK', 17: 'BUSA', 18: 'BUSB', 19: 'TYPE',
}  # fmt: skip
FIELD |= {20 + i: f'AO{i + 1}' for i in range(5)}
FIELD |= {25 + 2 * i + h: f'S{i + 1}{"AB"[h]}' for i in range(4) for h in (0, 1)}
FIELD |= {33 + i: f'DI{i + 1}' for i in range(12)}
FIELD |= {45 + i: f'AI{i + 1}' for i in range(10)} | {55: 'AO6', 56: 'TERM'}
FIELD |= {57 + 2 * i + h: f'L{i + 1}{"AB"[h]}' for i in range(4) for h in (0, 1)}
LINKS = [
    (f'DI{13 + i}', FIELD[45 + i if i != 11 else 24]) for i in range(20)
]  # board N: pads 45 to 64 reach the inputs 13 to 32 instead. Pad 56 belongs to the bus, so input 24 has pad 24


def field(n):
    x = float(RULE['field.x1'] if n <= 32 else RULE['field.x2'])
    return x, round(float(RULE['field.y1']) + (n - 1) % 32 * float(RULE['field.pitch']), 3)


def turned(x, y, turn):
    return {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[turn % 360]


class Board:
    def __init__(s):
        s.parts, s.count, s.block, s.at = [], {}, '', (0.0, 0.0, 0)

    def frame(s, block, x=0.0, y=0.0, turn=0):
        """The parts that follow belong to this block and are placed in its frame."""
        s.block, s.at = block, (x, y, turn)

    def add(s, kind, u, v, turn=0, ref=None, **nets):
        letter, shape = KIND[kind]
        s.count[letter] = s.count.get(letter, 0) + 1
        x0, y0, t0 = s.at
        x, y = turned(u, v, t0)
        ref = ref or f'{letter}{s.count[letter]}'
        nets = {k[1:]: n for k, n in nets.items() if n}
        s.parts.append(
            dict(
                ref=ref,
                kind=kind,
                shape=shape,
                x=round(x0 + x, 3),
                y=round(y0 + y, 3),
                turn=(turn + t0) % 360,
                nets=nets,
                block=s.block,
            )
        )
        return ref

    def two(s, kind, u, v, turn, a, b):
        return s.add(kind, u, v, turn, p1=a, p2=b)

    def plug(s, name, block, x, y, turn):
        s.frame(block, x, y, turn)
        nets = {f'p{i + 1}': n for i, n in enumerate(PLUGS[name])}
        s.add(f'J2x{len(PLUGS[name]) // 2}', 0, 0, 0, ref=name, **nets)


def board():
    b = Board()
    top, right = 53.5, 73.5
    # --- supply in: a transistor against wrong polarity in each feed, behind it a surge arrester. In front of it the arrester would short a reversed feed
    b.plug('J1', 'base', -62.4, top, 0)
    b.frame('base', -62.4, 47.0)
    for u, net, raw, gate in ((3.4, 'L24', 'L24IN', 'GL'), (-3.4, 'S24', 'S24IN', 'GS')):
        b.two('TVS', u, -1.9, 0 if u < 0 else 180, net, 'GND')
        b.add('PFET', u * 0.88, -7.6, 90, p1=net, p2=net, p3=net, p4=gate, p5=raw, p6=raw, p7=raw, p8=raw)
        b.two('ZEN', u, -13.0, 0, net, gate)  # cathode on the source
        b.two('R100K', u, -15.0, 0, gate, 'GND')
        b.two('C10U', u, -17.4, 0, net, 'GND')
    b.two('C10U', 3.4, -19.9, 0, 'L24', 'GND')
    b.two('R8K06', 4.4, -25.0, 0, 'S24', 'LS')
    b.two('LED', 7.9, -25.0, 0, 'LS', 'GND')
    b.two('R8K06', 4.4, -27.2, 0, 'L24', 'LL')
    b.two('LED', 7.9, -27.2, 0, 'LL', 'GND')
    # --- outputs
    x = -62.4 + 7.1 + 0.4
    for name, w, side, n in (('J3', 17.2, 'L', 1), ('J4', 17.2, 'L', 3), ('J5', 20.2, 'S', 1), ('J6', 20.2, 'S', 3)):
        cx = x + w / 2
        x += w + 0.4
        blk = f'out{side}'
        b.plug(name, blk, cx, top, 0)
        b.frame(blk, cx, 47.0)
        for k, c in ((n, w / 4 - 0.05), (n + 1, -w / 4 + 0.05)):
            f = f'{side}{k}'
            b.two('R0R1', c - 0.9, -2.4, 90, f'SEN{f}', 'GND')
            b.two('C100N', c + 3.0, -3.3, 90, f'{side}24', 'GND')
            b.add(
                'DRV',
                c,
                -8.7,
                90,
                p1='GND',
                p2=f'{f}I2',
                p3=f'{f}I1',
                p4='VREF',
                p5=f'{side}24',
                p6=f'{f}A',
                p7=f'SEN{f}',
                p8=f'{f}B',
                p9='GND',
            )
        b.two('C10U', 0, -13.9, 0, f'{side}24', 'GND')
    # --- analog channels below their plugs
    for name, cx, shift in (('J7', x + 11.6, 0.6), ('J8', x + 23.6 + 11.6, 1.2)):
        b.plug(name, 'ao', cx, top, 0)
        analog(b, cx - shift, 47.0, 0, *(int(PLUGS[name][i][2:]) for i in (2, 7)))
    b.plug('J2', 'base', right, 37.6, 270)
    b.plug('J9', 'ao', right, 17.0, 270)
    analog(b, 67.0, 15.8, 270, 5, 6)
    b.plug('J10', 'ai5', right, -6.5, 270)
    b.plug('J11', 'ai5', right, -30.0, 270)
    for i, c in enumerate((7, 8, 9, 10)):
        b.frame('ai5', 66.9 - 11.4 * (i % 2), 0.2 - 7.4 * (i // 2), 0)
        measure(b, -5.4, 0, c, True)
    # --- shift registers of the outputs
    for i, (cx, side) in enumerate(((-36.8, 'L'), (1.3, 'S'))):
        b.frame('base' if side == 'S' else 'outL', cx, 26.2)
        ins = [f'{side}{k}I{h}' for k in (1, 2, 3, 4) for h in (1, 2)]
        q = dict(zip((15, 1, 2, 3, 4, 5, 6, 7), ins))
        b.add(
            'HC595',
            0,
            0,
            90,
            **{f'p{k}': n for k, n in q.items()},
            p8='GND',
            p9='SO1' if side == 'S' else '',
            p10='V33',
            p11='SCK',
            p12='LATCH',
            p13='OE',
            p14='MOSI' if side == 'S' else 'SO1',
            p16='V33',
        )
        b.two('C100N', -6.6, 1.6, 90, 'V33', 'GND')
    b.frame('base')
    b.two('R10K', -28.6, 24.6, 90, 'OE', 'V33')
    b.two('R10K', -26.9, 24.6, 90, 'V33', 'VREF')
    b.two('R10K', -25.2, 24.6, 90, 'GND', 'VREF')
    b.two('C100N', -23.5, 24.6, 90, 'GND', 'VREF')
    # --- 32 inputs
    where = {
        'J12': (-54.6, -53.5),
        'J13': (-28.0, -53.5),
        'J14': (-1.4, -53.5),
        'J15': (25.2, -53.5),
        'J16': (51.8, -53.5),
        'J17': (51.8, -41.0),
        'J18': (25.2, -41.0),
        'J19': (-1.4, -41.0),
    }
    for i, (name, (cx, cy)) in enumerate(where.items()):
        b.plug(name, f'di{i + 1}', cx, cy, 180)
    first = {0: -64.6, 1: -31.3, 2: 35.3, 3: 2.0}  # the group of J16 and J17 stands on the right
    for g in range(4):
        x0 = first[g]
        for k in range(8):
            n = 8 * g + k + 1
            col, row = divmod(k, 4)
            b.frame(f'di{2 * g + col + 1}', x0 + 14.6 * col, -33.3 + 2.25 * row)
            b.two('R8K06', 0, 0, 0, f'DI{n}', f'D{n}L')
            b.two('LED', 3.5, 0, 0, f'D{n}L', f'D{n}')
            b.two('C100N', 7.0, 0, 0, f'D{n}', 'GND')
            if (
                13 <= n <= 16
            ):  # the register of the inputs 9 to 16 is there without these four: their pins must not float
                b.block = 'di3'
            b.two('R1K5', 10.75, 0, 180, f'D{n}', 'GND')
        b.frame(f'di{2 * g + 1}', x0 + 13.0, -20.2)
        pins = {14: 4, 13: 3, 12: 2, 11: 1, 3: 5, 4: 6, 5: 7, 6: 8}
        nxt = f'Q{g + 2}' if g < 3 else ''
        b.add(
            'HC165',
            0,
            0,
            270,
            **{f'p{p}': f'D{8 * g + i}' for p, i in pins.items()},
            p1='LATCH',
            p2='SCK',
            p8='GND',
            p9=f'Q{g + 1}' if g else 'MISO',
            p10=nxt or 'GND',
            p15='GND',
            p16='V33',
        )
        b.two('C100N', 6.8, 0, 90, 'V33', 'GND')
        if g == 1:
            b.two('R10K', 8.6, 0, 90, 'Q3', 'GND')  # end of the chain on boards with 12 inputs
    # --- processor. Its inputs look to the analog plugs, its serial side to the registers
    b.frame('base', 8.0, -6.5)
    pin = {4: 'V33', 5: 'V33', 6: 'V33', 7: 'GND', 10: 'NRST', 9: 'G7', 8: 'G8', 3: 'G9', 2: 'G10'}
    pin |= {
        24: 'L24M',
        23: 'S24M',
        22: 'V12M',
        21: 'M1',
        20: 'M2',
        19: 'M3',
        18: 'M4',
        17: 'M5',
        16: 'M6',
        15: 'M7',
        14: 'M8',
        13: 'M9',
        12: 'M10',
        11: 'VACM',
    }
    pin |= {
        25: 'EN12',
        26: 'PWM5',
        27: 'PWM6',
        28: 'PWM1',
        30: 'PWM2',
        31: 'PWM3',
        33: 'PWM4',
        29: 'TXD',
        32: 'RXD',
        34: 'DE',
        35: 'SWDIO',
        36: 'SWCLK',
    }
    pin |= {37: 'LATCH', 38: 'OE', 39: 'LSYS', 40: 'LBUS', 42: 'SCK', 43: 'MISO', 44: 'MOSI'}
    b.add('MCU', 0, 0, 90, **{f'p{k}': n for k, n in pin.items()})
    b.two('C100N', 1.0, -7.6, 0, 'V33', 'GND')
    b.two('C1U', -2.2, -7.6, 0, 'GND', 'V33')
    b.two('C100N', 4.4, -7.6, 0, 'NRST', 'GND')
    for i, (net, led) in enumerate((('LSYS', 'LSY'), ('LBUS', 'LBU'))):
        b.two('R1K5', -13.0, -2.0 - 1.8 * i, 0, led, net)
        b.two('LED', -16.0, -2.0 - 1.8 * i, 180, led, 'GND')
    for i, (net, m) in enumerate((('L24', 'L24M'), ('S24', 'S24M'), ('V12', 'V12M'))):
        b.frame('base' if i < 2 else 'outL', *((10.4, 25.7), (10.4, 23.7), (21.4, 1.6))[i])
        b.two('R100K', 0, 0, 0, net, m)
        b.two('R10K', 2.95, 0, 0, m, 'GND')
        b.two('C100N', 5.9, 0, 0, m, 'GND')
    b.frame('base')
    b.two('R10K', -67.0, -44.6, 0, 'TYPE', 'GND')
    # --- 5 V and 3.3 V, from the feed that stays on
    b.frame('base', -44.0, 12.0)
    buck(
        b,
        'L24',
        '',
        'SW5',
        'V5',
        5,
        (('R8K06', 'FB5A', 'FB5B'), ('R8K06', 'FB5B', 'FB5C'), ('R1K5', 'FB5C', 'GND')),
        'R100K',
        None,
    )
    b.frame('base', -21.5, -4.0)
    b.add('LDO', 0, 0, 0, p1='V5', p2='GND', p3='V5', p5='V33')
    b.two('C1U', -3.6, 0, 90, 'GND', 'V5')
    b.two('C1U', 3.6, 0, 90, 'GND', 'V33')
    b.two('C10U', 0, 3.2, 0, 'V33', 'GND')
    # --- 12 V, from the feed that a stop cuts
    b.frame('v12', 28.4, 16.6)
    buck(b, 'S24', 'EN12', 'SW12', 'V12', 4, (('R10K', 'FB12A', 'FB12B'), ('R2K7', 'FB12B', 'GND')), 'R100K', 'R100K')
    # --- fuses that close again by themselves
    # V12A and V12B carry our own actuators, two of them 2.4 A together with all their force: a stronger kind in the same place
    fuse = [
        ('L24', 'L24A', -58.0, 15.8, 0, 'di1'),
        ('L24', 'L24B', -58.0, 11.8, 0, 'di3'),
        ('L24', 'L24C', -49.0, 28.6, 0, 'outL'),
        ('L24', 'L24D', 14.6, 12.2, 0, 'ao'),
        ('L24', 'L24E', 14.6, 16.0, 0, 'di5'),
        ('L24', 'L24F', 14.6, 19.8, 0, 'di7'),
    ]
    fuse += [
        ('S24', 'S24F', -12.0, 29.3, 0, 'outS'),
        ('S24', 'S24G', 14.2, 29.3, 0, 'outS'),
        ('V12', 'V12A', 38.0, 5.4, 0, 'v12'),
        ('V12', 'V12B', 45.2, 5.4, 0, 'v12'),
        ('V5', 'V5F', -39.0, -2.6, 0, 'ai5'),
    ]
    for a, n, u, v, t, blk in fuse:
        b.frame(blk)
        b.two('PTC2' if a == 'V12' else 'PTC', u, v, t, a, n)
    b.frame('link5')
    b.two(
        'PTC', 21.0, -2.0, 0, 'V5', 'V12'
    )  # board M5 only: 5 V on the pins for 12 V, then the 12 V converter is not fitted
    # --- vacuum sensor
    b.frame('vac', -52.0, -4.0)
    b.add('VAC', 0, 0, 0, p2='V5', p3='VACO', p6='GND')
    b.two('C100N', 0, 5.0, 0, 'V5', 'GND')
    b.two('R100K', -4.4, -5.4, 0, 'VACO', 'VACM')
    b.two('R100K', -1.4, -5.4, 0, 'VACM', 'GND')
    b.two('C100N', 1.6, -5.4, 0, 'VACM', 'GND')
    # --- bus
    b.frame('base', 33.0, -10.0)
    b.add('RS485', 0, 0, 0, p1='RXD', p2='GND', p3='DE', p4='TXD', p5='GND', p6='BPA', p7='BPB', p8='V33')
    b.two('C100N', 0, 3.9, 0, 'GND', 'V33')
    b.add('SM712', 6.4, 1.6, 270, p1='BPA', p2='BPB', p3='GND')
    b.two('PTCS', 7.4, -1.8, 0, 'BPA', 'BUSA')
    b.two('PTCS', 7.4, -4.2, 0, 'BPB', 'BUSB')
    b.two('R100R', 1.0, -4.8, 0, 'TERM', 'BPB')
    # --- links between the test field and the inputs 13 to 32, only on board N
    for i, (a, c) in enumerate(LINKS):
        b.frame('links', -66.4, -9.5 + 1.85 * i)
        b.two('R1K5', 0, 0, 180, a, c)
    return b


def buck(b, vin, en, sw, out, n_out, low, high, high2):
    """Step down converter: LMR14030, 500 kHz."""
    k = out[1:]
    b.add(
        'BUCK', 0, 0, 0, p1=f'BST{k}', p2=vin, p3=en, p4=f'RT{k}', p5=f'FB{k}A', p6=f'SS{k}', p7='GND', p8=sw, p9='GND'
    )
    b.two('C10U', -5.6, 1.3, 90, 'GND', vin)
    b.two('C10U', -7.9, 1.3, 90, 'GND', vin)
    b.two('C100N', 0, 4.0, 0, f'BST{k}', sw)
    b.two('SCH', 7.4, 4.4, 0, sw, 'GND')
    b.two('IND', 9.4, -0.8, 0, sw, out)
    cols = 3 if n_out > 4 else 2
    for i in range(n_out):
        b.two('C10U', 15.2 + 2.35 * (i % cols), 2.4 - 4.7 * (i // cols), 90, out, 'GND')
    b.two('C100N', 4.2, -3.6, 90, f'SS{k}', 'GND')
    b.two('R100K', -5.2, -3.4, 0, f'RT{k}', 'GND')
    b.two('R100K', -5.2, -5.1, 0, f'RT{k}', 'GND')  # two of 100 kOhm side by side: 500 kHz
    if en:
        b.two('R10K', -8.2, -3.4, 0, 'GND', en)
    prev = out
    for i, r in enumerate([high] + ([high2] if high2 else [])):
        nxt = f'FB{k}A' if i == (1 if high2 else 0) else f'FB{k}T'
        b.two(r, 6.2 + 2.95 * i, -6.0, 0, nxt, prev)
        prev = nxt
    for i, (r, p, q) in enumerate(low):
        b.two(r, 1.2 - 1.7 * i, -4.6, 270, p, q)


def measure(b, u, v, n, shunt=False):
    """One analog input: divider by two of 0.1 % and clamp. AI7 to AI10 have a shunt of 100 Ohm for 4 to 20 mA that the program can connect."""
    b.add('BAV199', u - 3.9, v - 2.0, 0, p1='GND', p2='V33', p3=f'M{n}')
    if shunt:
        b.add('NFET', u - 0.4, v - 2.0, 0, p1=f'G{n}', p2='GND', p3=f'B{n}')
        b.two('R100R', u + 3.3, v - 1.9, 0, f'B{n}', f'AI{n}')
    b.two('C100N', u - 3.4, v - 4.9, 0, 'GND', f'M{n}')
    b.two('R47K', u - 0.4, v - 4.9, 180, 'GND', f'M{n}')
    b.two('R47K', u + 2.6, v - 4.9, 0, f'M{n}', f'AI{n}')


def analog(b, x, y, turn, one, two):
    """Two channels with an input and a current output each. The outputs are Howland sources: current = voltage of the processor / 100 Ohm."""
    b.frame('ao', x, y, turn)
    for n, c in ((one, 5.8), (two, -5.8)):
        measure(b, c, 0, n)
        b.add('NPN', c - 4.1, -8.4, 0, p1=f'O{n}', p2=f'E{n}', p3='V12')
        b.two('DSW', c - 0.2, -8.3, 180, f'H{n}', f'E{n}')  # cathode towards the shunt
        b.two('R100R', c + 4.0, -8.3, 0, f'H{n}', f'AO{n}')
        b.two('R100K', c - 4.9, -12.0, 90, f'N{n}', 'GND')
        b.two('R100K', c - 3.2, -12.0, 90, f'N{n}', f'H{n}')
        b.two('C1U', c - 1.5, -12.0, 90, 'GND', f'P{n}')
        b.two('R100K', c + 0.2, -12.0, 90, f'P{n}', f'AO{n}')
        b.two('R100K', c + 1.9, -12.0, 90, f'PWM{n}', f'P{n}')
    o, t = one, two
    b.add(
        'AMP', 0, -16.7, 0, p1=f'O{t}', p2=f'N{t}', p3=f'P{t}', p4='GND', p5=f'P{o}', p6=f'N{o}', p7=f'O{o}', p8='V12'
    )
    b.two('C100N', 5.0, -16.0, 90, 'GND', 'V12')


FIT = {  # which blocks each variant has
    'M': {'base', 'outS', 'outL', 'ao', 'ai5', 'v12', 'di1', 'di2', 'di3'},
    'N': {'base', 'outS', 'links'} | {f'di{i}' for i in range(1, 9)},
}
FIT['MV'] = FIT['M'] | {'vac'}
FIT['M5'] = (FIT['M'] - {'v12'}) | {'link5'}


def pads(parts):
    """All copper that parts need: ref, pin, net, x, y, half width, half height."""
    out = []
    for p in parts:
        for pin, u, v, w, h in LAND[p['shape']][0]:
            u, v = turned(u, v, p['turn'])
            w, h = (h, w) if p['turn'] % 180 else (w, h)
            out.append(
                (p['ref'], pin, p['nets'].get(pin, ''), round(p['x'] + u, 4), round(p['y'] + v, 4), w / 2, h / 2)
            )
    return out


def frames(parts, more=0.12):
    """Room that each part takes: its body and its pads."""
    out = {}
    for p in parts:
        pp = [q for q in pads([p])]
        bx, by = LAND[p['shape']][1]
        bx, by = (by, bx) if p['turn'] % 180 else (bx, by)
        x0 = min([p['x'] - bx / 2] + [q[3] - q[5] for q in pp]) - more
        x1 = max([p['x'] + bx / 2] + [q[3] + q[5] for q in pp]) + more
        y0 = min([p['y'] - by / 2] + [q[4] - q[6] for q in pp]) - more
        y1 = max([p['y'] + by / 2] + [q[4] + q[6] for q in pp]) + more
        out[p['ref']] = (x0, y0, x1, y1)
    return out


if __name__ == '__main__':
    import collections

    b = board()
    f = frames(b.parts)
    refs = [p['ref'] for p in b.parts]
    assert len(set(refs)) == len(refs)
    names = list(f)
    bad = 0
    more = {f'F{n}': (*[c - 1.0 for c in field(n)], *[c + 1.0 for c in field(n)]) for n in range(1, 65)}
    more |= {
        f'hole{i}': (x - HOLE[1] / 2, y - HOLE[1] / 2, x + HOLE[1] / 2, y + HOLE[1] / 2)
        for i, (x, y) in enumerate(HOLES)
    }
    more |= {
        f'mark{i}': (x - 1.5, y - 1.5, x + 1.5, y + 1.5) for i, (x, y) in enumerate(((-70, -50), (70, -50), (70, 50)))
    }
    all_ = f | more
    keys = list(all_)
    for i, a in enumerate(keys):
        for c in keys[i + 1 :]:
            p, q = all_[a], all_[c]
            dx, dy = min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1])
            if dx > 1e-6 and dy > 1e-6:
                print('overlap', a, c, round(dx, 2), round(dy, 2))
                bad += 1
    for a, p in f.items():
        lim = 0.5 if a[0] == 'J' else 3.0
        if min(p[0] + W / 2, W / 2 - p[2], p[1] + D / 2, D / 2 - p[3]) < lim - 0.13:
            print('edge', a, [round(v, 2) for v in p])
    nets = collections.Counter()
    for r, pin, net, *_ in pads(b.parts):
        if net:
            nets[net] += 1
    for n in FIELD.values():
        nets[n] += 1
    print(len(b.parts), 'parts,', len(nets), 'nets, single:', [n for n, c in nets.items() if c == 1], bad, 'overlaps')
    print(collections.Counter(p['kind'] for p in b.parts))
