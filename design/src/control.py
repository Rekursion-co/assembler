"""Station control logic, written once as tables. This file (1) checks it by visiting every reachable state, with power loss, safety trips,
lost messages and stuck sensors at any moment, and (2) writes the same tables out as IEC 61131-3 code and per-machine move lists.
"""

import csv, json, math, trace, pathlib, re, sys, itertools, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
A = H.parents[1] / 'A75/Replication/Autonomy/Cell'
# --- one station: first true row wins. '*' is any state. ---
STEP = [
    (
        '*',
        'NOT SafetyOk',
        'SAFE_OFF',
        'Guard, stop button or process chain open. The drives brake, set their brakes and drop torque on their own.',
    ),
    ('SAFE_OFF', 'ResetEdge', 'STANDBY', 'A person resets. Nothing moves.'),
    ('STANDBY', 'DriveFault', 'FAULT', ''),
    (
        'STANDBY',
        'StartEdge AND NOT (PosOk AND HoldOk)',
        'NEED_PERSON',
        'Position or part record does not match the sensors.',
    ),
    ('STANDBY', 'StartEdge', 'ENERGISE', 'Torque on, brakes still set.'),
    ('ENERGISE', 'DriveFault OR Timeout', 'FAULT', ''),
    ('ENERGISE', 'TorqueReady', 'READY', 'Torque proven before the brakes open.'),
    ('READY', 'DriveFault OR StopReq', 'CLAMP', ''),
    ('READY', 'JobReq AND PosOk AND HoldOk', 'RUN', ''),
    ('RUN', 'DriveFault OR StopReq OR Timeout OR NOT HoldOk', 'STOPPING', 'Controlled stop. Grips keep holding.'),
    ('RUN', 'JobDone', 'READY', ''),
    ('STOPPING', 'Standstill OR DriveFault', 'CLAMP', ''),
    ('CLAMP', 'BrakeSet AND (DriveFault OR NOT HoldOk)', 'FAULT', 'Torque drops only after the brakes are proven set.'),
    ('CLAMP', 'BrakeSet', 'STANDBY', ''),
    ('FAULT', 'ResetEdge AND NOT DriveFault', 'STANDBY', ''),
    ('NEED_PERSON', 'ResetEdge AND PosOk AND HoldOk', 'STANDBY', 'A person has put the part or axis right.'),
]
STATES = ['SAFE_OFF', 'STANDBY', 'ENERGISE', 'READY', 'RUN', 'STOPPING', 'CLAMP', 'FAULT', 'NEED_PERSON']
OUT = {
    'Torque': {'ENERGISE', 'READY', 'RUN', 'STOPPING', 'CLAMP'},
    'BrakeOpen': {'READY', 'RUN', 'STOPPING'},
    'Motion': {'RUN'},
    'MayOpenGrip': {'RUN'},
}
INP = [
    'SafetyOk',
    'ResetEdge',
    'StartEdge',
    'StopReq',
    'JobReq',
    'JobDone',
    'Timeout',
    'DriveFault',
    'PosOk',
    'HoldOk',
    'TorqueReady',
    'Standstill',
    'BrakeSet',
]


def py(c):
    return compile(re.sub(r'\b(NOT|AND|OR)\b', lambda m: m[0].lower(), c), '', 'eval')


def nxt(s, v, T):
    return next((t for f, c, t, *_ in T if f in ('*', s) and eval(c, {}, v)), s)


