"""Do the proofs of the lists still count after somebody has added bodies to the cell? Then nobody has to prove 1,700 lists again.

python design/Gauge/src/added.py COMMIT [--write] [--procs 3]    COMMIT: a version of the project whose tables are those of data/proved.csv
python design/Gauge/src/added.py --test                           plants changes that must not pass

It compares the tables of both versions itself. Only this may differ: new bodies that stand still, new holes in bodies that stand still, and neighbours that
are gone from data/around.csv. Where less stands beside the cell, every way that was free before is free today.
1. Shadow: seen from above, a new body lies inside of old ones that begin below the tools and reach at least as high. So the planner, which looks from
   above, finds the same lists.
2. Sweep: a part that hangs beside something may reach under it. So every list is followed once more with boxes round all that moves, over the whole
   of each move, and none of them may come near a new body.
--write moves the kept results to the tables of today. Then jobs.py writes data/proved.csv in seconds. Without kept results it plans and proves again.
"""

import ast
import concurrent.futures as cf
import copy
import csv
import io
import pathlib
import subprocess
import sys

import numpy as np
import shapely
from shapely import geometry as G
from shapely.ops import unary_union

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import jobs  # noqa: E402
import proof  # noqa: E402

cc = proof.cc
NEAR = 0.3  # mm that everything has to stay away from a new body
SEEN = (
    'src/cell.py',
    'data/shapes.csv',
    'data/parts.csv',
)  # the files that may differ, and are compared here line by line


def of_commit(commit):
    def read(path):
        name = (pathlib.PurePosixPath('design/Gauge') / path).as_posix().replace('Gauge/../', '')
        got = subprocess.run(['git', 'show', f'{commit}:{name}'], capture_output=True, cwd=jobs.HOME, check=True)
        return got.stdout.decode('utf-8-sig').replace('\r\n', '\n')

    return read


def of_today(path):
    return (jobs.HOME / path).read_text(encoding='utf-8-sig')


