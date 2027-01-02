"""Rules that the lists of the first line must keep, and faults that are planted to see whether the rules notice them. Called by firstline.py.

The rules read the finished files as somebody would who orders and wires from them, and compare them with the lists of the machines, not with the program that
wrote them."""

import collections as C
import copy
import re

import buying
import first_frame
import first_make
import first_order
import first_plugs
import first_ring
import first_wire
import lightframe
from first_make import trace
from first_places import CELLS, H, Places, f, owner, say, table

HOW = ('catalogue', 'standard', 'list', 'drawing', 'made here', 'by need', 'board', 'kit', 'with another line', 'ask')
DROP = 5.0  # %, voltage at the end of a 24 V feed
TUNNEL = 'The tunnel over the aisle, which only the board loader and the axis cell need'  # step of planning/swaps.csv
LEAK, EACH_RCD = 10.0, 5  # mA and supplies behind one residual device, docs/decisions.md
NAMES_WHO_WAITS = {  # columns and files that speak about empty places on purpose
    'changes.csv', 'price.csv', 'Electrical/empty.csv', 'Electrical/groups.csv', 'Frame/places.csv', 'Frame/loose.csv', 'Frame/frame_parts.csv', 'Frame/cells.csv',
}  # fmt: skip


def money(P, X, B):
    """The price of every step agrees with the plan, and the lines give the sum."""
    bad, R = [], X['price.csv']
    if not P.extra:
        for r in R:
            # the plan rounds to a dollar, the lists round each price to a cent before they count the pieces
            if r['kind'] == 'step of the plan' and abs(f(r['difference_USD'])) > max(1, 2e-4 * abs(f(r['plan_USD']))):
                bad.append(f"price.csv: {r['step']} is {r['here_USD']} and not {r['plan_USD']}")
        n = sum(r['state'] == 'planned' for r in table('../planning/price_plan.csv'))
        if sum(r['kind'] == 'step of the plan' for r in R) != n:
            bad.append('price.csv does not have every step of the plan')
    s = sum(f(r['here_USD']) for r in R if r['kind'] != 'sum')
    lines = sum(f(r['with_freight_and_reserve_USD']) for r in X['order.csv'] if r['in_the_plan'] == 'yes')
    for a, b, t in ((s, f(R[-1]['here_USD']), 'the steps'), (lines, s, 'the lines of order.csv')):
        if abs(a - b) > 2:
            bad.append(f'{t} give US${a:,.0f} and not US${b:,.0f}')
    by = C.Counter()
    for r in X['changes.csv']:
        if r['step'].startswith('correction'):
            by[r['step']] += f(r['with_freight_and_reserve_USD'])
    for r in R:
        if r['kind'] == 'correction' and abs(by['correction: ' + r['step'][0].lower() + r['step'][1:]] - f(r['here_USD'])) > 0.5:  # fmt: skip
            bad.append(f"changes.csv does not explain the correction {r['step']}")
    for r in X['order.csv']:
        if (
            r['in_the_plan'] == 'yes'
            and r['each_USD']
            and r['line_USD']
            and r['how'] != 'kit'
            and r['unit'] not in ('lot', 'share')
        ):
            if abs(f(r['each_USD']) * f(r['quantity']) - f(r['line_USD'])) > 0.011 * f(r['line_USD']) + 0.3:
                bad.append(f"order.csv {r['item']}: {r['quantity']} x {r['each_USD']} is not {r['line_USD']}")
    return bad


def paths(X, name, cell, column):
    """A path with ./ starts in the folder of these lists, every other one in design/. ./Papers is written afterwards by first_papers.py."""
    for p in cell.split():
        if p.startswith('./'):
            ok = p[2:] in X or p.startswith('./Papers/') and (H / 'FirstLine' / p).exists()
        else:
            ok = bool(list(H.glob(p.rstrip('/')))) if '..' not in p else (H / p).exists()
        if not ok:
            yield f'{name}: {p} in the column {column} is not there'


def buyable(P, X, B):
    """Every line can be ordered: number, shop or file, date, somebody who uses it."""
    bad = []
    answers = first_order.answers()
    bad += [f"order.csv {r['no']}: the lathe cell takes the place of {r['item']}" for r in X['order.csv'] if r['item'] in first_order.NOT_HERE]  # fmt: skip
    here = {r['item'] for r in X['order.csv'] if r['group'] == 'workshop-buy'}
    bad += [f'order.csv: {t["item"]} is missing, and nothing else in the workshop does its job' for t in table('inputs/first_workshop.csv') if t['item'] not in here]  # fmt: skip
    for c in CELLS:  # what leaves the workshop is paid for, and nothing else is
        left = {n: r['first_line'] for r in table(f'{c}/build/cut_list.csv') for n in r['parts'].split(' + ') if re.search('shop: |outside', r['first_line'])}  # fmt: skip
        paid = {r['item'].split(': ')[0]: r for r in X['order.csv'] if r['group'] == f'cell {c}' and r['maker'].startswith('any s') and 'work of a shop' in r['what']}  # fmt: skip
        bad += [f'order.csv: {c} {n} goes to "{w}", and nobody has a price for that' for n, w in left.items() if n not in paid]  # fmt: skip
        bad += [f'order.csv: {c} {n} is paid at a shop, and the cut list makes it here' for n in paid if n not in left]
    lump = {(r['cell'], r['item']) for r in table(first_order.LUMPS)}
    bad += [f"order.csv {r['no']}: {r['item']} is a lump sum, its parts stand in the wiring of the cells" for r in X['order.csv'] if (r['group'][5:], r['item']) in lump]  # fmt: skip
    for r in X['order.csv']:
        n, how = f"order.csv {r['no']} {r['item']}", r['how']
        if how not in HOW:
            bad.append(f'{n}: how is it bought?')
        if f(r['quantity']) <= 0:
            bad.append(f'{n}: no quantity')
        if r['unit'] in ('pieces', 'piece') and f(r['quantity']) % 1:
            bad.append(f'{n}: {r["quantity"]} pieces')
        if r['in_the_plan'] == 'yes' and not r['who']:
            bad.append(f'{n}: nobody uses it')
        if how in ('catalogue', 'standard') and not r['part_number']:
            bad.append(f'{n}: no part number')
        if how == 'catalogue' and not r['source'].startswith('http'):
            bad.append(f'{n}: no page')
        if how == 'ask' and not (r['open'] or r['specification']):
            bad.append(f'{n}: what has to be asked?')
        if how in ('list', 'drawing', 'made here') and not (r['file'] or r['specification']):
            bad.append(f'{n}: no file and no sizes')
        if r['source'].startswith('http') and r['source'] not in answers:
            bad.append(f"{n}: nobody has opened {r['source']}, run firstline.py --links")
        elif answers.get(r['source']) in buying.DEAD and 'did not open' not in r['open']:
            bad.append(f"{n}: the page is gone, {r['source']}")
        bad += paths(X, n, r['file'], 'file')
        if how in ('catalogue', 'standard', 'list', 'drawing', 'board', 'ask') and not r['maker'].endswith(' here'):
            if not r['supplier']:
                bad.append(f'{n}: no supplier with a delivery time')
            elif r['order_on'] and r['order_on'] > r['latest_order'] and first_order.LATE not in r['open']:
                bad.append(f"{n}: is ordered on {r['order_on']}, but {r['latest_order']} is the last day")
    return bad


MIXED = re.compile(r'\b(PETG|ASA|POM|PTFE|resin|epoxy|quartz|plywood)\b')


def as_written(P, X, B):
    """A shop can deliver each line as it stands: no lump without its list, no material at the wrong kind of dealer, and a line without a price says which other line pays it."""
    bad, wires = [], C.defaultdict(set)
    for r in X['order.csv']:
        if r['group'] == 'wiring of the cells':
            wires[r['who']].add(r['item'])
    for r in X['order.csv']:
        n = f"order.csv {r['no']} {r['item']}"
        if r['item'].startswith('material for our own motor') or r['unit'] == 'lot' and not r['file']:
            bad.append(f'{n}: a lump, no shop knows what to deliver')
        if r['maker'] == 'metal merchant' and MIXED.search(r['item']):
            bad.append(f'{n}: a metal merchant does not sell that')
        if r['group'].startswith('cell ') and r['how'] == 'ask' and not f(r['line_USD']):
            bad.append(f'{n}: nobody has a price, and no other line pays it')
        if m := re.match(r'with the wiring of the cells: line (.+)', r['open']):
            if m[1] not in wires[r['group'][5:] + ' cell'] | wires['all four cells']:
                bad.append(f"{n}: the wiring of the cell {r['group'][5:]} has no line {m[1]}")
    return bad


