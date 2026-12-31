# Building the axis cell

Drawings and tables for a workshop, calculated from the tables in [../data](../data). **Nothing has been built, and no competent person has signed a sheet.** Do not order parts before the open points of weight 1 are closed.

All files here are written by `python design/src/cellsheets.py` and read back by `python design/src/cellsheetcheck.py`. Change the cell, not these files.

## In this order

| | File | What it is for |
|---:|---|---|
| 1 | [open_points.csv](open_points.csv) | 14 places that do not work yet or need a decision, each with a proposal |
| 2 | [cut_list.csv](cut_list.csv) | Raw stock for 157 made parts, 82 kg to buy, and who makes them |
| 3 | [drawings.pdf](drawings.pdf) | 126 sheets for 163 parts, equal parts share one (128 pages). 6 of them are bought screws with ends of our own: send the page with the order |
| 4 | [holes.csv](holes.csv) | The 1,154 holes and bores to make, and 334 that the bought parts must have |
| 4 | [marked.csv](marked.csv) | 1 line of holes that nobody can draw before the bought part is there: put it in its place, mark, drill. With the room behind each |
| 4 | [welds.csv](welds.csv) | 49 seams with size, length, filler, order, and what is milled afterwards |
| 4 | [patterns.csv](patterns.csv) | 90 places of holes, pockets and grooves that stand in rows. A sheet has one line for a whole row, a program for a machine can read the places from here |
| 5 | [inspection.csv](inspection.csv) | 97 sizes to measure, with limits and tool |
| 6 | [sequence.csv](sequence.csv) | 388 steps to put 352 parts together, with screws, torque and key |

**On the bench.** The whole cell is put together and tried on a stand beside the line. Then four people or a stacker put it on the tunnel from the aisle, its four studs into the holes in the plate there. It weighs about 84 kg without trays.

All places are measured in mm from the lowest corner of the part, as it stands in the cell: x along the aisle, y across it, z up.

`python design/src/cellsheets.py --check` says whether the files are older than the cell, by the fingerprints in [made_from.csv](made_from.csv).

## How the sizes were chosen

- Clearance holes, core holes and head pockets are the ones that the brackets of the line have.
- Shafts are h6. Seats are H6 for bearings of a screw or spindle, N7 where a bearing is pressed in, G7 where it slides, and H7 for the rest.
- Slots and holes with less than 0.6 mm of play get +0.1/0, and pins that run in them 0/-0.1. This is an assumption.
- The torque is the one for steel or aluminium in the lists of the brackets.
- Who makes a part in the first line follows from its size, its folds and its fits, and from the limits of the machines in [cell_makers.csv](../../inputs/cell_makers.csv).
- A hex key of ISO 2936 was tried on every screw with the parts that are already there, long arm, short arm or straight driver, with 60 degrees to turn.

## Still open

- **0 points stop the making or the assembly** (weight 1).
- 9 points have a gate (weight 2): the order, the part, the step or the task in the column `gate` waits for the answer, all the rest goes on. Each names who settles it and what is done if the answer is bad. 5 are worth a look (weight 3). 5 of weight 2 are questions that only a maker, a trial or a signature can answer, each with whom to ask.
- A key reaches every screw in the order of the sequence.
- 4 fixings exist in words only, such as "two M4". Their holes are on no sheet.
- Threads in bought parts are taken from the screws. Compare them with the maker's sheet before ordering.
- Not covered: cables, hoses, wiring, paint, the correction of flat sheets for their bend radius, the shape of moulds, and whether a screw is strong enough.
- A competent person has to check and sign the sheets, the fits and the torque values.
