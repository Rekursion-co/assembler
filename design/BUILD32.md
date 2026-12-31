# Build32: the Assembler factory with parts for under US$162,075

> History. This is the report of the version that this repository started from, with links adjusted to the new folders. Reviews have since found [68 faults](../planning/findings.csv). Read the [scorecard](../evals/scorecards/build32.md) first.

Digital design, price and schedule only. **Nothing here has been built, measured, quoted or signed off.** Build31 is unchanged and stays as the fallback.

## Result

| USD without tax | Build31 | Build32 |
|---|---:|---:|
| **Parts, material, freight, spares, 20 % reserve** (no machine tools, workshop or labour) | 256,657 | **146,449** |
| Range of that figure | | 101,691 to 213,456 |
| Everything, with machine tools, workshop, people, rent | 619,160 | 534,851 |
| Build time with faults: median, 95 %, worst of 200 runs | 24.3 / 25.3 / 25.6 days | 26.6 / 27.5 / 28.3 days |

- **It is a middle estimate, not a quote.** 8 % of the parts money rests on my own figures, 64 % on published prices of close relatives and 28 % on published prices of the exact part. At the high end the US$162,075 limit is missed by US$51,382.
- **Not in the US$146,449:** the safety consultant and the licensed electrician (about US$12,100), rent and electricity (about US$15,724), cutters and shop supplies. These may have to be paid even if tools, workshop and your own time are free.
- The clock starts when all material and bought parts are on the floor, as before.
- **The 30 days need three used mills.** The third costs about US$10,400 plus tools and moving. It is in the line "Everything", not in the parts figure.
- **The days of Build31 are probably too low.** Its plan also allows ten minutes at the mill for each bracket. It has not been worked out again.

| Where it goes | USD |
|---|---:|
| Bought parts of the machines | 39,914 |
| Motors, control and wiring | 39,393 |
| Material and fasteners | 25,723 |
| Contract-made parts | 2,556 |
| Early delivery of trial parts | 972 |
| Freight, duty and spare parts | 13,482 |
| Reserve 20 % | 24,408 |
| **Total** | **146,449** |

Every line is in [cost_lines.csv](data/cost_lines.csv) with its source and basis.

## How it got cheaper

- Closed-loop step motors on 4-axis bus drives replace all but 5 of the 210 servo kits.
- Small linear moves use 51 hobby-size actuators. Their guides are made here from bar.
- 105 rotary heads, feeds, conveyors and presses are drawn as own units from standard bearings, belts and bar. Before, they were bought units or not drawn at all.
- One 5 MP USB camera type, low-cost distance sensors and 5 µm incremental scales.
- Steel tube and sheet in the frame where stiffness allows. Large blocks are welded or sawn from bar instead of milled from plate.
- Sensor holders are printed.

## What was relaxed

| What | Before | Now |
|---|---|---|
| Motors | Servo with absolute encoder | Closed-loop step motor. Finds its zero point after every power cut. Moves take about 5.6 % longer |
| Small actuators | Linear units | Hobby-size actuators with self-made guides. Slow, may run at most 20 % of the time, position good to 0.25 mm. Two of them press against a set screw where that is not enough |
| Distance sensors, scales, load cells | Known brands | Low-cost makers, not verified: 10 µm distance sensors, incremental 5 µm scales |
| Cameras | Industrial | 5 MP USB |
| Insulation test | 250 V by machine | 5 V by machine, samples by hand with a 250 V tester |
| E-Conversion winding truck | Driven to the machine | Pushed in by hand |
| Drives of E-Metrology and E-Rotary | Servo with brake | Direct step motors, one turn takes about 3 s. One lift motor instead of two |
| N16 turntable | 2° | 0.8° |
| N16 stencil | Wiped wet | Wiped dry, fleece changed by hand after 25 prints |
| N18 cart and pickup belts | Two motors, 210 mm | One motor, 157 mm |
| N20 chips | Bucket conveyor and arm | Suction |
| N07 crimping | Reel of terminals, 2.0 mm bare wire | Strips of up to 40 terminals, 2.4 mm, about 1.5 s slower per side |
| N08 tape | Driven | Pulled by the nozzle |
| N19 labels | Printed in the machine | Printed before on rolls of 50 |
| N13 clamps | Driven | Hand lever, 2 mm stroke |
| N01 fork load | Load cells | Strain gauges |
| Nutrunners and screwdriver | Faster | 160 rpm |
| Saw cut in H-Stock-saw | 2.0 mm | 1.6 mm |
| Conveyor motors | Safety factor 2 | Safety factor 1.5 |
| Frame | Aluminium, plywood only for packing | Partly steel, welded; plywood floor and guard |
| Joints | Screwed | Some small ones glued, including some on bought modules. 71 joints, lowest safety factor 2.5 against 5 MPa |
| Surface | All aluminium anodised | Only sliding parts |

