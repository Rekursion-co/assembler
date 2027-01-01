"""Plays the build of one machine with its bodies: does every key get to its screw, and does every part get to its place? first_assembly.py builds the order of a machine with it.

The order of the screws stands in Machines/<machine>/brackets.csv and is not changed here. What this finds: at which screw two groups become one, whether the smaller one can be moved
to its place in a straight line or in two (sequence.csv promises that for the drawn units), and when a part without a screw of its own goes on: as early as it stands in no key's way.
"""

import collections as C
import functools
import json
import sys

sys.dont_write_bytecode = True
import numpy as np

import undo

FIRST = (4.0, 10.0, 25.0, 60.0)  # mm that a part may be moved to the side before it goes out along another axis
WAYS = {(0, 1): 'the left', (0, -1): 'the right', (1, 1): 'the front', (1, -1): 'the back', (2, 1): 'below', (2, -1): 'above'}  # fmt: skip
TOGETHER = ({'rail', 'carriage'}, {'unit', 'carriage'}, {'screw line', 'nut', 'fixed block', 'free block'}, {'motor', 'pinion'}, {'belt loop', 'belt clamp', 'pulley block'})  # fmt: skip


WHOLE = (
    'rail',
    'unit',
    'rack',
    'band',
    'fixed block',
    'free block',
    'pulley block',
    'motor',
    'cover',
    'carriage',
    'nut',
    'belt clamp',
    'pinion',
    'screw line',
    'belt loop',
)  # the parts of a drive, the one that carries the others first


@functools.lru_cache(maxsize=None)
def unit_names(m):
    return {
        e['name']
        for f in ('units', 'feeds')
        for e in json.loads((undo.H / f'Units/{f}.json').read_text())
        if e['machine'] == m
    }


