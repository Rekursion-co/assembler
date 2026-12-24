"""Electrical: is every wire protected, thick enough and on the buying list, and does the power add up?"""

import glob
import math
import re

from models.lib import DESIGN, bill, data, judge, missing, num, rows

AREA = 'electrical'
# IEC 60204-1 table 6, method B2 from 0.75 mm2. Below that: cautious values for bundled signal wires.
AMPACITY = {0.14: 1.0, 0.25: 2.5, 0.34: 3.5, 0.5: 5.0, 0.75: 8.5, 1.0: 10.1, 1.5: 13.1, 2.5: 17.4, 4.0: 23.0, 6.0: 30.0}
TOGETHER = 0.7  # share of the motors at full load at one moment, assumption of the design
SUPPLY_W = 480
BAUD = 115200


def wires():
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/wires*.csv'))):  # N02 has four of them
        machine = f.replace('\\', '/').split('/')[-2]
        for w in rows(f):
            yield machine, w


def ampacity():
    worst = (0, '')
    for m, w in wires():
        area = num(w['area_mm2'])
        if area:
            worst = max(worst, (num(w['amps']) / AMPACITY[area], f"{m} {w['device']}"))
    return judge(
        'electrical.wire_load',
        AREA,
        'Current over what the wire may carry, worst wire',
        worst[0],
        '',
        1.0,
        'lower',
        worst[1],
        'IEC 60204-1 table 6, B2, 40 °C',
    )


def drop():
    w = max((num(w['drop_pct']), f"{m} {w['device']}") for m, w in wires())
    return judge(
        'electrical.voltage_drop',
        AREA,
        'Largest voltage drop in a machine wire',
        w[0],
        '%',
        3.0,
        'lower',
        w[1],
        'read from wires.csv',
        'Long motor cables carry no figure yet.',
    )


def groups():
    """Each breaker group of motors hangs on 480 W supplies."""
    g = [r for r in rows('Papers/Electrician/circuits.csv') if re.match(r'D\d-F\d', r['circuit'])]
    worst = max(g, key=lambda r: num(r['running_W']))
    supplies = sum(
        num(r['quantity']) for r in rows('Electrical/terminals_to_buy.csv') if r['item'].startswith('48 V motor supply')
    )
    per_group = supplies / len(g)
    a = judge(
        'electrical.group_supply',
        AREA,
        'Load of the fullest motor group over its share of the 48 V supplies',
        num(worst['running_W']) * TOGETHER / (SUPPLY_W * per_group),
        '',
        0.8,
        'lower',
        worst['circuit'],
        'P·0.7 over 480 W per supply, 20 % reserve',
        f'{supplies:.0f} supplies for {len(g)} groups',
    )
    b = judge(
        'electrical.group_breaker',
        AREA,
        'Full current of the fullest motor group over its 16 A breaker',
        num(worst['running_W']) / 48 / 16,
        '',
        1.0,
        'lower',
        worst['circuit'],
        'I = P/U',
    )
    return [a, b]


def protection():
    """Every cable needs a fuse or breaker where it starts, no bigger than the cable can bear. IEC 60204-1, 7.2."""
    buy, feeds, circuits = (rows(f'Electrical/{n}.csv') for n in ('terminals_to_buy', 'feeds', 'circuits'))
    count = lambda pattern: sum(num(r['quantity']) for r in buy if re.search(pattern, r['item'], re.I))
    supplies = count(r'^(24|48) V (motor )?supply')
    named = sum(bool(re.match(r'[BC]\d+$', c['breaker'])) for c in circuits if '230 V' not in c['supply'])
    breakers = min(named, count(r'^supply breaker'))
    a = judge(
        'electrical.supply_breakers',
        AREA,
        'Power supplies without a breaker in the 230 V feed',
        max(supplies - breakers, 0),
        'supplies',
        0,
        'lower',
        'power cabinet',
        'IEC 60204-1 7.2.7',
    )
    bad = []
    for r in rows('Electrical/rails.csv'):
        for kind, need in (('logic', num(r['logic_A'])), ('switched', num(r['switched_A']))):
            f = next((f for f in feeds if f['feed'] == f"{r['rail']} {kind}"), None)
            if not f or not need <= num(f['protection_A']) <= AMPACITY[num(f['cable_mm2'])]:
                bad.append(f"{r['rail']} {kind}")
    bad += [f['feed'] for f in feeds if not num(f['protection_A']) or num(f['load_A']) > num(f['protection_A'])]
    ways = sum(
        num(r['quantity']) * num(re.search(r'for (\d+) blade', r['item'])[1])
        for r in buy
        if r['item'].startswith('Fuse block')
    )
    short = max(len(feeds) - ways - count(r'^fuse terminal|^heater breaker'), 0)
    b = judge(
        'electrical.rail_fuses',
        AREA,
        '24 and 48 V cables without a fitting fuse where they start',
        len(set(bad)) + short,
        'feeds',
        0,
        'lower',
        ', '.join(bad[:3]) or 'power cabinet',
        'IEC 60204-1 7.2.4: load < fuse < what the cable carries',
    )
    return [a, b]


