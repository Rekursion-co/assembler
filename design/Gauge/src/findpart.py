"""Finds the parts in the tray from one picture of the camera on the arm, or from two when a part is long. For each part: its name, its place, its angle and
which face is up. Or it refuses and says why. Never yet used with a real camera, only with drawn pictures (test_findpart.py).

The camera is the one of the line, 2592 x 1944, with the lens it comes with. Its long side looks along the tray. learn() takes its true place, tilt, lens
error and zoom from two pictures of a printed plate of dots. What stays, the way from the jaws to the camera, is taught as Control/aims.py does it: the
jaws put a part down, and the camera looks where it lies.

Every known part is tried in each way it can lie, with each face up. Its outline is laid where a lens over the tray would see it, also the steps
beneath and the height of the part, and pulled onto the edges in the picture. Holes have to be where the drawing has them, and nowhere else. If two
answers fit that are not the same body, a person has to say it.
"""

import csv
import functools
import math
import pathlib
import sys

sys.dont_write_bytecode = True
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from shapely import affinity  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import plan  # noqa: E402
import posed  # noqa: E402
import shapes  # noqa: E402
from cell import FLOOR, HOME, TRAY_IN, XC, YC  # noqa: E402

W, H = 2592, 1944
LENS, PIXEL, MAIN = (
    3.25,
    0.002,
    7.0,
)  # mm: focal length, one pixel, from the front of the lens to its main plane. design/src/sight.py has the same
EYE = next(
    r
    for r in csv.DictReader(open(HOME / 'data/shapes.csv', encoding='utf8'))
    if r['name'] == 'Camera' and r['shape'] == 'rod'
)
UP = float(EYE['z0']) + MAIN - FLOOR  # the lens over the mat while the arm is up
LAG = float(EYE['y0']) - YC  # the camera stands so far from the middle of the jaws
X0, X1, Y0, Y1 = (
    TRAY_IN - 84,
    TRAY_IN + 84,
    2168.0,
    2670.0,
)  # the tray, and 10 mm on each side, because wide parts stand 6 mm over it
FINE = 0.25  # mm: one point of the flat map of the tray
REACH = YC + LAG - 324, YC + LAG + 4  # y that the camera comes to. The ends of the way of the arm, data/axes.csv
LOOKS = (2300.0, 2500.0)  # y of the camera for the two pictures that show the whole tray
REST, SEEN, LIFT, LEAST, CHIP, RUN = 0.15, 0.9, 1.0, 2.0, 60.0, 4  # mm between outline and edges, share of the outline that is found, mm that a corner may stand up, more on small parts, where the picture shows it less, mm: smallest hole that is asked for, mm2: less is a chip, mm of the outline in a row that may be hidden. Assumptions, to be set with real pictures  # fmt: skip
START = np.array(
    [LENS / PIXEL, UP, 0, 0, 0, 0, 0, 0, 0]
)  # zoom in pixels, height, tilt about both sides, turn, place, lens error, pixels that bright things look too large


def project(cam, at, P, z=0.0):
    """Points over the mat as pixels. at: x and y of the camera by the axes of the arm, and how far the arm is down."""
    f, h, a, b, c, x, y, k, _ = cam
    P = np.asarray(P, float)
    u, v, w = P[..., 1] - at[1] - y, P[..., 0] - at[0] - x, h - at[2] - z
    u, v = u * math.cos(c) - v * math.sin(c), u * math.sin(c) + v * math.cos(c)
    u, w = u + a * w, w - a * u
    v, w = v + b * w, w - b * v
    u, v = u / w, v / w
    s = f * (1 + k * (u * u + v * v))
    return np.stack([W / 2 + s * u, H / 2 + s * v], -1)


def solve(f, p, steps, rounds=8):
    """Least squares for a few numbers."""
    p = np.array(p, float)
    for _ in range(rounds):
        r = f(p)
        J = np.stack([(f(p + d) - r) / s for s, d in zip(steps, np.diag(steps))], 1)
        p -= np.linalg.lstsq(J, r, rcond=None)[0]
    return p, float(np.sqrt((f(p) ** 2).mean()))


