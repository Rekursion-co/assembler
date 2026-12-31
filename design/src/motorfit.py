"""Can the motor cell build our own motors? The loose parts, the played moves and the stops of the cell against the papers of the motors.

ownmotorcheck.py asks it. It reads the tables of the cell, not the programs that wrote them, and the motors from their sheets and from the tables of the magnetic calculation.
Ten questions: the cups of a rotor, the riser and the screws, the rings of the grinder, the test with its plates and its voltage, the epoxy on the rims, the seats of the two force buttons,
the time in which a stator cools before the wheel comes, how far the strip moves on between two sheets, and the places in the cells, the machines and the extractor where our motors stand,
and whether every small actuator of the cells has the stroke, the speed and the force that its axis asks for.
"""

import collections as C, csv, json, math, pathlib, re, sys
import ownparts

H = pathlib.Path(__file__).resolve().parents[1]
f = lambda v: float(v or 0)
SHARES = {'M42P': 'M42', 'M60S': 'M60F', 'M15L': 'M15'}  # these stand on the ring of another frame with the same bore
PLACED = (
    'M42',
    'M42B',
    'M42P',
    'M57',
    'M57B',
    'M60',
    'M60B',
    'M60F',
)  # square motors that a cell or the extractor screws on by their front
STOCK = 0.05  # mm on the radius that the grinder takes
BUTTON, TALL = (
    'force button F1 44 N',
    4.95,
)  # electronics/F1: its name in the shop list, and mm from its foot to its top
LOOSE = (
    r'(Grind stub|Join riser|Wind riser|Centring plug|Rotor arbor|Cup pin|Cup foil|Test plate|Test hub|Claw set)\b.*'
)


def rd(p):
    return list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))


def read():
    shapes = C.defaultdict(list)
    for r in rd('Motors/data/shapes.csv'):
        shapes[r['name']].append({k: f(v) if k not in ('no', 'name', 'what', 'shape') else v for k, v in r.items()})
    way = C.defaultdict(list)
    for r in rd('Motors/data/moves.csv'):
        to = {a: f(b) for a, b in (p.split('=') for p in r['to'].split(';') if p)}
        way[r['motor'].removesuffix('B')].append((r['station'], r['what'], to, r['act'], r['piece'], r['by'])) if r['motor'].removesuffix('B') + 'B' != r['motor'] else None  # fmt: skip
    q = json.loads((H / 'Control/cells/Motors.json').read_text(encoding='utf-8'))
    rules = [r for r in rd('Control/cells/steps.csv') if r['cell'] == 'Motors']
    return dict(
        cellshapes=dict(shapes),
        cellparts={r['name']: r for r in rd('Motors/data/parts.csv')},
        screws=rd('Motors/data/screws.csv'),
        way=dict(way),
        stops=[r for r in rules if r['do'] in ('person', 'ask', 'count')],
        rules=rules,
        work={w[2]['motor']: w[2] for w in q['work'] if not w[1].startswith('test ')},
        torque={r['motor']: r for r in rd('Control/cells/torque.csv')},
        values=q['values'],
        cools=q['cools'],
        hots=q['hots'],
        strip_wide=f(re.search(r"'(\d+) mm wide", (H / 'src/first_order.py').read_text(encoding='utf-8'))[1]),
        sheets_of_the_cell=(H / 'Motors/build/cut_list.csv').read_text(encoding='utf-8-sig'),
        pieces={(r['motor'], r['piece']): r for r in rd('Motors/data/pieces.csv')},
        cooling={r['motor']: r for r in rd('Motors/data/cooling.csv')},
        process={
            r['name']: f(r['value']) for r in rd('Motors/inputs/process.csv') if re.fullmatch(r'[\d.]+', r['value'])
        },
        stations=rd('Motors/inputs/stations.csv'),
        slot=[float(v) for v in re.search(r'f\.bx\(-([\d.]+), \1, -30, 30, ([\d.]+), ([\d.]+)\)', (H / 'src/units.py').read_text(encoding='utf-8')).groups()],  # fmt: skip
        places=standing(),
        small=little(),
    )


WAITS = {'Axis': 'the axis cell is not in v1'}  # its small actuators wait for their own drawing


def little():
    """Every small actuator of the cells, what it can do and what its place asks for."""
    cells = sorted(p.parents[1].name for p in H.glob('*/data/axes.csv'))
    limits = {r['actuator']: r for r in rd('Motors/inputs/small_limits.csv')}
    return dict(
        limits=limits,
        loads={(r['cell'], r['part']): r for r in rd('Motors/inputs/small_loads.csv')},
        axes={(c, r['axis']): r for c in cells for r in rd(f'{c}/data/axes.csv')},
        parts={(c, r['name']): r['material'] for c in cells for r in rd(f'{c}/data/parts.csv')},
        drawn={k: ownparts.build(k).said['stroke'] for k in limits},
        used=used(),
        creep=max(f(r['value']) for r in rd('Control/cells/steps.csv') if (r['cell'], r['do'], r['axis']) == ('Motors', 'squeeze', 'Runner finger 1')),
    )  # fmt: skip


def used():
    """Axis -> the ends of what the motor cell plays."""
    out = {}
    for r in rd('Motors/data/moves.csv'):
        for n, v in (p.split('=') for p in r['to'].split(';') if p):
            a, b = out.get(n, (0.0, 0.0))
            out[n] = min(a, f(v)), max(b, f(v))
    return out


def small(X, say, waits=None):
    """10 a small actuator has a short stroke, one speed and little force. What its axis asks for is counted at its rod, behind the lever if there is one."""
    Q = X['small']
    for k, r in Q['limits'].items():
        if abs(f(r['stroke_mm']) - Q['drawn'][k]) > 0.01:
            say(k, f"is drawn with {Q['drawn'][k]:g} mm of stroke, and small_limits.csv says {r['stroke_mm']}")
    heavy = max(f(X['pieces'][c, r[4]]['kg']) for c, L in X['way'].items() for r in L if r[5] == 'hand' and (c, r[4]) in X['pieces'])  # fmt: skip
    for (c, n), kind in Q['parts'].items():
        if kind not in Q['limits']:
            continue
        r, who, can = Q['loads'].get((c, n)), f'{c}: {n}', Q['limits'][kind]
        tell = say if c not in WAITS else (lambda w, t: waits.append(f'{w} {t}') if waits is not None else None)
        if r is None:
            on = [a for (d, _), a in Q['axes'].items() if d == c and a['motor'] == kind]
            tell(who, f"nobody has said what it moves. {kind}: {can['stroke_mm']} mm, {can['speed_mm_s']} mm/s, asked are " + ', '.join(f"{a['axis']} {f(a['high']) - f(a['low']):g} mm with {a['speed']} mm/s" for a in on))  # fmt: skip
            continue
        by, a = f(r['lever']), Q['axes'].get((c, r['axis']))
        if r['by'] and (c, r['by']) not in Q['parts']:
            tell(who, f"has no {r['by']}, and it cannot move its axis without")
        force, way, speed = f(r['force_N']), f(r['way_mm']), 0.0
        if a:
            way, speed = f(a['high']) - f(a['low']), f(a['speed'])
            if a['motor'] != kind:
                tell(who, f"{a['axis']} is moved by {a['motor']} in axes.csv")
            if abs(f(a['per_turn']) - by * f(can['lead_mm'])) > 0.002:
                tell(who, f"{a['axis']} moves {a['per_turn']} mm for one turn, screw and lever make {by * f(can['lead_mm']):g}")  # fmt: skip
            if abs(f(a['way'].split()[2])) > 0.5:
                force += f(a['moved_kg']) * (9.81 + f(a['accel']) / 1000)
            low, high = Q['used'].get(r['axis'], (0.0, 0.0)) if c == 'Motors' else (0.0, 0.0)
            low -= Q['creep'] if r['axis'].startswith('Runner finger') else 0.0  # it closes on until it feels the piece
            if low < f(a['low']) - 0.001 or high > f(a['high']) + 0.001:
                tell(who, f"the programs ask {a['axis']} to go from {low:g} to {high:g}, it goes from {a['low']} to {a['high']}")  # fmt: skip
            if r['axis'].startswith('Runner finger') and force < 2 * 1.05 * heavy * math.hypot(9.81, 1.5) / (2 * 0.25) - 0.1:  # fmt: skip
                tell(who, f'presses with {force:g} N in all, and a piece of {heavy:g} kg slips out')
        force = (force + f(r['rub_N'])) * by / (0.9 if r['by'] or by != 1 else 1.0)
        for what, asks, has, unit in (('way', way / by, can['stroke_mm'], 'mm'), ('speed', speed / by, can['speed_mm_s'], 'mm/s'), ('force', force, can['force_N'], 'N')):  # fmt: skip
            if asks > f(has) + 0.001:
                tell(who, f'its rod is asked for {asks:.1f} {unit} of {what}, {kind} has {has}')
    for (c, n), r in Q['loads'].items():
        if (c, n) not in Q['parts'] or Q['parts'][c, n] not in Q['limits']:
            say(f'{c}: {n}', 'stands in small_loads.csv, and the cell has no such actuator')


