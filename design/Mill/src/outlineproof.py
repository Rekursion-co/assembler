"""Plays the outline programs of the mill cell and compares what stays with the programs of the line. A second reader beside `verify mill proof`.

python design/Mill/src/outlineproof.py [DESIGN] [NAME ... | --new]  plays the programs of proof/ (of all, of these names, or those whose row is old) and writes data/proof.csv
python design/Mill/src/outlineproof.py --against [DESIGN]   plays them and compares with the rows that `verify mill proof` has written (reader: verify)
python design/Mill/src/outlineproof.py --check | --test     without programs: does the table fit work.csv? | plants faults in small programs
LongMill: the same for the long mill, with its own cutters and depths.

DESIGN: a design folder with the programs, which are held back (finding F04). work.py writes those of the cell. This reader shares no code with it and none with `verify`.
It takes the metal away on a grid. The end of a cut has to be what the program of the line leaves, seen as columns of metal: a second side may leave out what the first side has cut
already, and a block that was thicker for its clamps has to lose the rest first. Faults: a fast move through metal, a pass deeper than data/depths.csv allows,
a cutter with another size than in inputs/cutters.csv, a cut deeper than the cutter reaches, a block of another size than the plan has.
"""

import concurrent.futures as cf
import csv
import io
import math
import os
import pathlib
import re
import sys

import numpy as np

MILL = pathlib.Path(__file__).resolve().parents[1]
CELL = 'LongMill' if 'LongMill' in sys.argv[1:] or os.environ.get('CELL') == 'LongMill' else 'Mill'
HOME = MILL.parent / CELL
RESERVE = 0.7  # of the depth at which chatter begins, as in verify/src/models/chatter.rs
NAME = 'outlineproof.py'  # stands beside each row that this program has judged
WORD = re.compile(r'([A-Z])(-?\d*\.?\d+)')


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


CUTTERS = {r['id']: r for h in dict.fromkeys((MILL, HOME)) for r in rows(h / 'inputs/cutters.csv')}
DEPTHS = {(r['cutter'], r['metal']): RESERVE * float(r['d3']) for r in rows(HOME / 'data/depths.csv')}
FAST = next(float(r['value']) for r in rows(HOME / 'inputs/process.csv') if r['name'] == 'fast')


