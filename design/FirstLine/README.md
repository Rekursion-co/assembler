# First line

Made by `python design/src/firstline.py`. Do not edit these files.

All lists for the 33 places that work and the four cells, and for nothing else. **Everything is calculated. Nothing has been built, bought or measured.** What waits stands in [first_line.csv](../../planning/first_line.csv).

| | |
|---|---|
| To order | 1,687 lines, **US$147,040** with freight, spares and reserve. [price.csv](price.csv) explains every difference from the price plan |
| Not in this price | The workshop, US$64,189, the first fill of materials, US$1,215, both on the order list, and the work of people |
| Motors on drives | 132, on 7 supplies of 48 V. The numbers of the whole line stay, so 103 places in the cabinets are empty |
| Before the clock | 2027-02-01 to 2028-01-21: trials, workshop, cells, motors, cabinets. The goods alone would allow 2027-05-03 |
| Days on the clock | 23.9 in 19 of 20 simulated runs with 5 people, 19.5 without any fault |
| Cables and cabinets | 111 and 100 hours of work, assumed minutes in design/inputs/first_hours.csv |

## From an empty hall to a running line

| Step | What | Files | Who | Proven before the next step |
|---|---|---|---|---|
| 1 | Prepare the hall: floor, mains supply, way out for the fumes | [Floor plan](../Papers/Floor_plan.md), [Papers/Electrician](../Papers/Electrician/README.md), [Fumes](../Papers/Fumes.md) | manager, licensed electrician | The electrician has signed that the supply of the building is enough for the line and the four cells. The consultant has read the hazards |
| 2 | Send the quotes, order the trial pieces and the long lines on 2027-01-04 | [trial_order.csv](trial_order.csv), [order.csv](order.csv), [order_plan.csv](order_plan.csv) | manager | Every shop has answered. 132 lines say "ask": the question to send stands in the column open |
| 3 | Make the trials (P16, P21, P23, P24, P25, P31, P32, P33, P34 need the used mills of step 4), then order the rest by 2027-02-23 | [trials.csv](../Papers/trials.csv), [trials of the cells](Plan/trials.csv), [order_dates.csv](order_dates.csv) | technician | Each trial has passed. The parts of a cell are ordered when its own trials have passed. If a trial fails, buy the part of the study instead: `changes.csv` names it |
| 4 | Set up the used mills, saw and welder (2027-02-22) | [order.csv](order.csv), group workshop-buy | machinist | One test part from each machine measures as drawn. A machinist has reviewed the milling programs (F04), which are held back until then |
| 5 | Build the motor cell first. It cannot make its own motors, so its first ones are bought | [Plan/before.csv](Plan/before.csv), [Motors](../Motors/README.md), [sheets](../Motors/build/README.md), [wiring](../Motors/electrical/README.md) | machinist, assembler, electrician | A motor from the cell passes trial P15 again, laser safety signed (F107) |
| 6 | Build mill cell, lathe cell and gauge cell in this order, with motors from the motor cell | [Mill](../Mill/README.md), [sheets](../Mill/build/README.md), [wiring](../Mill/electrical/README.md), [Lathe](../Lathe/README.md), [sheets](../Lathe/build/README.md), [wiring](../Lathe/electrical/README.md), [Gauge](../Gauge/README.md), [sheets](../Gauge/build/README.md), [wiring](../Gauge/electrical/README.md), [cabinet of the cells](../Electrical/Cells/README.md) | the same | Trials P17 and P18, hatch lock and stop circuit signed (F113); a unit and a screw from the cell pass trials P21 and P22 again, hatch in the safety circuit (F144); a ring and a plate pass trials P24 and P25 again in the cell, hatches in the safety circuit (F148) |
| 7 | Make motors, screws and linear units. Test the boards | [own_motors.csv](Making/own_motors.csv), [own_units.csv](Making/own_units.csv), [electronics](../../electronics/README.md) | assembler, technician | P15 for each kind of motor, P21 for the first unit, P23 and P32 for the nuts, the bench tests of each board |
| 8 | Make 50 motor cables of 10 m, build and wire the three cabinets (100 hours) | [cable_hours.csv](Plan/cable_hours.csv), [cabinets.csv](Plan/cabinets.csv), drawings [power.pdf](Electrical/power.pdf), [D1.pdf](Electrical/D1.pdf), [D2.pdf](Electrical/D2.pdf), lists [wires.csv](Electrical/wires.csv), [layout.csv](Electrical/layout.csv), [drilling.csv](Electrical/drilling.csv), [cutouts.csv](Electrical/cutouts.csv), [labels.csv](Electrical/labels.csv), [leads.csv](Electrical/leads.csv) | assembler, electrician | Every wire is checked against the list, earth and insulation are measured and signed |
| 9 | Start the clock on 2028-01-24. Saw, mill and measure the parts, put up frame, floor and crane | [cut_list.csv](Making/cut_list.csv), [parts.csv](Making/parts.csv), [line.csv](Plan/line.csv) | crew of 5, machinist, helper | Frame level and anchored, P10 on the loaded frame |
| 10 | Build 33 kinds of machines and put them in their places. The other places stay empty | [machines.csv](Making/machines.csv), [places.csv](Frame/places.csv) | assembler | Each machine has passed its test on the bench |
| 11 | Build and close the guard: panels, doors, hoods, the mouth behind the mill cell, the steps to the aisle | [guard.csv](../Frame/guard.csv), [guard_extra.csv](../Frame/guard_extra.csv), [openings.csv](Frame/openings.csv) | assembler | Line V6 of the validation plan |
| 12 | Pull the cables, connect the machines and the mains | [cables.csv](Electrical/cables.csv), [bus.csv](Electrical/bus.csv), [feeds.csv](Electrical/feeds.csv), [earth.csv](Electrical/earth.csv) | assembler, licensed electrician | The electrician has signed the tests in Papers/Electrician |
| 13 | Prove the safety functions, then move each machine slowly and alone | [Validation plan](../Papers/Validation_plan.md), [Hazards to sign](../Papers/Hazards_to_sign.md) | safety consultant, technician | Every line of validation.csv is signed. Nobody runs the line before that |
| 14 | Dry run without parts, then the first product SB8 | [Hand steps](../Papers/Hand_steps_SB8.md) | technician | The board SB8 passes its test |

