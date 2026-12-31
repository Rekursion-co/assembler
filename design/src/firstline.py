"""The lists of the first line: orders, cabinets, guard, days and workshop for the places that work. Writes design/FirstLine.

    python design/src/firstline.py                                            writes design/FirstLine
    python design/src/firstline.py --with E-Storage,L-Recovery-bench --out X  the same lists with two options, in the folder X
    python design/src/firstline.py --check                                    are the files up to date, and does every rule of first_check.py hold?
    python design/src/firstline.py --links                                    opens every page of a shop that nobody has opened yet, once, and writes design/inputs/first_links.csv
    python design/src/firstline.py --test                                     plants faults in the lists, and each has to be noticed

The places come from planning/first_line.csv, everything else from the lists of the whole line. Nothing is typed in here twice.
"""

import collections as C
import csv
import datetime as dt
import io
import os
import pathlib
import re
import sys
import tempfile

import first_cabinet
import first_check
import first_days
import first_frame
import first_make
import first_order
import first_wire
from first_places import CELLS, H, Places, f, say, table, there

HOME = H / 'FirstLine'
DRAWN = tuple(c + '.pdf' for c in first_cabinet.CABS)
NOW = '../planning/price_plan.csv'
STEPS = {  # step of first_order.py -> how its row in planning/price_plan.csv begins
    'all': 'Everything bought',
    'waits': 'places wait',
    'options': 'options that only',
    'motors': 'Motor cell, and',
    'mill': 'Mill cell',
    'gauge': 'Gauge cell',
    'lathe': 'Lathe cell',
    'wiring': 'Cabinets, wires and safety circuit of the four cells',
    'R1': 'Rail boards R1',
    'D4': 'Step drives D4 where',
    'sensors': 'Our own sensors',
}


def plan_rows():
    P = [r for r in table(NOW) if r['state'] == 'planned']
    out = C.OrderedDict()
    for k, t in STEPS.items():
        out[k] = next(r for r in P if t in r['what'])
    for r in P:
        if r not in out.values():
            out['swap: ' + r['what']] = r
    return out


def price(B):
    """Step by step beside planning/price_plan.csv, then what the plan does not see."""
    out, plan = [], plan_rows()
    count = C.Counter(c['step'] for c in B.changes)
    a = b = 0.0
    if B.P.extra:
        base = first_order.order(Places(), first_wire.design(Places()))
    for k, r in plan.items():
        here, there_ = B.total(k), f(r['change_USD'])
        a, b = a + there_, b + here
        out.append(dict(kind='step of the plan', step=r['what'], plan_USD=round(there_), here_USD=round(here, 2), difference_USD=round(here - there_, 2), lines_changed=count[k], why=''))  # fmt: skip
        if B.P.extra:
            out[-1]['why'] = f'the plan stands for the line without options, there this step is {base.total(k):.2f}'
    a = f(
        [r for r in table(NOW) if r['state'] == 'planned'][-1]['line_USD']
    )  # the steps are rounded to dollars, their sum is not
    out.append(dict(kind='sum', step='The plan: planning/price_plan.csv', plan_USD=round(a), here_USD=round(b, 2), difference_USD=round(b - a, 2), lines_changed='', why='' if not B.P.extra else 'the options: ' + ', '.join(B.P.extra)))  # fmt: skip
    for k, t in first_order.CORRECT.items():
        out.append(dict(kind='correction', step=t[0].upper() + t[1:], plan_USD='', here_USD=round(B.total(k), 2), difference_USD=round(B.total(k), 2), lines_changed=count[k], why='line by line in changes.csv'))  # fmt: skip
    out.append(dict(kind='sum', step='To order: order.csv', plan_USD=round(a), here_USD=round(B.total(), 2), difference_USD=round(B.total() - a, 2), lines_changed='', why='with freight, spares and reserve, in US$'))  # fmt: skip
    return out


def changes(B):
    """Every change of a line behind the first step."""
    word = {k: r['what'] for k, r in plan_rows().items()} | {
        k: 'correction: ' + v for k, v in first_order.CORRECT.items()
    }
    return [dict(step=word[c['step']], group=c['group'], item=c['item'], pieces=say(c['pieces']), USD=round(c['USD'], 2), with_freight_and_reserve_USD=round(c['with_all_USD'], 2), why=c['why']) for c in B.changes if c['step'] != 'all']  # fmt: skip


