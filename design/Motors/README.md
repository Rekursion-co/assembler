# The motor cell

A cell inside the Assembler that makes the motors of the Assembler: 371 of them, from sheet steel, copper wire, magnets, bearings and chips. That includes the motors of the [mill cell](../Mill/README.md), of the [lathe cell](../Lathe/README.md), of the [gauge cell](../Gauge/README.md), of the [axis cell](../Axis/README.md) with its [lift](../Lift/README.md), of the [extractors](../Extractor/README.md) and of the next motor cell. **It has only been simulated. Nothing has been built, and no motor has turned yet.** Do not order parts from these files.

![Computer drawing of the motor cell without its roof and front walls](../../docs/media/motor-cell.jpg)

It stands on the free shelf in the north-east of the line, 1.6 m long, with its supply units on the floor below. No second machine is needed.

## How a motor is made

1. **Cut.** A 300 W laser cuts thin steel sheet (0.35 mm) from a coil. Its fibre stands still, and three mirrors guide the beam to the moving head. A magnet lifts each sheet onto its stack. Scrap falls into a drawer that a person pulls out at the front.
2. **Press.** Two hot plates bond the stack with 2.6 kN at 225 °C. The sheet comes with a varnish that glues.
3. **Coat.** The hot stator dips into epoxy powder, which becomes the insulation of the slots. The oven cures it for 30 minutes.
4. **Cool and grind.** The stator comes from the oven with 200 °C. The hand sets it down on a block of aluminium in front of the oven until it has 30 °C: 40 minutes for the M42, 15 to 69 for the others. The cell works on other motors meanwhile. Then the hand brings it to the grinding table. A small wheel takes 0.05 mm off the bore and off the rotor, so that the air gap of 0.06 mm is even. A person feels that the stator is cold, scrapes the epoxy off both rims and sets it true with a plug before the wheel comes.
5. **Wind.** A hollow needle lays the wire from slot to slot.
6. **Join.** A person puts in the rotor with its magnets, the bearings and the caps. The cell turns the four screws. The motor stands on a riser with its shaft down.
7. **Test.** The cell looks for a leak between winding and stack. Then a second motor turns the new one at two speeds, and the cell reads the voltage that it gives. A motor with a fifth less torque gives a fifth less voltage. A force button shows how hard it turns. A loose lead joins the plug of the motor to the six pins of the station.

One hand on a rail carries the pieces. A person refills material and changes needle, wheel and wire between two kinds of motor.

## The motors

| Motor | Replaces | Holding torque, unlucky motor | Pieces |
|---|---|---|---|
| M42, M42B with brake | step motors of 42 mm | 0.47 Nm | 217 |
| M42P, 26.4 mm long | short step motor of 42 mm, winding station | 0.16 Nm | 17 |
| M57, M57B with brake | step motors of 57 mm | 1.49 Nm | 19 |
| M60, M60B with brake | servos of 100 and 400 W | 1.42 Nm | 6 |
| M60F, up to 12,000 rpm | motors inside bought extractors | 0.79 Nm | 4 |
| M60S, up to 24,000 rpm | motor inside a bought spindle | 0.77 Nm | 2 |
| M36 | pumps and fans | 0.080 Nm | 34 |
| M20 | worm gear motors, hollow shaft motor, label roll, slides of the winding station | 0.019 Nm | 10 |
| M15, M15L | motors in 58 small actuators and 4 grippers | 0.018 and 0.032 Nm | 62 |

"Unlucky" means a wider air gap, weaker magnets, more losses, and a model that is 10 % too good. All curves: [made.csv](data/made.csv) and [motors.csv](data/motors.csv).

## Drawings and parts of the motors

Every motor that the cell makes has its own set of papers in [made/](made): a cut through the motor with its parts list, the outline of its sheets for the laser (PDF and DXF), a workshop sheet for each turned, milled and printed part, and the order of the work. Each part has either a maker and a number, or a sheet. Nobody has built one of these motors. Every size and every force is calculated or assumed.

