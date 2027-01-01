"""Heads for our own metal switch I1 at the places of the first line that have the bought switch E2S-W15 today. Writes electronics/I1/holders.

Each switch has one part that it shall see, SEES below. The coil goes 1.2 mm in front of a face of that part, where the part stands when it has to be seen.
The board lies in the printed tray of electronics/I1/holder.pdf. The tray hangs with two countersunk screws M2.5 on a bridge, the cable leaves under the bridge, and an arm
goes from the bridge to the foot that the study drew. Checked against every pose of the machine: no part meets tray or arm, no metal comes within 8 mm behind the coil,
the part is seen in the pose where it has to be seen and is far enough away in another one.
The switches of the turning axes look at a flag, half a disc that turns with the shaft and is drawn in src/units.py. Their brackets are drawn by hand, AXES below, and get the same looks:
the whole circle of the flag is free in every pose, the coil sees the flag for half a turn and nothing for the other half, and the screws of the foot find their threads.
--check writes nothing, --test plants faults. Then, for the solids: "$FREECAD_PYTHON" -B src/holdersolid.py 0 1 ../electronics/I1/holders
"""

import concurrent.futures as cf
import csv, io, itertools, json, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np

import bodies, holders
from brackets import box, swept

D = pathlib.Path(__file__).resolve().parents[1]
E = D.parent / 'electronics/I1'
# place, item -> the part that it sees. The study says what each is for: a load that has arrived, an axis at its place, a hook that has closed
SEES = {
    ('A-Datum-press', 'Seat switch'): 'Y truck',
    ('E-Drive', 'Park sensor'): 'Keyed pallet',
    ('E-Drive', 'Seat sensor'): 'Keyed pallet',
    ('H-Stock-saw', 'Encoded stop'): 'Gauge mast',
    ('L-Dispatch-station', 'Home switch'): 'Arm',
    ('N11', 'tray sensor'): 'Belt carrier plate',
}
# Tried, and no place found. They keep the bought switch, planning/first_sensors.csv says why
SMALL = {
    ('A-Service-holder', 'load stopnew-1'): 'fingernew-1',
    ('A-Service-holder', 'load stopnew1'): 'fingernew1',
    ('A-Service-holder', 'load stopold-1'): 'fingerold-1',
    ('A-Service-holder', 'load stopold1'): 'fingerold1',
    ('H-Finger-jig', 'lock sensor-1'): 'hook-1',
    ('H-Finger-jig', 'lock sensor1'): 'hook1',
}
# mm, from the middle of pad 3 on the lower side of the board, as in electronics/I1/nest.csv and tools_coil/parts.py: across, along (the wires leave at the low end), away from the metal
HALF, END, FOOT, TOP = 8.8, 19.3, (-37.2, -25.2), 4.5  # tray across and along, its tongue, highest part on the board
COIL = 12.0
GAP, COVER = 1.2, 0.3  # board to metal, floor of the tray
NEAR = 0.8  # the same at a turning axis: the angle at which it switches is more exact there
GROWS = dict(petg=60e-6, alu=23e-6, steel=12e-6)  # by 1 K, books
BEHIND = 8.0  # nothing metallic within so much behind the coil, electronics/I1/README.md
COVERED = 5.0  # the part covers the coil by so much to each side at least: a steel target of 8 x 8 mm switches it, electronics/I1
AWAY = 4.0  # in another pose the part is at least so far away, or it does not lie in front of the coil. The switch lets go at 2.2 mm
GROOVE, BRIDGE = 3.2, 7.2  # half of the way for the cable under the bridge, and its height above the board's lower side
PLASTIC = ('pc', 'acetal', 'rubber', 'glass', 'pcb', 'petg', 'pom', 'felt', 'foam')
# Turning axes. up: 1 where the bracket stands on its plate and the switch looks down, -1 where it hangs and looks up. unit: the drive in Units/units.json whose piece "home_flag" the switch sees. coil: from the axis to the middle of the coil, along: which way the wires leave. foot: on this piece
# of that unit. The three numbers after the wires: from which radius on the disc is whole, how far the metal behind its missing half lies, and how large that is (hub or pulley). screws: M3 from the side that looks away from it, through so many mm of plastic. add: boxes of the bracket. The bridge over each tray is added by the program
AXES = [
    dict(no='I7', up=-1, machine='A-Service-holder', item='R7', foot=('A-Service-holder_R7_jaw-1', 'hanger'), screws=[(991.0, 2052.2), (1017.0, 2052.2)], thick=6.0,
         sees=[('A-Service-holder_R7_jaw-1', 10.0, '-y', 0.0, 4.0, 8.5), ('A-Service-holder_R7_jaw1', 10.0, '-y', 0.0, 4.0, 8.5)], metal=[(6.0, 'steel'), (-25.6, 'steel')],
         add=[(987.0, 2047.5, 775.0, 1021.0, 2056.3, 781.0), (1000.0, 2032.0, 750.4, 1008.0, 2056.3, 781.0), (1000.0, 2009.8, 750.4, 1008.0, 2040.0, 765.0)]),
    dict(no='I8', up=1, machine='E-Drive', item='R2', foot=('E-Drive_R2', 'plate'), screws=[(986.5, 2086.0), (1004.0, 2086.0)], thick=5.0,
         sees=[('E-Drive_R2', 20.0, '-y', 6.0, 4.0, 11.5)], metal=[(-53.0, 'alu'), (-13.0, 'steel')],
         add=[(981.0, 2078.2, 541.0, 1017.5, 2094.5, 546.0), (1009.5, 2045.8, 541.0, 1017.5, 2088.0, 605.6), (1009.5, 2045.8, 605.6, 1017.5, 2057.8, 618.0)]),
    dict(no='I9', up=1, machine='H-Assembly-jig', item='R7', foot=('H-Assembly-jig_R7_-25', 'plate'), screws=[(988.0, 2172.4), (1012.0, 2172.4)], thick=5.0,
         sees=[('H-Assembly-jig_R7_-25', 10.0, '+y', 4.3, 4.0, 7.0), ('H-Assembly-jig_R7_25', 10.0, '+y', 4.3, 4.0, 7.0)], metal=[(61.5, 'alu'), (-69.5, 'steel')],
         add=[(984.0, 2168.2, 620.0, 1016.0, 2180.0, 625.0), (996.0, 2168.2, 620.0, 1004.0, 2214.2, 639.0)]),
    dict(no='I10', up=-1, machine='N11', item='R4', foot=('N11_R4', 'angle'), screws=[(1081.0, 2162.1), (1111.0, 2162.1)], thick=6.0, sleeve=12.0,
         sees=[('N11_R4', 8.0, '-y', 0.0, 5.0, 11.2)], metal=[(20.0, 'steel'), (-27.5, 'steel')],
         add=[(1076.0, 2146.0, 732.5, 1116.0, 2165.8, 738.5), (1106.0, 2121.7, 720.0, 1112.0, 2156.0, 738.5)]),
]  # fmt: skip
GLUE = 150.0  # mm2 of a glued foot, as in src/holders.py
TRIES = 300  # places where an arm is looked for
STEP = 4.0  # mm between two places that are tried


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def meets(lo, hi, ob, slack=0.3):
    return len(ob) and bool(np.any(np.all((lo + slack < ob[:, 1]) & (hi - slack > ob[:, 0]), 1)))