class Block:
    """A block as a map of depths. metal: '' for a program of the line, whose cutters are not looked at. above: mm that stand over the zero of the program."""

    def __init__(self, text, grid, metal='', above=0.0):
        self.size = tuple(float(v) for v in re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)', text).groups())
        face = re.search(r'FACE ([\d.]+)', text)
        self.face = float(face[1]) if face else 0.0  # mm that the program takes off before anything else
        self.grid, self.faults, self.seconds = grid, {}, 0.0
        n = [math.ceil(v / grid - 1e-9) for v in self.size[:2]]
        self.X, self.Y = ((np.arange(k) + 0.5) * grid for k in n)
        self.deep = np.full(n, -above, np.float32)
        self.metal, self.top = metal, -above
        self.thick = {}  # places where a pass is too deep, for each cutter
        self.too_far = {}
        self.play(text)
        for c, v in self.too_far.items():
            self.faults[f"{c}: {v:.1f} mm deep, it reaches {CUTTERS[c]['reach']}"] = 1
        for c, M in self.thick.items():  # a single cell is a foil that breaks off before it can push the cutter
            four = np.minimum.reduce([M[:-1, :-1], M[1:, :-1], M[:-1, 1:], M[1:, 1:]])
            if four.max(initial=0.0) > 0:
                self.faults[f'{c}: {float(four.max()):.2f} mm in one pass'] = 1

    def play(self, text):
        size, at, fast, feed = {}, (-20.0, -20.0, 50.0), True, 1.0
        r, most, reach, c = 0.0, None, 0.0, ''
        for line in text.splitlines():
            if line.startswith('(T') and line[2:3].isdigit():
                q = line.strip('()').split()
                size[q[0]] = float(q[-2]) if self.metal else float(q[2]), q[-1]
                continue
            if line.startswith('(') or line.startswith('%'):
                continue
            if line.startswith('G91'):
                break
            w = WORD.findall(line)
            to = list(at)
            moves = False
            for k, v in w:
                if k == 'T':
                    dia, c = size[f'T{int(float(v))}']
                    r = dia / 2
                    if self.metal:
                        have = CUTTERS.get(c)
                        if have is None or abs(float(have['dia']) - dia) > 1e-6:
                            self.faults[f'{c}: named {dia:g} mm, which the cell does not have'] = 1
                            most, reach = None, 1e9
                            continue
                        most, reach = DEPTHS.get((c, self.metal)), float(have['reach'])
                elif k == 'G' and float(v) in (0.0, 1.0):
                    fast = float(v) == 0.0
                elif k == 'F':
                    feed = float(v) / 60
                elif k in 'XYZ':
                    to['XYZ'.index(k)], moves = float(v), True
            if moves:
                self.move(at, to, fast, feed, r, most, reach, c)
                at = tuple(to)

    def move(self, a, b, fast, feed, r, most, reach, c):
        whole = math.dist(a, b)
        if whole < 1e-9:
            return
        self.seconds += whole / (FAST if fast else feed)
        low = min(a[2], b[2])
        if low >= -self.top - 1e-9:  # above everything that could stand there
            return
        if self.metal and -low - self.face > reach + 0.02:
            self.too_far[c] = max(self.too_far.get(c, 0.0), -low - self.face)
        n = max(
            1, math.ceil(math.dist(a[:2], b[:2]) / (6 * r))
        )  # a long slanting way in pieces, so that the boxes stay small
        for i in range(n):
            p, q = ([u + (v - u) * k / n for u, v in zip(a, b)] for k in (i, i + 1))
            if min(p[2], q[2]) < -self.top:
                self.piece(p, q, fast, r, most, c)

    def piece(self, a, b, fast, r, most, c):
        g = self.grid
        i0, i1 = (np.searchsorted(self.X, v) for v in (min(a[0], b[0]) - r, max(a[0], b[0]) + r))
        j0, j1 = (np.searchsorted(self.Y, v) for v in (min(a[1], b[1]) - r, max(a[1], b[1]) + r))
        if i0 >= i1 or j0 >= j1:
            return
        x, y = self.X[i0:i1, None] - a[0], self.Y[None, j0:j1] - a[1]
        dx, dy, dz = (v - u for u, v in zip(a, b))
        q = dx * dx + dy * dy
        if q:
            t = np.clip((x * dx + y * dy) / q, 0.0, 1.0)
            off = (x - t * dx) ** 2 + (y - t * dy) ** 2
            z = -(a[2] + dz * t) if dz else -a[2]
        else:
            off, z = x * x + y * y, -min(a[2], b[2])
        D = self.deep[i0:i1, j0:j1]
        step = np.where(off <= r * r, z - D, 0.0)
        if step.max(initial=0.0) <= 0.0:
            return
        if self.metal:
            if fast and (step[off < max(r - 0.12, 0.0) ** 2] > 0.02).any():
                self.faults[f'{c}: fast move into the metal'] = 1
            if most is not None and not fast:
                deep = (step > most + 0.02) & (off < max(r - 1.5 * g, 0.0) ** 2)
                if deep.any():
                    M = self.thick.setdefault(c, np.zeros_like(self.deep))[i0:i1, j0:j1]
                    np.maximum(M, np.where(deep, step, 0.0), out=M)
        np.maximum(D, D + np.maximum(step, 0.0), out=D)


def mirrored(D, turned):
    """The map of the other side, as this side sees it. Both programs of an axis have their x and y along the same edges, and one of them runs backwards: x if the line has turned the block."""
    return D[::-1] if turned else D[:, ::-1]


def differ(old, new, grid):
    """mm3 that the new solid has less and more than the old one. Each is (depth from the top, depth from below as seen from above), and what is left between them. Cells beside a wall do not count."""
    high = [np.maximum(q[2] - q[0] - q[1], 0.0) for q in (old, new)]
    top = [np.where(h > 0, q[0], q[2]) for q, h in zip((old, new), high)]  # an empty column has no top
    wall = np.zeros(high[0].shape, bool)
    for M in (top[0], high[0]):
        for ax in (0, 1):
            d = np.abs(np.diff(M, axis=ax)) > 0.05
            a, b = [slice(None)] * 2, [slice(None)] * 2
            a[ax], b[ax] = slice(1, None), slice(None, -1)
            wall[tuple(a)] |= d
            wall[tuple(b)] |= d
    by = np.where(wall, 0.0, high[0] - high[1])
    return tuple(float(v[v > 0.1].sum()) * grid * grid for v in (by, -by))


