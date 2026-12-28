"""Moves of the gauge cell for any part whose shape is known, and data/jobs.csv: what the cell can do for every made part.

python design/Gauge/src/plan.py [part]    all parts, or the plan of one part in words
job(part) gives the list for the control program: .rows as in data/moves.csv, .sizes as in data/pieces.csv.

The part hangs in the jaws while the tools stand still. For each of its two flat sides the arm leads the cone along every sharp edge that looks down,
2.7 mm beside it as the ring demands. Where an edge lies in a hole or slot that is too narrow, the part stays a little higher than the ring, so that only the
upper, thinner end of the cone cuts. Then the height of the arm sets the chamfer, not the ring. So the ball touches the lower side of such a part first.
"""

import csv
import functools
import json
import math
import re
import sys

import numpy as np
import shapely
import shapely.geometry as G
from shapely.ops import unary_union

sys.dont_write_bytecode = True
import posed  # noqa: E402
import shapes  # noqa: E402
from cell import BALL, FLOOR, HOME, JAW, JW, OPEN, PAD, RB, RING, TIP, TRAY_IN, TRAY_OUT, WAY, XB, XC, XE, XP, XT, YB, YC, YP, ZB, ZT  # noqa: E402, E501  # fmt: skip
from posed import Grip, Posed, Room, back, turn  # noqa: E402

P = {
    r['name']: float(r['value']) for r in csv.DictReader(open(HOME / 'inputs/process.csv', encoding='utf-8-sig'))
}  # noqa: SIM115
AXES = {r['axis']: r for r in csv.DictReader(open(HOME / 'data/axes.csv', encoding='utf-8-sig'))}  # noqa: SIM115
CONE = P['cone_mm']  # height of the cone over the ring, and its radius there
OUT = P['beside_mm']
WIDE = CONE - OUT  # width of the chamfer
HOP = 1509.0  # lower side of a part that passes over probe, cutter and brush
NEAR = 3.0  # mm before the ball touches
CLEAR = 2.0  # mm between the part and the front pad while it goes up or down
THIN = 0.5  # mm, the cone does not cut with less radius than this: its two edges meet there. Assumption
RAISED = (0.0, 0.9, 1.7, 2.2)  # mm between the ring and the part, for narrow holes and slots
STEP = 1.0  # mm between two places that are looked at along an edge
LIMIT = 1.2  # friction over load, as in verify/src/models/gauging.rs
PRESS = 60.0  # N of the pads, from the axis Pad in cell.py
STEM = 17.0  # mm, below the ball the stem is thin only over this length
SPACE = {'X': (float(AXES['X']['low']), float(AXES['X']['high'])), 'Y': (float(AXES['Y']['low']), float(AXES['Y']['high']))}  # fmt: skip
ARM = (XC + SPACE['X'][0], XC + SPACE['X'][1], YC - SPACE['Y'][1], YC - SPACE['Y'][0])  # where the arm can stand
TOOL = {'Cutter', 'Ring'}  # they touch the part on purpose, and are looked at apart


class No(Exception):
    """The cell cannot take this part, in plain words."""


@functools.cache
def room():
    return Room()


# --- how to hold it


def once(f):
    """Keeps what was found for a part, as grips and pads are looked for again and again."""

    @functools.wraps(f)
    def g(s, *a):
        if (f.__name__, *a) not in s.kept:
            s.kept[f.__name__, *a] = f(s, *a)
        return s.kept[f.__name__, *a]

    return g


def contact(s, x0, y, w, low, high, way):
    """Where a pad lies on the part: how far each strip of 1 mm height is touched, as a grid over y and z. The pad stops at the
    first metal, so x0 is the outermost point of the part within its window."""
    ys = np.arange(y - w + 0.5, y + w, 1.0)
    zs = np.linspace(low, high, max(2, math.ceil(high - low)) + 1)
    zs = (zs[1:] + zs[:-1]) / 2
    on = np.zeros((len(zs), len(ys)), bool)
    for i, z in enumerate(zs):
        A = next((A for a, b, A in s.slabs if a <= z <= b), None)
        if A is not None:
            on[i] = shapely.contains_xy(A, np.full(len(ys), x0 - way * 0.06), ys)
    for k, c, z, a, b, d in s.cross:
        if k == 'x' and a - 0.1 < x0 - way * 0.06 < b + 0.1:
            on &= np.hypot(ys[None, :] - c, zs[:, None] - z) > d / 2
    return ys, zs, on


@once
def grips(s, slim=False):
    """Places for the jaws, the best ones first."""
    w, out = (5.0 if slim else JW), []
    kg, mid = s.kg(), s.middle()
    levels = sorted({q for a, b, _ in s.slabs for q in (a, b)})
    base = (
        s.t / 2
        if s.t < P['thin_below_mm']
        else max(s.t - 1.8, CONE + 0.2) if s.t < 8 else min(max(0.4 * s.t, 4.0), 25.0)
    )
    highs = {round(base, 2)} | {round(q + e, 2) for q in levels[1:-1] for e in (0.6, CONE + 0.6)}
    highs = [h for h in sorted(highs) if (h >= CONE + 0.2 or s.t < P['thin_below_mm']) and h <= s.t - 1.4]
    reach = s.l / 2 - min(w, s.l / 2 - 1)
    places = sorted({round(v, 1) for v in (*np.arange(-reach, reach + 0.1, max(3.0, s.l / 40)), 0.0, min(max(mid[1], -reach), reach))}, key=lambda v: abs(v - mid[1]))  # fmt: skip
    for high in highs:
        top = min(high + 60.0, s.t)
        U = s.under(high, s.t)
        for y in places:
            v = U.intersection(G.box(-1e3, y - w, 1e3, y + w))
            if v.is_empty:
                continue
            x0, _, x1, _ = v.bounds
            half = (x1 - x0) / 2
            if not 2.0 <= half <= 81.0:
                continue
            if slim and s.t > high + 33.5:  # over their narrow end these jaws are as wide as the others
                x2, _, x3, _ = (
                    s.under(high + 33.5, s.t).intersection(G.box(-1e3, y - JW - 0.5, 1e3, y + JW + 0.5)).bounds
                )
                if not (x2 > x0 - 0.05 and x3 < x1 + 0.05):
                    continue
            ys, zs, a = contact(s, x1, y, w, high, top, 1)
            _, _, b = contact(s, x0, y, w, high, top, -1)
            both = a & b
            n = both.sum()
            if n * (zs[1] - zs[0] if len(zs) > 1 else top - high) < 8 or np.ptp(ys[both.any(0)]) < min(6.0, s.l / 2):
                continue
            Z, Y = np.meshgrid(zs, ys, indexing='ij')
            cy, cz = Y[both].mean(), Z[both].mean()
            rub = 2 * P['friction'] * P['grip_N']
            has = rub * np.hypot(Y[both] - cy, Z[both] - cz).mean()
            far = s.l / 2 + abs(cy)
            tilt = kg * 9.81 * abs(mid[1] - cy) + P['ring_N'] * far
            use = math.hypot(tilt / has, (kg * (9.81 + P['accel_ms2']) + P['ring_N']) / rub)
            if use * LIMIT > 1:
                continue
            out.append(Grip((x0 + x1) / 2, y, half, high, slim, 1 / use, n))
    # what lies under a jaw is out of reach for the cone, so the best place hides the fewest edges
    E = s.edges()

    def cost(g):
        hidden = 0.0
        for z, _, L in E:
            if g.high < z + CONE + 0.2:
                r = CONE + 1 if g.high > z else 10.0
                hidden += sum(L.intersection(j.buffer(r)).length for j in room().tips(g))
        return hidden + 0.05 * abs(g.y - mid[1]) + 0.3 * abs(g.x) + 3 / g.safe

    return sorted(out, key=cost)