def earlier(R, G, pre, D, clock):
    """The goods of a cell must be here before the cell is built, and the pieces of a trial before the trial, not before the clock starts."""
    start = {r['task']: r['start'] for r in pre}
    goods_in = dt.timedelta(int(D['goods_in_days']))
    lead = {(g['supplier'], str(g['order_on'])): g['arrives'] - g['order_on'] for g in G}
    who = C.defaultdict(list)
    for r in R:
        if not r['order_on']:
            continue
        g = r['group']
        c = g[5:] if g.startswith('cell ') else ''
        need = start['Small motors'] if first_order.late(r) and 'Small motors' in start else start[c + (' parts' if r['how'] in ('list', 'made here') else ' build')] if c else start['Motor parts'] if g == 'own motors' else start['Units'] if g == 'own units' else start['Boards'] if g in ('own boards', 'bench N22') else start['W1'] if g == 'workshop-buy' else None  # fmt: skip
        wait = goods_in
        early = next((t for k, t in EARLY.items() if r['item'].startswith(k)), None)
        if early:
            need = start[early]
        if g == 'wiring of the cells':
            c = r['who'].removesuffix(' cell')
            need = start['Cabinet cells' if c in ('Motors', 'all four cells') else c + ' wiring']
        runs = [start[t] for t in r['trial'].split() if t in start and r['first_pieces'] >= r['quantity']]
        if runs and str(r['order_on']) == D['first_order']:
            need, wait = min(runs), dt.timedelta(1)
        if not need and r['latest_order'] == first_order.LAST:
            need = clock
        if need:
            d = need - wait - lead[r['supplier'], str(r['order_on'])]
            r['latest_order'] = max(min(d, r['latest_order']), r['order_on'])
        who[r['supplier'], str(r['order_on'])].append(r['latest_order'])
    for g in G:
        g['latest_order'] = min(who[g['supplier'], str(g['order_on'])])
        g['spare_days'] = (g['latest_order'] - g['order_on']).days
    here = {(g['supplier'], str(g['order_on'])): g['arrives'] for g in G}
    for r in R:
        if r['order_on']:
            there = here[r['supplier'], str(r['order_on'])]
            r.update(there_on=there, delivery_days=(there - r['order_on']).days)
        if r['order_on'] and r['latest_order'] < r['order_on']:
            r['open'] = '; '.join(x for x in (f"{first_order.LATE}, on {here[r['supplier'], str(r['order_on'])]}: buy it only from the stock of a dealer", r['open']) if x)  # fmt: skip


# what is worked on before the clock, although it stands in the groups of the line
EARLY = {'frame: ': 'Frame saw', 'Closed guard': 'Guard', 'Door switches': 'Guard', 'printed holders': 'Printed parts', 'Printer for the holders': 'Printed parts'}  # fmt: skip


def line_days(P, out):
    """The runs with faults take a minute, so they are only done again when the work has changed."""
    p = out / 'Plan/crews.csv'
    if p.exists():
        old = list(csv.DictReader(open(p, encoding='utf-8', newline='')))
        if old and old[0]['mark'] == first_days.mark(P):
            return old
    return None


def other_way(P, B, T, R, info):
    """The day when the clock would start if the switch cells_before_trials stood the other way."""
    R = [dict(r) for r in R]
    G, when, _, _, held = first_order.plan(R, not first_order.cells_first())
    return first_days.start_day(G, when, first_days.before(P, B, T, G, R, info, held))[0]


def in_stock(pre, ready, first):
    """The day when the clock would start if a shop had what comes late: the small motors would follow the others at once."""
    T = {r['task']: r for r in pre}
    if 'Small motors' not in T:
        return first
    s = T['Small motors']
    d = max([r['end'] for r in pre if r is not s] + [T['Line motors']['end'] + (s['end'] - s['start'])]) + dt.timedelta(1)
    return min(first, d + dt.timedelta(-d.weekday() % 7))


