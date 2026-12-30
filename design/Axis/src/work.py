"""What the axis cell does for one line, step by step, and what that saves. Writes into data/: steps.csv (steps of the work),
people.csv (work round the cell), line_axes.csv (every axis), work.csv (every machine) and saving.csv (plans of the line).

python design/Axis/src/work.py [--quick: only the count, not the plan]. The plan of the line takes about 15 minutes.
Three counts: poor, expected and best. The shares and minutes are in inputs/steps.csv and inputs/people.csv, one line for each step.
Nothing is taken as a whole: a step counts only if it is on the list and if the axis has a tray that does it (data/axes_on_trays.csv and inputs/tray_does.csv).
What people do for the cell is taken off again.
"""

import concurrent.futures as cf
import csv
import pathlib
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
sys.path.insert(0, str(DESIGN / 'src'))
RUNS, CREWS, LATE = 60, (4, 5, 6), 30  # runs of the plan, people at the benches, days in which a line has to be ready
CASES = ('poor', 'expected', 'best')


def rows(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(name, out):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)


num = lambda s: float(s or 0)  # noqa: E731
STEP = {r['role']: r for r in rows('Axis/inputs/steps.csv')}
MAN = {r['name']: r for r in rows('Axis/inputs/people.csv')}
P = {r['name']: float(r['value']) for r in rows('Axis/inputs/process.csv')}
DOES, RUNS_IN = defaultdict(set), ('screw_drive', 'bought_unit', 'inline_unit', 'inline_drive')  # steps of each kind of tray, and the kinds whose motor runs
STAYS = ('rail_lanes',)  # the nests of this tray serve every length, so nobody changes them
LESS = {}  # pieces of a step that stay with people, because no driver reaches them
for _r in rows('Axis/inputs/tray_does.csv'):
    DOES[_r['tray']].add(_r['step'])
    LESS[_r['tray'], _r['step']] = num(_r['less'])


def trays():
    """{axis: names of its trays}, {name: its kind}"""
    kind = {r['name']: r['template'] for r in rows('Axis/data/trays.csv')}
    return {(r['axis'], r['item']): [q for q in r['trays'].split('; ') if q] for r in rows('Axis/data/axes_on_trays.csv')}, kind  # fmt: skip


def loads():
    """{axis: [(name of the tray, how many share it)]}. data/loads.csv names every tray that goes into the lift for one line, and each axis on it."""
    L = rows('Axis/data/loads.csv')
    many, out = Counter(r['load'] for r in L), defaultdict(list)
    for r in L:
        out[r['axis'], r['item']].append((r['tray'], many[r['load']]))
    return out


def pieces():
    """Every step at every axis of a line: axis, role, how many, minutes by hand for all of them, length in mm."""
    out, seen = [], set()
    for r in rows('Parts/mechanics.csv'):
        key, role, n = (r['axis'], r['item']), r['role'], num(r['quantity'])
        long = num(r['detail'].split(' ')[0]) if role in ('rail', 'rack') and r['detail'][:1].isdigit() else 0
        out.append((key, role, n, n * (num(STEP[role]['min_each']) if role in STEP else 6.0), long))
        if role in ('linear unit', 'rail', 'rack', 'ball screw and nut') and key not in seen:
            seen.add(key)
            out.append((key, f'straight {role}', 1, 15.0, 0))
    for r in rows('Stages/adapters.csv'):
        made = bool(r['no'])
        out.append(((r['axis'], r['item']), f"bracket {'made' if made else 'plain'} {r['role']}", 1, 8.0 if made else 3.0, 0))  # fmt: skip
    return out


def candidates():
    """Axes that lists.py tries to bring on a tray: each one with a step for the cell and a rail that is short enough. Written before anybody knows its trays, so that no axis gets lost."""
    stages = {(r['axis'], r['item']): r for r in rows('Stages/servo_stages.csv')}
    longest = defaultdict(float)
    for (a, _), r in stages.items():
        longest[a] = max(longest[a], num(r['rail_mm']))
    out = set()
    for key, role, *_ in pieces():
        r = stages.get(key)
        long = num(r['rail_mm']) + 90 * r['unit'].startswith(('KK', 'MIS')) if r else longest.get(key[0])  # a bought unit is 90 mm longer than its rail
        if role in STEP and num(STEP[role]['expected']) and not role.startswith(('straight', 'bracket')) and long is not None and long <= P['rail_long_mm']:  # fmt: skip
            out.add(key)
    return out


