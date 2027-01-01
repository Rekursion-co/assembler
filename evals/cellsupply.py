"""Does every device of the cells get the voltage of its data sheet, from a supply that is strong enough and that goes off or stays on in a stop as it has to?

python evals/cellsupply.py         one line for each mistake, exit code 1 if there is one
python evals/cellsupply.py --list  what each supply feeds, in W, beside what it can give
python evals/cellsupply.py --test  plants mistakes and fails if one of them is not noticed

It follows the wires from every source to every terminal and does not believe a voltage that a list only claims: the column volts of wires.csv comes from the program that made the mistake.
What a part takes, gives and bears stands in design/inputs/cell_supply.csv, by part number, with the source. A part without a line there is a mistake, and so is a supply at a terminal
that the data sheet does not have. evals/cellwiring.py looks at the same lists for wires, fuses, phases and places.
What it cannot see: a line of that table that is wrong, a polarity turned round inside a plug, and the voltage of a signal.
"""

import collections as C
import copy
import functools
import re
import sys

import cellwiring as W

rd, num = W.rd, W.num
ROLES = ('takes', 'gives', 'passes', 'bears', 'none')
SHARED = re.compile(r'(X24[ABK]|X0C|XP|XA|PEC|F0|FB\d\d|R\d|K\d\d|A\d\d|G0|G12|PC\d|H4|N4|A20|power .*|mains plug|Mains switch)$')  # fmt: skip
OFF = ('motor', 'brake', 'valve', 'heater')  # kinds of loads that a stop has to take the power from
ON = ('module', 'lamp', 'thermometer')  # and those that must go on, so that the program and people see what is going on
COILS = ('brake', 'valve', 'lock')
LOADS = ('brake', 'valve', 'lamp', 'fan', 'heater')  # these are nothing but a load, whatever terminal it is
OWN = {
    'm36_wire': ('M36',),
    'm36_fan': ('M36F',),
    'm36_oven': ('M36F',),
    'm36_water': ('M36A',),
    'm36_air': ('M36A',),
    'm36_vacuum': ('M36A',),
}  # setting of the board M36: item of the cells
RETURN = {
    '-',
    '0 V',
    'N',
}  # where the current of a part goes back, when it has such a terminal. Any other one is a signal
MAINS = [('1', '2'), ('N', "N'"), ('1/L1', '2/T1'), ('3/L2', '4/T2'), ('3', '4')]  # ways through breakers, contactors and switches  # fmt: skip


def load():
    T = dict(
        sets={},
        table=rd('inputs/cell_supply.csv'),
        outs=rd('inputs/cell_outputs.csv'),
        can=rd('Control/cells/can.csv'),
        drive=rd('../electronics/drive/settings.csv'),
    )
    for s, cells in W.SETS.items():
        for c in (*cells, s):
            b = f'{c}/electrical' if c != s else s
            T['sets'].setdefault(s, {})[c] = {k: rd(f'{b}/{k}.csv') for k in ('devices', 'wires')}
    return T


def key(d):
    return d['part_number'] or d['item']


@functools.cache
def point(d, t):
    """The clamps of a bar are one point, see cellwiring.ends."""
    return W.ends(dict(from_device=d, from_terminal=t, to_device='x', to_terminal='x'))[0][1]


@functools.cache
def fits(pattern, t):
    return bool(re.fullmatch(pattern, t))


