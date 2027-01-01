"""The electric side of the first line: motors, supplies, circuits, cables and cabinets for the machines that work. Called by firstline.py.

The study wired every place, and its numbers stay: a drive, a terminal, a fuse or a wire has here the number that it has in design/Electrical. What nobody needs yet
stays an empty place in the cabinet. So an option is wired later without touching what is there.
Our own boards have other plugs than the bought ones of the study: first_own.py writes their wires.
Besides that three things change. Fewer 48 V supplies feed the drives, because three quarters of the motors are gone from some of them. A group of breakers goes to another phase
where line and cells together need it. And a supply of the electronics with more on it than it gives hands a cable to the one with the most room.
The rules for that come from supply.py and cabinets.py."""

import collections as C
import itertools
import re
import types

import cabinets
import first_cabinet
import first_own
import first_ring
import leads
import supply
from first_places import CELLS, H, f, owner, rail_of, rd, say, table, there

RELAYS = supply.BRAKES_PER_BOARD
PIN = {1: 7, 2: 8, 3: 21, 4: 22}  # brake output of each motor at the drive, as in cabinets.py


def parts(L):
    """Every way to put the things of L in heaps."""
    if not L:
        yield []
        return
    for p in parts(L[1:]):
        for i in range(len(p)):
            yield p[:i] + [[L[0]] + p[i]] + p[i + 1 :]
        yield [[L[0]]] + p


def fullest():
    """W of motors on the fullest supply of the study. No supply of the first line gets more."""
    w = C.Counter()
    for r in table('Electrical/drives.csv'):
        if '.' in r['drive']:
            w[r['breaker']] += f(r['watts'])
    return max(w.values())


def makes(P):
    """{drive: what stands there}. Our own step drive D4 only where no axis of the drive can fall, finding F140. first_order.py buys them by this list."""
    up = {r['axis'] for r in table('data/axes.csv') if r['dir'] == 'z'}
    falls = C.defaultdict(bool)
    out = {}
    for r in table('Electrical/drives.csv'):
        if P.waits(owner(r['machine'])):
            continue
        u, _, k = r['drive'].partition('.')
        falls[u] |= r['axis'] in up
        out[u] = 'A6-EC' if not k else 'CL57E-4A' if falls[u] or not r['motor'].startswith('CS-') else 'D4'
    return out


def groups(P):
    """{supply of the study: supply of the first line}. Whole groups of drives go together, and no motor changes its cabinet.
    Only neighbours on the network ring share a supply: else its breaker opens the ring in two places, and the drives between them stand still too.
    Then as few supplies as possible, then room for all options, then as few drives as possible on another supply."""
    D = [r for r in table('Electrical/drives.csv') if '.' in r['drive']]
    most = fullest()
    first = {p for p, v in P.state.items() if v == 'works'}
    own = lambda m: owner(m)
    W, N = C.defaultdict(C.Counter), C.defaultdict(set)
    for r in D:
        m = own(r['machine'])
        k = 'now' if m in first or m not in P.state else m
        W[k][r['breaker']] += f(r['watts'])
        if k == 'now':
            N[r['breaker']].add(r['drive'].split('.')[0])
    out = {}
    for c in ('D1', 'D2'):
        G = sorted(b for b in N if b.startswith(c))
        best = None
        ring = [b for _, b in sorted((d, b) for b in G for d in N[b])]
        for p in parts(G):
            if any(sum(x in g and y not in g for x, y in zip(ring, ring[1:] + [''])) > 1 for g in p):
                continue
            load = lambda who: max(sum(W[w][b] for w in who for b in g) for g in p)
            if load(['now', *P.extra]) > most:
                continue
            fits = sum(load(['now', *P.extra, o]) <= most for o in P.options)
            all_ = load(['now', *P.options]) <= most
            moved = sum(sum(len(N[b]) for b in g) - max(len(N[b]) for b in g) for g in p)
            key = (len(p), -all_, -fits, moved, round(load(['now', *P.extra]), 1), sorted(map(sorted, p)))
            if best is None or key < best:
                best = key
        for g in best[-1]:
            keep = max(g, key=lambda b: (len(N[b]), [-ord(x) for x in b]))
            out.update({b: keep for b in g})
    return out


