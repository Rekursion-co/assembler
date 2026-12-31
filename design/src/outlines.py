"""Milling programs for the shape and the holes of every bracket, stage part, stepped block and of the milled parts of Slides, Units and Holders. Run with FreeCAD's Python. Writes Outlines/.

    outlines.py            write everything, then check it
All these solids have only flat faces along the three axes and round holes, so each one is a stack of flat layers seen from any side. For the fewest sides that uncover everything
the tool path follows the outline of each layer at a distance of the tool radius, then steps outwards. Every program is read back by a small interpreter of its own that sweeps the
round tool over a 0.4 mm grid: nothing of the finished part may be cut (tolerance one grid step) and what stays behind is reported. Not covered: clamping on the real vice.
"""

import FreeCAD, Part  # first, its start-up removes names imported before it
import sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import csv, glob, itertools, json, math, os, pickle, re, shutil, tempfile, time, collections as C
import numpy as np, shapely, shapely.geometry as G, shapely.ops as SO
import bodies, drawsolid as D, fastmoves, programs as P

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Outlines'
V = FreeCAD.Vector
rd = P.rd
f = P.f
DEEP = 100.0  # deepest cut from one side, longest 16 mm end mill
SKIP = (
    'output hub',
    'cross shaft',
    'line shaft',
    'reducing bush',
    'rack',
    'belt clamp',
    'pulley block',
    'belt cover',
    'centring ring',
    'bearing sleeve',
    'pulley shaft',
)  # printed, turned, cut to length or pressed: no milling program
TAP = {1.6: 2.0, 2.05: 2.5, 2.1: 2.5, 2.5: 3.0, 3.3: 4.0, 4.2: 5.0, 5.0: 6.0, 6.8: 8.0, 6.7: 8.0}
# The solids show a thread as 0.84 times its size and a hole for a pin a little wider than the pin. The mill needs a drill that can be bought
CORE = {1.68: 1.6, 2.1: 2.05, 2.52: 2.5, 3.36: 3.3, 5.04: 5.0, 6.72: 6.8}
PIN = {3.02: 3.0, 4.02: 4.0, 5.02: 5.0, 5.98: 6.0, 6.02: 6.0, 8.01: 8.0, 10.02: 10.0, 12.02: 12.0}
SEATS = {
    16,
    17,
    19,
    20,
    22,
    24,
    25,
    26,
    28,
    30,
    32,
    35,
    37,
    38.1,
    40,
    42,
    47,
    52,
    55,
    62,
    72,
    80,
}  # outer rings of bearings and pilots of motors


def seat(d):
    """Size of a bore that needs a fit, or nothing. The solids show such a bore exactly or 0.02 to 0.03 mm wider. All other wide bores only let something pass."""
    r = round(d, 1)
    return r if r in SEATS and abs(d - r) < 0.001 or r == round(d) and 0.015 < d - r < 0.035 else None


CUT = [
    (25.0, 40, 75, 110),
    (16.0, 32, 65, 100),
    (10.0, 22, 45, 75),
    (6.0, 13, 30, 60),
    (4.0, 11, 22, 50),
    (3.0, 8, 16, 30),
    (2.0, 6, 12, 20),
]  # end mills: diameter, reach normal, long, extra long. 25 mm with inserts
WORTH = {
    25.0: 60000.0,
    16.0: 6000.0,
}  # mm3 a large tool must have to remove on this side, otherwise the next smaller one does it


LENGTHS = '', 'long', 'extra long'  # the three reaches in CUT
SAVES = 120.0  # seconds that a second length of a cutter must save beside its change, before somebody puts it into the mill


def poly(s, k, z):
    """Section of the solid at height z along axis k as an area."""
    n = [0, 0, 0]
    n[k] = 1
    a, b = [i for i in range(3) if i != k]
    A = G.Polygon()
    for w in s.slice(V(*n), z):
        p = []
        first = False
        for e in w.OrderedEdges:
            q = e.discretize(2) if type(e.Curve).__name__ == 'Line' else e.discretize(Deflection=0.01)
            q = [(v[a], v[b]) for v in q]
            if first and min(math.dist(p[0], q[0]), math.dist(p[0], q[-1])) < min(
                math.dist(p[-1], q[0]), math.dist(p[-1], q[-1])
            ):
                p = p[::-1]  # the direction of the first edge shows only with the second
            if p and math.dist(p[-1], q[-1]) < math.dist(p[-1], q[0]):
                q = q[::-1]
            first = not p
            p += q[1:] if p else q
        if len(p) > 2:
            A = A.symmetric_difference(G.Polygon(p).buffer(0))
    return A


def rings(A):
    return [
        r
        for g in (A.geoms if hasattr(A, 'geoms') else [A])
        if isinstance(g, G.Polygon) and not g.is_empty
        for r in (g.exterior, *g.interiors)
    ]


def paths(C0, step):
    out = []
    A = C0
    while not A.is_empty and A.area > 0.01:
        out.append(rings(A))
        A = A.buffer(-step)
    return out


def tracks(c, rest, R):
    """The ways of the tool centre in one free area, from the outside towards the part. Only where there is still something to cut: (True, points) starts and ends clear of the material, (False, points) is a closed lap inside it."""
    out = []
    near = rest.buffer(R + 0.25)
    for lv in paths(c, 0.9 * R)[::-1]:
        for r in lv:
            q = G.LineString(r.simplify(0.01).coords)
            if len(q.coords) < 4:
                continue
            u = q.intersection(near)
            if u.is_empty or u.length < 0.05:
                continue
            if u.length > q.length - 0.3:
                out.append((False, list(q.coords)))
                continue
            g = [
                v for v in (u.geoms if hasattr(u, 'geoms') else [u]) if isinstance(v, G.LineString) and v.length > 1e-6
            ]
            if len(g) > 1:
                g = SO.linemerge(g)
                g = list(g.geoms) if hasattr(g, 'geoms') else [g]
            out += [(True, list(v.coords)) for v in g]
    a = c.buffer(0.02)
    shapely.prepare(a)
    return out, a


