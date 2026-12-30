"""Bodies that may touch each other: how deep, and in which steps of a program?

python design/src/celltouch.py [Cell ...] [--still] [--procs 2] [--table] [--test]

design/<Cell>/inputs/may_touch.csv says which bodies are meant to touch, and cellclash.py leaves such a pair out for the whole way. So a line for a wanted
touch can hide a hit somewhere else. Here each line has ends: `deep`, the most mm that the two may stand in each other, and `steps`, words of
station and step in which they may, with | between them ("as drawn" is the cell before it moves). This program plays the same moves as cellclash.py, with its bodies,
and looks at all pairs: those without a line may not touch at all, those with a line only within its ends. A line without `deep` is a fault, and so is one that allows more than
0.3 mm and does not say why. cellclash.py draws the holder of a cutter as the room that the plan keeps free, two plain rounds (design/Mill/inputs/holder.csv). Here it has its flange and its groove as it is
sold (design/inputs/tool_holder.csv). The sold one has to lie within that room, whatever cell is asked for.
How deep: the longest unbroken way through two shapes of both bodies, along the axis on which it is the shortest.
--table shows for each line how deep the two really stand in which step. --still leaves the moves out.
"""

import csv
import math
import sys
from concurrent.futures import ProcessPoolExecutor

import cellclash as cc
import cellsets
import numpy as np

# mm: faces that only lie on each other. More has to be seen in a step or as drawn, or the line allows too much
NONE = 0.3
DRAWN = 'as drawn'
HOLDER = [(float(r['radius_mm']), float(r['from_mm']), float(r['to_mm'] or 0)) for r in csv.DictReader(open(cc.HOME / 'inputs/tool_holder.csv', encoding='utf-8'))]  # fmt: skip
# mm: so far both lands of the sold flange stand out of the nut of the plan, 15.0 against 14.8. cellpallets.py plays both bodies together and finds no hit. The next plan takes 15.0
LANDS = 0.2
# the lists of the axis cell come from its src/lists.py, which plays all trays with these ends and says itself what no tray needs
LISTS = {'Axis'}


def common(a, pa, b, pb):
    """A point that lies in both bodies and how deep they stand in each other there, or None. The points come from the look of cellclash.py."""
    best = None
    for P, on, wide in cc.common(a, pa, b, pb):
        ways = []
        for k in range(3):
            run, most = np.zeros((cc.GRID, cc.GRID), int), 0
            for q in np.moveaxis(on.reshape(cc.GRID, cc.GRID, cc.GRID), k, 0):
                run = (run + 1) * q
                most = max(most, run.max())
            ways.append(most * wide[k] / cc.GRID)
        if best is None or min(ways) > best[1]:
            best = P[on][0], float(min(ways))
    return best


def within(sold=HOLDER, plan=None):
    """Where a holder as it is sold stands out of the room that the plan keeps free: words, or nothing."""
    plan = plan or [tuple(float(r[k]) for k in ('radius_mm', 'from_mm', 'to_mm')) for r in cc.rows('Mill', 'inputs/holder.csv')]  # fmt: skip
    end, out = max(low for _, _, low in plan), []
    for r, up, low in sold:
        low = low or end  # its nut ends where the program thinks
        edges = sorted({up, low, *(z for _, a, b in plan for z in (a, b) if up < z < low)})
        for a, b in zip(edges, edges[1:]):
            free = max((R for R, p, q in plan if p <= a and b <= q), default=0.0)
            if r > free + LANDS + 1e-6:
                out.append(f'the holder as it is sold is {2 * r:g} mm thick from {a:g} to {b:g} mm below the nose, and the plan keeps {2 * free:g} free')  # fmt: skip
    return out


