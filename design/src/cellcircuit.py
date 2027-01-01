"""Every wire of the four cells except the logic of the safety circuit: mains, supplies, fuses, drives, motors, sensors, valves, network and earth.

A wire is a row with two named ends. Inside a cabinet it is a single wire with a colour. Between two places it is a core of a cable. Lengths come from the shapes of the cells.
Terminal names of the CL57E-4A as in cabinets.py, of the D4 from electronics/D4/README.md. Terminals of parts without a data sheet have plain names: +, -, out.
"""

import collections as C
import csv
import math
import pathlib
import re
import sys

import celldevices
import cellducts
import cellsets
from electrical_sizes import AMP, FUSES, RHO

BK, BL, PE, DC, DZ = 'black', 'light blue', 'green-yellow', 'blue', 'white-blue'
HOME = 2.5  # mm2 behind a breaker of 16 A or more. The table of the line allows 1.5 just so, the usual rule is 2.5
SMALL = 0.34  # mm2 of a sensor cable
PIN = {1: (1, 7), 2: (2, 8), 3: (15, 21), 4: (16, 22)}  # inputs and outputs of the CL57E-4A for motor 1 to 4
BREAKER = {'supply 24 V 120 W': 'C10', 'supply 24 V 240 W': 'C10', 'supply 24 V 480 W': 'C10', 'supply 48 V 500 W': 'C10', 'supply 48 V 1000 W': 'C16', 'supply 48 V 1500 W': 'C16'}  # fmt: skip
EFF = {24: 0.90, 48: 0.95}  # NDR and UHP, Mean Well data sheets, rounded down
METAL = re.compile(
    r'Housing (front|roof|left|right|back|sill)|Door rail|Suction (case|outlet)|Roof|Cabinet door|Air tank|Chip bin|Cabinet foot|Drawer front|Back channel|Riser( \d+)?|Smoke duct'
)  # sheets that come off, and loose metal
num = lambda x: float(x) if x not in ('', None) else 0.0
# the input board is our own card, and its folder says which wire goes into which of its terminals
with open(pathlib.Path(__file__).resolve().parents[2] / 'electronics/C1/gauge/wiring.csv', encoding='utf-8') as f:
    BOARD = [r for r in csv.DictReader(f)]


def on_board(cable, wire):
    """Terminal of the input board with the words printed beside it."""
    r = next(r for r in BOARD if (r['cable'], r['wire']) == (cable, wire))
    return f"{r['terminal']} {r['printed'].split(', ')[-1]}"


PLUG = 0.5  # mm2, the thickest wire for the contacts of our own drive D4: Molex 43030-0001
BEHIND = {  # what hangs behind both contactors without an output of its own
    'Air vent': 'open while both contactors are in, vents in a stop',
    'Turntable enable': 'tells the table that it may turn its motor, off in a stop',
}


def area(amps, length, volts, drop, fuse=0.0):
    """Smallest wire that carries the current with a margin of a quarter, keeps the drop and stands its fuse."""
    return next(a for a, i in AMP.items() if i >= max(1.25 * amps, fuse) and 2 * length * RHO * amps / a <= drop * volts)  # fmt: skip


def fuse_for(amps):
    return next(f for f in (*FUSES, 15.0, 20.0) if f >= max(1.25 * amps, 2.0))  # the line has nothing above 10 A


