"""Can the motor cell build our own motors? The loose parts, the played moves and the stops of the cell against the papers of the motors.

ownmotorcheck.py asks it. It reads the tables of the cell, not the programs that wrote them, and the motors from their sheets and from the tables of the magnetic calculation.
Five questions: the cups of a rotor, the riser and the screws, the rings of the grinder, the test lead, and the epoxy on the rims.
"""

import collections as C, csv, json, math, pathlib, re, sys

H = pathlib.Path(__file__).resolve().parents[1]
f = lambda v: float(v or 0)
SHARES = {'M42P': 'M42', 'M60S': 'M60F', 'M15L': 'M15'}  # these stand on the ring of another frame with the same bore
STOCK = 0.05  # mm on the radius that the grinder takes
LOOSE = r'(Grind stub|Join riser|Wind riser|Centring plug|Rotor arbor|Cup pin|Cup foil|Test ring|Claw set)\b.*'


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
    return dict(
        shapes=dict(shapes),
        cellparts={r['name']: r for r in rd('Motors/data/parts.csv')},
        way=dict(way),
        stops=[
            r for r in rd('Control/cells/steps.csv') if r['cell'] == 'Motors' and r['do'] in ('person', 'ask', 'count')
        ],
        work={w[2]['motor']: w[2] for w in q['work']},
        values=q['values'],
        sheets_of_the_cell=(H / 'Motors/build/cut_list.csv').read_text(encoding='utf-8-sig'),
        pieces={(r['motor'], r['piece']): r for r in rd('Motors/data/pieces.csv')},
    )


def bar(X, name, what='add'):
    """The upright round shapes of a part, from its lower side: [(x, y, from, to, r, inner)]."""
    L = X['shapes'].get(name, [])
    low = min((r['z0'] for r in L if r['what'] == 'add'), default=0.0)
    return sorted((r['x0'], r['y0'], r['z0'] - low, r['z1'] - low, r['r'], r['inner']) for r in L if r['what'] == what and r['shape'] == 'rod' and r['x0'] == r['x1'] and r['y0'] == r['y1'])  # fmt: skip


def middle(X, name, what='cut'):
    """The same, but only those round the middle of the part, from below to above."""
    a = max(bar(X, name), key=lambda q: q[4], default=None)
    return sorted((q for q in bar(X, name, what) if a and math.dist(q[:2], a[:2]) < 0.01), key=lambda q: (q[2], -q[4]))


def cells(X, say):
    W = X['way']
    stop = lambda motor, station, what: ' '.join(r['say'] for r in X['stops'] if r['do'] in ('person', 'ask') and re.fullmatch(r['station'] or '.*', station) and re.fullmatch(r['what'] or '.*', what) and re.fullmatch(r['job'] or '.*', motor))  # fmt: skip
    top = lambda n: max(r['z1'] for r in X['shapes'][n] if r['what'] == 'add')
    grind, join = top('Grind disc'), top('Join disc')
    for c, L in W.items():
        if c == 'force block':
            continue
        m = {a: f(b) for a, b in X['magnetic'][c].items() if re.fullmatch(r'[\d.]+', b or '')}
        step, k = 'cap' in m, SHARES.get(c, c)
        at = lambda what, n=0: next((i for i, r in enumerate(L) if r[1] == what and i >= n), None)  # noqa: B023
        bore, pocket, stack = m['rotor'] + m['gap'] if step else m['bore'], m['half'] - m['yoke'], f(X['pieces'][c, 'stator']['high'])  # fmt: skip
        # 1 the cups of a rotor
        if step:
            cups(X, say, c, m, L, at, stop)
        # 3 the grinding table. The first line buys M36 and M20 complete
        if c not in ('M36', 'M20'):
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
        # 2 the joining table and 4 the test
        if at('driver over a screw') is not None:
            riser(X, say, c, k, m, L, at, join, stop)
        if at('contacts') is not None:
            test(X, say, c, L, at, stop)
    pads(X, say)
    store(X, say)
    # 5 the steps of every kind that gets caps
    for k in sorted({r['motor'] for r in X['steps']}):
        S = [r for r in X['steps'] if r['motor'] == k]
        w = [r['where'] for r in S]
        a, b = w.index('cell: coat') if 'cell: coat' in w else 99, w.index('cell: grind') if 'cell: grind' in w else 0
        t = ' '.join(r['work'] + ' ' + r['check'] for r in S[a:b]).lower()
        if 'scrape' not in t:
            say(k, 'no step takes the epoxy off the rims before the bore is ground')
        n = [r['with'] for r in S[a:b] if 'claws M4' in r['with']]
        if k not in ('M36', 'M20') and not (n and 4 <= f(re.search(r'M4 x (\d+)', n[0])[1]) - f(X['pieces'][X['core'](k), 'stator']['high']) - 1 <= 14):  # fmt: skip
            say(k, 'the claws do not hold the stator on its ring')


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
    F = [q for q in X['shapes'] if re.fullmatch(rf'Cup foil {k}( \d+)?', q)]
    good = [q for q in F for b in bar(X, q) if abs(b[3] - b[2] - foil) < 0.01 and b[4] >= m['rotor'] and m['shaft'] / 2 < b[5] < m['shaft'] / 2 + 0.6]  # fmt: skip
    if len(good) < n - 1:
        say(c, f'{len(good)} foils that fit lie in the cell, a rotor needs {n - 1}')
    p = bar(X, f'Cup pin {c}')
    if not p or abs(p[0][4] - m['shaft'] / 2) > 0.02 or not 0.6 * high < p[0][3] < high - 0.3:
        say(c, 'no pin holds the cups in line, or it stands out of them under the press')


