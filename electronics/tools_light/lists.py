"""Writes the lists of T1 and G1 that come out of the circuit, the shop prices (shop.csv) and the places in the line (use.csv):

made/place.csv  every part of one panel with its machine, load and lane        big.csv    the parts that N21 places
parts.csv       every part with price, stock, source and kind of price         savings.csv what one factory pays and saves
field.csv       pads of the test field        nest.csv  places for the nest of N22
"""

import collections
import csv
import math

import kit

RULE = kit.RULE
DAY = '2026-12-26'  # a circuit with prices of another day says so: circuit.DAY
LANES = [(1, 12), (2, 16), (3, 16), (4, 24), (5, 24), (6, 44)]  # design/Modules/N21/lanes.csv
HOUSE = 'https://jlcpcb.com/help/article/pcb-assembly-price'
BARE = 'https://jlcpcb.com/news/discount-on-quality-4-layer-pcbs'


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def named(circuit, rows):
    """The lists speak of sensors. A panel with something else says its word."""
    word = getattr(circuit, 'WORD', 'sensor')
    return [[v.replace('sensor', word) if isinstance(v, str) else v for v in r] for r in rows]


def loads(shop, u, bad):
    """kind: (machine, load, lane, width of the tape)."""
    count = collections.Counter(p['kind'] for p in u.parts)
    shape = {p['kind']: p['shape'] for p in u.parts}
    tape8, tape12, big = [], [], []
    for k in sorted(count, key=lambda k: (-count[k], k)):
        x, y = kit.LAND[shape[k]][1]
        r = shop[k]
        small = float(r['height_mm']) <= RULE['N08.high'] and max(x, y) <= RULE['N08.x'] and min(x, y) <= RULE['N08.y']
        {'8': tape8, '12': tape12}.get(r['tape_mm'] if small else '', big).append(k)
    out = {}
    for name, ks, n in (('8 mm', tape8, int(RULE['N08.lanes8'])), ('12 mm', tape12, int(RULE['N08.lanes12']))):
        for i, k in enumerate(ks):
            out[k] = ('N08', i // n + 1, f'{name} lane {i % n + 1}')
    used = collections.defaultdict(set)
    for k in big:
        w = int(shop[k]['tape_mm'])
        load, lane = next((n, i) for n in range(1, 9) for i, m in LANES if m == w and i not in used[n])
        used[load].add(lane)
        out[k] = ('N21', load, f'L{lane}')
    for m in ('N08', 'N21'):
        if max((v[1] for v in out.values() if v[0] == m), default=0) > RULE[f'{m}.loads']:
            bad.append(f'too many kinds for {m}')
    return out


def write(name, here, circuit, p, least, drill, pad):
    bad = []
    u, shop = p.u, {r['kind']: r for r in rows(getattr(circuit, 'SHOP', here / 'shop.csv'))}
    where = loads(shop, u, bad)
    placed = list(p.parts())
    kit.table(
        here / 'made/place.csv',
        'machine,load,lane,part,kind,value,x_mm,y_mm,turn_deg,high_mm,sensor'.split(','),
        sorted(
            [*where[q['kind']], ref, q['kind'], shop[q['kind']]['maker_number'], round(x, 3), round(y, 3), round(turn, 3), shop[q['kind']]['height_mm'], v]
            for ref, q, x, y, turn, v in placed
        ),
    )
    big = []
    for ref, q, x, y, turn, _ in placed:
        k = q['kind']
        if where[k][0] == 'N21':
            a, b = kit.LAND[q['shape']][1]
            big.append([ref, shop[k]['maker_number'], round(x, 3), round(y, 3), round(turn, 3), max(a, b), min(a, b), shop[k]['height_mm'], shop[k]['mass_g'], 505, where[k][1], where[k][2], circuit.FEED[k][0], circuit.FEED[k][1]])  # fmt: skip
    if big:
        kit.table(here / 'big.csv', 'ref,part,x_mm,y_mm,turn_deg,long_mm,wide_mm,high_mm,gram,nozzle,load,feeder,pitch_mm,lies'.split(','), sorted(big, key=lambda r: (r[10], r[11], r[0])))  # fmt: skip
    else:  # N21 has nothing to place on such a board
        (here / 'big.csv').unlink(missing_ok=True)
    what = {'GND': '0 V', 'P24': '24 V of all sensors on the panel, switched on last', 'SWCLK': 'clock of all sensors', 'TYPE': f'resistor of {circuit.TYPE} kOhm to 0 V'} | getattr(circuit, 'FIELD', {})  # fmt: skip
    out = []
    for n, net in sorted(p.field.items()):
        k = int(net[len(p.own) :]) if net.startswith(p.own) else 0
        note = f'{"data" if p.own == "SWDIO" else p.own} of sensor {k}, {p.places[k - 1][3] or "empty place"}' if k else what[net]
        out.append([n, net, note, *(round(v, 3) for v in kit.r1.c.field(n))])
    kit.table(here / 'field.csv', ['pad', 'net', 'what', 'x_mm', 'y_mm'], named(circuit, out))
    kit.table(here / 'panel.csv', ['sensor', 'variant', 'x_mm', 'y_mm', 'turn_deg', f'{p.own.lower()}_pad'], [[k + 1, q[3], *q[:3], pad(k) if q[3] else ''] for k, q in enumerate(p.places)])  # fmt: skip
    kit.table(here / 'nest.csv', ['variant', 'what', 'x_mm', 'y_mm', 'z_mm', 'note'], circuit.nest())
    programs = iter(circuit.PROGRAMS)
    if circuit.PROGRAMS:
        kit.table(here / 'programs.csv', ['panel', 'sensor', 'swdio_pad', 'program', 'becomes'], [
            [n + 1, k + 1, pad(k), *(next(programs) if name == 'T1' else getattr(circuit, 'OTHER', {}).get((n + 1, k + 1)) or circuit.PROGRAMS[q[3]])] for n in range(circuit.PANELS) for k, q in enumerate(p.places) if q[3]
        ])  # fmt: skip
    n = len(placed)
    kit.table(here / 'made/checks.csv', ['what', 'value', 'unit'], named(circuit, [
        ['smallest gap between two nets', round(least, 3), 'mm'], ['sensors on a panel', len(p.places), ''], ['of them with parts', sum(1 for q in p.places if q[3]), ''],
        ['parts on a panel', n, ''], *[[f'holes of {d} mm', c, ''] for d, c in sorted(drill.items())],
    ]))  # fmt: skip
    money(name, here, circuit, p, shop)
    return bad


def money(name, here, circuit, p, shop):
    use = rows(here / 'use.csv')
    kinds = [v for v in circuit.STUFF_OF]
    made, needed = collections.Counter(), collections.Counter()
    for r in use:
        if r['use'] == 'yes':
            for v in r['sensors'].split():
                needed[v] += int(r['quantity'])
    panels = circuit.PANELS
    for q in p.places:
        if q[3]:
            made[q[3]] += panels
    for v in kinds:
        if circuit.count(needed, v) > made[v]:
            raise SystemExit(f'{name}: {circuit.count(needed, v)} of {v} needed, {made[v]} on the panels')
    each = {v: collections.Counter(q['kind'] for q in p.u.parts if q['ref'] not in p.stuff.get(v, ())) for v in kinds}
    head = 'group kind what maker maker_number shop_number'.split() + [f'each_{v}' for v in kinds] + 'quantity unit_USD currency USD basis url read_on stock stock_enough tape_mm tape_source height_mm height_source mass_g oven_C oven_source refs'.split()  # fmt: skip
    out, total = [], collections.Counter()

    def add(group, r, n_each, price, refs='', more=0):
        n = sum(n_each[v] * made[v] for v in kinds) + more
        n = math.ceil(n - 1e-9) if group != 'bare' else panels
        stock = r.get('stock', '')
        enough = '' if stock == '' else 'NO DATA' if not str(stock).isdigit() else 'yes' if int(stock) >= n else 'no'
        cost = n * price
        total[group] += cost
        total['basis ' + r['basis']] += cost
        out.append([group, r['kind'], r['what'], r.get('maker', ''), r.get('maker_number', ''), r.get('shop_number', ''), *[round(n_each[v], 4) for v in kinds], n, f'{price:.4f}', 'USD', f'{cost:.2f}', r['basis'], r.get('url', ''), getattr(circuit, 'DAY', DAY), stock, enough, *[r.get(k, '') for k in ('tape_mm', 'tape_source', 'height_mm', 'height_source', 'mass_g', 'oven_C', 'oven_source')], refs])  # fmt: skip

    for k in sorted(shop):
        if k in {q['kind'] for q in p.u.parts}:
            add('board', shop[k], {v: each[v][k] for v in kinds}, float(shop[k]['unit_USD']), ' '.join(q['ref'] for q in p.u.parts if q['kind'] == k), panels * (k == p.type['kind']))  # fmt: skip
    for r in rows(here / 'extra.csv'):
        add(r['group'], r, {v: float(r['each']) if r['variants'] in ('all', v) or v in r['variants'].split() else 0 for v in kinds}, float(r['unit_USD']))
    pieces = sum(made.values())
    joints = sum(len(kit.LAND[q['shape']][0]) for _, q, *_ in p.parts()) * panels
    house = joints * 0.0016 + 25.56 + 8.21 + 1.53 * len({q['kind'] for q in p.u.parts}) + 24.63 + 0.49 * panels + 14.93
    share = {v: panels / pieces for v in kinds}
    add('bare', dict(kind='bare', what=f'panel 160 x 120 x 2.0 mm, 4 layers, {len(p.places)} sensors, milled gaps', maker='JLCPCB', basis='similar', url=BARE, tape_source='price of 2024 for 100 boards of 100 x 100 mm, by area. For 2.0 mm, few boards and the milling: NO DATA'), share, 2.0410)  # fmt: skip
    add('assembly', dict(kind='assembly', what=f'one side, {joints} joints', maker='JLCPCB', basis='similar', url=HOUSE, tape_source='price list of October 2026 for our count of joints and kinds'), {v: 1 for v in kinds}, house / pieces)  # fmt: skip
    kit.table(here / 'parts.csv', head, out)
    old = collections.OrderedDict()
    price = {r['name']: r for r in rows(kit.ELEC / '../design/data/cost_lines.csv')}
    for r in use:
        if r['use'] == 'yes' and r['old']:
            old[r['old']] = old.get(r['old'], 0) + int(r['quantity'])
    save = []
    say = lambda *a: save.append([a[0], round(a[1], 2) if isinstance(a[1], float) else a[1], *a[2:]])  # noqa: E731
    gone = 0
    for k, n in old.items():
        c = price[k]
        gone += n * float(c['each_USD'])
        say(f'old.{k}', n * float(c['each_USD']), 'USD', f'{n} of {float(c["quantity"]):g} x {float(c["each_USD"]):.4f}, bought today, basis {c["basis"]}', 'design/data/cost_lines.csv')  # fmt: skip
    if old:
        say('bought.replaced_USD', gone, 'USD', 'what the sensors that are replaced cost today', 'sum')
    n = sum(circuit.count(needed, v) for v in kinds)
    say('boards.factory', n, 'sensors', 'fitted in one factory', 'use.csv')
    say('boards.all', pieces, 'sensors', f'made for it: {panels} panels, the rest are spares', 'panel.csv')
    side = sum(v for k, v in total.items() if k not in ('board', 'bare', 'assembly') and not k.startswith('basis'))
    for k, v, w in (('parts', total['board'], 'electronic parts'), ('bare', total['bare'], 'share of the panel'), ('assembly', total['assembly'], 'placing and soldering by a board house'), ('side', side, 'lenses, mirrors, printed parts, screws and wire')):  # fmt: skip
        say(f'board.{k}_USD', v / pieces, 'USD', f'{w}, mean of one sensor', 'parts.csv')
    here_USD = total['board'] + total['bare'] + side
    first = here_USD + total['assembly']
    say('board.each_USD', first / pieces, 'USD', 'one sensor, board soldered by a board house, put together here', 'parts.csv')
    say('board.each_here_USD', here_USD / pieces, 'USD', 'the same sensor made here', 'parts.csv')
    low = name.lower()
    say(f'{low}.first_factory_USD', first, 'USD', f'{pieces} sensors, boards from a board house', 'sum')
    say(f'{low}.made_here_USD', here_USD, 'USD', f'{pieces} sensors made here', 'sum')
    if old:
        say('saving.first_factory_USD', gone - first, 'USD', 'saving of one factory, boards from a board house. Without N21, N22 and the hours of people', 'difference')  # fmt: skip
        say('saving.made_here_USD', gone - here_USD, 'USD', 'saving of one factory, boards made here. Without N21, N22 and the hours of people', 'difference')  # fmt: skip
    for b in ('exact', 'similar', 'guess'):
        say(f'share.{b}', round(100 * total[f'basis {b}'] / first, 1), '%', f'of the money for {name} (first factory) rests on prices of the kind: {b}', 'parts.csv')  # fmt: skip
    kit.table(here / 'savings.csv', ['name', 'value', 'unit', 'what', 'source'], named(circuit, save))
