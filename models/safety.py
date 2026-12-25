"""Safety: is every known hazard answered, do safety functions reach their level, are the parts for them bought?

These models find gaps. They never show that a machine is safe. Only a competent person can sign that.
"""

import re

from models.lib import DESIGN, bill, judge, missing, num, rows

AREA = 'safety'


def hazards():
    h = rows('Papers/hazards.csv')
    need = ('measure', 'left_over', 'risk_left', 'proof', 'evidence')
    bare = [r['no'] for r in h if not all(r.get(k, '').strip() for k in need)]
    bare += [r['no'] for r in h if any(not (DESIGN / e).exists() for e in r.get('evidence', '').split(' '))]
    unsigned = [r['no'] for r in h if not r['checked_by'].strip()]
    return [
        judge(
            'safety.hazard_measures',
            AREA,
            'Hazards without measure, remaining risk, proof or an existing file as evidence',
            len(bare),
            'hazards',
            0,
            'lower',
            ' '.join(bare[:8]),
            'ISO 12100',
            f'{len(h)} hazards listed',
        ),
        judge(
            'safety.hazard_signed',
            AREA,
            'Hazards nobody has checked and signed',
            len(unsigned),
            'hazards',
            0,
            'lower',
            '',
            'ISO 12100, competent person',
            'Fails on purpose until a person has signed.',
        ),
    ]


def functions():
    s = rows('Electrical/safety.csv')
    share = lambda r: num(r['failures_per_hour']) / num(r['needed'].split('below')[1])
    worst = max(s, key=share)
    return judge(
        'safety.function_level',
        AREA,
        'Rate of dangerous failures of a safety function over what its level allows',
        share(worst),
        '',
        1.0,
        'lower',
        worst['function'],
        'ISO 13849-1, PL c and PL d',
        'Calculated from published figures. Not certified.',
    )


def lock():
    """The door lock must hold longer than the longest stop."""
    text = ' '.join(r['measure'] for r in rows('Papers/hazards.csv'))
    seconds = min((num(v) for v in re.findall(r'open for (\d+) s', text)), default=0)
    stop = max(rows('Electrical/stopping.csv'), key=lambda r: num(r['stop_s']))
    return judge(
        'safety.door_lock_time',
        AREA,
        'Time the door stays locked over the longest stop',
        seconds / num(stop['stop_s'], 1),
        'x',
        1.5,
        'higher',
        f"{stop['axis']}, {stop['stop_s']} s",
        'ISO 14119',
    )


def parts():
    b = bill()
    need = {
        'safety controller': 'safety controller',
        'emergency stop': 'emergency stop',
        'door switch': 'door switch',
        'horn': 'horn',
        'signal lamp': 'signal lamp',
        'smoke alarm': 'smoke',
        'fire extinguisher': 'extinguisher',
        'fume extraction': 'extraction',
        'earthed mat': 'wrist strap',
        'fridge for paste': 'fridge',
        'cut-resistant gloves': 'cut-resistant gloves',
        'nitrile gloves': 'nitrile gloves',
        'safety glasses': 'safety glasses',
        'hearing protection': 'hearing protection',
        'heat gloves': 'heat gloves',
        'fire blanket': 'fire blanket',
        'first aid kit': 'first aid kit',
        'props for lifted axes': 'props for lifted axes',
        'alarm that calls a phone': 'calls a phone',
        'warning signs': 'warning signs',
        'welding protection': 'welding protection',
        'personal locks': 'personal locks',
    }
    gone = [k for k, word in need.items() if not any(word in line for line in b)]
    locks = [r['item'] + r['specification'] for r in rows('Parts/to_order.csv') if 'guard lock' in r['item']]
    if not locks or not all('escape release inside' in x and 'opens it from inside' in x for x in locks):
        gone.append(
            'escape release of the door locks'
        )  # from the order line, because a note may speak of a lock without one
    return judge(
        'safety.parts_bought',
        AREA,
        'Safety equipment the papers rely on but nobody buys',
        len(gone),
        'kinds',
        0,
        'lower',
        ', '.join(gone),
        'search of data/cost_lines.csv and Parts/to_order.csv',
    )


