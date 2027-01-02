# For a build partner

Made by `python tools/partner.py`. Change [planning/gates.csv](../planning/gates.csv) or the script and not this page.

**Everything here is designed, calculated and simulated. Nothing has been built, bought or measured, and nobody has signed anything.** This page says what v1 is, what you get, what you may start when, and who closes each concern that is still open.

## What v1 is

- **In:** 32 kinds of machines in one frame, the four cells for motors, milling, turning with grinding, and measuring, their cabinets, the guard, the control program, and the workshop to build it all. The list is [design/FirstLine](../design/FirstLine/README.md).
- **Out:** 20 places that wait and 6 options ([first_line.csv](../planning/first_line.csv), [options](options.md)), the long mill, the axis cell and the tray lift. Their folders are in this repository too. Do not quote or build from them.
- **The first product** is the small board SB8. Other products need options.

## How to contract it

We do not advise a fixed price for the whole today. A first paid step can be fixed now. It answers what no file can answer.

| Step | What it holds | Ends at gate |
|---|---|---|
| 1 | Quotes for every line, review of drawings and papers by the people who will sign, the trials on the bench, corrections, a frozen revision | A and B |
| 2 | Workshop, frame and guard, power cabinet with the safety controller, then the cells one after another: motor cell, mill cell, lathe cell, gauge cell | C and D |
| 3 | Parts of the line, machines, cabinets, wiring | E |
| 4 | First moves, safety validation, first products, acceptance, papers, training | F |

Frame and guard come before the first cell. The cells stand in the frame, and no cell may run while the guard is open or somebody is inside ([F261](../planning/findings.csv)).

Order and make parts only from the newest folder that `tools/package.py` has made. START_HERE.md in it names its version: write that into every order. A set of drawings counts when the person named in step 1 has signed its row in DRAWINGS.csv. After a change there is a new folder, and its CHANGED.csv says which drawings, lists and models differ from the last one.

## The gates

| Gate | When | What has to be true | Open concerns |
|---|---|---|---:|
| A | Before anybody orders in quantity | The scope is frozen, the shops have answered, the people who sign have read the papers | 18 |
| B | Before the parts of a cell are ordered | The trials of that cell on the bench have passed | 19 |
| C | Before a cell gets power | Safety circuit, laser box, wheel guard and dust plan are signed by people who may judge them | 25 |
| D | Before a cell makes parts of the line | The cell has shown on real parts what the calculation promises | 52 |
| E | Before the line gets power | The electrician has measured, and every line of the validation plan for power and motion is signed | 18 |
| F | Before the handover | The line has made real products, and each machine has passed its test sheet | 23 |

The cells have open points of their own, each with a gate too: `open_points.csv` in the `build` folder of [Motors](../design/Motors/build/open_points.csv), [Mill](../design/Mill/build/open_points.csv), [Lathe](../design/Lathe/build/open_points.csv) and [Gauge](../design/Gauge/build/open_points.csv).

## Where to find what

| You want to | Start here |
|---|---|
| Quote | [order.csv](../design/FirstLine/order.csv), [letters and lists for each shop](../design/FirstLine/Papers/Quotes/Letter.md), [every made part](../design/FirstLine/Making/parts.csv) |
| Plan the work | [the steps from an empty hall to a running line](../design/FirstLine/README.md), [the tasks before the clock](../design/FirstLine/Plan/before.csv), [the line day by day](../design/FirstLine/Plan/line.csv) |
| Make parts | [frame](../design/FirstLine/Making/frame_cuts.csv), [cut list](../design/FirstLine/Making/cut_list.csv), [printed parts](../design/FirstLine/Papers/Printing.md), metal for our own [linear units](../design/FirstLine/Making/units_cut.csv), [parts that a shop hardens](../design/Parts/harden.csv), and the `build` folder of each cell |
| Prove that it is safe | [risk assessment](../design/FirstLine/Papers/Risk_assessment.md), [hazards to sign](../design/FirstLine/Papers/Hazards_to_sign.md), [validation plan](../design/FirstLine/Papers/Validation_plan.md), [electrician](../design/FirstLine/Papers/Electrician/README.md) |
| Test the machines | [test sheets](../design/FirstLine/Papers/Tests/README.md) |
| Hand it over | [when it counts as finished](../design/FirstLine/Papers/Finished.md), [papers that have to exist](../design/FirstLine/Papers/Handover/Documents.md), [operating](../design/FirstLine/Papers/Handover/Operating.md), [maintenance](../design/FirstLine/Papers/Handover/Maintenance.md), [lifting](../design/FirstLine/Papers/Handover/Lifting.md) |

