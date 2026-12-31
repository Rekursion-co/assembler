# Printed parts

Made by `python design/src/first_papers.py`. Do not edit. Nothing here is signed, sent, measured or tested, and nothing has been built. The settings are assumptions until the test piece below has passed.

372 pieces of 140 kinds: 102 x PETG, printed, 32 x PETG black, printed, 4 x ASA, printed, 1 x ASA black, printed, 1 x PETG, printed black. All in [Printing.csv](Printing.csv). About 5.1 kg of plastic by calculation. They are printed before the clock of the line starts, on the printer that stands on the order list.

**The solid model is the drawing.** Print from the STEP file with the number of the part. It lies in the folder that `python tools/package.py` makes for the partner, and `python design/src/partmodels.py FOLDER` makes it from this repository. Parts with a sheet have it named in the last column.

## Settings

| Setting | PETG | ASA | Why | Basis |
|---|---|---|---|---|
| Dry the filament before use | 65 °C, 6 h | 80 °C, 4 h | Damp plastic makes bubbles and weak layers | shop custom |
| Nozzle 0.4 mm | 240 °C | 250 °C | the label of the spool counts more | shop custom |
| Bed | 80 °C | 100 °C |  | shop custom |
| Chamber | open or shut | shut, about 50 °C, suction on | ASA bends and splits in a draught. Its fumes are bad to breathe | shop custom |
| Layer | 0.2 mm | 0.2 mm |  | assumption |
| Walls | 4 lines | 4 lines | screws press on the walls and not on the filling | assumption |
| Bottom and top | 5 layers | 5 layers |  | assumption |
| Filling | 40 %, gyroid | 40 %, gyroid | the calculated weight is for a full part: the real one is lighter | assumption |
| Colour | black | black | light gates, cameras and distance sensors see less stray light. The order may be of one colour | assumption |

## Rules

1. **First a test piece:** one holder with a thread and a pocket, five times (trial P08). Ten sizes within 0.3 mm. If not, change flow and shrinkage in the program of the printer and print again. Only then the others.
2. The largest flat face lies on the bed. An arm lies flat, so that its load does not pull the layers apart.
3. Holes for screws come out too small: drill them to size by hand.
4. 131 threads are printed as plain holes with the core size. Cut them by hand with a tap, slowly and dry. In plastic a screw is tight when its head touches and a quarter of a turn is done. The torques of the machine lists are for metal and do not count here.
5. No support in pockets for sensors. If the printer needs one, take it out and try the sensor before the part goes to its machine.
6. Try each part with the sensor that it holds. The sensors come from many makers, and nobody has held one yet.
7. Write the number of the part on it with a paint pen.

## Safety

The nozzle has 250 °C, the bed up to 100 °C. ASA only with the chamber shut and the suction on. Do not leave the printer alone without a smoke alarm in the room.
