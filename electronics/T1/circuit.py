"""The circuit of the distance sensor T1. One board for all four ranges: only the printed cell with its lenses and the program differ.

Frame as in optics.py: mm from the rear left corner, x along the long side, y towards the target.
"""

import csv
import pathlib

import kit

HERE = pathlib.Path(__file__).resolve().parent
O = {(r['variant'], r['name']): r['value'] for r in csv.DictReader(open(HERE / 'optics.csv', encoding='utf-8'))}
of = lambda name: float(O['all', name])  # noqa: E731
W, D = 44.0, 25.0
VARIANTS = ('T30', 'T25', 'T60', 'T100')
SCREWS = [(3.5, 3.5), (40.5, 21.5)]  # M3, 37 x 18 mm apart as in the HG-C1000. Holes of 4.2 mm: sleeves of the cover press in, the screw goes through them
PINS = [(13.0, 11.5), (13.0, 23.6), (25.3, 23.2), (34.5, 16.6), (31.2, 5.6), (42.6, 14.9)]
# the feet of the optic cell press in here. They stand under the beam and in the line of the second lens, so that the plastic can grow without moving a lens sideways
VALUE = {
    'R1': 'P75K', 'R2': 'P10K', 'R23': 'R1K5', 'R24': 'R1K5', 'R3': 'R56', 'R4': 'R56', 'R5': 'R56', 'R6': 'P10K', 'R7': 'R100', 'R8': 'R100', 'R9': 'R100',
    'R10': 'P10K', 'R11': 'P75K', 'R12': 'P100K', 'R13': 'P100K', 'R14': 'P100K', 'R15': 'P100K', 'R16': 'P100K', 'R17': 'P100',
    'R18': 'R100', 'R19': 'R100', 'R20': 'R100', 'R21': 'R1K5',
    'C1': 'C1U', 'C2': 'C1U', 'C3': 'C100N', 'C4': 'C10U', 'C5': 'C10U', 'C6': 'C10U', 'C7': 'C100N', 'C8': 'C10U', 'C9': 'C1U',
    'C10': 'C100N', 'C11': 'C10U', 'C12': 'C100N', 'C13': 'C100N', 'C14': 'C1U', 'C15': 'C100N', 'C16': 'C100N',
}  # fmt: skip
SHAPE = {'C1': '0805', 'C2': '0805', 'C9': '0805', 'C14': '0805', 'R3': '0805', 'R4': '0805', 'R5': '0805', 'R17': '0805'}