## Which file is right when two differ

1. The signed drawing: sizes, depths, fits, threads, finish.
2. The solid model of the part: shape. A printed part has no sheet, so there its model is the drawing. `python design/src/partmodels.py FOLDER` makes a STEP file for each made part. They are not in git.
3. The lists in [design/FirstLine](../design/FirstLine/README.md): what, how many, from whom, in which order.
4. All other lists in `design`. They describe the study of the whole line with 56 machines.

Tell us about every difference. A blank, a route or a milling program in our lists is a proposal: choose your own.

## What it costs

All sums are calculated in US$ without tax. The limit of 150,000 that other pages name is for the first row only.

| What | US$ | From |
|---|---:|---|
| Parts and material of line and cells, with freight, spares and reserve | 144,151 | first list, [order.csv](../design/FirstLine/order.csv) |
| Workshop: used mills, saw, welder, bench lathe, lifting and measuring tools | 71,895 | same list, group workshop-buy. It stays usable afterwards |
| Pieces for the trials, first fill of materials | 4,068 | same list |
| People before the clock: trials, cells, motors, cabinets, 3,546 hours | 166,555 | [before.csv](../design/FirstLine/Plan/before.csv), hours are assumed |
| People on the clock, 4 of them | 126,414 | [crews.csv](../design/FirstLine/Plan/crews.csv) |
| Consultant, electrician, checking of drawings, buying, first start of the programs | 31,671 | cost_lines.csv, mostly guesses |
| Hall of 350 m2 for 8 months | 40,073 | cost_lines.csv has 3 months, the plan needs more |
| Cooling of 20 kW, if the hall has none | 9,548 | cost_lines.csv, unit from a shop, the work is a guess |
| Electricity, waste, small works in the hall | 4,526 | cost_lines.csv |
| **Together** | **598,901** | without your profit, tax and insurance |

- 132 of 1,873 lines have no shop yet and need a quote. 371 lines rest on a guessed price, together US$10,148.
- Aluminium is priced as an import of 3 t. Bought in Australia it costs US$9,800 to 21,000 more ([F176](../planning/findings.csv)).
- The third used mill is not on the list. It is the way back if the mill cell fails trial P17, P18 or P31.

## How long it takes

By calculation the work before the clock takes 33 weeks from the first trial, and the line then stands in 24.7 days in 19 of 20 simulated runs with 4 people. The dates in [order_dates.csv](../design/FirstLine/order_dates.csv) start on 2027-01-26. If you start later, all of them move.

## What only people can settle

- **Signatures:** a laser safety officer, a licensed electrician, a person who may judge machine safety, a person for the wheel guard and the dust, an engineer for frame and anchors.
- **Milling programs:** ours are held back until a machinist has read them ([F04](../planning/findings.csv)). Write your own from the solid models, or ask for them for a review.
- **Law:** which rules of your country apply, what has to be registered, and which declarations the owner needs. We name kinds of papers and no laws.
- **The hall:** floor, mains, cooling, way out for fumes, access for a truck. The hall may have at most 28 °C in the mean of a day (the residual current breakers take 35 °C in the mean, and the air in their cabinet is warmer than the hall) and at most 32 °C in its hottest hour (above it the program lets the line stand still), calculated at full work with full filter mats in the cells cabinet and the cabinet of the mill cell, the closest to their limits; with new mats 29 and 33 °C. An insulated hall of 350 m2 needs about 20 kW of cooling, by calculation: 35 °C outside in the hottest hour, sun on a light roof, line and all cells at work. It keeps the hall cool enough up to 36 °C outside, and up to 46 °C while the four cells rest. Where it gets hotter the line stands still in those hours, or the cooling has to be larger: take the hottest days of the place. A closed, insulated room of 11.3 x 6.8 m and 3.5 m high round the line inside a hall needs 11 kW. A lower ceiling does not clear the guard. A hall of bare sheet steel would need 56 kW: insulate its roof first, or do not choose it. Heat of the workshop (compressor, used mills, welder) is not in these numbers. The cooling takes about a third of them from the mains, on a circuit of its own.

## Every concern that is still open

The number leads to [findings.csv](../planning/findings.csv), which says what the problem is and when it counts as closed.

### Gate A: before anybody orders in quantity

