# Our own linear unit

A slide with a lead screw that takes the place of the bought unit KK60. It has the same outside, the same holes and the same shaft, so no bracket changes. **It has only been simulated. Nothing has been built.**

![Computer drawing of the unit without its carriage: base with two ways, four wheels, ground screw with cast nut](../../docs/media/linear-unit.jpg)

## How it is made

| Part | How |
|---|---|
| Two ways | Soft key steel, screwed and glued to the base. The [lathe cell](../Lathe/README.md) grinds both in one clamping |
| Screw | Bar that is bought hard and ground. The lathe cell grinds the thread and the bearing seats into it |
| Nut | Plastic with PTFE, cast round the screw. No grinding, no play at the start |
| Four wheels | Turned, on two small bearings each |
| Studs of two wheels | Thin necks that bend like springs. They keep the wheels pressed on when a wheel is out of round or the unit gets warm |
| Base, blocks and carriage | Milled in the [mill cell](../Mill/README.md) |
| Motor flange | Milled. Only the units with the motor on their end need it: 23 of 32 in the first line |

The version with 300 mm has 40 parts and 21 screws and weighs 2.4 kg, without the flange.

Where a ground screw runs in a bracket of a machine, its nut gets a housing of its own. It has the flange of the ball nut whose place it takes: [own_nuts.pdf](../Stages/own_nuts.pdf) shows the housing, the thread and how to cast the plastic.

## Where it fits

`src/choose.py` tests each axis of the line for load, life, wear, torque and speed.

| | Ours | Stays bought |
|---|---:|---:|
| Linear units | 50 | 20 |
| Ball screws | 46 | 9 |

That is **96 of 125**. The material costs US$1,150, the bought ones US$6,470, both without freight and reserve. [choice.csv](data/choice.csv) gives the reason for each axis that stays bought. Most often the load is too high for the wheels, or the nut would wear out too soon.

## What the simulation shows

| Question | Hardest axis | Allowed |
|---|---:|---:|
| How hard do the wheels press on the way? | 415 N/mm² | 450 |
| How far do the wheels run? | 1,017 km | at least 1,000 |
| How far does the carriage give way? | 0.006 mm | 0.05 |
| How long does the nut last without a pause? | 2,300 hours | at least 2,000 |
| Has the motor enough torque? | 1.69 times | at least 1.5 |
| Do the wheels stay pressed on, warm or cold? | 28 N left of 60 | at least 15 |

Some of these values pass with little reserve. They are limits of the choice: an axis that does not pass keeps its bought unit.

## What we do not know

- **Wear and friction of the nut.** Values from tests of similar plastics differ by ten times. We used the middle. If the nut wears three times as fast, 78 of the 96 axes are left. Trial P23 measures it.
- **How round the wheels run, and how long it takes to put a unit together.** We assumed 4 µm and one hour. Trial P21 measures both.
- **The price of the hard bar.** One shop asks US$47 a kilogram, we counted 17. It needs a quote.

All of this is finding F146 in [findings.csv](../../planning/findings.csv).

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Limits, assumptions and prices. Change these |
| `src/cell.py` | Parts, screws and moves of the unit |
| `src/choose.py` | Decides for each axis, and writes the bill |
| `src/nuts.py` | Housing of the nuts that run in a bracket, with its drawing and check |
| [data/](data) | Generated, do not change |

```sh
python design/Linear/src/cell.py --check
python design/Linear/src/choose.py
python design/Linear/src/nuts.py --check
cd verify && cargo run --release -- linear
```

## Sources

- Guide wheels, their load and life: [Machine Design](https://www.machinedesign.com/archive/article/21813669/getting-on-track-with-guide-wheels), [Bishop-Wisecarver](https://bwc.com/pdf/catalog/White_Paper_DualVee_Selecting_and_Sizing_Guide_Wheels.pdf)
- Pressure that soft steel stands: ISO 6336-5
