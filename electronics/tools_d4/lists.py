"""Writes the lists of the board D4 that come out of the circuit and the shop prices:

parts.csv    every part with maker, price, tape, height, mass and heat rating. What the shop says stands in D4/shop.csv
savings.csv  what the bought drives cost and what D4 costs, for one factory
cabinet.csv  size and heat in the drive cabinets against the bought drives
big.csv      the parts that N21 places

Prices were read on 26 December 2026 from the pages of the shop. The price step is the one for 52 boards: 51 in the
factory and one spare.
Parts that a machine drops are not counted.
"""

import collections
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
D4 = HERE / '../D4'
ROOT = HERE / '../..'
sys.path.insert(0, str(D4))
import circuit as C  # noqa: E402

BOARDS = 52
DAY = '2026-12-26'
SHOP = 'https://www.lcsc.com/product-detail/{}.html'
NO = 'NO DATA'
GUESSED = 'NO DATA, assumed from the size of the socket'
TAPES = {'': 'loose in a tray', '44': GUESSED, '24': 'data sheet', '16': 'data sheet'}

BARE = 'https://jlcpcb.com/news/discount-on-quality-4-layer-pcbs'
HOUSE = 'https://jlcpcb.com/help/article/pcb-assembly-price'
HEAD = (
    'group kind value what maker maker_number shop_number quantity unit_USD currency basis url read_on stock '
    'stock_enough tape_mm tape_source height_mm mass_g oven_C oven_source refs'
).split()

# N21. The part lies in its tape or tray like this: nobody has seen the reels yet
FEED = {
    'LAN': (1, 'L1', 8, 'NO DATA: look at the first reel, the dot stands at pin 1'),
    'COIL': (1, 'L2', 12, 'data sheet: ends along the tape. Has no right way round'),
    'CAN': (1, 'L4', 16, 'NO DATA: look at the first reel, the black mark is minus'),
    'PLUG': (1, 'L6', 24, 'assumed: long side across the tape, latch away from the feed. Look at the first reel'),
    'MCU': (1, 'P1', 18, 'our own insert for the pocket plate: pin 1 at -x +y'),
    'ESC': (1, 'P2', 11, 'our own insert for the pocket plate: pin 1 at -x +y'),
    'LDO': (2, 'L1', 8, 'usual for this package: the wide pin at the round holes'),
}


def step(steps, n):
    """Price of the shop for n pieces."""
    pairs = [(int(a), float(b)) for a, b in (s.split(':') for s in steps.split())]
    return ([p for q, p in pairs if q <= n] or [pairs[0][1]])[-1]


