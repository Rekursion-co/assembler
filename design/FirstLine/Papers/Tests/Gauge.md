# Test sheet: Gauge cell

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

90 kg, 8 axes. [Text](../../../Gauge/README.md), [drawings](../../../Gauge/build/drawings.pdf), [wiring](../../../Gauge/electrical/README.md). **The group Safety comes first, as far as it goes without cutter, wheel, laser and heater. None of these four is switched on before the whole group has passed.**

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Gauge/build/drawings.pdf | inside the limits of the sheet | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | Before power | Insulation 500 V of the 230 V wires against earth, supplies unplugged | above 1 Mohm | insulation tester |  |  |  |
| 6 | First power | Supplies alone, then one fuse after the other | 24 and 48 V within 5 %, no fuse blows | multimeter |  |  |  |
| 7 | Safety | GA-1 Stop. Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K41 and K42 drop 1.5 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |  |  |  |
| 8 | Safety | GA-2 One contactor alone. Take K41 out of action by hand and stop the cell. The same with K42 | The cell stops with the other one. It does not start again until both work | voltmeter |  |  |  |
| 9 | Safety | GA-3 Lock of the hatches. Pull one wire of each lock channel. Switch the mains off while the hatch is locked. Ask for the hatch and take the time until the lock opens | The cell stops with each wire. The lock stays shut without mains. It opens 10 s after the contactors, not sooner, and only while the button is held | stop watch, lamp |  |  |  |
| 10 | Safety | GA-4 Spring contacts of the four hatches. Hold the board of each hatch in front of the springs of the next one. Lay foil over all six springs. Open each hatch alone | The cell does not start with a wrong board or with foil. It stops with each hatch | foil, multimeter |  |  |  |
| 11 | Safety | GA-5 Run-down of cone and brush. Highest speed, then take the power away. Five times | Both stand in less than 10 s, before the lock can open | stop watch, reflecting tape |  |  |  |
| 12 | Safety | GA-6 Cassettes and suction. Give a job for steel with the cassette for aluminium and the other way round, then no cassette. Then switch the suction off | No start with the wrong cassette or without one. Cutter and brush stop without suction | none |  |  |  |
| 13 | Safety | GA-7 Test finger. Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |  |  |  |
| 14 | Axes | X: both ends | way 938.5 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 15 | Axes | Z: both ends | way 130.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 16 | Axes | Z: brake | sinks at most 0.1 mm when it shuts, 11.9 kg hang on it | dial gauge |  |  |  |
| 17 | Axes | Y: both ends | way 328.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 18 | Axes | C: both ends | way 280.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 19 | Axes | Grip: both ends | way 79.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 20 | Axes | Grip B: both ends | way 79.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 21 | Axes | Turn: both ends | way 180.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 22 | Axes | Pad: both ends | way 481.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 23 | Whole machine | python design/Control/cellbench.py Gauge | every step says passed | cellbench.py |  |  |  |
| 24 | Function | GA-8 Springs of the hatches. Measure how far a free tip stands out of the front | 2.5 to 3.5 mm | depth gauge |  |  |  |
| 25 | Function | GA-9 Stop of the cutter. Lay 120 g and then 215 g on the ring of the cone. Measure its height over the tool plate | 120 g do not press it down, 215 g do. Height 87.1 to 87.5 mm | two weights, height gauge |  |  |  |
| 26 | Trials | P24 Measure one ring 25 times. Again in the cell: Build the probe and clamp it to a milling machine or a good linear stage with a glass scale. Set it with the ring of 25 mm. Then measure the ring of 16 mm 25 times with eight touches each, and let the stage go away and come back between them. Do it again after an hour, and while somebody taps on the table | Twice the spread of the 25 results is at most 2 µm, their mean is within 1 µm of the certificate, and after an hour the mean has moved by less than 1 µm | see planning/trials.csv |  |  |  |
| 27 | Trials | P25 Break edges with cone and ring. Again in the cell: Set the cone 3 mm above its ring. Move each plate along it by hand against a straight guide, 2.7 mm beside the middle of the cone, with 20 mm/s for aluminium and 8 mm/s for steel. Measure the chamfer at ten places. Press two pads with 125 N on a plate and pull with a scale until it slides, dry and with a trace of oil. Go on with one cone until the edge gets rough | Every chamfer is 0.1 to 0.5 mm wide and has no burr. The plate does not slide below 44 N for each pad. One cone lasts for 600 m of edge | see planning/trials.csv |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
