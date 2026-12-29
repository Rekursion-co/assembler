"""Where can the probe touch a blank before a program begins? Writes data/touch.csv.

python design/Mill/src/faces.py DESIGN [--check]   DESIGN: a design folder with the milling programs of the line and of the cell (finding F04)
python design/Mill/src/faces.py --check | --test   without them: does the table fit work.csv? | small blocks with known answers

A person puts a blank against its bar, and nobody knows to a tenth of a millimetre where it stands along the pallet. So the probe touches it at both ends and once across, and once from above:
a blank that is thicker than the list says would be cut with a pass that is too deep. But a blank is no block any more when its second side comes. The earlier sides have cut steps and holes
into the faces that the probe has to meet. This script takes away what all other sides of the same or an earlier stage have cut (sides.csv) and looks for a flat spot on each face.

x0, x1, y0, y1: the faces at the low and at the high end of x and of y of the program. along:depth:in, in mm: the place along the face, how far the middle of the ball stands below the top
of the blank, and how far the face lies within the block there, because an earlier side has cut the outside off. Empty: no flat spot, for example on a round part.
top: x:y of a spot on the face from above.
"""

import collections
import concurrent.futures as cf
import math
import os
import pathlib
import re
import sys

sys.dont_write_bytecode = True
import numpy as np
import outlineproof as proof
import sides
import space
import work

HOME = work.HOME
sys.path[:0] = [str(HOME.parent / 'src')]
# the axes along x and along y of a program before it is turned, and their direction, as VIEW in design/src/programs.py
VIEW = {('z', 'n'): ((0, 1), (1, 1)), ('z', 'p'): ((0, 1), (1, -1)), ('y', 'n'): ((0, 1), (2, -1)), ('y', 'p'): ((0, 1), (2, 1)), ('x', 'n'): ((1, 1), (2, 1)), ('x', 'p'): ((1, 1), (2, -1))}  # fmt: skip
GRID = 0.5  # mm
P = {r['name']: float(r['value']) for r in work.table(HOME / 'inputs/process.csv')}
PROBE = next(r for r in work.table(HOME / 'inputs/cutters.csv') if r['kind'] == 'probe')
BALL = float(PROBE['dia']) / 2
LEAST = BALL + 1.5  # mm of the middle of the ball below the top: a burr or a rounded edge is no face
DEEPEST = float(PROBE['reach']) - BALL - 3.0  # then the body of the probe comes too close to the top
FAR = 40.0  # mm within the block. No outline leaves so much round a part
FLAT = 2.0  # mm to each side that have to be flat, because a blank does not stand exactly at its place
NAME = re.compile(r'_(?:([ohf])_)?([xyz])([pn])\.nc$')
FACES = 'x0', 'x1', 'y0', 'y1'


class Cuts(proof.Block):
    """What an outline program takes away, as a map and as the moves that made it."""

    def __init__(self, text):
        self.moves = []
        super().__init__(text, GRID)

    def move(self, a, b, fast, feed, r, most, reach, c):
        if min(a[2], b[2]) < 0:
            self.moves.append((*a, *b, r))
        super().move(a, b, fast, feed, r, most, reach, c)


