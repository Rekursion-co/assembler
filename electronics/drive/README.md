# Drives for our own small motors

One circuit and one program turn the motors M15, M20 and M36 that the first line winds itself. Two boards carry it: [A15](../A15/README.md), a strip for actuators, grippers and gear motors, and [M36](../M36/README.md), a square for pumps and fans.

> **Nobody has built or measured these boards.** Everything here is drawn, calculated or simulated, and no chip has run the program. [Use it at your own risk](../../DISCLAIMER.md).

| | |
|---|---|
| [requirements.csv](requirements.csv) | what each motor needs, with the source of each line and our answer |
| [../tools_drive/core.py](../tools_drive/core.py) | the circuit that both boards share |
| [../tools_drive/shop.csv](../tools_drive/shop.csv) | parts, prices of 31 December 2026, height, heat of the oven |
| [settings.csv](settings.csv) | what the program knows of each motor and use |
| [core/](core/src/lib.rs), [chip/](chip/src/lib.rs) | the program: logic that a computer tests, and the registers of the chip |
| [sim.py](sim.py), [made/sim.csv](made/sim.csv) | the simulation and what it gives |

## The circuit

- **Processor** STM32G031, the one of T1 and G1. It measures and works out everything 16,000 times a second.
- **Three half bridges:** driver EG3033 and three pairs of transistors JMTQ170C04D (40 V, 16 and 38 mΩ). The bridges work at 32 kHz.
- **Currents** of two phases over 20 mΩ, ten times amplified. The third one is the sum of both.
- **A trip without the program:** a comparator switches the bridges off at 5.7 A within a few µs, even when the program hangs.
- **Two Hall sensors at a right angle beside a magnet on the shaft** give the angle at standstill too. So the motor starts from every angle and never runs backwards first.
- Diode against wrong polarity, fuse, and a diode that ends peaks above 26 V.

**Why sensors on a pump.** Without them the program has to turn the field by itself until the motor is fast enough. In the simulation the vacuum pump then starts in 0 of 8 trials and the fan in 0 of 8. With them it is 24 of 24. Two sensors cost US$0.48.

**Why not a finished drive chip.** One with everything inside costs more than US$4 alone. All parts of the A15 cost less than that.

## The program

| Kind | What it does |
|---|---|
| A15, A15L | goes to the place that 4 to 20 mA ask for, switches off there, says the place back as 0 to 3.3 V |
| A15G | shuts and opens the gripper, answers *ready* and *in position* |
| M20G | turns with its speed, one way or the other as the polarity of the 24 V says |
| M36 | turns with the speed of its use, which three solder bridges choose |

What protects motor, board and supply:

| Case | What happens |
|---|---|
| Motor stalls | off after 0.5 to 1 s, a pause of 3 to 9 s, then the next trial. For hours. The winding stays below 75 °C in a room of 45 °C |
| Short circuit | comparator, then a pause |
| Supply too low or away | off within 0.1 ms. The place goes into the flash within 2 ms, the capacitors last that long |
| Chip above 105 °C | off until it is cooler |
| Hall sensor broken | off within 9 ms |
| Sensors of the rod do not fit to the place | off. If that is so at power on, it does not move at all |
| Current of the supply too high | goes slower and keeps its force, so no fuse in front of it opens |
| Energy of a motor that slows down | a pump or fan is never braked, it runs out. The highest voltage in the simulation is 23.6 V |

**It learns its motor once, on the bench.** How a Hall sensor stands to the magnet differs from motor to motor. So the board turns the field four times each way, and an actuator then goes to both of its stops. That takes 2 to 6 s. The bench writes the word `LEARN` (0x4C454152) to the address 0x200000FC over the data wire, and reads the answer from 0x20000010: 1 is good, 17 a missing sensor or magnet, 18 a wrong stroke, 19 two wires of the motor changed over, 20 no magnet on the nut. Two changed wires are no fault: the board learns again and takes them as they are. A board that has never learned does nothing.

A pump or a fan learns before its pump head or wheel is on, because the shaft has to follow the field.

## The simulation

`python sim.py` runs the motor, the screw, the load, the magnets with noise and drift, the supply and the program: 209 runs in about 30 s. It needs Python with numpy and Node. `--check` compares with the saved table, `--test` plants 27 faults, and each has to be noticed.

| | Calculated | Needed |
|---|---:|---:|
| A15 over 30 mm against 30 N: farthest from the place wanted | 0.03 mm | 0.1 mm |
| A15L over 10 mm against 45 N | 0.03 mm | 0.1 mm |
| Speed of the A15 and the A15L | 15 and 13 mm/s | 4.3 mm/s and more |
| Farthest off after a cut of the supply on its way | 0.03 mm | 0.1 mm |
| Current from the 12 V while it moves | 0.38 and 0.42 A | 0.8 A for two, fuse of R1 |
| Gripper: force of each finger | 10.4 N | 6 N |
| Gripper: time to shut on a lead, on nothing | 0.40 and 0.44 s | 0.5 s |
| Vacuum pump: starts, current from the 24 V | 24 of 24, 0.62 A | all, 1.2 A |
| Gear motor: starts in both polarities | 24 of 24 | all |

**The slack of the nut in its thread is not in it.** It comes on top of the 0.03 mm.

### Which turn is it after power on?

The screw M3 x 0.5 turns 60 times for 30 mm, and the magnet on the shaft looks the same in each turn. The board knows the turn in two ways: it wrote the place down when the supply went away, and four Hall sensors along the rod see two magnets on the nut. Calculated over 3,600 places each:

| | Place was kept | Kept place is lost |
|---|---|---|
| Sensors as on the bench | none wrong | none wrong |
| Sensors 40 K warmer than on the bench | none wrong | 1 in 3,600 wrong by one turn, 0.5 mm |

Without the kept place about a fifth of the places look like two turns. Then the board is not sure, takes the likelier one and looks again after half a millimetre of way.

## Why the suction tip keeps its bought motor

The motor of the tip of N08 (R5) has to stand within 0.2 degrees. With two Hall sensors beside the shaft an M20 stands **0.4 degrees** off at worst when nothing has changed since the bench, and **4.2 degrees** off when the zero of both sensors has drifted by 0.5 mT. That is a change of temperature that their data sheets allow. The bought motor has an encoder with 1,000 lines a turn, 0.09 degrees. So this one motor stays bought.

## What is not known

- No board and no motor exist. Resistance to heat of the motors, friction of screw and seals, load of the fans and springiness of the fingers are assumed.
- How long one round of the program takes on the chip. 4,000 clocks are there. The program notes the longest round at 0x20000014, look at it first.
- Noise of the bridges in the Hall sensors, which stand 5 to 10 mm away from them.
- The data sheet of the Hall sensor MT9101 is read, but nobody has compared one with it.
