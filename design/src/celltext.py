"""Texts and small tables of the electric design of the four cells: README files, settings of the safety controller, earth, phases, what to buy. Called by cellwires.py."""

import collections as C
import re

import cabinets
import cellcabinet
import celldevices
import leads
import ownheads

SIGN = 'Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.'
OPEN = {  # what a person still has to do, by cell
    'Motors': (
        'The laser source: its maker has not confirmed the stop input (F109) and does not publish the plug. Ask for the pins, for the time until it is ready after its mains come back, for how long light can still come out after the mains are cut, and whether the source stands about 750 cuts of its mains for one line.',
        'A laser safety officer has to measure the light outside the closed box at 1080 nm at full power, at the slit of the strip, at leaf, scrap drawer and roof, at the cable gland and where fibre and smoke go out, and the time from the opening of a switch until the light is gone. Until then the isolator of the laser stays locked.',
        'The grinding wheel of this cell has no lock of its own. Measure its run-down without a drive: it has to stand before the doors of the line open.',
        'Heater cartridges for 48 V are not on the shelf anywhere, see [the motor cell](../README.md).',
        'The air tank stays under pressure in a stop, because it feeds two cells. Empty it at its drain before any work on the air.',
        'The switch of the scrap drawer stands on a foot behind the drawer, its magnet 6 mm in front of it on the back of the drawer. The maker allows 8 mm for a sure contact, but the drawer is steel behind the magnet: try it. The switch does not see whether the front of the drawer is on it. Two screws hold the front and need a hex key: never run the laser without it.',
        'The black hose of 8 mm for the cutting air, and the cables of camera and switches: take the outside of the bought ones before the cable gland is printed.',
        'The switches at leaf and roof stand still, each with its magnet 6 mm above it. Both magnets sit on aluminium, but steel sheet is near: lift leaf and roof slowly and see the switch open before light can come out.',
    ),
    'Mill': (
        'Measure the run-down of the spindle from 24,000 rpm without its drive. The hatches stay locked for twice the calculated time.',
        'The spindle gives its energy back in a brake resistor. Its size is an assumption.',
        'Each hatch has one lock and nothing else that sees it. If the key of the lock breaks off inside, both channels stay closed over an open hatch. The person who signs has to accept this for one lock, or a second switch comes to each hatch (EN ISO 14119).',
        'The hatches swing, so their keys have to be the radius actuator ACR-1. The straight ACS-1 is made for 800 mm and more, and the pallet hatch turns at 200 mm. Ask the maker for a drawing of the ACR-1 before the keys are set: its body and its holes in our drawings are an assumption. Use screws that only turn one way, then drill the two holes for the pins.',
        'A stop empties the air of the mill behind its valve. The hose from the motor cell stays full: shut and lock the ball valve of the inlet set before any work on the air.',
    ),
    'Lathe': (
        'Measure the run-down of the wheel and of the work spindle without a drive. Only the wheel has sensors for standstill, the work spindle has the time alone.',
        'Ask ReeR whether the sensor PR08-2DP suits their speed module: they ask for two of the same kind with a mean time to failure above 70 years.',
        'Turn the wheel by hand through one turn and look at both speed sensors: at least one of them has to see metal in every position. Set each 1.2 mm from the teeth.',
        'Drive the wheel to 5 % above each limit on purpose, with the hatches locked, and see the power go.',
        'The same as at the mill: one lock at each hatch, no second switch, and the radius actuator as its key.',
        'The switch at the spindle sees only the magnet, not the wheel behind it. The magnet belongs into the cover of the small wheel for good, and this cover must not fit over the large wheel. Only the back of this cover is drawn.',
        'Bend the nozzle by hand until the coolant meets the wheel just above the work. Then keep it as drawn, left of the wheel and with its long part level: when the spindle stands up, it passes the nozzle by only a few millimetres.',
    ),
    'Gauge': (
        'The boards in the hatches are drawn in [bridge/](../bridge). Bare copper turns dark: tin it, and measure each board with an ohmmeter before it is glued in. Then hold each hatch in front of the springs of the next one: the cell must not start.',
        'If the key of the bar breaks off inside the lock, the bar can move while the lock still says locked. The springs then cut the power as soon as a hatch opens, but cutter and brush run down in front of a hand. The person who signs has to accept this or ask for a second switch at the bar.',
        'Four hatches in one row can hide a fault of one of them, see above. Open each hatch alone once a month.',
        'The control box takes the input board and little more. Drives and supplies of this cell stand in the cells cabinet, so its motor cables are long.',
        'The input board is the card C1 with a program of its own, [electronics/C1/gauge](../../../electronics/C1/gauge). It lies flat on four spacers, and the rail of the terminals is on the wall above it. Its right edge and its lower edge stay free: there are its terminals. Take R49 off before the shake sensor is connected. That sensor gets 3.3 V, never 5 V.',
        'The screen of the probe cable ends at the input board only. At the probe it is cut back and covered.',
    ),
}