class Side:
    """One program of a part: how it sees the part, and what it cuts."""

    def __init__(self, name, folder):
        m = NAME.search(name)
        self.name, self.kind, self.axis, self.up = name, m[1] or 'h', 'xyz'.index(m[2]), m[3] == 'p'
        self.view = VIEW[m[2], m[3]]
        path = folder / 'Mill/proof' / name.split('/')[-1] if self.kind == 'f' else folder / name
        text = path.read_text(encoding='ascii', errors='replace')
        self.block = [float(v) for v in re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)', text).groups()]
        self.turned = ' TURNED' in text.split('BLOCK')[0]
        self.wide, self.deep = self.block[1::-1] if self.turned else self.block[:2]
        if self.kind == 'o':
            q = Cuts(text)
            self.map, self.moves = q.deep, q.moves
        elif self.kind == 'h':
            self.map, self.moves = self.holes(folder)
        else:  # it only takes off what stands over the part
            self.map, self.moves = np.zeros([math.ceil(v / GRID - 1e-9) for v in self.block[:2]], np.float32), []

    def holes(self, folder):
        import jobs

        D, moves = np.zeros([math.ceil(v / GRID - 1e-9) for v in self.block[:2]], np.float32), []
        X, Y = ((np.arange(k) + 0.5) * GRID for k in D.shape)
        for b in jobs.gcode(jobs.found(folder / 'Mill', self.name), space.moves('Mill').cutters)[1]:
            way = [q[:3] for q in b['way']]
            new = {
                (*(round(v, 2) for v in (*p, *q)), b['wide'] / 2)
                for p, q in zip(way[:1] + way, way)
                if min(p[2], q[2]) < 0
            }
            moves += new
        for (
            x0,
            y0,
            z0,
            x1,
            y1,
            z1,
            r,
        ) in moves:  # a bore is one turn after the other: the lowest end of each move counts
            n = max(1, math.ceil(math.dist((x0, y0), (x1, y1))))
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                (i0, i1), (j0, j1) = np.searchsorted(X, (x - r, x + r)), np.searchsorted(Y, (y - r, y + r))
                on = (X[i0:i1, None] - x) ** 2 + (Y[None, j0:j1] - y) ** 2 <= r * r
                np.maximum(D[i0:i1, j0:j1], np.where(on, -min(z0, z1), 0), out=D[i0:i1, j0:j1])
        return D, moves

    def body(self, x, y, t, high):
        """A point of the program, t below the top of the part, in the frame of the part."""
        u, v = (self.wide - y, x) if self.turned else (x, y)
        (a, sa), (b, sb) = self.view
        p = [None] * 3
        p[a], p[b] = u if sa > 0 else self.wide - u, v if sb > 0 else self.deep - v
        p[self.axis] = high - t if self.up else t
        return p

    def own(self, p, high):
        """The other way round."""
        (a, sa), (b, sb) = self.view
        u, v = p[a] if sa > 0 else self.wide - p[a], p[b] if sb > 0 else self.deep - p[b]
        t = high - p[self.axis] if self.up else p[self.axis]
        return (v, self.wide - u, t) if self.turned else (u, v, t)

    def gone(self, p, high):
        """Has this side cut the metal at these points away? By the map."""
        x, y, t = self.own(p, high)
        i, j = (np.clip((v / GRID).astype(int), 0, n - 1) for v, n in zip((x, y), self.map.shape))
        inside = (x > -0.01) & (y > -0.01) & (x < self.block[0] + 0.01) & (y < self.block[1] + 0.01)
        return (self.map[i, j] > t + 0.01) & inside

    def cuts(self, p, high):
        """The same for one point, by the moves and so without the steps of the map."""
        x, y, t = self.own(p, high)
        for x0, y0, z0, x1, y1, z1, r in self.moves:
            q = (x1 - x0) ** 2 + (y1 - y0) ** 2
            k = min(max(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / q, 0.0), 1.0) if q else 0.0
            if math.hypot(x - x0 - k * (x1 - x0), y - y0 - k * (y1 - y0)) < r and -min(z0, z1) > t + 0.01:
                return True
        return False


def sheet(face, along, inside, block):
    """x and y of points on a face: so far along it and so far within the block."""
    x, y, _ = block
    return {'x0': (inside, along), 'x1': (x - inside, along), 'y0': (along, inside), 'y1': (along, y - inside)}[face]


