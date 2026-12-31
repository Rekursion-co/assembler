# E1 encoder board

A board of 18 x 18 mm with one chip, MT6835. It stands over a magnet at the end of the shaft of our own motors M42, M57 and M60 and gives A, B and Z with 1,000 lines a turn. It takes the place of a ready board that we wanted to buy without knowing its size.

> **Nobody has built or measured this board.** [Use it at your own risk](../../DISCLAIMER.md).

![Panel with 26 boards, drawn from the files for the board maker](made/panel.png)

| | |
|---|---|
| Needed for the first line | 169: 168 motors and one sensor in the gauge cell. Made as 7 panels with 182, see [use.csv](use.csv) |
| Size | 18 x 18 x 3.2 mm, 25.5 mm across its corners. The middle of the chip is the middle of the board |
| Price of one board | US$4.22 from a board house, US$3.68 made here. The chip alone is US$3.56 |
| Price of the ready one | US$5.80 without freight, and a similar thing only. The gauge cell pays US$18.76 for another one |
| Share of the price that is a guess | none. 15 % is the price of a similar thing: bare board and placing |
| Stock of the chip | 8,708 pieces at one shop on 31 December 2026. We know no second maker of it |

So the lot costs US$768, and the bought ones US$993. **The saving is small. What counts is that the size is known now,** and the holder in the motor can be drawn. Sources: [parts.csv](parts.csv).

## Wires

All pads for wires are on the lower side. In the motor this side looks away from the magnet. In one row along the edge, from left to right **as seen from the side with the parts**:

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|
| 5 V | Z- | B- | A- | A+ | B+ | Z+ | 0 V |

A ninth pad alone at the opposite edge is PWM, for the gauge cell.

- **It gives pairs without a driver chip.** The MT6835 can put the opposites of A, B and Z on three of its own legs. That is one bit in its memory. The board D4 reads pairs or single wires. The maker of the bought drive CL57E-4A does not say in a paper we could find what it reads. Pairs fit both.
- **Six of them go through the motor cable:** 5 V, 0 V, A+, A-, B+ and B-. Z stays on the board. The plug ENC of the motor has the numbers of the drive D4, so one motor fits both drives and only the far end of the cable differs:

| Wire | Plug ENC of motor and D4 | Bought cable, by the sheet of a motor of the same maker | Cable from the reel, four pairs |
|---|---:|---|---|
| 5 V | 1 | red | orange, and brown beside it |
| 0 V | 5 | white | white-orange, and white-brown beside it |
| A+ | 2 | black | white-blue |
| A- | 6 | blue | blue |
| B+ | 3 | yellow | white-green |
| B- | 7 | green | green |

  Measure each colour of a bought cable before 5 V go on it. **Its plug at the motor end does not fit our motor**: that sheet shows 15 pins for the encoder and a square plug of 4 for the phases. Cut both off and put the plugs of the D4 on.
- 100 Ω in each line keeps the chip cool when a wire touches 0 V. A diode takes peaks on the 5 V. **24 V on any wire destroys it.** The plugs ENC and MOTOR of D4 look the same, so mark them.

## The motor cables of the first line are made here

The first line makes all 129 cables of its step motors from reels, also those of 3 and 5 m. Only two bought ones stay in the order, for the trials T1 and P32 with bought motors. A cable needs two plugs at the motor end, about 13 minutes of work with its test, and no other tool than the hand crimp tool of the motor cell.

**Test of a finished cable, before it goes to a drive.** The test plug has the two plugs of a motor. In it each core goes over a resistor of its own to the core 0 V of the encoder, and that core is joined directly:

| Core | Resistor | Core | Resistor | Core | Resistor |
|---|---:|---|---:|---|---:|
| 5 V | 150 Ω | B- | 680 Ω | motor B+ | 3.3 kΩ |
| A+ | 220 Ω | motor A+ | 1 kΩ | motor B- | 4.7 kΩ |
| A- | 330 Ω | motor A- | 1.5 kΩ | brake + | 6.8 kΩ |
| B+ | 470 Ω | | | brake 0 V | 10 kΩ |

