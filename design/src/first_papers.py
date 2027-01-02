"""Papers of the first line for the people who sign, quote, connect, test, start and look after it: the places that work, the four cells, their cabinet, N22 and the workshop.

    python design/src/first_papers.py            writes design/FirstLine/Papers
    python design/src/first_papers.py --check    are the files up to date and complete? Exit code 1 if not
    python design/src/first_papers.py --test     plants mistakes and looks whether the check finds them

What a person has decided or judged stands in design/inputs: cell_hazards, cell_tests, ask_questions, spares, maintenance, training, documents, finished. Everything else comes from the lists of the design.
The column stands_in of these inputs names a file and a phrase of it. If the phrase is gone, the sentence has to be read again.
Nothing here is signed, sent, measured or tested.
"""

import collections as C
import csv
import io
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
import first_places  # noqa: E402
import hall  # noqa: E402
import papers  # noqa: E402

H = first_places.H
CELLS = first_places.CELLS
OUT = H / 'FirstLine/Papers'
HERE = 'FirstLine/Papers/'
f = first_places.f
WHOLE = {  # lists of 56 machines -> the list of the first line that takes their place
    'Papers/heavy.csv': HERE + 'heavy.csv',
    'Papers/fumes.csv': HERE + 'fumes.csv',
    'Papers/validation.csv': HERE + 'validation.csv',
    'Electrical/circuits.csv': 'FirstLine/Electrical/circuits.csv',
    'Electrical/feeds.csv': 'FirstLine/Electrical/feeds.csv',
    'Electrical/heaters.csv': 'FirstLine/Electrical/heaters.csv',
    'Electrical/Cabinets/earth.csv': 'FirstLine/Electrical/earth.csv',
    'Parts/order.csv': 'FirstLine/order.csv',
    'Parts/cut_list.csv': 'FirstLine/Making/cut_list.csv',
    'Parts/anodise.csv': 'FirstLine/Making/parts.csv',
}
NO = 'Nothing here is signed, sent, measured or tested, and nothing has been built.'
MADE = 'Made by `python design/src/first_papers.py`. Do not edit.'
ORDER = ['Frame', *CELLS, 'Cells cabinet', 'N22', 'Workshop', 'Handling', 'Line']
NAMES = dict(
    Motors='Motor cell', Mill='Mill cell', Lathe='Lathe cell', Gauge='Gauge cell', N22='Calibrator N22, on a bench'
)


class Source:
    """Reads the lists. swap: other content for some of them, for the planted mistakes."""

    seen = {}

    def __init__(s, swap=None):
        s.swap = swap or {}

    def rd(s, p):
        if p in s.swap:
            return [dict(r) for r in s.swap[p]]
        if p not in s.seen:
            with open(H / p, encoding='utf-8-sig', newline='') as q:
                s.seen[p] = list(csv.DictReader(q))
        return [dict(r) for r in s.seen[p]]


def text(R, F=None):
    q = io.StringIO()
    w = csv.DictWriter(q, F or list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return q.getvalue()


def table(R, F, head=None):
    clean = lambda v: str(v).replace('|', '/').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(head or F) + ' |', '|' + '---|' * len(F), *('| ' + ' | '.join(clean(r[k]) for k in F) + ' |' for r in R)])  # fmt: skip


def up(p, name=None, deep=0):
    """Link from a paper to a file below design. deep: how many folders the paper lies below FirstLine/Papers."""
    if p.startswith(HERE):
        return f"[{name or p[len(HERE) :]}]({'../' * deep + p[len(HERE) :]})"
    return f"[{name or p}]({'../' * (2 + deep) + p})"


@first_places.functools.lru_cache(maxsize=None)
def whole():
    """Hazards and heavy parts of all 56 machines, from the script that made them for the study."""
    got = {}
    keep, papers.wr = papers.wr, lambda n, R, F=None: got.update({n: R})
    try:
        R, _ = papers.risks()
    finally:
        papers.wr = keep
    return R, got['heavy.csv']


def weights(S):
    """kg of each machine and cell, and every heavy piece of them."""
    kg = {r['module']: f(r['kg']) for r in S.rd('data/machines.csv')}
    heavy = [dict(kg=f(r['kg']), where=r['where'], part=r['part']) for r in whole()[1]]
    for c in CELLS:
        P = S.rd(f'{c}/data/parts.csv')
        kg[c] = sum(f(r['kg']) for r in P)
        heavy += [dict(kg=round(f(r['kg']), 1), where=c, part=r['name']) for r in P if f(r['kg']) > 16]
    return kg, heavy


def hazards(S, P, kg, heavy):
    R = []

    def add(r, **new):
        r = {**r, **new}
        r['proof'] = re.sub(
            r'([VE])(\d+) to [VE]?(\d+)',
            lambda m: " ".join(f"{m[1]}{i}" for i in range(int(m[2]), int(m[3]) + 1)),
            r['proof'],
        )
        r['evidence'] = re.sub(r' --\w+', '', r['evidence'])
        r['S'], r['F'], r['P'] = int(r['S']), int(r['F']), int(r['P'])
        R.append(
            dict(no=len(R) + 1)
            | {k: r[k] for k in ('where', 'hazard', 'how_it_can_happen', 'S', 'F', 'P')}
            | dict(needed_PL=papers.PL[r['S'], r['F'], r['P']])
            | {k: r[k] for k in ('measure', 'left_over', 'risk_left', 'proof')}
            | dict(evidence=' '.join(WHOLE.get(e, e) for e in r['evidence'].split()), finding=r.get('finding', ''), checked_by='', date='')  # fmt: skip
        )

    own = S.rd('inputs/cell_hazards.csv')
    ours = {r['where'] for r in own}
    for r in whole()[0]:
        if r['where'] in ('Whole line', 'Benches', 'Control') or r['where'] in P.work:
            add(r)
    top = sorted(heavy, key=lambda r: -r['kg'])[:4]
    said = f"{len(heavy)} parts weigh more than 16 kg, among them {', '.join(f'''{r['where']} {r['part']} {r['kg']:.0f} kg''' for r in top)}. Whole cells weigh up to {max(kg[c] for c in CELLS):.0f} kg"  # fmt: skip
    for w in [*CELLS, 'Cells cabinet']:
        [add(r) for r in own if r['where'] == w]
    for r in S.rd('Modules/N22/hazards.csv'):
        if 'N21' not in r['where'] and r['hazard'] != 'Machines hit each other':
            add(r, where='N22', left_over='' if 'N21' in r['left_over'] else r['left_over'], proof='N22-2 S8' if r['S'] == '2' and r['hazard'] == 'Crushing' else 'N22-1' if r['hazard'] == 'Electric shock' else 'TR-1')  # fmt: skip
    for w in sorted(ours - {*CELLS, 'Cells cabinet'}, reverse=True):
        [add(r, how_it_can_happen=r['how_it_can_happen'].replace('{heavy}', said)) for r in own if r['where'] == w]
    return R


def validation():
    """The ten lines of the line, and one that ties the cells to them. release.py wants them all before the line runs."""
    V = [
        dict(no=a, function=b, how=c.replace('Papers/fumes.csv', 'fumes.csv'), passes_if=d) for a, b, c, d in papers.VAL
    ]
    V.append(dict(no='V11', function='Cells and line together', how='Go through validation_cells.csv: every line of the cells, their cabinet and N22', passes_if='Every line of kind safety has passed and is signed'))  # fmt: skip
    return [r | dict(result='', name='', date='') for r in V]


def cell_tests(S):
    T = {r['id']: r for r in S.rd('../planning/trials.csv')}
    N = {r['no']: r for r in S.rd('Modules/N22/trials.csv')}
    R = []
    for r in S.rd('inputs/cell_tests.csv'):
        if r['kind'] == 'trial':
            t = N.get(r['no']) if r['where'] == 'N22' else T.get(r['no'])
            if t:
                r['what'] = t.get('title') or t['what']
                r['how'] = (r['how'] + ': ' if r['how'] else '') + t['how']
                r['passes_if'] = t['passes_if']
                r['tool'] = r['tool'] or 'see ' + ('Modules/N22' if r['where'] == 'N22' else 'planning') + '/trials.csv'
        R.append({k: r[k] for k in ('where', 'no', 'kind', 'what', 'how', 'passes_if', 'tool')} | dict(result='', name='', date=''))  # fmt: skip
    return R