def spots(side, others, size, face=0.0, extra=0.0):
    """{face: (along, depth, in) or None} and the spot on top of the blank for one program. others: the sides that were cut before. size: of the part, along x, y and z.
    face, extra: mm of metal that still stand over and below the part."""
    from numpy.lib.stride_tricks import sliding_window_view as windows

    high = size[side.axis]
    whole = high + face + extra
    out = {}
    k = round(FLAT / GRID)
    for f in FACES:
        long = side.block[1 if f[0] == 'x' else 0]
        s, t, n = np.arange(GRID / 2, long, GRID), np.arange(GRID / 2, min(DEEPEST + FLAT, whole), GRID), np.arange(GRID / 2, min(FAR, side.block['xy'.index(f[0])] / 2), GRID)  # fmt: skip
        out[f] = None
        if len(s) <= 2 * k or len(t) <= 2 * k or not len(n):
            continue
        A, T, N = np.meshgrid(s, t, n, indexing='ij')
        p = side.body(*sheet(f, A, N, side.block), T - face, high)
        gone = np.zeros(A.shape, bool)
        for o in others:
            gone |= o.gone(p, size[o.axis])
        first = np.where(gone.all(2), 99.0, np.argmin(gone, 2) * GRID)
        w = windows(first, (2 * k + 1, 2 * k + 1))
        low, up = w.min((2, 3)), w.max((2, 3))
        # the stylus stands over the ball: nothing above may reach further out than the spot
        free = windows(np.minimum.accumulate(first, 1), (2 * k + 1, 2 * k + 1)).min((2, 3)) >= low
        ok = (low == up) & (low < 90) & free & (t[None, k : k + low.shape[1]] >= LEAST)
        if not ok.any():
            continue
        c = np.argwhere(ok)
        cost = low[ok] * 10 + t[c[:, 1] + k] + abs(s[c[:, 0] + k] - long / 2) * 0.02
        i, j = c[int(np.argmin(cost))]
        a, d, deep = float(s[i + k]), float(t[j + k]), float(low[i, j])
        if deep:  # the map knows the face to half a millimetre, the moves know it better
            at = lambda v: any(o.cuts(side.body(*sheet(f, a, v, side.block), d - face, high), size[o.axis]) for o in others)  # noqa: B023, E731  # fmt: skip
            lo, hi = deep - GRID, deep + GRID
            if at(hi) or not at(lo):
                continue
            while hi - lo > 0.004:
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if at(mid) else (lo, mid)
            deep = round(hi, 2)
        out[f] = round(a, 2), round(d, 2), deep
    x, y = (np.arange(GRID / 2, v, GRID) for v in side.block[:2])
    out['top'] = None
    if len(x) > 2 * k and len(y) > 2 * k:
        A, C = np.meshgrid(x, y, indexing='ij')
        gone = np.zeros(A.shape, bool)
        p = side.body(A, C, np.full(A.shape, 0.2 - face), high)
        for o in others:
            gone |= o.gone(p, size[o.axis])
        ok = ~windows(gone, (2 * k + 1, 2 * k + 1)).any((2, 3))
        if ok.any():
            c = np.argwhere(ok)
            near = out['x0'] or (side.block[1] / 2, 0, 0)  # close to the first touch from the side: a short way
            i, j = c[int(np.argmin(x[c[:, 0] + k] + abs(y[c[:, 1] + k] - near[0])))]
            out['top'] = float(x[i + k]), float(y[j + k])
    return out


def part(job):
    """Rows of all programs of one part. rows: those of sides.csv."""
    folder, rows = job
    S = {r['program']: Side(r['program'], folder) for r in rows}
    size = {}
    for s in S.values():
        for (axis, _), v in zip(s.view, (s.wide, s.deep)):
            size.setdefault(axis, v)
        if s.kind != 'f':  # its program knows the part with the metal below it
            size.setdefault(s.axis, s.block[2])
    out = []
    for r in rows:
        others = [S[q['program']] for q in rows if q is not r and int(q['stage']) <= int(r['stage'])]
        got = spots(S[r['program']], others, size, float(r['face']), float(r['extra']))
        out.append(line(r['program'], got))
    return out


def line(name, got):
    text = lambda q: ':'.join(f'{v:g}' for v in q) if q else ''  # noqa: E731
    return dict(program=name) | {f: text(got[f]) for f in (*FACES, 'top')}


