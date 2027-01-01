# The axis cell

A small robot that puts the straight axes of the machines together: rail, carriage, screw, bearing and motor plate. It turns every screw with a set torque, runs the finished axis in and writes a record. Until now people do all of it by hand. **It has only been simulated. Nothing has been built, and it has not turned a single screw yet.** Do not order parts from these files.

![Computer drawing of the axis cell without its housing: four legs, a table with two places for trays, a portal with gripper, two screwdrivers and a probe, and the hook that fetches a tray from the lift](../../docs/media/axis-cell.jpg)

It stands in the south-west over the crane of [N18](../Machines/N18/README.md), 2 m above the floor, where nothing stood before. A [lift](../Lift/README.md) outside the guard brings the trays up. It weighs 84 kg, and at most 114 kg with two trays of 15 kg.

## What it is worth

**Our advice is not to build it now, and to think again before a fourth line or so.** It saves US$240 to 4,000 of pay in a later line and at most US$800 in the first one, and costs about US$10,300 with its lift, cabinet and wires. So it pays for itself after three lines at best, and after 5 to 43 with the same number of people as before. All of that rests on minutes that nobody has measured ([F160](../../planning/findings.csv)).

For the first line, people need about 428 hours for the axes and drives of its machines. That is more than for any other work at the benches. We looked at it step by step, instead of guessing a share:

| | Hours for one line |
|---|---:|
| Everything at axes and drives | 428 |
| Small bought sliders, turning drives and feeders. The cell takes none of them | 128 |
| The rest: 300 hours at straight axes. Of these the cell takes | **68** |
| Work that comes new: filling nests and trays, plugging in, emptying, doing some again | 31 |
| **Hours that really fall away** | **37** |

That is 9 % of the 428 hours. A first guess was 60 %. A step counts only if a tray of that axis really does it ([axes_on_trays.csv](data/axes_on_trays.csv), [tray_does.csv](inputs/tray_does.csv)). With the trays of an earlier version only 23 hours fell away. Then three rails came on one tray, drives with the motor in line got a tray of their own, and now 46 of the 58 axes with a ball screw have a tray for it, not 16.

### Step by step

Nobody has measured these minutes. So there are three counts: a poor one, the expected one and the best one.

| Step | By hand, hours | Poor | Expected | Best | What stays with people |
|---|---:|---:|---:|---:|---|
| Rail onto its bar | 27.3 | 15.6 | 19.0 | 21.2 | Lay both in the nest |
| Make the rail straight | 21.0 | 3.4 | 5.9 | 8.4 | Set the bar straight in the machine |
| Ball screw and nut | 19.3 | 3.1 | 5.4 | 7.7 | Screw the holder of the nut to what it moves, set both blocks in line. All of it at 12 of 58 axes |
| Pulleys | 10.4 | 3.0 | 4.9 | 6.4 | Lay the belt round them |
| Bearings of the screw | 7.7 | 3.1 | 4.6 | 5.5 | All of it at the same 12 axes |
| Bought linear unit | 29.2 | 2.2 | 4.3 | 6.5 | Screw it to the machine, put on a motor that stands in line |
| Motor plate | 11.5 | 3.1 | 4.3 | 5.5 | Plug the motor in. The four screws of a motor in line |
| Bracket onto the carriage | 18.7 | 2.3 | 3.9 | 5.4 | Screw it to the machine |
| Carriage onto the rail | 7.3 | 2.4 | 3.5 | 4.7 | Check the seals |
| Coupling | 9.7 | 2.1 | 3.5 | 5.7 | Glue the sleeve, set the gap |
| Small screws | 4.3 | 1.4 | 2.1 | 2.8 | Stand them in their plate |
| Rack | 5.5 | 0.7 | 1.3 | 1.9 | Set it to the pinion |
| Everything else | 128.0 | 2.6 | 5.4 | 8.2 | Bars, bodies, gluing, setting in the machine |
| **Taken from people** | **300.0** | **44.8** | **68.1** | **89.9** | |
| Parts, screws and shims into nests and plates | | 8.1 | 5.7 | 3.9 | |
| 137 trays filled, carried, emptied, motors plugged in | | 33.2 | 22.5 | 14.5 | |
| Axes that come back, done again by hand | | 8.6 | 3.2 | 1.3 | |
| **Work round the cell** | | **50.0** | **31.4** | **19.7** | |
| **Falls away in a line** | | **-5.2** | **36.7** | **70.2** | |
| The first line only: somebody watches the first tray of each kind | | 12.1 | 7.3 | 3.9 | |

