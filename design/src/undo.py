"""Can it be put together? Takes every machine apart on paper, screw by screw. A joint can be undone when the key and the screw get out in a straight line past everything that is still
attached (moving groups may be pushed to any recorded place). What comes loose is taken away, and so on. If joints are left that nothing can undo, they could not be tightened either.
It first undoes what a power screwdriver gets to, and takes the short hand key only where nothing else opens. So the way back, the order of the build, needs the key as seldom as possible.
Knows every screw: those of the brackets (Stages/fixings.csv) and those between the parts (Machines/*/screws.csv), also through the flange of a bought part and in the carriers of the work.
What holds without a screw stays together as long as anything else opens: a guide, a plug, a bearing, the parts of a drive or of a unit of Units/, glue. Where nothing opens, as few of them as possible do,
and on the way back that is the step in which they go together. Guides and plugs open before anybody has to take the hand key, drives and glue only after that.
python undo.py [-v] [machine ...]   exit code 1 if anything stays shut."""

import csv, functools, json, pathlib, re, sys, types, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
import bodies, stagecheck

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8'))) if (H / p).exists() else []
HEAD = {2.0: 3.8, 2.5: 4.5, 3.0: 5.5, 4.0: 7.0, 5.0: 8.5, 6.0: 10.0, 8.0: 13.0}
KEY = 45.0
BIT, BODY = 4.5, (25.0, 180.0)  # screwdriver: a bit in a hole of 9 mm, then a body of 50 x 50 x 180 mm
HIGH = 2000.0  # work above this is done on the bench if the group can go up in one piece
GLUED = 'bond', 'soldered'
LOOSE = (
    'contact land',
    'plain slide',
    'work rests here',
    'probe seat',
    'moving contact',
    'rests',
    'workpiece',
)  # touches only
BITS = 50.0, 100.0, 200.0  # how far the bit stands out of the body


REP = bodies.replaced()
# This program looks at keys, not at the way of the parts. Where a key gets in and the part does not,
# these joints open only after that one.
# N10: with the nest lift under it the gantry gets in neither from above nor from the front,
# so all joints of the gantry are made first
GANTRY = ('unit of servo rail0', 'J372'), ('unit of servo rail0', 'J373'), ('J372', 'J369+J370'), ('J367', 'J373')
AFTER = {'N10': dict.fromkeys(GANTRY, ('J371', 'carriage of servo rail0'))}


def ends(m, j):
    """The two sides of a row of joints.csv: node, node, name, name. Where a bracket took the place of a drawn part, it is the bracket."""
    no = j['replaced']
    old = REP.get(m, ()) if no not in ('', 'yes') else ()
    side = [(no, no) if j['part_' + s] in old else ('p' + j['part_' + s], j['name_' + s]) for s in 'ab']
    return side[0][0], side[1][0], side[0][1], side[1][1]


