# Maintenance and spare parts

Made by `python design/src/first_papers.py`. Do not edit. Nothing here is signed, sent, measured or tested, and nothing has been built. **27 of 41 intervals are assumptions.** After three months write into [Maintenance.csv](Maintenance.csv) what was really needed. The books of the makers of bought parts go first.

Before any work: stop, open the main switch, own padlock, measure. The air tank of the motor cell and the feed of the cells do not follow the stop button.

| Where | What | Every | How | Good if | Basis |
|---|---|---|---|---|---|
| Whole line | Wrist straps | before each shift | Strap tester | Green lamp | data |
| Whole line | Doors, locks, stop buttons | 3 months | Lines V1, V3 and V4 of the validation plan, one door each time | As in the validation plan | assumption |
| Whole line | Residual current devices, test button | 3 months | Press the test button of each | It trips | assumption |
| Whole line | Residual current devices, measured | 12 months | Licensed electrician | Lines E5 and E6 | assumption |
| Whole line | Brakes of the hanging axes | 6 months | python bench.py for each machine with such an axis | Sinks at most 0.1 mm | assumption |
| Whole line | Ball screws, ball nuts and rails | 6 months or 500 hours | Wipe off the old grease, a thin film of new grease, move once over the whole stroke | No rough place by hand | assumption |
| Whole line | Toothed belts | 3 months | Look at teeth and edges, press with a finger | No crack, no missing tooth | assumption |
| Whole line | Screws of moved parts | after the first 50 hours, then 12 months | Look at the marks of paint, torque of each loose one from Machines/<name>/screws.csv | No mark has moved | assumption |
| Whole line | Filter mats of the cabinets | 1 month | Earlier when the page asks for it. Take out, knock out, put back, new mats every third time. Look whether each fan blows and warm air comes out at the top, then press the button on the page | Not warmer over the room than Control/air.csv allows. At 39 °C nothing new begins | data |
| Whole line | Suction cups and hoses | 1 week | Look for cracks. The vacuum switch has to hold with the pump off for 60 s | No drop below the switch | assumption |
| Whole line | Hoods, extractor and its filter | 3 months | Air meter at each hood | Air of fumes.csv | assumption |
| Whole line | Battery unit | 12 months | Switch the mains off while nothing is made | Locks and computer hold for the time of the plan. New battery after 4 years | assumption |
| Whole line | Smoke alarms | 1 month | Test button of each | The line stops and the phone rings | assumption |
| Whole line | Copy of the settings and records | 1 week | python run.py --backup, on a stick that lies somewhere else | The file can be opened | assumption |
| N09 | Limits of the oven | 12 months | Line V9 | Both limits open | assumption |
| H-Stock-saw | Saw blade | when the motor of the blade comes near its limit | Change with gloves, own padlock in the door switch | Cut square within 0.1 mm | assumption |
| N07 | Crimp die | each new reel of wire or terminals | Work step CR1: height and pull of five crimps | 0.91 to 0.99 mm and 30 N | data |
| N07 | Cups below the stripping blades | 80 leads | One screw M2.5 each, pull the cup out towards the wire, shake the pieces of insulation out | Cup empty and its screw tight | assumption |
| Lamps | Lamps of the cameras and signal lamps | 1 month | Look at each. Light diodes, no lamp has to be changed by plan | All light up | assumption |
| Motors | Springs of press and pin | 30 days | The cell does it by itself with its force block | The program compares | data |
| Motors | Glue needle | 1 day | Look at the last motor | Glue all round both caps | data |
| Motors | Force gauge under press and pin | 365 days | python cellbench.py Motors give | The program compares | data |
| Motors | Switches of the laser box | 1 month | Test MO-3 with the source locked off | Contactors drop each time | assumption |
| Motors | Filter box and scrap drawer | 1 week | Source locked off. Empty the drawer, look at the spark trap | No dust on the clean side | assumption |
| Motors | Water in the air tank | 1 week | Open the drain valve until no water comes | Tank dry | data |
| Motors | Tank and safety valve | 12 months, or what the law says | Lift the ring of the valve, look for rust. Inspection by a firm if your law asks for it | Valve blows and closes | assumption |
| Mill | Oil mist | 7 days | Look at the glass | Enough for a week | data |
| Mill | Battery of the probe | 14 days | Charge it | Its light says full | data |
| Mill | Cutters | 20 hours in aluminium, 3 hours in steel | The program counts and asks for a new one | No burr on the test edge | data |
| Mill | Bins and suction filter | at each change of the metal, at least 1 week | Outside, no flame, vacuum cleaner for this metal only | No dust of the other metal | assumption |
| Mill | Force of the clamps | 6 months | Trial P16 with one clamp | At least 4,000 N | assumption |
| Lathe | Float of the coolant | 30 days | Push it down for two seconds | The program sees it by itself | data |
| Lathe | Grinding wheel | when it measures 130 mm | Ring test before the new one goes on, then one minute at full speed with the hatch shut | No crack, limit of speed as in LA-5 | data |
| Lathe | Coolant | 1 month | Strength with a refractometer, smell, skin of oil | As the maker of the coolant says. New after six months | assumption |
| Lathe | Trays of chips | 1 day while aluminium is cut wet | Empty outside, lid open | No wet chips over night | assumption |
| Gauge | Hatches | 1 month | Open each of the four hatches alone while the cell runs without a part | It stops each time | data |
| Gauge | Rings and bar that serve as a measure | rings each day, ground bar each month | The program asks | Limits in Gauge/inputs | data |
| Gauge | Filter cassettes | 1 month | Change as a whole, one for each metal | Suction switch stays on | assumption |
| N22 | Lid | 1 month | Trial S8 five times | No current at once each time | assumption |
| N22 | Reference weights and scale | 12 months | Trials S1 and S2 | As in the trials | assumption |
| Workshop | Used mills, saw, lathe | 1 week | Guard, stop, oil. Books of the makers | All work | assumption |

