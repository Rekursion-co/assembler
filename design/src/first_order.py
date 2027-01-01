"""Everything to buy for the first line, from the lists of the study. Called by firstline.py.

It starts with the order list of all 56 machines (Parts/to_order.csv) and takes the steps of planning/price_plan.csv one after the other: places that wait, the cells,
our own boards, motors and screws, the swaps. Every step is written down as changes of single lines, so the sum of each step stands beside the same step of the plan.
Then follow the corrections: what the price plan leaves in the sum although only a waiting place needs it, whole pieces and whole bars, and money that it counts twice.

READY, RES and CELL are the shares for freight, spares and reserve. They stand in verify/src/models/first_line.rs."""

import collections as C
import datetime as dt
import functools
import math
import re

import buying
import first_cabinet
import first_make
import first_own
import first_wire
import joinparts
import lightframe
import ownmotors
import slidein
import stagemetal
import supply
import vacuum
from first_places import CELLS, H, STATIONS, cost_lines, f, owner, rail_of, rust, say, split, table, there

RESERVE = rust('RESERVE')
EXTRA = (rust('FREIGHT') + rust('SPARES')) / 100
READY, RES, CELL = RESERVE * (1 + EXTRA), RESERVE, RESERVE * (1 + 0.75 * EXTRA)
BOUGHT = ('Bought parts of the machines', 'Motors, control and wiring')
PARTS = BOUGHT + ('Material and fasteners', 'Contract-made parts')
EARLY = 'Early delivery'
TRIAL = 'trials'  # group of the pieces that only a trial needs
BENCH = 'Stations/Bench/parts.csv'  # the few grams of the solder bench are on its own list
OUTSIDE = {'fill': 'first fill of materials, not in the price plan', 'workshop-buy': 'workshop, not in the price plan'}
MODULE = {
    'DIO8': '26244',
    'AI8': '25821',
    'AO8': '26211',
    'RL8': 'Modbus RTU Relay (D)',
    'RL16': 'Modbus RTU Relay 16CH',
    'BUS': 'RS485 terminal block',
    'FEED2': 'feed terminal pair, 24 V lamp',
    'LC3': '4-channel load cell transmitter, RS485',
    'ENC2': '2-channel pulse counter, RS485',
    'NET8': 'unmanaged 8 port switch, 24 V',
    'TC1': 'temperature controller 48x48, 24 V, RS485',
    'TC1 230 V': 'temperature controller 48x48, RS485',
    'PSU5': 'DDR-15G-5',
}
HOLDERS, SMALLS = 'sensor holders', 'housings, sliders'
nums = lambda s: [float(v) for v in re.findall(r'\d+(?:\.\d+)?', s)]
glob = lambda p: [str(q.relative_to(H)).replace('\\', '/') for q in sorted(H.glob(p))]


def find(group, name, what=''):
    """Number of a price line. A name that stands there twice is told apart by its text."""
    return next((i for i, l in enumerate(cost_lines()) if l['group'] == group and l['name'] == name and l['what'].startswith(what)), None)  # fmt: skip


def metal(grade, size):
    """Line and share of waste of a machine part, by the rule of cost.py."""
    s = sorted((list(size) + [0, 0, 0])[:3])
    if not grade.startswith('EN AW'):
        return grade, 1.25
    if s[1] > 40 and (s[0] <= 25 or s[0] <= 35 and s[1] > 250):
        return 'aluminium cut to size', 1.08
    return 'aluminium bar', 1.25


def hood():
    """Share of the extraction that hangs on one hood: its gate and its part of the hose, as in first_line.rs. The numbers stand in the note of the price."""
    r = next(r for r in table('inputs/prices.csv') if r['match'] == 'Extraction')
    t = ' '.join(r.values())
    hose, metre = re.search(r'([\d.]+) m of hose at ([\d.]+)', t).groups()
    gates, gate = re.search(r'([\d.]+) gates at ([\d.]+)', t).groups()
    return (f(gate) + f(hose) / f(gates) * f(metre)) / f(r['price'])


def uses():
    """How much of every price line each place needs: two lists of {place: quantity}. The first holds what the price plan knows (first_line.rs),
    the second what stands in the lists of the parts besides that: lenses, belts, small screws, holders, bands."""
    L = cost_lines()
    U, V = [C.Counter() for _ in L], [C.Counter() for _ in L]
    known = {}
    for i, l in enumerate(L):
        if l['group'] != 'material' or 'net weight' in l['what'] or l['what'].startswith('screws'):
            known.setdefault((l['group'], l['name']), i)

    def take(group, name, place, n, book=U):
        i = known.get((group, name))
        if i is None or not n:
            return
        for who, k in split(place):
            book[i][who] += n * k

    for p in ('choice', 'mechanics'):
        for r in table(f'Parts/{p}.csv'):
            pn = r['part_number']
            if pn and not pn.startswith('CALB-') and not (r['machine'] == 'N05' and r.get('role') == 'rack'):
                take('order', pn, r['machine'], f(r['quantity']))
    maker = {f"{o['maker']} {o['part_number']}": o['part_number'] for o in table('Parts/order.csv')}
    for r in table('Parts/choice.csv'):  # lens of a camera, sleeve of a probe
        for a in r['also'].split(' + ') if r['also'] else []:
            take('order', maker[a], r['machine'], 1, V)
    worm = {m for m, n in U[known['order', 'RM-ASMO-05Y']].items() if n}
    for r in table('Parts/mechanics.csv'):
        if r['part_number'] == '24 V worm gearmotor' and r['machine'] not in worm:
            take(
                'order', 'RM-ASMO-05Y', r['machine'], f(r['quantity']), V
            )  # the same motor under another name, see fit.py
    for i, l in enumerate(L):
        if l['what'].startswith('cut here: '):  # racks: shares of the bars. Whole bars are counted further down
            c = [(float(a), b) for a, b in re.findall(r'(\d+) ([A-Za-z0-9-]+)/', l['what'])]
            for a, b in c:
                U[i][b] += f(l['quantity']) * a / sum(x for x, _ in c)
        elif l['what'].startswith('open belt for '):
            for a in l['what'][14:].split(', '):
                V[i][a.split('/')[0]] += 1
    for r in table('Stages/ball_screws.csv'):
        i = line_of_screw(r)
        for o in r['used_for'].split('; '):
            U[i][o.split('/')[0]] += f(r['pieces']) / len(r['used_for'].split('; '))
    drives = C.defaultdict(set)
    for r in table('Electrical/drives.csv'):
        m, b = r['machine'], r['brake'] == 'yes'
        take('control', '57 mm 2 Nm with brake' if b and r['kit'] == '57 mm 2 Nm' else r['kit'], m, 1)
        servo = r['motor'].startswith('A6')
        take('control', f"{'A6' if servo else 'CS'}-{f(r['cable_m']):g}M{'B' if b else ''}", m, 1)
        if '.' in r['drive']:
            drives[r['drive'].rsplit('.', 1)[0]].add(owner(m))
    for w in drives.values():
        take('control', 'CL57E-4A', ' '.join(sorted(w)), 1)
    for r in table('Electrical/home_switches.csv'):  # with a lever, with a pin, or a sensor for an axis that turns fast
        take('control', r['switch'], r['axis'].split('/')[0], 1)
    for r in table('Electrical/vacuum.csv'):
        q = re.match(r'(\d+) x', r['pump'])
        take('control', '24 V vacuum pump 3-6 L/min', r['machine'], int(q[1]) if q else 1)
        for n in ('VT307V-5G1-01', 'AKH06-00', 'PSE541-M5', 'vacuum tank 0.3 L'):
            take('control', n, r['machine'], 1)
    for p in glob('Machines/*/terminals*.csv'):
        w = owner(rail_of(p))
        for _, t in {(r['slot'], r['terminal']) for r in table(p)}:
            t = supply.module(rail_of(p), t)
            take('control', MODULE.get(t) or MODULE.get(t.split(' ')[0], t), w, 1 / len(split(w)) if w != 'N02' else 0)
            if w == 'N02':  # these three rails serve the 24 stations
                U[known['control', MODULE.get(t.split(' ')[0], t)]]['N02'] += 1
        U[known['central', 'Rails, ducts, terminals, labels']][w] += 1
    for p in glob('Machines/*/cores*.csv'):
        for v, n in (('12V', 'DDR-60G-12'), ('5V', 'DDR-15G-5')):
            if any(r['rail_terminal'].rstrip('+') == v for r in table(p)):
                U[known['control', n]][owner(rail_of(p))] += 1
    cable = [(i, l['name']) for i, l in enumerate(L) if l['group'] == 'control' and re.search(r'cable \d+ x', l['name'])]  # fmt: skip
    for p in glob('Machines/*/wires*.csv'):
        for r in table(p):
            i = next((i for i, n in cable if n.startswith(f"{r['cable']} {r['cores']} x")), None)
            if i is not None and f(r['length_m']) > 0:
                U[i][owner(rail_of(p))] += f(r['length_m']) * 1.1
    for r in table('Parts/choice.csv'):
        if r['part_number'] == 'IMX335-USB':
            take('control', 'USB cable 3 m, thin', r['machine'], f(r['quantity']))
    grade = {}
    for p in glob('Machines/*/parts.csv'):
        m = p.split('/')[1]
        for r in table(p):
            grade[m, r['no']] = r['grade']
            if r['make'] not in ('BUY', 'UNIT'):
                n, k = metal(r['grade'], nums(r['size']))
                take('material', n, m, f(r['kg']) * k)
    for r in table('Parts/weld_pieces.csv'):
        a, b, g = nums(r['blank']), nums(r['finished']), grade[r['machine'], r['part']]
        n, k = metal(g, a)
        take('material', n, r['machine'], (math.prod(a) - math.prod(b)) * (2.7e-6 if g.startswith('EN AW') else 7.85e-6) * k)  # fmt: skip
    for r in table(stagemetal.TABLE):
        U[find('material', r['line'], stagemetal.WHAT)][r['place']] += f(r['kg']) * stagemetal.SAWN
    for p in glob('Machines/*/screws.csv'):
        for r in filter(buying.real, table(p)):
            take('material', f"{buying.STYLE[r['style']]} M{r['M']}x{r['L']}", p.split('/')[1], 1)
    for r in table('Stages/fixings.csv'):
        take('material', f"ISO 4762 M{r['M']}x{r['length']}", r['machine'], 1)
    for m, name, n in joinparts.screws():
        take('material', name, m, n)
    feeds = table('Electrical/feeds.csv')
    for r in table('Electrical/rails.csv'):
        w, n, way = owner(r['rail']), len(r['serves'].split()), f(r['supply_m'])
        put = lambda name, q: U[known['control', name]].update({w: q})
        put('earth wire 6 mm2', (way + 1.5 * n) * 1.1)
        put('ring lug M6 6 mm2', 4 * n)
        put('bus cable 2 x 2 x 0.25 mm2', way * 0.35 * 1.1)
        if sum(x['goes_to'] == 'rail ' + r['rail'] and f(x['cable_mm2']) <= 0.75 and f(x['volts']) == 24 for x in feeds) == 2:  # fmt: skip
            put('power cable 4 x 0.75 mm2', way * 1.1)
    for r in table('Parts/anodise.csv'):
        i, w = known['contract', 'Clear anodising'], f(r['m2']) * 1.07
        for who, k in split(r['machine']):
            U[i][who] += w * k / sum(n for _, n in split(r['machine']))
    for r in table('Electrical/process_watch.csv'):
        if r['by'] == 'duct':
            take('control', 'pressure switch 20-200 Pa', r['machine'], 1)
            U[known['central', 'Extraction']][r['machine']] += hood()
    for m in BARE.values():
        if m:
            take('contract', 'Circuit boards', m, 1)
    money = lambda s: sum(f(r['quantity']) * f(r['each_AUD']) for r in table(f'Stations/{s}/purchased.csv'))
    b, w = money('Bench'), money('Winding')
    U[known['contract', 'Bench and Winding stations, bought parts']]['Winding'] += w / (b + w)
    more(V)
    return U, V


# the bare circuit boards of design/Boards and the one machine that has each, none: several machines
BARE = {
    'A-Lead-comb-receiver': 'A-Lead-comb',
    'AS5600-14': 'C-Dry-pattern-bench',
    'C-Forge-golden-bridge': 'C-Forge-verification',
    'C-Offline-spring-connector': 'C-Offline-controls',
    'C-Passive-reference-bank': 'C-Passive-scanner',
    'C-Receiver-contact-0': 'C-Receiver-adapter',
    'C-Receiver-contact-1': 'C-Receiver-adapter',
    'C-Receiver-interposer': 'C-Receiver-adapter',
    'LED-bar-28': '',
    'LED-bar-45': 'E-Conversion',
    'S-Utility-reader': 'S-Utility-witness',
}


