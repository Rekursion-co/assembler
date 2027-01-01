# Test sheet: H-Polymer, 3D printer

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

42.87 kg, 7 axes, 76 screws, 42 steps to build. [Text](../../../Machines/H-Polymer/README.md), [drawings](../../../Machines/H-Polymer/drawings.pdf), [wires](../../../Machines/H-Polymer/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/H-Polymer/drawings.pdf | inside the limits of the sheet, 31 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 126 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | X1: way until it stands after a stop | at most 40.8 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Y2: small move, then both ends | way 590 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Y2: way until it stands after a stop | at most 90.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 11 | Axes | Y3: small move, then both ends | way 78 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | Y3: way until it stands after a stop | at most 26.2 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 13 | Axes | Z4: small move, then both ends | way 230 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 14 | Axes | Z5: small move, then both ends | way 71.8 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 15 | Axes | Z5: way until it stands after a stop | at most 24.3 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 16 | Axes | Z6: small move, then both ends | way 20 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 17 | Axes | F7: small move | Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 18 | Heaters | Heated chuck strips: warms, and each of its two limits alone switches it off | sensor rises 8 K within 180 s. Off below 130 °C with the other limit bridged | bench.py, thermometer |  |  |  |
| 19 | Heaters | heater: warms, and each of its two limits alone switches it off | sensor rises 8 K within 180 s. Off below 290 °C with the other limit bridged | bench.py, thermometer |  |  |  |
| 20 | Signals | exhaust: exhaust watch | 30 Pa | bench.py |  |  |  |
| 21 | Signals | heat: heater 1 + heater 2 + Heated chuck strips 1 + Heated chuck strips 2 | 5 below the limit relay C | bench.py |  |  |  |
| 22 | Whole machine | python design/Control/bench.py H-Polymer CARD PORT | bench_H-Polymer.json says passed, three times | bench.py |  |  |  |
| 23 | First proof | 5 parts of one file. Size within 0.3 mm, tensile bars tested. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
