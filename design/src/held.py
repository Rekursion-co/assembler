"""Is every single part held? Goes from part to part over the joints that really exist (screws, welds, glue of joints.csv, the screws of the brackets, of the small slides and of the units)
and lists every part that is not connected to the sole plate, or, if it moves, to a rail, a carriage, a slider or a shaft. A joint with a drawn drive that a real stage has replaced does not count.
Exit code 1 if a part is loose. python held.py [-v] [machine ...]"""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8'))) if (H / p).exists() else []
import bodies, slidein

SOFT = {'contact land', 'plain slide', 'work rests here', 'workpiece', 'rests', 'moving contact'}
# looked at one by one: these are held in a way that no screw list shows
WHY = {
    'clamped or glued in the spindle, see Units/': [
        ('H-Mill-drill', 'Drill'),
        ('H-Stock-saw', 'Slitting blade'),
        ('N08', 'vacuum tip'),
        ('N11', 'vacuum seal'),
        ('E-Metrology', 'traction ring'),
    ],
    'bought with the nutrunner, its spring holds them': [
        ('A-Service-holder', f'{a}{s}') for a in ('M4 captive head', 'floating bit') for s in ('-1', '1')
    ],
    'spring clip, snaps into the groove of the bobbin': [('E-Winder', 'Lead keeper')],
    'shoes of a spring chuck or a cone, kept in by their guide': [
        ('H-Finger-jig', 'shoe-1'),
        ('H-Finger-jig', 'shoe1'),
        ('H-Turning', 'Split shoe -1'),
        ('H-Turning', 'Split shoe 1'),
    ],
    'welded to the hub of the folding drive, see Units/H-Form-press_R4': [
        ('H-Form-press', 'Folding leaf'),
        ('H-Form-press', 'Cheek'),
    ],
    'two M4 screws into the new stem, same holes, see Slides/own': [
        ('H-Polymer', 'flux clamp-1'),
        ('H-Polymer', 'flux clamp1'),
    ],
    'hangs on the steel tape of the hoist, runs in the frame': [
        ('H-Polymer', 'shutter'),
        ('H-Polymer', 'Shutter tape clamp'),
        ('H-Polymer', 'middle'),
    ],
    'spring bolt in its guide, pushed by the solenoid': [
        ('N02', 'Plunger'),
        ('N02', 'Latch arm'),
        ('N02', 'Keeper tongue'),
    ],
    'the loose tray of the machine and its sprung rims': [
        ('N04', n)
        for n in (
            'insert',
            'keeper',
            'datum-70',
            'datum70',
            'short datum',
            'long lip',
            'long shoe',
            'short lip',
            'short shoe',
        )
    ],
    'two M4x12 from below, see Units/N08_F6': [('N08', 'column-1-215')],
    'own thread in the platen, see Units/N03_cups': [('N03', f'cup{a}{b}') for a in ('-1', '1') for b in ('-1', '1')],
    'rubber, glued to the bars of the gripper, see Slides/own': [
        ('N07', f'finger({a}, {b})') for a in (-1, 1) for b in (-1, 1)
    ],
    'runs on the two lifting screws, turned by hand': [
        ('N12', n) for n in ('Lever', 'Input', 'Grip', 'Link', 'LNutSleeve', 'LForcePad', 'RNutSleeve', 'RForcePad')
    ],
    'leaves of the screen, hooked into each other, run in the folded guides': [
        ('N17', f'{a} leaf {i}') for a in ('outer', 'inner') for i in range(5)
    ],
    'rubber shoe, glued under the block of the label head': [('N19', 'Vacuum shoe')],
    'clamped in its holder, see Units/H-Turning_holder': [('H-Turning', 'Parting insert')],
    'two M2.5 through the plain block of Slides/own_N17_Z4': [('N17', 'Intermediate lift shoe')],
    'its printed holder is glued with epoxy to the side of the right rail bar, see Units/E-Conversion_Y1': [
        ('E-Conversion', 'Limit-1'),
        ('E-Conversion', 'Limit1'),
    ],
    'welded on the belt by its supplier': [('N20', f'Cleat{s}{i}') for s in ('-1', '1') for i in range(3)],
}
KNOWN = {k: w for w, L_ in WHY.items() for k in L_}
# bought guides, cups and gears on the hole pattern of the maker (feeds.bolted): machine, bought part, made part, word in the text of the holes. '' = holes marked from the delivered part, or glue: see slidein.DROP
BOLTED = [
    ('N01', r'Floor rail', r'Sole plate|Rail bar', 'floor rail'),
    ('N01', r'rail shoe', r'truck body', 'carriage of the floor rail'),
    ('N01', r'Mast rail', r'mast', 'mast rail'),
    ('N01', r'Lift carriages', r'guided catch', 'lift carriage'),
    ('N01', r'Jaw rail', r'crosshead', 'jaw rail'),
    ('N01', r'Jaw carriage', r'Jaw arm foot', 'jaw carriage'),
    ('N01', r'Lift worm gearbox', r'Gearbox pad', 'worm gearbox'),
    ('N01', r'Lift worm gearbox', r'Lift motor adapter', 'flange of the gearbox'),
    ('N01', r'braked servo', r'Lift motor adapter', 'motor'),
    ('N01', r'travel servo', r'truck body', ''),
    ('N01', r'Second lift brake', r'Bearing cheek-1 inner', ''),
    ('N05', r'Feed carriage', r'Feed slide', 'feed carriage'),
    ('N05', r'Feed rail', r'Feed ram', 'feed rail'),
    ('N05', r'Feed rack', r'Feed ram', 'feed rack'),
    ('N05', r'Feed servo', r'Feed motor plate', ''),
    ('A-Regrip-cradle', r'Hook rail', r'Hook beam', 'hook rail'),
    ('A-Regrip-cradle', r'Hook carriage', r'hook-?1$', 'hook carriage'),
    ('H-Datum-fixture', r'Cup', r'Gripper', 'suction cup'),
    ('H-Form-press', r'Cup', r'Vacuum platen', 'suction cup'),
    ('N13', r'Cup', r'Vacuum beam', 'suction cup'),
    ('N14', r'cup', r'plenum', 'suction cup'),
    ('E-Distribution', r'Spring \d', r'Die', 'spring pin'),
    ('E-Storage', r'Yoke', r'Z carriage', 'yoke'),
    ('E-Linear', r'N42', r'back iron|pole', ''),
    ('E-Linear', r'pole', r'N42', ''),
    ('N17', r'Cup', r'Vacuum manifold', ''),
]


