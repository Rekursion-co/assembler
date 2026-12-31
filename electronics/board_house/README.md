# Files for a board house

Made by `python electronics/positions.py`. Do not edit. **No board house has seen these files, and no board has been built.**

| Board | Places | Parts | Copper and holes | Parts without a number of the shop LCSC |
|---|---|---|---|---|
| R1-M | [R1-M_positions.csv](R1-M_positions.csv), 297 parts | [R1-M_parts.csv](R1-M_parts.csv), 38 kinds | [R1/made](../R1/made): `*.gbr`, `holes*.drl` | none |
| R1-MV | [R1-MV_positions.csv](R1-MV_positions.csv), 302 parts | [R1-MV_parts.csv](R1-MV_parts.csv), 39 kinds | [R1/made](../R1/made): `*.gbr`, `holes*.drl` | none |
| R1-N | [R1-N_positions.csv](R1-N_positions.csv), 253 parts | [R1-N_parts.csv](R1-N_parts.csv), 29 kinds | [R1/made](../R1/made): `*.gbr`, `holes*.drl` | none |
| D4 | [D4_positions.csv](D4_positions.csv), 464 parts | [D4_parts.csv](D4_parts.csv), 38 kinds | [D4/made](../D4/made): `*.gbr`, `holes*.drl` | none |
| C1 | [C1_positions.csv](C1_positions.csv), 133 parts | [C1_parts.csv](C1_parts.csv), 30 kinds | [C1/made](../C1/made): `*.gbr`, `holes*.drl` | 009296003202906 |
| G1-panel | [G1-panel_positions.csv](G1-panel_positions.csv), 673 parts | [G1-panel_parts.csv](G1-panel_parts.csv), 22 kinds | [G1/made](../G1/made): `*.gbr`, `holes*.drl` | 709296001017006 |
| T1-panel | [T1-panel_positions.csv](T1-panel_positions.csv), 421 parts | [T1-panel_parts.csv](T1-panel_parts.csv), 27 kinds | [T1/made](../T1/made): `*.gbr`, `holes*.drl` | 709296001017006 |
| I1-panel | [I1-panel_positions.csv](I1-panel_positions.csv), 512 parts | [I1-panel_parts.csv](I1-panel_parts.csv), 20 kinds | [I1/made](../I1/made): `*.gbr`, `holes*.drl` | 009296003202906 |
| F1-panel | [F1-panel_positions.csv](F1-panel_positions.csv), 408 parts | [F1-panel_parts.csv](F1-panel_parts.csv), 20 kinds | [F1/made](../F1/made): `*.gbr`, `holes*.drl` | 009296003202906 |
| A15-panel | [A15-panel_positions.csv](A15-panel_positions.csv), 430 parts | [A15-panel_parts.csv](A15-panel_parts.csv), 23 kinds | [A15/made](../A15/made): `*.gbr`, `holes*.drl` | B2040WS |
| M36-panel | [M36-panel_positions.csv](M36-panel_positions.csv), 551 parts | [M36-panel_parts.csv](M36-panel_parts.csv), 21 kinds | [M36/made](../M36/made): `*.gbr`, `holes*.drl` | none |
| E1-panel | [E1-panel_positions.csv](E1-panel_positions.csv), 339 parts | [E1-panel_parts.csv](E1-panel_parts.csv), 6 kinds | [E1/made](../E1/made): `*.gbr`, `holes*.drl` | none |

The first line needs these boards. How many: [order.csv](../../design/FirstLine/order.csv), group *own boards*. The letter: [Letter.md](../../design/FirstLine/Papers/Quotes/Letter.md).

- Four layers, 160 x 120 mm, 2.0 mm thick. All parts are on top. G1, T1, I1, F1, A15, M36 and E1 are panels with many small boards.
- F1: the metal caps are not on the list of the board house. They are soldered on here, see [F1](../F1/README.md).
- x and y are mm from the middle of the board, like in the Gerber and drill files. Rotation is anticlockwise, seen from the side with the parts.
- **The turn of a part with a mark has to be checked.** Each board house counts from the way in which the part lies in its tape. The list of parts says *look at the mark* for each of them. Ask for the picture that the house makes before it starts, and compare it with the white print and with `made/netlist.csv`.
- R1-M, R1-MV and R1-N are the same bare board with other parts.
- C1 for the probe of the gauge cell: take R49 off after its test, see [C1/gauge](../C1/gauge/README.md).
- Numbers of the shop were read in December 2026. Stock and price change.

Then load the programs: [PROGRAMS.md](../PROGRAMS.md).