| File | What it says |
|---|---|
| [M42.pdf](made/M42.pdf), [M42B](made/M42B.pdf), [M42P](made/M42P.pdf), [M57](made/M57.pdf), [M57B](made/M57B.pdf), [M60F](made/M60F.pdf), [M60S](made/M60S.pdf) | Motors of the first line and its cells |
| [M36](made/M36.pdf), [M20](made/M20.pdf), [A15](made/A15.pdf), [A15L](made/A15L.pdf) | Small motors and actuators |
| [M36P](made/M36P.pdf), [M36A](made/M36A.pdf) | Pump head on the M36: M36P for vacuum, M36A for water, coolant and compressed air |
| [M20G](made/M20G.pdf) | Worm gear on the M20, 60 rpm and 0.2 Nm. It holds without current |
| [M36F](made/M36F.pdf) | Fan wheel for the cells |
| [M36C](made/M36C.pdf), [M36D](made/M36D.pdf), [V120](made/V120.pdf) | Air of the cabinets. M36C: fan with grille and filter mat for a door. M36D: the same for the narrow cabinet of the mill cell, with its outlet. V120: exhaust filter, without a motor. [cabinet_air.csv](inputs/cabinet_air.csv) says which cabinet has what, where, and how warm it gets |
| [A15G](made/A15G.pdf) | Gripper with two jaws, 3 mm of stroke each |
| [M20F](made/M20F.pdf) | M20 with the feed roller of the labels |
| [M60](made/M60.pdf), [M60B](made/M60B.pdf), [M20A](made/M20A.pdf), [M36B](made/M36B.pdf), [M36H](made/M36H.pdf) | Drawn, but the first line buys the original. [replaces.csv](inputs/replaces.csv) says why |
| [duty.csv](made/duty.csv) | **What each place asks of pumps, gears, fans and grippers, and what ours give by calculation** |
| [parts.csv](made/parts.csv) | Every part: maker and number, or sheet and blank, with its price |
| [steps.csv](made/steps.csv) | The order of the work: what the cell does, what a hand does, glue, force, torque, check |
| [front.csv](made/front.csv) | Pilot, holes, shaft and length, to hold against the bought motor |
| [brakes.csv](made/brakes.csv) | Springs, coil and pull of the three brakes |
| [work.csv](made/work.csv), [cost.csv](made/cost.csv) | Minutes and US$ for each motor |
| [open.csv](made/open.csv) | **What does not fit yet, or waits for an answer** |

What a builder should know first:

- **The first line makes its small motors, pumps and grippers itself.** These stay bought: servos (M60, M60B), the motor with a hollow shaft at N08/R5 (it needs 0.2 degrees), the inlet fan of the oven N09 (ours gives 12 m³/h and 20 are wanted) and the hot air fan of the oven (its circuit gives 230 V, ours needs 24 V). The rows with `first_line` = `buy` in [replaces.csv](inputs/replaces.csv) say why.
- **The rotor of a step motor is a pile of cups with ring magnets between them.** The cell cuts the cups with the room of the magnets taken off: 64 sheets for the M42, and its stator has 75. Then it stops, and a person lays a ring of PTFE foil between two cups, so that they come apart after the press. Glued cups need a day. So the first set begins with one rotor of each kind, and they dry while the cell makes the small motors.
- **The cell has loose parts for each size of motor**, in a box on its floor plate: rings, plugs and arbors for the grinder, risers for the joining table, plates and half couplings for the test, cup pins, foils and a test lead. The program names the right one at each stop. Nobody has tried them.
- **The epoxy on the rims is scraped, not masked.** A mask would go by hand onto a stack of 200 °C.
- **The vacuum pump has 3 % to spare against the data sheet of the bought one,** 2.05 against 1.99 L/min at 58 kPa. A machine with the leak that we assume needs half of it. Nobody has measured that leak. If the first pump gives less, turn it faster: at 5,500 rpm it gives 2.6 by calculation.
- **Life of the diaphragm is a guess:** change it every 1,000 hours until ten of them are known.
- **Nobody has built the drive boards of the actuators, pumps, fans and gear motors, nor the encoder board.** They are drawn, with their program and a simulation: [A15](../../electronics/A15/README.md), [M36](../../electronics/M36/README.md), [E1](../../electronics/E1/README.md). The actuator knows its place after a power cut. The sheets show the pocket for the board, the magnets on the nut and where the boards of the gear, the gripper and the label roller lie.
- **A hot stator must not meet the wheel, and no person must meet a hot stator.** At 200 °C its bore is 0.03 to 0.04 mm wider on the radius for the larger motors, and the air gap is 0.06. No sensor feels its temperature. The program waits the calculated time on the block, and a person holds a hand on it before it is set true. For the first 6 to 25 minutes it has more than 60 °C, and the cell asks nobody to open. Only one stator stands on the block. If somebody opens in spite of that: the label on the block says that it is hot.
- **The small actuators have 30 mm of stroke, 15 mm/s and 41 N, by drawing and simulation.** Three places of the cell asked for more. The lift of the sheets has a lever now that makes 3 mm of 1 mm, and its actuator lies on the arm. The fingers opened 6 mm wider than the piece, now it is 2 to 6 mm, and the widest piece gets 2. The test contacts go 28 mm. The knife for the end of the wire has a lever of 10 to 3: a copper wire of 0.8 mm needs about 100 N, and the actuator gives 41. The levers, the racks and the pinion of the hand are drawn, and nobody has tried them. [small_loads.csv](inputs/small_loads.csv) says what each place asks for.
- **The hands have more work than we thought:** 40 to 55 minutes for a step motor, not 6.
- **Three motors are longer than the bought ones:** M42P 26.4 mm and not 24, M60F 81 and not 77, M36 30.5 with its drive board and not 27. The cells draw them in their real size. The extractor does too. The M42P goes into the slot of the two machine heads with 0.9 mm to spare. The winding station leaves 20 mm behind it for a drive board that nobody has drawn yet.
- **The brakes are calculated with a friction of 0.35.** At a worn gap of 0.35 mm a hot coil does not open them any more. The gap has to be set again before that.

