"""Prepares what a person still has to do or sign, from the data of this build: risk assessment and validation plan, electrician's papers, quote requests, trial sheets, test of the step drive.
Writes Papers/. Nothing in there is signed, sent or measured. Exit code 1 if a machine or a safety function is left out.
"""

import csv, glob, json, math, pathlib, re, sys, collections as C
from rewrite import changed

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Papers'
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig')))
f = lambda v, d=0.0: float(v) if v not in ('', None) else d


SECOND = '**For the whole line of 56 machines, the second line. The first line has its own papers in [FirstLine/Papers](%sFirstLine/Papers/README.md): use those for the first build.**'


def wr(name, R, F=None):
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with changed(p) as q:
        w = csv.DictWriter(q, F or list(R[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(R)


def table(R, F):
    return '\n'.join(
        [
            '| ' + ' | '.join(F) + ' |',
            '|' + '---|' * len(F),
            *('| ' + ' | '.join(str(r[k]).replace('|', '/').replace('\n', ' ') for k in F) + ' |' for r in R),
        ]
    )


# risk graph of ISO 13849-1, annex A: S injury, F how often, P can it be avoided
PL = {
    (1, 1, 1): 'a',
    (1, 1, 2): 'b',
    (1, 2, 1): 'b',
    (1, 2, 2): 'c',
    (2, 1, 1): 'c',
    (2, 1, 2): 'd',
    (2, 2, 1): 'd',
    (2, 2, 2): 'e',
}
GUARD = 'Closed guard with three locked doors. No entry until the contactors have been open for 17 s'


# what is left after the measure: risk, sentence if the entry has none of its own, files that show the measure
SAFE = 'Electrical/safety.csv Electrical/Safety/circuit.pdf Electrical/Safety/faults.csv'
AFTER = {
    'Crushing': (
        'low',
        'A door switch fooled with a spare tongue: keep the tongues locked away',
        SAFE + ' Electrical/stopping.csv Frame/guard.csv',
    ),
    'Falling axis': ('low', 'A worn brake', 'Electrical/stopping.csv'),
    'Cutting or stabbing': ('medium', 'The edge is bare while it is changed', 'Electrical/safety.csv'),
    'Burn': ('low', 'Hot parts stay hot after a stop', 'Electrical/heaters.csv'),
    'Fumes or skin contact': (
        'medium',
        'Skin contact while a jar is changed. Rosin and epoxy can make people allergic',
        'Papers/Fumes.md Papers/fumes.csv',
    ),
    'Light': ('low', 'A lamp of another class is fitted as a spare', 'Parts/order.csv'),
    'Magnet': ('low', 'A visitor with a pacemaker', 'Parts/order.csv'),
    'Part drops': ('low', 'Slow leak', 'Electrical/vacuum.csv'),
    'Electric shock': (
        'medium',
        'Stored charge in the drives: wait 5 min, measure',
        'Electrical/circuits.csv Electrical/Cabinets/cabinets.pdf Electrical/Cabinets/earth.csv',
    ),
    'Somebody is locked in': ('medium', 'Somebody goes in without a padlock', SAFE + ' Electrical/Safety/settings.md'),
    'Fire': (
        'medium',
        'Nobody is there at night when the phone rings',
        'Electrical/heaters.csv Electrical/feeds.csv Electrical/Safety/faults.csv',
    ),
    'Reaching over or through the guard': ('low', 'A panel left off after a repair', 'Frame/guard.csv'),
    'Noise': ('medium', 'Not measured. No figure of the pumps and extractors is known', 'Papers/validation.csv'),
    'Trolley runs into a person or tips': ('low', 'Loads on the top shelf against the rule', 'Papers/validation.csv'),
    'Lifting': ('medium', 'A part is lifted alone in a hurry', 'Papers/heavy.csv'),
    'Machine tools': ('medium', 'Used machines: missing papers', 'Papers/validation.csv'),
    'Welding': ('medium', 'Fume of galvanised or painted metal', 'Papers/validation.csv'),
    'Glue and dust': ('low', 'Allergy against resin', 'Papers/Fumes.md'),
    'Unexpected start': ('low', 'Two faults at the same time that no test has found', SAFE),
    'Fume at the solder and glue bench': (
        'medium',
        'Allergy against rosin and resin is possible below the limit too',
        'Papers/Fumes.md Papers/fumes.csv inputs/fumes.csv',
    ),
    'Changing the filament': ('low', 'Nobody has tried it yet, trial P36 comes first', 'Control/START.md'),
    'Static charge': (
        'low',
        'A board is damaged, not a person. The strap has 1 Mohm in its cord',
        'Papers/Fumes.md Electrical/Cabinets/earth.csv',
    ),
    'Door does not open': (
        'medium',
        'Nobody has tried the escape release with the supply off yet',
        'Electrical/Safety/settings.md Electrical/Safety/faults.csv',
    ),
}


def push(x):
    """Most force the drive could press with at its peak torque, N."""
    import safety

    l = safety.lead(x['gearing']) if x['gearing'] else None
    if x['motor'].startswith('Actuonix'):
        return {'50': 22, '100': 42, '210': 80}[x['motor'].split('-')[2]] * int(x['motors'] or 1)
    if not l or not x['peak_Nm']:
        return None
    return f(x['peak_Nm']) * f(x['peak_SF'], 1.0) * 2 * math.pi / l * 1000 * 0.9


WORDS = [
    (
        'Cutting or stabbing',
        r'blade|cutter|\bsaw\b|guillotine|\bbit\b|scorer|knife|trim|punch|shear',
        2,
        'Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch',
    ),
    (
        'Burn',
        r'heater|hot|reflow|solder|iron\b|heated|oven',
        1,
        'Two limits for each heater, each opens its own contactor, label "hot", 60 C reading on the screen before the door opens',
    ),
    (
        'Fumes or skin contact',
        r'flux|epoxy|paste|resin|adhesive|varnish|\bglue|solvent|polymer',
        1,
        'Extraction at the source, nitrile gloves, safety data sheet at the machine',
    ),
    (
        'Light',
        r'laser|\buv\b|strobe',
        1,
        'Laser class 1 or 2 only: refuse class 3 at goods-in. Strobe not towards the doors',
    ),
    (
        'Magnet',
        r'magnet|flux probe',
        1,
        'Warning sign for pacemakers. Magnets handled one at a time with a wooden wedge',
    ),
]


def risks():
    S = json.loads((H / 'data/source.json').read_text())
    st = {r['axis']: r for r in rd('Electrical/stopping.csv')}
    R = []
    X = C.defaultdict(list)
    [X[x['machine']].append(x) for x in rd('data/axes.csv')]
    vac = {r['machine'] for r in rd('Electrical/vacuum.csv')}

    def add(where, haz, how, s, fr, p, what, left, test):
        R.append(
            dict(
                no=len(R) + 1,
                where=where,
                hazard=haz,
                how_it_can_happen=how,
                S=s,
                F=fr,
                P=p,
                needed_PL=PL[s, fr, p],
                measure=what,
                left_over=left or AFTER[haz][1],
                risk_left=AFTER[haz][0],
                proof=test,
                evidence=AFTER[haz][2],
                checked_by='',
                date='',
            )
        )

    for m in sorted(S):
        big = max(X[m], key=lambda x: push(x) or 0, default=None)
        F = push(big) if big else 0
        F = F or 0
        q = [st[x['axis']] for x in X[m] if x['axis'] in st]
        E = max([f(r['kinetic_J']) for r in q] or [0.0])
        sm = max([f(r['stop_mm']) for r in q] or [0.0])
        if big:
            add(
                m,
                'Crushing',
                f"{len(X[m])} driven axes. Strongest {big['axis'].split('/')[-1]}: up to {F:.0f} N. Most energy {E:.1f} J, longest stopping way {sm:.0f} mm",
                2 if F > 140 or E > 4 else 1,
                1,
                2 if sm > 100 else 1,
                GUARD,
                'Setting with the door open is not possible. Fault finding by camera and screen',
                'V1 V2 V3',
            )
        z = [r for r in q if re.search(r'/Z', r['axis']) and f(r['moved_kg']) > 1]
        if z:
            h = max(z, key=lambda r: f(r['moved_kg']))
            add(
                m,
                'Falling axis',
                f"{h['axis'].split('/')[-1]} carries {f(h['moved_kg']):.1f} kg. Brake {h['motor_brake_Nm']} Nm for {h['brake_torque_needed_Nm']} Nm needed",
                2 if f(h['moved_kg']) > 5 else 1,
                1,
                2,
                'Brake closes without current. Prop or lowest place before anybody reaches under it',
                'A worn brake',
                'V5',
            )
        N = sorted({re.sub(r'[-\d(),]+', '', p['name']).strip() for p in S[m]['parts']})
        for haz, pat, s, what in WORDS:
            hit = [n for n in N if re.search(pat, n, re.I)]
            if hit:
                add(m, haz, ', '.join(hit[:5]), s, 1, 2 if s == 2 else 1, what, 'At changing and cleaning', 'V8')
        if m in vac:
            add(
                m,
                'Part drops',
                'Vacuum fails while a part is held',
                1,
                1,
                1,
                'The stop does not switch pump and valve off. A tank with check valve holds the part for some seconds when a pump fails. In a power cut the part falls, the doors are locked and the piece is light',
                'Slow leak',
                'V7',
            )
    heavy = sorted(
        (
            (f(r['kg']), pathlib.Path(p).parent.name, r['name'])
            for p in [*sorted(glob.glob(str(H / 'Machines/*/parts.csv'))), str(H / 'Frame/parts.csv')]
            for r in csv.DictReader(open(p, encoding='utf-8'))
            if f(r['kg']) > 16
        ),
        reverse=True,
    )
    G = [
        (
            'Whole line',
            'Electric shock',
            '230 V in the power cabinet and at the 48 V supplies, the servo drives and the heaters. Everything else 48 V or less',
            2,
            1,
            2,
            'Residual current devices 30 mA for every 230 V circuit, every metal frame earthed, cabinets locked, work only by a licensed electrician',
            'Stored charge in the drives: wait 5 min, measure',
            'E1 to E8',
        ),
        (
            'Whole line',
            'Somebody is locked in',
            'A second person starts the line while the first is inside',
            2,
            1,
            2,
            'Everybody who goes in hangs an own padlock into the hasp of the door switch, so its tongue cannot enter. Reset button outside each door, horn 5 s before power comes, open button and escape release inside at every door',
            'Somebody goes in without a padlock',
            'V4',
        ),
        (
            'Whole line',
            'Fire',
            'Heaters, soldering, lithium cells of the product, short circuit',
            2,
            1,
            1,
            'A fuse where each cable starts, two limits for each heater, smoke alarm with contact to the emergency stop, a second alarm that calls a phone, CO2 and lithium extinguisher, fire blanket',
            'Nobody is there at night when the phone rings',
            'V9',
        ),
        (
            'Whole line',
            'Reaching over or through the guard',
            'Fingers through openings, climbing',
            2,
            1,
            1,
            'Openings and height by ISO 13857, checked in guard.py. Panels only come off with a tool',
            '',
            'V6',
        ),
        (
            'Whole line',
            'Noise',
            'Vacuum pumps, extraction, saw',
            1,
            2,
            1,
            'Pumps in a box. Measure: above 80 dB(A) hearing protection',
            '',
            'V10',
        ),
        (
            'Transport',
            'Trolley runs into a person or tips',
            'Truck pushed by hand, up to the load on its plate',
            1,
            2,
            1,
            'Lowest shelf first, brake on two wheels, 1 m free aisle, nobody pulls it backwards',
            '',
            'V8',
        ),
        (
            'Assembly',
            'Lifting',
            (
                f'{len(heavy)} parts above 16 kg, the heaviest {heavy[0][2]} with {heavy[0][0]:.0f} kg'
                if heavy
                else 'No part above 16 kg'
            ),
            2,
            1,
            1,
            'Workshop crane or two people, list in Papers/heavy.csv',
            '',
            'V8',
        ),
        (
            'Workshop',
            'Machine tools',
            'Used saws, mills and lathe',
            2,
            2,
            1,
            'Buy only with guard, emergency stop and brake working. Test before first use. Instruction signed by each person',
            'Used machines: missing papers',
            'V8',
        ),
        (
            'Workshop',
            'Welding',
            'Light, fumes, burns, shock. Aluminium TIG and steel MIG',
            2,
            1,
            1,
            'Curtain, extraction, helmet, dry gloves. By a trained welder. Test pieces broken before the first load-bearing seam',
            '',
            'V8',
        ),
        (
            'Workshop',
            'Glue and dust',
            'Epoxy, aluminium chips, PETG fumes',
            1,
            2,
            1,
            'Extraction, gloves. Aluminium and steel dust never in the same vacuum cleaner',
            '',
            'V8',
        ),
        (
            'Benches',
            'Fume at the solder and glue bench',
            'Rosin fume of solder, vapour of alcohol and resin',
            1,
            2,
            2,
            'Hood with flange 120 mm from the work, extractor that blows outside, gloves, a gate at each bench with one slide for both: only one bench has air',
            '',
            'V10',
        ),
        (
            'Benches',
            'Static charge',
            'A person touches an open board',
            1,
            1,
            1,
            'Two earthed mats with wrist strap, strap tested before each shift',
            '',
            'V8',
        ),
        (
            'Whole line',
            'Door does not open',
            'Power cut or broken lock while somebody is inside, or smoke',
            2,
            1,
            1,
            'Battery unit for the locks, open button inside, escape release at the back of each lock that opens it from inside',
            '',
            'V7 V3',
        ),
        (
            'Control',
            'Unexpected start',
            'Program or bus fault while somebody works at a machine',
            2,
            1,
            2,
            'The program cannot close the contactors: only the safety controller can. Bus watchdog stops every drive in 0.1 s',
            '',
            'V1 V3',
        ),
        (
            'H-Polymer, shelf',
            'Changing the filament',
            'Fingers in the gears of the extruder, hot nozzle behind the panel, 2 kg taken out at knee height with 45 cm of room',
            1,
            1,
            1,
            'Own padlock in the door switch before anybody goes in. Nozzle below 170 °C first. Both hands on the cartridge, the lid of the extruder stays on',
            '',
            'V8',
        ),
    ]
    for g in G:
        add(*g)
    if heavy:
        wr(
            'heavy.csv',
            [
                dict(kg=round(k, 1), where=m, part=n, lift='crane' if k > 30 else 'two people or crane')
                for k, m, n in heavy
            ],
        )
    miss = set(S) - {r['where'] for r in R}
    return R, miss


VAL = [
    (
        'V1',
        'Emergency stop',
        'Press each of the 6 buttons while all axes run in the test program. Then each contact alone, with one wire lifted. Then ten lines of Electrical/Safety/faults.csv, chosen by the person who signs',
        'Both contactors open every time, 1.5 s after the press. What happens is what the fault table says. No axis moves after the time in stopping.csv. The controller shows a fault with one wire lifted',
    ),
    (
        'V2',
        'Stopping way',
        'Film the ten axes with the longest way at 240 pictures a second beside a ruler, five stops each',
        'No way longer than 1.1 times stopping.csv',
    ),
    (
        'V3',
        'Doors',
        'For each door: open button outside and inside while running; start with the door open; pull at the locked door with 1 kN; hold the lock relay K3 closed by hand and press reset; with power on, all axes standing still and nobody inside, pull each escape release with a cord that was tied to it before',
        'Lock opens only 17 s after both contactors are open and only while the button is held. No start. Lock holds. No start with K3 held. The escape release inside stops the line at once',
    ),
    (
        'V4',
        'Restart from outside',
        'Hang a padlock into the hasp of each door switch; try to close; press every reset button; take it away; close; press only the reset buttons of the other doors',
        'No start until the own button of that door was pressed. Horn 5 s before power comes',
    ),
    (
        'V5',
        'Brakes',
        'Run bench.py on every machine; hang 1.25 times the load of stopping.csv on each vertical axis for 10 min',
        'Sinks less than 0.1 mm at switching, less than 0.5 mm in 10 min',
    ),
    (
        'V6',
        'Guard',
        'Measure every opening and height; push 300 N outwards at the middle of each panel',
        'Sizes as in guard.csv, panel stays in its frame',
    ),
    (
        'V7',
        'Loss of power',
        'Open the main switch at full speed with parts held. Then switch the battery unit off too, stand inside and press the escape release of each door',
        'Only light pieces on suction cups fall, everything else stays held for 60 s, vertical axes stay, computer shuts down by itself, no start when power returns. Each door opens from inside without power and without a tool',
    ),
    ('V8', 'Instruction', 'Each person shows knife change, heater cleaning, trolley and lifting', 'Signed list'),
    (
        'V9',
        'Heaters and fire',
        'Bridge the controller output of each heater; test button of each smoke alarm',
        'Each of the two limits opens its contactor below the temperature on its label, also with the other one bridged and with a broken thermocouple. Alarm stops the line',
    ),
    (
        'V10',
        'Noise, light, fumes',
        'Measure noise and light during a full run. Air meter at every hood of Papers/fumes.csv. Smoke stick at both benches. Aldehydes in the breath of the person who solders, one shift',
        'Below 80 dB(A) at the doors, no laser above class 2, at least the planned air at every hood, smoke goes into the hood, less than half of 0.1 mg/m3',
    ),
]
EL = [
    ('E1', 'Visual check', 'Cables, colours, terminals tight, labels', 'complete'),
    ('E2', 'Protective conductor', 'Every frame part, cabinet, motor, tank to the main earth bar', 'below 0.1 ohm'),
    ('E3', 'Insulation 500 V', '230 V circuits against earth, drives unplugged', 'above 1 Mohm'),
    ('E4', 'Polarity', 'Every 230 V outlet and drive', 'correct'),
    ('E5', 'Loop impedance', 'Every 230 V circuit', 'breaker trips in 0.4 s'),
    ('E6', 'Residual current device', 'Each device at 1 and 5 times 30 mA', 'below 300 ms and 40 ms'),
    ('E7', 'Low voltage', '48, 24, 12 and 5 V on every rail under load', 'within 5 %'),
    ('E8', 'Contactors', 'Weld test: one contactor held closed by hand', 'the controller does not start'),
]


def electrician():
    L = rd('Electrical/rails.csv')
    D = rd('Electrical/drives.csv')
    lo = sum(f(r['W_24V']) for r in L)
    he = sum(f(r['heater_W']) for r in L)
    load = C.Counter()
    for d in D:
        load[d['breaker']] += f(d['watts'])
    R = [
        dict(
            circuit=c['circuit'],
            cabinet=c['cabinet'],
            feeds=c['feeds'],
            volts='230 AC' if 'servo' in c['supply'] else f"{c['supply'].split()[0]} DC, supply on 230 AC",
            running_W=round(load[c['circuit']]) or '',
            phase=c['phase'],
            breaker=c['breaker'],
            residual_device=c['residual_device'],
            earth_leakage='30 mA',
            contactors=c['contactors'],
            done='',
            tested='',
        )
        for c in rd('Electrical/circuits.csv')
    ] + [
        dict(
            circuit=r['feed'],
            cabinet=r['goes_to'],
            feeds=f"{r['carries']}, {r['cable_mm2']} mm2, {r['length_m']} m",
            volts=f"{r['volts']} DC from {r['starts_at']}",
            running_W=round(f(r['load_A']) * f(r['volts'])),
            phase='',
            breaker=f"{r['protection']} {r['protection_A']} A",
            residual_device='',
            earth_leakage='',
            contactors='',
            done='',
            tested='',
        )
        for r in rd('Electrical/feeds.csv')
    ]
    wr('Electrician/circuits.csv', R)
    wr(
        'Electrician/tests.csv',
        [dict(no=a, test=b, where=c, passes_if=d, result='', instrument='', name='', date='') for a, b, c, d in EL],
    )
    w = sum(f(d['watts']) for d in D)
    t = f"""# For the licensed electrician

{SECOND % '../../'}

Prepared from the design data. **Not checked by an electrician. Do not connect anything from this sheet alone.**

- What it is: a line of 56 machines in one closed guard, about {len(D)} motors in cabinets D1 and D2, {len(L)} small terminal rails at the machines.
- Running load, calculated: motors {w / 1000:.1f} kW, electronics on 24 V {lo / 1000:.1f} kW, heaters {he / 1000:.1f} kW. Extraction, vacuum, workshop machines and the building are extra.
- Order of the main path: main switch, main breaker C32 (the electrician decides), filter, then two ways. Way 1, stays on in a stop: residual current device, breakers, the 24 V supplies of the electronics. Way 2: two contactors in series (safety controller), residual current devices, breakers, then the 48 V supplies of the motors, the servo drives, the heater supply and the 24 V supplies of brakes and switched loads.
- The contactors switch 230 V only. The brakes and switched loads could draw up to 75 A of direct current at 24 V, far more than such contactors may switch.
- Every circuit of 230 V stands in [circuits.csv](circuits.csv) with phase, breaker and residual current device, every cable of 24 and 48 V in [feeds.csv](../../Electrical/feeds.csv) with the fuse where it starts, and the limits of the heaters in [heaters.csv](../../Electrical/heaters.csv).
- Way 1 also feeds: safety controller, computer with emergency supply, vacuum pumps, lights.

What is needed from you: (1) check the load, fuses, cable sizes and earthing in [circuits.csv](circuits.csv) and the cabinet drawings, (2) say what the building supply allows, (3) connect everything at 230 V, (4) carry out and sign [tests.csv](tests.csv), (5) issue the certificate your state asks for.

Drawings of the cabinets: [cabinets.pdf](../../Electrical/Cabinets/cabinets.pdf) with every wire, [layout.csv](../../Electrical/Cabinets/layout.csv), [connections.csv](../../Electrical/Cabinets/connections.csv), numbers of the fuses in [terminals.csv](../../Electrical/Cabinets/terminals.csv), [earth.csv](../../Electrical/Cabinets/earth.csv). Safety circuit: [circuit.pdf](../../Electrical/Safety/circuit.pdf), [settings.md](../../Electrical/Safety/settings.md).

Colours: black 230 V and 48 V, light blue neutral, green-yellow earth, blue 24 V, white-blue zero of 24 V (IEC 60204-1). In field cables of 230 V: brown, blue, green-yellow.

Wiring of each machine: `Machines/<name>/schematic.pdf`, `wires.csv`, `cores.csv` (every core with colour and both ends), `terminals.csv`. Cabinets and rails: [rails.csv](../../Electrical/rails.csv), [drives.csv](../../Electrical/drives.csv).
"""
    (OUT / 'Electrician/README.md').write_text(t, encoding='utf-8')
    return len(R)


PACK = [
    (
        'Drives and motion',
        r'CME|A6|servo|step|Actuonix|L12|gearbox|coupling|belt|pulley|rail|carriage|screw module|ball screw|bearing|linear|EPG|MGN|KK|SFU|HTD|S3M|lead screw',
    ),
    (
        'Sensors and cameras',
        r'IMX|camera|lens|laser|sensor|load cell|Daysensor|FX29|Lanbao|encoder|scale|probe|thermo|light|lamp',
    ),
    (
        'Control and power',
        r'DIO|module|EtherCAT|relay|supply|converter|contactor|MOSAIC|breaker|cabinet|cable|computer|Raspberry|terminal|fuse|filter|drive',
    ),
]


def quotes():
    """Lists for the quotes, from Parts/to_order.csv: each line with maker, part number, page or drawing."""
    G = C.defaultdict(list)
    for r in rd('Parts/to_order.csv'):
        if r['group'] in ('order', 'central', 'control', 'slides'):
            t = r['item'] + ' ' + r['what']
            n = next((n for n, p in PACK if re.search(p, t, re.I)), 'Other bought parts')
        elif r['group'] == 'material':
            n = 'Metal and stock'
        elif r['group'] == 'contract':
            n = 'Contract work'
        elif r['group'] == 'workshop-buy':
            n = 'Workshop machines'
        else:
            n = 'Other bought parts'
        if r['how'] == 'made here' or 'printed' in r['item']:
            continue
        G[n].append(
            {k: r[k] for k in ('item', 'maker', 'part_number', 'specification', 'quantity', 'unit', 'first_pieces')}
            | {k: r[k] for k in ('file', 'source', 'note', 'line_USD', 'price_is')}
            | dict(quoted_each='', lead_time_days='', offered_part='', valid_until='')
        )
    S = []
    for n, L in G.items():
        L.sort(key=lambda x: -f(x['line_USD']))
        wr(
            f"Quotes/{n.replace(' ', '_')}.csv",
            [{k: v for k, v in x.items() if k not in ('line_USD', 'price_is')} for x in L],
        )
        S.append(
            dict(
                pack=n,
                lines=len(L),
                expected_USD=round(sum(f(x['line_USD']) for x in L)),
                of_it_guessed_USD=round(sum(f(x['line_USD']) for x in L if x['price_is'] == 'guess')),
                first_ten='; '.join(x['item'][:28] for x in L[:10]),
            )
        )
    S.sort(key=lambda x: -x['expected_USD'])
    wr('Quotes/overview.csv', S)
    (OUT / 'Quotes/request.md').write_text(
        f"""# Text for the quote requests

{SECOND % '../../'}

**Not sent to anybody.** Our own expected prices stand only in [overview.csv](overview.csv): do not pass that file on.

> Hello,
>
> please quote the attached list, delivered to Australia, duty unpaid. For each line we need: price at the quantity given and for one piece, delivery time from order, exact part number offered, data sheet. Equal parts of another maker are welcome if you name them.
>
> We will order one of each part first and the rest after a trial. Please tell us how long the price is valid and what a second batch within six weeks would cost.

Ask three suppliers for the first ten lines of each list. One is enough for the rest.
""",
        encoding='utf-8',
    )
    return S


# Before each trial: what can hurt, who may do it, what to do first. The first words of the name of the trial. Everybody may read these files, so nobody may have to guess
MAINS = 'Licensed electrician connects the 230 V. After that somebody who has worked with drives'
SPIN = 'The motor starts without warning, the weight falls when power goes, the housing gets hot'
TABLE = 'Clamp the motor to the bench. Hang the weight less than 100 mm above a soft base, behind a screen, and never reach under it. Hair, sleeves and gloves away from the shaft. A switch within reach that cuts the power. Safety glasses'
TRIAL_RISK = {
    '42 mm closed-loop step motor with': (
        SPIN,
        'Somebody who has worked with drives',
        TABLE + '. Use a bought 48 V supply in a closed housing',
    ),
    '42 mm closed-loop step motor 0.56': (
        SPIN,
        'Somebody who has worked with drives',
        TABLE + '. Use a bought 48 V supply in a closed housing',
    ),
    '57 mm closed-loop step motor 2': (
        SPIN,
        'Somebody who has worked with drives',
        TABLE + '. Use a bought 48 V supply in a closed housing',
    ),
    '57 mm closed-loop step motor with': (
        SPIN,
        'Somebody who has worked with drives',
        TABLE + '. Use a bought 48 V supply in a closed housing',
    ),
    '100 W servo': (
        '230 V in the drive, also minutes after switching off. ' + SPIN,
        MAINS,
        TABLE
        + '. Residual current device 30 mA, motor and drive earthed. Wait five minutes after switching off and measure before you touch a terminal',
    ),
    '400 W servo': (
        '230 V in the drive, also minutes after switching off. Enough force to break a hand. ' + SPIN,
        MAINS,
        TABLE
        + '. Residual current device 30 mA, motor and drive earthed. Wait five minutes after switching off and measure before you touch a terminal',
    ),
    'Small actuator': (
        'Fingers between rod and stop, a weight that creeps down',
        'Anybody with a bench',
        'Weight close above the bench. Hands away while it moves. Safety glasses',
    ),
    'Small mechanism': (
        'Chips and sharp edges while making it, fingers between the jaws',
        'Somebody who has learned to use a mill',
        'Safety glasses, no gloves at the mill, edges broken before you handle the part. Hands away while it moves',
    ),
    'Lifting head': (
        '15 kg fall when the belt is cut. The cut end of the belt whips',
        'Two people who have worked with lifted loads',
        'Solid blocks under the head that leave it less than 20 mm to fall. Cut the belt with a long tool from the side, behind a screen, nobody within one metre. Never reach under the head. Safety shoes and glasses',
    ),
    'Rail and ball screw': (
        'Fingers between slide and end, a 20 kg weight that tips',
        'Somebody who has worked with drives',
        'Clamp the stage to the bench and hold the weight with a strap. Hands away while it moves. A switch within reach that cuts the power',
    ),
    'Load cell': (
        'Weights that fall, a warm chamber',
        'Anybody with a bench',
        'Weights low and on a firm base, safety shoes. Do not use a kitchen oven that still sees food',
    ),
    'Distance sensor': (
        'Laser light',
        'Anybody with a bench',
        'Read the class on the label. Above class 2 do not use it. Never look into the beam, take shiny things off the bench',
    ),
    '5 MP camera': (
        'A running motor beside the camera',
        'Anybody with a computer',
        'Clamp the motor, nothing on its shaft, sleeves and hair away',
    ),
    'Incremental scale': ('Little: pinched fingers', 'Anybody with a bench', 'Move the slide by hand only'),
    'Glued joint': (
        'Epoxy can cause an allergy that stays for life. The joint breaks with a bang',
        'Anybody, adults only',
        'Nitrile gloves, open window or extraction, read the safety data sheet of the glue. Pull behind a screen with safety glasses, nobody in line with the pull',
    ),
    'Welded seam': (
        'Light that burns eyes and skin, electric shock, fume, fire. The piece breaks with force',
        'Trained welder',
        'Helmet, dry leather gloves, covered skin, curtain for others, extraction, nothing that burns within ten metres, extinguisher at hand and a look back after half an hour. Never weld galvanised or painted metal. Break the pieces in a press or vice behind a screen',
    ),
    'Insulation of a finished': (
        '250 V from the tester, a small shock that makes you jerk',
        'Somebody trained to use an insulation tester',
        'Two people. Nobody touches foil or lead while the button is pressed. Discharge the lead before you touch it. Not for people with a pacemaker. Dry hands and dry bench, except the lead that is wet on purpose',
    ),
    'Safety chain on': (
        'Wrong wiring makes a safe circuit unsafe. Fingers at the lock',
        'Somebody trained in safety circuits',
        'Only 24 V from a bought supply. Nothing on the contacts of the contactors. A chain that passed on the table still needs all tests V1 to V5 on the line',
    ),
    'Bracket glued': (
        'Epoxy can cause an allergy that stays for life. Hardened steel can splinter',
        'Anybody, adults only',
        'Nitrile gloves, open window or extraction, read the safety data sheet of the glue. Pull behind a screen with safety glasses, nobody in line with the pull',
    ),
    'Gearhead in a band': (
        'A band under 2 kN cuts when it slips or breaks',
        'Somebody who has worked with drives',
        'Screen over the band while it is tightened and while it runs. Safety glasses, cut-resistant gloves only while it stands still',
    ),
    'Milling program': (
        'The block can fly out of the vice, the cutter can break. The programs are held back because of finding F04',
        'Trained machinist',
        'Not before the machinist has read the whole program and checked the grip. Closed guard, emergency stop within reach, first above the part, then with the feed turned down to a tenth. Nobody else in the room',
    ),
}


def trials():
    X = rd('data/axes.csv')
    worst = lambda m, k: min((x for x in X if x['motor'] == m and x[k]), key=lambda x: f(x[k]), default=None)
    T = []

    def add(what, n, how, ok, fails):
        risk = next(v for k, v in TRIAL_RISK.items() if what.startswith(k))  # a trial without one stops the program
        T.append(
            dict(
                no=f'T{len(T) + 1}',
                what=what,
                pieces=n,
                how=how,
                passes_if=ok,
                if_it_fails=fails,
                what_can_hurt=risk[0],
                who=risk[1],
                before_you_start=risk[2],
                measured='',
                passed='',
                name='',
                date='',
            )
        )

    for m, nm in (
        ('CS-42', '42 mm closed-loop step motor with drive'),
        ('CS-42S', '42 mm closed-loop step motor 0.56 Nm of the units'),
        ('CS-57S', '57 mm closed-loop step motor 2 Nm of the crimp press'),
        ('CS-57', '57 mm closed-loop step motor with drive'),
        ('A6-100W', '100 W servo kit'),
        ('A6-400W', '400 W servo kit'),
    ):
        w = worst(m, 'torque_SF')
        if w:
            need, rpm = f(w['torque_Nm']) * 1.5, f(w['motor_rpm'])
            how = f'Lift a weight that needs {need:.2f} Nm at {rpm:.0f} rpm for 30 min (1.5 times the worst use, {w["axis"]})'
            slow = re.search(r'at ([\d.]+) mm/s over the last [\d.]+ mm, ([\d.]+) mm/s on the way', w['note'])
            # a press: force and highest speed never come together, and the drive gives this torque for one second only
            if slow:
                press = rpm * f(slow[1]) / f(slow[2])
                how = f'Lift a weight that needs {need:.2f} Nm off its base by two turns at {press:.0f} rpm and let it down at once at {rpm:.0f} rpm, every 4 s for 30 min (1.5 times the worst use, {w["axis"]}, which has its force only at {press:.0f} rpm)'
            add(
                nm,
                1,
                how + '. Then `Control/run.py --templates` and `--check` with the drive on the bus',
                'No step lost, housing below 70 C, position back within 0.02 mm of the scale, bus 4 ms without a lost frame',
                'Next larger motor on this axis; run drives.py again',
            )
    v = [x for x in X if 'Actuonix' in x['motor']]
    add(
        'Small actuator with feedback, the maker you really buy',
        2,
        'Measure body and hole spacing. 200 strokes under 1.5 times the load of its axis, 20 % of the time moving. Then without current under the same load for 10 min',
        'Fits 15x18 mm and the length in motor_space.csv, repeats within 0.3 mm, does not creep, below 60 C',
        f'All {sum(int(x["motors"]) for x in v)} pieces are affected. Another size: change ROD, LB in slides.py and run slides.sh again',
    )
    add(
        'Small mechanism: N10/X1 housing with sliders and lever',
        1,
        'Make it from its drawings, 500 strokes',
        'No jamming, play below 0.1 mm, both jaws meet within 0.1 mm of the middle',
        'Other keeper gap or bronze strips',
    )
    add(
        'Lifting head N17/Z4',
        1,
        'Two actuators, belts and moving rollers, 15 kg on the head, 200 lifts, then one belt cut',
        'Lifts level within 0.5 mm. With one belt cut the head jams and does not fall more than 10 mm',
        'Steel cable instead of belt',
    )
    add(
        'Rail and ball screw stage of our own',
        1,
        'Build N14/X1 completely: rail, screw, motor. Dial gauge over the full way, 20 kg sideways',
        'Straight within 0.05 mm, comes back within 0.02 mm, 500 double strokes without noise',
        'Bought screw module',
    )
    add(
        'Load cell of the 1 % kind',
        2,
        'Known weights from 5 to 100 % up and down, 1 h at full load, 15 and 35 C',
        'Within 1 % after setting to zero, creep below 0.5 %',
        'Better cell for N05, N09 and N16 only',
    )
    add(
        'Distance sensor 10 micrometre',
        1,
        'Gauge blocks on aluminium, black film and copper',
        'Within 0.02 mm on each surface after its own calibration',
        'Touch probe on the slider',
    )
    add(
        '5 MP camera with lens',
        1,
        'Picture of the test plate through 500 mm ribbon cable beside a running motor. Then `Control/test_vision.py` with the real pictures',
        '6.5 micrometres per pixel, no lines from noise, edge repeats within 0.01 mm',
        'USB camera',
    )
    add(
        'Incremental scale 5 micrometre',
        1,
        'Against a gauge block, reference mark passed 50 times',
        'Within 0.01 mm, mark found every time',
        'Magnetic scale of the next price class',
    )
    add(
        'Glued joint',
        5,
        'Glue as the drawing says on anodised and bare aluminium, 24 h, pull',
        'Breaks above three times the load in bonds',
        'Screws, where the drawing leaves room',
    )
    add(
        'Welded seam',
        5,
        'Two aluminium, two steel test pieces with 4 mm throat, bend until they break. Then weld A-Regrip-cradle 001 after Parts/weldments.pdf and measure every face before milling',
        'Breaks beside the seam, no pores above 1 mm. No face has moved further than its metal to spare in data/weldments.csv',
        'Contract welder',
    )
    add(
        'Insulation of a finished sample',
        20,
        'Ten good leads and ten that were spoiled on purpose: two cut to the strands, two with a pin hole, two scraped thin, two crushed, one with a strand outside the sleeve, one with a wet nick. Somebody who does not know which is which does work step HV1 of Insulation_test.md on all twenty',
        'All ten spoiled ones are found and no good one is refused',
        'Longer contact with the foil or water with a drop of soap, then the same twenty once more',
    )
    add(
        'Safety chain on the table',
        1,
        'Controller, one button, one door lock, two contactors',
        'V1 and V3 of the validation plan pass on the table',
        'Ask the maker',
    )
    add(
        'Bracket glued to a hardened linear module',
        5,
        'Toughened epoxy on the ground side of a real rail, face 12x16 mm like N18/Z4, 24 h, then pull and tilt. Repeat on two after 100 h at 40 C in damp air',
        'Breaks above 20 N/mm2 when new and above 15 after the damp air',
        'Bolts through the module holes with a longer plate, or a larger face',
    )
    add(
        'Gearhead in a band clamp',
        2,
        'EG gearhead on its bracket, 12 mm band pulled to 2 kN (find the torque for that with a scale and write it down), 2000 reversals with 1.5 times the load',
        'Does not turn or slip more than 0.05 mm, housing not dented, gear runs as freely as before',
        'Two bands, or a bent strap like in H-Datum-fixture',
    )
    add(
        'Milling program',
        1,
        'Smallest part of Outlines and of Programs in the vice, first in the air, then in aluminium',
        'Sizes within 0.05 mm, no chatter',
        'Slower feed, run programs.py and outlines.py again',
    )
    wr('trials.csv', T)
    return T


HV1 = """# Insulation test by hand

Every lead and every finished wiring gets this test, not a sample. The machines E-Harness and E-Distribution measure with 5 V. That finds a wire that touches another one. It does not find a sleeve that is damaged but does not touch yet.
A machine that tests with 250 V by itself is not built: it would need a closed cover with a lock and a discharge that is proven. A person with a bought tester needs neither.

## Decision

| | |
| --- | --- |
| Tester | insulation tester with 250 V d.c. by IEC 61557-2. Its current stays at a few mA |
| Which parts | every lead from N07, every wiring from E-Distribution. No board with parts on it: 250 V destroys lamps and inputs |
| Limit for a lead | at least 20 Mohm after 5 seconds. Our own limit. A good sleeve of this length reads "over range" |
| Limit for finished wiring of 24 V circuits | at least 0.5 Mohm. This is the value for SELV and PELV circuits in table 6A of IEC 60364-6. The electrician checks it against AS/NZS 3000 before it is used for fixed wiring |
| Who | a person who has been shown this step and has signed for it |

## Work step HV1, a lead

1. The mat is dry. Nobody else touches the work piece. The tester shows no fault on its own check and reads 0 with its tips together.
2. Wrap damp foil round the sleeve over the whole length. Leave 10 mm free at each terminal.
3. One clip on a terminal, the other on the foil. Hands off.
4. Press the button for 5 seconds. Write the value on the form.
5. Let go. Wait until the tester shows that the voltage is gone. Then take the clips off.
6. Below the limit: red tag, red box. Do not test it again until it passes.

## Work step HV2, finished wiring

1. The supply is unplugged. Every module, sensor and supply is unplugged from the wiring. They do not stand 250 V.
2. Join all wires of one circuit, plus and minus too. Test each circuit against earth and against every other circuit.
3. Steps 4 to 6 as above. Then plug everything in again, by the wire list.

Form: [insulation_form.csv](insulation_form.csv). One line for each part. A part without a line is not tested.
Trial T17 in [trials.csv](trials.csv) shows whether a person finds ten spoiled samples in this way. Until it has passed, the step is written but not proven.
"""
STEPS = """# Two work steps by hand for the board SB8

The machine does the long part, a person with a checked tool does the part that needs a measured force.

## CR1, crimps of the leads

Wire UL1007 AWG 20 in terminal Molex 43030-0001. Limits of the maker, sheet ATS-639004500.

1. Every lead: look at both ends with the lens. Strands stand 0.2 to 0.8 mm out in front, none lies beside the crimp, the sleeve sits in its claws.
2. Every lead: hang one terminal on the hook of the force gauge, hold the other end in the wire clamp, pull slowly to 30 N, wait 5 seconds. Nothing moves. This is half of what the crimp has to hold, so it does no harm.
3. First and last lead of each run, and every tenth: height over the strands with the crimp micrometer, blade on top and point below, both ends. It has to be 0.91 to 0.99 mm. Outside: stop, set the lower die, throw away every lead since the last good measurement.
4. First lead after a change of die, wire or strip: pull it apart. It has to hold at least 57.9 N.

The press does not record its force. By our estimate one crimp needs about a third of what the press can give, and the position error of its motor then changes by only two or three counts of the encoder. That tells nothing about a missing strand. Pull and height do. A load cell under each die would be the next step when more than some hundred leads a day are made.

## TQ1, the four screws M3x10

N11 has run the screw down and stopped one turn before the head touches.

1. Set the torque screwdriver to 0.5 Nm. Check the number again before each board.
2. Turn slowly and count. The head touches after about one turn. The tool clicks between three quarters of a turn and one and a half turns after you have started.
3. It clicks earlier: the screw stands crooked in the thread or on the ground of the hole. Take it out and look at insert and screw.
4. It has not clicked after one and a half turns: the insert turns or the thread is gone. New foot.
5. Write turns and result on the form.

0.5 Nm gives about 800 N in the screw, less than a third of what M3 of class 8.8 may carry. The board lies on the brass, so the plastic does not carry this force.

Form: [hand_steps_form.csv](hand_steps_form.csv). Trials P01 and P06 show whether the two steps do what they promise. They have not been made.
"""


def drive_objects():
    """What the bus program sends to one motor of each of the two step drives, asked from the program itself."""
    sys.path.insert(0, str(H / 'Control'))
    import ethercat

    out = {}
    for make in ethercat.STEP:
        got = {}
        names = [f'X.{k + 1}' for k in range(ethercat.PLACES[make])]
        put = lambda i, sub, v, size: got.__setitem__((i, sub), v)
        ethercat.setup(put, put, names, {names[0]: dict(motor='CS-42', brake='yes')}, make)
        out[make] = {k: v for k, v in got.items() if 0x2000 <= k[0] < 0x2800}
    return out


OBJECT = [  # what it sets, object of the first source, object of the second source, remark
    ('closed loop with encoder', (0x2301, 0), (0x2011, 0), 'the 20 mm motor has no encoder: 1 there, 0 there'),
    ('pulses for one turn', (0x2302, 0), (0x2001, 0), 'four times the lines of the encoder'),
    ('take the pulses from the line above', None, (0x2057, 0), 'the second drive ignores them otherwise'),
    ('peak current in mA', (0x2303, 0), (0x2000, 0), 'by motor, AMP in Control/ethercat.py'),
    ('largest lag in pulses', (0x230D, 0), (0x2022, 0), 'half a turn'),
    ('input 1 has no limit function', (0x2510, 0), (0x2007, 1), 'home switch on both: it must show as bit 2 of 60FDh'),
    ('input 2 has no use', (0x2511, 0), (0x2007, 2), ''),
    ('input 3 has no use', (0x2512, 0), (0x2007, 3), ''),
    ('input 4 has no use', (0x2513, 0), (0x2007, 4), 'from the factory the second drive stops on it'),
    ('brake on', (0x2403, 0), None, 'the second drive has a terminal for the brake'),
    ('output 1 is the brake', (0x2520, 0), None, 'code 4 stands only in the table of the PC program'),
]
DRIVE_TEST = [
    (
        'Papers',
        'Compare type plate, manual and ESI file. Read 1018h:01 to :03 over the bus and write them down',
        'All three belong to the same type and version',
    ),
    ('First power', 'Drive alone, no motor, supply set to 48 V and 1 A', 'No fault shown, bus state PRE-OP'),
    (
        'Settings',
        'Put read_back = true into site.json. Start Control/bench.py MACHINE CARD PORT with a machine whose motors all sit on one step drive. The program sends every object of the table and reads it back',
        'It starts. A refused object, or one that reads back different, stops it and is named',
    ),
    (
        'Process data',
        'All motors of the drive connected: 6040h and 607Ah out, 6041h, 6064h, 603Fh and 60FDh back',
        'State OP for 10 min at 4 ms, 150,000 rounds, none lost, each motor answers in its own place',
    ),
    (
        'Direction and scale',
        '10 turns on each axis, mark on the shaft',
        '40,000 counts, mark back within 1 degree, same direction on every axis',
    ),
    (
        'Home switch',
        'Press the lever switch on input 1 of each axis. Its common wire goes to 0 V',
        'Bit 2 of 60FDh changes, of this axis only. No input stops the axis',
    ),
    (
        'Brake',
        'Motor with brake holds 1.5 times the load of its axis. Switch the axis off, then take the 48 V away',
        'Moves less than 0.1 mm both times',
    ),
    ('Load', 'Trial T1, then trial T4 with the 57 mm motor, from trials.csv', 'As in trials.csv'),
    (
        'Lag',
        'Current set to 500 mA, motor at 60 rpm, brake its shaft with a clamp, not by hand',
        'Fault within half a turn, the other axes keep on running',
    ),
    (
        'Bus cut',
        'Pull the network plug while all axes run at 300 rpm',
        'All stop, brakes shut within 0.2 s, no move when the plug is back',
    ),
    (
        'Power cut',
        'Take the 48 V away for 5 s while the program runs, ten times',
        'State OP again each time, place kept within 0.5 mm, no move by itself',
    ),
    (
        'All together',
        'All axes of the drive at the current of their motors for 2 h, 35 C around the drive',
        'No fault, housing below 70 C',
    ),
]


def step_drive():
    """Papers/Step_drive.md: the test the first drive must pass before the others are ordered, for both makers. Returns the settings that the table lacks."""
    sent = drive_objects()
    first, second = sent['CL57E-4A'], sent['EST60X2']
    h = lambda k: f'{k[0]:04X}h:{k[1]:02d}' if k else 'none'
    T = [
        dict(what=a, CL57E_4A=h(b), value=first.get(b, ''), EST60X2=h(c), value_there=second.get(c, ''), remark=d)
        for a, b, c, d in OBJECT
    ]
    odd = [f'CL57E-4A {h(k)}' for k in set(first) ^ {o[1] for o in OBJECT if o[1]}]
    odd += [f'EST60X2 {h(k)}' for k in set(second) ^ {o[2] for o in OBJECT if o[2]}]
    D = [dict(no=i, step=a, how=b, passes_if=c) for i, (a, b, c) in enumerate(DRIVE_TEST, 1)]
    wr('step_drive_test.csv', [d | dict(CL57E_4A='', EST60X2='', name='', date='') for d in D])
    n = sum(f(r['quantity']) for r in rd('Parts/to_order.csv') if r['item'] == 'CL57E-4A')
    (OUT / 'Step_drive.md').write_text(
        f"""# Step drive: acceptance test and second source

**No drive has been tested yet.** One drive of each maker is bought first (trials T1 and T4 of [trials.csv](trials.csv)). The other {n - 1:.0f} are ordered when the first one has passed every line. Write the results into [step_drive_test.csv](step_drive_test.csv).

## The two drives

| | First source | Second source |
|---|---|---|
| Type | Xin Lichuan CL57E-4A | Rtelligent EST60X2 |
| Page | https://en.xlichuan.com/product-xq/202.html | https://www.rtelligentglobal.com/new-dual-axis-field-bus-type-closed-loop-stepper-drive-est60x2-product |
| Manual | https://ae-pic-a1.aliexpress-media.com/kf/S93022b27466c4dd4b17b5118aa8b00b7z.pdf | https://www.rtelligentglobal.com/uploads/Rtelligent-EST60X2-EtherCAT-Stepper-Drive-User-Manual-V2.02.pdf |
| Motors on one drive | 4 | 2: two drives take the place of one |
| Supply | 24 to 50 V | 20 to 80 V |
| Largest peak current | 5.6 A | 6 A |
| Inputs for each motor | 3, 12 to 24 V | 4, 24 V, switched to 0 V only |
| Brake | output 1, 100 mA at most | own terminal, 24 V |
| Price seen for four motors | 113 USD | 2 x 130 USD |

To change over, set `STEP_DRIVE` in `Control/ethercat.py` to `EST60X2`. The program then counts two motors on each drive and sends the other objects. Not done yet: the place in the cabinets and the wiring list for the second drive. Its size stands only in a picture of the manual, so measure the trial piece.

## Settings that the program sends to each motor

Motor n lies 0x800 x (n - 1) higher on both drives. The values are those of a 42 mm motor with brake, read from the program when this page was made.

{table(T, ['what', 'CL57E_4A', 'value', 'EST60X2', 'value_there', 'remark'])}

The manual of the second drive does not say how the process data of its second motor are numbered. Line 4 of the test settles that.

## The test

{table(D, ['no', 'step', 'how', 'passes_if'])}

A drive that fails one of the lines 1 to 7 goes back. If it fails line 8, try the next larger motor first. If the first source fails for good, the second one takes its place after it has passed the same lines.
""",
        encoding='utf-8',
    )
    return sorted(odd)


def main():
    OUT.mkdir(exist_ok=True)
    R, miss = risks()
    wr('hazards.csv', R)
    (OUT / 'Insulation_test.md').write_text(HV1, encoding='utf-8', newline='\n')
    (OUT / 'Hand_steps_SB8.md').write_text(STEPS, encoding='utf-8', newline='\n')
    F = [
        ('CR1', f'lead LD1 number {i}', k, a, b, u)
        for i in range(1, 6)
        for k, a, b, u in (
            ('height left', 0.91, 0.99, 'mm'),
            ('height right', 0.91, 0.99, 'mm'),
            ('pull, 5 s', 30, '', 'N'),
        )
    ]
    F += [('TQ1', f'screw {i}', 'turns until the click at 0.5 Nm', 0.75, 1.5, 'turns') for i in range(1, 5)]
    wr(
        'hand_steps_form.csv',
        [
            dict(product='', step=a, part=b, value_of=k, least=l, most=h, unit=u, value='', good='', name='', date='')
            for a, b, k, l, h, u in F
        ],
    )
    wr(
        'insulation_form.csv',
        [
            dict(product='', part=a, step=b, limit_Mohm=c, value_Mohm='', good='', name='', date='')
            for a, b, c in [
                *((f'lead LD1 number {i}', 'HV1', 20) for i in range(1, 6)),
                ('wiring, circuit', 'HV2', 0.5),
            ]
        ],
    )
    sf = rd('Electrical/safety.csv')
    wr(
        'validation.csv',
        [dict(no=a, function=b, how=c, passes_if=d, result='', name='', date='') for a, b, c, d in VAL],
    )
    nc = electrician()
    Q = quotes()
    T = trials()
    odd = step_drive()
    hi = [r for r in R if r['needed_PL'] in 'de']
    cnt = C.Counter(r['hazard'] for r in R)
    left = C.Counter(r['risk_left'] for r in R)
    sheet = [
        '# Hazards, sheets for signature',
        '',
        SECOND % '../',
        '',
        'For the competent person. Each line is one entry of [hazards.csv](hazards.csv). Sign a line only after you have seen the evidence and the named tests have passed. '
        'An empty line means: not accepted. Nothing on these sheets is signed yet, and nobody may work on the line before all of them are.',
        '',
        f"{len(R)} hazards. Risk that is left by our own judgement: {', '.join(f'{v} {k}' for k, v in sorted(left.items()))}. Your judgement goes first.",
        '',
    ]
    for haz in cnt:
        rows = [r for r in R if r['hazard'] == haz]
        sheet += [
            f'## {haz}',
            '',
            f"Left over: {'; '.join(sorted({r['left_over'] for r in rows}))}",
            '',
            'Evidence: '
            + ', '.join(
                f"[{e}]({'../' + e if not e.startswith('Papers/') else e[7:]})" for e in rows[0]['evidence'].split()
            ),
            '',
            '| No | Where | How it can happen | S F P, level | Measure | Risk left | Tests | Name, signature, date |',
            '|---|---|---|---|---|---|---|---|',
        ]
        sheet += [
            f"| {r['no']} | {r['where']} | {r['how_it_can_happen']} | {r['S']} {r['F']} {r['P']}, {r['needed_PL']} | {r['measure']} | {r['risk_left']} | {r['proof']} |  |"
            for r in rows
        ] + ['']
    (OUT / 'Hazards_to_sign.md').write_text('\n'.join(sheet), encoding='utf-8')
    (OUT / 'Risk_assessment.md').write_text(
        f"""# Risk assessment, draft for the consultant

{SECOND % '../'}

Method: ISO 12100, needed performance level by the risk graph of ISO 13849-1. Made from the design data. **Not reviewed, not signed. A competent person must check, complete and sign it before anybody works on the line.**

- {len(R)} hazards: {', '.join(f'{k} {v}' for k, v in cnt.most_common())}. All in [hazards.csv](hazards.csv).
- {len(hi)} need performance level d. None needs e, because nobody enters while something can move.
- People enter for changing material and tools, cleaning and repair. Setting with the door open is not intended. If you want it, it needs an enabling switch and reduced speed, which are **not** designed.

## The hazards that need level d

{table(hi, ['no', 'where', 'hazard', 'how_it_can_happen', 'measure', 'proof'])}

## Safety functions that exist

{table(sf, ['function', 'applies_to', 'needed', 'result'])}

## Questions only a person can answer

1. Is one stop zone for the whole line acceptable for your work?
2. Do cleaning or fault finding need moves with the door open?
3. Which state rules apply to registering the plant and to the used workshop machines?
4. Who gets a padlock, and who instructs new people?
""",
        encoding='utf-8',
    )
    (OUT / 'Validation_plan.md').write_text(
        f"""# Validation plan, draft

{SECOND % '../'}

Done after wiring, before the first automatic run. Each line is signed in [validation.csv](validation.csv).

{table([dict(no=a, function=b, how=c, passes_if=d) for a, b, c, d in VAL], ['no', 'function', 'how', 'passes_if'])}
""",
        encoding='utf-8',
    )
    (OUT / 'README.md').write_text(
        f"""# Papers

{SECOND % '../'} Floor plan, fumes, hand steps, insulation test, inspection plan, trials and the test of the step drive serve both.

Prepared for the people who must decide, sign, connect or measure. **Nothing here is signed, sent or measured yet.**

| For | File |
|---|---|
| Safety consultant | [Risk_assessment.md](Risk_assessment.md), [Hazards_to_sign.md](Hazards_to_sign.md), [hazards.csv](hazards.csv), [Validation_plan.md](Validation_plan.md), [safety circuit](../Electrical/Safety/settings.md), [Fumes.md](Fumes.md) |
| Licensed electrician | [Electrician](Electrician/README.md) |
| Machinist | [Inspection_plan.md](Inspection_plan.md), with [inspection.csv](../Parts/inspection.csv) and [gauges.csv](../Parts/gauges.csv) |
| Buying | [Quotes](Quotes/request.md), every line with its part number: [to_order.csv](../Parts/to_order.csv), dates: [order_dates.csv](../Parts/order_dates.csv), by supplier: [order_plan.csv](../Parts/order_plan.csv) |
| Trials before the big order | [trials.csv](trials.csv), [Step_drive.md](Step_drive.md) |
| Crimps and screws of the board SB8, steps and form | [Hand_steps_SB8.md](Hand_steps_SB8.md), [hand_steps_form.csv](hand_steps_form.csv) |
| Insulation test by hand, step and form | [Insulation_test.md](Insulation_test.md), [insulation_form.csv](insulation_form.csv) |
| Assembly | [heavy.csv](heavy.csv): parts to lift with a crane or two people |
| | [Machines](../Machines): each folder has brackets.csv, the order for all screws, glue joints and clamps, with length, torque and side for the key |

Most delivery times in order_plan.csv are assumed. Write the quoted ones into `inputs/suppliers.csv` and run `python -B src/buying.py`.
""",
        encoding='utf-8',
    )
    used = {t for r in R for t in re.findall(r'V\d+', r['proof'])}
    lost = used - {v[0] for v in VAL}
    print(
        f'papers: hazards {len(R)}, {len(hi)} need level d | machines without a hazard line {sorted(miss) or "none"} | circuits {nc} | quote packs {len(Q)}, {sum(q["lines"] for q in Q)} lines | trials {len(T)} | proofs missing {sorted(lost) or "none"} | drive settings not in the table {odd or "none"}'
    )
    return bool(miss or lost or odd or len(sf) < 5)


if __name__ == '__main__':
    sys.exit(main())
