"""Makes everything that the board house and the machines need for the board D4, and checks it.

python make.py pours the copper, checks the board, writes D4/made, D4/field.csv and the picture D4/board.png. About a
minute
python make.py route searches all tracks and keeps them in D4/tracks.json. Minutes with the package numba, hours without
it
python make.py keep    keeps the tracks for a circuit that has changed a little. The checks say whether they still fit
"""

import csv
import functools
import hashlib
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import shapely
import shapely.geometry as G
from shapely.ops import unary_union as join
from shapely.strtree import STRtree

HERE = Path(__file__).parent
HOME = HERE / '../D4'
OUT = HOME / 'made'
sys.path.insert(0, str(HOME))
import circuit as C  # noqa: E402

RULE, W, D = C.RULE, C.W, C.D
TOP, GROUND, INNER, BOTTOM = 0, 1, 2, 3
HOLE, RING = C.VIA
FILL_GAP = 0.25  # mm: poured 0 V to other copper that stays below 15 V
THICK = (0.035, 0.0175, 0.0175, 0.035)  # mm: copper of the four layers

# machine, load, lanes. The tape width of each kind stands in parts.csv
# N21 has one lane for tape of 12 mm, two for 16, two for 24 and one for 44, and four channels for loose parts
LANES = {'LAN': 'L1', 'LDO': 'L1', 'COIL': 'L2', 'CAN': 'L4', 'PLUG': 'L6', 'MCU': 'P1', 'ESC': 'P2'}
LOADS = {
    ('N08', 1): (('R10K', 'C100N', 'R1K', 'R33', 'R50'), ('FET', 'DRV', 'SS')),
    ('N08', 2): (('DS', 'R100K', 'R5K1', 'C18P', 'C470P'), ('BUCK', 'RX', 'AMP')),
    ('N08', 3): (('LED', 'NTC', 'BEAD', 'PNP', 'NPN'), ('TVS58', 'TVS28', 'FUSE')),
    ('N08', 4): (('NMOS', 'XTAL', 'SHUNT', 'C1U', 'C10U'), ('ROM', 'PTC')),
    ('N21', 1): (('LAN', 'COIL', 'CAN', 'PLUG'), ('MCU', 'ESC')),
    ('N21', 2): (('LDO',), ()),
}


def key():
    b = C.board()
    text = repr((b.parts, b.fixed, b.pours, b.field, C.HOLES, C.LAND, sorted(C.WIDTH.items()))) + (
        HERE / 'route.py'
    ).read_text(encoding='utf-8')
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def pack(paths):
    """One line for each net, so that a change stays readable. A net has pieces, a piece has tracks and holes."""
    rows = [f'  {json.dumps(n)}: {json.dumps(t, separators=(",", ":"))}' for n, t in sorted(paths.items()) if t]
    return '{"key": "' + key() + '", "paths": {\n' + ',\n'.join(rows) + '\n}}\n'


def flat(paths):
    return {n: [i for p in t for i in p] for n, t in paths.items() if t}


def poly(s):
    if s[0] == 'r':
        return G.box(s[1] - s[3], s[2] - s[4], s[1] + s[3], s[2] + s[4])
    if s[0] == 'p':
        return G.Polygon(s[1])
    if tuple(s[1:3]) == tuple(s[3:5]):
        return G.Point(s[1], s[2]).buffer(s[5], 8)
    return G.LineString([s[1:3], s[3:5]]).buffer(s[5], 12 if s[5] > 0.4 else 6)


def polys(shapes):
    """The same for many shapes at once, which is faster."""
    out = np.empty(len(shapes), object)
    round_ = {}
    for i, h in enumerate(shapes):
        if h[0] == 's':
            dot = tuple(h[1:3]) == tuple(h[3:5])
            round_.setdefault((dot, 8 if dot else 12 if h[5] > 0.4 else 6), []).append(i)
        else:
            out[i] = poly(h)
    for (dot, fine), ids in round_.items():
        ends = np.array([shapes[i][1:5] for i in ids], float)
        lines = shapely.points(ends[:, :2]) if dot else shapely.linestrings(ends.reshape(-1, 2, 2))
        out[ids] = shapely.buffer(lines, [shapes[i][5] for i in ids], quad_segs=fine)
    return list(out)


def grown(shapes, by, fine=4):
    """Everything of a list, each made larger, as one area."""
    return shapely.union_all(shapely.buffer(np.array(shapes, object), by, quad_segs=fine)) if len(
        shapes
    ) else G.Polygon()


@functools.lru_cache(maxsize=None)
def distance(a, c):
    return C.distance(a, c)


