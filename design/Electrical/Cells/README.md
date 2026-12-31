# Cells cabinet

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

A fourth steel cabinet, 1200 x 800 x 300 mm like the other three. It feeds the motor, mill, lathe and gauge cell, holds their contactors and their safety controller, and whatever found no room in the small cabinets of the cells.

Its place is an assumption: outside the right end of the guard, middle at x 6250, y 1500, z 1350 mm. Cable lengths follow from it. The [floor plan](../../Papers/Floor_plan.md) keeps 1,400 mm free before its door, and `python design/src/floor.py --check` tests that.

## Phases

| phase | line, A | cells at their limit, A | sum, A | sum with the cells at usual work, A |
|---|---|---|---|---|
| L1 | 17.0 | 14.4 | 31.4 | 27.7 |
| L2 | 13.9 | 17.4 | 31.3 | 26.9 |
| L3 | 15.3 | 16.2 | 31.5 | 21.4 |

Who hangs where: Motors on L2, laser on L3, Mill on L1, Lathe on L2, Gauge on L3, supply of the safety circuit on L1.

- "At their limit" means every supply gives all it can and the laser takes 2.8 kW, all at once. The fullest phase then has 31.5 A. That is under the breaker of 32 A in the building and under the filter of 36 A. **No rule is needed that keeps two things from running together.** The margin is only 0.5 A. The laser stands in it with its full 12.2 A, although a resistor holds it at about 4.6 A.
- The program holds the laser at 300 W of light, about 4.6 A. The wires, the breaker and the contactors stand the full 2.8 kW.
- The filter FN3280H-36-33 of planning/swaps.csv is enough. The breaker of the building has to be 32 A, C curve, three phases with N.
- The feed to this cabinet has a breaker of its own, FC, C25 3P+N, in the power cabinet between the filter and the contactors of the line. So a stop of the line does not cut it by force: the cells stop over their own contactors.
- Proposed: C25 for this feed, behind C32 as the main breaker of the line. An overload opens the nearer breaker first. A short circuit may open both, and the breaker of the building with them. The electrician decides.

## Safety controller

The controller of the line has 0 free inputs and 0 free outputs. The four cells need 33 inputs, 8 double outputs, 4 status outputs and a speed module. So they get their own: MOSAIC M1S, MI8O2, MI8O2, MI8O2, MV0, MI8, US$1,782. Four expansion modules MI8O2, an MI8 and an MV0 on the controller of the line would cost US$1,616 and would open its checked program again.

- The line tells it over two contacts that it may run: pole 4 of `K5` (terminals 41 and 44, free until now) and terminal 14 of `K2`. If the two disagree for longer than 8 s, the cells stop until the supply is switched off and on. These wires and the breaker of the feed are the only change in the power cabinet.
- A stop button of a cell stops the four cells and not the line. Its plate has to say so. A stop button of the line stops everything.
- An open door of the line stops the cells too. That is on the safe side: the hatches have locks of their own. The person who signs may allow the closed cells to go on.
- The controller has no battery. In a power cut all contactors open and all locks stay shut: they are locked by a spring. They open by hand with the key release of the lock.

## Ways through the guard

| way | what watches it | controller and inputs |
|---|---|---|
| door, front | `B1`, lock with two contacts and a coded tag | line, A1 inputs 19 and 20 |
| door, back | `B2`, lock with two contacts and a coded tag | line, A1 inputs 21 and 22 |
| door, left end | `B3`, lock with two contacts and a coded tag | line, A1 inputs 23 and 24 |
| mouth, back | no switch: it is always open. Behind it both hatches of the mill cell have a lock each | cells, see the mill cell |
| gate at the east end of the aisle | no switch: it keeps people from falling 863 mm and falls shut by a spring | none. It stands inside the guard: nobody gets there without opening a locked door of the line, and then everything is off |

Which number belongs to which side is a proposal, in the order front, back, left end. The tables of the line only number the doors. An open door of the line stops the line and all four cells.

[settings.md](settings.md) has every block and value. `python evals/cellsafety.py` plays every single fault through it, `python evals/cellwiring.py` checks the wires.

## Heat

| cabinet | loss, W | fans | °C inside at 30 °C outside | limit, °C |
|---|---|---|---|---|
| cells cabinet | 434 | 3 | 36.6 | 40 |
| Motors: Cell cabinet | 65 | 1 | 33.0 | 45 |
| Mill: Cabinet | 230 | 1 | 41.4 | 45 |
| Lathe: Cabinet | 65 | 1 | 33.1 | 45 |
| Gauge: Control box | 4 | 0 | 35.3 | 45 |

The cells cabinet has 3 fans of 55 m³/h.

Each fan needs an opening of 124 x 124 mm in the door. Seen from outside, from the lower left corner of the door, its middle stands at x 225, 400 and 575 and y 135 mm. Round it go four holes of 4.5 mm on a square of 132 mm, for the screws M4 x 12 of our own fan M36C. The frame of a bought fan covers them.
The air leaves above the fans, at the same x and at y 1065 mm: openings of 125 x 125 mm with the same four holes, for our own exhaust filter V120.

## What it costs

| for | new list, US$ | takes the place of, US$ | more than before, US$ |
|---|---|---|---|
| Motors | 3,429 | 1,528 | 1,901 |
| Mill | 2,260 | 1,554 | 706 |
| Lathe | 2,127 | 1,438 | 689 |
| Gauge | 1,472 | 631 | 841 |
| all four | 4,527 | 0 | 4,527 |
| **sum** | **13,814** | 5,151 | **8,663** |

[buying.csv](buying.csv) has every line. 19 % of the sum is guessed. Freight and tax are not in it. [replaces.csv](replaces.csv) names the lines of the cells that fall away, with their sums.
