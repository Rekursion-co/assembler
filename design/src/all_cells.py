"""One line with mill cell, gauge cell and axis cell together, and what people cost then. Writes data/all_cells.csv.

python design/src/all_cells.py. Three minutes. Same faults, scrap and breakdowns as in schedule.py. Each case with crews of four, five and six.
The cells are built before the clock of the plan starts. The mill cell stands in for one of the three used mills. In the last case two mill
cells and two long mills stand in for all three, as in design/LongMill/src/saving.py. The hours for clamping blanks and for trays are counted.
"""

import concurrent.futures as cf
import csv
import os
import pathlib
import sys

sys.dont_write_bytecode = True
import schedule

H = pathlib.Path(__file__).resolve().parents[1]
RUNS = 40
CREWS = (4, 5, 6)
P = {r['name']: float(r['value']) for r in schedule.rd(H / 'LongMill/inputs/process.csv')}
# jobs without a program go to the own mills too, and a milling shop makes what they cannot
OWN = dict(light=dict(CELL=P['no_program_cell'], LONG=P['no_program_long'], WELD=P['no_program_long']), outside=6)
CASES = {
    'by hand, three used mills': (dict(MILL=3), {}),
    'mill cell and gauge cell, two used mills': (dict(MILL=2, CELL=1, GAUGE=1), {}),
    'mill cell, gauge cell and axis cell, two used mills': (dict(MILL=2, CELL=1, GAUGE=1, AXES=1), {}),
    'two mill cells, two long mills, gauge cell and axis cell, no used mill': (
        dict(MILL=0, CELL=2, LONG=2, GAUGE=1, AXES=1),
        OWN,
    ),
}
D = None


def init():
    global D
    D = schedule.data()
    # share of its time in which a cell needs a person, from its own list of work
    for place, path in (
        ('CELL', 'Mill/data/parts_in_reach.csv'),
        ('LONG', 'LongMill/data/parts_in_reach.csv'),
        ('GAUGE', 'Gauge/data/work.csv'),
    ):
        rows = list(schedule.rd(H / path))
        total = lambda k: sum(float(r[k]) * int(r['pieces']) for r in rows)  # noqa: B023, E731
        more = list(schedule.rd(H / 'Mill/data/changes.csv')) if place == 'CELL' else []  # people change its cutters
        minutes = lambda k: 60 * sum(float(r[k]) for r in more)  # noqa: B023, E731
        schedule.HAND[place] = (total('people_s') + minutes('person_min')) / (total('cell_s') + minutes('cell_min'))


def one(a):
    name, crew, seed = a
    cap, more = CASES[name]
    r = schedule.run(D, schedule.alt(**schedule.RISK, crew=crew, cap=cap, **more), seed)
    return r['days'], r['pay']


def main():
    todo = [(n, c, s) for n in CASES for c in CREWS for s in range(RUNS)]
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 8)), initializer=init) as ex:
        got = dict(zip(todo, ex.map(one, todo, chunksize=5)))
    rows = []
    for n in CASES:
        for c in CREWS:
            v = [got[n, c, s] for s in range(RUNS)]
            days = sorted(d for d, _ in v)[int(0.95 * RUNS)]
            pay = sum(p for _, p in v) / RUNS
            rows.append(dict(case=n, crew=c, runs=RUNS, days_p95=round(days, 1), pay_usd=round(pay)))
            print(f'{n:74}{c} people {days:6.1f} days {pay:9.0f}')
    with open(H / 'data/all_cells.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
