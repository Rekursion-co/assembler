# The axis cell

A small robot that puts the straight axes of the machines together: rail, carriage, screw, bearing and motor plate. It turns every screw with a set torque, runs the finished axis in and writes a record. Until now people do all of it by hand. **It has only been simulated. Nothing has been built, and it has not turned a single screw yet.** Do not order parts from these files.

![Computer drawing of the axis cell without its housing: four legs, a table with two places for trays, a portal with gripper, two screwdrivers and a probe, and the hook that fetches a tray from the lift](../../docs/media/axis-cell.jpg)

It stands in the south-west over the crane of [N18](../Machines/N18/README.md), 2 m above the floor, where nothing stood before. A [lift](../Lift/README.md) outside the guard brings the trays up. It weighs 84 kg, and at most 114 kg with two trays of 15 kg.

## Why this comes next

For the first line, people need about 428 hours for the axes and drives of its machines. That is more than for any other work at the benches. We looked at it step by step, instead of guessing a share:

| | Hours for one line |
|---|---:|
| Everything at axes and drives | 428 |
| Small bought sliders, turning drives and feeders. The cell takes none of them | 128 |
| The rest: 300 hours at straight axes. Of these the cell takes | **90** |
| Work that comes new: filling nests and trays, plugging in, emptying, doing some again | 27 |
| **Hours that really fall away** | **63** |

That is 15 % of the 428 hours. A first guess was 60 %. It was four times too high.

### Step by step

Nobody has measured these minutes. So there are three counts: a poor one, the expected one and the best one.

| Step | By hand, hours | Poor | Expected | Best | What stays with people |
|---|---:|---:|---:|---:|---|
| Rail onto its bar | 27.3 | 17.0 | 21.5 | 24.1 | Lay both in the nest |
| Bracket onto the carriage | 18.7 | 4.8 | 8.1 | 11.4 | Screw it to the machine |
| Motor plate | 11.5 | 4.9 | 6.9 | 8.9 | Plug the motor in |
| Make the rail straight | 21.0 | 3.7 | 6.7 | 9.5 | Set the bar straight in the machine |
| Ball screw and nut | 19.3 | 3.5 | 6.2 | 8.8 | Screw the nut holder on, set both blocks in line |
| Pulleys | 10.4 | 3.5 | 5.7 | 7.5 | Lay the belt round them |
| Bearings of the screw | 7.7 | 3.5 | 5.3 | 6.4 | Grease |
| Bought linear unit | 29.2 | 2.4 | 4.8 | 7.3 | Screw it to the machine |
| Carriage onto the rail | 7.3 | 2.6 | 4.1 | 5.5 | Check the seals |
| Coupling | 9.7 | 2.4 | 4.0 | 6.3 | Glue the sleeve, set the gap |
| Everything else | 137.9 | 8.3 | 16.2 | 24.2 | Bars, bodies, gluing, setting in the machine |
| **Taken from people** | **300.0** | **56.6** | **89.5** | **119.8** | |
| Parts, screws and shims into nests and plates | | 11.1 | 8.0 | 5.7 | |
| Trays filled, carried, emptied, motors plugged in | | 25.7 | 15.3 | 8.2 | |
| Axes that come back, done again by hand | | 9.2 | 3.5 | 1.4 | |
| **Work round the cell** | | **46.0** | **26.8** | **15.3** | |
| **Falls away in a line** | | **10.6** | **62.8** | **104.5** | |
| The first line only: somebody watches the first axis of each kind | | 32.9 | 20.2 | 10.8 | |

All steps are in [data/steps.csv](data/steps.csv). The shares have their reasons in [inputs/steps.csv](inputs/steps.csv), the minutes round the cell in [inputs/people.csv](inputs/people.csv).

## How it works

1. **Load.** A person lays the parts of one axis, sometimes of two, into plastic nests on a tray and stands the screws in a plate with holes. The tray goes into the lift.
2. **Fetch.** A hook pulls the tray in. There are two places: one tray waits while the other is worked on.
3. **Look.** A camera finds the holes.
4. **Set the rail.** The jaws press it against a ground edge in the nest, right beside each screw. The driver turns the screw until a ring has measured the right torque.
5. **Push on.** Carriage, bearings, motor plate, pulleys and cover. The motor feels the force. If something sticks, the cell stops and does not push harder.
6. **Screw from the side.** A second driver lies flat and turns the screws at the end of the axis.
7. **Run in.** The motor of the axis is plugged into the tray. The cell drives it to and fro twenty times, reads the friction from its current, and touches the carriage with a probe to find play and home position. A record goes with the axis.

![The same cell while it pushes a motor plate against the bearing block and the motor](../../docs/media/axis-drive.jpg)

It works with the bought parts that the plan of a line has today and with our own [linear units](../Linear/README.md).

## Nests