def touches(r):
    """{face: (along, depth, in)} and top: (x, y) of a row of the table, without the faces that have no spot."""
    return {f: tuple(float(v) for v in r[f].split(':')) for f in (*FACES, 'top') if r[f]}


def planned():
    """{part: rows of sides.csv} of all parts that the cell can make."""
    out = collections.defaultdict(list)
    work_ = {r['program'] for r in work.table(HOME / 'data/work.csv') if float(r['seconds']) > 0}
    for r in work.table(HOME / 'data/sides.csv'):
        if not r['where'] and r['program'] in work_:
            out[r['program'].split('/')[0], r['part']].append(r)
    return out


def wrong(rows, size):
    """What is wrong with the table without the programs. size: {program: (x, y, z)} of the blanks."""
    out, have = [], {r['program']: r for r in rows}
    out += [f'{n} is not in the table' for n in size if n not in have]
    for n, r in have.items():
        if n not in size:
            out.append(f'{n} is not in the plan')
            continue
        x, y, z = size[n]
        for f, q in touches(r).items():
            if f == 'top':
                ok = 0 < q[0] < x and 0 < q[1] < y
            else:
                ok = 0 < q[0] < (y if f[0] == 'x' else x) and LEAST <= q[1] <= min(DEEPEST, z) and 0 <= q[2] < (x if f[0] == 'x' else y) / 2  # fmt: skip
            if not ok:
                out.append(f'{n}: the spot {r[f]} is not on the face {f}')
    return out


def sizes():
    L = planned()
    names = {r['program'] for R in L.values() for r in R}
    return {r['program']: tuple(float(r[k]) for k in 'xyz') for r in work.table(HOME / 'data/work.csv') if r['program'] in names}  # fmt: skip


def small(folder):
    """A block of 60 x 40 x 20 mm with some sides, each with a known answer. Writes its programs into this folder."""
    (folder / 'Mill/drilling').mkdir(parents=True)
    head = '(TEST)\n(OUTLINE, SIDE {}, BLOCK {} X {} X {})\n(T1 MILL 10 L 22)\nT1 M6\nG0 X-20. Y-20.\nG0 Z5.\n'

    def write(name, side, size, points, z):
        L = ''.join(f'G1 X{x} Y{y} Z{z} F600\n' for x, y in points)
        (folder / name).write_text(
            head.format(side, *size) + f'G0 X{points[0][0]} Y{points[0][1]}\nG0 Z{z}\n{L}G0 Z50.\nG91\n'
        )

    write('p_o_zp.nc', 'Z+', (60, 40, 20), [(-6, -4), (-6, 44)], -20.3)  # leaves the block as it is
    seen = []
    one = lambda n: Side(n, folder)  # noqa: E731
    size = {0: 60.0, 1: 40.0, 2: 20.0}
    top = one('p_o_zp.nc')
    write(
        'q_o_yn.nc', 'Y-', (60, 20, 40), [(-6, 0), (0, 0), (0, 20), (-6, 20)], -40.3
    )  # takes 5 mm off at the low end of x
    got = spots(top, [one('q_o_yn.nc')], size)
    seen.append(
        ('a raw face is touched below the edge', got['x1'] and got['x1'][2] == 0 and LEAST <= got['x1'][1] < LEAST + 1)
    )
    seen.append(('a face that another side has cut back by 5 mm', got['x0'] and abs(got['x0'][2] - 5) < 0.02))
    write(
        'q_o_yn.nc', 'Y-', (60, 20, 40), [(-6, 10), (12, 10)], -40.3
    )  # a slot through the end, 5 to 15 mm below the top
    got = spots(top, [one('q_o_yn.nc')], size)
    seen.append(('beside a slot at half height', got['x0'] and got['x0'][1] > 15 + FLAT - 0.6 and got['x0'][2] == 0))
    write('q_o_yn.nc', 'Y-', (60, 20, 40), [(-6, 3), (66, 3), (66, 17), (-6, 17), (-6, 10), (66, 10)], -40.3)
    got = spots(top, [one('q_o_yn.nc')], size)
    seen.append(('nothing is left of the part', got['x0'] is None and got['top'] is None))
    write(
        'q_o_yn.nc', 'Y-', (60, 20, 40), [(-6, 18), (12, 18), (12, 8), (-6, 8)], -40.3
    )  # only the uppermost 2 mm still reach out
    got = spots(top, [one('q_o_yn.nc')], size)
    seen.append(('metal above the spot reaches out', got['x0'] is None or got['x0'][2] == 0))
    write(
        'q_o_xn.nc', 'X-', (40, 20, 60), [(0, -6), (0, 26)], -60.3
    )  # 5 mm off at the low end of y, seen from the side as y1
    got = spots(top, [one('q_o_xn.nc')], size)
    seen.append(
        ('the axes of another side run the other way', got['y1'] and abs(got['y1'][2] - 5) < 0.02 and got['y0'][2] == 0)
    )
    got = spots(top, [], size, face=8.0)
    seen.append(('with 8 mm of metal over the part', got['x0'] and got['x0'][1] < LEAST + 1))
    return seen