def unit(places=None):
    u = kit.Unit(
        'T1',
        W,
        D,
        15.0,
        ('P24', 'GND', 'SWCLK', 'SWDIO'),
        wide={'P24': 0.5, 'V24': 0.5, 'SW': 0.6, 'V5': 0.5, 'LAMPK': 0.5, 'LAMPA': 0.5, 'MA': 0.3, 'OUT': 0.3, 'DRV': 0.3},
    )
    u.holes = [(x, y, 4.2) for x, y in SCREWS] + [(x, y, 1.5) for x, y in PINS]
    u.nest = [(21.0 + 2.54 * (i - 2), 12.5, n) for i, n in enumerate(('P24', 'GND', 'OUT', 'CAL', 'MA'))]
    lamp = of('beam.x'), of('led.y')
    u.joined = [('U3.4', 'C7.2'), ('U3.3', 'C7.1')]
    u.keep = [
        kit.G.box(lamp[0] - 3.6, lamp[1] - 3.4, lamp[0] + 3.6, lamp[1] + 3.4),  # wall of the cell around the lamp
        kit.G.box(32.4, 6.2, 43.6, 13.8),  # and around the image chip
        *[kit.G.box(x - 3.1, y - 3.1, x + 3.1, y + 3.1) for x, y in SCREWS],  # feet of the cover
        *[kit.G.box(x - 1.1, y - 1.1, x + 1.1, y + 1.1) for x, y in PINS],
    ]
    # wires at the rear
    for i, (ref, net) in enumerate((('J1', 'P24'), ('J2', 'GND'), ('J3', 'OUT'), ('J4', 'MA'))):
        u.add(ref, 'POKE', 'POKE', 19.0 + 3.0 * i, 4.3, 270, p1=net)
    u.add('D4', 'LAMP', '2835', *lamp, 0, p1='LAMPK', p2='LAMPA')
    u.add('U4', 'CHIP', 'S13131', of('chip.x'), of('chip.y'), of('chip.turn'), p1='CLK', p2='VCP', p3='GND', p4='VIDEO', p6='V33', p8='ST')
    # 24 V in, 5 V and 3.3 V
    u.add('D1', 'SCH', 'SOD-323', p1='V24', p2='P24')  # pin 1 is the cathode
    u.add('D2', 'TVS', 'SOD-123FL', p1='V24', p2='GND')
    u.add('U1', 'BUCK', 'SOT-23-6', p1='BOOT', p2='GND', p3='FB', p5='V24', p6='SW')
    u.add('D3', 'SCH', 'SOD-323', p1='SW', p2='GND')
    u.add('L1', 'COIL', 'IND-4', p1='SW', p2='V5')
    u.add('U2', 'LDO', 'SOT-23-5', p1='V5', p2='GND', p3='V5', p5='V33')
    # processor
    u.add(
        'U3', 'MCU', 'QFN-28', p3='V33', p4='GND', p20='SWDIO', p21='SWCLK', p6='VIDA', p7='TEMP', p12='LAMP', p16='CLKM', p17='STM',
        p22='SYNC', p23='SCK', p25='MOSI', p26='CALM', p27='SHOW',
    )  # fmt: skip
    # the lamp: three resistors set its current, so that no single fault makes it much brighter
    u.add('T1', 'NFET', 'SOT-23', p1='LAMP', p2='GND', p3='LAMPK')
    # outputs: reference, converter, two amplifiers, one follower for the current
    u.add('U5', 'REF', 'SOT-23', p1='V5', p2='VREF', p3='GND')
    u.add('U6', 'DAC', 'MSOP-8', p1='V5', p2='VREF', p3='DACV', p4='DACV', p5='SYNC', p6='SCK', p7='MOSI', p8='GND')
    u.add('U7', 'AMP', 'SO-8', p1='VOA', p2='VFB', p3='DACV', p4='GND', p5='IP', p6='IN', p7='BASE', p8='V24A')
    u.add('T2', 'NPN', 'SOT-89', p1='BASE', p2='V24A', p3='DRV')
    u.add('D5', 'ZEN', 'SOD-323', p1='V24A', p2='GND')
    u.add('R22', 'NTC', '0603', p1='TEMP', p2='GND')
    u.add('H1', 'LED', '0603', p1='GND', p2='SHOWA')
    two = lambda ref, a, b: u.add(ref, VALUE[ref], SHAPE.get(ref, '0603'), p1=a, p2=b)  # noqa: E731
    two('R1', 'V5', 'FB')  # 0.765 V x (1 + 75 / 13) = 5.18 V
    two('R2', 'FB', 'FBA')
    two('R23', 'FBA', 'FBB')
    two('R24', 'FBB', 'GND')
    for r in ('R3', 'R4', 'R5'):
        two(r, 'V5', 'LAMPA')
    two('R6', 'LAMP', 'GND')
    two('R7', 'CLKM', 'CLK')
    two('R8', 'STM', 'ST')
    two('R9', 'VIDEO', 'VIDA')
    two('R10', 'V33', 'TEMP')
    two('R11', 'VOA', 'VFB')  # 0 to 3 V becomes 0 to 5.25 V
    two('R12', 'VFB', 'GND')
    two('R13', 'DACV', 'IP')  # current pump: 10 mA for each volt into 100 ohm
    two('R14', 'IP', 'MA')
    two('R15', 'IN', 'GND')
    two('R16', 'IN', 'DRV')
    two('R17', 'DRV', 'MA')
    two('R18', 'V24', 'V24A')
    two('R19', 'VOA', 'OUT')
    two('R20', 'CAL', 'CALM')
    two('R21', 'SHOW', 'SHOWA')
    two('C1', 'V24', 'GND')
    two('C2', 'V24', 'GND')
    two('C3', 'BOOT', 'SW')
    two('C4', 'V5', 'GND')
    two('C5', 'V5', 'GND')
    two('C6', 'V33', 'GND')
    two('C7', 'V33', 'GND')
    two('C8', 'V33', 'GND')
    two('C9', 'VCP', 'GND')
    two('C10', 'V33', 'GND')
    two('C11', 'V33', 'GND')
    two('C12', 'V5', 'GND')
    two('C13', 'VREF', 'GND')
    two('C14', 'V24A', 'GND')
    two('C15', 'OUT', 'GND')
    two('C16', 'MA', 'GND')
    if places:
        kit.module(kit.HERE / 'place.py', 'place').read(places, u)
    return u


