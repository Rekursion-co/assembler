"""Writes what the test stand of N21 needs for our sensors and the card C1: load cards, tests*.csv and loader.json.

The inputs of the stand take 0 to 5 V and load what they measure with 94 kOhm. Its output "logic" gives 24 V.

T1, G1, I1 and F1 are panels of many boards with one processor each. All share clock and supply, and each has a data line SWDIO of its own.
So one load card serves all four, ../panel_card.csv. It has three switches with 16 ways that join the one line of the loader with one pad from 20 to 64.
`what@3` in tests.csv means piece 3 of the panel, and `places` in loader.json gives its pad. Modules/N21/src/loader.py sets the switches.
For T1, G1 and the drive boards A15 and M36 this file only spreads steps.csv, written by hand for one sensor, over all pieces with the programs of programs.csv.
"""

import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
LOAD = 94e3  # ohm of an input of the stand
FEED = 24.0, 0.08  # V of the output "logic" and how far it may be off
FIRST = 20  # pad of way 0 of the first switch
PLACE = 0x20000000


def field(name):
    return {r['net']: int(r['pad']) for r in csv.DictReader(open(HERE.parent / name / 'field.csv', encoding='utf-8')) if r['net']}


def write(name, file, head, rows):
    with open(HERE.parent / name / file, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def loader(name, target, values, places=None):
    out = dict(target=target, flash='0x08000000', reload='stm32l4x', ready='ready')
    if places:
        out['places'] = places
    out['values'] = {n: [f'{PLACE + 4 * i:#010x}', k, f] for n, i, k, f in values}
    text = json.dumps(out, indent=1)
    for n, i, k, f in values:  # one line for each value
        text = text.replace(json.dumps(out['values'][n], indent=1).replace('\n', '\n  '), json.dumps(out['values'][n]))
    (HERE.parent / name / 'loader.json').write_text(text + '\n', encoding='utf-8', newline='\n')


def divided(volts, upper, lower):
    """What an input of the stand sees behind two resistors."""
    low = lower * LOAD / (lower + LOAD)
    return volts * low / (upper + low)


def around(v, share, digits=2):
    return round(v * (1 - share), digits), round(v * (1 + share), digits)


# what the test program leaves, coil/chip/src/lib.rs, module `stand`: name, place, kind, factor
SENSOR = [('ready', 0, 'u32', 1), ('supply_V', 1, 'u32', 0.001), ('warm_C', 2, 'i16', 0.1), ('coil_a_MHz', 3, 'u32', 1e-6)]
SENSOR += [('coil_b_MHz', 4, 'u32', 1e-6), ('raw_ppm', 5, 'i32', 0.1), ('spread_ppm', 6, 'u32', 0.1)]
SWITCH = [('out_on_V', 7, 'u32', 0.001), ('out_off_V', 8, 'u32', 0.001)]

# MHz and ppm of a good board on the stand: from the models metal_switch and force_button, which check them again.
# Wide enough for the tolerance of capacitors, copper and transistors, too narrow for a missing part or a coil with a short turn
I1 = dict(coil_a_MHz=(10.0, 11.9), coil_b_MHz=(10.0, 11.9), raw_ppm=(-40000, 40000), spread_ppm=(1, 2500))
F1 = dict(coil_a_MHz=(11.6, 15.4), coil_b_MHz=(10.6, 14.2), raw_ppm=(-250000, -90000), spread_ppm=(1, 2500))


def panel(name, pieces, limits, supply, work, out):
    """Steps of a whole panel. `work`: file of the program for each board."""
    rows = [('feed on', 'on', 'logic', '', ''), ('wait for the supplies', 'wait', '0.5', '', ''), supply]
    for n in range(1, pieces + 1):
        test = f'{name.lower()}test.bin'
        rows.append((f'{n}: test program', 'load', f'{test}@{n}', '', ''))
        rows.append((f'{n}: 3.3 V, seen by the chip', 'ask', f'supply_V@{n}', 3.2, 3.4))
        rows.append((f'{n}: temperature', 'ask', f'warm_C@{n}', 5, 50))
        text = {'coil_a_MHz': 'first coil', 'coil_b_MHz': 'second coil', 'raw_ppm': 'difference of both', 'spread_ppm': 'its spread'}
        rows += [(f'{n}: {t}', 'ask', f'{k}@{n}', *limits[k]) for k, t in text.items()]
        rows += [(f'{n}: {t}', 'ask', f'{k}@{n}', *lim) for k, t, lim in out]
        rows.append((f'{n}: program for work', 'load', f'{work[n - 1]}@{n}', '', ''))
        rows.append((f'{n}: it runs', 'ask', f'ready@{n}', 1, 1))
    return rows + [('feed off', 'off', 'logic', '', '')]


HEAD, CARD = ('step', 'kind', 'what', 'low', 'high'), ('pad', 'through', 'to')
IN24, IN5 = (100e3, 15e3), (10e3, 10e3)  # ohm of the dividers of the panel card, inputs 1 and 2


def panel_card():
    """Input 1 sees the 24 V, input 2 the 5 V, input 3 the resistor of the panel at pad 19."""
    card = [('logic', 'link', 7), (7, 'link', 8), ('0V', 'link', 3), (3, 'link', 4), (4, 'link', 5), (5, 'link', 6)]
    card += [('logic', 'converter 24 V to 5 V, 1 A, LMR14030 as on C1 or a bought one', 12), ('SWCLK of the loader', 'link', 16)]
    card += [(7, '100 kOhm 1 %', 'IN1'), ('IN1', '15 kOhm 1 %', '0V'), (12, '10 kOhm 1 %', 'IN2'), ('IN2', '10 kOhm 1 %', '0V')]
    card += [(12, '10 kOhm 1 %', 19), (19, 'link', 'IN3'), ('SWDIO of the loader', 'link', 'DATA')]
    # CD74HC4067 at 3.3 V from the small computer. 10 kOhm at each enable to 3.3 V keep all three off until the loader wants one
    card += [('DATA', f'switch {k // 16 + 1}, way {k % 16}', FIRST + k) for k in range(65 - FIRST)]
    write('.', 'panel_card.csv', CARD, card)


def light(name):
    """steps.csv is written for one sensor. `once`: for the panel, `each`: for every piece, letters: for the pieces of these variants."""
    here = HERE.parent / name
    steps = list(csv.DictReader(open(here / 'steps.csv', encoding='utf-8')))
    pieces = [r for r in csv.DictReader(open(here / 'panel.csv', encoding='utf-8')) if r['swdio_pad']]
    program = {(r['panel'], r['sensor']): r['program'] for r in csv.DictReader(open(here / 'programs.csv', encoding='utf-8'))}
    first = next(i for i, r in enumerate(steps) if r['sensors'] != 'once')
    last = max(i for i, r in enumerate(steps) if r['sensors'] != 'once') + 1
    once = [[tuple(r[k] for k in HEAD) for r in part if r['sensors'] == 'once'] for part in (steps[:first], steps[last:])]
    plans = {}
    for panel in sorted({k[0] for k in program}):
        rows = []
        for q in pieces:
            n = q['sensor']
            for r in steps[first:last]:
                if r['sensors'] == 'each' or q['variant'] in r['sensors'].split():
                    what = program[panel, n] if r['what'] == 'work' else r['what']
                    rows.append((f'{n}: {r["step"]}', r['kind'], f'{what}@{n}', r['low'], r['high']))
        plans.setdefault(tuple(rows), []).append(panel)
    for f in here.glob('tests*.csv'):
        f.unlink()
    for rows, panels in plans.items():  # panels that get the same programs share one plan
        write(name, 'tests.csv' if len(plans) == 1 else f'tests_{"_".join(panels)}.csv', HEAD, [*once[0], *rows, *once[1]])
    q = json.loads((here / 'loader.json').read_text(encoding='utf-8'))
    loader(name, q['target'], [(k, (int(v[0], 0) - PLACE) // 4, v[1], v[2]) for k, v in q['values'].items()], {r['sensor']: int(r['swdio_pad']) for r in pieces})


def metal_switch():
    f = field('I1')
    low, high = around(divided(FEED[0], *IN24), FEED[1])
    out = [('out_on_V', 'output on', (19, 26)), ('out_off_V', 'output off', (0, 0.5))]
    write('I1', 'tests.csv', HEAD, panel('I1', 16, I1, ('24 V', 'volts', 1, low, high), ['i1.bin'] * 16, out))
    loader('I1', 'stm32g0x', SENSOR + SWITCH, {str(n): f[f'SWDIO_{n}'] for n in range(1, 17)})


def force_button():
    f = field('F1')
    low, high = around(divided(5.0, *IN5), 0.05)
    # one file for each panel of cap.csv: N21 calls the boards F1_44, F1_222 and F1_MIX
    for name, work in (('44', ['f1_44.bin'] * 12), ('222', ['f1_222.bin'] * 12), ('MIX', ['f1_222.bin'] * 8 + ['f1_890.bin'] * 4)):
        write('F1', f'tests_{name}.csv', HEAD, panel('F1', 12, F1, ('5 V', 'volts', 2, low, high), work, []))
    loader('F1', 'stm32g0x', SENSOR, {str(n): f[f'SWDIO_{n}'] for n in range(1, 13)})


def calibrator():
    f = field('C1')
    card = [('logic', 'link', 7), (7, 'link', 8), ('0V', 'link', 3), (3, 'link', 4), (4, 'link', 5), (5, 'link', 6)]
    card += [('SWDIO of the loader', 'link', f['SWDIO']), ('SWCLK of the loader', 'link', f['SWCLK'])]
    card += [(f['NEST'], '1 kOhm 1 %', f['SIG']), (f['NEST'], '2.2 kOhm 1 % 0.5 W', f['LOOP'])]
    card += [(f['O1'], 'link', f['X1']), (f['X1'], 'link', f['X2'])]
    card += [(f['A'], 'link', f['SA']), (f['SA'], 'link', f['SZ']), (f['B'], 'link', f['SB'])]
    for i in (1, 2):  # a bridge that gives 0.4998 mV/V
        card += [(f['A33'], '10 kOhm 0.1 %', f[f'S{i}P']), (f[f'S{i}P'], '10 Ohm 0.1 %', f[f'S{i}N'])]
        card += [(f[f'S{i}N'], '10 kOhm 0.1 %', '0V')]
    card += [(f['5V'], '10 kOhm 1 %', 'IN1'), ('IN1', '10 kOhm 1 %', '0V'), (f['3V3'], 'link', 'IN2'), (f['VREF'], 'link', 'IN3')]
    card += [(f['A'], 'link', 'IN4'), (f['B'], 'link', 'IN5'), (f['A33'], 'link', 'IN6')]
    card += [(f['3V3'], '10 kOhm 1 %', f['TYPE']), (f['TYPE'], 'link', 'IN7')]
    write('C1', 'load_card.csv', CARD, card)
    values = [('ready', 0, 'u32', 1), ('supply_V', 1, 'u32', 0.001), ('feed_V', 2, 'u32', 0.001), ('nest5_V', 3, 'u32', 0.001)]
    values += [('nest24_V', 4, 'u32', 0.001), ('out_V', 5, 'i32', 1e-6), ('loop_mA', 6, 'i32', 1e-6), ('nest_mA', 7, 'i32', 0.01)]
    values += [('cell1_mV_V', 8, 'i32', 1e-6), ('cell2_mV_V', 9, 'i32', 1e-6), ('inputs', 10, 'u32', 1), ('echo', 11, 'u32', 1)]
    values += [('line', 12, 'u32', 1), ('faults', 13, 'u32', 1)]
    loader('C1', 'stm32g0x', values)
    kind = 47e3 * LOAD / (47e3 + LOAD)
    volts = [('half of 5.1 V', 1, *around(divided(5.12, 10e3, 10e3), 0.04)), ('3.3 V', 2, 3.2, 3.4), ('reference 2.5 V', 3, 2.46, 2.54)]
    volts += [('3.3 V of the cells', 6, 3.2, 3.4), ('resistor that says C1', 7, *around(3.3 * kind / (10e3 + kind), 0.04))]
    asks = [('3.3 V, seen by the chip', 'supply_V', 3.2, 3.4), ('24 V that comes in', 'feed_V', 21, 26), ('nest at 5 V', 'nest5_V', 4.6, 5.3)]
    asks += [('nest at 24 V', 'nest24_V', 21, 26), ('voltage at contact 3 over 1 kOhm', 'out_V', 4.5, 5.2)]
    asks += [('current at contact 5 over 2.2 kOhm', 'loop_mA', 8.8, 11.6), ('current of the nest', 'nest_mA', 8.2, 12.8)]
    asks += [('bridge 1 with 0.4998 mV/V', 'cell1_mV_V', 0.496, 0.504), ('bridge 2 with 0.4998 mV/V', 'cell2_mV_V', 0.496, 0.504)]
    asks += [('output, inputs, scale lines and CAL', 'inputs', 63, 63), ('wire CAL hears itself, 25 bytes', 'echo', 25, 25)]
    asks += [('RS485 hears itself, 32 bytes', 'line', 32, 32), ('faults', 'faults', 0, 0)]
    rows = [('feed on', 'on', 'logic', '', ''), ('wait for the converters', 'wait', 0.5, '', '')]
    rows += [(t, 'volts', k, a, b) for t, k, a, b in volts] + [('test program', 'load', 'c1test.bin', '', '')]
    rows += [(t, 'ask', k, a, b) for t, k, a, b in asks]
    rows += [('RS485 A high', 'volts', 4, 2.0, 3.4), ('RS485 B low', 'volts', 5, 0, 1.0), ('program for work', 'load', 'c1.bin', '', '')]
    rows += [('it runs', 'ask', 'ready', 1, 1), ('feed off', 'off', 'logic', '', '')]
    write('C1', 'tests.csv', HEAD, rows)


if __name__ == '__main__':
    panel_card()
    light('T1')
    light('G1')
    light('A15')
    light('M36')
    metal_switch()
    force_button()
    calibrator()