def model(m, plant=None, work=True):
    """Everything about one machine that decides what can be reached: its bodies, its screws, its links and the places it moves to. first_assembly.py builds the order of the first line with it, without the work pieces.
    plant: (name of a joint's clamped part, of its other part, lo, hi) puts a block of metal there, in one piece with the other part. Only for the test.
    """
    G, new = stagecheck.build([m], units=True)
    q = G.get(m) or json.loads((H / 'data/source.json').read_text())[m]
    name = C.defaultdict(list)
    B = []
    up = {}

    def f(x):
        up.setdefault(x, x)
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x

    def one(a, b):
        up[f(a)] = f(b)

    have = {p['id'] for p in q['parts']}
    for p in q['parts']:
        if not work and p.get('payload') or p['material'] == 'rubber' and re.search('hose|cable|tail', p['name']):
            continue
        x = new.get((m, p['id']))
        if x:
            n = (
                re.match(r'J\d+', p['name'])[0]
                if x['role'] == 'piece' and re.match(r'J\d+', p['name'])
                else p['name'] if x['role'] == 'unit piece' else f"{x['role']} of {x['of'][1]}"
            )
        else:
            n = 'p' + p['id']
            name[p['name']].append(n)
        c, s = np.array(p['centre'], float), np.array(p['size'], float) / 2
        B.append((n, p['group'], c - s, c + s))
    for r in rd(f'Machines/{m}/parts.csv'):
        v = [i for i in r['ids'].split() if i in have]
        [one('p' + v[0], 'p' + i) for i in v[1:]]
    [one('p' + r['id_a'], 'p' + r['id_b']) for r in rd('data/welds.csv') if r['machine'] == m]
    if plant:
        host = next(b for b in B if b[0] in name[plant[1]])
        B.append(('planted', host[1], np.array(plant[2], float), np.array(plant[3], float)))
        one('planted', host[0])
    [one(a, b) for a, b, *_ in json.loads((H / 'Stages/one_piece.json').read_text())]
    known = {b[0] for b in B}
    grp = {b[0]: b[1] for b in B}

    def nodes(t):
        w = re.search(r' with (J\d+)$', t)
        t = t[: w.start()] if w else t
        out = [w[1]] if w else []
        for x in ([t] if t in known or t in name else t.split('+')):
            out += name.get(x) or ([x] if x in known else [])
        return out

    away = lambda b, p: round(float(np.linalg.norm(np.maximum(np.maximum(b[2] - p, p - b[3]), 0))), 2)

    def hit(v, p):
        """Of several brackets that hold one body, the one that this screw goes into."""
        return min(v, key=lambda n: (min(away(b, p) for b in B if b[0] == n), v.index(n)))

    def near(n, p):
        """The group with which the clamped part moves. A belt has two clamps with one name, one on each side."""
        return min((b for b in B if b[0] == n), key=lambda b: away(b, p))[1]

    J = C.defaultdict(list)
    held = C.defaultdict(
        dict
    )  # joint: every body that its screws hold together. A part and its spacer plate go together
    drive = []  # what holds without a screw: body, body, what it is
    lost = C.Counter()
    for r in rd('Stages/fixings.csv'):
        if r['machine'] != m:
            continue
        a, b = nodes(r['clear_part']), nodes(r['thread_part'])
        if not a or not b:
            lost[r['clear_part'], r['thread_part']] += 1
            continue
        p = np.array([float(r[c]) for c in 'xyz'])
        k, d = 'xyz'.index(r['along']), int(r['into'])
        side = lambda v, text, off: v if ' with ' in text else [hit(v, p + off * d * np.eye(3)[k])]
        two = [side(a, r['clear_part'], -1.0), side(b, r['thread_part'], 1.0)]
        p[k] -= d * float(r['clear_mm'])
        key_ = next(
            (j for j in J if j[2:] == (r['clear_part'], r['thread_part'])),
            (two[0][0], two[1][0], r['clear_part'], r['thread_part']),
        )
        held[key_].update(dict.fromkeys(two[0] + two[1]))
        J[key_].append(
            (p, k, d, HEAD[float(r['M'])] / 2 + 0.3, float(r['sunk_mm']) + float(r['M']) + KEY, tuple(a), float(r['M']))
        )
    hl = C.defaultdict(list)
    [hl[r['joint']].append(r) for r in rd(f'Machines/{m}/screws.csv') if r['replaced'] != 'yes']
    deep = {
        (h['joint'], h['part']): float(h['cbore_depth'] or 0)
        for h in rd(f'Machines/{m}/holes.csv')
        if h['kind'] == 'clearance' and h['style'].startswith('counterb')
    }
    for j in rd(f'Machines/{m}/joints.csv'):
        a, b, name_a, name_b = ends(m, j)
        if a not in known or b not in known or j['replaced'] == 'yes':
            continue
        if j['type'] == 'plain slide' and not j['fit'] and grp[a] != grp[b]:
            drive.append((a, b, ('slide', j['key'], '')))
        if j['type'] in LOOSE:
            continue
        if j['type'] == 'one piece':
            one(a, b)
            continue
        for r in hl[j['key']]:
            p = np.array([float(r[c]) for c in 'xyz'])
            k, d = 'xyz'.index(r['axis']), -int(r['driver_side'])
            s, M = deep.get((j['key'], r['head_part']), 0.0), float(r['M'])
            p[k] += d * s
            own = a if r['head_part'] == j['part_a'] else b
            held[a, b, name_a, name_b].update({a: None, b: None})
            J[a, b, name_a, name_b].append((p, k, d, max(HEAD.get(M, 2 * M), 0) / 2 + 0.2, s + M + KEY, (own,), M))
        if not hl[j['key']]:
            drive.append((a, b, ('glued' if j['type'] in GLUED else 'fit', j['key'], '')))
    by = C.defaultdict(set)
    for p in new.values():
        if p['role'] == 'piece':
            continue
        by[p['of']].add(p['name'] if p['role'] == 'unit piece' else f"{p['role']} of {p['of'][1]}")
    for of, v in by.items():
        v = sorted(v)
        drive += [(v[0], x, ('drive', of[1], '')) for x in v[1:]]
    free = {(a, b) for a, b, n in drive if n[0] != 'slide'}
    return types.SimpleNamespace(
        q=q,
        new=new,
        B=B,
        f=f,
        one=one,
        nodes=nodes,
        J=J,
        held=held,
        drive=drive,
        free=free,
        near=near,
        lost=lost,
        grp=grp,
    )


