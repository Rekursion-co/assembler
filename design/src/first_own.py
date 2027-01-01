"""Wires of our own boards in the first line. The study wired the bought step drive CL57E-4A at every place and bought modules on every rail. Called by first_wire.py.

Our step drive D4 has other plugs: electronics/D4/README.md. It takes the 24 V that a stop cuts for its brakes and home switches, needs no relay for a brake, and needs 24 V that stays on.
Without that its network goes dark in every stop, and with one cable from drive to drive all drives behind it too. So both drive cabinets get one more feed from the power cabinet and two small combs.
The contacts of these plugs take wires of 0.2 to 0.5 mm2, so 48 V comes on two contacts with a wire each. The board joins the zero of 48 V and the zero of 24 V.
"""

import collections as C
import math
import re

from first_places import Places, f, owner, rd, table

OWN = 'our own drive D4'
AMPS = 0.15  # A from the 24 V that stays on, for each board. As in cellcircuit.py, assumed
SWITCH = 0.01  # A of a home switch or sensor, assumed
WIRE = 0.5  # mm2, the thickest that the contact Molex 43030-0001 takes
TWO = f'2 x {WIRE}'
LENGTH = 5.0  # m from cabinet to cabinet, as the relay boards in supply.py
KIND = dict(kind='D4', width='39', height='160', depth='135')  # electronics/D4/cabinet.csv and cellcabinet.py
PITCH, GAP, EDGE = 5.2, 6.5, 710.0  # mm: one terminal, room before a new strip, end of the plate
TX, RX = (
    'NET {} 5 1 6 2',
    'NET {} 3 7 4 8',
)  # the pairs + and - that send first, then those that receive. A bought drive: pins 1 2 3 6 of its socket


def units(P, kind):
    """{cabinet: [our own drives in their order at the combs]}. Those of the line without options first, so an option moves none of them."""
    import first_wire

    base = [u for u, k in sorted(first_wire.makes(Places()).items()) if k == 'D4'] if P.extra else []
    new = sorted(u for u, k in kind.items() if k == 'D4' and u not in base)
    out = C.defaultdict(list)
    for u in [*base, *new]:
        out[u[:2]].append(u)
    return out


def ways(n):
    """Free ways behind the last fuse of a supply that stays on in a stop: [(block, number)], supply. The one with the smallest load in the line without options, so an option changes nothing here."""
    load, last, base = C.Counter(), {}, Places()
    for r in table('Electrical/feeds.csv'):
        if not r['goes_to'].startswith('rail ') or base.rail(r['goes_to'][5:]):
            load[r['starts_at']] += f(r['load_A'])
    for r in table('Electrical/Cabinets/terminals.csv'):
        k = r['in_from'], r['block']
        last[k] = max(last.get(k, 0), int(r['number']))
    s = min((k[0] for k, m in last.items() if k[0].startswith('P-L') and m + n <= 12), key=lambda k: load[k])
    b, m = next((b, m) for (x, b), m in last.items() if x == s and m + n <= 12)
    return [(b, m + i + 1) for i in range(n)], s


def fuse(amps):
    return next(x for x in (1.0, 2.0, 3.0, 4.0, 5.0, 7.5) if x >= 1.25 * amps)


