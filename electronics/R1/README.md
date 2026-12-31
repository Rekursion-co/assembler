# R1 rail board

One board of 160 x 120 mm takes the place of the small boxes on the rail of a machine: inputs, outputs, analog modules, relays, 12 V and 5 V converters, bus terminal and feed terminal. A sensor on it also replaces the bought vacuum head.

> **Nobody has built or measured this board.** Everything here is drawn, calculated or simulated. R1 is not a safety device: the stop circuit with its contactors stays as it is. [Use it at your own risk](../../DISCLAIMER.md).

![R1, drawn from the files for the board maker](made/board.png)

| | |
|---|---|
| Needed for 59 rails | 67 boards: 43 M, 11 MV, 12 N, 1 M5 |
| Price of what it replaces | US$6,870 |
| Price of R1 for all rails | US$1,549 from a board house, US$1,187 made here (parts and bare boards) |
| One usual board M | US$19.06 from a board house, US$15.44 made here |
| Share of the price that is a guess | 4 %. Another 34 % is the price of a similar thing |

Freight, tax and the work of making the cables are not in it. The lines are in [savings.csv](savings.csv) and [parts.csv](parts.csv).

## What it does

| | M | MV | N | M5 |
|---|---|---|---|---|
| Inputs for 24 V sensors (PNP) | 12 | 12 | 32 | 12 |
| Half bridges on the feed that a stop cuts | 8 | 8 | 8 | 8 |
| Half bridges on the feed that stays on | 8 | 8 | 0 | 8 |
| Analog inputs, 0 to 5 V. The last four also 4 to 20 mA | 10 | 10 | 0 | 10 |
| Current outputs, 0 to 20 mA | 6 | 6 | 0 | 6 |
| Vacuum sensor, -100 to 0 kPa | | yes | | |
| Voltage on the pins for actuators | 12 V | 12 V | | 5 V |

- It answers on the bus as up to four of the old modules, each at its old address with its old registers. The control program and `address.csv` stay as they are.
- Two half bridges turn a small motor both ways. One pulls a valve to 0 V or feeds a pump.
- The bought modules keep an output on when the computer hangs. R1 switches the dangerous ones off by itself when their module was not called for 3 s: heaters, pumps for liquids, winches, lifts, solenoids and brakes, by the same words as in `design/Control/bus.py`. Vacuum valves and vacuum pumps stay on, so no part falls. The time and the list can be changed in registers 0x5001 and 0x5002.
- A program that stops switches all outputs off after 0.2 s.

Twelve inputs and eight bridges are not the very cheapest set: eight inputs would save US$6 for the factory but need one more board. [choice.csv](choice.csv) has the others.

## Plugs

Sockets with 3.0 mm pitch for the crimped terminal 43030. Pins 1 to n are the row at the latch, the rest the other row. **[use.csv](use.csv) names the pin for every wire of every rail.**

| Plug | Pins |
|---|---|
| J1 feed | 1 24 V that stays on, 2 24 V that a stop cuts, 3 and 4 0 V |
| J2 bus | 1 A in, 2 B in, 3 screen, 4 A out, 5 B out, 6 end resistor: join it to pin 4 on the last board of a line |
| J3, J4 outputs, feed that stays on | 1 and 2 first bridge, 3 24 V, 4 and 5 second bridge, 6 0 V |
| J5, J6 outputs, feed that a stop cuts | 1 and 2 first bridge, 3 and 4 second bridge, 5 to 8 24 V |
| J7, J8, J9 actuators | 1 12 V, 2 0 V, 3 position in, 4 current out, 5 24 V, then the same for the second one |
| J10, J11 sensors | 1 24 V, 2 0 V, 3 signal in, 4 5 V, 5 empty, then the same for the second one |
| J12 to J14 (N: to J19) inputs | for each of four sensors 24 V, 0 V, signal |
| B1 (MV) | hose of 3 mm bore |

J3 and J2 have the same number of pins. Mark the plugs. If they are changed over, 24 V meets the screen and not the bus.

## Limits

