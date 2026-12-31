# Axis cabinet

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

A steel cabinet of 1200 x 800 x 300 mm like the others. It feeds [tray lift](../../Lift/electrical) and [axis cell](../../Axis/electrical) and holds computer, contactors, safety controller, drives and supplies.

Its place is an assumption: middle at x 2030, y -235, z 1350 mm. Cable lengths follow from it. The door needs 1,000 mm of free floor before it.

## Why it does not hang on the cells cabinet

- The breaker of the building has hardly 1 A to spare when the line and its cells take all they can ([cells cabinet](../Cells/README.md)). So this cabinet has a **plug of its own**: 230 V, 10 A. Everything at its limit takes 6.9 A, 1.3 A at usual work.
- The safety controller of the four cells is full, and its checked program stays as it is.
- The socket must hang on a breaker of its own, not on the one of the line. It comes down from the ceiling over the cabinet, so no cable crosses the floor before the lift or a door of the guard. Behind it stands the main switch, which takes a padlock.
- The line does not stop these machines, and they do not stop the line. They stand outside the guard or above it and have housings, locks and stop buttons of their own. **The person who signs has to agree to this**, and the plates of the stop buttons have to say which machine they stop.

## Computer and network

The small computer `PC5` runs the machines of the second line. It is the same as `PC4` in the cells cabinet, whose four ports are taken. Each machine has a network port of its own, so one pulled plug stops only one of them: port 1 tray lift, port 2 axis cell. Port 3 goes to the drives of the [long mill](../LongMillCabinet/README.md). Port 4 goes to the network switch of the line in the power cabinet: over it the pages of the machines reach the network of the house. The modules hang on the lines 6 and 7 of the RS485 port `A20`.

## Safety controller

MOSAIC M1S, MI8O2, US$641. It uses 12 inputs. Free: 4 inputs, 0 double outputs, 1 status outputs. In a power cut all contactors open and all locks stay shut: they are locked by a spring.

[settings.md](settings.md) has every block and value. `python evals/cellsafety.py` plays every single fault through it, `python evals/cellwiring.py` checks the wires.

## Heat

| cabinet | loss, W | fans | °C inside at 30 °C outside | limit, °C |
|---|---|---|---|---|
| axis cabinet | 134 | 1 | 34.7 | 40 |

The axis cabinet has 1 fan(s) of 55 m³/h.

Each fan needs an opening of 124 x 124 mm in the door. Seen from outside, from the lower left corner of the door, its middle stands at x 225 and y 135 mm. Round it go four holes of 4.5 mm on a square of 132 mm, for the screws M4 x 12 of our own fan M36C. The frame of a bought fan covers them.
**This cabinet is not in v1, so nobody has to build or cut anything here now.** Its way out for the air is not drawn yet. Before it runs, its door needs one above each fan, 125 x 125 mm, and rows in [cabinet_air.csv](../../Motors/inputs/cabinet_air.csv) like the cabinets of the first line.

## What it costs

| for | new list, US$ | takes the place of, US$ | more than before, US$ |
|---|---|---|---|
| Lift | 746 | 6 | 741 |
| Axis | 1,114 | 796 | 317 |
| all | 2,210 | 0 | 2,210 |
| **sum** | **4,070** | 802 | **3,268** |

[buying.csv](buying.csv) has every line. 17 % of the sum is guessed. Freight and tax are not in it. [replaces.csv](replaces.csv) names the lines of the cells that fall away, with their sums.
