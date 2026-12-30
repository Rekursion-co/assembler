"""Room for the cables and hoses that run to moving parts of the cells. python cellloops.py [Cell ...] [--say | --check | --test]
python cellloops.py Cell --only=GROUP,GROUP --say looks for new loops of these groups and leaves all others where they are
python cellloops.py Cell --less takes out what no loop has to lead any more. A loop that gets thinner keeps its room, so its place and its size stay

Every group that moves and carries a device gets a loop from a clamp on it to a clamp on the group that carries it. The
shape is a U loop that rolls for a straight way and a bow or a coil round the axis for a turn. In small steps over the whole
way, both legs and the bend have to stay clear of all bodies, work pieces and the factory beside the cell. What moves with the
group is looked at where it stands at that moment, all else in every position of every program. Long ways get an energy chain.
Several groups are worked out at once. A result that lies in the way of an earlier loop is worked out again after it.
A long chain has to lie on a tray, and this search knows nothing of weight. So inputs/cell_chains.csv can say where a loop is clamped, and then it is only
looked at whether that place is free.
Writes data/loops.csv of each cell, which takes half an hour. The models in verify/ then play every program again with these
loops in place. --check looks whether each cable that moves still has its loop, --test plants faults in the lists.
"""

import collections
import csv
import io
import itertools
import math
import os
import pathlib
import pickle
import re
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor

sys.dont_write_bytecode = True
import cables
import cellclash as cc
import cellsets
import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[1]
CELLS = cellsets.ALL
START = time.time()
THIN = 14.0  # mm, a bundle up to this size may be tied to a bought body, a thicker one needs a screw in an own part
PIECE = 24.0  # mm, bodies that turn are cut into pieces of this size
STEP = 12.0  # mm between two looks. The space between them counts as filled
TIMES = 7.5  # smallest bend over the thickness of a cable, assumption of cables.py
LONG = 250.0  # mm, a longer way gets a chain
ROOM = 5.0  # mm or degrees that a loop allows beyond the places of the programs
MOST = 160.0, 220.0  # mm, longest strap on a moving part: of a bundle, of a chain
# energy chains as many makers sell them: inside high and wide, outside high and wide, bends. To be compared with the bought one
CHAINS = [
    (10, 10, 15, 17, (28, 38)), (10, 20, 15, 27, (28, 38)), (15, 20, 20, 31, (28, 38, 50)), (15, 30, 20, 41, (28, 38, 50)),
    (18, 37, 23, 49, (38, 48, 55)), (18, 50, 23, 62, (38, 48, 55)), (25, 38, 35, 54, (55, 75)), (25, 57, 35, 73, (55, 75)),
    (35, 50, 51, 65, (75, 100)), (35, 75, 51, 90, (75, 100)), (35, 100, 51, 115, (75, 100)),
]  # fmt: skip
FIRST = {'Motors': ('contacts',)}  # groups with a single place, before the others take it
HANDS = 4  # programs that search at the same time
KEYS = 'loop group carried_by kind axis low high bend_mm length_mm cables what clamp_moving strap_moving clamp_still strap_still shape state'.split()


def thick(cores, mm2, screen):
    """Outside of a cable, mm. The same sum as in the model laserbox."""
    core = math.sqrt(4 * mm2 / math.pi) * 1.13 + 0.9
    return core if cores < 1.5 else core * 1.2 * math.sqrt(cores) + 1.4 + (0.6 if screen else 0)


def riders(cell, c):
    """What has to bend beside each group: {group: [(name, thickness, bend)]}, without what goes through a slip ring.
    inputs/cell_leads.csv: ends that are softer than the cable, and slip rings."""
    out = collections.defaultdict(list)
    soft = {r['cable']: r for r in cc.rows('inputs', 'cell_leads.csv') if r['cell'] == cell}
    D = {r['name']: r for r in cc.rows(cell, 'electrical/devices.csv')}
    up = {a.group: a for a in c.axes}

    def way(g):
        L = []
        while g in up:
            L.append(g)
            g = up[g].on
        return L

    for r in cc.rows(cell, 'electrical/cables.csv'):
        s, ends = soft.get(r['cable']), []
        for n in (s['ends_at'],) if s and s['ends_at'] else (r['to'], r['from']):
            q = D.get(n)
            part = next((c.by[x] for x in ([q['near'], q['part'], n] if q else [n]) if x in c.by), None)
            ends += [set(way(part.group))] if part else []
        d = thick(float(r['cores']), 0.5 if r['mm2'] == 'cable' else float(r['mm2']), r['screen'])
        one = (float(s['outside_mm']), float(s['bend_mm'])) if s and s['outside_mm'] else (d, TIMES * d)
        for g in ends[0] ^ ends[1] if len(ends) == 2 else ends[0] if ends else ():
            out[g].append((r['cable'], *one))
    for r in cc.rows('inputs', 'cell_hoses.csv'):
        if r['cell'] == cell:
            for g in way(c.by[r['part']].group):
                out[g].append((r['hose'], float(r['outside_mm']), float(r['bend_mm'])))
    # a sensor beside a roll stands on what carries the roll
    return {g: sorted(set(L), key=lambda q: (q[2], q)) for g, L in out.items() if not (up[g].turns and up[g].high - up[g].low > 3000 and up[g].low < -5000)}  # fmt: skip


def boxes(b):
    """A body as boxes, without the boxes that are cut out of it. Holes that are round stay filled."""
    todo = [(s.lo.copy(), s.hi.copy()) for s in b.add]
    for q in b.cut:
        if getattr(q, 'rod', True):
            continue
        rest = []
        for lo, hi in todo:
            a, z = np.maximum(lo, q.lo), np.minimum(hi, q.hi)
            if (z - a < 0.1).any():
                rest.append((lo, hi))
                continue
            for k in range(3):
                for u, v in ((lo[k], a[k]), (z[k], hi[k])):
                    if v - u > 0.1:
                        p, r = lo.copy(), hi.copy()
                        p[k], r[k] = u, v
                        rest.append((p, r))
                lo, hi = lo.copy(), hi.copy()
                lo[k], hi[k] = a[k], z[k]
        todo = rest
    return todo


class Pile:
    """Collects very many boxes inside lo to hi and gives the space that they fill as few boxes, on a grid, always a little too large."""

    def __init__(s, lo, hi, cell=3.0):
        s.lo, s.hi, s.cell = lo, hi, max(cell, (np.prod(hi - lo) / 8e6) ** (1 / 3))
        s.n = np.ceil((hi - lo) / s.cell).astype(int) + 1
        s.sums, s.new, s.many = None, [], 0

    def add(s, B):
        s.new.append(B[((B[:, 0] < s.hi) & (B[:, 1] > s.lo)).all(1)])
        s.many += len(s.new[-1])
        if s.many > 1e6:
            s.count()

    def count(s):
        """Adds the waiting boxes to the grid as steps, so that a sum over all three axes gives how many boxes fill a cell."""
        B, n = np.concatenate([np.empty((0, 2, 3)), *s.new]), s.n
        s.new, s.many = [], 0
        a = np.clip(np.floor((B[:, 0] - s.lo) / s.cell + 0.02), 0, n - 1).astype(np.int64)
        b = np.clip(np.ceil((B[:, 1] - s.lo) / s.cell - 0.02), 0, n - 1).astype(np.int64)
        s.sums = np.zeros(int(np.prod(n)), np.int64) if s.sums is None else s.sums
        for c in itertools.product((0, 1), repeat=3):
            i, j, k = (np.where(c[d], b[:, d], a[:, d]) for d in range(3))
            s.sums += (-1) ** sum(c) * np.bincount((i * n[1] + j) * n[2] + k, minlength=len(s.sums))

    def boxes(s):
        if s.sums is None and s.many < 200:
            return np.concatenate([np.empty((0, 2, 3)), *s.new])
        s.count()
        full = s.sums.reshape(s.n).cumsum(0).cumsum(1).cumsum(2) > 0
        edge = np.diff(np.pad(full, ((0, 0), (0, 0), (1, 1))).astype(np.int8), axis=2)
        x, y, z0 = np.nonzero(edge == 1)
        z1 = np.nonzero(edge == -1)[2]
        R = np.stack([x, y, z0, x + 1, y + 1, z1], 1)
        for d in (1, 0):  # rows that end where the next one begins become one box
            same = [i for i in range(6) if i % 3 != d]
            R = R[np.lexsort((R[:, d], *(R[:, i] for i in same)))]
            new = np.ones(len(R), bool)
            new[1:] = (R[1:, same] != R[:-1, same]).any(1) | (R[1:, d] != R[:-1, d + 3])
            first = np.flatnonzero(new)
            last = np.append(first[1:], len(R)) - 1
            end = R[last, d + 3]
            R = R[first]
            R[:, d + 3] = end
        return np.stack([s.lo + R[:, :3] * s.cell, s.lo + R[:, 3:] * s.cell], 1)