| Finding | Concern | Closed by | If it does not work |
|---|---|---|---|
| F09 | No cut list and no facing of the raw blocks | partner | the partner chooses his own blanks from the solid models |
| F13 | No inspection plan | machinist | the partner's own inspection plan, with the fits of ours |
| F26 | No cabinet drawings and incomplete circuit diagrams | electrician | the cabinet builder draws them again from our wire lists |
| F56 | Hazards are not checked by a competent person | safety person | none: the reading comes first, because a remark can still change the design |
| F105 | The room gets too hot without cooling | owner | the cells rest in turn: 3.6 kW less at once |
| F111 | The planned line costs more than its price limit | owner | the owner accepts what the quotes add up to |
| F125 | The step drive D4 has no vendor ID of its own | owner | bought drives, or D4 stays with the owner who had it made |
| F139 | No shop had the vacuum sensors for the rail boards | buyer | bought sensor heads |
| F158 | Some parts have slots that no cutter of ours reaches | buyer | another shop with a wire, or a person files the corner |
| F159 | Own mills cost more than the used mills they replace | owner | three used mills and no mill cell |
| F174 | The first line has no order lists, circuits or cabinets of its own | partner | the partner asks, the owner answers from the lists |
| F176 | The limit only holds with aluminium imported by the tonne | owner | Australian metal, US$9,800 to 21,000 more |
| F178 | The cells cost more than planned since their parts have prices of shops | owner | leave out the cell that is too dear and buy its parts |
| F201 | Bearings of screws and shafts were held only in words | partner | bought screws with ends from the maker |
| F220 | The used mill that the mill cell saves does not cover its price | owner | the third used mill and no mill cell |
| F288 | With real parts the plan stands over the limit of US$150,000 | buyer | leave parts out, in the order of planning/price_plan.csv |
| F309 | Nobody knows what is behind the door of the bought cabinet of the motor cell | buyer | ask the maker for its drawing, and cut only then |
| F313 | Several kinds of parts in the cabinets have no known limit of temperature | buyer | count 40 degrees for them |

### Gate B: before the parts of a cell are ordered

| Finding | Concern | Closed by | If it does not work |
|---|---|---|---|
| F47 | Gearboxes that do not fit the motors | buyer | gearbox with an adapter plate from the maker of the motor |
| F106 | No motor of the motor cell has been built | technician | bought motors, `changes.csv` names each |
| F109 | The plan assumes that a laser made for welding cuts our sheet, and its maker has not confirmed it | owner | the dearer laser source, or a shop cuts the sheet |
| F114 | The clamps of the mill pallets are only calculated | technician | more clamps on each pallet, or slim blanks in a vice |
| F126 | Some parts of our own boards have no figure for the oven | board maker | bought drives and rail blocks |
| F134 | Some parts of the sensors have no figure for the oven | board maker | bought sensors |
| F146 | Our own linear unit rests on assumptions | technician | bought linear units |
| F150 | The accuracy of the gauge cell is only calculated | technician | people measure what is finer than 20 um |
| F165 | Nobody has made the new pallets and clamps of the mill | technician | pallets with bought clamps |
| F179 | Nobody has seen the front and the body of the cheaper gearbox | buyer | the gearbox of the older list, about US$16 more each |
| F187 | The probe is drawn, but its glue, arms and first push are assumptions | technician | people measure |
| F195 | Nobody has pulled a wire with the new settings of the wire brake | technician | slower winding with less pull |
| F206 | Nobody has tried the wire brake of the motor cell | technician | another brake, the arm takes both |
| F217 | No tool holder has been held against our spindles | partner | bought spindle with its own holders |
| F218 | Both mills pull the tool holder out sideways across its clip | technician | arms of the clip thinner or of another plastic |
| F271 | Nobody could build the cabinets of the first line from the files | electrician | the cabinet builder draws them again from our wire lists |
| F297 | The bed of the mill cell could not be cast from our papers | machinist | scrape the seats, or a steel plate ground by a workshop |
| F337 | Some small actuators of the cells are asked for more than they can do | technician | a bought actuator with the stroke of that place |
| F347 | A lever of the motor cell went through a cable that bends beside it | technician | tie the cable down where design/Cables names its place |

### Gate C: before a cell gets power

