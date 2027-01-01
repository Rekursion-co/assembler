"""One solid and one STEP file for every made part of the driven stages: rail bars, bearing blocks, nut housings, motor plates and coupling housings, belt pulley forks, belt clamps,
racks, hubs, bushes and shafts. The mounting screws come from Stages/fixings.csv. Checks: one valid solid, no screw hole breaks into a bore or another hole.
Run with FreeCAD's Python: stageparts.py part of parts. Without arguments (any Python): starts eight of them and writes Stages/stageparts.csv.
--clamps: only the belt clamps of the second stages against their belts. --clamps-test: the same with planted faults.
"""

import sys

sys.dont_write_bytecode = True
if len(sys.argv) > 2:
    import FreeCAD, Part  # first, because its start-up removes names that were imported before it
import copy, csv, json, math, pathlib, re, subprocess, collections as C
import motorend

H = pathlib.Path(__file__).resolve().parents[1]
S = H / 'Stages'
F = S / 'made'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
RAIL = {
    'MGN5': (15, 2, 5),
    'MGN7': (15, 2, 5),
    'MGN9': (20, 3, 5),
    'MGN12': (25, 3, 5),
    'MGN15': (40, 3, 7.5),
}  # screw pitch, screw, least end distance
LINE = {
    '8 x 5': (17, 6, 706, 18, 3),
    '8 x 10': (17, 6, 706, 18, 3),
    '8 x 2': (17, 6, 706, 16, 3),
    '10 x 10': (22, 8, 708, 24, 4),
}  # bearing outside, journal, bearing, body of the nut (measure the first one), cap screw
MADE_ENDS = (
    'motor plate',
    'coupling housing',
    'belt cover',
    'centring ring',
    'bearing sleeve',
    'pulley shaft',
)  # built in motorend.py
ENDS = {}


def jobs():
    """Every made body: name, kind, box in room coordinates, travel axis, data. Hubs, bushes and shafts have no place of their own."""
    out = []
    ENDS.update(motorend.ends())
    info = {(r['axis'], r['item']): r for r in rd(H / 'data/stages.csv')}
    for r in json.loads((H / 'data/stages.json').read_text()):
        q = info[r['axis'], r['item']]
        k = r['_k']
        tag = (
            lambda role: f"{r['axis'].replace('/', '_')}_{re.sub('[^A-Za-z0-9-]+', '_', r['item'].split(' + ')[0])}_{role.replace(' ', '_')}"
        )
        n = C.Counter()
        B = {v['role']: v for v in r['_solids']}
        made = not q['part_number']
        for v in r['_solids']:
            role = v['role']
            n[role] += 1
            d = dict(
                axis=r['axis'],
                item=r['item'],
                role=role,
                group=v['group'],
                lo=v['lo'],
                hi=v['hi'],
                k=k,
                faces=v['faces'],
                line=q['line'],
                rail=q['rail'],
                stroke=float(q['stroke']),
                motor=q['motor'],
            )
            if role == 'belt clamp':
                d['loop'] = (B['belt loop']['lo'], B['belt loop']['hi'])
                u = v['faces'][1][0]
                d['rail_side'] = 1 if B['rail']['lo'][u] + B['rail']['hi'][u] > v['lo'][u] + v['hi'][u] else -1
            if role in ('rail', 'fixed block', 'free block', 'nut', 'rack', 'belt clamp') and made:
                out.append(dict(d, name=tag(role) + (f'_{n[role]}' if n[role] > 1 else '')))
            if role == 'motor' and (r['axis'], r['item']) in ENDS:  # motorend.py
                e = ENDS[r['axis'], r['item']]
                names = ['motor plate', 'belt cover'] if e['belt'] else ['coupling housing']
                names += ['centring ring'] if not e['belt'] and e['motor'] == 42 else []
                names += [] if e['own'] else ['bearing sleeve', 'pulley shaft']
                out += [dict(d, name=tag(n_), role=n_) for n_ in names]
    for i, r in enumerate(
        x
        for x in rd(H / 'Parts/mechanics.csv')
        if x['made_here'] and x['role'] in ('output hub', 'reducing bush', 'gearhead ring', 'cross shaft', 'line shaft')
    ):
        out.append(
            dict(
                name=f"{r['axis'].replace('/', '_')}_{re.sub('[^A-Za-z0-9-]+', '_', r['item'].split(' + ')[0])}_{r['role'].replace(' ', '_')}_{i}",
                role=r['role'],
                axis=r['axis'],
                item=r['item'],
                detail=r['detail'],
                group='',
            )
        )
    return out


