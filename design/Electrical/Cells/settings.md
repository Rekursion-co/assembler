# Settings of the safety controller of the cells

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

For the program MOSAIC Safety Designer (free from the maker). Type it in once, compare it line by line with a second person, let the program test it, print its report and write its checksum here: `________`.

**Not loaded, not tested, not released.**

- Units: A10 MOSAIC M1S, A11 MI8O2, A12 MI8O2, A13 MI8O2, A14 MV0, A15 MI8. The three MI8O2 have the node numbers 0, 1 and 2, the MI8 is node 0 of its own kind.
- E-STOP and E-GATE: two closed contacts, simultaneity 500 ms, no manual reset in the block, no test at start-up. Test outputs: first pair of a module 13 and 14, second pair 15 and 16, and so on. On the MI8 they are 9 to 12.
- OSSD DOUBLE: reset automatic, external K time monitoring on. Terminals 7 and 11 are their feedback.
- Terminals 8 and 12 are status outputs. They are not safe and only tell the program that a cell may run.
- Free: 7 inputs, 3 pairs among them, 0 double outputs, 3 status outputs.

## For all cells

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| ES | E-STOP | A10:17 A10:18 | 3 ms filter | no stop button of a cell pressed |
| DIFF | XOR | A10:19 A10:20 |  | the two signals of the line differ |
| LATE | DELAY rising edge | DIFF | 8.0 s | they differ for longer than the horn of the line sounds |
| LBAD | SR FLIP FLOP | LATE |  | one of them hangs. Only switching the supply off clears this |
| LGOOD | NOT | LBAD |  |  |
| LINE | AND | A10:19 A10:20 LGOOD |  | doors of the line shut, no stop there, no smoke, horn is over |

## Motors

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| M_SCRAPDRAWER | E-GATE | A15:5 A15:6 | 3 ms filter | the scrap drawer comes out through the front wall and leaves an open hole into the laser box |
| M_DOORLEAF | E-GATE | A10:21 A10:22 | 3 ms filter | the laser box is open to the line when the leaf is up |
| M_LASERCOVER | E-GATE | A10:23 A10:24 | 3 ms filter | the roof of the box comes off for cleaning |
| M_OK | AND | ES M_SCRAPDRAWER M_LASERCOVER |  | nothing speaks against a start |
| M_RST | USER RESTART MONITORED | M_OK A13:17 |  | the blue button was pressed and let go after that |
| M_RUN | AND | M_RST LINE |  | the cell may run |
| M_POWER | DELAY falling edge | M_RUN | 1.5 s | the drives brake under control before power goes |
| M_KF | OSSD DOUBLE | A10:5 A10:6 M_POWER A10:7 | 0.3 s external K delay | outputs of K11 and K12, their mirror contacts on terminal 7. The value is its ERROR OUT |
| M_BEAM | AND | M_RUN M_SCRAPDRAWER M_DOORLEAF M_LASERCOVER |  | the laser may have mains: box shut |
| M_LF | OSSD DOUBLE | A10:9 A10:10 M_BEAM A10:11 | 0.3 s external K delay | outputs of the laser contactors K13 and K14, without any delay |
| M_ST | STATUS | A10:12 M_RUN |  | relay K15. It drops at once, so the program stops the axes while power is still on |

## Mill

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| F_PALLETHATCH | E-GATE | A11:17 A11:18 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| F_CHIPHATCH | E-GATE | A11:19 A11:20 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| F_OK | AND | ES F_PALLETHATCH F_CHIPHATCH A13:19 |  | nothing speaks against a start |
| F_RST | USER RESTART MONITORED | F_OK A13:18 |  | the blue button was pressed and let go after that |
| F_RUN | AND | F_RST LINE |  | the cell may run |
| F_POWER | DELAY falling edge | F_RUN | 3.0 s | the drives brake under control before power goes |
| F_KF | OSSD DOUBLE | A11:5 A11:6 F_POWER A11:7 | 0.3 s external K delay | outputs of K21 and K22, their mirror contacts on terminal 7. The value is its ERROR OUT |
| F_OFF | NOT | F_POWER |  |  |
| F_STILL | DELAY rising edge | F_OFF | 50.0 s | longer than anything runs down without a brake |
| F_ASK | NOT | A13:19 |  | the open button is held |
| F_GOOD | NOT | F_KF |  | both contactors have really opened |
| F_FREE | AND | F_STILL F_ASK F_GOOD |  | the locks may get current |
| F_UF | OSSD DOUBLE | A11:9 A11:10 F_FREE A11:11 | 0.3 s external K delay | outputs of K23 and K24 |
| F_ST | STATUS | A11:8 F_RUN |  | relay K25. It drops at once, so the program stops the axes while power is still on |

