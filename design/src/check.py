"""Independent check of Build32. Reads only released files and pinned inputs; shares no code with finalise.py or schedule.py.
python -B check.py            verify everything, then prove that seeded faults are caught
"""

import csv, json, hashlib, math, sys, collections as C, pathlib, copy

sys.dont_write_bytecode = True
FRAME = '--machines' not in sys.argv
H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
INPUTS = [
    'R3/keyed.json',
    'R3/final/forces.csv',
    'R3/Handoff/cuts.json',
    'R7/frame.json',
    'R51/parts/jobs.csv',
    'R51/parts/events.csv',
    'R62/route/native.csv.gz',
    'R80/duty.csv',
    'Continuity/graph.csv',
]
FIRM = {
    'screw',
    'bond',
    'one piece',
    'shaft fit',
    'press spigot',
    'threaded stud',
    'pressed shank',
    'threaded body',
    'soldered',
    'clamp bar',
    'clevis pin',
    'keyed shaft end',
    'vendor coupling',
}
CUTS = {
    'shaft fit',
    'press spigot',
    'threaded stud',
    'pressed shank',
    'threaded body',
    'actuator rod',
    'ball bearing',
    'keyed shaft end',
}  # need a machined feature

HANG = {
    'E-Storage': [
        'Reach',
        'Braked screw Z',
        'Z carriage',
        'Yoke',
        'Latching magnet-1',
        'Latching magnet1',
        'Telemetry imager',
    ],
    'N19': ['Label head plate', 'Peel and print cassette', 'Vacuum shoe'],
    'H-Turning': ['Parting insert'],
}  # held by brackets alone: these and no others may be missing in sequence.csv
DROPPED = (
    lambda j: 'drawn in Units/' in j['fit'] or 'moves with it' in j['fit'] or 'not published: mark them' in j['fit']
)  # a drive or a screwed holder has taken the place of this joint
FEAT = {}
opened = set()
CREW = dict(
    people=7, benches=4, cart=6, tray=10, finish=0.5, tumble=0.2, sample=0.3
)  # what the plan promises: seven people, four test benches, six parts to a trolley or ten small ones to a tray, half of the study's hand work on edges, a fifth for small parts that go through the tumbler


def boxes(p, bore):
    s, c = p['size'], p['centre']
    lo = [a - b / 2 for a, b in zip(c, s)]
    hi = [a + b / 2 for a, b in zip(c, s)]
    if p['shape'] != 'ring':
        return [(lo, hi)]
    q = bore / 2 / math.sqrt(2)
    return [
        ([lo[0], lo[1], lo[2]], [c[0] - q, hi[1], hi[2]]),
        ([c[0] + q, lo[1], lo[2]], hi),
        (lo, [hi[0], c[1] - q, hi[2]]),
        ([lo[0], c[1] + q, lo[2]], hi),
    ]


def meet(a, b, e=0.021):
    return all(a[0][i] + e < b[1][i] and b[0][i] + e < a[1][i] for i in range(3))


def by_hand(i, still, B, pairs):
    """One part of an open belt drive on its own: is there a straight way out for it?"""
    for k in range(3):
        for sg in (-1, 1):
            w = [
                (
                    [v - (4000 if z == k and sg < 0 else 0) for z, v in enumerate(lo)],
                    [v + (4000 if z == k and sg > 0 else 0) for z, v in enumerate(hi)],
                )
                for lo, hi in B[i]
            ]
            if not any(meet(a, b) for a in w for q in still if (i, q) not in pairs for b in B[q]):
                return True
    return False


def turned_clear(src, P, B, j, tool, others):
    """Is the driver free as soon as the head with both parts of the joint stands a quarter turned? It has to be free whichever way it turns."""
    spin = src.get('spin', {})
    at = spin.get(P[j['part_a']]['group'])
    if not at or spin.get(P[j['part_b']]['group']) != at or abs(src['angle'][P[j['part_a']]['group']] - 90) > 0.1:
        return False
    ax, c = at
    u, v = [i for i in range(3) if i != ax]
    ways = []
    for s in (1, -1):
        q = [list(tool[0]), list(tool[1])]
        corner = [
            (c[u] - s * (y - c[v]), c[v] + s * (x - c[u]))
            for x in (tool[0][u], tool[1][u])
            for y in (tool[0][v], tool[1][v])
        ]
        for i, w in ((u, 0), (v, 1)):
            q[0][i], q[1][i] = min(k[w] for k in corner), max(k[w] for k in corner)
        ways.append(q)
    return not any(
        meet(t, x) for i in others for t in ([tool] if spin.get(P[i]['group']) == at else ways) for x in B[i]
    )