@once
def held(s, x, z):
    """Can the two pads hold the part on the line (x, z)? The flat ends it presses on, or None."""
    got = ends(s, x, z)
    if not got:
        return None
    front, rear, arm = got
    long, kg, mid = rear - front, s.kg(), s.middle()
    if not OPEN - WAYPAD <= long <= OPEN:
        return None
    share = max(rear - mid[1], mid[1] - front) / long * kg * 9.81
    away = math.hypot(x - mid[0], z - mid[2])
    rub = P['friction'] * PRESS
    if math.hypot(share / rub, kg * 9.81 * away / (rub * arm)) * LIMIT > 1:
        return None
    if far_from(s, x, z) > 88:  # the carriage of the back pad runs beside the part
        return None
    for end, out, wide, deep in ((front, -1, 36.0, 6.2), (rear, 1, 88.0, 5.8)):  # beside the front pad stands the motor
        more = out * (s.l / 2 * out - end)
        if more < 0.3:
            continue
        beyond = G.box(-1e3, end + 0.3, 1e3, 1e3) if out > 0 else G.box(-1e3, -1e3, 1e3, end - 0.3)
        A = [(a, b, q) for a, b, A in s.slabs if not (q := A.intersection(beyond)).is_empty]
        near = min(math.hypot(max(q.bounds[0] - x, 0, x - q.bounds[2]) if q.geom_type == 'Polygon' else 0, max(a - z, 0, z - b)) for a, b, q in A)  # fmt: skip
        far = max(far_from(s, x, z, A), 0)
        if near < 9 or more > (deep if far < wide else 1.3):
            return None
    return front, rear


def far_from(s, x, z, slabs=None):
    return max(
        math.hypot(v - x, h - z) for a, b, A in slabs or s.slabs for v in (A.bounds[0], A.bounds[2]) for h in (a, b)
    )


def heights(s):
    mid = s.middle()[2]
    return sorted(
        {round(v, 2) for v in (mid, s.t / 2, *((p + q) / 2 for p, q, _ in s.slabs))}, key=lambda v: abs(v - mid)
    )


def pads(s, a, bs):
    """A line along y on which the two pads can press while the part is turned over from grip a to one of bs: (x, z, front, back)."""
    mid = s.middle()
    # the arm ends just over the pads, so a grip may only lie on the near side of their line
    for b in bs:
        lo, hi = a.x, -b.x
        if lo > hi + 0.01:
            continue
        for x in sorted(
            {round(min(max(v, lo), hi), 2) for v in (mid[0], lo, hi, (lo + hi) / 2)}, key=lambda v: abs(v - mid[0])
        ):
            for z in heights(s):
                got = held(s, x, z)
                if got:
                    return b, (x, z, *got)
    return None


WAYPAD = float(AXES['Pad']['high'])


def ends(s, x, z):
    """The flat ends of the part round a line along y: front, back, and the mean lever of the smaller contact. None if they are not flat."""
    R, n = 7.0, 15
    q = (np.arange(n) + 0.5) / n * 2 * R - R
    X, Z = np.meshgrid(q, q, indexing='ij')
    on = np.hypot(X, Z) < R
    out = []
    for way in (-1, 1):
        face = np.full(X.shape, np.nan)
        for a, b, A in s.slabs:
            rows = np.flatnonzero((z + q > a) & (z + q < b))
            if not len(rows):
                continue
            for i in range(n):
                L = A.intersection(G.LineString([(x + q[i], -1e3), (x + q[i], 1e3)]))
                if not L.is_empty:
                    face[i, rows] = L.bounds[1] if way < 0 else L.bounds[3]
        face[~on] = np.nan
        for k, c, h, a, b, d in s.cross:
            if k == 'y' and (a if way < 0 else -b) < (-s.l / 2 + 0.1):
                face[np.hypot(X + x - c, Z + z - h) < d / 2] = np.nan
        if np.isnan(face).all():
            return None
        y = np.nanmin(face) if way < 0 else np.nanmax(face)
        flat = np.abs(face - y) < 0.05
        area = flat.sum() * (2 * R / n) ** 2
        if area < 12 or abs(X[flat].mean()) > 2.5 or abs(Z[flat].mean()) > 2.5:
            return None
        out.append((y, np.hypot(X[flat], Z[flat]).mean()))
    return out[0][0], out[1][0], min(out[0][1], out[1][1])


# --- the ways of the tool