def total_drop():
    """From the supply to the device: feed cable and wire of the machine together, warm copper."""
    feed = {
        f['feed']: 200 * 0.0225 * num(f['length_m']) * num(f['load_A']) / num(f['cable_mm2']) / num(f['volts'])
        for f in rows('Electrical/feeds.csv')
    }
    wire = {}
    for m, w in wires():
        wire[m] = max(wire.get(m, 0), num(w['drop_pct']))
    part = lambda rail: 'N02' if rail.startswith('N02') else rail
    worst = max((v + wire.get(part(k.rsplit(' ', 1)[0]), 0), k) for k, v in feed.items())
    return judge(
        'electrical.total_drop',
        AREA,
        'Voltage lost between supply and device, worst feed',
        worst[0],
        '%',
        5.0,
        'lower',
        worst[1],
        'ΔU = 2·ρ·L·I/A, ρ = 0.0225 at 70 °C. IEC 60204-1 12.5',
    )


def contactors():
    """Everything behind the main contactors, per phase, and what leaks to earth through each residual current device."""
    c = rows('Electrical/circuits.csv')
    phase, leak = {}, {}
    for r in c:
        if 'both' in r['contactors']:
            phase[r['phase']] = phase.get(r['phase'], 0) + num(r['input_A'])
        leak[r['residual_device']] = leak.get(r['residual_device'], 0) + num(r['leakage_mA'])
    p, q = max(phase, key=phase.get), max(leak, key=leak.get)
    return [
        judge(
            'electrical.contactor_load',
            AREA,
            'Current of the fullest phase through the main contactors',
            phase[p],
            'A',
            25,
            'lower',
            p,
            'LC1D25: 25 A. All supplies at full power',
            'They switch 230 V only. No direct current passes through them.',
        ),
        judge(
            'electrical.leakage_sum',
            AREA,
            'Normal leakage through one residual current device over its rating',
            leak[q] / 30,
            '',
            0.4,
            'lower',
            q,
            '2 mA for each supply (data sheet), 3.5 mA for each servo drive (assumption)',
            'Measure the servo drives. Above half the rating the device trips for nothing.',
        ),
    ]


def bought():
    b = bill()
    has = lambda *words: any(all(w in line for w in words) for line in b)
    need = {
        'earth wire and earth bar': has('earth') or has('protective conductor'),
        'cable glands': has('gland'),
        'cable chains or spiral wrap': has('cable chain') or has('spiral wrap'),
        'ferrules': has('ferrule'),
        'main breaker': has('main breaker'),
        '230 V feed cable': has('feed cable') or has('mains cable'),
    }
    gone = [k for k, v in need.items() if not v]
    return judge(
        'electrical.material',
        AREA,
        'Kinds of wiring material that nobody has put on the buying list',
        len(gone),
        'kinds',
        0,
        'lower',
        ', '.join(gone),
        'search of data/cost_lines.csv',
    )


def cabled():
    """Groups with something on them that has a wire: motors of stages, units and slides, placed motors, sensors and valves."""
    out = {(r['machine'], r['group']) for r in rows('data/motor_space.csv') if r['group']}
    out |= {(e['machine'], s['group']) for e in data('data/stages.json') for s in e['_solids'] if s['role'] == 'motor'}
    out |= {(e['machine'], e['group']) for f in ('plan', 'own') for e in data(f'Slides/{f}.json') if e['act']}
    out |= {(e['machine'], b['group']) for e in data('Units/units.json') for b in e['boxes'] if b['name'] == 'motor'}
    for m, q in data('data/source.json').items():
        if not (DESIGN / f'Machines/{m}/wires.csv').exists():  # a hand gauge without a wire
            continue
        where = {}
        for p in q['parts']:
            where.setdefault(re.sub(r' wall ?\d', '', p['name']), p['group'])
        for w in rows(f'Machines/{m}/wires.csv'):
            out |= {(m, where[d]) for d in w['device'].split(' + ') if w['cable'] != 'motor cable' and d in where}
    return out


