"""The three cabinets of the first line, ready to build. Called by first_wire.py and firstline.py, which write its tables to design/FirstLine/Electrical:

wires.csv     every wire and every core that ends in a cabinet: both ends, colour, size, length, ferrules, label, cable, sheet and row of the circuit diagram
bus.csv       the runs of the RS485 cable from rail to rail, with the plug of each end
drilling.csv  every hole in the three plates, cutouts.csv every opening in doors and floors, labels.csv every label
power.pdf, D1.pdf and D2.pdf: plate to scale, doors and floor, drill holes, circuit diagram, devices, wires, labels

The lists come from connections.csv, layout.csv and cables.csv of the first line and from Electrical/Safety. Nothing is typed in here twice.
evals/firstcabinets.py reads all of it back, the drawings too.

    python design/src/first_cabinet.py [folder]    draws the three PDF from the lists in design/FirstLine and writes them there or in another folder
"""

import collections as C
import functools
import math
import pathlib
import re
import sys

import cabinets
import leads
from first_places import H, f, owner, rd, say, table, there

CABS = ('power', 'D1', 'D2')
PLATE, SIDE, DOOR, EDGE = cabinets.PLATE, cabinets.SIDE, cabinets.DOOR, cabinets.EDGE
FLOOR = (800, 300)  # mm, floor of a cabinet
LOOP = 600  # mm of wire more to a part in a door
STEP = 0.05  # m, lengths are rounded up to this
SPARE = 1.15  # of wire, ferrules and terminals
STRIPS = ('terminal', 'mains terminal')
PAIR = {'0.22': '0.25', '0.44': '0.5'}  # a core of this size gets this ferrule
SHORT = {'light blue': 'light blue', 'white-blue': 'white-blue', 'green-yellow': 'green-yellow', 'number on the core': 'by number'}  # fmt: skip


# ---------------------------------------------------------------- lists


def size(q):
    """2.5, 1.0 and 0.75 in one way of writing. Words stay as they are."""
    return f'{float(q):g}' if re.fullmatch(r'[\d.]+', str(q)) else str(q)


def every(T):
    """The wires of the cabinets and those of the safety circuit in one list. A wire of the safety circuit at a strip gets the clamp that cabinets.py keeps for it."""
    clamp = {(r['wire'], r['end']): r['clamp'] for r in table('Electrical/Cabinets/safety_clamps.csv')}
    out = [dict(w, wire=str(w['wire']), mm2=size(w['mm2']), safety='') for w in T['connections']]
    for r in table('Electrical/Safety/wiring.csv'):
        t = {s: clamp.get((r['wire'], s), r[s + '_terminal']) for s in ('from', 'to')}
        out.append(dict(wire=r['wire'], cabinet='power', from_device=r['from_device'], from_terminal=t['from'], to_device=r['to_device'], to_terminal=t['to'], mm2=size(r['mm2']), colour=r['colour'], use='safety circuit: ' + r['use'], changed='', safety=r['cable']))  # fmt: skip
    return out


def seats(T):
    return {(r['cabinet'], r['device']): r for r in T['layout'] if r['state'] == 'in place'}


def seat(L, w, s):
    """(cabinet, device of the layout) where this end of the wire sits, None if it is outside of the cabinets."""
    d, t, c = w[s + '_device'], w[s + '_terminal'], w['cabinet']
    head, _, rest = d.partition(' ')
    for cab, name in ((c, d), (head, rest), (head, d), (d[:2], d)):
        for k in (name, f"{name}:{t.split('.')[0]}"):
            if (cab, k) in L:
                return cab, k
    return None


def volts(w):
    """What is on the wire when the main switch is on."""
    ends = ' '.join(f"{w[s + '_device']} {w[s + '_terminal']}" for s in ('from', 'to'))
    if w['colour'] == 'green-yellow':
        return 'earth'
    if '410 V' in w['use']:
        return '410 V DC'
    if w['mm2'] in ('Cat 6', 'USB') or re.search('RS485|encoder|thermometer (in|of)', w['use']):
        return 'signal'
    if w['use'].startswith('motor cable'):
        return 'motor'
    if re.search(r'X12Z? |[-+]Vo\b', ends):
        return '12 V DC'
    if w['colour'] in ('black',) and re.search(r'D\d-F\d[+-]|Q:|V:|X48|[+-]V\b', ends):
        return '48 V DC'
    if (
        w['colour'] in ('brown', 'light blue', 'black')
        and w['mm2'] != '0.44'
        or 'FC' in ends
        or 'cells cabinet XP' in ends
    ):
        return '230 V' if w['colour'] == 'light blue' or 'X230' in ends or 'FB:' in ends else '400 V'
    return '24 V DC'


def spot(r):
    """Middle of a device: (x, y) from the lower left corner of the plate, and mm more for a door."""
    x, y = f(r['x']) + f(r['width']) / 2, f(r['y']) + f(r['height']) / 2
    if r['on'] == 'side wall':
        return -100.0, y, 0
    if r['on'] == 'right wall':
        return PLATE[0] + 100.0, y, 0
    if r['on'] == 'door':
        return -100.0, y - EDGE, LOOP + x
    return x, y, 0


def way(a, b, mains):
    """(m, which way) from one device to another in the same cabinet: along the duct of the row, or over a duct at the side. Mains goes left, all else right, as on the layout."""
    (xa, ya, ma), (xb, yb, mb) = spot(a), spot(b)
    if abs(ya - yb) < 60:
        mm, how = abs(xa - xb), 'along the row'
    elif mains:
        mm, how = abs(xa) + abs(xb) + abs(ya - yb), 'left duct'
    else:
        mm, how = abs(PLATE[0] - xa) + abs(PLATE[0] - xb) + abs(ya - yb), 'right duct'
    if ma or mb:
        how += ', loop to the door'
    m = leads.SPARE * (mm + ma + mb + 2 * leads.OUT) / 1000
    return math.ceil(m / STEP - 1e-9) * STEP, how


PLUG = re.compile(r'(ENC|MOTOR|SUPPLY|NET) |J\d')


def shared(W):
    """{(wire, end): (kind of ferrule, the other wire)}. A terminal has two clamps, so where three or four wires of the safety circuit meet, two go into one ferrule."""
    meet, out = C.defaultdict(list), {}
    for w in W:
        for s in ('from', 'to'):
            if w[s + '_device'] == 'XS':
                meet[w[s + '_terminal']].append((w, s))
    for L in meet.values():
        cab, field = [x for x in L if x[0]['safety'] == 'cabinet'], [x for x in L if x[0]['safety'] != 'cabinet']
        left = len(L) - 2
        for pair, kind in ((cab, 'twin ferrule 2 x 0.5 mm2'), (field, 'ferrule 0.5 mm2')):
            if left > 0 and len(pair) == 2:
                (a, s), (b, t) = pair
                out[a['wire'], s], out[b['wire'], t] = (kind, b['wire']), (kind, a['wire'])
                left -= 1
        if left > 0:
            raise ValueError(f"no clamp for {[x[0]['wire'] for x in L]}")
    return out


def tip(w, s, at, pair):
    """What the end of the wire gets."""
    if (w['wire'], s) in pair:
        kind, other = pair[w['wire'], s]
        return f'{kind}, one for wire {other} as well'
    t, q = w[s + '_terminal'], w['mm2']
    if q in ('Cat 6', 'USB') or t.startswith(('IN', 'OUT', 'LAN', 'USB')) and q == 'cable':
        return 'plug of the lead'
    if PLUG.match(t) or 'encoder plug:' in t:
        return 'crimp contact of the plug' + (', two wires' if q == cabinets_two() else '')
    if q == 'cable':
        return 'as the cable comes' if 'plug' in t or t in ('CN2', 'U V W PE', 'A+ A- B+ B-') else 'ferrule 0.5 mm2' if w['colour'] == 'brake wire' and at else 'see its machine'  # fmt: skip
    if w[s + '_device'].endswith(' thermometer'):
        return 'soldered to the thermistor, in a sleeve'
    if w[s + '_device'].startswith(('motor ', 'home ', 'rail ', 'line ', 'cells cabinet')):
        return 'see its machine' if not w[s + '_device'].startswith('home') else 'soldered or crimped at the switch'
    if q == cabinets_two():
        return 'twin ferrule 2 x 0.5 mm2'
    return f'ferrule {PAIR.get(q, q)} mm2'


