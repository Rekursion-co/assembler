"""Does every wire of the first line end at a plug that the bought board really has? Called by first_check.py.

The boards come from order.csv and the plugs from the nets of the boards, not from first_own.py that writes the wires. So a mistake there shows here.
"""

import collections as C
import functools
import re

from first_places import f, owner, table

THICK = 0.5  # mm2, the thickest wire for the contacts of D4 and R1: Molex 43030-0001
SENSOR = (0.13, 0.33)  # mm2, spring terminals of T1 and G1
MODULAR = {'1': 'T+', '2': 'T-', '3': 'R+', '6': 'R-'}  # network socket of a bought drive
SHINE = ('Gap eye0',)  # the half of a pair that only shines, by its head in electronics/G1/holders/holders.csv
ANALOG = {'T1': '0 to 5 V', 'G1': 'OUT', 'I1': 'S', 'F1': 'OUT'}


@functools.cache
def nets(board, column):
    """{(plug, pin): net} from the files that make the board."""
    return {(r[column], r['pin']): r['net'] for r in table(f'../electronics/{board}/made/netlist.csv')}


def d4(terminal):
    """[(plug, pin), ...] of the words in connections.csv, such as SUPPLY 3 and 4 or ENC 2: 1 5."""
    if m := re.fullmatch(r'SUPPLY (\d)(?: and (\d))?', terminal):
        return [('X6', p) for p in m.groups() if p]
    if m := re.fullmatch(r'(ENC|MOTOR) ([1-4]): ([\d ]+)', terminal):
        return [(f"X{int(m[2]) + (1 if m[1] == 'ENC' else 6)}", p) for p in m[3].split()]
    if m := re.fullmatch(r'NET (?:in|out) ([\d ]+)', terminal):
        return [('X1', p) for p in m[1].split()]
    return []


def pair(terminal, own):
    """Signals of a network lead in the order of its cores: T+ for what this end sends."""
    if own:
        n = nets('D4', 'part')
        return [m[1] + ('+' if m[2] == 'P' else '-') if (m := re.fullmatch(r'W[AB]([RT])([NP])', n.get(p, ''))) else '?' for p in d4(terminal)]  # fmt: skip
    return [MODULAR.get(p, '?') for p in terminal.split()[1:]]


