# Test sheet: H-Assembly-jig, Frame splice jig

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

23.63 kg, 6 axes, 79 screws, 33 steps to build. [Text](../../../Machines/H-Assembly-jig/README.md), [drawings](../../../Machines/H-Assembly-jig/drawings.pdf), [wires](../../../Machines/H-Assembly-jig/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/H-Assembly-jig/drawings.pdf | inside the limits of the sheet, 16 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 6 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y2: small move, then both ends | way 100 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 9 | Axes | Y2: way until it stands after a stop | at most 32.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 10 | Axes | Y3: small move, then both ends | way 6 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Axes | Y4: small move, then both ends | way 6 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | Z5: small move, then both ends | way 17 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 13 | Axes | Z5: way until it stands after a stop | at most 6.8 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 14 | Axes | Z6: small move, then both ends | way 12 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 15 | Axes | R7: small move, then both ends | way 3600 deg. Lag below 0.75 deg and the part for its speed | bench.py, ruler |  |  |  |
| 16 | Signals | capture: gap sensor-120 + gap sensor120 | 100 to 4900 mV | bench.py |  |  |  |
| 17 | Whole machine | python design/Control/bench.py H-Assembly-jig CARD PORT | bench_H-Assembly-jig.json says passed, three times | bench.py |  |  |  |
| 18 | First proof | 20 joints. Step below 0.05 mm, screw torque checked by hand. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
