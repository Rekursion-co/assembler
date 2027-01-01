"""Electrical design: one local I/O rail per machine, all motor drives in central cabinets, every wire, cable sizes and drawings.
Reads source.json, axes.csv, devices.py and the monitoring duties of inputs/watches.csv. Writes Electrical/*.csv and Machines/<name>/wires.csv, terminals.csv, schematic.pdf.

Closed-loop step motors on 48 V, four to one EtherCAT drive, and a few 230 V servos where a step motor is too weak, all driven from two central cabinets; low-cost RS485 modules for all slow signals;
one safety zone for the whole factory (safety.py) instead of safe terminals on 59 rails."""

import csv, json, math, re, sys, collections as C, pathlib, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
from devices import classify, CLASS
import hoods, rails, supply, cores, watches
from homeswitch import FAST, PIN

H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'
OUT = H / 'Electrical'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
# module: channels by kind (first channel, count), length on the rail mm (two modules stand back to back), 24 V A for itself, maker, part number, what it is
T = {
    'DIO8': (
        dict(di=(1, 8), do=(9, 8)),
        90,
        0.06,
        'Waveshare',
        '26244',
        'RS485 module, 8 inputs and 8 switched outputs of 0.5 A',
    ),
    'RL8': (
        dict(rl=(1, 8), di=(9, 8)),
        90,
        0.15,
        'Waveshare',
        'Modbus RTU Relay (D)',
        'RS485 module, 8 relay contacts of 10 A and 8 inputs',
    ),
    'RL16': (dict(rx=(1, 16)), 125, 0.3, 'Waveshare', 'Modbus RTU Relay 16CH', 'RS485 module, 16 relay contacts'),
    'AI8': (dict(ai=(1, 8)), 75, 0.06, 'Waveshare', '25821', 'RS485 module, 8 inputs 4 to 20 mA or 0 to 5 V, 12 bit'),
    'AO8': (dict(ao=(1, 8)), 75, 0.1, 'Waveshare', '26211', 'RS485 module, 8 outputs 0 to 20 mA'),
    'LC3': (
        dict(br=(1, 4)),
        75,
        0.1,
        'any',
        '4-channel load cell transmitter, RS485',
        'RS485 load cell transmitter, 4 channels',
    ),
    'TC1': (
        dict(tc=(1, 2)),
        48,
        0.21,  # 5 W at most on 24 V DC
        'any',
        'temperature controller 48x48, 24 V, RS485',
        'temperature controller with its own limit, two sensors, for 24 V DC',
    ),
    'TC1 230 V': (  # on the rails of supply.MAINS. The lists of the rails call both of them TC1: same terminals, same registers
        dict(tc=(1, 2)),
        48,
        0,
        'any',
        'temperature controller 48x48, RS485',
        'temperature controller with its own limit, two sensors, for 230 V AC',
    ),
    'ENC2': (dict(en=(1, 2)), 75, 0.1, 'any', '2-channel pulse counter, RS485', 'RS485 counter for two TTL read heads'),
    'FEED2': (
        dict(fu=(1, 2)),
        14,
        0,
        'any',
        'feed terminal pair, 24 V lamp',
        'two 24 V feeds: logic, and loads that a stop switches off. Their fuses stand in the power cabinet',
    ),
    'BUS': (dict(bus=(1, 8)), 12, 0, 'any', 'RS485 terminal block', 'joins the RS485 line'),
    'NET8': (dict(net=(1, 8)), 40, 0.2, 'any', 'unmanaged 8 port switch, 24 V', 'Ethernet'),
}
KIND = {
    'di': ('DIO8', 'RL8'),
    'do': ('DIO8',),
    'rl': ('RL8',),
    'rx': ('RL16',),
    'ai': ('AI8',),
    'ao': ('AO8',),
    'br': ('LC3',),
    'tc': ('TC1',),
    'en': ('ENC2',),
    'fu': ('FEED2',),
    'bus': ('BUS',),
    'net': ('NET8',),
}
RHO = 0.0195  # ohm mm2/m, copper at 50 C
AMP = {
    0.25: 2,
    0.34: 3,
    0.5: 5,
    0.75: 9,
    1.0: 12,
    1.5: 16,
    2.5: 23,
    4: 31,
    6: 40,
    10: 55,
    16: 73,
    25: 95,
    35: 119,
    50: 144,
}
HEATER = {
    'N09': [('Oven heater', 750.0, 48)],
    'H-Polymer': [('Heated chuck strips', 147.0, 48), ('heater', 50.0, 24)],
}  # W and V. Oven: 270 J/K at 1 K/s plus 1 W/K of loss (study)
# What the study wanted watched by two sensors of different kind (part held, air drawn off, energy off, right part, not too hot) is decided duty by duty in
# inputs/watches.csv, see watches.py. Only the air switches in the hoses are wired from there: all other duties use a signal that exists.
nm = lambda s: re.sub(r' wall ?\d', '', s)
PLACED = {(r['axis'], r['item']) for r in rd(H / 'data/motor_space.csv')}


def area(I, L, V, drop):
    return next((a for a, i in AMP.items() if i >= 1.25 * I and 2 * L * RHO * I / a <= drop * V), None)


