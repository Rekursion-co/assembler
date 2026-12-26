"""Writes wires.csv of N22: every wire with both ends, and looks each one up in the lists of nets of the boards D4 and C1. python wires.py"""

import csv
import pathlib

HERE = pathlib.Path(__file__).resolve().parents[1]
BOARDS = HERE.parents[2] / 'electronics'
OUT = []
TWIN = 'twin ferrule'  # the only way to put two wires into one clamp


def cable(wire, device, board, socket, job, amps, mm2, long, basis, ends):
    """ends: end of the device, pin, net."""
    for i, (end, pin, net) in enumerate(ends):
        OUT.append((wire, device, end, board, socket, pin, net, job, amps, mm2, long, basis if not i else ''))


def nets(board):
    """(plug, pin) -> net, from what the board was drawn with."""
    f = BOARDS / board / 'made/netlist.csv'
    if not f.exists():
        return None
    with open(f, encoding='utf-8-sig', newline='') as h:
        return {(r.get('part') or r.get('ref'), r['pin']): r['net'] for r in csv.DictReader(h)}


def motor(k, axis, amps, note):
    cable(f'W{1 + 2 * k}', f'motor {axis}', 'D4', f'X{7 + k}', f'axis {axis[4:]}', amps, 0.25, 0.8, note, [('A+', 4, f'PH{k + 1}AP'), ('A-', 3, f'PH{k + 1}AN'), ('B+', 2, f'PH{k + 1}BP'), ('B-', 1, f'PH{k + 1}BN')])


def card():
    cable('W8', 'plug P1: 24 V', 'C1', 'X1', 'supply', 0.4, 0.25, 1.0, 'card, nest and lamp', [('24 V', 1, 'L24IN'), ('0 V', 2, 'GND')])
    cable('W9', 'relay 1 of the lid', 'C1', 'X1', 'lid', 0.01, 0.14, 1.5, 'a contact that closes with the lid, its other end on 24 V. In N21 a bridge in the plug P1', [('contact 13-14', 3, 'X1')])
    cable('W10', 'relay 2 of the lid', 'C1', 'X4', 'lid', 0.01, 0.14, 1.5, 'as before', [('contact 13-14', 3, 'X2')])
    cable('W11', 'RS485 to the computer', 'C1', 'X2', 'bus', 0.01, 0.14, 3.0, 'a line of its own: nobody else is on it', [('A', 1, 'A'), ('B', 2, 'B'), ('0 V', 3, 'GND')])
    cable('W12', 'wire bridge', 'C1', 'X3', 'bus', 0.01, 0.14, 0.05, 'the card is the end of the line', [('A', 1, 'A'), ('resistor', 2, 'TERM')])
    cable('W13', 'nest', 'C1', 'X5', 'nest', 0.06, 0.14, 0.6, 'moves with the sled: fine wires in a loop, tied to the sled and to the deck', [('contact 1', 1, 'NEST'), ('contact 2', 2, 'NGND'), ('contact 3', 3, 'SIG')])
    cable('W14', 'nest', 'C1', 'X6', 'nest', 0.01, 0.14, 0.6, 'the same loop', [('contact 4', 1, 'CAL'), ('contact 5', 2, 'LOOP')])
    cable('W15', 'glass scale', 'C1', 'X7', 'scale', 0.08, 0.14, 1.0, 'its plug is cut off. Colours as in its manual. The place has to count up when the sled goes south, otherwise change A and B over', [('5 V', 1, '5VS'), ('0 V', 2, 'GND'), ('A', 3, 'SA')])
    cable('W16', 'glass scale', 'C1', 'X8', 'scale', 0.01, 0.14, 1.0, '', [('B', 1, 'SB'), ('Z', 2, 'SZ'), ('shield', 3, 'GND')])
    for k, name, note in ((1, 'cell of 981 N', 'colours of Phidgets 3138'), (2, 'cell of 49 N', 'colours of Phidgets 3133')):
        cable(f'W{15 + 2 * k}', name, 'C1', f'X{7 + 2 * k}', name, 0.01, 0.14, 0.6, note, [('red', 1, 'A33'), ('black', 2, 'GND'), ('green', 3, f'S{k}P')])
        cable(f'W{16 + 2 * k}', name, 'C1', f'X{8 + 2 * k}', name, 0.01, 0.14, 0.6, note, [('white', 1, f'S{k}N'), *([('yellow, shield', 2, 'GND')] if k == 1 else [])])
    cable('W21', 'lamp above', 'C1', 'X4', 'light', 0.05, 0.14, 0.8, 'both light gates below the crosshead, in a loop beside the cables of the cells. The receiver takes its 24 V and 0 V from the pads of the lamp', [('24 V', 1, 'O1'), ('0 V', 2, 'GND')])
    cable('W22', 'eye above', 'C1', 'X6', 'light', 0.01, 0.14, 0.8, f'{TWIN} with contact 5. In the wire a diode 1N4148, its ring to the card, and 10 kohm', [('output', 2, 'LOOP')])


