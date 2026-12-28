# T1 distance sensor

One small board with a red lamp, two lenses, two mirrors and an image chip. It measures how far a surface is away, without touching it. It takes the place of 13 bought laser sensors in one line. Four variants share one board. Only the printed blocks with the lenses and the program differ.

> **Nobody has built or measured this sensor.** Everything here is drawn, calculated or simulated. It must not guard a person. The bought sensors stay the way back. [Use it at your own risk](../../DISCLAIMER.md).

![Panel with seven sensors, drawn from the files for the board maker](made/panel.png)

| | |
|---|---|
| Needed for one line | 13 sensors, made as 2 panels with 14 |
| Price of what they replace | US$4,150 |
| Price of one T1 | US$101.57 with a board from a board house, US$93.03 made here |
| Saving in one line | US$2,728 with boards from a board house, US$2,847 made here |
| Share of the price that is a guess | 3 %. Another 59 % is the price of a similar thing |

N21, N22, freight, tax and the hours of people are not in it. Three quarters of the price are glass: two lenses at US$25.75 and two mirrors at US$13. The lines are in [savings.csv](savings.csv) and [parts.csv](parts.csv).

## Four variants

| | T30 | T25 | T60 | T100 |
|---|---|---|---|---|
| Takes the place of | HG-C1030-P, 8 pieces | ILD1220-10, 3 pieces | ILD1220-50, 1 piece | HG-C1100-P, 1 piece |
| Range from the front | 25 to 35 mm | 20 to 30 mm | 35 to 85 mm | 65 to 135 mm |
| Signal | 0 to 5 V | 4 to 20 mA | 4 to 20 mA | 0 to 5 V |
| One pixel at the near end, middle, far end | 14, 21, 29 µm | 8, 14, 21 µm | 27, 82, 167 µm | 88, 210, 386 µm |
| Shakes at rest, one value (1 sigma) | 0.1 to 0.2 µm | 0.1 µm | 0.2 to 0.7 µm | 0.4 to 1.1 µm |
| Another spot of the same matt surface (1 sigma) | 2 to 5 µm | 1.4 to 3 µm | 4 to 14 µm | 9 to 27 µm |
| An edge from white to dark right under the line | up to 0.13 mm wrong | 0.10 mm | 0.9 mm | 1.5 mm |

Simulated, one piece of each variant with its own small faults. All variants have both outputs.

**It is much slower than the bought ones.** One picture takes 4 to 7 ms on white and up to 19 ms on dark surfaces. The output is the mean of the last 12 pictures, so it needs 50 to 220 ms after a step.

## Why a lamp and not a laser

- A laser makes speckle: the light spot is full of bright and dark grains, and they shift the line. No laser sensor can place one spot of a rough surface better than about its wavelength over 2π times the sine of the half angle of its lens (Dorsch, Häusler and Herrmann, 1994). For T30 this is some micrometres.
- A red lamp of 20 nm width behind a slit of 0.1 mm has about 0.6 of this speckle by calculation. It is still the largest error on a rough surface. **1 µm is possible only when the surface moves under the sensor and many values are averaged.**
- The lamp XL-2835SURC-05 costs a few cents and is soldered in the oven. Laser modules would have to be fitted and adjusted by hand.
- **Eye safety, calculated:** IEC 60825-1 allows 0.39 mW through a pupil of 7 mm in class 1 at 625 nm. T1 sends 3 % of it when it works, and 19 % when a resistor is shorted and the lamp never goes off. A bare lamp without its cover stays 45 times below the limit of the exempt group in IEC 62471. **This does not replace a measurement. Have the light of one finished piece checked by a laser safety laboratory before people look at it for long, and before anybody sells it.** The slit foil has to be in place: without it the limit of class 1 is passed.

## Can it do the work at each place?

