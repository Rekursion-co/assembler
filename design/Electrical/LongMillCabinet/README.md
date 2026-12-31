# Long mill cabinet

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

A steel cabinet of 1200 x 800 x 300 mm like the others. It feeds [long mill](../../LongMill/electrical) and holds contactors, safety controller and supplies. The drives stand in the flat cabinet of the machine itself.

Its place is an assumption: middle at x 8545, y 5128, z 1350 mm of the floor plan. Cable lengths follow from it. The door needs 1,000 mm of free floor before it.

## Why it does not hang on the axis cabinet

- **The plug of the axis cabinet is too small.** Everything at its limit takes 13.2 A, 9.9 A at usual work. The spindle alone takes half of it. So this cabinet has a plug of its own: 230 V, 15 A, on a breaker of its own.
- With a second plug in the axis cabinet its main switch would leave half of it alive. Whoever repairs the lift would have to find two switches.
- The machine stands about 6 m away. Who works on it has the main switch beside it, and it takes a padlock.
- A stop at the long mill does not stop lift and axis cell, and they do not stop the mill: no part goes from one to the other by itself. **The person who signs has to agree to this**, and the plates of the stop buttons have to say which machine they stop.

## Computer and network

It has no computer of its own. `PC5` in the axis cabinet runs the long mill over three cables of about 13 m: network port 3 for its drives, line 8 of the RS485 port for its modules, and the CAN cable of spindle and suction. Their adapter lies beside the computer, because a USB cable may only be 5 m long. The adapter is not isolated, so both cabinets need the earth wire between them.

## Safety controller

MOSAIC M1S, MI8, US$610. It uses 11 inputs. Free: 5 inputs, 0 double outputs, 0 status outputs. In a power cut all contactors open and all locks stay shut: they are locked by a spring.

[settings.md](settings.md) has every block and value. `python evals/cellsafety.py` plays every single fault through it, `python evals/cellwiring.py` checks the wires.

## Heat

| cabinet | loss, W | fans | °C inside at 30 °C outside | limit, °C |
|---|---|---|---|---|
| long mill cabinet | 58 | 1 | 32.1 | 40 |
| LongMill: Cabinet | 224 | 1 | 39.8 | 45 |

The long mill cabinet has 1 fan(s) of 55 m³/h.

Each fan needs an opening of 124 x 124 mm in the door. Seen from outside, from the lower left corner of the door, its middle stands at x 225 and y 135 mm. Round it go four holes of 4.5 mm on a square of 132 mm, for the screws M4 x 12 of our own fan M36C. The frame of a bought fan covers them.
**This cabinet is not in v1, so nobody has to build or cut anything here now.** Its way out for the air is not drawn yet. Before it runs, its door needs one above each fan, 125 x 125 mm, and rows in [cabinet_air.csv](../../Motors/inputs/cabinet_air.csv) like the cabinets of the first line.

## What it costs

| for | new list, US$ | takes the place of, US$ | more than before, US$ |
|---|---|---|---|
| LongMill | 2,441 | 2,033 | 408 |
| all | 1,615 | 0 | 1,615 |
| **sum** | **4,056** | 2,033 | **2,024** |

[buying.csv](buying.csv) has every line. 19 % of the sum is guessed. Freight and tax are not in it. [replaces.csv](replaces.csv) names the lines of the cells that fall away, with their sums.