def drives(X):
    bad, W = [], X['Electrical/connections.csv']
    n = nets('D4', 'part')
    plug = {f'X{i + 1}': str(i) for i in range(1, 5)}
    motor = {next(k for k, v in n.items() if v == f'PH{i}AP' and k[0][0] == 'X')[0]: str(i) for i in range(1, 5)}
    if motor != {f'X{i + 6}': str(i) for i in range(1, 5)} or any(n[a, '8'] != 'HM' + i for a, i in plug.items()):
        return ['electronics/D4: the plugs are not where first_plugs.py looks for them']
    line = [r for r in X['order.csv'] if r['item'] == 'step drive D4']
    bought = set(re.findall(r'D\d-\d+', line[0]['who'])) if line else set()
    said = {}
    for r in X['Electrical/drives.csv']:
        said.setdefault(r['drive'].partition('.')[0], set()).add(r['board'])
    for u, k in sorted(said.items()):
        if (k == {'D4'}) != (u in bought):
            bad.append(f"drives.csv says {' '.join(sorted(k))} for {u}, and the order buys {'D4' if u in bought else 'another one'}")  # fmt: skip
    if line and f(line[0]['quantity']) < len(bought):
        bad.append(f"order.csv: {line[0]['quantity']} step drives D4 for {len(bought)} places")
    study = C.defaultdict(set)
    servo = {r['drive'] for r in table('Electrical/drives.csv') if '.' not in r['drive']}
    for w in table('Electrical/Cabinets/connections.csv'):
        for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
            if re.fullmatch(r'D\d-\d+', d):
                study[d in servo].add(re.sub(r'\d', '#', t))
    used, seen = C.Counter(), C.defaultdict(set)
    for w in W:
        ends = [(w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])]
        where = f"connections.csv: wire {w['wire']} in {w['cabinet']}"
        cat = w['use'] == 'EtherCAT from drive to drive'
        for i, (d, t) in enumerate(ends):
            far, far_t = ends[1 - i]
            if not re.fullmatch(r'D\d-\d+', d):
                continue
            if d not in bought:
                bare = re.sub(r'\d', '#', re.sub(r'^(IN|OUT)( \d)+$', r'\1', t))
                if bare not in study[d in servo]:
                    bad.append(f'{where}: the bought drive {d} has no terminal {t}')
                continue
            P = d4(t)
            if not P and t != 'angle':
                bad.append(f'{where}: our own drive {d} has no terminal {t}')
                continue
            for p in P:
                used[d, p] += 1
            N = [n.get(p, '?') for p in P]
            seen[d] |= set(N)
            if t != 'angle' and w['mm2'] != 'cable' and not cat:
                m = re.fullmatch(r'(?:(\d) x )?([\d.]+)', w['mm2'])
                if not m or f(m[2]) > THICK or int(m[1] or 1) != len(P):
                    bad.append(f"{where}: {w['mm2']} mm2 does not fit the contacts of {d} {t}")
            want = None
            if cat:
                a, b = pair(ends[0][1], ends[0][0] in bought), pair(ends[1][1], ends[1][0] in bought)
                turned = [{'T': 'R', 'R': 'T'}.get(x[0], '?') + x[1:] for x in b]
                side = {x[1] for x in N}
                if len(a) != 4 or a != turned or side != {'B' if i == 0 else 'A'}:
                    bad.append(f'{where}: the cores of the network do not meet. {ends[0][1]} to {ends[1][1]}')
                continue
            if re.fullmatch(r'D\d-F\d\+', far):
                want = {'48IN'}
            elif re.fullmatch(r'D\d-F\d-', far) or far == 'XZ':
                want = {'GND'}
            elif far == 'XB':
                want = {'24VS'}
            elif far == 'XK':
                want = {'24VE'}
            elif far.startswith('home switch '):
                want = {{'C': '24V', '+': '24V', 'NO': 'HM', 'out': 'HM'}.get(far_t, '?') + plug.get(P[0][0], '?')}
            elif far.startswith('motor ') and t.startswith('MOTOR'):
                k = motor.get(P[0][0], '?')
                name = {'A+': f'PH{k}AP', 'A-': f'PH{k}AN', 'B+': f'PH{k}BP', 'B-': f'PH{k}BN', 'brake+': f'24V{k}', 'brake-': f'BR{k}'}  # fmt: skip
                if N != [name.get(x, x) for x in re.sub(r'brake ([+-])', r'brake\1', far_t).split()]:
                    bad.append(f'{where}: the cores of {far} do not meet the plug of {d}')
                continue
            elif far.startswith('motor '):
                k = plug.get(P[0][0], '?')
                if N != [f'5V{k}', 'GND', f'Q{k}AP', f'Q{k}AN', f'Q{k}BP', f'Q{k}BN']:
                    bad.append(f'{where}: the cores of the encoder of {far} do not meet the plug of {d}')
                continue
            if t != 'angle' and set(N) != want:
                bad.append(f'{where}: {far} meets {" ".join(N)} of {d}')
    bad += [f"connections.csv: two wires at {d} pin {p[1]} of {p[0]}" for (d, p), k in used.items() if k > 1]
    own = {r['drive']: r for r in X['Electrical/drives.csv'] if r['drive'].partition('.')[0] in bought}
    for u in sorted({d.partition('.')[0] for d in own}):
        need = {'48IN', 'GND', '24VS', '24VE'}
        for d, r in own.items():
            if d.startswith(u + '.'):
                k = d[-1]
                need |= {f'PH{k}AP', f'Q{k}AP', f'HM{k}', f'24V{k}'} | ({f'BR{k}'} if r['brake'] == 'yes' else set())
                if r['brake'] != 'yes' and f'BR{k}' in seen[u]:
                    bad.append(f'connections.csv: {d} has no brake, and a wire goes to its output')
        if need - seen[u]:
            bad.append(f'connections.csv: no wire to {" ".join(sorted(need - seen[u]))} of our own drive {u}')
        if not any((w['from_device'], w['from_terminal']) == (u, 'angle') for w in W):
            bad.append(f'connections.csv: no earth at {u}')
    return bad


