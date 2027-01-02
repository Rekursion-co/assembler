"""The days of the first line. Called by firstline.py.

First the weeks before the clock. Frame and guard come first: the cells stand in the frame, and no cell may run while somebody is inside the guard or while the
guard is open. Then the four cells are built one after the other, because the motor cell makes the motors of the others, and motors, screws,
cables and cabinets are made. Then the clock of schedule.py starts with the places that work, with the same rules as for the whole line.
"""

import collections as C
import concurrent.futures as cf
import datetime as dt
import functools
import hashlib
import json
import math
import re
import sys

import all_cells
import buying
import cutlist
import first_frame
import first_order
import schedule
from first_places import H, f, owner, say, table, there

CREWS = (4, 5, 6, 7)
CAP = dict(
    MILL=2, CELL=1, GAUGE=1
)  # docs/decisions.md: the mill cell saves the third used mill, the lathe cell the used lathe
BENCHES = 3  # planning/swaps.csv leaves one of the four out
LIMIT = 30.0
LATE = 'assembler, late shift'
INSIDE = ('erect', 'into the line', 'dry run')  # work of people inside the guard
CELL_WORK = ('CELL', 'GAUGE')  # the cells that work while the clock runs


@functools.lru_cache(maxsize=None)
def hours():
    return {r['name']: f(r['value']) for r in table('inputs/first_hours.csv') if r['unit'] != 'yes or no'}


@functools.lru_cache(maxsize=None)
def whole():
    """The work of the whole line, with the shares of the cells."""
    schedule.MOVES = {(r['source'], r['part']): f(r['moves_h']) * 3600 / int(r['pieces']) for r in table('Mill/data/elsewhere.csv') if f(r['moves_h'])}  # fmt: skip
    all_cells.init()
    # share of its time in which the lathe cell needs a person: design/Lathe/src/work.py counts it from the turned parts
    schedule.HAND['TURN'] = next(f(r['people']) for r in table('Lathe/data/saving.csv') if r['case'] == 'lathe cell')
    return all_cells.D


def docks():
    return {u for r in table('Electrical/rails.csv') if r['rail'] == 'N02-D' for u in r['serves'].split()}


def frame_jobs(info):
    return {j for j, x in info.items() if x['module'] == 'SYSTEM' and x['part'].split('/')[0].strip() == 'Frame'}


def work(P):
    """The tables of the places that work. Frame and guard are not among them: they stand before the clock starts."""
    ops, info, drill, mach, graph = with_frame(P)
    gone = frame_jobs(info)
    mach = mach | dict(FRAME=mach['FRAME'] | dict(mech_h=str(hours()['frame_again_h']), guard=[], look=0, weld_s=[]))
    return (
        {j: v for j, v in ops.items() if j not in gone},
        {j: v for j, v in info.items() if j not in gone},
        drill,
        mach,
        graph,
    )


def frame_out(P):
    """Numbers of the frame parts that the first line leaves out."""
    return {r['no'] for r in first_frame.loose(P) if r['first_line'] != 'stays'}


@functools.lru_cache(maxsize=None)
def frame_hours(extra):
    """Hours at each kind of machine for frame and guard, when only the used mills are there. From a plan of the line that still has them in it."""
    from first_places import Places

    P = Places(extra)
    D, log = with_frame(P), []
    out_ = {i for r in table('Frame/parts.csv') if r['no'] in frame_out(P) for i in r['ids'].split()}
    nobody = {j for j in frame_jobs(D[1]) if D[1][j]['part'].split('/')[-1].strip() in out_}
    D = ({j: v for j, v in D[0].items() if j not in nobody}, {j: v for j, v in D[1].items() if j not in nobody}, *D[2:])
    gone = frame_jobs(D[1])
    cap = {k: v for k, v in CAP.items() if k == 'MILL'}
    schedule.run(D, schedule.alt(cap=cap, benches=BENCHES, crew=CREWS[1], mtbf=0), 0, log)
    log.pop()
    out = C.Counter()
    for j, st, _, k, a, e in log:
        if j in gone or st in ('Local-frames', 'Guard'):
            out[k] += (e - a) / 3600
    n = len(D[3]['FRAME']['guard'])
    return dict(out) | dict(
        erect=f(D[3]['FRAME']['mech_h']), panels=n * schedule.GUARD_BUILD, close=n * schedule.GUARD_STAND
    )


def with_frame(P):
    """The same tables without the places that wait."""
    ops, info, drill, mach, graph = whole()
    d = docks()

    def off(station, module):
        return module in P.wait or station in P.wait or 'N02-D' in P.wait and station in d

    def station(x):
        if x['module'] != 'SYSTEM':
            return x['instance'] if x['module'] == 'N02' else x['module']
        return x['part'].split('/')[0].strip()

    keep = [j for j, x in info.items() if not off(station(x), x['module'])]
    return (
        {j: ops[j] for j in keep},
        {j: info[j] for j in keep},
        {
            k: v for k, v in drill.items() if not off(k[0], k[0])
        },  # or run() makes a job of its own of every hole whose place has no job here
        {k: v for k, v in mach.items() if k not in P.wait},
        [q for q in graph if not off(q['station'], q['module'])],
    )


def run(D, seed=0, log=None, **k):
    """schedule.run with the jobs of the gauge cell that exist here."""
    keep = schedule.gauge_reach
    reach = keep()
    reach['job'] = {j: s for j, s in reach['job'].items() if j in D[0]}
    schedule.gauge_reach = lambda: reach
    try:
        return schedule.run(D, schedule.alt(cap=CAP, benches=BENCHES, **k), seed, log)
    finally:
        schedule.gauge_reach = keep


