"""The safety circuit: every wire with two named ends, the logic of the controller as a table, its settings as a text for the maker's program, and the drawing.
Writes Electrical/Safety/wiring.csv, contacts.csv, logic.csv, settings.md and circuit.pdf. evals/safetylogic.py reads the two tables and plays every single fault.

Names and wire numbers are those of the power cabinet, so none of them stands there for something else too: the wires count from 6001, a reset button is SB and a smoke alarm BF
(R and F are residual current devices and fuse blocks). X0V, X24S, X24L and X24C are rows of terminals joined by a bridge. cabinets.py gives every wire its own clamp there.

Controller: ReeR MOSAIC M1S. Terminals and rules from its manual, 8540780 rev. 45 of 13/06/2025 (page 21 terminals, pages 150 to 153 outputs, page 243 delay):
https://cdn.automationdirect.com/static/manuals/mosaic/manual.pdf
Door lock: IDEM KLTM-RFID in the gate box UGB2-KLTM-RFID-RR (525002), 24 V to unlock, locks by a spring, escape release inside. Terminals from its manual, doc. 102540: R+ constant supply of the
receiver, S+ solenoid, 0V for both, contacts 11-12 and 21-22. They close only when the tongue is locked AND the receiver sees its coded tag, so without R+ the line stops.
Because 0V is shared, the lock can only be switched on the side of S+. That one core runs alone in a cable with an earthed screen (cables WY): a core that is hurt touches the screen and blows the fuse.
https://idemsafety.com/wp-content/uploads/2023/03/102540-KLT-RFID-Mar-21.pdf https://cdn.automationdirect.com/static/manuals/idemugb/102574.pdf
"""

import collections
import csv
import math
import pathlib

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Electrical/Safety'
DOORS, STOPS, SMOKES = 3, 6, 4
WARN_S = 5.0  # horn before the contactors close
COAST_S = 1.5  # the drives brake under control for this long, then the contactors open
FIRST = 6001  # number of the first wire. The power cabinet counts from 1, the wires of our own drives from 5000
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))


def wait_s():
    """How long the doors stay locked after the contactors have opened: the same rule as in safety.py."""
    stop = max(float(r['stop_s']) for r in rd('Electrical/stopping.csv'))
    assert COAST_S > stop + 0.5, stop
    return math.ceil(stop + 0.5) + 15


# contact: device, terminal, terminal, closed at rest (device not worked, coil without current), what works it
def contacts():
    C = []
    for i in range(1, STOPS + 1):
        C += [(f'S{i}', '11', '12', 1, f'S{i}'), (f'S{i}', '21', '22', 1, f'S{i}')]
    for i in range(1, DOORS + 1):  # at rest: door closed and locked
        C += [(f'B{i}', '11', '12', 1, f'B{i}'), (f'B{i}', '21', '22', 1, f'B{i}')]
        C.append((f'SB{i}', '13', '14', 0, f'SB{i}'))
        for k in ('OA', 'OI'):  # button outside and inside
            C += [(f'{k}{i}', '11', '12', 1, f'{k}{i}'), (f'{k}{i}', '13', '14', 0, f'{k}{i}')]
    C += [(f'BF{i}', '11', '12', 1, f'BF{i}') for i in range(1, SMOKES + 1)]
    C += [
        ('K1', '13', '14', 0, 'K1'),
        ('K1', '21', '22', 1, 'K1'),
        ('K2', '13', '14', 0, 'K2'),
        ('K2', '21', '22', 1, 'K2'),
    ]
    for k in ('K3', 'K5', 'K6'):
        for p in '1234':
            C += [(k, f'{p}1', f'{p}4', 0, k), (k, f'{p}1', f'{p}2', 1, k)]
    return C