def rails(P, X):
    """The boards R1 of the rails: how many are bought, their bus and their feed."""
    bad, n = [], nets('R1', 'ref')
    have = {r['rail'] for r in X['Electrical/rails.csv']}
    boards = [r for r in table('../electronics/R1/boards.csv') if r['rail'] in have]
    for v, k in C.Counter(r['variant'] for r in boards).items():
        q = sum(f(r['quantity']) for r in X['order.csv'] if r['item'] == f'rail board R1-{v}')
        if q < k:
            bad.append(f'order.csv: {q:g} boards R1-{v} for {k} places')
    for r in X['Electrical/rails.csv']:
        v = C.Counter(b['variant'] for b in boards if b['rail'] == r['rail'])
        if r['own_board'] != ', '.join(f'{k} x R1-{x}' for x, k in sorted(v.items())):
            bad.append(f"rails.csv: the rail {r['rail']} carries {dict(v)} and not {r['own_board']}")
    several = {k for k, m in C.Counter(r['rail'] for r in boards).items() if m > 1} | {r['rail'] for r in boards if r['stays_on_a_feed_terminal']}  # fmt: skip
    first = {'line ' + r['line']: r['rail'] for r in reversed(table('Control/address.csv')) if r['rail'] in have}
    ends = C.Counter()
    for w in X['Electrical/connections.csv']:
        where = f"connections.csv: wire {w['wire']} in {w['cabinet']}"
        if w['to_device'] in first and first[w['to_device']] in {b['rail'] for b in boards}:
            core = (
                n.get(('J2', w['from_terminal'][4:]), '')[-1:] if w['from_device'] == 'A4' else w['from_terminal'][-1]
            )
            m = re.fullmatch(r'J2: (\d)', w['to_terminal'])
            if not m or n.get(('J2', m[1])) != 'BUS' + core or f(w['mm2']) > THICK:
                bad.append(f"{where}: core {core} of the bus does not meet {w['to_terminal']} of a board R1")
        for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
            if d.startswith('rail ') and re.fullmatch(r'X1:\d', t) and d[5:] not in several:
                ends[d] += 1
    q = sum(f(r['quantity']) for r in X['order.csv'] if r['item'] == 'rail terminals for the feed of the boards R1')
    if q < sum(ends.values()):
        bad.append(f'order.csv: {q:g} terminals for {sum(ends.values())} feed wires that are too thick for the plugs of R1')  # fmt: skip
    return bad


def warmth(X):
    """A4 in the power cabinet, a board R1 that reads thermistors: every wire at the net that it belongs to."""
    bad, n = [], nets('R1', 'ref')
    for w in X['Electrical/connections.csv']:
        E = [(w[s + '_device'], w[s + '_terminal']) for s in ('from', 'to')]
        for (d, t), (far, u) in (E, E[::-1]):
            net = n.get(tuple(t.split(': ')), 'no pin')
            if d != 'A4':
                continue
            if far == 'A4':
                ok = {net, n.get(tuple(u.split(': ')))} == {'V5F', 'AI1'}
            elif far.endswith('thermometer'):
                ok = net.startswith('AI') if u == '1' else net == 'GND'
            else:
                ok = net == {
                    'X24C': 'L24IN',
                    'X0V': 'GND',
                    'A2': 'BUS' + u[-1:],
                    'line 8': 'BUS' + {'1': 'A', '2': 'B', 'A': 'A', 'B': 'B'}.get(u[-1:], ''),
                }.get(far)
            if not ok or f(w['mm2']) > THICK:
                bad.append(f"connections.csv: wire {w['wire']} from {far} {u} meets {net} of the board A4 at {t}")
    if sum('A4' in (w['from_device'], w['to_device']) for w in X['Electrical/connections.csv']) != 15:
        bad.append('connections.csv: the board A4 needs 15 wires')
    return bad