def rings(X, say, c, k, step, m, L, at, bore, pocket, stack, floor):
    s, p = f'Grind stub {k}', f'Centring plug {k}'
    if s not in X['shapes'] or p not in X['shapes']:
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
    wheel = next(r for r in X['shapes']['Grinding wheel'] if r['what'] == 'add')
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
    if n not in X['shapes']:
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
    bit, disc = X['shapes']['Driver bit'][0], X['shapes']['Join disc'][0]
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


def test(X, say, c, L, at, stop):
    a, b, d = at('motor goes to the test nest'), at('contacts'), at('motor leaves the test nest')
    t = stop(c, 'join', 'motor goes to the test nest') + '|' + stop(c, 'test', 'motor leaves the test nest')
    if a is None or d is None or not a < b < d or not re.search('test lead.*clips.*[|].*plug', t):
        say(c, 'nobody is told to put the test lead on and to take it off')
    pins = X['shapes']['Spring contacts']
    pads = [r for r in X['shapes'].get('Contact pads', []) if r['r'] > 1.5]
    go = L[b][2].get('Test contacts', 0.0)
    met = [p for p in pins for q in pads if abs(p['x0'] - q['x0']) < 0.3 and abs(p['z0'] - q['z0']) < 0.3 and abs(p['y1'] + go - q['y0']) < 0.05]  # fmt: skip
    if len(met) != 6:
        say(c, f'{len(met)} of the six pins of the test meet a pad')
    made = {r[4]: [f(v) for v in r[5].split()] for r in L if r[3] == 'make' and r[0] == 'test'}
    if {'motor', 'shaft'} <= set(made):
        box, nest = max(r['z1'] for r in X['shapes']['Test nest'] if r['what'] == 'add'), made['motor'][2]
        ring = max((q[3] for q in bar(X, 'Test ring')), default=0.0)
        k, end = X['shapes']['Load coupling'][0], max(r['z1'] for r in X['shapes']['Load motor'])
        if min(abs(nest - box), abs(nest - box - ring)) > 0.01:
            say(c, 'its motor stands in the air at the test')
        if not end + 1 <= made['shaft'][2] <= k['z1'] - 7:
            say(c, 'its shaft does not reach the coupling of the test, or it runs into the load motor')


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
    side = lambda n: [(min(r[a + '0'] - (r['r'] if a != 'z' and r['shape'] == 'rod' else 0) for r in X['shapes'][n] if r['what'] == 'add'), max(r[a + '1'] + (r['r'] if a != 'z' and r['shape'] == 'rod' else 0) for r in X['shapes'][n] if r['what'] == 'add')) for a in 'xyz']  # fmt: skip
    if 'Change box' not in X['shapes']:
        return say('box', 'the loose parts of the cell have no place')
    box = side('Change box')
    for n, r in X['cellparts'].items():
        if not re.fullmatch(LOOSE, n) and n not in ('Port rest', 'Pad block', 'Contact pads', 'Test lead'):
            continue
        inside = all(a[0] - 0.01 <= b[0] and b[1] <= a[1] + 0.01 for a, b in zip(box, side(n)))
        if re.fullmatch(LOOSE, n) and not inside and r['group'] == 'base':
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
            r = [r for r in Y['shapes'][name] if r['what'] == what][n]
            for a, v in d.items():
                r[a] += v

        return go

    named = lambda *t: lambda r: r[1] in t
    axis = lambda a, d: lambda r: (*r[:2], r[2] | {a: r[2][a] + d} if a in r[2] else r[2], *r[3:])

    def gone(word):
        def go(Y):
            for n in [n for n in Y['shapes'] if n.startswith(word)]:
                del Y['shapes'][n], Y['cellparts'][n]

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
    plant('foils that do not go over the pin', lambda Y: [r.update(inner=2.0) for n in Y['shapes'] if n.startswith('Cup foil M42') for r in Y['shapes'][n]], 'foils that fit')  # fmt: skip
    plant('a pin that stands out of the cups', shape('Cup pin M42', z1=9.0), 'stands out')
    # 2 the joining table
    plant('45 degrees for the screws of the M57', way('M57', axis('Join C', -12.0), named('next screw')), 'the driver meets')
    plant('a motor that stands on the bare table', way('M42', lambda r: (*r[:5], '5610 430 1000') if r[3] == 'make' and r[4] == 'motor' else r), 'another height')  # fmt: skip
    plant('a riser that is lower than the shaft', shape('Join riser M60F', z1=-5.0), 'the riser is')
    plant('no riser for the M57', gone('Join riser M57'), 'no riser')
    plant('a seat for another front', shape('Join riser M57', 1, 'cut', r=-1.0), 'does not go into the riser')
    # 3 the grinding table
    plant('no plug for the M60', gone('Centring plug M60'), 'no ring and plug')
    plant('a plug 0.1 too thin', shape('Centring plug M42', 1, r=-0.1), 'does not fit')
    plant('a stator that nobody sets true', unsaid('stator stands true', '(?i)centring plug', 'eye'), 'set the stator true')
    plant('the wheel 6 mm too low', way('M42', axis('Grind Z', 6.0)), 'wheel')
    plant('claws that are too short', step('M57', r'M4 x \d+', 'M4 x 20', 'with'), 'claws')
    plant('a rotor without its arbor', gone('Rotor arbor M57'), 'no arbor')
    # 4 the test
    plant('no pads for the six pins', gone('Contact pads'), 'of the six pins')
    plant('pads 2 mm beside the pins', lambda Y: [r.update(x0=r['x0'] + 2, x1=r['x1'] + 2) for r in Y['shapes']['Contact pads']], 'of the six pins')  # fmt: skip
    plant('a plug with two ways swapped', step('M42', '3 A-, 4 A[+]', '3 A+, 4 A-', 'value'), 'not those of the test lead')
    plant('a lead that nobody puts on', unsaid('motor goes to the test nest', '(?i)test lead', 'motor'), 'test lead on')
    plant('no test lead in the cell', lambda Y: Y['cellparts'].pop('Test lead'), 'no test lead')
    # 5 the epoxy on the rims
    plant('nobody scrapes the epoxy', step('M42', '(?i)scrape', 'look at'), 'takes the epoxy off')
    plant('no stop between oven and wheel', way('M57', lambda r: None, named('stator stands true')), 'between the oven and the wheel')  # fmt: skip
    plant('the stop does not name the epoxy', unsaid('stator stands true', '(?i)scrape', 'clean'), 'told to scrape')
    # where they lie, and what they are made from
    plant('a loose part outside of the box', lambda Y: [r.update(x0=r['x0'] + 400, x1=r['x1'] + 400) for r in Y['shapes']['Join riser M60']], 'outside of the box')  # fmt: skip
    plant('a riser without a sheet', lambda Y: Y.update(sheets_of_the_cell=Y['sheets_of_the_cell'].replace('Join riser M57', 'Riser')), 'has no sheet')  # fmt: skip
    plant('foils in no shop list', lambda Y: Y.update(prices=[r for r in Y['prices'] if not r['item'].startswith('PTFE foil')]), 'in no shop list')  # fmt: skip
    plant('claws in no shop list', lambda Y: Y.update(prices=[r for r in Y['prices'] if r['item'] != Y['cellparts']['Claw set M4']['material']]), 'in no shop list')  # fmt: skip
