# Checks and models

One program in [Rust](https://www.rust-lang.org) that asks what a builder would ask. It reads the design tables, calculates, compares the answer with a limit, and says how the design stands against the last accepted state.

```sh
cargo run --release -- run                      # quick checks, all models, planted faults
cargo run --release -- run --tier standard      # adds whole runs of the simulated factory. CI runs this
cargo run --release -- run --tier full          # before a release, needs FreeCAD and the release pack
cargo run --release -- models heat safety       # the models of some areas, one line for each result
cargo run --release -- shape                    # collisions, screws, joints: every line that a check finds
cargo run --release -- faults                   # plants faults and shows which check notices
cargo run --release -- scenes                   # the control program drives the simulated factory
cargo run --release -- broken                   # breaks parts of the simulated factory
cargo run --release -- oven --search            # looks for a solder recipe
cargo run --release -- oven --picture           # draws the solder curve for the guide
```

You need Rust 1.85 or newer from [rustup.rs](https://rustup.rs), and Python for the checks that are not in Rust.

## What is in Rust, and what is not

| Part | Written in | Why |
|---|---|---|
| Engineering models, planted faults, simulated factory, judges, the program that runs all checks | Rust | Here |
| Shape: collisions, drives, screws, joints, loose parts, holes of bought parts | Rust | In [geometry](src/geometry) |
| Other design checks: guard, welds, wiring, lists, prices, drawings | Python, in `design/src` | Not ported yet. One group after the other. Help is welcome |
| Tests of the control program | Python, in `design/Control` | They test the Python program that will run the real machines. A copy in Rust would test the copy |
| Five checks of solids | Python with FreeCAD | FreeCAD has no Rust interface |

## How a check moves to Rust

1. Write it from the question and not line by line. Lists of exceptions go into a table in `design/inputs`, so that both programs read the same one.
2. Run both on the design of today. Same answer and same counts.
3. Scramble a copy of the design at random, at least ten times, and compare every line. Zero against zero proves nothing. The six checks in `geometry` agreed on more than 20,000 planted collisions, wrong screws and loose parts.
4. Plant faults for it in [faults.rs](src/faults.rs). Change its line in [registry.csv](../evals/registry.csv) to `rust`, and delete the old script if no other tool uses it.

Some checks also write a table of the design, for example the prices. Those stay where they are, and the Rust check reads what they wrote and works it out once more by itself.

## The engineering models

| File | Area | Examples |
|---|---|---|
| [motion.rs](src/models/motion.rs) | Motors, screws, brakes | Torque margin, whip of long screws, brakes on vertical axes |
| [structure.rs](src/models/structure.rs) | Strength and stiffness | Slip of screwed joints, bending of brackets and shelves, sway of the frame |
| [heat.rs](src/models/heat.rs) | Heat | Power of the oven, solder curve, cut-out rating, cabinet temperature, growth on a warm day |
| [electrical.rs](src/models/electrical.rs) | Power and signals | Wire load, voltage drop, protection at the source, thermocouples, bus time |
| [safety.rs](src/models/safety.rs) | People | Hazards without measures, failure rate, door lock time, safety parts not bought |
| [tolerance.rs](src/models/tolerance.rs) | Guides and fits | Slides that leave their guide, slides that stick, steps and shims for rail pairs |
| [making.rs](src/models/making.rs) | Workshop | Grip in the vice, thread drills, parts without drawing, travel of the mill, screws through two threads, frame lists |
| [process.rs](src/models/process.rs) | The work itself | Axes nobody moves, saw feed, vacuum, consumables |
| [vision.rs](src/models/vision.rs) | Cameras | Width of the picture, sharpness and fineness from the lens equation, targets, lenses on the buying list |
| [cost.rs](src/models/cost.rs) | Money | Price against the limit of US$150,000: everything bought, and the first line step by step with cells, own boards and cheaper parts. Cables nobody counted, lines without a price |
| [first_line.rs](src/models/first_line.rs) | The machines that wait for the second line | What each bought part is for, whether the ones that stay can do the work, motor supplies, freight and duty |
| [step_board.rs](src/models/step_board.rs), [step_drive.rs](src/models/step_drive.rs) | The step drive D4 | Heat, short circuits, torque at speed, files for the board maker, and all axes of the factory with the real firmware in the loop |
| [distance.rs](src/models/distance.rs), [light_gate.rs](src/models/light_gate.rs), [sensor_board.rs](src/models/sensor_board.rs) | Our own sensors T1 and G1 | Files for the board maker, prices, eye safety, light budget, and every place of the design with rays, speckle and the real firmware in the loop |
| [metal_switch.rs](src/models/metal_switch.rs), [force_button.rs](src/models/force_button.rs), [calibrator.rs](src/models/calibrator.rs) | Our own sensors I1 and F1, and the card C1 | Field of flat coils, bending of the caps, amplifier in time steps, and the calibration with the real programs of card and sensor |
| [maker.rs](src/models/maker.rs), [magnetics/](src/magnetics) | Own motors | Torque, heat and flux of the motors that the Assembler makes, compared with published motors |
| [motorcell.rs](src/models/motorcell.rs), [motormaking.rs](src/models/motormaking.rs) | The cell that makes them | Collisions, reach, screws, pressing, winding, days, price |
| [millcell.rs](src/models/millcell.rs), [chatter.rs](src/models/chatter.rs), [milling.rs](src/models/milling.rs), [pallet.rs](src/models/pallet.rs) | The cell that mills our own parts | Collisions, reach, stiffness, chatter, a place for every clamp, their hold, programs, days, price |
| [longmill.rs](src/models/longmill.rs) | The mill for parts up to 2.4 m beside the line, with parts of chatter.rs and milling.rs | Collisions, reach, stiffness, angle heads, clamps, programs, days, price |
| [turning.rs](src/models/turning.rs), [linear.rs](src/models/linear.rs) | The cell that turns and grinds, and our own linear unit | Collisions, reach, screws, heat under the wheel, chatter, exactness, preload, wear, days, price |
| [gauging.rs](src/models/gauging.rs) | The cell that breaks edges and measures | Collisions, reach, screws, grip, width of the chamfer, stiffness and swinging of the arm, a virtual measuring run, dust, days, saving |
| [fitting.rs](src/models/fitting.rs) | The cell that puts axes together | Collisions, reach, screws, torque, straightness of rails, forces while pushing on, stiffness, a virtual run-in, the count of steps, days, saving |
| [lifting.rs](src/models/lifting.rs) | The lift for its trays | Collisions, screws, how level the tray arrives, torque, whether the thread holds itself, the catch nut, what a hand can reach, price |
| [physics/](src/physics) | The simulated factory | Stops, power cuts, short circuits, weak motors, the oven, the room. See [physics](../physics/README.md) |

[results.csv](results.csv) has the latest values.

## Rules

1. **No code from `design/`.** A model that shares code with the design repeats its mistakes. It reads the tables and nothing else.
2. **Every result names its formula, standard or data sheet** in `basis`.
3. **Unknown is `NO DATA`** and never a pass. Write what is needed to close the gap.
4. **Say what is assumed.** Assumed numbers stand at the top of the file with a comment, or in [parameters.csv](../physics/parameters.csv) with their range.
5. **Plant a fault** in [faults.rs](src/faults.rs) for every new model.
6. **A pass is not a proof.** These calculations find gross faults early and replace neither a specialist nor a test.

## Most wanted

These answer `NO DATA` today and would teach us most:

- `structure.frame_modes` has a beam model now. A bump test on the real frame would replace its assumed joint stiffness
- `tolerance.stack`: sum of tolerances for N08, N16 and N07
- `electrical.emc` and `heat.small_actuators`: one bench test each