def more(V):
    """Small parts and stock of the made mechanisms, holders and bands. cost.py only knows their sums."""
    at = lambda name, what='', group='slides': V[find(group, name, what)]
    for m, part, n in small_parts():
        if find('slides', part) is not None:
            at(part)[m] += n
    for m in sorted({r['machine'] for p in ('Slides/slides', 'Slides/own', 'Units/units', 'Units/feeds') for r in table(p + '.csv')}):  # fmt: skip
        keep = slidein.rd
        slidein.rd = lambda p: [r for r in keep(p) if r.get('machine') == m]
        try:
            for k, v in slidein.parts()[1].items():
                if k == 'bush':
                    at('bush')[m] += v
                else:
                    at(k, SMALLS, 'material')[m] += v if 'printed' in k else v / 1000
        finally:
            slidein.rd = keep
    at('strain gauge')['N01'] += 8
    at('spring plunger M6')['A-Lead-comb'] += 2
    import json

    for r in json.loads((H / 'Stages/bands.json').read_text()):
        at('band clamp 12 mm')[r['machine']] += 1
    for r in table('Stages/glued.csv'):
        at('toughened epoxy')[r['machine']] += 1 / 10
    first = {l['name']: i for i, l in reversed(list(enumerate(cost_lines()))) if l['group'] == 'material' and 'net weight' in l['what']}  # fmt: skip
    for who, p in (('Bench', 'Stations/Bench'), ('Winding', 'Stations/Winding'), ('frame', 'Frame')):
        light = {r['no'] for r in table('Frame/light.csv')}
        for r in table(p + '/parts.csv'):
            if who == 'frame':
                if r['make'] in ('BUY', 'UNIT') or r['no'] in light:
                    continue
                n, w = metal(r['grade'], nums(r['size']))
                V[first[n]][who] += f(r['kg']) * w
            else:  # the rule of cost.py: a plate for all aluminium, and S275 for every steel with a grade
                m = r['material']
                n = 'aluminium cut to size' if m.startswith(('EN AW', 'alu')) else 'S275JR' if m[:1] == 'S' and 'x' not in m else m  # fmt: skip
                V[first[n]][who] += f(r['kg_each']) * (f(r['quantity']) or 1) * (1.08 if 'cut to' in n else 1.25)
    for r in table('Holders/holders.csv'):
        cm = f(r['volume_cm3']) * f(r['quantity'])
        if 'printed' in r['material']:
            at('printed holders', HOLDERS, 'material')[r['machine']] += cm * 1.27
        elif r['material'].startswith('alum'):
            at('aluminium bar', HOLDERS, 'material')[r['machine']] += 2 * cm * 0.0027


def small_parts():
    """[(machine, part, pieces)] of all bought small parts of the made mechanisms."""
    import json

    out = [(r['machine'], r['part'], int(r['quantity'])) for r in table('Slides/small_by_machine.csv')]
    for p in ('units', 'feeds'):
        out += [(r['machine'], k, n) for r in json.loads((H / f'Units/{p}.json').read_text()) for k, n in r['small'].items()]  # fmt: skip
    return out + joinparts.pins()


def line_of_screw(r):
    """The price line of a ball screw of Stages/ball_screws.csv."""
    L = cost_lines()
    return next(i for i, l in enumerate(L) if 'ball_screws' in l['what'] and re.search(rf"\b{r['no']}\b", l['what']))


# steps that the price plan does not have, in the order of the table
CORRECT = C.OrderedDict(
    share='bought motors, units and screws taken away with the freight share of a cell',
    twice='terminals of the rails that wait taken away twice',
    finer='small parts, belts, holders and bands that only a waiting place needs',
    whole='whole bars, whole pieces',
    cabinets='control parts counted again for the circuits of the first line',
    rounding='every line in cents: the price list has whole dollars',
    wired='wire, ferrules, terminals and RS485 cable of the cabinets, counted wire by wire',
    added='what no list of the study has: plugs and whole reels for the motor cables',
    ours='the parts of our own motors as they are ordered, in whole packs. Those for the motors and fans of the cells come with them',
)


class Book:
    """The order: lines with a quantity and a price, and every change that made them."""

    def __init__(s, P):
        s.P = P
        s.rows, s.changes = C.OrderedDict(), []
        s.new = 0

    def put(s, step, key, pieces, usd, factor, why):
        """pieces more or less of a line, and what that changes in US$ before freight, spares and reserve."""
        r = s.rows[key]
        if abs(pieces) < 1e-9 and abs(usd) < 1e-9:
            return
        r['quantity'] += pieces
        r['line_USD'] += usd
        r['all_USD'] += usd * factor
        s.changes.append(dict(step=step, group=r['group'], item=r['item'], pieces=pieces, USD=usd, with_all_USD=usd * factor, why=why))  # fmt: skip

    def add(s, step, pieces, each, factor, who='', why='', **k):
        """A line that the list of the study does not have."""
        key = ('new', s.new)
        s.new += 1
        s.rows[key] = dict(dict.fromkeys(('what', 'unit', 'how', 'maker', 'part_number', 'specification', 'file', 'source', 'seen', 'second_source', 'note', 'price_is', 'trial', 'first_pieces'), '')) | dict(  # fmt: skip
            quantity=0.0, line_USD=0.0, all_USD=0.0, each_USD=each, who=who, unit='pieces', counted='yes'
        ) | k
        s.put(step, key, pieces, pieces * each, factor, why)
        return key

    def total(s, step=None):
        return sum(c['with_all_USD'] for c in s.changes if step is None or c['step'] == step)

    def planned(s):
        return sum(c['with_all_USD'] for c in s.changes if c['step'] not in CORRECT)


def factor(l):
    return READY if l['part'] in BOUGHT else RES


def study(B):
    """The list of the study: every line that the price counts, and beside them the first fill and the workshop."""
    L = cost_lines()
    for i, l in enumerate(L):
        n = l['name'].startswith(EARLY)
        if l['part'] not in PARTS and not n and l['group'] not in OUTSIDE:
            continue
        B.rows['line', i] = dict(group=l['group'], item=l['name'], quantity=0.0, line_USD=0.0, all_USD=0.0, each_USD=f(l['each_USD']), what=l['what'], unit=l['unit'] or 'pieces', who='', counted=OUTSIDE.get(l['group'], 'yes'))  # fmt: skip
        if l['group'] in OUTSIDE:
            B.rows['line', i] |= dict(quantity=f(l['quantity']), line_USD=f(l['mid_USD']))
        else:
            B.put('all', ('line', i), f(l['quantity']), f(l['mid_USD']), factor(l) if not n else RES, 'design/Parts/to_order.csv')  # fmt: skip


def gone(U, i, waits):
    """What the waiting places need of a line. Never more than the line has."""
    return min(sum(n for w, n in U[i].items() if waits(w)), f(cost_lines()[i]['quantity']))


def leave_out(B, U):
    """Places that wait, and then the options."""
    P = B.P
    first = {p for p in P.wait if P.state[p] == 'waits'}
    was = {}
    for step, wait in (('waits', first), ('options', P.wait)):
        for i, l in enumerate(cost_lines()):
            if ('line', i) not in B.rows or l['group'] in OUTSIDE:
                continue
            n = gone(U, i, lambda w: all(x in wait for x in w.split()))
            d = n - was.get(i, 0.0)
            who = ', '.join(sorted(w for w in U[i] if all(x in wait for x in w.split()) and not (step == 'options' and all(x in first for x in w.split()))))  # fmt: skip
            B.put(step, ('line', i), -d, -d * f(l['each_USD']), factor(l), f'only for {who}')
            was[i] = n


def left(B, i):
    return B.rows['line', i]['quantity']


WITH = 'for the motors and fans of the cells, and whole packs'


def elsewhere(B, step, usd, what):
    """The plan counts our own motor or fan at its cell, and the order has its parts with those of all own motors: money, no piece."""
    B.put(step, B.metal, 0, usd, CELL, f'the plan counts {what} here')
    B.put('ours', B.metal, 0, -usd, CELL, f'{what}: its parts come with those of all other own motors')


def motors(B):
    """Motors that the motor cell makes are not bought. In their place stand steel, wire, magnets and bearings, and the cell itself."""
    P, M = B.P, 'Motors/'
    usd = {r['item']: f(r['usd_per_kg']) for r in table(M + 'inputs/material.csv') if r['usd_per_kg']}
    own = {r['motor']: r for r in table(M + 'data/motors.csv')}
    step = {r['motor']: r for r in table(M + 'inputs/step_motors.csv')}
    round_ = {r['motor']: r for r in table(M + 'inputs/magnet_motors.csv')}
    pc = {r['name']: f(r['value']) for r in table(M + 'inputs/process.csv')}
    L = cost_lines()
    need, cellneed = C.OrderedDict(), C.Counter()
    skip = ('mill cell', 'lathe cell', 'gauge cell', 'axis cell', 'tray lift', 'motor cell', 'shop')
    # N07/Z7 and N08/Z4 move by 37 and 36 mm. Our own actuators reach 30, so the bought ones with 50 stay
    act = [i for i, l in enumerate(L) if l['name'].startswith('Actuonix L12') and 'L12-50-50' not in l['name']]
    # the stronger A15L stands at the places that its row names, all other actuators are an A15
    R_ = table(M + 'inputs/replaces.csv')
    strong = {w.strip(',.()') for r in R_ if r['made'] == 'A15L' for w in r['note'].split() if '/' in w}
    strong = sum(r['axis'] in strong and P.waits(r['machine']) for r in table('data/motor_space.csv'))
    for r in R_:
        kind, mk, pl = r['kind'], r['made'], r['price_line']
        if kind in skip:
            if kind in ('mill cell', 'lathe cell', 'gauge cell') and r['first_line'] != 'buy':
                cellneed[mk] += f(r['pieces'])
            continue
        n = f(r['pieces'])
        if kind == 'L12':
            n -= strong if mk == 'A15L' else sum(f(L[i]['quantity']) - left(B, i) for i in act) - strong
        elif kind.startswith('station'):
            n = 0 if P.waits('Winding') else n
        elif pl:
            n -= sum(f(l['quantity']) - left(B, i) for i, l in enumerate(L) if l['name'] == pl)
        if r['first_line'] == 'buy' or n <= 0:
            continue
        need[mk, kind, pl] = need.get((mk, kind, pl), 0) + n  # two places may take the same motor for the same reason
        if kind == 'L12':  # they stand in five lines with one price
            for i in act:
                q = min(n, left(B, i))
                B.put('motors', ('line', i), -q, -q * f(L[i]['each_USD']), CELL, f'the motor cell makes {mk}')
                n -= q
        elif pl:
            i = next(i for i, l in enumerate(L) if l['name'] == pl)
            q = min(n, left(B, i))
            B.put('motors', ('line', i), -q, -q * f(L[i]['each_USD']), CELL, f'the motor cell makes {mk}')
    # the control board was for the two actuators with a bare potentiometer. The A15 has its board inside
    for i, l in enumerate(L):
        if l['name'] == 'LAC' and left(B, i):
            q = left(B, i)
            B.put('ours', ('line', i), -q, -q * f(l['each_USD']), CELL, 'the A15 has its own board inside')
    # material
    good = 1 + pc['scrap']

    def of(mk):
        """kg of strip and of wire for one motor. The strip as the motor cell feeds it, Motors/src/program.py: 2 mm stay between two sheets, and the rotor of a step motor needs fewer than the stator."""
        nm = mk.replace('A15', 'M15')
        c = nm if nm in step or nm in round_ else next(k for k in [*step, *round_] if len(nm) == len(k) + 1 and nm.startswith(k))  # fmt: skip
        if c in step:
            q = step[c]
            half, stack, core = f(q['half']), f(q['units']) * (2 * f(q['cap']) + f(q['apart'])), f(q['rotor'])
            cups, cup = 2 * f(q['units']), f(q['cap'])
        else:
            q = round_[c]
            half, stack, core = f(q['half']), f(q['stack']), f(q['flat'])
            cups, cup = 1, 0.0
        t = pc['sheet']
        n = round(stack * 0.96 / t)
        inner = n if cups < 2 else min(n, cups * (math.floor(cup / (t / 0.96) - 0.5) + 1))
        long_ = inner * 2 * (half + core + 2) + (n - inner) * (2 * half + 2)
        return 62 * long_ * t * 7.65e-6, f(own[c]['copper_g']) * 1.15 / 1000 if c in own else 0.0

    count = C.Counter()
    for (mk, kind, pl), n in need.items():
        count[mk] += n
    every = (
        count + cellneed
    )  # the motor cell makes those of the other cells too, so their parts come with the same lines
    S = {k: sum(n * good * of(mk)[j] for mk, n in every.items()) for j, k in enumerate(('strip', 'wire'))}
    line_ = {k: sum(n * good * of(mk)[j] for mk, n in count.items()) for j, k in enumerate(('strip', 'wire'))}
    who = ', '.join(f'{say(n)} x {mk}' for mk, n in every.items())
    text = dict(strip=('steel strip with bonding varnish, 0.35 mm', '62 mm wide, slit without burr, on a coil of 300 mm outside and 150 mm inside: 24 kg at most'), wire=('enamelled copper wire', '0.17 to 0.8 mm, amounts by size in design/Motors/inputs'))  # fmt: skip
    src = {r['item']: r['source'] for r in table(M + 'inputs/material.csv')}
    for k, kg in S.items():
        B.metal = B.add('motors', kg, usd[k], CELL, who=f'motor cell: {who}, with {pc["scrap"]:.0%} waste', group='own motors', item=text[k][0], unit='kg', what=text[k][1], how='list', file='Motors/inputs/material.csv Motors/inputs/step_motors.csv Motors/inputs/magnet_motors.csv', source=link(src[k]), specification=src[k], price_is='similar', note='for the motors of the line and of the other cells')  # fmt: skip
        d = (kg - line_[k]) * usd[k]
        B.put('motors', B.metal, 0, -d, CELL, WITH)
        B.put('ours', B.metal, 0, d, CELL, WITH)
    vents = C.Counter()  # exhaust filters of the cabinets: made like the fan below them, but without a motor
    for r in table(M + 'inputs/cabinet_air.csv'):
        if r['filter']:
            vents[r['filter']] += int(f(r['filters']))
            if r['area'] == 'Cabinets':
                i = next(i for i, l in enumerate(L) if l['name'] == 'exhaust filter 120 mm')
                q = min(f(r['filters']), left(B, i))
                B.put(
                    'ours',
                    ('line', i),
                    -q,
                    -q * f(L[i]['each_USD']),
                    CELL,
                    f"we print the exhaust filter {r['filter']} for the cabinet {r['cabinet']}",
                )
    # the plan counts each motor of the line with the price of its parts in motor_parts.csv. What the order has over that stands in a step of its own
    PARTS_OF = {r['made']: sum(f(r[k]) for k in ('bearings', 'magnets', 'shaft', 'caps', 'electronics', 'brake', 'other')) for r in table(M + 'inputs/motor_parts.csv')}  # fmt: skip
    O_ = ownmotors.order(every + vents, good)  # every part with its number or its sheet
    share = 1 - sum(n * good * PARTS_OF[mk] for mk, n in count.items()) / sum(n * u for n, u, _ in O_)
    for n, usd_, k in O_:
        key = B.add('motors', n, usd_, CELL, **(k | dict(who=f"motor cell: {k['who']}", group='own motors')))
        B.put('motors', key, 0, -share * n * usd_, CELL, WITH)
        B.put('ours', key, 0, share * n * usd_, CELL, WITH)
    # the cell itself
    st = {r['motor']: r for r in table(M + 'inputs/starters.csv')}
    parts = C.OrderedDict()
    drives = 0.0
    pr = {r['item']: r for r in table(M + 'inputs/prices.csv')}
    for r in table(M + 'data/parts.csv'):
        if r['material'] in st:
            parts.setdefault(('start', r['material']), []).append(r)
            drives += f(st[r['material']]['drive'])
        elif r['make'] == 'buy':
            parts.setdefault(('buy', r['material'], r['usd']), []).append(r)
    for k, R in parts.items():
        if k[0] == 'start':
            q = st[k[1]]
            i = next((i for i, l in enumerate(L) if l['name'] == q['price_line']), None)
            each = f(q['usd']) if i is None else f(L[i]['each_USD'])
            src_ = to_order(i) if i is not None else {}
            B.add('motors', len(R), each, CELL, who='motor cell, its first motors', group='cell Motors', item=q['price_line'] or f'small brushless motor with drive, takes the place of {k[1]}', what=f'the cell starts with this bought motor and makes its own {k[1]} later. {q["why"]}'.strip(), **({c: src_[c] for c in ('how', 'maker', 'part_number', 'specification', 'source', 'seen', 'second_source')} if src_ else dict(how='shop', specification=q['why'], source=link(q['why']), seen='page')), price_is='exact')  # fmt: skip
        else:
            cell_line(B, 'motors', 'Motors', k[1], len(R), f(k[2]), R, pr)
    stock(B, 'motors', 'Motors')
    for r in table(M + 'inputs/material.csv'):
        if r['how'] == 'cell':
            B.add('motors', 1, f(r['usd']), CELL, who='motor cell', group='cell Motors', item=r['item'], unit='set', how='shop', specification=r['source'], source=link(r['source']), price_is='similar')  # fmt: skip
    drive(B, 'motors', 'Motors', math.ceil(drives / 4), f'{say(drives)} step motors')
    B.motors, B.cell_motors, B.vents = count, cellneed, vents