def where(q, p, g):
    """The box of a part in each pose, as seen from the group of the holder."""
    lo, hi = (np.array(v, float) for v in box(p))
    out = []
    for P in q['poses'] or [{}]:
        z = np.array((P.get(p['group']) or [0, 0, 0])[:3], float) - np.array((P.get(g) or [0, 0, 0])[:3], float)
        out.append((lo + z, hi + z))
    return out


class Lie:
    """The tray at one place: n points from the metal to the board, along points from the wires to the coil."""

    def __init__(s, spot, n, along, gap=GAP):
        s.n, s.y, s.spot = n, along, spot
        s.x = np.cross(along, n)
        s.o = spot + n * gap - along * COIL  # middle of pad 3

    def box(s, x0, x1, y0, y1, z0, z1):
        a, b = (s.o + s.x * x + s.y * y + s.n * z for x, y, z in ((x0, y0, z0), (x1, y1, z1)))
        return np.minimum(a, b), np.maximum(a, b)

    def tray(s):
        return s.box(-HALF, HALF, FOOT[0], END, -COVER, TOP)

    def behind(s):
        return s.box(-HALF, HALF, COIL - HALF, COIL + HALF, 0.0, BEHIND + 2.0)

    def foot(s):
        return s.box(-HALF, HALF, *FOOT, -COVER, BRIDGE)


def lies(face, S):
    """Places in front of one face of the target: (Lie, way to the old foot)."""
    lo, hi, k, d = face
    n = np.zeros(3)
    n[k] = d
    o = [i for i in range(3) if i != k]
    at = []
    for i in o:
        a, b = lo[i] + COVERED, hi[i] - COVERED
        if b < a:
            return
        near = float(np.clip((S[0][i] + S[1][i]) / 2, a, b))
        v = {near, *np.arange(a, b + 0.01, STEP)}
        at.append(sorted((x for x in v if abs(x - near) <= 60), key=lambda x: abs(x - near)))
    for u, v in itertools.product(*at):
        p = np.zeros(3)
        p[k] = (hi if d > 0 else lo)[k]
        p[o[0]], p[o[1]] = u, v
        for i in o:
            for e in (1.0, -1.0):
                y = np.zeros(3)
                y[i] = e
                L = Lie(p, n, y)
                f = L.foot()
                yield L, float(np.linalg.norm(np.maximum(0, np.maximum(S[0] - f[1], f[0] - S[1]))))


def seen(L, T):
    """In which poses the target lies in front of the coil, and how far away it is in the others: [(True, 1.2), (False, 163.0) ...]"""
    c = L.spot + L.n * (GAP - 0.01)
    k = int(np.argmax(np.abs(L.n)))
    out = []
    for lo, hi in T:
        over = all(lo[i] <= c[i] <= hi[i] for i in range(3) if i != k)
        g = max(lo[k] - c[k], c[k] - hi[k], 0.0)
        side = float(np.linalg.norm([max(lo[i] - c[i], c[i] - hi[i], 0.0) for i in range(3)]))
        out.append((over and abs(g - GAP) < 0.1, round(g if over else side, 1)))
    return out


