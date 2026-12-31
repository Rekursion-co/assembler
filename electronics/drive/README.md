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
| [inrush.py](inrush.py), [made/inrush.csv](made/inrush.csv) | what flows into the empty capacitors when a relay or an output of R1 gives a board its 24 V |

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
| M20F | label roller: one pulse at *start* feeds one label, then it answers *in position* and *ready*. The length is a stored value. With 24 V at *direction* a pulse is a step of 0.1 mm |
| M36 | turns with the speed of its use, which three solder bridges choose |

What protects motor, board and supply:

| Case | What happens |
|---|---|
| Motor stalls | off after 0.3 to 1 s, a pause of 3 to 9 s, then the next trial. For hours. The winding stays below 95 °C in a room of 45 °C |
| Short circuit | comparator, then a pause |
| Supply too low or away | off within 0.1 ms. The place goes into the flash, which takes 0.13 ms at most. The capacitors last 0.56 ms and more, even when the motor pushes with all its force |
| Chip above 105 °C | off until it is cooler |
| Hall sensor broken | off within 12 ms |
| Sensors of the rod do not fit to the place | off. If that is so at power on, it does not move at all |
| Current of the supply too high | goes slower and keeps its force, so no fuse in front of it opens |
| Energy of a motor that slows down | a pump or fan is never braked, it runs out. The highest voltage in the simulation is 23.6 V |

**It learns its motor once, on the bench.** How a Hall sensor stands to the magnet differs from motor to motor. So the board turns the field four times each way, and an actuator then goes to both of its stops. That takes 2 to 6 s. The bench writes the word `LEARN` (0x4C454152) to the address 0x200000FC over the data wire, and reads the answer from 0x20000010: 1 is good, 17 a missing sensor or magnet, 18 a wrong stroke, 19 two wires of the motor changed over, 20 no magnet on the nut. Two changed wires are no fault: the board learns again and takes them as they are. A board that has never learned does nothing.

A pump or a fan learns before its pump head or wheel is on, because the shaft has to follow the field.

## The simulation

`python sim.py` runs the motor, the screw, the load, the magnets with noise and drift, the supply and the program: 249 runs in one to two minutes. It needs Python with numpy and Node. `--check` compares with the saved table, `--test` plants 34 faults, and each has to be noticed.

| | Calculated | Needed |
|---|---:|---:|
| A15 over 30 mm against 30 N: farthest from the place wanted | 0.03 mm | 0.1 mm |
| A15L over 10 mm against 45 N | 0.03 mm | 0.1 mm |
| Speed of the A15 and the A15L | 15 and 12 mm/s | 4.3 mm/s and more |
| Farthest off after a cut of the supply on its way | 0.03 mm | 0.1 mm |
| Two on one fuse of R1: A15 with 30 N each, A15L with 45 N each | 1.62 and 1.75 A | 1.94 A, a tenth below what the fuse holds for ever |
| The same with a poor grease (friction 0.20): A15 with 35 N each, A15L with 45 N each | 2.80 and 2.43 A for 2 s and 0.9 s | the fuse lasts longer than 99 s |
| 1.15 times the largest load of the line at friction 0.20: A15 with 40.3 N, A15L with 51.8 N | they do the whole stroke with 8 and 12 mm/s | 4 mm/s |
| Gripper: force of each finger | 8.7 N | 6 N |
| Gripper: time to shut on a lead, on nothing | 0.39 and 0.44 s | 0.5 s |
| Vacuum pump: starts, current from the 24 V | 24 of 24, 0.66 A | all, 1.2 A |
| Gear motor: starts in both polarities | 24 of 24 | all |
| Label roller: a hundred labels of 25 mm, farthest from its place after any of them | 0.06 mm | 0.15 mm |
| Label roller: time for a label | 0.47 s | 0.6 s |

**The slack of the nut in its thread is not in it.** It comes on top of the 0.03 mm.

### Force, current and the fuse of R1

A small motor needs its current for force, not for speed: nearly all of it becomes heat in the winding. Calculated with a warm winding, two actuators on one fuse of R1:

| Load of each | A15, friction 0.10 | 0.15 | 0.20 | A15L, friction 0.10 | 0.15 | 0.20 |
|---:|---:|---:|---:|---:|---:|---:|
| 10 N | 0.42 A | 0.51 A | 0.60 A | 0.32 A | 0.38 A | 0.43 A |
| 20 N | 0.73 A | 0.97 A | 1.26 A | 0.51 A | 0.65 A | 0.82 A |
| 30 N | 1.14 A | 1.62 A | 2.20 A | 0.75 A | 1.02 A | 1.35 A |
| 35 N | 1.38 A | 2.01 A | 2.80 A | | | |
| 41 N | 1.71 A | 2.56 A | 3.20 A, slowly | | | |
| 45 N | | | | 1.21 A | 1.75 A | 2.43 A |
| 52 N | | | | 1.47 A | 2.18 A | 3.06 A |
| 57 N | | | | 1.67 A | 2.51 A | 3.18 A, slowly |

**The screw is an M2 x 0.4 and not an M3 x 0.5**, because friction takes three quarters of the torque and grows with the diameter. The thinner one needs half the current for the same force. With friction 0.20 the A15 pushes 41 N and the A15L 57 N; with the M3 they ended at 25 and 39 N. The largest loads of the line are 35 N (N10/Z7, two side by side) and 45 N (squeegee N16/F8).

**The fuse behind the 12 V of R1 holds 2.15 A for ever at 50 °C** ([catalogue](../R1/catalogue.csv), kind PTC2) and lasts longer than 99 s with 4.1 A. The converter gives 3.5 A. Both squeegees of N16 press at the same time: 2.43 A with a poor grease, 1.75 A as a rule, and each of them has a fuse of its own. An actuator that is blocked takes 1.8 A, lets go after 0.3 s and waits for 7 s.

### Empty capacitors

An M36 has six capacitors of 10 µF, an M20G has three. The first contact is nearly a short circuit: 38 A at a relay for about 50 µs, which welds small contacts in time, and an output of R1 lets go 18 times before the board has its voltage. So the M36 has a transistor behind its diode that opens within 50 ms, and one wire of the M20G has a resistor of 10 Ω.

| | Without | With |
|---|---:|---:|
| M36 at a relay, highest current | 38 A | 1.8 A |
| M36 at an output of R1 | it lets go 18 times | it never does |
| M20G at an output of R1 | it lets go 9 times | it never does, 2.4 A |

**Leave an M36 without 24 V for half a second before it gets them again.** A contact that bounces does no harm. After 0.05 s its transistor is still open and its capacitors are empty: 31 A. After 0.5 s it is 3.7 A, after 2 s 1.6 A.

### The label roller

Each pulse adds one length to the goal and not to the place where the last label stopped, so the 0.06 mm do not add up. **An error of the roller does:** 0.05 mm more diameter are 0.13 mm a label. So the bench feeds a hundred labels, measures them with a rule and writes the true length in µm to the address 0x200000F8 before the word `LEARN`. 25,000 is what it takes without that. A pulse that comes while a label moves counts for nothing. Tape that jams: it lets go, waits 3 s and ends the same label.

### Which turn is it after power on?

The screw M2 x 0.4 turns 75 times for 30 mm, and the magnet on the shaft looks the same in each turn. The board knows the turn in two ways: it wrote the place down when the supply went away, and four Hall sensors along the rod see two magnets on the nut. Calculated over 3,600 places each:

| | Place was kept | Kept place is lost |
|---|---|---|
| Sensors as on the bench | none wrong | none wrong |
| Sensors 40 K warmer than on the bench | none wrong | none wrong |
| Sensors 80 K warmer | none wrong in the A15, 2 in 1,200 in the A15L | 1 in 3,600 wrong by one turn, 0.4 mm, and 3 in 1,200 |

Without the kept place a third of the places look like two turns (two fifths in the A15L). Then the board is not sure, takes the likelier one and looks again after half a millimetre of way.

## Why the suction tip keeps its bought motor

The motor of the tip of N08 (R5) has to stand within 0.2 degrees. With two Hall sensors beside the shaft an M20 stands **0.4 degrees** off at worst when nothing has changed since the bench, and **4.2 degrees** off when the zero of both sensors has drifted by 0.5 mT. That is a change of temperature that their data sheets allow. The bought motor has an encoder with 1,000 lines a turn, 0.09 degrees. So this one motor stays bought.

## What is not known

- No board and no motor exist. Resistance to heat of the motors, friction of screw and seals, load of the fans and springiness of the fingers are assumed.
- How long one round of the program takes on the chip. 4,000 clocks are there. The program notes the longest round at 0x20000014, look at it first.
- Noise of the bridges in the Hall sensors, which stand 5 to 10 mm away from them.
- The data sheet of the Hall sensor MT9101 is read, but nobody has compared one with it.
