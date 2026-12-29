# The long mill

A light milling machine with a bed of 2.4 metres. It makes the parts that are too big for the [mill cell](../Mill/README.md). **It has only been simulated. Nothing has been built, and it has not cut anything yet.** Do not order parts from these files.

![Computer drawing of the long mill without its housing, with bars, a plate and pallets on its bed](../../docs/media/long-mill.jpg)

It stands beside the line, not in it. With its housing it takes 1.8 by 3.6 metres and weighs about 1,670 kg.

## Why a second mill comes next

The mill cell makes 70 % of the milled and drilled pieces of a line. The rest needs used mills of several tonnes from outside, and a machinist day and night. With the long mill the two own machines together make **96 %** of these pieces.

We compared it with other modules. The table is in [module_choice.csv](../../planning/module_choice.csv), and two of them were [worked out in detail](../../planning/studies/README.md).

| Module | What it would bring | Result |
|---|---|---|
| **Long mill** | No used mill any more, parts up to 2.4 m, bars up to 3 m | **Chosen** |
| Cable maker | About US$410 a line, if cable is bought cheaply | Rejected |
| Assembly cell | 31 hours of a person for one line | Rejected |

**It does not save money.** Two mill cells and two long mills cost about US$69,200, the three used mills that they replace US$49,900. What they bring is independence: no search for used machines, and every later workshop can be equipped with parts from the first one.

## How it works

1. **Load.** Small blanks are clamped on pallets of the mill cell beside the machine, three pallets at a time. Large ones go straight on the bed through one of two sliding doors. There lie 20 strips with grooves and threads, one every 120 mm. [Small steel blocks](bed/build/README.md) with two jaws press long blanks from the side, and fingers hold thin plates from above. The spindle ends 73 mm above these strips, too high for a short cutter over a thin blank. So thin blanks stand on second strips, 30 mm higher ([F211](../../planning/findings.csv)). All their loads follow each other: a person puts the second strips on and takes them off once for each metal. Whatever is too small for them is clamped in two vices. Whatever is longer than 1.6 m comes in through a hatch at the back.
2. **Mill.** The head is the one of the mill cell: same spindle, same disc with 16 cutters. Here a bridge carries it along the bed, with a ball screw and an own motor on each side.
3. **Drill the ends.** Eight [angle heads](head/build/README.md) wait in a rack at the front. The spindle picks one up and drills into the ends of bars, up to 75 mm high.
4. **Turn a long bar.** A bar of more than 2.4 m is turned end for end and clamped again. A pin in a hole that is there already finds the place.
5. **Tall frames.** The last two plates of the table lift out. A welded base of up to 845 x 640 x 400 mm stands in the pit below.

## What the simulation shows

| Question | Answer |
|---|---|
| How many parts can it make? | 1,086 pieces, on top of the 1,889 of the mill cell. 122 are left, 60 of them because no clamp finds a place: small pads 2 mm thick, slim thin plates, plates wider than 620 mm, and plates with holes all along the edge. Tubes of the frame count here, which have holes but no program |
| How long does it take for one line? | 22.7 days, day and night, if one machine does it all. 342 hours of that are cutting. The bed is loaded 303 times, 143 of them on second strips, and that takes a person 151 hours. Jobs that have no program yet come on top, so a line needs two machines |
| Does every clamp find a place? | Yes, for all 2,010 clampings of these pieces: on a strip, in a groove, on its blank, and where no tool passes. Every cutter comes down to its blank and past both of its sides. A second program reads the plan again |
| Does anything collide? | No, in 4,705 moves with every cutter, the largest blanks, all angle heads and a bar of 3 m |
| Do its programs cut the right shape? | Yes, in all 241 outline programs of the plan, checked by a second reader. The drilling programs are only timed. The converter of the mill cell writes and proves such programs, but has not run for this mill yet |
| Does its control program work? | On simulated hardware: it runs loads for both metals, goes on after stops and power cuts, stops at 83 planted faults, and does not cut a second metal before a person has cleaned the bed. Counted before the strips were moved, 89 of 285 loads could run, 56 more waited for a list of moves for the ends of bars, 53 for tall bases and 40 for the vices. This is counted again with the final places of the blanks |
| What happens when one motor of the bridge stops? | Calculated: when a screw jams, the program sees 0.2 mm between the two encoders after 2 ms, and a rail block gets 6,400 of the 9,000 N that we allow. When only the current is missing, the other motor pulls both sides, and the bridge stays square to 0.03 mm |
| Does it chatter? | Not in the model, also with 15 % less stiffness and less damping. At its softest place 2.2 N push the cutter aside by a thousandth of a millimetre |
| How exact is it? | Inside the general tolerance (ISO 2768-m), with little reserve on the smallest sizes. Errors over 2 m are only estimated |
| What does it cost? | About US$23,300 with freight and 20 % reserve |
| Do housing and doors stop a broken cutter? | By calculation, with a reserve of 1.25 at the weakest place. The method and its sources stand in [guard.csv](inputs/guard.csv). Somebody who may judge it has to sign |

### A line without used mills

Calculated with the plan of the whole line, 60 times each, with breakdowns and scrap:

| Machines | Days, 19 times of 20 | Machinist | Pay |
|---|---|---|---|
| Three used mills, as planned today | 28.5 | 498 h | US$197,400 |
| Mill cell and two used mills | 26.7 | 451 h | US$188,900 |
| Mill cell, long mill and one used mill | 27.9 | 483 h | US$197,500 |
| Mill cell and long mill | 41.7 | 274 h | US$251,200 |
| **Two mill cells and two long mills** | 26.8 | 153 h | US$192,100 |