def standing():
    """Every motor of ours in the drawings of the cells and of the extractor: {(cell, name): (kind, shapes, screws, shapes of all others)}."""
    out = {}
    for d in sorted(H.glob('*/data/shapes.csv')):
        c = d.parents[1].name
        P = {r['name']: r['material'] for r in rd(f'{c}/data/parts.csv')}
        if not {*PLACED} & {*P.values()}:
            continue
        S = C.defaultdict(list)
        for r in rd(f'{c}/data/shapes.csv'):
            S[r['name']].append(r)
        V = C.defaultdict(list)
        for r in rd(f'{c}/data/screws.csv'):
            V[r['parts'].split(' + ')[-1]].append(r)
        for n, k in P.items():
            if k in PLACED:
                out[c, n] = k, S[n], V[n], S
    return out


def edge(r):
    """Lowest and highest corner of one line of shapes.csv."""
    lo, hi = [min(f(r[a + '0']), f(r[a + '1'])) for a in 'xyz'], [max(f(r[a + '0']), f(r[a + '1'])) for a in 'xyz']
    if r['shape'] == 'rod':
        k = max(range(3), key=lambda i: hi[i] - lo[i])
        for i in {0, 1, 2} - {k}:
            lo[i], hi[i] = lo[i] - f(r['r']), hi[i] + f(r['r'])
    return lo, hi


def bar(X, name, what='add'):
    """The upright round shapes of a part, from its lower side: [(x, y, from, to, r, inner)]."""
    L = X['cellshapes'].get(name, [])
    low = min((r['z0'] for r in L if r['what'] == 'add'), default=0.0)
    return sorted((r['x0'], r['y0'], r['z0'] - low, r['z1'] - low, r['r'], r['inner']) for r in L if r['what'] == what and r['shape'] == 'rod' and r['x0'] == r['x1'] and r['y0'] == r['y1'])  # fmt: skip


def middle(X, name, what='cut'):
    """The same, but only those round the middle of the part, from below to above."""
    a = max(bar(X, name), key=lambda q: q[4], default=None)
    return sorted((q for q in bar(X, name, what) if a and math.dist(q[:2], a[:2]) < 0.01), key=lambda q: (q[2], -q[4]))


def cells(X, say):
    W = X['way']
    stop = lambda motor, station, what: ' '.join(r['say'] for r in X['stops'] if r['do'] in ('person', 'ask') and re.fullmatch(r['station'] or '.*', station) and re.fullmatch(r['what'] or '.*', what) and re.fullmatch(r['job'] or '.*', motor))  # fmt: skip
    top = lambda n: max(r['z1'] for r in X['cellshapes'][n] if r['what'] == 'add')
    grind, join = top('Grind disc'), top('Join disc')
    for c, L in W.items():
        if c == 'force block':
            continue
        if c.startswith('test '):  # a motor that a person puts together, then the cell looks at it
            at = lambda what, n=0: next((i for i, r in enumerate(L) if r[1] == what and i >= n), None)  # noqa: B023
            test(X, say, c.removeprefix('test '), L, at, stop, c)
            continue
        m = {a: f(b) for a, b in X['magnetic'][c].items() if re.fullmatch(r'[\d.]+', b or '')}
        step, k = 'cap' in m, SHARES.get(c, c)
        at = lambda what, n=0: next((i for i, r in enumerate(L) if r[1] == what and i >= n), None)  # noqa: B023
        bore, pocket, stack = m['rotor'] + m['gap'] if step else m['bore'], m['half'] - m['yoke'], f(X['pieces'][c, 'stator']['high'])  # fmt: skip
        # 1 the cups of a rotor
        if step:
            cups(X, say, c, m, L, at, stop)
        # 3 the grinding table
        rings(X, say, c, k, step, m, L, at, bore, pocket, stack, grind)
        # 5 the epoxy, and 3 again: a person stands there before the wheel comes
        i, j = at('stator stands true'), at('wheel in')
        if i is None or j is None or i > j or not (at('cures') or 1e9) < i:
            say(c, 'the cell does not stop between the oven and the wheel')
        else:
            t = stop(c, 'grind', 'stator stands true').lower()
            if 'scrape the epoxy' not in t:
                say(c, 'nobody is told to scrape the epoxy off the rims')
            if 'centring plug' not in t:
                say(c, 'nobody is told to set the stator true')
        cold(X, say, c, at, stop)
        strip(X, say, c, m, L)
        # 2 the joining table and 4 the test
        if at('driver over a screw') is not None:
            riser(X, say, c, k, m, L, at, join, stop)
        if at('contacts') is not None:
            test(X, say, c, L, at, stop, c)
    for k in X['torque']:
        if not any(r[1] == 'turns fast' for n in (k, f'test {k}') for r in W.get(n, ())):
            say(k, 'the cell never tests it')
    pads(X, say)
    places(X, say)
    small(X, say)
    store(X, say)
    buttons(X, say)
    # 5 the steps of every kind that gets caps
    for k in sorted({r['motor'] for r in X['steps']}):
        S = [r for r in X['steps'] if r['motor'] == k]
        w = [r['where'] for r in S]
        if 'cell: grind' not in w:  # a pump head, a gear or a fan on a motor that is finished
            continue
        a, b = w.index('cell: coat') if 'cell: coat' in w else 99, w.index('cell: grind') if 'cell: grind' in w else 0
        t = ' '.join(r['work'] + ' ' + r['check'] for r in S[a:b]).lower()
        if 'scrape' not in t:
            say(k, 'no step takes the epoxy off the rims before the bore is ground')
        n = [r['with'] for r in S[a:b] if 'claws M4' in r['with']]
        if not (n and 4 <= f(re.search(r'M4 x (\d+)', n[0])[1]) - f(X['pieces'][X['core'](k), 'stator']['high']) - 1 <= 14):  # fmt: skip
            say(k, 'the claws do not hold the stator on its ring')