def feeds(P, T, F):
    """Adds the feed that stays on, and puts the brakes of our own drives on the feed of the second relay board of their cabinet. The first one is the fullest in the study."""
    own, D = T['own'], T['drives']
    mine = {u for L in own.values() for u in L}
    (places, s), T['own_ways'], T['comb'] = ways(2), {}, {}
    for c, way in zip(('D1', 'D2'), places):
        here = [u for u in own[c] if T['make'].get(u) == 'D4']
        if not here:
            continue
        name = f'{c} own drives'
        amps = round(AMPS * len(here), 2)
        F.append(dict(feed=name, starts_at=s, goes_to=f'own drives in {c}', carries=f'electronics of {len(here)} step drives D4', volts='24', load_A=amps, protection_A=fuse(amps), protection='blade fuse', cable_mm2='0.75', length_m=LENGTH, drop_pct=round(100 * 2 * LENGTH * 0.0195 * amps / 0.75 / 24, 2)))  # fmt: skip
        T['own_ways'][name] = way
        L = [r for r in F if re.fullmatch(rf'relay board \d+ in {c}', r['goes_to'])]
        r = next((r for r in L if r['goes_to'].startswith('relay board 2 ')), L[0])
        n = sum(d['brake'] == 'yes' for d in D if d['drive'].partition('.')[0] in mine and d['drive'].startswith(c))
        homes = sum(d['drive'].partition('.')[0] in mine and d['drive'].startswith(c) for d in D)
        import supply

        a = f(r['load_A']) + n * supply.BRAKE_A + homes * SWITCH
        r |= dict(carries=f"{r['carries']}, and {n} brakes and {homes} home switches of our own drives", load_A=round(a, 2), drop_pct=round(100 * 2 * f(r['length_m']) * 0.0195 * a / f(r['cable_mm2']) / 24, 2))  # fmt: skip
        T['comb'][c] = r['goes_to'].split()[2]
    return F


def terminals(T):
    """Rows of the new fuses for terminals.csv."""
    by = {r['feed']: r for r in T['feeds']}
    return [dict(block=b, number=n, feed=k, fuse_A=by[k]['protection_A'], in_from=by[k]['starts_at'], out_to=by[k]['goes_to'], cable_mm2=by[k]['cable_mm2']) for k, (b, n) in T['own_ways'].items()]  # fmt: skip


def at(i):
    """Place i of a comb, 0 for the feed: two for each terminal."""
    return f'{i // 2 + 1}.{i % 2 + 1}'