def few(B, lo, hi, cell=3.0):
    """The space of many boxes inside lo to hi as few boxes."""
    p = Pile(lo, hi, cell)
    p.add(B)
    return p.boxes()


class Watch(cc.Play):
    """Plays a program and notes how each group and each piece stands to the groups that carry a loop."""

    def __init__(s, c, motor, busy, seen_from):
        s.ways, s.before, s.held, s.from_ = {}, None, {}, seen_from
        chain = lambda g: [] if g not in c.carries else [c.carries[g], *chain(c.axes[c.carries[g]].on)]
        groups = {b.group for b in c.parts} | {a.group for a in c.axes} | set(seen_from)
        s.between = {(h, g): tuple(sorted(set(chain(h)) ^ set(chain(g)))) for h in seen_from for g in groups}
        super().__init__(c, motor, busy)

    def look(s, at, when):
        turn = lambda i, v: round(v % 360 if s.c.axes[i].turns else v, 1)
        now = [turn(i, v) for i, v in enumerate(at)]
        old = s.before or now
        for (h, g), axes in s.between.items():
            s.ways.setdefault((h, g), set()).add(tuple((old[i], now[i]) for i in axes))
        for b, g, own in s.pieces.values():
            key = b.name, g, tuple(np.round(own[1], 1)), tuple(np.round(own[0], 3).ravel())
            q = s.held.setdefault(key, (b, own, {h: set() for h in s.from_}))
            for h in s.from_:
                q[2][h].add(tuple((old[i], now[i]) for i in s.between[h, g]))
        s.before, s.last = now, {}

    def grip(s, *_):
        pass


def watched(job):
    cell, motor, busy, seen_from = job
    cc.STEP = STEP
    w = Watch(cc.Cell(cell), motor, busy, seen_from)
    return w.ways, w.held


class Seen:
    """Everything as boxes, seen from a group in all recorded positions."""

    def __init__(s, cell, c, H, pool, known=None):
        motors = list(dict.fromkeys(r['motor'] for r in cc.rows(cell, 'data/moves.csv')))
        busy = (False, True) if cc.rows(cell, 'data/busy.csv') else (False,)
        s.c, s.ways, s.held, s.known, s.loops = c, {}, {}, {}, []
        for ways, held in known or pool.map(watched, [(cell, m, b, H) for m in motors for b in busy]):
            for k, v in ways.items():
                s.ways.setdefault(k, set()).update(v)
            for k, (b, own, by) in held.items():
                q = s.held.setdefault(k, (b, own, {}))
                for h, v in by.items():
                    q[2].setdefault(h, set()).update(v)
        chain = lambda g: [] if g not in c.carries else [c.carries[g], *chain(c.axes[c.carries[g]].on)]
        s.over = lambda g: [c.axes[i].group for i in chain(g)]  # the group itself and all that carry it
        s.between = {k: tuple(sorted(set(chain(k[0])) ^ set(chain(k[1])))) for k in s.ways}
        s.around = [([float(r[k]) for k in ('x0', 'y0', 'z0')], [float(r[k]) for k in ('x1', 'y1', 'z1')]) for r in c.T['around']]  # fmt: skip
        s.solid = collections.defaultdict(list)
        for b in c.parts:
            s.solid[b.group] += boxes(b)

    def pose(s, g, at, n):
        """The same as pose of cellclash, for n positions at once. at: axis: values."""
        M, T = np.broadcast_to(np.eye(3), (n, 3, 3)), np.zeros((n, 3))
        way = []
        while (i := s.c.carries.get(g)) is not None:
            way.append(i)
            g = s.c.axes[i].on
        for i in reversed(way):
            x, v = s.c.axes[i], at.get(i, np.zeros(n))
            w = np.asarray(x.way, float)
            if x.turns:
                r = np.radians(v)[:, None, None]
                k = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
                m = np.eye(3) * np.cos(r) + k * np.sin(r) + np.outer(w, w) * (1 - np.cos(r))
                move = np.asarray(x.at, float) - m @ np.asarray(x.at, float)
            else:
                m, move = np.broadcast_to(np.eye(3), (n, 3, 3)), v[:, None] * w
            M, T = M @ m, (M @ move[:, :, None])[:, :, 0] + T
        return M, T

    def poses(s, h, g, ways):
        """Matrices and ways of group g seen from h, at both ends of every step."""
        W = np.array(sorted(ways), float).reshape(len(ways), -1, 2)
        ends = []
        for e in (0, 1):
            at = {i: W[:, j, e] for j, i in enumerate(s.between[h, g])}
            (m, t), (M, T) = s.pose(h, at, len(W)), s.pose(g, at, len(W))
            back = np.swapaxes(m, 1, 2)
            ends.append((back @ M, (back @ (T - t)[:, :, None])[:, :, 0]))
        return tuple(np.stack([q[i] for q in ends], 1) for i in (0, 1))

    def swept(s, B, M, T):
        """Boxes B in the space of each step: n x steps boxes."""
        B = np.asarray(B, float).reshape(-1, 2, 3)
        mid, half = B.mean(1), (B[:, 1] - B[:, 0]) / 2
        c = np.swapaxes(M @ mid.T, 2, 3) + T[:, :, None]
        e = np.swapaxes(np.abs(M) @ half.T, 2, 3)
        return np.stack([(c - e).min(1), (c + e).max(1)], 2).reshape(-1, 2, 3)

    def passing(s, B, M, T, lo, hi):
        """The same as swept, but only the boxes that come between lo and hi. Most lie far away and are sorted out by the ball round them."""
        mid, half = B.mean(1), (B[:, 1] - B[:, 0]) / 2
        ball = np.sqrt((half**2).sum(1))
        out = []
        for m, t in zip(M, T):
            c = np.swapaxes(m @ mid.T, 1, 2) + t[:, None]
            a, b = c.min(0) - ball[:, None], c.max(0) + ball[:, None]
            i = np.flatnonzero(((a < hi) & (b > lo)).all(1))
            if len(i):
                c, e = c[:, i], np.swapaxes(np.abs(m) @ half[i].T, 1, 2)
                q = np.stack([(c - e).min(0), (c + e).max(0)], 1)
                out.append(q[((q[:, 0] < hi) & (q[:, 1] > lo)).all(1)])
        return np.concatenate([np.empty((0, 2, 3)), *out])

    def group(s, h, g, B, near=None):
        """Boxes of g seen from h in all recorded steps. near is needed for groups that turn against h."""
        B = np.asarray(B, float).reshape(-1, 2, 3)
        if h == g or not s.between[h, g]:
            return B
        if (h, g) not in s.known:
            s.known[h, g] = s.poses(h, g, s.ways[h, g])
        return s.turned(B, *s.known[h, g], near).boxes()

    def turned(s, B, M, T, near, pile=None):
        """The same as swept, but what turns is cut into small pieces first. Else a long plate becomes a huge box."""
        same = (np.abs(M[:, 0] - M[:, 1]).max((1, 2)) < 1e-9) & (np.isin(np.abs(M[:, 0]).round(9), (0, 1)).all((1, 2)))
        pile = pile or Pile(*near)
        if same.any():
            pile.add(s.swept(B, M[same], T[same]))
        M, T = M[~same], T[~same]
        if len(M):
            lo, hi = near
            mid, half = (lo + hi) / 2, (hi - lo) / 2
            # the space near the loop as a box of the turning group, over all steps
            c = np.einsum('seij,sei->sej', M, mid - T)
            e = np.einsum('seij,i->sej', np.abs(M), half)
            a, b = (c - e).min((0, 1)) - 5, (c + e).max((0, 1)) + 5
            B = np.stack([np.maximum(B[:, 0], a), np.minimum(B[:, 1], b)], 1)
            B = B[(B[:, 1] - B[:, 0] > 0.01).all(1)]
            small = []
            for x, y in B:
                n = np.maximum(1, np.ceil((y - x) / PIECE)).astype(int)
                u = [np.linspace(x[i], y[i], n[i] + 1) for i in range(3)]
                i = np.stack(np.meshgrid(*map(np.arange, n), indexing='ij'), -1).reshape(-1, 3)
                small.append(np.stack([np.stack([u[d][i[:, d] + e] for d in range(3)], 1) for e in (0, 1)], 1))
            B = np.concatenate([np.empty((0, 2, 3)), *small])
            for i in range(0, len(M), 20):  # in portions, only what lies near
                pile.add(s.passing(B, M[i : i + 20], T[i : i + 20], lo, hi))
        return pile

    def see(s, h, but=(), near=None, only=None):
        """near: only what lies between these two corners. but, only: groups."""
        if h not in s.known:  # what stands still to h, and what moves
            still, goes = [], []  # goes: group, its boxes, the poses. Worked out when somebody asks for a space
            for g, B in [*s.solid.items(), ('base', s.around)]:
                if B:
                    B = np.asarray(B, float).reshape(-1, 2, 3)
                    if h == g or not s.between[h, g]:
                        still.append((g, B))
                    else:
                        goes.append((g, B, *s.poses(h, g, s.ways[h, g])))
            for (_, g, *_), (b, own, by) in s.held.items():
                B = np.array([cc.bounds(own, *q) for q in boxes(b)])
                if not s.between[h, g]:
                    still.append((g, B))
                elif by[h]:
                    goes.append((g, B, *s.poses(h, g, by[h])))
            s.known[h] = still, goes
        ok = lambda g: g not in but and (only is None or g in only)
        lo, hi = near
        clip = lambda B: B[((B[:, 0] < hi) & (B[:, 1] > lo)).all(1)]
        still = [B for g, B in s.known[h][0] if ok(g)]
        pile = Pile(lo, hi)
        for g, B, M, T in s.known[h][1]:
            if ok(g):
                s.turned(B, M, T, near, pile)
        goes = pile.boxes()
        more = [s.group(h, g, B, near) for g, B in s.loops if ok(g)]
        return clip(np.concatenate([np.unique(np.concatenate([np.empty((0, 2, 3)), *still]), axis=0), goes, *more]))


