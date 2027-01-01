"""Air for the places where people solder, print and glue, earthed work places and the fridge. Reads inputs/fumes.csv, writes Papers/Fumes.md and Papers/fumes.csv.
verify/src/models/safety.rs works the same sum out once more by itself.

Sources: Workplace exposure limits, Safe Work Australia, list of November 2026, 8-hour averages:
https://www.safeworkaustralia.gov.au/sites/default/files/2026-11/workplace-exposure-limits-amended-november-2026.pdf
Styrene from printing: Azimi and others 2016, https://pubmed.ncbi.nlm.nih.gov/26741485/
Hood with a flange: Q = 0.75 v (10 x2 + A), the usual formula of Dalla Valle and Silverman. Box: Q = v A.
Air close to the person: near and far field, C = G/near + G/room.
"""

import csv
import pathlib
import sys

sys.dont_write_bytecode = True
import watches
from rewrite import changed

H = pathlib.Path(__file__).resolve().parents[1]
FAN, REAL = (
    1060,
    0.6,
)  # m3/h of the shop extractor with free pipe (624 cfm), share of it that is left with 10 m of hose and the hoods: assumption, test V10 measures it
NEAR = 300  # m3/h of air that moves past a person at a bench. Assumption, usual figure 3 to 30 m3 a minute


def main():
    P = list(csv.DictReader(open(H / 'inputs/fumes.csv', encoding='utf-8-sig')))
    air = lambda p: float(p['air_m3_h'])
    total = sum(air(p) for p in P if not p['damper']) + max(
        air(p) for p in P if p['damper']
    )  # one damper lets one of the two benches have air
    out, bad = [], []
    for p in P:
        A, v = float(p['opening_m2']), float(p['air_speed_m_s'])
        need = 3600 * (0.75 * v * (10 * float(p['distance_m']) ** 2 + A) if p['kind'] == 'hood' else v * A)
        have = float(p['air_m3_h']) or next(float(q['air_m3_h']) for q in P if p['place'].startswith(q['place']))
        made, limit = float(p['made_mg_h']), float(p['limit_mg_m3'] or 0)
        free = made * (1 - float(p['caught']))
        with_, without = ((g / NEAR if p['person_at_it'] == 'yes' else 0) + g / total for g in (free, made))
        out.append(
            dict(
                place=p['place'],
                work=p['work'],
                substance=p['substance'],
                limit_mg_m3=p['limit_mg_m3'],
                air_needed_m3_h=round(need),
                air_planned_m3_h=round(have),
                in_the_breath_mg_m3=f'{with_:.3g}' if limit else '',
                share_of_limit=f'{with_ / limit:.2g}' if limit else '',
                share_without_hood=f'{without / limit:.2g}' if limit else '',
            )
        )
        if have < need or limit and with_ > limit:
            bad.append(p['place'])
    if total > FAN * REAL:
        bad.append(f'extractor: {total:.0f} of {FAN * REAL:.0f} m3/h')
    with changed(H / 'Papers/fumes.csv') as f:
        w = csv.DictWriter(f, out[0], lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    head = (
        'place',
        'work',
        'substance',
        'limit_mg_m3',
        'air_needed_m3_h',
        'air_planned_m3_h',
        'share_of_limit',
        'share_without_hood',
    )
    T = '\n'.join(
        ['| ' + ' | '.join(h.replace('_', ' ') for h in head) + ' |', '|' + '---|' * len(head)]
        + ['| ' + ' | '.join(str(r[h]) for h in head) + ' |' for r in out]
    )
    AIR = '\n'.join(
        f"| {r['machine']} | {r['holes']} | {r['limit']} | {r['note']} |"
        for r in watches.rows()
        if r['decision'] == 'duct'
    )
    (H / 'Papers/Fumes.md').write_text(
        f"""# Fumes, static, cold storage

Calculated from [inputs/fumes.csv](../inputs/fumes.csv). **Nothing is measured yet.** Test V10 measures the air at every hood and the fume at the solder bench. A competent person signs the result.

{T}

Limits are 8-hour averages from the list of workplace exposure limits of Safe Work Australia, November 2026. Rosin fume is a sensitiser: keep it as low as you can, not just below the limit.

## What to build

1. One shop extractor only for fumes: {FAN} m3/h with a free pipe, about {FAN * REAL:.0f} m3/h with 10 m of 100 to 150 mm hose (assumption). All hoods together need {total:.0f} m3/h.
2. It blows **outside**, at least 3 m from any window or air inlet. Its cloth bag does not stop fumes. If nothing may go outside, it needs a particle filter H13 and active carbon behind it, and the air has to be measured again.
3. As much fresh air has to come in: {total:.0f} m3/h, an opening of about {total / 3600 / 1.5:.2f} m2 at 1.5 m/s, on the other side of the room.
4. Solder bench and glue bench: a plate of 320 x 320 mm with the hose behind it, not more than 120 mm from the work. **Their two gates have only one slide: either the one or the other bench has air**, so nobody solders while somebody glues. A strip of paper at the rim of the hole shows that it pulls. Without the hood the solder bench passes the limit.
5. N09 has a canopy above its mouth, H-Polymer a collar on its rear wall, both drawn in [Units/feeds.pdf](../Units/feeds.pdf). N06 and N18 come later and get a hose of 100 mm to their cover. One gate for each, set once with an air meter to the figures above. The hole in the wall or cover is smaller than the hose, see the table below: it makes the pressure that the switch needs. The job stops when the air is missing. N09 has a flow meter in its pipe instead of a switch, limit 1 m/s. C-Board-production needs no air: it lifts a finished carrier and takes pictures.
6. The second extractor takes chips and dust of saw, mill, lathe and grinding only. Fumes and chips never share a hose. Aluminium and steel dust never share a bag. The hood of H-Stock-saw is drawn in Units/feeds.pdf.
7. Hoses, collars, branch pieces, the hoods of the benches and the plate in the guard: [Frame/extraction.pdf](../Frame/extraction.pdf) with [its list](../Frame/extraction_parts.csv).
8. Isopropyl alcohol: at most 100 ml open, no iron and no heater on the glue bench. Nitrile gloves for resin, paste and alcohol.

## Air switches

One switch of 20 to 200 Pa stands on the rail of each of these machines. A hose of 6 mm goes from its minus side to a hose end M5 in the collar or pipe right behind the wall, cover or hood, on top. The other side stays open to the room. Use the contact that is closed while air flows, so a broken wire stops the job too. The settings are calculated or assumed: measure each one once and write the figure on the switch.

| machine | hole and tap | switch at, Pa | note |
|---|---|---|---|
{AIR}

## Earthed work places

The solder bench and the bench where boards are tested each get a mat of 1000 x 500 mm with a wrist strap. The cord of mat and strap has 1 Mohm in it, for safety of the person. Both cords go to the nearest earth bar of the frame, see Electrical/Cabinets/earth.csv. Check the strap with a meter before each shift: 0.8 to 10 Mohm from the hand to earth. Boards travel in shielding bags or in the metal cassettes of the line.

## Cold storage

Solder paste SAC305: 2 to 10 C in a small fridge that holds nothing else, no food. A thermometer with the lowest and highest value lies in it, read once a day. Take the jar out four hours before use and open it warm. Write the date of opening on it. The data sheet of the paste you buy goes first.
""",
        encoding='utf-8',
        newline='\n',
    )
    print(
        f'fumes: {len(P)} places, {total:.0f} m3/h, worst share of a limit',
        max(float(r['share_of_limit'] or 0) for r in out),
        '| faults',
        bad or 'none',
    )
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