All steps are in [data/steps.csv](data/steps.csv). The shares have their reasons in [inputs/steps.csv](inputs/steps.csv), the minutes round the cell in [inputs/people.csv](inputs/people.csv).

## How it works

1. **Load.** A person lays the parts of one axis, or of half an axis, into plastic nests on a tray and stands the screws in a plate with holes. Rails MGN9 go three on one tray. The tray goes into the lift.
2. **Fetch.** A hook pulls the tray in. There are two places: one tray waits while the other is worked on.
3. **Look.** A camera finds the holes. On a tray with three rails it looks at all of them before the first screw is turned. So two rails in the wrong lanes are noticed in time.
4. **Set the rail.** The jaws press it against a ground edge in the nest, right beside each screw. The driver turns the screw until a ring has measured the right torque.
5. **Push on.** Carriage, bearings, motor plate, pulleys and cover. The motor feels the force. If something sticks, the cell stops and does not push harder.
6. **Screw from the side.** A second driver lies flat and turns the screws at the end of the axis.
7. **Run in.** The motor of the axis is plugged into the tray. The cell looks for the home mark at the motor, drives the axis to and fro twenty times and reads the friction from its current. Then the axis comes to a probe that waits behind the carriage. That shows play and home position. A record goes with the axis.

![The same cell while it pushes a motor plate against the bearing block and the motor](../../docs/media/axis-drive.jpg)

It works with the bought parts that the plan of a line has today and with our own [linear units](../Linear/README.md).

## Trays

| Tray | What the cell does on it |
|---|---|
| Three rails MGN9 | Three lanes, each with rail, bar, block and bracket. One set of nests serves every length from 54 to 472 mm, because all rails begin at the same stop. A lane may stay empty |
| Drive in line | Bearings, lock nut, housing round the coupling with four screws from inside, motor with its coupling, both clamp screws. A printed guide holds the four screws while a long key turns them, and the jaws pull it out again. The four screws of the motor stay with people: they are reached from the other side only |
| Drive with its motor beside it | Bearings, lock nut, motor plate, both pulleys with their belt, cover |
| Bought linear unit | Both clamp screws of the coupling, pulleys, run-in |
| Rail MGN12, rack | One on a tray |

**The run-in needs its way.** An axis goes over its whole stroke while it lies in the tray, and up to 12 mm further if the probe is not there. Until December 2026 no check had looked at that, and the probe stood on the wrong side of the carriage ([F221](../../planning/findings.csv)). Now `src/lists.py` lays the way of each run-in against everything on the tray, and compares its numbers with those of the control program.

**What a person sets.** On a drive the loose rest goes under the end of the screw. On a bought unit the home switch sits so that 2.5 mm are left before the end of its way (assumption).

## Nests

A set of nests often serves several trays: 29 sets for the 77 kinds of trays of a line. `src/lists.py` makes tray and moves from the model of an axis and from the [drawing of its screw](../Stages/ball_screws.csv). [`src/nests.py`](src/nests.py) turns that into prints: it adds walls beside the parts, something under each part that would hang in the air, and a foot with two dowels and a screw. Then it plays every tray of the set against them, and leaves out what a tool or a part would touch. It writes a [drawing of every set](build/nests.pdf) and the [list of the nests](data/nests.csv).

| | |
|---|---:|
| Axes in a line | 141 |
| Completely on trays, with something for people, not at all | 92, 37 and 12 |
| Kinds of trays | 77 |
| Sets of nests | 29 |
| Nests, with the one for the camera card | 162 |
| Nests in which a part could still slide to one side, because a tool needs the place of the wall | 64 |
| **Trays for one line** | **137** |

