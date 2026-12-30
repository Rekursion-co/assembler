"""The cores of every cable at a machine rail: where each one starts, where it ends, its colour and what it carries. Called by electrical.py, which knows the channels.

A core has two named ends. A: terminal of the device. B: terminal on the machine rail, M4:DI3 is input 3 of the module in place 4. The outputs of the Waveshare module 26244
switch the minus side (open collector), so a load hangs between plus and its output. The common contacts of the relay modules are fed with plus.
"""

import csv, pathlib, re

PLUS, OFF, ZERO = '24L+', '24S+', '0V'  # plus of the electronics, plus that a stop takes away, common zero of both
# colours by DIN 47100, in the order in which they are given out
ORDER = (
    'white brown green yellow grey pink blue red black violet grey-pink red-blue white-green brown-green white-yellow yellow-brown white-grey grey-brown white-pink pink-brown '
    'white-blue brown-blue white-red brown-red white-black brown-black grey-green yellow-grey pink-green yellow-pink green-blue yellow-blue green-red yellow-red green-black yellow-black'
).split()
FIXED = {
    PLUS: 'brown',
    OFF: 'brown',
    '12V': 'brown',
    '5V': 'brown',
    ZERO: 'blue',
    'X:N': 'blue',
    'P-C1:N': 'blue',
    'X:PE': 'green-yellow',
}  # IEC 60947-5-2: brown plus, blue zero, black signal
NAME = dict(
    di='DI', do='DO', rl='RL', rx='RX', ai='AI', ao='AO', br='CH', tc='TC', en='EN', net='NET', bus='BUS', fu='FU'
)


_analog = []


def analog(part):
    """The line of inputs/analog.csv for a bought part: from which plus it lives, how many wires it has and what comes back. None if the table does not know it."""
    if not _analog:
        f = pathlib.Path(__file__).resolve().parents[1] / 'inputs/analog.csv'
        _analog.extend(csv.DictReader(open(f, encoding='utf-8')))
    return next((r for r in _analog if r['part'] in part), None) if part else None


def setting(part):
    """What the input for this part has to be set to: the jumper of its channel on the module, and the range that the control program writes."""
    return '0 to 5 V, jumper off' if analog(part)['input'] == 'voltage' else '4 to 20 mA, jumper on'


def sensor(a, inputs):
    """[(terminal at the device, terminal on the rail, use)] of sensors with an analog signal. a: line of analog.csv."""
    L = []
    for i, t in enumerate(inputs, 1):
        n = f'{i} ' if len(inputs) > 1 else ''
        end = lambda k, own: f'{n}{k}' + (f' ({a[own]})' if a[own] else '')
        L.append((end('+', 'plus'), a['rail'], 'supply 5 V' if a['rail'] == '5V' else 'supply'))
        if a['wires'] == '2':
            L.append((end('out', 'out'), t + '+', f'{a["signal"]}, supply and signal on the same two wires'))
            continue
        L.append((end('-', 'minus'), ZERO, 'supply'))
        if a['wires'] == '3':
            L.append((end('out', 'out'), t + '+', a['signal']))
        else:
            L += [(f'{n}signal {s}', t + s, a['signal']) for s in '+-']
    return L