def learn(shots, pitch=10.0):
    """The camera from two pictures of a plate of dark dots, the second with the arm lower. shots: (picture, at). The plate lies about in the middle."""
    D = []
    for im, at in shots:
        dark = (cv2.GaussianBlur(im, (0, 0), 2) < cv2.blur(im, (301, 301)) * 0.7).astype(np.uint8)
        _, _, st, mid = cv2.connectedComponentsWithStats(dark)
        ok = (st[:, 4] > 60) & (st[:, 4] < 4000) & (abs(st[:, 2] - st[:, 3]) < 0.25 * st[:, 2] + 3)
        D.append((mid[ok], at))
    p = np.r_[
        START[:4], START[7], 0, 0, 0
    ]  # the last three: how the plate lies. The turn of the camera is not to be told from that of the plate
    g = np.stack(np.meshgrid(np.arange(-7, 8), np.arange(-20, 21)), -1).reshape(-1, 2) * pitch
    see = lambda p, at: project(
        np.r_[p[:4], 0, 0, 0, p[4], 0], at, place(g, (TRAY_IN + p[5], LOOKS[0] + p[6], p[7]))
    )  # noqa: E731

    def near(p, at, px, far):
        q = see(p, at)
        d = np.linalg.norm(q[:, None] - px[None], axis=2)
        return d.argmin(1), d.min(1), np.hypot(*(q - (W / 2, H / 2)).T) < far

    # all dots look the same, so the nearest will do to begin with
    p[5:7] = min(((u, v) for u in np.arange(-5, 5) for v in np.arange(-5, 5)), key=lambda t: (lambda n: n[1][n[2]].mean())(near(np.r_[p[:5], t, 0], D[0][1], D[0][0], 250)))  # noqa: E501  # fmt: skip
    for far in (250, 500, 800, 1100, 2000):
        pairs = []
        for px, at in D:
            i, d, ok = near(p, at, px, far)
            pairs.append((at, ok & (d < 25), px[i]))
        miss = lambda p: np.concatenate([(see(p, at) - q)[ok].ravel() for at, ok, q in pairs])  # noqa: E731, B023
        p, rest = solve(miss, p, (1, 0.1, 1e-4, 1e-4, 1e-3, 0.1, 0.1, 1e-4))
    if rest > 0.7 or pairs[0][1].sum() < 60:
        raise ValueError(f'the plate of dots is not seen well: {rest:.2f} pixels off')
    return np.r_[p[:4], 0, 0, 0, p[4], 0]


def min_far(tops, P):
    return np.min([shapely.distance(g, shapely.points(P)) for _, g in tops], 0)


def place(P, at):
    c, s = math.cos(at[2]), math.sin(at[2])
    return np.asarray(P) @ np.array([[c, s], [-s, c]]) + at[:2]


def put(A, at):
    c, s = math.cos(at[2]), math.sin(at[2])
    return affinity.affine_transform(A, [c, -s, s, c, at[0], at[1]])