class Rail:
    def __init__(s, n):
        s.n = n
        s.t = []
        s.new = []  # channels given out since the last wire was written down

    def chan(s, kind, label):
        """Next free channel of this kind, adding a module when all are used."""
        for i, t in enumerate(s.t):
            if t['type'] in KIND[kind]:
                a, n = T[t['type']][0][kind]
                k = next((c for c in range(a, a + n) if c not in t['used']), None)
                if k:
                    t['used'][k] = label
                    s.new.append((t['type'], i, k, kind))
                    return t['type'], i, k
        t = dict(type=KIND[kind][0], used={})
        s.t.append(t)
        k = T[t['type']][0][kind][0]
        t['used'][k] = label
        s.new.append((t['type'], len(s.t) - 1, k, kind))
        return t['type'], len(s.t) - 1, k


OFF = ('fan', 'light', 'magnet', 'brake')  # classes that hang on the 24 V feed that every stop takes away
PUMPS = lambda q: math.ceil(max(6, 2 * sum(p.get('family') == 'vacuum cup' for p in q['parts'])) / 6)  # 6 L/min each


def chosen_part(m, d):
    from devices import chosen

    return chosen().get((m, re.sub(r' wall ?\d', '', d.split(' ', 1)[-1] if m == 'N02' else d)), ('', ''))[1]