As before, strength, clearances, number of machines, process forces, the 48-hour final run and the 30 days were not relaxed. The relaxations of Build31 still apply, see its README.

## Faults found and corrected in this version

Build31 passed its own checks and would still not have worked. New checks look at every joint, every screw path and every loose part. They found:

- **Three drives did not exist on paper:** the truck of E-Conversion, the cart of N18 and the wiper of N20. All rotary and feed drives lacked housings, and the wire applicator was never drawn.
- **Parts held by nothing:** a column of N08, the socket plate of C-Forge-verification, the suction cups of N03, the scale deck of N17, the N06 rotary.
- **Machines that could not move or work:** the belts of the N01 forks could not return, the hoist clamp of H-Polymer could not hold, the N08 head reached one feeder of eight, two parts that move against each other were screwed together in eight places.
- **Too weak:** the N07 crimp frames hung on M4 screws at 5 kN and now have tie rods. Several belts were overloaded, and conveyors were calculated for 60 N only.
- **Could not be assembled:** screws in lengths nobody sells, screw heads behind other parts, and groups of brackets that blocked each other. Now every one of 1,681 joints can be reached with a tool, in the listed order.
- **Wrong screws:** many M3 screws were up to 4 mm longer than the thread they go into. Every bracket screw now has a checked stock length.
- **Holes where none can be drilled:** 123 joints put new holes into the hardened rails and carriages of bought linear modules. They now use the maker's holes, or glue where no hole can be reached.
- **Gear motors screwed in from the side:** the gearheads have no threads there. Steel band clamps hold them now, and a strap holds one.
- **Guides that could guide nothing:** ten bought rails and carriages were drawn inside closed printed holders. Five were not needed and are gone, three are plain made blocks now. The rest are open rails on bars, with carriages, in A-Regrip-cradle, S-Service-cassette and S-Reference-witness.
- **Holes in the wrong place on bought parts:** the study had put its own screw pattern on the crane rails, carriages, gearbox, racks, feed axis, suction cups and roller tables. They now have the pattern from the maker's data sheet. Where the maker states none, the hole is marked from the delivered part.
- **Not drawn at all:** the two-stage boom of N17 (rails, middle slide, belts, motor), the flange of the second lift brake of N01, the guide of the first lift stage of N03, and the nuts and shafts of the N12 jacks.
- **Wrong milling programs:** a rounding error in the outline program lost the shape of six parts.
- **Missing on drawings:** 1,089 screw holes for brackets, and the milling programs for the parts of the new slides, units and holders.
- **Brackets on the wrong thing:** 84 of 590 were screwed to bought devices or plastic.
- **On no list at all:** eight steel slide pieces were taken for halves of bought guides, so they were neither ordered nor drawn. The tool carriage and the holder of the parting insert in H-Turning were missing too. All have drawings now.
- **Missing in the assembly order:** the magnet arm of E-Storage. Its two magnets were only glued and are screwed now.
- **In the way of a neighbour:** a lift actuator of N20 stood in the path of a motor of N06, and an actuator of A-Regrip-cradle in a panel of the frame. Both have a new place.
- **Flat bracket on a round bar:** in H-Turning and H-Polymer three brackets touched a round part along a line only. The three parts are square now.
- **Wrong times in the program:** moves back to the start were timed as if they were already there, so slow actuators ran into the time limit.
- **Schedule too short:** it allowed ten minutes at the mill for each bracket and had no welding (about 140 hours) and no guard. With the real hours and two mills the build would have taken 31 days and more. The milling programs are three times as fast now, and a third used mill is planned.
- **Missing in the price:** stencil wiper, saw blade, spring plungers of A-Lead-comb, ten vacuum sensors.

## Under 30 days

Without faults the plan takes 22.7 days. With random breakdowns, scrap, bad deliveries and retests it takes 26.6 days, and 28.3 days in the worst of 200 runs.