def build(P, out=HOME, days=True):
    """(files, book, tables): files is {name: rows}."""
    T = first_wire.design(P)
    B = first_order.order(P, T)
    R = first_order.rows(B)
    G, when, lost, no_part, held = first_order.plan(R)
    crews = line_days(P, out) or (first_days.cases(P) if days else [])
    crew = min((r for r in crews), key=lambda r: f(r['pay_USD']))['crew'] if crews else 6
    r_, L, info = first_days.line(P, int(crew))
    F = first_frame.design(P)
    M = first_make.design(P, B, F)
    info['printed'] = {r['part']: f(r['pieces']) for r in M['parts'] if 'printed' in r['material']}
    pre = first_days.before(P, B, T, G, R, info, held)
    G.sort(key=lambda g: g['order_on'])
    first, goods, ready, last = first_days.start_day(G, when, pre)
    earlier(R, G, pre, first_days.buying.dates(), first)
    first_order.frame_steel(R, M['bars'])
    dates = [dict(r) for r in when if r['needs']]
    task = {r['task']: r for r in pre}
    before = lambda t, n: task[t]['start'] - dt.timedelta(n)
    for r in dates:
        if r['what'].startswith('Earliest start'):
            r.update(date=goods, what='Earliest start of the clock if only the goods counted', needs='all deliveries counted and measured')  # fmt: skip
        elif r['what'].startswith('Order the trial pieces'):
            r['needs'] = r['needs'].split(';')[0] + '. trial_order.csv has every piece, those of P12 to P35 as well'
        elif r['what'].startswith('Workshop machines tested'):
            r['date'] = task['W1']['end']
        elif r['what'].startswith(
            'Consultant'
        ):  # he reads the hazards before the long lines are ordered: a remark then still changes the design
            r['date'] = next(q['date'] for q in dates if q['what'].startswith('Order the trial pieces'))
        elif r['what'].startswith('Electrician checks'):  # the used mills need the supply of the building first
            r['date'] = before('W1', 14)
    add = lambda d, what, needs: dates.append(dict.fromkeys(dates[0], '') | dict(date=d, what=what, needs=needs))
    for c in CELLS:
        t = next(r for r in pre if r['task'] == c + ' proof')
        add(t['end'], f'The cell {c} is proven and works', t['must_be_proven'])
        rest = [r for r in held if r['group'] == 'cell ' + c]
        if rest:
            why = f"trials {' '.join(first_order.waits_for(rest[0]))} have passed. {len(rest)} lines, about US${sum(f(r['line_USD']) for r in rest):,.0f}"  # fmt: skip
            add(rest[0]['order_on'], f'Order the rest of the cell {c}', why)
    add(first, 'The clock of the line starts', f'the last task before it is: {last}')
    dates.sort(key=lambda r: str(r['date']))
    X = C.OrderedDict()
    X['order.csv'] = [dict(no=i) | {k: r[k] for k in first_order.HEAD if k in r} for i, r in enumerate(R, 1)]
    X['price.csv'] = price(B)
    X['changes.csv'] = changes(B)
    X['order_plan.csv'] = G
    X['order_dates.csv'] = dates
    X['trial_order.csv'] = first_order.trial_order(R)
    for k in ('circuits', 'groups', 'feeds', 'drives', 'rails', 'heaters', 'layout', 'empty', 'connections', 'terminals', 'earth', 'leads', 'cables', 'own_sensors', 'dark', 'empty_modules', 'heat', 'cells', 'phases', 'wires', 'bus', 'drilling', 'cutouts', 'labels'):  # fmt: skip
        v = T[k]
        if k == 'groups':
            v = [dict(group_of_the_study=a, breaker_now=b, what='stays' if a == b else 'its supply is left out, its drives hang on the other one') for a, b in v.items()]  # fmt: skip
        X[f'Electrical/{k}.csv'] = v
    for k in ('places', 'cells', 'openings', 'guard', 'frame_parts', 'loose'):
        X[f'Frame/{k}.csv'] = F[k]
    X['Plan/before.csv'] = pre
    X['Plan/trials.csv'] = first_days.trials(R, G, pre, held)
    X['Plan/line.csv'] = L
    X['Plan/crews.csv'] = crews
    X['Plan/cabinets.csv'] = first_days.cabinet_work(T)
    X['Plan/cable_hours.csv'] = first_days.cable_work(T)
    for k, n in (('cut', 'cut_list'), ('bars', 'frame_cuts'), ('parts', 'parts'), ('machines', 'machines'), ('own_units', 'own_units'), ('units_cut', 'units_cut'), ('own_motors', 'own_motors'), ('jigs', 'jigs'), ('wire_shop', 'wire_shop'), ('used_mill', 'used_mill')):  # fmt: skip
        X[f'Making/{n}.csv'] = M[k]
    X = C.OrderedDict((k, v) for k, v in X.items() if v)
    facts = dict(first=first, goods=goods, ready=ready, last=last, days=r_['days'], crew=int(crew), lost=lost, no_part=no_part, gone=len(M['gone']), other=other_way(P, B, T, R, info), stock=in_stock(pre, ready, first))  # fmt: skip
    return X, B, T, facts


def number(k, v):
    if not isinstance(v, float):
        return v
    return (
        f'{v:.4f}'.rstrip('0').rstrip('.')
        if k == 'each_USD' or 0 < abs(v) < 0.1
        else f'{v:.2f}' if k.endswith('USD') else say(v)
    )


def text(rows):
    s = io.StringIO()
    head = list(dict.fromkeys(k for r in rows for k in r))
    w = csv.DictWriter(s, head, restval='', lineterminator='\n')
    w.writeheader()
    w.writerows({k: number(k, v) for k, v in r.items()} for r in rows)
    return s.getvalue()


