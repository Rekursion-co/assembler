"""One drawing for every bracket, drive part, sensor holder, slide, unit and feed, made from the finished solid and from the notes in the part tables.

    python sheets.py              all sheets, data/sheets.csv, data/fits.csv and the lathe steps in Parts/lathe.csv
    python sheets.py --only=N17   only parts with this in their name, into the folder out/sheets, for a look

Each sheet has three views with hidden lines, every step measured from the lowest corner, and a table with one line for each bore, thread, outside diameter, taper, slot,
round and slanted face: where it is, from where to where it runs, and its size with fit. The solid says where, the note says which fit or thread. sheetcheck.py reads the
finished sheets back and compares them with the solids. It shares no code with this file."""

import collections as C, concurrent.futures as cf, csv, hashlib, json, math, os, pathlib, re, subprocess, sys, tempfile

sys.dont_write_bytecode = True
import bodies, corners, finish, fits

H = pathlib.Path(__file__).resolve().parents[1]
FC = os.environ.get('FREECAD_PYTHON', r'C:/Program Files/FreeCAD 26.3/bin/python.exe')
WORKERS = int(os.environ.get('SHEET_WORKERS', '3'))
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
N = lambda v: f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) > 0.004 else '0'
# a hole of this size is made for a thread. From M6 up only if the tables name the thread, because 5.0 or 8.5 can be a plain bore
CORE = {
    1.6: 2,
    1.68: 2,
    2.05: 2.5,
    2.1: 2.5,
    2.5: 3,
    2.52: 3,
    3.3: 4,
    3.36: 4,
    4.2: 5,
    5.0: 6,
    5.04: 6,
    6.7: 8,
    6.72: 8,
    6.8: 8,
    8.4: 10,
    8.5: 10,
    10.2: 12,
}
DRILL = {2: 1.6, 2.5: 2.05, 3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0, 8: 6.8, 10: 8.5, 12: 10.2}
CLEAR = {2.2: 2, 2.4: 2, 2.9: 2.5, 3.2: 3, 3.4: 3, 3.5: 3, 4.3: 4, 4.4: 4, 4.5: 4, 5.5: 5, 6.6: 6, 9.0: 8, 11.0: 10}
FIT = re.compile(r'(?<![\d.])(\d+(?:\.\d+)?) ?([HNGF]\d|[hgfmnp]\d)\b')
BAR = [
    3,
    4,
    5,
    6,
    8,
    10,
    12,
    14,
    15,
    16,
    18,
    20,
    22,
    24,
    25,
    28,
    30,
    32,
    35,
    36,
    40,
    45,
    50,
    55,
    60,
    65,
    70,
    75,
    80,
    90,
    100,
    110,
    120,
    130,
    140,
    150,
]
ISSUE = 'Issue B. Not released: checked by calculation only, to be signed by a competent person.'


def parts():
    """Every made part outside the machine folders: its solid, its material, what the tables say about it."""
    out = []
    said, mark = extra(), corners.marks()

    def add(file, key, step, mat, qty, use, text, **k):
        more = said.get(key, []) + [mark[n] for n in [re.sub(r'^([JH]\d{3})_.*', r'\1', key)] if n in mark]
        out.append(dict(file=file, key=key, step=step, mat=mat, qty=int(float(qty or 1)), use=use, text=text, more=more, **k))  # fmt: skip

    screws = C.defaultdict(C.Counter)
    ONE = bodies.blocks()
    part = {q: no for no, L in ONE.items() for q in L}  # brackets that are one part share a sheet
    for r in rd('Stages/fixings.csv'):
        for side in ('clear_part', 'thread_part'):
            L = list(dict.fromkeys(part.get(q, q) for q in re.findall(r'\bJ\d+\b', r[side].split(' of ')[0])))
            for w in L:
                other = '' if len(L) == 1 else ' in this part or in ' + ' or '.join(q for q in L if q != w)
                behind = ' with ' in r[side]  # a spacer plate, 'bed with J047', lets the screw pass
                screws[w][
                    f"M{float(r['M']):g} {'thread' if side == 'thread_part' and not behind else 'through'}{other}"
                ] += 1
    AD = {r['no']: r for r in rd('Stages/adapters.csv')}
    for r in rd('Stages/adapters.csv'):
        if r['no'] and r['size']:
            g = 'S275JR' if r['material'] == 'steel' else 'EN AW-6082-T6'
            name = f"{r['no']}_{r['machine']}_{''.join(c if c.isalnum() or c == '-' else '_' for c in r['item'])}"
            t = (
                'Screw holes: ' + ', '.join(f'{v} x {k}' for k, v in sorted(screws[r['no']].items())) + '.'
                if screws[r['no']]
                else ''
            )
            add(
                'Stages/brackets',
                name,
                f'Stages/{name}.step',
                g,
                1,
                f"{r['machine']}, {r['item']}, axis {r['axis']}. Carries: {r['role']} on {r['to']}"
                + ''.join(
                    f'. In the same part, {q}: {AD[q]["role"]} of {AD[q]["item"]}' for q in ONE.get(r['no'], [])[1:]
                ),
                t,
                kind='bracket',
                size=r['size'],
            )
    for r in rd('Stages/stageparts.csv'):
        first, _, rest = r['note'].partition(',')
        g = 'PETG, printed' if 'PETG' in r['note'] else first
        g = {
            'aluminium': 'EN AW-6082-T6',
            'aluminium 6082': 'EN AW-6082-T6',
            'aluminium 7075': 'EN AW-7075-T6',
            'drawn steel': 'S235 bright flat',
        }.get(g, g)
        if g.startswith('aluminium 8 mm'):
            g = 'EN AW-6082-T6, plate 8 mm'
        elif g.startswith('aluminium'):
            g = 'EN AW-6082-T6, turned' if 'ring' in r['role'] else 'EN AW-6082-T6'
        add(
            'Stages/drives',
            r['name'],
            f"Stages/made/{r['name']}.step",
            g,
            1,
            f"{r['axis']}, {r['item']}, {r['role']}",
            r['note'],
            kind=r['role'],
            size=r['size'],
        )
    for r in rd('Holders/holders.csv'):
        if not r['solid'].startswith('no file'):  # taped, or a unit of its own
            for q in (H / 'Holders').glob(r['no'] + '_*.step'):
                add(
                    'Holders/holders',
                    q.stem,
                    f'Holders/{q.name}',
                    'EN AW-6082-T6' if r['material'].startswith('alum') else r['material'],
                    r['quantity'],
                    f"{r['machine']}, holder of {r['item']} {r['part_number']}",
                    r['fixing'],
                    kind='holder',
                    size=r['size'],
                )
    why = {}
    for f in ('Units/units.json', 'Units/feeds.json', 'Slides/own.json'):
        for m in json.loads((H / f).read_text(encoding='utf-8')):
            why[m['name']] = [m.get('why') or '', *(m.get('notes') or [])]
    for f, to in (
        ('Units/units', 'Units/units'),
        ('Units/feeds', 'Units/feeds'),
        ('Slides/slides', 'Slides/drawings'),
        ('Slides/own', 'Slides/drawings'),
    ):
        for r in rd(f + '.csv'):
            unit = next((v for k, v in why.items() if f"_{k}_" in r['name']), []) or [r.get('remarks', '')]
            add(
                to,
                r['name'],
                f"{f.split('/')[0]}/{r['name']}.step",
                r['material'],
                r.get('number'),
                f"{r['machine']}, {r['item']}, axis {r['axis']}",
                r['note'],
                kind='unit',
                size=r['size'],
                unit=unit,
            )
    return out


