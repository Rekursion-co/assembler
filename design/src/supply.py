"""From the mains to the machine rails: motor groups, supplies, breakers, fuses and cables. Called by electrical.py.

Writes Electrical/circuits.csv (every 230 V circuit), Electrical/feeds.csv (every cable that leaves a 24 or 48 V supply) and Electrical/heaters.csv, and returns the lines
for the buying list. A proposal from calculation. A licensed electrician has to check and sign it.
"""

import collections as C
import csv
import math
import pathlib

H = pathlib.Path(__file__).resolve().parents[1]

import leads
from homeswitch import FAST

SUPPLY_W = 480.0  # Mean Well NDR-480, 48 V or 24 V
HEAT_W = 1000.0  # Mean Well RSP-1000-48
EFFICIENCY = 0.92
TOGETHER = 0.7  # share of all loads that is on at the same moment
FULL = 0.8  # a supply is planned for this share of its power
GROUP_W = SUPPLY_W * FULL / TOGETHER  # motors on one supply
LEAK_SUPPLY, LEAK_SERVO = 2.0, 3.5  # mA. Supply: data sheet NDR-480 at 240 V. Servo drive: assumption, to be measured
RCD_MA, RCD_SHARE = 30.0, 0.35  # normal leakage stays below this share, or the device trips for nothing
RCD_MOST = 5  # circuits behind one device, docs/decisions.md
FUSES = (
    1.0,
    2.0,
    3.0,
    4.0,
    5.0,
    7.5,
    10.0,
)  # A, blade fuses. A 480 W supply gives 21 A at most: twice its current opens a blade fuse in 5 s (ISO 8820-3)
THIN_A = 5.0  # a cable with a bigger fuse gets at least 2.5 mm2
BRAKE_A, BRAKES_PER_BOARD = 0.25, 16
SPARE = 1.1  # cable to buy over cable planned
CORES = (2, 3, 4, 5, 6, 8, 12, 18, 25)  # sold. More wires go in two cables
HEATERS = (  # machine, heater, W, V, temperature it needs, temperature where both limits open (Parts/second_c.csv, row C7; plastics: usual values for PETG and ASA)
    ('N09', 'Oven heater', 750.0, 48, 265, 300),
    ('H-Polymer', 'Heated chuck strips', 147.0, 48, 100, 130),
    ('H-Polymer', 'heater', 50.0, 24, 260, 290),
)
MAINS = ('N09',)  # rails whose temperature controllers take 230 V. All others take 24 V: their rails have no 230 V
OVEN_W, OVEN_LEAK = 6, 0.25  # W and mA of such a controller: 6 VA by its data sheet, the leakage is an assumption
HUB_W, HUB_LEAK = (
    28,
    0.25,
)  # W from the mains and mA for the supply of one USB hub, 12 V 2 A by its data sheet. The leakage is an assumption
HEATER_BREAKER = 20.0  # A, direct current, for the heater of 15.6 A. A 16 A breaker carries only 15.3 A at 40 C (Chint, table of the NB1-63), and the supply gives 21 A at most
OWN_FANS = sum(
    int(r['fans'])
    for r in csv.DictReader(
        open(pathlib.Path(__file__).resolve().parents[1] / 'Motors/inputs/cabinet_air.csv', encoding='utf-8-sig')
    )
    if r['area'] == 'Cabinets'
)  # in the doors of the cabinets power, D1 and D2
CENTRAL = (  # 24 V inside the power cabinet: feed, what hangs on it, A. Behind the battery unit, so that a door can be opened in a power cut. The fans stand in a power cut
    ('Battery unit', 'the three feeds below and 1 A to charge', 5.75),
    ('Safety circuit', 'safety controller, its contactors and relays, one door lock of 12 W and the horns', 1.6),
    ('Door locks and lamps', 'three lamp towers, smoke alarms, input module, receivers in the three door locks', 1.15),
    ('Computers and network', 'converter for two computers and the network switch, RS485 ports, input module', 1.9),
    ('Cabinet fans', f'{OWN_FANS} own fans M36C of 0.42 A', round(OWN_FANS * 0.42, 2)),
)
SOCKET_M = 4.0  # of mains cable for each socket of a USB hub, in the tray over the line. Assumption: measure it
FRAME_BAR = 23  # earth wires on one bar of 24 screws, beside the main bond
WAYS = 12  # fuses in one block
SAFE_M = 22 * 8  # field cables of the safety circuit, see Electrical/Safety/cables.csv: 8 m each on average, assumption
LOCK_M = 3 * 10  # of each of the two screened cables to the door locks, with spare
COIL_A, LIMIT_CONTACT_A = (
    0.5,
    3.0,
)  # contactor AF09 at 24 V while it pulls in; relay contact of K8AK-TH and of the controller


