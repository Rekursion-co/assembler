"""Writes the lists of I1, F1 and C1 that come out of the circuits and the shop prices: python lists.py

parts.csv    every part with maker, price, tape, height, mass and heat rating. What the shop says stands in shop.csv
savings.csv  I1 and F1: what the bought sensors cost and what ours cost, for one factory
price.csv    C1: what one card costs
big.csv      the parts that N21 places

Prices were read on 26 December 2026. The price step is the one for all pieces of one factory.
"""

import collections
import csv
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE / '../..'
DAY = '2026-12-26'
SHOP = 'https://www.lcsc.com/product-detail/{}.html'
WIRE = 'https://www.arrow.com/en/manufacturers/avx/specialized-connectors/connector-terminal-blocks'
BARE = 'https://jlcpcb.com/news/discount-on-quality-4-layer-pcbs'
HOUSE = 'https://jlcpcb.com/help/article/pcb-assembly-price'
CABLE = 'https://www.wiltronics.com.au/product/52631/4-core-shielded-cable/'
ALLOY = 'https://www.thyssenkrupp-materials.co.uk/copper-alloys'
HEAD = (
    'group kind value what maker maker_number shop_number quantity unit_USD currency basis url read_on stock '
    'stock_enough tape_mm tape_source height_mm mass_g oven_C oven_source refs'
).split()
# load, feeder, pitch of the pocket or tape, how it lies
FEED = {
    'MCU': (1, 'L2', 8, 'data sheet of the maker: pin 1 at the round holes, behind. Look at the first reel'),
    'WIRE': (1, 'L4', 12, 'assumed: long side across the tape, openings away from the feed. Look at the first reel'),
    'CAP': (1, 'P1', 21, 'our own insert for the pocket plate: button up, slot to -y'),
    'IND': (1, 'L2', 12, 'usual for this size: ends along the tape. Has no right way round'),
    'MCU_C1': (1, 'P1', 10, 'our own insert for the pocket plate: pin 1 at -x +y'),
}
# kind of sensor: name in cost_lines.csv, pieces that it replaces
OLD = {
    'I1': ('E2S-W15 1M', 'PR08-2DP'),
    'F1': ('FX293X-040B-0010-L', 'FX293X-100A-0050-L', 'FX293X-100A-0200-L'),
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


def load(name):
    for k in ('circuit', 'board'):
        sys.modules.pop(k, None)
    spec = importlib.util.spec_from_file_location('circuit', HERE.parent / name / 'circuit.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def assembly(joints, kinds, boards):
    """Price of a board house for all boards of one order, its list of October 2026, parts on one side: the formula of tools_d4/lists.py."""
    return joints * 0.0016 + 25.56 + 8.21 + 1.53 * kinds + 24.63 + 0.49 * boards


def board(name, panels, pieces):
    """The lists of one kind of board. Gives prices of one piece: parts, bare board, assembly."""
    C = load(name)
    one = C.piece()
    copies = len(C.places()) if hasattr(C, 'places') else 1
    shop = {r['kind']: r for r in csv.DictReader(open(HERE / 'shop.csv', encoding='utf-8'))}
    refs = collections.defaultdict(list)
    for ref, kind, *_ in one.parts:
        refs[kind].append(ref)
    rows, money = [], collections.Counter()
    for kind, some in refs.items():
        if kind == 'CAP':
            continue
        r = shop.get(f'{kind}_{name}') or shop[kind]
        land, value = C.KIND[kind]
        n = len(some)
        total = n * copies * panels
        price = step(r['steps_USD'], total)
        page = SHOP.format(r['shop_number']) if r['shop_number'] else WIRE
        own = f'{kind}_{name}' in FEED
        tape = '' if own else r['tape_mm']
        rows.append(
            ['board', kind, value, r['what'], r['maker'], r['maker_number'], r['shop_number'], n, f'{price:.4f}', 'USD']
            + ['exact', page, DAY, r['stock'], 'yes' if int(r['stock']) >= total else 'no', tape]
            + ['usual for this package, EIA-481' if tape else 'loose in a tray', C.LAND[land][-1], r['mass_g'], r['oven_C']]
            + [r['oven_source'], ' '.join(some)]
        )
        money['parts'] += n * price
    joints = sum(1 for p in one.pads() if not p[0].startswith('TP') and p[3] == (0,)) * copies * panels

    def other(group, kind, value, what, maker, number, n, price, basis, url='', note=''):
        rows.append(
            [group, kind, value, what, maker, number, '', n, f'{price:.4f}', 'USD', basis, url, DAY, '', '', '', note] + [''] * 5
        )

    area = 106.30  # US$ for 1 m2: 100 boards of 100 x 100 mm
    size = f'160 x 120 x 2.0 mm, 4 layers, {copies} pieces' if copies > 1 else '160 x 120 x 2.0 mm, 4 layers'
    note = 'price of 2024 for 100 boards of 100 x 100 mm, by area. More for 2.0 mm, slots and few boards: NO DATA'
    other('bare', 'bare', size, f'bare board, 1/{copies} of a panel' if copies > 1 else 'bare board', 'JLCPCB', '', round(1 / copies, 4), area * C.W * C.D / 1e6, 'similar', BARE, note)  # noqa: E501
    money['bare'] = area * C.W * C.D / 1e6 / copies
    made = assembly(joints, len(refs), panels) / (copies * panels)
    note = f'price list of October 2026 for {panels} {"panels" if copies > 1 else "boards"}, {joints} joints'
    other('assembly', 'assembly', 'one side', 'placing and soldering by a board house', 'JLCPCB', '', 1, made, 'similar', HOUSE, note)
    money['assembly'] = made
    if name == 'I1':
        what = 'printed holder with two clamps, see fit.csv'
        other('side', 'holder', 'PETG, 6 g', what, 'own', '', 1, 0.12, 'guess', '', 'filament at US$20 for 1 kg')
        what = 'cable 4 x 0.25 mm2 with a shield, 1 m. The bought switches come with 1 m'
        other('side', 'cable', '1 m', what, 'any', '', 1, 1.2642, 'similar', CABLE, 'price in design/data/cost_lines.csv')
        money['side'] = 0.12 + 1.2642
    if name == 'F1':
        note = 'NO DATA for a price of CW111C in rods of 3/4 inch: 20 g at US$25 for 1 kg assumed'
        other('side', 'cap', 'rod of 19.05 mm, 7 mm of it', 'blank for the cap, CuNi2SiCr CW111C R650', 'any', '', 1, 0.50, 'guess', ALLOY, note)
        other('milling', 'milling', 'cap', 'milling the cap by a workshop. Made here: H-Mill-drill', 'any', '', 1, 8.0, 'guess', '', 'no offer was asked for')
        money['side'], money['milling'] = 0.50, 8.0
    table(HERE.parent / name / 'parts.csv', HEAD, rows)

    big = []
    places = C.places() if copies > 1 else [(0.0, 0.0, 0)]
    for i, (x, y, turn) in enumerate(places, 1):
        for ref, kind, u, v, t, _ in one.parts:
            if kind not in C.LANES:
                continue
            a, b = C.turned(u, v, turn)
            land = C.LAND[C.KIND[kind][0]]
            if kind == 'CAP':
                with open(HERE.parent / name / 'cap.csv', encoding='utf-8') as f:
                    part, gram = 'cap F1', max(float(r['gram']) for r in csv.DictReader(f))  # the heaviest cap, calculated from its shape
            else:
                r = shop.get(f'{kind}_{name}') or shop[kind]
                part, gram = r['maker_number'], r['mass_g']
            lane, feeder, pitch, lies = FEED.get(f'{kind}_{name}', FEED[kind])
            row = [f'{ref}_{i}' if copies > 1 else ref, part, round(x + a, 3), round(y + b, 3), (t + turn) % 360]
            row += [max(land[1:3]), min(land[1:3]), land[3], gram, 505, lane, feeder, pitch, lies]
            big.append(row)
    big.sort(key=lambda r: (r[10], r[11]))
    head = 'ref,part,x_mm,y_mm,turn_deg,long_mm,wide_mm,high_mm,gram,nozzle,load,feeder,pitch_mm,lies'.split(',')
    table(HERE.parent / name / 'big.csv', head, big)
    return money, rows, copies


def savings(name, panels, needed):
    money, rows, copies = board(name, panels, needed)
    lines = {r['name']: r for r in csv.DictReader(open(ROOT / 'design/data/cost_lines.csv', encoding='utf-8-sig'))}
    out, bought = [], 0.0

    def say(key, value, unit, what, source='parts.csv'):
        out.append((key, value if isinstance(value, int) else f'{value:.2f}', unit, what, source))

    for key in OLD[name]:
        r = lines[key]
        q, each = float(r['quantity']), float(r['each_USD'])
        bought += q * each
        say(f'old.{key}', q * each, 'USD', f'{q:g} x {each:.4f}, bought today, basis {r["basis"]}', 'design/data/cost_lines.csv')
    made = copies * panels
    say('bought.replaced_USD', bought, 'USD', 'what these sensors of one factory cost today', 'sum')
    say('boards.factory', needed, 'pieces', 'places in one line, see fit.csv', 'design/data/cost_lines.csv')
    say('boards.panels', panels, 'panels', f'{copies} pieces on each', 'circuit.py')
    say('boards.all', made, 'pieces', f'{made - needed} spare', 'product')
    for key, what in (
        ('parts', 'parts of one piece'),
        ('bare', 'bare board of one piece'),
        ('assembly', 'placing and soldering by a board house, one piece'),
        ('milling', 'milling the cap by a workshop, one piece'),
        ('side', 'what is not on the board: ' + {'I1': 'printed holder and 1 m of cable', 'F1': 'blank for the cap'}[name]),
    ):
        if money[key]:
            say(f'board.{key}_USD', money[key], 'USD', what)
    here = money['parts'] + money['bare'] + money['side']
    there = here + money['assembly'] + money['milling']
    say('board.each_USD', there, 'USD', 'one piece, bought from a board house' + (' and a workshop' if money['milling'] else ''))
    say('board.each_here_USD', here, 'USD', 'one piece made here: parts, bare board and material only')
    say('saving.first_factory_USD', bought - made * there, 'USD', f'{made} pieces bought from others', 'difference')
    say('saving.made_here_USD', bought - made * here, 'USD', f'{made} pieces made here', 'difference')
    shares(out, rows, there)
    table(HERE.parent / name / 'savings.csv', ('name', 'value', 'unit', 'what', 'source'), out)
    print(name, {k: v for k, v, *_ in out if k.startswith(('saving', 'board.each', 'bought'))})


def shares(out, rows, whole):
    for basis in ('exact', 'similar', 'guess'):
        part = 100 * sum(float(r[7]) * float(r[8]) for r in rows if r[10] == basis) / whole
        out.append((f'share.{basis}', f'{part:.1f}', '%', f'of the money for one piece rests on prices of the kind: {basis}', 'parts.csv'))


def card():
    money, rows, _ = board('C1', 2, 1)
    here = money['parts'] + money['bare']
    there = here + money['assembly']
    out = [
        ('board.parts_USD', f'{money["parts"]:.2f}', 'USD', 'parts of one card at the price for two', 'parts.csv'),
        ('board.bare_USD', f'{money["bare"]:.2f}', 'USD', 'bare board by area. A board house makes at least five', 'parts.csv'),
        ('board.assembly_USD', f'{money["assembly"]:.2f}', 'USD', 'one of two cards from a board house', 'parts.csv'),
        ('board.each_USD', f'{there:.2f}', 'USD', 'one card, bought from a board house as one of two', 'sum'),
        ('board.each_here_USD', f'{here:.2f}', 'USD', 'one card made here: parts and bare board only', 'sum'),
    ]
    shares(out, rows, there)
    table(HERE.parent / 'C1/price.csv', ('name', 'value', 'unit', 'what', 'source'), out)
    print('C1', {k: v for k, v, *_ in out})


if __name__ == '__main__':
    savings('I1', 2, 27)
    savings('F1', 3, 35)
    card()