## Good to know

- **Empty places.** 25 places in the frame stay empty. The guard is closed all round, so nothing else has to be closed there.
- **Too late from the maker.** 1 x FX293X-100A-0200-L: the delivery times put them after the start of the clock, and the days above do not wait for them. Take them from the stock of a dealer, or make our own (F127).
- **The trials come before the cells.** 72 lines of [trial_order.csv](trial_order.csv) are the pieces of the trials P12 to P35, for about US$3,913. US$2,030 of that is only for the trials and stands outside the price plan. The rest of each cell is ordered when its trials have passed: Motors 2027-02-22, Mill 2027-03-05, Lathe 2027-03-11, Gauge 2027-03-25. Who sets `cells_before_trials` in design/inputs/first_hours.csv to yes orders the cells on 2027-01-11: the clock then starts on 2027-12-06 and not on 2028-01-24, but a trial that fails costs parts that nobody needs. The owner decides.
- **Parts that leave the workshop.** No cutter of ours finishes 21 parts: [wire_shop.csv](Making/wire_shop.csv) says which go to a shop with a wire. 1 of them is plastic, which no wire cuts: the mill cell cuts it and a person squares its corners. Nobody has quoted yet.
- **Parts for the used mills.** The mill cell leaves 644 parts that a person clamps on a used mill: 189 h at the machine by calculation, and they are in the days above. The reasons met most often: 437 x too big, 64 x no place for the clamps, 38 x too thin to be turned over, 33 x needs more metal along two axes. [used_mill.csv](Making/used_mill.csv) says why each part leaves the cell, which mill makes it and how it is held.
- **No used lathe.** The lathe cell takes its place, and a bench lathe turns what the cell cannot: 81 parts of the line, and the turned parts of the four cells. It is on the list of the workshop, with a hand folder for the housings. If trial P21 or P22 fails, [the list of the whole line](../Parts/to_order.csv) has a used one.
- **Our own boards have other plugs than the bought ones.** 17 drives are our D4: [connections.csv](Electrical/connections.csv) names plug and pins, and says so in the last column. The rails carry our R1 ([rails.csv](Electrical/rails.csv)), and [own_sensors.csv](Electrical/own_sensors.csv) says where each core of our gap sensors and light gates goes. `--check` compares every end with the board that is bought.
- **The drives are on a ring.** The network goes from the computer over all 44 drives and back to its second port, so one open cable stops nothing. [leads.csv](Electrical/leads.csv) has every lead with its length, its way and the number for both ends, [dark.csv](Electrical/dark.csv) says what one breaker or one drive takes away. `python ring.py` in `design/Control` is the test with a person.
- **3 modules are not bought,** because no program reads them: [empty_modules.csv](Electrical/empty_modules.csv) names their places on the rails and the wires that nobody lays.
- **The three cabinets.** Each has one drawing with plate, door, floor, holes and circuit diagram: [power.pdf](Electrical/power.pdf), [D1.pdf](Electrical/D1.pdf), [D2.pdf](Electrical/D2.pdf). 1,648 wires and cores stand in [wires.csv](Electrical/wires.csv) with length, colour, size, ferrule and label. A name with 230 or 400 in it carries mains, and no name means two devices. **Not checked by an electrician.** The main breaker of 32 A, the breaker of 25 A for the cells and both breakers of the heaters are proposals: the electrician decides.
- **Paths in the lists.** A path with `./` starts in this folder, every other one in `design/`.
- **Circuits of the cells.** They stand in [cells.csv](Electrical/cells.csv), with a cabinet of their own.
- **An option more?** `python design/src/firstline.py --with E-Storage --out ../with-storage` writes the same lists with it.
- **Is this up to date?** `python design/src/firstline.py --check`
