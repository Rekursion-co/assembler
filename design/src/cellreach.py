"""How deep a finger, a hand or an arm gets into a cell from outside, and whether it can touch what moves there.

python design/src/cellreach.py [cell ...] [--check] [--test]
Writes design/<cell>/data/hand_reach.csv for each cell that has inputs/reach.csv. The kinds of that table:
housing: a box that people stand outside of. open: a part that is away. guard: the guard round the line and the
whole frame of the line count too (guard.py, rails.py).
danger: a part, a group on the whole way of its axes, a box, or "every axis". still: a group with an axis that only a person moves.
closes: a small part that does close a gap. wall: a box that is no part of the cell.
stops: a wall that this danger cannot get through: what its axes could reach on paper beyond this box does not count.
inputs/openings.csv has the lengths of ISO 13857, table 4.
For each line of that table a cube as big as the smallest opening of the line looks for its way through all gaps between the parts of
data/parts.csv, the bodies of data/around.csv and the floor. It may go as deep as the standard says for the largest opening of
that line. This is on the safe side: an opening counts as a slot of any length, and each way is taken 13 % shorter than it is
found, because the way goes from cell to cell of a grid. Rods, screws, small bodies, all that moves and the other machines of the line do
not close a gap here.
--check says whether the saved files are old. --test opens gaps that a hand gets through, each has to be noticed.
"""

import concurrent.futures as cf
import csv
import fnmatch
import io
import itertools
import pathlib
import re
import sys

import numpy as np

import guard
import rails

HOME = pathlib.Path(__file__).resolve().parents[1]
STEP, BESIDE, DETOUR = (
    30.0,
    40.0,
    1.13,
)  # mm: largest cell of the grid, room around the housing. How much too long a way over 26 neighbours can be
HOLE = 8.0  # mm: a finger gets into a round hole from this size on. It counts as a square one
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
            reach=rows(at / 'inputs/reach.csv'),
            guard=[dict(name=n, box=np.array([a, b], float)) for n, a, b in guard.bodies()],
        )
        change(s.T)
        s.group = {r['name']: r['group'] for r in s.T['parts']}
        s.shape = {}
        for r in s.T['shapes']:
            b = six(r)
            if r['shape'] != 'box':
                if r['what'] == 'cut' and float(r['r']) < HOLE / 2:  # a screw, a sensor or a cable stands in it
                    continue
                b = np.array([b.min(0), b.max(0)])
                way = np.ptp(b, 0)
                b += np.outer([-1, 1], np.where(way == way.max(), 0, float(r['r'])))
            s.shape.setdefault(r['name'], []).append((r['what'], r['shape'], b))

    def boxes(s, name, rods=False):
        L = s.shape.get(name, [])
        return solid(
            [b for w, k, b in L if w == 'add' and (rods or k == 'box')],
            [b for w, _, b in L if w == 'cut'],
        )

    def big(s, name):
        L = [b for w, _, b in s.shape.get(name, []) if w == 'add']
        size = np.max([b[1] for b in L], 0) - np.min([b[0] for b in L], 0) if L else np.zeros(3)
        return np.prod(np.sort(size)[1:]) >= FACE

    def swept(s, name):
        """Boxes of a moving part, each over the whole way of its axis and of the axes that carry it. What turns counts as a full round."""
        g, out = s.group[name], s.boxes(name, True)
        while a := next((r for r in s.T['axes'] if r['group'] == g), None):
            way = np.array([float(x) for x in a['way'].split()])
            if a['kind'] == 'slide':
                w = np.outer([float(a['low']), float(a['high'])], way)
                out = [b + np.array([w.min(0), w.max(0)]) for b in out]
            else:
                k = int(np.abs(way).argmax())  # every axis that turns lies along x, y or z
                at = np.array([float(x) for x in a['at'].split()])
                for i, b in enumerate(out):
                    far = np.abs(b - at).max(0)
                    far[k] = 0
                    r = np.full(3, np.hypot(*np.delete(far, k)))
                    out[i] = np.array(
                        [np.where(np.arange(3) == k, b[0], at - r), np.where(np.arange(3) == k, b[1], at + r)]
                    )
            g = a['on']
        return out

    def cases(s):
        """name: housing, parts that are taken away, dangers by name."""
        R = s.T['reach']
        out = {}
        for case in dict.fromkeys(r['case'] for r in R if r['case'] != '*'):
            L = [r for r in R if r['case'] in ('*', case)]
            box = lambda r: np.array([float(x) for x in r['box'].split()]).reshape(2, 3)
            away = [r['what'] for r in L if r['kind'] == 'open']
            danger = {}
            still = {r['what'] for r in L if r['kind'] == 'still'}
            moves = dict.fromkeys(r['group'] for r in s.T['axes'] if r['group'] not in still)
            for r in L:
                if r['kind'] == 'danger' and r['what'] == 'every axis':
                    danger |= {
                        f'group {g}': [b for n, q in s.group.items() if q == g for b in s.swept(n)] for g in moves
                    }
                elif r['kind'] == 'danger':
                    of = [
                        n
                        for n, g in s.group.items()
                        if g == r['what'].removeprefix('group ') or fnmatch.fnmatchcase(n, r['what'])
                    ]
                    if not r['box'] and not of:
                        sys.exit(f"{s.name}, inputs/reach.csv: no part and no group is called {r['what']}")
                    danger[r['what']] = [box(r)] if r['box'] else [b for n in of for b in s.swept(n)]
            for r in L:
                if r['kind'] == 'stops':
                    if r['what'] not in danger:
                        sys.exit(f"{s.name}, inputs/reach.csv: {r['what']} is no danger, so nothing stops it")
                    q = box(r)
                    cut_ = [np.array([np.maximum(b[0], q[0]), np.minimum(b[1], q[1])]) for b in danger[r['what']]]
                    danger[r['what']] = [b for b in cut_ if (b[1] > b[0]).all()]
            hides = {n for n in s.group if any(fnmatch.fnmatchcase(n, a) for a in away)}
            small = {n for n in s.group for r in L if r['kind'] == 'closes' and fnmatch.fnmatchcase(n, r['what'])}
            wall = [
                b
                for n, g in s.group.items()
                if g not in moves and n not in hides and (s.big(n) or n in small)
                for b in s.boxes(n)
            ]
            wall += [box(r) for r in L if r['kind'] == 'wall']
            wall += [six(r) for r in s.T['around'] if re.match('frame|guard|axis cell(?! car)', r['of'])]
            if any(r['kind'] == 'guard' for r in L):
                wall += [g['box'] for g in s.T['guard']] + [np.array(b, float) for b in rails.frame()]
            out[case] = [box(r) for r in L if r['kind'] == 'housing'], wall, danger
        return out


