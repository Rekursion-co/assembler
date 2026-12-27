# First line

Made by `python design/src/firstline.py`. Do not edit these files.

All lists for the 33 places that work and the four cells, and for nothing else. **Everything is calculated. Nothing has been built, bought or measured.** What waits stands in [first_line.csv](../../planning/first_line.csv).

| | |
|---|---|
| To order | 1,118 lines, **US$133,069** with freight, spares and reserve. [price.csv](price.csv) explains every difference from the price plan |
| Motors on drives | 132, on 6 supplies of 48 V. The numbers of the whole line stay, so 103 places in the cabinets are empty |
| Before the clock | 2027-02-22 to 2027-06-03: workshop, cells, motors, cabinets. The goods alone would allow 2027-04-12 |
| Days on the clock | 23.9 in 19 of 20 simulated runs with 5 people, 19.7 without any fault |
| Cables and cabinets | 108 and 75 hours of work, assumed minutes in design/inputs/first_hours.csv |

## From an empty hall to a running line

| Step | What | Files | Who | Proven before the next step |
|---|---|---|---|---|
| 1 | Prepare the hall: floor, mains supply, way out for the fumes | [Floor plan](../Papers/Floor_plan.md), [Papers/Electrician](../Papers/Electrician/README.md), [Fumes](../Papers/Fumes.md) | manager, licensed electrician | The electrician has signed that the supply of the building is enough for the line and the four cells. The consultant has read the hazards |
| 2 | Send the quotes, order the trial pieces and the long lines on 2027-01-04 | [order.csv](order.csv), [order_plan.csv](order_plan.csv) | manager | Every shop has answered. 44 lines still say "ask": each needs a part number |
| 3 | Make the trials, then order the rest by 2027-02-23 | [trials.csv](../Papers/trials.csv), [order_dates.csv](order_dates.csv) | technician | Each trial has passed. If a trial fails, buy the part of the study instead: `changes.csv` names it |
| 4 | Set up the used mills, saw and welder (2027-02-22) | [order.csv](order.csv), group workshop-buy | machinist | One test part from each machine measures as drawn. A machinist has reviewed the milling programs (F04), which are held back until then |
| 5 | Build the motor cell first. It cannot make its own motors, so its first ones are bought | [Plan/before.csv](Plan/before.csv), [Motors](../Motors/README.md) | machinist, assembler, electrician | Trials P12 to P15 of planning/trials.csv, laser safety signed (F107) |
| 6 | Build mill cell, lathe cell and gauge cell in this order, with motors from the motor cell | [Mill](../Mill/README.md), [Lathe](../Lathe/README.md), [Gauge](../Gauge/README.md) | the same | Trials P16 to P18, hatch lock and stop circuit signed (F113); trials P21 and P22, hatch in the safety circuit (F144); trials P24 and P25, hatches in the safety circuit (F148) |
| 7 | Make motors, screws and linear units. Test the boards | [own_motors.csv](Making/own_motors.csv), [own_units.csv](Making/own_units.csv), [electronics](../../electronics/README.md) | assembler, technician | P15 for each kind of motor, P21 for the first unit, P23 and P32 for the nuts, the bench tests of each board |
| 8 | Make 50 motor cables of 10 m, build and wire the three cabinets (75 hours) | [cable_hours.csv](Plan/cable_hours.csv), [cabinets.csv](Plan/cabinets.csv), [layout.csv](Electrical/layout.csv), [connections.csv](Electrical/connections.csv) | assembler, electrician | Every wire is checked against the list, earth and insulation are measured and signed |
| 9 | Start the clock on 2027-06-07. Saw, mill and measure the parts, put up frame, floor and crane | [cut_list.csv](Making/cut_list.csv), [parts.csv](Making/parts.csv), [line.csv](Plan/line.csv) | crew of 5, machinist, helper | Frame level and anchored, P10 on the loaded frame |
| 10 | Build 33 kinds of machines and put them in their places. The other places stay empty | [machines.csv](Making/machines.csv), [places.csv](Frame/places.csv) | assembler | Each machine has passed its test on the bench |
| 11 | Build and close the guard: panels, doors, hoods, the mouth behind the mill cell, the steps to the aisle | [guard.csv](../Frame/guard.csv), [guard_extra.csv](../Frame/guard_extra.csv), [openings.csv](Frame/openings.csv) | assembler | Line V6 of the validation plan |
| 12 | Pull the cables, connect the machines and the mains | [cables.csv](Electrical/cables.csv), [feeds.csv](Electrical/feeds.csv), [earth.csv](Electrical/earth.csv) | assembler, licensed electrician | The electrician has signed the tests in Papers/Electrician |
| 13 | Prove the safety functions, then move each machine slowly and alone | [Validation plan](../Papers/Validation_plan.md), [Hazards to sign](../Papers/Hazards_to_sign.md) | safety consultant, technician | Every line of validation.csv is signed. Nobody runs the line before that |
| 14 | Dry run without parts, then the first product SB8 | [Hand steps](../Papers/Hand_steps_SB8.md) | technician | The board SB8 passes its test |

## Good to know

- **Empty places.** 25 places in the frame stay empty. The guard is closed all round, so nothing else has to be closed there.
- **Too late from the maker.** 1 x FX293X-040B-0010-L, 9 x FX293X-100A-0050-L, 1 x FX293X-100A-0200-L: the delivery times put them after the start of the clock, and the days above do not wait for them. Take them from the stock of a dealer, or make our own (F127).
- **Order the cells before or after their trials?** The dates count on ordering them on 2027-01-11, before trials P12 to P16, P21, P22, P24 and P25 have passed. Whoever waits for the trials starts the clock later by the same time. Nobody has decided this yet, and no list has the parts for these trials.
- **Parts that leave the workshop.** No cutter of ours finishes 35 parts: [wire_shop.csv](Making/wire_shop.csv) says which go to a shop with a wire and which on the first used mill. 1 of them is plastic, which no wire cuts: that is open. Nobody has quoted yet.
- **No used lathe.** The lathe cell takes its place. If trial P21 or P22 fails, [the list of the whole line](../Parts/to_order.csv) has a used one.
- **Paths in the lists.** A path with `./` starts in this folder, every other one in `design/`.
- **Circuits of the cells.** Not there yet for every cell: [cells.csv](Electrical/cells.csv) says which are open.
- **An option more?** `python design/src/firstline.py --with E-Storage --out ../with-storage` writes the same lists with it.
- **Is this up to date?** `python design/src/firstline.py --check`