| Finding | Concern | Closed by | If it does not work |
|---|---|---|---|
| F107 | Nobody has judged the laser box of the motor cell | laser safety officer | a shop cuts the sheet for the motors |
| F108 | The parts of the motor cell had no drawings and no place in the electrical plan | electrician and safety person | none: the cell stays without power |
| F112 | Fine aluminium dust and sparks in the mill cell | safety person | only aluminium or only steel in the mill cell |
| F113 | The hatch and the housing of the mill cell are not in the safety circuit | safety person | none: the cell stays without power |
| F115 | The parts of the mill cell had no drawings and no place in the electrical plan | electrician and safety person | none: the cell stays without power |
| F128 | Somebody has to judge the lid of N22 before it runs on a bench | safety person | bought sensors with their own certificates |
| F144 | The grinding wheel of the lathe cell can burst, and its hatch is not in the safety circuit | safety person | a shop grinds shafts and ways |
| F145 | Aluminium chips, steel dust and water must not meet in the lathe cell | safety person | only one metal in the cell until it is signed |
| F147 | The lathe cell and the linear unit had no drawings, wiring or control program | electrician and safety person | none: the cell stays without power |
| F148 | Nobody has approved the interlock of the gauge cell | safety person | people break the edges and measure |
| F149 | Aluminium dust and steel dust in the gauge cell | safety person | only one metal in the cell until it is signed |
| F151 | The gauge cell had no drawings, wiring or control program | electrician and safety person | none: the cell stays without power |
| F180 | Motor cell and mill cell stand still together when the one air pump fails | technician | a pump of its own for the mill cell, about US$590 |
| F196 | Nobody has tried with a test finger what a hand reaches in the four cells | safety person | a cover more, before the cell gets power |
| F199 | The leak test of our own motors passed a motor that was never tested | technician | a person measures each motor |
| F210 | The spark of two coils and nine brakes would wear their contacts | electrician | a contactor between relay and coil |
| F260 | The grinding wheel of the motor cell has no lock and its run-down is not measured | technician and safety consultant | a bought cover round the wheel, or a shop grinds the rotors |
| F268 | The cells cabinet had no feed in the power cabinet | electrician | the electrician changes breaker or cable before the cells get power |
| F272 | The main breaker of 50 A protected nothing behind it | electrician | the electrician picks another breaker and thicker wire |
| F273 | The batteries of the control supply had no fuse of their own | electrician | the electrician picks another fuse |
| F302 | The program counted a home switch that goes off as if it went on | technician | bend the lever so that it comes on where the list says |
| F306 | The motor cell has to run before it can make the fans of its own cabinets | technician | a bought filter fan of 120 mm: it fits the same opening |
| F329 | The lists of the gauge cell must be proved again | technician | python design/Gauge/src/jobs.py --procs 6, then --lists |
| F339 | A person could reach in beside a stator of 200 C that cools | safety person | a guard round the block |
| F394 | Nothing held the shelves, the floor of the aisle and the sills of the frame together | technician and engineer for structures | more plates, or the joint is welded |

### Gate D: before a cell makes parts of the line