def design(m, units, q, axes):
    """units: instance names that share this rail (one for every machine, eight for the locks)."""
    R = Rail(m)
    wires = []
    dev = []
    vacs = []
    I = C.Counter()
    drives = set()

    def W(**k):
        wires.append(dict(k, chans=R.new))
        R.new = []

    X = [x for x in axes if x['machine'] == q['name']]
    for x in X:
        for i in re.split(r', | \+ ', x['items']):
            drives.add(i)
    R.chan('fu', 'Logic and sensors')
    R.chan('fu', 'Switched loads')
    R.chan('bus', 'line in and out')
    R.new = []
    for u in units:
        tag = '' if len(units) == 1 else u + ' '
        for r in watches.ducts(q['name']):
            W(
                dev=f"{tag}{r['signal']}",
                pid=r['product'],
                unit=u,
                sig='on this rail, 6 mm hose to the tap in the pipe',
                to=R.chan('di', f"{tag}{r['signal']}"),
                n=2,
                I=0.02,
                V=24,
                cable='signal',
            )
        for x in X:
            if x['type'] in ('passive', 'hand'):
                continue
            its = [i.strip() for i in x['items'].split(', ')] if x['items'] else []
            k2 = int(
                x['motors']
            )  # one cable per real motor: a rack or screw may drive two drawn items together, or two small actuators stand in one item
            if its and k2 and len(its) > k2:
                its = ([i for i in its if (x['axis'], i.split(' + ')[0]) in PLACED] or its)[:k2]
            elif its and len(its) < k2:
                its = (its * k2)[:k2]
            for n, it in enumerate(its):
                p = next(p for p in q['parts'] if nm(p['name']) == it.split(' + ')[0])
                lab = f"{tag}{x['axis']}{'ab'[n] if len(its) > 1 and n < 2 else n + 1 if len(its) > 2 else ''} {it.split(' + ')[0]}"
                if x['motor'].startswith(('A6-', 'CS-')):
                    st = x['motor'][0] == 'C'
                    W(
                        dev=lab,
                        pid=p['id'],
                        unit=u,
                        sig='motor and encoder cable'
                        + (', with brake wires' if x['brake'] != 'none' else '')
                        + (', and two wires of the home switch to input 1 of this motor at the drive' if st else ''),
                        to=('4-axis step drive' if st else 'A6-EC drive', 'central', 0),
                        n=2,
                        I={
                            'A6-100W': 1.6,
                            'A6-400W': 3.0,
                            'CS-42': 2.5,
                            'CS-42S': 2.0,
                            'CS-42P': 1.0,
                            'CS-20H': 0.6,
                            'CS-57': 5.0,
                            'CS-57S': 5.0,
                        }[x['motor']],
                        V=48 if st else 230,
                        cable='motor cable',
                        axis=x['axis'],
                        motor=x['motor'],
                        brake=x['brake'] != 'none',
                        w=float(x['watts']),
                    )
                elif x['motor'].startswith('Actuonix'):
                    o = R.chan('ao', lab + ' setpoint')
                    R.chan('ai', lab + ' position')
                    I['12 V'] += 0.25
                    W(
                        dev=lab,
                        pid=p['id'],
                        unit=u,
                        sig='setpoint, position, 12 V, 0 V',
                        to=o,
                        n=5,
                        I=0.25,
                        V=12,
                        cable='shielded signal',
                    )
                elif x['type'] == 'gear':
                    a = [R.chan('rl', f'{lab} {v}') for v in ('up', 'down', 'brake')]
                    I['switched'] += 1
                    W(
                        dev=lab,
                        pid=p['id'],
                        unit=u,
                        sig='motor and brake from relay contacts',
                        to=a[0],
                        n=5,
                        I=1.0,
                        V=24,
                        cable='power',
                    )
                    b = [R.chan('di', f'{lab} {v}') for v in ('at top', 'at bottom')]
                    W(
                        dev=lab + ' end switches',
                        pid=p['id'],
                        unit=u,
                        sig='top and bottom',
                        to=b[0],
                        n=4,
                        I=0.02,
                        V=24,
                        cable='signal',
                    )
                elif x['type'] == 'oven fan':
                    W(
                        dev=lab,
                        pid=p['id'],
                        unit=u,
                        sig='230 V from the relay, after the main contactor',
                        to=R.chan('rl', lab),
                        n=3,
                        I=0.2,
                        V=230,
                        cable='power',
                    )
                elif x['type'] == 'solenoid':
                    I['switched'] += 0.8
                    W(
                        dev=lab,
                        pid=p['id'],
                        unit=u,
                        sig='relay contact',
                        to=R.chan('rl', lab),
                        n=2,
                        I=0.8,
                        V=24,
                        cable='power',
                    )
                else:
                    I['logic'] += 0.5
                    a = [R.chan('do', f'{lab} {v}') for v in ('start', 'direction')]
                    [R.chan('di', f'{lab} {v}') for v in ('ready', 'in position')]
                    W(
                        dev=lab,
                        pid=p['id'],
                        unit=u,
                        sig='24 V supply from the logic circuit (an emergency stop must not open the grip) and four signals',
                        to=a[0],
                        n=8,
                        I=0.5,
                        V=24,
                        cable='signal',
                    )
        seen = set()
        vac = False  # everything else that is bought and needs a wire
        for p in q['parts']:
            k = nm(p['name'])
            vac |= p.get('family') == 'vacuum cup' or bool(
                re.search('vacuum (manifold|reserve|switch|seal|tip)', k, re.I)
            )
            if p['material'] not in ('bought', 'pcb') or p['payload'] or k in seen or k in drives:
                continue
            seen.add(k)
            c = classify(k, machine=m if not m.startswith('N02') else 'N02')
            dev.append((tag + k, c))
            if c not in ('none', 'motor'):
                wire(R, W, tag + k, p['id'], u, c, I)
        near = {
            x['item']
            for x in rd(H / 'Parts/choice.csv')
            if x['machine'] == q['name'] and x['part_number'].startswith(('IMX708', 'MU051', '82635'))
        }
        nc = sum(c.startswith('camera') and d.split(' ', 1)[-1 if tag else 0] in near for d, c in dev)
        vc = (
            [
                x['item']
                for x in rd(H / 'Parts/choice.csv')
                if x['machine'] == q['name'] and x['item'].startswith('Vision computer')
            ]
            if nc
            else []
        )
        assert bool(vc) == bool(nc), m
        for i in vc:
            dev.append((tag + i, 'computer'))
            wire(
                R,
                W,
                tag + i,
                next(
                    w['pid']
                    for w in wires
                    if w['sig'].startswith('camera') and w['dev'].split(' ', 1)[-1 if tag else 0] in near
                ),
                u,
                'computer',
                I,
            )
        for n_, P_, V_ in HEATER.get(m, ()):
            if n_ not in [d for d, _ in dev]:
                dev.append((n_, 'heater'))
                wire(R, W, n_, '', u, 'heater', I)
            w = next(w for w in wires if w['dev'] == n_)
            w['I'], w['V'] = P_ / V_, V_
            w[
                'sig'
            ] += ' (this channel switches the coils of both contactors. The heater line runs through their contacts and through an electronic relay, which the output "power switch" turns on and off every two seconds. The leads of the thermocouples run to the rail uncut: in copper wire they would measure the wrong temperature)'
            I['switched'] += P_ / V_ if V_ == 24 else 0
        for n_, c in dev:
            if c.startswith('relays'):
                [R.chan('rx', f'{n_} contact {i + 1}') for i in range(int(c[6:]))]
                next(w for w in wires if w['dev'] == n_)['chans'] += R.new
                R.new = []
        pumps = PUMPS(q) if vac else 0
        vacs.append(pumps)
        for i in range(pumps):
            n_ = f'{tag}Vacuum pump' + (f' {i + 1}' if i else '')
            dev.append((n_, 'pump'))
            wire(R, W, n_, '', u, 'pump', I)
        if vac:
            wire(R, W, tag + 'Vacuum valve', '', u, 'valve', I)
            wire(R, W, tag + 'Vacuum level', '', u, 'analog', I)
    sw, lo = I['switched'] + I['12 V'] * 0.5 / 0.9, I['logic'] + sum(T[supply.module(m, t['type'])][2] for t in R.t)
    w24 = 24 * (sw + lo)
    heat = sum(P_ for _, P_, V_ in HEATER.get(m, ()) if V_ == 48)
    assert (heat > 0) == any(c == 'heater' for _, c in dev), m
    extra = (
        ([('24 to 12 V converter 60 W', 53)] if I['12 V'] else [])
        + (
            [('24 to 5 V converter 5 W', 18)]
            if any('5V' in (a, b) for w in wires for a, b, _ in cores.of(w, OFF))
            else []
        )
        + [(r['product'], watches.RAIL) for r in watches.ducts(q['name'])]
        + [('Contactor pair for the heater', 90), ('Electronic relay for the heater', 60)] * len(HEATER.get(m, ()))
    )
    for k in vacs:
        extra += [('Vacuum pump', 90)] * k + (
            [('Vacuum valve', 35), ('Vacuum check valve', 15), ('Vacuum level sensor', 15), ('Vacuum tank', 65)]
            if k
            else []
        )
    L = (
        sum(T[t['type']][1] for t in R.t) + sum(w for _, w in extra) + 40 + 20 * (m in supply.MAINS)
    )  # its terminals for 230 V
    return dict(
        name=m,
        units=units,
        rail=R,
        wires=wires,
        dev=dev,
        w24=w24,
        sw=sw,
        lo=lo,
        heat=heat,
        L=L,
        extra=extra,
    )


