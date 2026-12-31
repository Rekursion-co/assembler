# Assembly of the first line

Written by `design/src/first_assembly.py`. Calculated and played on paper with the bodies of the model, nothing has been built.

There is one list for each machine and one for the frame. **Follow this list, from the first step to the last.** It is for one machine. The table below says how many of them the line has. The files `sequence.csv` and `brackets.csv` in `design/Machines/` are its sources: other programs read them. A person who assembles does not need them.

## What the list says

- `group`: first the groups `bench: ...`. Each is put together on the bench. Then `machine`, in the order in which every key gets to its screw. Then tools and test pieces, then the wiring.
- `part`, `item`, `pieces`: what you pick up. `item` is the number of the made part, or the part number of the bought part. A row without pieces moves something that you already have in your hands, or adds screws.
- `onto`, `with_parts`, `comes_from`: where it goes, what hangs on it already, and from which side it gets in.
- `screws`, `side`, `tool`, `torque_Nm`: one size of screw in each row. `side` is the side of the key. The torque is 0.2 x clamping force x diameter. The clamping force is the one that the strength of the joint was calculated with.
- `screw_rows`: the step of `brackets.csv` that the screws come from. It proves that every screw stands here once.
- `kg` and `lift`: the weight that you hold in this step. Above 16 kg two people or the crane, above 30 kg the crane.
- `drawing`, `page`: where the part is drawn. Printed holders have no sheet, their shape stands in `Holders/shapes.json`. Spacers have no sheet, their size stands in `parts.csv` of the machine.

## What is missing

- The thickness of the flange of the ball nuts: no maker's drawing at hand says it. The order has two lengths of screw for each (`rails and nuts` in `screw_rows`).
- The length of the pins of glued brackets is chosen by rule, 16 mm for 3 mm pins (`src/joinparts.py`). Where a part is thinner, the pin is ground flush.

## Pictures

`<place>.pdf` shows the machine as it grows, eight bodies in each picture. The numbers are the steps of the list. The bodies are the boxes of the model and not the finished shapes: the drawing page of the step shows the part. The frame has no pictures here, see `Frame/drawings.pdf`.

## What is assumed

- Thread lock: 243 for screws on parts that move, and for grub screws from M3. 222 below M3. None anywhere else. This is usual practice, no calculation asks for it.
- Belts S3M: 50 N in each run, the force that the brackets are calculated with. Other belts have no calculated force.
- Screws of units, actuators and drives (`small parts`): the force that the brackets use for this size, 60 % of the value for steel for the sizes below M3. Nobody has calculated them one by one. A grub screw gets 60 % of that.
- Bought drives and motors have no weight of their own in the lists. Where a group with them is lifted, half of their box in steel is taken.
- The order inside a unit of `Units/` is not played. The drawing of the unit governs.
- Parts that touch or stand in each other in the model count as a shaft in its bore. They do not block each other.
- Minutes: the rule of `src/release.py`, without looking for parts, without a break.

## The lists

