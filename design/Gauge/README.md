# The gauge cell

A small arm that breaks the sharp edges of parts and measures them. Until now people do both by hand. **It has only been simulated. Nothing has been built, and it has not measured anything yet.** Do not order parts from these files.

![Computer drawing of the gauge cell without its housing: two trays, probe, cutter, brush, the clamp that turns parts over, and the arm that holds a plate over the cutter](../../docs/media/gauge-cell.jpg)

It stands on a long shelf in the north-east that was free, above the motor cell, and weighs about 90 kg. So the Assembler needs no second machine for it.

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

The 19,100 are an upper bound: nine tenths of all edges and all measuring. What the cell really saves is far less, see below. The numbers for carrying and sawing are upper bounds of the same kind, and a closer look would shrink them too.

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
| Materials | Aluminium and steel |

The first count only compared the size of each part with this table, and it was much too good. Now a program plans the moves for every part from its drawing. A second program checks each list again and looks for mistakes.

| The jobs of making parts in the plan of the line | Number | Hours by hand |
|---|---:|---:|
| The cell can break all edges | 624 | 21 |
| It can break some of them, people do the rest | 1,313 | 37 |
| It can do nothing | 2,179 | 82 |

On the parts that it can hold, the cell reaches 90 % of the length of all edges. **It takes 880 of these jobs**, those that save a person at least one minute. Half of them are between 70 and 270 mm long. With all others that fit it would work much longer and save little more.

| Why not | Number | Hours by hand |
|---|---:|---:|
| Smaller than 16 x 8 x 3 mm | 494 | 15 |
| No shape in the drawings, so nothing to plan with | 400 | 14 |
| Sloped or round outside | 276 | 6 |
| Plastics, rubber, glass and brass | 270 | 7 |
| Welded parts and their ribs | 227 | 22 |
| Longer than 492 mm, or heavier than 4 kg | 201 | 9 |
| No flat place for jaws, pads or ball | 165 | 4 |
| Too wide or too thick | 126 | 5 |

Other limits would help little. Tools for plastics would let in at most 270 pieces of the whole line, with 7 hours of hand work. Jaws for parts down to 5 mm would let in about 50 pieces, with one hour. Sheets thinner than 3 mm cannot be held in this way at all.

## What the simulation shows

| Question | Answer |
|---|---|
| How long does it take for one line? | 129 hours, or 6.7 days, day and night. A whole line takes 28.8 days in 19 of 20 plans |
| How much hand work falls away? | 33 of about 350 hours for edges and measuring |
| How much of the measuring does it take over? | 235 of 1,063 lines of the inspection plan, 22 % of the minutes. The goal was 30 %, so it is missed |
| Does anything collide? | No. 1,735 lists for real parts with 716,635 moves were checked. A second program played ten of the hardest again |
| Does the camera find a part? | In 29 of 36 drawn trays, at most 0.04 mm and 0.1 degrees off. It gave the other 7 to a person and took no part for another one |
| How wide is a chamfer? | 0.14 to 0.49 mm in 998 of 1,000 places. 0.1 to 0.5 are allowed |
| How exact is a bore of 22 mm? | 1.9 µm, 19 of 20 times |
| How many bad sizes does it pass? | At worst 87 in a million. The parts that come in are assumed to have 2,700 |
| How many good ones does it hand back? | 3 of 100 |
| What if it measures twice as badly? | Then it can judge 84 of the 235 sizes. The edges stay as they are |
| Do the neighbours disturb it? | Hardly. It waits when the shelf shakes three times as hard as usual |
| Does it make sparks or dust that can burn? | In the model there is 13 times less dust in the hose than allowed. That does not cover the filter, see below |

## What it costs and saves

| | US$ |
|---|---:|
| The cell, with freight and 20 % reserve | 4,830 |
| Pay that one line saves | 3,330, give or take 320 |
| Cutters, brushes and filters for one line | 550 |

**So it does not pay for itself with the first line. It needs about two lines.** The line is ready at nearly the same time, after 28.8 days in 19 of 20 plans. Earlier plans of the line gave a saving of US$880 to 3,120. So this number moves more with each change of the plan than the scatter of its own runs shows, and nobody should count on it. An earlier count gave 1,370 jobs, 182 hours and US$6,030 for each line. It did not know which edges the cone can reach.

What it is still good for:

- **880 pieces that nobody has to file alone.** Without the cell a person needs about 45 hours for them and for 235 measurements. With it, 12 hours of loading and finishing stay.
- **Measuring to a few micrometres**, without a person who has learned it.
- **The same chamfer every time**, also at night.

It replaces no bought part. Its price comes on top of the parts of a line ([every step](../../planning/price_plan.csv)). In the plan of the first line it does the job of H-Finishing, which waits. If the cell goes, H-Finishing has to come back.

## What people still do

- **Parts that do not fit**: long bars, large plates, sheets under 3 mm, very small parts, plastics.
- **Edges in corners, in narrow slots and beside steps.** The cone needs about 7 mm of room. On the parts that the cell takes, 58 of 995 m stay for people. They were counted for each part, and the saving above leaves them out.
- **Welded parts** and the gaps in assemblies.
- **Bores under 3.5 mm**, threads, roughness, and the length of parts over 320 mm.
- **Everything that is bought.** About 40 hours of looking at deliveries stay.
- **Judging.** A person decides about every part that the cell hands back.

The surface plate, the micrometers and the tumbler are still bought.

## What still comes from outside

Rails, ball screws, bearings, a glass scale, a camera, a [master plate](masterplate/README.md) with a certificate, cutters, brushes, drives and the control. Motors come from the [motor cell](../Motors/README.md): eleven, in seven kinds.

