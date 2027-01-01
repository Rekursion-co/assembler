"""Writes cells/<Cell>.json for the four cells Motors, Mill, Lathe and Gauge, the axis cell and its lift: axes with their drives, signals with their channels, the played moves and the work.

python build_cells.py            writes the files
python build_cells.py --check    says whether a saved file is old
python build_cells.py --ways     tries the ways home of links.csv with a box round every part, and the cables that move at every place of the turned parts, two minutes
python build_cells.py --test     plants faults in the tables, each has to be noticed

Sources: design/<Cell>/data/axes.csv, moves.csv, loops.csv (cables that move with an axis and how far they reach), work.csv, turned.csv and turned.json or pallets.csv, inputs/process.csv, electrical/devices.csv and channels.csv.
Tables for people, in cells/: axes.csv (which program unit moves an axis), signals.csv (what a signal has to show and what to say when it does not),
steps.csv (what is switched and proved at which played step), links.csv (the way home after a list), left.csv (channels that no step uses, with the reason).
"""

import copy, csv, functools, hashlib, importlib.util, io, json, math, pathlib, re, sys, tempfile, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import cells, disc, jobs, lie, longbed, loops as cable, probing, pull, torque, trays as tray, turn

D = H.parent
CELLS = cells.CELLS
STEPMOTOR, SPINDLE = 4000, 8192  # counts of one turn: step motor with 1000 lines, motor on an ODrive
EDGE = 1.5  # mm or degrees from home, on the side to which the axis travels: there the home switch changes
TRAY = dict(
    kind='turn', per_turn='360', low='-1e9', high='1e9', home='0', speed='7200', accel='20000'
)  # the motor of an axis in a tray, 1200 turns a minute at most
OWN = {
    ('coat', 'cures'): 'coat',
    ('cool', 'stator cools'): 'cool',
    ('grind', 'stator stands true'): 'grind',
    ('grind', 'rotor leaves the grinding table'): 'join',
    ('join', 'rotor stands in the stator'): 'join',
    ('join', 'motor goes to the test nest'): 'test',
}  # rows without an axis that belong to a unit of their own


def rd(p):
    """A table. A sentence with a comma and without quotes would push the next column into the wrong place, and nobody would see it before the page of the machine says half a sentence."""
    with open(p, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, 2):
        if None in r or None in r.values():
            raise ValueError(
                f'{pathlib.Path(p).name}, line {i}: {"more" if None in r else "fewer"} columns than in the first line'
            )
    return rows


z = lambda v: round(v, 4) + 0.0


class Tables:
    """Everything one cell is made from. The test changes these tables in memory."""

    def __init__(s, cell):
        s.cell, s.said = cell, []
        p = D / cell
        s.axes = rd(p / 'data/axes.csv')
        s.more_rows = {}  # what the control program has to know of one row alone
        s.stamps = {}
        s.guessed = []  # trays whose minutes nobody has simulated
        s.moves = trays(s) if cell == 'Axis' else rd(p / 'data/moves.csv')
        number = lambda c: {r['name']: float(r['value']) for r in rd(D / c / 'inputs/process.csv')}
        s.values = number(cell)
        if cell == 'LongMill':  # spindle, cutters and corners are those of the mill cell, and its own lines come first
            s.values = number('Mill') | s.values
            longbed.words(s.moves)
        s.devices = rd(p / 'electrical/devices.csv')
        s.channels = cells.channels(cell)
        s.coming, s.listed = cells.coming(cell), rd(p / 'electrical/channels.csv')
        s.wires = rd(p / 'electrical/wires.csv')
        own = lambda f: [r for r in rd(H / 'cells' / f) if r['cell'] in (cell, '*')]
        s.how, s.signals, s.steps, s.links, s.left = map(own, ('axes.csv', 'signals.csv', 'steps.csv', 'links.csv', 'left.csv'))  # fmt: skip
        f = p / 'data/turned.json'  # parts from the bar: their moves are made when they are needed, see turn.py
        s.turned = json.loads(f.read_text(encoding='utf-8')) if f.exists() else None
        s.loops = cable.rows(cell)
        s.top = set()  # top: how far the hot plate goes down plus how high the stack is, for each motor
        s.planned = {}

    def bed(s, name):
        """A table of the loads of the long mill. It is read when it is needed."""
        if name not in s.planned:
            s.planned[name] = rd(D / f'LongMill/data/{name}.csv')
        return s.planned[name]

    def wrong(s, t):
        s.said.append(f'{s.cell}: {t}')


def trays(t, L=None):
    """The lists of the axis cell, one for each kind of tray, made from the model of the axes. Only those that were played with a full tray beside them."""
    out, L = [], L or _trays()
    at = lambda r: tuple(float(q[2:]) for q in r['to'].split(';') if q[:2] in ('X=', 'Y='))  # noqa: E731
    rack = {at(r) for *_, rows, _ in L for r in rows if r['what'] in fixed()[1:]}
    for name, played, signed, rows, more in L:
        for r in rows:
            if r['what'] not in fixed() and at(r) in rack:
                t.wrong(
                    f"{name}: '{r['what']}' goes to the rack of bits, and AT_RACK in design/Axis/src/program.py does not name it. In the second place the table would move away with the bit in its latch"
                )
        if not played:
            t.wrong(f'{name} was not played as it is now: run design/Axis/src/lists.py --play')
        elif not signed:
            t.wrong(f'{name} was changed after it was played: run design/Axis/src/lists.py')
        out += [dict(r) for r in rows]
        t.more_rows[name] = copy.deepcopy(more)  # the test changes it
        t.stamps[name] = stamp(rows, more)
    return out


def stamp(rows, more):
    """Of what the control program gets from a list: its moves, and what it has to know of them. The minutes of a tray stay true while this stays, also when a body on the tray gets another shape."""
    q = [[r[k] for k in ('station', 'what', 'to', 'act', 'piece', 'by')] for r in rows], sorted(more.items())
    return hashlib.sha256(json.dumps(q, sort_keys=True).encode()).hexdigest()[:12]


def screws(t):
    """Each screw of a tray needs its torque, its turns and its thread, and the driver goes only to a hole that a picture has shown before."""
    for name, rows in t.more_rows.items():
        seen = set()
        for k in sorted(rows):
            q = rows[k]
            less = [n for n in ('nm', 'turns', 'pitch') if 'nr' in q and not q.get(n)]
            if less or 'nm' in q and q['nm'] not in t.values:
                t.wrong(
                    f"{name} step {k}: screw {q['nr']} does not say its {' and '.join(less) or 'torque in process.csv'}"
                )
            seen |= {h[0] for h in q.get('see', ())}
            if q.get('hole', 0) and q['hole'] not in seen:
                t.wrong(f"{name} step {k}: the driver goes to hole {q['hole']}, which no picture has shown before")


def rooms(t):
    """The run-in of the control program goes no further than the way that the list keeps free on its tray."""
    for r in t.moves:
        if t.cell == 'Axis' and r['what'].startswith('probe before the ') and r['motor'] in t.more_rows:
            run = t.more_rows[r['motor']].get(int(r['step']), {}).get('run')
            if not run:
                t.wrong(f"{r['motor']}: its list does not say how far its axis may go when it runs in")
            elif why := tray.no_room(run):
                t.wrong(f"{r['motor']}: {why}")


def fixed():
    """The moves of the axis cell that go to a place on its table and not on a tray, so they stay where they are when a tray lies in the second place."""
    return ['home', *own('Axis', 'lists').pr.AT_RACK]


def run_in(L, p):
    """What the list says about the axis that runs in on this tray. stroke and at: mm from its home mark to its far end and to the ball. room: between these places nothing stands in its way.
    rest: so far from the bearing block a person sets the rest under the end of the screw, 0 when there is none."""
    low = lambda piece: min(
        a[1] for r in p.sizes if r['piece'] == piece for a, _ in L.solids(r['bodies'])
    )  # noqa: E731
    out = []
    for piece, stroke, at, on, end in p.ways:
        rest = low('rest of the screw') - end if any(r['piece'] == 'rest of the screw' for r in p.sizes) else 0.0
        out.append(dict(stroke=round(stroke, 2), at=round(at, 2), room=[round(at + end - low(piece), 2), round(at + on, 2)], rest=round(rest, 1)))  # fmt: skip
    return out


@functools.lru_cache(None)
def _trays():
    L = own('Axis', 'lists')
    out = []
    for r in rd(D / 'Axis/data/trays.csv'):
        if r['template'] == 'card':  # only the bench test uses it
            continue
        p = L.fetch(int(r['name'][-1])) if r['template'] == 'tray' else L.make(r['name'], r['template'], json.loads(r['values']))  # fmt: skip
        more = {} if r['template'] == 'tray' else L.orders(p)
        for run in run_in(L, p) if more else ():
            for q in p.rows:
                if q['what'].startswith(('probe before the ', 'touches the nut', 'touches the carriage')):
                    more.setdefault(q['step'], {})['run'] = run
        out.append((r['name'], r['places'] == '1 and 2', L.sign(p) == r['sign'], p.rows, more))
    return out


def to(text):
    return {k: float(v) for k, v in (q.split('=') for q in text.split(';') if q)}


# --- drives and channels ---
LITTLE = {r['actuator']: r for r in rd(D / 'Motors/inputs/small_limits.csv')}  # what our own small actuators can do


def drive_of(cell, d):
    """'U2.2 D4' becomes the name of a drive on the bus. A small actuator hangs on two analog channels."""
    a = d['driven_by'].split()
    if re.fullmatch(r'U\d+\.\d', a[0]):
        return f'{cell}-{a[0]}', 'servo'
    if re.fullmatch(r'U\d+', a[0]):
        return f'{cell}-{a[0]}', 'servo'
    return f"{cell}/{d['name']}", 'small'


def names(t):
    """Name of each channel: the device, and one word of the signal where a device has more than one. A place that goes out and comes back: what comes back has the short name, in
    whatever order the modules stand."""
    n = C.Counter(r['device'] for r in t.channels)
    name = lambda r: r['device'] if n[r['device']] == 1 else f"{r['device']} {re.split(r'[ ,]', r['signal'])[0]}"
    back = {name(r) for r in t.channels if r['direction'] == 'in'}
    out = {}
    for r in t.channels:
        k = name(r)
        if k in out or r['direction'] == 'out' and k in back:
            k += ' ' + r['direction']
        out[k] = r
    return out