def snap(a):
    """On a grid of a thousandth of a millimetre."""
    try:
        return shapely.set_precision(a, 0.001)
    except Exception:
        return shapely.set_precision(a, 0.001, mode='pointwise').buffer(0)


def heights(s, k, a, b):
    """Where a layer is cut to see what stands in it: both ends, the middle, and every millimetre where a round face lies across."""
    H_ = {(a + b) / 2, *((a + 0.03, b - 0.03) if b - a > 0.1 else ())}
    ax = [0, 0, 0]
    ax[k] = 1
    for f_ in s.Faces if b - a > 2 else ():
        t = type(f_.Surface).__name__
        q = f_.BoundBox
        lo, hi = ((q.XMin, q.XMax), (q.YMin, q.YMax), (q.ZMin, q.ZMax))[k]
        if t == 'Plane' or t in ('Cylinder', 'Cone') and abs(f_.Surface.Axis.dot(V(*ax))) > 0.999:
            continue
        H_ |= {float(v) for v in np.arange(math.floor(a) + 0.5, b, 1.0) if max(a, lo - 1) < v < min(b, hi + 1)}
    return sorted(H_)


def join(a, b):
    """Both areas as one, without hairline gaps. The offset sometimes loses the whole area by rounding, then a fine grid is used."""
    if a.is_empty:
        return b
    u = a.union(b)
    if u.area < max(a.area, b.area) - 0.01:
        u = shapely.union(snap(a), snap(b), grid_size=0.001)  # the union itself can come back empty
    if u.area < max(a.area, b.area) - 0.05:
        raise ValueError('areas do not join')
    v = u.buffer(0.002, join_style='mitre').buffer(-0.002, join_style='mitre')
    if abs(v.area - u.area) > 0.01 + 2e-4 * u.area:
        v = snap(u.buffer(0))
    if abs(v.area - u.area) > 0.05 + 1e-3 * u.area:
        raise ValueError(f'areas do not join: {u.area:.2f} {v.area:.2f}')
    return v


def passes(d, ln, O, steel, no):
    """What one end mill of one length does on its layers: lines and seconds."""
    t = []
    n = min(8000, round((300 if not steel else 120) / (math.pi * d / 1000), -1))
    F = round(n * 2 * (min(0.13, 0.0065 * d) if not steel else min(0.1, 0.004 * d)))
    dz = min(8.0, d * ((0.6, 0.45, 0.3) if not steel else (0.25, 0.18, 0.1))[LENGTHS.index(ln)])
    t += [
        f'(T{no} MILL {f(d)}{" " + ln.upper() if ln else ""})',
        f'T{no} M6',
        f'S{n:.0f} M3',
        'G0 G54 X-20. Y-20.',
        f'G43 H{no} Z10. M8',
    ]
    sec = 12
    for z0, z1, areas, above in O:

        def hits(p):
            return not above.is_empty and above.intersects(G.Point(p).buffer(d / 2 + 0.05))  # noqa: B023

        def down(p, at):
            """Over the start of a track and down to 0.5 mm above the last pass. Slowly from the top on, where a wider tool left a rest."""
            slow = [f'G1 Z{f(-at + 0.5)} F100'] if hits(p) else [f'G0 Z{f(-at + 0.5)}']
            return ['G0 Z5.', f'G0 X{f(p[0])} Y{f(p[1])}', *(['G0 Z0.5'] if hits(p) else []), *slow]

        for (
            segs,
            area,
            thin,
        ) in (
            areas
        ):  # one area down to its floor, then the next. Where a fifth of the tool or less is in the material it may go 2.5 times as deep
            N = max(1, math.ceil((z1 - z0) / (dz * (2.5 if thin and d <= 10 else 1)) - 1e-6))
            pos = None
            for i in range(N):
                at = z0 + (z1 - z0) * i / N
                z = z0 + (z1 - z0) * (i + 1) / N
                low = False  # low: the tool is at the depth of this pass
                for clear, q in segs:
                    if clear:
                        q = q[::-1] if pos and math.dist(pos, q[-1]) < math.dist(pos, q[0]) else q
                    else:
                        j = min(range(len(q) - 1), key=lambda u: math.dist(pos, q[u])) if pos else 0
                        if hits(q[j]):  # begin where nothing stands above
                            j = min(
                                range(len(q) - 1), key=lambda u: (hits(q[u]), math.dist(q[j], q[u]))
                            )  # noqa: B023
                        q = q[j:-1] + q[: j + 1]
                    way = math.dist(pos, q[0]) if pos else 1e9
                    near = way < 0.01 or way < 3 * d and area.covers(G.LineString([pos, q[0]]))
                    le = sum(math.dist(u, v) for u, v in zip(q, q[1:]))
                    if low and near:
                        t.append(f'G1 X{f(q[0][0])} Y{f(q[0][1])} F{F * .5:.0f}')
                        sec += way / F * 120  # sideways into the next track, the tool stays down
                    elif clear:  # both ends of an open track are free of material
                        if near:
                            t.append(f'G1 X{f(q[0][0])} Y{f(q[0][1])} F{F:.0f}')
                        else:
                            q = q[::-1] if hits(q[0]) and not hits(q[-1]) else q
                            t += down(q[0], at)
                            sec += 1.5 + (at / 100 * 60 if hits(q[0]) else 0)
                        t.append(f'G1 Z{f(-z)} F{min(F, 600):.0f}')
                        sec += (way if near else 0) / F * 60 + (z - at) / min(F, 600) * 60
                    else:  # down a gentle slope along the track, then one full lap that also takes the slope away
                        t += [*down(q[0], at), f'G1 Z{f(-at)} F200']
                        sec += at / 100 * 60 if hits(q[0]) else 0
                        run = 0
                        rl = min(le, 14 * (z - at))
                        i_ = 0
                        m_ = len(q) - 1
                        b = q[0]
                        while run < rl - 1e-6:
                            a, b = q[i_ % m_], q[i_ % m_ + 1]
                            dd = math.dist(a, b)
                            u = min(1.0, (rl - run) / dd) if dd else 1.0
                            run += dd * u
                            b = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
                            t.append(
                                f'G1 X{f(b[0])} Y{f(b[1])} Z{f(-at - (z - at) * min(1, run / rl))} F{F * .5:.0f}'
                            )
                            i_ += 1
                        i_ -= 1
                        q = [b, *(q[(i_ + 1 + v) % m_] for v in range(m_)), b]
                        sec += 2 * rl / F * 60 + 1.7
                    t += [
                        f'G1 X{f(v[0])} Y{f(v[1])}' + (f' F{F:.0f}' if not j_ else '') for j_, v in enumerate(q[1:])
                    ]
                    sec += le / F * 60
                    pos = q[-1]
                    low = True
            t.append('G0 Z5.')
            sec += 0.5
    t += ['M9', 'G0 Z50. M5']
    return t, sec