class Set:
    """All wires of the cells that share a cabinet."""

    def __init__(s, name, cells, table, shut=None):
        """shut: a contactor that does not close."""
        s.name, s.dev, s.net, s.at, s.rows = name, {}, W.Joined(), C.defaultdict(set), {}
        s.wire = W.Joined()  # only wires and terminals, no contact in between
        for c, t in cells.items():
            for d in t['devices']:
                s.dev[s.full(c, d['name'])] = dict(d, cell=c)
        for d, row in s.dev.items():
            mine = [
                r for r in table if r['part'] == f'{key(row)} {row["name"]}'
            ]  # the same part wired in another way at this place
            s.rows[d] = [r for r in table if ': ' in d and r['part'] == d] or mine + [r for r in table if r['part'] == key(row) and r['kind'] in ('', row.get('kind', '')) and r['terminal'] not in {m['terminal'] for m in mine}]  # fmt: skip
        for c, t in cells.items():
            for w in t['wires']:
                if w['mm2'] == 'cable':
                    continue
                a, b = ((s.full(c, d), t_) for d, t_ in W.ends(w))
                s.net.join(a, b)
                s.wire.join(a, b)
                for (d, _), e in ((a, 'from'), (b, 'to')):
                    s.at[d].add(w[e + '_terminal'])
        s.alive(shut)

    def full(s, c, d):
        """A name that two cells have stands for two devices."""
        if d.startswith(c + ' ') and s.name != c:
            d = d.removeprefix(c + ' ')  # its stop button in the lists of the cabinet
        return d if SHARED.match(d) else f'{c}: {d}'

    def end(s, d, t):
        return d, point(d.split(': ')[-1], t)

    def node(s, d, t):
        return s.net.top(s.end(d, t))

    def alive(s, shut):
        """Which voltage stands on which net, from the plug on: {net: {(V, AC or DC)}}, and from which terminal of which source it comes."""
        s.volts, s.source = C.defaultdict(set), C.defaultdict(set)
        for d in s.at:  # what lets a current through while everything is on
            n = d.split(': ')[-1]
            if re.match(r'(FB\d\d|R\d|K\d[1-4]|Heater contactor \d|Laser isolator|Q\d|Mains switch)$', n) and n != shut:
                for a, b in MAINS:
                    if {a, b} <= s.at[d]:
                        s.net.join(s.end(d, a), s.end(d, b))
            for t in s.at[d] if re.match(r'F\d$', n) else ():
                if t.isdigit():
                    s.net.join(s.end(d, 'bar'), s.end(d, t))
            for r in s.rows.get(d, ()):
                for t in s.at[d] if r['role'] == 'passes' else ():
                    if fits(r['terminal'], t):
                        s.net.join(s.end(d, r['out_of'].replace('#', (re.search(r'\d+', t) or ['#'])[0])), s.end(d, t))
        for d in s.at:
            for t in s.at[d] - {'PE'} if re.search(r'(^|: )XP$', d) else ():
                s.volts[s.node(d, t)].add((230.0, 'AC'))
        more = True
        while more:
            more = False
            for d in s.at:
                for r in s.rows.get(d, ()):
                    if r['role'] != 'gives' or not any(s.volts.get(s.node(d, q)) for q in s.at[d] if fits(r['out_of'], q)):  # fmt: skip
                        continue
                    for t in s.at[d]:
                        if fits(r['terminal'], t) and (d, t) not in s.source[s.node(d, t)]:
                            s.source[s.node(d, t)].add((d, t))
                            s.volts[s.node(d, t)].add((num(r['volts_to']), r['current']))
                            more = True

    def loads(s, d, t):
        """{device: W} of everything that lives on the terminal t of the source d, also over a drive or a converter."""
        out, todo, seen = {}, [s.node(d, t)], set()
        while todo:
            net = todo.pop()
            if net in seen:
                continue
            seen.add(net)
            for e, rows in s.rows.items():
                takes = [r for r in rows if r['role'] == 'takes']
                for i, r in enumerate(takes):
                    mine = [q for q in s.at.get(e, ()) if fits(r['terminal'], q) and s.node(e, q) == net]
                    if not mine or e == d:
                        continue
                    own = i == 0 and s.dev[e].get('kind') != 'supply'  # the loss of a drive belongs to its first supply
                    out[e] = max(out.get(e, 0.0), num(s.dev[e]['watts']) if own else 0.0)
                    for g in rows:
                        if g['role'] == 'gives' and any(fits(g['out_of'], q) for q in mine):
                            todo += [s.node(e, q) for q in s.at[e] if fits(g['terminal'], q)]
        return out