def bought(X):
    n = C.Counter()
    for r in X['order.csv']:
        n[r['item']] += f(r['quantity'])
    return n


def complete(P, X, B):
    """Everything that a working machine needs is ordered or made here. Counted from the lists of the machines."""
    bad, have = [], bought(X)
    away = C.Counter()  # what a step takes out of the order for a reason
    for r in X['changes.csv']:
        if not re.search('places wait|options that only|^correction: small parts', r['step']):
            away[r['item']] -= f(r['pieces']) if f(r['pieces']) < 0 else 0
    need = C.defaultdict(C.Counter)
    for p in ('Parts/choice.csv', 'Parts/mechanics.csv'):
        for r in table(p):
            if not r['part_number'] or r['machine'] in P.wait:
                continue
            q = f(r['quantity'] or 1)
            if r['machine'] == 'N02':
                q = q * P.stations() / 32
            need[r['part_number']][r['machine']] += q
    known = {r['item'] for r in table('Parts/to_order.csv')}
    text = {r['item']: r['what'] for r in X['order.csv']}
    saw = ' '.join(t for t in text.values() if t.startswith('cut here'))
    for pn, who in need.items():
        if pn.startswith('CALB-'):  # racks are cut from whole bars: every piece must stand in a bar
            continue
        if pn in known and sum(who.values()) > have[pn] + away[pn] + 0.01:
            bad.append(f"order.csv: {pn} is needed {sum(who.values()):g} times by {', '.join(sorted(who))}, there are {have[pn]:g} and {away[pn]:g} are replaced")  # fmt: skip
    for r in table('Parts/mechanics.csv'):
        if r['part_number'].startswith('CALB-') and r['machine'] not in P.wait and r['axis'] not in saw:
            bad.append(f"order.csv: the rack of {r['axis']} is cut from no bar")
    for n, t in text.items():
        for bar in t[10:].split(' | ') if t.startswith('cut here') else ():
            long_ = sum(f(x.split()[0]) + 2.5 for x in bar.split(' + '))
            if long_ > f(re.search(r'-(\d+)-GA', n)[1]) + 2.5:
                bad.append(f'order.csv: {n} is shorter than {bar}')
    for c in CELLS:
        if not any(r['group'] == 'cell ' + c for r in X['order.csv']):
            bad.append(f'order.csv: nothing for the cell {c}')
    return bad


def nobody_who_waits(P, X, B):
    """No line speaks about a machine that waits, except where the list is about empty places."""
    bad = []
    if not P.wait:
        return bad
    no = re.compile(r'(?<![\w-])(' + '|'.join(sorted(map(re.escape, P.wait), key=len, reverse=True)) + r')(?![\w-])')
    for n, R in X.items():
        if n in NAMES_WHO_WAITS:
            continue
        for i, r in enumerate(R, 1):
            for k, v in r.items():
                if k in ('note', 'why', 'file', 'open') and n == 'order.csv' or k.endswith('of_the_study'):  # fmt: skip
                    continue
                m = no.search(
                    re.sub(r'motor N20\b|\bN20 (?=motor|size)', '', str(v))
                )  # a size of small motors, not a place
                if m:
                    bad.append(f'{n} line {i}: {m[1]} waits, but stands in the column {k}')
    return bad


def wired(P, X, B):
    """Every motor, rail and wire end of a working machine is there, and every wire ends at a device that is in place."""
    bad, E = [], lambda k: X[f'Electrical/{k}.csv']
    motors = {(r['drive'], r['motor_label']) for r in table('Electrical/drives.csv') if r['machine'] not in P.wait}
    here = [(r['drive'], r['motor_label']) for r in E('drives')]
    bad += [f'drives.csv: {b} on {a} is missing' for a, b in sorted(motors - set(here))]
    bad += [f'drives.csv: {b} on {a} is not in the list of the study' for a, b in sorted(set(here) - motors)]
    bad += [f'drives.csv: {a} stands there twice' for a, n in C.Counter(here).items() if n > 1]
    rails = {r['rail'] for r in table('Electrical/rails.csv') if owner(r['rail']) not in P.wait}
    got = {r['rail'] for r in E('rails')}
    bad += [f'rails.csv: {r} is missing or too many' for r in sorted(rails ^ got)]
    fed = {r['goes_to'][5:] for r in E('feeds') if r['goes_to'].startswith('rail ')}
    bad += [f'feeds.csv: nothing feeds the rail {r}' for r in sorted(got - fed)]
    ends = C.Counter(r['goes_to'] for r in E('cables'))
    for r in E('drives'):
        if ends[f"motor {r['motor_label']}"] != 1:
            bad.append(f"cables.csv: {ends['motor ' + r['motor_label']]} cables to the motor {r['motor_label']}")
    for r in E('feeds'):
        if r['goes_to'].startswith('rail ') and not any(c['goes_to'] == r['goes_to'] for c in E('cables')):
            bad.append(f"cables.csv: no cable to {r['goes_to']}")
    place = {(r['cabinet'], r['device']): r for r in E('layout')}
    for w in E('connections'):
        for k in ('from_device', 'to_device'):
            q = place.get((w['cabinet'], w[k]))
            if q and q['state'] != 'in place':
                bad.append(
                    f"connections.csv: wire {w['wire']} in {w['cabinet']} ends at {w[k]}, and this place is empty"
                )
    twice = [k for k, n in C.Counter((w['cabinet'], w['wire']) for w in E('connections')).items() if n > 1]
    bad += [f'connections.csv: two wires have the number {n} in {c}' for c, n in twice]
    wires = {(w['cabinet'], w[k]) for w in E('connections') for k in ('from_device', 'to_device')}
    for (c, d), r in place.items():
        if (
            r['state'] == 'in place'
            and r['kind'] in ('NDR-480', 'CL57E-4A', 'D4', 'A6-EC servo drive')
            and (c, d) not in wires
        ):
            bad.append(f'connections.csv: no wire to {d} in {c}')
    return bad


def counted(P, X, B):
    """The wires of the cabinets counted a second time, with the rule of cabinets.py that wired the whole line. Colours differ and stay out."""

    def bare(W):
        n = C.Counter()
        for k, v in W.items():
            n[k[:4]] += v
        return n

    ours = {
        r['drive'].partition('.')[0] for r in X['Electrical/drives.csv'] if r['board'] == 'D4'
    }  # cabinets.py knows only the bought drive: plugs() counts the wires of ours
    names = {f'{k} ' + r[c] for r in X['Electrical/drives.csv'] if r['drive'].partition('.')[0] in ours for k, c in (('motor', 'motor_label'), ('home switch', 'axis'))}  # fmt: skip
    others = ours | names | first_wire.spare_computers() | {'XB', 'XK'}
    theirs = lambda a, b, use: not {a, b} & others and 'own drives' not in use
    if not hasattr(B, 'second'):
        B.second = bare(first_wire.kinds([w for w in first_wire.by_rule(B.T) if theirs(w[1], w[3], w[7])], False))
    here = bare(first_wire.kinds([w for w in X['Electrical/connections.csv'] if theirs(w['from_device'], w['to_device'], w['use'])]))  # fmt: skip
    block = lambda k: 'F#' in k[1:3]  # with fresh numbers the fuses fill fewer blocks, here they keep their ways
    bad = [f'connections.csv: {here[k]} wires from {k[1]} to {k[2]} in {k[0]}, by the rule {B.second[k]}' for k in sorted(set(here) | set(B.second)) if here[k] != B.second[k] and not block(k)]  # fmt: skip
    # a supply has two clamps for its plus, so its third block hangs on the plus of the first one: go on from block to block
    plus = C.defaultdict(set)
    for w in X['Electrical/connections.csv']:
        if w['cabinet'] == 'power' and re.fullmatch(r'F\d+', w['to_device']) and w['to_terminal'] == '+':
            plus[w['from_device']].add(w['to_device'])
    fed = C.defaultdict(set)
    for s in [d for d in plus if re.match(r'G(:|\d)', d)]:
        go = [s]
        while go:
            for b in plus.get(go.pop(), ()):
                if s not in fed[b]:
                    fed[b].add(s)
                    go.append(b)
    for b, s in sorted({(r['block'], r['in_from']) for r in X['Electrical/terminals.csv']}):
        want = {'G9' if s == 'battery unit' else 'G:' + s}
        if not fed[b]:
            bad.append(f'connections.csv: no supply feeds the fuse block {b}')
        elif fed[b] != want:
            bad.append(
                f"connections.csv: {' and '.join(sorted(fed[b]))} feeds the fuse block {b}, terminals.csv says {s}"
            )
    return bad


