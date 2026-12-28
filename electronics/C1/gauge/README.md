# C1 as the input board of the gauge cell

The gauge cell measures with a touch probe of its own: a star of three thin arms with strain gauges. Its input board (M3, type IB in the lists) is the calibrator card [C1](../README.md) with another program and one resistor less.

> **Nobody has built or measured this.** Everything here is calculated or simulated. [Use it at your own risk](../../../DISCLAIMER.md).

## Why no board of its own

| Needed | What C1 has |
|---|---|
| Three pairs of strain gauges against a fourth pair at rest | converter U9 with 24 bits and four inputs. It was made for two load cells and can compare each of three inputs with the fourth |
| Shake sensor, two wires with 3.3 V | terminals `4` and `A`: free, because this cell has no nest and no scale at the card |
| Wrist sensor, one wire with pulses | terminal `Z` with a timer behind it |
| RS485, 24 V | the same |

C1 is drawn, routed and checked, and N21 can test it. A board house takes a fee for each lot, so two C1 are cheaper than one C1 and one new board. The price of this choice: the card is 160 x 120 mm and not 100 x 80 mm, and the cable of the probe needs six cores and a screen.

What changes on the card: **R49 comes off** (10 kOhm at x 63, y -30, near the terminals of the scale). It pulls the clock of the shake sensor to 5 V while the processor starts, and a wire of that sensor may be only 0.3 V above its supply of 3.3 V. Take it off after the test on N21.

## The star

![star of the probe, seen from the ball](star.svg)

The sizes are assumptions of this folder, in [inputs.csv](inputs.csv): spring steel 1.4310, 0.2 mm thick, three arms of 16 x 5 mm. Orange are the gauges BF350-3AA, one on top and one below at the same place. Dark is the sheet, light are the clamps above and below it. The gauge cell draws the probe with the same numbers, and `chain.py` compares the two.

- **The arms do not point at the stem.** They pass it at 7 mm. Arms that point at the stem can be 10 mm long and have to stretch when the ball is pushed down: 34 N at 0.4 mm instead of 3 N, and the steel reaches its limit at 0.46 mm. With arms beside the stem the hub turns a little instead.
- Star and rim are one sheet. The rim lies between two rings of 1.5 mm, held by six screws M3. The hub is glued between two plates of the same thickness.
- Two more gauges sit on a strip of the same sheet that is held at one end only (dashed). Nothing bends it. It lies in the body, 9 mm below the star.
- **The floor of the body is the stop.** It ends every push straight down at 0.95 mm. There the steel reaches 1000 N/mm2. The control program allows 0.9 mm. From the side a corner of the hub meets the same floor when the ball has gone 3.8 mm.
- The arms do not touch the cover above them. Chips and drops fall on a cap of 12 mm that turns with the stem, 1.2 mm above the cover. **It keeps splashes off, it is not tight.**

## Making the probe

The parts and screws are in design/Gauge: "Probe body" and everything else that begins with "Probe". The files in `parts/` have the outlines that boxes and bars of that drawing cannot show. DXF, mm, seen from the ball.

| File | Sheet | Pieces | How |
|---|---|---|---|
| `parts/star.dxf` | spring steel 1.4310, 0.2 mm | 1 | Etched by a shop is best: no burr and no heat at the edges. Cut by a laser shop it needs its edges stoned along the arms. The laser of the motor cell is made for sheet of 0.35 mm and has no program for this one |
| `parts/strip.dxf` | the same | 1 | with the star |
| `parts/ring.dxf` | steel S235, 1.5 mm | 2 | laser shop, with the other sheet parts |
| `parts/hub.dxf` | the same | 2 | the same |
| `parts/board.dxf` | laminate 1.6 mm, copper on one side | 1 | mill cell, as the bridge boards |

Stand, body, cover and cap are turned by a workshop. The stem of 8 mm steel fits the lathe cell. Depth of the stop in the body: 0.95 +0/-0.05 mm, turned in one go with the seat of the ring. If it is deeper, the star can break.