| Finding | Concern | Closed by | If it does not work |
|---|---|---|---|
| F03 | Fits are never machined to size | machinist | measure every bore of the first block and ream it to size |
| F04 | Milling programs hold the block on too little metal | machinist | the partner writes his own milling programs from the solid models |
| F34 | Step drive settings do not match the only manual found | technician | bought drives CL57E for all axes |
| F35 | The step drive itself is uncertain | technician | bought drives CL57E for all axes |
| F46 | Not all USB cameras can stream at once | technician | a second hub and a second port |
| F68 | No guide from the first power-up to the first job | technician | the author of the programs is there for the first start |
| F110 | Some motors come inside bought appliances | technician | bought fans and pumps |
| F116 | Prices, stiffness and damping of the mill cell rest on assumptions | technician | the third used mill, US$10,373 with freight and work |
| F119 | Fan wheels and the own spindle turn faster than anything we have tested | safety person | bought spindle and bought fans |
| F121 | The own spindle rests on assumptions | technician | bought spindle of 2.2 kW, about US$1,600, on a feed of its own |
| F122 | One axis has less torque in reserve than we want, and nobody has tried the press motor | technician | press motor one size larger |
| F123 | A short right at the motor plug can kill the step drive D4 | technician | an ohmmeter at every motor plug, plugs only without 48 V |
| F124 | The programs of our own boards have never run on a chip | technician | the bought drive and the bought rail blocks |
| F131 | Nobody has measured a sensor of our own | technician | bought sensors |
| F173 | Nobody has tried on a bench that the brake of a hanging axis stays shut without its encoder | technician | bought drive on every hanging axis |
| F184 | Hatches that nobody could reach | technician | move the step in the bay |
| F188 | 58 bearing pockets were milled 0.05 mm deeper than their drawings | machinist | shim under the cover |
| F208 | The time to change the cutters of the mill cell is an estimate | machinist | the times of the first week go into the plan |
| F209 | Two new cutters of the same length can stand in each other's place | machinist | a mark in colour at each cutter |
| F213 | Nobody has measured the computer of the line | technician | a faster computer |
| F214 | The strongest check has not judged the new milling programs of the mill cell | machinist | a machinist reads each program and runs it above the metal first |
| F215 | Nobody has tried to face off the thicker blanks | machinist | blanks of the right thickness from the shop |
| F216 | Nobody has measured how well the probe of the mill cell finds a blank | technician | a person touches off each blank |
| F222 | An axis could count as home beside its home mark | technician | a person looks at every axis before the first home run |
| F225 | Nobody could give the cells their work | technician | one cell works at a time |
| F280 | Nobody could order or make the parts of our own motors | technician | buy that kind of motor, FirstLine/changes.csv names each |
| F281 | The maker of a load cell in the motor cell needs 36 weeks | technician | buy the button for 25 lbf (110 N), which shops have: it goes into the same seat and winds seven of ten kinds of motor |
| F284 | The motor cell presses the rotor of a step motor in one piece | technician | buy the 42 and 57 mm motors |
| F285 | No motor stands on the join table of the motor cell with its shaft down | technician | a person drives the four screws |
| F286 | Nothing centres stator and rotor on the grinding table of the motor cell | machinist | a workshop grinds the rotors between centres |
| F287 | The six pins of the test station meet no plug | technician | a person plugs the test lead in by hand |
| F289 | The brake of the M42B and M57B is only calculated | technician | buy the motors with brake |
| F290 | The hours for making our own motors were much too low | technician | a second person at the bench, or bought motors for the last machines |
| F291 | Epoxy powder covers rims and screw holes of the stator | technician | scrape the rims by hand |
| F294 | Nobody has measured the leak of a vacuum machine | technician | turn the pump faster, or the bought pump: it fits the same holes |
| F315 | The torque test of the motor cell could not judge the small motors | technician | measure each motor with lever and weights |
| F316 | The wanted voltage of a motor at its test is only calculated | technician | measure each motor with lever and weights |
| F317 | A force button that always shows zero is not noticed by the torque test | technician | a weight on the button before each shift |
| F318 | Nobody tests the torque of the actuators A15 and A15L in the cell | technician | push each one on a scale |
| F320 | The stator comes from the oven with 200 C and is ground at once | technician | lay it on the plate for an hour |
| F326 | A hot stator could wait in the press or in the oven until the grinding table was free | technician | a person takes the stack out with the hook |
| F327 | The grinding table of the motor cell is busy for 94 % of the time | technician | a workshop grinds the first rotors and stators |
| F330 | The drive boards of our own small motors exist only on paper | electrician | the bought actuators, pumps and gear motors: they fit the same holes |
| F331 | The encoder board of our own motors exists only on paper | electrician | bought motors with encoder |
| F333 | The force of the small actuators hangs on the grease of their screw | technician | the bought actuator at the places that push hard |
| F340 | The days of the motor cell do not count that the whole cell comes to rest for each person | technician | the first motors are bought |
| F341 | The first set of motors of a new cell takes longer than one line may take | technician | start the clock later, or buy the kinds of which the line needs one or two |
| F342 | The motor cell needs somebody near it day and night | owner | one shift only, with the longer time that design/Motors/README.md names |
| F343 | The cutter for the end of the wire has no lever | technician | a person cuts the end with pliers |
| F344 | The fingers of the motor cell held the hot plug by PTFE | technician | a rubber sleeve on the plug |
| F345 | The test of the control program said all fine after one of nine jobs | partner | python design/Control/test_cells.py Motors must name nine jobs |
| F346 | The hand of the motor cell could put a rotor on a stator that still lay in the port | technician | a person looks into the port before each small motor |

### Gate E: before the line gets power

