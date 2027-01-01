# Test sheet: H-Form-press, Sheet folding press

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

55.86 kg, 4 axes, 78 screws, 49 steps to build. [Text](../../../Machines/H-Form-press/README.md), [drawings](../../../Machines/H-Form-press/drawings.pdf), [wires](../../../Machines/H-Form-press/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/H-Form-press/drawings.pdf | inside the limits of the sheet, 10 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 435 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 131.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Z2: small move, then both ends | way 30 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Z2: way until it stands after a stop | at most 5.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 11 | Axes | Z3: small move, then both ends | way 4 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | R4: small move, then both ends | way 93 deg. Lag below 0.75 deg and the part for its speed | bench.py, ruler |  |  |  |
| 13 | Vacuum | 4 cups hold a part with the pump off | 60 s. By calculation 45.2 N at half the area | force gauge, stop watch |  |  |  |
| 14 | Signals | capture: Vacuum level | 3300 mV | bench.py |  |  |  |
| 15 | Whole machine | python design/Control/bench.py H-Form-press CARD PORT | bench_H-Form-press.json says passed, three times | bench.py |  |  |  |
| 16 | First proof | 30 folds in 1 mm sheet. Angle within 1 degree, no double sheet taken. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
