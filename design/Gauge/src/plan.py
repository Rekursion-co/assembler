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
import pace  # noqa: E402
import posed  # noqa: E402
import steady  # noqa: E402
import shapes  # noqa: E402
import work  # noqa: E402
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
LIMIT = 1.25  # friction over load. verify/src/models/gauging.rs and proof.py ask for 1.2, and count the metal a little differently
PRESS = 60.0  # N of the pads, from the axis Pad in cell.py
SAG = 0.05  # share of the sag by its own weight that is not known, when a slim part hangs in the jaws. Assumption
SPACE = {'X': (float(AXES['X']['low']), float(AXES['X']['high'])), 'Y': (float(AXES['Y']['low']), float(AXES['Y']['high']))}  # fmt: skip
ARM = (XC + SPACE['X'][0], XC + SPACE['X'][1], YC - SPACE['Y'][1], YC - SPACE['Y'][0])  # where the arm can stand
TOOL = {'Cutter', 'Ring'}  # they touch the part on purpose, and are looked at apart
PROBE = {
    'Probe',
    'Probe stem',
    'Probe cap',
}  # what goes into a hole with the ball. The body below them is too wide for that
# from the top of the ball down: (from, to, radius) of all that carries it
STEPS = sorted((TIP - float(r['z1']), TIP - float(r['z0']), float(r['r'])) for r in shapes.table(HOME / 'data/shapes.csv') if r['name'] in PROBE and r['what'] == 'add')[1:]  # fmt: skip
STEM = min(a for a, _, r in STEPS if r > BALL)  # mm, over this length it is thinner than the ball
COVER = next(
    (TIP - float(r['z1']), float(r['r'])) for r in shapes.table(HOME / 'data/shapes.csv') if r['name'] == 'Probe cover'
)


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
    """Where a pad lies on the part: how far each strip of 0.2 mm height is touched, as a grid over y and z. The pad stops at the
    first metal, so x0 is the outermost point of the part within its window."""
    ys = np.arange(y - w + 0.5, y + w, 1.0)
    zs = np.linspace(low, high, max(2, math.ceil((high - low) * 5)) + 1)
    zs = (zs[1:] + zs[:-1]) / 2
    on = np.zeros((len(zs), len(ys)), bool)
    for a, b, A in s.slabs:
        own = (a <= zs) & (zs < b)
        if own.any():
            on[own] = shapely.contains_xy(A, np.full(len(ys), x0 - way * 0.06), ys)
    for k, c, z, a, b, d in s.gaps:
        if k == 'x' and a - 0.1 < x0 - way * 0.06 < b + 0.1:
            on &= steady.hypot(ys[None, :] - c, zs[:, None] - z) > d / 2
    return ys, zs, on


def beads(edges):
    """Edges as points a millimetre apart: x, y, height, and the mm that each stands for."""
    out = [np.zeros((0, 4))]
    for z, _, L in edges:
        for q in L.geoms:
            n = max(1, math.ceil(q.length))
            at = shapely.line_interpolate_point(q, (np.arange(n) + 0.5) / n, normalized=True)
            out.append(np.c_[shapely.get_coordinates(at), np.full(n, z), np.full(n, q.length / n)])
    return np.concatenate(out)


def away(j, x, y):
    x0, y0, x1, y1 = j.bounds
    return steady.hypot(np.maximum(np.maximum(x0 - x, x - x1), 0), np.maximum(np.maximum(y0 - y, y - y1), 0))


def under_jaws(g, E):
    """mm of edges that the cone cannot reach because the jaws of this grip are there."""
    over = g.high - E[:, 2]
    near = np.min([away(j, E[:, 0], E[:, 1]) for j in room().tips(g)], 0)
    return E[(over < CONE + 0.2) & (near < np.where(over > 0, CONE + 1, 10.0)), 3].sum()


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
    highs = {round(base, 2), round(s.t / 2 + 0.6, 2)} | {
        round(q + e, 2) for q in levels[1:-1] for e in (0.6, CONE + 0.6)
    }
    highs = [h for h in sorted(highs) if (h >= CONE + 0.2 or s.t < P['thin_below_mm']) and h <= s.t - 1.4]
    reach = s.l / 2 - min(w, s.l / 2 - 1)
    places = sorted({round(v, 1) for v in (*np.arange(-reach, reach + 0.1, max(3.0, s.l / 40)), 0.0, min(max(mid[1], -reach), reach))}, key=lambda v: (steady.level(abs(v - mid[1])), v))  # fmt: skip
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
            # the lowest 0.3 mm of the pads do not count: the arm does not stand that exactly over a step
            ys, zs, a = contact(s, x1, y, w, high + 0.3, top, 1)
            _, _, b = contact(s, x0, y, w, high + 0.3, top, -1)
            both = a & b
            n = both.sum()
            if n * (zs[1] - zs[0] if len(zs) > 1 else top - high) < 10 or np.ptp(ys[both.any(0)]) < min(6.0, s.l / 2):
                continue
            Z, Y = np.meshgrid(zs, ys, indexing='ij')
            cy, cz = steady.mean(Y[both]), steady.mean(Z[both])
            rub = 2 * P['friction'] * P['grip_N']
            has = rub * steady.mean(steady.hypot(Y[both] - cy, Z[both] - cz))
            far = s.l / 2 + abs(cy)
            tilt = kg * 9.81 * abs(mid[1] - cy) + P['ring_N'] * far
            use = steady.hypot(tilt / has, (kg * (9.81 + P['accel_ms2']) + P['ring_N']) / rub)
            if use * LIMIT > 1:
                continue
            out.append(Grip((x0 + x1) / 2, y, half, high, slim, 1 / use, n))
    # what lies under a jaw is out of reach for the cone, so the best place hides the fewest edges
    E = beads(s.edges())
    K = np.array([[(x + n[0] * RB, y + n[1] * RB) for n in ways(u, v)] for x, y, _, _, u, v in s.corners()]).reshape(
        -1, 3, 2
    )

    def cost(g):
        hidden = under_jaws(g, E)
        far = np.min([away(j, K[..., 0], K[..., 1]) for j in room().tips(g)], 0)
        if g.high < s.t / 2 + 0.55:  # corners beside the jaws are brushed in two halves, each up to the tips
            hidden += (far < RB + 0.5).all(1).sum() * (s.t / 2 + 0.55 - g.high)
        return hidden + 0.05 * abs(g.y - mid[1]) + 0.3 * abs(g.x) + 3 / g.safe

    return sorted(out, key=lambda g: (steady.level(cost(g)), g.y, g.high))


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
    away = steady.hypot(x - mid[0], z - mid[2])
    rub = P['friction'] * PRESS
    if steady.hypot(share / rub, kg * 9.81 * away / (rub * arm)) * LIMIT > 1:
        return None
    if far_from(s, x, z) > 88:  # the carriage of the back pad runs beside the part
        return None
    for end, out, wide, deep in ((front, -1, 36.0, 6.2), (rear, 1, 88.0, 5.8)):  # beside the front pad stands the motor
        more = out * (s.l / 2 * out - end)
        if more < 0.3:
            continue
        beyond = G.box(-1e3, end + 0.3, 1e3, 1e3) if out > 0 else G.box(-1e3, -1e3, 1e3, end - 0.3)
        A = [(a, b, q) for a, b, A in s.slabs if not (q := A.intersection(beyond)).is_empty]
        near = min(steady.hypot(max(q.bounds[0] - x, 0, x - q.bounds[2]) if q.geom_type == 'Polygon' else 0, max(a - z, 0, z - b)) for a, b, q in A)  # fmt: skip
        far = max(far_from(s, x, z, A), 0)
        if near < 9 or more > (deep if far < wide else 1.3):
            return None
    return front, rear


