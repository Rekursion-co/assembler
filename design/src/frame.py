"""Finalise the shared frame with the same joint and access rules as the machines. Geometry: Factory/R7/frame.json (859 bodies).
The calculation uses solid bars and goes to data/frame_solid/. lightframe.py and lightparts.py then put the light parts in their place and write the lists in Frame/ that are built.
"""

import sys

sys.dont_write_bytecode = True
from finalise import *

RHO_ = dict(aluminium=2.7e-3, steel=7.85e-3, bought=2.5e-3, acetal=1.41e-3, rubber=1.2e-3, glass=2.5e-3)
PRIMARY = re.compile(
    r'foot|sill|standard|beam|bearer|riser|divider|portal|mast|column|tool span|tunnel|roof|lift|carriage', re.I
)
SECOND = re.compile(r'panel|tie|anchor|strap|rail|plate|keeper', re.I)
LOOSE = set()
WALK_X, WALK_Y, WALK_T, WALK_KG = (
    (44, 848, 1608, 2258, 3548, 4318, 4780),
    ((872, 1498), (1503, 2129)),
    30,
    34.04,
)  # floor of the aisle: panels meet on the middle of the deck beams, and the last one ends 26 mm before the blades of the lift N01. Bars 30 x 5 along x, kg per m2 from the maker's table


def walkway():
    """Nobody could stand in the aisle: it was open between the deck beams. Twelve panels of floor close it, so that people can load the machines."""
    return [
        [
            f'Walkway panel {n + 1}',
            a + 2 * (a > 44),
            y0,
            893,
            b - a - 2 * (a > 44) - 2 * (b < WALK_X[-1]),
            y1 - y0,
            WALK_T,
            'bought',
            'fixed',
            900 + n,
        ]
        for n, (a, b, y0, y1) in enumerate((a, b, *y) for a, b in zip(WALK_X, WALK_X[1:]) for y in WALK_Y)
    ]


def stack(fr):
    """Drawer posts stand on the sole plate of the lock unit below. The study had them 10 mm in the air and too thin to take a screw."""
    nests = [r for r in fr if r[0] == 'Nest spacer']
    out = []
    for r in fr:
        if r[0].startswith('Drawer post'):
            n = next(
                q
                for q in nests
                if q[1] <= r[1] < q[1] + q[4] and q[2] <= r[2] < q[2] + q[5] and abs(q[3] - r[3] - r[6]) < 0.1
            )
            r[1] = n[1] if r[1] < n[1] + n[4] / 2 else n[1] + n[4] - 6
            r[2] = n[2] if r[2] < n[2] + n[5] / 2 else n[2] + n[5] - 6
            r[4] = r[5] = 6
    for i, n in enumerate(nests):
        out.append(
            [
                f'Interface: sole plate of lock unit under nest {i + 1}',
                n[1],
                n[2],
                n[3] - 97 - 10,
                n[4],
                n[5],
                10,
                'aluminium',
                'fixed',
            ]
        )
    return out


def nest(fr, name, x, y, z):
    """Posts, plate and base of one nest are built on the bench and lifted in together."""
    top = [r for r in fr if r[0] == 'Nest spacer']
    h = dict(D=97, N=0, I=107)[name[0]]
    return 'nest%d' % next(
        i
        for i, r in enumerate(top)
        if abs(r[3] - z - h) < 0.1 and r[1] - 0.1 <= x < r[1] + r[4] and r[2] - 0.1 <= y < r[2] + r[5]
    )


def rows(moved=True):
    """The study's frame with this build's changes: resized parts, retired parts, moved straps, drawer posts."""
    fr = json.loads((FAC / 'R7/frame.json').read_text())
    ch = json.loads((HERE / 'inputs/changes.json').read_text())
    shift, ch = ch['frame_moves'], ch['frame']
    for i, r in enumerate(fr):
        if r[0] in shift and r[1] == shift[r[0]]['from_x']:
            r[1] = shift[r[0]]['to_x']
        if r[0] in ch:
            r[3] += ch[r[0]]['z']
            r[6] += ch[r[0]]['h']
        r.append(i)  # the number of the part in the study stays its number here
    gone = set(json.loads((HERE / 'inputs/retired.json').read_text())['frame'])
    fr = [r for r in fr if r[0] not in gone]
    sf = HERE / 'data/straps.json'
    mv = json.loads(sf.read_text())['moved'] if moved and sf.exists() else {}
    fr = [r for r in fr if mv.get(str(r[9]), [0, 0])[1] is not None]
    for r in fr:
        if str(r[9]) in mv:
            r[1] = mv[str(r[9])][1]
            r[4] = mv[str(r[9])][2] if len(mv[str(r[9])]) > 2 else r[4]
    for i, r in enumerate(stack(fr)):
        fr.append(r + [859 + i])
    return fr + walkway()


