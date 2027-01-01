# Test sheet: Lathe cell

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

242 kg, 7 axes. [Text](../../../Lathe/README.md), [drawings](../../../Lathe/build/drawings.pdf), [wiring](../../../Lathe/electrical/README.md). **The group Safety comes first, as far as it goes without cutter, wheel, laser and heater. None of these four is switched on before the whole group has passed.**

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Lathe/build/drawings.pdf | inside the limits of the sheet | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | Before power | Insulation 500 V of the 230 V wires against earth, supplies unplugged | above 1 Mohm | insulation tester |  |  |  |
| 6 | First power | Supplies alone, then one fuse after the other | 24 and 48 V within 5 %, no fuse blows | multimeter |  |  |  |
| 7 | Safety | LA-1 Stop. Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K31 and K32 drop 3 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |  |  |  |
| 8 | Safety | LA-2 One contactor alone. Take K31 out of action by hand and stop the cell. The same with K32 | The cell stops with the other one. It does not start again until both work | voltmeter |  |  |  |
| 9 | Safety | LA-3 Lock of the hatches. Pull one wire of each lock channel. Switch the mains off while the hatch is locked. Ask for the hatch and take the time until the lock opens | The cell stops with each wire. The lock stays shut without mains. It opens 60 s after the contactors, not sooner, and only while the button is held | stop watch, lamp |  |  |  |
| 10 | Safety | LA-4 Run-down of the work spindle. Highest speed with the heaviest work piece, then take the power away. Five times | It stands in less than 30 s: only the time of the lock protects here | stop watch, reflecting tape |  |  |  |
| 11 | Safety | LA-5 Too fast. With the hatches locked drive the wheel spindle to 5 % above each of the two limits, without a wheel | Power goes at once at 4,400 and at 17,600 rpm, at most 5 % more | tachometer |  |  |  |
| 12 | Safety | LA-6 Speed sensors. Turn the wheel by hand through one turn and look at both lamps. Then take one sensor off while the wheel turns slowly | At least one sensor sees metal in every position. The cell stops with one sensor off | feeler gauge 1.2 mm |  |  |  |
| 13 | Safety | LA-7 Cover of the small wheel. Try to put the cover of the small wheel over the large one. Then give a job for the small wheel without its cover | The cover does not fit. No start above the low limit without the cover | none |  |  |  |
| 14 | Safety | LA-8 Strength of the housing. A competent person looks at the calculation and the finished housing. New wheels pass the ring test | Signed. Without a signature no wheel turns | none |  |  |  |
| 15 | Safety | LA-9 Trays. Give a job for steel with the tray for aluminium, a job for aluminium with the tray for steel, then no tray. Then shut the coolant | No start with the wrong tray or without one. No grinding without coolant | none |  |  |  |
| 16 | Safety | LA-10 Test finger. Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |  |  |  |
| 17 | Axes | C: turns | at least 18000 degrees a second both ways | cellbench.py |  |  |  |
| 18 | Axes | Z: both ends | way 690.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 19 | Axes | X: both ends | way 220.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 20 | Axes | B: both ends | way 93.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 21 | Axes | Turret: both ends | way 310.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 22 | Axes | Rest: both ends | way 126.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 23 | Axes | Tail: both ends | way 580.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 24 | Whole machine | python design/Control/cellbench.py Lathe | every step says passed | cellbench.py |  |  |  |
| 25 | Function | LA-11 Coolant at wheel and tools. Both pumps of the wheel on, a jug of 1 litre under its nozzle, take the time. The same with the tool pump, with one cup under each of its two jets. Then look where the two jets land with the hatch shut | Wheel: 1 litre in 26 s or less, that is 2.27 l/min. If it takes longer, slow the pass over the ways down as the read-me says. Tools: each cup gets 0.68 l/min or more, the first jet meets the tip of a turning tool, the second one the drill 4 mm in front of its sleeve | stop watch, jug, two cups |  |  |  |
| 26 | Trials | P21 Build our own linear unit. Again with a unit from the cell: Put the unit together from the parts list and note the time. Measure how parallel the two ways are and how far each wheel runs out. Measure the preload with a scale at each wheel, cold and at 45 °C. Load the carriage with 100 N at its edge and measure how far it moves. Compare all of it with a bought KK60 | Ways parallel within 0.003 mm, wheels within 0.008 mm, at least 15 N of preload left warm and cold, carriage moves less than 0.05 mm, less than 90 minutes to put together | see planning/trials.csv |  |  |  |
| 27 | Trials | P22 Look for burnt steel after grinding. Again with a screw from the cell: Grind the thread of a screw into a hardened bar with the passes of the process list. Cut the bar through a thread, polish and etch it, and measure the hardness from the edge to the middle. Do it again with passes that are twice as deep | No dark or white layer at the bottom of the thread. The hardness there is at most 3 HRC below the middle | see planning/trials.csv |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