def cabinets_two():
    import first_own

    return first_own.TWO


def cable_names(T, W):
    """{wire: number of its cable in cables.csv}."""
    by, feed = {}, {r['feed']: r for r in T['feeds']}
    goes = C.defaultdict(list)
    for c in T['cables']:
        goes[c['goes_to']].append(c)
    for w in W:
        a, b, use = w['from_device'], w['to_device'], w['use']
        name = use.partition(' mm2, ')[2] or use.removesuffix(', return')
        c = None
        if w['safety'] not in ('', 'cabinet'):
            c = next((x for L in goes.values() for x in L if x['carries'] == 'safety circuit ' + w['safety']), None)
        elif name in feed and w['mm2'] != 'cable':
            q = feed[name]
            c = next((x for x in goes[q['goes_to']] if q['starts_at'] in x['starts_at'] and q['carries'] in x['carries']), None)  # fmt: skip
        elif m := re.fullmatch(r'cable 4 x [\d.]+ mm2, (D\d-\d+\.\d)', use):
            c = next((x for L in goes.values() for x in L if x['starts_at'] == m[1] and x['kind'].startswith('control')), None)  # fmt: skip
        elif 'motor ' in (a[:6], b[:6]):
            c = next(iter(goes[a if a.startswith('motor ') else b]), None)
        elif use.startswith('cable 3 x 1.5 mm2 from the power cabinet'):
            k = use.rpartition(', ')[2]
            c = next(x for x in goes[f'{k[:2]} X230'] if x['starts_at'] == f'power FB:{k}')
        elif 'socket ' in b:
            c = next(iter(goes[b]), None)
        elif b == 'rail N09' and use.startswith('cable 3 x 1.5'):
            c = next((x for x in goes[b] if ('fan' in x['carries']) == ('oven fan' in use)), None)
        elif use.startswith('earth') and b == 'rail N09':
            c = next((x for x in goes[b] if '230 V' in x['carries']), None)
        elif m := re.search(r', fans of (D\d)$', use):
            c = next(iter(goes[f'{m[1]} fan 1']), None)
        elif m := re.search(r', thermometer (?:in|of) (?:the )?(\w+)', use):
            c = next(iter(goes[f'{m[1]} thermometer']), None)
        elif m := re.match(r'cable (W[^,]*), ', use):
            by[w['wire']] = m[1]
            continue
        if c:
            by[w['wire']] = c['cable']
    return by


def alone(d, q):
    """The name of a device without its cabinet, which has a column of its own. What stands outside of the three cabinets has an empty column."""
    c, _, rest = d.partition(' ')
    return rest if q and c in CABS and q[1] != d else d


def wires(T):
    """Rows of wires.csv."""
    L, W = seats(T), every(T)
    cable, at, pair, out = cable_names(T, W), sheets_of(T, W), shared(W), []
    for w in W:
        a, b = seat(L, w, 'from'), seat(L, w, 'to')
        v = volts(w)
        one = a and b and a[0] == b[0] and w['wire'] not in cable and w['mm2'] not in ('cable', 'Cat 6', 'USB')
        m, how = way(L[a], L[b], v[:3] in ('230', '400', 'ear')) if one else ('', '')
        kind = 'single wire' if one else 'lead' if w['mm2'] in ('Cat 6', 'USB') else 'RS485 cable' if 'RS485' in w['use'] else 'core of a cable'  # fmt: skip
        if kind == 'single wire' and w['use'].startswith('zero of 24 V on earth'):
            how += ', the only link'
        out.append(dict(wire=w['wire'], cabinet=(a or b or (w['cabinet'],))[0], sheet=at[w['wire']], kind=kind, from_cabinet=a[0] if a else '', from_device=alone(w['from_device'], a), from_terminal=w['from_terminal'], to_cabinet=b[0] if b else '', to_device=alone(w['to_device'], b), to_terminal=w['to_terminal'], on_the_wire=v, mm2=w['mm2'], colour=w['colour'], length_m=f'{m:.2f}' if one else '', route=how, end_from=tip(w, 'from', a, pair), end_to=tip(w, 'to', b, pair), label_at_both_ends=w['wire'], cable=cable.get(w['wire'], ''), use=w['use']))  # fmt: skip
    return out


BUS_CABLE = 'bus cable 2 x 2 x 0.25 mm2'


def bus(P, T):
    """The runs of the RS485 lines: from the port in the power cabinet to the rails in the order of their addresses. Length by the rule of electrical.py for a feed."""
    place = {r['rail']: r for r in T['rails']}
    boards = C.Counter(r['rail'] for r in table('../electronics/R1/boards.csv'))
    line = C.OrderedDict()
    for a in sorted(table('Control/address.csv'), key=lambda a: (int(a['line']), int(a['address']))):
        if a['rail'] in place and a['rail'] not in line.setdefault(a['line'], []):
            line[a['line']].append(a['rail'])
    out = []
    for n, R in line.items():
        start = ('A4 in the power cabinet', 'J2: 4, 5') if n == first_free(T) else (f'A3 port {n} in the power cabinet', f'{n}A, {n}B')  # fmt: skip
        for i, r in enumerate(R):
            q = place[r]
            if i:
                p = place[R[i - 1]]
                m = sum(abs(f(q[k]) - f(p[k])) for k in 'xyz') / 1000 * 1.1 + 1.5
            else:
                m = f(q['supply_m'])
            many = f'{boards[r]} boards: J2 pins 4 and 5 of each go to pins 1 and 2 of the next. ' * (boards[r] > 1)
            last = 'last rail: join pins 4 and 6 of J2 on its last board' if i == len(R) - 1 else ''
            out.append(dict(line=n, run=f'B{n}.{i + 1}', starts_at=start[0] if not i else f'rail {R[i - 1]}', from_terminal=start[1] if not i else 'J2: 4, 5', goes_to=f'rail {r}', to_terminal='J2: 1, 2', screen='J2 pin 3 at the rails, on the bar in the power cabinet at the other end' if not i else 'J2 pin 3 at both ends', length_m=say(math.ceil(m * 10) / 10), cable=BUS_CABLE, end_resistor=last, note=many.strip()))  # fmt: skip
    return out


def first_free(T):
    """The line that the module of the safety circuit hangs on, from the wires: '8'."""
    w = next((w for w in T['connections'] if w['from_device'] == 'A3' and w['to_device'] == 'A2'), None)
    return w['from_terminal'][0] if w else ''


# ---------------------------------------------------------------- plate, doors, floor

ON_RAIL = ('NDR-480', 'DC breaker', 'residual current breaker', 'LC1D25BD', 'MOSAIC M1S', 'relay 4 changeover', 'DIO8 module', 'battery unit', 'RS485 port 8 lines', 'DDR-60G-12')  # fmt: skip
on_rail = lambda k: k in ON_RAIL or k in STRIPS or k.startswith('breaker')
BY_PART = 'mark it with the part in the hand: its leaflet does not give the pattern, these two points stand on its middle line'
FAN_CUT, OUT_CUT = 124, 125  # mm square: our own M36C and the bought Leipole FK5522, STEGO EF 118
CELLS = 'cells cabinet'  # the fourth big cabinet. Its plate is drawn with the cells, its door here
BRUSH_CUT = (112, 36)  # KEL-BES 24
GLAND = {'M20': 20.5, 'M32': 32.5}  # mm, hole
PITCH = 40  # mm between glands