def axes(t):
    """Unit -> axis -> configuration, in the order in which the axes look for their home switches."""
    A = {r['axis']: r for r in t.axes} | {r['axis']: TRAY | dict(axis=r['axis']) for r in t.how if r['how'] == 'tray'}
    how = {r['axis']: r for r in t.how}
    reach = {}  # axis -> how far all its cables go
    for r in t.loops:
        n, a, b = r['axis'], float(r['low']), float(r['high'])
        if n not in A:
            t.wrong(f"{r['loop']} of loops.csv hangs on an axis {n} that the cell does not have")
        lo, hi = reach.get(n, (-9e9, 9e9))
        reach[n] = max(lo, a), min(hi, b)
    for n in A.keys() - how.keys():
        t.wrong(f'cells/axes.csv does not say who moves {n}')
    for n in how.keys() - A.keys():
        t.wrong(f'axis {n} of cells/axes.csv is not in the cell')
    units = C.defaultdict(dict)
    for r in t.how:
        a = A.get(r['axis'])
        if a is None or r['how'] not in ('drive', 'tray'):
            continue
        motors = [d for d in t.devices if (d['axis'] == r['axis'] or r['how'] == 'tray' and d['name'] == r['axis']) and d['kind'] == 'motor']  # fmt: skip
        if not motors:
            t.wrong(f"no motor in devices.csv for the axis {r['axis']}")
            continue
        D_ = [drive_of(t.cell, d) for d in motors]
        kind = D_[0][1]
        home = float(a['home'])
        lo, hi = float(a['low']) - home, float(a['high']) - home
        c = dict(drives=[q[0] for q in D_], kind=kind, unit='mm' if a['kind'] == 'slide' else 'degree', home=home)
        counts = 100.0 * float(a['per_turn']) if kind == 'small' else SPINDLE if motors[0]['driven_by'].startswith('U3 ODrive') else STEPMOTOR  # fmt: skip
        c['per_mm'] = round(counts / float(a['per_turn']), 5)
        c['limits'] = [z(lo - 0.02), z(hi + 0.02)]
        if r['axis'] in reach:  # no hand and no list may pull at a cable
            a_, b_ = (v - home for v in reach[r['axis']])
            c['limits'] = [max(c['limits'][0], z(a_)), min(c['limits'][1], z(b_))]
        c['v'], c['a'] = float(a['speed']), float(a['accel'])
        c['creep'] = float(r['creep'])
        if r['apart']:  # two motors: the encoders may differ by so much
            c['apart'] = float(r['apart'])
            if len(D_) < 2:
                t.wrong(f"axis {r['axis']} has one motor, so apart means nothing")
        if r['follow']:  # it may lag less than the other axes
            c['follow'] = float(r['follow'])
        if kind == 'small':
            # the whole stroke of its rod, in mm of the axis: this is what 4 to 20 mA stand for. Those of the axis cell wait for their drawing, src/motorfit.py
            can = LITTLE.get(a['motor']) if t.cell != 'Axis' else None
            all_ = float(can['stroke_mm']) * float(a['per_turn']) / float(can['lead_mm']) if can else hi - lo
            if hi - lo > all_ + 0.001:
                t.wrong(f"axis {r['axis']} goes {hi - lo:g} mm, and its small actuator reaches {all_:g}")
            c.update(stroke=z(max(all_, hi - lo)), speed=c['v'], inpos=0.35)
        switch = any(d['axis'] == r['axis'] and d['kind'] == 'home switch' for d in t.devices)
        if r['round'] == 'yes':
            c['round'] = True
            c['turns'] = 'whole'  # after a job it forgets its whole turns
            if r['how'] == 'tray':  # its home mark is in the axis, and only the order of the run-in looks for it
                c.update(loose=True, turns='free', limits=[-1e9, 1e9], mark=EDGE)
            elif not switch:
                c.update(turns='free', limits=[-1e9, 1e9])
            elif any(q['do'] == 'turns' and q['name'] == r['axis'] for q in t.steps):
                c['limits'] = [-1e9, 1e9]  # it goes on turning during the work, much further than it was played
        elif r['round'] == 'feed':
            c.update(feed=True, limits=[-1e9, 1e9])
        if r['axis'] in reach and c['limits'][1] > 1e6:
            t.wrong(f"axis {r['axis']} may turn without an end, but a cable is tied to it")
        if switch:
            e = (
                EDGE if hi >= (15.0 if c['unit'] == 'degree' else 2.5) or hi >= -lo else -EDGE
            )  # the side with room for the swing over the switch, ethercat.swing
            c['edge'] = e if max(hi, -lo) >= 3.5 else math.copysign(1.0, e)
        elif kind == 'servo' and r['round'] == 'no' and r['how'] == 'drive':
            t.wrong(f"axis {r['axis']} has no home switch and is not free to turn")
        units[r['unit']][f"{r['unit']}/{r['axis']}"] = c
    return dict(units)


def span(c):
    """What the module shows for this channel. Words of channels.csv. Only 4 to 20 mA shows a broken wire. Where the list names no range, 4 to 20 mA is assumed."""
    s = c['signal']
    if '0.5 to 4.5 V' in s:
        return 'button'  # in: a force button. Outside of these volts its wire is broken
    if '0 to 3.3 V' in s:
        return 'place'  # in: our own actuator says where its rod stands. A broken wire shows 0
    if re.search(r'\b0 to \d+ V\b', s):
        return 'volt'  # in: halved by two resistors, the module reads 0 to 5 V. out: a resistor makes the volts from 0 to 20 mA
    return 'mA' if s.endswith(' mA') and '4 to 20' not in s else '4-20'


def signals(t):
    """Signal -> what it is, where it hangs, what it has to show."""
    ch = names(t)
    dev = {d['name']: d for d in t.devices}
    axis = {d['name'] for d in t.devices if d['axis']}
    out = {}
    for r in t.signals:
        n = r['signal']
        q = dict(kind=r['kind'])
        if r['kind'] in ('current', 'lag'):
            d = dev.get(n.rsplit(' ', 1)[0]) or next((x for x in t.devices if x['axis'] == n.rsplit(' ', 1)[0]), None)
            if d is None or d['kind'] not in ('motor',):
                t.wrong(f'signal {n}: no such motor in devices.csv')
                continue
            q['at'] = ['drive', drive_of(t.cell, d)[0]]
        elif n in ch:
            c = ch[n]
            q['at'] = [t.cell, c['module'], int(c['channel'])]
            fits = dict(
                di='di',
                turns='di',
                do='do rl',
                dial='ao',
                ai='ai br',
                ib='own enc',
                spindle='can',
                heat='tc',
                scale='ttl',
                camera='usb',
            )
            if c['kind'] not in fits[r['kind']].split() and not (r['kind'] == 'di' and c['kind'] == 'di'):
                t.wrong(f"signal {n} is {r['kind']} in cells/signals.csv and {c['kind']} in channels.csv")
        elif r['kind'] == 'spindle' and n in dev:
            q['at'] = ['drive', drive_of(t.cell, dev[n])[0]]
        else:
            if r['cell'] != '*':
                t.wrong(f'signal {n} of cells/signals.csv is in no channel of the cell')
            continue
        for k in ('full', 'low', 'high', 'rests', 'most_s'):
            if r[k]:
                q[k] = float(r[k])
        for k in ('enable', 'stop', 'say', 'say_off', 'bench'):
            if r[k]:
                q[k] = r[k]
        if r['proof']:
            q['proof'] = r['proof'].split(';')
        if r['axis']:
            unit = next((h['unit'] for h in t.how if h['axis'] == r['axis']), None)
            if unit is None:
                t.wrong(f"signal {n}: no axis {r['axis']}")
            q['axis'] = f"{unit}/{r['axis']}"
        elif r['kind'] == 'scale':
            t.wrong(f'signal {n}: cells/signals.csv does not say which axis it measures')
        if r['kind'] in ('ai', 'dial'):
            q['range'] = span(ch[n])
            if 'falls from' in ch[n]['signal']:  # more current at the output is less pull, see pull.py
                q['line'] = pull.line()
                if abs(q['full'] - q['line'][-1][0]) > 0.1 or not any('20 mA give 5 V' in x['use'] for x in t.wires if (x['from_device'], x['from_terminal']) == (ch[n]['module'], ch[n]['channel'])):  # fmt: skip
                    t.wrong(
                        f"signal {n}: at the full current it pulls with {q['line'][-1][0]:g} N, cells/signals.csv says {q['full']:g}, or wires.csv has no 249 ohm behind the output"
                    )
                r, ends = dev.get('Wire limit resistor', {}), {(x['from_terminal'], x['to_terminal']) for x in t.wires if 'Wire limit resistor' in (x['from_device'], x['to_device'])}  # fmt: skip
                if f"resistor {pull.LIMIT['ohm']:g} ohm" not in r.get('item', '') or ends != {
                    ('coil +', '1'),
                    ('2', '+'),
                }:
                    t.wrong(f"signal {n}: wires.csv has no resistor of {pull.LIMIT['ohm']:g} ohm between the source and the coil, so a broken control wire gives the brake all that the source has")  # fmt: skip
            if n == 'Wire load cell' and abs(q['full'] * pull.ARM - pull.CELL_N) > 0.1:
                t.wrong(
                    f"signal {n}: {pull.CELL_N:g} N at the cell are {pull.CELL_N / pull.ARM:.1f} N of the wire and not {q['full']:g}"
                )
            top = re.search(r'\b0 to (\d+) V\b', ch[n]['signal'])
            if (
                r['kind'] == 'dial' and top and n != 'Laser source power'
            ):  # the whole speed at 20 mA, because of the resistor in the wire list
                w = [
                    x['use']
                    for x in t.wires
                    if (x['from_device'], x['from_terminal']) == (ch[n]['module'], ch[n]['channel'])
                ]
                if not any(f'20 mA give {top[1]} V' in x for x in w):
                    t.wrong(f'signal {n}: wires.csv does not say that 20 mA give {top[1]} V')
        out[n] = q
    if 'Laser source power' in out:  # a resistor turns the current of the output into volts: 20 mA are not 10 V there
        q, d = out['Laser source power'], dev.get('Laser limit resistor', {}).get('note', '')
        top = re.search(r'20 mA at most: that is ([\d.]+) V or ([\d.]+) W of ([\d.]+) W', d)
        if not top:
            t.wrong('devices.csv does not say how many volts the limit resistor of the laser gives')
        elif abs(q['full'] - float(top[1])) > 0.005 or t.values['laser_W'] > 1.005 * float(top[2]):
            t.wrong(f"laser: 20 mA are {top[1]} V and {top[2]} W, cells/signals.csv says {q['full']} V, process.csv wants {t.values['laser_W']:g} W")  # fmt: skip
    if t.cell == 'Motors' and t.values['beam_stays_s'] < 2.0:
        t.wrong(
            'process.csv wants a beam that stands still noticed sooner than cells.py does it (1 s, and the round of the module)'
        )
    star(t, out)
    have = {(r['device'], r['type'], r['kind']) for r in t.listed}
    for r in t.coming:
        if (r['device'], r['type'], r['kind']) in have:
            t.wrong(f"the wire list has {r['device']} now: take it out of cells/coming.csv")
    taken = C.Counter((r['module'], r['channel'], r['direction']) for r in t.channels)
    for k, v in taken.items():
        if v > 1:
            t.wrong(f'two devices hang on channel {k[1]} of {k[0]}')
    left = {r['channel'] for r in t.left}
    for n in ch:
        if n not in out and n not in left and ch[n]['device'] not in axis:
            t.wrong(f'channel {n} is used by no step and cells/left.csv does not say why')
    for n in left:
        if n not in ch:
            t.wrong(f'cells/left.csv names {n}, which is no channel')
    for n, q in out.items():
        for p in [*q.get('proof', ()), *([q['enable']] if 'enable' in q else ())]:
            if p not in out:
                t.wrong(f'signal {n} is proved by {p}, which does not exist')
    return out