def machine(m, plant=None):
    X = model(m, plant)
    q, B, f, nodes, J, held, drive, near, lost = X.q, X.B, X.f, X.nodes, X.J, X.held, X.drive, X.near, X.lost
    N = [f(b[0]) for b in B]
    lo, hi = np.array([b[2] for b in B]), np.array([b[3] for b in B])
    gr = np.array([b[1] for b in B])
    poses = [{}] + [{g: np.array(v[:3], float) for g, v in p.items()} for p in q['poses']]
    ug = sorted(set(gr))
    key = {}
    for p in poses:
        key.setdefault(tuple(tuple(np.round(p.get(g, np.zeros(3)), 1)) for g in ug), p)
    poses = list(key.values())
    gi = {g: np.flatnonzero(gr == g) for g in ug}
    N = np.array(N, dtype=object)
    size = C.Counter()
    for n, a, b in zip(N, lo, hi):
        size[n] += float(np.prod(b - a))

    def driven(s, own, alive):
        """Is there a pose of the machine and a bit with which the screwdriver stands on this screw? Its body has to stay clear of the clamped part too."""
        p, k, d, _, _, mine, M = (
            s  # p: the seat of the head. The bit begins on the head, at the bottom of a counterbore
        )
        mine = {f(x) for x in mine}
        for n in BITS:
            ends = sorted((p[k], p[k] - d * (M + n))), sorted((p[k] - d * (M + n), p[k] - d * (M + n + BODY[1])))
            box = []
            for r, e in zip((BIT, BODY[0]), ends):
                a, b = p - r, p + r
                a[k], b[k] = e
                box.append((a, b))
            for q_ in poses:
                z = q_.get(own, np.zeros(3))
                if not any(
                    N[i] in alive and (part or N[i] not in mine)
                    for g, ix in gi.items()
                    for w in (q_.get(g, np.zeros(3)) - z,)
                    for part, (a, b) in enumerate(box)
                    for i in ix[np.all((lo[ix] + w < b - 0.05) & (hi[ix] + w > a + 0.05), 1)]
                ):
                    return True
        return False

    def blockers(s, own, alive):
        """Names in the way of one screw, in the best pose."""
        p, k, d, R, L, *_ = s
        a = p - R
        b = p + R
        a[k], b[k] = sorted((p[k], p[k] - d * L))
        best = None
        for q_ in poses:
            z = q_.get(own, np.zeros(3))
            hit = set()
            for g, ix in gi.items():
                w = q_.get(g, np.zeros(3)) - z
                h = ix[np.all((lo[ix] + w < b - 0.05) & (hi[ix] + w > a + 0.05), 1)]
                hit |= {N[i] for i in h if N[i] in alive}
            hit -= {f(x) for x in s[5]}
            if best is None or len(hit) < len(best):
                best = hit
            if not best:
                break
        return best

    open_ = dict(J)
    links = [(f(a), f(b)) for a, b, _ in drive]

    tie = {j: [f(x) for x in held[j]] for j in J}

    def edges():
        return [(tie[j][0], x) for j in open_ for x in tie[j][1:]] + [l[:2] for l in links_]

    def comps():
        nb = C.defaultdict(set)
        for e in edges():
            nb[e[0]].add(e[1])
            nb[e[1]].add(e[0])
        out = {}
        for n in nb:
            if n in out:
                continue
            st, seen = [n], {n}
            while st:
                for v in nb[st.pop()]:
                    if v not in seen:
                        seen.add(v)
                        st.append(v)
            seen = frozenset(seen)
            for v in seen:
                out[v] = seen
        return out

    why = {}
    # what holds without a screw: the parts of a drive, and what is glued or clamped on the bench
    links_ = [
        (f(a[0]), f(x), n)
        for a, b, n in (
            (nodes(r['part_a']), nodes(r['part_b']), (r['part_a'], r['part_b']))
            for r in rd('Stages/glued.csv')
            if r['machine'] == m
        )
        if a and b
        for x in dict.fromkeys(a[1:] + b)  # a part and its spacer plate go together
    ] + [(f(a), f(b), n) for a, b, n in drive]
    rounds = []

    tool = {}  # joint: for each of its screws, does the screwdriver get there?
    bench = {}  # joint inside a group that goes up in one piece: the body that carries the group

    def whole(hub, done, alive):
        """Can this body come off with everything that hangs on it alone? Then: the group, and the joints that hold it."""
        rest = [x for x in alive if x != hub]
        if not rest:
            return None
        base = max(
            (x for x in rest if any(gr[N == x] == 'fixed')),
            key=lambda x: size[x],
            default=max(rest, key=lambda x: size[x]),
        )
        stay, todo = {base}, [base]
        E = edges()
        while todo:
            x = todo.pop()
            for a, b in E:
                for p, q_ in ((a, b), (b, a)):
                    if p == x and q_ != hub and q_ not in stay:
                        stay.add(q_)
                        todo.append(q_)
        group = set(alive) - stay
        cut = [j for j in open_ if group & set(tie[j]) and stay & set(tie[j])]
        inside = [j for j in open_ if set(tie[j]) <= group]
        if (
            not inside
            or not cut
            or not set(cut) <= set(done)
            or any((a in group) != (b in group) for a, b, *_ in links_)
        ):
            return None
        # a straight way up past everything that stays
        g = np.isin(N.astype(str), sorted(group))
        r = np.isin(N.astype(str), sorted(stay))
        for l, h in zip(lo[g], hi[g]):
            near = np.all((lo[r][:, :2] < h[:2] - 0.05) & (hi[r][:, :2] > l[:2] + 0.05), 1)
            if np.any(near & (hi[r][:, 2] > h[2] + 0.05)):
                return None
        return group, set(cut)

    ways = {}  # what a joint finds in its way depends only on what hangs together with it

    def look(j, alive):
        if (j, alive) not in ways:
            of = lambda s: near(s[5][0], s[0])
            hit = set().union(*(blockers(s, of(s), alive) for s in J[j]))
            ways[j, alive] = hit, None if hit else [driven(s, of(s), alive) for s in J[j]]
        return ways[j, alive]

    def pass_():
        """The joints that open now: those that need no key, and of the others the one that needs it for the fewest screws."""
        K = comps()
        done = []
        keys = []
        shut = {j[2:] for j in open_}
        for j in open_:
            why[j], tool[j] = look(j, K[f(j[0])])
            if not why[j] and AFTER.get(m, {}).get(j[2:]) not in shut:
                (done if all(tool[j]) else keys).append(j)
        for hub in sorted({f(b) for j in done for b in j[:2] if any(s[0][2] > HIGH for s in J[j])}):
            hold = whole(hub, done, K[hub])
            if hold:  # it comes down in one piece, and what is inside waits for the bench
                bench.update({j: hub for j in open_ if hold[0] >= set(tie[j])})
                done = [j for j in done if j in hold[1] or j not in bench]
        return done, sorted(keys, key=lambda j: (len(tool[j]) - sum(tool[j]), j))[:1]

    EASY = 'slide', 'fit'
    kind = lambda n: n[0] if len(n) == 3 else 'glued'  # a pair of names is a row of Stages/glued.csv
    while open_:
        done, keys = pass_()
        off = []
        all_ = links_
        names = sorted(
            dict.fromkeys(l[2] for l in all_), key=lambda n: ('slide', 'fit', 'drive', 'glued').index(kind(n))
        )
        if not done:
            for n in [n for n in names if kind(n) in EASY]:
                links_ = [l for l in all_ if l[2] != n]
                done = pass_()[0]
                if done:
                    off = [n]
                    break
            else:
                links_ = all_
                done = keys
        if not done:
            for n in names:
                links_ = [l for l in all_ if l[2] != n]
                a, b = pass_()
                done = a or b
                if done:
                    off = [n]
                    break
            else:
                off = names
                for n in reversed(names):  # put back what does not have to go
                    links_ = [l for l in all_ if l[2] not in off or l[2] == n]
                    if any(pass_()):
                        off = [x for x in off if x != n]
                links_ = [l for l in all_ if l[2] not in off]
                a, b = pass_()
                done = a or b
        [tool.update({j: look(j, comps()[f(j[0])])[1]}) for j in done]
        if off:
            rounds.append([('later', *n) for n in off])
        if not done:
            break
        rounds.append([(j[2], j[3]) for j in done])
        for j in done:
            del open_[j]
    nm = {'p' + p['id']: p['name'] for p in q['parts']}
    name_of = lambda n: max((b for b in B if f(b[0]) == n), key=lambda b: float(np.prod(b[3] - b[2])))[0]
    name_of = lambda n, big=name_of: nm.get(big(n), big(n))
    label = lambda n: {nm.get(x, x) for x in {b[0] for b in B} if f(x) == n} or {n}
    return (
        m,
        len(J),
        sum(map(len, J.values())),
        [(j[2], j[3], sorted({y for x in why[j] if x not in (f(j[0]), f(j[1])) for y in label(x)})) for j in open_],
        dict(lost),
        rounds,
        {n: [t for j in J if j[2:] == n for t in tool.get(j) or []] for n in dict.fromkeys(j[2:] for j in J)},
        {j[2:]: name_of(h) for j, h in bench.items()},
    )


