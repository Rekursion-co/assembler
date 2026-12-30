# The axis cell

A small robot that puts the straight axes of the machines together: rail, carriage, screw, bearing and motor plate. It turns every screw with a set torque, runs the finished axis in and writes a record. Until now people do all of it by hand. **It has only been simulated. Nothing has been built, and it has not turned a single screw yet.** Do not order parts from these files.

![Computer drawing of the axis cell without its housing: four legs, a table with two places for trays, a portal with gripper, two screwdrivers and a probe, and the hook that fetches a tray from the lift](../../docs/media/axis-cell.jpg)

It stands in the south-west over the crane of [N18](../Machines/N18/README.md), 2 m above the floor, where nothing stood before. A [lift](../Lift/README.md) outside the guard brings the trays up. It weighs 84 kg, and at most 114 kg with two trays of 15 kg.

## What it is worth

**Little, as it is drawn today. Our advice is not to build it.** It saves about US$700 to 2,700 of pay in a later line, hardly anything in the first one, and costs about US$6,250 with its lift ([F160](../../planning/findings.csv)).

For the first line, people need about 428 hours for the axes and drives of its machines. That is more than for any other work at the benches. We looked at it step by step, instead of guessing a share:

| | Hours for one line |
|---|---:|
| Everything at axes and drives | 428 |
| Small bought sliders, turning drives and feeders. The cell takes none of them | 128 |
| The rest: 300 hours at straight axes. Of these the cell takes | **54** |
| Work that comes new: filling nests and trays, plugging in, emptying, doing some again | 31 |
| **Hours that really fall away** | **23** |

That is 5 % of the 428 hours. A first guess was 60 %, and an earlier count said 15 %. That count took each step for each axis, whether there was a tray for it or not. Now a step counts only if a tray of that axis really does it ([axes_on_trays.csv](data/axes_on_trays.csv), [tray_does.csv](inputs/tray_does.csv)). The largest gap is the ball screw: 42 of the 58 axes that have one come without a tray for it, mostly because their motor stands in line with the screw.

### Step by step

Nobody has measured these minutes. So there are three counts: a poor one, the expected one and the best one.

| Step | By hand, hours | Poor | Expected | Best | What stays with people |
|---|---:|---:|---:|---:|---|
| Rail onto its bar | 27.3 | 15.6 | 19.0 | 21.2 | Lay both in the nest |
| Make the rail straight | 21.0 | 3.4 | 5.9 | 8.4 | Set the bar straight in the machine |
| Bought linear unit | 29.2 | 2.1 | 4.2 | 6.4 | Screw it to the machine, put on a motor that stands in line |
| Bracket onto the carriage | 18.7 | 2.3 | 3.9 | 5.4 | Screw it to the machine |
| Pulleys | 10.4 | 2.2 | 3.6 | 4.7 | Lay the belt round them |
| Carriage onto the rail | 7.3 | 2.4 | 3.5 | 4.7 | Check the seals |
| Coupling | 9.7 | 1.5 | 2.5 | 4.1 | Glue the sleeve, set the gap |
| Small screws | 4.3 | 1.3 | 2.0 | 2.7 | Stand them in their plate |
| Ball screw and nut | 19.3 | 1.1 | 1.9 | 2.7 | All of it at 42 of 58 axes |
| Bearings of the screw | 7.7 | 1.1 | 1.6 | 1.9 | All of it at the same axes |
| Motor plate | 11.5 | 1.1 | 1.5 | 1.9 | All of it where no tray has a ball screw |
| Rack | 5.5 | 0.7 | 1.3 | 1.9 | Set it to the pinion |
| Everything else | 128.0 | 1.8 | 3.4 | 5.1 | Bars, bodies, gluing, setting in the machine |
| **Taken from people** | **300.0** | **36.5** | **54.3** | **71.1** | |
| Parts, screws and shims into nests and plates | | 6.4 | 4.2 | 2.9 | |
| 151 trays filled, carried, emptied, motors plugged in | | 34.4 | 23.8 | 15.7 | |
| Axes that come back, done again by hand | | 8.3 | 3.1 | 1.2 | |
| **Work round the cell** | | **49.1** | **31.1** | **19.8** | |
| **Falls away in a line** | | **-12.6** | **23.2** | **51.3** | |
| The first line only: somebody watches the first tray of each kind | | 29.6 | 17.8 | 9.5 | |

All steps are in [data/steps.csv](data/steps.csv). The shares have their reasons in [inputs/steps.csv](inputs/steps.csv), the minutes round the cell in [inputs/people.csv](inputs/people.csv).

## How it works

1. **Load.** A person lays the parts of one axis, or of half an axis, into plastic nests on a tray and stands the screws in a plate with holes. The tray goes into the lift.
2. **Fetch.** A hook pulls the tray in. There are two places: one tray waits while the other is worked on.
3. **Look.** A camera finds the holes.
4. **Set the rail.** The jaws press it against a ground edge in the nest, right beside each screw. The driver turns the screw until a ring has measured the right torque.
5. **Push on.** Carriage, bearings, motor plate, pulleys and cover. The motor feels the force. If something sticks, the cell stops and does not push harder.
6. **Screw from the side.** A second driver lies flat and turns the screws at the end of the axis.
7. **Run in.** The motor of the axis is plugged into the tray. The cell drives it to and fro twenty times, reads the friction from its current, and touches the carriage with a probe to find play and home position. A record goes with the axis.