def shares(O, reaches):
    """The layers, cut at the reach of each length. The short end mill goes first, the next one begins where it ends."""
    out, a = [], 0.0
    for b in reaches:
        out.append([(max(z0, a), min(z1, b), *q) for z0, z1, *q in O if z0 < b - 0.01 and z1 > a + 0.01])
        a = b
    return out


def outline(L, lev, stock, Z, up, steel, title, T):
    """L: areas of the layers from the top down, lev: their lower ends as depths. stock: area of the block. Coordinates are already those of the table."""
    sh = G.Polygon()
    ops = C.OrderedDict()
    top = 0.0
    dmax = 0.0
    L_, u_ = [], G.Polygon()
    for i, (A, z) in enumerate(
        zip(L, lev)
    ):  # layers that show the same outline from above are cut as one, as long as the same tools reach them
        v_ = join(u_, A)
        same = (
            L_
            and v_.area - u_.area < 0.05
            and [min(z, DEEP) > q[3] for q in CUT] == [L_[-1][1] > q[3] for q in CUT]
            and z <= DEEP
        )
        if same:
            L_[-1][1] = z
        else:
            L_.append([A, z])
        u_ = v_
    Q = (
        []
    )  # layers: upper end, lower end, what is part from here up, what is still there for the next tool, the same with thin rests
    for A, z in L_:
        if z > DEEP:
            if top >= DEEP - 0.5:
                break
            z = DEEP
        sh = join(sh, A)
        need = stock.difference(sh)
        Q.append([top, z, sh, need, need, need])
        top = z
    for (
        d,
        *fl,
    ) in (
        CUT
    ):  # one tool goes through all its layers before the next one starts, so a lower layer may use it only when it (or a larger one) has cleared those above
        R = d / 2
        big = [q[4].area * (q[1] - q[0]) for q in Q if q[1] <= fl[2]]
        use = [
            q[1] <= fl[2] and (sum(big[i:]) >= WORTH.get(d, 0) or not any(q[1] <= v[3] for v in CUT if 10 <= v[0] < d))
            for i, q in enumerate(Q)
        ]
        for i, q in enumerate(Q):
            z0, z, sh_, need, rest, _ = q
            if need.area < 0.3 or rest.buffer(-0.36).area < 0.02 or z > fl[2]:
                continue  # what is left are inner corners with the radius of the tool, 2 mm at most. Too deep for this diameter: the corner keeps the larger radius
            if not any(use[i:]):
                continue
            free = stock.buffer(R + 0.6, join_style='mitre').difference(sh_.buffer(R + 0.01, quad_segs=10))
            c = free if rest is need else free.intersection(rest.buffer(R))
            if c.area < 0.02:
                continue
            sw = c.buffer(R - 0.02)
            nr = rest.difference(sw).buffer(-0.1).buffer(0.1)  # without the hair-thin edges that rounding leaves
            if rest.area - nr.area < 0.3:
                continue
            ops.setdefault(d, []).append(
                (
                    z0,
                    z,
                    [
                        (*v, rest.intersection(g.buffer(R)).buffer(-0.1 * d).is_empty)
                        for g in (c.geoms if hasattr(c, 'geoms') else [c])
                        if g.area > 0.01
                        for v in [tracks(g, rest, R)]
                        if v[0]
                    ],
                    SO.unary_union([v[5] for v in Q[:i]]),  # what this tool and the wider ones left standing above
                )
            )
            q[4], q[5] = nr, q[5].difference(sw).buffer(-0.02).buffer(0.02)
            dmax = max(dmax, z)
    if not ops:
        return None
    t = []
    sec = 40.0
    for d, O in ops.items():
        fl = next(q[1:] for q in CUT if q[0] == d)
        last = next(i for i, q in enumerate(fl) if max(v[1] for v in O) <= q)
        best = None
        for few in range(last + 1):  # the longest alone, then with one or two shorter ones before it
            for w in itertools.combinations(range(last), few):
                S = [(i, q) for i, q in zip((*w, last), shares(O, [fl[i] for i in (*w, last)])) if q]
                s_ = sum(passes(d, LENGTHS[i], q, steel, 0)[1] + SAVES for i, q in S)
                if best is None or s_ < best[0] - 0.01:
                    best = s_, S
        for i, q in best[1]:
            a, b = passes(d, LENGTHS[i], q, steel, T('mill', d, LENGTHS[i]))
            t += a
            sec += b
    return t, sec, dmax, ops