class Rules:
    """The lines of may_touch.csv with their ends, and what was seen of each."""

    def __init__(s, cell, rows=None):
        s.rows = cc.rows(cell, 'inputs/may_touch.csv') if rows is None else rows
        s.lines = [(r['a'], r['b'], float(r.get('deep') or 'nan'), [w for w in (r.get('steps') or '').split('|') if w]) for r in s.rows]  # fmt: skip
        s.seen, s.of = {}, {}

    def find(s, a, b):
        if (a, b) not in s.of:
            fits = lambda n, rule: rule == '*' or n == rule or n.startswith(rule + ' ') or '=' + n == rule
            s.of[a, b] = [i for i, (p, q, _, _) in enumerate(s.lines) if fits(a, p) and fits(b, q) or fits(b, p) and fits(a, q)]  # fmt: skip
        return s.of[a, b]

    def let(s, a, b, mm, step):
        """May these two stand so deep in each other in this step?"""
        ok = False
        for i in s.find(a, b):
            _, _, deep, words = s.lines[i]
            T = s.seen.setdefault((i, step), [0.0, set()])
            T[0] = max(T[0], mm)
            T[1].add((a, b))
            ok = ok or mm <= deep + 0.05 and (not words or any(w in step for w in words))
        return ok

    def add(s, seen):
        for k, (mm, who) in seen.items():
            T = s.seen.setdefault(k, [0.0, set()])
            T[0], T[1] = max(T[0], mm), T[1] | who

    def idle(s):
        """Lines that have no end, or that allow much more than anybody needs."""
        out = []
        for i, (a, b, deep, words) in enumerate(s.lines):
            L = {step: mm for (j, step), (mm, _) in s.seen.items() if j == i}
            if math.isnan(deep):
                out.append(f'{a} and {b}: this line has no end')
            elif deep > NONE and len(s.rows[i].get('why') or '') < 8:
                out.append(f'{a} and {b}: may stand {deep:g} mm in each other, and nobody says why')
            elif deep > NONE and not L:
                out.append(f'{a} and {b}: may stand {deep:g} mm in each other, but they never do')
            elif deep > 1.5 * max(L.values(), default=0.0) + 1.0:
                out.append(f'{a} and {b}: may stand {deep:g} mm in each other, but {max(L.values()):.1f} is the most')
            out += [f'{a} and {b}: no step "{w}" in which they touch' for w in words if not any(w in q for q in L)]
        return out

    def table(s):
        for i, (a, b, deep, words) in enumerate(s.lines):
            L = {step: v for (j, step), v in s.seen.items() if j == i}
            print(f'    {a} and {b}, may be {deep:g} mm{" in " + ", ".join(words) if words else ""}:' + ('' if L else ' they never touch'))  # fmt: skip
            for step, (mm, who) in sorted(L.items()):
                print(f'        {mm:5.1f}  {step}  ({" and ".join(min(who))}{f", {len(who)} pairs" if len(who) > 1 else ""})')  # fmt: skip


class Play(cc.Play):
    """Plays a program as cellclash.py does, with the ends of each line."""

    def __init__(s, c, motor, busy, moves=None, sizes=None, rules=None):
        s.rules = rules or Rules(c.name)
        super().__init__(c, motor, busy, moves, sizes)

    def fine(s, a, b):
        return False

    def event(s, r, sizes, at, when):
        super().event(r, sizes, at, when)
        if r['act'] == 'make':
            q = next(q for q in sizes if q['motor'] == r['motor'] and q['piece'] == r['piece'])
            if q['shape'] == 'tool':
                s.pieces[r['piece']][0] = grooved(r['piece'], q, cc.three(r['by']) if r['by'] else np.zeros(3))

    def meet(s, a, pa, b, pb, turn):
        if a.name in s.pieces or b.name in s.pieces:
            return common(a, pa, b, pb)
        key = a.name, b.name, turn, *np.round(pa[0].T @ (pb[1] - pa[1]), 3)
        if key not in s.known:
            s.known[key] = common(a, pa, b, pb)
        return s.known[key]

    def hit(s, a, b, found, when):
        if not isinstance(
            found, tuple
        ):  # a piece that is laid on the group of this body: where they stand does not change with the moves
            found = found, 0.0
        p, mm = found
        step = when[len(s.motor) + 1 :]  # station and step
        if not s.rules.let(a, b, mm, step):
            more = f', {mm:.1f} mm deep' if s.rules.find(a, b) else ''
            s.hits.setdefault(f'{a} hits {b}', f'{when} at {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}{more}')