1. Put the test plug on the motor end. Hold one tip of the multimeter on 0 V at the drive end and go over the other cores with the other tip. Each has to show its value within 5 %.
2. No value: the core is open or its pin did not lock. The value of another core: two are changed over. Too low: two touch each other.
3. Both screens against every core: open.
4. Pull at each wire behind its plug, about 10 N. Nothing moves.

**It does not see a crimp that is only bad**, half an ohm more than it should have. That one gets warm: feel both plugs after ten minutes of the first run. Nobody has made or tested one of these cables yet.

## Setting

A new chip gives **one** line a turn. A motor with such a board reports a fault and does not turn. Before the board goes into the motor, a Raspberry Pi Pico (US$4.00) with the program [setting.py](setting.py) writes four things and reads them back. It needs no computer for that, its lamp says what happens. Clock high at rest, data taken at the rising edge, at most 16 MHz, 24 bits in each message:

| Send (hex) | What it does |
|---|---|
| 60 07 0F | lines a turn less one, 999, upper 8 bits |
| 60 08 9C | its lower 6 bits, A B Z on, A and B not changed over |
| 60 0B 20 | the opposites of A, B, Z on legs 1 to 3 |
| C0 00 00 | keep it. The third byte that comes back has to be 55. **Then wait 6 s before the 5 V go off** |

Switch the 5 V off and on and read back: 30 07 00, 30 08 00 and 30 0B 00 give 0F, 9C and 20. If a motor counts backwards, send 9D in place of 9C. Source: data sheet MT6835, version 1.3, pages 14 and 20 to 34.

Once: hold BOOTSEL on the Pico, plug it in, copy the MicroPython file for the Pico onto the drive that opens, and then `setting.py` as `main.py` (with `mpremote cp setting.py :main.py`). Solder six wires of 200 mm between the Pico and a header with six spring tips, two rows of three (Adafruit 5382, A$3.05):

| Pad of the board | V5 | GND | SCK | MOSI | MISO | CSN |
|---|---|---|---|---|---|---|
| Pin of the Pico | 36 (3V3) | 38 | 24 | 25 | 21 | 22 |

For each board: hold the six tips on the six round pads in the middle of its lower side. The lamp blinks fast for 7 s, then slowly. Lift the tips for a second and put them on again: **lamp on means ready**, three blinks mean that the chip did not keep its numbers. The panel stays whole for this, so nothing small has to be held. About 20 s for a board. `python setting.py --test` tries the program with a chip made of software, a good one and five with a fault. No real chip has seen it yet.

The pads have a pitch of 2.54 mm. Their places are in [nest.csv](nest.csv). On the panel all boards share clock and data, and each has its own wire CSN: [field.csv](field.csv). **Give the adapter and the panel the same voltage, 3.3 or 5 V.**

**The test module N21 cannot talk SPI today.** Its stand gives 24 V on pads 7 and 8, which this panel does not use, and loads programs over two wires. For a whole panel at once the Pico would have to be joined to pads 3, 12, 16, 17 and 18, and the switches of the [load card](../panel_card.csv) can choose the board. Nobody has written that yet, and the first line does not need it: `setting.py` does the same work with the six tips.

## Gauge cell

Its wrist sensor AS5048A is read by one wire with pulses: 4,119 parts in 1 ms, the first 16 always high, the last 8 always low. **The MT6835 sends the same pulses** on its leg 10, 994 a second. So this board fits with 5 V, 0 V and PWM, and the program does not change. The factory setting is right for it. It has 12 bits, 0.09 degrees, like today.

## Fitting

1. Side with the parts towards the magnet, 0.8 mm of air between chip and magnet, the middle within 0.3 mm. The data sheet allows 3 mm of air, and says that its error grows with the offset.
2. The holder in the drawings of the motors is made for it: a window of 15 x 15 mm and a rim of 1.5 mm that carries the glue. In the M42P it has to be 1.6 mm thick, which a board house makes from the same files. Our own line only makes 2.0 mm.
3. It has no processor, so it carries no program of its own. Hall effects of the motor field on the chip are not calculated.

`python ../tools_drive/make.py E1` makes all files anew and checks them. Lists for a board house: [board_house](../board_house/README.md).
