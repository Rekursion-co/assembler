"""Brings the mechanisms of the small actuators (slides.py, slideown.py) into the lists of the other programs:
places() puts the real place of every small actuator into motor_space.csv (run it after room.py),
holes() gives release.py the new holes in parts that exist already, and the joints that are no longer screwed,
parts() counts what is made and bought for the clock and the price. Run alone: places and a check that none is missing.
"""

import sys, json, csv, math, pathlib, re, collections as C
from rewrite import changed

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Slides'
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
_J = {}


def units():
    """Rotary drives, presses, feeders, conveyors and small pieces with their own drawings (units.py, feeds.py)."""
    if 'L' not in _J:
        _J['L'] = [
            e
            for f in ('units', 'feeds')
            if (H / f'Units/{f}.json').exists()
            for e in json.loads((H / f'Units/{f}.json').read_text())
        ]
    return _J['L']


def is_motor(n):
    return n.startswith(('motor', 'worm_motor', 'small_motor', 'fan_motor')) and not any(
        w in n for w in ('shaft', 'pilot', 'plate', 'bracket')
    )


bare = lambda s: re.sub(r' (wall|body|web) ?\d+.*', '', s)
STG = 'these two move against each other: the rail and carriage of the stage join them, no screw'
BOLT = 'screws in the pattern of the maker, feeds.bolted()'
MARK = 'its holes are not published: mark them from the delivered part'
GLUE = 'no screw goes through this part: glued'
DROP = {
    **{
        k: BOLT
        for k in (
            'N01-E001',
            'N01-E002',
            'N01-E003',
            'N01-E004',
            'N01-A1-Rail_bar_1',
            'N01-A2-Rail_bar_2',
            'N01-A3-Sole_plate',
            'N01-A46-mast-1',
            'N01-A58-mast1',
            'N01-A47-guided_catch-1',
            'N01-A59-guided_catch1',
            'N01-A23-crosshead',
            'N01-A27-crosshead',
            'N01-A29-Jaw_carriage-1',
            'N01-A33-Jaw_carriage1',
            'N01-A36-Gearbox_pad',
            'N01-A37-Lift_worm_gearbox',
            'N01-A37-braked_servo',
            'N05-A2-Feed_slide',
            'N05-A3-Feed_slide',
            'N05-A4-Feed_ram',
            'N05-A6-Feed_ram',
            *(
                f'A-Regrip-cradle-{k}'
                for k in ('A2-Hook_beam', 'A3-hook-1', 'A4-hook1', 'E022', 'E023', 'E025', 'E026')
            ),
            *(f'H-Datum-fixture-E0{n}' for n in range(14, 18)),
            *(f'H-Form-press-E0{n}' for n in range(26, 30)),
            'N13-E028',
            'N13-E029',
            'L-Issue-rack-E033',
            *(f'N14-E0{n}' for n in range(31, 35)),
            *(f'E-Distribution-E0{n}' for n in range(40, 56)),
        )
    },
    **{k: MARK for k in ('N01-E011', 'N01-L2-1a', 'N05-A9-Feed_motor_plate', 'N01-A21-Bearing_cheek-1_inner')},
    **{
        k: GLUE
        for k in (
            'E-Linear-E005',
            'E-Linear-E006',
            'E-Linear-L23-26',
            'E-Linear-L23-28',
            'S-Reference-witness-E002',
            'N17-E006',
            'N17-E007',
            'N17-E008',
            'N17-E009',
        )
    },
    **{
        k: STG
        for k in ('A-Regrip-cradle-E007', 'E-Rotary-E029', 'H-Datum-fixture-E036', 'N06-E011', 'N06-E012', 'N17-E034')
    },
    **{
        k: 'the finger is screwed to the jaw of its gripper and moves with it'
        for k in ('A-Lead-comb-E012', 'A-Lead-comb-E014')
    },
    'N09-E039': 'the shutter slides between the strips of Units/feeds N09_gate',
    **{f'N07-E0{n}': 'four M8 tie rods hold the press together' for n in (29, 30, 32, 34)},
    'N16-LA2-25': 'the plate turns on its pin, held by four shoulder screws',
    'N16-E008': 'the pin plate moves, held by its two guide posts',
    'N16-A6-Backup_jack': 'the well is one piece with the jack now',
}