def sheets(S, P, V):
    """One test sheet for each place, cell and the line: rows of what, limit and tool."""
    A, stop = S.rd('data/axes.csv'), {r['axis']: r for r in S.rd('Electrical/stopping.csv')}
    first = {r['id']: r['first_proof'] for r in S.rd('../planning/machines.csv')}
    M = {r['module']: r for r in S.rd('data/machines.csv')}
    size = C.Counter(r['machine'] for r in S.rd('Parts/inspection.csv'))
    R = []

    def add(sheet, group, what, limit, tool):
        n = sum(r['sheet'] == sheet for r in R) + 1
        R.append(dict(sheet=sheet, no=n, group=group, what=what, limit=limit, tool=tool, result='', name='', date=''))

    def begin(m, folder, n):
        add(m, 'Before power', f'Parts measured, sizes of {folder}', 'inside the limits of the sheet' + (f', {n} sizes' if n else ''), 'as the sheet says')  # fmt: skip
        add(m, 'Before power', 'All screws with their torque, thread lock where the list says so, a mark of paint on each', 'complete', 'torque screwdriver')  # fmt: skip
        add(
            m,
            'Before power',
            'Every plug against the list of wires, core by core',
            'no wrong core, no loose one',
            'multimeter that beeps',
        )
        add(
            m,
            'Before power',
            'Protective conductor from each metal part to the earth bar',
            'below 0.1 ohm: at most 0.5 V while 5 A flow',
            'bench supply at 5 A, multimeter',
        )

    for m in P.work:
        begin(m, f'Parts/inspection.csv and Machines/{m}/drawings.pdf', size[m])
        add(m, 'First power', 'Supplies at the rail, under load', '24, 12 and 5 V within 5 %', 'multimeter')
        add(m, 'First power', 'Stop button takes the power away', 'motors dead at once', 'multimeter')
        for a in (a for a in A if a['machine'] == m):
            n, u = a['axis'].split('/')[1], a['unit']
            add(m, 'Axes', f"{n}: small move{', then both ends' if f(a['stroke']) else ''}", f"{f'''way {f(a['stroke']):g} {u}. ''' if f(a['stroke']) else ''}Lag below 0.75 {u} and the part for its speed", 'bench.py, ruler')  # fmt: skip
            if a['axis'] in stop:
                add(m, 'Axes', f'{n}: way until it stands after a stop', f"at most {1.1 * f(stop[a['axis']]['stop_mm']):.1f} mm", 'phone that films 240 pictures a second, ruler')  # fmt: skip
            if a['brake'] == 'yes':
                add(m, 'Axes', f'{n}: brake', f"sinks at most 0.1 mm when it shuts. With {1.25 * f(a['moved_kg']):.1f} kg less than 0.5 mm in 10 minutes", 'dial gauge, weights')  # fmt: skip
        for h in S.rd('FirstLine/Electrical/heaters.csv'):
            if h['machine'] == m:
                add(m, 'Heaters', f"{h['heater']}: warms, and each of its two limits alone switches it off", f"sensor rises 8 K within 180 s. Off below {h['limit_C']} °C with the other limit bridged", 'bench.py, thermometer')  # fmt: skip
        for v in S.rd('Electrical/vacuum.csv'):
            if v['machine'] == m:
                add(m, 'Vacuum', f"{v['cups']} cups hold a part with the pump off", f"60 s. By calculation {v['hold_at_50kPa_half_area_N']} N at half the area", 'force gauge, stop watch')  # fmt: skip
        for w in S.rd('Electrical/process_watch.csv'):
            if w['machine'] == m:
                add(m, 'Signals', f"{w['watches']}: {w['signal']}", w['limit'], 'bench.py')
        add(
            m,
            'Whole machine',
            f'python design/Control/bench.py {m} CARD PORT',
            f'bench_{m}.json says passed, three times',
            'bench.py',
        )
        add(m, 'First proof', first[m], 'as written', 'as written')
    T = cell_tests(S)

    def tests(where, kinds):
        for t in T:
            if t['where'] == where and t['kind'] in kinds:
                add(where, t['kind'].capitalize() + 's' * (t['kind'] == 'trial'), f"{t['no']} {t['what']}. {t['how']}", t['passes_if'], t['tool'])  # fmt: skip

    for c in CELLS:
        begin(c, f'{c}/build/drawings.pdf', 0)
        add(
            c,
            'Before power',
            'Insulation 500 V of the 230 V wires against earth, supplies unplugged',
            'above 1 Mohm',
            'insulation tester',
        )
        add(
            c,
            'First power',
            'Supplies alone, then one fuse after the other',
            '24 and 48 V within 5 %, no fuse blows',
            'multimeter',
        )
        tests(c, ['safety'])
        for a in S.rd(f'{c}/data/axes.csv'):
            way = f(a['high']) - f(a['low'])
            u = 'degrees' if a['kind'] == 'turn' else 'mm'
            limit = f"at least {a['speed']} degrees a second both ways" if way > 5000 else f'way {way:.1f} {u}, no knock' + ', home found again within 0.05' * (a['motor'] != 'none')  # fmt: skip
            add(c, 'Axes', f"{a['axis']}: {'turns' if way > 5000 else 'both ends'}", limit, 'cellbench.py')
            if a['brake'] == 'yes':
                add(c, 'Axes', f"{a['axis']}: brake", f"sinks at most 0.1 mm when it shuts, {f(a['moved_kg']):.1f} kg hang on it", 'dial gauge')  # fmt: skip
        add(c, 'Whole machine', f'python design/Control/cellbench.py {c}', 'every step says passed', 'cellbench.py')
        tests(c, ['function', 'trial'])
    for w in dict.fromkeys(t['where'] for t in T if t['where'] not in CELLS):
        tests(w, ['safety', 'function', 'trial'])
    for r in V:
        add('Line', 'Safety', f"{r['no']} {r['function']}, see Validation_plan.md", 'signed', 'validation.csv')
    for r in S.rd('inputs/finished.csv'):
        add('Line', 'Finished', f"{r['no']} {r['condition']}", r['limit'], 'see Finished.md')
    return R, T, M


