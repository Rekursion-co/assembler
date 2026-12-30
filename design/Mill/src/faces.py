"""Where can the probe touch a blank before a program begins? Writes data/touch.csv.

python design/Mill/src/faces.py DESIGN [--check]   DESIGN: a design folder with the milling programs of the line and of the cell (finding F04)
python design/Mill/src/faces.py --check | --test   without them: does the table fit work.csv? | small blocks with known answers
LongMill: the same for the long mill. The ends of long bars are drilled from the side: their spots are in data/touch_ends.csv, see design/Control/ends.py. `up` is the side of the end, in the frame of its program,
that looks up on the bed. There the probe comes along the end and not from above it, so each spot lies near this upper side.
A bar that is longer than the bed comes twice, the second time turned end for end (data/halves.csv). Then its other end lies in front, and data/touch_halves.csv has a spot on top near that one.

A person puts a blank against its bar, and nobody knows to a tenth of a millimetre where it stands along the pallet. So the probe touches it at both ends and once across, and once from above:
a blank that is thicker than the list says would be cut with a pass that is too deep. But a blank is no block any more when its second side comes. The earlier sides have cut steps and holes
into the faces that the probe has to meet. This script takes away what all other sides of the same or an earlier stage have cut (sides.csv) and looks for a flat spot on each face.

x0, x1, y0, y1: the faces at the low and at the high end of x and of y of the program. along:depth:in, in mm: the place along the face, how far the middle of the ball stands below the top
of the blank, and how far the face lies within the block there, because an earlier side has cut the outside off. Empty: no flat spot, for example on a round part.
A thin sheet has no room for the ball below its edge: there depth is less than 0, the ball meets the edge itself, and `in` counts how far it goes past the edge.
top: x:y of a spot on the face from above, or x:y:depth if the uppermost face has no room for the ball and it goes down on a step.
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
from space import probing  # of the control program

HOME, CELL = sides.HOME, sides.CELL
sys.path[:0] = [str(HOME.parent / 'src')]
VIEW = sides.VIEW
GRID = 0.5  # mm
P = {r['name']: float(r['value']) for r in work.table(work.HOME / 'inputs/process.csv')}
PROBE = next(r for r in work.table(work.HOME / 'inputs/cutters.csv') if r['kind'] == 'probe')
BALL = float(PROBE['dia']) / 2
HEADS = [r['id'] for r in work.table(HOME / 'inputs/heads.csv')] if CELL == 'LongMill' else []
LEAST = (
    1.5  # mm of the middle of the ball below the top, and there it meets the face: a burr or a rounded edge is no face
)
OVER = 0.4  # mm of the middle of the ball over the edge of a thin sheet, for which the ball stands as low as the board allows. It still meets the edge, 0.05 mm farther in
DEEPEST = float(PROBE['reach']) - BALL - 3.0  # then the body of the probe comes too close to the top
FAR = 40.0  # mm within the block. No outline leaves so much round a part
BAR = space.process()['probe_bar']  # mm over the board, below it the ball may meet a bar
FLAT = 1.0  # mm to each side where the ball meets the same face, because a blank does not stand exactly at its place
SAME = 0.05  # mm between the touches there
ROUND = 0.5  # the same up and down: there it only moves by as much as the plate is thicker
ENDS = {r['program'] for r in work.table(HOME / 'data/work.csv') if r.get('stands') == 'end' and float(r['seconds'])}
STANDS = {
    r['program'] for r in work.table(HOME / 'data/work.csv') if r.get('stands', 'bed') in ('bed', 'pit')
}  # on the table, with the spindle above
TWICE = {r['program'] for r in work.table(HOME / 'data/work.csv') if CELL == 'LongMill' and r['stands'] == 'bed' and float(r['x']) > space.process(CELL)['length_holes']}  # fmt: skip
NAME = re.compile(r'_(?:([ohf])_)?([xyz])([pn])\.(?:nc|holes)$')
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
        # the letter says which way the tool goes: with n it comes from the high end of the axis
        self.name, self.kind, self.axis, self.up = name, m[1] or 'h', 'xyz'.index(m[2]), m[3] == 'n'
        self.view = VIEW[m[2], m[3]]
        path = folder / CELL / 'proof' / name.split('/')[-1] if self.kind == 'f' else folder / name
        if name.endswith('.holes'):  # the light frame has no program of the line
            import jobs

            path = jobs.found(folder / CELL, name)
        text = path.read_text(encoding='ascii', errors='replace')
        self.block = [float(v) for v in re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)', text).groups()]
        self.turned = work.is_turned(text)
        self.wide, self.deep = self.block[1::-1] if self.turned else self.block[:2]
        if self.kind == 'o':
            q = Cuts(text)
            self.map, self.moves = q.deep, q.moves
        elif self.kind == 'h':
            self.map, self.moves = self.holes(folder, text)
        else:  # it only takes off what stands over the part
            self.map, self.moves = np.zeros([math.ceil(v / GRID - 1e-9) for v in self.block[:2]], np.float32), []

    def holes(self, folder, text):
        import jobs

        D, moves = np.zeros([math.ceil(v / GRID - 1e-9) for v in self.block[:2]], np.float32), []
        X, Y = ((np.arange(k) + 0.5) * GRID for k in D.shape)
        if (
            self.name in sides.DRILLS and self.name not in STANDS and not self.name.endswith('.holes')
        ):  # an angle head or a person makes them, as the program of the line says
            for (_, d), _, way, cycles in work.read(text)[1]:
                moves += [(x, y, 2.0, x, y, low, d / 2 + (more[0] if more else 0.0)) for x, y, _, low, *more in cycles]
            return self.drawn(D, X, Y, moves)
        path = jobs.found(folder / CELL, self.name)
        # a program that first takes metal off counts from the raw face, and the part begins below it
        up = re.search(r'\(FACE ([\d.]+)\)', path.read_text(encoding='ascii', errors='replace'))
        up = float(up[1]) if up else 0.0
        for b in jobs.gcode(path, {**space.moves(CELL).cutters, **dict.fromkeys(HEADS)})[1]:
            way = [(x, y, z + up) for x, y, z, *_ in b['way']]
            new = {
                (*(round(v, 2) for v in (*p, *q)), b['wide'] / 2)
                for p, q in zip(way[:1] + way, way)
                if min(p[2], q[2]) < -0.005  # rounded in the program
            }
            moves += new
        return self.drawn(D, X, Y, moves)

    def drawn(self, D, X, Y, moves):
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


def spots(side, others, size, face=0.0, extra=0.0, up=None, far=False):
    """{face: (along, depth, in) or None} and the spot on top of the blank for one program. others: the sides that were cut before. size: of the part, along x, y and z.
    face, extra: mm of metal that still stand over and below the part. up: y0 or y1 for the end of a bar that lies on its other side. There all spots have to be as near to this side as the stylus is long.
    far: the spot on top belongs near the high end of x and not near the low one.
    """
    from numpy.lib.stride_tricks import sliding_window_view as windows

    high = size[side.axis]
    whole = high + face + extra
    out = {}
    k, h = round(FLAT / GRID), round(ROUND / GRID)
    lowest = whole - probing.ABOVE - BALL  # the middle of the ball stands no lower than this
    thin = (
        lowest < LEAST + 2 * GRID
    )  # then the ball has one height: as low as it may, or just over the edge. A sheet of less than 2 mm has none
    if thin:
        h = 0

    def solid(p, t):
        """Is there metal at these points of the part, t below the top of the blank?"""
        gone = (t < 0) | (t > whole)
        for o in others:
            gone |= o.gone(p, size[o.axis])
        return ~gone

    def exact(there, deep):
        """Where the metal really begins on a line that goes into the blank. there: mm on this line -> point of the part. The map knows it to half a millimetre, the moves know it better."""
        at = lambda v: any(o.cuts(there(v), size[o.axis]) for o in others)  # noqa: E731
        if deep <= 0 and not at(0.01):
            return 0.0
        lo, hi = max(deep - GRID, 0.0), deep + GRID
        if at(hi) or not at(lo):
            return None
        while hi - lo > 0.004:
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if at(mid) else (lo, mid)
        return hi

    near_up = lambda y: (
        np.asarray(y) if up == 'y0' else side.block[1] - np.asarray(y)
    )  # noqa: E731. mm below the upper side of a lying bar

    for f in FACES:
        out[f] = None
        if up and f[0] == 'y' and f != up:
            continue  # that one lies on the strips
        long = side.block[1 if f[0] == 'x' else 0]
        s = np.arange(GRID / 2, long, GRID)
        t = np.array([lowest]) if thin else np.arange(GRID / 2, min(DEEPEST + ROUND, whole), GRID)
        n = np.arange(GRID / 2, min(FAR, side.block['xy'.index(f[0])] / 2), GRID)
        if len(s) <= 2 * k or len(t) <= 2 * h or not len(n):
            continue
        A, T, N = np.meshgrid(s, t, n, indexing='ij')
        if thin:  # the edge of the sheet, and how far the ball goes past it
            T = np.clip(T, 0.05, whole - 0.05)
        got = solid(side.body(*sheet(f, A, N, side.block), T - face, high), T)
        first = np.where(got.any(2), np.argmax(got, 2) * GRID, 99.0)
        meets = touched(first) if lowest >= -OVER else np.full(first.shape, 99.0)
        w = windows(meets, (2 * k + 1, 2 * h + 1))
        low, last = w.min((2, 3)), w.max((2, 3))
        # the stylus stands over the ball and is thinner: nothing above may reach further out than the spot
        wide = 2 * (k + 2) + 1
        above = np.pad(np.minimum.accumulate(first, 1), ((k + 2 - k, k + 2 - k), (0, 0)), constant_values=99.0)
        free = windows(above, (wide, 2 * h + 1)).min((2, 3)) >= np.floor(low / GRID) * GRID
        mid = t[None, h : h + low.shape[1]]
        ok = (last - low <= SAME) & (low < 90) & free & (thin | (mid >= LEAST) & (mid <= lowest))
        if up:  # nothing that stands out may be over the ball
            ok &= low <= SAME
        if up and f[0] == 'x':
            deep = near_up(s[k : k + low.shape[0]])
            ok &= ((deep >= LEAST) & (deep <= DEEPEST))[:, None]
        c = np.argwhere(ok)
        if not len(c):
            continue
        cost = low[ok] * 10 + mid[0, c[:, 1]] + (near_up(s[c[:, 0] + k]) if up and f[0] == 'x' else abs(s[c[:, 0] + k] - long / 2) * 0.02)  # fmt: skip
        for q in np.argsort(cost, kind='stable')[:6]:
            i, j = c[q]
            a, d, more = float(s[i + k]), float(t[j + h]), float(low[i, j])
            into = BALL - math.sqrt(BALL**2 - d * d) if d < 0 else 0.0
            line = lambda a_: lambda v: side.body(
                *sheet(f, a_, v, side.block), max(d, 0.05) - face, high
            )  # noqa: B023, E731
            deep = [exact(line(a_), more) for a_ in (a, a - FLAT, a + FLAT)] if others else [0.0]  # fmt: skip
            if None not in deep and max(deep) - min(deep) <= SAME:
                out[f] = round(a, 2), round(d, 2), round(deep[0] + into, 2)
                break
    out['top'] = None
    x, y = (np.arange(GRID / 2, v, GRID) for v in side.block[:2])
    if len(x) > 2 * k and len(y) > 2 * k:
        A, C = np.meshgrid(x, y, indexing='ij')
        near = out['x0'] or (side.block[1] / 2, 0, 0)  # close to the first touch from the side: a short way
        end = side.block[0] if far else 0.0
        skin = np.full(A.shape, 0.2)
        flat = windows(solid(side.body(A, C, skin - face, high), skin), (2 * k + 1, 2 * k + 1)).all((2, 3))
        if up:
            deep = near_up(y[k : k + flat.shape[1]])
            flat = flat & ((deep >= LEAST) & (deep <= DEEPEST))[None]
        # over a low blank the ball comes below the bars, which stand beside it on two sides, and a bar needs its room
        if whole - probing.BEYOND < BAR and not up:
            room = [np.minimum(q[k : k + n], v - q[k : k + n]) >= BALL + probing.SIDE - 1e-9 for q, n, v in zip((x, y), flat.shape, side.block)]  # fmt: skip
            both = room[0][:, None] & room[1][None]
            across = room[1][None] if side.block[0] >= side.block[1] else room[0][:, None]
            flat = next((q for q in (flat & both, flat & across) if q.any()), flat)
        if flat.any():
            c = np.argwhere(flat)
            i, j = c[int(np.argmin(abs(end - x[c[:, 0] + k]) + abs(y[c[:, 1] + k] - near[0])))]
            out['top'] = float(x[i + k]), float(y[j + k])
        elif len(x) * len(y) < 1e5 and not up:  # down on a step, as far as stylus and body let it
            n = np.arange(GRID / 2, min(DEEPEST, whole), GRID)
            A, C, N = np.meshgrid(x, y, n, indexing='ij')
            got = solid(side.body(A, C, N - face, high), N)
            first = np.where(got.any(2), np.argmax(got, 2) * GRID, 99.0)
            w = windows(touched(first), (2 * k + 1, 2 * k + 1))
            low, last = w.min((2, 3)), w.max((2, 3))
            c = np.argwhere((last - low <= SAME) & (low < 90) & (low == first[k : k + low.shape[0], k : k + low.shape[1]]))  # fmt: skip
            cost = low[tuple(c.T)] * 10 + abs(end - x[c[:, 0] + k]) + abs(y[c[:, 1] + k] - near[0])
            for q in np.argsort(cost, kind='stable')[:6]:
                i, j = c[q]
                a, b = float(x[i + k]), float(y[j + k])
                line = lambda a_, b_: lambda v: side.body(a_, b_, v - face, high)  # noqa: E731
                deep = [exact(line(a + p, b + q_), float(low[i, j])) for p, q_ in ((0, 0), (-FLAT, 0), (FLAT, 0), (0, -FLAT), (0, FLAT))]  # fmt: skip
                if None not in deep and max(deep) - min(deep) <= SAME:
                    out['top'] = (a, b, round(deep[0], 2)) if deep[0] > 0.01 else (a, b)
                    break
    return out


def touched(first):
    """How far the ball goes in until it meets something, for its middle over each point of the map. first: mm to the first metal there."""
    n = int(BALL / GRID)
    big = np.pad(first, n, constant_values=99.0)
    out = np.full(first.shape, 99.0)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if (d := math.hypot(i, j) * GRID) <= BALL:
                part_ = big[n + i : n + i + first.shape[0], n + j : n + j + first.shape[1]]
                np.minimum(out, part_ + BALL - math.sqrt(max(BALL**2 - d * d, 0.0)), out=out)
    return out


def part(job):
    """Rows of all programs of one part. rows: those of sides.csv."""
    folder, rows = job
    S = {r['program']: Side(r['program'], folder) for r in rows}
    size = {}
    for s in S.values():
        if s.kind != 'f':  # its program knows the part with the metal that comes off
            for (axis, _), v in zip(s.view, (s.wide, s.deep)):
                size.setdefault(axis, v)
            size.setdefault(s.axis, s.block[2])
    out = []
    for r in rows:
        others = [S[q['program']] for q in rows if q is not r and int(q['stage']) <= int(r['stage'])]
        if r['program'] in ENDS:
            out += [
                line(r['program'], spots(S[r['program']], others, size, up=up)) | dict(up=up) for up in ('y0', 'y1')
            ]
            continue
        got = spots(S[r['program']], others, size, float(r['face']), float(r['extra']))
        out.append(line(r['program'], got))
        if r['program'] in TWICE:
            got = spots(S[r['program']], others, size, float(r['face']), float(r['extra']), far=True)
            out.append(line(r['program'], got) | dict(half=2))
    return out


def line(name, got):
    text = lambda q: ':'.join(f'{v:g}' for v in q) if q else ''  # noqa: E731
    return dict(program=name) | {f: text(got[f]) for f in (*FACES, 'top')}


def touches(r):
    """{face: (along, depth, in)} and top: (x, y) or (x, y, depth) of a row of the table, without the faces that have no spot."""
    return {f: tuple(float(v) for v in r[f].split(':')) for f in (*FACES, 'top') if r[f]}


def planned():
    """{part: rows of sides.csv} of all parts that the cell can make."""
    out = collections.defaultdict(list)
    work_ = {r['program']: r for r in work.table(HOME / 'data/work.csv') if float(r['seconds']) > 0 and (r['program'] in STANDS or r['program'] in ENDS)}  # fmt: skip
    known = work.table(HOME / 'data/sides.csv')
    for r in known:
        if not r['where'] and r['program'] in work_:
            out[r['part']].append(r)
    for n in work_.keys() - {
        r['program'] for r in known
    }:  # tubes and panels of the light frame, which come with their outside finished
        out[work_[n]['part']].append(dict(program=n, part=work_[n]['part'], stage='4', face='0', extra='0'))
    return {k: sorted(L, key=lambda r: r['program']) for k, L in out.items()}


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
                ok = 0 < q[0] < x and 0 < q[1] < y and (len(q) < 3 or 0 < q[2] < min(DEEPEST, z))
            else:
                ok = 0 < q[0] < (y if f[0] == 'x' else x) and -OVER <= q[1] <= min(DEEPEST, z) and (q[1] >= LEAST or z < LEAST + BALL + probing.ABOVE + 2 * GRID) and 0 <= q[2] < (x if f[0] == 'x' else y) / 2  # fmt: skip
            if not ok:
                out.append(f'{n}: the spot {r[f]} is not on the face {f}')
    return out


def wrong_ends(rows, size):
    """The same for the ends of bars. size: {program: (x, y, z)} of the ends that an angle head drills."""
    out, seen = [], collections.Counter((r['program'], r['up']) for r in rows)
    out += [f'{n} is not in the table with its side {up} up' for n in size for up in ('y0', 'y1') if seen[n, up] != 1]
    for r in rows:
        if r['program'] not in size:
            out.append(f"{r['program']} is not in the plan")
            continue
        x, y, z = size[r['program']]
        for f, q in touches(r).items():
            high = q[1] if f == 'top' else q[0]
            under = high if r['up'] == 'y0' else y - high
            if f[0] == 'y' and f != r['up']:
                out.append(f"{r['program']}: {f} lies on the strips when {r['up']} looks up")
            elif f[0] != 'y' and not LEAST - 1e-6 <= under <= DEEPEST + 1e-6:
                out.append(f"{r['program']}: {f} is touched {under:g} mm below the upper side")
            elif f != 'top' and not 0 < q[1] <= DEEPEST + ROUND or f == 'top' and not 0 < q[0] < x:
                out.append(f"{r['program']}: {f} has a spot beside the bar")
    return out


def blanks():
    """{program: (x, y, z)} of all blanks of the plan."""
    names = {r['program'] for R in planned().values() for r in R}
    return {r['program']: tuple(float(r[k]) for k in 'xyz') for r in work.table(HOME / 'data/work.csv') if r['program'] in names}  # fmt: skip


def twice_size():
    return {n: q for n, q in blanks().items() if n in TWICE}


def wrong_halves(rows, size):
    """The same for the second halves. size: of the bars that come twice. Its spot on top and its end have to lie in the half that is on the bed."""
    out = wrong(rows, size)
    for r in rows:
        if r['program'] in size and not out and (not r['x1'] or not r['top'] or float(r['top'].split(':')[0]) < size[r['program']][0] / 2):  # fmt: skip
            out.append(f"{r['program']}: the second half has no spot at its end")
    return out


def ends_size():
    return {n: q for n, q in blanks().items() if n in ENDS}


def sizes():
    return {n: q for n, q in blanks().items() if n not in ENDS}


def seen_right(folder):
    """Does each of the six sides find a hole of the drawing where the programs of the line put it, with its mouth on top? Holes with a known place, against design/src/programs.py."""
    import random

    import programs

    R, out = random.Random(5), []
    (folder / CELL / 'proof').mkdir(parents=True, exist_ok=True)
    for size in ((90.0, 50.0, 30.0), (30.0, 90.0, 50.0), (50.0, 30.0, 90.0)):
        for (axis, into), (a, b) in programs.VIEW.items():
            k = 'xyz'.index(axis)
            wide, deep = size[a[0]], size[b[0]]
            name = f"part_f_{axis}{'p' if into > 0 else 'n'}.nc"
            turned = ' TURNED' * (deep > wide)
            (folder / CELL / 'proof' / name).write_text(f'(TEST)\n(FACE{turned}, BLOCK {max(wide, deep)} X {min(wide, deep)} X {size[k]})\n')  # fmt: skip
            s = Side(name, folder)
            for _ in range(5):
                deeper = R.uniform(0, size[k])  # so far below the mouth, on the way of the drill
                p = [R.uniform(0, v) for v in size]
                p[k] = deeper if into > 0 else size[k] - deeper
                want = (*programs.flat_xy(p, (axis, into), [0.0] * 3, size), deeper)
                out.append(math.dist(s.own(p, size[k]), want) < 1e-6 and math.dist(s.body(*want, size[k]), p) < 1e-6)
    return out


def upside_down(self, name, folder, right=Side.__init__):
    right(self, name, folder)
    self.up = not self.up


def small(folder):
    """A block of 60 x 40 x 20 mm with some sides, each with a known answer. Writes its programs into this folder."""
    (folder / CELL / 'drilling').mkdir(parents=True)
    head = '(TEST)\n(OUTLINE, SIDE {}, BLOCK {} X {} X {})\n(T1 MILL 10 L 22)\nT1 M6\nG0 X-20. Y-20.\nG0 Z5.\n'

    def write(name, side, size, points, z):
        L = ''.join(f'G1 X{x} Y{y} Z{z} F600\n' for x, y in points)
        (folder / name).write_text(
            head.format(side, *size) + f'G0 X{points[0][0]} Y{points[0][1]}\nG0 Z{z}\n{L}G0 Z50.\nG91\n'
        )

    write('p_o_zp.nc', 'Z+', (60, 40, 20), [(-6, -4), (-6, 44)], -20.3)  # leaves the block as it is
    # drills one hole of 8 mm and 14 mm deep from below, after it has taken 8 mm off
    (folder / 'Outlines').mkdir()
    (folder / 'Outlines/p_h_zn.nc').write_text('(TEST)\n(SIDE Z-, BLOCK 60 X 40 X 20)\n')
    lanes = ''.join(f'G1 X{x} Y{y} Z-8. F600\n' for y in range(4, 40, 8) for x in ((0, 60) if y % 16 == 4 else (60, 0)))
    (folder / CELL / 'drilling/p_h_zn.nc').write_text(f'(TEST)\n(HOLES, BLOCK 60 X 40 X 28)\n(FACE 8)\nG17 G21 G40 G49 G80 G90 G94\n(T1 MILL 10 E10)\nT1 M6\nS9000 M3\nG0 G54 X0. Y4.\nG43 H1 Z10. M8\nG0 Z0.5\n{lanes}G80\nM9\nG0 Z50. M5\n(T2 DRILL 8 D8)\nT2 M6\nS3000 M3\nG0 G54 X30. Y20.\nG43 H2 Z10. M8\nG98 G81 X30. Y20. Z-22. R2. F600\nG80\nM9\nG0 Z50. M5\nG91 G28 Z0\nM30\n')  # fmt: skip
    seen = []
    one = lambda n: Side(n, folder)  # noqa: E731
    size = {0: 60.0, 1: 40.0, 2: 20.0}
    top = one('p_o_zp.nc')
    q = Side('Outlines/p_h_zn.nc', folder)
    seen.append(
        (
            'a program that faces off first cuts nothing of the part there',
            abs(q.map.max() - 14) < 0.01 and (q.map > 0).mean() < 0.05,
        )
    )
    got = spots(top, [q], size)
    seen.append(('and its blank still has a top and ends', got['top'] and got['x0'] and got['x0'][2] == 0))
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
    seen.append(
        ('beside a slot at half height', got['x0'] and not 5 - BALL < got['x0'][1] < 15 + BALL and got['x0'][2] == 0)
    )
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
    write('s_o_zp.nc', 'Z+', (60, 40, 2), [(-6, -4), (-6, 44)], -2.3)
    sheet_ = spots(one('s_o_zp.nc'), [], {0: 60.0, 1: 40.0, 2: 2.0})
    d = BALL - math.sqrt(BALL**2 - sheet_['x0'][1] ** 2) if sheet_['x0'] else 9
    seen.append(('a sheet of 2 mm is touched at its edge', sheet_['x0'] and -OVER <= sheet_['x0'][1] < 0 and abs(sheet_['x0'][2] - d) < 0.006))  # fmt: skip
    seen.append(
        ('and its ball stays over the board', sheet_['x0'] and 2 - sheet_['x0'][1] - BALL >= probing.ABOVE - 1e-6)
    )
    write('s_o_zp.nc', 'Z+', (60, 40, 4), [(-6, -4), (-6, 44)], -4.3)
    sheet_ = spots(one('s_o_zp.nc'), [], {0: 60.0, 1: 40.0, 2: 4.0})
    seen.append(
        (
            'a sheet of 4 mm is touched below its edge',
            sheet_['x0'] and LEAST <= sheet_['x0'][1] <= 1.6 and sheet_['x0'][2] == 0,
        )
    )
    write('s_o_zp.nc', 'Z+', (60, 40, 1.2), [(-6, -4), (-6, 44)], -1.5)
    sheet_ = spots(one('s_o_zp.nc'), [], {0: 60.0, 1: 40.0, 2: 1.2})
    seen.append(('a sheet of 1.2 mm is too thin for that', not any(sheet_[f] for f in FACES) and sheet_['top']))
    rows = [(x, y) for y in range(-4, 45, 8) for x in ((-6, 66) if y % 16 else (66, -6))]
    write('t_o_zp.nc', 'Z+', (60, 40, 20), rows, -3)
    got = spots(top, [one('t_o_zp.nc')], size)
    seen.append(
        ('the whole top was cut down by 3 mm', got['top'] and len(got['top']) == 3 and abs(got['top'][2] - 3) < 0.02)
    )
    write('t_o_zp.nc', 'Z+', (60, 40, 20), [q for q in rows if q[1] != 20], -3)
    got = spots(top, [one('t_o_zp.nc')], size)
    seen.append(
        (
            'a rib of 6 mm stayed, and the ball stands on it',
            got['top'] and len(got['top']) == 2 and abs(got['top'][1] - 20) < 2.1,
        )
    )
    return seen


def test():
    import copy
    import tempfile

    rows, size = work.table(HOME / 'data/touch.csv'), sizes()
    none = wrong(rows, size)
    print(f'faces.py: {len(none)} mistakes without a planted one', *none[:4], sep='\n  ')
    seen = []
    with tempfile.TemporaryDirectory() as d:
        good = seen_right(pathlib.Path(d))
        seen.append(all(good))
        print(
            f"  {'yes' if all(good) else 'NO '} {len(good)} points of the drawing lie on each side where the line's programs have them"
        )
        was, Side.__init__ = Side.__init__, upside_down
        seen.append(not any(seen_right(pathlib.Path(d))[:5]))
        Side.__init__ = was
        print(f"  {'yes' if seen[-1] else 'NO '} planted: the sides seen from below")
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
        ('a step too deep for the probe', lambda L: L[n].update(top='5:5:60')),
        ('a ball far over the edge', lambda L: L[n].update(x0=L[n]['x0'].split(':')[0] + ':-1:0')),
    ):
        L = copy.deepcopy(rows)
        change(L)
        seen.append(len(wrong(L, size)) > len(none))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}")
    if ENDS:
        lying, ends_ = work.table(HOME / 'data/touch_ends.csv'), ends_size()
        none += wrong_ends(lying, ends_)
        n = next(i for i, r in enumerate(lying) if r['x0'] and r['top'] and r['up'] == 'y1' and ends_[r['program']][1] > 2 * DEEPEST + 4)  # fmt: skip
        low = f"{lying[n]['top'].split(':')[0]}:2"
        for what, change in (
            ('an end without a row', lambda L: L.pop(n)),
            ('a spot on the end that the stylus does not reach from above', lambda L: L[n].update(top=low)),
            ('a spot on a side of the bar that is too deep', lambda L: L[n].update(x0='2:3:0')),
            ('a spot on the side that lies on the strips', lambda L: L[n].update(y0='5:3:0')),
        ):
            L = copy.deepcopy(lying)
            change(L)
            seen.append(len(wrong_ends(L, ends_)) > 0)
            print(f"  {'yes' if seen[-1] else 'NO '} {what}")
        twice, bars_ = work.table(HOME / 'data/touch_halves.csv'), twice_size()
        none += wrong_halves(twice, bars_)
        for what, change in (
            ('a second half without a row', lambda L: L.pop()),
            ('a second half with the spots of the first one', lambda L: L[0].update(next(r for r in rows if r['program'] == L[0]['program']))),  # fmt: skip
            ('a second half without its end', lambda L: L[0].update(x1='')),
        ):
            L = copy.deepcopy(twice)
            change(L)
            seen.append(len(wrong_halves(L, bars_)) > 0)
            print(f"  {'yes' if seen[-1] else 'NO '} {what}")
    print(f'faces.py: {sum(seen)} of {len(seen)} right')
    return bool(none) or not all(seen)


def main():
    path, at_ends, at_halves = (HOME / f'data/touch{n}.csv' for n in ('', '_ends', '_halves'))
    where = [a for a in sys.argv[1:] if not a.startswith('--') and a != 'LongMill']
    if '--test' in sys.argv:
        return test()
    if not where:
        if '--check' not in sys.argv:
            return print(__doc__)
        bad = wrong(work.table(path), sizes())
        if CELL == 'LongMill':
            bad += wrong_ends(work.table(at_ends), ends_size()) + wrong_halves(work.table(at_halves), twice_size())
        print(f'faces.py: {len(sizes())} programs, {len(bad)} wrong', *bad[:8], sep='\n  ')
        return bool(bad)
    folder = pathlib.Path(where[0])
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 4))) as ex:
        rows = [r for L in ex.map(part, [(folder, R) for _, R in sorted(planned().items())], chunksize=8) for r in L]
    rows.sort(key=lambda r: r['program'])
    lying, twice = [r for r in rows if 'up' in r], [r for r in rows if 'half' in r]
    rows, old = [r for r in rows if 'up' not in r and 'half' not in r], False
    twice = [{k: v for k, v in r.items() if k != 'half'} for r in twice]
    for to, L in ((path, rows), (at_ends, lying), (at_halves, twice)):
        if L:
            old |= not to.exists() or to.read_text(encoding='utf-8') != sides.table(L)
            if '--check' not in sys.argv:
                to.write_text(sides.table(L), encoding='utf-8', newline='')
    if lying:
        print(f'faces.py: {len(lying) // 2} ends of bars, {sum(bool(r["top"]) and any(r[k] for k in ("x0", "x1")) and bool(r[r["up"]]) for r in lying)} of {len(lying)} ways to lie have all three spots')  # fmt: skip
    n = collections.Counter()
    for r in rows:
        n[f"{sum(bool(r[f]) for f in ('x0', 'x1'))} along x and {sum(bool(r[f]) for f in ('y0', 'y1'))} along y"] += 1
        n['with a face that an earlier side has cut'] += any(q[2] > 0 for f, q in touches(r).items() if f != 'top')
        n['nothing on top'] += not r['top']
        n['on a step below the top'] += r['top'].count(':') == 2
        n['a thin sheet, touched at its edge'] += any(q[1] < 0 for f, q in touches(r).items() if f != 'top')
    print(f'faces.py: {len(rows)} programs', *(f'{v} {k}' for k, v in n.most_common()), sep='\n  ')
    return old and '--check' in sys.argv


if __name__ == '__main__':
    sys.exit(main())
