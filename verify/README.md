# Checks and models

One program in [Rust](https://www.rust-lang.org) that asks what a builder would ask. It reads the design tables, calculates, compares the answer with a limit, and says how the design stands against the last accepted state.

```sh
cargo run --release -- run                      # quick checks, all models, planted faults
cargo run --release -- run --tier standard      # adds whole runs of the simulated factory. CI runs this
cargo run --release -- run --tier full          # before a release, needs FreeCAD and the release pack
cargo run --release -- models heat safety       # the models of some areas, one line for each result
cargo run --release -- faults                   # plants faults and shows which model notices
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
| Design checks: collisions, screws, lists, drawings | Python, in `design/src` | Not ported yet. One group after the other. An old check stays until the new one gives the same answers and catches the same planted faults. Help is welcome |
| Tests of the control program | Python, in `design/Control` | They test the Python program that will run the real machines. A copy in Rust would test the copy |
| Five checks of solids | Python with FreeCAD | FreeCAD has no Rust interface |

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
| [cost.rs](src/models/cost.rs) | Money | Price against the limit of US$162,075, cables nobody counted, lines without a price |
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