MINE = {}


def begin(extra):
    from first_places import Places

    MINE['D'] = work(Places(extra))


def rest(log, people):
    """Days in which a cell and somebody inside the guard would work at the same time. One of them has to wait, and here everything does: that is more than it can cost."""
    inside = [(a, e) for _, what, a, e, _ in people if what in INSIDE]
    marks = sorted([(a, 0, 1) for a, e in inside] + [(e, 0, -1) for a, e in inside] + [x for _, _, _, k, a, e in log if k in CELL_WORK for x in ((a, 1, 1), (e, 1, -1))])  # fmt: skip
    n, last, both = [0, 0], 0.0, 0.0
    for at, who, step in marks:
        both += (at - last) * (n[0] > 0 and n[1] > 0)
        n[who] += step
        last = at
    return both / 86400


def one(a):
    crew, seed = a
    log = []
    r = run(MINE['D'], seed, log, crew=crew, **schedule.RISK)
    more = rest(log, log.pop())
    return r['days'] + more, r['pay'] * (1 + more / r['days']), r['hours']  # and everybody is paid while they wait


def mark(P):
    """Changes when the work of the plan changes, so --check need not run all cases again."""
    D = work(P)
    h = hashlib.sha256()
    for x in (sorted((j, v) for j, v in D[0].items()), sorted(D[3]), [q['station'] for q in D[4]], sorted((k, str(v)) for k, v in D[3].items()), CAP, BENCHES, CREWS, INSIDE, CELL_WORK, hours()['runs'], json.dumps(schedule.BASE, sort_keys=True), str(schedule.RISK)):  # fmt: skip
        h.update(str(x).encode())
    return h.hexdigest()[:12]


