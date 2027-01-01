"""Every electric device of the four cells, with its drive or module channel, its signals and what it does in a stop.

Reads data/parts.csv, shapes.csv and axes.csv of each cell, and three tables that people may change:
inputs/cell_items.csv (what a bought part needs), inputs/cell_added.csv (what the drawings do not have yet) and inputs/cell_prices.csv.
Called by cellwires.py, which writes design/<cell>/electrical/devices.csv and channels.csv.

A bought part that no table knows stops the script: a new part must not lose its wire without anybody seeing it.
"""

import collections as C
import csv
import pathlib
import re

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))

# bought parts that never have a wire
DEAD = re.compile(
    r'(strip coil|feed rolls|straightener|belt|coupling|ball screw|own screw|screw \d|bearing|rail |block |nut |porous|powder|ceramic|grinding wheel|wire spool|wire guide'
    r'|planetary|bit$|syringe|PTFE foil|pulley|crossed roller|air pump head|air tank|levelling|tie rod|magnet$|disc springs|suction nozzle|worm|tool clip|radiator|rubber foot'
    r'|collet|bronze|shaft|boring|drill|fixed centre|diamond|pump head|coolant filter|cone cutter|nylon brush|hose|silencer|strip$|polycarbonate|C45|needle|lead screw|check valve|shut-off valve'
    r'|small buffer|air buffer|drive 48 V 40 A|bar with|knob|hatch$|hatch without'
    r'|beam bender|collimator|beam delivery|safety valve|drain valve|aluminium pipe'
    r'|retaining ring|slip ring|strap loop|dowel pin|press-in stud|air inlet set|seal air set|shuttle valve|ceramic wire eye|air branch|hatch sheet|hatch hinge|lock key|bridge board|spring contact$|guard lock body|radius actuator|coded magnet$|parallel pin|brass screws|claw set|box 400x300x120$|test lead set$'
    r'|cable chain|rubber pad|hard washer|wide washer|washer M\d|shim ring|plain bush|spring plunger|die spring|compression spring|felt |foam strip |sealing strip '
    r'|bevel gears|bevel wheel|rubber buffer|O-ring|pad board|bit holder|idler |of the probe$|strain gauges$|stylus|card C1$|board spacer|terminal rail$'
    r'|^(grille|outlet) of the [MV]\d|micro switch$|pane \d|set screw|blind rivet|rivet nut|magnet \d|screw M\d|band clip|brass insert|clinch stud|^S275$|^PETG$)',
    re.I,
)
STEP = {  # motor: current at 48 V in the winding, ohm of both windings, W of iron at 1,000 rpm, all from Motors/data/made.csv
    'M42': 'CS-42S',
    'M42B': 'CS-42',
    'M42P': 'CS-42P',
    'M57': 'CS-57S',
    'M57B': 'CS-57',
    'M20': 'CS-20H',
}
BRAKE_W = 6.0  # one brake of 24 V, as in electrical.py
OWNER = {  # motors that have another name than their axis
    'Motors': {
        'Feed motor': 'Cut feed',
        'Stacker motor': 'Stacker turn',
        'Door motor': 'Door',
        'Grind table motor': 'Grind C',
        'Spindle motor': 'Grind spindle',
        'Wind table motor': 'Wind C',
        'Join table motor': 'Join C',
        'Driver motor': 'Join driver',
        'Load motor': 'Test load',
        'Contact drive': 'Test contacts',
        'Runner motor': 'Runner X',
        'Shoulder motor': 'Runner arm',
        'Wrist motor': 'Runner wrist',
        'Hand drive': 'Runner finger 1',
    },
    'Mill': {},
    'Lathe': {'Work motor': 'C', 'Tilt motor': 'B'},
    'Gauge': {'Wrist motor': 'C', 'Turner motor': 'Turn'},
    'Axis': {
        'Gripper lift motor': 'Gripper',
        'Upright lift motor': 'Upright',
        'Upright motor': 'Upright turn',
        'Side lift motor': 'Side',
        'Side motor': 'Side turn',
        'Probe actuator': 'Probe',
        'Hook actuator': 'Hook',
    },
    'LongMill': {'Y motor left': 'Y', 'Y motor right': 'Y'},
}
NO_AXIS = re.compile(
    r'(Spindle|Suction|Cutter|Brush|Air pump|Pump) motor|Cutter drive|fan$|(Water|Coolant|Air) pump( \d)?$', re.I
)
# axes that may run against nothing: they need no home place
ENDLESS = {'Motors': {'Cut feed', 'Test load', 'Join driver', 'Grind spindle'}, 'Lathe': {'C'}, 'Axis': {'Upright turn', 'Side turn'}}  # fmt: skip
# motors that a person plugs in, with their encoder, brake and home switch: the axis that is tested
PLUGGED = re.compile(r'Tray motor \d')
MODULE = {  # kind of signal: module, first channel, number of channels. The same modules as on the rails of the line, see electrical.py
    'di': (('DIO8', 1, 8), ('RL8', 9, 8)),
    'do': (('DIO8', 9, 8),),
    'rl': (('RL8', 1, 8),),
    'ai': (('AI8', 1, 8),),
    'av': (('AI8', 1, 8),),  # sends volts. It gets a module of its own, whose inputs are set to 0 to 5 V
    'ao': (('AO8', 1, 8),),
    'br': (('LC3', 1, 4),),
    'tc': (('TC1', 1, 1),),
    'can': (('CAN', 1, 8),),
    'usb': (('USB', 1, 4),),
    'ser': (('BUS', 1, 8),),
    'own': (('IB', 1, 16),),
    'enc': (('IB', 1, 16),),
    'ttl': (('ENC2', 1, 2),),
}
IN = {'di', 'ai', 'av', 'br', 'tc', 'usb', 'own', 'enc', 'ttl', 'ser'}


