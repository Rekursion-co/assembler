"""What the gauge cell does for one line, and what that saves. Writes data/parts_in_reach.csv, data/work.csv and data/saving.csv.

python design/Gauge/src/work.py [--quick: only the work, not the plan]. Half a minute. The work: every job of the plan that is made
here, fits and saves a person at least a minute, and the sizes of the inspection plan that the cell measures well enough. The saving comes from the plan of the line with faults, 60 times by hand and 60 times with the cell.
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
SOFT = ('EN AW', 'aluminium', 'POM', 'PETG', 'nylon', 'G10', 'poly', 'NBR', 'acetal', 'CW')


def rows(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: float(r['value']) for r in rows('Gauge/inputs/process.csv')}


def fits(size, kg):
    a, b, c = sorted(size, reverse=True)
    inside = lambda n: a <= P[f'long{n}_mm'] and b <= P[f'wide{n}_mm'] and c <= P[f'thick{n}_mm']  # noqa: E731
    return (
        (inside('') or inside('2'))
        and a >= P['short_mm']
        and b >= P['slim_mm']
        and c >= P['thin_mm']
        and kg <= P['heavy_kg']
    )


def seconds(size, steel, holes):
    """One part: fetch, look, air, both sides, corners, turning over and ten touches."""
    a, b, c = sorted(size, reverse=True)
    face = 4 * P['side_s'] + 2 * (a + b) / P['feed_steel' if steel else 'feed_alu'] + holes * P['hole_s']
    corner = P['brush_s'] * (P['brush_steel_x'] if steel else 1) + P['side_s']
    thin = 4 * P['regrip_s'] if c < P['thin_below_mm'] else 0
    far = P['half_s'] if a > P['long_mm'] else 0
    return (
        far + P['fetch_s'] + P['look_s'] + P['puff_s'] + P['flip_s'] + 2 * face + 4 * corner + thin + 10 * P['touch_s']
    )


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


def plan_lines():
    """Lines of the inspection plan that the cell measures: minutes and share that comes back, by machine."""
    size = {}
    for r in rows('Parts/cut_list.csv'):
        a = float(r['thickness_or_diameter_mm'] or 0)
        s = [a, float(r['width_mm'] or a), float(r['length_mm'] or a)]
        for n in r['for'].split(';'):
            size.setdefault(n.strip(), (s, float(r['kg']) / max(float(r['pieces']), 1)))
    out, lines, back = Counter(), 0, 0.0
    for r in rows('Parts/inspection.csv'):
        k, n = kind(r['tool']), r['part']
        got = size.get(n) or size.get(re.sub(r'^(own|units|feeds)_', '', n))
        wide = (float(r['upper_mm'] or 0) - float(r['lower_mm'] or 0)) * 1000
        dia = float(r['size'] or 0)
        if not k or not got or not fits(*got) or wide <= 0 or (k == 'bore' and dia < P['ball_least_mm']):
            continue
        e = errors(dia, max(got[0]) <= 160) if k in ('bore', 'outside') else math.hypot(P['z_um' if k == 'depth' else 'flat_um'], P['rough_um'])  # fmt: skip
        b = comes_back(wide, e)
        if b <= P['taken_again']:
            out[r['machine']] += float(r['minutes'])
            lines += 1
            back += b
    return out, lines, back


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
    made = [r for m in sorted((DESIGN / 'Machines').iterdir()) for r in rows(f'Machines/{m.name}/parts.csv') if r['make'] == 'MAKE']  # fmt: skip
    holes = sum(int(r['holes']) for r in made if r['holes'].isdigit()) / len(made)
    import schedule

    hand = schedule.run(schedule.data(), schedule.alt(), log='by hand')
    people = P['people_s'] + P['people_batch_s'] / P['batch']
    reach, sizes, by_hand = [], [], 0.0
    for r in rows('study/R51/parts/jobs.csv'):
        s = [float(v) for v in r['cargo_mm'].split('x')] if r['cargo_mm'] else []
        kg = float(r['piece_kg'] or 0)
        if r['i'] in hand and len(s) == 3 and fits(s, kg):
            steel = not any(m in r['material'] for m in SOFT)
            q, h = seconds(s, steel, holes), hand[r['i']]
            takes = h - people >= P['least_s']
            reach.append(dict(kind='job', name=r['i'], cell_s=round(q, 1), hand_s=round(h, 1), takes='yes' if takes else 'no', minutes=''))  # fmt: skip
            if takes:
                sizes.append(q)
                by_hand += h
    lines, count, back = plan_lines()
    touch = 2 * P['touch_s'] * P['touches']  # part, and its part of a visit to the rings
    for m, v in sorted(lines.items()):
        reach.append(dict(kind='plan', name=m, cell_s='', hand_s='', takes='yes', minutes=round(v, 1)))
    write('parts_in_reach.csv', reach)
    out = [
        dict(work='jobs of the plan', pieces=len(sizes), cell_s=round(sum(sizes) / len(sizes), 2), people_s=round(people, 1), by_hand_s=round(by_hand / len(sizes), 1)),  # fmt: skip
        dict(work='sizes of the inspection plan', pieces=count, cell_s=round(touch, 1), people_s=round(back / count * P['people_again_s'], 1), by_hand_s=round(60 * sum(lines.values()) / count, 1)),  # fmt: skip
    ]
    write('work.csv', out)
    cell, people = (sum(r['pieces'] * r[k] for r in out) for k in ('cell_s', 'people_s'))
    for r in out:
        print(r)
    print(f'{sum(r["kind"] == "job" for r in reach)} jobs fit. {cell / 3600:.0f} h of the cell, {people / 3600:.0f} h of people instead of {sum(r["pieces"] * r["by_hand_s"] for r in out) / 3600:.0f} h')  # fmt: skip
    if '--quick' in sys.argv:
        return
    cases = [('by hand, as planned', False), ('gauge cell', True)]
    with cf.ProcessPoolExecutor(8, initializer=init, initargs=(people / cell,)) as ex:
        got = list(ex.map(one, [(c, s) for _, c in cases for s in range(RUNS)], chunksize=5))
    save = []
    for i, (name, _) in enumerate(cases):
        v = got[i * RUNS : (i + 1) * RUNS]
        mean = lambda k: sum(x[k] for x in v) / RUNS  # noqa: E731, B023
        save.append(dict(case=name, runs=RUNS, days_p95=round(sorted(x[0] for x in v)[int(0.95 * RUNS)], 1), machinist_h=round(mean(1)), helper_h=round(mean(2)), pay_usd=round(mean(3)), cell_days=round(mean(4), 1)))  # fmt: skip
        print(save[-1])
    write('saving.csv', save)


if __name__ == '__main__':
    main()