# S3M belt, 10 mm wide, round 20 teeth: distances from the middle of the loop, and the clamp for it
RUN = 12.0  # half the room of the loop: here the block of the clamp begins
LAND, BACK, TEETH = 9.17, 10.15, 7.95  # foot of the teeth, back of the belt, tips of the teeth
JAW, STRIP = 5.5, 1.0  # inner side of the jaw in the loop, steel strip on the back of the belt
SLOT = BACK + STRIP + 0.42  # the slot ends here: the strip has 0.4 mm to go
WALL = 1.8  # closed side of the slot


def clamp_places(j, SC):
    """Axes of a belt clamp: k along the belt, t across the loop with its way out, u along the teeth with the side that stays closed (the side of the bracket, or else of the rail), and where the set screw goes (along k, along u)."""
    k, (t, out), u = j['k'], j['faces'][0], j['faces'][1][0]
    lo, hi = j['lo'], j['hi']
    near = [s for s in SC if s['on']]
    into = lambda s: s['d'] if s['thread'] else -s['d']
    side = next((-into(s) for s in near if s['k'] == u), j['rail_side'])
    best = None
    for a in range(45, 156, 5):  # 4.5 to 15.5 mm along the belt
        for c in range(50, 91, 5):
            at = {k: lo[k] + a / 10, u: lo[u] + c / 10}
            free = 9.0
            for s in near:
                r = (0.84 if s['thread'] else 1.1) * s['M'] / 2
                if s['k'] == u:
                    d = abs(at[k] - s['p'][k])
                    end = s['p'][u] + into(s) * (s['depth'] + 1)
                    if min(s['p'][u], end) - 2 > at[u] or at[u] > max(s['p'][u], end) + 2:
                        continue
                else:
                    d = math.dist((at[k], at[u]), (s['p'][k], s['p'][u]))
                free = min(free, d - r - 2.0)
            far = math.dist((a / 10, c / 10), ((hi[k] - lo[k]) / 2, (hi[u] - lo[u]) / 2))
            if free >= 1.0 and (best is None or far < best[0]):
                best = far, at[k], at[u]
    return dict(k=k, t=t, out=out, u=u, closed=side, screw=best and best[1:])


