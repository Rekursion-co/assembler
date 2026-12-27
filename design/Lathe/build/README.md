# Building the lathe cell

Drawings and tables for a workshop, calculated from the tables in [../data](../data). **Nothing has been built, and no competent person has signed a sheet.** Do not order parts before the open points of weight 1 are closed.

All files here are written by `python design/src/cellsheets.py` and read back by `python design/src/cellsheetcheck.py`. Change the cell, not these files.

## In this order

| | File | What it is for |
|---:|---|---|
| 1 | [open_points.csv](open_points.csv) | 129 places that do not work yet or need a decision, each with a proposal |
| 2 | [cut_list.csv](cut_list.csv) | Raw stock for 61 made parts, 239 kg to buy, and who makes them |
| 3 | [drawings.pdf](drawings.pdf) | 56 sheets for 61 parts, equal parts share one (56 pages) |
| 4 | [holes.csv](holes.csv) | The 422 holes and bores to make, and 184 that the bought parts must have |
| 5 | [inspection.csv](inspection.csv) | 57 sizes to measure, with limits and tool |
| 6 | [sequence.csv](sequence.csv) | 164 steps to put 152 parts together, with screws, torque and key |

All places are measured in mm from the lowest corner of the part, as it stands in the cell: x along the aisle, y across it, z up.

`python design/src/cellsheets.py --check` says whether the files are older than the cell, by the fingerprints in [made_from.csv](made_from.csv).

## How the sizes were chosen

- Clearance holes, core holes and head pockets are the ones that the brackets of the line have.
- Shafts are h6. Seats are H6 for bearings of a screw or spindle, N7 where a bearing is pressed in, G7 where it slides, and H7 for the rest.
- Slots and holes with less than 0.6 mm of play get +0.1/0, and pins that run in them 0/-0.1. This is an assumption.
- The torque is the one for steel or aluminium in the lists of the brackets.
- A hex key of ISO 2936 was tried on every screw with the parts that are already there, long arm, short arm or straight driver, with 60 degrees to turn.

## Still open

- **39 points stop the making or the assembly** (weight 1): head hits a neighbour (14), screw too long (11), no key reaches (4), bore closed at both ends (3), rail holes do not match (2), bearing can creep along its bore (1), hole breaks out (1), part falls apart (1), screw does not go in (1), two holes meet (1).
- 65 points have to be settled before parts are ordered (weight 2), 25 are worth a look (weight 3).
- In 4 steps of the sequence a key does not reach all screws.
- 39 fixings exist in words only, such as "two M4". Their holes are on no sheet.
- Threads in bought parts are taken from the screws. Compare them with the maker's sheet before ordering.
- Not covered: cables, hoses, wiring, paint, the bend radius of sheet parts, the shape of moulds, and whether a screw is strong enough.
- A competent person has to check and sign the sheets, the fits and the torque values.
