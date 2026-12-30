# Building the tool clip of both mills

Drawings and tables for a workshop, calculated from the tables in [../data](../data). **Nothing has been built, and no competent person has signed a sheet.** Do not order parts before the open points of weight 1 are closed.

All files here are written by `python design/src/cellsheets.py` and read back by `python design/src/cellsheetcheck.py`. Change the cell, not these files.

## In this order

| | File | What it is for |
|---:|---|---|
| 1 | [open_points.csv](open_points.csv) | 2 places that do not work yet or need a decision, each with a proposal |
| 2 | [cut_list.csv](cut_list.csv) | Raw stock for 18 made parts, 0 kg to buy, and who makes them |
| 3 | [drawings.pdf](drawings.pdf) | 1 sheets for 1 parts, equal parts share one (2 pages) |
| 4 | [holes.csv](holes.csv) | The 15 holes and bores to make, and 0 that the bought parts must have |
| 5 | [inspection.csv](inspection.csv) | 2 sizes to measure, with limits and tool |
| 6 | [sequence.csv](sequence.csv) | 1 steps to put 1 parts together, with screws, torque and key |

## What to make

| Part | Pieces | Sheet | Made from | |
|---|---:|---:|---|---|
| Tool clip | 18 | 1 | POM-C natural | 16 stand in the disc of the mill cell, 2 are spares. The long mill takes another 18. Not the grade that leads off static charge: it is only half as stiff |

The steps in sequence.csv put one of each together.

All places are measured in mm from the lowest corner of the part, as it is drawn: x along its long side, y across it, z up.

`python design/src/cellsheets.py --check` says whether the files are older than the cell, by the fingerprints in [made_from.csv](made_from.csv).

## How the sizes were chosen

- Limits that matter stand on the sheets in the lines T1, T2 and so on, each with its reason. All other sizes follow the general tolerance at the foot of the sheet.
- The lines P1, P2 and so on are rows of equal pieces. The sections show the first of them.
- Who makes a part in the first line follows from its size, its folds and its fits, and from the limits of the machines in [cell_makers.csv](../../../inputs/cell_makers.csv).
- A hex key of ISO 2936 was tried on every screw with the parts that are already there, long arm, short arm or straight driver, with 60 degrees to turn.

## Still open

- **0 points stop the making or the assembly** (weight 1).
- 2 points have a gate (weight 2): the order, the part, the step or the task in the column `gate` waits for the answer, all the rest goes on. Each names who settles it and what is done if the answer is bad. 0 are worth a look (weight 3).
- A key reaches every screw in the order of the sequence.
- 2 fixings exist in words only, such as "two M4". Their holes are on no sheet.
- Threads in bought parts are taken from the screws. Compare them with the maker's sheet before ordering.
- Not covered: cables, hoses, wiring, paint, the correction of flat sheets for their bend radius, the shape of moulds, and whether a screw is strong enough.
- A competent person has to check and sign the sheets, the fits and the torque values.