def cases(P):
    """Days and pay with breakdowns, scrap, bad deliveries and failed tests, for each size of the crew."""
    n = int(hours()['runs'])
    todo = [(c, s) for c in CREWS for s in range(n)]
    with cf.ProcessPoolExecutor(6, initializer=begin, initargs=(tuple(P.extra),)) as ex:
        got = dict(zip(todo, ex.map(one, todo, chunksize=5)))
    out = []
    for c in CREWS:
        d = sorted(got[c, s][0] for s in range(n))
        people = C.Counter()
        for s in range(n):
            people.update(got[c, s][2])
        out.append(dict(crew=c, runs=n, median_days=round(d[n // 2], 1), p95_days=round(d[int(0.95 * n)], 1), worst_days=round(d[-1], 1), under_30=f'{sum(x < LIMIT for x in d) / n:.0%}', pay_USD=round(sum(got[c, s][1] for s in range(n)) / n), **{k + '_h': round(v / n) for k, v in people.items()}, mark=mark(P)))  # fmt: skip
    return out


def line(P, crew):
    """The plan without faults: what is done at each place, and when. Days since the start of the clock."""
    log = []
    r = run(work(P), 0, log, crew=crew, mtbf=0)
    people = log.pop()
    r = r | dict(days=r['days'] + rest(log, people), rest=rest(log, people))
    made = {}
    mill = C.Counter()
    for j, st, _, k, a, e in log:
        made[st] = max(made.get(st, 0), e)
        if k in ('MILL', 'CELL'):
            mill[k, j] += e - a
    out = []
    for m, what, a, e, until in sorted(people, key=lambda q: (q[2], q[0])):
        place = {'Local-frames': 'frame', 'Offline-controls': 'control'}.get(m, m)
        out.append(dict(day=int(a // 86400) + 1, place=place, task=what, start_day=round(a / 86400, 2), end_day=round(e / 86400, 2), person_until_day=round(until / 86400, 2), parts_ready_day=round(made[m] / 86400, 2) if m in made and what in ('assemble', 'erect') else ''))  # fmt: skip
    n = len({j for _, j in mill})
    mean = sum(v for (k, _), v in mill.items() if k == 'MILL') / max(1, len({j for k, j in mill if k == 'MILL'}))
    return r, out, dict(mill_min=mean / 60, milled=n)


def fit_minutes(P):
    """Mean time of the line to fit one part, from its own lists."""
    D = work(P)[3]
    h = sum((f(x['assembly_h']) + f(x.get('stage_h'))) * (P.stations() if m == 'N02' else 1) for m, x in D.items() if m != 'FRAME')  # fmt: skip
    n = sum(f(x['items']) * (P.stations() if m == 'N02' else 1) for m, x in D.items() if m != 'FRAME')
    return 60 * h / n


@functools.lru_cache(maxsize=None)
def motor_play(groups, there):
    """The motors of each group, made one group after the other by the motor cell: [(working days until the group is ready, comings of a person a day, minutes of one coming)].
    groups: ((kind, pieces), ...) for each group. Motors/src/people.py plays them by the rule of the control program, with the glue of the first rotors.
    The cell runs only while somebody is there, so many hours a day. In the shift in which people work inside the same guard it stands.
    """
    if str(H / 'Motors/src') not in sys.path:
        sys.path.append(str(H / 'Motors/src'))
    import people

    jobs, out = [], []
    for g in groups:
        jobs = jobs + people.in_order(dict(g))
        r = people.play(jobs, there=there, runs=there, first=True)
        out.append((r['days'], r['visits_a_day'], r['minutes']))
    return out


def lathe_hours(own, P):
    """(hours of the lathe cell, hours of people) for the units and screws of the places that work."""
    ways = {r['axis'] for r in own}
    m = p = 0.0
    for r in table('Lathe/data/work.csv'):
        ax = r['what'].split(' ')[0]
        if r['work'] in ('screw', 'ways') and ax not in ways:
            continue
        n = f(r['first_line'] if r['work'] == 'turned' else r['pieces'])
        m += f(r['cell_min']) * n / 60
        p += f(r['people_min']) * n / 60
    units = sum(r['kind'] == 'unit' for r in own)
    nuts = sum(r['kind'] == 'screw' for r in own)  # each loose screw gets a nut that somebody casts and fits
    each = next(f(r['value']) for r in table('Lathe/inputs/process.csv') if r['name'] == 'nut_people_min')
    return m, p + units * hours()['unit_h'] + nuts * each / 60, units


def cabinet_work(T):
    """Hours for each cabinet, counted from its own lists: devices, terminals, wires inside, cores that come in from outside, tests."""
    h, out = hours(), []
    for c, name in (('D1', 'drives, west'), ('D2', 'drives, east'), ('power', 'power and safety')):
        here = [r for r in T['layout'] if r['cabinet'] == c and r['state'] == 'in place']
        term = [r for r in here if r['kind'] in ('terminal', 'mains terminal')]
        W = [w for w in T['connections'] if w['cabinet'] == c]
        far = lambda d: str(d).startswith(('motor ', 'home switch', 'rail ', 'frame', 'machine')) or c != 'power' and str(d).startswith('power ')  # fmt: skip
        out_ = [w for w in W if far(w['from_device']) or far(w['to_device']) or w['mm2'] in ('Cat 6', 'cable')]
        n, k = len(W) - len(out_), len(out_)
        m = h['device_min'] * (len(here) - len(term)) + h['terminal_min'] * len(term) + h['wire_inside_min'] * n + h['cable_core_min'] * k  # fmt: skip
        out.append(dict(cabinet=c, what=name, devices=len(here) - len(term), terminals=len(term), wires_inside=n, cores_from_outside=k, hours=round(m / 60 + h['cabinet_test_h'], 1), who='electrician, or a trained person under one'))  # fmt: skip
    p = 'Electrical/Cells/layout.csv'
    if there(p):  # the cabinet of the four cells, as soon as its lists are there
        here = table(p)
        term = [r for r in here if 'terminal' in r['kind'] and 'fuse' not in r['kind']]
        W = table('Electrical/Cells/wires.csv')
        inside = [w for w in W if w['cable'] == 'cabinet']
        m = h['device_min'] * (len(here) - len(term)) + h['terminal_min'] * len(term) + h['wire_inside_min'] * len(inside) + h['cable_core_min'] * (len(W) - len(inside))  # fmt: skip
        out.append(dict(cabinet='cells', what='the four cells', devices=len(here) - len(term), terminals=len(term), wires_inside=len(inside), cores_from_outside=len(W) - len(inside), hours=round(m / 60 + h['cabinet_test_h'], 1), who='electrician, or a trained person under one'))  # fmt: skip
    return out


def cell_wires(c, axes):
    """Hours to wire one cell: from its list of wires, or an assumption for each axis until that is there."""
    h, p = hours(), f'{c}/electrical/wires.csv'
    if not there(p):
        return axes * h['wire_h'] + h['safety_h']
    return len(table(p)) * h['wire_inside_min'] / 60 + h['safety_h']


def cable_work(T):
    h = hours()
    step = [r for r in T['drives'] if '.' in r['drive']]
    pull = [r for r in T['cables']]
    return [
        dict(work='make motor cables', pieces=len(step), minutes_each=h['motor_cable_min'], hours=round(len(step) * h['motor_cable_min'] / 60, 1), who='assembler', finding='F166'),  # fmt: skip
        dict(work='pull all cables from the cabinets to the machines', pieces=len(pull), minutes_each=h['pull_cable_min'], hours=round(2 * len(pull) * h['pull_cable_min'] / 60, 1), who='two assemblers', finding='F167'),  # fmt: skip
    ]


class Days:
    """Working days of the weeks before the clock."""

    def __init__(s, day):
        h = hours()
        s.zero, s.h, s.w = day, h['hours_a_day'], int(h['days_a_week'])

    def add(s, day, n):
        """The day after n working days. n may be a part of a day."""
        d = day
        while d.weekday() >= s.w:
            d += dt.timedelta(1)
        k = math.ceil(n - 1e-9)
        while k > 1:
            d += dt.timedelta(1)
            if d.weekday() < s.w:
                k -= 1
        return d

    def next(s, d):
        d += dt.timedelta(1)
        while d.weekday() >= s.w:
            d += dt.timedelta(1)
        return d


def arrival(G, R, group):
    """The day when the last line of this group is here, and what comes last."""
    here = {(str(g['order_on']), g['supplier'], str(g['latest_order'])): g['arrives'] for g in G}
    L = [(here[str(r['order_on']), r['supplier'], str(r['latest_order'])], r['supplier']) for r in R if r['order_on'] and group(r)]  # fmt: skip
    return max(L) if L else (None, '')


def motor_hours(count):
    """Hours for so many motors of each kind: at the bench, and on mill and lathe for shafts, caps and brakes. From the steps in Motors/made."""
    W = {r['motor']: r for r in table('Motors/made/work.csv')}
    n = lambda *c: sum(q * f(W[k][x]) for k, q in count.items() if k in W for x in c) / 60
    return n('hand_min_assembly') + 0.1 * sum(q for k, q in count.items() if k not in W), n(
        'machine_min', 'hand_min_parts'
    )


def print_hours(count):
    """Hours of the printer, day and night, for the printed parts of so many motors, fans and filters. From Motors/made/work.csv."""
    W = {r['motor']: r for r in table('Motors/made/work.csv')}
    return sum(q * f(W[k]['printer_min']) for k, q in count.items() if k in W) / 60


def pallet_hours(h):
    """How many pallets and bars, and the hours for their grooves, threads and pockets on a used mill."""
    n = {
        r['item']: int(r['pieces'])
        for r in table('Mill/inputs/more.csv')
        if r['item'] in ('pallets', 'bars with clamps')
    }
    per = {'Pallet': n['pallets'], 'Front stop': n['pallets'], 'Bar': n['bars with clamps']}
    long_ = lambda r: 'x2.1x' in r['what']  # a groove from one end of the pallet to the other
    rows = table('Mill/pallet/build/patterns.csv')
    minutes = sum(per[r['part']] * (h['groove_min'] if long_(r) else h['thread_min']) for r in rows)
    return n, (minutes + sum(per.values()) * h['setting_min']) / 60


def before(P, B, T, G, R, info, held=()):
    """The weeks before the clock, task by task. Every task waits for its goods, for the tasks before it and for its people.

    held are the lines that somebody orders only after a trial has passed. They get their day here, when the days of the trials are known.
    """
    h = hours()
    D = buying.dates()
    n_ = lambda k: dt.timedelta(int(D[k]))
    fit = fit_minutes(P)
    mill = info['mill_min'] * h['heavy']
    tasks = []

    def put(key, what, who, people, hrs, after, goods=None, days=0, proof='', book=''):
        tasks.append(dict(key=key, what=what, who=who, people=people, hours=round(hrs, 1), after=after, goods=goods, days=days, proof=proof, file=book))  # fmt: skip

    shop = lambda r: r['group'] == 'workshop-buy'
    put('W1', 'Set up the used mills, saw and welder, make one test part on each', 'machinist', 2, 40, [], shop, proof='the test part measures as drawn', book='./order.csv')  # fmt: skip
    grams = sum(r['quantity'] for r in R if r['item'] == 'printed holders')
    put('Printed parts', f"Print {sum(info['printed'].values()):.0f} holders and covers and cut their threads", 'assembler', 1, len(info['printed']) * h['print_min'] / 60, [], lambda r: r['item'] == 'Printer for the holders', days=grams / h['print_g_h'] / 24 * 7 / h['days_a_week'], proof='five test pieces, ten sizes within 0.3 mm', book='./Papers/Printing.csv')  # fmt: skip
    # printed parts of our own motors, fans and exhaust filters. Good ones and those that go wrong, as in the order
    whole = C.Counter(B.motors) + C.Counter(B.cell_motors)
    vents = C.Counter(B.vents)
    more = 1 + next(f(r['value']) for r in table('Motors/inputs/process.csv') if r['name'] == 'scrap')
    print_h = print_hours(whole + vents) * more
    put('Printed motor parts', f"Print the plastic parts of {say(sum(whole.values()))} own motors, their fans and {say(sum(vents.values()))} exhaust filters of the cabinets: {print_h:.0f} hours of the printer, day and night", 'assembler', 1, sum(motor_hours(vents)), ['Printed parts'], lambda r: r['group'] == 'own motors' and r['item'].startswith(('ASA', 'PETG')), days=print_h / 24 * 7 / h['days_a_week'], proof='the first piece of each sheet measured as drawn', book='Motors/made/parts.csv')  # fmt: skip
    # Frame and guard. The mill cell is screwed to the frame, and the motor cell has an open front: only the closed guard keeps people away from it
    b = frame_hours(tuple(P.extra))
    g = lambda *k: sum(b.get(x, 0) for x in k)
    steel = lambda r: r['item'].startswith('frame: ')
    fence = lambda r: r['item'].startswith(('Closed guard', 'Door switches'))
    put('Frame saw', 'Saw and cut the pieces of frame and guard, break their edges', 'machinist', 2, g('SAWB', 'SAWP', 'SAW', 'REGRIP', 'GATE', 'FINISH'), ['W1'], steel, book='./Making/frame_cuts.csv')  # fmt: skip
    put('Frame weld', 'Weld frame and guard', 'welder', 2, g('WELD'), ['Frame saw'], proof='every seam looked at by the welder in charge, the diagonals of each bay measured', book='Frame/light_joints.csv')  # fmt: skip
    away = frame_out(P)
    m2 = sum(r['m2'] for r in buying.paint() if r['machine'] == 'Frame' and r['no'] not in away)
    put('Paint', f"Clean the welded steel of frame and guard and give it primer and one coat, {m2:.0f} m2 twice. The mill cuts its seats, holes and threads afterwards, so they stay bare and nobody has to cover a thread. Where nobody welds or grinds, with open doors and masks A2P3", 'welder', 2, 2 * m2 / h['paint_m2_h'], ['Frame weld'], lambda r: r['item'].startswith('Paint and oil'), days=h['paint_days'], proof='dry to the nail, no bare steel away from the places that the mill cuts', book='Frame/light_drawings.pdf')  # fmt: skip
    put('Frame mill', 'Mill, drill and measure the seats of the frame after welding', 'machinist', 2, g('MILL', 'BEAMFIT', 'INSPECT', 'POLYMER'), ['Paint'], proof='inspection list of the frame', book='Parts/inspection.csv')  # fmt: skip
    put('Frame up', 'Put up the frame, level it and anchor it', 'assembler', 2, g('erect', 'TRANSFER'), ['Frame mill'], proof='level and anchored, and a competent person has signed steps and railing (F182)', book='./Frame/frame_parts.csv')  # fmt: skip
    put('Guard', 'Close the guard round the frame: panels, three doors with their locks, the stop buttons, and the plywood cover before mouth G3, where the mill cell is still missing', 'assembler', 2, g('panels', 'close') + h['mouth_cover_h'], ['Frame up'], fence, proof='tests V3, V4 and V6 signed, cover G3 is on. From now on no cell runs while a door or a panel is open or somebody is inside', book='Frame/guard.csv')  # fmt: skip
    put('Building feed', 'Connect the cabinets power and cells to the building, main earth bar, tests E1 to E9 for both', 'electrician', 1, h['connect_h'], ['Cabinet power', 'Cabinet cells', 'Frame up'], proof='Electrician/tests.csv signed for these two cabinets, certificate of the building feed', book='Papers/Electrician/README.md')  # fmt: skip
    # The trials of the cells come next in the list, so they get their people first
    title = {r['id']: r['title'] for r in table('../planning/trials.csv')}
    pieces = first_order.trial_order(R)
    trials = [t for t in table('inputs/first_trials.csv') if t['when'] == 'before the cells']
    for t in trials:
        here = max(((r['arrives'], r['supplier']) for r in pieces if r['arrives'] and t['trial'] in r['trials'].split()), default=None)  # fmt: skip
        put(t['trial'], f"Trial: {title[t['trial']][0].lower()}{title[t['trial']][1:]}", 'assembler', 1, f(t['hand_hours']), t['after'].split(), here, days=f(t['days']), proof='passes_if in planning/trials.csv', book='./trial_order.csv')  # fmt: skip
    order = ('Motors', 'Mill', 'Lathe', 'Gauge')
    proofs = dict(Motors='a motor from the cell passes trial P15 again, laser safety signed (F107)', Mill='trials P17 and P18, hatch lock and stop circuit signed (F113)', Lathe='a unit and a screw from the cell pass trials P21 and P22 again, hatch in the safety circuit (F144)', Gauge='a ring and a plate pass trials P24 and P25 again in the cell, hatches in the safety circuit (F148)')  # fmt: skip
    prev = {'machinist': 'W1', 'cell': None}
    last_part = 'W1'
    of_cell = {c: C.Counter() for c in order}
    for r in table('Motors/inputs/replaces.csv'):
        if r['kind'][:-5].capitalize() in of_cell and r['kind'].endswith(' cell') and r['kind'] != 'motor cell':
            of_cell[r['kind'][:-5].capitalize()][r['made']] += int(f(r['pieces']))
    fans = (
        C.Counter()
    )  # two cabinets that the motor cell needs take fans that only this cell makes: their motors come before all others
    for r in table('Motors/inputs/replaces.csv'):
        fans[r['made']] += int(f(r['pieces'])) if r['kind'] == 'cells cabinet' else 0
    fans = +fans
    line = C.Counter(B.motors) - fans
    groups = {c: of_cell[c] for c in order[1:]} | dict(Line=line)
    played = dict(zip(groups, motor_play(tuple(tuple(sorted(n.items())) for n in groups.values()), h['motor_h'])))
    ends = {c: played[c][0] for c in groups}

    crew = math.ceil(
        h['motor_h'] / h['hours_a_day']
    )  # so many of the assemblers leave the day shift when the motor cell starts

    def late(c):
        """(what the people at the motor cell do, their hours, working days) for the motors of one cell or of the line."""
        was = [ends[k] for k in groups][: list(groups).index(c)]
        days = max(ends[c] - (was or [0.0])[-1], 1.0)
        _, comes, minutes = played[c]
        shift, bench = math.ceil(days) * h['motor_h'], motor_hours(groups[c])[0]
        cell_ = math.ceil(days) * comes * minutes / 60
        when = (
            'late shift' if h['motor_h'] <= h['hours_a_day'] else 'late shift and the night shift, one person in each'
        )
        what = f'. The {when}: the motor cell runs only while this person is there, and it stands while others work inside the guard. It asks about {say(round(comes))} times a day for about {say(round(minutes))} minutes and says before when. Of the {say(shift)} hours, {say(round(cell_))} are for the cell and {say(round(bench))} for the parts of the motors on the bench'
        return what, shift, days

    for c in order:
        L = table(f'{c}/data/parts.csv')
        turned = [n for r in table(f'{c}/build/cut_list.csv') if re.search('turning|bench lathe', r['first_line']) for n in r['parts'].split(' + ')]  # fmt: skip
        made = [r for r in L if r['make'] in ('mill', 'bar', 'sheet') and r['name'] not in turned]
        out_ = '' if not turned else f'. {len(turned)} turned parts on the bench lathe'
        hrs = len(made) * mill / 60
        first = c == 'Motors'
        if first:
            out_ += f'. Shafts and caps for the {say(sum(fans.values()))} motors of its first fans'
        put(c + ' parts', f'Make the parts of the cell {c}: {len(made)} pieces' + out_, 'machinist', 2, hrs * 2 / min(h['mills'], 3) + len(made) * 5 / 60 + len(turned) * h['turn_min'] / 60 + first * motor_hours(fans)[1], [last_part], lambda r, c=c: r['group'] == f'cell {c}' and r['how'] in ('list', 'made here') or c == 'Motors' and r['group'] == 'own motors' and r['item'].startswith(('EN AW-6082-T6 flat 40x10', '1.4305 round 6,')), book=f'{c}/data/parts.csv')  # fmt: skip
        last_part = c + ' parts'
        if c == 'Mill':
            cure = next(f(r['value']) for r in table('Mill/bed/inputs.csv') if r['name'] == 'load_days')
            put('Mill bed', f'Cast the bed of the mill cell upside down on the granite plate and leave it alone: no load for {say(cure)} days', 'assembler', 2, h['bed_h'], [last_part], lambda r: r['group'] == 'cell Mill' and re.search('mould for the bed|mineral casting', r['item']), days=cure + 1, proof='a feeler gauge of 0.02 mm does not go below a rail seat', book='Mill/bed/README.md Mill/bed/casting.pdf Mill/bed/inserts.csv')  # fmt: skip
            n, hours_ = pallet_hours(h)
            put('Pallets', f"Make the pallets of the mill cell: {n['pallets']} pallets and {n['bars with clamps']} bars", 'machinist', 1, hours_, [last_part], book='Mill/pallet/build/cut_list.csv Mill/pallet/build/patterns.csv')  # fmt: skip
            clips = sum(int(r['pieces']) for r in table('Mill/clip/inputs/make.csv') if r['part'] == 'Tool clip') - 1
            tried = [
                t for t in ('P34',) if any(r['trial'] == t for r in trials)
            ]  # the first clip is the one of its trial
            put('Clips', f'Make the other {clips} tool clips of the mill cell, when the first one has passed its trial', 'machinist', 1, clips * h['clip_h'] + h['clip_first_h'], [last_part, *tried], proof='every clip: arms and mouth measured as drawn', book='Mill/clip/build/cut_list.csv Mill/clip/build/drawings.pdf')  # fmt: skip
        ax = len(table(f'{c}/data/axes.csv'))
        # motors that the motor cell makes for this cell
        need = [last_part, 'Frame up'] + ([] if c == 'Motors' else [c + ' motors'])
        if c != 'Motors':
            what, shift, days = late(c)
            was = {'Mill': 'Motor parts', 'Lathe': 'Mill motors', 'Gauge': 'Lathe motors'}[c]
            put(c + ' motors', f'Motor cell makes {say(sum(of_cell[c].values()))} motors for the cell {c}{what}', LATE, crew, shift, ['First fans', was], lambda r: r['group'] == 'own motors', days=days, book='Motors/README.md')  # fmt: skip
        if c == 'Mill':
            put('Spindle', 'Put the own spindle together and run it in a closed steel box: 28,800 rpm for the rotor, then eight hours in steps', 'assembler', 1, h['spindle_h'], [last_part, 'Mill motors'], lambda r: r['group'] == 'cell Mill' and r['item'] == 'spindle shaft', days=2, proof='the first half of trial P20', book='../planning/trials.csv')  # fmt: skip
        if prev['cell']:
            need.append(prev['cell'])
        if c == 'Gauge':
            need.append('Lathe proof')
        if c == 'Mill':
            need += ['Clips', 'Mill bed']  # the cell cannot make its clips itself: no disc holds a tool before
        over = (
            '. First the main switch of the cells off and a padlock on it, then the cover of mouth G3 comes away. The guard is closed again when the back wall of the cell stands in the mouth'
            * (c == 'Mill')
        )
        put(c + ' build', f'Put the cell {c} together: {len(L)} parts, {ax} axes{over}', 'assembler', 2, len(L) * fit / 60 + ax * h['axis_h'], need, lambda r, c=c: r['group'] == f'cell {c}', book=f'{c}/data/parts.csv {c}/data/screws.csv {c}/data/held.csv')  # fmt: skip
        put(c + ' wiring', f'Wire the cell {c} and test its safety circuit', 'electrician', 1, cell_wires(c, ax), [c + ' build'] + ['Cabinet cells'] * there('Electrical/Cells/layout.csv'), lambda r, c=c: r['group'] == 'wiring of the cells' and r['who'] in (c + ' cell', 'all four cells'), book='./Electrical/cells.csv')  # fmt: skip
        put(c + ' proof', f'First moves of the cell {c}, then its trials', 'assembler', 1, h['run_in_h'], [c + ' wiring'] + ['Guard', 'Cabinet power', 'Building feed'] * (c == 'Motors') + ['Pallets', 'Spindle'] * (c == 'Mill'), proof=proofs[c], book='../planning/trials.csv')  # fmt: skip
        if c == 'Motors':
            # and a day in which the glue of their rotors sets on the bench
            put('First fans', f'Motor cell makes the {say(sum(fans.values()))} fans of the cells cabinet and of its own cabinet before all other motors. Until they run, the cell works one hour at a time at most and then cools down with its power off: in a room of 22 °C the cells cabinet would reach 39 °C, where the program stops, after about 70 minutes, by calculation. The program sees this cabinet only when the gauge cell is wired. Until then hang a thermometer in it and press "I looked" each day', 'assembler', 1, max(2, motor_hours(fans)[0]), [c + ' proof', 'Printed motor parts'], days=motor_play((tuple(sorted(fans.items())),), h['motor_h'])[0][0] + 1, proof='a thermometer in each of the two cabinets stays below 38 °C for a day', book='Motors/inputs/cabinet_air.csv')  # fmt: skip
        prev['cell'] = c + ' build'
    out_ = sum(int(f(r['first_line'])) for r in table('Lathe/data/work.csv') if r['work'] == 'outside')
    out_ += sum(int(r['pieces']) for r in table('FirstLine/Making/parts.csv') if r['part'] in cutlist.thin_ends())
    put('Turned parts', f'Turn the {out_} parts of the line that the lathe cell cannot make, on the bench lathe', 'machinist', 1, out_ * h['turn_min'] / 60, [last_part], lambda r: r['group'] == 'material', proof='every fit measured as drawn', book='Lathe/data/turned.csv')  # fmt: skip
    count = C.Counter(B.motors) + sum(of_cell.values(), C.Counter()) - fans
    # the mill cell and the lathe cell run only after the first motors are needed, so the workshop makes these parts
    put('Motor parts', f'Make shafts, caps and brake parts for {say(sum(count.values()))} own motors on a used mill and the bench lathe', 'machinist', 2, motor_hours(count)[1], [last_part], lambda r: r['group'] == 'own motors', proof='the first piece of each sheet measured as drawn', book='Motors/made/parts.csv')  # fmt: skip
    away, wire, hard = info['shops']
    n = away + wire + hard
    put('Shop parts', f'Saw, mill and drill the {n} parts that another shop finishes: {away} to anodise, {wire} for the wire, {hard} to harden. Their hours stand in the clock as well, as a reserve', 'machinist', 2, n * info['mill_min'] / 60 * 2 / min(h['mills'], 3) + n * 5 / 60, ['Motor parts', 'Turned parts'], lambda r: r['group'] == 'material', proof='measured as drawn before they leave, bores and threads closed for the anodiser', book='./Making/parts.csv ./Making/wire_shop.csv Parts/harden.csv')  # fmt: skip
    put('Shops', f"Anodising, wire cutting and hardening in other shops: {h['shops_days']:.0f} working days. Ask for the date when the quotes come in. Then measure every fit again", 'assembler', 1, n * 5 / 60, ['Shop parts'], days=h['shops_days'], proof='every fit inside its limits after the treatment: a coat of 10 micrometres adds 5 to each face', book='./Making/parts.csv ./Making/wire_shop.csv Parts/harden.csv')  # fmt: skip
    what, shift, days = late('Line')
    put('Line motors', f'Motor cell makes {say(sum(line.values()))} motors of the line{what}', LATE, crew, shift, ['First fans', 'Gauge motors', 'Motor parts'], lambda r: r['group'] == 'own motors', days=days, proof='trial P15 for each kind: at least 80 % of the torque of the bought motor', book='./Making/own_motors.csv')  # fmt: skip
    cell_h, by_hand, units = lathe_hours(B.own, P)
    put('Units', f'Lathe cell makes {units} linear units and {len(B.own) - units} ground screws', 'assembler', 1, by_hand, ['Lathe proof'], lambda r: r['group'] == 'own units', days=cell_h / 24 * h['cells_rest'], proof='trial P21 on the first unit', book='./Making/own_units.csv')  # fmt: skip
    boards = [r for r in R if r['group'] == 'own boards' and r['how'] == 'board']
    n = sum(r['quantity'] for r in boards)
    put('Boards', f'Test {say(n)} own boards and sensors, build the bench N22', 'electrician', 1, n * h['board_min'] / 60 + h['bench_n22_h'], [], lambda r: r['group'] in ('own boards', 'bench N22'), proof='findings F123 to F135. D4 has run 100 hours beside a bought drive', book='../electronics/README.md')  # fmt: skip
    for r in cable_work(T)[:1]:
        put('Motor cables', f"{r['work'][0].upper()}{r['work'][1:]}: {r['pieces']} pieces", 'assembler', 1, r['hours'], [], lambda q: q['item'].startswith('CS-') or 'plug' in q['item'], proof='every core rings through, 500 V against the shield', book='./Electrical/cables.csv')  # fmt: skip
    for r in sorted(cabinet_work(T), key=lambda r: r['cabinet'] != 'cells'):  # the cells need theirs first
        own = r['cabinet'] == 'cells'
        # the cabinet of the cells starts with the motor cell. The devices of the others go in when their trials have passed
        mine = lambda q, own=own: q['group'] == 'wiring of the cells' and q['who'] in ('Motors cell', 'all four cells') if own else q['group'] == 'control'  # fmt: skip
        later = ', those of a later cell go in when they are here' if own else ''
        put(f"Cabinet {r['cabinet']}", f"Build cabinet {r['cabinet']}: {r['devices']} devices{later}, {r['terminals']} terminals, {r['wires_inside']} wires inside", 'electrician', 1, r['hours'], [] if own else ['Boards'], lambda q, mine=mine: mine(q) and q['how'] != 'made here', proof='design/Papers/Electrician, signed by the electrician', book='Electrical/Cells/wires.csv Electrical/Cells/layout.csv' if own else './Electrical/connections.csv ./Electrical/layout.csv')  # fmt: skip
    r = cable_work(T)[1]
    put('Lay cables', f"Lay {r['pieces']} cables from the cabinets through the ducts of the frame to the places of the machines, a number at both ends. Each end waits in a bag at its place. By day, when the motor cell stands", 'assembler', 2, r['hours'], ['Motor cables', 'Guard', *(f"Cabinet {r['cabinet']}" for r in cabinet_work(T))], lambda q: q['group'] == 'control' and 'cable' in q['item'], proof='every cable lies in its duct, every core rings through, 500 V against the shield', book='./Electrical/cables.csv ./Electrical/leads.csv')  # fmt: skip
    put('Line feed', 'Connect the cabinets D1 and D2, the earth of every place and the rails. Tests E1 to E8, E11 and E12', 'electrician', 1, h['connect_line_h'], ['Lay cables', 'Building feed'], proof='Electrician/tests.csv signed, except E10', book='./Electrical/earth.csv ./Electrical/feeds.csv')  # fmt: skip
    put('Extraction', 'Set up both extractors, the pipe of the fumes to the outside, the hoods of the two benches, gates, branch pieces and hoses as far as the guard', 'assembler', 2, h['extraction_h'], ['Printed parts', 'Guard'], lambda r: r['item'].startswith('Extraction'), proof='225 m3/h at the open bench, test V10. Before that nobody solders or glues at the benches', book='Frame/extraction.pdf')  # fmt: skip
    # list scheduling: longest way first is not needed, the order of the list is the order of the work
    W = Days(None)
    free = {k: [buying.dates() and dt.date.fromisoformat(D['second_order'])] * int(h[k + 's']) for k in ('machinist', 'welder', 'assembler', 'electrician')}  # fmt: skip
    free[LATE] = []  # assemblers who leave the day shift with the first motors and come back after the last ones
    pool = lambda t: LATE if t['who'] == LATE and free[LATE] else t['who'].split(',')[0]
    done, out = {}, []
    hand = [free['assembler'][0]] * int(h['trial_people'])  # so many people make trials, however many wait
    kind = {t['trial'] for t in trials}
    left = list(tasks)
    while left:
        best = None
        for t in left:
            if any(a not in done for a in t['after']):
                continue
            if len(free[pool(t)]) < t['people']:
                continue  # the others are at the motor cell
            trial = t['key'] in kind
            if callable(t['goods']) and any(t['goods'](r) for r in held):
                continue  # its goods wait for a trial and are not ordered yet
            here, last = t['goods'] or (None, '') if trial else arrival(G, R, t['goods']) if t['goods'] else (None, '')
            start = here + n_('goods_in_days') if here else min(free[pool(t)])
            if trial:
                start = max(here + dt.timedelta(int(h['trial_goods_in_days'])), min(hand)) if here else min(hand)
            for a in t['after']:
                start = max(start, W.next(done[a]))
            P_ = sorted(free[pool(t)])[: t['people']]
            start = W.add(max([start] + P_), 0)
            key = (start, tasks.index(t))
            if best is None or key < best[0]:
                best = (key, t, start, here, last)
        if not best:
            raise SystemExit('inputs/first_trials.csv: ' + ', '.join(t['key'] for t in left) + ' wait for each other')
        _, t, start, here, last = best
        left.remove(t)
        run_ = max(t['hours'] / t['people'] / h['hours_a_day'], t['days'])
        end = W.add(start, run_)
        done[t['key']] = end
        busy = W.next(W.add(start, t['hours'] / t['people'] / h['hours_a_day']))
        who = pool(t)
        now, rest = [busy] * t['people'], sorted(free[who])[t['people'] :]
        free[who] = rest if t['who'] == LATE else now + rest
        if t['who'] == LATE:
            free['assembler' if t['key'] == 'Line motors' else LATE] += now
        if t['key'] in kind:
            hand.remove(min(hand))
            hand.append(busy)
            held = first_order.pass_on(G, held, {k: v for k, v in done.items() if k in kind})
        out.append(dict(task=t['key'], what=t['what'], who=f"{t['people']} x {t['who']}", hours=t['hours'], start=start, end=end, after=', '.join(t['after']), goods_here=here or '', last_goods_from=last, must_be_proven=t['proof'], file=t['file']))  # fmt: skip
    return out


def shop_parts(M):
    """Parts of the first line that leave the workshop half done: (to anodise, for the wire, to harden). M: the lists of first_make."""
    here = {r['part'] for r in M['parts']}
    return (
        sum(int(r['pieces']) for r in M['parts'] if r['anodised']),
        sum(int(r['pieces']) for r in M['wire_shop'] if r['made_by'] == 'shop with a wire'),
        sum(int(r['pieces']) for r in table('Parts/harden.csv') if r['part'] in here),
    )


def after(end):
    """The working days after the clock: signatures, first product, long run, handover. end is the last day of the clock."""
    W, done, out = Days(None), {}, []
    for r in table('inputs/first_after.csv'):
        start = W.next(max([done[a] for a in r['after'].split(', ') if a] or [end]))
        done[r['task']] = e = W.add(start, max(f(r['days']), f(r['hours']) / f(r['people']) / hours()['hours_a_day']))
        out.append(dict(task=r['task'], what=r['what'], who=r['who'], people=r['people'], hours=f(r['hours']), start=start, end=e, after=r['after'], must_be_proven=r['proof'], file=r['file'], basis=r['basis']))  # fmt: skip
    return out


def trials(R, G, pre, held):
    """Every trial of a cell: when it runs, and when the parts are ordered that wait for it."""
    T = {r['task']: r for r in pre}
    title = {r['id']: r['title'] for r in table('../planning/trials.csv')}
    pieces = first_order.trial_order(R)
    out = []
    for t in table('inputs/first_trials.csv'):
        mine = [r for r in pieces if t['trial'] in r['trials'].split()]
        rest = [r for r in held if t['trial'] in first_order.waits_for(r)]
        run = T.get(t['trial'], {})
        out.append(dict(trial=t['trial'], title=title[t['trial']], cell=t['cell'], when=t['when'], after=t['after'], lines_of_pieces=len(mine), pieces_USD=round(sum(r['about_USD'] for r in mine), 2), pieces_here=run.get('goods_here', ''), start=run.get('start', ''), end=run.get('end', ''), lines_that_wait=len(rest), waiting_USD=round(sum(f(r['line_USD']) for r in rest)), ordered_on=min((r['order_on'] for r in rest), default=''), why=t['why']))  # fmt: skip
    return out


def start_day(G, days, pre):
    """The Monday when the clock of the line starts: all goods are here, and motors, units, cables and cabinets are made."""
    D = buying.dates()
    goods = next(d['date'] for d in days if d['what'].startswith('Earliest start'))
    # buying.plan does not know what waits for a trial of the cells
    goods = max(
        goods, max(g['arrives'] for g in G if int(g['make_days']) <= 60) + dt.timedelta(int(D['goods_in_days']))
    )
    goods += dt.timedelta(-goods.weekday() % 7)
    ready = max(r['end'] for r in pre)
    d = max(goods, ready + dt.timedelta(1))
    d += dt.timedelta(-d.weekday() % 7)
    last = max(pre, key=lambda r: r['end'])
    return d, goods, ready, last['task']
