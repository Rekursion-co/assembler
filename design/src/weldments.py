"""Sheet and route of every welded part: cut the pieces with metal to spare, weld, let the stress out, then mill the datum and the faces that carry something, then the holes.

    python weldments.py            Parts/weldments.pdf, Parts/weld_route.csv, data/weldments.csv, and one face program for each clamping into Programs/
    python weldments.py --check    reads sheets, route and programs back
    python weldments.py --test     plants faults, each must be noticed

How far a face can move is taken from ISO 13920 (1996), the general tolerances of welded parts: class A for lengths (1 mm up to 400, 2 mm up to 1000) and angles (20 minutes, that
is 5.8 mm on a metre), class E for flat faces (1 mm up to 400, 1.5 mm up to 1000). To be compared with a bought copy of the 2023 issue. Each face that is milled after the
welding gets at least that much metal. Whether a real part keeps inside these classes shows the first one: every part is measured before it is milled, see step "Measure".
No oven: at the 200 degrees and more that take the stress out, 6082-T6 loses its strength. Rough milling, loosening and a night of rest take its place.
"""

import collections as C, csv, json, math, pathlib, re, sys

sys.dont_write_bytecode = True
import cutlist, finish, programs as P

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
f = P.f
TILT = math.tan(math.radians(20 / 60))
LENGTH = lambda v: 1.0 if v <= 400 else 2.0 if v <= 1000 else 3.0
FLAT = lambda v: 0.5 if v <= 120 else 1.0 if v <= 400 else 1.5 if v <= 1000 else 2.0
CARRIES = ('screw', 'plain slide', 'contact land', 'ball bearing', 'bond')
REACH = 110.0  # an upright that stands higher than this above the face, within the radius of the spindle nose, keeps the mill away
D_MILL = 25.0
OVER, MEASURE, LOOSEN, CLAMP, SHIM = (
    0.5,
    6.0,
    10.0,
    8.0,
    6.0,
)  # mm left by the rough cut, then minutes for each. Assumed, not measured
half = lambda v: math.ceil(v * 2 - 1e-6) / 2
NAME = lambda i: 'ABCDEFGHIJKLMNOP'[i]