def pieces(g):
    return [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and not p.is_empty]


def tiles(g, size=6.0):
    """A large area in small pieces, so that the distance to it is found fast."""
    x0, y0, x1, y1 = g.bounds
    if len(g.exterior.coords) + sum(len(r.coords) for r in g.interiors) < 60 or max(x1 - x0, y1 - y0) < size:
        return [g]
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    halves = (G.box(x0, y0, x, y1), G.box(x, y0, x1, y1)) if x1 - x0 > y1 - y0 else (
        G.box(x0, y0, x1, y), G.box(x0, y, x1, y1)
    )
    return [t for h in halves for p in pieces(g.intersection(h)) for t in tiles(p, size)]


def close(shapes, reach, wanted):
    """Pairs a > b of shapes that are closer than reach. wanted says which pairs are worth a look."""
    shapes = np.array(shapes, object)
    x0, y0, x1, y1 = shapely.bounds(shapes).T
    boxes = shapely.box(x0 - reach, y0 - reach, x1 + reach, y1 + reach)
    a, b = STRtree(boxes).query(boxes)
    some = (a > b) & wanted(a, b)
    a, b = a[some], b[some]
    shapely.prepare(shapes)
    near = shapely.dwithin(shapes[a], shapes[b], reach)
    return a[near], b[near]


class Tree:
    def __init__(s, n):
        s.up = list(range(n))

    def top(s, i):
        while s.up[i] != i:
            s.up[i] = s.up[s.up[i]]
            i = s.up[i]
        return i

    def tie(s, a, b):
        s.up[s.top(a)] = s.top(b)