def link(t):
    m = re.findall(r'https?://[^\s,;]+', t or '')
    return m[0].rstrip('.') if m else ''


def drive(B, step, cell, n, why):
    if n:
        i = find('control', 'CL57E-4A')
        o = to_order(i)
        B.add(step, n, f(cost_lines()[i]['each_USD']), CELL, who=f'{cell} cell, for {why}', group=f'cell {cell}', item='CL57E-4A', what='step motor drive with four axes, in the cabinet of the cell', price_is='similar', **{c: o[c] for c in ('how', 'maker', 'part_number', 'specification', 'source', 'seen')})  # fmt: skip


def cell_line(B, step, cell, item, n, usd, R, pr):
    """Bought parts of a cell that are the same: one line."""
    if re.fullmatch(r'((grille|outlet) of the )?(M36[CD]|V120)', item):
        return elsewhere(
            B, step, n * usd, f'{n} x {item}'
        )  # motors() orders the parts, from Motors/inputs/cabinet_air.csv
    q = pr.get(item) or next((r for r in pr.values() if f(r['usd']) == usd and usd), {})
    name = q.get('item', item) or item
    own = q.get('how') == 'made' and item in ('M42', 'M42B', 'M42P', 'M57', 'M57B', 'M20', 'M36', 'M36P', 'M36A', 'M36F', 'M60S', 'M60F', 'A15')  # fmt: skip
    if own and any(r['made'] == item and r['kind'] == f'{cell.lower()} cell' and r['first_line'] != 'buy' for r in table('Motors/inputs/replaces.csv')):  # fmt: skip
        return elsewhere(B, step, n * usd, f'{n} x {item}')  # motors() orders its parts, one line for each
    who = ', '.join(dict.fromkeys(re.sub(r' \d+$', '', r['name']) for r in R))
    text = q.get('source', '')
    B.add(step, n, usd, CELL, who=f'{cell} cell: {who}'[:400], group=f'cell {cell}', item=f'material for our own motor {item}' if own else name, what=R[0]['note'] if len(R) == 1 else '', how='made here' if own else 'shop', specification=text or f"part {R[0]['no']} of design/{cell}/data/parts.csv, {R[0]['size']} mm", file='Motors/inputs/motor_parts.csv' if own else '', source=link(text), price_is=q.get('how', 'guess'), note='made by the motor cell, so that cell comes first' if own else '')  # fmt: skip


SELLER = (
    ('filament dealer', 'PETG|ASA'),
    ('plastics dealer', 'POM|PTFE|GPO|polyurethane|polycarbonate'),
    ('timber dealer', 'plywood'),
)


def dealer(material):
    """The kind of dealer that has this material."""
    return next((who for who, words in SELLER if re.match(words, material)), 'metal merchant')


def casting(B, step, cell, kg, p, file):
    """Nobody sells mineral casting: it is mixed here from resin and sand, at the share and the prices that inputs/cell_metal.csv names."""
    share = next(f(r['value']) for r in table('Mill/bed/inputs.csv') if r['name'] == 'resin_share')
    eur = {'resin': f(re.search(r'resin at EUR ([\d.]+) per kg', p['source'])[1]), 'sand': f(re.search(r'EUR ([\d.]+) with tax for 25 kg', p['source'])[1]) / 25}  # fmt: skip
    k = f(p['usd_per_kg']) / (share * eur['resin'] + (1 - share) * eur['sand'])
    for name, part, who, text in (
        ('epoxy resin with its hardener, for mineral casting', share, 'resin dealer', 'floor resin without solvent, two parts, at least 30 minutes to work with a mix of 25 kg. Send its sheet with the quote'),
        ('dry quartz sand 0.7 to 1.2 mm, for mineral casting', 1 - share, 'building material dealer', 'washed and dried in a kiln, in bags of 25 kg'),
    ):  # fmt: skip
        B.add(step, kg * part, k * eur['resin' if part == share else 'sand'], CELL, who=f'{cell} cell', group=f'cell {cell}', item=name, unit='kg', what=f'{part:.0%} of the mix by mass', how='list', maker=who, part_number=name.split(',')[0], specification=text, file=file, note=p['source'], price_is=p['price_is'])  # fmt: skip


def stock(B, step, cell):
    """Metal and plastic of a cell as its cut list buys them, and the parts that leave the workshop: they have a line each."""
    P, kg, done = table('inputs/cell_metal.csv'), C.Counter(), C.Counter()
    file = f'{cell}/build/cut_list.csv'
    for r in table(file):
        kg[r['material']] += f(r['buy_kg'])
        done[r['material']] += f(r['finished_kg'])
    for m, n in kg.items():
        p = next(p for p in P if m.startswith(p['material']))
        if m == 'mineral casting':
            casting(B, step, cell, n, p, file + (' Mill/bed/README.md' if cell == 'Mill' else ''))
            continue
        B.add(step, n, f(p['usd_per_kg']), CELL, who=f'{cell} cell: {say(done[m])} kg of finished parts', group=f'cell {cell}', item=f'{m}, stock', maker='' if dealer(m) == 'metal merchant' else dealer(m), unit='kg', what='blanks and flat pieces as the cut list names them', how='list', part_number=m, specification=p['source'], file=file, source=link(p['source']), price_is=p['price_is'])  # fmt: skip
    for r in table('inputs/cell_outside.csv'):
        if r['cell'] == cell:
            maker = 'any sheet metal shop' if 'folding' in r['work'] else 'any shop that grinds shafts'
            B.add(step, 1, f(r['hours']) * f(r['usd_per_hour']), CELL, who=f"{cell} cell: {r['part']}", group=f'cell {cell}', item=f"{r['part']}: {r['work']}", unit='piece', what='work of a shop, its metal stands in another line', how='list', maker=maker, specification=r['source'], file=f'{cell}/build/drawings.pdf', source=link(r['source']), price_is=r['price_is'])  # fmt: skip


def cell(B, name, cut):
    """Mill, lathe and gauge cell from their parts lists."""
    step = name.lower()
    pr = {r['item']: r for r in table(f'{name}/inputs/prices.csv')}
    M = table(f'{name}/inputs/more.csv')
    G, steps = C.OrderedDict(), 0
    for r in table(f'{name}/data/parts.csv'):
        if r['make'] == 'buy':
            G.setdefault((r['material'], r['usd']), []).append(r)
            steps += r['material'][:3] in ('M42', 'M57')
    for (m, usd), R in G.items():
        cell_line(B, step, name, m, len(R), f(usd), R, pr)
    stock(B, step, name)
    for r in M:
        if r['how'] == 'cell':
            B.add(step, f(r['pieces']), f(r['usd']), CELL, who=f'{name} cell', group=f'cell {name}', item=r['item'], how='shop', specification=r['source'], source=link(r['source']), price_is='similar')  # fmt: skip
    if cut:
        T = {r['id']: r for r in table(f'{name}/inputs/cutters.csv')}
        for r in table(f'{name}/data/cutters_used.csv'):  # as many of each as the work of one line wears out or needs
            t = T[r['cutter']]
            said = f"{t['kind']}, {t['dia']} mm, shank {t['shank']} mm, reach {t['reach']} mm, {t['flutes']} flutes, {t['out']} mm out of the holder. {t['what']}"
            B.add(step, f(r['pieces']), f(t['usd']), CELL, who=f'{name} cell', group=f'cell {name}', item=f"cutter {r['cutter']}", how='shop', specification=said, file=f'{name}/inputs/cutters.csv', price_is='similar')  # fmt: skip
        drive(B, step, name, math.ceil(steps / 4), f'{steps} step motors')


def linear(B):
    """Our own linear units and ground screws, made by the lathe cell."""
    P, L = B.P, cost_lines()
    R = [r for r in table('Linear/data/bill.csv') if not P.waits(owner(r['axis'].split('/')[0]))]
    screw = {r['no']: line_of_screw(r) for r in table('Stages/ball_screws.csv')}
    small = {r['item']: r for r in table('Linear/inputs/prices.csv')}
    choice = C.defaultdict(list)
    for r in table('Parts/choice.csv') + table('Parts/mechanics.csv'):
        if r['part_number'].startswith('JKK60'):
            choice[r['machine']].append(r['part_number'])
    B.own = []
    for r in R:
        m = r['axis'].split('/')[0]
        if r['kind'] == 'unit':
            lead = r['size'].split(' x ')[1]
            pn = next(p for p in choice[m] if p.startswith(f"JKK60-{lead}-C-{r['long_mm']}-"))
            choice[m].remove(pn)
            i = find('order', pn)
        else:
            i = screw[r['screw']]
        B.put('lathe', ('line', i), -1, -f(r['bought_usd']), CELL, f"the lathe cell makes it for {r['axis']}")
        B.own.append(r)
    units = [r for r in R if r['kind'] == 'unit']
    n = len(units)
    who = lambda Q: names(C.Counter(owner(r['axis'].split('/')[0]) for r in Q))
    if n:
        part = C.Counter(r['material'] for r in table('Linear/data/parts.csv'))
        for item in ('bearing MR106', 'bearing 688', 'retaining ring 8'):
            q = small[item]
            B.add('lathe', n * part[item], f(q['usd']), CELL, who=who(units), group='own units', item=item, how='shop', specification=q['source'], part_number=item.split(' ', 1)[1] if 'bearing' in item else 'DIN 471 8 mm', price_is=q['how'], note=f'{part[item]} in each of {n} units')  # fmt: skip
    unit_metal(B, R, units, who)