def sweep(text, tool, X, Y):
    """Independent reader: depth map of what the program removes on the grid X, Y."""
    M = np.zeros((len(X), len(Y)))
    x = y = 0.0
    z = 50.0
    R = 0
    bad = []
    mode = 0
    for l in text.splitlines():
        l = re.sub(r'\(.*?\)', '', l)
        w = dict((a, float(b)) for a, b in re.findall(r'([A-Z])(-?[\d.]+)', l))
        g = [float(b) for b in re.findall(r'G([\d.]+)', l)]
        if 91 in g:
            break
        if 'T' in w and 'M' in w:
            R = tool[int(w['T'])] / 2
        if 0 in g:
            mode = 0
        if 1 in g:
            mode = 1
        if not set(w) & set('XYZ'):
            continue
        nx, ny, nz = w.get('X', x), w.get('Y', y), w.get('Z', z)
        if mode == 0 and (nx, ny) != (x, y) and z < 4.9:
            bad.append('fast sideways while low')
        if nz < 0 or z < 0:
            i0, i1 = np.searchsorted(X, (min(x, nx) - R, max(x, nx) + R))
            j0, j1 = np.searchsorted(Y, (min(y, ny) - R, max(y, ny) + R))
            if i1 > i0 and j1 > j0:
                gx, gy = X[i0:i1, None], Y[None, j0:j1]
                dx, dy = nx - x, ny - y
                q = dx * dx + dy * dy
                t = np.clip(((gx - x) * dx + (gy - y) * dy) / q, 0, 1) if q else 0.0 * (gx + gy)
                hit = (gx - x - t * dx) ** 2 + (gy - y - t * dy) ** 2 <= R * R
                dep = -(z + (nz - z) * t)
                m = M[i0:i1, j0:j1]
                if mode == 0 and (hit & (dep > m + 0.02)).any():
                    bad.append('fast into the material')
                if (
                    mode == 1
                    and not q
                    and nz < z
                    and (((gx - x) ** 2 + (gy - y) ** 2 <= max(0.0, R - 0.45) ** 2) & (dep > m + 0.6)).any()
                ):
                    bad.append('straight down into the material')
                m[hit] = np.maximum(m[hit], dep[hit])
        x, y, z = nx, ny, nz
    return M, bad


def too_deep(text):
    """Reads a finished program: does an end mill go deeper than it is long, or a shorter one come after a longer one of the same diameter?"""
    bad, d, ln, had, low = [], 0, '', {}, 0
    for l in [*text.splitlines(), '(T0 MILL 0)']:
        if q := re.match(r'\(T\d+ MILL ([\d.]+) ?(EXTRA LONG|LONG)?\)', l):
            reach = next((v[1 + LENGTHS.index(ln)] for v in CUT if v[0] == d), 0)
            if low > reach + 0.01:
                bad.append(f'end mill {f(d)} {ln} goes {low:.1f} deep and reaches {reach}')
            d, ln, low = float(q[1]), (q[2] or '').lower(), 0
            if had.get(d, -1) >= LENGTHS.index(ln):
                bad.append(f'end mill {f(d)} {ln} comes after one that is as long')
            had[d] = LENGTHS.index(ln)
        elif d:
            low = max([low, *(-float(z) for z in re.findall(r'Z(-[\d.]+)', l))])
    return bad


def grown(a):
    """A field and its six neighbours. A single layer of grid cells on a face is a rounding of the grid, not material left behind."""
    b = np.pad(a, 1)
    o = a.copy()
    for ax in range(3):
        o |= np.roll(b, 1, ax)[1:-1, 1:-1, 1:-1] | np.roll(b, -1, ax)[1:-1, 1:-1, 1:-1]
    return o


def rest(s, over, h, L):
    """Every place with metal the programs leave, in words: what is there, where it is from the lowest corner of the part, and how to take it off. Returns the sentences."""
    from scipy import ndimage

    lab, n = ndimage.label(over, np.ones((3, 3, 3)))
    if not n:
        return []
    vol = np.bincount(lab.ravel())[1:] * h**3
    round_ = []
    for q in s.Faces:  # round walls seen from inside, whole or cut open by an edge
        c = q.Surface
        if type(c).__name__ != 'Cylinder' or q.Orientation == 'Forward':
            continue
        k = max(range(3), key=lambda i: abs(c.Axis[i]))
        b = q.BoundBox
        lo, hi = [b.XMin, b.YMin, b.ZMin], [b.XMax, b.YMax, b.ZMax]
        round_.append((k, tuple(c.Center), c.Radius, lo[k], hi[k], q.ParameterRange[1] - q.ParameterRange[0]))
    said = {}
    for i, box in enumerate(ndimage.find_objects(lab)):
        if vol[i] < 1.5:
            continue
        lo = [q.start * h for q in box]
        hi = [min(L[k], q.stop * h) for k, q in enumerate(box)]
        P_ = (np.argwhere(lab[box] == i + 1) + [q.start for q in box] + 0.5) * h
        hit = []
        for k, c, r, z0, z1, turn in round_:
            a, b = [j for j in range(3) if j != k]
            d = np.hypot(P_[:, a] - c[a], P_[:, b] - c[b])
            if (
                r < 16
                and turn > 2.0
                and (d <= r + h).mean() > 0.9
                and min(hi[k], z1) - max(lo[k], z0) > 0.5 * (hi[k] - lo[k])
            ):
                hit.append((r, k, a, b, c, z0, z1))
        if hit:
            r, k, a, b, c, z0, z1 = min(hit)
            z0, z1 = min(z0, lo[k]), max(z1, hi[k])
            t = f"cut the round hole dia {f(2 * r)} at {'xyz'[a]} {f(c[a])} {'xyz'[b]} {f(c[b])}, {'xyz'[k]} {f(z0)} to {f(z1)}, on the hand mill"
        else:
            k = max(range(3), key=lambda j: hi[j] - lo[j])
            a, b = [j for j in range(3) if j != k]
            what = 'mill out the pocket' if min(q - p for p, q in zip(lo, hi)) > 5 else 'file or mill out the corner'
            t = f"{what} at {'xyz'[a]} {f(lo[a])} to {f(hi[a])}, {'xyz'[b]} {f(lo[b])} to {f(hi[b])}, {'xyz'[k]} {f(lo[k])} to {f(hi[k])}"
        said[t] = said.get(t, 0) + vol[i]
    return [f'by hand: {t} ({v:.0f} mm3 left)' for t, v in sorted(said.items(), key=lambda q: -q[1])]