class Plan:
    """The wires of one cell. home: {device: place}, place is the cells cabinet, 'cabinet' of the cell, or a point (x, y, z)."""

    def __init__(s, cell, no, home, setting, set_=cellsets.CELLS):
        s.cell, s.no, s.home, s.set, s.team = cell, no, home, setting, set_
        s.big = set_.cabinet  # name of the cabinet that the cells of a set share
        s.feed_mm2 = 6 if set_.line else 2.5
        s.port, s.computer = 'A20', set_.computer  # the port is the one for RS485
        if set_.host != set_.cabinet:  # they stand in the cabinet of another set
            s.port, s.computer = f'{set_.host} A20', f'{set_.host} {set_.computer}'
            home |= {k: set_.here([setting(set_.host, f'cabinet_{x}') for x in 'xyz']) for k in (s.port, s.computer)}
        s.W, s.fuses, s.circuits, s.comb, s.count = [], [], [], {}, C.Counter()
        s.dev = {d['name']: d for d in cell.devices}
        s.ducts = cellducts.read(cell) if hasattr(cell, 'box') else None
        s.chains = cellducts.chains(cell) if hasattr(cell, 'box') else None
        s.cab = next((cell.at[n] for n in ('Cell cabinet', 'Cabinet', 'Control box') if n in cell.at), None)
        s.cf = set_.here([setting(set_.key, f'cabinet_{k}') for k in 'xyz'])
        s.pc = set_.here([setting('*', f'power_{k}') for k in 'xyz'])

    # places and lengths
    def place(s, d):
        if d in s.home:
            return s.home[d]
        if d.startswith('power '):
            return 'power cabinet'
        if re.match(r'(K\d\d|A1\d|XA|X0C|X24A|X24B|XP|R\d|FB|G0|G12|PC\d|H4|N4|A20|SW)', d):
            return s.big
        raise KeyError(f'{s.cell.name}: where is {d}?')

    def point(s, p):
        return {s.big: s.cf, 'cabinet': s.cab, 'power cabinet': s.pc}.get(p, p)

    def length(s, a, b):
        carried = s.carried(a, b)
        a, b = s.place(a), s.place(b)
        if a == b and isinstance(a, str):
            return 0.8 if a == s.big else 0.5  # over the ducts of one cabinet, usual value
        if a in (s.big, 'power cabinet'):
            a, b = b, a
            carried = carried and (not carried[0], carried[1])
        far = b in (s.big, 'power cabinet')
        p, q = s.point(a), s.point(b)
        if carried:
            way = s.chains.way(*((q, p) if carried[0] else (p, q)), carried[1]) / 1000
        else:
            way = (s.ducts.way(q, p, far) if s.ducts else cellducts.apart(p, q)) / 1000
        return round(way * 1.1 + (1.5 if far else 0.6), 1)

    def carried(s, a, b):
        """(the first of the two ends is the one that moves, its group) or None."""
        if not s.chains:
            return None
        g = [s.chains.carried(d, s.dev[d]['near'] if d in s.dev else '') for d in (a, b)]
        moves = [k != 'base' for k in g]
        return None if moves[0] == moves[1] else (moves[0], g[0] if moves[0] else g[1])

    def w(s, a, b, colour, use, mm2=0.5, volts=24, amps=0.0, cable='', safety='no'):
        """a, b: (device, terminal). A cable gets the name of its device unless one is given."""
        same = s.place(a[0]) == s.place(b[0]) and isinstance(s.place(a[0]), str)
        L = s.length(a[0], b[0])
        if same:
            cable = ''
        elif not cable:
            far = b[0] if isinstance(s.place(b[0]), tuple) else a[0]
            cable = 'W ' + far
        if cable:
            s.count[cable] += 1
            colour = f'core {s.count[cable]}' if colour != PE else PE
        s.W.append(
            dict(
                from_device=a[0],
                from_terminal=str(a[1]),
                to_device=b[0],
                to_terminal=str(b[1]),
                cable=cable or 'cabinet',
                colour=colour,
                mm2=mm2,
                length_m=L,
                volts=volts,
                amps=round(amps, 2),
                drop_pct=round(100 * 2 * L * RHO * amps / mm2 / volts, 2) if amps and volts else '',
                safety=safety,
                use=use,
            )
        )

    def earth(s, d, t='PE', mm2=2.5):
        p = s.place(d)
        bar = 'PEC' if p == s.big else 'PE'
        s.count['bar ' + bar] += 1
        s.w((d, t), (bar, s.count['bar ' + bar]), PE, 'earth', mm2, 0, cable='WPE ' + d if isinstance(p, tuple) else '')

    # 24 V
    def tooth(s, name, where):
        """Next free clamping point of a comb of terminals. Each terminal takes two wires. A comb in the cells cabinet has a C behind its name."""
        k = name + ('C' if where == s.big else '')
        s.home.setdefault(k, where)
        s.count[k] += 1
        n = s.count[k]
        return k, f'{(n + 1) // 2}.{2 - n % 2}'

    def feed(s, name, side, loads, to=None):
        """A fuse of its own. loads: A. side: on (stays on) or off (goes off in a stop) or 48. Returns the fuse terminal."""
        block, supply = {'on': ('F1', s.g_on), 'off': ('F2', s.g_off), '48': ('F3', s.g_48)}[side]
        n = sum(f['block'] == block for f in s.fuses) + 1
        if n == 1:  # the terminals of a block are joined by a bar
            v = 48 if side == '48' else 24
            total = sum(num(d['watts']) for d in s.cell.devices if d['name'] == supply) / v
            if side == '48':
                total = min(total, 21.0)
            m = max(area(total, s.length(supply, block), v, 0.03), 4.0 if v == 48 else 2.5)
            z = (block, 'zero bar') if v == 48 else s.tooth('X0', s.place(block))
            s.w((supply, '+V'), (block, 'bar'), BK if v == 48 else DC, f'{v} V of {supply}', m, v, total, cable=f'W {supply} out')  # fmt: skip
            s.w((supply, '-V'), z, BK if v == 48 else DZ, f'zero of {supply}', m, v, total, cable=f'W {supply} out')
        a = fuse_for(loads)
        s.fuses.append(dict(fuse=f'{block}:{n}', block=block, kind='blade fuse', amps=a, load_A=round(loads, 2), feeds=name, supply=supply))  # fmt: skip
        return (block, n), a

    def plus(s, group, where):
        """Plus terminal of a group of small loads. The first use of a group brings its fuse and its feed."""
        side, loads = s.groups[group]
        k = ('X' + group, where)
        if k not in s.comb:
            if group not in s.fused:
                s.fused[group] = s.feed(f'{group} ({"stay on" if side == "on" else "off in a stop"})', side, loads)
            f, a = s.fused[group]
            m = max(area(loads, s.length(f[0], 'PEC' if where == s.big else 'PE'), 24, 0.03, a), 0.75)
            s.comb[k] = m
            s.w(f, s.tooth('X' + group, where), DC, f'24 V for {group}', m, 24, loads, cable=f'W X{group}')
            if where != s.place(f[0]):
                s.w(s.tooth('X0', s.place(f[0])), s.tooth('X0', where), DZ, f'zero for {group}', m, 24, loads, cable=f'W X{group}')  # fmt: skip
        return s.tooth('X' + group, where)

    def sig(s, dev, term, end, use, amps=0.02, cable=''):
        """A signal from a device in the field to a module, over the strip X1 of the cabinet where the module sits."""
        where = s.place(end[0])
        if s.place(dev) == where:
            return s.w((dev, term), end, DC, use, 0.5, 24, amps)
        s.count['X1' + where] += 1
        t = ('X1' + ('C' if where == s.big else ''), s.count['X1' + where])
        s.home.setdefault(t[0], where)
        s.w((dev, term), t, '', use, SMALL, 24, amps, cable=cable)
        s.w(t, end, DC, use, 0.5, 24, amps)


HOT_MA = 0.25  # mA of leakage of a temperature controller with double insulation. Assumption, the most that IEC 61010-1 would let a person feel is 0.5


def controllers(p, f, hot, amps):
    """230 V for the temperature controllers, from the breaker of the supply that stays on in a stop: they go on showing the temperature, and only the heaters go off.
    f: that breaker. The fuse stands before the cable to the cell. The controllers have double insulation and no terminal for earth, so the third core goes from bar to bar.
    """
    say = 'temperature controllers, live with the stop pressed'
    p.w((f, '2'), ('F4', 'bar'), BK, say, 1.5, 230, amps)
    p.w((f, "N'"), ('F4', 'zero 1'), BL, say, 1.5, 230, amps)
    p.fuses.append(dict(fuse='F4:1', block='F4', kind='glass fuse 5 x 20 mm, slow', amps=1.0, load_A=round(amps, 2), feeds=say, supply=f))  # fmt: skip
    a, b = ('F4', '1'), ('F4', 'zero 1')
    for d in hot:
        p.w(a, (d['name'], 'L'), BK, say, 1.0, 230, amps, cable='W controllers')
        p.w(b, (d['name'], 'N'), BL, say, 1.0, 230, amps, cable='W controllers')
        a, b = (d['name'], 'L'), (d['name'], 'N')
    if p.place('PE') != p.big:
        p.count['bar PEC'] += 1
        p.count['bar PE'] += 1
        p.w(('PEC', p.count['bar PEC']), ('PE', p.count['bar PE']), PE, say, 1.0, 0, cable='W controllers')


