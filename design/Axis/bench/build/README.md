# Building the levers, the pen and the socket of the axis cell

Drawings and tables for a workshop, calculated from the tables in [../data](../data). **Nothing has been built, and no competent person has signed a sheet.** Do not order parts before the open points of weight 1 are closed.

All files here are written by `python design/src/cellsheets.py` and read back by `python design/src/cellsheetcheck.py`. Change the cell, not these files.

## In this order

| | File | What it is for |
|---:|---|---|
| 1 | [open_points.csv](open_points.csv) | 9 places that do not work yet or need a decision, each with a proposal |
| 2 | [cut_list.csv](cut_list.csv) | Raw stock for 31 made parts, 8 kg to buy, and who makes them |
| 3 | [drawings.pdf](drawings.pdf) | 29 sheets for 33 parts, equal parts share one (30 pages) |
| 4 | [holes.csv](holes.csv) | The 55 holes and bores to make, and 0 that the bought parts must have |
| 5 | [inspection.csv](inspection.csv) | 14 sizes to measure, with limits and tool |
| 6 | [sequence.csv](sequence.csv) | 34 steps to put 33 parts together, with screws, torque and key |

## What to make

| Part | Pieces | Sheet | Made from | |
|---|---:|---:|---|---|
| Bit lever | 1 | 1 | EN AW-6082-T6 | for both drivers |
| Bit lever cap | 1 | 2 | EN AW-6082-T6 | clamps the lever on the holder of the bit, Ø13 |
| Bit lever rest | 1 | 3 | EN AW-6082-T6 | stands on a tray, two pins and three screws |
| Bit lever pin | 2 | 4 | dowel pin ISO 8734 6 m6 x 14, hardened | bought |
| Bit lever axle | 1 | 5 | dowel pin ISO 8734 8 m6 x 70, hardened | bought |
| Bit lever bearing | 1 | 6 | bearing 688 | bought |
| Bit lever roll | 1 | 7 | POM-C |  |
| Bit lever weight 1 | 1 | 8 | C45 bright | about 1.0 Nm |
| Bit lever weight 2 | 1 | 9 | C45 bright | about 2.5 Nm |
| Motor lever | 1 | 10 | EN AW-6082-T6 | for shafts of 8 and 5 mm |
| Motor lever weight | 1 | 11 | C45 bright | the half with the heads of the screws |
| Motor lever weight 2 | 1 | 12 | C45 bright | the half with the threads |
| Motor lever sleeve | 1 | 13 | EN AW-6082-T6 |  |
| Motor lever rest | 1 | 14 | POM-C |  |
| Card pen | 1 | 15 | C45 bright |  |
| Card pen tip | 1 | 16 | spring plunger M4 with a pin of 1.5 mm | bought. Order two |
| Lock nut socket | 2 | 17 | C45+QT | for M8 x 1. One as a spare |
| Lock nut socket M6 | 2 | 19 | C45+QT | for M6 x 0.75. One as a spare |
| Lock nut socket set screw | 8 | 18 | set screw ISO 4026 M5 x 6, 45H | bought, two for each socket and each key. The hexagon of 2.5 has to be 3 mm deep or more: measure it, short screws may have less |
| Long key | 2 | 20 | C45+QT | one as a spare |
| Long key tip | 2 | 21 | hexagon key ISO 2936, 2 mm, long | bought, one long key gives a long and a short tip |
| Short key | 2 | 22 | C45+QT | one as a spare |
| Short key tip | 2 | 23 | hexagon key ISO 2936, 2 mm, long | from the same long key |
| Screw guide 10 | 2 | 24 | PETG | for drives with a block of 40 mm, one on each tray that waits |
| Screw guide 8 | 2 | 25 | PETG | for drives with a block of 28 or 31 mm |
| Screw rest 40 | 2 | 26 | PETG |  |
| Screw rest 31 | 2 | 27 | PETG |  |
| Screw rest 28 | 2 | 28 | PETG |  |
| Collar gauge | 1 | 29 | POM-C |  |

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
- 9 points have a gate (weight 2): the order, the part, the step or the task in the column `gate` waits for the answer, all the rest goes on. Each names who settles it and what is done if the answer is bad. 0 are worth a look (weight 3).
- A key reaches every screw in the order of the sequence.
- 9 fixings exist in words only, such as "two M4". Their holes are on no sheet.
- Threads in bought parts are taken from the screws. Compare them with the maker's sheet before ordering.
- Not covered: cables, hoses, wiring, paint, the correction of flat sheets for their bend radius, the shape of moulds, and whether a screw is strong enough.
- A competent person has to check and sign the sheets, the fits and the torque values.
