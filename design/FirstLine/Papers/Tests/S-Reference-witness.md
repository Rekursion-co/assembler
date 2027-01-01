# Test sheet: S-Reference-witness, Reference gauge

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

18.59 kg, 1 axes, 83 screws, 36 steps to build. [Text](../../../Machines/S-Reference-witness/README.md), [drawings](../../../Machines/S-Reference-witness/drawings.pdf), [wires](../../../Machines/S-Reference-witness/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/S-Reference-witness/drawings.pdf | inside the limits of the sheet, 14 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | X1: small move, then both ends | way 60 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | X1: way until it stands after a stop | at most 20.6 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Signals | integrity: X1 Linear motor track | 0.2 mm | bench.py |  |  |  |
| 10 | Whole machine | python design/Control/bench.py S-Reference-witness CARD PORT | bench_S-Reference-witness.json says passed, three times | bench.py |  |  |  |
| 11 | First proof | Measured by an outside laboratory first. Then 30 repeats. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
