"""What the long mill saves while a line is built: the plan of the line, run with own light mills in place of used mills.
Writes data/saving.csv and data/outside.csv.

python design/LongMill/src/saving.py. About ten minutes with four processes, WORKERS=n takes another number. Same faults, scrap and breakdowns as in design/src/schedule.py.

The first cases only give the own mills parts whose programs were timed. In the others they also take jobs that the plan only knows by the size
of their blank, and the faces of welded bases. Their time is assumed: NO_PROGRAM times the hours of a used mill.
In a case without a used mill the parts that no own mill can finish are ordered milled before the start, as bought parts are. Only welded
bases go away in between, for SHOP_DAYS, and they are welded first of all. ordered_usd is what the shop asks for them. data/outside.csv shows who takes what.
machines_usd is the price of the mills of a case, and sum_usd adds pay and shop of one line. python design/LongMill/src/saving.py --prices writes only these two again.
"""

import collections
import concurrent.futures as cf
import csv
import os
import pathlib
import re
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'src'))
import schedule  # noqa: E402

RUNS = 60
# measured on programs of both mills: 0.7 for the mill cell and 1.1 to 1.9 for the long mill, which stands still while a person loads it
with open(HOME / 'inputs/process.csv', encoding='utf8', newline='') as f:
    P = {r['name']: float(r['value']) for r in csv.DictReader(f)}
NO_PROGRAM = dict(CELL=P['no_program_cell'], LONG=P['no_program_long'], WELD=P['no_program_long'])
SHOP_DAYS = 6
CASES = [
    ('three used mills, as planned', dict(MILL=3), {}),
    ('mill cell and two used mills', dict(MILL=2, CELL=1), dict(light=NO_PROGRAM)),
    ('mill cell, long mill and one used mill, timed programs only', dict(MILL=1, CELL=1, LONG=1), {}),
    ('mill cell, long mill and one used mill', dict(MILL=1, CELL=1, LONG=1), dict(light=NO_PROGRAM)),
    ('mill cell, long mill and two used mills', dict(MILL=2, CELL=1, LONG=1), dict(light=NO_PROGRAM)),
    ('mill cell, long mill, no used mill', dict(MILL=0, CELL=1, LONG=1), dict(light=NO_PROGRAM, outside=SHOP_DAYS)),
    (
        'two mill cells, two long mills, no used mill',
        dict(MILL=0, CELL=2, LONG=2),
        dict(light=NO_PROGRAM, outside=SHOP_DAYS),
    ),
]  # fmt: skip
D = None


