# Test sheet: A-Datum-press, Datum press

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

38.29 kg, 3 axes, 54 screws, 26 steps to build. [Text](../../../Machines/A-Datum-press/README.md), [drawings](../../../Machines/A-Datum-press/drawings.pdf), [wires](../../../Machines/A-Datum-press/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/A-Datum-press/drawings.pdf | inside the limits of the sheet, 13 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 24 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y2: small move, then both ends | way 435 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 9 | Axes | Y2: way until it stands after a stop | at most 131.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 10 | Axes | Z3: small move, then both ends | way 11 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Axes | Z3: way until it stands after a stop | at most 4.7 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 12 | Signals | capture: Load cell | 1000 to 5000 mV | bench.py |  |  |  |
| 13 | Whole machine | python design/Control/bench.py A-Datum-press CARD PORT | bench_A-Datum-press.json says passed, three times | bench.py |  |  |  |
| 14 | First proof | 20 inserts pressed. Force curve and depth recorded for each, depth within 0.05 mm. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