def wires():
    """(from, terminal, to, terminal, cable, use). XS is the terminal strip of the safety circuit in the power cabinet. Field wires always start there."""
    W, n = [], 0
    IN = 'cabinet'

    def x():
        nonlocal n
        n += 1
        return 'XS', str(n)

    def w(a, b, use, cable=IN):
        W.append((*a, *b, cable, use))

    far = {}  # a clamp takes two wires at most, so what feeds several places goes on from the last of them

    def on(a, use, b):
        w(far.get((a, use), a), b, use)
        far[a, use] = b

    P, Z = ('X24S', '+'), ('X0V', '0')  # feed "Safety circuit"
    L = ('X24L', '+')  # feed "Door locks and lamps"
    w(P, ('A1', '1'), 'supply of the controller')
    w(('A1', '4'), Z, 'supply of the controller')

    def chain(start, items, end, use):
        """Contacts in series over the strip. items: (device, terminal, terminal, cable)."""
        here = x()
        w(start, here, use)
        for d, a, b, cable in items:
            w(here, (d, a), use, cable)
            here = x()
            w((d, b), here, use, cable)
        w(here, end, use)

    for k, (t, pole, i) in enumerate((('13', '1', '17'), ('14', '2', '18'))):
        a, b = ('11', '12') if not k else ('21', '22')
        chain(
            ('A1', t),
            [(f'S{j}', a, b, f'WS{j}') for j in range(1, STOPS + 1)],
            ('K6', f'{pole}1'),
            f'emergency stop, chain {"AB"[k]}',
        )
        w(('K6', f'{pole}4'), ('A1', i), f'emergency stop, chain {"AB"[k]}')
    for d in range(1, DOORS + 1):
        for k in (0, 1):
            t = str(13 + (2 * d + k) % 4)
            a, b = ('11', '12') if not k else ('21', '22')
            chain(('A1', t), [(f'B{d}', a, b, f'WB{d}')], ('A1', str(17 + 2 * d + k)), f'door {d}, channel {k + 1}')
    w(P, ('K1', '21'), 'both main contactors open')
    w(('K1', '22'), ('K2', '21'), 'both main contactors open')
    w(('K2', '22'), ('A1', '7'), 'both main contactors open')
    for o, k in (('5', 'K1'), ('6', 'K2'), ('9', 'K3'), ('10', 'K5')):
        w(('A1', o), (k, 'A1'), f'coil {k}')
        w((k, 'A2'), Z, f'coil {k}')
    chain(
        P,
        [(f'BF{i}', '11', '12', f'WF{i}') for i in range(1, SMOKES + 1)]
        + [(f'{k}{i}', '11', '12', f'W{k}{i}') for i in range(1, DOORS + 1) for k in ('OA', 'OI')],
        ('K6', 'A1'),
        'smoke alarms and open buttons',
    )
    w(('K6', 'A2'), Z, 'coil K6')
    w(P, ('K3', '11'), 'reset, only while the door lock relay has dropped')
    for i, t in zip(range(1, DOORS + 1), ('8', '11', '12')):
        a, b, use = x(), x(), f'reset at door {i}'
        w(far.get('reset', ('K3', '12')), a, use)
        far['reset'] = a
        w(a, (f'SB{i}', '13'), use, f'WR{i}')
        w((f'SB{i}', '14'), b, use, f'WR{i}')
        w(b, ('A1', t), use)
    for i in range(
        1, DOORS + 1
    ):  # button first, then the lock relay: a hurt cable of a button is only a pressed button
        a, b, c, d, e = x(), x(), x(), x(), x()
        w(far.get('unlock', ('K1', '22')), a, f'unlock door {i}')
        far['unlock'] = a
        for k in ('OA', 'OI'):
            w(a, (k + str(i), '13'), f'unlock door {i}', f'W{k}{i}')
            w((k + str(i), '14'), b, f'unlock door {i}', f'W{k}{i}')
        w(b, ('K3', f'{i + 1}1'), f'unlock door {i}')
        w(('K3', f'{i + 1}4'), c, f'unlock door {i}')
        w(c, (f'B{i}', 'S+'), f'unlock door {i}, alone in a cable with earthed screen', f'WY{i}')
        w(L, d, f'supply of the receiver in lock {i}')
        w(d, (f'B{i}', 'R+'), f'supply of the receiver in lock {i}', f'WB{i}')
        w((f'B{i}', '0V'), e, f'supply of the receiver in lock {i}', f'WB{i}')
        w(e, Z, f'supply of the receiver in lock {i}')
    w(L, ('K1', '13'), 'power is on')
    w(('K1', '14'), ('K2', '13'), 'power is on')
    w(('K2', '14'), ('K5', '11'), 'line may run')
    w(('K5', '14'), ('A2', 'DI1'), 'line may run: input 1 of the module that the line computer reads')
    w(('K2', '21'), ('K5', '21'), 'horn, 5 s before power comes')
    w(L, ('K5', '31'), 'red lamp, stopped')
    w(L, ('K6', '31'), 'smoke or open request, for the screen')
    w(('K6', '34'), ('A2', 'DI2'), 'smoke or open request, for the screen')
    w(('X24C', '+'), ('A2', '+'), 'supply of the input module')
    w(('A2', '-'), Z, 'supply of the input module')
    w(('A2', 'COM'), Z, 'common of the inputs')
    for i in range(1, DOORS + 1):
        for start, t, use in (
            (('K5', '11'), 'green', 'green lamp, power is on'),
            (('K5', '24'), 'horn', 'horn, 5 s before power comes'),
            (('K5', '32'), 'red', 'red lamp, stopped'),
        ):
            a = x()
            on(start, use, a)
            w(a, (f'H{i}', t), use, f'WH{i}')
        a = x()
        w((f'H{i}', '0'), a, 'lamps and horn', f'WH{i}')
        w(a, Z, 'lamps and horn')
    for i in range(1, SMOKES + 1):
        a, b = x(), x()
        w(L, a, f'supply of smoke alarm {i}')
        w(a, (f'BF{i}', '+'), f'supply of smoke alarm {i}', f'WF{i}')
        w((f'BF{i}', '-'), b, f'supply of smoke alarm {i}', f'WF{i}')
        w(b, Z, f'supply of smoke alarm {i}')
    return W


