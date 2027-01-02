"""Writes docs/build-partner.md: what a build partner gets, in which order he may start what, and who closes each concern that is still open.

    python tools/partner.py            write the page
    python tools/partner.py --check    is it up to date, and does every finding that is not fixed have a gate, a person and a way out?
    python tools/partner.py --test     does the check notice planted faults?

People change planning/gates.csv and the words in this file. All numbers come from the lists.
"""

import collections as C
import csv
import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'design/src'))
import hall  # noqa: E402

PAGE = ROOT / 'docs/build-partner.md'
LINE = 'design/FirstLine/'
OUT = 'not in v1'
GATES = {
    'A': ('Before anybody orders in quantity', 'The scope is frozen, the shops have answered, the people who sign have read the papers'),
    'B': ('Before the parts of a cell are ordered', 'The trials of that cell on the bench have passed'),
    'C': ('Before a cell gets power', 'Safety circuit, laser box, wheel guard and dust plan are signed by people who may judge them'),
    'D': ('Before a cell makes parts of the line', 'The cell has shown on real parts what the calculation promises'),
    'E': ('Before the line gets power', 'The electrician has measured, and every line of the validation plan for power and motion is signed'),
    'F': ('Before the handover', 'The line has made real products, and each machine has passed its test sheet'),
}  # fmt: skip


def read(p):
    return list(csv.DictReader(open(ROOT / p, encoding='utf-8-sig', newline='')))


def f(x):
    return float(x or 0)


def usd(x):
    return f'US${x:,.0f}'


def faults(gates, findings, trials):
    """What is wrong with the list of gates."""
    bad = []
    seen = C.Counter(r['finding'] for r in gates)
    state = {r['id']: r for r in findings}
    bad += [f'{k} stands {n} times in gates.csv' for k, n in seen.items() if n > 1]
    bad += [f'{r["id"]} is not fixed and has no gate' for r in findings if r['state'] != 'fixed' and not seen[r['id']]]
    for r in gates:
        q = state.get(r['finding'])
        if not q:
            bad.append(f'gates.csv: there is no finding {r["finding"]}')
            continue
        if q['state'] == 'fixed':
            bad.append(f'{r["finding"]} is fixed and needs no gate')
        if r['gate'] not in GATES and r['gate'] != OUT:
            bad.append(f'{r["finding"]}: unknown gate {r["gate"]}')
        if not r['closes'].strip() or not r['fallback'].strip():
            bad.append(f'{r["finding"]}: nobody closes it, or there is no way out')
        if q['severity'] == 'danger' and r['gate'] == 'F':
            bad.append(f'{r["finding"]} can hurt somebody and would only be closed at the handover')
        if (r['gate'] == OUT) != (r['closes'] == 'nobody'):
            bad.append(f'{r["finding"]}: only what is not in v1 is closed by nobody')
    known = {r['id'] for r in trials}
    for r in findings:
        bad += [f'{r["id"]} names the trial {w}, which does not exist' for w in r['done_when'].replace(',', ' ').replace('.', ' ').split() if w[0] == 'P' and w[1:].isdigit() and w not in known]  # fmt: skip
    return bad


