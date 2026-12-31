"""What stands on the orders: every line of the price list with maker, part number, link or drawing, so that somebody who does not know the project can buy it.

python src/buying.py            writes Parts/to_order.csv, Parts/anodise.csv, Parts/order_plan.csv and Parts/order_dates.csv, returns 1 if a line cannot be ordered as it stands
python src/buying.py --links    opens every address once and writes inputs/links.csv (needs the network, a few minutes)

inputs/buy_as.csv says how a line is bought:   catalogue = maker, part number and the page of this part      standard = any maker, the standard and the size
drawing = made to a drawing      list = one row for each piece in the named file      made here = from stock, sizes in the text      by need = used machines and tool sets, what they must do
kit = the rows of inputs/kits_to_buy.csv with this name
seen: page or sheet = read there      search = seen in a search result only, the shop refuses programs
"""

import csv, datetime as dt, glob, math, pathlib, re, sys, collections as C, functools

sys.dont_write_bytecode = True
import finish, joinparts, sheets, watches

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig')))
BUY = ('order', 'control', 'slides', 'material', 'central', 'contract', 'fill', 'workshop-buy')
STANDARD = r'(ISO|DIN|EN|IEC|AS|AS/NZS|IPC|OIML|TIA|IEC/EN|ISO/IEC|ISO/ASTM)( R)?[ -](J-STD-)?\d'
KERF = 2.5  # mm lost by each saw cut in a rack
STYLE = {
    'counterbore': 'ISO 4762',
    'on the surface': 'ISO 4762',
    'vendor flange': 'ISO 4762',
    'countersunk': 'ISO 10642',
    'pan head': 'ISO 7380-1',
}