def grid_of(size):
    long = max(size[:2])
    return 0.4 if long > 800 else 0.25 if long > 200 else 0.15


def pair(folder, name, text):
    """(program of the line for the other side, was it cut first?) for a program that says AFTER the other one."""
    m = re.search(r'AFTER ([\w.-]+\.NC)', text, re.I)
    if not m:
        return None
    other = name[:-4] + ('n' if name[-4] == 'p' else 'p') + '.nc'
    if m[1].lower() != other.lower():
        raise ValueError(f'{name} comes after {m[1]}, which is not its other side')
    return other


def one(job):
    """A row of proof.csv for one program. What a coarse grid finds too much gets a closer look."""
    size = float(job[1]['x']), float(job[1]['y'])
    out = on_grid(job, grid_of(size))
    return on_grid(job, 0.1 if grid_of(size) > 0.2 else 0.07) if float(out['over_mm3']) > 5 else out


def on_grid(job, grid):
    folder, r, above = job
    folder, name = pathlib.Path(folder), r['program'].split('/')[-1]
    text = (folder / CELL / 'proof' / name).read_text(encoding='ascii', errors='replace')
    if (
        '_f_' in name
    ):  # a clamping that only takes the rest off: the line has no program for it, and what stays is a flat block
        size = [float(v) for v in re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)', text).groups()]
        line = f"(BLOCK {size[0]:g} X {size[1]:g} X {size[2] - float(re.search(r'FACE ([\d.]+)', text)[1]):g})\n"
    else:
        line = (folder / 'Outlines' / name).read_text(encoding='ascii', errors='replace')
    new, old = Block(text, grid, r['metal'], above), Block(line, grid)
    if new.faults or new.thick:  # a closer look, also where only single cells of the grid were too deep
        closer = Block(text, 0.1 if grid > 0.2 else 0.07, r['metal'], above)
        new.faults = {k: 1 for k in closer.faults}
    faults = list(new.faults)
    if any(abs(a - float(r[k])) > 0.06 for a, k in zip(new.size, 'xyz')):
        faults.append(f"the block is {' x '.join(f'{v:g}' for v in new.size)} mm, and work.csv has another one")
    below = np.zeros_like(old.deep)
    high = old.size[2]
    if other := pair(folder, name, text):
        q = Block((folder / 'Outlines' / other).read_text(encoding='ascii', errors='replace'), grid)
        below = mirrored(q.deep, ' TURNED, BLOCK ' in line)
    over, left = differ((np.maximum(old.deep, 0), below, high), (np.maximum(new.deep - new.face, 0), below, high), grid)
    flat = float((new.deep < new.face - 0.02).sum()) * grid * grid if new.face else 0.0
    if flat > 1.0:
        faults.append(f'{flat:.0f} mm2 of the face are not cut down')
    cut = float(np.maximum(old.deep, 0).sum()) * grid * grid
    return dict(program=r['program'], metal=r['metal'], cut_mm3=f'{cut:.0f}', over_mm3=f'{over:.1f}', left_mm3=f'{left:.1f}', played_s=f'{new.seconds:.0f}', plan_s=r['seconds'], faults=' and '.join(sorted(faults)), reader=NAME, high=r['z'])  # fmt: skip


def wanted(names=()):
    out = [r for r in rows(HOME / 'data/work.csv') if r['kind'] == 'outline' and float(r['seconds']) > 0]
    return [r for r in out if not names or r['program'].split('/')[-1] in names]


def table(L):
    s = io.StringIO()
    w = csv.DictWriter(s, list(L[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(L)
    return s.getvalue()


def run(folder, W, above=0.0):
    W = sorted(W, key=lambda r: -float(r['seconds']))
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 4))) as ex:
        return sorted(ex.map(one, [(str(folder), r, above) for r in W], chunksize=2), key=lambda r: r['program'].split('/')[-1])  # fmt: skip


