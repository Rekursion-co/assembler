"""What the boards I1, F1 and C1 share: lands, kinds of parts, and a sheet to draw one piece on.

A panel is one piece drawn many times. The class Board and most lands come from the board D4.
Millimetres, x to the right, y up, seen from the side with the parts.
"""

import importlib.util
import math
from pathlib import Path

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location('d4_circuit', HERE / '../D4/circuit.py')
D4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D4)
RULE, W, D, VIA, MARKS, turned, pad_place, rows, two = (
    D4.RULE, D4.W, D4.D, D4.VIA, D4.MARKS, D4.turned, D4.pad_place, D4.rows, D4.two,
)
TOP, GROUND, INNER, BOTTOM = 0, 1, 2, 3
ALL = (TOP, GROUND, INNER, BOTTOM)

LAND = {
    **{k: D4.LAND[k] for k in ('0603', '0805', '1206', 'SOD123', 'SMA', 'SMB', 'SOT23', 'SOP8', 'ESOP8', 'TSSOP16', '1812')},
    # TI drawing DBV0005A and DBV0006A: pads of 1.1 x 0.6 mm, 2.6 mm apart
    'SOT235': (
        [('1', -1.3, 0.95, 1.1, 0.6), ('2', -1.3, 0.0, 1.1, 0.6), ('3', -1.3, -0.95, 1.1, 0.6)]
        + [('4', 1.3, -0.95, 1.1, 0.6), ('5', 1.3, 0.95, 1.1, 0.6)],
        2.9,
        3.0,
        1.45,
    ),
    'SOT236': (
        [('1', -1.3, 0.95, 1.1, 0.6), ('2', -1.3, 0.0, 1.1, 0.6), ('3', -1.3, -0.95, 1.1, 0.6)]
        + [('4', 1.3, -0.95, 1.1, 0.6), ('5', 1.3, 0.0, 1.1, 0.6), ('6', 1.3, 0.95, 1.1, 0.6)],
        2.9,
        3.0,
        1.45,
    ),
    # LR8341A, page 13: 4.05 to 4.25 mm from the leads to the tab, leads 1.5 mm apart. Pin 4 is the tab, one metal with pin 2
    'SOT89': (
        [('1', -1.7, 1.5, 1.4, 0.8), ('2', -1.7, 0.0, 1.4, 0.8), ('3', -1.7, -1.5, 1.4, 0.8), ('4', 0.9, 0.0, 3.0, 1.9)],
        4.25,
        4.6,
        1.6,
    ),
    'SOD123F': (two(1.6, 1.1, 1.2), 3.8, 1.8, 1.1),  # SMF30A: 3.5 to 3.9 mm over the leads
    'TSSOP20': (rows(20, 0.65, 2.9, 1.4, 0.4), 6.4, 6.5, 1.2),  # STM32G030, package YA: 6.4 mm over the leads
    'LQFP48': (  # STM32G070, figure of the LQFP48: 9 mm over the leads, 0.5 mm pitch, as on R1
        [(str(i + 1), -4.25, 2.75 - 0.5 * i, 1.2, 0.3) for i in range(12)]
        + [(str(i + 13), -2.75 + 0.5 * i, -4.25, 0.3, 1.2) for i in range(12)]
        + [(str(i + 25), 4.25, -2.75 + 0.5 * i, 1.2, 0.3) for i in range(12)]
        + [(str(i + 37), 2.75 - 0.5 * i, 4.25, 0.3, 1.2) for i in range(12)],
        9.0,
        9.0,
        1.6,
    ),
    'IND7': (two(2.95, 2.3, 3.4), 7.2, 6.8, 3.1),  # FXL0630: 7.0 x 6.6 mm, as on R1
    # Kyocera AVX 9296, 3 poles: two pads for each pole. Pads as in the drawing of the shop for the type with 2 poles
    'WIRE3': (
        [(str(i + 1), 3.0 * i - 3.0, v, 1.6, 2.3) for i in range(3) for v in (1.7, -1.7)],
        9.0,
        7.5,
        2.5,
    ),
    # the cap of F1 stands beside its board. Its three pads are drawn in F1/circuit.py
    'CAP': ([], 19.05, 19.05, 2.7),
}
# largest part of the body in x and y without its leads, for the picture
CORE = {
    'SOT23': (1.3, 2.9), 'SOT235': (1.6, 2.9), 'SOT236': (1.6, 2.9), 'SOT89': (2.5, 4.5), 'TSSOP20': (4.4, 6.5),
    'TSSOP16': (4.4, 5.0), 'SOD123': (2.7, 1.6), 'SOD123F': (2.8, 1.8), 'SOP8': (3.9, 4.9), 'ESOP8': (3.9, 4.9),
    'LQFP48': (7.0, 7.0), 'SMA': (4.3, 2.6), 'SMB': (4.5, 3.6),
}  # fmt: skip


