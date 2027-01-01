# Validation plan of the first line, draft

Made by `python design/src/first_papers.py`. Do not edit. Nothing here is signed, sent, measured or tested, and nothing has been built.

Order: first the electrician ([Electrician/tests.csv](Electrician/tests.csv)), then each cell alone, then the line, then both together. Each line is signed in [validation.csv](validation.csv) or [validation_cells.csv](validation_cells.csv). `python design/Control/release.py` keeps the signatures for the program: it does not start with a missing one.

## The line

| No | Function | How | Passes if |
|---|---|---|---|
| V1 | Emergency stop | Press each of the 6 buttons while all axes run in the test program. Then each contact alone, with one wire lifted. Then ten lines of Electrical/Safety/faults.csv, chosen by the person who signs | Both contactors open every time, 1.5 s after the press. What happens is what the fault table says. No axis moves after the time in stopping.csv. The controller shows a fault with one wire lifted |
| V2 | Stopping way | Film the ten axes with the longest way at 240 pictures a second beside a ruler, five stops each | No way longer than 1.1 times stopping.csv |
| V3 | Doors | For each door: open button outside and inside while running; start with the door open; pull at the locked door with 1 kN; hold the lock relay K3 closed by hand and press reset; with power on, all axes standing still and nobody inside, pull each escape release with a cord that was tied to it before | Lock opens only 17 s after both contactors are open and only while the button is held. No start. Lock holds. No start with K3 held. The escape release inside stops the line at once |
| V4 | Restart from outside | Hang a padlock into the hasp of each door switch; try to close; press every reset button; take it away; close; press only the reset buttons of the other doors | No start until the own button of that door was pressed. Horn 5 s before power comes |
| V5 | Brakes | Run bench.py on every machine; hang 1.25 times the load of stopping.csv on each vertical axis for 10 min | Sinks less than 0.1 mm at switching, less than 0.5 mm in 10 min |
| V6 | Guard | Measure every opening and height; push 300 N outwards at the middle of each panel | Sizes as in guard.csv, panel stays in its frame |
| V7 | Loss of power | Open the main switch at full speed with parts held. Then switch the battery unit off too, stand inside and press the escape release of each door | Only light pieces on suction cups fall, everything else stays held for 60 s, vertical axes stay, computer shuts down by itself, no start when power returns. Each door opens from inside without power and without a tool |
| V8 | Instruction | Each person shows knife change, heater cleaning, trolley and lifting | Signed list |
| V9 | Heaters and fire | Bridge the controller output of each heater; test button of each smoke alarm | Each of the two limits opens its contactor below the temperature on its label, also with the other one bridged and with a broken thermocouple. Alarm stops the line |
| V10 | Noise, light, fumes | Measure noise and light during a full run. Air meter at every hood of fumes.csv. Smoke stick at both benches. Aldehydes in the breath of the person who solders, one shift | Below 80 dB(A) at the doors, no laser above class 2, at least the planned air at every hood, smoke goes into the hood, less than half of 0.1 mg/m3 |
| V11 | Cells and line together | Go through validation_cells.csv: every line of the cells, their cabinet and N22 | Every line of kind safety has passed and is signed |