def rails(T, c):
    """[(x, y, length)] of the mounting rails: one for each group of things side by side that click on a rail."""
    rows = C.defaultdict(list)
    for r in T['layout']:
        if r['cabinet'] == c and r['on'] == 'plate':
            rows[round(f(r['y']) + f(r['height']) / 2)].append(r)
    out = []
    for y, R in sorted(rows.items(), reverse=True):
        R.sort(key=lambda r: f(r['x']))
        run = None
        for r in [*R, None]:
            if r and on_rail(r['kind']):
                a, b = f(r['x']), f(r['x']) + f(r['width'])
                run = [min(run[0], a), max(run[1], b)] if run else [a, b]
            elif run:
                x0, x1 = max(SIDE + 1, run[0] - 8), min(PLATE[0] - SIDE - 1, run[1] + 8)
                out.append((round(x0), y, round(x1 - x0)))
                run = None
    return out


def spread(a, b, most):
    """Points from a to b, not further apart than most."""
    n = max(1, math.ceil((b - a) / most))
    return [round(a + (b - a) * i / n, 1) for i in range(n + 1)]


def drilling(T):
    """Rows of drilling.csv: x and y from the lower left corner of the plate."""
    out = []
    add = lambda c, x, y, hole, what, how='': out.append(dict(cabinet=c, number=0, x=say(x), y=say(y), hole=hole, holds=what, how=how))  # fmt: skip
    for c in CABS:
        for x, y, w in rails(T, c):
            for p in spread(x + 15, x + w - 15, 200):
                add(c, p, y, 'M5, drill 4.2', f'mounting rail {w} mm at x {x}')
        for d in table('Electrical/Cabinets/ducts.csv'):
            if d['cabinet'] != c:
                continue
            x, y, w, h = (f(d[k]) for k in ('x', 'y', 'width', 'height'))
            for p in spread(25, max(w, h) - 25, 300):
                add(c, *((x + p, y + h / 2) if w > h else (x + w / 2, y + p)), 'M5, drill 4.2', f'wiring duct {w:g} x {h:g}')  # fmt: skip
        for r in T['layout']:
            if r['cabinet'] != c or r['on'] != 'plate' or r['state'] != 'in place' or on_rail(r['kind']):
                continue
            x, y, w, h = (f(r[k]) for k in ('x', 'y', 'width', 'height'))
            two = ((x + 8, y + h / 2), (x + w - 8, y + h / 2)) if w > h else ((x + w / 2, y + 8), (x + w / 2, y + h - 8))  # fmt: skip
            for p in two:
                add(c, *p, 'M4, drill 3.3', r['device'], BY_PART)
        bar = [r for r in T['layout'] if r['cabinet'] == c and r['on'] == 'plate' and r['kind'].startswith('bar ')]
        x, y = max(f(r['x']) + f(r['width']) for r in bar) + 40, f(bar[0]['y']) + f(bar[0]['height']) / 2
        add(c, x, y, 'M6, drill 5.0', 'earth of the plate', 'bare metal under the toothed washer')
        n = [r for r in out if r['cabinet'] == c]
        for i, r in enumerate(sorted(n, key=lambda r: (-f(r['y']), f(r['x']))), 1):
            r['number'] = i
    return sorted(out, key=lambda r: (CABS.index(r['cabinet']), r['number']))


def glands(T):
    """[(cabinet, size, what goes through)]: mains, heaters and earth have a gland each. Motor, 24 V and signal cables go through the brushes."""
    out = [('power', 'M32', 'supply of the building, 5 x 6 mm2 or more')]
    for c in T['cables']:
        if not c['kind'].startswith('mains') and not re.search(r'x 2\.5 mm2', c['kind']):
            continue
        for s in ('starts_at', 'goes_to'):
            d = c[s]
            cab = 'power' if d.startswith(('power', 'P-')) else d[:2] if d[:3] in ('D1 ', 'D2 ') else None
            if cab:
                out.append((cab, 'M20', f"{c['cable']}, {c['carries']}"))
    far = C.OrderedDict()
    for w in T['connections']:
        if m := re.match(r'cable (W[^,]*), ', w['use']):
            far[m[1]] = max(f(w['mm2']) if re.fullmatch(r'[\d.]+', str(w['mm2'])) else 0, far.get(m[1], 0))
    out += [('power', 'M32' if k == 'W FC' else 'M20', f'cable {k} to the cells cabinet') for k, q in far.items() if q >= 1.5]  # fmt: skip
    for r in T['earth']:
        if r['part'].startswith(('bar in D', 'frame bar')) and r['to'] == 'bar in power':
            out.append(('power', 'M20', f"earth of {r['part']}, {say(f(r['mm2']))} mm2"))
            if r['part'].startswith('bar in D'):
                out.append((r['part'][7:], 'M20', 'earth to the power cabinet, 10 mm2'))
    return out


def cutouts(T):
    """Rows of cutouts.csv: openings in door and floor, middle of each from the lower left corner seen from outside."""
    out = []
    add = lambda c, on, x, y, w, h, what, how: out.append(dict(cabinet=c, on=on, x=say(x), y=say(y), width=say(w), height=say(h), what=what, how=how))  # fmt: skip

    def screws(c, name, x, y, own='fan M36C'):
        for i, (a, b) in enumerate(cabinets.fan_holes(x, y), 1):
            add(c, 'door', a, b, cabinets.FAN_HOLE, cabinets.FAN_HOLE, f'{name} hole {i}', f'round, screw M4 x 12 of our own {own}. The four stand on a square of {cabinets.FAN_SQUARE} round the middle of the opening')  # fmt: skip

    for r in T['layout']:
        if r['on'] != 'door':
            continue
        x, y = f(r['x']) + f(r['width']) / 2, f(r['y']) + f(r['height']) / 2
        if r['kind'] == 'main switch 63 A':
            add(r['cabinet'], 'door', x, y, 0, 0, r['device'], 'holes from the drilling template in the box of the switch: its data sheet gives only the size of the part')  # fmt: skip
        else:
            q = FAN_CUT if r['kind'] == 'filter fan' else OUT_CUT
            add(r['cabinet'], 'door', x, y, q, q, r['device'], 'square, corners at most 3 mm round, paint the edge')
            screws(r['cabinet'], r['device'], x, y, 'fan M36C' if r['kind'] == 'filter fan' else 'exhaust filter V120')
    for kind, what, y, q, own in (('fan', 'fan', cabinets.FAN_Y, FAN_CUT, 'fan M36C'), ('filter', 'outlet', cabinets.OUT_Y, OUT_CUT, 'exhaust filter V120')):  # fmt: skip
        w, h = cabinets.SIZE['filter fan'][:2]
        for i, x in cabinets.fans_of(CELLS, kind):
            add(
                CELLS,
                'door',
                x + w / 2,
                y + h / 2,
                q,
                q,
                f'{CELLS} {what} {i}',
                'square, corners at most 3 mm round, paint the edge',
            )
            screws(CELLS, f'{CELLS} {what} {i}', x + w / 2, y + h / 2, own)
    G = glands(T)
    for c in CABS:
        for i, x in enumerate((130, 290)):
            add(c, 'floor', x, 220, *BRUSH_CUT, f'brush entry {i + 1}', 'motor, 24 V and signal cables, network leads')
        x, y = 420, 250
        for _, s, what in sorted((g for g in G if g[0] == c), key=lambda g: g[1], reverse=True):
            add(c, 'floor', x, y, GLAND[s], GLAND[s], f'cable gland {s}', what)
            x += PITCH + 15 * (s == 'M32')
            if x > FLOOR[0] - 40:
                x, y = 420 if y > 150 else 60, y - PITCH
    return out