def rests(s, q, own, g):
    """The part of the machine on which the head lies with the largest face, and that face in mm2."""
    best = 0.0, ''
    ids = {p['id'] for p in own}
    for p in q['parts']:
        if p['group'] != g or p['payload'] or p['id'] in ids or p['material'] == 'rubber':
            continue
        lo, hi = (np.array(v, float) for v in box(p))
        for a in s['add']:
            a = np.array(a)
            both = np.minimum(a[3:], hi) - np.maximum(a[:3], lo)
            k = int(np.argmin(both))
            if abs(both[k]) > 0.6:
                continue
            area = float(np.prod(np.maximum(0, np.delete(both, k))))
            best = max(best, (round(area), holders.nm(p['name'])))
    return best


def one(job, item, target):
    """The head at one place, or the reasons why there is none."""
    m, q, rows, holes, scr, had, load = job
    x = next(r for r in rows if r['item'] == item)
    own = [p for p in q['parts'] if holders.nm(p['name']) == item]
    g = own[0]['group']
    S = np.min([box(p)[0] for p in own], 0).astype(float), np.max([box(p)[1] for p in own], 0).astype(float)
    t = next((p for p in q['parts'] if holders.nm(p['name']) == target), None)
    if t is None:
        return None, [f'{m} {item}: the machine has no part {target}']
    T = where(q, t, g)
    others = [p for p in q['parts'] if p not in own and p is not t]
    ob = np.array([v for p in others + had for v in swept(q, p, g)], float)
    metal = np.array([v for p in others + had for v in swept(q, p, g) if (p.get('material') or 'bought') not in PLASTIC], float)  # fmt: skip
    way = np.array(T, float)
    far = [float(np.linalg.norm(np.maximum(0, np.maximum(a - S[1], S[0] - b)))) for a, b in T]
    stands = sorted({tuple(map(float, (*a, *b))) for (a, b), f in zip(T, far) if f < min(far) + 0.5})
    faces = [(np.array(v[:3]), np.array(v[3:]), k, d) for v in stands for k in range(3) for d in (1, -1)]
    todo = sorted((v for f in faces for v in lies(f, S)), key=lambda v: v[1])
    why = {}
    tries = 0
    for L, _ in todo:
        tray = L.tray()
        if meets(*tray, ob):
            why['the tray has no room'] = why.get('the tray has no room', 0) + 1
            continue
        if meets(*tray, way):
            why['the part runs into the tray'] = why.get('the part runs into the tray', 0) + 1
            continue
        if meets(*L.behind(), metal) or meets(*L.behind(), way):
            why['metal behind the coil'] = why.get('metal behind the coil', 0) + 1
            continue
        look = seen(L, T)
        still = len({tuple(np.round(a, 1)) for a, _ in T}) == 1
        if not any(v for v, _ in look) or not still and not any(not v and d >= AWAY for v, d in look):
            why['the part never leaves the coil'] = why.get('the part never leaves the coil', 0) + 1
            continue
        if tries > TRIES:
            why[f'no arm found, {TRIES} places tried'] = 1
            break
        tries += 1
        lo, hi = L.foot()
        c, size = (lo + hi) / 2, hi - lo
        k = int(np.argmax(np.abs(L.n)))
        walls = [
            dict(centre=[*map(float, (tray[0] + tray[1]) / 2)], size=[*map(float, tray[1] - tray[0])], group=g, id='')
        ]
        clear = L.box(-HALF, HALF, FOOT[1] + 0.3, END + 0.5, -COVER - 0.4, BRIDGE)
        walls.append(
            dict(
                centre=[*map(float, (clear[0] + clear[1]) / 2)], size=[*map(float, clear[1] - clear[0])], group=g, id=''
            )
        )
        for i in range(3):
            for d in (1, -1):
                if (i, d) == (k, int(L.n[k])):
                    continue
                w, at = size.copy(), c.copy()
                w[i], at[i] = 1.0, c[i] + d * (size[i] / 2 + 1.5)
                walls.append(dict(centre=[*map(float, at)], size=[*map(float, w)], group=g, id=''))
        move = [dict(centre=[*map(float, (a + b) / 2)], size=[*map(float, b - a)], group=g, id='') for a, b in {(tuple(a), tuple(b)) for a, b in T} for a, b in [(np.array(a), np.array(b))]]  # fmt: skip
        looks = f"{'-' if L.n[k] > 0 else '+'}{'xyz'[k]}|{target}|{GAP:g}"
        y = dict(
            x, centre=' '.join(f'{v:.3f}' for v in c), box='x'.join(f'{v:.3f}' for v in size), looks='', how='beside'
        )
        y.pop('_on', None)
        q_ = dict(q, parts=[p for p in q['parts'] if p is not t])
        r, s = holders.job((m, q_, [y], holes, scr, [p for p in had if 'centre' in p] + walls + move, load))[0]
        if not s or r['result'][:5] == 'NEEDS' or r['result'] == 'taped on':
            why['no arm from there to the foot'] = why.get('no arm from there to the foot', 0) + 1
            continue
        posts = [L.box(*u, *FOOT, TOP - 2.3, BRIDGE + 0.5) for u in ((GROOVE, HALF), (-HALF, -GROOVE))]
        full = L.box(-HALF, HALF, *FOOT, BRIDGE, BRIDGE + 3.0)
        flat = lambda b: [round(float(v), 3) for v in (*b[0], *b[1])]
        s['add'] = [flat((np.array(a[:3]), np.array(a[3:]))) for a in s['add']] + [flat(full), *map(flat, posts)]
        if meets(*full, ob) or any(meets(*p, ob) for p in posts):
            why['no room for the bridge'] = why.get('no room for the bridge', 0) + 1
            continue
        a, b = tray
        s['cut'] = [flat((a - 0.3, b + 0.3)), flat(L.box(-GROOVE, GROOVE, FOOT[0] - 30, FOOT[1] + 1, -COVER, BRIDGE))]
        # the tray itself is cut out, then the two posts come back up to its tongue
        s['cut'][0] = flat(L.box(-HALF - 0.3, HALF + 0.3, FOOT[0] - 0.3, END + 0.3, -COVER - 0.3, 2.2))
        s['cut'].append(flat(L.box(-HALF - 0.3, HALF + 0.3, FOOT[1] + 0.2, END + 0.3, -COVER - 0.3, TOP + 0.5)))
        s['body'] = flat(L.box(-HALF, HALF, *FOOT, -COVER, 2.2))
        for e in (5.0, -5.0):
            p = L.o + L.x * e + L.y * (FOOT[1] - 8.5) + L.n * 2.2
            s['holes'] = [*s['holes'], ['thread', *map(float, np.round(p, 3)), k, int(L.n[k]), 2.5, 7.0, 0.0, 0.0]]
        s.pop('slant', None)
        area, on = rests(s, q, own, g)
        screwed = re.search(r'(bore|sunk|thread) [1-9]', r['fixing'])
        if not screwed and area < GLUE:
            why['nothing to stand on'] = why.get('nothing to stand on', 0) + 1
            continue
        near = [d for v, d in look if v]
        apart = [d for v, d in look if not v]
        return (
            dict(
                sees=target,
                size='x'.join(f'{v:.0f}' for v in np.ptp(np.array(s['add']).reshape(-1, 3), 0)),
                fixing=r['fixing'] if screwed else f'glued to {on}, {area:g} mm2',
                gap=min(near),
                away='' if still else max(apart),
                spot=' '.join(f'{v:.1f}' for v in L.spot),
                looks=looks[:2],
                wires={(0, 1): '+x', (0, -1): '-x', (1, 1): '+y', (1, -1): '-y', (2, 1): '+z', (2, -1): '-z'}[
                    int(np.argmax(np.abs(L.y))), int(-L.y[int(np.argmax(np.abs(L.y)))])
                ],
            ),
            s,
        ), []
    return None, [f'{m} {item}: ' + ', '.join(f'{k} {v}x' for k, v in sorted(why.items(), key=lambda v: -v[1])) if why else f'{m} {item}: no face of {target} is large enough']  # fmt: skip


