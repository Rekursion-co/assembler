"""Heads for our own metal switch I1 at the places of the first line that have the bought switch E2S-W15 today. Writes electronics/I1/holders.

Each switch has one part that it shall see, SEES below. The coil goes 1.2 mm in front of a face of that part, where the part stands when it has to be seen.
The board lies in the printed tray of electronics/I1/holder.pdf. The tray hangs with two countersunk screws M2.5 on a bridge, the cable leaves under the bridge, and an arm
goes from the bridge to the foot that the study drew. Checked against every pose of the machine: no part meets tray or arm, no metal comes within 8 mm behind the coil,
the part is seen in the pose where it has to be seen and is far enough away in another one.
--check writes nothing, --test plants faults. Then, for the solids: "$FREECAD_PYTHON" -B src/holdersolid.py 0 1 ../electronics/I1/holders
"""

import concurrent.futures as cf
import csv, io, itertools, json, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np

import holders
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
BEHIND = 8.0  # nothing metallic within so much behind the coil, electronics/I1/README.md
COVERED = 5.0  # the part covers the coil by so much to each side at least: a steel target of 8 x 8 mm switches it, electronics/I1
AWAY = 4.0  # in another pose the part is at least so far away, or it does not lie in front of the coil. The switch lets go at 2.2 mm
GROOVE, BRIDGE = 3.2, 7.2  # half of the way for the cable under the bridge, and its height above the board's lower side
PLASTIC = ('pc', 'acetal', 'rubber', 'glass', 'pcb', 'petg', 'pom', 'felt', 'foam')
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

    def __init__(s, spot, n, along):
        s.n, s.y, s.spot = n, along, spot
        s.x = np.cross(along, n)
        s.o = spot + n * GAP - along * COIL  # middle of pad 3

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
        walls = [dict(centre=[*map(float, (tray[0] + tray[1]) / 2)], size=[*map(float, tray[1] - tray[0])], group=g, id='')]
        clear = L.box(-HALF, HALF, FOOT[1] + 0.3, END + 0.5, -COVER - 0.4, BRIDGE)
        walls.append(dict(centre=[*map(float, (clear[0] + clear[1]) / 2)], size=[*map(float, clear[1] - clear[0])], group=g, id=''))
        for i in range(3):
            for d in (1, -1):
                if (i, d) == (k, int(L.n[k])):
                    continue
                w, at = size.copy(), c.copy()
                w[i], at[i] = 1.0, c[i] + d * (size[i] / 2 + 1.5)
                walls.append(dict(centre=[*map(float, at)], size=[*map(float, w)], group=g, id=''))
        move = [dict(centre=[*map(float, (a + b) / 2)], size=[*map(float, b - a)], group=g, id='') for a, b in {(tuple(a), tuple(b)) for a, b in T} for a, b in [(np.array(a), np.array(b))]]  # fmt: skip
        looks = f"{'-' if L.n[k] > 0 else '+'}{'xyz'[k]}|{target}|{GAP:g}"
        y = dict(x, centre=' '.join(f'{v:.3f}' for v in c), box='x'.join(f'{v:.3f}' for v in size), looks='', how='beside')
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
            rows.append(dict(no=f'I{n}', instead_of=was.get((m, item), ''), machine=m, item=item, variant='I1', result='bridge with an arm', size=h['size'], fixing=h['fixing'], hold='tray of electronics/I1/holder.pdf, 2 countersunk screws M2.5 x 10 from the side of the metal', material='PETG black, printed', quantity=1, sees=h['sees'], gap_mm=h['gap'], away_mm=h['away'], spot=h['spot'], looks=h['looks'], wires=h['wires']))  # fmt: skip
    return rows, shapes, bad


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
        ob = [(p.get('name', 'another holder'), a, b) for p in q['parts'] + had if p not in own and p.get('name') != item for a, b in swept(q, p, g)]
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
    for k, v in (('a finger of 10 mm', ('A-Service-holder', 'load stopnew-1')), ('a hook of 8 x 5 mm', ('H-Finger-jig', 'lock sensor-1'))):
        done.append((k + ' is too small', bool(table({v: SMALL[v]}, jobs)[2])))
    for name, ok in done:
        if not ok:
            print('  not noticed:', name)
    print(f'switch heads: {sum(ok for _, ok in done)} of {len(done)} as expected')
    return [n for n, ok in done if not ok]


def main(check):
    jobs = holders.jobs()[0]
    rows, shapes, bad = table(todo=jobs)
    bad += prove(rows, shapes, {j[0]: j for j in jobs})
    f = io.StringIO()
    if rows:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    out = E / 'holders'
    for file, text in (('holders.csv', f.getvalue()), ('shapes.json', json.dumps(shapes, indent=1) + '\n')):
        if check:
            if not (out / file).exists() or (out / file).read_text(encoding='utf-8') != text:
                bad.append(f'{file} is old, run src/switchholder.py')
        else:
            out.mkdir(exist_ok=True)
            (out / file).write_text(text, encoding='utf-8', newline='\n')
    print(f'{len(rows)} heads for I1 of {len(SEES)} places | faults {len(bad)}', *bad, sep='\n' if bad else ' ')
    return bad


if __name__ == '__main__':
    sys.exit(1 if (test() if '--test' in sys.argv else main('--check' in sys.argv)) else 0)
