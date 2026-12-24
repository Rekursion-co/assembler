"""The motor end of every driven screw: which hole goes where, for the bearing block, the motor plate or housing, and the pulley shaft of a bought unit.

    python -B src/motorend.py                 lengths of all ball screws and the drawing of their ends: Stages/ball_screws.csv, Stages/ball_screws.pdf
    <FreeCAD python> -B src/motorend.py --check    loads the finished solids and tries every screw, shaft and motor in them: Stages/motor_ends.csv

One frame for all of them: w runs along the screw, 0 is the face of the bearing block or of the bought unit where the motor end begins, plus is outwards.
u and v are the two other room axes, 0 is the middle of the screw. stageparts.py builds the parts from these functions.

Own screw. The pair of bearings sits in a pocket that is open to the motor side. The motor plate or the flange of the coupling housing closes the pocket and
presses on the outer rings, so it is the bearing cap too. A fine nut in the hole of the plate holds the inner rings. The end for the pulley or the coupling is
thinner than the thread, so that the nut can pass over it.
Bought unit with a belt. Its shaft ends deep inside its housing. A short shaft in two bearings of its own carries the pulley, a coupling joins the two.
"""

import sys

if '--check' in sys.argv:
    import FreeCAD, Part  # first, its start-up removes names imported before it
    import pathlib

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import csv, itertools, json, math, pathlib, re, collections as C

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
# seat of the bearings, width of the pair, journal, fine thread with its nut (across flats, height), end for pulley or coupling, hole in the plate for nut and socket
OWN = {
    '8 x 5': dict(D=17.0, pair=12.0, j=6, nut='M6x0.75', af=10, nh=5.0, end=5, hole=15.0, ring='6x0.7'),
    '10 x 10': dict(D=22.0, pair=14.0, j=8, nut='M8x1', af=13, nh=6.8, end=6, hole=18.5, ring='8x0.8'),
}
OWN['8 x 10'] = OWN['8 x 2'] = OWN['8 x 5']
# face of a unit ordered without a flange (code F0): height of the shaft over the base, depth of its tip, bore, holes: circle, angle from the base, thread
UNIT = {
    'KK60': dict(h=23.0, tip=25.0, bore=28.0, pcd=40.0, ang=45.0, M=4, d=8, sleeve=28.0, spigot=8.0),
    'KK40': dict(h=13.0, tip=22.5, bore=20.0, pcd=29.0, ang=30.0, M=3, d=4, sleeve=22.0, spigot=4.0),
}
# pilot, square of the holes, hole in our part, shaft, its length, length of the coupling housing. The 42 mm motor has the threads itself (M3, 4.5 deep)
MOTOR = {42: (22.0, 31.0, 3.5, 5, 24.0, 40.0), 57: (38.1, 47.14, 5.5, 8, 21.0, 48.0)}
PLATE, COVER, FLANGE, SLOT = (
    8.0,
    28.0,
    5.0,
    2.5,
)  # motor plate, room for the belt, flange of the housing, travel of the motor to each side
CAP = 3  # all cap screws are M3
HEAD = {3: 6.5, 4: 8.0, 5: 10.0}  # pocket for the head of a mounting screw


def base_plate(s, k):
    """The base plate under a guide rail. The body 'rail' of a drive is the plate and the bought rail together, and only the plate can take a screw. Returns its low and high corner and the height of the rail."""
    lo, hi = [float(v) for v in s['lo']], [float(v) for v in s['hi']]
    h, sd = s['faces'][0]
    w = next(i for i in range(3) if i not in (h, k))
    wide = hi[w] - lo[w]
    rail = 6 if wide < 13 else 8 if wide < 18 else 10 if wide < 21 else 13 if wide < 28 else 16
    if sd > 0:
        lo[h] += rail
    else:
        hi[h] -= rail
    return lo, hi, rail


def family(unit):
    return next((k for k in UNIT if unit.startswith(k)), None)