def money():
    """[(what, US$, where from)]: everything that somebody has to pay until the line stands, and not only the parts."""
    order = C.Counter()
    for r in read(LINE + 'order.csv'):
        kind = {'workshop-buy': 'workshop', 'fill': 'fill', 'trials': 'trials', 'engineering': 'trials'}.get(
            r['group'], 'parts'
        )
        order[kind] += f(r['line_USD'])
    order['parts'] = next(f(r['here_USD']) for r in read(LINE + 'price.csv') if r['why'].startswith('with freight'))
    cost = {r['name']: r for r in read('design/data/cost_lines.csv')}
    rate = {r['name']: f(r['each_USD']) for r in cost.values() if r['group'] == 'labour'}
    rate['welder'] = rate['machinist']  # assumed: no page read for this one
    rate['electrician'] = f(cost['Licensed electrician, connection and certificate']['each_USD'])
    rate['assembler, late shift'] = rate['assembler'] * 1.15  # assumed: 15 % more for the late shift
    tasks = read(LINE + 'Plan/before.csv')
    hours = C.Counter()
    for r in tasks:
        hours[r['who'].split(' x ')[-1]] += f(r['hours'])
    crews = read(LINE + 'Plan/crews.csv')
    crew = min(crews, key=lambda r: f(r['pay_USD']))
    first = min(dt.date.fromisoformat(r['start']) for r in tasks)
    start = max(dt.date.fromisoformat(r['end']) for r in tasks)
    months = ((start - first).days + f(crew['p95_days'])) / 30.4
    paid = ('Risk assessment and safety validation', 'Licensed electrician, connection and certificate', 'Checking and signing drawings', 'Quotes and confirming part numbers', 'Preparation and buying before the build', 'Try-out of the bus drivers, screens, picture programs')  # fmt: skip
    site = ('Electricity', 'Skips and waste oil', 'Temporary power boards, lights, barriers, small works')
    rent = f(cost['Rent for the build']['mid_USD']) / 3
    return (
        [
            ('Parts and material of line and cells, with freight, spares and reserve', order['parts'], 'first list, [order.csv](../design/FirstLine/order.csv)'),
            ('Workshop: used mills, saw, welder, bench lathe, lifting and measuring tools', order['workshop'], 'same list, group workshop-buy. It stays usable afterwards'),
            ('Pieces for the trials, first fill of materials', order['trials'] + order['fill'], 'same list'),
            (f'People before the clock: trials, cells, motors, cabinets, {sum(hours.values()):,.0f} hours', sum(n * rate[k] for k, n in hours.items()), '[before.csv](../design/FirstLine/Plan/before.csv), hours are assumed'),
            (f'People on the clock, {crew["crew"]} of them', f(crew['pay_USD']), '[crews.csv](../design/FirstLine/Plan/crews.csv)'),
            ('Consultant, electrician, checking of drawings, buying, first start of the programs', sum(f(cost[k]['mid_USD']) for k in paid), 'cost_lines.csv, mostly guesses'),
            (f'Hall of 350 m2 for {months:.0f} months', rent * months, 'cost_lines.csv has 3 months, the plan needs more'),
            (f'Cooling of {hall.needed()["hall"]} kW, if the hall has none', f(cost['Cooling of the hall']['mid_USD']), 'cost_lines.csv, unit from a shop, the work is a guess'),
            ('Electricity, waste, small works in the hall', sum(f(cost[k]['mid_USD']) for k in site), 'cost_lines.csv'),
        ],
        first,
        start,
        crew,
    )  # fmt: skip