1. Glue six gauges on the star, on both sides where the layer `GAUGES_DO_NOT_CUT` shows them, and two on the strip. Cyanoacrylate for strain gauges, thumb pressure as its sheet says. Measure them (step 5 below).
2. Glue the plates of the hub on the star with epoxy, edge on edge with the lugs. The stem with its nut M3 holds the three together until the epoxy is hard. No epoxy on the arms.
3. Screw the strip and the board under the ceiling of the body, two M3x6 from below. The free end of the strip must not touch the board.
4. Lay ring, star, ring and cover on the body. Lead the wires of the arms through the three holes. Close with three M3x10, crosswise, 1 Nm.
5. Solder the wires and the cable to the pads of the board. The words are in `star.py`, `PADS`. Cut the screen back and cover it.
6. Lay the cable into the passage and screw the body on its stand with three M3x25. The stand presses on the cable: that is its strain relief.
7. Glue the cap on the stem, then screw in the stylus. Hold the stem at its two flats, or the star takes the torque.
8. Push the ball down by hand until it stops, and let go. Register 9 may show "too far" and has to come back to 0.

## How it measures

The converter compares arm 1, 2 and 3 with the pair at rest, one after the other, 600 times a second. Supply and reference are the same 3.3 V, so its drift falls out. The mean over 32 rounds takes 0.2 s, ten periods of 50 Hz. When two rounds in a row lie more than 5 um from the mean, the mean begins again. So a touch shows after some ms and is exact 0.2 s after the ball has come to rest.

Nine slopes and three bends turn the arms into x, y and z. The zero is taken after the start. It may follow by 0.5 um a minute while the ball is free for 3 s, and may not wander more than 0.06 mm from the one that a person has kept.

Every 50 ms the card looks at one of the four wires with a current of 10 uA. A wire that is off, or a gauge that is torn, leaves the middle within some ms.

### Is it good enough?

One sigma of one touch. The cell counts on 0.25 um (`probe_um` in design/Gauge/inputs/process.csv).

<!-- budget -->
| Part of the error | from the side, um | straight down, um |
|---|---|---|
| noise of the converter | 0.062 | 0.014 |
| 50 Hz from the cable | 0.016 | 0.004 |
| drift of the zero of the converter | 0.000 | 0.022 |
| drift of its gain | 0.000 | 0.000 |
| warm joints of copper and constantan | 0.064 | 0.014 |
| foil and glue remember the last push | 0.080 | 0.080 |
| line that is not straight | 0.004 | 0.015 |
| steps of 0.1 um in the register | 0.029 | 0.029 |
| card alone | 0.095 | 0.044 |
| together | 0.124 | 0.091 |
<!-- end of budget -->

The card is not the limit, the glue is. That line is an assumption of 0.02 % of the push. With 0.06 % the probe would miss its goal from the side. Only trial P24 can tell.

<!-- figures -->
| Calculated or simulated | |
|---|---|
| push from the side, force | 0.0915 N |
| push straight down, force | 2.95 N |
| push from the side, dent in aluminium less dent in the steel ring | 0.0444 um |
| push straight down, dent in aluminium less dent in the steel ring | 0.45 um |
| push straight down at which the steel reaches its limit | 0.953 mm |
| push from the side at which the hub meets its stop | 3.8 mm |
| push from the side at which the steel reaches its limit | 3.94 mm |
| smallest slit of the star | 0.603 mm |
| arms reach from the middle | 16.9 mm |
| simulated touches, x, one sigma | 0.117 um |
| simulated touches, x, largest error against the true push | 0.5 um |
| simulated touches, y, one sigma | 0.101 um |
| simulated touches, y, largest error against the true push | 0.5 um |
| simulated touches, down, one sigma | 0.0859 um |
| simulated touches, down, largest error against the true push | 1 um |
| speed at which the ball can meet a part | 12.2 mm/s |
| card shows a touch of 0.05 mm after | 11.8 ms |
| card, line and program together | 41.8 ms |
| way to stop | 0.25 mm |
| push until the axis rests | 0.812 mm |
| search in steps of 0.05 mm, error at once after the step | 3.54 um |
| search in steps of 0.05 mm, error 0.1 s after the step | 0.552 um |
| search in steps of 0.05 mm, error 0.3 s after the step | 0.213 um |
| left of a drift of 0.4 um a minute | 0.016 um |
| light touch of 4 um for 5 s, error | 0.015 um |
| shaking of 0 mm/s2 is shown as | 0 mm/s2 |
| shaking of 3 mm/s2 is shown as | 3.1 mm/s2 |
| shaking of 8 mm/s2 is shown as | 8.2 mm/s2 |
| shaking of 20 mm/s2 is shown as | 20.2 mm/s2 |
<!-- end of figures -->