def hung(S, outs):
    """[(device, its line of cell_outputs.csv, {terminal: {load: A}})] of everything that switches or gives a current by itself.
    A load takes its power through the output, with its plus or with its minus. An input with a supply of its own is no load.
    """
    nets, out = C.defaultdict(list), []
    for d in S.at:
        for t in S.at[d]:
            nets[S.wire.top(S.end(d, t))].append((d, t))
    for d, row in S.dev.items():
        for o in outs:
            if o['role'] != 'gives' or o['part'] != key(row):
                continue
            on = {}
            for t in sorted(t for t in S.at[d] if fits(o['terminal'], t)):
                L = {}
                for e, q in nets[S.wire.top(S.end(d, t))]:
                    x = S.dev.get(e)
                    if e == d or not x:
                        continue
                    own = next((k for k in outs if k['role'] == 'takes' and fits(k['terminal'], q) and k['part'] in (key(x), '.*')), None)  # fmt: skip
                    known = next((k for k in S.rows[e] if fits(k['terminal'], q)), None)
                    back = S.at[e] & RETURN
                    if own or x.get('kind') in LOADS or (known['role'] == 'takes' if known else q in back or not back):  # fmt: skip
                        L[e] = num(own['amps']) if own and num(own['amps']) else num(x['amps'])
                on[t] = L
            out.append((d, o, on))
    return out


def sparks(S, outs):
    """[text] of every coil on a contact without a part across it that takes its spark (finding F210). An output of a module has such a part inside, a bare contact has none."""
    bad = []
    top = lambda d, t: S.wire.top(S.end(d, t))
    item = lambda d: S.dev[d].get('item', '')
    A = [d for d in S.dev if item(d).startswith(('coil diode', 'coil arrester')) and d in S.at]
    for d, o, on in hung(S, outs):
        for t, e in ((t, e) for t, L in on.items() if o['opens'] == 'contact' for e in L):
            x, here = S.dev[e], top(d, t)
            at = next((q for q in S.at[e] if top(e, q) == here), '')
            known = any(k['role'] == 'quiet' and k['part'] in (key(x), '.*') and fits(k['terminal'], at) for k in outs)
            if x.get('kind') not in COILS and not re.match(r'(.*: )?K\d\d$', e) or known:
                continue
            zero = {top(e, q) for q in S.at[e] & RETURN}
            right = [q for q in A if top(q, 'band' if 'band' in S.at[q] else '1') == here and top(q, '-') in zero]  # fmt: skip
            say = f'{d} {t}: a contact opens the coil of {e.split(": ")[-1]}'
            if any(item(q).startswith('coil diode') and top(q, '-') == here for q in A):
                bad.append(f'{say}, and its diode is a short circuit: turn it round')
            elif not right:
                bad.append(f'{say}, and nothing takes the spark')
            elif x.get('kind') == 'brake' and all(item(q).startswith('coil diode') for q in right):
                bad.append(f'{say}, and with a plain diode the brake shuts late: it needs an arrester')
    return bad


def say_v(v):
    return ' and '.join(f'{x:g} V {k}' for x, k in sorted(v)) or 'nothing'


