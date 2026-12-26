"""Corrects moves by what a camera measured. The board, panel or tool never lies exactly where the drawing says, no camera looks exactly where the drawing says, and no tool stands exactly where the drawing says.
Three things are kept in Control/learned and used here:
aims.json, for each camera: which way round it is mounted (J: the machine moves each axis a little at the first use and looks again) and its offset (zero: what the camera shows when the work lies exactly right for the tool).
The offset is taught with a test piece: the tool puts the piece down or touches it, then the camera looks at it from its own place. Three such runs must agree. A camera that was not taught stops the machine.
places.json, for each step: how far the tool stands from the place in the drawing when it is right. A person brings it there in hand mode and says so.
A measured shift counts only for the steps for which it was measured. A gripper that went to where the panel really lies holds the panel in its middle, so it puts it down without any shift.
how: 'fit' takes all marks of a board together (shift and turn, what is left over must be small), 'last' uses the newest mark, 'part' measures middle and turn of a part on the nozzle,
'both' has mark and window in one picture, so it needs no offset: it turns and shifts until both marks stand in the middle of the window.
python aims.py writes the table into plant.json (build_plant.py calls it). python aims.py --test tries it with displaced boards, unknown camera directions, tilted cameras and small pictures.
"""

import json, math, pathlib, re, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
FILE = H / 'learned/aims.json'
PLACES = H / 'learned/places.json'
# machine | check: axes that go to the mark, axis that turns and its sense (degrees of the axis for one degree of the board, against the clock seen from above), way of use, steps for which the shift counts,
# step at which the tool acts, farthest correction in mm and degrees, largest rest in mm, step for learning
AIM = {
    'N08|board mark': dict(axes=['N08/X1', 'N08/Y3'], turn='N08/R5', sense=1, how='fit', use='Align R1|Journal release|Retract|Inspect R1', tool='Journal release', reach=1.0, rest=0.06, jog=0.9),
    'N08|part turn': dict(axes=['N08/X1', 'N08/Y3'], turn='N08/R5', sense=1, how='part', use='Align R1|Journal release|Retract', reach=0.5, most=8.0, rest=0.06, jog=0.5, long=0.0),
    'N11|thread hole': dict(axes=['N11/X1', 'N11/Y2'], how='last', use='Transfer|Touch thread|Find start|Drive|Vent and withdraw', reach=1.0, rest=0.08, jog=0.5),
    'N14|panel corner': dict(axes=['N14/X1', 'N14/Y2'], how='last', use='seal|prove|retain|^lift', reach=1.5, rest=0.1, jog=0.5,
                             say='Push the test panel against the stops of its seat'),
    'N16|board mark': dict(axes=['N16/X1', 'N16/Y3'], turn='N16/R7', sense=-1, how='both', use='Back PCB|Foil contact|Print|Seal head|Separate|Retract pins', reach=1.0, rest=0.03, jog=0.5),
}  # fmt: skip
FAR = 2.0  # mm or degrees: a tool farther from its drawn place is set straight, not taught


def known(p=FILE):
    return json.loads(p.read_text()) if p.exists() else {}


def store(k, L, p=FILE):
    D = known(p)
    D[k] = L
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(D, indent=1))


def shown(J, m):
    """What the picture shows when the axes move by m. J[i]: change of the picture when axis i moves by one."""
    return [sum(w[c] * x for w, x in zip(J, m)) for c in (0, 1)]


def solve(J, v):
    """Move of the axes that brings the value v to zero."""
    (a, c), (b, d) = J
    D = a * d - b * c
    return [-(d * v[0] - b * v[1]) / D, -(-c * v[0] + a * v[1]) / D]


def sound(J):
    """A camera shows a move of 1 mm as 1 mm, and two axes at a right angle."""
    L = [math.hypot(*w) for w in J]
    return all(0.9 < l < 1.1 for l in L) and abs(sum(x * y for x, y in zip(*J)) / L[0] / L[1]) < 0.1


def rigid(P, D):
    """Shift and turn that fit the displacements D of the marks at P best. Gives (function of a place, turn in degrees, largest rest)."""
    n = len(P)
    cx, cy = sum(p[0] for p in P) / n, sum(p[1] for p in P) / n
    tx, ty = sum(d[0] for d in D) / n, sum(d[1] for d in D) / n
    S = sum((x - cx) ** 2 + (y - cy) ** 2 for x, y in P)
    w = sum((x - cx) * d[1] - (y - cy) * d[0] for (x, y), d in zip(P, D)) / S if S > 400 else 0.0
    f = lambda x, y: (tx - w * (y - cy), ty + w * (x - cx))
    return f, math.degrees(w), max(math.dist(f(*p), d) for p, d in zip(P, D))


