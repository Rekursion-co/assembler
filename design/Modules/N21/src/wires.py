"""Makes the settings of the rail board R1 of N21 out of wires.csv and writes setup.csv. python wires.py

R1 answers as two of the usual modules: RL8 in slot 2 (its eight outputs, OUT of jobs.py) and AI8 in slot 4 (seven inputs and the vacuum).
Load the words with electronics/R1/setup.py. What each word means: electronics/R1/core/src/setup.rs
"""

import csv
import pathlib
import re
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parents[1]
R1 = HERE.parents[2] / 'electronics/R1'
sys.path[:0] = [str(HERE / 'src'), str(R1)]
from jobs import OUT, read  # noqa: E402
from plugs import PLUGS, VARIANT  # noqa: E402

RL8, AI8, MARK, SILENCE = 26, 27, 0x5231, 30  # addresses on line 5 as in jobs.py. Silence in steps of 0.1 s
STAY = {'pump', 'vacuum', 'light_down', 'light_up'}  # these keep their state when the computer goes silent, so that no part falls


def half(net):
    """Number of a half bridge: S1A is 0, L1A is 8."""
    return (net[0] == 'L') * 8 + 2 * (int(net[1]) - 1) + (net[2] == 'B')


def main():
    rows, wrong, used = [r for r in read(HERE / 'wires.csv') if r['board'] == 'R1'], [], {}
    for r in rows:
        if r['socket'] in PLUGS and r['pin']:
            j, pin = r['socket'], int(r['pin'])
            if j not in VARIANT['M'] or PLUGS[j][pin - 1] != r['net']:
                wrong.append(f'{r["wire"]}: {j} pin {pin} is {PLUGS[j][pin - 1]} and not {r["net"]}')
            if used.setdefault((j, pin), r['wire'] + r['device_end']) != r['wire'] + r['device_end']:
                wrong.append(f'{j} pin {pin} has two wires')
    out, analog, mask = [0] * 8, [0] * 8, 0
    for name, (_, channel) in OUT.items():
        nets = sorted(r['net'] for r in rows if r['job'] == name and re.fullmatch('[SL][1-4][AB]', r['net']))
        both = name in ('pump', 'logic', 'motor')  # A goes to 24 V and B to 0 V. The others pull their output to 0 V
        if not nets or (not both and len(nets) != 1) or (both and nets[0][2] != 'A'):
            wrong.append(f'{name} is on {nets}')
            continue
        out[channel - 1] = (0x20 | half(nets[0]) // 2 if both else 0x10 | half(nets[0])) << 8
        # numbers of whole bridges: S1 to S4 are 0 to 3, L1 to L4 are 4 to 7
        if name not in STAY:
            mask |= 1 << channel - 1
    for r in rows:
        if r['job'].startswith('volts '):
            analog[int(r['job'][6:]) - 1] = int(r['net'][2:])
        if r['net'] == 'VAC':
            analog[7] = 0x40
    if 0 in analog:
        wrong.append('an input has no wire')
    words = [MARK, SILENCE << 8 | 2, 2 << 8 | RL8, *out, mask, 3 << 8 | AI8, *analog, 0]
    for w in wrong:
        print('WRONG', w)
    if not wrong:
        with open(HERE / 'setup.csv', 'w', encoding='utf-8', newline='') as f:
            csv.writer(f, lineterminator='\n').writerows([('rail', 'board', 'variant', 'words'), ('N21', 1, 'MV', ' '.join(f'{x:04X}' for x in words))])
        print('setup.csv written')
    return len(wrong)


if __name__ == '__main__':
    raise SystemExit(main())
