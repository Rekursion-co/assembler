"""A part as it hangs in the jaws of the gauge cell: its layers, its sharp edges, and the free room round it.

Used by plan.py. x lies across the jaws, y along the part, z up. x and y are measured from the middle of the part, z from its lowest point. The arm stands
over a point of the part and turns it by quarter turns.
"""

import csv
import math
import sys

import numpy as np
import shapely
import shapely.geometry as G
from shapely.affinity import affine_transform

sys.dont_write_bytecode = True
import steady  # noqa: E402
from cell import HOME, JAW, JW, XC, YC  # noqa: E402

EPS = 0.02  # mm, two walls closer than this are one wall
SHARP = 30.0  # degrees. A round outline is kept as short straight pieces that turn by less
DENSE = {'steel': 7.85e-6, 'aluminium': 2.7e-6, 'plastic': 1.4e-6}  # kg/mm3


def circle(x, y, d):
    r = d / 2
    n = max(6, math.ceil(round(math.pi / math.acos(1 - 0.012 / r) / 4, 6))) if r > 0.02 else 6
    return steady.buffer(G.Point(x, y), r, n)


def lines(g):
    """All straight runs of a geometry that are long enough to matter."""
    q = shapely.get_parts(g)
    while (shapely.get_type_id(q) > 3).any():
        q = shapely.get_parts(q)
    q = q[(shapely.get_dimensions(q) == 1) & (shapely.length(q) > 0.05)]
    ring = shapely.get_type_id(q) == 2
    return [G.LineString(shapely.get_coordinates(v)) if r else v for v, r in zip(q, ring)]


def merged(L):
    if not L:
        return G.MultiLineString()
    m = steady.joined(L)
    return m if isinstance(m, G.MultiLineString) else G.MultiLineString([m]) if m.length else G.MultiLineString()


def rectangular(A):
    """Only walls along the two axes?"""
    for p in A.geoms if hasattr(A, 'geoms') else [A]:
        for r in (p.exterior, *p.interiors):
            c = np.asarray(r.coords)
            if (np.minimum(*np.abs(np.diff(c, axis=0)).T) > 0.011).any():
                return False
    return True


