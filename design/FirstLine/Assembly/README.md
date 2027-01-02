# Assembly of the first line

Written by `design/src/first_assembly.py`. Calculated and played on paper with the bodies of the model, nothing has been built.

There is one list for each machine and one for the frame. **Follow this list, from the first step to the last.** It is for one machine. The table below says how many of them the line has. The files `sequence.csv` and `brackets.csv` in `design/Machines/` are its sources: other programs read them. A person who assembles does not need them.

## What the list says

- `group`: first the groups `bench: ...`. Each is put together on the bench. Then `machine`, in the order in which every key gets to its screw. Then tools and test pieces, then the wiring and, where a machine holds by vacuum or is drawn off, its hoses.
- `part`, `item`, `pieces`: what you pick up. `item` is the number of the made part, or the part number of the bought part. A row without pieces moves something that you already have in your hands, or adds screws.
- `onto`, `with_parts`, `comes_from`: where it goes, what hangs on it already, and from which side it gets in.
- `screws`, `side`, `tool`, `torque_Nm`: one size of screw in each row. `side` is the side of the key. The torque is 0.2 x clamping force x diameter. The clamping force is the one that the strength of the joint was calculated with.
- `screw_rows`: the step of `brackets.csv` that the screws come from. It proves that every screw stands here once.
- `kg` and `lift`: the weight that you hold in this step. Above 16 kg two people or the crane, above 30 kg the crane.
- `drawing`, `page`: where the part is drawn. Printed holders have no sheet, their shape stands in `Holders/shapes.json`.

## What is missing

