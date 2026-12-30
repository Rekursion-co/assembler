# The tray lift

A small lift that brings a tray from the height of the hands up to the [axis cell](../Axis/README.md). **It has only been simulated. Nothing has been built.** Do not order parts from these files.

![Computer drawing of the lift without its walls: a mast, a slide with a platform and a long tray on it, and the screw behind the mast](../../docs/media/tray-lift.jpg)

## Why it is there

The last long places that are free in the Assembler lie high up, between 1.9 and 2.5 m. Without a lift somebody would have to open the line, stop it, and climb with 15 kg in both hands. The guard round the line ends at 2.2 m. So the lift stands outside, passes the tray over the guard, and the line goes on working.

| | |
|---|---|
| Place | In front of the line, in the south-west |
| Tray | 690 x 300 x 80 mm |
| Full tray, at most | 15 kg |
| Goes up to | 2.43 m |

[inputs/places.csv](inputs/places.csv) decides these numbers. Another row there draws another lift, in front of the line or at its right end. The pallet cell would need one if it is ever built, for heavier trays.

## How it works

1. A person opens the door at the bottom, puts the tray on two plastic strips at 0.9 m and shuts the door.
2. A motor turns a long threaded rod. The slide goes up 10 mm each second.
3. At the top the strips stand level with those of the cell. The cell hooks the tray and pulls it in. The lift has no motor for that.
4. When the cell is done, it pushes the tray out again, and the lift comes down.

## Why the tray stays up

- **The thread holds itself.** Its angle is 2.5 degrees. Even with the lowest friction in the tables it holds 2.7 times as well as it must.
- **The motor has a brake.** It closes without current.
- **A steel nut waits under the bronze nut.** If the bronze wears away, the slide drops by 4 mm onto the steel one. A switch sees the gap get smaller before that.
- **The lift moves only while its door is locked.** The lock and the bolt in it each open a contact of their own, and two contactors in series cut motor and brake. Two seconds after that the lock lets the door go.
- **It also stands while the shutter of the axis cell is open.** Then the cell pulls or pushes a tray. The lock of the door gets no current in that time.

## If a tray is stuck

Two people, and the main switch of the [axis cabinet](../Electrical/AxisCabinet/README.md) is off and has a padlock.

1. Take off the front wall: twelve screws M6 and 9 kg with its door. Lean it beside the lift with its cables on. So the cables of lock and buttons need a loop of 1 m when somebody wires the lift.
2. Loosen the upper clamp screw of the coupling. Now the rod turns without the motor and its brake. Its thread still holds the tray.
3. One person stands on the platform of the axis cell and takes the plug out of the roof of the lift: two screws M4.
4. A hand drill with a socket of 8 mm turns the hexagon at the upper end of the rod, slowly. 760 turns bring the slide from the top to the door.
5. The other person stands in front, keeps their hands outside, watches the slide and says stop.
6. Plug in with its two screws, because nothing else keeps a hand from the turning rod. Coupling tight, wall on, one trip without a tray before anybody uses the lift again.

## What the simulation shows

| Question | Answer |
|---|---|
| Does anything collide, with the guard, the frame, the shaft or the axis cell? | No, in 1,180 positions |
| Does a finger, a hand or an arm reach what moves, with the door shut? | No, through no gap ([data/hand_reach.csv](data/hand_reach.csv), lengths of ISO 13857) |
| How level does a full tray arrive? | Within 0.33 mm. 0.5 mm are allowed |
| Does the mast sway? | Its slowest swing is 10 Hz. The rod turns five times a second, so at least 7.5 Hz are wanted |
| Is the motor strong enough? | 2.2 times, also if it is one of the weaker ones |
| Can an arm reach from the open door into the cell? | No. The way is 1.8 times as long as an arm |
| Does a single fault in the circuit let it move with an open door? | No, in 1,320 played stories with 159 faults |
| Does it fall over if somebody leans on it? | No, 6.7 times as much is needed |
| How long does a trip take? | 2.8 minutes with the control program |
| Does the program stop when the tray, a sensor, the nut, the drive or the axis cell fails? | Yes, at 23 faults planted into the simulated lift |
| What does it cost? | About US$640, with own parts at the price of their material. The wiring costs US$740 more, and the cabinet that it shares with the axis cell US$2,360 with a computer of its own ([buying list](../Electrical/AxisCabinet/buying.csv)). A goal was US$500 for the lift alone: missed |

## What is not known yet

- **The safety circuit is a proposal.** Somebody who may judge machines has to sign the lock, the brake and the way from the door to the cell (F169). The door has one lock and no second switch.
- **The friction of the thread is from tables.** Grease and shaking change it. It has to be measured with the real rod (F170).
- **A threaded rod is not as straight as a ground screw.** The model counts it as straight. The nut has 0.1 mm of room to follow it. The rod is 2,201 mm long, cut from one of 2,440 mm.
- The floor has to hold eight anchors M10. Nobody has looked at the concrete.
- The control program has only run with simulated drives, sensors and a simulated axis cell ([../Control/START.md](../Control/START.md), part 8). It runs in one program with the axis cell on the same computer: the cell opens its shutter, the lift hands over the tray and waits until the shutter is shut again.
- Nobody has tried how a stuck tray comes down by hand.

## The files

| File | What it does |
|---|---|
| `src/cell.py` | Draws the lift. Writes parts, bodies, screws and axes to `data/` |
| `src/program.py` | Plays one trip and lists the guard, the frame and the axis cell around it |
| `src/draw.py` | Draws the picture |
| `inputs/` | Place, prices and the values that the checks use, with their sources |
| [`build/`](build/README.md) | Sheets with tolerances, cut list, order of assembly, measuring list and open points for a workshop |
| [`electrical/`](electrical/README.md) | Devices, wires, terminals, safety circuit, tests before the first start |

The programs that make and check them are the same as for the cells of the line: `design/src/cellsheets.py`, `cellsheetcheck.py`, `cellclash.py`, `cellreach.py`, `cellwires.py`, `cellloops.py`, `evals/cellwiring.py` and `evals/cellsafety.py`, each with the name `Lift`.

The checks are in [`verify/src/models/lifting.rs`](../../verify/src/models/lifting.rs). `verify lift` prints them.