def star(t, sig):
    """What the star of the probe can stand and how much more the ball dents aluminium, as electronics/C1/gauge has calculated it. The rules have to stay within it."""
    P = [n for n, q in sig.items() if q['kind'] == 'ib' and q['full'] < 10]
    if not P:
        return
    F = {r['what']: float(r['value']) for r in rd(H.parents[1] / 'electronics/C1/gauge/figures.csv')}
    t.values['dent_side'] = F['push from the side, dent in aluminium less dent in the steel ring'] / 1000
    t.values['dent_down'] = F['push straight down, dent in aluminium less dent in the steel ring'] / 1000
    most, late = (
        F['push straight down at which the steel reaches its limit'],
        F['card, line and program together'] / 1000,
    )
    for r in t.steps:
        if r['do'] in ('feel', 'touch') and r['name'] in P and float(r['high']) > most - 0.04:
            t.wrong(f"rule {r['what']}: {r['high']} mm are too much for the star of the probe, it stands {most} mm")
        if r['do'] == 'feel':
            v = next((float(x['value']) for x in t.steps if x['do'] == 'feed' and x['station'] == r['station'] and re.fullmatch(x['what'], r['what'].split('|')[0].replace('.*', 'it'))), 99.0)  # fmt: skip
            push = (
                float(r['low']) + v * (late + 0.02) + v * cells.QUICK / 2
            )  # one round of the line may have to be asked again
            if push > most:
                t.wrong(
                    f"rule {r['what']}: at {v:g} mm/s the ball is pushed by {push:.2f} mm before the axis stands, and its star stands {most} mm"
                )
    for n in P:
        if sig[n]['high'] > most - 0.04:
            t.wrong(f"signal {n}: {sig[n]['high']} mm are too much for the star of the probe, it stands {most} mm")


def heaters(t):
    """Name -> relay, thermocouple and power, from devices.csv."""
    out = {}
    ch = names(t)
    limit = {'Press': 250.0, 'Oven': 250.0}
    for n in ('Press', 'Oven'):
        r, s = ch.get(f'{n} heater relay'), ch.get(f'{n} thermocouple')
        if not r or not s:
            continue
        own = [d for d in t.devices if d['kind'] == 'heater' and d['near'] and d['near'].lower().startswith(n.lower())]
        W = [float(d['watts']) for d in t.devices if d['kind'] == 'heater']
        out[f'{n} heater'] = dict(
            main=[r['module'], int(r['channel'])],
            power=[r['module'], int(r['channel'])],
            sensors=[[s['module'], int(s['channel'])]] * 2,
            limit=limit[n],
            watts=sum(float(d['watts']) for d in own) or sum(W) / 2,
        )
    return out


# --- the played moves ---
def played(t, units, moves=None):
    """job -> rows [step, station, what, {axis: place from home}, act, piece, by, unit]."""
    A = {r['axis']: r for r in t.axes}
    how = {r['axis']: r for r in t.how}
    unit = {r['axis']: r['unit'] for r in t.how}
    out, last, seen = {}, {}, set()
    for r in moves or t.moves:
        job = r['motor']
        L = out.setdefault(job, [])
        move, u = {}, None
        place = to(r['to'])
        for n, v in place.items():
            q = how.get(n)
            if q is None:
                if n not in seen:
                    t.wrong(f'the list {job} moves {n}, which nobody drives')
                seen.add(n)
                continue
            if q['how'] == 'drive':
                move[f"{q['unit']}/{n}"] = z(v - float(A[n]['home']))
                if u not in (None, q['unit']):
                    t.wrong(f"{job} step {r['step']}: two units move in one step")
                u = q['unit']
            elif q['how'] not in ('person', 'none') and n + job not in seen:
                lead = place.get(q['how'])
                if lead is None or A[n]['motor'] != 'none' and abs(lead - v) > 0.01:
                    t.wrong(f"{job} step {r['step']}: {n} does not move together with {q['how']}")
                    seen.add(n + job)
        u = (
            u
            or OWN.get((r['station'], r['what']))
            or last.get(job)
            or (next(iter(units)) if len(units) == 1 else 'hand')
        )
        last[job] = u
        more = getattr(t, 'more_rows', {}).get(job, {}).get(int(r['step']))
        L.append([int(r['step']), r['station'], r['what'], move, r['act'], r['piece'], r['by'], u, *([None, more] if more else [])])  # fmt: skip
    return out


def inside(t, units, lists):
    """Every place of every list lies where the axis and its cables end. That holds for the played ones, the ones made from a plan, and the ways home."""
    A = {n: q for u in units.values() for n, q in u.items() if q}
    seen = set()
    for job, L in lists.items():
        for r in L:
            w = r[8] if len(r) > 8 else None
            for q in (r[3], *(w['room'] if w else ())):
                for n, v in q.items():
                    lo, hi = A[n]['limits'] if n in A else (-9e9, 9e9)
                    if not lo - 0.001 <= v <= hi + 0.001 and (job, n) not in seen:
                        seen.add((job, n))
                        t.wrong(f'{job} step {r[0]}: {n} goes to {v:g}, but the axis or its cable ends at {lo:g} and {hi:g}')  # fmt: skip


def links(t):
    out = []
    for r in t.links:
        A = {a['axis']: a for a in t.axes}
        unit = {q['axis']: q for q in t.how}
        out.append([r['job'], {f"{unit[n]['unit']}/{n}": z(v - float(A[n]['home'])) for n, v in to(r['to']).items() if unit[n]['how'] == 'drive'}])  # fmt: skip
    return out


# --- the way home is not in moves.csv: tried here with boxes round every part ---
class Bodies:
    """Boxes round all shapes of the cell, moved like the axes move them. Coarser than the check in verify/, never finer."""

    def __init__(s, t):
        import numpy as np

        s.np = np
        s.t = t
        s.known = {}
        s.A = {a['axis']: a for a in t.axes}
        s.of = {a['group']: a for a in t.axes}
        part = {r['name']: r['group'] for r in rd(D / t.cell / 'data/parts.csv')}
        s.box = []
        for r in rd(D / t.cell / 'data/shapes.csv'):
            if r['what'] != 'add':
                continue
            a = [float(r[k]) for k in ('x0', 'y0', 'z0')]
            b = [float(r[k]) for k in ('x1', 'y1', 'z1')]
            if r['shape'] == 'rod':
                e = float(r['r'])
                w = [abs(q - p) for p, q in zip(a, b)]
                L = math.hypot(*w) or 1.0
                m = [e * math.sqrt(max(1 - (q / L) ** 2, 0)) for q in w]
                a, b = [min(p, q) - k for p, q, k in zip(a, b, m)], [max(p, q) + k for p, q, k in zip(a, b, m)]
            s.box.append((r['name'], part[r['name']], np.minimum(a, b), np.maximum(a, b)))
        for r in rd(D / t.cell / 'data/around.csv'):
            s.box.append((r['of'], 'base', np.array([float(r[k]) for k in ('x0', 'y0', 'z0')]), np.array([float(r[k]) for k in ('x1', 'y1', 'z1')])))  # fmt: skip

        group = np.array([g for _, g, *_ in s.box])
        s.sets = {}  # group -> numbers of its boxes, their middles and half sizes
        for g in dict.fromkeys(group):
            on = np.where(group == g)[0]
            a, b = np.array([s.box[i][2] for i in on]), np.array([s.box[i][3] for i in on])
            s.sets[g] = on, (a + b) / 2, (b - a) / 2
        s.moves = np.where(group != 'base')[0]
        s.other = group[s.moves, None] != group[None, :]

    def pose(s, g, at):
        np = s.np
        a = s.of.get(g)
        if a is None:
            return np.eye(3), np.zeros(3)
        R, q = s.pose(a['on'], at)
        w = np.array([float(v) for v in a['way'].split()])
        v = at[a['axis']]
        if a['kind'] == 'slide':
            return R, q + R @ (w * v)
        c, n = math.cos(math.radians(v)), math.sin(math.radians(v))
        K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
        T = np.eye(3) + n * K + (1 - c) * K @ K
        p = np.array([float(x) for x in a['at'].split()])
        return R @ T, q + R @ (p - T @ p)

    def touching(s, at):
        """Pairs of parts whose boxes overlap here."""
        key = tuple(round(v, 2) for v in at.values())
        if key not in s.known:
            s.known[key] = s._touching(at)
        return s.known[key]

    def _touching(s, at):
        np = s.np
        lo, hi = np.empty((len(s.box), 3)), np.empty((len(s.box), 3))
        for g, (on, m, e) in s.sets.items():
            R, q = s.pose(g, at)
            m, e = m @ R.T + q, e @ abs(R).T
            lo[on], hi[on] = m - e, m + e
        A = s.moves
        near = s.other.copy()
        for k in range(3):
            near &= (lo[A, None, k] < hi[None, :, k] - 0.05) & (lo[None, :, k] < hi[A, None, k] - 0.05)
        return {(s.box[A[i]][0], s.box[j][0]) for i, j in np.argwhere(near)}

    def way(s, a, b, base):
        """Pairs that come together on the way from a to b and are not together at a place that was played."""
        n = max(2, int(max(abs(b[k] - a[k]) / (3.0 if s.A[k]['kind'] == 'slide' else 2.0) for k in a)))
        new = set()
        for i in range(1, n + 1):
            new |= s.touching({k: a[k] + (b[k] - a[k]) * i / n for k in a}) - base
        return new


def try_links(t):
    """The way home after every list, with boxes. Gives the pairs that would touch."""
    B = Bodies(t)
    out, done = [], set()
    jobs = C.defaultdict(list)
    [jobs[r['motor']].append(r) for r in t.moves]
    for job, rows in jobs.items():
        at = {a: float(q['home']) for a, q in B.A.items()}
        base = B.touching(at)
        done_ = []
        for r in rows:
            p = to(r['to'])
            if p:
                done_.append((at, at | p))
                at = at | p
        key = json.dumps(at, sort_keys=True)
        if key in done:
            continue
        done.add(key)
        base |= B.touching(at)
        for r in t.links:
            if re.fullmatch(r['job'], job):
                new = at | to(r['to'])
                back = any(all(abs(p[k] - new[k]) + abs(q[k] - at[k]) < 0.01 for k in at) for p, q in done_)
                hit = () if back else B.way(at, new, base)  # a played move backwards needs no boxes
                out += [f"{job}, home by {r['to']}: {a} and {b}" for a, b in sorted(hit)]
                at = new
    return out


def try_loops(t, q):
    """The cables that move, at every place of the ways home and of the parts whose moves are made from a plan. The played lists are looked at by cellloops.py and verify/."""
    A = {f"{r['unit']}/{r['axis']}": r['axis'] for r in t.how}
    home = {a['axis']: float(a['home']) for a in t.axes}
    real = lambda p: {A[n]: v + home[A[n]] for n, v in p.items()}
    see = cable.Look(t.cell, t.loops)
    out = {}

    def go(job, at, new):
        n = max(1, math.ceil(max(abs(new[k] - at[k]) for k in at) / 6.0))
        for i in range(1, n + 1):
            for a, b in see.hits({k: at[k] + (new[k] - at[k]) * i / n for k in at}):
                out.setdefault((a, b), job)
        return new

    for job, L in q['lists'].items():
        at = dict(home)
        [at.update(real(r[3])) for r in L]
        for pat, to_ in q['links']:
            if re.fullmatch(pat, job):
                at = go(f'{job}, way home', at, at | real(to_))
    if t.turned:
        for job, L in turned(t)[1].items():
            at = dict(home)
            for r in L:
                w = r[8]
                for p in w['points'] if w else [r[3]]:
                    p = {n: v for n, v in zip(w['names'], p)} if w else p
                    at = go(job, at, at | real(p))
    return [f'{job}: {a} and {b}' for (a, b), job in out.items()]