class Copper:
    def __init__(s, tracks):
        s.board = b = C.board()
        s.pads = b.pads()
        s.cut = {}  # large areas in small pieces
        s.items = [
            (p[2] or f'{p[0]}.{p[1]}', p[3], g, f'{p[0]}.{p[1]}') for p, g in zip(s.pads, polys([p[4] for p in s.pads]))
        ]
        s.draw = [(n, tuple(ls), sh) for n, ls, sh in b.fixed] + [
            (n, tuple(ls), tuple(sh)) for n, t in tracks.items() for ls, sh in t
        ]
        s.items += [(n, ls, g, '') for (n, ls, _), g in zip(s.draw, polys([d[2] for d in s.draw]))]
        s.vias = [(sh[1], sh[2], n) for n, ls, sh in s.draw if len(ls) > 1]
        s.grown = {}
        s.pour()

    def tiles(s, g):
        if id(g) not in s.cut:
            s.cut[id(g)] = (g, tiles(g))  # keeps the area, so that its number stays its own
        return s.cut[id(g)][1]

    def around(s, net, q, extra=0.0, area=None):
        """All copper of other nets on a layer, each with the distance it needs."""
        out = {}
        for i, (n, ls, sh, _) in enumerate(s.items):
            if q in ls and n != net:
                out.setdefault(round(max(distance(net, n), extra) + 0.005, 4), []).append(i)
        shapes = []
        for d, ids in out.items():
            if d not in s.grown:
                s.grown[d] = shapely.buffer(np.array([i[2] for i in s.items]), d, quad_segs=6)
            some = s.grown[d][ids]
            shapes.append(some if area is None else some[shapely.intersects(some, shapely.box(*area.bounds))])
        return shapely.union_all(np.concatenate(shapes)) if shapes else G.Polygon()

    def pour(s):
        rim = G.box(-W / 2, -D / 2, W / 2, D / 2).buffer(-RULE['edge.copper'] - 0.01, join_style=2)
        rim = rim.difference(join([G.Point(h).buffer(C.HOLE[1] / 2 + 0.05, 32) for h in C.HOLES]))
        s.fill = []  # (net, layer, polygon)
        inner = []
        for net, pts in s.board.pours:
            inner.append((net, G.Polygon(pts).intersection(rim)))
        for i, (net, g) in enumerate(inner):
            for j, (other, h) in enumerate(inner):
                if other != net and j < i:
                    g = g.difference(h.buffer(C.distance(net, other), join_style=2))
            g = g.difference(s.around(net, INNER, 0.0, g)).buffer(-0.1, 3).buffer(0.1, 3)
            s.fill += [(net, INNER, p) for p in pieces(g) if p.area > 0.8]
        through = [(sh, distance('GND', n)) for n, ls, sh, _ in s.items if len(ls) > 1 and n != 'GND']
        plane = rim.difference(grown([t[0] for t in through], [t[1] + 0.005 for t in through], 8))
        marks = join([G.Point(m).buffer(1.52, 32) for m in C.MARKS])
        s.fill += [('GND', GROUND, p) for p in pieces(plane) if p.area > 0.8]
        own = grown([sh for n, ls, sh, ref in s.items if n == 'GND' and ref], FILL_GAP)
        for q in (TOP, BOTTOM):
            g = rim.difference(s.around('GND', q, FILL_GAP))
            if q == TOP:  # pads of 0 V hang on their own track, so that both ends of a part melt at the same time
                g = g.difference(marks).difference(own)
            g = g.buffer(-0.13, 3).buffer(0.13, 3)
            s.fill += [('GND', q, p) for p in pieces(g) if p.area > 2.0]
        # holes that tie the poured 0 V to the plane, about 6 mm apart
        s.ties = []
        free = {
            q: join([p for n, l, p in s.fill if n == 'GND' and l == q]).buffer(-RING / 2 - 0.05) for q in (TOP, BOTTOM)
        }
        inside = [(sh, distance('GND', n)) for n, ls, sh, _ in s.items if INNER in ls and n != 'GND']
        block = grown([t[0] for t in inside], [t[1] + RING / 2 + 0.02 for t in inside])
        block = block.union(grown(list(shapely.points([v[:2] for v in s.vias])), 0.6, 16))
        block = block.union(
            join([p.buffer(0) for n, l, p in s.fill if l == INNER and n != 'GND' and n[:2] in ('NX', 'VB')])
        )
        near = []
        gx, gy = np.meshgrid(np.arange(-160, 161) * 0.5, np.arange(-120, 121) * 0.5, indexing='ij')
        gap = np.full(gx.shape, 1e9)

        def spots(area, reach, need):
            a = area.difference(block)
            have = 0
            for piece in pieces(a):
                shapely.prepare(piece)
                x0, y0, x1, y1 = piece.bounds
                part = (
                    slice(math.ceil(x0 / 0.5) + 160, math.floor(x1 / 0.5) + 161),
                    slice(math.ceil(y0 / 0.5) + 120, math.floor(y1 / 0.5) + 121),
                )
                xs, ys = gx[part], gy[part]
                fits = (gap[part] > reach) & shapely.contains_xy(piece, xs, ys) if xs.size else np.zeros(xs.shape, bool)
                for x, y in zip(xs[fits], ys[fits]):
                    if gap[round(x * 2) + 160, round(y * 2) + 120] > reach:
                        near.append((float(x), float(y)))
                        np.minimum(gap, np.hypot(gx - x, gy - y), out=gap)
                        have += 1
                        if need and have >= need:
                            return

        for q in (TOP, BOTTOM):
            for p in [p for n, l, p in s.fill if n == 'GND' and l == q]:
                if not near or not shapely.contains_xy(p, np.array(near)).any():
                    spots(p.buffer(-RING / 2 - 0.05).intersection(free[q]), 1.0, 2)
            spots(free[q], 7.0, 0)
        s.ties = near
        # the ties need their own space in the poured inner areas and on the other side
        dots = shapely.points(np.array(near).reshape(-1, 2))
        moat = {
            d: grown(list(dots), RING / 2 + d + 0.005, 16)
            for d in {distance('GND', f[0]) for f in s.fill if f[0] != 'GND'}
        }
        fill = []
        for n, q, p in s.fill:
            if n != 'GND':
                fill += [(n, q, g) for g in pieces(p.difference(moat[distance('GND', n)])) if g.area > 0.8]
            else:
                fill.append((n, q, p))
        touch = set()  # a tie may not touch other copper anywhere
        for d in {distance('GND', i[0]) for i in s.items if i[0] != 'GND'}:
            other = [i[2] for i in s.items if i[0] != 'GND' and distance('GND', i[0]) == d]
            touch |= set(STRtree(other).query(dots, predicate='dwithin', distance=RING / 2 + d - 1e-6)[0].tolist())
        good = [t for i, t in enumerate(near) if i not in touch]
        s.ties, s.fill = good, fill
        # islands that hang on nothing go
        s.graph()
        root = s.main.get('GND')
        some = {s.tree.top(i) for i, n in enumerate(s.nodes) if n[3]}  # pieces with a pad
        s.fill = [
            f for i, f in enumerate(s.fill) if s.tree.top(i) in some and not (f[0] == 'GND' and s.tree.top(i) != root)
        ]
        held = np.zeros(len(s.ties), bool)
        for n, q, p in s.fill:
            if n == 'GND' and q in (TOP, BOTTOM) and s.ties:
                held |= shapely.contains_xy(p, np.array(s.ties))
        s.ties = [t for t, h in zip(s.ties, held) if h]
        s.graph()

    def graph(s):
        """Which copper hangs together. Every net has to be one piece."""
        nodes = [(n, (q,), p, '') for n, q, p in s.fill] + s.items + [
            ('GND', (0, 1, 2, 3), G.Point(t).buffer(RING / 2), '') for t in s.ties
        ]
        s.nodes, s.tree, by = nodes, Tree(len(nodes)), {}
        for i, n in enumerate(nodes):
            by.setdefault(n[0], []).append(i)
        cut = [(i, t) for i, n in enumerate(nodes) for t in (s.tiles(n[2]) if i < len(s.fill) else (n[2],))]
        at = np.array([i for i, _ in cut])
        names = {n: k for k, n in enumerate(by)}
        net = np.array([names[n[0]] for n in nodes])[at]
        layers = np.array([sum(1 << q for q in n[1]) for n in nodes])[at]
        same = lambda a, b: (net[a] == net[b]) & (layers[a] & layers[b] != 0) & (at[a] != at[b])  # noqa: E731
        for a, b in zip(*close([t for _, t in cut], 1e-4, same)):
            s.tree.tie(int(at[a]), int(at[b]))
        s.main, s.lost = {}, []
        for net, ids in by.items():
            size = {}
            for i in ids:
                size[s.tree.top(i)] = size.get(s.tree.top(i), 0) + (
                    1e6 if nodes[i][1] == (GROUND,) else nodes[i][2].area
                )
            s.main[net] = max(size, key=size.get)
            for i in ids:
                if s.tree.top(i) != s.main[net]:
                    _, layers, g, ref = nodes[i]
                    place = f'copper on layer {layers[0] + 1} at {g.centroid.x:.1f} {g.centroid.y:.1f}'
                    s.lost.append((net, ref or place))