def mechanisms():
    X = {
        (x['axis'], i) for x in rd('data/axes.csv') if x['motor'].startswith('Actuonix') for i in x['items'].split(', ')
    }
    return [
        e for f in ('plan', 'own') for e in json.loads((OUT / f'{f}.json').read_text()) if (e['axis'], e['item']) in X
    ]


HEAD_ = {2.0: 4.4, 2.5: 5.0, 3.0: 6.5, 4.0: 8.0, 5.0: 10.0, 6.0: 11.0, 8.0: 15.0}
LEAD = {2: 0.8, 2.5: 0.9, 3: 1.0, 4: 1.4, 5: 1.6, 6: 2.0, 8: 2.5}  # a blind hole is drilled deeper than its thread
SHARED = set()  # screws of a bracket that is one piece with a machine part: the hole may lie in the bracket alone
LOST = {}  # bracket screws that miss their part: the lists are older than the parts
HIDDEN = {
    ('E-Storage', 'Moving rail'),
    ('C-Forge-verification', 'slide'),
}  # steel parts that the study counted as inside a bought slide


def moved_holes(machine, by):
    """Holes for the new screws between a slider and the part it moves: through that part, or a thread in it where a wall stands between them."""
    out = []
    for e in json.loads((OUT / 'plan.json').read_text()) if (OUT / 'plan.json').exists() else []:
        if e['machine'] != machine:
            continue
        for s in e['sliders']:
            if s['kind'] == 'direct':
                continue  # the lug is glued on and pinned, both drilled together
            for q in s.get('screws', []):
                if not q.get('new') or q['to'] not in by or q['to'] in replaced(machine):
                    continue
                p, k = by[q['to']], q['ax']
                at = list(q['p'])
                d = {2.0: 2.4, 2.5: 2.9, 3.0: 3.4, 4.0: 4.5}[q['M']]
                row = lambda part, pt, dia, dep, w: out.append(
                    dict(
                        machine=machine,
                        part=part,
                        axis='xyz'[k],
                        x=pt[0],
                        y=pt[1],
                        z=pt[2],
                        diameter=dia,
                        depth=dep,
                        what=w,
                    )
                )
                if e['axis'] == 'H-Form-press/Z3':
                    at[k] = p.c[k] + p.size[k] / 2
                    row(q['to'], at, 3.3, 11.0, 'M4 thread, 10 deep, slider of the pick axis')
                    b = by['Bridge']
                    bt = list(q['p'])
                    bt[k] = b.c[k] + b.size[k] / 2
                    row('Bridge', bt, 9.0, b.size[k], 'opening, through: spacer tube 8 mm, 25 long')
                    continue
                at[k] = p.c[k] + q['sd'] * p.size[k] / 2
                row(q['to'], at, d, p.size[k], 'through, counterbore: slider of ' + e['item'])
    return out


def replaced(machine):
    return {i for e in units() if e['machine'] == machine for i in e['replaces']}


def bought(machine):
    """Items that are still bought, but stand in a unit of our own now: the nozzle in our heater block."""
    return {
        b['name']
        for e in units()
        if e['machine'] == machine
        for b in e['boxes']
        if b['buy'] and b['name'] in e['replaces']
    }


