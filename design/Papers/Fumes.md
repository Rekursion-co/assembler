# Fumes, static, cold storage

Calculated from [inputs/fumes.csv](../inputs/fumes.csv). **Nothing is measured yet.** Test V10 measures the air at every hood and the fume at the solder bench. A competent person signs the result.

| place | work | substance | limit mg m3 | air needed m3 h | air planned m3 h | share of limit | share without hood |
|---|---|---|---|---|---|---|---|
| Solder bench | wires and probes by hand, 5 g of solder wire an hour | rosin fume counted wholly as formaldehyde | 0.1 | 222 | 225 | 0.82 | 8.2 |
| N09 | oven, 5 g of paste a run, four runs in eight hours | rosin fume counted wholly as formaldehyde | 0.1 | 36 | 40 | 0.12 | 5.8 |
| H-Polymer | printing ASA, 110 micrograms a minute | styrene | 85 | 58 | 60 | 3.3e-05 | 0.00016 |
| Glue bench | degreasing with isopropyl alcohol, 100 ml an hour | isopropyl alcohol | 491 | 222 | 225 | 0.087 | 0.87 |
| Glue bench epoxy | toughened epoxy, 50 g an hour, on the same bench under the same hood | epichlorohydrin | 1.9 | 222 | 225 | 0.00014 | 0.0014 |
| C-Board-production | hood at the machine, no person near it | none |  | 29 | 40 |  |  |
| N06 | hood at the machine, no person near it | none |  | 29 | 40 |  |  |
| N18 | lock 0.196 m3, air change of the study 70 m3/h | none |  | 43 | 70 |  |  |

Limits are 8-hour averages from the list of workplace exposure limits of Safe Work Australia, November 2026. Rosin fume is a sensitiser: keep it as low as you can, not just below the limit.

## What to build

1. One shop extractor only for fumes: 1060 m3/h with a free pipe, about 636 m3/h with 10 m of 100 to 150 mm hose (assumption). All hoods together need 475 m3/h.
2. It blows **outside**, at least 3 m from any window or air inlet. Its cloth bag does not stop fumes. If nothing may go outside, it needs a particle filter H13 and active carbon behind it, and the air has to be measured again.
3. As much fresh air has to come in: 475 m3/h, an opening of about 0.09 m2 at 1.5 m/s, on the other side of the room.
4. Solder bench and glue bench: a hood of 160 mm with a flange of 80 mm all round, not more than 120 mm from the work. **One damper with two ways: either the one or the other bench has air**, so nobody solders while somebody glues. A strip of paper at its rim shows that it pulls. Without the hood the solder bench passes the limit.
5. N09, H-Polymer, C-Board-production, N06 and N18: a hose of 100 mm to the cover of the machine with a damper, set once with an air meter to the figures above. The hole in the cover is smaller than the hose, see the table below: it makes the pressure that the switch needs. The job stops when the air is missing. N09 has a flow meter in its hose instead of a switch, limit 1 m/s.
6. The second extractor takes chips and dust of saw, mill, lathe and grinding only. Fumes and chips never share a hose. Aluminium and steel dust never share a bag.
7. Isopropyl alcohol: at most 100 ml open, no iron and no heater on the glue bench. Nitrile gloves for resin, paste and alcohol.

## Air switches

One switch of 20 to 200 Pa stands on the rail of each of these machines. A hose of 6 mm goes from its minus side to a hose end M5 in the short pipe between machine and gate, 50 mm behind the cover or hood, on top. The other side stays open to the room. Use the contact that is closed while air flows, so a broken wire stops the job too. The settings are calculated or assumed: measure each one once and write the figure on the switch.

| machine | hole and tap | switch at, Pa | note |
|---|---|---|---|
| H-Polymer | cover: outlet 59 mm in place of 100 mm; gate pipe: M5 through for the hose end, 50 mm behind the cover, on top | 30 | Styrene: this row also keeps the air of the room clean for people. Do not leave it out. Air 60 m3/h through a hole of 59 mm: 60 Pa. The switch opens at 30 Pa, that is 71 percent of the air |
| C-Board-production | cover: outlet 48 mm in place of 100 mm; gate pipe: M5 through for the hose end, 50 mm behind the cover, on top | 30 | Protects the board and the pictures. Air 40 m3/h through a hole of 48 mm: 60 Pa. The switch opens at 30 Pa, that is 71 percent of the air |
| N06 | cover: outlet 48 mm in place of 100 mm; gate pipe: M5 through for the hose end, 50 mm behind the cover, on top | 30 | Protects the part. Air 40 m3/h through a hole of 48 mm: 60 Pa. The switch opens at 30 Pa, that is 71 percent of the air |
| N18 | cover: outlet 63 mm in place of 100 mm; gate pipe: M5 through for the hose end, 50 mm behind the cover, on top | 30 | Protects the clean side. The unit "Pressure switch" of this machine measures in kPa and cannot see it. Air 70 m3/h through a hole of 63 mm: 60 Pa. The switch opens at 30 Pa, that is 71 percent of the air |
| H-Stock-saw | gate pipe: M5 through for the hose end, 50 mm behind the hood, on top so that no chips fall in | 45 | At 283 m3/h the hood has about 90 Pa, assumed. Set the switch to half of what a gauge shows on the day the gate is set |
| H-Mill-drill | gate pipe: M5 through for the hose end, 50 mm behind the hood, on top so that no chips fall in | 45 | At 283 m3/h the hood has about 90 Pa, assumed. Set to half of the measured figure. The dry air jet at the drill is a second help |
| H-Turning | gate pipe: M5 through for the hose end, 50 mm behind the hood, on top so that no chips fall in | 45 | At 283 m3/h the hood has about 90 Pa, assumed. Set to half of the measured figure |
| H-Finishing | gate pipe: M5 through for the hose end, 50 mm behind the hood, on top so that no chips fall in | 45 | At 283 m3/h the hood has about 90 Pa, assumed. Set to half of the measured figure. Fine aluminium dust goes only through the water bath, see Papers/Fumes.md |
| N20 | gate pipe: M5 through for the hose end, 50 mm behind the end of the suction pipe, on top | 150 | The narrow suction pipe (44 x 40 mm outside) costs more than 200 Pa, assumed. Set the switch to half of the measured figure, 150 Pa at most |

## Earthed work places

The solder bench and the bench where boards are tested each get a mat of 1000 x 500 mm with a wrist strap. The cord of mat and strap has 1 Mohm in it, for safety of the person. Both cords go to the nearest earth bar of the frame, see Electrical/Cabinets/earth.csv. Check the strap with a meter before each shift: 0.8 to 10 Mohm from the hand to earth. Boards travel in shielding bags or in the metal cassettes of the line.

## Cold storage

Solder paste SAC305: 2 to 10 C in a small fridge that holds nothing else, no food. A thermometer with the lowest and highest value lies in it, read once a day. Take the jar out four hours before use and open it warm. Write the date of opening on it. The data sheet of the paste you buy goes first.