# --- the work ---
def work(t, units):
    """What the first line needs from this cell: [name, list, parameters, minutes of the cell, minutes of a person]."""
    p = D / t.cell / 'data'
    if t.cell == 'Mill':
        secs, thick, spot = {q['name']: q for q in disc.load()[0]}, thicker(), touches()
        deep = {q['program']: (float(q['y']), float(q['x'])) for q in rd(p / 'work.csv')}  # as it lies, and turned
        return [
            [f"pallet {r['pallet']}", 'mill', dict(metal=r['metal'], job=secs[r['pallet']]['job'], cutters=secs[r['pallet']]['cutters'], order=secs[r['pallet']]['order'], filling=secs[r['pallet']]['filling'], tall=secs[r['pallet']]['tall'], secs={c: round(v) for c, v in sorted(secs[r['pallet']]['secs'].items())}, programs=(P := r['programs'].split('|')), thicker=[thick[q.partition('@')[0]] for q in P], touch=[spot[q.partition('@')[0]] for q in P], bars=bars(r['pallet'], [deep[q.partition('@')[0]][q.endswith(',90')] for q in P])), round((float(r['cut_s']) + float(r['other_s'])) / 60, 1), round(float(r['people_s']) / 60, 1)]  # fmt: skip
            for r in rd(p / 'pallets.csv')
        ]
    if t.cell == 'Gauge':
        # what the cell measures itself with stands in front. Nobody wants it as a piece
        c, B_ = own('Gauge', 'cell'), own('Gauge', 'program').BAR
        plate = f'the first piece, a plate of aluminium of {c.LONG:g} x {c.WIDE:g} x {c.THICK:g} mm with its three holes. Write R on its right long side, near the end that looks to you'
        # minutes of the cell as simulated, those of a person are an assumption. The rings make no chips, so any tray will do
        own_ = [
            ['master rings', 'plate with the master rings', dict(metal='alu'), 3.5, 2.0],
            [
                'ground bar',
                'ground bar',
                dict(
                    metal='alu',
                    part=f'the ground bar of {B_[0]:g} mm, on its narrow side and with its number to the wall,',
                ),
                10.0,
                5.0,
            ],
            ['first piece', 'largest part', dict(metal='alu', part=plate), 13.0, 15.0],
        ]
        # what it is, how it lies, and its list of moves, which partlists.py looks for
        part = {
            r['part']: (r['list'], dict(part=f"{r['part']} (axes of its drawing: {r['lies']} to the right, to the back and up)", metal='steel' if r['list'].endswith('s') else 'alu', **(dict(sizes=r['inspected']) if r.get('inspected') else {})))
            for r in (rd(p / 'jobs.csv') if (p / 'jobs.csv').exists() else ())
            if r['list']
        }  # fmt: skip
        return own_ + [
            # jobs of the kind "plan" are the sizes that a person measures. They are part of the job of each part now
            [
                f"{r['kind']} {r['name']}",
                *part.get(r.get('part'), ('', {})),
                round(float(r['cell_s'] or 0) / 60, 1),
                round(float(r['hand_s'] or 0) / 60, 1),
            ]
            for r in rd(p / 'parts_in_reach.csv')
            if r['takes'] == 'yes' and r['kind'] == 'job'
        ]
    if t.cell == 'Motors':
        return motors(t)
    if t.cell == 'LongMill':
        return loads(t)
    if t.cell == 'Axis':
        return axes_of_line(t)
    if t.cell == 'Lift':
        name = t.moves[0]['motor']
        a = next(a for a in t.axes if a['axis'] == name)
        t.values['lift_mm_s'] = float(a['speed'])
        s = float(a['high']) / cells.PACE / float(a['speed'])
        # minutes of the cell without waiting, those of a person are an assumption
        return [[text_, name, dict(trip=k), round(2 * s / 60, 1), m] for k, text_, m in (('both', 'one tray up and a finished one down', 2.0), ('up', 'a tray up', 1.0), ('down', 'a finished tray down', 1.0))]  # fmt: skip
    return lathe(t, units)


def motors(t):
    """One entry for each motor of the first line that is made and not bought. The played list of its core, how many sheets and turns, and the times that depend on its size.
    verify/src/models/motormaking.rs counts the same way."""
    p, P = D / 'Motors/inputs', t.values
    core = {}
    # a brake that is the same for each wire tears the thin one and leaves the thick one loose
    hold = lambda d: round(pull.wanted(d, P), 2)
    for r in rd(p / 'step_motors.csv'):
        f = lambda k: float(r[k])
        core[r['motor']] = dict(half=f('half'), wide=f('rotor'), stack=f('units') * (2 * f('cap') + f('apart')), bore=f('rotor') + f('gap'), rotor=f('rotor'), slots=8, turns=int(f('turns')), pull=hold(f('wire')))  # fmt: skip
    for r in rd(p / 'magnet_motors.csv'):
        f = lambda k: float(r[k])
        core[r['motor']] = dict(half=f('half'), wide=f('flat'), stack=f('stack'), bore=f('bore'), rotor=f('flat') - f('magnet'), slots=int(f('slots')), turns=int(f('turns')), pull=hold(f('wire')))  # fmt: skip
    played = {r['motor'] for r in t.moves}
    [t.wrong(x) for x in torque.old()]
    for k in sorted({torque.kind(r['motor']) for r in t.moves if r['what'] == 'turns fast'}):
        torque.par(k) or t.wrong(f'the {k} is turned at the test, and cells/torque.csv has no limits for it')
    out, top = [], {}
    rotor, feeds = own('Motors', 'program').rotor, own('Motors', 'program').feeds
    for r in rd(p / 'replaces.csv'):
        if not r['made'] or r['first_line'] == 'buy':
            continue
        made = r['made'].replace('A15', 'M15')
        # another letter is another winding or cable of the same core. A brake makes the motor longer, so it needs a list of its own
        key = made if made in played or made + 'B' in played else made[:-1]
        c = core.get(key) or core.get(key.removesuffix('B'))
        if c is None:
            t.wrong(f"no core for the motor {r['made']}")
            continue
        half = c['stack'] / 2000
        flow = P['through_W_mK'] / (7650 * 460)  # steel sheet, kg/m3 and J/kgK
        left = (P['plate_C'] - P['bond_C']) / (P['plate_C'] - 25)
        through = half * half / flow * 4 / math.pi**2 * math.log(4 / math.pi / left)
        grind = [
            round(2 * math.pi * c[k] * c['stack'] * P['grind_stock'] / P['grind_mm3_s'], 1) for k in ('bore', 'rotor')
        ]
        par = dict(motor=r['made'], metal='steel', sheets=round(c['stack'] * jobs.FILL / P['sheet']), high=round(c['stack'], 3), slots=c['slots'], turns=c['turns'], bond_s=round(through + P['bond_hold_s']), pull_N=c['pull'], grind_bore=grind[0], grind_rotor=grind[1])  # fmt: skip
        n, cup, tall = rotor(key.removesuffix('B'))
        par |= dict(cups=n, foils=n - 1, cup_high=cup, rotor_high=tall, feed_same=feeds(c['half'], c['wide'])[0]) | torque.par(key)  # fmt: skip
        for name in {key, key + 'B'} & played:  # first the stator, then the rotor
            down = [to(q['to'])['Press Z'] for q in t.moves if q['motor'] == name and q['what'] == 'hot plate down']
            top.setdefault(key, set()).update(round(z + h, 2) for z, h in zip(down, (c['stack'], tall), strict=True))
        out += [[f"{r['made']} {i + 1} for {r['bought']}", key, par, 0, 0] for i in range(int(r['pieces']))]
        if f'test {key}' in played:  # a person puts this one together, then it comes back for its test
            own_ = dict(motor=r['made'], metal='steel') | torque.par(key)
            out += [[f"Test of {r['made']} {i + 1} for {r['bought']}", f'test {key}', own_, 0, 0] for i in range(int(r['pieces']))]  # fmt: skip
    if (
        len(set().union(*top.values())) > 1
    ):  # the program looks for the force where the stack of step_motors.csv and magnet_motors.csv ends
        t.wrong(f'the press goes down to another height than the stack has: {top}')
    t.top = set().union(*top.values())
    return out


def cools(t, column='seconds'):
    """Seconds that a stator of each list cools on the block before the wheel may touch it, or with 'hot_s' before a person may, design/Motors/src/cooling.py."""
    need = {r['motor']: float(r[column]) for r in rd(D / 'Motors/data/cooling.csv')}
    out = {r['motor']: need.get(r['motor'].removesuffix('B')) for r in t.moves if r['what'] == 'wheel in'}
    [t.wrong(f'{n}: data/cooling.csv does not say how long its stator cools') for n, s in out.items() if s is None]
    limit = 'cool_s' if column == 'seconds' else column
    if max(need.values()) > t.values[limit]:
        t.wrong(f"process.csv: {limit} is shorter than the {max(need.values()):g} s of the slowest stator")
    return out


def thicker():
    """mm by which the blank of a program reaches further down than the program knows, see design/Mill/src/flanks.py."""
    return {r['program']: float(r['thicker'] or 0) for r in rd(D / 'Mill/data/flanks.csv')}


def touches(cell='Mill'):
    """Where the probe can touch the blank of each program, and as the last one how many mm this program faces off first, see design/Mill/src/faces.py and sides.py.
    For the end of a bar two such texts: the lower end of Y of its program looks up, or the upper one. (program, 2) is the second half of a bar that comes twice.
    """
    cols = 'x0', 'x1', 'y0', 'y1', 'top'
    face = {r['program']: r['face'] or '0' for r in rd(D / cell / 'data/sides.csv')}
    out = {r['program']: ';'.join([*(r[k] for k in cols), face.get(r['program'], '0')]) for r in rd(D / cell / 'data/touch.csv')}  # fmt: skip
    if cell == 'LongMill':
        both = C.defaultdict(dict)
        for r in rd(D / cell / 'data/touch_ends.csv'):
            both[r['program']][r['up']] = ';'.join(r[k] for k in cols)
        out |= {n: '|'.join(q.get(k, ';;;;') for k in ('y0', 'y1')) for n, q in both.items()}
        out |= {
            (r['program'], 2): ';'.join([*(r[k] for k in cols), '0']) for r in rd(D / cell / 'data/touch_halves.csv')
        }
    return out


def bars(pallet, deep):
    """Stop, bars and jaws of a pallet as boxes over the board, as the cutter meets them: [name, x0, y0, x1, y1, top]. deep: of each blank, up to which its jaw comes."""
    B_ = {r['name']: float(r['value']) for r in rd(D / 'Mill/inputs/pallet.csv')}
    left, top = (B_['long'] - B_['bar_long']) / 2, B_['bar_high'] - B_['board']
    out = [['the front stop', left, 0.0, left + B_['bar_long'], B_['stop_deep'], top]]
    for r in rd(D / 'Mill/data/clamps.csv'):
        if r['pallet'] == pallet:
            v = float(r['bar'])
            out.append([f"the bar at {v:g}", left, v - B_['bar_deep'], left + B_['bar_long'], v, top])
            for q in r['clamps'].split():
                i, u = q.split(':')
                rear, u = float(r['row']) + deep[int(i) - 1], float(u)
                out.append([f"the jaw at {u:g}", u - B_['jaw_wide'] / 2, rear, u + B_['jaw_wide'] / 2, v - B_['bar_deep'], top])  # fmt: skip
    return out


def pallet_high():
    """mm by which a blank on a pallet of the mill cell stands higher on the long mill than one on the strips. Both have the same board below them."""
    return next(float(r['value']) for r in rd(D / 'Mill/inputs/pallet.csv') if r['name'] == 'high')