def wire(R, W, lab, pid, u, c, I):
    s, di, do, ai, ao, br, tc, en, eth, amps, n, what = CLASS[c]
    bought = 'PSE541-M5' if lab.endswith('Vacuum level') else chosen_part('N02' if R.n[:3] == 'N02' else R.n, lab)
    if c.startswith('analog'):
        a = cores.analog(bought)
        what = f"{a['what']}, {a['signal'].split(', ')[0]}" + (' each' if ai > 1 else '')
    to = None
    strong = c in ('fan', 'magnet', 'heater', 'pump', 'brake', 'unit', 'ohm')  # more than an output of 0.5 A can carry
    if c == 'heater':
        s, di = 0, 1  # the limit relay opens a contactor itself and reports to one input
    if c == 'safe':
        s, di = 0, 1
    for cnt, k in ((do, 'rl' if strong else 'do'), (di, 'di'), (ai, 'ai'), (br, 'br'), (tc, 'tc'), (en, 'en')):
        for i in range(cnt):
            r = R.chan(k, f'{lab}' + (f' {i + 1}' if cnt > 1 else ''))
            to = to or r
    if c == 'heater':  # contactors would wear out in days if they set the heat
        R.chan('do', lab + ' power switch')
    if c == 'serial':
        to = R.chan('bus', lab)
    if eth:
        r = R.chan('net', lab)
        to = to or r
    if to is None:
        to = R.chan('bus', lab)
    I['switched' if c in OFF else 'logic'] += amps
    W(
        kind=c,
        dev=lab,
        bought=bought,
        pid=pid,
        unit=u,
        sig=what,
        to=to,
        n=2 if c == 'heater' else n,  # its thermocouples have their own leads
        I=max(amps, 0.02),
        V=48 if c == 'heater' else 24,
        cable=(
            'shielded signal'
            if c in ('analog', 'bridge', 'encoder')
            else 'Ethernet and signal' if eth else 'power' if strong else 'signal'
        ),
    )


# --- central cabinets: north side, outside the enclosure, on the stands of guard.py. Position of the middle, room for motors (28 drives of 39 mm in two rows)
# To their left the back door of the guard opens, to their right people load the mill cell: src/floor.py checks it
CAB = {'D1': (1420, 3400, 1350, 112), 'D2': (2900, 3400, 1350, 112)}
POWER = (4300, 3400, 1350)
STEPS = (3.0, 5.0, 10.0)  # cable lengths sold, m