| List | Machines | Steps | Pieces | Screws | Hours for one | Heaviest step, kg | Steps with the crane |
|---|---|---|---|---|---|---|---|
| [frame](frame.csv) | 1 | 2025 | 612 | 1913 | 99.4 | 193.6 | 27 |
| [A-Datum-press](A-Datum-press.csv), [pictures](A-Datum-press.pdf) | 1 | 120 | 80 | 169 | 4.7 | 9.5 | 0 |
| [A-Lead-comb](A-Lead-comb.csv), [pictures](A-Lead-comb.pdf) | 1 | 138 | 105 | 163 | 7.0 | 9.5 | 0 |
| [A-Service-holder](A-Service-holder.csv), [pictures](A-Service-holder.pdf) | 1 | 158 | 105 | 125 | 6.3 | 12.1 | 0 |
| [C-Board-production](C-Board-production.csv), [pictures](C-Board-production.pdf) | 1 | 153 | 93 | 173 | 7.9 | 11.2 | 0 |
| [C-Passive-scanner](C-Passive-scanner.csv), [pictures](C-Passive-scanner.pdf) | 1 | 179 | 117 | 196 | 9.1 | 14.4 | 0 |
| [E-Drive](E-Drive.csv), [pictures](E-Drive.pdf) | 1 | 118 | 81 | 146 | 4.4 | 6.5 | 0 |
| [E-Harness](E-Harness.csv), [pictures](E-Harness.pdf) | 1 | 127 | 88 | 155 | 6.2 | 8.2 | 0 |
| [H-Assembly-jig](H-Assembly-jig.csv), [pictures](H-Assembly-jig.pdf) | 1 | 138 | 105 | 142 | 5.5 | 8.8 | 0 |
| [H-Finger-jig](H-Finger-jig.csv), [pictures](H-Finger-jig.pdf) | 1 | 58 | 43 | 40 | 2.8 | 1.1 | 0 |
| [H-Form-press](H-Form-press.csv), [pictures](H-Form-press.pdf) | 1 | 106 | 84 | 121 | 4.7 | 11.7 | 0 |
| [H-Polymer](H-Polymer.csv), [pictures](H-Polymer.pdf) | 1 | 283 | 208 | 297 | 13.7 | 15.1 | 0 |
| [H-Stock-saw](H-Stock-saw.csv), [pictures](H-Stock-saw.pdf) | 1 | 161 | 110 | 192 | 7.4 | 11.6 | 0 |
| [L-Dispatch-station](L-Dispatch-station.csv), [pictures](L-Dispatch-station.pdf) | 1 | 55 | 38 | 87 | 2.3 | 5.3 | 0 |
| [L-Issue-rack](L-Issue-rack.csv), [pictures](L-Issue-rack.pdf) | 1 | 115 | 67 | 129 | 6.1 | 15.4 | 0 |
| [L-Lot-gate](L-Lot-gate.csv), [pictures](L-Lot-gate.pdf) | 1 | 46 | 29 | 68 | 1.8 | 5.4 | 0 |
| [N01](N01.csv), [pictures](N01.pdf) | 1 | 319 | 247 | 545 | 14.1 | 92.9 | 4 |
| [N02](N02.csv), [pictures](N02.pdf) | 24 | 44 | 40 | 55 | 1.5 | 3.3 | 0 |
| [N03](N03.csv), [pictures](N03.pdf) | 1 | 110 | 79 | 135 | 4.8 | 12.5 | 0 |
| [N04](N04.csv), [pictures](N04.pdf) | 1 | 128 | 87 | 156 | 5.2 | 12.8 | 0 |
| [N07](N07.csv), [pictures](N07.pdf) | 1 | 284 | 236 | 238 | 11.1 | 13.0 | 0 |
| [N08](N08.csv), [pictures](N08.pdf) | 1 | 175 | 134 | 237 | 8.1 | 21.4 | 0 |
| [N09](N09.csv), [pictures](N09.pdf) | 1 | 209 | 135 | 273 | 10.8 | 14.4 | 0 |
| [N10](N10.csv), [pictures](N10.pdf) | 1 | 168 | 127 | 134 | 8.5 | 15.6 | 0 |
| [N11](N11.csv), [pictures](N11.pdf) | 1 | 147 | 112 | 138 | 5.5 | 11.5 | 0 |
| [N12](N12.csv), [pictures](N12.pdf) | 1 | 47 | 36 | 109 | 2.2 | 54.4 | 1 |
| [N13](N13.csv), [pictures](N13.pdf) | 1 | 80 | 60 | 119 | 3.3 | 15.9 | 0 |
| [N14](N14.csv), [pictures](N14.pdf) | 1 | 148 | 106 | 240 | 6.8 | 19.5 | 0 |
| [N16](N16.csv), [pictures](N16.pdf) | 1 | 321 | 263 | 348 | 15.6 | 18.7 | 0 |
| [N17](N17.csv), [pictures](N17.pdf) | 1 | 219 | 258 | 382 | 9.8 | 17.2 | 0 |
| [N18](N18.csv), [pictures](N18.pdf) | 1 | 476 | 337 | 654 | 21.4 | 109.5 | 5 |
| [N19](N19.csv), [pictures](N19.pdf) | 1 | 185 | 116 | 152 | 8.6 | 13.5 | 0 |
| [S-Reference-witness](S-Reference-witness.csv), [pictures](S-Reference-witness.pdf) | 1 | 87 | 67 | 174 | 3.4 | 6.0 | 0 |
| [S-Utility-witness](S-Utility-witness.csv), [pictures](S-Utility-witness.pdf) | 1 | 61 | 51 | 87 | 2.6 | 7.3 | 0 |
