# Axis cabinet

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

A steel cabinet of 1200 x 800 x 300 mm like the others. It feeds [tray lift](../../Lift/electrical) and holds contactors, safety controller, drives and supplies.

Its place is an assumption: middle at x 560, y -230, z 1350 mm. Cable lengths follow from it. The door needs 1,000 mm of free floor before it.

## Why it does not hang on the cells cabinet

- The breaker of the building has hardly 1 A to spare when the line and its cells take all they can ([cells cabinet](../Cells/README.md)). So this cabinet has a **plug of its own**: 230 V, 10 A. Everything at its limit takes 3.5 A, 0.2 A at usual work.
- The safety controller of the four cells is full, and its checked program stays as it is.
- The socket must hang on a breaker of its own, not on the one of the line. Behind it stands the main switch, which takes a padlock.
- The line does not stop these machines, and they do not stop the line. They stand outside the guard or above it and have housings, locks and stop buttons of their own. **The person who signs has to agree to this**, and the plates of the stop buttons have to say which machine they stop.

## Computer and network

The small computer `PC4` in the cells cabinet runs these machines too. The drives hang at the end of its EtherCAT chain, behind the last drive of the four cells. The modules hang on line 6 of its RS485 port `A20`, free until now. If the electronics of the cells cabinet are switched off, these machines stand as well.

## Safety controller

MOSAIC M1S, US$404. It uses 8 inputs. Free: 0 inputs, 0 double outputs, 0 status outputs. In a power cut all contactors open and all locks stay shut: they are locked by a spring.

[settings.md](settings.md) has every block and value. `python evals/cellsafety.py` plays every single fault through it, `python evals/cellwiring.py` checks the wires.

## Heat

| cabinet | loss, W | fans | °C inside at 30 °C outside | limit, °C |
|---|---|---|---|---|
| axis cabinet | 49 | 1 | 31.7 | 45 |

The axis cabinet has 1 fan(s) of 55 m³/h.

## What it costs

| for | new list, US$ | takes the place of, US$ | more than before, US$ |
|---|---|---|---|
| Lift | 750 | 6 | 744 |
| all | 1,336 | 0 | 1,336 |
| **sum** | **2,086** | 6 | **2,080** |

[buying.csv](buying.csv) has every line. 14 % of the sum is guessed. Freight and tax are not in it. [replaces.csv](replaces.csv) names the lines of the cells that fall away, with their sums.
