# Test sheet: E-Drive, Motor drive check

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

23.67 kg, 2 axes, 81 screws, 36 steps to build. [Text](../../../Machines/E-Drive/README.md), [drawings](../../../Machines/E-Drive/drawings.pdf), [wires](../../../Machines/E-Drive/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/E-Drive/drawings.pdf | inside the limits of the sheet, 14 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 160 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Axes | R2: small move, then both ends | way 360 deg. Lag below 0.75 deg and the part for its speed | bench.py, ruler |  |  |  |
| 10 | Signals | energy: KFAULT | 0.3 s | bench.py |  |  |  |
| 11 | Whole machine | python design/Control/bench.py E-Drive CARD PORT | bench_E-Drive.json says passed, three times | bench.py |  |  |  |
| 12 | First proof | Ten drives, two of them faulty. Isolation confirmed with a separate meter. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