## Before anybody builds it

- **It can hurt people.** The arm pushes harder than 100 N and the cone turns with 6,500 rpm. One lock with a bar holds all four hatches, and springs at each hatch tell whether it is shut. The [circuit](electrical/README.md) stops the cell with every single fault that we played. The boards and springs are our own and have no approval, so a safety person has to accept them. If not, bought switches take their place, about US$87 each ([F148](../../planning/findings.csv)).
- **It can burn.** Fine aluminium with steel dust burns very hot. Cassettes and brushes are separate, and a pin tells which cassette is in. Nobody who may judge it has looked at that (F149).
- **It may measure worse than calculated.** The probe is our own. It is drawn down to its board and its program, but nobody has built one (F187). Its error, the friction of the pads and the tilt of the arm are assumptions (F150).
- **The lists of moves are only as good as the drawings.** In them each part is exactly as drawn, and nothing bends or slips. The planner and its proof have the same author. The first piece of each kind needs a person beside the stop button.
- **The camera has only seen drawn pictures.** Real metal shines and is dirty. Two parts that differ only in a hidden hole look the same to it.
- Drawings and lists for a workshop are in [build](build/README.md), the wiring is in [electrical](electrical/README.md). They are calculated, not signed. Start with [open_points.csv](build/open_points.csv): each point names the order, the part or the step that waits for its answer. Many prices are guesses.
- Three hatches are reached from the floor of the aisle, the fourth from the bay of the lift N01.
- **The stop of the cutter has to be set by hand.** It decides how high the ring stands when no part is there: 87.1 to 87.5 mm above the tool plate. Push the slide down by about 16 mm until the stop screw grips, set it with a hex key of 2.5 mm and lock its nut. Then 215 g on the ring must press it down, and 120 g must not. If 215 g do not, take a shim out from under the spring.
- Trial P24 measures one ring 25 times, P25 moves plates by hand along the same cone. Until both pass, the plan keeps the people.

## Files

| Path | What |
|---|---|
| [inputs/process.csv](inputs/process.csv) | Every assumption about gripping, cutting and measuring, with its reason. Change these |
| [inputs/](inputs) | Prices, and which parts may touch |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | The moves with sample parts and with the master rings |
| `src/shapes.py` | The true shape of the parts that the line makes |
| `src/plan.py`, `src/posed.py` | Plan the moves for one part from its shape and its list of sizes |
| `src/steady.py` | Rounds sines and distances and brings outlines into one form, so that another computer plans the same list. `src/test_steady.py` imitates such a computer |
| `src/proof.py` | Plays a list again and looks for collisions, wrong edges, a loose grip and wrong touches |
| `src/pace.py` | How long a list takes, with the rules of the control program |
| `src/jobs.py` | Plans and proves all parts, and writes the lists |
| `src/added.py` | Says whether old proofs still count after bodies were added to the cell. It refuses all that a part could meet |
| `src/findpart.py` | Finds a part in a picture of the tray. `src/test_findpart.py` tests it with drawn pictures |
| `src/work.py` | What the cell does for one line, how long it takes, and 240 plans of the line with and without it |
| `src/draw.py` | The pictures |
| [data/jobs.csv](data/jobs.csv) | Every kind of part: does it fit, why not, how it lies, what is left for people, and the name of its list |
| [data/parts_in_reach.csv](data/parts_in_reach.csv) | From each job of the plan to its part and its list |
| [data/proved.csv](data/proved.csv) | Result and check sum of each proof. The control refuses a list that is not in it |
| [data/](data) | Generated, do not change |
| [masterplate/](masterplate/README.md) | Sheet, sizes to measure and care of the plate that every bore and depth is compared with |

```sh
python design/Gauge/src/cell.py                # parts, screws, axes
python design/Gauge/src/program.py             # sample moves
python design/Gauge/src/shapes.py              # shapes. After a change of a solid: --solids FOLDER
python design/Gauge/src/jobs.py --procs 6      # plans and proves what is new
python design/Gauge/src/jobs.py --lists        # writes the lists of moves to design/Gauge/lists
python design/Gauge/src/jobs.py --play --procs 4  # the ten hardest lists in the second program
python design/Gauge/src/work.py                # about ten minutes
cd verify
cargo run --release -- gauge                   # collisions, grip, chamfer, stiffness, errors, dust, time, price
cargo run --release -- gauge stiff             # how far the arm gives, and how it swings
```

The lists are not in the repository. All of them take 64 MB. Planning and writing them from nothing took 14 minutes with six processes. After that it takes half a minute. The control takes only a list that is the same as the proved one, to the last sign. `--lists FOLDER PART` writes only one.

## Sources

- Sizes, tools and minutes of each measurement: [inspection plan](../Parts/inspection.csv). Hours for edges: `design/src/schedule.py`
- Limit for dust in the hose: a quarter of the lowest amount that can explode (NFPA 91, 4.2.3), as for the [extractor](../Extractor/README.md). The lowest value found for aluminium is [30 g/m³](https://www.aidic.it/cet/13/31/149.pdf)
- For a person another limit counts: 10 mg/m³ of aluminium dust over eight hours ([Safe Work Australia](https://www.safeworkaustralia.gov.au/safety-topic/managing-health-and-safety/workplace-exposure-standards)). If the filter let one hundredth of the dust through, its air would carry 3.5 mg/m³ while the cone cuts aluminium and 5.7 mg/m³ with steel. Nobody has measured it. The cell cuts no G10
- Every other value has its reason in [process.csv](inputs/process.csv). Where it says guess or assumption, nobody has measured it
