"""Prices of R1: python price.py writes parts.csv (each kind of part with its places, quantity and price) and savings.csv (today's modules against R1).

catalogue.csv holds what the shop and the data sheets say. All in US dollars, without freight, tax and spare parts.
A row of the group "alternative" is the same part from a second maker: same lands, same height, same pins. It costs nothing here
and only counts when the stock is checked.
"""

import collections
import csv

import circuit
import rails

HERE = rails.HERE
VARIANTS = ('M', 'MV', 'N', 'M5')
SHOP = 'https://jlcpcb.com/help/article/pcb-assembly-price'
BARE = 'https://jlcpcb.com/news/discount-on-quality-4-layer-pcbs'
PLATE = (
    106.30 / 100 / (100 * 100)
)  # US$ for each square millimetre: 100 boards of 100 x 100 mm with 4 layers, in total 106.30
SETUP, STENCIL, REEL, JOINT = (
    25.56,
    8.21,
    1.53,
    0.0016,
)  # US$ for an order, its stencil, each kind of part, each soldered joint


def step(ladder, n):
    """Price of one piece when n are bought."""
    steps = [tuple(map(float, x.split(':'))) for x in ladder.split()]
    return next((p for q, p in reversed(steps) if q <= n), steps[0][1])


def catalogue():
    return {r['kind']: r for r in rails.rd(HERE / 'catalogue.csv') if r['group'] != 'alternative'}


def alternatives():
    return [r for r in rails.rd(HERE / 'catalogue.csv') if r['group'] == 'alternative']


def boards():
    return collections.Counter(r['variant'] for r in rails.rd(HERE / 'boards.csv'))


def count(blocks):
    """Kinds of parts in these blocks."""
    return collections.Counter(p['kind'] for p in circuit.board().parts if p['block'] in blocks)


def joints(blocks):
    parts = circuit.board().parts
    return sum(len(circuit.LAND[p['shape']][0]) for p in parts if p['block'] in blocks)


def bare():
    return circuit.W * circuit.D * PLATE


def need():
    n = collections.Counter()
    for v, k in boards().items():
        for kind, c in count(circuit.FIT[v]).items():
            n[kind] += c * k
    return n


def blocks():
    """Price of what stands behind each socket, for the comparison in plan.py."""
    cat, n = catalogue(), need()
    usd = lambda c: sum(step(cat[k]['price_steps'], max(n[k], 60)) * q for k, q in c.items())  # noqa: E731
    out = {'bare': bare(), 'core': usd(count({'base', 'v12'}))}
    for names, blk in (
        (('J5', 'J6'), 'outS'),
        (('J3', 'J4'), 'outL'),
        (('J7', 'J8', 'J9'), 'ao'),
        (('J10', 'J11'), 'ai5'),
    ):
        for j in names:
            out[j] = usd(count({blk})) / len(names)
    for k in range(8):
        out[f'J{12 + k}'] = usd(count({f'di{k + 1}'}))
    return out | {'J1': 0.0, 'J2': 0.0}


def cable():
    """Plugs and crimped terminals on the cables of all rails."""
    n, seen = collections.Counter(), set()
    for r in rails.rd(HERE / 'use.csv'):
        if r['socket'][0] != 'J':
            continue
        n['crimp'] += 1
        s = (r['rail'], r['board'], r['socket'])
        if s not in seen:
            seen.add(s)
            n[f'plug2x{len(circuit.PLUGS[r["socket"]]) // 2}'] += 1
    return n


