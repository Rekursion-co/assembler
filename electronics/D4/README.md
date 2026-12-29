# D4 step drive

One board of 160 x 120 mm drives four step motors in a closed loop. It takes the place of the bought drive Xin Lichuan CL57E-4A, of the relays for the brakes and of the brake choppers. On the network it looks like the bought drive: the same objects, the same process data, the same 4 ms.

> **Nobody has built or measured this board.** Everything here is drawn, calculated or simulated. D4 is not a safety device: the stop circuit that cuts 48 V and the 24 V of the brakes stays as it is. [Use it at your own risk](../../DISCLAIMER.md).

![D4, drawn from the files for the board maker](board.png)

| | |
|---|---|
| Needed for one factory | 51 boards and one spare. N21 needs one more for itself |
| Price of what it replaces | US$6,353: 51 drives, 7 relay boards, 3 brake choppers |
| Price of 52 boards | US$2,187 from a board house, US$1,915 made here (parts and bare boards). Both with plugs, braking resistors and spacers |
| One board | US$38.97 from a board house, US$33.75 made here |
| Share of the price that is a guess | 2 %. Another 17 % is the price of a similar thing |

Freight, tax, the work and the vendor ID are not in it. The lines are in [savings.csv](savings.csv) and [parts.csv](parts.csv).

## What is on it

| | |
|---|---|
| Processor | STM32G474, 160 MHz. It works out field, speed and place of all four motors 25,000 times a second |
| Network | LAN9252 with its own memory chip, two ports on one plug |
| Bridges | 16 half bridges: 32 transistors of 100 V and 17 mohm, 16 drivers of US$0.10 |
| Current | one resistor of 50 mohm for each winding, eight amplifiers, sampled at the middle of the pulse |
| Fast switch-off | two transistors for each motor watch the current into the bridge and out of it. They act on the drivers without the program, in about half a microsecond at 13 A |
| Supply | 12.6 V and 5 V from 48 V or from the 24 V that stays on, so the network goes on while a stop has cut the 48 V |
| Encoders | four times A and B, 5 V, pairs or single wires. Open inputs do not swing |
| Brakes | four outputs that pull to 0 V, 0.75 A each, off without a program |
| Braking resistor | output that pulls to 0 V, 22 ohm outside |

38 kinds of parts, 464 pieces, all on top. N08 places 440 of them in four loads, N21 places 24 in two loads.

## Plugs

Sockets with 3.0 mm pitch for the crimped terminal 43030. The dot stands at pin 1. Pins 1 to 4 are the row at the dot, pins 5 to 8 the row at the latch, 5 behind 1.

| Plug | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| SUPPLY | braking resistor | 24 V that a stop cuts | 48 V | 48 V | 24 V that stays on | 0 V | 0 V | 0 V |
| NET | out TX- | out RX- | in RX+ | in TX+ | out TX+ | out RX+ | in RX- | in TX- |
| ENC 1 to 4 | 5 V | A+ | B+ | 24 V for the switch | 0 V | A- | B- | home switch |
| MOTOR 1 to 4 | B- | B+ | A- | A+ | 0 V | 0 V | brake - | brake + |

- The other end of the braking resistor goes to 48 V. One of 22 ohm and 10 W for each board that has a load which can fall, see [stopping.csv](../../design/Electrical/stopping.csv).
- An encoder with single wires uses A+ and B+ only.
- The home switch gives 24 V when it is pressed. Its 24 V and that of the brake are cut by a stop, so after a stop all home inputs read 0.
- **ENC and MOTOR have the same plug.** Changed over, 24 V of a brake meets an encoder. Mark the cables, or fill one hole of each kind.

## Limits

| | |
|---|---|
| Supply of the motors | 48 V, at most 50 V. The braking resistor begins at 52.5 V, all bridges go off at 60 V, parts stand 100 V |
| Current of a motor | 4 A for as long as you like, 5 A for 1.7 seconds, 5.6 A for one second. Only the press of N07 gets 5.6 A |
| All four motors | fuse of 8 A |
| Motor without an encoder | object 2301h = 1. It runs with a turning field and cannot notice lost steps. Simulated with the NEMA 8 motor of N08 at 0.6 A |
| Air | up to 45 °C, moving. Above 95 °C on the board all motors stop |
| Network cable | the parts between cable and board stand 50 V. The shield of the cable goes to the cabinet, not to the board |

## How a hanging axis starts

The brake stays shut until the drive has seen the encoder count its own motor. This costs no part, it is only program:

