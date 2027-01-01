"""The electric design of the four cells: devices, wires, terminals, circuits, earth, places in the cabinet, safety circuit, drawings.

python design/src/cellwires.py           writes design/<cell>/electrical/ and the folder of each set of cells, see cellsets.py: design/Electrical/Cells/ is what the four cells share
python design/src/cellwires.py --check   says whether the saved tables are old. Exit code 1 if one is. The drawings are not compared, they come from the same tables

Order of the work: celldevices (what is there), cellcabinet (where it sits), cellsafe (safety circuit), cellcircuit (all other wires), celldraw, celltext.
What people may change stands in inputs/cell_items.csv, cell_added.csv, cell_prices.csv and cell_electric.csv.
"""

import collections as C
import csv
import io
import itertools
import pathlib
import re
import sys

sys.dont_write_bytecode = True
import cellcabinet
import cellcircuit
import celldevices
import cellsafe
import cellsets
import celltext
import setstext
from electrical_sizes import RCD_MA, RCD_SHARE

H = pathlib.Path(__file__).resolve().parents[1]
G0_A = {'supply 24 V 240 W': 1.2, 'supply 24 V 120 W': 0.6}  # A from the mains that the supply G0 takes at its limit
NAMES = {
    'XA': 'strip of the safety circuit',
    'X0C': 'zero of 24 V in the cells cabinet',
    'X24A': 'fuse F0:1, supply of the safety controller',
    'X24B': 'fuse F0:2, contacts, feedback and locks',
    'PEC': 'earth bar in the cells cabinet',
    'PE': 'earth bar in the cabinet of the cell',
    'X48Z': 'zero of the heaters',
}
SCREENED = {
    f"W {r['cable']}": r['terminal'] for r in cellcircuit.BOARD if r['wire'] == 'screen' and r['cable'] != 'bus'
}


