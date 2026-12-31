# Electric design of the motors cell

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

160 devices, 716 wires, 20 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | phase | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|---|
| FB11 | NDR-120-24: electronics, sensors, lamps, fans and pumps, stays on. Also 2 temperature controllers over the fuse F4 | L2 | 0.63 | 0.49 | C10 | R1 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB12 | NDR-240-24: brakes, valves and small motors, goes off in a stop | L2 | 1.16 | 0.84 | C10 | R1 | 1.5 mm², 0.8 m | K11 and K12 in series |
| FB13 | UHP-500-48: step motors, goes off in a stop | L2 | 2.29 | 1.45 | C10 | R1 | 1.5 mm², 0.8 m | K11 and K12 in series |
| FB14 | UHP-1000-48: heaters, goes off in a stop | L2 | 4.58 | 3.66 | C16 | R1 | 2.5 mm², 0.8 m | K11 and K12 in series, then both heater contactors |
| FB15 | servo drive of Air pump motor | L2 | 2.4 | 1.63 | C16 | R1 | 2.5 mm², 5.2 m | K11 and K12 in series |
| FB50 | fibre laser. The program and a resistor hold it at 300 W of light | L3 | 12.2 | 4.57 | C16 | R5 | 2.5 mm², 6.2 m | K13 and K14 in series, then a lockable isolator |

In front of them stands FB10, C16. Everything is 230 V, 50 Hz, in the [cells cabinet](../../Electrical/Cells). Residual devices: 30 mA, type A.

`python evals/cellsupply.py --list` shows what hangs on each supply, and the check without `--list` whether each part gets the voltage that it takes.

**230 V that a stop leaves on.** The temperature controllers M5 and M6 take 100 to 240 V AC and not 24 V. They go on showing the temperature while a stop holds the heaters off. Their 230 V comes from FB11, over a glass fuse of 1 A in the cells cabinet (F4) and a cable of its own, apart from the wires of 24 V. Three places need the label "live with the stop pressed": F4 and both controllers. Each controller has a cover over its terminals. All of it goes dark with the main switch and with FB10.

## Cabinet

Cell cabinet: 63 W of heat, 32.9 °C inside at 30 °C in the room with 1 fan(s). Limit 45 °C.

Openings in the door of the bought cabinet, seen from outside, mm from its lower left corner:

| for |  | middle x / y | opening | holes |
|---|---|---|---|---|
| [M36C](../../Motors/made/M36C.pdf) | air in | 485 / 115 | 124 x 124 | four of 4.5, 66 to both sides, 66 up and down |
| [V120](../../Motors/made/V120.pdf) | air out | 180 / 285 | 125 x 125 | four of 4.5, 66 to both sides, 66 up and down |

Nobody sells it with these openings, so the workshop cuts them: take the door off, put tape on it, mark both openings and the eight holes, drill the corners, cut with a jigsaw and break the edges. Paint them. Look first that no stiffener and no lock stands behind them: no data sheet shows the inside of the door. Then the cabinet is no longer IP66. The grilles keep every straight wire out, but not water from a hose.

These found no room there and stand in the cells cabinet: Filter fan drive, G1, G2, G3, G4, Heater contactor 1, Heater contactor 2, KB, M1, M10, M2, M3, M7, M8, M9, Oven heater relay, Press heater relay, Q2, Wire brake drive.

## Safety circuit

- What stops the cell: stop button, the line (its doors, stop buttons, smoke), the cover or the scrap drawer of the laser box. The program stops the axes at once. 1.5 s later `K11` and `K12` cut motors, brakes, valves and heaters.
- Start: only with the blue button, after cover and drawer are shut and nobody presses a stop button. When the line stopped the cell, the reset at the door of the line is enough.
- Laser: `K13` and `K14` in series cut the 230 V of the source as soon as leaf, cover or scrap drawer opens, without a delay. The leaf lets the laser start again by itself, because no person fits behind it. Cover and drawer need the blue button. The yellow lamp hangs on the same two wires. The enable input of the source is used by the program only and is never trusted.
- Cover and scrap drawer stop the whole cell, heaters too. So empty the drawer between two jobs, and press the blue button when it is in again.
- Leaf, cover and drawer have two inputs each. In one row with the cover, a contact that hangs there would be forgotten as soon as somebody opens the drawer (ISO/TR 24119). `python evals/cellsafety.py` plays that.
- The housing is meant to make the source a class 1 product after IEC 60825-1. Whether it does is for the laser safety officer to say.
- Heaters: the limit of the temperature controllers opens one contactor, two thermostats with a reset by hand open the other.

### Cables into the laser box