def numbers(P, X, B):
    """The part numbers of the cells stand on the page or in the price table that they come from."""
    bad, small, seen = [], lambda s: re.sub(r'\s+', ' ', s).lower(), set()
    for r in X['order.csv']:
        t = first_order.number_of(r)
        if not t:
            continue
        seen.add((t['cell'], t['item']))
        if t['like'] or t['link'] or r['how'] in ('standard', 'made here', 'with another line'):
            continue
        for x in filter(None, re.split(r' \+ |, ', r['part_number'])):
            if small(x) not in small(r['specification'] + ' ' + r['source']):
                bad.append(f"order.csv {r['no']} {r['item']}: the number {x} stands on no page")
    return bad + [f'inputs/first_numbers.csv: nobody buys {i} of {c or "any cell"}' for c, i in {(t['cell'], t['item']) for t in table('inputs/first_numbers.csv')} - seen]  # fmt: skip


def loads(P, X, B):
    """No supply, fuse, phase or residual device carries too much."""
    bad, E = [], lambda k: X[f'Electrical/{k}.csv']
    limit = first_wire.fullest()
    limit = limit if isinstance(limit, (int, float)) else max(limit.values())
    W = C.Counter()
    for r in E('drives'):
        W[r['breaker']] += f(r['watts'])
    names = {r['circuit']: r for r in E('circuits')}
    for b, w in W.items():
        if b not in names:
            bad.append(f'circuits.csv: {b} feeds motors but has no circuit')
        elif names[b]['supply'].startswith('48 V 480') and w > limit + 0.5:
            bad.append(f'circuits.csv: {b} carries {w:.0f} W, the fullest supply of the study has {limit:.0f}')
        m = re.search(r'([\d.]+) W', names[b]['feeds']) if b in names else None
        if m and abs(f(m[1]) - w) > 1:
            bad.append(f'circuits.csv: {b} says {m[1]} W, its motors draw {w:.0f}')
    amps, leak, many = C.Counter(), C.Counter(), C.Counter()
    for r in E('circuits'):
        if r['phase'] in ('L1', 'L2', 'L3'):
            amps[r['phase']] += f(r['input_A'])
        if r['residual_device']:
            leak[r['residual_device']] += f(r['leakage_mA'])
            many[r['residual_device']] += 1
        m = re.search(r'[A-D](\d+)', r['breaker'])
        if m and f(r['input_A']) > int(m[1]):
            bad.append(f"circuits.csv: {r['circuit']} draws {r['input_A']} A behind {r['breaker']}")
    study = C.Counter()
    for r in table('Electrical/circuits.csv'):
        study[r['phase']] += f(r['input_A'])
    fair = max(study[k] for k in ('L1', 'L2', 'L3')) - min(study[k] for k in ('L1', 'L2', 'L3'))
    if set(amps) != {'L1', 'L2', 'L3'} or max(amps.values()) > max(study.values()) or max(amps.values()) - min(amps.values()) > max(fair, 5):  # fmt: skip
        bad.append(f'circuits.csv: the phases carry {dict(amps)}, in the study {dict(study)}')
    phase = C.defaultdict(set)
    for r in E('circuits'):
        phase[r['residual_device']].add(r['phase'])
    bad += [f'circuits.csv: {k} sits on {sorted(v)}' for k, v in phase.items() if k and len(v) > 1]
    for k in leak:
        if k and (leak[k] > LEAK + 1e-6 or many[k] > EACH_RCD):
            bad.append(f'circuits.csv: {k} has {many[k]} circuits with {leak[k]:g} mA')
    for r in E('feeds'):
        if f(r['load_A']) > f(r['protection_A']):
            bad.append(f"feeds.csv: {r['feed']} draws {r['load_A']} A behind a fuse of {r['protection_A']} A")
        if f(r['volts']) == 24 and f(r['drop_pct']) > DROP:
            bad.append(f"feeds.csv: {r['feed']} loses {r['drop_pct']} %")
    fuse = {r['feed']: r for r in E('terminals')}
    for r in E('feeds'):
        if (
            r['protection'] == 'blade fuse'
            and r['feed'] in fuse
            and f(fuse[r['feed']]['fuse_A']) != f(r['protection_A'])
        ):
            bad.append(f"terminals.csv: the fuse of {r['feed']} is not the one of feeds.csv")
    for r in E('phases'):
        if f(r['together_A']) > f(r['breaker_of_the_building_A']):
            bad.append(f"phases.csv: {r['phase']} carries {r['together_A']} A, the building gives {r['breaker_of_the_building_A']}")  # fmt: skip
    for r in E('cells'):
        m = re.search(r'\d+', r['breaker'])
        if m and f(r['full_A']) > int(m[0]):
            bad.append(f"cells.csv: {r['circuit']} draws {r['full_A']} A behind {r['breaker']}")
    way = [k for k, n in C.Counter((r['block'], r['number']) for r in E('terminals')).items() if n > 1]
    bad += [f'terminals.csv: two fuses in {b} {n}' for b, n in way]
    return bad


def frame(P, X, B):
    """The cells stand free, every hatch fits through the guard, and the guard has no opening for a place that waits."""
    bad = []
    for r in X['Frame/cells.csv']:
        if r['stands_in_the_way']:
            bad.append(f"cells.csv: {r['stands_in_the_way']} stands where the cell {r['cell']} does")
        if f(r['to_the_next_cell_mm']) < 10:
            bad.append(f"cells.csv: {r['cell']} is {r['to_the_next_cell_mm']} mm beside the next cell")
    if {r['cell'] for r in X['Frame/cells.csv']} != set(CELLS):
        bad.append('cells.csv: a cell is missing')
    for r in X['Frame/openings.csv']:
        if r['opens_to'].startswith('hall') and (not r['through'] or min(f(r[k]) for k in ('room_left', 'room_right', 'room_above')) < 0):  # fmt: skip
            bad.append(f"openings.csv: {r['cell']} {r['hatch']} does not fit through the guard")
        if r['opens_to'].startswith('aisle') and f(r['past_the_floor_mm']) > first_frame.REACH and f(r['room_before_mm']) < first_frame.STAND:  # fmt: skip
            bad.append(f"openings.csv: nobody reaches {r['cell']} {r['hatch']}")
    G = {r['opening']: r for r in X['Frame/guard.csv']}
    for r in table('inputs/guard_openings.csv'):
        g = G.get(r['id'])
        if not g or (g['in_the_first_line'] == 'make it') != (r['for'] in P.work or r['for'] in CELLS):
            bad.append(f"guard.csv: the opening {r['id']} for {r['for']} is not as the places need it")
    here = {r['place'] for r in X['Frame/places.csv'] if r['now'] == 'in place'}
    lost = {p for p in P.work if p != 'N02-D'} - here
    bad += [f'places.csv: {p} works, but its place is empty' for p in sorted(lost)]
    return bad


