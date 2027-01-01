# Risk assessment, draft for the consultant

**For the whole line of 56 machines, the second line. The first line has its own papers in [FirstLine/Papers](../FirstLine/Papers/README.md): use those for the first build.**

Method: ISO 12100, needed performance level by the risk graph of ISO 13849-1. Made from the design data. **Not reviewed, not signed. A competent person must check, complete and sign it before anybody works on the line.**

- 144 hazards: Crushing 56, Falling axis 25, Cutting or stabbing 11, Part drops 11, Magnet 9, Light 7, Fumes or skin contact 5, Burn 5, Electric shock 1, Somebody is locked in 1, Fire 1, Reaching over or through the guard 1, Noise 1, Trolley runs into a person or tips 1, Lifting 1, Machine tools 1, Welding 1, Glue and dust 1, Fume at the solder and glue bench 1, Static charge 1, Door does not open 1, Unexpected start 1, Changing the filament 1. All in [hazards.csv](hazards.csv).
- 38 need performance level d. None needs e, because nobody enters while something can move.
- People enter for changing material and tools, cleaning and repair. Setting with the door open is not intended. If you want it, it needs an enabling switch and reduced speed, which are **not** designed.

## The hazards that need level d

| no | where | hazard | how_it_can_happen | measure | proof |
|---|---|---|---|---|---|
| 1 | A-Datum-press | Crushing | 3 driven axes. Strongest Z3: up to 854 N. Most energy 0.1 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 4 | A-Lead-comb | Falling axis | Z3 carries 5.9 kg. Brake 0.4 Nm for 0.092 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 9 | A-Service-holder | Cutting or stabbing | floating bit | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 10 | C-Board-production | Crushing | 3 driven axes. Strongest Z3: up to 279 N. Most energy 0.2 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 12 | C-Board-production | Cutting or stabbing | Blade | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 15 | C-Dry-pattern-bench | Cutting or stabbing | blade cartridge | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 20 | C-Passive-scanner | Crushing | 7 driven axes. Strongest Z2: up to 670 N. Most energy 0.2 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 22 | C-Passive-scanner | Cutting or stabbing | BladeL, BladeR | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 30 | E-Harness | Falling axis | Z3 carries 5.1 kg. Brake 0.4 Nm for 0.08 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 41 | E-Winder | Cutting or stabbing | Knife, Shear body | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 44 | H-Datum-fixture | Crushing | 2 driven axes. Strongest Z2: up to 199 N. Most energy 0.4 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 50 | H-Form-press | Crushing | 4 driven axes. Strongest Z2: up to 1272 N. Most energy 0.1 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 61 | H-Stock-saw | Cutting or stabbing | Slitting blade | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 63 | H-Turning | Cutting or stabbing | Blade clamp | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 70 | L-Recovery-bench | Crushing | 3 driven axes. Strongest Z3: up to 357 N. Most energy 0.2 J, longest stopping way 133 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 75 | N01 | Falling axis | Z6 carries 60.0 kg. Brake 1.5 Nm for 1.249 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 76 | N01 | Cutting or stabbing | blade body | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 80 | N03 | Cutting or stabbing | airKnife | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 82 | N04 | Crushing | 7 driven axes. Strongest Z7: up to 673 N. Most energy 0.0 J, longest stopping way 113 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 88 | N06 | Crushing | 4 driven axes. Strongest Z3: up to 273 N. Most energy 0.5 J, longest stopping way 149 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 91 | N07 | Cutting or stabbing | guillotine, shear drive, vacuum scorer | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 92 | N08 | Crushing | 6 driven axes. Strongest Y3: up to 272 N. Most energy 0.2 J, longest stopping way 119 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 95 | N09 | Crushing | 4 driven axes. Strongest Z3: up to 232 N. Most energy 0.2 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 96 | N09 | Falling axis | Z3 carries 8.2 kg. Brake 0.4 Nm for 0.161 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 97 | N09 | Cutting or stabbing | BladeL, BladeR | Edge covered when parked. Cut-resistant gloves for every change. Changed only with the own padlock in the door switch | V8 |
| 99 | N10 | Crushing | 7 driven axes. Strongest Z6: up to 353 N. Most energy 0.1 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 108 | N14 | Crushing | 3 driven axes. Strongest X1: up to 276 N. Most energy 0.3 J, longest stopping way 140 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 112 | N15 | Falling axis | Z4 carries 6.2 kg. Brake 0.4 Nm for 0.245 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 113 | N16 | Crushing | 8 driven axes. Strongest Y3: up to 500 N. Most energy 0.8 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 114 | N16 | Falling axis | Z6 carries 7.7 kg. Brake 0.4 Nm for 0.152 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 118 | N18 | Crushing | 7 driven axes. Strongest Z4: up to 431 N. Most energy 0.9 J, longest stopping way 130 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 119 | N18 | Falling axis | Z4 carries 6.5 kg. Brake 0.4 Nm for 0.05 Nm needed | Brake closes without current. Prop or lowest place before anybody reaches under it | V5 |
| 123 | S-Dry-exchange | Crushing | 3 driven axes. Strongest X1: up to 271 N. Most energy 0.1 J, longest stopping way 111 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 126 | S-Service-cassette | Crushing | 3 driven axes. Strongest Y2: up to 662 N. Most energy 0.5 J, longest stopping way 120 mm | Closed guard with three locked doors. No entry until the contactors have been open for 17 s | V1 V2 V3 |
| 130 | Whole line | Electric shock | 230 V in the power cabinet and at the 48 V supplies, the servo drives and the heaters. Everything else 48 V or less | Residual current devices 30 mA for every 230 V circuit, every metal frame earthed, cabinets locked, work only by a licensed electrician | E1 to E8 |
| 131 | Whole line | Somebody is locked in | A second person starts the line while the first is inside | Everybody who goes in hangs an own padlock into the hasp of the door switch, so its tongue cannot enter. Reset button outside each door, horn 5 s before power comes, open button and escape release inside at every door | V4 |
| 137 | Workshop | Machine tools | Used saws, mills and lathe | Buy only with guard, emergency stop and brake working. Test before first use. Instruction signed by each person | V8 |
| 143 | Control | Unexpected start | Program or bus fault while somebody works at a machine | The program cannot close the contactors: only the safety controller can. Bus watchdog stops every drive in 0.1 s | V1 V3 |

## Safety functions that exist

| function | applies_to | needed | result |
|---|---|---|---|
| Emergency stop | whole factory | PL d, below 1.0e-06 | meets PL d by calculation, not certified. Needs the listed parts, their published figures and a test of every contact each year |
| No start while a door is open | whole factory | PL d, below 1.0e-06 | meets PL d by calculation, not certified. Needs the listed parts, their published figures and a test of every contact each year |
| Door stays locked until nothing can move | whole factory | PL d, below 1.0e-06 | meets PL d by calculation, not certified. Needs the listed parts, their published figures and a test of every contact each year |
| Restart only from outside | whole factory | PL d, below 1.0e-06 | meets PL d by calculation, not certified. Needs the listed parts, their published figures and a test of every contact each year |
| Heater cannot overheat | N09 H-Polymer | PL c, below 3.0e-06 | two independent channels, planned for PL c. Not calculated: the makers of controller and limit relay have to give their failure figures |

## Questions only a person can answer

1. Is one stop zone for the whole line acceptable for your work?
2. Do cleaning or fault finding need moves with the door open?
3. Which state rules apply to registering the plant and to the used workshop machines?
4. Who gets a padlock, and who instructs new people?
