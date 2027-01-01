# Test sheet: L-Dispatch-station, Dispatch station

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

12.87 kg, 1 axes, 74 screws, 26 steps to build. [Text](../../../Machines/L-Dispatch-station/README.md), [drawings](../../../Machines/L-Dispatch-station/drawings.pdf), [wires](../../../Machines/L-Dispatch-station/wires.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Parts/inspection.csv and Machines/L-Dispatch-station/drawings.pdf | inside the limits of the sheet, 6 sizes | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | First power | Supplies at the rail, under load | 24, 12 and 5 V within 5 % | multimeter |  |  |  |
| 6 | First power | Stop button takes the power away | motors dead at once | multimeter |  |  |  |
| 7 | Axes | Y1: small move, then both ends | way 195 mm. Lag below 0.75 mm and the part for its speed | bench.py, ruler |  |  |  |
| 8 | Axes | Y1: way until it stands after a stop | at most 42.4 mm | phone that films 240 pictures a second, ruler |  |  |  |
| 9 | Signals | capture: Imager: code | as in the journal text | bench.py |  |  |  |
| 10 | Signals | integrity: Imager: code | as in the journal text | bench.py |  |  |  |
| 11 | Whole machine | python design/Control/bench.py L-Dispatch-station CARD PORT | bench_L-Dispatch-station.json says passed, three times | bench.py |  |  |  |
| 12 | First proof | 50 packs. No label twice, wrong unit refused. | as written | as written |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