- **In the second row the pay is a little lower than on the page of the mill cell.** Here the cell also takes small jobs without a program, as in the rows below it.
- **One of each is not enough.** Without a used mill it takes two mill cells and two long mills.
- **Pay hardly changes.** The machinist only comes by day, but more helpers load the machines. That is tight: the lathe alone runs for about 135 hours, and the same person sets up the mills.
- **343 parts still come from a milling shop**, about 77 hours of work or US$5,800 for each line (guess: US$75 an hour). They are too wide, have slots that no cutter reaches, or leave no room for a clamp ([F158](../../planning/findings.csv)).
- **The table still counts a used lathe.** The [lathe cell](../Lathe/README.md) is drawn to replace that one. With it a workshop would need no used machine tool any more.
- **With gauge cell and axis cell as well**, pay falls to US$186,100, and six people are ready after 27.6 days. Table: [all_cells.csv](../data/all_cells.csv). The lathe cell is still missing in that sum.
- **The first line keeps its used mills.** Somebody has to make the first long mill, and trials P26 to P28 must pass before anybody relies on it.

## What still comes from outside

- **Bought parts:** rails and ball screws of 3 m, tool holders, cutters, bearings, gears of the angle heads, drives and door locks.
- **The first spindle**, as for the mill cell. The own one fits too.
- **Material:** steel tube, aluminium plate, and sand with epoxy resin that fills the beams.

## Before anybody builds it

- **It can hurt people.** A person stands at an open door 1.5 m wide while a bridge of 200 kg stands beside them. The circuit for doors, hatch and emergency stop is drawn and simulated, and nobody has signed it ([F153](../../planning/findings.csv)).
- **It can burn.** It cuts aluminium and steel dry on the same bed. Each metal has its own four chip trays, a hose with an earth wire sucks at the cutter, and the program asks a person to clean and to change the trays between the metals (F154). A competent person has to judge the dust.
- [Drawings, cut lists and an order of assembly](build/README.md) exist. The programs for the ends of bars, for tall bases and for the vices are missing (F155). Wires, cabinet and control program are there, but no wire has been pulled and no motor has turned.
- **Its cables run in two chains, the hoses beside them in loops.** One chain lies in a tray at the left foot of the bed, the other one on the beam of the bridge. Motor cables lie on one side of the divider, encoders and sensors on the other. The upper run of the chain at the bed reaches 1.36 m without a support: ask its maker before you buy it.
- **To drill at the back, the spindle has to turn the other way**: an angle head has one shaft with a drill at each end, and one of the two always turns backwards.
- Nobody has tested what happens when one of the two motors of the bridge stops (F156). It is only calculated in [bridge.csv](../Control/cells/bridge.csv). Nobody has measured either, or how exact a bar is after it has been turned (F157).
- **The places of the blanks are not final.** The plan keeps blanks apart, but it does not know yet that the nose of the spindle is wider than the cutter. It can hit a higher blank beside the one it cuts, on up to 111 loads ([F214](../../planning/findings.csv)). A blank that only gets holes may also stand where the X axis ends before the hole.
- The clamps of the bed are calculated, not tried ([F172](../../planning/findings.csv)). Trial P16 pulls on clamped blanks.
- Most prices are guesses.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Change these: process values, long cutters, angle heads, prices. Metals and short cutters come from [Mill/inputs](../Mill/inputs) |
| `src/machine.py` | Parts, screws and axes |
| `src/program.py` | Every move: cutters, angle heads, the largest blanks, loading |
| `src/work.py` | Turns the programs of the line into programs for this mill, and times them |
| `src/bed.py` | Where a tool passes low beside a blank, and where a clamp may stand |
| `src/plan.py` | Puts the blanks on the bed, load by load, with the place of every clamp |
| `src/clamps.py` | Strips, blocks and fingers as parts, with their drawings in `bed/build` |
| `src/angle.py` | The angle head, with its drawings in `head/build` |
| `src/guard.py` | Housing, doors and hatch against a broken cutter |
| [build/](build/README.md) | Drawings, cut list, holes, order of assembly, measuring list |
| `src/saving.py` | Plans the line with and without used mills |
| `src/draw.py` | The picture above |
| [electrical/](electrical) | Wires, devices and channels, written by `design/src/cellwires.py`. The cabinet is [AxisCabinet](../Electrical/AxisCabinet/README.md) |
| [Control](../Control/START.md) | `run.py LongMill` runs it, `longbed.py` makes its loads, `disc.py` says which cutter stands where, `bridge.py` calculates its two motors |
| [data/](data) | Generated, do not change |

```sh
python design/LongMill/src/program.py --check          # writes parts and moves again
python design/LongMill/src/plan.py --check             # plans the bed and its clamps again
python design/LongMill/src/clamps.py --check           # strips, blocks and fingers
python design/LongMill/src/angle.py --check            # angle head
python design/LongMill/src/guard.py --check            # broken cutter
python design/src/cellsheets.py LongMill LongMill/bed LongMill/head   # drawings and lists
cd verify
cargo run --release -- mill long                       # collisions, screws, reach
cargo run --release -- models longmill long_chatter long_milling
cargo run --release -- mill stiff long                 # after a change of the machine: writes the safe depths
```

After `mill stiff long`, or when the programs of the line change, run `work.py`, `verify mill proof long`, `bed.py`, `plan.py` and `saving.py` in this order. It takes about a quarter of an hour and needs the results of the mill cell.