# --- checks -------------------------------------------------------------------------------------------------------


def body(part):
    """Outline of a part with its pads."""
    _, kind, x, y, turn, _ = part
    pads, w, h, high = C.LAND[C.KIND[kind][0]]
    xs = [p[1] - p[3] / 2 for p in pads] + [p[1] + p[3] / 2 for p in pads] + [-w / 2, w / 2]
    ys = [p[2] - p[4] / 2 for p in pads] + [p[2] + p[4] / 2 for p in pads] + [-h / 2, h / 2]
    pts = [
        C.turned(u, v, turn)
        for u, v in ((min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys)))
    ]
    return G.Polygon([(x + u, y + v) for u, v in pts])


class Sheet:
    """Conductors between the squares of four layers: gx and gy along a layer, gz through the holes from layer a to
    layer b."""

    def __init__(s, gx, gy, gz):
        s.gx, s.gy, s.gz = gx, gy, gz
        d = np.zeros((4, gx.shape[1] + 1, gx.shape[2]))
        d[:, 1:] += gx
        d[:, :-1] += gx
        d[:, :, 1:] += gy
        d[:, :, :-1] += gy
        for (a, b), g in gz.items():
            d[a] += g
            d[b] += g
        s.inv = np.where(d > 0, 1.0 / np.maximum(d, 1e-12), 0.0)
        s.rough = s.coarse() if max(d.shape) > 4 else None

    def times(s, v):
        out = np.zeros(v.shape)
        i = s.gx * (v[:, 1:] - v[:, :-1])
        out[:, 1:] += i
        out[:, :-1] -= i
        i = s.gy * (v[:, :, 1:] - v[:, :, :-1])
        out[:, :, 1:] += i
        out[:, :, :-1] -= i
        for (a, b), g in s.gz.items():
            i = g * (v[a] - v[b])
            out[a] += i
            out[b] -= i
        return out

    def coarse(s):
        """The same with squares of twice the size: conductors side by side add up."""
        gx, gy = s.gx[:, 1::2], s.gy[:, :, 1::2]
        return Sheet(halve(gx, 2), halve(gy, 1), {k: halve(halve(g[None], 1), 2)[0] for k, g in s.gz.items()})

    def guess(s, r):
        """One round of multigrid: smooth, solve roughly on the coarser sheet, smooth again."""
        if s.rough is None:
            v = np.zeros(r.shape)
            for _ in range(30):
                v += 0.7 * s.inv * (r - s.times(v))
            return v
        v = 0.7 * s.inv * r
        v += 0.7 * s.inv * (r - s.times(v))
        rest = halve(halve(r - s.times(v), 1), 2)
        up = np.repeat(np.repeat(s.rough.guess(rest), 2, axis=1), 2, axis=2)[:, : r.shape[1], : r.shape[2]]
        v += np.where(s.inv > 0, up, 0.0)
        v += 0.7 * s.inv * (r - s.times(v))
        return v + 0.7 * s.inv * (r - s.times(v))