def central(D, home):
    """Give every motor a drive, a cabinet, a breaker and a cable that reaches."""
    A = [dict(w, rail=d['name']) for d in D for w in d['wires'] if w['cable'] == 'motor cable']
    free = {k: v[3] for k, v in CAB.items()}
    out = []
    for w in A:
        c = home.get((w['unit'], w['pid']))
        c = c if c is not None else home[w['unit'], 'centre']
        w['d'] = {
            k: float(np.abs(np.array(c) - np.array(v[:3])).sum()) / 1000 * 1.15 + 1.2 + w.get('slack', 0)
            for k, v in CAB.items()
        }
    for w in sorted(A, key=lambda w: -(sorted(w['d'].values())[1] - min(w['d'].values()))):
        k = min((k for k in CAB if free[k]), key=lambda k: w['d'][k])
        free[k] -= 1
        w['cab'] = k
        w['L'] = round(w['d'][k], 2)
    for k in CAB:
        G = sorted((w for w in A if w['cab'] == k), key=lambda w: (w['motor'][0] == 'A', w['rail'], w['dev']))
        q = sum(w['motor'][0] == 'C' for w in G)
        u4 = math.ceil(
            q / 4
        )  # neighbours in the list share a drive, so one broken drive stops as few machines as possible
        load = C.OrderedDict()
        for n, w in enumerate(G[:q]):
            load[n // 4 + 1] = load.get(n // 4 + 1, 0.0) + float(w['w'])
        group = supply.groups(load.items())
        for n, w in enumerate(G):
            st = w['motor'][0] == 'C'
            u = n // 4 + 1 if st else u4 + n - q + 1
            out.append(
                dict(
                    drive=f'{k}-{u:02d}' + (f'.{n % 4 + 1}' if st else ''),
                    machine=w['rail'],
                    axis=w['axis'],
                    motor_label=w['dev'],
                    motor=w['motor'],
                    kit={
                        'CS-42S': '17HS19-2004-ME1K',
                        'CS-42P': '17HS08-1004-ME1K',
                        'CS-20H': 'NEMA 8 hollow shaft',
                        'CS-57S': '23HS30-5004-ME1K',
                        'CS-42': '42CME08-BZ' if w['brake'] else '42CME06',
                        'CS-57': '57 mm 2 Nm' + (' with brake' if w['brake'] else ''),
                        'A6-100W': f"A6-EC100L2{'B' if w['brake'] else 'A'}1-M17",
                        'A6-400W': f"A6-EC400H2{'B' if w['brake'] else 'A'}1-M17",
                    }[w['motor']],
                    brake='yes' if w['brake'] else 'no',
                    breaker=f'{k}-F{group[u]}' if st else f'{k}-S{(u - u4 - 1) // 4 + 1}',
                    reach_m=w['L'],
                    cable_m=next((s for s in STEPS if s >= w['L']), 0),
                    watts=w['w'],
                )
            )
    return out


def draw(d, path):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    m = d['name']
    R = d['rail']

    def page(title):
        f = plt.figure(figsize=(16.54, 11.69))
        a = f.add_axes([0.02, 0.02, 0.96, 0.96])
        a.set_xlim(0, 420)
        a.set_ylim(0, 297)
        a.axis('off')
        a.add_patch(Rectangle((2, 2), 416, 293, fill=False, lw=1))
        a.text(8, 286, f'{m}: {title}', fontsize=14, weight='bold')
        a.text(
            8, 6, 'Issue A. Calculated design, not tested. Not released until signed by a competent person.', fontsize=7
        )
        return f, a

    with PdfPages(path, metadata={'CreationDate': None, 'Title': m + ' schematic'}) as pdf:
        f, a = page('supply and drives')

        def box(x, y, w, h, t, fs=7, c='black'):
            a.add_patch(Rectangle((x, y), w, h, fill=False, lw=0.9, ec=c))
            a.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=fs)

        def ln(*p, c='black', lw=0.9):
            a.plot([q[0] for q in p], [q[1] for q in p], color=c, lw=lw)

        box(
            10,
            250,
            84,
            22,
            f"24 V logic from the power cabinet\n{d['cable'][0]} mm2, {d['reach']:.1f} m, {d['lo']:.1f} A",
        )
        box(
            10,
            215,
            84,
            22,
            f"24 V switched, opened by a stop\n{d['cable'][1]} mm2, {d['reach']:.1f} m, {d['sw']:.1f} A",
            c='tab:red',
        )
        box(
            120,
            215,
            36,
            57,
            f"feed\nterminals\nfuses in the\npower cabinet:\n{supply.fuse(d['lo']):g} A\n{supply.fuse(d['sw']):g} A",
        )
        ln((94, 261), (120, 261))
        ln((94, 226), (120, 226), c='tab:red')
        ln((156, 261), (180, 261))
        ln((156, 226), (180, 226), c='tab:red')
        box(180, 250, 110, 22, 'Modules, sensors, computer, vacuum pumps (stay on)')
        box(180, 215, 110, 22, 'Small actuators, solenoids, magnets, lamps, fans', c='tab:red')
        box(
            310,
            215,
            100,
            57,
            'RS485 line to the next rail\nEthernet to the line switch\n' + ', '.join(n for n, _ in d['extra'][:3])[:60],
            6,
        )
        mot = [w for w in d['wires'] if w['cable'] == 'motor cable']
        a.text(
            10,
            200,
            'Motors. Their drives stand in two central cabinets (D1-03.2 is motor 2 of drive 3 in cabinet D1), fed through two contactors in series that every stop opens. Brakes hold without power.',
            fontsize=8,
        )
        for n, w in enumerate(mot[:40]):
            a.text(
                10 + 136 * (n // 14),
                190 - 12 * (n % 14),
                f"{w['drive']}  {w['kit']}  {w['dev'][:36]}  {w['cable_m']:.0f} m",
                fontsize=6,
            )
        pdf.savefig(f)
        plt.close(f)
        cols = [(i, t) for i, t in enumerate(R.t) if t['used']]
        for s in range(0, len(cols), 12):
            f, a = page(f'modules, sheet {s // 12 + 1}')
            for n, (i, t) in enumerate(cols[s : s + 12]):
                x = 8 + n * 34
                a.add_patch(Rectangle((x, 246), 32, 30, fill=False, lw=1))
                a.text(x + 16, 268, f'M{i}', ha='center', fontsize=9, weight='bold')
                a.text(x + 16, 261, t['type'], ha='center', fontsize=7)
                a.text(x + 16, 254, T[t['type']][4][:30], ha='center', fontsize=4.5)
                for r, (c, l) in enumerate(sorted(t['used'].items())):
                    y = 240 - r * 14
                    a.add_patch(Rectangle((x, y - 10), 32, 12, fill=False, lw=0.4))
                    a.text(x + 1, y - 2.2, str(c), fontsize=6, weight='bold')
                    a.text(x + 5, y - 2.2, l[:29], fontsize=4.6)
                    a.text(x + 5, y - 7, l[29:58], fontsize=4.6)
            pdf.savefig(f)
            plt.close(f)
        core = d['core']
        for s in range(0, len(core), 132):
            f, a = page(f'every core with both ends, sheet {s // 132 + 1}')
            for x in (0, 1, 2):
                part = core[s + 44 * x : s + 44 * (x + 1)]
                for dx, show in (
                    (8, lambda c: f"{c['wire']}.{c['core']}"),
                    (21, lambda c: f"{c['device'][:30]} {c['device_terminal']}"),
                    (76, lambda c: f"— {c['colour']} —"),
                    (96, lambda c: c['rail_terminal']),
                ):
                    a.text(136 * x + dx, 279, '\n'.join(map(show, part)), fontsize=5, va='top', linespacing=2.6)
            pdf.savefig(f)
            plt.close(f)


def setting(I):
    return max(1, math.ceil(1.25 * I))


def finish(a):
    d, place, home = a
    m = d['name']
    D = H / 'Machines' / ('N02' if m.startswith('N02') else m)
    rows = []
    mid = (np.array(place[0]) + np.array(place[1])) / 2 if place else None
    for n, w in enumerate(d['wires'], 1):
        if w['cable'] == 'motor cable':
            rows.append(
                dict(
                    wire=f'W{n:03d}',
                    device=w['dev'],
                    part=w['pid'],
                    signal=w['sig'],
                    terminal=w['kit'],
                    slot='central',
                    channel=w['drive'],
                    cable='motor cable',
                    cores=2,
                    area_mm2='',
                    length_m=w['cable_m'],
                    volts=w['V'],
                    amps=w['I'],
                    drop_pct='',
                )
            )
            continue
        c = home.get((w['unit'], w['pid']))
        c = c if c is not None else home[w['unit'], 'centre']
        L = round(float(np.abs(np.array(c) - mid).sum()) / 1000 * 1.15 + 0.5 + w.get('slack', 0), 2) if place else 3.0
        A = area(w['I'], L, w['V'], 0.05)
        A = max(A or 99, 0.25 if 'signal' in w['cable'] else 0.75)
        rows.append(
            dict(
                wire=f'W{n:03d}',
                device=w['dev'],
                part=w['pid'],
                signal=w['sig'],
                terminal=w['to'][0],
                slot=w['to'][1],
                channel=w['to'][2],
                cable=w['cable'],
                cores=w['n'],
                area_mm2=A,
                length_m=L,
                volts=w['V'],
                amps=w['I'],
                drop_pct=round(100 * 2 * L * RHO * w['I'] / A / w['V'], 2),
            )
        )
    D.mkdir(exist_ok=True, parents=True)
    core = []
    for r, w in zip(rows, d['wires']):
        core += [dict(wire=r['wire'], device=r['device'], **c) for c in cores.table(w, OFF)]
        if w.get('kind') == 'heater':
            feed = 'X48:+' if w['V'] == 48 else cores.OFF
            core += [
                dict(
                    wire=r['wire'],
                    device='on the rail',
                    core=k,
                    colour=cores.tint(a, b),
                    device_terminal=a,
                    rail_terminal=b,
                    use=u,
                )
                for k, (a, b, u) in enumerate(cores.heater(w['dev'], w['chans'], w['V'], feed), 1)
            ]
    core += [
        dict(
            wire='rail',
            device='on the rail',
            core=k,
            colour=cores.tint(a, b),
            device_terminal=a,
            rail_terminal=b,
            use=u,
        )
        for k, (a, b, u) in enumerate(
            cores.rail([supply.module(m, t['type']) for t in d['rail'].t], d['wires'], OFF, d['extra']), 1
        )
    ]
    s = '' if not m.startswith('N02') else '_' + m[-1]
    sets = {}  # what each analog input is set to
    for w in d['wires']:
        for t in w['chans']:
            if t[3] == 'ai':
                k = w.get('kind', '')
                sets[t[1], t[2]] = (
                    '0 to 5 V, jumper off' if k.startswith('relays') else cores.setting(w['bought'] if k else 'L12-')
                )
    for name, rr in (
        ('wires', rows),
        ('cores', core),
        (
            'terminals',
            [
                dict(
                    slot=i,
                    terminal=t['type'],
                    channel=c,
                    use=l,
                    setting=sets.get((i, c), '') if t['type'] == 'AI8' else '',
                )
                for i, t in enumerate(d['rail'].t)
                for c, l in sorted(t['used'].items())
            ],
        ),
    ):
        with open(D / f'{name}{s}.csv', 'w', newline='', encoding='utf-8') as f:
            w_ = csv.DictWriter(f, rr[0], lineterminator='\n')
            w_.writeheader()
            w_.writerows(rr)
    d['core'] = core
    draw(d, D / f'schematic{s}.pdf')
    return m, rows


def main():
    import time

    t0 = time.time()
    g = json.loads((H / 'data/source.json').read_text())
    axes = rd(H / 'data/axes.csv')
    OUT.mkdir(exist_ok=True)
    W = rails.world()
    D = []
    locks = sorted(
        (n for n in W if n.startswith('N02')),
        key=lambda n: tuple(np.round(W[n][0][:, 0].min(0) / [900, 900, 5000]).tolist()) + tuple(W[n][0][:, 0].min(0)),
    )
    for m, q in g.items():
        q['name'] = m
        if m == 'N02':
            D += [design(f'N02-{"ABCDEFGH"[i // 8]}', locks[i : i + 8], q, axes) for i in range(0, len(locks), 8)]
        else:
            D.append(design(m, [m], q, axes))
    V = dict(W, motors=(np.array([v[3:] for v in rails.motor_boxes()]), {}))  # rails go around the motors
    q_ = json.loads((H / 'data/lanes.json').read_text())
    V['people'] = (
        np.array([q_['aisle'], *q_['way'].values()]),
        {},
    )  # and leave the aisle and the way out of every work piece free
    V['hoses'] = hoods.corridors(), {}  # and the suction hoses behind the machines
    P = rails.place({d['name']: (d['units'], d['L']) for d in D}, V, rails.frame())
    home = {}
    for n, (B, h) in W.items():
        home[n, 'centre'] = np.mean(list(h.values()), 0)
        home.update({(n, i): c for i, c in h.items()})
    for d in D:  # cable carried by a moving group needs its travel as slack
        q = g['N02' if d['name'].startswith('N02') else d['name']]
        gr = {p['id']: p['group'] for p in q['parts']}
        tr = {
            k: float(
                np.ptp(np.array([(o.get(k) or [0, 0, 0])[:3] for o in q['poses']] or [[0, 0, 0]], float), axis=0).sum()
            )
            / 1000
            for k in set(gr.values())
        }
        for w in d['wires']:
            w['slack'] = round(0.6 * tr.get(gr.get(w['pid']), 0), 2)
    Z = central(D, home)
    by = {(z['machine'], z['motor_label']): z for z in Z}
    assert len(by) == len(Z)
    for d in D:
        p = P[d['name']]
        mid = (np.array(p[0]) + np.array(p[1])) / 2
        d['reach'] = float(np.abs(mid - np.array(POWER)).sum()) / 1000 * 1.1 + 1.5
        d['cable'] = [max(area(i, d['reach'], 24, 0.04) or 99, 0.75) for i in (d['lo'], d['sw'])]
        for w in d['wires']:
            if w['cable'] == 'motor cable':
                z = by[d['name'], w['dev']]
                w.update(drive=z['drive'], kit=z['kit'], cable_m=z['cable_m'])
    with cf.ProcessPoolExecutor(8) as ex:
        res = dict(
            ex.map(finish, [(d, P[d['name']], {k: v for k, v in home.items() if k[0] in d['units']}) for d in D])
        )
    cab = []
    buy = C.Counter()
    E_ = {x['use']: x for x in rd(H / 'Parts/found.csv') if x['type'] == 'E'}
    for d in D:
        p = P[d['name']]
        [buy.update({supply.module(d['name'], t['type']): 1}) for t in d['rail'].t]
        own = [n for n, _ in d['extra'] if 'pressure switch' not in n]  # those are counted below
        [buy.update({n: 2 if ' pair ' in n else 1}) for n in own]
        cab.append(
            dict(
                rail=d['name'],
                serves=' '.join(d['units']),
                length_mm=round(d['L']),
                x=round(p[0][0]) if p else '',
                y=round(p[0][1]) if p else '',
                z=round(p[0][2]) if p else '',
                box='x'.join(str(round(v)) for v in p[1] - p[0]) if p else 'NO ROOM',
                distance_mm=round(p[2]) if p else '',
                modules=len(d['rail'].t),
                servo_axes=sum(w['cable'] == 'motor cable' for w in d['wires']),
                wires=len(d['wires']),
                cores=sum(w['n'] for w in d['wires']),
                logic_A=round(d['lo'], 2),
                switched_A=round(d['sw'], 2),
                W_24V=round(d['w24']),
                heater_W=round(d['heat']),
                supply_m=round(d['reach'], 1),
                logic_mm2=d['cable'][0],
                switched_mm2=d['cable'][1],
            )
        )
    save = lambda n, r: (lambda f: (f.writeheader(), f.writerows(r)))(
        csv.DictWriter(open(OUT / n, 'w', newline='', encoding='utf-8'), r[0], lineterminator='\n')
    )
    save('rails.csv', cab)
    save('drives.csv', Z)
    w24 = sum(c['W_24V'] for c in cab)
    brk = sum(z['brake'] == 'yes' for z in Z)
    w24 += brk * 6
    heat = sum(c['heater_W'] for c in cab)
    Y = [
        dict(
            item=k,
            quantity=v,
            maker=T[k][3] if k in T else E_[k]['maker'],
            part_number=T[k][4] if k in T else E_[k]['part_number'],
            what=T[k][5] if k in T else E_[k]['description'],
            where='machine rails',
        )
        for k, v in sorted(buy.items())
    ]
    ncam = sum(x['part_number'] == 'IMX335-USB' for x in rd(H / 'Parts/choice.csv'))
    U = {z['drive'].split('.')[0] for z in Z if '.' in z['drive']}
    ST = [z for z in Z if '.' in z['drive']]
    KIT = {
        '42CME06': ('Leadshine', 'step motor 42 mm, 0.6 Nm, 1000-line encoder'),
        '42CME08-BZ': ('Leadshine', 'step motor 42 mm, 0.8 Nm, 1000-line encoder, 24 V brake'),
        '57 mm 2 Nm': ('StepperOnline', 'step motor 57 mm, 2 Nm, 1000-line encoder, 8 mm shaft'),
        '57 mm 2 Nm with brake': (
            'StepperOnline',
            'step motor 57 mm, 2 Nm, 1000-line encoder, 2.0 Nm brake, 8 mm shaft',
        ),
    }
    Y += [
        dict(
            item=k,
            quantity=v,
            maker=KIT.get(k, ('StepperOnline',))[0],
            part_number=k,
            what=KIT[k][1] if k in KIT else 'servo motor, EtherCAT drive and 3 m cables',
            where='machines' if k in KIT else 'machines and central cabinets',
        )
        for k, v in sorted(C.Counter(z['kit'] for z in Z).items())
    ]
    Y += [
        dict(
            item=f"{int(s)} m {'step motor' if k else 'servo'} cable{' with brake wires' if b == 'yes' else ''}",
            quantity=v,
            maker='Leadshine' if k and s < 10 else 'made here' if k else 'StepperOnline',
            part_number=f"{'CS' if k else 'A6'}-{int(s)}M{'B' if b == 'yes' else ''}",
            what='motor and encoder cable',
            where='central cabinets to machines',
        )
        for (s, b, k), v in sorted(
            C.Counter(
                (z['cable_m'], z['brake'], '.' in z['drive']) for z in Z if z['cable_m'] > 3 or '.' in z['drive']
            ).items()
        )
    ]
    Y += [
        dict(zip(('item', 'quantity', 'maker', 'part_number', 'what', 'where'), r))
        for r in (
            (
                '4-axis EtherCAT step drive',
                len(U),
                'Lichuan',
                'CL57E-4A',
                '24 to 50 V, 5.6 A, closed loop, 3 inputs and 2 outputs for each motor',
                'cabinets D1 and D2',
            ),
            (
                'Home sensor without contact',
                sum(z['axis'] in FAST for z in ST),
                'Autonics',
                'PR08-2DP',
                'inductive, M8, PNP, normally open, 10 to 30 V, 2 mm, 1 kHz. For the axes in Electrical/home_sensors.csv, which turn too fast for a lever switch',
                'machines',
            ),
            (
                'Home switch',
                sum(z['axis'] not in FAST and z['axis'] not in PIN for z in ST),
                'Omron type',
                'SS-01GL micro switch',
                'one on every step motor axis, wired to the input of its own drive',
                'machines',
            ),
            (
                'Home switch with a pin',
                sum(z['axis'] in PIN for z in ST),
                'Omron type',
                'SS-01 micro switch',
                'where an axis has less than 1 mm to its switch: one with a lever goes off up to 0.8 mm later than it comes on, this one 0.12 mm',
                'machines',
            ),
            (
                'Wall cabinet',
                3,
                'RS PRO',
                '775-5381',
                '1200 x 800 x 300 mm',
                'two for drives, one for power and safety',
            ),
            (
                'Cabinet fan with filter',
                supply.OWN_FANS,
                'any',
                'filter fan 120 mm, 24 V',
                'two each, three for power',
                'all cabinets',
            ),
            ('Exhaust filter with grille', supply.OWN_FANS, 'any', 'exhaust filter 120 mm', 'one above each fan in the same door', 'all cabinets'),  # fmt: skip
            (
                'Brake relay board, 16 relays',
                math.ceil(brk / 16),
                'any',
                '16 channel relay board, 24 V',
                'each brake output of a drive works one relay',
                'cabinets D1 and D2',
            ),
            (
                'RS485 port, 8 lines',
                1,
                'any',
                'USB to 8 x RS485, isolated',
                'about eight rails on each line',
                'power cabinet',
            ),
            ('Line switch 16 ports', 1, 'any', '16 port gigabit switch', 'computers and instruments', 'power cabinet'),
            (
                'USB hub, 7 ports, own supply',
                math.ceil(ncam / 6),
                'any',
                'USB hub 7 ports, 12 V',
                'six cameras each',
                'on the frame, in the middle of six cameras',
            ),
            (
                'USB cable 5 m, active',
                math.ceil(ncam / 6),
                'any',
                'USB active extension 5 m',
                'hub to the vision computer',
                'cable trays',
            ),
            ('USB cable 3 m', ncam, 'any', 'USB cable 3 m, thin', 'camera to hub', 'machines'),
            (
                'Line controller, fanless PC with two network ports',
                3,
                'any',
                'fanless N100, 2 x i226-V',
                'one runs the line, one all USB cameras, one is the spare for both',
                'power cabinet',
            ),
            (
                'Network port at USB',
                2,
                'TP-Link',
                'UE306',
                'both ports of the line controller belong to the drives, so the network of the house hangs on this one. One is the spare',
                'power cabinet',
            ),
            (
                '24 to 12 V converter for the computers',
                1,
                'Mean Well',
                'DDR-60G-12',
                'the line controller, the computer of the cameras and the network switch take 12 V',
                'power cabinet',
            ),
            (
                'Uninterruptible supply 24 V 10 A',
                1,
                'any',
                'DC UPS module with battery',
                'controller keeps its records in a power cut',
                'power cabinet',
            ),
        )
    ]
    circuits, feeds, heaters = supply.plan(Z, cab, area, math.ceil(ncam / 6))
    save('circuits.csv', circuits)
    save('feeds.csv', feeds)
    save('heaters.csv', heaters)
    air = C.Counter(r['product'] for r in watches.rows() if r['decision'] == 'duct')
    Y += [
        dict(
            item='Monitoring sensor',
            quantity=n,
            maker='any',
            part_number=k,
            what='on the rail of the machine, hose to the pipe behind its gate',
            where='machines',
        )
        for k, n in sorted(air.items())
    ]
    Y.append(
        dict(
            item='Hose for a monitoring sensor',
            quantity=sum(air.values()),
            maker='any',
            part_number='hose 6 x 4 mm, 1 m, with hose end M5',
            what='from the switch on the rail to the tap in the pipe',
            where='machines',
        )
    )
    back = {
        r['axis'] for r in rd(OUT / 'stopping.csv') if float(r['braking_resistor_W']) > 0
    }  # from the last run of safety.py
    Y += supply.buying(circuits, feeds, heaters, [w for r in res.values() for w in r], cab, Z, back)
    save('terminals_to_buy.csv', Y)
    print(
        'rails',
        len(D),
        'without room',
        [c['rail'] for c in cab if c['box'] == 'NO ROOM'],
        'wires',
        sum(c['wires'] for c in cab),
        'longest rail',
        max((c['length_mm'], c['rail']) for c in cab),
        'furthest',
        max((c['distance_mm'] or 0, c['rail']) for c in cab),
    )
    print(
        'drives',
        len(Z),
        C.Counter(z['drive'][:2] for z in Z),
        'circuits',
        len(circuits),
        'cables',
        C.Counter(z['cable_m'] for z in Z),
        'too long',
        [z['motor_label'] for z in Z if not z['cable_m']],
        '| 24 V',
        round(w24),
        'W',
        len(feeds),
        'feeds | thin supply cable',
        [c['rail'] for c in cab if 99 in (c['logic_mm2'], c['switched_mm2'])],
    )
    print(
        'worst drop',
        max((float(w['drop_pct'] or 0), m, w['device']) for m, r in res.items() for w in r),
        round(time.time() - t0, 1),
        's',
    )
    print(dict(buy))
    bad = any(c['box'] == 'NO ROOM' for c in cab) or any(not z['cable_m'] for z in Z)
    sys.exit(bad)


if __name__ == '__main__':
    main()
