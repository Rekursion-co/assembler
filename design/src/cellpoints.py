"""What a workshop would send back: every place in a cell that cannot be made, fastened or reached as it is drawn, with a proposal. Read by cellsheets.py.

weight 1: the part cannot be made or fastened like this. 2: to be settled before parts are ordered. 3: have a look, the calculation cannot decide it.
What is not looked at: strength, heat, whether a screw is needed at all, screw heads in the way of moving parts, and ways in that are not along x, y or z.
"""

import collections as C, itertools, math, re, sys

sys.dont_write_bytecode = True
import numpy as np

import cellorder as co
import cellparts as cp

N = cp.N
WAY = {(0, 1): '+x', (0, -1): '-x', (1, 1): '+y', (1, -1): '-y', (2, 1): '+z', (2, -1): '-z'}
RADII = (0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10)
SAY = {'thread': 'thread', 'clear': 'through hole', 'head': 'pocket for the head'}
SHAPE = re.compile(
    r'\b(cone (?=1:|for)|slopes?\b|grooves?\b|relieved|rounded|narrow gap|blades|pocketed|two halves|O-rings|slots?\b|shoulder)'
)
ISO4762 = 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100
CLAMPED = re.compile(r'\bclamped( round| on the shafts?| in its bore)?$')  # the friction of a bore holds it
RING = np.radians(np.arange(0, 360, 15) + 2)
FINE = np.radians(np.arange(0, 360, 0.5))  # finds a slit of 1 mm


def ring(k, c, r, t, RING=RING):
    """Points on a circle of radius r round the axis k through c, at the height t."""
    i, j = [v for v in range(3) if v != k]
    P = np.zeros((len(RING), 3))
    P[:, i], P[:, j], P[:, k] = c[i] + r * np.cos(RING), c[j] + r * np.sin(RING), t
    return P


def spot(p, x):
    return ' '.join(f'{a} {N(v)}' for a, v in zip('xyz', np.asarray(x) - p.org))


def together(L):
    """Same problem at several places: one line."""
    G = C.OrderedDict()
    for q in L:
        key = q['kind'], tuple(q['parts']), q['what'], q['do'], q['weight']
        G.setdefault(key, []).append(q)
    out = []
    for q, *more in G.values():
        q['count'] = sum(v['count'] for v in [q, *more])
        places = [v['place'] for v in [q, *more] if v.get('place')]
        q['place'] = '; '.join(dict.fromkeys(places))
        out.append(q)
    return out