class Posed:
    """slabs: (from, to, area without its upright holes). holes: upright ones (x, y, from, to, d). cross: holes along x or y
    (axis, where across, height, from, to, d). sinks: upright countersinks (x, y, height, way up or down, wide, d). aside: countersinks
    in the side walls, as wide as at their mouth, in the form of cross."""

    def __init__(s, size, raw, holes, cross, sinks, metal, aside=()):
        s.size, s.raw, s.holes, s.cross, s.sinks, s.metal = size, raw, holes, cross, sinks, metal
        s.aside, s.gaps = list(aside), [*cross, *aside]
        s.w, s.l, s.t = size
        ends = sorted({round(v, 3) for a, b, _ in raw for v in (a, b)} | {round(v, 3) for h in holes for v in h[2:4] if 0 < v < s.t})  # fmt: skip
        ends = [v for i, v in enumerate(ends) if i == 0 or v - ends[i - 1] > 0.02]
        s.slabs = []
        for a, b in zip(ends, ends[1:]):
            m = (a + b) / 2
            A = next((q for u, v, q in raw if u - 0.02 <= m <= v + 0.02), None)
            if A is None:
                continue
            out = [circle(x, y, d) for x, y, u, v, d in holes if u < m < v]
            P = steady.minus(A, steady.union(out)) if out else steady.plain(A)
            if hasattr(P, 'geoms'):  # the wall of a bore and the same arc in the outline leave crumbs between them
                P = G.MultiPolygon([q for q in P.geoms if not steady.buffer(q, -0.04).is_empty])
            if s.slabs and s.slabs[-1][2].equals(P):
                s.slabs[-1] = (s.slabs[-1][0], b, P)
            else:
                s.slabs.append((a, b, P))
        for q in s.slabs:
            shapely.prepare(q[2])
        s.known, s.kept = {}, {}

    def turned(s):
        """The same part after the pads have turned it over about y."""
        flip = lambda A: affine_transform(A, [-1, 0, 0, 1, 0, 0])  # noqa: E731
        t = s.t
        over = lambda L: [(k, -c if k == 'y' else c, t - z, *((-b, -a) if k == 'x' else (a, b)), d) for k, c, z, a, b, d in L]  # noqa: E731, E501  # fmt: skip
        return Posed(
            s.size,
            [(t - b, t - a, flip(A)) for a, b, A in reversed(s.raw)],
            [(-x, y, t - b, t - a, d) for x, y, a, b, d in s.holes],
            over(s.cross),
            [(-x, y, t - z, -way, big, d) for x, y, z, way, big, d in s.sinks],
            s.metal,
            over(s.aside),
        )

    def volume(s):
        v = sum((b - a) * A.area for a, b, A in s.slabs)
        return v - sum(math.pi * d * d / 4 * (b - a) for *_, a, b, d in s.cross)

    def kg(s):
        return s.volume() * DENSE[s.metal]

    def middle(s):
        """Centre of mass. The holes across are left out."""
        v = [((b - a) * A.area, A.centroid.x, A.centroid.y, (a + b) / 2) for a, b, A in s.slabs]
        all_ = sum(q[0] for q in v)
        return [steady.rounded(sum(q[0] * q[i] for q in v) / all_) for i in (1, 2, 3)]

    def under(s, low, high):
        """Area of everything that stands somewhere between two heights."""
        key = tuple(i for i, (a, b, _) in enumerate(s.slabs) if a < high and b > low)
        if key not in s.known:
            A = steady.union([s.slabs[i][2] for i in key]) if key else G.Polygon()
            shapely.prepare(A)
            s.known[key] = A
        return s.known[key]

    def edges(s):
        """Sharp edges that look down: (height, number of the slab above it, lines)."""
        out = []
        for i, (a, _, A) in enumerate(s.slabs):
            E = A.boundary
            if i and s.slabs[i - 1][1] > a - 0.03:
                E = steady.minus(E, steady.buffer(s.slabs[i - 1][2], EPS))
            sunk = [steady.buffer(G.Point(x, y), big / 2 + 0.05) for x, y, z, way, big, _ in s.sinks if way > 0 and abs(z - a) < 0.05]  # fmt: skip
            if sunk:
                E = steady.minus(E, steady.union(sunk))
            E = merged(lines(E))
            if E.length > 0.1:
                out.append((a, i, E))
        return out

    def corners(s):
        """Sharp upright corners (x, y, from, to, the two directions that look out of its walls)."""
        run, out = {}, []
        for a, b, A in s.slabs:
            now = {}
            for p in A.geoms if hasattr(A, 'geoms') else [A]:
                p = G.polygon.orient(p.simplify(0.01))
                for r in (p.exterior, *p.interiors):
                    c = np.asarray(r.coords)[:-1]
                    d = np.roll(c, -1, 0) - c
                    d /= np.linalg.norm(d, axis=1)[:, None]
                    e = np.roll(d, 1, 0)
                    turn = steady.degrees(e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0], (e * d).sum(1))
                    for i in np.flatnonzero(turn > SHARP):
                        # metal lies on the left of each side, so the way out is on its right
                        now[round(c[i][0], 1), round(c[i][1], 1)] = (*c[i], (e[i][1], -e[i][0]), (d[i][1], -d[i][0]))
            for k in list(run):
                if k not in now:
                    out.append(run.pop(k))
            for k, (x, y, u, v) in now.items():
                run[k] = (x, y, run[k][2], b, u, v) if k in run else (x, y, a, b, u, v)
        return out + list(run.values())

    def rims(s):
        """mm of rims of the holes that lie across. Nothing in the cell reaches them while the part hangs like this."""
        out = 0.0
        for k, c, z, a, b, d in s.cross:
            same = [q for q in s.cross if q[0] == k and abs(c - q[1]) + abs(z - q[2]) < 0.05]
            sunk = [q for q in s.aside if q[0] == k and abs(c - q[1]) + abs(z - q[2]) < 0.05]
            for end in sorted({v for q in same for v in q[3:5] if a <= v <= b}):
                for way in (-1, 1):
                    # there is metal on one side of the rim and none on the other
                    p, r = end - way * 0.1, d / 2 + 0.1
                    if not a < p < b or any(q[5] > d and q[3] < p < q[4] for q in same + sunk):
                        continue
                    full = 0
                    for i in range(12):
                        t = (i + 0.5) / 12 * 2 * math.pi
                        side, h = c + r * steady.cos(t), z + r * steady.sin(t)
                        A = next((A for u, v, A in s.slabs if u < h < v), None)
                        if A is None:
                            continue
                        at = lambda e: (e, side) if k == 'x' else (side, e)  # noqa: E731, B023
                        # a hole may begin in the floor of a wider one that has another middle
                        wide = lambda e: any(q[0] == k and q[5] > d and q[3] < e < q[4] and math.hypot(side - q[1], h - q[2]) < q[5] / 2 for q in s.cross)  # noqa: E731, B023  # fmt: skip
                        out_ = end + way * 0.1
                        full += A.intersects(G.Point(at(p))) and not wide(p) and (wide(out_) or not A.intersects(G.Point(at(out_))))
                    out += math.pi * d * full / 12
        return out