def count(case):
    man = {k: num(r[case]) for k, r in MAN.items()}
    on, kind = loads(), trays()[1]
    does = {k: set().union(*(DOES[kind[q]] for q, _ in v)) for k, v in on.items()}
    by_role, taken, cell, people, sec = Counter(), Counter(), Counter(), defaultdict(Counter), Counter()
    laid, small, done = Counter(), Counter(), set()
    for key, role, n, minutes, long in pieces():
        by_role[role] += minutes
        s = STEP.get(role)
        share = num(s[case]) if s else 0.0
        if not share or role not in does.get(key, ()):
            continue
        less = min((LESS[kind[q], role] for q, _ in on[key] if role in DOES[kind[q]]), default=0.0)
        n, minutes = max(n - less, 0.0), minutes * max(1 - less / n, 0.0)
        taken[role] += minutes * share
        cell[key] += minutes * share
        if not role.startswith('straight'):
            if role == 'small part':
                small[key] += n
            else:
                laid[key] += n if not role.startswith('bracket') else 1
            if not role.startswith('bracket'):
                done.add(key)
        if s['screws'] in ('rail', 'rack'):
            k = long / (P['rail_step_mm'] if role == 'rail' else 72.5) * n
            small[key] += k * (role == 'rail')
            sec[key] += k * P['rail_screw_s'] + P['map_s'] * (role == 'rail')
        else:
            sec[key] += n * num(s['screws']) * P['screw_s']
        sec[key] += n * (num(s['pushes']) * P['push_s'] + num(s['clamps']) * P['clamp_s'])
    nests = {r['name']: r.get('set') for r in rows('Axis/data/trays.csv')}  # trays with the same nests count as one kind
    kinds, fill = {}, lambda q: man['tray_same' if kind[q] in STAYS else 'tray']
    for key in sorted({*cell}):
        q = people[key]
        q['parts laid in their nests'] = laid[key] * man['lay']
        q['screws and shims stood in their plates'] = small[key] * man['screw']
        if key in done:
            n, runs = len(on[key]), sum(kind[q] in RUNS_IN for q, _ in on[key])
            q['motor and switch plugged in'] = runs * man['plug']
            q['trays filled, carried and emptied'] = sum(fill(q) / m for q, m in on[key])
            q['axis taken out, record read'] = n * man['out']
            q['done again by hand'] = man['again'] * man['again_min']
            sec[key] += sum((P['tray_s'] + P['bits'] * P['bit_s']) / m + P['look_s'] for _, m in on[key]) + runs * P['runin_s']  # fmt: skip
            kinds.update({(key, t): nests.get(t) or t for t, _ in on[key]})
    return dict(by_role=by_role, taken=taken, cell=cell, people=people, sec=sec, kinds=kinds, done=done, first=len(set(kinds.values())) * man['first'])  # fmt: skip