def cable_room():
    """Every moving group with something wired on it needs a free place for its cable loop, and the place must be long enough for the move."""
    source = data('data/source.json')
    have = {(r['machine'], r['group']): r for r in rows('data/cable_loops.csv')}
    need = cabled()
    moves = {
        (m, g)
        for m, g in need
        if source[m]['spin'].get(g) or any(any(abs(v) > 0.05 for v in pose.get(g, ())) for pose in source[m]['poses'])
    }
    bad = {f'{m} {g}' for m, g in moves if (m, g) not in have}
    small = {r['item'] for r in rows('data/motor_space.csv') if r['motor'].startswith('Actuonix')}
    for (m, g), r in have.items():
        if r['result'] != 'free':
            bad.add(f'{m} {g}')
        elif r['shape'].startswith('U loop'):
            size = sorted(num(v) for v in r['room_mm'].split('x'))
            if size[-1] < num(r['travel']) + num(r['bend_mm']) or size[1] < 2 * num(r['bend_mm']):
                bad.add(f'{m} {g}')
        if 'flat cable' in r['shape'] and any(
            n.endswith(' motor') and n[:-6] not in small for n in r['what'].split(', ')
        ):
            bad.add(f'{m} {g}')  # flat cable carries 1.2 A at most: small actuators and signals, no motor
    return judge(
        'electrical.cable_room',
        AREA,
        'Moving groups without a free place for the loop of their cables',
        len(bad),
        'groups',
        0,
        'lower',
        ', '.join(sorted(bad)[:4]),
        'data/cable_loops.csv, searched in the recorded poses by design/src/cables.py',
        f'{len(have)} groups, {len(moves)} of them carry a motor, a sensor or a valve themselves',
    )


def sensors():
    n = [f"{m} {w['device']}" for m, w in wires() if not w['part'] and 'watch' in w['device']]
    return judge(
        'electrical.unnamed_sensors',
        AREA,
        'Wired monitoring sensors without a chosen product',
        len(n),
        'sensors',
        0,
        'lower',
        ', '.join(n[:3]),
        'wires.csv, column part',
    )


def signal_missing(r, uses, products, looks, meters, axes, logic):
    """Why the signal of one monitoring duty cannot be read, or an empty text. r: a row of inputs/watches.csv."""
    m, kind = r['machine'], r['kind']
    names = [n.strip() for n in r['signal'].split(' + ')]
    have = lambda n, modules, at=m: any(
        re.fullmatch(r'(N02-\d+ )?' + re.escape(n), u) for t, u in uses.get(at, ()) if t in modules
    )
    if kind == 'input':
        return [n for n in names if not have(n, ('DIO8 in', 'RL8 in'))]
    if kind in ('level', 'level mean', 'vacuum'):
        full = 20000 if r['unit'] == 'uA' else 5000  # AI8: 0 to 5 V in mV, or 4 to 20 mA in uA
        q = [num(v, -1) for v in re.sub('outside ', '', r['limit']).split(' to ')]
        wrong = [] if all(0 < v <= full for v in q) and q == sorted(q) else [f"limit {r['limit']}"]
        return wrong + [n for n in names if not have(n, ('AI8',))]
    if kind == 'look':
        return [n for n in names if (m, *n.split(': ')) not in looks]
    if kind == 'meter':
        return [n for n in names if (m, n) not in meters]
    if kind == 'position':
        # one side of a pair is called Z3a or Z3b, its axis Z3
        return [n for n in names if (m, n.split(' ', 1)[1]) not in axes.get(f"{m}/{n.split(' ')[0].rstrip('ab')}", ())]
    if kind == 'heat':
        return [n for n in names if not have(n.split(': ')[-1], ('TC1',), n.split(': ')[0] if ': ' in n else m)]
    if kind == 'safety':
        return [n for n in names if n not in logic]
    if kind == 'sensor':
        wired = [n for n in names if r['product'] not in products.get((m, n), ())]
        return wired + ([] if priced(r['product']) else [f"{r['product']} has no price"])
    return [f'unknown kind {kind}']


