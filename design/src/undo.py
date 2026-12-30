"""Can it be put together? Takes every machine apart on paper, screw by screw. A joint can be undone when the key and the screw get out in a straight line past everything that is still
attached (moving groups may be pushed to any recorded place). What comes loose is taken away, and so on. If joints are left that nothing can undo, they could not be tightened either.
Knows the screws of the brackets (Stages/fixings.csv) and of the machine parts (Machines/*/holes.csv). Links inside a bought stage and inside a unit of Units/ count as free to open.
python undo.py [-v] [machine ...]   exit code 1 if anything stays shut."""

import csv, functools, json, pathlib, re, sys, types, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
import stagecheck

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8'))) if (H / p).exists() else []
HEAD = {2.0: 3.8, 2.5: 4.5, 3.0: 5.5, 4.0: 7.0, 5.0: 8.5, 6.0: 10.0, 8.0: 13.0}
KEY = 45.0


def model(m):
    """Everything about one machine that decides what can be reached: its bodies, its screws, its links and the places it moves to. first_assembly.py builds the order of the first line with it."""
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
        if p.get('payload') or p['material'] == 'rubber' and re.search('hose|cable|tail', p['name']):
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
    [one(a, b) for a, b in json.loads((H / 'Stages/one_piece.json').read_text())]
    known = {b[0] for b in B}
    grp = {b[0]: b[1] for b in B}

    def nodes(t):
        w = re.search(r' with (J\d+)$', t)
        t = t[: w.start()] if w else t
        out = [w[1]] if w else []
        for x in ([t] if t in known or t in name else t.split('+')):
            out += name.get(x) or ([x] if x in known else [])
        return out

    J = C.defaultdict(list)
    free = set()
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
        p[k] -= d * float(r['clear_mm'])
        J[a[0], b[0], r['clear_part'], r['thread_part']].append(
            (p, k, d, HEAD[float(r['M'])] / 2 + 0.3, float(r['sunk_mm']) + float(r['M']) + KEY, tuple(a))
        )
    hl = C.defaultdict(list)
    [
        hl[h['joint']].append(h)
        for h in rd(f'Machines/{m}/holes.csv')
        if h['kind'] == 'clearance' and '-BR' not in h['joint'] and '-OH' not in h['joint']
    ]
    for j in rd(f'Machines/{m}/joints.csv'):
        a, b = 'p' + j['part_a'], 'p' + j['part_b']
        if (
            a not in known
            or b not in known
            or j['type']
            in ('contact land', 'plain slide', 'work rests here', 'probe seat', 'moving contact', 'rests', 'workpiece')
        ):
            continue
        if j['type'] == 'one piece':
            one(a, b)
            continue
        if j['type'] != 'screw':
            free.add((a, b))
            continue
        for h in hl[j['key']]:
            p = np.array([float(h[c]) for c in 'xyz'])
            k, d = 'xyz'.index(h['axis']), int(h['into'])
            s = float(h['cbore_depth'] or 0) if h['style'].startswith('counterb') else 0.0
            p[k] += d * s
            M = float(h['M'] or 4)
            J[a, b, j['name_a'], j['name_b']].append(
                (p, k, d, max(HEAD.get(M, 2 * M), 0) / 2 + 0.2, s + M + KEY, ('p' + h['part'],))
            )
        if not hl[j['key']]:
            free.add((a, b))
    by = C.defaultdict(set)
    for p in new.values():
        if p['role'] == 'piece':
            continue
        by[p['of']].add(p['name'] if p['role'] == 'unit piece' else f"{p['role']} of {p['of'][1]}")
    for v in by.values():
        v = sorted(v)
        free |= {(v[0], x) for x in v[1:]}
    return types.SimpleNamespace(q=q, new=new, B=B, f=f, one=one, nodes=nodes, J=J, free=free, lost=lost, grp=grp)


def machine(m):
    X = model(m)
    q, B, f, nodes, J, free, lost, grp = X.q, X.B, X.f, X.nodes, X.J, X.free, X.lost, X.grp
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

    def blockers(s, own, alive):
        """Names in the way of one screw, in the best pose."""
        p, k, d, R, L, _ = s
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
    links = [(f(a), f(b)) for a, b in free]

    def comps():
        nb = C.defaultdict(set)
        for e in [(f(a), f(b)) for a, b, *_ in open_] + [l[:2] for l in links_]:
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
            for v in seen:
                out[v] = seen
        return out

    links_ = []
    why = (
        {}
    )  # links that open freely never hold anything back, so they can be left out from the start: the bodies of a stage are then blockers only while one of their own screws is still in
    links_ = [
        (f(a[0]), f(b[0]), n)
        for a, b, n in (
            (nodes(r['part_a']), nodes(r['part_b']), (r['part_a'], r['part_b']))
            for r in rd('Stages/glued.csv')
            if r['machine'] == m
        )
        if a and b
    ]
    rounds = []  # glued or clamped on the bench, stays together

    def pass_():
        K = comps()
        done = []
        for j, S in open_.items():
            alive = K[f(j[0])]
            hit = set()
            for s in S:
                hit |= blockers(s, grp[s[5][0]] if s[5][0] in grp else grp.get(j[0], 'fixed'), alive)
            if hit:
                why[j] = hit
            else:
                done.append(j)
        return done

    while open_:
        done = pass_()
        if not done and links_:  # some are glued or clamped only when the screws behind them are in. As few as possible
            all_ = links_
            for i in range(len(all_)):
                links_ = all_[:i] + all_[i + 1 :]
                done = pass_()
                if done:
                    rounds.append([('later', *all_[i][2])])
                    break
            else:
                links_ = []
                done = pass_()
                rounds.append([('later', *l[2]) for l in all_])
        if not done:
            break
        rounds.append([(j[2], j[3]) for j in done])
        for j in done:
            del open_[j]
    nm = {'p' + p['id']: p['name'] for p in q['parts']}
    label = lambda n: {nm.get(x, x) for x in {b[0] for b in B} if f(x) == n} or {n}
    return (
        m,
        len(J),
        sum(map(len, J.values())),
        [(j[2], j[3], sorted({y for x in why[j] if x not in (f(j[0]), f(j[1])) for y in label(x)})) for j in open_],
        dict(lost),
        rounds,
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
    for m, _, _, L, lost, _ in R:
        for a, b, w in L:
            print('  ', m, '|', a, '->', b, '| behind', ', '.join(w)[:160])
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


if __name__ == '__main__':
    sys.exit(1 if main([a for a in sys.argv[1:] if a[0] != '-']) else 0)