def of(w, off):
    """[(terminal at the device, terminal on the rail, use)] of one wire of electrical.py. off: classes on the plus that a stop takes away."""
    c = w.get('kind', '')
    plus = OFF if c in off else PLUS
    ch = lambda t: f'M{t[1]}:{NAME[t[3]]}{t[2]}'
    got = {}
    for t in w['chans']:
        got.setdefault(t[3], []).append(ch(t))
    L = []
    if c == 'heater':
        return [
            ('heater +', 'HR:+load', 'heater plus, behind both contactors and the electronic relay'),
            ('heater -', 'HK2:zero', 'heater return'),
            *(
                (f'thermocouple {i + 1} {s}', f'{t}{s}', 'temperature for the controller')
                for i, t in enumerate(got['tc'])
                for s in '+-'
            ),
            *((f'thermocouple 3 {s}', f'HL:{s}', 'temperature for the limit relay') for s in '+-'),
        ]
    if c in ('camera', 'none') or w['n'] == 0:
        return []
    if w['cable'] == 'motor cable':
        return []
    if w['V'] == 230:
        return [('L', got['rl'][0], '230 V'), ('N', 'X:N', '230 V'), ('PE', 'X:PE', 'earth')]
    if 'actuator' in c or w['V'] == 12:
        L = [('+', '12V', 'supply 12 V'), ('-', ZERO, 'supply')]
        return (
            L
            + [('position reference', t.replace('AO', 'AO'), 'wanted position') for t in got['ao']]
            + [('position', t + '+', 'measured position') for t in got['ai']]
        )
    if c == 'bridge':
        t = got['br'][0]
        return [(k, f'{t} {k}', 'load cell') for k in ('E+', 'E-', 'R+', 'R-', 'S+', 'S-')]
    if c == 'ohm':
        t = got['br'][0]
        return [
            ('I+', got['rl'][0], 'test current'),
            ('I-', ZERO, 'test current'),
            *((k, f'{t} {k}', 'voltage across part and reference') for k in ('E+', 'E-', 'S+', 'S-')),
        ]
    if c == 'encoder':
        t = got['en'][0]
        return [
            ('+', '5V', 'supply 5 V'),
            ('-', ZERO, 'supply'),
            *((k, f'{t} {k}', 'pulses') for k in ('A', '/A', 'B', '/B', 'Z', '/Z')),
        ]
    if c.startswith('analog'):
        return sensor(analog(w['bought']), got['ai'])
    if c.startswith('relays'):
        return [(f'point {i}', t, 'test point') for i, t in enumerate(got['rx'], 1)] + [
            (f'meter {i}{s}', t + s, 'meter') for i, t in enumerate(got['ai'], 1) for s in '+-'
        ]
    # everything else: loads on relay contacts and outputs, signals on inputs, and their supply
    di, do, rl = got.get('di', []), got.get('do', []), got.get('rl', [])
    if rl:
        L += [
            (f'+{i or ""}' if len(rl) == 1 else f'+{i + 1}', t, 'load, plus from the relay') for i, t in enumerate(rl)
        ]
        L.append(('-', ZERO, 'load'))
        if di:
            L.append(('switch +', PLUS, 'supply of the switch'))
    elif do and len(do) == 1 and not di and not got.get('net') and w['n'] == 2:  # lamp: between plus and the output
        return [('+', plus, 'load'), ('-', do[0], 'load, zero from the output')]
    else:
        L.append(('+', plus, 'supply'))
        two = c == 'code4' or 'micro' in w['pid'] or 'pressure switch' in w['pid'] or 'end switches' in w['dev']
        if not two:
            L.append(('-', ZERO, 'supply'))
        L += [(f'in {i}' if len(do) > 1 else 'in', t, 'order, zero from the output') for i, t in enumerate(do, 1)]
    L += [(f'out {i}' if len(di) > 1 else 'out', t, 'signal') for i, t in enumerate(di, 1)]
    if c == 'serial':
        L += [(k, f'X:{k}', 'RS485') for k in 'AB']
    return L


def table(w, off):
    """Rows of cores.csv for one wire, spare cores included, so that nothing in a cable is left without a word."""
    L = of(w, off)
    fixed = {FIXED[b] for _, b, _ in L if b in FIXED} | ({'brown'} if w['V'] == 230 else set())
    out, free = [], [k for k in ORDER if k not in fixed]
    seen = set()
    own = [x for x in L if x[0].startswith('thermocouple')]
    L = [x for x in L if x not in own]
    assert len(L) <= max(w['n'], 0) or not w['n'], (w['dev'], w['n'], L)
    for i, (a, b, use) in enumerate(L, 1):
        k = 'brown' if use == '230 V' and a == 'L' else FIXED.get(b)
        if k in seen or not k:
            k = 'black' if w['n'] == 3 and 'black' in free else free[0]
        if k in free:
            free.remove(k)
        seen.add(k)
        out.append(dict(core=i, colour=k, device_terminal=a, rail_terminal=b, use=use))
    for i in range(len(L), w['n'] if w['cable'] != 'motor cable' else 0):
        k = free.pop(0)
        out.append(
            dict(
                core=i + 1, colour=k, device_terminal='cut off', rail_terminal='X:PE', use='spare, at the rail on earth'
            )
        )
    for i, (a, b, use) in enumerate(own, len(out) + 1):  # type K, IEC 60584-3: green is plus, white is minus
        k = 'green' if a.endswith('+') else 'white'
        out.append(
            dict(core=i, colour=k, device_terminal=a, rail_terminal=b, use=f'{use}, own lead of the thermocouple')
        )
    return out


def tint(a, b):
    """Colour of a single wire on the rail, IEC 60204-1: blue for 24 V, white-blue for its zero, black for 48 V and 230 V."""
    if 'PE' in a + b:
        return 'green-yellow'
    if any(k in a + b for k in ('X48', 'P-O1', 'P-C1:L', 'HR:', ':1', ':2', ':3', ':4', ':5', ':6')) and re.search(
        r'X48|P-O1|P-C1:L|load|HK\d:[1-6]$', a + '|' + b
    ):
        return 'black'
    return 'white-blue' if ZERO in (a, b) else 'white' if a.endswith(':A') else 'brown' if a.endswith(':B') else 'blue'


def plus(w, off):
    """The plus on the common contact of the relays that switch this load."""
    if w['V'] == 230:
        return 'P-O1:L'  # own circuit behind both main contactors
    return OFF if w.get('kind') in off or not w.get('kind') else PLUS