def machine(m, src, bores, seq, joints, screws, errs):
    P = {p['id']: p for p in src['parts']}
    B = {i: boxes(p, bores.get(m + '_' + i, {}).get('dia', p['size'][0] * 0.6)) for i, p in P.items()}
    work = {i for i, p in P.items() if p.get('payload')}
    where = {}
    J = {j['key']: j for j in joints}
    tools = slid = 0
    for r in seq:
        mv = r['members'].split()
        if r['step'] == '0':
            for i in mv:
                where[i] = 0
            continue
        if not r['route']:
            for i in mv:
                where[i] = r['step']
            continue
        n = int(r['step'])
        keys = [k.split(':')[0] if ':' in k else k for k in r['joints'].split('; ')]
        old = {where.get(i) for i in mv}
        if old != {None} and len(old) != 1 and None in old:
            errs.append((m, n, 'sub-assembly not built before it is fitted'))
            continue
        if len({x for x in old}) > 1:
            errs.append((m, n, 'moving set is not one piece'))
            continue
        partner = [q for k in keys if k in J for q in (J[k]['part_a'], J[k]['part_b']) if q not in mv]
        if not partner:
            errs.append((m, n, 'no joint to what is already built'))
            continue
        if any(q not in where for q in partner):
            errs.append((m, n, 'fitted to a part that is not there yet'))
            continue
        if len({where[q] for q in partner}) > 1:
            errs.append((m, n, 'joins two separate assemblies'))
            continue
        host = where[partner[0]]
        still = [i for i, w in where.items() if w == host and i not in mv]
        # withdraw along the recorded route and look for contact with everything already there
        bx = [b for i in mv for b in B[i]]
        off = [0, 0, 0]
        pairs = {(i, k) for i in mv for k in still if any(meet(a, b) for a in B[i] for b in B[k])}
        for k, sg, d in json.loads(r['route']):
            far = d or 4000
            for i in mv:
                for lo, hi in B[i]:
                    a = [lo[z] + off[z] for z in range(3)]
                    b = [hi[z] + off[z] for z in range(3)]
                    if sg > 0:
                        b[k] += far
                    else:
                        a[k] -= far
                    for q in still:
                        if (i, q) in pairs:
                            continue
                        if any(meet((a, b), x) for x in B[q]):
                            if any('belt' in P[v]['name'].lower() for v in mv) and by_hand(i, still, B, pairs):
                                opened.add((m, P[i]['name']))
                                continue  # an open belt is joined in its clamp last, so its pulleys go in one by one
                            errs.append((m, n, f'{P[i]["name"]} hits {P[q]["name"]}'))
                            break
            off[k] += sg * d
        for i in mv:
            where[i] = host
        # driver access at the moment of fitting
        for k in keys:
            j = J.get(k)
            if not j or j['type'] != 'screw':
                continue
            if sum(h['joint'] == k for h in screws) != int(j['n']):
                errs.append((m, n, 'screw count ' + k))
            if j.get('replaced', '') not in ('', 'yes'):
                continue  # these screws hold a bracket, and the drawn part is not there: undo.py tries their way among the real parts
            for h in screws:
                if h['joint'] != k:
                    continue
                ax = 'xyz'.index(h['axis'])
                s = float(h['driver_side'])
                c = [float(h['x']), float(h['y']), float(h['z'])]
                w = float(h['head_dia']) / 2 + 0.3
                a, b = [v - w for v in c], [v + w for v in c]
                a[ax], b[ax] = (c[ax] + 0.2, c[ax] + 61) if s > 0 else (c[ax] - 61, c[ax] - 0.2)
                tools += 1
                for q in still + mv:
                    if any(meet((a, b), x) for x in B[q]):
                        if q in h['slides'].split():
                            slid += 1
                        elif turned_clear(src, P, B, j, (a, b), still + mv):
                            slid += 1
                            break
                        else:
                            errs.append((m, n, f'driver blocked by {P[q]["name"]} at joint {k}'))
                            break
    for r in seq:  # a pin goes in along its own axis
        if not r['route']:
            continue
        for k in r['joints'].split('; '):
            j = J.get(k.split(':')[0])
            hh = [
                h
                for h in FEAT.get((m, k.split(':')[0]), [])
                if h['kind'] in ('reamed', 'spigot', 'stud', 'bearing bore')
            ]
            if j and hh and 'xyz'[json.loads(r['route'])[0][0]] != hh[0]['axis']:
                errs.append((m, r['step'], 'pin pushed in sideways ' + k))
    fitted = {}
    for r in seq:
        if r['route'] or r['step'] == '0' or 'bench' in r['fit']:
            for i in r['members'].split():
                fitted.setdefault(i, r['step'])
    for j in joints:  # one machined piece cannot arrive in two steps
        if j['type'] == 'one piece' and fitted.get(j['part_a']) != fitted.get(j['part_b']):
            errs.append((m, j['key'], f"{j['name_a']} and {j['name_b']} are one piece but fitted in different steps"))
    # what hangs on a bracket is in brackets.csv: each such part must lead back to a part of the sequence there
    off = {P[i]['name'] for i in P if i not in work and where.get(i) != 0}
    far = C.defaultdict(set)
    have = {P[i]['name'] for i in P if where.get(i) == 0}
    if off:
        for r in rd(H / 'Machines' / m / 'brackets.csv') if (H / 'Machines' / m / 'brackets.csv').exists() else []:
            a, b = ({w for v in r[k].split('+') for w in [v.split(' with ')[0]]} for k in ('part', 'onto'))
            [(far[x].add(y), far[y].add(x)) for x in a for y in b]
        for f in ('units', 'feeds'):
            for e in json.loads((H / f'Units/{f}.json').read_text()):
                if e['machine'] == m:
                    w = [e['name'], *e['replaces'], *e['holes']]
                    [(far[w[0]].add(x), far[x].add(w[0])) for x in w[1:]]
        for k in list(far):  # the pieces of one bought stage hang together
            for t in ('rail of ', 'unit of ', 'carriage of ', 'nut of ', 'fixed block of ', 'free block of '):
                if k.startswith(t):
                    far[k].add(k[len(t) :])
                    far[k[len(t) :]].add(k)
        ok = set(have)
        todo = list(have)
        while todo:
            for y in far[todo.pop()] - ok:
                ok.add(y)
                todo.append(y)
        off = {n for n in off if n not in ok or n not in HANG.get(m, ())}
    if off or not have:
        errs.append((m, 'end', 'parts left off', sorted(off)[:4]))
    return tools, slid


def motion(m, src, joints, holes, errs):
    """Nothing is fastened across a pair of groups that moves against each other, unless a purchased drive or slide is the link. Every fit has its hole."""
    P = {p['id']: p for p in src['parts']}
    rel = src['rel']
    H_ = C.Counter(h['joint'] for h in holes)
    drive = 0
    for j in joints:
        a, b = P.get(j['part_a']), P.get(j['part_b'])
        if not a or not b:
            continue
        mv = a['group'] != b['group'] and rel.get('|'.join(sorted((a['group'], b['group']))), 0)
        if mv and j['type'] in FIRM:
            if 'bought' not in (a['material'], b['material']):
                errs.append(
                    (m, j['key'], f"{j['type']} between {a['name']} and {b['name']}, which move against each other")
                )
            else:
                drive += 1
        if j.get('replaced') == 'yes':  # a real drive stands there on its brackets
            if H_[j['key']]:
                errs.append((m, j['key'], f"a hole for a joint that is gone: {a['name']} + {b['name']}"))
        elif j['type'] in CUTS and not H_[j['key']] and not (a['material'] == b['material'] == 'bought'):
            errs.append((m, j['key'], f"{j['type']} with no hole or spigot: {a['name']} + {b['name']}"))
        if (
            j['type'] == 'plain slide'
            and not DROPPED(j)
            and math.sqrt(
                sum(
                    max(0, abs(a['centre'][i] - b['centre'][i]) - (a['size'][i] + b['size'][i]) / 2) ** 2
                    for i in range(3)
                )
            )
            > 1.6
        ):
            errs.append((m, j['key'], 'slide faces are apart'))
        if a.get('payload') != b.get('payload') and j['type'] in FIRM:
            errs.append((m, j['key'], 'work fastened to the machine'))
    return drive


def faces(m, P, joints, holes, errs, limit=0.35):
    """No joint may stand on a face that the hole of another joint has cut away."""
    import numpy as np

    H_ = C.defaultdict(list)
    n = 0
    N = 24
    mid = (np.arange(N) + 0.5) / N
    for h in holes:
        if h['kind'] in ('spigot', 'stud'):
            continue
        k = 'xyz'.index(h['axis'])
        H_[h['part']].append(
            (
                h['joint'],
                k,
                [float(h[t]) for t in 'xyz'],
                float(h['into']),
                float(h['depth']),
                float(h['dia']) / 2,
                float(h['cbore'] or 0) / 2,
                float(h['cbore_depth'] or 0),
            )
        )
    for j in joints:
        a, b = P.get(j['part_a']), P.get(j['part_b'])
        if (
            j['type'] not in ('one piece', 'bond', 'screw', 'press spigot', 'threaded stud', 'fillet weld')
            or not a
            or not b
            or not (H_[j['part_a']] or H_[j['part_b']])
        ):
            continue
        gap = [abs(a['centre'][i] - b['centre'][i]) - (a['size'][i] + b['size'][i]) / 2 for i in range(3)]
        k = max(range(3), key=lambda i: gap[i])
        if gap[k] < -0.6:
            continue
        s = 1 if b['centre'][k] > a['centre'][k] else -1
        u, v = [i for i in range(3) if i != k]
        lo, hi = (
            [f(a['centre'][i] + z * a['size'][i] / 2, b['centre'][i] + z * b['size'][i] / 2) for i in range(3)]
            for z, f in ((-1, max), (1, min))
        )
        if hi[u] <= lo[u] or hi[v] <= lo[v]:
            continue
        X = [None] * 3
        X[u], X[v] = np.meshgrid(lo[u] + mid * (hi[u] - lo[u]), lo[v] + mid * (hi[v] - lo[v]))
        gone = np.zeros((N, N), bool)
        by = set()
        n += 1
        for p, z in (
            (a, a['centre'][k] + s * (a['size'][k] / 2 - 0.05)),
            (b, b['centre'][k] - s * (b['size'][k] / 2 - 0.05)),
        ):
            X[k] = np.full((N, N), z)
            for key, q, c, into, dep, r, cr, cd in H_[p['id']]:
                if key == j['key'] or any(
                    c[i] + max(r, cr) < lo[i] or c[i] - max(r, cr) > hi[i] for i in (u, v) if i != q
                ):
                    continue
                t = (X[q] - c[q]) * into
                e, f = [i for i in range(3) if i != q]
                R = np.hypot(X[e] - c[e], X[f] - c[f])
                cut = (t >= -0.1) & ((t <= dep + 0.1) & (R < r) | (t <= cd) & (R < cr))
                if cut.any():
                    gone |= cut
                    by.add(key)
        if j['type'] == 'bond' and float(j['SF']) * (1 - gone.mean()) >= 5:
            continue  # enough glue left
        if gone.mean() > (limit if j['type'] != 'bond' else 0):
            errs.append(
                (
                    m,
                    j['key'],
                    f"{j['type']} of {a['name']} and {b['name']}: {gone.mean():.0%} of the face is cut away by {', '.join(sorted(by))}",
                )
            )
    return n


