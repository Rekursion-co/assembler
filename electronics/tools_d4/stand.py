"""Writes what the test stand of N21 needs for the board D4: load_card.csv (resistors in place of the motors), tests.csv
(the steps) and loader.json
(where the test program leaves its results, see chip/src/bin/d4test.rs).

The inputs of the stand take 0 to 5 V and load what they measure with 94 kOhm. Its output "logic" gives 24 V, "motor"
gives a signal of 24 V. The 48 V reach the
card all the time, through a fuse of 2 A, and the card switches them.
"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
D4 = HERE / '../D4'
sys.path.insert(0, str(D4))
import circuit as C  # noqa: E402

PAD = {net: pad for pad, net in C.board().field.items()}
LOAD = 94e3  # ohm of an input of the stand: two of 47 kOhm on its board R1
# as in d4test.rs: + line on the node of this brake, - line on that one
WIRES = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3), (2, 0), (3, 1)]


def card():
    out = [
        ('logic', 'link', 7),
        (7, 'link', 8),
        (7, 'link', 9),
        (9, 'link', 10),
        ('0V', 'link', 3),
        (3, 'link', 4),
        (4, 'link', 5),
        (5, 'link', 6),
    ]
    # switch for the 48 V, off when "motor" is off or open
    out += [
        ('48V', 'P-channel transistor, 100 V, IRF9540 class: source to drain, gate at GATE', 'FEED'),
        ('48V', '10 kOhm', 'GATE'),
        ('48V', 'Zener diode 12 V, cathode at 48V', 'GATE'),
        ('GATE', '10 kOhm 0.5 W', 'PULL'),
        ('PULL', 'N-channel transistor, 100 V, IRL510 class: drain to source, gate at SIGNAL', '0V'),
        ('motor', '22 kOhm', 'SIGNAL'),
        ('SIGNAL', '10 kOhm', '0V'),
        ('FEED', '10 Ohm 5 W', 1),
        (1, 'link', 2),
        (1, '1 kOhm 5 W', '0V'),
    ]
    # inputs of the stand
    out += [
        (12, '10 kOhm 1 %', 'IN1'),
        ('IN1', '10 kOhm 1 %', '0V'),
        (13, '1 kOhm', 'IN2'),
        (11, '33 kOhm 1 %', 'IN3'),
        ('IN3', '10 kOhm 1 %', '0V'),
    ]
    out += [(13, '10 kOhm 1 %', 19), (19, 'link', 'IN4')]
    out += [
        (1, '470 Ohm 5 W', PAD['CLAMP']),
        (PAD['CLAMP'], '100 kOhm 1 %', 'IN5'),
        ('IN5', '10 kOhm 1 %', '0V'),
        (1, '100 kOhm 1 %', 'IN6'),
        ('IN6', '10 kOhm 1 %', '0V'),
    ]
    # the four network windings at the cable side: 3.3 V in at one, out at the three others
    out += [(13, 'link', PAD['LTA'])] + [(PAD[n], '10 kOhm 1 %', 'IN7') for n in ('LRA', 'LTB', 'LRB')] + [
        ('IN7', '10 kOhm 1 %', '0V')
    ]
    for k in (1, 2, 3, 4):
        out += [(PAD[f'PH{k}{leg}'], '100 Ohm 1 % 5 W', f'STAR{k}') for leg in C.LEGS]
        out += [
            (PAD[f'PH{k}AP'], '2.2 Ohm 2 W, stands pulses of 20 A', f'RUSH{k}'), (f'RUSH{k}', '10 uF 100 V film', '0V')
        ]
    for k in (1, 2, 3, 4):
        out += [(7, '150 Ohm 5 W', PAD[f'BR{k}']), (PAD[f'BR{k}'], 'link', PAD[f'HM{k}'])]
    for n, (a, b) in enumerate(WIRES):
        name = f'Q{n // 2 + 1}{"AB"[n % 2]}'
        out += [
            (PAD[f'BR{a + 1}'], '33 kOhm 1 %', PAD[name + 'P']),
            (PAD[name + 'P'], '3.3 kOhm 1 %', '0V'),
            (PAD[f'BR{b + 1}'], '47 kOhm 1 %', PAD[name + 'N']),
        ]
    return out


def divided(v, upper, lower):
    """What an input of the stand shows behind two resistors."""
    low = lower * LOAD / (lower + LOAD)
    return v * low / (upper + low)


def taps(broken=0):
    """The same for the network windings: 1 kOhm at each tap, 50 Ohm from each middle to the common point."""
    way = 1000 + 50 + 10e3
    low = 10e3 * LOAD / (10e3 + LOAD)
    return 3.3 * low / (low + way / (3 - broken) + 1050)


PLACES = [
    'ready',
    'bus_V',
    'brakes_V',
    'hot1_C',
    'hot2_C',
    'rest_least',
    'rest_most',
    'uppers',
    'lowers',
    'gain_least',
    'gain_most',
    'trips_up_least',
    'trips_up_most',
]
PLACES += ['trips_down_least', 'trips_down_most', 'homes', 'brakes_A', 'encoders', 'chip', 'memory', 'network'] + [
    f'amps_{k}{w}' for k in (1, 2, 3, 4) for w in 'AB'
]
WHOLE = {
    'ready',
    'uppers',
    'lowers',
    'trips_up_least',
    'trips_up_most',
    'trips_down_least',
    'trips_down_most',
    'homes',
    'encoders',
    'chip',
    'memory',
    'network',
}


def steps():
    def volts(name, n, low, high):
        assert 0 <= low < high <= 5.0
        return (name, 'volts', n, round(low, 2), round(high, 2))

    v5, v12, v48 = (lambda v: divided(v, 10e3, 10e3)), (lambda v: divided(v, 33e3, 10e3)), (
        lambda v: divided(v, 100e3, 10e3)
    )
    out = [
        ('24 V on', 'on', 'logic', '', ''),
        ('wait for the regulators', 'wait', 0.5, '', ''),
        volts('5 V', 1, v5(4.8), v5(5.25)),
        volts('3.3 V', 2, divided(3.2, 1e3, 1e12), divided(3.4, 1e3, 1e12)),
        volts('12 V', 3, v12(12.0), v12(13.2)),
        volts('resistor that says D4', 4, 0.96 * divided(3.3, 10e3, 10e3), 1.04 * divided(3.3, 10e3, 10e3)),
        volts('windings of the network', 7, 0.97 * taps(), 1.03 * taps()),
        volts('48 V still away', 6, 0, v48(3)),
        ('48 V on', 'on', 'motor', '', ''),
        ('wait for the capacitors', 'wait', 0.5, '', ''),
        volts('48 V there', 6, v48(44.5), v48(50)),
        volts('braking resistor off without a program', 5, v48(43), v48(50)),
        ('test program', 'load', 'd4test.bin', '', ''),
    ]
    limits = {
        'network chip answers: LAN9252': ('chip', 0x9252, 0x9252),
        'its memory is written': ('memory', 1, 1),
        'it has read its memory': ('network', 1, 1),
        '48 V, seen by the chip': ('bus_V', 44, 50),
        '24 V of the brakes': ('brakes_V', 22, 26),
        'temperature at channel 2': ('hot1_C', 5, 50),
        'temperature at channel 3': ('hot2_C', 5, 50),
        'eight amplifiers at rest, the lowest': ('rest_least', 2020, 2140),
        'eight amplifiers at rest, the highest': ('rest_most', 2020, 2140),
        'sixteen upper transistors': ('uppers', 65535, 65535),
        'sixteen lower transistors': ('lowers', 65535, 65535),
        'eight currents against the resistors, the smallest': ('gain_least', 0.92, 1.08),
        'eight currents against the resistors, the largest': ('gain_most', 0.92, 1.08),
        'fast switch-off at the 48 V side, fewest times': ('trips_up_least', 2, 60),
        'fast switch-off at the 48 V side, most times': ('trips_up_most', 2, 60),
        'fast switch-off at the 0 V side, fewest times': ('trips_down_least', 2, 60),
        'fast switch-off at the 0 V side, most times': ('trips_down_most', 2, 60),
        'four brakes and four home inputs, all sixteen sets': ('homes', 65535, 65535),
        'four brakes together, at 24 V': ('brakes_A', 0.56, 0.72),
        'eight encoder inputs, all sixteen sets': ('encoders', 65535, 65535),
    }
    out += [(name, 'ask', *v) for name, v in limits.items()]
    out += [
        volts('braking resistor on', 5, 0, 0.1),
        ('program for work', 'load', 'd4.bin', '', ''),
        volts('braking resistor off again', 5, v48(43), v48(50)),
        ('48 V off', 'off', 'motor', '', ''),
        ('wait until the capacitors are empty', 'wait', 1.5, '', ''),
        volts('below 10 V before the probes lift', 6, 0, v48(10)),
        ('24 V off', 'off', 'logic', '', ''),
    ]
    return out


def write(name, head, rows):
    with open(D4 / name, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


if __name__ == '__main__':
    assert taps(1) < 0.94 * taps()
    write('load_card.csv', ('pad', 'through', 'to'), card())
    write('tests.csv', ('step', 'kind', 'what', 'low', 'high'), steps())
    lines = [
        f'  "{n}": ["{0x2000_0000 + 4 * i:#x}", "{"u32" if n in WHOLE else "f32"}", 1]' for i, n in enumerate(PLACES)
    ]
    text = (
        '{\n "target": "stm32g4x",\n "flash": "0x08000000",\n "reload": "stm32l4x",\n "ready": "ready",\n "values": {\n'
        + ',\n'.join(lines)
        + '\n }\n}\n'
    )
    known = json.loads(text)['values']
    assert all(r[2] in known for r in steps() if r[1] == 'ask')
    (D4 / 'loader.json').write_text(text, encoding='utf-8', newline='\n')
    print(len(card()), 'links,', len(steps()), 'steps')
