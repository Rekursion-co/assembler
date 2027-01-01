# Test sheet: C-Passive-scanner, Board resistance scanner

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

34.06 kg, 6 axes, 90 screws, 44 steps to build. [Text](../../../Machines/C-Passive-scanner/README.md), [drawings](../../../Machines/C-Passive-scanner/drawings.pdf), [wires](../../../Machines/C-Passive-scanner/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/C-Passive-scanner/drawings.pdf | inside the limits of the sheet, 25 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 435 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 131.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Z2: small move, then both ends | way 23 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Z2: way until it stands after a stop | at most 8.1 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 11 | Axes | Z3: small move, then both ends | way 3 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | Z4: small move, then both ends | way 3 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 13 | Axes | Z5: small move, then both ends | way 3 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 14 | Axes | Z6: small move, then both ends | way 3 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 15 | Axes | Z7: small move, then both ends | way 1 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 16 | Signals | energy: KFAULT | 0.3 s | bench.py |  |  |  |
| 17 | Signals | integrity: Camera: board mark | ± 0.05 mm | bench.py |  |  |  |
| 18 | Whole machine | python design/Control/bench.py C-Passive-scanner CARD PORT | bench_C-Passive-scanner.json says passed, three times | bench.py |  |  |  |
| 19 | First proof | Boards with known shorts and breaks. All found, contacts leave no harmful mark. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