def wiring(m, src, axes, dev, errs):
    """Every device wired once, every motor on its own drive with a cable that reaches, every load on an output that can carry it, cables inside their ratings."""
    from electrical import T as MOD

    n = 0
    d = H / 'Machines' / m
    amp = {
        0.25: 2,
        0.34: 3,
        0.5: 5,
        0.75: 9,
        1.0: 12,
        1.5: 16,
        2.5: 23,
        4: 31,
        6: 40,
        10: 55,
        16: 73,
        25: 95,
        35: 119,
        50: 144,
    }
    DR = {r['drive']: r for r in rd(H / 'Electrical/drives.csv')}
    CAN = lambda k, c: {'DIO8': 0.5 if c > 8 else 0.05, 'RL8': 10.0 if c <= 8 else 0.05, 'RL16': 10.0}.get(
        k
    )  # what one channel can switch or read, A
    for sfx in ([''] if m != 'N02' else ['_A', '_B', '_C', '_D']):
        W, T = rd(d / f'wires{sfx}.csv'), rd(d / f'terminals{sfx}.csv')
        n += len(W)
        seen = set()
        for t in T:
            k, c = t['terminal'], int(t['channel'])
            ch = {i for a_, z in MOD[k][0].values() for i in range(a_, a_ + z)}
            if c not in ch or (t['slot'], c) in seen:
                errs.append((m, 'channel used twice or missing', t['slot'], c))
            seen.add((t['slot'], c))
        own = [w for w in W if w['cable'] != 'motor cable']
        use = C.Counter((w['slot'], int(w['channel'])) for w in own if w['terminal'] not in ('BUS',))
        for k, v in use.items():
            if v > 1:
                errs.append((m, 'two wires on one channel', k))
            if k not in seen:
                errs.append((m, 'wire to a channel that does not exist', k))
        for w in W:
            if w['cable'] == 'motor cable':
                r = DR.get(w['channel'])
                if (
                    not r
                    or r['kit'] != w['terminal']
                    or r['motor_label'] != w['device']
                    or not float(w['length_m']) >= float(r['reach_m'])
                ):
                    errs.append((m, w['wire'], 'no drive for this motor, or its cable is too short'))
                continue
            if float(w['amps']) * 1.25 > amp[float(w['area_mm2'])]:
                errs.append((m, w['wire'], 'cable too thin'))
            if (
                2 * float(w['length_m']) * 0.0195 * float(w['amps']) / float(w['area_mm2'])
                > 0.05 * float(w['volts']) + 0.01
            ):
                errs.append((m, w['wire'], 'voltage drop'))
            lim = (
                20.0 if w['volts'] and float(w['volts']) == 48 else CAN(w['terminal'], int(w['channel']))
            )  # 48 V heaters: the channel switches the coil of a contactor pair, which carries 20 A
            if lim and float(w['amps']) > lim + 1e-9 and not w['device'].startswith('Vacuum valve'):
                errs.append((m, w['wire'], f"{w['device']}: {w['amps']} A on a channel for {lim} A"))
        units = 8 if m == 'N02' else 1
        have = C.Counter(w['part'] for w in W)
        for a in axes:
            if a['type'] in ('passive', 'hand'):
                continue
            k = sum(
                w['device'].split(' ', 1)[-1 if m == 'N02' else 0].startswith(a['axis'])
                and 'end switches' not in w['device']
                for w in W
            )
            if k != int(a['motors']) * units:
                errs.append((m, a['axis'], f"{k} motor cables for {a['motors']} motors"))
        for i, c in dev:
            if not have[i]:
                errs.append((m, i, 'purchased device with no wire: ' + c))
    return n


def strength(m, joints, errs, src=None, screws=()):
    P = {p['id']: p for p in src['parts']} if src else {}
    axis = {h['joint']: 'xyz'.index(h['axis']) for h in screws}
    for j in joints:
        if j['type'] != 'screw':
            continue
        d = float(j['screw'][1:].split('x')[0])
        As = {2: 2.07, 2.5: 3.39, 3: 5.03, 4: 8.78, 5: 14.2, 6: 20.1, 8: 36.6}[d]
        n = int(j['n'])
        Fv = float(j['clamp_N'])
        load = float(j['design_N'])
        if m != 'FRAME' and abs(float(j['torque_Nm']) / (0.2 * Fv * d / 1000) - 1) > 0.06:
            errs.append((m, j['key'], f"{j['torque_Nm']} Nm do not give the clamping force of {Fv:.0f} N"))
        if Fv > 0.6 * 450 * As * 1.001 + 1:
            errs.append((m, j['key'], 'preload above 0.6 of proof'))
        if abs(float(j['torque_Nm'] or 0) / (0.2 * Fv * d / 1000) - 1) > (
            0.06 if m != 'Frame' else 9
        ):  # the frame has rivet nuts and a table of its own
            errs.append(
                (m, j['key'], f"{j['torque_Nm']} Nm does not give the {Fv:.0f} N that the joint is calculated with")
            )
        cap = n * 0.15 * Fv
        if j['dowels']:
            cap = max(cap, 2 * 0.6 * 600 * math.pi * float(j['dowels'][2:]) ** 2 / 4)
        if (
            j['part_a'] in P and j['key'] in axis
        ):  # light plastic parts and static standoffs may bear on the screw shank
            a, b = P[j['part_a']], P[j['part_b']]
            k = axis[j['key']]
            soft = {a.get('material'), b.get('material')} & {'acetal', 'g10', 'pc', 'pcb'}
            shear = 0.3 * 800 * As
            if soft and load <= 60:
                cap = max(cap, n * min(shear, 20 * d * min(a['size'][k], b['size'][k], 2 * d)))
            if 'Drawer post' in a['name'] + b['name']:
                cap = max(cap, n * shear)
        if cap < 2 * load * 0.999:
            errs.append((m, j['key'], f'slip safety {cap / load:.2f}'))
        if load + 0.06 < 5 * float(j['static_N']):
            errs.append((m, j['key'], 'design load below five times static'))


def pairing(m, holes, errs):
    """Every tapped hole has a clearance hole on the same axis, or a purchased flange above it."""
    g = C.defaultdict(list)
    for h in holes:
        g[h['joint'], h['axis'], tuple(round(float(h[a]), 2) for a in 'xyz' if a != h['axis'])].append(h['kind'])
    return sum(sorted(v) == ['clearance', 'tapped'] for v in g.values()), [
        k for k, v in g.items() if v.count('tapped') > 1 or v.count('clearance') > 1
    ]


