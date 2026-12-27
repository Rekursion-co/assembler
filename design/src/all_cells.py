"""One line with mill cell, gauge cell and axis cell together, and what people cost then. Writes data/all_cells.csv.

python design/src/all_cells.py. Two minutes. Same faults, scrap and breakdowns as in schedule.py. Each case with crews of four, five and six.
The cells are built before the clock of the plan starts. The mill cell stands in for one of the three used mills. The hours for clamping its
blanks and for the trays of the other two cells are counted.
"""

import concurrent.futures as cf
import csv
import pathlib
import sys

sys.dont_write_bytecode = True
import schedule

H = pathlib.Path(__file__).resolve().parents[1]
RUNS = 40
CREWS = (4, 5, 6)
CASES = {
    'by hand, three used mills': dict(MILL=3),
    'mill cell and gauge cell, two used mills': dict(MILL=2, CELL=1, GAUGE=1),
    'mill cell, gauge cell and axis cell, two used mills': dict(MILL=2, CELL=1, GAUGE=1, AXES=1),
}
D = None


def init():
    global D
    D = schedule.data()
    # share of its time in which a cell needs a person, from its own list of work
    for place, path in (('CELL', 'Mill/data/parts_in_reach.csv'), ('GAUGE', 'Gauge/data/work.csv')):
        rows = list(schedule.rd(H / path))
        total = lambda k: sum(float(r[k]) * int(r['pieces']) for r in rows)  # noqa: B023, E731
        schedule.HAND[place] = total('people_s') / total('cell_s')


def one(a):
    name, crew, seed = a
    r = schedule.run(D, schedule.alt(**schedule.RISK, crew=crew, cap=CASES[name]), seed)
    return r['days'], r['pay']


def main():
    todo = [(n, c, s) for n in CASES for c in CREWS for s in range(RUNS)]
    with cf.ProcessPoolExecutor(8, initializer=init) as ex:
        got = dict(zip(todo, ex.map(one, todo, chunksize=5)))
    rows = []
    for n in CASES:
        for c in CREWS:
            v = [got[n, c, s] for s in range(RUNS)]
            days = sorted(d for d, _ in v)[int(0.95 * RUNS)]
            pay = sum(p for _, p in v) / RUNS
            rows.append(dict(case=n, crew=c, runs=RUNS, days_p95=round(days, 1), pay_usd=round(pay)))
            print(f'{n:54}{c} people {days:6.1f} days {pay:9.0f}')
    with open(H / 'data/all_cells.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