def logic(wait):
    """(name, block, inputs, value, unit, meaning). A block may only use what stands above it. Times and block names as in the maker's program."""
    B = [
        (
            'ES',
            'E-STOP',
            '17 18',
            3,
            'ms filter',
            'no emergency stop pressed, no smoke, no open button pressed. Double NC, test 13 and 14',
        ),
    ]
    for d in range(1, DOORS + 1):
        a = 17 + 2 * d
        B.append(
            (
                f'D{d}',
                'E-GATE',
                f'{a} {a + 1}',
                3,
                'ms filter',
                f'door {d} closed and locked. Double NC, test {13 + 2 * d % 4} and {14 + 2 * d % 4}',
            )
        )
    B += [
        (
            'P1',
            'USER RESTART MONITORED',
            'D1 8',
            '',
            '',
            'door 1 was closed and then its own button outside was pressed and let go',
        ),
        ('P2', 'USER RESTART MONITORED', 'D2 11', '', '', 'the same for door 2'),
        ('P3', 'USER RESTART MONITORED', 'D3 12', '', '', 'the same for door 3'),
        ('BUTTON', 'OR', '8 11 12', '', '', 'any of the three reset buttons'),
        ('PE', 'USER RESTART MONITORED', 'ES BUTTON', '', '', 'after an emergency stop any of the three buttons'),
        ('RUN', 'AND', 'P1 P2 P3 PE', '', '', 'the line may run'),
        ('ON', 'DELAY rising edge', 'RUN', WARN_S, 's', 'horn first, then power'),
        ('POWER', 'DELAY falling edge', 'ON', COAST_S, 's', 'the drives brake under control before power goes'),
        (
            'KFAULT',
            'OSSD DOUBLE',
            '5 6 POWER 7',
            0.3,
            's external K delay',
            'outputs of K1 and K2, their mirror contacts on terminal 7. The value KFAULT is its ERROR OUT',
        ),
        ('OFF', 'NOT', 'POWER', '', '', ''),
        ('STILL', 'DELAY rising edge', 'OFF', float(wait), 's', 'nothing can move any more'),
        ('ASK', 'NOT', 'ES', '', '', 'an open button is pressed, or an emergency stop'),
        ('GOOD', 'NOT', 'KFAULT', '', '', 'both main contactors have really opened'),
        ('UNLOCK', 'AND', 'STILL ASK GOOD', '', '', 'the locks may get power'),
        ('Q3', 'OSSD SINGLE', '9 UNLOCK', '', '', 'output of K3, automatic'),
        (
            'Q5',
            'OSSD SINGLE',
            '10 RUN',
            '',
            '',
            'output of K5, automatic. It drops at once, so the computer stops the axes while power is still on',
        ),
    ]
    return B


DEVICES = {
    'A1': 'safety controller ReeR MOSAIC M1S',
    'A2': 'input module DIO8, address 60',
    'K1': 'main contactor LC1D25BD',
    'K2': 'main contactor LC1D25BD',
    'K3': 'relay for the door locks, 4 changeover',
    'K5': 'relay "line may run", 4 changeover',
    'K6': 'relay for smoke and open request, 4 changeover, pulled in while all is well',
    'S': 'emergency stop button, 2 NC',
    'B': 'door switch with lock, receiver for its coded tag and escape release inside',
    'SB': 'reset button outside door, 1 NO, blue',
    'OA': 'open button outside door, 1 NC and 1 NO',
    'OI': 'open button inside door, 1 NC and 1 NO',
    'BF': 'smoke alarm System Sensor 2012J, closed side of its changeover contact',
    'H': 'lamp tower at door: green, red, horn',
}