13 of 13 places fit, with the conditions below. The two numbers in each cell are T1 (2 sigma, worst of 4 simulated pieces) and what the place needs. Where the design names no number, the sheet of the bought sensor counts.

| Place | T1 | At rest | On a new spot of the same surface | From white to milled metal |
|---|---|---|---|---|
| C-Forge-verification, depth gauge | T30 at 32 mm | 0.3 of 2.5 µm | 7.9 of 10 µm | 54 µm |
| H-Assembly-jig, two gap sensors, by a mirror | T30 at 30 mm | 0.4 of 2.5 µm | 8.9 of 10 µm | 56 µm |
| H-Datum-fixture, three comparators, one by a mirror | T30 at 30 mm | 0.4 of 2.5 µm | 8.9 of 10 µm | 56 µm |
| H-Form-press, thickness, by a mirror | T30 at 30 mm | 0.4 of 2.5 µm | 8.9 of 10 µm | 56 µm |
| H-Turning, optical gauge | T30 at 30 mm | 0.4 of 10 µm | 8.9 of 10 µm | 56 µm |
| E-Metrology, two radial sensors, by a mirror | T25 at 24 mm | 0.2 of 2.2 µm | 0.6 of 2.2 µm, **only while the motor turns** | 50 µm |
| E-Metrology, face sensor, by a mirror | T25 at 28 mm | 0.3 of 2.2 µm | 0.8 of 2.2 µm, **only while the motor turns** | 45 µm |
| S-Reference-witness, comparator | T60 at 39 mm | 0.6 of 5 µm | 1.2 of 5 µm, **only while the step moves past** | 68 µm |
| E-Distribution, seat | T100 at 85 mm | 2.4 of 70 µm | 43 of 70 µm | 76 µm |

1. **E-Metrology and S-Reference-witness need a change in the control program.** It has to read the mean over 22.5° of the motor (0.75 s), or while X1 carries the step past. One value at standstill holds the speckle of its spot, 5 to 9 µm.
2. **The last column fails.** The table in the sensor is made on matt white. Milled metal that is tilted by 1° sends its light more to one side of the lens and shifts the line. The sheets of the bought sensors do not say what they do then. So set the zero of each place with a known part of the same kind, and trust differences only.
3. **An edge from white to dark** under the line shifts it, as in every sensor of this kind. Do not measure on printing, letters or the edge of a mask.
4. In 3,000 lx T30 shakes by 2.49 µm, and 2.5 µm are allowed. Shade it from strong lamps. T100 may lose the line at 135 mm in such light, but at its place it looks 85 mm far.

## Fitting

| | |
|---|---|
| Size | 44 x 25 x 20 mm with the base plate, as the HG-C1000. 49 x 25 x 22.5 mm with the adapter for an ILD1220 |
| Holes | two for M3, 37 x 18 mm apart, as the HG-C1000. The adapter has the holes of the ILD1220 |
| Light | leaves the front 8 mm above the board. With a mirror: its middle has to stand between both beams, 2 to 3 mm beside the outgoing one, and the long side of the sensor along the axis of the mirror |
| Wires | four spring terminals at the rear for stripped wire of 0.13 to 0.33 mm² (AWG 26 to 22): 24 V, 0 V, 0 to 5 V, 4 to 20 mA |
| Feed | 18 to 30 V. A wrong polarity does no harm |
| Water and dust | open housing. Not sealed like the bought one, so keep coolant away and wipe the two lenses |

The place of the light spot along the length of the bought sensors is not in their sheets. **Measure one bought piece before the holder is made.**

## How it is made