def page():
    gates, find = read('planning/gates.csv'), {r['id']: r for r in read('planning/findings.csv')}
    order, places = read(LINE + 'order.csv'), read('planning/first_line.csv')
    pay, first, start, crew = money()
    waits = [r['place'] for r in places if r['state'] == 'waits']
    option = [r['place'] for r in places if r['state'] == 'option']
    ask = [r for r in order if r['how'] == 'ask']
    guess = [r for r in order if r['price_is'] == 'guess']
    late = (start - first).days / 7
    n = C.Counter(r['gate'] for r in gates)
    O = [
        '# For a build partner',
        '',
        'Made by `python tools/partner.py`. Change [planning/gates.csv](../planning/gates.csv) or the script and not this page.',
        '',
        '**Everything here is designed, calculated and simulated. Nothing has been built, bought or measured, and nobody has signed anything.** This page says what v1 is, what you get, what you may start when, and who closes each concern that is still open.',
        '',
        '## What v1 is',
        '',
        f"- **In:** {len(read(LINE + 'Making/machines.csv')) - 1} kinds of machines in one frame, the four cells for motors, milling, turning with grinding, and measuring, their cabinets, the guard, the control program, and the workshop to build it all. The list is [design/FirstLine](../design/FirstLine/README.md).",
        f'- **Out:** {len(waits)} places that wait and {len(option)} options ([first_line.csv](../planning/first_line.csv), [options](options.md)), the long mill, the axis cell and the tray lift. Their folders are in this repository too. Do not quote or build from them.',
        '- **The first product** is the small board SB8. Other products need options.',
        '',
        '## How to contract it',
        '',
        'We do not advise a fixed price for the whole today. A first paid step can be fixed now. It answers what no file can answer.',
        '',
        '| Step | What it holds | Ends at gate |',
        '|---|---|---|',
        '| 1 | Quotes for every line, review of drawings and papers by the people who will sign, the trials on the bench, corrections, a frozen revision | A and B |',
        '| 2 | Workshop, frame and guard, power cabinet with the safety controller, then the cells one after another: motor cell, mill cell, lathe cell, gauge cell | C and D |',
        '| 3 | Parts of the line, machines, cabinets, wiring | E |',
        '| 4 | First moves, safety validation, first products, acceptance, papers, training | F |',
        '',
        'Frame and guard come before the first cell. The cells stand in the frame, and no cell may run while the guard is open or somebody is inside ([F261](../planning/findings.csv)).',
        '',
        'Order and make parts only from the newest folder that `tools/package.py` has made. START_HERE.md in it names its version: write that into every order. A set of drawings counts when the person named in step 1 has signed its row in DRAWINGS.csv. After a change there is a new folder, and its CHANGED.csv says which drawings, lists and models differ from the last one.',
        '',
        '## The gates',
        '',
        '| Gate | When | What has to be true | Open concerns |',
        '|---|---|---|---:|',
    ]  # fmt: skip
    O += [f'| {k} | {a} | {b} | {n[k]} |' for k, (a, b) in GATES.items()]
    O += [
        '',
        'The cells have open points of their own, each with a gate too: `open_points.csv` in the `build` folder of [Motors](../design/Motors/build/open_points.csv), [Mill](../design/Mill/build/open_points.csv), [Lathe](../design/Lathe/build/open_points.csv) and [Gauge](../design/Gauge/build/open_points.csv).',
        '',
        '## Where to find what',
        '',
        '| You want to | Start here |',
        '|---|---|',
        '| Quote | [order.csv](../design/FirstLine/order.csv), [letters and lists for each shop](../design/FirstLine/Papers/Quotes/Letter.md), [every made part](../design/FirstLine/Making/parts.csv) |',
        '| Plan the work | [the steps from an empty hall to a running line](../design/FirstLine/README.md), [the tasks before the clock](../design/FirstLine/Plan/before.csv), [the line day by day](../design/FirstLine/Plan/line.csv) |',
        '| Make parts | [frame](../design/FirstLine/Making/frame_cuts.csv), [cut list](../design/FirstLine/Making/cut_list.csv), [printed parts](../design/FirstLine/Papers/Printing.md), metal for our own [linear units](../design/FirstLine/Making/units_cut.csv), [parts that a shop hardens](../design/Parts/harden.csv), and the `build` folder of each cell |',
        '| Prove that it is safe | [risk assessment](../design/FirstLine/Papers/Risk_assessment.md), [hazards to sign](../design/FirstLine/Papers/Hazards_to_sign.md), [validation plan](../design/FirstLine/Papers/Validation_plan.md), [electrician](../design/FirstLine/Papers/Electrician/README.md) |',
        '| Test the machines | [test sheets](../design/FirstLine/Papers/Tests/README.md) |',
        '| Hand it over | [when it counts as finished](../design/FirstLine/Papers/Finished.md), [papers that have to exist](../design/FirstLine/Papers/Handover/Documents.md), [operating](../design/FirstLine/Papers/Handover/Operating.md), [maintenance](../design/FirstLine/Papers/Handover/Maintenance.md), [lifting](../design/FirstLine/Papers/Handover/Lifting.md) |',
        '',
        '## Which file is right when two differ',
        '',
        '1. The signed drawing: sizes, depths, fits, threads, finish.',
        '2. The solid model of the part: shape. A printed part has no sheet, so there its model is the drawing. `python design/src/partmodels.py FOLDER` makes a STEP file for each made part. They are not in git.',
        '3. The lists in [design/FirstLine](../design/FirstLine/README.md): what, how many, from whom, in which order.',
        '4. All other lists in `design`. They describe the study of the whole line with 56 machines.',
        '',
        'Tell us about every difference. A blank, a route or a milling program in our lists is a proposal: choose your own.',
        '',
        '## What it costs',
        '',
        'All sums are calculated in US$ without tax. The limit of 150,000 that other pages name is for the first row only.',
        '',
        '| What | US$ | From |',
        '|---|---:|---|',
    ]  # fmt: skip
    O += [f'| {a} | {b:,.0f} | {c} |' for a, b, c in pay]
    total = sum(b for _, b, _ in pay)
    O += [
        f'| **Together** | **{total:,.0f}** | without your profit, tax and insurance |',
        '',
        f"- {len(ask)} of {len(order):,} lines have no shop yet and need a quote. {len(guess)} lines rest on a guessed price, together {usd(sum(f(r['line_USD']) for r in guess))}.",
        '- Aluminium is priced as an import of 3 t. Bought in Australia it costs US$9,800 to 21,000 more ([F176](../planning/findings.csv)).',
        '- The third used mill is not on the list. It is the way back if the mill cell fails trial P17, P18 or P31.',
        '',
        '## How long it takes',
        '',
        f"By calculation the work before the clock takes {late:.0f} weeks from the first trial, and the line then stands in {f(crew['p95_days']):.1f} days in 19 of 20 simulated runs with {crew['crew']} people. The dates in [order_dates.csv](../design/FirstLine/order_dates.csv) start on {first}. If you start later, all of them move.",
        '',
        '## What only people can settle',
        '',
        '- **Signatures:** a laser safety officer, a licensed electrician, a person who may judge machine safety, a person for the wheel guard and the dust, an engineer for frame and anchors.',
        '- **Milling programs:** ours are held back until a machinist has read them ([F04](../planning/findings.csv)). Write your own from the solid models, or ask for them for a review.',
        '- **Law:** which rules of your country apply, what has to be registered, and which declarations the owner needs. We name kinds of papers and no laws.',
        '- **The hall:** floor, mains, cooling, way out for fumes, access for a truck. ' + hall.sentence() + ' ' + hall.advice(),
        '',
        '## Every concern that is still open',
        '',
        'The number leads to [findings.csv](../planning/findings.csv), which says what the problem is and when it counts as closed.',
    ]  # fmt: skip
    for k, (a, _) in GATES.items():
        O += ['', f'### Gate {k}: {a[0].lower() + a[1:]}', '', '| Finding | Concern | Closed by | If it does not work |', '|---|---|---|---|']  # fmt: skip
        O += [f"| {r['finding']} | {find[r['finding']]['title']} | {r['closes']} | {r['fallback']} |" for r in gates if r['gate'] == k]  # fmt: skip
    away = [r['finding'] for r in gates if r['gate'] == OUT]
    O += ['', f"Not in v1, so nobody has to close them now: {', '.join(away)}.", '']
    return '\n'.join(O)