def unit_metal(B, R, units, who):
    """The metal for our own units and screws, one line for each bar, with the plastic of the nuts and the small screws."""
    usd = {r['what']: f(r['usd_kg']) for r in table('Linear/inputs/material.csv')}
    own, kg = first_make.own_units(B), C.Counter()
    for r in first_make.units_cut(own):
        section = f"{r['thickness_or_diameter_mm']}" + (
            f" x {r['width_mm']}" if r['width_mm'] and r['form'] == 'flat' else ' mm'
        )
        kg[r['material'], r['form'], section] += f(r['kg'])
    text = lambda m: 'shaft' if 'Cf53' in m else 'aluminium' if m.startswith('EN AW') else 'steel'  # noqa: E731
    for (m, form, section), k in kg.items():
        B.add('lathe', round(k * 1.03, 2), usd[text(m)], CELL, who=who(R), group='own units', item=f'{m}, {form} {section}, for our own units', unit='kg', how='list', maker='metal merchant', file='./Making/units_cut.csv', specification='lengths and pieces in the list, 3 % more for the saw', price_is='similar', note='price for a kilogram in Linear/inputs/material.csv')  # fmt: skip
    grams = (
        len(units) * 5000 + (len(R) - len(units)) * 4000
    ) * 1.6e-3  # cm3 of a nut as Linear/src/choose.py counts them
    B.add('lathe', round(grams / 1000, 2), usd['plastic'], CELL, who=who(R), group='own units', item='epoxy with PTFE and graphite for the nuts', unit='kg', how='ask', specification='two-part casting epoxy, filled with PTFE and graphite powder. Trial P23 decides the mix', price_is='guess', note='no price seen, assumption')  # fmt: skip
    size = {(r['long_mm'], r['lead_mm']): int(r['way_screws']) for r in table('Linear/build/lengths.csv')}
    way = sum(size[r['long_mm'], r['size'].split(' x ')[1]] for r in units)
    count = C.Counter(
        (r['size'], r['long']) for r in table('Linear/data/screws.csv') if first_make.FLANGE not in r['parts']
    )
    flange = C.Counter(
        (r['size'], r['long']) for r in table('Linear/data/screws.csv') if first_make.FLANGE in r['parts']
    )
    flange['M3', '8'] += 4  # from the flange into the motor
    at_end = sum(r['motor'] == 'on the end' for r in own)
    drawn = next(int(r['way_screws']) for r in table('Linear/build/lengths.csv') if r['long_mm'] == '300')
    count['M3', '12'] -= drawn
    for M, long in dict.fromkeys([*count, *flange]):
        q = count[M, long] * len(units) + flange[M, long] * at_end + (way if (M, long) == ('M3', '12') else 0)
        if q:
            B.add('lathe', math.ceil(q * 1.05), 0.03, CELL, who=who(units), group='own units', item=f'screw ISO 4762 {M}x{long}, for our own units', how='standard', maker='any to this standard', part_number=f'ISO 4762 {M}x{long}, 8.8', specification='zinc plated or black', price_is='guess', note='5 % more. Linear/data/screws.csv')  # fmt: skip
    # the plan has the estimate of Linear/data/bill.csv. The bars as they are cut stand beside it, their difference in a step of its own
    here = [k for k, v in B.rows.items() if v['group'] == 'own units']
    d = sum(f(r['material_usd']) for r in R) - sum(B.rows[k]['line_USD'] for k in here)
    big = max(here, key=lambda k: B.rows[k]['line_USD'])
    B.put('lathe', big, 0, d, CELL, 'the estimate for all metal of our own units')
    B.put('whole', big, 0, -d, CELL, 'each bar of our own units weighed as it is cut')


def savings(k):
    return {r['name']: r for r in table(f'../electronics/{k}/savings.csv')}


val = lambda t, k: f(t[k]['value'])


def bench_metal(B, priced):
    """Plate and bar of the bench N22, one line for each section. The money is that of its price list, shared by weight and grade."""
    G = C.OrderedDict()
    for r in table('Modules/N22/parts.csv'):
        G.setdefault(r['material'], []).append(r)
    usd = {r['name']: f(r['USD']) for r in priced}
    for m, R in G.items():
        money = sum(usd.pop(r['name']) for r in R if r['name'] in usd)
        kg = sum(f(r['kg_each']) * f(r['quantity']) for r in R) * 1.25
        if money:
            B.add('sensors', round(kg, 3), money / round(kg, 3), RES, who='calibrating bench N22', group='bench N22', item=f'{m}, for the bench N22', unit='kg', what=f"{say(sum(f(r['quantity']) for r in R))} parts made here", how='list', maker=dealer(m), part_number=m, file='Modules/N22/parts.csv Modules/N22/drawings.pdf', specification='sizes in the parts list, 25 % more for the saw', price_is='similar')  # fmt: skip
    screws = next(r for r in priced if r['name'] == 'screws')
    usd.pop('screws')
    B.add('sensors', f(screws['quantity']), f(screws['each_USD']), RES, who='calibrating bench N22', group='bench N22', item='screws of the bench N22', how='list', maker='any to this standard', part_number='ISO 4762 and ISO 10642, 8.8', file='Modules/N22/joints.csv', specification='sizes and pieces in the list of the joints', price_is='similar')  # fmt: skip
    if usd:
        raise SystemExit(f'first_order: no part of the bench N22 is called {sorted(usd)[:3]}')


def rail_boards(B):
    """The board R1 on each rail in place of bought modules."""
    P, S = B.P, savings('R1')
    rails = table('../electronics/R1/boards.csv')
    here = [r for r in rails if P.rail(r['rail'])]
    name = {'DIO8': '26244', 'AI8': '25821', 'AO8': '26211', 'RL8': 'Modbus RTU Relay (D)', 'BUS terminal': 'RS485 terminal block', 'FEED2': 'feed terminal pair, 24 V lamp', 'vacuum sensor head': 'PSE541-M5'}  # fmt: skip
    stay = val(S, 'bought.stays_USD')
    L = cost_lines()
    for k, r in S.items():
        if not k.startswith('old.'):
            continue
        n = float(re.match(r'(\d+) x', r['what'])[1])
        if k.startswith('old.terminals'):
            i = find('central', 'Rails, ducts, terminals, labels')
            B.put('R1', ('line', i), 0, -f(r['value']), READY, 'terminals sit on the board, rail and duct stay')
            continue
        i = find('order', name.get(k[4:], k[4:])) if find('order', name.get(k[4:], k[4:])) is not None else None
        c = find('control', name.get(k[4:], k[4:]))
        i = c if c is not None else i
        away = f(L[i]['quantity']) - left(B, i)  # with the places that wait
        q = min(n - away, left(B, i))
        if k == 'old.BUS terminal' or k == 'old.FEED2':  # a few stay: together what the savings list says
            keep = 1 if k == 'old.BUS terminal' else round(stay / f(L[i]['each_USD'])) - 1
            q = min(n - keep - away, left(B, i))
        B.put('R1', ('line', i), -q, -q * f(L[i]['each_USD']), READY, 'on the board R1')
    text = {'M': 'usual board', 'MV': 'usual board with a vacuum sensor', 'N': 'board of the stations N02, 32 inputs', 'M5': 'usual board with 5 V on the pins for 12 V'}  # fmt: skip
    for v, t in text.items():
        w = [r['rail'] for r in here if r['variant'] == v]
        if w:
            B.add('R1', len(w), val(S, f'board.{v}.assembled_USD'), READY, who=names(C.Counter(owner(x) for x in w)), group='own boards', item=f'rail board R1-{v}', what=t, how='board', maker='any board maker, files here', part_number=f'R1-{v}', specification='bare board, parts and assembly in one order', file='../electronics/R1/parts.csv ../electronics/R1/made', source=S['board.bare_USD']['source'], seen='page', price_is='similar')  # fmt: skip
    B.add('R1', len(here) / len(rails), val(S, 'r1.cable_USD'), READY, who=f'{len(here)} of {len(rails)} rail boards', group='own boards', item='crimped terminals and plugs for the boards R1', unit='sets', what=S['r1.cable_USD']['what'] + ' in a full set', how='list', maker='see list', file='../electronics/R1/parts.csv', specification='numbers in the parts list', price_is='similar')  # fmt: skip
    B.add('R1', 1, val(S, 'r1.other_USD'), READY, who='all rail boards', group='own boards', item='relay for the oven fan, spacers and screws of the boards R1', unit='set', how='list', maker='see list', file='../electronics/R1/parts.csv', specification='numbers in the parts list', price_is='similar')  # fmt: skip


def cabinet_air(B):
    """How warm the cabinets power, D1 and D2 and the room are: one more board R1 with thermistors, Control/air.csv."""
    S, who = savings('R1'), 'cabinets power, D1 and D2'
    here = dict(
        group='own boards',
        maker='any board maker, files here',
        how='board',
        source='https://jlcpcb.com/news/discount-on-quality-4-layer-pcbs',
        seen='page',
        price_is='similar',
        file='../electronics/R1/parts.csv ../electronics/R1/made',
    )
    B.add('added', 1, val(S, 'board.M.assembled_USD'), READY, who=who, why='nobody noticed a fan that stands or a mat that is full', item='rail board R1-M for the thermometers of the cabinets', what='A4 in the power cabinet. Its settings: Electrical/cabinet_board.csv', part_number='R1-M', specification='bare board, parts and assembly in one order, as the boards of the rails', **here)  # fmt: skip
    B.add('added', 1, val(S, 'r1.cable_USD') / val(S, 'boards.all'), READY, who=who, group='own boards', item='crimped terminals and plugs for the board of the thermometers', what='plugs J1, J2, J7, J10 and J11 with their terminals', unit='set', how='list', maker='metal merchant', specification='numbers in the parts list', file='../electronics/R1/parts.csv', price_is='similar')  # fmt: skip
    B.add('added', 10, 0.036, READY, who=who, group='own boards', item='thermistor 10 kohm 1 %, B 3950', what='four in the cabinets and the room, one goes to the bench for the trial, the rest is spare: ten are the smallest order', how='catalogue', maker='Nanjing Shiheng', part_number='MF52A103F3950', specification='bead of 2.5 mm with two bare wires, 10 kohm at 25 °C, 1 %, B 3950 1 %', source='https://www.lcsc.com/product-detail/C13879.html', seen='search', price_is='similar')  # fmt: skip
    B.add('added', 10, 0.02, READY, who=who, group='own boards', item='resistor 10 kohm 1 %, with wires', what='one from 5 V to the signal of each thermometer, crimped together with its wire', how='by need', maker='any', specification='metal film 0.25 W, 1 %, 100 ppm/K', price_is='guess')  # fmt: skip
    i = find('control', 'signal cable 2 x 0.25 mm2')
    m = math.ceil(1.1 * sum(q for _, q in first_wire.WARM))
    B.put('added', ('line', i), m, m * f(cost_lines()[i]['each_USD']), READY, 'thermometers of the cabinets')


def step_drives(B):
    """Our own step drive D4, only where no axis of the drive can fall."""
    P, S = B.P, savings('D4')
    kind, who = first_wire.makes(P), C.defaultdict(set)
    for r in table('Electrical/drives.csv'):
        if '.' in r['drive'] and not P.waits(owner(r['machine'])):
            who[r['drive'].partition('.')[0]].add(owner(r['machine']))
    safe = sorted(u for u, k in kind.items() if k == 'D4')
    B.d4, B.falls = safe, sorted(u for u, k in kind.items() if k == 'CL57E-4A')
    i = find('control', 'CL57E-4A')
    each = val(S, 'd4.first_factory_USD') / val(S, 'boards.all')
    B.put('D4', ('line', i), -len(safe), -len(safe) * f(cost_lines()[i]['each_USD']), READY, 'our own drive D4: ' + ', '.join(safe))  # fmt: skip
    B.add('D4', len(safe) + 1, each, READY, who='drives ' + ', '.join(safe) + ' and one spare', group='own boards', item='step drive D4', what='four axes, only where no axis can fall', how='board', maker='any board maker, files here', part_number='D4', specification='bare board, parts and assembly in one order, with plugs, braking resistor and spacers', file='../electronics/D4/parts.csv ../electronics/D4/made', source=savings('R1')['board.bare_USD']['source'], seen='page', price_is='similar')  # fmt: skip


CHOICE = '../planning/first_sensors.csv'  # which places have a holder for our own sensor. The others get the bought one


def choice(kind, r):
    """ours or bought. For a place of an option nobody has chosen yet: ours only where no new holder has to be drawn."""
    said = {(s['kind'], s['place'], s['item']): s['first_line'] for s in table(CHOICE)}
    return said.get((kind, r['machine'], r['item'])) or ('ours, no choice yet' if r['fits'] == 'yes' else 'bought, no choice yet')  # fmt: skip