def mains(p):
    """Breakers, residual current device, contactors and supplies of one cell, all in the cells cabinet."""
    n, c = p.no, p.cell.name
    G = [d for d in p.cell.devices if d['kind'] == 'supply' and num(d['volts']) == 230]
    servo = [d for d in p.cell.devices if d['kind'] == 'drive' and 'servo' in d['item']]
    ka, kb = f'K{n}1', f'K{n}2'
    load = lambda d: num(d['watts']) / EFF[24 if '24 V' in d['item'] else 48] / 230
    full = lambda d: float(re.search(r'(\d+) W', d['item'])[1]) / EFF[24 if '24 V' in d['item'] else 48] / 230
    rows = []
    for d in G:
        off = d['feeds'] not in celldevices.STAYS
        rows.append(dict(name=d['name'], to=d['name'], load=load(d), full=full(d), off=off, what=d['signal'], breaker=BREAKER[d['item']], leak=0.75 if '48' in d['item'] else 1.0, terms=('L', 'N')))  # fmt: skip
    hot = [
        d for d in p.cell.devices if d['item'] == 'TC1'
    ]  # temperature controllers live on the mains that a stop leaves on
    hot_A = sum(num(d['watts']) for d in hot) / 230
    if hot:
        r = next(r for r in rows if r['name'] == p.g_on)
        r.update(load=r['load'] + hot_A, full=r['full'] + hot_A, leak=r['leak'] + HOT_MA * len(hot), what=f'{r["what"]}. Also {len(hot)} temperature controllers over the fuse F4')  # fmt: skip
    for d in servo:
        m = next(x for x in p.cell.devices if x['kind'] == 'motor' and x['driven_by'].startswith(d['name'] + ' '))
        a = num(m['watts']) / 0.8 / 230
        rows.append(dict(name=d['name'], to=d['name'], load=a, full=num(m['amps']), off=True, what=f'servo drive of {m["name"]}', breaker='C16', leak=3.5, terms=('L1', 'L3')))  # fmt: skip
    total = sum(r['full'] for r in rows)
    main = next(f'C{a}' for a in (16, 20, 25) if a >= 1.15 * total)
    m = max(HOME, area(total, 1, 230, 0.03, float(main[1:])))
    p.w(('XP', f'L of {c}'), (f'FB{n}0', '1'), BK, f'feed of the {c} cell', p.feed_mm2, 230, total)
    p.w(('XP', 'N'), (f'FB{n}0', 'N'), BL, f'feed of the {c} cell', p.feed_mm2, 230, total)
    p.w((f'FB{n}0', '2'), (f'R{n}', '1'), BK, 'to the residual current device', m, 230, total)
    p.w((f'FB{n}0', "N'"), (f'R{n}', 'N'), BL, 'to the residual current device', m, 230, total)
    stop = sum(r['full'] for r in rows if r['off'])
    p.w((f'R{n}', '2'), (ka, '1/L1'), BK, 'to everything that a stop switches off', m, 230, stop)
    p.w((f'R{n}', "N'"), (ka, '3/L2'), BL, 'to everything that a stop switches off', m, 230, stop)
    p.w((ka, '2/T1'), (kb, '1/L1'), BK, 'both contactors in series', m, 230, stop)
    p.w((ka, '4/T2'), (kb, '3/L2'), BL, 'both contactors in series', m, 230, stop)
    last = {False: ((f'R{n}', '2'), (f'R{n}', "N'")), True: ((kb, '2/T1'), (kb, '4/T2'))}
    i = 0
    for r in rows:
        i += 1
        f = f'FB{n}{i}'
        a, b = last[r['off']]
        heat = r['name'] == celldevices.supply(p.cell.devices, 48, 'heaters')
        p.w(a, (f, '1'), BK, 'comb bar', m, 230, stop if r['off'] else r['full'])
        p.w(b, (f, 'N'), BL, 'comb bar', m, 230, stop if r['off'] else r['full'])
        last[r['off']] = ((f, '1'), (f, 'N'))
        a, b = (f, '2'), (f, "N'")
        q = max(
            1.5 if r['breaker'] == 'C10' else HOME,
            area(r['full'], p.length(f, r['to']), 230, 0.025, float(r['breaker'][1:])),
        )
        cable = f'W {r["to"]}'
        if heat:
            for k in ('Heater contactor 1', 'Heater contactor 2'):
                p.w(a, (k, '1/L1'), BK, 'mains of the heater supply', 2.5, 230, r['full'])
                p.w(b, (k, '3/L2'), BL, 'mains of the heater supply', 2.5, 230, r['full'])
                a, b = (k, '2/T1'), (k, '4/T2')
        p.w(a, (r['to'], r['terms'][0]), BK, f'mains of {r["to"]}', q, 230, r['full'], cable=cable)
        p.w(b, (r['to'], r['terms'][1]), BL, f'mains of {r["to"]}', q, 230, r['full'], cable=cable)
        if p.place(r['to']) == p.big:
            p.earth(r['to'], 'PE', q)
        else:
            p.w(('PEC', f'{r["to"]}'), (r['to'], 'PE'), PE, f'mains of {r["to"]}', q, 0, cable=cable)
        if hot and r['name'] == p.g_on:
            controllers(p, f, hot, hot_A)
        p.circuits.append(circuit(p, f, r['to'], r['what'], r['load'], r['full'], r['leak'], r['breaker'], f'R{n}', f'{ka} and {kb} in series' + (', then both heater contactors' if heat else '') if r['off'] else 'none, stays on in a stop', q, p.length(f, r['to'])))  # fmt: skip
    p.main = (f'FB{n}0', main, total)
    for c_ in p.circuits:
        c_['behind'] = f'FB{n}0 {main}'
    laser = p.dev.get('Laser source')
    if laser:
        k3, k4, a = f'K{n}3', f'K{n}4', num(laser['amps'])
        p.w(('XP', 'L of the laser'), ('FB50', '1'), BK, 'laser', 6, 230, a)
        p.w(('XP', 'N'), ('FB50', 'N'), BL, 'laser', 6, 230, a)
        way = [('FB50', '2', "N'"), ('R5', '1', 'N'), ('R5', '2', "N'"), (k3, '1/L1', '3/L2'), (k3, '2/T1', '4/T2'), (k4, '1/L1', '3/L2'), (k4, '2/T1', '4/T2'), ('Laser isolator', '1', '3')]  # fmt: skip
        q = max(HOME, area(a, p.length(k4, 'Laser isolator'), 230, 0.025, 16))
        for (d, x, y), (e, u, v) in zip(way[::2], way[1::2]):
            safe = 'yes' if d.startswith('K') else 'no'
            p.w((d, x), (e, u), BK, 'mains of the laser source', q, 230, a, cable='W laser')
            p.w((d, y), (e, v), BL, 'mains of the laser source', q, 230, a, cable='W laser')
        p.w(('PEC', 'laser'), ('Laser isolator', 'PE'), PE, 'mains of the laser source', q, 0, cable='W laser')
        for x, y, col in (('2', 'L', BK), ('4', 'N', BL), ('PE', 'PE', PE)):
            p.w(('Laser isolator', x), ('Laser source', y), col, 'mains of the laser source', q, 230 if col != PE else 0, a if col != PE else 0, cable='W laser 2')  # fmt: skip
        if (
            'Laser lamp' in p.dev
        ):  # behind the contactors and before the isolator: lit whenever the source could have mains
            p.w((k4, '2/T1'), ('Laser lamp', '1'), BK, 'lamp: the laser has mains', 1.5, 230, 0.01)
            p.w((k4, '4/T2'), ('Laser lamp', '2'), BL, 'lamp: the laser has mains', 1.5, 230, 0.01)
        # mains at the light that the program sets, in proportion to the full light. Assumption: the maker gives only the full figure
        q_ = {r['name'] if 'name' in r else r['what']: r['value'] for r in celldevices.rd('Motors/inputs/process.csv')}
        W = num(q_['laser_mains_W']) * num(q_['laser_W']) / float(re.search(r'(\d+) W', laser['item'])[1]) / 230
        p.circuits.append(circuit(p, 'FB50', 'Laser source', 'fibre laser. The program and a resistor hold it at 300 W of light', W, a, 3.5, 'C16', 'R5', f'{k3} and {k4} in series, then a lockable isolator', q, p.length(k4, 'Laser isolator') + p.length('Laser isolator', 'Laser source')))  # fmt: skip