class Shape:
    """apart: the drives that brackets.csv puts together in the machine. whole: every other drive goes in complete (the new form of brackets.csv says so)."""

    def __init__(s, m, X=None, apart=(), whole=False, solid=True):
        s.m, s.X = m, X or undo.model(m)
        B, s.f = s.X.B, s.X.f
        s.up = {}
        s.units = sorted(unit_names(m), key=len, reverse=True)
        of = C.defaultdict(dict)
        role = {}
        for (_, i), p in s.X.new.items():
            if p['role'] not in ('piece', 'unit piece'):
                n = f"{p['role']} of {p['of'][1]}"
                of[p['of']][p['role']] = n
                role[n] = p['role']
        s.halves, s.bench = {}, {}  # bench: which two bodies come together on the bench, by the names of their groups
        for (_, item), v in of.items():
            if item in apart:
                s.halves[item] = [
                    v[r] for r in WHOLE if r in v
                ]  # none of them holds another before that row: undo.py takes all of them apart in one step
                continue
            for w in [set(v)] if whole else TOGETHER:
                q = [v[r] for r in sorted(w) if r in v]
                for n in q[1:]:
                    s.join(q[0], n)
        one = {}
        for b in (
            B if solid else ()
        ):  # the pieces of a unit of Units/ are put together on the bench. Those that move against each other stay apart
            if s.unit(b[0]):
                s.join(one.setdefault((s.unit(b[0]), b[1]), b[0]), b[0])
        lo, hi = np.array([b[2] for b in B]), np.array([b[3] for b in B])
        half = {s.f(n): i for i, v in s.halves.items() for r, n in of[next(k for k in of if k[1] == i)].items()}
        s.X.free = {(a, b) for a, b in s.X.free if not (s.f(a) in half and half.get(s.f(a)) == half.get(s.f(b)))}
        for i, b in enumerate(B):  # the body of a screw is as wide as its nut. The screw itself is 10 mm thick at most
            if role.get(b[0]) == 'screw line':
                k = int(np.argmax(hi[i] - lo[i]))
                for a in range(3):
                    if a != k:
                        c = (lo[i][a] + hi[i][a]) / 2
                        lo[i][a], hi[i][a] = c - 5, c + 5
        s.lo, s.hi = lo, hi
        s.fine = [s.f(b[0]) for b in B]  # as undo.py names them
        s.node = np.array([s.g(b[0]) for b in B], dtype=object)
        s.group = np.array([b[1] for b in B])
        s.boxes = C.defaultdict(list)
        [s.boxes[n].append(i) for i, n in enumerate(s.node)]
        s.boxes = {k: np.array(v) for k, v in s.boxes.items()}
        ug = sorted(set(s.group))
        P = [{}] + [{g: np.array(v[:3], float) for g, v in p.items()} for p in s.X.q['poses']]
        key = {}
        for p in P:
            key.setdefault(tuple(tuple(np.round(p.get(g, np.zeros(3)), 1)) for g in ug), p)
        s.move = [np.array([p.get(g, np.zeros(3)) for g in s.group]) for p in key.values()]
        s.far = float((hi.max(0) - lo.min(0)).max()) * 1.5 + 100
        s.kg = {}

    def unit(s, n):
        """The unit of Units/ that a body belongs to."""
        return next((u for u in s.units if n.startswith(u + ' ')), '')

    def g(s, x):
        """The name of the group of bodies that is never taken apart in the machine."""
        x = s.f(x)
        s.up.setdefault(x, x)
        while s.up[x] != x:
            x = s.up[x]
        return x

    def join(s, a, b):
        a, b = s.g(a), s.g(b)
        s.up[a] = b

    def in_the_way(s, screw, there):
        """Nodes of there that stand in the way of the key, in the best place that the machine can move to."""
        p, k, d, R, L, own, *_ = screw
        a, b = p - R, p + R
        a[k], b[k] = sorted((p[k], p[k] - d * L))
        own_g = next(b_[1] for b_ in s.X.B if b_[0] == own[0])
        gi = int(np.flatnonzero(s.group == own_g)[0])
        mine = {s.f(x) for x in own}
        best = None
        for M in s.move:
            w = M - M[gi]
            hit = np.flatnonzero(np.all((s.lo + w < b - 0.05) & (s.hi + w > a + 0.05), 1))
            q = {s.node[i] for i in hit if s.fine[i] not in mine and s.node[i] in there}
            if best is None or len(q) < len(best):
                best = q
            if not best:
                break
        return best

    def way(s, S, R, bare=(), at=None):
        """(nodes of R that S cannot pass, the way it comes from). S and R are sets of nodes. Bodies that stand in each other are a shaft in its bore: they do not count.
        bare: two bodies that come together on the bench before their drives are put together. Of their drives only these two are there.
        at: the two bodies that the joint holds. What slides in S and what slides in R is not tied together before that joint is closed, so each side may stand in a place of its own.
        """
        S, R = ([n for n in sorted(Q) if not n.startswith('band of ')] for Q in (S, R))
        if not S or not R:
            return set(), 'around it'  # a strap goes round
        i, j = (np.concatenate([s.boxes[n] for n in Q]) for Q in (S, R))
        if bare:
            whole = {s.g(n) for n in bare}
            i, j = (np.array([v for v in Q if s.node[v] not in whole or s.fine[v] in bare], int) for Q in (i, j))
        rest = np.all((s.lo[i][:, None] < s.hi[j][None] - 0.05) & (s.hi[i][:, None] > s.lo[j][None] + 0.05), 2)
        mate = {(s.node[i[a]], s.node[j[b]]) for a, b in zip(*np.nonzero(rest))}
        ok = np.array([[(s.node[a], s.node[b]) not in mate for b in j] for a in i])
        best = None

        def sweep(M, steps, own=None):
            nonlocal best
            U = M if own is None else own
            a, b = s.lo[i] + U[i], s.hi[i] + U[i]
            c, d = s.lo[j] + M[j], s.hi[j] + M[j]
            bad = np.zeros(len(j), bool)
            for k, sg, w in steps:
                u, v = a.copy(), b.copy()
                (v if sg > 0 else u)[:, k] += sg * w
                bad |= (np.all((u[:, None] < d[None] - 0.05) & (v[:, None] > c[None] + 0.05), 2) & ok).any(0)
                a[:, k] += sg * w
                b[:, k] += sg * w
            q = {s.node[x] for x in j[bad]}
            if best is None or len(q) < len(best[0]):
                k, sg = steps[-1][0], steps[-1][1]
                side = f', the last {steps[0][2]:g} mm from {WAYS[steps[0][0], -steps[0][1]]}' if len(steps) > 1 else ''
                best = q, WAYS[k, -sg] + side
            return not q

        D = [(2, 1), (1, -1), (0, -1), (0, 1), (1, 1), (2, -1)]
        for M in s.move:
            if any(sweep(M, [(k, g, s.far)]) for k, g in D):
                return best
        for M in s.move[:6]:
            for k1, g1 in D:
                for w in FIRST:
                    if any(sweep(M, [(k1, g1, w), (k, g, s.far)]) for k, g in D if k != k1):
                        return best
        if at:
            a, b = (next(v for v, n in enumerate(s.fine) if n == x) for x in at)
            if b in i:
                a, b = b, a
            seen = {}
            for M in s.move:
                for own in s.move:
                    own = own - own[a] + M[a if s.group[a] == s.group[b] else b]
                    seen.setdefault((own[i].round(1).tobytes(), M[j].round(1).tobytes()), (M, own))
            for M, own in list(seen.values())[:400]:
                if any(sweep(M, [(k, g, s.far)], own) for k, g in D):
                    return best
        return best