def table(path, head, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def assembly(b, kinds):
    """Price of a board house for one of 52 boards, its list of October 2026, parts on one side."""
    joints = sum(1 for p in b.pads() if not p[0].startswith('TP')) * BOARDS
    price = min(joints, 50_000) * 0.0016 + max(0, joints - 50_000) * 0.0013
    # setting up, stencil, reels, frame, X-ray for the pad under the network chip, packing
    fixed = 25.56 + 8.21 + 1.53 * kinds + 24.63 + 0.49 * BOARDS + 14.93
    return joints // BOARDS, (price + fixed) / BOARDS


def rows_of(name):
    with open(ROOT / 'design' / name, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def cabinet():
    """D4 at the places of the bought drives. Its heat: motors at their working current, formulas and data sheets."""
    amps = {r['axis']: float(r['run_A'] or 0) for r in rows_of('data/axes.csv')}
    today = {r['cabinet']: r for r in rows_of('Electrical/Cabinets/heat.csv')}
    places = [r for r in rows_of('Electrical/Cabinets/layout.csv') if r['kind'] == 'CL57E-4A']
    watts = collections.Counter()
    for r in rows_of('Electrical/drives.csv'):
        if r['motor'].startswith('CS-'):
            i = amps[r['axis']]
            # transistors 21 mohm x 1.7, shunts 50 mohm for half of the time, dead time, edges and gates at 25 kHz
            loss = (2 * 0.021 * 1.7 + 0.025) * i * i + 0.09 * i + 0.4 + 0.06 * i + 0.03
            watts[r['drive'].split('-')[0]] += loss
    rows = []
    for name in sorted({r['cabinet'] for r in places}):
        mine = [r for r in places if r['cabinet'] == name]
        n, old = len(mine), today[name]
        lost = watts[name] + 3.1 * n  # W: network chip, processor, both regulators at 80 %
        motors = float(re.search(r'motors (\d+) W', old['basis'])[1])
        was = 0.05 * motors + 3 * n  # the assumption of heat.csv for the bought drives
        total = float(old['loss_W']) - was + lost
        room = float(old['room_C'])
        inside = room + (float(old['inside_C_with_fans']) - room) * total / float(old['loss_W'])
        depth = min(float(r['depth_free']) for r in mine)
        rows += [
            (name, 'number', n, n, 'pieces', 'layout.csv: one board at each place'),
            (name, 'width', 39, 39, 'mm', 'D4: board 2, socket 10, plug and bend of the wires 27, assumed'),
            (name, 'pitch', 44, 44, 'mm', 'as today'),
            (name, 'height', 148, 160, 'mm', 'long edge upright. Rows are 228 mm apart: 68 mm stay for the wires'),
            (name, 'depth', 94, 126, 'mm', f'D4: 120 and the angle. {depth:.0f} mm are free'),
            (name, 'heat of the drives', f'{was:.0f}', f'{lost:.0f}', 'W', 'today: 5 % and 3 W each, assumed'),
            (name, 'heat of the cabinet', old['loss_W'], f'{total:.0f}', 'W', 'heat.csv, only the drives changed'),
            (name, 'air inside', old['inside_C_with_fans'], f'{inside:.1f}', 'C', f'limit {old["limit_C"]} C'),
        ]
    fix = 'four screws M3 and insulating spacers on an angle, two rubber feet under the middle of the long edges'
    rows += [
        ('all', 'fixing', 'see its manual', fix, '', 'the holes stand where those of R1 stand'),
        ('all', 'boxes that fall away', '3 brake choppers, 7 relay boards', 'none', '', 'cost_lines.csv'),
        ('all', 'braking resistor', '100 W each', '22 ohm 10 W beside each board', '', 'heat only when a motor brakes'),
    ]
    table(D4 / 'cabinet.csv', ('cabinet', 'what', 'CL57E_4A', 'D4', 'unit', 'basis'), rows)


def main():
    b = C.board()
    refs = collections.defaultdict(list)
    for ref, kind, *_ in b.parts:
        refs[kind].append(ref)
    shop = {r['kind']: r for r in csv.DictReader(open(D4 / 'shop.csv', encoding='utf-8'))}
    assert set(refs) == set(shop), set(refs) ^ set(shop)
    rows = []
    for kind, r in shop.items():
        land, value = C.KIND[kind]
        n, tape = len(refs[kind]), r['tape_mm']
        price = f'{step(r["steps_USD"], n * BOARDS):.4f}'
        enough = 'yes' if int(r['stock']) >= n * BOARDS else 'no'
        source = TAPES.get(tape, 'usual for this package, EIA-481')
        name = [r['what'], r['maker'], r['maker_number'], r['shop_number']]
        page = SHOP.format(r['shop_number'])
        rows.append(
            ['board', kind, value, *name, n, price, 'USD', 'exact', page, DAY, r['stock'], enough]
            + [NO if tape == '44' else tape, source, C.LAND[land][-1], r['mass_g'], r['oven_C'], r['oven_source']]
            + [' '.join(refs[kind])]
        )
    joints, house = assembly(b, len(refs))

    def other(group, kind, value, what, maker, number, shop, n, price, basis, url='', note=''):
        name = [group, kind, value, what, maker, number, shop]
        page = url or SHOP.format(shop)
        rows.append([*name, n, f'{price:.4f}', 'USD', basis, page, DAY, '', '', '', note] + [''] * 5)

    note = 'price of 2024 for 100 boards of 100 x 100 mm, by area. More for 2.0 mm and for today: NO DATA'
    size = '160 x 120 x 2.0 mm, 4 layers, 0.3 mm holes'
    area = 106.30  # US$ for 1 m2: 100 boards of 100 x 100 mm
    other('bare', 'bare', size, 'bare board', 'JLCPCB', '', '', 1, area * C.W * C.D / 1e6, 'similar', BARE, note)
    note = 'price list of October 2026 for our count of joints and kinds. Extra work for the sockets: NO DATA'
    what, size = 'placing and soldering by a board house', f'one side, {joints} joints'
    other('assembly', 'assembly', size, what, 'JLCPCB', '', '', 1, house, 'similar', HOUSE, note)
    what = 'plug on the cable'
    other('cable', 'housing', 'plug 3.0 mm, 8 pins', what, 'Molex', '43025-0800', 'C127351', 10, 0.0893, 'exact')
    what = 'terminal on the wire'
    other('cable', 'crimp', '0.2 to 0.5 mm2', what, 'Molex', '43030-0001', 'C259786', 80, 0.0103, 'exact')
    what = 'braking resistor beside the board'
    note = 'the shop had one piece on this day'
    other('rail', 'resistor', '22 ohm 10 W', what, 'TyoHM', 'SQM 10WS 22R J', 'C5200537', 1, 0.3672, 'exact', '', note)
    what = 'holds the board on the plate of the cabinet'
    other('rail', 'mount', '4 spacers and screws M3', what, 'any', '', '', 1, 1.0, 'guess', NO)
    table(D4 / 'parts.csv', HEAD, rows)

    # money
    line = {r['name']: r for r in csv.DictReader(open(ROOT / 'design/data/cost_lines.csv', encoding='utf-8-sig'))}
    old = {n: line[n] for n in ('CL57E-4A', '16 channel relay board, 24 V', 'brake chopper 48 V, 100 W resistor')}
    cost = lambda *g: sum(float(r[7]) * float(r[8]) for r in rows if r[0] in g)  # noqa: E731
    out = []

    def say(name, value, unit, what, source='parts.csv'):
        out.append((name, value if isinstance(value, int) else f'{value:.2f}', unit, what, source))

    bought = 0.0
    for n, r in old.items():
        each, q = float(r['each_USD']), float(r['quantity'])
        bought += each * q
        what = f'{q:g} x {each:.4f}, bought today, basis {r["basis"]}'
        say(f'old.{n}', each * q, 'USD', what, 'design/data/cost_lines.csv')
    here, there = cost('board', 'bare'), cost('board', 'bare', 'assembly')
    side = cost('cable', 'rail')
    what = 'what the step drives, brake relays and brake choppers of one factory cost today'
    say('bought.replaced_USD', bought, 'USD', what, 'sum')
    what = 'in the drive cabinets, one for each bought drive'
    say('boards.factory', 51, 'boards', what, 'design/Electrical/drives.csv')
    what = 'with one spare. The price of today has none. The board that N21 needs itself stands in its price list'
    say('boards.all', BOARDS, 'boards', what, 'choice')
    say('board.parts_USD', cost('board'), 'USD', 'parts of one board')
    say('board.bare_USD', cost('bare'), 'USD', 'bare board')
    say('board.assembly_USD', cost('assembly'), 'USD', 'placing and soldering by a board house')
    say('board.side_USD', side, 'USD', 'plugs and terminals on the cables, braking resistor, spacers')
    say('board.each_USD', there, 'USD', 'one board: parts, bare board and assembly by a board house')
    say('board.each_here_USD', here, 'USD', 'the same board made here: parts and bare board only')
    first, made = BOARDS * (there + side), BOARDS * (here + side)
    what = f'{BOARDS} boards from a board house with plugs, resistors and spacers'
    say('d4.first_factory_USD', first, 'USD', what, 'sum')
    say('d4.made_here_USD', made, 'USD', f'{BOARDS} boards made here with plugs, resistors and spacers', 'sum')
    what = 'saving of one factory, boards from a board house'
    say('saving.first_factory_USD', bought - first, 'USD', what, 'difference')
    say('saving.made_here_USD', bought - made, 'USD', 'saving of one factory, boards made here', 'difference')
    whole = cost('board', 'bare', 'assembly', 'cable', 'rail')
    for basis in ('exact', 'similar', 'guess'):
        part = 100 * sum(float(r[7]) * float(r[8]) for r in rows if r[10] == basis) / whole
        what = f'of the money for D4 (first factory) rests on prices of the kind: {basis}'
        out.append((f'share.{basis}', f'{part:.1f}', '%', what, 'parts.csv'))
    table(D4 / 'savings.csv', ('name', 'value', 'unit', 'what', 'source'), out)
    cabinet()

    # N21
    place = {p[0]: p for p in b.parts}
    big = []
    for kind in FEED:
        load, feeder, pitch, lies = FEED[kind]
        land = C.LAND[C.KIND[kind][0]]
        for ref in refs[kind]:
            _, _, x, y, turn, _ = place[ref]
            long, wide = max(land[1:3]), min(land[1:3])
            row = [ref, shop[kind]['maker_number'], round(x, 3), round(y, 3), turn % 360, long, wide, land[3]]
            big.append(row + [shop[kind]['mass_g'], 505, load, feeder, pitch, lies])
    big.sort(key=lambda r: (r[10], r[11]))
    table(
        D4 / 'big.csv',
        'ref,part,x_mm,y_mm,turn_deg,long_mm,wide_mm,high_mm,gram,nozzle,load,feeder,pitch_mm,lies'.split(','),
        big,
    )
    print(f'{len(b.parts)} parts of {len(refs)} kinds, {joints} joints')
    print(f'One board US${there:.2f} from a board house, US${here:.2f} here, plus US${side:.2f} beside it')
    print(json.dumps({r[0]: r[1] for r in out if r[0].startswith(('saving', 'share', 'bought'))}))


if __name__ == '__main__':
    main()