def test():
    """Every planted fault has to be noticed."""
    G, F, T = read('planning/gates.csv'), read('planning/findings.csv'), read('planning/trials.csv')
    danger = next(r['finding'] for r in G for q in F if q['id'] == r['finding'] and q['severity'] == 'danger' and r['gate'] in GATES)  # fmt: skip
    fixed = next(r['id'] for r in F if r['state'] == 'fixed')
    plant = {
        'a finding without a gate': (G[1:], F, T),
        'a finding twice': (G + G[:1], F, T),
        'a gate for a fixed finding': (G + [dict(G[0], finding=fixed)], F, T),
        'an unknown finding': (G + [dict(G[0], finding='F999')], F, T),
        'an unknown gate': ([dict(G[0], gate='Z')] + G[1:], F, T),
        'nobody closes it': ([dict(G[0], closes='')] + G[1:], F, T),
        'no way out': ([dict(G[0], fallback=' ')] + G[1:], F, T),
        'danger left until the handover': ([dict(r, gate='F') if r['finding'] == danger else r for r in G], F, T),
        'moved out of v1 without a word': ([dict(G[0], gate=OUT)] + G[1:], F, T),
        'a trial that does not exist': (G, F, [r for r in T if r['id'] != 'P15']),
    }
    base = set(faults(G, F, T))
    missed = [k for k, v in plant.items() if not set(faults(*v)) - base]
    print(f'planted faults noticed {len(plant) - len(missed)} of {len(plant)}', *missed)
    return not missed


def main():
    if '--test' in sys.argv:
        raise SystemExit(not test())
    bad = faults(read('planning/gates.csv'), read('planning/findings.csv'), read('planning/trials.csv'))
    bad += hall.faults()
    text = page()
    if '--check' in sys.argv:
        if not PAGE.exists() or PAGE.read_text(encoding='utf-8') != text:
            bad.append('docs/build-partner.md is old: run python tools/partner.py')
    else:
        PAGE.write_text(text, encoding='utf-8', newline='\n')
    print(*bad, sep='\n')
    print(f'gates: {len(read("planning/gates.csv"))} concerns, wrong {len(bad)}')
    raise SystemExit(bool(bad))


if __name__ == '__main__':
    main()