![The same cell while it pushes a motor plate against the bearing block and the motor](../../docs/media/axis-drive.jpg)

It works with the bought parts that the plan of a line has today and with our own [linear units](../Linear/README.md).

## Nests

Each kind of tray needs its own set of nests: 75 kinds in a line. `src/lists.py` makes tray and moves from the model of an axis. [`src/nests.py`](src/nests.py) turns that into prints: it adds walls beside the parts, something under each part that would hang in the air, and a foot with two dowels and a screw. Then it plays every move of the tray against them, and leaves out what a tool or a part would touch. It writes a [drawing of every tray](build/nests.pdf) and the [list of the nests](data/nests.csv).

| | |
|---|---:|
| Axes in a line | 141 |
| Completely on trays, with something for people, not at all | 80, 44, 17 |
| Kinds of trays with nests | 75 |
| Nests | 341, of them 296 printed: 14.3 kg of PETG |
| Ground edges of steel, one for each length of rail | 45 |
| Nests in which a part could still slide to one side, because a tool needs the place of the wall | 92 |
| **Trays for one line** | **151** |

**The last number eats much of the value.** 97 axes need a tray of their own and 27 need two. Each tray takes a person about 9 minutes to fill, carry and empty.

Why an axis does not go on a tray, or not completely, stands beside it in [axes_on_trays.csv](data/axes_on_trays.csv).

## Bits, camera and levers

- **Bits.** Five places at the left edge of the table. Each bit carries a collar and stands on it. The latch over them has a keyhole for each bit: the bit comes down through the wide end and goes 13 mm along the tray, and the narrow end holds its collar back when the driver goes up. The next bit is taken from above and leaves the same way. The table stands still for all of it, because beside a full tray there is no room to go sideways. `src/bits.py` plays this for each place and lets no bit touch the latch where it must not. The second place stays free for the change, the third one is for the clamp screws.
- **Camera.** Two pins and two edges set it. A new camera looks at the same place again within about 0.3 mm (calculated).
- **What a newton metre is.** A person shows it to both torque rings with a lever of 100 mm and a weight of 1.0 or 2.6 kg that hangs beside the table. The same lever fits both drivers, and one block on a tray carries its rest and a roll for the upright one. A small lever with its weight fixed on it does the same for the motor of an axis.
- **Pen, socket, gauge.** The pen stands in the driver like a bit and marks the camera card. The socket takes the lock nut, and behind the nut it has room for the 12 mm of shaft that come through it. The gauge sets the collars on the bits.

Levers, pen and socket are loose parts with [their own sheets](bench/build/README.md). `src/bench.py` draws them and plays both levers on the cell: they turn by 25 degrees without touching anything.

**How the big lever goes on.** Table away (X -599), tools near the hatch (Y -120), upright driver 32 mm down. A person clamps the lever on through the hatch. On the upright driver its cap looks at the hatch, on the lying one it looks up. Then the hatch closes, and the upright driver turns the lever by 180 degrees. The tools drive over the place of the rest, and the table brings the rest under the lever, which stands 3 degrees higher until then. Last, the person hangs the weight on its string. All these moves are played without a hit. In the model a block of 80 mm finds its way from the hatch to the lever and to the weight. No hand has tried it.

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
| How long does it take for one line? | 30 hours, or 1.9 days with two shifts. All 71 kinds of trays are played with the simulated control program: 23.4 hours without a stop, 4 to 22 minutes for one tray. The trays with a ball screw had no room for the way of the nut and are drawn again, so this number will change |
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
| The cell, with freight and 20 % reserve | 5,630 |
| of this the platform with a rail | 1,170 |
| The lift for its trays | 620 |
| Bits, grease and wipes for one line | 70 |

What a line pays for work, with the cheapest crew that is ready in 30 days in 19 of 20 plans. Both sides may choose their crew:

| | Without the gauge cell | With the [gauge cell](../Gauge/README.md) |
|---|---:|---:|
| By hand | 187,222, crew of 6, 28.6 days | 185,680, crew of 6, 28.7 days |
| With the axis cell, first line | 187,061, crew of 6, 28.6 days | 185,452, crew of 6, 28.4 days |
| With the axis cell, later lines | 184,493, crew of 5, 29.9 days | 184,918, crew of 6, 28.4 days |
| With the axis cell, poor count, later lines | 188,050, crew of 6, 28.7 days | 186,468, crew of 6, 29.3 days |
| **Saved at the first line, after bits and grease** | **91** | **158** |
| **Saved at each later line** | **2,659** | **692** |

**So it needs about 3 to 10 lines to pay for itself, and with the poor count it never does.** The better number needs a crew of five that is ready after 29.9 of 30 days, and 60 plans cannot tell that for certain. With the same crew on both sides a later line saves about US$500 to 1,700.