All other cables come up in the nearest riser behind the shelf and run along the back channel. Into the box they go through the cable gland: **one cable in each hole**, black foam rubber round it, or light gets out beside it. The thin ones in the first half have to go through before their plugs are on.

| z of the hole, mm | hole, mm | where | cable | outside, mm | what |
|---|---|---|---|---|---|
| 1070.4 | 8.2 | seam | air hose of the cutting head | 8.0 | black, from the valve for the cutting air |
| 1082.3 | 7.0 | seam | WM Cut X motor | 6.8 | 4 x 0.75 mm2 |
| 1093.6 | 7.0 | seam | WM Cut Y motor | 6.8 | 4 x 0.75 mm2 |
| 1104.9 | 7.0 | seam | WB Laser cover switch | 5.7 | 4 x 0.5 mm2 |
| 1116.2 | 7.0 | seam | WB Scrap drawer switch | 5.7 | 4 x 0.5 mm2 |
| 1127.2 | 6.4 | seam | WM Stacker motor | 6.3 | 4 x 0.5 mm2 |
| 1137.9 | 6.4 | seam | W Stacker lift | 6.2 | 5 x 0.5 mm2 |
| 1148.6 | 6.4 | seam | WE Cut X motor | 6.0 | 6 x 0.14 mm2 |
| 1159.3 | 6.4 | seam | WE Cut Y motor | 6.0 | 6 x 0.14 mm2 |
| 1170.0 | 6.4 | seam | WE Feed motor | 6.0 | 6 x 0.14 mm2 |
| 1180.7 | 6.4 | seam | WE Stacker motor | 6.0 | 6 x 0.14 mm2 |
| 1190.9 | 5.4 | seam | W Camera | 5.0 | USB |
| 1067.5 | 6.4 | first | WM Feed motor | 6.3 | 4 x 0.5 mm2 |
| 1082.0 | 5.0 | first | W Laser head | 4.8 | 3 x 0.34 mm2 |
| 1106.0 | 5.0 | first | W Stacker turn home | 4.8 | 3 x 0.34 mm2 |
| 1130.0 | 5.0 | first | W Stacker magnet | 4.8 | 2 x 0.75 mm2 |
| 1154.0 | 5.0 | first | W Cut X home | 4.2 | 2 x 0.34 mm2 |
| 1178.0 | 5.0 | first | W Cut Y home | 4.2 | 2 x 0.34 mm2 |

No hole is free. The outsides are calculated from cores and cross-sections. [gland.csv](gland.csv) is the same table.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the cell works, and stops the cell itself.

| signal | without it | what it tells |
|---|---|---|
| Powder air switch | no stack is coated | 1 while the powder pot has more than 2 bar in front of its throttle |
| Glue air switch | no cap is joined | 1 while the syringe of the glue has more than 2 bar |
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed |
| Laser has mains | no beam is asked | 1 while both laser contactors are closed |
| Suction switch | no cut and no grinding | 1 while the filter fan draws air |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

15 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| Cut bridge | base | 5 | loop in spiral wrap | 51.1 | 282 | 5 mm of strap, side +z at 4470 161 1202 | 5 mm of strap, side -x at 4457 223 1087 |
| Cut head | Cut bridge | 2 | loop in spiral wrap | 40.0 | 218 | 0 mm of strap, side +z at 4393 306 1236 | 30 mm of strap, side -z at 4393 213 1214 |
| Grind head | base | 5 | loop in spiral wrap | 51.1 | 310 | 10 mm of strap, side +y at 5146 288 1228 | 6 mm of strap, side +x at 5155 170 1142 |
| Grind tool | Grind head | 2 | loop in spiral wrap | 46.2 | 232 | 50 mm of strap, side +y at 5214 346 1324 | 24 mm of strap, side -y at 5240 319 1241 |
| Join head | base | 6 | loop in spiral wrap | 51.1 | 313 | 8 mm of strap, side +y at 5677 289 1184 | 2 mm of strap, side -x at 5665 171 1092 |
| Join tool | Join head | 3 | loop in spiral wrap | 51.1 | 252 | 6 mm of strap, side +y at 5584 343 1246 | 123 mm of strap, side -y at 5616 319 1292 |
| Press head | base | 2 | loop in spiral wrap | 41.8 | 270 | 2 mm of strap, side +x at 4717 339 1190 | 2 mm of strap, side +x at 4717 258 1115 |
| Stacker | base | 2 | bow in spiral wrap | 46.8 | 218 | 3 mm of strap, side +z at 4485 357 1080 | 20 mm of strap, side +y at 4485 259 1072 |
| Stacker lift | Stacker | 1 | loop in spiral wrap | 14.0 | 147 | 6 mm of strap, side -x at 4500 455 1186 | 6 mm of strap, side -x at 4500 427 1140 |
| Wind head | base | 4 | loop in spiral wrap | 51.1 | 312 | 6 mm of strap, side +y at 5480 290 1184 | 10 mm of strap, side -x at 5467 177 1092 |
| Wind tool | Wind head | 1 | loop in spiral wrap | 14.0 | 115 | 4 mm of strap, side +y at 5410 344 1244 | 12 mm of strap, side -z at 5421 309 1232 |
| arm | runner lift | 4 | bow in spiral wrap | 18.0 | 109 | 59 mm of strap, side +z at 4732 779 1182 | 29 mm of strap, side +x at 4713 780 1146 |
| contacts | base | 2 | loop in spiral wrap | 20.0 | 157 | 30 mm of strap, side -x at 5795 326 1117 | 8 mm of strap, side -x at 5799 338 1084 |
| runner | base | 10 | chain 25 x 38, bend 75 | 75.0 | 760 | 18 mm of strap, side +y at 4761 763 963 | 17 mm of strap, side -z at 5198 582 922 |
| runner lift | runner | 7 | loop in spiral wrap | 51.1 | 295 | 20 mm of strap, side -y at 4654 821 1220 | 117 mm of strap, side +y at 4603 854 1149 |

