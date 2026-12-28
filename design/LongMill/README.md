# The long mill

A light milling machine with a bed of 2.4 metres. It makes the parts that are too big for the [mill cell](../Mill/README.md). **It has only been simulated. Nothing has been built, and it has not cut anything yet.** Do not order parts from these files.

![Computer drawing of the long mill without its housing, with bars, a plate and pallets on its bed](../../docs/media/long-mill.jpg)

It stands beside the line, not in it. With its housing it takes 1.8 by 3.6 metres and weighs about 1,520 kg.

## Why a second mill comes next

The mill cell makes 70 % of the milled and drilled pieces of a line. The rest needs used mills of several tonnes from outside, and a machinist day and night. With the long mill the two own machines together make **98 %** of these pieces.

We compared it with other modules. The table is in [module_choice.csv](../../planning/module_choice.csv), and two of them were [worked out in detail](../../planning/studies/README.md).

| Module | What it would bring | Result |
|---|---|---|
| **Long mill** | No used mill any more, parts up to 2.4 m, bars up to 3 m | **Chosen** |
| Cable maker | About US$410 a line, if cable is bought cheaply | Rejected |
| Assembly cell | 31 hours of a person for one line | Rejected |

**It does not save money.** Two mill cells and two long mills cost about US$68,100, the three used mills that they replace US$49,900. What they bring is independence: no search for used machines, and every later workshop can be equipped with parts from the first one.

## How it works

1. **Load.** Small blanks are clamped on pallets of the mill cell beside the machine. Large ones go straight on the bed through one of two sliding doors. Whatever is longer than 1.6 m comes in through a hatch at the back.
2. **Mill.** The head is the one of the mill cell: same spindle, same disc with 16 cutters. Here a bridge carries it along the bed, with a ball screw and an own motor on each side.
3. **Drill the ends.** Eight angle heads wait in a rack at the front. The spindle picks one up and drills into the ends of bars, up to 75 mm high.
4. **Turn a long bar.** A bar of more than 2.4 m is turned end for end and clamped again. A pin in a hole that is there already finds the place.
5. **Tall frames.** The last two plates of the table lift out. A welded base of up to 845 x 640 x 400 mm stands in the pit below.

## What the simulation shows

| Question | Answer |
|---|---|
| How many parts can it make? | 1,146 pieces, on top of the 1,890 of the mill cell. 64 are left. Tubes of the frame count here, which have holes but no program |
| How long does it take for one line? | 20 days, day and night, if one machine does it all. 347 hours of that are cutting. Jobs that have no program yet come on top, so a line needs two machines |
| Does anything collide? | No, in 4,695 moves with every cutter, the largest blanks, all angle heads and a bar of 3 m |
| Do its programs cut the right shape? | Yes, in all 241 outline programs of the plan, checked by a second reader. The drilling programs are only timed. The converter of the mill cell writes and proves such programs, but has not run for this mill yet |
| Does it chatter? | Not in the model, also with 15 % less stiffness and less damping. At its softest place 2.2 N push the cutter aside by a thousandth of a millimetre |
| How exact is it? | Inside the general tolerance (ISO 2768-m), with little reserve on the smallest sizes. Errors over 2 m are only estimated |
| What does it cost? | About US$21,600 with freight and 20 % reserve |

### A line without used mills

Calculated with the plan of the whole line, 60 times each, with breakdowns and scrap:

| Machines | Days, 19 times of 20 | Machinist | Pay |
|---|---|---|---|
| Three used mills, as planned today | 27.8 | 497 h | US$195,800 |
| Mill cell and two used mills | 27.3 | 451 h | US$189,300 |
| Mill cell, long mill and one used mill | 27.9 | 476 h | US$193,500 |
| Mill cell and long mill | 39.6 | 259 h | US$245,600 |
| **Two mill cells and two long mills** | 27.3 | 148 h | US$186,300 |

- **In the second row the pay is a little lower than on the page of the mill cell.** Here the cell also takes small jobs without a program, as in the rows below it.
- **One of each is not enough.** Without a used mill it takes two mill cells and two long mills.
- **Pay hardly changes.** The machinist only comes by day, but more helpers load the machines. That is tight: the lathe alone runs for about 135 hours, and the same person sets up the mills.
- **285 parts still come from a milling shop**, about 70 hours of work or US$5,300 for each line (guess: US$75 an hour). They are too wide, or have slots that no cutter reaches ([F158](../../planning/findings.csv)).
- **The table still counts a used lathe.** The [lathe cell](../Lathe/README.md) is drawn to replace that one. With it a workshop would need no used machine tool any more.
- **With gauge cell and axis cell as well**, pay falls to US$175,400, and six people are ready after 27.5 days. Table: [all_cells.csv](../data/all_cells.csv). The lathe cell is still missing in that sum.
- **The first line keeps its used mills.** Somebody has to make the first long mill, and trials P26 to P28 must pass before anybody relies on it.

## What still comes from outside

- **Bought parts:** rails and ball screws of 3 m, tool holders, cutters, bearings, gears of the angle heads, drives and door locks.
- **The first spindle**, as for the mill cell. The own one fits too.
- **Material:** steel tube, aluminium plate, and sand with epoxy resin that fills the beams.

## Before anybody builds it

- **It can hurt people.** A person stands at an open door 1.7 m wide while a bridge of 200 kg stands beside them. The circuit for doors, hatch and emergency stop is not designed ([F153](../../planning/findings.csv)).
- **It can burn.** It cuts aluminium and steel dry on the same bed. Clean between the metals (F154).
- Drawings, wiring, a control program and the drilling programs are missing (F155).
- Nobody has tested what happens when one of the two motors of the bridge stops (F156), or how exact a bar is after it has been turned (F157).
- Nobody has shown that every clamp finds a place on the bed ([F172](../../planning/findings.csv)). In the mill cell that was a real fault.
- Most prices are guesses.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Change these: process values, long cutters, angle heads, prices. Metals and short cutters come from [Mill/inputs](../Mill/inputs) |
| `src/machine.py` | Parts, screws and axes |
| `src/program.py` | Every move: cutters, angle heads, the largest blanks, loading |
| `src/work.py` | Turns the programs of the line into programs for this mill, and times them |
| `src/plan.py` | Puts the blanks on the bed, load by load |
| `src/saving.py` | Plans the line with and without used mills |
| `src/draw.py` | The picture above |
| [data/](data) | Generated, do not change |

```sh
python design/LongMill/src/program.py --check          # writes parts and moves again
cd verify
cargo run --release -- mill long                       # collisions, screws, reach
cargo run --release -- models longmill long_chatter long_milling
cargo run --release -- mill stiff long                 # after a change of the machine: writes the safe depths
```

After `mill stiff long`, or when the programs of the line change, run `work.py`, `verify mill proof long`, `plan.py` and `saving.py` in this order. It takes about ten minutes and needs the results of the mill cell.