def clamp(j, SC):
    """The belt slides into the block from the side. Its teeth lie in half round grooves, a set screw presses a steel strip on its back."""
    import FreeCAD, Part

    c = clamp_places(j, SC)
    k, t, out, u, closed = (c[n] for n in ('k', 't', 'out', 'u', 'closed'))
    lo, hi = list(j['lo']), list(j['hi'])
    mid = (lo[t] if out > 0 else hi[t]) - out * RUN  # the middle of the loop
    at = lambda d: mid + out * d

    def block(a, b, k0, k1, u0, u1):
        P, Q = [0] * 3, [0] * 3
        P[t], Q[t] = sorted((at(a), at(b)))
        P[k], Q[k], (P[u], Q[u]) = k0, k1, sorted((u0, u1))
        return Part.makeBox(*(Q[i] - P[i] for i in range(3)), FreeCAD.Vector(*P))

    def rod(way, centre, a, b, dia):
        P = [0] * 3
        for i, v in centre.items():
            P[i] = v
        P[way] = min(a, b)
        return Part.makeCylinder(dia / 2, abs(b - a), FreeCAD.Vector(*P), FreeCAD.Vector(*(float(i == way) for i in range(3))))  # fmt: skip

    wall = hi[u] if closed > 0 else lo[u]  # the closed side, towards the bracket
    gate = lo[u] if closed > 0 else hi[u]  # the belt goes in here
    b = block(JAW, RUN + 8, lo[k], hi[k], lo[u], hi[u])
    foot = wall - closed * WALL
    b = b.cut(block(LAND, SLOT, lo[k] - 1, hi[k] + 1, foot, gate - closed))
    n = int((hi[k] - lo[k]) // 3)
    first = ((hi[k] - lo[k]) - 3 * (n - 1)) / 2
    for i in range(n):
        b = b.cut(rod(u, {k: lo[k] + first + 3 * i, t: at(LAND - 0.25)}, foot, gate - closed, 2.0))
    if not c['screw']:
        raise ValueError('no place for the set screw beside the screws of the bracket')
    b = b.cut(rod(t, {k: c['screw'][0], u: c['screw'][1]}, at(LAND + 0.1), at(RUN + 9), 3.3))
    note = f'aluminium. Drill the {n} grooves 2.0 first, 3.00 mm apart, then mill the slot {SLOT - LAND:.1f} high: it leaves them half open. The belt slides in from the side, its teeth in the grooves. On its back lies a steel strip 10 x 1 x 20 mm, held by one set screw M4x8, 0.3 Nm. Tighten it before the clamp goes onto its bracket'  # fmt: skip
    return b, note


def clamp_faults(j, SC):
    """What is wrong with the place of one clamp: teeth on the side of the belt, belt inside the slot, jaw clear of the pulley, wall strong enough."""
    c, bad = clamp_places(j, SC), []
    lo, hi = j['lo'], j['hi']
    L, B = j['loop']
    mid = (L[c['t']] + B[c['t']]) / 2
    face = lo[c['t']] if c['out'] > 0 else hi[c['t']]
    if abs(c['out'] * (face - mid) - RUN) > 0.05:
        bad.append(f"the clamp begins {c['out'] * (face - mid):.1f} mm from the middle of the loop, not {RUN}")
    if abs((L[c['u']] + B[c['u']]) / 2 - (lo[c['u']] + hi[c['u']]) / 2) > 0.05 or hi[c['u']] - lo[c['u']] < 10 + 2 * WALL:  # fmt: skip
        bad.append('the slot does not stand over the belt')
    gap = min(abs(lo[c['k']] - L[c['k']]), abs(B[c['k']] - hi[c['k']])) - 11 - math.sqrt(11.5**2 - JAW**2)
    if gap < 0.5:
        bad.append(f'the jaw comes within {gap:.1f} mm of the pulley at the end of the travel')
    if not c['screw']:
        bad.append('no place for the set screw beside the screws of the bracket')
    F = 300.0  # N, set screw M4 at 0.3 Nm
    bend = F * (5 + WALL / 2 + 0.2) / ((hi[c['k']] - lo[c['k']]) * WALL**2 / 6)
    if bend > 250 / 1.4:
        bad.append(f'the closed side bends with {bend:.0f} N/mm2')
    return bad


def build(j, SC):
    import FreeCAD, Part

    V = FreeCAD.Vector
    e = lambda i, s=1: V(*[s if a == i else 0 for a in range(3)])
    cyl = lambda p, i, a, b, dia: Part.makeCylinder(
        dia / 2, abs(b - a), V(*[min(a, b) if c == i else p[c] for c in range(3)]), e(i)
    )
    role = j['role']
    note = ''
    if role == 'output hub':
        m = re.search(r'the (\d+) mm shaft', j['detail'])
        d = float(m[1]) if m else 0
        if not d:
            b = Part.makeCylinder(25, 10).cut(Part.makeCylinder(10, 10))
            [
                b := b.cut(
                    Part.makeCylinder(1.75, 10, V(17 * math.cos(a * math.pi / 3), 17 * math.sin(a * math.pi / 3), 0))
                )
                for a in range(6)
            ]
            return (
                b,
                'flange 50 x 10 mm, 6 x 3.4 mm on a 34 mm circle for the gear, pattern of the gear to be confirmed',
                [],
            )
        D, L = 32 if d == 10 else 38, 26
        b = Part.makeCylinder(D / 2, L).cut(Part.makeCylinder(d / 2, L))
        b = b.cut(Part.makeBox(D, 1.5, L - 8, V(0, -0.75, 8)))
        r_ = d / 2 + (D - d) / 4
        b = b.cut(Part.makeCylinder(2.1, D, V(r_, -D / 2, L - 8), e(1)))
        b = b.cut(Part.makeCylinder(4, D, V(r_, 6, L - 8), e(1)))
        for a in range(4):
            b = b.cut(
                Part.makeCylinder(
                    1.65,
                    8,
                    V(
                        (D / 2 - 4) * math.cos(math.pi / 4 + a * math.pi / 2),
                        (D / 2 - 4) * math.sin(math.pi / 4 + a * math.pi / 2),
                        0,
                    ),
                )
            )
        return (
            b,
            f'steel, bore {d:g} H7, clamped with one M4 x 16, four M4 threads in the face on a {D - 8:g} mm circle',
            [],
        )
    if role == 'reducing bush':
        a, z = [float(v) for v in re.findall(r'[\d.]+', j['detail'])[:2]]
        b = Part.makeCylinder(z / 2, 12).cut(Part.makeCylinder(a / 2, 12)).cut(Part.makeBox(z, 0.5, 12, V(0, -0.25, 0)))
        return b, f'steel, {a:g} to {z:g} mm, 12 long, slit 0.5 mm', []
    if role == 'gearhead ring':
        b = Part.makeBox(60, 60, 20, V(-30, -30, 0)).cut(Part.makeCylinder(21.1, 20))
        return b.cut(Part.makeBox(2, 40, 20, V(-1, 0, 0))), 'aluminium 6082, bore 42.2 mm, slit 2 mm', []
    if role in ('cross shaft', 'line shaft'):
        d = float(re.search(r'(\d+) mm', j['detail'])[1])
        L = 300 if role == 'cross shaft' else 190
        b = Part.makeCylinder(d / 2, L)
        b = b.cut(Part.makeBox(d, d, 20, V(d / 2 - 0.5, -d / 2, 0)))
        return b, f'ground steel C45, {d:g} h6, flat for the set screw, length cut at the machine (drawn {L} mm)', []
    lo, hi, k = j['lo'][:], j['hi'][:], j['k']
    mid = [(a + b) / 2 for a, b in zip(lo, hi)]
    keep = []  # keep: bores and holes as (point, axis, from, to, diameter)

    def box_(a, b):
        return Part.makeBox(*[y - x for x, y in zip(a, b)], V(*a))

    if role == 'rail':
        h, sd = j['faces'][0]
        w = next(i for i in range(3) if i not in (h, k))
        wd = hi[w] - lo[w]
        rail = re.match(r'(MGN\d+)', j['rail'])[1]
        a, b_, Hr = motorend.base_plate(j, k)
        t = hi[h] - lo[h] - Hr
        b = box_(a, b_)
        L = hi[k] - lo[k]
        p, M, e0 = RAIL[rail]
        n = int((L - 2 * e0) // p) + 1
        free = L - (n - 1) * p
        mine = []  # shaft and head of every mounting screw, as they are cut below
        for s in SC:
            if s['on']:
                i, d = s['k'], s['d'] if s['thread'] else -s['d']
                q, z = s['p'][i], s['depth'] if s['thread'] else s['depth'] + 0.5
                mine.append(
                    (s['p'][k], cyl(s['p'], i, q - d * 0.3, q + d * z, (0.84 if s['thread'] else 1.1) * s['M']))
                )
                if s.get('sunk', 0) > 0.5:
                    top = cyl(s['p'], i, q + d * (s['depth'] - s['sunk']), q + d * z, motorend.HEAD.get(s['M'], 11.0))
                    mine.append((s['p'][k], top))

        def thread(z):
            P = mid[:]
            P[k] = z
            f = b_[h] if sd < 0 else a[h]
            return cyl(P, h, f, f + (-1 if sd < 0 else 1) * min(t - 1, 2.2 * M), 0.84 * M)

        best = None
        for q in [e0 + (free - 2 * e0) * i / 8 for i in range(9)]:
            pts = [lo[k] + q + p * i for i in range(n)]
            bad = [z for z in pts if any(abs(at - z) < 12 and c.distToShape(thread(z))[0] < 0.8 for at, c in mine)]
            if best is None or len(bad) < best[0]:
                best = len(bad), q, pts, bad
        for z in best[2]:
            if z in best[3]:
                continue
            b = b.cut(thread(z))
        note = (
            f"{'drawn steel' if L > 300 else 'aluminium 6082'}, {n - len(best[3])} threads M{M} every {p} mm for the rail, first at {best[1]:.1f} mm"
            + (f', {len(best[3])} left out beside a mounting screw' if best[3] else '')
        )
        if len(best[3]) > n // 3:
            keep.append('too many rail screws lost')
    elif role == 'fixed block':
        end = ENDS[j['axis'], j['item']]
        o = [i for i in range(3) if i != k]
        b, note, bad, seats = motorend.block(end, [s for s in SC if s['on']], hi[o[0]] - lo[o[0]])
        keep += [(None, None, None, None, d, probe) for _, _, _, d, probe in seats]
        if bad:
            keep.append(f'{bad} cap screws meet a mounting screw')
    elif role in ('free block', 'nut'):
        D, jr, bn, nut, M = LINE[j['line']]
        o = [i for i in range(3) if i != k]
        sq = hi[o[0]] - lo[o[0]]
        T = hi[k] - lo[k]
        b = box_(lo, hi)
        if role == 'nut':
            bore = nut + 0.2
            b = b.cut(cyl(mid, k, lo[k], hi[k], bore))
            r_ = min(sq / 2 - M / 2 - 1.8, (nut + (sq - nut) * 0.5) / 2 + 1.0)
            note = f'aluminium 7075, bore {bore:g} mm for the nut, thread pattern of the flange to be taken from the first nut'
        else:
            deep = min(T - 2.5, 7.0)  # open to the outside, so that the bearing and its ring go on last
            s_ = -ENDS[j['axis'], j['item']]['s']
            z0 = hi[k] if s_ > 0 else lo[k]
            b = b.cut(cyl(mid, k, z0, z0 - s_ * deep, D))
            b = b.cut(cyl(mid, k, lo[k], hi[k], D - 5))
            bore = D
            r_ = None
            note = f"aluminium 6082, bore {D} H6 x {deep:g} mm on the outside for one {'606' if jr == 6 else '708'} bearing"
        rc = r_ if role == 'nut' else (D + M) / 2 + 1.2
        dc = 2.0 * M
        best = None  # screws of the bearing cap or of the nut flange, on a circle that is turned until it misses the mounting screws

        def meets(P):
            for s in SC:
                if not s['on']:
                    continue
                kk, dd, ln, rr = (
                    s['k'],
                    s['d'] if s['thread'] else -s['d'],
                    (s['depth'] if s['thread'] else 60.0) + 1.0,
                    (s['M'] + M) / 2 + 0.6,
                )
                q0 = sorted((s['p'][kk] - dd * 0.3, s['p'][kk] + dd * ln))
                if kk == k:
                    if math.dist([s['p'][x] for x in o], [P[x] for x in o]) < rr and q0[0] < lo[k] + dc:
                        return True
                else:
                    r3 = next(x for x in o if x != kk)
                    if (
                        lo[k] - 0.5 < s['p'][k] < lo[k] + dc + s['M'] / 2 + 0.6
                        and abs(s['p'][r3] - P[r3]) < rr
                        and q0[0] < P[kk] + M / 2
                        and q0[1] > P[kk] - M / 2
                    ):
                        return True
            return False

        for n_ in (4, 3, 2) if role == 'nut' else ():
            for a_ in range(0, 360 // n_, 5):
                pts = []
                for u in range(n_):
                    P = mid[:]
                    w_ = math.radians(45 + a_ + u * 360 / n_)
                    P[o[0]] += rc * math.cos(w_)
                    P[o[1]] += rc * math.sin(w_)
                    pts.append(P)
                bad_ = sum(meets(P) for P in pts)
                if best is None or bad_ < best[0]:
                    best = bad_, n_, a_, pts
            if best[0] == 0:
                break
        for P in best[3] if best else []:
            b = b.cut(cyl(P, k, lo[k], lo[k] + dc, 0.84 * M))
            keep.append((P, k, lo[k], lo[k] + dc, 0.84 * M))
        note += (
            f'. {best[1]} threads M{M} x {dc:g} on a {2 * rc:.1f} mm circle, turned {best[2]} degrees from the corners'
            if best
            else '. The bearing is held on the shaft by a circlip and slides in the bore'
        )
        keep += (
            [(mid, k, lo[k], hi[k], bore)]
            if role == 'nut'
            else [(mid, k, *sorted((z0, z0 - s_ * deep)), D), (mid, k, lo[k], hi[k], D - 5)]
        )
    elif role == 'rack':
        b = box_(lo, hi)
        note = 'module 1 rack, cut to length, mounting holes drilled'
    elif role == 'belt clamp':
        b, note = clamp(j, SC)
    elif role in MADE_ENDS:
        end = ENDS[j['axis'], j['item']]
        b, note = {
            'motor plate': lambda: motorend.plate(end, j['seat']),
            'coupling housing': lambda: motorend.housing(end, j['seat']),
            'belt cover': lambda: motorend.cover(end),
            'centring ring': lambda: motorend.ring(end),
            'bearing sleeve': lambda: motorend.sleeve(end),
            'pulley shaft': lambda: motorend.stub(end),
        }[role]()
    holes = 0
    hit = []
    cross = False
    for s in SC:
        if not s['on'] or role in MADE_ENDS:
            continue
        kk, d = s['k'], s['d'] if s['thread'] else -s['d']
        p0 = s['p'][kk]
        L = s['depth'] if s['thread'] else s['depth'] + 0.5
        dia = (0.84 if s['thread'] else 1.1) * s['M']
        b2 = b.cut(cyl(s['p'], kk, p0 - d * 0.3, p0 + d * L, dia))
        me = cyl(s['p'], kk, p0, p0 + d * L, dia)
        for g in keep:  # real distance between the two holes
            if isinstance(g, str):
                continue
            P, i, a, c, D2 = g[:5]
            if (
                len(g) > 5 and D2 == 3.5 and s.get('sunk', 0) > 0.5
            ):  # may cross the hole for a key, but not under its head
                seat = p0 + d * (L - s['sunk'])
                if cyl(s['p'], kk, seat - d * 4.0, seat, 5.6).distToShape(g[5])[0] > 0:
                    cross = True
                    continue
            gap = me.distToShape(g[5] if len(g) > 5 else cyl(P, i, a, c, D2))[0]
            if gap < 0.4:
                hit.append(f"M{s['M']} is {gap:.1f} mm from the {'bore' if D2 > 10 else 'cap screw'}")
        if s.get('sunk', 0) > 0.5:
            b2 = b2.cut(
                cyl(
                    s['p'],
                    kk,
                    p0 + d * (L - s['sunk']),
                    p0 + d * (L + 0.5),
                    motorend.HEAD.get(s['M'], 11.0),
                )
            )  # the head goes in here
        b = b2
        holes += 1
    if cross:
        note += '. A mounting screw crosses a hole for the key: put the motor on before this block is screwed down'
    return b, note, sorted(set(hit)) + [g for g in keep if isinstance(g, str)]


def screws_of():
    """{(machine, drive, role): screws} of Stages/fixings.csv."""
    fx = C.defaultdict(list)
    for r in rd(S / 'fixings.csv'):
        for side in ('clear_part', 'thread_part'):
            if r[side].endswith(' of ' + r['item']) or ' of ' in r[side]:
                ro, it = r[side].split(' of ', 1)
                fx[r['machine'], it.split(' with ')[0], ro].append(
                    dict(
                        k='xyz'.index(r['along']),
                        d=int(r['into']),
                        p=[float(r[c]) for c in 'xyz'],
                        M=int(r['M']),
                        thread=side == 'thread_part',
                        depth=(
                            float(r['thread_mm'])
                            if side == 'thread_part'
                            else float(r['clear_mm']) + float(r['sunk_mm'])
                        ),
                        sunk=float(r['sunk_mm']) if side == 'clear_part' else 0.0,
                    )
                )
    return fx


def on(j, sc):
    for s in sc:
        s['on'] = 'lo' in j and all(j['lo'][a] - 0.8 <= s['p'][a] <= j['hi'][a] + 0.8 for a in range(3))
    return sc


def clamps(test=False):
    """The belt clamps of the second stages against their belts. test: planted faults, each must be seen."""
    fx, J = screws_of(), [j for j in jobs() if j['role'] == 'belt clamp']
    sc = lambda j: on(j, copy.deepcopy(fx.get((j['axis'].split('/')[0], j['item'], j['role']), [])))
    bad = [(j['name'], t) for j in J for t in clamp_faults(j, sc(j))]
    if not test:
        [print(*b, sep=': ') for b in bad]
        print(f'{len(J)} belt clamps of the second stages, {len(bad)} faults')
        return bool(bad) or not J
    seen = 0
    plant = []
    for j in J:
        for what in ('beside', 'off', 'short', 'narrow', 'screw'):
            q, z = copy.deepcopy(j), sc(j)
            k, (t, out), u = q['k'], q['faces'][0], q['faces'][1][0]
            if what == 'beside':  # the clamp stands 2 mm too far from the belt
                q['lo'][t] += 2 * out
                q['hi'][t] += 2 * out
            if what == 'off':  # the belt runs 1.5 mm beside the slot
                q['loop'][0][u] += 1.5
                q['loop'][1][u] += 1.5
            if what == 'short':  # the pulley stands 2 mm nearer
                q['loop'][0][k] += 2
                q['loop'][1][k] -= 2
            if what == 'narrow':  # a block of 12 mm has no wall left
                q['lo'][u] += 1
                q['hi'][u] -= 1
            if what == 'screw':  # screws of the bracket everywhere
                z = [dict(on=True, k=t, d=-out, thread=True, M=5, depth=6, p=[q['lo'][0] + (a if 0 == k else b if 0 == u else 0), q['lo'][1] + (a if 1 == k else b if 1 == u else 0), q['lo'][2] + (a if 2 == k else b if 2 == u else 0)]) for a in (5, 10, 15) for b in (4, 10)]  # fmt: skip
            plant.append((j['name'], what, clamp_faults(q, z)))
    miss = [p[:2] for p in plant if not p[2]]
    [print('not seen:', *m) for m in miss]
    print(f'{len(plant)} planted faults, {len(miss)} missed')
    return bool(miss) or bool(bad)


def work(i, n):
    import FreeCAD, Part

    J, fx, out = jobs()[i::n], screws_of(), []
    for j in J:
        sc = fx.get((j['axis'].split('/')[0], j['item'], j['role']), [])
        e = ENDS.get((j['axis'], j['item']))
        if (
            e and e['own'] and j['role'] in MADE_ENDS
        ):  # the plate takes its holes from the block, so it needs the screws of the block
            a, c = e['block']
            j['seat'] = [
                s
                for s in fx.get((j['axis'].split('/')[0], j['item'], 'fixed block'), [])
                if all(a[i] - 0.8 <= s['p'][i] <= c[i] + 0.8 for i in range(3))
            ]
        else:
            j['seat'] = []
        on(j, sc)
        try:
            b, note, bad = build(j, sc)
        except Exception as ex:
            out.append(
                dict(
                    name=j['name'],
                    axis=j['axis'],
                    item=j['item'],
                    role=j['role'],
                    size='',
                    kg='',
                    screws='',
                    note='',
                    fault=f'{type(ex).__name__}: {ex}',
                    at='',
                )
            )
            continue
        so = sorted(b.Solids, key=lambda q: -q.Volume)
        bad = (
            bad
            + ([] if so and b.isValid() else ['not a valid solid'])
            + ([f'{len(so)} pieces'] if len(so) > 1 and sum(q.Volume for q in so[1:]) > 0.02 * so[0].Volume else [])
        )
        if so:
            bb = so[0].BoundBox
            m = so[0].copy()
            m.translate(FreeCAD.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
            m.exportStep(str(F / (j['name'] + '.step')))
            metal = re.search(
                'steel|PETG|aluminium', note
            )  # the first word counts: a clamp of aluminium may hold a strip of steel
            rho = {'steel': 7.85e-6, 'PETG': 1.27e-6}.get(
                'steel' if j['role'] == 'rack' else metal and metal[0], 2.7e-6
            )
            out.append(
                dict(
                    name=j['name'],
                    axis=j['axis'],
                    item=j['item'],
                    role=j['role'],
                    size='x'.join(f'{v:.0f}' for v in (bb.XLength, bb.YLength, bb.ZLength)),
                    kg=round(so[0].Volume * rho, 3),
                    screws=sum(s['on'] for s in sc),
                    note=note,
                    fault='; '.join(bad),
                    at=f'{bb.XMin:.3f} {bb.YMin:.3f} {bb.ZMin:.3f}',
                )
            )
    (F / f'part_{i}.json').write_text(json.dumps(out))


if __name__ == '__main__':
    if sys.argv[1:] in (['--clamps'], ['--clamps-test']):
        sys.exit(clamps(sys.argv[1] == '--clamps-test'))
    if len(sys.argv) > 2:
        work(int(sys.argv[1]), int(sys.argv[2]))
        sys.exit()
    F.mkdir(exist_ok=True)
    [p.unlink() for p in F.glob('*.step')]
    fc = __import__('os').environ.get('FREECAD_PYTHON', 'C:/Program Files/FreeCAD 26.3/bin/python.exe')
    P = [
        subprocess.Popen([fc, '-B', str(H / 'src/stageparts.py'), str(i), '8'], stderr=subprocess.PIPE, text=True)
        for i in range(8)
    ]
    err = [p.communicate()[1] for p in P]
    R = []
    for i in range(8):
        f = F / f'part_{i}.json'
        if f.exists():
            R += json.loads(f.read_text())
            f.unlink()
        else:
            print('part', i, 'failed', err[i][-600:])
    R.sort(key=lambda r: r['name'])
    w = csv.DictWriter(open(S / 'stageparts.csv', 'w', newline='', encoding='utf-8'), list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    bad = [r for r in R if r['fault']]
    print(
        len(R),
        'made stage parts of',
        len(jobs()),
        dict(C.Counter(r['role'] for r in R)),
        '| kg',
        round(sum(r['kg'] or 0 for r in R), 1),
        '| faults',
        len(bad),
    )
    print(C.Counter((r['role'], r['fault']) for r in bad).most_common(15))
    sys.exit(1 if bad or len(R) != len(jobs()) else 0)