def electrician(S):
    pf, cells = 'FirstLine/Electrical/', S.rd('Electrical/Cells/circuits.csv')
    L, ph = S.rd(pf + 'circuits.csv'), S.rd(pf + 'phases.csv')
    O = S.rd('FirstLine/order.csv')
    find = lambda w: next((r for r in O if re.search(w, r['item'] + ' ' + r['part_number'])), {'item': 'not on the order list', 'specification': '', 'part_number': ''})  # fmt: skip
    top = max(ph, key=lambda r: f(r['together_A']))
    main = [
        r
        for r in S.rd(pf + 'layout.csv')
        if r['cabinet'] == 'power' and re.search('breaker .*3P|main switch|mains filter', r['kind'])
    ]
    filt = next(
        (r for r in O if re.search('EMC filter|FN3280', r['item'] + r['what']) and '36' in r['specification']), None
    ) or find('EMC filter')
    feed = next(
        {'item': r['kind']} for r in S.rd(pf + 'layout.csv') if (r['cabinet'], r['device']) == ('power', 'FC')
    )  # not the main breaker, which looks alike on the order list
    kA = sorted(
        {
            m[1]
            for r in O
            for m in [re.search(r'(\d+) kA', r['specification'])]
            if m and 'breaker' in r['item'] + r['specification']
        }
    )
    R = []
    add = lambda what, value, unit, source, by: R.append(dict(what=what, value=value, unit=unit, source=source, measured='', confirmed_by=by, name='', date=''))  # fmt: skip
    el = 'electrician'
    add('Supply', '3 phases + N + earth', '', 'design', el)
    add('Voltage between phase and N / two phases', '230 / 400', 'V AC', 'design', 'measure')
    add('Frequency', 50, 'Hz', 'design', el)
    add(
        'Breaker of the building that the plan assumes',
        top['breaker_of_the_building_A'],
        'A, 3 phases',
        pf + 'phases.csv',
        el,
    )
    for r in ph:
        add(f"Current on {r['phase']}, line + cells", f"{f(r['line_A']):g} + {f(r['cells_A']):g} = {f(r['together_A']):g}", 'A, calculated', pf + 'phases.csv', 'measure, CC-4')  # fmt: skip
    add(
        f"Left on the fullest phase, {top['phase']}",
        f"{f(top['breaker_of_the_building_A']) - f(top['together_A']):.1f}",
        'A',
        pf + 'phases.csv',
        el,
    )
    add(
        'Power that the three phases carry together',
        f"{230 * sum(f(r['together_A']) for r in ph) / 1000:.1f}",
        'kVA, calculated',
        pf + 'phases.csv',
        el,
    )
    for r in main:
        add(f"In the power cabinet: {r['device']}", r['kind'], '', pf + 'layout.csv', el)
    add('Rated current of the mains filter', filt['specification'] or filt['item'], '', 'FirstLine/order.csv', el)
    add(
        'Feed to the cabinet of the cells',
        feed['item'],
        'stays live when the line stops',
        'Electrical/Cells/README.md',
        el,
    )
    add('Leakage to earth in normal work, all circuits', f"{sum(f(r['leakage_mA']) for r in L + cells):.0f}", 'mA, calculated', pf + 'circuits.csv, Electrical/Cells/circuits.csv', 'measure')  # fmt: skip
    behind = C.Counter()
    for r in L:
        behind[f"{r['residual_device']} of the line"] += f(r['leakage_mA'])
    for r in cells:
        behind[f"{r['residual_device']} of the cells"] += f(r['leakage_mA'])
    worst, most = behind.most_common(1)[0]
    add(
        'Most leakage behind one residual device of 30 mA',
        f'{most:g}, {worst}',
        'mA, calculated. It may trip from 15 mA',
        pf + 'circuits.csv',
        'measure',
    )
    add('Breakers of our cabinets can switch off a short of', ' and '.join(kA), 'kA', 'FirstLine/order.csv', el)
    add(
        'Prospective fault current at the main switch',
        'to be measured',
        'kA, has to be lower than the line above',
        '',
        'measure',
    )
    add('Loop impedance at the main switch', 'to be measured', 'ohm', '', 'measure')
    add('Kind of earthing (in Australia usually MEN) and main earth bar', 'to be confirmed', '', '', el)
    add('Direction of the three phases', 'to be measured', '', '', 'measure')
    add('Residual device in the building before this feed', 'to be confirmed', 'must not trip before ours', '', el)
    circ = []
    for r in L:
        circ.append(dict(circuit=r['circuit'], cabinet=r['cabinet'], feeds=r['feeds'], input_A=r['input_A'], phase=r['phase'], breaker=r['breaker'], residual_device=r['residual_device'], contactors=r['contactors'], cable_mm2=r.get('cable_mm2', '')))  # fmt: skip
    for r in cells:
        circ.append(dict(circuit=r['circuit'], cabinet=f"cells, {r['cell']}", feeds=f"{r['feeds']}: {r['what']}", input_A=r['load_A'], phase=r['phase'], breaker=r['breaker'] + (f", behind {r['behind']}" if r['behind'] else ''), residual_device=r['residual_device'], contactors=r['contactors'], cable_mm2=r['cable_mm2']))  # fmt: skip
    circ = [r | dict(done='', tested='') for r in circ]
    E = [*papers.EL]
    E += [
        ('E9', 'Supply of the building', 'Voltage, direction of the phases, prospective fault current and loop impedance at the main switch', 'as mains.csv, fault current below what the breakers can switch off'),  # fmt: skip
        ('E10', 'Current of each phase', 'Line and all four cells at full load for 15 minutes, test CC-4', 'below the breaker of the building, filter and breakers not hot'),  # fmt: skip
        ('E11', 'What stays live', 'Stop pressed: main switch, 24 V supplies of the electronics, controller of the oven, feed and controllers of the cells', 'each place has a cover and the label "live with the stop pressed"'),  # fmt: skip
        ('E12', 'Colours', 'Each place where a building cable meets a cabinet', 'neutral and phase told by measuring and not by colour, sheet of colours in each door'),  # fmt: skip
    ]
    E = [dict(no=a, test=b, where=c, passes_if=d, result='', instrument='', name='', date='') for a, b, c, d in E]
    hot = [f"{r['cabinet']} {30 + f(r['rise_new_mats_K']):.1f} °C with new filter mats and {30 + f(r['rise_full_mats_K']):.1f} with full ones, limit {r['lowest_limit_C']} for {r['its_part']}" for r in S.rd('Motors/made/cabinet_warm.csv') if ':' not in r['cabinet']]  # fmt: skip
    motors = sum(r['circuit'].startswith('D') for r in L)
    md = f"""# For the licensed electrician: first line and four cells

{MADE} **Not checked by an electrician. Do not connect anything from this sheet alone.** The sheets in {up('Papers/Electrician/README.md', 'design/Papers/Electrician', 1)} are for the whole line of 56 machines: do not use them for this build.

## Mains

{table(R, ['what', 'value', 'unit', 'confirmed_by'], ['What', 'Value', 'Unit', 'Who confirms'])}

To fill in: [mains.csv](mains.csv). All currents are calculated for the state "{top['state']}" at the load that we expect.

**Not in these numbers:** the two shop extractors, compressor and tools of the workshop, the used mills, welder, hall lights, sockets, heating and cooling of the hall. They need circuits of their own. An insulated hall of {hall.AREA} m2 needs about {hall.needed()['hall']} kW of cooling, which takes about a third of that from the mains.

## Say yes or no to these

1. {top['phase']} carries {f(top['together_A']):g} A of the {top['breaker_of_the_building_A']} A that we assume. Is that enough for cables, filter and breaker in lasting use, or do you want a larger supply?
2. The main breaker in our power cabinet is a C32. It protects our filter, our contactors and wires of 6 mm2. With a fuse or breaker of 32 A in the building both can open at a short circuit. Do you agree with C32, or do you want another size or a larger feed?
3. The feed of the cells ({feed['item']}) and the breaker of the building can both open at a short in the cells. Do you want a smaller one here?
4. Our breakers can switch off {' or '.join(kA)} kA. Nobody has calculated a short circuit. Is the measured fault current lower?
5. Each residual device carries several supplies with filters, the worst one {most:g} mA. Is that low enough?

## Colours: danger of mixing up

| Colour | In our lists (IEC 60204-1) | In Australian buildings it can be |
|---|---|---|
| Black | 230 V and 48 V in our cabinets | **the neutral** of fixed wiring |
| Light blue | neutral | neutral of a flexible cable. Easy to take for the dark blue phase |
| Blue | 24 V | **a phase** of fixed wiring |
| Brown | 230 V in field cables | the active wire of a flexible cable |
| Green-yellow | protective earth | protective earth |

This table comes from general knowledge. The electrician corrects it. Until then: measure each wire, never trust its colour.

## The rest

- {len(L)} circuits in cabinets D1, D2 and power, {motors} of them for motors, and {len(cells)} in the cabinet of the cells: [circuits.csv](circuits.csv).
- What stays live when the stop is pressed: way 1 of the power cabinet (electronics, safety controller, computers, controller of the oven), the whole feed of the cells, and in the motor cell the two temperature controllers and fuse F4. All get the label "live with the stop pressed".
- Warmth inside by calculation, at 30 °C in the hall: {'; '.join(hot)}. The program reads a thermometer in each of them, warns at 38 °C and lets nothing new begin from 39 °C on.
- {hall.sentence()}
- Cables of 24 and 48 V: {up(pf + 'feeds.csv', 'feeds.csv', 1)}. Earth: {up(pf + 'earth.csv', 'earth.csv', 1)}. Places in the cabinets: {up(pf + 'layout.csv', 'layout.csv', 1)}, every wire: {up(pf + 'connections.csv', 'connections.csv', 1)}, empty places: {up(pf + 'empty.csv', 'empty.csv', 1)}. Cells: {up('Electrical/Cells/README.md', 'Electrical/Cells', 1)}. Safety: {up('Electrical/Safety/settings.md', 'settings.md', 1)}.
- Tests to do and sign: [tests.csv](tests.csv).

**Rules to be confirmed by the electrician.** We think of the wiring rules AS/NZS 3000, testing AS/NZS 3017, electrical equipment of machines AS/NZS 4024.1204 or IEC 60204-1, switchgear assemblies AS/NZS 61439. We have not checked which edition or part applies, nor what your state asks for.
"""
    return {'Electrician/mains.csv': text(R), 'Electrician/circuits.csv': text(circ), 'Electrician/tests.csv': text(E), 'Electrician/README.md': md}, E  # fmt: skip


# pack, group of the order list, words. The first line that fits wins
PACKS = [
    ('Metal_and_stock', r'material', r'frame:|aluminium|S275|steel|C45|POM|G10|CW004|NBR|borosil|polycarb|1\.4310|acetal|film|ceramic|copper|plastic|printed'),  # fmt: skip
    ('Screws_and_small_parts', r'material', r''),
    ('Contract_work', r'contract|engineering', r''),
    ('Contract_work', r'cell|slides|trials|wiring', r'spindle shaft|master plate|(star|ring|hub plate) of the probe|grinding$|ground parts|threads ground|press plates|stators and rotors|to our drawing'),  # fmt: skip
    ('First_fill', r'fill', r''),
    ('Workshop_machines', r'workshop-buy', r''),
    ('Own_boards', r'own boards', r''),
    ('Own_boards', r'trials', r'light gate|step drive D4|board R1'),
    ('Cutters_and_wheels', r'cell|trials', r'^cutter |wheels|dresser|cone cutter|boring|reamer|\bdrill'),
    ('Laser_and_optics', r'cell Motors|trials', r'laser|beam bender|mirror'),
    ('Motors_and_drives', r'own motors', r''),
    ('Cables_and_wiring', r'wiring', r''),
    (
        'Lenses_cameras_sensors',
        r'',
        r'IMX|camera board|^camera|\blens|M12A650|^M\d{4}ZH|sensor|load cell|FX29|glass scale|SINO|P19-|probe|^thermocouple|PT1000|(magnetic|pressure|limit|proximity|reed) switch|encoder|E2S|DRO-',
    ),
    (
        'Air_and_vacuum',
        r'cell|slides|order|control|trials|bench',
        r'valve|^air\b|air (pump|tank|inlet|bottle|hose)|vacuum|suction|\bhose\b|pump|filter (box|panel)|coolant filter|seal air|dryer|nozzle|10\.01\.0',
    ),
    ('Control_and_power', r'control|central', r''),
    ('Belts_bearings_guides', r'', r'belt|pulley|bearing|rail|carriage|ball screw|\bnut 1|MGN|HG|SFU|HTD|S3M|CBTH|CDT|coupling|gear|thrust|spindle|shaft nut|roller|rack|collet|ER\d'),  # fmt: skip
    ('Motors_and_drives', r'', r'motor|servo|drive|CS-|CME|L12|brake'),
    (
        'Control_and_power',
        r'',
        r'supply|UHP|NDR|computer|relay|terminal|plug|socket|module|board|contact|lamp|energy chain|cable',
    ),
    ('Other_bought_parts', r'', r''),
]
NONE = 'Nothing_to_ask'
FINISH = [  # by material, decision of the design: sheets may say more
    (
        r'EN AW|aluminium',
        'bare, edges broken. Clear anodise 10 um only where the list says so, bores and threads masked',
    ),
    (r'h6|hardened|1\.2842|C45', 'machined, light oil'),
    (r'S2[37]5|S350|S250|steel, S', 'primer and one coat of paint, threads, fits and contact faces bare'),
    (r'PETG|PA12|ASA|printed', 'as printed'),
    (r'', 'none'),
]


def finish(m, anodised=False):
    if anodised:
        return 'clear anodise 10 um, bores and threads masked'
    return next(v for k, v in FINISH if re.search(k, m))