Rails, drives and units of one axis lie on trays of their own, so an axis with a drive needs two. Which load carries what stands in [loads.csv](data/loads.csv). Why an axis does not go on a tray, or not completely, stands beside it in [axes_on_trays.csv](data/axes_on_trays.csv).

## Bits, camera and levers

- **Bits.** Five places at the left edge of the table. Each bit carries a collar and stands on it. The latch over them has a keyhole for each bit: the bit comes down through the wide end and goes 13 mm along the tray, and the narrow end holds its collar back when the driver goes up. The next bit is taken from above and leaves the same way. The table stands still for all of it, because beside a full tray there is no room to go sideways. `src/bits.py` plays this for each place and lets no bit touch the latch where it must not. The second place stays free for the change, the third one is for the clamp screws.
- **Camera.** Two pins and two edges set it. A new camera looks at the same place again within about 0.3 mm (calculated).
- **What a newton metre is.** A person shows it to both torque rings with a lever of 100 mm and a weight of 1.0 or 2.6 kg that hangs beside the table. The same lever fits both drivers, and one block on a tray carries its rest and a roll for the upright one. Its upper edge is lower beside the axis, because a cable of the upright driver hangs there, and its lower edge is cut as well, so that it balances on its axis. A small lever with its weight fixed on it does the same for the motor of an axis.
- **Pen, sockets, keys, gauge.** The pen stands in the driver like a bit and marks the camera card. Two sockets take the lock nuts M8 x 1 and M6 x 0.75. Behind the nut they have room for the 22 mm of shaft that come through it. A long key reaches the screws inside the housing of a coupling, a short one goes through its window. The gauge sets the collars on the bits.

Levers, pen, sockets, keys, screw guides and rests are loose parts with [their own sheets](bench/build/README.md). `src/bench.py` draws them and plays both levers on the cell: they turn by 25 degrees without touching anything.

**How the big lever goes on.** Table away (X -599), tools near the hatch (Y -120), upright driver 32 mm down. A person clamps the lever on through the hatch. On the upright driver its cap looks at the hatch, on the lying one it looks up. Then the hatch closes, and the upright driver turns the lever by 180 degrees. The tools drive over the place of the rest, and the table brings the rest under the lever, which stands 3 degrees higher until then. Last, the person hangs the weight on its string. All these moves are played without a hit. In the model a block of 80 mm finds its way from the hatch to the lever and to the weight. No hand has tried it.

## What fits

| | |
|---|---|
| Tray | 690 x 300 mm, 15 kg with everything on it |
| Longest rail | 640 mm |
| Screws | M3 and M4, from above and from one end. Lock nuts M8 x 1 and M6 x 0.75 |
| Axes in one line | 141, of which 129 on 77 kinds of trays |

**M5 and larger stay with people.** They need 5.5 Nm, more than the bought gear may carry. The lying driver reaches 3.5 Nm.

## What the simulation shows

| Question | Answer |
|---|---|
| How long does it take for one line? | 27.6 hours for 137 trays, played with the control program on a simulated cell. With breakdowns that is 35 hours, or 2.2 days with two shifts |
| Does anything collide? | No, in 2,261 moves with eight trays |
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
| The cell, with freight and 20 % reserve | 5,340 |
| of this the platform with a rail | 1,170 |
| The lift for its trays | 620 |
| Cabinet, wires, computer and safety circuit of both, over what the lines above have in them ([list](../Electrical/AxisCabinet/README.md)) | 4,330 |
| **Together** | **10,300** |
| Bits, grease and wipes for one line | 70 |

What a line pays for work, with the cheapest crew that is ready in 30 days in 19 of 20 plans. Both sides may choose their crew:

| | Without the gauge cell | With the [gauge cell](../Gauge/README.md) |
|---|---:|---:|
| By hand | 188,014, crew of 6, 28.6 days | 186,327, crew of 6, 28.5 days |
| With the axis cell, first line | 188,038, crew of 6, 28.5 days | 185,415, crew of 6, 28.4 days |
| With the axis cell, later lines | 187,705, crew of 6, 28.4 days | 182,277, crew of 5, 29.9 days |
| With the axis cell, poor count, later lines | 188,843, crew of 6, 28.6 days | 186,739, crew of 6, 28.6 days |
| **Saved at the first line, after bits and grease** | **-94** | **842** |
| **Saved at each later line** | **239** | **3,980** |