def cone_free(s, z, up, raise_, o, g, Q):
    """Which places Q (n x 2, on the part) can the cutter take under a face at height z, `raise_` over its ring? Only the cone and
    its ring here, the rest of the cell is looked at in Room.blocked."""
    tip = CONE - raise_
    ok = np.ones(len(Q), bool)
    pts = shapely.points(Q)
    ring = s.under(max(z - raise_ - 8, -1.0), z - 0.03) if z > 0.03 else None
    if ring is not None and raise_ > 0:
        body = s.under(z - raise_, z - 0.03)  # beside the cone between the face and the ring
        if not body.is_empty:
            ok &= shapely.distance(body, pts) > CONE + 0.2
        ring = s.under(max(z - raise_ - 8, -1.0), z - raise_ - 0.03) if z - raise_ > 0.03 else None
    if ring is not None and not ring.is_empty:
        ok &= shapely.distance(ring, pts) > 9.3
        if z - raise_ > 5.7:  # the foot of the ring is wider
            foot = s.under(max(z - raise_ - 8.4, -1.0), z - raise_ - 5.6)
            if not foot.is_empty:
                ok &= shapely.distance(foot, pts) > 13.4
    for a, _, A in s.slabs:
        if z + 0.03 < a < z + tip + 0.15:
            ok &= shapely.distance(A, pts) > max(tip - (a - z), 0.0) + 0.1
    for j in room().tips(g):
        if g.high < z + tip + 0.2:
            r = CONE + 0.7 if g.high > z - raise_ + 0.2 else 9.7
            ok &= shapely.distance(j, pts) > r
    return ok


def arms(Q, g, c, tool):
    """Where the arm stands when the point Q of the part is over the tool."""
    x, y = turn(c, Q[:, 0] - g.x, Q[:, 1] - g.y)
    return np.stack([tool[0] - x, tool[1] - y], 1)


def inside(A):
    return (A[:, 0] >= ARM[0]) & (A[:, 0] <= ARM[1]) & (A[:, 1] >= ARM[2]) & (A[:, 1] <= ARM[3])


class Run:
    """The cone goes along these places of the part without a stop."""

    def __init__(s, z, raise_, c, Q, kind):
        s.z, s.raise_, s.c, s.Q, s.kind = z, raise_, c, Q, kind


def pieces(mask):
    """Unbroken stretches of a mask as (first, last + 1)."""
    e = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(e[::2], e[1::2]))


def around(s, g, order, left, level=True):
    """Runs of the cone along everything of the edges `left` that it can reach with this grip. Takes from `left` what is done.
    level: the ball has touched the lower side, so the part may stay over the ring."""
    out = []
    for raise_ in RAISED if level else RAISED[:1]:
        o = OUT - raise_
        for n, (z, i, E) in enumerate(left):
            if E.length < 0.2:
                continue
            M = s.slabs[i][2]
            small = []
            # a hole that is narrower than the cone gets it straight from below
            for x, y, a, b, d in s.holes:
                h = CONE - WIDE - d / 2
                if (
                    raise_ == 0
                    and (level or h <= 0)
                    and abs(a - z) < 0.05
                    and d < 2 * OUT + 0.1
                    and d / 2 >= THIN
                    and b - a > d / 2 + WIDE + 0.2
                ):
                    small.append((x, y, d, max(h, 0.0)))
            for x, y, d, h in small:
                ring = E.intersection(G.Point(x, y).buffer(d / 2 + 0.1))
                if ring.length < 0.5:
                    continue
                Q = np.array([[x, y]])
                if not cone_free(s, z, i, h, 0, g, Q)[0]:
                    continue
                for c in order:
                    A = arms(Q, g, c, (XE, YP))
                    if inside(A)[0] and not room().blocked(s, g, A, c, RING + h - z, skip=TOOL)[0]:
                        out.append(Run(z, h, c, Q, 'small'))
                        E = posed.merged(posed.lines(E.difference(G.Point(x, y).buffer(d / 2 + 0.15))))
                        break
            if E.length >= 0.2:
                rim = M.buffer(o, quad_segs=7).boundary
                for L in posed.lines(rim):
                    L = shapely.segmentize(L, STEP)
                    Q = np.asarray(L.coords)
                    want = shapely.distance(E, shapely.points(Q)) < o + 0.05
                    if not want.any():
                        continue
                    can = np.zeros(len(Q), bool)
                    can[want] = cone_free(s, z, i, raise_, o, g, Q[want])
                    for c in order:
                        if not can.any():
                            break
                        w = np.flatnonzero(can)
                        A = arms(Q[w], g, c, (XE, YP))
                        ok = inside(A)
                        ok[ok] = ~room().blocked(s, g, A[ok], c, RING + raise_ - z, skip=TOOL)
                        now = np.zeros(len(Q), bool)
                        now[w[ok]] = True
                        closed = np.allclose(Q[0], Q[-1])
                        if closed and now.all():
                            runs = [np.vstack([Q, Q[1:2]])]
                        else:
                            order_ = np.arange(len(Q) - closed)
                            if closed and not now.all():
                                order_ = np.roll(order_, -int(np.flatnonzero(~now)[0]))
                            m = now[order_]
                            runs = [Q[order_[a:b]] for a, b in pieces(m)]
                        for q in runs:
                            way = G.LineString(q) if len(q) > 1 else G.Point(q[0])
                            got = E.intersection(way.buffer(o + 0.06)).length
                            if got < 0.4:
                                continue
                            if len(q) > 1:
                                q = np.asarray(shapely.simplify(way, 0.006).coords)
                            else:
                                q = np.vstack([q, q])
                            out.append(Run(z, raise_, c, q, 'edge'))
                            E = posed.merged(posed.lines(E.difference(way.buffer(o + 0.06))))
                        can &= ~now
            left[n] = (z, i, E)
    return out


def bristles(s, g, order, corners):
    """Upright corners that the brush reaches: (arm places and heights for each), and the corners that stay."""
    out, stay = [], []
    for q in corners:
        x, y, a, b, u, v = q
        lows = ZB[0] - a, ZB[1] - b
        lo, hi = min(lows), max(lows)
        U = s.under(ZB[0] - hi, ZB[1] - lo)
        done = False
        if lo + g.high - JAW < float(AXES['Z']['low']):
            stay.append(q)
            continue
        for n in (v, u, None):
            n = n or ((u[0] + v[0]) / math.sqrt(2), (u[1] + v[1]) / math.sqrt(2))
            at = np.array([[x + n[0] * (RB + e), y + n[1] * (RB + e)] for e in (-2.0, 6.0)])
            far = shapely.distance(U, shapely.points(at))
            if far[0] < RB - 2.4 or far[1] < RB + 0.5:
                continue
            for c in order:
                A = arms(at, g, c, (XB, YB))
                if inside(A).all() and not room().blocked(s, g, A, c, lo, soft={'Brush'}).any():
                    out.append((c, A, lows, b - a))
                    done = True
                    break
            if done:
                break
        if not done:
            stay.append(q)
    return out, stay