def question(r, Q, cut):
    """(do, line that brings it, question) for an order line that says ask. cut: the cutters of the mill cell by their name."""
    if r['open'].startswith('ask:'):
        return 'send', '', r['open'][4:].strip()
    c = cut.get(r['item'].removeprefix('cutter ')) if r['item'].startswith('cutter ') else None
    if c and c['kind'] == 'probe':
        return 'send', '', f"Please quote one touch probe with an infrared receiver for a milling machine: ball {c['dia']} mm, {c['reach']} mm reach, 24 V, battery that can be charged, body at most {c['shank']} mm thick. How well does it repeat, how does its signal come out, how long does one charge last? Please send a drawing of probe and receiver."  # fmt: skip
    if c:
        kind = dict(mill='solid carbide end mill', feed='high-feed end mill, solid carbide or with inserts', chamfer='chamfer mill of 90 degrees', drill='solid carbide drill of 140 degrees', thread='thread mill with one tooth, solid carbide', ream='set of machine reamers H7, 3, 4, 5 and 6 mm', bore='fine boring head for 14 to 40 mm, set in steps of 0.01 mm, balanced')[c['kind']]  # fmt: skip
        edge = f", cutting length about {c['edge']} mm" if f(c['edge']) else ''
        teeth = '' if c['kind'] in ('bore', 'ream') else f", {c['flutes']} flutes"
        need = 'The neck above the short edge has to be thinner than the cutter. ' if 'thick neck' in c['what'] else ''
        return 'send', '', f"Please quote {r['quantity']} x {kind}: {c['dia']} mm, shank {c['shank']} mm h6, reach {c['reach']} mm below the holder{edge}{teeth}, for {'aluminium EN AW-6082 and steel S275' if c['kind'] != 'mill' else 'aluminium EN AW-6082, cut dry'}. {need}Which type of yours fits, with which speed, feed and depth at up to 21,000 rpm? Price for the quantity and for ten."  # fmt: skip
    q = next((q for q in Q if re.fullmatch(q['items'], r['item'])), None)
    return (q['do'], q['with_line'], q['question']) if q else ('', '', '')


def quotes(S):
    O, Q = S.rd('FirstLine/order.csv'), S.rd('inputs/ask_questions.csv')
    cut = {r['id']: r for r in S.rd('Mill/inputs/cutters.csv')}
    packs, asked = C.defaultdict(list), []
    named = {}
    for c in CELLS:
        for i, r in enumerate(S.rd(f'{c}/data/parts.csv'), 1):
            named[c, r.get('no') or str(i)] = r['name']
    drawn = {
        (c, p.strip()): r for c in CELLS for r in S.rd(f'{c}/build/cut_list.csv') for p in re.split(r'[;,]', r['parts'])
    }
    for r in O:
        do, line, q = question(r, Q, cut) if r['how'] == 'ask' else ('', '', '')
        if r['how'] == 'ask':
            place = dict(wiring='the group "wiring of the cells"').get(line.strip('@'), f'the group "{line[1:]}"' if line.startswith('@') else f'the line "{line}"')  # fmt: skip
            asked.append(dict(no=r['no'], item=r['item'], quantity=r['quantity'], unit=r['unit'], do=do, bought_with=place if line else '', question=q))  # fmt: skip
        file = ' '.join(WHOLE.get(p.removeprefix('./'), p) if (H / WHOLE.get(p, p)).exists() else p.replace('./', 'FirstLine/', 1) for p in r['file'].split())  # fmt: skip
        n = re.search(r'part (\d+) of design/(\w+)/data', r['specification'])
        d = drawn.get((n[2], named.get((n[2], n[1]), ''))) if n else None
        page = d['page'] if d else (m[1] if (m := re.search(r'page (\d+)', r['specification'] + r['note'])) else '')
        mat = d['material'] if d else r['item'] if r['group'] == 'material' and not r['item'].startswith('ISO') else ''
        row = dict(no=r['no'], item=r['item'], quantity=r['quantity'], unit=r['unit'], maker=r['maker'], part_number=r['part_number'], specification=r['specification'], drawing_or_list=f'{n[2]}/build/drawings.pdf' if d else file, page=page, material=mat, finish=finish(mat) if mat else '', question=q, seen_at=r['source'], first_pieces=r['first_pieces'], quoted_each='', currency='', lead_time_days='', offered_part='', valid_until='')  # fmt: skip
        if r['how'] in ('made here', 'with another line') or do in ('with', 'here') or r['item'] == 'printed holders':
            why = q or ('made here' if r['how'] == 'made here' or r['item'] == 'printed holders' else 'comes with another line: ' + (r['open'] or r['note'] or r['what']))  # fmt: skip
            packs[NONE].append({k: row[k] for k in ('no', 'item', 'quantity', 'unit', 'specification')} | dict(why=why))
            continue
        t = r['item'] + ' ' + r['part_number'] + ' ' + r['what']
        name = next(n for n, g, w in PACKS if re.search(g, r['group']) and re.search(w, t, re.I))
        packs[name].append(row)
    files, rows = {}, []
    for name in sorted(packs, key=lambda n: (n == NONE, n)):
        L = packs[name]
        files[f'Quotes/{name}.csv'] = text(L)
        usd = {r['no']: f(r['line_USD']) for r in O}
        rows.append(dict(pack=name, lines=len(L), expected_USD=round(sum(usd[x['no']] for x in L)), questions=sum(bool(x.get('question')) for x in L), without_shop_page=sum(not x.get('seen_at') for x in L)))  # fmt: skip
    files['Quotes/overview.csv'] = text(rows)
    files['Quotes/questions.csv'] = text(asked)
    # drawn parts, for a partner who gives them to a shop
    D = []
    for r in S.rd('FirstLine/Making/parts.csv'):
        D.append(dict(where=r['place'], part=r['part'], pieces=r['pieces'], drawing=r['drawing'], page='', material=r['material'], blank=r['cut'], finish=finish(r['material'], bool(r['anodised'])), welded='yes' if r['welded'] else '', turned='yes' if r['turned'] else ''))  # fmt: skip
    sheet = {r['part']: r['page'] for r in S.rd('data/sheets.csv')}
    for d in D:
        d['page'] = sheet.get(d['part'], '')
    for c in CELLS:
        for r in S.rd(f'{c}/build/cut_list.csv'):
            size = ' x '.join(x for x in (r['thickness_or_diameter_mm'], r['width_mm'], r['length_mm']) if x)
            D.append(dict(where=c, part=r['parts'], pieces=r['pieces'], drawing=f'{c}/build/drawings.pdf', page=r['page'], material=r['material'], blank=f"{r['form']} {size}", finish=finish(r['material']), welded='', turned=''))  # fmt: skip
    files['Quotes/drawn_parts.csv'] = text([d | dict(quoted_each='', lead_time_days='') for d in D])
    todo = [a for a in asked if a['do'] == 'send']
    files['Quotes/Letter.md'] = f"""# Letters for the quotes of the first line

{MADE} **Not sent to anybody.** Our own expected prices stand only in [overview.csv](overview.csv): do not pass that file on. What stands in angle brackets is filled in by the person who sends it.

{table(rows, ['pack', 'lines', 'questions'], ['List', 'Lines', 'With a question of their own'])}

Every line of {up('FirstLine/order.csv', 'order.csv', 1)} stands in exactly one of these lists. [{NONE}.csv]({NONE}.csv) holds what is made here or comes with another line: no letter. {len(todo)} lines have a question of their own in the column question, {len(asked) - len(todo)} more lines that said "ask" need none, see [questions.csv](questions.csv).

## Letter for bought parts

> Subject: request for a quote, list <name of the list>
>
> Hello,
>
> we are building one automatic assembly line in Australia. Please quote the attached list. For each line we need:
>
> 1. the exact part number and maker that you offer. An equal part of another maker is welcome if you name it and send its data sheet
> 2. the price for the quantity in the list and for one piece, with currency and tax
> 3. the days from order until it leaves your store, and your days of holiday in the next three months
> 4. the answer to the question, where the column question has one
>
> Please name freight to <town, postcode>, Australia, once by air and once by sea, duty unpaid, and the size and weight of the packing. For anything with a battery, a pressure tank, glue or paint please send the safety data sheet and say how it travels.
>
> We want one piece of each part first and the rest after a trial. How long is the price valid, and what does a second batch within six weeks cost?
>
> Please answer by <date>. <Name, company, telephone>

## Letter for work to our drawings

> Subject: request for a quote, parts to drawing
>
> Hello,
>
> please quote the parts of the attached list to the drawings that it names (file and page). All sizes are in mm. Sizes without a tolerance: ISO 2768-m. Edges broken 0.2 to 0.5 mm. Welds: ISO 5817 level C in steel, ISO 10042 level C in aluminium. The finish stands in the list for each part.
>
> Please send: price for one and for the quantity of the list, time, the certificate of the material (EN 10204, 2.2, and 3.1 for parts marked welded), a report with the sizes that have a tolerance, and each place where you would like to change the drawing to make it cheaper. Do not change anything without a written yes.
>
> The first piece of each part comes alone and is measured here. Please start with the rest after our yes.
>
> Please answer by <date>. <Name, company, telephone>

List for this letter: [drawn_parts.csv](drawn_parts.csv), {len(D)} rows. The plan makes these parts in the own workshop. The list is for a partner who wants to give some of them away.

**Milling programs are not part of any request (F04).** A shop that asks for them gets the drawings.

## Letter for the own boards

> Hello,
>
> please quote boards with parts and assembly: Gerber and drill files, parts list with your shop numbers, and the placement file are attached. Four layers or two as the files say. Please check the turn of each part on the first board against the drawing and send a photo before you make the rest. Price for five and for the quantity of the list, time, and what you need from us?

Files: folder [electronics/board_house](../../../../electronics/board_house), made by `python electronics/positions.py`.

## Who gets a letter

Ask three suppliers for the ten dearest lines of each list, one for the rest. The names of shops that we have seen stand in the column seen_at.
"""
    return files, packs, asked