def comp(n, E):
    """What hangs together with n. E: node -> Counter of its neighbours."""
    seen, st = {n}, [n]
    while st:
        for v in E[st.pop()]:
            if v not in seen:
                seen.add(v)
                st.append(v)
    return seen


def play(s, events, glue=()):
    """events: [(name, [(a, b, screws)])] in the order of brackets.csv. glue: [(a, b, how)] pairs without a screw. Returns (steps, faults).
    steps, from the first to the last: ('screw', name, [(parts that move, onto, from where, joint)]) closes an event, ('put', how, parts that move, onto, from where, the part) puts a part without
    a screw to its place."""
    E = C.defaultdict(C.Counter)  # all ties that are closed
    F = C.defaultdict(C.Counter)  # those of them without a screw
    how = {}

    def tie(a, b, D, n=1):
        D[a][b] += n
        D[b][a] += n
        if D[a][b] <= 0:
            del D[a][b], D[b][a]

    for a, b, h in glue:
        a, b = s.g(a), s.g(b)
        if a != b and a in s.boxes and b in s.boxes:
            tie(a, b, E)
            tie(a, b, F)
            how.setdefault(frozenset((a, b)), h)
    for _, L in events:
        for a, b, _ in L:
            if s.g(a) != s.g(b):
                tie(s.g(a), s.g(b), E)
    out, bad = [], []

    def free(y, base):
        """Takes y, and what hangs on it alone, off the side of base. False if a screw still holds it."""
        core = {y}
        st = [y]
        while st:
            v = st.pop()
            for w in E[v]:
                if w not in core and E[v][w] > F[v][w]:
                    core.add(w)
                    st.append(w)
        if base in core:
            return False
        cut = [(v, w) for v in sorted(core) for w in sorted(F[v]) if w not in core]
        away = []
        for v, w in cut:
            n = F[v][w]
            tie(v, w, F, -n)
            tie(v, w, E, -n)
            if base in comp(w, E):
                away.append((v, w, n))
            else:
                tie(v, w, F, n)
                tie(v, w, E, n)
        S = comp(y, E)
        if not away or base in S:
            return False
        off(S, away[0][1], how.get(frozenset(away[0][:2]), ''), away[0][0])
        return True

    def off(S, anchor, h, inner):
        R = comp(anchor, E)
        hit, frm = s.way(S, R)
        while hit:
            y = next((y for y in sorted(hit) if y in comp(anchor, E) and free(y, anchor)), None)
            if y is None:
                bad.append(('way', inner, anchor, sorted(hit)))
                break
            hit, frm = s.way(S, comp(anchor, E))
        out.append(('put', h, S, anchor, frm, inner))

    for name, L in reversed(events):
        moved = []
        for a_, b_, screws in reversed(L):
            a, b = s.g(a_), s.g(b_)
            for _ in range(40):
                K = comp(a, E)
                hit = set()
                for q in screws:
                    hit |= s.in_the_way(q, K)
                hit -= {a, b} & {s.g(q[5][0]) for q in screws}
                if not hit or not any(free(y, a) for y in sorted(hit)):
                    break
            if hit:
                bad.append(('key', name, a_, sorted(hit)))
            if a != b:
                tie(a, b, E, -1)
                A = comp(a, E)
                if b not in A:
                    B = comp(b, E)
                    size = lambda S: sum(s.kg.get(n, 0) for n in S)
                    S, R, x, y = (A, B, a, b) if size(A) < size(B) else (B, A, b, a)
                    for _ in range(40):
                        w = s.way(S, R, at=(s.f(a_), s.f(b_)))
                        if not w[0] or not any(free(v, y if v in R else x) for v in sorted(w[0])):
                            break
                        S, R = comp(x, E), comp(y, E)
                    if w[0]:
                        bad.append(('way', name, x, sorted(w[0])))
                    moved.append((S, y, w[1], (a_, b_) if x == a else (b_, a_)))
        out.append(('screw', name, moved[::-1]))
    # what still hangs together does so without a screw: put together on the bench
    left = {n for n in s.boxes if E[n]}
    while left:
        K = comp(min(left), E)
        if len(K) > 1:
            base = max(K, key=lambda n: (s.kg.get(n, 0), n))
            done = False
            for y in sorted(K - {base}, key=lambda n: (len(E[n]), n)):
                S = {y}
                if len(comp(base, {v: {w for w in E[v] if w != y} for v in E if v != y} | {y: {}})) < len(K) - 1:
                    continue
                a = min(E[y], key=lambda n: (-s.kg.get(n, 0), n))
                hit, frm = s.way(S, K - S, s.bench.get(frozenset((y, a)), ()))
                if not hit:
                    out.append(('put', how.get(frozenset((y, a)), ''), S, a, frm, y))
                    for w in list(E[y]):
                        for D in (F, E):
                            if D[y][w]:
                                tie(y, w, D, -D[y][w])
                    done = True
                    break
            if not done:
                y = next(
                    y
                    for y in sorted(K - {base}, key=lambda n: (len(E[n]), n))
                    if len(comp(base, {v: {w for w in E[v] if w != y} for v in E if v != y} | {y: {}})) >= len(K) - 1
                )
                a = min(E[y], key=lambda n: (-s.kg.get(n, 0), n))
                hit, frm = s.way({y}, K - {y}, s.bench.get(frozenset((y, a)), ()))
                bad.append(('way', y, a, sorted(hit)))
                out.append(('put', how.get(frozenset((y, a)), ''), {y}, a, frm, y))
                for w in list(E[y]):
                    for D in (F, E):
                        if D[y][w]:
                            tie(y, w, D, -D[y][w])
        else:
            left -= K
        left = {n for n in left if E[n]}
    return out[::-1], bad