def rail(types, wires, off, extra):
    """The wires between the parts on one machine rail: (from, to, use). types: module type in each place."""
    L = [
        ('X1:1', PLUS, 'plus of the electronics from the power cabinet'),
        ('X1:3', OFF, 'plus of the loads from the power cabinet, opened by a stop'),
        ('X1:2', ZERO, 'zero of the electronics'),
        ('X1:4', ZERO, 'zero of the loads, joined here and nowhere else on this rail'),
        ('X:PE', 'mounting rail', 'earth, 2.5 mm2, end clamp with earth foot'),
    ]
    last = 'X'
    for i, t in enumerate(types):
        if t in ('FEED2', 'BUS'):
            continue
        if (
            t == 'TC1 230 V'
        ):  # from both of its terminals an own wire to an own circuit: its zero belongs to another residual device than that of the fan
            use = 'supply of the controller, 230 V, live with the stop pressed'
            L += [('P-C1:L', f'M{i}:L', use), ('P-C1:N', f'M{i}:N', use)]
        else:
            L += [(PLUS, f'M{i}:+', 'supply of the module'), (ZERO, f'M{i}:-', 'supply of the module')]
        if t != 'NET8':
            L += [(f'{last}:{k}', f'M{i}:{k}', 'RS485, twisted pair from module to module') for k in 'AB']
            last = f'M{i}'
        if t == 'DIO8':
            L += [
                (ZERO, f'M{i}:COM', 'common of the inputs, so that 24 V counts as on'),
                (ZERO, f'M{i}:GND', 'zero of the outputs'),
            ]
        if t == 'RL8':
            L.append((ZERO, f'M{i}:COM', 'common of the inputs, so that 24 V counts as on'))
    for w in wires:
        L += [
            (plus(w, off), f'M{t[1]}:COM{t[2]}', f"common contact for {w['dev']}") for t in w['chans'] if t[3] == 'rl'
        ]
        two = w.get('kind', '').startswith('analog') and analog(w['bought'])['wires'] == '4'
        if not two and not w.get('kind', '').startswith('relays'):
            L += [
                (ZERO, f'M{t[1]}:AI{t[2]}-', 'zero of this input: its sensor gives the signal against 0 V')
                for t in w['chans']
                if t[3] == 'ai'
            ]
    for n, _ in extra:
        if n.startswith('24 to '):
            v = n.split()[2]
            L += [
                (OFF if v == '12' else PLUS, f'G{v}:in+', n),
                (ZERO, f'G{v}:in-', n),
                (f'G{v}:out+', f'{v}V', n),
                (f'G{v}:out-', ZERO, n),
            ]
    return L


def heater(tag, chans, volts, feed):
    """The wires on the rail between the parts that switch and guard one heater: (from, to, use)."""
    got = {k: f'M{i}:{NAME[k]}{c}' for _, i, c, k in chans if k != 'tc'}
    tc = next(f'M{i}' for _, i, c, k in chans if k == 'tc')
    poles = [('1', '2'), ('3', '4'), ('5', '6')]
    L = [(feed, 'HK1:1', f'{volts} V plus')]
    for k in ('HK1', 'HK2'):  # the three poles in series break a direct current better than one
        L += [(f'{k}:{a[1]}', f'{k}:{b[0]}', 'poles in series') for a, b in zip(poles, poles[1:])]
        L.append((f'{k}:6', 'HK2:1' if k == 'HK1' else 'HR:-load', f'{volts} V plus'))
    L += [
        ('HK2:zero', f'{feed.split(":")[0]}:0V' if ':' in feed else ZERO, 'heater return, joined on one terminal'),
        (got['rl'], f'{tc}:alarm 1', 'coils: only when the program wants heat'),
        (f'{tc}:alarm 2', 'HK1:A1', 'coil of the first contactor, opened by the controller at its limit'),
        (got['rl'], 'HL:11', 'coils: only when the program wants heat'),
        ('HL:14', 'HK2:A1', 'coil of the second contactor, opened by the limit relay'),
        ('HK1:A2', ZERO, 'coil'),
        ('HK2:A2', ZERO, 'coil'),
        (PLUS, 'HK1:21', 'mirror contacts, closed when both contactors are open'),
        ('HK1:22', 'HK2:21', 'mirror contacts, closed when both contactors are open'),
        ('HK2:22', got['di'], 'mirror contacts, closed when both contactors are open'),
        (PLUS, 'HR:+in', 'electronic relay'),
        ('HR:-in', got['do'], 'electronic relay, on and off every two seconds'),
        (PLUS, 'HL:A1', 'supply of the limit relay'),
        ('HL:A2', ZERO, 'supply of the limit relay'),
    ]
    return [
        (f'{tag} {a}' if a[:2] in ('HK', 'HL', 'HR') else a, f'{tag} {b}' if b[:2] in ('HK', 'HL', 'HR') else b, u)
        for a, b, u in L
    ]