def counts():
    all_ = {c: count(c) for c in CASES}
    hand = all_['expected']['by_role']
    write('steps.csv', [dict(step=k, by_hand_h=round(v / 60, 2), **{c: round(all_[c]['taken'][k] / 60, 2) for c in CASES}) for k, v in sorted(hand.items(), key=lambda q: -q[1])])  # fmt: skip
    names = list(next(iter(q for q in all_['expected']['people'].values() if len(q) > 2)))
    out = [dict(what=n, **{c: round(sum(q[n] for q in all_[c]['people'].values()) / 60, 2) for c in CASES}) for n in names]  # fmt: skip
    out.append(dict(what='first run of each kind watched, first line only', **{c: round(all_[c]['first'] / 60, 2) for c in CASES}))  # fmt: skip
    write('people.csv', out)
    e = all_['expected']
    empty = dict(takes_min=0, people_min=0, cell_s=0)
    line = {k: dict(takes_min=round(e['cell'][k], 2), people_min=round(sum(e['people'][k].values()), 2), cell_s=round(e['sec'][k], 1)) for k in e['cell']}  # fmt: skip
    write('line_axes.csv', [dict(axis=k[0], item=k[1], **line.get(k, empty)) for k in sorted(candidates())])
    work = {}
    for c in CASES:
        for k in all_[c]['cell']:
            q = work.setdefault((k[0].split('/')[0], c), [0, 0.0, 0.0, 0.0, 0.0])
            q[0] += k in all_[c]['done']
            q[1] += all_[c]['cell'][k] / 60
            q[2] += sum(all_[c]['people'][k].values()) / 60
            q[3] += all_[c]['sec'][k] / 3600 / P['ready']
        share = all_[c]['first'] / 60 / sum(len(all_[c]['done'] & {k for k in all_[c]['cell'] if k[0].split('/')[0] == m}) for m, d in work if d == c)  # fmt: skip
        for (m, d), q in work.items():
            if d == c:
                q[4] = q[0] * share
    write('work.csv', [dict(machine=m, count=c, axes=q[0], takes_h=round(q[1], 3), people_h=round(q[2], 3), cell_h=round(q[3], 3), first_h=round(q[4], 3)) for (m, c), q in sorted(work.items())])  # fmt: skip
    for c in CASES:
        q = [v for (_, d), v in work.items() if d == c]
        t, p, h, f = (sum(v[i] for v in q) for i in (1, 2, 3, 4))
        print(f'{c:9} {sum(v[0] for v in q)} axes of {len(set(all_[c]["kinds"].values()))} kinds. The cell takes {t:.1f} h, people need {p:.1f} h round it, net {t - p:.1f} h of {sum(hand.values()) / 60:.0f} h, first line {t - p - f:.1f} h. Cell {h:.0f} h')  # fmt: skip


D = None


def init():
    global D
    import schedule

    D = schedule.data()


def one(a):
    """gauge: with the gauge cell of design/Gauge on both sides."""
    import schedule

    gauge, name, crew, seed = a
    cap = dict(GAUGE=1) if gauge else {}
    if gauge:
        w = rows('Gauge/data/work.csv')
        schedule.HAND['GAUGE'] = sum(num(r['pieces']) * num(r['people_s']) for r in w) / sum(num(r['pieces']) * num(r['cell_s']) for r in w)  # fmt: skip
    more = {}
    if name:
        cap['AXES'] = 1
        more['axes'] = name
    r = schedule.run(D, schedule.alt(**schedule.RISK, crew=crew, cap=cap, **more), seed)
    return r['days'], r['pay'], r['hours']['assembler'], r['busy'].get('AXES', 0)


def main():
    counts()
    if '--quick' in sys.argv:
        return
    cases = [('by hand', None), ('expected, first line', 'expected first'), ('expected, later lines', 'expected'), ('poor, later lines', 'poor')]  # fmt: skip
    todo = [(g, n, c, s) for g in (0, 1) for _, n in cases for c in CREWS for s in range(RUNS)]
    with cf.ProcessPoolExecutor(5, initializer=init) as ex:
        got = dict(zip(todo, ex.map(one, todo, chunksize=10)))
    out = []
    for g in (0, 1):
        for name, n in cases:
            for crew in CREWS:
                v = [got[g, n, crew, s] for s in range(RUNS)]
                mean = lambda k: sum(x[k] for x in v) / RUNS  # noqa: B023, E731
                out.append(dict(gauge_cell='yes' if g else 'no', case=name, crew=crew, runs=RUNS, days_p95=round(sorted(x[0] for x in v)[int(0.95 * RUNS)], 1), assembler_h=round(mean(2)), pay_usd=round(mean(1)), cell_days=round(mean(3), 1), best=''))  # fmt: skip
            three = out[-len(CREWS) :]
            quick = [r for r in three if r['days_p95'] <= LATE] or [min(three, key=lambda r: r['days_p95'])]
            min(quick, key=lambda r: r['pay_usd'])['best'] = 'yes'
            print(name, [(r['crew'], r['days_p95'], r['pay_usd'], r['best']) for r in three], flush=True)
    write('saving.csv', out)


if __name__ == '__main__':
    main()
