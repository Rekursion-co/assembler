"""Days after each decision, without faults. Writes decisions.csv. The first two rows are the study's serial clock (clock.py)."""

import csv, pathlib, sys

sys.dont_write_bytecode = True
import concurrent.futures as cf

H = pathlib.Path(__file__).resolve().parents[1]
from schedule import data, alt, run

one = dict(TRANSFER=1, MILL=1, FINISH=1, INSPECT=1)
S = [
    (
        'Stations overlap, one of each (now includes assembly, wiring, commissioning, soak)',
        dict(cap=one, saws='one', beams='make', tray=1),
    ),
    ('+ second transfer lane', dict(cap={**one, 'TRANSFER': 2}, saws='one', beams='make', tray=1)),
    ('+ second saw, split by material', dict(cap={**one, 'TRANSFER': 2}, beams='make', tray=1)),
    ('+ second finishing cell', dict(cap={**one, 'TRANSFER': 2, 'FINISH': 2}, beams='make', tray=1)),
    ('+ second mill', dict(cap={**one, 'TRANSFER': 2, 'FINISH': 2, 'MILL': 2}, beams='make', tray=1)),
    ('+ second inspection point', dict(cap={'TRANSFER': 2}, beams='make', tray=1)),
    ('+ beams bought as solid bar', dict(cap={'TRANSFER': 2}, tray=1)),
    ('+ small bought parts carried in trays, one trip per ten', dict(cap={'TRANSFER': 2})),
    ('+ third transfer lane', {}),
]


def f(a):
    return a[0], round(run(data(), alt(mtbf=0, **a[1]), 0)['days'], 1)


if __name__ == '__main__':
    with cf.ProcessPoolExecutor(9) as ex:
        R = list(ex.map(f, S))
    with open(H / 'data/decisions.csv', 'w', newline='', encoding='utf-8') as h:
        csv.writer(h, lineterminator='\n').writerows(
            [
                ('step', 'days'),
                ('R86 serial run (parts only)', 151.3),
                ('Waste collected in bins, not per-job tickets (parts only, still serial)', 86.1),
            ]
            + R
        )
    [print(x) for x in R]
