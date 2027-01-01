# Test sheet: C-Board-production, Board carrier transfer

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

30.38 kg, 3 axes, 77 screws, 29 steps to build. [Text](../../../Machines/C-Board-production/README.md), [drawings](../../../Machines/C-Board-production/drawings.pdf), [wires](../../../Machines/C-Board-production/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/C-Board-production/drawings.pdf | inside the limits of the sheet, 28 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 140 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | X1: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Y2: small move, then both ends | way 435 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Y2: way until it stands after a stop | at most 131.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 11 | Axes | Z3: small move, then both ends | way 17 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | Z3: way until it stands after a stop | at most 6.8 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 13 | Signals | energy: KFAULT | 0.3 s | bench.py |  |  |  |
| 14 | Signals | exhaust: Camera: board mark | 0.5 mm | bench.py |  |  |  |
| 15 | Signals | heat: N09: Oven heater 1 + N09: Oven heater 2 | 60 C | bench.py |  |  |  |
| 16 | Whole machine | python design/Control/bench.py C-Board-production CARD PORT | bench_C-Board-production.json says passed, three times | bench.py |  |  |  |
| 17 | First proof | 50 transfers. No part touched, position from the camera agrees with a hand gauge. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