def ends():
    """One dict for each motor end in the frame above, from data/stages.json."""
    info = {(r['axis'], r['item']): r for r in rd(H / 'data/stages.csv')}
    out = {}
    for r in json.loads((H / 'data/stages.json').read_text()):
        q, k = info[r['axis'], r['item']], r['_k']
        B = {v['role']: v for v in r['_solids']}
        own = 'fixed block' in B
        if not own and not ('unit' in B and 'cover' in B):
            continue
        base = B['fixed block'] if own else B['unit']
        o = [i for i in range(3) if i != k]
        mid = lambda b: [(x + y) / 2 for x, y in zip(b['lo'], b['hi'])]
        c = mid(B['screw line'] if own else base)
        if own:
            line = B['screw line']
            s = 1 if abs(base['hi'][k] - line['hi'][k]) < 0.6 else -1
        else:
            s = 1 if mid(B['cover'])[k] > c[k] else -1
        e = dict(
            axis=r['axis'],
            item=r['item'],
            k=k,
            s=s,
            o=o,
            c=c,
            f0=base['hi'][k] if s > 0 else base['lo'][k],
            own=own,
            belt='cover' in B,
            motor=57 if '57' in q['motor'] else 42,
            line=q['line'],
            unit=q['unit'],
            block=(base['lo'], base['hi']),
            m=mid(B['motor']),
            cross=tuple(round(B['motor']['hi'][i] - B['motor']['lo'][i], 2) for i in o),
            free='free block' in B,
        )
        if own:
            e['L'] = line['hi'][k] - line['lo'][k]
        elif family(q['unit']):  # the shaft is not in the middle of the housing: its height counts from the base
            f = q['carriage_faces'].split()[0]
            h = 'xyz'.index(f[1])
            c[h] = (
                base['lo'][h] + UNIT[family(q['unit'])]['h']
                if f[0] == '+'
                else base['hi'][h] - UNIT[family(q['unit'])]['h']
            )
            e['h'] = h
        if e['belt']:
            e['cover'] = B['cover']['lo'], B['cover']['hi']
        out[r['axis'], r['item']] = e
    return out


