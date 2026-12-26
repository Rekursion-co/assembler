# Decision log

Newest first. Change a decision with a new line and never by editing an old one.

| Date | Decision | Why | Revisit when |
|---|---|---|---|
| 2026-12-26 | After the motors, the Assembler makes its own milled parts. A mill cell stands in the free floor bay in the north-east | Milling is the largest work that still needs machines from outside, and every other part begins with it. In the simulation the cell makes 72 % of the milled pieces and takes the place of one of three used mills | Trials P16 to P18. Until they pass, the plan keeps three used mills |
| 2026-12-26 | The mill cell is light and takes thin layers, day and night | A stiff mill weighs tonnes and does not fit under the shelf. The safe depth of every cutter is calculated against chatter | Trial P17 |
| 2026-12-26 | The Assembler gets a cell that makes all of its motors. It stands on the free shelf in the north-east, so no second machine is needed | It fits: 1.6 m of shelf and the floor below. In the simulation one set of 295 motors takes 11 days | Trial P15. Until it passes, motors are bought (finding F106) |
| 2026-12-26 | Motor cores are thin sheets, cut by laser and bonded. They are not printed in metal | Printed steel lets eddy currents flow. In a 0.25 kg core at 1,000 rpm that costs 43 W with slits and 286 W without, against 8 W for sheet | A printer lays insulated layers below 0.4 mm |
| 2026-12-26 | A laser and not a punch | A punch needs a new die for each of eight motors and about 60 kN. The laser cuts any shape and lets us change a motor in a table | Trial P12 |
| 2026-12-25 | Checks, models and simulated physics are written in Rust. The control program and its tests stay in Python, and so do checks that need FreeCAD | One program, fast enough to try thousands of cases. A copy of the control program in another language would test the copy. The old design checks move over one group at a time | All design checks are ported |
| 2026-12-25 | The real control program drives the simulated factory, and the physics share no code with the design | Two halves by the same author agreed too easily before (finding F34) | A second person writes one of them |
| 2026-12-25 | Oven with 750 W, cut-out at 300 °C, solder window of the data sheet of Indium5.1ATR | 600 W and 280 °C were too little for most ovens that are possible (finding F97) | Trial P02, or another paste is bought |
| 2026-12-25 | In a power cut the suction cups may let go | Light pieces behind locked doors. A valve that holds without power needs a battery for the pumps too, because the tank lasts only seconds (finding F101) | A cup carries more than one kilogram |
| 2026-12-25 | Servos may give 130 % of their rated torque for a short time | The lift needs it if its worm gear runs badly (finding F102) | Trial T6 |
| 2026-12-25 | One value in twenty may be unlucky: this is the reserve that every motor and the oven must have | A fixed safety factor hides which value is unknown | Trials have measured the values |
| 2026-12-25 | After an emergency stop a person looks at each axis and confirms its place before anything moves. The machine does not start again by itself | A stop that a person caused must never end by itself (ISO 13850, ISO 14118), and an axis may have been pushed while the power was off. Tested on 52 machines | Encoders that keep their place without power, and a proof that each axis may search its mark from everywhere |
| 2026-12-25 | The door locks are the gate box with an escape release inside. The current for the solenoid runs alone in a screened cable | A person who is locked in must get out without key, tool or power. The lock has one common zero, so it can only be switched on one side | Test V3 or V7 fails, or the maker says that the release needs power |
| 2026-12-25 | The control program does not run real machines until 20 signatures are entered | A warning in a text stops nobody. The lock is a reminder and not a protection: whoever wants to can remove it | All danger findings are closed |
| 2026-12-24 | The motor plate is also the bearing cap, and the pulley of a bought unit gets its own short shaft | Fewer parts, and every screw can be reached. The old parts could not be bolted together | Findings F01, F75 |
| 2026-12-24 | Small gearheads with a 42 mm motor, never faster than 1,900 rpm | They fit the motor. The maker allows 2,000 rpm | Finding F47, model motion.gearhead_speed |
| 2026-12-24 | Metal comes sawn to size, 6 mm thicker where the block needs it | The milling programs start from that block. The saw of the line itself is not ready yet | Finding F09 |
| 2026-12-24 | The real machine takes only its proper job. All other lists are faults that the study plays through, for the computer | Some of them stop with a piece in the air (finding F71) | A second real job exists, for example another tray width |
| 2026-12-24 | After a job a machine goes home the shortest way, and spindles do not turn back | The exact reverse undid the work (finding F41) | |
| 2026-12-24 | A table says when each magnet and valve holds its piece. The drawing is only used to check it | A guess from the drawing was wrong at five machines | |
| 2026-12-24 | An electronic relay sets the heat. The two contactors only stop it | Contactors wear out in weeks when they switch every two seconds | The first oven has run for a month |
| 2026-12-24 | Belts, rolls and reels count from zero at every step | They slip, so a running total means nothing | A feed gets a sensor on the wire or belt |
| 2026-12-24 | The main contactors switch 230 V only | The brakes and switched loads can draw 75 A at 24 V, too much for contactors of this size | An electrician finds a better way |
| 2026-12-24 | Blade fuses for the 24 V feeds, all in the power cabinet | A 480 W supply gives 21 A at most. That opens a blade fuse in seconds, a slow glass fuse in minutes | A short circuit test on the first supply |
| 2026-12-24 | Earth leakage protection of 30 mA on every 230 V circuit, at most five supplies on each device | Protects people, and the supplies leak 2 mA each | The servo drives leak more than assumed |
| 2026-12-24 | Materials for products are priced apart from the machine | They are used up. The limit of US$162,075 is for the parts of one line | |
| 2026-12-24 | A job that was stopped on the way waits for a person, whatever the reason | A step motor cannot know whether somebody pushed it while the power was off | Drives keep their logic power during a stop (finding F24) |
| 2026-12-24 | This repository is the working copy. Build30, 31 and 32 are frozen | One place for changes | |
| 2026-12-24 | Milling programs are held back | Finding F04: blocks held on 6 mm or less | F04 is closed |
| 2026-12-24 | Models never import design code | Three versions passed their own checks and had serious faults | |
| 2026-12-24 | No single score for the factory. One evidence level per machine | An average hides the machine that stops the line | |
| 2026-12-24 | First three machines: N07, N11, H-Polymer | Bench-sized, useful alone, easy to measure | Stage 2 results |
| 2026-12-24 | Parts for one line at most US$162,075, without tools, workshop and work | Set by the owner, first as 250,000 Australian dollars | |
| 2026-12-24 | All totals are in US dollars, converted at one rate, 1 USD = 1.5425 Australian dollars | More people can compare them. The rate of the day of an order will differ | design/inputs/prices.csv, design/src/money.py |
| 2026-12-23 | Closed-loop step motors on 4-axis bus drives instead of servo motors | Price. Position is lost at each power cut and found again at a switch | Trial T01, findings F24, F34, F35 |
| 2026-12-23 | 51 hobby-size actuators with guides made here | Price. Slow and good to 0.25 mm | Trial T07, finding F51 |
| 2026-12-23 | One 5 MP USB camera type | Price and one program | Trial T13, finding F46 |
| 2026-12-23 | One line is built in under 30 days | Set by the owner. The clock starts when all parts are on the floor | |
| 2026-12-23 | Outside mills, lathe, saws and a hoist for the first line | Its own machines are too small for its own parts | Self-build B01 to B05 |
| 2026-12-24 | Order lines come from one table with rules, not from the part lists by hand | A new part without a rule or a page turns the check red | design/inputs/buy_as.csv, design/src/buying.py |
| 2026-12-24 | Laser sensors HG-C1030-P are bought from stock of a marketplace seller, all eight at once | 251 USD against 361 to 545 at dealers, and the maker needs 12 to 22 weeks. The first is tested against gauge blocks (T12) | design/inputs/prices.csv, design/inputs/suppliers.csv |
| 2026-12-24 | The second step drive has two axes, two replace one | Its manual lists all objects the program needs, and it drives the brake by itself | design/Papers/Step_drive.md |
| 2026-12-24 | The first product is the sensor board SB8 | One board with two kinds of small parts, one kind of lead, one printed part and one kind of screw. It carries only 24 V, and the next Assembler can use it | design/Product/SB8, design/src/product.py |
| 2026-12-24 | Trays are carried by a person between machines, and the person confirms each hand-over | The crane N01 moves only 240 mm to each side, and most seats have no sensor for the tray | design/inputs/line.csv, design/Control/line.py |
| 2026-12-24 | N11 leaves the last turn to a person with a torque screwdriver | The motor cannot measure 0.5 Nm. A torque screwdriver of 6 % can | design/Papers/Hand_steps_SB8.md, step TQ1 |
| 2026-12-24 | Crimps are checked by pull and height, the press force is not recorded | The motor shows too little, and pull and height find a bad crimp directly | design/Papers/Hand_steps_SB8.md, step CR1 |
| 2026-12-24 | Insulation is tested by hand with 250 V on every lead and every wiring | A safe automatic test would need a locked cover and a proven discharge | design/Papers/Insulation_test.md |
| 2026-12-24 | The paste height is measured with a fixed line pattern, lit only while the camera looks | The height follows from the shift of the lines. Dark before, so the pattern does not disturb the look at the marks | design/Control/actions.py |
| 2026-12-24 | The vacuum of N13 is switched by the machine and carried by a person | The frame gantry does not drive this tool | design/Control/actions.py, products.py |
| 2026-12-24 | Blocks of 12 blade fuses instead of single fuse terminals | Each has its own zero bar and lamps, and costs US$306 instead of US$801 | design/src/supply.py |
| 2026-12-24 | The door locks get power through two contacts of K3 on both sides of the coil and one mirror contact of K1 | The simulation found that one touching wire could open a lock while power was on | design/src/safetycircuit.py |
| 2026-12-24 | Smoke alarms and open buttons stop the line in the same way as an emergency stop | One relay (K6), one path to test | design/src/safetycircuit.py |
| 2026-12-24 | Everybody who goes in hangs an own padlock into the hasp of the door switch | It replaces the personal key: a key can stay in the switch, a padlock keeps the tongue out | design/src/papers.py, safety.py |
| 2026-12-24 | The lock relay K3 is a plain relay and is counted with low coverage | A guided one costs US$65 instead of US$10 and the function reaches its level without it | design/src/safety.py |
| 2026-12-24 | One extractor for fumes that blows outside, one for chips | The cloth bag of a shop extractor does not stop fumes. Chips and fumes in one bag can burn | design/inputs/fumes.csv, Papers/Fumes.md |
| 2026-12-24 | Solder bench and glue bench share the air by one damper | Both hoods at once need more air than the extractor gives | design/inputs/fumes.csv |
| 2026-12-24 | Welded parts of 6082-T6 are not stress relieved in an oven. They are rough cut, loosened, left for a night and then finished | An oven that relieves the stress takes away the T6 strength | Parts/weld_route.csv |
| 2026-12-24 | The metal to spare follows ISO 13920:1996 class A for lengths, 20 minutes for angles and class E for flatness, rounded up to 0.5 mm | The numbers of the lengths and the flatness are from memory. Compare them with a bought copy of the 2023 issue. Trial T16 measures the first part before it is milled | src/weldments.py |
| 2026-12-24 | Faces of a welded part that no tool reaches are set with shims | 41 faces stand behind another wall | data/weldments.csv |
| 2026-12-24 | Set screws of the drive rollers of N01 sit under the belt, sunk below the rubber | Beside the 22 mm belt there are only 3 mm of roller | src/feeds.py |
| 2026-12-24 | The shared frame may sway at 1.4 to 2.7 Hz. Precise machines are decoupled by their own base plate, not by a stiffer frame | 156 braces reach only 5.5 Hz, cost money and cross the machines. The sway costs 0.004 mm between tool and workpiece | design/src/framemodes.py, design/data/frame_sway.csv |
| 2026-12-24 | Bars taller than 400 mm are drilled at their ends through a jig, not on the mill | No mill in the price range holds a bar of 2.4 m upright | design/src/programs.py, design/Programs/by_hand.csv |
| 2026-12-24 | The second rail of a pair is tightened after the travel has run, then shimmed and glued | Screw holes allow 0.2 mm, the rails 0.01 mm | design/src/bracketsteps.py |
| 2026-12-24 | A spacer plate has clear holes. The thread is in the part behind it | Two threads in line lock before they clamp | design/src/fixings.py |
| 2026-12-24 | Each camera check has a named target in one table, and places, lenses and orders of the program come from it | The drawing, the program and the buying list had three different ideas of what a camera looks at | design/inputs/sights.csv |
| 2026-12-24 | The machine moves to a better place for nine looks and back the same way | A camera that sees everything from the working place would stand in the way of the tool | design/inputs/sights.csv, column at |
| 2026-12-24 | Camera offsets are taught with a test piece, not measured with an instrument | The tool itself shows where it works. Tilt, mounting and lens errors cancel | design/Control/aims.py, START.md chapter 6 |
| 2026-12-24 | N16 compares the mark of the board with a window in the stencil in the same picture | Window and openings come from the same laser cut, so no camera offset is needed | design/src/stencil.py |
| 2026-12-24 | Springs tension the stencil, not screws | 0.04 mm of stretch would already be the full tension. A spring of 40 N/mm is not sensitive to the fitter | design/src/stencil.py |
| 2026-12-24 | One open camera for each computer | Seven open cameras need more than one USB hub can carry | design/Control/camera.py |
| 2026-12-24 | Own rail and screw stage instead of the LX26 | Its motor end is known and tested, it costs about US$3,310 less for five units with the four small ones, and no other bought unit fits under the heads | design/data/stages.csv |
| 2026-12-24 | Only linear units of size 60 are bought | It is the only size with a filed sheet of the maker | design/Parts/kits.csv |
| 2026-12-24 | Hardened pinion of KHK with a shortened hub on ten drives | With its full hub it would hit something on six of the ten drives | design/inputs/pinions.csv, design/src/mechs.py |
| 2026-12-24 | Cables of moving groups run in free loops of spiral wrap with two clamps, no chain | A chain needs more room and money. Smallest bend 45 mm for motor cables and 30 mm for thin leads, 7.5 times the thickness (assumption) | design/src/cables.py, design/data/cable_loops.csv |
| 2026-12-24 | A monitoring duty uses a signal that exists wherever that signal really notices the failure | 74 of 88 duties need no part of their own. Fewer wires, 13 fewer input modules, nothing to adjust | design/inputs/watches.csv |
| 2026-12-24 | Five machines get a light sensor that looks at the part itself: H-Mill-drill, N01, N05, N09, N10 | No signal there sees the part. The drives report only their own place, and plain magnets have no switch | design/inputs/watches.csv |
| 2026-12-24 | The hole in the cover of the four fume boxes is the measuring orifice, 48 to 63 mm | 60 Pa at the planned air is enough for a cheap switch. No extra part in the hose | design/inputs/watches.csv, design/src/fumes.py |
| 2026-12-24 | Energy off is proved by the mirror contacts of the two main contactors, not by a switch on a spring or weight | The duty in the study is about electrical energy, and these machines have no spring or weight that stores any | design/inputs/watches.csv |
| 2026-12-24 | Parts that turn by 3 to 15 degrees are checked with their true angle, not as a full turn | The sheet in N10 bends by 10 degrees. As a full circle it filled the only place for the sensor | design/src/brackets.py, swept |
| 2026-12-24 | Seven people build one line, not six, and the shop has racks for 300 parts under way | All brackets, seams and drawings are counted now, and six people finished in only 98 of 100 runs under 30 days. Work is not part of the price limit | design/data/schedule_cases.csv |