def of_the_load(t, r, sizes):
    """[(program, where it lies)] of a load of the long mill. The list names every blank with its place on the bed. A blank on a pallet of the mill cell stands higher and may lie the other way round, so it gets its place on the pallet and that of the pallet."""
    left, out = [q.partition('@') for q in r['programs'].split('|')], []
    on = {q['pallet']: q['programs'].split('|') for q in t.bed('pallets')}
    for c in t.bed('bed_clamps'):
        if c['load'] != r['load'] or not c['what'].startswith('pallet '):
            continue
        spot = ','.join(str(float(c[k])) for k in ('x', 'y', 'wide', 'long'))
        for q in on.get(c['what'].removeprefix('pallet '), ()):
            a, _, at = q.partition('@')
            size = [*sizes.get(a, (0.0, 0.0)), 1.0]
            to = longbed.lies('', a, f'{at}@{spot}', size, 0.0)[0]
            P = to(0.0, 0.0), to(*size[:2])
            x, y = (min(p[k] for p in P) for k in (0, 1))
            i = next((i for i, (b, _, w) in enumerate(left) if a == b and all(abs(float(v) - z) < 0.1 for v, z in zip(w.split(','), (x, y)))), None)  # fmt: skip
            if i is None:
                t.wrong(
                    f"load {r['load']}: {c['what']} brings {a} to {x:g}, {y:g}, and the load does not know it there"
                )
                continue
            left.pop(i)
            out.append((a, f'{at}@{spot}'))
    return [(a, w) for a, _, w in left] + out


def loads(t):
    """Every load of the long mill for one line. Those that cannot run yet stand here too, and the list of jobs says why."""
    out = []
    high, held, stood, boxes = {}, {}, {}, {}
    tall = {r['pallet']: float(r['high']) for r in t.bed('pallets')}
    for r in t.bed('bed_clamps'):
        high[r['load']] = max(high.get(r['load'], 0.0), float(r['high']))
        held.setdefault(r['load'], set()).add(r['held'])
        stood.setdefault(r['load'], set()).add(float(r.get('up') or 0))
        for q in (r.get('boxes') or '').split():  # blocks, jaws and fingers as the spindle meets them
            boxes.setdefault(r['load'], []).append([f"the clamps of {r['what'].split('/')[-1]}", *(float(v) for v in q.split(':'))])  # fmt: skip
        if r['what'].startswith('pallet ') and abs(float(r['high']) - tall[r['what'].removeprefix('pallet ')] - pallet_high()) > 0.01:  # fmt: skip
            t.wrong(f"load {r['load']}: {r['what']} is not as high in bed_clamps.csv as its blanks on a pallet")
    secs = {r['program']: [(c, float(s)) for c, s in (q.split(':') for q in r['cutters'].split())] for r in t.bed('work')}  # fmt: skip
    size_of = {r['program']: (float(r['x']), float(r['y'])) for r in t.bed('work')}
    own_ = {r['program']: disc.blocks(r['blocks']) for r in t.bed('room')}
    parts = C.defaultdict(dict)  # bars that come twice, the second time turned end for end
    for r in t.bed('halves'):
        parts[r['program']][int(r['half'])] = r
    spot = touches('LongMill')
    if gone := sorted(set(parts) - {n[0] for n in spot if isinstance(n, tuple)}):
        t.wrong(f'{gone[0]} comes twice, and touch_halves.csv does not know it: run design/Mill/src/faces.py')
    H_ = sorted({int(m[1]) for r in t.moves if (m := re.fullmatch(r'tools \d+ at (\d+) mm', r['motor']))})
    for r in t.bed('loads_of_the_bed'):
        n = r['load']
        on_top = float(r.get('up') or 0)  # second strips
        if stood.get(n, {0.0}) - {on_top}:
            t.wrong(f'load {n}: bed_clamps.csv and loads_of_the_bed.csv do not agree about the second strips')
        up = high.get(n, 0.0) + on_top
        stands = r['stands']
        if 'vice' in held.get(n, ()):
            t.wrong(f'load {n}: there is no vice on the bed')
        progs = [f'{a}@{w}' for a, w in of_the_load(t, r, size_of)]
        name = longbed.named(H_, up, stands) or f'bed at {math.ceil(up)} mm'
        each, names = C.Counter(), [q.partition('@')[0] for q in progs]
        every = [a for q in names for a in q.split('+')]
        if gone := [a for a in every if a not in secs or a not in spot or stands != 'end' and a not in own_]:
            t.wrong(f'load {n}: {gone[0]} is not in work.csv, room.csv or the table of the touches')
            continue
        order = [disc.PROBE]  # it finds the blanks before anything cuts
        if stands != 'end':  # angle heads drill the ends, and their drills do not stand in the disc
            does = []  # the blocks of each blank, and its share of the program
            for q in progs:
                a, _, at = q.partition('@')
                k = longbed.half(at)
                if bool(k) != (max(size_of[a]) > t.values['length_holes']):
                    t.wrong(
                        f"load {n}: {a} is {max(size_of[a]):g} mm long and {'comes' if k else 'does not come'} in two halves"
                    )
                if k and not int(parts[a][k]['holes']):
                    t.wrong(f'load {n}: half {k} of {a} has no hole')
                share = int(parts[a][k]['holes']) / sum(int(h['holes']) for h in parts[a].values()) if k else 1.0
                does.append((a, disc.blocks(parts[a][k]['blocks']) if k else own_[a], share))
            order += [c for c, _ in disc.visits([b for _, b, _ in does])]
            for a, b, share in does:
                for c, s in secs[a]:
                    mine = {k for k, _ in b if disc.kind(k) == c}
                    for k in mine:
                        each[k] += s * share / len(mine)
        par = dict(metal='steel' if r['metal'] == 'steel' else 'alu', load=f'load {n}', cutters=list(dict.fromkeys(order)), order=order, secs={c: round(v) for c, v in sorted(each.items())}, programs=progs, thicker=[0.0] * len(progs), touch=[spot[q, 2] if longbed.half(at) == 2 else '+'.join(spot[a] for a in q.split('+')) for q, _, at in (o.partition('@') for o in progs)], bars=boxes.get(n, []), stops=int(float(r['stops_for_chips'] or 0)), **(dict(up=on_top) if on_top else {}), **(dict(stands=stands) if stands != 'bed' else {}))  # fmt: skip
        out.append([f'load {n}', name, par, round((float(r['cut_s']) + float(r['other_s'])) / 60, 1), round(float(r['people_s']) / 60, 1)])  # fmt: skip
    return out


def lathe(t, units):
    """Screws and ways of units get their own lists from the program that also wrote the played ones."""
    program, sums = own('Lathe', 'program'), own('Lathe', 'work')
    out, t.more = [], {}
    P = sums.P
    for i, r in enumerate(rd(D / 'Lathe/data/work.csv')):
        if r['work'] in ('turned', 'outside', 'laser'):  # one line for each kind there, one for each part in turned.csv
            continue
        n = int(float(r['pieces'] or 1))
        if r['work'] == 'screw':
            d, lead = (float(v) for v in r['size'].split(' x '))
            long = float(r['long_mm'])
            tilt = -round(math.degrees(math.atan(lead / math.pi / (d - sums.DEEP))), 1)
            key = f'screw {d:g} x {lead:g} x {long:g}'
            if key not in t.more:
                t.more[key] = program.shaft(key, long, d, tilt)
            par = dict(metal='steel', wheel='large wheel', d=d, lead=lead, long=long, work=f'the bar {d:g} mm, {long:g} mm long', holder='the slim holder', passes=sums.passes(sums.DEEP, P['ae_mm'], P['left_mm']) * sums.STARTS[lead])  # fmt: skip
        elif r['work'] in ('way', 'ways'):
            nominal = float(r['long_mm'])
            key = f'ways {nominal:g}'
            if key not in t.more:
                t.more[key] = program.ways(key, nominal)
            par = dict(metal='steel', wheel='small wheel', long=nominal, work=f'the base plate of {nominal:g} mm', holder='the beam', passes=sums.passes(P['way_left_mm'], P['way_ae_mm']))  # fmt: skip
        else:
            t.wrong(f"work.csv has work that nobody plans: {r['work']}")
            continue
        out += [[f"{r['work']} {r['what']} {r['size']}".strip() + (f' ({k + 1})' if n > 1 else ''), key, par, float(r['cell_min'] or 0), float(r['people_min'] or 0)] for k in range(n)]  # fmt: skip
    t.more = {k: v.rows for k, v in t.more.items()}
    for r in rd(D / 'Lathe/data/turned.csv'):
        if r['list'] and r['list'] not in t.turned['lists']:
            t.wrong(f"{r['part']} has the list {r['list']}, which is not in turned.json")
        elif r['list']:
            par = dict(metal='steel' if r['material'] == 'steel' else 'alu', work=f"the part {r['part']}")
            out += [[f"turned {r['part']}" + (f' ({k + 1})' if k else ''), r['list'], par, float(r['cell_min']), float(r['people_min'])] for k in range(int(r['first_line']))]  # fmt: skip
    return out


def turned(t):
    """The short plans of the turned parts, and the rows that they make. Only what turned.py has played may stay."""
    if not t.turned:
        return {}, {}
    rows_ = {n: turn.rows(t.turned['place'], p) for n, p in t.turned['lists'].items()}
    old = [n for n, L in rows_.items() if turn.sign(L) != t.turned['lists'][n]['sign']]
    if old:
        t.wrong(f'the moves of {len(old)} turned parts are not the ones that were checked, for example {old[0]}: run design/Lathe/src/turned.py')  # fmt: skip
    return dict(place=t.turned['place'], turned=t.turned['lists']), rows_


# --- all together ---
def people_of_axes():
    """Minutes of people round the axis cell for one line, counted by the program that writes them for the plan of the line, so that both have the same."""
    f = D / 'Axis/src/work.py'
    spec = importlib.util.spec_from_file_location('axis_work', f)
    work = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(work)
    return sum(sum(q.values()) for q in work.count('expected')['people'].values())


