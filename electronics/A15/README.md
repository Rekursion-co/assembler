# A15 drive for actuators, grippers and gear motors

A strip that lies inside our own small actuator, in place of the bought one with 12 V, 4 to 20 mA in and 0 to 3.3 V back. The same strip drives the gripper A15G, the gear motor M20G and the label roller M20F. One bare board, four ways to put parts on it, five programs.

> **Nobody has built or measured this board.** Everything here is drawn, calculated or simulated, and no chip has run its program. The bought actuator stays the way back. [Use it at your own risk](../../DISCLAIMER.md).

![Panel with eight strips, drawn from the files for the board maker](made/panel.png)

| | |
|---|---|
| Needed for the first line | 31 A15, 5 A15L, 4 A15G, 4 M20G and one A15G for the label roller. Made as 7 panels with 35, 7, 7 and 7, see [use.csv](use.csv) |
| Size | 75.5 x 14 x 3.85 mm. **Asked were 70 x 14 x 2.3**: our boards are 2.0 mm thick and the highest part has 1.8 mm. See *Fitting* |
| Price of one board | US$6.07 from a board house, US$3.79 made here |
| Main parts | processor STM32G031G8U6, driver EG3033, three pairs of transistors JMTQ170C04D, two Hall sensors DRV5055A1 for the shaft, four MT9101 for the rod |

Prices and their sources: [parts.csv](parts.csv), read on 31 December 2026. The circuit, the program and the simulation are shared with the M36: [drive](../drive/README.md).

## Four kinds

| | A15, A15L | A15G gripper | M20G gear motor |
|---|---|---|---|
| Supply | 12 V. A15: 0.26 A with 10 N, 0.81 A with 30 N. A15L: 0.33 A with 20 N, 0.88 A with 45 N | 24 V, 1.2 A for less than a second | 24 V in either polarity, 0.19 A |
| It is told | place: 4 to 20 mA over 120 Ω | *direction* first (24 V is shut), then *start* | by the polarity: changed over it turns the other way |
| It says | place: 0 to 3.3 V | *ready* and *in position*, 24 V each | nothing |
| After power on | knows its place, waits for an order | stays as it is, shut stays shut | starts |
| Without current | holds its load | holds its load | the worm holds |

The gripper keeps the six wires and the orders of the bought EPG02, and the control program does not change. *In position* together with *ready* means that something is between the fingers. *In position* without *ready* means that they shut on nothing.

## Simulated

| | Calculated | Needed |
|---|---:|---:|
| A15 over 30 mm against 30 N: farthest from the place wanted | 0.03 mm | 0.1 mm |
| A15L over 10 mm against 45 N | 0.03 mm | 0.1 mm |
| Place back against the place of the rod | 0.006 mm | |
| Speed | 15 and 12 mm/s | 4.3 mm/s and more |
| Most force at friction 0.20 | A15 41 N, A15L 57 N | 35 N, 45 N |
| Farthest off after a cut of the supply on its way | 0.03 mm | 0.1 mm |
| Creeps without current in a second, friction 0.10 | 0 mm | 0 mm |
| Blocked for hours: winding, room of 45 °C | 64 and 55 °C | 110 °C |
| Gripper: force of each finger | 8.7 N | 6 N |
| Gripper: time to shut | 0.39 to 0.44 s | 0.5 s |
| M20G: starts, half of them with wires changed over | 24 of 24 | 24 |
| M20G locked for hours: winding | 91 °C | 110 °C |
| M20F label roller: a hundred labels, farthest from its place | 0.06 mm | 0.15 mm |

The slack of the nut comes on top: nobody has measured it. **The screw M2 x 0.4 holds by itself:** its slope is 4.2°, and with friction of 0.10 the load would start to slide at 6.6°. Grease with friction below 0.063 would let it creep.

## How it knows its place

Four Hall sensors along the rod see two magnets on the nut, and two at the shaft give the angle in one turn. So it knows its place when the power comes back, without driving to a stop. It also writes the place down when the supply goes. How sure that is: [drive](../drive/README.md). Driving to a stop at every start was the other way. It takes 7 s and pushes the tool against whatever is there.

## Pads