def look(cell, R, free, why, solid, fix):
    L = list(cell.points)

    def add(kind, parts, what, do, weight, place='', count=1):
        L.append(
            dict(kind=kind, parts=list(dict.fromkeys(parts)), what=what, do=do, weight=weight, place=place, count=count)
        )

    made = [p for p in cell.parts if not p.bought]
    by = cell.by
    # ---------------------------------------------------------------- screws
    for q in cell.screws:
        P = [by[n] for n in q.names]
        name = f'{q.text}, row {q.i} of screws.csv'
        last = P[-1]
        for p, v in zip(P, q.spans):
            o = [k for k in range(3) if k != q.k]
            hole = any(
                c.rod and c.k == q.k and math.dist(c.c[o], q.at[o]) < 0.3 and 0 <= 2 * c.r - q.M < 2 for c in p.cut
            )
            if not v and p is not P[0] and not (p.bought and hole):  # a hole that the maker has drilled
                add(
                    'screw beside its part',
                    q.names,
                    f'{q.text} never meets {p.name}',
                    'Move the screw or the part',
                    1,
                    name,
                )
        if q.head is None or q.bite is None:
            continue
        if abs(q.head) > 0.3:
            add(
                'head in the air',
                q.names,
                f'the head of {q.text} stands {N(q.head)} mm off the face of {P[0].name}',
                'Move the start of the screw to the face',
                1,
                name,
            )
        if q.gap is not None and abs(q.gap) > 0.3:
            add(
                'gap under a screw',
                q.names,
                f'{N(q.gap)} mm between the parts that {q.text} pulls together',
                'Close the gap or put a spacer there',
                2,
                name,
            )
        least = 0.95 if last.bought else 1.0 if re.match(r'[SC]\d', last.material) else 1.35
        if q.bite < least * q.M - 0.01:
            longer = next(
                (
                    v
                    for v in cp.LENGTHS[q.M]
                    if v > q.long and v - q.long < q.free + 0.5 and q.bite + v - q.long >= least * q.M
                ),
                0,
            )
            do = (
                f'Take {q.size}x{longer}'
                if longer
                else (
                    f'The wall is too thin for a thread. Put a steel strip with threads or a rivet nut behind it'
                    if last.size[q.k] < 4 or q.free <= 0.5
                    else 'Sink the head less or move the thread'
                )
            )
            add(
                'thread too short',
                q.names,
                f'{q.text} has {N(q.bite)} mm of thread in {last.name} ({last.material}), it needs {N(least * q.M)}',
                do,
                1,
                name,
            )
        if not last.bought and any(w in last.material for w in cp.SOFT):
            add(
                'thread in plastic',
                q.names,
                f'{q.text} cuts its thread into {last.material}',
                f'Press in a brass insert {q.size}, or a nut on the other side',
                2,
                name,
            )
        if q.free < -0.5:
            tip = q.to(q.sink + q.long)[q.k]
            hollow = last.lo[q.k] < tip < last.hi[q.k]
            add(
                'screw too long',
                q.names,
                f'{q.text} sticks out {N(-q.free)} mm behind {last.name}' + (', into its own hollow' if hollow else ''),
                'Take a shorter one' + (', or leave it, nothing is in its way' if hollow else ''),
                3 if hollow else 2,
                name,
            )
        folded = P[0].make == 'sheet' and q.sink < 0.01  # the head lies on the sheet itself
        if not P[0].bought and not folded and q.under < max(1.5, 0.4 * q.M) - 0.01 < P[0].size[q.k]:
            add(
                'too little under the head',
                q.names,
                f'only {N(q.under)} mm of {P[0].name} stay under the head of {q.text}',
                'Sink the head less',
                1 if q.under < 1 else 2,
                name,
            )
        if q.long not in cp.LENGTHS.get(q.M, ()):
            near = [v for v in cp.LENGTHS[q.M] if v < q.long][-1:] + [v for v in cp.LENGTHS[q.M] if v > q.long][:1]
            add(
                'length not in stock',
                q.names,
                f'{q.text} is '
                + (
                    'a length that no other machine of the line uses'
                    if q.long in ISO4762
                    else 'no usual length of ISO 4762'
                ),
                f'Take {" or ".join(str(v) for v in near)} mm and sink the head to suit',
                3 if q.long in ISO4762 else 2,
                name,
            )
        if q.sink < q.M - 0.05:  # the head stands out of the face
            H = np.concatenate(
                [
                    ring(q.k, q.at, r, q.at[q.k] + q.w * t)
                    for r in (0.3, cp.HEAD[q.M] / 4, cp.HEAD[q.M] / 2)
                    for t in np.linspace(q.sink - q.M + 0.1, min(q.sink, 0) - 0.1, 5)
                ]
            )
            for i in R.near(H):
                if R.P[i].name not in q.names and R.P[i].has(H, 0.1).any():
                    add(
                        'head hits a neighbour',
                        [*q.names, R.P[i].name],
                        f'the head of {q.text} stands {N(q.M - q.sink)} mm out of {P[0].name} and into {R.P[i].name}',
                        f'Sink the head {N(q.M)} mm deep, or give {R.P[i].name} a pocket',
                        1,
                        name,
                    )
        own = [n for n in co.names(R, q.in_way) if n in q.names]
        if own:
            add(
                'screw does not go in',
                q.names,
                f'{own[0]} itself is in the way of {q.text} on its way into its hole',
                f'Open {own[0]} in line with the screw, Ø{N(cp.HEAD[q.M] + 1)}',
                1,
                name,
            )
    # the holes of rails and blocks are known from their makers
    for p in cell.parts:
        f = cell.fact(p)
        if not f:
            continue
        S = [q for q in cell.screws if p.name in q.names and q.spans[q.names.index(p.name)]]
        if not S:
            continue
        if f['head_mm']:  # a rail
            k = int(np.argmax(p.size))
            at = sorted(q.at[k] for q in S)
            pitch = float(f['pitch'])
            off = [v - at[0] - pitch * round((v - at[0]) / pitch) for v in at]
            step = sorted({round(b - a, 1) for a, b in zip(at, at[1:])})
            if max(map(abs, off)) > 0.3:
                add(
                    'rail holes do not match',
                    [p.name, *(n for n in S[0].names if n != p.name)],
                    f'{f["item"]} has a hole every {N(pitch)} mm, the {len(S)} screws stand {" and ".join(N(v) for v in step[:3])} mm apart',
                    f'Put the screws on a raster of {N(pitch)} mm. Order the rail with the first hole at the place on the sheet',
                    1,
                    count=len(S),
                )
            deep = float(f['sunk_mm'])
            for q in S:
                if q.names[0] == p.name and abs(q.sink - deep) > 0.6 and q.bite is not None:
                    bite = q.bite - (q.sink - deep) if q.free >= 0 else q.bite
                    last = by[q.names[-1]]
                    least = (1.0 if re.match(r'[SC]\d', last.material) else 1.35) * q.M
                    add(
                        'head sits higher than drawn',
                        [p.name, *q.names[1:]],
                        f'the heads are drawn {N(q.sink)} mm deep in {f["item"]}, the catalogue says {N(deep)}. {q.text} then has {N(bite)} mm of thread instead of {N(q.bite)}',
                        f'Draw the head at {N(deep)} mm'
                        + (
                            f' and take a longer screw: {N(least)} mm of thread are needed'
                            if bite < least - 0.01
                            else ', the thread is still long enough'
                        ),
                        1 if bite < least - 0.01 else 2,
                    )
        else:  # a block
            T = np.array([q.at for q in S])
            o = [v for v in range(3) if v != S[0].k]
            d = sorted(T[:, v].max() - T[:, v].min() for v in o)
            want = sorted((float(f['pitch']), float(f['across'])))
            if any(abs(a - b) > 0.1 for a, b in zip(d, want)) or S[0].size != f['screw']:
                add(
                    'block holes do not match',
                    [p.name, *(n for n in S[0].names if n != p.name)],
                    f'{f["item"]} has four {f["screw"]}, {N(want[0])} x {N(want[1])} mm apart. Drawn are {len(S)} {S[0].size}, {N(d[0])} x {N(d[1])} mm',
                    'Use the holes of the maker',
                    1,
                    count=len(S),
                )
            elif len(S) < 4:
                add(
                    'block held by too few screws',
                    [p.name, *(n for n in S[0].names if n != p.name)],
                    f'{len(S)} of the four {f["screw"]} of {f["item"]} are used',
                    'Draw all four, or say why two are enough',
                    3,
                )
            if S[0].bite and S[0].bite > float(f['thread_mm']) + 0.3:
                add(
                    'screw too long',
                    [p.name, *S[0].names[:1]],
                    f'{S[0].text} goes {N(S[0].bite)} mm into {f["item"]}, its threads are {N(float(f["thread_mm"]))} mm deep',
                    'Take a shorter one or sink the head less',
                    1,
                    count=len(S),
                )
    # keys
    for i, w in sorted(why.items()):
        q = cell.screws[i - 1]
        own = [n for n in co.names(R, min((m for m, _ in q.ways), key=lambda m: bin(m).count('1'))) if n in q.names]
        hole = N(math.ceil(2 * (co.KEY[q.M][0] * 1.155 + 1.5)) / 2)  # the key fits with 1.5 mm to spare
        if own:
            add(
                'no key reaches',
                q.names,
                f'{" and ".join(own)} itself is in the way of the key for {q.text}, whatever the order',
                f'A hole Ø{hole} through {own[0]} in line with the screw, or a slot from the side',
                1,
                f'row {i} of screws.csv',
            )
            continue
        t = '; '.join(
            f'{R.P[b].name} is in the way'
            + (
                f', and it cannot come later because {" and ".join(dict.fromkeys(n for m in ms for n in co.names(R, m)))} would then be in the way of its own screws'
                if any(ms)
                else ''
            )
            for b, ms in w
        )
        add(
            'no key reaches',
            [*q.names, *(R.P[b].name for b, _ in w)],
            f'{q.text}: no order of assembly found. {t}',
            f'A hole Ø{hole} through {" and ".join(R.P[b].name for b, _ in w)} in line with the screw, or screw from the other side',
            1,
            f'row {i} of screws.csv',
        )
    # ---------------------------------------------------------------- holes in the metal of each part
    for p in made:
        if p.make == 'cast' and p.material == 'mineral':
            continue
        H = [h for h in p.holes if h.kind != 'head'] + [h for h in p.holes if h.kind == 'head']
        for h in H:
            t = np.linspace(h.a + 0.3, h.b - 0.3, 3) if h.b - h.a > 0.8 else [(h.a + h.b) / 2]
            say = {
                'thread': f'thread {h.screw.size}',
                'clear': f'hole Ø{N(h.d)} for {h.screw.size}',
                'head': f'pocket Ø{N(h.d)} for the head of {h.screw.size}',
            }[h.kind]
            wall = {'thread': max(0.8, 0.25 * h.M), 'clear': 0.8, 'head': 0.5}[h.kind]
            Q = [
                np.concatenate([ring(h.k, h.c, h.d / 2 + e, v) for v in t]) for e in (0.03, wall - 0.01)
            ]  # a wall of just this size is not less than it
            # a pocket for a head may be a slot that is drawn open to one side
            slot = lambda q: np.any([c.has(q) for c in p.cut if not c.rod] or [np.zeros(len(q), bool)], axis=0)
            share = [(p.has(q) | slot(q)).mean() if h.kind == 'head' else p.has(q).mean() for q in Q]
            place = spot(p, h.screw.to(0))
            if share[0] < 0.985:
                add(
                    'hole breaks out',
                    [p.name],
                    f'{say}: {1 - share[0]:.0%} of its wall is missing',
                    (
                        'Move the screw further into the metal'
                        if h.kind != 'head'
                        else 'Move the screw, or mill the pocket open to the edge and say so'
                    ),
                    1 if h.kind == 'thread' else 2,
                    place,
                )
            elif share[1] < 0.985:
                add(
                    'thin wall beside a hole',
                    [p.name],
                    f'{say}: less than {N(wall)} mm of metal beside it',
                    'Move the screw a little',
                    2,
                    place,
                )
            # can a drill get there through the part itself?
            r = h.d / 2 - 0.1
            before = p.has(
                np.concatenate(
                    [ring(h.k, h.c, r, v) for v in np.arange(h.a - 1.0, p.lo[h.k], -2.0)] or [np.zeros((1, 3)) + 1e9]
                )
            ).any()
            after = p.has(
                np.concatenate(
                    [ring(h.k, h.c, r, v) for v in np.arange(h.b + 1.0, p.hi[h.k], 2.0)] or [np.zeros((1, 3)) + 1e9]
                )
            ).any()
            entry, exit_ = (before, after) if h.w > 0 else (after, before)
            # the pocket of the head opens the way for the hole behind it
            if h.kind != 'head' and any(o.kind == 'head' and o.screw is h.screw for o in p.holes) and p.make != 'bar':
                entry = entry and any(
                    True
                    for o in p.holes
                    if o.kind == 'head'
                    and o.screw is h.screw
                    and p.has(ring(h.k, h.c, r, (o.a - 1.0) if h.w > 0 else (o.b + 1.0))).any()
                )
            if entry and (exit_ or not h.through or h.kind == 'head'):
                other = [
                    o
                    for o in p.holes
                    if o is not h
                    and o.k == h.k
                    and np.allclose(
                        o.c[[v for v in range(3) if v != h.k]], h.c[[v for v in range(3) if v != h.k]], atol=0.05
                    )
                    and o.d >= h.d - 0.01
                ]
                if not other:
                    add(
                        'no way for the drill',
                        [p.name],
                        f'{say}: the part itself is in the way of the drill',
                        'Open the part in line with the hole, or drill it before the part is welded or bent',
                        1 if p.make == 'mill' else 2,
                        place,
                    )
        for a, b in itertools.combinations(H, 2):
            if a.screw is b.screw:
                continue
            a, b = sorted((a, b), key=lambda h: (h.kind, h.M, h.screw.i))
            d = apart(a, b)
            if d is not None and d < 0.4:
                add(
                    'two holes meet',
                    [p.name],
                    f'the {SAY[a.kind]} of {a.screw.size} and the {SAY[b.kind]} of {b.screw.size} '
                    + ('cut into each other' if d < 0 else f'are {N(d)} mm apart'),
                    'Move one of the two screws',
                    1 if 'thread' in (a.kind, b.kind) and d < 0 else 2,
                    f'{spot(p, a.screw.to(0))} and {spot(p, b.screw.to(0))}',
                )
        # bores
        for h in p.bores:
            if p.make not in cp.CUT or h.open and h.fit == '':
                continue
            blind = []
            for w, end in ((-1, h.a), (1, h.b)):
                way = np.arange(end + w * 0.5, (p.lo if w < 0 else p.hi)[h.k], w * 1.5)
                blind.append(
                    len(way) > 0 and p.has(np.concatenate([ring(h.k, h.c, h.d / 2 - 0.3, v) for v in way])).any()
                )
            if all(blind) and not h.near.startswith('groove'):  # a groove is turned from inside
                add(
                    'bore closed at both ends',
                    [p.name],
                    f'bore Ø{N(h.name)}, {N(h.b - h.a)} long: metal of the part stands before both ends',
                    'Make the bore open to one side at its full width, or make the part in two pieces',
                    1,
                    spot(p, [h.c[v] if v != h.k else h.a for v in range(3)]),
                )
            for other, how in {(b, w) for b, w, _ in cell.ties[p.name] if CLAMPED.search(w) and b in by}:
                q = by[other]
                steps = np.arange(h.a + 0.5, h.b, 1.0)
                if not any(q.has(ring(h.k, h.c, h.d / 2 - 1, v)).all() for v in steps):  # it is not in this bore
                    continue
                if all(p.has(ring(h.k, h.c, h.d / 2 + 0.3, v, FINE)).all() for v in steps):
                    add(
                        'clamp without a slit',
                        [p.name, other],
                        f'"{how}", and the bore Ø{N(h.name)} is a closed ring: tightening the screws does not press on {other}',
                        'Cut a slit through one side and set a screw across it, or split the part into two halves',
                        1 if h.d >= 30 else 2,
                        spot(p, [h.c[v] if v != h.k else h.a for v in range(3)]),
                    )
            if h.b - h.a > 10 * h.d and h.d < 20:
                add(
                    'deep bore',
                    [p.name],
                    f'bore Ø{N(h.name)}, {N(h.b - h.a)} deep, that is {(h.b - h.a) / h.d:.0f} times its width',
                    'Drill from both ends or buy it deep drilled',
                    3,
                )
        for q in p.pockets:
            pocket(cell, p, q, add)
        if solid and solid[p.name]['pieces'] > 1:
            add(
                'part falls apart',
                [p.name],
                f'its shapes make {solid[p.name]["pieces"]} pieces that do not touch',
                'Join the shapes, or list the pieces as parts of their own',
                1,
            )
        if solid:
            kg = solid[p.name]['volume'] * cp.DENSITY[p.material] * 1e-6
            if abs(kg - p.listed_kg) > max(0.02, 0.12 * kg):
                add(
                    'mass on the list is wrong',
                    [p.name],
                    f'parts.csv says {p.listed_kg:.3g} kg, the shape without its holes has {kg:.3g} kg',
                    'Let the list take the mass from the shape',
                    3,
                )
        for m in cp.OWN_THREAD.finditer(p.note + ' | ' + ' | '.join(h for _, h, _ in cell.ties[p.name])):
            if (
                float(m[2]) > 3
                or fix.said(p, m[0])
                or any(h.fit == cp.IN_WORDS + f'M{m[1]} x {m[2]}' for h in p.bores + p.pins)
            ):  # M6 x 50 is a screw and not a thread
                continue
            add(
                'thread only in words',
                [p.name],
                f'M{m[1]} x {m[2]} is named, the shape has a plain round there',
                'Name length and place of the thread in the shape',
                2,
            )
        for said in (t for t in re.split(r'[,.;] ', p.note) if SHAPE.search(t) and not fix.said(p, t.strip())):
            add(
                'shape only in words',
                [p.name],
                f'the note says "{said.strip()}". Compare the sheet with it: the shapes of the cell are boxes and rounds only',
                'Add it to the shapes, or write its sizes into the note',
                2,
            )
    # ---------------------------------------------------------------- what holds the parts
    welded = {}
    for r in cell.held:
        if re.search('weld(?!ed nut)', r['how']) and r['by'] in by:
            a, b = welded.setdefault(r['part'], {r['part']}), welded.setdefault(r['by'], {r['by']})
            a |= b
            for n in a:
                welded[n] = a
    drawn = {(r['part_a'], r['part_b']) for r in fix.welds}
    seams = [(r['part'], r['by']) for r in cell.held if re.search('weld(?!ed nut)', r['how']) and r['by'] in by]
    for g in {id(g): g for g in welded.values()}.values():
        if all(q in drawn for q in seams if q[0] in g):
            continue
        names = sorted(g, key=lambda n: by[n].no)
        add(
            'weld without a drawing',
            names[:4] + ([f'{len(names) - 4} more'] if len(names) > 4 else []),
            f'{len(names)} parts are welded together. Size and order of the welds are on no sheet, and the sheets show the finished sizes, without metal to spare for milling after the weld',
            'Draw the welded group with its welds and add 2 mm to the faces that are milled afterwards',
            2,
        )
    for i in free:
        add(
            'held by nothing',
            [R.P[i].name],
            'no chain of screws and holds ties it to the shelf or the floor',
            'Say what holds it',
            1,
        )
    inner = {(r['part'], r['by']) for r in cell.held}
    for r in cell.held:
        a, b = by[r['part']], by.get(r['by'])
        if cp.NAMED.search(r['how']) and not (b and a.bought and b.bought) and 'cast in' not in r['how']:
            pair = {a.name, b.name if b else ''}
            if any(pair <= set(q.names) for q in cell.screws) or (r['part'], r['by']) in fix.of:
                continue
            if b and any(t[3] == b.name for c in a.pockets for t in c['play']):
                continue  # it runs in a slot that is drawn
            n = re.search(
                r'\b(' + '|'.join(cp.WORDS) + r')\b(?=[^,]*\b(?:M\d|screw|rivet|pin|anchor|strap|bracket|angle|clip))',
                r['how'],
            )
            add(
                'fixing only in words',
                [a.name, r['by']],
                f'"{r["how"]}": no hole on any sheet, because no list says where',
                'Add the screws or pins to the cell',
                2,
                count=cp.WORDS[n[1]] if n else 1,
            )
        if b and np.any(np.maximum(a.lo - b.hi, b.lo - a.hi) > 1.0):
            d = float(np.max(np.maximum(a.lo - b.hi, b.lo - a.hi)))
            add(
                'held but not touching',
                [a.name, b.name],
                f'"{r["how"]}", but {N(d)} mm of air lie between the two',
                'Move them together or name the part that really holds it',
                2 if cp.NAMED.search(r['how']) else 3,
            )
    shafts = C.defaultdict(list)
    for p in cell.parts:  # bearings
        if not (p.bought and 'bearing' in p.material and p.add[0].rod):
            continue
        q = p.add[0]
        seat = next((h for m in made for h in m.bores if h.k == q.k and h.near == p.name), None)
        if seat is None:
            continue
        held = []
        for w in (-1, 1):
            end, stop = (q.lo[q.k], q.hi[q.k])[w > 0], False
            for _ in range(6):  # through the next bearing or spacer to what stands behind it
                T = np.concatenate([ring(q.k, q.c, q.r - 0.8, end + w * e) for e in (0.4, 1.2, 2.0)])
                hit = [
                    m
                    for m in cell.parts
                    if m is not p
                    and np.all((m.lo < T.max(0) + 0.1) & (m.hi > T.min(0) - 0.1))
                    and m.has(T).mean() > 0.12
                ]
                if not hit:
                    break
                same = next(
                    (
                        m
                        for m in hit
                        if m.add[0].rod and m.add[0].k == q.k and abs(m.add[0].r - q.r) < 0.3 and m.add[0].inner
                    ),
                    None,
                )
                if not same:
                    stop = True
                    break
                end = (same.lo[q.k], same.hi[q.k])[w > 0]
            held.append(stop)
        shafts[p.name] = held, seat
        # the free end of a shaft that gets warm: its bearing has to slide in the bore, and the shaft holds the ring inside on both sides
        slides = any(r['part'] == p.name and r['by'] == seat.part.name and r['how'].startswith('slides in its bore when') for r in cell.held)  # fmt: skip
        kept = any(r['by'] == p.name and re.match(r'between its .+ and (the nut|a ring)', r['how']) for r in cell.held)
        if not any(held) and not (slides and kept):
            hard = re.search(r'bearing 7', p.material)
            add(
                'bearing can creep along its bore',
                [p.name, seat.part.name],
                f'{p.material}: no step, ring or cover on either side, only the fit {seat.fit} holds it'
                + (', and this kind has to be clamped at both ends' if hard else ''),
                'Leave a step of 1 mm at one end of the bore and hold the other end with a ring or a plate',
                1 if hard else 2,
            )
    return together(L + fix.bad)


