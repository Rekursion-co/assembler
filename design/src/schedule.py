"""Finite-capacity schedule for one complete factory: parts, frames, machine assembly, wiring, commissioning and a 48 h integrated run.
Time zero is when all material and purchased items are on the floor. Procurement lead time is outside this clock.
Build32: own workshop with used machines, brackets and holders made here, each machine tested on a bench under a hood before it goes into the line, because the line
has one safety zone. Also counts who is on site for how long and what that costs, so that crew and machines can be chosen for the lowest cost under 30 days.
"""

import csv, json, re, sys, heapq, math, random, collections as C, pathlib, concurrent.futures as cf

sys.dont_write_bytecode = True
from money import AUD

H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'
DAY = 86400.0
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
BASE = dict(
    cap=dict(
        TRANSFER=1,
        GATE=1,
        SAW=1,
        SAWB=1,
        SAWP=1,
        MILL=3,
        TURN=1,
        FINISH=1,
        INSPECT=1,
        POLYMER=1,
        REGRIP=1,
        BEAMFIT=1,
        WELD=1,
        REST=300,  # floor space, not a machine: welded parts lie for a night after the rough cut
    ),
    beams='buy',
    holders='print',
    adapters='make',
    plate='cut',
    drill=True,
    saws='split',
    crew=7,
    benches=4,
    tray=10,
    cart=6,
    finish=0.5,
    tumble=0.2,
    sample=0.3,
    auto=True,
    test=1.0,
    shift=(6, 22),
    week=7,
    machine_hours=(0, 24),
    mtbf=20.0,
    mttr=2.0,
    scrap=0.0,
    bad=0.0,
    vary=0.0,
    retest=0.0,
    spare_days=5,
    wip=300,  # parts under way at once, about half a day of work: room for them is 30 trays in two racks
)
RISK = dict(scrap=0.03, bad=0.02, vary=0.25, retest=0.25)
HOLE, FACE, CURE, GATE_H, SOAK_H = 25.0, 120.0, 4.0, 4.0, 48.0
REST_H = 12.0  # hours between the rough cut and the finish cut of a welded part. Shop custom, not measured
GUARD_BUILD, GUARD_STAND = (
    1.2,
    0.5,
)  # hours: rivet nuts, plywood and window of one guard panel, any time; standing it up after the last machine is in. Assumed
REPEAT_H, RETEST_H, INTO_H, LINE_H = (
    1.5,
    6.0,
    2.0,
    24.0,
)  # hours: a further copy of a tested machine; finding and curing a fault; setting a machine into the line and proving its links; whole line running dry


def person_hours(x, extra):
    return (
        1.0 + 0.15 * int(x['motors']) + 0.15 * extra
    )  # what a person must do in that time: plug in, measure the supplies, press the stop, confirm each direction of travel, hold a target before each sensor. Control/bench.py does the rest alone. Assumed


def test_hours(m, x, extra):
    return (
        2.0 + 0.5 * int(x['motors']) + 0.25 * extra
    )  # power, safety, direction, homing, limits, tuning and taught run: half an hour a motor, a quarter hour for each sensor, camera or valve, two hours for the rest. Assumed


# AUD an hour: published market wages (fitter 48.36, machinist 32 to 40, award 26 to 29 for assemblers), 30 % on-costs (super 12, leave 8, insurance and payroll tax 10). Evening shift + 15 %, night + 30 %, Saturday + 75 %, Sunday + 100 %, averaged over the pattern worked
# one crew builds the machines and tests what it built. Shares of the time a machine needs somebody standing at it are assumed
WAGE = dict(machinist=40.0, helper=34.0, assembler=36.0, technician=50.0, manager=65.0)
ON = 1.3
SHIFT = {5: 1.075, 6: 1.19, 7: 1.3}
NIGHT = 1.36
HAND = dict(
    MILL=0.4,
    CELL=0.0,  # clamping is counted in design/Mill
    LONG=0.0,  # and in design/LongMill
    GAUGE=0.2,  # trays of the gauge cell. design/Gauge/src/work.py puts in its own count
    AXES=0.0,  # trays of the axis cell are counted with the hours at the bench
    TURN=0.5,
    SAWB=0.5,
    SAWP=0.5,
    SAW=0.5,
    GATE=1.0,
    INSPECT=1.0,
    TRANSFER=1.0,
    FINISH=1.0,
    REGRIP=1.0,
    POLYMER=0.2,
    BEAMFIT=1.0,
    WELD=1.0,
    REST=0.0,
)
LOAD = 0.85
IDLE = 1.1  # people in the shop are busy 85 % of the time at most; 10 % of the crew's shifts are called in vain


LIGHT = dict(CELL='cell', LONG='long')  # own light mills: the place in the plan, and its time in a Milled


class Milled(float):
    """Seconds at a mill of the workshop. `cell`: seconds in the mill cell of design/Mill, for parts that fit on its pallets.
    `long`: seconds in the long mill of design/LongMill, for the parts that do not.
    Used only if a case gives the plan a place CELL or LONG, which then helps the mills. The plan of the line has none.
    """

    cell = long = None


# s for one piece: a blank longer than the travel of a used mill is moved along and found again. Empty for the plan of the whole line, src/first_days.py fills it from Mill/data/elsewhere.csv
MOVES = {}


def milled(seconds, key, reach, pieces=1):
    s = Milled(seconds + MOVES.get(key, 0.0) / pieces)
    s.cell = reach[key] / pieces if key in reach else None
    s.long = LONG[key] / pieces if key in LONG else None
    return s