def days(P, X, B):
    """Nothing starts before its goods, its forerunners and its people are there, and cables and cabinets have their hours."""
    bad, T = [], {r['task']: r for r in X['Plan/before.csv']}
    for r in T.values():
        for a in filter(None, r['after'].split(', ')):
            if a not in T:
                bad.append(f"before.csv: {r['task']} waits for {a}, which nobody does")
            elif T[a]['end'] >= r['start']:
                bad.append(f"before.csv: {r['task']} starts on {r['start']}, {a} ends on {T[a]['end']}")
        if r['goods_here'] and r['goods_here'] >= r['start']:
            bad.append(f"before.csv: {r['task']} starts on {r['start']}, its goods come on {r['goods_here']}")
        if r['end'] < r['start'] or f(r['hours']) <= 0:
            bad.append(f"before.csv: {r['task']} has no time")
    for c in CELLS:
        for k in ('parts', 'build', 'wiring', 'proof'):
            if f'{c} {k}' not in T:
                bad.append(f'before.csv: no task "{c} {k}"')
    for t in ('Pallets', 'Spindle', 'Turned parts', 'Frame saw', 'Frame weld', 'Paint', 'Frame mill', 'Frame up', 'Guard', 'Building feed', 'Shop parts', 'Shops', 'Lay cables', 'Line feed'):  # fmt: skip
        if t not in T:
            bad.append(f'before.csv: nobody has hours for {t.lower()}')
    # the cells stand in the frame, and only the closed guard with its locks keeps people away from them
    for k, first in [('build', 'Frame up')] + [('proof', t) for t in ('Guard', 'Cabinet power', 'Building feed')]:
        for c in CELLS:
            a, b = T.get(first), T.get(f'{c} {k}')
            if a and b and a['end'] >= b['start']:
                bad.append(f"before.csv: {c} {k} starts on {b['start']}, before {first.lower()} is done on {a['end']}")
    start = next((r['date'] for r in X['order_dates.csv'] if r['what'] == 'The clock of the line starts'), '')
    want = [r['task'] for r in table('inputs/first_after.csv')]
    A = X['Plan/after.csv']
    if [r['task'] for r in A] != want or not want[0] == 'Safety':
        bad.append(f"after.csv: the work after the clock is {', '.join(r['task'] for r in A)}")
    for a, b in zip([dict(end=start), *A], A):
        if a['end'] >= b['start'] or b['end'] < b['start']:
            bad.append(f"after.csv: {b['task']} starts on {b['start']}, before {a['end']}")
    late = [r['task'] for r in T.values() if r['end'] >= start]
    bad += [f'before.csv: {t} is not done when the clock starts on {start}' for t in late]
    made = sum(not r['motor'].startswith('A6') for r in X['Electrical/drives.csv'])
    here, made_ = C.Counter(r['own_motor'] for r in X['Electrical/drives.csv']), {r['motor']: r for r in X['Making/own_motors.csv']}  # fmt: skip
    for k in ('M42', 'M42B', 'M57', 'M57B'):
        n = int(f(made_[k]['pieces'])) - int(f(made_[k]['for_the_cells'])) if k in made_ else 0
        if here[k] != n:
            bad.append(f'drives.csv: {here[k]} motors {k}, and the motor cell makes {n} for the machines')
    H_ = X['Plan/cable_hours.csv']
    if not H_ or int(f(H_[0]['pieces'])) != made or f(H_[0]['hours']) <= 0:
        bad.append(f'cable_hours.csv: {made} motor cables need their hours, finding F166')
    C_ = {r['cabinet']: r for r in X['Plan/cabinets.csv']}
    for c in {r['cabinet'] for r in X['Electrical/connections.csv']}:
        n = sum(w['cabinet'] == c for w in X['Electrical/connections.csv'])
        r = C_.get(c)
        if not r or f(r['hours']) <= 0 or not r['who'] or f'Cabinet {c}' not in T:
            bad.append(f'cabinets.csv: the cabinet {c} has no hours or nobody who does it, finding F167')
        elif int(f(r['wires_inside'])) + int(f(r['cores_from_outside'])) != n:
            bad.append(f'cabinets.csv: {c} has {n} wires in connections.csv')
    if 'Plan/crews.csv' in X:
        best = min(f(r['p95_days']) for r in X['Plan/crews.csv'])
        if best > 30:
            bad.append(f'crews.csv: no crew is done in 30 days, the best needs {best}')
    plugs = next((f(r['quantity']) for r in X['order.csv'] if r['item'].startswith('plug housing') and r['who'].startswith(f'{made} motor cables')), 0)  # fmt: skip
    if plugs < 2 * made:
        bad.append(f'order.csv: {plugs:g} plugs for {made} motor cables with two plugs each, finding F166')
    for r in X['order.csv']:
        if r['item'].startswith('D2MQ') and '-105' not in r['part_number']:
            bad.append(f"order.csv: {r['part_number']} has silver contacts, and an input sends 2.3 mA, finding F205")
    done = {r['place'] for r in X['Plan/line.csv']}
    lost = [m for m in P.work if m not in done and not any(r['place'].startswith(m) for r in X['Plan/line.csv'])]
    bad += [f'line.csv: nobody builds {m}' for m in lost]
    return bad


def own_metal(P, X, B):
    """Every linear unit and ground screw has its bar on the saw list, as long as its name says, and the order has the metal of the whole list."""
    bad, own, cut = [], X['Making/own_units.csv'], X['Making/units_cut.csv']
    units = C.Counter(f(r['long_mm']) for r in own if r['kind'] == 'linear unit')
    for part, more in (
        ('Base', 70),
        ('Way left', -16),
        ('Way right', -16),
        ('Screw', 24),
    ):  # mm longer than the name of the unit
        got = C.Counter()
        for r in cut:
            for n in re.findall(rf'(\d+) x LI\d+ {part}\b(?! \d)', r['for']):
                got[f(r['length_mm']) - more] += int(n)
        if got != units:
            bad.append(f"units_cut.csv: {part} for {dict(got)}, own_units.csv has {dict(units)}")
    flanges = sum(int(n) for r in cut for n in re.findall(rf'(\d+) x LI\d+ {first_make.FLANGE}\b', r['for']))
    at_end = sum(r['kind'] == 'linear unit' and r['motor'] == 'on the end' for r in own)
    if flanges != at_end:
        bad.append(f'units_cut.csv: {flanges} flanges for the motor, {at_end} units have it on the end')
    nuts = sum(int(f(r['pieces'])) for r in cut if 'own_nuts.pdf' in r['cut'])
    screws = sum(r['kind'] != 'linear unit' for r in own)
    if nuts != screws:
        bad.append(f'units_cut.csv: {nuts} blanks for nuts, {screws} ground screws')
    for r in own:
        if r['kind'] != 'linear unit' and not any(q['length_mm'] == say(f(r['long_mm']) + 2) and r['axis'] in q['for'] for q in cut):  # fmt: skip
            bad.append(f"units_cut.csv: no bar for the ground screw {r['axis']}")
    a = sum(f(r['kg']) for r in cut) * 1.03
    b = sum(f(r['quantity']) for r in X['order.csv'] if r['group'] == 'own units' and r['file'] == './Making/units_cut.csv')  # fmt: skip
    if abs(a - b) > 0.01 * a:
        bad.append(f'order.csv: {b:.1f} kg of metal for our own units, units_cut.csv needs {a:.1f}')
    return bad


def frame_pieces(X, parts):
    """The frame of the first line: as many pieces of each kind as frame_parts.csv keeps, steel on the order for exactly these, in one grade."""
    bad, n = [], C.Counter()
    study = {f"Frame_{r['no']}": r for r in table('Frame/parts.csv')}
    names = {f"Frame_{r['no']}": r['name'] for r in X['Frame/loose.csv']}
    for r in parts:
        if r['place'] == 'frame' and r['part'] in study:
            n[names.get(r['part']) or re.sub(r'\s+[\d.]+$', '', study[r['part']]['name']).strip()] += int(
                f(r['pieces'])
            )
        if not r['cut'] and first_make.METAL.search(r['material']):
            bad.append(f"parts.csv: nobody knows from which stock {r['part']} is cut")
    made = {
        names.get(k) or re.sub(r'\s+[\d.]+$', '', r['name']).strip() for k, r in study.items() if r['make'] == 'MAKE'
    }
    keep = {r['name']: int(f(r['stays'])) for r in X['Frame/frame_parts.csv'] if r['name'] in made}
    for k in sorted(set(n) | set(keep)):
        if n[k] != keep.get(k, 0):
            bad.append(f'parts.csv: {n[k]} x {k} are made, and frame_parts.csv keeps {keep.get(k, 0)}')
    # metal by weight: the price plan takes exactly these parts away
    kinds = {r['part'] for r in table('inputs/frame_users.csv')}
    gone, plan = C.Counter(), C.Counter()
    for r in X['Frame/loose.csv']:
        if r['name'] in kinds and r['first_line'] != 'stays':
            line, waste = first_order.metal(r['grade'], first_order.nums(r['size']))
            gone[line] += f(r['kg']) * waste
    for r in table('../planning/swaps.csv'):
        if r['step'] == TUNNEL:
            plan[r['name']] += f(r['pieces'])
    bad += [f'planning/swaps.csv takes {plan[k]:.1f} kg of {k} away for the frame, loose.csv leaves out {gone[k]:.1f}' for k in sorted({*gone, *plan}) if abs(gone[k] - plan[k]) > 0.5]  # fmt: skip
    need = C.defaultdict(list)
    for r in X['Making/frame_cuts.csv']:
        need[r['stock']] += [r] * int(f(r['pieces']))
    order = {r['item'].removeprefix('frame: '): r for r in X['order.csv'] if r['item'].startswith('frame: ')}
    bad += [f'order.csv: no line for the frame steel {k}' for k in need if k not in order]
    for k, r in order.items():
        L = need.get(k, [])
        if not r['what'].startswith(f'{len(L)} piece'):
            bad.append(f"order.csv: frame steel {k} is for \"{r['what']}\", and {len(L)} pieces are cut")
        if {q['grade'] for q in L} != {r['part_number']}:
            bad.append(f"order.csv: frame steel {k} is {r['part_number']}, its pieces ask for another grade")
        wide = [f(q['width_mm']) / 1000 if q['width_mm'] else 1 for q in L]
        least = sum(w * f(q['length_mm']) / 1000 for w, q in zip(wide, L))
        bar = 0 if r['unit'] == 'm2' else 8 if k.startswith(('SHS', 'RHS')) else 6
        if not least <= f(r['quantity']) + 0.006 or f(r['quantity']) > max(1.1 * least + 0.02, bar * lightframe.whole_bars([f(q['length_mm']) for q in L], bar * 1000) if bar else 0):  # fmt: skip
            bad.append(f"order.csv: {r['quantity']} {r['unit']} of frame steel {k}, and {least:.2f} are cut")
    return bad + [f"order.csv {r['item']}: its file is the cut list of the whole line" for r in X['order.csv'] if r['file'] in ('Parts/cut_list.csv', 'Frame/light_cuts.csv')]  # fmt: skip