**Whether it pays depends on a few tenths of a day.** Beside the gauge cell a crew of five is ready after 29.9 of 30 days. So a later line needs one person less and saves nearly US$4,000, and the price comes back after three lines. Without the gauge cell the same five people need 30.3 days. So a sixth person comes, only about US$240 of the saving is left, and the price comes back after 43 lines. The plan before this one differed by one small part, had 29.9 days there too and said three lines. 60 plans cannot tell such a difference, so nobody should count on the good case. With the same crew on both sides a later line saves US$240 to 2,400, and that takes 5 to 43 lines. With the poor count the cell never pays. An earlier version of this page left out cabinet and wires and said two lines.

**With the other cells.** We also planned one line with the [mill cell](../Mill/README.md), the gauge cell and this cell at work together, and with two used mills instead of three. In 19 of 20 plans six people are ready after 28.5 days, and the line costs US$186,100 of pay. Without the axis cell six people need 28.7 days and US$187,800. **So here the cell saves only about US$1,700 a line.** Five people need 30.3 days with it, and 30 are allowed. An earlier plan had five people ready after 29.6 days, and then the cell saved US$3,900. If two [long mills](../LongMill/README.md) and a second mill cell replace the used mills too, six people are ready after 29.4 days for US$181,200, and a milling shop asks about US$22,300 on top. The numbers are in [all_cells.csv](../data/all_cells.csv), from `python design/src/all_cells.py`.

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

- **Its value rests on assumed minutes.** Time a person who fills ten trays and builds ten axes by hand before anybody orders a part (F160). That costs a day and ten printed nests, and it decides more than any further drawing.
- **It can hurt people.** The jaws, the hook and the shutter pinch. The motor of the axis under test runs inside. A [safety circuit](electrical/README.md) is drawn now: a stop button, an open hatch, and an open shutter while the door of the lift is not locked cut the power of every motor, the one under test too (F161). None of 201 single faults defeats it in the simulation. Nothing is wired, and a competent person has to sign it. The cell stands 2 m high. People reach it from a platform with a rail on three sides, which stands on wheels in the aisle before the hatch. Nobody works from a ladder, and no hand reaches what moves while hatch and shutter are shut ([data/hand_reach.csv](data/hand_reach.csv), 126 ways, lengths of ISO 13857).
- **A full tray never goes through the hatch.** It weighs up to 15 kg. If it is stuck, the lift takes it down: hook and slides of the cell turn by hand, and the screw of the lift has a hexagon for a drill at its upper end ([how](../Lift/README.md)).
- **It may set rails worse than calculated.** The bow of new rails, the drag of a screw, the ground edge and the torque ring are assumptions (F162). Trial P29 checks them by hand on one nest, trial P30 the limits of the run-in on good and bad axes.
- **No competent person has signed a sheet.** [Drawings, cut list and order of assembly](build/README.md) of the cell and its [nests](build/nests.pdf) are there now.
- **The lists of moves are only simulated (F163).** All 77 kinds of trays of a line and six more are played in both places of the table, beside a full tray in the other one: 604,476 positions, and no body meets another. If the shapes of the cell change, all trays count as not played. Where two bodies are meant to touch, like a bit in its screw, [inputs/may_touch.csv](inputs/may_touch.csv) says how deep and in which moves, and more counts as a hit. The control program is there: `src/lists.py` makes tray and moves from the model of an axis, the camera looks for the holes, and `../Control/simaxis.py` plays every list on the simulated cell, faults too. Of 141 axes it does 92 as far as the plan above gives them to the cell, 37 in part and 12 not at all.
- Many prices are guesses. The [wiring](electrical/README.md) is planned: 68 devices and 55 cables. The lift and this cell share a [cabinet](../Electrical/AxisCabinet/README.md).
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
| `src/program.py` | The moves with eight trays |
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
python design/Axis/src/nests.py --stl "rails MGN9, three lanes" FOLDER # the nests of one set for the printer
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