def source():
    fr = rows()
    (HERE / 'data/frame_source.json').write_text(json.dumps(fr))
    parts = []
    links = []
    force = {}
    for name, x, y, z, a, b, c, mat, mv, i in fr:
        parts.append(
            dict(
                id=str(i),
                name=name,
                material=mat,
                shape='box',
                size=[a, b, c],
                centre=[x + a / 2, y + b / 2, z + c / 2],
                group=(
                    'loose'
                    if name in LOOSE
                    else (
                        nest(fr, name, x, y, z)
                        if name.startswith(('Drawer post', 'Nest spacer', 'Interface'))
                        else 'fixed' if mv == 'fixed' else mv
                    )
                ),
                payload=name in LOOSE,
                product_g=a * b * WALK_KG / 1000 if name.startswith('Walkway') else a * b * c * RHO_.get(mat, 2.5e-3),
            )
        )
    lo = [min(r[k] for r in fr) for k in (1, 2)]
    hi = [max(r[k] + r[k + 3] for r in fr) for k in (1, 2)]
    parts.append(
        dict(
            id='B001',
            name='Floor slab',
            material='steel',
            shape='box',
            size=[hi[0] - lo[0] + 1000, hi[1] - lo[1] + 1000, 150],
            centre=[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, min(r[3] for r in fr) - 75],
            group='fixed',
            product_g=0,
        )
    )

    def cls(n):
        return 800.0 if PRIMARY.search(n) else 60.0 if SECOND.search(n) else 10.0

    P = [Part(p) for p in parts]
    adj = collections.defaultdict(set)

    def add(a, b, k, kind):
        key = f'FRAME-{a.id}-{b.id}'
        links.append(dict(parts=[a.id, b.id], kind=kind, axis=k, key=key))
        force[key] = min(cls(a.name), cls(b.name)) if b.id != 'B001' else 800.0
        adj[a.id].add(b.id)
        adj[b.id].add(a.id)

    for a, b in itertools.combinations(P, 2):
        if a.payload != b.payload:
            continue
        g = [max(a.lo[k], b.lo[k]) - min(a.hi[k], b.hi[k]) for k in range(3)]
        m = max(g)
        if -0.05 <= m <= 0.5 and sorted(g)[1] < -1:
            add(a, b, g.index(m), 'base flange' if b.id == 'B001' else 'rebated flange')

    # groups that touch nothing fixed get one link to the nearest structure
    def comp():
        seen = {}
        for p in P:
            if p.id in seen:
                continue
            st = [p.id]
            seen[p.id] = p.id
            while st:
                u = st.pop()
                for w in adj[u]:
                    if w not in seen:
                        seen[w] = p.id
                        st.append(w)
        return seen

    loose = 0
    while True:
        c = comp()
        root = c['B001']
        G = collections.defaultdict(list)
        for i, r in c.items():
            G[r].append(i)
        G = {k: v for k, v in G.items() if not all(q.payload for q in P if q.id in v)}
        if len(G) == 1:
            break
        byid = {p.id: p for p in P}
        best = None
        r = min((r for r in G if r != root), key=lambda r: (len(G[r]), r))
        for i in G[r]:
            a = byid[i]
            for b in P:
                if b.payload or a.payload:
                    continue
                if c[b.id] == r or b.id == 'B001':
                    continue
                g = [max(a.lo[k], b.lo[k]) - min(a.hi[k], b.hi[k]) for k in range(3)]
                d = math.sqrt(sum(max(0, v) ** 2 for v in g))
                if best is None or d < best[0]:
                    best = (d, a, b, g.index(max(g)))
        loose += 1
        add(best[1], best[2], best[3], 'clamp')
        gaps.append((round(best[0], 1), best[1].name, best[2].name, len(G[r])))
    return dict(parts=parts, links=links), force, loose


