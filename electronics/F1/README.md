# F1 force button

A cap of hardened copper alloy stands over the round head of a small board. A force on its button bends its plate by some hundredths of a millimetre towards two coils in the copper. The processor compares both coils and gives 0.5 to 4.5 V, like the bought load button TE FX29.

> **Nobody has built or measured this sensor.** Everything here is drawn, calculated or simulated. It must not guard a person. [Use it at your own risk](../../DISCLAIMER.md).

![Panel of 12 force buttons, drawn from the files for the board maker](board.png)

| | |
|---|---|
| Needed for one factory | 35 pieces, three panels of 12: 44 N, 222 N, and one with 222 N and 890 N |
| Price of what it replaces | US$761.95 |
| One button | US$14.09 from a board house and a workshop, US$3.37 made here |
| Saving of one factory | US$255 bought from others, US$641 made here |
| Share of the price that is a guess | **60 %.** Nobody was asked for the milling (US$8) and for the alloy (US$0.50) |

Freight, tax, cable, new holders and work are not in it. The lines are in [savings.csv](savings.csv) and [parts.csv](parts.csv).

**The three DYHW-108 stay bought.** They have 8 mm across and 3.5 mm height. A cap of 19 mm does not go into their places, and a smaller coil sees too little.

## What it does

| | Simulated | Limit and where it comes from |
|---|---|---|
| Stress at 1.5 times the range | 0.91 of what the alloy bears | 1. The worst is the button of 890 N with the force 0.3 mm aside |
| Stress at twice the range | 0.94 of the strength | 1 |
| Error just after the calibration | below 0.4 % of the range | 1 %, TE sheet |
| Change between 15 and 35 °C | 0.5 % | 1 %, TE sheet |
| Noise, three sigma | 0.3 % | 0.8 %, TE sheet |
| Change on an uneven seat | 2.2 % of the force | 2.6 % |
| Worst place of the design | 0.88 of its room | 1, C-Receiver-adapter: 35 N on a button of 44 N |

The error of a bought FX29 without a tare is larger: its zero may lie anywhere from 0.3 to 0.7 V.

## How it is fitted

- **The force goes from the button through the cap into its foot ring, never through the board.** The ring of 16 to 19.05 mm stands 0.25 mm below the board. It needs a hard flat seat, not plastic, flat to 0.02 mm.
- Outside it has the diameter of the FX29 and 4.95 mm of height. The neck of the board leaves the ring on one side through a slot of 6.4 mm and carries a tail with the wires. The holders of the study have no room for it. [fit.csv](fit.csv) tells what each place needs.
- **The first line uses three:** one for 890 N under A-Datum-press, whose seat is drawn (`cell_seat` in `design/src/feeds.py`), and two for 44 N in the motor cell, for the pull of the wire and for the torque test. The bought TE FX29 fits the same seats and is the way back. Its maker names 36 weeks for the one of 44 N. The one of 111 N (FX293X-100A-0025-L, US$23 to 28) has the same housing and signal, and dealers had it in stock on 1 January 2027. In the motor cell it is good enough for seven of the ten wires (`design/Control/pull.py`). For M20, M15 and M15L somebody sets the pull with a spring scale at each new spool. In all other machines of the first line no program reads a load cell, so none is fitted ([F183](../../planning/findings.csv)). For later machines nobody has drawn the seats.
- In H003, H043, H097, H134, H145, H146 and H169 the holder of today goes past the cell and takes a part of the load, with the bought cell too.
- H203 and H204 carry two cells on top of each other in 9.9 mm.
- At 890 N the ball of a press leaves a dent in the button. Put a hard flat disc of 5 mm between both.

## How it is made

1. Three caps of [cap.pdf](cap.pdf): `cap_44`, `cap_222`, `cap_890`. A workshop cuts them from rod of 19.05 mm for the first line. H-Mill-drill can do it later, but it waits for the second line, and the mill cell is not exact enough. The thickness of the plate is the range: 0.40, 0.80 and 1.70 mm, ±0.02 mm. The calibration takes off what is left.
2. Panel through N16, N08 and N21. N21 puts the cap out of a pocket onto three pads with paste, see [cap.csv](cap.csv). All is soldered in one go in the oven.
3. N21 loads `f1test` into each button, reads both frequencies and the supply, then loads the program of its range. The names of the test plans are F1_44, F1_222 and F1_MIX.
4. A person breaks the panel apart.
5. N22 calibrates it, see [nest.csv](nest.csv):

| Step | What | C1 |
|---|---|---|
| 1 | feed 5 V, choose the reference: 49 N for the 44 N button, 981 N for the others | 0x0100 = 1, 0x0102 |
| 2 | who are you, wait 0.25 s | job 1 |
| 3 | nothing on the reference: tare | 0x0106 = 1 |
| 4 | force up in nine steps from 0 to 1.03 times the range, 0.1 s of rest at each. Only upwards. A table that ends below the range makes the button show an overload at its own full force | 0x0208 = 2, 0x020A = 6, job 2 for each point |
| 5 | turn the table so that the voltage is right | job 4 |
| 6 | store | job 3 |
| 7 | check at three forces | job 7 |

C1 needs 4.7 s for this. The moves of the press come on top.

## What fails or is not known

`verify` holds these results, see [force_button.rs](../../verify/src/models/force_button.rs).

- **More than half of the price is a guess**, see above.
- **Hysteresis, creep and endurance of the alloy at this thickness:** no data. The bought cell promises a million loads.
- **The solder of the three tabs** creeps. If it carried only a tenth of its share, the button would show 1.2 % more or less.
- **Noise of the amplifier is assumed:** 1 ns for each mark.
- Radio noise, touch and surges: not tested.
- The board checks nothing outside of itself: only N22 sees the voltage at OUT.
- For some kinds of parts nobody looked up whether they stand 260 °C.
- The program for the chip has been checked by the compiler, never loaded or run.

## Files

| | |
|---|---|
| `circuit.py`, `coil.csv`, `metal.csv`, `tracks.json` | parts, nets, coils, sizes of the cap, tracks |
| [bending.csv](bending.csv) | bending and stress for 1 N, from the brick model in [brick.rs](../../verify/src/physics/brick.rs) |
| [made/](made) | Gerber X2, holes, paste, places, nets, results of the board check |
| `cap_*.step`, [cap.pdf](cap.pdf), [cap.csv](cap.csv) | the caps, their mass and their place on the panels |
| [field.csv](field.csv), [big.csv](big.csv), `tests_*.csv`, [loader.json](loader.json), [the load card for panels](../panel_card.csv) | what N21 needs |
| [../coil/](../coil) | the program, shared with I1: `core` is tested on a computer, `chip` is built by CI |
| [../tools_coil](../tools_coil) | `panel.py` tracks, checks and files, `lists.py` lists and prices, `stand.py` test plans, `parts.py` printed and milled parts |