def sensors(P, X):
    """T1, G1, I1 and F1: the terminal of the sensor against what the board reads there, and as many as the order buys."""
    bad = []
    S = X['Electrical/own_sensors.csv']
    use = {(r['rail'], r['board'], r['socket'], r['pin']): r for r in table('../electronics/R1/use.csv')}
    n = nets('R1', 'ref')
    have = C.defaultdict(set)
    for r in S:
        where = f"own_sensors.csv: {r['sensor']} core {r['core']}"
        u, t = use.get((r['rail'], r['board'], r['plug'], r['pin'])), r['sensor_terminal']
        if not u or (u['device'], u['core']) != (r['sensor'], r['core']):
            bad.append(f'{where} does not stand like that in electronics/R1/use.csv')
            continue
        have[r['ours']].add((r['rail'], r['sensor']))
        net = n.get((r['plug'], r['pin']), '')
        want = '24 V' if net.startswith('L24') else '5 V' if net.startswith('V5') else '0 V' if net == 'GND' else 'none' if 'sender' in r['sensor'] or r['sensor'] in SHINE else ANALOG[r['ours']]  # fmt: skip
        if t != want:
            bad.append(f'{where} ends at {t} and has to end at {want}')
        thick = wire_of(r['rail'], r['wire'])
        if not SENSOR[0] <= thick <= SENSOR[1]:
            bad.append(f'{where}: {thick} mm2 does not fit its spring terminal')
    # home sensors of turning axes: their cable goes to the drive, not to a board on the rail
    ours = {f"home sensor {r['place']}/{r['item']}": r['kind'] for r in table('../planning/first_sensors.csv') if r['first_line'] == 'ours'}  # fmt: skip
    home = C.Counter(ours[r['goes_to']] for r in X['Electrical/cables.csv'] if r['goes_to'] in ours)
    for r in X['order.csv']:
        k = r['part_number']
        if k in ANALOG and r['group'] == 'own boards' and f(r['quantity']) != len(have[k]) + home[k]:
            bad.append(f"order.csv buys {r['quantity']} x {k}, own_sensors.csv connects {len(have[k])} and cables.csv {home[k]}")  # fmt: skip
    for k, v in have.items():
        for rail, s in v:
            ends = {r['sensor_terminal'] for r in S if (r['rail'], r['sensor']) == (rail, s)}
            if len(ends) != 3:
                bad.append(f'own_sensors.csv: {s} on {rail} has {len(ends)} cores')
        if not any(r['part_number'] == k for r in X['order.csv']):
            bad.append(f'order.csv buys no {k}')
    return bad


@functools.cache
def wire_of(rail, wire):
    p = owner(rail)
    name = f'Machines/{p}/wires{rail[len(p):].replace("-", "_")}.csv'
    return next(f(r['area_mm2']) for r in table(name) if r['wire'] == wire)


def plugs(P, X, B):
    return drives(X) + rails(P, X) + warmth(X) + sensors(P, X)