def ways(housing, wall, danger, size, deep):
    """How far the tip of a cube of this size has to go from the housing to each danger, at most `deep`."""
    half = size / 2 + 0.01
    lo, hi = np.min([h[0] for h in housing], 0) - BESIDE, np.max([h[1] for h in housing], 0) + BESIDE
    D = [b for B in danger.values() for b in B]
    near = deep * DETOUR + size + 1  # what lies further away than this does not matter
    lo, hi = np.maximum(lo, np.min(D, (0, 1)) - near), np.minimum(hi, np.max(D, (0, 1)) + near)
    lo[2] = max(lo[2], 0.0)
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
    gap = [np.concatenate([[0], np.diff(m)]).astype(np.float32) for m in mid]  # from the cell before
    many = np.prod(n[1:]), n[2], 1
    flat, open_ = far.reshape(-1), free.reshape(-1)
    inner = inside & free
    for k in range(3):  # the cells beside the free space of the housing: only there somebody can get in
        a = np.moveaxis(inner, k, 0)
        old = a.copy()
        a[1:] |= old[:-1]
        a[:-1] |= old[1:]
    front = np.flatnonzero(inner & (far == 0))
    while len(front):  # from the cells that got a shorter way to their 26 neighbours, the nearest ones first
        come = flat[front]
        first = come <= come.min() + 2 * STEP
        new, front, come = [front[~first]], front[first], come[first]
        i = np.array(np.unravel_index(front, n))
        for s in itertools.product((-1, 0, 1), repeat=3):
            if not any(s):
                continue
            ok = np.logical_and.reduce([(i[k] + s[k] >= 0) & (i[k] + s[k] < n[k]) for k in range(3) if s[k]])
            step = np.sqrt(sum(np.square(gap[k][np.where(ok, i[k] + (s[k] > 0), 0)]) for k in range(3) if s[k]))
            to = front[ok] + int(np.dot(s, many))
            way = (come + step)[ok]
            ok = open_[to] & (way < flat[to]) & (way <= deep * DETOUR)
            flat[to[ok]] = way[ok]
            new.append(to[ok])
        front = np.unique(np.concatenate(new))
    out = {}
    meets = lambda b: tuple(
        slice(int(np.searchsorted(x[1:], b[0, k], 'right')), int(np.searchsorted(x[:-1], b[1, k])))
        for k, x in enumerate(K)
    )
    reach = np.where(inside, far, np.float32(np.inf))  # an axis may be longer than the housing, which then stops it
    for name, B in danger.items():
        best = np.inf, 0
        for b in B:
            at = meets(b + grow)
            part = reach[at]
            if part.size:
                q = np.unravel_index(int(part.argmin()), part.shape)
                best = min(best, (float(part[q]), int(np.ravel_multi_index([a.start + v for a, v in zip(at, q)], n))))
        i = np.unravel_index(best[1], n)
        d = best[0]
        if d == np.inf:
            out[name] = np.inf, ''
            continue
        while far[i] > 0:  # back to the place where it got in
            box = tuple(slice(max(j - 1, 0), j + 2) for j in i)
            i = tuple(int(a + b.start) for a, b in zip(np.unravel_index(int(far[box].argmin()), far[box].shape), box))
        out[name] = d / DETOUR + size / 2, ' '.join(f'{mid[k][i[k]]:.0f}' for k in range(3))
    return out