class Cells:
    """A grid that tells for any box whether it is free."""

    def __init__(s, B, lo, hi, cell=4.0):
        s.lo, s.cell = np.asarray(lo, float), max(cell, (np.prod(hi - lo) / 2.5e7) ** (1 / 3))
        s.n = np.ceil((hi - lo) / s.cell).astype(np.int64)
        n = s.n + 1
        a = np.clip(np.floor((B[:, 0] + 0.05 - lo) / s.cell), 0, s.n).astype(np.int64)
        b = np.clip(np.ceil((B[:, 1] - 0.05 - lo) / s.cell), 0, s.n).astype(np.int64)
        full = np.zeros(int(np.prod(n)), np.int32)
        for c in itertools.product((0, 1), repeat=3):
            i, j, k = (np.where(c[d], b[:, d], a[:, d]) for d in range(3))
            full += (-1) ** sum(c) * np.bincount((i * n[1] + j) * n[2] + k, minlength=len(full)).astype(np.int32)
        full = full.reshape(n).cumsum(0).cumsum(1).cumsum(2)[:-1, :-1, :-1] > 0
        s.sum = np.zeros(n, np.int32)
        s.sum[1:, 1:, 1:] = full.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32).cumsum(2, dtype=np.int32)
        s.sum, s.step = s.sum.ravel(), (n[1] * n[2], n[2], 1)

    def free(s, lo, hi):
        """Boxes that lie in the grid and touch no occupied cell."""
        a = np.floor((lo - s.lo) / s.cell + 1e-6).astype(np.int64)
        b = np.ceil((hi - s.lo) / s.cell - 1e-6).astype(np.int64)
        ok = ((a >= 0) & (b <= s.n)).all(1)
        some = np.flatnonzero(ok)
        a, b = a[some] * s.step, b[some] * s.step
        xy = [(v[:, 0] + w[:, 1], f * g) for v, f in ((b, 1), (a, -1)) for w, g in ((b, 1), (a, -1))]
        v = sum(f * (s.sum[q + b[:, 2]] - s.sum[q + a[:, 2]]) for q, f in xy)
        ok[some] = v == 0
        return ok


def legs(k, a, up, E, F, c, R, ways):
    """Boxes of a rolling loop while the group goes through these ways (n x 2): the leg on the group, the leg on the carrier, the bend.

    E, F: clamps on the group and on the carrier, m x 2 x 3, drawn place. c: how far the bend stands from the middle of both.
    The same sum stands in verify/src/models/motorcell.rs.
    """
    front = 1 if up > 0 else 0
    out = []
    for low, high in ways:
        p = [(E[:, front, k] + s + F[:, front, k]) / 2 + up * c for s in (low, high)]
        near, far = np.minimum(*p), np.maximum(*p)
        wide = (E[:, 1, a] - E[:, 0, a]) / 2
        one, two, bend = E.copy(), F.copy(), np.stack([np.minimum(E[:, 0], F[:, 0]), np.maximum(E[:, 1], F[:, 1])], 1)
        if up > 0:
            one[:, 0, k] += low
            one[:, 1, k] = two[:, 1, k] = far
            bend[:, 0, k], bend[:, 1, k] = near, far + R + wide
        else:
            one[:, 1, k] += high
            one[:, 0, k] = two[:, 0, k] = near
            bend[:, 0, k], bend[:, 1, k] = near - R - wide, far
        out.append((one, two, bend))
    return out


