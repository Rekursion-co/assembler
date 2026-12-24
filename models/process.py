"""Process: does the control plan give each job the time, force and heat it needs?

Most answers are NO DATA. These jobs can only be proven on a bench, and each names its trial.
"""

import re

from models.lib import DESIGN, data, judge, missing, num, rows

exists = lambda p: (DESIGN / p).exists()

AREA = 'process'


def commanded():
    plan = {a for m in data('Control/plant.json')['machines'].values() for a in m['axes']}
    # small motors without a drive are switched on and off like a lamp
    plan |= {r['output'].split(' ')[0] for r in rows('Control/actions.csv') if r['action'] in ('on', 'pulse')}
    driven = [r['axis'] for r in rows('data/axes.csv') if r['type'] in ('servo', 'micro', 'gear', 'solenoid')]
    gone = [a for a in driven if a not in plan and a.replace(' ', '') not in plan]
    return judge(
        'process.axes_commanded',
        AREA,
        'Driven axes the control plan never moves',
        len(gone),
        'axes',
        0,
        'lower',
        ', '.join(gone[:6]),
        'data/axes.csv against Control/plant.json',
    )


def orders():
    """Outputs that are wired but that no list ever switches, because nobody has decided when."""
    left = sorted({(r['machine'], r['output']) for r in rows('Control/actions.csv') if r['rule'] == 'open'})
    return judge(
        'process.orders_open',
        AREA,
        'Wired outputs without a decision when they switch',
        len(left),
        'outputs',
        0,
        'lower',
        ', '.join(' '.join(x) for x in left[:4]),
        'Control/actions.csv',
    )


def nozzle():
    has = any('acuum' in w['device'] for w in rows('Machines/N08/wires.csv'))
    return judge(
        'process.nozzle_vacuum',
        AREA,
        'The placing machine N08 can switch and check its vacuum',
        1 if has else 0,
        'yes/no',
        1,
        'higher',
        'N08',
        'Machines/N08/wires.csv',
    )


def cutting():
    """Way of the tool for each turn of saw and lathe, from the job lists. The step with most feed counts."""
    out = []
    for id_, m, spindle, feed, a, b, most, why in (
        ('process.saw_feed', 'H-Stock-saw', 'R6', 'Z5', 0, -56, 3.0, '60 teeth at 0.05 mm'),
        ('process.lathe_feed', 'H-Turning', 'R5', 'X1', -10, -14.1, 0.08, 'parting tool of 2 mm in aluminium'),
    ):
        steps = {}
        for r in rows(f'Machines/{m}/moves.csv'):
            if '(way back)' not in r['sequence']:
                steps.setdefault((r['sequence'], r['step']), {})[r['axis'].split('/')[1]] = r
        worst = 0.0
        for q in steps.values():
            if feed not in q:
                continue
            x, y = num(q[feed]['start']), num(q[feed]['target'])
            into = (y < x) == (b < a) and min(x, y) < a  # moves on into the metal
            turns = abs(num(q[spindle]['target']) - num(q[spindle]['start'])) / 360 if spindle in q else 0
            if into:
                worst = max(worst, abs(y - x) / turns if turns else 999.0)
        out.append(
            judge(
                id_,
                AREA,
                f'Feed of {m} for each turn of its spindle',
                worst,
                'mm',
                most,
                'lower',
                m,
                why,
                'Speed and coolant have to be proven with ten cuts.',
            )
        )
    return out


def consumables():
    """Every bought part of the first product stands on the list under its order code, in a quantity for at least five products. Steel, plastic and paste by their names."""
    bill = rows('Product/SB8/parts.csv') if exists('Product/SB8/parts.csv') else []
    if not bill:
        gone = ['no product is chosen']
    else:
        fill = [
            (f"{r['name']} {r['what']}".lower(), num(r['quantity']) or 0)
            for r in rows('data/cost_lines.csv')
            if r['name'].startswith('First fill')
        ]
        lead = rows('Product/SB8/leads.csv')[0]
        need = {
            'solder paste': ('solder paste', 1),
            'stencil': ('stencil for board sb8', 1),
            'filament': ('filament petg', 1),
            'bare boards': ('bare boards sb8', 5),
            'terminals': (lead['terminal'].split()[-1].lower(), 5 * 2 * int(lead['number'])),
            'wire': (
                ' '.join(lead['wire'].lower().split()[:3]),
                5 * int(lead['number']) * float(lead['length_mm']) / 1000,
            ),
            'lamp': ('led 0805 green', 45),
            'resistor': ('resistor 10k 0805', 45),
            'insert': ('insert m3x5.7', 20),
            **{
                r['part']: (
                    r['order_code'].split(' ', 2)[-1].lower() if 'ISO' in r['order_code'] else r['order_code'].lower(),
                    5 * int(r['number']),
                )
                for r in bill
                if re.match(r'^(J|P|SC)\d', r['part'])
            },
        }
        gone = [k for k, (w, n) in need.items() if sum(q for t, q in fill if w in t) < n]
    return judge(
        'process.consumables',
        AREA,
        'Materials for the first product that nobody buys, or too few for five products',
        len(gone),
        'kinds',
        0,
        'lower',
        ', '.join(gone),
        'Product/SB8/parts.csv and leads.csv against data/cost_lines.csv',
    )


