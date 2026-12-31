"""README files of the sets of cells behind the first one, see cellsets.py. The texts of the four cells of the line are in celltext.py. Called by cellwires.py."""

import collections as C

import celldevices
import cellsets
from celltext import SIGN, buying, fan_door, loops, replaced, table

OPEN = {  # what a person still has to do, by cell
    'Lift': (
        'Measure how long the slide still moves after the contactors have opened, up and down, with a full tray. The door stays locked for twice the assumed time.',
        'The door has one lock and nothing else that sees it. If the key of the lock breaks off inside, both channels stay closed over an open door. The person who signs has to accept this for one lock, or a second switch comes to the door (EN ISO 14119).',
        'The door swings, so its key has to be the radius actuator ACR-1. Ask the maker for a drawing before the key is set: its body and its holes in our drawings are an assumption. Use screws that only turn one way, then drill the two holes for the pins.',
        'Take the bronze nut out once and let the slide stand on the steel nut: the signal of the gap switch has to go, and the lift must not start. Do this with the platform empty and held from below.',
        'Take the motor off once with a full tray in the middle of the way: the slide has to stay where it is, held by the thread alone. This is calculated with friction from tables and nobody has tried it.',
    ),
    'Axis': (
        'Wire the 22 pins of each contact block, and the pads of every tray, in the same order: two side by side for each of the four motor wires, because a pin carries 3 A and the largest motor takes 4 A, six for the encoder, three for the home switch, two for the brake, one for earth, and two spare.',
        'The pins of a place without a tray are bare. The program takes the current of its motor away before a tray moves, but 24 V for the home switch and 5 V for the encoder stay there. Chips and loose screws on them blow a fuse of the drive. Put a flap over them or keep the table clean.',
        'Measure how far the hook with a full tray and the table still go after the contactors have opened. The hatch stays locked for twice the assumed time.',
        'The hatch has one lock and nothing else that sees it. If its key breaks off inside, both channels stay closed over an open hatch. The person who signs has to accept this for one lock, or a second switch comes to the hatch (EN ISO 14119).',
        'Take the motor off each of the three slides once: it has to stay where it is, held by its thread of 8 x 2 alone.',
        'One axis of a line has a servo with a drive of its own for 230 V. This cell cannot run it in, people do it.',
        'The torque rings are our own. Load each one with a weight on a lever and write its two numbers down before it turns a screw that counts (trial P29).',
        'The registers of the module for the torque rings are not known: its leaflet has to come with the part.',
    ),
    'LongMill': (
        '**A person can lean far into this machine.** Each door opens 1.7 m wide and 0.67 m high, 0.7 m above the floor, and a slim person could climb in. The locks shut behind whoever does. The person who signs has to say whether a bar across the opening, a lock with a release from inside or a stop button inside is needed.',
        'Each door and the hatch have one lock and nothing else that sees them. If its key breaks off inside, both channels stay closed over an open door. The person who signs has to accept this for one lock, or a second switch comes to each of them (EN ISO 14119).',
        'Measure the run-down of the spindle from 24,000 1/min with its drive unplugged. The locks wait 60 s, the calculated time is 20 s with an assumed friction.',
        'Nobody has calculated whether housing, doors and hatch stop a broken cutter (ISO 23125 or EN 12417). The spindle stays unplugged until somebody has signed that.',
        'A competent person judges fire and dust (finding F154): aluminium and steel are cut dry in one housing. The program asks the switches at bin and trays and lets a person confirm that the bed is clean, but it cannot see dust in a corner. An extinguisher of class D stands beside the machine.',
        'Trial P27: switch one motor of the bridge off while it moves. The program stops when both sides differ by 0.2 mm, and nothing may bend.',
        'The drawings do not have the bodies of the locks, the buttons and the switches at the trays yet. Their cables end at the door, the hatch and the tray itself.',
        'The CAN cable from the computer to the drives is longer than in the mill cell. At 1 Mbit/s it may be 25 m long: measure it, and set the resistor of 120 ohm at both ends only.',
    ),
}
STOPS = {  # what stops a cell besides its stop button and its lock
    'Lift': 'the open shutter of the axis cell. Then the cell pulls or pushes a tray, and the lift has no power. It gets power again by itself when the shutter has shut, because no person reaches there',
    'LongMill': 'the hatch',
    'Axis': 'an open shutter while the door of the lift is not shut and locked: then an arm could reach from the lift into the cell. With one of the two shut the cell goes on, so a person can fill the lift while it works. The stop button at the door of the lift stops the cell too',
}
LOCKED = {'Lift': 'The lock gets no current while the shutter of the axis cell is open.'}
DOOR = {'Lift': 'door', 'LongMill': 'door'}
PORTS = 'Port 3 goes to the drives of the [long mill](../LongMillCabinet/README.md). '
MORE = {  # one more test before the first start
    'LongMill': 'Open the hatch, shut it and press only the blue button at the doors: nothing may start. Press the one at the hatch, then the one at the doors: now it starts. Open a door and shut it: the one at the doors is enough. Stand at each door, at the hatch and at the end of the machine and look whether you can see the other openings.',
    'Lift': 'Open the shutter of the axis cell by hand while the lift moves: it has to stop. Hold the open button of the door with the shutter open: the lock must not open.',
    'Axis': 'Open the door of the lift with its button and push the shutter open by hand: the cell has to stop, and the blue button must do nothing until one of the two is shut. With the shutter shut the open door of the lift must not stop it. Then plug an axis into a tray and press a stop button while its motor turns: it has to lose its power with all the others.',
}