# --- the ball


def stem_free(s, Q, deep, g, touch=0.0):
    """May the ball and its stem stand at Q while the ball reaches `deep` over the lowest point of the part? touch: how much nearer
    than its radius the wall may be."""
    pts = shapely.points(Q)
    ok = np.ones(len(Q), bool)
    for lo, hi, r in ((deep - 2 * BALL, deep + 0.3, BALL - touch - 0.01), (deep - STEM, deep - BALL, 0.9), (deep - 37, deep - STEM, 2.2), (deep - 90, deep - 37, 20.5)):  # fmt: skip
        if hi <= 0:
            continue
        U = s.under(max(lo, -1), hi)
        if not U.is_empty:
            ok &= shapely.distance(U, pts) > r
    if g.high < deep + 0.5:
        ok &= ~np.any([shapely.distance(j, pts) < BALL + 1.5 for j in room().tips(g)], 0)
    return ok


def wall(s, x, y, way, deep):
    """Is there a flat upright wall where the ball touches, all round the point (x, y) and 2 mm high? way: from the ball into it."""
    A = [A for a, b, A in s.slabs if a < deep - 0.2 and b > deep - 2 * BALL + 0.2]
    if not A:
        return False
    side = (-way[1], way[0])
    for e in (-1.2, 0.0, 1.2):
        p, q = x + side[0] * e, y + side[1] * e
        for M in A:
            if not shapely.contains_xy(M, p + way[0] * 0.05, q + way[1] * 0.05) or shapely.contains_xy(M, p - way[0] * 0.05, q - way[1] * 0.05):  # fmt: skip
                return False
    k, c = ('x', y) if way[0] else ('y', x)
    at = x if way[0] else y
    return not any(q == k and a - 0.1 < at < b + 0.1 and math.hypot(cc - c, z - deep + BALL) < d / 2 + 1.6 for q, cc, z, a, b, d in s.cross)  # fmt: skip


def depths(s):
    """Heights over the lowest point that the top of the ball may reach at a wall: in the middle of each layer, off its edges."""
    out = []
    for a, b, _ in s.slabs:
        lo, hi = a + 2 * BALL + 0.45, min(b - 0.45, STEM - 1)
        if hi >= lo:
            out.append(round(min(hi, max(lo, min(a + 8.0, (a + b) / 2 + BALL))), 2))
        elif b - a >= 2 * BALL + 0.5 and b < STEM:
            out.append(round((a + b) / 2 + BALL, 2))
    return out


def sides(s, g, way, order, many):
    """Up to `many` places far apart at which the ball touches the side that `way` runs into: (c, place of the ball, depth)."""
    half = s.l / 2 if way[0] else s.w / 2
    spots = np.arange(-half + 2.0, half - 1.9, max(1.0, half / 60))
    out = []
    for deep in depths(s):
        A = s.under(deep - 1.8, deep - 0.2)
        L = shapely.bounds(shapely.intersection(A, [G.LineString([(-1e3, v), (1e3, v)] if way[0] else [(v, -1e3), (v, 1e3)]) for v in spots]))  # fmt: skip
        x = np.where(way[0] > 0, L[:, 0], L[:, 2]) if way[0] else spots
        y = spots if way[0] else np.where(way[1] > 0, L[:, 1], L[:, 3])
        q = ~np.isnan(x + y)
        x, y, v = x[q], y[q], spots[q]
        far = [np.c_[x - way[0] * (BALL + e), y - way[1] * (BALL + e)] for e in (0.0, NEAR)]
        q = stem_free(s, far[0], deep, g) & stem_free(s, far[1], deep, g)
        for c in order:
            M = [arms(f, g, c, (XP, YP)) for f in far]
            can = q & inside(M[0]) & inside(M[1])
            for m in M:
                can[can] = ~room().blocked(s, g, m[can], c, TIP - deep, soft={'Probe'})
            own = np.flatnonzero(can)
            fine = lambda i: wall(s, x[i], y[i], way, deep)  # noqa: E731, B023
            if many == 1:
                pick = [next((i for i in own[np.argsort(abs(v[own]))] if fine(i)), None)]
            else:
                pick = [next((i for i in own if fine(i)), None), next((i for i in own[::-1] if fine(i)), None)]
                if pick[0] is not None and v[pick[1]] - v[pick[0]] < 4:
                    pick = pick[:1]
            pick = [(c, np.stack([f[i] for f in far]), deep) for i in pick if i is not None]
            if len(pick) > len(out):
                out = pick
            if len(out) >= many:
                return out
    return out


def bare(s, h):
    """Where a hole has its own wall: the deepest stretch that no wider hole on the same line takes away. The lowest one counts."""
    x, y, a, b, d = h
    cut = [q[2:4] for q in s.holes if q[4] > d + 0.01 and math.hypot(q[0] - x, q[1] - y) < 0.05]
    cut += [sorted((q[2], q[2] + q[3] * (q[4] - q[5]) / 2)) for q in s.sinks if math.hypot(q[0] - x, q[1] - y) < 0.05]
    out = [(a, b)]
    for u, v in cut:
        out = [(p, q) for lo, hi in out for p, q in ((lo, min(hi, u)), (max(lo, v), hi)) if q - p > 0.05]
    return min(out, default=(a, a))


def round_wall(s, x, y, way, d, deep):
    """Is the wall of the hole whole where the ball touches it?"""
    near, far = ((x + way[0] * r, y + way[1] * r) for r in (d / 2 - 0.05, d / 2 + 0.07))
    A = [A for a, b, A in s.slabs if a < deep - 0.3 and b > deep - 2 * BALL + 0.3]
    if not A or not all(shapely.contains_xy(M, *far) and not shapely.contains_xy(M, *near) for M in A):
        return False
    k, c, at = ('x', far[1], far[0]) if way[0] else ('y', far[0], far[1])
    for q, cc, z, a, b, dia in s.cross:
        side = c if q == k else at
        if math.hypot(cc - side, z - deep + BALL) < dia / 2 + 1.2 and a - 0.1 < (at if q == k else c) < b + 0.1:
            return False
    return True