1. A shut brake leaves the rotor a little play. The motor pushes for about 10 ms at eight angles of its field, again and again in another order. The encoder has to count at least 2 steps forth at the angles of one half and back at the others. At least 8 pushes that moved the rotor have to point to one angle of the rotor. Then six more pushes, where the field pulls most, all have to move it the right way. This takes about 0.45 s. If 16 pushes move nothing at all, it ends.
2. Motors 1 and 3 of a board do this together, then motors 2 and 4. So encoders in neighbouring plugs do not pass for each other.
3. Then the brake opens. The field already stands where the rotor is, a little ahead for the weight, and leans against every fast movement.
4. If the rotor leaves the field by a quarter of a period, the encoder counts backwards. The field holds the rotor until the brake has shut, and the drive reports 7305h.

| What is wrong | What happens |
|---|---|
| Plug of the encoder out, one wire broken, two wires that touch, dead encoder | 7305h, the brake stays shut |
| Encoder of another motor that stands still | 7305h, the brake stays shut |
| Encoder of another motor that proves its own at the same moment: plug 1 with 3, 2 with 4, or a motor of another board | 7305h. By chance a start can pass this step. None of 200,000 did, simulated with the program alone (step_drive.chance). **Then nothing holds the axis: a heavy one can fall by 30 mm** before its brake is shut again. So try every plug once before a load hangs on the motor, step 6 below |
| Encoder that counts backwards | 7305h after less than half a period. The first step cannot see this, because it looks like a rotor half a period further |
| Brake without play | 7305h, the brake stays shut |
| Brake that slips | the axis moves by a few counts, then 7305h |
| Plug pulled out while the axis stands still and is held | seen only when the load moves, see step_drive.encoder_out |

[guards.csv](guards.csv) has the numbers of these protections. `verify` takes them from there, takes one after the other away and looks whether that is noticed.

## The network needs a vendor ID

