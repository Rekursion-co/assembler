# Electric design of the lathe cell

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

73 devices, 369 wires, 14 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | phase | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|---|
| FB31 | NDR-240-24: electronics, sensors, lamps, fans and pumps, stays on | L2 | 1.16 | 0.76 | C10 | R3 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB32 | NDR-120-24: brakes, valves and small motors, goes off in a stop | L2 | 0.58 | 0.55 | C10 | R3 | 1.5 mm², 0.8 m | K31 and K32 in series |
| FB33 | UHP-1000-48: all motors, goes off in a stop | L2 | 4.58 | 3.56 | C16 | R3 | 2.5 mm², 0.8 m | K31 and K32 in series |

In front of them stands FB30, C16. Everything is 230 V, 50 Hz, in the [cells cabinet](../../Electrical/Cells). Residual devices: 30 mA, type A.

`python evals/cellsupply.py --list` shows what hangs on each supply, and the check without `--list` whether each part gets the voltage that it takes.

## Cabinet

Cabinet: 66 W of heat, 33.1 °C inside at 30 °C in the room with 1 fan(s). Limit 45 °C.

Openings in the lid, seen from outside, mm from its lower left corner:

| for |  | middle x / y | opening | holes |
|---|---|---|---|---|
| [M36C](../../Motors/made/M36C.pdf) | air in | 575 / 127 | 124 x 124 | four of 4.5, 66 to both sides, 66 up and down |
| [V120](../../Motors/made/V120.pdf) | air out | 115 / 300 | 125 x 125 | four of 4.5, 66 to both sides, 66 up and down |

They stand on the sheet of the lid in the [drawings of the cell](../build/drawings.pdf). The lid lies outside of the housing, where no chip and no coolant flies. The grilles keep every straight wire out, but not water from a hose.

These found no room there and stand in the cells cabinet: Coolant pump 2 drive, G1, G2, G3, M2, M3, M4, M5, Radiator fan drive, Tool coolant pump drive.

## Safety circuit

- What stops the cell: stop button, the line (its doors, stop buttons, smoke), a hatch, a wheel that turns too fast. The program stops the axes at once. 3 s later `K31` and `K32` cut motors, brakes, valves.
- Open: press the open button beside the hatch. The cell stops. 60 s after the contactors have dropped the lock can get current: press the button again, hold it and pull. Then the hatch has to be opened and shut once, or the blue button does nothing.
- Start: only with the blue button, after the hatch is shut and nobody presses a stop button. When the line stopped the cell, the reset at the door of the line is enough.

### Cables into the housing

All cables and hoses from outside come in through one opening of 60 mm width, from below into the cabinet, and from its right side through the left wall of the housing. Take the upper bar off, lay the cables in layers between the strips of foam, and screw the bar on again: the foam closes round them. No hand gets as far as this opening, and chips and coolant stay inside.
- Wheel: limit 4400 1/min, and 17600 1/min only while both contacts of the switch at the cover of the small wheel are closed. Too fast: power goes at once. The hatches open only when both sensors see standstill.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the cell works, and stops the cell itself.

| signal | without it | what it tells |
|---|---|---|
| Seal air switch | the wheel does not start | 1 while the seal air is there in front of its throttle |
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed |
| Tray code 1 | no start | 1 when the tray for grinding steel stands in |
| Tray code 2 | no start | 1 when the tray for turning aluminium stands in |
| Coolant flow | no grinding | 1 while coolant flows |
| Coolant flow 2 | no grinding | 1 while coolant flows |
| Tool coolant flow | no cut | 1 while coolant flows |
| Turret pin sensor | no cut | 1 when the pin stands in its hole |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

4 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| B | X | 5 | bow in spiral wrap | 42.9 | 177 | 124 mm of strap, side -x at 5019 208 1660 | 89 mm of strap, side +y at 4956 206 1650 |
| Rest | Z | 1 | loop in spiral wrap | 36.1 | 236 | 43 mm of strap, side +z at 4968 678 1576 | 5 mm of strap, side +z at 5034 741 1564 |
| X | Z | 16 | loop in spiral wrap | 51.1 | 330 | 55 mm of strap, side -x at 5080 303 1678 | 23 mm of strap, side -x at 5096 316 1576 |
| Z | base | 23 | chain 35 x 75, bend 75 | 75.0 | 641 | 34 mm of strap, side -z at 5069 769 1597 | 7 mm of strap, side +z at 5214 769 1819 |

A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.

Some ends are softer than the rest of their cable, or go through a slip ring:

- WM Spindle motor: plug on the cross slide, from there three single wires of 4 mm2 with soft silicone, 4.5 mm each, under one braid. They carry 31 A over 0.6 m with 7 W of heat.
- W Touch probe: two of the six wires of the slip ring in the turret shaft lead on to the probe.

## Order of work

1. Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.
2. Cabinets after [layout.csv](layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.
3. Cables after [cables.csv](cables.csv). Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the cells cabinet.
4. Fuses last, one after the other: [fuses.csv](fuses.csv).

## Tests before the first start

1. Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).
2. Residual devices with a tester at 30 mA, and the loop impedance at the last supply.
3. Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.
4. Contactors by hand: take one of `K31` and `K32` out of action. The cell must still stop with the other one, and it must not start again.
5. Pull one wire of each lock channel. The cell stops. Take the mains away while the hatch is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.
6. Take one wheel sensor off while the wheel turns slowly: the cell stops.
7. Phases, breakers and the full load together with the line: see the [cells cabinet](../../Electrical/Cells).

## Still open

- Measure the run-down of the wheel and of the work spindle without a drive. Only the wheel has sensors for standstill, the work spindle has the time alone.
- Ask ReeR whether the sensor PR08-2DP suits their speed module: they ask for two of the same kind with a mean time to failure above 70 years.
- Turn the wheel by hand through one turn and look at both speed sensors: at least one of them has to see metal in every position. Set each 1.2 mm from the teeth.
- Drive the wheel to 5 % above each limit on purpose, with the hatches locked, and see the power go.
- The same as at the mill: one lock at each hatch, no second switch, and the radius actuator as its key.
- The switch at the spindle sees only the magnet, not the wheel behind it. The magnet belongs into the cover of the small wheel for good, and this cover must not fit over the large wheel. Only the back of this cover is drawn.
- Bend the nozzle by hand until the coolant meets the wheel just above the work. Then keep it as drawn, left of the wheel and with its long part level: when the spindle stands up, it passes the nozzle by only a few millimetres.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of small drives, valves and sensors are plain names, the numbers stand in the leaflets.