def shift(shape, x, y, turn):
    """A shape of the piece at its place on the panel."""
    if shape[0] == 'p':
        return ('p', [tuple(round(a + b, 4) for a, b in zip((x, y), turned(u, v, turn))) for u, v in shape[1]])
    u, v = turned(shape[1], shape[2], turn)
    if shape[0] == 'r':
        a, b = (shape[3], shape[4]) if turn % 180 == 0 else (shape[4], shape[3])
        return ('r', round(x + u, 4), round(y + v, 4), a, b)
    p, q = turned(shape[3], shape[4], turn)
    return ('s', round(x + u, 4), round(y + v, 4), round(x + p, 4), round(y + q, 4), shape[5])


class Sheet(D4.Board):
    """One piece, or a whole board. `kinds`: kind -> (land, value)."""

    def __init__(s, kinds, test=()):
        super().__init__()
        s.kinds = kinds
        s.under = []  # round pads on the bottom: (name, net, x, y, diameter)
        s.extra = []  # pads of another form, on the top: (name, pin, net, shape)
        s.test = test  # pads of the test field in use

    def pads(s):
        out = []
        for ref, kind, x, y, turn, nets in s.parts:
            for pin, u, v, w, h in LAND[s.kinds[kind][0]][0]:
                u, v = turned(u, v, turn)
                w, h = (h, w) if turn % 180 else (w, h)
                shape = ('r', round(x + u, 4), round(y + v, 4), w / 2, h / 2)
                out.append((ref, pin, nets.get(pin, ''), (TOP,), shape))
        for name, net, x, y, wide in s.under:
            out.append((name, '1', net, (BOTTOM,), ('s', x, y, x, y, wide / 2)))
        out += [(name, pin, net, (TOP,), shape) for name, pin, net, shape in s.extra]
        for n in s.test:
            x, y = pad_place(n)
            shape = ('s', x, y, x, y, RULE['field.pad'] / 2)
            out.append((f'TP{n}', '1', s.field.get(n, ''), (TOP,), shape))
        return out

    def coil(s, net, layer, x, y, inner, turns, pitch, width, turn_way, at=-90.0, parts=40):
        """A flat coil: turn number i has the mean radius inner + i pitch. Starts inside, ends outside, both at the angle `at`.

        turn_way 1: from inside to outside against the clock. Gives both ends.
        """
        n = turns * parts
        pts = []
        for i in range(n + 1):
            a = math.radians(at + turn_way * 360.0 * i / parts)
            r = inner - pitch / 2 + pitch * i / parts
            pts.append((round(x + r * math.cos(a), 4), round(y + r * math.sin(a), 4)))
        s.line(net, layer, pts, width)
        return pts[0], pts[-1]


def nest(sheet, nets):
    """The five round pads on the bottom for the contacts of N22, pad 3 at the zero point."""
    for i, net in enumerate(nets):
        sheet.under.append((f'N{i + 1}', net, round(2.54 * (i - 2), 2), 0.0, 1.6))