def parts():
    """Every welded part with its pieces, seams, faces and holes, all in mm from the lowest corner of the finished part."""
    S = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))
    W = C.OrderedDict()
    [W.setdefault((r['machine'], r['part']), []).append(r) for r in rd('data/welds.csv')]
    ways = C.defaultdict(lambda: [[], []])
    for m, r, lo, hi, hs, b in P.items():
        if (m, r['no']) in W and 'after welding' in r['name']:
            ways[m, r['no']][r['name'].endswith('by hand')] += hs
    out = []
    for (m, no), seams in W.items():
        r = next(q for q in rd(f'Machines/{m}/parts.csv') if q['no'] == no)
        Q = {p['id']: p for p in S[m]['parts']}
        ids = r['ids'].split()
        box = {
            i: (
                [Q[i]['centre'][k] - Q[i]['size'][k] / 2 for k in range(3)],
                [Q[i]['centre'][k] + Q[i]['size'][k] / 2 for k in range(3)],
            )
            for i in Q
        }
        lo = [min(box[i][0][k] for i in ids) for k in range(3)]
        hi = [max(box[i][1][k] for i in ids) for k in range(3)]
        rel = lambda p: [round(p[k] - lo[k], 3) for k in range(3)]
        A = {
            i: dict(id=i, letter=NAME(n), name=Q[i]['name'], lo=rel(box[i][0]), hi=rel(box[i][1]))
            for n, i in enumerate(ids)
        }
        # faces that carry another part
        F = {}

        def pad(i, k, s, a, b, why):
            at = A[i]['hi'][k] if s > 0 else A[i]['lo'][k]
            e = F.setdefault((i, k, s), dict(piece=i, k=k, s=s, at=at, pads=[], why=set()))
            e['pads'].append(
                [max(A[i]['lo'][q], a[q]) if q != k else at for q in range(3)]
                + [min(A[i]['hi'][q], b[q]) if q != k else at for q in range(3)]
            )
            e['why'].add(why)

        named = set()
        for j in rd(f'Machines/{m}/joints.csv'):
            a, b = j['part_a'], j['part_b']
            if (
                (a in A) == (b in A)
                or j['type'] not in CARRIES
                or a not in box
                or b not in box
                or j.get('replaced') == 'yes'
            ):
                continue
            i, o = (a, b) if a in A else (b, a)
            named.add(j['key'])
            ov = [min(box[i][1][k], box[o][1][k]) - max(box[i][0][k], box[o][0][k]) for k in range(3)]
            k = min(range(3), key=lambda q: ov[q])
            pad(i, k, 1 if Q[o]['centre'][k] > Q[i]['centre'][k] else -1, rel(box[o][0]), rel(box[o][1]), Q[o]['name'])
        for h in ways[m, no][0] + ways[m, no][1]:
            t = h['joint'].split('-')[-1]
            k = 'xyz'.index(h['axis'])
            if (
                h['joint'] in named or h['part'] not in A or re.match(r'E\d', t)
            ):  # sensors have slots and are set by hand
                continue
            s = -1 if float(h['into']) > 0 else 1
            p = rel([float(h[c]) for c in 'xyz'])
            if abs(p[k] - (A[h['part']]['hi'][k] if s > 0 else A[h['part']]['lo'][k])) < 0.05:
                pad(
                    h['part'],
                    k,
                    s,
                    [v - 8 for v in p],
                    [v + 8 for v in p],
                    'bracket' if t.startswith('BR') else h['joint'].replace(m + '-', 'joint '),
                )
        # the datum: the outer side of the whole part with the largest area that carries it
        L = [hi[k] - lo[k] for k in range(3)]
        area = C.Counter()
        for (i, k, s), e in F.items():
            if abs(e['at'] - (L[k] if s > 0 else 0)) < 0.05:
                area[k, s] += sum(math.prod(max(0, q[3 + v] - q[v]) for v in range(3) if v != k) for q in e['pads'])
        dk, ds = max(area, key=lambda v: (area[v], v == (2, -1))) if area else (2, -1)
        base = max(
            (i for i in ids if abs((A[i]['hi'][dk] - L[dk]) if ds > 0 else A[i]['lo'][dk]) < 0.05),
            key=lambda i: math.prod(A[i]['hi'][v] - A[i]['lo'][v] for v in range(3) if v != dk),
        )
        # which piece hangs on which, from the datum on
        near, back = {base: 0}, {}
        J = []
        for s in seams:
            a, b = A[s['id_a']], A[s['id_b']]
            c = [max(a['lo'][k], b['lo'][k]) for k in range(3)], [min(a['hi'][k], b['hi'][k]) for k in range(3)]
            k = min(range(3), key=lambda q: c[1][q] - c[0][q])
            J.append(
                dict(
                    a=s['id_a'],
                    b=s['id_b'],
                    k=k,
                    lo=c[0],
                    hi=c[1],
                    throat=float(s['throat_mm']),
                    length=float(s['seam_mm']),
                    load=s['load_N'],
                    safety=s['safety'],
                )
            )
        go = True
        while go:
            go = False
            for j in J:
                for u, v in ((j['a'], j['b']), (j['b'], j['a'])):
                    if u in near and v not in near:
                        near[v], back[v], go = near[u] + 1, j, True
        # seams from the inside to the outside, each next one as far as possible from the last, so that the pulls cancel
        mid = [v / 2 for v in L]
        c = lambda j: [(a + b) / 2 for a, b in zip(j['lo'], j['hi'])]
        order, last = [], None
        for lev in sorted({max(near.get(j['a'], 9), near.get(j['b'], 9)) for j in J}):
            todo = [j for j in J if max(near.get(j['a'], 9), near.get(j['b'], 9)) == lev]
            while todo:
                j = (
                    min(todo, key=lambda j: math.dist(c(j), mid))
                    if last is None
                    else max(todo, key=lambda j: math.dist(c(j), last))
                )
                todo.remove(j)
                order.append(j)
                last = c(j)
        for n, j in enumerate(order, 1):
            j['no'] = f'S{n}'
        # the metal to spare on each face, and whether the mill gets there
        F.setdefault((base, dk, ds), dict(piece=base, k=dk, s=ds, at=L[dk] if ds > 0 else 0.0, pads=[], why={'datum'}))
        for (i, k, s), e in F.items():
            p = A[i]
            size = [p['hi'][v] - p['lo'][v] for v in range(3)]
            e['datum'] = i == base and (k, s) == (dk, ds)
            if i == base and k == dk:
                move, how = FLAT(max(size)), 'flatness class E'
            elif i == base:
                move, how = 0.5, 'edge of the base, sawn'
            else:
                u = back[i]['k'] if i in back else dk
                root = (back[i]['lo'][u] + back[i]['hi'][u]) / 2 if i in back else 0
                arm = (
                    max(abs(p['hi'][u] - root), abs(p['lo'][u] - root))
                    if u != k
                    else max(size[v] for v in range(3) if v != k) / 2
                )
                far = abs(e['at'] - (L[dk] if ds > 0 else 0)) if k == dk else abs(e['at'] - mid[k]) * 2
                move, how = LENGTH(far) + TILT * arm, f'length class A {LENGTH(far):g} + 20 minutes over {arm:.0f} mm'
            e['move'], e['how'] = round(move, 2), how
            e['way'], e['why'] = 'mill', sorted(e['why'])
            e['spots'] = spots(A, e, L)
            stand = max((q['up'] for q in e['spots']), default=0)
            if stand > REACH and not e['datum']:
                e['way'] = 'shim'
            top = i == base and k == dk and not e['datum']
            e['spare'] = (
                0.0 if e['way'] == 'shim' or top and stand > 0 and len(ids) > 1 and stand > REACH else half(move)
            )
        out.append(
            dict(
                machine=m,
                part=no,
                name=r['name'],
                grade=r['grade'],
                finish=r['finish'],
                kg=float(r['kg']),
                L=[round(v, 3) for v in L],
                lo=lo,
                hi=hi,
                pieces=list(A.values()),
                base=base,
                datum=(dk, ds),
                seams=order,
                faces=sorted(F.values(), key=lambda e: (not e['datum'], e['k'], -e['s'], e['at'])),
                mill=ways[m, no][0],
                hand=ways[m, no][1],
            )
        )
    for w in out:
        for p in w['pieces']:
            p['size'] = [round(p['hi'][k] - p['lo'][k], 3) for k in range(3)]
            p['blank'] = [
                round(p['size'][k] + sum(e['spare'] for e in w['faces'] if e['piece'] == p['id'] and e['k'] == k), 2)
                for k in range(3)
            ]
        rho = 7.85e-6 if w['grade'][:2] == 'S2' else 2.7e-6
        w['more_kg'] = sum((math.prod(p['blank']) - math.prod(p['size'])) * rho for p in w['pieces'])
        w['clamps'] = clampings(w)
    return out


