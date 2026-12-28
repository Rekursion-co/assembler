# Master plate of the gauge cell

One hardened plate, 140 x 60 x 20 mm, 1.00 kg, with three honed bores and a slot. The gauge cell touches it before the first part of a day and again during the day. Only the difference between part and plate counts. So the plate decides how true every bore and every depth is that the cell measures.

**It does not exist yet.** The sheet is calculated, and no competent person has signed it. The price is a guess, the question to a shop is ready in [first_numbers.csv](../../inputs/first_numbers.csv).

| File | What |
|---|---|
| [drawing.pdf](drawing.pdf) | The sheet for the maker |
| [inspection.csv](inspection.csv) | 17 lines to measure before the plate is used, with the three thicknesses that `cellbench.py Gauge masters` asks for |
| [inputs.csv](inputs.csv) | Every tolerance with its reason. Many are assumptions |

`python design/Gauge/masterplate/plate.py` writes these files, also this page. `--check` reads them back.

## Why no bought rings

Setting rings are wider than they look: one for 40 mm is about 71 mm wide outside, and the plate is 60 mm wide because the jaws have to hold it. One plate with one certificate needs no glue and no seat for three rings.

## The certificate

A calibration laboratory measures each bore along the plate and across it, 13 mm over the lower side: there the ball touches. **Its uncertainty has to be 1 µm or less at two sigma (k = 2).** That is twice `master_um` in [process.csv](../inputs/process.csv), the number with which the errors of the cell are calculated. Type the mean of the two widths of a bore into `cellbench.py Gauge masters`, with all digits.

The three thicknesses at the slot are measured by a person with an outside micrometer that is wrong by 2 µm at most. Put its spindle into the slot. Left and right count as you look at the open side of the slot. If the certificate names them too, take its numbers and its uncertainty instead.

## How it lies in the cell

- It lies loose on the *Master stand*, by its own weight. Nothing clamps it: the arm lifts it away and brings it back. A hard start of a neighbour shakes the shelf with 90 mm/s², and the plate would slide from about 1470 mm/s² on (friction 0.15 is an assumption).
- UP looks up, FRONT looks to the front wall. The 40 mm bore is then in front and the slot on the right, at the back.
- Plate and stand are both 140 mm long. **Lay it so that both ends are flush**: push a straight block against the front end. The same width stands over on both sides. Across, the jaws bring it to the middle.
- If the plate lies beside its place, the ball goes through the bores beside their middle and finds a chord. It is shorter than the bore by:

| Beside its place by | 0.05 mm | 0.1 mm | 0.15 mm | 0.2 mm |
|---|---:|---:|---:|---:|
| Bore 40 | 0.1 µm | 0.5 µm | 1.2 µm | 2.1 µm |
| Bore 25 | 0.2 µm | 0.9 µm | 2.0 µm | 3.5 µm |
| Bore 16 | 0.4 µm | 1.4 µm | 3.2 µm | 5.7 µm |

The control program takes that into account: the touches along the plate say how far beside the middle those across it go, and the other way round. Lay it well all the same. The ball looks for a wall only 0.4 mm beside its place.

## Rust and care

- Take it with cotton gloves or a cloth. Fingers leave salt, and this steel rusts.
- Before a job: wipe bores, slot, both sides and the stand with a lint-free cloth and alcohol. Oil in a bore makes it look smaller.
- After the last job of a day: a thin film of oil without acid. When the cell rests for more than 7 days: oil, paper that protects against rust, and into its box.
- Rust in a bore or on a face that is touched: do not polish it. The plate goes back to the maker and then to the laboratory.
- It must not be magnetic. If chips of steel stick to it, have the magnetism taken out.

## Once a year

Bores wear from wiping and from dirt. **Send the plate to the laboratory every year**, and at once after a fall or after rust. Type the new numbers in. Until it is back every bore, depth and face is measured by hand.

- A bore more than 0.01 mm from its name is not taken by the program: a new plate.
- Two widths of one bore that differ by more than 1 µm: hone it again, all other lines stay.
- Between two certificates the program compares the three bores with each other each day. It notices when one of them changes by more than 4 µm. It cannot notice when all three wear alike.