def handover(S, P, kg, heavy, R):
    O = S.rd('FirstLine/order.csv')
    files = {}
    spares = []
    for r in S.rd('inputs/spares.csv'):
        L = [o for o in O if re.search(r['item'], o['item'] + ' ' + o['what'] if 'motor M' in r['item'] else o['item'])]
        L = L or [o for o in O if re.search(r['item'], ' '.join((o['item'], o['what'], o['part_number'])))]
        spares.append(dict(part=r['part'], used_by=r['used_by'], keep=r['keep'], unit=r['unit'], lines_of_the_order=' '.join(o['no'] for o in L[:20]) + (' and more' if len(L) > 20 else ''), part_number='; '.join(dict.fromkeys(o['part_number'] for o in L if o['part_number']))[:160], why=r['why'], basis=r['basis'], on_the_shelf=''))  # fmt: skip
    files['Handover/Spares.csv'] = text(spares)
    M = [
        {k: r[k] for k in ('where', 'what', 'every', 'how', 'limit', 'basis')} | dict(last_done='', name='')
        for r in S.rd('inputs/maintenance.csv')
    ]
    files['Handover/Maintenance.csv'] = text(M)
    guess = sum(r['basis'] == 'assumption' for r in M)
    files['Handover/Maintenance.md'] = f"""# Maintenance and spare parts

{MADE} {NO} **{guess} of {len(M)} intervals are assumptions.** After three months write into [Maintenance.csv](Maintenance.csv) what was really needed. The books of the makers of bought parts go first.

Before any work: stop, open the main switch, own padlock, measure. The air tank of the motor cell and the feed of the cells do not follow the stop button.

{table(M, ['where', 'what', 'every', 'how', 'limit', 'basis'], ['Where', 'What', 'Every', 'How', 'Good if', 'Basis'])}

## Spare parts

What should lie on the shelf at the hand-over. The spare parts are **not** in the price plan, except the fuses, cutters and wheels.

{table(spares, ['part', 'used_by', 'keep', 'unit', 'lines_of_the_order', 'why', 'basis'], ['Part', 'Used by', 'Keep', 'Unit', 'Lines of order.csv', 'Why', 'Basis'])}
"""
    files['Handover/training.csv'] = text([dict(subject=r['subject'], who=r['for'], before=r['before'], shows=r['shows'], person='', shown_by='', date='', signature='') for r in S.rd('inputs/training.csv')])  # fmt: skip
    doc = S.rd('inputs/documents.csv')
    files['Handover/documents.csv'] = text([r | dict(applies='', done='') for r in doc])
    files['Handover/Documents.md'] = f"""# Papers that have to exist at the hand-over

{MADE} **Kinds of papers only. A local adviser says which law applies, whether a paper is needed, who has to issue it and in which form.** This list is no legal advice, and it can miss something.

{table(doc, ['kind', 'for', 'who_makes_it', 'in_this_repo', 'still_to_do'], ['Kind', 'For', 'Who makes it', 'What we have', 'Still to do'])}
"""
    lift = [dict(kg=r['kg'], where=r['where'], part=r['part'], lift='crane' if r['kg'] > 30 else 'two people or crane') for r in sorted(heavy, key=lambda r: -r['kg'])]  # fmt: skip
    files['heavy.csv'] = text(lift)
    names = P.name | NAMES
    W = sorted(({'what': f'{m} {names[m]}'.strip() if m not in CELLS else names[m], 'kg': round(kg[m])} for m in [*P.work, *CELLS]), key=lambda r: -r['kg'])  # fmt: skip
    pair = [r for r in W if r['kg'] > 30]
    top = lift[0]
    gear = [o for o in O if re.search(r'\b(hoist|sling|chain block|eye bolt|gantry crane)', o['item'], re.I)]
    files['Handover/Lifting.md'] = f"""# Lifting, transport and packing

{MADE} {NO} Weights are calculated from the drawings. Weigh each load before its first lift.

**{'Lifting gear on the order list: ' + ', '.join(o['item'] for o in gear) if gear else 'No hoist, sling or eye bolt stands on the order list yet'}.** A competent person chooses gear and lifting points. The plan below is a proposal.

## What needs a crane or two people

{len(lift)} single parts weigh more than 16 kg, {sum(r['kg'] > 30 for r in lift)} of them more than 30 kg. The heaviest is {top['where']}, {top['part']}, with {top['kg']:g} kg. All in [heavy.csv](../heavy.csv). One person alone lifts nothing above 16 kg.

## Finished machines and cells

{table(pair, ['what', 'kg'], ['Load', 'kg'])}

The other {len(W) - len(pair)} machines weigh 30 kg or less.

## Gear, proposed

1. Chain hoist and frame crane or shop crane for at least 500 kg: twice the weight of the heaviest single part, and more than each load below. The mill cell goes in two loads.
2. Four round slings of 1 t, two of 1 m and two of 2 m round, four shackles, eye bolts M8, M10, M12 and M16 of a known maker, edge guards. Each with its mark. The M16 are for the bed of the mill cell.
3. Pallet truck, roller boards, two levers, hard wood blocks.

## Way of each load

| Load | How |
|---|---|
| Mill cell | Take beam, spindle and doors off. Lift the bed alone with slings round its body, never by a rail or screw. Put the beam on in its place |
| Motor cell | Empty tank, take out laser source, filter box and strip coil. The floor plate carries the rest |
| Lathe cell | Slings round the bed. Take wheel, coolant and tray out before |
| Gauge cell | Lift the tool plate off and pack it alone: it is the measure of everything |
| {' and '.join(v for k, v in {'N01': 'Lift N01', 'N18': 'loader N18'}.items() if k in P.work)} | In the parts of heavy.csv, put together in the frame |
| All other machines | On their base plate, two people or crane |

The cells stand inside the line: put them in before the panels of the guard and before the machines above them. Free room at each hatch: {up('FirstLine/Frame/openings.csv', 'openings.csv', 1)}. Doors and floor plan: {up('Papers/Floor_plan.md', 'Floor_plan.md', 1)}.

## Packing

1. Drain oil, coolant and water. Empty the air tank. Take out batteries, wheels, cutters, probes and glass scales: each in its own box.
2. Shut the brakes and block each axis with a red block and a red label. A person takes them off before the first power and counts them.
3. Thin oil on bare steel, bag with a drying agent and a card that shows damp, air pressed out.
4. Screw the base plate to a board with feet. Straps over the base plate, never over an axis, a motor or a cable.
5. Box with a tip and a shock sticker. Outside: name, weight, middle of weight, this side up, number of the box out of how many.
6. In the box: test sheet, list of parts that lie loose, list of the red blocks.
7. After the journey: photo, stickers, then lines 1 to 4 of the test sheet again.

Boxes, trucks and insurance have not been quoted.
"""
    files['Handover/training.md'] = f"""# Instruction of the people

{MADE} Nobody works at the line before the lines that concern them are signed in [training.csv](training.csv). Two people learn everything that a technician has to know.

{table(S.rd('inputs/training.csv'), ['subject', 'for', 'before', 'shows'], ['What', 'Who', 'Before', 'Shows that it is understood by'])}
"""
    t = (H / 'Control/START.md').read_text(encoding='utf-8')
    heads = [h for h in re.findall(r'^## (.+)$', t, re.M)]
    slug = lambda h: re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-')
    rows = [
        dict(
            m=m,
            n=P.name.get(m, ''),
            a=up(f'Machines/{m}/README.md', 'what it does', 1),
            b=f'[test sheet](../Tests/{m}.md)',
        )
        for m in P.work
    ]
    files['Handover/Operating.md'] = f"""# Operating manual: where everything stands

{MADE} {NO} This page is the contents. The texts themselves were written before anything was built: correct them while the line is started.

## Read before you touch anything

1. {up(HERE + 'Risk_assessment.md', 'Risks', 1)} and the instruction [training.md](training.md)
2. {up('Electrical/Safety/settings.md', 'What each stop button, door and lock does', 1)}
3. {up('Electrical/Cells/README.md', 'What a stop button of the cells does, and what it does not', 1)}

## Computers, start and stop

{chr(10).join(f'- [{h}](../../../Control/START.md#{slug(h)})' for h in heads)}

## Cells

| Cell | What it does and how it is served | Wiring, stop, hatches | Test sheet |
|---|---|---|---|
{chr(10).join(f"| {NAMES[c]} | {up(f'{c}/README.md', 'README', 1)} | {up(f'{c}/electrical/README.md', 'electrical', 1)} | [sheet](../Tests/{c}.md) |" for c in CELLS)}
| Calibrator N22 | {up('Modules/N22/README.md', 'README', 1)} | {up('Modules/N22/hazards.csv', 'hazards', 1)} | [sheet](../Tests/N22.md) |

## Machines of the line

{table(rows, ['m', 'n', 'a', 'b'], ['Place', 'Name', 'Text', 'Test'])}

## By hand

- {up('Papers/Hand_steps_SB8.md', 'Crimps and screws of the board SB8', 1)}, {up('Papers/Insulation_test.md', 'insulation test', 1)}, {up('Papers/Fumes.md', 'hoods, gloves and fumes', 1)}
- [Maintenance and spare parts](Maintenance.md)

## Still missing

A page for each fault that the screen can show, with photos. It can only be written at the finished line.
"""
    return files, spares