def far_from(s, x, z, slabs=None):
    return max(
        steady.hypot(v - x, h - z) for a, b, A in slabs or s.slabs for v in (A.bounds[0], A.bounds[2]) for h in (a, b)
    )


def heights(s):
    mid = s.middle()[2]
    return sorted(
        {round(v, 2) for v in (mid, s.t / 2, *((p + q) / 2 for p, q, _ in s.slabs))},
        key=lambda v: (steady.level(abs(v - mid)), v),
    )


@once
def at_pads(s, g, x, z, front, rear):
    """What the arm meets while it holds the part with grip g at the pads that press on the line (x, z), or opens and shuts its jaws there."""
    A = np.array([[XT + g.x - x, PAD - front + g.y]])
    if not inside(A)[0]:
        return 'end of its way'
    names = set()
    room().blocked(s, g, A, 0, ZT - z, skip={'Turn', 'Pad'}, names=names)
    for gap in (5, 0):
        room().blocked(s, g, A, 0, ZT - z, gap=gap, pad=OPEN - (rear - front), held=False, names=names)
    return sorted(names)[0].lower() if names else ''


def pads(s, over, a, bs):
    """A line along y on which the two pads can press while the part is turned over from grip a to one of bs: (x, z, front, back).
    over: the part as it lies after that."""
    mid = s.middle()
    # the arm ends just over the pads, so a grip may only lie on the near side of their line
    for b in bs:
        lo, hi = a.x, -b.x
        if lo > hi + 0.01:
            continue
        for x in sorted(
            {round(min(max(v, lo), hi), 2) for v in (mid[0], lo, hi, (lo + hi) / 2)},
            key=lambda v: (steady.level(abs(v - mid[0])), v),
        ):
            for z in heights(s):
                got = held(s, x, z)
                if got and not at_pads(s, a, x, z, *got) and not at_pads(over, b, -x, s.t - z, *got):
                    return b, (x, z, *got)
    return None


WAYPAD = float(AXES['Pad']['high'])


def ends(s, x, z):
    """The flat ends of the part round a line along y: front, back, and the mean lever of the smaller contact. None if they are not flat."""
    R, n = 7.0, 15
    q = (np.arange(n) + 0.5) / n * 2 * R - R
    X, Z = np.meshgrid(q, q, indexing='ij')
    on = steady.hypot(X, Z) < R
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
        for k, c, h, a, b, d in s.gaps:
            if k == 'y' and (a if way < 0 else -b) < (-s.l / 2 + 0.1):
                face[steady.hypot(X + x - c, Z + z - h) < d / 2] = np.nan
        if np.isnan(face).all():
            return None
        y = np.nanmin(face) if way < 0 else np.nanmax(face)
        flat = np.abs(face - y) < 0.05
        area = flat.sum() * (2 * R / n) ** 2
        if area < 12 or abs(steady.mean(X[flat])) > 2.5 or abs(steady.mean(Z[flat])) > 2.5:
            return None
        out.append((y, steady.mean(steady.hypot(X[flat], Z[flat]))))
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
            ok &= steady.distance(body, pts) > CONE + 0.2
        ring = s.under(max(z - raise_ - 8, -1.0), z - raise_ - 0.03) if z - raise_ > 0.03 else None
    if ring is not None and not ring.is_empty:
        ok &= steady.distance(ring, pts) > 9.3
        if z - raise_ > 5.7:  # the foot of the ring is wider
            foot = s.under(max(z - raise_ - 8.4, -1.0), z - raise_ - 5.6)
            if not foot.is_empty:
                ok &= steady.distance(foot, pts) > 13.4
    for a, _, A in s.slabs:
        if z + 0.03 < a < z + tip + 0.15:
            ok &= steady.distance(A, pts) > max(tip - (a - z), 0.0) + 0.1
    for j in room().tips(g):
        if g.high < z + tip + 0.2:
            r = CONE + 0.7 if g.high > z - raise_ + 0.2 else 9.7
            ok &= steady.distance(j, pts) > r
    return ok