def line_list():
    """Every job of the list for the line has a machine list behind it, and its machines stand still for each other where the list says so."""
    T = rows('inputs/line.csv')
    P = data('Control/plant.json')['machines']
    Q = data('Control/products.json')
    names = [r['step'] for r in T]
    bad = []
    for i, r in enumerate(T):
        m, j = r['machine'], r['job']
        have = {**P.get(m, {}).get('moves', {}), **Q.get(m, {}).get('moves', {})}
        if m and not have.get(j):
            bad.append(f"{r['step']}: no list {j}")
        if any(n not in names[:i] for n in r['needs'].split()):
            bad.append(f"{r['step']}: needs a step that does not come before it")
        if r['at'] and r['step'] not in {
            s for w in Q.get(r['at'].split('@')[0], {}).get('waits', {}).values() for s in w.values()
        }:
            bad.append(f"{r['step']}: its neighbour does not wait")
    if len(T) < 10:
        bad.append('hardly any steps')
    return judge(
        'process.line_list',
        AREA,
        'Steps of the line that nobody can start',
        len(bad),
        'steps',
        0,
        'lower',
        ', '.join(bad[:4]),
        'inputs/line.csv against Control/plant.json and products.json',
    )


def screw_check():
    """N11 leaves the last turn to a person. Eight simulated screws, good and bad: does the rule on the form (turns until the click) tell them apart?"""
    P = (
        data('Control/products.json').get('N11', {}).get('moves', {}).get('SB8')
        or data('Control/plant.json')['machines']['N11']['moves']['nominal']
    )
    full = min(m['to'].get('N11/Z3', 0.0) for m in data('Control/plant.json')['machines']['N11']['moves']['nominal'])
    left = (
        min(m['to'].get('N11/Z3', 0.0) for m in P if 'N11/R4' in m['to']) - full
    ) / 0.5  # turns of M3 before the head touches
    form = (
        [r for r in rows('Papers/hand_steps_form.csv') if r['step'] == 'TQ1']
        if exists('Papers/hand_steps_form.csv')
        else []
    )
    if not form or not any('Tool for products: torque screwdriver' in r['name'] for r in rows('data/cost_lines.csv')):
        return judge(
            'process.screw_check',
            AREA,
            'Bad screws that the rule of work step TQ1 lets pass',
            8,
            'screws',
            0,
            'lower',
            'no tool or no form',
            'Papers/hand_steps_form.csv',
        )
    lo, hi = num(form[0]['least']), num(form[0]['most'])
    up = 0.1  # turn from touching to 0.5 Nm: board, washer face and screw are stiff
    spread = 0.2  # turn: 0.1 mm in the height of the foot or of the feeder
    good = [left + up + d for d in (-spread, 0.0, spread)]
    bad = [
        0.1,
        0.5 * left,
        left - 0.5,
        99.0,
        99.0,
    ]  # crooked, screw too long for the hole, chip under the thread, insert turns, thread gone
    wrong = sum(not lo <= t <= hi for t in good) + sum(lo <= t <= hi for t in bad)
    return judge(
        'process.screw_check',
        AREA,
        'Simulated screws, good and bad, that the rule of work step TQ1 judges wrongly',
        wrong,
        'screws',
        0,
        'lower',
        f'{left:.1f} turns left by N11, window {lo:g} to {hi:g}',
        'Control/products.json, Papers/hand_steps_form.csv. Height of the parts within 0.1 mm is an assumption',
        'The torque itself is trial P06.',
    )