def name(c):
    return {'Lift': 'tray lift', 'LongMill': 'long mill'}.get(c, f'{c.lower()} cell')


def cell(B, p):
    c, S = p.cell.name, B['set']
    o, s = B['safe']['out'][c], lambda k: B['setting'](c, k)
    link, door = f'[{S.cabinet}](../../{S.folder})', DOOR.get(c, 'hatch')
    own = next((k for k in B['shelves'] if k.startswith(c + ':')), None)
    T = [f'# Electric design of the {name(c)}', '', f'> {SIGN}', '']
    T += [f'{len(p.cell.devices)} devices, {len(p.numbered)} wires, {len(p.fuses)} fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.', '']  # fmt: skip
    T += ['## Feed', '']
    T += table([(r['circuit'], r['what'], r['full_A'], r['load_A'], r['breaker'], r['residual_device'], f"{r['cable_mm2']} mm², {r['length_m']} m", r['contactors']) for r in p.circuits], ('circuit', 'what', 'A at its limit', 'A at usual work', 'breaker', 'residual device', 'cable', 'contactors'))  # fmt: skip
    T += ['', f'In front of them stands {p.main[0]}, {p.main[1]}. Everything is 230 V, 50 Hz, in the {link}. Residual devices: 30 mA, type A.', '']  # fmt: skip
    T += ['## Cabinet', '']
    if own:
        heat = next(h for h in B['heat'] if h['cabinet'] == own)
        T += [f"{own.split(': ')[1]}: {heat['loss_W']} W of heat, {heat['inside_C']} °C inside at 30 °C in the room with {heat['fans']} fan(s). Limit {heat['limit_C']} °C."]  # fmt: skip
        away = sorted(i['device'][len(c) + 1 :] for x in B['shelves'].values() for i in x.items if i['device'].startswith(c + ' ') and ':' not in i['device'])  # fmt: skip
        if away:
            T += ['', f'These found no room there and stand in the {S.cabinet}: {", ".join(away)}.']
    else:
        T += [f'It has none of its own. Drives, supplies, module and fuses stand in the {link}, and their names there begin with "{c}".']  # fmt: skip
    T += ['', '## Safety circuit', '']
    pw, lk = (' and '.join(f'`{k}`' for k in o[q]) for q in ('power', 'unlock'))
    T += [f'- What stops it: a stop button, the {door} and {STOPS[c]}. The program stops the axes at once. {s("coast_s"):g} s later {pw} cut {"motors and brakes" if any(d["kind"] == "brake" for d in p.cell.devices) else "the motors"}.']  # fmt: skip
    T += [f'- Open: press the open button beside the {door}. The machine stops. {s("wait_s"):g} s after the contactors have dropped the lock can get current over {lk}: press the button again, hold it and pull. Then the {door} has to be opened and shut once, or the blue button does nothing. {LOCKED.get(c, "")}'.rstrip()]  # fmt: skip
    T += [f'- Start: only with the blue button, after the {door} is shut and nobody presses a stop button.']
    if any(d['name'] == 'Seen button' for d in p.cell.devices):  # finding F153
        T += ['- **Two people, two ends:** the hatch lies 3.5 m away from the blue button. Who shuts it presses the blue button there first. Without that the one at the doors does nothing. It counts until the hatch opens again, so loading over the doors needs only the button at the doors. Both ends have a stop button.']  # fmt: skip
    T += [f'- A lost supply: the contactors open, {"the brake shuts" if any(d["kind"] == "brake" and d["axis"] for d in p.cell.devices) else "the axes stand on their threads"} and the {door} stays locked. The key release of the lock opens it by hand.']  # fmt: skip
    ask = [(d['name'], d['safe_state'][3:], d['signal'].split(' (')[0]) for d in p.cell.devices if d['safe_state'].startswith('0: ')]  # fmt: skip
    T += ['', '### What the program has to ask', '', 'These signals are not part of the safety circuit. The program reads them before each start and while the machine works, and stops it itself.', '']  # fmt: skip
    T += table(ask, ('signal', 'without it', 'what it tells'))
    T += ['', '[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.', '']  # fmt: skip
    T += loops(c) + ['', '## Order of work', '']
    T += [f'{i}. {x}' for i, x in enumerate((
        'Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.',
        f'The {S.cabinet} after its [layout.csv](../../{S.folder}/layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.',
        f'Cables after [cables.csv](cables.csv). Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the {S.cabinet}.',
        'Fuses last, one after the other: [fuses.csv](fuses.csv).',
    ), 1)]  # fmt: skip
    T += ['', '## Tests before the first start', '']
    T += [f'{i}. {x}' for i, x in enumerate((
        'Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).',
        'Residual devices with a tester at 30 mA, and the loop impedance at the last supply.',
        'Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.',
        f'Contactors by hand: take one of {pw} out of action. The machine must still stop with the other one, and it must not start again.',
        f'Pull one wire of each channel of the lock. The machine stops. Take the mains away while the {door} is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.',
        MORE[c],
    ), 1)]  # fmt: skip
    T += ['', '## Still open', ''] + ['- ' + x for x in OPEN[c]]
    T += ['- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of valves and sensors are plain names, the numbers stand in the leaflets.', '']  # fmt: skip
    return '\n'.join(T)