def number(x):
    return float(x) if x else 0.0


WALLS = ('West wall', 'East wall', 'Back wall', 'Front wall', 'Feed side wall', 'Press side wall', 'Door frame', 'Roof')


class Cell:
    def __init__(s, name):
        s.name = name
        s.parts = rd(f'{name}/data/parts.csv')
        s.axes = {a['axis']: a for a in rd(f'{name}/data/axes.csv')}
        s.at = {}
        box = {}
        for r in rd(f'{name}/data/shapes.csv'):
            if r['what'] != 'add':
                continue
            if r['name'] in box and r['name'] in WALLS:
                continue  # the folded edges reach into the box, the wall stands where its sheet stands
            lo, hi = box.setdefault(r['name'], ([9e9] * 3, [-9e9] * 3))
            for i, k in enumerate('xyz'):
                lo[i] = min(lo[i], float(r[k + '0']))
                hi[i] = max(hi[i], float(r[k + '1']))
        s.box = box
        for n, (lo, hi) in box.items():
            s.at[n] = tuple((a + b) / 2 for a, b in zip(lo, hi))
        s.devices, s.modules, s.channels = [], [], []

    def place(s, near):
        """Middle of the first part whose name begins like this, or a point 'at x y z' for a device that stands on another cell."""
        if near.startswith('at '):
            return tuple(float(v) for v in near.split()[1:])
        for n, p in s.at.items():
            if n == near or n.startswith(near):
                return p
        return None


def motor_axis(cell, part):
    n = part['name']
    own = OWNER.get(cell.name, {})
    if n in own:
        return own[n]
    base = re.sub(r' (motor|lift|drive)( \d+)?$', '', n)
    for a in (n, base):
        if a in cell.axes:
            return a
    if NO_AXIS.search(n):
        return ''
    raise SystemExit(
        f'{cell.name}: the motor "{n}" belongs to no axis of data/axes.csv. Name its axis in celldevices.py'
    )


