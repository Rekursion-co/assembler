# The 56 machines

Made by `python tools/docs.py`. Change [planning/machines.csv](../planning/machines.csv) and not this file.

The [level](../evals/README.md#evidence) says how far a machine is proven. E1 means simulated only.

## Line stations

The line itself. Trays travel past these stations.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [N01](../design/Machines/N01/README.md) Lift and shuttle | Carries trays between all machines on a mast with a 1.8 m lift and a moving fork. | 85 | 6 | E1 | F98, F102, F132, F184, F232, F358 |
| [N02](../design/Machines/N02/README.md) Dock bay | Receives a tray from the shuttle, locks it and proves that it sits on all three feet. | 29 | 1 | E1 | F132 |
| [N03](../design/Machines/N03/README.md) Sheet feeder | Peels one sheet off a stack, weighs it and lays it on the dock. | 29 | 2 | E1 | F179, F294, F358 |
| [N04](../design/Machines/N04/README.md) Sheet aligner | Pushes a sheet against two edges, measures it and locks it on its carrier. | 31 | 5 | E1 | F232 |
| [N05](../design/Machines/N05/README.md) Tool changer | Takes a used cutter out of the spindle and puts a new one in. | 49 | 3 | E1 |  |
| [N06](../design/Machines/N06/README.md) Chip shaker | Grips a part, turns it over and sweeps the chips out of it. | 27 | 4 | E1 | F15, F232 |
| [N07](../design/Machines/N07/README.md) Lead maker | Feeds wire, cuts it, strips both ends and crimps a terminal on each. | 43 | 10 | E1 | F43, F122, F333, F358 |
| [N08](../design/Machines/N08/README.md) Placing machine | Takes small electronic parts from tape by vacuum, turns them and places them on a board. | 64 | 6 | E1 | F15, F20, F38, F54, F294 |
| [N09](../design/Machines/N09/README.md) Soldering oven | Heats one board through its soldering curve, cools it and checks the joints. | 51 | 4 | E1 | F30, F39, F54, F97, F104, F132, F179, F232, F295 |
| [N10](../design/Machines/N10/README.md) Part release station | Bends a flexible print sheet until the finished part lets go, then cleans the sheet. | 34 | 6 | E1 | F132, F179, F232, F333 |
| [N11](../design/Machines/N11/README.md) Screwdriver | Takes small screws from a feeder by vacuum, finds the thread and drives them. | 30 | 4 | E1 | F20, F42, F232, F294 |
| [N12](../design/Machines/N12/README.md) Lifting legs | Raises and lowers a heavy machine evenly on four synchronised screw jacks. | 32 | 0 | E1 |  |
| [N13](../design/Machines/N13/README.md) Rail setting jig | Lays two halves and a rail against a master and clamps them so that a new machine is straight. | 34 | 1 | E1 | F132, F294 |
| [N14](../design/Machines/N14/README.md) Panel handler | Lifts frame panels by vacuum, seats them for joining and carries the result away. | 42 | 3 | E1 | F20, F179, F232, F294 |
| [N15](../design/Machines/N15/README.md) Coolant station | Weighs a coolant pouch, connects it without drips, doses it and takes the waste back. | 39 | 4 | E1 | F140, F232, F353 |
| [N16](../design/Machines/N16/README.md) Paste printer | Clamps a board under a stencil, prints solder paste and measures its height. | 49 | 8 | E1 | F18, F47, F54, F179, F232, F333 |
| [N17](../design/Machines/N17/README.md) Tray port | Passes trays through a closed gate between the room and the line. | 28 | 5 | E1 | F294, F333, F338 |
| [N18](../design/Machines/N18/README.md) Board loader | Takes boards through a small air lock and presents them to printer, placer and oven. | 72 | 7 | E1 | F232, F240, F362 |
| [N19](../design/Machines/N19/README.md) Tray sealer | Peels the old label, turns the lid locks and puts a new serial label on. | 46 | 7 | E1 | F232, F335 |
| [N20](../design/Machines/N20/README.md) Chip collector | Covers the machining table, sucks off the chips and dries them for recycling. | 33 | 3 | E1 | F232 |

## Metal and plastic making

Turn raw metal and plastic into parts.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [H-Assembly-jig](../design/Machines/H-Assembly-jig/README.md) Frame splice jig | Pulls two frame pieces together with a keyed splice and drives its captive screws in quarter turns. | 35 | 6 | E1 | F130, F179, F232 |
| [H-Datum-fixture](../design/Machines/H-Datum-fixture/README.md) Pallet datum fixture | Lifts a machining pallet by vacuum, finds its zero points and compares it with a reference. | 30 | 2 | E1 | F47, F130, F140, F232 |
| [H-Finger-jig](../design/Machines/H-Finger-jig/README.md) Gripper finger tester | Pushes and pulls new gripper fingers and proves that their pads hold. | 30 | 3 | E1 | F232 |
| [H-Finishing](../design/Machines/H-Finishing/README.md) Edge finisher | Scrapes the burr off both edges of a plate and catches the chips in a sealed box. | 22 | 3 | E1 | F122, F232 |
| [H-Form-press](../design/Machines/H-Form-press/README.md) Sheet folding press | Picks one sheet, seats it on two edges, clamps it and folds it by wiping. | 41 | 4 | E1 | F130, F294 |
| [H-Mill-drill](../design/Machines/H-Mill-drill/README.md) Mill and drill | Drills and mills small pallets behind a closed sash. Travel is 84 x 70 x 35 mm. | 33 | 5 | E1 | F232 |
| [H-Polymer](../design/Machines/H-Polymer/README.md) 3D printer | Loads a sheet, prints a plastic part on it, breaks it free and passes the sheet on. | 42 | 7 | E1 | F30, F54, F232, F241, F242, F338, F358 |
| [H-Stock-saw](../design/Machines/H-Stock-saw/README.md) Stock saw | Clamps a small aluminium bar and saws a blank off it, keeping both pieces. | 27 | 5 | E1 | F15, F40, F232 |
| [H-Turning](../design/Machines/H-Turning/README.md) Spacer lathe | Parts short spacers off a tube and measures their length and bore. | 31 | 3 | E1 | F40, F232 |

## Circuits and compute

Make and test circuit boards.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [C-Board-production](../design/Machines/C-Board-production/README.md) Board carrier transfer | Lifts a finished circuit board carrier off its press plate, checks its marks and puts it into the return tray. | 30 | 3 | E1 | F399 |
| [C-Dry-pattern-bench](../design/Machines/C-Dry-pattern-bench/README.md) Dry pattern bench | Pulls film from a reel and cuts a pattern through the top layer only, without wet chemistry. | 33 | 4 | E1 | F232 |
| [C-Forge-verification](../design/Machines/C-Forge-verification/README.md) Board contact scanner | Presses a probe on 64 points of a circuit board one after another and measures each contact. | 29 | 3 | E1 | F130, F232 |
| [C-Offline-controls](../design/Machines/C-Offline-controls/README.md) Control memory exchange | Swaps the sealed memory cassette that carries a controller's program and checks the copy. | 28 | 2 | E1 | F232 |
| [C-Passive-scanner](../design/Machines/C-Passive-scanner/README.md) Board resistance scanner | Lifts a board, lowers a set of contacts on it and measures its connections in 16 steps without powering it. | 44 | 6 | E1 | F232, F399 |
| [C-Receiver-adapter](../design/Machines/C-Receiver-adapter/README.md) Receiver test adapter | Plugs a test connector into a cassette, checks both ways round and pulls it out again under a set load. | 27 | 2 | E1 | F232 |

## Electrical and drives

Make and test wiring, coils, motors and power modules.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [E-Conversion](../design/Machines/E-Conversion/README.md) Power module check | Reads a power converter module and checks its core gap, polarity and insulation capacitance. | 38 | 1 | E1 | F232, F353 |
| [E-Distribution](../design/Machines/E-Distribution/README.md) Distribution panel check | Measures plug seats on a distribution panel and tests 120 pairs of connections. | 58 | 2 | E1 | F45, F232 |
| [E-Drive](../design/Machines/E-Drive/README.md) Motor drive check | Plugs a motor drive in, reads its serial number, runs its encoder and checks that it isolates. | 37 | 2 | E1 | F132, F232 |
| [E-Harness](../design/Machines/E-Harness/README.md) Cable harness check | Pulls a finished lead out of its slot, tests one path at 2 A and proves the grip of both terminals. | 35 | 3 | E1 | F45 |
| [E-Linear](../design/Machines/E-Linear/README.md) Linear motor check | Puts a winding into a linear motor, moves it under load and compares position with a scale. | 25 | 3 | E1 | F232 |
| [E-Metrology](../design/Machines/E-Metrology/README.md) Rotation gauge | Turns a motor pack slowly and measures its run-out with distance sensors. | 28 | 3 | E1 | F130, F232 |
| [E-Rotary](../design/Machines/E-Rotary/README.md) Rotary motor check | Seats a rotary motor, turns it and samples field, gap and brake at each pole. | 40 | 3 | E1 | F232 |
| [E-Storage](../design/Machines/E-Storage/README.md) Battery module check | Lifts a sealed battery module, reads it by light and checks isolation, output and telemetry. | 34 | 3 | E1 | F232 |
| [E-Winder](../design/Machines/E-Winder/README.md) Coil winder | Winds copper wire on a carrier, secures both ends and cuts the lead. | 31 | 6 | E1 | F333 |

## Assembly and service

Put things together and look after the tools.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [A-Datum-press](../design/Machines/A-Datum-press/README.md) Datum press | Pushes a hardened insert into a cassette, guided by two side stops, and records the force curve. | 27 | 3 | E1 | F232 |
| [A-Lead-comb](../design/Machines/A-Lead-comb/README.md) Lead comb | Picks up a wire lead, turns it, lays it into the comb and puts both ends on their pads. | 43 | 3 | E1 |  |
| [A-Regrip-cradle](../design/Machines/A-Regrip-cradle/README.md) Regrip cradle | Takes a square pallet from its tray, turns it by a quarter and puts it back. | 47 | 6 | E1 | F141 |
| [A-Service-holder](../design/Machines/A-Service-holder/README.md) Service holder | Changes worn gripper fingers: unscrews the old ones, seats new ones and tightens them. | 39 | 4 | E1 | F232 |

## Logistics

Bring parts in and send finished work out.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [L-Dispatch-station](../design/Machines/L-Dispatch-station/README.md) Dispatch station | Scans a finished unit, seals its pack and prints one label with one serial number. | 26 | 1 | E1 | F232 |
| [L-Issue-rack](../design/Machines/L-Issue-rack/README.md) Issue rack | Takes a sealed parts kit from a rack, weighs it and hands it to the shuttle. | 21 | 4 | E1 | F232, F294 |
| [L-Lot-gate](../design/Machines/L-Lot-gate/README.md) Lot gate | Checks the code, weight and seal of every pack that comes in. | 21 | 1 | E1 | F232 |
| [L-Recovery-bench](../design/Machines/L-Recovery-bench/README.md) Recovery bench | Weighs returned parts, reads their record and sorts them into use again or scrap. | 28 | 3 | E1 | F232, F391 |

## Service and reference

Keep everything comparable: gauges, dry air and service packs.

| Machine | What it does | Parts | Axes | Level | Findings |
|---|---|---:|---:|---|---|
| [S-Dry-exchange](../design/Machines/S-Dry-exchange/README.md) Dry air cassette | Swaps a sealed drying cassette without letting room air in. | 30 | 3 | E1 | F132, F232 |
| [S-Reference-witness](../design/Machines/S-Reference-witness/README.md) Reference gauge | Carries the known sizes and weights that all other machines are compared with. | 37 | 1 | E1 | F130, F232 |
| [S-Service-cassette](../design/Machines/S-Service-cassette/README.md) Service cassette | Swaps a machine's plug-in service pack and checks that serial number and version match. | 24 | 3 | E1 | F132, F232 |
| [S-Utility-witness](../design/Machines/S-Utility-witness/README.md) Supply gauge | Docks at a machine and checks its power, data, air and earth against a reference. | 37 | 1 | E1 |  |