class Way:
    """One way in which a known part can lie."""

    def __init__(s, name, body, face, wanted):
        s.name, s.body, s.face, s.wanted, s.t = name, body, face, wanted, body.t
        s.outer = []  # walls: (from, to, outline)
        for a, b, A in body.slabs:
            E = unary_union([shapely.Polygon(g.exterior) for g in shapely.get_parts(A)]).simplify(0.02)
            if s.outer and s.outer[-1][2].symmetric_difference(E).area < 0.5:
                a, _, E = s.outer.pop()
            s.outer.append((a, b, E))
        whole = unary_union([E for *_, E in s.outer]).buffer(0.3)
        s.holes = []  # those that open upwards, with the width that is seen
        for x, y, _, z, d in sorted(body.holes, key=lambda q: -q[4]):
            d = max(
                [d] + [q[4] for q in body.sinks if q[3] < 0 and math.hypot(q[0] - x, q[1] - y) + abs(q[2] - z) < 0.1]
            )
            under = any(
                a > z - 0.05 and A.intersects(shapely.Point(x, y).buffer(d / 2 - 0.1)) for a, _, A in body.slabs
            )
            under |= not whole.contains(shapely.Point(x, y).buffer(d / 2))  # it stands in the outline
            if d >= LEAST and not under and not any(math.hypot(q[0] - x, q[1] - y) < q[3] / 2 for q in s.holes):
                # a wide floor shines like the face, then only what is deeper in it is dark
                own = sorted((q for q in body.holes if math.hypot(q[0] - x, q[1] - y) < 0.1), key=lambda q: -q[4])
                dark = [(d, 0.0)]
                for q in own:
                    at = z
                    for p in own:  # sorted by width: down the wider holes to the floor in which this one begins
                        at = p[2] if p[4] > q[4] + 0.05 and p[3] > at - 0.05 else at
                    if q[4] < d - 0.1 and 0.05 < at < q[3] + 0.05 and q[2] < at - 0.05:
                        dark.append((q[4], z - at))
                deep = min(q[2] for q in own)
                s.holes.append((x, y, z, d, dark + [(0.0, z - deep)] * (z - deep < d and deep > 0.05)))
        s.flat = (
            unary_union([A for _, b, A in body.slabs if b > s.t - 0.05])
            .difference(unary_union([shapely.Point(x, y).buffer(d / 2) for x, y, _, d, _ in s.holes]))
            .buffer(-0.7)
        )

    def shadow(s, at, N, h):
        """What the lens at N, h over the mat sees of the part, thrown on the mat, and the height that each edge comes from."""
        out, tops = [], []
        for a, b, E in s.outer:
            E = put(E, at)
            ring = [affinity.scale(E, k, k, origin=tuple(N)) for k in (h / (h - a), h / (h - b))]
            tops.append((b, ring[1].boundary))
            out += ring
            for g, q in zip(shapely.get_parts(ring[0]), shapely.get_parts(ring[1])):
                u, v = shapely.get_coordinates(g.exterior), shapely.get_coordinates(q.exterior)
                out += list(shapely.convex_hull(shapely.multipoints(np.stack([u[:-1], u[1:], v[1:], v[:-1]], 1))))
        return max(shapely.get_parts(unary_union(out)), key=lambda g: g.area), tops


@functools.lru_cache(None)
def ways(name):
    """All ways in which a part can lie in the tray. The first is the one that its list of moves begins with."""
    names, forms = plan.tables()
    r = names[name]
    want = (
        next((q['lies'] for q in shapes.rd('Gauge/data/jobs.csv') if q['part'] == name), '')
        if (HOME / 'data/jobs.csv').exists()
        else ''
    )
    body, metal, out = shapes.body_of(forms[r['shape']]), plan.metal_of(r['material']), []
    for up, across in shapes.lays(body.size):
        p = posed.pose(body, up, across, metal)
        if p is not None:
            out += [Way(name, p, p.lies, p.lies == want), Way(name, p.turned(), p.lies + ', turned over', False)]
    if out and not any(w.wanted for w in out):
        out[0].wanted = True
    return sorted(out, key=lambda w: not w.wanted)


def same(a, pa, b, pb):
    """Are both answers the same body at the same place?"""
    if abs(a.t - b.t) > 0.05 or len(a.body.slabs) != len(b.body.slabs):
        return False
    for u, v in zip(a.body.slabs, b.body.slabs):
        if (
            abs(u[0] - v[0]) + abs(u[1] - v[1]) > 0.1
            or put(u[2], pa).symmetric_difference(put(v[2], pb)).buffer(-0.12).area > 0.2
        ):
            return False
    marks = lambda w, at: [
        (*place((x, y), at), 20 * z, 20 * way, 20 * d) for x, y, z, way, _, d in w.body.sinks
    ]  # noqa: E731
    U, V = marks(a, pa), marks(b, pb)
    return (
        len(U) == len(V)
        and all(min(math.dist(p, q) for q in V) < 1.0 for p in U)
        and len(a.body.cross) == len(b.body.cross)
    )