def circuit(p, name, to, what, load, full, leak, breaker, rcd, switched, mm2, length):
    return dict(
        circuit=name,
        cell=p.cell.name,
        feeds=to,
        what=what,
        load_A=round(load, 2),
        full_A=round(full, 2),
        leakage_mA=leak,
        breaker=breaker,
        behind='',
        residual_device=rcd,
        contactors=switched,
        cable_mm2=mm2,
        length_m=round(length, 1),
        drop_pct=round(100 * 2 * length * RHO * full / mm2 / 230, 2),
        phase='',
    )


def drives(p):
    """48 V, step motors, encoders, brakes, home switches and the fast drives."""
    D = p.cell.devices
    boards = 0
    for u in [d for d in D if d['kind'] == 'drive' and re.fullmatch(r'U\d+', d['name'])]:
        n, kind = u['name'], u['item']
        mine = [d for d in D if d['driven_by'].startswith((n + '.', n + ' ')) and d['kind'] == 'motor']
        where = p.place(n)
        if kind in ('CL57E-4A', 'D4'):
            amps, D4 = sum(num(m['watts']) for m in mine) / 48, kind == 'D4'
            most = 4.0 if D4 else 5.0  # A, four motors that speed up together
            f, a = p.feed(f'48 V of {n}', '48', max(amps, most))
            if D4:  # its contacts take 0.5 mm2, so 48 V and zero come on two each. One alone still stands the fuse
                for x, y in ((3, 6), (4, 7)):
                    p.w(f, (n, f'SUPPLY {x}'), BK, f'48 V of {n}', PLUG, 48, most / 2, cable=f'W48 {n}')
                    p.w((f[0], f'zero {f[1]}'), (n, f'SUPPLY {y}'), BK, f'48 V of {n}, zero', PLUG, 48, most / 2, cable=f'W48 {n}')  # fmt: skip
            else:
                q = area(most, p.length(f[0], n), 48, 0.04, a)
                p.w(f, (n, 'VDC'), BK, f'48 V of {n}', q, 48, most, cable=f'W48 {n}')
                p.w((f[0], f'zero {f[1]}'), (n, 'GND'), BK, f'48 V of {n}, zero', q, 48, most, cable=f'W48 {n}')
            p.earth(n, 'housing')
            if kind == 'CL57E-4A':
                p.w((n, '13 DICOM'), p.tooth('X0', where), DZ, 'inputs see 24 V as on', 1.0, cable=f'W24 {n}')
                p.w((n, '11 DOCOM'), p.tooth('X0', where), DZ, 'zero of the brake outputs', 1.0, cable=f'W24 {n}')
            else:
                p.w(p.plus('drives', where), (n, 'SUPPLY 5'), DC, 'electronics of the drive, stays on', PLUG, 24, 0.15)
                p.w(p.plus('brakes', where), (n, 'SUPPLY 2'), DC, 'brakes and home switches, off in a stop', PLUG, 24, 0.3)  # fmt: skip
                p.w((n, 'SUPPLY 8'), p.tooth('X0', where), DZ, 'zero of 24 V', PLUG, 24, 0.45)
            for m in mine:
                axis_wires(p, n, kind, int(m['driven_by'][len(n) + 1]), m)
        elif 'servo' in kind:
            m = mine[0]
            for x in ('U', 'V', 'W', 'PE'):
                p.w((n, x), (m['name'], x), PE if x == 'PE' else '', f'motor cable of {m["name"]}', 0.75, 0 if x == 'PE' else 230, 0 if x == 'PE' else num(m['amps']), cable=f'WM {m["name"]}')  # fmt: skip
            p.w((n, 'CN2'), (m['name'], 'encoder plug'), 'cable', f'encoder cable of {m["name"]}', 'cable', cable=f'WE {m["name"]}')  # fmt: skip
        else:  # ODrive: a fast motor on its own supply, or on the one of the axes
            m = mine[0]
            a = num(m['watts']) / 48
            own = celldevices.supply(D, 48, m['name'])
            if own:
                limit = 1.15 * float(re.search(r'(\d+) W', p.dev[own]['item'])[1]) / 48
                plus, zero, say = (own, '+V'), (own, '-V'), f', the supply limits it to {limit:.0f} A'
            else:  # it shares the supply of the axes: a fuse of its own, because that supply gives more than its wire carries
                (f, i), limit = p.feed(f'48 V of {n}', '48', a)
                plus, zero, say = (f, i), (f, f'zero {i}'), ''
            q = area(a, p.length(plus[0], n), 48, 0.04, limit)
            p.w(plus, (n, 'DC+'), BK, f'48 V of {n}{say}', q, 48, a, cable=f'W48 {n}')
            p.w(zero, (n, 'DC-'), BK, f'48 V of {n}, zero', q, 48, a, cable=f'W48 {n}')
            q = area(num(m['amps']), p.length(n, m['name']), 48, 0.05)
            for x in 'ABC':
                p.w((n, 'motor ' + x), (m['name'], x), '', f'motor cable of {m["name"]}, screened', q, 48, num(m['amps']), cable=f'WM {m["name"]}')  # fmt: skip
            enc = [d for d in D if d['signal'] == 'angle to the drive' and d['near'].split()[0] == m['near'].split()[0]]
            for d in enc[:1]:
                for x in ('5 V', '0 V', 'CS', 'SCK', 'MISO', 'MOSI'):
                    p.w((n, 'encoder ' + x), (d['name'], x), '', f'angle of {m["name"]}', 0.14, 5, 0.05, cable=f'WE {d["name"]}')  # fmt: skip
            for d in [d for d in D if d['item'] == 'brake resistor of an ODrive' and mine[0]['name'].split()[0] in ('Spindle',)]:  # fmt: skip
                for x in 'RS':
                    p.w((n, 'brake ' + x), (d['name'], x), BK, 'brake resistor, 25 A for a moment', 2.5, 48, 0.4)
    for d in D:
        if d['item'] == 'own' or (d['kind'] == 'other' and d['name'] == 'Spring contacts'):
            motor = next((m for m in D if m['name'] == 'Motor under test'), None)
            if motor:
                for x in ('A+', 'A-', 'B+', 'B-'):
                    p.w((motor['name'], x), (d['name'], x), '', 'the new motor in its nest, over the relays of the leak test', 0.75, 48, 1.4)  # fmt: skip


