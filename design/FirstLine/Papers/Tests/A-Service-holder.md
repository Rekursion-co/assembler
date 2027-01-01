# Test sheet: A-Service-holder, Service holder

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

26.96 kg, 4 axes, 63 screws, 42 steps to build. [Text](../../../Machines/A-Service-holder/README.md), [drawings](../../../Machines/A-Service-holder/drawings.pdf), [wires](../../../Machines/A-Service-holder/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/A-Service-holder/drawings.pdf | inside the limits of the sheet, 22 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 1 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y2: small move, then both ends | way 220 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 9 | Axes | Y2: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 10 | Axes | Y3: small move, then both ends | way 4 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 11 | Axes | Y4: small move, then both ends | way 4 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 12 | Axes | Z5: small move, then both ends | way 62 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 13 | Axes | Z5: way until it stands after a stop | at most 19.0 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 14 | Axes | Z6: small move, then both ends | way 55 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 15 | Axes | R7: small move, then both ends | way 3600 deg. Lag below 0.75 deg and the part for its speed | bench.py, ruler |  |  |  |
| 16 | Signals | capture: load stopold-1 + load stopold1 + load stopnew-1 + load stopnew1 | on | bench.py |  |  |  |
| 17 | Whole machine | python design/Control/bench.py A-Service-holder CARD PORT | bench_A-Service-holder.json says passed, three times | bench.py |  |  |  |
| 18 | First proof | 20 changes. Screw torque and finger position measured by hand afterwards. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