def one(job):
    key, src, grade, given, boxes = job
    T = P.Tools()
    out = []
    note = []
    bad = []
    mins = 0
    try:
        if isinstance(src, str):
            s = Part.read(str(H / src)).Solids[0]
        else:
            b = [Part.makeBox(*q[1], V(*q[0])) for q in src]
            s = b[0].fuse(b[1:]).removeSplitter() if len(b) > 1 else b[0]
        why, only_ = other(s) if given == 'new' else ('', None)
        if why:
            return dict(
                key=key,
                bad=[],
                files=[],
                tools={},
                note='no milling program: ' + why,
                left=0,
                remove=0,
                block='',
                sides=0,
                holes=0,
                minutes=0,
                hidden=0,
                grid=0,
            )
        bb = s.BoundBox
        o = [bb.XMin, bb.YMin, bb.ZMin]
        s.translate(V(*(-v for v in o)))
        L3 = [bb.XLength, bb.YLength, bb.ZLength]
        steel = grade[:2] not in ('EN', 'al', 'PO', 'po')
        hs = D.holes(s)
        fill = []
        rows = []
        bores = []
        pair = (
            given if isinstance(given, tuple) else None
        )  # pocket for two bearings: size, depth in the solid, depth to mill
        if pair:
            note.append(
                f'pocket dia {f(pair[0])}: measure the two bearings first and mill it 0.05 less deep than both, {f(pair[2])} in the program'
            )
        for k, *p, d, dep, thr in hs:
            k = 'xyz'.index(k)
            ends = [  # fits on the same line that close this bore on both sides: no outline can reach it
                q[1 + k]
                for q in hs
                if q[0] == 'xyz'[k] and seat(q[4]) and q[4] > d and math.dist(q[1:4], p) == abs(q[1 + k] - p[k])
            ]
            behind = not seat(d) and len(ends) > 1 and min(abs(p[k] - e) for e in ends) + dep <= 45
            if d > P.BORE and (
                not (seat(d) or behind) or dep > 45
            ):  # milled with the outline. A deep fit cannot be reached by the mill of the hole program
                if seat(d):
                    note.append(f'bore dia {f(d)}: finish with the boring head')
                bores.append((k, p, d, dep, thr))
                continue
            start = p[k]
            into = -1 if start > dep - 0.02 and (thr or start > L3[k] / 2) else 1
            if into == 1 and start + dep > L3[k] + 0.03:
                into = -1
            q = [*p]
            q[k] = start if into > 0 else start - dep
            lost = D.metal(s, (0, 0, 0), k, p, d, q[k], q[k] + dep)
            if lost > 1.0:
                bad.append(f'hole {f(d)} x {f(dep)} at {q} goes through {lost:.0f} mm3 of metal that has to stay')
            n = [0, 0, 0]
            n[k] = 1
            fill.append(Part.makeCylinder(d / 2 + 0.01, dep, V(*q), V(*n)))
            real, pin = seat(d) or d if d > P.BORE else CORE.get(d, PIN.get(d, d)), d in PIN
            held = (
                pair and not thr and (real, round(dep, 2)) == pair[:2]
            )  # the cover has to press on the bearings, not on the block
            if held:
                dep, pair = pair[2], None
            M = None if pin or d > P.BORE else TAP.get(real)
            rows.append(
                dict(
                    x=p[0],
                    y=p[1],
                    z=p[2],
                    axis='xyz'[k],
                    into=into,
                    dia=real,
                    depth=dep,
                    kind=(
                        'tapped'
                        if M
                        else 'reamed' if pin else 'bearing bore' if d > P.BORE and seat(d) else 'clearance'
                    ),
                    M=M or '',
                    style='',
                    cbore=0,
                    cbore_depth=0,
                    thread=dep if thr else max(1.0, dep - (0.5 if M else 0)),
                    joint=f'{key} {d}',
                )
            )
        if pair:
            bad.append(f'no pocket dia {f(pair[0])} x {f(pair[1])} for the two bearings')
        S = s.fuse(fill) if fill else s
        S = S.common(Part.makeBox(*L3))
        S = S.removeSplitter()
        SK = []
        for k in range(3):  # seen from one side, a bore that runs across is hidden inside
            c = []
            for q, p, d, dep, thr in bores:
                if q != k:  # only as long as the bore is, not through the gaps beside it
                    n = [0, 0, 0]
                    n[q] = 1
                    full = []
                    for e in (p[q] - dep, p[q]):
                        u = [*p]
                        u[q] = e
                        w_ = Part.makeCylinder(d / 2 - 0.05, dep, V(*u), V(*n))
                        full.append((s.common(w_).Volume, e))
                    u = [*p]
                    u[q] = min(full)[1]
                    c.append(Part.makeCylinder(d / 2 + 0.01, dep, V(*u), V(*n)))
            SK.append(S.fuse(c).common(Part.makeBox(*L3)).removeSplitter() if c else S)
        lev = [sorted({round(v.Point[k], 3) for v in SK[k].Vertexes} | {0.0, round(L3[k], 3)}) for k in range(3)]
        lev = [[a for i, a in enumerate(q) if i == 0 or a - q[i - 1] > 0.015] for q in lev]
        h = 0.4 if max(L3) < 260 else 0.8
        g = [np.arange(h / 2, L3[k] - 0.05, h) for k in range(3)]
        lay = {
            k: [
                SO.unary_union([poly(SK[k], k, z) for z in heights(SK[k], k, a, b)]) for a, b in zip(lev[k], lev[k][1:])
            ]
            for k in range(3)
        }  # what stands anywhere in a layer is kept: a groove that lies across is cut from its own side
        vox = np.ones([len(q) for q in g], bool)
        k = min(range(3), key=lambda q: L3[q])
        a, b = [q for q in range(3) if q != k]
        gx, gy = np.meshgrid(g[a], g[b], indexing='ij')
        w = np.zeros_like(np.moveaxis(vox, k, 2))
        old = None  # the real part, cut at every grid step: pockets that lie across are exact too
        for u, z in enumerate(g[k]):
            A = poly(S, k, z)
            if old is None or not A.equals(old[0]):
                old = A, shapely.contains_xy(A, gx, gy)
            w[:, :, u] = old[1]
        vox = np.moveaxis(w, 2, k).copy()
        e = np.pad(vox, 1, constant_values=True)
        core = vox.copy()
        for ax in range(3):
            core &= np.roll(e, 1, ax)[1:-1, 1:-1, 1:-1] & np.roll(e, -1, ax)[1:-1, 1:-1, 1:-1]
        for q in rows:  # a hole that crosses a gap: the air between its ends is no part
            k = 'xyz'.index(q['axis'])
            a, b = [i for i in range(3) if i != k]
            c = [q['x'], q['y'], q['z']]
            e0, e1 = sorted((c[k], c[k] + q['into'] * q['depth']))
            sh_ = [1, 1, 1]
            f_ = []
            for i in range(3):
                sh_ = [1, 1, 1]
                sh_[i] = -1
                f_.append(g[i].reshape(sh_))
            core &= (
                ~((f_[a] - c[a]) ** 2 + (f_[b] - c[b]) ** 2 <= (q['dia'] / 2 + 0.45) ** 2) | (f_[k] < e0) | (f_[k] > e1)
            )
        left = ~vox
        allv = left.sum() * h**3
        sides = []
        while left.sum() * h**3 > max(1.5, 0.0004 * vox.size * h**3) and len(sides) < 6:
            best = None
            for k in range(3):
                for sg in (1, -1):  # tool moves along sg
                    if (k, sg) in sides or only_ not in (None, k):
                        continue
                    r = ~np.logical_or.accumulate(vox if sg > 0 else np.flip(vox, k), k)
                    r = r if sg > 0 else np.flip(r, k)
                    sl = [slice(None)] * 3
                    nd = int(DEEP / h)
                    sl[k] = slice(nd, None) if sg > 0 else slice(0, max(0, r.shape[k] - nd))
                    r[tuple(sl)] = False
                    ax2 = tuple(i for i in range(3) if i != k)
                    got = (r & left).sum() / (
                        1 + (h * (r & left).any(ax2).sum() / 60) ** 2
                    )  # a shallow side is worth more than a deep one
                    if not best or got > best[0]:
                        best = (got, k, sg, r)
            if not best or best[0] < 1:
                break
            sides.append(best[1:3])
            left &= ~best[3]
        if any(type(q.Surface).__name__ == 'Cone' for q in s.Faces):
            note.append('countersinks with the hand drill')
        hidden = left.sum() * h**3
        done = np.zeros_like(vox)
        for k, sg in sides:
            kk = ('xyz'[k], sg)
            (a, sa), (b, sb) = P.VIEW[kk]
            W, Dp, Z = L3[a], L3[b], L3[k]
            turn = Dp > W
            lo2 = [i for i in range(3) if i != k]

            def tab(A):
                M = [
                    sa if lo2[0] == a else 0,
                    sa if lo2[1] == a else 0,
                    sb if lo2[0] == b else 0,
                    sb if lo2[1] == b else 0,
                    0 if sa > 0 else W,
                    0 if sb > 0 else Dp,
                ]
                from shapely.affinity import affine_transform as AT

                A = AT(A, M)
                return AT(A, [0, 1, -1, 0, 0, W]) if turn else A

            order = list(range(len(lay[k])))[:: 1 if sg > 0 else -1]
            dep = [lev[k][i + 1] if sg > 0 else Z - lev[k][i] for i in order]
            X, Y = (Dp, W) if turn else (W, Dp)
            r = outline([tab(lay[k][i]) for i in order], dep, G.box(0, 0, X, Y), Z, sg, steel, key, T)
            if not r:
                continue
            t, sec, dm, ops = r
            hold = max(8.0, dm / 5)  # what the vice needs: 8 mm, and a fifth of the depth cut
            if Z - dm < hold - 0.01:
                more = math.ceil(hold - Z + dm - 0.01)
                note.append(f"side {kk[0]}{'+' if sg > 0 else '-'}: take the block {more} mm thicker, face it off last")
            text = '\n'.join(
                [
                    '%',
                    f'({key.upper()[:60]})',
                    f'(OUTLINE, SIDE {kk[0]}{"+" if sg > 0 else "-"}{" TURNED" if turn else ""}, BLOCK {f(X)} X {f(Y)} X {f(Z)})',
                    '(X0 Y0 = LOWER LEFT CORNER, Z0 = TOP)',
                    'G21 G17 G40 G49 G80 G90 G94',
                    *t,
                    'G91 G28 Z0',
                    'G90',
                    'M30',
                    '%',
                    '',
                ]
            )
            mins += sec / 60
            tl = {n_: q[1] for q, n_ in T.t.items()}
            gu = g[a] if sa > 0 else W - g[a]
            gv = g[b] if sb > 0 else Dp - g[b]
            XX, YY = (gv, W - gu) if turn else (gu, gv)
            ix, iy = np.argsort(XX), np.argsort(YY)
            M, er = sweep(text, tl, XX[ix], YY[iy])
            m2 = np.empty_like(M)
            m2[np.ix_(ix, iy)] = M
            m2 = m2.T if turn else m2  # now [a, b]
            m2 = m2 if a < b else m2.T
            dz = g[k] if sg > 0 else Z - g[k]
            sh3 = [1, 1, 1]
            sh3[k] = -1
            cutv = dz.reshape(sh3) < np.expand_dims(m2, k) - 1e-6
            done |= cutv
            bad += er + fastmoves.faults(text, tl) + too_deep(text)
            gone = (cutv & core).sum()
            if gone:
                at_ = np.argwhere(cutv & core) * h
                bad.append(
                    f'cuts into the part, {gone * h ** 3:.1f} mm3 from {kk} between {at_.min(0).round(1).tolist()} and {at_.max(0).round(1).tolist()}'
                )
            out.append((f'{key}_o_{kk[0]}{"p" if sg > 0 else "n"}.nc', text, 'outline', round(sec / 60, 1)))
        thin = np.zeros_like(vox)
        for ax in range(3):
            thin |= np.roll(e, 1, ax)[1:-1, 1:-1, 1:-1] | np.roll(e, -1, ax)[1:-1, 1:-1, 1:-1]
        over = ~vox & ~done
        near = over & thin
        over &= ~(near & ~grown(over & ~thin))
        lf = over.sum() * h**3
        hand = rest(s, over, h, L3) if lf > 3 else []
        note += hand
        mins += 4 * len(hand)  # assumed: 4 minutes for each place on the hand mill or with the file
        by = C.defaultdict(list)
        [by[q['axis'], q['into']].append(q) for q in rows]
        B = (
            [dict(centre=[c0 + w / 2 - o_ for c0, w, o_ in zip(q[0], q[1], o)], size=q[1]) for q in boxes]
            if boxes
            else []
        )
        got = 0
        for kk, v in sorted(by.items()):
            text, sec, nt, cnt = P.side(v, [0, 0, 0], L3, kk, T, key.upper()[:60], B, 'EN AW' if not steel else 'S275J')
            note += nt
            tl = {n_: (q[0], q[1]) for q, n_ in T.t.items()}
            if text:
                bad += P.compare(key, kk, ' TURNED' in text[:300], text, tl, [0, 0, 0], L3, v)
                mins += sec / 60
                got += len(v)
                out.append((f'{key}_h_{kk[0]}{"p" if kk[1] > 0 else "n"}.nc', text, 'holes', round(sec / 60, 1)))
        return dict(
            key=key,
            block='x'.join(f(round(v, 2)) for v in L3),
            sides=len(sides),
            holes=got,
            minutes=round(mins, 1),
            remove=round(allv),
            left=round(lf, 1),
            hidden=round(hidden, 1),
            grid=h,
            note='; '.join(sorted(set(note))),
            bad=bad,
            files=out,
            tools={n_: q for q, n_ in T.t.items()},
        )
    except Exception as x:
        import traceback

        return dict(
            key=key,
            bad=[f'{type(x).__name__}: {x} ' + traceback.format_exc()[-220:].replace(chr(10), ' ')],
            files=[],
            tools={},
            note='',
            left=0,
            remove=0,
            block='',
            sides=0,
            holes=0,
            minutes=0,
            hidden=0,
            grid=0,
        )


