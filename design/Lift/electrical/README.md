# Electric design of the tray lift

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

19 devices, 125 wires, 4 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|
| FB61 | NDR-120-24: electronics, sensors, lamps, fans and pumps, stays on | 0.58 | 0.07 | C10 | R6 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB62 | NDR-120-24: brakes, valves and small motors, goes off in a stop | 0.58 | 0.03 | C10 | R6 | 1.5 mm², 0.8 m | K61 and K62 in series |
| FB63 | UHP-500-48: step motors, goes off in a stop | 2.29 | 0.08 | C10 | R6 | 1.5 mm², 0.8 m | K61 and K62 in series |

In front of them stands FB60, C16. Everything is 230 V, 50 Hz, in the [axis cabinet](../../Electrical/AxisCabinet). Residual devices: 30 mA, type A.

## Cabinet

It has none of its own. Drives, supplies, module and fuses stand in the [axis cabinet](../../Electrical/AxisCabinet), and their names there begin with "Lift".

## Safety circuit

- What stops it: a stop button, the door and the open shutter of the axis cell. Then the cell pulls or pushes a tray, and the lift has no power. It gets power again by itself when the shutter has shut, because no person reaches there. The program stops the axes at once. 0.5 s later `K61` and `K62` cut motors and brakes.
- Open: press the open button beside the door. The machine stops. 2 s after the contactors have dropped the lock can get current over `K63` and `K64`: press the button again, hold it and pull. Then the door has to be opened and shut once, or the blue button does nothing. The lock gets no current while the shutter of the axis cell is open.
- Start: only with the blue button, after the door is shut and nobody presses a stop button.
- A lost supply: the contactors open, the brake shuts and the door stays locked. The key release of the lock opens it by hand.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the machine works, and stops it itself.

| signal | without it | what it tells |
|---|---|---|
| Cell may run | stop | 1 while the safety controller lets the cell run. At 0 the program stops all axes at once, power goes when the time to stop is over, in |
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed, in |
| Axis lift tray sensor | the lift does not go up | 1 while the steel pad in the floor of a tray lies above it, in |
| Axis lift gap switch | the lift does not start and wants a new bronze nut | 1 while the catch nut stands far enough below the bronze nut, in |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

1 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| Axis lift | base | 2 | chain 10 x 10, bend 38 | 38.0 | 942 | 7 mm of strap, side +x at 1037 -710 868 | 4 mm of strap, side -y at 1022 -796 1626 |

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
4. Contactors by hand: take one of `K61` and `K62` out of action. The machine must still stop with the other one, and it must not start again.
5. Pull one wire of each channel of the lock. The machine stops. Take the mains away while the door is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.
6. Open the shutter of the axis cell by hand while the lift moves: it has to stop. Hold the open button of the door with the shutter open: the lock must not open.

## Still open

- Measure how long the slide still moves after the contactors have opened, up and down, with a full tray. The door stays locked for twice the assumed time.
- The door has one lock and nothing else that sees it. If the key of the lock breaks off inside, both channels stay closed over an open door. The person who signs has to accept this for one lock, or a second switch comes to the door (EN ISO 14119).
- The door swings, so its key has to be the radius actuator ACR-1. Ask the maker for a drawing before the key is set: its body and its holes in our drawings are an assumption. Use screws that only turn one way, then drill the two holes for the pins.
- Take the bronze nut out once and let the slide stand on the steel nut: the signal of the gap switch has to go, and the lift must not start. Do this with the platform empty and held from below.
- Take the motor off once with a full tray in the middle of the way: the slide has to stay where it is, held by the thread alone. This is calculated with friction from tables and nobody has tried it.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of valves and sensors are plain names, the numbers stand in the leaflets.