def wr(p, rows, head=None):
    with open(H / p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, head or list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- lines that hide several sizes


def ball_screws(name, limits, screws):
    """One line for each whole length. What is longer than the maker cuts goes to a second maker, to the drawing."""
    L = next(x for x in limits if x['series'] == name)
    out, long = C.OrderedDict(), []
    for s in sorted(screws, key=lambda s: float(s['A_whole'])):
        if s['part_number'] != name:
            continue
        a = max(math.ceil(float(s['A_whole'])), int(L['smallest']))
        if a > int(L['longest']):
            long.append(s)
            continue
        out.setdefault(f"{name}-{L['letter']}{a}", []).append(s)
    n = lambda S: sum(int(s['pieces']) for s in S)
    q = lambda S: ', '.join(
        f"{s['no']} {float(s['A_whole']):g} mm" + f" x{s['pieces']}" * (s['pieces'] != '1') for s in S
    )
    R = [(k, f'ball screw with nut, becomes {q(S)}, see Stages/ball_screws.pdf', n(S)) for k, S in out.items()]
    if long:
        R.append((f"{L['custom']} ball screw to drawing", f'{q(long)}, see Stages/ball_screws.pdf', n(long)))
    return R


def racks(name, rows):
    """Bars of 500 and 1000 mm, longest pieces first, each piece into the shortest rest that holds it."""
    P = sorted(
        (
            (float(re.search(r'cut to ([\d.]+) mm', r['detail'])[1]), r['axis'])
            for r in rows
            if r['part_number'] == name and r['machine'] != 'N05'
        ),
        reverse=True,
    )
    bars = []  # [length, rest, pieces]
    for a, ax in P:
        b = min((b for b in bars if b[1] >= a), key=lambda b: b[1], default=None)
        if b is None:
            b = [500 if a <= 500 else 1000, 500 if a <= 500 else 1000, []]
            bars.append(b)
        b[1] -= a + KERF
        b[2].append(f'{a:g} {ax}')
    return [
        (
            name.replace('-500-', f'-{n}-'),
            'cut here: ' + ' | '.join(' + '.join(b[2]) for b in bars if b[0] == n),
            sum(b[0] == n for b in bars),
        )
        for n in (500, 1000)
        if any(b[0] == n for b in bars)
    ]


def belts(name, rows):
    """Open belts are sold by the number of teeth, 3 mm each. Without a length in the list: 500 teeth, cut here."""
    K = C.OrderedDict()
    for r in rows:
        if r['part_number'] == name and float(r['quantity']):
            a = re.match(r'(\d+) mm', r['detail'])
            k = f'{name}-{math.ceil(int(a[1]) / 3) if a else 500}'
            K.setdefault(k, []).append(r['axis'])
    return [(k, 'open belt for ' + ', '.join(v), len(v)) for k, v in K.items()]


@functools.lru_cache
def tables():
    return rd('inputs/series_limits.csv'), rd('Stages/ball_screws.csv'), rd('Parts/mechanics.csv')


def split(name, what, quantity):
    """The lines that really stand on the order for one line of the lists: [(name, what, quantity)]."""
    limits, screws, mech = tables()
    if any(x['series'] == name for x in limits):
        R = ball_screws(name, limits, screws)
    elif name.startswith('CALB-') and '-500-' in name:
        return racks(name, mech)
    elif name == 'CDTD-P2-B-S3M-100':
        R = belts(name, mech)
    elif name in ('blade fuse ATO', 'ferrule'):
        R = [(f'{name} {b}', what.split(', ')[-1], int(a)) for a, b in re.findall(r'(\d+) x ([\d.]+ (?:A|mm2))', what)]
    else:
        return [(name, what, quantity)]
    if sum(r[2] for r in R) != quantity:
        raise ValueError(f'{name}: {quantity} in the list, {sum(r[2] for r in R)} by size')
    return R


def real(r):
    """Not a joint or screw whose drawn part gave way to a bought drive. A bracket's number in this column means that the screw holds the bracket, so it is real."""
    return r.get('replaced') != 'yes'


def screws():
    """All screws by standard and size, with the washers."""
    N = C.Counter()
    for p in [*sorted(glob.glob(str(H / 'Machines/*/screws.csv'))), str(H / 'Frame/screws.csv')]:
        for r in filter(real, rd(p)):
            N[f"{STYLE[r['style']]} M{r['M']}x{r['L']}"] += 32 if 'N02' in p else 1
    for r in rd('Stages/fixings.csv'):
        N[f"ISO 4762 M{r['M']}x{r['length']}"] += 1
    N['ISO 4762 M2x6'] += 2 * len(watches.eyes())  # each eye on its holder
    N.update(joinparts.total()[0])  # rails on their bars, ball nuts on their blocks
    return N


# ---------------------------------------------------------------- the order list


def surface(size):
    """m2 of the block round a part."""
    s = [float(v) for v in re.findall(r'[\d.]+', size)[:3]]
    return 2 * (s[0] * s[1] + s[1] * s[2] + s[0] * s[2]) / 1e6 if len(s) == 3 else 0.0


def small(want):
    """Brackets, drives, slides, units and feeds with this finish."""
    out = []
    for p in sheets.parts():
        if finish.part(p['file'], p['key'], p['mat'], p['text']) == want:
            out.append(dict(machine=re.split('[,/]', p['use'])[0], no=p['key'], name=p['use'], pieces=p['qty'], size=p['size'], grade=p['mat'], m2=round(p['qty'] * surface(p['size']), 4)))  # fmt: skip
    return out


def paint():
    """Steel that gets primer and one coat, with its surface: what the paint of the order has to cover."""
    out = []
    for p in [*sorted(glob.glob(str(H / 'Machines/*/parts.csv'))), str(H / 'Frame/parts.csv')]:
        m = pathlib.Path(p).parent.name
        for r in rd(p):
            if r['make'] == 'MAKE' and r['name'] != 'Floor slab' and finish.of(r['grade']) == finish.PAINTED:
                n = 32 if m == 'N02' else 1
                out.append(dict(machine=m, no=r['no'], name=r['name'], pieces=n, size=r['size'], grade=r['grade'], m2=round(n * surface(r['size']), 4)))  # fmt: skip
    return out + small(finish.PAINTED)


def harden():
    """Made parts of tool steel that a shop hardens after milling: inputs/sheet_notes.csv says how."""
    kg = {n: r for r in rd('Parts/cut_list.csv') for n in r['for'].split('; ')}
    out = []
    for r in rd('inputs/sheet_notes.csv'):
        if r['text'].startswith('Harden'):
            c = kg.get(r['part'])
            out.append(dict(part=r['part'], pieces=1, steel=c['material'] if c else '', treatment=r['text'], hardness=re.search(r'[\d.]+ to [\d.]+ HRC', r['text'])[0], drawing='Units/feeds.pdf'))  # fmt: skip
    return out


def anodise():
    """Aluminium parts that slide or touch the product."""
    out = []
    for p in sorted(glob.glob(str(H / 'Machines/*/joints.csv'))):
        d = pathlib.Path(p).parent
        parts = {r['no']: r for r in rd(d / 'parts.csv')}
        no = finish.touched([j for j in rd(p) if real(j)])
        for k in sorted(no & set(parts)):
            r = parts[k]
            s = sorted((float(v) for v in re.findall(r'[\d.]+', r['size'])[:3]), reverse=True)
            if r['make'] == 'MAKE' and finish.of(r['grade'], True) == finish.ANODISED and len(s) == 3:
                n = 32 if d.name == 'N02' else 1
                m2 = 2 * n * (s[0] * s[1] + s[1] * s[2] + s[0] * s[2]) / 1e6
                out.append(
                    dict(
                        machine=d.name,
                        no=k,
                        name=r['name'],
                        pieces=n,
                        size=r['size'],
                        grade=r['grade'],
                        m2=round(m2, 4),
                    )
                )
    return out + small(finish.ANODISED)


def rows():
    rules = [(r['group'], re.compile(r['match']), r) for r in rd('inputs/buy_as.csv')]
    own = {r['part_number']: r for r in rd('Parts/order.csv')}
    term = {r['part_number']: r for r in rd('Electrical/terminals_to_buy.csv')}
    kits = C.defaultdict(list)
    [kits[k['kit']].append(k) for k in rd('inputs/kits_to_buy.csv')]
    out = []
    for x in rd('data/cost_lines.csv'):
        q = float(x['quantity'] or 0)
        if x['group'] not in BUY:
            continue
        if x['basis'] == 'exact' and x['mid_USD'] and x['each_USD'] and float(x['each_USD']) == 0:
            continue  # the price list says that the same goods stand in another line: nobody shall order them twice
        base = dict(
            group=x['group'],
            item=x['name'],
            what=x['what'],
            quantity=f'{q:g}',
            unit=x['unit'] or 'pieces',
            how='',
            maker='',
            part_number='',
            specification='',
            file='',
            source='',
            seen='',
            second_source='',
            note='',
            each_USD=x['each_USD'],
            line_USD=x['mid_USD'],
            price_is=x['basis'],
        )
        m, r = next(((m, r) for g, e, r in rules if g == x['group'] and (m := e.fullmatch(x['name']))), (None, None))
        if r and r['how'] == 'kit':
            for k in kits.get(x['name']) or [{}]:
                n = float(k.get('quantity') or 0) * q
                out.append(
                    base
                    | {
                        c: k.get(c, '')
                        for c in ('unit', 'how', 'maker', 'part_number', 'specification', 'source', 'seen', 'note')
                    }
                    | dict(
                        item=f"{x['name']}: {k.get('item', '')}",
                        quantity=f'{n:g}',
                        each_USD='',
                        line_USD='',
                        price_is='in the kit',
                    )
                )
            continue
        if r:
            put = lambda c: re.sub(r'\\(\d)', lambda g: m[int(g[1])] or '', r[c])
            v = {
                c: put(c)
                for c in (
                    'how',
                    'maker',
                    'part_number',
                    'specification',
                    'file',
                    'source',
                    'seen',
                    'second_source',
                    'note',
                )
            }
            v['specification'] = v['specification'] or x['what']
            v['source'] = v['source'] or (x['source'] if deep(x['source']) else '')
        else:  # the choice of the part lists stands
            o = own.get(x['name'], {})
            t = term.get(x['name'], {})
            u = next((u for u in (o.get('source_url', ''), x['source']) if deep(u)), '')
            v = dict(
                how='catalogue',
                maker=o.get('maker') or t.get('maker', ''),
                part_number=x['name'],
                specification=o.get('what') or t.get('what', ''),
                source=u,
                seen={'search snippet': 'search', 'assumed': 'assumed'}.get(o.get('evidence', ''), 'page'),
                note=o.get('warning', ''),
            )
        out.append(base | v)
    return out


# ---------------------------------------------------------------- the check


def deep(u):
    """True for the address of one part, False for a front page or a search."""
    m = re.fullmatch(r'https?://[^/\s]+(/\S*)?', u or '')
    return bool(
        m and len((m[1] or '').strip('/')) > 2 and not re.search(r'/wholesale|/search|[?&](q|k|SearchText)=', u)
    )


VAGUE = re.compile(r'(any\b.*|similar|generic|maker|unknown|see .*|\?|tbd|)', re.I)


def faults(r, limits, links, exists):
    """Why nobody could order this line. Empty: it can be ordered."""
    F = []
    how, pn, sp, src = r['how'], r['part_number'], r['specification'], r['source']
    if not float(r['quantity'] or 0) > 0:
        F.append('no quantity')
    if how == 'catalogue':
        if VAGUE.fullmatch(r['maker'].strip()):
            F.append('no maker')
        if VAGUE.fullmatch(pn.strip()):
            F.append('no part number')
        if not deep(src):
            F.append('no page of this part')
        if r['seen'] not in ('page', 'sheet', 'search'):
            F.append('part number is assumed')
    elif how == 'standard':
        if not re.search(STANDARD, pn):
            F.append('no standard')
        if not re.search(r'\d', sp):
            F.append('no size')
    elif how in ('drawing', 'list'):
        if not r['file']:
            F.append('no drawing or list')
    elif how in ('made here', 'by need'):
        if len(sp) < 40 or len(re.findall(r'\d+', sp)) < 2:
            F.append('not described with sizes')
    else:
        F.append('nobody wrote how it is bought')
    F += [f'file {p} is missing' for p in r['file'].split() if not exists(p)]
    for u in [src] if src else []:
        s = links.get(u)
        if s is None:
            F.append('link never opened')
        elif s in DEAD:
            F.append(f'dead link ({s})')
    for L in limits:
        m = re.fullmatch(re.escape(f"{L['series']}-{L['letter']}") + r'(\d+)', pn)
        if m and not int(L['smallest']) <= int(m[1]) <= int(L['longest']):
            F.append(f"length {m[1]} is outside {L['smallest']} to {L['longest']} mm")
        if pn == L['series']:
            F.append('length is missing')
    if re.match(r'BPGF-|BSHD-', pn) or 'ball screw to drawing' in r['item']:
        if not any(deep(u) for u in r['second_source'].split()):
            F.append('ball screw without a second source')
    if re.fullmatch(r'CALB-C2-JQ-1\.0-(\d+)-GA', pn) and pn.split('-')[4] not in ('100', '300', '500', '1000'):
        F.append('no bar of this length')
    return F


DEAD = ('404', '410', 'gone', 'no answer')


def missing(mech, order):
    """Parts of a drive that stand in no order, or in fewer pieces."""
    need = C.Counter()
    for r in mech:
        pn, q = r['part_number'], float(r['quantity'] or 0) * (32 if r['machine'] == 'N02' else 1)
        if not pn or not q or pn.startswith('see ') or pn == 'inside the purchased unit':
            continue
        if r['machine'] == 'N05' and r['role'] == 'rack':  # SR1-500 of the order list
            continue
        need['RM-ASMO-05Y' if pn == '24 V worm gearmotor' else pn] += q
    have = {r['part_number']: float(r['quantity']) for r in order}
    return [f'{k}: {n:g} needed, {have.get(k, 0):g} ordered' for k, n in need.items() if have.get(k, 0) < n - 1e-6]


def unnamed(purchased, replaced):
    """Bought items of the machines without a part."""
    return [
        f"{m}: {r['name']}"
        for m, R in purchased.items()
        for r in R
        if r['vendor_part'] in ('', 'OPEN') and r['name'] not in replaced(m)
    ]


def selftest(R, limits, links, exists, mech, order):
    """The same check on faulty copies. Every fault must be found."""
    good = lambda how: next(r for r in R if r['how'] == how and not faults(r, limits, links, exists))
    c, s, m, d = good('catalogue'), good('standard'), good('made here'), good('list')
    T = [
        ('no maker', c | dict(maker='any')),
        ('no part number', c | dict(part_number='similar')),
        ('front page as link', c | dict(source='https://jlcmc.com')),
        ('search as link', c | dict(source='https://www.aliexpress.us/w/wholesale-stepper-driver.html')),
        ('assumed number', c | dict(seen='assumed')),
        ('no quantity', c | dict(quantity='0')),
        ('no rule', c | dict(how='')),
        ('standard without number', s | dict(part_number='screw')),
        ('standard without size', s | dict(specification='by the box')),
        ('text without sizes', m | dict(specification='a bar with some holes for the earth wires of the cabinets')),
        ('list that is not there', d | dict(file='Parts/no_such_list.csv')),
        ('screw longer than made', c | dict(part_number=f"BPGF-C5-08-5-{522}")),
        ('screw without length', c | dict(part_number='BPGF-C5-10-10')),
        (
            'ball screw from one maker only',
            next(r for r in R if r['part_number'].startswith('BPGF-')) | dict(second_source=''),
        ),
        ('rack of 600 mm', c | dict(part_number='CALB-C2-JQ-1.0-600-GA')),
    ]
    bad = [n for n, r in T if not faults(r, limits, links, exists)]
    if not faults(c, limits, links | {c['source']: '404'}, exists):
        bad.append('dead link')
    if not faults(c, limits, {k: v for k, v in links.items() if k != c['source']}, exists):
        bad.append('link never opened')
    n5 = {r['part_number'] for r in mech if r['machine'] == 'N05' and r['part_number']}
    if not missing(mech, [r for r in order if r['part_number'] not in n5]):
        bad.append('drive parts of N05 left out')
    if not unnamed({'X': [dict(vendor_part='OPEN', name='feeder')]}, lambda m: ()):
        bad.append('open item')
    return len(T) + 4, bad


def open_links(U):
    """Opens each address once. A shop that refuses programs is noted as refused: a person has to look there."""
    import concurrent.futures as cf, urllib.request, urllib.error

    def one(u):
        q = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
        try:
            with urllib.request.urlopen(q, timeout=25) as a:
                t = a.read(400000).decode('utf-8', 'replace')
                n = re.search(r'<title[^>]*>([^<]*)', t)
                n = re.sub(r'\s+', ' ', n[1]).strip() if n else ''
                gone = re.search(r'not found|page unavailable|\b404\b|^PCB Prototype', n, re.I)
                return u, 'gone' if gone else '200', n[:90]
        except urllib.error.HTTPError as e:
            return u, str(e.code) if e.code in (404, 410) else 'refused', ''
        except Exception:
            return u, 'no answer', ''

    with cf.ThreadPoolExecutor(3) as ex:
        return list(ex.map(one, sorted(U)))


# ---------------------------------------------------------------- dates


def dates():
    return {r['name']: r['value'] for r in rd('inputs/order_dates.csv')}


def arrives(day, make, ship, china, D):
    """Day of arrival. Makers in China do not work between the two dates around the New Year."""
    a, b = (dt.date.fromisoformat(D[k]) for k in ('china_stops', 'china_works_again'))
    while make > 0:
        if not (china and a <= day < b):
            make -= 1
        day += dt.timedelta(1)
    if china and a <= day < b:
        day = b
    return day + dt.timedelta(ship)


def plan(R, D, suppliers, trials):
    """Trial parts first, then what waits for no trial, then the rest after the trials."""
    day = lambda k: dt.date.fromisoformat(D[k])
    n = lambda k: dt.timedelta(int(D[k]))
    G = C.OrderedDict()
    lost = [
        f"{t['trial']}: {t['match']}"
        for t in trials
        if not any(r['group'] == t['group'] and re.fullmatch(t['match'], r['item'].split(': ')[0]) for r in R)
    ]
    for r in R:
        s = next(
            (
                s
                for s in suppliers
                if re.fullmatch(s['match'], r['maker']) and re.fullmatch(s['part'] or '.*', r['item'])
            ),
            None,
        )
        if not s:
            lost.append(f"{r['maker']}: {r['item']}")
            continue
        if s['origin'] == 'here':
            continue
        t = ' '.join(
            t['trial']
            for t in trials
            if t['group'] == r['group'] and re.fullmatch(t['match'], r['item'].split(': ')[0])
        )
        G.setdefault((s['match'], s['part'], bool(t)), dict(s=s, trial=set(), L=[]))['L'].append(r)
        G[s['match'], s['part'], bool(t)]['trial'] |= set(t.split())
    arr = lambda d, g: arrives(d, int(g['s']['make_days']), int(g['s']['ship_days']), g['s']['origin'] == 'China', D)
    T = [g for k, g in G.items() if k[2]]
    first = day('first_order')
    # sensors with a very long lead are tried when they come: they do not hold up the other trials
    quick = [g for g in T if int(g['s']['make_days']) <= 60]
    start_trials = max(arr(first, g) for g in quick) + dt.timedelta(1)
    main_order = start_trials + n('trial_days')
    second = day('second_order')
    for g in G.values():
        slow = int(g['s']['make_days']) > 60 or g['s']['all_at_once']  # little stock: take it before others do
        g['on'] = first if slow else main_order if g['trial'] else second
        g['here'] = arr(g['on'], g)
        china = g['s']['origin'] == 'China'
        g['leaves'] = day('china_stops') - dt.timedelta(int(g['s']['make_days'])) if china else ''
    monday = lambda d: d + dt.timedelta(-d.weekday() % 7)
    begin = monday(max(g['here'] for g in G.values() if int(g['s']['make_days']) <= 60) + n('goods_in_days'))
    late = monday(max(g['here'] for g in G.values()) + n('goods_in_days'))
    out = []
    for g in G.values():
        last = begin - n('goods_in_days')
        d = last
        while arr(d, g) > last:
            d -= dt.timedelta(1)
        for r in g['L']:
            r.update(supplier=g['s']['name'], order_on=g['on'], latest_order=d)
        s = g['s']
        money = sum(float(r['line_USD'] or 0) for r in g['L'])
        out.append(
            dict(
                order_on=g['on'],
                latest_order=d,
                before_the_holiday=g['leaves'],
                arrives=g['here'],
                spare_days=(d - g['on']).days,
                supplier=s['name'],
                origin=s['origin'],
                waits_for=' '.join(sorted(g['trial'], key=lambda t: int(t[1:]))) if g['on'] == main_order else '',
                trial_pieces_on=first if g['trial'] else '',
                lines=len(g['L']),
                about_USD=round(money),
                make_days=s['make_days'],
                ship_days=s['ship_days'],
                times_are=s['basis'],
                biggest='; '.join(r['item'][:40] for r in sorted(g['L'], key=lambda r: -float(r['line_USD'] or 0))[:3]),
            )
        )
    out.sort(key=lambda r: (r['order_on'], r['latest_order']))
    machines = [r for r in out if r['supplier'].startswith('Used')]

    def sums(w):
        S = [r for r in out if r['order_on'] == w and r not in machines]
        return f"{sum(r['lines'] for r in S)} lines, about US${sum(r['about_USD'] for r in S):,.0f}"

    sl = [r for r in out if int(r['make_days']) > 60]
    cn = [r for r in out if r['origin'] == 'China' and r['order_on'] == second]
    away = min(r['before_the_holiday'] for r in cn)
    if away < second:
        lost.append(f'what is ordered on {second} leaves China after the holiday, the last day is {away}')
    M = [
        (first - dt.timedelta(7), 'Ask for quotes with Papers/Quotes', 'permission to send them'),
        (begin - dt.timedelta(49), 'Consultant starts on Papers/hazards.csv and the safety concept', 'contract'),
        (begin - dt.timedelta(42), 'Electrician checks Papers/Electrician and the building supply', 'licence'),
        (begin - dt.timedelta(3), 'Workshop machines tested, one part each', 'machines in place and connected'),
        (
            first,
            'Order the trial pieces of Papers/trials.csv by air, and the lines with a long delivery time',
            f'{len(T)} suppliers for the trials; {len(sl)} with a long time: ' + ', '.join(r['supplier'] for r in sl),
        ),
        (
            second,
            'Order everything that waits for no trial',
            f"{sums(second)}, and used machines and tools for about US${sum(r['about_USD'] for r in machines):,.0f}",
        ),
        (
            away,
            'Last day for the lines from China that wait for no trial: ordered later, they leave after the holiday',
            'column before_the_holiday of Parts/order_plan.csv gives the day of each supplier',
        ),
        (day('china_stops'), 'Factories in China stop', D['china_note']),
        (day('new_year'), 'Chinese New Year', 'public holiday 5 to 13 February 2027'),
        (
            day('china_works_again'),
            'Factories in China work again',
            'orders of the weeks between wait in line until now',
        ),
        (start_trials, 'Trials start, every quick trial piece is here', 'a bench, two people for two weeks'),
        (main_order, 'Main order of everything that waited for a trial', sums(main_order)),
        (begin - n('goods_in_days'), 'Goods-in: count, measure the first piece of each kind', 'all deliveries'),
        (begin, 'Earliest start of the 30 days', 'if the lines with a long time are bought from the stock of a dealer'),
        (
            late,
            'Start of the 30 days if the maker has to make those lines',
            ', '.join(f"{r['supplier']} {r['arrives']}" for r in sl),
        ),
    ]
    return out, [dict(date=a, what=b, needs=c) for a, b, c in sorted(M, key=lambda m: m[0])], lost


def stage_metal():
    """{machine: {price line: kg}} of the blanks for the brackets, the sensor holders and the made stage parts, as Parts/cut_list.csv saws them, with 15 % for the saw and the ends of the bars."""
    home = {f'bracket {r["no"]}': r['machine'] for r in rd('Stages/adapters.csv')}
    home |= {f'holder {r["no"]}': r['machine'] for r in rd('Holders/holders.csv')}
    names = sorted((p.name for p in (H / 'Machines').iterdir() if p.is_dir()), key=len, reverse=True)
    out = C.defaultdict(C.Counter)
    for r in rd('Parts/cut_list.csv'):
        G = r['for'].split('; ')
        for w in G:
            m = home.get(w) or next((m for m in names if re.match(re.escape(m) + r'_[A-Z]\d*_', w)), None)
            if m and r['material'].startswith(('EN AW', 'S2', 'S3', 'C45')):
                out[m]['aluminium bar' if r['material'].startswith('EN AW') else 'steel'] += float(r['kg']) / len(G) * 1.15
    return out


def main():
    import slidein

    A, PAINT = anodise(), paint()
    wr('Parts/anodise.csv', A)
    wr('Parts/paint.csv', PAINT)
    wr('Parts/harden.csv', harden())
    R = rows()
    exists = lambda p: bool(glob.glob(str(H / p)))
    limits = rd('inputs/series_limits.csv')
    if '--links' in sys.argv:
        U = {r['source'] for r in R if r['source']}
        U |= {u.strip('.,;)') for r in R for u in r['second_source'].split() if u.startswith('http')}
        old = {r['link']: r for r in rd('inputs/links.csv')} if exists('inputs/links.csv') else {}
        new = U if '--all' in sys.argv else {u for u in U if u not in old or old[u]['answer'] in DEAD}
        got = {u: dict(link=u, answer=a, title=t, opened=dt.date.today()) for u, a, t in open_links(new)}
        wr('inputs/links.csv', [got.get(u) or old[u] for u in sorted(U)], ['link', 'answer', 'title', 'opened'])
    links = {r['link']: r['answer'] for r in rd('inputs/links.csv')}
    mech, order = rd('Parts/mechanics.csv'), rd('Parts/order.csv')
    for i, r in enumerate(R, 1):
        r['fault'] = '; '.join(faults(r, limits, links, exists))
    bad = [r for r in R if r['fault']]
    lack = missing(mech, order)
    nameless = unnamed(
        {pathlib.Path(p).parent.name: rd(p) for p in glob.glob(str(H / 'Machines/*/purchased.csv'))}, slidein.replaced
    )
    m2 = sum(a['m2'] for a in A)
    paid = next(float(r['quantity']) for r in R if r['item'] == 'Clear anodising')
    m2p = sum(a['m2'] for a in PAINT)
    cans = next(float(m[1]) for r in R if r['item'].startswith('Paint and oil') if (m := re.search(r'on ([\d.]+) m2', r['specification'])))  # fmt: skip
    n, blind = selftest(R, limits, links, exists, mech, order)
    # T1 to T20 belong to the whole line. P12 to P35 are trials of the cells, which only design/FirstLine buys
    tried = [t for t in rd('inputs/trial_parts.csv') if t['trial'].startswith('T')]
    for r in R:
        t = [t for t in tried if t['group'] == r['group'] and re.fullmatch(t['match'], r['item'].split(': ')[0])]
        r['trial'] = ' '.join(x['trial'] for x in t)
        r['first_pieces'] = min(float(r['quantity']), max(int(x['pieces']) for x in t)) if t else ''
        r.update(supplier='', order_on='', latest_order='')
    P, M, lost = plan(R, dates(), rd('inputs/suppliers.csv'), tried)
    wr('Parts/to_order.csv', [dict(no=i) | r for i, r in enumerate(R, 1)])
    wr('Parts/order_plan.csv', P)
    wr('Parts/order_dates.csv', M)
    late = [r['supplier'] for r in P if r['spare_days'] < 0 and int(r['make_days']) <= 60]
    print(
        f"buying: {len(R)} lines, {len(bad)} cannot be ordered | {dict(C.Counter(r['how'] for r in R))} | only seen in a search result {sum(r['seen'] == 'search' for r in R)}, link refuses programs {sum(links.get(r['source']) == 'refused' for r in R)}"
    )
    [print('  cannot be ordered:', r['group'], '|', r['item'], '|', r['fault']) for r in bad]
    [print('  missing in Parts/order.csv:', x) for x in lack]
    [print('  bought item without a part:', x) for x in nameless]
    [print('  no delivery time, or a trial without its part:', x) for x in lost]
    [print('  ordered too late:', x) for x in late]
    if m2p > cans:
        print(f'  paint: {m2p:.1f} m2 in the list, the order covers {cans:g} m2')
    if m2 > paid:
        print(f'  anodising: {m2:.1f} m2 in the list, {paid:g} m2 paid')
    print(f'faulty copies found {n - len(blind)} of {n}', blind or '')
    print('dates:', ' | '.join(f"{m['date']} {m['what'][:46]}" for m in M))
    return bool(bad or lack or nameless or lost or late or blind or m2 > paid or m2p > cans)


if __name__ == '__main__':
    sys.exit(main())