def faults(put, drop):
    """For --test of firstline.py: each has to be noticed."""
    W, E = 'Electrical/connections.csv', 'Electrical/'
    old = lambda a, b, **k: lambda Y: put(Y, W, {a: b}, **k)

    def one_less(column, what):
        def go(Y):
            r = next(r for r in Y['order.csv'] if r[column] == what)
            r['quantity'] = str(int(r['quantity']) - 1)

        return go

    return [
        ('our own drive with the 48 V terminal of the bought one', old('to_terminal', 'VDC', to_terminal='^SUPPLY 3 and 4')),  # fmt: skip
        ('a bought drive with the plug of our own', old('to_terminal', 'SUPPLY 3 and 4', to_terminal='^VDC')),
        ('48 V at the pins of the zero', old('to_terminal', 'SUPPLY 6 and 7', to_terminal='^SUPPLY 3 and 4')),
        ('the wire that stays on is at the pin that a stop cuts', old('to_terminal', 'SUPPLY 2', to_terminal='^SUPPLY 5$')),  # fmt: skip
        ('a drive without the 24 V that stays on', lambda Y: drop(Y, W, to_terminal='^SUPPLY 5$')),
        ('a wire that is too thick for the contacts', old('mm2', '0.75', to_terminal='^SUPPLY 5$')),
        ('one wire for two contacts', old('mm2', '0.5', to_terminal='^SUPPLY 3 and 4')),
        ('a motor with crossed cores', old('from_terminal', 'MOTOR 1: 4 3 1 2', from_terminal=r'^MOTOR 1: 4 3 2 1$')),
        ('a motor whose brake has no cores', old('from_terminal', 'MOTOR 4: 4 3 2 1', from_terminal=r'^MOTOR 4: .* 8 7$')),  # fmt: skip
        ('an encoder at the plug of another motor', old('from_terminal', 'ENC 2: 1 5 2 6 3 7', from_terminal='^ENC 1: 1 5')),  # fmt: skip
        ('a home switch at the pin of another axis', old('to_terminal', 'ENC 2: 8', to_terminal='^ENC 1: 8')),
        ('network cores that send to each other', old('to_terminal', 'NET in 4 8 3 7', to_terminal='^NET in')),
        ('in and out of the network interchanged', old('to_terminal', 'NET in 5 1 6 2', to_terminal='^NET in')),
        ('a board without earth', lambda Y: drop(Y, W, from_terminal='^angle$')),
        ('the order buys our drive for another place', lambda Y: put(Y, 'order.csv', dict(who='drives D1-01, D1-02'), item='^step drive D4')),  # fmt: skip
        ('drives.csv names another board', lambda Y: put(Y, E + 'drives.csv', dict(board='CL57E-4A'), board='^D4$')),
        ('a board R1 too few', one_less('item', 'rail board R1-M')),
        ('a bus wire at the old bought terminal', old('to_terminal', 'X:A', to_terminal='^J2: 1')),
        (
            'the board of the thermometers at the pin that a stop cuts',
            old('to_terminal', 'J1: 2', to_terminal='^J1: 1$'),
        ),
        ('a thermometer at 24 V', old('from_terminal', 'J11: 1', from_terminal='^J11: 3$')),
        ('a thermometer without its way back', lambda Y: drop(Y, W, from_terminal='^J10: 7$')),
        ('the two wires of the bus interchanged', old('to_terminal', 'J2: 2', to_terminal='^J2: 1')),
        ('no terminals for the feed of the rails', lambda Y: drop(Y, 'order.csv', item='^rail terminals for the feed')),
        ('a rail with the board of another', lambda Y: put(Y, E + 'rails.csv', dict(own_board='1 x R1-N'), own_board='^1 x R1-M$')),  # fmt: skip
        ('a gap sensor at its 4 to 20 mA', lambda Y: put(Y, E + 'own_sensors.csv', dict(sensor_terminal='4 to 20 mA'), ours='^T1$', core='^3$')),  # fmt: skip
        ('a gate with 24 V and zero interchanged', lambda Y: put(Y, E + 'own_sensors.csv', dict(sensor_terminal='0 V'), ours='^G1$', core='^1$')),  # fmt: skip
        ('a core of a sender on its missing output', lambda Y: put(Y, E + 'own_sensors.csv', dict(sensor_terminal='OUT'), sensor_terminal='^none$')),  # fmt: skip
        ('an input on the gate of N13 that only shines', lambda Y: put(Y, E + 'own_sensors.csv', dict(sensor_terminal='OUT'), sensor='^Gap eye0$', core='^3$')),  # fmt: skip
        ('a gate that nobody connects', lambda Y: [drop(Y, E + 'own_sensors.csv', sensor='^N02-41 Beam sender$') for _ in range(3)]),  # fmt: skip
        ('one own sensor too few', one_less('part_number', 'T1')),
    ]