def making(P, X, B):
    """The workshop makes every part of the machines that work, each from a piece of the cut list."""
    bad = []
    cut = {r['no']: r for n in ('cut_list', 'frame_cuts') for r in X[f'Making/{n}.csv']}
    study = {r['no']: r for n in ('Parts/cut_list.csv', 'Frame/light_cuts.csv') for r in table(n)}
    parts = X['Making/parts.csv']
    away = {
        r['no'] for r in X['Frame/loose.csv'] if r['first_line'] != 'stays'
    }  # sills, plates and posts under places that wait, and the tunnel over the aisle
    want = C.Counter()
    for r in study.values():
        for n in r['for'].split('; ') if 'for' in r else ():
            place, k, _ = trace(n)
            for_ = first_make.jig_of().get(n.split('/')[0].replace(' ', '_'), n.removeprefix('Frame '))
            if place not in P.wait and place != 'Winding' and for_ not in away:
                want[r['no']] += k * P.stations() // 32 if place == 'N02' else k
        for n in r['parts'].split() if 'parts' in r else ():
            want[r['no']] += int(n.partition('*')[2] or 1) if n.partition('*')[0] not in away else 0
    want = +want
    for no, r in cut.items():
        if no in study and [r[k] for k in r if k not in ('pieces', 'kg', 'for', 'parts')] != [study[no][k] for k in r if k not in ('pieces', 'kg', 'for', 'parts')]:  # fmt: skip
            bad.append(f'{no} is another piece in the cut list of the study')
    bad += frame_pieces(X, parts)
    for no in sorted(set(want) | set(cut)):
        if int(f(cut[no]['pieces'])) if no in cut else 0 != want[no]:
            if no not in cut or int(f(cut[no]['pieces'])) != want[no]:
                bad.append(f"cut_list.csv: {no} has {cut[no]['pieces'] if no in cut else 0} pieces, the machines need {want[no]}")  # fmt: skip
    pieces = C.Counter()
    for r in parts:
        for no in r['cut'].split():
            no, _, n = no.partition('*')
            pieces[no] += int(f(r['pieces'])) * int(n or 1)
            if no not in cut:
                bad.append(f"parts.csv: {r['part']} is sawn from {no}, which is not in the cut list")
    for no, r in cut.items():
        if pieces[no] != int(f(r['pieces'])):
            bad.append(f"parts.csv: {r['pieces']} pieces of {no} are sawn, but {pieces[no]} are used")
    here = {r['place']: r for r in X['Making/machines.csv']}
    M = {r['module'] for r in table('data/machines.csv')}
    for m in P.work:
        if m in M and m not in here:
            bad.append(f'machines.csv: {m} has no drawings here')
    for r in here.values():
        for k in ('drawings', 'light_parts', 'circuit', 'parts', 'screws', 'sequence'):
            bad += paths(X, f"machines.csv {r['place']}", r[k], k)
            if not r[k] and k != 'light_parts' and r['place'] != 'frame':
                bad.append(f"machines.csv: {r['place']} has no {k}")
    for r in {r['drawing']: r for r in parts}.values():
        bad += paths(X, f"parts.csv {r['part']}", r['drawing'], 'drawing')
    for r in X['Plan/before.csv']:
        bad += paths(X, f"before.csv {r['task']}", r['file'], 'file')
    for n, R in X.items():
        if any('.nc' in str(v).split('/')[-1].split(' ')[0][-4:] for r in R for v in r.values() if v):
            bad.append(f'{n}: names a milling program, and they are held back (F04)')
    by = {r['part']: r for r in parts}
    shop = {r['name']: r for r in X['Making/wire_shop.csv']}
    for r in table(first_make.WIRE):
        p, q = by.get(first_make.bare(r['part'])), shop.pop(r['part'], None)
        if bool(p) != bool(q):
            bad.append(f"wire_shop.csv: {r['part']} is {'forgotten' if p else 'for a place that waits'}")
        elif q and (q['pieces'] != p['pieces'] or q['material'] != p['material']):
            bad.append(f"wire_shop.csv: {r['part']} differs from parts.csv")
        if p and (r['metal'] == 'steel') != bool(
            first_make.METAL.match(p['material']) and not p['material'].startswith('EN AW')
        ):
            bad.append(f"{first_make.WIRE}: {r['part']} is {r['metal']}, parts.csv says {p['material']}")
        if q and q['made_by'] == 'shop with a wire' and not first_make.METAL.match(q['material']):
            bad.append(f"wire_shop.csv: {r['part']} is {q['material']}, no wire cuts that")
    bad += [f'wire_shop.csv: nobody asked for {n}' for n in shop]
    left = {(r['programs'], r['name']): r for r in X['Making/used_mill.csv']}
    for r in table(first_make.LEFT):
        p, q = by.get(first_make.bare(r['part'])), left.pop((r['source'], r['part']), None)
        if r['who'] == 'a shop with a wire':
            if q:
                bad.append(f"used_mill.csv: {r['part']} is for a wire")
        elif bool(p) != bool(q):
            bad.append(f"used_mill.csv: {r['part']} is {'forgotten' if p else 'for a place that waits'}")
        elif q and (q['pieces'] != p['pieces'] or q['why'] != r['why'] or not q['held']):
            bad.append(f"used_mill.csv: {r['part']} differs from {first_make.LEFT}")
        elif q and not q['made_by'].startswith('a shop') and not f(q['mill_h']):
            bad.append(f"used_mill.csv: nobody knows how long {r['part']} takes")
    bad += [f'used_mill.csv: nobody asked for {n}' for _, n in left]
    axes = {r['axis'] for r in X['Making/own_units.csv']}
    for r in table('Linear/data/bill.csv'):
        w = owner(r['axis'].split('/')[0])
        if w not in P.wait and r['axis'] not in axes:
            bad.append(f"own_units.csv: {r['axis']} is missing")
    return bad


def trialled(P, X, B):
    """The pieces of the trials come first, and what a cell needs besides is ordered when its trials have passed, unless the owner says otherwise."""
    bad, first = [], buying.dates()['first_order']
    T = {r['trial']: r for r in X['Plan/trials.csv']}
    plan = {r['trial']: r for r in table('inputs/first_trials.csv')}
    known = [r['id'] for r in table('../planning/trials.csv') if r['id'][0] == 'P' and 12 <= int(r['id'][1:]) <= 33]
    bad += [f'inputs/first_trials.csv: nobody says when {t} is made' for t in known if t not in plan]
    bad += [f'trials.csv: {t} is missing' for t in plan if t not in T]
    task = {r['task']: r for r in X['Plan/before.csv']}
    order = {r['no']: r for r in X['order.csv']}
    here = C.defaultdict(list)
    for r in X['trial_order.csv']:
        o = order.get(r['line_of_order'])
        if not o or o['item'] != r['item'] or o['trial'] != r['trials'] or f(o['first_pieces']) != f(r['pieces']):
            bad.append(f"trial_order.csv: {r['item']} is not line {r['line_of_order']} of order.csv")
        if f(r['pieces']) <= 0 or r['supplier'] and r['order_on'] != first:
            bad.append(f"trial_order.csv: {r['pieces']} x {r['item']} on {r['order_on'] or 'no day'}")
        for t in r['trials'].split():
            here[t].append(r)
    lost = {o['no'] for o in order.values() if o['trial']} - {r['line_of_order'] for r in X['trial_order.csv']}
    bad += [f"trial_order.csv: {order[k]['item']} for {order[k]['trial']} is missing" for k in sorted(lost)]
    for r in table('inputs/trial_parts.csv'):
        if r['trial'][0] == 'P' and not any(
            re.fullmatch(r['match'], x['item'].split(': ')[0]) for x in here[r['trial']]
        ):
            bad.append(f"inputs/trial_parts.csv: {r['trial']} finds no {r['match']} in {r['group']}")
    bad += [f"trial_order.csv: {r['trial']} lost {r['item']}" for r in table('inputs/trial_pieces.csv') if not any(x['item'] == r['item'] for x in here[r['trial']])]  # fmt: skip
    for t, r in plan.items():
        run = task.get(t)
        if r['when'] != 'before the cells':
            continue
        if not run or T.get(t, run).get('start') != run['start']:
            bad.append(f'before.csv: nobody makes the trial {t}')
            continue
        late = [x['item'] for x in here[t] if x['arrives'] and x['arrives'] >= run['start']]
        bad += [f"before.csv: {t} starts on {run['start']}, before {i} is here" for i in late]
    for c in CELLS:
        if not any(r['cell'] == c and r['holds_back'] for r in plan.values()):
            bad.append(f'inputs/first_trials.csv: no trial stands before the cell {c}')
    fast = first_order.cells_first()
    for r in order.values():
        w = first_order.waits_for(r)
        if not w or not r['order_on'] or 'P' in r['trial'] and f(r['first_pieces']) >= f(r['quantity']):
            continue
        end = max(task[t]['end'] for t in w if t in task)
        if not fast and r['order_on'] <= end:
            bad.append(f"order.csv {r['no']} {r['item']}: is ordered on {r['order_on']}, its trials end on {end}")
        if fast and r['order_on'] > buying.dates()['second_order'] and 'T' not in r['trial']:
            bad.append(
                f"order.csv {r['no']} {r['item']}: waits until {r['order_on']}, but the cells do not wait for trials"
            )
    return bad