def pattern(e, SC):
    """Four cap screws round the bearing, turned until they miss the mounting screws SC of the block: [(u, v)], text."""
    q = OWN[e['line']]
    r = (q['D'] + CAP) / 2 + 1.2
    k, o, c, s = e['k'], e['o'], e['c'], e['s']
    deep = 8.0

    def hit(u, v):
        P = [0, 0]
        P[0], P[1] = c[o[0]] + u, c[o[1]] + v
        for n, dia, start, end in (
            (n, *part)
            for n in SC
            for part in (
                [(n['M'], -0.3, n['depth'] + 1.0)]
                if n['thread']
                else [  # the shank, then the pocket for its head, which is wider
                    (n['M'], -0.3, 61.0),
                    *([(HEAD.get(n['M'], 11.0), n['depth'] - n['sunk'], 61.0)] if n.get('sunk', 0) > 0.5 else []),
                ]
            )
        ):
            kk = n['k']
            into = n['d'] if n['thread'] else -n['d']
            rr = (dia + CAP) / 2 + 0.6
            run = sorted((n['p'][kk] + into * start, n['p'][kk] + into * end))
            w = (n['p'][k] - e['f0']) * s  # 0 at the pocket, minus into the block
            if kk == k:
                a = sorted(((run[0] - e['f0']) * s, (run[1] - e['f0']) * s))
                if math.dist([n['p'][x] for x in o], P) < rr and a[1] > -deep:
                    return True
            elif -deep - dia / 2 - 0.6 < w < 0.5 + dia / 2:
                a = o.index(kk)
                if abs(n['p'][o[1 - a]] - P[1 - a]) < rr and run[0] < P[a] + CAP / 2 and run[1] > P[a] - CAP / 2:
                    return True
                if n.get('sunk', 0) > 0.5 and not n['thread']:  # the way of its head through the block is wider
                    wide = {3: 6.5, 4: 8.0, 5: 10.0}.get(n['M'], 11.0)
                    at = n['p'][kk] + into * (n['depth'] + 0.5 - n['sunk'])
                    if (
                        math.hypot(n['p'][o[1 - a]] - P[1 - a], max(0.0, abs(w + deep / 2) - deep / 2))
                        < (wide + CAP) / 2 + 0.4
                        and into * (P[a] - at) > -CAP / 2
                    ):
                        return True
        return False

    best = None
    for n in (4, 3):
        for a in range(0, 360 // n, 5):
            pts = [
                (r * math.cos(math.radians(45 + a + i * 360 / n)), r * math.sin(math.radians(45 + a + i * 360 / n)))
                for i in range(n)
            ]
            b = sum(hit(*p) for p in pts)
            if best is None or b < best[0]:
                best = b, pts, f'{n} threads M3 on a {2 * r:.1f} mm circle, turned {a} degrees from the corners'
        if not best[0]:
            break
    if best[0]:  # two pairs over and under the shaft, between the mounting screws
        for a in range(15, 80, 5):
            pts = [
                (r * math.cos(math.radians(w)), r * math.sin(math.radians(w)))
                for w in (90 - a, 90 + a, 270 - a, 270 + a)
            ]
            b = sum(hit(*p) for p in pts)
            if b < best[0]:
                best = b, pts, f'4 threads M3 on a {2 * r:.1f} mm circle, {a} degrees to both sides of the upright'
    if best[
        0
    ]:  # any four places, or three, that are free. No gap between two of them may be wider than 150 degrees, so that the cap presses all round
        at = lambda a: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
        free = [a for a in range(0, 360, 5) if not hit(*at(a))]
        for n in (4, 3):
            L = []
            for g in itertools.combinations(free, n):
                gap = [(b - a) % 360 for a, b in zip(g, g[1:] + g[:1])]
                if min(gap) >= 35 and max(gap) <= 150:
                    L.append((max(gap), g))
            if L:
                g = min(L)[1]
                places = ', '.join(map(str, g))
                best = 0, [at(a) for a in g], f'{n} threads M3 on a {2 * r:.1f} mm circle at {places} degrees'
                break
    return best[1], best[2], best[0]


def unit_holes(e):
    """Threads in the face of a bought unit: [(u, v)]. The angle counts from the base."""
    q = UNIT[family(e['unit'])]
    a, b = q['pcd'] / 2 * math.cos(math.radians(q['ang'])), q['pcd'] / 2 * math.sin(math.radians(q['ang']))
    return [(x * a, y * b) if e['h'] == e['o'][1] else (y * b, x * a) for x in (-1, 1) for y in (-1, 1)]


def shaft(e):
    """Lengths of an own ball screw: (whole, pocket side journal, fine thread, end, screw thread, free journal), mm."""
    q = OWN[e['line']]
    M = MOTOR[e['motor']]
    out = 27.0 if e['belt'] else M[5] - M[4]
    thread = 6.5 if e['line'] != '10 x 10' else 8.0
    free = 10.0 if e['free'] else 0.0
    return e['L'] + out, q['pair'], thread, out - thread, e['L'] - q['pair'] - free, free


class Frame:
    """Bodies in room coordinates from u, v, w."""

    def __init__(s, e):
        import FreeCAD, Part

        s.e, s.V, s.P = e, FreeCAD.Vector, Part
        s.dir = s.V(*[e['s'] if i == e['k'] else 0 for i in range(3)])

    def at(s, u, v, w):
        p = list(s.e['c'])
        p[s.e['o'][0]] += u
        p[s.e['o'][1]] += v
        p[s.e['k']] = s.e['f0'] + s.e['s'] * w
        return s.V(*p)

    def cyl(s, u, v, a, b, d):
        return s.P.makeCylinder(d / 2, b - a, s.at(u, v, a), s.dir)

    def cone(s, u, v, a, b, d1, d2):
        return s.P.makeCone(d1 / 2, d2 / 2, b - a, s.at(u, v, a), s.dir)

    def box(s, u1, u2, v1, v2, a, b):
        p, q = s.at(u1, v1, a), s.at(u2, v2, b)
        lo = [min(x, y) for x, y in zip(p, q)]
        return s.P.makeBox(*[abs(x - y) for x, y in zip(p, q)], s.V(*lo))

    def long(s, u, v, a, b, d, al, t):
        """Slot d wide, the middle of the cutter moves t to each side along al (0 = u, 1 = v)."""
        g = [(u - t, v), (u + t, v)] if al == 0 else [(u, v - t), (u, v + t)]
        r = d / 2
        body = s.box(u - t, u + t, v - r, v + r, a, b) if al == 0 else s.box(u - r, u + r, v - t, v + t, a, b)
        return body.fuse([s.cyl(*g[0], a, b, d), s.cyl(*g[1], a, b, d)]).removeSplitter()


def layout(e):
    """Middle of the motor, middle between the shafts, direction of the belt, outline of plate and cover, all in u and v."""
    o, c = e['o'], e['c']
    m = [e['m'][i] - c[i] for i in o]
    al = 0 if abs(m[0]) > abs(m[1]) else 1
    lo, hi = e['cover']
    return m, [x / 2 for x in m], al, [lo[o[0]] - c[o[0]], hi[o[0]] - c[o[0]], lo[o[1]] - c[o[1]], hi[o[1]] - c[o[1]]]


def plate(e, SC):
    f = Frame(e)
    m, half, al, R = layout(e)
    pil, sq, hole = MOTOR[e['motor']][:3]
    b = f.box(R[0], R[1], R[2], R[3], 0, PLATE)
    cut = [f.long(*m, -1, PLATE + 1, pil + 0.2, al, SLOT)]
    for x in (-1, 1):
        for y in (-1, 1):
            cut.append(f.long(m[0] + x * sq / 2, m[1] + y * sq / 2, -1, PLATE + 1, hole, al, SLOT))
    cut.append(f.cyl(*half, -1, PLATE + 1, 0.84 * 3))  # the screw of the cover
    n = 1 - al
    for x in (0, 1):  # a notch in both long edges for the tabs of the cover
        r = [half[0] - 5.2, half[0] + 5.2, half[1] - 5.2, half[1] + 5.2]
        r[2 * n], r[2 * n + 1] = (R[2 * n] - 1, R[2 * n] + 1.8) if x == 0 else (R[2 * n + 1] - 1.8, R[2 * n + 1] + 1)
        cut.append(f.box(*r, 4, PLATE + 1))
    if e['own']:
        pts, txt, bad = pattern(e, SC)
        q = OWN[e['line']]
        cut.append(f.cyl(0, 0, -1, PLATE + 1, q['hole']))
        for p in pts:
            cut += [f.cyl(*p, -1, PLATE + 1, 3.4), f.cyl(*p, PLATE - 3.4, PLATE + 1, 6.2)]
        note = f"closes the bearing pocket: hole {q['hole']:g} mm, {len(pts)} holes 3.4 mm, sunk for M3x10"
    elif family(e['unit']):
        q = UNIT[family(e['unit'])]
        cut.append(f.cyl(0, 0, -1, PLATE + 1, q['sleeve']))
        head = 8.0 if q['M'] == 4 else 6.2
        for p in unit_holes(e):
            cut += [f.cyl(*p, -1, PLATE + 1, q['M'] + 0.5), f.cyl(*p, PLATE - q['M'] - 0.4, PLATE + 1, head)]
        note = f"bore {q['sleeve']:g} H7 for the bearing sleeve, four holes for M{q['M']}x10 on a {q['pcd']:g} mm circle, {q['ang']:g} degrees from the base"
    else:
        cut.append(f.cyl(0, 0, -1, PLATE + 1, 28.0))
        note = 'bore 28 H7. Holes to the unit after the drawing of its maker, which could not be seen'
    for x in cut:
        b = b.cut(x)
    return (
        b,
        f'aluminium 8 mm, {note}. Pilot {pil:g} mm and motor holes are slots, 2.5 mm to each side, to tension the belt',
    )


def cover(e):
    f = Frame(e)
    _, half, al, R = layout(e)
    t = 1.6
    b = f.box(*R, PLATE, COVER).cut(f.box(R[0] + t, R[1] - t, R[2] + t, R[3] - t, PLATE - 1, COVER - t))
    b = b.fuse(f.cyl(*half, PLATE, COVER, 7.0))
    n = 1 - al
    for x in (0, 1):
        r = [half[0] - 5, half[0] + 5, half[1] - 5, half[1] + 5]
        r[2 * n], r[2 * n + 1] = (R[2 * n], R[2 * n] + t) if x == 0 else (R[2 * n + 1] - t, R[2 * n + 1])
        b = b.fuse(f.box(*r, 4.2, PLATE + 0.5))
    b = b.cut(f.cyl(*half, 0, COVER + 1, 3.4)).cut(f.cone(*half, COVER - 1.7, COVER + 0.01, 3.4, 6.6))
    return (
        b.removeSplitter(),
        'PETG, printed. Cover of the belt, one M3x25 countersunk in the middle, two tabs in the notches of the motor plate',
    )


def housing(e, SC):
    f = Frame(e)
    pil, sq, hole, _, _, L = MOTOR[e['motor']]
    q = OWN[e['line']]
    x, y = (v / 2 for v in e['cross'])
    bore = 36.0 if e['motor'] == 57 else 28.0 if q['D'] < 20 else 33.5
    b = f.box(-x, x, -y, y, 0, L)
    pts, txt, bad = pattern(e, SC)
    cut = [f.cyl(0, 0, -1, FLANGE + 1, q['hole']), f.cyl(0, 0, FLANGE, L + 1, bore)]
    for p in pts:
        cut += [f.cyl(*p, -1, FLANGE + 1, 3.4), f.cone(*p, FLANGE - 1.7, FLANGE + 0.01, 3.4, 6.6)]
    for a in (-sq / 2, sq / 2):
        for c in (-sq / 2, sq / 2):
            cut += (
                [f.cyl(a, c, -1, L + 1, hole), f.cyl(a, c, -1, L - 5, 6.2)]
                if e['motor'] == 42
                else [f.cyl(a, c, L - 12, L + 1, 0.84 * 5)]
            )
    cut.append(f.cyl(0, 0, L - 3, L + 1, bore + 2 if e['motor'] == 42 else pil))
    cut.append(f.box(-x - 1, 0, -8, 8, 9, 27))
    for c in cut:
        b = b.cut(c)
    return (
        b,
        f'aluminium {e["cross"][0]:.0f}x{e["cross"][1]:.0f}x{L:g}, {len(pts)} countersunk M3x10 from inside to the bearing block, '
        + (
            'four M3x8 in deep holes to the motor, put in before the housing goes on the block'
            if e['motor'] == 42
            else 'four threads M5 for the motor'
        )
        + ', window for the coupling',
    )


def ring(e):
    f = Frame(e)
    L = MOTOR[42][5]
    D = (28.0 if OWN[e['line']]['D'] < 20 else 33.5) + 2
    return (
        f.cyl(0, 0, L - 3, L, D - 0.1).cut(f.cyl(0, 0, L - 4, L + 1, 22.05)),
        f'aluminium ring {D:g} x 22 H7 x 3 mm, centres the motor in its housing',
    )


def sleeve(e):
    f = Frame(e)
    q = UNIT.get(family(e['unit'])) or dict(sleeve=28.0, spigot=0.0, bore=28.0)
    b = f.cyl(0, 0, -q['spigot'], 0.01, q['bore'] - 0.03).fuse(f.cyl(0, 0, 0, PLATE, q['sleeve'])).removeSplitter()
    a = -q['spigot'] + 1.8
    return (
        b.cut(f.cyl(0, 0, a, PLATE + 1, 16.0)).cut(f.cyl(0, 0, -20, PLATE, 13.0)),
        f"aluminium, turned: {q['sleeve']:g} h6 for the motor plate, {q['bore']:g} g6 for the housing of the unit, bore 16 H7 x {PLATE - a:g} mm for two 688 bearings with a {PLATE - a - 10:.1f} mm ring between them. Glued in",
    )


def stub(e):
    f = Frame(e)
    q = UNIT.get(family(e['unit'])) or dict(tip=20.0)
    return f.cyl(0, 0, -q['tip'] + 1, 27, 8.0), 'steel, ground rod 8 h6, both ends chamfered. Carries the pulley'


def keyholes(e, sq):
    """Is the block so wide that the key to the four motor screws goes right through it?"""
    return not e['belt'] and e['motor'] == 42 and sq > 35


def block(e, SC, sq):
    """Fixed bearing block with the pocket open to the motor side."""
    f = Frame(e)
    q = OWN[e['line']]
    lo, hi = e['block']
    b = f.P.makeBox(*[y - x for x, y in zip(lo, hi)], f.V(*lo))
    pts, txt, bad = pattern(e, SC)
    b = b.cut(f.cyl(0, 0, -q['pair'], 1, q['D'])).cut(f.cyl(0, 0, -30, 1, q['D'] - 5))
    for p in pts:
        b = b.cut(f.cyl(*p, -8, 1, 0.84 * CAP))
    note = f"aluminium 6082, pocket {q['D']:g} H6 x {q['pair']:g} mm on the motor side for two bearings, 0.05 mm less deep than the measured pair. {txt}"
    keep = [((0, 0), -q['pair'], 0, q['D'])] + [(p, -8, 0, 0.84 * CAP) for p in pts]
    if not e['belt'] and e['motor'] == 42:  # way for the key to the four screws of the motor
        if keyholes(e, sq):
            for a in (-15.5, 15.5):
                for c in (-15.5, 15.5):
                    b = b.cut(f.cyl(a, c, -30, 1, 3.5))
                    keep.append(((a, c), -20, 0, 3.5))
            note += '. Four holes 3.5 mm right through for the key to the motor screws'
        elif sq > 30:
            for a in (-1, 1):
                for c in (-1, 1):
                    g = sq / 2
                    T = [f.at(a * g, c * g, -30), f.at(a * (g - 2.5), c * g, -30), f.at(a * g, c * (g - 2.5), -30)]
                    b = b.cut(f.P.Face(f.P.makePolygon(T + T[:1])).extrude(f.dir * 31))
            note += '. Four long edges broken 2.5 mm for the key to the motor screws'
    return b, note, bad, [(f.at(*p, w1), w1, w2, d, f.cyl(*p, w1, w2, d)) for p, w1, w2, d in keep]


def table():
    """One line for each ball screw, and the drawing."""
    E = [e for e in ends().values() if e['own']]
    P = {(r['axis'], r['item']): r for r in rd(H / 'Parts/mechanics.csv') if r['role'] == 'ball screw and nut'}
    G = C.OrderedDict()
    for e in sorted(E, key=lambda e: (e['line'], shaft(e)[0], e['axis'])):
        G.setdefault((P[e['axis'], e['item']]['part_number'], *(round(v, 1) for v in shaft(e)), e['s']), []).append(e)
    out = []
    for i, ((pn, whole, a, b, c, d, f, s), L) in enumerate(G.items(), 1):
        q = OWN[L[0]['line']]
        out.append(
            dict(
                no=f'S{i:02d}',
                screw=L[0]['line'],
                part_number=pn,
                pieces=len(L),
                A_whole=whole,
                B_end=c,
                C_fine_thread=b,
                D_journal=a,
                E_screw_thread=d,
                F_free_journal=f,
                end_h6=q['end'],
                thread=q['nut'],
                journal_h6=q['j'],
                ring_groove=f"DIN 471 {q['ring']}" if f else '',
                flange_of_nut='away from B' if s > 0 else 'towards B',
                used_for='; '.join(f"{e['axis']} {e['item']}" for e in L),
            )
        )
    with open(H / 'Stages/ball_screws.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    draw(out)
    short = [r for r in out if r['E_screw_thread'] < 30 or r['B_end'] < 7.5]
    print('ball screws', sum(r['pieces'] for r in out), 'of', len(E), '| kinds', len(out), '| too short', len(short))
    return 1 if short or sum(r['pieces'] for r in out) != len(E) else 0


def draw(R):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle

    with PdfPages(H / 'Stages/ball_screws.pdf', metadata={'CreationDate': None, 'ModDate': None}) as pdf:
        fig = plt.figure(figsize=(11.69, 8.27))
        ax = fig.add_axes([0.04, 0.47, 0.92, 0.42])
        ax.set_aspect('equal')
        ax.axis('off')
        x = 0
        P = [('F', 10, 6), ('E', 62, 8), ('D', 12, 6), ('C', 7, 5.8), ('B', 20, 5)]
        for n, l, d in P:
            ax.add_patch(Rectangle((x, -d / 2), l, d, fill=False, lw=1.4 if n != 'C' else 1.0))
            if n in 'EC':
                [
                    ax.plot([x + i, x + i + 0.9], [-d / 2, d / 2], 'k', lw=0.3)
                    for i in [j * (2.0 if n == 'E' else 0.75) for j in range(int(l / (2.0 if n == 'E' else 0.75)) - 1)]
                ]
            ax.annotate('', (x, -10), (x + l, -10), arrowprops=dict(arrowstyle='<->', lw=0.7))
            ax.text(x + l / 2, -9.4, n, ha='center', va='bottom', fontsize=10)
            [ax.plot([q, q], [-d / 2 - 0.6, -10.8], 'k', lw=0.3) for q in (x, x + l)]
            x += l
        ax.annotate('', (0, -14.5), (x, -14.5), arrowprops=dict(arrowstyle='<->', lw=0.7))
        ax.text(x / 2, -14, 'A', ha='center', va='bottom', fontsize=10)
        ax.plot([-3, x + 3], [0, 0], 'k-.', lw=0.5)
        ax.add_patch(Rectangle((30, -9), 16, 18, fill=False, lw=1.0, ls='--'))
        ax.text(38, 10, 'nut', ha='center', fontsize=8)
        for t, p, q in (
            ('journal h6, groove for the ring\n1 mm from the end (only with F)', (5, 3), (4, 13)),
            ('journal h6, Ra 0.8, square shoulder', (78, 3), (70, 13)),
            ('fine thread', (87.5, 2.9), (90, 9)),
            ('end h6, plain', (101, 2.5), (104, 13)),
        ):
            ax.annotate(t, p, q, fontsize=8, ha='center', arrowprops=dict(arrowstyle='-', lw=0.6))
        ax.set_xlim(-6, x + 6)
        ax.set_ylim(-16, 17)
        fig.text(0.04, 0.945, 'Ball screws with machined ends', fontsize=15, weight='bold')
        fig.text(
            0.04,
            0.915,
            'Not to scale, all sizes in mm. Lengths +/-0.1, D 0/+0.05. Ends run true to the screw within 0.02. All chamfers 0.5 x 45 degrees. Ends soft or annealed before turning.',
            fontsize=8.5,
        )
        T = [
            'no',
            'part_number',
            'pieces',
            'A_whole',
            'B_end',
            'C_fine_thread',
            'D_journal',
            'E_screw_thread',
            'F_free_journal',
            'end_h6',
            'thread',
            'journal_h6',
            'ring_groove',
            'flange_of_nut',
        ]
        N = [
            'no',
            'screw and nut',
            'pieces',
            'A',
            'B',
            'C',
            'D',
            'E',
            'F',
            'end',
            'fine thread',
            'journals',
            'ring groove',
            'flange of the nut',
        ]
        first = [[('' if r[t] == 0.0 else r[t]) for t in T] for r in R]
        half = 18

        def tab(fig, rows, box):
            a = fig.add_axes(box)
            a.axis('off')
            t = a.table(cellText=rows, colLabels=N, loc='upper center', cellLoc='center')
            t.auto_set_font_size(False)
            t.set_fontsize(7.5)
            t.auto_set_column_width(range(len(N)))

        tab(fig, first[:half], [0.04, 0.02, 0.92, 0.44])
        pdf.savefig(fig)
        plt.close(fig)
        for i in range(half, len(first), 38):
            fig = plt.figure(figsize=(11.69, 8.27))
            fig.text(0.04, 0.945, 'Ball screws with machined ends, continued', fontsize=12, weight='bold')
            tab(fig, first[i : i + 38], [0.04, 0.02, 0.92, 0.9])
            pdf.savefig(fig)
            plt.close(fig)


def check():
    """Tries the parts together: finds the threads in the finished block, puts a screw into each, then the shaft, the nut, the socket and the motor."""
    R = {(r['axis'], r['item'], r['role']): r for r in rd(H / 'Stages/stageparts.csv')}
    out = []

    def load(e, role):
        r = R.get((e['axis'], e['item'], role))
        if not r:
            return None
        s = Part.read(str(H / 'Stages/made' / (r['name'] + '.step')))
        s.translate(FreeCAD.Vector(*(float(v) for v in r['at'].split())))
        return s

    for e in ends().values():
        f = Frame(e)
        bad = []
        share = lambda a, b: a.common(b).Volume / b.Volume  # part of the probe b that is inside a
        n = 0
        mate = load(e, 'motor plate' if e['belt'] else 'coupling housing')
        if mate is None:
            bad.append('no motor plate or housing')
        M = MOTOR[e['motor']]
        T = PLATE if e['belt'] else FLANGE
        if e['own'] and mate:
            q = OWN[e['line']]
            b = load(e, 'fixed block')
            if (
                share(b, f.cyl(0, 0, -q['pair'] + 0.05, 0, q['D'] - 0.05)) > 0.001
                or share(b, f.cyl(0, 0, -q['pair'], 0, q['D'] + 2)) < 0.15
            ):
                bad.append('bearing pocket')
            face = [
                g
                for g in b.Faces
                if type(g.Surface).__name__ == 'Cylinder'
                and abs(g.Surface.Radius * 2 - 0.84 * CAP) < 0.02
                and abs(abs(g.Surface.Axis.dot(f.dir)) - 1) < 1e-6
            ]
            pts = set()
            for g in face:
                c = g.Surface.Center
                w = [(v.Point - f.at(0, 0, 0)).dot(f.dir) for v in g.Vertexes]
                if max(w) > -0.1:  # open at the pocket face
                    d = c - f.at(0, 0, 0)
                    pts.add((round(d[e['o'][0]], 2), round(d[e['o'][1]], 2)))
            n = len(pts)
            if n < 3:
                bad.append(f'{n} cap screws')
            for u, v in pts:
                if (
                    share(b, f.cyl(u, v, -5, 0, 2.4)) > 0.001
                    or share(b, f.cyl(u, v, -5, 0, 4.6).cut(f.cyl(u, v, -5, 0, 2.6))) < 0.9
                ):
                    bad.append('thread of a cap screw')
                if share(mate, f.cyl(u, v, 0, T, 3.2)) > 0.001:
                    bad.append('cap screw does not pass')
                if (
                    share(mate, f.cyl(u, v, T - (3.1 if e['belt'] else 0.3), T, 5.7)) > 0.001
                    or share(mate, f.cyl(u, v, 0.2, 3.0, 5.6).cut(f.cyl(u, v, 0, 3.1, 3.5))) < 0.9
                ):
                    bad.append('head of a cap screw')
            if share(mate, f.cyl(0, 0, 0, T, q['af'] / math.cos(math.pi / 6) + 2.4)) > 0.001:
                bad.append('no room for the nut and its socket')
            if share(mate, f.cyl(0, 0, 0.02, 0.5, q['D'] - 0.6).cut(f.cyl(0, 0, 0, 0.6, q['hole'] + 0.1))) < 0.98:
                bad.append('outer rings are not held')
            if share(mate, b) > 1e-6 or share(b, f.cyl(0, 0, -20, 0, 11.5)) > 0.001:
                bad.append('parts cut into each other')
        elif mate and family(e['unit']):
            q = UNIT[family(e['unit'])]
            sl, st = load(e, 'bearing sleeve'), load(e, 'pulley shaft')
            for u, v in unit_holes(e):
                n += 1
                if share(mate, f.cyl(u, v, 0, T, q['M'] + 0.3)) > 0.001:
                    bad.append('screw to the unit does not pass')
                if share(mate, f.cyl(u, v, 0.2, 2.8, q['M'] * 1.7).cut(f.cyl(u, v, 0, 3, q['M'] + 0.6))) < 0.8:
                    bad.append('head of a screw to the unit')
            if sl is None or st is None:
                bad.append('no sleeve or shaft')
            else:
                if mate.common(sl).Volume > 0.1 or sl.common(st).Volume > 0.1:
                    bad.append('parts cut into each other')
                if share(sl, f.cyl(0, 0, PLATE - 10, PLATE, 15.9)) > 0.001:
                    bad.append('bearings of the pulley shaft')
                if share(st, f.cyl(0, 0, -q['tip'] + 1.5, 26, 7.9)) < 0.99:
                    bad.append('length of the pulley shaft')
                if sl.common(f.cyl(0, 0, -30, 0, 60).cut(f.cyl(0, 0, -30, 0, q['bore']))).Volume > 0.1:
                    bad.append('sleeve does not enter the unit')
        elif mate:
            bad.append('unit without a drawing')
        if mate:  # the motor: pilot, screws, and for a belt both ends of the travel
            m, al = (layout(e)[0], layout(e)[2]) if e['belt'] else ((0, 0), 0)
            for t in (-SLOT, SLOT) if e['belt'] else (0,):
                u, v = (m[0] + t, m[1]) if al == 0 else (m[0], m[1] + t)
                a, z = (0, 2.0) if e['belt'] else (M[5] - 2.0, M[5])
                if e['motor'] == 57 or e['belt']:
                    if share(mate, f.cyl(u, v, a, z, M[0])) > 0.001:
                        bad.append('pilot of the motor')
                for x in (-M[1] / 2, M[1] / 2):
                    for y in (-M[1] / 2, M[1] / 2):
                        d = 3.1 if e['motor'] == 42 else 5.1 if e['belt'] else 4.0
                        if (
                            share(
                                mate, f.cyl(u + x, v + y, a if e['belt'] else M[5] - 4.8, T if e['belt'] else M[5], d)
                            )
                            > 0.001
                        ):
                            bad.append('screw of the motor')
            if not e['belt'] and e['motor'] == 42:
                r = load(e, 'centring ring')
                if r is None or share(r, f.cyl(0, 0, M[5] - 2, M[5], 22.0)) > 0.001 or r.common(mate).Volume > 0.1:
                    bad.append('centring ring')
                for x in (-15.5, 15.5):
                    for y in (-15.5, 15.5):
                        if share(mate, f.cyl(x, y, 0, M[5] - 5.2, 5.8)) > 0.001:
                            bad.append('way of a motor screw')
                        if share(b, f.cyl(x, y, -20, 0, 2.9)) > 0.001:
                            bad.append('way of the key past the block')
        if e['belt']:
            c = load(e, 'belt cover')
            if c is None or (mate and c.common(mate).Volume > 0.1):
                bad.append('belt cover')
            else:
                m = layout(e)[0]
                if any(share(c, f.cyl(*p, PLATE + 0.5, COVER - 2, 22.0)) > 0.001 for p in ((0, 0), m)):
                    bad.append('pulley touches the cover')
        out.append(
            dict(
                axis=e['axis'],
                item=e['item'],
                kind=('own screw' if e['own'] else e['unit']) + (', belt' if e['belt'] else ', coupling'),
                screws=n,
                fault='; '.join(sorted(set(bad))),
            )
        )
    with open(H / 'Stages/motor_ends.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    F = [r for r in out if r['fault']]
    print('motor ends', len(out), dict(C.Counter(r['kind'] for r in out)), '| faults', len(F))
    print(C.Counter(r['fault'] for r in F).most_common(20))
    [print('  ', r['axis'], r['item'], r['kind'], r['fault']) for r in F[:40]]
    return 1 if any(r['fault'] != 'unit without a drawing' for r in F) else 0


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else table())
