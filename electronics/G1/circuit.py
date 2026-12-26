"""The circuit of the light gate G1. One board for the sender (S), the receiver (R) and the one that looks at a surface (X): only the stuffing differs.

Frame: mm from the end with the wires, x along the board, y across, light leaves and comes in upwards at the other end.
"""

import kit

W, D = 29.5, 10.0
SPREAD = 1.85  # mm: lamp and eye stand this far from the middle line. Sender and receiver look at each other: turned round, the two fall on one line
EYES = 26.4  # mm: their place along the board
PAD3 = 14.75  # mm: contact 3 of the nest. The board lies there with the light to -x, because the lever of N22 comes from +x. So contact 1 is the pad nearest to the light
STUFF = {  # what each variant leaves out
    'S': {'R4', 'U4'},  # sender: no eye
    'R': {'R1', 'R2', 'R3', 'C4', 'D2'},  # receiver: no lamp
    'X': set(),
}
VALUE = {
    'U1': 'MCU', 'U2': 'LDO', 'U4': 'EYE', 'D2': 'IRED', 'D1': 'SCH', 'T1': 'PNP2', 'T2': 'NPN2', 'H1': 'LED',
    'J1': 'POKE', 'J2': 'POKE', 'J3': 'POKE', 'C1': 'C1U', 'C2': 'C10U', 'C3': 'C100N', 'C4': 'C10U',
    'R1': 'R33', 'R2': 'R15', 'R3': 'R1K', 'R4': 'R100K', 'R5': 'R9R1', 'R6': 'R22K', 'R7': 'R47K', 'R8': 'R10K',
    'R9': 'R100', 'R10': 'R100K', 'R11': 'R22K', 'R12': 'R1K5',
}  # fmt: skip
SHAPE = {
    'U1': 'QFN-28', 'U2': 'SOT-23-5', 'U4': 'EYE', 'D2': 'EYE', 'D1': 'SOD-323', 'T1': 'SOT-363', 'T2': 'SOT-363',
    'J1': 'POKE', 'J2': 'POKE', 'J3': 'POKE', 'C1': '0805', 'C2': '0603', 'C4': '0603',
}  # fmt: skip
HIGH = {'EYE': 2.77, 'POKE': 1.7}


def unit(places=None):
    """Nets: P24 wire of 24 V, V24 behind the diode, V33, VL store of the lamp, OUT, CAL."""
    u = kit.Unit('G1', W, D, 5.0, ('SWDIO', 'SWCLK', 'GND', 'P24'), wide={'P24': 0.4, 'OUT': 0.3, 'V24': 0.4, 'VL': 0.4, 'LK': 0.4})
    # the holes of the cap: two pins press in
    u.holes = [(22.3, 1.2, 1.1), (22.3, 8.8, 1.1)]
    # nest: 24 V, 0 V, OUT, CAL, free. Under the optical end, where few holes are needed
    u.nest = [(PAD3 + 2.54 * (2 - i), 5.0, n) for i, n in enumerate(('P24', 'GND', 'OUT', 'CAL', ''))]
    for ref, y, net in (('J1', 8.45, 'P24'), ('J2', 5.3, 'GND'), ('J3', 1.55, 'OUT')):
        u.add(ref, 'POKE', 'POKE', 4.3, y, 180, p1=net)  # the wire goes in at the large pad
    u.add('D2', 'IRED', 'EYE', EYES, D / 2 + SPREAD, 0, p1='LK', p2='VLA')  # pin 1 is the cathode, at the mark
    u.add('U4', 'EYE', 'EYE', EYES, D / 2 - SPREAD, 0, p1='V33', p2='EYE')
    u.joined = [('U1.4', 'C3.2'), ('U1.3', 'C3.1'), ('X3.1', 'J2.1')]
    many = dict(p3='V33', p4='GND', p20='SWDIO', p21='SWCLK')
    u.add('U1', 'MCU', 'QFN-28', **many, p6='EYE', p7='OUTM', p13='LAMP', p24='ON', p26='CALM', p27='SHOW')
    u.add('U2', 'LDO', 'SOT-23-5', p1='V24', p2='GND', p5='V33')
    u.add('D1', 'SCH', 'SOD-323', p1='V24', p2='P24')  # pin 1 is the cathode
    # the pair T1: one half carries the output, the other takes its base away when more than 70 mA flow
    u.add('T1', 'PNP2', 'SOT-363', p1='SENSE', p2='BASE', p3='BASE', p4='V24', p5='SENSE', p6='OUT')
    u.add('T2', 'NPN2', 'SOT-363', p1='GND', p2='ONB', p3='LK', p4='GND', p5='LAMPB', p6='PULL')
    two = lambda ref, a, b: u.add(ref, VALUE[ref], SHAPE.get(ref, '0402'), p1=a, p2=b)  # noqa: E731
    two('R5', 'V24', 'SENSE')
    two('R6', 'BASE', 'PULL')
    two('R7', 'V24', 'BASE')
    two('R8', 'ON', 'ONB')
    two('R10', 'OUT', 'OUTM')
    two('R11', 'OUTM', 'GND')  # 24 V at the output is 4.3 V at the pin, which takes 5 V as a digital input
    two('R9', 'CAL', 'CALM')
    two('R1', 'V33', 'VL')
    two('R2', 'VL', 'VLA')
    two('R3', 'LAMP', 'LAMPB')
    two('R4', 'EYE', 'GND')
    two('R12', 'SHOW', 'SHOWA')
    u.add('H1', 'LED', '0402', p1='GND', p2='SHOWA')
    two('C1', 'V24', 'GND')
    two('C2', 'V33', 'GND')
    two('C3', 'V33', 'GND')
    two('C4', 'VL', 'GND')
    if places:
        kit.module(kit.HERE / 'place.py', 'place').read(places, u)
    return u