| Case | Median | 95 % | Worst | Under 30 days |
|---|---:|---:|---:|---:|
| Plan with breakdowns, scrap, bad deliveries and retests | 26.6 | 27.5 | 28.3 | 100% |
| **Every part carried alone** | 30.5 | 31.4 | 31.5 | 28% |
| **Edges all by hand** | 34.5 | 35.7 | 35.9 | 0% |
| One saw for everything | 28.8 | 30.6 | 30.7 | 95% |
| Plates sawn here | 27.3 | 27.7 | 27.7 | 100% |
| Every part of the 32 alike cassettes inspected | 26.8 | 28.3 | 29.6 | 100% |
| Bench tests watched by a person all the time | 28.8 | 29.4 | 29.7 | 100% |
| Inspection takes twice as long | 28.3 | 29.4 | 29.5 | 100% |
| **Two mills instead of three** | 30.9 | 32.4 | 32.4 | 0% |
| **One mill** | 50.7 | 52.3 | 52.3 | 0% |
| Tests take half as long again | 27.6 | 28.5 | 28.6 | 100% |
| **Tests take twice as long** | 30.5 | 31.3 | 31.4 | 32% |
| Every second machine fails its first test | 27.6 | 28.5 | 28.7 | 100% |
| **One technician fewer** | 29.7 | 30.4 | 30.5 | 85% |
| One test bench fewer | 26.6 | 27.7 | 28.7 | 100% |
| **Workshop runs 16 h a day** | 34.6 | 35.8 | 36.5 | 0% |
| Breakdowns twice as often | 27.8 | 29.5 | 29.7 | 100% |
| Scrap 8%, bad deliveries 5% | 26.8 | 28.3 | 28.5 | 100% |
| **Replacement parts take 10 days** | 28.6 | 34.7 | 39.5 | 85% |

Bold cases break the limit in more than 5 % of the runs. Milling time comes from the programs, welding time from [weld_time.csv](data/weld_time.csv). Hours of handwork, cutting speeds, fault rates and the share of work a person must attend are assumptions, listed in [schedule.py](src/schedule.py), [outlines.py](src/outlines.py) and [weldtime.py](src/weldtime.py).

## What is in the folder

| | 56 machines | Shared frame |
|---|---:|---:|
| Items | 2,039 (1,332 made, 668 bought) | 827 (817 made, 10 bought) |
| Drawings | 1,324 | 817 |
| Screws | 4,819 | 3,557 |
| Lowest screw safety factor | 2.0 | 2.2 |

- [Units](Units): drives, heads and feeds made here. [Slides](Slides): guides of the small actuators. [Stages](Stages): brackets, rails and belts. [Holders](Holders): sensor holders.
- [Programs](Programs/index.csv): 2,617 drilling programs. [Outlines](Outlines): 3,649 milling programs for shapes. All were read back by a second program and compared with the drawings.
- [Control](Control): control program, drivers, safety and camera checks, tested on simulated hardware. On simulated hardware every sound machine passed the bench test, and every machine with one built-in fault was noticed. It has not yet touched a real drive.
- [Papers](Papers/README.md): risk assessment, validation plan, electrician's papers, quote requests and trial sheets, ready for the people who must decide or sign.

## Checks

`bash verify.sh` runs 39 checks. All pass on the files as they are now. They cover collisions, strength, loose parts, screw access, screw lengths, bought guides and their hole patterns, wiring, motion, the control program, drivers, bench test and milling programs. They prove that the design files agree with each other. They do not prove that a built machine works.

## What a person still has to do

- **Sign:** drawings of the lift, brakes, frame and guards; the risk assessment; the electrical connection. Nothing here is signed.
- **Try on real parts:** the low-cost sensors and small actuators, crimping, stripping, bonding and glue joints. If one fails, a dearer part replaces it and the price rises.
- **Confirm before ordering:** body length of the 16 Ncm motor (23.5 mm assumed), length of the AB60 gearbox (95 mm assumed), price of the small actuator (taken from a similar make at US$75.95), vacuum and load cell modules' register numbers. Mark from the delivered part, because the maker states no hole pattern: gearheads, the brake and the screw jacks. Also measure the shaft ends of the jacks before the rod between them is cut.
- **Teach:** the camera checks with pictures of real parts.
- **Measure:** stiffness, accuracy, noise on the cables, guards and stops on the built line.

## First steps

1. Order one of each new kind of part and try them, see [trials.csv](Papers/trials.csv). Start with the small actuator, the 4-axis drive, the distance sensor and the crimp die: most of the savings rest on them.
2. Send the [quote requests](Papers/Quotes/request.md) for the largest lines.
3. Give the consultant and the electrician their papers.

## Rebuild

FreeCAD 26.3 is needed for the solids. After a change of a part, a drive or a bracket run `bash rebuild.sh`, about three hours. Then `bash verify.sh`, `python -B cost.py` and `python -B papers.py`.