def text(rows, head=None):
    f = io.StringIO()
    w = csv.DictWriter(f, head or list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def channels(cell, no):
    return [
        dict(module=f'M{i}', type=m['type'], bus=f'RS485 line {no}' if m['type'] not in ('USB', 'CAN') else m['type'], address=i, channel=k, direction='in' if kind in celldevices.IN else 'out' if kind != 'can' else 'both', kind=kind, device=dev, signal=t)  # fmt: skip
        for i, m in enumerate(cell.modules, 1)
        for k, (dev, kind, t) in sorted(m['used'].items())
    ]


def shared_devices(R, cells, prices, set_):
    """What stands in the cabinet of a set for all its cells."""
    out, big = [], set_.cabinet

    def add(name, item, what, volts=24, watts=0.0, amps=0.0, safety='no', price=None):
        p = prices[price or item]
        out.append(dict(name=name, what=what, volts=volts, watts=watts, amps=amps, safety=safety, item=item, part_number=p['part_number'], usd=p['usd'], price_basis=p['basis']))  # fmt: skip

    add(big, 'cells cabinet', 'steel cabinet 1200 x 800 x 300 mm with mounting plate')
    if set_.line:
        add('power FC', 'breaker C25 3P+N', f'in the power cabinet, between the filter and its contactors: feed of the {big}', 230)  # fmt: skip
    else:
        add('Mains switch', 'isolator 2 pole 20 A lockable', f'outside on the {big}, between the plug and everything else', 230)  # fmt: skip
    for m, k in set_.modules:
        add(m, k, f'safety controller of {"the four cells" if set_.line else "this set"}' if k == 'MOSAIC M1S' else 'speed of the grinding wheel' if k == 'MV0' else '8 inputs' if k == 'MI8' else '8 inputs, 2 double outputs', watts=3, amps=0.13, safety='yes')  # fmt: skip
    for n, c in zip(set_.numbers, cells):
        o = R['out'][c]
        for k in o['power']:
            add(k, 'LC1D09BD', f'contactor of the {c} cell, two in series', watts=5.4, amps=0.23, safety='yes')
        for k in o['beam']:
            add(k, 'LC1D09BD', 'contactor of the laser source, two in series', watts=5.4, amps=0.23, safety='yes')
        for k in o['unlock']:
            add(k, 'relay 4 changeover', f'lock relay of the {c} cell, two in series', watts=0.9, amps=0.04, safety='yes')  # fmt: skip
        add(o['may'], 'relay 4 changeover', f'tells the program that the {c} cell may run', watts=0.9, amps=0.04)
        add(f'R{n}', 'residual current breaker', f'residual current device of the {c} cell', 230)
    if set_.line:
        add('R5', 'residual current breaker', 'residual current device of the laser', 230)
    has = set_.host == big  # the computer stands in this cabinet
    add('G0', set_.supply, f'safety circuit{", computer" * has} and fans of this cabinet, stays on', 230)
    if has:
        runs = 'the four cells' if set_.line else 'the machines of the second line'
        add(set_.computer, 'small computer', f'runs {runs}, a network port for the drives of each. Takes 12 V', 12, watts=20, amps=1.7)  # fmt: skip
        add('G12', 'converter 24 V to 12 V', 'supply of the computer', watts=2.7, amps=0.95)
        if set_.line:
            add('H4', 'USB hub 4 ports', 'the computer has only four sockets', 5)
            add('N4', 'USB network adapter', 'network of the house, for the pages of the cells', 5)
        add('A20', 'RS485 port 8 lines', 'one line for the modules of each cell', watts=2, amps=0.1)
    own = cellcabinet.air(big)
    if own and own[1] != set_.fans:
        raise SystemExit(f'{big}: {set_.fans} fans in cellsets.py, {own[1]} in Motors/inputs/cabinet_air.csv')
    for i in range(1, set_.fans + 1):
        if own:
            add(f'{big} fan {i}', cellcabinet.OWN_FAN.format(own[0]), 'in the door, blows through a filter', watts=10, amps=0.42)  # fmt: skip
        else:
            add(f'{big} fan {i}', 'filter fan 120 mm 24 V', 'in the door, blows through a filter', watts=6, amps=0.25)  # fmt: skip
    return out


class Stub:
    """The cabinet of a set looks like a cell without parts of its own, so the same code draws its wires."""

    def __init__(s, name, devices, at):
        s.name, s.devices, s.modules, s.at = name, devices, [], {'Cabinet': at}


def shared_wires(R, cells, at, setting, devices, needs, low, set_):
    """Feed of the cabinet, supply G0, stop buttons and the signals of the line."""
    big, g0_a = set_.cabinet, G0_A[set_.supply]
    dev = [dict(d, kind='other', driven_by='', signal='', part='', near='') for d in devices]
    home = {f'{c} {n}': at[c][n] for c in cells for n in at[c] if n.startswith('Stop button')} | {d['name']: big for d in devices if d['name'] != 'power FC'}  # fmt: skip
    home |= {'power FC': 'power cabinet', 'F0': big, 'PEC': big}
    p = cellcircuit.Plan(
        Stub(big, dev, set_.here([setting(set_.key, f'cabinet_{k}') for k in 'xyz'])), 0, home, setting, set_
    )
    BK, BL, PE, DC, DZ = cellcircuit.BK, cellcircuit.BL, cellcircuit.PE, cellcircuit.DC, cellcircuit.DZ
    top = max(needs)
    if set_.line:
        for i, x in enumerate(('L1', 'L2', 'L3', 'N'), 1):
            p.w(('power X230N', 'N') if x == 'N' else ('power Z1', f"{x}'"), ('power FC', str(2 * i - 1)), BL if x == 'N' else BK, 'from the filter, before the contactors of the line', 6, 230, top)  # fmt: skip
            p.w(('power FC', str(2 * i)), ('XP', x), BL if x == 'N' else BK, f'feed of the {big}, cable 5 x 6 mm2', 6, 230, top, cable='W FC')  # fmt: skip
        p.w(('power PE', 'cells'), ('PEC', 'main'), PE, f'feed of the {big}, cable 5 x 6 mm2', 6, 0, cable='W FC')
    else:
        p.home['mains plug'] = set_.here([setting(set_.key, f'plug_{k}') for k in 'xyz'])
        for i, x in ((1, 'L'), (3, 'N')):
            colour = BL if x == 'N' else BK
            p.w(('mains plug', x), ('Mains switch', str(i)), colour, f'feed of the {big} from a socket of its own', 2.5, 230, top, cable='W feed')  # fmt: skip
            p.w(('Mains switch', str(i + 1)), ('XP', x), colour, f'feed of the {big} from a socket of its own', 2.5, 230, top)  # fmt: skip
        p.w(('mains plug', 'PE'), ('PEC', 'main'), PE, f'feed of the {big} from a socket of its own', 2.5, 0, cable='W feed')  # fmt: skip
    p.w(('power PE', 'bond'), ('PEC', 'main bond'), PE, f'earth of the {big}', 10, 0, cable=f'WPE {big}')
    g0 = cellcircuit.circuit(p, 'FB00', 'G0', f'safety circuit{", computer" * set_.line} and fans of the {big}, stays on', g0_a / 2, g0_a, 1.0, 'C10', 'R0', 'none, stays on in a stop', 2.5, 1)  # fmt: skip
    p.circuits.append(dict(g0, cell=set_.together, phase=low))
    p.w(('XP', low), ('FB00', '1'), BK, 'supply G0', p.feed_mm2, 230, g0_a)
    p.w(('XP', 'N'), ('FB00', 'N'), BL, 'supply G0', p.feed_mm2, 230, g0_a)
    p.w(('FB00', '2'), ('R0', '1'), BK, 'supply G0', 2.5, 230, g0_a)
    p.w(('FB00', "N'"), ('R0', 'N'), BL, 'supply G0', 2.5, 230, g0_a)
    p.w(('R0', '2'), ('G0', 'L'), BK, 'supply G0', 2.5, 230, g0_a)
    p.w(('R0', "N'"), ('G0', 'N'), BL, 'supply G0', 2.5, 230, g0_a)
    p.earth('G0', 'PE')
    for d in ('door', 'mounting plate', 'housing'):
        p.home[f'{big} {d}'] = big
        p.earth(f'{big} {d}', 'bolt', 6)
    amps = lambda ok: sum(d['amps'] for d in devices if ok(d))
    coils = amps(lambda d: d['name'][0] == 'K' or d['name'] in dict(set_.modules))
    locks = max(len(R['out'][c]['locks']) for c in cells) * 0.33 + 0.1
    rest = amps(lambda d: d['name'] in ('G12', 'A20') or 'fan' in d['name'])
    total = coils + locks + rest
    p.w(('G0', '+V'), ('F0', 'bar'), DC, '24 V of G0', 2.5, 24, total)
    p.w(('G0', '-V'), ZERO, DZ, 'zero of G0', 2.5, 24, total)
    for i, (x, what, a) in enumerate((('X24A', 'safety controller, coils of contactors and relays', coils), ('X24B', 'contacts, feedback, solenoids of one cell', locks), ('X24K', 'computer, bus and fans' if set_.line else 'fans', rest)), 1):  # fmt: skip
        f = cellcircuit.fuse_for(a)
        p.home[x] = big
        p.fuses.append(dict(fuse=f'F0:{i}', block='F0', kind='blade fuse', amps=f, load_A=round(a, 2), feeds=what, supply='G0'))  # fmt: skip
        p.w(('F0', i), (x, '+'), DC, f'24 V for {what}', 1.0, 24, a)
    for d in (*(('G12', 'A20') if set_.host == big else ()), *(f'{big} fan {i}' for i in range(1, set_.fans + 1))):
        a = next(q['amps'] for q in devices if q['name'] == d)
        t = 'in ' * (d == 'G12')
        p.w(('X24K', '+'), (d, t + '+'), DC, f'supply of {d}', 1.0, 24, a)
        p.w((d, t + '-'), ZERO, DZ, f'supply of {d}', 1.0, 24, a)
    if set_.host == big:
        pc = set_.computer
        for x in '+-':
            p.w(('G12', 'out ' + x), (pc, '12 V ' + x), DC if x == '+' else DZ, 'supply of the computer, over a cable with its plug', 1.0, 12, 1.7)  # fmt: skip
        p.w((pc, 'USB 1'), ('A20', 'USB'), 'cable', 'RS485 ports', 'cable', 5)
        if set_.line:  # no port of the computer is left, so the network of the house comes over a socket
            p.w((pc, 'USB 4'), ('H4', 'USB'), 'cable', 'cameras and the network of the house', 'cable', 5)
            p.w(('H4', 'USB 3'), ('N4', 'USB'), 'cable', 'network of the house', 'cable', 5)
            p.w(('power SW1', '4'), ('N4', 'LAN'), 'cable', 'network of the house', 'cable', 5, cable=f'WN {big}')
        else:
            p.w(('power SW1', '5'), (pc, 'LAN 4'), 'cable', 'network of the house', 'cable', 5, cable=f'WN {big}')
    for a, i, b, j, cable, mm2, use in R['wires']['']:
        p.w((a, i), (b, j), DZ if 'X0C' in (a, b) else DC, use, mm2, 24, 0.25 * mm2, cable=cable, safety='yes')
    return p, total * 24


ZERO = ('X0C', '0')


def phases(plans, line):
    """Every cell hangs on one phase, the laser on one of its own. Tries all ways and takes the one with the smallest fullest phase."""
    main = [c for p in plans for c in p.circuits]
    units = []
    for p in plans:
        units.append((p.cell.name, [c for c in p.circuits if c['circuit'] != 'FB50']))
        units += [('laser', [c for c in p.circuits if c['circuit'] == 'FB50'])] if any(c['circuit'] == 'FB50' for c in p.circuits) else []  # fmt: skip
    best = None
    for way in itertools.product(line, repeat=len(units)):
        a, b = dict(line), dict(line)
        for ph, (_, cc) in zip(way, units):
            a[ph] += sum(c['full_A'] for c in cc)
            b[ph] += sum(c['load_A'] for c in cc)
        k = (max(a.values()), max(b.values()), way)
        if not best or k < best[0]:
            best = (k, a, b)
    for ph, (_, cc) in zip(best[0][2], units):
        for c in cc:
            c['phase'] = ph
    return main, best[1], best[2]


def is_strip(d):
    """A block of terminals in a cabinet. An axis has the same letter, but the motor and the switch of X have a space in their names."""
    if ' ' in d:
        return False
    return d.startswith('X') and d not in ('XP', 'X24A', 'X24B', 'X24K') or d.startswith('PE') or d.startswith('F') and d[1:2] in '01234' and not d.startswith('FB')  # fmt: skip


def terminals(plan, wires):
    """[(strip, number, wires on it)], one line for each terminal of a comb or a strip."""
    use = C.OrderedDict()
    for w in wires:
        for e in ('from', 'to'):
            d, t = w[e + '_device'], w[e + '_terminal']
            if is_strip(d):
                use.setdefault((d, t.split('.')[0]), []).append((w['wire'], w['use']))
    place = lambda d: plan.home.get(d, plan.big if d in ('XA', 'X0C', 'PEC', 'F0') else 'cabinet')
    out = []
    for (d, t), ww in use.items():
        out.append(dict(strip=d, terminal=t, stands_in=place(d) if isinstance(place(d), str) else 'cabinet', what=NAMES.get(d, '').replace('cells cabinet', plan.big) or strip_name(d), wires=' '.join(str(i) for i, _ in ww), use=ww[0][1]))  # fmt: skip
    return sorted(out, key=lambda r: (r['strip'], number(r['terminal']), r['terminal']))


number = lambda t: int(t) if t.isdigit() else 999


def strip_name(d):
    if d.startswith('F'):
        return {'F1': 'fuses of 24 V that stays on', 'F2': 'fuses of 24 V that a stop cuts', 'F3': 'fuses of 48 V', 'F0': 'fuses of G0', 'F4': 'fuse of 230 V, live with the stop pressed'}[d]  # fmt: skip
    base = d[:-1] if d.endswith('C') else d
    return {'X0': 'zero of 24 V', 'X1': 'signals from the field', 'X12': '12 V', 'X12Z': 'zero of 12 V', 'XAGND': 'zero of the analog outputs', 'XB': 'wire B of the bus, because the input board has one terminal for it'}.get(base) or '24 V, group ' + base[1:] if not base.startswith('X48') else '48 V behind the heater relay'  # fmt: skip


def number_wires(W, start=1):
    return [dict(wire=i, **w) for i, w in enumerate(W, start)]


def cables(W, big=cellsets.CELLS.cabinet):
    out = C.OrderedDict()
    for w in W:
        if w['cable'] in ('cabinet', 'plug'):
            continue
        r = out.setdefault(w['cable'], dict(cable=w['cable'], from_=w['from_device'], to=w['to_device'], cores=0, mm2=0, length_m=0, screen='', use=w['use']))  # fmt: skip
        r['cores'] += 1
        r['mm2'] = w['mm2'] if w['mm2'] == 'cable' else max(r['mm2'], w['mm2']) if r['mm2'] != 'cable' else r['mm2']
        r['length_m'] = max(r['length_m'], w['length_m'])
        if w['cable'].startswith('WY '):
            r['screen'] = f'yes, and it is on earth in the {big}: a hurt core blows the fuse and opens no lock'
        elif w['cable'].startswith(('WM ', 'WE ', 'W bus', 'W CAN', 'W laser signals', 'WN ')):
            r['screen'] = 'yes, on earth at the drive'
        elif w['cable'] in SCREENED:
            r['screen'] = f"yes, on earth at terminal {SCREENED[w['cable']]} of the input board only"
        elif re.fullmatch(r'\d[ES][+-]', w['from_terminal']):  # LC3
            r['screen'] = 'yes, on earth at the module only: a bridge gives some millivolts'
    return [{('from' if k == 'from_' else k): v for k, v in r.items()} for r in out.values()]


def losses(cells, shelves, at, shared, set_):
    """W of heat in each cabinet at full work: supplies, drives, fast drives and the small things."""
    L, big = C.Counter(), set_.cabinet
    for c, cell in cells.items():
        name = next((n for n in shelves if n.startswith(c + ':')), big)
        where = lambda n: big if at[c].get(n) == big else name
        for d in cell.devices:
            k = cellcabinet.kind_of(d)
            if not k:
                continue
            w = cellcircuit.num(d['watts'])
            if d['kind'] == 'supply' and d['volts'] not in (24, '24'):
                eff = cellcircuit.EFF[24 if '24 V' in d['item'] else 48]
                loss = w * (1 / eff - 1)
            elif d['kind'] == 'drive' and not d['name'].endswith(' drive'):
                loss = w
            elif d['name'].endswith('brake resistor'):
                loss = w
            else:
                loss = cellcabinet.SIZES[k][5] or 0
            L[where(d['name'])] += loss
    L[big] += sum(d['watts'] for d in shared) + 15
    out = []
    for n, s in shelves.items():
        if 'wall' in n:
            continue
        fans = set_.fans if n == big else 1
        if own := cellcabinet.air(n):
            fans = own[1]
        wired = n == big or any(d['name'] == 'Cabinet fan' for d in cells[n.split(':')[0]].devices)
        if bool(fans) != wired:
            raise SystemExit(
                f'{n}: {fans} fans in Motors/inputs/cabinet_air.csv, and inputs/cell_added.csv says something else'
            )
        out.append(cellcabinet.heat(L[n], s, fans))
    return out


def build_all(set_=cellsets.CELLS):
    """Everything about one set."""
    S = {(r['cell'], r['key']): r['value'] for r in celldevices.rd('inputs/cell_electric.csv')}
    setting = lambda c, k: float(S[c, k])
    prices = {r['item']: r for r in celldevices.rd('inputs/cell_prices.csv')}
    cells = {c: celldevices.build(c) for c in set_.cells}
    at, shelves = cellcabinet.arrange(cells, {c: S[c, 'front'] for c in cells}, set_)
    for places in at.values():
        for n, p in places.items():
            if p == 'host':
                places[n] = set_.here([setting(set_.host, f'cabinet_{k}') for k in 'xyz'])
    R = cellsafe.design(cells, setting, set_)
    plans = []
    for n, (c, cell) in zip(set_.numbers, cells.items()):
        plans.append(cellcircuit.build(cell, n, dict(at[c]), setting, R['wires'][c], set_))
    shared = shared_devices(R, cells, prices, set_)
    line = C.Counter()
    if not set_.line:  # one phase, whichever the socket has
        line['L'] = 0.0
    for r in celldevices.rd('Electrical/circuits.csv') if set_.line else ():
        line[r['phase']] += float(r['input_A'])
    circuits, full, usual = phases(plans, dict(sorted(line.items())))
    for p in plans:  # now the terminals of the feed can say their phase
        for w in p.W:
            if w['from_terminal'].startswith('L of '):
                name = 'FB50' if 'laser' in w['from_terminal'] else p.circuits[0]['circuit']
                w['from_terminal'] = next(c['phase'] for c in p.circuits if c['circuit'] == name)
    low = min(full, key=full.get)  # the supply of the safety circuit goes where there is most room
    own = {k: full[k] - line[k] + (G0_A[set_.supply] if k == low else 0) for k in full}
    sp, g0 = shared_wires(R, cells, at, setting, shared, list(own.values()), low, set_)
    return dict(set=set_, cells=cells, at=at, shelves=shelves, safe=R, plans=plans, shared=shared, line=line, circuits=circuits, full=full, usual=usual, own=own, common=sp, g0=g0, setting=setting, S=S, prices=prices, low=low)  # fmt: skip


def layout(B):
    """Puts the terminals on their rows, now that their number is known. Returns {cell or '': rows}, and what found no room."""
    bad, seen, big = [], C.defaultdict(list), B['set'].cabinet
    for p in B['plans']:
        c = p.cell.name
        for t in terminals(p, p.numbered):
            if t['strip'] in ('XA', 'X0C', 'PE', 'PEC') or t['terminal'] in ('bar', 'zero bar'):
                continue
            place = big if t['stands_in'] == big else next(n for n in B['shelves'] if n.startswith(c + ':'))
            name = f"{c} {t['strip']}:{t['terminal']}" if place == big else f"{t['strip']}:{t['terminal']}"
            seen[place].append(
                (name, 'terminal' if not (t['strip'].startswith('F') and t['terminal'].isdigit()) else 'fuse terminal 230 V' if t['strip'] == 'F4' else 'fuse terminal')  # fmt: skip
            )
    for t in range(B['safe']['strip']):
        seen[big].append((f'XA:{t + 1}', 'terminal'))
    zeros = sum(w[e] == 'X0C' for p in [*B['plans'], B['common']] for w in p.numbered for e in ('from_device', 'to_device'))  # fmt: skip
    seen[big] += [(f'X0C:{i + 1}', 'terminal') for i in range((zeros + 1) // 2)]
    seen[big] += [(f'F0:{i}', 'fuse terminal') for i in (1, 2, 3)]
    for place, names in seen.items():
        left = B['shelves'][place].terminals(sorted(names, key=lambda n: n[0].split(':')[0]))
        if left:
            bad.append(f'{place}: no room for {left} of {len(names)} terminals')
    return bad


def files(B=None):
    """{path below design/: text of the file} of one set."""
    B = B or build_all()
    out, set_ = {}, B['set']
    for p in [*B['plans'], B['common']]:
        p.numbered = number_wires(p.W)
    B['misfits'] = layout(B)
    B['heat'] = losses(B['cells'], B['shelves'], B['at'], B['shared'], set_)
    head_l, head_k = 'name,block,inputs,value,unit,meaning'.split(','), 'device,terminal_a,terminal_b,closed_at_rest,worked_by'.split(',')  # fmt: skip
    logic = lambda c: [dict(zip(head_l, r)) for r in B['safe']['logic'][c]]
    contacts = lambda c: [dict(zip(head_k, (d, a, b, 'yes' if r else 'no', by))) for d, a, b, r, by in B['safe']['contacts'][c]]  # fmt: skip
    for n, p in zip(set_.numbers, B['plans']):
        c = p.cell.name
        e = f'{c}/electrical/'
        cell = p.cell
        out[e + 'devices.csv'] = text(cell.devices)
        out[e + 'channels.csv'] = text(channels(cell, n))
        out[e + 'circuits.csv'] = text(p.circuits)
        out[e + 'fuses.csv'] = text(p.fuses)
        out[e + 'wires.csv'] = text(p.numbered)
        out[e + 'cables.csv'] = text(cables(p.numbered, set_.cabinet))
        if p.ducts:
            p.gland, p.spare = p.ducts.through(cables(p.numbered), lambda d: p.point(p.place(d)), B['setting'](c, 'gland_hose_mm'))  # fmt: skip
            out[e + 'gland.csv'] = text(p.gland)
            B['misfits'] += [f'{c}: no hole in the cable gland for {r["cable"]}, {r["outside_mm"]} mm' for r in p.gland if r['hole_mm'] == 'none']  # fmt: skip
        out[e + 'terminals.csv'] = text(terminals(p, p.numbered))
        out[e + 'contacts.csv'] = text(contacts(c), head_k)
        out[e + 'logic.csv'] = text(logic(c), head_l)
        out[e + 'earth.csv'] = text(celltext.earth(p))
        own = next((s.items for k, s in B['shelves'].items() if k.startswith(c + ':')), [])
        mine = own + [i for s in B['shelves'].values() for i in s.items if i['device'].startswith(c + ' ')]
        out[e + 'layout.csv'] = text(mine)
        out[e + 'README.md'] = celltext.cell(B, p, n) if set_.line else setstext.cell(B, p)
    s = set_.folder + '/'
    out[s + 'devices.csv'] = text(B['shared'])
    out[s + 'circuits.csv'] = text(celltext.balance(B))
    out[s + 'fuses.csv'] = text(B['common'].fuses)
    out[s + 'wires.csv'] = text(B['common'].numbered)
    out[s + 'cables.csv'] = text(cables(B['common'].numbered, set_.cabinet))
    out[s + 'contacts.csv'] = text(contacts(''), head_k)
    out[s + 'logic.csv'] = text(logic(''), head_l)
    out[s + 'layout.csv'] = text([i for k, v in B['shelves'].items() if k.startswith(set_.cabinet) for i in v.items])
    out[s + 'heat.csv'] = text(B['heat'])
    out[s + 'buying.csv'] = text(celltext.buying(B))
    out[s + 'replaces.csv'] = text(celltext.replaced(B))
    out[s + 'settings.md'] = celltext.settings(B)
    out[s + 'README.md'] = celltext.shared(B) if set_.line else setstext.shared(B)
    return out


def main():
    old = 0
    for set_ in cellsets.SETS:
        B = build_all(set_)
        T = files(B)
        for path, t in T.items():
            p = H / path
            if '--check' in sys.argv:
                if not p.exists() or p.read_bytes() != t.encode():
                    print('old:', path)
                    old += 1
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(t.encode())
        for b in B['misfits']:
            print('WARNING', b)
        if '--check' not in sys.argv:
            draw(B)
        f, u = B['full'], B['usual']
        print(f'{set_.cabinet}: A on each phase with everything at its limit', {k: round(v, 1) for k, v in f.items()}, 'and at usual work', {k: round(v, 1) for k, v in u.items()})  # fmt: skip
    return old


def draw(B):
    import celldraw

    big = B['set'].cabinet
    for p in B['plans']:
        c = p.cell.name
        own = [s for k, s in B['shelves'].items() if k.startswith(c + ':')]
        n = celldraw.draw(H / c / 'electrical/schematic.pdf', f'{c} cell', p.W, B['safe']['logic'][c], own)
        print(f'{c}: {len(p.cell.devices)} devices, {len(p.W)} wires, {len(cables(p.numbered))} cables, {n} sheets')
    own = [s for k, s in B['shelves'].items() if k.startswith(big)]
    n = celldraw.draw(H / B['set'].folder / 'schematic.pdf', big[0].upper() + big[1:], B['common'].W, B['safe']['logic'][''], own)  # fmt: skip
    print(f'{big}: {len(B["shared"])} devices, {len(B["common"].W)} wires, {n} sheets')


if __name__ == '__main__':
    sys.exit(bool(main()))
