# The gauge cell

A small arm that breaks the sharp edges of parts and measures them. Until now people do both by hand. **It has only been simulated. Nothing has been built, and it has not measured anything yet.** Do not order parts from these files.

![Computer drawing of the gauge cell without its housing: two trays, probe, cutter, brush, the clamp that turns parts over, and the arm that holds a plate over the cutter](../../docs/media/gauge-cell.jpg)

It stands on a long shelf in the north-east that was free, above the motor cell, and weighs about 89 kg. So the Assembler needs no second machine for it.

## Why this comes next

After motors, milled parts, shafts and screws, most of what a line still buys cannot be made here: approved power supplies and locks, raw metal, hardened rails, camera chips. So this time we also looked at the work.

| What a cell could take over | Worth for one line, at most | Could the Assembler do it? |
|---|---:|---|
| Raw metal, safety parts, supplies | US$41,000 | No. Metal needs a furnace, a copy of a safety part has no approval |
| **Edges and measuring by hand** | US$19,100 | **Yes, for parts that fit** |
| Boards from a board house | US$9,500 | Yes, that module exists already: [N21](../Modules/N21/README.md) |
| Carrying parts between stations | US$6,500 | Later. It needs a vehicle in the aisle |
| Sawing | US$4,600 | Partly. The saw works alone already between two bars |
| Rails with their carriages | US$3,600 | Not yet. Their tracks are hardened and ground |

The 19,100 are an upper bound: nine tenths of all edges and all measuring. What the cell really saves is about a third of it, see below. The numbers for carrying and sawing are upper bounds of the same kind, and a closer look would shrink them too.

## How it works

1. **Load.** A person puts parts on the mat of a tray and slides it in. A camera on the arm finds them.
2. **Measure the outside.** Two jaws hold the part over a probe that stands still. That also tells where the edges really are.
3. **Break the edges.** The arm moves the part along a small cone. A plastic ring round the cone touches the part, so the chamfer is always as deep as the ring allows. A brush rounds the upright corners.
4. **Turn over.** Two pads hold the part, the jaws let go, and the pads turn it.
5. **Measure the sizes of the inspection plan.** The same probe touches a bore of known size in the [master plate](masterplate/README.md) before and after. Only the difference counts, so slow errors fall out.
6. **Sort.** Good parts go to the second tray. A part with a doubtful or wrong size goes back to the first one, with a note for a person.

![The same cell while two pads hold a part and the arm waits above it](../../docs/media/gauge-turn.jpg)

Nothing is clamped by hand, and no part needs its own fixture. Aluminium and steel each have a filter cassette and a brush.

## What fits

| | |
|---|---|
| Largest part | 320 x 160 x 60 mm |
| Longest part | 492 x 140 x 40 mm, one half after the other |
| Smallest part | 16 x 8 x 3 mm |
| Heaviest part | 4 kg |

1,892 of the 3,896 jobs in the plan of the line fit. **The cell takes 1,370 of them**, those that save a person at least one minute. With all of them it would work twice as long and save the same.

## What the simulation shows

| Question | Answer |
|---|---|
| How long does it take for one line? | 182 hours, or 9.5 days, day and night. The line is planned for 28.3 days |
| How much hand work falls away? | 70 of about 350 hours for edges and measuring |
| Does anything collide? | No, in 1,864 moves with seven parts |
| How wide is a chamfer? | 0.14 to 0.49 mm in 998 of 1,000 places. 0.1 to 0.5 are allowed |
| How exact is a bore of 22 mm? | 1.9 µm, 19 of 20 times |
| How many bad sizes does it pass? | At worst 109 in a million. The parts that come in are assumed to have 2,700 |
| How many good ones does it hand back? | 3 of 100 |
| What if it measures twice as badly? | Then it can judge a third of those sizes. The edges stay as they are |
| Do the neighbours disturb it? | Hardly. It waits when the shelf shakes three times as hard as usual |
| Does it make sparks or dust that can burn? | In the model there is 21 times less dust in the air than allowed. That does not cover the filter, see below |

