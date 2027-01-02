# Floor plan

Made by `python design/src/floor.py`. Nothing has been built, and nobody has measured a room. Change the places in [inputs/floor.csv](../inputs/floor.csv).

![The line from above, with its guard, doors, cabinets, extractors and benches](../../docs/media/floor.jpg)

The guard takes 6.1 x 3.2 m. With everything round it and the floor that has to stay free the line needs **11.3 x 6.8 m**. The workshop with its saws and welding table and the store for material need their own room.

x runs along the line, y across it, both in mm from the corner of the frame. The back is where the cabinets stand.

| What | x | y | Height | Keep free |
|---|---|---|---:|---|
| Cabinet D1 | 1,020 to 1,820 | 3,250 to 3,550 | 1,950 | 1,400 mm on its back side: its door opens away from the line and is as wide as the cabinet |
| Cabinet D2 | 2,500 to 3,300 | 3,250 to 3,550 | 1,950 | 1,400 mm on its back side: its door opens away from the line and is as wide as the cabinet |
| Power cabinet | 3,900 to 4,700 | 3,250 to 3,550 | 1,950 | 1,400 mm on its back side: its door opens away from the line and is as wide as the cabinet |
| Cells cabinet | 6,100 to 6,400 | 1,100 to 1,900 | 1,200 | 1,400 mm on its right side: supplies, contactors and safety controller of the four cells (Electrical/Cells). The right end of the guard has no door |
| Lifting table | 5,327 to 5,887 | 3,090 to 3,950 | 720 | 800 mm on its back side: stands before the pallet hatch of the mill cell, a full pallet slides onto it (Mill/inputs/more.csv) |
| Steps and platform | -2,453 to -53 | 950 to 2,050 | 923 | 1,000 mm on its left side: way up to the floor of the aisle, 923 mm above the slab |
| Extractor for fumes | -1,150 to -250 | 2,470 to 2,970 | 1,600 | 600 mm on its left side: only fumes. A pipe leads the air outside, at least 3 m from any window (Papers/Fumes.md) |
| Extractor for chips | -1,150 to -250 | 3,170 to 3,670 | 1,600 | 600 mm on its left side: only chips. The bag comes off to the left |
| Water separator | -650 to -250 | 3,720 to 4,120 | 650 | 600 mm on its left side: for fine aluminium dust, in the hose before the extractor for chips |
| Solder bench | -1,500 to -300 | 0 to 600 | 900 | 1,000 mm on its front side: hood on the bench. One damper gives the air either to this bench or to the glue bench |
| Glue bench | -3,300 to -2,100 | 0 to 600 | 900 | 1,000 mm on its front side: hood on the bench, nothing hot on it |

## Doors of the guard

| Door | Leads to | Free floor before it |
|---|---|---|
| front | the front racks | 1,014 x 1,814 mm |
| back | the back racks | 1,014 x 1,814 mm |
| left end | the floor of the aisle, over the steps. It starts 954 mm above the slab, and the guard is 3,124 mm high there | 1,837 x 1,037 mm, on the platform |

The mouth in the back is no door. There the back wall of the mill cell closes the line, and its hatches have locks of their own.

## Hoses of the extractors

| Extractor | For | Hoods | Hose, m | Longest way, m |
|---|---|---:|---:|---|
| Extractor for fumes | every line | 6 | 21.3 | 9.4 to N06 |
| Extractor for fumes | the first line | 4 | 15.6 | 8.6 to Glue bench |
| Extractor for chips | every line | 5 | 18.1 | 11.7 to H-Finishing |
| Extractor for chips | the first line | 1 | 6.4 | 6.4 to H-Stock-saw |

## Room for the second line

The first line does not have these machines. Whoever looks for a hall now should know that they need **13.9 x 7.8 m** together with the line.

![The same plan with tray lift, axis cabinet, platform and long mill](../../docs/media/floor-second.jpg)

| What | x | y | Height | Keep free |
|---|---|---|---:|---|
| Tray lift | 996 to 1,595 | -862 to -81 | 2,525 | 1,000 mm on its front side: its door is in the front, a person puts a tray of 15 kg on the platform |
| Platform of the axis cell | 96 to 984 | -2,018 to -216 | 2,184 | 800 mm on its front side: five steps, a deck of 610 x 914 mm at 1,270 mm and a rail at 2,184 mm on three sides, on wheels that lock. A person stands before the hatch of the axis cell, in front of the hood of the guard. It may stand elsewhere as long as the hatch is shut |
| Axis cabinet | 1,630 to 2,430 | -385 to -85 | 1,200 | 1,400 mm on its front side: for tray lift, axis cell and the computer of the long mill. Its door is as wide as the cabinet. Left of the lift a hood of the guard is in the way |
| Long mill | 7,805 to 9,632 | 1,406 to 4,958 | 1,494 | 1,300 mm on its left side: two sliding doors, and room for a hoist. Turned half round, x and y are the place of its zero point |
| Long mill, service side | 7,805 to 9,632 | 1,406 to 4,958 | 1,494 | 800 mm on its right side: its cabinet and its chip bin |
| Long mill, hatch | 7,955 to 9,215 | 1,406 to 1,568 | 990 | 3,000 mm on its front side: bars of 3 m go in here, on two roller stands |

The axis cell takes no floor: it hangs over the crane of N18, and the tray lift passes the trays over the guard. The doors of the long mill look at the line, and the cells cabinet opens onto the same floor. Nobody works at that cabinet while the mill is being loaded.

The hoses go up to 2.85 m, run above the frame and come down outside the guard. Lengths are calculated along the axes with 10 % more. The buying list has 45 m. [Fumes.md](Fumes.md) says what each hood needs.

## Before anybody chooses a hall

The hall may have at most 28 °C in the mean of a day (the residual current breakers take 35 °C in the mean, and the air in their cabinet is warmer than the hall) and at most 32 °C in its hottest hour (above it the program lets the line stand still), calculated at full work with full filter mats in the cells cabinet and the cabinet of the mill cell, the closest to their limits; with new mats 29 and 33 °C. Somebody measures the hottest week of the hall, or it gets cooling.

An insulated hall of 350 m2 needs about 20 kW of cooling, by calculation: 35 °C outside in the hottest hour, sun on a light roof, line and all cells at work. It keeps the hall cool enough up to 36 °C outside, and up to 46 °C while the four cells rest. Where it gets hotter the line stands still in those hours, or the cooling has to be larger: take the hottest days of the place. A closed, insulated room of 11.3 x 6.8 m and 3.5 m high round the line inside a hall needs 11 kW. A lower ceiling does not clear the guard. A hall of bare sheet steel would need 56 kW: insulate its roof first, or do not choose it. Heat of the workshop (compressor, used mills, welder) is not in these numbers. The cooling takes about a third of them from the mains, on a circuit of its own.

## Before anybody drills the floor

- An electrician confirms the free floor before the cabinets.
- Look for the way out in a fire, for windows near the outlet of the fumes, and for the load that the floor may carry: [frame drawings](../Frame/README.md) say what stands on each foot.
- Measure both extractors. Their sizes are assumed.