class Tray:
    """The pictures of one tray. shots: (grey picture, at)."""

    def __init__(s, shots, cam):
        s.cam, s.shots, s.maps = cam, [(cv2.GaussianBlur(im, (0, 0), 1.0), at) for im, at in shots], {}
        flat, seen = s.map(0.0)
        # mat and metal are told apart beside the edges, there both are there in equal parts
        steep = cv2.morphologyEx(flat, cv2.MORPH_GRADIENT, np.ones((5, 5), np.uint8)) * (
            cv2.erode(seen.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        )
        beside = flat[cv2.dilate((steep > max(40, 0.4 * steep.max())).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0]
        s.cut = float(cv2.threshold(beside, 0, 255, cv2.THRESH_OTSU)[0]) if len(beside) else 255.0
        s.mat, s.metal = (
            (float(np.median(beside[beside <= s.cut])), float(np.median(beside[beside > s.cut])))
            if len(beside)
            else (0.0, 0.0)
        )

    def map(s, z):
        """The tray as seen from straight above, for things at this height. Each point from the picture that is nearest."""
        z = round(z, 2)
        if z not in s.maps:
            P = np.stack(np.meshgrid(np.arange(X0, X1, FINE), np.arange(Y0, Y1, FINE)), -1)
            out, near = np.zeros(P.shape[:2], np.uint8), np.full(P.shape[:2], 1e9)
            for im, at in s.shots:
                q = project(s.cam, at, P, z).astype(np.float32)
                d = np.hypot(P[..., 0] - at[0], P[..., 1] - at[1]) + 1e6 * (
                    (q[..., 0] < 3) | (q[..., 1] < 3) | (q[..., 0] > W - 4) | (q[..., 1] > H - 4)
                )
                g = cv2.remap(im, q, None, cv2.INTER_LINEAR)
                ok = (d < near) & (
                    d < 1.3 * (s.cam[1] - at[2] - z)
                )  # farther out the lens error bends the picture back
                out[ok], near[ok] = g[ok], d[ok]
            s.maps[z] = out, near < 1e6
        return s.maps[z]

    def things(s, z):
        """Bright things on the mat as outlines, the largest first."""
        m = (s.map(z)[0] > s.mat + 0.1 * (s.metal - s.mat)).astype(np.uint8)  # walls that get little light too
        c, _ = cv2.findContours(
            cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
        )
        P = [q[:, 0] * FINE + (X0, Y0) for q in c if len(q) > 12]
        return sorted((shapely.Polygon(q).buffer(0) for q in P), key=lambda g: -g.area)

    def edges(s, w, at, wide):
        """Where the edges of the picture lie beside the outline of a part: points, normals, distance outwards, height, lens over the mat."""
        out = []
        for im, eye in s.shots:
            N, h = np.array(eye[:2]) + s.cam[5:7], s.cam[1] - eye[2]
            S, tops = w.shadow(at, N, h)
            c = shapely.get_coordinates(shapely.orient_polygons(S).exterior)
            n = np.maximum(1, np.ceil(np.hypot(*np.diff(c, axis=0).T) / 1.0)).astype(int)
            P = np.concatenate([a + (b - a) * ((np.arange(k) + 0.5) / k)[:, None] for a, b, k in zip(c, c[1:], n)])
            d = np.repeat(np.diff(c, axis=0) / np.hypot(*np.diff(c, axis=0).T)[:, None], n, 0)
            d = np.stack([d[:, 1], -d[:, 0]], 1)
            far = np.stack([shapely.distance(g, shapely.points(P)) for _, g in tops])
            z = np.array([b for b, _ in tops])[far.argmin(0)]
            t = 0.8 * np.stack([-d[:, 1], d[:, 0]], 1)
            along = np.all([min_far(tops, P + q) < 0.25 for q in (-t, t)], 0)
            way = np.linspace(-wide, wide, 41)
            px = project(s.cam, eye, P[:, None] + d[:, None] * way[:, None]).astype(np.float32)
            # a wall that the lens sees has no clear edge, and neither have its ends that run up to the top
            inside = ((px > 3) & (px < (W - 4, H - 4))).all((1, 2)) & (((N - P) * d).sum(1) < 0) & along
            if inside.sum() < 8:
                continue
            P, d, z = P[inside], d[inside], z[inside]
            g = cv2.remap(im, px[inside], None, cv2.INTER_LINEAR).astype(float)
            # the levels close to the edge count: farther in the ring of light shines in the metal
            by = (abs(way) > 0.4) & (abs(way) < 0.85) if wide < 2 else abs(way) > 0.6 * wide
            lo, hi = np.median(g[:, by & (way > 0)], 1), np.median(g[:, by & (way < 0)], 1)
            mid = (lo + hi)[:, None] / 2
            down = (g[:, :-1] >= mid) & (g[:, 1:] < mid)
            i = np.where(down, abs(way[:-1]), 99).argmin(1)
            r = np.arange(len(g))
            e = way[i] + (g[r, i] - mid[:, 0]) / np.maximum(g[r, i] - g[r, i + 1], 1e-6) * (way[1] - way[0])
            e[~down.any(1) | (hi - lo < 0.3 * (s.metal - s.mat))] = np.nan
            e -= s.cam[8] * h / s.cam[0]
            out.append(np.c_[P, d, e, z, np.tile([*N, h], (len(P), 1))])
        return np.concatenate(out) if out else np.zeros((0, 9))

    def fit(s, w, at):
        """Pulls one way to lie onto the edges. Gives (place, rest in mm, share of the outline found, highest corner in mm) or None. On a narrow
        leg there is no metal to compare with far from the edge, so the second try looks at the edge only."""
        return s.pull(w, at, (6.0, 3.0, 1.5, 1.5, 1.5)) or s.pull(w, at, (1.5,) * 6)

    def pull(s, w, at, steps):
        for wide in steps:
            E = s.edges(w, at, wide)
            ok = ~np.isnan(E[:, 4])
            if ok.sum() < 12 or ok.mean() < 0.5:
                return None
            P, n, e, z, N, h = E[ok, :2], E[ok, 2:4], E[ok, 4], E[ok, 5], E[ok, 6:8], E[ok, 8]
            k = h / (h - z)
            q = N + (P - N) / k[:, None] - at[:2]
            up = ((P - N) * n).sum(1) / (h - z)
            J = np.c_[
                k * n[:, 0], k * n[:, 1], k * (q[:, 0] * n[:, 1] - q[:, 1] * n[:, 0]), up, up * q[:, 0], up * q[:, 1]
            ]
            use = abs(e - np.median(e)) < max(0.3 if wide < 3 else wide, 3 * np.median(abs(e - np.median(e))))
            m = np.linalg.lstsq(J[use, :3], e[use], rcond=None)[0]
            at = np.array(at) + m
        all_ = np.linalg.lstsq(J[use], e[use], rcond=None)[0]
        x0, y0, x1, y1 = w.outer[-1][2].bounds
        c, v = math.cos(at[2]), math.sin(at[2])
        lift = max((all_[3:] @ (1, x * c - y * v, x * v + y * c) for x in (x0, x1) for y in (y0, y1)), key=abs)
        good = abs(e - J[:, :3] @ m) < 2 * REST
        bad = ''.join('x' if v else ' ' for v in np.isin(np.arange(len(E)), np.nonzero(ok)[0][good], invert=True))
        if 'x' * RUN in bad:  # something lies on a few mm of the edge
            good[:] = False
        s.grown = float(np.median(e) * s.cam[0] / h.mean())
        return at, float(np.sqrt(((e - J[:, :3] @ m)[use] ** 2).mean())), good.sum() / len(E), float(lift)

    def holes(s, w, at):
        """Holes of the drawing that the picture does not show, and dark spots where the drawing has none."""
        gone, whole = 0, put(unary_union([A for *_, A in w.outer]).buffer(-0.4), at)
        for x, y, z, d, dark in w.holes:
            g, _ = s.map(z)
            i = (place((x, y), at) - (X0, Y0)) / FINE
            n = int((d / 2 + 1.5) / 0.1)
            Q = np.stack(np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1)), -1) * 0.1
            near = (np.hypot(Q[..., 0], Q[..., 1]) < d / 2 + 1.5) & shapely.contains_xy(
                whole, *np.moveaxis(Q + (i * FINE + (X0, Y0)), 2, 0)
            )
            grey = cv2.remap(g, (i + Q / FINE).astype(np.float32), None, cv2.INTER_LINEAR)
            wide = math.sqrt(((grey < s.cut) & near).sum() * 0.01 * 4 / math.pi)
            # seen from the side, the dark wall over a shining floor shows as well
            _, eye = min(s.shots, key=lambda q: math.dist(q[1][:2], place((x, y), at)))
            aside = math.dist(np.array(eye[:2]) + s.cam[5:7], place((x, y), at)) / (s.cam[1] - eye[2] - z)
            dark = [math.sqrt(q * q + 1.27 * d * deep * aside) for q, deep in dark]
            more = 1.2 if len(w.outer) > 1 else 0.7  # beside a step its dark wall counts too
            gone += min(max(wide - q - max(more, 0.12 * q), q - wide - max(0.7, 0.12 * q)) for q in dark) > 0
        g, _ = s.map(w.t)
        m = np.zeros(g.shape, np.uint8)
        for A in shapely.get_parts(put(w.flat, at)):
            if A.geom_type == 'Polygon' and not A.is_empty:
                rings = [
                    np.round((shapely.get_coordinates(r) - (X0, Y0)) / FINE).astype(np.int32)
                    for r in (A.exterior, *A.interiors)
                ]
                cv2.fillPoly(m, rings, 1)
        spots = cv2.morphologyEx(((g < s.cut) & (m > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        return gone, sum(a * FINE**2 > 1.5 for a in cv2.connectedComponentsWithStats(spots)[2][1:, 4])


def find(shots, names, cam):
    """Everything that lies in the tray: a list of dicts with x, y, turn in degrees, name and face, or with why it was refused. names: the parts that can be there."""
    s, out = Tray(shots, cam), []
    if s.metal - s.mat < 40:
        return [dict(ok=False, why='no part, or too little light')]
    W_ = [w for n in dict.fromkeys(names) for w in ways(n)]
    if not W_:
        return [dict(ok=False, why='the cell has no list for a part of this name')]
    least = min(w.outer[-1][2].area for w in W_)
    things = {t: s.things(t) for t in {w.t for w in W_}}
    low = s.things(0.0)
    for T in low:
        if T.area < min(CHIP, 0.5 * least):
            continue
        good, bad = [], []
        for w in W_:
            G = max(things[w.t], key=lambda g: g.intersection(T).area)
            for r in turns(G):
                box = put(G, (0, 0, -r)).bounds
                if max(abs(box[2] - box[0] - w.body.w), abs(box[3] - box[1] - w.body.l)) > 4 + 0.35 * w.t:
                    continue
                at = np.r_[place(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), (0, 0, r)), r]
                b = T.bounds
                ends = [min((q for _, q in s.shots), key=lambda q: abs(q[1] - v)) for v in (b[1], b[3])]
                for _ in range(2):  # the lens sees walls of a tall part beside its outline
                    u, v = (w.shadow(at, np.array(q[:2]) + cam[5:7], cam[1] - q[2])[0].bounds for q in ends)
                    at[:2] += (b[0] + b[2]) / 2 - (u[0] + u[2] + v[0] + v[2]) / 4, (b[1] + b[3]) / 2 - (u[1] + v[3]) / 2
                f = s.fit(w, at)
                if f is None or f[1] > 2 * REST or f[2] < 0.6:
                    continue
                at, rest, seen, lift = f
                gone, odd = s.holes(w, at)
                S = unary_union(
                    [w.shadow(at, np.array(q[:2]) + cam[5:7], cam[1] - q[2])[0] for _, q in s.shots]
                ).buffer(1.0)
                if any(g.area > 2 for g in shapely.get_parts(T.difference(S))):
                    seen = 0.0
                why = f'{gone} holes are missing' * bool(gone > 0) or f'{odd} dark spots that the drawing does not have' * bool(odd > 0) or 'a corner stands up: a chip lies under it, or it is another part' * bool(abs(lift) > max(LIFT, 0.12 * cam[1] / min(w.body.w, w.body.l))) or 'something touches it or lies on it' * bool(seen < SEEN or rest > REST)  # fmt: skip
                (bad if why else good).append((rest + 5 * (gone + odd) + (1 - seen), w, at, rest, lift, why))
        best = min((q[0] for q in good), default=0)
        good.sort(key=lambda q: (q[0] > 1.5 * best + 0.02, not q[1].wanted, q[0]))
        x, y = T.centroid.coords[0]
        if not good:
            why = (
                min(bad, key=lambda q: q[0])[5]
                if bad
                else 'no part that should be here fits: it is another one, two that touch, or it lies crooked'
            )
            out.append(dict(ok=False, x=x, y=y, long=max(side(shapely.oriented_envelope(T))[1]), why=why))
            continue
        _, w, at, rest, lift, _ = good[0]
        other = next((q for q in good[1:] if not same(w, at, q[1], q[2])), None)
        turn = (math.degrees(at[2]) + 180) % 360 - 180
        r = dict(
            ok=True,
            name=w.name,
            x=float(at[0]),
            y=float(at[1]),
            turn=turn,
            face=w.face,
            long=w.body.l,
            rest=rest,
            lift=lift,
            why='',
            covers=w.shadow(at, np.array(shots[0][1][:2]) + cam[5:7], cam[1] - shots[0][1][2])[0],
        )
        if other is not None:
            r |= dict(
                ok=False,
                why=f'two answers: {other[1].name}, {other[1].face}, {math.degrees(other[2][2] - at[2]) % 360:.0f} degrees round',
            )
        elif not w.wanted:
            r |= dict(ok=False, why='it lies on the wrong face')
        else:
            g = posed.Grip(0, 0, w.body.w / 2 + 5, 3, False, 1, 1)
            if any(put(j, at).intersects(q) for j in plan.room().tips(g) for q in low if q is not T):
                r |= dict(ok=False, why='something lies where the jaws come down')
        out.append(r)
    return out


def turns(G):
    """Directions that a part with this outline can have: its smallest box, and its longest sides, because the walls of a tall part make it crooked."""
    c = shapely.get_coordinates(G.convex_hull.simplify(0.6))
    d = np.diff(c, axis=0)
    long = np.hypot(*d.T)
    own = [side(shapely.oriented_envelope(G))[0]] + [
        math.atan2(*d[i][::-1]) for i in np.argsort(-long)[:4] if long[i] > 6
    ]
    out = []
    for a in own:
        if all(abs((a - b + math.pi / 4) % (math.pi / 2) - math.pi / 4) > 0.05 for b in out):
            out.append(a)
    return [a + k * math.pi / 2 for a in out for k in range(4)]


def side(box):
    """Direction and the two lengths of a rectangle."""
    c = shapely.get_coordinates(box)
    u, v = c[1] - c[0], c[2] - c[1]
    return math.atan2(u[1], u[0]), (math.hypot(*u), math.hypot(*v))


def search(shoot, names, cam):
    """The same with the arm: two pictures of the whole tray, then one from straight above each thing, two for a long one. What is refused there
    gets one more look from the side. shoot(at) gives a picture."""
    out, first = [], [(shoot(at), at) for at in ((TRAY_IN, y, 0.0) for y in LOOKS)]
    for r in find(first, names, cam):
        for aside in (0, 25) if 'x' in r else ():
            ys = {min(max(r['y'] + d + aside, REACH[0]), REACH[1]) for d in ((0,) if r['long'] < 180 else (-r['long'] / 4, r['long'] / 4))}  # fmt: skip
            near = find([(shoot(at), at) for at in ((r['x'] + aside, y, 0.0) for y in sorted(ys))], names, cam)
            q = min(near, key=lambda q: math.dist((q.get('x', 0), q.get('y', 0)), (r['x'], r['y'])))
            r = q if q['ok'] or not aside else r
            if r['ok'] or 'x' not in r or 'answers' in r['why'] or 'face' in r['why']:
                break
        out.append(r)
    # a step in the dark cuts the picture of a part in two, and each half has been asked for
    return [r for i, r in enumerate(out) if 'covers' in r and not any(same_place(r, q) for q in out[:i]) or 'covers' not in r and not any('covers' in q and q['covers'].contains(shapely.Point(r['x'], r['y'])) for q in out if 'x' in r)]  # fmt: skip


def same_place(r, q):
    return 'covers' in q and math.dist((r['x'], r['y']), (q['x'], q['y'])) < 1.0


def moved(rows, r, x, y):
    """The list of moves for a part that lies as the picture says. x, y: where the list has its middle. The jaws come down turned with the part, and
    high up the wrist turns back. After that every row is as before."""
    out, a, seen = [], math.radians(r['turn']), []
    for q in rows:
        to = dict(v.split('=') for v in q['to'].split(';') if v)
        if q['what'] == 'over the part' and 'takes it from the first tray' not in seen:
            u, v = XC + float(to['X']) - x, YC - float(to['Y']) - y
            to['X'] = f'{r["x"] + u * math.cos(a) - v * math.sin(a) - XC:.3f}'
            to['Y'] = f'{YC - r["y"] - u * math.sin(a) - v * math.cos(a):.3f}'
            to['C'] = f'{r["turn"]:.2f}'
        elif q['what'] == 'up' and seen.count('up') == 1 and seen[-1] == 'up':
            to['C'] = '0'
        seen.append(q['what'])
        out.append(dict(q, to=';'.join(f'{k}={v}' for k, v in to.items())))
    return out