def colour(use, a, b):
    """IEC 60204-1, 13.2.4: blue for control circuits with direct current. White-blue for its zero."""
    return 'white-blue' if 'X0V' in (a, b) else 'blue'


def draw(W, B):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    def page(pdf, title, n):
        f = plt.figure(figsize=(16.54, 11.69))
        a = f.add_axes([0, 0, 1, 1])
        a.set_xlim(0, 420)
        a.set_ylim(0, 297)
        a.axis('off')
        a.add_patch(Rectangle((5, 5), 410, 287, fill=False, lw=1))
        a.text(10, 283, 'Safety circuit: ' + title, fontsize=13, weight='bold')
        a.text(
            10,
            8,
            f'Sheet {n}. Drawn from wiring.csv. Not released until a licensed electrician and a competent person for safety have signed.',
            fontsize=7,
        )
        return f, a

    uses = {}
    for w in W:  # one row for each circuit
        k = w[5].split(':')[0]
        uses.setdefault(k, []).append(w)
    group = lambda k: (
        'stop chains and doors'
        if k.startswith(('emergency', 'door 1', 'door 2', 'door 3'))
        else (
            'contactors, relays and reset'
            if k.startswith(('both', 'coil', 'reset', 'supply of the c', 'smoke alarms'))
            else 'locks, lamps and smoke alarms'
        )
    )
    with PdfPages(OUT / 'circuit.pdf', metadata={'CreationDate': None, 'Title': 'Safety circuit'}) as pdf:
        no = 0
        for g in ('stop chains and doors', 'contactors, relays and reset', 'locks, lamps and smoke alarms'):
            rows = []
            for k, ww in uses.items():
                if group(k) != g:
                    continue
                line = []
                for w in ww:  # a path of wires is drawn as a line of boxes
                    if line and (
                        line[-1][2:4] == w[:2]
                        or line[-1][2] == w[0]
                        and line[-1][2] not in ('XS', 'X24L', 'X24S', 'X0V')
                    ):
                        line.append(w)
                    else:
                        if line:
                            rows.append((k, line))
                        line = [w]
                rows.append((k, line))
            flat = []
            for k, line in rows:  # nine wires on a row, longer paths go on below
                for s in range(0, len(line), 7):
                    flat.append((k if not s else '... ' + k, line[s : s + 7]))
            for s in range(0, len(flat), 23):
                no += 1
                f, a = page(pdf, g, no)
                for r, (k, line) in enumerate(flat[s : s + 23]):
                    y = 268 - r * 11.2
                    a.text(10, y + 4.6, k, fontsize=6, color='tab:blue')
                    x = 10
                    ends = [line[0][:2]]
                    for w in line:
                        if ends[-1] != w[:2]:
                            ends[-1] = (ends[-1][0], f'{ends[-1][1]} {w[1]}')
                        ends.append(w[2:4])
                    for i, (d, t) in enumerate(ends):
                        t = t.split()
                        a.add_patch(
                            Rectangle(
                                (x, y - 3),
                                22,
                                6.5,
                                fill=False,
                                lw=1.2 if d[0] in 'AKB' else 0.6,
                                ec='tab:red' if d in ('K1', 'K2') else 'black',
                            )
                        )
                        a.text(x + 11, y + 0.2, d, ha='center', va='center', fontsize=7, weight='bold')
                        a.text(x + 1, y - 2.2, t[0], fontsize=5)
                        if len(t) > 1:
                            a.text(x + 21, y - 2.2, t[1], fontsize=5, ha='right')
                        if i < len(line):
                            a.plot([x + 22, x + 50], [y, y], color='black', lw=0.7)
                            a.text(x + 36, y + 0.8, f'w{line[i][6]}', fontsize=5, ha='center')
                            if line[i][4] != 'cabinet':
                                a.text(x + 36, y - 2.6, line[i][4], fontsize=5, ha='center', color='tab:green')
                        x += 50
                pdf.savefig(f)
                plt.close(f)
        no += 1
        f, a = page(pdf, 'logic in the controller', no)
        for r, (n, b, i, v, u, m) in enumerate(B):
            y = 268 - r * 11.5
            a.add_patch(Rectangle((60, y - 4), 62, 8.5, fill=False, lw=1))
            a.text(91, y, f'{b}' + (f'\n{v} {u}' if v != '' else ''), ha='center', va='center', fontsize=6.5)
            a.text(
                57,
                y,
                ' '.join(('terminal ' + q) if q.isdigit() else q for q in i.split()),
                ha='right',
                va='center',
                fontsize=6,
            )
            a.text(125, y, n, va='center', fontsize=8, weight='bold')
            a.text(150, y, m, va='center', fontsize=6.5)
        pdf.savefig(f)
        plt.close(f)