def groups(drives):
    """Neighbouring drives share one 48 V supply. drives: [(name, W)] of one cabinet in order. Returns {name: group number}."""
    out, n, load = {}, 1, 0.0
    for name, w in drives:
        if load and load + w > GROUP_W:
            n, load = n + 1, 0.0
        out[name] = n
        load += w
    return out


def module(rail, kind):
    """Which type of a module this rail takes: (name of the table T in electrical.py)."""
    return kind + ' 230 V' if kind == 'TC1' and rail in MAINS else kind


def share(loads, most):
    """Loads on as few supplies as possible, evenly, the biggest first. Returns the supply number of each."""
    n = max(1, math.ceil(sum(loads) / most))
    while True:
        room, out = [0.0] * n, [0] * len(loads)
        for j in sorted(range(len(loads)), key=lambda j: -loads[j]):
            k = min(range(n), key=lambda i: room[i])
            room[k] += loads[j]
            out[j] = k + 1
        if max(room) <= most + 1e-6:
            return out
        n += 1


def fuse(amps):
    """A fuse of 10 A needs four seconds in a short circuit. The supply gives up after three and takes all its other feeds along. 7.5 A opens in time."""
    if 6.0 < amps <= 7.5 / 1.15:  # a blade fuse carries 110 % of its rating for ever
        return 7.5
    return next(f for f in FUSES if f >= 1.25 * amps)