def labels(T, W):
    """Rows of labels.csv: what to print, how often, and where it goes."""
    out = []
    add = lambda c, kind, text, n, where: out.append(dict(cabinet=c, kind=kind, text=text, pieces=n, where=where))
    for c in CABS:
        add(c, 'cabinet', {'power': 'Power and safety'}.get(c, f'Drives {c}'), 1, 'outside on the door')
        for r in T['layout']:
            if r['cabinet'] == c and r['state'] == 'in place' and r['kind'] not in STRIPS:
                add(c, 'device', r['device'], 1, f"beside the device, {r['on']}")
        strips = C.Counter(r['device'].rpartition(':')[0] for r in T['layout'] if r['cabinet'] == c and r['state'] == 'in place' and r['kind'] in STRIPS)  # fmt: skip
        for s, n in sorted(strips.items()):
            add(c, 'strip', s, 1, 'end stop at the left of the strip')
            add(c, 'terminal tag', ', '.join(sorted((r['device'].rpartition(':')[2] for r in T['layout'] if r['cabinet'] == c and r['state'] == 'in place' and r['device'].rpartition(':')[0] == s and r['kind'] in STRIPS), key=lambda t: (len(t), t))), n, f'on the terminals of {s}')  # fmt: skip
        for text, where in WARN:
            add(c, 'warning', text, 1, where)
        for w in W:
            if w['cabinet'] == c and w['kind'] in ('single wire', 'core of a cable') and w['mm2'] != 'cable':
                add(c, 'wire', w['label_at_both_ends'], 2 if w['kind'] == 'single wire' else 1, 'both ends' if w['kind'] == 'single wire' else 'end in the cabinet')  # fmt: skip
    for k in T['cables']:
        add('', 'cable', k['cable'], 2, f"both ends, {k['kind']}")
    for k in T['bus']:
        add('', 'cable', k['run'], 2, 'both ends, RS485')
    return out


WARN = (
    ('400 V. Open only with the building supply switched off and locked', 'outside on the door'),
    ('Terminals with 230 or 400 in their name carry mains. All others carry 48 V or less', 'inside on the door'),
)


# ---------------------------------------------------------------- what to buy


def need(T):
    """{(kind, size, colour): quantity} from the lists. Metres and pieces with 15 % spare are rounded by first_order.py."""
    n = C.Counter()
    for w in T['wires']:
        if w['kind'] == 'single wire':
            many, q = (2, '0.5') if w['mm2'] == cabinets_two() else (1, w['mm2'])
            n['wire', q, w['colour']] += many * float(w['length_m'])
        if w['kind'] in ('single wire', 'core of a cable'):
            for s in ('end_from', 'end_to'):
                if m := re.fullmatch(r'(twin )?ferrule (.*) mm2(, one for wire \S+ as well)?', w[s]):
                    n['ferrule', (m[1] or '') + m[2], ''] += 0.5 if m[3] else 1
    for r in T['feeds']:  # the far ends of the cables to the rails and boards
        if r['goes_to'].startswith('rail '):
            n['ferrule', size(r['cable_mm2']), ''] += 2
    for r in table('Electrical/Safety/wiring.csv'):  # buttons, lamps, locks and smoke alarms
        n['ferrule', PAIR.get(size(r['mm2']), size(r['mm2'])), ''] += r['cable'] != 'cabinet'
    L = [r for r in T['layout'] if r['state'] == 'in place' and r['kind'] in STRIPS]
    for r in L:
        n['terminal', '10' if r['kind'] == 'mains terminal' else '2.5', ''] += 1
    for (c, s), k in C.Counter(
        (r['cabinet'], r['device'].rpartition(':')[0]) for r in L if joined(r['device'])
    ).items():
        big = s in ('X230N',)
        n['bridge', '10' if big else '2.5', ''] += math.ceil((k - 1) / (4 if big else 9))
    for r in T['earth']:
        if f(r['mm2']) == 10:
            n['earth wire', '10', 'green-yellow'] += 6.0 if 'frame bar' in r['part'] else 5.0
    for _, s, _ in glands(T):
        n['gland', s, ''] += 1
    n['bus', BUS_CABLE, ''] = sum(f(r['length_m']) for r in T['bus'])
    return n


def joined(device):
    """Is this a terminal of a strip that a bridge joins? X400, X230, X24R and XS are single terminals with a number each."""
    return device.rpartition(':')[0] not in ('X400', 'X230', 'X24R', 'XS')


# ---------------------------------------------------------------- circuit diagram

ROWS, TOP, HIGH = 25, 272.0, 10.2  # rows of a sheet, the first one, mm from row to row


def field_contacts():
    """{(device, terminal): terminal} of buttons, locks, alarms and relays of the safety circuit."""
    out = C.defaultdict(list)
    for r in table('Electrical/Safety/contacts.csv'):
        out[r['device'], r['terminal_a']].append(r['terminal_b'])
        out[r['device'], r['terminal_b']].append(r['terminal_a'])
    return out


def inside(kind, d, t, safe):
    """[(terminal, sign)]: where the current goes on in the device from terminal t."""
    if m := re.fullmatch(r'(\d)/L(\d)', t):
        return [(f'{2 * int(m[2])}/T{m[2]}', 'contact')]
    if m := re.fullmatch(r'(\d)/T(\d)', t):
        return [(f'{2 * int(m[2]) - 1}/L{m[2]}', 'contact')]
    if (d, t) in safe:
        return [(x, 'contact') for x in safe[d, t]]
    if kind == 'mains filter' and t != 'PE':
        return [(t.removesuffix("'") if t.endswith("'") else t + "'", 'box')]
    if kind.startswith(('breaker', 'residual', 'DC breaker', 'main switch')):
        if t in ('N', "N'"):
            return [("N'" if t == 'N' else 'N', 'breaker')]
        return [(str(int(t) + (1 if int(t) % 2 else -1)), 'breaker')]
    if kind == 'fuse block 12':
        return [('+', 'fuse')] if t.isdigit() else [('-', 'line')] if t.startswith('zero ') else []
    if kind == 'relay board 16' and (m := re.fullmatch(r'(IN|NO)(\d+)', t)):
        return [(('NO' if m[1] == 'IN' else 'IN') + m[2], 'relay')]
    if d.startswith('home '):
        return [({'C': 'NO', 'NO': 'C', '+': 'out', 'out': '+'}.get(t, t), 'contact')]
    if d.startswith('motor ') and t in ('brake +', 'brake -'):
        return [('brake -' if t == 'brake +' else 'brake +', 'coil')]
    return []


def paths(T, W):
    """The wires in ways of the current: each way is [(wire, turned round)], signs between them. Every wire is in one way."""
    L, safe = seats(T), field_contacts()
    at = C.defaultdict(list)
    node = {}
    for w in W:
        for s in ('from', 'to'):
            q = seat(L, w, s)
            k = (*(q or ('field', w[s + '_device'])), w[s + '_terminal'])
            node[w['wire'], s] = k
            at[k].append((w, s))
    left = {w['wire'] for w in W}
    far = {'from': 'to', 'to': 'from'}

    def on(k):
        """The next wire behind the point k: (wire, side where it starts, terminal, sign)."""
        c, d, t = k
        kind = L[c, d]['kind'] if (c, d) in L else ''
        name = d.rpartition(':')[0] if kind in STRIPS else d
        for t2, sign in inside(kind, name, t, safe):
            for w, s in at.get((c, d, t2), []):
                if w['wire'] in left:
                    return w, s, (t2, sign)
        if kind in STRIPS and joined(d) or d.startswith('PE') or d == 'X0B':
            return None
        for w, s in at[k]:
            if w['wire'] in left:
                return w, s, (t, 'terminal' if kind in STRIPS else 'line')
        return None

    out = []
    for w in W:
        if w['wire'] not in left:
            continue
        left.discard(w['wire'])
        way_ = [(w, 'from', None)]  # wire, side at the left, sign in front of it
        k = node[w['wire'], 'from']
        head = []
        while q := on(k):  # back to where it comes from
            x, s, sign = q
            left.discard(x['wire'])
            head.append((x, far[s], sign))
            k = node[x['wire'], far[s]]
        # the signs of the way back stand behind their wire: move each one in front of the next wire
        back = [(x, s, None) for x, s, _ in reversed(head)]
        signs = [sign for _, _, sign in reversed(head)]
        way_ = back + way_
        for i, sign in enumerate(signs, 1):
            x, s, _ = way_[i]
            way_[i] = (x, s, sign[1])
        k = node[w['wire'], 'to']
        while q := on(k):
            x, s, sign = q
            left.discard(x['wire'])
            way_.append((x, s, sign[1]))
            k = node[x['wire'], far[s]]
        for i in range(0, len(way_), 6):
            out.append(way_[i : i + 6])
    return out, node, L