def check(T, only=None):
    """only: the sets to look at, all without it."""
    bad = []
    for r in T['table']:
        if r['role'] not in ROLES or r['role'] in ('takes', 'bears') and not num(r['volts_to']):
            bad.append(f'inputs/cell_supply.csv: the line of {r["part"]} {r["terminal"]} is not complete')
    for name, cells in T['sets'].items():
        if only is not None and name not in only:
            continue
        S = Set(name, cells, T['table'])
        for d, row in S.dev.items():
            say = lambda x: bad.append(f'{d if ": " in d else name + ": " + d}: {x}')
            if row['name'] in W.STATES or not num(row['volts']):
                continue
            rows = S.rows[d]
            if not rows:
                say(f'inputs/cell_supply.csv does not know what {key(row) or "a part without a name"} takes')
                continue
            for r in rows:
                here = [t for t in S.at[d] if fits(r['terminal'], t)]
                for t in here if r['role'] in ('takes', 'bears') else ():
                    for v, k in S.volts[S.node(d, t)]:
                        if not num(r['volts_from']) <= v <= num(r['volts_to']) or k not in r['current']:
                            say(f'{t} gets {v:g} V {k}, the part {r["role"]} {r["volts_from"]} to {r["volts_to"]} V {r["current"]}')  # fmt: skip
                if r['role'] == 'takes':
                    live = [t for t in here if S.volts[S.node(d, t)]]
                    if not live:
                        say(f'nothing feeds its terminal {r["terminal"]}')
                    for t in live:
                        v = S.volts[S.node(d, t)]
                        if r is next(x for x in rows if x['role'] == 'takes') and {x for x, _ in v} != {
                            num(row['volts'])
                        }:
                            say(f'{t} gets {say_v(v)}, the design wants {row["volts"]} V')
            known = '|'.join(f'(?:{r["terminal"]})' for r in rows) or 'x'
            for t in sorted(S.at[d]):
                v = S.volts[S.node(d, t)]
                if v and not re.fullmatch(known, t):
                    say(f'{t} is on {say_v(v)}, and its data sheet has no supply there')
        for n, v in S.volts.items():
            if len(v) > 1:
                bad.append(f'{name}: {say_v(v)} meet at {n[0]} {n[1]}')
        # what each supply has to give
        for d, t, most, L in given(S):
            if not L:
                bad.append(f'{d}: {t} feeds nothing')
            elif sum(L.values()) > most:
                bad.append(f'{d}: {sum(L.values()):.0f} W hang on it and it gives {most:g} W')
        # F206: what hangs directly on an output takes no more than that output gives
        for d, o, on in hung(S, T['outs']):
            for t, L in on.items():
                if sum(L.values()) > num(o['amps']) + 1e-9:
                    bad.append(f'{d}: output {t} gives {o["amps"]} A, and {" and ".join(e.split(": ")[-1] for e in L)} takes {sum(L.values()):g} A')  # fmt: skip
            all_ = sum(sum(L.values()) for L in on.values())
            if num(o['together']) and all_ > num(o['together']):
                bad.append(f'{d}: its outputs give {o["together"]} A together, and {all_:.2f} A hang on them')
        bad += sparks(S, T['outs'])
        # in a stop: every contactor of the pair alone has to do it
        for c in cells:
            if c == name:
                continue
            n = W.NUMBER[c]
            for k in (f'K{n}1', f'K{n}2'):
                dark = Set(name, cells, T['table'], shut=k)
                for d, row in dark.dev.items():
                    if row['cell'] != c or not num(row['volts']):
                        continue
                    r = next((r for r in dark.rows[d] if r['role'] == 'takes'), None)
                    live = [bool(dark.volts[dark.node(d, t)]) for t in dark.at[d] if r and fits(r['terminal'], t)]
                    if row.get('kind') in OFF and any(live):
                        bad.append(f'{d}: has power although {k} is open')
                    if row.get('kind') in ON and not all(live):
                        bad.append(f'{d}: goes dark in a stop, when {k} opens')
    # our own motors with a board: its program lets no more in than the relay and the wires were chosen for
    for r in T['drive']:
        for part in OWN.get(r['name'], ()):
            for s in T['sets'].values():
                for c, t in s.items():
                    for d in t['devices']:
                        if (
                            d['item'] == part
                            and any(w['to_device'] == d['name'] and w['to_terminal'] == 'P24' for w in t['wires'])
                            and num(r['i_in_mA']) / 1000 > num(d['amps']) + 1e-9
                        ):
                            bad.append(
                                f'{c}: the program {r["name"]} lets {num(r["i_in_mA"]) / 1000:g} A into {d["name"]}, the lists say {d["amps"]} A'
                            )
    # the fast drives: what the program tells them to take at most is what the supply was chosen for
    for r in T['can']:
        d = next((d for s in T['sets'].values() for d in s.get(r['cell'], {'devices': ()})['devices'] if d['name'] == r['device']), None)  # fmt: skip
        if not d:
            bad.append(f'{r["cell"]}: Control/cells/can.csv has a motor {r["device"]} that nobody knows')
        elif abs(num(r['supply_A']) * 48 - num(d['watts'])) > 1:
            bad.append(f'{r["cell"]}: {r["device"]} may take {num(r["supply_A"]) * 48:.0f} W, its supply was chosen for {d["watts"]} W')  # fmt: skip
    return list(dict.fromkeys(bad))


