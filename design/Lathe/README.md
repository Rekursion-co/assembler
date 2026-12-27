# The lathe cell

A small lathe that also grinds. It makes the shafts, the lead screws and the guide ways of the Assembler's own linear units. **It has only been simulated. Nothing has been built, and it has not cut anything yet.** Do not order parts from these files.

![Computer drawing of the lathe cell without its housing: bed, headstock, carriage with grinding wheel and tools, tail, and the coolant tank in front](../../docs/media/lathe-cell.jpg)

It stands on the free shelf in the north-east, above the motor cell, and weighs about 240 kg. So the Assembler needs no second machine for it.

## Why a lathe comes next

After motors and milled parts, this is what one line still buys and what a cell of its own could change:

| Bought today | Price for one line | Could the Assembler make it? |
|---|---|---|
| Power supplies, door locks, stop circuits | US$15,300 | No. A copy of our own has no approval |
| Aluminium | US$14,800 | Not here. It needs a furnace |
| **Linear units and ball screws**, and a used lathe for all turned parts | US$7,900 and US$8,600 | **Yes, most of them.** One machine that turns and grinds makes the parts of both |
| Cables with plugs | US$6,100 | Partly. A second die for N07 is enough, no cell |
| Rails with their carriages | US$3,600 | Not yet. Their tracks are hardened and ground to a few thousandths of a millimetre |

An earlier comparison rejected precision motion, because it needs hardened tracks and a long grinder. This cell avoids both: [our own unit](../Linear/README.md) rolls on wheels, its ways stay soft, and its screw is ground from a bar that is bought hard.

## How it works

1. **Load.** A person puts a bar or a base plate in and closes the hatch.
2. **Turn.** A disc with five tools turns, bores, drills and cuts threads in parts up to 30 mm thick.
3. **Grind a screw.** A wheel of 150 mm tilts by the lead angle and grinds the thread into a hardened bar in many passes of 0.008 mm. The last 0.1 mm come off in passes of 0.004 mm, so that no softened steel stays. A rest follows the wheel and carries the thin bar.
4. **Grind the ways.** The spindle stands upright and a small wheel with a groove grinds both ways of a base without taking it off. That keeps them parallel.
5. **Measure.** Two probes measure the diameter against a master pin. A glass scale reads the carriage.

The large wheel is dressed to one narrow rib. The same rib grinds the thread, the bearing seats and the grooves for rings. A wide wheel would cut into the thread beside a seat.

![The same cell while it grinds the two ways of a base](../../docs/media/lathe-ways.jpg)

## What the simulation shows

| Question | Answer |
|---|---|
| What does it make for one line? | 96 screws, the ways of 50 linear units and 630 turned parts |
| How long does it take? | 18.4 days, day and night: 288 hours of grinding and 86 hours of turning. The line is planned for 28.3 days |
| How long can a part be? | 662 mm. The longest screw has 638 mm |
| Does anything collide? | No, in 331 moves |
| How exact is a bearing seat? | 2.7 µm either way, 4.5 are allowed |
| How exact is a screw? | 25 µm over 300 mm, 50 are allowed |
| Does grinding soften the hard steel? | No. The heat does as much as one hour at 173 °C, 250 are allowed |
| Does it chatter? | Not in the model. Steel stays calm up to 0.62 mm of depth, the cell takes 0.4 mm |
| Does a burst wheel stay inside? | The wall takes 4 times its energy by a textbook formula. That is no proof, see below |
| Does the shelf hold it? | Yes, with twice as many ribs in the panels below its feet |
| Does it shake the line? | About as hard as the service cassette and the motor cell do. Its slides start slowly for that reason |

## What it costs and saves

| | US$ |
|---|---:|
| The cell, with freight and 20 % reserve | 8,300 |
| Bought units and screws that fall away in one line | 8,580, and 4,250 in the first one |
| Material for our own units and screws | 1,520 |
| Used lathe with its tools that falls away once | 8,360 |

After 84 hours of people who put units together, a whole line saves about **US$2,900**. The first line uses fewer of these units, so there the cell saves only about US$440 after 51 hours of people. But the used lathe falls away too. Together that is about 1.06 times the price of the cell: in the first line it costs as much as a used lathe, and it pays back with the second one.

**It does not make the line faster.** The people at the lathe were not what the line waited for. The pay falls by less than US$900.

The cell is part of the first line and is made before the other cells, because it turns their shafts. It raises the price of the parts there ([price_plan.csv](../../planning/price_plan.csv)): bought lead screws take the place of the longest ball screws, and 17 kinds of machines wait, so fewer bought units fall away. The used lathe that the workshop would need instead costs more than that.

## What still comes from outside

- **29 turned parts** thicker than 30 mm. A workshop makes them. The saving above already counts US$45 for each.
- **20 linear units and 9 ball screws** where load, wear or torque is too much for our own ones.
- **Hardened round bar, wheels, bearings, collets, rails, the glass scale, drives.**
- **Six round parts of the first cell.** It cannot turn its own. A workshop makes them for about US$45 each, a guess that the table counts.
- **Motors** come from the [motor cell](../Motors/README.md), ten of them, in seven kinds.

## Before anybody builds it

- **It can hurt people.** A grinding wheel that bursts throws pieces at 30 m/s. The housing is only calculated. The hatches have locks and a [safety circuit](electrical/README.md), and nobody who may judge them has signed ([F144](../../planning/findings.csv)).
- **It can burn.** Wet aluminium chips give off hydrogen, and with steel dust they burn very hot. Each metal needs its own tray and its own coolant, and nothing checks that yet (F145).
- Drawings and lists for a workshop are in [build](build/README.md), the wiring is in [electrical](electrical/README.md). They are calculated, not signed. Start with [open_points.csv](build/open_points.csv). Many prices are guesses.
- A person loads it from the floor of the aisle, which now ends 26 mm before the lift N01.
- Trial P21 builds the first linear unit, P22 looks for burnt steel, P23 wears out a nut. The plan counts on them. If one fails, the first line needs the used lathe and the bought units again.

## Files

| Path | What |
|---|---|
| [inputs/process.csv](inputs/process.csv) | Every assumption about grinding and turning, with its reason. Change these |
| [inputs/](inputs) | Prices, and which parts may touch |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | The largest moves with a screw, a base and a turned part |
| `src/work.py` | What the cell has to make for one line, how long it takes, and 60 plans of the line with and without it |
| `src/draw.py` | The pictures |
| [data/](data) | Generated, do not change |

```sh
python design/Linear/src/choose.py             # which axes get our own unit
python design/Lathe/src/program.py --check     # writes parts and moves again
python design/Lathe/src/work.py                # half a minute
cd verify
cargo run --release -- lathe                   # collisions, heat, chatter, exactness, time, price
cargo run --release -- linear                  # the linear unit
```

## Sources

- Heat under a grinding wheel: the moving band of Jaeger. Tempering: the rule of Hollomon and Jaffe. What decides whether steel burns: Guba, Heinzel and others, [thermal limits of profile grinding](https://media.suub.uni-bremen.de/bitstream/elib/6940/3/Guba_Heinzel_et_al_GearProfileGrinding_ThermalProcessLimit_AnalogyTrial_AnalyticProcessModel_2020_accepted-version_CIRPJ-D-20-00310_R1_PDFA.pdf)
- Cutting pressure and damping: as in the [mill cell](../Mill/README.md)
- Price of hardened bar: [DamenCNC, 8 mm](https://www.damencnc.com/en/8mm-linear-motion-shaft-precision/a165)