GROUPS = {
    'power': (
        ('Main path, 400 V', r'mains in|earth of the (building|filter)|everything that a stop|both contactors in series'),
        ('Residual current devices and breakers', r'^neutral$|^behind both contactors$|^stays on in a stop$|^' + cabinets.LOOP + r'|beside the fuse blocks'),
        ('Feed and signals of the cells cabinet', r'Cells wire'),
        ('230 V: supplies, D1 and D2, oven, sockets', r'^supply 230 V|cable 3 x 1\.5|^earth$'),
        ('Supply of 48 V for the heaters', r'48 V for the heaters|[Hh]eat'),
        ('Zero of 24 V', r'^zero |bar to the comb'),
        ('RS485 lines, network, thermometers', r'RS485|network|thermometer'),
        ('24 V: fuse blocks and feeds of the rails', r' logic| switched'),
        ('24 V: brakes and own drives of D1 and D2', r'brakes|own drives'),
        ('24 V and 12 V inside the cabinet, fans', r''),
    ),
    'D': (
        ('230 V, supplies and groups of 48 V', r'supply 230 V|power cabinet, D|earth of the cable|servo drives|48 V|braking'),
        ('24 V from the power cabinet, relay boards', r'brakes|relay board|own drives|plus of the home|zero of brakes|fan'),
        ('EtherCAT from drive to drive', r'EtherCAT'),
        ('Earth', r'^earth'),
    ),
}  # fmt: skip


def group(c, way_):
    """(place in the order, title) of the sheet for a way of the current."""
    w = way_[0][0]
    if w['safety']:
        k = w['use'].removeprefix('safety circuit: ')
        for i, (title, rule) in enumerate((('stop buttons', 'emergency'), ('doors and locks', r'door|lock|reset'), ('contactors, relays, smoke alarms', r'coil|main contactors|smoke|line may|power is on$|supply|inputs'), ('lamps and horn', ''))):  # fmt: skip
            if re.search(rule, k):
                return 50 + i, 'Safety circuit: ' + title
    if c == 'power':
        for i, (title, rule) in enumerate(GROUPS['power']):
            if any(re.search(rule, x['use']) for x, _, _ in way_):
                return i, title
    text = ' '.join(f"{x['from_device']} {x['to_device']} {x['use']}" for x, _, _ in way_)
    own = re.search(rf'\b({c}-\d+)\b', text)
    for i, (title, rule) in enumerate(GROUPS['D']):
        if any(re.search(rule, x['use']) for x, _, _ in way_) and not (own and i == 0 and not re.search('servo|braking res', w['use'])):  # fmt: skip
            return i, title
    return (10 + int(own[1][3:]) / 100, f'Drive {own[1]}') if own else (9, 'Other wires')


def sheets(T, W):
    """({cabinet: [(title, [(row, half, way)])]}, node, seats). Short ways stand two in a row."""
    Q, node, L = paths(T, W)
    by = C.defaultdict(lambda: C.defaultdict(list))
    for q in Q:
        c = q[0][0]['cabinet']
        by[c][group(c, q)].append(q)
    out = C.OrderedDict()
    for c in CABS:
        out[c], drives = [], []
        for (i, title), ways in sorted(by[c].items()):
            rows, half = [], None
            for q in ways:
                if len(q) <= 2:
                    if half is None:
                        half = len(rows)
                        rows.append([q])
                    else:
                        rows[half].append(q)
                        half = None
                else:
                    rows.append([q])
            if title.startswith('Drive '):
                if drives and len(drives[-1][1]) + len(rows) + 1 <= ROWS:
                    drives[-1][0].append(title[6:])
                    drives[-1][1].extend([[]] + rows)
                else:
                    drives.append(([title[6:]], rows))
                continue
            many = math.ceil(len(rows) / ROWS)
            for k in range(many):
                out[c].append((title + (f', part {k + 1}' if many > 1 else ''), rows[k * ROWS : (k + 1) * ROWS]))
        for names, rows in drives:
            many = math.ceil(len(rows) / ROWS)
            for k in range(many):
                out[c].append(('Drives ' + ', '.join(names) + (f', part {k + 1}' if many > 1 else ''), rows[k * ROWS : (k + 1) * ROWS]))  # fmt: skip
    return out, node, L


FRONT = 5  # sheets before the first circuit diagram: contents, plate, door, floor, drill holes


def sheets_of(T, W):
    """{wire: 'sheet.row'} in the PDF of its cabinet."""
    S, _, _ = sheets(T, W)
    out = {}
    for c, L in S.items():
        for n, (_, rows) in enumerate(L, FRONT + 1):
            for r, half in enumerate(rows, 1):
                for q in half:
                    for w, _, _ in q:
                        out[w['wire']] = f'{c} {n}.{r}'
    return out


def tables(T, P):
    """Adds the tables to T."""
    T['bus'] = bus(P, T)
    T['wires'] = wires(T)
    T['drilling'], T['cutouts'] = drilling(T), cutouts(T)
    T['labels'] = labels(T, T['wires'])
    return T


# ---------------------------------------------------------------- drawings

MM = 72 / 25.4
A3 = (420, 297)
INK = {'light blue': (0.1, 0.6, 0.9), 'blue': (0, 0.2, 0.7), 'white-blue': (0, 0.2, 0.7), 'green-yellow': (0, 0.55, 0.2), 'brown': (0.5, 0.3, 0.1), 'red': (0.8, 0, 0)}  # fmt: skip
NOTE = 'Drawn by design/src/first_cabinet.py from the lists in design/FirstLine/Electrical. Calculated, nothing is built. Not checked by an electrician, not released.'  # fmt: skip


@functools.lru_cache(maxsize=None)
def width(text, font, size):
    import pymupdf

    return pymupdf.get_text_length(text, font, size)


class Sheet:
    """A page of size A3 in mm, y upwards. It keeps what to draw, and Book.save draws it in one stream: a page with a thousand texts is slow otherwise."""

    def __init__(s, book, title):
        import pymupdf

        s.m, s.todo = pymupdf, []
        book.pages.append((s, title))
        s.box(5, 5, 410, 287, 1)

    def at(s, x, y):
        return s.m.Point(x * MM, (A3[1] - y) * MM)

    def line(s, x0, y0, x1, y1, w=0.5, col=(0, 0, 0), dash=None):
        s.todo.append(('draw_line', (s.at(x0, y0), s.at(x1, y1)), dict(color=col, width=w, dashes=dash)))

    def box(s, x, y, w, h, line=0.5, fill=None, dash=None, col=(0, 0, 0)):
        s.todo.append(('draw_rect', (s.m.Rect(s.at(x, y + h), s.at(x + w, y)),), dict(color=col, width=line, fill=fill, dashes=dash)))  # fmt: skip

    def ring(s, x, y, r, fill=None, w=0.5):
        s.todo.append(('draw_circle', (s.at(x, y), r * MM), dict(color=(0, 0, 0), width=w, fill=fill)))

    def wide(s, t, size, bold=False):
        return width(t, 'hebo' if bold else 'helv', size) / MM

    def text(s, x, y, t, size=6, mid=False, bold=False, room=None, col=(0, 0, 0), turn=False):
        """room: mm that it may take. A text that is too long gets smaller, down to 60 %, then it is cut in two lines."""
        t = str(t)
        if room and s.wide(t, size, bold) > room:
            small = max(size * room / s.wide(t, size, bold), size * 0.6)
            if s.wide(t, small, bold) > room and ' ' in t and not turn:
                k = min((i for i, ch in enumerate(t) if ch in ' '), key=lambda i: abs(i - len(t) / 2))
                s.text(x, y + small * 0.42, t[:k], small, mid, bold, room, col)
                s.text(x, y, t[k + 1 :], small, mid, bold, room, col)
                return
            size = small
        w = s.wide(t, size, bold)
        p = s.at(x - w / 2 if mid and not turn else x, y - w / 2 if mid and turn else y)
        s.todo.append(('insert_text', (p, t), dict(fontsize=size, fontname='hebo' if bold else 'helv', color=col, rotate=90 if turn else 0)))  # fmt: skip

    def ink(s, page):
        shape = page.new_shape()
        for what, args, how in s.todo:
            if what == 'insert_text':
                shape.insert_text(*args, **how)
            else:
                getattr(shape, what)(*args)
                shape.finish(**how)
        shape.commit()