def trials():
    """Strangers are asked to do these tests. Does each one say what can hurt, who should do it and what comes first?"""
    T = [(r['no'], r) for r in rows('Papers/trials.csv')] + [(r['id'], r) for r in rows('../planning/trials.csv')]
    need = ('what_can_hurt', 'who', 'before_you_start')
    bare = [n for n, r in T if not all(r.get(k, '').strip() for k in need)]
    return judge(
        'safety.trials_safe',
        AREA,
        'Trials that do not say what can hurt, who should do it and what to do first',
        len(bare),
        'trials',
        0,
        'lower',
        ' '.join(bare[:8]),
        'our own rule',
        f'{len(T)} trials. That a text is there does not mean that it is complete.',
    )


def wiring():
    """Do wiring, logic and the promises of safety.csv fit together? The faults themselves are played by evals/safetylogic.py, its table is read here."""
    try:
        W, L, K, F, G = (
            rows(f'Electrical/Safety/{n}.csv') for n in ('wiring', 'logic', 'contacts', 'faults', 'cables')
        )
    except FileNotFoundError:
        return missing(
            'safety.function_wiring',
            AREA,
            'Faults in wiring and logic of the safety circuit',
            'ISO 13849-2',
            'No wiring list, no logic or no fault table.',
        )
    bad = [
        f"wire {w['wire']} has an open end"
        for w in W
        if not all(w[k].strip() for k in ('from_device', 'from_terminal', 'to_device', 'to_terminal'))
    ]
    ends = [(w['from_device'], w['from_terminal']) for w in W] + [(w['to_device'], w['to_terminal']) for w in W]
    text = {r['function']: r for r in rows('Electrical/safety.csv')}
    stops = int(num(text['Emergency stop']['inputs'].split()[0]))
    doors = sum(r['kind'] == 'door' for r in rows('Frame/guard.csv'))
    for i in range(1, stops + 1):
        bad += [f'button S{i}, contact {t} not wired' for t in ('11', '12', '21', '22') if (f'S{i}', t) not in ends]
    for i in range(1, doors + 1):
        bad += [
            f'door {i}: {d}{i}:{t} not wired'
            for d, t in (
                ('B', '11'),
                ('B', '12'),
                ('B', '21'),
                ('B', '22'),
                ('B', 'R+'),
                ('B', 'S+'),
                ('B', '0V'),
                ('R', '13'),
                ('R', '14'),
            )
            if (d + str(i), t) not in ends
        ]
    bad += [
        f'too many: {d}'
        for d in {e[0] for e in ends}
        if re.fullmatch(r'S\d+', d) and int(d[1:]) > stops or re.fullmatch(r'B\d+', d) and int(d[1:]) > doors
    ]
    # every field cable is on the list, is bought and has enough cores
    ordered = {r['item'] for r in rows('Parts/to_order.csv')}
    field = {r['cable']: r for r in G}
    for c in sorted({w['cable'] for w in W} - {'cabinet'}):
        used = sum(w['cable'] == c for w in W)
        take = field.get(c, {}).get('take', '')
        cores = num((re.search(r'(\d+) x', take) or [0, 0])[1])
        if used > cores:
            bad.append(f'cable {c} needs {used} cores and has {cores:g}')
        if take not in ordered:
            bad.append(f'cable {c}: {take or "nothing"} is not on the buying list')
    known = {r['name'] for r in L} | {str(n) for n in range(1, 25)}
    done = set()
    for r in L:
        for i in r['inputs'].split():
            if i not in known or not i.isdigit() and i not in done:
                bad.append(f"{r['name']} uses {i} before it exists")
            if i.isdigit() and ('A1', i) not in ends:
                bad.append(f'terminal {i} of the controller is used by {r["name"]} but not wired')
        done.add(r['name'])
    bad += [
        f"{c['device']}:{t} not in the wiring"
        for c in K
        for t in (c['terminal_a'], c['terminal_b'])
        if c['device'][0] in 'SBRFO' and (c['device'], t) not in ends
    ]
    slow = max(num(r['stop_s']) for r in rows('Electrical/stopping.csv'))
    time = {r['name']: num(r['value']) for r in L}
    promise = num(re.search(r'(\d+) s after', text['Door stays locked until nothing can move']['inputs'])[1])
    if time.get('POWER', 0) < slow or time.get('POWER', 0) > 2:
        bad.append(f"power goes after {time.get('POWER')} s, the longest stop takes {slow} s")
    if time.get('STILL', 0) < promise:
        bad.append(f"locks open after {time.get('STILL')} s instead of {promise:g} s")
    bad += [f"{f['fault']}: {f['dangerous']}" for f in F if f['dangerous'] != 'no']
    # the table must belong to this wiring: every wire is broken once in it
    bad += [
        f"wire {w['wire']} is missing in the fault table"
        for w in W
        if f"wire {w['wire']} broken, {w['from_device']}:{w['from_terminal']} to {w['to_device']}:{w['to_terminal']}"
        not in {f['fault'] for f in F}
    ]
    return judge(
        'safety.function_wiring',
        AREA,
        'Faults in wiring and logic of the safety circuit',
        len(bad),
        'faults',
        0,
        'lower',
        '; '.join(bad[:3]),
        'ISO 13849-2, every single fault played by evals/safetylogic.py',
        f'{len(W)} wires, {len(L)} blocks, {len(F)} single faults. A licensed electrician and a competent person still have to sign, tests V1 to V5.',
    )