def arms(Q, g, c, tool):
    """Where the arm stands when the point Q of the part is over the tool."""
    x, y = turn(c, Q[:, 0] - g.x, Q[:, 1] - g.y)
    return np.stack([tool[0] - x, tool[1] - y], 1)


def inside(A):
    A = steady.level(A)
    return (A[:, 0] >= ARM[0]) & (A[:, 0] <= ARM[1]) & (A[:, 1] >= ARM[2]) & (A[:, 1] <= ARM[3])


class Run:
    """The cone goes along these places of the part without a stop."""

    def __init__(s, z, raise_, c, Q, kind):
        s.z, s.raise_, s.c, s.Q, s.kind = z, raise_, c, Q, kind


def pieces(mask):
    """Unbroken stretches of a mask as (first, last + 1)."""
    e = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(e[::2], e[1::2]))


def lies_on(M, Q):
    """Is there enough of the face M over the ring to carry the part? Asked where only the ring sets the depth of the cut."""
    t = np.arange(24) * math.pi / 12
    P = np.concatenate([np.c_[r * steady.cos(t), r * steady.sin(t)] for r in (5.9, 7.3, 8.7)])
    return shapely.contains_xy(M, Q[:, None, 0] + P[:, 0], Q[:, None, 1] + P[:, 1]).mean(1) > 0.12


def beside(q, far):
    """All that lies this near to a way. In two halves, because the buffer of a line that closes on itself is sometimes filled."""
    n = len(q) // 2
    half = [G.LineString(v) if len(v) > 1 else G.Point(v[0]) for v in (q[: n + 1], q[n:]) if len(v)]
    return unary_union([steady.buffer(v, far) for v in half])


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
                ring = E.intersection(steady.buffer(G.Point(x, y), d / 2 + 0.1))
                if ring.length < 0.5:
                    continue
                Q = np.array([[x, y]])
                if not cone_free(s, z, i, h, 0, g, Q)[0]:
                    continue
                for c in order:
                    A = arms(Q, g, c, (XE, YP))
                    if inside(A)[0] and not room().blocked(s, g, A, c, RING + h - z, soft=TOOL)[0]:
                        out.append(Run(z, h, c, Q, 'small'))
                        E = posed.merged(posed.lines(E.difference(steady.buffer(G.Point(x, y), d / 2 + 0.15))))
                        break
            if E.length >= 0.2:
                rim = steady.buffer(M, o, quad_segs=7).boundary
                for L in posed.lines(rim):
                    L = shapely.segmentize(L, STEP)
                    Q = np.asarray(L.coords)
                    want = steady.distance(E, shapely.points(Q)) < o + 0.05
                    if not want.any():
                        continue
                    can = np.zeros(len(Q), bool)
                    can[want] = cone_free(s, z, i, raise_, o, g, Q[want])
                    if not level:
                        can[can] = lies_on(M, Q[can])
                    for c in order:
                        if not can.any():
                            break
                        w = np.flatnonzero(can)
                        A = arms(Q[w], g, c, (XE, YP))
                        ok = inside(A)
                        ok[ok] = ~room().blocked(s, g, A[ok], c, RING + raise_ - z, soft=TOOL)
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
                            done = beside(q, o + 0.06)
                            if E.intersection(done).length < 0.4:
                                continue
                            if len(q) > 1:
                                q = np.asarray(shapely.simplify(way, 0.006).coords)
                            else:
                                q = np.vstack([q, q])
                            out.append(Run(z, raise_, c, q, 'edge'))
                            E = posed.merged(posed.lines(E.difference(done)))
                        can &= ~now
            left[n] = (z, i, E)
    return out


def ways(u, v):
    """Directions from a corner to the middle of the brush: square to its two walls, and between them."""
    n = steady.hypot(u[0] + v[0], u[1] + v[1])
    return v, u, ((u[0] + v[0]) / n, (u[1] + v[1]) / n)


def bristles(s, g, order, corners):
    """Upright corners that the brush reaches: (arm places and heights for each), and what stays. Beside the jaws the brush comes up to
    their tips only, the rest of the corner has its turn when the part is turned over."""
    out, stay = [], []
    for x, y, a, b, u, v in corners:
        done = False
        for end in (b, g.high - 0.5):
            if done or not a + 0.5 < end <= b:
                continue
            lows = ZB[0] - a, ZB[1] - end
            lo, hi = min(lows), max(lows)
            U = s.under(ZB[0] - hi, ZB[1] - lo)
            path = s.under(-1.0, ZB[1] - lo)  # all that passes the bristles on the way down
            if lo + g.high - JAW < float(AXES['Z']['low']):
                continue
            for n in ways(u, v):
                at = np.array([[x + n[0] * (RB + e), y + n[1] * (RB + e)] for e in (-2.0, 6.0)])
                if steady.distance(U, G.Point(at[0])) < RB - 2.4 or steady.distance(path, G.Point(at[1])) < RB + 0.5:
                    continue
                for c in order:
                    A = arms(at, g, c, (XB, YB))
                    if inside(A).all() and not room().blocked(s, g, A, c, lo, soft={'Brush'}).any():
                        out.append((c, A, lows, end - a))
                        done = True
                        break
                if done:
                    break
            if done and end < b - 0.05:
                stay.append((x, y, end, b, u, v))
        if not done:
            stay.append((x, y, a, b, u, v))
    return out, stay


# --- the ball