## Lathe

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| L_HATCH | E-GATE | A11:21 A11:22 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| L_HATCH2 | E-GATE | A11:23 A11:24 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| L_HATCH3 | E-GATE | A12:17 A12:18 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| L_SMALLWHEEL | E-GATE | A12:19 A12:20 | 3 ms filter | the small wheel may turn at 16000 rpm, the large one bursts there |
| L_SPEED | SPEED CONTROL | A14:7 A14:11 L_SMALLWHEEL | 4400/17600 1/min | wheel under its limit. The higher limit only with the cover of the small wheel on |
| L_ZERO | STAND STILL | A14:7 A14:11 | 1.0 Hz | the wheel stands |
| L_OK | AND | ES L_SPEED L_HATCH L_HATCH2 L_HATCH3 A13:21 |  | nothing speaks against a start |
| L_RST | USER RESTART MONITORED | L_OK A13:20 |  | the blue button was pressed and let go after that |
| L_RUN | AND | L_RST LINE |  | the cell may run |
| L_COAST | DELAY falling edge | L_RUN | 3.0 s | the drives brake under control before power goes |
| L_POWER | AND | L_COAST L_SPEED |  | a wheel that is too fast loses power at once, without that delay |
| L_KF | OSSD DOUBLE | A12:5 A12:6 L_POWER A12:7 | 0.3 s external K delay | outputs of K31 and K32, their mirror contacts on terminal 7. The value is its ERROR OUT |
| L_OFF | NOT | L_POWER |  |  |
| L_STILL | DELAY rising edge | L_OFF | 60.0 s | longer than anything runs down without a brake |
| L_ASK | NOT | A13:21 |  | the open button is held |
| L_GOOD | NOT | L_KF |  | both contactors have really opened |
| L_FREE | AND | L_STILL L_ASK L_GOOD L_ZERO |  | the locks may get current |
| L_UF | OSSD DOUBLE | A12:9 A12:10 L_FREE A12:11 | 0.3 s external K delay | outputs of K33 and K34 |
| L_ST | STATUS | A11:12 L_RUN |  | relay K35. It drops at once, so the program stops the axes while power is still on |

## Gauge

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| G_LOCK | E-GATE | A12:21 A12:22 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| G_HATCHES | E-GATE | A12:23 A12:24 | 3 ms filter | every hatch shut |
| G_OK | AND | ES G_LOCK G_HATCHES A13:23 |  | nothing speaks against a start |
| G_RST | USER RESTART MONITORED | G_OK A13:22 |  | the blue button was pressed and let go after that |
| G_RUN | AND | G_RST LINE |  | the cell may run |
| G_POWER | DELAY falling edge | G_RUN | 1.5 s | the drives brake under control before power goes |
| G_KF | OSSD DOUBLE | A13:5 A13:6 G_POWER A13:7 | 0.3 s external K delay | outputs of K41 and K42, their mirror contacts on terminal 7. The value is its ERROR OUT |
| G_OFF | NOT | G_POWER |  |  |
| G_STILL | DELAY rising edge | G_OFF | 10.0 s | longer than anything runs down without a brake |
| G_ASK | NOT | A13:23 |  | the open button is held |
| G_GOOD | NOT | G_KF |  | both contactors have really opened |
| G_FREE | AND | G_STILL G_ASK G_GOOD |  | the locks may get current |
| G_UF | OSSD DOUBLE | A13:9 A13:10 G_FREE A13:11 | 0.3 s external K delay | outputs of K43 and K44 |
| G_ST | STATUS | A12:8 G_RUN |  | relay K45. It drops at once, so the program stops the axes while power is still on |

## What stays live with the stop pressed

230 V in the motors cell, for its temperature controllers. Three places need the label "live with the stop pressed":

1. The fuse F4 in the cells cabinet, behind the breaker FB11.
2. The controller M6, in the own cabinet of that cell, with a cover over its terminals.
3. The controller M7, in the own cabinet of that cell, with a cover over its terminals.

Before somebody opens a cover: main switch off, padlock on, measure. FB10 takes this cell away alone. The heaters themselves go off in a stop, by their contactors.

## To ask the maker before ordering

- The coil of the LC1D09BD on an output: the same question as for the contactors of the line, see [the settings of the line](../Safety/settings.md).
- The sensor PR08-2DP on the MV0.
