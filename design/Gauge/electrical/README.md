# Electric design of the gauge cell

> Everything here is calculated and drawn, nothing is built. It does not replace a licensed electrician, a laser safety officer or the person who signs the hazard list.

74 devices, 349 wires, 12 fuses. All tables and the [drawing](schematic.pdf) come from `python design/src/cellwires.py`. Do not change them by hand: change design/inputs/cell_*.csv or the parts of the cell and run it again.

## Feed

| circuit | what | phase | A at its limit | A at usual work | breaker | residual device | cable | contactors |
|---|---|---|---|---|---|---|---|---|
| FB41 | NDR-240-24: electronics, sensors, lamps, fans and pumps, stays on | L3 | 1.16 | 0.68 | C10 | R4 | 1.5 mm², 0.8 m | none, stays on in a stop |
| FB42 | NDR-120-24: brakes, valves and small motors, goes off in a stop | L3 | 0.58 | 0.47 | C10 | R4 | 1.5 mm², 0.8 m | K41 and K42 in series |
| FB43 | UHP-500-48: step motors, goes off in a stop | L3 | 2.29 | 0.47 | C10 | R4 | 1.5 mm², 0.8 m | K41 and K42 in series |

In front of them stands FB40, C16. Everything is 230 V, 50 Hz, in the [cells cabinet](../../Electrical/Cells). Residual devices: 30 mA, type A.

`python evals/cellsupply.py --list` shows what hangs on each supply, and the check without `--list` whether each part gets the voltage that it takes.

## Cabinet

Control box: 3 W of heat, 33.9 °C inside at 30 °C in the room with 0 fan(s). Limit 45 °C.

Its box makes so little heat that it needs no fan and no opening.

These found no room there and stand in the cells cabinet: Air pump drive, Brush motor drive, Cutter motor drive, Fan drive, G1, G2, G3, M1, M4, M5, M6, M7, U1, U2.

## Safety circuit

- What stops the cell: stop button, the line (its doors, stop buttons, smoke), a hatch. The program stops the axes at once. 1.5 s later `K41` and `K42` cut motors, brakes, valves.
- Open: press the open button beside the hatch. The cell stops. 10 s after the contactors have dropped the lock can get current: press the button again, hold it and push the bar back. Then the hatch has to be opened and shut once, or the blue button does nothing.
- Start: only with the blue button, after the hatch is shut and nobody presses a stop button. When the line stopped the cell, the reset at the door of the line is enough.

### Cables into the housing

All cables and hoses from outside come in through one opening of 60 mm width, in the back wall of the housing, at its left end over the motor of X. Take the upper bar off, lay the cables in layers between the strips of foam, and screw the bar on again: the foam closes round them. No hand gets as far as this opening, and chips and coolant stay inside.

### One lock for four hatches: is that enough?

The bar with its lock alone is not enough: the lock sees the bar and not the hatches. With a hatch wide open the bar still slides to its place. The springs alone are not enough either: they see an open hatch but do not hold it while the cutter runs down. Together they do both, in two channels each:

- `Lock`: channel 1 is its door contact (the key of the bar is in), channel 2 its lock contact (the bolt is in).
- `Contact board` to `Contact board 4`: six springs at each hatch. The board in the hatch joins one pair of them for each channel. The four hatches stand in a row in both channels.
- The two groups have **inputs of their own** and the program joins them. In one common row every opening would open the contacts of the lock first, both channels would drop together, and a chip that bridges two springs would never be noticed.
- Four hatches in one row still hide a fault when a second hatch is opened after the faulty one (ISO/TR 24119). So this circuit is meant for performance level d at most, and each hatch has to be opened alone once a month.

| hatch | channel 1: springs | channel 2: springs |
|---|---|---|
| 1 | 1 and 3 | 2 and 4 |
| 2 | 1 and 4 | 2 and 6 |
| 3 | 1 and 5 | 3 and 6 |
| 4 | 2 and 5 | 4 and 6 |

Neighbours never belong to the same channel: a chip between them joins channel 1 and 2, and the test pulses of the controller show it. Foil over all six does the same. No pair stands twice, so the board of one hatch closes no channel at another.

What the mechanics have:

- The hooks let go after 27 mm of the 30 mm, long after the key has left the bolt of the lock. The pull of a person is calculated in `verify` (`gauging.pull`).
- The key and its arm sit on six and two screws and on two pins each. The heads have to be of a kind that only turns one way, and the holes for the pins are drilled when the key is set in its slot. No spare key near the cell.
- A lip stands above the springs. Chips that fall past an open hatch land on it.
- The boards are in [bridge/](../bridge). Press the springs in so far that a free tip stands 2.5 to 3.5 mm out of the front. The board of a closed hatch pushes it back to 1.5 mm, so a hatch that is open by more than 2 mm leaves the springs. Try it with a feeler gauge.

### What the program has to ask