def stem_free(s, Q, deep, g, touch=0.0):
    """May the ball and its stem stand at Q while the ball reaches `deep` over the lowest point of the part? touch: how much nearer
    than its radius the wall may be."""
    pts = shapely.points(Q)
    ok = np.ones(len(Q), bool)
    for lo, hi, r in ((deep - 2 * BALL, deep + 0.3, BALL - touch - 0.01), (deep - 90, deep - COVER[0], COVER[1] + 1.5), *((deep - b, deep - a, r + 0.2) for a, b, r in STEPS)):  # fmt: skip
        if hi <= 0:
            continue
        U = s.under(max(lo, -1), hi)
        if not U.is_empty:
            ok &= steady.distance(U, pts) > r
    if g.high < deep + 0.5:
        ok &= ~np.any([steady.distance(j, pts) < BALL + 1.5 for j in room().tips(g)], 0)
    return ok


def wall(s, x, y, way, deep):
    """Is there a flat upright wall, at least 1 mm thick, where the ball touches, all round the point (x, y) and 2 mm high? way: from the ball
    into it."""
    A = [A for a, b, A in s.slabs if a < deep - 0.2 and b > deep - 2 * BALL + 0.2]
    if not A:
        return False
    side = (-way[1], way[0])
    for e in (-1.6, 0.0, 1.6):
        p, q = x + side[0] * e, y + side[1] * e
        for M in A:
            if not shapely.contains_xy(M, [p + way[0] * f for f in (0.03, 1.0)], [q + way[1] * f for f in (0.03, 1.0)]).all() or shapely.contains_xy(M, p - way[0] * 0.03, q - way[1] * 0.03):  # fmt: skip
                return False
    k, c = ('x', y) if way[0] else ('y', x)
    at = x if way[0] else y
    along = y if way[0] else x
    for q, cc, z, a, b, d in s.gaps:
        up = abs(z - deep + BALL)
        if q == k and a - 0.1 < at < b + 0.1 and steady.hypot(cc - c, up) < d / 2 + 1.6:
            return False
        # a hole that runs along the wall leaves it thin
        up = max(up - 1.0, 0.0)
        if q != k and a - 1.6 < along < b + 1.6 and up < d / 2 and abs(cc - at) - math.sqrt(d * d / 4 - up * up) < 1:
            return False
    return True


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
                can[can] = ~room().blocked(s, g, m[can], c, TIP - deep, soft=PROBE)
            own = np.flatnonzero(can)
            fine = lambda i: wall(s, x[i], y[i], way, deep)  # noqa: E731, B023
            if many == 1:
                pick = [next((i for i in own[steady.order(abs(v[own]))] if fine(i)), None)]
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
    cut = [q[2:4] for q in s.holes if q[4] > d + 0.01 and steady.hypot(q[0] - x, q[1] - y) < 0.05]
    cut += [sorted((q[2], q[2] + q[3] * (q[4] - q[5]) / 2)) for q in s.sinks if steady.hypot(q[0] - x, q[1] - y) < 0.05]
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
    for q, cc, z, a, b, dia in s.gaps:
        side = c if q == k else at
        if steady.hypot(cc - side, z - deep + BALL) < dia / 2 + 1.2 and a - 0.1 < (at if q == k else c) < b + 0.1:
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
                if inside(M).all() and not room().blocked(s, g, M, c, TIP - deep, soft=PROBE).any():
                    out.append((n, c, (x, y), e, deep))
                    done = True
                    break
            if done:
                break
    return out


def unders(s, g, order, many=1):
    """Places of the lower side for the ball, off all edges and holes."""
    A = s.slabs[0][2]
    sunk = [steady.buffer(G.Point(q[0], q[1]), q[4] / 2) for q in s.sinks if q[2] < 0.05 and q[3] > 0]
    for k, c, z, a, b, d in s.gaps:  # a hole that runs close over the lower side
        if z - d / 2 < 1:
            h = math.sqrt(max(d * d / 4 - (z - 1) ** 2, 0.0)) if z > 1 else d / 2
            sunk.append(G.box(c - h, a, c + h, b) if k == 'y' else G.box(a, c - h, b, c + h))
    if sunk:
        A = A.difference(unary_union(sunk))
    M = steady.buffer(A, -2.5)
    if M.is_empty:
        M = steady.buffer(A, -1.3)
    if M.is_empty:
        return []
    x0, y0, x1, y1 = M.bounds
    X, Y = np.meshgrid(np.linspace(x0, x1, 9), np.linspace(y0, y1, 41))
    Q = np.c_[X.ravel(), Y.ravel()]
    # the outer places of the grid lie on the outline itself, and must be out on every computer
    Q = Q[shapely.contains_xy(steady.buffer(M, -1e-4), Q[:, 0], Q[:, 1])]
    if not len(Q):
        p = M.representative_point()
        Q = np.array([[p.x, p.y]])
    for c in order:
        A = arms(Q, g, c, (XP, YP))
        ok = inside(A)
        ok[ok] = ~room().blocked(s, g, A[ok], c, TIP, soft=PROBE)
        good = Q[ok]
        if not len(good):
            continue
        if many == 1:
            near = good[np.argmin(steady.level(steady.hypot(good[:, 0] - g.x, good[:, 1] - g.y)))]
            return [(c, near)]
        good = good[steady.order(good[:, 1], good[:, 0])]
        pick = np.unique(np.linspace(0, len(good) - 1, many).round().astype(int))
        return [(c, good[i]) for i in pick]
    return []