def crimp_rule():
    """The form for the crimps asks for the limits of the maker, and N07 bares the wire inside his window."""
    L = {r['value_of']: r for r in rows('Papers/hand_steps_form.csv')} if exists('Papers/hand_steps_form.csv') else {}
    lead = rows('Product/SB8/leads.csv') if exists('Product/SB8/leads.csv') else []
    maker = dict(height=(0.91, 0.99), pull=57.9, bare=(2.54, 2.92))  # sheet ATS-639004500 for 43030-0001 on AWG 20
    bad = []
    for k in ('height left', 'height right'):
        if k not in L or num(L[k]['least']) < maker['height'][0] or num(L[k]['most']) > maker['height'][1]:
            bad.append(k)
    if 'pull, 5 s' not in L or not 0.4 * maker['pull'] <= num(L['pull, 5 s']['least']) <= 0.7 * maker['pull']:
        bad.append('pull')
    bad += [r['lead'] + ' bared length' for r in lead if not maker['bare'][0] <= num(r['strip_mm']) <= maker['bare'][1]]
    bad += [] if lead else ['no lead chosen']
    bad += [
        t
        for t in ('crimp height micrometer', 'force gauge')
        if not any(t in r['name'] for r in rows('data/cost_lines.csv'))
    ]
    return judge(
        'process.crimp_rule',
        AREA,
        'Crimp checks that are missing or wider than the maker of the terminal allows',
        len(bad),
        'checks',
        0,
        'lower',
        ', '.join(bad),
        'Papers/hand_steps_form.csv, Product/SB8/leads.csv. Limits: Molex sheet ATS-639004500',
        'Whether N07 keeps them is trial P01.',
    )


def hand_test():
    """Every lead of the line passes a person with the 250 V tester: work step, limit and form exist, and the list of the line sends it there."""
    bad = []
    if not exists('Papers/Insulation_test.md') or 'Work step HV1' not in (
        DESIGN / 'Papers/Insulation_test.md'
    ).read_text(encoding='utf-8'):
        bad.append('no work step')
    form = rows('Papers/insulation_form.csv') if exists('Papers/insulation_form.csv') else []
    if not form or any((num(r['limit_Mohm']) or 0) <= 0 for r in form):
        bad.append('no form with limits')
    bad += [
        r['step']
        for r in rows('inputs/line.csv')
        if r['machine'] in ('E-Harness', 'E-Distribution') and 'HV' not in r['after']
    ]
    return judge(
        'process.hand_test',
        AREA,
        'Leads and wiring that skip the insulation test by hand',
        len(bad),
        'gaps',
        0,
        'lower',
        ', '.join(bad),
        'Papers/Insulation_test.md, insulation_form.csv and inputs/line.csv',
        'Whether a person finds ten spoiled samples is trial T17.',
    )


def run():
    trial = lambda id, question, how, note: missing('process.' + id, AREA, question, how, note)
    return [
        commanded(),
        orders(),
        nozzle(),
        *cutting(),
        consumables(),
        line_list(),
        hand_test(),
        screw_check(),
        crimp_rule(),
        trial(
            'crimp',
            'Crimp height and pull-out force of N07',
            'bench trial, 30 leads',
            'Terminal Molex 43030-0001 on UL1007 AWG 20. Limits in Product/SB8/README.md, checks in Papers/Hand_steps_SB8.md. No lead has been made.',
        ),
        trial(
            'paste',
            'Paste height and position after N16',
            'bench trial, 30 boards',
            'Stencil, trial board, frame and alignment are ready in design/Stencils, the openings of the first product in Product/SB8. Nobody has printed yet.',
        ),
        trial(
            'reflow',
            'Temperature curve on the board in N09',
            'thermocouple on a coupon, 30 runs',
            'See heat.oven_program and heat.solder_curve.',
        ),
        trial(
            'pick',
            'Parts lost by the nozzle of N08',
            '1,000 picks',
            'Vacuum, valve and sensor are switched and tested in the simulation only.',
        ),
        trial(
            'coil',
            'Tension and resistance of coils from E-Winder',
            '5 coils per recipe',
            'The number of turns comes from the study, no coil has been wound.',
        ),
        trial('cutting', 'Force and finish of sawing, parting and milling', '10 cuts each', 'See process.saw_feed.'),
        trial(
            'screwing',
            'Torque reached by N11',
            '20 screws into a load cell',
            'N11 stops one turn before the head touches. A person tightens with a torque screwdriver of 6 % (work step TQ1). No screw has been tried.',
        ),
    ]