def main(only=()):
    ms = [m for m in json.loads((H / 'data/source.json').read_text()) if not only or m in only]
    ms.sort(key=lambda m: -(H / f'Machines/{m}/holes.csv').stat().st_size)
    with cf.ProcessPoolExecutor(12) as ex:
        R = list(ex.map(machine, ms))
    print(
        sum(r[1] for r in R),
        'screwed joints with',
        sum(r[2] for r in R),
        'screws taken apart | cannot be reached',
        sum(len(r[3]) for r in R),
        '| names not found',
        sum(len(r[4]) for r in R),
    )
    hand = {(m, *j): t for m, *_, T, _ in R for j, t in T.items() if not all(t)}
    print(
        sum(t.count(False) for t in hand.values()),
        'screws at',
        len(hand),
        'joints need the hand key, the screwdriver gets to all others',
    )
    for m, _, _, L, lost, *_ in R:
        for a, b, w in L:
            print('  ', m, '|', a, '->', b, '| behind', ', '.join(w)[:160])
        if '-v' in sys.argv:
            [print('   key', *j, t.count(False), 'of', len(t), sep=' | ') for j, t in hand.items() if j[0] == m]
        if '-v' in sys.argv:
            [print('      ?', m, k, v) for k, v in lost.items()]
    if '--learn' in sys.argv:  # tells fixings.py which bodies its screws have to keep clear of
        f_ = H / 'Stages/behind.json'
        D = json.loads(f_.read_text()) if f_.exists() else {}
        for m, _, _, L, *_ in R:
            for a, b, w in L:
                w = [x for x in w if x not in (a, b)]
                if w:
                    D[f'{m}|{a}|{b}'] = sorted({*D.get(f'{m}|{a}|{b}', []), *w})
        f_.write_text(json.dumps(D, indent=1))
    return sum(len(r[3]) for r in R)


