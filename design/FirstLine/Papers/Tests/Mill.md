# Test sheet: Mill cell

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

469 kg, 10 axes. [Text](../../../Mill/README.md), [drawings](../../../Mill/build/drawings.pdf), [wiring](../../../Mill/electrical/README.md). **The group Safety comes first, as far as it goes without cutter, wheel, laser and heater. None of these four is switched on before the whole group has passed.**

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Before power | Parts measured, sizes of Mill/build/drawings.pdf | inside the limits of the sheet | as the sheet says |  |  |  |
| 2 | Before power | All screws with their torque, thread lock where the list says so, a mark of paint on each | complete | torque screwdriver |  |  |  |
| 3 | Before power | Every plug against the list of wires, core by core | no wrong core, no loose one | multimeter that beeps |  |  |  |
| 4 | Before power | Protective conductor from each metal part to the earth bar | below 0.1 ohm: at most 0.5 V while 5 A flow | bench supply at 5 A, multimeter |  |  |  |
| 5 | Before power | Insulation 500 V of the 230 V wires against earth, supplies unplugged | above 1 Mohm | insulation tester |  |  |  |
| 6 | First power | Supplies alone, then one fuse after the other | 24 and 48 V within 5 %, no fuse blows | multimeter |  |  |  |
| 7 | Safety | MI-1 Stop. Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K21 and K22 drop 3 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |  |  |  |
| 8 | Safety | MI-2 One contactor alone. Take K21 out of action by hand and stop the cell. The same with K22 | The cell stops with the other one. It does not start again until both work | voltmeter |  |  |  |
| 9 | Safety | MI-3 Lock of the hatches. Pull one wire of each lock channel. Switch the mains off while the hatch is locked. Ask for the hatch and take the time until the lock opens | The cell stops with each wire. The lock stays shut without mains. It opens 50 s after the contactors, not sooner, and only while the button is held | stop watch, lamp |  |  |  |
| 10 | Safety | MI-4 Run-down of the spindle. Highest speed with the largest cutter, then take the power away. Five times | It stands in less than 25 s: the lock waits twice as long as we calculate | stop watch, reflecting tape |  |  |  |
| 11 | Safety | MI-5 Strength of housing and window. A competent person looks at the calculation, the sheets and the finished housing with its 38 screws | Signed. Without a signature the spindle stays off | none |  |  |  |
| 12 | Safety | MI-6 Bins and suction. Give a job for aluminium with the bin for steel, then a job for steel with the bin for aluminium, then no bin. Then switch the suction off | No start with the wrong bin or without one. The cut stops without suction | none |  |  |  |
| 13 | Safety | MI-9 Test finger. Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |  |  |  |
| 14 | Axes | X: both ends | way 582.1 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 15 | Axes | Z: both ends | way 176.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 16 | Axes | Z: brake | sinks at most 0.1 mm when it shuts, 11.3 kg hang on it | dial gauge |  |  |  |
| 17 | Axes | Arm: both ends | way 180.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 18 | Axes | Clamp: both ends | way 3.0 mm, no knock | cellbench.py |  |  |  |
| 19 | Axes | Pallet: both ends | way 250.0 mm, no knock | cellbench.py |  |  |  |
| 20 | Axes | Y: both ends | way 309.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 21 | Axes | Disc: both ends | way 360.0 degrees, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 22 | Axes | Out: both ends | way 260.0 mm, no knock | cellbench.py |  |  |  |
| 23 | Axes | Lift: both ends | way 268.0 mm, no knock, home found again within 0.05 | cellbench.py |  |  |  |
| 24 | Axes | Lift: brake | sinks at most 0.1 mm when it shuts, 11.2 kg hang on it | dial gauge |  |  |  |
| 25 | Axes | Hatch: both ends | way 100.0 degrees, no knock | cellbench.py |  |  |  |
| 26 | Whole machine | python design/Control/cellbench.py Mill | every step says passed | cellbench.py |  |  |  |
| 27 | Function | MI-7 Signals that the program asks for. Take each of the nine signals away in turn, see the table in electrical/README.md | The program does not start, or stops, and names the signal | none |  |  |  |
| 28 | Function | MI-8 Water of the spindle. Let the pump run for an hour and look under it. Then pinch the hose while the spindle turns without a cutter | No drop under the pump and its hoses. The spindle stops | none |  |  |  |
| 29 | Trials | P17 Hit the mill cell with a hammer that measures. On the finished cell: Hit the tip of each cutter and measure how it swings, in both directions and at three places of the table | At least 2 N/um everywhere, and at least 85 % of the stiffness and damping in chatter.rs | see planning/trials.csv |  |  |  |
| 30 | Trials | P18 Mill and measure ten parts of the line. On the finished cell: Mill them in the cell after a machinist has read their programs. Run each program in the air first, 100 mm above the blank. Measure every size of the drawing, and how well the two sides of a part fit each other | All sizes inside ISO 2768-m, no marks of chatter, no broken cutter | see planning/trials.csv |  |  |  |
| 31 | Trials | P35 Find twenty blanks with the probe of the mill cell. On the finished cell: 1. Touch the block 20 times from each side and from above. 2. Lay it 0.8 mm beside its place, let the program find it, drill two holes and measure where they are. 3. Hold a hand before the receiver, then take the battery out, and start each time. 4. Touch the block at every corner of the pallet, also behind the high blank | 1. All touches of one side lie within 0.02 mm. 2. Both holes lie within 0.1 mm of their place on the block. 3. The mill stops each time before the ball is pushed more than 1.5 mm. 4. No touch is lost | see planning/trials.csv |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