def schedule(ops, sch, people, graph, info, errs):
    need = C.defaultdict(list)
    of = {}
    for x in ops:
        need[x['job']].append((x['station'], float(x['seconds'])))
        of[x['job']] = x
    dim = lambda x: sorted(float(v) for v in __import__('re').findall(r'[\d.]+', x['stock_mm'])[:3]) or [0, 0, 0]
    cut = {
        x['i']
        for x in rd(F / 'R51/parts/jobs.csv')
        for d in [dim(x)]
        if x['material'] != 'steel' and d[1] > 40 and (d[0] <= 25 or d[0] <= 35 and d[1] > 250)
    }
    got = C.defaultdict(list)
    for x in sch:
        got[x['job']].append((int(x['step']), x['station'], float(x['start_s']), float(x['end_s'])))
    if set(need) - set(got):
        errs.append(('schedule', 'missing jobs', len(set(need) - set(got))))
    short = 0
    last = C.defaultdict(float)
    ev = C.defaultdict(list)
    wip = []
    mach = {x['job']: x['machine'] for x in sch}
    for j, v in got.items():
        v.sort()
        t = 0
        for n, k, a, b in v:
            if a < t - 0.011:
                errs.append(('schedule', j, 'overlapping steps'))
            t = b
            ev[k] += [(a, 1), (b, -1)]
        last[mach[j]] = max(last[mach[j]], t)
        wip += (
            [(v[0][2], 1), (t, -1)]
            if (
                j in info
                and info[j]['route'] not in ('supplier', 'paired channel')
                or j not in info
                and any(q[1][:3] in ('SAW', 'MIL', 'TUR', 'FIN', 'POL', 'BEA', 'WEL') for q in v)
            )
            else []
        )
        if j in need and info[j]['route'] != 'paired channel':
            have = C.Counter()
            want = C.Counter()
            for n, k, a, b in v:
                have[k[:3] if k.startswith('SAW') else k] += b - a
            small = float(of[j]['kg'] or 9) < 1.0
            for k, d in need[j]:
                want[k] += (
                    d / CREW['tray' if small else 'cart']
                    if k == 'TRANSFER'
                    else (
                        d * CREW['tumble' if small else 'finish']
                        if k == 'FINISH'
                        else d * CREW['sample'] if k == 'INSPECT' and of[j]['module'] == 'N02' else d
                    )
                )
            if j in cut:
                want['SAW'] = 0.0  # this plate comes cut to size
            if any(have[k] < d - 0.1 for k, d in want.items()):
                short += 1
    if short:
        errs.append(('schedule', 'jobs shorter than the study cycle times', short))
    # the time of every milling program and of every seam must be in the plan, machine by machine
    at = C.Counter()
    names = sorted({r['module'] for r in rd(H / 'data/machines.csv')}, key=len, reverse=True)
    own = {r['no']: r['machine'] for r in rd(H / 'Holders/holders.csv')}
    many = {r['name']: int(r['number']) for q in ('units', 'feeds') for r in rd(H / f'Units/{q}.csv')}
    prog = C.Counter()
    seam = C.Counter()
    by = {
        r['name']: r['machine']
        for q in ('Units/units', 'Units/feeds', 'Slides/slides', 'Slides/own')
        for r in rd(H / f'{q}.csv')
    }
    for j, v in got.items():
        for n, k, a, b in v:
            at['N02' if mach[j].startswith('N02') else mach[j], k] += b - a
    for r in rd(H / 'Outlines/index.csv'):
        k = r['key'].split('_')[0]
        m = by.get(r['key']) or own.get(k) or next(n for n in names if n + '_' in r['key'])
        prog[m] += float(r['minutes'] or 0) * 60 * many.get(r['key'], 1)
    for r in rd(H / 'data/weld_time.csv'):
        seam[{'FRAME': 'Local-frames', 'GUARD': 'Guard'}.get(r['where'], r['where'])] += float(r['minutes']) * 60
        if r['where'] in names:  # faces and holes after the welding
            prog[r['where']] += (float(r.get('rough_mill_min') or 0) + float(r.get('mill_min') or 0)) * 60
    for m, d in prog.items():
        if at[m, 'MILL'] < d - 1:
            errs.append(
                ('schedule', m, f'milling programs take {d / 3600:.1f} h, the plan has {at[m, "MILL"] / 3600:.1f} h')
            )
    for m, d in seam.items():
        if at[m, 'WELD'] < d - 1:
            errs.append(('schedule', m, f'seams take {d / 3600:.1f} h, the plan has {at[m, "WELD"] / 3600:.1f} h'))
    peak = {}
    for k, v in ev.items():
        n = p = 0
        for t, d in sorted(v):
            n += d
            p = max(p, n)
        peak[k] = p
    cap = dict(
        TRANSFER=1,
        GATE=1,
        SAWB=1,
        SAWP=1,
        MILL=3,
        TURN=1,
        FINISH=1,
        INSPECT=1,
        POLYMER=1,
        REGRIP=1,
        BEAMFIT=1,
        WELD=1,
        REST=300,
    )
    for k, p in peak.items():
        if p > cap[k]:
            errs.append(('schedule', k, f'{p} at once, capacity {cap[k]}'))
    n = p = 0
    if not wip:
        wip = [(0, 0)]
    for t, d in sorted(wip):
        n += d
        p = max(p, n)
    if p > 300:
        errs.append(('schedule', 'floor stock', p))
    A = {x['machine']: x for x in people if x['task'] in ('assemble', 'erect')}
    B_ = {x['machine']: x for x in people if x['task'] == 'test on bench'}
    T = {x['machine']: x for x in people if x['task'] == 'into the line'} | {'Local-frames': A['Local-frames']}
    for s, x in A.items():
        if float(x['start_s']) < last[s] - 0.1:
            errs.append(('people', s, 'assembled before its parts exist'))
        if (
            s in T
            and s != 'Local-frames'
            and float(T[s]['start_s']) < float(x['end_s']) - 0.1
            or s in B_
            and float(B_[s]['start_s']) < float(x['end_s']) - 0.1
        ):
            errs.append(('people', s, 'tested before assembly'))
        if s in B_ and float(T[s]['start_s']) < float(B_[s]['end_s']) - 0.1:
            errs.append(('people', s, 'in the line before its test'))
        if s != 'Local-frames' and s in T and float(T[s]['start_s']) < float(A['Local-frames']['end_s']) - 0.1:
            errs.append(('people', s, 'in the line before the frame stands'))
    for g in graph:
        for q in g['needs'].split():
            if (
                q in T
                and g['module'] not in {x['module'] for x in rd(H / 'data/machines.csv')}
                and float(T[g['station']]['start_s']) < float(T[q]['end_s']) - 0.1
            ):
                errs.append(('people', g['station'], 'tested before ' + q))
    for task, lim, who in (
        ('crew', CREW['people'], dict(erect=2, assemble=1) | {'test on bench': 1, 'into the line': 2}),
        ('test on bench', CREW['benches'], {'test on bench': 1}),
        ('into the line', 2, {'into the line': 1}),
    ):
        till = (
            'person_until_s' if task == 'crew' else 'end_s'
        )  # a person leaves a bench test once their part is done, the bench stays taken
        v = sorted(
            [(round(float(x[till]), 1), -who[x['task']]) for x in people if x['task'] in who]
            + [(round(float(x['start_s']), 1), who[x['task']]) for x in people if x['task'] in who]
        )
        c = mx = 0
        for t, d in v:
            c += d
            mx = max(mx, c)
        if mx > lim:
            errs.append(('people', task, f'{mx} at once'))
    dv = C.Counter(y['machine'] for y in rd(H / 'Parts/choice.csv'))
    mo = {y['module']: int(y['motors']) for y in rd(H / 'data/machines.csv')}
    mod = {g['station']: g['module'] for g in graph}
    for s, x in B_.items():  # but not before: an hour, and nine minutes for each motor and device
        h = 1.0 + 0.15 * mo[mod[s]] + 0.15 * dv[mod[s]]
        if mod[s] != 'N02' and float(x['person_until_s']) - float(x['start_s']) < 0.98 * 3600 * min(
            h, (float(x['end_s']) - float(x['start_s'])) / 3600
        ):
            errs.append(('people', s, 'leaves its test too early'))
    if len(T) != len(graph):
        errs.append(('people', 'stations never commissioned', len(graph) - len(T)))
    return peak, p, max(float(x['end_s']) for x in people) / 86400 + 2