def pose(b, up, across, metal):
    """The body of shapes.py with its axis `up` upright and its axis `across` between the jaws. None if it cannot be drawn like that."""
    k, i = up, across
    j = 3 - k - i
    sign = 1 if (i, j, k) in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1  # a part can be turned but not mirrored
    X, Y = (lambda v: sign * (v - b.size[i] / 2)), (lambda v: v - b.size[j] / 2)
    size = (b.size[i], b.size[j], b.size[k])
    raw = []
    if b.k == k:
        m = [sign, 0, 0, 1, -sign * b.size[i] / 2, -b.size[j] / 2] if i < j else [0, sign, 1, 0, -sign * b.size[i] / 2, -b.size[j] / 2]  # fmt: skip
        raw = [(u, v, affine_transform(A, m)) for u, v, A in b.layers]
    else:
        if not all(rectangular(A) for _, _, A in b.layers):
            return None
        o = 3 - k - b.k  # the axis that is neither upright nor the one of the layers
        first = o < k
        cuts = {0.0, b.size[k]}
        for _, _, A in b.layers:
            for p in A.geoms if hasattr(A, 'geoms') else [A]:
                for r in (p.exterior, *p.interiors):
                    cuts |= {round(c[1 if first else 0], 2) for c in r.coords}
        cuts = sorted(cuts)
        for u, v in zip(cuts, cuts[1:]):
            if v - u < 0.03:
                continue
            m, boxes = (u + v) / 2, []
            line = G.LineString([(-1, m), (1e4, m)] if first else [(m, -1), (m, 1e4)])
            for lo, hi, A in b.layers:
                for q in lines(steady.common(A, line)):
                    c = [p[0 if first else 1] for p in q.coords]
                    p = {o: (min(c), max(c)), b.k: (lo, hi)}
                    boxes.append(G.box(*(f(p[n][e]) for e in (0, 1) for f, n in ((X, i), (Y, j)))))
            if not boxes:
                return None
            raw.append((u, v, steady.union([steady.plain(q) for q in boxes])))
    holes, cross, sinks, aside = [], [], [], []
    ab = lambda q: [n for n in range(3) if n != q]  # noqa: E731
    for q, x, y, u, v, d in b.holes:
        at = dict(zip(ab(q), (x, y)))
        if q == k:
            holes.append((X(at[i]), Y(at[j]), u, v, d))
        elif q == i:
            cross.append(('x', Y(at[j]), at[k], *sorted((X(u), X(v))), d))
        else:
            cross.append(('y', X(at[i]), at[k], Y(u), Y(v), d))
    for q, x, y, z, way, big, d in b.sinks:
        at = dict(zip(ab(q), (x, y)))
        if q == k:
            sinks.append((X(at[i]), Y(at[j]), z, way, big, d))
        else:
            run, c = (X, Y(at[j])) if q == i else (Y, X(at[i]))
            aside.append(('x' if q == i else 'y', c, at[k], *sorted((run(z), run(z + way * (big - d) / 2))), big))
    out = Posed(size, raw, holes, cross, sinks, metal, aside)
    out.lies = f'{"+" if sign > 0 else "-"}{"xyz"[i]} +{"xyz"[j]} +{"xyz"[k]}'
    return out


# --- the room of the cell

QUARTER = {0: (1, 0), 90: (0, 1), 180: (-1, 0), -90: (0, -1)}


