# The long mill

A light milling machine with a bed of 2.4 metres. It makes the parts that are too big for the [mill cell](../Mill/README.md). **It has only been simulated. Nothing has been built, and it has not cut anything yet.** Do not order parts from these files.

![Computer drawing of the long mill without its housing, with bars, a plate and pallets on its bed](../../docs/media/long-mill.jpg)

**We calculated it against used mills, and used mills win.** A mill cell with two used mills is the cheapest mixture for one line: machines, pay and shop together US$249,500. With a long mill in place of one of them it is US$280,400, and a workshop without any used mill pays US$276,400 with one of each and US$286,400 with two. The [table](#a-line-without-used-mills) shows all of them. So build this mill only if you cannot get used machines, do not want to depend on them, or build many lines.

It stands beside the line, not in it. With its housing it takes 1.8 by 3.6 metres and weighs about 1,670 kg.

## What it is for

The mill cell makes 62 % of the milled and drilled pieces of a line. The rest needs used mills of several tonnes from outside, and a machinist day and night. With the long mill the two own machines together make about **80 %** of these pieces. An older plan said 96 %. It counted parts that no clamp holds, blanks that the spindle cannot pass, vices and a pit. We left out both of these: a used mill does that work in fewer hours of a person.

We compared it with other modules. The table is in [module_choice.csv](../../planning/module_choice.csv), and two of them were [worked out in detail](../../planning/studies/README.md).

| Module | What it would bring | Result |
|---|---|---|
| **Long mill** | Parts up to 2.4 m, bars up to 3 m, fewer used mills | **Drawn, but it does not pay for itself** |
| Cable maker | About US$410 a line, if cable is bought cheaply | Rejected |
| Assembly cell | 31 hours of a person for one line | Rejected |

What it brings is some independence: fewer used machines to look for, and long bars and plates without a mill of several tonnes.

## How it works

1. **Load.** Small blanks are clamped on pallets of the mill cell beside the machine, three pallets at a time. Large ones go straight on the bed through one of two sliding doors. There lie 20 strips with grooves and threads, one every 120 mm. [Small steel blocks](bed/build/README.md) with two jaws press long blanks from the side, and fingers hold thin plates from above. The spindle ends 73 mm above these strips, too high for a short cutter over a thin blank. So thin blanks stand on second strips, 30 mm higher ([F211](../../planning/findings.csv)). All their loads follow each other: a person puts the second strips on and takes them off once for each metal. Whatever is longer than 1.6 m comes in through a hatch at the back.
2. **Look for the blank.** A touch probe goes to each blank before anything cuts, as in the mill cell. Its receiver sits on the front wall and sees it at every place of the plan (calculated, the maker names neither angle nor range).
3. **Mill.** The head is the one of the mill cell: same spindle, same disc with 16 cutters. Here a bridge carries it along the bed, with a ball screw and an own motor on each side.
4. **Drill the ends.** Eight [angle heads](head/build/README.md) wait in a rack at the front. The spindle picks one up and drills into the ends of bars, up to 75 mm high.
5. **Turn a long bar.** A bar of more than 2.4 m is turned end for end and clamped again. The probe finds its new end.

The last two plates of the table lift out, and there is room for a frame of 845 x 640 x 400 mm in the pit below. The plan does not use it.

### A turntable in the pit

A table with a drive and a control of its own can stand there and turn a part under the cutter, for round seats, rings of holes and discs with lobes. We have not designed such a table. The mill is ready for one ([F237](../../planning/findings.csv)):

| At the socket beside the pit | From | Means |
|---|---|---|
| `go` | mill | 1: the cutter is all the way up, and the table may turn. 0: the table keeps doing what it does |
| `ready` | table | 1: it stands at its angle or turns evenly. It has to go to 0 when the table begins to move, within 10 seconds, and back to 1 within 5 minutes |
| 24 V behind both contactors | mill | Without it the table has to cut its own motor. A stop and an open door take it away |

In a milling program `M21` says that the part has to turn now. Each cutter begins with it, because a person may have been at the table between two cutters. The blank of such a program is the box round everything that turns, and the probe looks for it like for any other blank. `python design/Control/test_cells.py LongMill` plays such a load with stops, a missing table and wrong wires. A wire of these 24 V that touches another live one shows only in the yearly test of every contact, so the table needs a stop button of its own. **All of this is simulated. Whoever builds a table has to show that it stops when the 24 V go away.**

## What the simulation shows

| Question | Answer |
|---|---|
| How many parts can it make? | 767 pieces, on top of the 1,646 of the mill cell. 530 are left, and [elsewhere.csv](data/elsewhere.csv) names a machine for each: 482 go to the second used mill (188 hours), 31 to the first one (10 hours) and 17 to a shop with a wire. Most of them need a vice, find no place for a clamp, or need more metal than their plate has |
| How long does it take for one line? | 15.4 days, day and night. 217 hours of that are cutting. The bed is loaded 205 times, 53 of them to drill the ends of bars and 137 on second strips, and that takes a person 113 hours. Jobs that have no program yet come on top |
| Does every clamp find a place? | Yes, for all 1,460 clampings of these pieces, 171 times on a pallet: on a strip, in a groove, on its blank, and where no tool passes. Every cutter comes down to its blank and passes over all others. A second program reads the plan again |
| Does each piece go its way? | Yes. Each has a number, lies in one place only, and its sides come in the right order. The outline and the holes of a part come from two lists, and they are one piece of metal |
| Does anything collide? | No, in 6,913 moves with every cutter, the largest blanks, all angle heads and a bar of 3 m, and on none of the 205 loads with their real blanks, clamps and milling programs: the control program asks before each move whether the spindle passes (`Control/bedways.py`). A program of its own also played the 152 loads that lie flat, at 1,256,283 positions. It has not played the 53 loads with the ends of bars |
| Do its programs cut the right shape? | Yes, in all 148 outline programs of the plan, checked by a second reader. The drilling programs are written and read by a second program |
| Does its control program work? | On simulated hardware, yes: it reads all 205 loads of the plan with their real milling programs, and the machine would allow every move. Nine loads were played from end to end with every drive and sensor. It goes on after stops and power cuts, stops at 83 planted faults, and does not cut a second metal before a person has cleaned the bed |
| What happens when one motor of the bridge stops? | Calculated: when a screw jams, the program sees 0.2 mm between the two encoders after 2 ms, and a rail block gets 6,400 of the 9,000 N that we allow. When only the current is missing, the other motor pulls both sides, and the bridge stays square to 0.03 mm |
| Does it chatter? | Not in the model, also with 15 % less stiffness and less damping. At its softest place 2.2 N push the cutter aside by a thousandth of a millimetre |
| How exact is it? | Inside the general tolerance (ISO 2768-m), with little reserve on the smallest sizes. Errors over 2 m are only estimated |
| What does it cost? | About US$25,900 with cabinet, wires, freight and 20 % reserve |
| Do housing and doors stop a broken cutter? | By calculation, with a reserve of 1.25 at the weakest place. The method and its sources stand in [guard.csv](inputs/guard.csv). Somebody who may judge it has to sign |

### A line without used mills

Calculated with the plan of the whole line, 60 times each, with breakdowns and scrap. All sums in US$, for the first line that the machines make:

| Machines | Days, 19 times of 20 | Machines | Pay | Milling shop | Together |
|---|---:|---:|---:|---:|---:|
| **Mill cell and two used mills** | 28.5 | 48,200 | 200,837 | 0 | **249,000** |
| Three used mills, as planned today | 28.8 | 49,900 | 205,449 | 0 | 255,300 |
| Mill cell, long mill and two used mills | 27.4 | 74,000 | 194,831 | 0 | 268,800 |
| Mill cell, long mill and one used mill | 32.3 | 59,300 | 222,622 | 0 | 281,900 |
| Two mill cells and two long mills | 26.5 | 77,600 | 183,246 | 25,092 | 285,900 |
| Mill cell and long mill | 36.8 | 38,800 | 213,840 | 25,092 | 277,700 |

- **Keep used mills beside the mill cell.** That is the cheapest row. A long mill in place of the second used mill costs US$33,000 more and takes 3.8 days longer.
- **1,065 of about 5,300 milling and drilling jobs of a line leave both our mills.** A line without any used mill pays a shop about US$25,100 each time: 335 hours at US$75 (a guess), with the parts that the plan only knows by the size of their blank. They need a vice, leave no room for a clamp, are too wide or too thin, or have slots that no cutter reaches ([F158](../../planning/findings.csv)). We allow 100 hours, so this goal is missed.
- **One of each is not enough.** Without a used mill it takes 37 days with one of each, and 27 days with two.
- **The machines last for more than one line.** Their price counts once, pay and shop with each line. A long mill beside both used mills lowers the pay by about US$6,000 a line, so it pays for itself after 4 lines or so. That is a small difference of two large sums, and the runs differ by as much from each other.
- **The table still counts a used lathe.** The [lathe cell](../Lathe/README.md) is drawn to replace that one.
- **With gauge cell and axis cell as well**, pay is US$182,000, and six people are ready after 30.3 days, with the same work for the shop on top. Table: [all_cells.csv](../data/all_cells.csv). The lathe cell is still missing in that sum.
- **The first line keeps its used mills.** Somebody has to make the first long mill, and trials P26 to P28 must pass before anybody relies on it.

## What still comes from outside

- **Bought parts:** rails and ball screws of 3 m, tool holders, cutters, bearings, gears of the angle heads, drives and door locks.
- **The first spindle**, as for the mill cell. The own one fits too.
- **Material:** steel tube, aluminium plate, and sand with epoxy resin that fills the beams.

## Before anybody builds it

- **It can hurt people.** A person stands at an open door 1.5 m wide while a bridge of 200 kg stands beside them. The circuit for doors, hatch and emergency stop is drawn and simulated, and nobody has signed it ([F153](../../planning/findings.csv)).
- **It can burn.** It cuts aluminium and steel dry on the same bed. Each metal has its own four chip trays, a hose with an earth wire sucks at the cutter, and the program asks a person to clean and to change the trays between the metals (F154). A competent person has to judge the dust.
- [Drawings, cut lists and an order of assembly](build/README.md) exist. Wires, cabinet and control program are there, but no wire has been pulled and no motor has turned.
- **Its cables run in two chains, the hoses beside them in loops.** One chain lies in a tray at the left foot of the bed, the other one on the beam of the bridge. Motor cables lie on one side of the divider, encoders and sensors on the other. The upper run of the chain at the bed reaches 1.36 m without a support: ask its maker before you buy it.
- **To drill at the back, the spindle has to turn the other way**: an angle head has one shaft with a drill at each end, and one of the two always turns backwards.
- Nobody has tested what happens when one of the two motors of the bridge stops (F156). It is only calculated in [bridge.csv](../Control/cells/bridge.csv). Nobody has measured either how exact a bar is after it has been turned: if it is 0.3 mm too long, the error lies at its middle (F157).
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
| `../src/cellpallets.py` | `LongMill` plays every load of the plan with its real blanks. `../src/cellsight.py` asks whether the receiver sees the probe |
| `src/clamps.py` | Strips, blocks and fingers as parts, with their drawings in `bed/build` |
| `src/angle.py` | The angle head, with its drawings in `head/build` |
| `src/guard.py` | Housing, doors and hatch against a broken cutter |
| [build/](build/README.md) | Drawings, cut list, holes, order of assembly, measuring list |
| `src/saving.py` | Plans the line with and without used mills |
| `src/draw.py` | The picture above |
| [electrical/](electrical) | Wires, devices and channels, written by `design/src/cellwires.py`. The cabinet is [LongMillCabinet](../Electrical/LongMillCabinet/README.md) |
| [Control](../Control/START.md) | `run.py LongMill` runs it, `longbed.py` makes its loads, `disc.py` says which cutter stands where, `bridge.py` calculates its two motors |
| [data/](data) | Generated, do not change |

```sh
python design/LongMill/src/program.py --check          # writes parts and moves again
python design/LongMill/src/plan.py --check             # plans the bed and its clamps again
python design/LongMill/src/clamps.py --check           # strips, blocks and fingers
python design/src/cellpallets.py LongMill              # plays every load with its real blanks
python design/src/cellsight.py LongMill                # does the receiver see the probe everywhere
python design/LongMill/src/angle.py --check            # angle head
python design/LongMill/src/guard.py --check            # broken cutter
python design/src/cellsheets.py LongMill LongMill/bed LongMill/head   # drawings and lists
cd verify
cargo run --release -- mill long                       # collisions, screws, reach
cargo run --release -- models longmill long_chatter long_milling
cargo run --release -- mill stiff long                 # after a change of the machine: writes the safe depths
```

After `mill stiff long`, or when the programs of the line change, run `work.py`, `verify mill proof long`, then with `LongMill` behind it `sides.py`, `drillproof.py`, `outlineproof.py --new`, `space.py` and `faces.py` of `../Mill/src/`, then `../Control/bedfits.py --table FOLDER`, `bed.py FOLDER`, `plan.py`, `../Mill/src/shop.py` and `saving.py` in this order. FOLDER holds the milling programs, which are not in this repository. It takes more than an hour and needs the results of the mill cell.