def floors(s, g, order, line):
    """Where the ball feels the floor of a pocket that opens downwards, and the face beside it: (c, [(place, height)])."""
    for x, y, a, b, d in s.holes:
        if (
            a > 0.05
            or abs(b - float(line.size)) > 0.3
            or not 4.5 <= d
            or f'Ø{d:g}' not in line.what.replace('Ø ', 'Ø')
            or b > STEM - 1
        ):
            continue
        i = next((i for i, q in enumerate(s.slabs) if abs(q[0] - b) < 0.03), None)
        if i is None:
            continue
        M = steady.buffer(s.slabs[i][2].intersection(steady.buffer(G.Point(x, y), d / 2 - 1.15)), -0.35)
        if M.is_empty:
            continue
        within = [q[4] / 2 for q in s.holes if q[4] < d - 0.01 and steady.hypot(q[0] - x, q[1] - y) < 0.05]
        r = (d / 2 - 1.15 + max(within)) / 2 if within else d / 4
        t = np.arange(24) / 24 * 2 * math.pi
        Q = np.stack([x + r * steady.cos(t), y + r * steady.sin(t)], 1)
        Q = Q[shapely.contains_xy(M, Q[:, 0], Q[:, 1])]
        Q = Q[stem_free(s, Q, b - 0.35, g)] if len(Q) else Q
        for c in order:
            if not len(Q):
                break
            A = arms(Q, g, c, (XP, YP))
            ok = inside(A)
            ok[ok] = ~room().blocked(s, g, A[ok], c, TIP - b, soft=PROBE)
            face = [q[1] for q in unders(s, g, (c,), 2)]
            if ok.any() and face:
                q = Q[ok]
                far = q[np.argmax(steady.level(steady.hypot(*(q - q[0]).T)))]
                return c, [(q[0], b), (far, b), (face[0], 0.0), (face[-1], 0.0)]
    return None, []


# --- the program