def priced(name):
    return any(
        r['group'] in ('order', 'control') and re.fullmatch(r['match'], name) and num(r['price']) > 0
        for r in rows('inputs/prices.csv')
    )


def air_switch(r):
    """The hole in the cover of a fume box is the measuring orifice: pressure behind it at the planned air, and what share of that air the switch still accepts."""
    air = next((num(p['air_m3_h']) for p in rows('inputs/fumes.csv') if p['place'] == r['machine']), 0)
    hole = re.search(r'outlet (\d+) mm', r['holes'])
    if not r['holes'] or not 20 <= num(r['limit']) <= 200:
        return ['no tap, or the limit is outside 20 to 200 Pa']
    if not air:
        return []  # hood for chips: its pressure is measured on the day the gate is set
    if not hole:
        return ['no hole that fits the planned air']
    speed = air / 3600 / (0.62 * math.pi / 4 * (num(hole[1]) / 1000) ** 2)
    left = (num(r['limit']) / (1.2 / 2 * speed**2)) ** 0.5
    return [] if 0.5 <= left <= 0.85 else [f'the switch opens at {left:.0%} of the planned air']


def seat(r):
    """The eye as boxes in machine coordinates: body 14.5 x 13 x 3.5 mm, cable end 4.5 mm and 10 mm for the bend, arm and foot of the holder. Sheet EX-10, page 13."""
    k, s = 'xyz'.index(r['axis'][1]), 1 if r['axis'][0] == '+' else -1
    u, side = 'xyz'.index(r['cable'][1]), 1 if r['cable'][0] == '+' else -1
    p = [num(r[c]) for c in 'xyz']
    lo, hi = [v - 6.5 for v in p], [v + 6.5 for v in p]
    lo[u], hi[u] = p[u] - 7.25, p[u] + 7.25
    lo[k], hi[k] = sorted((p[k], p[k] - s * 3.5))
    a, b = lo[:], hi[:]
    a[u], b[u] = (hi[u], hi[u] + 14.5) if side > 0 else (lo[u] - 14.5, lo[u])
    foot = [float(v) for v in r['foot'].split(' > ')[0].split()]
    arm = [[float(v) for v in x.split()] for x in r['arm'].split(';')]
    return k, s, [(lo, hi), (a, b), *((x[:3], x[3:]) for x in [foot, *arm])]


def around(m, q, g):
    """Every box of the machine at the places it takes against group g: recorded poses and ten places on each move between two of them."""
    group = {re.sub(r' wall ?\d', '', p['name']): p['group'] for p in q['parts']}
    B = [(p['name'], p['group'], p['centre'], p['size']) for p in q['parts'] if p['name'] != 'Part eye']
    for t, c in (('data/motor_space.csv', 'motor of '), ('Parts/choice.csv', 'real ')):
        for r in rows(t):
            if r['machine'] == m and r['centre'] and r['box'] and r['item'] != 'Part eye':
                own = r.get('group') or group.get(r['item'].split(' + ')[0])
                B.append((c + r['item'], own, *([float(v) for v in re.split('[ x]', r[n])] for n in ('centre', 'box'))))
    shapes = data('Stages/shapes.json')
    for r in rows('Stages/adapters.csv'):
        if r['machine'] == m and r['no'] in shapes:
            for a in shapes[r['no']]['add']:
                B.append(
                    (r['no'], r['group'], [(x + y) / 2 for x, y in zip(a, a[3:])], [y - x for x, y in zip(a, a[3:])])
                )
    at = lambda i, j, w, n: [
        x + (y - x) * w for x, y in zip(*((q['poses'][v].get(n) or [0, 0, 0])[:3] for v in (i, j)))
    ]
    steps = [(0, 0, 0.0), *((i, j, n / 10) for i, j in q['moves'] for n in range(11))]
    for name, own, c, size in B:
        lo, hi = [x - y / 2 for x, y in zip(c, size)], [x + y / 2 for x, y in zip(c, size)]
        if own in q['spin'] and own != g:
            ax, o = q['spin'][own]
            i, j = [v for v in range(3) if v != ax]
            turn = math.radians(min(q.get('angle', {}).get(own, 360), 360))
            P = [(x - o[i], y - o[j]) for x in (lo[i], hi[i]) for y in (lo[j], hi[j])]
            W = [turn * n / 36 for n in range(-36, 37)]
            U = [(x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w)) for x, y in P for w in W]
            for v, n in ((i, 0), (j, 1)):
                lo[v], hi[v] = o[v] + min(z[n] for z in U), o[v] + max(z[n] for z in U)
        seen = set()
        for i, j, w in steps:
            d = tuple(round(x - y, 2) for x, y in zip(at(i, j, w, own), at(i, j, w, g)))
            if d not in seen:
                seen.add(d)
                yield name, [x + y for x, y in zip(lo, d)], [x + y for x, y in zip(hi, d)]


