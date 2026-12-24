# Settings of the safety controller

For the program MOSAIC Safety Designer (free from the maker). Its file can only be made by that program, so this text gives every block, every connection and every value. Type it in once, compare it line by line with a second person, let the program test it, load it to the memory card, print the project report and write its checksum here: `________`.

**Not loaded, not tested, not released.** Tests V1 to V5 and V9 of the validation plan have to pass first.

- Unit: one MOSAIC M1S, node 0, no expansion module. Password for changes: only the person who signs the safety concept.
- Terminals 17 to 24 are inputs 1 to 8. Terminals 13 to 16 are the test outputs 1 to 4. Terminals 5, 6, 9 and 10 are outputs 1 to 4.
- Terminal 7 is the feedback of output pair 1 and 2. Terminals 8, 11 and 12 are free feedback terminals used as single inputs (manual, page 153).
- E-STOP and E-GATE: with simultaneity 500 ms, no manual reset in the block, no test at start-up. A pair whose contacts do not agree stays off until both have been open together.
- Outputs 1 and 2: one double output, reset automatic, external K time monitoring on. Outputs 3 and 4: single, reset automatic, no feedback. Test pulses stay on for all of them.

| Name | Block | Connected to | Value | What it means |
|---|---|---|---|---|
| ES | E-STOP | terminal 17, terminal 18 | 3 ms filter | no emergency stop pressed, no smoke, no open button pressed. Double NC, test 13 and 14 |
| D1 | E-GATE | terminal 19, terminal 20 | 3 ms filter | door 1 closed and locked. Double NC, test 15 and 16 |
| D2 | E-GATE | terminal 21, terminal 22 | 3 ms filter | door 2 closed and locked. Double NC, test 13 and 14 |
| D3 | E-GATE | terminal 23, terminal 24 | 3 ms filter | door 3 closed and locked. Double NC, test 15 and 16 |
| P1 | USER RESTART MONITORED | D1, terminal 8 |   | door 1 was closed and then its own button outside was pressed and let go |
| P2 | USER RESTART MONITORED | D2, terminal 11 |   | the same for door 2 |
| P3 | USER RESTART MONITORED | D3, terminal 12 |   | the same for door 3 |
| BUTTON | OR | terminal 8, terminal 11, terminal 12 |   | any of the three reset buttons |
| PE | USER RESTART MONITORED | ES, BUTTON |   | after an emergency stop any of the three buttons |
| RUN | AND | P1, P2, P3, PE |   | the line may run |
| ON | DELAY rising edge | RUN | 5.0 s | horn first, then power |
| POWER | DELAY falling edge | ON | 1.5 s | the drives brake under control before power goes |
| KFAULT | OSSD DOUBLE | terminal 5, terminal 6, POWER, terminal 7 | 0.3 s external K delay | outputs of K1 and K2, their mirror contacts on terminal 7. The value KFAULT is its ERROR OUT |
| OFF | NOT | POWER |   |  |
| STILL | DELAY rising edge | OFF | 17.0 s | nothing can move any more |
| ASK | NOT | ES |   | an open button is pressed, or an emergency stop |
| GOOD | NOT | KFAULT |   | both main contactors have really opened |
| UNLOCK | AND | STILL, ASK, GOOD |   | the locks may get power |
| Q3 | OSSD SINGLE | terminal 9, UNLOCK |   | output of K3, automatic |
| Q5 | OSSD SINGLE | terminal 10, RUN |   | output of K5, automatic. It drops at once, so the computer stops the axes while power is still on |

## What people see

1. Start: all doors closed, all red buttons pulled out. Press and let go the blue button at each door through which somebody went, and one blue button after an emergency stop. After switching on the supply press all three. The horn sounds for 5 s, then power comes and the green lamps light.
2. Going in: press "open" for a moment. The line brakes, power goes after 1.5 s. 17 s later press "open" again and pull the door while the button is held. Hang your own padlock into the hasp of the door switch: the tongue cannot enter while one hangs there.
3. Coming out: take your padlock, close the door, press the blue button outside.
4. Smoke: the line stops like with "open". The doors stay closed until somebody opens them. Take the supply terminal of the smoke alarm out for a moment to reset it.
5. Power cut: the battery unit keeps controller and locks alive. With an empty battery the lock is opened with the key release of the lock from outside. A person inside needs the escape release: order the lock with it, or mount the release so that it can be reached from inside.

## To ask the maker before ordering

- The manual gives 2 mH as the largest inductive load of an output. Its own examples show contactors directly on the outputs. The coil of LC1D25BD (5.4 W) has a built-in suppressor and far more than 2 mH. Ask ReeR to confirm this pair in writing, or put the relay MOSAIC MR2 between.
