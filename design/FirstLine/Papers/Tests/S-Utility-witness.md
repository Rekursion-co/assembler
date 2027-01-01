# Test sheet: S-Utility-witness, Supply gauge

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

25.26 kg, 1 axes, 67 screws, 37 steps to build. [Text](../../../Machines/S-Utility-witness/README.md), [drawings](../../../Machines/S-Utility-witness/drawings.pdf), [wires](../../../Machines/S-Utility-witness/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/S-Utility-witness/drawings.pdf | inside the limits of the sheet | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 80 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 26.8 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Signals | energy: KFAULT | 0.3 s | bench.py |  |  |  |
| 10 | Signals | exhaust: Vacuum gauge and flow meter 1 + Vacuum gauge and flow meter 2 | 900 to 5000 mV | bench.py |  |  |  |
| 11 | Signals | integrity: Y1 Encoder belt axis | 0.2 mm | bench.py |  |  |  |
| 12 | Whole machine | python design/Control/bench.py S-Utility-witness CARD PORT | bench_S-Utility-witness.json says passed, three times | bench.py |  |  |  |
| 13 | First proof | A dock with planted faults. All found. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