def given(S):
    """[(supply, terminal, W that it can give, {load: W})]"""
    out, seen = [], set()
    for d, rows in S.rows.items():
        for r in rows:
            if r['role'] == 'gives' and num(r['watts']):
                t = next((t for t in sorted(S.at[d]) if fits(r['terminal'], t)), None)
                L = S.loads(d, t) if t else {}
                seen |= set(L)
                out.append((d, r['terminal'], num(r['watts']), L))
    # coils of contactors, relays and locks hang on outputs of the safety controllers, which live on G0
    coils = {d: num(x['watts']) for d, x in S.dev.items() if d not in seen and (x.get('kind') == 'lock' or re.match(r'K\d\d$', d)) and num(x['watts'])}  # fmt: skip
    for d, _, _, L in out:
        if d == 'G0':
            L.update(coils)
    return [(d if ': ' in d else f'{S.name}: {d}', *x) for d, *x in out]


def plants():
    """[(what, change of the tables, a word that the message has to have)]"""
    L4, AX = W.SHARED, 'Electrical/AxisCabinet'

    def wires(T, c, **k):
        s = next(s for s, cells in T['sets'].items() if c in cells)
        return [w for w in T['sets'][s][c]['wires'] if all(re.fullmatch(v, w[x]) for x, v in k.items())]

    def put(c, find, **k):
        def f(T):
            hit = wires(T, c, **find)
            assert hit, (c, find)
            for w in hit:
                w.update(k)

        return f

    def dev(c, name, **k):
        return lambda T: next(d for t in T['sets'].values() if c in t for d in t[c]['devices'] if d['name'] == name).update(k)  # fmt: skip

    def lose(c, **find):
        def f(T):
            hit = wires(T, c, **find)
            assert hit, (c, find)
            t = next(t for t in T['sets'].values() if c in t)[c]
            t['wires'] = [w for w in t['wires'] if w not in hit]

        return f

    def more(c, *W_):
        def f(T):
            t = next(t for t in T['sets'].values() if c in t)[c]['wires']
            for a, x, b, y in W_:
                t.append(dict(t[0], from_device=a, from_terminal=x, to_device=b, to_terminal=y, mm2='0.75'))

        return f

    def blower(T):
        w = wires(T, 'Mill', from_device='Work light', from_terminal='-')[0]
        put('Mill', dict(from_device='Cabinet fan', from_terminal='-'), to_device=w['to_device'], to_terminal=w['to_terminal'])(T)  # fmt: skip

    def turned(T):
        d = 'Turret lock diode'
        for find, end in (
            (dict(to_device=d), dict(to_terminal='-')),
            (dict(from_device=d), dict(from_terminal='band')),
        ):
            put('Lathe', find, **end)(T)

    def straight(T):
        lose('Motors', from_device='Wire brake drive|Wire brake')(T)
        put('Motors', dict(from_device='M2', from_terminal='3 .*|3'), to_device='Wire brake', to_terminal='+')(T)

    out48 = dict(from_device='G3', from_terminal=r'\+V')
    return [
        ('F204: the motors of the lathe hang on the supply of 24 V', put('Lathe', out48, from_device='G2'), '24 V'),
        ('and its supply of 48 V feeds nothing', put('Lathe', out48, from_device='G2'), 'feeds nothing'),
        ('F203: the temperature controllers of 230 V on 24 V', put('Motors', dict(from_device='F4', from_terminal='1'), from_device='F1'), '24 V'),  # fmt: skip
        ('F203: 24 V at a USB-CAN adapter', more('Mill', ('F1', '2', 'M1', '+')), 'no supply there'),
        ('a supply without a load', lose('Mill', from_device='G5', from_terminal=r'\+V'), 'feeds nothing'),
        ('48 V on a valve', put('Mill', dict(to_device='Air vent', to_terminal=r'\+'), from_device='F3', from_terminal='1'), '48 V'),  # fmt: skip
        ('24 V on a load cell of 5 V', put('Motors', dict(from_device='5 V converter', from_terminal=r'out \+'), from_device='F1', from_terminal='2'), '24 V'),  # fmt: skip
        ('5 V on the shake sensor of 3.3 V', put('Gauge', dict(from_device='M3', to_device='Shake sensor', to_terminal='3.3 V'), from_terminal='3 X7.1 +5V'), '5 V'),  # fmt: skip
        ('24 V on a glass scale', put('Lathe', dict(to_device='Glass scale', to_terminal='5 V'), from_device='XsensorsC', from_terminal='1.2'), '24 V'),  # fmt: skip
        ('24 V on a small actuator of 12 V', put('Motors', dict(to_device='Stacker lift', to_terminal=r'\+'), from_device='F1', from_terminal='3'), '24 V'),  # fmt: skip
        ('230 V on the stack light', put('Gauge', dict(to_device='Stack light', to_terminal=r'\+'), from_device='FB41', from_terminal='2'), '230 V'),  # fmt: skip
        ('24 V at the computer of 12 V', put(L4, dict(to_device='PC4', to_terminal=r'.*12 V \+'), from_device='F0', from_terminal='2'), '24 V'),  # fmt: skip
        ('24 V and 48 V joined', more('Gauge', ('F3', '1', 'F1', '1')), 'meet'),
        ('heaters fed from the side that stays on in a stop', put('Motors', dict(to_device='FB14', to_terminal='1'), from_device='FB11'), 'is open'),  # fmt: skip
        ('motors around one contactor', more('Lathe', ('K31', '1/L1', 'K31', '2/T1')), 'K31 is open'),
        ('brakes and valves on the supply that stays on', put('Gauge', dict(from_device='G2', from_terminal=r'\+V'), from_device='G1'), 'is open'),  # fmt: skip
        ('brakes of our own drive on the side that stays on', put('Axis', dict(to_terminal='SUPPLY 2'), from_device='F1', from_terminal='1'), 'is open'),  # fmt: skip
        ('the temperature controllers go dark in a stop', put('Motors', dict(to_device='F4', from_device='FB11', from_terminal='2'), from_device='FB12'), 'goes dark'),  # fmt: skip
        ('the modules go dark in a stop', put('Mill', dict(to_device='F1', to_terminal='bar'), from_device='G2'), 'goes dark'),
        ('a pump that is too much for its supply', dev('Mill', 'Water pump', watts='190'), 'hang on it'),
        ('two motors more than the supply of the lathe gives', dev('Lathe', 'Work motor', watts='1400'), 'hang on it'),
        ('the program lets the wheel take more than its share', lambda T: T['can'][1].update(supply_A='29'), 'was chosen for'),  # fmt: skip
        ('a supply of 24 V bought in place of 48 V', dev('Gauge', 'G3', part_number='NDR-240-24'), '24 V'),
('the type for 24 V in place of the one for 230 V', lambda T: next(d for d in T['sets'][L4]['Motors']['devices'] if d['part_number'] == 'TK4S-T4RN').update(part_number='TK4S-T2RN'), '230 V'),
        ('a part that nobody has looked up', dev('Lathe', 'Seal air', part_number='V114-6G'), 'does not know'),
        ('a fast drive without its supply', lose('Mill', to_device='U4', to_terminal=r'DC\+'), 'nothing feeds'),
        ('a sensor of the lift without its supply', lose('Lift', to_device='Axis lift gap switch', to_terminal=r'\+'), 'nothing feeds'),  # fmt: skip
        ('the new motor of the axis cell on 24 V', put('Axis', dict(from_device='G3', from_terminal=r'\+V'), from_device='G2'), '24 V'),  # fmt: skip
        ('one motor of the bridge of the long mill on 24 V', put('LongMill', dict(to_device='U2', to_terminal='SUPPLY 3'), from_device='F2', from_terminal='1'), '24 V'),  # fmt: skip
        ('the spindle of the long mill without its supply', lose('LongMill', to_device='U3', to_terminal=r'DC\+'), 'nothing feeds'),
        ('48 V on the lock of a door of the long mill', put('LongMill', dict(to_device='Door 1 lock', to_terminal='E1'), from_device='F3', from_terminal='1'), '48 V'),  # fmt: skip
        ('a lamp of 0.8 A on an output of 0.5 A', dev('Mill', 'Work light', amps='0.8'), 'takes 0.8 A'),
        ('F206: the wire brake on the analog output, as it was drawn', straight, 'output 3 gives 0.02 A'),  # fmt: skip
        ('every output of a module has 0.5 A', lambda T: [d.update(amps='0.5') for d in T['sets'][L4]['Lathe']['devices'] if d['name'] in ('Stack light', 'Work light', 'Seal air')], 'together'),  # fmt: skip
        ('the fuse of the cutter does not reach its relay', lose('Gauge', to_device='KM', to_terminal='COM1'), 'nothing feeds'),
        ('the relay of the cutter gets its 24 V from the side that stays on in a stop', put('Gauge', dict(to_device='KM', to_terminal='COM1'), from_device='F1', from_terminal='1'), 'is open'),
        ('the board of the cutter lets more in than its relay carries', lambda T: next(r for r in T['drive'] if r['name'] == 'm36_wire').update(i_in_mA='2400'), 'lets 2.4 A'),
        ('the turret lock on a relay with a coil of 3 A', dev('Lathe', 'Turret lock', amps='3'), 'takes 3 A'),
        ('a motor brake of 1 A on our own drive', dev('Axis', 'Tray motor 1 brake', amps='1'), 'takes 1 A'),
        ('F210: the magnet of the stacker without its diode', lose('Motors', to_device='Stacker magnet diode'), 'nothing takes the spark'),
        ('the diode of the turret lock turned round', turned, 'short circuit'),
        ('a brake of a motor without its arrester', lose('Mill', from_device='Z motor brake arrester'), 'nothing takes the spark'),
        ('a plain diode at a brake', dev('Gauge', 'Z motor brake arrester', item='coil diode 3 A'), 'shuts late'),
        ('a fan on the output of a module', blower, 'Cabinet fan takes'),
        ('the computer of the second cabinet on 24 V', put(AX, dict(to_device='PC5', to_terminal=r'.*12 V \+'), from_device='F0', from_terminal='2'), '24 V'),  # fmt: skip
    ]