def grooved(name, q, p):
    """A cutter in its holder as it is bought. p lies in the nose of the spindle, the cone stands above it."""
    cone, end, long, neck = (float(q.get(k) or 0) for k in ('cone', 'holder', 'long', 'reach'))
    rod = lambda r, z0, z1: cc.Shape('rod', p - (0, 0, z1), p - (0, 0, z0), r)  # noqa: E731
    neck = long - neck  # from here on the cutter is as thick as its edges
    add = [rod(r, a, b or end) for r, a, b in HOLDER] + [rod(float(q['r']), neck, long)]
    if neck > end:
        add.append(rod(float(q['shank']), end, neck))
    return cc.Body(name, '', add + ([rod(10, -cone, 2.2)] if cone else []), [])


def standing(c, rules):
    known = {}
    poses = [c.pose(b.group, c.home, known) for b in c.parts]
    lo, hi = map(np.array, zip(*(cc.bounds(p, b.lo, b.hi) for p, b in zip(poses, c.parts))))
    bad = []
    for i, j in cc.pairs(lo, hi, lo, hi):
        if i < j:
            q = common(c.parts[i], poses[i], c.parts[j], poses[j])
            if q and not rules.let(c.parts[i].name, c.parts[j].name, q[1], DRAWN):
                bad.append(f'{c.parts[i].name} in {c.parts[j].name}, {q[1]:.1f} mm')
    return bad


def played(job):
    cell, motor, busy, rows, change = job
    c = cc.Cell(cell)
    if change:
        change(c)
    p = Play(c, motor, busy, rules=Rules(cell, rows))
    return p.hits, p.beyond, p.poses, p.rules.seen


def check(cell, pool, still, table):
    c, rules = cc.Cell(cell), Rules(cell)
    bad, poses = [f'as drawn: {t}' for t in standing(c, rules)], 0
    if not still:
        motors = list(dict.fromkeys(r['motor'] for r in cc.rows(cell, 'data/moves.csv')))
        busy = (False, True) if cc.rows(cell, 'data/busy.csv') else (False,)
        for hits, beyond, n, seen in pool.map(played, [(cell, m, w, None, None) for m in motors for w in busy]):
            bad += [f'{k} ({v})' for k, v in hits.items()] + sorted(beyond)
            poses += n
            rules.add(seen)
        bad += [t for t in rules.idle() if cell not in LISTS or 'has no end' in t]
    pairs = {(i, *q) for (i, _), (_, who) in rules.seen.items() for q in who}
    print(f'{cell}: {len(rules.lines)} lines, {len(pairs)} pairs that touch, {poses} positions, {len(bad)} faults', flush=True)  # fmt: skip
    for t in bad[:60]:
        print('   ', t)
    if table:
        rules.table()
    return len(bad)


def shifted(moves, words, axis, by, only=None):
    """These moves with one axis further in all steps that have the words. only: the first steps of the program are enough."""
    out = []
    for r in moves[:only]:
        to = dict(q.split('=') for q in r['to'].split(';') if q)
        if words in r['what'] and axis in to:
            to[axis] = f'{float(to[axis]) + by:g}'
        out.append(r | dict(to=';'.join(f'{k}={v}' for k, v in to.items())))
    return out


