# How the design is generated

Everything in `design/` follows from three things: the frozen **study**, the **inputs** that people write, and the **scripts**. Nobody edits a drawing.

```mermaid
flowchart TD
  study[study/ frozen geometry and motion] --> amend
  inputs[inputs/ and Parts/ choices of people] --> amend
  amend[amend.py] --> source[(data/source.json)]
  source --> drives[drives.py, stages.py, mechs.py<br/>motors, screws, rails]
  source --> units[units.py, feeds.py, slides.py<br/>made drives and guides]
  drives --> joins[joins.py, fixings.py<br/>brackets and every screw]
  units --> joins
  joins --> release[release.py, frame.py<br/>parts, holes, drawings]
  release --> elec[electrical.py<br/>wires, rails, cabinets]
  release --> mill[outlines.py, programs.py<br/>milling programs]
  elec --> plant[build_plant.py<br/>control plan]
  source --> plant
  plant --> run[Control/run.py<br/>runs the line]
  release --> plan[schedule.py, cost.py, buying.py, papers.py]
  elec --> plan
  mill --> plan
```

`design/rebuild.sh` runs them in this order, `design/chain.sh` runs the part that follows from a choice of bought parts.

## Who does what

| Question | Script in `design/src` |
|---|---|
| What did we change against the study, and why? | `amend.py` with `inputs/changes.json` |
| How does a machine move? | `trace.py`. Every other script reads motion from here |
| Which part does each drive move, and when does a magnet or valve hold? | `inputs/carriages.csv` and `inputs/holds.csv`, tested by `bolted.py` and `Control/test_process.py` |
| How does a machine go home without undoing its work? | `returns.py` with `inputs/turning.csv` |
| How hot, how long, how fast? | `inputs/recipes.csv`, `feeds.csv`, `spindles.csv` |
| Which motor and screw? | `drives.py`, `stages.py`, `mechs.py`, `forces.py` |
| How does the Assembler make its own motors? | [`design/Motors`](../design/Motors/README.md): `cell.py` draws the cell, `program.py` writes its moves |
| How does it make its own shafts, screws and linear units? | [`design/Lathe`](../design/Lathe/README.md): `cell.py` draws the cell, `work.py` lists and times the work. [`design/Linear`](../design/Linear/README.md): `choose.py` decides which axes get our own unit |
| Who breaks the edges and measures the parts? | People today. [`design/Gauge`](../design/Gauge/README.md) takes over the parts that fit: `cell.py` draws the cell, `program.py` plays the moves, `work.py` picks and times the work. In `design/src/schedule.py` a case with a place `GAUGE` uses it. The plan of the line does not |
| Who puts the axes together? | People today. [`design/Axis`](../design/Axis/README.md) takes over the steps that a robot can do: `cell.py` draws the cell, `program.py` plays the moves, `work.py` counts the steps and times the work. In `design/src/schedule.py` a case with a place `AXES` uses it. The plan of the line does not |
| How do trays get up to a cell high in the line? | [`design/Lift`](../design/Lift/README.md): `inputs/places.csv` says where a lift stands, `cell.py` draws it |
| How does it mill its own parts? | [`design/Mill`](../design/Mill/README.md): `cell.py` draws the cell, `work.py` turns the milling programs into programs for it, `plan.py` fills the pallets. [`design/LongMill`](../design/LongMill/README.md) does the same for parts up to 2.4 m |
| Which bought part, and does it fit? | `fit.py` with `inputs/choice.txt` |
| Where does each camera stand, and is its target in the picture? | `sight.py` with `inputs/sights.csv` |
| Which signal shows that a part is held, that air flows, that the energy is off? | `watches.py` with `inputs/watches.csv` |
| Which stencil, and what holds it? | `stencil.py`, a product is added with its paste layer |
| Where do brackets and screws go? | `joins.py`, `fixings.py`, `brackets.py` |
| How are small guides made? | `slides.py`, `slideown.py` |
| How are rotary heads and feeds made? | `units.py`, `feeds.py`, `unitplace.py` |
| Can it be put together, and with which tool? | `undo.py` takes each machine apart on paper, `bracketsteps.py` turns that into the list for the build, and `build_order` in `verify/` builds it again from the list |
| How are drawings made? | `release.py`, `frame.py`, `lightdraw.py`. Brackets, drive parts, holders, units, feeds and small mechanisms: `sheets.py`, read back by `sheetcheck.py` |
| Welded parts and their route? | `weldments.py` |
| What is measured, and with what? | `inspection.py` |
| Wires, terminals, cabinets? | `electrical.py`, `devices.py`, `rails.py` |
| Milling? | `outlines.py`, `programs.py`, `clamping.py` |
| Days and money? | `schedule.py`, `crew.py`, `cost.py` |
| What to order, where and when? | `buying.py` with `inputs/buy_as.csv` and `inputs/suppliers.csv` |
| Papers for people who sign? | `papers.py`, `safety.py` |