def by_size(s, blank, light):
    """A job without a program. The own mill into which its blank fits takes `light` times as long as the plan counts for a used mill."""
    q = Milled(s)
    a, b, c = blank
    if a <= 468 and b <= 236 and c <= 100:
        q.cell = s * light['CELL']
    elif a <= 2400 and b <= 600 and c <= 135 or a <= 3000 and b <= 120 and c <= 120:
        q.long = s * light['LONG']
    return q


def in_reach(mill='Mill'):
    """Parts that an own mill can make completely, with the seconds it needs for one piece."""
    f = H / mill / 'data/parts_in_reach.csv'
    return {(r['source'], r['part']): float(r['cell_s']) / int(r['pieces']) for r in rd(f)} if f.exists() else {}


LONG = in_reach('LongMill')


def gauge_reach():
    """Parts that the gauge cell deburrs and measures. Used only if a case gives the plan a place GAUGE. The plan of the line has none."""
    out = dict(job={}, plan={})
    for r in rd(H / 'Gauge/data/parts_in_reach.csv'):
        if r['kind'] == 'plan':
            out['plan'][r['name']] = float(r['minutes'])
        elif r['takes'] == 'yes':
            out['job'][r['name']] = float(r['cell_s'])
    return out


def to_gauge(jobs, reach):
    """Edges and the short look go from the hands of people to the cell."""
    for j, s in reach['job'].items():
        v = jobs[j]
        at = max(i for i, (k, _) in enumerate(v[1]) if k == 'INSPECT')
        # the look at the end stays for what the inspection plan still asks of people
        v[1] = [q for q in v[1][:at] if q[0] != 'FINISH'] + [('GAUGE', s), ('INSPECT', 0.0)] + v[1][at + 1 :]


def axes_reach(case):
    """Hours at the axes of each machine: of the cell, and of people who need less after it. Used only if a case gives the plan a place
    AXES. The plan of the line has none. case: poor, expected or best, with 'first' behind it for the first line."""
    count, first = case.split()[0], case.endswith('first')
    return {
        r['machine']: (
            float(r['cell_h']),
            float(r['takes_h']) - float(r['people_h']) - (float(r['first_h']) if first else 0),
        )
        for r in rd(H / 'Axis/data/work.csv')
        if r['count'] == count
    }


def which_saw(stock, material):
    """Flat aluminium and plastic goes to the plate saw. Steel, bar and block go to the band saw."""
    d = sorted(float(v) for v in re.findall(r'[\d.]+', stock)[:3]) or [0, 0, 0]
    return 'SAWP' if material != 'steel' and d[1] > 40 and (d[0] <= 25 or d[0] <= 35 and d[1] > 250) else 'SAWB'


def programs():
    """Minutes at the mill for every piece with an outline program, by machine: the time of its programs plus two minutes to clamp it for each side."""
    names = sorted((r['module'] for r in rd(H / 'data/machines.csv')), key=len, reverse=True)
    own = {r['no']: r['machine'] for r in rd(H / 'Holders/holders.csv')}
    many = {r['name']: int(r['number']) for q in ('units', 'feeds') for r in rd(H / f'Units/{q}.csv')}
    small, study, lathe, laser = C.defaultdict(list), C.defaultdict(list), C.Counter(), C.Counter()
    reach = in_reach()
    of = {
        r['name']: r['machine']
        for q in ('Units/units', 'Units/feeds', 'Slides/slides', 'Slides/own')
        for r in rd(H / f'{q}.csv')
    }
    for r in rd(H / 'Outlines/index.csv'):
        k = re.sub(r'^(J\d+|feeds|units|own)_', '', r['key'])
        m = of.get(r['key']) or own.get(k.split('_')[0]) or next((n for n in names if k.startswith(n + '_')), None)
        assert m, r['key']
        if float(r['minutes'] or 0) > 0:
            (study if re.fullmatch(re.escape(m) + r'_\d{3}\w?', r['key']) else small)[m] += [
                milled(
                    float(r['minutes']) * 60 + FACE * len({q.rsplit('_', 1)[-1] for q in r['programs'].split()}),
                    ('Outlines', r['key']),
                    reach,
                )
            ] * many.get(
                r['key'], 1
            )  # outline and holes of one side share the clamping
        elif 'turned' in r['note']:
            lathe[m] += many.get(r['key'], 1)
    for q in (
        'Units/units',
        'Units/feeds',
        'Slides/slides',
        'Slides/own',
    ):  # sheet up to 4 mm comes cut by laser, same rule as in outlines.py
        for r in rd(H / f'{q}.csv'):
            g = r['material']
            laser[r['machine']] += (
                int(r.get('number') or 1)
                if re.match('steel|stainless|tool|spring|shim', g)
                and 'EN AW' not in g
                and min(float(v) for v in r['size'].split('x')) <= 4.0
                else 0
            )
    return {m: sorted(v, reverse=True) for m, v in small.items()}, dict(study), lathe, laser