def wires(P, T, W):
    """The wires of the study at the places of our own drives, with the plugs of D4. A wire keeps its number. New ones count from 5000: ten for each drive by its place on the full line."""
    own = {u for u, k in T['make'].items() if k == 'D4'}
    row = {u: i for L in T['own'].values() for i, u in enumerate(L, 1)}
    all_ = sorted({r['drive'].partition('.')[0] for r in table('Electrical/drives.csv')})
    brake = {r['drive'] for r in T['drives'] if r['brake'] == 'yes'}
    label = {'motor ' + r['motor_label']: r['drive'] for r in T['drives'] if r['drive'].partition('.')[0] in own}
    out, free = [], C.defaultdict(list)
    new = lambda no, c, a, i, b, j, q, col, use: out.append(dict(wire=str(no), cabinet=c, from_device=a, from_terminal=i, to_device=b, to_terminal=j, mm2=str(q), colour=col, use=use, changed=OWN))  # fmt: skip
    for w in W:
        a, b, use = w['from_device'], w['to_device'], w['use']
        if use == 'EtherCAT from drive to drive':
            if a in own or b in own:
                sends = TX.format('out') if a in own else f"{w['from_terminal']} 1 2 3 6"
                w |= dict(from_terminal=sends, to_terminal=RX.format('in') if b in own else f"{w['to_terminal']} 3 6 1 2", changed=w['changed'] or OWN)  # fmt: skip
            out.append(w)
            continue
        if use == 'in the motor cable' and (a in label or b in label) or use == 'the drive opens its brake itself' and a in own:  # fmt: skip
            continue  # the board has the output for the brake on the plug of the motor
        if m := re.fullmatch(r'cable 4 x [\d.]+ mm2, ((D\d-\d+)\.(\d))', use):
            if m[2] in own:
                if a == 'XH':
                    w |= dict(from_device=m[2], from_terminal=f'ENC {m[3]}: 4', changed=OWN)
                elif b == m[2]:
                    w |= dict(to_terminal=f'ENC {m[3]}: 8', changed=OWN)
            out.append(w)
            continue
        u = a if a in own else b if b in own else None
        if not u:
            out.append(w)
            continue
        w['changed'] = OWN if not w['changed'] else f"{OWN}, {w['changed']}"
        t = w['from_terminal'] if a == u else w['to_terminal']
        if t == 'VDC':
            w |= dict(to_terminal='SUPPLY 3 and 4', mm2=TWO)
        elif t == 'GND':
            w |= dict(from_terminal='SUPPLY 6 and 7', mm2=TWO)
        elif t == '13 DICOM':
            free[u[:2]].append(w['to_terminal'])  # its terminal on the zero is free now
            w |= dict(from_device='XB', from_terminal=at(row[u]), to_device=u, to_terminal='SUPPLY 2', mm2=str(WIRE), colour='blue', use='brakes and home switches of the drive, off in a stop')  # fmt: skip
        elif t == '11 DOCOM':
            w |= dict(from_terminal='SUPPLY 8', mm2=str(WIRE), use='zero of 24 V')
        elif t == 'housing':
            w |= dict(from_terminal='angle', use='earth of the angle that carries the board')
        elif m := re.fullmatch(r'motor plug (\d)', t):
            stop = f'{u}.{m[1]}' in brake
            w |= dict(from_terminal=f'MOTOR {m[1]}: 4 3 2 1' + ' 8 7' * stop, to_terminal=w['to_terminal'] + ' brake + brake -' * stop)  # fmt: skip
        elif m := re.fullmatch(r'encoder plug (\d)', t):
            w |= dict(from_terminal=f'ENC {m[1]}: 1 5 2 6 3 7', to_terminal='encoder plug: 5 V, 0 V, A+ A- B+ B-')
        else:
            raise ValueError(f'no rule for the wire {w["wire"]} at {u} {t}')
        out.append(w)
    xr = C.Counter()
    for r in rd('Electrical/Cabinets/connections.csv'):
        for d, t in (('from_device', 'from_terminal'), ('to_device', 'to_terminal')):
            if r[d] == 'X24R':
                xr[r['cabinet']] = max(xr[r['cabinet']], int(r[t]))
    for i, (k, (block, way)) in enumerate(T['own_ways'].items()):
        c, no = k[:2], 5900 + 10 * (k[:2] == 'D2')
        x, use = xr[c] + 1, f'cable 2 x 0.75 mm2, {k}'
        new(no + 1, 'power', block, str(way), f'{c} X24R', str(x), 0.75, 'blue', use)
        new(no + 2, 'power', f'{c} X24R', str(x + 1), block, f'zero {way}', 0.75, 'white-blue', use)
        new(no + 3, c, 'X24R', str(x), 'XK', at(0), 1, 'blue', 'electronics of our own drives, stays on in a stop')
        new(no + 4, c, 'X24R', str(x + 1), 'XZ', free[c][0], 1, 'white-blue', 'zero of the electronics of our own drives')  # fmt: skip
        new(no + 5, c, f"KB{T['comb'][c]}", '24V', 'XB', at(0), 1, 'blue', 'brakes and home switches of our own drives, off in a stop')  # fmt: skip
    for u in sorted(own):
        new(5000 + 10 * (all_.index(u) + 1), u[:2], 'XK', at(row[u]), u, 'SUPPLY 5', WIRE, 'blue', 'electronics of the drive, stays on in a stop')  # fmt: skip
    boards = {r['rail']: r['variant'] for r in table('../electronics/R1/boards.csv')}
    first = {}
    for r in table('Control/address.csv'):
        if P.rail(r['rail']) and not P.waits(owner(r['rail'])):
            first.setdefault('line ' + r['line'], r['rail'])
    for w in out:  # the RS485 lines end at the plug of the board and no longer at a bought terminal
        if w['to_device'] in first and first[w['to_device']] in boards and w['to_terminal'] in ('X:A', 'X:B'):
            w |= dict(to_terminal=f"J2: {1 + (w['to_terminal'] == 'X:B')}", changed=f"our own board R1 on the rail {first[w['to_device']]}")  # fmt: skip
    return out


