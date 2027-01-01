# Test sheet: E-Harness, Cable harness check

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

19.55 kg, 3 axes, 48 screws, 31 steps to build. [Text](../../../Machines/E-Harness/README.md), [drawings](../../../Machines/E-Harness/drawings.pdf), [wires](../../../Machines/E-Harness/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/E-Harness/drawings.pdf | inside the limits of the sheet, 28 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 285 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 87.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Y2: small move, then both ends | way 3 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Z3: small move, then both ends | way 150 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Axes | Z3: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 12 | Signals | capture: loop | 8 to 16 mohm | bench.py |  |  |  |
| 13 | Signals | energy: KFAULT | 0.3 s | bench.py |  |  |  |
| 14 | Whole machine | python design/Control/bench.py E-Harness CARD PORT | bench_E-Harness.json says passed, three times | bench.py |  |  |  |
| 15 | First proof | 30 leads, 5 of them badly crimped. All five refused. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