def bores(s, g, order, wanted):
    """Upright holes that the ball can touch from below: (index in wanted, c, middle, half way, depth)."""
    out = []
    for n, (x, y, *_, d) in enumerate(wanted):
        if d < P['ball_least_mm']:
            continue
        a, b = bare(s, wanted[n])
        e = d / 2 - BALL
        lo, hi = a + 2 * BALL + 0.45, b - 0.45
        if a < 0.05 and s.slabs:
            lo = max(lo, a + 2 * BALL + 0.6)
        for deep in sorted(
            {round(min(max(v, lo), hi), 2) for v in ((a + b) / 2 + BALL, lo, hi)}, key=lambda v: v > STEM - 1
        ):
            if hi < lo:
                break
            done = False
            for c in order:
                w = back(c, 0.0, 1.0)
                Q = np.array([[x, y], [x + w[0] * e, y + w[1] * e], [x - w[0] * e, y - w[1] * e]])
                if not stem_free(s, Q, deep, g, 0.05).all():
                    continue
                if not all(round_wall(s, x, y, (f * w[0], f * w[1]), d, deep) for f in (-1, 1)):
                    continue
                M = arms(Q, g, c, (XP, YP))
                if inside(M).all() and not room().blocked(s, g, M, c, TIP - deep, soft={'Probe'}).any():
                    out.append((n, c, (x, y), e, deep))
                    done = True
                    break
            if done:
                break
    return out


def unders(s, g, order, many=1):
    """Places of the lower side for the ball, off all edges and holes."""
    A = s.slabs[0][2]
    sunk = [G.Point(q[0], q[1]).buffer(q[4] / 2) for q in s.sinks if q[2] < 0.05 and q[3] > 0]
    if sunk:
        A = A.difference(unary_union(sunk))
    M = A.buffer(-2.5)
    if M.is_empty:
        M = A.buffer(-1.3)
    if M.is_empty:
        return []
    x0, y0, x1, y1 = M.bounds
    X, Y = np.meshgrid(np.linspace(x0, x1, 9), np.linspace(y0, y1, 41))
    Q = np.c_[X.ravel(), Y.ravel()]
    Q = Q[shapely.contains_xy(M, Q[:, 0], Q[:, 1])]
    if not len(Q):
        p = M.representative_point()
        Q = np.array([[p.x, p.y]])
    for c in order:
        A = arms(Q, g, c, (XP, YP))
        ok = inside(A)
        ok[ok] = ~room().blocked(s, g, A[ok], c, TIP, soft={'Probe'})
        good = Q[ok]
        if not len(good):
            continue
        if many == 1:
            near = good[np.argmin(np.hypot(good[:, 0] - g.x, good[:, 1] - g.y))]
            return [(c, near)]
        good = good[np.argsort(good[:, 1])]
        pick = np.unique(np.linspace(0, len(good) - 1, many).round().astype(int))
        return [(c, good[i]) for i in pick]
    return []


# --- the program


def seconds(way, speed, accel):
    return 2 * math.sqrt(way / accel) if way < speed * speed / accel else way / speed + speed / accel