def spots(A, e, L):
    """The areas to mill on one face: the whole face when little stands on it, else one area for each part that sits there."""
    p, k, s = A[e['piece']], e['k'], e['s']
    i, j = [v for v in range(3) if v != k]
    own = [p['lo'][i], p['lo'][j], p['hi'][i], p['hi'][j]]
    up = lambda q: (q['hi'][k] - e['at']) if s > 0 else (e['at'] - q['lo'][k])
    stand = [(q, up(q)) for q in A.values() if q['id'] != p['id'] and up(q) > 0.05]
    areas = (
        [own]
        if not stand or not e['pads']
        else [
            [max(own[0], q[i] - 2), max(own[1], q[j] - 2), min(own[2], q[3 + i] + 2), min(own[3], q[3 + j] + 2)]
            for q in e['pads']
        ]
    )
    done, out = [], []
    for a in sorted(areas, key=lambda a: -(a[2] - a[0]) * (a[3] - a[1])):
        if (
            a[2] - a[0] > 1
            and a[3] - a[1] > 1
            and not any(
                b[0] <= a[0] + 0.01 and b[1] <= a[1] + 0.01 and b[2] >= a[2] - 0.01 and b[3] >= a[3] - 0.01
                for b in done
            )
        ):
            done.append(a)
            w = [
                h
                for q, h in stand
                if q['lo'][i] < a[2] + P.NOSE
                and q['hi'][i] > a[0] - P.NOSE
                and q['lo'][j] < a[3] + P.NOSE
                and q['hi'][j] > a[1] - P.NOSE
            ]
            out.append(dict(area=[round(v, 2) for v in a], up=round(max(w, default=0.0), 1)))
    return out


def clampings(w):
    """The sides the tool comes from, datum first. In each: the faces to mill, then the holes."""
    G = C.OrderedDict()
    dk, ds = w['datum']
    G[dk, ds] = [[], 0]
    for e in w['faces']:
        if e['way'] == 'mill':
            G.setdefault((e['k'], e['s']), [[], 0])[0].append(e)
    for h in w['mill']:
        G.setdefault(('xyz'.index(h['axis']), -1 if float(h['into']) > 0 else 1), [[], 0])[1] += 1
    rest = sorted((q for q in G if q != (dk, ds)), key=lambda q: (q != (dk, -ds), q))
    return [
        dict(
            k=q[0],
            s=q[1],
            faces=G[q][0],
            holes=G[q][1],
            file=f"{w['machine']}/{w['part']}_{'xyz'[q[0]]}{'p' if q[1] < 0 else 'n'}",
        )
        for q in [(dk, ds), *rest]
    ]


# ---------------------------------------------------------------- the face programs


def tracks(w, c, e):
    """Straight cuts of the 25 mm mill over the areas of one face, in table coordinates of programs.py. Keeps clear of everything that stands above the face."""
    a, b = [v for v in range(3) if v != c['k']]
    r = D_MILL / 2
    stand = [
        q
        for q in w['pieces']
        if q['id'] != e['piece'] and ((q['hi'][c['k']] - e['at']) if c['s'] > 0 else (e['at'] - q['lo'][c['k']])) > 0.05
    ]
    more = {
        q['id']: max([4.0 * 1.42] + [x['spare'] for x in w['faces'] if x['piece'] == q['id']]) for q in stand
    }  # the seam at its foot, or its metal to spare
    keep = [
        (
            q['lo'][a] - more[q['id']] - r - 0.5,
            q['lo'][b] - more[q['id']] - r - 0.5,
            q['hi'][a] + more[q['id']] + r + 0.5,
            q['hi'][b] + more[q['id']] + r + 0.5,
        )
        for q in stand
    ]
    out = []
    for s in e['spots']:
        x0, y0, x1, y1 = s['area']
        flip = x1 - x0 < y1 - y0
        if flip:
            x0, y0, x1, y1 = y0, x0, y1, x1
        n = max(1, math.ceil((y1 - y0 - 0.55 * D_MILL) / (0.7 * D_MILL)) + 1) if y1 - y0 > 0.9 * D_MILL else 1
        ys = (
            [(y0 + y1) / 2]
            if n == 1
            else [y0 + 0.28 * D_MILL + (y1 - y0 - 0.56 * D_MILL) * q / (n - 1) for q in range(n)]
        )
        for q, y in enumerate(ys):
            row = [(x0 - 0.3 * D_MILL, x1 + 0.3 * D_MILL)]
            for u in keep:
                u = (u[1], u[0], u[3], u[2]) if flip else u
                if u[1] < y < u[3]:
                    row = [v for p, g in row for v in ((p, min(g, u[0])), (max(p, u[2]), g)) if v[1] - v[0] > 0.5]
            for p, g in row[:: -1 if q % 2 else 1]:
                p, g = (g, p) if q % 2 else (p, g)
                out.append(((y, p), (y, g)) if flip else ((p, y), (g, y)))
        x0, y0, x1, y1 = s['area']
        e_ = 0.3 * D_MILL
        for u in keep:  # once along each side of an upright in this area
            if u[0] < x1 + e_ and u[2] > x0 - e_ and u[1] < y1 + e_ and u[3] > y0 - e_:
                for (p, q), at, ax in (
                    ((u[1], u[3]), u[0], 0),
                    ((u[1], u[3]), u[2], 0),
                    ((u[0], u[2]), u[1], 1),
                    ((u[0], u[2]), u[3], 1),
                ):
                    lim, side = ((y0, y1), (x0, x1)) if ax == 0 else ((x0, x1), (y0, y1))
                    p, q = max(p, lim[0] - e_), min(q, lim[1] + e_)
                    if not side[0] - e_ <= at <= side[1] + e_ or q - p < 0.5:
                        continue
                    L_ = [(p, q)]
                    for v in keep:  # a second upright beside it
                        v = (v[1], v[3], v[0], v[2]) if ax == 0 else (v[0], v[2], v[1], v[3])
                        if v[2] + 0.01 < at < v[3] - 0.01:
                            L_ = [z for g, h in L_ for z in ((g, min(h, v[0])), (max(g, v[1]), h)) if z[1] - z[0] > 0.5]
                    out += [((at, g), (at, h)) if ax == 0 else ((g, at), (h, at)) for g, h in L_]
    return out


def table(w, k, s, p):
    """From the two coordinates of the part to those on the table, the same as in programs.py."""
    (a, sa), (b, sb) = P.VIEW['xyz'[k], -s]
    L = w['L']
    q = dict(zip([v for v in range(3) if v != k], p))
    u, v = (q[a] if sa > 0 else L[a] - q[a]), (q[b] if sb > 0 else L[b] - q[b])
    return (v, L[a] - u) if L[b] > L[a] else (u, v)