def places(T, L):
    """Our boards stand where the bought drive stood. The new strips stand at the end of the last terminals of their row."""
    end = lambda R: max(f(r['x']) + f(r['width']) for r in R)
    for r in L:
        if T['make'].get(r['device']) == 'D4':
            r |= KIND | dict(
                y=f"{f(r['y']) + (f(r['height']) - f(KIND['height'])) / 2:g}"
            )  # it is higher than the drive in whose place it stands: 4 mm stay to each duct
    for c in ('D1', 'D2'):
        if f'{c} own drives' not in T['own_ways']:
            continue
        n = math.ceil((len(T['own'][c]) + 1) / 2)
        xr = max(int(r['device'][5:]) for r in L if r['cabinet'] == c and r['device'].startswith('X24R:'))
        for beside, names in (('X24R:', [f'X24R:{xr + 1}', f'X24R:{xr + 2}']), ('XH:', [f'{s}:{i + 1}' for s in ('XB', 'XK') for i in range(n)])):  # fmt: skip
            like = next(r for r in L if r['cabinet'] == c and r['device'].startswith(beside))
            x = end([r for r in L if r['cabinet'] == c and r['y'] == like['y']]) + GAP
            for i, d in enumerate(names):
                L.append(like | dict(device=d, x=str(round(x + i * PITCH, 1)), state='in place'))
    return L


def on_rail(rail):
    """What our own boards on a rail are called in the order, such as 3 x R1-N."""
    v = [r['variant'] for r in table('../electronics/R1/boards.csv') if r['rail'] == rail]
    return ', '.join(f'{n} x R1-{k}' for k, n in sorted(C.Counter(v).items()))


def feed_terminals(rails):
    """Rails whose four feed wires end at four plain terminals. The plug of R1 takes 0.5 mm2 and these wires have 0.75, so a short lead goes from there to J1. The others keep their bought feed terminal."""
    keep = {r['rail'] for r in table('../electronics/R1/boards.csv') if r['stays_on_a_feed_terminal']}
    one = C.Counter(r['rail'] for r in table('../electronics/R1/boards.csv'))
    return [r for r in rails if one[r] == 1 and r not in keep]


PAIRS = {
    'Beam sender': 'Beam sender and receiver',
    'Beam receiver': 'Beam sender and receiver',
    'Gap eye0': 'Gap eye0 and Gap eye1',
    'Gap eye1': 'Gap eye0 and Gap eye1',
}
SENDERS = 'Beam sender', 'Gap eye0'  # these shine only. src/gateholder.py says which of a pair does


def sensors(P):
    """Each wire of our own sensors, from the terminal of the sensor to the pin of the board on the rail."""
    ours = {(r['place'], r['item']): r['kind'] for r in table('../planning/first_sensors.csv') if r['first_line'] == 'ours'}  # fmt: skip
    out = []
    for r in table('../electronics/R1/use.csv'):
        place, name = owner(r['rail']), re.sub(r'^N02-\d+ ', '', r['device'])
        if P.waits(place) or not P.rail(r['rail']):
            continue
        k = ours.get((place, name)) or ours.get((place, PAIRS.get(name)))
        if not k:
            continue
        end, why = {'+': '5 V' if k == 'F1' else '24 V', '-': '0 V'}.get(r['device_end']), ''
        if not end and k == 'T1':
            end = '0 to 5 V'
            why = 'the program reads this input in mV. The terminal 4 to 20 mA of the sensor stays free'
        elif not end and name in SENDERS:
            end, why = 'none', 'a sender has no output: insulate this core at both ends'
        elif not end:
            end = 'S' if k == 'I1' else 'OUT'
        out.append(dict(place=place, sensor=r['device'], ours=k, wire=r['wire'], core=r['core'], sensor_terminal=end, rail=r['rail'], board=r['board'], plug=r['socket'], pin=r['pin'], why=why))  # fmt: skip
    return out