RULES = (
    money,
    own_metal,
    as_written,
    buyable,
    numbers,
    complete,
    nobody_who_waits,
    wired,
    counted,
    first_plugs.plugs,
    first_ring.ring,
    first_ring.modules,
    loads,
    frame,
    days,
    making,
    trialled,
)


def errors(P, X, B):
    return [b for r in RULES for b in r(P, X, B)]


# ---------------------------------------------------------------- an option more


def same(r, *skip):
    return tuple((k, v) for k, v in sorted(r.items()) if k not in skip)


def grown(P, X, X2, B, B2):
    """X2 has the options of B2.P more than X. It must grow by what they need, and nothing that is there may change its number."""
    bad, new = [], sorted(set(B2.P.extra) - set(P.extra))
    for k, key in (('drives', 'drive'), ('rails', 'rail'), ('terminals', 'feed')):
        a = {r[key]: r for r in X[f'Electrical/{k}.csv']}
        b = {r[key]: r for r in X2[f'Electrical/{k}.csv']}
        lost = [n for n in a if n not in b or k == 'drives' and a[n]['breaker'] != b[n]['breaker'] or k == 'terminals' and (a[n]['block'], a[n]['number']) != (b[n]['block'], b[n]['number'])]  # fmt: skip
        bad += [f'{k}.csv: {n} changes when {new} come' for n in lost]
        if k != 'terminals':
            want = {r[key] for r in table(f'Electrical/{k}.csv') if (r.get('machine') or owner(r['rail'])) in new}
            if set(b) - set(a) != want:
                bad.append(f'{k}.csv: {sorted((set(b) - set(a)) ^ want)[:4]} is too much or too little for {new}')
    w = lambda Y: {(r['cabinet'], r['wire']): (r['from_device'], r['from_terminal'], r['to_device'], r['to_terminal']) for r in Y['Electrical/connections.csv'] if not r['changed']}  # fmt: skip
    a, b = w(X), w(X2)
    moved = [k for k in a if k in b and a[k] != b[k]]
    bad += [f'connections.csv: wire {k} goes elsewhere when {new} come' for k in moved]
    # the order: every line grows by what the lists of these machines say, or by a line that depends on the number of them
    opt = {re.search(r'\((\S+)\)$', r['what'])[1]: f(r['change_USD']) for r in table('../planning/price_plan.csv') if r['state'] == 'option'}  # fmt: skip
    D = first_order.savings('D4')
    own = f(D['d4.first_factory_USD']['value']) / f(D['boards.all']['value'])
    line = next(r for r in first_order.cost_lines() if r['name'] == 'CL57E-4A')
    q = lambda Y: sum(f(r['quantity']) for r in Y['order.csv'] if r['item'] == 'CL57E-4A')
    more = (q(X2) - q(X)) * (f(line['each_USD']) - own) * first_order.READY  # the plan counts own drives in the end
    more += sum(B2.other[n] for n in new)  # and our own sensors, also where they have no holder
    got = B2.planned() - B.planned()
    if abs(got - sum(opt[n] for n in new) - more) > 1.5 * len(new):
        bad.append(f'the options {new} cost US${got:.0f}, the plan says {sum(opt[n] for n in new):.0f} and {more:.0f} for bought drives and sensors')  # fmt: skip
    have, now = bought(X), bought(X2)
    L = first_order.cost_lines()
    for n in new:
        for i, l in enumerate(L):
            if l['group'] == 'order' and B2.U[i].get(n, 0) >= 1 and now[l['name']] <= have[l['name']] and not any(c['item'] == l['name'] and c['pieces'] < 0 and c['step'] not in ('waits', 'options', *first_order.CORRECT) for c in B2.changes):  # fmt: skip
                bad.append(f"order.csv: {n} needs {l['name']}, but the line does not grow")
        for k in (
            'Making/parts.csv',
            'Electrical/cables.csv',
            'Frame/places.csv',
            'Plan/line.csv',
            'Making/machines.csv',
        ):
            c = {'Electrical/cables.csv': 'machine'}.get(k, 'place')
            if k != 'Electrical/cables.csv' and not any(r[c] == n for r in X2[k]) or k == 'Electrical/cables.csv' and any(r['machine'] == n for r in X2['Electrical/drives.csv']) and not any(r[c] == n for r in X2[k]):  # fmt: skip
                bad.append(f'{k}: nothing for the option {n}')
    old = {r['part'] for r in X['Making/parts.csv']}
    extra = {r['place'] for r in X2['Making/parts.csv'] if r['part'] not in old}
    if extra - set(new):
        bad.append(f'parts.csv: parts for {sorted(extra - set(new))} although only {new} come')
    return bad


# ---------------------------------------------------------------- planted faults