def face_program(w, c, tool):
    """Same clamping and same zero as the drill program of this side: X0 Y0 at the lower left corner of the finished part, Z0 at its finished top."""
    vc, fd, _ = next(v for g, v in P.METAL.items() if w['grade'].startswith(g))
    n = min(8000, round(2.5 * vc * 1000 / math.pi / D_MILL, -1))
    F = n * 0.1 * 3  # three edges, 0.1 mm each. Common for a 25 mm mill in aluminium, to be tried on the mill
    L, sec = [], 60.0
    X, Y = [w['L'][v] for v in range(3) if v != c['k']]
    L += [
        '%',
        f"({w['machine']} {w['part']} {w['name'][:30]}, FACES AFTER WELDING)",
        f"(SIDE {'xyz'[c['k']]}{'+' if c['s'] < 0 else '-'}, BLOCK {f(max(X, Y))} X {f(min(X, Y))} X {f(w['L'][c['k']])})",
        '(ZERO AS IN THE DRILL PROGRAM OF THIS SIDE. LEAVE THE PART IN THE CLAMPS)',
        'G21 G17 G40 G49 G80 G90 G94',
        f'(T{tool} MILL {f(D_MILL)} EXTRA LONG)',
        f'T{tool} M6',
        f'S{n:.0f} M3',
        f'G43 H{tool} Z60. M8',
    ]
    H_ = w['L'][c['k']]
    for e in c['faces']:
        z = e['at'] - H_ if c['s'] > 0 else -e['at']  # finished face, from the finished top
        steps = [z + v for v in (OVER, 0.0) if v < e['spare']]
        up = max(
            5 + e['spare'], 15 - z if any(q['up'] for q in e['spots']) or len(e['spots']) > 1 else 0
        )  # over everything on the way to the next cut
        T = tracks(w, c, e)
        for d in steps:
            L.append(f"({'ROUGH' if d > z + 0.01 else 'FINISH'} FACE {f(e['at'])} ON {e['piece']})")
            for p, q in T:
                (x0, y0), (x1, y1) = table(w, c['k'], c['s'], p), table(w, c['k'], c['s'], q)
                L += [
                    f'G0 X{f(x0)} Y{f(y0)}',
                    f'G0 Z{f(z + e["spare"] + 2)}',
                    f'G1 Z{f(d)} F{F / 3:.0f}',
                    f'G1 X{f(x1)} Y{f(y1)} F{F:.0f}',
                    f'G0 Z{f(z + up)}',
                ]
                sec += math.dist((x0, y0), (x1, y1)) / F * 60 + 3 + 2 * up / 100
        L.append('G0 Z15.')  # over everything, before it goes to the next face
    return '\n'.join(L + ['M9', 'G0 Z100. M5', 'G91 G28 Z0', 'G90', 'M30', '%', '']), sec / 60


# ---------------------------------------------------------------- the route


def route(w, minutes):
    """All steps in order, each with station and minutes."""
    ax = lambda k, s: 'xyz'[k] + (' = ' + f(w['L'][k]) if s > 0 else ' = 0')
    dk, ds = w['datum']
    al = w['grade'][:2] != 'S2'
    byl = {p['id']: p['letter'] for p in w['pieces']}
    R = []
    add = lambda st, what, mn: R.append(
        dict(machine=w['machine'], part=w['part'], step=len(R) + 1, station=st, what=what, minutes=round(mn, 1))
    )
    add('SAW', 'Cut the pieces to the blank sizes of the table. No holes, no threads, no bores yet', 0)
    add(
        'BENCH',
        (
            'Brush the seam places with stainless wire and wipe them with acetone, no more than 8 hours before welding'
            if al
            else 'Grind the seam places bright'
        )
        + '. Mark the letters',
        2.0 * len(w['pieces']),
    )
    seam = sum(j['length'] for j in w['seams']) / 1000
    add(
        'WELD',
        f"Clamp piece {byl[w['base']]} flat on the welding table. Set the others with squares. Tack each corner. Check: square within {f(round(TILT * 100, 1))} mm on 100 mm",
        3.0 * len(w['pieces']) + 3,
    )
    add(
        'WELD',
        f"Weld {', '.join(j['no'] for j in w['seams'])} in this order, TIG{', filler 5356' if al else ', filler G3Si1'}. In each seam first two opposite sides, then the other two. {'Wait until the metal is under 100 degrees before the next seam' if al else 'Let it cool to hand warm between seams'}",
        seam * 12 + 3,
    )
    add(
        'WELD',
        'Leave it clamped until it is hand warm. Look at every seam: closed, no crack, no hole. Throat gauge on each',
        5,
    )
    most = max((e['spare'] for e in w['faces']), default=1.0)
    add(
        'INSPECT',
        'Measure: every face of the face table, before any milling, from the datum side. Write down how far it has moved. A face may be off by as much as its metal to spare. More: bend it cold in the press, measure again. A crack: grind out, weld again',
        MEASURE + len(w['faces']),
    )
    n = 0
    for c in w['clamps']:
        t = minutes.get(c['file'], 0)
        side = f"tool from {'above' if (c['k'], c['s']) == (2, 1) else 'the side ' + ax(c['k'], c['s'])}"
        if (c['k'], c['s']) == (dk, ds):
            add(
                'MILL',
                f"Clamp with the datum side {ax(dk, ds)} up, on three supports, shim where it does not touch, do not bend it. Rough the datum to {f(OVER)} mm over: {c['file']}_face.nc, first part",
                CLAMP + t / 2,
            )
            add(
                'REST',
                'Loosen all clamps. Let it lie for a night. The rough cut and the rest let the stress of the seams out',
                LOOSEN,
            )
            add(
                'MILL',
                f"Clamp again lightly. Finish the datum {ax(dk, ds)}: flat within 0.05"
                + (f". Then the {c['holes']} holes of this side: {c['file']}.nc, same clamping" if c['holes'] else ''),
                CLAMP + t / 2,
            )
        else:
            fc = '; '.join(f"{'xyz'[e['k']]} = {f(e['at'])} on {byl[e['piece']]}" for e in c['faces'])
            add(
                'MILL',
                f"Stand it on the datum or on a milled face, {side}. "
                + (f"Mill {fc} to size: {c['file']}_face.nc. " if fc else '')
                + (
                    f"Then the {c['holes']} holes and bores of this side: {c['file']}.nc, same clamping"
                    if c['holes']
                    else ''
                ),
                CLAMP + t,
            )
        n += 1
    seats = [h for h in w['mill'] if h['kind'] in ('bearing bore', 'reamed')]
    if len({h['into'] for h in seats}) > 1:
        add(
            'INSPECT',
            'The bores for one shaft lie in two walls and were made from two sides. Push the ground shaft through both: it must slide by hand. If it binds, find the first bore again with the dial gauge, bore the second one 1 mm over and glue in a ring, bored in line',
            8,
        )
    if w['hand']:
        add(
            'BENCH',
            f"{len(w['hand'])} holes that no machine reaches: angle drill, the fitted part is the jig",
            P.BY_HAND * len(w['hand']),
        )
    shim = [e for e in w['faces'] if e['way'] == 'shim']
    if shim:
        add(
            'BENCH',
            'Faces between uprights stay as rolled: '
            + '; '.join(
                f"{'xyz'[e['k']]} = {f(e['at'])} on {byl[e['piece']]}, for {', '.join(e['why'][:3])}" for e in shim
            )
            + '. Measure their height over the datum when the part goes on and lay shims under it, to 0.05',
            SHIM * sum(len(e['spots']) for e in shim),
        )
    add('FINISH', 'Break the edges, blow out the threads, wash. Finish: ' + w['finish'] + '.', 5)
    add('INSPECT', 'Measure after the inspection plan. Write the movement of the first part into the test record', 5)
    return R