## What the simulation shows

| Question | Answer |
|---|---|
| Do own motors move every axis? | Yes, but the hardest one (N07/Z5) has little reserve: 1.04 times the need in one of twenty bad cases |
| Does the line run with them? | The control program finished every machine list and one whole product in the simulated factory |
| Does anything in the cell collide? | No, in 7,843 moves for thirteen motors, the force block and the test of two small motors, with the other stations at work. The cables that bend beside the moving parts are looked at too |
| How long does one set take? | 26.3 days with 8 % scrap and somebody who comes at once, day and night. The goal is 27 days. The first set of a new cell takes 26.7. With somebody there for 16 hours a day it is 37.2 days, with 8 hours 74.1. The table below shows how often the cell asks |
| Does light of the laser get out? | About 0.05 mW by calculation, even if the source gives its full 800 W. The limit for eyes (class 1) is 1.95 mW. That counts on closed seams, felt at the rolls and black paint, so it has to be measured |
| Is a fast motor strong enough for a fan and a spindle? | Yes, with 7 % of current to spare in the hardest cut of the spindle and 18 % at the strongest fan |
| What does it cost? | The cell costs about US$9,100 before freight and reserve, US$2,500 of it for laser and cutting head. Its motors save up to US$4,900 of bought parts in a line, counted from the parts lists in made/, so it pays for itself after about 1.9 lines. The goal was 1.5 |
| Does the line stay below its price limit? | Yes, because other machines wait for the second line. [Every step](../../planning/price_plan.csv). The maker of the laser has not answered yet ([F109](../../planning/findings.csv)) |

The magnetic model is within 10 % of a published motor and within 6 % of a field calculation with Elmer ([proof/](proof)).

### How often the cell needs a person

The cell does not ask for each thing alone any more. All stations go on until nothing can go on without a person. Then the cell asks once for everything that waits: take the tested motor out, carry the joined one to the test, put in the next rotor, take the claws off, lay foils and rings. Its screen says before that when it will ask, for how many minutes, and which stations wait. The door opens only when nothing moves and nothing in reach has more than 60 °C.

All numbers are calculated with [people.py](src/people.py). The minutes of a person are assumptions, nobody has timed one. The table is [people.csv](data/people.csv).