def axis_wires(p, n, kind, k, m):
    name, where, D4 = m['name'], p.place(n), kind == 'D4'
    if (
        name == 'Motor under test'
    ):  # no motor of its own: the drive goes to the relay that joins it to the spring contacts
        for x in ('A+', 'A-', 'B+', 'B-'):
            p.w(
                (n, f'MOTOR {k} {x}'),
                (name, x),
                BK,
                'to the motor that is tested',
                PLUG if D4 else 0.75,
                48,
                1.4,
                cable='W test',
            )
        return
    amps = num(m['amps'])
    q = area(amps, p.length(n, name), 48, 0.05)
    q = max(q, PLUG if D4 else 0.75)
    for x in ('A+', 'A-', 'B+', 'B-'):
        p.w((n, f'MOTOR {k} {x}'), (name, x), '', f'motor cable of {name}, screened', q, 48, amps, cable=f'WM {name}')
    for x in ('5 V', '0 V', 'A+', 'A-', 'B+', 'B-'):
        p.w((n, f'ENC {k} {x}'), (name + ' encoder', x), '', f'encoder of {name}', 0.14, 5, 0.06, cable=f'WE {name}')
    if name + ' brake' in p.dev:
        b = name + ' brake'
        if D4:
            p.w((n, f'MOTOR {k} brake +'), (b, '+'), '', f'brake of {name}', 0.5, 24, 0.25, cable=f'WM {name}')
            p.w((b, '-'), (n, f'MOTOR {k} brake -'), '', f'brake of {name}', 0.5, 24, 0.25, cable=f'WM {name}')
        else:
            if not p.count['KB']:
                p.w(p.plus('brakes', where), ('KB', '24V'), DC, 'relay board, off in a stop', 1.0, 24, p.groups['brakes'][1])  # fmt: skip
                p.w(('KB', '0V'), p.tooth('X0', where), DZ, 'relay board', 1.0, 24, p.groups['brakes'][1])
            p.count['KB'] += 1
            i = p.count['KB']
            p.w((n, f'{PIN[k][1]} {k}DO1'), ('KB', f'IN{i}'), DC, 'the drive opens its brake itself', 0.5)
            p.w(('KB', f'NO{i}'), (b, '+'), '', f'brake of {name}', 0.5, 24, 0.25, cable=f'WM {name}')
            p.w((b, '-'), p.tooth('X0', where), '', f'brake of {name}', 0.5, 24, 0.25, cable=f'WM {name}')
            quiet(p, f'{b} arrester', ('KB', f'NO{i}'), where)
    for h in p.cell.devices:
        if h['kind'] == 'home switch' and h['driven_by'].startswith(f'{n}.{k} '):
            c = f'W {h["name"]}'
            p.w((n, f'ENC {k} 24 V') if D4 else p.plus('brakes', where), (h['name'], '+' if num(h['watts']) else '1'), '', h['name'], SMALL, 24, 0.02, cable=c)  # fmt: skip
            p.w((h['name'], 'out' if num(h['watts']) else '2'), (n, f'ENC {k} home' if D4 else f'{PIN[k][0]} {k}DI1'), '', h['name'], SMALL, 24, 0.02, cable=c)  # fmt: skip
            if num(h['watts']):
                p.w((h['name'], '-'), (n, f'ENC {k} 0 V') if D4 else p.tooth('X0', where), '', h['name'], SMALL, 24, 0.02, cable=c)  # fmt: skip


def quiet(p, n, contact, where):
    """A coil on a contact needs something across it that takes its spark when the contact opens (F210). It sits in the cabinet, between the contact and zero."""
    if n in p.dev:
        p.w(contact, (n, 'band' if n.endswith('diode') else '1'), DC, 'takes the spark of the coil', 0.5, 24, 0.02)
        p.w((n, '-'), p.tooth('X0', where), DZ, 'takes the spark of the coil', 0.5, 24, 0.02)


def signals(p):
    """Modules and everything that hangs on them."""
    D, use = p.cell.devices, {}
    for i, m in enumerate(p.cell.modules, 1):
        for k, (dev, kind, text) in m['used'].items():
            use.setdefault(dev, []).append((f'M{i}', m['type'], k, kind, text))
        n, t = f'M{i}', m['type']
        where = p.place(n)
        if t == 'USB':
            continue
        own = t == 'IB'
        if t not in (
            'BUS',
            'CAN',
            'TC1',
        ):  # the CAN adapter lives on its USB plug, the temperature controllers on 230 V
            a, b = (on_board('supply', '24 V'), on_board('supply', '0 V')) if own else '+-'
            p.w(p.plus('modules', where), (n, a), DC, f'supply of {n}', 0.75, 24, 0.1)
            p.w((n, b), p.tooth('X0', where), DZ, f'supply of {n}', 0.75, 24, 0.1)
        for x in 'AB' if t != 'CAN' else ():
            colour, what = 'white' if x == 'A' else 'brown', f'RS485 line {p.no}, address {i}'
            last = (p.port, f'{p.no}{x}') if i == p.first_bus else p.bus[x]
            last = p.tooth(*last) if last[0] == 'XB' else last
            to = p.bus[x] = (n, x)
            if own and x == 'A':
                to, p.bus[x] = (n, on_board('bus', 'A in')), (n, on_board('bus', 'A out'))
            elif own:  # one terminal for B on the card, so its three wires meet on the rail
                to, p.bus[x] = p.tooth('XB', where), ('XB', where)
                p.w(p.tooth('XB', where), (n, on_board('bus', 'B')), colour, what, 0.25, 5)
            p.w(last, to, colour, what, 0.25, 5, cable='W bus')
        if t == 'CAN':
            p.w(
                (p.computer, f'USB {p.no if p.team.line else p.team.lan(p.cell.name)}'),
                (n, 'USB'),
                'cable',
                'CAN adapter',
                'cable',
                5,
                cable='W USB CAN',
            )
    for d in D:
        for m, typ, k, kind, text in use.get(d['name'], ()):
            wire_signal(p, d, m, typ, k, kind, text)
    for d in D:  # no output switches these: they have current as long as both contactors are in
        if use_ := BEHIND.get(d['name']):
            p.w(p.plus('valves', 'cabinet'), (d['name'], '+'), '', use_, 0.5, 24, num(d['amps']), safety='yes')
            p.w((d['name'], '-'), p.tooth('X0', 'cabinet'), '', use_, 0.5, 24, num(d['amps']), safety='yes')


def two(p, d, end, text):
    """A contact between 24 V and an input."""
    n = d['name']
    where = p.place(end[0])
    three = d['kind'] == 'limit' and num(d['watts']) > 0 or d['item'].startswith('Laser')
    p.w(p.plus('sensors', where), (n, '+' if three else '1'), '', text, SMALL, 24, 0.02)
    if three:
        p.w((n, '-'), p.tooth('X0', where), '', text, SMALL, 24, 0.02)
    p.sig(n, 'out' if three else '2', end, text)