def one(a):
    """One size of opening at one case of a cell."""
    case, (housing, wall, danger), r = a
    deep, out = r['slot_mm'], []
    for name, (way, at) in ways(housing, wall, danger, max(r['over_mm'], 2.0), deep + 50).items():
        far = way <= deep
        out.append(
            dict(
                case=case,
                danger=name,
                opening_mm=f"{r['over_mm']:g} to {r['to_mm']:g}",
                what=r['part'],
                reaches_mm=f'{deep:g}',
                way_mm=f'{way:.0f}' if way < np.inf else f'more than {deep + 50:g}',
                gets_in_at=at,
                touches='yes' if far else 'no',
            )
        )
    return out


def look(c, over=map):
    """over: how the independent sizes are worked through, one after the other or side by side."""
    for L in over(one, [(case, q, r) for case, q in c.cases().items() for r in OPENINGS]):
        yield from L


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
            n = 0
            for k in ('shapes', 'guard'):
                keep = [r for r in T[k] if not fnmatch.fnmatchcase(r['name'], what)]
                n += len(T[k]) - len(keep)
                T[k][:] = keep
            assert n, what

        return change

    def window(what, x, z):
        """A hole of 50 x 50 in the largest sheet of this name that lies across y, or across the axis that is not given."""

        def change(T):
            r = max((r for r in T['shapes'] if r['what'] == 'add' and fnmatch.fnmatchcase(r['name'], what)), key=lambda r: np.prod(np.sort(np.ptp(six(r), 0))[1:]))  # fmt: skip
            b = six(r)
            k = int(np.argmin(np.ptp(b, 0)))
            at = np.array([x, x, z], float)
            q = np.array([at - 25, at + 25])
            q[:, k] = b[:, k] + [-1, 1]
            T['shapes'].append(
                r | dict(what='cut') | {f'{a}{i}': str(q[i, j]) for i in (0, 1) for j, a in enumerate('xyz')}
            )

        return change

    def bare(what, sheet):
        """The parts that fill an opening are away, and so are the bars of the sheet across it."""

        def change(T):
            at = [six(r) for r in T['shapes'] if r['what'] == 'add' and fnmatch.fnmatchcase(r['name'], what)]
            lo, hi = np.min([b[0] for b in at], 0), np.max([b[1] for b in at], 0)
            cut = [
                r
                for r in T['shapes']
                if (r['name'], r['what'], r['shape']) == (sheet, 'cut', 'box')
                and (six(r)[0] < hi).all()
                and (six(r)[1] > lo).all()
            ]
            gone(what)(T)
            q = np.array([np.min([six(r)[0] for r in cut], 0), np.max([six(r)[1] for r in cut], 0)])
            T['shapes'].append(cut[0] | {f'{a}{i}': str(q[i, j]) for i in (0, 1) for j, a in enumerate('xyz')})

        return change

    kinds = dict(gone=gone, shapes=shapes, window=window, bare=bare)
    plants = [(t, kinds[f](*a)) for t, f, *a in PLANTS[name]]
    good = 0
    for what, change in plants:
        r = next((r for r in look(Cell(name, change)) if r['touches'] == 'yes'), None)
        good += r is not None
        print(f"  {'yes' if r else 'NO '} {name}: {what}" + (f". {r['case']}: {r['danger']} after {r['way_mm']} mm through a gap of {r['opening_mm']} mm at {r['gets_in_at']}" if r else ''), flush=True)  # fmt: skip
    return good, len(plants)


