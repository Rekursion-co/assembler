# The mill cell

A small milling machine inside the Assembler that makes most of the Assembler's own milled parts. **It has only been simulated. Nothing has been built, and it has not cut anything yet.** Do not order parts from these files.

**Its plan of work was made anew ([F214 to F216](../../planning/findings.csv)).** The control program was tried with the real milling programs for the first time, and it would have refused 266 of the 306 pallets of the old plan. The final plan has 444 pallets, made anew after the print head and the filament way of H-Polymer were drawn ([F242](../../planning/findings.csv)). The control program runs all of them in the simulation, and a second look, which takes nothing from the planner, finds no hit. The honest price of that: the cell needs 11.4 days for one line and saves about US$11,400, where the old plan promised US$17,600.

![Computer drawing of the mill cell without its housing and cabinet](../../docs/media/mill-cell.jpg)

It fills the free floor bay under the shelf in the north-east, 1.2 m wide and 0.8 m deep. It weighs about 480 kg. Its air comes from the pump of the [motor cell](../Motors/README.md), so it has none of its own.

## Why a mill comes next

We looked at everything the Assembler still buys and asked what a cell of its own would save and make independent.

| Bought today | Price for one line | Could the Assembler make it? |
|---|---|---|
| **Milling:** three used mills, about 500 hours of a machinist | US$37,000 for the mills, and the people at them | **Yes.** The parts are small, and all programs exist |
| Drives, bus terminals, power supplies | US$15,000 | Only in part. Most of the price is chips, which still come from outside |
| Sensors | US$11,000 | No |
| Rails, ball screws, linear units | US$12,000 | Not yet. They need hardened steel and a grinder for a few thousandths of a millimetre |
| Gearboxes and belts | US$4,700 | Not yet, for the same reason |
| Cameras | US$3,600 | No |

Milling is also the step that every other step needs: brackets, housings, motor caps and the parts of the next Assembler all begin at a mill.

## How it works