1. Panel through N16, N08 and N09. N21 places the terminals and image chips of [big.csv](big.csv) before the oven, then loads and tests all sensors at once: `tests_1.csv` and `tests_2.csv`, made from [steps.csv](steps.csv), [loader.json](loader.json), [programs.csv](programs.csv), [the load card for panels](../panel_card.csv). Pads of the test field: [field.csv](field.csv).
2. Break the panel. Pull the film off the image chip by hand.
3. Print three blocks, cover and base plate in black PETG: `python ../tools_light/shell.py` with the Python of FreeCAD writes the STEP files, [parts/drawing.svg](parts/drawing.svg) shows them. Slide foil and mirrors in, press both lenses in (at most 5 N each), press the blocks into the holes of the board, then put on the cover.
4. Calibrate on N22 without base plate, because the contacts press from below. Then fit base plate or adapter.

## Calibration on N22

Places are in [nest.csv](nest.csv). The light leaves at x -8 mm and comes back at x 6 to 12 mm, so keep the way to the target free from x -11 to +15 mm.

| Step | T30 | T25 | T60 | T100 |
|---|---:|---:|---:|---:|
| 1. Order `who`. Kind and variant have to be right | | | | |
| 2. Warm up. Repeat `raw` until the temperature rises by less than 0.1 °C in 20 s, about 120 s | 120 s | 120 s | 120 s | 120 s |
| 3. 32 points over 101 % of the range. For each one 16 places that lie 7 µm apart, `raw` at each, the mean goes out with `point` | 35 s | 35 s | 38 s | 40 s |
| 4. `hold` at a few values, measure OUT or, over 100 Ohm, the current. Fold the difference into the table, then `store` | 3 s | 3 s | 3 s | 3 s |
| 5. `value` at 5 places between the points, each the mean of 16 spots. T30 and T25 within 10 µm, T60 50 µm, T100 70 µm | 12 s | 12 s | 12 s | 12 s |

The control program drives this through the card [C1](../C1/README.md). The seconds are calculated, without putting in and taking out. With the real programs of control, card and sensor in the simulation the whole takes 124 to 141 s, where the warming up is only 20 to 40 s long. Warming up several pieces beside the nest saves most of step 2. An answer to `raw` takes up to 220 ms on dark surfaces, more than the 50 ms in [sensors.md](../sensors.md).

## What fails or is not known

From [verify/src/models/distance.rs](../../verify/src/models/distance.rs), which shares no code with the programs that made these files.

| Fails | What to do |
|---|---|
| `distance.size`: with its adapter T1 is 49 mm long, the ILD1220 46 mm | In the first line it needs no adapter: its own heads are drawn in [holders](holders/holders.csv), made by `python design/src/distanceholder.py` |
| `distance_light.spot`: one single spot can be 1.3 times (T30) to 1.6 times (T100) further off than the bought one promises. The mean of 16 spots is within 0.7 | Average over a few spots |
| `distance_light.surface`: 5.6 times the error on white when the surface is milled metal | Set the zero with a part of the same kind |

**No data:** a measured piece of any kind, a laser safety check, nine kinds of parts without a figure for the oven, the tape of the terminal, where the bought sensors have their spot, surge and radio waves.

**Biggest risks:** noise and light sensitivity of a real S13131 with this simple circuit, printed blocks that creep when it is warm for months, light that strays inside of the housing (black PETG shines a little), fit of the lenses in the press ribs.

## Files

| | |
|---|---|
| [optics.py](optics.py), [optics.csv](optics.csv) | places of lenses, mirrors and chip, by rays through the real glass |
| [circuit.py](circuit.py), [places.csv](places.csv), `tracks.json`, [made/](made) | circuit, tracks, Gerber X2, holes, paste, placing list, list of nets |
| [core/](core), [chip/](chip) | program: all logic with its tests, and the thin part for the chip. It has never run on a chip |
| [use.csv](use.csv), [bought.csv](bought.csv) | every place in the design with its need, and the sheets of the bought sensors |
| [triangulation.rs](../../verify/src/physics/triangulation.rs) | the simulation with rays, speckle, noise, heat and the real program |

After a change: `python optics.py`, `python ../tools_light/make.py T1` (with `route` if a net or a place changed), `shell.py`, `cargo test`.