def against(folder, names=()):
    """Both readers beside each other, on the programs as they lie there."""
    have = {r['program']: r for r in rows(HOME / 'data/proof.csv') if r.get('reader', 'verify') == 'verify'}
    R = run(folder, [r for r in wanted(names) if r['program'] in have])
    f = lambda r, k: float(r[k])  # noqa: E731
    print(f'{len(R)} programs. Sums of both readers, this one first')
    for k in ('cut_mm3', 'over_mm3', 'left_mm3', 'played_s'):
        a, b = sum(f(r, k) for r in R), sum(f(have[r['program']], k) for r in R)
        worst = max(
            R, key=lambda r: abs(f(r, k) - f(have[r['program']], k)) / max(20.0, f(r, 'cut_mm3') * 0.01, f(r, k))
        )
        print(
            f"  {k}: {a:.0f} and {b:.0f}. Farthest apart: {worst['program']}, {worst[k]} and {have[worst['program']][k]}"
        )
    for word in ('fast move', 'in one pass'):
        a, b = {r['program'] for r in R if word in r['faults']}, {r['program'] for r in R if word in have[r['program']]['faults']}  # fmt: skip
        print(f'  {word}: {len(a)} and {len(b)}, both {len(a & b)}', *sorted(a ^ b)[:4])
    print('  only this reader sees:', *sorted({r['faults'] for r in R if r['faults'] and not have[r['program']]['faults']})[:6])  # fmt: skip
    return R


# --- planted faults, in a small block that no real program knows
def small(
    size=(60.0, 40.0, 20.0),
    deep=6.0,
    step=1.0,
    tool='MILL 10 E10',
    face=0.0,
    after='',
    skip=(),
    fast_at=None,
    extra=0.0,
):
    """A step of 8 mm round a block, cut in layers. As work.py writes it."""
    X, Y, Z = size
    t = [f'(OUTLINE, BLOCK {X:g} X {Y:g} X {Z:g}{f", FACE {face:g}" if face else ""})', *([f'(AFTER {after})'] if after else []), 'G17 G21 G40 G49 G80 G90']  # fmt: skip
    t += [f'(T1 {tool})', 'T1 M6', 'S9000 M3', 'G0 G54 X-20. Y-20.', 'G43 H1 Z10. M8']
    z = 0.0
    while z < face - 1e-9:
        z = min(face, z + step)
        for k in range(math.ceil((Y + 8) / 8)):
            y = min(Y, 8.0 * k)
            t += ['G0 Z5.', f'G0 X-7. Y{y:g}', f'G0 Z{-z:g}', f'G1 X{X + 7:g} F3000']
    n = 0
    while z < face + deep + extra - 1e-9:
        z, n = min(face + deep + extra, z + step), n + 1
        if n in skip:
            continue
        ring = [(3, 3), (X - 3, 3), (X - 3, Y - 3), (3, Y - 3), (3, 3)]
        t += ['G0 Z5.', 'G0 X-7. Y3.', f'G0 Z{-z:g}', f'G1 X3. F{3000}'] + [f'G1 X{a:g} Y{b:g}' for a, b in ring[1:]]
        if n == fast_at:
            t += [f'G0 X{X / 2:g} Y{Y / 2:g}']
    return '\n'.join([*t, 'G0 Z5.', 'M9', 'G0 Z50. M5', 'G91 G28 Z0', 'M30', ''])


def judged(new, line, metal='steel', above=0.0, size=(60.0, 40.0, 20.0), other=''):
    """one() for texts instead of files."""
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / CELL / 'proof').mkdir(parents=True)
        (d / 'Outlines').mkdir()
        (d / CELL / 'proof/part_o_zn.nc').write_text(new)
        (d / 'Outlines/part_o_zn.nc').write_text(line)
        (d / 'Outlines/part_o_zp.nc').write_text(other or line)
        r = dict(program='Outlines/part_o_zn.nc', metal=metal, seconds='1', **dict(zip('xyz', map(str, size))))
        return one((str(d), r, above))


