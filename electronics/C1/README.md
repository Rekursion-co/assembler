# C1 calibrator card

One board of 160 x 120 mm for the nest of the module N22. It feeds one sensor, talks to it over the wire CAL, and measures its output beside a glass scale or a reference load cell. The control program asks it over RS485 like a rail board R1.

> **Nobody has built or measured this board.** Everything here is drawn, calculated or simulated. [Use it at your own risk](../../DISCLAIMER.md).

![C1, drawn from the files for the board maker](board.png)

| | |
|---|---|
| Needed | one for each N22. The same card with another program is the [input board of the gauge cell](gauge/README.md) |
| Price | US$70.98 as one of two from a board house, US$17.66 made here (parts and bare board) |

Of the first price US$53 is the fee of the board house for two boards. The lines are in [price.csv](price.csv) and [parts.csv](parts.csv). The two reference cells and the scale are not in it.

## What it measures

| | Calculated | Limit |
|---|---|---|
| Voltage at contact 3, 0 to 5.16 V | 16.4 bits that do not flicker in 0.2 s, uncertainty 0.16 % | 16 bits, 0.25 % |
| Current at contact 5, 4 to 20 mA | 16.4 bits, 0.18 % | the same |
| Force on Phidgets 3133 (49 N) and 3138 (981 N) | uncertainty 0.11 % at 44 N, **0.252 % at 222 N**, 0.14 % at 890 N | 0.25 % |
| Glass scale, 1 um, A and B with 5 V | up to 200 mm/s with 4 times the time that the filter needs | 2 times |
| Feed of the nest | 5 V or 24 V. Limited to 55 to 76 mA, off after 10 ms | the sensors take up to 22 mA |
| General output | 24 V, 0.5 A | |

The uncertainties are for two sigma, 15 to 35 °C, with every error as large as its data sheet allows (GUM 4.3.7).

## Terminals

Stripped wires of 0.13 to 0.5 mm². The words are printed beside them.

| Right side, from above | |
|---|---|
| `+24V 0 X1` | supply, and an input for 24 V |
| `A B 0` | RS485 |
| `A T 0` | RS485 onwards. A wire from T to A closes the line with 100 ohm |
| `OUT 0 X2` | general output, second input |
| `1 2 3`, `4 5 2` | contacts of the nest |
| `+5V 0 A`, `B Z 0` | glass scale |

| Lower side | |
|---|---|
| `E+ E- S+`, `S- 0` | reference 981 N |
| `E+ E- S+`, `S- 0` | reference 49 N |

## How to talk to it

Modbus RTU, address 247 as delivered. [registers.csv](registers.csv) has the registers, [jobs.csv](jobs.csv) the jobs and the reasons why one can fail. On a bench a stick from USB to RS485 and a short script are enough:

1. Write 1 or 2 into 0x0100: 5 V or 24 V for the sensor.
2. Write the job into 0x0200, read 0x0201 until it is not 1.
3. 2 means done. With 3 the reason stands in 0x0202.

Numbers of two registers have their high half first and are written whole.

## Before the first calibration

1. **Put a known weight on each reference and write its reading** into 0x0600 to 0x0606. The Phidgets 3133 comes without a certificate. The 3138 has one, but the 2 mV/V here are assumed.
2. Compare 0x000A with a good voltmeter at 4.5 V and write the difference into 0x0608 and 0x060A.
3. Write 0x4331 into 0x5000: the constants go into the flash.

## What fails or is not known

`verify` holds these results, see [calibrator.rs](../../verify/src/models/calibrator.rs).

- **The force at 222 N misses its limit by a hair:** 0.252 instead of 0.25 %. Line and hysteresis of a cell for 981 N weigh heavily at a quarter of its range. With the usual instead of the largest error of the converter it is 0.23 %.
- **The slope of both cells is not known**, see above.
- The transistors of the nest in a short: no curve for pulses of 10 ms was found.
- A sensor that needs more than 55 mA may not start.
- For 28 kinds of parts nobody looked up whether they stand 260 °C.
- Radio noise, touch and surges: not tested.
- The program for the chip has been checked by the compiler, never loaded or run.

## Files

| | |
|---|---|
| `circuit.py`, `tracks.json` | parts, nets, tracks |
| [made/](made) | Gerber X2, holes, paste, places, nets, results of the board check |
| [field.csv](field.csv), [big.csv](big.csv), [tests.csv](tests.csv), [loader.json](loader.json), [load_card.csv](load_card.csv) | what N21 needs |
| `core/` | the program without the chip, tested on a computer |
| `chip/` | the thin part that knows the chip: `c1` for work, `c1gauge` for the gauge cell, `c1test` for N21. CI builds it |
| [gauge/](gauge/README.md) | C1 as the input board of the gauge cell: wiring, program, simulation, setting up |
| [../tools_coil](../tools_coil) | tracks, checks, files, lists, test plan |