# ---------------------------------------------------------------- the sheet


def draw(doc, w, R):
    import fitz, sheets

    page = doc.new_page(width=1190.6, height=841.9)
    sh = page.new_shape()
    black, grey, red, blue = (0, 0, 0), (0.5, 0.5, 0.5), (0.72, 0, 0), (0, 0.25, 0.6)
    L = w['L']
    k = min(2.5, 520 / (L[0] + L[1]), 590 / (L[2] + L[1]))
    ox, oy = 60, 760
    byl = {p['id']: p['letter'] for p in w['pieces']}
    for a, b, o, name in (
        (0, 2, (ox, oy), 'from the front'),
        (0, 1, (ox, oy - L[2] * k - 60), 'from above'),
        (1, 2, (ox + L[0] * k + 60, oy), 'from the right'),
    ):
        kk = 3 - a - b
        at = lambda u, v: fitz.Point(o[0] + u * k, o[1] - v * k)
        sh.insert_text(at(0, L[b]) + (0, -9), name, fontsize=6.5, color=grey)
        for p in sorted(
            w['pieces'], key=lambda p: p['hi'][kk] if kk != 1 else -p['lo'][kk]
        ):  # those behind first, those in front cover them
            q = fitz.Rect(at(p['lo'][a], p['hi'][b]), at(p['hi'][a], p['lo'][b]))
            sh.draw_rect(q)
            sh.finish(color=black, fill=(0.93, 0.95, 0.98), width=0.7)
        put = []
        for p in w['pieces']:
            q = fitz.Rect(at(p['lo'][a], p['hi'][b]), at(p['hi'][a], p['lo'][b]))
            sh.draw_rect(q)
            sh.finish(color=grey, width=0.3, dashes='[2 1.5] 0')
            t = fitz.Point((q.x0 + q.x1) / 2 - 3, (q.y0 + q.y1) / 2 + 3)
            while any(abs(t.x - v.x) < 8 and abs(t.y - v.y) < 9 for v in put):  # pieces behind each other
                t = t + (0, 9)
            put.append(t)
            sh.insert_text(t, p['letter'], fontsize=9, color=blue)
        for e in w['faces']:  # a red line along each face that is milled afterwards
            if e['k'] == kk or e['way'] != 'mill':
                continue
            p = next(p for p in w['pieces'] if p['id'] == e['piece'])
            u = b if e['k'] == a else a
            s0, s1 = [0, 0], [0, 0]
            for z, v in ((s0, p['lo']), (s1, p['hi'])):
                z[(a, b).index(u)] = v[u]
                z[(a, b).index(e['k'])] = e['at']
            sh.draw_line(at(*s0), at(*s1))
            sh.finish(color=red, width=1.6 if e['datum'] else 1.0)
        n = 0
        for j in w['seams']:
            if j['k'] == kk:
                continue
            m = [(x + y) / 2 for x, y in zip(j['lo'], j['hi'])]
            m[a if j['k'] == b else b] = j['hi'][a if j['k'] == b else b]
            p = at(m[a], m[b])
            q = p + (13, -9 - 8.5 * (n % 5))
            n += 1
            sh.draw_line(p, q)
            sh.draw_line(q, q + (25, 0))
            sh.draw_circle(q, 1.6)
            sh.finish(color=black, width=0.4)
            sh.draw_polyline([q + (11, 0), q + (11, -4.5), q + (15.5, 0)])
            sh.finish(color=black, width=0.5, closePath=False)
            sh.insert_text(q + (1.5, -1.5), f"a{f(j['throat'])}", fontsize=4.8)
            sh.insert_text(q + (17, -1.5), j['no'], fontsize=5)
        for i, side in ((a, 0), (b, 1)):
            lev = sorted({0.0, L[i], *(p['lo'][i] for p in w['pieces']), *(p['hi'][i] for p in w['pieces'])})
            pos = [o[0] + v * k if side == 0 else o[1] - v * k for v in lev]
            if side:
                pos, lev = pos[::-1], lev[::-1]
            new = (
                sheets.spread(
                    pos,
                    6.5,
                    (o[0] if side == 0 else o[1] - L[i] * k) - 20,
                    (o[0] + L[i] * k if side == 0 else o[1]) + 20,
                )
                or pos
            )
            for v, p, q in zip(lev, pos, new):
                if side == 0:
                    sh.draw_polyline([(p, o[1] + 1.5), (p, o[1] + 4), (q, o[1] + 9)])
                    sh.insert_text(
                        (q + 2, o[1] + 11 + fitz.get_text_length(f(v), 'helv', 6)), f(v), fontsize=6, rotate=90
                    )
                else:
                    sh.draw_polyline([(o[0] - 1.5, p), (o[0] - 4, p), (o[0] - 9, q)])
                    sh.insert_text((o[0] - 11 - fitz.get_text_length(f(v), 'helv', 6), q + 2), f(v), fontsize=6)
            sh.finish(color=grey, width=0.25, closePath=False)
    X, y = 660, 40

    def say(t, fs=6.3, bold=False, mono=False, gap=1.32, wide=None):
        nonlocal y
        font = 'cour' if mono else 'hebo' if bold else 'helv'
        n = int((1160 - X) / (fs * (0.6 if mono else 0.485)))
        for i, l in enumerate(sheets.wrap(t, n) if not mono else [t]):
            sh.insert_text((X + (8 if i else 0), y), l, fontsize=fs, fontname=font)
            y += fs * gap

    say(f"{w['machine']} {w['part']} {w['name']}, welded", 12, True)
    al = 'S275JR' if w['grade'][:2] == 'S2' else w['grade']
    say(
        f"Material {al}. Quantity 1. Finished size {' x '.join(f(v) for v in L)} mm, {w['kg']:.2f} kg. Datum: the milled side {'xyz'[w['datum'][0]]} = {f(L[w['datum'][0]]) if w['datum'][1] > 0 else 0}"
    )
    say(
        'All seams: fillet all round, throat as given, quality level C: ISO 5817-C for steel, ISO 10042-C for aluminium. General notes: last page. Welded parts ISO 13920-AE before milling, ISO 2768-mK after. Milled faces flat within 0.05, Ra 3.2. Holes within 0.2 of the datum.'
    )
    say('Issue B. Not released: checked by calculation only, to be signed by a competent person.')
    y += 3
    say('Pieces, mm (blank = with metal to spare)', 7, True)
    say(f"{'':2}{'name':22}{'finished x y z':24}{'blank x y z':24}{'from'}", 5.6, mono=True)
    for p in w['pieces']:
        say(
            f"{p['letter']:2}{p['name'][:21]:22}{' x '.join(f(v) for v in p['size']):24}{' x '.join(f(v) for v in p['blank']):24}{', '.join(f(v) for v in p['lo'])}",
            5.6,
            mono=True,
        )
    y += 3
    say('Seams, in the order of welding', 7, True)
    for j in w['seams']:
        say(
            f"{j['no']:4}{byl[j['a']]}-{byl[j['b']]}  fillet a{f(j['throat'])} all round, {f(j['length'])} long   load {j['load']} N, safety {j['safety']}",
            5.6,
            mono=True,
        )
    y += 3
    say('Faces that carry something', 7, True)
    say(f"{'':3}{'face':14}{'on':4}{'can move':10}{'to spare':10}{'after welding':16}for", 5.6, mono=True)
    for n, e in enumerate(w['faces'], 1):
        how = 'datum, milled' if e['datum'] else 'milled' if e['way'] == 'mill' else 'shims'
        say(
            f"{n:<3}{'xyz'[e['k']] + ('+' if e['s'] > 0 else '-') + ' at ' + f(e['at']):14}{byl[e['piece']]:4}{f(e['move']):10}{f(e['spare']):10}{how:16}{', '.join(e['why'])[:44]}",
            5.6,
            mono=True,
        )
    y += 3
    say('Work steps', 7, True)
    left = [r for r in R]
    while left:
        r = left[0]
        t = f"{r['step']}. {r['station']}: {r['what']}"
        if y + 6 * 1.32 * len(sheets.wrap(t, int((1160 - X) / (6 * 0.485)))) > 812:
            sh.commit()
            page = doc.new_page(width=1190.6, height=841.9)
            sh = page.new_shape()
            X, y = 60, 40
            say(f"{w['machine']} {w['part']} {w['name']}, welded, continued", 12, True)
            X = 60
        say(t, 6)
        left.pop(0)
    say(
        f"Holes: see the hole table of the drawing in Machines/{w['machine']}/drawings.pdf. {len(w['mill'])} by the mill, {len(w['hand'])} by hand, all after welding.",
        6,
    )
    sh.commit()