def sensors(B):
    """Our own gap sensors, light gates and feelers, and the bench that calibrates them."""
    P = B.P
    L = cost_lines()
    title = dict(T1='gap sensor T1', G1='light gate G1', I1='inductive feeler I1', F1='force cell F1')
    B.other = C.Counter()  # US$ that the plan does not know: it counts our own sensors at places without a choice
    for k in ('T1', 'G1', 'I1', 'F1'):
        S = savings(k)
        old, new = C.OrderedDict(), C.Counter()
        if k in ('T1', 'G1'):
            each, rows = val(S, k.lower() + '.first_factory_USD') / val(S, 'boards.factory'), [r for r in table(f'../electronics/{k}/use.csv') if r['use'] == 'yes']  # fmt: skip
        else:
            each, rows = val(S, 'board.each_USD') * val(S, 'boards.all') / val(S, 'boards.factory'), [r for r in table(f'../electronics/{k}/fit.csv') if r['fits'] != 'no']  # fmt: skip
        for r in rows:
            m, q = r['machine'], f(r['quantity'])
            if P.waits(m):
                continue
            if choice(k, r).startswith(('bought', 'none')):
                if choice(k, r) not in ('bought', 'none'):
                    price_ = next(f(l['each_USD']) for l in L if l['name'] == (r.get('old') or r['bought']) and l['part'] in PARTS)  # fmt: skip
                    B.other[m] += q * (price_ - each) * READY
                continue
            if m == 'N02':
                q *= P.stations() / STATIONS
            name = r.get('old') or r['bought']
            old[name] = old.get(name, 0) + q
            new[m] += q * (len(r['sensors'].split()) if 'sensors' in r else 1)
        for name, q in old.items():
            i = next(i for i, l in enumerate(L) if l['name'] == name and l['part'] in PARTS)
            B.put('sensors', ('line', i), -q, -q * f(L[i]['each_USD']), READY, f'our own {title[k]}')
        n = sum(new.values())
        if n:
            B.add('sensors', n, each, READY, who=names(new), group='own boards', item=title[k], what=f"the price of each carries its share of the spares: {say(val(S, 'boards.all') - val(S, 'boards.factory'))} for {say(val(S, 'boards.factory'))}", how='board', maker='any board maker, files here', part_number=k, specification='panel with parts from a board house, put together here', file=f'../electronics/{k}/parts.csv ../electronics/{k}/made', source=savings('R1')['board.bare_USD']['source'], seen='page', price_is='similar')  # fmt: skip
    more_ = {r['name']: r for r in table('Modules/N22/purchased.csv')}
    known = {l['name']: i for i, l in reversed(list(enumerate(L)))}
    kg = [r for r in table('Modules/N22/price.csv') if r['group'] == 'material']
    bench_metal(B, kg)
    for r in table('Modules/N22/price.csv'):
        if r['group'] != 'bought':
            continue
        q, p = f(r['quantity']), more_.get(r['name'], {})
        u = link(p.get('source', ''))
        o = to_order(known[r['name']]) if r['name'] in known else {}
        code = re.fullmatch(r'(?:[A-Z]\w+ )?([A-Z\d][\w-]*\d[\w-]*)\b.*', r['name'])
        x = dict(how='by need', maker='any shop')
        if p.get('source', '').startswith('electronics/'):
            x = dict(how='board', maker='any board maker, files here', part_number=r['name'][:2], file=f'../{p["source"]} ../electronics/{r["name"][:2]}/made')  # fmt: skip
        elif o:
            x = {c: o[c] for c in ('how', 'maker', 'part_number', 'source', 'seen', 'second_source')}
        elif u:
            x = dict(how='catalogue', maker=site(u), part_number=code[1] if code else r['name'], source=u, seen='page')
        B.add('sensors', q, f(r['USD']) / q, READY, who='calibrating bench N22', group='bench N22', item=r['name'], unit=p.get('unit') or 'pieces', what=p.get('what', ''), specification=f"{r['name']}. {p.get('what', '')}", price_is=r['basis'], **x)  # fmt: skip


def names(N):
    """{place: pieces} in words."""
    return ', '.join(f'{m} {say(n)}' for m, n in sorted(N.items()) if n > 1e-9)


def swaps(B):
    """planning/swaps.csv: lines that become another part, or are left out."""
    L = cost_lines()
    for r in table('../planning/swaps.csv'):
        if r['state'] != 'planned':
            continue
        step = 'swap: ' + r['step']
        n = f(r['pieces'])
        new = f(r['new_USD'])
        if r['list'] == 'line':
            i = next(i for i, l in enumerate(L) if l['name'] == r['name'])
            n = n or left(B, i)
            B.put(step, ('line', i), -n, -n * f(L[i]['each_USD']), factor(L[i]), r['new_part'])
            k, who, grp = factor(L[i]), '', L[i]['group']
            B.rows['line', i]['swapped'] = r['new_part']
        else:
            key = [x for x, v in B.rows.items() if v['group'] == f"cell {r['list']}" and v['item'] in (r['name'], f"material for our own motor {r['name']}")]  # fmt: skip
            n = n or sum(B.rows[x]['quantity'] for x in key)
            rest = n
            for x in key:
                q = min(rest, B.rows[x]['quantity'])
                B.put(step, x, -q, -q * B.rows[x]['each_USD'], CELL, r['new_part'])
                rest -= q
            k, who, grp = CELL, f"{r['list']} cell", f"cell {r['list']}"
        if new:
            name = r['new_part'].split(', ')[0]
            B.add(step, n, new, k, who=who or f"in place of {r['name']}", group=grp, item=name, what=f"in place of {r['name']}", how='shop', specification=r['new_part'], source=r['source'] if r['source'].startswith('http') else '', seen=r['seen'], price_is='similar', note=r['needs'], swap=r['name'])  # fmt: skip


def to_order(i):
    """The first row of Parts/to_order.csv for a price line."""
    return rows_of().get(i, [{}])[0]


def rows_of(cache={}):
    """{price line: rows of Parts/to_order.csv}. Both lists have one order. A kit has several rows for one price."""
    if not cache:
        L, i = cost_lines(), 0
        n = C.Counter((l['group'], l['name']) for l in L)
        fits = lambda l, r: l['group'] == r['group'] and (
            r['item'].startswith(l['name'] + ': ')
            or r['item'] == l['name']
            and (n[l['group'], l['name']] == 1 or l['what'] == r['what'])
        )
        for r in table('Parts/to_order.csv'):
            while not fits(L[i], r):
                i += 1
            cache.setdefault(i, []).append(r)
    return cache


# ---------------------------------------------------------------- corrections


def racks(P):
    """{line: bars} when only the pieces of the places that work are cut."""
    name = {}
    for i, l in enumerate(cost_lines()):
        if l['what'].startswith('cut here: '):
            name[l['name']] = i
    out = C.Counter()
    mech = [r for r in table('Parts/mechanics.csv') if not P.waits(r['machine'])]
    cuts = {}
    for pn in sorted({r['part_number'] for r in mech if r['part_number'].startswith('CALB-')}):
        for n, what, q in buying.racks(pn, mech):
            out[name[n]] += q
            cuts[name[n]] = what
    return {i: out[i] for i in name.values()}, cuts


def each_terminal(s):
    """Price of one rail terminal, from the savings of R1: '59 x 6.2237' for 15 of them."""
    n, usd = re.match(r'(\d+) x ([\d.]+)', s['what']).groups()
    return float(usd) / 15


def rule_lines(P, T):
    """{price line: quantity} by the rules of supply.py. The lines of the study come out of the same rules, that is checked."""
    L = [i for i, l in enumerate(cost_lines()) if l['group'] == 'control']
    seen, out = C.Counter(), {}
    for r in first_wire.terminals_to_buy(T, P):
        for n, what, q in buying.split(r['part_number'], r['what'], float(r['quantity'])):
            same = [i for i in L if cost_lines()[i]['name'] == n]
            if not same:
                continue
            out[same[min(seen[n], len(same) - 1)]] = (q, what)
            seen[n] += 1
    cams = sum(r['part_number'] == 'IMX335-USB' and not P.waits(r['machine']) for r in table('Parts/choice.csv'))
    boards = sum(r['goes_to'].startswith('relay board') for r in T['feeds'])
    for n, q in (('USB hub 7 ports, 12 V', math.ceil(cams / 6)), ('USB active extension 5 m', math.ceil(cams / 6)), ('16 channel relay board, 24 V', boards)):  # fmt: skip
        out[find('control', n)] = (q, '')
    blocks = len({r['block'] for r in T['terminals']})
    out[find('control', 'SZ2032')] = (blocks, f"{len(T['terminals'])} cables start here. The numbers of the study stay, so some ways are empty")  # fmt: skip
    return out


def correct(B, U, V, T):
    """What the price plan does not see. Each correction is a step of its own."""
    P, L = B.P, cost_lines()
    # 1 the plan takes the bought motors and screws away with the smaller share for freight of a cell
    for c in list(B.changes):
        if c['step'] in ('motors', 'lathe', 'ours') and c['USD'] < 0 and c['pieces'] < 0:
            key = next(k for k, v in B.rows.items() if k[0] == 'line' and v['group'] == c['group'] and v['item'] == c['item'])  # fmt: skip
            d = c['USD'] * (READY - CELL)
            B.rows[key]['all_USD'] += d
            B.changes.append(dict(step='share', group=c['group'], item=c['item'], pieces=0, USD=0, with_all_USD=d, why='the plan takes it away with the freight share of a cell, but it stood in the list with the share of a bought part'))  # fmt: skip
    # 2 terminals of rails that wait
    i = find('central', 'Rails, ducts, terminals, labels')
    S = savings('R1')['old.terminals of the rail, 15 each']
    each = f(S['value']) / float(re.match(r'(\d+) x', S['what'])[1])
    n = f(S['value']) / each - left(B, i)
    B.put('twice', ('line', i), 0, n * each, READY, f'R1 saves the terminals of {say(n)} rails that are not there: they went with their machines')  # fmt: skip
    # 3 rules of supply.py, and 4 lists that name the machine
    rule = rule_lines(P, T)
    bars, cuts = racks(P)
    lens = {i for i, v in enumerate(V) if v}
    left_out = {r['name'] for r in table('../planning/swaps.csv') if not f(r['new_USD'])}  # the rules count these again
    replaced = C.Counter()
    for c in B.changes:
        if c['step'] == 'motors' or c['step'].startswith('swap') and c['item'] not in left_out:
            replaced[c['item']] -= min(c['pieces'], 0)
    for i, l in enumerate(L):
        key = ('line', i)
        if key not in B.rows or l['group'] in OUTSIDE:
            continue
        r, each = B.rows[key], f(l['each_USD'])
        if i in rule:
            q, what = rule[i]
            r['rule'] = what
            q -= replaced.get(l['name'], 0)  # the motor cell makes it, or another part takes its place
            d = q - r['quantity']
            B.put('cabinets', key, d, d * each, factor(l), f'supply.py gives {say(q)} for the places that work' + (f': {what}' if what else ''))  # fmt: skip
        elif i in bars:
            q = bars[i]
            r['rule'] = cuts.get(i, '')
            B.put('whole', key, q - r['quantity'], (q - r['quantity']) * each, factor(l), 'whole bars, cut for the places that work only')  # fmt: skip
        elif i in lens:
            q = gone(V, i, P.waits)
            q = min(q, r['quantity'])
            B.put(
                'finer', key, -q, -q * each, factor(l), 'only for ' + ', '.join(sorted(w for w in V[i] if P.waits(w)))
            )
    i = find('central', KITS[1])
    n = f(next(o['quantity'] for o in rows_of()[i] if o['item'].endswith('rail terminals'))) - cabinet_terminals(T)
    B.put('cabinets', ('line', i), 0, -n * each_terminal(S), READY, f'{say(n)} rail terminals fewer in the cabinets')
    ends = first_own.feed_terminals([r['rail'] for r in table('Electrical/rails.csv') if B.P.rail(r['rail'])])
    B.add('cabinets', 4 * len(ends), each_terminal(S), READY, who=names(C.Counter(owner(x) for x in ends)), group='own boards', item='rail terminals for the feed of the boards R1', what='four on each rail: the feed cable has 0.75 mm2, the plug of R1 takes at most 0.5', how='standard', maker='any to this standard', part_number='IEC 60947-7-1 rail terminal 2.5 mm2', specification='2 wires, 5.2 mm wide, grey', price_is='similar')  # fmt: skip
    # 5 whole rolls: a shop does not cut 28 pieces from one
    rolls = {r['item']: r for r in table('inputs/by_roll.csv')}
    for key, r in B.rows.items():
        t = rolls.get(r['item'])
        if t and r['counted'] == 'yes' and r['quantity'] > 1e-6:
            n = math.ceil(r['quantity'] / f(t['per_roll']) - 1e-6)
            why = f"{say(math.ceil(r['quantity'] - 1e-6))} pieces are cut from {say(n)} x {t['roll']}"
            B.put('whole', key, n - r['quantity'], n * f(t['each_USD']) - r['line_USD'], factor_of(key, r), why)
            r.update({k: t[k] for k in ('specification', 'maker', 'part_number', 'price_is', 'source', 'note')}, item=t['roll'], what=why, each_USD=f(t['each_USD']))  # fmt: skip
    # 6 whole pieces
    for key, r in B.rows.items():
        if r['counted'] != 'yes' or r['unit'] not in ('pieces', 'sets', 'piece') or r['item'].startswith(EARLY):
            continue
        q = r['quantity']
        if r['item'] in SHARES or abs(q - round(q)) < 1e-6 or r['unit'] == 'sets' and r['group'] != 'own motors':
            r['quantity'] = round(q, 6)
            continue
        d = math.ceil(q - 1e-6) - q
        B.put('whole', key, d, d * r['each_USD'], factor_of(key, r), 'whole pieces')


def cents(B):
    """data/cost_lines.csv rounds every line to dollars. Here a line is its quantity times its price."""
    whole = {
        (c['group'], c['item']) for c in B.changes if not c['pieces'] and c['step'] != 'share'
    }  # their price changed, not the quantity
    for key, r in B.rows.items():
        if key[0] == 'line' and r['counted'] == 'yes' and r['each_USD'] and (r['group'], r['item']) not in whole:
            B.put('rounding', key, 0, r['quantity'] * r['each_USD'] - r['line_USD'], factor_of(key, r), 'cents')


