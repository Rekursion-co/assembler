"""Packs for the two hand stations, Bench and Winding. Their solids come from the study (read only). Run with FreeCAD's Python. Writes Stations/<name>/.
Every part is either made (drawing, hole table) or bought (type, price, how it fits). Prices are estimates for ordinary hobby and workshop parts, seen as a class of part, not quoted.
"""

import FreeCAD, Part  # first, because its start-up removes names that were imported before it
import csv, json, pathlib, re, sys, collections as C

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import drawsolid as D
from money import AUD

H = pathlib.Path(__file__).resolve().parents[1]
A = H.parent
OUT = H / 'Stations'
SRC = dict(
    Bench=(A / 'Bench/Bench.step', A / 'Bench/BOM.csv'),
    Winding=(A / 'Factory/Winding/Winding.step', A / 'Factory/Winding/BOM.csv'),
)
# name in the study -> (what is bought or made instead, AUD each, note). None: part of another line
BUY = {
    'Bench': {
        'socket': ('screw ISO 4762 A2', 0.15, ''),
        'Bearing': ('608-2RS', 2.0, '8 x 22 x 7, as drawn'),
        'Spindle': ('ground shaft 8 h6 x 255', 9.0, 'cut to length here'),
        'Feed': ('threaded rod M6 x 169, 8.8', 3.0, 'one turn is 1 mm of feed'),
        'Guide': ('ground shaft 6 h6 x 160', 6.0, ''),
        'FeedNut': ('brass nut M6', 1.0, 'pressed into the runner'),
        'Retainer': ('shaft collar 6 mm', 2.5, 'slimmer than drawn is fine'),
        'AxialNut': ('thin nut M6', 0.3, ''),
        'MandrelCollar': ('shaft collar 8 mm', 3.0, ''),
        'Thrust split collar': ('split shaft collar 8 mm', 6.0, ''),
        'BrakeFelt': ('wool felt 2 mm, cut here', 2.0, ''),
        'BrakeSpring': ('compression spring 16 x 10, about 0.5 N/mm', 2.0, 'sets the wire tension'),
        'BrakeCollar': ('shaft collar 8 mm', 3.0, ''),
        'Spool': ('wire of the product', 0.0, 'material, not part of the station'),
        'RollerRef': ('acetal roller, turned here', 1.0, ''),
        'LoadBeam': (
            'micro load cell 500 g, 47 x 12 x 6 or shorter',
            15.0,
            'the tower gets two M3 threads at the real spacing: measure the first cell',
        ),
        'Crank pivot': ('shoulder screw 6 x 40, M5', 4.0, ''),
        'Pivot nut': ('nut M4', 0.1, ''),
        'Crank grub': ('set screw M4 x 6', 0.1, ''),
        'Battery Kelvin meter': (
            'hand milliohm meter with four-wire clips, 1 microohm steps',
            70.0,
            'stands on the base against two pins',
        ),
        'Isolated tension reader': ('small display for a load cell, battery', 25.0, 'taught with a 100 g weight'),
        'Witness counter': ('hall switch with counter display, battery', 18.0, 'counts the magnet in the flag wheel'),
        'Optical flag wheel': ('printed here, with one 5 mm magnet', 1.0, ''),
        '21 reference plug': ('dowel 21 h6, ground stock', 12.0, 'measured before use'),
        'OD reference ring': ('turned here and measured', 5.0, ''),
    },
    'Winding': {
        'socket': ('screw ISO 4762 A2', 0.25, ''),
        'Socket': ('screw ISO 4762 A2', 0.25, ''),
        'Indexed linear track with end stops': (
            'two MGN9 rails 500 mm with two carriages each',
            58.0,
            'on a 500 x 64 x 10 plate made here',
        ),
        'Encoder truck': (
            'plate 92 x 64 x 10, spring index plunger, three small switches',
            22.0,
            'pushed by hand to L, R or W18. The plunger locks it, the switches tell the program where it is',
        ),
        'Latching lift': (
            'wedge lift 12 mm, made here, with a 30 mm micro actuator',
            60.0,
            'actuator lies flat in the truck, 82 mm long in 92 mm. It holds its place without power',
        ),
        'Guided ram': ('four 6 mm pins with bronze bushes', 12.0, ''),
        'Shared winding servo': (
            'closed loop 42 mm step motor, 48 mm long, RS485',
            48.0,
            'truck 10, lift 22 and motor 48 fill the 80 mm between rail and driver disc',
        ),
        'Drive pin': ('dowel 5 m6 x 14', 0.4, ''),
        'retained bearing cartridge': ('two 608-2RS in a turned sleeve', 5.0, 'sleeve 32 x 30 mm made here'),
        'spring brake housing': (
            'spring brake: pull solenoid 24 V in a milled housing',
            14.0,
            'spring closes, solenoid opens',
        ),
        'traverse Z': ('small screw slide with 28 mm step motor, 50 mm travel', 38.0, 'inside 30 x 40 x 80 mm'),
        'carriage': (None, 0.0, 'comes with the slide'),
        'load cell and lead capture': (
            'micro load cell 500 g with amplifier, and a pull solenoid',
            26.0,
            'solenoid opens the clip, a spring holds the wire',
        ),
        'jaw reaction': ('steel angle, made here', 1.0, ''),
        'reel brake': ('felt disc, spring, set collar', 6.0, 'same parts as on Bench'),
        'reel collar': ('shaft collar 10 mm', 3.0, ''),
    },
}
EXTRA = {
    'Winding': [
        ('step drivers for three slides on one board', 24.0, 'driven by the machine rail'),
        ('rail with one input/output module, 24 V fuse and plug', 75.0, 'joins the RS485 line'),
        ('clear cover with a switch', 45.0, 'covers the turning parts, winding only starts when it is shut'),
        ('ceramic wire guide, bought eyelet', 0.0, 'see Eye'),
    ],
    'Bench': [('box for pins, rings and formers', 10.0, '')],
}
FIX = {
    'Eye': 'ready-made ceramic eyelet 4 mm in a printed block, 2 USD',
    'Stock reel': 'wire of the product, not part of the station',
}
STEPS = {
    'Bench': [
        'Base on a flat table, datum corner to the stops. Four levelling feet',
        'Press bearings 608 into both standards, screw the standards down with the spindle through them, turn by hand, tighten',
        'Feed pillars with feed screw, guide rod, runner and eye block. Take the play out with the two thin nuts',
        'Post, brake, felt, spool, spring and collar',
        'Roller posts and rollers, load cell on its tower, fork and live roller',
        'Hub, two sleeves, two cheeks and collars on the spindle. Crank and knob',
        'Dial, flag wheel, counter, tension display and milliohm meter',
        'Teach the tension display with a 100 g weight. Feed 10 turns forth and back and note the play. Turn 20 times and compare the counter',
    ],
    'Winding': [
        'Base on the stand, levelled to 0.1 mm per metre. Six posts',
        'Rail plate with both rails, truck, index plunger. Slide to L, R and W18: the plunger must drop in each time',
        'Wedge lift and motor on the truck. Lift 12 mm by hand screw, no rubbing',
        'Bearing sleeves with spindles into the deck from below, brake disc, former lock and face receiver',
        'Deck on the posts, 12 screws. Move the truck to each place and lift: both pins must enter the receiver by 8 mm',
        'Brakes, slides with eye, load cells and wire clips, reels with felt brakes',
        'Wiring, cover switch, stop chain',
        'Dry run without wire: every recipe once at 5 rpm. Then pull the wire with a spring balance and set each felt brake',
        'Wind one former of each recipe, measure resistance and size, compare with the recipe',
    ],
}
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig')))