def extra():
    """What inputs/sheet_notes.csv adds to a sheet: folds with their flat size, weld sizes, hardness. {part: [sentence]}"""
    out = C.defaultdict(list)
    for r in rd('inputs/sheet_notes.csv'):
        if r['middle_mm']:
            out[r['part']].append(finish.fold_note(float(r['sheet_mm']), float(r['middle_mm']), int(r['folds']), float(r['long_mm'])))  # fmt: skip
        out[r['part']] += [r['text']] if r['text'] else []
    return out


def geometry(P):
    """The features of every solid, by content: only solids that changed are read again."""
    keep = pathlib.Path(tempfile.gettempdir()) / 'a100_sheet_cache'
    keep.mkdir(exist_ok=True)
    code = (H / 'src/partgeo.py').read_bytes()
    name = {}
    for p in P:
        t = re.sub(rb"FILE_NAME\(.*?\);", b'', (H / p['step']).read_bytes(), flags=re.S)
        name[str(H / p['step'])] = keep / (hashlib.sha256(t + code).hexdigest()[:32] + '.json')
    todo = [s for s, f in name.items() if not f.exists()]
    if todo:
        T = pathlib.Path(tempfile.mkdtemp())
        (T / 'list.json').write_text(json.dumps(todo), encoding='utf-8')
        n = max(1, min(WORKERS, len(todo)))
        Q = [
            subprocess.Popen(
                [
                    FC,
                    '-B',
                    '-W',
                    'ignore',
                    str(H / 'src/partgeo.py'),
                    str(i),
                    str(n),
                    str(T / 'list.json'),
                    str(T / f'{i}.json'),
                ],
                stdout=subprocess.DEVNULL,
                stderr=open(T / f'{i}.err', 'w'),
            )
            for i in range(n)
        ]
        if any(q.wait() for q in Q):
            sys.exit('FreeCAD: ' + ' '.join((T / f'{i}.err').read_text()[-300:] for i in range(n)))
        for i in range(n):
            for s, g in json.loads((T / f'{i}.json').read_text()).items():
                name[s].write_text(json.dumps(g))
    return {p['key']: json.loads(name[str(H / p['step'])].read_text()) for p in P}


# ---------------------------------------------------------------- what the features are