PLUGS, WAYS, SPARE = 2, 8, 1.1  # a motor and an encoder plug on each cable, and some to spoil
REST = 1.03  # of a reel is left over or spoilt


def added(B, T):
    """Things that no list has. Findings F166 and F174."""
    fx = {r['match']: f(r['price']) for r in table('inputs/prices.csv') if r['group'] == 'FX'}
    M = C.defaultdict(list)
    for r in table('inputs/first_more.csv'):
        M[r['use']].append(dict(r, usd=f(r['price']) * fx[r['currency']]))

    def line(r, n, who, why, group='control'):
        B.add('added', n, r['usd'], READY, who=who, why=why, group=group, item=r['item'], how='catalogue', maker=r['maker'], part_number=r['part_number'], source=r['link'], seen='page', note=r['basis'], price_is=r['price_is'], trial='')  # fmt: skip

    # every cable of a step motor is made here: our motors have the plug of the D4, a bought cable has the one of its maker
    made = [r for r in T['drives'] if not r['motor'].startswith('A6')]
    brake = [r for r in made if r['brake'] == 'yes']
    n, who = len(made), f'{len(made)} motor cables'
    short = C.Counter()
    for key, r in B.rows.items():
        if key[0] == 'line' and r['item'] in (
            'CS-10M',
            'CS-10MB',
        ):  # their price is the bare cable, and that comes on reels
            B.put('added', key, 0, -r['line_USD'], READY, 'made here from the reels below')
            r['each_USD'] = 0.0
        elif r['group'] == 'control' and (
            m := re.match('CS-([35]M)B?( and |$)', r['item'])
        ):  # also those that planning/swaps.csv has put in their place
            short[m[1]] += r['quantity']
            B.put(
                'added',
                key,
                -r['quantity'],
                -r['line_USD'],
                r['all_USD'] / r['line_USD'] if r['line_USD'] else READY,
                'the plug of its maker does not fit our motors: made here from the reels below',
            )
    B.add('added', sum(short.values()), 0.0, READY, who='the machines, see the list', why='made here from the reels below', group='control', item='motor cables of 3 and 5 m', what='motor and encoder cable', how='made here', maker='made here', specification='as the cables of 10 m: shielded motor cable with 2 pairs, one more run of it if the motor has a brake, and shielded encoder cable with 4 pairs. ' + ', '.join(f'{say(v)} of {k[0]} m' for k, v in sorted(short.items())), file='./Electrical/cables.csv', note='nothing to buy in this line: cable and plugs stand in lines of their own')  # fmt: skip
    for l in cost_lines():
        if (
            l['name'] in ('CS-3M', 'CS-5M') and l['group'] == 'control'
        ):  # the trial T1 runs bought motors, and those have the plug of their maker
            B.add(
                'added',
                1,
                f(l['each_USD']),
                READY,
                who='trials with bought motors',
                why='for the trial T1',
                group='control',
                item=l['name'],
                what='bought motor and encoder cable',
            )
    reel = lambda R: math.ceil(sum(map(f, (r['cable_m'] for r in R))) * REST)
    e = M['encoder reel'][0]
    line(e, math.ceil(reel(made) / f(e['holds'])), who, 'whole reels')
    big, small = sorted(M['motor reel'], key=lambda r: -f(r['holds']))
    much = reel(made) + reel(brake)
    a, b = divmod(much, int(f(big['holds'])))
    x, y = min(
        [(a + 1, 0), (a, math.ceil(b / f(small['holds'])))], key=lambda w: w[0] * big['usd'] + w[1] * small['usd']
    )
    for r, k in ((big, x), (small, y)):
        if k:
            line(r, k, f'{who}, {len(brake)} of them with a second run for the brake', 'whole reels')
    h, c = M['plug housing'][0], M['crimp'][0]
    line(h, math.ceil(round(n * PLUGS * SPARE, 6)), f'{who}, {PLUGS} each', 'plugs that no list had')
    line(c, math.ceil(round(n * PLUGS * WAYS * SPARE / 100, 6)) * 100, f'{who}, {PLUGS * WAYS} each', 'plugs that no list had')  # fmt: skip
    B.add('added', 1, 3.0, READY, who=who, why='without it nobody sees two cores that are changed over', group='control', item='test plug for motor cables', what='two plugs like those of a motor, with a resistor from each core to one common core', how='by need', maker='any', specification='plugs 43020-0801 with pins 43031-0001, eleven resistors of 1 % between 150 ohm and 10 kohm. How it is used: electronics/E1/README.md', price_is='guess', trial='')  # fmt: skip
    # the way of the air from the pumps to the tools, Electrical/vacuum_lines.pdf
    n, who = vacuum.need(), ' '.join(sorted({r['machine'] for r in table('Electrical/vacuum_parts.csv')}))
    assert set(n) == {r['item'] for r in M['vacuum']}, set(n) ^ {r['item'] for r in M['vacuum']}
    for r in M['vacuum']:
        line(
            r,
            n[r['item']],
            who,
            'nine machines had pump, tank and valve on the order, and nothing that joins them: F390',
        )
    claws = 2 * n['silencer R1/8']  # a tank and a valve for each machine, each on a foot with one claw
    for size, k in (('M4x8', 2 * claws), ('M4x10', claws), ('M4x12', claws)):
        i = find('material', f'ISO 4762 {size}')
        B.put(
            'added',
            ('line', i),
            k,
            k * f(cost_lines()[i]['each_USD']),
            factor(cost_lines()[i]),
            'feet of the vacuum tanks and valves',
        )
    cabinet_stock(B, T, M)
    whole_panels(B)
    i = find('material', 'ISO 10642 M2.5x10')  # two hold the tray of each of our own switches on its head
    n = 2 * sum(r['kind'] == 'I1' and r['first_line'] == 'ours' for r in table(CHOICE))
    B.put(
        'added',
        ('line', i),
        n,
        n * f(cost_lines()[i]['each_USD']),
        factor(cost_lines()[i]),
        'screws for the heads of our own switches',
    )


def whole_panels(B):
    """A board house solders whole panels. What the lines of our own sensors do not pay of them gets a line of its own, and the boards that are left are spares."""
    for q in table('inputs/first_panels.csv'):
        R = [r for r in B.rows.values() if r['quantity'] > 0 and (r['group'] == 'own boards' or r['group'].startswith('cell ')) and (r.get('part_number') == q['kind'] or re.search(rf"button {q['kind']}\b", r['item']))]  # fmt: skip
        n = sum(r['quantity'] for r in R)
        if not n:
            continue
        per, sides = int(q['per_panel']), n + int(q['spare_sides'])
        k = math.ceil(sides / per)
        rest = k * per * f(q['piece_USD']) + sides * f(q['side_USD']) - sum(r['line_USD'] for r in R)
        if rest > 0:
            B.add('added', 1, rest, READY, who='the panels of ' + q['kind'], why='whole panels of our own sensors', group='own boards', item=f"rest of the panels {q['kind']}", unit='set', what=f"{k} x {per} boards are soldered and {say(n)} are fitted: {say(k * per - n)} spare boards, {q['spare_sides']} of them with {q['what_side']}", how='with another line', maker='any board maker, files here', part_number=q['kind'] + ' spares', file=f"../electronics/{q['kind']}/parts.csv", note=q['basis'], price_is=q['price_is'], trial='')  # fmt: skip


ENDS = 1.15  # ferrules: some are crimped badly


def machine_ends(P):
    """{size: ends} of the cores inside the machines, by the rule of supply.py. A motor cable has plugs."""
    n = C.Counter()
    for p in sorted(H.glob('Machines/*/wires*.csv')):
        if P.rail(first_wire.rail_of(p)):
            for r in table(str(p.relative_to(H))):
                if not r['area_mm2'] or not f(r['cores']):  # a USB camera brings its own cable
                    continue
                q = first_cabinet.size(r['area_mm2'])
                n[first_cabinet.PAIR.get(q, q)] += 2 * int(f(r['cores'])) * (r['cable'] != 'motor cable')
    return n