def back(t):
    """What somebody reads who opens the file."""
    return list(csv.DictReader(io.StringIO(t)))


def late_one(X, fact):
    """What the maker sends late, what stands in for it, and the day without this wait."""
    out = []
    for q in table('inputs/first_late.csv'):
        r = next(r for r in X['order.csv'] if r['item'] == q['item'])
        s = next((r for r in X['Plan/before.csv'] if r['task'] == 'Small motors'), None)
        if not s:
            out.append(f"- **One part comes late, and nothing waits for it.** The maker of the {q['item']} needs 36 weeks, so it comes on {r['there_on']}. The {q['stand_in']} has the same body and stands in for it. It is too coarse only for the small motors ({', '.join(q['kinds'].split())}), and the first line buys those.")  # fmt: skip
            continue
        gain = '' if fact['stock'] >= fact['first'] else f" If a shop has it in stock, the clock starts on {fact['stock']}: ask on the first day."
        out.append(f"- **One part comes late.** The maker of the {q['item']} needs 36 weeks, so it comes on {r['there_on']}. The {q['stand_in']} has the same body and stands in for it. Only the small motors ({', '.join(q['kinds'].split())}) wait: {s['start']} to {s['end']}.{gain} Nobody has asked a shop yet.")  # fmt: skip
    return out