def places():
    R = rd('data/motor_space.csv')
    X = {x['axis']: x for x in rd('data/axes.csv')}
    old = C.defaultdict(list)
    [old[r['axis'], r['item']].append(r) for r in R]
    out = [r for r in R if not X.get(r['axis'], {}).get('motor', '').startswith('Actuonix')]
    n = 0
    for e in mechanisms():
        o = old.get((e['axis'], e['item'])) or [{}]
        b = e.get('box') or [[0, 0, 0], [0, 0, 0]]
        m = X[e['axis']]['motor']
        A = []
        for lo, hi in e['act']:  # two side by side are planned as one block 31 mm wide
            d = [q - p for p, q in zip(lo, hi)]
            k = next((i for i in range(3) if 30 < d[i] < 32), None)
            if k is None:
                A.append((lo, hi))
                continue
            for s in (0, 1):
                l2, h2 = [*lo], [*hi]
                l2[k] = lo[k] + 16 * s
                h2[k] = l2[k] + 15
                A.append((l2, h2))
        for lo, hi in A:
            d = [q - p for p, q in zip(lo, hi)]
            n += 1
            out.append(
                dict(
                    machine=e['machine'],
                    axis=e['axis'],
                    item=e['item'],
                    motor=m,
                    size='15x18x' + f'{max(d):g}',
                    result='own mechanism, Slides/' + (e['name'] if 'box' in e else 'own_' + e['name']),
                    outside_mm=0.0,
                    inside_fraction=1.0 if e.get('inside') else 0.0,
                    centre=' '.join(f'{(p + q) / 2:.1f}' for p, q in zip(lo, hi)),
                    box='x'.join(f'{v:g}' for v in (round(v, 1) for v in d)),
                    item_size=o[0].get('item_size', ''),
                    group=o[0].get('group', '') or '',
                )
            )
    ax = {(x['machine'], i): x for x in X.values() for i in x['items'].split(', ')}
    mine = {(e['machine'], e['item']) for e in units() if any(is_motor(b['name']) for b in e['boxes'])}
    out = [r for r in out if (r['machine'], r['item']) not in mine]
    for e in units():
        for b in e['boxes']:
            x = ax.get((e['machine'], e['item']))
            if not is_motor(b['name']) or not x:
                continue
            (lo, hi), n = b['box'], n + 1
            d = [round(q - p, 1) for p, q in zip(lo, hi)]
            out.append(
                dict(
                    machine=e['machine'],
                    axis=x['axis'],
                    item=e['item'],
                    motor=x['motor'],
                    size='x'.join(f'{v:g}' for v in sorted(d)),
                    result='own unit, Units/' + e['name'],
                    outside_mm=0.0,
                    inside_fraction=0.0,
                    centre=' '.join(f'{(p + q) / 2:.1f}' for p, q in zip(lo, hi)),
                    box='x'.join(f'{v:g}' for v in d),
                    item_size='',
                    group=b['group'] or '',
                )
            )
    out.sort(key=lambda r: r['axis'])
    F = list(R[0])
    with changed(H / 'data/motor_space.csv') as f:
        w = csv.DictWriter(f, F, lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    have = {(e['axis'], e['item']) for e in mechanisms()}
    miss = [
        (a, i)
        for a, x in X.items()
        if x['motor'].startswith('Actuonix')
        for i in x['items'].split(', ')
        if (a, i) not in have
    ]
    return n, miss


def pick(P, name, q):
    """The part with this name that lies nearest to the point: some names stand for several posts."""
    return min(
        (p for p in P.values() if p.name == name),
        key=lambda p: math.dist([max(p.c[i] - p.size[i] / 2, min(p.c[i] + p.size[i] / 2, q[i])) for i in range(3)], q),
        default=None,
    )


def owner(machine, P, name, q, k, d, t):
    """The part that the screw really goes through: pieces milled from one block may carry each other's name."""
    p = pick(P, name, q)
    o = [j for j in range(3) if j != k]
    end = q[k] + d * t
    inside = (
        lambda a: all(abs(q[j] - a.c[j]) <= a.size[j] / 2 for j in o)
        and 0.5 <= (end - (a.c[k] - d * a.size[k] / 2)) * d <= a.size[k] + 3.0
    )
    if inside(p) or (machine, name, k, *[round(q[j], 1) for j in o]) in SHARED:
        return p
    return min(
        (
            a
            for a in P.values()
            if a.group == p.group
            and not a.payload
            and a.mat != 'bought'
            and inside(a)
            and max(max(abs(a.c[j] - p.c[j]) - (a.size[j] + p.size[j]) / 2 for j in range(3)), 0) < 0.1
        ),
        key=lambda a: -a.size[k],
        default=p,
    )


CLEAR = {2.0: 2.4, 2.5: 2.9, 3.0: 3.4, 4.0: 4.5, 5.0: 5.5, 6.0: 6.6, 8.0: 9.0}
TAP = {2.0: 1.6, 2.5: 2.05, 3.0: 2.5, 4.0: 3.3, 5.0: 4.2, 6.0: 5.0, 8.0: 6.8}


def bracket_screws(names, machine):
    """Screws of the brackets (Stages/fixings.csv) that go into or through a piece with one of these names: (name, bracket or body on the other side, entry point, axis, direction, screw, depth, sunk, kind)."""
    _J.setdefault('F', rd('Stages/fixings.csv') if (H / 'Stages/fixings.csv').exists() else [])
    for r in _J['F']:
        if r['machine'] != machine:
            continue
        k, d, M, p = 'xyz'.index(r['along']), int(r['into']), float(r['M']), [float(r[c]) for c in 'xyz']
        a, b = (re.sub(r' with J\d+$', '', r[c]) for c in ('clear_part', 'thread_part'))
        t, sk = float(r['clear_mm']), float(r['sunk_mm'])
        if (
            ' with J' in r['clear_part']
        ):  # the screw passes the part and its spacer plate: a hole may lie in the plate alone
            SHARED.add((machine, a, k, *[round(p[i], 1) for i in range(3) if i != k]))
        if a in names:
            q = [*p]
            q[k] -= d * (t + sk)
            yield a, r['thread_part'], q, k, d, M, t + sk, sk, 'clearance'
        if b in names:
            yield b, r['clear_part'], p, k, d, M, float(r['thread_mm']), 0.0, 'tapped'


def reserved(machine, P):
    """Holes of the own units and mechanisms in the parts of a machine, for the screw planner of finalise.py: {part id: holes}, and under 'away' the parts that a unit replaces."""
    old = {i: list(p.holes) for i, p in P.items()}
    gone = replaced(machine)
    F = _J.get('F')
    _J['F'] = (
        [r for r in rd('Stages/fixings.csv') if r['kind'][:5] == 'maker'] if (H / 'Stages/fixings.csv').exists() else []
    )  # screws into the maker's own threads cannot move either
    try:
        holes(machine, P)
    finally:
        _J.pop('F') if F is None else _J.update(F=F)
    out = {
        i: [
            v
            for h in p.holes
            if re.search('-(SL|OH|BR)[0-9]+$', h['key'])
            for v in (
                h,
                *([dict(h, r=h['cb'] / 2, depth=h['cbd'])] if h.get('cbd') and h.get('style') == 'counterbore' else []),
            )
        ]
        for i, p in P.items()
    }
    [p.holes.__setitem__(slice(None), old[i]) for i, p in P.items()]
    return {
        **{i: v for i, v in out.items() if v},
        'away': {i for i, p in P.items() if p.name in gone or bare(p.name) in gone},
    }


def holes(machine, P, joints=()):
    """Adds the holes to the parts P of finalise.py and returns the joints to leave out."""
    by = {p.name: p for p in P.values()}
    HEAD = {
        2: (4.4, 2.4),
        2.5: (5.0, 2.8),
        3: (6.5, 3.4),
        4: (8.0, 4.4),
        5: (10.0, 5.4),
        6: (11.0, 6.4),
        8: (15.0, 8.6),
    }
    gone = replaced(machine)
    for i, h in enumerate(
        [
            *(
                r
                for f in ('Slides/own_holes.csv', 'Units/units_holes.csv', 'Units/feeds_holes.csv')
                if (H / f).exists()
                for r in rd(f)
                if r['machine'] == machine
            ),
            *moved_holes(machine, by),
        ]
    ):
        p = by[h['part']]
        k = 'xyz'.index(h['axis'])
        q = [float(h[c]) for c in 'xyz']
        d, t = float(h['diameter']), float(h['depth'])
        lo, hi = p.c[k] - p.size[k] / 2, p.c[k] + p.size[k] / 2
        s = 1 if abs(q[k] - lo) < abs(q[k] - hi) else -1
        q[k] = lo if s > 0 else hi
        w = h['what']
        if w.startswith('stud'):  # no hole: the stud of this part gets another length
            g = [
                g
                for g in p.spigots
                if g['kind'] == 'stud' and g['k'] == k and math.dist(g['p'], [float(h[c]) for c in 'xyz']) < 0.05
            ]
            assert len(g) == 1 or not p.spigots, h  # the planner asks before it has set any stud
            [q.update(depth=t) for q in g]
            continue
        th = t >= p.size[k] - 0.01
        e = dict(p=q, k=k, s=s, depth=min(t, p.size[k]), r=d / 2, d=d, key=f'{machine}-SL{i + 1:02d}', M=0, through=th)
        if pipe := re.match(
            r'(G1/\d) thread, ([\d.]+) deep', w
        ):  # a pipe thread, cut by hand: the program only drills for it
            e.update(kind='clearance', M=0, style=pipe[1], cb=0.0, cbd=0.0, thread=float(pipe[2]))
        elif 'thread' in w:
            M = float(w.split('thread')[0].split('M')[1])
            M = int(M) if M == int(M) else M
            e.update(kind='tapped', M=M, thread=round(min(t - 0.4, 2.2 * M), 1), r=M / 2)
        elif 'H7' in w and 'not needed' not in w:
            e.update(kind='reamed', thread=0)
        elif 'countersunk' in w or 'counterbore' in w:
            M = {2.4: 2, 2.9: 2.5, 3.4: 3, 4.5: 4, 5.5: 5, 6.6: 6, 9.0: 8}[d]
            sk = 'countersunk' in w
            cb = re.search(r'counterbore ([\d.]+) x ([\d.]+)', w)
            e.update(
                kind='clearance',
                M=M,
                style='countersunk' if sk else 'counterbore',
                cb=2 * M if sk else float(cb[1]) if cb else HEAD[M][0],
                cbd=0 if sk else float(cb[2]) if cb else HEAD[M][1],
            )
        else:
            e.update(kind='clearance', M=0, style='', cb=0.0, cbd=0.0)
        p.holes.append(e)
    for i, h in enumerate(
        r
        for r in (rd('inputs/oldholes.csv') if (H / 'inputs/oldholes.csv').exists() else [])
        if r['machine'] == machine
    ):  # holes of the old drives that the new units use too
        q = [float(h[c]) for c in 'xyz']
        p = pick(P, h['part'], q)
        assert p, h
        k = 'xyz'.index(h['axis'])
        face = p.c[k] - float(h['into']) * p.size[k] / 2
        assert abs(q[k] - face) < 0.6, ('this hole starts in the air or inside the part', face, h)
        d, t = float(h['diameter']), min(float(h['depth']), p.size[k])
        M = float(h['M'])
        M = int(M) if M == int(M) else M
        p.holes.append(
            dict(
                p=q,
                k=k,
                s=int(float(h['into'])),
                depth=t,
                r=d / 2,
                d=d,
                key=f'{machine}-OH{i + 1:02d}',
                M=M,
                through=t >= p.size[k] - 0.01,
                kind=h['kind'],
                thread=float(h['thread'] or 0),
                style=h['style'],
                cb=float(h['cbore'] or 0),
                cbd=float(h['cbore_depth'] or 0),
            )
        )
    LOST.pop(machine, None)
    names = {p.name for p in P.values()}
    for i, (n, other, q, k, d, M, t, sk, kind) in enumerate(bracket_screws(names, machine)):
        p = owner(machine, P, n, q, k, d, t)
        lo, hi = p.c[k] - p.size[k] / 2, p.c[k] + p.size[k] / 2
        end = q[k] + d * t
        f = lo if d > 0 else hi
        o = [j for j in range(3) if j != k]
        t = min(abs(end - f), p.size[k])
        q = [*q]
        q[k] = f
        if any(abs(q[j] - p.c[j]) > p.size[j] / 2 for j in o) or (end - f) * d < 0.5:
            if (machine, n, k, *[round(q[j], 1) for j in o]) not in SHARED:
                LOST.setdefault(machine, []).append((n, other, [round(v, 1) for v in q]))
            continue
        M = int(M) if M == int(M) else M
        th = t >= p.size[k] - 0.3
        t = p.size[k] if th else t
        D = TAP[M] if kind == 'tapped' else CLEAR[M]
        p.holes.append(
            dict(
                p=q,
                k=k,
                s=d,
                depth=t,
                r=D / 2,
                d=D,
                key=f'{machine}-BR{i + 1:03d}',
                M=M,
                through=th,
                kind=kind,
                thread=(round(t if th else t - LEAD.get(M, 1.0), 1)) if kind == 'tapped' else 0,
                style='counterbore' if sk > 0.3 else '',
                cb=HEAD[M][0] if sk > 0.3 else 0.0,
                cbd=round(sk, 1) if sk > 0.3 else 0.0,
            )
        )
    far = {r['item'] for r in rd('Parts/choice.csv') if r['machine'] == machine and r['how'] == 'remote'}
    return {
        **{k: v for k, v in DROP.items() if k.startswith(machine + '-')},
        **{
            j['key']: 'one of the two hangs in the cabinet or on a pipe, not here'
            for j in joints
            if any(n in far for n in j['names'])
        },
        **{
            j['key']: 'joint of ' + next(n for n in j['names'] if n in gone or bare(n) in gone) + ', drawn in Units/'
            for j in joints
            if any(n in gone or bare(n) in gone for n in j['names'])
        },
    }


def parts():
    """{machine: (minutes to fit, bought small kits, made metal parts)} and the weight of each stock in grams, sawn size."""
    T = C.defaultdict(lambda: [0.0, 0, 0])
    G = C.Counter()
    for e in mechanisms():
        t = T[e['machine']]
        t[0] += 35.0
        t[1] += 1  # put together, shim the keepers, set the ends, try by hand
    for e in units():
        t = T[e['machine']]
        q = sum(b['n'] for b in e['boxes'] if not is_motor(b['name']) and 'motor_' not in b['name'])
        t[0] += 20.0 + 4.0 * q
        t[1] += sum(b['n'] for b in e['boxes'] if b['buy'] and 'motor' not in b['name'])  # fit, align, run in
    for r in (
        rd('Slides/slides.csv')
        + rd('Slides/own.csv')
        + [
            dict(
                r,
                block_cm3=float(r['block_cm3']) * int(r['number']),
                volume_cm3=float(r['volume_cm3']) * int(r['number']),
                n=int(r['number']),
            )
            for f in ('units', 'feeds')
            if (H / f'Units/{f}.csv').exists()
            for r in rd(f'Units/{f}.csv')
        ]
    ):
        m = r['material']
        if m.startswith('PETG'):
            G['printed holders'] += float(r['volume_cm3']) * 1.27
            continue
        if m.startswith('bronze'):
            G['bush'] += 1
            continue
        if not m.startswith(('EN AW', 'aluminium', 'steel', 'shim', 'tool', 'stainless', 'spring')):
            G['plastic'] += float(r['block_cm3']) * 1.3 * 1.15
            T[r['machine']][2] += r.get('n', 1)
            continue
        T[r['machine']][2] += r.get('n', 1)
        al = m.startswith(('EN AW', 'alum'))
        G['aluminium bar' if al else 'steel'] += float(r['block_cm3']) * (2.7 if al else 7.85) * 1.15
    return T, G


def small():
    c = C.Counter()
    [
        c.update({r['part']: int(r['quantity'])})
        for f in ('Slides/small', 'Slides/own_small', 'Units/units_small', 'Units/feeds_small')
        if (H / f'{f}.csv').exists()
        for r in rd(f'{f}.csv')
    ]
    return c


if __name__ == '__main__':
    n, miss = places()
    T, G = parts()
    print(
        f'{n} small actuators placed, without a mechanism: {miss or "none"} | made {sum(t[2] for t in T.values())} metal parts, {sum(t[0] for t in T.values()) / 60:.0f} h to fit | grams',
        {k: round(v) for k, v in G.items()},
    )
    sys.exit(bool(miss))