def printing(S):
    """What the workshop prints, and how. The solid model is the drawing of these parts."""
    shapes, size = json.loads((H / 'Holders/shapes.json').read_text(encoding='utf-8')), {
        r['no']: r for r in S.rd('Holders/holders.csv')
    }
    for k in ('T1', 'G1', 'I1'):  # the heads of our own sensors
        shapes |= {
            f'{k}-{n}': s
            for n, s in json.loads((H / f'../electronics/{k}/holders/shapes.json').read_text(encoding='utf-8')).items()
        }
        for r in S.rd(f'../electronics/{k}/holders/holders.csv'):
            size[f"{k}-{r['no']}"] = r
            if k == 'I1':
                size[f"I1-tray-{r['no']}"] = dict(
                    r,
                    item=f"{r['item']}, tray for the board, model electronics/I1/tray.step",
                    size='17.6x56.5x3.5',
                    volume_cm3='1.22',
                )
    rows = []
    for r in S.rd('FirstLine/Making/parts.csv'):
        if 'printed' not in r['material']:
            continue
        cut = C.Counter(f'M{q[6]:g}' for q in shapes.get(r['part'], {}).get('holes', []) if q[0] == 'thread')
        h = size.get(r['part'], {})
        cm3 = f(h.get('volume_cm3'))
        dens = 1.07 if r['material'].startswith('ASA') else 1.27
        rows.append(dict(part=r['part'], place=r['place'], pieces=r['pieces'], material=r['material'], holds=h.get('item', ''), size_mm=h.get('size', ''), full_g=round(cm3 * dens, 1) if cm3 else '', threads_to_cut=' + '.join(f'{n} x {k}' for k, n in sorted(cut.items())), sheet='' if r['part'][1:].isdigit() else r['drawing']))  # fmt: skip
    kinds = C.Counter(r['material'] for r in rows)
    n = sum(int(f(r['pieces'])) for r in rows)
    threads = sum(
        int(k.split(' x ')[0]) * int(f(r['pieces'])) for r in rows for k in r['threads_to_cut'].split(' + ') if k
    )
    grams = sum(f(r['quantity']) for r in S.rd('FirstLine/order.csv') if r['item'] == 'printed holders')
    return {
        'Printing.csv': text(rows),
        'Printing.md': f"""# Printed parts

{MADE} {NO} The settings are assumptions until the test piece below has passed.

{n} pieces of {len(rows)} kinds: {', '.join(f'{v} x {k}' for k, v in kinds.most_common())}. All in [Printing.csv](Printing.csv). About {grams / 1000:.1f} kg of plastic by calculation. They are printed before the clock of the line starts, on the printer that stands on the order list.

**The solid model is the drawing.** Print from the STEP file with the number of the part. It lies in the folder that `python tools/package.py` makes for the partner, and `python design/src/partmodels.py FOLDER` makes it from this repository. Parts with a sheet have it named in the last column.

## Settings

{table(S.rd('inputs/printing.csv'), ['setting', 'PETG', 'ASA', 'why', 'basis'], ['Setting', 'PETG', 'ASA', 'Why', 'Basis'])}

## Rules

1. **First a test piece:** one holder with a thread and a pocket, five times (trial P08). Ten sizes within 0.3 mm. If not, change flow and shrinkage in the program of the printer and print again. Only then the others.
2. The largest flat face lies on the bed. An arm lies flat, so that its load does not pull the layers apart.
3. Holes for screws come out too small: drill them to size by hand.
4. {threads} threads are printed as plain holes with the core size. Cut them by hand with a tap, slowly and dry. In plastic a screw is tight when its head touches and a quarter of a turn is done. The torques of the machine lists are for metal and do not count here.
5. No support in pockets for sensors. If the printer needs one, take it out and try the sensor before the part goes to its machine.
6. Try each part with the sensor that it holds. The sensors come from many makers, and nobody has held one yet.
7. Write the number of the part on it with a paint pen.

## Safety

The nozzle has 250 °C, the bed up to 100 °C. ASA only with the chamber shut and the suction on. Do not leave the printer alone without a smoke alarm in the room.
""",
    }


def build(S, P):
    kg, heavy = weights(S)
    away = P.frame_out()  # the crane never lifts what the frame of the first line does not have
    heavy = [
        r
        for r in heavy
        if r['where'] in P.work or r['where'] in CELLS or r['where'].lower() == 'frame' and r['part'] not in away
    ]
    R = hazards(S, P, kg, heavy)
    V = validation()
    T, cells, M = sheets(S, P, V)
    F = {'hazards.csv': text(R), 'validation.csv': text(V), 'validation_cells.csv': text(cells)}
    F['fumes.csv'] = text([r for r in S.rd('Papers/fumes.csv') if r['place'] not in P.wait])
    el, E = electrician(S)
    F |= el
    q, packs, asked = quotes(S)
    F |= q
    h, spares = handover(S, P, kg, heavy, R)
    F |= h
    F |= printing(S)
    cnt = C.Counter(r['hazard'] for r in R)
    left = C.Counter(r['risk_left'] for r in R)
    hi = [r for r in R if r['needed_PL'] in 'de']
    known = {r['id']: r for r in S.rd('../planning/findings.csv')}
    open_ = sorted({x for r in R for x in r['finding'].split()}, key=lambda x: int(x[1:]))
    unknown = [r for r in R if r['risk_left'].startswith('unknown')]
    F['Risk_assessment.md'] = f"""# Risk assessment of the first line, draft for the consultant

{MADE} For the {len(P.work)} places that work, the four cells, their cabinet, the calibrator N22 and the workshop. The whole line of 56 machines has {up('Papers/Risk_assessment.md', 'its own draft')}.

Method: ISO 12100, needed performance level by the risk graph of ISO 13849-1. Made from the design data. **Not reviewed, not signed. A competent person must check, complete and sign it before anybody works on the line.**

- {len(R)} hazards: {', '.join(f'{k} {v}' for k, v in cnt.most_common())}. All in [hazards.csv](hazards.csv), as sheets for signature in [Hazards_to_sign.md](Hazards_to_sign.md).
- Risk that is left by our own judgement: {', '.join(f'{v} {k}' for k, v in sorted(left.items()))}. **"Unknown until measured" means: do not switch on before the named test has passed.**
- {len(hi)} need performance level d. A level that we have calculated is no proof.
- People enter the line for changing material and tools, cleaning and repair. They reach into a cell only through its hatches. Setting with an open door is not intended. If you want it, it needs an enabling switch and reduced speed, which are **not** designed.

## First: what could be far worse than we think

{table(unknown, ['no', 'where', 'hazard', 'how_it_can_happen', 'left_over', 'proof', 'finding'], ['No', 'Where', 'Hazard', 'How it can happen', 'What nobody knows', 'Test', 'Finding'])}

## Findings that belong to these hazards

{table([dict(id=x, t=known[x]['title'], s=known[x]['severity'], z=known[x]['state']) for x in open_ if x in known], ['id', 't', 's', 'z'], ['Finding', 'What', 'How bad', 'State'])}

## The hazards that need level d

{table(hi, ['no', 'where', 'hazard', 'how_it_can_happen', 'measure', 'proof'], ['No', 'Where', 'Hazard', 'How it can happen', 'Measure', 'Test'])}

## Safety functions that exist

Line: {up('Electrical/safety.csv')}, {up('Electrical/Safety/settings.md')}. Cells: {up('Electrical/Cells/settings.md')} and {', '.join(up(f'{c}/electrical/faults.csv', f'faults of {c}') for c in CELLS)}.

## Questions only a person can answer

1. A stop of the line stops the cells, a stop of the cells does not stop the line. Is that acceptable for your work?
2. Do cleaning or fault finding need moves with an open door or hatch?
3. Four places have one lock for each hatch and no second switch, or boards without approval (F113, F144, F148). Do you accept them, and with which condition?
4. Who is the laser safety officer, and who may judge metal dust?
5. Which rules of your state apply to the plant, the air tank and the used workshop machines?
6. Who gets a padlock, and who instructs new people?
"""
    P_ = ['# Hazards of the first line, sheets for signature', '', MADE, '', 'For the competent person. Each line is one entry of [hazards.csv](hazards.csv). Sign a line only after you have seen the evidence and the named tests have passed. An empty line means: not accepted. Nothing on these sheets is signed yet, and nobody may work on the line or in a cell before all of them are.', '']  # fmt: skip
    for haz in cnt:
        rows = [r for r in R if r['hazard'] == haz]
        ev = list(dict.fromkeys(e for r in rows for e in r['evidence'].split()))
        P_ += [f'## {haz}', '', 'Evidence: ' + ', '.join(up(e) if (H / e).exists() or e.startswith(HERE) else e for e in ev), '']  # fmt: skip
        P_ += ['| No | Where | How it can happen | S F P, level | Measure | Left over | Risk left | Tests | Name, signature, date |', '|---|---|---|---|---|---|---|---|---|']  # fmt: skip
        P_ += [f"| {r['no']} | {r['where']} | {r['how_it_can_happen']} | {r['S']} {r['F']} {r['P']}, {r['needed_PL']} | {r['measure']} | {r['left_over']} | {r['risk_left']} | {r['proof']} |  |".replace('\n', ' ') for r in rows] + ['']  # fmt: skip
    F['Hazards_to_sign.md'] = '\n'.join(P_)
    F[
        'Validation_plan.md'
    ] = f"""# Validation plan of the first line, draft

{MADE} {NO}

Order: first the electrician ([Electrician/tests.csv](Electrician/tests.csv)), then each cell alone, then the line, then both together. Each line is signed in [validation.csv](validation.csv) or [validation_cells.csv](validation_cells.csv). `python design/Control/release.py` keeps the signatures for the program: it does not start with a missing one.

## The line

{table(V, ['no', 'function', 'how', 'passes_if'], ['No', 'Function', 'How', 'Passes if'])}

{chr(10).join(f'''## {NAMES.get(w, w)}{chr(10)}{chr(10)}{table([r for r in cells if r['where'] == w], ['no', 'what', 'how', 'passes_if', 'tool'], ['No', 'What', 'How', 'Passes if', 'Tool'])}{chr(10)}''' for w in dict.fromkeys(r['where'] for r in cells))}"""
    done = S.rd('inputs/finished.csv')
    F['Finished.md'] = f"""# When is the first line finished?

{MADE} **This is a proposal. Owner and partner agree on it, or on something else, before the first order.** Nobody has agreed to it yet.

{table(done, ['no', 'condition', 'limit', 'basis'], ['No', 'Condition', 'Limit', 'Where it comes from'])}

- The 48 hours start again after a safety stop, a crash or a change of the program.
- A safety stop that a person makes to try it out does not count.
- What a missing condition means for money and time belongs into the contract and not here.

Signed for the owner: ____________________ Date: __________

Signed for the partner: ____________________ Date: __________
"""
    F['Tests/tests.csv'] = text(T)
    names = P.name | NAMES
    by = C.defaultdict(list)
    [by[r['sheet']].append(r) for r in T]
    order = [*P.work, *(o for o in ORDER if o in by)]
    file = lambda s: s.replace(' ', '_') + '.md'
    for s in order:
        L, name = by[s], names.get(s, 'Whole line' if s == 'Line' else s)
        info = ''
        if s in M:
            m = M[s]
            info = f"{m['kg']} kg, {m['axes']} axes, {m['screws']} screws, {m['steps']} steps to build. {up(f'Machines/{s}/README.md', 'Text', 1)}, {up(f'Machines/{s}/drawings.pdf', 'drawings', 1)}{', ' + up(f'Machines/{s}/wires.csv', 'wires', 1) if (H / f'Machines/{s}/wires.csv').exists() else ''}.\n\n"  # fmt: skip
        elif s in CELLS:
            info = f"{kg[s]:.0f} kg, {len(S.rd(f'{s}/data/axes.csv'))} axes. {up(f'{s}/README.md', 'Text', 1)}, {up(f'{s}/build/drawings.pdf', 'drawings', 1)}, {up(f'{s}/electrical/README.md', 'wiring', 1)}. **The group Safety comes first, as far as it goes without cutter, wheel, laser and heater. None of these four is switched on before the whole group has passed.**\n\n"  # fmt: skip
        F[f'Tests/{file(s)}'] = f"""# Test sheet: {name if s not in P.work else s + ', ' + name}

{MADE} Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

{info}{table([r | dict(e='') for r in L], ['no', 'group', 'what', 'limit', 'tool', 'e', 'e', 'e'], ['No', 'Group', 'What', 'Limit', 'Tool', 'Result', 'Name', 'Date'])}

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
"""
    F['Tests/README.md'] = f"""# Test sheets

{MADE} One sheet for each place that works, each cell and the line: {len(order)} sheets with {len(T)} lines. {NO} When is the line finished? [Finished.md](../Finished.md)

{table([dict(s=f'[{names.get(s, s) if s not in P.work else s}]({file(s)})', n=len(by[s]), w=names[s] if s in P.work else '') for s in order], ['s', 'w', 'n'], ['Sheet', 'Name', 'Lines'])}
"""
    F['README.md'] = f"""# Papers of the first line

{MADE} For the {len(P.work)} places that work, the four cells, their cabinet, the calibrator N22 and the workshop. **{NO}**

| For | File |
|---|---|
| Safety consultant | [Risk_assessment.md](Risk_assessment.md), [Hazards_to_sign.md](Hazards_to_sign.md) with {len(R)} hazards, [Validation_plan.md](Validation_plan.md), [fumes.csv](fumes.csv) |
| Licensed electrician | [Electrician](Electrician/README.md): mains, {len(E)} tests, colours |
| Owner and partner | [Finished.md](Finished.md): proposal when the line is finished. [Documents](Handover/Documents.md) that have to exist |
| Buying | [Letters and lists for the quotes](Quotes/Letter.md), {len(packs)} lists |
| People who test | [Test sheets](Tests/README.md), {len(order)} of them |
| Assembly, transport | [Lifting, transport and packing](Handover/Lifting.md), [heavy.csv](heavy.csv) |
| People who run it | [Operating manual, contents](Handover/Operating.md), [instruction](Handover/training.md), [maintenance and spare parts](Handover/Maintenance.md) |

These sheets are for both builds and stay where they are: {up('Papers/Floor_plan.md', 'floor plan')}, {up('Papers/Fumes.md', 'fumes')}, {up('Papers/Hand_steps_SB8.md', 'hand steps')}, {up('Papers/Insulation_test.md', 'insulation test')}, {up('Papers/Inspection_plan.md', 'inspection plan')}, {up('Papers/Step_drive.md', 'test of the step drive')}, {up('Papers/trials.csv', 'trials')}. Everything else in design/Papers is for the whole line of 56 machines.

Our own judgement stands in design/inputs: `cell_hazards.csv`, `cell_tests.csv`, `ask_questions.csv`, `spares.csv`, `maintenance.csv`, `training.csv`, `documents.csv`, `finished.csv`. Change it there and run the script again.
"""  # fmt: skip
    return {k: v if v.endswith('\n') else v + '\n' for k, v in F.items()}