def station(T=None, O=None):
    """Plant: torque, brake and load. Every input combination that the plant allows is tried in every state."""
    T = [(f, py(c), t) for f, c, t, *_ in (T or STEP)]
    O = O or OUT
    bad = C.Counter()
    start = ('SAFE_OFF', 0, 0, 0)
    seen = {start}
    todo = [start]
    edges = C.defaultdict(set)
    n = 0  # state, torque proven, brake open, armed since the last safety trip (0 no, 1 reset, 2 start)
    free = [
        'SafetyOk',
        'ResetEdge',
        'StartEdge',
        'StopReq',
        'JobReq',
        'JobDone',
        'Timeout',
        'DriveFault',
        'PosOk',
        'HoldOk',
        'Standstill',
    ]
    while todo:
        st = todo.pop()
        s, tq, bo, arm = st
        for bits in itertools.product((False, True), repeat=len(free)):
            v = dict(zip(free, bits))
            n += 1
            for tr, bs in ((bool(tq), not bo),):
                v['TorqueReady'], v['BrakeSet'] = tr, bs
                t = nxt(s, v, T)
                a = 0 if not v['SafetyOk'] else max(arm, 1) if v['ResetEdge'] else arm
                if s == 'STANDBY' and v['StartEdge'] and a:
                    a = 2
                if t in ('STANDBY', 'FAULT', 'NEED_PERSON') and a == 2:
                    a = 1
                torque, open_, move = (t in O[k] for k in ('Torque', 'BrakeOpen', 'Motion'))
                if not v['SafetyOk'] and (torque or move):
                    bad['torque asked for while the safety chain is open'] += 1
                if move and not v['HoldOk'] and s != 'RUN':
                    bad['motion started with the part record wrong'] += 1
                if torque and a != 2:
                    bad['torque without a reset and a start after a trip'] += 1
                if open_ and not tq and s != t:
                    bad['brake opened before torque was proven'] += 1
                if not torque and bo and v['SafetyOk'] and not v['DriveFault']:
                    bad['torque dropped with the brake open'] += 1
                if t in O['MayOpenGrip'] and not v['SafetyOk']:
                    bad['grip could open in a stop'] += 1
                q = (t, int(torque and s in O['Torque']), int(open_), a)
                edges[st].add(q)
                if q not in seen:
                    seen.add(q)
                    todo.append(q)
    back = C.defaultdict(set)
    [back[q].add(p) for p, v in edges.items() for q in v]
    ok = {q for q in seen if q[0] == 'RUN'}
    todo = list(ok)
    while todo:
        for p in back[todo.pop()]:
            if p not in ok:
                ok.add(p)
                todo.append(p)
    if seen - ok:
        bad['a state that can never run again'] += len(seen - ok)
    return len(seen), n, dict(bad), {q[0] for q in seen}


# --- handover of one part between two stations. Records survive power loss. Grips hold without power. ---
HAND = dict(
    G=[
        ('MINE', 'AtHandover', 'GIVING', None),
        ('GIVING', 'R_record=BOTH AND R_grip_closed', 'OPENING', None),
        ('OPENING', 'R_grip_closed', 'OPENING', 'open'),
        ('OPENING', 'G_grip_open', 'NONE', None),
    ],
    R=[
        ('NONE', 'G_record=GIVING', 'TAKING', None),
        ('TAKING', 'G_record=GIVING', 'TAKING', 'close'),
        ('TAKING', 'R_grip_closed', 'BOTH', None),
        ('BOTH', 'G_record=NONE AND G_grip_open', 'MINE', None),
    ],
)


def handover(rule=None):
    """All orders of steps, with power loss of either side, lost link and a slipped close sensor. Values: records, real grips, power, link, last seen partner."""
    rule = rule or {}
    s0 = ('MINE', 'NONE', 1, 0, 1, 1, 1)
    seen = {s0}
    todo = [s0]
    bad = C.Counter()
    edges = C.defaultdict(set)
    n = 0
    while todo:
        s = todo.pop()
        g, r, gg, rg, gp, rp, link = s
        out = set()
        out |= {(g, r, gg, rg, 1 - gp, rp, link), (g, r, gg, rg, gp, 1 - rp, link), (g, r, gg, rg, gp, rp, 1 - link)}
        see = link and gp and rp  # a partner record is only trusted while both are up and talking
        if gp:
            if g == 'MINE':
                out.add(('GIVING', r, gg, rg, gp, rp, link))
            if g == 'GIVING' and see and (r == 'BOTH' and rg or rule.get('trust record') and r in ('TAKING', 'BOTH')):
                out.add(('OPENING', r, gg, rg, gp, rp, link))
            if g == 'OPENING' and gg and (see and rg or rule.get('open blind')):
                out.add((g, r, 0, rg, gp, rp, link))
            if g == 'OPENING' and not gg:
                out.add(('NONE', r, gg, rg, gp, rp, link))
        if rp:
            if r == 'NONE' and see and g == 'GIVING':
                out.add((g, 'TAKING', gg, rg, gp, rp, link))
            if r == 'TAKING' and not rg and see and g == 'GIVING':
                out.add((g, r, gg, 1, gp, rp, link))
            if r == 'TAKING' and not rg and not rule.get('no abort') and see and g == 'MINE':
                out.add((g, 'NONE', gg, 0, gp, rp, link))
            if r == 'TAKING' and rg:
                out.add((g, 'BOTH', gg, rg, gp, rp, link))
            if r == 'BOTH' and see and g == 'NONE' and not gg:
                out.add((g, 'MINE', gg, rg, gp, rp, link))
        for q in out:
            n += 1
            if not (q[2] or q[3]):
                bad['part dropped'] += 1
            if q[0] == 'MINE' and q[1] == 'MINE':
                bad['two owners'] += 1
            if q[0] == 'NONE' and q[1] in ('NONE', 'TAKING'):
                bad['no owner'] += 1
            edges[s].add(q)
            if q not in seen:
                seen.add(q)
                todo.append(q)
    back = C.defaultdict(set)
    [back[q].add(p) for p, v in edges.items() for q in v]
    ok = {q for q in seen if q[1] == 'MINE'}
    todo = list(ok)
    while todo:
        for p in back[todo.pop()]:
            if p not in ok:
                ok.add(p)
                todo.append(p)
    if seen - ok:
        bad['handover that can never finish'] += len(seen - ok)
    return len(seen), n, dict(bad)