def readme(P, X, fact, out):
    """One page: the way from an empty hall to a running line."""
    O, plan = X['order.csv'], X['price.csv']
    pre = {r['task']: r for r in X['Plan/before.csv']}
    day = lambda s: next(r['date'] for r in X['order_dates.csv'] if r['what'].startswith(s))
    crew = {int(r['crew']): r for r in X.get('Plan/crews.csv', [])}
    c = crew.get(fact['crew'], {})
    total = plan[-1]['here_USD']
    ask = sum(r['how'] == 'ask' for r in O)
    here = lambda n, p: f'[{n}]({p})'
    up = lambda n, p: f"[{n}]({pathlib.PurePosixPath(os.path.relpath(H.parent / p, out).replace(os.sep, '/')) if out.drive == H.drive else p})"  # fmt: skip
    cell_ = lambda c: ', '.join((up(c, f'design/{c}/README.md'), up('sheets', f'design/{c}/build/README.md'), up('wiring', f'design/{c}/electrical/README.md')))  # fmt: skip
    cab = sum(f(r['hours']) for r in X['Plan/cabinets.csv'])
    cable = sum(f(r['hours']) for r in X['Plan/cable_hours.csv'])
    long_ = X['Plan/cable_hours.csv'][0]
    drives, sup = X['Electrical/drives.csv'], [
        r for r in X['Electrical/circuits.csv'] if r['supply'].startswith('48 V 480')
    ]
    slow = [r for r in O if first_order.LATE in r['open']]
    late = [f"- **Too late from the maker.** {', '.join(f'{f(r['quantity']):g} x {r['part_number']}' for r in slow)}: the delivery times put them after the start of the clock, and the days above do not wait for them. Take them from the stock of a dealer. Without one the machine runs, and what the cell measures waits."] if slow else []  # fmt: skip
    wire, vice = X['Making/wire_shop.csv'], X['Making/used_mill.csv']
    far = sum(r['made_by'].startswith('a shop') for r in vice)
    far = (
        f' {far} of them are larger than the used mills reach, so a shop with a larger mill makes them.' if far else ''
    )
    most = ', '.join(f'{n} x {w}' for w, n in C.Counter(r['why'] for r in vice).most_common(4))
    n = sum(r['made_by'] == 'mill cell and hand' for r in wire)
    plastic = (
        f' {n} of them is plastic, which no wire cuts: the mill cell cuts it and a person squares its corners.'
        if n
        else ''
    )
    waits = [r for r in X['Frame/places.csv'] if r['now'] != 'in place']
    fast = first_order.cells_first()
    mills = ', '.join(
        sorted(r['trial'] for r in X['Plan/trials.csv'] if r['start'] and re.search('W1|P16|P21', r['after']))
    )
    late_cells = '' if fast else 'The parts of a cell are ordered when its own trials have passed. '
    trial = [r for r in X['trial_order.csv'] if r['trials'].startswith('P') or ' P' in r['trials']]
    more = sum(f(r['line_USD']) for r in O if r['group'] == first_order.TRIAL)
    rest = {r['cell']: r['ordered_on'] for r in X['Plan/trials.csv'] if r['cell'] and r['ordered_on']}
    risk = '`cells_before_trials` in design/inputs/first_hours.csv'
    if fast:
        way = f"- **The cells are ordered before their trials have passed**, because {risk} says yes. A trial that fails then costs parts that nobody needs. With no, the clock would start on {fact['other']}. The owner decides."  # fmt: skip
    else:
        way = f"- **The trials come before the cells.** {len(trial)} lines of [trial_order.csv](trial_order.csv) are the pieces of the trials P12 to P35, for about US${sum(f(r['about_USD']) for r in trial):,.0f}. US${more:,.0f} of that is only for the trials and stands outside the price plan. The rest of each cell is ordered when its trials have passed: {', '.join(f'{k} {v}' for k, v in sorted(rest.items(), key=lambda x: str(x[1])))}. Who sets {risk} to yes orders the cells on {day('Order everything')}: the clock then starts on {fact['other']} and not on {fact['first']}, but a trial that fails costs parts that nobody needs. The owner decides."  # fmt: skip
    S = [
        ('Prepare the hall: floor, mains supply, way out for the fumes', up('Floor plan', 'design/Papers/Floor_plan.md') + ', ' + here('Papers/Electrician', 'Papers/Electrician/README.md') + ', ' + up('Fumes', 'design/Papers/Fumes.md'), 'manager, licensed electrician', 'The electrician has signed that the supply of the building is enough for the line and the four cells. The consultant has read the hazards'),  # fmt: skip
        (f"Send the quotes, order the trial pieces and the long lines on {day('Order the trial')}", here('trial_order.csv', 'trial_order.csv') + ', ' + here('order.csv', 'order.csv') + ', ' + here('order_plan.csv', 'order_plan.csv') + ', ' + here('letters and lists', 'Papers/Quotes/Letter.md'), 'manager', f'Every shop has answered. {ask} lines say "ask": what to ask stands in Papers/Quotes/questions.csv. Owner and partner have agreed on Papers/Finished.md'),  # fmt: skip
        (f"Make the trials ({mills} need the used mills of step 4), then order the rest by {day('Main order')}" if any(r['what'].startswith('Main order') for r in X['order_dates.csv']) else 'Make the trials, then order the rest', up('trials.csv', 'design/Papers/trials.csv') + ', ' + here('trials of the cells', 'Plan/trials.csv') + ', ' + here('order_dates.csv', 'order_dates.csv'), 'technician', f'Each trial has passed. {late_cells}If a trial fails, buy the part of the study instead: `changes.csv` names it'),  # fmt: skip
        (f"Set up the used mills, saw and welder ({pre['W1']['start']})", here('order.csv', 'order.csv') + ', group workshop-buy', 'machinist', 'One test part from each machine measures as drawn. A machinist has reviewed the milling programs (F04), which are held back until then'),  # fmt: skip
        (f"Put up frame and guard ({pre['Frame saw']['start']} to {pre['Guard']['end']}): saw, weld, mill, level, anchor, then the panels, the three doors with their locks and the steps to the aisle. The cells stand in the frame, and nobody may be near a cell that runs", up('assembly list of the frame', 'design/FirstLine/Assembly/frame.csv') + ', ' + here('frame_parts.csv', 'Frame/frame_parts.csv') + ', ' + here('frame_cuts.csv', 'Making/frame_cuts.csv') + ', ' + up('guard.csv', 'design/Frame/guard.csv') + ', ' + up('guard_extra.csv', 'design/Frame/guard_extra.csv') + ', ' + here('openings.csv', 'Frame/openings.csv'), 'machinist, welder, assembler', 'Frame level and anchored, every seam looked at. Lines V3 and V6 of the validation plan. **From here on: a door or a panel is open, or somebody is inside, then no cell runs**'),  # fmt: skip
        ('Build the motor cell first. It cannot make its own motors, so its first ones are bought. It needs the power cabinet with the safety controller of the line, because the doors of the guard stop it', here('Plan/before.csv', 'Plan/before.csv') + ', ' + cell_('Motors'), 'machinist, assembler, electrician', pre['Motors proof']['must_be_proven']),  # fmt: skip
        ('Build mill cell, lathe cell and gauge cell in this order, with motors from the motor cell', ', '.join(map(cell_, ('Mill', 'Lathe', 'Gauge'))) + ', ' + up('cabinet of the cells', 'design/Electrical/Cells/README.md'), 'the same', '; '.join(pre[k + ' proof']['must_be_proven'] for k in ('Mill', 'Lathe', 'Gauge'))),  # fmt: skip
        ('Make motors, screws and linear units. Test the boards', here('own_motors.csv', 'Making/own_motors.csv') + ', ' + here('own_units.csv', 'Making/own_units.csv') + ' with the metal in ' + here('units_cut.csv', 'Making/units_cut.csv') + ', ' + up('electronics', 'electronics/README.md'), 'assembler, technician', 'P15 for each kind of motor, P21 for the first unit, P23 and P32 for the nuts, the bench tests of each board. A board that fails is bought: `changes.csv` names the part'),  # fmt: skip
        (f"Make {long_['pieces']} motor cables of 10 m, build and wire the three cabinets ({cab:.0f} hours)", here('cable_hours.csv', 'Plan/cable_hours.csv') + ', ' + here('cabinets.csv', 'Plan/cabinets.csv') + ', drawings ' + ', '.join(here(p, 'Electrical/' + p) for p in DRAWN) + ', lists ' + ', '.join(here(p, 'Electrical/' + p) for p in ('wires.csv', 'layout.csv', 'drilling.csv', 'cutouts.csv', 'labels.csv', 'leads.csv')), 'assembler, electrician', 'Every wire is checked against the list, earth and insulation are measured and signed'),  # fmt: skip
        (f"Start the clock on {fact['first']}. Saw, mill and measure the parts of the machines, look at the level of the frame again", here('cut_list.csv', 'Making/cut_list.csv') + ', ' + here('parts.csv', 'Making/parts.csv') + ', ' + here('line.csv', 'Plan/line.csv'), f"crew of {fact['crew']}, machinist, helper", 'Each part passes its line of the inspection list'),  # fmt: skip
        (f"Build {len(X['Making/machines.csv']) - 1} kinds of machines and put them in their places. The cells stand still while somebody is inside the guard, and a panel that comes off for a machine goes back on. The other places stay empty", up('one assembly list for each machine', 'design/FirstLine/Assembly/README.md') + ', ' + here('machines.csv', 'Making/machines.csv') + ', ' + here('places.csv', 'Frame/places.csv'), 'assembler', 'Each machine has passed its test on the bench. Trial P10 hits the loaded frame with all machines in it'),  # fmt: skip
        ('Hoods and pipes for the fumes, then look at every panel of the guard again', up('Fumes', 'design/Papers/Fumes.md') + ', ' + up('guard.csv', 'design/Frame/guard.csv'), 'assembler', 'Line V6 of the validation plan once more'),  # fmt: skip
        ('Pull the cables, connect the machines and the mains', here('cables.csv', 'Electrical/cables.csv') + ', ' + here('bus.csv', 'Electrical/bus.csv') + ', ' + here('feeds.csv', 'Electrical/feeds.csv') + ', ' + here('earth.csv', 'Electrical/earth.csv'), 'assembler, licensed electrician', 'The electrician has signed Papers/Electrician/tests.csv of the first line'),  # fmt: skip
        ('Prove the safety functions, then move each machine slowly and alone', here('Validation plan', 'Papers/Validation_plan.md') + ', ' + here('Hazards to sign', 'Papers/Hazards_to_sign.md') + ', ' + here('test sheets', 'Papers/Tests/README.md'), 'safety consultant, technician', 'Every line of validation.csv is signed. Nobody runs the line before that'),  # fmt: skip
        ('Dry run without parts, then the first product SB8', up('Hand steps', 'design/Papers/Hand_steps_SB8.md'), 'technician', 'The board SB8 passes its test. When the line counts as finished: Papers/Finished.md'),  # fmt: skip
    ]
    line = [
        '# First line' + (' with ' + ', '.join(P.extra) if P.extra else ''),
        '',
        'Made by `python design/src/firstline.py`. Do not edit these files.',
        '',
        f"All lists for the {len(P.work)} places that work and the four cells, and for nothing else. **Everything is calculated. Nothing has been built, bought or measured.** What waits stands in [first_line.csv]({pathlib.PurePosixPath(os.path.relpath(H.parent / 'planning/first_line.csv', out).replace(os.sep, '/')) if out.drive == H.drive else 'planning/first_line.csv'}).",  # fmt: skip
        '',
        '| | |',
        '|---|---|',
        f"| To order | {len(O):,} lines, **US${f(total):,.0f}** with freight, spares and reserve. [price.csv](price.csv) explains every difference from the price plan |",  # fmt: skip
        f"| Not in this price | The workshop, US${sum(f(r['line_USD']) for r in O if r['group'] == 'workshop-buy'):,.0f}, the first fill of materials, US${sum(f(r['line_USD']) for r in O if r['group'] == 'fill'):,.0f}, both on the order list, and the work of people |",  # fmt: skip
        f"| Motors on drives | {len(drives)}, on {len(sup)} supplies of 48 V. The numbers of the whole line stay, so {len(X['Electrical/empty.csv'])} places in the cabinets are empty |",  # fmt: skip
        f"| Before the clock | {min(r['start'] for r in pre.values())} to {fact['ready']}: trials, workshop, frame, guard, cells, motors, cabinets. The goods alone would allow {fact['goods']} |",  # fmt: skip
        f"| Days on the clock | {c.get('p95_days', '?')} in 19 of 20 simulated runs with {fact['crew']} people, {fact['days']:.1f} without any fault. The days in which cells and people inside the guard would meet are counted twice |",  # fmt: skip
        f"| Cables and cabinets | {cable:.0f} and {cab:.0f} hours of work, assumed minutes in design/inputs/first_hours.csv |",
        '',
        '## From an empty hall to a running line',
        '',
        '| Step | What | Files | Who | Proven before the next step |',
        '|---|---|---|---|---|',
        *(f'| {i} | {a} | {b} | {w} | {p[0].upper() + p[1:]} |' for i, (a, b, w, p) in enumerate(S, 1)),
        '',
        '## Good to know',
        '',
        f"- **Empty places.** {len(waits)} places in the frame stay empty. The guard is closed all round, so nothing else has to be closed there.",  # fmt: skip
        *late,
        way,
        *late_one(X, fact),
        f"- **Parts that leave the workshop.** No cutter of ours finishes {len(wire)} parts: [wire_shop.csv](Making/wire_shop.csv) says which go to a shop with a wire.{plastic} Nobody has quoted yet.",  # fmt: skip
        f"- **Parts for the used mills.** The mill cell leaves {len(vice)} parts that a person clamps on a used mill: {sum(f(r['mill_h']) for r in vice):.0f} h at the machine by calculation, and they are in the days above.{far} The reasons met most often: {most}. [used_mill.csv](Making/used_mill.csv) says why each part leaves the cell, which mill makes it and how it is held.",  # fmt: skip
        f"- **No used lathe.** The lathe cell takes its place, and a bench lathe turns what the cell cannot: {sum(int(f(r['first_line'])) for r in table('Lathe/data/work.csv') if r['work'] == 'outside')} parts of the line, and the turned parts of the four cells. It is on the list of the workshop, with a hand folder for the housings. If trial P21 or P22 fails, " + up('the list of the whole line', 'design/Parts/to_order.csv') + ' has a used one.',  # fmt: skip
        f"- **Our own boards have other plugs than the bought ones.** {sum(r['kind'] == 'D4' for r in X['Electrical/layout.csv'])} drives are our D4: [connections.csv]({'Electrical/connections.csv'}) names plug and pins, and says so in the last column. The rails carry our R1 ([rails.csv](Electrical/rails.csv)), and [own_sensors.csv](Electrical/own_sensors.csv) says where each core of our gap sensors and light gates goes. `--check` compares every end with the board that is bought.",  # fmt: skip
        f"- **The drives are on a ring.** The network goes from the computer over all {len({r['drive'].partition('.')[0] for r in drives})} drives and back to its second port, so one open cable stops nothing. [leads.csv](Electrical/leads.csv) has every lead with its length, its way and the number for both ends, [dark.csv](Electrical/dark.csv) says what one breaker or one drive takes away. `python ring.py` in `design/Control` is the test with a person.",  # fmt: skip
        f"- **{len(X['Electrical/empty_modules.csv'])} modules are not bought,** because no program reads them: [empty_modules.csv](Electrical/empty_modules.csv) names their places on the rails and the wires that nobody lays.",  # fmt: skip
        f"- **The three cabinets.** Each has one drawing with plate, door, floor, holes and circuit diagram: {', '.join(here(p, 'Electrical/' + p) for p in DRAWN)}. {len(X['Electrical/wires.csv']):,} wires and cores stand in [wires.csv](Electrical/wires.csv) with length, colour, size, ferrule and label. A name with 230 or 400 in it carries mains, and no name means two devices. **Not checked by an electrician.** The main breaker of 32 A, the breaker of 25 A for the cells and both breakers of the heaters are proposals: the electrician decides.",  # fmt: skip
        '- **Paths in the lists.** A path with `./` starts in this folder, every other one in `design/`.',
        '- **Circuits of the cells.** ' + ('They stand in [cells.csv](Electrical/cells.csv), with a cabinet of their own.' if not any(r['state'].startswith('open') for r in X['Electrical/cells.csv']) else 'Not there yet for every cell: [cells.csv](Electrical/cells.csv) says which are open.'),  # fmt: skip
        '- **An option more?** `python design/src/firstline.py --with E-Storage --out ../with-storage` writes the same lists with it.',  # fmt: skip
        '- **Is this up to date?** `python design/src/firstline.py --check`',
        '',
    ]
    return '\n'.join(line)