A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.

Some ends are softer than the rest of their cable, or go through a slip ring:

- W Stacker magnet: two soft silicone wires of 0.25 mm2 in one jacket, the magnet takes 0.5 A.
- W Spring contacts: six soft silicone wires of 0.08 mm2: the four of the motor, and two of the leak test. They carry signals of a test.
- W Hand drive: seven soft silicone wires, two of 0.14 mm2 and five of 0.08 mm2, in one jacket. In the arm end they lie as a loose coil, cell_coils.csv.
- W Runner wrist home: three soft silicone wires of 0.08 mm2 in one jacket.
- WE Wrist motor: six soft silicone wires of 0.08 mm2 in one jacket, two and two twisted.
- WM Wrist motor: four soft silicone wires of 0.25 mm2 in one jacket. The motor takes 1.4 A.
- W Wire sensor: soft silicone, signals only.
- W Leak test: two soft silicone wires of 0.14 mm2 for 600 V, from the contact B- and from the stack. The test drives less than 1 mA, the rest of its way is the usual cable.

## Order of work

1. Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.
2. Cabinets after [layout.csv](layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.
3. Cables after [cables.csv](cables.csv).
4. Fuses last, one after the other: [fuses.csv](fuses.csv).

## Tests before the first start

1. Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).
2. Residual devices with a tester at 30 mA, and the loop impedance at the last supply.
3. Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.
4. Contactors by hand: take one of `K11` and `K12` out of action. The cell must still stop with the other one, and it must not start again.
5. Laser contactors with a lamp in place of the source: leaf up, cover off, drawer out, stop button. Pull one wire of each switch: the lamp stays off until it is back. Only then connect the source, and only with the laser safety officer.
6. Press heaters: hold each thermostat in hot air and see the second contactor drop.
7. Phases, breakers and the full load together with the line: see the [cells cabinet](../../Electrical/Cells).

## Still open

- The laser source: its maker has not confirmed the stop input (F109) and does not publish the plug. Ask for the pins, for the time until it is ready after its mains come back, for how long light can still come out after the mains are cut, and whether the source stands about 750 cuts of its mains for one line.
- A laser safety officer has to measure the light outside the closed box at 1080 nm at full power, at the slit of the strip, at leaf, scrap drawer and roof, at the cable gland and where fibre and smoke go out, and the time from the opening of a switch until the light is gone. Until then the isolator of the laser stays locked.
- The grinding wheel of this cell has no lock of its own. Measure its run-down without a drive: it has to stand before the doors of the line open.
- Heater cartridges for 48 V are not on the shelf anywhere, see [the motor cell](../README.md).
- The air tank stays under pressure in a stop, because it feeds two cells. Empty it at its drain before any work on the air.
- The switch of the scrap drawer stands on a foot behind the drawer, its magnet 6 mm in front of it on the back of the drawer. The maker allows 8 mm for a sure contact, but the drawer is steel behind the magnet: try it. The switch does not see whether the front of the drawer is on it. Two screws hold the front and need a hex key: never run the laser without it.
- The black hose of 8 mm for the cutting air, and the cables of camera and switches: take the outside of the bought ones before the cable gland is printed.
- The switches at leaf and roof stand still, each with its magnet 6 mm above it. Both magnets sit on aluminium, but steel sheet is near: lift leaf and roof slowly and see the switch open before light can come out.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of small drives, valves and sensors are plain names, the numbers stand in the leaflets.