def tools(S, T):
    """Every tool that a test sheet or the inspection list asks for has a source: a line of the order, somebody who brings it, or it is made here."""
    K, bad = {r['tool']: r for r in S.rd('inputs/test_tools.csv')}, []
    O = {r['item'] for r in S.rd('FirstLine/order.csv')}
    asked = C.defaultdict(list)
    for r in T:
        asked[r['tool']].append(f"{r['sheet']} {r['no']}")
    for r in S.rd('Parts/inspection.csv'):
        asked[r['tool']].append(f"inspection of {r['machine']}")
    for t, who in asked.items():
        if t in ('', 'none') or t.startswith(('as ', 'see ')) or t.endswith('.csv'):
            continue
        for x in [t] if t in K else t.split(', '):
            if x not in K:
                bad.append(f'nobody knows where the tool "{x}" comes from, asked for by {who[0]}')
            elif K[x]['from'] == 'order' and K[x]['on_the_order'] not in O:
                bad.append(f'the tool "{x}" should be in the line "{K[x]["on_the_order"]}", and the order has no such line')  # fmt: skip
    return sorted(set(bad))


def errors(S, P, F):
    """What is missing or wrong in the finished files F."""
    bad = []
    back = {k: list(csv.DictReader(io.StringIO(t))) for k, t in F.items() if k.endswith('.csv')}
    must = [*P.work, *CELLS, 'Cells cabinet', 'N22', 'Workshop']
    HZ, T = back['hazards.csv'], back['Tests/tests.csv']
    tests = {r['no'] for k in ('validation.csv', 'validation_cells.csv', 'Electrician/tests.csv') for r in back[k]} | {r['id'] for r in S.rd('../planning/trials.csv')}  # fmt: skip
    known = {r['id'] for r in S.rd('../planning/findings.csv')}
    bad += tools(S, T)
    if 'Tests/Frame.md' not in F or not any(r['sheet'] == 'Frame' for r in T):
        bad.append('Frame has no test sheet')
    for m in must:
        if not any(r['where'] == m for r in HZ):
            bad.append(f'{m} has no hazard')
        if f"Tests/{m.replace(' ', '_')}.md" not in F or not any(r['sheet'] == m for r in T):
            bad.append(f'{m} has no test sheet')
    for r in HZ:
        for t in r['proof'].split():
            if t not in tests:
                bad.append(f"hazard {r['no']}, {r['where']}: there is no test {t}")
        if not r['proof']:
            bad.append(f"hazard {r['no']}, {r['where']}: no test proves it")
        for e in r['evidence'].split():
            if not (e[len(HERE) :] in F if e.startswith(HERE) else (H / e).exists() or (H.parent / e).exists()):
                bad.append(f"hazard {r['no']}, {r['where']}: there is no file {e}")
        for x in r['finding'].split():
            if x not in known:
                bad.append(f"hazard {r['no']}, {r['where']}: there is no finding {x}")
        if r['needed_PL'] != papers.PL[int(r['S']), int(r['F']), int(r['P'])]:
            bad.append(f"hazard {r['no']}: level {r['needed_PL']} does not follow from S, F and P")
        if not r['measure'] or not r['risk_left']:
            bad.append(f"hazard {r['no']}, {r['where']}: measure or risk is empty")
    for k in ('validation_cells.csv', 'Tests/tests.csv', 'validation.csv'):
        for r in back[k]:
            if not (r.get('passes_if') or r.get('limit')) or not (r.get('what') or r.get('function')):
                bad.append(f"{k}: line {r.get('sheet', r.get('where', ''))} {r['no']} has no text or no limit")
            if r['result'] or r['name'] or r['date']:
                bad.append(f"{k}: line {r['no']} says that somebody has tested it")
    if any(r['checked_by'] or r['date'] for r in HZ):
        bad.append('hazards.csv says that somebody has signed')
    code = [w for w in P.wait if re.search(r'[-\d]', w)]
    wait = re.compile(r'(?<![\w-])(' + '|'.join(map(re.escape, sorted(code, key=len, reverse=True))) + r')(?![\w])')
    word = {w for w in P.wait if w not in code}
    for k, t in F.items():
        for x in sorted({m[1] for m in wait.finditer(t)}):
            bad.append(f'{k} names {x}, which waits')
        for r in back.get(k, []):
            if {r.get('where'), r.get('sheet'), r.get('place')} & word:
                bad.append(f'{k} has a line for a place that waits')
            if r.get('where') == 'Frame' and r.get('part') in P.frame_out():
                bad.append(f'{k} names a part that the frame of the first line does not have')
    O = S.rd('FirstLine/order.csv')
    placed = C.Counter(r['no'] for k, R in back.items() if k.startswith('Quotes/') and 'overview' not in k and 'questions' not in k and 'drawn' not in k for r in R)  # fmt: skip
    for r in O:
        if placed[r['no']] != 1:
            bad.append(f"order line {r['no']} stands in {placed[r['no']]} packs")
    items, groups = {r['item'] for r in O}, {r['group'] for r in O}
    for r in back['Quotes/questions.csv']:
        if len(r['question']) < 20 or r['do'] not in ('send', 'with', 'here') or r['do'] == 'send' and '?' not in r['question'] and 'lease quote' not in r['question']:  # fmt: skip
            bad.append(f"order line {r['no']}, {r['item']}: says ask, and nobody has written a question")
        if (r['do'] == 'with') != bool(r['bought_with']):
            bad.append(f"order line {r['no']}, {r['item']}: with which line does it come?")
        elif r['do'] == 'with' and re.search('"(.+)"', r['bought_with'])[1] not in items | groups:
            bad.append(f"order line {r['no']}, {r['item']}: there is no {r['bought_with']}")
    ask = {r['no'] for r in O if r['how'] == 'ask'}
    if ask != {r['no'] for r in back['Quotes/questions.csv']}:
        bad.append('questions.csv does not hold exactly the lines that say ask')
    for r in back['Handover/Spares.csv']:
        if not r['lines_of_the_order']:
            bad.append(f"spare part {r['part']}: no line of order.csv")
    for name in ('cell_hazards', 'cell_tests', 'maintenance', 'finished'):
        for r in S.rd(f'inputs/{name}.csv'):
            for s in filter(None, r['stands_in'].split(';')):
                p, _, phrase = s.partition('#')
                q = H / p
                if not q.exists() or phrase not in re.sub(r'\s+', ' ', q.read_text(encoding='utf-8-sig')).replace('**', '').replace('`', '') and phrase not in q.read_text(encoding='utf-8-sig'):  # fmt: skip
                    bad.append(f"inputs/{name}.csv, {r.get('where', '')} {r.get('no', r.get('hazard', r.get('what', '')))}: {p} no longer says {phrase!r}")  # fmt: skip
    for k, t in F.items():
        if k.endswith('.md'):
            for a in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)', t):
                q = (OUT / k).parent / a
                try:
                    inside = q.resolve().relative_to(OUT.resolve()).as_posix()
                except ValueError:
                    inside = None
                if not (inside in F if inside else q.exists()):
                    bad.append(f'{k}: the link {a} leads nowhere')
    return bad