## Motor cell

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| MO-1 | Stop | Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K11 and K12 drop 1.5 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |
| MO-2 | One contactor alone | Take K11 out of action by hand and stop the cell. The same with K12 | The cell stops with the other one. It does not start again until both work | voltmeter |
| MO-3 | Switches of the laser box, without the laser | Put a lamp in place of the source. Lift the leaf, take the cover off, pull the drawer out, press stop. Then pull one wire of each switch | The lamp goes out at once each time and stays off until the wire is back. After cover and drawer it needs the blue button | lamp 230 V |
| MO-4 | Light outside the closed box | Only by a laser safety officer: measure at 1080 nm and full power at the slit of the strip, at leaf, scrap drawer, roof and cable gland, and where fibre and smoke go out | Below the limit of class 1. We count with 1.95 mW, the officer sets the number | power meter for 1080 nm |
| MO-5 | Time until the light is gone | Open leaf, cover and drawer in turn while the beam goes onto a cooled block. Only by the laser safety officer | Shorter than the time in which the opening gets wide enough for light. The officer sets the number | fast light sensor |
| MO-6 | Limits of the heaters | Hold each thermostat in hot air. Then bridge the output of each temperature controller at low power | The second contactor drops each time and stays open until a person resets the thermostat | hot air gun, thermometer |
| MO-7 | Run-down of the grinding wheel | Full speed, then take the power away. Five times | It stands less than 17 s after the contactors have opened, because then the doors of the line may open | stop watch, reflecting tape |
| MO-8 | Air tank | Read the test mark of the tank. Raise the pressure slowly until the safety valve blows. Then shut off the pump and open the drain | The mark counts in your country. The valve blows at 8.5 bar, at most 10 % more. The tank gets empty | pressure gauge class 1.6 |
| MO-9 | Signals that the program asks for | Take each of the five signals away in turn: powder air, glue air, power is on, laser has mains, suction | The program stops the job that needs the signal and names it | none |
| MO-10 | Test finger | Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |
| MO-11 | Force of press and pin | python cellbench.py Motors give | About 2,600 N under the press and 510 N under the joining head. The program compares | hanging scale 300 kg of the trials on a lever with equal arms |
| P15 | Compare the first own motor with the bought one | Again with a motor that the cell has made: Hang weights on a lever and measure the holding torque, then the torque at 300, 600, 1000 and 1500 rpm against a brake. Measure the temperature of the winding by its resistance after two hours | At least 80 % of the torque of the bought motor at every speed and below 110 °C | see planning/trials.csv |

## Mill cell

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| MI-1 | Stop | Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K21 and K22 drop 3 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |
| MI-2 | One contactor alone | Take K21 out of action by hand and stop the cell. The same with K22 | The cell stops with the other one. It does not start again until both work | voltmeter |
| MI-3 | Lock of the hatches | Pull one wire of each lock channel. Switch the mains off while the hatch is locked. Ask for the hatch and take the time until the lock opens | The cell stops with each wire. The lock stays shut without mains. It opens 50 s after the contactors, not sooner, and only while the button is held | stop watch, lamp |
| MI-4 | Run-down of the spindle | Highest speed with the largest cutter, then take the power away. Five times | It stands in less than 25 s: the lock waits twice as long as we calculate | stop watch, reflecting tape |
| MI-5 | Strength of housing and window | A competent person looks at the calculation, the sheets and the finished housing with its 38 screws | Signed. Without a signature the spindle stays off | none |
| MI-6 | Bins and suction | Give a job for aluminium with the bin for steel, then a job for steel with the bin for aluminium, then no bin. Then switch the suction off | No start with the wrong bin or without one. The cut stops without suction | none |
| MI-7 | Signals that the program asks for | Take each of the nine signals away in turn, see the table in electrical/README.md | The program does not start, or stops, and names the signal | none |
| MI-8 | Water of the spindle | Let the pump run for an hour and look under it. Then pinch the hose while the spindle turns without a cutter | No drop under the pump and its hoses. The spindle stops | none |
| MI-9 | Test finger | Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |
| P17 | Hit the mill cell with a hammer that measures | On the finished cell: Hit the tip of each cutter and measure how it swings, in both directions and at three places of the table | At least 2 N/um everywhere, and at least 85 % of the stiffness and damping in chatter.rs | see planning/trials.csv |
| P18 | Mill and measure ten parts of the line | On the finished cell: Mill them in the cell after a machinist has read their programs. Run each program in the air first, 100 mm above the blank. Measure every size of the drawing, and how well the two sides of a part fit each other | All sizes inside ISO 2768-m, no marks of chatter, no broken cutter | see planning/trials.csv |
| P35 | Find twenty blanks with the probe of the mill cell | On the finished cell: 1. Touch the block 20 times from each side and from above. 2. Lay it 0.8 mm beside its place, let the program find it, drill two holes and measure where they are. 3. Hold a hand before the receiver, then take the battery out, and start each time. 4. Touch the block at every corner of the pallet, also behind the high blank | 1. All touches of one side lie within 0.02 mm. 2. Both holes lie within 0.1 mm of their place on the block. 3. The mill stops each time before the ball is pushed more than 1.5 mm. 4. No touch is lost | see planning/trials.csv |