def st():
    e = lambda c: re.sub(r'\b(' + '|'.join(INP) + r')\b', r'\1', c)
    L = (
        [
            '(* Generated by control.py from the tables that were checked. Do not edit by hand. *)',
            'TYPE E_Station : (' + ', '.join(STATES) + '); END_TYPE',
            '',
            'FUNCTION_BLOCK FB_Station',
            'VAR_INPUT',
        ]
        + [f'    {i} : BOOL;' for i in INP]
        + ['END_VAR', 'VAR_OUTPUT']
        + [f'    {o} : BOOL;' for o in OUT]
        + ['END_VAR', 'VAR', '    State : E_Station := SAFE_OFF;', 'END_VAR', '']
    )
    for i, (f, c, t, why) in enumerate(STEP):
        L.append(
            f"{'IF' if not i else 'ELSIF'} {'' if f == '*' else f'State = {f} AND '}({e(c)}) THEN State := {t};"
            + (f' (* {why} *)' if why else '')
        )
    L += (
        ['END_IF', '']
        + [f"{o} := " + ' OR '.join(f'State = {s}' for s in STATES if s in v) + ';' for o, v in OUT.items()]
        + [
            'END_FUNCTION_BLOCK',
            '',
            '(* Handover of a part. Records are retained variables, written before the action they announce. *)',
        ]
    )
    for k, v in HAND.items():
        L += [
            f"(* {'Giver' if k == 'G' else 'Receiver'}: record {a}, when {c.replace(' AND ', ' and ')}: "
            + (f'{x} the grip' if x else f'write record {b}')
            + ' *)'
            for a, c, b, x in v
        ]
    return '\n'.join(L) + '\n'


CARRIED = {
    ('N01', 'jaw-1'): 'cart',
    ('N01', 'jaw1'): 'cart',
    ('N07', 'jaw1'): 'cart',
    ('H-Stock-saw', 'jaw'): 'tray',
    ('H-Mill-drill', 'jaw'): 'table',
    ('N16', 'pins'): 'lift',
    ('A-Lead-comb', 'jaw1'): 'head',
    ('E-Harness', 'jaw1'): 'head',
}  # clamps that ride on a table: command the clamp's own movement
# The part a drive is bolted to, where that is not the tool at the end. src/bolted.py compares all of them with the brackets.
CARRIAGE = {r['axis']: r for r in csv.DictReader(open(H / 'inputs/carriages.csv', encoding='utf-8'))}


def stands(x, pose):
    """Where an axis has to stand for one pose of the study."""
    c = CARRIAGE.get(x['axis'], {})
    e = pose.get(c.get('part') or x['group'])
    if x['dir'] == 'r':
        return float(e[4]) if e and len(e) > 4 else 0.0
    i = 'xyz'.index(x['dir'])
    b = pose.get(c.get('on') or CARRIED.get((x['machine'], x['group'])))
    if c.get('out'):  # an actuator that turns with its head: how far it is out, not in which direction
        at = lambda v: [float(z) for z in (list(v or []) + [0.0] * 3)[:3]]
        return float(c['out']) * math.dist(at(e), at(b))
    return (float(e[i]) if e else 0.0) - (float(b[i]) if b else 0.0)


