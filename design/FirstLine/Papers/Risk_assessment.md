# Risk assessment of the first line, draft for the consultant

Made by `python design/src/first_papers.py`. Do not edit. For the 33 places that work, the four cells, their cabinet, the calibrator N22 and the workshop. The whole line of 56 machines has [its own draft](../../Papers/Risk_assessment.md).

Method: ISO 12100, needed performance level by the risk graph of ISO 13849-1. Made from the design data. **Not reviewed, not signed. A competent person must check, complete and sign it before anybody works on the line.**

- 139 hazards: Crushing 39, Falling axis 17, Cutting or stabbing 11, Part drops 9, Magnet 5, Light 5, Lifting 5, Fumes or skin contact 4, Electric shock 4, Fire and metal dust 4, Burn 3, Fire 3, Burst wheel or rotor 3, Unexpected start 2, Thrown cutter or part 2, Reaching into a turning spindle 2, Somebody is locked in 1, Reaching over or through the guard 1, Noise 1, Fume at the solder and glue bench 1, Static charge 1, Door does not open 1, Laser light 1, Compressed air 1, Oil mist 1, Wrong wheel at high speed 1, Hatch opens in a power cut 1, Reaching through a gap 1, People inside the guard while a cell runs 1, Press stays closed 1, Parts fly 1, Machine tools 1, Forklift and heavy machines 1, Welding 1, Glue and paint 1, Printer 1, Load falls or tips 1. All in [hazards.csv](hazards.csv), as sheets for signature in [Hazards_to_sign.md](Hazards_to_sign.md).
- Risk that is left by our own judgement: 87 low, 43 medium, 9 unknown until measured. **"Unknown until measured" means: do not switch on before the named test has passed.**
- 48 need performance level d. A level that we have calculated is no proof.
- People enter the line for changing material and tools, cleaning and repair. They reach into a cell only through its hatches. Setting with an open door is not intended. If you want it, it needs an enabling switch and reduced speed, which are **not** designed.

## First: what could be far worse than we think

| No | Where | Hazard | How it can happen | What nobody knows | Test | Finding |
|---|---|---|---|---|---|---|
| 89 | Motors | Laser light | Fibre laser at 1080 nm. The source can give 800 W, the program holds it at 300 W. The beam or its reflection leaves the box at a seam, the leaf, the scrap drawer, the roof or the cable gland. Or somebody opens the box while it cuts. It blinds at once | Calculated: about 0.05 mW outside, 1.95 mW are the limit of class 1. Nobody has measured. Nobody knows yet how long light can come out after the mains are cut. The front of the scrap drawer is held by two screws and no switch sees it | MO-3 MO-4 MO-5 | F107 |
| 90 | Motors | Fire | The laser cuts steel sheet with a varnish that glues. Hot scrap falls into the drawer, smoke goes into the filter box | Nobody has judged the filter box for hot particles. The smoke alarms of the line are planned over oven, printer, cabinet and packing: put one over the cells | MO-9 V9 |  |
| 94 | Motors | Burst wheel or rotor | The small grinding wheel or a fast rotor breaks and throws pieces. The wheel may still turn when a door of the line opens | This wheel has no lock of its own and its run-down has not been measured. Nobody has calculated the walls for a broken wheel | MO-7 | F119 F260 |
| 99 | Mill | Thrown cutter or part | A cutter breaks or a blank comes loose while the spindle turns with up to 24,000 rpm, 21,000 with our own spindle | The strength of housing and window against a broken cutter is only calculated. Dents and friction of the clamps are assumptions | MI-5 P16 P18 | F113 F114 |
| 101 | Mill | Burst wheel or rotor | The fan wheel of the suction or the rotor of our own spindle breaks | Nobody has calculated whether the fan housing of 2 mm steel holds the pieces | P19 P20 | F119 F121 |
| 102 | Mill | Fire and metal dust | Fine aluminium dust with sparks or rust of steel burns very hot. Water makes it worse | Somebody who may judge it has to look at bin, filter and hose. Dust left from the other metal | MI-6 | F112 |
| 107 | Lathe | Burst wheel or rotor | The grinding wheel of 150 mm breaks at 30 m/s and throws pieces | The wall takes 4 times the energy by a textbook formula. That is no proof. Nobody has tested it | LA-5 LA-6 LA-8 | F144 |
| 110 | Lathe | Fire and metal dust | Wet aluminium chips give off hydrogen. Mixed with steel dust they burn very hot | Nobody has judged it. No sensor looks for hydrogen | LA-9 | F145 |
| 116 | Gauge | Fire and metal dust | Dust of aluminium and steel meets in filter, hose or brush. A brush on steel can throw a spark | Nothing cleans hose and nozzles between the metals. Nobody has judged the filter | GA-6 | F149 |