FAN, REAL = 1060, 0.6  # m3/h of the shop extractor with a free pipe, share left behind hose and hoods: assumption
NEAR = 300  # m3/h of air that moves past a person at a bench, assumption (3 to 30 m3 a minute are usual)


def fumes():
    """Is there enough air at every hood, and does the person at it breathe less than the limit?"""
    P = rows('inputs/fumes.csv')
    alone = sum(num(p['air_m3_h']) for p in P if not p['damper'])
    total = alone + max((num(p['air_m3_h']) for p in P if p['damper']), default=0)
    short, worst = [], (0.0, '')
    for p in P:
        area, speed = num(p['opening_m2']), num(p['air_speed_m_s'])
        need = 3600 * speed * (0.75 * (10 * num(p['distance_m']) ** 2 + area) if p['kind'] == 'hood' else area)
        have = max(num(q['air_m3_h']) for q in P if p['place'].startswith(q['place']))
        if have < need or not p['limit_mg_m3'] and num(p['made_mg_h']):
            short.append(p['place'])
        if p['limit_mg_m3']:
            free = num(p['made_mg_h']) * (1 - num(p['caught']))
            level = free / total + (free / NEAR if p['person_at_it'] == 'yes' else 0)
            worst = max(worst, (level / num(p['limit_mg_m3']), f"{p['place']}, {p['substance']}"))
    machines = {r['machine'] for r in rows('data/axes.csv')}
    text = ' '.join(p['place'] for p in P)
    short += [m for m in ('N09', 'H-Polymer') if m in machines and m not in text]
    return [
        judge(
            'safety.fumes',
            AREA,
            'Fume in the breath over its exposure limit, worst place',
            worst[0],
            '',
            1.0,
            'lower',
            worst[1],
            'near and far field, limits of Safe Work Australia, November 2026',
            'Calculated with assumed amounts. Test V10 has to measure it.',
        ),
        judge(
            'safety.fume_air',
            AREA,
            'Air that all fume hoods need over what the extractor gives, places without enough air count double',
            total / (FAN * REAL) + 2 * len(short),
            '',
            1.0,
            'lower',
            ', '.join(short) or 'extractor',
            'Q = 0.75 v (10 x² + A) for a hood with flange, Q = v A for a box',
            f'{total:.0f} m3/h',
        ),
    ]


def run():
    return [
        *hazards(),
        functions(),
        lock(),
        parts(),
        trials(),
        wiring(),
        *fumes(),
        missing(
            'safety.noise',
            AREA,
            'Noise at the operator place',
            'ISO 11202, limit 85 dB(A)',
            'Only a measurement can answer this.',
        ),
    ]