def said(folder):
    """{drawing: text of each sheet}. The bytes of a PDF change with the program that writes it, its text does not."""
    import pymupdf

    out = {}
    for p in DRAWN:
        if (folder / p).exists():
            with pymupdf.open(folder / p) as d:
                out[p] = [s.get_text() for s in d]
    return out


def drawings(T, out):
    """[faults]: the drawings of the cabinets, drawn once more beside those that are there."""
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        first_cabinet.draw(T, d)
        a, b = said(d), said(out / 'Electrical')
    return [f'Electrical/{p} is not up to date' for p in DRAWN if a[p] != b.get(p)]


# These answered 403, 429 or nothing when they were asked by hand
SHUT = {'uk.rs-online.com', 'ie.rs-online.com', 'au.rs-online.com', 'homedepot.com', 'zyltech.com', 'motion.com', 'uswatersystems.com', 'diy.com', 'riegler.de'}  # fmt: skip


def links():
    """The pages of the study stand in inputs/links.csv, here are those that only the cells and boards have."""
    P = Places()
    R = first_order.rows(first_order.order(P, first_wire.design(P)))
    old = {r['link']: r for r in table('inputs/first_links.csv')} if there('inputs/first_links.csv') else {}
    U = {r['source'] for r in R if r['source'].startswith('http')} - {r['link'] for r in table('inputs/links.csv')}
    new = {u for u in U if u not in old or old[u]['answer'] in first_order.buying.DEAD}
    # A shop that refuses programs is not asked again with its other pages
    shop, all_ = first_order.site, [*table('inputs/links.csv'), *old.values()]
    shut = {shop(r['link']) for r in all_ if r['answer'] == 'refused'} - {
        shop(r['link']) for r in all_ if r['answer'] == '200'
    }
    got = {u: dict(link=u, answer='refused', title='not opened: this shop refuses programs', opened='') for u in new if shop(u) in shut | SHUT}  # fmt: skip
    got |= {
        u: dict(link=u, answer=a, title=t, opened=dt.date.today())
        for u, a, t in first_order.buying.open_links(new - set(got))
    }
    (H / 'inputs/first_links.csv').write_text(text([got.get(u) or old[u] for u in sorted(U)]), encoding='utf-8', newline='\n')  # fmt: skip
    print(f'{len(new)} new pages:', dict(C.Counter(r['answer'] for r in got.values())))