def apart(a, b):
    """Metal between two holes of one part, or None if they do not come near."""
    if a.k == b.k:
        o = [v for v in range(3) if v != a.k]
        if min(a.b, b.b) - max(a.a, b.a) < 0.1:
            return None
        return math.dist(a.c[o], b.c[o]) - (a.d + b.d) / 2
    k = 3 - a.k - b.k
    if not (a.a - b.d / 2 < b.c[a.k] < a.b + b.d / 2 and b.a - a.d / 2 < a.c[b.k] < b.b + a.d / 2):
        return None
    return abs(a.c[k] - b.c[k]) - (a.d + b.d) / 2


def drilled(p, q, k, side):
    """Has a drill along k taken this corner of the pocket away?"""
    at = {v: (q['lo'] if s < 0 else q['hi'])[v] for v, s in side.items()}
    return any(
        c.rod
        and c.k == k
        and math.hypot(*(c.c[v] - at[v] for v in at)) < c.r - 0.05
        and c.lo[k] < q['lo'][k] + 0.1
        and c.hi[k] > q['hi'][k] - 0.1
        for c in p.cut
    )


def pocket(cell, p, q, add):
    """Which way a cutter gets into it, and how round its corners may be."""
    size = q['hi'] - q['lo']
    open_ = [d for d, f in q['wall'].items() if f < 0.02]
    # a side that is mostly open lets the cutter in as well
    wide = [d for d, f in q['wall'].items() if f < 0.6]
    say = ' x '.join(N(v) for v in size)
    if p.make not in cp.CUT:
        return
    where = spot(p, q['lo'])
    tube = p.make == 'bar' and any((k, -1) in open_ and (k, 1) in open_ for k in range(3))
    q['tube'] = tube
    if tube or 'tube' in p.note:
        return
    if not wide:
        add(
            'closed pocket',
            [p.name],
            f'hollow {say} with metal on all six sides',
            'Open it to one side, or make the part in two pieces',
            1,
            where,
        )
        return
    best = None
    for k, w in wide:
        i, j = [v for v in range(3) if v != k]
        corners = [(s, t) for s in (-1, 1) for t in (-1, 1) if q['wall'][i, s] >= 0.3 and q['wall'][j, t] >= 0.3]
        corners = [c for c in corners if not drilled(p, q, k, {i: c[0], j: c[1]})]
        deep = size[k] if corners else 0
        if best is None or deep < best[0]:
            best = deep, k, w, corners
    deep, k, w, corners = best
    if not corners:
        return
    i, j = [v for v in range(3) if v != k]
    least = max(1.0, deep / 10)  # a cutter reaches five times its width
    room = min(size[i], size[j]) / 2
    allowed = 0
    for R in RADII:
        if R > room + 0.01:
            break
        g = np.array(
            [(u, v) for u in np.linspace(0.05, R, 9) for v in np.linspace(0.05, R, 9) if math.hypot(R - u, R - v) > R]
        )
        P = []
        for s, t in corners:
            a = (q['lo'][i] + g[:, 0]) if s < 0 else (q['hi'][i] - g[:, 0])
            b = (q['lo'][j] + g[:, 1]) if t < 0 else (q['hi'][j] - g[:, 1])
            for h in np.linspace(q['lo'][k] + 0.3, q['hi'][k] - 0.3, 5):
                T = np.zeros((len(g), 3))
                T[:, i], T[:, j], T[:, k] = a, b, h
                P.append(T)
        P = np.concatenate(P)
        hit = [
            m.name
            for m in cell.parts
            if m is not p and np.all((m.lo < P.max(0)) & (m.hi > P.min(0))) and m.has(P, 0.05).any()
        ]
        if hit:
            q['in_corner'] = hit
            break
        allowed = R
    q['radius'] = allowed
    if room < least - 0.01:
        add(
            'pocket too narrow for its depth',
            [p.name],
            f'pocket {say}, {N(deep)} deep: a cutter of Ø{N(2 * room)} would stand out {deep / 2 / room:.0f} times its width',
            'Make it wider, open it to another side, or split the part',
            1 if deep > 20 * room else 2,
            where,
        )
    elif allowed < least - 0.01:
        who = ' and '.join(q.get('in_corner', [])[:2])
        made = all(not cell.by[n].bought for n in q.get('in_corner', []))
        do = (
            f'Round the edges of {who} to {N(least)} mm, or drill the corners of the pocket free'
            if made
            else 'Drill the corners of the pocket free, or open it to another side'
        )
        add(
            'sharp inner corner',
            [p.name, *q.get('in_corner', [])[:2]],
            f'pocket {say}: a cutter leaves corners of R{N(least)} or more, and {who} needs less than R{N(next(v for v in RADII if v > allowed))}',
            do,
            2,
            where,
        )