Each kind of axis needs its own set of nests, 81 kinds in a line. Nobody draws them by hand. [`src/nests.py`](src/nests.py) takes the model of an axis, looks for a place on the tray for each part, plays every move of the cell on it, and makes the nests round the parts. It writes a [drawing of every tray](build/nests.pdf), the [list of the nests](data/nests.csv), and what stays with people for each axis ([by_hand.csv](data/by_hand.csv)).

| | |
|---|---:|
| Kinds of axes, axes in a line | 81, 141 |
| Different nests | 216, 9.0 kg of PETG |
| Steps that the cell does, and people | 1,879, 737 |
| Heaviest tray | 9.1 kg |
| **Axes on one tray** | **0.89** |

**The last number is worse than we thought.** The count of hours below expects two axes on a tray. Most trays hold one, and some axes need two trays, so a line needs 159 trays and not 71. That costs about 9 hours more of people's time (F160).

It also makes nests for axes that it has never seen: ten axes drawn by chance, with other rails, motors and brackets, all got nests and moves without a collision.

## What fits

| | |
|---|---|
| Tray | 690 x 300 mm, 15 kg with everything on it |
| Longest rail | 640 mm |
| Screws | M3 and M4, from above and from one end |
| Axes in one line | 141, of 81 kinds |

**M5 and larger stay with people.** They need 5.5 Nm, more than the bought gear may carry. The lying driver reaches 3.5 Nm.

## What the simulation shows

| Question | Answer |
|---|---|
| How long does it take for one line? | 44 hours, or 2.7 days with two shifts |
| Does anything collide? | No, in 1,025 moves with six trays |
| How straight does a rail get? | Within 31 µm in the nest. 50 are allowed |
| And after it was taken out? | Up to 73 µm. The bar under it is thin and bends. So people set the bar straight in the machine |
| How tight are the screws? | 99 of 100 get at least 86 % of their torque |
| Does the bit find the hole? | All but 5 of 100,000 |
| How many bad screws does it miss? | 1 of 100. It cannot see a screw that is 2 mm too short |
| How many badly built axes pass the run-in? | 6 of 100 |
| How many axes come back to people? | 4 of 100 |
| What happens when the lift stands a little too high? | The tray still slides over a step 1.7 times as high as all errors together |
| Do the neighbours disturb it? | Hardly. The tools move less than 0.1 µm |

## What it costs and saves

| | US$ |
|---|---:|
| The cell, with freight and 20 % reserve | 5,160 |
| of this the platform with a rail | 1,170 |
| The lift for its trays | 620 |
| Bits, grease and wipes for one line | 70 |

What a line pays for work, with the cheapest crew that is ready in 30 days in 19 of 20 plans. Both sides may choose their crew:

| | Without the gauge cell | With the [gauge cell](../Gauge/README.md) |
|---|---:|---:|
| By hand | 187,222, crew of 6, 28.6 days | 185,680, crew of 6, 28.7 days |
| With the axis cell, first line | 183,875, crew of 5, 29.8 days | 181,803, crew of 5, 29.7 days |
| With the axis cell, later lines | 182,585, crew of 5, 29.6 days | 180,819, crew of 5, 29.6 days |
| With the axis cell, poor count, later lines | 187,113, crew of 6, 28.6 days | 185,363, crew of 6, 28.6 days |
| **Saved at the first line, after bits and grease** | **3,292** | **3,822** |
| **Saved at each later line** | **4,582** | **4,806** |

**So it pays for itself in one to two lines, if the expected count is right.** If the poor count is right, it never does.

**The saving is not certain.** Much of it comes from needing five people at the benches instead of six. With five and no axis cell a line takes 30.5 to 30.6 days, with the cell 29.6 to 29.8, and we ask for 30. 60 plans cannot tell half a day for certain. If the crew stays the same on both sides, a later line saves only about US$1,500 to 3,600, and it can take three lines until the cell is paid.

**With the other cells.** We also planned one line with the [mill cell](../Mill/README.md), the gauge cell and this cell at work together, and with two used mills instead of three. In 19 of 20 plans six people are ready after 27.9 days, and the line costs US$182,100 of pay. Five people need 29.5 days and cost US$181,300. By hand it takes six people, 28.7 days and US$187,500, and without the axis cell six people, 27.8 days and US$185,600. If two [long mills](../LongMill/README.md) and a second mill cell replace the used mills too, it is 27.4 days and US$185,700, without the pieces that a milling shop makes. The numbers are in [all_cells.csv](../data/all_cells.csv), from `python design/src/all_cells.py`.

**It replaces no bought part.** Its price would come on top of the parts of a line. So it waits for the second line ([decision](../../docs/decisions.md)).

## What people still do

- **Everything round it**: lay parts into nests, fill trays, plug motors in, take axes out.
- **Bodies.** They screw bars, blocks and brackets to the machines and set two rails parallel.
- **Glue.** Sleeves have to set for a day.
- **Long axes** over 640 mm, small sliders that are only screwed on, turning drives and feeders.
- **Screws from M5** and screws that no driver can reach from above or from the end.
- **Rework.** The cell only says what is wrong.

## What still comes from outside