| Finding | Concern | Closed by | If it does not work |
|---|---|---|---|
| F25 | Power supplies and feeds are not protected at their source | electrician | the electrician changes breaker or wire before power is on |
| F27 | Motor groups overload their supply and breaker | technician | spread the group over a second supply |
| F28 | Safety controller without circuit or program | safety person | none: no power on the motors without it |
| F30 | Heater cut-outs had the wrong rating | technician | none: the heater stays unplugged |
| F54 | No plan for fumes, static charge and paste storage | safety person | none: oven and solder bench stay off |
| F55 | Stiffness of the whole frame is unknown | technician | braces in the frame, or the precise machine on a foot of its own |
| F98 | Nothing burns the energy that the lift gives back | technician | larger braking resistor |
| F102 | The lift was too weak when its worm gear runs badly | technician | the lift carries half the load until its gear is changed |
| F132 | The light gate G1 stops the machine in strong light | technician | deeper hoods or bought light gates |
| F140 | A hanging axis on our step drive D4 can fall when it is switched on | technician | bought drive on every hanging axis |
| F141 | Nobody has measured how soft the belts are that our step drive learns | technician | bought drive on the soft belt |
| F182 | The door to the aisle opened against its own steps | safety person | a bought step with railing |
| F189 | A late round of the program stopped sound machines | technician | a second computer for the cameras |
| F190 | Nobody has pulled a cable of the drives on the real line | technician | none: the way back of the ring is changed until it passes |
| F264 | Nobody has said how the printed parts are printed | technician | a print shop makes the holders from the solid models |
| F307 | Nobody notices when a fan of a big cabinet stands | electrician | look at the thermometer of each cabinet once a shift |
| F308 | Nobody has measured the air of our own fans and filters | electrician | a bought filter fan of 120 mm: it fits the same opening |
| F358 | Nothing held the ends of some belts, one of them on the lift of N01 | technician | the lift stays empty and N03, N07 and H-Polymer run at half speed until their belts have passed |

### Gate F: before the handover

| Finding | Concern | Closed by | If it does not work |
|---|---|---|---|
| F15 | Slides that may stick | technician | spring or longer guide on the slide that sticks, trial T7 |
| F18 | Paste printer has no stencil and cannot align | technician | boards with paste printed by a board house |
| F20 | No offset between camera and tool can be entered | technician | teach each offset by hand with a pin gauge |
| F33 | Monitoring sensors have no place in the machines | technician | the sensor stays out and a person looks once a shift |
| F38 | Placing machine has no vacuum | technician | larger vacuum pump or other nozzle |
| F39 | Oven program is too short to solder | technician | a recipe that oven --search finds with the measured values |
| F40 | Saw and lathe turn in quarter steps while they feed | technician | slower feed |
| F42 | Screwdriver has no torque control | technician | a person tightens with the torque screwdriver |
| F43 | Lead maker does not check its crimps | technician | bought leads with crimps |
| F45 | Insulation test at 5 V proves little | technician | bought insulation tester of 100 V |
| F97 | The solder would never have melted | technician | another paste or a slower belt |
| F104 | Nobody knows yet whether the oven is even enough | technician | a baffle or a second fan |
| F117 | Nobody has measured how loud the mill cell is and how much it shakes the floor | safety person | the mill cell runs when nobody is beside it and the paste printer rests |
| F130 | Our distance sensor T1 reads a new surface up to 56 µm wrong | technician | bought sensors HG-C1030 |
| F232 | 284 screws at 154 joints have room for a short hand key only | technician | a flat ratchet with a torque setting, or the hand key and a mark on each of these screws |
| F241 | Nobody could change the filament of the printer, and its tube had no way to the head | technician | a bought dry box on the bench |
| F242 | The printer had no way for the plastic to its nozzle, and its hot block sat in nylon | technician | a bought complete print head on the same carriage |
| F274 | A backup of the line left out its signatures and its speed | technician | the files are copied by hand |
| F312 | In a warm hall the line stops although fans and mats are good | owner | a cooling unit on the door of the power cabinet, or cool the hall |
| F314 | Nobody knows how fast the filter mats fill | technician | change them each month |
| F335 | The length error of a label adds up over the roll | technician | the light gate finds the gap of each label |
| F338 | Bending wears the thin tape of the hoists | technician | a new tape each year with the filters |
| F399 | The first product could not be tested where it was made | technician | a person measures the pads with a multimeter and a drawing |

Not in v1, so nobody has to close them now: F120, F127, F129, F135, F153, F154, F155, F156, F157, F160, F161, F162, F163, F169, F170, F172, F207, F211, F212, F221, F240, F295, F310, F328, F348, F362, F353, F391.