WEIGHT = {'SW': 4, 'BOOT': 3, 'FB': 2, 'VIDEO': 2, 'VIDA': 3, 'VCP': 3}
NEAR = [
    ('C7', '1', 'U3', '3', 3), ('C7', '2', 'U3', '4', 3), ('C8', '1', 'U3', '3', 1), ('C1', '1', 'U1', '5', 3), ('C1', '2', 'U1', '2', 2),
    ('D3', '2', 'C1', '2', 1), ('C2', '1', 'D1', '1', 2), ('D2', '1', 'D1', '1', 1), ('C4', '1', 'L1', '2', 2), ('C5', '1', 'U2', '1', 2),
    ('C6', '1', 'U2', '5', 2), ('C9', '1', 'U4', '2', 2), ('C10', '1', 'U4', '6', 3), ('C11', '1', 'U4', '6', 1), ('C12', '1', 'U6', '1', 2),
    ('C13', '1', 'U6', '2', 2), ('C14', '1', 'U7', '8', 2), ('R22', '1', 'U4', '1', 1), ('R3', '2', 'D4', '2', 1),
]  # fmt: skip

PANELS = 2
STUFF_OF = ('T1',)
TYPE = 10  # kOhm
PROGRAMS = [(f't1_{n}.bin', f'T{n}') for n, k in ((30, 9), (25, 3), (60, 1), (100, 1)) for _ in range(k)]  # one spare, a T30
FEED = {
    'CHIP': (8, 'data sheet: pin 1 at the round holes. Nozzle on the film over the window'),
    'POKE': (4, 'NO DATA: look at the first reel'),
}


def count(needed, _):
    return sum(needed.values())


def nest():
    """Places for N22. x from the middle of pad 3 along the row, y towards the target, z from the bottom of the board."""
    x0, y0 = 21.0, 12.5
    top = 18.0  # flat top of the cover
    out = []
    for v in VARIANTS:
        near, mid, far = (float(O[v, k]) for k in ('near', 'middle', 'far'))
        out += [
            [v, 'clamp', 0, 0, top, 'flat top of the cover, free for 4 x 7 mm. 5 N at most'],
            [v, 'nozzle', 0, 6, top, 'the same flat top, free for 5 x 5 mm. Near the middle of mass'],
            [v, 'beam', of('beam.x') - x0, D - y0, of('beam.z'), f'goes to +y. Middle of the range {mid:g} mm from this point, range {near:g} to {far:g} mm. The light comes back at x = {float(O[v, "lens2.x"]) - x0:.1f}: keep x from -11 to +15 free up to the target'],
            [v, 'corner_low', -x0, -y0, 0, 'wires leave at the rear, -y. None is fitted yet'],
            [v, 'corner_high', W - x0, D - y0, top, 'front of the sensor: y'],
        ]  # fmt: skip
    return out