def axes_of_line(t):
    """One job for each tray that goes into the lift for one line, with the axes that lie on it. A pair of rails is two lanes of one tray or of two.
    The minutes of the cell come from simaxis.py --minutes, and until it has run for a new tray from process.csv.
    A person gets the same time for each tray: the hours that ../Axis/src/work.py counts, without watching the first of each kind.
    """
    v, out, p = t.values, [], D / 'Axis/data'
    f = H / 'cells/minutes.csv'
    took = {(r['list'], r['sign']): float(r['minutes']) for r in (rd(f) if f.exists() else ())}
    n = {r['name']: r for r in rd(p / 'trays.csv')}
    of = {(r['axis'], r['item']): r for r in rd(p / 'axes_on_trays.csv')}
    runs = {r['motor'] for r in t.moves if r['what'].startswith('probe before the ')}  # their axis runs in with its own motor  # fmt: skip
    on = C.defaultdict(list)
    for r in rd(p / 'loads.csv'):
        on[r['load']].append(r)
    hand = people_of_axes() / len(on)
    if abs(hand * len(on) / 60 - sum(float(r['expected']) for r in rd(p / 'people.csv') if not r['what'].startswith('first run'))) > 0.05:  # fmt: skip
        t.wrong('people.csv of the axis cell is old: run design/Axis/src/work.py --quick')
    for L in on.values():
        k = L[0]['tray']
        if k not in n or k not in t.more_rows:
            t.wrong(f'loads.csv has the tray {k}, and trays.csv does not: run design/Axis/src/lists.py')
            continue
        own_ = of[L[0]['axis'], L[0]['item']]
        turns = [q['turns'] for q in t.more_rows[k].values() if 'turns' in q]
        sec = v['tray_s'] + v['look_s'] * int(n[k]['pictures']) / 10 + sum(v['clamp_s'] if q == 1 else v['rail_screw_s'] for q in turns)  # fmt: skip
        sec += v['runin_s'] if k in runs else v['map_s'] if k.startswith('rail') else 0
        sec = 60 * took.get((k, t.stamps[k]), sec / 60)
        t.guessed += [k] if (k, t.stamps[k]) not in took else []
        par = dict(axis=' + '.join(dict.fromkeys(r['axis'] for r in L)))
        if k in runs:
            run = next(q['run'] for q in t.more_rows[k].values() if 'run' in q)
            par |= dict(lead=float(own_['lead']), stroke=float(own_['stroke']))
            if len(L) > 1:
                t.wrong(f'{k} carries {len(L)} axes, and only one of them can run in')
            if par['stroke'] > run['stroke']:
                t.wrong(f"{k} is drawn for a stroke of {run['stroke']:g} mm, and {par['axis']} has {par['stroke']:g}")
            if run['rest']:
                par['lay'] = f"Slide the loose rest under the end of the screw, {run['rest']:.0f} mm from the bearing block"  # fmt: skip
        elif len(L) > 1:
            par['lay'] = 'The rails lie in this order, and lane 3 is the one beside the brackets: ' + ', '.join(f"lane {r['lane']} {r['long']} mm of {r['axis']} {r['item']}" for r in L)  # fmt: skip
        name = ' + '.join(dict.fromkeys(f"{r['axis']} {r['item']}" for r in L))
        out.append([f'{name}: {k}', k, par, round(sec / 60, 1), round(hand, 1)])
    return out


def rules(t, sig, units, lists):
    """Every rule has to know its signals and has to fit at least one played step, otherwise it is forgotten without anybody noticing."""
    A = {n.split('/')[1] for u in units.values() for n in u}
    fit = lambda pat, v: not pat or re.fullmatch(pat, v)
    keep = []
    for r in t.steps:
        n, d = r['name'], r['do']
        n0 = re.sub(r'\{\w+\}', '1', n)
        if d in ('prove', 'guard', 'within', 'on', 'off', 'spin', 'dial', 'touch', 'length', 'squeeze', 'press', 'coil', 'keep', 'free', 'least', 'mean', 'rise', 'verdict', 'watch', 'feel', 'angle', 'pass', 'seat', 'screw', 'tighten', 'camera', 'trace', 'straight', 'runin', 'play', 'trim', 'thread', 'wire') and n0 not in sig:  # fmt: skip
            t.wrong(f"rule {r['station']} | {r['what']}: no signal {n}")
        if d in ('turns', 'lift') and n not in A or d == 'heat' and n not in heaters(t):
            t.wrong(f"rule {r['station']} | {r['what']}: no axis or heater {n}")
        if r['axis'] and r['axis'] not in A:
            t.wrong(f"rule {r['station']} | {r['what']}: no axis {r['axis']}")
        if r['unit'] and r['unit'] not in units:
            t.wrong(f"rule {r['station']} | {r['what']}: no unit {r['unit']}")
        if r['job'] and not any(re.fullmatch(r['job'], n) for n in lists):
            t.wrong(f"rule {r['station']} | {r['what']}: no list {r['job']}")
        if r['station'] not in ('start', 'end') and r['what'] not in (
            'cuts',
            'touches it again',
            *longbed.OWN,
            *longbed.TABLE,
        ):
            if not any(
                fit(r['station'], q[1]) and fit(r['what'], q[2]) and fit(r['act'], q[4]) and (not r['axis'] or any(k.endswith('/' + r['axis']) for k in q[3]))  # fmt: skip
                for L in (
                    *lists.values(),
                    [[0, *q] for q in jobs.BY_PROBE] if {'Mill', 'LongMill'} & set(units) else (),
                )
                for q in L
            ):
                t.wrong(f"rule {r['station']} | {r['what']} | {r['do']} {n} fits no played step")
        keep.append({k: v for k, v in r.items() if v and k != 'cell'})
    if any(q['kind'] == 'scale' for q in sig.values()) and not any(r['do'] == 'scales' for r in t.steps):
        t.wrong('the glass scales are read, and no rule takes their zero at home')
    used = ' '.join(r['name'] + ' ' + r['value'] for r in t.steps) + ' '.join(' '.join(q.get('proof', ())) + ' ' + q.get('enable', '') for q in sig.values())  # fmt: skip
    used += ''.join(
        f' {k} turn load' for k in ('Upright', 'Side') for r in t.steps if r['do'] == 'screw'
    )  # the second look at each screw
    for n in sig:
        base, one = re.sub(r'\d$', '', n), re.sub(r'\d', '1', n)
        if n not in used and base not in used and one not in re.sub(r'\{\w+\}', '1', used) and not any(r['signal'] == n and r['cell'] == '*' for r in t.signals) and sig[n]['kind'] not in ('heat', 'scale'):  # fmt: skip
            if not any(l['channel'] == n for l in t.left):
                t.wrong(f'signal {n} is used by no rule')
    return keep


def own(cell, name):
    """A program of a cell. All cells use the same file names, so nothing of the cell before may stay loaded."""
    src = str(D / cell / 'src')
    if sys.path[0] != src:
        sys.path.insert(0, src)
        for n in ('program', 'work', 'cell', 'kit', 'plan', 'pallet', 'lists', 'machine', 'bed'):
            sys.modules.pop(n, None)
    return importlib.import_module(name)


def stand(t):
    """Where hand, ball and cone of the gauge cell stand, mm in the factory, from the drawing. With them the program knows which face it touches and which edge it follows.
    turn: x of the line round which the pads turn a part over. apart: how much farther from a face the middle of the cone runs than the ball stands.
    wide: how wide the chamfer gets by the drawing. aim: how wide it shall be where the program knows the edge.
    """
    c, home = own('Gauge', 'cell'), {r['axis']: float(r['home']) for r in t.axes}
    if any(home.values()):
        t.wrong('an axis of the gauge cell has another home than 0: lie.py and partlists.py count from there')
    how = {r['axis']: float(r['creep']) for r in t.how}
    if min(how['X'], how['Y']) < lie.SHIFT:
        t.wrong(
            f'the cutter may go {lie.SHIFT} mm beside its place, but the ways of X and Y are only looked at with {min(how["X"], how["Y"])} mm'
        )
    if how['Z'] < lie.LOW:
        t.wrong(
            f'the arm may go {lie.LOW} mm beside its height, but the ways of Z are only looked at with {how["Z"]} mm'
        )
    v, G = t.values, own('Gauge', 'program')
    g = [G.masters(), G.bar()]  # what the cell measures itself with
    along = {r['axis']: r['how'] for r in t.how if r['how'] in how}  # one motor moves both
    return dict(over=c.RING - c.TIP, round=c.BALL, along=along, hand=[c.XC, c.YC], ball=[c.XP, c.YP], cone=[c.XE, c.YP], turn=c.XT, apart=round(v['beside_mm'] - c.BALL, 4), straight=round(v['sides_mm'] + v['find_mm'], 4), masters=[p.name for p in g], rings=[[v_, u, d] for u, v_, d in g[0].holes], step=G.STEP, wide=round(v['cone_mm'] - v['beside_mm'], 4), aim=v['aim_mm'])  # fmt: skip


def sizes(t):
    """The lines of the inspection plan that the gauge cell can touch. sure: one sigma of the cell without what changes since the master rings, mm."""
    w, drift = own('Gauge', 'work'), t.values['drift_um'] * t.values['minutes']
    out = {}
    for r in rd(D / 'Parts/inspection.csv'):
        k = w.kind(r['tool'])
        if k == 'bore' and not re.fullmatch(r'[\d.]+', r['size']) or k not in ('bore', 'depth', 'flat'):
            continue  # two bores in line have no size of their own
        out[r['no']] = dict(kind=k, what=r['what'], size=float(r['size'] or 0), low=float(r['lower_mm'] or 0), high=float(r['upper_mm'] or 0), sure=round(math.sqrt(max(w.errors(float(r['size']), s) for s in (True, False)) ** 2 - drift**2) / 1000, 5) if k == 'bore' else round(math.hypot(t.values['z_um' if k == 'depth' else 'flat_um'], t.values['rough_um']) / 1000, 5), wrong=r['if_wrong'])  # fmt: skip
    return out


def mill(t):
    """Where a milling program has its corner, and for each cutter how far it reaches and where it meets the setter."""
    long = t.cell == 'LongMill'
    g = own(t.cell, 'program')
    touch = {}
    for i, r in enumerate(t.moves):
        if r['what'] == 'spindle clamps' and r['act'] == 'gone':
            now = r['piece'].removeprefix('tool ')
        if r['what'] == 'touches it':
            touch[now] = to(r['to'])['Z'] - float(next(a['home'] for a in t.axes if a['axis'] == 'Z'))
    home = {a['axis']: float(a['home']) for a in t.axes}
    space = own('Mill', 'space')
    hang, carriage = space.heads(t.cell)
    room = dict(
        cutters={c: [*q[1:5], c in space.moves(t.cell).points] for c, q in space.moves(t.cell).cutters.items()},
        holder=[list(q) for q in space.holder()],
        heads=[list(b) for b in hang],
        carriage=carriage,
        bar_side=probing.SIDE,
        bar_up=next(float(r['value']) for r in rd(D / 'Mill/inputs/pallet.csv') if r['name'] == 'clear'),
    )
    probe = dict(
        ball=space.moves('Mill').cutters['P'][3],
        **{k: t.values[f'probe_{k}'] for k in ('bar', 'shift', 'size', 'high', 'long', 'agree')},
        across=t.values['probe_shift'],
    )
    if long:  # the first blank of a load has its corner at the left stop, and y runs to the back like the bridge
        B_ = {
            r['name']: float(r['value'])
            for r in rd(D / 'LongMill/inputs/bed.csv')
            if r['name'] in ('left', 'board', 'start')
        }
        return dict(
            reach={q[0]: q[2] for q in g.cutters()},
            setter_Z={k: round(v, 3) for k, v in touch.items()},
            deck=g.PLANE - 310.0,
            spoil=B_['board'],
            corner_x=round(B_['left'] + B_.get('start', 40.0) - home['X'], 3),
            corner_y=round(g.WORK[2] - g.YS - home['Y'], 3),
            y_way=1,
            pallet_high=pallet_high(),
            probe=probe | dict(along='v'),
            angle={
                r['id']: [float(r['out']), float(r['reach']), float(r['dia']) / 2]
                for r in rd(D / 'LongMill/inputs/heads.csv')
            },
            angle_nut=g.NUT,
            angle_axis=g.AXIS,
            angle_Z=round(g.PLANE + g.AXIS - g.NOSE - home['Z'], 3),
            **room,
        )
    pallet = {r['name']: float(r['value']) for r in rd(D / 'Mill/inputs/pallet.csv') if r['name'] in ('long', 'wide')}
    return dict(
        reach={q[0]: q[2] for q in g.cutters()},
        setter_Z={k: round(v, 3) for k, v in touch.items()},
        deck=g.DECK - 310.0,  # over the setter, program.py measure()
        spoil=g.SPOIL,
        # the corner of the pallet, from which plan.py counts, and not that of the largest blank (finding F214)
        corner_x=round(g.XP - pallet['long'] / 2 - g.XS - home['X'], 3),
        corner_y=round(g.YS + pallet['wide'] / 2 - g.YT - home['Y'], 3),
        probe=probe,
        **room,
    )


