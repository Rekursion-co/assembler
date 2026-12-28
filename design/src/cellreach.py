"""How deep a finger, a hand or an arm gets into a cell from outside, and whether it can touch what moves there.

python design/src/cellreach.py [cell ...] [--check] [--test]
Writes design/<cell>/data/reach.csv for each cell that has inputs/reach.csv. That table names the housing, what is open, and what
is dangerous: a part, a group on the whole way of its axis, or a box. inputs/openings.csv has the lengths of ISO 13857, table 4.
For each line of that table a cube as big as the smallest opening of the line looks for its way through all gaps between the parts of
data/parts.csv, the bodies of data/around.csv and the floor. It may go as deep as the standard says for the largest opening of
that line. This is on the safe side: an opening counts as a slot of any length, and each way is taken 13 % shorter than it is
found, because the way goes from cell to cell of a grid. Rods, screws and small bodies do not close a gap here.
--check says whether the saved files are old. --test opens gaps that a hand gets through, each has to be noticed.
"""

import csv
import fnmatch
import io
import itertools
import pathlib
import sys

import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[1]
STEP, BESIDE, DETOUR = (
    30.0,
    40.0,
    1.13,
)  # mm: largest cell of the grid, room around the housing. How much too long a way over 26 neighbours can be
FACE = 15000.0  # mm2: a body whose largest face is smaller is left out, as if a hand could go through it