def test():
    import copy
    import tempfile

    rows, size = work.table(HOME / 'data/touch.csv'), sizes()
    none = wrong(rows, size)
    print(f'faces.py: {len(none)} mistakes without a planted one', *none[:4], sep='\n  ')
    seen = []
    with tempfile.TemporaryDirectory() as d:
        for what, ok in small(pathlib.Path(d)):
            seen.append(bool(ok))
            print(f"  {'yes' if ok else 'NO '} {what}")
    n = next(i for i, r in enumerate(rows) if r['x0'] and r['top'])
    for what, change in (
        ('a program without a row', lambda L: L.pop(n)),
        ('a row that nobody plans', lambda L: L.append(dict(L[n], program='Outlines/other_o_zp.nc'))),
        ('a spot beside the blank', lambda L: L[n].update(x0='900:4:0')),
        ('a spot too deep for the probe', lambda L: L[n].update(x0=L[n]['x0'].split(':')[0] + ':60:0')),
        ('a spot on the edge', lambda L: L[n].update(x0=L[n]['x0'].split(':')[0] + ':0.5:0')),
        ('a spot on top beside the blank', lambda L: L[n].update(top='-3:5')),
    ):
        L = copy.deepcopy(rows)
        change(L)
        seen.append(len(wrong(L, size)) > len(none))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}")
    print(f'faces.py: {sum(seen)} of {len(seen)} right')
    return bool(none) or not all(seen)


def main():
    path = HOME / 'data/touch.csv'
    where = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--test' in sys.argv:
        return test()
    if not where:
        if '--check' not in sys.argv:
            return print(__doc__)
        bad = wrong(work.table(path), sizes())
        print(f'faces.py: {len(sizes())} programs, {len(bad)} wrong', *bad[:8], sep='\n  ')
        return bool(bad)
    folder = pathlib.Path(where[0])
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 4))) as ex:
        rows = [r for L in ex.map(part, [(folder, R) for _, R in sorted(planned().items())], chunksize=8) for r in L]
    rows.sort(key=lambda r: r['program'])
    old = not path.exists() or path.read_text(encoding='utf-8') != sides.table(rows)
    if '--check' not in sys.argv:
        path.write_text(sides.table(rows), encoding='utf-8', newline='')
    n = collections.Counter()
    for r in rows:
        n[f"{sum(bool(r[f]) for f in ('x0', 'x1'))} along x and {sum(bool(r[f]) for f in ('y0', 'y1'))} along y"] += 1
        n['with a face that an earlier side has cut'] += any(q[2] > 0 for f, q in touches(r).items() if f != 'top')
        n['nothing on top'] += not r['top']
    print(f'faces.py: {len(rows)} programs', *(f'{v} {k}' for k, v in n.most_common()), sep='\n  ')
    return old and '--check' in sys.argv


if __name__ == '__main__':
    sys.exit(main())