def bought(g, rows, errs):
    """Every bought item has an outcome. A part that stands beside its drawn space meets nothing at rest: not the machine, not a motor, not another such part."""
    import re, itertools
    import bodies, slidein

    BOD = bodies.load(motors=False)
    ms = rd(H / 'data/motor_space.csv')
    have = {(x['machine'], x['item']) for x in rows}
    n = 0
    B = lambda x, k='box': [
        (float(c) - float(s) / 2, float(c) + float(s) / 2) for c, s in zip(x['centre'].split(), x[k].split('x'))
    ]
    hit = lambda a, b, e=0.6: all(p[0] + e < q[1] and q[0] + e < p[1] for p, q in zip(a, b))
    for m, q in g.items():
        for r in rd(H / 'Machines' / m / 'purchased.csv') if m != 'FRAME' else []:
            if r['vendor_part'] in ('', 'OPEN') and r['name'] not in slidein.replaced(m):
                errs.append((m, r['name'], 'bought item without a part'))
        mine = [x for x in rows if x['machine'] == m and x.get('centre')]
        mot = [x for x in ms if x['machine'] == m and x['box']] + [
            dict(item=b['name'], centre=' '.join(map(str, b['centre'])), box='x'.join(map(str, b['size'])))
            for b in BOD.get(m, [])
        ]
        P = [(re.sub(r' wall ?\d', '', p['name']), p) for p in q['parts']]
        n += len(mine)
        away = {
            x['item'] for x in rows if x['machine'] == m and x['how'] in ('same', 'none')
        }  # never fitted as a separate thing
        for x in mine:
            b = B(x)
            for k, p in P:
                if (
                    k != x['item']
                    and k not in away
                    and hit(b, [(c - s / 2, c + s / 2) for c, s in zip(p['centre'], p['size'])])
                ):
                    errs.append((m, x['item'], 'its real part meets ' + p['name']))
            for v in mot:
                if hit(b, B(v)) and v['item'].split(' + ')[0] != x['item']:
                    errs.append((m, x['item'], 'its real part meets the motor of ' + v['item']))
        for x, y in itertools.combinations(mine, 2):
            if hit(B(x), B(y)):
                errs.append((m, x['item'], 'its real part meets that of ' + y['item']))
    for x in rows:  # drawn as large as the maker says, and not with the size of another part
        if x['box'] and re.fullmatch(r'[\d.]+(x[\d.]+){2}', x['body_mm'] or '') and float(x['quantity'] or 1) == 1:
            drawn, real = (sorted(float(v) for v in x[k].split('x')) for k in ('box', 'body_mm'))
            if any(a < b - 0.6 for a, b in zip(drawn, real)):
                errs.append((x['machine'], x['item'], 'is drawn smaller than it is', x['box'], x['body_mm']))
    RANGE = {
        'ILD1220-10': (20, 30),
        'ILD1220-50': (35, 85),
        'HG-C1030-P': (25, 35),
        'HG-C1050-P': (35, 65),
        'HG-C1100-P': (65, 135),
        'MU051MG-SY': (30, 200),
        'PDA-CR30': (25, 35),
        'LED-BAR-28': (0, 100),
        'EX-14A-PN': (2, 25),
    }
    for (
        x
    ) in (
        rows
    ):  # a camera or laser is really at its working distance from what it looks at, along the straight or folded path
        if not x.get('looks') or x['part_number'] in ('IMX335-USB', 'IMX708-M12'):
            continue  # cameras: src/sight.py proves target, picture, sharpness and free sight at every step
        d, tar, want = x['looks'].split('|')
        k = 'xyz'.index(d[1])
        s = 1 if d[0] == '+' else -1
        b = B(x)
        q = g[x['machine']]
        own = next(p for p in q['parts'] if re.sub(r' wall ?\d', '', p['name']) == x['item'])
        mir = re.search(r'Mirror at ([-\d.]+) ([-\d.]+) ([-\d.]+)', x['note'])
        if mir:
            M = [float(v) for v in mir.groups()]
            leg = min(max(M[i] - h, l - M[i]) for i, (l, h) in enumerate(b) if max(M[i] - h, l - M[i]) > 0)
            at = M
        else:
            leg = 0.0
            at = [(l + h) / 2 for l, h in b]
            at[k] = b[k][1] if s > 0 else b[k][0]
        got = []
        for P in q['poses'] or [{}]:
            for t in q['parts']:
                if t['name'] != tar and not (
                    tar == 'the tube in the chuck' and t['payload'] and t['group'] in ('bar', 'work')
                ):
                    continue
                o = [(P.get(t['group']) or [0, 0, 0])[i] - (P.get(own['group']) or [0, 0, 0])[i] for i in range(3)]
                lo = [c - z / 2 + e for c, z, e in zip(t['centre'], t['size'], o)]
                hi = [c + z / 2 + e for c, z, e in zip(t['centre'], t['size'], o)]
                if all(lo[i] - 0.1 <= at[i] <= hi[i] + 0.1 for i in range(3) if i != k):
                    got.append(leg + s * ((lo[k] if s > 0 else hi[k]) - at[k]))
        if tar.startswith('the code'):
            got = [leg + at[2] - 700.0]
        lo_, hi_ = RANGE[x['part_number']]
        if not any(abs(v - float(want)) < 1.6 and lo_ <= v <= hi_ for v in got):
            errs.append((x['machine'], x['item'], f'not at its working distance from {tar}', sorted(got)[:3], want))
    seen = {}  # all checks of a camera must have their target
    for r in rd(H / 'Control/sight.csv'):
        seen.setdefault((r['machine'], r['camera']), set()).add(r['result'])
    for x in rows:
        if x['part_number'] in ('IMX335-USB', 'IMX708-M12') and seen.get((x['machine'], x['item'])) != {
            'in the picture'
        }:
            errs.append((x['machine'], x['item'], 'camera without a proven target, start src/sight.py'))
        if x['how'] in ('in', 'direct', 'beside', 'cup', 'remote') and not (
            x['part_number'] and (x['source_url'] or x['maker'] in ('made here', 'own board'))
        ):
            errs.append((x['machine'], x['item'], 'part without number or source'))
        if x['result'] in ('NO ROOM', 'OPEN', '?') or 'meets' in x['result']:
            errs.append((x['machine'], x['item'], x['result']))
        ch0 = {(y['machine'], y['item']): y['part_number'] for y in rows}
        if x['item'].startswith('Vision computer') and float(x['moved_mm'] or 9e9) > (
            500
            if x['note'].startswith('For ')
            and all(
                ch0.get((x['machine'], i.split('. ')[0])) == 'IMX708-M12'
                for i in x['note'][4:].split('. ')[0].split(', ')
            )
            else 900
        ):
            errs.append((x['machine'], x['item'], f"camera cable run {x['moved_mm']} mm is longer than the cable"))
    return n