def make():
    import fitz

    W = parts()
    tools = {(r['kind'], float(r['dia_mm']), r['length']): r['T'] for r in rd('Outlines/tools.csv')}
    tool = tools['mill', D_MILL, 'extra long']
    doc, Rs, D = fitz.open(), [], []
    for w in W:
        mn = {}
        for c in w['clamps']:
            if c['faces']:
                t, mn[c['file']] = face_program(w, c, tool)
                p = H / 'Programs' / (c['file'] + '_face.nc')
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(t, encoding='ascii', errors='replace', newline='\n')
        R = route(w, mn)
        Rs += R
        draw(doc, w, R)
        for n, e in enumerate(w['faces'], 1):
            p = next(p for p in w['pieces'] if p['id'] == e['piece'])
            D.append(
                dict(
                    machine=w['machine'],
                    part=w['part'],
                    face=n,
                    piece=e['piece'],
                    axis='xyz'[e['k']],
                    side='+' if e['s'] > 0 else '-',
                    at=f(e['at']),
                    datum=int(e['datum']),
                    way=e['way'],
                    can_move_mm=e['move'],
                    to_spare_mm=e['spare'],
                    from_=e['how'],
                    carries='; '.join(e['why']),
                    blank=' x '.join(f(v) for v in p['blank']),
                )
            )
    B = [
        dict(
            machine=w['machine'],
            part=w['part'],
            piece=p['id'],
            letter=p['letter'],
            name=p['name'],
            finished=' x '.join(f(v) for v in p['size']),
            blank=' x '.join(f(v) for v in p['blank']),
        )
        for w in W
        for p in w['pieces']
    ]
    finish.page(doc)
    doc.set_metadata(dict(title='Welded parts', creationDate='', modDate=''))
    doc.save(H / 'Parts/weldments.pdf', garbage=3, deflate=True, no_new_id=True)
    for name, X in (
        ('Parts/weld_pieces.csv', B),
        ('Parts/weld_route.csv', Rs),
        ('data/weldments.csv', [{k.rstrip('_'): v for k, v in d.items()} for d in D]),
    ):
        with open(H / name, 'w', newline='', encoding='utf-8') as g:
            q = csv.DictWriter(g, X[0], lineterminator='\n')
            q.writeheader()
            q.writerows(X)
    return W, Rs, len(doc)


