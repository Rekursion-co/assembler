"""What the gauge cell does for one line, and what that saves. Writes data/parts_in_reach.csv, data/work.csv and data/saving.csv.

python design/Gauge/src/work.py [--quick: only the work, not the plan] [--check] [--procs 3]. Ten minutes. The work is counted from data/jobs.csv, where every
made part of today has been planned and proved. The cell takes a part if that saves a person at least a minute: edges, the short look and the sizes
of the inspection plan together, less what people still do for it. Parts of the cells and of the linear unit do not count, they are made before this cell
stands. The saving comes from the plan of the line with faults, 240 times by hand and 240 times with the cell.
"""

import concurrent.futures as cf
import csv
import math
import pathlib
import sys
from collections import Counter

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
sys.path.insert(0, str(DESIGN / 'src'))
RUNS = 240  # the cell saves so little that 60 plans with other faults differ by more than that
PICTURES = 3  # of the tray for one part: findpart.py looks at the whole tray, then from above the part


def rows(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: float(r['value']) for r in rows('Gauge/inputs/process.csv')}


def errors(size, short):
    """One sigma in um of a diameter, written as a sum of squares. The checks in verify/ draw the same errors one by one."""
    one = P['probe_um'] ** 2 + P['scale_um'] ** 2 + 0.3**2  # 0.3 um: the arm swings a little even in the quiet time
    n = P['touches'] / 2
    part = 2 * (one + P['rough_um'] ** 2) / n
    ring = 2 * (one + (0.2 * P['rough_um']) ** 2) / (3 * n)
    tilt = (P['pitch_urad'] * P['lever_y_mm'] if short else P['yaw_urad'] * P['lever_x_mm']) / 1000
    heat = size * math.hypot(23.0e-3 * P['warm_K'], 11.5e-3 * 0.1 * P['room_K'])
    return math.sqrt(part + ring + P['master_um'] ** 2 + tilt**2 + (P['drift_um'] * P['minutes']) ** 2 + heat**2)


def comes_back(wide, error):
    """Share of good sizes that the cell does not dare to pass."""
    edge = wide / 2 - P['guard'] * error
    if edge <= 0:
        return 1.0
    below = lambda z: (1 + math.erf(z / math.sqrt(2))) / 2  # noqa: E731
    return 1 - (2 * below(edge / math.hypot(wide / P['spread'], error)) - 1)


def kind(tool):
    for words, k in ((('inner micrometer', 'bore gauge', 'plug gauge'), 'bore'), (('outside micrometer',), 'outside'), (('depth micrometer',), 'depth'), (('dial indicator', 'height gauge'), 'flat')):  # fmt: skip
        if any(w in tool for w in words):
            return k
    return ''


def added_jobs():
    """The small added parts of the plan, which have numbers but no names, by station."""
    import schedule

    log = []
    schedule.run(schedule.data(), schedule.alt(), 0, log)
    out = {}
    for j, station, *_ in log[:-1]:
        if j.startswith('X'):
            out.setdefault('N02' if station.startswith('N02') else station, {})[j] = 1
    return {k: list(v) for k, v in out.items()}


def counted():
    """Every piece that the cell can take, with the job it is in the plan of the line."""
    import jobs

    hand, study, _ = jobs.by_hand()
    free = added_jobs()
    asked = {r['no']: r for r in rows('Parts/inspection.csv')}
    reach, sizes, sums = [], [], Counter()
    people = P['people_s'] + P['people_batch_s'] / P['batch']
    # the plan has no work for the drill jigs, so they come last and take no job from a part of the line
    for r in sorted(rows('Gauge/data/jobs.csv'), key=lambda r: r['part'].startswith('Jigs_')):
        if r['place'].startswith('cell'):
            continue
        ids, n = study.get(r['part'], []), int(r['line'])
        if not ids:
            more = free.get('Local-frames' if r['place'] == 'Frame' else r['place'].split('_')[0], [])
            ids, more[:n] = more[:n], []
        ids = ids[:n]
        if r['takes'] == 'no':
            reach += [dict(kind='job', name=i, cell_s='', hand_s=round(hand[i], 1), takes='no', minutes='', part=r['part'], list='') for i in ids]  # fmt: skip
            continue
        lines = [asked[i] for i in r['inspected'].split()]
        if odd := [q['no'] for q in lines if 'before milling' in q['what']]:
            # these say how far a face of a frame lies from the mill, so nothing that hangs in jaws can answer them
            raise SystemExit(
                f'{r["part"]}: {", ".join(odd)} are no sizes of the finished part. The planner must not take them'
            )
        minutes = sum(float(q['minutes']) for q in lines)
        again = sum(comes_back(*limits(q, r)) for q in lines) * P['people_again_s']
        cell = float(r['cell_s']) + PICTURES * P['look_s'] + P['puff_s']
        rest = float(r['rest_s'])
        by_hand = sum(hand[i] for i in ids) / max(len(ids), 1)
        gain = by_hand - rest - people + (60 * minutes - again) / n
        takes = bool(ids) and gain >= P['least_s']
        reach += [
            dict(
                kind='job',
                name=i,
                cell_s=round(cell, 1),
                hand_s=round(hand[i], 1),
                takes='yes' if takes else 'no',
                minutes='',
                part=r['part'],
                list=r['list'],
            )
            for i in ids
        ]
        if takes:
            sums += Counter(
                pieces=len(ids), cell=cell * len(ids), people=(people + rest) * len(ids), hand=by_hand * len(ids)
            )
            sizes += [(q['machine'], float(q['minutes']), comes_back(*limits(q, r))) for q in lines]
        else:
            sums['small'] += len(ids)
    return reach, sums, sizes