def halve(a, axis):
    """Adds neighbours along an axis in pairs."""
    n = a.shape[axis]
    return np.add.reduceat(a, np.arange(0, n, 2), axis=axis) if n else a


def solve(sheet, push):
    """Voltages when the currents push go in: conjugate gradients, helped by multigrid. The rest is what does not add
    up, as a share."""
    v, r = np.zeros(push.shape), np.where(sheet.inv > 0, push, 0.0)
    z = sheet.guess(r)
    d, rz = z.copy(), float((r * z).sum())
    for _ in range(400):
        ad = sheet.times(d)
        k = rz / float((d * ad).sum())
        v += k * d
        r -= k * ad
        if np.abs(r).sum() < 1e-4 * np.abs(push).sum():
            break
        z = sheet.guess(r)
        new = float((r * z).sum())
        d, rz = z + new / rz * d, new
    return v, float(np.abs(r).sum() / np.abs(push).sum())


def flow(cu, net, amps):
    """Current through the copper of a net: amps goes in at pins, sum 0. Every layer is a sheet of squares of 0.25 mm,
    holes join them.

    Gives the loss in W, the largest drop in V, and the worst place: the current through a strip of 1 mm against what
    IPC-2221B lets a
    strip of 1 mm carry for 20 K, on that layer.
    """
    shapes = [
        [sh for n, ls, sh, _ in cu.items if n == net and q in ls] + [p for n, l, p in cu.fill if n == net and l == q]
        for q in range(4)
    ]
    whole = [join(s) if s else G.Polygon() for s in shapes]
    x0, y0, x1, y1 = join(whole).bounds
    h = 0.25
    gx, gy = np.meshgrid(np.arange(x0 + h / 2, x1, h), np.arange(y0 + h / 2, y1, h), indexing='ij')
    for w in whole:
        shapely.prepare(w)
    on = np.array([shapely.contains_xy(w, gx, gy) for w in whole])
    rho = 1.72e-5 * 1.2  # ohm mm at 70 C
    sheet = np.array([t / rho for t in THICK])  # conductance of a square
    at = lambda x, y: (min(int((x - x0) / h), gx.shape[0] - 1), min(int((y - y0) / h), gx.shape[1] - 1))  # noqa: E731
    ties = np.zeros(gx.shape)
    for x, y, n in cu.vias:
        if n == net:
            ties[at(x, y)] = 0.0255 / rho / 0.5  # wall of a hole of 0.3 mm with 25 um, 0.5 mm from layer to layer
    push = np.zeros(on.shape)
    for ref, a in amps.items():
        for n, ls, sh, r in cu.items:
            if r == ref:
                spots = np.array(
                    [shapely.contains_xy(sh, gx, gy) & on[q] if q in ls else np.zeros(gx.shape, bool) for q in range(4)]
                )
                push += spots * (a / max(1, spots.sum()))
    gxs = np.where(on[:, 1:] & on[:, :-1], sheet[:, None, None], 0.0)
    gys = np.where(on[:, :, 1:] & on[:, :, :-1], sheet[:, None, None], 0.0)
    holes = {}
    for a in range(3):  # a hole goes past a layer without copper of this net
        for b in range(a + 1, 4):
            k = np.where(on[a] & on[b] & ~on[a + 1 : b].any(axis=0), ties / (b - a), 0.0)
            if k.any():
                holes[a, b] = k
    v, rest = solve(Sheet(gxs, gys, holes), push)
    worst, place = 0.0, ''
    for q in range(4):
        ix, iy = np.zeros(gx.shape), np.zeros(gx.shape)
        ix[1:] = gxs[q] * (v[q][1:] - v[q][:-1])
        iy[:, 1:] = gys[q] * (v[q][:, 1:] - v[q][:, :-1])
        soft = []
        for i in (ix, iy):  # mean over 1 mm x 1 mm, in A for each mm of width
            m = np.zeros(i.shape)
            for a in range(-2, 2):
                for b in range(-2, 2):
                    m += np.roll(np.roll(i, a, 0), b, 1) / 16 / h
            soft.append(m)
        k = np.hypot(*soft) / strip(q)
        j = np.unravel_index(np.argmax(k), k.shape)
        if k[j] > worst:
            worst, place = float(k[j]), f'layer {q + 1} at {gx[j]:.1f} {gy[j]:.1f}'
    used = push != 0
    return float((v * push).sum()), float(v[used].max() - v[used].min()), worst, place, rest