def rows(cell):
    """[(name, item row or added row, part or None, axis)]"""
    items = rd('inputs/cell_items.csv')
    added = [r for r in rd('inputs/cell_added.csv') if r['cell'] in ('*', cell.name)]
    # a line of the cell itself takes the place of the line for all cells, and the kind none says that this cell has no such device
    mine = {r['name'] for r in added if r['cell'] != '*'}
    added = [r for r in added if r['kind'] != 'none' and (r['cell'] != '*' or r['name'] not in mine)]
    known = {p['name'] for p in cell.parts}
    out, strange, drawn = [], [], {}
    for p in cell.parts:
        named = [i for i in items if i['match'].startswith('name:') and re.fullmatch(i['match'][5:], p['name'])]
        if p['make'] != 'buy' and not named:  # a sensor of our own is known by its body
            continue
        if drawn_home(cell, p['name']):  # comes with its motor
            continue
        own = [r for r in added if r['name'] == p['name']]
        hit = named or [
            i for i in items if not i['match'].startswith('name:') and re.fullmatch(i['match'], p['material'])
        ]
        if own and own[0]['kind'] == 'limit':  # it keeps the place of its row, so that a new switch moves no channel
            drawn[p['name']] = p
            continue
        if own:  # the drawings have it now
            out.append((p['name'], own[0], p, own[0]['axis']))
            continue
        if not hit:
            if not DEAD.search(p['material']):
                strange.append(f"{p['name']} ({p['material']})")
            continue
        for i in hit:
            axis = (
                motor_axis(cell, p)
                if i['kind'] in ('motor', 'fan', 'pump') and re.match(r'[MA]\d\d', p['material'])
                else ''
            )
            out.append((f"{p['name']} {i['suffix']}".strip(), i, p, axis))
    if strange:
        raise SystemExit(
            f'{cell.name}: bought parts that no table knows: {", ".join(strange)}. Say in design/inputs/cell_items.csv what they need, or in celldevices.py that they have no wire'
        )
    for r in added:
        if r['name'] not in known or r['name'] in drawn:
            out.append((r['name'], r, drawn.get(r['name']), r['axis']))
    return out


def drawn_home(cell, name):
    """The sensor of a home place that the drawings of the cell have as a part."""
    return name.endswith(' home') and name[:-5] in cell.axes and any(p['name'] == name for p in cell.parts)


def lock_body(cell, r, name):
    """The lock of a hatch stands on the housing, so its cable ends at the drawn body and not at the hatch that a person swings."""
    if r['kind'] == 'lock':
        for n in (name, name.replace(' hatch lock', ' lock'), re.sub(r'^Hatch( \d)? lock$', r'Hatch lock\1', name)):
            if n in cell.box:
                return n
    return name


def step_watts(axis, motor, moved):
    """Electric power of a step motor at work: both windings, iron at its speed, and the work at the load. An estimate."""
    m = next(r for r in rd('Motors/data/made.csv') if r['motor'] == STEP[motor] and 'usual' in r['source'])
    copper = 2 * float(m['amps']) ** 2 * float(m['ohm'])
    if not axis:
        return copper + 10.0
    speed, per, gear = float(axis['speed']), float(axis['per_turn']) or 1.0, float(axis['gear'] or 1)
    rpm = speed / per * 60  # per_turn is the way of the axis for one turn of the motor
    iron = float(m['iron_W_krpm']) * min(rpm, 3000) / 1000
    if axis['kind'] == 'slide':
        up = abs(float(axis['way'].split()[2])) * 9.81
        work = moved * (up + float(axis['accel']) / 1000) * speed / 1000 / float(axis['eff'] or 1)
    else:
        work = 5.0
    return copper + iron + work