def data():
    ops = C.defaultdict(list)
    info = {}
    raw = {x['i']: x for x in rd(F / 'R51/parts/jobs.csv')}
    saw = {i: which_saw(x['stock_mm'], x['material']) for i, x in raw.items()}
    gone = json.loads((H / 'inputs/retired.json').read_text())[
        'frame'
    ]  # frame parts that this build leaves out need no work
    for x in rd(H / 'data/ops.csv'):
        if x['module'] == 'SYSTEM' and x['part'].startswith('Frame') and x['part'].split('/')[1].strip() in gone:
            continue
        ops[x['job']].append((saw[x['job']] if x['station'] == 'SAW' else x['station'], float(x['seconds'])))
        info[x['job']] = x
        x['blank'] = sorted((float(v) for v in re.findall(r'[\d.]+', raw[x['job']]['stock_mm'])[:3]), reverse=True)
    drill = C.defaultdict(lambda: [0, set()])
    item = {}  # number of the drawing for the number of the part in the study. Its programs drill all of its pieces
    for m in sorted((H / 'Machines').iterdir(), key=lambda p: p.name):  # a disk of Linux gives them in any order
        for h in rd(m / 'holes.csv'):
            q = drill[m.name, h['part']]
            item[m.name, h['part']] = f'{m.name}_{h["item"]}'
            q[0] += 1
            q[1].add((h['axis'], h['into']))
    for h in rd(H / 'Frame/holes.csv'):
        q = drill['SYSTEM', 'Frame/' + h['part']]
        item['SYSTEM', 'Frame/' + h['part']] = f'Frame_{h["item"]}'
        q[0] += 1
        q[1].add((h['axis'], h['into']))
    mach = {x['module']: x for x in rd(H / 'data/machines.csv') + rd(H / 'data/frame.csv')}
    dev = C.Counter(y['machine'] for y in rd(H / 'Parts/choice.csv'))
    for k, x in mach.items():
        x['devices'] = dev[k]
    for x in rd(H / 'Stages/time.csv'):
        mach[x['machine']].update(
            stage_h=x['fit_h'], stage_in=x['bought_parts'], stage_made=x['made_parts']
        )  # rails, screws, belts, gearboxes and their adapter pieces
    # setting two rails parallel and gluing them last, see bracketsteps.py. Assumed: 0.75 h a pair with a dial gauge
    two = C.Counter(x['machine'] for x in rd(H / 'Stages/moments.csv') if x['rails_sharing'] == '2')
    for m, n in two.items():
        mach[m]['stage_h'] = float(mach[m]['stage_h']) + 0.75 * n / 2
        mach[m]['bonds'] = max(1, int(mach[m]['bonds'] or 0))
    for x in rd(H / 'Stages/glued.csv') if (H / 'Stages/glued.csv').exists() else []:
        if 'epoxy' in x['how'] or 'glue' in x['how']:
            mach[x['machine']]['bonds'] = max(
                1, int(mach[x['machine']]['bonds'] or 0)
            )  # the glue cures before the machine goes on
    small, study, lathe, laser = programs()
    reach, pieces = in_reach(), C.Counter(item.values())
    weld = rd(H / 'data/weld_time.csv')
    for m, x in mach.items():
        x['mill_s'], x['outline_s'], x['weld_s'], x['lathe'], x['laser'] = (
            small.get(m, []),
            study.get(m, []),
            [
                [
                    *(float(r.get(k) or 0) * 60 for k in ('minutes', 'rough_mill_min', 'mill_min', 'bench_min')),
                    ('Programs', f'{r["where"]}_{r["part"]}') in LONG,
                ]
                for r in weld
                if r['where'] == m
            ],
            lathe[m],
            laser[m],
        )
    look = C.Counter()  # minutes at the inspection bench for the sizes of the inspection plan
    for r in rd(H / 'Parts/inspection.csv'):
        look[r['machine']] += float(r['minutes'])
    for m, x in mach.items():
        x['look'] = look[{'FRAME': 'Frame'}.get(m, m)] * 60
    mach['FRAME']['guard'] = [float(r['minutes']) * 60 for r in weld if r['where'] == 'GUARD']
    return (
        ops,
        info,
        {
            k: milled(v[0] * HOLE + len(v[1]) * FACE, ('Programs', item[k]), reach, pieces[item[k]])
            for k, v in drill.items()
        },
        mach,
        rd(F / 'Continuity/graph.csv'),
    )


class Work:
    """Clock that only runs inside the shift, on the first `week` days of each week. Day 0 is a Monday."""

    def __init__(s, shift, week=7):
        (s.a, s.b), s.w = (v * 3600.0 for v in shift), week

    def add(s, t, sec):
        while True:
            d = math.floor(t / DAY) * DAY
            t = max(t, d + s.a)
            if d / DAY % 7 >= s.w:
                t = d + DAY + s.a
                continue
            if t >= d + s.b - 1e-6:
                t = d + DAY + s.a
                continue
            r = d + s.b - t
            if sec <= r + 1e-9:
                return t + sec
            sec -= r
            t = d + DAY + s.a


