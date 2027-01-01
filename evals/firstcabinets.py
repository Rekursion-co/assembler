"""Can somebody build and buy the three cabinets of the first line from the lists in design/FirstLine/Electrical? A second look at the lists of first_wire.py,
first_cabinet.py and first_order.py. It reads the files and uses nothing of those programs.

    names      no device, wire number or mains strip that could be taken for another one
    ends       every end of a wire sits on a device that is in its place, and every device in its place has a wire
    clamps     two wires at most in a clamp, one under each screw of a bar
    room       nothing stands on something else, on a duct or beside the plate
    lines      every port of the RS485 adapter reaches all rails of its line, and the safety module is on the line that run.py asks
    loads      no supply, breaker or phase carries more than it may
    fuses      every wire carries what the fuse or supply before it lets through
    bought     everything in the layout, every metre of wire and every ferrule is on the order list
    cells      the feed and the safety links of the cells cabinet are there, as the lists of the cells say
    drawings   every device, wire number and hole stands in the drawing of its cabinet

python firstcabinets.py          exit code 0 if nothing is wrong
python firstcabinets.py --test   plants mistakes in copies of the lists, each has to be noticed
"""

import collections as C
import copy
import csv
import pathlib
import re
import sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1] / 'design'
E = 'FirstLine/Electrical/'
CABS = ('power', 'D1', 'D2')
PLATE = (750, 1150)  # mm, mounting plate of an 800 x 1200 cabinet
STRIPS = ('terminal', 'mains terminal')
SINGLE = ('X400', 'X230', 'X24R', 'XS')  # every terminal of these strips stands for itself. A bridge joins the others
DUCT = {
    '0.5': 7.5,
    '0.75': 8.6,
    '1': 10.3,
    '1.5': 13.5,
    '2.5': 18.3,
    '4': 24.0,
    '6': 32.0,
    '10': 44.0,
}  # A, IEC 60204-1 table 6, B1, 40 C. 6 mm2 has 31 or 32 A, by edition
TRAY = {
    '0.22': 5.0,
    '0.25': 5.0,
    '0.44': 7.0,
    '0.5': 8.5,
    '0.75': 10.4,
    '1': 12.4,
    '1.5': 16.1,
    '2.5': 22.0,
    '4': 30.0,
    '6': 37.0,
    '10': 52.0,
}  # A, column E, a cable on a tray. 0.22 and 0.25 mm2 lead to switches, sensors and lamps, which cannot overload them: there the fuse is only for a short circuit, and one of 5 A opens long before 0.22 mm2 is hot
MORE = 1.3  # a supply gives up to 130 % before it gives in
AMPS = {'48 V 480 W': 10.0, '24 V 480 W': 20.0, '48 V 1000 W': 21.0}  # NDR-480-48, NDR-480-24, RSP-1000-48
BUILDING, BATTERY, SMALL = 32.0, 10.0, 5.0  # A: breaker of the building, fuse of the batteries, DDR-60G-12
BUY = {  # kind in the layout: (line of order.csv, pieces of that line for one)
    'NDR-480': ('NDR-480-48 + NDR-480-24', 1), 'RSP-1000-48': ('RSP-1000-48', 1), 'breaker C2 1P+N': ('MCB C2 1P+N', 1), 'breaker C32 3P+N': ('MCB C32 3P+N', 1),
    'residual current breaker': ('RCD 40 A 2P type A 30 mA', 1), 'LC1D25BD': ('LC1D25BD', 1), 'mains filter': ('Schaffner FN3280H-36-33', 1), 'main switch 63 A': ('isolator 63 A', 1),
    'fuse block 12': ('SZ2032', 1), 'relay board 16': ('16 channel relay board, 24 V', 1), 'battery unit': ('DC UPS module with battery', 1), 'network switch 16 ports': ('16 port gigabit switch', 1),
    'RS485 port 8 lines': ('USB to 8 x RS485, isolated', 1), 'DDR-60G-12': ('DDR-60G-12', 1), 'relay 4 changeover': ('relay 4 changeover 24 V DC with socket and diode', 1),
    'filter fan': ('filter fan 120 mm, 24 V', 1), 'exhaust filter': ('exhaust filter 120 mm', 1), 'braking clamp': ('brake chopper 48 V, 100 W resistor', 1),
    'braking resistor': ('braking resistor 100 W for the servo A6-400EC', 1), 'mains terminal': ('rail terminal 10 mm2', 1), 'A6-EC servo drive': ('A6-EC', 1),
}  # fmt: skip