def cached(job):
    """The same solid gives the same programs: results are kept outside the project by the content of the part and of these scripts."""
    import hashlib

    src = job[1]
    body = (
        re.sub(r"FILE_NAME\(.*?\);", '', (H / src).read_text(encoding='utf-8', errors='replace'), flags=re.S)
        if isinstance(src, str) and (H / src).exists()
        else json.dumps(src)
    )
    k = hashlib.sha256(
        '|'.join(
            [
                job[0],
                body,
                job[2],
                str(job[3]),
                json.dumps(job[4]),
                *(
                    (H / 'src' / f).read_text(encoding='utf-8')
                    for f in ('outlines.py', 'programs.py', 'drawsolid.py', 'fastmoves.py')
                ),
            ]
        ).encode()
    ).hexdigest()[:32]
    f_ = pathlib.Path(tempfile.gettempdir()) / 'assembler_outline_cache' / k
    if f_.exists():
        return pickle.loads(f_.read_bytes())
    r = one(job)
    f_.parent.mkdir(exist_ok=True)
    f_.write_bytes(pickle.dumps(r))
    return r


def jobs():
    A = {r['no']: r for r in rd(H / 'Stages/adapters.csv') if r['no']}
    sh = json.load(open(H / 'Stages/shapes.json'))
    ONE = bodies.blocks()
    ap = lambda q: [[*q[:3]], [b - a for a, b in zip(q[:3], q[3:])]]
    J = []
    for p in sorted((H / 'Stages').glob('J*.step')):
        n = p.stem.split('_')[0]
        J.append(
            (
                p.stem,
                f'Stages/{p.name}',
                'S275J' if A[n]['material'] == 'steel' else 'EN AW',
                None,
                [ap(q) for w in ONE.get(n, [n]) for q in sh[w]['add']]
                + [ap(sh[w]['body']) for w in ONE.get(n, [n]) if sh[w].get('body')],
            )
        )
    for r in rd(H / 'Stages/stageparts.csv'):
        if r['role'] not in SKIP:
            m = re.search(r'pocket ([\d.]+) H6 x ([\d.]+) mm.*0\.05 mm less deep', r['note'])
            J.append(
                (
                    r['name'],
                    f"Stages/made/{r['name']}.step",
                    'S275J' if 'steel' in r['note'][:14] else 'EN AW',
                    (float(m[1]), float(m[2]), round(float(m[2]) - 0.05, 2)) if m else None,
                    [],
                )
            )
    for d in (
        'Slides/slides',
        'Slides/own',
        'Units/units',
        'Units/feeds',
    ):  # drawn in this version. Sheet up to 4 mm is cut by laser from its file, printed parts have no program
        for r in rd(H / f'{d}.csv'):
            g = r['material']
            mm = re.search(r'(\d+(?:\.\d+)?) mm', g)
            thin = 'EN AW' not in g and min(float(v) for v in r['size'].split('x')) <= 4.0
            q = d.split('/')[0] + '/' + r['name'] + '.step'
            if (H / q).exists() and not thin and re.match('EN AW|steel|tool steel|POM|stainless|S2|C45', g):
                J.append((r['name'], q, 'EN AW' if g[:2] == 'EN' else 'POM' if g[:3] == 'POM' else 'S275J', 'new', []))
    for r in rd(H / 'Holders/holders.csv'):
        for q in (
            (H / 'Holders').glob(r['no'] + '_*.step') if 'milled' in r['material'] or 'steel' in r['material'] else ()
        ):
            J.append((q.stem, f'Holders/{q.name}', 'S275J' if 'steel' in r['material'] else 'EN AW', 'new', []))
    W = {(x['machine'], x['part']) for x in rd(H / 'data/welds.csv')}
    for m, r, lo, hi, hs, b in P.items():
        if (
            len(b) > 1
            and (m, r['no']) not in W
            and 'piece of' not in r['name']
            and r['grade'][:2] in ('EN', 'al', 'S2', 'C4', 'PO')
        ):
            J.append(
                (
                    f"{m}_{r['no']}",
                    [([q['centre'][k] - q['size'][k] / 2 for k in range(3)], list(q['size'])) for q in b],
                    r['grade'],
                    None,
                    [],
                )
            )
    return J


