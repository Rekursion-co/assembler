"""What the lathe cell does for one line, and what that saves. Writes data/work.csv and data/saving.csv.

python design/Lathe/src/work.py [--quick: only the work, not the plan]. Half a minute. The work: threads, seats and ways of every linear unit and ball screw that becomes our own
(design/Linear/data/choice.csv) and the turned parts that fit (design/Parts/lathe.csv). The saving in pay comes from the plan of the
line with faults, 60 times with a used lathe and 60 times with the cell (design/src/schedule.py).
"""

import concurrent.futures as cf
import csv
import math
import pathlib
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
sys.path.insert(0, str(DESIGN / 'src'))
RUNS = 60
STARTS = {2: 1, 5: 2, 10: 4}


def rows(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: float(r['value']) for r in rows('Lathe/inputs/process.csv')}
DEEP = next(float(r['value']) for r in rows('Linear/inputs/unit.csv') if r['name'] == 'thread_deep')


def passes(deep, ae, left=0.0):
    """The last passes take less, so that they do not warm the steel that stays."""
    return math.ceil((deep - left) / ae) + (math.ceil(left / P['ae_last_mm']) if left else 0) + P['spark']


def screw(d, lead, long):
    """Minutes for one screw: thread, two seats, dressing."""
    turn_s = math.pi * d / 1000 / P['work_ms']
    one = long / lead * turn_s + long / 1000 / P['rapid_ms'] + P['turn_round_s']
    thread = one * passes(DEEP, P['ae_mm'], P['left_mm']) * STARTS[lead]
    rib = P['rib_fine_mm'] if lead == 2 else P['rib_mm']
    # seats: 43 mm in all, 1 mm deep, ground by the rib that goes along them
    seats = 43 * math.pi * (d - 1)
    angle = math.atan(lead / math.pi / (d - DEEP))
    way = math.pi * (d - DEEP) / math.cos(angle) * long / lead * STARTS[lead]
    mm3 = way * DEEP * (rib + DEEP * math.tan(math.radians(15))) + seats
    seconds = thread + seats / (P['ae_mm'] * P['work_ms'] * 1000 * rib)
    return (seconds + math.ceil(mm3 / P['dress_mm3']) * P['dress_s']) / 60, mm3


def ways(nominal):
    long = nominal - 16
    one = long / 1000 / P['way_ms'] + long / 1000 / P['rapid_ms'] + P['turn_round_s']
    mm3 = 2 * long * P['way_left_mm'] * 5.7
    return (2 * one * passes(P['way_left_mm'], P['way_ae_mm']) + math.ceil(mm3 / P['dress_mm3']) * P['dress_s']) / 60, mm3  # fmt: skip


def turned():
    """Turned parts: how many fit through the spindle, how many only from the front, and which do not fit."""
    got, out = Counter(), []
    first = {}
    for r in rows('Parts/lathe.csv'):
        first.setdefault(r['part'], r['what'])
    for part, text in first.items():
        v = [float(q) for q in re.findall(r'Ø(\d+(?:\.\d+)?)', text)] or [float(q) for q in re.findall(r'(\d+)x(\d+)', text)[0]][-1:]  # fmt: skip
        d = max(v)
        long = float(re.search(r'(\d+(?:\.\d+)?) long', text)[1])
        if d <= P['bore_mm']:
            got['through the spindle'] += 1
        elif d <= P['slug_mm'] and long <= P['slug_long_mm']:
            got['from the front'] += 1
        else:
            out.append((part, d, long))
    return got, out


D = None


def init():
    global D
    import schedule

    D = schedule.data()


def one(a):
    import schedule

    hand, seed = a
    schedule.HAND['TURN'] = hand
    r = schedule.run(D, schedule.alt(**schedule.RISK, cap=dict(TURN=1)), seed)
    return r['days'], r['hours']['machinist'], r['hours']['helper'], r['pay'], r['busy']['TURN']


def write(name, out):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)


def main():
    out = []
    for r in rows('Linear/data/bill.csv'):
        d, lead = (int(v) for v in r['size'].split(' x '))
        long = float(r['long_mm'])
        m, mm3 = screw(d, lead, long if r['kind'] == 'unit' else max(long - 35, 10))
        out.append(dict(work='screw', what=f"{r['axis']} {r['item']}", size=r['size'], long_mm=r['long_mm'], pieces=1, cell_min=round(m, 1), people_min=P['people_screw_min'], steel_mm3=round(mm3)))  # fmt: skip
        if r['kind'] == 'unit':
            m, mm3 = ways(long)
            out.append(dict(work='ways', what=f"{r['axis']} {r['item']}", size='', long_mm=r['long_mm'], pieces=1, cell_min=round(m, 1), people_min=P['people_way_min'], steel_mm3=round(mm3)))  # fmt: skip
    fit, thick = turned()
    # the plan of the line counts more turned pieces than there are drawings: the small ones of the 16 transport units, all under 30 g.
    # Heavier than 0.5 kg are 16 deck beams, which are only sawn since the frame became light, and 13 parts that do not fit
    small = [r for r in rows('data/ops.csv') if r['station'] == 'TURN' and float(r['kg']) < 0.5]
    each = sum(float(r['seconds']) for r in small) / len(small) / 60
    out.append(dict(work='turned', what='parts of the line', size='up to 30', long_mm='', pieces=len(small) - len(thick), cell_min=round(each, 1), people_min=round(each * P['people_turned'], 1), steel_mm3=''))  # fmt: skip
    out.append(dict(work='outside', what='parts thicker than 30 mm', size='', long_mm='', pieces=len(thick), cell_min=0, people_min=0, steel_mm3=''))  # fmt: skip
    write('work.csv', out)
    print(dict(fit), 'too thick:', len(thick), max(thick, key=lambda t: t[1]))
    for w in ('screw', 'ways', 'turned'):
        k = [r for r in out if r['work'] == w]
        print(w, sum(r['pieces'] for r in k), 'pieces', round(sum(r['pieces'] * r['cell_min'] for r in k) / 60, 1), 'h of the cell', round(sum(r['pieces'] * r['people_min'] for r in k) / 60, 1), 'h of people')  # fmt: skip
    if '--quick' in sys.argv:
        return
    cases = [('used lathe, as planned', 0.5), ('lathe cell', P['people_turned'])]
    with cf.ProcessPoolExecutor(8, initializer=init) as ex:
        got = list(ex.map(one, [(h, s) for _, h in cases for s in range(RUNS)], chunksize=5))
    save = []
    for i, (name, hand) in enumerate(cases):
        v = got[i * RUNS : (i + 1) * RUNS]
        mean = lambda k: sum(x[k] for x in v) / RUNS  # noqa: E731, B023
        save.append(dict(case=name, people=hand, runs=RUNS, days_p95=round(sorted(x[0] for x in v)[int(0.95 * RUNS)], 1), machinist_h=round(mean(1)), helper_h=round(mean(2)), pay_usd=round(mean(3)), turn_days=round(mean(4), 1)))  # fmt: skip
        print(save[-1])
    write('saving.csv', save)


if __name__ == '__main__':
    main()