def write(name, head, rows):
    with open(HERE / name, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([head, *rows])


def main():
    cat, fleet, n = catalogue(), boards(), need()
    total = sum(fleet.values())
    each = {v: count(circuit.FIT[v]) for v in VARIANTS}
    refs = collections.defaultdict(list)
    for p in circuit.board().parts:
        refs[p['kind']].append(p['ref'])
    n_cable = cable()
    spent = collections.Counter()

    def line(r, q):
        k, usd = r['kind'], step(r['price_steps'], q)
        spent[r['group'], r['basis']] += q * usd
        return [
            r['group'],
            k,
            r['value'],
            r['what'],
            r['maker'],
            r['maker_number'],
            r['shop_number'],
            *[each[v][k] if r['group'] == 'board' else '' for v in VARIANTS],
            q,
            f'{usd:.4f}',
            'USD',
            f'{q * usd:.2f}',
            r['basis'],
            r['url'],
            r['read_on'],
            r['stock'],
            'no' if int(r['stock']) < q else 'yes',
            r['tape_mm'],
            r['tape_source'],
            r['height_mm'],
            r['height_source'],
            r['mass_g'],
            r['oven_C'],
            r['oven_source'],
            ' '.join(refs.get(k, [])),
        ]

    rows = [line(r, n[k] if r['group'] == 'board' else n_cable[k]) for k, r in cat.items()]
    other_makers = [line(r, 0) for r in alternatives()]
    plate = bare()
    kinds = {v: len(each[v]) for v in VARIANTS}
    house = {
        v: JOINT * joints(circuit.FIT[v]) + (SETUP + STENCIL + REEL * kinds[v]) / fleet[v] for v in VARIANTS if fleet[v]
    }
    # A buyer would not set up a line for one single board: M5 is built as M and changed by hand
    house['M5'] = house['M']
    relay, clip = 22.0, 1.0
    n_relay = sum(bool(r['bought_relay_for']) for r in rails.rd(HERE / 'boards.csv'))
    extra = [
        (
            'board',
            'bare',
            '160 x 120 x 2.0 mm, 4 layers, 0.3 mm holes',
            'bare board',
            'JLCPCB',
            '',
            '',
            *[1] * 4,
            total,
            plate,
            'similar',
            BARE,
            'price of 2024 for 100 boards of 100 x 100 mm, by area. More for 2.0 mm and for today: NO DATA',
        ),
        (
            'assembly',
            'assembly',
            'one side',
            'placing and soldering by a board house',
            'JLCPCB',
            '',
            '',
            *[1] * 4,
            total,
            sum(house[v] * k for v, k in fleet.items()) / total,
            'similar',
            SHOP,
            'price list of October 2026, used for our count of joints and kinds. Extra work for sockets: NO DATA',
        ),
        (
            'rail',
            'relay',
            '24 V coil, 230 V 6 A',
            'relay for the oven fan of N09',
            'Finder',
            '4C class',
            '',
            *[''] * 4,
            n_relay,
            relay,
            'similar',
            'https://sg.rs-online.com',
            'keeps 230 V away from the board',
        ),
        (
            'rail',
            'mount',
            '4 spacers and screws M3',
            'holds the board on the plate of the rail',
            'any',
            '',
            '',
            *[''] * 4,
            total,
            clip,
            'guess',
            '',
            '',
        ),
    ]
    for g, k, val, what, maker, num, shop, a, b_, c_, d_, q, usd, basis, url, note in extra:
        spent[g, basis] += q * usd
        rows.append(
            [
                g,
                k,
                val,
                what,
                maker,
                num,
                shop,
                a,
                b_,
                c_,
                d_,
                q,
                f'{usd:.4f}',
                'USD',
                f'{q * usd:.2f}',
                basis,
                url,
                '2026-12-26',
                '',
                '',
                '',
                note,
                '',
                '',
                '',
                '',
                '',
                '',
            ]
        )
    write(
        'parts.csv',
        [
            'group',
            'kind',
            'value',
            'what',
            'maker',
            'maker_number',
            'shop_number',
            *[f'each_{v}' for v in VARIANTS],
            'quantity',
            'unit_USD',
            'currency',
            'USD',
            'basis',
            'url',
            'read_on',
            'stock',
            'stock_enough',
            'tape_mm',
            'tape_source',
            'height_mm',
            'height_source',
            'mass_g',
            'oven_C',
            'oven_source',
            'refs',
        ],
        rows + other_makers,
    )
    unit = {r[1]: float(r[12]) for r in rows}
    parts = {v: sum(unit[k] * q for k, q in each[v].items()) for v in VARIANTS}

    # --- today
    R = rails.read()
    b = rails.rd(HERE / 'boards.csv')
    have = collections.Counter(kind for r in R for kind, _, _ in r.modules.values())
    feed = {r['rail'] for r in b if r['stays_on_a_feed_terminal'] or r['rail'].startswith('N02')}
    joint_box = {
        r['rail'] for r in b if r['rail'] == 'S-Reference-witness'
    }  # the climate recorder hangs on the joint of the bus there
    today_each = {
        r['name']: float(r['each_USD']) for r in rails.rd(rails.D / 'data/cost_lines.csv') if r['group'] == 'control'
    }
    price = today_each.__getitem__
    src = 'design/data/cost_lines.csv'
    old = [
        ('DIO8', have['DIO8'], price('26244')),
        ('AI8', have['AI8'], price('25821')),
        ('AO8', have['AO8'], price('26211')),
        ('RL8', have['RL8'], price('Modbus RTU Relay (D)')),
        ('DDR-60G-12', 23, price('DDR-60G-12')),
        ('DDR-15G-5', 17, price('DDR-15G-5')),
        ('BUS terminal', 59, price('RS485 terminal block')),
        ('FEED2', 59, price('feed terminal pair, 24 V lamp')),
        ('vacuum sensor head', 11, price('PSE541-M5')),
        ('terminals of the rail, 15 each', 59, 15 * 0.64 * 0.648298),
    ]
    out, today = [], 0.0
    for name, q, usd in old:
        out += [
            (
                f'old.{name}',
                f'{q * usd:.2f}',
                'USD',
                f'{q} x {usd:.4f}, bought today',
                (
                    src
                    if name != 'terminals of the rail, 15 each'
                    else 'design/inputs/prices.csv: 15 terminals of A$0.64 in the set of a rail. Rail, duct and labels stay'
                ),
            )
        ]
        today += q * usd
    stay = len(feed) * price('feed terminal pair, 24 V lamp') + len(joint_box) * price('RS485 terminal block')
    fleet_parts = sum(parts[v] * k for v, k in fleet.items())
    fleet_house = sum(house[v] * k for v, k in fleet.items())
    wires = sum(float(r[14]) for r in rows if r[0] == 'cable')
    other = n_relay * relay + total * clip
    here = fleet_parts + total * plate + wires + other
    first = here + fleet_house
    out += [
        ('bought.all_USD', f'{today:.2f}', 'USD', 'today: all bought parts above, for all 59 rails', 'sum'),
        (
            'bought.stays_USD',
            f'{stay:.2f}',
            'USD',
            f'of these stay: {len(feed)} feed terminals ({", ".join(sorted(feed))}) and {len(joint_box)} joint of the bus',
            'boards.csv',
        ),
        ('bought.replaced_USD', f'{today - stay:.2f}', 'USD', 'bought parts that R1 replaces', 'difference'),
    ]
    out += [
        (
            f'boards.{v}',
            fleet[v],
            'boards',
            {
                'M': 'usual board',
                'MV': 'usual board with vacuum sensor',
                'N': 'board of the stations N02, 32 inputs',
                'M5': 'usual board with 5 V on the pins for 12 V',
            }[v],
            'boards.csv',
        )
        for v in VARIANTS
    ]
    out += [('boards.all', total, 'boards', 'for one factory', 'boards.csv')]
    for v in VARIANTS:
        out += [
            (f'board.{v}.parts_USD', f'{parts[v]:.2f}', 'USD', 'parts of one board', 'parts.csv'),
            (
                f'board.{v}.assembled_USD',
                f'{parts[v] + plate + house[v]:.2f}',
                'USD',
                'parts, bare board and assembly by a board house',
                'parts.csv',
            ),
        ]
    out += [
        ('board.bare_USD', f'{plate:.2f}', 'USD', 'bare board', BARE),
        (
            'board.each_USD',
            f'{parts["M"] + plate + house["M"]:.2f}',
            'USD',
            'one usual board M: parts, bare board and assembly by a board house, in an order for one factory',
            'parts.csv',
        ),
        (
            'board.each_here_USD',
            f'{parts["M"] + plate:.2f}',
            'USD',
            'the same board made here: parts and bare board only',
            'parts.csv',
        ),
        ('r1.parts_USD', f'{fleet_parts:.2f}', 'USD', 'parts of all boards', 'parts.csv'),
        ('r1.bare_USD', f'{total * plate:.2f}', 'USD', 'all bare boards', 'parts.csv'),
        ('r1.assembly_USD', f'{fleet_house:.2f}', 'USD', 'assembly by a board house, four orders', SHOP),
        (
            'r1.cable_USD',
            f'{wires:.2f}',
            'USD',
            f'{n_cable["crimp"]} crimped terminals and {sum(n_cable.values()) - n_cable["crimp"]} plugs',
            'use.csv',
        ),
        ('r1.other_USD', f'{other:.2f}', 'USD', 'relay for the oven fan, spacers and screws', 'parts.csv'),
        ('r1.all_first_factory_USD', f'{first:.2f}', 'USD', 'R1 for all 59 rails, boards from a board house', 'sum'),
        ('r1.all_made_here_USD', f'{here:.2f}', 'USD', 'R1 for all 59 rails, boards made here', 'sum'),
        (
            'saving.first_factory_USD',
            f'{today - stay - first:.2f}',
            'USD',
            'saving of one factory, boards from a board house',
            'difference',
        ),
        (
            'saving.made_here_USD',
            f'{today - stay - here:.2f}',
            'USD',
            'saving of one factory, boards made here',
            'difference',
        ),
    ]
    made = sum(v for (g, _), v in spent.items())
    for basis in ('exact', 'similar', 'guess'):
        out.append(
            (
                f'share.{basis}',
                f'{100 * sum(v for (g, s), v in spent.items() if s == basis) / made:.1f}',
                '%',
                f'of the money for R1 (first factory) rests on prices of the kind: {basis}',
                'parts.csv',
            )
        )
    write('savings.csv', ['name', 'value', 'unit', 'what', 'source'], out)
    for r in out:
        print(f'{r[0]:32}{r[1]:>12} {r[2]:7}{r[3][:110]}')
    print('stock too small:', [r[1] for r in rows if r[19] == 'no'])


if __name__ == '__main__':
    main()