def apart(t):
    """While the arm of the mill stands at home, the store with its shelves and pallets keeps to one side of a plane and everything else to the other.
    So a cutter may work at any height of the shelves, also where the played list had another one."""
    B = Bodies(t)
    at = {a: float(q['home']) for a, q in B.A.items()}
    lift, rest = 9e9, -9e9
    wide = max(float(r['y']) for r in rd(D / t.cell / 'data/pieces.csv') if r['shape'] == 'pallet')
    swap = next(to(r['to'])['Y'] for r in t.moves if r['what'] == 'table to the store')
    store = next(float(r['by'].split()[1]) for r in t.moves if r['act'] == 'make' and r['piece'].startswith('pallet'))
    for n, g, a, b in B.box:
        if g == 'Lift':
            lift = min(lift, a[1])
    lift = min(lift, store - wide / 2)
    x = [(a[0], b[0]) for _, g, a, b in B.box if g == 'Lift']
    x = min(q[0] for q in x), max(q[1] for q in x)
    seen = set()
    for r in t.moves:
        at.update(to(r['to']))
        key = tuple(round(at[k], 2) for k in ('X', 'Z', 'Y', 'Disc', 'Arm', 'Clamp', 'Pallet'))
        if at['Arm'] or key in seen:
            continue
        seen.add(key)
        P = {g: B.pose(g, at) for g in {b[1] for b in B.box}}
        for _, g, a, b in B.box:
            if g in ('X', 'Z', 'Table', 'Disc', 'Arm', 'Clamp', 'Pallet'):
                R, q = P[g]
                m, e = R @ (a + b) / 2 + q, abs(R) @ (b - a) / 2
                if m[0] - e[0] < x[1] and m[0] + e[0] > x[0]:
                    rest = max(rest, m[1] + e[1])
        rest = max(rest, store - 250.0 + at['Pallet'] + at['Y'] - swap + wide / 2)
    if lift - rest < 5.0:
        t.wrong(
            f'the store and the rest are only {lift - rest:.1f} mm apart while the arm stands at home: every height of the shelves has to be played'
        )
    return ['Mill/Lift', 'Mill/Arm']


def busy(t):
    p = D / t.cell / 'data/busy.csv'
    return sorted({q for r in rd(p) for q in to(r['to'])}) if p.exists() else []


def metals(t):
    """Findings F154 and F156: between two metals nobody gets past the question and the switches of trays and bin, and the two motors of the bridge are watched."""
    if t.cell != 'LongMill':
        return
    codes = [f'{n} code {{{k}}}' for n in ('Tray 1', 'Tray 2', 'Tray 3', 'Tray 4', 'Bin') for k in ('code', 'other')]
    for what, orders in (('bed swept', ('prove',)), ('trays looked at', ('prove', 'guard'))):
        L = [r for r in t.steps if r['what'] == what]
        for do in orders:
            gone = [n for n in codes if not any(r['do'] == do and r['name'] == n and r['value'] == ('1' if '{code}' in n else '0') and not r['if'] for r in L)]  # fmt: skip
            if gone:
                t.wrong(
                    f'"{what}" does not {do} {gone[0]}: chips of the other metal could stay in the mill (finding F154)'
                )
        do = [r['do'] for r in L]
        if what == 'bed swept' and (do[:1] != ['ask'] or do[-1:] != ['swept'] or do.count('swept') != 1):
            t.wrong('"bed swept" has to ask a person first, then look at the switches, and only then count the bed as clean (finding F154)')  # fmt: skip
    if [r['do'] for r in t.steps if r['what'] == 'strips looked at'] != ['ask', 'raised']:
        t.wrong('"strips looked at" has to ask a person first and only then count the second strips as on or off (finding F211)')  # fmt: skip
    if not all(0 < float(r['apart'] or 9) <= 0.2 for r in t.how if r['axis'] == 'Y'):
        t.wrong('cells/axes.csv lets the two sides of the bridge differ by more than 0.2 mm (finding F156)')


def in_front(t, q, W):
    """Is a blank or a clamp too high for the front of the bed? longbed.py asks the same when the load begins, and there only the person at the bed is left to hear it."""
    own_ = C.defaultdict(list)
    for r in t.bed('bed_clamps'):
        x, y, wide, long, high, up = (float(r[k] or 0) for k in ('x', 'y', 'wide', 'long', 'high', 'up'))
        own_[f"load {r['load']}"] += [(r['what'], x, y, x + wide, y + long, high + up), *((f"a clamp of {r['what']}", *(float(v) for v in b.split(':'))) for b in (r['boxes'] or '').split())]  # fmt: skip
    for name, key, *_ in W:
        if longbed.of(q, key) != ['loading'] and int(key.split()[2]) in longbed.heights(q) and (why := longbed.too_near(q, key, own_[name])):  # fmt: skip
            t.wrong(f'{name}: {why}')


def build(t):
    metals(t)
    u = axes(t)
    for r in t.how:
        u.setdefault(r['unit'], {})
    if t.cell == 'Motors':
        u = dict(hall={}, **u)
        u |= dict(coat=u.get('coat', {}), cool={})
    sig = signals(t)
    screws(t)
    rooms(t)
    lists = played(t, u)
    W = work(t, u)
    if getattr(t, 'more', None):
        lists |= {k: v for k, v in played(t, u, [r for L in t.more.values() for r in L]).items()}
    first = {r['motor'] for r in t.moves}
    plans, bars = turned(t)
    inside(t, u, lists | bars | {f'way home {pat}': [[0, '', '', to_]] for pat, to_ in links(t)})
    if t.cell == 'LongMill':
        in_front(t, dict(played=sorted(first), lists=lists), W)
    return dict(
        cell=t.cell,
        units=u,
        signals=sig,
        heaters=heaters(t),
        values=t.values
        | (mill(t) | dict(apart=apart(t)) if t.cell == 'Mill' else mill(t) if t.cell == 'LongMill' else {}),
        coil=next((r['name'] for r in t.steps if r['do'] == 'coil'), ''),
        rules=rules(t, sig, u, {k: v for k, v in lists.items() if k in first} | bars | {'way home': [[0, 'home', 'way home', to, ''] for _, to in links(t)]}),  # fmt: skip
        links=links(t),
        **(dict(second=own('Axis', 'lists').SECOND, fixed=fixed()) if t.cell == 'Axis' else {}),
        played=sorted(first),
        lists=lists,
        work=W,
        **plans,
        **(dict(stand=stand(t), sizes=sizes(t)) if t.cell == 'Gauge' else {}),
        **(dict(cools=cools(t), hots=cools(t, 'hot_s')) if t.cell == 'Motors' else {}),
    )


def bench(t, q):
    """What only cellbench.py needs: how far each axis may go alone, and the height at which the axes with springs touch."""
    import alone

    name = {n.split('/')[1]: n for u in q['units'].values() for n in u}
    far, high = alone.ranges(t.cell), alone.block(t.cell)
    presses = {r['name']: next(k for L in q['lists'].values() for m in L if m[2].split(': ')[-1] == r['what'] for k in m[3]) for r in q['rules'] if r['do'] == 'press'}  # fmt: skip
    for n in presses.values():
        if n.split('/')[1] not in high:
            t.wrong(f'{n}: alone.py does not know what this axis presses with')
    if t.top and {high.get('Press Z')} != t.top:
        t.wrong(f"the drawing has {high['Press Z']} mm under the hot plate, the moves say {t.top}")
    card = {}
    if (
        t.cell == 'Axis'
    ):  # the card from which the camera learns where it stands: its moves were played like those of a tray
        L = own('Axis', 'lists')
        r = next(r for r in rd(D / 'Axis/data/trays.csv') if r['template'] == 'card')
        if r['places'] != '1 and 2' or r['sign'] != L.sign(L.card_()):
            t.wrong('the card of the camera was not played as it is now: run design/Axis/src/lists.py --play')
        A = {a['axis']: float(a['home']) for a in t.axes}
        card = dict(
            card=[
                [m['what'], {name[n]: z(v - A[n]) for n, v in to(m['to']).items() if n in name}]
                for m in L.card_().rows
                if m['to']
            ]
        )
    return dict(
        **card,
        alone={name[n]: v[:2] for n, v in far.items() if n in name},  # the coil of the strip turns by hand
        block={k: [n, high.get(n.split('/')[1], 0.0)] for k, n in presses.items()},
    )


def text(q):
    """One line for each entry, so that a change shows as a small difference."""
    f = io.StringIO()
    d = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))
    f.write('{\n')
    for i, (k, v) in enumerate(q.items()):
        f.write(f'{d(k)}:')
        if isinstance(v, dict):
            f.write('{\n' + ',\n'.join(f'{d(a)}:{d(b)}' for a, b in v.items()) + '\n}')
        elif isinstance(v, list) and k != 'played':
            f.write('[\n' + ',\n'.join(d(a) for a in v) + '\n]')
        else:
            f.write(d(v))
        f.write(',\n' if i + 1 < len(q) else '\n')
    f.write('}\n')
    return f.getvalue()