def test(T, base):
    seen, P = 0, plants()
    for name, change, word in P:
        X = copy.deepcopy(T)
        change(X)
        new = [b for b in check(X, [n for n in X['sets'] if X['sets'][n] != T['sets'][n]]) if b not in base and word in b]  # fmt: skip
        seen += bool(new)
        print(f'{name}:', new[0] if new else 'NOT NOTICED')
    print(f'{seen} of {len(P)} planted mistakes noticed')
    return seen < len(P)


def main():
    T = load()
    bad = check(T)
    if '--test' in sys.argv:
        return test(T, bad)
    if '--list' in sys.argv:
        for name, cells in T['sets'].items():
            S = Set(name, cells, T['table'])
            for d, o, on in hung(S, T['outs']):
                L = {t: q for t, q in on.items() if q}
                if L:
                    print(f'{d}: {sum(sum(q.values()) for q in L.values()):.2f} A,', ', '.join(f'{t} of {o["amps"]} A: {" and ".join(f"{e.split(": ")[-1]} {a:g}" for e, a in q.items())}' for t, q in L.items()))  # fmt: skip
            for d, t, most, L in given(S):
                big = sorted(L.items(), key=lambda x: -x[1])[:4]
                print(f'{d} {t}: {sum(L.values()):.0f} of {most:g} W, {len(L)} loads:'.replace('\\', ''), ', '.join(f'{n.split(": ")[-1]} {w:.0f}' for n, w in big))  # fmt: skip
        return 0
    for b in bad:
        print(b)
    for r in T['table']:
        if r['state'] == 'ask':
            print(f'open question: {r["part"]}, {r["source"]}')
    for r in T['outs']:
        if r['state'] == 'ask':
            print(f'open question: {r["part"]}, {r["source"]}')
    n = sum(len(t['devices']) for cells in T['sets'].values() for t in cells.values())
    print(
        f'{n} devices, {len(T["table"])} lines of data sheets, {len(T["outs"])} kinds of outputs and their loads, mistakes {len(bad)}'
    )
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
