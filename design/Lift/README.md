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
- **The door opens only at the bottom.** Its lock is a switch with contacts that open by force and cut the motor off.

## What the simulation shows

| Question | Answer |
|---|---|
| Does anything collide, with the guard, the frame, the shaft or the axis cell? | No |
| How level does a full tray arrive? | Within 0.35 mm. 0.5 mm are allowed |
| Is the motor strong enough? | 2.2 times, also if it is one of the weaker ones |
| Can an arm reach from the door into the cell? | No. The way is 1.8 times as long as an arm |
| Does it fall over if somebody leans on it? | No, 6.7 times as much is needed |
| How long does a trip take? | 2.5 minutes |
| What does it cost? | About US$480, with own parts at the price of their material. The price of the axis cell counts US$490 for it |

## What is not known yet

- **The safety circuit is a proposal.** Somebody who may judge machines has to sign the lock, the brake and the way from the door to the cell (F161).
- **The friction of the thread is from tables.** Grease and shaking change it. It has to be measured with the real rod (F162).
- **A threaded rod is not as straight as a ground screw.** The model counts it as straight. The nut has 0.1 mm of room to follow it.
- There are no drawings with tolerances, no wiring and no control program.
- A person still needs a working platform with a rail to repair the cell up there.

## The files

| File | What it does |
|---|---|
| `src/cell.py` | Draws the lift. Writes parts, bodies, screws and axes to `data/` |
| `src/program.py` | Plays one trip and lists the guard, the frame and the axis cell around it |
| `src/draw.py` | Draws the picture |
| `inputs/` | Place, prices and the values that the checks use, with their sources |

The checks are in [`verify/src/models/lifting.rs`](../../verify/src/models/lifting.rs). `verify lift` prints them.