def table(sees=SEES, todo=None):
    todo = {j[0]: j for j in (todo or holders.jobs()[0])}
    was = {(r['machine'], r['item']): r['no'] for r in rd(D / 'Holders/holders.csv')}
    rows, shapes, bad = [], {}, []
    with cf.ProcessPoolExecutor(4) as ex:  # each place on its own
        done = [ex.submit(one, todo[m], item, target) for (m, item), target in sees.items()]
        done = [v.result() for v in done]
    for n, (((m, item), target), (got, why)) in enumerate(zip(sees.items(), done), 1):
        bad += why
        if got:
            h, s = got
            shapes[f'I{n}'] = s
            rows.append(dict(no=f'I{n}', instead_of=was.get((m, item), ''), machine=m, item=item, variant='I1', result='bridge with an arm', size=h['size'], fixing=h['fixing'], hold='tray of electronics/I1/holder.pdf, 2 countersunk screws M2.5 x 10 from the side of the metal', material='PETG black, printed', quantity=1, boards=1, sees=h['sees'], gap_mm=h['gap'], away_mm=h['away'], spot=h['spot'], looks=h['looks'], wires=h['wires']))  # fmt: skip
    return rows, shapes, bad


def units():
    return {
        e['name']: {b['name']: b for b in e['boxes']}
        for e in json.loads((D / 'Units/units.json').read_text(encoding='utf-8'))
    }