def cold(X, say, c, at, stop):
    """7 the stator comes from the oven with 200 °C, and hot its bore is wider. It waits on a block of aluminium, and only then goes to the grinding table."""
    i, j, k = at('cures'), at('stator cools'), at('stator stands true')
    if i is None or j is None or k is None or not i < j < k:
        return say(c, 'the stator does not cool between the oven and the wheel')
    lies = [(r[0], r[3]) for r in X['way'][c] if r[3] in ('put', 'take') and r[4] == 'stator']
    if [q for q in lies if q[0] in ('cool', 'grind')] != [('cool', 'put'), ('cool', 'take'), ('grind', 'put')]:
        say(c, 'the stator does not go over the block to the grinding table')
    need, hot = (f(X['cooling'].get(c, {}).get(n)) for n in ('seconds', 'hot_s'))
    if not need:
        return say(c, 'nobody has calculated how long its stator cools')
    if 'cold' not in stop(c, 'grind', 'stator stands true'):
        say(c, 'nobody is told to feel whether the stator is cold')
    if [r['value'] for r in X['rules'] if r['what'] == 'stator cools' and r['do'] == 'wait'] != [
        'hot_s',
        'cool_s-hot_s',
    ]:
        say(c, 'the control program does not wait for the stator to cool')
    got = f(X['cools'].get(c))
    if got < need - 0.5:
        say(c, f'the control program lets the stator cool {got:g} s, and it needs {need:g}')
    if f(X['hots'].get(c)) < hot - 0.5 or not hot:
        say(
            c,
            f"the control program lets a person in after {f(X['hots'].get(c)):g} s, and the stator is hot for {hot:g}",
        )
    # a rough count, without the program that wrote the table: one lump of steel on a block that stays cold, with half the air below it, 16 W/(m2 K) above, and 40 % off for a doubt
    p, q = X['process'], X['pieces'][c, 'stator']
    wide, high = 2 * f(q['half']), f(q['high'])
    skin = (0.6 * wide**2 + 4 * wide * high) * 1e-6
    down = f(q['kg']) / (7350 * high * 1e-3) / (0.1e-3 / 0.028 + 0.6e-3 + high * 1e-3 / 3 / p['through_W_mK'])
    fast = 0.6 * f(q['kg']) * 460 / (16 * skin + down)
    least = lambda to: fast * math.log((200 - p['cell_C']) / (to - p['cell_C']))
    if need < least(p['grind_C']) or hot < least(60):
        say(
            c,
            f"{need:g} s are too short for its stator, or {hot:g} s for a hand. A rough count gives {least(p['grind_C']):.0f} and {least(60):.0f} at least",
        )


def strip(X, say, c, m, L):
    """8 how far the feed roll moves the strip on: a sheet that lies over the hole of the one before is not whole, and a long way is waste."""
    roll = 2 * max(r['r'] for r in X['cellshapes']['Feed roll'] if r['what'] == 'add')
    way = lambda deg: math.pi * roll * deg / 360
    half, core = m['half'], m['rotor'] if 'rotor' in m else m['flat']
    for r in L:
        if r[1] == 'strip moves on' and not 1.5 < way(r[2]['Cut feed']) - half - core < 4:
            say(
                c,
                f"the strip moves on {way(r[2]['Cut feed']):.1f} mm, its sheets of stator and rotor need {half + core + 2:.1f}",
            )
    for k, p in X['work'].items():
        if X['core'](k) == c and not 1.5 < way(p['feed_same']) - 2 * half < 4:
            say(k, f"the strip moves on {way(p['feed_same']):.1f} mm, two sheets of its stator need {2 * half + 2:.1f}")
    if (
        f(next(r for r in X['cellparts'].values() if r['name'] == 'Coil hub')['size'].split('x')[0])
        < X['strip_wide'] - 0.1
    ):
        say(c, 'the strip on the order is wider than the hub of its coil')


def places(X, say):
    """9 where our motors stand: drawn as large as they are, screws that end before the winding, nothing else in their place, and the room at the places that no cell draws."""
    F = {r['motor']: r for r in X['front']}
    for (c, n), (kind, S, V, others) in X['places'].items():
        q, who = F[kind], f'{c}: {n}'
        body = next((edge(r) for r in S if r['what'] == 'add' and r['shape'] == 'box'), None)
        if body is None:
            say(kind, f'{who} is drawn round')
            continue
        L = [b - a for a, b in zip(*body)]
        k = min(range(3), key=lambda i: abs(L[i] - f(q['long'])))
        if abs(L[k] - f(q['long'])) > 0.15 or any(abs(L[i] - f(q['wide'])) > 0.2 for i in range(3) if i != k):
            say(kind, f'{who} is drawn as {" x ".join(f"{v:g}" for v in L)}, the motor has {q["wide"]} x {q["wide"]} x {q["long"]}')  # fmt: skip
        for s in V:
            way = [f(v) for v in s['way'].split()]
            if way[k]:
                tip = f(s['xyz'[k]]) + way[k] * (f(s['long']) + f(s['sink']))
                deep = tip - body[0][k] if way[k] > 0 else body[1][k] - tip
                if deep > f(q['screw_in']) + 0.05:
                    say(kind, f'{who}: a screw goes {deep:.1f} into the cap, {q["screw_in"]} are allowed')
        own = [edge(r) for r in S if r['what'] == 'cut']
        for m, R in others.items():
            if m == n:
                continue
            holes = own + [edge(r) for r in R if r['what'] == 'cut']
            for r in R:
                if r['what'] != 'add' or f(r['inner']):
                    continue
                lo, hi = edge(r)
                a, b = [max(u, v) + 0.06 for u, v in zip(lo, body[0])], [min(u, v) - 0.06 for u, v in zip(hi, body[1])]
                if all(u < v for u, v in zip(a, b)) and not any(all(p <= u and v <= t for p, t, u, v in zip(*h, a, b)) for h in holes):  # fmt: skip
                    say(kind, f'{who} and {m} are in the same place')
                    break
    # the heads of two machines: a slot that is open at two sides
    half, low, high = X['slot']
    for r in X['replaces']:
        q = F.get(r['made'])
        if r['bought'].startswith('17HS08') and (f(q['long']) > high - low - 0.5 or f(q['wide']) > 2 * half - 0.5):
            say(r['made'], f"does not go into the slot of the two heads, {2 * half:.1f} x {high - low:.1f}")
        for s in X['stations']:
            if s['kind'] == r['kind'] and r['made'] in PLACED:
                left = f(s['room_mm']) - f(s['extra_mm']) - f(q['long'])
                if left < 1:
                    say(r['made'], f"{s['kind']}: {left:.1f} mm are left behind the motor, 1 at least")