def test():
    line = small(step=1.5)
    raw = (60.0, 40.0, 25.0)
    cases = {  # what, program, what the block is, which column has to speak
        'nothing wrong': (small(), {}, ''),
        'nothing wrong, and 5 mm are faced off first': (small(size=raw, face=5.0), dict(size=raw), ''),
        'a pass that is too deep': (small(step=6.0), {}, 'in one pass'),
        'a fast move through metal': (small(fast_at=6), {}, 'fast move'),
        'a cutter that is wider than its name says': (small(tool='MILL 12 E10'), {}, 'does not have'),
        'a cutter that the cell does not have': (small(tool='MILL 10 E11'), {}, 'does not have'),
        'a missing layer at the end': (small(skip=(6,)), {}, 'left'),
        'a missing layer in the middle': (small(step=2.0, skip=(2,)), {}, 'in one pass'),
        '1 mm too deep': (small(extra=1.0), {}, 'over'),
        'a block 3 mm thicker than the program thinks': (small(), dict(above=3.0), 'in one pass'),
        'a block 5 mm thicker, and nobody faces it off': (small(), dict(size=raw), 'work.csv has another one'),
        'a face that is not cut down everywhere': (re.sub(r'G0 X-7. Y16\nG0 Z-5\nG1 X67 F3000\n', '', small(size=raw, face=5.0)), dict(size=raw), 'face are not cut down'),  # fmt: skip
        'deeper than the cutter reaches': (small(size=(60.0, 40.0, 40.0), deep=30.0), dict(size=(60.0, 40.0, 40.0)), 'it reaches'),
        'the second side leaves out what the first one has not cut': (small(deep=3.0, after='part_o_zp.nc'), {}, 'left'),
        'the second side leaves out what the first one has cut': (small(deep=3.0, after='part_o_zp.nc'), dict(other=small(deep=17.0)), ''),  # fmt: skip
    }  # fmt: skip
    seen = []
    for what, (text, more, want) in cases.items():
        q = judged(text, line, **more)
        said = (
            q['faults'] + (' over' if float(q['over_mm3']) > 5 else '') + (' left' if float(q['left_mm3']) > 20 else '')
        )
        seen.append(want in said if want else not said)
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {said.strip() or 'nothing'}")
    print(f'outlineproof.py: {sum(seen)} of {len(seen)} right')
    return not all(seen)


def main():
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    words = [a for a in sys.argv[1:] if not a.startswith('--') and a != 'LongMill']
    if '--test' in flags:
        return test()
    path = HOME / 'data/proof.csv'
    names = {w for w in words if w.endswith('.nc')}
    folder = pathlib.Path(next((w for w in words if w not in names), HOME.parent))
    if '--against' in flags:
        R = against(folder, names)
        if save := os.environ.get('SAVE'):  # the rows of this reader, to look at them
            pathlib.Path(save).write_text(table(R), encoding='utf-8', newline='')
        return 0
    have = {r['program']: r for r in rows(path)}
    W = {r['program']: r for r in wanted()}
    old = [n for n, r in W.items() if n not in have or have[n]['plan_s'] != r['seconds']]  # fmt: skip
    # a row without a height is of the time when no block was thicker
    old += [n for n, r in W.items() if n not in old and abs(float(have[n].get('high') or float(r['z']) - float(r['face']) - float(r['extra'])) - float(r['z'])) > 0.01]  # fmt: skip
    if '--check' in flags:
        bad = old + [n for n in have if n not in W]
        own = sum(r.get('reader') == NAME for r in have.values())
        print(f'outlineproof.py: {len(have)} programs, {own} judged by this reader and not by verify, {len(bad)} old', *bad[:6], sep='\n  ')  # fmt: skip
        return bool(bad)
    if '--new' in flags:
        names = {n.split('/')[-1] for n in old} or {'nothing'}
    R = run(folder, wanted(names))
    keep = {n: r for n, r in have.items() if n in W} if names else {}
    for n, r in keep.items():
        r.setdefault('reader', 'verify')
        r['high'] = r.get('high') or W[n]['z']
    L = sorted((keep | {r['program']: r for r in R}).values(), key=lambda r: r['program'].split('/')[-1])
    path.write_text(table(L), encoding='utf-8', newline='')
    bad = [r for r in R if r['faults'] or float(r['over_mm3']) > 5]
    print(f'{len(R)} programs played, {len(bad)} with a fault')
    for r in bad[:12]:
        print('  ', r['program'], r['faults'], r['over_mm3'])
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