| | |
|---|---|
| Feed | 24 V. **Never above 28 V**: the arresters on both feeds may start to conduct at 28.9 V |
| One pin | 5 A |
| One half bridge | cut to 1.65 A, 1.3 A all the time |
| Each 24 V and 5 V group of a plug | fuse that closes again: 0.8 A at 50 °C |
| Each 12 V group (J7, J8), two for four small actuators | fuse that closes again: 2.15 A at 50 °C, opens from about 4 A. The converter behind both gives 3.5 A |
| 5 V pins | 24 V on them destroys the board |
| Analog inputs | each is a load of 94 kOhm. A sensor with 1 kOhm inside reads 1.1 % low, and calibration takes that out. At 4 to 20 mA it is 100 Ohm |
| Mains | never. The fan of the oven keeps a bought relay |

## Bring-up

1. Measure 0 V against both feeds without power: no short. Then put 24 V on J1 pin 1 from a supply with a limit of 0.2 A. The lamp L24 is on, pad 12 has 5.0 V and pad 13 has 3.3 V.
2. Load the program: `cargo build --release` in `chip/`, then through pads 14 to 16. The lamp SYS blinks once a second. **By hand, a chip that never had a program needs its power off and on once after the first loading**, it stays in its own loader before that. N21 does not need it: `reload` in [loader.json](loader.json) lets the chip read its settings again.
3. Join only this board to the bus and give it its place: `python setup.py PORT RAIL BOARD`.
4. Put 24 V on J1 pin 2. The control program must now see all modules of this rail.
5. Pull the bus plug while a lamp instead of a winch hangs on an output that is watched: it goes dark after 3 s.
6. Change one machine at a time and keep its old modules. They are the way back.

N21 does steps 1 and 2 alone and tests every input, bridge, analog pin and the bus driver: [tests.csv](tests.csv), [load_card.csv](load_card.csv), [loader.json](loader.json). It places the parts of [big.csv](big.csv). The files ending in MV and N are for the other boards. M5 is tested by hand. The test does not see fuses, arresters, lamps or a bad crimp in a socket.

Pads 20 to 64 of the test field are in [made/field.csv](made/field.csv).

## What fails or is not known

From the checks in [verify/src/models/rail_board.rs](../../verify/src/models/rail_board.rs), 55 results: 50 pass, 1 fails, 4 have no data. All 41 faults planted into the tables were noticed.

| Fails | What to do |
|---|---|
| The shop has no vacuum sensor GZP6859A101KPN50K (`stock`) | Order it from its maker |

**Vacuum sensors with the same pins and lands**, read on 2026-12-26. None is a full replacement:

| Type | In stock | Why not |
|---|---|---|
| Sencoch GZP6859A101KPW50K, -100 to 100 kPa | 9 at LCSC, 11 needed | half the voltage for each kPa, so the program needs another scale |
| CFSensor XGZP6859A100KPGPN, -100 to 100 kPa | 100 at DigiKey | the same, and its maker shows only 230 °C for the oven |

**Solenoids of N02:** the seller lists them with 4.5 W at 24 V, that is 0.19 A. With all eight on, each of the two fuses carries 0.75 A, 84 % of what it holds. The wiring list plans its wires for 0.8 A each. Nobody has measured one.

**No data:** surge, burst and radio waves, 24 V on the bus for minutes, stability of both converters, heat in the oven for twelve kinds of parts, tape of the sockets, starting current of winches and pumps.

Also open: the program was built for a computer and answered 1,488 recorded questions of the control program there. It has never run on the chip.

## Files

| | |
|---|---|
| [circuit.py](circuit.py), [plugs.py](plugs.py) | circuit and places of the parts |
| `tracks.json`, [made/](made) | tracks, Gerber X2, holes, paste, placing lists, list of nets |
| [plan.py](plan.py) | wires of all rails: `use.csv`, `boards.csv`, `setup.csv` |
| [price.py](price.py), [catalogue.csv](catalogue.csv) | prices with their pages |
| [core/](core), [chip/](chip) | program: all logic with its tests, and the thin part for the chip |
| [test_bus.py](test_bus.py) | the real control program against R1 |
| [../tools_r1](../tools_r1) | router, board check, tables for N21 |

After a change of the circuit: `python plan.py`, `python price.py`, `python ../tools_r1/lay.py` (only if a place or a net changed), `python ../tools_r1/make.py`, `python ../tools_r1/stand.py`, `python test_bus.py --write`, `cargo test`.