def wire_signal(p, d, m, typ, k, kind, text):
    n, end, where = d['name'], (m, k), p.place(m)
    a = 0.02 if d['item'].startswith('electronic relay') else num(d['amps'])
    small = n + ' drive' if n + ' drive' in p.dev else None
    if n in ('Cell may run', 'Power is on', 'Laser has mains', 'Heaters are cut'):
        way = {
            'Cell may run': [(f'K{p.no}5', '11', '14')],
            'Power is on': [(f'K{p.no}{i}', '13', '14') for i in (1, 2)],
            'Laser has mains': [(f'K{p.no}{i}', '13', '14') for i in (3, 4)],
            'Heaters are cut': [(f'Heater contactor {i}', '21', '22') for i in (1, 2)],
        }[n]
        here = p.plus('sensors', where)
        for q, x, y in way:
            p.w(here, (q, x), DC, text, 0.5, 24, 0.02, cable='W state')
            here = (q, y)
        p.w(here, end, DC, text, 0.5, 24, 0.02, cable='W state')
        return
    if d['driven_by'].startswith(
        'KM relay '
    ):  # our own pump, fan or motor with its board M36. A relay gives it 24 V, because the outputs of the module only pull to zero
        i = d['driven_by'].split(',')[0].split()[-1]
        if n not in p.done:
            p.done.add(n)
            if 'KM' not in p.done:
                p.done.add('KM')
                p.w(
                    p.plus('outputs', p.place('KM')),
                    ('KM', '24V'),
                    DC,
                    'coils of the relays for the motors',
                    0.5,
                    24,
                    0.1,
                )
                p.w(('KM', '0V'), p.tooth('X0', p.place('KM')), DZ, 'coils of the relays for the motors', 0.5, 24, 0.1)
            f, q = p.feed(n, 'on' if d['kind'] in ('fan', 'pump') else 'off', a)
            mm = max(area(a, p.length(f[0], 'KM') + p.length('KM', n), 24, 0.05, q), 0.75)
            p.w(f, ('KM', f'COM{i}'), DC, f'24 V of {n}', mm, 24, a)
            p.w(('KM', f'NO{i}'), (n, 'P24'), '', f'24 V of {n}', mm, 24, a, cable=f'WM {n}')
            p.w((n, 'GND'), p.tooth('X0', p.place(f[0])), '', f'24 V of {n}, zero', mm, 24, a, cable=f'WM {n}')
        if kind == 'do':
            return p.w(('KM', f'IN{i}'), end, DC, text, 0.5, 24, 0.01)
        if kind == 'ao':
            return p.w(end, (n, 'RUN'), '', text + ', over 249 ohm: 20 mA give 5 V', 0.14, 24, 0.02, cable=f'WS {n}')
        return p.w((n, 'TURNS'), end, '', text, 0.14, 24, 0.02, cable=f'WS {n}')
    if small:
        if small not in p.done:  # its own fuse, plus and zero, then the wires to the motor or the coil
            p.done.add(small)
            f, q = p.feed(small, 'on' if d['kind'] in ('fan', 'pump') else 'off', a)
            mm = area(a, p.length(f[0], small), 24, 0.03, q)
            p.w(f, (small, '+'), DC, f'24 V of {small}', max(mm, 0.75), 24, a, cable=f'W {small}')
            p.w((small, '-'), p.tooth('X0', p.place(f[0])), DZ, f'24 V of {small}, zero', max(mm, 0.75), 24, a, cable=f'W {small}')  # fmt: skip
            mm = max(area(a, p.length(small, n), 24, 0.05), 0.75)
            if d['kind'] == 'brake':
                r = 'Wire limit resistor'  # so that a broken control wire cannot give the coil all that the source has
                p.w((small, 'coil +'), (r, '1'), '', f'coil of {n}', mm, 24, a)
                for f in (
                    (r, '2', '+'),
                    (small, 'coil -', '-'),
                ):  # both ends of the coil belong to the source, none may touch zero
                    p.w(f[:2], (n, f[2]), '', f'coil of {n}', mm, 24, a, cable=f'W {n}')
            else:
                for x in 'UVW':
                    p.w((small, x), (n, x), '', f'motor cable of {n}', mm, 24, a, cable=f'WM {n}')
                for x in ('5 V', '0 V', 'H1', 'H2', 'H3'):
                    p.w((small, x), (n, x), '', f'angle of {n}', 0.14, 5, 0.02, cable=f'WE {n}')
        t = 'dim' if d['kind'] == 'brake' else {'do': 'EN', 'ao': 'SV', 'di': 'PG'}[kind]
        return p.w((small, t) if kind == 'di' else end, end if kind == 'di' else (small, t), DC, text + (', over 249 ohm: 20 mA give 5 V' if kind == 'ao' else ''), 0.5, 24, 0.02, cable=f'WS {small}')  # fmt: skip
    if kind == 'di':
        if n == 'Laser source':
            return p.sig(n, text.split(',')[0], end, text, cable='W laser signals')
        if n in ('Press thermostat', 'Oven thermostat'):
            return p.w((n, '2'), end, DC, text, SMALL, 24, 0.02, cable=f'W {n}')
        return two(p, d, end, text)
    if kind == 'do':
        if n == 'Laser source':
            return p.sig(n, 'beam', end, text, cable='W laser signals')
        side = 'outputs' if celldevices_steady(d) else 'valves'
        t = {'red': 'red', 'yellow': 'yellow', 'green': 'green'}.get(text.split(',')[0], '-')
        if (n, '+') not in p.done:
            p.done.add((n, '+'))
            p.w(p.plus(side, where), (n, '+'), DC, text, 0.5, 24, a)
        return p.w((n, t), end, DC, text, 0.5, 24, a)
    if kind == 'rl':
        # a lamp on a relay stays on in a stop, as on any other output
        f = p.test48() if n == 'Leak test' else p.plus('outputs' if celldevices_steady(d) else 'valves', where)
        p.w(f, (m, f'{k} COM'), DC, text, 0.75, 48 if n == 'Leak test' else 24, a)
        p.w((m, f'{k} NO'), (n, '+'), DC, text, 0.75, 48 if n == 'Leak test' else 24, a)
        if n == 'Leak test':
            return None
        quiet(p, f'{n} diode', (m, f'{k} NO'), where)
        return p.w((n, '-'), p.tooth('X0', where), DZ, text, 0.75, 24, a)
    if kind == 'ai':
        if d['kind'] == 'motor':  # small actuator
            return p.sig(n, 'place out', end, text)
        if n == 'Leak test':
            # out over both windings and back over both contacts of the stack: a good reading proves every wire and every pin
            at = 'Spring contacts'
            p.w((n, '+ out'), (at, 'winding'), '', '48 V over 100 kohm on A+', SMALL, 48, 0.001)
            p.w((at, 'winding back'), (n, 'back'), '', 'from B-, behind both windings', SMALL, 48, 0.001)
            p.w((n, 'stack out'), (at, 'stack back'), '', 'lower end of the divider to the stack', SMALL, 24, 0.001)
            p.w((at, 'stack'), (n, '0 V'), '', 'from the stack to zero', SMALL, 24, 0.001)
            p.w((n, '0 V'), p.tooth('X0', where), '', 'zero of the leak test', SMALL, 24, 0.001)
            return p.sig(n, 'volts', end, text)
        if num(d['volts']) == 5:  # it stands 5.25 V at most
            p.w(('5 V converter', 'out +'), (n, '+'), '', text, SMALL, 5, 0.02)
            first = '5 V' not in p.done  # its zero has a wire to the comb already, so only one more fits there
            p.done.add('5 V')
            p.w(('5 V converter', 'out -') if first else p.tooth('X0', where), (n, '-'), '', text, SMALL, 5, 0.02)
            return p.sig(n, 'out', end, text)
        p.w(p.plus('sensors', where), (n, '+'), '', text, SMALL, 24, max(a, 0.02))
        if num(d['watts']) >= 0.5:
            p.w((n, '-'), p.tooth('X0', where), '', text, SMALL, 24, max(a, 0.02))
        return p.sig(n, 'out', end, text + (', half of 0 to 10 V over two resistors of 10 kohm' if '0 to 10 V' in text else ''))  # fmt: skip
    if kind == 'ao':
        t = 'power in' if n == 'Laser source' else 'place in'
        p.sig(n, t, end, text + (', 20 mA through 187 ohm at the source are 3.74 V' if n == 'Laser source' else ''), cable='W laser signals' if n == 'Laser source' else '')  # fmt: skip
        k = 'XAGND' + ('C' if where == p.big else '')  # the module has one clamp for all signal zeros
        if not p.count[k]:
            p.w((m, 'AGND'), p.tooth('XAGND', where), DC, 'zero of the analog outputs', 0.5, 24, 0.02)
        return p.w(
            (n, 'signal zero'),
            p.tooth('XAGND', where),
            '',
            text,
            SMALL,
            24,
            0.02,
            cable='W laser signals' if n == 'Laser source' else '',
        )
    if kind == 'tc':
        for x in '+-':
            p.w((n, x), (m, f'{k}{x}'), '', f'{text}, cable of the same metals as the thermocouple', 0.22, 0)
        return None
    if kind == 'br':
        for x in ('E+', 'E-', 'S+', 'S-'):
            p.w((m, f'{k}{x}'), (n, x), '', text, 0.25, 5, 0.02)
        return None
    if kind == 'can':
        for x in ('CANH', 'CANL', 'GND'):
            u = d['driven_by'].split()[0]
            p.w((m if p.count['can'] < 3 else p.can, x), (u, x), DC, text, 0.25, 5, cable='W CAN')
            p.count['can'] += 1
        p.can = d['driven_by'].split()[0]
        return None
    if kind == 'usb':
        at = (
            ('H4', f'USB {p.no}') if p.team.line else (p.computer, f'USB {p.team.lan(p.cell.name)}')
        )  # USB 1 has the RS485 port
        return p.w(at, (n, 'USB'), 'cable', text, 'cable', 5, cable=f'W {n}')
    if kind == 'ser':
        for x in 'AB':
            p.w((m, f'{k} {x}'), (n, 'RS485 ' + x), '', text, 0.25, 5, cable='W laser bus')
        return None
    if typ == 'IB':
        for r in (r for r in BOARD if r['cable'] == n and r['wire'] != 'screen'):
            p.w((m, f"{k} {on_board(n, r['wire'])}"), (n, r['wire']), '', text, 0.14, num(d['volts']), a)
        return p.count[f'W {n}'] or sys.exit(f'electronics/C1/gauge/wiring.csv has no wires for {n}')
    for x in ('5 V', '0 V', 'A', 'B', 'Z'):
        p.w((m, f'{k} {x}'), (n, x), '', text, 0.14, 5, 0.05)