| Pad | A15, A15L | A15G | M20G |
|---|---|---|---|
| rear end: P24, GND | 12 V, 0 V | 24 V, 0 V | from the front piece |
| rear end: IN | 4 to 20 mA | start | |
| rear end: OUT | 0 to 3.3 V | | |
| front end: IN2 | | direction | wire 1 |
| front end: OUT2 | | in position | wire 2 |
| front end: READY | | ready | |
| three large pads between the Hall sensors and the transistors | the three wires of the motor, in any order | same | same |

**A15G and M20G: the front piece of 25.3 mm breaks off** and lies beside or behind the other one. It carries the parts for the wires of 24 V. Join the five pairs of pads at the break with short wires: P24, HR1, HR2, HR3, GND. The M20G needs three of them: P24, HR3, GND. Where 75.5 mm are free, leave it in one piece.

## Fitting

1. **A15 and A15L:** the strip lies in a pocket that is open over the whole width of the body, parts towards the motor. Its floor stands at y = 6.7 mm beside the nut, 6.9 mm on the rear cap and 7.0 mm over the motor. The two upper tie rods lie at y = 5.2 mm, because at their old height they met parts of the strip. The outside of the actuator stays as it is. z of the actuator is x of the strip + 5.5 mm in the A15 and + 25.5 mm in the A15L. [stripfit.py](../../design/src/stripfit.py) compares the strip with the drawings of the motors part by part.
2. Glue **two block magnets 6.35 x 3.18 x 1.59 mm, N42SH, on top of the nut**, 4.8 mm from middle to middle along the rod: north up on the one towards the front, south up on the other.
3. **A15G:** the strip lies in a pocket of the body. The front piece is folded onto the back of the longer one, so the gripper keeps its 82 mm. Its cable has six wires.
4. **M20G and M20F:** the longer piece lies in a tray beside the motor, the front piece on the motor. **In the M20G the wire P24 between both pieces has a resistor of 10 Ω and 2 W in it:** without it the empty capacitors make the output of R1 let go nine times at each start. It takes 1.9 V and gets 0.4 W while the motor works. With it the gear motor is 37.5 mm wide.
5. Let it learn on the bench, then put the film over the round pads: [drive](../drive/README.md). Places of the pads: [nest.csv](nest.csv).

**Its wires in the machine stay as they are:** plugs J7 to J9 of R1 with 12 V, 0 V, 0 to 3.3 V back and 4 to 20 mA. **One fuse of 2.15 A (at 50 °C) feeds J7 and J8 together, so up to four actuators. A second one feeds J9.** Two A15 with 30 N each take 1.62 A while they move, two A15L with 45 N each 1.75 A, and with a poor grease 2.2 and 2.43 A. The fuse lasts longer than 99 s with 4.1 A. The most that one group of the first line asks for is 3.6 A, when all three actuators of N10 push at the same time with a poor grease, and the converter gives 3.5 A for ever and 4.4 A for a moment. The [table of the drive](../drive/README.md) has all loads.

## How it is made

1. Panel through N16, N08 and N09. N08 places all parts.
2. N21 loads and tests all eight at once: [tests_1_2_3_4_5_6.csv](tests_1_2_3_4_5_6.csv), on panel 7 with the label roller [tests_7.csv](tests_7.csv), made from [steps.csv](steps.csv), with [loader.json](loader.json), [programs.csv](programs.csv) and [the load card for panels](../panel_card.csv).
3. A board house needs the files of [made](made) and the lists in [board_house](../board_house/README.md). **The smallest gap is 0.154 mm**, and our own rule allows 0.15.

`python ../tools_drive/make.py A15` makes all files anew and checks them.

## What is open

- The first of everything: whether the program starts on a chip, how warm the strip gets in a closed body, what the motor does to the Hall sensors beside it.
- How strongly the grease of the screw brakes. The current of the A15 and the A15L hangs on it more than on anything else.
- **The diode D1 is small for its current:** 2 A by name, 1.5 A for ever up to 62 °C around it. An A15 or A15L that pushes with all its force and a poor grease takes 1.6 A for a second or two. Feel it on the first strip, or measure it: 125 °C is its limit. It has a shop number and a second maker with the same package, see [shop.csv](../tools_drive/shop.csv). A larger one for 3 A (package SOD-123FL) was tried, and the tracks found no way around it.
- The label head in the drawings of N19 has no motor arm and no strip yet.
