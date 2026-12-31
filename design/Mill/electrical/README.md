# Electric design of the mill cell

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

87 devices, 385 wires, 11 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | phase | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|---|
| FB21 | NDR-240-24: electronics, sensors, lamps, fans and pumps, stays on | L1 | 1.16 | 0.64 | C10 | R2 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB22 | NDR-120-24: brakes, valves and small motors, goes off in a stop | L1 | 0.58 | 0.16 | C10 | R2 | 1.5 mm², 0.8 m | K21 and K22 in series |
| FB23 | UHP-500-48: step motors, goes off in a stop | L1 | 2.29 | 0.84 | C10 | R2 | 1.5 mm², 5.2 m | K21 and K22 in series |
| FB24 | UHP-1500-48: Spindle motor, goes off in a stop | L1 | 6.86 | 6.37 | C16 | R2 | 2.5 mm², 5.2 m | K21 and K22 in series |
| FB25 | UHP-500-48: Suction motor, goes off in a stop | L1 | 2.29 | 2.09 | C10 | R2 | 1.5 mm², 5.2 m | K21 and K22 in series |

In front of them stands FB20, C16. Everything is 230 V, 50 Hz, in the [cells cabinet](../../Electrical/Cells). Residual devices: 30 mA, type A.

`python evals/cellsupply.py --list` shows what hangs on each supply, and the check without `--list` whether each part gets the voltage that it takes.

## Cabinet

Cabinet: 230 W of heat, 41.4 °C inside at 30 °C in the room with 1 fan(s). Limit 45 °C.

Openings in the narrow end of the cabinet, behind the door in the back wall of the cell, seen from outside, mm from its lower left corner with the lid closed:

| for |  | middle x / y | opening | holes |
|---|---|---|---|---|
| [M36D](../../Motors/made/M36D.pdf) | air in | 56 / 120 | 88 x 110 | four of 4.5, 44 to both sides, 78 up and down |
| [M36D](../../Motors/made/M36D.pdf) | air out | 56 / 560 | 88 x 140 | four of 4.5, 44 to both sides, 78 up and down |

The door in the back wall has 6 level slots of 88 x 19.3 at each of the same places and eight holes of 6 mm for rivet nuts M4: [drawings of the cell](../build/drawings.pdf). The bars of 6 mm between the slots are steel and stay: a kick may break the printed grille, but no arm gets past them to the axes. A straight wire finds no way through the grilles.

These found no room there and stand in the cells cabinet: G1, G2.

## Safety circuit

- What stops the cell: stop button, the line (its doors, stop buttons, smoke), a hatch. The program stops the axes at once. 3 s later `K21` and `K22` cut motors, brakes, valves.
- Open: press the open button beside the hatch. The cell stops. 50 s after the contactors have dropped the lock can get current: press the button again, hold it and pull. Then the hatch has to be opened and shut once, or the blue button does nothing.
- Start: only with the blue button, after the hatch is shut and nobody presses a stop button. When the line stopped the cell, the reset at the door of the line is enough.

### Cables into the housing

All cables and hoses from outside come in through one opening of 60 mm width, in the left wall of the housing, into the foot of the cabinet. From there they go up through its floor, with a loop of 700 mm so that it can roll out, and through the other side of the foot to the machine. Take the upper bar off, lay the cables in layers between the strips of foam, and screw the bar on again: the foam closes round them. No hand gets as far as this opening, and chips and coolant stay inside.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the cell works, and stops the cell itself.

| signal | without it | what it tells |
|---|---|---|
| Blow air switch | no tool change and no cut | 1 while cone air or seal air is there |
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed |
| Air pressure | no start and no tool change | 1 above 6 bar on the side of the mill |
| Suction switch | no cut | 1 while air flows through the filter |
| Bin code 1 | no start | 1 when the bin for aluminium stands in |
| Bin code 2 | no start | 1 when the bin for steel stands in |
| Tool held | the spindle must not turn | 1 while the drawbar stands high and holds a tool |
| Probe | the search for a blank ends 1.5 mm behind its place | 1 while the probe is touched |
| Spindle water | the spindle stops | 1 while water flows |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

6 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| X | base | 1 | loop in spiral wrap | 60.0 | 540 | 3 mm of strap, side -y at 5531 2516 721 | 11 mm of strap, side -z at 5479 2691 685 |
| Z | X | 1 | loop in spiral wrap | 60.0 | 336 | 22 mm of strap, side -x at 5657 2360 523 | 3 mm of strap, side +y at 5684 2489 522 |
| Lift | base | 1 | chain 10 x 10, bend 38 | 38.0 | 313 | 10 mm of strap, side +x at 5337 2858 267 | 8 mm of strap, side +y at 5323 2946 401 |
| Table | base | 10 | chain 18 x 50, bend 55 | 55.0 | 387 | 4 mm of strap, side -x at 5874 2402 294 | 22 mm of strap, side -z at 5907 2403 161 |
| X | base | 12 | chain 35 x 50, bend 100 | 100.0 | 665 | 27 mm of strap, side -y at 5622 2600 822 | 29 mm of strap, side +z at 5571 2834 874 |
| Z | X | 9 | loop in spiral wrap | 77.7 | 392 | 39 mm of strap, side +x at 5564 2320 680 | 15 mm of strap, side -x at 5519 2472 676 |

A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.


## Order of work

1. Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.
2. Cabinets after [layout.csv](layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.
3. Cables after [cables.csv](cables.csv). Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the cells cabinet.
4. Fuses last, one after the other: [fuses.csv](fuses.csv).

## Tests before the first start

1. Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).
2. Residual devices with a tester at 30 mA, and the loop impedance at the last supply.
3. Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.
4. Contactors by hand: take one of `K21` and `K22` out of action. The cell must still stop with the other one, and it must not start again.
5. Pull one wire of each lock channel. The cell stops. Take the mains away while the hatch is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.
6. Phases, breakers and the full load together with the line: see the [cells cabinet](../../Electrical/Cells).

## Still open

- Measure the run-down of the spindle from 24,000 rpm without its drive. The hatches stay locked for twice the calculated time.
- The spindle gives its energy back in a brake resistor. Its size is an assumption.
- Each hatch has one lock and nothing else that sees it. If the key of the lock breaks off inside, both channels stay closed over an open hatch. The person who signs has to accept this for one lock, or a second switch comes to each hatch (EN ISO 14119).
- The hatches swing, so their keys have to be the radius actuator ACR-1. The straight ACS-1 is made for 800 mm and more, and the pallet hatch turns at 200 mm. Ask the maker for a drawing of the ACR-1 before the keys are set: its body and its holes in our drawings are an assumption. Use screws that only turn one way, then drill the two holes for the pins.
- A stop empties the air of the mill behind its valve. The hose from the motor cell stays full: shut and lock the ball valve of the inlet set before any work on the air.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of small drives, valves and sensors are plain names, the numbers stand in the leaflets.