## Findings that belong to these hazards

| Finding | What | How bad | State |
|---|---|---|---|
| F04 | Milling programs hold the block on too little metal | danger | proof |
| F107 | Nobody has judged the laser box of the motor cell | danger | proof |
| F112 | Fine aluminium dust and sparks in the mill cell | danger | proof |
| F113 | The hatch and the housing of the mill cell are not in the safety circuit | danger | proof |
| F114 | The clamps of the mill pallets are only calculated | danger | proof |
| F119 | Fan wheels and the own spindle turn faster than anything we have tested | danger | open |
| F121 | The own spindle rests on assumptions | degrades | open |
| F144 | The grinding wheel of the lathe cell can burst, and its hatch is not in the safety circuit | danger | proof |
| F145 | Aluminium chips, steel dust and water must not meet in the lathe cell | danger | proof |
| F148 | Nobody has approved the interlock of the gauge cell | danger | proof |
| F149 | Aluminium dust and steel dust in the gauge cell | danger | proof |
| F180 | Motor cell and mill cell stand still together when the one air pump fails | degrades | open |
| F196 | Nobody has tried with a test finger what a hand reaches in the four cells | danger | proof |
| F260 | The grinding wheel of the motor cell has no lock and its run-down is not measured | danger | open |
| F261 | The plan let the cells run before frame and guard stood | danger | fixed |

## The hazards that need level d