def earth(p):
    rows = []
    for w in p.numbered:
        if w['colour'] == 'green-yellow':
            a, b = (w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])
            if a[0].startswith('PE'):
                a, b = b, a
            how = 'ring lug M6 and toothed washer, paint taken off' if a[1] in ('lug', 'M6', 'bolt') else 'terminal of the device'  # fmt: skip
            if a[1] == 'spring':
                how = 'bronze spring on a feed wall that presses on the bare edge of the drawer front. The wire ends at the spring, so the drawer comes out without a wire'
            rows.append(dict(part=a[0], at=a[1], bar=b[0], screw=b[1], mm2=w['mm2'], length_m=w['length_m'], wire=w['wire'], how=how))  # fmt: skip
    rows += [
        dict(part=n, at='housing', bar='PE', screw='door strap', mm2=6, length_m=0.3, wire='', how='flat strap from the door to the plate')  # fmt: skip
        for n in ('door of the cabinet', 'mounting plate of the cabinet')
    ]
    rows.append(dict(part='every other metal part of the cell', at='its screws', bar='cell frame', screw='', mm2='', length_m='', wire='', how='toothed washers. Measure: less than 0.1 ohm to the bar'))  # fmt: skip
    return rows


def balance(B):
    return [*B['circuits'], *B['common'].circuits]


def known_loops(cell):
    """A new cell gets its wires before its loops, because the loops need to know the cables."""
    p = celldevices.H / f'{cell}/data/loops.csv'
    return celldevices.rd(p) if p.exists() else []


def moving(cell, line):
    """Chains, straps and soft leads of the cables that go to moving parts: data/loops.csv of src/cellloops.py."""
    loops = known_loops(cell)
    chains = C.defaultdict(list)
    for r in loops:
        if r['kind'].startswith('chain'):
            size, bend = r['kind'][6:].split(', bend ')
            chains[f'energy chain {size.split(" x ")[0]} mm high inside'].append(
                f'{r["group"]}: {size} mm inside, bend {bend} mm, {r["length_mm"]} mm long'
            )
    for item, notes in sorted(chains.items()):
        line(cell, item, len(notes), 'pieces of 1 m', note='; '.join(notes))
    if any('spiral' in r['kind'] for r in loops):
        line(cell, 'spiral wrap 10 m', 1)
    straps = [float(r[k].split(' ')[0]) for r in loops for k in ('strap_moving', 'strap_still') if r[k]]
    if straps:  # and 30 mm that lie flat on the part, for two screws
        line(cell, 'strap 20 x 2 mm', sum(v + 30 for v in straps) / 1000, 'm', note=f'{len(straps)} straps, lengths and places in data/loops.csv, with two screws M4 and a tie of 5 mm each')  # fmt: skip
    for r in celldevices.rd('inputs/cell_leads.csv'):
        if r['cell'] == cell and r['outside_mm']:
            thick = ' 4 mm2' in r['why']
            line(cell, 'soft wire silicone 4 mm2' if thick else 'soft cable silicone, thin', (3 if thick else 1) * float(r['length_m']), 'm', note=r['cable'] + ': ' + r['why'])  # fmt: skip
            if thick:
                line(cell, 'plug and socket, 3 wires 40 A', 1, note=r['cable'])


def hot_feed(p):
    """Breaker in front of the fuse of the temperature controllers."""
    return next(w['from_device'] for w in p.numbered if w['to_device'] == 'F4')


def buying(B):
    """Everything that the electric design adds to the lists of the cells. usd is the sum of the line."""
    P, L, all_ = B['prices'], [], B['set'].together

    def line(cell, item, n, unit='pieces', price=None, note=''):
        p = P[item] if price is None else dict(part_number=item, usd=price, basis='guess', source='0.30 a metre and 0.35 for each core and mm2, fits the cables of the line within a half')  # fmt: skip
        L.append(dict(cell=cell, item=item, part_number=p['part_number'], quantity=round(n, 1), unit=unit, usd_each=p['usd'], usd=round(n * float(p['usd']), 2), basis=p['basis'], source=p['source'], note=note))  # fmt: skip

    def cables(cell, W):
        by = C.Counter()
        for r in wires_by_cable(W):
            by[r['cores'] * r['mm2'], r['cores'], r['mm2']] += r['m'] * 1.1
        for (_, k, q), m in sorted(by.items()):
            line(cell, f'cable {k} x {q:g} mm2', m, 'm', round(0.30 + 0.35 * k * q, 2))

    def network(cell, W):
        n = C.Counter(leads.size(float(w['length_m'])) for w in W if 'LAN' in w['from_terminal'] + w['to_terminal'] or w['use'] == leads.RING)  # fmt: skip
        for m, k in sorted(n.items()):
            line(cell, f'network lead {m:g} m', k)

    for p in B['plans']:
        c = p.cell.name
        for item, k in sorted(C.Counter(d['item'] for d in p.cell.devices if d['added'] == 'yes' and d['usd'] != '').items()):  # fmt: skip
            line(c, item, k)
        for name, r in cellcabinet.air_table().items():  # the way out has no wires, so it is no device
            if name.startswith(c + ': ') and r['filter']:
                line(
                    c,
                    cellcabinet.OWN_FILTER.format(r['filter']),
                    int(r['filters']),
                    note=f"way out for the air of the {name.split(': ')[1].lower()}",
                )
        if hot := sum(d['item'] == 'TC1' for d in p.cell.devices):
            line(c, 'terminal cover 48 x 48', hot, note='over the terminals of 230 V of the temperature controllers')
        k = sum('speed, 0 to 5 V' in d['signal'] or 'falls from' in d['signal'] for d in p.cell.devices)
        if k:
            line(c, 'small drive resistor 249 ohm', k, note='turns the 0 to 20 mA of the module into 0 to 5 V')
        cables(c, p.numbered)
        network(c, p.numbered)
        moving(c, line)
        line(c, 'single wires and ends', 1)
        line(c, 'earth bar 24 screws', 1)
    for item, k in sorted(C.Counter(d['item'] for d in B['shared']).items()):
        line(all_, item, k)
    if out := cellcabinet.air(B['set'].cabinet):
        line(all_, cellcabinet.OWN_FILTER.format(out[2]), out[3], note='above the fans in the same door')
    line(all_, 'residual current breaker', 1, note='R0 of the supply G0')
    line(all_, 'breaker 1P+N', len(balance(B)) + len(B['plans']), note='one for each circuit and one in front of each cell')  # fmt: skip
    items = [i for s in B['shelves'].values() for i in s.items]
    for k in ('terminal', 'fuse terminal', 'fuse terminal 230 V'):
        if n := sum(i['kind'] == k for i in items):
            line(all_, k, n)
    line(all_, 'earth bar 24 screws', 2)
    line(all_, 'single wires and ends', 1)
    cables(all_, B['common'].numbered)
    network(all_, B['common'].numbered)
    return L