def cups(X, say, c, m, L, at, stop):
    n, foil = int(2 * m['units']), 0.1
    a, i, b = at('rotor stack is complete'), at('foils go between the cups'), next((i for i, r in enumerate(L) if r[3] == 'take' and r[4] == 'cups'), None)  # fmt: skip
    if a is None or i is None or b is None or not a < i < b:
        say(c, 'the cell does not stop for the foils between the cups')
    elif 'foil' not in stop(c, 'cut', 'foils go between the cups'):
        say(c, 'nobody is told to lay the foils between the cups')
    # the sheets as the control program counts them, against the room that the magnets leave
    sys.path.append(str(H / 'Control'))
    import jobs

    for k, p in X['work'].items():
        if X['core'](k) != c:
            continue
        got = C.Counter(cup for cup, _ in jobs.rotor_sheets(X, p))
        want = round(m['cap'] * 0.96 / 0.35)
        if len(got) != n or any(abs(v - want) > 0 for v in got.values()) or sum(got.values()) >= len(jobs.sheets(X, p)):
            say(k, f'the cell cuts {sum(got.values())} sheets in {len(got)} cups for a rotor that needs {n} x {want}')
        if p['foils'] != n - 1:
            say(k, f"the cell asks for {p['foils']} foils between {n} cups")
        t = ' '.join(r['value'] for r in X['steps'] if r['motor'] == k and r['where'] == 'cell: cut')
        if f'{n} cups of {want} sheets' not in t:
            say(k, 'the steps have another number of rotor sheets than the cell cuts')
    high = n * m['cap'] + (n - 1) * foil
    if abs(f(X['pieces'].get((c, 'cups'), {}).get('high')) - high) > 0.01:
        say(c, 'the pile of cups is as high as another rotor')
    down = [r[2]['Press Z'] for r in L if r[1] == 'hot plate down']
    if len(down) != 2 or abs(down[1] - down[0] - (f(X['pieces'][c, 'stator']['high']) - high)) > 0.01:
        say(c, 'the press looks for the cups at another height')
    k = SHARES.get(c, c)
    F = [q for q in X['cellshapes'] if re.fullmatch(rf'Cup foil {k}( \d+)?', q)]
    good = [q for q in F for b in bar(X, q) if abs(b[3] - b[2] - foil) < 0.01 and b[4] >= m['rotor'] and m['shaft'] / 2 < b[5] < m['shaft'] / 2 + 0.6]  # fmt: skip
    if len(good) < n - 1:
        say(c, f'{len(good)} foils that fit lie in the cell, a rotor needs {n - 1}')
    p = bar(X, f'Cup pin {c}')
    if not p or abs(p[0][4] - m['shaft'] / 2) > 0.02 or not 0.6 * high < p[0][3] < high - 0.3:
        say(c, 'no pin holds the cups in line, or it stands out of them under the press')


def rings(X, say, c, k, step, m, L, at, bore, pocket, stack, floor):
    s, p = f'Grind stub {k}', f'Centring plug {k}'
    if s not in X['cellshapes'] or p not in X['cellshapes']:
        return say(c, 'no ring and plug for its bore on the grinding table')
    hole, plug, seat = middle(X, s)[0][4], bar(X, p), max(q[3] for q in bar(X, s))
    if not pocket + 0.3 <= hole <= m['half'] - 0.3:
        say(c, 'the ring of the grinder carries more than the bare rim of the stator')
    low, up = max(plug, key=lambda q: q[4]), sorted(q for q in plug if q[2] < seat < q[3])
    if not 0.004 < hole - low[4] < 0.025 or low[3] > seat:
        say(c, 'the centring plug does not fit its ring')
    if not up or not STOCK < bore - up[0][4] < STOCK + 0.03:
        say(c, 'the centring plug does not fit the bore as the laser leaves it')
    if abs(f(X['pieces'][c, 'stator']['inner']) - bore) > 0.01:
        say(c, 'the cell grinds another bore')
    wheel = next(r for r in X['cellshapes']['Grinding wheel'] if r['what'] == 'add')
    size = next((f(r[5].split()[-1]) for r in L if r[3] == 'fit' and r[4] == 'Grinding wheel'), wheel['r'])
    i = at('wheel in')
    Z = [r[2]['Grind Z'] for r in L[i : at('wheel out', i)] if 'Grind Z' in r[2]]
    X_ = [r[2]['Grind X'] for r in L[i : at('wheel out', i)] if 'Grind X' in r[2]]
    if wheel['z0'] - max(Z) > floor + seat - 2 or wheel['z1'] - max(Z) < floor + seat or wheel['z0'] - min(Z) < floor + seat + stack - 0.5:  # fmt: skip
        say(c, 'the wheel does not pass the whole bore')
    if wheel['z0'] - max(Z) < floor or abs(max(X_) + size - bore) > 0.01 or max(X_) + size > hole:
        say(c, 'the wheel runs into the ring or the table')
    if step:
        a, i = bar(X, f'Rotor arbor {c}'), at('wheel beside the rotor')
        foot = next((f(r[5].split()[2]) - floor for r in L if r[1] == 'rotor stands on its arbor'), None)
        on = [q for q in a if q[2] == foot]
        if not on or not 0 < m['shaft'] / 2 - on[0][4] < 0.03 or abs(max(q[4] for q in a) - low[4]) > 0.001 or on[0][3] - on[0][2] < 0.8 * stack:  # fmt: skip
            say(c, 'no arbor carries its rotor in the ring of the grinder')
        if i is None:
            return say(c, 'nobody grinds its rotor')
        Z = [r[2]['Grind Z'] for r in L[i : at('wheel out', i)] if 'Grind Z' in r[2]]
        if foot is None or not floor + seat < wheel['z0'] - max(Z) < floor + foot or wheel['z0'] - min(Z) < floor + foot + stack - 0.5:  # fmt: skip
            say(c, 'the wheel does not pass the whole rotor, or it meets the ring')


def riser(X, say, c, k, m, L, at, floor, stop):
    n, front = f'Join riser {k}', next(r for r in X['front'] if r['motor'] == c)
    if n not in X['cellshapes']:
        return say(c, 'it has no riser for the joining table')
    high, holes = max(q[3] for q in bar(X, n)), middle(X, n)
    seat = max(holes, key=lambda q: q[4])
    if high < f(front['shaft_out']) + 1:
        say(c, f"its shaft stands {front['shaft_out']} mm out, and the riser is {high:g} high")
    if not 0.02 <= 2 * seat[4] - f(front['pilot']) <= 0.2 or high - seat[2] < f(front['pilot_high']) + 0.3 or min(q[4] for q in holes) < f(front['shaft']) / 2 + 1:  # fmt: skip
        say(c, 'its front does not go into the riser')
    pins = [q for i in ('', ' 2') for q in bar(X, f'Riser stop {k}{i}')]
    mid = seat[:2]
    if len(pins) != 2 or any(not 0 < abs(q[1] - mid[1]) - q[4] - m['half'] < 0.4 for q in pins):
        say(c, 'nothing holds the motor on the riser against the screwdriver')
    z = [f(r[5].split()[2]) for r in L if r[3] == 'make' and r[4] == 'motor']
    if not z or abs(z[0] - floor - high) > 0.01:
        say(c, 'the program puts the motor at another height than the riser')
    # the places of the four screws, from the sheet of the rear cap, turned under the driver
    s = X['pdf'][c]['rear_cap']
    P = [(q['at']['x'] - s['size'][0] / 2, q['at']['y'] - s['size'][1] / 2) for q in s['rows'] if re.match(r'Ø[\d.]+ for M\d', q['what'])]  # fmt: skip
    bit, disc = X['cellshapes']['Driver bit'][0], X['cellshapes']['Join disc'][0]
    i = at('driver over a screw')
    x = bit['x0'] + L[i][2]['Join X'] - disc['x0'], bit['y0'] - disc['y0']
    hit = set()
    for t in (r[2]['Join C'] for r in L[i : at('head home', i)] if r[1] == 'next screw'):
        a = math.radians(t)
        now = [(p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a)) for p in P]
        hit |= {j for j, p in enumerate(now) if math.dist(p, x) < 0.3}
    if len(P) != 4 or len(hit) != 4:
        say(c, f'the driver meets {len(hit)} of its {len(P)} screws')
    if 'rotor' not in stop(c, 'join', 'rotor stands in the stator').lower():
        say(c, 'nobody is told to put the rotor into the stator')