def flag(U, name, side):
    """The flag of a unit: middle of its shaft, radius, the face that the coil looks at, and its height there. side: +1 if the coil stands above it."""
    b = U[name]['home_flag']
    lo, hi = (np.array(v) for v in b['box'])
    c = next(
        np.array(b['box']).mean(0)
        for n, b in U[name].items()
        if n in ('spindle', 'motor_shaft') and np.all(np.abs(np.array(b['box']).mean(0) - (lo + hi) / 2)[:2] < 13)
    )
    return (
        c[:2],
        float((hi - lo)[1] / 2),
        float(hi[2] if side > 0 else lo[2]),
        float(hi[2] - lo[2]),
        float(np.sign(((lo + hi) / 2 - np.array([*c[:2], 0]))[0])),
    )


def trays(a, U):
    """Where the boards of one bracket lie: [(Lie, unit)]"""
    out = []
    for name, off, w, *_ in a['sees']:
        up = float(a['up'])
        c, _, z, _, _ = flag(U, name, up)
        y = np.array([0.0, 1.0 if w[0] == '-' else -1.0, 0.0])
        out.append((Lie(np.array([c[0], c[1] - y[1] * off, z]), np.array([0.0, 0.0, up]), y, NEAR), name))
    return out


def warm(a, L, k=10.0):
    """How much wider the gap gets by k degrees: the printed bracket from its foot to the board, and the metal from there to the bearing that holds the shaft and back to the flag."""
    foot = a['add'][0][2] if a['up'] > 0 else a['add'][0][5]
    return k * (GROWS['petg'] * abs(L.o[2] - foot) + sum(GROWS[m] * v for v, m in a['metal']))


def turning(which=AXES, U=None):
    """The brackets of the turning axes: rows and shapes in the form of table()."""
    U = U or units()
    rows, shapes = [], {}
    flat = lambda b: [round(float(v), 3) for v in (*b[0], *b[1])]
    for a in which:
        T = trays(a, U)
        up = T[0][0].n[2]
        add, cut, body, holes = [list(map(float, b)) for b in a['add']], [], [], []
        wall = np.array(a['add'][-1])
        for L, _ in T:
            lo, hi = L.box(-HALF, HALF, *FOOT, BRIDGE, BRIDGE + 3.0)
            lo[0], hi[0] = min(lo[0], wall[0]), max(hi[0], wall[3])  # as far as the wall
            add += [
                flat((lo, hi)),
                *(flat(L.box(*u, *FOOT, TOP - 2.3, BRIDGE + 0.5)) for u in ((GROOVE, HALF), (-HALF, -GROOVE))),
            ]
            cut += [flat(L.box(-HALF - 0.3, HALF + 0.3, FOOT[0] - 0.3, END + 0.3, -COVER - 0.3, 2.2)), flat(L.box(-GROOVE, GROOVE, FOOT[0] - 30, FOOT[1] + 1, -COVER, BRIDGE)),
                    flat(L.box(-HALF - 0.3, HALF + 0.3, FOOT[1] + 0.2, END + 0.3, -COVER - 0.3, TOP + 0.5))]  # fmt: skip
            body.append(flat(L.box(-HALF, HALF, *FOOT, -COVER, 2.2)))
            for e in (5.0, -5.0):
                p = L.o + L.x * e + L.y * (FOOT[1] - 8.5) + L.n * 2.2
                holes.append(['thread', *map(float, np.round(p, 3)), 2, int(up), 2.5, 7.0, 0.0, 0.0])
        z = a['add'][0][2] if up > 0 else a['add'][0][5]
        holes = [['bore', *p, z, 2, int(up), 3.0, 0.0, 5.5, a['thick']] for p in a['screws']] + holes
        no, n = a['no'], len(T)
        shapes[no] = dict(add=add, cut=cut, holes=holes, body=body[0], **({'bodies': body} if n > 1 else {}))
        rows.append(dict(no=no, instead_of='', machine=a['machine'], item=a['item'], variant='I1', result=f"bracket for {n} switch{'es' if n > 1 else ''}",
                         size='x'.join(f'{v:.0f}' for v in np.ptp(np.array(add).reshape(-1, 3), 0)), fixing=f"2 screws M3 x {'25' if a.get('sleeve') else '12' if a['thick'] > 5.5 or a['machine'] == 'E-Drive' else '10'} into the {a['foot'][1]} of the drive" + (f", each through a steel sleeve of {a['sleeve']:g} mm" if a.get('sleeve') else ''),
                         hold=f"{n} x tray of electronics/I1/holder.pdf, 2 countersunk screws M2.5 x 10 each from the side of the metal", material='PETG black, printed', quantity=1, boards=n,
                         sees='home_flag of ' + ' and '.join(u for _, u in T), gap_mm=NEAR, away_mm=round(min(flag(U, u, up)[3] for _, u in T) + NEAR, 1),
                         spot=' and '.join(' '.join(f'{v:.1f}' for v in L.spot) for L, _ in T), looks='-z' if up > 0 else '+z', wires=a['sees'][0][2]))  # fmt: skip
    return rows, shapes


