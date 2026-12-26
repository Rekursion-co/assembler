"""Tables for the module N21, from the circuit of R1: python stand.py

    big.csv, big_MV.csv, big_N.csv          parts that N21 places before the oven, with their lane and their turn
    tests.csv, tests_MV.csv, tests_N.csv    steps of the board test
    load_card.csv, load_card_N.csv          what joins the test pads during the test
    loader.json                             where the test program leaves its results

The board M is the usual one, its tables have the plain names.
"""

import csv
import json
import re

import make
from lay import c

R1 = make.R1
START = 0x20000000
# How a part lies in its tape or pocket, seen in the frame of N21, as a turn of its drawing in circuit.py. The tape moves along +y there and has its round holes at -x
LAY = {
    'HC165': (90, 'pin 1 at the round holes, behind (quadrant Q1): data sheet, tape drawing'),
    'HC595': (90, 'pin 1 at the round holes, behind (quadrant Q1): data sheet, tape drawing'),
    'IND': (0, 'ends across the tape: data sheet page 107. Has no right way round'),
    'MCU': (0, 'our own insert for the pocket plate: pin 1 at -x +y'),
    'VAC': (0, 'our own insert for the pocket plate: pin 1 at -x +y'),
}
SOCKET = (
    0,
    'assumed: long side across the tape, latch away from the feed. The maker does not show it. Look at the first reel',
)
PITCH = {
    'HC165': 8,
    'HC595': 8,
    'IND': 12,
    'MCU': 11,
    'VAC': 12,
}  # data sheets; for the pocket plate the choice of the insert
OUTSIDE = {
    'SO-16': (6.0, 9.9),
    'LQFP-48': (9.0, 9.0),
    'IND-7': (7.1, 6.6),
    'GZP': (9.6, 7.0),
}  # with leads, at a turn of 0