def turn(c, x, y):
    """World direction of a direction on the part, for the wrist at c."""
    a, b = QUARTER[int(c)]
    return x * a - y * b, x * b + y * a


def back(c, x, y):
    a, b = QUARTER[int(c)]
    return x * a + y * b, -x * b + y * a


class Grip:
    """Where the jaws hold: x and y of the arm over the part, half the width between the pads, height of the tips over the lowest
    point of the part. slim: the second pair of jaws."""

    def __init__(s, x, y, half, high, slim, safe, touch):
        s.x, s.y, s.half, s.high, s.slim, s.safe, s.touch = x, y, half, high, slim, safe, touch

    def __repr__(s):
        return f'grip at {s.x:.1f} {s.y:.1f}, {2 * s.half:.1f} wide, tips {s.high:.1f} up{", narrow jaws" if s.slim else ""}, friction {s.safe:.1f} x'  # fmt: skip


class Room:
    """Everything in the cell that a part or the jaws could meet, as boxes and upright rods."""

    def __init__(s):
        rows = lambda p: list(csv.DictReader(open(HOME / p, encoding='utf-8-sig', newline='')))  # noqa: E731, SIM115
        group = {r['no']: r['group'] for r in rows('data/parts.csv')}
        s.still, s.hand = [], []
        for r in rows('data/shapes.csv'):
            if r['what'] != 'add':
                continue
            lo = [min(float(r[f'{c}0']), float(r[f'{c}1'])) for c in 'xyz']
            hi = [max(float(r[f'{c}0']), float(r[f'{c}1'])) for c in 'xyz']
            R, g = float(r['r'] or 0), group[r['no']]
            up = r['shape'] == 'rod' and hi[2] - lo[2] > 0.01
            if r['shape'] == 'rod':
                k = max(range(3), key=lambda i: hi[i] - lo[i])
                for i in range(3):
                    if i != k:
                        lo[i], hi[i] = lo[i] - R, hi[i] + R
            if g in ('base', 'Turn', 'Pad'):
                s.still.append((r['name'], g, up, R, *lo, *hi))
            elif g in ('C', 'Jaw A', 'Jaw B'):
                s.hand.append((r['name'], g, *(v - o for v, o in zip(lo, (XC, YC, 0))), *(v - o for v, o in zip(hi, (XC, YC, 0)))))  # fmt: skip
        for r in rows('data/around.csv'):
            s.still.append((f'{r["of"]} of the factory', 'base', False, 0.0, *(float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1'))))  # fmt: skip
        s.still = [q for q in s.still if q[9] > 1412]
        s.box = np.array([q[4:] for q in s.still])
        s.on_pad = np.array([q[1] == 'Pad' for q in s.still])
        s.kept = {}

    def jaws(s, g, gap=0.0):
        """Boxes of the gripper as seen from the arm at C = 0, with their height over the tips of the jaws."""
        close = max(81.0 - g.half - gap, 0.0)
        out = []
        for n, grp, x0, y0, z0, x1, y1, z1 in s.hand:
            dx = {'Jaw A': -close, 'Jaw B': close}.get(grp, 0.0)
            if g.slim and n.split(' 2')[0] in ('Jaw', 'Jaw pad'):
                out += [
                    (n, x0 + dx, -5.0, z0 - JAW, x1 + dx, 5.0, 34.0),
                    (n, x0 + dx, -JW, 34.0, x1 + dx, JW, z1 - JAW),
                ]
            else:
                out.append((n, x0 + dx, y0, z0 - JAW, x1 + dx, y1, z1 - JAW))
        return out

    def tips(s, g):
        """Where the jaws come down beside the part, in its own coordinates."""
        w = 5.0 if g.slim else JW
        return [G.box(min(p, q), g.y - w, max(p, q), g.y + w) for e in (-1, 1) for p, q in [(g.x + e * g.half, g.x + e * (g.half + 13))]]  # fmt: skip

    def blocked(
        s, part, g, A, c, bottom, gap=0.0, pad=0.0, skip=(), soft=(), side=0.4, held=True, names=None, top=None
    ):
        """For each place of the arm in A (n x 2): does the part or the jaws meet something, while the lower side of the part
        stands at `bottom` or anywhere above it, up to `top`? held: the part is in the jaws. skip: bodies that are looked at elsewhere,
        soft: bodies that only the part may touch."""
        A = np.atleast_2d(np.asarray(A, float))
        side += 3e-6  # so that nothing lies exactly at the limit, where a last digit would decide
        bad = np.zeros(len(A), bool)
        if not len(A):
            return bad
        tip = bottom + g.high
        lift = max(JAW - tip, 0.0) if top is None else max(top - bottom, 0.0)
        B = s.box
        if pad:
            B = B.copy()
            B[s.on_pad, 1] -= pad
            B[s.on_pad, 4] -= pad
        use = s.use(skip)
        (ax, ay), (bx, by) = A.min(0), A.max(0)

        def note(i, hit):
            if names is not None and hit.any():
                names.add(s.still[i][0])
            bad[hit] = True

        if held:
            r = steady.hypot(*(max(abs(v) for v in (part.w / 2 + abs(g.x), 0)), part.l / 2 + abs(g.y))) + side
            near = s.use((*skip, *soft)) & (B[:, 5] > bottom - 0.3) & (B[:, 2] < bottom + part.t + lift + 0.3)
            near &= (B[:, 3] > ax - r) & (B[:, 0] < bx + r) & (B[:, 4] > ay - r) & (B[:, 1] < by + r)
            for i in np.flatnonzero(near):
                x0, y0, z0, x1, y1, z1 = B[i]
                U = part.under(z0 - bottom - lift - 0.3, z1 - bottom + 0.3)
                if U.is_empty:
                    continue
                px, py = back(c, (x0 + x1) / 2 - A[:, 0], (y0 + y1) / 2 - A[:, 1])
                px, py = px + g.x, py + g.y
                hx, hy = (x1 - x0) / 2 + side, (y1 - y0) / 2 + side
                if c in (90, -90):
                    hx, hy = hy, hx
                a, b, d, e = U.bounds
                w = np.flatnonzero((px + hx > a) & (px - hx < d) & (py + hy > b) & (py - hy < e))
                if len(w):
                    if s.still[i][2]:
                        t = shapely.dwithin(U, shapely.points(px[w], py[w]), s.still[i][3] + side)
                    else:
                        t = shapely.intersects(U, shapely.box(px[w] - hx, py[w] - hy, px[w] + hx, py[w] + hy))
                    hit = np.zeros(len(A), bool)
                    hit[w] = t
                    note(i, hit)
        H = np.array([q[1:] for q in s.jaws(g, gap)])
        p, q = turn(c, H[:, 0], H[:, 1]), turn(c, H[:, 3], H[:, 4])
        x0, x1 = np.minimum(p[0], q[0]) - side, np.maximum(p[0], q[0]) + side
        y0, y1 = np.minimum(p[1], q[1]) - side, np.maximum(p[1], q[1]) + side
        lo, hi = H[:, 2] + tip, H[:, 5] + tip + lift
        on = use & (B[:, 5] > lo[:, None] - 0.3) & (B[:, 2] < hi[:, None] + 0.3)
        on &= (B[:, 3] > ax + x0[:, None]) & (B[:, 0] < bx + x1[:, None]) & (B[:, 4] > ay + y0[:, None]) & (B[:, 1] < by + y1[:, None])  # fmt: skip
        for m, i in np.argwhere(on):
            note(i, (B[i, 3] > A[:, 0] + x0[m]) & (B[i, 0] < A[:, 0] + x1[m]) & (B[i, 4] > A[:, 1] + y0[m]) & (B[i, 1] < A[:, 1] + y1[m]))  # fmt: skip
        return bad

    def use(s, skip):
        key = frozenset(skip)
        if key not in s.kept:
            s.kept[key] = np.array([q[0] not in key and q[1] not in key for q in s.still])
        return s.kept[key]

    def spins(s, part, g, at, bottom):
        """Is there room to turn the part at this place? The circle round the arm that holds everything stays free."""
        U = part.under(-1, 1e3)
        R = shapely.hausdorff_distance(G.Point(g.x, g.y), U)
        for n, _, _, _, x0, y0, z0, x1, y1, z1 in s.still:
            if z1 > bottom + 0.2 and z0 < bottom + part.t:
                d = steady.hypot(max(x0 - at[0], 0, at[0] - x1), max(y0 - at[1], 0, at[1] - y1))
                if d < R + 1:
                    return n
        return ''
