# Test sheet: H-Finger-jig, Gripper finger tester

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

3.6 kg, 3 axes, 31 screws, 29 steps to build. [Text](../../../Machines/H-Finger-jig/README.md), [drawings](../../../Machines/H-Finger-jig/drawings.pdf), [wires](../../../Machines/H-Finger-jig/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/H-Finger-jig/drawings.pdf | inside the limits of the sheet, 7 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 5 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | X2: small move, then both ends | way 5 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 9 | Axes | X3: small move, then both ends | way 1 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Y4: small move, then both ends | way 0.9 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Signals | capture: lock sensor-1 + lock sensor1 | on | bench.py |  |  |  |
| 12 | Whole machine | python design/Control/bench.py H-Finger-jig CARD PORT | bench_H-Finger-jig.json says passed, three times | bench.py |  |  |  |
| 13 | First proof | 10 good fingers and 3 with a weak pad. All weak ones refused. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