def celldevices_steady(d):
    return celldevices.steady(d)


def heaters(p):
    """Two heater zones: DC breaker, electronic relay, four cartridges. Two contactors in the mains of their supply, each on a limit of another kind."""
    H = [d for d in p.cell.devices if d['kind'] == 'heater']
    if not H:
        return
    g = celldevices.supply(p.cell.devices, 48, 'heaters')
    zones = {
        'Press': [d for d in H if p.cell.at[d['name']][1] and H.index(d) < len(H) // 2],
        'Oven': [d for d in H if H.index(d) >= len(H) // 2],
    }
    where = p.place(g)
    for i, (z, hh) in enumerate(zones.items(), 1):
        q, a, r = f'Q{i}', sum(num(h['amps']) for h in hh), f'{z} heater relay'
        p.fuses.append(dict(fuse=q, block=q, kind='DC breaker', amps=16.0, load_A=a, feeds=f'{z} heaters', supply=g))
        p.w((g, '+V'), (q, '1'), BK, f'{z} heaters', 4, 48, a, cable=f'W48 {z}')
        p.w((q, '2'), (r, '1'), BK, f'{z} heaters', 2.5, 48, a, cable=f'W48 {z}')
        k = 'X48' + z[0]
        for h in hh:
            p.w((r, '2') if h is hh[0] else p.tooth(k, 'cabinet'), p.tooth(k, 'cabinet'), BK, f'{z} heaters, link', 2.5, 48, a)  # fmt: skip
            p.w(p.tooth(k, 'cabinet'), (h['name'], '1'), '', f'{z} heaters, silicone and glass, 250 C', 1.5, 48, num(h['amps']))  # fmt: skip
            p.w((h['name'], '2'), p.tooth('X48Z', 'cabinet'), '', f'{z} heaters, silicone and glass, 250 C', 1.5, 48, num(h['amps']))  # fmt: skip
        p.w(p.tooth('X48Z', 'cabinet'), (g, '-V'), BK, f'{z} heaters, zero', 4, 48, a, cable=f'W48 {z}')
    # coils: contactor 1 on the limits of both controllers, contactor 2 on both thermostats. 24 V that a stop takes away
    tc = [(f'M{i}', m['type']) for i, m in enumerate(p.cell.modules, 1) if m['type'] == 'TC1']
    here = p.plus('limits', p.place(tc[0][0]))
    for m, _ in tc:
        p.w(here, (m, 'AL1'), DC, 'limits of the temperature controllers', 0.75, 24, 0.1, safety='yes')
        here = (m, 'AL2')
    p.w(here, ('Heater contactor 1', 'A1'), DC, 'limits of the temperature controllers', 0.75, 24, 0.1, cable='W heat limit', safety='yes')  # fmt: skip
    here = p.plus('limits', 'cabinet')
    for t in ('Press thermostat', 'Oven thermostat'):
        p.w(here, (t, '1'), DC, 'thermostats that a person resets', 0.75, 24, 0.1, cable=f'W {t}', safety='yes')
        here = (t, '2')
    p.w(here, ('Heater contactor 2', 'A1'), DC, 'thermostats that a person resets', 0.75, 24, 0.1, cable='W heat limit 2', safety='yes')  # fmt: skip
    for i in (1, 2):
        p.w((f'Heater contactor {i}', 'A2'), p.tooth('X0', p.place(f'Heater contactor {i}')), DZ, 'coil', 0.75, 24, 0.1, safety='yes')  # fmt: skip


def extras(p):
    """Converters for 12 V and 5 V, stacker, resistor of the laser, network."""
    D = p.dev
    if '12 V converter' in D:
        c = '12 V converter'
        a = num(D[c]['amps'])
        p.w(p.plus('valves', p.place(c)), (c, 'in +'), DC, 'converter for 12 V', 0.75, 24, a)
        p.w((c, 'in -'), p.tooth('X0', p.place(c)), DZ, 'converter for 12 V', 0.75, 24, a)
        small = [d for d in p.cell.devices if d['kind'] == 'motor' and num(d['volts']) == 12]
        total = sum(num(d['amps']) for d in small)
        for d in small:
            for x, k in (('+', 'X12'), ('-', 'X12Z')):
                if not p.count[k] + p.count[k + 'C']:
                    p.w((c, f'out {x}'), p.tooth(k, p.place(c)), BK, '12 V of the small actuators', 0.75, 12, total)
                p.w(p.tooth(k, p.place(c)), (d['name'], x), '', '12 V of the small actuators', 0.5, 12, num(d['amps']))  # fmt: skip
    if '5 V converter' in D:
        c = '5 V converter'
        p.w(p.plus('modules', p.place(c)), (c, 'in +'), DC, 'converter for 5 V', 0.75, 24, 0.02)
        for x in ('in -', 'out -'):  # one zero with the module that reads the signal
            p.w((c, x), p.tooth('X0', p.place(c)), DZ, 'converter for 5 V', 0.75, 24, 0.02)
    if (
        'Cabinet fan' in D
    ):  # runs as long as the cell has its 24 V, like the fans of the big cabinet: an output of a module gives 0.5 A, and nobody knows what a fan takes at its start
        n, where = 'Cabinet fan', p.place('Cabinet fan')
        p.w(p.plus('outputs', where), (n, '+'), DC, 'fan of the cabinet, always on', 0.5, 24, num(D[n]['amps']))
        p.w((n, '-'), p.tooth('X0', where), DZ, 'fan of the cabinet, always on', 0.5, 24, num(D[n]['amps']))
    if 'Laser limit resistor' in D:
        for x, t in (('1', 'power in'), ('2', 'signal zero')):
            p.w(('Laser limit resistor', x), ('Laser source', t), '', 'in the plug of the source: 20 mA give 3.74 V', 0.34, 5, 0.02, cable='plug')  # fmt: skip


def network(p):
    """EtherCAT from drive to drive, a line of its own for each cell: its program runs alone, and a cell without power stops no other one."""
    last = (p.computer, f'LAN {p.team.lan(p.cell.name)}', p.place(p.computer))
    for d in p.cell.devices:
        if d['kind'] == 'drive' and re.fullmatch(r'U\d+', d['name']) and 'ODrive' not in d['item']:
            p.home[last[0]] = last[2]
            p.w(
                last[:2],
                (d['name'], 'IN'),
                'cable',
                'EtherCAT from drive to drive',
                'cable',
                5,
                cable=f'WN {d["name"]}',
            )
            last = (d['name'], 'OUT', p.place(d['name']))


def build(cell, no, home, setting, safety, set_=cellsets.CELLS):
    """safety: (wires of cellsafe for this cell). Returns the plan."""
    p = Plan(cell, no, home, setting, set_)
    p.done, p.fused = set(), {}
    D = cell.devices
    p.g_on, p.g_off, p.g_48 = (celldevices.supply(D, v, k) for v, k in ((24, 'electronics'), (24, 'brakes and valves'), (48, 'motors')))  # fmt: skip
    load = lambda ok: sum(num(d['amps']) for d in D if ok(d))
    p.groups = {
        'sensors': ('on', 0.02 * sum(d['kind'] in ('limit', 'pressure switch', 'probe', 'thermometer', 'other') and not d['name'].endswith((' diode', ' arrester')) for d in D) + 0.2),  # fmt: skip
        'modules': ('on', 0.1 * sum(m['type'] not in celldevices.POWER for m in cell.modules) + 0.05),
        'drives': ('on', 0.15 * sum(d['item'] == 'D4' for d in D)),
        'outputs': ('on', load(lambda d: d['kind'] in ('lamp', 'fan') and num(d['volts']) == 24 and d['item'] != 'M36F' and d['name'] + ' drive' not in p.dev or d['name'] == 'KM') + 0.1),  # fmt: skip
        'brakes': ('off', 0.25 * sum(d['kind'] == 'brake' for d in D) + 0.02 * sum(d['kind'] == 'home switch' for d in D)),  # fmt: skip
        'valves': ('off', load(lambda d: d['kind'] == 'valve' or d['name'] == 'Turret lock' or 'converter' in d['name']) + 0.05),  # fmt: skip
        'limits': ('off', 0.25),
    }
    p.first_bus = next((i for i, m in enumerate(cell.modules, 1) if m['type'] not in ('USB', 'CAN')), 0)
    p.bus = {}  # where the line goes on: device and terminal

    def test48():
        f, a = p.feed('48 V of the leak test', '48', 0.1)
        return f

    p.test48 = test48
    mains(p)
    drives(p)
    signals(p)
    heaters(p)
    extras(p)
    for a, i, b, j, cable, mm2, use in safety:
        n = {f'{cell.name} {d}': d for d in p.dev if d.startswith('Stop button')}
        a, b = n.get(a, a), n.get(b, b)
        col = DZ if 'X0C' in (a, b) else DC
        p.w((a, i), (b, j), col, use, mm2, 24, 0.25 * mm2, cable=cable, safety='yes')
    p.earth('cell frame', 'M6', 6)
    p.earth('cell frame 2', 'M6', 6)
    for n in sorted(cell.at):
        if METAL.fullmatch(n):
            p.home[n] = cell.at[n]
            p.earth(n, 'spring' if n == 'Drawer front' else 'lug', 6)
    for n in p.chains.bodies() if p.chains else ():
        p.home[n] = cell.at[n]
        p.earth(n, 'lug', 6)
    p.w(('PE', 'main'), ('PEC', f'main {no}'), PE, 'earth of the cell', 10, 0, cable='WPE cell')
    network(p)
    return p
