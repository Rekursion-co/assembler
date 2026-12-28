# Settings of the safety controller in the axis cabinet

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

For the program MOSAIC Safety Designer (free from the maker). Type it in once, compare it line by line with a second person, let the program test it, print its report and write its checksum here: `________`.

**Not loaded, not tested, not released.**

- Units: A10 MOSAIC M1S.
- E-STOP and E-GATE: two closed contacts, simultaneity 500 ms, no manual reset in the block, no test at start-up. Test outputs: first pair of a module 13 and 14, second pair 15 and 16, and so on.
- OSSD DOUBLE: reset automatic, external K time monitoring on. Terminals 7 and 11 are their feedback.
- Terminals 8 and 12 are status outputs. They are not safe and only tell the program that a cell may run.
- Free: 0 inputs, 0 pairs among them, 0 double outputs, 0 status outputs.

## For all cells

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| ES | E-STOP | A10:17 A10:18 | 3 ms filter | no stop button of a cell pressed |

## Lift

| name | block | connected to | value | what it means |
|---|---|---|---|---|
| T_AXISLIFTDOOR | E-GATE | A10:19 A10:20 | 3 ms filter | hatch shut (door contact) and bolt in (lock contact) |
| T_SHUTTER | E-GATE | A10:21 A10:22 | 3 ms filter | finding F169: it stands at the shutter of the axis cell |
| T_OK | AND | ES T_AXISLIFTDOOR A10:24 |  | nothing speaks against a start |
| T_RST | USER RESTART MONITORED | T_OK A10:23 |  | the blue button was pressed and let go after that |
| T_RUN | AND | T_RST T_SHUTTER |  | the cell may run |
| T_POWER | DELAY falling edge | T_RUN | 0.5 s | the drives brake under control before power goes |
| T_KF | OSSD DOUBLE | A10:5 A10:6 T_POWER A10:7 | 0.3 s external K delay | outputs of K61 and K62, their mirror contacts on terminal 7. The value is its ERROR OUT |
| T_OFF | NOT | T_POWER |  |  |
| T_STILL | DELAY rising edge | T_OFF | 2.0 s | longer than anything runs down without a brake |
| T_ASK | NOT | A10:24 |  | the open button is held |
| T_GOOD | NOT | T_KF |  | both contactors have really opened |
| T_FREE | AND | T_STILL T_ASK T_GOOD T_SHUTTER |  | the locks may get current |
| T_UF | OSSD DOUBLE | A10:9 A10:10 T_FREE A10:11 | 0.3 s external K delay | outputs of K63 and K64 |
| T_ST | STATUS | A10:12 T_RUN |  | relay K65. It drops at once, so the program stops the axes while power is still on |

## To ask the maker before ordering

- The coil of the LC1D09BD on an output: the same question as for the contactors of the line, see [the settings of the line](../Safety/settings.md).