def cable_loops():
    """One row for each moving group with cables, from cables.py."""
    with open(H / 'data/cable_loops.csv', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sockets(circuits, n):
    """The circuit of the sockets for n USB hubs. Their supplies are plugs of 230 V with 12 V 2 A."""
    for c in circuits:
        if c['circuit'] == 'P-U1':
            full = HUB_W * n
            c.update(feeds=f'{n} sockets for the supplies of the USB hubs', full_W=full, input_A=round(full / 230, 2), leakage_mA=HUB_LEAK * n)  # fmt: skip


def plan(motors, rails, area, hubs):
    """motors: rows of drives.csv, rails: rows of rails.csv, area(I, length, V, drop) gives the cable, hubs: USB hubs with a supply of their own. Returns circuits, feeds, heaters."""
    circuits, feeds = [], []

    def circuit(name, what, cabinet, feeds_, full, leak, breaker, switched):
        circuits.append(
            dict(
                circuit=name,
                supply=what,
                cabinet=cabinet,
                feeds=feeds_,
                full_W=round(full),
                input_A=round(full / 230, 2),
                leakage_mA=leak,
                breaker=breaker,
                contactors='behind both' if switched else 'none, stays on in a stop',
                phase='',
                residual_device='',
            )
        )

    def feed(name, start, to, what, volts, amps, length, drop, cut=None):
        mm2 = max(area(amps, length, volts, drop) or 99, 0.75)
        f = cut or fuse(amps)
        if f > THIN_A:
            mm2 = max(mm2, 2.5)
        feeds.append(
            dict(
                feed=name,
                starts_at=start,
                goes_to=to,
                carries=what,
                volts=volts,
                load_A=round(amps, 2),
                protection_A=f,
                protection='breaker, DC' if cut else 'blade fuse',
                cable_mm2=mm2,
                length_m=round(length, 1),
                drop_pct=round(100 * 2 * length * 0.0195 * amps / mm2 / volts, 2),
            )
        )

    step, servo = C.defaultdict(list), C.defaultdict(list)
    for m in motors:
        (step if '.' in m['drive'] else servo)[m['breaker']].append(float(m['watts']))
    for g, w in sorted(step.items()):
        circuit(
            g,
            '48 V 480 W',
            g[:2],
            f'{len(w)} step motors, {sum(w):.0f} W',
            SUPPLY_W / EFFICIENCY,
            LEAK_SUPPLY,
            'C10',
            True,
        )
    for g, w in sorted(servo.items()):
        circuit(
            g,
            '230 V servo drives',
            g[:2],
            f'{len(w)} servo motors, {sum(w):.0f} W',
            sum(w) / 0.8,
            LEAK_SERVO * len(w),
            'C16',
            True,
        )

    most = SUPPLY_W / 24 * FULL / TOGETHER
    logic = share([float(r['logic_A']) for r in rails] + [CENTRAL[0][2]], most)
    brakes = [(c, sum(m['brake'] == 'yes' and m['drive'].startswith(c) for m in motors)) for c in ('D1', 'D2')]
    boards = [
        (c, k + 1, min(BRAKES_PER_BOARD, n - k * BRAKES_PER_BOARD))
        for c, n in brakes
        for k in range(math.ceil(n / BRAKES_PER_BOARD))
    ]
    switched = share([float(r['switched_A']) for r in rails] + [n * BRAKE_A for *_, n in boards], most)
    for i in range(max(logic)):
        n = sum(k == i + 1 for k in logic[: len(rails)])
        more = ' and the battery unit' if logic[-1] == i + 1 else ''
        circuit(
            f'P-L{i + 1}',
            '24 V 480 W',
            'power',
            f'electronics of {n} rails{more}',
            SUPPLY_W / EFFICIENCY,
            LEAK_SUPPLY,
            'C10',
            False,
        )
    # the controller of the oven shows the temperature also while a stop holds the heater off
    circuit(
        'P-C1', '230 V controller', 'power', 'temperature controller of the oven N09', OVEN_W, OVEN_LEAK, 'C2', False
    )
    for i in range(max(switched)):
        n = sum(k == i + 1 for k in switched)
        circuit(
            f'P-S{i + 1}',
            '24 V 480 W',
            'power',
            f'switched loads of {n} rails and brake boards',
            SUPPLY_W / EFFICIENCY,
            LEAK_SUPPLY,
            'C10',
            True,
        )
    circuit('P-H1', '48 V 1000 W', 'power', 'heaters', HEAT_W / 0.9, LEAK_SUPPLY, 'C10', True)
    circuit('P-O1', '230 V oven fan', 'power', 'fan in the oven N09, over its relay', 46, 0.5, 'C10', True)
    circuit('P-U1', '230 V sockets', 'power', '', 0, 0, 'C10', False)
    sockets(circuits, hubs)
    for r, a, b in zip(rails, logic, switched):
        length = float(r['supply_m'])
        feed(f"{r['rail']} logic", f'P-L{a}', 'rail ' + r['rail'], 'electronics', 24, float(r['logic_A']), length, 0.04)
        feed(
            f"{r['rail']} switched",
            f'P-S{b}',
            'rail ' + r['rail'],
            'loads that a stop switches off',
            24,
            float(r['switched_A']),
            length,
            0.04,
        )
    for (c, k, n), b in zip(boards, switched[len(rails) :]):
        feed(f'{c} brakes {k}', f'P-S{b}', f'relay board {k} in {c}', f'{n} brakes', 24, n * BRAKE_A, 5.0, 0.04)
    left = C.Counter({i + 1: 0.0 for i in range(max(logic))})
    for a, k in zip([float(r['logic_A']) for r in rails] + [CENTRAL[0][2]], logic):
        left[k] += a
    for i, (name, what, amps) in enumerate(CENTRAL):
        calm = min(left, key=left.get)  # the supply with the smallest load
        start = f'P-L{logic[-1]}' if not i else f'P-L{calm}' if name == 'Cabinet fans' else 'battery unit'
        feed(name, start, 'power cabinet', what, 24, amps, 1.0, 0.04)
    heaters = []
    for m, name, w, v, need, limit in HEATERS:
        length = next(float(r['supply_m']) for r in rails if r['rail'] == m)
        if v == 48:
            feed(
                f'{m} {name}',
                'P-H1',
                'rail ' + m,
                'heater',
                48,
                w / v,
                length,
                0.04,
                cut=HEATER_BREAKER if w > 300 else 6.0,
            )
        heaters.append(
            dict(
                machine=m,
                heater=name,
                watts=w,
                volts=v,
                heater_A=round(w / v, 2),
                needs_C=need,
                first_limit='alarm contact of the temperature controller TC1',
                first_opens='coil of the first contactor',
                second_limit='K8AK-TH11S with its own thermocouple, stays open until a person resets it',
                second_opens='coil of the second contactor',
                limit_C=limit,
                contact_A=LIMIT_CONTACT_A,
                contact_carries_A=COIL_A,
            )
        )
    # one phase and at most this leakage for each residual current device. Servo drives alone: their leakage is only assumed
    phase = dict(L1=0.0, L2=0.0, L3=0.0)
    n = 0
    for kind in (
        [c for c in circuits if c['contactors'] != 'behind both'],
        [c for c in circuits if c['contactors'] == 'behind both' and 'servo' not in c['supply']],
        [c for c in circuits if 'servo' in c['supply'] and c['cabinet'] == 'D1'],
        [c for c in circuits if 'servo' in c['supply'] and c['cabinet'] == 'D2'],
    ):
        left = sorted(kind, key=lambda c: -c['input_A'])
        while left:
            n += 1
            p = min(phase, key=phase.get)
            leak, many = 0.0, 0
            for c in list(left):
                if leak and leak + c['leakage_mA'] > RCD_MA * RCD_SHARE or many == RCD_MOST:
                    continue
                leak, many = leak + c['leakage_mA'], many + 1
                phase[p] += c['input_A']
                c.update(phase=p, residual_device=f'R{n}')
                left.remove(c)
    return circuits, feeds, heaters


def cable_name(kind, cores, mm2):
    n = next(c for c in CORES if c >= cores)
    kind = 'shielded signal' if kind == 'shielded signal' else 'power' if kind == 'power' else 'signal'
    return f'{kind} cable {n} x {mm2:g} mm2'


def buying(circuits, feeds, heaters, wires, rails, motors, give_back):
    """Lines for the buying list: item, quantity, maker, part number, what, where. give_back: axes whose load feeds energy back when it goes down."""
    power, metre = 'power cabinet', 'metres, 10 % spare'
    steps = [m for m in motors if '.' in m['drive']]
    count = lambda what: sum(c['supply'].startswith(what) for c in circuits)
    pick = lambda what: sum(f['protection'].startswith(what) for f in feeds)
    rcd = len({c['residual_device'] for c in circuits})
    n48, n24 = count('48 V 480'), count('24 V 480')
    fuses = pick('blade')
    size = C.Counter(f['protection_A'] for f in feeds if f['protection'].startswith('blade'))
    L = [
        (
            '48 V motor supply 480 W',
            n48,
            'Mean Well',
            'NDR-480-48',
            'one for each motor group, see circuits.csv',
            'cabinets D1 and D2',
        ),
        (
            'Braking clamp 52 V with resistor',
            len({m['breaker'] for m in motors if m['axis'] in give_back and '.' in m['drive']}),
            'any',
            'brake chopper 48 V, 100 W resistor',
            'one for each motor supply with a load that gives energy back, see stopping.csv',
            'cabinets D1 and D2',
        ),
        (
            'Braking resistor of a servo drive',
            len({m['drive'] for m in motors if m['axis'] in give_back and '.' not in m['drive']}),
            'any',
            'braking resistor 100 W for the servo A6-400EC',
            'between P and C of the drive. The A6 drives up to 400 W have none inside, and the lift gives back 800 J each time it goes down',
            'cabinet D2',
        ),
        ('Drive fuse 48 V 16 A', n48, 'any', 'DC breaker 16 A', 'one for each motor group', 'cabinets D1 and D2'),
        (
            '24 V supply 480 W',
            n24,
            'Mean Well',
            'NDR-480-24',
            'electronics and switched loads apart, see circuits.csv',
            power,
        ),
        ('48 V supply 1000 W', 1, 'Mean Well', 'RSP-1000-48', 'heaters', power),
        (
            'Supply breaker C10, 1 pole + N',
            sum(c['breaker'] == 'C10' for c in circuits),
            'any',
            'MCB C10 1P+N',
            'one before each supply, one for the oven fan and one for the sockets of the USB hubs. 18 mm wide',
            power,
        ),
        (
            'Breaker C2, 1 pole + N',
            sum(c['breaker'] == 'C2' for c in circuits),
            'any',
            'MCB C2 1P+N',
            'the temperature controller of the oven, 230 V that a stop leaves on',
            power,
        ),
        (
            'Cover for the terminals of a controller',
            len(MAINS),
            'RS PRO',
            '124-1083',
            'over the terminals of each controller that takes 230 V, with a label: live with the stop pressed',
            'machine rails',
        ),
        (
            'Servo breaker C16, 1 pole + N',
            sum(c['breaker'] == 'C16' for c in circuits),
            'any',
            'MCB C16 1P+N',
            'the few 230 V servos',
            power,
        ),
        (
            'Main breaker C32, 3 pole + N',
            1,
            'any',
            'MCB C32 3P+N',
            'main breaker, behind the main switch. It protects the filter of 36 A, the residual current devices of 40 A and wire of 6 mm2. The electrician decides',
            power,
        ),
        (
            'Main switch, lockable, 63 A 3 pole + N',
            1,
            'any',
            'isolator 63 A',
            'one place to lock everything off',
            power,
        ),
        ('Mains filter 3 phase 50 A', 1, 'any', 'EMC filter 50 A', '', power),
        (
            'Residual current breaker, type A, 30 mA',
            rcd,
            'Chint or equal',
            'RCD 40 A 2P type A 30 mA',
            'for at most five supplies each, behind the contactors',
            power,
        ),
        (
            'Main contactor',
            2,
            'Schneider',
            'LC1D25BD',
            'in series before everything that a stop switches off: 48 V, heaters, servos and the switched 24 V supplies. Mirror contacts are read back',
            power,
        ),
        (
            'Fuse block for 12 blade fuses, with lamps and zero bar',
            sum(
                math.ceil(n / WAYS)
                for n in C.Counter(f['starts_at'] for f in feeds if f['protection'] == 'blade fuse').values()
            ),
            'Jaycar',
            'SZ2032',
            f'{fuses} cables start here, see Electrical/Cabinets/terminals.csv. Each supply has blocks of its own',
            power,
        ),
        (
            'Blade fuses ATO',
            sum(n + math.ceil(n / 2) for n in size.values()),
            'any',
            'blade fuse ATO',
            ', '.join(f'{n + math.ceil(n / 2)} x {a:g} A' for a, n in sorted(size.items())) + ', one spare for two',
            power,
        ),
        *(
            (
                f'Heater breaker, DC {a:g} A',
                n,
                'any',
                f'DC breaker {a:g} A',
                'where a 48 V heater cable starts. The electrician decides',
                power,
            )
            for a, n in sorted(C.Counter(f['protection_A'] for f in feeds if f['protection'].startswith('breaker')).items(), reverse=True)
        ),  # fmt: skip
        (
            'Temperature limit relay, third one',
            len(heaters) - 2,
            'Omron',
            'K8AK-TH11S',
            'each heater has its own. Two are in Parts/order.csv',
            'machine rails',
        ),
        (
            'Thermocouple type K with ring',
            3 * len(heaters),
            'any',
            'thermocouple K, ring M4, 2 m',
            'two for the controller of each heater and one for its limit relay. Their leads reach the rail uncut',
            'at the heaters',
        ),
    ]
    run, runs = C.Counter(), C.Counter()
    for w in wires:
        if w['cable'] == 'motor cable' or not w['cores']:  # USB cameras have their own cable
            continue
        many = math.ceil(w['cores'] / CORES[-1])
        k = cable_name(w['cable'], math.ceil(w['cores'] / many), float(w['area_mm2']))
        run[k] += many * w['length_m']
        runs[k] += many
    by = C.defaultdict(list)
    for f in feeds:
        by[f['goes_to']].append(f)
    by.pop('power cabinet')  # single wires
    for to, F in by.items():  # both 24 V feeds of a rail in one cable where they are thin
        thin = [f for f in F if f['cable_mm2'] <= 1.0 and f['volts'] == 24]
        if len(thin) == 2:
            run[cable_name('power', 4, max(f['cable_mm2'] for f in thin))] += thin[0]['length_m']
            runs[cable_name('power', 4, max(f['cable_mm2'] for f in thin))] += 1
        for f in F if len(thin) < 2 else [f for f in F if f not in thin]:
            run[cable_name('power', 2, f['cable_mm2'])] += f['length_m']
            runs[cable_name('power', 2, f['cable_mm2'])] += 1
    L += [
        (k, math.ceil(v * SPARE), 'any', k, f'{metre}, {runs[k]} runs', 'machines and cable trays')
        for k, v in sorted(run.items())
    ]
    way = sum(float(r['supply_m']) for r in rails)
    frames = len({m for r in rails for m in r['serves'].split()})
    ends = C.Counter()  # wire ends by size
    for w in wires:
        if w['cable'] != 'motor cable':
            ends[float(w['area_mm2'])] += 2 * int(w['cores'])
    for f in feeds:
        ends[float(f['cable_mm2'])] += 4
    ends = {a: math.ceil(n * SPARE / 100) * 100 for a, n in ends.items() if n}
    loops = cable_loops()
    flat = sum(int(r['carries']) for r in loops if 'flat cable' in r['shape'])
    L += [
        (
            'Feed cable 5 x 10 mm2 from the building',
            15,
            'any',
            'mains cable 5 x 10 mm2',
            'metres. The electrician decides by the way to the board',
            'to the power cabinet',
        ),
        (
            'Mains cable 3 x 1.5 mm2',
            math.ceil(
                (
                    sum(c['cabinet'] != 'power' for c in circuits) * 5
                    + SOCKET_M * sum(int(c['feeds'].split()[0]) for c in circuits if c['supply'] == '230 V sockets')
                    + 2 * next(float(r['supply_m']) for r in rails if r['rail'] == 'N09')
                )
                * SPARE
            ),
            'any',
            'mains cable 3 x 1.5 mm2',
            metre,
            'power cabinet to D1 and D2, to the oven fan, to the controller of the oven and to the sockets of the USB hubs',
        ),
        (
            'Wire 6 mm2 for the cabinets',
            50,
            'any',
            'single wire 6 mm2',
            'metres, for 4 and 6 mm2, colours in Electrical/Cabinets',
            'cabinets',
        ),
        (
            'Wire 2.5 mm2 for the cabinets',
            200,
            'any',
            'single wire 2.5 mm2',
            'metres, colours in Electrical/Cabinets',
            'cabinets',
        ),
        (
            'Wire 1 mm2 for the cabinets',
            200,
            'any',
            'single wire 1 mm2',
            'metres, colours in Electrical/Cabinets',
            'cabinets',
        ),
        (
            'Cable for home switches and the safety circuit, 4 x 0.22 mm2',
            math.ceil((sum(float(m['reach_m']) for m in steps if m['axis'] not in FAST) + SAFE_M) * SPARE / 100) * 100,
            'any',
            'control cable 4 x 0.22 mm2',
            f'metres in rolls of 100 m, {sum(m['axis'] not in FAST for m in steps)} runs beside the motor cables and 22 runs of the safety circuit',
            'cabinets to the machines, buttons and doors',
        ),
        (
            'Screened cable for contacts and supply of the door locks, 6 x 0.25 mm2',
            LOCK_M,
            'any',
            'shielded signal cable 6 x 0.25 mm2',
            'metres, three runs WB1 to WB3',
            'power cabinet to the doors',
        ),
        (
            'Screened cable for the solenoids of the door locks, 4 x 0.25 mm2',
            LOCK_M,
            'any',
            'shielded signal cable 4 x 0.25 mm2',
            'metres, three runs WY1 to WY3. One core in use, the others and the screen on earth',
            'power cabinet to the doors',
        ),
        (
            'Earthed mat with wrist strap',
            2,
            'any',
            'mat 1000 x 500 mm with wrist strap',
            'solder bench and the bench where boards are tested',
            'benches',
        ),
        (
            'Small fridge for solder paste',
            1,
            'any',
            'bar fridge 43 l',
            'solder paste only, no food, thermometer inside',
            'beside the solder bench',
        ),
        (
            'Cable for home sensors without contact, 4 x 0.44 mm2',
            math.ceil(sum(float(m['reach_m']) for m in steps if m['axis'] in FAST) * SPARE / 100) * 100,
            'any',
            'control cable 4 x 0.44 mm2',
            f'metres in a roll of 100 m, {sum(m["axis"] in FAST for m in steps)} runs. The maker of the sensor asks for at least AWG 22',
            'cabinets to the machines',
        ),
        (
            'Relay with 4 contacts and socket',
            3,
            'any',
            'relay 4 changeover 24 V DC with socket and diode',
            'K3 door lock, K5 permission, K6 smoke and opening, see Electrical/Safety',
            power,
        ),
        (
            'Earth wire 6 mm2, green and yellow',
            math.ceil((way + frames * 1.5) * SPARE),
            'any',
            'earth wire 6 mm2',
            'metres, every machine frame, rail and cabinet to the main earth bar',
            'machines',
        ),
        (
            'Earth bar with 24 screws',
            6 + math.ceil((frames + 5) / FRAME_BAR),
            'any',
            'earth bar 24 screws',
            f'two in each cabinet, {math.ceil((frames + 5) / FRAME_BAR)} on the frame, see Electrical/Cabinets/earth.csv',
            'cabinets and frame',
        ),
        ('Ring lugs M6 for 6 mm2', 4 * frames, 'any', 'ring lug M6 6 mm2', 'with toothed washers', 'machines'),
        (
            'Bus cable, 2 x 2 x 0.25 mm2 shielded',
            math.ceil(way * 0.35 * SPARE / 10) * 10,
            'any',
            'bus cable 2 x 2 x 0.25 mm2',
            'metres, RS485 from rail to rail',
            'machines',
        ),
        *(
            (f'Network lead {m:g} m', n, 'any', f'network lead Cat 6 {m:g} m', 'from drive to drive, in and between the cabinets: Cabinets/leads.csv' + ', and from the switch to rails and devices' * (m == 5), 'cabinets and machines')
            for m, n in sorted((leads.buy(sorted({q['drive'].partition('.')[0] for q in motors})) + C.Counter({5: 2 * sum(w['cable'].startswith('Ethernet') for w in wires)})).items())
        ),  # fmt: skip
        ('Cable tray 100 mm', 12, 'any', 'cable tray 100 mm', 'metres', 'over the line'),
        (
            'Ferrules, 0.25 to 6 mm2',
            sum(ends.values()),
            'any',
            'ferrule',
            ', '.join(f'{n} x {mm2:g} mm2' for mm2, n in sorted(ends.items())) + ', one on each wire end',
            'everywhere',
        ),
        (
            'Oven fan, 230 V',
            1,
            'Zhaoli or equal in size',
            'YJ61-16',
            'shaded pole motor with shaft 6 mm and fan wheel, hangs in the roof of the oven N09, see Units/feeds.pdf',
            'N09',
        ),
        (
            'Socket for the supply of a USB hub',
            sum(int(c['feeds'].split()[0]) for c in circuits if c['supply'] == '230 V sockets'),
            'any',
            'socket 10 A in a box for the wall',
            'on the frame beside each hub, wired by the electrician',
            'frame',
        ),
        ('Cable gland M20 with nut', 40, 'any', 'cable gland M20', 'mains and heater cables', 'cabinets'),
        (
            'Cable entry with brush and clamping comb',
            6,
            'any',
            'brush entry with comb',
            'two in each cabinet for the motor and 24 V cables',
            'cabinets',
        ),
        (
            'Spiral wrap 12 mm',
            math.ceil(sum(float(r['wrap_mm'] or 0) for r in loops if 'flat cable' not in r['shape']) / 1000 * SPARE),
            'any',
            'spiral wrap 12 mm',
            'metres, one bundle for each moving group, lengths in data/cable_loops.csv',
            'moving groups',
        ),
        (
            'Flat cable 10 cores',
            math.ceil(flat * SPARE),
            'any',
            'flat cable FFC 10 x 1 mm, 254 mm',
            'one for each actuator, probe or scanner on a loop with flat cable, data/cable_loops.csv',
            'moving groups',
        ),
        (
            'Adapter from flat cable to terminals',
            math.ceil(2 * flat * SPARE),
            'any',
            'adapter FFC 1 mm to pins',
            'one at each end of a flat cable, on the clamp block',
            'moving groups',
        ),
        (
            'Cable clamp with rubber, M4',
            2 * sum('flat cable' not in r['shape'] for r in loops),
            'any',
            'P-clip 12 mm',
            'one before and one behind each loop, sized to the bundle (8 to 20 mm), places in data/cable_loops.csv',
            'moving groups',
        ),
    ]
    return [dict(zip(('item', 'quantity', 'maker', 'part_number', 'what', 'where'), r)) for r in L if r[1]]