def limits(q, r):
    """Room between the limits of a size in um, and the error of the cell for it."""
    k, wide = kind(q['tool']), (float(q['upper_mm'] or 0) - float(q['lower_mm'] or 0)) * 1000
    if k in ('bore', 'outside'):
        return wide, errors(float(q['size'] or 0), max(float(v) for v in r['size'].split('x')) <= 160)
    return wide, math.hypot(P['z_um' if k == 'depth' else 'flat_um'], P['rough_um'])


D = None


def init(share):
    global D
    import schedule

    schedule.HAND['GAUGE'] = share
    D = schedule.data()


def one(a):
    import schedule

    cell, seed = a
    more = dict(cap=dict(GAUGE=1)) if cell else {}
    r = schedule.run(D, schedule.alt(**schedule.RISK, **more), seed)
    return r['days'], r['hours']['machinist'], r['hours']['helper'], r['pay'], r['busy'].get('GAUGE', 0)


def write(name, out):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)


def main():
    reach, sums, sizes = counted()
    for m in sorted({q[0] for q in sizes}):
        reach.append(dict(kind='plan', name=m, cell_s='', hand_s='', takes='yes', minutes=round(sum(q[1] for q in sizes if q[0] == m), 1), part='', list=''))  # fmt: skip
    n, k = sums['pieces'], len(sizes)
    # its part of a visit to the rings. The touches of the part itself are in its list
    ring = (P['touch_s'] + P['settle_s'] + P['read_s']) * P['touches']
    out = [
        dict(work='jobs of the plan', pieces=n, cell_s=round(sums['cell'] / n, 2), people_s=round(sums['people'] / n, 1), by_hand_s=round(sums['hand'] / n, 1)),  # fmt: skip
        dict(work='sizes of the inspection plan', pieces=k, cell_s=round(ring, 1), people_s=round(sum(q[2] for q in sizes) / k * P['people_again_s'], 1), by_hand_s=round(60 * sum(q[1] for q in sizes) / k, 1)),  # fmt: skip
    ]
    old = '--check' in sys.argv and [f for f, v in (('parts_in_reach.csv', reach), ('work.csv', out)) if [{a: str(b) for a, b in r.items()} for r in v] != rows(f'Gauge/data/{f}')]  # fmt: skip
    if '--check' in sys.argv:
        print('counts that are old:', ', '.join(old) or 'none')
        return bool(old)
    write('parts_in_reach.csv', reach)
    write('work.csv', out)
    cell, people, hand = (sum(r['pieces'] * r[k] for r in out) / 3600 for k in ('cell_s', 'people_s', 'by_hand_s'))
    for r in out:
        print(r)
    print(f'{n} jobs, and {sums["small"]} more that would save less than {P["least_s"]:g} s each. {cell:.0f} h of the cell, {people:.0f} h of people instead of {hand:.0f} h')  # fmt: skip
    if '--quick' in sys.argv:
        return
    cases = [('by hand, as planned', False), ('gauge cell', True)]
    procs = int(sys.argv[sys.argv.index('--procs') + 1]) if '--procs' in sys.argv else 3
    with cf.ProcessPoolExecutor(procs, initializer=init, initargs=(people / cell,)) as ex:
        got = list(ex.map(one, [(c, s) for _, c in cases for s in range(RUNS)], chunksize=5))
    save = []
    # both cases meet the same faults in the same run, so the differences tell how sure the saving is
    less = [a[3] - b[3] for a, b in zip(got, got[RUNS:])]
    unsure = math.sqrt(sum((v - sum(less) / RUNS) ** 2 for v in less) / (RUNS - 1) / RUNS)
    for i, (name, _) in enumerate(cases):
        v = got[i * RUNS : (i + 1) * RUNS]
        mean = lambda k: sum(x[k] for x in v) / RUNS  # noqa: E731, B023
        save.append(dict(case=name, runs=RUNS, days_p95=round(sorted(x[0] for x in v)[int(0.95 * RUNS)], 1), machinist_h=round(mean(1)), helper_h=round(mean(2)), pay_usd=round(mean(3)), cell_days=round(mean(4), 1), saves_usd=round(sum(less) / RUNS) if i else '', plus_minus_usd=round(unsure) if i else ''))  # fmt: skip
        print(save[-1])
    write('saving.csv', save)


if __name__ == '__main__':
    sys.exit(main())