## Lathe cell

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| LA-1 | Stop | Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K31 and K32 drop 3 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |
| LA-2 | One contactor alone | Take K31 out of action by hand and stop the cell. The same with K32 | The cell stops with the other one. It does not start again until both work | voltmeter |
| LA-3 | Lock of the hatches | Pull one wire of each lock channel. Switch the mains off while the hatch is locked. Ask for the hatch and take the time until the lock opens | The cell stops with each wire. The lock stays shut without mains. It opens 60 s after the contactors, not sooner, and only while the button is held | stop watch, lamp |
| LA-4 | Run-down of the work spindle | Highest speed with the heaviest work piece, then take the power away. Five times | It stands in less than 30 s: only the time of the lock protects here | stop watch, reflecting tape |
| LA-5 | Too fast | With the hatches locked drive the wheel spindle to 5 % above each of the two limits, without a wheel | Power goes at once at 4,400 and at 17,600 rpm, at most 5 % more | tachometer |
| LA-6 | Speed sensors | Turn the wheel by hand through one turn and look at both lamps. Then take one sensor off while the wheel turns slowly | At least one sensor sees metal in every position. The cell stops with one sensor off | feeler gauge 1.2 mm |
| LA-7 | Cover of the small wheel | Try to put the cover of the small wheel over the large one. Then give a job for the small wheel without its cover | The cover does not fit. No start above the low limit without the cover | none |
| LA-8 | Strength of the housing | A competent person looks at the calculation and the finished housing. New wheels pass the ring test | Signed. Without a signature no wheel turns | none |
| LA-9 | Trays | Give a job for steel with the tray for aluminium, a job for aluminium with the tray for steel, then no tray. Then shut the coolant | No start with the wrong tray or without one. No grinding without coolant | none |
| LA-10 | Test finger | Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |
| LA-11 | Coolant at wheel and tools | Both pumps of the wheel on, a jug of 1 litre under its nozzle, take the time. The same with the tool pump, with one cup under each of its two jets. Then look where the two jets land with the hatch shut | Wheel: 1 litre in 26 s or less, that is 2.27 l/min. If it takes longer, slow the pass over the ways down as the read-me says. Tools: each cup gets 0.68 l/min or more, the first jet meets the tip of a turning tool, the second one the drill 4 mm in front of its sleeve | stop watch, jug, two cups |
| P21 | Build our own linear unit | Again with a unit from the cell: Put the unit together from the parts list and note the time. Measure how parallel the two ways are and how far each wheel runs out. Measure the preload with a scale at each wheel, cold and at 45 °C. Load the carriage with 100 N at its edge and measure how far it moves. Compare all of it with a bought KK60 | Ways parallel within 0.003 mm, wheels within 0.008 mm, at least 15 N of preload left warm and cold, carriage moves less than 0.05 mm, less than 90 minutes to put together | see planning/trials.csv |
| P22 | Look for burnt steel after grinding | Again with a screw from the cell: Grind the thread of a screw into a hardened bar with the passes of the process list. Cut the bar through a thread, polish and etch it, and measure the hardness from the edge to the middle. Do it again with passes that are twice as deep | No dark or white layer at the bottom of the thread. The hardness there is at most 3 HRC below the middle | see planning/trials.csv |

## Gauge cell

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| GA-1 | Stop | Press the stop button of the cell while its axes move. Then press a stop button of the line. Then open a door of the line | Axes stop at once. K41 and K42 drop 1.5 s later, at most 0.3 s more. No start without the blue button | stop watch, lamp |
| GA-2 | One contactor alone | Take K41 out of action by hand and stop the cell. The same with K42 | The cell stops with the other one. It does not start again until both work | voltmeter |
| GA-3 | Lock of the hatches | Pull one wire of each lock channel. Switch the mains off while the hatch is locked. Ask for the hatch and take the time until the lock opens | The cell stops with each wire. The lock stays shut without mains. It opens 10 s after the contactors, not sooner, and only while the button is held | stop watch, lamp |
| GA-4 | Spring contacts of the four hatches | Hold the board of each hatch in front of the springs of the next one. Lay foil over all six springs. Open each hatch alone | The cell does not start with a wrong board or with foil. It stops with each hatch | foil, multimeter |
| GA-5 | Run-down of cone and brush | Highest speed, then take the power away. Five times | Both stand in less than 10 s, before the lock can open | stop watch, reflecting tape |
| GA-6 | Cassettes and suction | Give a job for steel with the cassette for aluminium and the other way round, then no cassette. Then switch the suction off | No start with the wrong cassette or without one. Cutter and brush stop without suction | none |
| GA-7 | Test finger | Try every gap of the closed cell with a jointed test finger and a hand | No moving part and no live part is reached | test finger 12 x 80 mm |
| GA-8 | Springs of the hatches | Measure how far a free tip stands out of the front | 2.5 to 3.5 mm | depth gauge |
| GA-9 | Stop of the cutter | Lay 120 g and then 215 g on the ring of the cone. Measure its height over the tool plate | 120 g do not press it down, 215 g do. Height 87.1 to 87.5 mm | two weights, height gauge |
| P24 | Measure one ring 25 times | Again in the cell: Build the probe and clamp it to a milling machine or a good linear stage with a glass scale. Set it with the ring of 25 mm. Then measure the ring of 16 mm 25 times with eight touches each, and let the stage go away and come back between them. Do it again after an hour, and while somebody taps on the table | Twice the spread of the 25 results is at most 2 µm, their mean is within 1 µm of the certificate, and after an hour the mean has moved by less than 1 µm | see planning/trials.csv |
| P25 | Break edges with cone and ring | Again in the cell: Set the cone 3 mm above its ring. Move each plate along it by hand against a straight guide, 2.7 mm beside the middle of the cone, with 20 mm/s for aluminium and 8 mm/s for steel. Measure the chamfer at ten places. Press two pads with 125 N on a plate and pull with a scale until it slides, dry and with a trace of oil. Go on with one cone until the edge gets rough | Every chamfer is 0.1 to 0.5 mm wide and has no burr. The plate does not slide below 44 N for each pad. One cone lasts for 600 m of edge | see planning/trials.csv |