def rows(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig', newline=''))) if p.exists() else []


OPENINGS = [{k: float(v) for k, v in r.items() if k.endswith('mm')} | dict(part=r['part']) for r in rows(HOME / 'inputs/openings.csv')]  # fmt: skip
six = lambda r: np.array([float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1')]).reshape(2, 3)


def solid(add, cut):
    """The boxes `add` without the boxes `cut`, as boxes that do not overlap."""
    if not cut:
        return add
    K = [np.unique([b[i, k] for b in add + cut for i in (0, 1)]) for k in range(3)]
    mid = [(k[1:] + k[:-1]) / 2 for k in K]
    inside = lambda b: np.ix_(*((m > b[0, k]) & (m < b[1, k]) for k, m in enumerate(mid)))
    full = np.zeros([len(m) for m in mid], bool)
    for b in add:
        full[inside(b)] = True
    for b in cut:
        full[inside(b)] = False
    out = []
    for i, j in np.argwhere(full.any(2)):  # cells over each other become one box
        run = np.flatnonzero(np.diff(np.concatenate([[0], full[i, j].astype(int), [0]])))
        out += [
            np.array([[K[0][i], K[1][j], K[2][a]], [K[0][i + 1], K[1][j + 1], K[2][b]]]) for a, b in run.reshape(-1, 2)
        ]
    return out


class Cell:
    def __init__(s, name, change=lambda T: None):
        at = HOME / name
        s.name = name
        s.T = {k: rows(at / f'data/{k}.csv') for k in ('parts', 'shapes', 'around', 'axes')} | dict(
            reach=rows(at / 'inputs/reach.csv')
        )
        change(s.T)
        s.group = {r['name']: r['group'] for r in s.T['parts']}
        s.shape = {}
        for r in s.T['shapes']:
            b = six(r)
            if r['shape'] != 'box':
                if r['what'] == 'cut':  # a screw or a sensor stands in it
                    continue
                b = np.array([b.min(0), b.max(0)])
                way = np.ptp(b, 0)
                b += np.outer([-1, 1], np.where(way == way.max(), 0, float(r['r'])))
            s.shape.setdefault(r['name'], []).append((r['what'], r['shape'], b))

    def boxes(s, name, rods=False):
        L = s.shape.get(name, [])
        return solid(
            [b for w, k, b in L if w == 'add' and (rods or k == 'box')],
            [b for w, k, b in L if w == 'cut' and k == 'box'],
        )

    def big(s, name):
        L = [b for w, _, b in s.shape.get(name, []) if w == 'add']
        size = np.max([b[1] for b in L], 0) - np.min([b[0] for b in L], 0) if L else np.zeros(3)
        return np.prod(np.sort(size)[1:]) >= FACE

    def swept(s, name):
        """Boxes of a moving part, each over the whole way of its axis."""
        g, out = s.group[name], s.boxes(name, True)
        a = next((r for r in s.T['axes'] if r['group'] == g and r['kind'] == 'slide'), None)
        if a is None:
            return out
        w = np.outer([float(a['low']), float(a['high'])], [float(x) for x in a['way'].split()])
        return [b + np.array([w.min(0), w.max(0)]) for b in out]

    def cases(s):
        """name: housing, parts that are taken away, dangers by name."""
        R = s.T['reach']
        out = {}
        for case in dict.fromkeys(r['case'] for r in R if r['case'] != '*'):
            L = [r for r in R if r['case'] in ('*', case)]
            box = lambda r: np.array([float(x) for x in r['box'].split()]).reshape(2, 3)
            away = [r['what'] for r in L if r['kind'] == 'open']
            danger = {}
            for r in L:
                if r['kind'] == 'danger':
                    of = [
                        n
                        for n, g in s.group.items()
                        if g == r['what'].removeprefix('group ') or fnmatch.fnmatchcase(n, r['what'])
                    ]
                    if not r['box'] and not of:
                        sys.exit(f"{s.name}, inputs/reach.csv: no part and no group is called {r['what']}")
                    danger[r['what']] = [box(r)] if r['box'] else [b for n in of for b in s.swept(n)]
            hides = {n for n in s.group if any(fnmatch.fnmatchcase(n, a) for a in away)}
            moves = {r['group'] for r in s.T['axes'] if r['kind'] == 'slide'}
            wall = [b for n, g in s.group.items() if g not in moves and n not in hides and s.big(n) for b in s.boxes(n)]
            wall += [box(r) for r in L if r['kind'] == 'wall']
            wall += [six(r) for r in s.T['around'] if not r['of'].endswith(' car')]
            out[case] = [box(r) for r in L if r['kind'] == 'housing'], wall, danger
        return out


def ways(housing, wall, danger, size, deep):
    """How far the tip of a cube of this size has to go from the housing to each danger, at most `deep`."""
    half = size / 2 + 0.01
    lo, hi = np.min([h[0] for h in housing], 0) - BESIDE, np.max([h[1] for h in housing], 0) + BESIDE
    lo[2] = 0.0
    grow = np.array([[-half], [half]])
    wall = [b + grow for b in wall if (b[0] < hi + half).all() and (b[1] > lo - half).all()] + [np.array([lo - 999, [*(hi[:2] + 999), half]])]  # fmt: skip
    K = []
    for k in range(3):
        c = np.unique(np.clip([v for b in [*wall, *housing] for v in b[:, k]] + [lo[k], hi[k]], lo[k], hi[k]))
        K.append(
            np.concatenate(
                [np.linspace(a, b, int(np.ceil((b - a) / STEP)) + 1)[:-1] for a, b in zip(c, c[1:])] + [c[-1:]]
            )
        )
    mid = [((k[1:] + k[:-1]) / 2).astype(np.float32) for k in K]
    within = lambda b: np.ix_(*((m > b[0, k]) & (m < b[1, k]) for k, m in enumerate(mid)))
    shut, inside = (np.zeros([len(m) for m in mid], bool) for _ in range(2))
    for b in wall:
        shut[within(b)] = True
    for b in housing:
        inside[within(b)] = True
    far = np.where(inside | shut, np.float32(np.inf), np.float32(0))
    n, free = far.shape, ~shut
    print(n, far.size) if '--grid' in sys.argv else None
    cut = lambda k, s, first: slice(max(s if first else -s, 0), n[k] + min(s if first else -s, 0))
    gap = [np.abs(np.diff(m)) for m in mid]
    L = []
    for s in itertools.product((-1, 0, 1), repeat=3):
        if any(s):
            to, fr = tuple(cut(k, s[k], True) for k in range(3)), tuple(cut(k, s[k], False) for k in range(3))
            step = np.sqrt(
                sum(np.square(gap[k]).reshape([-1 if j == k else 1 for j in range(3)]) for k in range(3) if s[k])
            )
            L.append((to, fr, step.astype(np.float32)))
    for _ in range(1000):
        old = far.copy()
        for to, fr, step in L:
            np.minimum(far[to], far[fr] + step, out=far[to], where=free[to])
        far[far > deep * DETOUR] = np.inf
        if np.array_equal(old, far):
            break
    out = {}
    meets = lambda b: np.ix_(*((x[1:] > b[0, k]) & (x[:-1] < b[1, k]) for k, x in enumerate(K)))
    for name, B in danger.items():
        near = np.full(n, np.inf, np.float32)
        for b in B:
            at = meets(b + grow)
            near[at] = far[at]
        i = np.unravel_index(int(near.argmin()), n)
        d = float(near[i])
        if d == np.inf:
            out[name] = np.inf, ''
            continue
        while far[i] > 0:  # back to the place where it got in
            box = tuple(slice(max(j - 1, 0), j + 2) for j in i)
            i = tuple(int(a + b.start) for a, b in zip(np.unravel_index(int(far[box].argmin()), far[box].shape), box))
        out[name] = d / DETOUR + size / 2, ' '.join(f'{mid[k][i[k]]:.0f}' for k in range(3))
    return out


def look(c):
    for case, (housing, wall, danger) in c.cases().items():
        for r in OPENINGS:
            deep = r['slot_mm']
            for name, (way, at) in ways(housing, wall, danger, max(r['over_mm'], 2.0), deep + 50).items():
                far = way <= deep
                yield dict(case=case, danger=name, opening_mm=f"{r['over_mm']:g} to {r['to_mm']:g}", what=r['part'], reaches_mm=f'{deep:g}', way_mm=f'{way:.0f}' if way < np.inf else f'more than {deep + 50:g}', gets_in_at=at, touches='yes' if far else 'no')  # fmt: skip


def test(name):
    """Planted openings. Each has to let somebody touch something."""

    def shapes(what, to, k, v):
        def change(T):
            hit = [
                r
                for r in T['shapes']
                if fnmatch.fnmatchcase(r['name'], what) and r['what'] == to and r['shape'] == 'box'
            ]
            for r in hit:
                r[k] = str(float(r[k]) + v)
            assert hit, what

        return change

    def gone(what):
        def change(T):
            n = len(T['shapes'])
            T['shapes'][:] = [r for r in T['shapes'] if not fnmatch.fnmatchcase(r['name'], what)]
            assert len(T['shapes']) < n, what

        return change

    def window(T):  # a hole of 50 x 50 in the first big wall, before something that moves
        c = Cell(name)
        g = next(b for r in T['reach'] if r['kind'] == 'danger' and not r['box'] for n, q in c.group.items() if q == r['what'].removeprefix('group ') for b in c.swept(n))  # fmt: skip
        r = max((r for r in T['shapes'] if r['what'] == 'add' and 'wall' in r['name'].lower()), key=lambda r: np.prod(np.sort(np.ptp(six(r), 0))[1:]))  # fmt: skip
        b = six(r)
        k = int(np.argmin(np.ptp(b, 0)))
        at = np.clip(g.mean(0), b[0] + 60, b[1] - 60)
        q = np.array([at - 25, at + 25])
        q[:, k] = b[:, k] + [-1, 1]
        T['shapes'].append(
            r | dict(what='cut') | {f'{a}{i}': str(q[i, j]) for i in (0, 1) for j, a in enumerate('xyz')}
        )

    own = PLANTS.get(name, [])
    plants = [('a window of 50 x 50 in the largest wall', window)]
    plants += [(t, (gone if f == 'gone' else shapes)(*a)) for t, f, *a in own]
    good = 0
    for what, change in plants:
        r = next((r for r in look(Cell(name, change)) if r['touches'] == 'yes'), None)
        good += r is not None
        print(f"  {'yes' if r else 'NO '} {name}: {what}" + (f". {r['case']}: {r['danger']} after {r['way_mm']} mm through a gap of {r['opening_mm']} mm at {r['gets_in_at']}" if r else ''), flush=True)  # fmt: skip
    return good, len(plants)


PLANTS = {
    'Lift': [
        ('walls 30 mm above the floor', 'shapes', 'Axis lift wall [lor]*', 'add', 'z0', 22.0),
        ('no strip at the foot of the guard', 'gone', 'Axis lift wall foot'),
        ('no mouth between shaft and axis cell', 'gone', 'Axis lift mouth*'),
        ('no lid over the car', 'gone', 'Axis lift mouth lid'),
        ('no sheet above the guard', 'gone', 'Axis lift wall in'),
        ('a door 45 mm too low', 'shapes', 'Axis lift door', 'add', 'z1', -45.0),
    ]
}


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, R[0], lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def main():
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or [
        p.parents[1].name for p in sorted(HOME.glob('*/inputs/reach.csv'))
    ]
    if '--test' in sys.argv:
        got = [test(n) for n in names]
        print(f'planted openings noticed: {sum(g for g, _ in got)} of {sum(n for _, n in got)}')
        return any(g < n for g, n in got)
    bad = 0
    for n in names:
        R = list(look(Cell(n)))
        p = HOME / n / 'data/reach.csv'
        old = not p.exists() or p.read_text(encoding='utf-8') != text(R)
        if '--check' not in sys.argv:
            p.write_text(text(R), encoding='utf-8', newline='\n')
        hit = [r for r in R if r['touches'] == 'yes']
        bad += len(hit) + (old and '--check' in sys.argv)
        print(f"{n}: {len(R)} ways looked at, {len(hit)} reach something" + (', data/reach.csv is old' if old and '--check' in sys.argv else ''))  # fmt: skip
        for r in hit:
            print('   ', ', '.join(f'{k} {v}' for k, v in r.items()))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