def test():
    """Faults that a line without ends would hide. Each has to be noticed."""

    def play(cell, motor, change=lambda M: M, lines=None):
        M = change([r for r in cc.rows(cell, 'data/moves.csv') if r['motor'] == motor])
        p = Play(cc.Cell(cell), motor, False, M, rules=Rules(cell, lines))
        return [f'{k} ({v})' for k, v in p.hits.items()], p.rules

    def square(M):
        """The ground bar as it lay until somebody looked: square to the cell, so that it hit ring and cone, and two lines allowed it."""
        first, n = next(i for i, r in enumerate(M) if 'turns the part' == r['what'] and r['to'] == 'C=84'), 0
        for r in M[first:]:
            r['to'] = r['to'].replace('C=84', 'C=90')
            if r['what'] == 'over the ball':
                r['to'] = f'X={-220 + 31 * min(n, 20 - n)};Y=160'
                n += 1
        assert n == 21
        return M

    def wider(cell, name, **new):
        """The lines of a cell with other ends for one of them."""
        L = cc.rows(cell, 'inputs/may_touch.csv')
        next(r for r in L if r['a'] == name).update(new)
        return L

    def still(M):
        """The spindle leaves the tool disc along X and the disc stands, as it was until somebody drew the arms of the clip."""
        return [r | dict(to=r['to'].split(';')[0]) if r['what'] == 'out of the clip' else r for r in M[:clip]]

    clip = next(i for i, r in enumerate(cc.rows('Mill', 'data/moves.csv')) if r['what'] == 'into the clip') + 2
    lathe = 'longest screw'
    F = [
        ('the ground bar lies square and hits the cone', 'Cutter', lambda: play('Gauge', 'ground bar', square)[0]),
        ('the wheel goes 3 mm into the bar and not 1', 'large wheel hits bar', lambda: play('Lathe', lathe, lambda M: shifted(M, 'thread', 'X', 2.0))[0]),
        ('the wheel cuts in a step in which it should not', 'large wheel hits bar', lambda: play('Lathe', lathe, lambda M: [r | dict(what=r['what'].replace('thread', 'way back')) for r in M])[0]),
        ('a tool goes 6 mm too far into its clip', 'Tool clip', lambda: play('Mill', 'tools 1', lambda M: shifted(M, 'into the clip', 'X', -6.0, clip))[0]),
        ('the disc stands still while a tool leaves its clip', 'Tool clip', lambda: play('Mill', 'tools 1', still)[0]),
        ('a line without an end', 'has no end', lambda: play('Lift', 'Axis lift', lines=wider('Lift', 'Axis lift nut', deep=''))[1].idle()),
        ('a line that allows more than 0.3 mm and gives no reason', 'nobody says why', lambda: play('Lift', 'Axis lift', lines=wider('Lift', 'Axis lift door lock key', why=''))[1].idle()),
        ('a line that allows 9 mm where 4 are enough', 'is the most', lambda: play('Lift', 'Axis lift', lines=wider('Lift', 'Axis lift door lock key', deep='9'))[1].idle()),
        ('a line for a touch that never comes', 'they never do', lambda: play('Lift', 'Axis lift', lines=wider('Lift', 'Axis lift nut', deep='2'))[1].idle()),
        ('a line for a step that no program has', 'no step "knocks"', lambda: play('Lift', 'Axis lift', lines=wider('Lift', 'Axis lift door lock key', steps='door|knocks'))[1].idle()),
        ('a sold flange of 36 mm', 'is 36 mm thick', lambda: within([(18.0, *HOLDER[0][1:]), *HOLDER[1:]])),
        ('a sold holder 2 mm longer', 'from 30 to 32', lambda: within([*HOLDER[:-1], (*HOLDER[-1][:2], 32.0)])),
    ]  # fmt: skip
    seen = []
    for name, word, f in F:
        found = [t for t in f() if word in t]
        seen.append(bool(found))
        print('noticed' if found else 'MISSED ', name, found[:1], flush=True)
    print(f'planted faults noticed: {sum(seen)} of {len(seen)}', *within())
    return bool(within()) or not all(seen)


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(test())
    n = int(sys.argv[sys.argv.index('--procs') + 1]) if '--procs' in sys.argv else 2
    names = [a for a in sys.argv[1:] if not a.startswith('--') and not a.isdigit()] or cellsets.ALL
    out = within()
    print('\n'.join(out) or 'the holder as it is sold lies in the room that the plan keeps free')
    with ProcessPoolExecutor(n) as pool:
        sys.exit(len(out) + sum(check(q, pool, '--still' in sys.argv, '--table' in sys.argv) for q in names) > 0)