def shared(B):
    S, R, set_ = B['set'], B['safe'], lambda k: B['setting'](B['set'].key, k)
    first = cellsets.CELLS
    heat = next(h for h in B['heat'] if h['cabinet'] == S.cabinet)
    full, plug = sum(B['full'].values()), set_('plug_A')
    buy, by, gone = buying(B), C.Counter(), C.Counter()
    for r in buy:
        by[r['cell']] += r['usd']
    for r in replaced(B):
        gone[r['cell']] += r['usd']
    who = ' and '.join(f'[{name(c)}](../../{c}/electrical)' for c in S.cells)
    controller = sum(float(B['prices'][k]['usd']) for _, k in S.modules)
    T = [f'# {S.cabinet[0].upper()}{S.cabinet[1:]}', '', f'> {SIGN}', '']
    host, use = S.host == S.cabinet, f'Everything at its limit takes {full:.1f} A, {sum(B["usual"].values()):.1f} A at usual work.'  # fmt: skip
    why = [f'## Why it does not hang on the {first.cabinet if host else S.host}', '']
    if host:
        why += [
            f'- The breaker of the building has hardly 1 A to spare when the line and its cells take all they can ([{first.cabinet}](../{first.folder.split("/")[-1]}/README.md)). So this cabinet has a **plug of its own**: 230 V, {plug:g} A. {use}',
            '- The safety controller of the four cells is full, and its checked program stays as it is.',
            '- The socket must hang on a breaker of its own, not on the one of the line. It comes down from the ceiling over the cabinet, so no cable crosses the floor before the lift or a door of the guard. Behind it stands the main switch, which takes a padlock.',
            '- The line does not stop these machines, and they do not stop the line. They stand outside the guard or above it and have housings, locks and stop buttons of their own. **The person who signs has to agree to this**, and the plates of the stop buttons have to say which machine they stop.',
        ]  # fmt: skip
    else:
        why += [
            f'- **The plug of the {S.host} is too small.** {use} The spindle alone takes half of it. So this cabinet has a plug of its own: 230 V, {plug:g} A, on a breaker of its own.',
            f'- With a second plug in the {S.host} its main switch would leave half of it alive. Whoever repairs the lift would have to find two switches.',
            f'- The machine stands about 6 m away. Who works on it has the main switch beside it, and it takes a padlock.',
            '- A stop at the long mill does not stop lift and axis cell, and they do not stop the mill: no part goes from one to the other by itself. **The person who signs has to agree to this**, and the plates of the stop buttons have to say which machine they stop.',
        ]  # fmt: skip
    T += [
        f'A steel cabinet of 1200 x 800 x 300 mm like the others. It feeds {who} and holds {"computer, " * host}contactors, safety controller{", drives" * host} and supplies.'
        + ' The drives stand in the flat cabinet of the machine itself.' * (not host),
        '',
        f'Its place is an assumption: middle at x {set_("cabinet_x"):g}, y {set_("cabinet_y"):g}, z {set_("cabinet_z"):g} mm{" of the floor plan" * (not host)}. Cable lengths follow from it. The door needs 1,000 mm of free floor before it.',
        '',
        *why,
        '',
        '## Computer and network',
        '',
        f'It has no computer of its own. `{S.computer}` in the {S.host} runs the {name(S.cells[0])} over three cables of about 13 m: network port {S.lan(S.cells[0])} for its drives, line {S.numbers[0]} of the RS485 port for its modules, and the CAN cable of spindle and suction. Their adapter lies beside the computer, because a USB cable may only be 5 m long. The adapter is not isolated, so both cabinets need the earth wire between them.'
        if not host
        else f'The small computer `{S.computer}` runs the machines of the second line. It is the same as `PC4` in the {first.cabinet}, whose four ports are taken. Each machine has a network port of its own, so one pulled plug stops only one of them: {", ".join(f"port {S.lan(c)} {name(c)}" for c in S.cells)}. {PORTS}Port 4 goes to the network switch of the line in the power cabinet: over it the pages of the machines reach the network of the house. The modules hang on {"line" if len(S.numbers) == 1 else "the lines"} {" and ".join(map(str, S.numbers))} of the RS485 port `A20`.',
        '',
        '## Safety controller',
        '',
        f'{", ".join(k for _, k in S.modules)}, US${controller:,.0f}. It uses {R["free"]["inputs_used"]} inputs. Free: {R["free"]["inputs"]} inputs, {R["free"]["output_pairs"]} double outputs, {R["free"]["status"]} status outputs. In a power cut all contactors open and all locks stay shut: they are locked by a spring.',
        '',
        '[settings.md](settings.md) has every block and value. `python evals/cellsafety.py` plays every single fault through it, `python evals/cellwiring.py` checks the wires.',
        '',
        '## Heat',
        '',
        *table([(h['cabinet'], h['loss_W'], h['fans'], h['inside_C'], h['limit_C']) for h in B['heat']], ('cabinet', 'loss, W', 'fans', '°C inside at 30 °C outside', 'limit, °C')),
        '',
        f'The {S.cabinet} has {heat["fans"]} fan(s) of 55 m³/h.',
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