half = lambda a: (a + 90.0) % 180.0 - 90.0  # a side of a part has no arrow: angles of -90 to 90 degrees
spin = lambda v, a: [v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)]


class Aim:
    """One machine: what was measured in this job, what was taught, and what both mean for the targets."""

    def __init__(s, cfg, learned=None, keep=store, places=None, name=''):
        s.cfg, s.keep = cfg, keep
        s.J = known() if learned is None else learned
        s.name = name or next(iter(cfg['axes']), '/').split('/')[0]
        s.P = known(PLACES).get(s.name, []) if places is None else places
        s.clear()

    def clear(s):
        s.C = {}  # check -> (steps for which it counts, function of the planned places: axis -> shift)
        s.marks = []
        s.sum = {}  # 'both': what was corrected so far
        s.jog = None
        s.tries = 0

    # --- where an axis really goes ---
    def taught(s, n, plan):
        """How far this axis stands from the drawing at this place. A place is known by all axes that move sideways or turn, and for a height also by the height."""
        for p in s.P:
            if n in p['by'] and all(
                abs(plan[q] - z) < 1e-6 for q, z in p['plan'].items() if q == n or q.split('/')[1][0] != 'Z'
            ):
                return p['by'][n]
        return 0.0

    def axes(s):
        return list(dict.fromkeys([n for p in s.P for n in p['by']] + [n for q in s.C.values() for n in q['axes']]))

    def target(s, n, plan, k):
        """Target of axis n for move k. plan: the drawn places of all axes at the end of this move."""
        return plan[n] + s.taught(n, plan) + sum(q['f'](plan).get(n, 0.0) for q in s.C.values() if k in q['use'])

    def place(s, plan, now, step=''):
        """Keeps where the axes stand now as the right place for this step."""
        free = {n for n, a in s.cfg['axes'].items() if not a.get('feed') and not a.get('turns') and a['kind'] != 'hand'}
        by = {n: round(now[n] - plan[n], 4) for n in free if abs(now[n] - plan[n]) > 0.004}
        if any(abs(v) > FAR for v in by.values()):
            return f'more than {FAR:g} away from the drawing: set the part straight, do not teach it'
        plan = {n: plan[n] for n in free}
        s.P[:] = [p for p in s.P if p['plan'] != plan] + ([dict(step=step, plan=plan, by=by)] if by else [])
        s.keep(s.name, s.P, PLACES)
        for k in s.J:  # the offset of a camera belongs to the place of the tool
            if k.startswith(s.name + '|') and AIM[k]['how'] in ('fit', 'last'):
                s.J[k].update(zero=None, seen=[])
                s.keep(k, s.J[k])
        return ''

    # --- what a camera says ---
    def take(s, key, o, v, plan, now, k, teaching=False):
        """A verdict has come. plan: where the drawing has the axes at this look, now: where they stand. Gives ('ok' | 'move' | 'again' | 'bad', targets, why)."""
        q = o['aim']
        A = q['axes']
        L = s.J.setdefault(key, {})
        if v['value'] is None:
            return 'bad', {}, v['why'] or 'mark not found'
        if 'J' not in L:
            return s._learn(key, q, L, v['value'], now)
        x = v['value']
        if o.get('teach'):
            return s._offset(key, q, L, x)
        if q['how'] == 'part':
            return s._part(q, o, L, x, plan, now)
        if teaching and q['how'] in ('fit', 'last'):
            return 'ok', {}, ''  # its offset is not known yet: no shift in this run
        if q['how'] != 'both' and not L.get('zero'):
            return (
                'bad',
                {},
                'the offset of this camera is not taught yet: give the teaching list with the test piece first',
            )
        z = (0.0, 0.0) if q['how'] == 'both' else L['zero']
        go = solve(L['J'], [a - b for a, b in zip(x, z)])
        base = [plan[n] + s.taught(n, plan) for n in A]
        d = [now[n] + g - b for n, g, b in zip(A, go, base)]
        if max(map(abs, d)) > q['reach']:
            return (
                'bad',
                {},
                'lies ' + ' and '.join(f'{x:.2f}' for x in d) + ' mm away from its place, more than can be corrected',
            )
        if q['how'] == 'last':
            s.C[key] = dict(axes=A, use=set(o['use']), f=lambda p, d=dict(zip(A, d)): d)
            return 'ok', {}, ''
        if o['nr'] == o['first']:
            s.marks = []
        s.marks.append((base, d, go))
        if o['nr'] != o['last']:
            return 'ok', {}, ''
        if q['how'] == 'both':
            return s._both(key, q, o)
        f, w, rest = rigid([m[0] for m in s.marks], [m[1] for m in s.marks])
        if rest > q['rest']:
            return 'bad', {}, f'marks do not fit together by {rest:.3f} mm: wrong or bent board'
        arm = q['arm']  # the camera looks beside the tool: the same point of the board has other places for the two
        s.C[key] = dict(
            axes=[*A, q['turn']],
            use=set(o['use']),
            f=lambda p: {**dict(zip(A, f(*(p[n] + a for n, a in zip(A, arm))))), q['turn']: q['sense'] * w},
        )
        return 'ok', {}, ''

    def _both(s, key, q, o):
        """Window and mark in one picture, two marks: turn and shift, look again, until both stand in the middle."""
        A = q['axes']
        rest = max(math.hypot(*m[2]) for m in s.marks)
        _, w, odd = rigid([m[0] for m in s.marks], [m[2] for m in s.marks])
        if odd > q['rest']:
            return 'bad', {}, f'the two marks are {odd:.3f} mm too far apart or too close: wrong board or wrong stencil'
        if rest <= q['rest']:
            return 'ok', {}, ''
        s.tries += 1
        if s.tries > 5:
            return 'bad', {}, 'does not come into place'
        t = [sum(m[2][i] for m in s.marks) / len(s.marks) for i in (0, 1)]
        D = s.sum = {n: s.sum.get(n, 0.0) + x for n, x in zip([*A, q['turn']], [*t, q['sense'] * w])}
        if abs(D[q['turn']]) > q['most']:
            return 'bad', {}, f'lies turned by {D[q["turn"]]:.2f} degrees, more than can be corrected'
        s.C[key] = dict(axes=list(D), use=set(o['use']), f=lambda p, D=dict(D): D)
        return 'again', {}, ''

    def _part(s, q, o, L, x, plan, now):
        """Middle and turn of the part on the nozzle, in the directions of the axes."""
        A, r, way, f0 = q['axes'], q['turn'], L['way'], now[q['turn']]
        if way != q['sense']:
            return 'bad', {}, f'{r} turns the wrong way: change the direction in its drive'
        been = shown(
            L['J'], [now[n] - z for n, z in zip(A, L['at'])]
        )  # the middle of the nozzle when it was learned was there
        e = [a - b - c for a, b, c in zip(x[:2], L['zero'], been)]
        m = [-v for v in solve(L['J'], [math.cos(math.radians(x[2])), math.sin(math.radians(x[2]))])]
        off = half(math.degrees(math.atan2(m[1], m[0])) - f0 * way - q['long'])
        if q.get('square'):  # both sides are equally long, the picture may take either
            off = (off + 45.0) % 90.0 - 45.0
        at = [-v for v in solve(L['J'], e)]  # the part stands so far beside the nozzle, at this turn of the nozzle
        if math.hypot(*at) > q['reach']:
            return 'bad', {}, f'the part hangs {math.hypot(*at):.2f} mm beside the nozzle'
        if abs(off) > q['most']:
            return 'bad', {}, f'the part is turned by {off:.1f} degrees'

        def f(p):
            b = spin(at, math.radians(way * (p[r] - way * off - f0)))
            return {A[0]: -b[0], A[1]: -b[1], r: -way * off}

        s.C['part'] = dict(axes=[*A, r], use=set(o['use']), f=f)
        return 'ok', {}, ''

    def _learn(s, key, q, L, x, now):
        """First use of a camera: look, move axis after axis, look again. For a part on a nozzle also a sixth of a turn, which shows the middle of the nozzle."""
        A = [*q['axes'], *([q['turn']] if q['how'] == 'part' else [])]
        T = s.jog = s.jog or dict(v=[], at=dict(now))
        T['v'].append(x)
        i = len(T['v']) - 1
        by = lambda j: 60.0 if A[j] == q.get('turn') else q['jog']
        if i < len(A):
            return 'move', {n: T['at'][n] + (by(j) if j == i else 0.0) for j, n in enumerate(A)}, ''
        s.jog = None
        v = T['v']
        J = [[(b - a) / q['jog'] for a, b in zip(v[0][:2], v[j + 1][:2])] for j in (0, 1)]
        if not sound(J):
            return 'bad', {}, 'the picture does not follow the axes: camera, scale or drive wrong'
        new = dict(J=J, zero=None, seen=[])
        if q['how'] == 'part':
            hand = 1 if J[0][0] * J[1][1] - J[0][1] * J[1][0] > 0 else -1  # is the picture seen from the other side?
            t = half(v[3][2] - v[0][2])
            if abs(abs(t) - 60) > 2:
                return 'bad', {}, 'the part does not turn with the nozzle'
            c, w = v[0][:2], math.radians(t)
            d = [b - a for a, b in zip(c, v[3][:2])]
            a_, b_ = math.cos(w) - 1, math.sin(w)  # (turn - 1) e = d
            e = [(a_ * d[0] + b_ * d[1]) / (a_**2 + b_**2), (a_ * d[1] - b_ * d[0]) / (a_**2 + b_**2)]
            new.update(
                zero=[a - b for a, b in zip(c, e)], way=hand * (1 if t > 0 else -1), at=[T['at'][n] for n in q['axes']]
            )
        L.update(new)
        s.keep(key, L)
        return 'move', {n: T['at'][n] for n in A}, ''

    def _offset(s, key, q, L, x):
        """Teaching: the tool has just put the test piece here. What the camera shows now is its offset. Three runs must agree."""
        L['seen'] = [*L.get('seen', []), list(x[:2])]
        L['zero'] = None
        if len(L['seen']) >= 3:
            m = [sum(v[i] for v in L['seen']) / len(L['seen']) for i in (0, 1)]
            far = max(math.dist(v, m) for v in L['seen'])
            L['seen'] = []
            if far > q['rest']:
                s.keep(key, L)
                return (
                    'bad',
                    {},
                    f'three runs with the test piece differ by {far:.3f} mm from their mean: something is loose',
                )
            L['zero'] = m
        s.keep(key, L)
        return 'ok', {}, ''