Rails, ball screws, bearings, two gears, bevel wheels, a camera, step drives, a servo drive and the control. Motors come from the [motor cell](../Motors/README.md): twelve, in four kinds.

## Before anybody builds it

- **Its value rests on assumed minutes.** Time a person who fills ten trays and builds ten axes by hand before anybody orders a part (F160).
- **It can hurt people.** The jaws, the hook and the shutter pinch. The motor of the axis under test runs inside. A [safety circuit](electrical/README.md) is drawn now: a stop button, an open hatch, and an open shutter while the door of the lift is not locked cut the power of every motor, the one under test too (F161). None of 201 single faults defeats it in the simulation. Nothing is wired, and a competent person has to sign it. The cell stands 2 m high. People reach it from a platform with a rail on three sides, which stands on wheels in the aisle before the hatch. Nobody works from a ladder, and no hand reaches what moves while hatch and shutter are shut ([data/hand_reach.csv](data/hand_reach.csv), 126 ways, lengths of ISO 13857).
- **A full tray never goes through the hatch.** It weighs up to 15 kg. If it is stuck, the lift takes it down: hook and slides of the cell turn by hand, and the screw of the lift has a hexagon for a drill at its upper end ([how](../Lift/README.md)).
- **It may set rails worse than calculated.** The bow of new rails, the drag of a screw, the ground edge and the torque ring are assumptions (F162). Trial P29 checks them by hand on one nest, trial P30 the limits of the run-in on good and bad axes.
- **No competent person has signed a sheet.** [Drawings, cut list and order of assembly](build/README.md) of the cell and its [nests](build/nests.pdf) are there now.
- **The lists of moves are only simulated (F163).** The control program is there: `src/lists.py` makes tray and moves from the model of an axis, the camera looks for the holes, and `../Control/simaxis.py` plays every list on the simulated cell, faults too. Of 141 kinds of axes it does 81 as far as the plan above gives them to the cell, 44 in part and 16 not at all.
- **A tray takes longer than planned.** A rail tray takes about 21 minutes in the simulation and not 13, the rack with 84 mm of stroke 6. The other kinds are not played for their time yet, so the count of hours above is too friendly.
- Many prices are guesses. The [wiring](electrical/README.md) is planned: 68 devices and 55 cables. It needs US$247 more than the prices above count, and the lift and this cell share a [cabinet](../Electrical/AxisCabinet/README.md).
- It is put together on a stand beside the line. Then four people or a stacker put it on the tunnel. Its four studs go into four holes of 9 mm in the plate there, which somebody has to drill.
- It stands on the base plate of N18 and shakes with it. Until the trials pass, the plan keeps the people.

## Files

| Path | What |
|---|---|
| [inputs/process.csv](inputs/process.csv) | Every assumption about screws, forces, rails and the run-in, with its reason. Change these |
| [inputs/steps.csv](inputs/steps.csv) and [people.csv](inputs/people.csv) | What the cell takes of each step, and what people need round it |
| [inputs/](inputs) | Prices, and which parts may touch |
| [`electrical/`](electrical/README.md) | Devices, wires, terminals, safety circuit, tests before the first start |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | The moves with six trays |
| `src/nests.py` | Nests, trays and moves for every kind of axis of the line |
| [`build/`](build/README.md) | Sheets with tolerances, cut list, order of assembly, measuring list, nests |
| `src/work.py` | The count of steps, the hours of the cell, and 60 plans of the line for each case |
| `src/draw.py` | The pictures |
| [data/](data) | Generated, do not change |

```sh
python design/Axis/src/cell.py                 # parts, screws, axes
python design/Axis/src/program.py              # moves
python design/Axis/src/nests.py                # nests of all kinds, ten minutes. --check: a quarter of a minute, --test: planted faults and ten strange axes
python design/Axis/src/nests.py --stl 12 FOLDER # the nests of kind 12 for the printer
python design/src/cellsheets.py Axis           # sheets and lists for the workshop
python design/Axis/src/work.py --quick         # the count of steps
python design/Axis/src/work.py                 # and the plans of the line, a quarter of an hour
python design/src/cellwires.py                 # wires of this cell and all others
python evals/cellwiring.py                     # checks them
python evals/cellsafety.py                     # every single fault of the safety circuit
cd verify
cargo run --release -- axis                    # collisions, screws, straightness, run-in, time, price
cargo run --release -- axis stiff              # how far the tools give, and how they swing
```

## Sources

- Hours for the axes: `MIN` in `design/src/mechs.py` and [time.csv](../Stages/time.csv). They are estimates too
- Torque for rail screws: table of a rail maker (THK), M3 1.96 Nm in steel and 0.98 Nm in aluminium, M4 4.12 and 2.06 Nm
- Gear 10:1 for a 42 mm motor: 5 Nm at most, US$35 with a motor (ozrobotics.com, 17HS15-1584S-MG10)
- The lift: [design/Lift](../Lift/README.md)
- Every other value has its reason in [process.csv](inputs/process.csv). Where it says guess or assumption, nobody has measured it