def flags(which=AXES, U=None):
    """What the coil sees of each flag: for src/homeswitch.py and for the simulation in verify/src/models/metal_switch.rs."""
    U = U or units()
    out = []
    for a in which:
        for (L, u), (_, off, _, inner, step, hub) in zip(trays(a, U), a['sees']):
            out.append(dict(head=a['no'], axis=f"{a['machine']}/{a['item']}", unit=u, coil_at_mm=off, flag_from_mm=inner, flag_to_mm=round(flag(U, u, L.n[2])[1], 1), step_mm=step, metal_behind_to_mm=hub, gap_mm=NEAR, grows_mm=round(warm(a, L), 4)))  # fmt: skip
    return out


def of_axes(rows, shapes, todo, which=AXES, U=None):
    """The brackets of the turning axes against every pose of their machine."""
    U = U or units()
    bad = []
    for a in which:
        m, s, no = a['machine'], shapes[a['no']], a['no']
        r = next(r for r in rows if r['no'] == no)
        q, had = todo[m][1], todo[m][5]
        plate = U[a['foot'][0]][a['foot'][1]]
        g = plate['group']
        gone = bodies.replaced().get(m, set())
        ob = [
            (p.get('name', 'motor or holder'), p.get('material') or 'bought', lo, hi)
            for p in q['parts'] + had
            if p.get('id') not in gone or not p.get('id')
            for lo, hi in swept(q, p, g)
        ]
        T = trays(a, U)
        say = lambda t: bad.append(f'{no} {m} {a["item"]}: {t}')
        own = {f'{u} home_flag' for _, u in T}
        parts = (
            [np.array(b) for b in s['add']]
            + [np.concatenate(L.tray()) for L, _ in T]
            + [np.concatenate(L.box(-GROOVE, GROOVE, FOOT[0] - 15, FOOT[0], -COVER, BRIDGE)) for L, _ in T]
        )
        hit = {
            n
            for b in parts
            for n, _, lo, hi in ob
            if n not in own and np.all(b[:3] + 0.35 < hi) and np.all(b[3:] - 0.35 > lo)
        }
        [say(f'runs into {n}') for n in sorted(hit)]
        for v in rd(D / 'data/cable_loops.csv'):  # the room of the cables that move with the group of the bracket
            if v['machine'] == m and g in (v['group'], v['carried_by']) and v['centre'] and v['room_mm']:
                c, w = np.array(v['centre'].split(), float), np.array(v['room_mm'].split('x'), float) / 2
                if any(np.all(b[:3] + 0.35 < c + w) and np.all(b[3:] - 0.35 > c - w) for b in parts[: -len(T)]):
                    say(f"stands in the loop of the cables from {v['carried_by']} to {v['group']}")
        left, one = [np.array(b) for b in s['add'][1:]], [np.array(s['add'][0])]
        while near_ := [
            b for b in left if any(np.all(b[:3] <= o[3:] + 0.01) and np.all(b[3:] >= o[:3] - 0.01) for o in one)
        ]:
            one += near_
            left = [b for b in left if not any(b is n for n in near_)]
        if left:
            say('is not one piece')
        rings = []
        for i, (L, u) in enumerate(T):
            c, R, face, high, side = flag(U, u, L.n[2])
            lo, hi = U[u]['home_flag']['box']
            f = np.array([lo, hi], float)
            low, top = (face - 4.0, face) if L.n[2] > 0 else (face, face + 4.0)  # its disc
            rings.append((c, R, low, top))
            for b in [np.array(b) for b in s['add']] + [np.concatenate(k.tray()) for k, _ in T]:
                if (
                    b[2] < top + 0.5
                    and b[5] > low - 0.5
                    and np.hypot(*np.maximum(0, np.maximum(b[:2] - c, c - b[3:5]))) < R + 0.8
                ):
                    if not (
                        min(b[5], top) - max(b[2], low) < 0 and abs(b[2] - top if L.n[2] > 0 else low - b[5]) > 0.8
                    ):
                        say(f'the flag of {u} meets the bracket')
            for n, _, x, y in ob:
                # what turns on the same shaft, and the plate of the drive with its bore for the flag, stay away from the disc itself
                if (
                    n in own
                    or x[2] >= top - 0.05
                    or y[2] <= low + 0.05
                    or n.split(' ')[-1] in ('spindle', 'motor_shaft')
                    or n == 'Spindle'
                ):
                    continue
                if np.hypot(*np.maximum(0, np.maximum(x[:2] - c, c - y[:2]))) < R + 0.5:
                    say(f'the flag of {u} meets {n} as it turns')
            for b, e in [(b, e) for k, (b, e, *_) in enumerate(rings[:-1])]:
                if np.hypot(*(b - c)) < e + R + 0.8:
                    say('two flags meet')
            at = L.spot[:2] - c
            d = float(np.hypot(*at))
            if (
                abs(NEAR - (L.o - L.spot)[2] * L.n[2]) > 1e-6
                or abs(L.spot[2] - face) > 0.05
                or not 0.4 <= NEAR - COVER <= 1.4
            ):
                say(f'the coil does not stand in front of the flag of {u}')
            if (
                d < COVERED - 0.8 or d + 4.0 > R + 0.01
            ):  # a target of 8 x 8 mm lies wholly on the disc when its half stands there
                say(f'the flag of {u} does not cover the coil')
            if not U[u]['home_flag']['mat'].startswith('EN AW-'):
                say(f'the flag of {u} is not of aluminium, for which verify calculates the angle')
            if side == 0 or high < 3.9:
                say(f'the flag of {u} is no half disc of 4 mm')
            lo, hi = L.behind()
            for n, mt, x, y in ob:
                if mt not in PLASTIC and n not in own and np.all(lo + 0.05 < y) and np.all(hi - 0.05 > x):
                    say(f'metal behind the coil: {n}')
        up = T[0][0].n[2]
        z = a['add'][0][2] if up > 0 else a['add'][0][5]
        if a.get('sleeve'):  # sleeves of the drive between its plate and the foot
            got = [np.array(b['box']) for n, b in U[a['foot'][0]].items() if n.startswith('home_post')]
            for x, y in a['screws']:
                if not any(
                    np.hypot(*(b.mean(0)[:2] - (x, y))) < 0.05
                    and abs(np.ptp(b[:, 2]) - a['sleeve']) < 0.05
                    and min(abs(b[:, 2] - z)) < 0.05
                    for b in got
                ):
                    say(f'no sleeve at {x:g} {y:g}')
            z -= up * a['sleeve']
        if not any(abs(c[1 if up > 0 else 0][2] - z) < 0.05 for c in plate['cells']):
            say(f"its foot does not lie on the {a['foot'][1]}")
        for x, y in a['screws']:
            f = a['add'][0]
            if not (f[0] + 2.9 < x < f[3] - 2.9 and f[1] + 2.9 < y < f[4] - 2.9):
                say(f'a screw at {x:g} {y:g} has no room in its foot')
            round_it = [(x + 2.5 * i, y + 2.5 * j) for i in (-1, 1) for j in (-1, 1)]
            if not all(
                any(
                    lo[0] - 0.05 <= u <= hi[0] + 0.05
                    and lo[1] - 0.05 <= v <= hi[1] + 0.05
                    and lo[2] - 0.1 <= z <= hi[2] + 0.1
                    for lo, hi in plate['cells']
                )
                for u, v in round_it
            ):
                say(f"no metal for the screw at {x:g} {y:g} in the {a['foot'][1]}")
            for b in s['add'][1:]:  # the key comes straight from the side that looks away from the plate
                if (
                    b[0] - 3.05 < x < b[3] + 3.05
                    and b[1] - 3.05 < y < b[4] + 3.05
                    and (b[5] > a['add'][0][5] + 0.1 if up > 0 else b[2] < a['add'][0][2] - 0.1)
                ):
                    say(f'the key does not get to the screw at {x:g} {y:g}')
        if len(T) != r['hold'].count(' x tray') and not r['hold'].startswith(f'{len(T)} x'):
            say('wrong number of trays')
    return sorted(set(bad))


