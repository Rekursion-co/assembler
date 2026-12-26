# The mill cell

A small milling machine inside the Assembler that makes most of the Assembler's own milled parts. **It has only been simulated. Nothing has been built, and it has not cut anything yet.** Do not order parts from these files.

![Computer drawing of the mill cell without its housing and cabinet](../../docs/media/mill-cell.jpg)

It fills the free floor bay under the shelf in the north-east, 1.2 m wide and 0.8 m deep. It weighs about 490 kg.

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

1. **Load.** A person clamps blanks on a pallet beside the machine, about 13 at a time, and pushes the pallet in through the hatch. Three pallets wait in the store.
2. **Pull in.** An arm pulls a pallet onto the table. Two shafts with cams press it up against hard steel lips.
3. **Mill.** A spindle with up to 1.4 kW at the cutter takes its cutters from a disc with 16 places. A switch measures the length of each cutter.
4. **Turn over.** A person turns the blanks for the next side.

Each pallet holds only one metal, because chips of steel and aluminium must not mix.

The machine is small and light, so it is soft: 2.5 to 8 N/µm at the cutter, where a used mill of five tonnes has perhaps ten times as much. A heavy cut would make it chatter. That is why it takes many thin layers and works through the night. `verify` calculates the safe depth for every cutter, and the programs use 70 % of it.

## What the simulation shows

| Question | Answer |
|---|---|
| How many parts can it make? | 1,963 of 2,711 milled or drilled pieces, 72 %. 614 are too big for it, 134 fail for another reason |
| How long does it take for one line? | 12.6 days, day and night. 223 hours of that are cutting |
| Does anything collide? | No, in 2,648 moves with every cutter and the largest blanks |
| Do its programs cut the right shape? | Yes, in all 957 outline programs of the plan, checked by a second reader. None cuts into the part. The 3,269 drilling programs are only timed, not converted |
| Does it chatter? | Not in the model, also with 15 % less stiffness and less damping |
| How exact is it? | Inside the general tolerance (ISO 2768-m) with little reserve on the smallest sizes. Bearing seats and pin holes are measured by a person |
| Do the clamps hold? | Twice as strong as the hardest cut. 37 slim pieces do not pass and stay with a vice |
| What does it cost? | About US$11,300 with freight and 20 % reserve |
| What does it save? | About US$16,300 for the first line: one used mill (US$10,400) and pay (US$6,000) |
| Is the line ready sooner? | Slightly. In 19 of 20 calculated runs it is done after 26.8 days at the latest, with three used mills after 28.3 |

**It does not replace the people.** They still clamp and turn 4,245 blanks, 163 hours for one line. Two used mills stay too, for the parts that are too big. The [long mill](../LongMill/README.md) is drawn to take their place.

**The line is now US$7,000 above its price limit.** The limit of US$162,075 counts parts and leaves out workshop and pay, and those are the two places where the cell saves. The owner has to decide ([F111](../../planning/findings.csv)).

## What still comes from outside

- **Bought parts:** tool holders, cutters, rails, ball screws, bearings, the ground shaft of the spindle, drives.
- **The first spindle.** The cell starts with a bought one, see below.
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

Suction and water cooler have own motors too: an M60F with a wheel of 118 mm, an M36F and an M36P.

## Before anybody builds it

- **It can hurt people.** Hatch lock, stop circuit and the strength of the housing against a broken cutter are not designed ([F113](../../planning/findings.csv)).
- **It can burn.** Fine aluminium dust with sparks or rust from steel burns very hot (F112).
- Drawings, wiring, a control program and the drilling programs are missing (F115). Some prices are guesses (F116).
- Trials P16 to P18 in [trials.csv](../../planning/trials.csv) test the clamps, the stiffness and the size of real parts. Until they pass, the three used mills stay in the plan.
- P19 and P20 test the own fan and the own spindle (F119, F121). Until then the bought ones stay.

## Files

| Path | What |
|---|---|
| [inputs/](inputs) | Change these: cutters, metals, process values, prices |
| `src/cell.py` | Parts, screws and axes of the cell |
| `src/program.py` | Every move of pallets and cutters, and the largest milling moves |
| `src/work.py` | Turns the outline programs of the line into programs for this cell, and times all of them |
| `src/plan.py` | Packs the blanks on pallets, but only those whose programs passed the second reader |
| `src/saving.py` | Plans the line 240 times with and without the cell |
| `src/draw.py` | The picture above |
| [data/](data) | Generated, do not change |

The milling programs themselves are held back until a machinist has reviewed them (F04). [proof.csv](data/proof.csv) and [loads.csv](data/loads.csv) hold what the check measured in them.

```sh
python design/Mill/src/program.py --check              # writes parts and moves again
cd verify
cargo run --release -- mill                            # collisions, screws, reach
cargo run --release -- models millcell chatter milling
cargo run --release -- mill stiff                      # after a change of the machine: writes the safe depths
```

After `mill stiff`, or when the programs of the line change, run `work.py`, `verify mill proof`, `plan.py` and `saving.py` in this order. It takes about fifteen minutes and needs the programs of the line (`design/rebuild.sh`).

## Sources

- Damping by the flank of the cutter and cutting pressure: Tyler, Troutman, Schmitz, [Precision Engineering 46 (2016) 73–80](https://doi.org/10.1016/j.precisioneng.2016.03.018)
- Stiffness of the rails: [HIWIN, EG series](https://www.hiwin.com). Damping of the filled beam: [a study of epoxy granite](https://zenodo.org/records/5573655)
- Clamps: [Mitee-Bite Pitbull, M4](https://www.miteebite.com/products/pitbull-clamps/)
- Tool holder: [Tormach, ISO 20 with ER16](https://tormach.com/iso20-tool-holder-er16a-30mm-32678.html)