def holders(g, S, R, errs):
    """Every made holder in every pose: it may overlap the machine only where the drawn block it replaces already did, holders do not meet each other, no real part and no line of sight is blocked."""
    import re, itertools

    nm = lambda s: re.sub(r' wall ?\d', '', s)
    hit = lambda a, b, e=0.6: all(a[i] + e < b[i + 3] and b[i] + e < a[i + 3] for i in range(3))
    ch = {(x['machine'], x['item']): x for x in rd(H / 'Parts/choice.csv')}
    by = C.defaultdict(list)
    n = 0
    for r in R:
        if r['no'] in S:
            by[r['machine']].append((r, S[r['no']]))
        elif not r['fixing'] and r['result'] != 'part size not published':
            errs.append((r['machine'], r['item'], 'holder without shape or fixing'))
        if r['solid'] != 'clean' and r['no'] in S:
            errs.append((r['machine'], r['item'], 'holder is not one clean solid', r['solid']))
    for m, L in by.items():
        q = g[m]
        poses = q['poses'] or [{}]
        off = lambda P, k: P.get(k) or [0, 0, 0]
        grp = {nm(p['name']): p['group'] for p in q['parts']}
        bod = [
            (
                k[1],
                [float(v) - float(w) / 2 for v, w in zip(x['centre'].split(), x['box'].split('x'))]
                + [float(v) + float(w) / 2 for v, w in zip(x['centre'].split(), x['box'].split('x'))],
            )
            for k, x in ch.items()
            if k[0] == m and x['centre'] and not x['item'].startswith('Vision computer')
        ]
        swap = {
            k[1] for k, x in ch.items() if k[0] == m and x['how'] in ('same', 'none')
        }  # never fitted as a separate thing
        for r, s in L:
            n += 1
            it = r['item']
            dr = [
                [c - z / 2 for c, z in zip(p['centre'], p['size'])]
                + [c + z / 2 for c, z in zip(p['centre'], p['size'])]
                for p in q['parts']
                if nm(p['name']) == it
            ]
            A = [
                a
                for a in s['add']
                if not any(all(a[i] >= d[i] - 0.05 and a[i + 3] <= d[i + 3] + 0.05 for i in range(3)) for d in dr)
            ]
            rel = (
                {
                    k: {tuple(round(u - v, 3) for u, v in zip(off(P, k), off(P, grp[it]))) for P in poses}
                    for k in {p['group'] for p in q['parts']}
                }
                if A
                else {}
            )
            for p in q['parts'] if A else []:
                if nm(p['name']) == it or nm(p['name']) in swap:
                    continue
                for e in rel[p['group']]:
                    b = [c - z / 2 + d for c, z, d in zip(p['centre'], p['size'], e)] + [
                        c + z / 2 + d for c, z, d in zip(p['centre'], p['size'], e)
                    ]
                    for a in A:
                        if hit(a, b) and not any(hit(d, b) for d in dr):
                            errs.append((m, it, 'holder meets ' + p['name']))
            for k, b in bod:
                if (
                    k != it
                    and k in grp
                    and grp[k] == grp[it]
                    and any(hit(a, b) for a in s['add'])
                    and not any(
                        all(b[i] >= c[i] - 0.7 and b[i + 3] <= c[i + 3] + 0.7 for i in range(3)) for c in s['cut']
                    )
                ):
                    errs.append((m, it, 'holder meets the real part of ' + k))
        for (r, s), (t, u) in itertools.combinations(L, 2):
            if grp[r['item']] == grp[t['item']] and any(hit(a, b) for a in s['add'] for b in u['add']):
                errs.append((m, r['item'], 'holder meets the holder of ' + t['item']))
    return n


def mechanics(axes, mech, stages, mom, ad, errs):
    """Every driven axis has all its mechanical parts: each with a part number and a source, or made here; every stage has a place, a carriage that takes its load and brackets that hold it."""
    by = C.defaultdict(list)
    [by[r['axis'], r['item']].append(r) for r in mech]
    drawn = {
        (e['machine'], i)
        for f in ('units', 'feeds')
        for e in json.loads((H / f'Units/{f}.json').read_text())
        for i in [e['item'], *e['replaces']]
    }
    for x in axes:
        if x['type'] not in ('servo', 'micro', 'gear', 'vendor'):
            continue
        for it in (
            [x['items']]
            if x['type'] in ('gear', 'vendor') and not x['motor'].startswith('Actuonix')
            else x['items'].split(', ')
        ):
            if not by[x['axis'], it] and (x['machine'], it) not in drawn:
                errs.append((x['axis'], it, 'no mechanical parts listed'))
    shop = {r['item'] for r in rd(H / 'Parts/to_order.csv') if r['how'] == 'standard' and not r['fault']}
    for r in mech:
        own = r['part_number'].startswith(('inside', '24 V', 'see '))
        if not r['part_number'] and not r['made_here']:
            errs.append((r['axis'], r['item'], r['role'] + ' without a part number'))
        norm = r['maker'].startswith('any') and r['part_number'] in shop  # screws, nuts, rings, bearings
        if r['part_number'] and not r['source_url'] and not own and not norm:
            errs.append((r['axis'], r['item'], r['role'] + ' without a source'))
        if r['load'] and r['rating'] and float(r['rating']) < 1.5 * float(r['load']):
            errs.append((r['axis'], r['item'], r['role'] + f" carries {r['load']} of {r['rating']}"))
    m = {(r['axis'], r['item']): float(r['safety']) for r in mom}
    J = C.defaultdict(list)
    [J[r['axis'], r['item']].append(r) for r in ad]
    S = {(r['axis'], r['item']): r for r in stages}
    for k, r in S.items():
        if r['unit'] in ('NONE', ''):
            errs.append((*k, 'no place for its stage'))
            continue
        if r['unit'] not in ('screw', 'rack') and m.get(k, 0) < 2:
            errs.append((*k, f'carriage holds only {m.get(k, 0)} times its load'))
        if not J[k]:
            errs.append((*k, 'nothing holds its stage'))
    for x in axes:
        n = sum(1 for k, r in S.items() if k[0] == x['axis'] and r['motor'])
        if n and int(x['motors']) != n:
            errs.append((x['axis'], x['items'], f"{x['motors']} motors listed, {n} placed"))
    solids = any((H / 'Stages').glob('*.step'))  # STEP files are not in git, see design/README.md
    if not solids:
        print('no STEP files here: whether each adapter piece has one was not checked')
    import bodies

    part = {a: b for b, L in bodies.blocks().items() for a in L}
    for r in ad:
        if r['joint'] == 'NO WAY':
            errs.append((r['axis'], r['item'], r['role'] + ' has no bracket'))
        if r['bend_mm'] and float(r['bend_mm']) > 0.1:
            errs.append((r['axis'], r['item'], r['role'] + f" bracket bends {r['bend_mm']} mm"))
        whole = part.get(
            r['no'], r['no']
        )  # brackets that are milled from one block have one solid, with the number of the part
        if (
            whole != r['no']
            and r['solid'] != f'one part with {whole}'
            or whole == r['no']
            and r['no']
            and r['solid'] != 'clean'
        ):
            errs.append((r['no'], r['item'], 'adapter piece is not one clean solid'))
        elif r['no'] and solids and not list((H / 'Stages').glob(whole + '_*.step')):
            errs.append((r['no'], r['item'], 'adapter piece has no STEP file'))
    return len(mech), len(S), len(ad)