def other(s):
    """Why a solid gets no milling program ('' if it does), and the one axis it must be cut along when its outline has slanted edges."""
    bb = s.BoundBox
    L = [bb.XLength, bb.YLength, bb.ZLength]
    ax = {0, 1, 2}
    for q in s.Faces:
        t = type(q.Surface).__name__
        if t not in ('Plane', 'Cylinder', 'Cone'):
            return 'curved face', None
        n = q.Surface.Axis
        u = (abs(n.x), abs(n.y), abs(n.z))
        k = u.index(max(u))
        if t == 'Plane' and max(u) < 0.9999:
            ax &= {i for i in range(3) if u[i] < 1e-4}
        if t == 'Cylinder':
            if max(u) < 0.9999:
                return 'slanted bore', None
            if (
                q.Orientation == 'Forward'
                and abs(2 * q.Surface.Radius - max(L[i] for i in range(3) if i != k)) < 0.05
                and q.ParameterRange[1] - q.ParameterRange[0] > 6.2
            ):
                return 'turned', None
            if q.Orientation == 'Forward':
                ax &= {k}
    return (
        ('', None)
        if len(ax) == 3
        else ('', min(ax, key=lambda i: L[i])) if ax else ('slanted faces along two axes', None)
    )


def main():
    import multiprocessing as mp

    t0 = time.time()
    J = jobs()
    own = sys.argv[1 : sys.argv.index('--queue')] if '--queue' in sys.argv else sys.argv[1:]
    only = [a for a in own if not a.startswith('-') and not a.endswith('.py')]
    if only:
        J = [j for j in J if any(o in j[0] for o in only)]
    R = [one(j) for j in J] if len(J) < 4 else None
    if R is None:
        i = next((int(a[2:].split('/')[0]) for a in sys.argv if a.startswith('-p')), None)
        if (
            i is not None
        ):  # each worker takes the next free part, the heavy ones first, so all end at about the same time
            tk = pathlib.Path(sys.argv[-1])
            got = []

            def size(j):
                try:
                    return (
                        (H / j[1]).stat().st_size if isinstance(j[1], str) else 1e9 * max(math.prod(q[1]) for q in j[1])
                    )
                except OSError:
                    return 0

            for q, j in enumerate(sorted(J, key=size, reverse=True)):
                try:
                    os.close(os.open(tk / str(q), os.O_CREAT | os.O_EXCL))
                except FileExistsError:
                    continue
                t1 = time.time()
                r = cached(j)
                r['sec'] = round(time.time() - t1, 1)
                got.append(r)
            json.dump(got, open(H / f'Outlines_{i}.json', 'w'))
            return 0
        import subprocess

        exe = pathlib.Path(sys.executable)
        exe = (
            exe
            if exe.name.lower().startswith('python')
            else pathlib.Path(
                __import__('os').environ.get('FREECAD_PYTHON', r'C:/Program Files/FreeCAD 26.3/bin/python.exe')
            )
        )
        n = int(os.environ.get('WORKERS', 14))  # each takes up to 2 GB
        tk = tempfile.mkdtemp()
        pr = [
            subprocess.Popen([str(exe), '-B', '-W', 'ignore', __file__, f'-p{i}/{n}', *only, '--queue', tk])
            for i in range(n)
        ]
        [q.wait() for q in pr]
        R = []
        for i in range(n):
            q = H / f'Outlines_{i}.json'
            R += json.load(open(q))
            q.unlink()
    if OUT.exists() and not only:
        shutil.rmtree(OUT)
    OUT.mkdir(exist_ok=True)
    old = {(r['kind'], float(r['dia_mm']), r['length']): int(r['T']) for r in rd(H / 'Programs/tools.csv')}
    new = dict(old)
    I = []
    for r in sorted(R, key=lambda q: q['key']):
        mp_ = {
            int(a): new.setdefault((k[0], float(k[1]), str(k[2]) or ('normal' if False else '')), len(new) + 1)
            for a, k in r['tools'].items()
        }
        for n, text, kind, mi in r['files']:
            (OUT / n).write_text(
                (
                    re.sub(r'\b([TH])(\d+)\b', lambda q: q[1] + str(mp_[int(q[2])]), text)
                    if kind == 'outline'
                    else re.sub(r'(\(T|^T|H)(\d+)(?= )', lambda q: q[1] + str(mp_[int(q[2])]), text, flags=re.M)
                ),
                encoding='ascii',
                errors='replace',
                newline='\n',
            )
        I.append(
            {k: r[k] for k in ('key', 'block', 'sides', 'holes', 'minutes', 'remove', 'left', 'hidden', 'note')}
            | dict(programs=' '.join(q[0] for q in r['files']), fault='; '.join(r['bad'])[:300])
        )
    for r in I:  # metal that stays and nobody is told about
        if r['left'] > max(3, 0.03 * r['remove']) and 'by hand' not in r['note'] and r['programs']:
            r['fault'] = (r['fault'] + '; ' if r['fault'] else '') + f"{r['left']} mm3 left and no instruction"
    with open(OUT / 'index.csv', 'w', newline='', encoding='utf-8') as F:
        w = csv.DictWriter(F, I[0], lineterminator='\n')
        w.writeheader()
        w.writerows(I)
    with open(OUT / 'tools.csv', 'w', newline='') as F:
        w = csv.writer(F, lineterminator='\n')
        w.writerow(['T', 'kind', 'dia_mm', 'length'])
        w.writerows((t, *k) for k, t in new.items())
    slow = sorted(R, key=lambda q: -q.get('sec', 0))[:6]
    print('slowest', [(q['key'][:30], q.get('sec')) for q in slow], round(time.time() - t0), 's') if not only else None
    bad = [r for r in I if r['fault']]
    big = [r for r in I if r['left'] > max(3, 0.03 * r['remove'])]
    print(
        f"outlines: parts {len(I)} | programs {sum(len(r['programs'].split()) for r in I)} | {sum(r['minutes'] for r in I) / 60:.0f} h for one of each | sides {dict(sorted(C.Counter(r['sides'] for r in I).items()))} | wrong {len(bad)} | with material left {len(big)} | {time.time() - t0:.0f} s"
    )
    [print('  ', r['key'][:50], r['fault'][:230]) for r in bad[:8]]
    [
        print('   left', r['key'][:50], r['block'], r['left'], 'of', r['remove'], 'hidden', r['hidden'], r['note'][:80])
        for r in sorted(big, key=lambda q: -q['left'])[:8]
    ]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