class Book:
    def __init__(s, cab):
        import pymupdf

        s.doc, s.pages, s.cab = pymupdf.open(), [], cab

    def sheet(s, title):
        return Sheet(s, title)

    def save(s, path):
        name = {'power': 'power and safety'}.get(s.cab, s.cab)
        for i, (q, title) in enumerate(s.pages, 1):
            q.text(10, 285, f'Cabinet {name}: {title}', 11, bold=True)
            q.text(410 - q.wide(t := f'Sheet {i} of {len(s.pages)}', 9), 285, t, 9)
            q.text(10, 7.5, NOTE, 6)
            q.ink(s.doc.new_page(width=A3[0] * MM, height=A3[1] * MM))
        s.doc.set_metadata({'title': f'Assembler, first line, cabinet {name}'})
        s.doc.save(path, garbage=3, deflate=True, no_new_id=True)
        s.doc.close()


def table_on(q, x, y, head, rows, widths, size=5.5, step=3.6):
    for t, dx in zip(head, widths):
        q.text(x + dx, y, t, size, bold=True)
    for i, r in enumerate(rows, 1):
        for k, (t, dx) in enumerate(zip(r, widths)):
            room = (widths[k + 1] - dx - 1) if k + 1 < len(widths) else None
            q.text(x + dx, y - i * step, t, size, room=room)


def frames(T, c):
    return [r for r in T['layout'] if r['cabinet'] == c]


def plate_sheet(book, T, c):
    q = book.sheet('plate, scale 1 : 5, seen from the front, mm from the lower left corner of the plate')
    k, X, Y = 0.2, 22, 22
    for d in table('Electrical/Cabinets/ducts.csv'):
        if d['cabinet'] == c:
            q.box(X + f(d['x']) * k, Y + f(d['y']) * k, f(d['width']) * k, f(d['height']) * k, 0.3, (0.92, 0.92, 0.92), col=(0.6, 0.6, 0.6))  # fmt: skip
    q.box(X, Y, PLATE[0] * k, PLATE[1] * k, 1)
    for x in range(0, PLATE[0] + 1, 50):
        q.line(X + x * k, Y - 1, X + x * k, Y - (3 if x % 100 == 0 else 2), 0.3)
        if x % 100 == 0:
            q.text(X + x * k, Y - 6, x, 5, mid=True)
    for y in range(0, PLATE[1] + 1, 50):
        q.line(X - 1, Y + y * k, X - (3 if y % 100 == 0 else 2), Y + y * k, 0.3)
        if y % 100 == 0:
            q.text(X - 10, Y + y * k - 0.7, y, 5)
    strips, rows = C.OrderedDict(), []
    for r in frames(T, c):
        x, y, w, h = (f(r[n]) for n in ('x', 'y', 'width', 'height'))
        if r['on'] == 'plate':
            here = r['state'] == 'in place'
            q.box(X + x * k, Y + y * k, w * k, h * k, 0.4, None if here else (0.97, 0.97, 0.97), None if here else '[1 1]')  # fmt: skip
        if r['kind'] in STRIPS:
            strips.setdefault((r['device'].rpartition(':')[0], y, h, r['kind']), []).append(r)
            continue
        if r['kind'] == 'thermometer':
            q.ring(X + (x + w / 2) * k, Y + (y + h / 2) * k, w / 2 * k)
            q.text(X + (x + w + 4) * k, Y + (y + h / 2) * k - 0.7, 'thermometer', 4)
        if r['on'] == 'plate':
            tall = w * k < 13
            q.text(X + (x + w / 2) * k + (0.7 if tall else 0), Y + (y + h / 2) * k - (0 if tall else 0.7), r['device'], 4.6 if min(w, h) > 30 else 4, mid=True, turn=tall, room=(h if tall else w) * k - 0.6)  # fmt: skip
        rows.append((r['device'], r['kind'], r['on'], say(x), say(y), f'{w:g} x {h:g} x {f(r["depth"]):g}', '' if r['state'] == 'in place' else 'stays empty'))  # fmt: skip
    for (s, y, h, kind), R in strips.items():
        a, b = min(f(r['x']) for r in R), max(f(r['x']) + f(r['width']) for r in R)
        on = [r for r in R if r['state'] == 'in place']
        turn = (b - a) * k < 9
        q.text(X + (a + b) / 2 * k + (0.6 if turn else 0), Y + (y + h / 2) * k - (0 if turn else 0.6), s, 4, mid=True, turn=turn)  # fmt: skip
        rows.append((f'{s}, {len(on)} of {len(R)} terminals', kind, 'plate', say(a), say(y), f'{b - a:.1f} x {h:g}', '' if on else 'stays empty'))  # fmt: skip
    rows.sort(key=lambda r: (r[2], -float(r[4]), float(r[3])))
    if len(rows) > 100:
        raise ValueError(f'{c}: {len(rows)} rows for the list beside the plate')
    table_on(q, 182, 276, ('device', 'kind', 'on', 'x', 'y', 'size', ''), rows, (0, 45, 90, 110, 125, 140, 175), min(5.5, 440 / len(rows)), min(3.6, 262 / len(rows)))  # fmt: skip


def door_sheet(book, T, c):
    what = (
        'door seen from outside and side walls seen from inside'
        if c != CELLS
        else 'door of the cells cabinet, a cabinet of its own, seen from outside'
    )
    q = book.sheet(f'{what}, scale 1 : 5, mm from the lower left corner')
    k, X, Y = 0.2, 15, 28
    q.box(X, Y, DOOR[0] * k, DOOR[1] * k, 1)
    q.text(X, Y - 5, f'Door {DOOR[0]} x {DOOR[1]}. The plate stands {EDGE} mm behind each edge.', 6)
    q.text(X, Y - 9, f'Round each opening four holes Ø{cabinets.FAN_HOLE:g} on a square of {cabinets.FAN_SQUARE}, same middle: screws M4 x 12 of our own fan M36C below and of our exhaust filter V120 above.', 6)  # fmt: skip
    for r in T['cutouts']:
        if r['cabinet'] != c or r['on'] != 'door':
            continue
        x, y, w, h = (f(r[n]) for n in ('x', 'y', 'width', 'height'))
        if ' hole ' in r['what']:
            q.ring(X + x * k, Y + y * k, w / 2 * k)
            continue
        part = next((d for d in frames(T, c) if d['device'] == r['what']), None)
        pw, ph = (f(part['width']), f(part['height'])) if part else cabinets.SIZE['filter fan'][:2]
        q.box(X + (x - pw / 2) * k, Y + (y - ph / 2) * k, pw * k, ph * k, 0.4, dash='[2 1]')
        if w:
            q.box(X + (x - w / 2) * k, Y + (y - h / 2) * k, w * k, h * k, 0.8)
        q.line(X + (x - 12) * k, Y + y * k, X + (x + 12) * k, Y + y * k, 0.3)
        q.line(X + x * k, Y + (y - 12) * k, X + x * k, Y + (y + 12) * k, 0.3)
        q.text(
            X + x * k, Y + (y - ph / 2) * k - 3, f"{r['what']}: {f'{w:g} x {h:g}' if w else 'template'}", 5, mid=True
        )
        q.text(X + x * k, Y + (y - ph / 2) * k - 5.5, f'middle at {x:g} / {y:g}', 5, mid=True)
    if c == CELLS:
        return  # design/Electrical/Cells/layout.csv has what stands on its walls
    for n, (wall, x0) in enumerate((('side wall', 195), ('right wall', 280))):
        q.box(x0, Y, FLOOR[1] * k, DOOR[1] * k, 1)
        q.text(x0, Y - 5, ('Left' if not n else 'Right') + ' side wall, x counts from the door', 6)
        for r in frames(T, c):
            if r['on'] == wall:
                x, y, w, h = (f(r[m]) for m in ('x', 'y', 'width', 'height'))
                off = r['state'] != 'in place'
                q.box(x0 + x * k, Y + (y + EDGE) * k, w * k, h * k, 0.4, dash='[1 1]' if off else None)
                q.text(x0 + (x + w / 2) * k, Y + (y + EDGE + h / 2) * k - 0.7, r['device'] + (' empty' if off else ''), 5, mid=True, room=w * k + 14)  # fmt: skip