# ---------------------------------------------------------------- reading back


def load():
    """What stands on the sheets, in the route and in the programs, read from the files."""
    import fitz

    T = C.defaultdict(str)
    for page in fitz.open(H / 'Parts/weldments.pdf'):
        t = page.get_text()
        if m := re.search(r'^(\S+) (\S+) .*, welded', t, re.M):  # the last page has the general notes
            T[m.groups()] += t
    R = C.defaultdict(list)
    [R[r['machine'], r['part']].append(r) for r in rd('Parts/weld_route.csv')]
    N = {
        str(p.relative_to(H / 'Programs')).replace('\\', '/'): p.read_text(encoding='ascii')
        for p in (H / 'Programs').glob('*/*_face.nc')
    }
    F = C.defaultdict(list)
    [F[r['machine'], r['part']].append(r) for r in rd('data/weldments.csv')]
    I = [r for r in rd('Programs/index.csv')] if (H / 'Programs/index.csv').exists() else []
    M = {}
    for m in sorted({k[0] for k in F}):  # what the drawing of the machine says about the same part
        for page in fitz.open(H / f'Machines/{m}/drawings.pdf'):
            t = page.get_text()
            k = re.search(rf'^{re.escape(m)} / (\S+)  ', t, re.M)
            if k and (m, k[1]) in F:
                M[m, k[1]] = M.get((m, k[1]), '') + t
    return dict(sheet=T, route=R, face=F, nc=N, index=I, drawing=M)


def check(W, X):
    """Every fault as (part, what)."""
    bad = []
    seams = C.defaultdict(list)
    [seams[r['machine'], r['part']].append(r) for r in rd('data/welds.csv')]
    for w in W:
        q = w['machine'], w['part']
        say = lambda t: bad.append((' '.join(q), t))
        t, R, F = X['sheet'].get(q, ''), X['route'].get(q, []), X['face'].get(q, [])
        if not t or not R or not F:
            say('no sheet, no route or no faces')
            continue
        if len(re.findall(r'^S\d+ .*fillet a[\d.]+ all round', t, re.M)) != len(seams[q]):
            say('a seam is missing on the sheet')
        if sorted(round(float(v)) for v in re.findall(r'all round, ([\d.]+) long', t)) != sorted(
            round(float(r['seam_mm'])) for r in seams[q]
        ):
            say('a seam has another length than in the weld table')
        g = X['drawing'].get(q, '')
        if 'one piece' in g or 'No hole before the welding' not in g:
            say('the drawing of the machine does not say that this part is welded first')
        for p in w['pieces']:
            if ' x '.join(f(v) for v in p['blank']) not in t:
                say(f"blank size of {p['name']} is not on the sheet")
        S = {}
        for r in R:
            S.setdefault(r['station'], []).append(int(r['step']))
        first = lambda st, word: next((int(r['step']) for r in R if r['station'] == st and word in r['what']), 0)
        holes = [int(r['step']) for r in R if re.search(r'holes', r['what']) and r['station'] in ('MILL', 'BENCH')]
        seq = [
            first('SAW', 'No holes'),
            first('WELD', 'Weld '),
            first('INSPECT', 'before any milling'),
            first('MILL', 'Rough the datum'),
            first('REST', 'Loosen'),
            first('MILL', 'Finish the datum'),
        ]
        if 0 in seq or seq != sorted(seq) or holes and min(holes) < seq[-1]:
            say(f'steps in the wrong order: {seq}, holes {holes}')
        if sum(r['datum'] == '1' for r in F) != 1:
            say('not one datum face')
        for r in F:
            if r['way'] == 'mill' and float(r['to_spare_mm']) < float(r['can_move_mm']):
                say(f"face {r['axis']} at {r['at']} can move {r['can_move_mm']} and has {r['to_spare_mm']} to spare")
        # the programs: read as they are, they must cover every area and touch nothing that stands higher
        for c in w['clamps']:
            if c['faces']:
                n = X['nc'].get(c['file'] + '_face.nc')
                [say(v) for v in (cuts(w, c, n) if n else [f"no program for the faces of {c['file']}"])]
        for r in X['index']:
            if (r['machine'], r['part']) == q and 'after welding' not in r['name']:
                say(f"{r['program']} drills before the welding")
    return bad