gaps = []
if __name__ == '__main__':
    import time

    t = t0 = time.time()
    src, force, loose = source()
    print(
        'bodies',
        len(src['parts']),
        'links',
        len(src['links']),
        'groups tied in',
        loose,
        collections.Counter(gaps).most_common(12),
        round(time.time() - t, 1),
        's',
        flush=True,
    )
    import threading, os

    (
        threading.Timer(560, lambda: (print('time limit', flush=True), os._exit(3))).start()
        if '--limit' in sys.argv
        else None
    )
    r = solve(('FRAME', src, force, {}))
    P = r['parts']
    lost = [(P[j['a']].name, P[j['b']].name, j['load']) for j in r['joints'] if 'joint' not in j]
    assert not lost, lost[:12]
    # structural joints: glue and merging are not accepted on the frame unless the parts are one small machined piece
    par = {i: i for i in P}

    def f(i):
        while par[i] != i:
            i = par[i]
        return i

    keep = [j for j in r['joints'] if j['joint']['type'] not in ('bond', 'one piece', 'contact land')]
    for j in keep:
        par[f(j['a'])] = f(j['b'])
    need = set()  # a part is never placed without at least one real fixing
    for t in r['steps']:
        weak = [j for j, q in t[4] if j['joint']['type'] in ('bond', 'one piece')]
        if t[4] and len(weak) == len(t[4]):
            need.add(max(weak, key=lambda j: (j['load'], j['key']))['key'])
    for j in sorted(
        (j for j in r['joints'] if j['joint']['type'] in ('bond', 'one piece')), key=lambda j: (-j['load'], j['key'])
    ):
        a, b = P[j['a']], P[j['b']]
        ground = 'B001' in (a.id, b.id)
        span = max(j['span'])
        if f(a.id) == f(b.id) and not ground and j['key'] not in need:
            j['joint'] = dict(type='contact land', n=0)
            continue
        par[f(a.id)] = f(b.id)
        if ground:
            j['joint'] = dict(
                type='floor anchor',
                n=2,
                SF=round(2 * 8000 / j['load'], 1),
                fit='2x M12 x 110 wedge anchor through the foot, C25 slab',
            )
        elif a.mat == b.mat == 'steel':
            j['joint'] = dict(
                type='fillet weld',
                n=0,
                SF=round(2.1 * 2 * span * 110 / j['load'], 1),
                fit=f'3 mm fillet both sides, {span:.0f} mm',
            )
        elif max(max(a.size), max(b.size)) < 150 or min(a.kg, b.kg) < 0.1:
            j['joint'] = (
                dict(type='one piece', n=0, SF=99)
                if a.mat == b.mat
                else dict(
                    type='bond',
                    n=0,
                    SF=round(min(BOND[a.mat], BOND[b.mat]) * j['span'][0] * j['span'][1] / j['load'], 1),
                )
            )
        else:
            M_, As = (5, 14.2) if j['load'] < 600 else (6, 20.1)
            each = MU * 0.6 * 450 * As
            q = max(2, math.ceil(2 * j['load'] / each))
            L_ = max(60, min(span, 40 * q))
            assert L_ >= 3 * M_ * q, 'splice too short'
            j['joint'] = dict(
                type='splice plate',
                n=2 * q,
                M=M_,
                L=12,
                Fv=round(0.6 * 450 * As),
                SF=round(q * each / j['load'], 1),
                fit=f'steel plate {L_:.0f}x80x4 under both edges, {q}x M{M_} each side, match drilled',
            )
    for j in r['joints']:
        if j['joint']['type'] == 'screw' and 'B001' in (j['a'], j['b']):
            q = j['joint']
            q['type'] = 'floor anchor'
            q['n'] = min(4, max(2, q['n']))
            q['fit'] = f"{q['n']}x M10 x 90 wedge anchor, C25 slab"
            q['SF'] = round(q['n'] * 6000 / j['load'], 1)
            for k in ('M', 'L', 'style', 'dowel', 'Fv'):
                q.pop(k, None)
            for i in (j['a'], j['b']):
                P[i].holes = [h for h in P[i].holes if h['key'] != j['key']]
            top = P[j['a'] if j['b'] == 'B001' else j['b']]  # foot gets plain anchor holes, set out on site
            top.note.append(f"{q['n']} anchor holes dia 11, drilled on site through the part")
        elif any(
            P[i].name.startswith('Walkway') for i in (j['a'], j['b'])
        ):  # the clip has to sit between two bars, so its hole is set out from the panel as it lies
            assert j['joint']['type'] == 'screw', j['joint']
            q = j['joint']
            q['type'] = 'grating clip'
            q['n'] = 2
            q['fit'] = (
                '2x clip 2400600 with M8 screw, beam drilled and tapped M8 x 16 between two bars once the panel lies in place'
            )
            q['SF'] = round(2 * 1000 / 300, 1)  # assumed 1 kN a clip against a 300 N push along the floor
            for k in ('M', 'L', 'style', 'dowel', 'Fv'):
                q.pop(k, None)
            for i in (j['a'], j['b']):
                P[i].holes = [h for h in P[i].holes if h['key'] != j['key']]
    bad = [(j['key'], j['joint']) for j in r['joints'] if j['joint'].get('SF', 9) < 2]
    assert len({f(i) for i in P if not P[i].payload}) == 1 and not r['open'] and not bad, (
        len({f(i) for i in P if not P[i].payload}),
        len(r['open']),
        bad[:4],
    )
    for t in r['steps']:
        t[4][:] = [(j, j['joint']) for j, _ in t[4] if j['joint']['type'] != 'contact land']
    import release, lightframe, lightparts, lightdraw

    release.DRAW = False
    G_ = json.loads((HERE / 'inputs/retired.json').read_text())[
        'frame'
    ]  # what this build leaves out, one line per body of the study
    with open(HERE / 'data/closed_items.csv', 'w', newline='', encoding='utf-8') as f_:
        w_ = csv.writer(f_, lineterminator='\n')
        w_.writerow(['number_in_study', 'item', 'kind', 'why it is left out'])
        w_.writerows(
            [i, x[0], 'bought, was open' if x[7] == 'bought' else 'made', G_[x[0]]]
            for i, x in enumerate(json.loads((FAC / 'R7/frame.json').read_text()))
            if x[0] in G_
        )
    row = release.make(None, r, HERE / 'data/frame_solid')
    [(HERE / 'data/frame_solid' / n).unlink(missing_ok=True) for n in ('README.md', 'purchased.csv')]
    wrong = lightframe.main()
    lists = lightparts.Lists()
    solid, old = lightparts.joints(lists)
    for p in P.values():  # the parts that stay are drawn with the holes that they really get
        if p.id not in lists.src or lists.id[p.id] in lists.light:
            continue
        p.holes = [h for h in p.holes if h['key'] not in lists.new] + [
            dict(
                p=[h[c] for c in 'xyz'],
                k='xyz'.index(h['axis']),
                s=h['into'],
                d=h['dia'],
                r=h['dia'] / 2,
                depth=h['depth'],
                kind=h['kind'],
            )
            | dict(M=h['M'], style=h['style'], cb=h['cbore'], cbd=h['cbore_depth'], thread=h['thread'], key=h['joint'])
            | dict(through=h['kind'] == 'clearance' or h['depth'] >= p.size['xyz'.index(h['axis'])] - 0.05)
            for h in lists.holes
            if h['part'] == p.id
        ]
    release.DRAW = '--draw' in sys.argv
    release.make(None, r, HERE / 'Frame')
    made = lightparts.write(lists, solid, old)
    faults, *_ = lightparts.check(lists)
    row['kg'] = round(sum(float(x['kg'] or 0) for x in lightparts.rd(HERE / 'Frame/parts.csv')), 2)
    row['screws'] = len(lightparts.rd(HERE / 'Frame/screws.csv'))
    release.wcsv(HERE / 'data/frame.csv', [row])
    wrong = bool(lightdraw.main()) or wrong if release.DRAW else wrong
    print('light parts:', len(lists.light), '| faults in the lists', len(faults), *faults[:12], sep='\n   ')
    print(
        'steps',
        len(r['steps']),
        'open',
        len(r['open']),
        collections.Counter(j['joint']['type'] for j in r['joints']),
        'lowest SF',
        min(j['joint'].get('SF', 99) for j in r['joints']),
        round(time.time() - t0, 1),
        's',
    )
    print(row)
    sys.stdout.flush()
    import os

    os._exit(1 if faults or wrong else 0)