def eye(r):
    """One sensor on a machine: does it stand where the tables of the buyer and of the workshop have it, is it free on every move, and does it see its target?"""
    m, bad = r['machine'], []
    q = data('data/source.json')[m]
    part = next((p for p in q['parts'] if p['name'] == r['signal']), None)
    if not part:
        return ['is not in the machine']
    k, s, boxes = seat(r)
    c = next((x for x in rows('Parts/choice.csv') if x['machine'] == m and x['item'] == r['signal']), {'centre': ''})
    mid = [(x + y) / 2 for x, y in zip(*boxes[0])]
    if not c['centre'] or max(abs(x - float(y)) for x, y in zip(mid, c['centre'].split())) > 1:
        bad.append(f"Parts/choice.csv has it at {c['centre'] or 'no place'}")
    h = next((x for x in rows('Holders/holders.csv') if x['machine'] == m and x['item'] == r['signal']), None)
    if not h or h.get('solid') != 'clean':
        bad.append('no clean holder')
    elif sum(v[0] == 'thread' and v[6] == 2 for v in data('Holders/shapes.json')[h['no']]['holes']) != 2:
        bad.append('no two threads M2 in the holder')
    if sum(f'{m}-W1-' in x['joint'] for x in rows(f'Machines/{m}/holes.csv')) < 2:
        bad.append('no two holes in the machine')
    hit, sees = set(), False
    ahead = [(x, y) for x, y in zip(*boxes[0])]
    n = [(sum(v) / 2 - 2, sum(v) / 2 + 2) for v in ahead]  # the beam, 4 mm wide
    face, gap = num(r['xyz'[k]]), num(r['gap_mm'])
    n[k] = tuple(sorted((face + s * 0.5, face + s * (gap - 1))))
    inside = lambda lo, hi, a, b, e: all(x + e < v and u + e < y for x, y, u, v in zip(lo, hi, a, b))
    for name, a, b in around(m, q, part['group']):
        for lo, hi in boxes:
            if inside(lo, hi, a, b, 0.3):
                hit.add(name)
        if re.fullmatch(r['target'], re.sub(r' wall ?\d', '', name)):
            near = (a[k] if s > 0 else b[k]) - face
            over = all(a[i] < n[i][1] and n[i][0] < b[i] for i in range(3) if i != k)
            sees |= abs(near * s - gap) < 0.6 and over
    return bad + [f'hits {v}' for v in sorted(hit)] + ([] if sees else [f"does not see {r['target']} from {gap:g} mm"])


def watches():
    """Is the part held, is the air drawn off, is the energy off: every such duty needs a signal that exists, or a sensor with a product, a price, a place and holes."""
    W = rows('inputs/watches.csv')
    uses, products = {}, {}
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/terminals*.csv'))):
        for t in rows(f):
            kind, c = t['terminal'], num(t['channel'])
            kind += {'DIO8': ' in' if c <= 8 else ' out', 'RL8': ' in' if c > 8 else ' out'}.get(kind, '')
            uses.setdefault(f.replace('\\', '/').split('/')[-2], []).append((kind, t['use']))
    chosen = {(r['machine'], r['item']): r['part_number'] for r in rows('Parts/choice.csv')}
    for m, w in wires():
        products[m, w['device']] = (w['part'], chosen.get((m, w['device'])))
    looks = {(r['machine'], r['camera'], r['check']) for r in rows('Control/looks.csv')}
    looks &= {(r['machine'], r['camera'], r['check']) for r in rows('Control/vision.csv')}
    meters = {(r['machine'], r['check']) for r in rows('Control/looks.csv') if r['by'] == 'meter'}
    axes = {
        r['axis']: [(r['machine'], n) for n in re.split(', | \\+ ', r['items'])]
        for r in rows('data/axes.csv')
        if r['motor']
    }
    logic = {r['name'] for r in rows('Electrical/Safety/logic.csv')}
    want = {
        (r['module'], r['chain']) for r in rows('study/R51/power/hazards.csv') if r['chain'] not in ('coast', 'pinch')
    }
    got = [(r['machine'], r['duty']) for r in W]
    bad = [f'{m} {d}: not decided' for m, d in sorted(want - set(got))]
    bad += [
        f'{m} {d}: decided twice, or no duty' for m, d in sorted({v for v in got if got.count(v) > 1 or v not in want})
    ]
    for r in W:
        lost = [
            f'{v}: not there' if r['kind'] != 'sensor' else v
            for v in signal_missing(r, uses, products, looks, meters, axes, logic)
        ]
        if not r['proves'] or not r['limit'] or (r['kind'] == 'sensor') != (r['decision'] != 'existing signal'):
            lost.append('row not complete')
        if r['decision'] == 'duct':
            lost += air_switch(r)
        elif r['decision'] == 'on the machine':
            lost += eye(r)
        bad += [f"{r['machine']} {r['duty']}: {v}" for v in lost]
    old = sum(w['device'].endswith(' watch') for _, w in wires())
    if old != sum(r['decision'] == 'duct' for r in W):
        bad.append(f'{old} wires of monitoring switches, wires.csv is older than inputs/watches.csv')
    return judge(
        'electrical.watches_placed',
        AREA,
        'Monitoring duties without a signal, a product, a place or holes',
        len(bad),
        'faults',
        0,
        'lower',
        '; '.join(bad[:3]) or f'{len(W)} duties decided',
        'inputs/watches.csv against wiring, camera checks, price list, holes and every recorded move',
        'Limits marked as assumed have to be read at the first machine.',
    )