def strip(layer, rise=20.0):
    """IPC-2221B: the current that warms a strip of 1 mm by 20 K, I = k dT^0.44 A^0.725 with A in square mil, k 0.048
    outside and 0.024 inside."""
    k = 0.048 if layer in (TOP, BOTTOM) else 0.024
    return k * rise**0.44 * (THICK[layer] / 0.0254**2) ** 0.725


def currents(board):
    """Cases of steady current: (net, {pin: A}). 4 A in the windings, 6 A from the supply, 2.4 A for the braking
    resistor."""
    kinds = {p[0]: p[1] for p in board.parts}
    place = {p[0]: p[2] for p in board.parts}
    pins = {}
    for ref, pin, net, _, _ in board.pads():
        if ref in kinds:
            pins.setdefault(net, []).append((kinds[ref], ref, pin))

    def get(net, kind, only=''):
        return [f'{r}.{p}' for k, r, p in pins[net] if k == kind and (not only or p in only)]

    def case(net, into, back, amp):
        return (net, {**{p: amp / len(into) for p in into}, **{p: -amp / len(back) for p in back}})

    out = [
        case('48IN', get('48IN', 'PLUG'), get('48IN', 'FUSE'), 6.0),
        case('48V', get('48V', 'FUSE'), get('48V', 'SHUNT'), 6.0),
        case('CLAMP', get('CLAMP', 'PLUG'), get('CLAMP', 'FET', '5'), 2.4),
    ]
    for k in (1, 2, 3, 4):
        out.append(case(f'VM{k}', get(f'VM{k}', 'SHUNT'), get(f'VM{k}', 'FET'), 2.0))
        # the current of a winding goes round through the lower transistors for most of the time: out of the shunt of
        # one leg, into the other leg
        low, shunts = get(f'NX{k}', 'FET', '2'), get(f'NX{k}', 'SHUNT')
        legs = [r for r in shunts if place[r.split('.')[0]] < 60.0]
        last = [r for r in shunts if r not in legs]
        out.append((f'NX{k}', {legs[0]: 4.0, low[0]: -2.0, last[0]: -2.0}))
        for leg in C.LEGS:
            net = f'PH{k}{leg}'
            out.append(case(net, get(net, 'PLUG'), get(net, 'FET', '25'), 4.0))
            if f'S{k}{leg}' in pins:
                out.append(case(f'S{k}{leg}', get(f'S{k}{leg}', 'SHUNT'), get(f'S{k}{leg}', 'FET', '2'), 4.0))
    return out


# kind of check: what it wants
CHECKS = {
    'pieces': 'every net is one connected piece, on copper drawn from the same shapes as the files',
    'gaps': f'{RULE["gap.copper"]} mm between nets, {RULE["gap.48V"]} mm to nets with 24 or 48 V',
    'edge': f'copper stays {RULE["edge.copper"]} mm from the edge',
    'marks': 'circle of 3 mm round each mark is free',
    'holes': '0.2 mm between two holes',
    'screws': f'circle of {C.HOLE[1]} mm round four screws M3 is free of copper on all layers and of parts',
    'field': '64 test pads at the places of rules.csv, pads 1 to 20 with the common use',
    'parts': 'no part stands on another, on the edge, on a mark or in the test field',
    'machines': 'N08 or N21 can place every part: size, height, tape width, number of lanes and loads',
    'copper': 'highest current density of the solved sheet, against a strip after IPC-2221B: at most 1.0',
}