def main():
    pins = {p: hashlib.sha256((F / p).read_bytes()).hexdigest() for p in INPUTS}
    pf = H / 'data/inputs.json'
    if not pf.exists():
        pf.write_text(json.dumps(pins, indent=1))
    drift = [k for k, v in json.loads(pf.read_text()).items() if pins.get(k) != v]
    import subprocess, re

    before = hashlib.sha256((H / 'data/source.json').read_bytes()).hexdigest()
    subprocess.run([sys.executable, '-B', str(H / 'src/amend.py')], check=True, stdout=subprocess.DEVNULL)
    same = before == hashlib.sha256((H / 'data/source.json').read_bytes()).hexdigest()
    from devices import classify

    ax = rd(H / 'data/axes.csv')
    drives = nw = nf = 0
    g = json.loads((H / 'data/source.json').read_text())
    bores = json.loads((F / 'R3/Handoff/cuts.json').read_text())
    errs = []
    tools = slid = pair = 0
    D = {}
    for m in g:
        d = H / 'Machines' / m
        D[m] = (rd(d / 'sequence.csv'), rd(d / 'joints.csv'), rd(d / 'screws.csv'), rd(d / 'holes.csv'))
        for h in D[m][3]:
            FEAT.setdefault((m, h['joint']), []).append(h)
        a, b = machine(m, g[m], bores, *D[m][:3], errs)
        tools += a
        slid += b
        strength(m, D[m][1], errs, g[m], D[m][2])
        q, dup = pairing(m, D[m][3], errs)
        pair += q
        if dup:
            errs.append((m, 'duplicate holes', dup[:2]))
        drives += motion(m, g[m], D[m][1], D[m][3], errs)
        mine = [a for a in ax if a['machine'] == m]
        its = {i for a in mine for i in re.split(r', | \+ ', a['items'])}
        dv = []
        sn = set()
        for p in g[m]['parts']:
            k = re.sub(r' wall ?\d', '', p['name'])
            if p['material'] in ('bought', 'pcb') and not p['payload'] and k not in its and k not in sn:
                sn.add(k)
                c = classify(k, machine=m)
                dv += [(p['id'], c)] if c not in ('none', 'motor') else []
        nw += wiring(m, g[m], mine, dv, errs)
        nf += faces(m, {p['id']: p for p in g[m]['parts']}, D[m][1], D[m][3], errs)
        for r in rd(d / 'parts.csv'):
            if not r['grade']:
                errs.append((m, r['no'], 'no material'))
    fr = json.loads((H / 'data/frame_source.json').read_text())
    ch = json.loads((H / 'inputs/changes.json').read_text())
    old = json.loads((F / 'R7/frame.json').read_text())
    [
        (r.__setitem__(3, r[3] + ch['frame'][r[0]]['z']), r.__setitem__(6, r[6] + ch['frame'][r[0]]['h']))
        for r in old
        if r[0] in ch['frame']
    ]
    gone, moved = (
        json.loads((H / 'inputs/retired.json').read_text())['frame'],
        json.loads((H / 'data/straps.json').read_text())['moved'],
    )
    shift = ch['frame_moves']
    [r.__setitem__(1, shift[r[0]]['to_x']) for r in old if r[0] in shift and r[1] == shift[r[0]]['from_x']]
    now = {r[9]: r[:9] for r in fr}
    study = {i for i in range(len(old))}
    for i, a in enumerate(
        old
    ):  # frame may differ from the study only in the listed changes, retired parts, moved straps and the drawer posts
        m = moved.get(str(i), [a[1], a[1]])
        b = now.get(i)
        if a[0] in gone or m[1] is None:
            if b:
                errs.append(('FRAME', a[0], 'retired, but still in the frame'))
            continue
        a = [a[0], m[1], *a[2:4], *(m[2:] or [a[4]]), *a[5:]]
        if a != b and not a[0].startswith('Drawer post'):
            errs.append(('FRAME', a[0], 'differs from the study without a record'))
    if any(i not in study and not r[0].startswith(('Interface: sole plate', 'Walkway panel')) for i, r in now.items()):
        errs.append(('FRAME', 'part without a source'))
    LOOSE = set()
    fp = [
        dict(
            id=str(r[9]),
            name=r[0],
            shape='box',
            size=r[4:7],
            centre=[r[k] + r[k + 3] / 2 for k in (1, 2, 3)],
            payload=r[0] in LOOSE,
        )
        for r in fr
    ]
    lo = [min(r[k] for r in fr) for k in (1, 2)]
    hi = [max(r[k] + r[k + 3] for r in fr) for k in (1, 2)]
    z = min(r[3] for r in fr)
    fp.append(
        dict(
            id='B001',
            name='Floor slab',
            shape='box',
            size=[hi[0] - lo[0] + 1000, hi[1] - lo[1] + 1000, 150],
            centre=[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, z - 75],
        )
    )
    if FRAME:
        errs += [
            ('FRAME', r['name'], 'bought item without a part')
            for r in rd(H / 'Frame/purchased.csv')
            if r['vendor_part'] in ('', 'OPEN')
        ]
        # the calculation with solid bars. The final lists with tubes in the place of 385 of them are checked by lightparts.py
        q = [rd(H / 'data/frame_solid' / f'{n}.csv') for n in ('sequence', 'joints', 'screws', 'holes')]
        e0 = len(errs)
        import lightparts

        errs += [('FRAME', *map(str, b)) for b in lightparts.check(lightparts.Lists())[0]]
        [FEAT.setdefault(('FRAME', h['joint']), []).append(h) for h in q[3]]
        a, b = machine('FRAME', dict(parts=fp), bores, *q[:3], errs)
        strength('FRAME', q[1], errs, dict(parts=fp), q[2])
        nf += faces('FRAME', {p['id']: p for p in fp}, q[1], q[3], errs)
        w, dup = pairing('FRAME', q[3], errs)
        if any(
            j['type'] in ('screw', 'splice plate', 'fillet weld', 'floor anchor', 'bracket', 'grating clip')
            and float(j['SF'] or 0) < 2
            for j in q[1]
        ):
            errs.append(('FRAME', 'safety factor under 2'))
        beams = {str(r[9]): r for r in fr if r[0] == 'Deck beam'}
        g0, g1 = ch['deck_beam_gap']  # holes must land in one of the two bars, never the gap
        for h in q[3]:
            if h['part'] not in beams:
                continue
            x = float(h['x']) - beams[h['part']][1]
            rad = max(float(h['dia']), float(h['cbore'] or 0)) / 2
            if h['axis'] == 'x':
                if float(h['depth']) > g0 + 0.01 and h['kind'] == 'tapped':
                    errs.append(('FRAME', h['joint'], 'thread runs into the beam gap'))
            elif g0 - rad - 1 < x < g1 + rad + 1:
                errs.append(('FRAME', h['joint'], 'hole in the beam gap'))
        print(
            f'frame: {len(fp)} bodies | steps {len(q[0]) - 1} | driver positions {a} | screw axes {w} | faults {len(errs) - e0}'
        )
    ops, sch, ppl, graph = (
        rd(H / 'data/ops.csv'),
        rd(H / 'data/schedule_ops.csv'),
        rd(H / 'data/schedule_people.csv'),
        rd(F / 'Continuity/graph.csv'),
    )
    info = {x['i']: x for x in rd(F / 'R51/parts/jobs.csv')}
    ops = [
        x
        for x in ops
        if not (x['module'] == 'SYSTEM' and x['part'].startswith('Frame') and x['part'].split('/')[1].strip() in gone)
    ]  # retired frame parts need no work
    peak, wip, days = schedule(ops, sch, ppl, graph, info, errs)
    choice = rd(H / 'Parts/choice.csv')
    nb = bought(g, choice, errs)
    hs, hr = json.loads((H / 'Holders/shapes.json').read_text()), rd(H / 'Holders/holders.csv')
    nh = holders(g, hs, hr, errs)
    me = [
        rd(H / p)
        for p in (
            'data/axes.csv',
            'Parts/mechanics.csv',
            'data/stages.csv',
            'Stages/moments.csv',
            'Stages/adapters.csv',
        )
    ]
    nm_ = mechanics(*me, errs)
    if not same:
        errs.append(('data/source.json', 'does not match what amend.py produces'))
    print(
        f'joints that pass through a purchased drive {drives} | wires {nw} | joint faces checked for cut-aways {nf}\ninputs unchanged: {not drift} {drift}\nmachines {len(g)} | assembly steps {sum(len(v[0]) - 1 for v in D.values())} | driver positions {tools} ({slid} need the carriage slid clear) | matched screw axes {pair}'
    )
    print(f'mechanical parts of driven axes {nm_[0]} lines | stages {nm_[1]} | mounting joints {nm_[2]}')
    print(f'bought items {len(choice)} | real parts placed beside their drawn space {nb} | holder shapes {nh}')
    print(f'schedule {days:.2f} days | peak stations {peak} | most made parts in progress {wip}\nFAULTS {len(errs)}')
    [print('  ', e) for e in errs[:25]]
    # seeded faults
    caught = {}

    def trial(name, fn):
        e = []
        fn(e)
        caught[name] = bool(e)

    m = 'H-Finishing'
    s, j, h, _ = D[m]
    x = copy.deepcopy(s)
    x[-1], x[1] = x[1], x[-1]
    x[1]['step'], x[-1]['step'] = '1', str(len(x) - 1)
    trial('assembly order swapped', lambda e: machine(m, g[m], bores, x, j, h, e))
    q_ = copy.deepcopy(j)
    m2 = 'H-Mill-drill'
    cnt = C.Counter(p['group'] for p in g[m2]['parts'] if p['material'] != 'bought')
    mv = next(k for k, v in g[m2]['rel'].items() if v and cnt[k.split('|')[0]] > 1 and cnt[k.split('|')[1]])
    ga, gb = mv.split('|')
    pa, pb = (next(p['id'] for p in g[m2]['parts'] if p['group'] == x and p['material'] != 'bought') for x in (ga, gb))
    trial(
        'moving parts bolted together',
        lambda e: motion(m2, g[m2], [dict(key='x', part_a=pa, part_b=pb, type='screw')], [], e),
    )
    trial(
        'face cut away',
        lambda e: faces(
            't',
            {
                'a': dict(id='a', name='a', size=[20, 20, 10], centre=[0, 0, 5]),
                'b': dict(id='b', name='b', size=[6, 6, 6], centre=[0, 0, 13]),
            },
            [dict(key='x', part_a='a', part_b='b', type='one piece')],
            [
                dict(
                    id='',
                    part='a',
                    joint='y',
                    kind='clearance',
                    axis='z',
                    x=0,
                    y=0,
                    z=10,
                    into=-1,
                    depth=10,
                    dia=4.5,
                    cbore=8,
                    cbore_depth=4,
                )
            ],
            e,
        ),
    )
    trial(
        'shaft with no hole',
        lambda e: motion(
            m2,
            g[m2],
            [
                dict(
                    key='x',
                    part_a=pa,
                    part_b=next(
                        p['id']
                        for p in g[m2]['parts']
                        if p['group'] == ga and p['id'] != pa and p['material'] != 'bought'
                    ),
                    type='shaft fit',
                )
            ],
            [],
            e,
        ),
    )
    dead = next(q for q in rd(H / 'Machines/L-Issue-rack/joints.csv') if q['replaced'] == 'yes')
    trial(
        'hole for a drive that is gone',
        lambda e: motion('L-Issue-rack', g['L-Issue-rack'], [dead], [dict(joint=dead['key'])], e),
    )
    trial('motor left off', lambda e: wiring(m2, g[m2], [dict(a, motors='3') for a in ax if a['machine'] == m2], [], e))
    y = copy.deepcopy(s)
    y.pop()
    trial('part never fitted', lambda e: machine(m, g[m], bores, y, j, h, e))
    z = copy.deepcopy(j)
    [q.update(n='1', clamp_N='50') for q in z if q['type'] == 'screw']
    trial('weak screws', lambda e: strength(m, z, e))
    soft = min(
        (q for q in j if q['type'] == 'screw'),
        key=lambda q: float(q['clamp_N']) / float(q['screw'][1:].split('x')[0]) ** 2,
    )
    trial(
        'torque for steel in a soft thread',
        lambda e: strength(m, [dict(soft, torque_Nm=float(soft['torque_Nm']) * 1.5)], e),
    )
    o = copy.deepcopy(sch)
    o[5000]['start_s'] = '0'
    trial('step started early', lambda e: schedule(ops, o, ppl, graph, info, e))
    o2 = [q for q in sch if q['job'] != '100']
    trial('job missing', lambda e: schedule(ops, o2, ppl, graph, info, e))
    c2 = copy.deepcopy(choice)
    k = next(x for x in c2 if x['centre'] and not x['looks'])
    p0 = max(g[k['machine']]['parts'], key=lambda p: p['size'][0] * p['size'][1] * p['size'][2])
    k['centre'] = ' '.join(str(v) for v in p0['centre'])
    trial('bought part in the wrong place', lambda e: bought(g, c2, e))
    c3 = copy.deepcopy(choice)
    k = next(
        x
        for x in c3
        if x['looks'] and x['part_number'] not in ('IMX335-USB', 'IMX708-M12') and 'Mirror' not in x['note']
    )
    u = k['centre'].split()
    n = 'xyz'.index(k['looks'][1])
    u[n] = str(float(u[n]) + 12)
    k['centre'] = ' '.join(u)
    trial('sensor at the wrong distance', lambda e: bought(g, c3, e))
    c4 = copy.deepcopy(choice)
    next(x for x in c4 if x['part_number'] == 'HG-C1030-P')['box'] = '31x44x18'
    trial('sensor drawn with the size of another one', lambda e: bought(g, c4, e))
    h2 = copy.deepcopy(hs)
    k = next(r for r in hr if r['result'] == 'block with arm')
    p0 = max(g[k['machine']]['parts'], key=lambda p: p['size'][0] * p['size'][1] * p['size'][2])
    h2[k['no']]['add'].append(
        [*[a - b / 2 for a, b in zip(p0['centre'], p0['size'])], *[a + b / 2 for a, b in zip(p0['centre'], p0['size'])]]
    )
    trial('holder through the machine', lambda e: holders(g, h2, hr, e))
    p2 = copy.deepcopy(ppl)
    [q.update(start_s='0') for q in p2 if q['machine'] == 'L-Dispatch-station']
    trial('tested before built', lambda e: schedule(ops, sch, p2, graph, info, e))
    p3 = copy.deepcopy(ppl)
    [q.update(person_until_s=q['start_s']) for q in p3 if q['machine'] == 'N14' and q['task'] == 'test on bench']
    trial('person leaves a test too early', lambda e: schedule(ops, sch, p3, graph, info, e))
    b2 = [copy.deepcopy(v) for v in me]
    k = next(r for r in b2[1] if r['role'] == 'ball screw and nut')
    k['part_number'] = ''
    trial('screw without a part number', lambda e: mechanics(*b2, e))
    b3 = [copy.deepcopy(v) for v in me]
    b3[3][5]['safety'] = '1.2'
    trial('carriage overloaded', lambda e: mechanics(*b3, e))
    b4 = [copy.deepcopy(v) for v in me]
    b4[4] = [r for r in b4[4] if r['item'] != b4[4][0]['item']]
    trial('stage without a bracket', lambda e: mechanics(*b4, e))
    b5 = [copy.deepcopy(v) for v in me]
    next(r for r in b5[4] if r['solid'].startswith('one part with')).update(solid='one part with J999')
    trial('bracket in no block', lambda e: mechanics(*b5, e))
    print('seeded faults caught', caught)
    ok = not errs and not drift and all(caught.values())
    print('PASS' if ok else 'FAIL')
    return ok


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