1. **Load.** A person clamps blanks on a pallet beside the machine, about 15 at a time ([how](#pallets-bars-and-clamps)), and pushes the pallet in through the hatch. Three pallets wait in the store.
2. **Pull in.** An arm pulls a pallet onto the table. Two shafts with cams press it up against hard steel lips.
3. **Mill.** A spindle with up to 1.4 kW at the cutter takes its cutters from a disc with 16 places. A switch measures the length of each cutter. A touch probe finds each blank before anything cuts.
4. **Turn over.** A person turns the blanks for the next side.

Each pallet holds only one metal, because chips of steel and aluminium must not mix. So there are two bins for the chips. A small steel tab sits at another place on each of them and stands in front of one of two [metal switches of our own](../../electronics/I1/README.md). The spindle does not start with the wrong bin, without a bin, or when both switches say yes. The tab stands 0.8 mm in front of its switch, and the switch sees it from 0.4 to 1.4 mm.

The machine is small and light, so it is soft: 2.5 to 8 N/µm at the cutter, where a used mill of five tonnes has perhaps ten times as much. A heavy cut would make it chatter. That is why it takes many thin layers and works through the night. `verify` calculates the safe depth for every cutter, and the programs use 70 % of it.

## What the simulation shows

| Question | Answer |
|---|---|
| How many parts can it make? | 1,641 of 2,630 milled or drilled pieces, 62 %. 593 are too big for it, and 396 leave it for another reason ([list](data/elsewhere.csv) with a machine for each) |
| How long does it take for one line? | 11.4 days, day and night. 183 hours of that are cutting |
| Does anything collide? | No, in 2,968 moves with every cutter and the largest blanks, and on none of the 444 pallets with their real blanks and milling programs: the spindle passes neighbours, bars and jaws (`Control/pallets.py`). A second program played all 444 as well, with each blank in its place and 0.9 mm beside it (`src/cellpallets.py`). It knows the ways of the cutters from a table, as rectangles |
| Do its programs cut the right shape? | Yes, in all outline programs of the plan and in all 3,654 drilling programs with 31,344 holes. Second readers play them and compare them with the programs of the line. None cuts into the part. 1,543 holes stay for a person, and each program names them |
| Does it chatter? | Not in the model, also with 15 % less stiffness and less damping |
| How exact is it? | Inside the general tolerance (ISO 2768-m) with little reserve on the smallest sizes. Bearing seats and pin holes are measured by a person |
| Do the clamps hold? | Twice as strong as the hardest cut. Each of the 5,109 clamps has its place |
| What does it cost? | About US$12,900 with freight and 20 % reserve, and US$1,000 for its wires |
| What does it save? | About US$11,900 for the first line: one used mill (US$10,400), and US$1,500 of pay by calculation. That is less than the scatter of the runs |
| Is the line ready sooner? | Hardly. In 19 of 20 calculated runs it is done after 27.7 days at the latest, with three used mills after 28.4. 60 runs cannot tell that difference for certain |

**It does not replace the people.** They still clamp and turn 3,900 sides of 1,644 blanks, about 160 hours for one line, and change cutters, about 17 hours more. Two used mills stay too, for the parts that are too big. The [long mill](../LongMill/README.md) is drawn to take their place.

**What it brings is independence, and only a little money.** The cell costs about US$14,000 with its wires. The used mill that it saves in the first line is worth about US$10,400, and it saves hardly any pay ([F220](../../planning/findings.csv)). The limit of US$150,000 leaves out workshop and pay, and those are the two places where it saves. It also does the job of H-Mill-drill, H-Datum-fixture, N05 and N20, which would cost about US$6,400, and with the gauge cell that of N06. Those five wait for the second line: [first_line.csv](../../planning/first_line.csv), [every step of the price](../../planning/price_plan.csv).

## Pallets, bars and clamps

![Computer drawing of a pallet with nine blanks between a front stop and three bars](../../docs/media/mill-pallet.jpg)

Blanks stand in rows. Each row leans on a steel bar in front of it. The bar behind it holds 23 flat screws, and each screw pushes a small steel jaw against a blank. So one bar is the stop for one row and the clamps for the other.

![Section through one clamp: screw, jaw, bar, and ribs of the bar in grooves of the pallet](../../docs/media/mill-clamp.jpg)

- **The grooves carry the force.** Ribs under the bar sit in grooves of the pallet, so no clamp depends on friction to stay in place. Five or six screws only keep the bar down.
- **A bar moves in steps of 4 mm.** A jaw moves 5.5 mm. That bridges the step and up to 1.2 mm between the depths of blanks in one row.
- **Load from the front to the back, unload from the back.** The next row covers the screws of the row before it.
- **Nothing loose stands on the pallet**, and nothing is higher than 12 mm. No milling program of the plan comes lower than 12.9 mm there.

Pallet, front stop, bar, jaw, board and clamp screw have [sheets, a cut list and an order of assembly](pallet/build). One pallet has 59 grooves and 303 threads, each with 14.5 mm of thread: with 13 mm the screws would have jammed at the bottom before they held.

Why not wedges in T-slots, the usual way? In a finite element model, slots every 20 mm leave only about 30 % of the stiffness of the pallet, and the mill would chatter. Grooves and threads leave 84 %, and the steel bars give back more than the rest.

| Question | Answer, all simulated |
|---|---|
| Does every blank find a place? | Yes, 3,900 sides of 1,644 pieces on 444 pallets, with 1,363 rows. A side comes only after a person has turned the piece, at least two loads after the side before it. The pallets are sorted into ten fillings of the disc, and people come 80 times to change cutters |
| Does a tool leave its clip straight? | Yes. The disc turns with the spindle for the first 24 mm, and clip and holder stand 0.7 mm in each other at most: so far each lip gives way. If the disc or the axis hangs, the unit stops with the holder 0.65 mm beside its clip, and a person looks at the clip. We make the clips ourselves, and trial P34 bends one 2,000 times |
| What if a blank lies askew? | The probe touches it from three sides and from above, and the program moves with it. Up to 0.9 mm beside its place is allowed. More, or a silent probe, stops the mill and a person looks. Trial P35 measures how exact that is |
| Does the spindle pass every neighbour? | Yes. Its nose is 80 mm wide and hangs low over a thin blank, so a higher one beside it needs room. One table says how low nose, nut and nozzle come in each program, and the plan, the control program and a check read it |
| What did not fit? | 396 pieces, beside the 593 that are too big. For 118 no clamp finds a place, 61 would need more metal along two axes, 59 are round and a flat jaw would push them out, 47 are too thin to be turned over, in 24 metal stays behind, 22 are too high for their cutter, no cutter reaches 19, and 46 have a rarer reason. They go to another machine by name |
| Is it strong enough? | Each clamp pushes with 4,000 N. The weakest part is the side of a 2 mm thin blank, 1.27 times stronger than needed, then the grooves and the jaw, 1.3 times |
| Can one full row tip its bar? | No. The screws hold 1.5 times more, also while the next row is empty |
| What does a full pallet weigh? | 8 kg empty, 14 kg for half of them, 20 kg at most. The plan stops there |
| Who lifts that? | Nobody. The hatch is only 0.3 m above the floor, where 7 to 10 kg at arm's length is the guide. A small lifting table stands at the hatch and the pallet slides onto it. The heaviest blank weighs 8.8 kg |
| What do six pallets cost? | About US$880 before freight and reserve: pallets US$276, 32 bars with all clamps US$256, boards and keys US$75, lifting table US$280. The old guess was US$647 without a table |

The plan still counts 2 minutes for a person to clamp a blank. With these bars 75 seconds may be enough. That would save about 50 hours for a line, but we do not count it before trial P31 has measured it.

Pallets, bars and jaws fit into the mill cell, so later sets need no other machine. That is not simulated yet. 39 pallets with high blanks need an empty place above them in the store.

## What still comes from outside

- **Bought parts:** tool holders, cutters, rails, ball screws, bearings, the ground shaft of the spindle, drives.
- **Material:** aluminium, steel, sand and epoxy resin for the bed.
- **The first cell.** Its own 45 milled parts are made on the first used mill. After that it can make most of the parts for the next cell.
- **Motors** come from the [motor cell](../Motors/README.md), or from the shop until that one works.

## An own spindle

![Section through the spindle with its motor, bearings, disc springs and pistons](../../docs/media/spindle.jpg)

The motor cell makes its motor, the M60S. The spindle has the outside of a bought one of 2.2 kW, 80 mm round and 300 mm long, and fits into the same clamps.

| Question | Answer, all simulated |
|---|---|
| Strong enough? | Yes. The hardest cut needs 65 A of the 70 A that its drive can give |
| Fast enough? | It ends at 21,000 rpm, because the maker of the drive recommends 700 Hz at most. Four small cutters want more. That costs 0.2 % of the cutting time |
| Too hot? | 97 °C in the winding if the hardest cut never ended |
| Stiff enough? | At least 94 % of the stiffness that the plan counts on, with three bearings at the nose |
| Do magnets and shaft survive? | At 1.2 times 24,000 rpm the glue holds 3.4 times and the band 9.6 times the pull. The shaft first swings at 40,000 rpm |
| Does it hold the tool? | 2,160 N from disc springs. Two air pistons push 1.7 times harder and let it go |
| Cheaper? | No. About US$1,650 with drive and supply, against US$1,600 for a bought one with its converter |

Suction and water cooler have own motors too: an M60F with a wheel of 118 mm, an M36F and an M36A, our own pump.

## Before anybody builds it

- **It can hurt people.** Hatch lock and stop circuit are [designed](electrical/README.md) and played with every single fault. Nobody who may judge them has signed ([F113](../../planning/findings.csv)). The strength of the housing against a broken cutter is only calculated. It hangs on the frame of the line with 38 screws M5, on angles behind its walls.
- **It can burn.** Fine aluminium dust with sparks or rust from steel burns very hot (F112).
- Drawings and lists for a workshop are in [build](build/README.md), the wiring is in [electrical](electrical/README.md). They are calculated, not signed. Start with [open_points.csv](build/open_points.csv): each point names the order, the part or the step that waits for its answer. Some prices are guesses (F116).
- **The bed is cast first**, upside down on the granite plate of the workshop. Rail seats, foot nuts and the anchors of the tie rods lie in its mould: [bed/](bed/README.md). Cure and strength are usual values, nothing has been cast.
- **One pump for two cells.** If the pump of the motor cell fails, both stand still (F180). Trial P33 measures how much air the oil mist really takes.
- A person reaches the pallet hatch from the bay of the lift N01. The lift is down and pushed to the front, the main switch is locked, and a door of the guard is open meanwhile ([openings.csv](../FirstLine/Frame/openings.csv)).
- Trials P16 to P18 and P31 in [trials.csv](../../planning/trials.csv) test the clamps, the stiffness and the size of real parts. The first line buys two used mills. If P17, P18 or P31 fails, it needs the third one, about US$10,400.
- P19 tests the own fan (F119). Until then the bought one stays. P20 tests the own spindle in a closed steel box **before** it goes into the cell (F121). If it fails, a bought one for about US$1,600 fits into the same clamps. Its converter takes about 14 A, more than the breaker of the building has left, so it needs a feed of its own.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Change these: cutters, metals, process values, prices |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | Every move of pallets and cutters, and the largest milling moves |
| `src/work.py` | Turns the outline programs of the line into programs for this cell, and times all of them |
| `src/bed.py` | Casting sheet, inserts, order and tie rods of the bed, in [bed/](bed/README.md). `--test` plants 18 faults |
| `src/pallet.py`, `src/draw_pallet.py` | Pallet, bars and clamps from the sizes in `inputs/pallet.csv`, and their two pictures. Tables in [pallet/](pallet) |
| `src/drillproof.py` | A second reader for the drilling programs: compares every hole with the program of the line, writes `data/drilled.csv`. `--test` plants 15 faults |
| `src/outlineproof.py` | A second reader for the milling programs: what stays of the blank, against the programs of the line. `--test` plants 15 faults |
| `src/sides.py` | In which order the sides of a part are cut, and how much thicker its blank is |
| `src/space.py` | How low each program brings cutter, holder and spindle, and where |
| `src/faces.py` | Where the probe touches each blank |
| `src/flanks.py` | How low each program comes beside its blank, so that no cutter meets a bar |
| `src/plan.py` | Packs the blanks on pallets, but only those whose programs passed the second reader, and gives each clamp its place |
| `src/shop.py` | Who makes the parts that the cell leaves, by name |
| `../src/cellpallets.py` | Plays spindle, holder, cutters and probe over every finished pallet, and asks whether each blank leans on a bar. `--test` plants 12 faults |
| `../src/cellsight.py` | Does the receiver see the probe at every touch? `--test` plants 3 faults |
| `src/widest.py` | Does the spindle pass the probe in every other place of the disc? `--test` plants 3 faults |
| `src/saving.py` | Plans the line 240 times with and without the cell |
| `src/draw.py` | The picture above |
| [data/](data) | Generated, do not change |

The programs for milling and drilling are held back until a machinist has reviewed them (F04). [proof.csv](data/proof.csv) and [loads.csv](data/loads.csv) hold what the check measured in them.

```sh
python design/Mill/src/program.py --check              # writes parts and moves again
cd verify
cargo run --release -- mill                            # collisions, screws, reach
cargo run --release -- models millcell chatter milling
cargo run --release -- mill stiff                      # after a change of the machine: writes the safe depths
```

After `mill stiff`, or when the programs of the line change, run in `design/`: `Mill/src/work.py`, `sides.py`, `work.py --sides`, `verify mill proof`, `drillproof.py`, `outlineproof.py --new`, `flanks.py`, `space.py`, `faces.py`, `plan.py`, `Control/disc.py`, `Control/build_cells.py`, `Control/pallets.py design`, `saving.py`, `shop.py`, `src/all_cells.py`, `src/cutlist.py`, because `sides.py` says how thick each blank is, `src/stagemetal.py`, `src/cost.py`, `src/buying.py`, `verify price`, `src/firstline.py` and `evals/cellsafety.py --write`. `plan.py` plans all pallets anew, `plan.py --keep` only those that have changed. It takes about half an hour and needs the programs of the line (`design/rebuild.sh`).

## Sources

- Damping by the flank of the cutter and cutting pressure: Tyler, Troutman, Schmitz, [Precision Engineering 46 (2016) 73–80](https://doi.org/10.1016/j.precisioneng.2016.03.018)
- Stiffness of the rails: [HIWIN, EG series](https://www.hiwin.com). Damping of the filled beam: [a study of epoxy granite](https://zenodo.org/records/5573655)
- Lifting by hand: [HSE leaflet INDG143](https://www.hse.gov.uk/pubns/indg143.pdf), figure 1
- Tool holder: [Tormach, ISO 20 with ER16, 30 mm](https://tormach.com/iso20-tool-holder-er16a-30mm-32678.html). Its cone: [drawing of a holder of Damen CNC](https://damencnc.com/en/iso20-er16-toolholder-pullstud/a3865)