def check(cu):
    """Returns the faults of each kind and the smallest distances."""
    bad = {k: [] for k in CHECKS}
    bad['pieces'] += [f'{n}: {what} hangs on nothing' for n, what in cu.lost]
    # distances
    least = {'15 V': 9.0, '48 V': 9.0}
    for q in range(4):
        things = [(n, sh, ref) for n, ls, sh, ref in cu.items if q in ls]
        things += [(n, t, 'fill') for n, l, p in cu.fill if l == q for t in cu.tiles(p)]
        things += [('GND', t, 'tie') for t in polys([('s', *t, *t, RING / 2) for t in cu.ties])]
        shapes = np.array([t[1] for t in things], object)
        names = {n: k for k, n in enumerate({t[0] for t in things})}
        net = np.array([names[t[0]] for t in things])
        i, j = close(shapes, 0.62, lambda a, b: net[a] != net[b])
        need = np.array([distance(things[a][0], things[b][0]) for a, b in zip(i, j)])
        d = shapely.distance(shapes[i], shapes[j])
        for name, some in (('48 V', need > 0.3), ('15 V', need < 0.3)):
            least[name] = min([least[name], *d[some]])
        for k in np.flatnonzero(d < need - 2e-3):
            (n, sh, ref), (m, g, at) = things[i[k]], things[j[k]]
            c = sh.intersection(g.buffer(need[k])).centroid
            bad['gaps'].append(
                f'layer {q + 1}: {n} {ref} to {m} {at} {d[k]:.3f} of {need[k]} mm at {c.x:.1f} {c.y:.1f}'
            )
        drawn = [t for t in things if t[2] != 'fill']
        x0, y0, x1, y1 = shapely.bounds(np.array([t[1] for t in drawn], object)).T
        out = np.min([x0 + W / 2, y0 + D / 2, W / 2 - x1, D / 2 - y1], axis=0) < RULE['edge.copper'] - 1e-6
        bad['edge'] += [f'layer {q + 1}: {t[0]} {t[2]} too close to the edge' for t, o in zip(drawn, out) if o]
        for m in C.MARKS if q == TOP else ():
            bad['marks'] += [
                f'{things[k][0]} {things[k][2]} in the free circle of the mark at {m}'
                for k in np.flatnonzero(shapely.distance(shapes, G.Point(m)) < 1.5 - 1e-3)
            ]
        for h in C.HOLES:
            bad['screws'] += [
                f'layer {q + 1}: {things[k][0]} under the screw at {h}'
                for k in np.flatnonzero(shapely.distance(shapes, G.Point(h)) < C.HOLE[1] / 2)
            ]
    # holes
    holes = sorted({(round(x, 4), round(y, 4)) for x, y, _ in cu.vias} | set(cu.ties))
    tree = STRtree([G.Point(h) for h in holes])
    for i, h in enumerate(holes):
        for j in tree.query(G.Point(h).buffer(HOLE + 0.2)):
            if j < i and math.dist(h, holes[j]) < HOLE + 0.2 - 1e-6:
                bad['holes'].append(f'holes at {h} and {holes[j]} are too close')
    # test field
    for n in range(1, 65):
        x, y = C.pad_place(n)
        k = (n - 1) % 32
        if (x, round(y, 4)) != (-73.27 if n < 33 else -70.73, round(-39.37 + 2.54 * k, 4)):
            bad['field'].append(f'test pad {n} is at the wrong place')
    fixed = {
        1: '48V',
        2: '48V',
        3: 'GND',
        4: 'GND',
        5: 'GND',
        6: 'GND',
        7: '24VE',
        8: '24VE',
        9: '24VS',
        10: '24VS',
        11: '12V',
        12: '5V',
        13: '3V3',
        14: 'NRST',
        15: 'SWDIO',
        16: 'SWCLK',
        19: 'TYPE',
    }
    bad['field'] += [
        f'test pad {n} carries {cu.board.field.get(n)}' for n in range(1, 20) if cu.board.field.get(n) != fixed.get(n)
    ]
    # parts: overlap, edge, field, marks
    shapes = [(p[0], p[1], body(p)) for p in cu.board.parts]
    tree = STRtree([s[2] for s in shapes])
    strip = G.box(-W / 2, -41.4, -69.0, 41.4)
    for i, (ref, kind, g) in enumerate(shapes):
        for j in tree.query(g):
            if j < i and g.intersection(shapes[j][2]).area > 1e-6:
                bad['parts'].append(f'{ref} stands on {shapes[j][0]}')
        x0, y0, x1, y1 = g.bounds
        rim = 0.0 if kind == 'PLUG' else RULE['edge.part']
        if min(x0 + W / 2, y0 + D / 2, W / 2 - x1, D / 2 - y1) < rim - 1e-6:
            bad['parts'].append(f'{ref} is too close to the edge')
        if g.intersects(strip) or any(g.distance(G.Point(m)) < 1.5 - 1e-6 for m in C.MARKS):
            bad['parts'].append(f'{ref} stands in the test field or on a mark')
        if any(g.distance(G.Point(h)) < C.HOLE[1] / 2 for h in C.HOLES):
            bad['screws'].append(f'{ref} under a screw')
    bad['machines'] += placing(cu.board)
    # copper for the current
    cu.flows = []
    cases = currents(cu.board)
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda c: flow(cu, *c), cases))
    for (net, amps), (loss, drop, worst, place, rest) in zip(cases, found):
        cu.flows.append((net, max(amps.values()), round(loss, 3), round(drop * 1000, 1), round(worst, 2), place))
        if worst > 1.0 or rest > 1e-3 or loss > 0.5:
            bad['copper'].append(
                f'{net}: copper too narrow, {worst:.2f} times what a strip may carry, {place}, {loss:.2f} W'
            )
    return bad, least