def roll(k, low, high, see_g, see_h, apart, mine, P, H, R, W, Q, most, post):
    """A rolling loop for a straight way of the group along axis k from low to high, or the reason why there is none.

    apart: what does not move with the group, seen from the carrier. mine: what moves with it, seen from the group.
    P, H: bodies of both to which a strap may be screwed. W: thickness of the loop, Q: its width.
    """
    S, clip, tight = high - low, cables.CLIP, cables.TIGHT
    n = max(1, math.ceil(S / 30))
    way = [(low + S * i / n, low + S * (i + 1) / n) for i in range(n)]
    lo, hi = P[:, 0].min(0) - most, P[:, 1].max(0) + most
    far = np.full(3, 2 * R + W + tight + 10)
    far[k] = S + R + W + tight + clip + 40
    shift = np.eye(3)[k]
    M = Cells(mine, lo - far, hi + far)
    la, ha = lo - far + shift * low, hi + far + shift * high
    A = Cells(apart, la, ha)
    screw = 8.0 if W > THIN else min(8.0, 0.9 * W)  # a thin bundle is tied to a glued base
    grid = max(8.0, (np.prod(hi - lo) / 2e5) ** (1 / 3))
    found, passed = [], [0, 0, 0]
    for a in [i for i in range(3) if i != k]:
        t = 3 - k - a
        x = [None] * 3
        for i in range(3):
            x[i] = np.arange(lo[i], hi[i], grid if i != k else 2 * grid)
        u = [v.ravel() for v in np.meshgrid(*x, indexing='ij')]
        E = np.stack([np.stack(u, 1), np.stack(u, 1)], 1)
        E[:, 1] += np.eye(3)[k] * clip + np.eye(3)[a] * W + np.eye(3)[t] * Q
        E = E[M.free(E[:, 0], E[:, 1])]
        near = np.full(len(E), 1e9)
        for b in P:  # a body of the group must stand beside the clamp
            gap = np.maximum(b[0] - E[:, 1], E[:, 0] - b[1])
            near = np.where((gap > 0.1 - screw).sum(1) <= 2, np.minimum(near, np.maximum(gap, 0).sum(1)), near)
        E, near = E[near <= most], near[near <= most]
        passed[0] += len(E)
        for up, side, back in itertools.product((1, -1), (1, -1), (0.0, 0.25, -0.25, 0.5)):
            F = E.copy()
            F[:, :, a] += side * 2 * R
            F[:, :, k] += (low + high) / 2 - up * back * S
            c = S * (0.25 + abs(back) / 2) + tight
            E_, F_, near_ = E, F, near
            for ways in [way[:1], way[-1:], *([w] for w in way[1:-1])]:
                for q in range(3):
                    for G, off in (
                        (A, (0, 0)),
                        (M, ways[0][::-1]),
                    ):  # from the group, wherever it stands during this step
                        B = legs(k, a, up, E_, F_, c, R, ways)[0][q]
                        ok = G.free(B[:, 0] - shift * off[0], B[:, 1] - shift * off[1])
                        E_, F_, near_ = E_[ok], F_[ok], near_[ok]
                if not len(E_):
                    break
            passed[1] += len(E_)
            if not len(E_):
                continue
            order = np.argsort(near_)
            for i in order[:: max(1, len(order) // 150)]:
                e, f = E_[i : i + 1], F_[i : i + 1]
                every = legs(k, a, up, e, f, c, R, [(low, high)])[0]
                one, two, bend = (q[0] for q in every)
                seen_ = np.stack([two, bend])  # from the group
                seen_[:, 0] -= shift * high
                seen_[:, 1] -= shift * low
                y = cables.strap(f[0], H, np.concatenate([see_h, np.stack([one, bend])]), k, post, screw)
                if not y:
                    continue
                z = cables.strap(e[0], P, np.concatenate([see_g, seen_]), k, most, screw)
                if not z:
                    continue
                length = S * (0.5 + abs(back)) + math.pi * R + 2 * tight + 2 * clip
                found.append((z[0] + y[0] + 0.3 * length, dict(moving=e[0], still=f[0], strap_moving=z, strap_still=y, rooms=np.stack([one, two, bend]), length=round(length), bend=R, shape=f'U {"xyz"[k]} {"xyz"[a]} {up} {c:.1f} {R:.1f}')))  # fmt: skip
    if found:
        return min(found, key=lambda v: v[0])[1]
    return f'no place for a loop of {S:.0f} mm ({passed[0]} places beside a body, {passed[1]} of them free, no strap)'


def bow_points(k, c, s, start, way, span, r0, z, b, n):
    """Points along a bow that covers b degrees now and span degrees in the drawn place. r0, z: many bows."""
    o = [i for i in range(3) if i != k]
    f = np.linspace(0, 1, n)
    # both clamps keep their own radius, the bow leaves them within an eighth of its length
    ease = np.minimum(np.minimum(f, 1 - f) * 8, 1)
    r = r0[:, None] + (r0[:, None] * span / b - r0[:, None]) * ease
    phi = np.radians(start + way * b * f)
    pt = np.zeros((*r.shape, 3))
    pt[..., o[0]], pt[..., o[1]], pt[..., k] = c[o[0]] + r * np.cos(phi), c[o[1]] + s * r * np.sin(phi), z[:, None]
    return pt


def bow(k, c, low, high, see_g, see_h, apart, mine, P, H, R, W, most, post):
    """A coil of less than one turn: the bundle lies in a bow round the axis, and the bow closes or opens as the group turns."""
    o = [i for i in range(3) if i != k]
    screw = 8.0 if W > THIN else min(8.0, 0.9 * W)  # a thin bundle is tied to a glued base
    lo, hi = P[:, 0].min(0) - 90, P[:, 1].max(0) + 90
    far = max(np.abs(np.concatenate([(lo - c)[o], (hi - c)[o]])).max(), 2.2 * R + 60)
    wide = max(far, 4.5 * R + W)  # an open bow stands farther out than its clamps
    for i in o:
        lo[i], hi[i] = c[i] - wide, c[i] + wide
    A, M = Cells(apart, lo, hi), Cells(mine, lo, hi)
    turn = np.linspace(low, high, max(2, math.ceil((high - low) / 10)))
    turn = turn[np.argsort(-np.abs(turn - turn.mean()))]
    # sign so that the angle grows from the first to the second axis of the plane as the group turns
    s = 1 if (o[0] + 1) % 3 == o[1] else -1
    found = []
    for span, start, way in itertools.product((90, 135, 180, 225, 270, 315, 360), range(0, 360, 45), (1, -1)):
        bows = (
            span + way * turn
        )  # degrees that the bow covers in each position. The moving clamp is at start + way * span
        if bows.min() < 50 or bows.max() > 405 or (start + span) % 90 and start % 90:
            continue
        r0 = np.arange(
            R * bows.max() / span, far - W, 6.0
        )  # radius at the drawn place. The tightest bow has to keep the bend
        z = np.arange(lo[k] + W / 2, hi[k] - W / 2, 6.0)
        r0, z = (v.ravel() for v in np.meshgrid(r0, z, indexing='ij'))
        for b, t in zip(bows, turn):
            if not len(r0):
                break
            pt = bow_points(k, c, s, start, way, span, r0, z, b, 25)
            back = np.radians(-t)
            x, y = pt[..., o[0]] - c[o[0]], (pt[..., o[1]] - c[o[1]]) * s
            own = pt.copy()
            own[..., o[0]] = c[o[0]] + x * np.cos(back) - y * np.sin(back)
            own[..., o[1]] = c[o[1]] + s * (x * np.sin(back) + y * np.cos(back))
            ok = np.ones(len(r0), bool)
            for G, q in ((A, pt), (M, own)):
                q = q.reshape(-1, 3)
                ok &= G.free(q - W / 2, q + W / 2).reshape(pt.shape[:2]).all(1)
            r0, z = r0[ok], z[ok]
        for i in np.argsort(r0)[:: max(1, len(r0) // 60)]:
            ends = []
            for deg, B, O, long in ((start + way * span, P, see_g, most), (start, H, see_h, post)):
                a = math.radians(deg)
                m = np.zeros(3)
                m[o[0]], m[o[1]], m[k] = c[o[0]] + r0[i] * math.cos(a), c[o[1]] + s * r0[i] * math.sin(a), z[i]
                along = o[1] if abs(math.sin(a)) < 0.72 else o[0]
                half = np.full(3, W / 2)
                half[along] = cables.CLIP / 2
                E = np.array([m - half, m + half])
                x = cables.strap(E, B, O, along, long, screw)
                if not x:
                    break
                ends.append((x, E))
            if len(ends) == 2:
                (x, E), (y, F) = ends
                found.append((x[0] + y[0] + 0.3 * r0[i] * math.radians(span), dict(moving=E, still=F, strap_moving=x, strap_still=y, bend=r0[i] * span / bows.max(), length=round(r0[i] * math.radians(span) + 2 * cables.CLIP), shape=f'bow {"xyz"[k]} {start} {way * span} {r0[i]:.1f} {z[i]:.1f} {W:.1f}'), (start, way, span, r0[i], z[i])))  # fmt: skip
                break
    if not found:
        return 'no free bow round the axis'
    _, r, (start, way, span, r_, z_) = min(found, key=lambda v: v[0])
    B = [bow_points(k, c, s, start, way, span, np.array([r_]), np.array([z_]), b, 40)[0] for b in np.linspace((span + way * turn).min(), (span + way * turn).max(), 40)]  # fmt: skip
    B = np.concatenate(B)
    B = np.stack([B - W / 2, B + W / 2], 1)
    r['rooms'] = few(B, B[:, 0].min(0), B[:, 1].max(0), 4.0)
    return r


def coil(k, c, low, high, see_g, see_h, apart, mine, H, R, W):
    """A coil of one to three turns, as in the line. Its ring stands still, the coil in it opens and closes."""
    q = dict(poses=[], spin={'g': (k, c)}, angle={'g': high - low})
    see = lambda x, but=(): apart if but else see_g if x == 'g' else see_h
    r = cables.coil(q, 'g', 'h', see, {'g': mine, 'h': H}, R, W)
    if isinstance(r, str):
        return r
    B = r['room']
    r['rooms'] = []
    for e, side in itertools.product([i for i in range(3) if i != k], (0, 1)):  # four bars round the free middle
        b = B.copy()
        b[1 - side][e] = B[side][e] + (1 - 2 * side) * ((B[1][e] - B[0][e]) / 2 - r['inner'] * 0.7)
        r['rooms'].append(b)
    r['shape'] = f'coil {"xyz"[k]}'
    return r


def places(cell, c):
    """The lowest and the highest place of each axis in all programs."""
    out = [[h, h] for h in c.home]
    for name in ('moves', 'busy'):
        for r in cc.rows(cell, f'data/{name}.csv'):
            for k, v in c.values(r['to']):
                out[k] = [min(out[k][0], v), max(out[k][1], v)]
    return out


def place(a, L, eye, make, low, high):
    """A place for one bundle, or the reason why there is none."""
    g, h, c = a.group, a.on, eye.c
    W, R = cables.wide(sum(q[1] ** 2 for q in L)), max(q[2] for q in L)
    ends = [[0, 0, 0]] if a.turns else [a.way * low, a.way * high]
    P, H = np.array(make[g]), np.array(make[h])
    if W <= THIN:  # a glued base for a cable tie is enough
        P, H = np.array(eye.solid[g]), np.array(eye.solid[h])
    span = high - low
    wide = MOST[1] + 2.3 * R + W + 60
    near = P[:, 0].min(0) + np.min(ends, 0) - wide, P[:, 1].max(0) + np.max(ends, 0) + wide
    k = int(np.argmax(np.abs(a.way)))
    if not a.turns:
        near[0][k] -= span / 2
        near[1][k] += span / 2
    under = [x for x in {b.group for b in c.parts} | {g} if g in eye.over(x)]
    see_g, see_h = eye.see(g, (), near), eye.see(h, (), near)
    apart, mine = eye.see(h, under, near), eye.see(g, (), near, under)
    if a.way[k] < 0:
        low, high = -high, -low
    if a.turns:
        r = bow(
            k,
            np.array(a.at, float),
            low,
            high,
            see_g,
            see_h,
            apart,
            mine,
            P,
            H,
            R,
            W,
            MOST[0],
            cables.POST if h == 'base' else MOST[0],
        )
        if not isinstance(r, str):
            return 'bow in spiral wrap', r
        s = coil(k, np.array(a.at, float), low, high, see_g, see_h, apart, mine, H, R, W)
        return ('coil in spiral wrap', s) if not isinstance(s, str) else (None, r)
    room = lambda R, W, Q, most: roll(
        k, low, high, see_g, see_h, apart, mine, P, H, R, W, Q, most, cables.POST if h == 'base' else most
    )
    wrap = lambda: room(R, W, W, MOST[0]), 'loop in spiral wrap'
    area, thickest = sum(1.27 * d * d for _, d, _ in L), max(d for _, d, _ in L)
    chains = []
    for ih, iw, oh, ow, bends in CHAINS:
        bend = next((b for b in bends if b >= R - 0.5), None)
        if bend and area < 0.6 * ih * iw and thickest < ih - 0.5:
            chains.append(
                (lambda oh=oh, ow=ow, bend=bend: room(bend, oh, ow, MOST[1]), f'chain {ih} x {iw}, bend {bend}')
            )
    why = []
    for f, kind in [*chains[:2], wrap] if span > LONG else [wrap, *chains[:1]]:
        r = f()
        if not isinstance(r, str):
            return kind, r
        why.append(r)
    return None, why[0]


def claims(r, L, a):
    """What is wrong with one row of inputs/cell_chains.csv before anybody looks whether its place is free. L: its cables, a: the axis that moves them."""
    six = lambda t: np.array([float(v) for v in t.split()]).reshape(2, 3)
    E, F, k = six(r['clamp_moving']), six(r['clamp_still']), int(np.argmax(np.abs(a.way)))
    if not L:
        return [f'nothing is called {r["leads"]}']
    size, off = E[1] - E[0], abs(E[0] - F[0])
    side = [i for i in range(3) if i != k and off[i] > 1]
    if a.turns or len(side) != 1 or off[3 - k - side[0]] > 0.05 or np.abs(size - (F[1] - F[0])).max() > 0.05:
        return ['both clamps of a rolling loop stand over each other and have one size']
    s, t = side[0], 3 - k - side[0]
    bend, most, out = off[s] / 2, max(L, key=lambda q: q[2]), []
    if bend < most[2] - 0.6:
        out.append(f'a bend of {bend:.0f} mm, and {most[0]} needs {most[2]:.0f}')
    if m := re.fullmatch(r'chain (\d+) x (\d+), bend (\d+)', r['kind']):
        ih, iw, turn = map(int, m.groups())
        fits = [(oh, ow) for i, w, oh, ow, bends in CHAINS if (i, w) == (ih, iw) and turn in bends]
        if not fits or abs(turn - bend) > 0.05 or (size[s], size[t]) != fits[0]:
            out.append(f'its clamps do not have the size of a {r["kind"]}')
        if sum(1.27 * q[1] ** 2 for q in L) > 0.6 * ih * iw or max(q[1] for q in L) > ih - 0.5:
            out.append('the cables fill more than 60 % of the chain')
    elif sum(q[1] ** 2 for q in L) > size[s] * size[t]:  # side by side, each in its own square
        out.append('the bundle is thicker than its clamp')
    return out


def chains(cell, need, rows=None):
    """The rows of inputs/cell_chains.csv for one cell with their cables. A cable belongs to the first row that names it."""
    left = {g: list(L) for g, L in need.items()}
    for r in cc.rows('inputs', 'cell_chains.csv') if rows is None else rows:
        if r['cell'] == cell and r['group'] in left:
            L = [q for q in left[r['group']] if re.fullmatch(r['leads'], q[0])]
            left[r['group']] = [q for q in left[r['group']] if q not in L]
            yield r, L


def drawn(cell, eye, need, up, make, reach):
    """The loops of inputs/cell_chains.csv: {group: [(cables, kind, place or the reason why it is not free)]}, and what is left for the search."""
    out, left = collections.defaultdict(list), {g: list(L) for g, L in need.items()}
    six = lambda t: np.array([float(v) for v in t.split()]).reshape(1, 2, 3)
    for r, L in chains(cell, need):
        g, h = r['group'], up[r['group']].on
        left[g] = [q for q in left[g] if q not in L]
        E, F, way = six(r['clamp_moving']), six(r['clamp_still']), up[g].way
        k = int(np.argmax(np.abs(way)))
        low, high = sorted(way[k] * v for v in reach[g])
        if bad := claims(r, L, up[g]):
            sys.exit(f'{cell} {g}, inputs/cell_chains.csv: {bad[0]}')
        a = next(i for i in range(3) if i != k and abs(E[0, 0, i] - F[0, 0, i]) > 1)
        rise, R = 1 if r['bend_at'] == 'high' else -1, abs(E[0, 0, a] - F[0, 0, a]) / 2
        front = int(rise > 0)
        c = max(abs(E[0, front, k] + s - F[0, front, k]) for s in (low, high)) / 2 + cables.TIGHT
        far = np.eye(3)[k] * (high - low) + 2 * R + 60
        near = np.minimum(E[0, 0], F[0, 0]) - far, np.maximum(E[0, 1], F[0, 1]) + far
        under = [x for x in {b.group for b in eye.c.parts} | {g} if g in eye.over(x)]
        shift, S = np.eye(3)[k], high - low
        apart, mine = eye.see(h, under, near), eye.see(g, (), near, under)
        n, why = max(1, math.ceil(S / 30)), ''
        for i in range(n):
            ends = low + S * i / n, low + S * (i + 1) / n
            for q in legs(k, a, rise, E, F, c, R, [ends])[0]:
                for B, off in ((apart, (0, 0)), (mine, ends[::-1])):
                    x, y = q[0, 0] - shift * off[0], q[0, 1] - shift * off[1]
                    if (hit := (np.minimum(B[:, 1], y) - np.maximum(B[:, 0], x) > 0.1).all(1)).any():
                        why = f'the drawn place is not free, something stands at {B[hit][0].round(1).tolist()}'
        every = legs(k, a, rise, E, F, c, R, [(low, high)])[0]
        one, two, bend = (q[0] for q in every)
        seen = np.stack([two, bend])
        seen[:, 0] -= shift * high
        seen[:, 1] -= shift * low
        H, P = np.array(make[h]), np.array(make[g])
        y = cables.strap(F[0], H, np.concatenate([eye.see(h, (), near), np.stack([one, bend])]), k, cables.POST if h == 'base' else MOST[1])  # fmt: skip
        z = cables.strap(E[0], P, np.concatenate([eye.see(g, (), near), seen]), k, MOST[1])
        why = why or ('' if y and z else 'no strap')
        fixed = abs(F[0, front, k] - E[0, front, k] - (low + high) / 2)
        long = round(S / 2 + fixed + math.pi * R + 2 * cables.TIGHT + 2 * cables.CLIP)
        out[g].append((L, None, why) if why else (L, r['kind'], dict(moving=E[0], still=F[0], strap_moving=z, strap_still=y, rooms=np.stack([one, two, bend]), length=long, bend=R, shape=f'U {"xyz"[k]} {"xyz"[a]} {rise} {c:.1f} {R:.1f}')))  # fmt: skip
    return out, left


def played(cell, c):
    """The part of each way that a loop has to follow."""
    ends = places(cell, c)
    return {a.group: (max(a.low, ends[i][0] - ROOM), min(a.high, ends[i][1] + ROOM)) for i, a in enumerate(c.axes)}


def lay(eye, a, L, make, ends):
    """The bundles of one group with their places, as the loops in eye.loops allow it."""
    # one bundle if it fits. Else the thick ones apart from the thin ones, then in halves
    cut = next((i for i in range(1, len(L)) if L[i][2] > 1.4 * L[i - 1][2]), len(L) // 2)
    big = [q for q in L if q[1] > 20]
    rest = [q for q in L if q[1] <= 20]
    ways = [[L]] if not big else [[rest, big]]
    if len(L) > 1:
        ways += [[L[:cut], L[cut:]], [L[::2], L[1::2]], [L[::3], L[1::3], L[2::3]]][: 3 if len(L) > 2 else 1]
    done, before = [], len(eye.loops)
    for W in ways:
        got = []
        for part in W:
            kind, r = place(a, part, eye, make, *ends)
            if kind:
                eye.loops.append((a.on, list(r['rooms'])))
            got.append((part, kind, r))
        del eye.loops[before:]
        if all(k for _, k, _ in got):
            return got
        done = got if len(got) == 1 else done or got
    return done


def base(cell, eye=None, pool=None, known=None):
    """What a search needs to know of a cell."""
    c = cc.Cell(cell)
    need = riders(cell, c)
    up = {a.group: a for a in c.axes}
    H = sorted({up[g].on for g in need} | set(need) | {'base'})
    eye = eye or Seen(cell, c, H, pool, known)
    parts = lambda g: [q for b in c.parts if b.group == g and c.make[b.name] != 'buy' for q in boxes(b)]
    make = {g: [np.array(q) for q in parts(g) or eye.solid[g]] for g in H}
    return c, need, up, eye, make, played(cell, c)


def ready(cell, path):
    """Start of a searching program: the recorded ways come from a file."""
    global MINE
    with open(path, 'rb') as f:
        MINE = base(cell, known=[pickle.load(f)])


def searched(job):
    g, loops = job
    c, need, up, eye, make, reach = MINE
    eye.loops = list(loops)
    return lay(eye, up[g], need[g], make, reach[g])


def crossed(eye, a, done, loops):
    """Whether loops that were laid later come into the room or the straps of these bundles."""
    for _, kind, r in done:
        if not kind:
            return True
        y, z = (np.asarray(r[x][2], float).reshape(-1, 2, 3) for x in ('strap_still', 'strap_moving'))
        for h, B in (a.on, np.concatenate([np.array(r['rooms'], float).reshape(-1, 2, 3), y])), (a.group, z):
            near = B[:, 0].min(0) - 1, B[:, 1].max(0) + 1
            for g, X in loops:
                q = eye.group(h, g, X, near)
                if (
                    (np.minimum(q[:, None, 1], B[None, :, 1]) - np.maximum(q[:, None, 0], B[None, :, 0]) > 0)
                    .all(2)
                    .any()
                ):
                    return True
    return False


def kept(cell, c, only):
    """The rows of data/loops.csv whose groups are not searched again, and the room that each takes on its whole way."""
    sys.path.append(str(HOME / 'Control'))
    import loops

    R = [r for r in cc.rows(cell, 'data/loops.csv') if r['group'] not in only]
    room = []
    for r in R:
        i = next(i for i, a in enumerate(c.axes) if a.group == r['group'])
        q, B = loops.Loop(r, c.axes[i].at if c.axes[i].turns else None), []
        for v in np.linspace(q.low, q.high, 41):
            at = [*c.home[:i], v, *c.home[i + 1 :]]
            B.append(q.boxes(c.pose(q.group, at), c.pose(q.on, at)))
        B = np.array(B)
        B = np.stack([B[:, :, 0].min(0), B[:, :, 1].max(0)], 1) if q.kind == 'U' else B.reshape(-1, 2, 3)
        room.append((q.on, list(B if q.kind == 'U' else few(B, B[:, 0].min(0), B[:, 1].max(0), 4.0))))
    return R, room


def plan(cell, pool, first=None, eye=None, only=()):
    first = FIRST.get(cell, ()) if first is None else first
    c, need, up, eye, make, reach = base(cell, eye, pool)
    stay, eye.loops = kept(cell, c, only) if only else ([], [])
    need = {g: L for g, L in need.items() if not only or g in only}
    fixed, need = drawn(cell, eye, need, up, make, reach)
    eye.loops += [(up[g].on, list(r['rooms'])) for g, L in fixed.items() for _, k, r in L if k]
    way = lambda g: 0 if up[g].turns else reach[g][1] - reach[g][0]
    order = sorted((g for g, L in need.items() if L), key=lambda g: (g not in first, -way(g), g))
    out, asked = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'ways.pkl')
        with open(path, 'wb') as f:
            pickle.dump((eye.ways, eye.held), f)
        with ProcessPoolExecutor(HANDS, initializer=ready, initargs=(cell, path)) as hands:
            for g in order:
                a, L = up[g], need[g]
                if g not in asked and g not in first:  # all others at once, with the loops that lie already
                    asked = {q: (hands.submit(searched, (q, list(eye.loops))), len(eye.loops)) for q in order if q not in first}  # fmt: skip
                again = ''
                if g in asked:
                    done, n = asked[g][0].result(), asked[g][1]
                    if crossed(eye, a, done, eye.loops[n:]) and len(eye.loops) > n:
                        done, again = hands.submit(searched, (g, list(eye.loops))).result(), ', worked out again'
                else:
                    done = hands.submit(searched, (g, list(eye.loops))).result()
                eye.loops += [(a.on, list(r['rooms'])) for _, k, r in done if k]
                out += lines(cell, a, fixed.pop(g, []) + done, reach[g], again)
    for g, L in fixed.items():
        out += lines(cell, up[g], L, reach[g])
    shut = sorted({r['group'] for r in out if r['state'].startswith('OPEN')})
    if set(shut) - set(first) and not only:  # another loop may stand in the only place of this one
        more = plan(cell, pool, (*first, *(g for g in shut if g not in first)), eye)
        if len({r['group'] for r in more if r['state'].startswith('OPEN')}) < len(shut):
            return more
    return sorted([*stay, *out], key=lambda r: r['loop'])


def lines(cell, a, done, reach, again=''):
    """Rows of data/loops.csv for the bundles of one group."""
    g, out = a.group, []
    if '--say' in sys.argv:
        print(f'  {time.time() - START:5.0f} s  {cell} {g} on {a.on}:', '; '.join(f'{len(p)} cables {k or r}' for p, k, r in done) + again, flush=True)  # fmt: skip
    for n, (part, kind, r) in enumerate(done):
        row = dict(loop=f'Loop {n + 1} of {g}' if n else f'Loop of {g}', group=g, carried_by=a.on, axis=a.name, cables=len(part), what=', '.join(q[0] for q in part), low=round(reach[0], 1), high=round(reach[1], 1), bend_mm=round(max(q[2] for q in part), 1))  # fmt: skip
        if not kind:
            row['state'] = 'OPEN: ' + r
            out.append(row)
            continue
        spot = lambda x, E: f'{r[x][0]:.0f} mm of strap, side {"-+"[r[x][3] > 0]}{"xyz"[r[x][1]]} at ' + ' '.join(f'{v:.0f}' for v in np.array(E).mean(0))  # fmt: skip
        row.update(
            kind=kind, bend_mm=round(float(r['bend']), 1), length_mm=r['length'],
            clamp_moving=' '.join(f'{v:.1f}' for v in r['moving'].ravel()), clamp_still=' '.join(f'{v:.1f}' for v in r['still'].ravel()),
            strap_moving=spot('strap_moving', r['strap_moving'][2]), strap_still=spot('strap_still', r['strap_still'][2]),
            shape=r['shape'], rooms=np.round(np.array(r['rooms'], float), 1),
        )  # fmt: skip
        row['state'] = 'free'
        out.append(row)
    return out


def wound(length, r, thick, side):
    """Radians that a bundle covers when it lies in layers on a hub (side 1) or along a wall (side -1) of radius r."""
    a = length / (r + side * thick / 2)
    for _ in range(60):  # each further layer lies one thickness farther from the hub or the wall
        a = length / (r + side * (thick / 2 + max(0.0, a / 2 / math.pi - 1) / 2 * thick))
    return a


def pocketed(cell, c, reach, rows=None):
    """Faults of the loose coils in round pockets, inputs/cell_coils.csv: too short a turn, too sharp a bend, no such pocket."""
    out = []
    shapes = [r for r in cc.rows(cell, 'data/shapes.csv') if r['shape'] == 'rod']
    for r in cc.rows('inputs', 'cell_coils.csv') if rows is None else rows:
        if r['cell'] != cell:
            continue
        say = f'{cell}: {r["cable"]} in the pocket of {r["pocket"]}'
        a = next((a for a in c.axes if a.group == r['group']), None)
        v = {
            k: float(r[k])
            for k in ('hub_r_mm', 'wall_r_mm', 'high_mm', 'bundle_mm', 'bend_mm', 'length_mm', 'ends_deg')
        }
        if not a or not a.turns:
            out.append(f'{say}: {r["group"]} does not turn')
            continue
        k = int(np.argmax(np.abs(a.way)))
        o = [i for i in range(3) if i != k]
        end = lambda q: np.array([[float(q[x + n]) for x in 'xyz'] for n in '01'])
        round_ = lambda name, op: [(float(q['r']), abs(end(q)[1][k] - end(q)[0][k])) for q in shapes if q['name'] == name and q['what'] == op and np.abs(end(q)[:, o] - np.array(a.at, float)[o]).max() < 0.1]  # fmt: skip
        if not any(R >= v['wall_r_mm'] - 0.05 and h >= v['high_mm'] - 0.05 for R, h in round_(r['pocket'], 'cut')):
            out.append(f'{say}: the part has no round pocket of {v["wall_r_mm"]:g} mm that is {v["high_mm"]:g} mm deep')
        if not any(abs(R - v['hub_r_mm']) < 0.05 for R, _ in round_(r['hub'], 'add')):
            out.append(f'{say}: {r["hub"]} is no hub of {v["hub_r_mm"]:g} mm')
        tight = wound(v['length_mm'], v['hub_r_mm'], v['bundle_mm'], 1)
        loose = wound(v['length_mm'], v['wall_r_mm'], v['bundle_mm'], -1)
        turn = reach[a.group][1] - reach[a.group][0]
        if math.degrees(tight - loose) < turn + 5:
            out.append(f'{say}: it follows {math.degrees(tight - loose):.0f} degrees, the programs turn by {turn:.0f}')
        low, high = (v['ends_deg'] + q for q in reach[a.group])  # its ends are holes, so it cannot choose its winding
        if low < math.degrees(loose) + 5 or high > math.degrees(tight) - 5:
            out.append(f'{say}: its ends ask for {low:.0f} to {high:.0f} degrees of winding, it has room for {math.degrees(loose):.0f} to {math.degrees(tight):.0f}')  # fmt: skip
        if v['hub_r_mm'] + v['bundle_mm'] / 2 < v['bend_mm']:
            out.append(f'{say}: it is bent to {v["hub_r_mm"] + v["bundle_mm"] / 2:.1f} mm and needs {v["bend_mm"]:g}')
        if v['bundle_mm'] > v['high_mm'] - 0.5:
            out.append(f'{say}: the bundle jams in the height of the pocket')
        if math.ceil(tight / 2 / math.pi) * v['bundle_mm'] > v['wall_r_mm'] - v['hub_r_mm'] - 1:
            out.append(f'{say}: its layers fill the pocket')
    return out


def faults(cell, c, need, R, reach, drew=None):
    """What data/loops.csv does not say any more: cables without a loop, too sharp bends, ways that got longer."""
    out = []
    for g, L in need.items():
        mine = [r for r in R if r['group'] == g and r['state'] == 'free']
        held = {n: r for r in mine for n in r['what'].split(', ')}
        for name, _, bend in L:
            if name not in held:
                out.append(f'{cell} {g}: {name} has no loop')
            elif float(held[name]['bend_mm']) < bend - 0.6:
                out.append(f'{cell} {g}: {name} is bent to {held[name]["bend_mm"]} mm and needs {bend:.0f}')
        out += [f'{cell} {g}: {r["loop"]} still leads {n}' for n, r in held.items() if n not in {q[0] for q in L}]
        for r in mine:
            if float(r['low']) > reach[g][0] + 0.1 or float(r['high']) < reach[g][1] - 0.1:
                out.append(f'{cell} {g}: {r["loop"]} follows {r["low"]} to {r["high"]}, the programs go from {reach[g][0]:.1f} to {reach[g][1]:.1f}')  # fmt: skip
    out += [f'{cell}: {r["loop"]} has no group with cables' for r in R if r['group'] not in need]
    axis = {a.group: a for a in c.axes}
    for r, L in chains(cell, need, drew):
        out += [f'{cell} {r["group"]}, inputs/cell_chains.csv: {q}' for q in claims(r, L, axis[r['group']])]
        if not any(
            q['clamp_moving'] and np.allclose(*([float(v) for v in p['clamp_moving'].split()] for p in (q, r)))
            for q in R
        ):
            out.append(f'{cell} {r["group"]}: data/loops.csv does not have the loop of inputs/cell_chains.csv')
    return out + pocketed(cell, c, reach)


def tables(cell):
    c = cc.Cell(cell)
    return cell, c, riders(cell, c), cc.rows(cell, 'data/loops.csv'), played(cell, c)


def test(cell):
    """Plants faults in the lists of one cell. Returns those that nobody noticed."""
    cell, c, need, R, reach = tables(cell)
    r, g = R[0], R[0]['group']
    other = lambda **k: [dict(r, **k), *R[1:]]
    planted = {
        'a loop is missing': (need, R[1:], reach),
        'a loop that was not found': (need, other(state='OPEN'), reach),
        'one more cable': (need | {g: [*need[g], ('W planted', 6.0, 45.0)]}, R, reach),
        'a cable less': (need | {g: need[g][1:]}, R, reach),
        'half the bend': (need, other(bend_mm=float(r['bend_mm']) / 2), reach),
        'a longer way': (need, R, reach | {g: (reach[g][0] - 9, reach[g][1])}),
        'a group that carries nothing now': ({k: v for k, v in need.items() if k != g}, R, reach),
    }
    out = [f'{cell}: planted fault not found: {n}' for n, (a, b, d) in planted.items() if not faults(cell, c, a, b, d)]
    axis = {a.group: a for a in c.axes}
    for r, L in chains(cell, need):
        E, F = ([float(v) for v in r[k].split()] for k in ('clamp_moving', 'clamp_still'))
        k = int(np.argmax(np.abs(axis[r['group']].way)))
        up = [i for i in range(3) if i != k and abs(E[i] - F[i]) > 1][0]
        text = lambda P, i, by: ' '.join(f'{v + by * (j % 3 == i):g}' for j, v in enumerate(P))
        wrong = {
            'a loop that somebody drew and nobody saved': dict(clamp_moving=text(E, k, 1), clamp_still=text(F, k, 1)),
            'clamps that do not stand over each other': dict(clamp_still=text(F, 3 - k - up, 5)),
            'clamps that stand too near': dict(clamp_still=text(F, up, 0.5 * (E[up] - F[up]))),
            'cables that nobody knows': dict(leads='planted'),
        }
        if r['kind'].startswith('chain'):
            wrong['a chain of another size'] = dict(
                kind='chain 25 x 38, bend 75' if ' 57,' in r['kind'] else 'chain 25 x 57, bend 75'
            )
        for n, q in wrong.items():
            at = [p | q if p == r else p for p in cc.rows('inputs', 'cell_chains.csv')]
            if not faults(cell, c, need, R, reach, at):
                out.append(f'{cell}: planted fault not found: {n}')
        thick = need | {r['group']: [(n, 3 * d, b) if (n, d, b) in L else (n, d, b) for n, d, b in need[r['group']]]}
        if not faults(cell, c, thick, R, reach):
            out.append(f'{cell}: planted fault not found: cables three times as thick')
    for r in [r for r in cc.rows('inputs', 'cell_coils.csv') if r['cell'] == cell]:
        wrong = {
            'a coil that is too short': dict(length_mm=float(r['length_mm']) * 0.8),
            'a coil of stiffer wire': dict(bend_mm=float(r['bend_mm']) * 1.5),
            'a coil of thicker wire': dict(bundle_mm=float(r['bundle_mm']) * 2),
            'a wider pocket than the part has': dict(wall_r_mm=float(r['wall_r_mm']) + 1),
            'another hub': dict(hub_r_mm=float(r['hub_r_mm']) - 1),
            'an end a quarter turn further': dict(ends_deg=float(r['ends_deg']) + 90),
            'the length for other ends': dict(length_mm=float(r['length_mm']) + 20),
        }
        out += [f'{cell}: planted fault not found: {n}' for n, q in wrong.items() if not pocketed(cell, c, reach, [r | q])]  # fmt: skip
    return out


def main():
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or CELLS
    if '--check' in sys.argv or '--test' in sys.argv:
        bad = [q for cell in names for q in (test(cell) if '--test' in sys.argv else faults(*tables(cell)))]
        print('\n'.join(bad))
        print(f'cellloops: {"planted faults not found" if "--test" in sys.argv else "faults"} {len(bad)}')
        return len(bad)
    if '--less' in sys.argv:
        for cell in names:
            write(cell, less(riders(cell, cc.Cell(cell)), cc.rows(cell, 'data/loops.csv')))
        return 0
    bad = 0
    with ProcessPoolExecutor(3) as pool:
        for cell in names:
            R = plan(cell, pool, only=next((a[7:].split(',') for a in sys.argv if a.startswith('--only=')), ()))
            shut = [r for r in R if r['state'] != 'free']
            print(f'{cell}: {len(R)} bundles that move, {len(R) - len(shut)} have room', flush=True)
            for r in shut:
                print(f'    {r["group"]} on {r["carried_by"]}: {r["state"]} ({r["cables"]} cables, bend {r.get("bend_mm")} mm)', flush=True)  # fmt: skip
            bad += len(shut)
            write(cell, R)
    return bad


def less(need, R):
    out = []
    for r in R:
        names = r['what'].split(', ')
        left = [n for n in names if n in {q[0] for q in need.get(r['group'], ())}]
        if left:  # a loop that leads nothing goes as a whole
            out.append(r | dict(what=', '.join(left), cables=len(left)))
    return out


def write(cell, R):
    f = io.StringIO()
    w = csv.DictWriter(f, KEYS, restval='', lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(R)
    (HOME / cell / 'data/loops.csv').write_text(f.getvalue(), encoding='utf-8', newline='')


if __name__ == '__main__':
    sys.exit(main() > 0)