def cuts(w, c, text):
    """Plays a face program back over the solid boxes of the part."""
    out = []
    x = y = z = None
    F = []
    for l in text.splitlines():
        l = re.sub(r'\(.*?\)', '', l)
        v = {a: float(b) for a, b in re.findall(r'([XYZ])(-?[\d.]+)', l)}
        if l.startswith(('G0', 'G1 ')) and v or l.startswith('G43'):
            X, Y, Z = v.get('X', x), v.get('Y', y), v.get('Z', z)
            if X is not None and x is not None:
                F.append((l.startswith('G1'), (x, y, z), (X, Y, Z)))
            x, y, z = X, Y, Z
    k, s, L = c['k'], c['s'], w['L']
    r = D_MILL / 2
    boxes = []
    for p in w['pieces']:
        a, b = (table(w, k, s, [p[e][v] for v in range(3) if v != k]) for e in ('lo', 'hi'))
        top = p['hi'][k] - L[k] if s > 0 else -p['lo'][k]
        boxes.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), top, p['id']))
    for cut, p, q in F:
        n = max(1, int(math.dist(p[:2], q[:2]) / 4))
        for i in range(n + 1):
            u, v, h = (p[j] + (q[j] - p[j]) * i / n for j in range(3))
            for b in boxes:
                if (
                    h < b[4] - 0.01
                    and max(b[0] - u, 0, u - b[2]) ** 2 + max(b[1] - v, 0, v - b[3]) ** 2 < (r - 0.05) ** 2
                ):
                    out.append(f"{c['file']}_face.nc cuts {b[4] - h:.1f} mm into piece {b[5]}")
                    break
            if out:
                return out
    for e in c['faces']:
        z = e['at'] - L[k] if s > 0 else -e['at']
        G = [(p, q) for cut, p, q in F if cut and abs(p[2] - z) < 0.002 and abs(q[2] - z) < 0.002]
        stand = [b for b in boxes if b[4] > z + 0.05]
        for a in e['spots']:
            miss = n = 0
            x0, y0, x1, y1 = a['area']
            for i in range(24):
                for j in range(24):
                    u, v = table(w, k, s, (x0 + (x1 - x0) * (i + 0.5) / 24, y0 + (y1 - y0) * (j + 0.5) / 24))
                    if any(max(b[0] - u, 0, u - b[2]) ** 2 + max(b[1] - v, 0, v - b[3]) ** 2 < 14**2 for b in stand):
                        continue  # the corner beside an upright, where the seam lies
                    n += 1
                    miss += not any(seg((u, v), p, q) <= r for p, q in G)
            if miss > 0.01 * n:
                out.append(
                    f"{c['file']}_face.nc leaves {miss / n:.0%} of the face at {f(e['at'])} on piece {e['piece']}"
                )
    return out


def seg(c, p, q):
    d = math.dist(p[:2], q[:2]) or 1e-9
    t = max(0.0, min(1.0, ((c[0] - p[0]) * (q[0] - p[0]) + (c[1] - p[1]) * (q[1] - p[1])) / d**2))
    return math.dist(c, (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))


def test(W):
    import copy

    good = load()
    if check(W, good):
        return ['the files themselves have faults']
    w = next(w for w in W if any(c['holes'] for c in w['clamps']) and len(w['seams']) > 2)
    q = w['machine'], w['part']
    missed = []

    def plant(name, change):
        X = {k: copy.deepcopy(v) for k, v in good.items()}
        change(X)
        if not check(W, X):
            missed.append(name)

    def early(X):
        R = X['route'][q]
        h = next(r for r in R if r['station'] == 'MILL' and 'holes' in r['what'])
        R.remove(h)
        R.insert(1, h)
        [r.__setitem__('step', str(n)) for n, r in enumerate(R, 1)]

    plant('holes before the welding', early)
    plant(
        'no rest after the rough cut',
        lambda X: X['route'].__setitem__(q, [r for r in X['route'][q] if r['station'] != 'REST']),
    )
    plant(
        'too little metal to spare',
        lambda X: next(r for r in X['face'][q] if r['way'] == 'mill').__setitem__('to_spare_mm', '0.2'),
    )
    plant(
        'a seam missing on the sheet',
        lambda X: X['sheet'].__setitem__(q, re.sub(r'^S2 .*$', '', X['sheet'][q], flags=re.M)),
    )
    plant(
        'a drawing that says machined from one piece',
        lambda X: X['drawing'].__setitem__(
            q, X['drawing'][q].replace('No hole before the welding', 'Machined from one piece')
        ),
    )
    plant('a part without a sheet', lambda X: X['sheet'].pop(q))
    plant(
        'a drill program from before the welding',
        lambda X: X['index'].append(dict(machine=q[0], part=q[1], name='Bed', program='001_zn.nc')),
    )
    n = next(c['file'] + '_face.nc' for c in w['clamps'] if c['faces'])
    plant(
        'a face program that cuts too deep',
        lambda X: X['nc'].__setitem__(n, re.sub(r'G1 X', 'G1 Z-400. X', X['nc'][n], count=1)) or None,
    )
    plant(
        'a face program that stops half way',
        lambda X: X['nc'].__setitem__(n, '\n'.join(X['nc'][n].splitlines()[: len(X['nc'][n].splitlines()) * 2 // 3])),
    )
    print(f'faults planted 9, not noticed {len(missed)}')
    return missed


def main():
    if '--check' in sys.argv or '--test' in sys.argv:
        W = parts()
        if '--test' in sys.argv:
            bad = [('test', m) for m in test(W)]
        else:
            bad = check(W, load())
        print(f'welded parts read back: {len(W)} | faults {len(bad)}')
        [print('  ', *b) for b in bad[:40]]
        return bool(bad)
    W, R, pages = make()
    bad = check(W, load())
    F = [e for w in W for e in w['faces']]
    print(
        f"welded parts {len(W)}, sheets {pages}, seams {sum(len(w['seams']) for w in W)} | faces milled after welding {sum(e['way'] == 'mill' for e in F)}, set with shims {sum(e['way'] == 'shim' for e in F)} | "
        f"holes after welding {sum(len(w['mill']) for w in W)} by the mill, {sum(len(w['hand']) for w in W)} by hand | metal to spare {sum(w['more_kg'] for w in W):.1f} kg | minutes at the mill {sum(r['minutes'] for r in R if r['station'] == 'MILL'):.0f} | faults {len(bad)}"
    )
    [print('  ', *b) for b in bad[:40]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
