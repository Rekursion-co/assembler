# M36 drive for pumps and fans

A board on the back of our own motor M36. It gets 24 V and turns a pump head or a fan with a set speed. In the first line it drives 13 vacuum pumps, 5 pumps, 3 fans, a cutter and a brush in the cells, and 13 fans of the cabinets.

> **Nobody has built or measured this board.** Everything here is drawn, calculated or simulated, and no chip has run its program. [Use it at your own risk](../../DISCLAIMER.md).

![Panel with ten boards, drawn from the files for the board maker](made/panel.png)

| | |
|---|---|
| Needed for the first line | 36 boards. Made as 4 panels with 40, see [use.csv](use.csv) |
| Size | 34 x 26 x 4.3 mm, 34 x 34 x 6 were allowed. Four layers |
| Price of one board | US$6.14 from a board house, US$3.16 made here |
| Share of the price that is a guess | none. 52 % is the price of a similar thing: bare board and placing |
| Main parts | processor STM32G031G8U6, driver EG3033, four pairs of transistors JMTQ170C04D: three drive the motor, the fourth lets the supply in slowly, two Hall sensors MT9101 |

Prices and their sources: [parts.csv](parts.csv), read on 31 December 2026. The circuit, the program and their simulation are shared with the A15: [drive](../drive/README.md).

## What it does

| Uses | Speed | Solder bridges to close |
|---|---:|---|
| vacuum pump M36P | 4,400 rpm | none |
| pump for water or coolant M36A | 1,400 rpm | 1 |
| pump for air M36A | 3,600 rpm | 2 |
| fan M36F of a radiator or a suction | 5,000 rpm | 1 and 2 |
| oven fan M36H | 2,600 rpm | 3 |
| any with a wire for the speed: 0 to 5 V | up to 6,500 rpm | 1 and 3 |
| fan M36C in the door of a cabinet | 6,000 rpm | 2 and 3 |
| fan M36D of the mill cell | 7,000 rpm | 1, 2 and 3 |

**A cabinet fan with the wrong bridges blows too little.** At 5,000 rpm an M36C gives a quarter less air, and its cabinet gets about 2 K warmer than calculated.

One program serves all. The three bridges lie at the edge beside the wires, bridge 1 is next to them.

| Pad | Wire |
|---|---|
| P24, GND | 24 V and 0 V. The motor starts when they come, and again after each pause of the supply |
| RUN | the cells only: 24 V or 5 V to run. With bridges 1 and 3 the voltage gives the speed. A pump or fan without this wire leaves it free |
| TURNS | the cells only: a pulse of 24 V for each turn, as the bought drives have it |
| three pads at the short edge | the three wires of the motor, in any order: the board finds out |

The wires of the machine stay as they are. Relay RL8 of R1 gives 24 V and at most 1.2 A for each vacuum pump, and the program keeps below 1.15 A. With a wire for the speed (bridges 1 and 3) it lets 2.0 A in at most, which is what one output of the relay module of the cells carries.

## When the supply comes

The board has six capacitors of 10 µF. Empty, they are a short circuit for a moment: **38 A through the contact of a relay, and an output of R1 lets go again and again.** Contacts weld from that. So transistor Q4 behind the diode opens slowly, within 14 ms, calculated with [inrush.py](../drive/inrush.py):

| | Calculated | Limit |
|---|---:|---:|
| Highest current at the contact of a relay | 1.8 A | 3.3 A |
| The same at an output of R1 | 1.8 A, it never lets go | 3.1 A |
| After a pause of 0.5 s | 3.7 A | 10 A |
| After a pause of 5 ms | 6.0 A | 10 A |

**Leave 24 V off for half a second before they come back.** After 50 ms the capacitors are empty and the gate of Q4 is not: 31 A for about 50 µs.

## Simulated

| | Calculated | Needed |
|---|---:|---:|
| Starts of the vacuum pump against its load, from 24 angles | 24 | 24 |
| Starts of the cabinet fan M36C | 24 | 24 |
| The same without Hall sensors, 8 angles | 0 and 0 | |
| Current of the vacuum pump, of the cabinet fan M36C with a third more load than calculated | 0.66 and 0.67 A | 1.2 A |
| Current of an M36C and an M36D that run, load as calculated | 0.42 and 0.33 A | 0.42 and 0.33 A in the wiring lists |
| Winding of the vacuum pump that runs for ever, room of 45 °C | 63 °C | 110 °C |
| The hottest use, bridges 1 and 3 at 6,500 rpm with 0.04 Nm | 87 °C | 110 °C |
| Locked for hours: winding | 59 °C | 110 °C |
| Fastest turn on 24 V, on 22.8 V, with 0.03 Nm | 7,300 and 6,900 rpm | 6,500 rpm |
| Highest voltage when it slows down | 23.6 V | 26 V |

The load of pumps and fans is taken from their sheets in [design/Motors](../../design/Motors/README.md), the resistance to heat of the motor is assumed.

## Fitting

1. **The middle of the board stands over the shaft**, on a printed frame of 1.15 mm. A magnet of 6 x 1.5 mm is glued on the end of the shaft, 0.45 mm below the board. Two Hall sensors stand 3.8 mm beside it on the side with the parts, so the board of 2 mm lies between them and the magnet. The simulation has this distance in its field.
2. The parts look away from the motor. Put a film between the lower side and the motor: the pads for the test are there.
3. Solder the wires of the motor and of the supply, close the bridges of the use.
4. **Let it learn before the pump head or the wheel is on**, because the shaft has to follow the field: see [drive](../drive/README.md). The six round pads for that are in [nest.csv](nest.csv).

## How it is made

1. Panel through N16, N08 and N09. N08 places all parts, N21 has none to place. The largest is the diode in the supply.
2. N21 loads and tests all ten at once: [tests.csv](tests.csv), made from [steps.csv](steps.csv), with [loader.json](loader.json), [programs.csv](programs.csv) and [the load card for panels](../panel_card.csv).
3. A board house needs the files of [made](made) and the lists in [board_house](../board_house/README.md).

`python ../tools_drive/make.py M36` makes all files anew and checks them.

## What is open

- The first of everything: whether the program starts on a chip, how hot the board gets, what the bridges do to the Hall sensors 5 mm away.
- **Bridges 1 and 3 at full speed: 1.6 A from the supply.** That is more than a relay of R1 gives a pump. The relay module of the cells carries it, 2 A for each output. The cutter and the brush of the gauge cell run there.
- The first line buys the oven fan as long as the oven gives it 230 V. Four boards of the four panels are spares.