def floor_sheet(book, T, c):
    q = book.sheet('floor 1 : 3, seen from below with the door at the bottom, mm from the lower left corner')
    k, X, Y = 1 / 3, 20, 165
    q.box(X, Y, FLOOR[0] * k, FLOOR[1] * k, 1)
    R = [r for r in T['cutouts'] if r['cabinet'] == c and r['on'] == 'floor']
    for i, r in enumerate(R, 1):
        x, y, w, h = (f(r[n]) for n in ('x', 'y', 'width', 'height'))
        if 'gland' in r['what']:
            q.ring(X + x * k, Y + y * k, w / 2 * k)
        else:
            q.box(X + (x - w / 2) * k, Y + (y - h / 2) * k, w * k, h * k, 0.8)
        q.text(X + x * k, Y + y * k - 0.8, i, 5, mid=True)
    half = math.ceil(len(R) / 2)
    for j, part in enumerate((R[:half], R[half:])):
        table_on(q, 20 + 195 * j, 152, ('no', 'opening', 'x', 'y', 'size', 'for'), [(i + half * j, r['what'], r['x'], r['y'], f"{r['width']} x {r['height']}" if 'brush' in r['what'] else f"round {r['width']}", r['how']) for i, r in enumerate(part, 1)], (0, 8, 36, 46, 56, 78), step=4)  # fmt: skip