def plant(P):
    """Mistakes and the words that the check has to say about them."""
    S = Source()
    good = build(S, P)
    ground = set(errors(S, P, good))
    rows = lambda p: Source().rd(p)
    cut = lambda R, **k: [r for r in R if any(r[a] != b for a, b in k.items())]

    def file(name, change):
        def run():
            F = dict(good)
            R = list(csv.DictReader(io.StringIO(F[name])))
            keep = list(R[0])
            F[name] = text(change(R), keep)
            return errors(S, P, F)

        return run

    def source(p, change):
        def run():
            s = Source({p: change(rows(p))})
            return errors(s, P, build(s, P))

        return run

    def put(R, i, **k):
        R[i] = R[i] | k
        return R

    H_, T_ = 'inputs/cell_hazards.csv', 'inputs/cell_tests.csv'
    first = lambda R, **k: next(i for i, r in enumerate(R) if all(r[a] == b for a, b in k.items()))
    ask = lambda R: next(i for i, r in enumerate(R) if r['how'] == 'ask' and r['item'] == 'set screw M4x5')
    waits = sorted(w for w in P.wait if w.startswith('N0') and '-' not in w)[0]
    n01 = P.work[-3]
    return ground, {
        'a place that works has no hazard': (file('hazards.csv', lambda R: cut(R, where=n01)), f'{n01} has no hazard'),
        'a cell has no hazard': (source(H_, lambda R: cut(R, where='Gauge')), 'Gauge has no hazard'),
        'the cabinet of the cells has no hazard': (
            source(H_, lambda R: cut(R, where='Cells cabinet')),
            'Cells cabinet has no hazard',
        ),
        'a machine has no test sheet': (
            file('Tests/tests.csv', lambda R: cut(R, sheet=n01)),
            f'{n01} has no test sheet',
        ),
        'the frame has no test sheet': (source(T_, lambda R: cut(R, where='Frame')), 'Frame has no test sheet'),
        'a test needs a tool that nobody has': (
            source(T_, lambda R: put(R, 0, tool='laser tracker')),
            'where the tool "laser tracker" comes from',
        ),
        'a test tool is not on the order': (
            source('FirstLine/order.csv', lambda R: cut(R, item='Machine level 200 mm')),
            'the tool "precision level" should be in the line',
        ),
        'the workshop has no test sheet': (
            source(T_, lambda R: cut(R, where='Workshop')),
            'Workshop has no test sheet',
        ),
        'a machine that waits stands in the hazards': (
            file('hazards.csv', lambda R: put(R, 0, where=waits)),
            f'names {waits}',
        ),
        'a machine that waits stands in a text': (
            source(H_, lambda R: put(R, 0, measure=f'as at {waits}')),
            f'names {waits}',
        ),
        'the tunnel stands in the heavy parts': (
            file('heavy.csv', lambda R: put(R, 0, where='Frame', part='Tunnel bearer')),
            'does not have',
        ),
        'Winding stands in the heavy parts': (
            file('heavy.csv', lambda R: put(R, 0, where='Winding')),
            'place that waits',
        ),
        'a hazard names a test that does not exist': (
            source(H_, lambda R: put(R, 0, proof='MO-99')),
            'there is no test MO-99',
        ),
        'a hazard has no test': (source(H_, lambda R: put(R, 0, proof='')), 'no test proves it'),
        'a file of the evidence is gone': (
            source(H_, lambda R: put(R, 0, evidence='Motors/gone.md')),
            'no file Motors/gone.md',
        ),
        'a finding does not exist': (source(H_, lambda R: put(R, 0, finding='F999')), 'no finding F999'),
        'a level is written lower': (
            file('hazards.csv', lambda R: put(R, first(R, needed_PL='d'), needed_PL='b')),
            'does not follow',
        ),
        'a number in a README has changed': (
            source(H_, lambda R: put(R, 0, stands_in='Motors/README.md#0.07 mW')),
            'no longer says',
        ),
        'a test has no limit': (source(T_, lambda R: put(R, 0, passes_if='')), 'no text or no limit'),
        'a trial that does not exist': (
            source(T_, lambda R: put(R, first(R, no='P15'), no='P99')),
            'no text or no limit',
        ),
        'a test sheet says passed': (
            file('Tests/tests.csv', lambda R: put(R, 5, result='passed')),
            'somebody has tested',
        ),
        'a hazard is signed': (file('hazards.csv', lambda R: put(R, 5, checked_by='me')), 'somebody has signed'),
        'an ask line has no question': (
            source('inputs/ask_questions.csv', lambda R: cut(R, items='set screw M4x5')),
            'nobody has written a question',
        ),
        'a new ask line of unknown kind': (
            source('FirstLine/order.csv', lambda R: put(R, ask(R), item='mystery part')),
            'nobody has written a question',
        ),
        'an order line stands in no pack': (file('Quotes/Own_boards.csv', lambda R: R[1:]), 'stands in 0 packs'),
        'an order line stands in two packs': (file('Quotes/Own_boards.csv', lambda R: [R[0], *R]), 'stands in 2 packs'),
        'it comes with a line that is gone': (source('inputs/ask_questions.csv', lambda R: put(R, first(R, items='PU hose 8 x 5.5'), with_line='net of the probe')), 'there is no the line'),  # fmt: skip
        'a spare part nobody has ordered': (
            source('inputs/spares.csv', lambda R: put(R, 0, item='unobtainium')),
            'no line of order.csv',
        ),
        'a link leads nowhere': (
            lambda: errors(S, P, good | {'README.md': good['README.md'] + '[x](gone.md)'}),
            'leads nowhere',
        ),
    }


def main():
    P = first_places.Places([])
    a = sys.argv[1:]
    if '--test' in a:
        ground, X = plant(P)
        blind = [n for n, (run, says) in X.items() if not any(says in b for b in set(run()) - ground)]
        print(f'planted faults found: {len(X) - len(blind)} of {len(X)}')
        [print('  not noticed:', b) for b in blind]
        return bool(blind)
    S = Source()
    F = build(S, P)
    bad = errors(S, P, F)
    there = {p.relative_to(OUT).as_posix() for p in OUT.rglob('*') if p.is_file()} if OUT.exists() else set()
    if '--check' in a:
        for k, t in F.items():
            if k not in there or (OUT / k).read_text(encoding='utf-8') != t:
                bad.append(f'{k} is not up to date')
        bad += [f'{k}: nobody writes this file' for k in sorted(there - set(F))]
    else:
        for k in there - set(F):
            (OUT / k).unlink()
        for k, t in F.items():
            (OUT / k).parent.mkdir(parents=True, exist_ok=True)
            (OUT / k).write_text(t, encoding='utf-8', newline='\n')
    n = lambda k: len(list(csv.DictReader(io.StringIO(F[k]))))
    print(f"papers of the first line: {len(F)} files, {n('hazards.csv')} hazards, {n('validation_cells.csv')} tests of the cells, {n('Tests/tests.csv')} lines on {sum(k.startswith('Tests/') and k.endswith('.md') for k in F) - 1} test sheets, {n('Quotes/questions.csv')} answers to ask, {len(bad)} faults")  # fmt: skip
    [print('  ', b) for b in bad[:60]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
