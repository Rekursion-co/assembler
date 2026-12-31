# Electric design of the long mill

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

83 devices, 363 wires, 10 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|
| FB81 | NDR-240-24: electronics, sensors, lamps, fans and pumps, stays on | 1.16 | 0.68 | C10 | R8 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB82 | NDR-120-24: brakes, valves and small motors, goes off in a stop | 0.58 | 0.1 | C10 | R8 | 1.5 mm², 0.8 m | K81 and K82 in series |
| FB83 | UHP-500-48: step motors, goes off in a stop | 2.29 | 0.64 | C10 | R8 | 1.5 mm², 5.9 m | K81 and K82 in series |
| FB84 | UHP-1500-48: Spindle motor, goes off in a stop | 6.86 | 6.37 | C16 | R8 | 2.5 mm², 5.9 m | K81 and K82 in series |
| FB85 | UHP-500-48: Suction motor, goes off in a stop | 2.29 | 2.09 | C10 | R8 | 1.5 mm², 5.9 m | K81 and K82 in series |

In front of them stands FB80, C16. Everything is 230 V, 50 Hz, in the [long mill cabinet](../../Electrical/LongMillCabinet). Residual devices: 30 mA, type A.

## Cabinet

Cabinet: 224 W of heat, 39.8 °C inside at 30 °C in the room with 1 fan(s). Limit 45 °C.

These found no room there and stand in the long mill cabinet: G1, G2.

## Safety circuit

- What stops it: a stop button, the door and the hatch. The program stops the axes at once. 3 s later `K81` and `K82` cut motors and brakes.
- Open: press the open button beside the door. The machine stops. 60 s after the contactors have dropped the lock can get current over `K83` and `K84`: press the button again, hold it and pull. Then the door has to be opened and shut once, or the blue button does nothing.
- Start: only with the blue button, after the door is shut and nobody presses a stop button.
- **Two people, two ends:** the hatch lies 3.5 m away from the blue button. Who shuts it presses the blue button there first. Without that the one at the doors does nothing. It counts until the hatch opens again, so loading over the doors needs only the button at the doors. Both ends have a stop button.
- A lost supply: the contactors open, the brake shuts and the door stays locked. The key release of the lock opens it by hand.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the machine works, and stops it itself.

| signal | without it | what it tells |
|---|---|---|
| Blow air switch | no tool change and no cut | 1 while cone air or seal air is there, in |
| Cell may run | stop | 1 while the safety controller lets the cell run. At 0 the program stops all axes at once, power goes when the time to stop is over, in |
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed, in |
| Air pressure | no start and no tool change | 1 above 6 bar on the side of the mill, in |
| Suction switch | no cut | 1 while air flows through the filter, in |
| Tool held | the spindle must not turn | 1 while the drawbar stands high and holds a tool, in |
| Spindle water | the spindle stops | 1 while water flows, in |
| Probe | the search for a blank ends 1.5 mm behind its place | 1 while the probe is touched, in |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

6 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| Bridge | base | 6 | loop in spiral wrap | 60.0 | 1598 | 0 mm of strap, side +z at -657 1975 845 | 0 mm of strap, side -z at -657 1895 678 |
| X | Bridge | 6 | loop in spiral wrap | 69.5 | 625 | 0 mm of strap, side +z at -37 1953 1350 | 0 mm of strap, side -z at -74 1953 1165 |
| Z | X | 1 | loop in spiral wrap | 60.0 | 380 | 117 mm of strap, side -x at 74 1702 1115 | 11 mm of strap, side -x at 100 1821 1132 |
| Bridge | base | 13 | chain 25 x 57, bend 75 | 75.0 | 1646 | 0 mm of strap, side +z at -652 1975 664 | 0 mm of strap, side -z at -652 1895 478 |
| X | Bridge | 7 | chain 25 x 38, bend 75 | 75.0 | 643 | 0 mm of strap, side +z at -37 2013 1350 | 0 mm of strap, side -z at -74 2013 1165 |
| Z | X | 9 | loop in spiral wrap | 60.0 | 336 | 22 mm of strap, side -x at 51 1677 1174 | 7 mm of strap, side +y at 77 1806 1173 |

A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.

Some ends are softer than the rest of their cable, or go through a slip ring:

- WM Spindle motor: three single wires of 6 mm2 with soft silicone, 5.5 mm each, under one screen and one braid. A stiff motor cable of this size would need a bend of 78 mm. Outside and bend are assumptions.

## Order of work

1. Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.
2. The long mill cabinet after its [layout.csv](../../Electrical/LongMillCabinet/layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.
3. Cables after [cables.csv](cables.csv). Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the long mill cabinet.
4. Fuses last, one after the other: [fuses.csv](fuses.csv).

## Tests before the first start

1. Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).
2. Residual devices with a tester at 30 mA, and the loop impedance at the last supply.
3. Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.
4. Contactors by hand: take one of `K81` and `K82` out of action. The machine must still stop with the other one, and it must not start again.
5. Pull one wire of each channel of the lock. The machine stops. Take the mains away while the door is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.
6. Open the hatch, shut it and press only the blue button at the doors: nothing may start. Press the one at the hatch, then the one at the doors: now it starts. Open a door and shut it: the one at the doors is enough. Stand at each door, at the hatch and at the end of the machine and look whether you can see the other openings.

## Still open

- **A person can lean far into this machine.** Each door opens 1.7 m wide and 0.67 m high, 0.7 m above the floor, and a slim person could climb in. The locks shut behind whoever does. The person who signs has to say whether a bar across the opening, a lock with a release from inside or a stop button inside is needed.
- Each door and the hatch have one lock and nothing else that sees them. If its key breaks off inside, both channels stay closed over an open door. The person who signs has to accept this for one lock, or a second switch comes to each of them (EN ISO 14119).
- Measure the run-down of the spindle from 24,000 1/min with its drive unplugged. The locks wait 60 s, the calculated time is 20 s with an assumed friction.
- Nobody has calculated whether housing, doors and hatch stop a broken cutter (ISO 23125 or EN 12417). The spindle stays unplugged until somebody has signed that.
- A competent person judges fire and dust (finding F154): aluminium and steel are cut dry in one housing. The program asks the switches at bin and trays and lets a person confirm that the bed is clean, but it cannot see dust in a corner. An extinguisher of class D stands beside the machine.
- Trial P27: switch one motor of the bridge off while it moves. The program stops when both sides differ by 0.2 mm, and nothing may bend.
- The drawings do not have the bodies of the locks, the buttons and the switches at the trays yet. Their cables end at the door, the hatch and the tray itself.
- The CAN cable from the computer to the drives is longer than in the mill cell. At 1 Mbit/s it may be 25 m long: measure it, and set the resistor of 120 ohm at both ends only.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of valves and sensors are plain names, the numbers stand in the leaflets.