def put(name, head, rows):
    with open(R1 / name, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([head, *rows])


def big(variant):
    parts = {r['kind']: r for r in csv.DictReader(open(R1 / 'parts.csv', encoding='utf-8')) if r['group'] == 'board'}
    place = make.loads(parts)
    out = []
    for p in c.board().parts:
        machine, load, where = place[p['kind']]
        if p['block'] not in c.FIT[variant] or machine != 'N21':
            continue
        lay, why = LAY.get(p['kind'], SOCKET)
        x, y = OUTSIDE.get(p['shape']) or (c.LAND[p['shape']][1][0], 11.26)
        long, wide = (y, x) if lay % 180 else (x, y)
        feeder = ('L' if where[0] == 'l' else 'P') + re.search(r'\d+', where)[0]
        r = parts[p['kind']]
        out.append(
            (
                p['ref'],
                r['maker_number'],
                p['x'],
                p['y'],
                (p['turn'] - lay) % 360,
                round(long, 2),
                round(wide, 2),
                float(r['height_mm']),
                float(r['mass_g']),
                '505',
                load,
                feeder,
                PITCH.get(p['kind'], 16),
                why,
            )
        )
    return sorted(out, key=lambda r: (r[10], r[11], r[0][0], int(r[0][1:])))


VALUES = {  # name: (place in the memory, scale). The places are the numbers of the module "stand" in chip/src/lib.rs
    'ready': ('READY', 1),
    'supply_V': ('SUPPLY', 0.001),
    'logic_V': ('FEEDS', 0.001),
    'switched_V': ('FEEDS+1', 0.001),
    'twelve_V': ('FEEDS+2', 0.001),
    'halves': ('HALVES', 1),
    'inputs': ('INPUTS', 1),
    'echo': ('ECHO', 1),
    'low_least_mA': ('LOW_LEAST', 0.001),
    'low_most_mA': ('LOW_MOST', 0.001),
    'high_least_mA': ('HIGH_LEAST', 0.001),
    'high_most_mA': ('HIGH_MOST', 0.001),
    'open_least_V': ('OPEN_LEAST', 0.001),
    'vacuum_V': ('VACUUM', 0.001),
}
VALUES |= {f'AO{i + 1}_low_mA': (f'LOW+{i}', 0.001) for i in range(6)} | {
    f'AO{i + 1}_high_mA': (f'HIGH+{i}', 0.001) for i in range(6)
}
VALUES |= {f'AI{i + 7}_open_V': (f'OPEN+{i}', 0.001) for i in range(4)}


def loader():
    text = (R1 / 'chip/src/lib.rs').read_text(encoding='utf-8')
    at = {n: int(v) for n, v in re.findall(r'pub const (\w+): usize = (\d+);', text[text.index('pub mod stand') :])}
    where = lambda t: START + 4 * sum(at[w] if w in at else int(w) for w in t.split('+'))  # noqa: E731
    q = dict(
        target='stm32g0x',
        flash='0x08000000',
        reload='stm32l4x',  # flash driver of OpenOCD, for "option_load": a chip that was empty when it woke up needs it once
        ready='ready',
        values={n: [f'{where(t):#x}', 'u32', k] for n, (t, k) in VALUES.items()},
    )
    (R1 / 'loader.json').write_text(
        json.dumps(q, indent=1).replace('[\n   ', '[').replace(',\n   ', ', ').replace('\n  ]', ']') + '\n',
        encoding='utf-8',
        newline='\n',
    )


def tests(variant):
    """The inputs for "volts" end at twice the supply of N21's own processor, 6.6 V. No limit may lie above 5 V, or a voltage far too high passes.
    Each input is a load of 94 kOhm, so behind the dividers of the load card it reads 0.5 and 0.7 % low."""
    analog = variant != 'N'
    ask = lambda step, what, low, high: (step, 'ask', what, low, high)  # noqa: E731
    out = [
        ('feeds on', 'on', 'logic', '', ''),
        ('wait for the converters', 'wait', 0.5, '', ''),
        ('half of 5 V', 'volts', 1, 2.37, 2.6),
        ('3.3 V', 'volts', 2, 3.2, 3.4),
        ('resistor that says R1', 'volts', 6, 1.45, 1.85),
        ('test program', 'load', 'r1test.bin', '', ''),
        ask('3.3 V, seen by the chip', 'supply_V', 3.2, 3.4),
        ask('feed that stays on', 'logic_V', 22, 28),
        ask('feed that a stop cuts', 'switched_V', 22, 28),
    ]
    if analog:
        out += [
            ('a third of 12 V', 'volts', 3, 3.97, 4.36),
            ask('12 V, seen by the chip', 'twelve_V', 12.0, 13.2),
            ask('16 half bridges, 12 inputs, AI1 to AI4', 'halves', 65535, 65535),
            ask('six outputs at 4 mA, the lowest', 'low_least_mA', 3.8, 4.2),
            ask('six outputs at 4 mA, the highest', 'low_most_mA', 3.8, 4.2),
            ask('six outputs at 20 mA, the lowest', 'high_least_mA', 19.4, 20.6),
            ask('six outputs at 20 mA, the highest', 'high_most_mA', 19.4, 20.6),
            ask('shunts of AI7 to AI10 let go', 'open_least_V', 6.2, 6.8),
        ]
    else:
        out.append(ask('8 half bridges and 32 inputs', 'inputs', 2**32 - 1, 2**32 - 1))
    if variant == 'MV':
        out.append(ask('vacuum sensor in open air', 'vacuum_V', 4.4, 4.6))
    out += [
        ask('bytes that the bus hears of itself', 'echo', 32, 32),
        ('bus, line A', 'volts', 4, 1.9, 3.4),
        ('bus, line B', 'volts', 5, 0.0, 1.5),
        ('program for work', 'load', 'r1.bin', '', ''),
        ('feeds off', 'off', 'logic', '', ''),
    ]
    return out


def card(variant):
    out = [
        (7, 'link', 9),
        (8, 'link', 10),
        (12, '1 kOhm 0.1 % 0.25 W', 'IN1'),
        ('IN1', '1 kOhm 0.1 % 0.25 W', 5),
        (13, 'link', 'IN2'),
        (17, 'link', 'IN4'),
        (18, 'link', 'IN5'),
        (19, 'link', 'IN6'),
        (13, '10 kOhm 1 %', 19),
    ]
    out += [(56, 'link', 17)]
    pad = {n: k for k, n in c.FIELD.items()}
    if variant == 'N':
        pad |= {a: pad[b] for a, b in c.LINKS}
        half = [pad[f'S{i}{h}'] for i in range(1, 5) for h in 'AB']
        return out + [(half[i % 8], 'link', pad[f'DI{i + 1}']) for i in range(32)]
    half = [pad[f'{f}{i}{h}'] for f in 'SL' for i in range(1, 5) for h in 'AB']
    out += [(11, '2 kOhm 0.1 % 0.25 W', 'IN3'), ('IN3', '1 kOhm 0.1 % 0.25 W', 5)]
    out += [(half[i], 'link', pad[f'DI{i + 1}']) for i in range(12)]
    out += [(half[12 + i], '330 kOhm 1 %', pad[f'AI{i + 1}']) for i in range(4)]
    out += [(pad[f'AO{i + 1}'], 'link', pad[f'AI{i + 7}']) for i in range(4)]
    out += [
        (pad['AO5'], 'link', pad['AI5']),
        (pad['AO5'], '200 Ohm 0.1 % 0.25 W', 3),
        (pad['AO6'], 'link', pad['AI6']),
        (pad['AO6'], '200 Ohm 0.1 % 0.25 W', 4),
    ]
    return out


def main():
    for v in ('M', 'MV', 'N'):
        end = '' if v == 'M' else f'_{v}'
        rows = big(v)
        put(
            f'big{end}.csv',
            (
                'ref',
                'part',
                'x_mm',
                'y_mm',
                'turn_deg',
                'long_mm',
                'wide_mm',
                'high_mm',
                'gram',
                'nozzle',
                'load',
                'feeder',
                'pitch_mm',
                'lies',
            ),
            rows,
        )
        put(f'tests{end}.csv', ('step', 'kind', 'what', 'low', 'high'), tests(v))
        if v != 'MV':
            put(f'load_card{end}.csv', ('pad', 'through', 'to'), card(v))
        print(f'{v}: {len(rows)} parts for N21 in {max(r[10] for r in rows)} loads, {len(tests(v))} steps of the test')
    loader()


if __name__ == '__main__':
    main()