def rounds(F):
    """Belt loops and lever ends are drawn as a chain of short flats. They are rounds for whoever makes them: finds the circle that all corners of a chain lie on."""
    rest, E = [], C.defaultdict(list)
    for q in F['slant']:
        k = [i for i in range(3) if abs(q['normal'][i]) < 1e-3]
        if 'round' in q or len(k) != 1 or len(q['at']) != 4:
            rest.append(q)
            continue
        k = k[0]
        i, j = [v for v in range(3) if v != k]
        P = sorted({(p[i], p[j]) for p in q['at']})
        a, b = min(p[k] for p in q['at']), max(p[k] for p in q['at'])
        E[k, a, b].append((P[0], P[-1], q)) if len(P) == 2 else rest.append(q)
    arcs = []
    for (k, a, b), L in E.items():
        near = lambda p, q: math.dist(p, q) < 0.025
        while L:
            ch = [L.pop(0)]
            pts = list(ch[0][:2])
            go = True
            while go:
                go = False
                for e in L:
                    for p, q in (e[:2], e[1::-1]):
                        if near(p, pts[-1]):
                            pts.append(q)
                        elif near(p, pts[0]):
                            pts.insert(0, q)
                        else:
                            continue
                        ch.append(e)
                        L.remove(e)
                        go = True
                        break
                    if go:
                        break
            i = 0
            used = set()
            while i < len(pts) - 2:
                j, best = i + 2, None
                while j < len(pts):
                    c = circle(pts[i], pts[(i + j) // 2], pts[j])
                    if not c or any(abs(math.dist(p, c[:2]) - c[2]) > 0.03 for p in pts[i : j + 1]):
                        break
                    best, j = (c, j), j + 1
                seg = [math.dist(p, q) for p, q in zip(pts[i:], pts[i + 1 : (best[1] if best else i) + 1])]
                if best and best[1] - i >= 3 and max(seg) < 0.45 * best[0][2]:
                    arcs.append((k, a, b, *best[0], pts[i : best[1] + 1], ch))
                    used |= set(range(i, best[1]))
                    i = best[1]
                else:
                    i += 1
            for e in ch:
                m = [
                    q
                    for q in range(len(pts) - 1)
                    if {pts[q], pts[q + 1]} == {e[0], e[1]}
                    or near(pts[q], e[0])
                    and near(pts[q + 1], e[1])
                    or near(pts[q], e[1])
                    and near(pts[q + 1], e[0])
                ]
                if not m or m[0] not in used:
                    rest.append(e[2])
    out = []
    for k, a, b, cx, cy, r, P, ch in arcs:
        i, j = [v for v in range(3) if v != k]
        n = ch[0][2]['normal']
        p = ch[0][0]
        hollow = (p[0] - cx) * n[i] + (p[1] - cy) * n[j] < 0
        same = next(
            (
                o
                for o in out
                if o['axis'] == 'xyz'[k]
                and o['a'] == a
                and o['b'] == b
                and o['hollow'] == hollow
                and math.dist(o['c'], (cx, cy)) < 0.06
                and abs(o['d'] / 2 - r) < 0.05
            ),
            None,
        )
        if same:
            same['ends'].append([P[0], P[len(P) // 2], P[-1]])
            same['turn'] = min(360, same['turn'] + 10 * (len(P) - 1) + 10)
            continue
        c = [0.0, 0.0, 0.0]
        cx, cy, r = (
            g if abs(g - v) < 0.021 else v for v, g in ((v, round(v * 10) / 10) for v in (cx, cy, r))
        )  # the corners were rounded to 0.01
        c[i], c[j] = round(cx, 2), round(cy, 2)
        out.append(
            dict(
                axis='xyz'[k],
                x=c[0],
                y=c[1],
                z=c[2],
                c=(cx, cy),
                d=round(2 * r, 2),
                a=a,
                b=b,
                hollow=hollow,
                turn=10 * (len(P) - 1),
                ends=[[P[0], P[len(P) // 2], P[-1]]],
                flats=True,
            )
        )
    return out, rest


def circle(p, q, r):
    (ax, ay), (bx, by), (cx, cy) = p, q, r
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-6:
        return None
    a, b, c = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    x, y = (a * (by - cy) + b * (cy - ay) + c * (ay - by)) / d, (a * (cx - bx) + b * (ax - cx) + c * (bx - ax)) / d
    return x, y, math.dist((x, y), p)


def slots(A):
    """Two half rounds that look away from each other are one slot, and so is a row of holes that run into each other."""
    out, rest = [], []
    G = C.defaultdict(list)
    [G[q['axis'], q['d'], q['a'], q['b']].append(q) for q in A if q['hollow']]
    for (ax, d, a, b), L in G.items():
        k = 'xyz'.index(ax)
        i, j = [v for v in range(3) if v != k]
        c = lambda q: (q['xyz'[i]], q['xyz'[j]])
        way = lambda q: (lambda v: (v[0] / max(1e-9, math.hypot(*v)), v[1] / max(1e-9, math.hypot(*v))))(
            (q['ends'][0][1][0] - c(q)[0], q['ends'][0][1][1] - c(q)[1])
        )
        todo = list(L)
        while todo:
            q = todo.pop(0)
            row = [q]
            grow = True
            while grow:  # overlapping holes in a row
                grow = False
                for o in todo:
                    if any(0.05 < math.dist(c(o), c(w)) < 0.98 * d for w in row) and (
                        o['turn'] > 184 or q['turn'] > 184 or o['turn'] < 176
                    ):
                        row.append(o)
                        todo.remove(o)
                        grow = True
                        break
            if len(row) == 1 and 150 <= q['turn'] <= 200:
                w = way(q)
                f = []
                for o in todo:
                    if 150 <= o['turn'] <= 200:
                        v = (c(o)[0] - c(q)[0], c(o)[1] - c(q)[1])
                        L_ = math.hypot(*v)
                        u = way(o)
                        if L_ > 0.05 and (v[0] * w[0] + v[1] * w[1]) / L_ < -0.99 and u[0] * w[0] + u[1] * w[1] < -0.99:
                            f.append((L_, id(o), o))
                if f:
                    o = min(f)[2]
                    todo.remove(o)
                    row = [q, o]
            if len(row) > 1:
                far = max(((math.dist(c(p), c(r)), c(p), c(r)) for p in row for r in row), key=lambda v: v[0])
                out.append(dict(axis=ax, d=d, a=a, b=b, p=min(far[1:]), q=max(far[1:])))
            else:
                rest.append(q)
    return out, rest + [q for q in A if not q['hollow']]


def named(text, hole):
    return [(float(v), c) for v, c in FIT.findall(text) if c[0].isupper() == hole and int(c[1:]) < 12]


def size(d, text, hole, deep=99.0, through=False):
    """What is written for a round: fit, thread, screw it lets pass, or the plain diameter."""
    near = [(abs(d - v - sum(fits.limits(v, c)) / 2000), v, c) for v, c in named(text, hole) if abs(v - d) < 0.06]
    if near:  # one shaft can have two fits of the same size, then the solid is a little thinner at the looser one
        _, v, c = min(near)
        return f'Ø{v:g} {c} ({fits.text(v, c)})'
    if hole and d in CORE and (re.search(rf'\bM{CORE[d]:g}\b', text) or CORE[d] < 6 and deep >= 0.55 * CORE[d]):
        M = CORE[d]
        t = deep if through else max(1.0, deep - 0.5)
        return f'M{M:g}-6H, thread {N(t)} long, drill {DRILL[M]:g}'
    r = round(d, 1)
    if hole and 0.015 < d - r < 0.035:
        return f'Ø{r:g} H7 ({fits.text(r, "H7")})'
    if hole and r in CLEAR and abs(d - r) < 0.011:
        return f'Ø{N(d)} for M{CLEAR[r]:g}'
    return f'Ø{N(d)}'


def rows(F, text):
    """The lines of the table. Each: number, axis, two coordinates of the middle, from, to, what."""
    R = []
    arcs, slant = rounds(F)
    slot, arcs = slots(F['arc'] + arcs)

    def add(kind, q, what, **k):
        ax = 'xyz'.index(q['axis'])
        c = [q[v] for v in 'xyz']
        R.append(
            dict(
                n=len(R) + 1,
                kind=kind,
                axis=q['axis'],
                at=[None if i == ax else c[i] for i in range(3)],
                a=q['a'],
                b=q['b'],
                what=what,
                **k,
            )
        )

    L = F['size']
    slit = [q for q in arcs if q['turn'] >= 300 and not q['hollow']]
    arcs = [q for q in arcs if q not in slit]
    thru = lambda q: q['a'] < 0.02 and q['b'] > L['xyz'.index(q['axis'])] - 0.02
    outer = re.findall(r'\bM([\d.]+)(x[\d.]+)? thread (?:below|behind|outside)', text)
    for q in sorted(F['pin'], key=lambda q: (q['axis'], q['x'], q['y'], q['z'], q['a'])):
        w = size(q['d'], text, False)
        both = [(v, c) for v, c in named(text, False) if abs(v - q['d']) < 0.004]
        if (
            len({c for _, c in both}) == 2 and sum(abs(o['d'] - q['d']) < 0.06 for o in F['pin']) == 1
        ):  # one length sits in two parts
            up, low = min(fits.limits(v, c)[0] for v, c in both), max(fits.limits(v, c)[1] for v, c in both)
            w = (
                ' and '.join(f'Ø{v:g} {c} ({fits.text(v, c)})' for v, c in dict.fromkeys(both))
                + f': turn it to {up / 1000:g}/{low / 1000:g}, that is right for both'
            )
        for M, fine in outer:
            if abs(float(M) - q['d']) < 0.06 and q['a'] == min(
                o['a'] for o in F['pin'] if o['axis'] == q['axis'] and o['d'] == q['d']
            ):
                w = f"M{M}{fine}-6g, thread outside, {N(q['b'] - q['a'])} long"
        add('outside', q, 'outside ' + w, d=q['d'])
    for q in slit:
        add('outside', q, 'outside ' + size(q['d'], text, False) + ', with a slit', d=q['d'])
    same = lambda p, q: p['axis'] == q['axis'] and all(abs(p[v] - q[v]) < 0.03 for v in 'xyz')

    def head(q, w):
        small = [
            o
            for o in F['hole']
            if o is not q
            and same(o, q)
            and o['d'] < q['d']
            and (abs(o['a'] - q['b']) < 0.02 or abs(o['b'] - q['a']) < 0.02)
        ]
        if (
            small
            and w.startswith('Ø')
            and ' H' not in w
            and round(small[0]['d'], 1) in CLEAR
            and q['d'] < 2.6 * CLEAR[round(small[0]['d'], 1)]
        ):
            return w.split(' for ')[0] + ' for the head'
        return w

    for q in F['hole']:
        w = size(q['d'], text, True, q['b'] - q['a'], thru(q))
        add('hole', q, head(q, w) + (', through' if thru(q) else ''), d=q['d'])
    for q in arcs:
        if q['hollow'] and q['turn'] > 184:
            add(
                'open hole',
                q,
                head(q, size(q['d'], text, True, q['b'] - q['a'], thru(q)))
                + (', through' if thru(q) else '')
                + ', open at the side',
                d=q['d'],
            )
    for q in F['cone']:
        v = 2 * math.degrees(math.atan2(abs(q['d0'] - q['d1']) / 2, q['b'] - q['a']))
        add(
            'taper',
            q,
            ('countersink ' if q['hollow'] else 'taper ') + f"Ø{N(q['d0'])} to Ø{N(q['d1'])}, {v:.0f} degrees",
            d0=q['d0'],
            d1=q['d1'],
        )
    for q in slot:
        ax = 'xyz'.index(q['axis'])
        i, j = [v for v in range(3) if v != ax]
        R.append(
            dict(
                n=len(R) + 1,
                kind='slot',
                axis=q['axis'],
                at=[None if v == ax else round((q['p'][v == j] + q['q'][v == j]) / 2, 2) for v in range(3)],
                a=q['a'],
                b=q['b'],
                d=q['d'],
                p=q['p'],
                q=q['q'],
                what=f"slot {N(q['d'])} wide, round ends, their middles at {'xyz'[i]} {N(q['p'][0])} {'xyz'[j]} {N(q['p'][1])} and {'xyz'[i]} {N(q['q'][0])} {'xyz'[j]} {N(q['q'][1])}",
            )
        )
    for q in arcs:
        if not (q['hollow'] and q['turn'] > 184):
            add(
                'round',
                q,
                f"{'inside' if q['hollow'] else 'outside'} round R{N(q['d'] / 2)}, {q['turn']:.0f} degrees",
                d=q['d'],
            )
    for q in slant:
        n = [abs(v) for v in q['normal']]
        P = [tuple(p) for p in q['at']]
        k = [i for i in range(3) if n[i] < 1e-3]
        if 'round' in q:
            p, r = q['ends']
            deep = math.dist(p, r)
            w = size(q['round'], text, q['hollow'], deep) if q['round'] else 'cone'
            lean = math.degrees(math.acos(min(1, max(abs(v) for v in q['normal']))))
            to = 'xyz'[max(range(3), key=lambda v: abs(q['normal'][v]))]
            R.append(
                dict(
                    n=len(R) + 1,
                    kind='other',
                    what=f"{'bore' if q['hollow'] else 'round'} {w}, leans {lean:.1f} degrees to {to}, its middle runs from ({N(p[0])}, {N(p[1])}, {N(p[2])}) to ({N(r[0])}, {N(r[1])}, {N(r[2])})",
                )
            )
        elif len(set(P)) < 2 or len(set(P)) == 2 and len(k) == 1 and len({p[k[0]] for p in P}) == 1:
            continue  # the flat bottom of a hole that leans has one corner only, the ring at the end of a pipe that leans has two at one height
        elif len(k) == 1:
            k = k[0]
            i, j = [v for v in range(3) if v != k]
            Q = sorted({(p[i], p[j]) for p in P})
            a, b = min(p[k] for p in P), max(p[k] for p in P)
            v = math.degrees(math.atan2(abs(Q[-1][1] - Q[0][1]), abs(Q[-1][0] - Q[0][0])))
            R.append(
                dict(
                    n=len(R) + 1,
                    kind='slanted',
                    axis='xyz'[k],
                    at=[None if v_ == k else round((Q[0][v_ == j] + Q[-1][v_ == j]) / 2, 2) for v_ in range(3)],
                    a=a,
                    b=b,
                    p=Q[0],
                    q=Q[-1],
                    what=f"slanted face, corners {'xyz'[i]} {N(Q[0][0])} {'xyz'[j]} {N(Q[0][1])} and {'xyz'[i]} {N(Q[-1][0])} {'xyz'[j]} {N(Q[-1][1])}, {v:.1f} degrees to {'xyz'[i]}",
                )
            )
        else:
            R.append(
                dict(
                    n=len(R) + 1,
                    kind='other',
                    what='face slanted in two directions, corners (x, y, z) '
                    + ' '.join(f'({N(p[0])}, {N(p[1])}, {N(p[2])})' for p in P),
                )
            )
    for t, L_ in C.OrderedDict(
        (q['kind'], [o for o in F['other'] if o['kind'] == q['kind']]) for q in F['other']
    ).items():
        for q in L_:
            b = q['box']
            where = ', '.join(f"{'xyz'[i]} {N(b[i])} to {N(b[i + 3])}" for i in range(3))
            word = {'Toroid': f"round groove or fillet R{N(q['r'])}", 'Sphere': f"ball face R{N(q['r'])}"}.get(
                t, 'curved face, shape from the STEP file'
            )
            R.append(dict(n=len(R) + 1, kind='other', what=f'{word}, lies in {where}'))
    return R


# ---------------------------------------------------------------- the steps at the lathe


HALF = 'half of the disc milled off'


def turned(F, mat):
    """The axis of a part that is turned from round bar, or nothing."""
    L = F['size']
    for k in range(3):
        i, j = [v for v in range(3) if v != k]
        P = [
            q
            for q in F['pin'] + [q for q in F['arc'] if q['turn'] >= 300 and not q['hollow']]
            if q['axis'] == 'xyz'[k] and abs(q['xyz'[i]] - L[i] / 2) < 0.06 and abs(q['xyz'[j]] - L[j] / 2) < 0.06
        ]
        if P and abs(max(q['d'] for q in P) - max(L[i], L[j])) < 0.35 and abs(L[i] - L[j]) < 0.35:
            return k
        if P and 'turned' in mat:  # with pins that stand out of it
            return k
    return None


def lathe(F, R, p):
    """What to do at the lathe and after it, in order."""
    k = turned(F, p['mat'])
    # a disc that is turned whole and loses one half at the mill: its middle is not the middle of what is left
    half = (
        next((r for r in R if r['kind'] == 'round' and r['what'].endswith('180 degrees')), None)
        if HALF in p['mat']
        else None
    )
    if half:
        k = 'xyz'.index(half['axis'])
    if (
        k is None
        or any(w in p['mat'] for w in ('printed', 'sheet', 'rolled', 'folded', 'bent'))
        or 'rubber' in p['mat']
        and 'turned' not in p['mat']
    ):
        return []
    L = F['size'][k]
    ax = 'xyz'[k]
    i, j = [v for v in range(3) if v != k]
    c = half['at'] if half else [v / 2 for v in F['size']]
    mid = (
        lambda r: r.get('axis') == ax
        and r['at'][i] is not None
        and abs(r['at'][i] - c[i]) < 0.06
        and abs(r['at'][j] - c[j]) < 0.06
    )
    out = [r for r in R if r['kind'] == 'outside' and mid(r)]
    if half:
        out.append(half | dict(kind='outside', what=f"Ø{N(half['d'])}"))
    out.sort(key=lambda r: r['a'])
    ins = sorted(
        (
            r
            for r in R
            if r['kind'] in ('hole', 'open hole', 'taper')
            and mid(r)
            and not (r['kind'] == 'taper' and not r['what'].startswith('counter'))
        ),
        key=lambda r: (r['a'], r.get('d', 0)),
    )
    tap = [r for r in R if r['kind'] == 'taper' and mid(r) and r['what'].startswith('taper')]
    done = {r['n'] for r in out + ins + tap}
    big = max(out, key=lambda r: r['d'])
    D = big['d']
    ground = re.search(r'h[69]\b', p['mat']) or 'ground' in p['mat'] and len({r['d'] for r in out}) == 1
    tube = re.match(r'.*(tube|bush)', p['mat'])
    bar = next((s for s in BAR if s >= D - 0.011), D)
    fit = lambda r: re.search(r' [hgfmnpHNGF]\d ', r['what'] + ' ')
    vc = (
        200 if p['mat'][:2] in ('EN', 'PO') or 'alu' in p['mat'] or 'brass' in p['mat'] or 'bronze' in p['mat'] else 120
    )
    rpm = lambda d: int(round(min(2000, 1000 * vc / math.pi / max(d, 1)), -1))
    S = []
    name = lambda r: r['what'].replace('outside ', '').replace(', through', '')
    run = lambda r: f"{N(r['a'])} to {N(r['b'])}"
    if tube:
        S.append(f"Take {p['mat']}, cut {N(L + 1)} long. Face both ends to {N(L)}. Break the edges")
        for r in out + ins + tap:
            S.append(f"Check line {r['n']}: {name(r)} from {run(r)}")
        S = S[:1] + ([] if len(out) == 1 and len(ins) <= 1 else S[1:])
        S[0] += '. ' + '; '.join(f"line {r['n']}: {name(r)} from {run(r)}" for r in out + ins)
        S = S[:1]
    elif ground:
        S.append(
            f"Ground rod Ø{N(D)}. Cut {N(L + 1)} long, face both ends to {N(L)}, chamfer 0.5. Do not turn the outside: line {', '.join(str(r['n']) for r in out if r['d'] == D)}"
        )
        for r in out:
            if r['d'] != D:
                S.append(f"Turn line {r['n']}: {name(r)} from {run(r)}")
        for r in ins + tap:
            S.append(f"Centre, then line {r['n']}: {name(r)} from {run(r)}")
    else:
        dry = bar - D < 0.02
        right = [r for r in out if r['b'] > big['b'] + 0.02]
        left = [r for r in out if r['a'] < big['a'] - 0.02]
        bore_a = [r for r in ins if r['a'] < 0.02 and r['b'] < L - 0.02]
        # the first end is the one with more work on it
        first_low = len(left) + len(bore_a) > len(right) + len([r for r in ins if r['b'] > L - 0.02 and r['a'] > 0.02])
        end = lambda low: f"{ax} = {'0' if low else N(L)}"
        one = 'one clamping' in p['text']
        both = [r for r in out if fit(r)]
        centres = any(r in left for r in both) and any(r in right for r in both)
        S.append(f"Saw round bar Ø{bar:g}, {N(L + 3)} long. {p['mat'].split(',')[0]}")
        S.append(f"Clamp with the end {end(first_low)} outwards. Face it" + (', centre drill' if centres else ''))
        mine = sorted((left if first_low else right), key=lambda r: -r['d'])
        if not dry:
            S.append(
                f"Turn line {big['n']}: {name(big)} from {run(big)}, about {rpm(D)} rpm"
                + ('' if one or not (left if not first_low else right) else ', as far as the jaws allow')
            )
        else:
            S.append(f"Line {big['n']}: {name(big)} from {run(big)} stays as the bar comes")
        finish = []
        for r in mine:
            if centres and fit(r):
                S.append(f"Turn line {r['n']} to 0.5 mm over: {name(r)} from {run(r)}, about {rpm(r['d'])} rpm")
                finish.append(r)
            else:
                S.append(f"Turn line {r['n']}: {name(r)} from {run(r)}, about {rpm(r['d'])} rpm")
        through = [r for r in ins if r['a'] < 0.02 and r['b'] > L - 0.02]
        near = [r for r in ins if r not in through and ((r['a'] + r['b'] < L) == first_low)]
        far = [r for r in ins if r not in through and r not in near]
        seat = [r for r in ins if fit(r)]
        tight = one or len({r['what'] for r in seat}) == 1 and len(seat) > 1
        inner = sorted(
            through + near + (far if tight else []),
            key=lambda r: (r.get('d', max(r.get('d0', 0), r.get('d1', 0))), r['a']),
        )
        for r in inner:
            w = name(r)
            behind = r in far
            how = (
                'Drill and tap'
                if w.startswith('M')
                else (
                    'Countersink'
                    if w.startswith('count')
                    else 'Drill and bore' if fit(r) or r.get('d', 0) > 13 else 'Drill'
                )
            )
            S.append(
                f"{how} line {r['n']}: {w} from {run(r)}"
                + (', from the same side with a boring bar, so that both seats line up' if behind else '')
            )
        later = [r for r in out if r not in mine and r is not big]
        S.append(
            f"Turn the part round, soft jaws on {'the outside' if not mine else name(mine[0]).split(' (')[0]}, run-out 0.02 at most. Face to {N(L)}"
            + (', centre drill' if centres else '')
        )
        for r in sorted(later, key=lambda r: -r['d']):
            if centres and fit(r):
                S.append(f"Turn line {r['n']} to 0.5 mm over: {name(r)} from {run(r)}")
                finish.append(r)
            else:
                S.append(f"Turn line {r['n']}: {name(r)} from {run(r)}")
        for r in [] if tight else sorted(far, key=lambda r: r.get('d', 0)):
            w = name(r)
            how = (
                'Drill and tap'
                if w.startswith('M')
                else (
                    'Countersink'
                    if w.startswith('count')
                    else 'Drill and bore' if fit(r) or r.get('d', 0) > 13 else 'Drill'
                )
            )
            S.append(f"{how} line {r['n']}: {w} from {run(r)}")
        for r in tap:
            S.append(f"Turn line {r['n']}: {name(r)} from {run(r)}")
        if finish:
            S.append(
                'Between centres, in one go, finish '
                + '; '.join(f"line {r['n']}: {name(r)} from {run(r)}" for r in finish)
                + '. Measure warm parts only after they have cooled'
            )
    rest = [r for r in R if r['n'] not in done]
    m = re.search(r'with ([\d.]+) mm rubber', p['mat'])
    if m:  # the bar is turned smaller, the drawn size is that of the rubber
        core = D - 2 * float(m[1])
        i_ = next(i for i, s in enumerate(S) if s.startswith((f"Turn line {big['n']}:", f"Line {big['n']}:")))
        S[i_] = f"Turn the core to Ø{N(core)}, rough, from {run(big)}. The rubber makes up the rest"
        S.append(
            f"Degrease the core, put on the rubber, {m[1]} mm all round, let it cure. Then grind it on an arbor, line {big['n']}: {name(big)} from {run(big)}"
        )
    pins = [r for r in rest if ' pins ' in p['mat'] and re.match(r'outside|round Ø', r['what'])]
    if pins:
        S.append('Drill for the pins and press them in: line ' + ', '.join(str(r['n']) for r in pins))
        rest = [r for r in rest if r not in pins]
    if rest:
        S.append('Then at the mill: line ' + ', '.join(str(r['n']) for r in rest))
    if half:
        e = max((i, j), key=lambda v: abs(F['size'][v] / 2 - c[v]))  # the way in which half of it is gone
        low = c[e] < F['size'][e] / 2
        S.append(
            f"Last, mill half of the disc off: line {half['n']}, from {run(half)}, stays only from {'xyz'[e]} = {N(c[e] if low else 0)} to {N(F['size'][e] if low else c[e])}. The hub stays round"
        )
    return S


# ---------------------------------------------------------------- drawing

PT = 72 / 25.4
SCALES = [
    (10, '10:1'),
    (5, '5:1'),
    (4, '4:1'),
    (3, '3:1'),
    (2, '2:1'),
    (1.5, '1.5:1'),
    (1, '1:1'),
    (0.75, '3:4'),
    (0.5, '1:2'),
    (1 / 3, '1:3'),
    (0.25, '1:4'),
    (0.2, '1:5'),
    (0.1, '1:10'),
    (0.05, '1:20'),
]
X0, Y1, WIDE, HIGH = 28, 806, 700, 760  # room for the three views
TX, TW = 748, 414  # the column with the text


def spread(P, gap, lo, hi):
    """Places for labels: as near to their own place as the gap allows."""
    if (len(P) - 1) * gap > hi - lo:
        return None
    G = [[p, p, [i]] for i, p in enumerate(P)]
    at = list(P)
    for _ in range(300):
        go = False
        for i in range(len(at) - 1):
            d = gap - (at[i + 1] - at[i])
            if d > 0.01:
                at[i] -= d / 2
                at[i + 1] += d / 2
                go = True
        at[0], at[-1] = max(at[0], lo), min(at[-1], hi)
        if not go:
            break
    for i in range(len(at) - 1):
        at[i + 1] = max(at[i + 1], at[i] + gap)
    if at[-1] > hi:
        for i in range(len(at) - 1, 0, -1):
            at[i] = min(at[i], hi - gap * (len(at) - 1 - i))
        for i in range(len(at) - 1, 0, -1):
            at[i - 1] = min(at[i - 1], at[i] - gap)
    return at


def wrap(t, n):
    out = ['']
    for w in t.split():
        if len(out[-1]) + len(w) + 1 > n and out[-1]:
            out.append('')
        out[-1] += (' ' if out[-1] else '') + w
    return out


def sheet(doc, p, F, R, S):
    import fitz

    L = F['size']
    page = doc.new_page(width=1190.6, height=841.9)
    first = page.number + 1
    sh = page.new_shape()  # everything goes into one stream, that keeps the file small
    red, grey, black = (0.72, 0, 0), (0.45, 0.45, 0.45), (0, 0, 0)
    sc, said = next(
        ((s, n) for s, n in SCALES if (L[0] + L[1]) * s * PT <= WIDE - 130 and (L[2] + L[1]) * s * PT <= HIGH - 130),
        SCALES[-1],
    )
    if (L[0] + L[1]) * sc * PT > WIDE - 130 or (L[2] + L[1]) * sc * PT > HIGH - 130:
        sc = min((WIDE - 130) / (L[0] + L[1]), (HIGH - 130) / (L[2] + L[1])) / PT
        said = f'1:{1 / sc:.3g}'
    k = sc * PT
    ox, oy = X0 + 38, Y1 - 44
    place = {(0, 2): (ox, oy), (0, 1): (ox, oy - L[2] * k - 62), (1, 2): (ox + L[0] * k + 58, oy)}
    turn_ = turned(F, p['mat'])
    for v in F['views']:
        i, j = v['i'], v['j']
        x0, y0 = place[i, j]
        at = lambda a, b: fitz.Point(x0 + a * k, y0 - b * k)
        for lines, w, dash in ((v['hidden'], 0.3, '[2 1.4] 0'), (v['seen'], 0.8, None)):
            if not lines:
                continue
            for q in lines:
                sh.draw_polyline([at(*c) for c in q])
            sh.finish(width=w, color=black if w > 0.5 else grey, dashes=dash, closePath=False, lineJoin=1, lineCap=1)
        sh.insert_text(
            (x0, y0 - L[j] * k - (30 if turn_ is not None and turn_ in (i, j) else 10)),
            v['name'],
            fontsize=6.5,
            color=grey,
        )
        for q, side in ((i, 0), (j, 1)):
            lev = sorted({0.0, round(L[q], 2), *(e for e in F['level'][q] if 0 <= e <= L[q] + 0.01)})
            pos = [(x0 + e * k) if side == 0 else (y0 - e * k) for e in lev]
            if side:
                pos, lev = pos[::-1], lev[::-1]
            if len(pos) > 1:
                pos, lev = [a for n, a in enumerate(pos)], lev
            a0, a1 = (x0 - 22, x0 + L[i] * k + 24) if side == 0 else (y0 - L[j] * k - 20, y0 + 16)
            new = None
            for fs in (6.0, 5.0, 4.2):
                new = spread(pos, fs * 1.12, a0, a1)
                if new:
                    break
            for e, a, b in zip(lev, pos, new or pos):
                if not new and e not in (lev[0], lev[-1]):
                    continue
                if side == 0:
                    sh.draw_polyline([(a, y0 + 1.5), (a, y0 + 4), (b, y0 + 10), (b, y0 + 12)])
                    sh.insert_text(
                        (b + fs * 0.33, y0 + 13 + fitz.get_text_length(N(e), 'helv', fs)), N(e), fontsize=fs, rotate=90
                    )
                else:
                    sh.draw_polyline([(x0 - 1.5, a), (x0 - 4, a), (x0 - 10, b), (x0 - 12, b)])
                    sh.insert_text(
                        (x0 - 13.5 - fitz.get_text_length(N(e), 'helv', fs), b + fs * 0.35), N(e), fontsize=fs
                    )
            sh.finish(width=0.25, color=grey, closePath=False)
        kk = 3 - i - j
        seen = []
        for r in R:
            if r.get('axis') != 'xyz'[kk] or r.get('at') is None:
                continue
            c = at(r['at'][i], r['at'][j])
            s_ = 2.2
            sh.draw_line(c + (-s_, 0), c + (s_, 0))
            sh.draw_line(c + (0, -s_), c + (0, s_))
            sh.finish(width=0.35, color=red)
            q = c + (2.4, -2.4)
            while any(abs(q.x - w.x) < 6 and abs(q.y - w.y) < 5 for w in seen):
                q = q + (0, -5.2)
            seen.append(q)
            sh.insert_text(q, str(r['n']), fontsize=5.5, color=red)
        if turn_ is not None and turn_ in (i, j) and R:
            o = [r for r in R if r['kind'] == 'outside' and r['axis'] == 'xyz'[turn_]]
            along = turn_ == i
            pos = [((x0 + (r['a'] + r['b']) / 2 * k) if along else (y0 - (r['a'] + r['b']) / 2 * k)) for r in o]
            od = sorted(range(len(o)), key=lambda n: pos[n])
            new = spread(
                [pos[n] for n in od], 6.6, *((x0 - 10, x0 + L[i] * k + 60) if along else (y0 - L[j] * k - 20, y0 + 20))
            )
            for n, b in zip(od, new or []):
                r = o[n]
                w = r['what'].replace('outside ', '').split(' (')[0].split(',')[0]
                if along:
                    sh.insert_text((b + 2, y0 - L[j] * k - 5), w, fontsize=5.5, color=red, rotate=90)
                else:
                    sh.insert_text((x0 + L[i] * k + 5, b + 2), w, fontsize=5.5, color=red)
    # the text
    T = [('b', p['key'].replace('_', ' '))]
    T += [('n', t) for t in wrap(f"{p['mat']}. {p['qty']} off. {p['use']}", 98)]
    T += [('n', t) for t in wrap(p['text'], 98)] if p['text'] else []
    T += [('n', w) for t in p.get('more', []) for w in wrap(t, 98)]
    for t in p.get('unit', []):
        T += [('g', w) for w in wrap('Unit: ' + t, 98)] if t else []
    T += [
        ('n', f"Finish: {finish.part(p['file'], p['key'], p['mat'], p['text'])}"),
        ('n', f'Scale {said}, sheet A3. View from above over view from the front (third angle)'),
        ('c', ''),
        ('c', f"Size {N(L[0])} x {N(L[1])} x {N(L[2])}"),
    ]
    for q in range(3):
        lev = sorted({0.0, round(L[q], 2), *(e for e in F['level'][q])})
        T += [('c', f"Faces across {'xyz'[q]} at " + w) for w in wrap('  '.join(N(e) for e in lev), 82)]
    if R:
        T += [('c', ''), ('r', f"{'No':>3} {'along':<5} {'middle':<27} {'from':>7} {'to':>7}  what")]
    for r in R:
        if r.get('axis'):
            c = ' '.join(f"{'xyz'[q]} {N(v):<11}" for q, v in enumerate(r['at']) if v is not None)
            h = f"{r['n']:>3} {r['axis']:<5} {c:<27} {N(r['a']):>7} {N(r['b']):>7}  "
        else:
            h = f"{r['n']:>3} -     "
        w = wrap(r['what'], 99 - len(h) if len(h) < 60 else 45)
        T.append(('c', h + w[0]))
        T += [('c', ' ' * len(h) + '| ' + t) for t in w[1:]]
    if S:
        T += [('c', ''), ('h', 'Lathe')]
        for n, s in enumerate(S, 1):
            w = wrap(s, 92)
            T.append(('n', f'{n}. {w[0]}'))
            T += [('n', '    ' + t) for t in w[1:]]
    foot(sh, p)
    y, x = 36, TX
    for t, w in T:
        if y > 786:
            if page.number + 1 == first or x > 700:
                sh.commit()
                page = doc.new_page(width=1190.6, height=841.9)
                sh = page.new_shape()
                sh.insert_text((40, 30), p['key'].replace('_', ' ') + ', continued', fontsize=11, fontname='hebo')
                foot(sh, p)
                x, y = 40, 52
            else:
                x, y = x + 560, 52
        fs, font, col, step = dict(
            b=(12, 'hebo', black, 16),
            n=(7, 'helv', black, 9),
            g=(6.5, 'heit', grey, 8.4),
            c=(6.6, 'cour', black, 8.6),
            r=(6.6, 'cobo', red, 9),
            h=(8, 'hebo', black, 11),
        )[t]
        if t == 'b' and fitz.get_text_length(w, font, fs) > TW:
            fs = fs * TW / fitz.get_text_length(w, font, fs)
        if w:
            sh.insert_text((x, y), w, fontsize=fs, fontname=font, color=col)
        y += step if w else 4
    sh.commit()
    return first


def foot(sh, p):
    sh.insert_text(
        (28, 826),
        'mm, from the lowest corner of the part. General tolerance ISO 2768-mK, threads 6H, faces Ra 3.2, seats with a fit Ra 0.8, edges broken 0.2 to 0.5. General notes: last page. '
        + ISSUE,
        fontsize=6.3,
        color=(0.35, 0.35, 0.35),
    )


def book(job):
    """All sheets of one PDF."""
    import fitz

    f, Q, G, out = job
    index, steps, tight, doc = [], [], [], fitz.open()
    for p in Q:
        F = G[p['key']]
        R = rows(F, p['text'] + ' | ' + p['mat'])
        S = lathe(F, R, p)
        n = sheet(doc, p, F, R, S)
        steps += [dict(part=p['key'], step=i, what=s) for i, s in enumerate(S, 1)]
        what = [r['what'] for r in R]
        for r in R:  # for the inspection plan
            for m in re.finditer(r'Ø([\d.]+) ([HNGFhgfmnp]\d+) \(', r['what']):
                up, low = fits.limits(float(m[1]), m[2])
                tight.append(
                    dict(
                        part=p['key'],
                        file=f + '.pdf',
                        page=n,
                        line=r['n'],
                        quantity=p['qty'],
                        size=m[1],
                        fit=m[2],
                        upper_mm=up / 1000,
                        lower_mm=low / 1000,
                        inside=int(m[2][0].isupper()),
                        a=N(r['a']) if 'a' in r else '',
                        b=N(r['b']) if 'b' in r else '',
                    )
                )
        index.append(
            dict(
                part=p['key'],
                file=f + '.pdf',
                page=n,
                kind=p['kind'],
                material=p['mat'],
                quantity=p['qty'],
                lines=len(R),
                holes=sum(r['kind'] in ('hole', 'open hole') for r in R),
                threads=sum('-6H' in w for w in what),
                fits=sum(bool(re.search(r'Ø[\d.]+ [HNGFhgfmnp]\d ', w)) for w in what),
                lathe_steps=len(S),
            )
        )
    finish.page(doc, f in ('Stages/brackets', 'Holders/holders'))
    doc.set_metadata(dict(title=f, creationDate='', modDate=''))
    (out / f).parent.mkdir(parents=True, exist_ok=True)
    doc.save(out / (f + '.pdf'), garbage=3, deflate=True, no_new_id=True)
    return (
        index,
        steps,
        tight,
        f"{f}.pdf: {len(Q)} parts, {len(doc)} pages, {(out / (f + '.pdf')).stat().st_size / 1e6:.1f} MB",
    )


def make(P, G, out):
    wrong = [f"{k}: {F['error']}" for k, F in G.items() if 'error' in F]
    if wrong:
        sys.exit(f'{len(wrong)} solids cannot be read, first {wrong[0]}')
    files = C.OrderedDict()
    [files.setdefault(p['file'], []).append(p) for p in P]
    J = [(f, Q, {p['key']: G[p['key']] for p in Q}, out) for f, Q in files.items()]
    index, steps, tight = [], [], []
    with cf.ProcessPoolExecutor(min(WORKERS, len(J))) as ex:
        for a, b, c, t in ex.map(book, J):
            index += a
            steps += b
            tight += c
            print(t)
    return index, steps, tight


def save(p, R):
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, R[0], lineterminator='\n')
        w.writeheader()
        w.writerows(R)


def main():
    only = next((a[7:] for a in sys.argv if a.startswith('--only=')), '')
    P = [p for p in parts() if only in p['key']]
    gone = [p['key'] for p in P if not (H / p['step']).exists()]
    if gone:
        sys.exit(f'{len(gone)} solids are missing, first {gone[:3]}. Build them first: bash rebuild.sh')
    out = H.parent / 'out/sheets' if only else H
    index, steps, tight = make(P, geometry(P), out)
    save(out / 'data/sheets.csv', index)
    tight and save(out / 'data/fits.csv', tight)
    steps and save(out / 'Parts/lathe.csv', steps)
    print(
        f"{len(index)} parts | holes {sum(r['holes'] for r in index)} | threads {sum(r['threads'] for r in index)} | fits {sum(r['fits'] for r in index)} | turned {sum(r['lathe_steps'] > 0 for r in index)}"
    )


if __name__ == '__main__':
    main()
