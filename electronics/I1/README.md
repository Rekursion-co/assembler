# I1 metal switch

A flat board of 14 x 42.5 mm that switches 24 V when metal comes near. It takes the place of the bought inductive switches Omron E2S-W15 and Autonics PR08-2DP. Two flat coils lie in the copper of the board. Metal in front of one of them makes it swing faster than the other, and the processor compares both.

> **Nobody has built or measured this board.** Everything here is drawn, calculated or simulated. It must not guard a person. [Use it at your own risk](../../DISCLAIMER.md).

![Panel of 16 switches, drawn from the files for the board maker](board.png)

| | |
|---|---|
| Needed for one factory | 27 pieces, two panels of 16 |
| Price of what it replaces | US$700.12 |
| One switch with holder and 1 m of cable | US$6.68 from a board house, US$3.71 made here |
| Saving of one factory | US$486 from a board house, US$581 made here |
| Share of the price that is a guess | 1.8 %. Another 65 % is the price of a similar thing |

Freight, tax, work and the screws are not in it. The lines are in [savings.csv](savings.csv) and [parts.csv](parts.csv).

## What it does

| | Simulated | Limit and where it comes from |
|---|---|---|
| Goes on at | 1.55 mm in front of the cover, steel of 8 x 8 x 1 mm | |
| Error of this distance, 15 to 35 °C, supply, calibration | 5.8 % | 15 %, Omron |
| Any steel holds it on up to | 1.96 mm | 2.02 mm, Omron |
| Any metal switches it on from | 1.50 mm | 1.40 mm, set distance of the PR08-2DP |
| Distance between on and off | 9.9 to 12.4 % | 3 to 20 %, IEC 60947-5-2 |
| Second switch 20 mm beside it | 1.9 % of change | 10 % |
| Flag of 30 degrees at 528 turns a minute | on for 9.0 ms, 0.9 ms late | the drive needs 1 ms, the bought switches work 1,000 times a second |
| Current | 22 mA | 60 mA in the nest of N22 |
| Output | 50 mA, 17 V at the lowest supply | 15 V, IEC 61131-2 |

It is protected against wrong polarity and against a short: two transistors limit the current to about 65 mA, and the program switches off for 100 ms.

**Two things are different from the bought switches.** Aluminium and stainless steel hold it on up to 2.2 mm. The bought ones see them only from much nearer. And metal on either side of the board counts, so nothing metallic may lie within 8 mm behind the coil.

## How it is fitted

The bottom of the board, the side with the five round pads, looks at the metal. A cover of 0.3 mm of plastic belongs between both: without it, aluminium that touches the board makes the coil too fast and the output goes off.

| Place | Part | How |
|---|---|---|
| 20 places of the E2S-W15 | `tray.step` | The board goes in with its coil end under two lips and snaps down behind two noses. Two countersunk screws M2.5 x 10 through its tongue, one cable tie. The bought switch is 19 x 5.5 x 5.5 mm and this one is longer, so each holder has to be drawn again. Six are, see below |
| 6 places of the PR08-2DP, at four turning axes | brackets I7 to I10, see below | A half disc sits on the shaft, and the board lies flat before its face |
| 1 place of the PR08-2DP, in the option E-Winder | `carrier.step` | The same tray with the head of a nylon screw M8 x 16 behind the coil. It takes the hole of 8.2 mm in the bracket of today. The board lies across the axis of the hole, with its face where the nose was |

[holder.pdf](holder.pdf) has the drawings, [fit.csv](fit.csv) each place. Wires go stripped by 5 mm into the three terminals: `+`, `0`, `S`.

**The first line uses twelve of them.** Six see that a part has arrived. Their heads are drawn in [holders/](holders/holders.pdf), made and checked by `python src/switchholder.py` in `design/`. The coil stands 1.2 mm in front of the part, nothing meets the head in any pose of the machine, and no metal lies within 8 mm behind the coil.

| Head | Place | Sees | What it says | The part is this far away otherwise |
|---|---|---|---|---:|
| I1 | A-Datum-press, Seat switch | Y truck | the truck has arrived | 425 mm |
| I2 | E-Drive, Park sensor | Keyed pallet | the pallet is there | 139 mm |
| I3 | E-Drive, Seat sensor | Keyed pallet | the pallet is there | 145 mm |
| I4 | H-Stock-saw, Encoded stop | Gauge mast | the gauge mast stands at the stop | 289.5 mm |
| I5 | L-Dispatch-station, Home switch | Arm | the arm is at home | 176 mm |
| I6 | N11, tray sensor | Belt carrier plate | the carrier has arrived | 273 mm |