def test(X, say, c, L, at, stop, job):
    """job: the list. The large motors come from the joining table, the small ones from the bench of a person."""
    first = ('test', 'motor comes from the bench') if job != c else ('join', 'motor goes to the test nest')
    a, b, d = at(first[1]), at('contacts'), at('motor leaves the test nest')
    t = stop(job, *first) + '|' + stop(job, 'test', 'motor leaves the test nest')
    if a is None or d is None or not a < b < d or not re.search('test lead.*clips.*[|].*plug', t):
        say(c, 'nobody is told to put the test lead on and to take it off')
    if 'turn its shaft by hand' not in t.lower():
        say(c, 'nobody turns its shaft by hand before the test')
    pins = X['cellshapes']['Spring contacts']
    pads = [r for r in X['cellshapes'].get('Contact pads', []) if r['r'] > 1.5]
    go = L[b][2].get('Test contacts', 0.0)
    met = [p for p in pins for q in pads if abs(p['x0'] - q['x0']) < 0.3 and abs(p['z0'] - q['z0']) < 0.3 and abs(p['y1'] + go - q['y0']) < 0.05]  # fmt: skip
    if len(met) != 6:
        say(c, f'{len(met)} of the six pins of the test meet a pad')
    made = {r[4]: [f(v) for v in r[5].split()] for r in L if r[3] == 'make' and r[0] == 'test'}
    front, k = next(r for r in X['front'] if r['motor'] == c), SHARES.get(c, c)
    name = f'Test plate {k}'
    if name not in X['cellshapes']:
        say(c, 'no plate carries it over the nest of the test')
    elif {'motor', 'shaft'} <= set(made):
        plate = X['cellshapes'][name]
        body = next(r for r in plate if r['what'] == 'add' and r['shape'] == 'box')
        seat = next(r for r in plate if r['what'] == 'cut' and r['shape'] == 'box')
        spigot = next(r for r in plate if r['what'] == 'add' and r['shape'] == 'rod')
        nest = X['cellshapes']['Test nest']
        face, hole = max(r['z1'] for r in nest if r['what'] == 'add'), max(r['r'] for r in nest if r['what'] == 'cut')
        half = f(X['magnetic'][c]['half'])
        if not 0.04 <= (seat['x1'] - seat['x0']) / 2 - half <= 0.2 or body['z1'] - seat['z0'] < 1.5:
            say(c, 'its plate does not hold it in the middle of the test')
        if not 0.02 <= hole - spigot['r'] <= 0.1:
            say(c, 'its plate does not sit in the hole of the test nest')
        if min((r['r'] for r in plate if r['what'] == 'cut' and r['shape'] == 'rod' and abs(r['y0'] - body['y0'] - (body['y1'] - body['y0']) / 2) < 0.1)) < f(front['shaft']) / 2 + 1:  # fmt: skip
            say(c, 'its shaft does not pass its plate')
        pins = [bar(X, f'Test nest pin{i}') for i in ('', ' 2')]
        holes = [r for r in plate if r['what'] == 'cut' and r['shape'] == 'rod' and r['r'] < 2.5]
        mid = nest[0]['x0'] + (nest[0]['x1'] - nest[0]['x0']) / 2, nest[0]['y0'] + (nest[0]['y1'] - nest[0]['y0']) / 2
        own = (body['x0'] + body['x1']) / 2, (body['y0'] + body['y1']) / 2
        if not all(pins) or any(not any(math.dist((p[0][0] - mid[0], p[0][1] - mid[1]), (q['x0'] - own[0], q['y0'] - own[1])) < 0.02 and 0 < q['r'] - p[0][4] < 0.3 for q in holes) for p in pins):  # fmt: skip
            say(c, 'no two pins hold its plate against turning')
        if abs(made['motor'][2] - face - (seat['z0'] - body['z0'])) > 0.01:
            say(c, 'its motor stands in the air at the test')
        coupling(X, say, c, f(front['shaft']), made['shaft'][2], face - (spigot['z1'] - spigot['z0']), hole)
    # the voltage at two speeds
    order = [at(w) for w in ('contacts', 'turns slowly', 'turns fast', 'contacts back')]
    rule = lambda what, do: [r for r in X['rules'] if r['do'] == do and re.fullmatch(r['what'] or '.*', what) and re.fullmatch(r['job'] or '.*', job)]  # fmt: skip
    if None in order or order != sorted(order) or not (rule('turns slowly', 'mean') and rule('turns fast', 'mean') and rule('turns fast', 'rise')):  # fmt: skip
        return say(c, 'the test does not read its voltage at two speeds')
    if not any('{drag_N}' in r['high'] for r in rule('turns fast', 'watch')):
        say(c, 'the test does not notice a rotor that rubs')
    q = X['torque'].get(c)
    for n, p in X['work'].items():
        if X['core'](n) != c:
            continue
        if not q or 'rise_low' not in p:
            say(n, 'the test has no limits for its voltage')
        elif not max(f(q['less_torque_V']), f(q['weak_magnet_V'])) * (1 + f(q['error_pct']) / 100) < p['rise_low'] < f(q['rise_V']) < p['rise_high']:  # fmt: skip
            say(n, 'the test lets a motor pass that has a fifth less torque')