def test():
    """Faults on purpose at one screw of the lot gate: its foot stands on the sole plate, the driver comes from above."""
    m, a, b = 'L-Lot-gate', 'Sole plate', 'Foot'
    r = next(r for r in rd(f'Machines/{m}/joints.csv') if {r['name_a'], r['name_b']} == {a, b} and r['type'] == 'screw')
    s = [s for s in rd(f'Machines/{m}/screws.csv') if s['joint'] == r['key'] and s['axis'] == 'z'][
        2
    ]  # the first ones stand beside a column
    x, y, z, d = float(s['x']), float(s['y']), float(s['z']), int(s['driver_side'])
    lid = lambda u, v, w: (
        r['name_a'],
        r['name_a'] if s['thread_part'] == r['part_a'] else r['name_b'],
        [x - w, y - w, min(z + d * u, z + d * v)],
        [x + w, y + w, max(z + d * u, z + d * v)],
    )
    n = lambda o: (len(o[3]), sum(t.count(False) for t in o[6].values()))
    sound = n(machine(m))
    cases = (
        ('a block 20 mm before the head: nothing gets there', lid(20, 30, 15), lambda o: o[0] > sound[0]),
        (
            'a block 80 mm before the head: only the hand key gets there',
            lid(80, 90, 15),
            lambda o: o[0] == sound[0] and o[1] > sound[1],
        ),
        ('a block 700 mm before the head: no difference', lid(700, 710, 15), lambda o: o == sound),
    )
    bad = 0
    for what, block, right in cases:
        o = n(machine(m, block))
        bad += not right(o)
        print('noticed' if right(o) else 'MISSED ', what, sound, '->', o)
    return bad


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(1 if test() else 0)
    sys.exit(1 if main([a for a in sys.argv[1:] if a[0] != '-']) else 0)