def prove(rows, shapes, todo):
    """Looks at finished heads once more, without the search: what they touch, what they see, on what they stand."""
    bad = []
    for r in rows:
        m, item = r['machine'], r['item']
        q, had, s = todo[m][1], todo[m][5], shapes[r['no']]
        own = [p for p in q['parts'] if holders.nm(p['name']) == item]
        t = next((p for p in q['parts'] if holders.nm(p['name']) == r['sees']), None)
        if not own or not t:
            bad.append(f"{r['no']} {m} {item}: {r['sees'] if own else item} is not in the machine")
            continue
        g = own[0]['group']
        ob = [
            (p.get('name', 'another holder'), a, b)
            for p in q['parts'] + had
            if p not in own and p.get('name') != item
            for a, b in swept(q, p, g)
        ]
        k, d = 'xyz'.index(r['looks'][1]), 1 if r['looks'][0] == '-' else -1
        n, spot = np.zeros(3), np.array([float(v) for v in r['spot'].split()])
        n[k] = d
        y = np.zeros(3)
        y['xyz'.index(r['wires'][1])] = -1 if r['wires'][0] == '+' else 1
        L = Lie(spot, n, y)
        for a in [*s['add'], np.concatenate(L.tray())]:
            a = np.array(a)
            hit = {n_ for n_, lo, hi in ob if np.all(a[:3] + 0.35 < hi) and np.all(a[3:] - 0.35 > lo)}
            bad += [f"{r['no']} {m} {item}: runs into {n_}" for n_ in sorted(hit)]
        look = seen(L, where(q, t, g))
        if not any(v for v, _ in look):
            bad.append(f"{r['no']} {m} {item}: does not see {r['sees']} in any pose")
        area, on = rests(s, q, own, g)
        if area < GLUE and 'glued' in r['fixing'] or not on:
            bad.append(f"{r['no']} {m} {item}: stands on nothing")
    return bad


def shifted(shapes, no, v):
    v = np.array([*v, *v], float)
    return shapes | {no: shapes[no] | {'add': [list(np.array(a) + v) for a in shapes[no]['add']]}}