def main():
    from matplotlib.backends.backend_pdf import PdfPages

    tot = {}
    bad = []
    for st, (step, bom) in SRC.items():
        S = Part.read(str(step)).Solids
        R = rd(bom)
        d = OUT / st
        d.mkdir(parents=True, exist_ok=True)
        assert len(S) == len(R), (len(S), len(R))
        made = []
        bought = C.OrderedDict()
        ht = []
        for s, r in zip(S, R):
            b = s.BoundBox
            got = sorted((b.XLength, b.YLength, b.ZLength))
            want = sorted(float(r[k]) for k in 'wdh')
            if any(abs(x - y) > 0.02 for x, y in zip(got, want)):
                bad.append((st, r['name'], 'solid and list differ', got, want))
            n = re.sub('^(L|R|W18) (?!Hub|Cheek)', '', r['name'])
            if r['source'] == 'purchased' or 'socket' in r['name']:
                hit = next((v for k, v in sorted(BUY[st].items(), key=lambda q: -len(q[0])) if k in n), None)
                if not hit:
                    bad.append((st, r['name'], 'nothing chosen'))
                    continue
                if hit[0]:
                    t = hit[0] + (' ' + re.search(r'M\d(?: x \d+)?', r['name'])[0] if 'ocket' in r['name'] else '')
                    q = bought.setdefault(
                        t,
                        dict(
                            part=t,
                            quantity=0,
                            each_USD=round(hit[1] * AUD, 2),
                            ids=[],
                            note=hit[2],
                            drawn=f'{b.XLength:.4g}x{b.YLength:.4g}x{b.ZLength:.4g}',
                        ),
                    )
                    q['quantity'] += 1
                    q['ids'].append(r['id'])
            else:
                made.append((r, s, n))
        for t, p, w in EXTRA[st]:
            if p:
                bought[t] = dict(part=t, quantity=1, each_USD=round(p * AUD, 2), ids=[], note=w, drawn='')
        groups = C.OrderedDict()  # equal parts share a drawing
        for r, s, n in made:
            b = s.BoundBox
            key = (n, r['material'], *(round(v, 1) for v in (b.XLength, b.YLength, b.ZLength)), round(s.Volume / 10))
            groups.setdefault(key, []).append((r, s))
        rows = []
        with PdfPages(str(d / 'drawings.pdf')) as pdf:
            for i, (k, v) in enumerate(groups.items(), 1):
                r, s = v[0]
                b = s.BoundBox
                hs = D.holes(s)
                kg = float(r['mass_g']) / 1000
                if not s.isValid():
                    bad.append((st, r['name'], 'solid not valid'))
                hs = [
                    (
                        *h,
                        (
                            'thread M6 x 14'
                            if st == 'Winding' and k[0] == 'Bridge post' and abs(h[4] - 6) < 0.1
                            else (
                                'thread M4'
                                if st == 'Bench' and h[4] == 4 and k[0] != 'RollPost' and not h[6]
                                else 'thread M3' if st == 'Bench' and h[4] == 3 and not h[6] else ''
                            )
                        ),
                    )
                    for h in hs
                ]
                rows.append(
                    dict(
                        no=i,
                        name=k[0],
                        quantity=len(v),
                        ids=' '.join(x['id'] for x, _ in v),
                        material=k[1],
                        size=f'{b.XLength:.4g}x{b.YLength:.4g}x{b.ZLength:.4g}',
                        kg_each=round(kg, 4),
                        holes=len(hs),
                        note=FIX.get(k[0], ''),
                    )
                )
                ht += [
                    dict(
                        part=i,
                        from_=h[0],
                        x=h[1],
                        y=h[2],
                        z=h[3],
                        dia=h[4],
                        deep='through' if h[6] else h[5],
                        note=h[7],
                    )
                    for h in hs
                ]
                D.sheet(
                    pdf, s, f'{st} {i}: {k[0]}', [f'{len(v)} off, {k[1]}, {kg * 1000:.0f} g', FIX.get(k[0], '')], hs
                )
                s2 = s.copy()
                s2.translate(FreeCAD.Vector(-b.XMin, -b.YMin, -b.ZMin))
                s2.exportStep(str(d / f'{i:02d}_{re.sub("[^A-Za-z0-9]+", "_", k[0])}.step'))

        def save(n, Q):
            with open(d / n, 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, Q[0], lineterminator='\n')
                w.writeheader()
                w.writerows(Q)

        save('parts.csv', rows)
        save('holes.csv', ht or [dict(part='')])
        B = [dict(q, ids=' '.join(q['ids'])) for q in bought.values()]
        save('purchased.csv', B)
        save('sequence.csv', [dict(step=i, what=t) for i, t in enumerate(STEPS[st], 1)])
        cost = sum(q['quantity'] * q['each_USD'] for q in B)
        tot[st] = dict(
            bought_USD=round(cost, 2),
            aluminium_kg=round(sum(r['kg_each'] * r['quantity'] for r in rows if r['material'] == 'aluminium'), 2),
            steel_kg=round(sum(r['kg_each'] * r['quantity'] for r in rows if r['material'] == 'steel'), 2),
            drawings=len(rows),
            made=len(made),
        )
        (d / 'README.md').write_text(
            f"# {st} station\n\nHand station from the study, detailed for making. {len(made)} made parts on {len(rows)} [drawings](drawings.pdf), bought parts for about US${cost:.0f}. **Nothing has been built.**\n\n[Made parts](parts.csv) · [Holes](holes.csv) · [Bought parts](purchased.csv) · [Assembly order](sequence.csv)\n\n## Assembly\n\n"
            + '\n'.join(f'{i}. {t}' for i, t in enumerate(STEPS[st], 1))
            + '\n\n## Try first\n\n'
            + (
                '- Buy the load cell and the milliohm meter first, then drill their holes to the real parts.\n- The study asks for 1 % on resistance: compare the meter with a known resistor before use.\n'
                if st == 'Bench'
                else '- The stand must carry 30 kg. The study asks for a rated stand: use one of the shop tables.\n- The truck is pushed by hand between the three places. The study drew it with its own drive, which saves about 10 s per lot.\n- The study plans with 5 rpm and pauses, so the small motor has a wide margin.\n'
            ),
            encoding='utf-8',
        )
    (OUT / 'stations.json').write_text(json.dumps(tot, indent=1))
    print(tot, '| wrong', len(bad))
    [print('  ', *q) for q in bad[:15]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