def cabinet_stock(B, T, M):
    """Wire, ferrules, terminals, bridges, glands, labels and RS485 cable, counted wire by wire from the lists of the three cabinets. The rules of supply.py have three sizes of wire and no colours."""
    need, three = first_cabinet.need(T), 'the three cabinets'
    say_ = lambda n: say(math.ceil(n - 1e-6))

    def exactly(name, q, why):
        """The line of the study gets the quantity that the lists ask for."""
        i = find('control', name)
        r, l = B.rows['line', i], cost_lines()[i]
        d = q - r['quantity']
        r['rule'] = why
        B.put('wired', ('line', i), d, d * f(l['each_USD']), factor(l), why)

    def new(r, n, what, who=three, unit='pieces'):
        B.add('wired', n, r['usd'], READY, who=who, why=what, group='control', item=r['item'], what=what, unit=unit, how='catalogue', maker=r['maker'], part_number=r['part_number'], source=r['link'], seen='page' if 'opened' in r['basis'] else 'search', note=r['basis'], price_is=r['price_is'], file='./Electrical/wires.csv')  # fmt: skip

    for q in ('6', '2.5', '1'):
        exactly(f'single wire {q} mm2', 0, 'rolls by colour stand in their own lines')
    W = C.defaultdict(float)
    for (kind, q, colour), n in need.items():
        if kind in ('wire', 'earth wire') and q != '0.25':  # 0.25 is a rest of the control cable
            W[q, colour] += n
    for (q, colour), n in sorted(W.items(), key=lambda x: (f(x[0][0]), x[0][1])):
        R = [r for r in M['cabinet wire'] if r['item'] == f'single wire {q} mm2 {colour}']
        roll, metre = (next((r for r in R if (f(r['holds']) > 1) == big), None) for big in (True, False))
        if not R:
            raise SystemExit(f'inputs/first_more.csv: no price for single wire {q} mm2 {colour}, {n:.0f} m')
        n *= SPARE
        ways = [(0, math.ceil(n))] if metre else []
        if roll:
            h = f(roll['holds'])
            ways += [(math.ceil(n / h), 0)] + ([(int(n // h), math.ceil(n % h))] if metre else [])
        x, y = min(ways, key=lambda w: w[0] * (roll or metre)['usd'] + w[1] * (metre or roll)['usd'])
        if x:
            new(roll, x, f"rolls of {roll['holds']} m. {say_(n)} m are needed with 10 % spare")
        if y:
            new(metre, y, f'by the metre. {say_(n)} m are needed with 10 % spare', unit='m')
    ends = machine_ends(B.P)
    for (kind, q, _), n in need.items():
        if kind == 'ferrule':
            ends[q] += n
    study_ = {l['name'] for l in cost_lines() if l['group'] == 'control'}
    for q, n in sorted(ends.items(), key=lambda x: (x[0].startswith('twin'), f(x[0].split()[-1]))):
        k = math.ceil(n * ENDS / 100 - 1e-9)
        if not n:
            continue
        if f'ferrule {q} mm2' in study_:
            exactly(
                f'ferrule {q} mm2', 100 * k, f'{say_(n)} wire ends in cabinets and machines, 15 % spare, bags of 100'
            )
            continue
        r = next((r for r in M['cabinet ferrule'] if r['item'] == f'ferrule {q} mm2'), None)
        if not r:
            raise SystemExit(f'inputs/first_more.csv: no price for ferrule {q} mm2, {n} ends')
        new(r, k, f'bags of 100. {say_(n)} wire ends in cabinets and machines, 15 % spare')
    P_ = {r['item']: r for r in M['cabinet terminal']}
    new(P_['rail terminal 10 mm2'], need['terminal', '10', ''] + 1, 'the mains strips X400 and X230N, one spare')
    new(
        P_['bridge 2.5 mm2, 10 poles'],
        need['bridge', '2.5', ''] + 2,
        'joins the terminals of a strip, cut to length, two spare',
    )
    new(P_['bridge 10 mm2, 5 poles'], need['bridge', '10', ''] + 1, 'joins the neutral X230N, cut to length, one spare')
    new(
        M['cabinet gland'][0], need['gland', 'M32', ''], 'the supply of the building and the cable to the cells cabinet'
    )
    for r, n in zip(M['cabinet fuse'], (1, 2)):
        new(r, n, 'in the plus lead of the batteries of G9')
    m = math.ceil(need['bus', first_cabinet.BUS_CABLE, ''] * SPARE / 10) * 10
    exactly(first_cabinet.BUS_CABLE, m, f"{len(T['bus'])} runs of Electrical/bus.csv, 10 % spare")
    n = sum(int(r['pieces']) for r in T['labels'] if r['kind'] in ('wire', 'cable'))
    r = M['cabinet label'][0]
    new(r, math.ceil(n / f(r['holds'])), f'{n} labels for wires and cables', 'the three cabinets and all cables')


KITS = ('Rails, ducts, terminals, labels', 'Rails, ducts and terminals of the three cabinets')
SHARES = ('Extraction', 'Bench and Winding stations, bought parts')  # one job whose price holds a share for each place


def factor_of(key, r):
    if key[0] == 'line':
        return factor(cost_lines()[key[1]])
    return CELL if r['group'].startswith(('cell', 'own motors', 'own units', 'wiring of the cells')) else READY


WIRING, LUMPS = 'Electrical/Cells/buying.csv', 'Electrical/Cells/replaces.csv'


def wiring(B):
    """The lump sums for wiring fall out of the cells, and the single parts of design/src/cellwires.py take their place."""
    for r in table(LUMPS):
        small = r['item'].startswith('small drive')  # its price is a part of the price of a small motor
        name = 'small brushless motor with drive' if small else r['item']
        keys = [k for k, v in B.rows.items() if v['group'] == f"cell {r['cell']}" and v['item'].startswith(name)]
        if not keys:
            raise SystemExit(f"{LUMPS}: the cell {r['cell']} has no {r['item']} to take away")
        whole = f(r['usd']) if small else B.rows[keys[0]]['line_USD']
        if small:
            v = B.rows[keys[0]]
            v['each_USD'] -= whole / v['quantity']
        B.put('wiring', keys[0], 0 if small else -B.rows[keys[0]]['quantity'], -whole, CELL, r['why'])
    prices = {r['item']: r for r in table('inputs/cell_prices.csv')}
    study_ = {r['part_number']: r for r in table('Parts/to_order.csv')} | {r['item']: r for r in table('Parts/to_order.csv')}  # fmt: skip
    for r in table(WIRING):
        if not f(r['usd_each']):
            continue  # comes with another part
        if r['part_number'].startswith('Motors/made/'):
            elsewhere(B, 'wiring', f(r['usd']), f"{r['quantity']} x {r['item']}")  # motors() orders the parts
            continue
        p = prices.get(r['item'], dict(maker='any', open=''))
        link_ = re.search(r'https?://[^\s,]+', r['basis'] + ' ' + r['source'])
        own = r['part_number'].startswith(('electronics/', 'input board of'))
        known = {} if link_ or own else study_.get(r['part_number'], {})
        src = link_[0] if link_ else known.get('source', '')
        loose = r['item'].startswith(('cable ', 'single wires', 'terminal', 'fuse terminal', 'earth bar', 'small drive resistor'))  # fmt: skip
        question = p['open'].startswith(ASK)
        maker = known.get('maker') or ('' if p['maker'] in ('any', 'own') else p['maker']) or site(src) or 'every shop'
        how = 'ask' if question else 'board' if own else 'standard' if maker.startswith('any to this') else 'catalogue' if src else 'by need' if loose else 'ask'  # fmt: skip
        for number, n in breakers() if r['item'] == 'breaker 1P+N' else [(r['part_number'], f(r['quantity']))]:
            B.add('wiring', n, f(r['usd_each']), CELL, who=r['cell'] + ' cell' if r['cell'] in CELLS else 'all four cells', group='wiring of the cells', item=r['item'], what=r['note'], unit=r['unit'], how=how, maker=maker, part_number=number, specification='; '.join(x for x in (known.get('specification'), number + '. ' + r['source']) if x), file=WIRING, source=src, seen='search' if 'search result' in r['source'] else known.get('seen') or ('page' if src else ''), note=r['source'], open=p['open'] or ('no shop chosen yet' if how == 'ask' else ''), price_is=r['basis'])  # fmt: skip


def pieces(B):
    """What only a trial of a cell needs: inputs/trial_pieces.csv. The price plan does not have it, like the first fill."""
    for r in table('inputs/trial_pieces.csv'):
        key = ('new', B.new)
        B.new += 1
        n, each = f(r['pieces']), f(r['usd'])
        src = link(r['source'])
        # the shop decides how long it takes, as with the parts of the cells
        maker = 'ask' if r['how'] == 'ask' else 'made here' if r['how'] == 'made here' else site(src) or 'any shop'
        note = '; '.join(x for x in (r['maker'] and f"{r['maker']} {r['part_number']}", r['what'], r['source']) if x)
        B.rows[key] = dict.fromkeys(KEEP, '') | dict(group=TRIAL, item=r['item'], what=f"trial {r['trial']}", unit=r['unit'], quantity=n, each_USD=each, line_USD=n * each, all_USD=0.0, who='', counted='trial pieces, not in the price plan', how=r['how'], maker=maker, part_number=r['part_number'], specification=note, source=src, seen='search' if 'search result' in r['source'] else 'page' if src else '', price_is=r['basis'], open=r['open'], trial=r['trial'])  # fmt: skip


def breakers():
    """The breakers of the cells by size: one for each circuit and one in front of each cell."""
    R = table('Electrical/Cells/circuits.csv')
    n = C.Counter(r['breaker'] for r in R) + C.Counter(b.split()[-1] for b in {r['behind'] for r in R} if b)
    return [(f'MX9MN1{int(k[1:])}', v) for k, v in sorted(n.items())]  # C10 and C16 of the row that is 18 mm wide


def order(P, T):
    """The whole book for the places that work."""
    U, V = uses()
    B = Book(P)
    B.T = T
    study(B)
    leave_out(B, U)
    motors(B)
    cell(B, 'Mill', True)
    cell(B, 'Gauge', False)
    cell(B, 'Lathe', False)
    n = sum(not r['motor'].startswith('M60') for r in table('Lathe/data/axes.csv'))
    drive(B, 'lathe', 'Lathe', math.ceil(n / 4), f'{n} step motors')
    linear(B)
    wiring(B)
    pieces(B)
    rail_boards(B)
    step_drives(B)
    sensors(B)
    swaps(B)
    correct(B, U, V, T)
    cabinet_air(B)
    cents(B)
    added(B, T)
    B.U, B.V = U, V
    return B


# ---------------------------------------------------------------- the list that somebody orders from

SAYS = {
    'one runs the line, one all USB cameras, one is the spare for both': 'one runs the line, one all USB cameras. The spare for both is paid from the money for spare parts: Papers/Handover/Spares.csv'
}  # the study orders three
NOT_HERE = (
    'Used lathe',
    'Turning holders and inserts',
    'Third used mill, smaller',
)  # the mill cell saves the third mill. The lathe cell belongs to the first line and brings its own tools. inputs/first_workshop.csv has what turns the rest
ASK = 'ask: '  # an open point that starts so is a question to a shop, ready to be copied into a mail
LATE = 'comes too late from the maker'  # an open point that somebody has to decide, not a slip of the list
HEAD = ('no', 'group', 'item', 'what', 'quantity', 'unit', 'who', 'how', 'maker', 'part_number', 'specification', 'file', 'source', 'seen', 'second_source', 'note', 'open', 'each_USD', 'line_USD', 'with_freight_and_reserve_USD', 'price_is', 'in_the_plan', 'trial', 'first_pieces', 'supplier', 'order_on', 'latest_order', 'there_on', 'delivery_days')  # fmt: skip
KEEP = ('how', 'maker', 'part_number', 'specification', 'file', 'source', 'seen', 'second_source', 'note', 'price_is')


def site(u):
    m = re.match(r'https?://(?:www\.)?([^/]+)', u or '')
    return m[1] if m else ''


def number_of(r):
    """The row of inputs/first_numbers.csv for a part of a cell."""
    c = r['group'][5:] if r['group'].startswith('cell ') else ''
    T = [t for t in table('inputs/first_numbers.csv') if t['item'] == r['item']]
    return next((t for t in T if t['cell'] == c), None) or next((t for t in T if not t['cell']), None)


def complete(r):
    """Shop, part number and what is still open for a line that the study does not have."""
    r.setdefault('open', '')
    if r['group'] in ('wiring of the cells', TRIAL):
        return r  # everything about it stands in its table
    t = number_of(r)
    if t:
        r['open'] = t['open']
        if t['like']:
            i = next(i for i, l in enumerate(cost_lines()) if l['name'] == t['like'])
            o = to_order(i)
            for k in ('maker', 'part_number', 'source', 'seen', 'second_source'):
                r[k] = o[k]
            r['how'] = o['how']
            r['specification'] = '; '.join(x for x in (o['specification'], r['specification']) if x)
        else:
            r['part_number'] = t['part_number']
            r['source'] = t['link'] or r['source']
    if r['how'] == 'shop' and r['part_number'][:3] in ('DIN', 'ISO'):
        r.update(how='standard', maker='any to this standard')
    if r['how'] == 'shop':
        here, other = r['open'].startswith('made here'), 'in the price of' in r['open'] or r['open'].startswith('with')
        loose = r['open'].startswith('any shop')
        r['how'] = 'ask' if r['open'].startswith(ASK) else 'made here' if here else 'with another line' if other else 'by need' if loose else 'catalogue' if r['source'] and r['part_number'] else 'ask'  # fmt: skip
        if here:
            own = re.search(r'sheet in design/(\S+/build)', r['open'])  # a set of sheets of its own, with its cut list
            r['file'] = f'{own[1]}/cut_list.csv {own[1]}/drawings.pdf' if own else r['file'] or f"{r['group'][5:]}/data/parts.csv"  # fmt: skip
        r['open'] = r['open'] or ('' if r['part_number'] else 'the page shows no number: compare the text')
        r['maker'] = r['maker'] or site(r['source']) or 'ask'
        r['seen'] = r['seen'] or ('page' if r['source'] else '')
        if 'read in' in r['specification']:
            r['seen'] = 'search'
    elif r['how'] == 'list' and not r['maker']:
        r['maker'] = 'parts for our own motors' if r['group'] == 'own motors' and not r['source'] else site(r['source']) or 'metal merchant'  # fmt: skip
        r['seen'] = 'page' if r['source'] else ''
    elif r['how'] == 'made here' and r['maker'] != 'made here':
        r['maker'] = 'parts for our own motors'
        r['how'] = 'list'
    if r['how'] == 'made here' and r['maker'] == 'ask':
        r['maker'] = 'any board maker' if 'board' in r['item'] else 'plastics dealer' if 'POM' in r['open'] else 'metal merchant'  # who sells what it is made of  # fmt: skip
    if r.get('swap'):
        r['part_number'] = r['part_number'] or r['item']
        r['file'] = '../planning/swaps.csv'
    return r


def words(B, key, r):
    """Who uses this line, with pieces."""
    if key[0] == 'new':
        return r['who']
    i, P = key[1], B.P
    N = C.Counter()
    for w, n in [*B.U[i].items(), *B.V[i].items()]:
        if not P.waits(w):
            N[' '.join(x for x in w.split() if x not in P.wait)] += n
    l = cost_lines()[i]
    some = {'frame': 'frame of the line', 'Bench': 'solder bench'}
    t = names(C.Counter({some.get(w, w): n for w, n in N.items()}))
    if t and l['group'] == 'material' and l['name'].startswith('ISO'):
        rest = f(l['quantity']) - sum(B.U[i].values())
        t += f', frame and stages {say(rest)}' if rest > 0.5 else ''
    if r.get('rule') and not r['rule'].startswith('cut here'):
        t = '; '.join(x for x in (t, r['rule']) if x)
    if t:
        return t
    if l['group'] == 'material':
        return 'frame of the line' if l['name'].startswith(('frame', 'ISO')) else 'solder bench'
    return dict(control='the three cabinets', central='the whole line', engineering='the whole line', contract='the whole line', order='frame, spare metres of a bar').get(l['group'], 'the machines that work')  # fmt: skip


def rows(B):
    """Lines of order.csv. The lines of the study keep their order, a kit keeps its parts."""
    out = []
    for key, r in B.rows.items():
        if r['quantity'] < 1e-6 and not (r['counted'] != 'yes') or r['item'] in NOT_HERE:
            continue
        q = r['quantity']
        base = dict(group=r['group'], what=SAYS.get(r['what'], r['what']), unit=r['unit'], who=words(B, key, r) if r['counted'] == 'yes' else '', each_USD=round(r['each_USD'], 4), line_USD=round(r['line_USD'], 2), with_freight_and_reserve_USD=round(r['all_USD'], 2) if r['counted'] == 'yes' else '', in_the_plan=r['counted'], open='', item=r['item'], quantity=q)  # fmt: skip
        if key[0] == 'new':
            r = complete(dict(r))
            out.append(base | {k: r[k] for k in KEEP} | dict(open=r['open'], unit=r['unit']))
            continue
        l = cost_lines()[key[1]]
        T = rows_of().get(key[1], [])
        if T and T[0]['item'] != l['name']:  # the price of a kit stands once, above its parts
            out.append(base | dict.fromkeys(KEEP, '') | dict(quantity=1, unit='kit', how='kit', maker='several, see the lines below', specification='one price for the lines below', price_is='similar', each_USD=round(r['line_USD'], 2)))  # fmt: skip
        if key[1] not in rows_of() and not r['each_USD']:
            continue  # HTD5M belt: the same metres stand in the next line
        for o in rows_of().get(key[1], [dict.fromkeys((*KEEP, 'item', 'what', 'unit', 'line_USD'), '') | dict(item=l['name'], how='by need', maker='every shop', specification=l['what'])]):  # fmt: skip
            kit = o['item'] != l['name']
            x = base | {k: o[k] for k in KEEP}
            if r.get('rule', '').startswith('cut here'):
                x['what'] = r['rule']
            if l['name'] == SHARES[1]:  # the price holds a share for each of two stations
                x.update(quantity=1, unit='lot', each_USD=x['line_USD'], item='Bench station, bought parts' if B.P.waits('Winding') else x['item'])  # fmt: skip
            if l['name'] in ('CS-10M', 'CS-10MB'):
                x.update(file='./Electrical/cables.csv', source='', seen='', note='nothing to buy in this line: cable and plugs stand in lines of their own')  # fmt: skip
            if l['name'].startswith('Wire cutting'):
                x.update(unit='lot', who='parts that no cutter of ours reaches', how='list', maker='any shop with a wire', part_number='', specification='material, block and drawing of each part stand in the list', file='./Making/wire_shop.csv', seen='', open='nobody has quoted. Parts for the first used mill stand in the same list')  # fmt: skip
            if kit:
                x.update(item=o['item'], what=o['what'], unit=o['unit'], quantity=kit_pieces(B, l, o, r), line_USD='', each_USD='', with_freight_and_reserve_USD='')  # fmt: skip
                if not x['quantity']:
                    continue
            out.append(x)
    last = max(i for i, r in enumerate(out) if r['group'] == 'workshop-buy') + 1
    for t in reversed(table('inputs/first_workshop.csv')):  # machines that only the workshop of the first line needs
        n = f(t['quantity'])
        out.insert(last, dict.fromkeys((*KEEP, 'open', 'who', 'with_freight_and_reserve_USD'), '') | dict(
            group='workshop-buy', item=t['item'], what=t['what'], quantity=n, unit=t['unit'], how='by need', maker=t['maker'], part_number=t['part_number'], specification=t['specification'],
            source=t['source'], seen=t['seen'], note=t['note'], price_is=t['price_is'], each_USD=f(t['each_USD']), line_USD=round(n * f(t['each_USD']), 2), in_the_plan=OUTSIDE['workshop-buy']))  # fmt: skip
    for r in out:
        if r['file'] == 'Programs/tools.csv':
            r.update(
                file='./Making/cutters.csv',
                specification='quantity, standard, cutting material and coating of every tool in the list',
            )
        if r['file'] == 'Parts/cut_list.csv':  # that is the list of the whole line
            r['file'] = BENCH if re.fullmatch(r'solder bench( [\d.]+)?', r['who']) else './Making/cut_list.csv'
        plain(B, r)
        if answers().get(r['source']) in buying.DEAD:
            r['open'] = '; '.join(x for x in (r['open'], 'this page did not open: look for the part again') if x)
    return out


def plain(B, r):
    """Lines that nobody could buy from: a sum for all screws of a cell, a screw of a series without its number, a board without its maker."""
    if r['item'] == 'screws and pins' and r['group'].startswith('cell '):
        cell = r['group'][5:]
        L = [q for q in first_make.cell_screws() if q['cell'] == cell]
        r.update(what=f"all cap screws of the {cell.lower()} cell", quantity=1, unit='set', how='list', maker='any to this standard', part_number='', file='./Making/cell_screws.csv', note=r['specification'], open='',
                 specification=f"{sum(q['pieces'] for q in L)} screws in {len(L)} sizes, rows with {cell} in the list. Pins, nuts, set screws and rivets have lines of their own")  # fmt: skip
    elif r['file'] == 'Stages/ball_screws.csv':
        mine = [q for q in table('Stages/ball_screws.csv') if re.search(rf"\b{q['no']}\b", r['what'])]
        made = C.Counter(q['screw'] for q in B.own if q['kind'] != 'unit')
        left = [(q, round(f(q['pieces'])) - made[q['no']]) for q in mine if not all(B.P.waits(w.split('/')[0]) for w in q['used_for'].split('; '))]  # fmt: skip
        left = [(q, n) for q, n in left if n > 0]
        if sum(n for _, n in left) != round(r['quantity']):
            raise SystemExit(f"{r['item']}: the order has {r['quantity']:g} ball screws, and {left} are not made here")
        each = lambda q, n: f"{q['no']} {f(q['A_whole']):g} mm" + (f' ({n} pieces)' if n > 1 else '')  # noqa: E731
        r['what'] = f"{', '.join(each(q, n) for q, n in left)}, see Stages/ball_screws.pdf"
        r['who'] = names(C.Counter(owner(w.split('/')[0]) for q, _ in left for w in q['used_for'].split('; ')))
    elif r['how'] == 'board' and r['part_number'].startswith('electronics/'):
        k = r['part_number'].removeprefix('electronics/')
        r.update(maker='any board maker, files here', specification=f"board {k}, made with the same order as the other boards {k} of this list. {r['specification'].split('. ', 1)[-1]}")  # fmt: skip
    elif r['item'] == 'Circuit boards':
        L = [b for b, m in BARE.items() if not m or not B.P.waits(m)]
        r.update(what=f"{', '.join(L)}: five of each", unit='kinds', file=' '.join(f'Boards/{b}' for b in L) + ' Boards/boards.pdf')  # fmt: skip
        if round(r['quantity']) != len(L) or {p.name for p in (H / 'Boards').iterdir() if p.is_dir()} != set(BARE):
            raise SystemExit(f"the order has {r['quantity']:g} kinds of bare boards, the machines need {len(L)}: {', '.join(L)}")  # fmt: skip
    if r['how'] == 'ask' and r['open'].endswith('compare the text'):
        r['open'] = 'the page shows no number. Papers/Quotes/questions.csv has the question to the shop'


def frame_steel(R, bars):
    """The price plan counts the steel of the light frame for the whole line. The order names the pieces that the first line needs. bars: rows of first_make.frame_cuts."""
    need = C.defaultdict(list)
    for r in bars:
        need[r['stock']] += [r] * int(r['pieces'])
    for r in R:
        L = need.get(r['item'].removeprefix('frame: ')) if r['group'] == 'material' and r['item'].startswith('frame: ') else None  # fmt: skip
        if L:
            n = f"{len(L)} piece{'s' * (len(L) > 1)}"
            if m := re.search(r'bars of ([\d.]+) m', r['what']):
                k = lightframe.whole_bars([f(q['length_mm']) for q in L], f(m[1]) * 1000)
                r['what'] = f"{n}, {k} bar{'s' * (k > 1)} of {m[1]} m"
            else:
                r['what'] = re.sub(r'^\d+ pieces', n, r['what'])
            r.update(file='./Making/frame_cuts.csv', part_number=L[0]['grade'])


def cabinet_terminals(T):
    return sum(r['kind'] == 'terminal' and r['state'] == 'in place' for r in T['layout'])


@functools.lru_cache(maxsize=None)
def answers():
    """What the shop answered when its page was opened: inputs/links.csv, and first_links.csv for the parts of the cells."""
    return {
        r['link']: r['answer'] for p in ('inputs/links.csv', 'inputs/first_links.csv') if there(p) for r in table(p)
    }


def kit_pieces(B, l, o, r):
    """Pieces of one part of a kit. Gates and hose go down with the ducts, and the parts of the winding station go with it."""
    q, P = f(o['quantity']), B.P
    part = o['item'].split(': ', 1)[1]
    if f(l['quantity']) > 1:  # so many of this kit stay
        q *= r['quantity'] / f(l['quantity'])
        q = math.ceil(q - 1e-6) if o['unit'].startswith('piece') else q
    if part == 'rail terminals':
        q = 0 if l['name'] == KITS[0] else cabinet_terminals(B.T)  # the board R1 has the terminals of a machine rail
    if l['name'] == 'Extraction':
        n = sum(1 for r in table('Electrical/process_watch.csv') if r['by'] == 'duct' and P.waits(r['machine']))
        q -= n if 'gate' in part or 'branch' in part else 40 / 12 * n if 'hose' in part else 0
        q = 0 if 'water bath' in part and P.waits('H-Finishing') else q  # only its fine dust needs the bath
    elif l['name'].startswith('Bench and Winding') and P.waits('Winding'):
        here = {r['item'] if 'item' in r else r['name'] for r in table('Stations/Bench/purchased.csv')}
        q = q if any(part in h or h in part for h in here) else 0
    return round(q, 3)


# ---------------------------------------------------------------- dates


def shops():
    """Delivery times: those of the cells first, then those of the study, whose last line takes every maker."""
    return table('inputs/first_shops.csv') + table('inputs/suppliers.csv')


def cells_first():
    """The switch of the owner: may the cells be ordered before their trials have passed?"""
    v = next(r['value'] for r in table('inputs/first_hours.csv') if r['name'] == 'cells_before_trials')
    if v not in ('yes', 'no'):
        raise SystemExit(f'inputs/first_hours.csv: cells_before_trials is {v}, it knows yes and no')
    return v == 'yes'


def label(r):
    """The name by which inputs/first_trials.csv calls a line."""
    g = (
        r['group']
        if r['group'] != 'wiring of the cells'
        else f"wiring {r['who'].removesuffix(' cell').removesuffix(' cells')}"
    )
    return f"{g}: {r['item']}"


def waits_for(r):
    """The trials that must have passed before this line is ordered."""
    return sorted((t['trial'] for t in table('inputs/first_trials.csv') if t['holds_back'] and re.fullmatch(t['holds_back'], label(r))), key=lambda t: int(t[1:]))  # fmt: skip


def seller(r):
    return next((s for s in shops() if re.fullmatch(s['match'], r['maker']) and re.fullmatch(s['part'] or '.*', r['item'])), None)  # fmt: skip


def comes(day, s):
    """The day when something is here that is ordered on this day."""
    return buying.arrives(day, int(s['make_days']), int(s['ship_days']), s['origin'] == 'China', buying.dates())


def bring(G, L, day, trial=''):
    """Orders these lines on one day, with one row for each supplier in the list of orders."""
    by = C.OrderedDict()
    for r in L:
        s = seller(r)
        by.setdefault(s['name'], (s, []))[1].append(r)
    for s, Q in by.values():
        if s['origin'] == 'here':
            continue
        here = comes(day, s)
        for r in Q:
            r.update(supplier=s['name'], order_on=day, latest_order=LAST)
        G.append(dict(order_on=day, latest_order=LAST, before_the_holiday='', arrives=here, spare_days='', supplier=s['name'], origin=s['origin'], waits_for=trial, trial_pieces_on='', lines=len(Q), about_USD=round(sum(f(r['line_USD']) for r in Q)), make_days=s['make_days'], ship_days=s['ship_days'], times_are=s['basis'], biggest='; '.join(r['item'][:40] for r in sorted(Q, key=lambda r: -f(r['line_USD']))[:3])))  # fmt: skip


LAST = dt.date(2099, 1, 1)  # firstline.py puts the real last day here when it knows the days of the work


def plan(R, fast=None):
    """Order dates by the rule of buying.py: (rows by supplier, days, what has no supplier, trials without a part, what waits for a trial of the cells).

    The pieces of the trials P12 to P35 are ordered on the first day. What a cell needs besides waits until its trials have passed, or goes with
    everything else when cells_before_trials says yes. fast asks for one of the two ways whatever the switch says."""
    fast = cells_first() if fast is None else fast
    T = table('inputs/trial_parts.csv')
    first = dt.date.fromisoformat(buying.dates()['first_order'])
    L = [r for r in R if r['how'] not in ('kit', 'with another line') and not r['maker'].startswith('made here')]
    for r in R:
        r.update(supplier='', order_on='', latest_order='')
        t = [t for t in T if t['group'] == r['group'] and re.fullmatch(t['match'], r['item'].split(': ')[0])]
        if r['group'] == TRIAL:
            r['trial'], r['first_pieces'] = r['what'].split()[-1], r['quantity']
            continue
        r['trial'] = ' '.join(x['trial'] for x in t)
        r['first_pieces'] = min(r['quantity'], max(int(x['pieces']) for x in t)) if t else ''
    whole = [
        r for r in L if 'P' in r['trial'] and r['first_pieces'] >= r['quantity']
    ]  # nothing is left to be ordered later
    held = [] if fast else [r for r in L if r not in whole and waits_for(r)]
    rest = [r for r in L if r not in whole and r not in held]
    here = [t for t in T if any(t['trial'] in r['trial'].split() and t['group'] == r['group'] for r in L)]
    left_out = [t for t in T if t not in here]
    G, days, lost = buying.plan(rest, buying.dates(), shops(), [t for t in here if t['trial'].startswith('T')])
    bring(G, whole, first, 'nothing: pieces of the trials P12 to P35')
    return G, days, lost, left_out, held


def pass_on(G, held, done):
    """Orders what waited only for trials that have passed by now. done is {trial: last day}. Gives back what still waits."""
    left, ready = [], C.OrderedDict()
    week = int(next(r['value'] for r in table('inputs/first_hours.csv') if r['name'] == 'days_a_week'))
    for r in held:
        w = waits_for(r)
        if all(t in done for t in w):
            ready.setdefault((max(done[t] for t in w), ' '.join(w)), []).append(r)
        else:
            left.append(r)
    for (day, w), L in ready.items():
        day += dt.timedelta(1)
        while day.weekday() >= week:
            day += dt.timedelta(1)
        bring(G, L, day, w)
    return left


def trial_order(R):
    """The first pieces of every trial, one row for each line of order.csv, so that somebody can order them alone."""
    first = dt.date.fromisoformat(buying.dates()['first_order'])
    out = []
    for no, r in enumerate(R, 1):
        if not r['trial']:
            continue
        s, n = seller(r), r['first_pieces']
        home = r['how'] == 'with another line' or r['maker'].startswith('made here') or s['origin'] == 'here'
        out.append(dict(trials=r['trial'], line_of_order=no, item=r['item'], pieces=n, unit=r['unit'], of=r['quantity'], how=r['how'], maker=r['maker'], part_number=r['part_number'], source=r['source'], each_USD=r['each_USD'], about_USD=round(n * f(r['each_USD']), 2), in_the_plan=r['in_the_plan'], order_on='' if home else first, arrives='' if home else comes(first, s), supplier='' if home else s['name'], open=r['open']))  # fmt: skip
    key = lambda r: min((t[0] != 'P', int(t[1:])) for t in r['trials'].split())
    return sorted(out, key=lambda r: (key(r), r['line_of_order']))