These signals are not part of the safety circuit. The program reads them before each start and while the cell works, and stops the cell itself.

| signal | without it | what it tells |
|---|---|---|
| Power is on | no axis is enabled | 1 while both contactors of the cell are closed |
| Suction switch | cutter and brush stop | 1 while the fan draws air through the cassette |
| Cassette code 1 | no start | 1 when the cassette for aluminium is in |
| Cassette code 2 | no start | 1 when the cassette for steel is in |

[logic.csv](logic.csv) is the program of the controller for this cell, [contacts.csv](contacts.csv) every contact, [faults.csv](faults.csv) what each single fault does.


## Cables that move

3 bundles bend while the cell works. `python design/src/cellloops.py` found a place for each of them that nothing enters in any program, and the models in verify/ play every program again with them in place. [loops.csv](../data/loops.csv) has every size.

| to | from | cables | as | bend, mm | length, mm | strap that moves | strap that stands |
|---|---|---|---|---|---|---|---|
| X | base | 15 | chain 25 x 57, bend 75 | 75.0 | 765 | 48 mm of strap, side +y at 5253 2916 1613 | 38 mm of strap, side +y at 5211 2931 1763 |
| Y | Z | 8 | chain 18 x 37, bend 55 | 55.0 | 397 | 16 mm of strap, side -z at 5288 2561 1731 | 122 mm of strap, side +z at 5233 2401 1790 |
| Z | X | 12 | loop in spiral wrap | 51.1 | 285 | 33 mm of strap, side +x at 5285 2713 1700 | 7 mm of strap, side +x at 5272 2800 1634 |

A strap is a strip of aluminium of 20 x 2 mm that is bent to its place, with two screws M4: hold it there, mark the holes, drill 3.3 mm and cut M4. A thin bundle beside a bought body is tied to a glued base. The length goes from clamp to clamp, leave it as it is: a longer loop hangs into the way of something. Move each axis by hand from end to end before the first start.

Some ends are softer than the rest of their cable, or go through a slip ring:

- WM Grip motor: four of the twelve wires of the slip ring in the wrist shaft lead on to the motor, 1.4 A each.
- WE Grip motor: six of the twelve wires of the same slip ring.
- W Grip home: the last two wires of the same slip ring.

## Order of work

1. Earth first: [earth.csv](earth.csv). Measure every part to the bar, less than 0.1 ohm.
2. Cabinets after [layout.csv](layout.csv), then the wires of [wires.csv](wires.csv) from the first line on. Tick each one off. Each end gets the number of its wire.
3. Cables after [cables.csv](cables.csv). Cables with a name in WY carry the current that opens a lock. They hold nothing else: screen and unused cores go on earth in the cells cabinet.
4. Fuses last, one after the other: [fuses.csv](fuses.csv).

## Tests before the first start

1. Without mains: earth, no connection between L, N and earth, insulation of the 230 V side at 500 V with the supplies unplugged (AS/NZS 3000).
2. Residual devices with a tester at 30 mA, and the loop impedance at the last supply.
3. Supplies alone: 24 V and 48 V with all fuses out. Then one fuse after the other.
4. Contactors by hand: take one of `K41` and `K42` out of action. The cell must still stop with the other one, and it must not start again.
5. Pull one wire of each lock channel. The cell stops. Take the mains away while the hatch is locked: it must stay locked. If it opens, the lock is the wrong kind (SLC-M): it has to be the SLC-F.
6. Hold the board of each hatch in front of the springs of the next one: the cell must not start. Lay foil over all six springs: it must not start either.
7. Phases, breakers and the full load together with the line: see the [cells cabinet](../../Electrical/Cells).

## Still open

- The boards in the hatches are drawn in [bridge/](../bridge). Bare copper turns dark: tin it, and measure each board with an ohmmeter before it is glued in. Then hold each hatch in front of the springs of the next one: the cell must not start.
- If the key of the bar breaks off inside the lock, the bar can move while the lock still says locked. The springs then cut the power as soon as a hatch opens, but cutter and brush run down in front of a hand. The person who signs has to accept this or ask for a second switch at the bar.
- Four hatches in one row can hide a fault of one of them, see above. Open each hatch alone once a month.
- The control box takes the input board and little more. Drives and supplies of this cell stand in the cells cabinet, so its motor cables are long.
- The input board is the card C1 with a program of its own, [electronics/C1/gauge](../../../electronics/C1/gauge). It lies flat on four spacers, and the rail of the terminals is on the wall above it. Its right edge and its lower edge stay free: there are its terminals. Take R49 off before the shake sensor is connected. That sensor gets 3.3 V, never 5 V.
- The screen of the probe cable ends at the input board only. At the probe it is cut back and covered.
- Parts with the basis "guess" or "similar" in [devices.csv](devices.csv) have no final part number. Terminal names of small drives, valves and sensors are plain names, the numbers stand in the leaflets.