def phases(circuits, beside):
    """{residual device: phase}. Every device with its breakers hangs on one phase. The fullest phase as empty as possible, together with the cells, and then as few changes as possible."""
    load, was = C.Counter(), {}
    for c in circuits:
        load[c['residual_device']] += c['input_A']
        was[c['residual_device']] = c['phase']
    R = sorted(load)
    best = None
    for v in itertools.product(('L1', 'L2', 'L3'), repeat=len(R)):
        s = C.Counter(beside)
        for r, p in zip(R, v):
            s[p] += load[r]
        key = (round(max(s.values()), 1), sum(was[r] != p for r, p in zip(R, v)), v)
        if best is None or key < best:
            best = key
    return dict(zip(R, best[2]))


SUPPLY_A = supply.SUPPLY_W / 24  # A of a 24 V supply of the electronics


def relieve(T, feeds, extra=()):
    """All that hangs on a supply of the electronics has to fit without counting on parts that are off, because it runs day and night. While one has more, the cable
    that helps most goes to the supply with the smallest load, behind the last fuse there. {(block, way of the study): (block, way, supply of the study)}
    extra: options that come later. The line without them is settled first, and then their own cables move before any that hangs there already.
    """
    ways = {r['feed']: r for r in rd('Electrical/Cabinets/terminals.csv')}
    last = C.Counter()
    for r in ways.values():
        last[r['in_from'], r['block']] = max(last[r['in_from'], r['block']], int(r['number']))
    for k, (b, n) in T['own_ways'].items():
        s = next(r['starts_at'] for r in feeds if r['feed'] == k)
        last[s, b] = max(last[s, b], n)
    new = [r for r in feeds if r['goes_to'].startswith('rail ') and owner(r['goes_to'][5:]) in extra]
    out = {}
    for here in ([r for r in feeds if r not in new], feeds) if new else (feeds,):
        while True:
            load = C.Counter()
            for r in here:
                if r['starts_at'].startswith('P-L'):
                    load[r['starts_at']] += f(r['load_A'])
            full, calm = max(load, key=load.get), min(load, key=load.get)
            free = next(((b, n + 1) for (s, b), n in sorted(last.items()) if s == calm and n < supply.WAYS), None)
            if load[full] <= SUPPLY_A or not free:
                break
            can = [r for r in here if r['starts_at'] == full and r['goes_to'].startswith('rail ') and load[calm] + f(r['load_A']) <= SUPPLY_A]  # fmt: skip
            if not can:
                break
            r = min(can, key=lambda r: (here is feeds and r not in new, max(load[full] - f(r['load_A']), load[calm] + f(r['load_A']))))  # fmt: skip
            w = ways[r['feed']]
            out[w['block'], w['number']] = (free[0], str(free[1]), full)
            last[calm, free[0]] += 1
            r['starts_at'] = calm
    return out


