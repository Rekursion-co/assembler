"""The circuit of the board D4: every part with its place and its nets, the copper laid by hand, and the test pads.

Millimetres from the middle of the board, x to the right, y up, seen from the side with the parts.
Four motor channels are the same drawing four times. A channel has four cells, a cell is one half bridge.
"""

import csv
from pathlib import Path

HERE = Path(__file__).parent
RULE = {r['name']: float(r['value']) for r in csv.DictReader(open(HERE / '../rules.csv', encoding='utf-8'))}
W, D = RULE['board.x'], RULE['board.y']


def two(gap, w, h):
    return [('1', -gap, 0.0, w, h), ('2', gap, 0.0, w, h)]


def rows(n, pitch, x, w, h):
    """Pins of a part with two rows: 1 at the top left, down, and up again on the right."""
    k = n // 2
    top = pitch * (k - 1) / 2
    return [(str(i + 1), -x, top - pitch * i, w, h) for i in range(k)] + [
        (str(k + i + 1), x, -top + pitch * i, w, h) for i in range(k)
    ]


def quad(n, x, w, h):
    """Pins of a part with four rows of 0.5 mm pitch: down the left side, along the bottom, up the right side, back
    along the top."""
    k = n // 4
    top = 0.25 * (k - 1)
    out = [(str(i + 1), -x, top - 0.5 * i, w, h) for i in range(k)]
    out += [(str(k + i + 1), -top + 0.5 * i, -x, h, w) for i in range(k)]
    out += [(str(2 * k + i + 1), x, -top + 0.5 * i, w, h) for i in range(k)]
    return out + [(str(3 * k + i + 1), top - 0.5 * i, x, h, w) for i in range(k)]


# name: (pads as (pin, x, y, width, height), body with leads in x, in y, height above the board)
# Where the maker draws the pads, they are taken from this drawing. The others are worked out from the largest and
# smallest size of the
# part in its data sheet: 0.2 to 0.4 mm of solder in front of the lead, a little behind and beside it (as IPC-7351B
# does), and not
# larger, because the distances on this board are small
LAND = {
    '0603': (two(0.82, 0.75, 0.9), 1.6, 0.8, 0.95),  # UNI-ROYAL: 1.6 x 0.8 mm, ends of 0.3 mm
    '0805': (two(0.93, 0.94, 1.4), 2.0, 1.25, 1.45),  # Samsung CL21
    '1206': (two(1.46, 1.1, 1.7), 3.2, 1.6, 1.8),  # Samsung CL31, HoYLR1206
    'SOD123': (two(1.65, 0.9, 1.1), 3.9, 1.8, 1.35),  # 1N4148W: 3.6 to 3.9 mm over the leads
    'SMA': (two(2.0, 2.4, 1.7), 5.4, 2.9, 2.45),  # SS310: 4.93 to 5.28 mm, feet of 0.76 to 1.52 mm
    'SMB': (two(2.15, 2.4, 2.2), 5.6, 3.95, 2.6),  # SMBJ58A: 5.08 to 5.59 mm, feet of 0.76 to 1.5 mm
    '2410': (two(2.65, 1.9, 2.8), 6.1, 2.5, 2.5),  # JFC2410, page 4
    '1812': (two(2.15, 1.1, 3.3), 4.73, 3.41, 1.1),  # 1812L075: 4.37 to 4.73 mm
    'SOT23': (
        [('1', -1.05, 0.95, 1.2, 0.6), ('2', -1.05, -0.95, 1.2, 0.6), ('3', 1.05, 0.0, 1.2, 0.6)],
        2.5,
        3.0,
        1.15,
    ),
    'SOP8': (rows(8, 1.27, 2.675, 1.55, 0.6), 6.0, 4.9, 1.75),  # EG2104L, AT24C16: 5.8 to 6.2 mm
    # EG1192S, page 8: plate of 2.313 to 2.513 by 3.202 to 3.402 mm
    'ESOP8': (rows(8, 1.27, 2.65, 1.6, 0.6) + [('9', 0.0, 0.0, 2.41, 3.3)], 6.0, 4.9, 1.7),
    # AM26LV32E, drawing PW0016A: 1.5 x 0.45 mm at 2.9 mm, here a little smaller
    'TSSOP14': (rows(14, 0.65, 2.9, 1.4, 0.4), 6.4, 5.0, 1.2),
    'TSSOP16': (rows(16, 0.65, 2.9, 1.4, 0.4), 6.4, 5.0, 1.2),
    'SOT223': (  # LDL1117, table 5: 6.7 to 7.3 mm, leads of 0.6 to 0.85 and 2.9 to 3.15 mm
        [
            ('1', -3.1, 2.3, 1.9, 1.4),
            ('2', -3.1, 0.0, 1.9, 1.4),
            ('3', -3.1, -2.3, 1.9, 1.4),
            ('4', 3.1, 0.0, 1.9, 3.7),
        ],
        7.0,
        6.5,
        1.8,
    ),
    # AGM18N10AP: pins 1 to 3 source, 4 gate, 5 the drain with its four pins. The pads of source and gate are short: 0.6
    # mm to the drain
    'PDFN33': (
        [(str(i + 1), -1.4625, 0.97 - 0.6467 * i, 0.585, 0.42) for i in range(4)] + [('5', 0.595, 0.0, 2.32, 2.45)],
        3.4,
        3.3,
        0.9,
    ),
    # HV series, size 1010: leads from 2.25 to 5.5 mm, up to 1.1 mm wide
    'CAN10': (two(4.0, 3.9, 2.4), 10.3, 10.3, 10.5),
    'COIL8': (two(2.95, 2.2, 7.0), 8.0, 8.0, 4.2),  # YNR8040, page 1
    'X3225': (  # YSX321SL, suggested layout
        [
            ('1', -1.1, -0.85, 1.4, 1.2),
            ('2', 1.1, -0.85, 1.4, 1.2),
            ('3', 1.1, 0.85, 1.4, 1.2),
            ('4', -1.1, 0.85, 1.4, 1.2),
        ],
        3.2,
        2.5,
        0.8,
    ),
    'LAN4532': (  # TXF453229NF, page 1
        [('1', -1.9, -1.4, 1.1, 0.5), ('2', -1.8, -0.675, 0.9, 0.45), ('3', -1.9, 1.325, 1.1, 0.65)]
        + [('4', 1.9, 1.4, 1.1, 0.5), ('5', 1.8, 0.675, 0.9, 0.45), ('6', 1.9, -1.325, 1.1, 0.65)],
        4.6,
        3.25,
        2.9,
    ),
    'LQFP100': (quad(100, 7.75, 1.2, 0.3), 16.0, 16.0, 1.6),  # STM32G474, figure 72: from 14.3 to 16.7 mm
    # LAN9252, figure 19-2: contacts of 0.3 to 0.5 mm at the edge of 9 mm, plate of 6 mm
    'QFN64': (quad(64, 4.425, 0.85, 0.25) + [('65', 0.0, 0.0, 6.0, 6.0)], 9.0, 9.0, 0.9),
    'MF8': (  # Molex drawing SD-43045-007
        [(str(i + 1), -4.5 + 3 * i, 4.7, 1.27, 2.54) for i in range(4)]
        + [(str(i + 5), -4.5 + 3 * i, -4.7, 1.27, 2.54) for i in range(4)]
        + [('M1', -8.385, 0.0, 3.43, 1.65), ('M2', 8.385, 0.0, 3.43, 1.65)],
        20.2,
        11.94,
        12.0,  # 9.91 and the cap for the nozzle, which the maker draws without a height: 2 mm assumed, as for R1
    ),
}