### Is it fast enough?

The last 3 mm before a touch are slow. When a part stands too close, the ball meets it at up to 12 mm/s, and the axis needs 0.25 mm to stop. The card shows the touch in time, and the control program watches it on every way to a part (`design/Control`): the axis stops at once. Simulated with real frames, a part that hangs too low pushes the ball by 0.67 mm at most. Without that watching 1 mm too low would press it down by 1.4 mm and break the star.

## Wiring

[wiring.csv](wiring.csv) has every wire, its terminal and what is printed beside it. `chain.py` compares it with the netlist of C1 and with the wire lists of the gauge cell, design/Gauge/electrical.

- Probe: six cores and a screen instead of four cores. The screen ends at the card.
- Shake sensor EVAL-ADXL355Z: 3.3 V, never 5 V. At the sensor SCLK/VSSIO and MISO/ASEL go to 0 V. It has no protection against swapped wires.
- Wrist sensor AS5048A on its board: 5 V, 0 V and PWM. Makers print different pin numbers in different manuals, so go by the words on the board.
- RS485: C1 has two terminals for A and one for B. B goes to two bridged terminals on the rail above the card, `XB`, and from there to the card and on to the next module. The link from T to A only at the last module of the line.

## Registers

[registers.csv](registers.csv). The first nine are exactly what design/Control/cellbus.py asks for: Modbus RTU, 115200 baud, address 3, function 4 from 0. The others are for setting up and for finding faults.

## What it notices

Each fault was planted alone in the simulation. The real driver of the control program then gets no value from that sensor, and the other two stay sound. After the repair everything comes back without a new start.

<!-- faults -->
| Planted fault | Shown as | Seen after |
|---|---|---|
| wire of arm 1 broken | open wire | 21 ms |
| wire of arm 2 broken | open wire | 70 ms |
| wire of arm 3 broken | open wire | 119 ms |
| wire of the pair at rest broken | open wire | 169 ms |
| supply wire of the probe broken | open wire | 21 ms |
| return wire of the probe broken | open wire | 21 ms |
| one gauge torn | open wire | 70 ms |
| ball pushed too far from the side | too far | 190 ms |
| ball pushed too far straight down | too far | 200 ms |
| converter silent | silent | 52 ms |
| converter repeats its numbers | stuck | 135 ms |
| star bent by 0.08 mm, seen at the next start | zero wandered | 5 ms |
| no constants in the memory | no constants | 5 ms |
| shake sensor does not answer | silent | 102 ms |
| shake sensor of another kind, seen at the next start | other sensor | 5 ms |
| shake sensor stands still | silent | 102 ms |
| shake sensor repeats its numbers | stuck | 42 ms |
| shake sensor hangs loose | tilted | 391 ms |
| wire of the wrist sensor broken | silent | 21 ms |
| magnet of the wrist gone | sensor says error | 5 ms |
| pulses of the wrist sensor too short | wrong length | 5 ms |
| program stands still | counter | 503 ms |
<!-- end of faults -->

What it does **not** notice: a gauge that comes loose slowly, two arms swapped in the terminals (the size of a push stays nearly right, its direction does not), a magnet that has turned on the shaft of the wrist, a ball that was pushed by less than 0.06 mm while the card started, oil or a chip on the ball.