def coupling(X, say, c, d, end, spigot, hole):
    """Load motor, load hub, test hub, shaft of the motor. end: of the shaft of the motor under test, spigot: the lower end of its plate, hole: radius of the hole of the nest."""
    S = X['cellshapes']
    hubs = {n: middle(X, n) for n in S if n.startswith('Test hub')}
    fits = [n for n, L in hubs.items() if L and abs(2 * L[0][4] - d) < 0.02]
    if not fits or 'Load hub' not in S:
        return say(c, 'no half coupling fits its shaft at the test')
    cut = lambda n: [r for r in S[n] if r['what'] == 'cut']
    solid = lambda n: [r for r in S[n] if r['what'] == 'add']
    at, own = solid('Test hub M42')[0], solid(fits[0])[0]  # that one is drawn at its place, the others lie in the box
    low, top = at['z0'], at['z0'] + own['z1'] - own['z0']
    if not (end <= low + 0.6 and 0.5 <= spigot - top <= 2 and own['r'] < hole - 0.5):
        say(c, 'its half coupling does not sit on its shaft, or it meets the plate or the nest')
    if not any(r['shape'] == 'box' and r['x1'] - r['x0'] > own['r'] for r in cut(fits[0])) or not any(p['parts'] == fits[0] and p['size'] == 'M3' for p in X['screws']):  # fmt: skip
        say(c, 'nothing clamps its half coupling on its shaft')
    mid = solid('Load hub')[0]
    bores = sorted((r for r in cut('Load hub') if abs(r['y0'] - mid['y0']) < 0.01), key=lambda r: r['r'])
    load = [r for r in solid('Load motor') if r['shape'] == 'rod'][0]
    if load['z1'] + 1 > end or abs(bores[0]['r'] - load['r']) > 0.01 or load['z1'] - max(bores[0]['z0'], min(r['z0'] for r in solid('Load hub'))) < 10:  # fmt: skip
        say(c, 'the load hub does not hold on the load motor, or the two shafts meet')
    if end < low - 0.05 and (bores[-1]['r'] < d / 2 + 0.3 or bores[-1]['z0'] > end - 0.5):
        say(c, 'its shaft does not pass the load hub')
    pins = [r for n in ('Load hub pin', 'Load hub pin 2') for r in S.get(n, [])]
    holes = [r for r in cut(fits[0]) if r['shape'] == 'rod' and abs(r['y0'] - own['y0']) > 1]
    if len(pins) != 2 or any(q['z1'] - low < 3 or not any(abs(abs(q['y0'] - mid['y0']) - abs(r['y0'] - own['y0'])) < 0.02 and 0.2 < r['r'] - q['r'] < 0.8 for r in holes) for q in pins):  # fmt: skip
        say(c, 'no two pins turn its half coupling')
    if not all('clamp the test hub' in r['say'].lower() for r in X['stops'] if r['what'] in ('motor goes to the test nest', 'motor comes from the bench')):  # fmt: skip
        say(c, 'nobody is told to clamp the half coupling on its shaft')


def buttons(X, say):
    """Our own force button stands in the pull of the wire and in the torque test. The force has to go through it alone."""
    S = X['cellshapes']
    for n, s, p, axis in (
        ('Wire load cell', 'Load cell seat', 'Wire pad', 'z'),
        ('Load cell', 'Load seat', 'Load pad', 'x'),
    ):
        a, b = axis + '0', axis + '1'
        other = [i for i in 'xyz' if i != axis]
        if X['cellparts'][n]['material'] != BUTTON:
            say(n, 'the bought cell comes after 36 weeks, our own button stands there')
        ring_ = max((r for r in S[n] if r['shape'] == 'rod'), key=lambda r: r['r'])
        pocket = max((r for r in S[s] if r['shape'] == 'rod' and r['what'] == 'cut'), key=lambda r: r['r'])
        floor = min(r[a] for r in S[n])
        off = math.dist([ring_[i + '0'] for i in other], [pocket[i + '0'] for i in other])
        if off > 0.01 or not 0.03 <= pocket['r'] - 19.7 / 2 <= 0.2:  # the bought cell of 19.7 mm is the way back
            say(n, 'the pocket of its seat does not fit our button and the bought one')
        if abs(min(ring_[a], ring_[b]) - min(pocket[a], pocket[b])) > 0.01:
            say(n, 'its ring does not stand on the floor of its seat')
        slots = [r for r in S[s] if r['what'] == 'cut' and r['shape'] == 'box']
        for r in (r for r in S[n] if r['shape'] == 'box'):  # neck and tail of the board
            free = lambda q: q[a] <= r[a] - 0.2 and all(
                q[i + '0'] <= r[i + '0'] - (0.2 if i != 'y' else 0)
                and r[i + '1'] + (0.2 if i != 'y' else 0) <= q[i + '1']
                for i in other
            )  # noqa: B023
            far = max(math.dist([r[i + e] for i, e in zip(other, c)], [pocket[i + '0'] for i in other]) for c in ('00', '01', '10', '11'))  # fmt: skip
            if not any(map(free, slots)) and far > pocket['r'] + 0.6:
                say(n, 'the neck or the tail of its board has no room in the seat')
                break
        solid = min(r[a] for r in S[p] if r['what'] == 'add' and not r['inner'])
        if abs(solid - floor - TALL) > 0.01:
            say(n, 'its pad does not lie on the button')
    # the arm of the load meets the lip before the button gets too much
    lip = max(r['x1'] for r in S['Load seat'] if r['what'] == 'add')
    arm = min(r['x0'] - (0 if r['x0'] != r['x1'] else r['r']) for r in S['Load plunger'] if r['r'] > 3)
    if not 0 < arm - lip or 57.0 + 23.5 * (arm - lip) > 66:
        say(
            'Load cell',
            f'the lip of its seat stops the arm {arm - lip:.2f} mm late: the button gets more than 66 N, or the force goes past it',
        )


def pads(X, say):
    """Way for way: the plug of the motor against the lead, and the lead against the pads."""
    lead = X['cellparts'].get('Test lead')
    if not lead:
        return say('test', 'the cell has no test lead')
    now = dict(re.findall(r'(\d) to (?:pad )?([AB][+-])', lead['note'].replace('Way ', '')))
    for r in X['steps']:
        if 'crimp the motor plug' in r['work'] and '1 B-' in r['value']:
            if dict(re.findall(r'(\d) ([AB][+-])', r['value'])) != now:
                say(r['motor'], 'the ways of its plug are not those of the test lead')
    if not any('B-' in r['value'] for r in X['steps']):
        say('test', 'no step says how the plug of a motor is wired')
    price = next((r for r in X['prices'] if r['item'] == lead['item']), {}) if 'item' in lead else {}
    text = price.get('source', '') + ' '.join(r['source'] for r in X['prices'] if r['item'] == lead['material'])
    if '43025-0800' not in text or not any(r['part_number'] == '43020-0801' for r in X['own_bought']):
        say('test', 'the socket of the test lead has no number, or it does not take the plug of the motors')


def store(X, say):
    """Every loose part lies in the box or on its table, has a sheet or a line of the shop list, and is there once at least."""
    side = lambda n: [(min(r[a + '0'] - (r['r'] if a != 'z' and r['shape'] == 'rod' else 0) for r in X['cellshapes'][n] if r['what'] == 'add'), max(r[a + '1'] + (r['r'] if a != 'z' and r['shape'] == 'rod' else 0) for r in X['cellshapes'][n] if r['what'] == 'add')) for a in 'xyz']  # fmt: skip
    if 'Change box' not in X['cellshapes']:
        return say('box', 'the loose parts of the cell have no place')
    box = side('Change box')
    for n, r in X['cellparts'].items():
        if not re.fullmatch(LOOSE, n) and n not in ('Port rest', 'Pad block', 'Contact pads', 'Test lead'):
            continue
        inside = all(a[0] - 0.01 <= b[0] and b[1] <= a[1] + 0.01 for a, b in zip(box, side(n)))
        if (
            re.fullmatch(LOOSE, n)
            and not inside
            and r['group'] == 'base'
            and n not in ('Test plate M42', 'Test hub M42')
        ):  # that one lies on the nest
            say('box', f'{n} lies outside of the box')
        if r['make'] == 'buy' and not any(p['item'] == r['material'] and p['source'] for p in X['prices']):
            say('box', f'{n} is in no shop list')
        if r['make'] != 'buy' and not re.search(rf'(?:^|[,+" ]){re.escape(n)}(?:[,+" ]|$)', X['sheets_of_the_cell'], re.M):  # fmt: skip
            say('box', f'{n} has no sheet')