# kind: (land, what it is). Order numbers and prices stand in parts.csv
KIND = {
    'MCU': ('LQFP100', 'STM32G474VET3'),
    'ESC': ('QFN64', 'LAN9252I/ML'),
    'DRV': ('SOP8', 'EG2104L'),
    'FET': ('PDFN33', 'AGM18N10AP'),
    'NMOS': ('SOT23', '5N10'),
    'PNP': ('SOT23', 'MMBT5401'),
    'NPN': ('SOT23', 'MMBT3904'),
    'AMP': ('TSSOP14', 'GS8634-TR'),
    'RX': ('TSSOP16', 'AM26LV32E'),
    'BUCK': ('ESOP8', 'EG1192S'),
    'LDO': ('SOT223', 'LDL1117S33R'),
    'ROM': ('SOP8', '24C16'),
    'XTAL': ('X3225', '25 MHz'),
    'LAN': ('LAN4532', 'TXF453229NF-351'),
    'COIL': ('COIL8', '100 uH'),
    'CAN': ('CAN10', '68 uF 100 V'),
    'PLUG': ('MF8', '43045-0818'),
    'FUSE': ('2410', '8 A'),
    'PTC': ('1812', '0.75 A 33 V'),
    'SS': ('SMA', 'SS310'),
    'TVS58': ('SMB', 'SMBJ58A'),
    'TVS28': ('SMB', 'SMBJ28A'),
    'DS': ('SOD123', '1N4148W'),
    'LED': ('0603', 'green'),
    'NTC': ('0603', '10 k NTC'),
    'BEAD': ('0603', '600 ohm at 100 MHz'),
    'SHUNT': ('1206', '50 mohm'),
    'R33': ('0603', '33 ohm'),
    'R50': ('0603', '49.9 ohm'),
    'R1K': ('0603', '1 k'),
    'R5K1': ('0603', '5.1 k'),
    'R10K': ('0603', '10 k'),
    'R100K': ('0603', '100 k'),
    'C18P': ('0603', '18 pF'),
    'C470P': ('0603', '470 pF'),
    'C100N': ('0603', '100 nF 50 V'),
    'C10U': ('0805', '10 uF 25 V'),
    'C1U': ('1206', '1 uF 100 V'),
}

LEGS = ('AP', 'AN', 'BP', 'BN')  # the four half bridges of a motor: A+, A-, B+, B-
YC = {1: 34.6, 2: 9.6, 3: -15.4, 4: -40.4}  # middle of each channel
SHIFT = 2.1  # the plug of a channel stands higher by this: room for the mark at the lower right corner
XD = 36.0  # middle of the gate drivers
# resistor, shunt, lower and upper transistor, capacitor
XR, XS, XL, XH, XC = XD + 10.05, XD + 10.1, XD + 14.3, XD + 19.7, XD + 25.1
VIA = (RULE['via.hole'], RULE['via.ring'])
MARKS = [(-70.0, -50.0), (70.0, -50.0), (70.0, 50.0)]
HOLES = [(-76.0, 55.5), (75.8, 55.8), (-75.8, -55.8), (75.8, -55.8)]  # screws M3, at the places of R1
HOLE = (3.2, 6.4)  # hole, free circle for the head and the spacer
TOP, GROUND, INNER, BOTTOM = 0, 1, 2, 3