def design(P):
    """All tables of the electric side: a dictionary of lists."""
    D, new, kind = [], groups(P), makes(P)
    own = {
        r['price_line']: r['made']
        for r in table('Motors/inputs/replaces.csv')
        if r['price_line'] and r['first_line'] != 'buy'
    }
    for r in rd('Electrical/drives.csv'):
        if not P.rail(owner(r['machine'])):
            continue
        b = new.get(r['breaker'], r['breaker'])
        D.append(
            r
            | dict(
                breaker=b,
                breaker_of_the_study=r['breaker'] if b != r['breaker'] else '',
                board=kind[r['drive'].partition('.')[0]],
                own_motor=own.get(r['kit'], ''),  # the motor cell makes it, Motors/made
            )
        )
    rails = [r | dict(own_board=first_own.on_rail(r['rail'])) for r in rd('Electrical/rails.csv') if P.rail(r['rail'])]
    here = {r['rail'] for r in rails}
    # brakes keep their relay: the study counts them through each cabinet
    relay, n = {}, C.Counter()
    for r in sorted(table('Electrical/drives.csv'), key=lambda r: r['drive']):
        if r['brake'] == 'yes' and '.' in r['drive']:
            c = r['drive'][:2]
            relay[r['drive']] = (c, n[c] // RELAYS + 1, n[c] % RELAYS + 1)
            n[c] += 1
    ours = {u for u, k in kind.items() if k == 'D4'}  # they open their brakes themselves
    relay = {d: k for d, k in relay.items() if d.partition('.')[0] not in ours}
    used = C.Counter(relay[r['drive']][:2] for r in D if r['drive'] in relay)
    feeds = []
    for r in rd('Electrical/feeds.csv'):
        m = re.match(r'relay board (\d+) in (D\d)', r['goes_to'])
        if r['goes_to'].startswith('rail '):
            if r['goes_to'][5:] not in here:
                continue
        elif m:
            k = used[m[2], int(m[1])]
            if not k:
                continue
            amps = k * supply.BRAKE_A
            drop = 100 * 2 * f(r['length_m']) * 0.0195 * amps / f(r['cable_mm2']) / f(r['volts'])
            r |= dict(carries=f'{k} brakes', load_A=round(amps, 2), drop_pct=round(drop, 2))
        feeds.append(r)
    T = dict(drives=D, make=kind, own=first_own.units(P, kind))
    first_own.feeds(P, T, feeds)
    supply.sockets(study := rd('Electrical/circuits.csv'), hubs(P))
    T['moved'] = relieve(T, feeds, P.extra)
    # circuits: what is left on each supply
    circuits = []
    on = C.defaultdict(list)
    for r in feeds:
        on[r['starts_at']].append(r)
    for r in study:
        k, x = r['circuit'], r['supply']
        r |= dict(input_A=f(r['input_A']), leakage_mA=f(r['leakage_mA']))
        mine = [d for d in D if d['breaker'] == k]
        w = sum(f(d['watts']) for d in mine)
        if x.startswith('48 V 480'):
            if not mine:
                continue
            r['feeds'] = f'{len(mine)} step motors, {w:.0f} W'
        elif 'servo' in x:
            if not mine:
                continue
            r |= dict(
                feeds=f'{len(mine)} servo motors, {w:.0f} W',
                full_W=round(w / 0.8),
                input_A=round(w / 0.8 / 230, 2),
                leakage_mA=supply.LEAK_SERVO * len(mine),
            )
        elif x.startswith('24 V'):
            if not on[k]:
                continue
            a = sum(f(q['load_A']) for q in on[k])
            m = sum(q['goes_to'].startswith('rail') for q in on[k])
            b = sum(q['goes_to'].startswith('relay') for q in on[k])
            more = ' and the battery unit' if any(q['feed'] == 'Battery unit' for q in on[k]) else ''
            d = sum(q['goes_to'].startswith('own drives') for q in on[k])
            more += f' and the own drives in {d} cabinets' * bool(d)
            what = 'electronics' if k.startswith('P-L') else 'switched loads'
            r['feeds'] = f"{what} of {m} rails{f' and {b} brake boards' if b else ''}{more}, {a:.1f} A"
        elif k in ('P-O1', 'P-C1') and 'N09' not in here:
            continue
        elif k == 'P-U1' and not hubs(P):
            continue
        circuits.append(r)
    T['cells'] = cells()
    beside = C.Counter()
    for r in T['cells']:
        beside[r['phase']] += f(r['full_A'])
    new_phase = phases(circuits, beside)
    for r in circuits:
        p = new_phase[r['residual_device']]
        r['phase_of_the_study'] = r['phase'] if p != r['phase'] else ''
        r['phase'] = p
    heaters = [r for r in rd('Electrical/heaters.csv') if r['machine'] in here]
    T |= dict(rails=rails, feeds=feeds, circuits=circuits, heaters=heaters, relay=relay, groups=new)
    T['connections'] = sorted(first_own.wires(P, T, connections(P, T)), key=lambda w: int(w['wire']))
    T['layout'], T['empty'] = layout(P, T)
    first_own.places(T, T['layout'])
    ends = {(w['from_device'], w['from_terminal']) for w in T['connections']} | {
        (w['to_device'], w['to_terminal']) for w in T['connections']
    }
    alive = {r['feed'] for r in feeds}
    T['terminals'] = [r for r in rd('Electrical/Cabinets/terminals.csv') if r['feed'] in alive] + first_own.terminals(T)
    start = {r['feed']: r['starts_at'] for r in feeds}
    for r in T['terminals']:
        if (r['block'], r['number']) in T['moved']:
            r['block'], r['number'], _ = T['moved'][r['block'], r['number']]
            r['in_from'] = start[r['feed']]
    T['ends'] = ends
    T['earth'] = earth(P, T)
    T['cables'] = cables(P, T)
    T['heat'] = heat(T)
    T['own_sensors'] = first_own.sensors(P)
    T |= first_ring.tables(T)
    T['phases'] = sums(T)
    return first_cabinet.tables(T, P)


def hubs(P):
    """USB hubs of the cameras that work: six cameras on each."""
    n = sum(r['part_number'] == 'IMX335-USB' and not P.waits(r['machine']) for r in table('Parts/choice.csv'))
    return -(-n // 6)


def spare_computers():
    """Computers of the power cabinet that planning/swaps.csv leaves out: the places with the highest numbers stay empty."""
    n = sum(f(r['pieces']) for r in table('../planning/swaps.csv') if r['state'] == 'planned' and r['name'].startswith('fanless ') and not f(r['new_USD']))  # fmt: skip
    all_ = sorted(r['device'] for r in table('Electrical/Cabinets/layout.csv') if re.fullmatch(r'PC\d', r['device']))
    return set(all_[len(all_) - int(n) :])


def connections(P, T):
    """The wires of the study without those of the places that wait. A wire keeps its number, also when it goes to another supply now."""
    alive = {r['drive'] for r in T['drives']}
    units = {d.split('.')[0] for d in alive}
    have = {r['circuit'] for r in T['circuits']}
    feeds = {r['feed'] for r in T['feeds']}
    rails = {'rail ' + r['rail'] for r in T['rails']}
    every = table('Electrical/drives.csv')
    every_feed, spare = {r['feed'] for r in table('Electrical/feeds.csv')}, spare_computers()
    all_c = {r['circuit'] for r in table('Electrical/circuits.csv')}
    gone_motor = {'motor ' + r['motor_label'] for r in every if r['drive'] not in alive}
    gone_motor |= {'home switch ' + r['axis'] for r in every} - {'home switch ' + r['axis'] for r in T['drives']}
    gone = {r['drive'].split('.')[0] for r in every} - units
    dead = set(gone) | {f'V:{u}' for u in gone} | gone_motor
    for c in all_c - have:
        dead |= {f'G:{c}', f'Q:{c}', f'V:{c}', f'FB:{c}', f'power FB:{c}', f'{c}+', f'{c}-'}
    dead |= {'rail ' + r['rail'] for r in table('Electrical/rails.csv')} - rails
    dead |= {f"Q:{r['feed']}" for r in table('Electrical/feeds.csv')} - {f'Q:{x}' for x in feeds}
    boards = {T['relay'][d][:2] for d in alive if d in T['relay']}
    back = {r['axis'] for r in table('Electrical/stopping.csv') if f(r['braking_resistor_W']) > 0}
    clamp = {r['breaker'] for r in T['drives'] if r['axis'] in back and '.' in r['drive']}
    W = rd('Electrical/Cabinets/connections.csv')
    # mains terminals of a supply that is not there
    xm = {(w['cabinet'], w['to_terminal']) for w in W if w['to_device'] == 'X230' and w['use'].split(', ')[-1] in all_c - have}  # fmt: skip
    out, late = [], []
    feed_of = {r['drive'].split('.')[0]: r['breaker'] for r in T['drives']}
    for w in W:
        a, b, use = w['from_device'], w['to_device'], w['use']
        w |= dict(changed='')
        if use == 'EtherCAT from drive to drive' or 'loops from drive to drive' in use or use == cabinets.LOOP:
            late.append(w)  # chains: a missing link is stepped over
            continue
        if use in ('48 V, one wire for each drive', 'zero of 48 V') and (a in units or b in units):
            u = a if a in units else b
            s = b if a in units else a
            if s[:-1] != feed_of[u]:
                w['changed'] = f'the study has it on {s}'
                w['from_device' if a == s else 'to_device'] = feed_of[u] + s[-1]
                w['from_terminal' if a == s else 'to_terminal'] = ''
            out.append(w)
            continue
        if use.startswith('braking clamp'):
            s = next(x for x in (a, b) if x.startswith('V:'))[2:]
            if s not in clamp:
                continue
        if a in dead or b in dead:
            continue
        if ('X230' in (a, b)) and any((w['cabinet'], w[t]) in xm for d, t in ((a, 'from_terminal'), (b, 'to_terminal')) if d == 'X230'):  # fmt: skip
            continue
        if use == 'the drive opens its brake itself':
            c = int(re.search(r' (\d)DO1', w['from_terminal'])[1])
            if f'{a}.{c}' not in T['relay'] or f'{a}.{c}' not in alive:
                continue
        if use.partition(' mm2, ')[2] in every_feed - feeds:  # a cable to a relay board that no drive uses
            continue
        if {a, b} & spare:
            continue
        if use.endswith('live with the stop pressed') and b.startswith('socket ') and int(b[7:]) > hubs(P):
            continue
        m = re.fullmatch(r'cable 4 x 0\.\d+ mm2, (D\d-\d+\.\d)', use)
        if m and m[1] not in alive:
            continue
        m = re.fullmatch(r'KB(\d+)', a if a.startswith('KB') else b)
        if m and (w['cabinet'], int(m[1])) not in boards:
            continue
        out.append(w)
    # a supply that takes over a load with energy to give back gets the clamp of the one that is left out
    for s in sorted(clamp - {w['to_device'][2:] for w in out if w['to_device'].startswith('V:')}):
        c = s[:2]
        old = next(w for w in W if w['use'].startswith('braking clamp') and w['cabinet'] == c and T['groups'].get(next(x for x in (w['from_device'], w['to_device']) if x.startswith('V:'))[2:]) == s)  # fmt: skip
        was = next(x for x in (old['from_device'], old['to_device']) if x.startswith('V:'))[2:]
        for w in W:
            if w['use'].startswith('braking clamp') and f'V:{was}' in (w['from_device'], w['to_device']):
                w['changed'] = f'the study has it on {was}'
                for d, t in (('from_device', 'from_terminal'), ('to_device', 'to_terminal')):
                    if w[d].startswith(was):
                        w[t] = ''
                    w[d] = w[d].replace(was, s)
                out.append(w)
    # free terminals of the strips for the wires that moved there
    last = C.Counter()
    side = lambda w: (('from_device', 'from_terminal'), ('to_device', 'to_terminal'))
    place = lambda t: 2 * int(t.split('.')[0]) - 2 + int(t.split('.')[1])
    for w in W:
        for d, t in side(w):
            if re.fullmatch(r'D\d-F\d[+-]', w[d]) and w[t]:
                last[w[d]] = max(last[w[d]], place(w[t]))
    for w in sorted(out, key=lambda w: int(w['wire'])):
        for d, t in side(w):
            if w[t] == '' and re.fullmatch(r'D\d-F\d[+-]', w[d]):
                last[w[d]] += 1
                w[t] = f"{(last[w[d]] + 1) // 2}.{2 - last[w[d]] % 2}"
    for w in out:  # a cable that starts at another supply now
        for d, t in side(w):
            k = w[d], w[t].removeprefix('zero ')
            if k in T['moved']:
                block, way, was = T['moved'][k]
                w |= {d: block, t: w[t].replace(k[1], way), 'changed': f'the study has it on {was}, {k[0]} way {k[1]}'}
    out += chains(late, T, units, have)
    ph = {r['residual_device']: r for r in T['circuits']}
    tap = cabinets.taps([(k, r['phase'], not r['contactors'].startswith('none')) for k, r in sorted(ph.items())])
    for w in out:
        r = ph.get(w['to_device'])
        if not r or w['use'] not in ('behind both contactors', 'stays on in a stop'):
            continue
        d, t = tap[w['to_device']]
        if (w['from_device'], w['from_terminal']) != (d, t):
            was = r['phase_of_the_study']
            w |= dict(changed=f'the study has it on {was}' if was else 'a clamp takes two wires at most', from_device=d, from_terminal=t)  # fmt: skip
    return sorted(out, key=lambda w: int(w['wire']))


def chains(late, T, units, have):
    """Wires that run from one device to the next: the loops of the breakers, the loops of the servo drives and the network of the drives."""
    out = []
    servo = {r['drive'] for r in T['drives'] if '.' not in r['drive']}
    heads = C.OrderedDict()
    for w in late:
        ether = w['use'].startswith('EtherCAT')
        t = 'IN' if ether else w['to_terminal']
        heads.setdefault((w['use'], t), []).append(w)
    for (use, t), L in heads.items():
        prev = None
        for w in L:
            a, b = w['from_device'], w['to_device']
            start = a == leads.PC or not any(x['to_device'] == a and x is not w for x in L)
            if start:
                prev = (a, w['from_terminal'])
            ok = b[3:] in have if b.startswith('FB:') else b == leads.PC or b in (servo if 'servo' in use else units)
            if not ok:
                continue
            if (a, w['from_terminal']) != prev:
                w |= dict(changed=f'the study has {a} between them', from_device=prev[0], from_terminal=prev[1])
            out.append(w)
            prev = (b, 'OUT' if use.startswith('EtherCAT') else w['to_terminal'])
    return out


def layout(P, T):
    """The places in the cabinets. (all devices with their state, only the empty ones with what would stand there)"""
    ends = {(w['cabinet'], w[d], w[t].split('.')[0]) for w in T['connections'] for d, t in (('from_device', 'from_terminal'), ('to_device', 'to_terminal'))}  # fmt: skip
    ends |= {('power', r['device'], r['clamp'].split('.')[0]) for r in table('Electrical/Cabinets/safety_clamps.csv')}
    devs = {(c, d) for c, d, _ in ends}
    who = C.defaultdict(set)
    for r in table('Electrical/drives.csv'):
        if owner(r['machine']) in P.wait:
            who[r['drive'].split('.')[0]].add(r['machine'])
    L = rd('Electrical/Cabinets/layout.csv')
    known = {(r['cabinet'], r['device']) for r in L}
    empty = []
    for r in L:
        d, c = r['device'], r['cabinet']
        strip = r['kind'] in ('terminal', 'mains terminal')
        used = (c, *d.rsplit(':', 1)) in ends if strip else (c, d) in devs
        used |= r['kind'] in ('main switch 63 A', 'mains filter', 'MOSAIC M1S', 'relay 4 changeover', 'battery unit', 'exhaust filter', 'thermometer') or c == 'power' and strip and d.startswith('XS')  # fmt: skip
        r['state'] = 'in place' if used else 'empty'
        if not used and not strip:
            why = f"motors of {', '.join(sorted(who[d]))}" if d in who else ''
            if d[2:] in T['groups']:
                k = T['groups'][d[2:]]
                why = f'{k} feeds its drives' if k != d[2:] else ''
            empty.append(dict(cabinet=c, device=d, kind=r['kind'], on=r['on'], x=r['x'], y=r['y'], width=r['width'], height=r['height'], left_out=why or 'nothing hangs on it yet'))  # fmt: skip
    # fuses, brake relays and inputs of drives without a load
    alive = {r['drive'] for r in T['drives']}
    for r in table('Electrical/Cabinets/terminals.csv'):
        if r['feed'] not in {x['feed'] for x in T['feeds']}:
            empty.append(dict(cabinet='power', device=f"{r['block']} way {r['number']}", kind=f"blade fuse {f(r['fuse_A']):g} A", on='in its block', x='', y='', width='', height='', left_out=f"{r['feed']}, {r['out_to']}"))  # fmt: skip
    for r in table('Electrical/drives.csv'):
        if r['drive'] not in alive and '.' in r['drive'] and any(a.startswith(r['drive'][:6]) for a in alive):
            empty.append(dict(cabinet=r['drive'][:2], device=r['drive'], kind='output of a drive', on='on its drive', x='', y='', width='', height='', left_out=f"motor {r['motor_label']}"))  # fmt: skip
    moved = {w['to_device'] for w in T['connections'] if w['to_device'].startswith('V:')} - {d for _, d in known}
    for d in moved:  # the clamp stands in the place of the clamp that is left out
        r = next(r for r in L if r['kind'] == 'braking clamp' and r['state'] == 'empty' and r['device'][2:4] == d[2:4])
        r |= dict(device=d, state='in place')
        empty = [e for e in empty if e['device'] != f'V:{d[2:]}' and not (e['kind'] == 'braking clamp' and e['x'] == r['x'])]  # fmt: skip
    # terminals of wires that found a new strip
    for c, d, t in sorted(ends):
        if re.fullmatch(r'D\d-F\d[+-]', d) and (c, f'{d}:{t}') not in known:
            free = next(r for r in L if r['cabinet'] == c and r['kind'] == 'terminal' and r['state'] == 'empty' and re.match(r'D\d-F\d[+-]:', r['device']))  # fmt: skip
            free |= dict(device=f'{d}:{t}', state='in place')
    return L, empty


def earth(P, T):
    """Machines that work, their rails, the cabinets and the frame. The four cells take the screws of machines that wait."""
    here = {r['rail'] for r in T['rails']}
    machines = {m for r in T['rails'] for m in r['serves'].split()}
    free, out = [], []
    for r in rd('Electrical/Cabinets/earth.csv'):
        k, _, n = r['part'].partition(' ')
        if k == 'machine' and n not in machines:
            free.append(r)
        elif r['part'].startswith('mounting rail ') and r['part'][14:] not in here:
            continue
        else:
            out.append(r)
    for c, r in zip(CELLS, free):
        out.append(r | dict(part=f'cell {c}', how='ring lug M6, toothed washer, paint taken off. Besides the earth in its own mains cable'))  # fmt: skip
    return out


WARM = (
    ('D1', 5.0),
    ('D2', 5.0),
    ('room', 2.0),
)  # m of cable from the board A4 to the thermometers outside of its cabinet, Control/air.csv


def cables(P, T):
    """Every cable that somebody pulls between a cabinet and a machine, with its two ends."""
    out = []
    no = lambda: len(out) + 1
    add = lambda kind, a, b, m, what, who, note='': out.append(dict(cable=f'C{no():03d}', kind=kind, starts_at=a, goes_to=b, length_m=say(m), carries=what, machine=who, note=note))  # fmt: skip
    for r in T['drives']:
        k = f"{'A6' if r['motor'].startswith('A6') else 'CS'}-{f(r['cable_m']):g}M{'B' if r['brake'] == 'yes' else ''}"
        made = k.startswith('CS')
        add(k, r['drive'], f"motor {r['motor_label']}", f(r['cable_m']), 'motor and encoder' + (' and brake' if r['brake'] == 'yes' else ''), r['machine'], 'made here, finding F166' if made else '')  # fmt: skip
        if '.' in r['drive']:
            fast = any(s['axis'] == r['axis'] for s in table('Electrical/home_sensors.csv'))
            add(f"control cable 4 x {'0.44' if fast else '0.22'} mm2", r['drive'], f"home {'sensor' if fast else 'switch'} {r['axis']}", f(r['reach_m']), 'home switch', r['machine'])  # fmt: skip
    by = C.OrderedDict()
    for r in T['feeds']:
        by.setdefault(r['goes_to'], []).append(r)
    for to, F in by.items():
        if to == 'power cabinet':
            continue
        who = to[5:] if to.startswith('rail') else 'cabinets'
        thin = [r for r in F if f(r['cable_mm2']) <= 1.0 and f(r['volts']) == 24]
        if len(thin) == 2:
            k = supply.cable_name('power', 4, max(f(r['cable_mm2']) for r in thin))
            add(k, ' and '.join(r['starts_at'] for r in thin), to, f(thin[0]['length_m']), ' and '.join(r['carries'] for r in thin), who)  # fmt: skip
        for r in F if len(thin) != 2 else [r for r in F if r not in thin]:
            add(supply.cable_name('power', 2, f(r['cable_mm2'])), r['starts_at'], to, f(r['length_m']), r['carries'], who)  # fmt: skip
    for r in T['circuits']:
        if r['cabinet'] != 'power':
            add('mains cable 3 x 1.5 mm2', f"power FB:{r['circuit']}", f"{r['cabinet']} X230", 5.0, f"230 V for {r['circuit']}", 'cabinets')  # fmt: skip
        elif r['circuit'] in ('P-O1', 'P-C1'):
            add('mains cable 3 x 1.5 mm2', f"power FB:{r['circuit']}", 'rail N09', next(f(x['supply_m']) for x in T['rails'] if x['rail'] == 'N09'), '230 V for the oven fan' if r['circuit'] == 'P-O1' else '230 V for the controller of the oven, live with the stop pressed', 'N09')  # fmt: skip
        elif r['circuit'] == 'P-U1':
            for i in range(1, hubs(P) + 1):
                add('mains cable 3 x 1.5 mm2', f'socket {i - 1}' if i > 1 else 'power FB:P-U1', f'socket {i}', supply.SOCKET_M, '230 V for the supply of a USB hub, live with the stop pressed', 'cabinets', 'length assumed, as in supply.py')  # fmt: skip
    for c in ('D1', 'D2'):
        add('power cable 2 x 0.75 mm2', 'power X24F', f'{c} fan 1', 5.0, f'fans of {c}', 'cabinets', 'length assumed, as in supply.py')  # fmt: skip
    for c, m in WARM:
        add('signal cable 2 x 0.25 mm2', 'power A4', f'{c} thermometer', m, 'how warm the ' + ('room is' if c == 'room' else f'cabinet {c} is'), 'cabinets', 'length assumed')  # fmt: skip
    for r in table('Electrical/Safety/cables.csv'):
        add(r['take'], 'power cabinet', r['at'], 8.0, 'safety circuit ' + r['cable'], 'doors and buttons', 'length assumed, as in supply.py')  # fmt: skip
    return out


def heat(T):
    """Warmth in the cabinets, by the rule of cabinets.py."""
    like = lambda r: (
        r | dict(kind='CL57E-4A') if r['kind'] == 'D4' else r
    )  # ours loses a little less, electronics/D4/cabinet.csv. Not counted
    cabs = [types.SimpleNamespace(name=c, items=[like(r) for r in T['layout'] if r['cabinet'] == c and r['state'] == 'in place']) for c in ('D1', 'D2', 'power')]  # fmt: skip
    return with_tables(T, lambda: cabinets.heat(cabs))


def with_tables(T, work):
    """Runs a rule of cabinets.py on the tables of the first line."""
    keep = cabinets.rd
    mine = {'drives.csv': T['drives'], 'circuits.csv': T['circuits'], 'feeds.csv': T['feeds'], 'rails.csv': T['rails'], 'heaters.csv': T['heaters']}  # fmt: skip
    cabinets.rd = lambda p: mine[p] if p in mine else keep(p)
    try:
        return work()
    finally:
        cabinets.rd = keep


def by_rule(T):
    """The wires as cabinets.py would draw them with fresh numbers: a second way to count them."""
    fuse = [r for r in T['feeds'] if r['protection'] == 'blade fuse' and not r['goes_to'].startswith('own drives')]
    fuse.sort(key=lambda r: ('~' if r['starts_at'] == 'battery unit' else '') + r['starts_at'])
    return with_tables(T, lambda: cabinets.connections(fuse)[0])


def kinds(W, row=True):
    """How many wires of each kind: cabinet, both devices without their numbers, area, colour."""
    bare = lambda d: re.sub(r'\d+', '#', re.sub(r'(motor|home switch|rail|Q:(?!D)) ?.*', r'\1', str(d)))
    if row:
        W = [(w['cabinet'], w['from_device'], '', w['to_device'], '', w['mm2'], w['colour'], '') for w in W]
    return C.Counter((w[0], bare(w[1]), bare(w[3]), f'{f(w[5]):g}' if re.match(r'[\d.]+$', str(w[5])) else w[5], w[6]) for w in W)  # fmt: skip


CELL_LIST = 'Electrical/Cells/circuits.csv'  # the cabinet of the four cells, made by cellwires.py
BUILDING = 32.0  # A on each phase: the breaker of the building that design/Electrical/Cells counts on


def cells():
    """The four cells have a cabinet of their own. The line only gives it a way to the mains."""
    out = []
    keys = ('circuit', 'feeds', 'what', 'load_A', 'full_A', 'leakage_mA', 'breaker', 'behind', 'residual_device', 'phase', 'contactors', 'cable_mm2')  # fmt: skip
    for r in table(CELL_LIST) if there(CELL_LIST) else []:
        out.append(dict(cell=r['cell'], state='from design/' + CELL_LIST) | {k: r[k] for k in keys} | dict(residual_device=r['residual_device'] + ' in the cells cabinet'))  # fmt: skip
    for c in CELLS:
        p = f'{c}/electrical/circuits.csv'
        if any(r['cell'] == c for r in out):
            continue
        for r in table(p) if there(p) else []:
            out.append(dict(cell=c, state='from design/' + p) | {k: r[k] for k in keys} | dict(residual_device=r['residual_device'] + ' in the cells cabinet'))  # fmt: skip
        if not there(p):
            out.append(dict(cell=c, state=f'open: design/{p} is not there yet') | dict.fromkeys(keys, ''))
    return out


def sums(T):
    """The mains, line and cells together, each supply at its limit."""
    out = []
    for p in ('L1', 'L2', 'L3'):
        a = sum(f(r['input_A']) for r in T['circuits'] if r['phase'] == p)
        b = sum(f(r['full_A']) for r in T['cells'] if r['phase'] == p)
        out.append(dict(phase=p, line_A=round(a, 1), cells_A=round(b, 1), together_A=round(a + b, 1), breaker_of_the_building_A=BUILDING, state='with all cells' if not any(r['state'].startswith('open') for r in T['cells']) else 'cells are open'))  # fmt: skip
    return out


def terminals_to_buy(T, P):
    """Quantities of the control list by the rules of supply.py and electrical.py: [(name, what, quantity)] in the order of that list."""
    W = []
    for p in sorted(H.glob('Machines/*/wires*.csv')):
        if P.rail(rail_of(p)):
            W += [dict(cable=r['cable'], cores=int(f(r['cores'])), area_mm2=f(r['area_mm2']), length_m=f(r['length_m'])) for r in table(str(p.relative_to(H)))]  # fmt: skip
    back = {r['axis'] for r in table('Electrical/stopping.csv') if f(r['braking_resistor_W']) > 0}
    loops = supply.cable_loops
    keep = [r for r in loops() if not P.waits(owner_of_loop(r))]
    supply.cable_loops = lambda: keep
    try:
        num = lambda L, *k: [r | {x: f(r[x]) for x in k} for r in L]
        rows = supply.buying(
            num(T['circuits'], 'input_A'),
            num(T['feeds'], 'protection_A', 'cable_mm2', 'volts', 'length_m'),
            T['heaters'],
            W,
            T['rails'],
            T['drives'],
            back,
        )
    finally:
        supply.cable_loops = loops
    return rows


def owner_of_loop(r):
    return r.get('machine') or r.get('axis', '').split('/')[0]
