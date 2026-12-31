"""Tells a board R1 which modules it stands for. Only this one R1 may be on the line, with its 24 V on.

    python setup.py PORT RAIL BOARD     for example: python setup.py COM5 N08 1

The words come from setup.csv, which plan.py makes. Those of the module N21 are in design/Modules/N21/setup.csv. The board keeps them in its chip and starts again, all outputs go off.
Never yet tried on a real board.
"""

import csv
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'design/Control'))
import modbus  # noqa: E402

FRESH, KEEP, MARK = 247, 0x5253, 0x5231  # address without a setup, order to keep it, "R1"


def words(rail, nr):
    for f in (HERE / 'setup.csv', HERE.parents[1] / 'design/Modules/N21/setup.csv', HERE.parents[1] / 'design/Electrical/cabinet_board.csv'):
        for r in csv.DictReader(open(f, encoding='utf-8')):
            if (r['rail'], r['board']) == (rail, str(nr)):
                return [int(w, 16) for w in r['words'].split()]
    raise KeyError(f'{rail} has no board {nr} in setup.csv')


def find(line, own):
    """The address at which the board answers now: a new one refuses to say anything, but it answers."""
    for a in (FRESH, *own):
        try:
            if line.words(a, 3, 0x5000, 1) == [MARK]:
                return a
        except modbus.Refused:
            if a == FRESH:
                return a
        except modbus.Lost:
            pass
    raise modbus.Lost('no R1 answers. Is it alone on the line and does it have power?')


def give(line, w, wait=time.sleep):
    own = [x & 0xFF for x in w[2::10]]
    a = find(line, own)
    line.regs(a, 0x5100, w)
    line.reg(a, 0x5000, KEEP)
    wait(0.5)
    for b in own:
        if line.words(b, 3, 0x4000, 1) != [b]:
            raise modbus.Lost(f'the module {b} does not answer after the start')
    return own


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    print('answers now as', give(modbus.serial_line(sys.argv[1], modbus.FAST), words(sys.argv[2], sys.argv[3])))
