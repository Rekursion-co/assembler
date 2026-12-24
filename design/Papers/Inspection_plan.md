# Inspection plan

Made by `src/inspection.py` from the sheets, the hole tables and the notes of the parts. The list is `Parts/inspection.csv`, one line for each size that decides whether a machine runs. The tools are in `Parts/gauges.csv`. **Not reviewed yet. A machinist has to read it and sign below before the first part is made.**

## Order

1. Bearing seats: 218 lines, 220 places. Tools: bore gauge set with a ring, ground rod through both bores, inner micrometer with three points, plug gauge, go and no-go.
2. Rail faces: 144 lines, 144 places. Tools: dial indicator on the surface plate.
3. Dowels and reamed holes: 175 lines, 205 places. Tools: inner micrometer with three points, plug gauge, go and no-go.
4. Shafts and spigots: 174 lines, 176 places. Tools: outside micrometer.
5. Bearing depths: 86 lines, 86 places. Tools: depth micrometer.
6. Slide gaps: 42 lines, 42 places. Tools: feeler gauges.
7. Welded parts: 205 lines, 205 places. Tools: dial indicator on the surface plate, height gauge on the surface plate.
8. Ball screw ends: 47 lines, 58 places. Tools: outside micrometer.

1091 lines, 1136 places, about 44 hours at the inspection bench.

## Rules

1. Clean the part, let it lie at the bench until it is as warm as the tool. Aluminium grows by 0.0005 mm for each 22 mm and degree.
2. Set the micrometer or the bore gauge with its ring or block at the start of each shift. Write the date on the card of the tool.
3. Measure a bore in two directions and at both ends. The worst of the four counts.
4. A tool may be off by a third of the limits at most. The column `tool` names one that keeps to this.
5. **First piece of each program:** all sizes of its sheet, with the caliper to ISO 2768-m, threads with the screw or the thread gauge. The program is free after that.
6. **Every tenth piece after that, and the last one:** the outside sizes and one hole of each kind.
7. Lines of this plan that say "all" are measured on every piece.

## A wrong part

1. Put it into the red box. Write part number, size found and date on a label. It does not go back into the lot.
2. Look at the column `if_wrong`: it says what may be done again and when the part is made new.
3. Check the last good piece and everything made after it.
4. Two wrong ones in a row: stop the machine. Look at the tool, its length and the clamping before the next part.
5. A part that is used although it is off needs a line in the record with the name of the person who allowed it.

## Record

`Parts/inspection.csv` is the form. Print it by machine and add: size found, good or not, name, date. Keep it with the papers of the machine.

## Review

| | |
|---|---|
| Machinist | |
| Date | |
| Changes | |