NEAR = [
    ('C3', '1', 'U1', '3', 3), ('C3', '2', 'U1', '4', 3), ('C1', '1', 'U2', '1', 2), ('C1', '2', 'U2', '2', 1),
    ('C2', '1', 'U2', '5', 2), ('C4', '1', 'R2', '1', 2), ('R4', '1', 'U4', '2', 3),
]  # fmt: skip

PANELS = 3
STUFF_OF = ('S', 'R', 'X')
TYPE = 1.5  # kOhm
PROGRAMS = {'S': ('g1_s.bin', 'sender'), 'R': ('g1_r.bin', 'receiver'), 'X': ('g1_x.bin', 'surface')}
TOP = 4.8  # mm: flat top of the cap above the bottom of the board
FEED = {
    'IRED': (4, 'data sheet: look at the first reel for the side of the mark'),
    'EYE': (4, 'data sheet: look at the first reel for the side of the mark'),
    'POKE': (4, 'NO DATA: look at the first reel'),
}


def count(needed, v):
    return needed[v]


def nest():
    """Places for N22. x from the middle of pad 3 along the row to pad 5, z from the bottom of the board. The light goes up. Against the frame of the board everything is turned by half a turn."""
    x0, y0 = PAD3, D / 2
    lamp, eye = (round(x0 - EYES, 2), -SPREAD), (round(x0 - EYES, 2), SPREAD)
    say = {
        'S': (lamp, 'sends upwards, +z, 12 degrees to each side at half light. Needs opposite: an eye, or a G1 receiver 100 mm above'),
        'R': (eye, 'looks upwards, +z, 15 degrees to each side at half light. Needs opposite: a G1 sender that sends 100 nW/mm2 at this place, and nothing'),
        'X': ((lamp[0], 0.0), 'looks upwards, +z. Needs opposite: white card 15.0 mm above this point, then nothing within 200 mm'),
    }
    out = []
    for v in STUFF_OF:
        (x, y), note = say[v]
        out += [
            [v, 'clamp', 0, 0, TOP, 'flat top of the cap, free for 4 x 7 mm. The lever comes from +x, the light passes at x = -10.4 and less'],
            [v, 'nozzle', -5, 0, TOP, 'the same flat top, free for 5 x 5 mm'],
            [v, 'beam', x, y, TOP, note],
            [v, 'corner_low', round(x0 - W, 2), y0 - D, 0, 'end with the light'],
            [v, 'corner_high', x0, y0, TOP, 'end with the wires. None is fitted yet'],
        ]
    return out