| Somebody is there | Asks | Days for a set of 377 motors | Visits a day | Minutes of a visit | Openings of the door a day |
|---|---|---|---|---|---|
| 24 hours a day | for each thing alone | 28.8 | 41.5 | 7.0 | 68.2 |
| 24 hours | for all at once | 26.3 | 26.0 | 12.8 | 45.9 |
| 16 hours | for each thing alone | 41.5 | 29.3 | 6.8 | 47.4 |
| 16 hours | for all at once | 37.2 | 20.7 | 10.9 | 34.5 |
| 8 hours | for each thing alone | 78.1 | 15.1 | 6.9 | 25.2 |
| 8 hours | for all at once | 74.1 | 11.3 | 9.6 | 17.8 |

- **Hours alone help little.** After about 50 minutes without a person all stations wait. If the cell runs only in one shift of 8 hours with somebody beside it, a set takes about 78 days. With 16 more hours alone it is about 74. So the plan of the first line lets the cell run only while somebody is there.
- **A shelf for glued stators was tried in the calculation and left out.** With somebody there all day it saves nothing, with 16 hours a day about two days. The cutter then waits for the foils between the cups, and a person lays them.
- **An oven that goes on while the door is open** would save about two to eight days. The heater would have to stay on beside an open door. That is a decision about safety, and nobody has made it.

## What still comes from outside

- **Material:** sheet, wire, magnets, bearings, chips, powder, glue. Servo drives for the M60.
- **The first 28 motors.** The cell cannot make the motors that it needs to start. It makes the 28 for the next cell.
- **The motors in the table below,** for the first line.
- **The tools of the workshop** that builds the first line: mills, lathe, saw, welder, forklift.

### What stays bought in the first line, and the number that is the reason

All numbers of our own motors are calculated.

| Bought piece | Where | Pieces | Ours | Why we buy it | What would change that |
|---|---|---|---|---|---|
| Servo A6-EC100, 100 W | N16/Y3 | 1 | M60 | Ours costs US$562 with its drive, US$512 of it for the drive. The bought kit costs US$112 with drive and cables | A drive of our own for 48 V and 400 W |
| Servo A6-EC400, 400 W | H-Stock-saw/R6 | 1 | M60 | US$562 against US$113 | the same |
| Servo A6-EC400 with brake | N01/Z6 | 1 | M60B | US$570 against US$134 | the same |
| Motor with a hollow shaft, 8HY0001-7SK | N08/R5 | 1 | M20A | The placing head needs its angle within 0.2°. Hall sensors beside a hollow shaft do not reach that | A ring with many poles or an optical disc, and a trial that measures the angle |
| Inlet fan 614NHH, 24 V | oven N09 | 1 | M36B | Ours gives 12 to 13 m³/h through its mat, the oven wants 20 to 40. The motor shuts a third of the hole of 60 mm | A hole of 120 mm and the wheel of 108 |
| Hot air fan YJ61-16 | oven N09 | 1 | M36H | The circuit P-O1 gives it 230 V. Ours needs 24 V and 2 A, and 230 V would destroy it | A new circuit for this fan |
| Step motor 17HS19 | press of the bench N22 | 1 | M42 | US$18.75. The bench is built before the cell has made its first motor | nothing, it can stay |
| Fan inside the supply RSP-1000-48 | heaters | 1 | none | It sits in a sealed supply | The UHP-1000-48 has no fan and costs US$3 more. It has another shape |
| Compressor of the fridge | solder paste | 1 | none | sealed cooling circuit of a household fridge, US$100 | nothing |
| Actuator L12-50-50-12-I | N07/Z7 (two), N08/Z4 | 3 | none | They move 37 and 36 mm, and our A15 reaches 30 ([still_bought.csv](inputs/still_bought.csv)) | An A15 that is 10 mm longer, when the first one has passed its trial |

The motors that the motor cell needs for its own start are bought too, see above.

The list of every bought thing that names a motor, with its answer, is [hidden.csv](inputs/hidden.csv). A check fails if something with a motor joins a buying list and nobody answers for it.

The M60 is dearer than the bought servo, see the table. Make it only if independence matters more than money.

## Why not printed in metal?

Motor cores must stop eddy currents. Thin insulated sheets do that, solid printed steel does not. In a core of 0.25 kg at 1,000 rpm a printed one with slits loses 43 W, one without slits 286 W, sheet 8 W. The laser is as flexible as a printer here: a new motor is a new line in a table.

## Before anybody builds it