def leakage():
    papers = {r['earth_leakage'] for r in rows('Papers/Electrician/circuits.csv') if r['earth_leakage']}
    parts = {
        m[0]
        for r in rows('Electrical/terminals_to_buy.csv')
        if 'esidual' in r['item']
        for m in [re.search(r'\d+ mA', r['item'])]
        if m
    }
    return judge(
        'electrical.leakage_agrees',
        AREA,
        'Different earth leakage ratings in papers and parts',
        len(papers ^ parts),
        'values',
        0,
        'lower',
        f'papers {papers}, parts {parts}',
        'the same rating must appear in both',
    )


def bus():
    """Time to ask every module on the fullest RS485 line once. Modbus RTU, 11 bits per character."""
    lines = {}
    for r in rows('Control/address.csv'):
        lines[r['line']] = lines.get(r['line'], 0) + 1
    line, n = max(lines.items(), key=lambda kv: kv[1])
    each = (8 + 5 + 16) * 11 / BAUD + 2 * 0.00175 + 0.005  # question, answer, two pauses, 5 ms for the module to answer
    return judge(
        'electrical.bus_scan',
        AREA,
        'Time to read all modules of the fullest sensor line once',
        n * each * 1000,
        'ms',
        500,
        'lower',
        f'line {line}, {n} modules',
        'Modbus RTU at 115,200 baud',
        'Fast stops must not rely on this line. The 5 ms answer time is an assumption.',
    )


def inrush():
    """Main switch against the sum of all supplies."""
    buy = rows('Electrical/terminals_to_buy.csv')
    watt = lambda r: num((re.search(r'(\d+) W', r['item']) or [0, 0])[1]) * num(r['quantity'])
    total = sum(watt(r) for r in buy if re.search(r'V (motor )?supply', r['item'])) / 0.92
    amps = total / (3 * 230)
    return judge(
        'electrical.main_current',
        AREA,
        'Current of all supplies at full power, per phase',
        amps,
        'A',
        50,
        'lower',
        f'{total / 1000:.1f} kW',
        'I = P/(3·230 V), balanced phases, 50 A filter',
    )


