# N22 Sensor maker

A small machine that calibrates sensors. The line makes their boards, N22 turns each board into a sensor that tells the truth: it moves the sensor in front of a target or presses on it, reads a reference at the same moment, and writes the table into the sensor.

![N22 with its sled, its press and the nest](module.png)

> **Nothing here has been built or tested.** Drawings, programs, calculations and simulations only. [Use it at your own risk](../../../DISCLAIMER.md).

## What it is for

One line has 127 sensors for distance, light, metal and force. They come from six makers, one of whom gives a price only on request, and the dearest cost US$500 each. The electronics in them are cheap. What costs money is that somebody has calibrated each one. N22 does that.

| Kind | Takes the place of | How N22 calibrates it |
|---|---|---|
| [T1](../../../electronics/T1/README.md) distance | 13 laser distance sensors | sled in front of a white target, place read by a glass scale of 1 um |
| [F1](../../../electronics/F1/README.md) force | 35 load buttons to 890 N | press, force read by a bought cell with a certificate |
| [I1](../../../electronics/I1/README.md) metal | 27 proximity switches | steel target above the coil |
| [G1](../../../electronics/G1/README.md) light gate | 40 of 49 pairs and reflection sensors | a chosen sender, a chosen receiver and a white card look down from the press |

None of them guards a person. Door switches and stop circuits stay bought and approved.

## Two ways to use it

**Alone on a bench.** N22 needs nothing of the line. So its sensors can already go into the first line: a board house makes the boards, a person lays one after another into the nest. The lid has two switches with two relays, because the press is strong enough to crush a finger.

**Inside [N21](../N21/README.md).** It stands on the four threads of the tape cassette. The head of N21 takes the sensors from an insert, lays them into the nest and puts them back. Nobody has to be there.

## What it can do

| | |
|---|---|
| Sensor | up to 46 x 50 x 21 mm, contacts on its lower side, places in [sensors.md](../../../electronics/sensors.md) |
| Sled | 206 mm of way, place known within 2 um over 10 mm (calculated) |
| Press | 981 N with one cell, 49 N with the other, 33 mm of way |
| Time | simulated: 2 min for a distance sensor, 1.7 min for a force button, 1.4 min for a metal switch, 0.6 min for a light gate. With warming up and handling 6.5 h for all sensors of a line (calculated) |
| Size and mass | 232 x 370 mm, 515 mm high, about 14 kg |
| Building it | US$649 of parts, about 12 hours of putting together and trials by [sequence.csv](sequence.csv). Making its 40 parts comes on top. None of it is in the [26.9 days](../../../README.md) of the line, which runs with bought sensors too |
| Current | 48 V and 24 V. One [step drive D4](../../../electronics/D4/README.md) and one [card C1](../../../electronics/C1/README.md) stand below its deck |

## How it works

![Nest, lever, tips and target](nest.png)

- The sensor lies on five spring contacts: supply, 0 V, output, the calibration wire and a spare one. A lever with a spring holds it with 5 N. A cam opens the lever when the sled comes to the place where sensors are laid in, so it needs no motor of its own. The cam ends flat: without current nothing pushes the sled away.
- **Distance.** First the sensor gets warm. Then the sled goes through the range in 32 steps, and at each one it stops at 16 spots that lie 7 um apart. One spot alone is wrong by the grain of the target, the mean is not. The scale and the motor have to agree within 0.15 mm, otherwise the machine stops.
- **Force.** The press comes down in steps that are shorter than a stiff sensor needs for too much force. Nine points going up to 3 % above the range, five for the check going down, so hysteresis is seen too. This sensor gets 5 V, all others 24 V.
- **Metal.** The sensor learns its raw numbers at 13 places, two of them where it has to switch. Then the target passes both places in small steps and the real ones are measured.
- **Light.** The sled brings the gate below the lamp, the eye or the card, and the press brings these to the right height. A gate that sees less than the weakest parts of their data sheets give is refused.
- After the table is stored the sensor is read again at places between the points, and its output is measured. A sensor that is not good enough is refused, with the reason. That does not stop the machine.

## Files

[Parts](parts.csv) · [Drawings](drawings.pdf) · [Holes](holes.csv) · [Screws and joints](joints.csv) · [Wires](wires.csv) · [Things to buy](purchased.csv) · [Price](price.csv) · [Assembly](sequence.csv) · [Axes](axes.csv) · [Accuracy](accuracy.csv) · [What to do for each sensor](recipes.csv) · [Pockets of the inserts](tray.csv) · [Measures for the program](geometry.csv) · [Hazards](hazards.csv) · [Trials](trials.csv)

```sh
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py                     # collisions on all ways
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py --with-n21 nest     # N21 lays sensors in
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py --with-n21 travel   # N21 travels over it
"C:/Program Files/FreeCAD 26.3/bin/python.exe" src/build.py --write             # STEP files and tables
python src/draw.py             # drawings and pictures
python ../tools/price.py N22   # price
python src/jobs.py             # job lists for the bench and for N21
python src/bench.py --test     # the lid and its relays
python ../../Control/test_calibrator.py   # calibrates every kind of sensor in the simulation
```

That last check runs the real control program against the real programs of the card and of the sensors. Only the physics between them is simulated. It needs `cargo build --release` first.

The Rust model `sensor_maker` in `verify/` checks the tables without using any of these programs.

## Build it and use it

1. Make and buy the parts, put them together as in [sequence.csv](sequence.csv).
2. Do the trials S1 to S6, S8 and S9, with `--trial` behind the order of step 3. Without it the program does not start before the hazards of the bench are signed in [hazards.csv](hazards.csv). Put the measured heights of the tips into [geometry.csv](geometry.csv) and the values of the certificate into the card.
3. On a bench: `python3 src/bench.py "T1 30" --net eth0 --card /dev/ttyUSB0`.
4. In the line: write `"N22": {"card": "/dev/ttyUSB8"}` beside N21 into `modules` in `design/Control/site.json`.
5. Trial S7: let our sensor run beside the bought one before it takes over.

## What is not proven

- **Everything that needs a hand on metal.** Friction of the lever, dust on the contacts, play in the nut, warmth of the motors: nobody has measured any of it.
- **Only the program protects the load cells.** The motor of the press can push harder than the 1,177 N that the large cell stands. Trial S5 finds the current that is just enough.
- **The lid has to be judged.** Two switches and two relays are drawn, and the program watches them. Whether that is enough by ISO 13849 must be decided by somebody who may decide it.
- **Sizes of bought parts.** The nut of the sled motor, the switches and the gap of the scale are drawn from data sheets or similar parts. Measure them before drilling.
- **The sensors are new too.** Their own pages say what has been simulated and what has not. The bought sensor fits the same place and stays the way back.