- **The laser can blind.** Door, roof and scrap drawer have switches that cut its power ([electrical/](electrical/README.md)), and every opening has a light trap. It stays unplugged until a laser safety officer has measured at every seam and signed ([F107](../../planning/findings.csv)).
- **Which laser?** The plan assumes one that is made for welding. Its maker has not confirmed that it may cut, and has not stated the smallest bend of its fibre (F109). The cell needs 200 mm.
- Where a person stands: in the bay of the lift N01, with the lift pushed aside, over the loose step at the gate. Wire and spools are reached from the other side: through the cover G4 of the guard, with the main switch locked ([wire_hand.csv](data/wire_hand.csv)). Sheets, cut lists and open points: [build/](build/README.md). Each open point names the order, the part or the step that waits for its answer.
- **Our own force button F1 for 44 N stands behind the winder and at the test** ([electronics/F1](../../electronics/F1/README.md)). The maker of the bought load cell names 36 weeks for it. By calculation all ten wires stay inside their limits with ours (`../Control/pull.py`). The bought one still fits both seats, with a flat pad. If our button fails nobody waits: the bought one of 111 N is in stock and good enough for all wires but those of M20, M15 and M15L, whose pull is then set with a spring scale. Calibrate each button on the bench N22 first, then once more in its place: 1 kg on the wire shows 9.8 N on the page and is 13.7 N on the button, 1 kg on a lever of 100 mm at the test shows 16.6 N.
- **The test knows a good motor only by calculation.** Measure the first three of each kind with lever and weights, and type their voltage into [torque_seen.csv](inputs/torque_seen.csv) (`../Control/torque.py`). The cell cannot turn the motor of the small actuators A15. Three checks by hand stand in their steps.
- Trials P12 to P15 in [trials.csv](../../planning/trials.csv) make two motors of 42 mm. Until they pass, all motors stay on the buying list.
- **Fast wheels and rotors can burst** (F119). Trial P19 turns them too fast in a closed steel box first. P20 tests the spindle.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Change these: motors, what they replace, process values, prices |
| `src/cell.py`, `src/kit.py` | Parts, screws and axes of the cell |
| `src/program.py` | Every move for each motor |
| `src/cooling.py` | How long a stator cools on its block: [cooling.csv](data/cooling.csv) |
| `src/around.py` | What stands beside the cell |
| `src/wirehand.py` | Whether a hand reaches every place where the wire is threaded |
| `src/draw.py` | The picture above |
| [made/](made) | Drawings, parts and steps of the motors. Generated, do not change |
| `../src/ownparts.py` | **The one place that says of which parts each motor consists** |
| `../src/ownheads.py`, `../src/ownduty.py` | What sits on a finished motor: pump head, worm gear, fans, roller, and the gripper. What each place needs and what they give |
| `../src/ownmotors.py`, `../src/ownmotorcheck.py`, `../src/headfit.py` | Write the papers in made/, and read them back as a workshop would |
| `../src/cabinetwarm.py` | How warm each cabinet gets with new and full filter mats and with a dead fan, and how long the mats last: [cabinet_warm.csv](made/cabinet_warm.csv), [cabinet_mats.csv](made/cabinet_mats.csv). The limits of the parts are in `inputs/cabinet_limits.csv` |
| `inputs/own_*.csv` | Change these: numbers and prices of bought parts, glue, bars, steps, open points |
| [data/](data) | Generated, do not change |

```sh
python design/Motors/src/program.py --check            # writes parts and moves again
python design/Motors/src/cooling.py --test             # plants mistakes in the cooling and looks whether they are noticed
python design/src/ownduty.py                           # what pumps, gears, fans and grippers give
python design/src/cabinetwarm.py                       # how warm the cabinets get
python design/src/ownmotors.py                         # draws the motors, needs FreeCAD, about 8 minutes
python design/src/ownmotorcheck.py                     # reads the papers and the order back
cd verify
cargo run --release -- motors                          # calculates every motor
cargo run --release -- cell                            # collisions, screws, reach, times
cargo run --release -- models maker motorcell motormaking
cargo run --release -- models fast                      # fans, spindle, hidden motors
cargo run --release -- scenes made madeproduct         # the whole line with own motors, about 5 minutes
```