## Cells cabinet

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| CC-1 | The line stops the cells | Open a door of the line, press a stop button of the line, let the line run again | All four cells stop each time. They stay off until the line may run | stop watch, lamp |
| CC-2 | A cell does not stop the line | Press the stop button of each cell while the line runs without parts. Read the plate at each button | All four cells stop, the line goes on. Every plate says so | none |
| CC-3 | What stays live | Press the stop of the line and of the cells. Measure at the places with the label "live with the stop pressed" and at the feed of this cabinet | Every place that is still live has its label and a cover | voltmeter |
| CC-4 | Current at full load | Line and all four cells at work, laser onto its block, all heaters on. Measure the three phases for 15 minutes | No phase above the breaker of the building, limit in Electrician/mains.csv | three current clamps |
| CC-5 | Warmth inside | Doors shut, new mats, two hours at work. Then cover the grille of one fan with a card for an hour | At most 6.5 °C warmer than the hall, and the page of the gauge cell knows the same within 1.5 °C. With the card it warns within an hour | two thermometers |
| CC-6 | The two contacts of the line do not agree | Take one of the two wires from the line off | The cells stop after 8 s at the latest and stay off until the supply was switched off and on | stop watch, lamp |

## Frame

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| FR-1 | Slab under the feet | Chalk the outline of Plan/floor.pdf on the slab. Read its height at every foot with the line laser, before the first hole | At most 10 mm between the highest and the lowest foot. No joint or edge of the slab within 60 mm of an anchor | line laser, ruler |
| FR-2 | Beams, diagonals, uprights | Line laser at the ends of each deck beam, steel tape over both diagonals, spirit level at each upright | Tops of all beams within 2 mm, 1 mm between neighbours. Diagonals within 3 mm of each other. Uprights 2 mm over their height | line laser, steel tape, spirit level |
| FR-3 | Shelves and sills | Machine level along and across each shelf, then on each sill of the floor | Shelves within 1 mm per m. Sills 0.5 mm per m, their tops 95 mm above the slab | precision level, ruler |
| FR-4 | Anchors | Torque every anchor, and ten of them again after a day | 20 Nm for M8 and 45 Nm for M10, or what their maker says. None turns further after the day | torque wrench 10 to 60 Nm |
| FR-5 | Plates over the joints | Go through Frame/splices.csv by number | Every plate is there with all its screws at 3.8 Nm, M6 at 6.5 Nm, and no head stands out | torque wrench 2 to 12 Nm |
| FR-6 | Floor of the aisle and steps | Pull at each clip of the grating. Two people walk from end to end, then lean on the railing | No sheet rocks or moves, no gap above 25 mm, the gate at the east end falls shut by itself | ruler |
| FR-7 | Signature for frame and slab | An engineer for structures reads the calculation, the thickness of the slab and the approval of the anchors | Signed before the first machine goes in | none |
| FR-8 | Again under load | FR-2, FR-3 and ten anchors when all machines stand in the line, and once more after four weeks | The same limits. Write both values beside the first ones | line laser, precision level, torque wrench 10 to 60 Nm |