**What would change that:** motors beside the screw and not in line with it, fewer kinds of rails, and two or three rails on one tray. None of it is drawn.

**With the other cells.** We also planned one line with the [mill cell](../Mill/README.md), the gauge cell and this cell at work together, and with two used mills instead of three. In 19 of 20 plans six people are ready after 28.6 days, and the line costs US$185,700 of pay. By hand it takes six people, 28.7 days and US$187,500, and without the axis cell six people, 28.7 days and US$186,800. If two [long mills](../LongMill/README.md) and a second mill cell replace the used mills too, it is 27.8 days and US$189,000, without the pieces that a milling shop makes. The numbers are in [all_cells.csv](../data/all_cells.csv), from `python design/src/all_cells.py`.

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

- **Its value rests on assumed minutes, and already with them it is small.** Time a person who fills ten trays and builds ten axes by hand before anybody orders a part (F160).
- **It can hurt people.** The jaws, the hook and the shutter pinch. The motor of the axis under test runs inside. A [safety circuit](electrical/README.md) is drawn now: a stop button, an open hatch, and an open shutter while the door of the lift is not locked cut the power of every motor, the one under test too (F161). None of 201 single faults defeats it in the simulation. Nothing is wired, and a competent person has to sign it. The cell stands 2 m high. People reach it from a platform with a rail on three sides, which stands on wheels in the aisle before the hatch. Nobody works from a ladder, and no hand reaches what moves while hatch and shutter are shut ([data/hand_reach.csv](data/hand_reach.csv), 126 ways, lengths of ISO 13857).
- **A full tray never goes through the hatch.** It weighs up to 15 kg. If it is stuck, the lift takes it down: hook and slides of the cell turn by hand, and the screw of the lift has a hexagon for a drill at its upper end ([how](../Lift/README.md)).
- **It may set rails worse than calculated.** The bow of new rails, the drag of a screw, the ground edge and the torque ring are assumptions (F162). Trial P29 checks them by hand on one nest, trial P30 the limits of the run-in on good and bad axes.
- **No competent person has signed a sheet.** [Drawings, cut list and order of assembly](build/README.md) of the cell and its [nests](build/nests.pdf) are there now.
- **The lists of moves are only simulated (F163).** Each tray is played in both places of the table, beside a full tray in the other one. If the shapes of the cell change, all trays count as not played. Where two bodies are meant to touch, like a bit in its screw, [inputs/may_touch.csv](inputs/may_touch.csv) says how deep and in which moves, and more counts as a hit. The control program is there: `src/lists.py` makes tray and moves from the model of an axis, the camera looks for the holes, and `../Control/simaxis.py` plays every list on the simulated cell, faults too. Of 141 kinds of axes it does 80 as far as the plan above gives them to the cell, 44 in part and 17 not at all.
- Many prices are guesses. The [wiring](electrical/README.md) is planned: 68 devices and 55 cables. It needs US$247 more than the prices above count, and the lift and this cell share a [cabinet](../Electrical/AxisCabinet/README.md).
- It is put together on a stand beside the line. Then four people or a stacker put it on the tunnel. Its four studs go into four holes of 9 mm in the plate there, which somebody has to drill.
- It stands on the base plate of N18 and shakes with it. Until the trials pass, the plan keeps the people.

## Files

| Path | What |
|---|---|
| [inputs/process.csv](inputs/process.csv) | Every assumption about screws, forces, rails and the run-in, with its reason. Change these |
| [inputs/steps.csv](inputs/steps.csv) and [people.csv](inputs/people.csv) | What the cell takes of each step, and what people need round it |
| [inputs/](inputs) | Prices, and which parts may touch, how deep and when |
| [`electrical/`](electrical/README.md) | Devices, wires, terminals, safety circuit, tests before the first start |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | The moves with six trays |
| `src/lists.py` | Tray and moves for every kind of axis of the line |
| `src/nests.py` | The nests of these trays as prints and drawings |
| [`build/`](build/README.md) | Sheets with tolerances, cut list, order of assembly, measuring list, nests |
| `src/work.py` | The count of steps, the hours of the cell, and 60 plans of the line for each case |
| `src/bench.py` | Levers, pen, socket and gauge, tables in `bench/` |
| `src/bits.py` | Plays the change of a bit at the rack |
| `src/draw.py` | The pictures |
| [data/](data) | Generated, do not change |

```sh
python design/Axis/src/cell.py                 # parts, screws, axes
python design/Axis/src/program.py              # moves
python design/Axis/src/lists.py                # trays and moves of all kinds. --play: all of them, about an hour. --check, --test: planted faults and ten strange axes
python design/Axis/src/nests.py                # nests of the trays that changed. --again: all, more than an hour. --check: is a tray without its drawing? --test
python design/Axis/src/nests.py --stl "rail 472 mm" FOLDER # the nests of one tray for the printer
python design/Axis/src/bench.py                # levers, pen and socket. --check, --test
python design/Axis/src/bits.py                 # the change of a bit in all five places. --test
python design/src/celltouch.py Axis            # do parts that may touch stand deeper in each other than they may? --table, --test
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
