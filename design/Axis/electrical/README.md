# Electric design of the axis cell

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

68 devices, 332 wires, 9 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|
| FB71 | NDR-120-24: electronics, sensors, lamps, fans and pumps, stays on | 0.58 | 0.2 | C10 | R7 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB72 | NDR-120-24: brakes, valves and small motors, goes off in a stop | 0.58 | 0.12 | C10 | R7 | 1.5 mm², 0.8 m | K71 and K72 in series |
| FB73 | UHP-500-48: step motors, goes off in a stop | 2.29 | 0.71 | C10 | R7 | 1.5 mm², 0.8 m | K71 and K72 in series |

In front of them stands FB70, C16. Everything is 230 V, 50 Hz, in the [axis cabinet](../../Electrical/AxisCabinet). Residual devices: 30 mA, type A.

## Cabinet

It has none of its own. Drives, supplies, module and fuses stand in the [axis cabinet](../../Electrical/AxisCabinet), and their names there begin with "Axis".

## Safety circuit

- What stops it: a stop button, the hatch and an open shutter while the door of the lift is not shut and locked: then an arm could reach from the lift into the cell. With one of the two shut the cell goes on, so a person can fill the lift while it works. The stop button at the door of the lift stops the cell too. The program stops the axes at once. 2 s later `K71` and `K72` cut motors and brakes.
- Open: press the open button beside the hatch. The machine stops. 2 s after the contactors have dropped the lock can get current over `K73` and `K74`: press the button again, hold it and pull. Then the hatch has to be opened and shut once, or the blue button does nothing.
- Start: only with the blue button, after the hatch is shut and nobody presses a stop button.
- A lost supply: the contactors open, the axes stand on their threads and the hatch stays locked. The key release of the lock opens it by hand.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the machine works, and stops it itself.

| signal | without it | what it tells |
|---|---|---|
| Cell may run | stop | 1 while the safety controller lets the cell run. At 0 the program stops all axes at once, power goes when the time to stop is over, in |
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed, in |
| Tray sensor 1 | no work there and no current for its motor | 1 while a tray lies against the stop of the first place, in |
| Tray sensor 2 | no work there and no current for its motor | 1 while a tray lies against the stop of the second place, in |
| Shutter shut switch | the table and the hook stay where they are | 1 while the shutter is shut, in |
| Shutter open switch | the hook does not go through | 1 while the shutter is wide open, in |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

8 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| Upright | Y | 1 | loop in spiral wrap | 45.4 | 232 | 9 mm of strap, side -x at 1072 441 2650 | 16 mm of strap, side -y at 1084 521 2623 |
| Gripper | Y | 3 | loop in spiral wrap | 47.4 | 246 | 122 mm of strap, side -y at 1137 403 2653 | 32 mm of strap, side -x at 1116 513 2668 |
| Probe | Y | 1 | loop in spiral wrap | 45.4 | 237 | 44 mm of strap, side -x at 1060 384 2691 | 7 mm of strap, side +y at 1084 489 2654 |
| Pull | base | 1 | chain 15 x 20, bend 50 | 50.0 | 864 | 84 mm of strap, side -z at 1228 702 2530 | 20 mm of strap, side +x at 1346 24 2549 |
| Side | Y | 3 | loop in spiral wrap | 47.4 | 279 | 84 mm of strap, side +y at 1064 480 2690 | 14 mm of strap, side -x at 1086 371 2622 |
| Upright | Y | 2 | loop in spiral wrap | 47.4 | 254 | 96 mm of strap, side -y at 1026 493 2778 | 132 mm of strap, side -y at 1070 526 2764 |
| X | base | 8 | loop in spiral wrap | 54.7 | 545 | 4 mm of strap, side +z at 1651 510 2407 | 54 mm of strap, side -z at 1365 620 2354 |
| Y | base | 21 | chain 25 x 57, bend 55 | 55.0 | 540 | 100 mm of strap, side -x at 1115 394 2628 | 29 mm of strap, side +z at 1195 391 2782 |

A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.


## Order of work

1. Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.
2. The axis cabinet after its [layout.csv](../../Electrical/AxisCabinet/layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.
3. Cables after [cables.csv](cables.csv). Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the axis cabinet.
4. Fuses last, one after the other: [fuses.csv](fuses.csv).

## Tests before the first start

1. Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).
2. Residual devices with a tester at 30 mA, and the loop impedance at the last supply.
3. Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.
4. Contactors by hand: take one of `K71` and `K72` out of action. The machine must still stop with the other one, and it must not start again.
5. Pull one wire of each channel of the lock. The machine stops. Take the mains away while the hatch is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.
6. Open the door of the lift with its button and push the shutter open by hand: the cell has to stop, and the blue button must do nothing until one of the two is shut. With the shutter shut the open door of the lift must not stop it. Then plug an axis into a tray and press a stop button while its motor turns: it has to lose its power with all the others.

## Still open

- Wire the 22 pins of each contact block, and the pads of every tray, in the same order: two side by side for each of the four motor wires, because a pin carries 3 A and the largest motor takes 4 A, six for the encoder, three for the home switch, two for the brake, one for earth, and two spare.
- The pins of a place without a tray are bare. The program takes the current of its motor away before a tray moves, but 24 V for the home switch and 5 V for the encoder stay there. Chips and loose screws on them blow a fuse of the drive. Put a flap over them or keep the table clean.
- Measure how far the hook with a full tray and the table still go after the contactors have opened. The hatch stays locked for twice the assumed time.
- The hatch has one lock and nothing else that sees it. If its key breaks off inside, both channels stay closed over an open hatch. The person who signs has to accept this for one lock, or a second switch comes to the hatch (EN ISO 14119).
- Take the motor off each of the three slides once: it has to stay where it is, held by its thread of 8 x 2 alone.
- One axis of a line has a servo with a drive of its own for 230 V. This cell cannot run it in, people do it.
- The torque rings are our own. Load each one with a weight on a lever and write its two numbers down before it turns a screw that counts (trial P29).
- The registers of the module for the torque rings are not known: its leaflet has to come with the part.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of valves and sensors are plain names, the numbers stand in the leaflets.