def tapes():
    rows = list(csv.DictReader(open(HOME / 'parts.csv', encoding='utf-8')))
    return {r['kind']: r for r in rows if r['kind']}


def placing(board):
    """Is every part within the reach of N08 or N21, with their lanes and changes of reels?"""
    bad, seen, data = [], {}, tapes() if (HOME / 'parts.csv').exists() else {}
    for (machine, load), (tape, other) in LOADS.items():
        small, large = (tape, other) if machine == 'N08' else ((), ())
        if machine == 'N08' and (
            len(small) > RULE['N08.lanes8'] or len(large) > RULE['N08.lanes12']
        ) or machine == 'N21' and (len(tape) > RULE['N21.lanes'] or len(other) > RULE['N21.pockets']):
            bad.append(f'{machine} load {load} has too many lanes')
        for lane, k in enumerate(tape + other):
            seen[k] = (machine, load, lane + 1)
            _, w, h, high = C.LAND[C.KIND[k][0]]
            limit = (RULE[f'{machine}.x'], RULE[f'{machine}.y'], RULE[f'{machine}.high'])
            if max(w, h) > limit[0] or min(w, h) > limit[1] or high > limit[2]:
                bad.append(f'{k} is too large for {machine}')
            if k in data and machine == 'N08' and data[k]['tape_mm'] != ('8' if k in small else '12'):
                bad.append(f'{k}: tape {data[k]["tape_mm"]} mm in a lane of N08 for {8 if k in small else 12} mm')
    for m in ('N08', 'N21'):
        if len({k[1] for k in LOADS if k[0] == m}) > RULE[f'{m}.loads']:
            bad.append(f'{m} needs too many loads')
    bad += [f'nobody places {k}' for k in {p[1] for p in board.parts} - set(seen)]
    return bad


def main():
    kept = json.loads((HOME / 'tracks.json').read_text(encoding='utf-8'))
    if kept['key'] != key():
        sys.exit('The tracks are older than the circuit. Run: python make.py route')
    cu = Copper(flat(kept['paths']))
    bad, least = check(cu)
    import output

    output.write(cu, LOADS)
    found = {
        'pieces': f'{len(cu.main)} nets',
        'gaps': ' and '.join(f'{v:.3f}' for v in least.values()) + ' mm',
        'holes': f'{len(cu.vias) + len(cu.ties)} holes',
        'parts': f'{len(cu.board.parts)} parts',
    }
    worst = max(cu.flows, key=lambda f: f[4])
    found['copper'] = f'{worst[4]:.2f} at {worst[0]} with {worst[1]:g} A'
    rows = [(k, what, found.get(k, ''), len(bad[k])) for k, what in CHECKS.items()]
    output.table(OUT / 'checks.csv', ('check', 'wanted', 'found', 'failures'), rows)
    output.table(OUT / 'copper.csv', ('net', 'highest_A', 'loss_W', 'drop_mV', 'share_of_limit', 'where'), cu.flows)
    bad = sum(bad.values(), [])
    print(f'{len(cu.board.parts)} parts, {len(cu.main)} nets, {len(cu.vias)} + {len(cu.ties)} vias')
    print('smallest distances:', ', '.join(f'{k}: {v:.3f} mm' for k, v in least.items()))
    print('\n'.join(bad) if bad else 'all checks passed')
    return 1 if bad else 0


def route():
    """Searches, pours, and searches again for what the poured copper left without connection."""
    from route import Router

    def keep(r):
        (HOME / 'tracks.json').write_text(pack(r.paths), encoding='utf-8', newline='\n')

    old = json.loads((HOME / 'tracks.json').read_text(encoding='utf-8'))['paths'] if 'again' in sys.argv else None
    r = Router(C.board(), old)
    hard = [(n, ls, poly(sh)) for n, ls, sh, _ in r.hard]
    for n, some in r.paths.items():  # tracks that the circuit of today does not leave room for
        r.paths[n] = [
            t
            for t in some
            if not any(
                set(ls) & set(at) and m != n and poly(sh).distance(g) < C.distance(n, m) - 1e-3
                for ls, sh in t
                for m, at, g in hard
            )
        ]
    r.keep = keep
    ok = r.run(sorted({n for n, _ in Copper(r.tracks).lost if n in r.groups}) if old else None)
    r.tidy()
    keep(r)
    return 0 if ok else 1


def keep():
    paths = json.loads((HOME / 'tracks.json').read_text(encoding='utf-8'))['paths']
    (HOME / 'tracks.json').write_text(pack(paths), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    sys.exit({'route': route, 'keep': keep}.get(''.join(sys.argv[1:2]), main)())