def rd(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def f(s):
    return float(s or 0)


def load():
    D = {k: rd(f'{E}{k}.csv') for k in ('layout', 'wires', 'connections', 'circuits', 'feeds', 'terminals', 'bus', 'rails', 'phases', 'drilling', 'cutouts', 'labels', 'drives', 'cables', 'leads', 'earth')}  # fmt: skip
    D |= dict(order=rd('FirstLine/order.csv'), address=rd('Control/address.csv'), own=rd('Motors/inputs/replaces.csv'), air=rd('Motors/inputs/cabinet_air.csv'), ducts=rd('Electrical/Cabinets/ducts.csv'), safety=rd('Electrical/Safety/wiring.csv'), cells=rd('Electrical/Cells/wires.csv'), boards=rd('../electronics/R1/boards.csv'))  # fmt: skip
    rolls = {r['roll']: r for r in rd('inputs/by_roll.csv')}  # the shop sells the roll, here the pieces of it count
    for r in D['order']:
        t = rolls.get(r['item'])
        r.update(dict(item=t['item'], quantity=str(f(r['quantity']) * int(t['per_roll']))) if t else {})
    D['machines'] = [
        r
        for p in sorted(H.glob('Machines/*/wires*.csv'))
        for r in ({'rail': rail_of(p)} | q for q in rd(p.relative_to(H)))
    ]
    site = (H / 'Control/run.py').read_text(encoding='utf-8')
    D['safety_line'] = re.search(r'safety=dict\(\s*line=(\d+),\s*address=(\d+)', site).groups()
    D['sheets'] = {}
    import pymupdf

    for c in CABS:
        with pymupdf.open(H / f'{E}{c}.pdf') as d:
            D['sheets'][c] = [s.get_text() for s in d]
    return D


def rail_of(p):
    x = re.search(r'_([A-D])$', p.stem)
    return p.parent.name + (f'-{x[1]}' if x else '')


def ends(w):
    """[(cabinet, device, terminal)] of a wire."""
    return [(w[s + '_cabinet'], w[s + '_device'], w[s + '_terminal']) for s in ('from', 'to')]


def of_strip(r):
    return r['device'].rpartition(':')[0] if r['kind'] in STRIPS else r['device']


def here(D):
    return [r for r in D['layout'] if r['state'] == 'in place']


# ---------------------------------------------------------------- the questions


def names(D):
    for (c, d), n in C.Counter((r['cabinet'], r['device']) for r in D['layout']).items():
        if n > 1:
            yield f'{c}: the name {d} stands for {n} devices'
    for n, k in C.Counter(w['wire'] for w in D['wires']).items():
        if k > 1:
            yield f'the number {n} stands on {k} wires'
    # what a wire touches: a device of the layout and one outside must not share a name either
    inside = {(r['cabinet'], of_strip(r)) for r in D['layout']}
    for w in D['wires']:
        for c, d, _ in ends(w):
            if not c and (w['from_cabinet'] or w['to_cabinet'], d) in inside:
                yield f"{d} is a device in the cabinet {w['from_cabinet'] or w['to_cabinet']} and one outside, wire {w['wire']}"
    high = C.defaultdict(set)
    strips = {(r['cabinet'], of_strip(r)) for r in here(D) if r['kind'] in STRIPS}
    for w in D['wires']:
        for c, d, _ in ends(w):
            if (c, d) in strips and w['on_the_wire'] != 'earth':
                high[c, d].add(w['on_the_wire'] in ('230 V', '400 V'))
    for (c, d), v in sorted(high.items()):
        mains = '230' in d or '400' in d
        if len(v) > 1:
            yield f'{c}: mains and small voltage on the strip {d}'
        elif v != {mains}:
            yield f"{c}: the strip {d} carries {'mains' if True in v else 'no mains'}, and its name says something else"


def wires_end(D):
    L = {(r['cabinet'], of_strip(r)): r for r in here(D)}
    T = {(r['cabinet'], r['device']) for r in here(D) if r['kind'] in STRIPS}
    outside = {'motor ' + r['motor_label'] for r in D['drives']} | {'rail ' + r['rail'] for r in D['rails']}
    field = {r[s + '_device'] for r in D['safety'] for s in ('from', 'to')}
    used = set()
    for w in D['wires']:
        if not (w['from_cabinet'] or w['to_cabinet'] or w['from_device'].startswith('socket ')):
            yield f"wire {w['wire']} touches no cabinet"
        for c, d, t in ends(w):
            if c:
                n = f"{d}:{t.split('.')[0]}"
                if (c, d) not in L:
                    yield f"wire {w['wire']} ends at {d} in {c}, which is not in its place"
                elif L[c, d]['kind'] in STRIPS and (c, n) not in T:
                    yield f"wire {w['wire']} ends at {n} in {c}, and the strip has no such terminal"
                used |= {(c, d), (c, n)}
            elif (
                d.startswith(('motor ', 'rail '))
                and d not in outside
                or not d.startswith(
                    ('motor ', 'rail ', 'home ', 'line ', 'socket ', 'cells cabinet ', 'room thermometer')
                )
                and d not in field
            ):
                yield f"wire {w['wire']} ends at {d}, which no list knows"
    for r in here(D):
        k = r['cabinet'], r['device']
        if k not in used and r['kind'] != 'exhaust filter':
            yield f"{r['device']} in {r['cabinet']} has no wire"
    W = {w['wire']: w for w in D['wires']}
    for r in [*D['connections'], *D['safety']]:
        w = W.get(r['wire'])
        if not w:
            yield f"wire {r['wire']} from {r['from_device']} to {r['to_device']} is missing in wires.csv"
        elif [w['from_device'] in r['from_device'], w['to_device'] in r['to_device']] != [True, True]:
            yield f"wire {r['wire']} has other ends in wires.csv"
    if len(W) != len(D['connections']) + len(D['safety']):
        yield f"wires.csv has {len(W)} wires, the lists behind it {len(D['connections']) + len(D['safety'])}"
    for w in D['wires']:
        if w['kind'] == 'single wire' and not (
            f(w['length_m']) > 0
            and w['route']
            and w['colour']
            and w['end_from']
            and w['end_to']
            and w['label_at_both_ends']
        ):
            yield f"wire {w['wire']} has no length, way, colour, end or label"


def clamps(D):
    L = {(r['cabinet'], of_strip(r)): r['kind'] for r in here(D)}
    n = C.Counter()
    for w in D['wires']:
        for c, d, t in ends(w):
            if c and w['mm2'] not in ('cable', 'Cat 6', 'USB'):
                own = w['end_from' if (c, d, t) == ends(w)[0] else 'end_to']
                n[c, d, t] += 0.5 if 'one for wire' in own else 1  # two wires in one ferrule
    for (c, d, t), k in n.items():
        kind = L.get((c, d), '')
        if k > (1 if kind.startswith('bar') or kind in STRIPS and '.' in t else 2):
            yield f'{k:g} wires in the clamp {t} of {d} in {c}'
    for c, d in {(c, d) for c, d, _ in n if L.get((c, d), '').startswith('bar')}:
        t = [int(x[2]) for x in n if x[:2] == (c, d)]
        if max(t) > 24:
            yield f'{d} in {c} has 24 screws, and a wire is under the screw {max(t)}'
    for c in CABS:
        have = 24 * sum(k.startswith('bar') and d.startswith('PE') for (x, d), k in L.items() if x == c)
        k = sum(v for x, v in n.items() if x[0] == c and x[1].startswith('PE')) + sum(
            r['to'] == f'bar in {c}' for r in D['earth']
        )
        if k > have:
            yield f'{k} earth wires in {c}, and {have} screws'


def room(D):
    cut = lambda a, b: a[0] < b[2] - 0.6 and b[0] < a[2] - 0.6 and a[1] < b[3] - 0.6 and b[1] < a[3] - 0.6
    box = lambda r: (f(r['x']), f(r['y']), f(r['x']) + f(r['width']), f(r['y']) + f(r['height']))
    for c in CABS:
        for on in sorted({r['on'] for r in D['layout'] if r['cabinet'] == c}):
            R = [(r['device'], box(r), r) for r in D['layout'] if r['cabinet'] == c and r['on'] == on]
            for i, (a, p, r) in enumerate(R):
                if on == 'plate' and not (0 <= p[0] and p[2] <= PLATE[0] and 0 <= p[1] and p[3] <= PLATE[1]):
                    yield f'{a} in {c} stands beside the plate'
                if f(r['depth']) > f(r['depth_free']):
                    yield f"{a} in {c} is {r['depth']} mm deep, and there are {r['depth_free']}"
                yield from (f'{a} stands on {b} in {c}' for b, q, _ in R[i + 1 :] if cut(p, q))
                if on == 'plate':
                    yield from (
                        f'{a} stands on a duct in {c}' for q in D['ducts'] if q['cabinet'] == c and cut(p, box(q))
                    )
        O = [(r['what'], (f(r['x']) - f(r['width']) / 2, f(r['y']) - f(r['height']) / 2, f(r['x']) + f(r['width']) / 2, f(r['y']) + f(r['height']) / 2), r['on']) for r in D['cutouts'] if r['cabinet'] == c]  # fmt: skip
        yield from (
            f'the openings {a} and {b} of {c} cut each other'
            for i, (a, p, s) in enumerate(O)
            for b, q, t in O[i + 1 :]
            if s == t and cut(p, q)
        )
        doors = {
            r['device']
            for r in here(D)
            if r['cabinet'] == c
            and r['on'] == 'door'
            and r['kind'] in ('filter fan', 'exhaust filter', 'main switch 63 A')
        }
        missing = doors - {o for o, _, _ in O}
        yield from (f'no opening for {d} in the door of {c}' for d in sorted(missing))
        for r in D['drilling']:
            if r['cabinet'] == c and not (0 < f(r['x']) < PLATE[0] and 0 < f(r['y']) < PLATE[1]):
                yield f"hole {r['number']} of {c} is beside the plate"
        held = ' '.join(r['holds'] for r in D['drilling'] if r['cabinet'] == c).split()
        rows = [
            (f(r['x']), f(r['y']))
            for r in D['drilling']
            if r['cabinet'] == c and r['holds'].startswith('mounting rail')
        ]
        for r in here(D):
            x0, y0, x1, y1 = box(r)
            if (
                r['cabinet'] == c
                and r['on'] == 'plate'
                and r['device'] not in held
                and not any(y0 < y < y1 for _, y in rows)
            ):
                yield f"nothing holds {r['device']} in {c}"
    # our own fan M36C and our own exhaust filter V120 are held by four screws at 66 mm to all sides of the middle of their openings, in the cells cabinet as well
    P = [
        (r['cabinet'], r['what'], f(r['x']), f(r['y']), f(r['width']))
        for r in D['cutouts']
        if r['on'] == 'door' and re.search(' (fan|outlet) ', r['what'])
    ]
    for q in D['air']:
        for what, n in (('fan', q['fans']), ('outlet', q['filters'])):
            X = [(x, y, w) for c, a, x, y, w in P if c == q['cabinet'] and f' {what} ' in a and ' hole ' not in a]
            if q['cabinet'] in (*CABS, 'cells cabinet') and len(X) != f(n):
                yield f"{len(X)} openings for the {n} x {what} of {q['cabinet']}"
            if any(w != (124 if what == 'fan' else 125) for *_, w in X):
                yield f"an opening for the {what} of {q['cabinet']} has another size than our own fan or filter"
    for c, a, x, y, _ in P:
        if ' hole ' not in a:
            got = {
                (round(u - x, 1), round(v - y, 1))
                for k, b, u, v, w in P
                if k == c and b.startswith(a + ' hole ') and 4.3 <= w <= 5
            }
            if got != {(i, j) for i in (-66.0, 66.0) for j in (-66.0, 66.0)}:
                yield f'the holes of our own fan or filter do not stand round {a} of {c}'


def lines(D):
    here_ = {r['rail'] for r in D['rails']}
    want = C.defaultdict(set)
    for r in D['address']:
        if r['rail'] in here_:
            want[r['line']].add(r['rail'])
    many = C.Counter(r['rail'] for r in D['boards'])
    for n in sorted(set(want) | {r['line'] for r in D['bus']}):
        R = [r for r in D['bus'] if r['line'] == n]
        got = [r['goes_to'].removeprefix('rail ') for r in R]
        if set(got) != want[n] or len(got) != len(set(got)):
            yield f'line {n} reaches {sorted(got)} and should reach {sorted(want[n])}'
        for a, b in zip(R, R[1:]):
            if b['starts_at'] != a['goes_to']:
                yield f"line {n}: {b['run']} starts at {b['starts_at']} and not where {a['run']} ends"
        if [bool(r['end_resistor']) for r in R] != [False] * (len(R) - 1) + [True]:
            yield f'line {n} needs one end resistor, on its last rail'
        first = R[0]['starts_at'].split()[0] if R else ''
        for x in 'AB':
            W = [
                w
                for w in D['wires']
                if w['to_device'] == f'line {n}' and w['to_terminal'].endswith('1' if x == 'A' else '2')
            ]
            if [w['from_device'] for w in W] != [first]:
                yield f'line {n}: the wire {x} to its first rail does not start at {first}'
    line, address = D['safety_line']
    P = {
        (w['from_terminal'], w['to_terminal'])
        for w in D['wires']
        if w['from_device'] == 'A3' and w['to_device'] == 'A2'
    }
    if P != {(line + 'A', 'A'), (line + 'B', 'B')}:
        yield f'run.py asks the safety module on line {line}, and its wires come from {sorted(p[0] for p in P)}'
    if any(r['line'] == line and r['address'] == address for r in D['address']):
        yield f'the address {address} of the safety module is given twice on line {line}'


def loads(D):
    W = {r['circuit']: AMPS.get(r['supply']) for r in D['circuits']}
    n = C.Counter()
    for r in D['feeds']:
        n[r['starts_at']] += f(r['load_A'])
        if f(r['load_A']) > f(r['protection_A']) * (0.8 if r['protection'] == 'breaker, DC' else 1):
            yield f"{r['feed']} takes {r['load_A']} A behind {r['protection_A']} A"  # a breaker in a cabinet of 45 C carries less than its name says
    for s, a in n.items():
        if W.get(s) and a > W[s]:
            yield f'{s} gives {W[s]:g} A and has to give {a:.2f}'
    for r in D['circuits']:
        if f(r['input_A']) > 0.8 * f(r['breaker'][1:]):
            yield f"{r['circuit']} takes {r['input_A']} A behind {r['breaker']}"
    main = next((f(re.search(r'C(\d+)', r['kind'])[1]) for r in D['layout'] if r['device'] == 'FB0'), 0)
    for r in D['phases']:
        if not 0 < f(r['together_A']) <= min(main, f(r['breaker_of_the_building_A'])):
            yield f"{r['phase']} carries {r['together_A']} A behind {main:g} A"


THROUGH = {
    'main switch 63 A': 'pairs',
    'LC1D25BD': 'pairs',
    'residual current breaker': 'pairs',
    'mains filter': 'filter',
}


def fed(D):
    """{clamp: A} that the fuses, breakers and supplies before it let through. A current is followed from the building and from each supply."""
    L = {(r['cabinet'], of_strip(r)): r['kind'] for r in here(D)}
    fuse = {('power', r['block'], r['number']): f(r['fuse_A']) for r in D['terminals']}
    fuse |= {(c, b, n): a for (_, b, n), a in fuse.items() for c in CABS}
    amps = {r['circuit']: AMPS.get(r['supply'], 0) for r in D['circuits']}
    size = {r['circuit']: f(r['breaker'][1:]) for r in D['circuits']} | {
        r['feed']: f(r['protection_A']) for r in D['feeds']
    }

    def node(c, d, t):
        k = L.get((c, d), '')
        if k in STRIPS:
            return (c, d, t.split('.')[0]) if d in SINGLE else (c, d, '')
        return (c, d, '') if k.startswith('bar') else (c, d, t)

    def inner(n):
        """[(clamp, A or None)]: where a current goes on inside the device, and the size of what stands between."""
        c, d, t = n
        k = L.get((c, d), '')
        if THROUGH.get(k) == 'filter':
            return [((c, d, t + "'"), None)] if t in ('L1', 'L2', 'L3') else []
        if k.startswith('LC1D') and '/L' in t:
            return [((c, d, f'{int(t[0]) + 1}/T{t[-1]}'), None)]
        if THROUGH.get(k) == 'pairs' and t in ('1', '3', '5'):
            return [((c, d, str(int(t) + 1)), None)]
        if k.startswith(('breaker', 'DC breaker')) and t in ('1', '3', '5'):
            m = re.search(r'C(\d+)', k)
            a = f(m[1]) if m else size.get(d.partition(':')[2], 0)
            return [((c, d, str(int(t) + 1)), a)]
        if k == 'fuse block 12' and t == '+':
            return [((c, d, b[2]), a) for b, a in fuse.items() if b[:2] == (c, d)]
        if k == 'relay 4 changeover' and t in ('11', '21', '31', '41'):
            return [((c, d, t[0] + '4'), None)]
        return []

    join = C.defaultdict(set)
    for w in D['wires']:
        a, b = (node(*e) for e in ends(w))
        if w['on_the_wire'] not in ('earth', 'signal', 'motor'):
            join[a].add(b)
            join[b].add(a)
    start = [((c, d, t), BUILDING) for (c, d), k in L.items() if d == 'X400' for t in ('L1', 'L2', 'L3')]
    for (c, d), k in L.items():
        if k in ('NDR-480', 'RSP-1000-48'):
            start.append(((c, d, '+V'), MORE * (amps.get(d.partition(':')[2], 0) or 20.0)))
        elif k == 'battery unit':
            start.append(((c, d, 'out +'), BATTERY))
        elif k == 'DDR-60G-12':
            start.append(((c, d, '+Vo'), MORE * SMALL))
    out = {}
    while start:
        n, a = start.pop()
        if out.get(n, 0) >= a:
            continue
        out[n] = a
        start += [(m, a) for m in join[n]] + [(m, min(a, q) if q else a) for m, q in inner(n)]
    return out, node


def fuses(D):
    I, node = fed(D)
    seen = 0
    for w in D['wires']:
        a = max(I.get(node(*e), 0) for e in ends(w))
        if not a or w['on_the_wire'] in ('earth', 'signal', 'motor'):
            continue
        seen += 1
        many, q = (2, '0.5') if w['mm2'] == '2 x 0.5' else (1, w['mm2'])
        may = many * (DUCT if w['kind'] == 'single wire' else TRAY).get(q, 0)
        if may and a > may + 1e-9:
            yield f"wire {w['wire']} of {w['mm2']} mm2 from {w['from_device']} to {w['to_device']} carries {may:g} A, and {a:g} A can flow"
    if seen < 0.23 * len(
        D['wires']
    ):  # 24.3 % with N18 in the line, 24.7 % without it. Fewer: the way from the supplies is lost somewhere
        yield f'only {seen} wires hang on a fuse, a breaker or a supply'
    for r in D['feeds']:
        if f(r['protection_A']) > TRAY[f"{f(r['cable_mm2']):g}"]:
            yield f"the cable of {r['feed']} has {r['cable_mm2']} mm2 behind {r['protection_A']} A"
    for r in here(D):
        if r['kind'].startswith(('breaker', 'DC breaker')) and not any(k[:2] == (r['cabinet'], r['device']) for k in I):
            yield f"no current reaches {r['device']} in {r['cabinet']}"


def bought(D):
    n = C.Counter()
    for r in D['order']:
        n[r['item']] += f(r['quantity'])
        if r['item'].startswith('A6-EC') and not r['group'].startswith('cell '):  # a cell brings its own cabinet
            n['A6-EC'] += f(r['quantity'])
    L = C.Counter(r['kind'] for r in here(D))
    # our own fan M36C and our own exhaust filter V120 take the places of the bought ones, if there is a mat for each of all cabinets. The M36D of the mill cell has two
    A = [r for r in D['air'] if r['area'] == 'Cabinets']
    mats = sum(f(r['fans']) * (1 + (r['fan'] == 'M36D')) + f(r['filters']) for r in D['air'])
    if n['filter mat G3, one piece'] >= mats:
        n['filter fan 120 mm, 24 V'] += min(
            sum(f(r['fans']) for r in A),
            sum(
                f(r['pieces'])
                for r in D['own']
                if r['made'] == 'M36C' and r['kind'] == 'fan' and r['first_line'] != 'buy'
            ),
        )
        n['exhaust filter 120 mm'] += sum(f(r['filters']) for r in A)
    elif mats:
        yield f"{mats:g} filter mats for our own fans and exhaust filters, {n['filter mat G3, one piece']:g} on the order list"
    for kind, (item, k) in BUY.items():
        have = sum(n[x] for x in item.split(' + '))
        spare = {'mains terminal': 2, '16 channel relay board, 24 V': 0}.get(kind, 0)
        if not L[kind] * k <= have <= L[kind] * k + spare:
            yield f'{L[kind]} x {kind} in the cabinets and {have:g} x {item} on the order list'
    size = {r['circuit']: r['breaker'] for r in D['circuits']}
    C1 = C.Counter(size.get(r['device'].partition(':')[2], 'C10') for r in here(D) if r['kind'] == 'breaker 1P+N')
    for b, k in C1.items():
        if n[f'MCB {b} 1P+N'] != k:
            yield f"{k} breakers {b} in the cabinets and {n[f'MCB {b} 1P+N']:g} on the order list"
    dc = {r['feed']: f(r['protection_A']) for r in D['feeds'] if r['protection'] == 'breaker, DC'}
    for a, k in C.Counter(
        f"{dc.get(r['device'].partition(':')[2], 16):g}" for r in here(D) if r['kind'] == 'DC breaker'
    ).items():
        if n[f'DC breaker {a} A'] != k:
            yield f"{k} DC breakers of {a} A in the cabinets and {n[f'DC breaker {a} A']:g} on the order list"
    bars = sum(r['kind'] == 'bar with 24 screws' for r in here(D))
    if n['earth bar 24 screws'] < bars:
        yield f"{bars} bars with screws in the cabinets and {n['earth bar 24 screws']:g} on the order list"
    if n['Rails, ducts and terminals of the three cabinets: rail terminals'] < L['terminal']:
        yield f"{L['terminal']} terminals and {n['Rails, ducts and terminals of the three cabinets: rail terminals']:g} on the order list"
    drives = C.Counter(r['kind'] for r in here(D))
    own = sum(f(r['quantity']) for r in D['order'] if r['item'].startswith('step drive D4'))
    if n['CL57E-4A'] < drives['CL57E-4A']:
        yield f"{drives['CL57E-4A']} drives CL57E-4A and {n['CL57E-4A']:g} on the order list"
    if own < drives['D4']:
        yield f"{drives['D4']} drives D4 and {own:g} on the order list"
    if n['fanless N100, 2 x i226-V'] < L['small computer']:
        yield f"{L['small computer']} computers in the cabinets and {n['fanless N100, 2 x i226-V']:g} on the order list"
    if n['YJ61-16'] != 1:
        yield 'the 230 V fan of the oven is not on the order list'
    # wire by size and colour
    need, have = C.Counter(), C.Counter()
    for w in D['wires']:
        if w['kind'] == 'single wire' and w['mm2'] != '0.25':
            two = w['mm2'] == '2 x 0.5'
            need['0.5' if two else w['mm2'], w['colour']] += f(w['length_m']) * (1 + two)
    for r in D['order']:
        if m := re.fullmatch(r'single wire (\S+) mm2 (.+)', r['item']):
            have[m[1], m[2]] += f(r['quantity']) * (100 if 'rolls of 100 m' in r['what'] else 1)
    for (q, c), m in sorted(need.items()):
        if have[q, c] < 1.05 * m:
            yield f'{m:.0f} m of wire {q} mm2 {c} are needed and {have[q, c]:.0f} m ordered'
    # ferrules: both sides of the cabinets, and the ends inside the machines
    ends_ = C.Counter()
    for w in D['wires']:
        if w['kind'] in ('single wire', 'core of a cable'):
            for s in ('end_from', 'end_to'):
                if m := re.fullmatch(r'(twin )?ferrule (.+) mm2(, one for wire \S+ as well)?', w[s]):
                    ends_[(m[1] or '') + m[2]] += 0.5 if m[3] else 1
    rails = {r['rail'] for r in D['rails']}
    for r in D['machines']:
        if r['rail'] in rails and f(r['cores']) and r['cable'] != 'motor cable':
            q = f"{f(r['area_mm2']):g}"
            ends_[{'0.22': '0.25', '0.44': '0.5'}.get(q, q)] += 2 * f(r['cores'])
    bag = C.Counter()
    for r in D['order']:
        if m := re.fullmatch(r'ferrule (.+) mm2', r['item']):
            bag[m[1]] += f(r['quantity']) * (100 if r['what'].startswith('bags of 100') else 1)
    for q, k in sorted(ends_.items()):
        if bag[q] < 1.1 * k:
            yield f'{k:.0f} ferrules {q} mm2 are needed and {bag[q]:.0f} ordered'
    m = sum(f(r['length_m']) for r in D['bus'])
    if n['bus cable 2 x 2 x 0.25 mm2'] < 1.05 * m:
        yield f"{m:.0f} m of RS485 cable are needed and {n['bus cable 2 x 2 x 0.25 mm2']:g} m ordered"
    glands = C.Counter(m[1] for r in D['cutouts'] if (m := re.search(r'gland (M\d+)', r['what'])))
    for g, k in glands.items():
        if n[f'cable gland {g}'] < k:
            yield f"{k} openings for glands {g} and {n[f'cable gland {g}']:g} glands ordered"
    if n['brush entry with comb'] < sum('brush' in r['what'] for r in D['cutouts']):
        yield 'more openings for brush entries than brush entries'


def cells(D):
    """The lists of the cells speak of wires that start in the power cabinet. Each must be in wires.csv, with the same device and terminal."""
    P = [w for w in D['wires'] if 'Cells wire' in w['use'] or 'cells cabinet' in w['from_device'] + w['to_device']]
    for r in D['cells']:
        for d, t in ((r[s + '_device'], r[s + '_terminal']) for s in ('from', 'to')):
            if not d.startswith('power '):
                continue
            ours = [w for w in P if re.search(rf"Cells wire {r['wire']}$", w['use'])]
            if len(ours) != 1:
                yield f"wire {r['wire']} of the cells starts in the power cabinet, and wires.csv has {len(ours)} of it"
                continue
            # bars and combs have no fixed terminal in the lists of the cells: PE cells, X230N N, X0V 0
            bar = re.fullmatch(r'PE|X230N|X0V', d[6:])
            if not any(
                x.rstrip('123456789') == d[6:] if d[6:] == 'PE' else x == d[6:] and (bar or y == t)
                for c, x, y in ends(ours[0])
                if c == 'power'
            ):
                yield f"wire {r['wire']} of the cells starts at {d} {t}, and wire {ours[0]['wire']} does not"
    many = sum(any(r[s + '_device'].startswith('power ') for s in ('from', 'to')) for r in D['cells'])
    if not many or len(P) < many:
        yield f'the lists of the cells have {many} wires in the power cabinet, wires.csv {len(P)}'


def drawings(D):
    for c in CABS:
        text = '\n'.join(D['sheets'][c])
        plate = D['sheets'][c][1] + D['sheets'][c][2]
        for r in here(D):
            if r['cabinet'] == c and of_strip(r) not in text:
                yield f"{of_strip(r)} is not in {c}.pdf"
        words = [set(re.findall(r'[^\s,]+', t)) for t in D['sheets'][c]]
        for w in D['wires']:
            if (
                w['sheet'].startswith(c + ' ')
                and not {'w' + w['wire'], w['wire']} & words[int(w['sheet'].split()[1].split('.')[0]) - 1]
            ):
                yield f"wire {w['wire']} is not on sheet {w['sheet']}"
        gone = {
            r['device']
            for r in here(D)
            if r['cabinet'] == c
            and r['on'] == 'plate'
            and r['kind'] not in STRIPS
            and r['device'].split()[0].split(':')[-1] not in plate
        }
        yield from (f'{d} is not on the drawing of the plate of {c}' for d in sorted(gone))
        k = sum(r['cabinet'] == c for r in D['drilling'])
        if str(k) not in D['sheets'][c][4]:
            yield f'{c}.pdf does not have all {k} holes of the plate'
        if not re.search(r'[Nn]ot checked by an electrician', text):
            yield f'{c}.pdf does not say that no electrician has checked it'


ASK = dict(
    names=names,
    ends=wires_end,
    clamps=clamps,
    room=room,
    lines=lines,
    loads=loads,
    fuses=fuses,
    bought=bought,
    cells=cells,
    drawings=drawings,
)


def faults(D):
    return [f'{k}: {b}' for k, q in ASK.items() for b in q(D)]


# ---------------------------------------------------------------- planted mistakes


def plant(D):
    """[(what, question that has to notice it, change)]"""
    lay = lambda D, d, c='power': next(r for r in D['layout'] if r['device'] == d and r['cabinet'] == c)
    wire = lambda D, **k: next(w for w in D['wires'] if all(w[a] == b for a, b in k.items()))
    item = lambda D, n: next(r for r in D['order'] if r['item'].startswith(n))

    def put(r, **k):
        r.update(k)

    return [
        ('two devices named F1', 'names', lambda D: put(lay(D, 'F2'), device='F1')),
        ('one number on two wires', 'names', lambda D: put(D['wires'][700], wire=D['wires'][40]['wire'])),
        ('the zero strip called X0 beside mains', 'names', lambda D: [put(r, device=r['device'].replace('X230N', 'X0')) for r in D['layout']] and [put(w, **{s: 'X0'}) for w in D['wires'] for s in ('from_device', 'to_device') if w[s] == 'X230N']),
        ('24 V on a strip for mains', 'names', lambda D: put(wire(D, to_device='X400') if any(w['to_device'] == 'X400' for w in D['wires']) else wire(D, from_device='X400'), on_the_wire='24 V DC')),
        ('a button named like a fuse block', 'names', lambda D: [put(w, **{s: 'F3'}) for w in D['wires'] for s in ('from_device', 'to_device') if w[s] == 'BF1']),
        ('a strip that is not in the layout', 'ends', lambda D: D.update(layout=[r for r in D['layout'] if not r['device'].startswith('X24S')])),
        ('a wire to an empty place', 'ends', lambda D: put(lay(D, 'SW1'), state='empty')),
        ('a device without a wire', 'ends', lambda D: D['layout'].append(dict(lay(D, 'K3'), device='K9', x='0', y='0'))),
        ('a wire of the safety circuit left out', 'ends', lambda D: D.update(wires=[w for w in D['wires'] if w['wire'] != '6010'])),
        ('a wire without a length', 'ends', lambda D: put(next(w for w in D['wires'] if w['kind'] == 'single wire'), length_m='')),
        ('three wires in one clamp', 'clamps', lambda D: [put(w, to_cabinet='power', to_device='A2', to_terminal='+') for w in D['wires'][50:53]]),
        ('more earth wires than screws', 'clamps', lambda D: D['earth'].extend(dict(D['earth'][0], to='bar in D2') for _ in range(24))),
        ('a breaker of its real width in a gap of half of it', 'room', lambda D: put(lay(D, 'FC'), width=str(2 * f(lay(D, 'FC')['width'])))),
        ('a fan without an opening', 'room', lambda D: D.update(cutouts=[r for r in D['cutouts'] if 'fan 1' not in r['what']])),
        ('only the holes of a fan and no opening', 'room', lambda D: D.update(cutouts=[r for r in D['cutouts'] if r['what'] != 'D1 fan 1'])),
        ('a fan without its fourth hole', 'room', lambda D: D.update(cutouts=[r for r in D['cutouts'] if r['what'] != 'D2 fan 2 hole 4'])),
        ('holes for a fan of 105 mm', 'room', lambda D: [put(r, x=str(f(r['x']) + 13.5)) for r in D['cutouts'] if r['what'] in ('D1 fan 1 hole 1', 'D1 fan 1 hole 3')]),
        ('line 8 that nobody wires', 'lines', lambda D: D.update(bus=[r for r in D['bus'] if r['line'] != '8'])),
        ('the safety module on line 1', 'lines', lambda D: [put(w, from_terminal='1' + w['from_terminal'][1:]) for w in D['wires'] if w['from_device'] == 'A3' and w['to_device'] == 'A2']),
        ('the program asks the safety module on line 1', 'lines', lambda D: D.update(safety_line=('1', '60'))),
        ('a rail left out of its line', 'lines', lambda D: D['bus'].pop(2)),
        ('a supply of 20 A with 20.9 A', 'loads', lambda D: put(next(r for r in D['feeds'] if r['starts_at'] == 'P-L2'), load_A='9', protection_A='10')),
        ('a heater of 15.6 A behind a breaker of 16 A', 'loads', lambda D: put(next(r for r in D['feeds'] if r['feed'].startswith('N09 Oven')), protection_A='16')),
        ('one phase with 33 A', 'loads', lambda D: put(D['phases'][1], together_A='33')),
        ('a thin wire behind the main breaker', 'fuses', lambda D: put(next(w for w in D['wires'] if w['from_device'] == 'FB0'), mm2='2.5')),
        ('a fuse of 15 A before 1 mm2', 'fuses', lambda D: [put(r, fuse_A='15') for r in D['terminals'][:1]]),
        ('no fuse for the batteries', 'fuses', lambda D: put(next(w for w in D['wires'] if w['from_device'] == 'G9' and w['from_terminal'] == 'out +'), mm2='0.75')),
        ('a breaker that nothing feeds', 'fuses', lambda D: D.update(wires=[w for w in D['wires'] if 'FC' not in (w['from_device'], w['to_device']) or 'FC' == w['from_device']])),
        ('no blue wire of 6 mm2', 'bought', lambda D: D.update(order=[r for r in D['order'] if r['item'] != 'single wire 6 mm2 blue'])),
        ('one breaker too few', 'bought', lambda D: put(item(D, 'MCB C10'), quantity='15')),
        ('the old main breaker', 'bought', lambda D: put(item(D, 'MCB C32'), item='MCB C50 3P+N')),
        ('fans of our own motors without a filter', 'bought', lambda D: D.update(order=[r for r in D['order'] if r['item'] not in ('filter fan 120 mm, 24 V', 'filter mat G3, one piece')])),
        ('mats for the fans and none for the exhaust filters', 'bought', lambda D: [put(r, quantity='12') for r in D['order'] if r['item'] == 'filter mat G3, one piece']),
        ('exhaust filters bought and made', 'bought', lambda D: D['order'].append(dict(D['order'][0], item='exhaust filter 120 mm', quantity='6', group='control'))),
        ('the outlets of the cells cabinet are missing in the door', 'room', lambda D: D.update(cutouts=[r for r in D['cutouts'] if 'cells cabinet outlet' not in r['what']])),
        ('an outlet without its holes', 'room', lambda D: D.update(cutouts=[r for r in D['cutouts'] if not r['what'].startswith('power outlet 2 hole')])),
        ('one own fan too few', 'bought', lambda D: put(next(r for r in D['own'] if r['made'] == 'M36C'), pieces='6')),
        ('90 m of RS485 cable', 'bought', lambda D: put(item(D, 'bus cable'), quantity='90')),
        ('no ferrules for 6 mm2', 'bought', lambda D: put(item(D, 'ferrule 6'), quantity='0')),
        ('no terminals of 10 mm2', 'bought', lambda D: put(item(D, 'rail terminal 10'), quantity='0')),
        ('no feed for the cells', 'cells', lambda D: D.update(wires=[w for w in D['wires'] if w['from_device'] != 'FC' and w['to_device'] != 'FC'])),
        ('no link of K5 to the cells', 'cells', lambda D: D.update(wires=[w for w in D['wires'] if not ('Cells wire' in w['use'] and 'K5' in (w['from_device'], w['to_device']))])),
        ('a drawing of an older list', 'drawings', lambda D: D['sheets'].update(D1=[s.replace('KB2', 'KB9') for s in D['sheets']['D1']])),
        ('a wire that is not drawn', 'drawings', lambda D: D['sheets'].update(power=[re.sub(r'\bw?606\b', '', s) for s in D['sheets']['power']])),
    ]  # fmt: skip


def main():
    D = load()
    if '--test' not in sys.argv:
        bad = faults(D)
        print(f"cabinets of the first line: {len(here(D))} devices and terminals, {len(D['wires'])} wires, {len(D['bus'])} RS485 runs, {sum(map(len, D['sheets'].values()))} sheets, {len(bad)} faults")  # fmt: skip
        [print('  ', b) for b in bad[:80]]
        return bool(bad)
    clean = {k: set(q(D)) for k, q in ASK.items()}
    blind = []
    P = plant(D)
    for what, k, change in P:
        X = copy.copy(D) | {n: copy.deepcopy(v) for n, v in D.items() if n not in ('machines', 'boards', 'address')}
        change(X)
        if not set(ASK[k](X)) - clean[k]:
            blind.append(f'{k}: {what}')
    print(f'planted mistakes found: {len(P) - len(blind)} of {len(P)}')
    [print('  not noticed:', b) for b in blind]
    return bool(blind)


if __name__ == '__main__':
    sys.exit(main())