| No | Where | Hazard | How it can happen | Measure | Test |
|---|---|---|---|---|---|
| 1 | A-Datum-press | Crushing | 3 driven axes. Strongest Z3: up to 854 N. Most energy 0.1 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 4 | A-Lead-comb | Falling axis | Z3 carries 5.9 kg. Brake 0.4 Nm for 0.092 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 7 | A-Service-holder | Cutting or stabbing | floating bit | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 8 | C-Board-production | Crushing | 3 driven axes. Strongest Z3: up to 279 N. Most energy 0.2 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 10 | C-Board-production | Cutting or stabbing | Blade | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 12 | C-Passive-scanner | Crushing | 7 driven axes. Strongest Z2: up to 670 N. Most energy 0.2 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 14 | C-Passive-scanner | Cutting or stabbing | BladeL, BladeR | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 17 | E-Harness | Falling axis | Z3 carries 5.1 kg. Brake 0.4 Nm for 0.08 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 21 | H-Form-press | Crushing | 4 driven axes. Strongest Z2: up to 1272 N. Most energy 0.1 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 30 | H-Stock-saw | Cutting or stabbing | Slitting blade | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 37 | N01 | Falling axis | Z6 carries 60.0 kg. Brake 1.5 Nm for 1.249 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 38 | N01 | Cutting or stabbing | blade body | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 42 | N03 | Cutting or stabbing | airKnife | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 44 | N04 | Crushing | 7 driven axes. Strongest Z7: up to 673 N. Most energy 0.0 J, longest stopping way 113 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 49 | N07 | Cutting or stabbing | guillotine, shear drive, vacuum scorer | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 50 | N08 | Crushing | 6 driven axes. Strongest Y3: up to 272 N. Most energy 0.2 J, longest stopping way 119 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 53 | N09 | Crushing | 4 driven axes. Strongest Z3: up to 232 N. Most energy 0.2 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 54 | N09 | Falling axis | Z3 carries 8.2 kg. Brake 0.4 Nm for 0.161 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 55 | N09 | Cutting or stabbing | BladeL, BladeR | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 57 | N10 | Crushing | 7 driven axes. Strongest Z6: up to 353 N. Most energy 0.1 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 66 | N14 | Crushing | 3 driven axes. Strongest X1: up to 276 N. Most energy 0.3 J, longest stopping way 140 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 69 | N16 | Crushing | 8 driven axes. Strongest Y3: up to 500 N. Most energy 0.8 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 70 | N16 | Falling axis | Z6 carries 7.7 kg. Brake 0.4 Nm for 0.152 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 74 | N18 | Crushing | 7 driven axes. Strongest Z4: up to 431 N. Most energy 0.9 J, longest stopping way 130 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 75 | N18 | Falling axis | Z4 carries 6.5 kg. Brake 0.4 Nm for 0.05 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 80 | Whole line | Electric shock | 230 V in the power cabinet and at the 48 V supplies, the servo drives and the heaters. Everything else 48 V or less | Residual current devices 30 mA for every 230 V circuit, every metal frame earthed, cabinets locked, work only by a licensed electrician | E1 E2 E3 E4 E5 E6 E7 E8 |
| 81 | Whole line | Somebody is locked in | A second person starts the line while the first is inside | Everybody who goes in hangs an own padlock into the hasp of the door switch, so its tongue cannot enter. Reset button outside each door, horn 5 s before power comes, open button and escape release inside at every door | V4 |
| 88 | Control | Unexpected start | Program or bus fault while somebody works at a machine | The program cannot close the contactors: only the safety controller can. Bus watchdog stops every drive in 0.1 s | V1 V3 |
| 89 | Motors | Laser light | Fibre laser at 1080 nm. The source can give 800 W, the program holds it at 300 W. The beam or its reflection leaves the box at a seam, the leaf, the scrap drawer, the roof or the cable gland. Or somebody opens the box while it cuts. It blinds at once | Steel box with a light trap at every opening. Switches with two inputs at leaf, cover and scrap drawer cut the mains of the source over two contactors, without a delay. The enable input of the source is not trusted. An isolator with a lock keeps the source off until a laser safety officer has signed | MO-3 MO-4 MO-5 |
| 93 | Motors | Crushing | The press closes with 2.6 kN, the joining head pushes with about 510 N, a hand on a rail runs along the cell | The front is only reached from the bay of the lift, with a door of the line open and the main switch locked. An open door stops the cell. The spring of each brake holds the axes up without current | MO-1 MO-2 V3 |
| 94 | Motors | Burst wheel or rotor | The small grinding wheel or a fast rotor breaks and throws pieces. The wheel may still turn when a door of the line opens | Fast rotors are first run too fast in a closed steel box (trial P19). Wheel behind the walls of the cell. The doors of the line open 17 s after the contactors | MO-7 |
| 99 | Mill | Thrown cutter or part | A cutter breaks or a blank comes loose while the spindle turns with up to 24,000 rpm, 21,000 with our own spindle | Housing all round, hatches locked while it turns. Each clamp pushes with 4,000 N, twice as strong as the hardest cut. The probe finds each blank first. Trials P16 and P35 | MI-5 P16 P18 |
| 100 | Mill | Reaching into a turning spindle | Somebody opens a hatch while the spindle runs down | Each hatch has a lock that a spring holds shut. It can open 50 s after both contactors have dropped, twice the calculated run-down. Two contactors in series, each watched | MI-1 MI-2 MI-3 MI-4 |
| 101 | Mill | Burst wheel or rotor | The fan wheel of the suction or the rotor of our own spindle breaks | Trial P19 runs the fan and trial P20 the spindle too fast in a closed steel box before one goes into the cell. Until both have passed bought ones are used | P19 P20 |
| 102 | Mill | Fire and metal dust | Fine aluminium dust with sparks or rust of steel burns very hot. Water makes it worse | Aluminium and steel never on one pallet. A bin for each metal, and the cell does not start with the wrong one. No cut without suction. Class D extinguisher for burning metal at the cell, no water | MI-6 |
| 107 | Lathe | Burst wheel or rotor | The grinding wheel of 150 mm breaks at 30 m/s and throws pieces | Two sensors watch the speed: over 4,400 rpm the power goes at once. Ring test of each new wheel before it is put on. Housing of steel, hatches locked | LA-5 LA-6 LA-8 |
| 108 | Lathe | Wrong wheel at high speed | The limit of 17,600 rpm for the small wheel is free while the large one sits on the spindle | The high limit counts only while both contacts of the switch at the cover of the small wheel are closed. This cover must not fit over the large wheel | LA-7 |
| 109 | Lathe | Reaching into a turning spindle | Somebody opens a hatch while wheel or work still turn. Hair or a sleeve is caught | Hatches with a lock that a spring holds shut. They can open 60 s after the contactors, and only when both sensors of the wheel see standstill | LA-1 LA-2 LA-3 LA-4 |
| 110 | Lathe | Fire and metal dust | Wet aluminium chips give off hydrogen. Mixed with steel dust they burn very hot | A tray and a coolant for each metal. A code tells the control which tray is in, and it does not start with the wrong one. Lid of the tray open while it stands outside | LA-9 |
| 116 | Gauge | Fire and metal dust | Dust of aluminium and steel meets in filter, hose or brush. A brush on steel can throw a spark | A cassette and a brush for each metal. A pin tells the control which cassette is in, and it does not start with the wrong one or without suction | GA-6 |
| 118 | Cells cabinet | Electric shock | 230 V for the four cells. The feed branches off in front of the contactors of the line, so a stop of the line leaves it live | Breaker of its own in the power cabinet, residual devices 30 mA, doors with a key, label with the breaker that makes it dead. Work only by a licensed electrician | E1 E2 E3 E4 E5 E6 CC-3 |
| 122 | Cells cabinet | Reaching through a gap | People stand beside the cells of the line while they run and put a finger into a gap | Every gap was tried on the computer with a test finger and a hand, 657 ways. Openings for cables are closed with foam | MI-9 LA-10 GA-7 MO-10 |
| 123 | Cells cabinet | People inside the guard while a cell runs | Machines are put into the line while the cells make parts. Somebody works beside the open front of the motor cell, or a panel of the guard is off | An open door of the line stops all four cells. Before a panel comes off or somebody goes inside, the main switch of the cells is off and has the padlock of each person. The plan counts these hours as lost for the cells | CC-1 V3 V6 |
| 124 | N22 | Crushing | A finger below the ball of the press: 981 N and more, 33 mm of way at 2 mm/s. A sensor is changed every few minutes | Lid with two guard switches. Each works a relay with forced contacts, both relays cut the 48 V of the motors. The program reads both relays and starts only after both have opened and closed again. The screw of the press holds by itself, so nothing falls | N22-2 S8 |
| 130 | Workshop | Thrown cutter or part | A blank flies out of the vice of a used mill because it is held on too little metal | The milling programs are held back until a machinist has reviewed them. First run without metal. Guard shut, nobody in line with the vice | WS-1 WS-2 |
| 131 | Workshop | Machine tools | Used mills, used band saw, new bench lathe: hair, gloves or a sleeve caught, chips thrown | Buy only with guard, emergency stop and brake working. Test before first use. No gloves at a turning spindle. Instruction signed by each person | WS-1 TR-1 |
| 132 | Workshop | Forklift and heavy machines | Used mills of up to 6 t are unloaded and placed, a hired forklift drives in the hall | A firm for heavy loads does it. Only people with a licence drive the forklift. Nobody else in the hall while it moves | WS-3 |
| 133 | Workshop | Welding | Light, fumes, burns, shock. Aluminium TIG, about 320 m of seam | Curtain, extraction, helmet, dry gloves. By a trained welder. Test pieces broken before the first seam that carries a load | WS-4 |

## Safety functions that exist

Line: [Electrical/safety.csv](../../Electrical/safety.csv), [Electrical/Safety/settings.md](../../Electrical/Safety/settings.md). Cells: [Electrical/Cells/settings.md](../../Electrical/Cells/settings.md) and [faults of Motors](../../Motors/electrical/faults.csv), [faults of Mill](../../Mill/electrical/faults.csv), [faults of Lathe](../../Lathe/electrical/faults.csv), [faults of Gauge](../../Gauge/electrical/faults.csv).

## Questions only a person can answer

1. A stop of the line stops the cells, a stop of the cells does not stop the line. Is that acceptable for your work?
2. Do cleaning or fault finding need moves with an open door or hatch?
3. Four places have one lock for each hatch and no second switch, or boards without approval (F113, F144, F148). Do you accept them, and with which condition?
4. Who is the laser safety officer, and who may judge metal dust?
5. Which rules of your state apply to the plant, the air tank and the used workshop machines?
6. Who gets a padlock, and who instructs new people?