def main(only=()):
    S = json.loads((H / 'data/source.json').read_text())
    G = bodies.replaced()
    FX = rd('Stages/fixings.csv')
    GL = rd('Stages/glued.csv')
    AD = rd('Stages/adapters.csv')
    HO = rd('Holders/holders.csv')
    WE = rd('data/welds.csv')
    one = json.loads((H / 'Stages/one_piece.json').read_text())
    PL = json.loads((H / 'Slides/plan.json').read_text())
    OW = json.loads((H / 'Slides/own.json').read_text())
    bad = []
    n = 0
    far = {(r['machine'], r['item']) for r in rd('Parts/choice.csv') if r['how'] == 'remote'}
    own_h = rd('Slides/own_holes.csv')
    uh = rd('Units/units_holes.csv') + rd('Units/feeds_holes.csv')
    old = rd('inputs/oldholes.csv')
    U = slidein.units()
    for m, q in S.items():
        if only and m not in only:
            continue
        up = {}

        def f(x):
            up.setdefault(x, x)
            while up[x] != x:
                up[x] = up[up[x]]
                x = up[x]
            return x

        def tie(a, b):
            up[f(a)] = f(b)

        P = {p['id']: p for p in q['parts']}
        gone = set(G.get(m, ()))
        name = C.defaultdict(list)
        [name[p['name']].append(p['id']) for p in q['parts'] if p['id'] not in gone]
        bare = slidein.bare
        soft = C.defaultdict(list)
        anchor = set()
        held = set()
        held = set()
        sl = {e['item'] for e in PL if e['machine'] == m}
        ow = {r for e in OW if e['machine'] == m for r in e['replaces']}
        away = {p['id'] for p in q['parts'] if p['name'] in sl | ow or bare(p['name']) in sl | ow}

        def node(t, near=None):  # name in the bracket lists -> nodes
            t = str(t)
            out = []
            w = re.search(r' with (J\d+)$', t)
            if w:
                out.append(w[1])
                t = t[: w.start()]
            for x in t.split('+'):
                out += [f'p{i}' for i in name[x]] if x in name else [f'S {x}'] if x in sl else [x]
            return out

        units = {
            f"{e['name']} {b['name']}": f"U {e['name']} {b['group']}"
            for e in U
            if e['machine'] == m
            for b in e['boxes']
        }
        for j in rd(f'Machines/{m}/joints.csv'):
            a, b = j['part_a'], j['part_b']
            if a in gone | away or b in gone | away or a not in P or b not in P:
                continue
            if j['type'] in SOFT:
                soft[a].append((j['name_b'], j['type']))
                soft[b].append((j['name_a'], j['type']))
                continue
            if P[a]['group'] == P[b]['group'] or j['type'] in (
                'ball bearing',
                'shaft fit',
                'screw',
                'probe seat',
            ):  # jointmove.py proves that no screw joins two parts that move against each other
                tie('p' + a, 'p' + b)
            else:
                soft[a].append((j['name_b'], j['type']))
                soft[b].append((j['name_a'], j['type']))
        for r in [r for r in FX if r['machine'] == m]:
            for a in node(r['clear_part']):
                for b in node(r['thread_part']):
                    tie(units.get(a, a), units.get(b, b))
            for x in (r['clear_part'], r['thread_part']):
                if re.match(
                    r'(carriage|nut|unit|rail|rack|fixed block|free block|belt clamp|pulley block|motor|cross shaft|line shaft)\b.* of ',
                    x,
                ):
                    anchor.add(x)
        for r in GL:
            if r['machine'] == m:
                for a in node(r['part_a']):
                    for b in node(r['part_b']):
                        tie(units.get(a, a), units.get(b, b))
                for x in (r['part_a'], r['part_b']):
                    if ' of ' in x:
                        anchor.add(x)
        for a, b in one:
            tie(a, b)
        for r in rd(f'Machines/{m}/parts.csv'):
            v = r['ids'].split()
            [tie('p' + v[0], 'p' + i) for i in v[1:]]  # one solid part
        for r in WE:  # welded blocks
            if r['machine'] == m:
                tie('p' + r['id_a'], 'p' + r['id_b'])
        for r in AD:  # holes that the part already has, or a carriage straight on it
            if r['machine'] == m and r['joint'] in ('planned holes', 'bolts straight on') and r['to']:
                a = r['no'] or f"{'carriage' if r['role'] == 'carriage' else r['role']} of {r['item']}"
                for b in node(r['to']):
                    tie(a, b)
                anchor.add(f"carriage of {r['item']}")
        for i, r in enumerate(HO):  # printed or milled holder between a bought item and its host
            if r['machine'] == m:
                a = [x for x in name.get(r['item'], [])] or [
                    p['id'] for p in q['parts'] if bare(p['name']) == bare(r['item']) and p['id'] not in gone
                ]
                for x in a:
                    tie(f'p{x}', 'HOLD ' + r['item'])
                if r['holder'] != 'in' or r['screws'] not in ('', '0'):
                    held.add('HOLD ' + r['item'])
        for e in PL:
            if e['machine'] != m:
                continue
            anchor.add(f"S {e['item']}")
            for x in e.get('fix', []):
                [tie(f"S {e['item']}", f'p{i}') for i in name.get(x['to'], [])]
                x['to'].startswith('J') and tie(f"S {e['item']}", x['to'])
            for s in e['sliders']:
                k = f"S {e['item']} {s['group']}"
                anchor.add(k)
                for x in s.get('screws', []):
                    [tie(k, f'p{i}') for i in name.get(x['to'], [])]
                if not s.get('screws'):
                    [
                        tie(k, 'p' + p['id'])
                        for p in q['parts']
                        if p['group'] == s['group'] and s['kind'] == 'direct' and p['id'] not in gone
                    ]
        for h, tag in (
            [(h, 'O') for h in own_h if h['machine'] == m]
            + [(h, 'H') for h in uh if h['machine'] == m]
            + [(h, 'H') for h in old if h['machine'] == m and h['unit']]
        ):
            for i in name.get(h['part'], []):
                k = f"{tag} {m} {P[i]['group']}"
                tie(k, f'p{i}') if tag == 'O' else None
                anchor.add(k)
            if tag == 'H':
                un = {e['name'] for e in U if e['machine'] == m}
                c = [e for e in U if e['machine'] == m]
                q_ = [float(h[c_]) for c_ in 'xyz']
                ends = [
                    [v + (e_ * float(h['depth']) if c_ == h['axis'] else 0) for c_, v in zip('xyz', q_)]
                    for e_ in (-1, 0, 1)
                ]
                dist = lambda b: min(
                    sum(max(b['box'][0][i] - e_[i], e_[i] - b['box'][1][i], 0.0) ** 2 for i in range(3)) for e_ in ends
                )
                L = sorted((dist(b), e['name'], b['group']) for e in c for b in e['boxes'])
                for i in name.get(h['part'], []):
                    g = P[i]['group']
                    o = next((v for v in L if v[2] == g and v[0] < 400), None)
                    if o:
                        tie(f'p{i}', f'U {o[1]} {o[2]}')
        for e in U:
            if e['machine'] == m:
                for b in e['boxes']:
                    anchor.add(f"U {e['name']} {b['group']}")
        gap = lambda a, b: max(
            abs(a['centre'][k] - b['centre'][k]) - (a['size'][k] + b['size'][k]) / 2 for k in range(3)
        )
        for m_, a_, b_, word in BOLTED:
            if m_ != m:
                continue
            for p in q['parts']:
                if not re.match(a_, p['name']) or p['id'] in gone:
                    continue
                for o in q['parts']:
                    if (
                        o is not p
                        and re.match(b_, o['name'])
                        and o['id'] not in gone
                        and gap(p, o) < 0.6
                        and (
                            not word
                            or any(h['machine'] == m and h['part'] == o['name'] and word in h['what'] for h in uh)
                        )
                    ):
                        tie('p' + p['id'], 'p' + o['id'])
                if re.search('rail|carriage|shoe', p['name'], re.I):
                    anchor.add('p' + p['id'])
        for (
            r
        ) in (
            HO
        ):  # a sensor in a holder that is glued to its host: the host is the part of the same group that it touches
            if r['machine'] == m and r['holder'] == 'in' and r['screws'] in ('', '0'):
                for i in name.get(r['item'], []):
                    [
                        tie(f'p{i}', 'p' + o['id'])
                        for o in q['parts']
                        if o['group'] == P[i]['group']
                        and o['id'] != i
                        and o['id'] not in gone
                        and gap(P[i], o) < 0.6
                        and o['material'] != 'bought'
                    ]
        base = {f('p' + i) for x in ('Sole plate',) for i in name.get(x, [])} | {
            f('p' + p['id'])
            for p in q['parts']
            if re.match(r'(Sole plate|Skid|Foot plate|rail shoe|Floor)', p['name']) and p['group'] == 'fixed'
        }
        good = {f(a) for a in anchor | held}
        base |= {f(a) for a in held}
        L = []
        for p in q['parts']:
            if p['payload'] or p['id'] in gone | away or (m, p['name']) in far:
                continue
            n += 1
            r = f('p' + p['id'])
            ok = r in base if p['group'] == 'fixed' else r in good
            if not ok and (m, p['name']) not in KNOWN:
                L.append((m, p['name'], p['group'], p['material'], r, soft.get(p['id'], [])))
        cl = C.defaultdict(list)
        [cl[v[4]].append(v) for v in L]
        bad += list(cl.values())
    have = C.defaultdict(set)
    L_ = 0  # every rail, unit, carriage and nut of a stage needs a joint of its own
    for r in [*FX, *GL]:
        for k in ('clear_part', 'thread_part', 'part_a', 'part_b'):
            have[r['machine']] |= set(str(r.get(k, '')).split(' with ')[0].split('+'))
    for r in AD:
        if r['joint'] == 'planned holes':
            have[r['machine']].add(f"{r['role']} of {r['item']}")
    for s in json.loads((H / 'data/stages.json').read_text()):
        for b in s['_solids']:
            if (
                b['role'] in ('screw line', 'cover', 'belt loop', 'pinion', 'motor')
                or only
                and s['machine'] not in only
            ):
                continue
            L_ += 1
            k = f"{b['role']} of {s['item']}"
            if k not in have[s['machine']]:
                bad.append([(s['machine'], k, b['group'], 'has no screws', '', [])])
    print(f'{L_} rails, carriages and nuts looked at')
    print(f'{n} parts | loose groups {len(bad)}, with {sum(map(len, bad))} parts')
    [
        print(
            '  ',
            v[0][0],
            '|',
            v[0][2],
            '|',
            ', '.join(x[1] for x in v)[:150],
            '| touches',
            sorted({(a, t) for x in v for a, t in x[5]})[:4],
        )
        for v in bad
    ]
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if main([a for a in sys.argv[1:] if a[0] != '-']) else 0)
