# Rules for our own sensors

[N22](../design/Modules/N22/README.md) is a small calibrating machine. It works alone on a bench, or it stands in the board finisher N21 where the tape cassette stands otherwise and N21 lays the sensors in. All kinds share what stands here, so that one nest, one card and one program serve them all.

> **Nothing here has been built or tested.** [Use it at your own risk](../DISCLAIMER.md).

## Which sensors

| Kind | Takes the place of | Pieces in one line | Signal |
|---|---|---:|---|
| T1 distance, laser triangulation. Variants 30, 25, 60 and 100 mm | HG-C1030-P (8), ILD1220-10 (3), ILD1220-50 (1), HG-C1100-P (1) | 13 | as the bought one: 0 to 5 V, for ILD1220 4 to 20 mA |
| G1 light gate: sender and receiver, and a version that looks at a surface | EX-19B-PN (36 pairs), EX-14A-PN (13) | 49 | 24 V PNP, same logic |
| I1 metal switch | E2S-W15 (20), PR08-2DP (7) | 27 | 24 V PNP, normally open |
| F1 force button | FX293X 44, 222 and 890 N (35), DYHW-108 (3) | 38 | 0.5 to 4.5 V as FX29 |

Same place, same holes, same direction, same signal. No bracket and no line of the control program changes. The bought sensor stays the way back.

None of them may guard a person. Door switches, light curtains and stop circuits stay bought and approved.

## How they are made

1. **Panel.** Boards of 160 x 120 x 2.0 mm as in [README.md](README.md), many sensors on one panel, held by small tabs with rows of holes. Paste, small parts, oven: N16, N08, N09. Large parts before the oven: N21.
2. **Program and first test.** N21 puts its 64 probes on the test field of the panel, loads all programs and tests each sensor on the panel. Every sensor has its own SWDIO there. SWCLK, supply and 0 V are shared. One [load card](panel_card.csv) serves all four kinds: its switches join the small computer of N21 with one sensor after the other.
3. **Assembly.** N21 sets lenses, holders, discs and caps from pockets, before or after the oven. Nothing is soldered by hand.
4. **Break out.** A person breaks the panel at its tabs and puts the sensors into inserts for the pocket plate of N21, or beside the bench.
5. **Calibration.** N21 takes one sensor after another from the tray and lays it into the nest of N22. On a bench a person does it. N22 calibrates it. Its number and table are stored in the sensor and in a file.
6. **Fitting.** A person fixes the sensor in the line and pushes three stripped wires into spring terminals. No plug, no cable at the sensor before that.

## What N21 and N22 can do

| | |
|---|---|
| Part on the nozzle | at most 25 x 25 x 22 mm and 25 g. T1 as a whole may be up to 46 x 26 x 21 mm and 25 g |
| Place | within 0.10 mm, 0.15 mm in the worst case |
| Push with the nozzle | at most 5 N. The holder of the nozzle has a spring |
| Way of the sled | the sensor moves, the target stands. 204 mm along y, in steps of 2.5 um, read by a glass scale of 1 um |
| Target for distance | plate of aluminium oxide, 20 x 29 x 2 mm, matt white, 18 to 140 mm in front of T1. The way is known to 3 um over 10 mm |
| Light | two chosen G1 look down from the crosshead, a sender and a receiver, 100 mm above a gate in the nest. Beside them hangs a matt white card of 36 x 26 mm. Nothing is changed by hand |
| Press | straight down, 0 to 980 N in steps below 1 N, or 0 to 49 N in steps below 0.1 N |
| Target for metal | steel S235 of 8 x 8 x 1 mm below the press, moved up and down in steps below 1 um |
| Reference for force | bought cells of 981 N with a certificate (0.03 % of full scale) and of 49 N (2.5 g) |
| Air | 20 to 30 °C, measured by the sensor itself |

## The nest

The sensor lies with the bottom of its board on the nest. Five spring contacts press from below with about 3 N together. A lever with a spring holds it from above with about 5 N. A cam opens the lever when the sled comes to the place where sensors are laid in. The nest is plastic, so there is no metal within 20 mm below the sensor.

| Contact | Net |
|---|---|
| 1 | +24 V (18 to 30 V), for F1 5 V. A sensor may take 55 mA, from 55 to 76 mA the card switches off |
| 2 | 0 V |
| 3 | OUT, the signal of the sensor |
| 4 | CAL, the wire for calibration |
| 5 | free, or a second signal (4 to 20 mA of T1) |

Pads on the **bottom** of the board: round, 1.6 mm, pitch 2.54 mm, in one row along x. The middle of pad 3 is the zero point: x from pad 1 to pad 5, y towards the target, z up from the bottom of the board. `nest.csv` of each kind tells where all this is: `variant,what,x_mm,y_mm,z_mm,note`.

| Row | What | Where it has to be |
|---|---|---|
| `clamp` | flat spot of 4 x 7 mm for the lever | x 0, y 0, z 2 to 21 |
| `nozzle` | flat spot of at least 4 mm for the nozzle, near the middle of the mass | x -8 to 8, y -1 to 16 |
| `middle` | only F1 and I1: where the ball of the press or the steel target comes down | x 0, y 10 to 16 |
| `beam` | only T1 and G1: where the light leaves, its direction in the note | T1: along +y, x -8 to 8, z 8 to 12. G1: up, x -14 to -10, because the lever comes from +x |
| `corner_low`, `corner_high` | the box around the whole sensor | x -23 to 23, y -25 to 25, z 0 to 21 |

## The wire CAL

One wire, 3.3 V, open drain, 57,600 baud, 8N1. The pull-up of 4.7 kOhm sits in the calibrator, a weak one of 47 kOhm in the sensor. The calibrator speaks, the sensor answers within 50 ms. In the line nothing is connected to it.

Frame: `A5`, command, number of data bytes, data, CRC-16/MODBUS (low byte first). The answer has the command with bit 7 set. Numbers are little endian. An answer `FF` with one byte is an error.

| Command | Asks | Answers |
|---|---|---|
| 01 who | | kind u8, variant u8, version u16, number of the chip 12 bytes |
| 02 raw | means as a power of two, u8 | raw i32, spread u16, temperature i16 in 0.1 °C |
| 03 point | index u8, raw i32, value i32 | index u8 |
| 04 store | number of points u8, check CRC-32 of all points u32 | 0 when it is in the flash and reads back right |
| 05 value | | value i32, state of the output u8 |
| 06 limit | on i32, off i32 | 0. Only for switches |
| 07 hold | value i32, for at most 10 s | 0. The output shows this value, to test it |
| 08 table | index u8 | raw i32, value i32 |

Values: T1 in nanometres from the middle of its range, F1 in millinewton, I1 and G1 as raw numbers. At most 32 points, straight lines between them. **A sensor without a valid table never switches and shows 0 V.** A voltage below 0.1 V is an error for the control program anyway.

`electronics/sense/` holds the protocol and the table as one Rust crate without the chip, for all kinds and for the calibrator.
