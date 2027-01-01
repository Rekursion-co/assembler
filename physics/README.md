# The simulated factory

The real control program runs all 56 machines, and instead of motors, heaters and pumps it meets a simulation of them. So it has to cope with weight, lag, friction, a voltage that sags, an oven that heats slowly and a cup that leaks.

**Nothing here has been built.** The simulation is only as good as its [61 values](parameters.csv), and most of the unknown ones wait for a [trial](../planning/README.md#trials).

```sh
cargo run --release -- scenes               # all three scenes, a bit more than a minute
cargo run --release -- broken               # breaks one part after the other
cargo run --release -- models physics       # single questions, three seconds
cargo run --release -- oven --search        # looks for a solder recipe
```

![The solder curve of the simulated oven](../docs/media/solder-curve.svg)

## How it fits together

```mermaid
flowchart LR
  P["Control program<br>design/Control, Python<br>the one for the real machines"] -- orders --> B["world.py<br>thin bridge"]
  B --> W["Simulated factory<br>verify/src/physics, Rust"]
  W -- places, levels, temperatures --> B
  B --> P
  W -- report --> J["Judges<br>verify/src/scenes.rs, Rust"]
```

| What is simulated | How | Where |
|---|---|---|
| 205 motors with screw, belt, rack or worm | Torque curve of the maker, inertia, weight, friction, force of the work, position control. Steps of 2 ms | [drives.rs](../verify/src/physics/drives.rs), [motors.rs](../verify/src/physics/motors.rs) |
| Supplies of 48 V, 325 V and 24 V | Capacitors, current limit, giving up after 3 s, brake choppers, energy that sinking loads give back | [drives.rs](../verify/src/physics/drives.rs), [world.rs](../verify/src/physics/world.rs) |
| Brakes | Closing time, torque, drives that hold on until the brake grips | [drives.rs](../verify/src/physics/drives.rs) |
| Short circuits and switching on | Fuse curves of ISO 8820-3, heat in the cable of IEC 60364-5-54, inrush of all supplies | [power.rs](../verify/src/physics/power.rs) |
| Heat of motors, cabinets and room | Winding and body, fans, walls, a day of eight hours | [heat.rs](../verify/src/physics/heat.rs) |
| The solder oven with its board | Element, air, metal, board with a warm and a cold place, insulation in eight layers, cut-out relay | [heat.rs](../verify/src/physics/heat.rs), [recipe.rs](../verify/src/physics/recipe.rs) |
| Vacuum | Pumps, tank, valve, leak at the cups | [vacuum.rs](../verify/src/physics/vacuum.rs) |
| The steel frame | One swing in each direction, fitted to the frame calculation, pushed by every axis | [frame.rs](../verify/src/physics/frame.rs) |

## One sensor in its nest

[nest.py](nest.py) is a second, smaller world: the module [N22](../design/Modules/N22/README.md) with one sensor in it. Three real programs talk to each other here, the control program, the program of the card C1 and the program of the sensor. Between them stand simulated optics, coils, bending metal and a press, see [nest.rs](../verify/src/physics/nest.rs). At the end the finished sensor is put in front of known distances, forces and lights, and what it shows is compared with them.

```sh
python design/Control/test_calibrator.py    # twelve kinds of jobs, three pieces of each, 16 planted faults, about a minute
```

## The scenes

| Scene | What happens |
|---|---|
| `alone` | Every machine runs its own list by itself |
| `together` | All machines begin at the same moment |
| `oneproduct` | One product goes from the store through the whole line to the finished device. A simulated person carries and confirms |
| `made`, `madeproduct` | The same as `alone` and `oneproduct`, with the motors that the [motor cell](../design/Motors/README.md) makes. All of them came out badly: wide air gap, weak magnets, more losses |

[results.csv](results.csv) holds what the judges said. Beside the scenes stand single questions: a stop and a power cut at the worst moment, two thousand sets of unlucky values for every motor, a short circuit at the end of every cable.

## What it found

| Found | Now |
|---|---|
| The solder would never have melted. The board stayed at 205 °C, and the heater was too weak for most ovens that are possible | Stronger heater, new recipe. Trial P02 measures the oven, then `oven --search` finds its recipe |
| The lift feeds 800 J back each time it goes down, and the resistor that burns them was on no list | On the lists |
| Three heavy turntables started faster than their motors were chosen for | They start gently |
| Two of the three thermocouples of every heater were not bought, and all ran through copper wire | Bought, with their own leads |
| In a power cut the suction cups let go. The papers said they hold | Papers corrected |
| The motor of the lift was too weak in one of 14 sets of unlucky values, because the program held it at its rated torque | It may give 130 % for a short time. Trial T6 measures the worm gear |
| A short circuit at one gate cassette switched off its neighbours | A faster fuse |
| Force buttons got 24 V although they stand 5 V, and their table ended so early that they showed an overload at their own full force | Both corrected in the calibration program |
| In one of ten possible ovens no recipe works | [Open](../planning/findings.csv). Trial P02 measures the oven |
| A closed room round the line gets 38 °C on a day of 28 °C without cooling, and over 60 °C with all four cells at work | [Open](../planning/findings.csv). A closed room round the line needs 11 kW of cooling, an insulated hall of 350 m² 20 kW: `python design/src/hall.py` |

## What it cannot see

- **Contact.** Nothing touches anything: no chips, no glue, no wire that bends, no part that sticks. Collisions have their own check, `sweep`.
- **A coupling that slips.** The drives report the motor and not the load. Only a camera or a home switch can see it.
- **Radio noise, bad crimps, dirt, tired people.**
- **Its own mistakes.** The same author wrote the design and the simulation. That is why each value names its source and why faults are planted on purpose.

## Change a value

Each line of [parameters.csv](parameters.csv) has a likely, a lowest and a highest value, says where it comes from, and names the trial that measures it. When you have measured one, put your value in and narrow the range. Then run `cargo run --release -- models physics` and see what changes.