- The thickness of the flange of a bought ball nut: no maker's drawing at hand says it. The order has two lengths of screw for each (`rails and nuts` in `screw_rows`). The nuts of our own ground screws have a drawing, `Stages/own_nuts.pdf`.
- Sensors that the first line leaves out (`FirstLine/changes.csv`). Their holders are made and fitted, and stay empty: the step says `holder without its sensor`. Where no holder is needed the step says `leave out`.
- Steps that say `put it in as one piece`: the unit is finished on the bench and its place is on its drawing. The step stands behind the parts that carry it. Nobody has played whether a key gets to its screws there.
- Bodies of the space plan that are no parts. The drive of the same axis does their work, nobody buys or fits them: H-Polymer: extension-1, extension1; N10: extension-1, extension0, extension1, floating plunger-1, floating plunger1, sleeve2; N14: -408 Y track, 408 Y track, X track; N19: Cascade 0 1, Runner-355, Runner315.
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
| [frame](frame.csv) | 1 | 1860 | 794 | 2538 | 78.6 | 121.8 | 13 |
| [A-Datum-press](A-Datum-press.csv), [pictures](A-Datum-press.pdf) | 1 | 121 | 80 | 169 | 4.8 | 9.5 | 0 |
| [A-Lead-comb](A-Lead-comb.csv), [pictures](A-Lead-comb.pdf) | 1 | 139 | 105 | 163 | 7.2 | 9.5 | 0 |
| [A-Service-holder](A-Service-holder.csv), [pictures](A-Service-holder.pdf) | 1 | 163 | 107 | 127 | 6.7 | 12.1 | 0 |
| [C-Board-production](C-Board-production.csv), [pictures](C-Board-production.pdf) | 1 | 157 | 107 | 173 | 8.0 | 11.2 | 0 |
| [C-Passive-scanner](C-Passive-scanner.csv), [pictures](C-Passive-scanner.pdf) | 1 | 179 | 117 | 196 | 9.1 | 14.4 | 0 |
| [E-Drive](E-Drive.csv), [pictures](E-Drive.pdf) | 1 | 119 | 81 | 146 | 4.6 | 6.5 | 0 |
| [E-Harness](E-Harness.csv), [pictures](E-Harness.pdf) | 1 | 129 | 88 | 155 | 6.6 | 8.2 | 0 |
| [H-Assembly-jig](H-Assembly-jig.csv), [pictures](H-Assembly-jig.pdf) | 1 | 138 | 103 | 142 | 5.5 | 8.8 | 0 |
| [H-Finger-jig](H-Finger-jig.csv), [pictures](H-Finger-jig.pdf) | 1 | 58 | 43 | 40 | 2.8 | 1.1 | 0 |
| [H-Form-press](H-Form-press.csv), [pictures](H-Form-press.pdf) | 1 | 111 | 91 | 121 | 5.6 | 11.7 | 0 |
| [H-Polymer](H-Polymer.csv), [pictures](H-Polymer.pdf) | 1 | 322 | 238 | 326 | 15.6 | 15.1 | 0 |
| [H-Stock-saw](H-Stock-saw.csv), [pictures](H-Stock-saw.pdf) | 1 | 168 | 112 | 200 | 8.0 | 11.6 | 0 |
| [L-Dispatch-station](L-Dispatch-station.csv), [pictures](L-Dispatch-station.pdf) | 1 | 56 | 45 | 87 | 2.3 | 5.3 | 0 |
| [L-Issue-rack](L-Issue-rack.csv), [pictures](L-Issue-rack.pdf) | 1 | 128 | 96 | 129 | 7.1 | 15.4 | 0 |
| [L-Lot-gate](L-Lot-gate.csv), [pictures](L-Lot-gate.pdf) | 1 | 48 | 33 | 68 | 1.6 | 5.4 | 0 |
| [N01](N01.csv), [pictures](N01.pdf) | 1 | 338 | 250 | 557 | 16.2 | 92.9 | 4 |
| [N02](N02.csv), [pictures](N02.pdf) | 24 | 44 | 40 | 55 | 1.5 | 3.3 | 0 |
| [N03](N03.csv), [pictures](N03.pdf) | 1 | 118 | 96 | 137 | 5.7 | 12.5 | 0 |
| [N04](N04.csv), [pictures](N04.pdf) | 1 | 130 | 95 | 156 | 5.3 | 12.8 | 0 |
| [N07](N07.csv), [pictures](N07.pdf) | 1 | 292 | 244 | 240 | 12.1 | 13.0 | 0 |
| [N08](N08.csv), [pictures](N08.pdf) | 1 | 185 | 159 | 237 | 9.2 | 21.4 | 0 |
| [N09](N09.csv), [pictures](N09.pdf) | 1 | 222 | 139 | 296 | 12.0 | 14.4 | 0 |
| [N10](N10.csv), [pictures](N10.pdf) | 1 | 169 | 144 | 134 | 8.5 | 15.6 | 0 |
| [N11](N11.csv), [pictures](N11.pdf) | 1 | 154 | 113 | 140 | 6.5 | 11.5 | 0 |
| [N12](N12.csv), [pictures](N12.pdf) | 1 | 48 | 37 | 109 | 2.2 | 54.4 | 1 |
| [N13](N13.csv), [pictures](N13.pdf) | 1 | 81 | 58 | 119 | 3.9 | 15.9 | 0 |
| [N14](N14.csv), [pictures](N14.pdf) | 1 | 148 | 101 | 240 | 7.3 | 19.5 | 0 |
| [N16](N16.csv), [pictures](N16.pdf) | 1 | 325 | 271 | 348 | 16.0 | 18.7 | 0 |
| [N17](N17.csv), [pictures](N17.pdf) | 1 | 225 | 226 | 354 | 12.0 | 17.2 | 0 |
| [N19](N19.csv), [pictures](N19.pdf) | 1 | 187 | 113 | 152 | 9.1 | 13.5 | 0 |
| [S-Reference-witness](S-Reference-witness.csv), [pictures](S-Reference-witness.pdf) | 1 | 86 | 62 | 174 | 3.2 | 6.0 | 0 |
| [S-Utility-witness](S-Utility-witness.csv), [pictures](S-Utility-witness.pdf) | 1 | 69 | 59 | 88 | 3.1 | 7.3 | 0 |
