# Electronics that the factory can finish itself

Two boards, R1 and D4, replace the largest group of things that we buy: the electronics on the machine rails and in the drive cabinets. The module [N21](../design/Modules/N21/README.md) makes them possible. It places the large parts, loads the program and tests each board under load.

> **Nothing here has been built or tested.** Drawings, programs and calculations only. [Use it at your own risk](../DISCLAIMER.md).

| Board | Takes the place of | One needs |
|---|---|---|
| [R1 rail board](R1/README.md) | The small boxes on the rail of a machine: inputs, outputs, analog modules, relays, 12 V and 5 V converters, bus and feed terminals | 24 V, one RS485 line |
| [D4 step drive](D4/README.md) | The bought drive for four step motors with encoder | 48 V, one network cable in and one out |

Five more belong to the module [N22](../design/Modules/N22/README.md), which calibrates sensors. The rules that they share are in [sensors.md](sensors.md).

| Board | Takes the place of | One line needs |
|---|---|---|
| [T1 distance](T1/README.md) | laser distance sensors of 20 to 135 mm | 13 |
| [G1 light gate](G1/README.md) | light barriers in pairs, and gates that look at a surface | 74 for 40 places |
| [I1 metal switch](I1/README.md) | proximity switches | 27 |
| [F1 force button](F1/README.md) | load buttons of 44 to 890 N | 35 |
| [C1 calibrator card](C1/README.md) | nothing, it measures and calibrates in N22. A second one reads the [probe of the gauge cell](C1/gauge/README.md) | 2 |

Three more belong to the motors that the first line [winds itself](../design/Motors/README.md). They are panels of small boards too.

| Board | Takes the place of | The first line needs |
|---|---|---|
| [A15 strip](A15/README.md) | the drive inside the bought small actuators, grippers and gear motors | 44, of four kinds |
| [M36 square](M36/README.md) | the drive of bought pumps and fans | 23 |
| [E1 encoder](E1/README.md) | a ready encoder board of a shop | 169 |

A15 and M36 have [one circuit, one program and one simulation](drive/README.md).

R1 and D4 make the parts of one full line about US$12,600 cheaper, freight and reserve included. [price_with_boards.csv](../planning/price_with_boards.csv) has the sum with and without N21. The first line buys its boards assembled, because N21 comes after it. Later lines get them from the line before, which saves another US$900. Our own sensors save US$4,700 more, with the whole N22 paid from it.

Both answer on the bus like the parts they replace. The control program does not have to change, each machine can change over alone, and the bought part stays the way back.

## Rules for every board

The numbers are in [rules.csv](rules.csv). Programs read them from there.

1. **One size.** 160 x 120 x 2.0 mm, because the carrier of the line takes no other board. Smaller boards share a panel of this size.
2. **Parts on top only.** The carrier holds the board from below at both short ends.
3. **No pins through the board.** Everything is soldered in the oven, sockets too. Nobody has to solder by hand.
4. **N08 places what is small:** tape of 8 mm in five grooves and of 12 mm in three, at most 2.6 mm high, at most 8 x 6 mm large.
5. **N21 places the rest:** tape of 12 to 44 mm in six lanes or a pocket plate, at most 22 mm high, 25 x 25 mm large and 25 g heavy, with a flat spot of 3 mm for the nozzle, better 4 mm.
6. **Every part survives the oven:** 260 C for 10 s by its data sheet, or it is not used.
7. **One test field.** 64 round pads in two rows at the same place on every board. N21 has one block of spring probes for all of them.
8. **One plug family.** Sockets with 3.0 mm pitch that take the crimped terminal 43030 of N07.

## Order them and load their programs

- [board_house/](board_house/README.md): lists of places and parts in the usual form of a board house, made by [positions.py](positions.py).
- [PROGRAMS.md](PROGRAMS.md): build the programs, join the adapter, load them by hand.

Nobody has done either of them yet.

## Before one of them runs a machine

1. Build one of each and go through the bring-up in its read-me, on a bench, with a supply that limits the current.
2. Look into the open [findings](../planning/findings.csv) F122 to F142.
3. Change over one machine, keep the bought parts beside it, and let it run for 100 hours.
4. Only then order the rest.

## The plan for the first line

The first line shall get these boards and sensors ([decision](../docs/decisions.md)). It has fewer machines than the full line, so it needs 44 drives and not 51. [price_plan.csv](../planning/price_plan.csv) shows what each step changes. All amounts are with freight and reserve.

| | Do this | It is good when | If it fails, the price goes up by |
|---|---|---|---:|
| 1 | Solve F140 to F142 in the program of D4. This needs only a computer. The change for F140 is written, F141 and F142 are open | `step_drive.any_place`, `step_drive.start_drop` and `step_drive.belt_lag` pass | US$4,100, 27 of 44 drives and those of two cells stay bought |
| 2 | Draw the new holders for I1, F1 and G1, and the places of T1 (F127, F133) | The collision checks pass | the sensors of step 5 |
| 3 | Order one small lot: one R1, one D4, a panel of each sensor, the card C1 and the parts of N22. Test each on a bench | Every step of its read-me is done, and F126 and F134 are closed. Somebody has signed for the lid of N22 (F128) | |
| 4 | Change one machine without an axis that can fall. Keep its bought parts beside it | It has run for 100 hours, and F124 and F131 are closed | |
| 5 | Order R1 for all rails, D4 for the 17 drives without such an axis, and the sensors | | US$5,300 for R1, US$1,600 for D4, US$1,700 for the sensors |
| 6 | Let D4 see that the encoder is there before it opens a brake (F173). Then let an axis that can fall start 100 times on a bench, over something soft. Until then its catch is only simulated (F140). Then order D4 for the other 27 drives | It never moved by more than 1.5 mm | as in step 1 |

**On the day when the control parts have to be ordered, everything that has not passed is bought.** The bought parts fit without a change of the control program. Steps 1 and 2 can begin now, and nobody has set a date for the first lot.

## The test field

Pads of 1.7 mm, pitch 2.54 mm, in two columns along the left short edge. Pads 1 to 32 stand at x = -73.27 mm, pads 33 to 64 at x = -70.73 mm. Pad 1 and pad 33 stand at y = -39.37 mm, the numbers rise with y. Millimetres from the middle of the board, seen from the side with the parts.

The skid of the carrier lies straight under both columns. It takes the 63 N of the probes, so the board does not bend.

| Pad | Net |
|---|---|
| 1, 2 | 48 V supply of the motors |
| 3 to 6 | 0 V |
| 7, 8 | 24 V, electronics |
| 9, 10 | 24 V that a stop switches off |
| 11, 12, 13 | 12 V, 5 V and 3.3 V made on the board |
| 14, 15, 16 | reset, SWDIO, SWCLK |
| 17, 18 | RS485 A and B |
| 19 | type of the board, a resistor to 0 V |
| 20 to 64 | free for each board, listed in its `field.csv` |

A net that a board does not have stays empty. Nothing else may use its pad.