def build(name):
    cell = Cell(name)
    prices = {r['item']: r for r in rd('inputs/cell_prices.csv')}
    todo = rows(cell)
    # drives: an axis that can fall gets a bought drive (F140, F173), all others our D4. Both have four channels, the same plugs and the same objects
    motors = [t for t in todo if t[1]['signals'] == 'step']
    hang = [t for t in motors if t[3] and cell.axes[t[3]]['brake'] == 'yes']
    level = [t for t in motors if t not in hang]
    level.sort(key=lambda t: t[0])
    bought = -(-len(hang) // 4)
    # only the D4 tells its torque, so a motor whose force the program wants to see does not fill up a bought drive
    force = {r['signal'].removesuffix(' current') for r in rd('Control/cells/signals.csv') if r['cell'] == name and r['kind'] == 'current'}  # fmt: skip
    free, fill = 4 * bought - len(hang), []
    for t in level:  # two motors of one axis stay together: two kinds of drives would not follow alike
        pair = [q for q in level if t[3] and q[3] == t[3]]
        if t[0] not in force and t not in fill and len(pair) <= free - len(fill):
            fill += pair
    unit = {}
    for n, t in enumerate(hang + fill):
        unit[t[0]] = (f'U{n // 4 + 1}', n % 4 + 1, 'CL57E-4A')
    for n, t in enumerate(t for t in level if t not in fill):
        unit[t[0]] = (f'U{bought + n // 4 + 1}', n % 4 + 1, 'D4')
    drives = C.OrderedDict((u, k) for u, _, k in unit.values())
    extra = len(drives)
    mods = []
    D = []

    def chan(kind, text, device):
        volts, kind = kind == 'av', 'ai' if kind == 'av' else kind
        for i, m in enumerate(mods):
            if m['volts'] != volts:
                continue
            for typ, first, n in MODULE[kind]:
                if m['type'] == typ:
                    k = next((c for c in range(first, first + n) if c not in m['used']), None)
                    if k:
                        m['used'][k] = (device, kind, text)
                        return f'M{i + 1} {typ} {k}'
        typ, first, n = MODULE[kind][0]
        mods.append(dict(type=typ, used={first: (device, kind, text)}, volts=volts))
        return f'M{len(mods)} {typ} {first}'

    def add(**k):
        base = dict.fromkeys(HEAD, '')
        base.update(k)
        D.append(base)
        return base

    relays = []
    used_motors = C.Counter(t[3] for t in todo if t[1]['kind'] == 'motor' and t[3])
    for name_, r, part, axis in todo:
        price = prices.get(r.get('item', ''))
        # what the parts list pays for is not bought here again. The drawn body of a device from cell_added.csv mostly has no price there, then it still counts here
        counted = part and ('near' not in r or float(part['usd'] or 0) > 0)
        d = dict(
            name=name_,
            kind=r['kind'],
            axis=axis,
            volts=r['volts'],
            watts=r['watts'],
            amps=r['amps'],
            safe_state=r['safe_state'],
            safety=r['safety'],
            part=part['name'] if part else '',
            note=r.get('why') or r.get('basis', ''),
            added='' if counted else 'yes',
            item=r.get('item') or (part['material'] if part else ''),
            part_number=price['part_number'] if price and not counted else '',
            usd=price['usd'] if price and not counted else '',
            price_basis=price['basis'] if price and not counted else '',
            near=r.get('near', '') or lock_body(cell, r, name_),
        )
        s = r['signals']
        if s == 'step':
            u, c, kind = unit[name_]
            m = part['material'] if part else r['item'] if r['item'] in STEP else 'M42P'
            made = next(x for x in rd('Motors/data/made.csv') if x['motor'] == STEP[m] and 'usual' in x['source'])
            ax = cell.axes.get(axis)
            d.update(
                amps=made['amps'],
                watts=round(step_watts(ax, m, number(ax['moved_kg']) if ax else 0)),
                driven_by=f'{u}.{c} {kind}',
                signal='EtherCAT: wanted place and enable, out; actual place, current and status, in. '
                + (('degrees' if ax['kind'] == 'turn' else 'mm') if ax else 'turns'),
            )
            if ax and ax['brake'] == 'yes':
                d['safe_state'] = 'no current, the brake holds'
                d['note'] = 'can fall: bought drive only until F140 and F173 have passed on a bench. ' + d['note']
            add(**d)
            if name_ != 'Motor under test':  # it is only tried without its encoder
                add(**{**d, 'name': name_ + ' encoder', 'kind': 'encoder', 'volts': 5, 'watts': 0.3, 'amps': 0.06, 'signal': 'A and B to the drive', 'safe_state': '', 'note': 'inside the motor, in its cable', 'item': 'in the motor', 'part_number': '', 'usd': '', 'price_basis': ''})  # fmt: skip
            if ax and ax['brake'] == 'yes' or PLUGGED.fullmatch(name_):
                add(**{**d, 'name': name_ + ' brake', 'kind': 'brake', 'volts': 24, 'watts': BRAKE_W, 'amps': BRAKE_W / 24, 'driven_by': f'{u}.{c} {kind} brake', 'signal': 'opens with the enable of the drive, out', 'safe_state': 'shut by a spring without current', 'safety': 'yes', 'note': 'its 24 V goes through both contactors of the cell', 'item': 'in the motor'})  # fmt: skip
            if PLUGGED.fullmatch(
                name_
            ):  # with three wires, so that a sensor without contact works as well as a lever switch
                add(name=name_.replace('motor', 'home'), kind='home switch', volts=24, watts=0.3, amps=0.013, driven_by=f'{u}.{c} {kind} home', signal='24 V at the home place, in, read by the drive', safety='no', added='yes', near=d['near'], note='belongs to the axis in the tray')  # fmt: skip
                continue
            last = [t[0] for t in motors if t[3] == axis]
            if ax and axis not in ENDLESS.get(name, ()):
                turn = ax['kind'] == 'turn' or drawn_home(cell, axis + ' home')
                it = 'inductive sensor PR08-2DP' if turn else 'micro switch SS-01GL'
                p = prices[it]
                add(name=axis + ' home' + (f' {last.index(name_) + 1}' if len(last) > 1 else ''), kind='home switch', axis=axis, volts=24, watts=0.3 if turn else 0, amps=0.013 if turn else 0.01,
                    driven_by=f'{u}.{c} {kind} home', signal='24 V at the home place, in, read by the drive', safety='no', added='yes', item=it, part_number=p['part_number'], usd=p['usd'], price_basis=p['basis'], near=axis + ' home' if drawn_home(cell, axis + ' home') else name_,
                    note='turning axis: a sensor without contact' if ax['kind'] == 'turn' else 'the drawn sensor without contact' if turn else 'lever switch at one end of the slide')  # fmt: skip
            continue
        if s == 'servo':
            extra += 1
            d.update(
                driven_by=f'U{extra} A6-EC servo drive',
                signal='EtherCAT: wanted speed, out; speed and status, in. 1/min',
            )
            drives[f'U{extra}'] = 'A6-EC servo drive'
        elif s == 'fast':
            if d['kind'] == 'motor':
                extra += 1
                kind = 'ODrive Pro' if '60S' in d['item'] else 'ODrive S1'
                drives[f'U{extra}'] = kind
                d.update(
                    driven_by=f'U{extra} {kind}, {chan("can", "speed", name_)}',
                    signal='CAN: wanted speed or place, out; speed, current, fault, in. turns/s',
                )
                most = next((r['supply_A'] for r in rd('Control/cells/can.csv') if (r['cell'], r['device']) == (name, name_)), '')  # fmt: skip
                if most:
                    d['watts'] = round(48 * float(most))
                    d['note'] = f'{d["note"]} Here the drive is set to take {most} A from its supply at most, supply_A in Control/cells/can.csv'  # fmt: skip
            else:
                d.update(driven_by='drive of the motor beside it', signal='angle to the drive')
        elif s == 'heater':
            d.update(driven_by='electronic relay of its zone', signal='see its zone')
        elif s in ('safety', 'lock', 'switched', 'mains', 'heatsafe'):
            d.update(
                driven_by={
                    'switched': '24 V behind both contactors of the cell',
                    'mains': 'behind the laser contactors',
                    'heatsafe': 'limits of the temperature',
                }.get(s, 'safety controller'),
                signal='see logic.csv and wires.csv' if s in ('safety', 'lock') else 'none',
            )
        elif s in ('none', ''):
            d.update(driven_by='', signal='')
        else:
            put, text = [], []
            for q in s.split(';'):
                k, t = q.split(':', 1)
                put.append(chan(k, t, name_))
                text.append(f'{t}, {"in" if k in IN else "out"} ({put[-1]})')
            d.update(driven_by=', '.join(put), signal='; '.join(text))
        small = next((v for k, v in SMALL.items() if d['item'].startswith(k)), None)
        if (
            d['item'].startswith('M36') and cell.name not in BOUGHT
        ):  # its own board M36 sits on its back: a relay gives it 24 V, and nothing else is needed
            small = None
            relays.append(name_)
            d['driven_by'] = f'KM relay {len(relays)}, ' + d['driven_by']
        if small:
            d['driven_by'] = f'{name_} drive, ' + d['driven_by']
        add(**d)
        if small:
            q = prices[small]
            add(name=f'{name_} drive', kind='drive', axis=axis, volts=24, watts=1 if d['kind'] == 'brake' else 3, amps='', signal='see the brake' if d['kind'] == 'brake' else 'see its motor', safe_state='no current', safety='no', added='yes', item=q['item'], part_number=q['part_number'], usd=q['usd'], price_basis=q['basis'], near='control', note=f'keeps the current at what the program asks, also when the coil of the {name_.lower()} gets warm' if d['kind'] == 'brake' else 'inputs/more.csv of the gauge cell counts two of them for cutter and brush' if name == 'Gauge' else 'the price of the motor is material only')  # fmt: skip
    missing = (
        {a for a, v in cell.axes.items() if v['motor'] != 'none'} - set(used_motors) - {'Grip B', 'Runner finger 2'}
    )
    if missing:
        raise SystemExit(f'{name}: axes without a motor in parts.csv: {sorted(missing)}')
    if relays:
        it = 'relay board for brakes, 4 relays'
        if len(relays) > 4:
            raise SystemExit(f'{name}: {len(relays)} motors M36 for the 4 relays of KM')
        p = prices[it]
        add(name='KM', kind='other', volts=24, watts=0, amps=0.02 * len(relays), signal='none', driven_by='the outputs that let the motors run, each pulls one input to zero', safe_state='motors without current', safety='no', added='yes', item=it, part_number=p['part_number'], usd=p['usd'], price_basis=p['basis'], near='control', note='gives 24 V to ' + ', '.join(relays))  # fmt: skip
    boxes(cell, D, mods, drives, prices, add)
    cell.devices, cell.modules, cell.drives = D, mods, drives
    return cell


def boxed(cell, D, u, kind):
    """A drive that the drawings already have as a part, beside its motor."""
    own = [p['name'] for p in cell.parts if p['material'] == 'drive 48 V 40 A']
    fits = kind == 'ODrive S1' and any(
        d['kind'] == 'motor' and d['driven_by'].startswith(u + ' ') and d['name'].split()[0] == n.split()[0]
        for d in D
        for n in own
    )
    return own[0] if fits else ''


# what cannot hang on 24 V as it is: the bought motors without brushes with which the motor cell starts need a drive each, and a module gives 20 mA where the brake wants 350
BOUGHT = ('Motors',)  # it cannot make its own first ones
SMALL = {'M36': 'small drive for a motor without brushes', 'wire brake': 'current source 350 mA'}


def steady(d):
    """24 V loads that a stop leaves on: electronics, lamps, and fans and pumps that nobody can reach into."""
    return not (
        d['kind'] in ('valve', 'brake', 'heater')
        or d['kind'] == 'motor'
        or d['name'] == 'Turret lock'
        or d['name'] == 'Wire brake'
        or re.match(
            '(Coolant pump 2|Tool coolant pump)( drive)?$', d['name']
        )  # the first pump goes on cooling while the wheel runs out
    )


POWER = {'TC1': (230, 6), 'CAN': (5, 1)}  # V and W of the modules that do not live on 24 V, see inputs/cell_supply.csv


def boxes(cell, D, mods, drives, prices, add):
    """Drives, modules and supplies as lines of the same table."""
    for u, kind in drives.items():
        p = prices.get(kind, {})
        n = sum(1 for d in D if d['kind'] == 'motor' and re.match(rf'{u}[. ]', d['driven_by']))
        add(name=u, kind='drive', volts=230 if 'servo' in kind else 48, watts=round(0.05 * sum(number(d['watts']) for d in D if d['kind'] == 'motor' and re.match(rf'{u}[. ]', d['driven_by'])) + 3, 1), signal=f'{kind}, {n} of its motors are used', safe_state='its mains or 48 V are cut by two contactors', safety='no', part=box if (box := boxed(cell, D, u, kind)) else '', added='' if box else 'yes', item=kind, part_number=p.get('part_number', ''), usd=p.get('usd', ''), price_basis=p.get('basis', ''), near='control', note=p.get('source', ''))  # fmt: skip
    n = sum(d['kind'] == 'brake' and 'CL57' in d['driven_by'] for d in D)
    if n:  # the D4 has outputs for brakes, the bought drive has not
        it = 'relay board for brakes' + ('' if n > 4 else ', 4 relays')
        p = prices[it]
        add(name='KB', kind='other', volts=24, watts=0, amps=0.25 * n, signal='none', driven_by='the drives, one output for each brake', safe_state='brakes shut', safety='no', added='yes', item=it, part_number=p['part_number'], usd=p['usd'], price_basis=p['basis'], near='control', note=f'opens {n} brakes. Its 24 V goes away in a stop')  # fmt: skip
        p = prices['coil arrester 33 V']
        for b in [d['name'] for d in D if d['kind'] == 'brake' and 'CL57' in d['driven_by']]:
            add(name=f'{b} arrester', kind='other', volts=24, watts=0, amps='', signal='none', safe_state='', safety='no', added='yes', item='coil arrester 33 V', part_number=p['part_number'], usd=p['usd'], price_basis=p['basis'], near='control', note='takes the spark of the coil, so the contact of the relay does not burn. Not a plain diode: with that the brake shuts late')  # fmt: skip
    for i, m in enumerate(mods, 1):
        p = prices.get(m['type'], {})
        volts, watts = POWER.get(m['type'], (24, 2))
        add(name=f'M{i}', kind='module', volts=volts, watts=watts, driven_by='RS485 or USB of the computer', signal=f"{m['type']}, {len(m['used'])} channels used, see channels.csv", safe_state='outputs off', safety='no', added='yes', item=m['type'], part_number=p.get('part_number', ''), usd=p.get('usd', ''), price_basis=p.get('basis', ''), near='control', note=p.get('source', ''))  # fmt: skip
    for g, kind, feeds, way, loads in supplies(cell, D):
        p = prices[kind]
        add(name=g, kind='supply', volts=230, watts=round(loads), signal=f'{p["part_number"]}: {way}, ' + ('stays on' if feeds in STAYS else 'goes off in a stop'), feeds=feeds, feeds_V=re.search(r'(\d+) V', kind)[1], driven_by='mains' if feeds in STAYS else 'mains, behind both contactors of the cell', safe_state='stays on' if feeds in STAYS else 'off', safety='no', added='yes', item=kind, part_number=p['part_number'], usd=p['usd'], price_basis=p['basis'], near='control', note=p['source'])  # fmt: skip


SIZES = {24: (('supply 24 V 120 W', 120), ('supply 24 V 240 W', 240), ('supply 24 V 480 W', 480)), 48: (('supply 48 V 500 W', 500), ('supply 48 V 1000 W', 1000), ('supply 48 V 1500 W', 1500))}  # fmt: skip
TOGETHER, FULL = 0.7, 0.8  # as in supply.py: share of the loads that is on at once, and how full a supply is planned


STAYS = ('electronics', 'safety circuit')  # what a supply feeds that a stop leaves on


def supply(D, volts, feeds):
    """Name of the one supply with this voltage for this purpose, None without one. By its columns, never by words of a text: "small motors" has "all motors" in it, and with that the lathe
    got its motors of 48 V on the supply of 24 V (F204)."""
    hit = [d['name'] for d in D if d['kind'] == 'supply' and str(d['feeds_V']) == str(volts) and d['feeds'] == feeds]
    if len(hit) > 1:
        raise SystemExit(f'{hit} all feed {feeds} with {volts} V')
    return hit[0] if hit else None


def supplies(cell, D):
    """[(name, kind, purpose, what it feeds, W on it)]. Watts of the loads, all on at once."""
    w = lambda ok: sum(number(d['watts']) for d in D if ok(d))
    v = lambda d, x: number(d['volts']) == x
    out = []

    def one(volts, feeds, what, load, at_once=TOGETHER):
        if not load:
            return
        need = load * at_once / FULL
        kind = next((k for k, most in SIZES[volts] if most >= need), None)
        if not kind:
            raise SystemExit(f'{cell.name}: no supply for {load:.0f} W at {volts} V')
        out.append((f'G{len(out) + 1}', kind, feeds, what, load))

    low = lambda d: v(d, 24) or v(d, 12) or v(d, 5) or v(d, 3.3)
    one(24, 'electronics', 'electronics, sensors, lamps, fans and pumps', w(lambda d: low(d) and steady(d)) + 3 * len(cell_drives(D)), 1.0)  # fmt: skip
    one(24, 'brakes and valves', 'brakes, valves and small motors', w(lambda d: low(d) and not steady(d)))
    fast = [d for d in D if d['kind'] == 'motor' and v(d, 48) and 'ODrive' in d['driven_by']]
    axes = w(lambda d: d['kind'] == 'motor' and v(d, 48) and d not in fast)
    if (
        cell.name == 'Lathe'
    ):  # inputs/more.csv: one supply of 1000 W for all. The two fast drives share it, the program limits their current
        out.append((f'G{len(out) + 1}', 'supply 48 V 1000 W', 'motors', 'all motors', axes + sum(number(d['watts']) for d in fast)))  # fmt: skip
    else:
        one(48, 'motors', 'step motors', axes)
        for d in fast:
            out.append((f'G{len(out) + 1}', 'supply 48 V 1500 W' if '60S' in d['item'] else 'supply 48 V 500 W', d['name'], d['name'], number(d['watts'])))  # fmt: skip
    one(48, 'heaters', 'heaters', w(lambda d: d['kind'] == 'heater'), 1.0)
    return out


cell_drives = lambda D: [d for d in D if d['kind'] == 'drive']


HEAD = (
    'name,kind,axis,volts,watts,amps,driven_by,signal,safe_state,safety,part,note,added,item,part_number,usd,price_basis,near,feeds,feeds_V'
).split(',')