def cabinets():
    """Do the lists of the three cabinets hold everything that the other tables need, without two devices in one place?"""
    try:
        lay, wires_, ends = (rows(f'Electrical/Cabinets/{n}.csv') for n in ('layout', 'connections', 'terminals'))
        warm = rows('Electrical/Cabinets/heat.csv')
    except FileNotFoundError:
        return missing(
            'electrical.cabinet_layout',
            AREA,
            'Faults in the lists of the cabinets',
            'IEC 60204-1 17.2',
            'No cabinet lists.',
        )
    bad = []
    place = {(r['cabinet'], r['device']) for r in lay}
    bad += [
        f"{r['device']} stands twice in {r['cabinet']}"
        for r in lay
        if sum(q['device'] == r['device'] and q['cabinet'] == r['cabinet'] for q in lay) > 1
    ]
    B = [(r['cabinet'], r['on'], num(r['x']), num(r['y']), num(r['width']), num(r['height']), r['device']) for r in lay]
    bad += [
        f'{a[6]} on {b[6]}'
        for i, a in enumerate(B)
        for b in B[i + 1 :]
        if a[:2] == b[:2]
        and a[2] < b[2] + b[4] - 0.1
        and b[2] < a[2] + a[4] - 0.1
        and a[3] < b[3] + b[5]
        and b[3] < a[3] + a[5]
    ]
    bad += [
        f'{b[6]} outside'
        for b in B
        if b[2] < 0 or b[3] < 0 or b[1] == 'plate' and (b[2] + b[4] > 750 or b[3] + b[5] > 1150)
    ]
    drives = rows('Electrical/drives.csv')
    need = {(d['drive'][:2], d['drive'].split('.')[0]) for d in drives}
    need |= {
        (c['cabinet'], 'G:' + c['circuit'])
        for c in rows('Electrical/circuits.csv')
        if ' V ' in c['supply'] and '230 V' not in c['supply']
    }
    need |= {('power', 'FB:' + c['circuit']) for c in rows('Electrical/circuits.csv')}
    need |= {('power', c['residual_device']) for c in rows('Electrical/circuits.csv')}
    need |= {('power', d) for d in ('K1', 'K2', 'A1', 'Q0', 'Z1', 'G9')}
    bad += [f'{d} has no place in {c}' for c, d in sorted(need - place)]
    bad += [
        f"wire {w['wire']} has an open end"
        for w in wires_
        if not all(w[k].strip() for k in ('from_device', 'from_terminal', 'to_device', 'to_terminal', 'colour', 'mm2'))
    ]
    text = {w['from_device'] + '|' + w['from_terminal'] for w in wires_} | {
        w['to_device'] + '|' + w['to_terminal'] for w in wires_
    }
    for d in drives:
        u, a = (d['drive'].split('.') + [''])[:2]
        bad += (
            [f"{d['drive']} has no motor wire"]
            if f'{u}|motor plug {a}' not in text and f'{u}|U V W PE' not in text
            else []
        )
        bad += (
            [f"{d['drive']} has no home switch"]
            if a and not any(t.startswith(u + '|') and t.endswith(f' {a}DI1') for t in text)
            else []
        )
    blade = {f['feed']: f for f in rows('Electrical/feeds.csv') if f['protection'] == 'blade fuse'}
    bad += [f'{f} has no fuse place' for f in blade if f not in {e['feed'] for e in ends}]
    bad += [
        f"{e['block']}.{e['number']} used twice"
        for e in ends
        if sum(q['block'] == e['block'] and q['number'] == e['number'] for q in ends) > 1
    ]
    use = {}
    for w in wires_:  # a clamping point of a rail terminal or a screw of a bar takes one wire
        for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
            if re.fullmatch(r'PE\d|X0B|X0V|XH|XZ|X24[CF]|D\d-F\d[+-]', d):
                use[w['cabinet'], d, t] = use.get((w['cabinet'], d, t), 0) + 1
    bad += [f'{k[0]} {k[1]}:{k[2]} holds {n} wires' for k, n in use.items() if n > 1]
    bars = {}
    earthed = {e['part'] for e in rows('Electrical/Cabinets/earth.csv')}
    for e in rows('Electrical/Cabinets/earth.csv'):
        for k in (e['part'], e['to']):
            bars[k] = bars.get(k, 0) + 1
    bad += [f'{k} holds {n} wires on 24 screws' for k, n in bars.items() if k.startswith('frame bar') and n > 24]
    bad += [
        f'{r} is not earthed'
        for r in {m for q in rows('Electrical/rails.csv') for m in q['serves'].split()}
        if f'machine {r}' not in earthed
    ]
    bad += [
        f"{h['cabinet']} gets {h['inside_C_with_fans']} C"
        for h in warm
        if num(h['inside_C_with_fans']) > num(h['limit_C'])
    ]
    return judge(
        'electrical.cabinet_layout',
        AREA,
        'Faults in the lists of the cabinets: places, wires with two ends, fuse numbers, heat',
        len(bad),
        'faults',
        0,
        'lower',
        '; '.join(bad[:3]),
        'IEC 60204-1 11.2 and 17.2, 3.1 W per m3/h and K',
        f'{len(lay)} devices, {len(wires_)} wires. Sizes marked as assumption in cabinets.py have to be measured on the real parts.',
    )


