# Test sheet: H-Stock-saw, Stock saw

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

41.83 kg, 5 axes, 84 screws, 24 steps to build. [Text](../../../Machines/H-Stock-saw/README.md), [drawings](../../../Machines/H-Stock-saw/drawings.pdf), [wires](../../../Machines/H-Stock-saw/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/H-Stock-saw/drawings.pdf | inside the limits of the sheet, 29 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 8 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y2: small move, then both ends | way 4 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 9 | Axes | Y2: way until it stands after a stop | at most 2.1 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 10 | Axes | Y3: small move, then both ends | way 300 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Axes | Y3: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 12 | Axes | Y4: small move, then both ends | way 300 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 13 | Axes | Z5: small move, then both ends | way 56 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 14 | Axes | Z5: way until it stands after a stop | at most 14.6 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 15 | Axes | R6: small move, then both ends | way 720 deg. Lag below 0.75 deg and the part for its speed | bench.py, ruler |  |  |  |
| 16 | Signals | capture: Lot and length camera: cut length | 20 ± 0.1 mm | bench.py |  |  |  |
| 17 | Signals | exhaust: exhaust watch | 45 Pa | bench.py |  |  |  |
| 18 | Whole machine | python design/Control/bench.py H-Stock-saw CARD PORT | bench_H-Stock-saw.json says passed, three times | bench.py |  |  |  |
| 19 | First proof | 10 cuts. Length within 0.2 mm, square within 0.1 mm, blade motor below its limit. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