def run(D, cfg, seed=0, log=None):
    ops, info, drill, mach, graph = D
    rng = random.Random(seed)
    cap = cfg['cap']
    staff = Work(cfg['shift'], cfg['week'])
    mac = Work(cfg['machine_hours'])
    order = {x['station']: n for n, x in enumerate(graph)}
    ftime = lambda s: s * (1 if not cfg['vary'] else rng.triangular(1 - cfg['vary'] * 0.4, 1 + cfg['vary'] * 1.6, 1))

    def station(x):
        if x['module'] != 'SYSTEM':
            return x['instance'] if x['module'] == 'N02' else x['module']
        a = x['part'].split('/')[0].strip()
        return {'Winding': 'Winding', 'Bench': 'Bench'}.get(a, 'Local-frames')

    jobs = {}
    drilled = set()
    for j, b in ops.items():
        x = info[j]
        st = station(x)
        b = [('SAW', d) if k.startswith('SAW') and cfg['saws'] == 'one' else (k, d) for k, d in b]
        if cfg.get('light'):
            b = [(k, by_size(d, x['blank'], cfg['light']) if k == 'MILL' else d) for k, d in b]
        if x['route'] == 'paired channel' and cfg['beams'] == 'buy':
            b = [('GATE', 11.0), ('INSPECT', 120.0), ('TRANSFER', 900.0)]
        p = x['part'].split('/')[-1]
        key = (x['module'], 'Frame/' + p if x['part'].startswith('Frame') else p if x['module'] != 'SYSTEM' else '-')
        d = drill.get(key, 0) if cfg['drill'] and x['route'] != 'supplier' else 0
        if d:
            drilled.add((st if x['module'] == 'N02' else x['module'], key[1]))
        if d:
            k = next((n for n, q in enumerate(b) if q[0] == 'FINISH'), max(0, len(b) - 2))
            b.insert(k, ('MILL', d))
        if (
            cfg['plate'] == 'cut'
            and x['route'] != 'supplier'
            and b[0][0] == 'SAWP'
            or cfg['plate'] == 'cut'
            and any(k == 'SAWP' for k, _ in b)
        ):
            b = [(k, d) for k, d in b if k != 'SAWP']  # plates come cut to size from the metal merchant
        load = (
            cfg['tray'] if float(x['kg'] or 9) < 1.0 else cfg['cart']
        )  # small parts travel ten to a tray, others four to a cart
        b = [
            (
                k,
                (
                    d * cfg.get('look', 1.0) * (cfg['sample'] if x['module'] == 'N02' else 1.0)
                    if k == 'INSPECT'
                    else (
                        d / load
                        if k == 'TRANSFER'
                        else d * (cfg['tumble'] if load == cfg['tray'] else cfg['finish']) if k == 'FINISH' else d
                    )
                ),
            )
            for k, d in b
        ]  # a cart takes several parts; edges are milled in the same clamping and small parts tumbled, so hand work on edges is halved
        jobs[j] = [st, b, x['route'] == 'supplier' or (x['route'] == 'paired channel' and cfg['beams'] == 'buy')]
    n = 0
    for (m, p), d in (
        drill.items() if cfg['drill'] else []
    ):  # holes in parts whose job in the study has another number, or none, are drilled as a job of their own
        for u in [q['station'] for q in graph if q['module'] == 'N02'] if m == 'N02' else [m]:
            if (u, p) in drilled:
                continue
            jobs[f'D{n}'] = [
                'Local-frames' if m == 'SYSTEM' else u,
                [
                    ('TRANSFER', 300.0 / cfg['cart']),
                    ('MILL', max(0, d - 600.0) if p.startswith('A') and p[1:].isdigit() else d),
                    ('TRANSFER', 300.0 / cfg['cart']),
                ],
                False,
            ]
            n += 1
    n = 0
    held = C.Counter()
    came = C.Counter()
    kind = {
        (y['machine'], y['item']): y for y in rd(H / 'Holders/holders.csv')
    }  # printed nylon holders arrive with the bought parts, taped parts need none
    for y in rd(H / 'Parts/choice.csv'):
        q = kind.get((y['machine'], y['item']))
        k = int(y['made_pieces'] or 0)
        if cfg['holders'] == 'print' and q and q['result'] == 'taped on':
            continue
        (came if cfg['holders'] == 'print' and q and q['material'].startswith('nylon') else held)[y['machine']] += k
    for y in rd(H / 'Electrical/vacuum.csv'):
        held[y['machine']] += 1  # vacuum tank
    for m, x in mach.items():
        came[m] += int(x.get('stage_in', 0))
        (came if cfg['adapters'] == 'buy' else held)[m] += int(x.get('stage_made', 0))
    little = Milled(cfg.get('small', 600.0))  # a small part without a program. The mill cell can take it
    if cfg.get('light'):
        little.cell = little * cfg['light']['CELL']
    for m, x in mach.items():
        for u in [m] if m != 'N02' else [q['station'] for q in graph if q['module'] == 'N02']:
            for i_ in range(
                max((int(x['added_parts']) + int(x['spacers']) if m != 'N02' else 0) + held[m], len(x['mill_s']))
            ):  # parts Build30 added that the study never made, and the holders and small parts for bought items
                a_ = i_ - len(x['mill_s'])
                if x['lathe'] <= a_ < x['lathe'] + x['laser']:
                    jobs[f'E{n}'] = [
                        'Local-frames' if m == 'FRAME' else u,
                        [('GATE', 11.0), ('INSPECT', 30.0), ('TRANSFER', 120.0 / cfg['tray'])],
                        True,
                    ]
                    n += 1
                    continue
                jobs[f'X{n}'] = [
                    'Local-frames' if m == 'FRAME' else u,
                    [
                        ('TRANSFER', 300.0 / cfg['tray']),
                        ('SAWB' if cfg['saws'] == 'split' else 'SAW', 120.0),
                        (('MILL', x['mill_s'][i_]) if a_ < 0 else ('TURN' if a_ < x['lathe'] else 'MILL', little)),
                        ('FINISH', 300.0 * cfg['tumble']),
                        ('INSPECT', 30.0),
                        ('TRANSFER', 300.0 / cfg['tray']),
                    ],
                    False,
                ]
                n += 1
        for u in [m] if m != 'N02' else [q['station'] for q in graph if q['module'] == 'N02']:
            for s_ in x['outline_s']:
                jobs[f'P{n}'] = [
                    'Local-frames' if m == 'FRAME' else u,
                    [('TRANSFER', 300.0 / cfg['cart']), ('MILL', s_), ('TRANSFER', 300.0 / cfg['cart'])],
                    False,
                ]
                n += 1  # steps milled from the block
            for s_, rough, size, hand, fits in x['weld_s']:
                if fits and cfg.get('light'):  # the long mill holds this base: its pit
                    rough, size = Milled(rough), Milled(size)
                    rough.long, size.long = rough * cfg['light']['WELD'], size * cfg['light']['WELD']
                jobs[f'W{n}'] = [
                    'Local-frames' if m == 'FRAME' else u,
                    [
                        ('TRANSFER', 300.0 / cfg['cart']),
                        ('WELD', s_),
                        ('INSPECT', 300.0 if rough else 60.0),
                        *(
                            [
                                ('MILL', rough),
                                ('REST', REST_H * 3600),
                                ('MILL', size),
                                ('FINISH', hand),
                                ('INSPECT', 300.0),
                            ]
                            if rough
                            else []
                        ),
                        ('TRANSFER', 300.0 / cfg['cart']),
                    ],
                    False,
                ]
                n += 1  # seams of parts whose pieces are cut in jobs of their own
        for u in (
            ([m] if m != 'N02' else [q['station'] for q in graph if q['module'] == 'N02']) if m != 'FRAME' else []
        ):  # motors, and one kit of terminals and cables
            for i_ in range(int(x['motors']) + 1 + came[m]):
                jobs[f'E{n}'] = [
                    u,
                    [
                        ('GATE', 11.0),
                        ('INSPECT', 30.0),
                        ('TRANSFER', 120.0 if i_ <= int(x['motors']) else 120.0 / cfg['tray']),
                    ],
                    True,
                ]
                n += 1  # each small bought part is inspected alone and shares the trip of its machine's tray
    for i_, s_ in enumerate(mach['FRAME']['guard']):
        jobs[f'G{i_}'] = ['Guard', [('SAWB', 300.0), ('WELD', s_), ('TRANSFER', 300.0)], False]
    if log == 'by hand':  # seconds that people spend on edges and on the look at each part that is made here
        return {j: sum(d for k, d in v[1] if k in ('FINISH', 'INSPECT')) for j, v in jobs.items() if not v[2]}
    gauge = gauge_reach() if 'GAUGE' in cap else None
    if gauge:
        to_gauge(jobs, gauge)
    for (
        m,
        x,
    ) in (
        mach.items()
    ):  # the sizes of the inspection plan come on top of the short look, at the last inspection of the parts made here
        us = (
            {'Local-frames'}
            if m == 'FRAME'
            else {q['station'] for q in graph if q['module'] == 'N02'} if m == 'N02' else {m}
        )
        L = [v[1] for v in jobs.values() if v[0] in us and not v[2] and any(k == 'INSPECT' for k, _ in v[1])]
        for b in L:
            i_ = max(i for i, (k, _) in enumerate(b) if k == 'INSPECT')
            by_hand = x['look'] - (60 * gauge['plan'].get(m, gauge['plan'].get('Frame', 0) if m == 'FRAME' else 0) if gauge else 0)  # fmt: skip
            b[i_] = ('INSPECT', b[i_][1] + by_hand * cfg.get('look', 1.0) / len(L))
    milled_away = {}  # used mill hours of the parts that a milling shop makes
    if cfg.get('outside'):
        # A part that no own mill can finish is ordered milled, and lies there at the start like every bought part. A base that is
        # welded here goes to the shop once, for so many days. Whatever else has to be milled on it is done there too.
        own = [LIGHT[k] for k in LIGHT if k in cap]
        for j, v in jobs.items():
            b = v[1]
            away = [i for i, (k, d) in enumerate(b) if k == 'MILL' and all(getattr(d, o, None) is None for o in own)]
            if not away:
                continue
            welds = [i for i, (k, _) in enumerate(b[: away[-1]]) if k == 'WELD']
            first = next(i for i, (k, _) in enumerate(b) if k == 'MILL' and i > welds[-1]) if welds else 0
            milled_away[j] = sum(d for k, d in b[first : away[-1] + 1] if k == 'MILL') / 3600
            v[1] = [*b[:first], ('REST', cfg['outside'] * DAY), *b[away[-1] + 1 :]] if welds else b[away[-1] + 1 :]
            if not v[1]:
                v[1] = [('TRANSFER', 60.0)]
    need = C.Counter(v[0] for v in jobs.values())
    kit = {}
    free = dict(cap)
    queue = C.defaultdict(list)
    ev = []
    wip = 0
    peak = 0
    busy = C.Counter()
    done = 0
    again = C.Counter()
    # purchased goods are inspected first, then machine kits in commissioning order
    pr = {
        j: (0 if v[2] and cfg['bad'] >= 0 else 1, order.get(v[0], 999), -sum(d for _, d in v[1]))
        for j, v in jobs.items()
    }
    for j in milled_away:  # bases that go to the shop are welded first of all: one that is rejected has to go twice
        if any(k == 'WELD' for k, _ in jobs[j][1]):
            pr[j] = (0, -1, pr[j][2])
    if cfg.get('fifo'):
        pr = {j: (0, int(j) if j.isdigit() else 9e9, 0) for j in jobs}
    pos = {j: 0 for j in jobs}
    hold = sorted((pr[j], j) for j, v in jobs.items() if not v[2])
    hold.reverse()  # made parts are released only while there is floor space
    for j, v in jobs.items():
        if v[2]:
            heapq.heappush(queue[v[1][0][0]], (pr[j], j))
    for _ in range(min(cfg['wip'], len(hold))):
        p, j = hold.pop()
        heapq.heappush(queue[jobs[j][1][0][0]], (p, j))

    rank = {}
    in_light = lambda j, k: getattr(jobs[j][1][pos[j]][1], LIGHT[k], None)

    def by_own(j):
        """0: no own mill of this case can do it. 1: they need more than twice as long. 2: the rest."""
        if (j, pos[j]) in rank:
            return rank[j, pos[j]]
        d = jobs[j][1][pos[j]][1]
        own = [v for k, v in ((k, getattr(d, LIGHT[k], None)) for k in LIGHT if k in cap) if v is not None]
        rank[j, pos[j]] = r = 0 if not own else 1 if min(own) > 2 * d else 2
        return r

    def start(k, t):
        if k == 'MILL':
            for q in LIGHT:
                if q in cap:
                    start(q, t)
        # an own light mill takes the next part in the queue of the mills that it can make. Both have a program for it
        wait = queue['MILL' if k in LIGHT else k]
        while free[k] and wait:
            if k in LIGHT:
                q = min((q for q in wait if in_light(q[1], k) is not None), default=None)
            elif k == 'MILL' and cfg.get('light'):
                # the used mill does what own mills cannot do or do slowly
                q = min(wait, key=lambda q: (by_own(q[1]), q))
                wait.remove(q)
                heapq.heapify(wait)
            else:
                q = heapq.heappop(wait)
            if q is None:
                break
            _, j = q
            free[k] -= 1
            d = ftime(jobs[j][1][pos[j]][1] if k not in LIGHT else in_light(j, k))
            if k in LIGHT:
                wait.remove(q)
                heapq.heapify(wait)
            if cfg['mtbf'] and rng.random() < d / 3600 / cfg['mtbf']:
                d += rng.expovariate(1 / cfg['mttr']) * 3600
            e = mac.add(t, d)
            busy[k] += d
            heapq.heappush(ev, (e, 1, k, j))
            if log is not None:
                log.append((j, jobs[j][0], pos[j], k, t, e))

    for k in list(cap):
        start(k, 0.0)
    while ev:
        t, typ, k, j = heapq.heappop(ev)
        if typ == 0:
            heapq.heappush(queue[k], (pr[j], j))
            start(k, t)
            continue
        free[k] += 1
        v = jobs[j]
        if k == 'INSPECT' and v[2] and rng.random() < cfg['bad']:
            heapq.heappush(ev, (t + cfg['spare_days'] * DAY, 0, k, j))
            start(k, t)
            continue
        if k == 'INSPECT' and not v[2] and again[j] < 3 and rng.random() < cfg['scrap']:
            again[j] += 1
            pos[j] = -1
        pos[j] += 1
        if pos[j] < len(v[1]):
            q = v[1][pos[j]][0]
            heapq.heappush(queue[q], (pr[j], j))
            start(q, t)
        else:
            done += 1
            need[v[0]] -= 1
            if not v[2] and hold:
                p, q = hold.pop()
                s0 = jobs[q][1][0][0]
                heapq.heappush(queue[s0], (p, q))
                start(s0, t)
            if not need[v[0]]:
                kit[v[0]] = t
        start(k, t)
    assert done == len(jobs)
    parts_end = max(kit.values())
    # frames, assembly, test and commissioning: one pool of people
    pool = [0.0] * cfg['crew']
    bench_ = [0.0] * cfg['benches']
    lane = [0.0] * 2
    guard_ = 0.0
    built = {}
    ok = {}
    people = []
    shifts = {}
    bench = {}
    names = [x['station'] for x in graph]
    mod = {x['station']: x['module'] for x in graph}
    dep = {x['station']: [q for q in x['needs'].split() if q in order] for x in graph}
    seen = C.Counter()
    alone = {}
    tasks = []
    real = lambda s: mod[s] in mach

    def put(kind, s, ready, hours, n):
        tasks.append([ready, dict(erect=0, line=1, test=2, assemble=3)[kind], order[s], kind, s, hours, n])

    for s in names:
        if s == 'Local-frames':
            continue
        if s not in kit:
            built[s] = 0.0
        else:
            put(
                'assemble',
                s,
                kit[s],
                float(mach[mod[s]]['assembly_h']) + float(mach[mod[s]].get('stage_h', 0)) if real(s) else 6.0,
                1,
            )
    if 'AXES' in cap:  # the cell takes the axes of one machine after the other, as soon as its parts are there
        axes, t_ = axes_reach(cfg.get('axes', 'expected')), 0.0
        for q in sorted(tasks, key=lambda q: q[0]):
            if real(q[4]) and mod[q[4]] in axes:
                cell_h, less = axes[mod[q[4]]]
                t_ = staff.add(max(t_, q[0]), cell_h * 3600)
                busy['AXES'] += cell_h * 3600
                q[0] = t_
                q[5] -= less
    sent = set()

    def into():  # what may go into the line now: frames stand, machine tested or bench built, the stations it needs are there
        for s in names:
            if s == 'Local-frames' and s not in sent and all(q in ok for q in dep[s]):
                sent.add(s)
                put(
                    'erect', s, max([kit[s]] + [ok[q] for q in dep[s]]), float(mach['FRAME']['mech_h']) / 2, 2
                )  # site, gauges and outside holder are checked first
            if (
                s in sent
                or s == 'Local-frames'
                or s not in dep['Local-frames']
                and 'Local-frames' not in built
                or not (s in bench if real(s) else s in built and all(q in ok for q in dep[s]))
            ):
                continue
            sent.add(s)
            put(
                'line',
                s,
                max(
                    built.get('Local-frames', 0.0),
                    bench.get(s, built[s]),
                    *([ok[q] for q in dep[s]] if not real(s) else [0.0]),
                ),
                (
                    (0.5 if mod[s] == 'N02' and seen['N02'] > 1 else INTO_H)
                    if real(s)
                    else 4.0 if s in ('Bench', 'Winding') else GATE_H / 4
                ),
                2,
            )

    into()
    ng = len(mach['FRAME']['guard'])
    order['Guard'] = 998
    (
        [tasks.append([kit['Guard'], 3, 998, 'guard', 'Guard', GUARD_BUILD * 3, 1]) for _ in range(math.ceil(ng / 3))]
        if ng
        else None
    )
    while tasks:
        fr = sorted(range(len(pool)), key=lambda i: pool[i])
        begin = lambda q: max(
            q[0], pool[fr[q[6] - 1]], min(bench_) if q[3] == 'test' else 0.0, min(lane) if q[3] == 'line' else 0.0
        )
        q = min(tasks, key=lambda q: (begin(q), q[1], q[2]))
        tasks.remove(q)
        a = begin(q)
        _, _, _, kind_, s, h, n_ = q
        a = staff.add(a, 0.0)
        e = staff.add(a, ftime(h * 3600))
        e1 = (
            a + (e - a) * alone.get(s, 1.0)
            if kind_ == 'test' and e - a < 8 * 3600
            else e if kind_ != 'test' else staff.add(a, h * 3600 * alone.get(s, 1.0))
        )
        for i in fr[:n_]:  # paid in whole 8 hour shifts
            pool[i] = e1
            g = a  # during a bench test the person is free once their part is done
            while g < e1:
                d_ = math.floor(g / DAY)
                hh = (g - d_ * DAY) / 3600 - cfg['shift'][0]
                (
                    shifts.setdefault((i, d_, int(hh // 8)), C.Counter()).update(
                        {'technician' if kind_ == 'test' else 'both' if kind_ == 'line' else 'assembler': 1}
                    )
                    if 0 <= hh < cfg['shift'][1] - cfg['shift'][0]
                    else None
                )
                g += 3600 * 0.5
        people.append(
            (
                s,
                dict(
                    erect='erect', assemble='assemble', guard='guard panels', test='test on bench', line='into the line'
                )[kind_],
                a,
                e,
                e1,
            )
        )
        if kind_ == 'erect':
            built[s] = ok[s] = e
        elif kind_ == 'guard':
            guard_ = max(guard_, e)
        elif kind_ == 'assemble':
            built[s] = e + (CURE * 3600 if real(s) and int(mach[mod[s]]['bonds']) else 0)
            if real(s):
                x = mach[mod[s]]
                seen[mod[s]] += 1
                h = cfg['test'] * (test_hours(mod[s], x, int(x['devices'])) if seen[mod[s]] == 1 else REPEAT_H)
                share = (
                    min(1.0, cfg['test'] * person_hours(x, int(x['devices'])) / h)
                    if cfg['auto'] and seen[mod[s]] == 1
                    else 1.0
                )
                hand_ = h * share
                if rng.random() < (cfg['retest'] if seen[mod[s]] == 1 else cfg['retest'] / 4):
                    h += RETEST_H
                    hand_ += RETEST_H
                put('test', s, built[s], h, 1)
                alone[s] = hand_ / h
        elif kind_ == 'test':
            bench_[bench_.index(min(bench_))] = e
            bench[s] = e
        else:
            lane[lane.index(min(lane))] = e
            ok[s] = e
        into()
        if not tasks:
            for s in names:
                if s not in sent and s != 'Local-frames' and not real(s):
                    built.setdefault(s, 0.0)
            into()
    assert len(ok) == len(names), sorted(set(names) - set(ok))
    shut = staff.add(max(*ok.values(), guard_), ftime(GUARD_STAND * ng / 2 * 3600))
    (
        people.append(('Guard', 'close it round the line', max(*ok.values(), guard_), shut, shut)) if ng else None
    )  # two people, once the last machine is in
    line = staff.add(shut, ftime(LINE_H * 3600))
    people.append(('line', 'dry run', shut, line, line))
    end = line + SOAK_H * 3600
    # who is on site and what it costs
    M_ = cfg['machine_hours'][1] - cfg['machine_hours'][0]
    shop = math.ceil(parts_end / DAY)
    hand = sum(v * HAND[k] for k, v in busy.items() if k != 'GATE') / 3600
    n_ = M_ // 8
    n_shop = max(2, math.ceil(n_ * hand / (shop * M_) / LOAD) / n_)
    # paid in 8 hour shifts, so one more person on one of three shifts is a third. Goods in (GATE) is booked by the manager.
    # Without a used mill one machinist sets the own mills up by day
    ops_ = max(1, math.ceil(cap['MILL'] / 3)) if cap['MILL'] else 1 / n_
    H_ = dict(
        machinist=ops_ * M_ * shop,
        helper=(n_shop - ops_) * M_ * shop,
        assembler=8 * IDLE * sum((c['assembler'] + c['both'] / 2) / sum(c.values()) for c in shifts.values()),
        technician=8 * IDLE * sum((c['technician'] + c['both'] / 2) / sum(c.values()) for c in shifts.values())
        + 3 * 16 * math.ceil((line - max(ok.values())) / DAY)
        + 2 * 24 * 2,
        manager=10.0 * math.ceil(end / DAY),
    )
    paid = {
        k: round(
            v
            * WAGE[k]
            * AUD
            * ON
            * (NIGHT if k in ('machinist', 'helper') and M_ > 16 else SHIFT[cfg['week']] if k != 'manager' else 1.0)
        )
        for k, v in H_.items()
    }
    pay = sum(paid.values())
    if log is not None:
        log.append(people)
    return dict(
        milled_away=milled_away,
        days=end / DAY,
        parts=parts_end / DAY,
        frames=built['Local-frames'] / DAY,
        assembled=max(built.values()) / DAY,
        benched=max(bench.values()) / DAY,
        commissioned=line / DAY,
        hours={k: round(v) for k, v in H_.items()},
        pay=round(pay),
        paid=paid,
        shop=n_shop,
        busy={k: round(v / DAY / cap[k], 2) for k, v in busy.items()},
        jobs=len(jobs),
        last=max(ok, key=ok.get),
    )


def pack(a):
    D, cfg, seeds = a
    return [run(D, cfg, s) for s in seeds]


NOTE = dict(
    machinist='mills and lathe, round the clock while parts are made',
    helper='saws, carrying, edges, inspection',
    assembler='frame, machines, half of the work in the line, whole shifts',
    technician='tests, half of the work in the line, dry run and final run, whole shifts',
    manager='10 h a day',
)


def alt(**k):
    c = json.loads(json.dumps(BASE))
    for a, b in k.items():
        if a == 'cap':
            c['cap'].update(b)
        else:
            c[a] = b
    return c


if __name__ == '__main__':
    import time

    t0 = time.time()
    D = data()
    quiet = alt(mtbf=0)
    log = []
    r = run(D, quiet, 0, log)
    people = log.pop()
    print('nominal', {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
    with open(H / 'data/schedule_ops.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['job', 'machine', 'step', 'station', 'start_s', 'end_s'])
        w.writerows([(*q[:4], round(q[4], 2), round(q[5], 2)) for q in log])
    with open(H / 'data/schedule_people.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['machine', 'task', 'start_s', 'end_s', 'person_until_s'])
        w.writerows([(*q[:2], *(round(v, 2) for v in q[2:])) for q in people])
    if '--nominal' in sys.argv:
        sys.exit()
    roster = C.defaultdict(list)
    risk = alt(**RISK)
    cases = {
        'Plan, no faults': quiet,
        'Plan with breakdowns, scrap, bad deliveries and retests': risk,
        'Every part carried alone': alt(**RISK, cart=1),
        'Edges all by hand': alt(**RISK, finish=1.0, tumble=1.0),
        'One saw for everything': alt(**RISK, saws='one'),
        'Plates sawn here': alt(**RISK, plate='saw'),
        'Every part of the 32 alike cassettes inspected': alt(**RISK, sample=1.0),
        'Bench tests watched by a person all the time': alt(**RISK, auto=False),
        'Inspection takes twice as long': alt(**RISK, look=2.0),
        'Two mills instead of three': alt(**RISK, cap=dict(MILL=2)),
        'One mill': alt(**RISK, cap=dict(MILL=1)),
        'Tests take half as long again': alt(**RISK, test=1.5),
        'Tests take twice as long': alt(**RISK, test=2.0),
        'Every second machine fails its first test': alt(**{**RISK, 'retest': 0.5}),
        'One technician fewer': alt(**RISK, crew=BASE['crew'] - 1),
        'One test bench fewer': alt(**RISK, benches=BASE['benches'] - 1),
        'Workshop runs 16 h a day': alt(**RISK, machine_hours=(6, 22)),
        'Breakdowns twice as often': alt(**RISK, mtbf=10.0),
        'Scrap 8%, bad deliveries 5%': alt(**{**RISK, 'scrap': 0.08, 'bad': 0.05}),
        'Replacement parts take 10 days': alt(**RISK, spare_days=10),
    }
    out = []
    with cf.ProcessPoolExecutor(8) as ex:
        fut = {
            n: [
                ex.submit(pack, (D, c, range(i, i + 10)))
                for i in range(0, 10 if n == 'Plan, no faults' else 200 if 'Plan with' in n else 40, 10)
            ]
            for n, c in cases.items()
        }
        for n, fs in fut.items():
            for f in fs if 'Plan with' in n else []:
                for x in f.result():
                    [roster[k].append((x['hours'][k], x['paid'][k])) for k in x['hours']]
            v = sorted(x['days'] for f in fs for x in f.result())
            q = lambda p: v[min(len(v) - 1, int(p * len(v)))]
            out.append(
                dict(
                    case=n,
                    runs=len(v),
                    median_days=round(q(0.5), 1),
                    p95_days=round(q(0.95), 1),
                    worst_days=round(v[-1], 1),
                    under_30=f'{sum(x < 30 for x in v) / len(v):.0%}',
                )
            )
            print(out[-1], flush=True)
    with open(H / 'data/schedule_cases.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, out[0], lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    with open(H / 'data/roster.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['role', 'hours', 'pay_USD', 'note'])
        w.writerows(
            [
                (k, round(sum(a for a, _ in v) / len(v)), round(sum(b for _, b in v) / len(v)), NOTE[k])
                for k, v in roster.items()
            ]
        )  # mean of the runs with faults
    print({k: round(sum(b for _, b in v) / len(v)) for k, v in roster.items()}, round(time.time() - t0, 1), 's')