def stop_feed():
    """Brakes and other loads that a stop has to switch off: do they hang on the plus that the contactors take away, and does its fuse carry them?"""
    bad, seen = [], 0
    feeds = {f['feed']: f for f in rows('Electrical/feeds.csv')}
    for f in sorted(glob.glob(str(DESIGN / 'Machines/*/cores*.csv'))):
        machine, name = f.replace('\\', '/').split('/')[-2:]
        rail = machine + name[5:-4].replace('_', '-')
        W = {w['device']: w for w in rows(f.replace('cores', 'wires'))}
        amps = 0.0
        for c in rows(f):
            if not c['use'].startswith('common contact for '):
                continue
            d = c['use'][19:]
            if c['device_terminal'] == '24S+':
                amps = max(amps, num(W[d]['amps']))
            if re.search(r'brake|magnet|solenoid|hoist', d + W[d]['signal'], re.I):
                seen += 1
                if c['device_terminal'] != '24S+':
                    bad.append(f'{rail} {d} on {c["device_terminal"]}')
        q = feeds[f'{rail} switched']
        if amps > num(q['load_A']) + 1e-6 or num(q['load_A']) > num(q['protection_A']):
            bad.append(f"{rail}: {amps:g} A on a feed planned for {q['load_A']} A with {q['protection_A']} A")
    return judge(
        'electrical.stop_feed',
        AREA,
        'Brakes, magnets and solenoids that a stop does not switch off, or whose fuse is too small',
        len(bad) if seen else None,
        'loads',
        0,
        'lower',
        '; '.join(bad[:3]),
        'cores.csv against feeds.csv',
        f'{seen} loads looked at',
    )


def home_switches():
    """A lever switch may work 60 times a minute under load (Omron SS). Does every axis that turns faster have a sensor without contact, wired as one, and one to buy?"""
    ax = {a['axis']: a for a in rows('data/axes.csv')}
    fast, bad = {}, []
    kind = {}
    for w in (
        rows('Electrical/Cabinets/connections.csv') if (DESIGN / 'Electrical/Cabinets/connections.csv').exists() else []
    ):
        for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
            if d.startswith('home switch '):
                kind.setdefault(d[12:], set()).add(t)
    for h in rows('Electrical/home_switches.csv'):
        a = ax.get(h['axis'])
        if not a or a['dir'] != 'r' or not a['motor'].startswith('CS-') or not a['motor_rpm']:
            continue
        ratio = re.search(r'(\d+):1', a['gearing'])
        v = num(a['motor_rpm']) / (num(ratio[1]) if ratio else 1)
        if v <= 60:
            continue
        fast[h['axis']] = v
        if 'inductive' not in h['mount']:
            bad.append(f"{h['axis']} has a lever switch at {v:.0f} turns a minute")
        if kind and not {'+', '-'} <= kind.get(h['axis'], set()):
            bad.append(f"{h['axis']} is not wired with three wires")
    if sum(
        num(r['quantity'])
        for r in rows('Electrical/terminals_to_buy.csv')
        if r['item'].startswith('Home sensor without contact')
    ) < len(fast):
        bad.append('too few sensors on the buying list')
    return judge(
        'electrical.home_switch_speed',
        AREA,
        'Fast turning axes with a home switch that wears out or does not fit the drive',
        len(bad),
        'axes',
        0,
        'lower',
        '; '.join(bad[:3]),
        'Omron SS data sheet, 60 operations a minute; CL57E manual 2.2.3',
        f'{len(fast)} axes turn faster than 60 a minute',
    )


def run():
    return [
        ampacity(),
        drop(),
        *groups(),
        *protection(),
        total_drop(),
        *contactors(),
        leakage(),
        bought(),
        sensors(),
        watches(),
        cable_room(),
        bus(),
        inrush(),
        missing(
            'electrical.short_circuit',
            AREA,
            'Short-circuit current and breaker selectivity',
            'AS/NZS 3000, needs the feed of the building',
            'No building chosen. A licensed electrician must supply the figure.',
        ),
        cabinets(),
        stop_feed(),
        home_switches(),
        missing(
            'electrical.emc',
            AREA,
            'Disturbance of sensors and cameras by 200 step motors',
            'IEC 61000-6-2/-4',
            'Needs a measurement with motors running (trial T1).',
        ),
    ]