class Program:
    """Writes the rows. It knows where every axis stands, and the time that the cell needs."""

    def __init__(s, name, part, metal):
        s.name, s.part, s.metal = name, part, metal
        s.rows, s.sizes, s.at, s.station, s.c, s.time = [], [], {}, '', 0, 0.0
        s.g = None
        s.high = 0.0  # Z
        s.touches = 0

    def do(s, what, station, to=None, piece='', act='', by='', feed=0.0):
        to = {k: round(float(v), 3) + 0.0 for k, v in (to or {}).items()}
        long = 0.0
        for k, v in to.items():
            q = AXES[k]
            if not float(q['low']) - 0.001 <= v <= float(q['high']) + 0.001:
                raise No(f'the axis {k} ends before {what}')
            long = max(long, seconds(abs(v - s.at.get(k, v)), float(q['speed']), float(q['accel'])))
        if feed:
            long = math.hypot(*(to[k] - s.at[k] for k in ('X', 'Y') if k in to)) / feed
        s.time += long
        s.at |= to
        text = ';'.join(f'{k}={v:g}' for k, v in to.items())
        s.rows.append(dict(motor=s.name, step=len(s.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip
        s.station = station

    def z(s, bottom):
        return {'Z': bottom + s.g.high - JAW}

    def xy(s, A):
        return {'X': A[0] - XC, 'Y': YC - A[1]}

    def jaws(s, gap):
        q = min(max(81.0 - s.g.half - gap, 0.0), WAY)
        return {'Grip': q, 'Grip B': q}

    def up(s, station):
        s.do('up', station, {'Z': 0.0} if station in ('load', 'turner') else s.z(min(HOP, JAW - s.g.high)))

    def enter(s, station, c):
        """From one station to the next high up, and there the turn of the wrist, far enough from the walls."""
        new = s.station != station
        if not new and c == s.c:
            return
        s.do('up', 'load' if new else station, {'Z': 0.0})
        if c != s.c or new:
            x, y = clear(s.part, s.g, XC + s.at['X'])
            s.do('clear of walls and pads', station, {'Y': YC - y, 'X': x - XC})
        if c != s.c:
            s.do('turns the part', station, {'C': float(c)})
            s.c = c
        s.up(station)


def clear(part, g, x):
    """Where the arm turns the part: near x, with room all round."""
    R = shapely.hausdorff_distance(G.Point(g.x, g.y), part.under(-1, 1e3))
    lo, hi = max(ARM[0], 4617.5 + R + 4), min(ARM[1], 5942 - R - 4, 5590.0)
    y = 2440.0 if R < 270 else 2448.0
    if lo > hi:
        raise No('no room to turn it in the cell')
    return min(max(x, lo), hi), y


def text_boxes(s, x, y, z):
    """The piece as boxes for data/pieces.csv. A round wall becomes strips that lie inside it."""
    out = []
    for a, b, A in s.slabs:
        for q in boxes(A):
            out.append((q[0] + x, q[1] + y, a + z, q[2] + x, q[3] + y, b + z))
    return '|'.join('box ' + ' '.join(f'{round(v, 2):g}' for v in q) for q in out)


def boxes(A, fine=2.0):
    """An area as rectangles that never leave it by more than a rounding."""
    out = []
    ys = {round(v, 3) for v in A.bounds[1::2]}
    for p in A.geoms if hasattr(A, 'geoms') else [A]:
        for r in (p.exterior, *p.interiors):
            c = np.asarray(r.coords)
            d = np.abs(np.diff(c, axis=0))
            for (px, py), (qx, qy), (dx, dy) in zip(c[:-1], c[1:], d):
                ys |= {round(py, 3)} if dx < 0.011 or dy < 0.011 else {round(py, 3), round(qy, 3)}
                del px, qx
    ys = sorted(ys)
    ys = [v for i, v in enumerate(ys) if i == 0 or v - ys[i - 1] > 0.02]
    run = {}
    for a, b in zip(ys, ys[1:]):
        n = 1 if b - a > 0 else 0
        del n
        L = [A.intersection(G.LineString([(-1e3, v), (1e3, v)])) for v in (a + 0.001, (a + b) / 2, b - 0.001)]
        spans = None
        for q in L:
            now = [(min(p[0] for p in g.coords), max(p[0] for p in g.coords)) for g in posed.lines(q)]
            spans = now if spans is None else [(max(u[0], v[0]), min(u[1], v[1])) for u in spans for v in now if min(u[1], v[1]) - max(u[0], v[0]) > 0.02]  # fmt: skip
        keep = {}
        for u, v in spans or []:
            k = round(u, 2), round(v, 2)
            keep[k] = run.pop(k) if k in run else a
        out += [(k[0], y0, k[1], a) for k, y0 in run.items()]
        run = keep
    out += [(k[0], y0, k[1], ys[-1]) for k, y0 in run.items()]
    del fine
    return out


class Plan:
    """The whole visit of one part in one pose. Raises No if the cell can do nothing with it."""

    def __init__(s, name, part, metal, sizes=(), turned=None, slim=None):
        s.name, s.metal = name, metal
        s.A, s.B = part, part.turned()
        s.sizes = list(sizes)
        s.order = (90, -90, 0, 180) if part.l > P['long_mm'] else (0, 180, 90, -90)
        s.p = Program(name, part, metal)
        s.why = []
        s.done_sizes = []
        slim = part.l < 3 * 16 if slim is None else slim
        got = s.hold(slim)
        if got is None and not slim:
            got = s.hold(True)
        if got is None:
            raise No('no two flat sides for the jaws')
        s.ga, s.gb, s.line = got
        s.run()

    def hold(s, slim):
        a = grips(s.A, slim)
        if not a:
            return None
        b = grips(s.B, slim)
        for g in a[:12]:
            if not s.fits_tray(g):
                continue
            q = pads(s.A, g, b[:12]) if b else None
            if q:
                return g, q[0], q[1]
        g = next((g for g in a[:12] if s.fits_tray(g)), None)
        return g and (g, None, None)

    def fits_tray(s, g):
        x, y = s.tray(g)
        return ARM[0] - 0.01 <= x + g.x <= ARM[1] and ARM[2] <= y + g.y <= ARM[3]

    def tray(s, g):
        """Middle of the part in the first tray."""
        y = max(2172.0 + s.A.l / 2, ARM[2] - g.y)
        return TRAY_IN - min(g.x, 0.0) * 2 if g.x < 0 else TRAY_IN, min(y, ARM[3] - g.y)

    def run(s):
        p, A = s.p, s.A
        p.g = s.ga
        x, y = s.tray(s.ga)
        p.at = dict(X=TRAY_IN - XC, Y=160.0, Z=0.0, C=0.0, Pad=0.0, Turn=0.0, Grip=0.0, **{'Grip B': 0.0})
        if s.ga.slim:
            s.narrow()
        p.do('home', 'load', {'X': TRAY_IN - XC, 'Y': 160.0, 'Z': 0.0, 'C': 0.0, 'Pad': 0.0, 'Turn': 0.0})
        p.do('lies in the first tray', 'load', piece='part', act='make', by='0 0 0')
        p.do('lies in the first tray', 'load', piece='part', act='put', by='base')
        p.sizes.append(
            dict(motor=s.name, piece='part', shape='bodies', bodies=text_boxes(A, x, y, FLOOR), kg=round(A.kg(), 3))
        )
        p.do('over the part', 'load', p.xy((x + s.ga.x, y + s.ga.y)) | p.jaws(5) | {'C': 0.0})
        p.do('down', 'load', p.z(FLOOR))
        p.do('takes it from the first tray', 'load', p.jaws(0))
        p.do('takes it from the first tray', 'load', piece='part', act='put', by='C')
        p.up('load')
        s.left = []
        s.total = 0.0
        s.reached = dict(edges=0.0, corners=0.0)
        s.corners = A.corners()
        s.total += sum(q[3] - q[2] for q in s.corners) + A.rims()
        s.side(s.A, s.ga)
        if s.line:
            s.over()
            s.corners = [
                (-q[0], q[1], A.t - q[3], A.t - q[2], (-q[4][0], q[4][1]), (-q[5][0], q[5][1])) for q in s.corners
            ]
            s.side(s.B, s.g_now)
            last = s.B
        else:
            s.why.append('no flat ends for the pads, so only one side')
            E = s.B.edges()
            s.total += sum(e.length for *_, e in E)
            s.left += [(z, e) for z, _, e in E]
            last = s.A
        s.measure(last)
        p.enter('load', 0)
        u, v = s.tray(s.ga)
        u, v = u + TRAY_OUT - TRAY_IN, v
        g = p.g
        # turned over, the grip lies on the other side of the middle
        a = (min(max(u + g.x, ARM[0]), ARM[1]), min(max(v + g.y, ARM[2]), ARM[3]))
        p.do('over the second tray', 'load', p.xy(a))
        p.do('down', 'load', p.z(FLOOR))
        p.do('lies in the second tray', 'load', piece='part', act='put', by='base')
        p.do('lets go', 'load', p.jaws(5))
        p.up('load')

    def narrow(s):
        """The second pair of jaws, 10 mm wide at the tip."""
        for q in room().jaws(Grip(0, 0, 81.0, 0, True, 1, 0)):
            pass
        for side, n in ((1, ''), (-1, ' 2')):
            for what, a, b, top in (('Jaw', 82, 94, 1646), ('Jaw pad', 81, 82, JAW + 60)):
                x0, x1 = sorted((XC + side * a, XC + side * b))
                text = '|'.join(f'box {x0:g} {YC - w:g} {lo:g} {x1:g} {YC + w:g} {hi:g}' for w, lo, hi in ((5, JAW, JAW + 34), (JW, JAW + 34, top)))  # fmt: skip
                s.p.do('narrow jaws on', 'load', piece=what + n, act='fit', by=text)

    # one side of the part
    def side(s, part, g):
        p = s.p
        p.part = part
        s.g_now = g
        s.find(part, g)
        left = part.edges()
        s.total += sum(e.length for *_, e in left)
        before = sum(e.length for *_, e in left)
        runs = around(part, g, s.order, left, s.level)
        s.cut(part, g, runs)
        # what the jaws hide, or what is out of reach from here: hold it at another place
        hidden = sum(e.length for *_, e in left)
        if hidden > 3 and s.line is not None:
            s.again(part, left)
        s.left += [(z, e) for z, _, e in left if e.length > 0.2]
        s.reached['edges'] += before - sum(e.length for *_, e in left)
        got, s.corners = bristles(part, p.g, s.order, s.corners)
        s.brush(part, got)

    def again(s, part, left):
        p = s.p
        have = sum(e.length for *_, e in left)
        best = None
        for g in [q for q in grips(part, p.g.slim) if abs(q.y - p.g.y) > 6 or abs(q.high - p.g.high) > 1][:40:4]:
            q = pads_same(part, p.g, g)
            if not q:
                continue
            rest = [tuple(e) for e in left]
            runs = around(part, g, s.order, rest, bool(unders(part, g, s.order)))
            got = have - sum(e.length for *_, e in rest)
            if best is None or got > best[0]:
                best = got, g, q, runs, rest
            if got > 0.95 * have:
                break
        if best is None or best[0] < 5:
            return
        _, g, q, runs, rest = best
        s.shift(part, g, q)
        s.find(part, g)
        left[:] = rest
        s.cut(part, g, runs)

    def cut(s, part, g, runs):
        p = s.p
        feed = P['feed_steel'] if s.metal == 'steel' else P['feed_alu']
        for c in s.order:
            own = [r for r in runs if r.c == c]
            if not own:
                continue
            p.enter('cutter', c)
            here = None
            while own:
                r = min(own, key=lambda r: 0 if here is None else np.hypot(*(arms(r.Q[:1], g, c, (XE, YP))[0] - here)))
                own.remove(r)
                M = arms(r.Q, g, c, (XE, YP))
                here = M[-1]
                small = r.kind == 'small'
                p.do('hole over the cone' if small else 'over the cone', 'cutter', p.xy(M[0]))
                p.do('into the hole' if small else 'down on the ring' if not r.raise_ else 'down beside the edge', 'cutter', p.z(RING + r.raise_ - r.z))  # fmt: skip
                if small:
                    p.time += 2.0
                for q in () if small else M[1:]:
                    p.do('along the edge', 'cutter', p.xy(q), feed=feed)
                p.up('cutter')

    def brush(s, part, got):
        p = s.p
        slow = P['brush_s'] * (P['brush_steel_x'] if s.metal == 'steel' else 1)
        for c in s.order:
            for _, A, lows, long in [q for q in got if q[0] == c]:
                p.enter('brush', c)
                p.do('behind the brush', 'brush', p.xy(A[1]))
                p.do('down', 'brush', p.z(lows[0]))
                p.do('into the bristles', 'brush', p.xy(A[0]))
                p.do('down along the corner', 'brush', p.z(lows[1]))
                p.time += slow
                p.do('back', 'brush', p.xy(A[1]))
                p.up('brush')
                s.reached['corners'] += long

    # the pads
    def over(s):
        s.pads_hold(s.A, s.line)
        x, z, front, _ = s.line
        s.p.do('turns it over', 'turner', {'Turn': 180.0})
        s.jaws_take(s.B, s.gb, (-x, s.A.t - z, front), True)

    def shift(s, part, g, line):
        s.pads_hold(part, line)
        s.jaws_take(part, g, line[:3], False)

    def pads_hold(s, part, line):
        p = s.p
        x, z, front, rear = line
        p.enter('turner', 0)
        A = XT + p.g.x - x, PAD - front + p.g.y
        s.look(part, p.g, A, ZT - z, rear - front)
        # it comes down a little behind the front pad and goes forward to it, so that nothing rubs
        p.do('over the pads', 'turner', p.xy((A[0], A[1] + CLEAR)))
        p.do('between the pads', 'turner', p.z(ZT - z))
        p.do('between the pads', 'turner', p.xy(A))
        p.do('pads close', 'turner', {'Pad': OPEN - (rear - front)})
        p.do('pads hold it', 'turner', piece='part', act='put', by='Turn')
        p.do('lets go', 'turner', p.jaws(5))
        p.up('turner')

    def look(s, part, g, A, bottom, long):
        names = set()
        if not inside(np.array([A]))[0]:
            raise No('the arm does not reach the pads with it')
        if room().blocked(part, g, [A], 0, bottom, skip={'Turn', 'Pad'}, names=names)[0] or room().blocked(part, g, [A], 0, bottom, gap=5, pad=OPEN - long, held=False, names=names)[0]:  # fmt: skip
            raise No(f'at the pads it meets the {sorted(names)[0].lower()}')

    def jaws_take(s, part, g, line, turned):
        p = s.p
        x, z, front = line
        p.g, p.part, s.g_now = g, part, g
        A = XT + g.x - x, PAD - front + g.y
        s.look(part, g, A, ZT - z, OPEN - p.at['Pad'])
        p.do('over the part', 'turner', p.xy(A) | p.jaws(5))
        p.do('down', 'turner', p.z(ZT - z))
        p.do('jaws close', 'turner', p.jaws(0))
        p.do('jaws hold it', 'turner', piece='part', act='put', by='C')
        p.do('pads open', 'turner', {'Pad': 0.0})
        p.do('back', 'turner', p.xy((A[0], A[1] + CLEAR)))
        p.up('turner')
        if turned:
            p.do('pads turn back', 'turner', {'Turn': 0.0})

    # the ball
    def touch(s, c, Q, deep, what, times=1):
        p = s.p
        p.enter('probe', c)
        M = arms(np.asarray(Q), p.g, c, (XP, YP))
        end = what == 'touches an end'
        p.do('before the ball' if end else 'beside the ball', 'probe', p.xy(M[1]))
        p.do('down', 'probe', p.z(TIP - deep))
        for _ in range(times):
            p.do(what, 'probe', p.xy(M[0]))
            p.do('back', 'probe', p.xy(M[1]))
            p.time += P['settle_s'] + P['read_s']
            p.touches += 1
        p.up('probe')

    def find(s, part, g):
        """Where the part really is: two touches on each long side and one on an end, and the height of its lower side."""
        spots = []
        for way in ((1, 0), (-1, 0)):
            spots += [(*q, 'touches a side') for q in sides(part, g, way, s.order, 2)]
        for way in ((0, 1), (0, -1)):
            q = sides(part, g, way, s.order, 1)
            if q:
                spots.append((*q[0], 'touches an end'))
                break
        if len({q[3] for q in spots}) < 2:
            raise No('no flat walls for the ball, so the cell cannot find its edges')
        low = unders(part, g, s.order)
        s.level = bool(low)
        for c in s.order:
            for q in spots:
                if q[0] == c:
                    s.touch(c, q[1], q[2], q[3])
            for q in low:
                if q[0] == c:
                    s.lower(q)

    def lower(s, q):
        p = s.p
        c, at = q
        p.enter('probe', c)
        M = arms(np.array([at]), p.g, c, (XP, YP))[0]
        p.do('over the ball', 'probe', p.xy(M))
        p.do('down', 'probe', p.z(TIP + NEAR))
        p.do('touches the lower side', 'probe', p.z(TIP))
        p.do('back', 'probe', p.z(TIP + NEAR))
        p.time += P['settle_s'] + P['read_s']
        p.touches += 1
        p.up('probe')

    def measure(s, part):
        """The sizes of the inspection plan, and every other hole once, on the side that looks down at the end."""
        p, g = s.p, s.p.g
        want = [h for h in part.holes if h[4] >= P['ball_least_mm']]
        found = bores(part, g, s.order, want)
        s.measured = []
        by = {}
        for n, c, mid, e, deep in found:
            by.setdefault(c, []).append((want[n], mid, e, deep))
        for c in s.order:
            for h, mid, e, deep in by.get(c, ()):
                line = next((q for q in s.sizes if q['kind'] == 'bore' and abs(float(q['size']) - h[4]) < 0.06), None)
                p.enter('probe', c)
                w = back(c, 0.0, 1.0)
                go = lambda f: p.xy(arms(np.array([[mid[0] - f * e * w[0], mid[1] - f * e * w[1]]]), g, c, (XP, YP))[0])  # noqa: E731, B023  # fmt: skip
                p.do('over the ball', 'probe', go(0))
                p.do('down', 'probe', p.z(TIP - deep))
                for _ in range(int(P['touches'] / 2) if line else 1):
                    for f in (-1, 1):
                        p.do('touches the hole', 'probe', go(f))
                        p.time += P['settle_s'] + P['read_s']
                        p.touches += 1
                p.do('to the middle', 'probe', go(0))
                p.up('probe')
                s.measured.append((h, line))


def pads_same(s, a, b):
    """A line for the pads on which the jaws go from grip a to grip b without turning the part over."""
    x = max(a.x, b.x)  # the arm ends just over the pads
    for z in heights(s):
        got = held(s, x, z)
        if got:
            return x, z, *got
    return None


# --- parts by name


@functools.cache
def tables():
    return {r['part']: r for r in shapes.table(shapes.NAMES)}, {r['shape']: r for r in shapes.table(shapes.SHAPES)}


def metal_of(text):
    """The brush, the feed and the cassette: aluminium, steel, or neither."""
    if re.match(r'EN AW|aluminium', text):
        return 'aluminium'
    if re.match(r'S2|S3|C45|steel|tool steel|EN 1\.|hardened', text):
        return 'steel'
    return ''


def poses(body, metal):
    """The ways to lay the part in the tray that fit the cell by size, the flattest first."""
    out = []
    for up in range(3):
        for across in range(3):
            if across == up:
                continue
            w, t = body.size[across], body.size[up]
            l = body.size[3 - up - across]  # noqa: E741
            if w > P['wide_mm'] + 0.5 or t > P['thick_mm'] + 0.5 or l > P['long2_mm'] or l < P['short_mm'] - 0.1 or t < P['thin_mm'] - 0.01:  # fmt: skip
                continue
            if l > P['long_mm'] and (w > P['wide2_mm'] or t > P['thick2_mm']):
                continue
            out.append((up, across))
    return sorted(out, key=lambda q: (body.size[q[0]], body.size[q[1]]))


def best(name, body, metal, sizes=()):
    """The pose in which the cell does the most, with its plan."""
    got, why = None, []
    for up, across in poses(body, metal):
        part = posed.pose(body, up, across, metal)
        if part is None:
            why.append('it has a sloped or round outline in that direction')
            continue
        if part.kg() > P['heavy_kg']:
            raise No(f'{part.kg():.1f} kg, the arm carries {P["heavy_kg"]:g}')
        try:
            q = Plan(name, part, metal, sizes)
        except No as e:
            why.append(str(e))
            continue
        q.lies = part.lies
        done = sum(q.reached.values())
        if got is None or done > got[0] * 1.02 + 1:
            got = done, q
        if done > 0.985 * q.total:
            break
    if got is None:
        raise No(max(set(why), key=why.count) if why else 'too large, too small or too thin')
    return got[1]


def job(name):
    """For the control program: the list of moves for one part of data/shape_of.csv, with .rows as in data/moves.csv and .sizes as in
    data/pieces.csv. Equal parts of the same metal get the same list. Raises No with the reason if the cell cannot take the part.
    """
    names, forms = tables()
    r = names.get(name)
    if r is None:
        raise No('no part has this name')
    if not r['shape']:
        raise No(r['why'])
    metal = metal_of(r['material'])
    if not metal:
        raise No(f'{r["material"]}: there is a filter cassette for aluminium and one for steel only')
    key = r['shape'] + metal[0]
    q = best(key, shapes.body_of(forms[r['shape']]), metal)
    p = q.p
    p.plan, p.shape, p.lies = q, r['shape'], q.lies
    return p


if __name__ == '__main__':
    p = job(sys.argv[1])
    q = p.plan
    print(p.name, p.lies, q.A.size, f'{q.A.kg():.3f} kg', q.ga, '|', q.gb, '|', q.line)
    print(f'{q.total:.0f} mm of edges, {q.reached}, rims of holes across {q.A.rims():.0f}, corners left {sum(c[3] - c[2] for c in q.corners):.0f}, {len(p.rows)} rows, {p.time:.0f} s, {p.touches} touches')  # fmt: skip
    print([(round(z, 1), round(e.length, 1)) for z, e in q.left], q.why)