def hole_sheet(book, T, c):
    q = book.sheet('drill holes of the plate, scale 1 : 5, mm from the lower left corner of the plate')
    k, X, Y = 0.2, 22, 22
    q.box(X, Y, PLATE[0] * k, PLATE[1] * k, 1)
    for x, y, w in rails(T, c):
        q.box(X + x * k, Y + (y - 17.5) * k, w * k, 35 * k, 0.3, (0.94, 0.94, 0.94))
    R = [r for r in T['drilling'] if r['cabinet'] == c]
    for r in R:
        x, y = X + f(r['x']) * k, Y + f(r['y']) * k
        q.line(x - 1.2, y, x + 1.2, y, 0.3)
        q.line(x, y - 1.2, x, y + 1.2, 0.3)
        q.ring(x, y, 0.5)
        q.text(x + 0.8, y + 0.7, r['number'], 3.6)
    many = 76
    if len(R) > 4 * many:
        raise ValueError(f'{c}: {len(R)} holes for the list')
    for j in range(0, len(R), many):
        table_on(q, 180 + 59 * (j // many), 276, ('no', 'x', 'y', 'thread', 'holds'), [(r['number'], r['x'], r['y'], r['hole'].partition(',')[0], r['holds']) for r in R[j : j + many]], (0, 7, 15, 24, 32, 58), 4.5, 3.4)  # fmt: skip
    q.text(180, 9.5, f'M4: {BY_PART}. All threads: drilling.csv', 5.5)


def end_sign(q, x, y, name, t, kind, out, room):
    """The sign at the left or right end of a way."""
    side = 1 if out else -1
    if kind in STRIPS:
        q.ring(x + side * 0.9, y, 0.9)
        label = f"{name.rpartition(':')[0]}:{t}"
    elif name.startswith('PE') or name == 'X0B':
        q.line(x, y, x + side * 1.5, y)
        for i, h in enumerate((2.0, 1.3, 0.6)):
            q.line(x + side * (1.5 + 0.7 * i), y - h, x + side * (1.5 + 0.7 * i), y + h)
        label = f'{name}:{t}'
    else:
        q.box(x if out else x - 2.4, y - 1.6, 2.4, 3.2, dash='[1.5 1]' if not kind else None)
        label = f'{name}:{t}'
    a = x + side * 3.6
    q.text(a if out else a - min(room, q.wide(label, 5.2)), y - 0.7, label, 5.2, room=room)


def joint(q, x, y, sign, name, a, b, note=''):
    """The sign where the current goes through a device, 16 mm wide around x."""
    r = 5
    if sign in ('terminal', 'line'):
        q.line(x - r, y, x + r, y)
        q.ring(x, y, 0.9, fill=(1, 1, 1) if sign == 'terminal' else (0, 0, 0))
    elif sign == 'fuse':
        q.line(x - r, y, x + r, y)
        q.box(x - 2.6, y - 1, 5.2, 2)
    elif sign in ('box', 'coil', 'relay'):
        q.line(x - r, y, x - 3, y)
        q.line(x + 3, y, x + r, y)
        q.box(x - 3, y - 1.8, 6, 3.6)
        if sign == 'relay':
            q.line(x - 3, y - 1.8, x + 3, y + 1.8, 0.3)
    else:  # contact and breaker
        q.line(x - r, y, x - 2.2, y)
        q.line(x - 2.2, y, x + 1.8, y + 1.9)
        q.line(x + 2.2, y, x + r, y)
        if sign == 'breaker':
            q.line(x + 1.6, y - 0.7, x + 2.8, y + 0.7)
            q.line(x + 1.6, y + 0.7, x + 2.8, y - 0.7)
    q.text(x, y + 2.7, name + note, 5, mid=True, room=26)
    if a or b:
        q.text(x, y - 3.4, f'{a}  {b}' if a != b else a, 4.6, mid=True, room=24)


def circuit_sheets(book, T, c, S, node, L, seen):
    """seen: {device: [positions]} of the cabinet, for the cross references."""
    fuse = {(r['block'], str(r['number'])): f(r['fuse_A']) for r in T['terminals']}
    cable = {w['wire']: w['cable'] for w in T['wires']}
    kind = lambda k: L[k[0], k[1]]['kind'] if (k[0], k[1]) in L else ''
    far = {'from': 'to', 'to': 'from'}
    for n, (title, rows) in enumerate(S, FRONT + 1):
        q = book.sheet(title)
        for r, half in enumerate(rows, 1):
            y = TOP - HIGH * (r - 1) - 3
            q.text(7, y - 0.8, r, 6, bold=True)
            pos = f'{n}.{r}'
            for h, way_ in enumerate(half):
                x = 14 + 203 * h
                full = 200 if len(way_) <= 2 else 400
                room = 36 if len(way_) > 1 or full == 400 else 60
                step = (full - 2 * room - 14) / len(way_)
                w0, s0, _ = way_[0]
                k = node[w0['wire'], s0]
                xx = x + room + 3
                show = lambda k: (k[1] if k[0] in ('field', c) else f'{k[0]} {k[1]}')
                end_sign(q, xx, y, show(k), k[2], kind(k), False, room)
                see(q, xx - 3.6, y, k, seen, pos, c, True)
                for i, (w, s, sign) in enumerate(way_):
                    if i:
                        k1 = node[way_[i - 1][0]['wire'], far[way_[i - 1][1]]]
                        k2 = node[w['wire'], s]
                        name = show(k2).rpartition(':')[0] if kind(k2) in STRIPS else show(k2)
                        amp = fuse.get((k2[1], k2[2]), fuse.get((k1[1], k1[2])))
                        joint(q, xx, y, sign, name, k1[2], k2[2], f', {amp:g} A' if sign == 'fuse' and amp else '')
                    a, b = xx + (5 if i else 0), xx + step - (5 if i < len(way_) - 1 else 0)
                    q.line(a, y, b, y, 0.9 if w['mm2'] in ('6', '10') else 0.6, INK.get(w['colour'], (0, 0, 0)), '[3 1.5]' if w['colour'] == 'white-blue' else None)  # fmt: skip
                    q.text((a + b) / 2, y + 0.8, f"w{w['wire']}", 5, mid=True, bold=True)
                    q2 = f"{w['mm2']} {w['colour']}" if w['mm2'] != w['colour'] else w['mm2']
                    q.text((a + b) / 2, y - 2.6, q2 + (f", {cable[w['wire']]}" if cable.get(w['wire']) else ''), 4.4, mid=True, room=b - a)  # fmt: skip
                    xx += step
                w9, s9, _ = way_[-1]
                k = node[w9['wire'], far[s9]]
                end_sign(q, xx, y, show(k), k[2], kind(k), True, room)
                see(q, xx + 4, y, k, seen, pos, c)
        q.text(290, 7.5, 'w12: number of the wire, on both its ends. 4.7: go on at sheet 4, row 7', 6)


def see(q, x, y, k, seen, pos, c, left=False):
    """Where else this device is drawn: first the same terminal, then the others."""
    if k[0] not in (c, 'field'):
        return
    name = k[1].rpartition(':')[0] if (k[1].rpartition(':')[0], '') in seen else k[1]
    more = [p for p in seen.get((name, k[2]), []) if p != pos] + [p for p in seen.get((name, ''), []) if p != pos]
    more = list(dict.fromkeys(more))[:3]
    if more:
        t = 'see ' + ', '.join(more)
        q.text(x - q.wide(t, 4.2) if left else x, y - 3.4, t, 4.2, col=(0.35, 0.35, 0.35))


def positions(S, node, L):
    """{(device, terminal or ''): [sheet.row]} in one cabinet."""
    seen = C.defaultdict(list)
    for n, (_, rows) in enumerate(S, FRONT + 1):
        for r, half in enumerate(rows, 1):
            for way_ in half:
                for w, _, _ in way_:
                    for s in ('from', 'to'):
                        c, d, t = node[w['wire'], s]
                        d = d.rpartition(':')[0] if (c, d) in L and L[c, d]['kind'] in STRIPS else d
                        for k in ((d, t), (d, '')):
                            if (p := f'{n}.{r}') not in seen[k]:
                                seen[k].append(p)
    return seen


def lists(book, T, c, seen):
    """Devices with their cross references, single wires, labels."""
    kinds = {}
    for r in frames(T, c):
        if r['state'] == 'in place':
            d = r['device'].rpartition(':')[0] if r['kind'] in STRIPS else r['device']
            kinds.setdefault(d, r)
    R = []
    for d, r in sorted(kinds.items()):
        p = seen.get((d, ''), [])
        R.append((d, r['kind'], f"{r['on']} {say(f(r['x']))} / {say(f(r['y']))}", ', '.join(p[:14]) + (f' and {len(p) - 14} more' if len(p) > 14 else '')))  # fmt: skip
    pages = lambda R, title, head, wide, cols, size=5.2, step=3.7: [
        [table_on(q, 10 + 400 / cols * j, 276, head, R[i + j * 70 : i + (j + 1) * 70], wide, size, step) for j in range(cols) if R[i + j * 70 :]]  # fmt: skip
        for i in range(0, len(R), 70 * cols)
        for q in [book.sheet(title)]
    ]
    pages(R, 'devices and where they are drawn (sheet.row)', ('device', 'kind', 'place x / y', 'drawn at'), (0, 34, 72, 100), 2)  # fmt: skip
    W = [w for w in T['wires'] if w['cabinet'] == c and w['kind'] == 'single wire']
    e = lambda w, s: w[f'end_{s}'].replace('ferrule ', 'f ').replace(' mm2', '')
    pages([(w['wire'], f"{w['from_device']}:{w['from_terminal']}", f"{w['to_device']}:{w['to_terminal']}", f"{w['mm2']} {w['colour']}", w['length_m'], f"{e(w, 'from')} / {e(w, 'to')}", w['route']) for w in W], 'single wires: cut, strip, ferrule (f), label at both ends', ('no', 'from', 'to', 'mm2, colour', 'm', 'ends', 'way'), (0, 9, 42, 75, 100, 109, 128), 2 if W else 1, 4.8)  # fmt: skip
    N = [(r['kind'], r['text'], r['pieces'], r['where']) for r in T['labels'] if r['cabinet'] == c and r['kind'] != 'wire']  # fmt: skip
    n = sum(r['pieces'] for r in T['labels'] if r['cabinet'] == c and r['kind'] == 'wire')
    N.append(('wire', 'numbers of the wires, see the lists of wires', n, 'labels.csv has each one'))
    pages(N, 'labels', ('kind', 'text', 'pieces', 'where'), (0, 18, 98, 108), 2)


def draw(T, folder):
    """Writes power.pdf, D1.pdf and D2.pdf. Returns {cabinet: sheets}."""
    W = every(T)
    S, node, L = sheets(T, W)
    out = {}
    for c in CABS:
        book, seen = Book(c), positions(S[c], node, L)
        q = book.sheet('sheets of this drawing')
        plate_sheet(book, T, c)
        door_sheet(book, T, c)
        floor_sheet(book, T, c)
        hole_sheet(book, T, c)
        if len(book.pages) != FRONT:
            raise ValueError('the sheets before the circuit diagram are not as many as FRONT says')
        circuit_sheets(book, T, c, S[c], node, L, seen)
        lists(book, T, c, seen)
        if c == 'power':
            door_sheet(book, T, CELLS)
        for i, (_, title) in enumerate(book.pages, 1):
            q.text(20 + 195 * ((i - 1) // 40), 268 - 5.5 * ((i - 1) % 40), f'{i}   {title}', 7.5)
        T_ = [w for w in T['wires'] if w['cabinet'] == c]
        for i, t in enumerate((
            'Rules for this cabinet',
            'Terminals with 230 or 400 in their name carry mains. All others carry 48 V or less.',
            'Black: mains and 48 V. Light blue: neutral. Blue: plus of 24 V and 12 V. White-blue: zero of 24 V and 12 V, from 2.5 mm2 up blue wire with a white sleeve on both ends. Green-yellow: earth.',
            'Mains wires go through the left duct, all others through the right one. Two wires at most in one clamp.',
            f"{sum(w['kind'] == 'single wire' for w in T_)} single wires, {sum(w['kind'] == 'core of a cable' for w in T_)} cores of cables, {sum(w['kind'] == 'lead' for w in T_)} leads end here.",
            *['The plus lead of the batteries of G9 has an in-line fuse of 10 A, as the maker of the module recommends.'] * (c == 'power'),
            'Before the first start the electrician checks this drawing against the cabinet, wire by wire: Papers/Electrician.',
        )):  # fmt: skip
            q.text(20, 45 - 5.5 * i, t, 7.5, bold=not i)
        out[c] = len(book.pages)
        book.save(str(pathlib.Path(folder) / f'{c}.pdf'))
    return out


def main():
    import first_places
    import first_wire

    T = first_wire.design(first_places.Places())
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else H / 'FirstLine/Electrical'
    print(draw(T, folder))


if __name__ == '__main__':
    main()