def name(d):
    k = d.rstrip('0123456789')
    return (
        DEVICES.get(d)
        or DEVICES.get(k)
        or {
            'XS': 'strip of the safety circuit',
            'X0V': 'zero of 24 V',
            'X24S': 'feed "Safety circuit"',
            'X24L': 'feed "Door locks and lamps"',
            'X24C': 'feed "Computers and network"',
        }[d]
    )


FIELD = {  # field cables by the first letters of their name. All others: four thin cores
    'WB': ('shielded signal cable 6 x 0.25 mm2', 'screen on earth in the power cabinet'),
    'WY': (
        'shielded signal cable 4 x 0.25 mm2',
        'one core in use. Screen and the other cores on earth in the power cabinet',
    ),
}
THIN = ('control cable 4 x 0.22 mm2', '')


def cables(W):
    """One line for each field cable: which one to take, and how many of its cores are used."""
    R = {}
    for a, i, b, j, c, use, n in W:
        if c != 'cabinet':
            R.setdefault(c, dict(cable=c, at=b if a == 'XS' else a, cores_used=0))['cores_used'] += 1
    for c, r in R.items():
        r['take'], r['note'] = FIELD.get(c[:2], THIN)
    return [R[c] for c in sorted(R)]


def settings(B, wait):
    T = [
        '# Settings of the safety controller',
        '',
        'For the program MOSAIC Safety Designer (free from the maker). Its file can only be made by that program, so this text gives every block, every connection and every value. '
        'Type it in once, compare it line by line with a second person, let the program test it, load it to the memory card, print the project report and write its checksum here: `________`.',
        '',
        '**Not loaded, not tested, not released.** Tests V1 to V5 and V9 of the validation plan have to pass first.',
        '',
        '- Unit: one MOSAIC M1S, node 0, no expansion module. Password for changes: only the person who signs the safety concept.',
        '- Terminals 17 to 24 are inputs 1 to 8. Terminals 13 to 16 are the test outputs 1 to 4. Terminals 5, 6, 9 and 10 are outputs 1 to 4.',
        '- Terminal 7 is the feedback of output pair 1 and 2. Terminals 8, 11 and 12 are free feedback terminals used as single inputs (manual, page 153).',
        '- E-STOP and E-GATE: with simultaneity 500 ms, no manual reset in the block, no test at start-up. A pair whose contacts do not agree stays off until both have been open together.',
        '- Outputs 1 and 2: one double output, reset automatic, external K time monitoring on. Outputs 3 and 4: single, reset automatic, no feedback. Test pulses stay on for all of them.',
        '',
        '| Name | Block | Connected to | Value | What it means |',
        '|---|---|---|---|---|',
    ]
    for n, b, i, v, u, m in B:
        c = ', '.join(('terminal ' + q) if q.isdigit() else q for q in i.split())
        T.append(f'| {n} | {b} | {c} | {v} {u} | {m} |')
    T += [
        '',
        '## What people see',
        '',
        f'1. Start: all doors closed, all red buttons pulled out. Press and let go the blue button at each door through which somebody went, and one blue button after an emergency stop. After switching on the supply press all three. The horn sounds for {WARN_S:g} s, then power comes and the green lamps light.',
        f'2. Going in: press "open" for a moment. The line brakes, power goes after {COAST_S:g} s. {wait} s later press "open" again and pull the door while the button is held. Hang your own padlock into the hasp of the door switch: the tongue cannot enter while one hangs there.',
        '3. Coming out: take your padlock, close the door, press the blue button outside.',
        '4. Smoke: the line stops like with "open". The doors stay closed until somebody opens them. Take the supply terminal of the smoke alarm out for a moment to reset it.',
        '5. Power cut: the battery unit keeps controller and locks alive. With an empty battery the lock is opened with the key release of the lock from outside. A person inside presses the escape release at the back of the lock and pushes the door open. It needs no key and also stops the line. Mount the lock so that its back can be reached from inside, and never cover it.',
        '',
        '## What stays live with the stop pressed',
        '',
        'The 24 V of the electronics, and 230 V at one place outside the cabinet: the controller of the oven on the rail N09, breaker P-C1. It goes on showing the temperature while a stop holds the heater off. '
        'Its terminals on the rail need a cover and the label "live with the stop pressed". The main switch and the breaker take this 230 V away.',
        '',
        '## Cables',
        '',
        'Electrical/Safety/cables.csv says which cable goes where. The solenoid of each lock has a cable of its own (WY1 to WY3) with one core in use. Connect its screen and the other cores to earth in the power cabinet: if the cable is hurt, the fuse blows before the lock can open.',
        '',
        '## To ask the maker before ordering',
        '',
        '- The manual gives 2 mH as the largest inductive load of an output. Its own examples show contactors directly on the outputs. The coil of LC1D25BD (5.4 W) has a built-in suppressor and far more than 2 mH. The coils of K3 and K5 with their diodes are above 2 mH too. Ask ReeR to confirm all three in writing.',
        '- If the answer is no, use the relay unit MOSAIC MR2 for K1 and K2 (two safety relays, category 4, contacts 2 A at 24 V direct current for a coil of 0.23 A, 22.5 mm wide, about US$195): terminal 1 to 24 V, 4 to 0 V, 5 and 6 to outputs 5 and 6 of the controller, 13-14 between 24 V and coil K1, 15-16 between 24 V and coil K2, and its feedback 7 in front of the mirror contacts of K1 and K2. The door locks then need a contact of their own on K1. Draw it, play it through evals/safetylogic.py and test V1 to V5 again. For K3 and K5 take a relay with an electronic input.',
        '- Ask IDEM whether the escape release opens the lock with the supply off, and try it in test V7.',
        '',
    ]
    (OUT / 'settings.md').write_text('\n'.join(T), encoding='utf-8', newline='\n')


