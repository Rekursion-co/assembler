# Electric design of the motors cell

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

145 devices, 658 wires, 18 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | phase | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|---|
| FB11 | NDR-120-24: electronics, sensors, lamps, fans and pumps, stays on | L2 | 0.58 | 0.4 | C10 | R1 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB12 | NDR-240-24: brakes, valves and small motors, goes off in a stop | L2 | 1.16 | 0.83 | C10 | R1 | 1.5 mm², 0.8 m | K11 and K12 in series |
| FB13 | UHP-500-48: step motors, goes off in a stop | L2 | 2.29 | 1.46 | C10 | R1 | 1.5 mm², 0.8 m | K11 and K12 in series |
| FB14 | UHP-1000-48: heaters, goes off in a stop | L2 | 4.58 | 3.66 | C16 | R1 | 2.5 mm², 0.8 m | K11 and K12 in series, then both heater contactors |
| FB15 | servo drive of Air pump motor | L2 | 2.4 | 1.63 | C16 | R1 | 2.5 mm², 5.1 m | K11 and K12 in series |
| FB50 | fibre laser. The program and a resistor hold it at 300 W of light | L3 | 12.2 | 4.57 | C16 | R5 | 2.5 mm², 6.2 m | K13 and K14 in series, then a lockable isolator |

In front of them stands FB10, C16. Everything is 230 V, 50 Hz, in the [cells cabinet](../../Electrical/Cells). Residual devices: 30 mA, type A.

## Cabinet

Cell cabinet: 69 W of heat, 33.2 °C inside at 30 °C in the room with 1 fan(s). Limit 45 °C.

These found no room there and stand in the cells cabinet: Filter fan drive, G1, G2, G3, G4, Heater contactor 1, Heater contactor 2, KB, M1, M10, M2, M3, M7, M8, M9, Oven heater relay, Q2.

## Safety circuit

- What stops the cell: stop button, the line (its doors, stop buttons, smoke), the cover of the laser box. The program stops the axes at once. 1.5 s later `K11` and `K12` cut motors, brakes, valves and heaters.
- Start: only with the blue button, after the hatch is shut and nobody presses a stop button. When the line stopped the cell, the reset at the door of the line is enough.
- Laser: `K13` and `K14` in series cut the 230 V of the source as soon as the leaf or the cover opens, without a delay. The leaf lets the laser start again by itself, because no person fits behind it. The cover needs the blue button. The yellow lamp hangs on the same two wires. The enable input of the source is used by the program only and is never trusted.
- The housing is meant to make the source a class 1 product after IEC 60825-1. Whether it does is for the laser safety officer to say.
- Heaters: the limit of the temperature controllers opens one contactor, two thermostats with a reset by hand open the other.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the cell works, and stops the cell itself.

| signal | without it | what it tells |
|---|---|---|
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed |
| Laser has mains | no beam is asked | 1 while both laser contactors are closed |
| Suction switch | no cut and no grinding | 1 while the filter fan draws air |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.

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
5. Laser contactors with a lamp in place of the source: leaf up, cover off, stop button. Only then connect the source, and only with the laser safety officer.
6. Press heaters: hold each thermostat in hot air and see the second contactor drop.
7. Phases, breakers and the full load together with the line: see the [cells cabinet](../../Electrical/Cells).

## Still open

- The laser source: its maker has not confirmed the stop input (F109) and does not publish the plug. Ask for the pins, for the time until it is ready after its mains come back, for how long light can still come out after the mains are cut, and whether the source stands about 750 cuts of its mains for one line.
- A laser safety officer has to measure the light outside the closed box at 1080 nm at full power, at the slit of the leaf, at the holes for hoses and fibre and at the roof, and the time from the opening of a switch until the light is gone. Until then the isolator of the laser stays locked.
- The grinding wheel of this cell has no lock of its own. Measure its run-down without a drive: it has to stand before the doors of the line open.
- Heater cartridges for 48 V are not on the shelf anywhere, see [the motor cell](../README.md).
- The air tank stays under pressure in a stop, because it feeds two cells. It needs a safety valve and a valve that empties it by hand. No table of the cell has them.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of small drives, valves and sensors are plain names, the numbers stand in the leaflets.
