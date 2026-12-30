# Bed of the mill cell: casting sheet

Written by `python design/Mill/src/bed.py` from the model of the cell. `--check` reads it back, `--test` plants faults. Nothing has been cast yet: places and forces are calculated, the values in the last table are usual practice.

| File | What |
|---|---|
| [casting.pdf](casting.pdf) | The mould from above with all inserts, the two sections that matter, the table of places |
| [inserts.csv](inserts.csv) | 9 inserts with place, limit and tool, and empty columns for what was measured |
| [inputs.csv](inputs.csv) | Every number that does not come from the model, with its reason |

The bed is one casting of 119 kg, 810 x 556 x 120 mm. It is cast **upside down on the granite plate of the workshop** (1000 x 630 mm, grade 1), so the plate makes the two rail seats flat and level with each other. No other setting tool is needed: four spacers of 135 mm, a height gauge, a caliper and a feeler gauge do the rest. The rail setting jig of the line does not exist yet when this cell is built, and nothing here waits for it.

**When:** together with the other parts of the mill cell, at the latest 7 days before the cell is put together. The inserts go into the mould first and the casting is poured round them, see build/sequence.csv.

## The mould

- Four walls of coated plywood of 18 mm, 120 mm high, outside 846 x 592 mm: it fits on the plate.
- Holes of 7 mm in the long walls for the end screws of the rail seats, 6 mm above the plate, and in the end walls for the anchor bars, 53.5 mm above it. The play lets the seats lie down flat.
- A thread M6, 12 deep, in the middle of both ends of each rail seat and in the outer edge of each anchor bar.
- Core, four plugs, two battens and four spacers as the steps say. All of it is used once.

## Casting

1. Make all inserts of the table. Drill and tap 42 blind threads M6 in the undersides of the three seats: two rows of 7 in each, the first 24 mm from an end, 12 mm beside the middle in the rail seats and 36 mm in the drive seat, 8 mm of thread in the rail seats and 6 in the drive seat. Turn a screw M6 x 40 into each until it sits tight.
2. Rub all steel that will touch the casting with paper of grain 80, wash it with alcohol, touch it with clean gloves only. Fill the threads that stay open with mould wax.
3. Clean the granite plate, lay polyester film of 0.1 mm on it without a fold, wax walls, core and plugs twice. Screw the four walls together, 810 x 556 x 120 mm inside, both diagonals alike within 0.5 mm. Set them on the film and seal them outside with modelling clay.
4. Screw the drive seat on the core (100 x 32 mm, as long as the mould is wide, of three strips with the middle one as a wedge) and set both in the middle of the mould.
5. Lay the rail seats on the film, set the four spacers of 135 mm between them and the core, turn the end screws hand tight, take the spacers out. The seats have to lie flat by their own weight: feeler gauge of 0.02 mm below them all round.
6. Set the two anchor bars on their plugs and screw them to the end walls. Screw the two battens with the foot nuts across the mould.
7. Measure every line of inserts.csv, write the values in, sign. Take pictures. **Only now mix.**
8. Room, sand and plate have 18 °C or more for a day. Mix 5 times 25 kg at most: 10.0 kg of resin with its hardener and 115 kg of dry sand in all. Resin and hardener first, two minutes, then the sand. Each mix is in the mould within 30 minutes, and the next one goes on while it is still wet.
9. Pour in layers of 40 mm. Push the first one with a stick below the seats, between their screws and round the plugs. Shake the walls with a sander without paper until no more bubbles come. Strike the last layer off along the walls: this is the underside.
10. Leave it alone for 24 hours. Take out all screws that go through walls, battens and core, then battens and walls. Lift the bed by two eye bolts M16 in the foot nuts of one long side: it weighs 119 kg, so hoist or four people. Turn it over on wood, pull the wedge, the core and the plugs.
11. Write the date on it. It carries load after 7 days at 20 °C, not before.
12. Test: clean the plate, lay the bed on it as it was cast, without film. A feeler gauge of 0.02 mm does not go below a rail seat at any place, and the bed does not rock. If it does: the rail concerned is set on epoxy with steel, on the same plate, as the rails of the beam are. More than 0.3 mm: cast again.

## The tie rods

1. Legs and beam are filled and cured before. The layer of filled epoxy between bed and legs sets for a day under their own weight.
2. Oil thread and washer, put the hard washers below the nuts. Turn each rod into its anchor bar until it is flush below (25 mm of thread), then the nuts by hand.
3. Torque wrench 20 to 200 Nm with a socket of 24. Tighten crosswise in three steps: 40, 80, 120 Nm. That is 43 kN in each rod, between 35 and 57 with the friction of an oiled thread from 0.1 to 0.16.
4. Cross-check by the angle: from the first 40 Nm to the last step a nut turns by about 90 degrees, because the rod gets 0.50 mm longer. Less than half of that: the thread rubs, oil it again. More than twice: the anchor gives way, stop.
5. An indicator of 0.001 mm on the bed, against the foot of the leg, watches the first time: more than 0.1 mm of way in ten minutes at 120 Nm says that the casting is still soft. Loosen the nuts and wait another week.
6. Again 120 Nm after a day and after a week, because resin creeps (usual practice).

| Sum | Value | Limit |
|---|---:|---:|
| Pull of the rod at the least friction | 361 N/mm² | 600, class 8.8 |
| Thread in the anchor bar strips at | 126 kN | the rod yields at 94 kN |
| Casting over the anchor bar | 30 N/mm² | 60, usual value for a hand made casting |
| Casting below the leg, with the filling of the leg taking its part | 30 N/mm² | the same |
| Longer by, over 571 mm | 0.75 mm | |

## Safety

Resin and hardener burn the skin and can make it allergic for good: gloves of nitrile, long sleeves, goggles, moving air. The dust of quartz sand harms the lungs: mask P3 while it is poured and mixed. A mix that gets hot in its bucket goes outside, on stone. The bed is lifted by a hoist, nobody reaches below it.

## Values from usual practice

No maker of the resin is chosen. Its sheet decides over these values, and it is read before the first mix:

| Name | Value | What |
|---|---:|---|
| plate_flat_mm | 0.02 mm | grade 1 of this size: about 0.02 mm over its whole face. Read it off its certificate |
| batch_kg | 25 kg | one mix. A larger one gets hot in its bucket and sets in it. The sheet of the resin decides |
| pot_min | 30 min | time from mixing to the last push, at 20 degrees. The sheet of the resin decides |
| layer_mm | 40 mm | pour, push and shake in layers of this height |
| warm_C | 18 °C | least warmth of room, sand and plate for a day before and a week after. Below it most resins stay soft |
| demould_h | 24 h | earliest time out of the mould, at 20 degrees |
| load_days | 7 days | earliest time with load, at 20 degrees |
| strong_MPa | 60 MPa | pressure that a hand made casting with 8 % epoxy bears. Makers state 110 to 140 for theirs |
| stiff_MPa | 30000 MPa | stiffness of the casting, 25,000 to 40,000 is usual. It decides how much of the leg stands on its filling |
| mu_low | 0.10  | friction of an oiled thread and washer |
| mu_high | 0.16  | the same |
| torque_error | 0.04  | torque wrench with a click after ISO 6789 |
