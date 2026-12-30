# The motor cell

A cell inside the Assembler that makes the motors of the Assembler: 373 of them, from sheet steel, copper wire, magnets, bearings and chips. That includes the motors of the [mill cell](../Mill/README.md), of the [lathe cell](../Lathe/README.md), of the [gauge cell](../Gauge/README.md), of the [axis cell](../Axis/README.md) with its [lift](../Lift/README.md), of the [extractors](../Extractor/README.md) and of the next motor cell. **It has only been simulated. Nothing has been built, and no motor has turned yet.** Do not order parts from these files.

![Computer drawing of the motor cell without its roof and front walls](../../docs/media/motor-cell.jpg)

It stands on the free shelf in the north-east of the line, 1.6 m long, with its supply units on the floor below. No second machine is needed.

## How a motor is made

1. **Cut.** A 300 W laser cuts thin steel sheet (0.35 mm) from a coil. Its fibre stands still, and three mirrors guide the beam to the moving head. A magnet lifts each sheet onto its stack. Scrap falls into a drawer that a person pulls out at the front.
2. **Press.** Two hot plates bond the stack with 2.6 kN at 225 °C. The sheet comes with a varnish that glues.
3. **Coat.** The hot stator dips into epoxy powder, which becomes the insulation of the slots. The oven cures it for 30 minutes.
4. **Grind.** A small wheel takes 0.05 mm off the bore and off the rotor, so that the air gap of 0.06 mm is even.
5. **Wind.** A hollow needle lays the wire from slot to slot.
6. **Join.** Shaft, magnets, bearings, caps and screws.
7. **Test.** Resistance, insulation and torque against a second motor.

One hand on a rail carries the pieces. A person refills material and changes needle, wheel and wire between two kinds of motor.

## The motors

| Motor | Replaces | Holding torque, unlucky motor | Pieces |
|---|---|---|---|
| M42, M42B with brake | step motors of 42 mm | 0.47 Nm | 217 |
| M42P, 24 mm long | short step motor of 42 mm, winding station | 0.16 Nm | 17 |
| M57, M57B with brake | step motors of 57 mm | 1.49 Nm | 19 |
| M60, M60B with brake | servos of 100 and 400 W | 1.42 Nm | 7 |
| M60F, up to 12,000 rpm | motors inside bought extractors | 0.79 Nm | 4 |
| M60S, up to 24,000 rpm | motor inside a bought spindle | 0.77 Nm | 2 |
| M36 | pumps, fans and worm gear motors | 0.080 Nm | 38 |
| M20 | hollow shaft motor, label roll, slides of the winding station | 0.019 Nm | 6 |
| M15, M15L | motors in 57 small actuators and 4 grippers | 0.018 and 0.032 Nm | 63 |

"Unlucky" means a wider air gap, weaker magnets, more losses, and a model that is 10 % too good. All curves: [made.csv](data/made.csv) and [motors.csv](data/motors.csv).

## What the simulation shows

| Question | Answer |
|---|---|
| Do own motors move every axis? | Yes, but the hardest one (N07/Z5) has little reserve: 1.04 times the need in one of twenty bad cases |
| Does the line run with them? | The control program finished every machine list and one whole product in the simulated factory |
| Does anything in the cell collide? | No, in 11,069 moves for thirteen motors, with the other stations at work |
| How long does one set take? | 14.3 days with 8 % scrap. The goal is 27 days |
| Does light of the laser get out? | About 0.05 mW by calculation, even if the source gives its full 800 W. The limit for eyes (class 1) is 1.95 mW. That counts on closed seams, felt at the rolls and black paint, so it has to be measured |
| Is a fast motor strong enough for a fan and a spindle? | Yes, with 7 % of current to spare in the hardest cut of the spindle and 18 % at the strongest fan |
| What does it cost? | The cell costs about US$9,100 before freight and reserve, US$2,500 of it for laser and cutting head. In the first line its motors save US$5,500 of bought parts, so it pays for itself after about 1.7 lines. The goal was 1.5 |
| Does the line stay below its price limit? | Yes, because other machines wait for the second line. [Every step](../../planning/price_plan.csv). The maker of the laser has not answered yet ([F109](../../planning/findings.csv)) |

The magnetic model is within 10 % of a published motor and within 6 % of a field calculation with Elmer ([proof/](proof)).

## What still comes from outside

- **Material:** sheet, wire, magnets, bearings, chips, powder, glue. Servo drives for the M60.
- **The first 28 motors.** The cell cannot make the motors that it needs to start. It makes the 28 for the next cell.
- **Two motors in sealed appliances:** the fan inside one power supply and the compressor of the fridge for solder paste.
- **Eight fans of the cabinets and of the oven N09, for the first line.** The cabinets need filter, grille and a tested opening with each fan, and the oven fan runs on 230 V. Our M36F is a motor for 24 V without any of that, so the original fans are bought.
- **The tools of the workshop** that builds the first line: mills, lathe, saw, welder, forklift.

The list of every bought thing that names a motor, with its answer, is [hidden.csv](inputs/hidden.csv). A check fails if something with a motor joins a buying list and nobody answers for it.

The M60 is dearer than the bought servo: about US$300 with its drive against US$113 for the whole kit. Buy it if money matters more than independence.

## Why not printed in metal?

Motor cores must stop eddy currents. Thin insulated sheets do that, solid printed steel does not. In a core of 0.25 kg at 1,000 rpm a printed one with slits loses 43 W, one without slits 286 W, sheet 8 W. The laser is as flexible as a printer here: a new motor is a new line in a table.

## Before anybody builds it

- **The laser can blind.** Door, roof and scrap drawer have switches that cut its power ([electrical/](electrical/README.md)), and every opening has a light trap. It stays unplugged until a laser safety officer has measured at every seam and signed ([F107](../../planning/findings.csv)).
- **Which laser?** The plan assumes one that is made for welding. Its maker has not confirmed that it may cut, and has not stated the smallest bend of its fibre (F109). The cell needs 200 mm.
- Where a person stands: in the bay of the lift N01, with the lift pushed aside, over the loose step at the gate. Sheets, cut lists and open points: [build/](build/README.md). Each open point names the order, the part or the step that waits for its answer.
- **One part comes late.** The maker of the load cell behind the winder names 36 weeks. The cell is built and wired without it, only winding and the torque test wait. The type for 25 lbf has the same body and can stand in for seven of our ten motors (`../Control/pull.py`).
- Trials P12 to P15 in [trials.csv](../../planning/trials.csv) make two motors of 42 mm. Until they pass, all motors stay on the buying list.
- **Fast wheels and rotors can burst** (F119). Trial P19 turns them too fast in a closed steel box first. P20 tests the spindle.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Change these: motors, what they replace, process values, prices |
| `src/cell.py`, `src/kit.py` | Parts, screws and axes of the cell |
| `src/program.py` | Every move for each motor |
| `src/around.py` | What stands beside the cell |
| `src/draw.py` | The picture above |
| [data/](data) | Generated, do not change |

```sh
python design/Motors/src/program.py --check            # writes parts and moves again
cd verify
cargo run --release -- motors                          # calculates every motor
cargo run --release -- cell                            # collisions, screws, reach, times
cargo run --release -- models maker motorcell motormaking
cargo run --release -- models fast                      # fans, spindle, hidden motors
cargo run --release -- scenes made madeproduct         # the whole line with own motors, about 5 minutes
```