## Control program

| File in `design/Control` | Job |
|---|---|
| [`START.md`](../design/Control/START.md) | From an empty computer to the first job |
| `run.py` | Starts the line on real hardware |
| `runtime.py` | Moves, waits, stops, asks a person |
| `actions.py`, `recipes.py` | When every output switches. Heating, cooling and waiting |
| `ethercat.py`, `modbus.py`, `bus.py` | Motor drives and sensor modules |
| `ring.py` | The second way to the drives: where a cable is open, whether new work may begin, and the test with a person |
| `pace.py` | Measures for an hour whether the control computer keeps time. Without a passed measurement the program does not start |
| `camera.py`, `vision.py`, `aims.py` | Pictures, their judgement and correction of position |
| `bench.py` | Start-up test of one machine |
| `cells.py`, `cellbus.py`, `build_cells.py` | The four cells that make motors, mill, turn and measure, the axis cell with its tray lift and the long mill: their moves, their wires and channels, and the tables made for them |
| `longbed.py`, `disc.py` | Loads for the bed of the long mill, and what has to be clean before the other metal comes. Which cutter stands in which place of the disc of both mills |
| `bridge.py`, `pull.py`, `torque.py` | Three small sums behind the program: what the bridge of the long mill does when one of its two motors fails, how hard the wire is pulled in the motor cell, and what voltage a good motor gives at its test |
| `trays.py` | Orders that only the axis cell has: a screw to its torque, a part pushed on, a hole looked for, the run-in of a finished axis |
| `holes.py` | Finds the holes of an axis in a picture, and learns from dots on a card where the camera stands |
| `disc.py` | Which cutter stands in which place of the disc of the mill cell, when a person changes it, and how many cutters one line needs |
| `lie.py` | How a part lies in the hand of the gauge cell, from the touches of the ball. The cutter follows the real edge |
| `partlists.py` | Lists of moves for the real parts of the gauge cell, which are made on the control computer. Only a list runs that was proved with the tables of today |
| `cellbench.py` | First start of a cell. It leads a person through safety, axes, inputs, outputs, forces and drives, and writes down what it finds. After the first piece of the gauge cell it learns where ball and cutter stand |
| `screen.py` | Page for the operator |
| `sim.py`, `simhw.py`, `eyes.py` | Simulated machines, drives and pictures |
| `standin.py` | Stand-ins for the packages that talk to real drives and modules. They keep to the makers' manuals |

The simulated drive was written by the author of the driver, and both made the same mistakes (finding F34). `standin.py` was therefore written from the manual, with the values from the factory. One real drive, one actuator and one module still have to prove both.

All machines share one line of drives, one computer and one safety input. The line of drives is a ring: it ends at the second port of the computer, so one open cable stops nothing ([START.md](../design/Control/START.md#two-ways-to-the-drives)). A gap of more than 100 ms in the exchange with the drives stops all of them, and a shorter one stops none. [`START.md`](../design/Control/START.md#how-evenly-the-computer-has-to-run) says what each gap does and how to measure it.

**After any stop in the middle of a job nothing goes on by itself.** The program names each axis whose place it cannot know, and a person looks. Keep that rule when you change `runtime.py`. `test_recovery.py` watches it.

## Checks and models

`evals/registry.csv` lists every check with its question and its blind spot. [`verify/`](../verify/README.md) is the program that runs them all. It is written in Rust, holds the engineering models, the checks of the shape and the simulated factory, calculates from the tables in `design/` and shares no code with `design/src`. In [`physics/`](../physics/README.md) the real control program drives that simulated factory. See [evals](../evals/README.md).

## Good to know

- The scripts are dense and grew fast. `black` made them longer but not simpler. A clear rewrite of one script, with the same result, is a welcome contribution.
- Generated tables are compared after each run. If one changes by itself, a script is not repeatable. That is a fault.
- Text files in `design/study` are pinned by fingerprint in `design/data/inputs.json`.
