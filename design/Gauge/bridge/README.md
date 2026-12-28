# Boards at the hatches of the gauge cell

Four different bridge boards and four equal contact boards, calculated by [bridgeboards.py](../../src/bridgeboards.py) from the drawings of the cell and from [cell_codes.csv](../../inputs/cell_codes.csv). **Nothing has been built.**

| Board | Channel 1 joins springs | Channel 2 joins springs |
|---|---|---|
| `bridge_1`, hatch 1 from the left | 1 and 3 | 2 and 4 |
| `bridge_2`, hatch 2 from the left | 1 and 4 | 2 and 6 |
| `bridge_3`, hatch 3 from the left | 1 and 5 | 3 and 6 |
| `bridge_4`, hatch 4 from the left | 2 and 5 | 4 and 6 |

Springs and hatches count from the left for a person in the aisle. **The drawings show the copper side, and that looks into the machine: there spring 1 stands on the right.**

- [boards.pdf](boards.pdf): one drawing for each board, five times its size.
- `*.copper.gbr`, `*.edge.gbr`: copper and outline as Gerber files, for a board house or for a look.
- [paths.csv](paths.csv): ways of the middle of the cutter. [springs.csv](springs.csv): which copper each spring touches. [boards.csv](boards.csv): sizes and pieces.

## Make them

1. Take laminate FR-4 of 1.6 mm with 35 um of copper on one side, 100 x 70 mm for all eight. Fix it flat with double sided tape, copper up.
2. The mill cell cuts the gaps: cutter of 0.8 mm, 0.1 mm deep, 24,000 rpm. It drills the holes of the contact boards, then it cuts the outlines with a cutter of 2 mm. The programs are not here (finding F04). **The dust of glass fibre is bad for the lungs: suction on, and a mask for the person who takes the boards out.** N08 cannot do this work, it is the placing machine.
3. Take the burr off with a fine stone. Bare copper turns dark and then no longer conducts well: tin it in a bath for boards, or send the Gerber files to a board house and ask for gold.
4. Write the number of the hatch on the bare side.
5. Measure with an ohmmeter: the pairs of the table above and no others. More than 1 megaohm between the two channels, and from each to the edge.
6. Glue each bridge board into the pocket of its rail, copper to the inside, flush with the lower edge. Two part epoxy, no metal in it.
7. Contact board: push it over the six springs behind the contact block, solder springs and wires.
8. Hold each hatch in front of the springs of the next one: the cell must not start.

## What the check knows

It takes a full sheet of copper, removes what the cutter removes and follows the copper that is left. Every spring has to touch exactly one piece, also when a hatch hangs 1 mm beside its place or 1 mm too high or low. Live copper stays 0.7 mm away from the edge, because the rail is on earth. Gaps are 0.8 mm wide.

Not checked: how the tin wears under the springs. The boards are 38 x 9.5 mm.