def plant(P, X, B, build):
    """(how many faults, which ones nobody noticed)"""
    if errors(P, X, B):
        return 1, ['the lists are not clean, so planted faults prove nothing: ' + errors(P, X, B)[0]]
    E = 'Electrical/'

    def row(Y, name, **k):
        return next(r for r in Y[name] if all(re.search(v, r[c]) for c, v in k.items()))

    def drop(Y, name, **k):
        Y[name].remove(row(Y, name, **k))

    def put(Y, name, change, **k):
        row(Y, name, **k).update(change)

    waiting = next(p for p in P.options if p in P.wait) if any(p in P.wait for p in P.options) else sorted(P.wait)[0]
    d0 = X[E + 'drives.csv'][0]
    taken = {
        r['item']
        for r in X['changes.csv']
        if f(r['pieces']) < 0 and not re.search('places wait|options that', r['step'])
    }
    chosen = {r['part_number'] for r in table('Parts/choice.csv') if r['machine'] in P.work}
    T0 = {r['task']: r for r in X['Plan/before.csv']}
    sensor = next(r['item'] for r in X['order.csv'] if r['item'] in chosen - taken and f(r['quantity']) > 2)
    # every hatch opens to the aisle today, so the faults turn one round to the hall
    hall = X['Frame/openings.csv'][0]
    out = dict(opens_to='hall, through the guard', through='yes', room_left='40', room_right='40', room_above='40')
    F = [
        ('a line of the order is lost', lambda Y: drop(Y, 'order.csv', item=f'^{re.escape(sensor)}$')),
        ('one sensor too few', lambda Y: put(Y, 'order.csv', dict(quantity='1'), item=f'^{re.escape(sensor)}$')),
        ('half a piece', lambda Y: put(Y, 'order.csv', dict(quantity='3.5'), how='^catalogue')),
        (
            'the small switch with silver contacts',
            lambda Y: put(Y, 'order.csv', dict(part_number='D2MQ-1'), item='^D2MQ'),
        ),
        ('a part number is gone', lambda Y: put(Y, 'order.csv', dict(part_number=''), how='^catalogue')),
        ('a page is gone', lambda Y: put(Y, 'order.csv', dict(source=''), how='^catalogue')),
        ('a page that nobody has opened', lambda Y: put(Y, 'order.csv', dict(source='https://example.com/part'), how='^catalogue')),  # fmt: skip
        ('nobody uses a line', lambda Y: put(Y, 'order.csv', dict(who=''), how='^catalogue', in_the_plan='yes')),
        ('a drawing that is not there', lambda Y: put(Y, 'order.csv', dict(file='Stages/nowhere.pdf'), how='^list')),
        ('nobody says that a line comes too late', lambda Y: put(Y, 'order.csv', dict(order_on='2027-12-01', open='ask: do you have it in stock?'), how='^catalogue')),  # fmt: skip
        ('a line is ordered too late', lambda Y: put(Y, 'order.csv', dict(order_on='2027-12-01'), how='^catalogue')),
        ('a wrong price', lambda Y: put(Y, 'order.csv', dict(line_USD='9999'), how='^catalogue', line_USD=r'^\d{2,}')),
        ('a line costs more than the sum knows', lambda Y: put(Y, 'order.csv', dict(with_freight_and_reserve_USD='9999'), how='^catalogue')),  # fmt: skip
        ('a step differs from the plan', lambda Y: put(Y, 'price.csv', dict(here_USD='5000', difference_USD='1292'), step='^Motor cell')),  # fmt: skip
        ('a correction without its lines', lambda Y: [Y['changes.csv'].remove(r) for r in list(Y['changes.csv']) if r['step'].startswith('correction: small')]),  # fmt: skip
        ('a machine that waits is in the order', lambda Y: put(Y, 'order.csv', dict(who=f'{waiting} 1'), how='^catalogue')),  # fmt: skip
        ('a machine that waits gets a cable', lambda Y: put(Y, E + 'cables.csv', dict(machine=waiting))),
        ('a machine that waits is built', lambda Y: put(Y, 'Plan/line.csv', dict(place=waiting))),
        ('a part for a machine that waits', lambda Y: put(Y, 'Making/parts.csv', dict(place=waiting), place='^N')),
        ('a motor is lost', lambda Y: Y[E + 'drives.csv'].pop()),
        ('a motor without a cable', lambda Y: drop(Y, E + 'cables.csv', goes_to='^motor ')),
        ('a rail without a feed', lambda Y: [Y[E + 'feeds.csv'].remove(r) for r in list(Y[E + 'feeds.csv']) if r['goes_to'] == 'rail N07']),  # fmt: skip
        ('a rail is lost', lambda Y: drop(Y, E + 'rails.csv', rail='^N11$')),
        ('a wire ends at an empty place', lambda Y: put(Y, E + 'connections.csv', dict(to_device=row(Y, E + 'layout.csv', cabinet='^D1$', state='^(?!in place)')['device']), cabinet='^D1$')),  # fmt: skip
        ('a wire is lost', lambda Y: drop(Y, E + 'connections.csv', cabinet='^D2', from_device='^D2-0')),
        ('a fuse block without a supply', lambda Y: [Y[E + 'connections.csv'].remove(w) for w in list(Y[E + 'connections.csv']) if 'F3' in (w['from_device'], w['to_device'])]),  # fmt: skip
        ('the third fuse block of a supply hangs on nothing', lambda Y: Y[E + 'connections.csv'].remove(row(Y, E + 'connections.csv', from_device=r'^F\d+$', to_device=r'^F\d+$', to_terminal=r'^\+$'))),  # fmt: skip
        ('the third fuse block hangs on the block of another supply', lambda Y: put(Y, E + 'connections.csv', dict(from_device='F1'), from_device=r'^F\d+$', to_device=r'^F\d+$', to_terminal=r'^\+$')),  # fmt: skip
        ('a part number that no page knows', lambda Y: put(Y, 'order.csv', dict(part_number='XX-99'), group='^cell', how='^catalogue', item='^bearing')),  # fmt: skip
        ('two wires with one number', lambda Y: Y[E + 'connections.csv'].append(dict(Y[E + 'connections.csv'][5]))),
        ('a motor of ours at the wrong place in the drive list', lambda Y: next(r for r in Y[E + 'drives.csv'] if r['own_motor'] == 'M42').update(own_motor='M42B')),  # fmt: skip
        ('all motors on one supply', lambda Y: [r.update(breaker=d0['breaker']) for r in Y[E + 'drives.csv']]),
        ('a fuse that is too small', lambda Y: put(Y, E + 'feeds.csv', dict(load_A='9'), protection='blade')),
        ('a fuse of another size in the terminal', lambda Y: put(Y, E + 'terminals.csv', dict(fuse_A='25'))),
        ('a cable that is too thin', lambda Y: put(Y, E + 'feeds.csv', dict(drop_pct='11'), volts='^24')),
        ('all circuits on one phase', lambda Y: [r.update(phase='L1') for r in Y[E + 'circuits.csv']]),
        ('one residual device for everything', lambda Y: [r.update(residual_device='R1') for r in Y[E + 'circuits.csv'] if r['phase'] == 'L1']),  # fmt: skip
        ('a breaker that is too small', lambda Y: put(Y, E + 'circuits.csv', dict(input_A='14'), breaker='^C10')),
        ('line and cells are too much for the building', lambda Y: put(Y, E + 'phases.csv', dict(together_A='41'))),
        (
            'a bar of the tunnel is made for nobody',
            lambda Y: put(Y, 'Frame/loose.csv', dict(first_line='stays'), no='^170$'),
        ),
        (
            'the price leaves out more steel than the frame',
            lambda Y: put(Y, 'Frame/loose.csv', dict(kg='3'), no='^169$'),
        ),
        ('a machine stands where a cell does', lambda Y: put(Y, 'Frame/cells.csv', dict(stands_in_the_way='N19'))),
        ('a hatch does not fit through the guard', lambda Y: put(Y, 'Frame/openings.csv', out | dict(room_left='-3'), hatch='^' + re.escape(hall['hatch']), cell=hall['cell'])),  # fmt: skip
        (
            'a hatch that nobody reaches',
            lambda Y: put(
                Y,
                'Frame/openings.csv',
                dict(past_the_floor_mm='748', room_before_mm='350'),
                cell='^Lathe',
                hatch='^Hatch 2$',
            ),
        ),
        ('a hatch without a way through the guard', lambda Y: put(Y, 'Frame/openings.csv', out | dict(through=''), hatch='^' + re.escape(hall['hatch']), cell=hall['cell'])),  # fmt: skip
        ('the mouth of the mill cell is left out', lambda Y: put(Y, 'Frame/guard.csv', dict(in_the_first_line='leave it out'), made_for='^Mill')),  # fmt: skip
        ('a part that only a wire cuts is forgotten', lambda Y: Y['Making/wire_shop.csv'].pop(3)),
        ('a part that the cell leaves is forgotten', lambda Y: Y['Making/used_mill.csv'].pop(3)),
        (
            'a part of the used mill without hours',
            lambda Y: put(Y, 'Making/used_mill.csv', dict(mill_h='0.00'), made_by='^first'),
        ),
        ('a part leaves the cell for another reason', lambda Y: put(Y, 'Making/used_mill.csv', dict(why='corner'), made_by='^second')),  # fmt: skip
        ('a plastic part goes to the wire', lambda Y: put(Y, 'Making/wire_shop.csv', dict(made_by='shop with a wire'), made_by='^mill cell')),  # fmt: skip
        ('a part for the shop has another number of pieces', lambda Y: put(Y, 'Making/wire_shop.csv', dict(pieces='977'), pieces='.')),  # fmt: skip
        ('the frame is put up after the first cell', lambda Y: put(Y, 'Plan/before.csv', dict(start='2029-01-08', end='2029-01-12'), task='^Frame up$')),  # fmt: skip
        (
            'parts of a motor are one lump again',
            lambda Y: put(Y, 'order.csv', dict(item='material for our own motor M42'), item='ball bearing 625ZZ'),
        ),
        (
            'the resin comes from the metal merchant',
            lambda Y: put(Y, 'order.csv', dict(maker='metal merchant'), item='epoxy resin with its hardener'),
        ),
        (
            'a sensor of a cell stands in no list with a price',
            lambda Y: drop(Y, 'order.csv', item='pressure switch 0 to 10 bar with contact'),
        ),
        (
            'a base of our own unit is cut for another length',
            lambda Y: put(Y, 'Making/units_cut.csv', dict(length_mm='300'), **{'for': 'LI001 Base'}),
        ),
        ('no bar for a ground screw', lambda Y: drop(Y, 'Making/units_cut.csv', **{'for': 'S03 '})),
        (
            'units without the flange of their motor',
            lambda Y: drop(Y, 'Making/units_cut.csv', **{'for': 'Motor flange'}),
        ),
        ('ground screws without their nuts', lambda Y: drop(Y, 'Making/units_cut.csv', **{'for': 'nut of '})),
        ('the steel of our own units is not ordered', lambda Y: drop(Y, 'order.csv', item='S275JR, flat 8 x 60')),
        ('a cell runs before the guard is closed', lambda Y: put(Y, 'Plan/before.csv', dict(start=T0['Motors proof']['start'], end=T0['Motors proof']['end']), task='^Guard$')),  # fmt: skip
        ('nobody paints the steel', lambda Y: drop(Y, 'Plan/before.csv', task='^Paint$')),
        ('parts go to the anodiser when the clock runs', lambda Y: put(Y, 'Plan/before.csv', dict(end='2029-01-12'), task='^Shops$')),  # fmt: skip
        ('nobody lays the cables', lambda Y: drop(Y, 'Plan/before.csv', task='^Lay cables$')),
        ('a cell runs before the electrician has measured its feed', lambda Y: put(Y, 'Plan/before.csv', dict(start=T0['Motors proof']['start'], end=T0['Motors proof']['end']), task='^Building feed$')),  # fmt: skip
        ('the line runs for two days before its safety is signed', lambda Y: put(Y, 'Plan/after.csv', dict(start='2029-01-08', end='2029-01-12'), task='^Safety$')),  # fmt: skip
        ('nobody closes the guard', lambda Y: drop(Y, 'Plan/before.csv', task='^Guard$')),
        ('no hours for the pallets of the mill cell', lambda Y: drop(Y, 'Plan/before.csv', task='^Pallets$')),
        ('the own spindle goes into the cell without its run in the box', lambda Y: drop(Y, 'Plan/before.csv', task='^Spindle$')),  # fmt: skip
        ('nobody turns the parts that the lathe cell leaves', lambda Y: drop(Y, 'Plan/before.csv', task='^Turned parts$')),  # fmt: skip
        ('nobody pays for the grinding of a spindle', lambda Y: drop(Y, 'order.csv', item='^Work spindle: grinding')),
        ('a shop is paid for a part that we make', lambda Y: put(Y, 'order.csv', dict(item='Bed plate: grinding'), item='^Wheel shaft: grinding')),  # fmt: skip
        ('nothing turns what the lathe cell cannot', lambda Y: drop(Y, 'order.csv', item='^Bench lathe')),
        ('a used lathe although the lathe cell is here', lambda Y: put(Y, 'order.csv', dict(item='Used lathe'), group='^workshop')),  # fmt: skip
        ('a cell is built before its motors are made', lambda Y: put(Y, 'Plan/before.csv', dict(start='2027-02-01'), task='^Mill build')),  # fmt: skip
        ('a cell is ordered before its trials', lambda Y: put(Y, 'order.csv', dict(order_on='2027-01-11'), group='^cell Mill', order_on='^2027-0[2-9]')),  # fmt: skip
        ('the wires of a cell are ordered before its trials', lambda Y: put(Y, 'order.csv', dict(order_on='2027-01-11'), group='^wiring', who='^Gauge', order_on='^2027-0[2-9]')),  # fmt: skip
        ('a trial without its pieces', lambda Y: [Y['trial_order.csv'].remove(r) for r in list(Y['trial_order.csv']) if r['trials'] == 'P24']),  # fmt: skip
        ('a trial starts before its pieces are here', lambda Y: [put(Y, k, dict(start='2027-01-05'), **{c: '^P12$'}) for k, c in (('Plan/before.csv', 'task'), ('Plan/trials.csv', 'trial'))]),  # fmt: skip
        ('nobody makes a trial', lambda Y: drop(Y, 'Plan/before.csv', task='^P25$')),
        ('a trial gets too few pieces', lambda Y: put(Y, 'trial_order.csv', dict(pieces='0.5'), trials='P16')),
        ('a piece of a trial is ordered too late', lambda Y: put(Y, 'trial_order.csv', dict(order_on='2027-02-22'), trials='P13', supplier='.')),  # fmt: skip
        ('no hours for a cabinet', lambda Y: drop(Y, 'Plan/cabinets.csv', cabinet='^D2')),
        ('no hours for the motor cables', lambda Y: put(Y, 'Plan/cable_hours.csv', dict(pieces='0', hours='0'))),
        ('no plugs for the motor cables', lambda Y: drop(Y, 'order.csv', item='^plug housing.*motor end')),
        ('nobody builds a machine', lambda Y: [Y['Plan/line.csv'].remove(r) for r in list(Y['Plan/line.csv']) if r['place'] == 'N11']),  # fmt: skip
        ('too few pieces are sawn', lambda Y: put(Y, 'Making/cut_list.csv', dict(pieces='1'), pieces=r'^\d\d+')),
        ('a piece for nobody', lambda Y: Y['Making/cut_list.csv'].append(dict(Y['Making/cut_list.csv'][0], no='C9999'))),  # fmt: skip
        ('all bed sills are sawn, also those that carry nobody', lambda Y: put(Y, 'Making/frame_cuts.csv', dict(pieces='132'), stock='^RHS 75x50x3')),  # fmt: skip
        ('a nest plate that nobody stands on', lambda Y: Y['Making/parts.csv'].append(dict(row(Y, 'Making/parts.csv', cut='^FC008$'), part='Frame_187'))),  # fmt: skip
        ('the floor slab is a part to make', lambda Y: Y['Making/parts.csv'].append(dict(row(Y, 'Making/parts.csv', cut='^FC008$'), part='Frame_829', cut='', material='S275JR'))),  # fmt: skip
        ('a tube of the frame without its length', lambda Y: put(Y, 'Making/parts.csv', dict(cut=''), cut='^FC')),
        ('the order counts the sills of the whole line', lambda Y: put(Y, 'order.csv', dict(what='132 pieces, 8 bars of 8 m'), item='^frame: RHS 75')),  # fmt: skip
        ('too little sheet for the nests', lambda Y: put(Y, 'order.csv', dict(quantity='0.8'), item='^frame: sheet 5')),
        ('frame steel of another grade', lambda Y: put(Y, 'order.csv', dict(part_number='EN 10025-2 S235JR'), item='^frame: sheet 2')),  # fmt: skip
        ('the order points to the cut list of the whole line', lambda Y: put(Y, 'order.csv', dict(file='Parts/cut_list.csv'), item='^S275JR$')),  # fmt: skip
        ('a piece in another thickness', lambda Y: put(Y, 'Making/cut_list.csv', dict(thickness_or_diameter_mm='77'), form='^sheet')),  # fmt: skip
        ('drawings of a machine are lost', lambda Y: drop(Y, 'Making/machines.csv', place='^N07$')),
        ('a sequence that is not there', lambda Y: put(Y, 'Making/machines.csv', dict(sequence='Machines/N07/nowhere.csv'), place='^N07$')),  # fmt: skip
        ('a milling program by its file', lambda Y: put(Y, 'Making/parts.csv', dict(programs='001_zn.nc'), programs='.')),  # fmt: skip
        ('an axis of our own is lost', lambda Y: Y['Making/own_units.csv'].pop()),
        *first_plugs.faults(put, drop),
        *first_ring.faults(put, drop),
    ]
    blind = []
    for name, fault in F:
        Y = copy.deepcopy(X)
        fault(Y)
        if not errors(P, Y, B):
            blind.append(name)
    # the switch of the owner the other way round: these lists must be wrong then, and those that are made with it must be clean
    way = first_order.cells_first
    first_order.cells_first = lambda fast=not way(): fast
    try:
        n = len(F) + 2
        if not errors(P, X, B):
            blind.append('the switch for the trials is turned, and the old dates stay')
        from firstline import back, text

        Z, B3, _, _ = build(P, days=False)
        bad = [b for b in errors(P, {k: back(text(v)) for k, v in Z.items()}, B3)]
        if bad:
            blind.append(f'the lists with the switch the other way are not clean: {bad[0]}')
    finally:
        first_order.cells_first = way
    # an option more, and three faults in that
    free = [p for p in P.options if p in P.wait]
    if free:
        P2 = Places((*P.extra, *free[-2:]))
        Z, B2, _, _ = build(P2, days=False)
        X2 = {k: back(text(v)) for k, v in Z.items()}
        bad = grown(P, X, X2, B, B2) + errors(P2, X2, B2)
        if bad:
            blind.append(f'the lists with {P2.extra} are not clean: {bad[0]}')
        name = free[-1]
        stranger = next(m for m in sorted(P2.wait) if m not in P.options)
        for t, fault in (
            ('the option gets no motor', lambda Y: [Y[E + 'drives.csv'].remove(r) for r in list(Y[E + 'drives.csv']) if r['machine'] == name]),  # fmt: skip
            ('an old drive changes its number', lambda Y: put(Y, E + 'drives.csv', dict(drive='D9-99.1'))),
            ('a fuse moves to another way', lambda Y: put(Y, E + 'terminals.csv', dict(number='99'))),
            ('parts for a machine that nobody asked for', lambda Y: Y['Making/parts.csv'].append(dict(Y['Making/parts.csv'][-1], part=stranger + '_001', place=stranger))),  # fmt: skip
        ):
            Y = copy.deepcopy(X2)
            fault(Y)
            n += 1
            if not grown(P, X, Y, B, B2):
                blind.append(t)
    return n, blind