def test():
    """Mistakes in the tables, one after the other. Each has to be named."""
    row = lambda L, **k: next(r for r in L if all(r[a] == b for a, b in k.items()))
    drop = lambda L, **k: L.remove(row(L, **k))
    drive = next(r['tray'] for r in rd(D / 'Axis/data/loads.csv') if r['tray'].startswith('screw drive'))

    def halved_(t, change=None):
        """A load of the long mill with the second half of a bar, and the program of this bar. change: another place of it."""
        for r in t.bed('loads_of_the_bed'):
            P = [q.partition('@') for q in r['programs'].split('|')]
            for i, (a, _, at) in enumerate(P):
                if longbed.half(at) == 2:
                    if change:
                        r['programs'] = '|'.join('@'.join((p, change(q) if k == i else q)) for k, (p, _, q) in enumerate(P))  # fmt: skip
                    return r, a
        raise StopIteration('no bar comes twice')

    F = [
        ('a signal gets another name in the wiring', 'Gauge', lambda t: row(t.channels, device='Suction switch').update(device='Air switch')),
        ('the wire list has caught up with coming.csv', 'Motors', lambda t: t.coming.append(dict(t.listed[0]))),
        ('the ball may be pushed farther than its star stands', 'Gauge', lambda t: row(t.steps, do='touch', name='Probe body').update(high='1.2')),
        ('the signal of the probe allows too much', 'Gauge', lambda t: row(t.signals, signal='Probe body').update(high='1.2')),
        ('a part comes to the ball faster than it can stop', 'Gauge', lambda t: next(r for r in t.steps if r['do'] == 'feed' and r['station'] == 'probe').update(value='20')),
        ('nobody slows a part before the ball', 'Gauge', lambda t: t.steps.remove(next(r for r in t.steps if r['do'] == 'feed' and r['station'] == 'probe'))),
        ('a glass scale without an axis', 'Gauge', lambda t: row(t.signals, signal='Y scale').update(axis='')),
        ('nobody takes the zero of the glass scales', 'Gauge', lambda t: drop(t.steps, do='scales')),
        ('a rule for a list that does not exist', 'Gauge', lambda t: row(t.steps, do='ring').update(job='bowl with .*')),
        ('the cutter may go farther aside than its ways are free', 'Gauge', lambda t: row(t.how, axis='X').update(creep='0.3')),
        ('the arm may go farther up than its ways are free', 'Gauge', lambda t: row(t.how, axis='Z').update(creep='0.3')),
        ('the hand counts from another place', 'Gauge', lambda t: row(t.axes, axis='Y').update(home='5')),
        ('a rule for a unit that does not exist', 'Gauge', lambda t: row(t.steps, do='ring').update(unit='Gouge')),
        ('two devices on one channel', 'Motors', lambda t: row(t.channels, device='Join spring switch').update({k: row(t.channels, device='Press spring switch')[k] for k in ('module', 'channel')})),
        ('an output is wired where an input should be', 'Mill', lambda t: row(t.channels, device='Tool setter').update(kind='do')),
        ('a channel that nobody uses and nobody explains', 'Lathe', lambda t: drop(t.left, channel='Touch probe')),
        ('a reason for a channel that is not there', 'Gauge', lambda t: row(t.left, channel='Camera').update(channel='Kamera')),
        ('nobody drives an axis', 'Mill', lambda t: drop(t.how, axis='Lift')),
        ('an axis of another cell', 'Gauge', lambda t: t.how.append(row(t.how, axis='X') | dict(axis='Turret'))),
        ('no motor for an axis', 'Lathe', lambda t: [t.devices.remove(d) for d in [d for d in t.devices if d['axis'] == 'B']]),
        ('the home switch of an axis is missing', 'Motors', lambda t: drop(t.devices, axis='Cut X', kind='home switch')),
        ('a proof that does not exist', 'Gauge', lambda t: row(t.signals, signal='Fan run').update(proof='Fan spins')),
        ('a rule for a signal that does not exist', 'Motors', lambda t: row(t.steps, name='Strip sensor', do='prove').update(name='Sheet sensor')),
        ('a rule for a step that nobody played', 'Gauge', lambda t: row(t.steps, what='pads close', do='squeeze').update(what='pads shut')),
        ('a rule for an axis that does not exist', 'Gauge', lambda t: row(t.steps, axis='Grip', do='squeeze').update(axis='Gripper')),
        ('a signal that no rule looks at', 'Lathe', lambda t: [t.steps.remove(r) for r in [r for r in t.steps if r['name'] == 'Coolant level']]),
        ('the laser set to 500 W', 'Motors', lambda t: t.values.update(laser_W=500.0)),
        ('the resistor of the laser changed', 'Motors', lambda t: row(t.devices, name='Laser limit resistor').update(note=row(t.devices, name='Laser limit resistor')['note'].replace('3.74 V', '5.6 V'))),
        ('the resistor of the laser left out', 'Motors', lambda t: drop(t.devices, name='Laser limit resistor')),
        ('the resistor of the wire brake left out', 'Motors', lambda t: drop(t.devices, name='Wire limit resistor')),
        ('another resistor for the wire brake', 'Motors', lambda t: row(t.devices, name='Wire limit resistor').update(item='resistor 3.9 ohm 5 W')),
        ('the resistor of the wire brake bridged', 'Motors', lambda t: row(t.wires, from_device='Wire limit resistor').update(from_device='Wire brake drive', from_terminal='coil +')),
        ('the resistor of a speed signal left out', 'Gauge', lambda t: [x.update(use='speed') for x in t.wires if x['from_device'] == 'M4']),
        ('a turned part with another feed than the one that was checked', 'Lathe', lambda t: next(iter(t.turned['lists'].values()))['sides'][0]['ops'][0].update(feed=9.0)),
        ('a turned part whose list is missing', 'Lathe', lambda t: t.turned['lists'].pop(next(iter(t.turned['lists'])))),
        ('a cable that is too short for a turned part', 'Lathe', lambda t: row(t.loops, axis='X').update(low='-40.0')),
        ('a cable that is too short for the way home', 'Gauge', lambda t: row(t.loops, axis='X').update(low='-300.0')),
        ('a cable on an axis that does not exist', 'Mill', lambda t: row(t.loops, axis='X').update(axis='XX')),
        ('nobody is asked whether the bed is clean', 'LongMill', lambda t: t.steps.remove(row(t.steps, what='bed swept', do='ask'))),
        ('the bed counts as clean before the switches are read', 'LongMill', lambda t: t.steps.insert(0, t.steps.pop(t.steps.index(row(t.steps, do='swept'))))),
        ('nobody looks whether the tray for the other metal is out', 'LongMill', lambda t: t.steps.remove(row(t.steps, what='trays looked at', do='guard', name='Tray 3 code {other}'))),
        ('the bin is only looked at for one metal', 'LongMill', lambda t: row(t.steps, what='bed swept', name='Bin code {code}').update({'if': 'steel'})),
        ('nobody is asked about the second strips', 'LongMill', lambda t: t.steps.remove(row(t.steps, what='strips looked at', do='ask'))),
        ('the two sides of the bridge may differ by 1 mm', 'LongMill', lambda t: row(t.how, axis='Y').update(apart='1')),
        ('a tray switch of the long mill without its wire', 'LongMill', lambda t: drop(t.channels, device='Tray 2 code 1')),
        ('a vice on the bed', 'LongMill', lambda t: t.bed('bed_clamps')[0].update(held='vice')),
        ('the tables do not agree about the second strips', 'LongMill', lambda t: row(t.bed('loads_of_the_bed'), stands='end').update(up='0')),
        ('a pallet stands lower than its blanks need', 'LongMill', lambda t: next(r for r in t.bed('bed_clamps') if r['what'].startswith('pallet ')).update(high='1')),
        ('a pallet lies 20 mm beside the place that the load has for its blanks', 'LongMill', lambda t: (r := next(r for r in t.bed('bed_clamps') if r['what'].startswith('pallet '))).update(x=str(float(r['x']) + 20))),
        ('a blank of more than 120 mm at the front of the bed', 'LongMill', lambda t: next(r for r in t.bed('bed_clamps') if float(r['high']) + float(r['up'] or 0) > 121).update(y='0')),
        ('a program that nobody has read', 'LongMill', lambda t: drop(t.bed('room'), program=halved_(t)[1])),
        ('a long bar comes in one piece', 'LongMill', lambda t: halved_(t, lambda at: at.rsplit(',', 1)[0])),
        ('a half without a hole is loaded', 'LongMill', lambda t: row(t.bed('halves'), program=halved_(t)[1], half='2').update(holes='0', blocks='')),
        ('two units in one step', 'Motors', lambda t: next(r for r in t.moves if r['to'].startswith('Press Z')).update(to='Press Z=5;Grind Z=5')),
        ('a list that moves an unknown axis', 'Gauge', lambda t: t.moves[-1].update(to='Q=5')),
        ('a fifth move at the rack of bits', 'Axis', lambda t: trays(t, [(*q, [r | dict(what=r['what'].replace('bit out of its latch', 'bit lifted away')) for r in rows], more) for *q, rows, more in _trays()])),
        ('a tray that nobody has played', 'Axis', lambda t: trays(t, [(n, n != 'rack 84 mm', *q) for n, _, *q in _trays()])),
        ('a tray that was changed after it was played', 'Axis', lambda t: trays(t, [(n, p, n != 'rack 84 mm', *q) for n, p, _, *q in _trays()])),
        ('a screw without its torque', 'Axis', lambda t: next(q for q in t.more_rows['rack 84 mm'].values() if 'nm' in q).pop('nm')),
        ('a hole that no picture shows', 'Axis', lambda t: next(q for q in t.more_rows['rack 84 mm'].values() if 'see' in q)['see'].clear()),
        ('a run-in that goes further than its tray has room for', 'Axis', lambda t: next(q['run'] for q in t.more_rows[drive].values() if 'run' in q)['room'].__setitem__(1, 8.0)),
        ('a run-in whose list says nothing about its room', 'Axis', lambda t: [q.pop('run', 0) for q in t.more_rows[drive].values()]),
        ('an axis with a longer stroke than its tray', 'Axis', lambda t: [q['run'].update(stroke=5.0) for q in t.more_rows[drive].values() if 'run' in q]),
        ('a tray that is not in the list of trays', 'Axis', lambda t: t.more_rows.pop(drive)),
        ('a torque ring that no rule looks at', 'Axis', lambda t: [t.signals.append(dict(row(t.signals, signal='Upright torque ring'), signal='Third torque ring'))]),
        ('the axis cell without the rule for its bearings', 'Axis', lambda t: [t.steps.remove(q) for q in [q for q in t.steps if q['name'] == 'Y load']]),
    ]  # fmt: skip
    miss = []
    for name, c, f in F:
        t = Tables(c)
        f(t)
        try:
            build(t)
        except (KeyError, ValueError, StopIteration, TypeError) as e:
            t.said.append(f'{type(e).__name__} {e}')  # it stops, so nothing wrong is written
        t.said or miss.append(name)
        if '-v' in sys.argv:
            print(f'{name}: {t.said[:1]}')
    G = [  # the cables that --ways looks at, while all axes stand at home
        ('a cable with a longer bend', 'Gauge', 'Loop of X', lambda w: [*w[:4], str(float(w[4]) + 300), w[5]]),
        (
            'a cable round an axis 100 mm nearer to its motor',
            'Lathe',
            'Loop of B',
            lambda w: [*w[:5], str(float(w[5]) + 100), w[6]],
        ),
    ]
    for name, c, loop, f in G:
        t = Tables(c)
        home = {a['axis']: float(a['home']) for a in t.axes}
        sound = cable.Look(c, t.loops).hits(home)
        r = row(t.loops, loop=loop)
        r['shape'] = ' '.join(f(r['shape'].split()))
        if sound or not cable.Look(c, t.loops).hits(home):
            miss.append(name)
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / 'signals.csv'
        p.write_text(
            'signal,say,say_off\nSpindle water,No water flows, look at the hoses,It shows flow\n', encoding='utf-8'
        )
        try:
            rd(p)
            miss.append('a sentence with a comma and without quotes')
        except ValueError:
            pass
    many = len(F) + len(G) + 1
    print(f'build_cells.py: {many - len(miss)} of {many} planted mistakes noticed', *miss)
    return 1 if miss else 0


def main():
    if '--test' in sys.argv:
        return test()
    bad = []
    for c in CELLS:
        t = Tables(c)
        q = build(t)
        q |= bench(t, q)
        s = text(q)
        bad += t.said
        p = H / 'cells' / f'{c}.json'
        if '--check' in sys.argv:
            if not p.exists() or p.read_text(encoding='utf-8') != s:
                bad.append(f'cells/{c}.json is old: python build_cells.py')
            if t.guessed:
                print(
                    f'note: the minutes of {len({*t.guessed})} trays are only counted, not simulated: python simaxis.py --minutes, then python build_cells.py'
                )
        elif not t.said:
            p.write_text(s, encoding='utf-8', newline='\n')
            print(f'cells/{c}.json {len(s) / 1000:.0f} kB')
        if '--ways' in sys.argv and t.links:
            bad += [f'{c}: the way home touches: {h}' for h in try_links(t)]
        if '--ways' in sys.argv and t.loops:
            bad += [f'{c}: a cable touches: {h}' for h in try_loops(t, q)]
    print(*(bad or ['build_cells.py: all fine']), sep='\n')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