def plants(plant):
    """Faults for each of the five questions. plant(what, change, word) of ownmotorcheck.py."""

    def way(c, change, only=lambda r: True):
        """Changes the played moves of one motor. change gives the new row, or None for no row."""

        def go(Y):
            Y['way'][c] = [q for q in (change(r) if only(r) else r for r in Y['way'][c]) if q]

        return go

    def shape(name, n=0, what='add', **d):
        def go(Y):
            r = [r for r in Y['cellshapes'][name] if r['what'] == what][n]
            for a, v in d.items():
                r[a] += v

        return go

    named = lambda *t: lambda r: r[1] in t
    axis = lambda a, d: lambda r: (*r[:2], r[2] | {a: r[2][a] + d} if a in r[2] else r[2], *r[3:])

    def gone(word):
        def go(Y):
            for n in [n for n in Y['cellshapes'] if n.startswith(word)]:
                del Y['cellshapes'][n], Y['cellparts'][n]

        return go

    def unsaid(what, a, b=''):
        def go(Y):
            for r in Y['stops']:
                if r['what'] == what:
                    r['say'] = re.sub(a, b, r['say'])

        return go

    def step(kind, a, b, col='work'):
        def go(Y):
            hit = [r for r in Y['steps'] if r['motor'] == kind and re.search(a, r[col])]
            assert hit, f'{kind} has no step with {a}'
            for r in hit:
                r[col] = re.sub(a, b, r[col])

        return go

    def par(kind, **v):
        def go(Y):
            Y['work'][kind] = Y['work'][kind] | v

        return go

    # 1 the cups of a rotor
    plant('no stop for the foils', way('M42', lambda r: None, named('foils go between the cups')), 'does not stop for the foils')  # fmt: skip
    plant('a stop that does not name the foils', unsaid('foils go between the cups', 'foils?|foil', 'paper'), 'lay the foils')  # fmt: skip
    plant('a rotor with the sheets of the stator', par('M42', cup_high=6.8), 'sheets in')
    plant('two cups in place of four', par('M57', cups=2), 'sheets in')
    plant('one foil too few asked for', par('M42P', foils=0), 'foils between')
    plant('no foil in the cell', gone('Cup foil M57'), 'foils that fit')
    plant('foils that do not go over the pin', lambda Y: [r.update(inner=2.0) for n in Y['cellshapes'] if n.startswith('Cup foil M42') for r in Y['cellshapes'][n]], 'foils that fit')  # fmt: skip
    plant('a pin that stands out of the cups', shape('Cup pin M42', z1=9.0), 'stands out')
    # 2 the joining table
    plant(
        '45 degrees for the screws of the M57',
        way('M57', axis('Join C', -12.0), named('next screw')),
        'the driver meets',
    )
    plant('a motor that stands on the bare table', way('M42', lambda r: (*r[:5], '5610 430 1000') if r[3] == 'make' and r[4] == 'motor' else r), 'another height')  # fmt: skip
    plant('a riser that is lower than the shaft', shape('Join riser M60F', z1=-5.0), 'the riser is')
    plant('no riser for the M57', gone('Join riser M57'), 'no riser')
    plant('a seat for another front', shape('Join riser M57', 1, 'cut', r=-1.0), 'does not go into the riser')
    # 3 the grinding table
    plant('no plug for the M60', gone('Centring plug M60'), 'no ring and plug')
    plant('a plug 0.1 too thin', shape('Centring plug M42', 1, r=-0.1), 'does not fit')
    plant(
        'a stator that nobody sets true',
        unsaid('stator stands true', '(?i)centring plug', 'eye'),
        'set the stator true',
    )
    plant('the wheel 6 mm too low', way('M42', axis('Grind Z', 6.0)), 'wheel')
    plant('claws that are too short', step('M57', r'M4 x \d+', 'M4 x 20', 'with'), 'claws')
    plant('a rotor without its arbor', gone('Rotor arbor M57'), 'no arbor')
    # 4 the test
    plant('no pads for the six pins', gone('Contact pads'), 'of the six pins')
    plant('pads 2 mm beside the pins', lambda Y: [r.update(x0=r['x0'] + 2, x1=r['x1'] + 2) for r in Y['cellshapes']['Contact pads']], 'of the six pins')  # fmt: skip
    plant(
        'a plug with two ways swapped', step('M42', '3 A-, 4 A[+]', '3 A+, 4 A-', 'value'), 'not those of the test lead'
    )
    plant('a lead that nobody puts on', unsaid('motor goes to the test nest', '(?i)test lead', 'motor'), 'test lead on')
    plant('no test lead in the cell', lambda Y: Y['cellparts'].pop('Test lead'), 'no test lead')
    plant('no plate for the M36', gone('Test plate M36'), 'no plate')
    plant('a plate that is 1 mm too wide inside', shape('Test plate M57', 1, 'cut', x0=-1.0, x1=1.0), 'in the middle of the test')  # fmt: skip
    plant('a plate for another nest', shape('Test plate M60', r=0.2), 'hole of the test nest')
    plant('a plate that lies loose', gone('Test nest pin 2'), 'against turning')
    plant('no half coupling of 14 mm', gone('Test hub M60'), 'no half coupling')
    plant('a half coupling without its screw', lambda Y: Y.update(screws=[r for r in Y['screws'] if r['parts'] != 'Test hub M57']), 'nothing clamps')  # fmt: skip
    plant('a half coupling that is 2 mm too high', shape('Test hub M57', z1=2.0), 'meets the plate')
    plant('a load hub without its pins', gone('Load hub pin'), 'no two pins turn')
    plant('a load motor with its whole shaft', shape('Load motor', 1, z1=6.7), 'two shafts meet')
    plant('nobody puts the half coupling on', unsaid('motor comes from the bench', '(?i)test hub', 'coupling'), 'clamp the half coupling')  # fmt: skip
    plant('a motor that floats over its plate', shape('Test plate M20', 1, 'cut', z0=-1.0), 'stands in the air')
    plant('the M20 is never tested', lambda Y: Y['way'].pop('test M20'), 'never tests it')
    plant('nobody turns the shaft first', unsaid('motor comes from the bench', '(?i)turn its shaft by hand', 'look at it'), 'shaft by hand')  # fmt: skip
    plant('one speed in place of two', way('M42', lambda r: None, named('turns slowly')), 'at two speeds')
    plant('nobody reads the voltage', lambda Y: Y.update(rules=[r for r in Y['rules'] if r['do'] != 'rise']), 'at two speeds')  # fmt: skip
    plant('nobody looks how hard it turns', lambda Y: [r.update(high='30') for r in Y['rules'] if r['what'] == 'turns fast'], 'rotor that rubs')  # fmt: skip
    plant('limits that let 25 % less pass', par('M57', rise_low=6.2), 'a fifth less torque')
    # the two force buttons
    plant('the bought load cell again', lambda Y: Y['cellparts']['Load cell'].update(material='load cell FX293X-040B-0010-L'), '36 weeks')  # fmt: skip
    plant('a pocket of 19.3 mm', shape('Load cell seat', 0, 'cut', r=-0.28), 'the pocket of its seat')
    plant('no way for the neck of its board', shape('Load seat', 1, 'cut', z0=4.0, z1=-4.0), 'neck or the tail')
    plant('a pocket that is 0.3 deeper', shape('Load cell seat', 0, 'cut', z0=-0.3), 'floor of its seat')
    plant('a pad 0.5 mm above the button', shape('Wire pad', 1, z0=0.5), 'pad does not lie')
    plant('a lip 0.5 mm farther away', shape('Load seat', 1, x1=-0.5), 'more than 66 N')
    plant('a lip that the arm always meets', shape('Load seat', 1, x1=0.3), 'more than 66 N')
    # 7 the hot stator
    plant(
        'a stator that comes hot to the wheel',
        way('M42', lambda r: None, named('stator cools')),
        'does not cool between',
    )
    plant('a wait after the wheel', way('M57', lambda r: (r[0], 'stator stands true', *r[2:]) if r[1] == 'stator cools' else (r[0], 'stator cools', *r[2:]), named('stator cools', 'stator stands true')), 'does not cool between')  # fmt: skip
    plant('half the time to cool', lambda Y: Y['cools'].update(M57=Y['cools']['M57'] / 2), 'lets the stator cool')
    plant('a table that says a third', lambda Y: [Y['cools'].update(M42=800), Y['cooling']['M42'].update(seconds='800')], 'too short for its stator')  # fmt: skip
    plant('a stator that goes from the oven to the table at once', way('M42', lambda r: None if r[0] == 'cool' and r[1] != 'stator cools' else r), 'does not go over the block')  # fmt: skip
    plant('a person beside the hot stator', lambda Y: Y['hots'].update(M57=300), 'lets a person in after')
    plant('a table that says it is cool after two minutes', lambda Y: [Y['hots'].update(M42=120), Y['cooling']['M42'].update(hot_s='120')], 'for a hand')  # fmt: skip
    plant('a control program that does not wait', lambda Y: Y.update(rules=[r for r in Y['rules'] if r['what'] != 'stator cools']), 'does not wait for the stator')  # fmt: skip
    plant(
        'nobody feels whether it is cold', unsaid('stator stands true', '(?i)cold', 'clean'), 'feel whether the stator'
    )
    # 8 the strip
    plant('one feed for all motors', way('M57', lambda r: (*r[:2], {'Cut feed': 260.0}, *r[3:]), named('strip moves on')), 'the strip moves on')  # fmt: skip
    plant('two sheets of the stator too close', par('M60', feed_same=300.0), 'two sheets of its stator')
    plant('a strip wider than its coil', lambda Y: Y.update(strip_wide=72.0), 'wider than the hub')

    # 9 the places of our motors
    def there(c, n, **d):
        def go(Y):
            next(r for r in Y['places'][c, n][1] if r['shape'] == 'box' and r['what'] == 'add').update(d)

        return go

    plant('the extractor with a round motor', there('Extractor', 'Fan motor', shape='rod', r='29.8'), 'is drawn round')
    plant('a motor of 77 mm in the extractor', there('Extractor', 'Fan motor', z1='683'), 'is drawn as')
    plant('screws of 14 mm in its cap', lambda Y: [r.update(long='14') for r in Y['places']['Extractor', 'Fan motor'][2]], 'into the cap')  # fmt: skip
    plant('no pocket under the motor of the rest', lambda Y: [r.update(what='') for r in Y['places']['Lathe', 'Rest motor'][3]['Rest arm'] if r['what'] == 'cut'], 'in the same place')  # fmt: skip
    plant('no pocket under the motor of the jaws', lambda Y: [r.update(what='') for r in Y['places']['Gauge', 'Grip motor'][3]['Gripper plate'] if r['z0'] == '1678.5'], 'in the same place')  # fmt: skip
    plant('a slot of 26 mm in the two heads', lambda Y: Y.update(slot=[21.6, 692.2, 718.2]), 'slot of the two heads')
    plant('22 mm for the board of the station', lambda Y: [r.update(extra_mm='22') for r in Y['stations'] if r['kind'] == 'station turner'], 'left behind the motor')  # fmt: skip
    # 10 the small actuators
    asks = lambda a, **d: lambda Y: Y['small']['axes']['Motors', a].update(d)  # noqa: E731
    plant('58 mm for a small actuator without a lever', lambda Y: [Y['small']['loads']['Motors', 'Stacker lift'].update(lever='1', by=''), asks('Stacker lift', per_turn='0.4')(Y)], 'mm of way')  # fmt: skip
    plant('a lever that nobody has drawn', lambda Y: Y['small']['parts'].pop(('Motors', 'Stacker lever')), 'has no Stacker lever')  # fmt: skip
    plant('a knife for the wire without its lever', lambda Y: Y['small']['loads']['Motors', 'Cutter drive'].update(lever='1', by=''), 'N of force')  # fmt: skip
    plant('a lever of the knife that nobody has drawn', lambda Y: Y['small']['parts'].pop(('Motors', 'Cutter lever')), 'has no Cutter lever')  # fmt: skip
    plant('60 mm/s for the lift of the sheets', asks('Stacker lift', speed='60'), 'mm/s of speed')
    plant('a screw of 2 mm that is not in the actuator', asks('Stacker lift', per_turn='2.0'), 'screw and lever make')
    plant('fingers that open by 12 mm', asks('Runner finger 1', high='12'), 'mm of way')
    plant('contacts with 46 mm of way', asks('Test contacts', high='46'), 'mm of way')
    plant('programs that open the fingers wider than they go', lambda Y: Y['small']['used'].update({'Runner finger 1': (-20.8, 11.8)}), 'the programs ask')  # fmt: skip
    plant('no way left to feel a small piece', lambda Y: Y['small'].update(creep=1.5), 'the programs ask')
    plant('a magnet of 2 kg', asks('Stacker lift', moved_kg='2.0'), 'N of force')
    plant('a piece of 1.2 kg in the hand', lambda Y: Y['pieces']['M57', 'wound'].update(kg='1.2'), 'slips out')
    plant('an actuator with half its force', lambda Y: Y['small']['limits']['A15'].update(force_N='20'), 'N of force')
    plant('a table that gives it 50 mm of stroke', lambda Y: Y['small']['limits']['A15'].update(stroke_mm='50'), 'is drawn with')  # fmt: skip
    plant('a small actuator that nobody has looked at', lambda Y: Y['small']['parts'].update({('Mill', 'Hatch drive'): 'A15'}), 'nobody has said what it moves')  # fmt: skip
    # 5 the epoxy on the rims
    plant('nobody scrapes the epoxy', step('M42', '(?i)scrape', 'look at'), 'takes the epoxy off')
    plant('no stop between oven and wheel', way('M57', lambda r: None, named('stator stands true')), 'between the oven and the wheel')  # fmt: skip
    plant('the stop does not name the epoxy', unsaid('stator stands true', '(?i)scrape', 'clean'), 'told to scrape')
    # where they lie, and what they are made from
    plant('a loose part outside of the box', lambda Y: [r.update(x0=r['x0'] + 400, x1=r['x1'] + 400) for r in Y['cellshapes']['Join riser M60']], 'outside of the box')  # fmt: skip
    plant('a riser without a sheet', lambda Y: Y.update(sheets_of_the_cell=Y['sheets_of_the_cell'].replace('Join riser M57', 'Riser')), 'has no sheet')  # fmt: skip
    plant('claws in no shop list', lambda Y: Y.update(prices=[r for r in Y['prices'] if r['item'] != 'claw set M4']), 'in no shop list')  # fmt: skip
