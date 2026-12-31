"""What Build32 costs, in US dollars without tax. Reads the quantities from the packs and the unit prices from prices.csv, writes cost_lines.csv and cost.csv.

basis in prices.csv:  exact = a published price for this part      similar = a published price for a close relative      guess = no price found, my own figure
The range of each line follows from its basis. Low and high are the plain sums of all lines, so they are wider than a real spread would be.
"""

import csv, json, math, pathlib, re, collections as C, glob, sys
import buying

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig')))
STATIONS = ('Stations/Bench', 'Stations/Winding')
SPREAD = dict(exact=(0.85, 1.2), similar=(0.65, 1.5), guess=(0.5, 2.0))


def number(s):
    m = re.search(r'[\d.]+', s.replace(',', ''))
    return float(m[0]) if m else None


def main():
    P = rd('inputs/prices.csv')
    FX = {r['match']: float(r['price']) for r in P if r['group'] == 'FX'}
    used = set()
    L = []

    def price(group, name):
        for r in P:
            if r['group'] == group and re.fullmatch(r['match'], name):
                used.add((group, r['match']))
                each = float(r['price'])
                cut = re.search(r'MGNR-?\d+-?R0?(\d+)|rail (\d+) mm', name)
                if cut and r['note'].startswith('per metre and per cut'):
                    each = each * int(cut[1] or cut[2]) / 1000 + 5  # one row for rails of any length
                return each * FX[r['currency']], r['basis'], r['source'], r['note']
        return None

    def add(part, group, name, what, qty, unit=''):
        got = price(group, name)
        L.append(
            dict(
                part=part,
                group=group,
                name=name,
                what=what,
                quantity=round(qty, 1 if qty >= 1 else 3),
                unit=unit,
                each_USD=round(got[0], 4) if got else '',
                basis=got[1] if got else 'NONE',
                source=got[2] if got else '',
                note=got[3] if got else '',
            )
        )

    # 1 bought parts of the order list: its own price where it has one, else prices.csv
    # the lists name some parts without their size: buying.split gives the lines that stand on the order
    for x, n, w, q in [
        (x, *y) for x in rd('Parts/order.csv') for y in buying.split(x['part_number'], x['what'], float(x['quantity']))
    ]:
        own = number(x['price']) if x['price'] else None
        cur = re.sub('[^A-Z]', '', x['currency'].upper())[:3]
        if own and cur in FX and not price('order', n):
            L.append(
                dict(
                    part='Bought parts of the machines',
                    group='order',
                    name=n,
                    what=w[:200],
                    quantity=q,
                    unit='',
                    each_USD=round(own * FX[cur], 4),
                    basis='exact' if not x['evidence'].startswith('search') else 'similar',
                    source=x['source_url'],
                    note='price from the order list',
                )
            )
        else:
            add('Bought parts of the machines', 'order', n, w[:200], q)
    # 2 motors and control terminals
    for x in rd('Electrical/terminals_to_buy.csv'):
        # what is 'made here' counts too: its price is the wire and the plugs
        if x['part_number'] == 'PSE541-M5' or x['part_number'] not in {o['part_number'] for o in rd('Parts/order.csv')}:
            for n, w, q in buying.split(x['part_number'], x['what'], float(x['quantity'])):
                add('Motors, control and wiring', 'control', n, w[:200], q)
    for x in P:  # whole-job items: quantity stands in the price table
        if x['group'] in ('central', 'frame', 'contract', 'workshop-buy', 'engineering', 'site', 'fill'):
            used.add((x['group'], x['match']))
            L.append(
                dict(
                    part=PART[x['group']],
                    group=x['group'],
                    name=x['match'],
                    what=x['what'],
                    quantity=float(x['quantity']),
                    unit=x['unit'],
                    each_USD=round(float(x['price']) * FX[x['currency']], 4),
                    basis=x['basis'],
                    source=x['source'],
                    note=x['note'],
                )
            )
    # 3 material by weight, with the study's 25 % stock allowance
    K = C.Counter()
    lines = C.Counter()
    light = {r['no'] for r in rd('Frame/light.csv')}
    for p in [*sorted(glob.glob(str(H / 'Machines/*/parts.csv'))), str(H / 'Frame/parts.csv')]:
        n = 32 if 'N02' in p else 1
        for x in rd(p):
            if x['make'] in ('BUY', 'UNIT') or 'Frame' in p and x['no'] in light:
                continue
            d = sorted(float(v) for v in re.findall(r'[\d.]+', x['size'])[:3]) or [0, 0, 0]
            g = x['grade']
            if g.startswith('EN AW'):
                g = (
                    'aluminium cut to size'
                    if d[1] > 40 and (d[0] <= 25 or d[0] <= 35 and d[1] > 250)
                    else 'aluminium bar'
                )  # same rule as in schedule.py
            K[g] += n * float(x['kg'] or 0)
            lines[g] += n
    grade = {
        (p.replace('\\', '/').split('/')[-2], x['no']): x['grade']
        for p in sorted(glob.glob(str(H / 'Machines/*/parts.csv')))
        for x in rd(p)
    }
    for x in rd('Parts/weld_pieces.csv'):  # metal that is milled away after the welding, bought with the pieces
        b, f = ([float(v) for v in x[k].split(' x ')] for k in ('blank', 'finished'))
        g, d = grade[x['machine'], x['part']], sorted(b)
        alu = g.startswith('EN AW')
        if alu:
            g = 'aluminium cut to size' if d[1] > 40 and (d[0] <= 25 or d[0] <= 35 and d[1] > 250) else 'aluminium bar'
        K[g] += (32 if x['machine'] == 'N02' else 1) * (math.prod(b) - math.prod(f)) * (2.7e-6 if alu else 7.85e-6)
    for x in rd('Frame/light_cuts.csv'):
        L.append(
            dict(
                part='Material and fasteners',
                group='material',
                name='frame: ' + x['stock'],
                what=f"{x['pieces']} pieces, {x['basis']}"[:70],
                quantity=float(x['buy']),
                unit=x['unit'],
                each_USD=float(x['each_USD']),
                basis='similar',
                source='',
                note='lightframe.py',
            )
        )
    for s in STATIONS:
        for x in rd(s + '/parts.csv'):
            K[
                (
                    'aluminium cut to size'
                    if x['material'].startswith(('EN AW', 'alu'))
                    else 'S275JR' if x['material'][:1] == 'S' and 'x' not in x['material'] else x['material']
                )
            ] += float(x['kg_each'] or 0) * float(x['quantity'] or 1)
    for k, v in K.items():
        if v > 0:
            add(
                'Material and fasteners',
                'material',
                k,
                f'{lines[k]} parts, net weight plus ' + ('8 %' if k == 'aluminium cut to size' else '25 %'),
                v * (1.08 if k == 'aluminium cut to size' else 1.25),
                'kg',
            )
    for n, q in sorted(buying.screws().items()):
        add('Material and fasteners', 'material', n, 'screws of the frame, the machines and the stages', q)
    h = rd('Holders/holders.csv')
    cm = lambda k: sum(float(x['volume_cm3'] or 0) * float(x['quantity']) for x in h if x['material'].startswith(k))
    add(
        'Material and fasteners',
        'material',
        'printed holders',
        'sensor holders, printed here in PETG and ASA',
        cm('nylon') * 1.27,
        'g',
    )
    add(
        'Material and fasteners',
        'material',
        'aluminium bar',
        'sensor holders, cut from solid',
        cm('alum') * 0.0027 * 2,
        'kg',
    )
    import stagemetal

    metal = C.Counter()
    for x in rd(stagemetal.TABLE):
        metal[x['line']] += float(x['kg']) * stagemetal.SAWN
    [add('Material and fasteners', 'material', k, stagemetal.WHAT, v, 'kg') for k, v in sorted(metal.items())]
    import slidein

    G = slidein.parts()[1]
    [
        add(
            'Material and fasteners',
            'material',
            k,
            'housings, sliders and saddles of the small actuators, sawn size',
            v if 'printed' in k else v / 1000,
            'g' if 'printed' in k else 'kg',
        )
        for k, v in G.items()
        if k != 'bush'
    ]
    add('Bought parts of the machines', 'slides', 'bush', 'bronze bushes of the small mechanisms', G['bush'])
    [add('Bought parts of the machines', 'slides', k, 'small mechanisms', v) for k, v in slidein.small().items()]
    for k, w, n in (
        ('label roll motor', 'N19: small geared motor with roller that pulls the label liner', 1),
        ('extra input and output module', 'safety state for run.py', 1),
        ('strain gauge', 'N01: four on the root of each fork blade measure the load', 8),
        ('spring plunger M6', 'A-Lead-comb: load pins', 2),
        (
            'band clamp 12 mm',
            'round the gearheads of the rack drives',
            len(json.loads((H / 'Stages/bands.json').read_text())),
        ),
        (
            'toughened epoxy',
            'for the joints of Stages/glued.csv, ten joints each',
            math.ceil(len(rd('Stages/glued.csv')) / 10),
        ),
    ):
        add('Bought parts of the machines', 'slides', k, w, n)
    s = rd('data/roster.csv')
    [
        add('People on site', 'labour', x['role'], x['note'], float(x['hours']), 'h')
        or L[-1].update(each_USD=round(float(x['pay_USD']) / max(1.0, float(x['hours'])), 2))
        for x in s
    ]
    cost = lambda parts: sum((x['each_USD'] or 0) * x['quantity'] for x in L if x['part'] in parts)
    for x in L:  # shares: first of the bought parts, then of everything
        if x['unit'] == 'percent of parts':
            x['each_USD'] = round(cost(PARTS[:2]) / 100, 2)
    for x in L:
        if x['unit'] == 'percent of all':
            x['each_USD'] = round(cost(PARTS) / 100, 2)
    none = [x['name'] for x in L if x['basis'] == 'NONE']
    for x in L:
        lo, hi = SPREAD.get(x['basis'], (0, 0))
        x['mid_USD'] = round((x['each_USD'] or 0) * x['quantity'])
        x['low_USD'] = round(x['mid_USD'] * lo)
        x['high_USD'] = round(x['mid_USD'] * hi)
    with open(H / 'data/cost_lines.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(
            f,
            [
                'part',
                'group',
                'name',
                'what',
                'quantity',
                'unit',
                'each_USD',
                'low_USD',
                'mid_USD',
                'high_USD',
                'basis',
                'source',
                'note',
            ],
            lineterminator='\n',
        )
        w.writeheader()
        w.writerows(L)
    T = C.OrderedDict((p, [0, 0, 0]) for p in PARTS)
    B = C.Counter()
    for x in L:
        for i, k in enumerate(('low_USD', 'mid_USD', 'high_USD')):
            T[x['part']][i] += x[k]
        B[x['basis']] += x['mid_USD']
    R = [(p, *v) for p, v in T.items()] + [('TOTAL', *(sum(v[i] for v in T.values()) for i in range(3)))]
    with open(H / 'data/cost.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(('part', 'low_USD', 'mid_USD', 'high_USD'))
        w.writerows(R)
    for r in R:
        print(f'{r[0]:42}', *(f'{v:>12,.0f}' for v in r[1:]))
    print(
        'share by basis',
        {k: f'{v / sum(B.values()):.0%}' for k, v in B.items()},
        '| lines',
        len(L),
        '| without price',
        len(none),
        none[:40],
    )
    print(
        'price rows never used',
        [r['match'] for r in P if r['group'] != 'FX' and (r['group'], r['match']) not in used][:20],
    )
    m = lambda k: sum(x[k] for x in L if x['part'] in PARTS[:2])
    o = lambda k: sum(x[k] for x in L if x['part'] in PARTS[2:4]) + sum(
        x[k] for x in L if x['name'].startswith('Early delivery')
    )
    share = sum(x['quantity'] for x in L if x['unit'] == 'percent of parts') / 100
    B_ = [(k[:-4], (m(k) * (1 + share) + o(k)) * 1.2) for k in ('low_USD', 'mid_USD', 'high_USD')]
    print(
        'parts, material, freight, spares and 20 % reserve only (no machine tools, workshop, people, engineering, rent):',
        *(f'{n} {v:,.0f}' for n, v in B_),
    )
    with open(H / 'data/cost_parts_only.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(('what', 'mid_USD'))
        w.writerows(
            [(p, sum(x['mid_USD'] for x in L if x['part'] == p)) for p in PARTS[:4]]
            + [
                (
                    'Early delivery of trial parts',
                    sum(x['mid_USD'] for x in L if x['name'].startswith('Early delivery')),
                ),
                ('Freight, duty and spare parts', round(m('mid_USD') * share)),
                ('Reserve 20 %', round((m('mid_USD') * (1 + share) + o('mid_USD')) * 0.2)),
                ('Total', round(B_[1][1])),
            ]
        )
    big = sorted(L, key=lambda x: -x['mid_USD'])[:25]
    [
        print(f"  {x['mid_USD']:>9,} {x['name'][:34]:34} {x['quantity']:>7} x {x['each_USD']:>9} {x['basis']}")
        for x in big
    ]
    return none


PART = {
    'central': 'Motors, control and wiring',
    'frame': 'Material and fasteners',
    'contract': 'Contract-made parts',
    'workshop-buy': 'Workshop, bought',
    'labour': 'People on site',
    'engineering': 'Engineering still to do',
    'site': 'Site, freight and reserve',
    'fill': 'First fill of materials for products',
}
PARTS = [
    'Bought parts of the machines',
    'Motors, control and wiring',
    'Material and fasteners',
    'Contract-made parts',
    'Workshop, bought',
    'People on site',
    'Engineering still to do',
    'Site, freight and reserve',
    'First fill of materials for products',
]
if __name__ == '__main__':
    sys.exit(1 if main() else 0)