def untaught(cfg):
    """Cameras whose offset is not known, for the list of things to teach."""
    J = known()
    return [
        k.split('|')
        for k, q in AIM.items()
        if q['how'] in ('fit', 'last') and not J.get(k, {}).get('zero') and k.split('|')[0] in cfg['machines']
    ]


def main():
    P = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    n = 0
    for key, q in AIM.items():
        m, c = key.split('|')
        a = P['machines'][m]
        assert all(x in a['axes'] for x in [*q['axes'], *([q['turn']] if 'turn' in q else [])]), key
        q = {**dict(most=0.3), **q}
        ok = False
        for T, teach in ((a['looks'], False), (a.get('teach', {}), True)):
            for job, L in T.items():
                O = [(int(k), o) for k, v in sorted(L.items(), key=lambda t: int(t[0])) for o in v if o['check'] == c]
                name = a['names'][job]
                one = q['how'] in ('fit', 'both')  # its marks belong together
                for i, (k, o) in enumerate(O):
                    end = len(name) if one or i + 1 == len(O) else O[i + 1][0]
                    use = [j for j in range(O[-1][0] if one else k, end) if re.search(q['use'], name[j], re.I)]
                    d = {x: y for x, y in q.items() if x not in ('use', 'tool', 'say')}
                    if q['how'] == 'fit':
                        d['arm'] = arm(a, c, q)
                    o.update(aim=d, use=use, first=O[0][1]['nr'], last=O[-1][1]['nr'])
                    if teach:
                        o['teach'] = True
                        if 'say' in q:
                            o['say'] = q['say']
                    elif job == 'nominal':
                        assert use, f'{key}: the shift is used at no step'
                    ok = True
                    n += 1
        assert ok, key
    (H / 'plant.json').write_text(json.dumps(P, indent=0), encoding='utf-8')
    print(
        f'corrects its moves by camera: {len(AIM)} checks in {len({k.split("|")[0] for k in AIM})} machines, {n} orders'
    )
    return 0


def arm(a, check, q):
    """Place of the camera less place of the tool, both over the same point: from the teaching look."""
    k, o = next((int(k), o) for k, v in a['teach']['nominal'].items() for o in v if o['check'] == check)
    M, name = a['moves']['nominal'], a['names']['nominal']
    j = next(j for j, e in enumerate(name) if re.search(q['tool'], e, re.I))
    at = lambda n_: {n: z for m in M[:n_] for n, z in m['to'].items()}
    look, tool = {**at(k), **dict(o.get('at', ()))}, at(j + 1)
    return [round(look.get(n, 0.0) - tool.get(n, 0.0), 4) for n in q['axes']]


if __name__ == '__main__':
    if '--test' in sys.argv:
        import test_aims

        sys.exit(1 if test_aims.main() else 0)
    sys.exit(main())