Every EtherCAT device needs a vendor ID, and only the EtherCAT Technology Group gives one out. Membership and ID are free. The device maker must be a member, the ID has to be in the device before it goes to market, and the maker must test the device with the conformance test tool. Someone who builds a machine from finished devices needs no ID. This is what their pages say ([vendor ID](https://www.ethercat.org/en/vendor_id.html), [conformance](https://www.ethercat.org/en/conformance_for_vendors.htm), read on 26 December 2026). Their document ETG.9002 is for members, and nobody here has read it.

This project has no ID. [D4.xml](D4.xml) and the memory of the chip carry the number 0 and the name "NO VENDOR ID YET - NOT FOR SALE". No ID of another maker is used. **Ask for an ID before a board leaves your workshop.** It then goes into `esi.py` and `chip/src/bin/d4.rs`.

The control program finds its drives by their place on the line, so it takes the board without a change. A mix of D4 and bought drives on one line works too.

## In the cabinet

A board stands upright at the place of a bought drive, on four spacers M3 on an angle, with the motor plugs down. It is 120 mm deep where 250 are free, and takes 44 mm of the width like the old one. [cabinet.csv](cabinet.csv) compares both. Put two rubber feet under the edges with the ENC plugs and the supply: pushing a plug in bends the board and can crack a capacitor.

## Bring-up

1. Measure from each test pad 1, 7, 9, 11, 12 and 13 to 0 V: no short. Put 24 V on SUPPLY 5 from a supply with a limit of 0.3 A. Pad 11 has 12.6 V, pad 12 has 5.0 V, pad 13 has 3.3 V.
2. Load `d4test` through pads 14 to 16 with the [load card](load_card.csv) and compare its values with [tests.csv](tests.csv). N21 does this alone.
3. Load `d4`. The uppermost of the four lamps stays dark: steady is a fault of a motor, fast blinking a dead memory. The first start writes the memory of the network chip.
4. One network cable, no motor: the control computer must see one device with vendor 0 and product 0x44340001.
5. Measure each cable of a motor before its plug goes in: less than 5 ohm from A+ to A- and from B+ to B-, and more than 1 Mohm between A and B and from each of them to the housing (F123). Then 48 V from a supply with a limit of 1 A and one motor on the table without a load. Enable it at 500 mA. It turns by a few hundredths of a turn, finds its field and holds. A fault 7305h here means that the encoder counts backwards: swap A and B. Turn the shaft a little by hand and enable it again, twenty times: it has to find its field from every place.
6. Now a motor with a brake, still without a load. With the brake shut turn the shaft forth and back by hand and read 6064h: the play has to be at least 2 counts, 0.2 degrees. Write 1 to 2403h, *there is a brake*, and enable it twenty times, each time from another place. Then once each with the encoder plug out, with the encoder of a second motor, with A+ cut off, and with A and B changed over: 7305h every time. In the first three the brake must not click.
7. Go on with the 12 steps of [step_drive_test.csv](../../design/Papers/step_drive_test.csv). One thing is different in step 6: the common wire of a home switch goes to pin 4 of its ENC plug, which has 24 V, and not to 0 V.
8. Then one machine at a time, and **no axis that hangs before one has started 100 times on a bench** and never moved by more than 1.5 mm (F140). Put something soft below it: what keeps it from falling has only been simulated. Keep the bought drive, it is the way back.

Caps for the nozzle sit on the ten sockets. Take them off after soldering. Their height is not in the drawing of the maker, 2 mm are assumed: measure one before N21 places the first.

## What fails or is not known

`verify` holds these results, see [step_board.rs](../../verify/src/models/step_board.rs) and [step_drive.rs](../../verify/src/models/step_drive.rs).

- **What keeps a hanging axis from falling when it is switched on has only been simulated (F140, F173).** See [How a hanging axis starts](#how-a-hanging-axis-starts). No axis that hangs may run on a D4 before the test with 100 starts.
- **Nobody has measured how much play the brakes of the motors have.** The proof of the encoder needs at least 0.2 degrees. A brake without play does not let anything fall, but its axis does not start.
- **Loads on springy belts (F141).** The drive learns the load with three short pushes and a pause after each. If the current still hums after 0.1 s, the control gets softer until it stops. Then the current that holds the axis corrects the weight. In the simulation all 12 belts follow within 1.5 mm or degrees from 100 places of the rotor, even when the belts are half as stiff as calculated. An axis with a brake and a belt may need up to 3 s until it is ready, so the bench program waits 4 s. No belt has been measured.
- **Four equal heavy axes that brake together** give back more than the braking resistor takes (F142). So each motor gives back 80 W at most when the supply is at 50 V, less above and more below. Simulated with 720 groups of four equal axes: 57.4 V at most, and 64.8 V without this limit. At 60 V the board switches off. Set the supply to 50 V at most. With a broken braking resistor the board still switches off.
- **Too little torque in reserve on one axis.** X1 of H-Finishing has 1.42 times what its work needs at 2,292 rpm by the curve of the data sheet. The aim is 1.5. There the voltage is the limit, so the bought drive at 48 V has it too.
- **A short right at the motor plug can kill a transistor:** 265 A by calculation where the part stands 140 A (F123). A short behind 1 m of cable stays at 56 A. A faster switch-off does not help: with 0.1 instead of 0.5 microseconds it is still 172 A. A choke of 2.2 uH in each of the 16 wires would bring it below 90 A, for US$1.60 a board and a new layout of all four channels. A transistor costs US$0.15, so this waits for the next version of the board. Until then, measure each motor plug first, see step 5.
- **The time that the processor needs is not known.** The program for the chip has been checked by the compiler, but never linked, loaded or run. 40 µs are there for each period.
- The makers do not say how many millihenry the motors have, how much current their brakes take, and whether their encoders drive pairs. The simulation assumes 1.7 to 4.5 mH.
- For 10 kinds of parts the data sheet does not say that they stand 260 °C. They are marked NO DATA in [parts.csv](parts.csv).
- The width of the tape of the sockets and how the parts lie in it: look at the first reel.
- The test in N21 does not see the cable side of the network, the fuses that reset themselves, the common clock line, the switch-off at 60 V and the watchdog. A board with a bad network plug passes it.
- Nobody has measured radio noise or the shape of the current.

## Files

| | |
|---|---|
| `circuit.py`, `tracks.json` | parts, nets, copper laid by hand, tracks |
| [made/](made) | Gerber X2, holes, paste, places of the parts, list of nets, results of the board check |
| [field.csv](field.csv) | use of the test pads |
| [guards.csv](guards.csv) | what protects load and board, with its numbers |
| [big.csv](big.csv), [tests.csv](tests.csv), [loader.json](loader.json), [load_card.csv](load_card.csv) | what N21 needs |
| `shop.csv` | what the shop says about each part: price steps, stock, mass |
| `core/` | the program without the chip: network, objects, control. Tested on a computer with the list of orders that the control program sends (`orders.py`) |
| `chip/` | the thin part that knows the chip: `d4` for work, `d4test` for N21. Not part of the workspace. CI builds it |
| `esi.py` | makes `D4.xml` and the content of the memory chip |
| [../tools_d4](../tools_d4) | `make.py` pours, checks and writes the files, `route.py` searches the tracks, `lists.py` the lists, `stand.py` the test. All run with numpy and shapely. Only searching the tracks anew needs the package numba to end in minutes |
