# Test sheet: A-Lead-comb, Lead comb

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

21.9 kg, 3 axes, 60 screws, 39 steps to build. [Text](../../../Machines/A-Lead-comb/README.md), [drawings](../../../Machines/A-Lead-comb/drawings.pdf), [wires](../../../Machines/A-Lead-comb/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/A-Lead-comb/drawings.pdf | inside the limits of the sheet, 24 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 280 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 86.5 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Y2: small move, then both ends | way 3 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Z3: small move, then both ends | way 150 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Axes | Z3: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 12 | Axes | Z4: small move, then both ends | way 150 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 13 | Signals | capture: inspection line camera: wire order | 8 wires | bench.py |  |  |  |
| 14 | Whole machine | python design/Control/bench.py A-Lead-comb CARD PORT | bench_A-Lead-comb.json says passed, three times | bench.py |  |  |  |
| 15 | First proof | 30 leads laid. Both ends on the pad in the picture and still held after a light pull. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
