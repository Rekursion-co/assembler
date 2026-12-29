"""What the mill cell saves while a line is built: the plan of the line, run with the cell in place of used mills.
Writes data/saving.csv.

python design/Mill/src/saving.py. About a minute. Same faults, scrap and breakdowns as in design/src/schedule.py.
The cell is built first, before the clock of the plan starts, and works beside the mills of the workshop. A part that fits goes to the machine that is free.
"""

import concurrent.futures as cf
import csv
import os
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'src'))
import schedule  # noqa: E402

RUNS = 60
CASES = [
    ('three used mills, as planned', dict(MILL=3)),
    ('mill cell and two used mills', dict(MILL=2, CELL=1)),
    ('mill cell and one used mill', dict(MILL=1, CELL=1)),
    ('two used mills', dict(MILL=2)),
]
D = None


def init():
    global D
    D = schedule.data()
    with open(HOME / 'data/parts_in_reach.csv', encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    # people clamp and turn the blanks: their share of the time that the cell works
    # and they change cutters, while the cell waits
    with open(HOME / 'data/changes.csv', encoding='utf8', newline='') as f:
        visits = list(csv.DictReader(f))
    people = sum(float(r['people_s']) * int(r['pieces']) for r in rows) + 60 * sum(
        float(r['person_min']) for r in visits
    )
    cell = sum(float(r['cell_s']) * int(r['pieces']) for r in rows) + 60 * sum(float(r['cell_min']) for r in visits)
    schedule.HAND['CELL'] = people / cell


def one(a):
    cap, seed = a
    r = schedule.run(D, schedule.alt(**schedule.RISK, cap=cap), seed)
    return (
        r['days'],
        r['parts'],
        r['hours']['machinist'],
        r['hours']['helper'],
        r['pay'],
        r['busy']['MILL'],
        r['busy'].get('CELL', 0),
    )


def main():
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 8)), initializer=init) as ex:
        got = list(ex.map(one, [(c, s) for _, c in CASES for s in range(RUNS)], chunksize=5))
    rows = []
    for i, (name, cap) in enumerate(CASES):
        v = got[i * RUNS : (i + 1) * RUNS]
        mean = lambda k: sum(x[k] for x in v) / RUNS  # noqa: E731
        days = sorted(x[0] for x in v)
        rows.append(dict(case=name, mills=cap['MILL'], cell=cap.get('CELL', 0), runs=RUNS, days_p95=round(days[int(0.95 * RUNS)], 1), parts_day=round(mean(1), 1),
                         machinist_h=round(mean(2)), helper_h=round(mean(3)), pay_usd=round(mean(4)), mill_days=round(mean(5), 1), cell_days=round(mean(6), 1)))  # fmt: skip
        print(rows[-1])
    with open(HOME / 'data/saving.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