## What it costs and saves

| | US$ |
|---|---:|
| The cell, with freight and 20 % reserve | 5,070 |
| Pay that one line saves | 6,030 |
| Cutters, brushes and filters for one line | 550 |

So it pays for itself with the first line, and the line is ready a little earlier (27.7 instead of 28.3 days, 19 of 20 times).

**It replaces no bought part.** Its price comes on top of the parts of a line ([every step](../../planning/price_plan.csv)). In the first line it does the job of H-Finishing, which waits. What it takes away is hand work and the need for people who can measure to a few micrometres.

## What people still do

- **Parts that do not fit**: long bars, large plates, sheets under 3 mm, very small parts.
- **Edges inside narrow slots and pockets.** The cone needs about 7 mm of room. The files do not say how many parts have such edges, so the saving above is a little too good.
- **Welded parts** and the gaps in assemblies.
- **Bores under 3.5 mm**, threads, roughness, and the length of parts over 320 mm.
- **Everything that is bought.** About 40 hours of looking at deliveries stay.
- **Judging.** A person decides about every part that the cell hands back.

The surface plate, the micrometers and the tumbler are still bought.

## What still comes from outside

Rails, ball screws, bearings, a glass scale, a camera, a [master plate](masterplate/README.md) with a certificate, cutters, brushes, drives and the control. Motors come from the [motor cell](../Motors/README.md): eleven, in seven kinds.

## Before anybody builds it

- **It can hurt people.** The arm pushes harder than 100 N and the cone turns with 9,000 rpm. One lock with a bar holds all four hatches, and springs at each hatch tell whether it is shut. The [circuit](electrical/README.md) stops the cell with every single fault that we played. The boards and springs are our own and have no approval, so a safety person has to accept them. If not, bought switches take their place, about US$87 each ([F148](../../planning/findings.csv)).
- **It can burn.** Fine aluminium with steel dust burns very hot. Cassettes and brushes are separate, and a pin tells which cassette is in. Nobody who may judge it has looked at that (F149).
- **It may measure worse than calculated.** The probe is our own and does not exist yet. Its error, the friction of the pads and the tilt of the arm are assumptions (F150).
- Drawings and lists for a workshop are in [build](build/README.md), the wiring is in [electrical](electrical/README.md). They are calculated, not signed. Start with [open_points.csv](build/open_points.csv). Many prices are guesses.
- Three hatches are reached from the floor of the aisle, the fourth from the bay of the lift N01.
- Trial P24 measures one ring 25 times, P25 moves plates by hand along the same cone. Until both pass, the plan keeps the people.

## Files

| Path | What |
|---|---|
| [inputs/process.csv](inputs/process.csv) | Every assumption about gripping, cutting and measuring, with its reason. Change these |
| [inputs/](inputs) | Prices, and which parts may touch |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | The moves with six parts, with the master plate and with the ground bar |
| [masterplate/](masterplate/README.md) | Sheet, sizes to measure and care of the plate that every bore and depth is compared with |
| `src/work.py` | What the cell does for one line, how long it takes, and 60 plans of the line with and without it |
| `src/draw.py` | The pictures |
| [data/](data) | Generated, do not change |

```sh
python design/Gauge/src/cell.py                # parts, screws, axes
python design/Gauge/src/program.py             # moves
python design/Gauge/src/work.py                # half a minute
cd verify
cargo run --release -- gauge                   # collisions, grip, chamfer, stiffness, errors, dust, time, price
cargo run --release -- gauge stiff             # how far the arm gives, and how it swings
```

## Sources

- Sizes, tools and minutes of each measurement: [inspection plan](../Parts/inspection.csv). Hours for edges: `design/src/schedule.py`
- Limits for dust: a quarter of the lowest amount that can burn, as for the [extractor](../Extractor/README.md)
- Every other value has its reason in [process.csv](inputs/process.csv). Where it says guess or assumption, nobody has measured it
