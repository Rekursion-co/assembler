# Settings of the safety controller in the long mill cabinet

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

For the program MOSAIC Safety Designer (free from the maker). Type it in once, compare it line by line with a second person, let the program test it, print its report and write its checksum here: `________`.

**Not loaded, not tested, not released.**

- Units: A10 MOSAIC M1S, A11 MI8.
- E-STOP and E-GATE: two closed contacts, simultaneity 500 ms, no manual reset in the block, no test at start-up. Test outputs: first pair of a module 13 and 14, second pair 15 and 16, and so on. On the MI8 they are 9 to 12.
- OSSD DOUBLE: reset automatic, external K time monitoring on. Terminals 7 and 11 are their feedback.
- Terminals 8 and 12 are status outputs. They are not safe and only tell the program that a cell may run.
- Free: 5 inputs, 2 pairs among them, 0 double outputs, 0 status outputs.

## For all cells

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| ES | E-STOP | A10:17 A10:18 | 3 ms filter | no stop button of a cell pressed |

## LongMill

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| B_DOOR1 | E-GATE | A10:19 A10:20 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| B_DOOR2 | E-GATE | A10:21 A10:22 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| B_HATCH | E-GATE | A10:23 A10:24 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| B_SEEN | USER RESTART MONITORED | B_HATCH A11:7 |  | the button at the hatch was pressed and let go after it was shut |
| B_OK | AND | ES B_DOOR1 B_DOOR2 B_HATCH B_SEEN A11:6 |  | nothing speaks against a start |
| B_RST | USER RESTART MONITORED | B_OK A11:5 |  | the blue button was pressed and let go after that |
| B_RUN | AND | B_RST ES |  | the cell may run |
| B_POWER | DELAY falling edge | B_RUN | 3.0 s | the drives brake under control before power goes |
| B_KF | OSSD DOUBLE | A10:5 A10:6 B_POWER A10:7 | 0.3 s external K delay | outputs of K81 and K82, their mirror contacts on terminal 7. The value is its ERROR OUT |
| B_OFF | NOT | B_POWER |  |  |
| B_STILL | DELAY rising edge | B_OFF | 60.0 s | longer than anything runs down without a brake |
| B_ASK | NOT | A11:6 |  | the open button is held |
| B_GOOD | NOT | B_KF |  | both contactors have really opened |
| B_FREE | AND | B_STILL B_ASK B_GOOD |  | the locks may get current |
| B_UF | OSSD DOUBLE | A10:9 A10:10 B_FREE A10:11 | 0.3 s external K delay | outputs of K83 and K84 |
| B_ST | STATUS | A10:12 B_RUN |  | relay K85. It drops at once, so the program stops the axes while power is still on |

## To ask the maker before ordering

- The coil of the LC1D09BD on an output: the same question as for the contactors of the line, see [the settings of the line](../Safety/settings.md).