## Spare parts

What should lie on the shelf at the hand-over. The spare parts are **not** in the price plan, except the fuses, cutters and wheels.

| Part | Used by | Keep | Unit | Lines of order.csv | Why | Basis |
|---|---|---|---|---|---|---|
| Toothed belts S3M, one of each length | line | one of each length |  | 41 42 43 44 45 46 47 589 590 591 592 593 674 675 | One torn belt stops a machine for as long as the shop needs to send one | assumption |
| Open belt HTD5M, 25 mm | line, N01 and H-Polymer | 3 | m | 73 | The belt carries a load | assumption |
| Belts of the conveyors T5 and flat belts | line | one of each length |  | 676 677 699 700 | Rubbing wear at the edges | assumption |
| Belts GT3 of the cells | cells | one of each length |  | 982 1064 1222 1236 1319 1367 | As above | assumption |
| Suction cups | line | one set |  | 87 88 89 90 | A torn cup lets a part fall | assumption |
| Suction nozzles | N08 | 1 | set | 616 | The tip wears and clogs | assumption |
| Vacuum pump M36P with its head | line | 1 | piece, made by the motor cell | 829 883 | A pump that fails stops every machine on its tank | assumption |
| Fuses, each size | line and cells | the spare ones on the order list |  | 212 213 214 215 216 217 1871 | The order list has one spare for two | data |
| Filter mats of the cabinets | cabinets | one set | for every fan and every filter, cut from the roll of the order | 805 | A blocked mat makes the cabinet too warm. One roll of 1 x 2 m is enough for the line and about three more sets | data |
| Fan of a cabinet M36C | cabinets | 1 | piece, made by the motor cell | 829 | A fan that stands makes its cabinet warmer, and in a hot hall the line stops | assumption |
| Thermocouple | N09, H-Polymer | 2 | pieces | 221 | A broken one stops the oven | assumption |
| Saw blade 140 mm | H-Stock-saw | 2 | pieces | 7 | Wears | assumption |
| Crimp die and punch | N07 | 1 | set | 688 | A worn die makes bad crimps that look good | assumption |
| Computer of the line | line and cameras | 1 | piece | 191 | The same one runs the line and the cameras. Set it up and try it with a backup before it goes on the shelf, design/Control/START.md. Without it a broken computer stops everything until one comes from China | assumption |
| Battery unit | power cabinet | 1 | piece | 194 | Batteries age. The locks of the doors hang on it | assumption |
| Contactor | power cabinet, cells cabinet | 1 | piece | 162 | The safety chain does not start with a bad one | assumption |
| Safety controller with its memory card | line | 1 | piece | 1819 | Without it nothing starts. Its program has to be loaded and tested again | assumption |
| Bought drives of the step motors | line | 1 | piece | 182 1456 1542 1652 | A long way to the maker | assumption |
| Bought servo motors with drive | line | one of each size |  | 173 174 175 991 | A long way to the maker | assumption |
| Own boards R1, D4, G1, T1 | line and cells | 1 | of each | 1747 1748 1749 1752 1753 1754 1822 | A board house needs weeks. Load and test the spare one before it goes on the shelf | assumption |
| Grinding wheel CBN | cell Motors | 1 | piece | 953 | Wears | assumption |
| Winding needles | cell Motors | 1 | set | 955 | A bent needle breaks wire | assumption |
| Felt discs and strips | cells | 1 | set | 901 958 964 1098 1159 1418 | They dry out | assumption |
| Lens window and nozzle of the laser head | cell Motors | 5 | windows | 921 923 | Spatter burns into the glass. Ask the maker of the head for its number | assumption |
| Filters H13 of the filter boxes | cells Motors and Gauge | 1 | set each | 989 1259 | A full filter stops the work | assumption |
| Disc springs of clamps and tools | cells | 1 | set | 941 972 1070 1349 | A broken spring takes force from a clamp | assumption |
| Cutters | cell Mill | the quantities of the order list |  | 1174 1175 1176 1177 1178 1179 1180 1181 1182 1183 1184 1185 1186 1187 1188 1189 1190 1191 1192 1193 and more | Counted with the hours of wear in Mill/inputs/process.csv | data |
| Filter panel | cell Mill | 1 | piece | 1099 | Fine dust | assumption |
| Seals of the hatches, foam and felt | cells | 5 | m | 1114 1281 1385 | Torn at the edges | assumption |
| Large and small grinding wheels | cell Lathe | the quantities of the order list |  | 1407 1408 | A wheel is worn at 130 mm | data |
| Diamond dresser | cell Lathe | 1 | piece | 1364 | Wears | assumption |
| Coolant filter and concentrate | cell Lathe | 1 | of each | 1368 1424 1429 | Bad coolant harms skin | assumption |
| Cone cutter and brush | cell Gauge | 2 | of each | 1251 1252 | One cone is planned for 600 m of edge, trial P25 | data |
| Spring contacts of the hatches | cell Gauge | 6 | pieces | 1273 | A bent tip stops the cell | assumption |
| Key and body of a guard lock | cells | 1 | piece | 1108 1378 | If a key breaks the cell must not run | assumption |
| Relay with forced contacts | N22 | 1 | piece | 1807 | The lid does not work without it | assumption |