## Setting it up

You need a supply of 24 V with a limit of 0.2 A, a multimeter, a stick from USB to RS485 and a stick for SWD.

1. Let N21 test the card as a C1. Then take R49 off and load `c1gauge.bin`.
2. Nothing connected but 24 V: 3.3 V between `E+` and `E-`, 5 V at `+5V`, **3.3 V and not 5 V at `A` of the scale**. Register 0 shows 0x4942, register 8 counts, register 10 shows 15.
3. Eight resistors of 350 ohm, 0.1 %, in place of the gauges, at the end of the real cable. Register 10 shows 0. Register 11 should stay below 300: that is the noise of the card and the cable. Try it again with all motors of the cell running.
4. Pull each of the six wires once. Bit 0 of register 9 has to come within 0.3 s.
5. Glue the gauges and measure them before they are connected: 350 ohm each, equal within 0.35 ohm in a pair, more than 100 MOhm to the steel.
6. Connect the probe and push the ball by hand. Straight down raises all three arms (registers 14 to 19). A push along +x raises arm 1 and 3 and lowers arm 2. A push along +y raises arm 1 and lowers arm 3. If one goes the wrong way, its two gauges are swapped.
7. Wait 15 minutes, ball free, then write 1 into 0x0107.
8. Push the ball with the cell itself against a ground face in steps of 0.05 to 0.5 mm along x, y and down, and write a list as [fit.py](fit.py) wants it. `python fit.py pushes.csv` gives the numbers for 0x0600 to 0x061D and says which row does not fit.
9. Write them, then 0x4942 into 0x5000. Register 9 has to show 0.
10. Shake sensor: register 21 shows 9700 to 9900. With the shelf quiet and the noise constant at 0x061E set to 0, register 6 shows the noise of the sensor. Set 0x061E so that it shows 0 to 10.
11. Wrist sensor: turn the wrist by known angles. The sensor may be 0.8 degrees off by itself.
12. Trial P24: measure a ring 25 times.

## What only a real board can show

- What foil and glue remember of a push. It decides whether 0.25 um can be reached.
- Whether the clamps hold the sheet as firmly as calculated: a rim that slips by a micrometre shows as a push.
- Whether the edges of a laser cut start cracks. The calculation counts on steel without a notch.
- Noise of the converter at the end of a real cable, beside step motors.
- Whether the shake sensor works over 1.5 m of cable at about 150 kHz, and the wrist sensor over 1.6 m. The data sheet of the AS5048A promises its pulses for 50 pF, and the cable has about three times that.
- How long one turn of the main loop takes. The line has to be looked at every 0.7 ms. By counting it should be below 0.4 ms.
- How far the wires of one arm disturb the next one: C36 and C37 join two inputs each.
- Whether the filter of the shake sensor lets 19 Hz through as well as assumed.

## Price

<!-- price -->
| | US$ |
|---|---|
| the card, two terminals and the better cable | 73.68 |
| gauges, stylus, sheet parts and board of the probe | 46.90 |
| glue and sheet, bought once and enough for many probes | 45.96 |
<!-- end of price -->

The lines are in [price.csv](price.csv). The turned parts are metal in the parts list of the cell and are not in it. The HX711 board of the old list falls away: it has two inputs and could never tell three directions.

## Files

| | |
|---|---|
| `inputs.csv` | every number with its source, or the word assumption |
| `star.py` | the star: signal, force, stress. `--test` compares it with formulas from books |
| `program.py` | twin of the Rust program |
| `chain.py` | the whole chain, all tables, `--check` and `--test` |
| `fit.py` | constants of a real probe |
| `parts/` | outlines of the sheet parts and of the small board, written by `star.py` and `chain.py` |
| `core/` | the program without the chip. `core/tests/same.rs` compares it with the twin |
| [../chip/src/gauge.rs](../chip/src/gauge.rs), [../chip/src/bin/c1gauge.rs](../chip/src/bin/c1gauge.rs) | the part that knows the chip |