def main():
    OUT.mkdir(exist_ok=True)
    W = [(*w, i) for i, w in enumerate(wires(), FIRST)]
    # A terminal has two clamps. Where three or four wires meet, two of them share a twin ferrule, and that takes 0.5 mm2
    meet = collections.Counter(e for w in W for e in ((w[0], w[1]), (w[2], w[3])) if e[0] == 'XS')
    thin = lambda *E: any(meet[e] > 2 for e in E)
    wait = wait_s()
    B = logic(wait)
    with open(OUT / 'wiring.csv', 'w', newline='', encoding='utf-8') as f:
        c = csv.writer(f, lineterminator='\n')
        c.writerow('wire,from_device,from_terminal,to_device,to_terminal,cable,colour,mm2,use'.split(','))
        for a, i, b, j, cable, use, n in W:
            inside = cable == 'cabinet'
            c.writerow(
                [
                    n,
                    a,
                    i,
                    b,
                    j,
                    cable,
                    colour(use, a, b) if inside else 'number on the core',
                    ('0.5' if thin((a, i), (b, j)) else 1) if inside else FIELD.get(cable[:2], THIN)[0].split()[-2],
                    use,
                ]
            )
    with open(OUT / 'contacts.csv', 'w', newline='', encoding='utf-8') as f:
        c = csv.writer(f, lineterminator='\n')
        c.writerow('device,what,terminal_a,terminal_b,closed_at_rest,worked_by'.split(','))
        for d, a, b, r, by in contacts():
            c.writerow([d, name(d), a, b, 'yes' if r else 'no', by])
    with open(OUT / 'logic.csv', 'w', newline='', encoding='utf-8') as f:
        c = csv.writer(f, lineterminator='\n')
        c.writerow('name,block,inputs,value,unit,meaning'.split(','))
        c.writerows(B)
    with open(OUT / 'cables.csv', 'w', newline='', encoding='utf-8') as f:
        c = csv.DictWriter(f, ['cable', 'at', 'cores_used', 'take', 'note'], lineterminator='\n')
        c.writeheader()
        c.writerows(cables(W))
    settings(B, wait)
    draw(W, B)
    print(
        'safety circuit:',
        len(W),
        'wires,',
        len({w[4] for w in W}) - 1,
        'field cables,',
        len(B),
        'blocks, doors locked for',
        wait,
        's',
    )


if __name__ == '__main__':
    main()
