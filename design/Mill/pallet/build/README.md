# Building the pallets of the mill cell

Drawings and tables for a workshop, calculated from the tables in [../data](../data). **Nothing has been built, and no competent person has signed a sheet.** Do not order parts before the open points of weight 1 are closed.

All files here are written by `python design/src/cellsheets.py` and read back by `python design/src/cellsheetcheck.py`. Change the cell, not these files.

## In this order

| | File | What it is for |
|---:|---|---|
| 1 | [open_points.csv](open_points.csv) | 4 places that do not work yet or need a decision, each with a proposal |
| 2 | [cut_list.csv](cut_list.csv) | Raw stock for 781 made parts, 79 kg to buy, and who makes them |
| 3 | [drawings.pdf](drawings.pdf) | 6 sheets for 50 parts, equal parts share one (7 pages) |
| 4 | [holes.csv](holes.csv) | The 23 holes and bores to make, and 0 that the bought parts must have |
| 4 | [patterns.csv](patterns.csv) | 441 places of holes, pockets and grooves that stand in rows. A sheet has one line for a whole row, a program for a machine can read the places from here |
| 5 | [inspection.csv](inspection.csv) | 35 sizes to measure, with limits and tool |
| 6 | [sequence.csv](sequence.csv) | 50 steps to put 50 parts together, with screws, torque and key |

## What to make

| Part | Pieces | Sheet | Made from | |
|---|---:|---:|---|---|
| Pallet | 6 | 1 | EN AW-6082-T651 | three stand in the cell, three are loaded outside |
| Front stop | 6 | 2 | C45+QT | one stays on each pallet |
| Bar | 32 | 4 | C45+QT | a load needs one to nine bars, 3.1 in the mean. Six pallets that follow each other need at most 32, so none is to spare |
| Jaw | 736 | 5 | C45 bright | 23 in each bar. Make 760, they are small and get lost |
| Clamp screw | 736 | 6 | screw ISO 4028 M6 x 12, 45H | bought, 23 in each bar |
| Board | 1 | 3 | POM-C | an example and not part of this order: boards are cut when the blanks are known |

The steps in sequence.csv put one of each together, with the 23 jaws of one bar.

All places are measured in mm from the lowest corner of the part, as it is drawn: x along its long side, y across it, z up.

`python design/src/cellsheets.py --check` says whether the files are older than the cell, by the fingerprints in [made_from.csv](made_from.csv).

## How the sizes were chosen

- Limits that matter stand on the sheets in the lines T1, T2 and so on, each with its reason. All other sizes follow the general tolerance at the foot of the sheet.
- The lines P1, P2 and so on are rows of equal pieces. The sections show the first of them.
- Who makes a part in the first line follows from its size, its folds and its fits, and from the limits of the machines in [cell_makers.csv](../../../inputs/cell_makers.csv).
- A hex key of ISO 2936 was tried on every screw with the parts that are already there, long arm, short arm or straight driver, with 60 degrees to turn.

## Still open

- **0 points stop the making or the assembly** (weight 1).
- 4 points have a gate (weight 2): the order, the part, the step or the task in the column `gate` waits for the answer, all the rest goes on. Each names who settles it and what is done if the answer is bad. 0 are worth a look (weight 3). 3 of weight 2 are questions that only a maker, a trial or a signature can answer, each with whom to ask.
- A key reaches every screw in the order of the sequence.
- 1 fixings exist in words only, such as "two M4". Their holes are on no sheet.
- Threads in bought parts are taken from the screws. Compare them with the maker's sheet before ordering.
- Not covered: cables, hoses, wiring, paint, the correction of flat sheets for their bend radius, the shape of moulds, and whether a screw is strong enough.
- A competent person has to check and sign the sheets, the fits and the torque values.