def turned(x, y, turn):
    return {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[int(turn) % 360]


def pad_place(n):
    """Middle of a test pad."""
    k = (n - 1) % 32
    return (RULE['field.x1'] if n <= 32 else RULE['field.x2'], RULE['field.y1'] + RULE['field.pitch'] * k)


class Board:
    def __init__(s):
        s.parts = []  # (ref, kind, x, y, turn, {pin: net})
        s.fixed = []  # copper laid by hand: (net, layers, shape). Shapes: s x0 y0 x1 y1 radius, p [points]
        s.pours = []  # areas of the third layer: (net, points). Holes of other nets are cut out of them
        s.count = {}
        s.field = {}  # test pad -> net

    def add(s, prefix, kind, x, y, turn, nets):
        s.count[prefix] = s.count.get(prefix, 0) + 1
        ref = f'{prefix}{s.count[prefix]}'
        s.parts.append((ref, kind, round(x, 4), round(y, 4), turn, {str(k): v for k, v in nets.items() if v}))
        return ref

    def pair(s, prefix, kind, x, y, turn, a, b):
        return s.add(prefix, kind, x, y, turn, {1: a, 2: b})

    def line(s, net, layer, pts, w):
        for a, b in zip(pts, pts[1:]):
            s.fixed.append((net, (layer,), ('s', *a, *b, w / 2)))

    def via(s, net, *pts):
        for x, y in pts:
            s.fixed.append((net, (TOP, GROUND, INNER, BOTTOM), ('s', x, y, x, y, VIA[1] / 2)))

    def area(s, net, layer, *pts):
        if layer == INNER:
            s.pours.append((net, [tuple(p) for p in pts]))
        else:
            s.fixed.append((net, (layer,), ('p', [tuple(p) for p in pts])))

    def box(s, net, layer, x0, y0, x1, y1):
        s.area(net, layer, (x0, y0), (x1, y0), (x1, y1), (x0, y1))

    def pads(s):
        """All pads: (ref, pin, net, layers, shape). A pad is a box: r x y half-width half-height."""
        out = []
        for ref, kind, x, y, turn, nets in s.parts:
            for pin, u, v, w, h in LAND[KIND[kind][0]][0]:
                u, v = turned(u, v, turn)
                w, h = (h, w) if turn % 180 else (w, h)
                out.append((ref, pin, nets.get(pin, ''), (TOP,), ('r', round(x + u, 4), round(y + v, 4), w / 2, h / 2)))
        for n in range(1, 65):
            x, y = pad_place(n)
            out.append((f'TP{n}', '1', s.field.get(n, ''), (TOP,), ('s', x, y, x, y, RULE['field.pad'] / 2)))
        return out


def channel(b, k):
    """One motor: four half bridges, two shunts under them, one before and one after them, the fast switch-off, the
    plug."""
    yc, yp, vm, nx = YC[k], YC[k] + SHIFT, f'VM{k}', f'NX{k}'
    for i, leg in enumerate(LEGS):
        cy, n = yc + 9.375 - 6.25 * i, f'{k}{leg}'
        ph, ho, gh, vb, lo, gl = f'PH{n}', f'HO{n}', f'GH{n}', f'VB{n}', f'LO{n}', f'GL{n}'
        low = f'S{n}' if leg in ('AP', 'BP') else nx
        b.add('U', 'DRV', XD, cy, 0, {1: '12V', 2: f'IN{n}', 3: f'SD{k}', 4: 'GND', 5: lo, 6: ph, 7: ho, 8: vb})
        b.pair('D', 'DS', XD - 6.3, cy + 2.2, 180, vb, f'VBT{k}')
        b.pair('C', 'C100N', XD - 5.0, cy - 1.9, 0, '12V', 'GND')
        b.pair('C', 'C100N', XD + 5.2, cy + 2.3, 0, vb, ph)
        b.pair('R', 'R33', XD + 4.6, cy - 0.19, 90, gh, ho)
        b.pair('R', 'R33', XR, cy - 1.2, 0, lo, gl)
        b.add('Q', 'FET', XL, cy, 0, {1: low, 2: low, 3: low, 4: gl, 5: ph})
        b.add('Q', 'FET', XH, cy, 0, {1: ph, 2: ph, 3: ph, 4: gh, 5: vm})
        b.pair('C', 'C1U', XC, cy, 0, vm, nx)
        # gate drive, on top
        b.line(
            vb,
            TOP,
            [(XD - 4.65, cy + 2.2), (XD - 4.65, cy + 3.1), (XD + 2.475, cy + 3.1), (XD + 2.475, cy + 1.905)],
            0.25,
        )
        b.line(vb, TOP, [(XD + 2.475, cy + 1.905), (XD + 4.0, cy + 1.905), (XD + 4.375, cy + 2.3)], 0.3)
        b.line(ho, TOP, [(XD + 2.475, cy + 0.635), (XD + 4.6, cy + 0.635)], 0.3)
        b.line(
            ph,
            TOP,
            [
                (XD + 2.475, cy - 0.635),
                (XD + 3.6, cy - 0.635),
                (XD + 4.045, cy - 0.19),
                (XD + 5.75, cy - 0.19),
                (XD + 5.75, cy + 2.3),
            ],
            0.25,
        )
        b.line(
            gh,
            TOP,
            [(XD + 4.6, cy - 1.015), (XD + 4.6, cy - 2.7), (XH - 1.4625, cy - 2.7), (XH - 1.4625, cy - 0.97)],
            0.25,
        )
        b.line(lo, TOP, [(XD + 2.475, cy - 1.905), (XD + 0.7, cy - 1.905)], 0.25)
        b.via(lo, (XD + 0.7, cy - 1.905), (XD + 7.9, cy - 1.2))
        b.line(lo, BOTTOM, [(XD + 0.7, cy - 1.905), (XD + 7.2, cy - 1.905), (XD + 7.9, cy - 1.2)], 0.25)
        b.line(lo, TOP, [(XD + 7.9, cy - 1.2), (XR - 0.825, cy - 1.2)], 0.25)
        b.line(gl, TOP, [(XR + 0.825, cy - 1.2), (XL - 1.8, cy - 1.2), (XL - 1.4625, cy - 0.97)], 0.3)
        # phase: over the lower transistor, between both transistors, and on the bottom to the plug
        b.line(ph, TOP, [(XD + 5.75, cy + 2.3), (XL + 2.4, cy + 2.3)], 0.4)
        b.area(
            ph,
            TOP,
            (XL, cy - 1.2),
            (XH - 1.98, cy - 1.2),
            (XH - 1.98, cy - 0.5),
            (XH - 1.17, cy - 0.5),
            (XH - 1.17, cy + 1.2),
            (XL + 3.4, cy + 2.5),
            (XL + 1.9, cy + 2.5),
            (XL + 1.755, cy + 1.225),
            (XL, cy + 1.225),
        )
        b.via(ph, *[(XL + u, cy + v) for u in (2.35, 3.15) for v in (-0.85, 0.0, 0.85)])
        ys = yp + 4.5 - 3.0 * i
        b.box(ph, BOTTOM, XL + 1.9, cy - 1.3, 57.3, cy + 1.3)
        way = (
            ((59.8, 8.8), (65.0, 6.9)),
            ((61.0, 2.72), (63.3, 2.76), (65.0, 3.44)),
            ((59.8, -2.4), (64.6, -0.2)),
            ((59.8, -9.0), (64.4, -9.0), (66.6, -6.8), (67.0, -4.2)),
        )[i]
        b.line(ph, BOTTOM, [(57.0, cy)] + [(u, yc + v) for u, v in way] + [(67.6, ys)], 1.5)
        b.box(ph, BOTTOM, 67.4, ys - 1.0, 71.6, ys + 1.0)
        b.via(ph, *[(71.1, ys + v) for v in (-0.7, 0.0, 0.7)])
        b.box(ph, TOP, 68.0, ys - 0.63, 71.4, ys + 0.63)
        b.box(ph, TOP, 70.8, ys - 1.0, 71.4, ys + 1.0)
        # supply of the upper transistor
        b.box(vm, TOP, XH + 0.6, cy - 1.225, XC - 1.9, cy + 1.225)
        # ways to the inner copper NX
        up = (1, 1, -1, -1)[i]
        b.box(nx, TOP, XC + 0.3, cy + up * 1.6, XC + 1.8, cy + up * 0.5)
        b.via(nx, (XC + 0.7, cy + up * 1.275), (XC + 1.5, cy + up * 1.275))
        if low == nx:
            b.box(nx, TOP, XD + 8.9, cy - 0.45, XL - 1.2, cy + 1.2)
            b.via(nx, *[(XD + u, cy + v) for u in (9.3, 10.2, 11.1) for v in (0.0, 0.85)])
        else:
            b.pair('R', 'SHUNT', XS, cy + 0.5, 0, nx, low)
            b.area(low, TOP, (XS + 0.95, cy - 0.35), (XL - 1.2, cy - 0.55), (XL - 1.2, cy + 1.2), (XS + 0.95, cy + 1.2))
            b.box(nx, TOP, XD + 6.65, cy - 0.35, XS - 0.12, cy + 1.2)  # reaches under the shunt, for two more holes
            b.via(nx, *[(XD + u, cy + v) for u in (6.97, 7.72, 9.65) for v in (0.0, 0.85)])
    b.box(vm, TOP, XH + 1.9, yc - 10.6, XC - 1.9, yc + 10.6)
    # shunt between NX and 0 V in the free strip above the first cell
    y = yc + 11.55
    b.pair('R', 'SHUNT', 63.8, y, 0, nx, 'GND')
    b.box(nx, TOP, 60.0, y - 0.6, 62.8, y + 0.75)
    b.via(nx, (60.4, y - 0.15), (61.2, y - 0.15), (60.4, y + 0.6), (61.2, y + 0.6))
    b.box('GND', TOP, 64.8, y - 0.8, 67.2, y + 0.75)
    b.via('GND', (66.2, y - 0.3), (66.9, y - 0.3), (66.2, y + 0.45), (66.9, y + 0.45))
    # shunt between 48 V and VM, and the transistor that sees too much current in it
    y = yc + 6.25
    b.pair('R', 'SHUNT', XC, y, 180, '48V', vm)
    b.box(vm, TOP, XC - 2.0, y - 0.8, XC - 0.95, y + 0.8)
    b.area(
        '48V',
        TOP,
        (XC + 0.95, y - 0.8),
        (66.9, y - 0.8),
        (66.9, y + 3.8),
        (64.7, y + 3.8),
        (64.7, y + 0.8),
        (XC + 0.95, y + 0.8),
    )
    b.via('48V', (65.4, y + 2.6), (66.2, y + 2.6), (65.4, y + 3.4), (66.2, y + 3.4))
    y = yc
    b.pair('R', 'R1K', 60.5, y + 0.25, 90, vm, f'PB{k}')
    b.add('Q', 'PNP', 63.1, y, 0, {1: f'PB{k}', 2: '48V', 3: f'PC{k}'})
    b.line(vm, TOP, [(58.9, y - 0.575), (60.5, y - 0.575)], 0.4)
    b.line('48V', TOP, [(62.05, y - 0.95), (62.05, y - 1.47), (65.7, y - 1.47), (65.7, y + 1.82)], 0.25)
    b.via('48V', (65.7, y + 1.82))
    b.pair('R', 'R10K', 64.3, y + 2.75, 90, f'PC{k}', f'TB{k}')
    b.line(
        f'TB{k}',
        TOP,
        [(64.3, y + 3.575), (66.0, y + 3.575), (66.72, y + 2.855), (66.72, y - 5.0), (66.2, y - 5.425)],
        0.2,
    )
    y = yc - 6.25
    b.pair('R', 'R1K', 60.45, y, 90, nx, f'TB{k}')
    b.add('Q', 'NPN', 63.2, y, 0, {1: f'TB{k}', 2: 'GND', 3: f'FLT{k}'})
    b.pair('C', 'C18P', 66.2, y, 270, f'TB{k}', 'GND')
    # inner copper
    b.box('12V', INNER, XD - 4.2, yc - 12.5, XD + 5.6, yc + 12.5)
    b.box(f'VBT{k}', INNER, XD - 9.4, yc - 12.1, XD - 4.8, yc + 12.1)
    b.box(nx, INNER, XD + 6.3, yc - 12.1, 64.0, yc + 12.4)
    b.pair('R', 'R33', XD - 9.6, yc + 5.6, 90, '12V', f'VBT{k}')
    if k in (2, 3):  # temperature between the channels
        b.pair('R', 'NTC', XD - 9.6, yc - 0.6, 90, f'T{k - 1}', 'GND')
    b.pair('C', 'C10U', XD - 9.6, yc - 6.8, 90, 'GND', '12V')
    # plug: 1 B-, 2 B+, 3 A-, 4 A+, 5 and 6 0 V, 7 brake -, 8 brake +
    b.add(
        'X',
        'PLUG',
        73.5,
        yp,
        90,
        {
            1: f'PH{k}BN',
            2: f'PH{k}BP',
            3: f'PH{k}AN',
            4: f'PH{k}AP',
            5: 'GND',
            6: 'GND',
            7: f'BR{k}',
            8: f'24V{k}',
            'M1': 'GND',
            'M2': 'GND',
        },
    )


def test_lines(b):
    """The sixteen phases on the bottom to the pads 33 to 48. They keep their order, so no line crosses another."""
    names = [(k, i) for k in (1, 2, 3, 4) for i in range(4)]
    for n, (k, i) in enumerate(names):
        net, y0 = f'PH{k}{LEGS[i]}', YC[k] + 9.375 - 6.25 * i - 3.0
        y1 = -5.0 - 0.9 * n
        x = 18.6 + 0.9 * n if n < 9 else 25.8 - 0.9 * (n - 9)
        pad = 48 - n
        px, py = pad_place(pad)
        b.field[pad] = net
        xf = -67.4 + 0.9 * (2 - n if n < 3 else n - 3)
        b.line(
            net, BOTTOM, [(XL + 2.4, y0 + 2.0), (XL + 2.4, y0), (x, y0), (x, y1), (xf, y1), (xf, py), (-68.6, py)], 0.3
        )
        b.via(net, (-68.6, py))
        b.line(net, TOP, [(-68.6, py), (px, py)], 0.3)


def processor(b):
    x, y = -10.0, 16.0
    n = {}
    for pin in (24, 49, 64, 75, 100, 6, 36, 37):
        n[pin] = '3V3'
    for pin in (23, 48, 63, 74, 99, 35):
        n[pin] = 'GND'
    for k, pins in {1: (68, 67, 66, 65), 2: (62, 61, 60, 59), 3: (45, 44, 42, 40), 4: (33, 32, 29, 28)}.items():
        for leg, pin in zip(LEGS, pins):
            n[pin] = f'IN{k}{leg}'
    for k, pin in {1: 69, 2: 71, 3: 51, 4: 53}.items():
        n[pin] = f'SD{k}'
    for k, pin in {1: 73, 2: 78, 3: 47, 4: 50}.items():
        n[pin] = f'FLT{k}'
    for k, (p, q) in {1: (57, 58), 2: (55, 56), 3: (38, 39), 4: (30, 31)}.items():
        n[p], n[q] = f'I{k}A', f'I{k}B'
    for k, (p, q) in {1: (20, 21), 2: (1, 2), 3: (85, 86), 4: (92, 94)}.items():
        n[p], n[q] = f'E{k}A', f'E{k}B'
    for k, pin in {1: 15, 2: 16, 3: 18, 4: 22}.items():
        n[pin] = f'HI{k}'
    for k, pin in {1: 70, 2: 72, 3: 43, 4: 46}.items():
        n[pin] = f'BG{k}'
    n.update(
        {
            25: 'VBUS',
            26: 'V24',
            27: 'IBR',
            52: 'T1',
            41: 'T2',
            54: 'CLON',
            14: 'NRST',
            76: 'SWDIO',
            77: 'SWCLK',
            95: 'BOOT0',
            4: 'ERR',
        }
    )
    n.update({79: 'SCK', 80: 'MISO', 81: 'MOSI', 82: 'CSN', 83: 'IRQ', 84: 'ERST', 87: 'SYNC0'})
    # the network chip is deaf until its memory is written, so the processor writes it at the first start
    n.update({88: 'SDA', 89: 'SCL'})
    b.add('U', 'MCU', x, y, 0, n)
    # 100 nF at every supply pin
    for u, v, t in (
        (-20.6, 9.0, 90),
        (-3.6, 5.6, 0),
        (0.7, 17.0, 90),
        (0.7, 22.6, 90),
        (-16.0, 26.4, 0),
        (-20.6, 19.0, 90),
        (-12.4, 5.6, 0),
    ):
        b.pair('C', 'C100N', u, v, t, '3V3', 'GND')
    b.pair('C', 'C10U', -7.8, 5.2, 0, '3V3', 'GND')
    b.pair('C', 'C10U', -3.0, 26.6, 0, '3V3', 'GND')
    b.pair('C', 'C100N', -20.8, 14.6, 90, 'NRST', 'GND')
    b.pair('R', 'R10K', -12.4, 27.0, 0, 'BOOT0', 'GND')
    # wide apart: the tracks to the bridges pass between them
    for k in range(1, 5):
        b.pair('R', 'R10K', 21.4, 17.6 - 3.6 * k, 0, f'SD{k}', 'GND')
        b.pair('R', 'R1K', 4.6 + 2.8 * (k - 1), 5.6, 90, '3V3', f'FLT{k}')
        b.pair('R', 'R10K', -14.0 + 3.0 * (k - 1), -1.6, 90, f'BG{k}', 'GND')
    b.pair('R', 'R10K', -1.6, -1.6, 90, 'CLON', 'GND')
    b.pair('R', 'R10K', 4.6, -0.6, 90, '3V3', 'T1')
    b.pair('C', 'C100N', 7.4, -0.6, 90, 'GND', 'T1')
    b.pair('R', 'R10K', 10.2, -0.6, 90, '3V3', 'T2')
    b.pair('C', 'C100N', 13.0, -0.6, 90, 'GND', 'T2')


def network(b):
    x, y = -50.0, 17.0
    n = {
        5: '3V3',
        7: '3V3',
        14: '3V3',
        20: '3V3',
        32: '3V3',
        37: '3V3',
        47: '3V3',
        4: 'GND',
        8: 'GND',
        9: 'GND',
        10: 'GND',
        41: 'GND',
        65: 'GND',
    }
    n.update(
        {
            6: '1V2',
            24: '1V2',
            38: '1V2',
            56: '1V2A',
            59: '1V2A',
            51: 'VTA',
            64: 'VTB',
            58: 'VBI',
            57: 'RBI',
            1: 'XI',
            2: 'XO',
            11: 'ERST',
        }
    )
    n.update(
        {
            13: 'MISO',
            17: 'MOSI',
            19: 'SCK',
            50: 'CSN',
            34: 'SYNC0',
            44: 'IRQ',
            42: 'SDA',
            43: 'SCL',
            45: 'RUN',
            46: 'LK1',
            48: 'LK0',
        }
    )
    n.update({53: 'TAP', 52: 'TAN', 55: 'RAP', 54: 'RAN', 60: 'RBP', 61: 'RBN', 62: 'TBP', 63: 'TBN'})
    b.add('U', 'ESC', x, y, 0, n)
    # transformers: pins 1, 2 and 6 to the chip, 5, 4 and 3 to the cable
    for u, name, vt, turned_over in (
        (-63.5, 'TB', 'VTB', 0), (-57.0, 'RB', 'VTB', 0), (-50.5, 'RA', 'VTA', 1), (-44.0, 'TA', 'VTA', 1)
    ):
        p, q = (f'{name}N', f'{name}P') if turned_over else (f'{name}P', f'{name}N')
        port, way = name[1], name[0]
        c, e = (f'W{port}{way}N', f'W{port}{way}P') if turned_over else (f'W{port}{way}P', f'W{port}{way}N')
        b.add('T', 'LAN', u, 36.0, 90, {1: p, 2: q, 6: vt, 5: c, 4: e, 3: f'CT{port}{way}'})
        b.pair('R', 'R50', u - 2.7, 40.6, 90, 'CTW', f'CT{port}{way}')
        b.pair('R', 'R50', u - 0.9, 30.6, 90, vt, f'{name}N')
        b.pair('R', 'R50', u + 0.9, 30.6, 90, vt, f'{name}P')
        b.pair('C', 'C100N', u + 2.7, 31.6, 90, 'GND', vt)
    b.pair('C', 'C100N', -41.2, 36.6, 90, 'GND', 'CTW')
    # plug of the network: columns 1 out transmit, 2 out receive, 3 in receive, 4 in transmit
    b.add(
        'X',
        'PLUG',
        -58.4,
        53.4,
        0,
        {
            1: 'WBTN',
            5: 'WBTP',
            2: 'WBRN',
            6: 'WBRP',
            3: 'WARP',
            7: 'WARN',
            4: 'WATP',
            8: 'WATN',
            'M1': 'GND',
            'M2': 'GND',
        },
    )
    b.pair('L', 'BEAD', -41.8, 23.4, 0, 'VTA', '3V3')
    b.pair('L', 'BEAD', -60.0, 24.4, 0, '3V3', 'VTB')
    b.pair('L', 'BEAD', -50.9, 25.0, 90, 'VBI', '3V3')
    b.pair('L', 'BEAD', -41.8, 21.6, 0, '1V2A', '1V2')
    b.pair('C', 'C10U', -39.6, 26.0, 90, 'GND', 'VTA')
    b.pair('C', 'C10U', -64.0, 25.0, 90, 'GND', 'VTB')
    b.pair('C', 'C100N', -56.9, 25.0, 90, 'VTB', 'GND')
    b.pair('C', 'C100N', -44.6, 24.9, 90, 'VTA', 'GND')
    b.pair('C', 'C100N', -49.4, 25.0, 90, 'VBI', 'GND')
    b.pair('C', 'C100N', -47.9, 25.0, 90, '1V2A', 'GND')
    b.pair('C', 'C10U', -41.6, 19.4, 0, '1V2A', 'GND')
    # 12.1 k for the reference current of the chip: 10 k, 1 k, 1 k, 49.9 and 49.9 ohm in a row, so no other reel is
    # needed
    b.pair('R', 'R10K', -52.4, 25.0, 90, 'RBI', 'RB1')
    b.pair('R', 'R1K', -53.9, 25.0, 270, 'RB1', 'RB2')
    b.pair('R', 'R1K', -55.4, 25.0, 90, 'RB2', 'RB3')
    b.pair('R', 'R50', -54.9, 27.8, 0, 'RB3', 'RB4')
    b.pair('R', 'R50', -52.0, 27.8, 0, 'RB4', 'GND')
    # core supply: 1 uF and 470 pF at pin 6 as the data sheet asks
    b.pair('C', 'C1U', -60.0, 16.0, 0, 'GND', '1V2')
    b.pair('C', 'C470P', -57.6, 18.2, 0, 'GND', '1V2')
    b.pair('C', 'C100N', -50.5, 8.9, 90, 'GND', '1V2')
    b.pair('C', 'C100N', -42.6, 15.0, 0, '1V2', 'GND')
    for u, v, t in ((-57.6, 14.2, 180), (-52.0, 8.9, 90), (-46.2, 8.9, 90), (-42.6, 13.4, 0), (-42.0, 17.4, 0)):
        b.pair('C', 'C100N', u, v, t, '3V3', 'GND')
    b.pair('C', 'C10U', -60.6, 12.0, 0, 'GND', '3V3')
    b.add('Y', 'XTAL', -60.0, 20.4, 0, {1: 'XI', 3: 'XO', 2: 'GND', 4: 'GND'})
    b.pair('C', 'C18P', -63.6, 19.2, 0, 'GND', 'XI')
    b.pair('C', 'C18P', -63.6, 21.6, 0, 'GND', 'XO')
    b.pair('R', 'R10K', -57.2, 11.4, 90, '3V3', 'ERST')
    b.add('U', 'ROM', -35.0, 15.4, 0, {1: 'GND', 2: 'GND', 3: 'GND', 4: 'GND', 5: 'SDA', 6: 'SCL', 7: 'GND', 8: '3V3'})
    b.pair('C', 'C100N', -35.0, 11.6, 0, 'GND', '3V3')
    b.pair('R', 'R10K', -29.6, 14.0, 90, 'SDA', '3V3')
    b.pair('R', 'R10K', -28.2, 14.0, 90, 'SCL', '3V3')
    # lamps. The pins read their level at reset: the 10 k makes it low
    for i, (net, v) in enumerate((('RUN', 36.4), ('LK0', 34.8), ('LK1', 33.2))):
        b.pair('R', 'R1K', -66.6, 29.4 - 1.6 * i, 0, f'LD{i}', net)
        b.pair('D', 'LED', -66.6, v, 0, 'GND', f'LD{i}')
        b.pair('R', 'R10K', -41.8, 11.8 - 1.4 * i, 0, net, 'GND')
    b.pair('D', 'LED', -66.6, 38.0, 0, 'GND', 'LD3')
    b.pair('R', 'R1K', -66.6, 24.6, 0, 'LD3', 'ERR')


def encoders(b):
    """Two motors for each receiver. Open inputs rest at a known level, so an encoder with single outputs works too."""
    for part, (cx, ks) in enumerate(((-24.8, (1, 2)), (10.6, (3, 4)))):
        n = {4: '3V3', 12: 'GND', 8: 'GND', 16: '3V3'}
        for (a, bb, out), (k, s) in zip(
            ((2, 1, 3), (6, 7, 5), (14, 15, 13), (10, 9, 11)), ((ks[0], 'A'), (ks[0], 'B'), (ks[1], 'A'), (ks[1], 'B'))
        ):
            n[a], n[bb], n[out] = f'Q{k}{s}P', f'Q{k}{s}N', f'E{k}{s}'
        b.add('U', 'RX', cx, 37.0, 0, n)
        b.pair('C', 'C100N', cx, 33.2, 0, '3V3', 'GND')
        i = 0
        for k in ks:
            for s in 'AB':
                for net, to in ((f'Q{k}{s}P', '3V3'), (f'Q{k}{s}N', '3V3'), (f'Q{k}{s}N', 'GND')):
                    b.pair('R', 'R10K', cx + (-8.25 + 1.5 * i), 43.4, 90, to, net)
                    i += 1
    for k, cx in {1: -37.8, 2: -17.2, 3: 3.4, 4: 24.0}.items():
        # 1 5 V, 2 A+, 3 B+, 4 24 V for the sensor, 5 0 V, 6 A-, 7 B-, 8 home
        b.add(
            'X',
            'PLUG',
            cx,
            53.4,
            0,
            {
                1: f'5V{k}',
                2: f'Q{k}AP',
                3: f'Q{k}BP',
                4: f'24V{k}',
                5: 'GND',
                6: f'Q{k}AN',
                7: f'Q{k}BN',
                8: f'HM{k}',
                'M1': 'GND',
                'M2': 'GND',
            },
        )
    for k, (u, v) in {1: (-36.6, 41.0), 2: (-14.0, 37.0), 3: (0.2, 37.0), 4: (22.4, 42.0)}.items():
        b.pair('F', 'PTC', u, v, 90, '5V', f'5V{k}')
    for k, u in {1: -32.6, 2: -10.6, 3: 3.4, 4: 18.4}.items():
        b.pair('R', 'R10K', u, 38.6, 90, f'HI{k}', f'HM{k}')
        b.pair('R', 'R1K', u, 35.4, 90, 'GND', f'HI{k}')


def amplifiers(b):
    """Current of each phase: 50 mV per ampere at the shunt, times 5.1, around half of the supply."""
    for cx, cy, (p, q) in ((9.5, 25.4, (1, 2)), (9.5, -26.2, (3, 4))):
        n = {4: '3V3', 11: 'GND'}
        for (out, neg, pos), (k, s) in zip(
            ((14, 13, 12), (8, 9, 10), (1, 2, 3), (7, 6, 5)), ((p, 'A'), (p, 'B'), (q, 'A'), (q, 'B'))
        ):
            n[out], n[neg], n[pos] = f'I{k}{s}', f'M{k}{s}', f'P{k}{s}'
        b.add('U', 'AMP', cx, cy, 0, n)
        b.pair('C', 'C100N', cx, cy + 6.0, 0, '3V3', 'GND')
        for side, k in ((1, p), (-1, q)):
            for up, s in ((1, 'A'), (-1, 'B')):
                rowsof = [
                    ('R5K1', f'I{k}{s}', f'M{k}{s}'),
                    ('R1K', f'NX{k}', f'M{k}{s}'),
                    ('R1K', f'S{k}{s}P', f'P{k}{s}'),
                    ('R10K', '3V3', f'P{k}{s}'),
                    ('R10K', 'GND', f'P{k}{s}'),
                ]
                for i, (kind, far, close) in enumerate(rowsof):
                    b.pair('R', kind, cx + side * 6.6, cy + up * (5.85 - 1.3 * i), 0 if side < 0 else 180, far, close)


def power(b):
    # plug: 1 braking resistor, 2 24 V that a stop switches off, 3 and 4 48 V, 5 24 V for the electronics, 6 to 8 0 V
    b.add(
        'X',
        'PLUG',
        -5.9,
        -53.4,
        0,
        {
            1: 'CLAMP',
            2: '24VS',
            3: '48IN',
            4: '48IN',
            5: '24VE',
            6: 'GND',
            7: 'GND',
            8: 'GND',
            'M1': 'GND',
            'M2': 'GND',
        },
    )
    b.box('48IN', TOP, -5.0, -49.9, -0.8, -42.5)
    b.pair('F', 'FUSE', 0.6, -43.9, 0, '48IN', '48V')
    b.box('48V', TOP, 2.3, -46.4, 21.35, -42.0)
    b.box('48V', TOP, 2.3, -46.4, 5.0, -39.4)
    b.via(
        '48V',
        *[(u, v) for u in (2.7, 3.6, 4.5) for v in (-41.6, -40.7, -39.8)],
        *[(u, v) for u in (14.2, 15.0) for v in (-45.6, -44.7, -43.8)],
    )
    b.area(
        '48V',
        INNER,
        (-21.4, -46.6),
        (0.4, -46.6),
        (0.4, -59.4),
        (79.4, -59.4),
        (79.4, 59.4),
        (64.7, 59.4),
        (64.7, -53.6),
        (28.0, -53.6),
        (24.0, -49.6),
        (24.0, -36.4),
        (0.4, -36.4),
        (0.4, -40.0),
        (-21.4, -40.0),
    )
    # along the lower edge the inner layer alone is too thin for 6 A
    b.box('48V', BOTTOM, 2.6, -59.3, 72.0, -56.3)
    # round the screw, and along the right edge, where the holes of the motor plugs 4 and 3 cut the inner layer
    b.box('48V', BOTTOM, 69.1, -56.3, 72.0, -52.55)
    b.box('48V', BOTTOM, 69.3, -52.55, 79.0, -49.75)
    b.box('48V', BOTTOM, 74.6, -49.75, 79.0, 1.2)
    b.via('48V', *[(u, v) for u in (75.2, 76.2, 77.2, 78.2) for v in (-26.6, -25.8, -25.0, -1.6, -0.8, 0.0)])
    b.via(
        '48V',
        *[(u, v) for u in (3.1, 4.1, 5.1, 6.1) for v in (-58.6, -57.8, -57.0)],
        *[(u, v) for u in (24.5, 25.5, 26.5, 27.5, 66.5, 67.5, 68.5, 69.5) for v in (-58.6, -57.8, -57.0)],
    )
    for u in (9.6, 20.1):
        b.pair('C', 'CAN', u, -50.9, 90, 'GND', '48V')
    b.pair('C', 'CAN', 10.9, -38.7, 270, 'GND', '48V')
    b.pair('D', 'TVS58', 19.8, -40.4, 90, '48V', 'GND')
    b.pair('R', 'R100K', 21.2, -34.4, 90, 'VBUS', '48V')
    b.pair('R', 'R5K1', 19.6, -34.4, 90, 'VBUS', 'GND')
    b.pair('C', 'C100N', 18.2, -34.4, 90, 'VBUS', 'GND')
    # braking resistor outside: lower switch, and a way back for the current of its winding
    b.add('Q', 'FET', -16.4, -45.6, 0, {1: 'GND', 2: 'GND', 3: 'GND', 4: 'GCL', 5: 'CLAMP'})
    b.pair('D', 'SS', -12.6, -43.7, 270, '48V', 'CLAMP')
    b.area(
        'CLAMP', TOP, (-15.6, -46.9), (-15.6, -45.0), (-9.75, -45.0), (-9.75, -49.9), (-11.05, -49.9), (-11.05, -46.9)
    )
    b.add('U', 'DRV', -20.0, -53.6, 0, {1: '12V', 3: 'CLON', 2: 'GND', 4: 'GND', 5: 'LCL', 6: 'GND', 8: '12V'})
    b.pair('R', 'R33', -18.2, -49.8, 0, 'LCL', 'GCL')
    b.pair('C', 'C100N', -21.6, -49.8, 0, 'GND', '12V')
    # electronics run from 48 V or from 24 V, whichever is higher
    b.pair('D', 'SS', -22.4, -41.4, 0, 'VINL', '48V')
    b.pair('D', 'SS', -22.4, -44.9, 0, 'VINL', '24VE')
    for i, (cx, out) in enumerate(((-35.0, '12V'), (-53.5, '5V'))):
        n = i + 1
        b.add(
            'U',
            'BUCK',
            cx,
            -34.8,
            0,
            {1: 'VINL', 9: 'VINL', 2: 'GND', 3: f'EN{n}', 5: f'FB{n}', 6: f'BT{n}', 7: f'SW{n}', 8: f'IS{n}'},
        )
        b.pair('C', 'C1U', cx - 6.0, -33.4, 90, 'GND', 'VINL')
        b.pair('C', 'C1U', cx - 3.2, -29.6, 0, 'GND', 'VINL')
        b.pair('R', 'SHUNT', cx + 2.4, -29.6, 0, f'IS{n}', f'IM{n}')
        b.pair('R', 'SHUNT', cx + 6.9, -29.6, 0, f'IM{n}', f'SW{n}')
        b.pair('C', 'C100N', cx + 4.8, -34.4, 90, f'BT{n}', f'SW{n}')
        b.pair('D', 'SS', cx + 7.6, -34.9, 90, f'SW{n}', 'GND')
        b.pair('L', 'COIL', cx + 5.0, -42.4, 270, f'SW{n}', out)
        b.pair('C', 'CAN', cx + 5.0, -51.8, 180, 'GND' if out == '12V' else 'CGA', out)
        if out == '5V':  # 0.1 ohm in series: the loop of the regulator is made for a capacitor that has some
            b.pair('R', 'SHUNT', cx + 12.05, -52.4, 90, 'CGA', 'CGB')
            b.pair('R', 'SHUNT', cx + 14.05, -52.4, 90, 'GND', 'CGB')
        b.pair('C', 'C10U', cx - 2.6, -53.0, 90, 'GND', out)
        for j in range(4):
            b.pair(
                'R',
                'R100K',
                cx - 6.8 + 1.6 * j,
                -40.8,
                90,
                f'EN{n}' if j == 0 else f'EE{n}{j}',
                'VINL' if j == 3 else f'EE{n}{j + 1}',
            )
        # feedback: 1.25 V times (1 + upper / lower)
        if out == '12V':
            b.pair('R', 'R10K', cx - 6.8, -46.2, 90, out, f'FB{n}')
            b.pair('R', 'R100K', cx - 5.4, -46.2, 90, out, f'FB{n}')
            b.pair('R', 'R1K', cx - 4.0, -46.2, 90, 'GND', f'FB{n}')
        else:
            for j, (p, q) in enumerate(((out, 'FC1'), ('FC1', 'FC2'), ('FC2', f'FB{n}'), (f'FB{n}', 'GND'))):
                b.pair('R', 'R10K', cx - 6.8 + 1.4 * j, -46.2, 90 if j % 2 else 270, p, q)
            b.pair('C', 'C470P', cx - 4.6, -49.4, 0, out, f'FB{n}')
    b.add('U', 'LDO', -46.0, -24.6, 0, {1: 'GND', 2: '3V3', 3: '5V', 4: '3V3'})
    b.pair('C', 'C10U', -52.0, -26.2, 180, '5V', 'GND')
    b.pair('C', 'C10U', -39.6, -23.6, 0, '3V3', 'GND')
    b.pair('C', 'C10U', -39.6, -25.6, 0, '3V3', 'GND')


def brakes(b):
    """24 V brakes, one transistor each. When it opens, the energy of the coil goes through a diode into a 28 V clamp:
    the brake shuts fast."""
    b.pair('D', 'TVS28', -8.0, -38.2, 180, 'BZ', '24VS')
    b.pair('R', 'SHUNT', -1.8, -38.6, 180, 'GND', 'BS')
    b.pair('R', 'R1K', -2.0, -36.7, 180, 'IBR', 'BS')
    b.pair('C', 'C100N', -2.0, -40.5, 180, 'GND', 'IBR')
    b.pair('R', 'R10K', -15.6, -39.0, 0, 'V24', '24VS')
    b.pair('R', 'R1K', -18.6, -39.0, 0, 'GND', 'V24')
    for k, u in {1: -24.0, 2: -17.6, 3: -11.2, 4: -4.8}.items():
        b.add('Q', 'NMOS', u + 0.6, -33.6, 90, {1: f'BG{k}', 2: 'BS', 3: f'BR{k}'})
        b.pair('D', 'SS', u, -28.4, 270, 'BZ', f'BR{k}')
        b.pair('F', 'PTC', u + 3.2, -28.6, 90, f'24V{k}', '24VS')


def field(b):
    fixed = {
        1: '48V',
        2: '48V',
        7: '24VE',
        8: '24VE',
        9: '24VS',
        10: '24VS',
        11: '12V',
        12: '5V',
        13: '3V3',
        14: 'NRST',
        15: 'SWDIO',
        16: 'SWCLK',
        19: 'TYPE',
    }
    fixed.update({n: 'GND' for n in (3, 4, 5, 6)})
    b.field.update(fixed)
    free = [n for n in range(20, 65) if n not in b.field]
    names = [f'BR{k}' for k in (1, 2, 3, 4)] + ['CLAMP'] + [f'HM{k}' for k in (4, 3, 2, 1)]
    names += [f'Q{k}{s}{p}' for k in (1, 2, 3, 4) for s in 'AB' for p in 'PN'] + ['LTB', 'LRB', 'LRA', 'LTA']
    for n, net in zip(free, names):
        b.field[n] = net
    b.pair('R', 'R10K', -66.4, 6.4, 180, 'TYPE', 'GND')
    # network: a tap of 1 k at the cable side of each transformer, too weak to disturb the signal
    for u, tap, net in (
        (-60.95, 'LTB', 'WBTP'), (-54.45, 'LRB', 'WBRP'), (-47.95, 'LRA', 'WARN'), (-41.45, 'LTA', 'WATN')
    ):
        b.pair('R', 'R1K', u, 40.6, 90, tap, net)


def board():
    b = Board()
    test_lines(b)
    processor(b)
    network(b)
    encoders(b)
    amplifiers(b)
    power(b)
    brakes(b)
    for k in (1, 2, 3, 4):
        channel(b, k)
    field(b)
    # the 3.3 V copper inside, over the whole left part
    b.area(
        '3V3',
        INNER,
        (-68.0, -33.0),
        (-59.0, -33.0),
        (-59.0, -28.4),
        (-24.0, -28.4),
        (-24.0, -20.0),
        (0.0, -20.0),
        (0.0, -35.8),
        (24.6, -35.8),
        (24.6, 46.0),
        (-68.0, 46.0),
    )
    return b


# --- groups of nets ----------------------------------------------------------------------------------------------


def group(net):
    """Nets that ride together: within a group the voltage between two nets stays below 15 V. '' stands for everything
    near 0 V."""
    if net[:2] in ('PH', 'HO', 'GH') or net[:2] == 'VB' and net[2:3].isdigit() and len(net) == 5:
        return net[2:]
    if net in ('48V', '48IN', 'VINL') or net[:2] in ('VM', 'PB') and net[2:].isdigit():
        return '48'
    if net[:2] in ('SW', 'IS', 'IM', 'BT') and net[2:].isdigit():
        return 'buck' + net[2:]
    # BR and BZ: up to 70 V while a brake coil empties
    if net in ('CLAMP', 'BZ') or net[:2] in ('PC', 'BR') and net[2:].isdigit():
        return net
    if net[:2] == 'EE':
        return '48' if net[3] == '3' else net[:3]
    return ''


def distance(a, c):
    """Smallest copper distance between two nets."""
    if a == c and a:
        return 0.0
    g, h = group(a), group(c)
    if g == h:
        return RULE['gap.copper']
    return RULE['gap.48V']


WIDTH = {
    '5V': 0.8,
    '3V3': 0.4,
    '24VS': 0.8,
    '24VE': 0.5,
    '12V': 0.5,
    'VINL': 0.8,
    'CLAMP': 0.8,
    'BS': 0.6,
    'BZ': 0.4,
    '48V': 0.6,
    '1V2': 0.3,
    '1V2A': 0.3,
    'GND': 0.3,
}
WIDTH.update(
    {f'5V{k}': 0.5 for k in range(1, 5)} | {f'24V{k}': 0.4 for k in range(1, 5)} | {f'BR{k}': 0.4 for k in range(1, 5)}
)
WIDTH.update({f'{n}{i}': 1.0 for n in ('SW', 'IS', 'IM') for i in (1, 2)})
if __name__ == '__main__':
    b = board()
    print(len(b.parts), 'parts,', len({n for p in b.parts for n in p[5].values()}), 'nets')