def main():
    a = sys.argv[1:]
    if '--links' in a:
        return links()
    value = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else ''
    extra = tuple(x for x in value('--with').split(',') if x)
    out = pathlib.Path(value('--out')).resolve() if value('--out') else HOME
    if extra and out == HOME:
        raise SystemExit('Lists with options need a folder of their own: --out')
    P = Places(extra)
    X, B, T, fact = build(P, out)
    files = {k: text(v) for k, v in X.items()}
    files['README.md'] = readme(P, X, fact, out)
    seen = {k: back(t) for k, t in files.items() if k.endswith('.csv')}
    if '--test' in a:
        n, blind = first_check.plant(P, seen, B, build)
        print(f'planted faults found: {n - len(blind)} of {n}')
        [print('  not noticed:', b) for b in blind]
        return bool(blind)
    bad = first_check.errors(P, seen, B)
    if '--check' in a:
        for k, t in files.items():
            p = out / k
            old = p.read_text(encoding='utf-8') if p.exists() else ''
            if old != t:
                a_, b_ = next(((a, b) for a, b in zip(old.splitlines(), t.splitlines()) if a != b), ('', 'another number of lines'))  # fmt: skip
                bad.append(f'{k} is not up to date. It says {a_[:240]} and should say {b_[:240]}')
        there = {str(p.relative_to(out)).replace(os.sep, '/') for p in out.rglob('*') if p.is_file()}
        lists = (
            {f"Assembly/{r['place']}.csv" for r in seen['Making/machines.csv']}
            | {f"Assembly/{r['place']}.pdf" for r in seen['Making/machines.csv'] if r['place'] != 'frame'}
            | {'Assembly/README.md'}
        )  # first_assembly.py writes them and checks what they say
        # first_papers.py writes and checks the folder Papers
        bad += [f'{k}: nobody writes this file' for k in sorted(there - set(files) - lists - {'Electrical/' + p for p in DRAWN}) if not k.startswith('Papers/')]  # fmt: skip
        bad += [f'{k} is missing. Run src/first_assembly.py' for k in sorted(lists - there) if out == HOME]
        bad += drawings(T, out)
    else:
        for k, t in files.items():
            (out / k).parent.mkdir(parents=True, exist_ok=True)
            (out / k).write_text(t, encoding='utf-8', newline='\n')
        first_cabinet.draw(T, out / 'Electrical')
    print(f"first line{' with ' + ', '.join(extra) if extra else ''}: {len(files)} files, {len(X['order.csv'])} lines to order, US${B.total():,.0f}, {len(bad)} faults")  # fmt: skip
    [print('  ', b) for b in bad[:60]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