class Program:
    """Writes the rows. It knows where every axis stands."""

    def __init__(s, name, part, metal):
        s.name, s.part, s.metal = name, part, metal
        s.rows, s.sizes, s.at, s.station, s.c = [], [], {}, '', 0
        s.g = None
        s.high = 0.0  # Z
        s.touches = 0
        s.meant = {}  # number of a step: the lines of the inspection plan for which it touches
        s.raised = {}  # number of a step that comes down to the cone: mm that the part stays over the ring

    def do(s, what, station, to=None, piece='', act='', by=''):
        to = {k: round(float(v), 3) + 0.0 for k, v in (to or {}).items()}
        for k, v in to.items():
            q = AXES[k]
            if not float(q['low']) - 0.001 <= v <= float(q['high']) + 0.001:
                raise No(f'the axis {k} ends before {what}')
        s.at |= to
        text = ';'.join(f'{k}={v:g}' for k, v in to.items())
        s.rows.append(dict(motor=s.name, step=len(s.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip
        s.station = station

    def z(s, bottom):
        return {'Z': bottom + s.g.high - JAW}

    def xy(s, A):
        return {'X': A[0] - XC, 'Y': YC - A[1]}

    def across(s, what, station, A):
        """High over the tools to the place A, and round what stands higher than the lower side of the part, such as the motor that turns the pads."""
        low = min(HOP, JAW - s.g.high)
        a, b = np.array([XC + s.at['X'], YC - s.at['Y']]), np.array([float(A[0]), float(A[1])])

        def free(p, q, side):
            f = np.linspace(0, 1, math.ceil(math.dist(p, q) / 6) + 2)[:, None]
            return not room().blocked(s.part, s.g, p + (q - p) * f, s.c, low, side=side).any()

        if not free(a, b, 0.4):
            for y in (2440.0, 2480.0, 2520.0, a[1], b[1]):
                u, v = np.array([a[0], y]), np.array([b[0], y])
                if free(a, u, 0.4) and free(u, v, 0.4) and free(v, b, 0.4):
                    for q in (u, v):
                        s.do('clear of walls and pads', station, s.xy(q))
                    break
            else:
                if not free(a, b, 0.0):
                    raise No('it does not pass the tools high up')
        s.do(what, station, s.xy(b))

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


def boxes(A):
    """An area as rectangles that lie inside it. A round or sloped wall becomes strips. Only the outermost points stay where they are, because
    the size of the part has to be right."""
    ys = set(A.bounds[1::2])
    for r in shapely.get_rings(shapely.get_parts(A)):
        c = shapely.get_coordinates(r)
        ys |= set(c[:, 1].round(3))
        for a, b in zip(c, c[1:]):
            n = math.ceil(min(abs(b - a).max(), abs(b - a)[1] * 5)) if abs(b - a).min() > 0.5 else 1
            ys |= set(np.linspace(a[1], b[1], n + 1)[1:-1].round(3))
    ys = np.array(sorted(ys))
    ys = ys[np.r_[True, np.diff(ys) > 0.02]]
    at = np.stack([ys[:-1] + 0.001, (ys[1:] + ys[:-1]) / 2, ys[1:] - 0.001], 1).ravel()
    cut = shapely.intersection(A, shapely.linestrings([[(-1e3, v), (1e3, v)] for v in at]))
    part, no = shapely.get_parts(cut, return_index=True)
    ends, spans = shapely.bounds(part), [[] for _ in at]
    for i, q in zip(no, ends):
        if q[2] - q[0] > 0.02:
            spans[i].append((q[0], q[2]))
    out, run = [], {}
    for i, a in enumerate(ys[:-1]):
        now = spans[3 * i]
        for more in spans[3 * i + 1 : 3 * i + 3]:
            now = [
                (max(u[0], v[0]), min(u[1], v[1]))
                for u in now
                for v in more
                if min(u[1], v[1]) - max(u[0], v[0]) > 0.02
            ]
        if not now and (i == 0 or i == len(ys) - 2):  # a point
            now = spans[3 * i + 1]
        for w in [w for q in spans[3 * i : 3 * i + 3] for w in q]:
            for n, u in enumerate(now):
                if w[0] < u[1] and u[0] < w[1]:
                    now[n] = (
                        w[0] if w[0] < A.bounds[0] + 0.02 else u[0],
                        w[1] if w[1] > A.bounds[2] - 0.02 else u[1],
                    )
                    u = now[n]
        keep = {}
        for u, v in now:
            k = round(u, 2), round(v, 2)
            keep[k] = run.pop(k) if k in run else a
        out += [(k[0], y0, k[1], a) for k, y0 in run.items()]
        run = keep
    return out + [(k[0], y0, k[1], ys[-1]) for k, y0 in run.items()]


class Plan:
    """The whole visit of one part in one pose. Raises No if the cell can do nothing with it."""

    def __init__(s, name, part, metal, sizes=(), turned=None, slim=None):
        s.name, s.metal = name, metal
        s.A, s.B = part, part.turned()
        s.sizes, s.felt, s.faces, s.regrips = list(sizes), set(), 0, 0
        s.order = (90, -90, 0, 180) if part.l > P['long_mm'] else (0, 180, 90, -90)
        s.p = Program(name, part, metal)
        s.why = []
        s.done_sizes, s.on_faces = [], []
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
            q = pads(s.A, s.B, g, b[:12]) if b else None
            if q:
                return g, q[0], q[1]
        g = next((g for g in a[:12] if s.fits_tray(g)), None)
        return g and (g, None, None)

    def fits_tray(s, g):
        x, y = s.tray(g)
        return ARM[0] - 0.01 <= x + g.x <= ARM[1] and ARM[2] <= y + g.y <= ARM[3] and x - TRAY_IN + s.A.w / 2 < 80.01

    def tray(s, g):
        """Middle of the part in the first tray. The arm ends over the middle of the tray, so a grip to its left moves the part to the right."""
        y = max(2172.0 + s.A.l / 2, ARM[2] - g.y)
        return TRAY_IN - min(g.x, 0.0), min(y, ARM[3] - g.y)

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
            own = [n for n, h in enumerate(s.B.holes) if h[4] >= P['ball_least_mm']]
            s.measure(s.A, {own[q[0]] for q in bores(s.B, s.gb, s.order, [s.B.holes[n] for n in own])})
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
        u, v = TRAY_OUT, s.tray(s.ga)[1]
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
        left = part.edges()
        s.total += sum(e.length for *_, e in left)
        before = sum(e.length for *_, e in left)
        runs = around(part, g, s.order, left, bool(unders(part, g, s.order)))
        s.find(part, g, runs)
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
        best, E, tried = None, beads(left), 0
        near = [g for g in grips(part, p.g.slim) if abs(g.y - p.g.y) > 6 or abs(g.high - p.g.high) > 1]
        for g in sorted(near, key=lambda g: steady.level(under_jaws(g, E))):
            q = pads_same(part, p.g, g)
            if not q:
                continue
            rest = [tuple(e) for e in left]
            runs = around(part, g, s.order, rest, bool(unders(part, g, s.order)))
            got = steady.level(have - sum(e.length for *_, e in rest))
            if best is None or got > best[0]:
                best = got, g, q, runs, rest
            tried += 1
            if got > 0.95 * have or tried == 3:
                break
        if best is None or best[0] < 5:
            return
        _, g, q, runs, rest = best
        s.shift(part, g, q)
        s.regrips += 1
        s.find(part, g, runs)
        left[:] = rest
        s.cut(part, g, runs)

    def cut(s, part, g, runs):
        p = s.p
        for c in s.order:
            own = [r for r in runs if r.c == c]
            if not own:
                continue
            p.enter('cutter', c)
            here = None
            while own:
                r = min(
                    own,
                    key=lambda r: (
                        0 if here is None else steady.level(steady.hypot(*(arms(r.Q[:1], g, c, (XE, YP))[0] - here)))
                    ),
                )
                own.remove(r)
                M = arms(r.Q, g, c, (XE, YP))
                here = M[-1]
                small = r.kind == 'small'
                p.across('hole over the cone' if small else 'over the cone', 'cutter', M[0])
                p.do('into the hole' if small else 'down on the ring' if not r.raise_ else 'down beside the edge', 'cutter', p.z(RING + r.raise_ - r.z))  # fmt: skip
                if r.raise_:
                    p.raised[len(p.rows)] = round(float(r.raise_), 3)
                for q in () if small else M[1:]:
                    p.do('along the edge', 'cutter', p.xy(q))
                p.up('cutter')

    def brush(s, part, got):
        p = s.p
        for c in s.order:
            for _, A, lows, long in [q for q in got if q[0] == c]:
                p.enter('brush', c)
                p.across('behind the brush', 'brush', A[1])
                p.do('down', 'brush', p.z(lows[0]))
                p.do('into the bristles', 'brush', p.xy(A[0]))
                p.do('down along the corner', 'brush', p.z(lows[1]))
                p.do('back', 'brush', p.xy(A[1]))
                p.up('brush')
                s.reached['corners'] += long

    # the pads
    def over(s):
        s.pads_hold(s.A, s.line)
        x, z, front, rear = s.line
        wide = max(steady.hypot(v - x, h - z) for a, b, A in s.A.slabs for v in A.bounds[::2] for h in (a, b))
        if ZT + wide > JAW - 3:  # a wide part would touch the open jaws while it turns, so the arm waits behind it
            y = PAD - front + s.A.l / 2 + JW + 8
            if y > ARM[3]:
                raise No('too wide and too long to turn it over under the arm')
            s.p.do('back', 'turner', s.p.xy((XC + s.p.at['X'], y)))
        s.p.do('turns it over', 'turner', {'Turn': 180.0})
        s.jaws_take(s.B, s.gb, (-x, s.A.t - z, front, rear), True)

    def shift(s, part, g, line):
        s.pads_hold(part, line)
        s.jaws_take(part, g, line, False)

    def pads_hold(s, part, line):
        p = s.p
        x, z, front, rear = line
        p.enter('turner', 0)
        A = XT + p.g.x - x, PAD - front + p.g.y
        s.look(part, p.g, x, z, front, rear)
        # it comes down a little behind the front pad and goes forward to it, so that nothing rubs
        p.do('over the pads', 'turner', p.xy((A[0], A[1] + CLEAR + front + part.l / 2)))
        p.do('between the pads', 'turner', p.z(ZT - z))
        p.do('between the pads', 'turner', p.xy(A))
        p.do('pads close', 'turner', {'Pad': OPEN - (rear - front)})
        p.do('pads hold it', 'turner', piece='part', act='put', by='Turn')
        p.do('lets go', 'turner', p.jaws(5))
        p.up('turner')

    def look(s, part, g, *line):
        met = at_pads(part, g, *line)
        if met:
            raise No(f'at the pads it meets the {met}')

    def jaws_take(s, part, g, line, turned):
        p = s.p
        x, z, front, rear = line
        p.g, p.part, s.g_now = g, part, g
        A = XT + g.x - x, PAD - front + g.y
        s.look(part, g, x, z, front, rear)
        p.do('over the part', 'turner', p.xy(A) | p.jaws(5))
        p.do('down', 'turner', p.z(ZT - z))
        p.do('jaws close', 'turner', p.jaws(0))
        p.do('jaws hold it', 'turner', piece='part', act='put', by='C')
        p.do('pads open', 'turner', {'Pad': 0.0})
        p.do('back', 'turner', p.xy((A[0], A[1] + CLEAR + front + part.l / 2)))
        p.up('turner')
        if turned:
            p.do('pads turn back', 'turner', {'Turn': 0.0})

    # the ball
    def touch(s, c, Q, deep, what, times=1):
        p = s.p
        p.enter('probe', c)
        M = arms(np.asarray(Q), p.g, c, (XP, YP))
        end = what == 'touches an end'
        p.across('before the ball' if end else 'beside the ball', 'probe', M[1])
        p.do('down', 'probe', p.z(TIP - deep))
        for _ in range(times):
            p.do(what, 'probe', p.xy(M[0]))
            p.do('back', 'probe', p.xy(M[1]))
            p.touches += 1
        p.up('probe')

    def find(s, part, g, runs):
        """Where the part really is: two touches on each long side and one on an end, and the height of its lower side. That is touched at two places as
        far apart as they can be if the cone cuts without the ring, because there a part that hangs askew would get a wide and a narrow end.
        """
        spots = []
        for way in ((1, 0), (-1, 0)):
            got = sides(part, g, way, s.order, 2)
            if not got:  # the width of a sawn part is not known well enough to go by one side
                raise No('no flat wall for the ball on one of its long sides, so the cell cannot find its edges')
            spots += [(*q, 'touches a side') for q in got]
        for way in ((0, 1), (0, -1)):
            q = sides(part, g, way, s.order, 1)
            if q:
                spots.append((*q[0], 'touches an end'))
                break
        if spots[-1][3] != 'touches an end':
            raise No('no flat wall for the ball on its ends, so the cell cannot find its edges')
        low = unders(part, g, s.order, 2 if any(r.raise_ for r in runs) else 1)
        for c in s.order:
            for q in spots:
                if q[0] == c:
                    s.touch(c, q[1], q[2], q[3])
            for q in low:
                if q[0] == c:
                    s.lower(q)

    def lower(s, q, what='touches the lower side', high=0.0, size=None):
        p = s.p
        c, at = q
        p.enter('probe', c)
        M = arms(np.array([at]), p.g, c, (XP, YP))[0]
        p.across('over the ball', 'probe', M)
        p.do('down', 'probe', p.z(TIP + NEAR - high))
        p.do(what, 'probe', p.z(TIP - high))
        step = len(p.rows)
        if size:
            p.meant[step] = [size]
        p.do('back', 'probe', p.z(TIP + NEAR - high))
        p.touches += 1
        p.up('probe')
        return step

    def measure(s, part, later=()):
        """Fitted bores, depths and faces of the inspection plan with eight touches each, and every other hole once, as far as they open
        downwards. later: numbers of the holes that will open downwards after the part is turned over."""
        p, g = s.p, s.p.g
        todo = [
            n for n, h in enumerate(part.holes) if h[4] >= P['ball_least_mm'] and n not in s.felt and n not in later
        ]
        found = bores(part, g, s.order, [part.holes[n] for n in todo])
        lines = {}
        for n in {todo[q[0]] for q in found}:
            q = next((q for q in s.sizes if q.kind == 'bore' and q not in lines.values() and q.is_hole(part.holes[n], bare(part, part.holes[n]))), None)  # fmt: skip
            if q:
                lines[n] = q
        deep = {q: floors(part, g, s.order, q) for q in s.sizes if q.kind == 'depth' and q not in s.done_sizes}
        flat = [q for q in s.sizes if q.kind == 'flat' and q not in s.done_sizes]
        rail = unders(part, g, s.order, 7) if flat and flat[0].good(part, g) else []
        on_rail = []
        for c in s.order:
            for i, at, mid, e, top in found:
                if at == c:
                    s.hole(c, mid, e, top, int(P['touches'] / 2) if todo[i] in lines else 1, lines.get(todo[i]))
                    s.felt.add(todo[i])
            for q, (at, spots) in deep.items():
                if at == c:
                    for _ in range(int(P['touches'] / 4)):
                        for Q, high in spots:
                            s.lower((c, Q), 'touches the floor' if high else 'touches the lower side', high, q)
                    s.done_sizes.append(q)
            for q in rail:
                if q[0] == c:
                    on_rail.append(s.lower(q))
        s.done_sizes += lines.values()
        if len(rail) >= 5:
            s.faces += 1
            s.on_faces += on_rail
            if s.faces == 2:  # the plan does not say which of the two faces lies under the rail
                s.done_sizes += flat
                p.meant |= dict.fromkeys(s.on_faces, flat)

    def hole(s, c, mid, e, deep, times, size=None):
        p = s.p
        p.enter('probe', c)
        w = back(c, 0.0, 1.0)
        at = lambda f: arms(np.array([[mid[0] - f * e * w[0], mid[1] - f * e * w[1]]]), p.g, c, (XP, YP))[0]  # noqa: E731, E501  # fmt: skip
        go = lambda f: p.xy(at(f))  # noqa: E731
        p.across('over the ball', 'probe', at(0))
        p.do('down', 'probe', p.z(TIP - deep))
        for _ in range(times):
            for f in (-1, 1):
                p.do('touches the hole', 'probe', go(f))
                if size:
                    p.meant[len(p.rows)] = [size]
                p.touches += 1
        p.do('to the middle', 'probe', go(0))
        p.up('probe')


def pads_same(s, a, b):
    """A line for the pads on which the jaws go from grip a to grip b without turning the part over."""
    x = max(a.x, b.x)  # the arm ends just over the pads
    for z in heights(s):
        got = held(s, x, z)
        if got and not at_pads(s, a, x, z, *got) and not at_pads(s, b, x, z, *got):
            return x, z, *got
    return None


class Size:
    """A line of the inspection plan for a part."""

    def __init__(s, r):
        s.no, s.what, s.kind = r['no'], r['what'], work.kind(r['tool'])
        s.size, s.minutes = r['size'], float(r['minutes'])
        s.wide = (float(r['upper_mm'] or 0) - float(r['lower_mm'] or 0)) * 1000
        s.place = [float(v) for v in re.findall(r'[\d.]+', r['place'])[:2]] if ' to ' in r['place'] else None
        s.key = s.kind, s.what, s.size, r['upper_mm'], r['lower_mm'], r['place']

    def is_hole(s, h, own):
        return abs(float(s.size) - h[4]) < 0.06 and (
            s.place is None or abs(s.place[1] - s.place[0] - own[1] + own[0]) < 1.1
        )

    def back(s, long, sag=0.0):
        """Share of good sizes that come back to a person, or 1 if the cell cannot measure this at all."""
        if (
            s.wide <= 0
            or s.kind not in ('bore', 'depth', 'flat')
            or s.kind == 'bore'
            and float(s.size) < P['ball_least_mm']
        ):
            return 1.0
        if s.kind == 'bore':
            e = work.errors(float(s.size), long <= 160)
        else:
            e = steady.hypot(P['z_um' if s.kind == 'depth' else 'flat_um'], P['rough_um'], SAG * sag)
        return work.comes_back(s.wide, e)

    def good(s, part, g):
        """Is it straight enough to be measured while the jaws hold it in the middle and its ends hang down?"""
        a = part.l / 2 + abs(g.y)
        stiff = (210e3 if part.metal == 'steel' else 70e3) * part.w * part.t**3 / 12
        return s.back(part.l, 1000 * part.kg() * 9.81 / part.l * a**4 / 8 / stiff) <= P['taken_again']


@functools.cache
def inspection():
    out = {}
    for r in work.rows('Parts/inspection.csv'):
        out.setdefault(re.sub(r'^(own|units|feeds)_', '', r['part']), []).append(Size(r))
    return out


def sizes_of(name):
    return inspection().get(re.sub(r'^(own|units|feeds)_', '', name), [])


@functools.cache
def equal_parts():
    """Names of the parts that share one list: the same shape and the same metal."""
    out = {}
    for n, r in tables()[0].items():
        if r['shape'] and metal_of(r['material']):
            out.setdefault(r['shape'] + metal_of(r['material'])[0], []).append(n)
    return out


def all_sizes(key):
    """What the inspection plan asks of any part with this list. The cell takes a size only if few good ones come back to a person."""
    out = {}
    for n in equal_parts()[key]:
        seen = {}
        for q in sizes_of(n):
            seen[q.key] = seen.get(q.key, 0) + 1
            out.setdefault((*q.key, seen[q.key]), q)
    long = max(float(v) for v in tables()[1][key[:-1]]['size'].split('x'))
    return [q for q in out.values() if q.back(long) <= P['taken_again']]


# --- parts by name


@functools.cache
def tables():
    return {r['part']: r for r in shapes.table(shapes.NAMES)}, {r['shape']: r for r in shapes.table(shapes.SHAPES)}


def metal_of(text):
    """The brush, the feed and the cassette: aluminium, steel, or neither."""
    if re.match(r'EN AW|aluminium', text):
        return 'aluminium'
    if re.match(r'S2|S3|C45|steel|shim steel|tool steel|EN 1\.|hardened', text):
        return 'steel'
    return ''


def best(name, body, metal, sizes=()):
    """The pose in which the cell does the most, with its plan."""
    got, why = None, []
    for up, across in shapes.lays(body.size):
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
        raise No(max(dict.fromkeys(why), key=why.count) if why else 'too large, too small or too thin')
    q = got[1]
    q.p.sizes = [
        dict(
            motor=name,
            piece='part',
            shape='bodies',
            bodies=text_boxes(q.A, *q.tray(q.ga), FLOOR),
            kg=round(q.A.kg(), 3),
        )
    ]
    return q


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
    q = best(key, shapes.body_of(forms[r['shape']]), metal, all_sizes(key))
    p = q.p
    p.plan, p.shape, p.lies = q, r['shape'], q.lies
    return p


if __name__ == '__main__':
    p = job(sys.argv[1])
    q = p.plan
    print(p.name, p.lies, q.A.size, f'{q.A.kg():.3f} kg', q.ga, '|', q.gb, '|', q.line)
    print(f'{q.total:.0f} mm of edges, {q.reached}, rims of holes across {q.A.rims():.0f}, corners left {sum(c[3] - c[2] for c in q.corners):.0f}, {len(p.rows)} rows, {pace.lasts(p.rows, p.metal):.0f} s, {p.touches} touches')  # fmt: skip
    print([(round(z, 1), round(e.length, 1)) for z, e in q.left], q.why)
