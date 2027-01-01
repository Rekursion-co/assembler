# Test sheet: L-Issue-rack, Issue rack

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

34.49 kg, 4 axes, 50 screws, 18 steps to build. [Text](../../../Machines/L-Issue-rack/README.md), [drawings](../../../Machines/L-Issue-rack/drawings.pdf), [wires](../../../Machines/L-Issue-rack/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/L-Issue-rack/drawings.pdf | inside the limits of the sheet, 7 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 120 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | X1: way until it stands after a stop | at most 38.9 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | Y2: small move, then both ends | way 300 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Axes | Y2: way until it stands after a stop | at most 92.3 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 11 | Axes | Z3: small move, then both ends | way 60 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | Z3: way until it stands after a stop | at most 20.6 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 13 | Axes | F4: small move | Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 14 | Vacuum | 1 cups hold a part with the pump off | 60 s. By calculation 22.7 N at half the area | force gauge, stop watch |  |  |  |
| 15 | Signals | capture: Vacuum level | 3300 mV | bench.py |  |  |  |
| 16 | Whole machine | python design/Control/bench.py L-Issue-rack CARD PORT | bench_L-Issue-rack.json says passed, three times | bench.py |  |  |  |
| 17 | First proof | 100 kits. Right kit, weight and place each time. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