def test():
    """Faults that the search and the last look have to notice."""
    jobs = holders.jobs()[0]
    todo = {j[0]: j for j in jobs}
    rows, shapes, bad = table(todo=jobs)
    bad += prove(rows, shapes, todo)
    r7, s7 = turning()
    bad += of_axes(r7, s7, todo)
    first = {r['no']: r for r in rows}
    done = [('the heads as they are', not bad)]
    look = lambda name, R, S: done.append((name, bool(prove(R, S, todo))))
    for no, r in first.items():
        k = 'xyz'.index(r['looks'][1])
        z = np.zeros(3)
        z[k] = -12.0 if r['looks'][0] == '-' else 12.0
        look(f'{no} hangs 60 mm in the air', [r], shifted(shapes, no, -5 * z))
        at = np.array([float(v) for v in r['spot'].split()])
        spot = lambda v: r | dict(spot=' '.join(f'{x:.1f}' for x in v))
        look(f'{no} stands 12 mm nearer', [spot(at + z)], shifted(shapes, no, z))
        at[k] += -np.sign(z[k]) * 5
        look(f'{no} is 5 mm too far away to see', [spot(at)], shapes)
        look(f'{no} shall see a part that is not there', [r | dict(sees='no such part')], shapes)
    for k, v in (
        ('a finger of 10 mm', ('A-Service-holder', 'load stopnew-1')),
        ('a hook of 8 x 5 mm', ('H-Finger-jig', 'lock sensor-1')),
    ):
        done.append((k + ' is too small', bool(table({v: SMALL[v]}, jobs)[2])))
    # the brackets of the turning axes
    import copy

    U = units()
    drawn = {a['no']: a for a in AXES}

    def plant(name, no, change, way=None):
        a, V = copy.deepcopy(drawn[no]), copy.deepcopy(U)
        change(a, V)
        r, s = turning([a], V)
        done.append((f'{no}: {name}', bool(of_axes(r, way(s) if way else s, todo, [a], V))))

    def coil(a, V, d):
        a['sees'] = [(u, d, *v) for u, _, *v in a['sees']]

    def disc(a, V, d):
        b = V[a['sees'][0][0]]['home_flag']['box']
        b[0], b[1] = [b[0][0] - d, b[0][1] - d, b[0][2]], [b[1][0] + d, b[1][1] + d, b[1][2]]

    def lift(a, V, d):
        for u, *_ in a['sees']:
            for k in (0, 1):
                V[u]['home_flag']['box'][k][2] += d

    for no in drawn:
        plant('a screw beside the foot', no, lambda a, V: a.update(screws=[(0.0, 0.0), *a['screws'][1:]]))
        plant('the coil looks past the rim of the disc', no, lambda a, V: coil(a, V, 26.0))
        plant('the coil looks at the shaft', no, lambda a, V: coil(a, V, 2.0))
        plant('the disc is 60 mm larger', no, lambda a, V: disc(a, V, 60.0))
        plant(
            'the foot ends 3 mm before its plate',
            no,
            lambda a, V: a['add'].__setitem__(
                0, tuple(v - 3.0 * a['up'] * (i % 3 == 2) for i, v in enumerate(a['add'][0]))
            ),
        )
        plant('the flag stands 40 mm nearer', no, lambda a, V: lift(a, V, 40.0 * a['up']))
        plant('the wall is 60 mm deeper and 15 mm wider', no, lambda a, V: a['add'].append((a['add'][-1][0] - 15.0, a['add'][-1][1] - 60.0, a['add'][-1][2], a['add'][-1][3] + 15.0, a['add'][-1][4] + 60.0, a['add'][-1][5])))  # fmt: skip
    plant('the disc is of steel', 'I8', lambda a, V: V['E-Drive_R2']['home_flag'].update(mat='steel C45'))
    plant('its sleeves are 2 mm short', 'I10', lambda a, V: V['N11_R4']['home_post_1']['box'][0].__setitem__(2, 740.5))
    for name, ok in done:
        if not ok:
            print('  not noticed:', name)
    print(f'switch heads: {sum(ok for _, ok in done)} of {len(done)} as expected')
    return [n for n, ok in done if not ok]


def main(check):
    jobs = holders.jobs()[0]
    rows, shapes, bad = table(todo=jobs)
    bad += prove(rows, shapes, {j[0]: j for j in jobs})
    more, new = turning()
    bad += of_axes(more, new, {j[0]: j for j in jobs})
    rows, shapes = rows + more, shapes | new
    f = io.StringIO()
    if rows:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    out = E / 'holders'
    g = io.StringIO()
    w = csv.DictWriter(g, list(flags()[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(flags())
    for file, text in (
        ('holders.csv', f.getvalue()),
        ('flags.csv', g.getvalue()),
        ('shapes.json', json.dumps(shapes, indent=1) + '\n'),
    ):
        if check:
            if not (out / file).exists() or (out / file).read_text(encoding='utf-8') != text:
                bad.append(f'{file} is old, run src/switchholder.py')
        else:
            out.mkdir(exist_ok=True)
            (out / file).write_text(text, encoding='utf-8', newline='\n')
    print(
        f'{len(rows)} heads for I1 of {len(SEES) + len(AXES)} places | faults {len(bad)}',
        *bad,
        sep='\n' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if (test() if '--test' in sys.argv else main('--check' in sys.argv)) else 0)