def replaced(B):
    """Lump sums in the lists of the cells that the new list takes the place of. usd is the sum of the line, before freight and reserve."""
    out = []
    for r in celldevices.rd('inputs/cell_replaces.csv'):
        if r['cell'] not in B['set'].cells:
            continue
        row = next((q for q in celldevices.rd(r['table']) if q['item'] == r['item']), None)
        n, each = (float(row.get('pieces') or 1), float(row['usd'])) if row else (0, 0)
        out.append(dict(cell=r['cell'], table=r['table'], item=r['item'], pieces=n, usd_each=each, usd=round(n * each, 2), why=r['why'] if row else 'not in that table any more'))  # fmt: skip
    if not B['set'].line:
        return out
    # verify/src/models/motormaking.rs counts one bought drive for four step motors, and starters.csv a drive with each small motor
    p = next(p for p in B['plans'] if p.cell.name == 'Motors')
    steps = sum(d['material'] in celldevices.STEP for d in p.cell.parts if d['make'] == 'buy')
    small = 'small drive for a motor without brushes'
    # and so do milling.rs and turning.rs, from the parts and the axes of those cells
    mill = sum(
        r['make'] == 'buy' and r['material'][:3] in ('M42', 'M57') for r in celldevices.rd('Mill/data/parts.csv')
    )
    lathe = sum(not r['motor'].startswith('M60') for r in celldevices.rd('Lathe/data/axes.csv'))
    now = 'step motors, one drive for four. The new list has the drives one by one, and where no axis can fall it is our D4'
    for cell, item, n, table, why in (
        ('Motors', 'CL57E-4A', -(-steps // 4), 'Motors/inputs/starters.csv', f'{steps} {now}'),
        ('Motors', small, sum(d['item'] == small for d in p.cell.devices), 'Motors/inputs/starters.csv', 'the price of the M36 there has its drive in it'),
        ('Mill', 'CL57E-4A', -(-mill // 4), 'Mill/data/parts.csv', f'{mill} {now}'),
        ('Lathe', 'CL57E-4A', -(-lathe // 4), 'Lathe/data/axes.csv', f'{lathe} {now}'),
    ):  # fmt: skip
        each = float(B['prices'][item]['usd'])
        out.append(dict(cell=cell, table=table, item=item, pieces=n, usd_each=each, usd=round(n * each, 2), why=why))  # fmt: skip
    return out


def fan_door(n, cabinet=''):
    """What the door of a big cabinet needs for its n fans, and for the way out where cabinet_air.csv has one."""
    x = [f'{x:g}' for x in sorted(x + cabinets.SIZE['filter fan'][0] / 2 for _, x in cabinets.fans_of(cabinet)[:n])]
    x = ', '.join(x[:-1]) + ' and ' * (n > 1) + x[-1]
    out = cellcabinet.air(cabinet)
    y = cabinets.OUT_Y + cabinets.SIZE['exhaust filter'][1] / 2
    return [
        '',
        f'Each fan needs an opening of 124 x 124 mm in the door. Seen from outside, from the lower left corner of the door, its middle stands at x {x} and y {cabinets.FAN_Y + cabinets.SIZE["filter fan"][1] / 2:g} mm. '
        f'Round it go four holes of {cabinets.FAN_HOLE:g} mm on a square of {cabinets.FAN_SQUARE} mm, for the screws M4 x 12 of our own fan M36C. The frame of a bought fan covers them.',
        (
            f'The air leaves above the fans, at the same x and at y {y:g} mm: openings of 125 x 125 mm with the same four holes, for our own exhaust filter {out[2]}.'
            if out
            else '**This cabinet is not in v1, so nobody has to build or cut anything here now.** Its way out for the air is not drawn yet. Before it runs, its door needs one above each fan, 125 x 125 mm, and rows in [cabinet_air.csv](../../Motors/inputs/cabinet_air.csv) like the cabinets of the first line.'
        ),
    ]


def door_cuts(cabinet):
    """What somebody cuts into a small cabinet for its own fan and filter."""
    Q = cellcabinet.openings(cabinet)
    if cellcabinet.air(cabinet) is None:  # not decided yet, a cell of the second line
        return []
    if not Q:
        return ['Its box makes so little heat that it needs no fan and no opening.', '']
    end = Q[0][0] == 'M36D'
    bought = cabinet.startswith('Motors:')
    where = (
        'the narrow end of the cabinet, behind the door in the back wall of the cell'
        if end
        else 'the door of the bought cabinet' if bought else 'the lid'
    )
    T = [
        f'Openings in {where}, seen from outside, mm from its lower left corner{" with the lid closed" if end else ""}:',
        '',
    ]
    x, y = ('44', '78') if end else (f'{cabinets.FAN_SQUARE / 2:g}',) * 2
    T += table(
        [
            (
                f'[{k}](../../Motors/made/{k}.pdf)',
                'air in' if not i else 'air out',
                f'{a:g} / {b:g}',
                f'{w:g} x {h:g}',
                f'four of {cabinets.FAN_HOLE:g}, {x} to both sides, {y} up and down',
            )
            for i, (k, a, b, w, h) in enumerate(Q)
        ],
        ('for', '', 'middle x / y', 'opening', 'holes'),
    )
    if end:
        S = ownheads.slots('M36D')
        T += [
            '',
            f"The door in the back wall has {len(S)} level slots of {ownheads.GRILLE['M36D']['sheet'][0]:g} x {S[0][1] - S[0][0]:.1f} at each of the same places and eight holes of 6 mm for rivet nuts M4: [drawings of the cell](../build/drawings.pdf). The bars of {ownheads.GRILLE['M36D']['bars'][1]:g} mm between the slots are steel and stay: a kick may break the printed grille, but no arm gets past them to the axes. A straight wire finds no way through the grilles.",
        ]
    elif bought:
        T += [
            '',
            'Nobody sells it with these openings, so the workshop cuts them: take the door off, put tape on it, mark both openings and the eight holes, drill the corners, cut with a jigsaw and break the edges. Paint them. Look first that no stiffener and no lock stands behind them: no data sheet shows the inside of the door. Then the cabinet is no longer IP66. The grilles keep every straight wire out, but not water from a hose.',
        ]
    else:
        T += [
            '',
            'They stand on the sheet of the lid in the [drawings of the cell](../build/drawings.pdf). The lid lies outside of the housing, where no chip and no coolant flies. The grilles keep every straight wire out, but not water from a hose.',
        ]
    return T + ['']


def doors():
    """Every way through the guard and what watches it. The tables of the line number the locks of its doors and name no side."""
    panels = [r for r in celldevices.rd('Frame/guard.csv') if r['kind'] in ('door', 'mouth')]
    locks = sorted(
        {r['device'] for r in celldevices.rd('Electrical/Safety/contacts.csv') if re.fullmatch(r'B\d+', r['device'])}
    )
    gates = {r['item'] if 'item' in r else next(iter(r.values())) for r in celldevices.rd('Frame/guard_extra.csv')}
    order = {'front': 0, 'back': 1, 'left end': 2}
    out, left = [], list(locks)
    for r in sorted((r for r in panels if r['kind'] == 'door'), key=lambda r: order.get(r['side'], 9)):
        b = left.pop(0) if left else 'NONE'
        n = int(b[1:]) if b != 'NONE' else 0
        out.append((f'door, {r["side"]}', f'`{b}`, lock with two contacts and a coded tag', f'line, A1 inputs {17 + 2 * n} and {18 + 2 * n}'))  # fmt: skip
    for r in panels:
        if r['kind'] == 'mouth':
            out.append((f'mouth, {r["side"]}', 'no switch: it is always open. Behind it both hatches of the mill cell have a lock each', 'cells, see the mill cell'))  # fmt: skip
    if any('gate' in g for g in gates):
        out.append(('gate at the east end of the aisle', 'no switch: it keeps people from falling 863 mm and falls shut by a spring', 'none. It stands inside the guard: nobody gets there without opening a locked door of the line, and then everything is off'))  # fmt: skip
    return out


def wires_by_cable(W):
    R = {}
    for w in W:
        if w['cable'] not in ('cabinet', 'plug') and w['mm2'] != 'cable':
            r = R.setdefault(w['cable'], dict(cores=0, mm2=0, m=0))
            r['cores'] += 1
            r['mm2'], r['m'] = max(r['mm2'], w['mm2']), max(r['m'], w['length_m'])
    return R.values()


def table(rows, head):
    return ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows]  # fmt: skip


def cell(B, p, n):
    c, o, s = p.cell.name, B['safe']['out'][p.cell.name], lambda k: B['setting'](p.cell.name, k)
    own = next(k for k in B['shelves'] if k.startswith(c + ':'))
    heat = next(h for h in B['heat'] if h['cabinet'] == own)
    away = sorted(i['device'][len(c) + 1 :] for x in B['shelves'].values() for i in x.items if i['device'].startswith(c + ' ') and ':' not in i['device'])  # fmt: skip
    T = [f'# Electric design of the {c.lower()} cell', '', f'> {SIGN}', '']
    T += [f'{len(p.cell.devices)} devices, {len(p.numbered)} wires, {len(p.fuses)} fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.', '']  # fmt: skip
    T += ['## Feed', '']
    T += table([(r['circuit'], r['what'], r['phase'], r['full_A'], r['load_A'], r['breaker'], r['residual_device'], f"{r['cable_mm2']} mm², {r['length_m']} m", r['contactors']) for r in p.circuits], ('circuit', 'what', 'phase', 'A at its limit', 'A at usual work', 'breaker', 'residual device', 'cable', 'contactors'))  # fmt: skip
    T += ['', f'In front of them stands {p.main[0]}, {p.main[1]}. Everything is 230 V, 50 Hz, in the [cells cabinet](../../Electrical/Cells). Residual devices: 30 mA, type A.', '']  # fmt: skip
    T += ['`python evals/cellsupply.py --list` shows what hangs on each supply, and the check without `--list` whether each part gets the voltage that it takes.', '']  # fmt: skip
    if hot := [d['name'] for d in p.cell.devices if d['item'] == 'TC1']:
        T += [f'**230 V that a stop leaves on.** The temperature controllers {" and ".join(hot)} take 100 to 240 V AC and not 24 V. They go on showing the temperature while a stop holds the heaters off. Their 230 V comes from {hot_feed(p)}, over a glass fuse of 1 A in the cells cabinet (F4) and a cable of its own, apart from the wires of 24 V. Three places need the label "live with the stop pressed": F4 and both controllers. Each controller has a cover over its terminals. All of it goes dark with the main switch and with {p.main[0]}.', '']  # fmt: skip
    T += ['## Cabinet', '', f"{own.split(': ')[1]}: {heat['loss_W']} W of heat, {heat['inside_C']} °C inside at 30 °C in the room with {heat['fans']} fan(s). Limit {heat['limit_C']} °C.", '']  # fmt: skip
    T += door_cuts(own)
    if away:
        T += [f'These found no room there and stand in the cells cabinet: {", ".join(away)}.', '']
    T += ['## Safety circuit', '']
    pw = f'`{o["power"][0]}` and `{o["power"][1]}`'
    why = ['stop button', 'the line (its doors, stop buttons, smoke)', 'a hatch' if o['locks'] else 'the cover or the scrap drawer of the laser box'] + ['a wheel that turns too fast'] * (c == 'Lathe')  # fmt: skip
    T += [f'- What stops the cell: {", ".join(why)}. The program stops the axes at once. {s("coast_s"):g} s later {pw} cut motors, brakes, valves{" and heaters" if c == "Motors" else ""}.']  # fmt: skip
    if o['locks']:
        T += [f'- Open: press the open button beside the hatch. The cell stops. {s("wait_s"):g} s after the contactors have dropped the lock can get current: press the button again, hold it and {"push the bar back" if c == "Gauge" else "pull"}. Then the hatch has to be opened and shut once, or the blue button does nothing.']  # fmt: skip
    T += [f'- Start: only with the blue button, after {"the hatch is" if o["locks"] else "cover and drawer are"} shut and nobody presses a stop button. When the line stopped the cell, the reset at the door of the line is enough.']  # fmt: skip
    if o['beam']:
        T += [f'- Laser: `{o["beam"][0]}` and `{o["beam"][1]}` in series cut the 230 V of the source as soon as leaf, cover or scrap drawer opens, without a delay. The leaf lets the laser start again by itself, because no person fits behind it. Cover and drawer need the blue button. The yellow lamp hangs on the same two wires. The enable input of the source is used by the program only and is never trusted.']  # fmt: skip
        T += ['- Cover and scrap drawer stop the whole cell, heaters too. So empty the drawer between two jobs, and press the blue button when it is in again.']  # fmt: skip
        T += ['- Leaf, cover and drawer have two inputs each. In one row with the cover, a contact that hangs there would be forgotten as soon as somebody opens the drawer (ISO/TR 24119). `python evals/cellsafety.py` plays that.']  # fmt: skip
        T += ['- The housing is meant to make the source a class 1 product after IEC 60825-1. Whether it does is for the laser safety officer to say.']  # fmt: skip
        T += ['- Heaters: the limit of the temperature controllers opens one contactor, two thermostats with a reset by hand open the other.']  # fmt: skip
    if p.ducts:
        T += gland(p)
    T += entry(p.cell)
    if c == 'Lathe':
        T += [f'- Wheel: limit {s("large_rpm_max"):g} 1/min, and {s("small_rpm_max"):g} 1/min only while both contacts of the switch at the cover of the small wheel are closed. Too fast: power goes at once. The hatches open only when both sensors see standstill.']  # fmt: skip
    if c == 'Gauge':
        T += gauge()
    ask = [(d['name'], d['safe_state'][3:] or 'no start', d['signal'].split(',')[0]) for d in p.cell.devices if d['safe_state'].startswith('0: ') and d['name'] != 'Cell may run' or 'code' in d['name'] and d['kind'] == 'limit']  # fmt: skip
    if ask:
        T += ['', '### What the program has to ask', '', 'These signals are not part of the safety circuit. The program reads them before each start and while the cell works, and stops the cell itself.', '']  # fmt: skip
        T += table([(n, s_, w) for n, s_, w in ask], ('signal', 'without it', 'what it tells'))
    T += ['', '[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.', '']  # fmt: skip
    T += loops(c) + ['']
    T += ['## Order of work', '']
    T += [f'{i}. {x}' for i, x in enumerate((
        'Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.',
        'Cabinets after [layout.csv](layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.',
        'Cables after [cables.csv](cables.csv).' + (' Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the cells cabinet.' if o['locks'] else ''),
        'Fuses last, one after the other: [fuses.csv](fuses.csv).',
    ), 1)]  # fmt: skip
    T += ['', '## Tests before the first start', '']
    tests = ['Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).']  # fmt: skip
    tests += ['Residual devices with a tester at 30 mA, and the loop impedance at the last supply.', 'Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.']  # fmt: skip
    tests += [f'Contactors by hand: take one of {pw} out of action. The cell must still stop with the other one, and it must not start again.']  # fmt: skip
    if o['locks']:
        tests += ['Pull one wire of each lock channel. The cell stops. Take the mains away while the hatch is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.']  # fmt: skip
    if c == 'Gauge':
        tests += ['Hold the board of each hatch in front of the springs of the next one: the cell must not start. Lay foil over all six springs: it must not start either.']  # fmt: skip
    if o['beam']:
        tests += ['Laser contactors with a lamp in place of the source: leaf up, cover off, drawer out, stop button. Pull one wire of each switch: the lamp stays off until it is back. Only then connect the source, and only with the laser safety officer.', 'Press heaters: hold each thermostat in hot air and see the second contactor drop.']  # fmt: skip
    if c == 'Lathe':
        tests += ['Take one wheel sensor off while the wheel turns slowly: the cell stops.']
    tests += [
        'Phases, breakers and the full load together with the line: see the [cells cabinet](../../Electrical/Cells).'
    ]
    T += [f'{i}. {x}' for i, x in enumerate(tests, 1)]
    T += ['', '## Still open', ''] + ['- ' + x for x in OPEN[c]]
    T += ['- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of small drives, valves and sensors are plain names, the numbers stand in the leaflets.', '']  # fmt: skip
    return '\n'.join(T)


def loops(c):
    """The cables that go to moving parts, from data/loops.csv and inputs/cell_leads.csv."""
    L = known_loops(c)
    if not L:
        return ['', '## Cables that move', '', 'Nobody has looked for their places yet: `python design/src/cellloops.py` does that as soon as the drawings of the cell stand. Their lengths are counted from place to place.']  # fmt: skip
    T = ['', '## Cables that move', '', f'{len(L)} bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.', '']  # fmt: skip
    T += table([(r['group'], r['carried_by'], r['cables'], r['kind'], r['bend_mm'], r['length_mm'], r['strap_moving'], r['strap_still']) for r in L], ('to', 'from', 'cables', 'as', 'bend, mm', 'length, mm', 'strap that moves', 'strap that stands'))  # fmt: skip
    T += ['', 'A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.', '']  # fmt: skip
    soft = [r for r in celldevices.rd('inputs/cell_leads.csv') if r['cell'] == c]
    if soft:
        T += ['Some ends are softer than the rest of their cable, or go through a slip ring:', '']
        T += [f'- {r["cable"]}: {r["why"]}.' for r in soft]
    return T


def gland(p):
    return [
        '',
        '### Cables into the laser box',
        '',
        'All other cables come up in the nearest riser behind the shelf and run along the back channel. Into the box they go through the cable gland: **one cable in each hole**, black foam rubber round it, or light gets out beside it. The thin ones in the first half have to go through before their plugs are on.',  # fmt: skip
        '',
        *table([(r['z'], r['hole_mm'], r['half'], r['cable'], r['outside_mm'], r['what']) for r in p.gland], ('z of the hole, mm', 'hole, mm', 'where', 'cable', 'outside, mm', 'what')),  # fmt: skip
        '',
        f'{p.spare or "No"} hole is free. The outsides are calculated from cores and cross-sections. [gland.csv](gland.csv) is the same table.',
    ]


THROUGH = {  # which wall has the opening for the cables, and what stands behind it
    'Mill': 'in the left wall of the housing, into the foot of the cabinet. From there they go up through its floor, with a loop of 700 mm so that it can roll out, and through the other side of the foot to the machine',
    'Lathe': 'from below into the cabinet, and from its right side through the left wall of the housing',
    'Gauge': 'in the back wall of the housing, at its left end over the motor of X',
}


def entry(cell):
    if 'Cable bar' not in cell.at:
        return []
    return [
        '',
        '### Cables into the housing',
        '',
        f'All cables and hoses from outside come in through one opening of 60 mm width, {THROUGH[cell.name]}. Take the upper bar off, lay the cables in layers between the strips of foam, and screw the bar on again: the foam closes round them. No hand gets as far as this opening, and chips and coolant stay inside.',
    ]


def gauge():
    R = celldevices.rd('inputs/cell_codes.csv')
    pair = lambda h, k: next(f'{r["spring_a"]} and {r["spring_b"]}' for r in R if (r['hatch'], r['channel']) == (h, k))
    return [
        '',
        '### One lock for four hatches: is that enough?',
        '',
        'The bar with its lock alone is not enough: the lock sees the bar and not the hatches. With a hatch wide open the bar still slides to its place. The springs alone are not enough either: they see an open hatch but do not hold it while the cutter runs down. Together they do both, in two channels each:',  # fmt: skip
        '',
        '- `Lock`: channel 1 is its door contact (the key of the bar is in), channel 2 its lock contact (the bolt is in).',
        '- `Contact board` to `Contact board 4`: six springs at each hatch. The board in the hatch joins one pair of them for each channel. The four hatches stand in a row in both channels.',
        '- The two groups have **inputs of their own** and the program joins them. In one common row every opening would open the contacts of the lock first, both channels would drop together, and a chip that bridges two springs would never be noticed.',
        '- Four hatches in one row still hide a fault when a second hatch is opened after the faulty one (ISO/TR 24119). So this circuit is meant for performance level d at most, and each hatch has to be opened alone once a month.',
        '',
        *table(
            [(h, pair(h, '1'), pair(h, '2')) for h in sorted({r['hatch'] for r in R})],
            ('hatch', 'channel 1: springs', 'channel 2: springs'),
        ),
        '',
        'Neighbours never belong to the same channel: a chip between them joins channel 1 and 2, and the test pulses of the controller show it. Foil over all six does the same. No pair stands twice, so the board of one hatch closes no channel at another.',
        '',
        'What the mechanics have:',
        '',
        '- The hooks let go after 27 mm of the 30 mm, long after the key has left the bolt of the lock. The pull of a person is calculated in `verify` (`gauging.pull`).',
        '- The key and its arm sit on six and two screws and on two pins each. The heads have to be of a kind that only turns one way, and the holes for the pins are drilled when the key is set in its slot. No spare key near the cell.',
        '- A lip stands above the springs. Chips that fall past an open hatch land on it.',
        '- The boards are in [bridge/](../bridge). Press the springs in so far that a free tip stands 2.5 to 3.5 mm out of the front. The board of a closed hatch pushes it back to 1.5 mm, so a hatch that is open by more than 2 mm leaves the springs. Try it with a feeler gauge.',
    ]


def settings(B):
    R, S = B['safe'], B['set']
    T = [
        (
            '# Settings of the safety controller of the cells'
            if S.line
            else f'# Settings of the safety controller in the {S.cabinet}'
        ),
        '',
    ]
    kinds = [k for _, k in S.modules]
    T += [
        f'> {SIGN}',
        '',
        'For the program MOSAIC Safety Designer (free from the maker). Type it in once, compare it line by line with a second person, let the program test it, print its report and write its checksum here: `________`.',
        '',
        '**Not loaded, not tested, not released.**',
        '',
        f'- Units: {", ".join(f"{m} {k}" for m, k in S.modules)}.'
        + ' The three MI8O2 have the node numbers 0, 1 and 2, the MI8 is node 0 of its own kind.' * S.line,
        '- E-STOP and E-GATE: two closed contacts, simultaneity 500 ms, no manual reset in the block, no test at start-up. Test outputs: first pair of a module 13 and 14, second pair 15 and 16, and so on.'
        + ' On the MI8 they are 9 to 12.' * ('MI8' in kinds),
        '- OSSD DOUBLE: reset automatic, external K time monitoring on. Terminals 7 and 11 are their feedback.',
        '- Terminals 8 and 12 are status outputs. They are not safe and only tell the program that a cell may run.',
        f'- Free: {R["free"]["inputs"]} inputs, {R["free"]["pairs"]} pairs among them, {R["free"]["output_pairs"]} double outputs, {R["free"]["status"]} status outputs.',
        '',
    ]
    for c, rows in R['logic'].items():
        if not rows:
            continue
        T += [f'## {c or "For all cells"}', '', *table([(a, b, i, f'{v} {u}'.strip(), m) for a, b, i, v, u, m in rows], ('name', 'block', 'connected to', 'value', 'what it means')), '']  # fmt: skip
    for p in B['plans']:
        if hot := [d['name'] for d in p.cell.devices if d['item'] == 'TC1']:
            T += [
                '## What stays live with the stop pressed',
                '',
                f'230 V in the {p.cell.name.lower()} cell, for its temperature controllers. Three places need the label "live with the stop pressed":',
                '',
                f'1. The fuse F4 in the {S.cabinet}, behind the breaker {hot_feed(p)}.',
                *(
                    f'{i}. The controller {d}, in the own cabinet of that cell, with a cover over its terminals.'
                    for i, d in enumerate(hot, 2)
                ),
                '',
                f'Before somebody opens a cover: main switch off, padlock on, measure. {p.main[0]} takes this cell away alone. The heaters themselves go off in a stop, by their contactors.',
                '',
            ]
    T += [
        '## To ask the maker before ordering',
        '',
        '- The coil of the LC1D09BD on an output: the same question as for the contactors of the line, see [the settings of the line](../Safety/settings.md).',
        *(['- The sensor PR08-2DP on the MV0.'] if 'MV0' in kinds else []),
        '',
    ]
    return '\n'.join(T)


def shared(B):
    R, S, usd = B['safe'], B['setting'], lambda k: float(B['prices'][k]['usd'])
    g = next(c for c in B['common'].circuits if c['circuit'] == 'FB00')
    f = {k: v + (g['full_A'] if k == B['low'] else 0) for k, v in B['full'].items()}
    u = {k: v + (g['load_A'] if k == B['low'] else 0) for k, v in B['usual'].items()}
    top, limit = max(f.values()), S('*', 'building_A')
    heat = next(h for h in B['heat'] if h['cabinet'] == B['set'].cabinet)
    buy = buying(B)
    by = C.Counter()
    for r in buy:
        by[r['cell']] += r['usd']
    gone = C.Counter()
    for r in replaced(B):
        gone[r['cell']] += r['usd']
    rows = [(c['cell'] if c['circuit'] != 'FB50' else 'laser', c['phase']) for c in B['circuits']]
    laser = next(c for c in B['circuits'] if c['circuit'] == 'FB50')
    own, four = sum(usd(k) for _, k in B['set'].modules), 4 * usd('MI8O2') + usd('MI8') + usd('MV0')
    T = ['# Cells cabinet', '', f'> {SIGN}', '']
    T += [
        'A fourth steel cabinet, 1200 x 800 x 300 mm like the other three. It feeds the motor, mill, lathe and gauge cell, holds their contactors and their safety controller, and whatever found no room in the small cabinets of the cells.',
        '',
        f'Its place is an assumption: outside the right end of the guard, middle at x {S("*", "cabinet_x"):g}, y {S("*", "cabinet_y"):g}, z {S("*", "cabinet_z"):g} mm. Cable lengths follow from it. The [floor plan](../../Papers/Floor_plan.md) keeps 1,400 mm free before its door, and `python design/src/floor.py --check` tests that.',
        '',
        '## Phases',
        '',
        *table([(k, round(B['line'][k], 1), round(f[k] - B['line'][k], 1), round(f[k], 1), round(u[k], 1)) for k in f], ('phase', 'line, A', 'cells at their limit, A', 'sum, A', 'sum with the cells at usual work, A')),
        '',
        'Who hangs where: ' + ', '.join(f'{c} on {p}' for c, p in dict.fromkeys(rows)) + f', supply of the safety circuit on {B["low"]}.',
        '',
        f'- "At their limit" means every supply gives all it can and the laser takes 2.8 kW, all at once. The fullest phase then has {top:.1f} A. '
        + (
            f'That is under the breaker of {limit:g} A in the building and under the filter of 36 A. **No rule is needed that keeps two things from running together.** The margin is only {limit - top:.1f} A. The laser stands in it with its full {laser["full_A"]:.1f} A, although a resistor holds it at about {laser["load_A"]:.1f} A.'
            if top < limit
            else f'**That is above the breaker of {limit:g} A in the building: laser and mill must not run at full power together.**'
        ),
        f'- The program holds the laser at 300 W of light, about {laser["load_A"]:.1f} A. The wires, the breaker and the contactors stand the full 2.8 kW.',
        '- The filter FN3280H-36-33 of planning/swaps.csv is enough. The breaker of the building has to be 32 A, C curve, three phases with N.',
        '- The feed to this cabinet has a breaker of its own, FC, C25 3P+N, in the power cabinet between the filter and the contactors of the line. So a stop of the line does not cut it by force: the cells stop over their own contactors.',
        '- Proposed: C25 for this feed, behind C32 as the main breaker of the line. An overload opens the nearer breaker first. A short circuit may open both, and the breaker of the building with them. The electrician decides.',
        '',
        '## Safety controller',
        '',
        f'The controller of the line has 0 free inputs and 0 free outputs. The four cells need {R["free"]["inputs_used"]} inputs, 8 double outputs, 4 status outputs and a speed module. So they get their own: {", ".join(k for _, k in B["set"].modules)}, US${own:,.0f}. '
        f'Four expansion modules MI8O2, an MI8 and an MV0 on the controller of the line would cost US${four:,.0f} and would open its checked program again.',
        '',
        '- The line tells it over two contacts that it may run: pole 4 of `K5` (terminals 41 and 44, free until now) and terminal 14 of `K2`. If the two disagree for longer than 8 s, the cells stop until the supply is switched off and on. These wires and the breaker of the feed are the only change in the power cabinet.',
        '- A stop button of a cell stops the four cells and not the line. Its plate has to say so. A stop button of the line stops everything.',
        '- An open door of the line stops the cells too. That is on the safe side: the hatches have locks of their own. The person who signs may allow the closed cells to go on.',
        '- The controller has no battery. In a power cut all contactors open and all locks stay shut: they are locked by a spring. They open by hand with the key release of the lock.',
        '',
        '## Ways through the guard',
        '',
        *table(doors(), ('way', 'what watches it', 'controller and inputs')),
        '',
        'Which number belongs to which side is a proposal, in the order front, back, left end. The tables of the line only number the doors. An open door of the line stops the line and all four cells.',
        '',
        '[settings.md](settings.md) has every block and value. `python evals/cellsafety.py` plays every single fault through it, `python evals/cellwiring.py` checks the wires.',
        '',
        '## Heat',
        '',
        *table([(h['cabinet'], h['loss_W'], h['fans'], h['inside_C'], h['limit_C']) for h in B['heat']], ('cabinet', 'loss, W', 'fans', '°C inside at 30 °C outside', 'limit, °C')),
        '',
        f'The cells cabinet has {heat["fans"]} fans of 55 m³/h.',
        *fan_door(heat['fans'], heat['cabinet']),
        '',
        '## What it costs',
        '',
        *table([(k, f'{v:,.0f}', f'{gone[k]:,.0f}', f'{v - gone[k]:,.0f}') for k, v in by.items()] + [('**sum**', f'**{sum(by.values()):,.0f}**', f'{sum(gone.values()):,.0f}', f'**{sum(by.values()) - sum(gone.values()):,.0f}**')], ('for', 'new list, US$', 'takes the place of, US$', 'more than before, US$')),
        '',
        f'[buying.csv](buying.csv) has every line. {sum(r["usd"] for r in buy if r["basis"] == "guess") / sum(by.values()) * 100:.0f} % of the sum is guessed. Freight and tax are not in it. [replaces.csv](replaces.csv) names the lines of the cells that fall away, with their sums.',
        '',
    ]  # fmt: skip
    return '\n'.join(T)