def feeding():
    """What the belts, rolls and reels have to bring at each study step: machine -> list of (axis, function of the steps)."""
    out = C.defaultdict(list)
    place = lambda e: [float(v) for v in (list(e or []) + [0.0] * 3)[:3]]

    def group(match, factor, driven):
        g, c = match.split(':')
        c = 'xyz'.index(c)

        def f(old, new, event):
            """The way of the piece, unless a driven part carries it. Its first place is no way."""
            if not old:
                return 0.0
            d = [b - a for a, b in zip(place(old.get(g)), place(new.get(g)))]
            by = [[b - a for a, b in zip(place(old.get(q)), place(new.get(q)))] for q in driven]
            return 0.0 if any(abs(b[c] - d[c]) < 1e-6 for b in by) else d[c] * factor

        return f

    def turned(match, factor, driven):
        a = lambda p: float(p[match][4]) if len(p.get(match) or ()) > 4 else 0.0
        return lambda old, new, event: (a(new) - a(old)) * factor if old else 0.0

    def path(match, factor, driven):
        g, say = match.split('|')
        return lambda old, new, event: (
            math.dist(place(old.get(g))[:2], place(new.get(g))[:2]) * factor if old and re.search(say, event) else 0.0
        )

    def once(match, factor, driven):
        return lambda old, new, event: factor if re.search(match, event) else 0.0

    X = list(csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8')))
    for r in csv.DictReader(open(H / 'inputs/feeds.csv', encoding='utf-8')):
        driven = {x['group'] for x in X if x['machine'] == r['machine'] and x['type'] != 'passive' and x['group']}
        rule = dict(group=group, turn=turned, path=path, event=once)[r['rule']]
        out[r['machine']].append((r['axis'], rule(r['match'], float(r['factor']), driven)))
    return out


def spinning(rows, s, top):
    """The study turns saw and lathe a quarter turn in each step. A tool needs many turns for each mm of feed: steps in one direction become one long move in which
    spindle and feed run together, so the feed of each turn stays the same. The way through the air before the cut stays quick.
    """
    R, F = s['spindle'], s['feed_axis']
    by = C.OrderedDict()
    [by.setdefault(r['step'], {}).__setitem__(r['axis'], r) for r in rows]
    runs = []
    for k, q in by.items():
        if set(q) <= {R, F} and F in q and R in q:
            way = q[F]['target'] > q[F]['start']
            if runs and runs[-1]['way'] == way and runs[-1]['last'] == last:
                runs[-1].update(last=k, z=q[F]['target'])
            else:
                runs.append(dict(way=way, first=k, last=k, a=q[F]['start'], z=q[F]['target']))
        last = k
    a, b, feed = float(s['cut_from']), float(s['cut_to']), float(s['mm_per_turn'])
    out = [r for r in rows if not any(g['first'] <= r['step'] <= g['last'] for g in runs)]
    row = lambda k, axis, p, v, sec: dict(
        sequence=rows[0]['sequence'], step=k, axis=axis, start=round(p, 3), target=round(v, 3), seconds=round(sec, 3)
    )
    angle = 0.0
    turns = {}
    for g in runs:
        into = g['way'] == (b > a)
        air = into and min(g['a'], g['z']) <= a <= max(g['a'], g['z']) and a != g['a']
        assert not air or g['first'] < g['last'], ('no step free for the way through the air', s['machine'])
        if air:
            d = abs(a - g['a'])
            out.append(row(g['first'], F, g['a'], a, max(math.sqrt(5.7735 * d / 500), 1.875 * d / top[F])))
        p = a if air else g['a']
        n = math.ceil(abs(g['z'] - p) / feed / (1 if into else 4))  # out of the cut four times as fast
        sec = 1.875 * 60 * n / float(s['rpm'])  # the smooth move is 1.875 times as fast in its middle as on average
        out.append(row(g['last'], F, p, g['z'], sec))
        turns[g['last']] = n * 360.0, sec
    for k, q in by.items():  # the spindle turns on through all steps, also through those without a feed
        if k in turns:
            d, sec = turns[k]
        elif R in q and not any(g['first'] <= k <= g['last'] for g in runs):
            d, sec = q[R]['target'] - q[R]['start'], q[R]['seconds']
            out = [r for r in out if not (r['step'] == k and r['axis'] == R)]
        else:
            continue
        out.append(row(k, R, angle, angle + d, sec))
        angle += d
    return sorted(out, key=lambda r: r['step'])


def recorded(note=None):
    """The rows of every list as the study recorded them: machine -> list -> (rows, poses, events), and the law of time of an axis.
    note collects what the report of moves() needs."""
    X = C.defaultdict(list)
    t0 = t1 = 0.0
    out = []
    lists = {}
    from safety import top

    TOP, SOFT, SLOW = top(), gentle(), slow()
    FEED = feeding()
    SPIN = {s['machine']: s for s in csv.DictReader(open(H / 'inputs/spindles.csv', encoding='utf-8'))}
    for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8')):
        if x['type'] not in ('passive',) and x['dir'] in ('x', 'y', 'z', 'r'):
            X[x['machine']].append(x)
    for m, xs in X.items():
        rows = []
        run = trace.run(m)['traces']
        lim = {x['axis']: [0.0, 0.0] for x in xs}
        for name, tr in run.items():
            pos = {x['axis']: 0.0 for x in xs}
            n = 0
            first = len(rows)
            old = {}
            for s in tr:
                if 'move' not in s:
                    continue
                n += 1
                fed = [(a, f(old, s['move'], s.get('event', ''))) for a, f in FEED.get(m, ())]
                old = s['move']
                go = {}
                for x in xs:
                    v = stands(x, s['move'])
                    if abs(v - pos[x['axis']]) > 1e-6:
                        go[x['axis']] = (pos[x['axis']], v)
                        pos[x['axis']] = v
                    lim[x['axis']] = [min(lim[x['axis']][0], v), max(lim[x['axis']][1], v)]
                for a, (p, v) in go.items():
                    d = abs(v - p)
                    t = (
                        math.sqrt(5.7735 * d / 500)
                        if '/R' not in a
                        else max(0.4, math.sqrt(5.7735 * math.radians(d) / SOFT.get(a, 20)))
                    )
                    q = TOP.get(a)
                    t0 += t
                    t = max(t, 1.875 * d / q) if q else t
                    t = max(t, steady(SLOW, a, d))
                    t1 += t
                    rows.append(
                        dict(sequence=name, step=n, axis=a, start=round(p, 3), target=round(v, 3), seconds=round(t, 3))
                    )
                for a, v in fed:  # a feed always starts at zero: runtime.py sets it back when it has arrived
                    if abs(v) > 1e-6:
                        t = max(math.sqrt(5.7735 * abs(v) / 500), 1.875 * abs(v) / TOP[a])
                        rows.append(
                            dict(sequence=name, step=n, axis=a, start=0.0, target=round(v, 3), seconds=round(t, 3))
                        )
            if m in SPIN and any(r['axis'] == SPIN[m]['spindle'] for r in rows[first:]):
                rows[first:] = spinning(rows[first:], SPIN[m], TOP)
            seen = [s for s in tr if 'move' in s]
            lists.setdefault(m, {})[name] = (
                rows[first:],
                [{}, *(s['move'] for s in seen)],
                [s.get('event', '') for s in seen],
            )
        st_ = {x['axis']: float(x['stroke']) for x in xs}
        out += [
            (m, a, l, st_[a])
            for a, l in lim.items()
            if l[1] - l[0] > st_[a] + 0.11 and a != SPIN.get(m, {}).get('spindle')
        ]
    if note is not None:
        note.update(out=out, t0=t0, t1=t1, machines=len(X))
    return lists, Speed(TOP, SOFT, SLOW)


def gentle():
    """Turning masses that are heavy for their small motor: axis -> rad/s2. drives.py has chosen the motor for this start and no quicker one."""
    from drives import GENTLE

    X = csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8'))
    return {x['axis']: GENTLE[x['machine'], x['group']] for x in X if (x['machine'], x['group']) in GENTLE}


def slow():
    """Shutters and grippers: their drive turns at one speed, so the way takes as long as it takes. inputs/drive_times.csv: axis -> (mm/s, s until it turns)."""
    return {r['axis']: (float(r['mm_s']), float(r['start_s'])) for r in csv.DictReader(open(H / 'inputs/drive_times.csv', encoding='utf-8'))}  # fmt: skip


def steady(slow, a, d):
    return d / slow[a][0] + slow[a][1] if a in slow and d else 0.0


class Speed:
    """Seconds an axis needs for a way."""

    def __init__(s, top, soft={}, slow={}):
        s.top, s.soft, s.slow = top, soft, slow

    def __call__(s, a, d):
        soft = s.soft.get(a, 20)
        t = math.sqrt(5.7735 * d / 500) if '/R' not in a else max(0.4, math.sqrt(5.7735 * math.radians(d) / soft))
        return round(max(t, 1.875 * d / s.top[a] if s.top.get(a) else 0.0, steady(s.slow, a, d)), 3)


def moves():
    """Targets and time for every recorded move, by axis, with soft limits taken from the axis table. After a job the machine goes home without undoing its work: returns.py."""
    import returns

    note = {}
    lists, speed = recorded(note)
    ways = returns.every(lists, speed)
    tot = back = 0
    left = []
    for m, L in lists.items():
        rows = []
        for name, (fwd, _, _) in L.items():
            _, way, _ = ways[m].get(name, ('', [], []))
            rows += fwd + way
            tot += len(fwd)
            back += len(way)
            pos = C.Counter()
            for r in fwd + way:
                if r['axis'].split('/')[1][0] == 'F':
                    continue
                if abs(pos[r['axis']] - r['start']) > 0.002:
                    left.append((m, name, r['axis'], 'jumps'))
                pos[r['axis']] = r['target']
            for a, v in pos.items():
                turn = returns.TURNING.get(a)
                if turn != 'free' and abs(math.remainder(v, 360) if turn else v) > 0.002:
                    left.append((m, name, a, v))
        if rows:
            D = H / 'Machines' / m
            D.mkdir(parents=True, exist_ok=True)
            with open(D / 'moves.csv', 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, rows[0], lineterminator='\n')
                w.writeheader()
                w.writerows(rows)
    t0, t1 = note['t0'], note['t1']
    print(f'moves together {t1 / 3600:.2f} h, {t1 / t0 - 1:+.1%} because of the top speed of the motors')
    print('ways back', dict(C.Counter(k for L in ways.values() for k, _, _ in L.values())))
    return tot, note['machines'], note['out'], back, left


if __name__ == '__main__':
    n, k, bad, vis = station()
    print(f'station: {n} states, {k} transitions, faults {bad}, never reached {set(STATES) - vis}')
    a, b, c = handover()
    print(f'handover: {a} states, {b} transitions, faults {c}')
    ok = not bad and not c
    seed = {
        'torque kept in a trip': station([r for r in STEP if r[0] != '*'])[2],
        'start without reset': station([('SAFE_OFF', 'SafetyOk', 'STANDBY')] + STEP[2:3] + STEP[:1] + STEP[2:])[2],
        'brake opened early': station(None, dict(OUT, BrakeOpen=OUT['BrakeOpen'] | {'ENERGISE'}))[2],
        'brake set late': station(
            [
                r if r[0] != 'CLAMP' else ('CLAMP', 'NOT BrakeSet OR BrakeSet', 'STANDBY')
                for r in STEP
                if r[0] != 'STOPPING'
            ]
            + [('STOPPING', 'Standstill', 'STANDBY')]
        )[2],
        'giver opens on the record alone': handover({'trust record': 1, 'open blind': 1})[2],
    }
    print('seeded faults caught', {k: bool(v) for k, v in seed.items()})
    (H / 'Electrical').mkdir(exist_ok=True)
    (H / 'Electrical/FB_Station.st').write_text(st(), encoding='utf-8')
    mv = moves()
    print(
        'recorded moves',
        mv[0],
        'machines',
        mv[1],
        'outside the axis stroke',
        mv[2],
        '| moves back',
        mv[3],
        'not back at the start',
        mv[4],
    )
    sys.exit(0 if ok and all(seed.values()) and not mv[2] and not mv[4] else 1)