def main():
    motor(0, 'N22/Y1', 0.4, 'no encoder: the glass scale and the program watch this motor')
    cable('W2', 'home switch N22/Y1', 'D4', 'X2', 'axis Y1', 0.01, 0.14, 0.6, 'Omron SS-01GL, contacts COM and NO', [('common', 4, '24V1'), ('closed when pressed', 8, 'HM1')])
    motor(1, 'N22/Z2', 1.0, 'set to 1.0 A of the 2.0 A that it stands')
    ends = [('5 V', 1, '5V2'), ('0 V', 5, 'GND'), ('A+', 2, 'Q2AP'), ('A-', 6, 'Q2AN'), ('B+', 3, 'Q2BP'), ('B-', 7, 'Q2BN'), ('home switch, common', 4, '24V2'), ('home switch, closed when pressed', 8, 'HM2')]
    cable('W4', 'encoder and home switch of N22/Z2', 'D4', 'X3', 'axis Z2', 0.1, 0.14, 0.8, 'encoder cable and two wires of the switch', ends)
    cable('W5', 'plug P1: 48 V', 'D4', 'X6', 'supply', 1.5, 0.75, 1.0, 'both motors. On a bench through the contacts of both relays of the lid', [('48 V', 3, '48IN'), ('0 V', 6, 'GND')])
    cable('W6', 'plug P1: 24 V', 'D4', 'X6', 'supply', 0.3, 0.25, 1.0, 'electronics of the drive, and the home switches. Nothing here has a brake, so both may stay on', [('24 V', 5, '24VE'), ('24 V bridge', 2, '24VS'), ('0 V', 7, 'GND')])
    ends = [('in TX+', 4, 'WATP'), ('in TX-', 8, 'WATN'), ('in RX+', 3, 'WARP'), ('in RX-', 7, 'WARN')]
    cable('W7', 'network cable: the computer of the bench, or OUT of the drive of N21', 'D4', 'X1', 'network', 0, 0.14, 3.0, 'the plug of the network cable is cut off', ends)
    card()
    known = {b: nets(b) for b in {r[3] for r in OUT}}
    wrong, used = [], set()
    for r in OUT:
        if known[r[3]] is None:
            wrong.append(f'{r[3]} has no list of nets')
            continue
        is_ = known[r[3]].get((r[4], str(r[5])))
        if is_ != r[6]:
            wrong.append(f'{r[0]}: {r[4]} pin {r[5]} is {is_} and not {r[6]}')
        if r[3:6] in used and TWIN not in r[-1]:
            wrong.append(f'{r[0]}: {r[4]} pin {r[5]} has two wires')
        used.add(r[3:6])
    if not wrong:
        with open(HERE / 'wires.csv', 'w', encoding='utf-8', newline='') as f:
            csv.writer(f, lineterminator='\n').writerows([('wire', 'device', 'device_end', 'board', 'socket', 'pin', 'net', 'job', 'amps', 'mm2', 'length_m', 'basis'), *OUT])
    print('\n'.join(sorted(set(wrong))) or f'{len(OUT)} ends of wires')
    return len(wrong)


if __name__ == '__main__':
    raise SystemExit(main())