def settle(s, events, glue=()):
    """The order of brackets.csv, and where a body stands in the way of a key or of a part, the smallest change that cures it: the screw goes in before that body, or that body comes later.
    Returns (events, steps, faults that stay, [(event, 'before' or 'after', the other event)])."""
    events, moved = list(events), []
    steps, bad = play(s, events, glue)
    tried = set()
    while bad:
        cure = None
        for kind, name, x, hit in bad:
            at = next((i for i, e in enumerate(events) if e[0] == name), None)
            if at is None or (name, tuple(hit)) in tried:
                continue
            tried.add((name, tuple(hit)))
            touch = [i for i, e in enumerate(events[:at]) if any({s.g(a), s.g(b)} & set(hit) for a, b, _ in e[1])]
            for i in touch[:1]:
                early = events[:i] + [events[at]] + events[i:at] + events[at + 1 :]
                late = [e for j, e in enumerate(events) if j not in touch]
                k = late.index(events[at]) + 1
                late[k:k] = [events[j] for j in touch]
                for new, how in ((early, 'before'), (late, 'after')):
                    a, b = play(s, new, glue)
                    if len(b) < len(bad):
                        cure = new, a, b, (name, how, events[i][0])
                        break
                if cure:
                    break
            if cure:
                break
        if not cure:  # the nearest other place in the order at which it goes
            at = next((i for i, e in enumerate(events) if e[0] == bad[0][1]), None)
            for i in (
                sorted((i for i in range(len(events)) if i != at), key=lambda i: abs(i - at)) if at is not None else ()
            ):
                new = events[:at] + events[at + 1 :]
                new.insert(i, events[at])
                a, b = play(s, new, glue)
                if len(b) < len(bad):
                    cure = new, a, b, (events[at][0], 'before' if i < at else 'after', events[i][0])
                    break
        if not cure:
            break
        events, steps, bad = cure[:3]
        moved.append(cure[3])
    return events, steps, bad, moved