At five of these places the bought switch, where the study put it, would not have seen its part at all: it stood 3 to 47 mm away and sees 1.6 mm ([F301](../../planning/findings.csv)).

**Six more give four turning axes their zero.** Half a disc of steel turns with the shaft. Its straight edge switches the board once in each turn. Bracket and disc are checked against every pose of the machine like the heads. The board lies 0.8 mm from the disc, so 0.5 mm of air stay above its cover. Set that with a feeler gauge.

| Bracket | Axis | Disc | Middle of the coil | The place moves by |
|---|---|---|---:|---:|
| I7, two boards | A-Service-holder R7 | on the shaft of each gearhead, below the pulley, radius 14 mm | 10 mm from the shaft | 0.39° |
| I8 | E-Drive R2 | on the spindle above its bearing tube, radius 24 mm | 20 mm | 0.31° |
| I9, two boards | H-Assembly-jig R7 | on top of each spindle, radius 14 mm | 10 mm | 0.42° |
| I10 | N11 R4 | below the pulley of the motor, radius 12 mm | 8 mm | 0.39° |

The last column is simulated: 10 degrees warmer or colder, 1 % of supply, the bracket grows, and three times the noise. The control allows 0.5° (`SLIP` in [ethercat.py](../../design/Control/ethercat.py)). At N11 a column stands 13 mm beside the shaft, so its disc cannot be larger. Its bracket hangs on two steel sleeves of 12 mm, because printed plastic grows five times as much as steel.

**The board goes off later than it goes on**, 1.1 to 2.8 degrees at these discs. Every inductive switch does that. The program that looks for zero has to come from the same side each time. It does not do so yet: see the note at F127 in [findings.csv](../../planning/findings.csv).

Six places of the first line keep the bought E2S-W15 because our board does not fit: four fingers of A-Service-holder are 10 mm wide, two hooks of H-Finger-jig 8 x 5 mm. [first_sensors.csv](../../planning/first_sensors.csv) has every place with its reason.

## How it is made

1. Panel through N16, N08, N09 and N21 like every board. All parts are soldered in the oven.
2. N21 loads `i1test` into each switch, reads both frequencies, the supply and the output, then loads `i1`. See [tests.csv](tests.csv).
3. A person breaks the panel apart.
4. N22 calibrates it by [setting.csv](setting.csv) and [nest.csv](nest.csv):

| Step | What | C1 |
|---|---|---|
| 1 | feed 24 V, wait 0.2 s | register 0x0100 = 2 |
| 2 | who are you | job 1 |
| 3 | steel target of 8 x 8 mm to 0.2, 0.4 ... 6 mm above the bare board, last point 20 mm. Take care: distance between target and board, no cover | value in 0x0204 in nm, job 2 for each point |
| 4 | store the table | job 3 |
| 5 | limits: raw numbers of the points 1.85 and 2.03 mm | 0x0204, 0x0206, job 6 |
| 6 | check: target from 3 mm down to 1.5 mm and up again. 0x0020 and 0x0022 show where the output changed | |

C1 needs 4.2 s for this. The moves of the press come on top.

## What fails or is not known

`verify` holds these results, see [metal_switch.rs](../../verify/src/models/metal_switch.rs).

- **Noise of the amplifier is assumed:** 1 ns for each mark. The test in N21 reads the spread of each piece.
- **Radio noise, touch and surges:** the coil is an open aerial for 12 MHz. Nobody has tested it against IEC 60947-5-2.
- **The output transistor in a short:** no curve for pulses of 0.75 ms was found for the MMBT5401.
- **Aluminium near the places:** at the six heads of the first line the program looks at every part that moves past. For the other places nobody has.
- For 18 kinds of parts nobody looked up whether they stand 260 °C.
- Plastic on the coil changes both frequencies a little. By estimate this moves the distance by 0.05 mm. Not simulated.
- The program for the chip has been checked by the compiler, never loaded or run.

## Files

| | |
|---|---|
| `circuit.py`, `coil.csv`, `tracks.json` | parts, nets, coils, tracks |
| [made/](made) | Gerber X2, holes, paste, places, nets, results of the board check |
| [field.csv](field.csv), [big.csv](big.csv), [tests.csv](tests.csv), [loader.json](loader.json), [the load card for panels](../panel_card.csv) | what N21 needs |
| [nest.csv](nest.csv), [setting.csv](setting.csv) | what N22 needs |
| [../coil/](../coil) | the program, shared with F1: `core` is tested on a computer, `chip` is built by CI |
| [../tools_coil](../tools_coil) | `panel.py` tracks, checks and files, `lists.py` lists and prices, `stand.py` test plans, `parts.py` printed and milled parts |
