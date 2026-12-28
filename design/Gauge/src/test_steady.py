"""Would another computer plan the same list of moves? The control takes only a list that is the same as the proved one, to the last sign.

python test_steady.py [97]     plans each 97th kind of part twice, once as it is and once as on another computer: a last digit more or less in each sine,
                               distance and outline, equal numbers sorted in another order, and in each outline another first point, another way round
                               and other parts first
python test_steady.py --test   takes the repairs of steady.py away one by one. Each time some list has to come out differently
--procs 4                      helpers

It imitates the other computer. What the libraries of a real one do in another way, and we have not thought of, only that computer shows: jobs.py --check.
"""

import concurrent.futures as cf
import csv
import json
import math
import pathlib
import sys

import numpy as np
import shapely
import shapely.geometry as G

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import plan  # noqa: E402
import shapes  # noqa: E402
import steady  # noqa: E402

DIGIT = 2.3e-16  # of a number, its last binary digit
GEOS = 'buffer', 'difference', 'intersection', 'union', 'union_all', 'unary_union', 'line_merge'


def other_computer(seed):
    """From now on this process counts as another computer would."""
    rng = np.random.default_rng(seed)

    def last(v):
        # -1, 0 or 1 from the number itself, so that equal numbers stay equal
        v = np.asarray(v, float)
        h = np.frombuffer(np.ascontiguousarray(v).tobytes(), np.uint64) * np.uint64(0x9E3779B97F4A7C15 + 2 * seed)
        return v * (1 + DIGIT * (((h >> np.uint64(40)) % np.uint64(3)).astype(float).reshape(v.shape) - 1))

    def digit(f):
        def g(*a, **q):
            r = f(*a, **q)
            return float(last(r)) if type(r) is float else last(r)

        return g

    def closed(line):
        c = np.asarray(line.coords)[:-1]
        c = np.roll(c, int(rng.integers(len(c))), 0)[:: rng.choice((-1, 1))]
        return np.r_[c, c[:1]]

    def shuffled(some):
        some = list(some)
        return [some[i] for i in rng.permutation(len(some))]

    def mixed(g):
        if g is None or g.is_empty or g.geom_type in ('Point', 'MultiPoint'):
            return g
        if g.geom_type == 'Polygon':
            return G.Polygon(closed(g.exterior), [closed(r) for r in shuffled(g.interiors)])
        if hasattr(g, 'geoms'):
            return type(g)([mixed(q) for q in shuffled(g.geoms)])
        if g.is_closed and len(g.coords) > 3:
            return type(g)(closed(g))
        return type(g)(np.asarray(g.coords)[:: rng.choice((-1, 1))])

    def outline(f):
        def g(*a, **q):
            r = shapely.transform(f(*a, **q), last)
            if not isinstance(r, np.ndarray):
                return mixed(r)
            out = np.empty(r.shape, object)
            for i in np.ndindex(r.shape):
                out[i] = mixed(r[i])
            return out

        return g

    def argsort(v, axis=-1, kind=None, **q):
        v = np.asarray(v)
        if kind is not None or v.ndim != 1:
            return sort(v, axis, kind or 'stable')
        i = rng.permutation(len(v))
        return i[sort(v[i], kind='stable')]

    sort, np.argsort = np.argsort, argsort
    for m, names in ((math, 'sin cos hypot atan2 asin acos'), (np, 'sin cos hypot arctan2')):
        for n in names.split():
            setattr(m, n, digit(getattr(m, n)))
    for n in GEOS:
        if hasattr(shapely, n):
            setattr(shapely, n, outline(getattr(shapely, n)))


def spoil(what):
    if what == 'the outlines are not brought into one form':
        steady.plain = lambda s: shapely.transform(s, lambda c: np.round(c, steady.DIGITS) + 0.0)
    elif what == 'the numbers are not rounded':
        steady.DIGITS = steady.CHOICE = 15


def begin(seed, what):
    spoil(what)
    if seed:
        other_computer(seed)


def rows(key):
    form = plan.tables()[1][key[:-1]]
    try:
        q = plan.best(key, shapes.body_of(form), dict(a='aluminium', s='steel')[key[-1]], plan.all_sizes(key))
    except plan.No as e:
        return [str(e)]
    return json.loads(json.dumps([q.p.rows, q.p.sizes]))


def differ(keys, seed, procs, what=''):
    """The kinds of part whose list comes out differently, each with the first step that does."""
    got = []
    for s in (0, seed):
        with cf.ProcessPoolExecutor(procs, initializer=begin, initargs=(s, what)) as ex:
            got.append(list(ex.map(rows, keys)))
    out = {}
    for k, a, b in zip(keys, *got):
        if a != b:
            pairs = zip(a[0], b[0]) if len(a) == len(b) == 2 else [(a[0], b[0])]
            out[k] = next((f'{p} | {q}' for p, q in pairs if p != q), 'the end')[:300]
    return out, sum(len(a) == 2 for a in got[0])


def test(procs):
    """Short lists that cut an edge, as the table of the proofs has them."""
    with open(plan.HOME / 'data/proved.csv', encoding='utf-8') as f:
        own = sorted((int(r['moves']), r['list']) for r in csv.DictReader(f) if float(r['cone_mm']) >= 1)
    keys = [k for _, k in own[:: max(1, len(own) // 60)][:12]]
    good = 0
    faults = 'the outlines are not brought into one form', 'the numbers are not rounded'
    for what in (*faults, ''):
        d, n = differ(keys, 1, procs, what)
        ok = bool(d) == bool(what)
        good += ok and bool(what)
        print(
            f'  {"yes" if ok else "NO "} {what or "the planner as it is"}: {len(d)} of {n} lists come out differently'
        )
        sound = ok
    print(f'planted faults noticed: {good} of {len(faults)}, the planner as it is passes: {sound}')
    return good == len(faults) and sound


def main():
    a = sys.argv[1:]
    procs = int(a[a.index('--procs') + 1]) if '--procs' in a else 4
    if '--test' in a:
        sys.exit(not test(procs))
    every = next((int(v) for i, v in enumerate(a) if v.isdigit() and a[i - 1] != '--procs'), 97)
    d, n = differ(sorted(plan.equal_parts())[::every], 1, procs)
    for k, s in d.items():
        print(f'{k}: {s}')
    print(f'{n} lists planned as on another computer, {len(d)} of them come out differently')
    sys.exit(bool(d))


if __name__ == '__main__':
    main()