def bodies(read):
    """name: (group, solid shapes, cut shapes) as texts"""
    group = {r['no']: r['group'] for r in csv.DictReader(io.StringIO(read('data/parts.csv')))}
    out = {}
    for r in csv.DictReader(io.StringIO(read('data/shapes.csv'))):
        q = out.setdefault(r['name'], (group[r['no']], [], []))
        q[r['what'] == 'cut' and 2 or 1].append(tuple(r[k] for k in ('shape', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r', 'inner')))  # fmt: skip
    return out


def solid(q):
    v = [float(x or 0) for x in q[1:]]
    return cc.Shape(q[0], v[:3], v[3:6], v[6], v[7])


def outline(q):
    """What a shape covers, seen from above."""
    b = solid(q)
    if b.rod and abs(b.way[2]) > 0.999:
        return G.Point(*b.a[:2]).buffer(b.r, 128)
    return G.box(*b.lo[:2], *b.hi[:2])


def constants(text):
    """The numbers of cell.py that planner and proof may import."""
    return {
        ast.unparse(t): ast.unparse(q.value)
        for q in ast.parse(text).body
        if isinstance(q, ast.Assign)
        for t in q.targets
    }


def compare(old, new):
    """(new bodies, what else has changed). The second list has to be empty."""
    process = lambda read: read('inputs/process.csv')  # noqa: E731
    around = [set(read('data/around.csv').split()) for read in (old, new)]
    mixed = lambda p: old(p) if p in SEEN or p == 'data/around.csv' and around[1] <= around[0] else new(p)  # noqa: E731
    bad = []
    if jobs.sums(process(new), mixed) != jobs.sums(process(old), old):
        bad.append('a program, an axis, a number or a neighbour of the cell has changed')
    a, b = constants(old('src/cell.py')), constants(new('src/cell.py'))
    bad += [f'{k} in cell.py was {v}' for k, v in a.items() if b.get(k) != v]
    A, B = bodies(old), bodies(new)
    for n, (group, add, cut) in A.items():
        g, add2, cut2 = B.get(n, ('gone', [], []))
        if g != group or add2 != add:
            bad.append(f'{n} is not the same body')
        elif cut2 != cut and (g != 'base' or n in proof.TOOLS or set(cut) - set(cut2)):
            bad.append(f'{n} has other holes')
    fresh = {n: q for n, q in B.items() if n not in A}
    # No shadow from the cone, the ring and the probe: the planner leaves these out where they do their work. And none from what hangs higher than
    # the tools, like the roof of the housing: the arm works below that
    tools = max(solid(q).hi[2] for q in A['Ring'][1])
    roof = []
    # Only the holes that a body had before let the sky in. A bore that is new was full, so what stands in it is no higher than what stood there
    for n, (group, add, cut) in A.items():
        if group == 'base' and n not in proof.TOOLS:
            open_ = unary_union([outline(q) for q in cut])
            roof += [(solid(q).hi[2], outline(q).difference(open_)) for q in add if solid(q).lo[2] < tools]
    for n, (group, add, _) in fresh.items():
        if group != 'base':
            bad.append(f'{n} is new and moves')
            continue
        for q in add:
            over = unary_union([p for top, p in roof if top >= solid(q).hi[2] - 1e-6])
            out = outline(q).difference(over.buffer(0.005))
            if out.area > 1e-4:
                x0, y0, x1, y1 = out.bounds
                bad.append(f'{n} looks out from under the old bodies at x {x0:.1f} to {x1:.1f}, y {y0:.1f} to {y1:.1f}')
    return fresh, bad


# --- the sweep


class Sweep(proof.Replay):
    """Follows a list as the proof does, but only asks what comes near the new bodies."""

    def __init__(s, stage, fresh, *more):
        s.lo, s.hi = (
            np.array([getattr(solid(q), k) for _, add, _ in fresh.values() for q in add]) for k in ('lo', 'hi')
        )
        s.hits = set()
        super().__init__(stage, *more)

    def boxes(s, B, M):
        lo = np.min([q.lo for q in B], 0)
        s.M, s.t = M, lo - np.minimum(M @ s.solid.size, 0)
        P = [np.array([(getattr(q, k) - s.t) @ M for q in B]) for k in ('lo', 'hi')]
        s.part = np.minimum(*P), np.maximum(*P)

    def nothing(s, *_):
        pass

    held = ball = edges = no = nothing

    def rests(s, *_):
        return True

    def look(s, run, holder, own, _):
        c = s.g.c
        A, row = [], []
        for i, (a, b, *_) in enumerate(run):
            turn = max((abs(b - a)[k] for k, x in enumerate(c.axes) if x.turns), default=0)
            n = max(1, int(np.ceil(turn / 1.5)))
            A.append(a + (b - a) * np.arange(n + 1)[:, None] / n)
            row += [i] * n + [-1]
        if not A:
            return
        A, row = np.concatenate(A), np.array(row)
        go = np.flatnonzero(row >= 0)
        pose = proof.poses(c, A)
        moving = {}
        for b, g in zip(s.bodies, s.g.group):
            if g != 'base':
                moving.setdefault(g, []).extend(b.add)
        things = [(pose[g], np.array([q.lo for q in L]), np.array([q.hi for q in L])) for g, L in moving.items()]
        if holder and holder != 'base':
            R, t = pose[holder]
            things.append(((R @ own[0], np.einsum('nij,j->ni', R, own[1]) + t), *s.part))
        for (R, t), lo, hi in things:
            a, b = proof.spans(R, t, lo, hi)
            a, b = np.minimum(a[go], a[go + 1]) - NEAR, np.maximum(b[go], b[go + 1]) + NEAR
            for u, v in zip(s.lo, s.hi):
                on = ((a < v) & (b > u)).all(2).any(1)
                s.hits |= {run[i][2] for i in np.unique(row[go[on]])}


STAGE = None


def begin(folder):
    jobs.keep_in(folder)


def follow(a):
    """What comes near a new body in one list. None: its moves are not kept on this computer."""
    global STAGE
    key, name, fresh, form = a
    p = jobs.KEEP / name
    if not p.exists():
        return key, None
    q = jobs.json.loads(p.read_text(encoding='utf8'))
    if q['why']:
        return key, set()
    STAGE = STAGE or proof.Stage()
    return key, Sweep(STAGE, fresh, q['rows'], q['pieces'], proof.Solid(form), q['lies'], q['metal']).hits


def all_lists(tables):
    import plan

    forms = plan.tables()[1]
    return {
        k: (jobs.plan_name(k, forms[k[:-1]], plan.all_sizes(k), tables[0]), forms[k[:-1]])
        for k in sorted(plan.equal_parts())
    }


def main(commit, write, procs):
    old = of_commit(commit)
    was = jobs.sums(old('inputs/process.csv'), old)
    told = {r['tables'] for r in jobs.table(jobs.PROVED)}
    if told != {was[2]}:
        print(f'data/proved.csv belongs to the tables {told}, those of {commit} are {was[2]}')
        return True
    fresh, bad = compare(old, of_today)
    for b in bad:
        print('  no:', b)
    if bad:
        print('Prove all lists again: python design/Gauge/src/jobs.py')
        return True
    print(
        f'{len(fresh)} new bodies, all in the shadow of old ones: {", ".join(fresh) or "none"}. Nothing else has changed'
    )
    L = all_lists(was)
    near, none = {}, []
    with cf.ProcessPoolExecutor(procs, initializer=begin, initargs=(jobs.KEEP,)) as pool:
        for k, h in pool.map(follow, [(k, n, fresh, f) for k, (n, f) in L.items()], chunksize=8):
            if h is None:
                none.append(k)
            elif h:
                near[k] = h
    for k, h in list(near.items())[:10]:
        print(f'  {k} comes near a new body: {", ".join(sorted(h)[:4])}')
    print(f'{len(L) - len(near) - len(none)} of {len(L)} lists stay away from the new bodies, {len(near)} come near, {len(none)} are not kept on this computer')  # fmt: skip
    if write:
        print(move(L, was, set(near) | set(none)), 'results moved. Now run jobs.py: it proves only what is missing')
    return bool(near or none)


def move(L, was, leave):
    n = 0
    today = all_lists((jobs.CODE, jobs.TEST))
    for k, (name, form) in L.items():
        if k in leave:
            continue
        a = jobs.KEEP / name
        q = jobs.json.loads(a.read_text(encoding='utf8'))
        (jobs.KEEP / today[k][0]).write_bytes(a.read_bytes())
        if not q['why']:
            a, b = (jobs.KEEP / jobs.proof_name(q, form, t) for t in (was[1], jobs.TEST))
            b.write_bytes(a.read_bytes())
        n += 1
    return n


# --- planted changes


def test():
    base = {p: of_today(p) for p in (*SEEN, 'inputs/process.csv', 'data/axes.csv', 'data/around.csv', 'data/loops.csv')}
    read = lambda T: lambda p: T[p] if p in T else of_today(p)  # noqa: E731
    row = lambda T, name, *q: T | {'data/shapes.csv': T['data/shapes.csv'].rstrip('\n') + f'\n9001,{name},add,{",".join(map(str, q))}\n', 'data/parts.csv': T['data/parts.csv'].rstrip('\n') + '\n' + ','.join(['9001', name, 'base', 'buy'] + [''] * (T['data/parts.csv'].split('\n')[0].count(',') - 3)) + '\n'}  # noqa: E501, E731  # fmt: skip
    swap = lambda T, f, a, b: T | {f: T[f].replace(a, b, 1)} if a in T[f] else 1 / 0  # noqa: E731
    B = bodies(of_today)
    x0, y0, z0, x1, y1, z1 = map(float, B['Cutter stand'][1][1][1:7])  # the foot of the stand
    X, Y = (x0 + x1) / 2, (y0 + y1) / 2
    plug = lambda more: row(
        base, 'Planted plug', 'box', x0 + 10, y0 + 5, z0, x1 - 10, y1 + more, z1 - 1, 0, 0
    )  # noqa: E731
    tray = next(l for l in base['data/shapes.csv'].split('\n') if ',Tray in,add,' in l)
    stand = next(l for l in base['data/shapes.csv'].split('\n') if ',Cutter stand,add,' in l)
    arm = next(l for l in base['data/parts.csv'].split('\n') if l.split(',')[2] == 'Y')
    hole = lambda l: '\n'.join([l, ','.join([*l.split(',')[:2], 'cut', 'rod', f'{X}', f'{Y}', '1400', f'{X}', f'{Y}', '1700', '2', '0'])])  # noqa: E731, E501  # fmt: skip
    bore = swap(
        row(base, 'Planted plug', 'rod', X, Y, 1420, X, Y, z1 - 1, 1.5, 0), 'data/shapes.csv', stand, hole(stand)
    )
    sound = {
        'nothing has changed': base,
        'a body inside of the foot of the cutter stand': plug(-1),
        'a hole in the cutter stand': swap(base, 'data/shapes.csv', stand, hole(stand)),
        'a body in a new bore of the cutter stand': bore,
        'another waiting time': swap(base, 'inputs/process.csv', 'settle_s,1,', 'settle_s,2,'),
        'a neighbour is gone': base | {'data/around.csv': base['data/around.csv'].rstrip('\n').rpartition('\n')[0] + '\n'},
    }
    faults = {
        'the new body looks out by 1 mm': plug(1),
        'the new body is 1 mm higher than all above it': row(base, 'Planted plug', 'box', x0 + 10, y0 + 5, z0, x1 - 10, y1 - 1, z1 + 1, 0, 0),
        'the new body stands in an old opening, between cutter block and rail': row(base, 'Planted plug', 'box', 5525, 2430.65, 1416, 5535, 2430.95, 1420, 0, 0),
        'the new body stands out of a new bore': row({k: v for k, v in bore.items()}, 'Planted pin', 'rod', X, Y, 1420, X, Y, z1 + 1, 1.5, 0),
        'the new body stands only under the ring': row(base, 'Planted plug', 'rod', 5530, 2400, 1470, 5530, 2400, 1501, 8.5, 6),
        'the new body rides on the arm': {k: v.replace('Planted plug,base', 'Planted plug,Y') for k, v in plug(-1).items()},
        'an old body is 0.1 mm wider': swap(base, 'data/shapes.csv', stand, stand.replace('5500', '5499.9')),
        'an old body is gone': base | {'data/shapes.csv': '\n'.join(l for l in base['data/shapes.csv'].split('\n') if ',Cutter rail,' not in l)},
        'a hole in the tray on which the parts lie': swap(base, 'data/shapes.csv', tray, hole(tray)),
        'an old body rides on another axis': swap(base, 'data/parts.csv', arm, arm.replace(',Y,', ',Z,', 1)),
        'an axis ends earlier': swap(base, 'data/axes.csv', ',324.0,', ',300.0,'),
        'the friction is smaller': swap(base, 'inputs/process.csv', 'friction,0.35', 'friction,0.3'),
        'the ring stands higher in cell.py': swap(base, 'src/cell.py', '1502.0', '1503.0'),
        'a neighbour stands nearer': base | {'data/around.csv': base['data/around.csv'].replace(base['data/around.csv'].split('\n')[1].split(',')[1] + ',', '5000,', 1)},
        'a neighbour more': base | {'data/around.csv': base['data/around.csv'].rstrip('\n') + '\nN01,5000,2100,1400,5010,2110,1900\n'},
    }  # fmt: skip
    good = found = 0
    for what, T in sound.items():
        bad = compare(of_today, read(T))[1]
        good += not bad
        print(f'  sound: {what}: {bad or "passes"}')
    for what, T in faults.items():
        bad = compare(of_today, read(T))[1]
        found += bool(bad)
        print(f'  {"yes" if bad else "NO "} {what}: {(bad or [""])[0]}')
    # the sweep: a post under the way of a real part has to be seen, and the plug inside of the stand has not
    import plan

    key = sorted(r['list'] for r in jobs.table(jobs.PROVED))[7]
    q, form = jobs.planned(key), plan.tables()[1][key[:-1]]
    look = lambda T: Sweep(proof.Stage(), {n: v for n, v in bodies(read(T)).items() if n not in B}, copy.deepcopy(q['rows']), q['pieces'], proof.Solid(form), q['lies'], q['metal']).hits  # noqa: E731, E501  # fmt: skip
    quiet, seen = look(plug(-1)), look(row(base, 'Planted post', 'rod', 5355, 2400, 1415, 5355, 2400, 1498, 4, 0))
    good += not quiet
    found += bool(seen)
    print(f'  sound: list {key} stays away from the body in the stand: {quiet or "passes"}')
    print(f'  {"yes" if seen else "NO "} a thicker stem of the probe in the way of list {key}: {sorted(seen)[:3]}')
    n = len(faults) + 1
    print(f'planted changes noticed: {found} of {n}, sound cases that pass: {good} of {len(sound) + 1}')
    return found < n or good < len(sound) + 1


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--test' in args:
        sys.exit(test())
    if not args or args[0].startswith('-'):
        sys.exit(__doc__)
    sys.exit(main(args[0], '--write' in args, int(args[args.index('--procs') + 1]) if '--procs' in args else 3))