def share(folder):
    with open(HOME.parent / folder / 'data/parts_in_reach.csv', encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    t = lambda k: sum(float(r[k]) * int(r['pieces']) for r in rows)  # noqa: E731
    return t('people_s') / t('cell_s')


def init():
    global D
    D = schedule.data()
    schedule.HAND['CELL'], schedule.HAND['LONG'] = share('Mill'), share('LongMill')


def one(a):
    i, seed = a
    _, cap, more = CASES[i]
    r = schedule.run(D, schedule.alt(**schedule.RISK, cap=cap, **more), seed)
    return i, [r['days'], r['parts'], r['hours']['machinist'], r['hours']['helper'], r['pay'], r['busy'].get('MILL', 0), r['busy'].get('CELL', 0), r['busy'].get('LONG', 0), len(r['milled_away']), sum(r['milled_away'].values())]  # fmt: skip


def outside(light):
    """Hours that no own mill can take, by what they are: the plan with more mills of each kind than it can use."""
    init()
    log = []
    cap = dict(MILL=99, CELL=99, LONG=99)
    schedule.run(D, schedule.alt(**schedule.RISK, cap=cap, **(dict(light=NO_PROGRAM) if light else {})), 0, log)
    names = dict(X='outlined parts', P='outlined parts', D='drilled parts', W='welded bases')
    hours, jobs = collections.Counter(), collections.Counter()
    for q in log:
        if len(q) == 6 and q[3] in ('MILL', 'CELL', 'LONG'):  # the last entries are lists of people
            j, _, _, k, a, b = q
            what = k, names.get(j[0], 'jobs of the study')
            hours[what] += (b - a) / 3600
            jobs[what] += 1
    who = dict(MILL='neither', CELL='mill cell', LONG='long mill')
    title = 'and jobs without a program' if light else 'timed programs only'
    return [dict(counted=title, taken_by=who[k], what=w, jobs=jobs[k, w], hours_there=round(h, 1)) for (k, w), h in sorted(hours.items())]  # fmt: skip


def machines():
    """Prices of one mill cell, one long mill and up to three used mills, as verify counts them in milling.price_line and long_milling.price. The own ones are read from its last results."""
    with open(HOME.parents[1] / 'verify/results.csv', encoding='utf8', newline='') as f:
        words = ' '.join(' '.join(r.values()) for r in csv.DictReader(f) if r['id'] in ('milling.price_line', 'long_milling.price'))  # fmt: skip
    own = [float(re.search(w + r' US\$([\d.]+)', words)[1]) for w in ('the cell alone', 'One long mill')]
    with open(HOME.parent / 'data/cost_lines.csv', encoding='utf8', newline='') as f:
        lines = [(r['name'], float(r['mid_USD'])) for r in csv.DictReader(f)]
    price = lambda n: next(usd for name, usd in lines if name.startswith(n))  # noqa: E731
    # a third for each mill of what the three share: holders, probes, cutters, two of the six vices, and half of moving and connecting all machines of the workshop
    each = (price('Tool holders BT40') + price('Tool setter and edge probe') + price('Milling cutters for the used mills') + price('Vices, 6 inch') / 3
            + (price('Moving and setting up') + price('Connecting them')) / 2) / 3  # fmt: skip
    used = [price(n) + each for n in ('First used mill', 'Second used mill', 'Third used mill')]
    return own, used


def sums(rows):
    (cell, long), used = machines()
    for r in rows:
        usd = int(r['cell']) * cell + int(r['long']) * long + sum(used[: int(r['mills'])])
        r |= dict(machines_usd=round(usd, -2), sum_usd=round(usd + float(r['pay_usd']) + float(r['ordered_usd']), -2))
        r |= {k: int(r[k]) for k in ('machines_usd', 'sum_usd')}
        print(
            f"{r['case']}: machines US${r['machines_usd']:,}, pay US${int(r['pay_usd']):,}, shop US${int(r['ordered_usd']):,}, together US${r['sum_usd']:,}, {r['days_p95']} days"
        )
    return rows


def write(name, table):
    with open(HOME / 'data' / f'{name}.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(table[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(table)


def main():
    if '--prices' in sys.argv:
        with open(HOME / 'data/saving.csv', encoding='utf8', newline='') as f:
            return write('saving', sums(list(csv.DictReader(f))))
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 4)), initializer=init) as ex:
        rest = ex.map(outside, (False, True))
        got = list(ex.map(one, [(i, s) for i in range(len(CASES)) for s in range(RUNS)], chunksize=4))
        rest = [r for q in rest for r in q]
    rows = []
    for i, (name, cap, more) in enumerate(CASES):
        v = [r for k, r in got if k == i]
        mean = lambda k: sum(x[k] for x in v) / RUNS  # noqa: E731
        days = sorted(x[0] for x in v)
        rows.append(dict(case=name, mills=cap['MILL'], cell=cap.get('CELL', 0), long=cap.get('LONG', 0), without_program=int('light' in more), runs=RUNS, days_mid=round(days[RUNS // 2], 1),
                         days_p95=round(days[int(0.95 * RUNS)], 1), parts_day=round(mean(1), 1), machinist_h=round(mean(2)), helper_h=round(mean(3)), pay_usd=round(mean(4)),
                         mill_days=round(mean(5), 1), cell_days=round(mean(6), 1), long_days=round(mean(7), 1), ordered_parts=round(mean(8)), ordered_h=round(mean(9), 1), ordered_usd=round(mean(9) * P['shop_usd_h'])))  # fmt: skip
        print({k: v for k, v in rows[-1].items() if k not in ('mills', 'cell', 'long', 'runs')})
    write('saving', sums(rows))
    write('outside', rest)


if __name__ == '__main__':
    main()