## Workshop

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| WS-1 | Each machine tool | Emergency stop, guard, brake of the spindle. Then one test part | All three work. The part measures as drawn | calliper, micrometer |
| WS-2 | Milling programs | A machinist reads five programs, runs each without metal, then the smallest part | Reviewed and signed (F04) | none |
| WS-3 | Level of the used mills | Precision level on the table, both ways | Within 0.02 mm per m | precision level |
| WS-4 | Welds | Test pieces bent until they break, trial T16. Then look at every seam against the drawing | T16 has passed. Seams as on the sheet, level C of ISO 5817 and ISO 10042 | weld gauge |
| WS-5 | Dust | Look at vacuum cleaners and bins | One of each for aluminium and one for steel, with labels | none |
| WS-6 | Printer | Press the test button of the smoke alarm over the printer. Hold smoke at its suction | The alarm sounds and is heard at the desk, the smoke goes into the suction | smoke stick |

## Handling

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| TL-1 | Lifting gear | Read the mark of crane, slings and eye bolts | Each may carry at least twice the heaviest load of its list | none |
| TL-2 | First lift of each heavy part | Lift it 50 mm, wait one minute, look | It hangs level and nothing gives way | none |
| TL-3 | Boxes | Look at straps, blocked axes and the weight on each box | As in Handover/Lifting.md | none |
| TR-1 | Instruction | Each person shows what the training list asks for | Name and signature in Handover/training.csv | none |

## Calibrator N22, on a bench

| No | What | How | Passes if | Tool |
|---|---|---|---|---|
| N22-1 | Supplies | Measure 48 V and 24 V before the motors are plugged in. Check that neither can go above 60 V | Within 5 %. Both supplies say SELV on their plate | multimeter |
| N22-2 | Lid | A person who may judge safety circuits looks at the circuit of the lid and at trial S8 | Signed. Without a signature N22 does not press | none |
| S1 | Scale against gauge blocks | Dial gauge of 1 um on the sled against a fixed block, then blocks of 10, 20 and 50 mm between them. Compare the scale five times each | Scale within 3 um over 10 mm and within 6 um over 50 mm | see Modules/N22/trials.csv |
| S2 | Small cell with weights | Turn the cell post over on a bench or hang the weight below the beam. 1, 2, 3 and 5 kg, up and down, three times | Within 3.5 g at every weight | see Modules/N22/trials.csv |
| S3 | Large cell against the small one and against its certificate | Both cells one after the other on the same force button of 44 N. Then the values of the certificate into the registers 0x0600 to 0x0606 | Both within 0.6 N of each other at 40 N | see Modules/N22/trials.csv |
| S4 | Heights of the three tips | Gauge block of 20 mm on the nest. Lower each tip in steps of 0.02 mm until a sheet of paper of 0.1 mm sticks. Put the height into geometry.csv | Three tries within 0.05 mm | see Modules/N22/trials.csv |
| S5 | The motor cannot break the large cell | With a steel block on the nest instead of a sensor: press at 0.2, 0.3 and 0.4 A until the motor stops and read the force. Draw the line to 1.0 A | Below 1,177 N at 1.0 A | see Modules/N22/trials.csv |
| S6 | The same sensor ten times | One sensor of each kind: calibrate it, take it out, lay it in again and read the check, ten times | Spread below a fifth of the error that recipes.csv allows | see Modules/N22/trials.csv |
| S7 | Our sensor beside the bought one | One bought and one own sensor on the same place of the line for a week, both recorded | Differences below the error that recipes.csv allows | see Modules/N22/trials.csv |
| S8 | Lid and its relays | Open the lid while the press moves, 20 times. Then take the wire off one relay | Motors without current at once each time. With one wire off the next start is refused | see Modules/N22/trials.csv |
| S9 | Two light gates that serve as references | Eight senders: run each once as G1 S. It is refused, because nothing looks at it yet, but its table stays and from then on it sends. Then screw one after another into the place of the lamp, lay one receiver into the nest, run it as G1 R and note the raw number of the lit point. The sender in the middle of the row stays. Then eight receivers below this lamp in the same way: the middle one is run as G1 ref and goes into the place of the eye | The middle one lies within 10 % of the mean of both beside it. Afterwards a good sender passes, and one behind a grey film of half the light does not | see Modules/N22/trials.csv |