PLANTS = {
    'Motors': [
        ('no panel of the guard behind the coil', 'gone', 'panel front 5'),
        ('no panel of the guard at the end of the runner', 'gone', 'panel right end 1'),
    ],
    'Mill': [
        ('a window of 50 x 50 in the wall to the aisle', 'window', 'Housing front', 5480, 600),
        ('no pallet hatch', 'gone', 'Pallet hatch'),
        ('a wall to the hall that ends 10 mm over the floor', 'shapes', 'Housing back low', 'add', 'z0', 7.0),
        ('no chip hatch and no bin behind it', 'gone', 'Chip *'),
        ('a gap of 60 mm over the wall to the aisle', 'shapes', 'Housing front', 'add', 'z1', -60.0),
        ('no grille and no box at the fan, and no bars in the door before it', 'bare', 'Cabinet fan*', 'Cabinet door'),
    ],
    'Lathe': [
        ('a window of 50 x 50 in the wall to the aisle', 'window', 'Housing front', 5600, 1700),
        ('no second hatch', 'gone', 'Hatch 2'),
        ('a wall to the aisle that ends 45 mm too low', 'shapes', 'Housing front', 'add', 'z1', -45.0),
        ('no third hatch', 'gone', 'Hatch 3'),
    ],
    'Gauge': [
        ('a window of 50 x 50 in the wall to the aisle', 'window', 'Housing front', 5231, 1650),
        ('no fourth hatch', 'gone', 'Hatch 4'),
        ('nothing covers the slot of the key', 'gone', 'Key arm'),
        ('no contact block behind its opening', 'gone', 'Contact block 3'),
        ('no lock behind the hole for the key', 'gone', 'Lock'),
    ],
    'Lift': [
        ('a window of 50 x 50 in the largest wall', 'window', '*wall*', -450, 1200),
        ('walls 30 mm above the floor', 'shapes', 'Axis lift wall [lor]*', 'add', 'z0', 22.0),
        ('no strip at the foot of the guard', 'gone', 'Axis lift wall foot'),
        ('no mouth between shaft and axis cell', 'gone', 'Axis lift mouth*'),
        ('no lid over the car', 'gone', 'Axis lift mouth lid'),
        ('no plug over the screw', 'gone', 'Axis lift roof plug'),
        ('no sheet above the guard', 'gone', 'Axis lift wall in'),
        ('a door 45 mm too low', 'shapes', 'Axis lift door', 'add', 'z1', -45.0),
    ],
    'Axis': [
        ('a window of 50 x 50 in the back', 'window', 'Housing back', 1000, 2450),
        ('no foam in the entry of the cables', 'gone', 'Cable foam*'),
        ('the opening to the lift without its shutter', 'gone', 'Shutter'),
        ('no hatch', 'gone', 'Hatch'),
        ('no hood over the portal', 'gone', 'Housing hood'),
    ],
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
    pool = cf.ProcessPoolExecutor(4)
    for n in names:
        R = list(look(Cell(n), pool.map))
        p = HOME / n / 'data/hand_reach.csv'
        old = not p.exists() or p.read_text(encoding='utf-8') != text(R)
        if '--check' not in sys.argv:
            p.write_text(text(R), encoding='utf-8', newline='\n')
        hit = [r for r in R if r['touches'] == 'yes']
        bad += len(hit) + (old and '--check' in sys.argv)
        print(f"{n}: {len(R)} ways looked at, {len(hit)} reach something" + (', data/hand_reach.csv is old' if old and '--check' in sys.argv else ''))  # fmt: skip
        for r in hit:
            print('   ', ', '.join(f'{k} {v}' for k, v in r.items()))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
