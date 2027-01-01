# The shared frame

816 made parts, 4,302 kg, and 12 bought panels. 385 parts are light steel: tubes, and sheets with ribs (3,314 kg). The others are cut from bar or plate. 1913 screws, lowest safety factor 2.15. **Not released for manufacture or operation.**

| To build it you need | File |
|---|---|
| Parts, with the size that is really made | [parts.csv](parts.csv) |
| Holes, in the coordinates of the line | [holes.csv](holes.csv) |
| Screws, joints and torque | [screws.csv](screws.csv), [joints.csv](joints.csv) |
| Order of assembly | [sequence.csv](sequence.csv) |
| Sheets of the light parts, holes from the corner of each part | [light_drawings.pdf](light_drawings.pdf), [light_holes.csv](light_holes.csv) |
| Sheets of all other parts | [drawings.pdf](drawings.pdf) |
| Steel to saw for the light parts: every length with its pieces, its parts and its grade | [light_cuts.csv](light_cuts.csv) |
| Steel to buy for them | [light_stock.csv](light_stock.csv) |
| Why a light part is strong enough | [light.csv](light.csv), [light_joints.csv](light_joints.csv) |
| Panels of the guard round the line | [guard.csv](guard.csv), [guard_extra.csv](guard_extra.csv) with hoods, steps and cabinet stands, [guard_buy.csv](guard_buy.csv) |

The first calculation used solid bars and plates. It stays in `data/frame_solid/`, because the way of assembly was checked with it. Do not build from that folder.

`python -B src/frame.py --draw` makes all of this, `python -B src/lightparts.py --check` tests it.

## Still needs physical or vendor evidence

- A bump test on the loaded frame. The beam model (`src/framemodes.py`, [frame_modes.csv](../data/frame_modes.csv), [frame_sway.csv](../data/frame_sway.csv)) gives 1.4 to 2.7 Hz with assumed joints. That does not harm the work, as long as the tool of a machine sags less than the last column says. The same model for the first line: [frame_modes_first.csv](../data/frame_modes_first.csv), [frame_sway_first.csv](../data/frame_sway_first.csv), and for both [frame_strength.csv](../data/frame_strength.csv).
- The first line does without the tunnel over the aisle, [loose.csv](../FirstLine/Frame/loose.csv). The drawn tunnel needs screws at the top of its front posts before anybody builds it: finding F362.
- A pull test of one rivet nut of each size in the real tube.
- A competent person must sign the drawings and the machine risk assessment.
