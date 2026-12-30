"""Turns the milling programs of the line into programs for the mill cell and times them. Writes data/work.csv.

python design/Mill/src/work.py [--sides | NAME ...]. Takes six minutes, or only makes the programs anew that data/sides.csv changes, or these. The programs go to proof/, where `verify mill proof` plays all of them.
They stay on this computer: they are held back until a machinist has reviewed them (finding F04). Needs data/depths.csv (verify mill stiff) and the programs
of design/Outlines and design/Programs (*.nc, made by outlines.py and programs.py, see design/README.md).

The programs of the line are written for a big, stiff mill with cutters up to 25 mm. The cell is smaller and softer. So:
1. The shape that a program cuts is read from its tool path, layer by layer.
2. The same generator plans the same shape again with the cutters of inputs/cutters.csv.
3. No pass goes deeper than the cell can cut without chatter: data/depths.csv, for the width that the pass takes.
   Where it is faster, a high-feed cutter takes the metal in thin layers and leaves 0.3 mm on the walls for an end mill.
4. The old program and the new plan are both cut on a grid. The new one must not take more, and what it leaves is written down.
5. Every step gets the feed at which spindle and cutter stay inside their limits, and its time.
6. data/sides.csv says in which order the sides of a part come. A second side leaves out what the first one has cut through. A block that was thicker for its clamps
   loses the rest first, in the program of the next side or in one of its own (_f_ in its name). BLOCK is always the blank as it stands on the pallet.
Holes are drilled, milled in a spiral or threaded with cutters of the cell. The torque of the spindle decides which.
Their programs go to drilling/. drillproof.py plays them and compares every hole with the program of the line.
"""

import concurrent.futures as cf
import csv
import math
import os
import pathlib
import re
import sys
import types

import numpy as np

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
sys.path.insert(0, str(DESIGN / 'src'))
ROOM = (500.0, 240.0, 100.0)  # largest blank as it stands on the pallet
WORD = re.compile(r'([A-Z])(-?[\d.]+)')
THREADS = {'T2': (2.5,), 'T3': (3,), 'T4': (4,), 'T6': (5, 6), 'T8': (8, 10)}  # M that each thread cutter makes
PITCH = {2: 0.4, 2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25, 10: 1.5}


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


CUTTERS = [{k: v if k in ('id', 'kind', 'what') else float(v) for k, v in r.items()} for r in table(HOME / 'inputs/cutters.csv')]  # fmt: skip
METAL = {r['metal']: {k: float(v) for k, v in r.items() if k not in ('metal', 'what')} for r in table(HOME / 'inputs/metals.csv')}  # fmt: skip
P = {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
MILLS = [c for c in CUTTERS if c['kind'] == 'mill']
FAST = [c for c in CUTTERS if c['kind'] == 'feed']
DEPTHS = {(r['cutter'], r['metal']): {k: float(v) for k, v in r.items() if k not in ('cutter', 'metal')} for r in table(HOME / 'data/depths.csv')}  # fmt: skip
WIDTHS = (0.03, 0.1, 0.2, 0.35, 0.6, 0.8, 1.0)
RESERVE = 0.7  # of the depth at which chatter begins, as in verify/src/models/chatter.rs
WIDEST = 0.9  # the same for the widest hundredth of a track
SKIN = 0.3  # mm that a high-feed cutter leaves on the walls
PLUNGE = 10.0  # mm/s straight down
INTO = 4.0  # mm that the point of a drill may go into the board under a blank. The board is 5 mm thick, and the control program allows no more
DONE = 'done from the other side'


def generator():
    """outlines.py without FreeCAD: only its path planner is used, which works on flat areas."""
    for name in ('FreeCAD', 'Part'):
        sys.modules.setdefault(name, types.SimpleNamespace(Vector=None))
    import outlines

    sizes = sorted({c['dia'] for c in MILLS}, reverse=True)
    reach = {d: sorted(c['reach'] for c in MILLS if c['dia'] == d) for d in sizes}
    outlines.CUT = [(d, *([0] * (3 - len(reach[d]))), *reach[d][-3:]) for d in sizes]
    outlines.DEEP = max(c['reach'] for c in MILLS)
    outlines.WORTH = {10.0: 300.0}
    return outlines


def cutter(kind, dia, deep=0.0):
    """Shortest cutter of a kind and size that reaches so deep."""
    fit = [c for c in CUTTERS if c['kind'] == kind and abs(c['dia'] - dia) < 0.01 and c['reach'] >= deep - 0.01]
    return min(fit, key=lambda c: c['reach']) if fit else None


# --- reading


def is_turned(text):
    """The line says in the head of a program when the longer side of its block does not run as in the drawing. Not every BLOCK is this word: a part may be called a fixed block."""
    return ' TURNED, BLOCK ' in text


NEXT = '\n(NEXT SET-UP)\n'  # between the programs of one side that the line cuts in several set-ups
ZERO = re.compile(r'X0 Y0 = HOLE AT X([\d.-]+) Y([\d.-]+) FROM THE LOWER LEFT CORNER(, PART TURNED BY 180)?')


def read(text):
    """Block, and for each tool its moves: [(kind, dia), speed, [(fast, x, y, z, feed), ...], [cycle, ...]].
    A later set-up counts from a hole that an earlier one has made. Here all places count from the lower left corner of the block.
    """
    out = [setup(t) for t in text.split(NEXT)]
    return out[0][0], [q for _, tools in out for q in tools]


def setup(text):
    block, tools = plain(text)
    if m := ZERO.search(text):
        x0, y0, way = float(m[1]), float(m[2]), -1 if m[3] else 1
        for q in tools:
            q[2] = [(fast, x0 + way * x, y0 + way * y, *more) for fast, x, y, *more in q[2]]
            q[3] = [(round(x0 + way * x, 3), round(y0 + way * y, 3), *more) for x, y, *more in q[3]]
    return block, tools


def plain(text):
    """The same, in the coordinates of the program."""
    block = tuple(float(v) for v in re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)', text).groups())
    names = {int(t): (k.lower(), float(d)) for t, k, d in re.findall(r'\(T(\d+) ([A-Z ]+?) ([\d.]+)', text)}
    tools, x, y, z, feed, fast = [], 0.0, 0.0, 50.0, 0.0, True
    for line in text.splitlines():
        line = re.sub(r'\(.*?\)', '', line)
        w = {a: float(b) for a, b in WORD.findall(line) if a != 'G'}
        codes = {float(b) for a, b in WORD.findall(line) if a == 'G'}
        if 91 in codes:
            break
        if 'T' in w and w.get('M') == 6:
            tools.append([names[int(w['T'])], 0.0, [], []])
            continue
        if 'S' in w and tools:
            tools[-1][1] = w['S']
        feed = w.get('F', feed)
        fast = True if 0 in codes else False if codes & {1, 2, 3} else fast
        if not tools or not {'X', 'Y', 'Z'} & set(w):
            continue
        n = (w.get('X', x), w.get('Y', y), w.get('Z', z))
        if codes & {81, 82, 83, 84, 85}:
            tools[-1][3].append((n[0], n[1], w['R'], w['Z']))
            x, y = n[:2]
            continue
        if codes & {3} and 'I' in w:  # a full turn round a hole
            tools[-1][3].append((x + w['I'], y, None, n[2], abs(w['I'])))
            z = n[2]
            continue
        tools[-1][2].append((fast, *n, feed))
        x, y, z = n
    return block, tools


def steel(tools):
    """The programs carry no material. Feed and speed tell it: 0.004 mm for a tooth and mm of diameter in steel, more in aluminium."""
    for (kind, d), speed, moves, holes in tools:
        if kind == 'mill' and moves and speed and not holes:
            f = max((m[4] for m in moves if not m[0]), default=0)
            return (
                f / speed / 2 / d < 0.0046
            )  # the generator stops at 0.13 mm for a tooth, 0.0052 for its largest cutter
        if kind == 'drill' and speed < 7900:
            return speed * math.pi * d / 1000 < 40
    return False


def layers(tools, block):
    """What stands after the program, from the top down: areas and the depths at which they end."""
    import shapely
    import shapely.geometry as G

    at = {}
    x = y = z = None
    for (_, d), _, moves, _ in tools:
        for fast, nx, ny, nz, _ in moves:
            if not fast and x is not None and nz < 0 and nz == z and (nx, ny) != (x, y):
                at.setdefault((round(-nz, 3), d), []).append([(x, y), (nx, ny)])
            x, y, z = nx, ny, nz
    stock = G.box(0, 0, block[0], block[1])
    cut, out = G.Polygon(), []
    for deep in sorted({k[0] for k in at}, reverse=True):
        new = [shapely.union_all(G.MultiLineString(v).buffer(d / 2, quad_segs=16)) for (z_, d), v in at.items() if z_ == deep]  # fmt: skip
        cut = shapely.union_all([cut, *new]).intersection(stock)
        if out and out[-1][1].symmetric_difference(cut).area < 0.02 * max(1.0, cut.length):
            continue  # the same outline as the layer below: one layer
        out.append((deep, cut))
    out.reverse()
    keep = [stock.difference(c).buffer(-0.004, join_style='mitre').buffer(0.004, join_style='mitre') for _, c in out]
    return keep, [d for d, _ in out], stock


# --- time


def tooth(c, metal):
    """Speed, feed in mm/s, and the thickest chip that a tooth can take in mm."""
    m, rpm = METAL[metal], DEPTHS[c['id'], metal]['rpm']
    lead = math.sin(math.radians(c['lead']))
    f = m['fz_feed'] if c['kind'] == 'feed' else min(0.13, m['fz_per_mm'] * c['dia'])
    feed = min(P['feed_max'], rpm / 60 * c['flutes'] * f)
    return rpm, feed, feed * 60 / rpm / c['flutes'] * lead


def press(metal, chip):
    m = METAL[metal]
    return m['kc'] * m['rake'] * chip ** -m['mc']  # N/mm2


def deepest(c, metal, share, off):
    """Largest depth of one pass in mm that takes this share of the diameter: no chatter, and the tooth pushes the cutter aside by no more than `off` mm."""
    r = DEPTHS[c['id'], metal]
    calm = RESERVE * float(np.interp(share, WIDTHS, [r[f'd{w * 100:.0f}'] for w in WIDTHS]))
    chip = tooth(c, metal)[2] * (1.0 if share >= 0.5 else 2 * math.sqrt(share * (1 - share)))
    lead = math.radians(c['lead'])
    side = math.hypot(1.0, METAL[metal]['radial'] * math.sin(lead)) / math.sin(
        lead
    )  # N across the spindle for one along the cut, and the longer edge
    push = off * r['tip'] * 1000  # N, the whole machine and the cutter give way together
    push = min(push, P['cutter_MPa'] * math.pi * (0.8 * c['dia']) ** 3 / 32 / min(c['reach'], c['edge'] + 4))
    return min(calm, push / (press(metal, chip) * chip * side))


def limits(c, metal):
    """Speed, largest feed in mm/s, and the metal in mm3/s that the spindle allows."""
    rpm, feed, chip = tooth(c, metal)
    power = P['use'] * min(P['spindle_W'], P['spindle_Nm'] * rpm * math.pi / 30)
    return (
        rpm,
        feed,
        power / press(metal, 0.6 * chip) * 1000,
    )  # 0.6: mean thickness with half of the cutter in the metal


def speeds(way, top, turn):
    """Time along a chain of short steps. top: speed limit of each, turn: speed limit in the corner before each."""
    a = P['accel']
    n = len(way)
    v = np.minimum(turn, np.append(top, 0.0))
    v[0] = v[-1] = 0.0
    for i in range(1, n + 1):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * a * way[i - 1]))
    for i in range(n - 1, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a * way[i]))
    peak = np.minimum(top, np.sqrt((v[:-1] ** 2 + v[1:] ** 2) / 2 + a * way))
    ramps = (2 * peak - v[:-1] - v[1:]) / a
    rest = way - (2 * peak**2 - v[:-1] ** 2 - v[1:] ** 2) / 2 / a
    return float((ramps + np.maximum(rest, 0) / np.maximum(peak, 1e-6)).sum())


def grid(block):
    h = 0.4 if max(block[:2]) < 130 else 0.8 if max(block[:2]) < 300 else 1.2
    return h, np.arange(h / 2, block[0], h), np.arange(h / 2, block[1], h)


def under(X, Y, x, y, nx, ny, R):
    """Cells that a round cutter passes over on a straight way: the part of the grid, which cells of it, and where on the way."""
    i0, i1 = np.searchsorted(X, (min(x, nx) - R, max(x, nx) + R))
    j0, j1 = np.searchsorted(Y, (min(y, ny) - R, max(y, ny) + R))
    if i1 <= i0 or j1 <= j0:
        return None
    gx, gy = X[i0:i1, None] - x, Y[None, j0:j1] - y
    dx, dy = nx - x, ny - y
    q = dx * dx + dy * dy
    t = np.clip((gx * dx + gy * dy) / q, 0, 1) if q else np.zeros((i1 - i0, j1 - j0))
    return (slice(i0, i1), slice(j0, j1)), (gx - t * dx) ** 2 + (gy - t * dy) ** 2 <= R * R, t


def cut(tools, block):
    """Cuts a program on a grid. Gives the depth map."""
    h, X, Y = grid(block)
    deep = np.zeros((len(X), len(Y)))
    x, y, z = -20.0, -20.0, 50.0
    for (_, d), _, moves, _ in tools:
        for fast, nx, ny, nz, _ in moves:
            if not fast and min(z, nz) < 0 and (got := under(X, Y, x, y, nx, ny, d / 2)):
                at, hit, t = got
                np.maximum(deep[at], np.where(hit, -(z + (nz - z) * t), 0.0), out=deep[at])
            x, y, z = nx, ny, nz
        z = 50.0
    return deep


# --- the plan for the cell


def lane(mask, X, Y, h, ring, d):
    """Share of the diameter that each step of a track takes, and takes it away."""
    out = []
    for (x, y), (nx, ny) in zip(ring, ring[1:]):
        way = math.dist((x, y), (nx, ny))
        took = 0.0
        if way > 1e-9 and (got := under(X, Y, x, y, nx, ny, d / 2)):
            at, hit, _ = got
            took = float((mask[at] & hit).sum()) * h * h
            mask[at] &= ~hit
        out.append((way, min(1.0, took / way / d) if way > 1e-9 else 0.0))
    return out


def width(q, share=0.9):
    """Share of the diameter that nine tenths of a track stay below."""
    q = np.array([v for v in q if v[0] > 1e-9])
    if not len(q):
        return 0.0
    q = q[np.argsort(q[:, 1])]
    far = np.cumsum(q[:, 0])
    return float(q[min(len(q) - 1, np.searchsorted(far, share * far[-1])), 1])


def jobs_of(c, metal, z0, z1, lanes, off=None):
    """Slots need thinner layers than wide steps, and those thinner ones than narrow cuts. Each gets its own depth."""
    out = []
    for lo, hi in ((0.8, 9.0), (0.45, 0.8), (0.0, 0.45)):
        part = [q for q in lanes if lo <= width(q[2]) < hi]
        if part:
            out.append((c, z0, z1, *(job(c, metal, z0, z1, part, off=off)), part))
    return out


def job(c, metal, z0, z1, lanes, wide=None, off=None):
    """One cutter in one area from z0 down to z1: (passes, seconds). lanes: [(open, points, shares)]. wide: share of the diameter if it is known."""
    top = wide or max(
        0.35 if c['dia'] < 10 else 0.1, max(width(q) for *_, q in lanes)
    )  # the grid is too coarse to see how little a small cutter takes
    a = deepest(c, metal, top, off or P['off_mm'])
    if not wide:  # the short places where the track is widest may use more of the reserve, but not all of it
        a = min(a, WIDEST / RESERVE * deepest(c, metal, max(top, *(width(q, 0.99) for *_, q in lanes)), SKIN / 2))
    n = max(1, math.ceil((z1 - z0) / a - 1e-6))
    a = (z1 - z0) / n
    _, feed, take = limits(c, metal)
    sec, at = 0.0, lanes[-1][1][-1]  # each pass begins where the one above it ended
    for open_, ring, q in lanes:
        chain = []
        for (x, y), (nx, ny), (way, s) in zip(ring, ring[1:], q):
            if way > 1e-6:
                s = wide or max(s, 0.02)
                chain.append((way, min(feed, take / (s * c['dia'] * a)), nx - x, ny - y, 0.0))
        if not chain:
            continue
        sec += run(chain) + (0.0 if open_ else 28 * a / feed)
        # up, over, down as in program(), and the last 0.5 mm and the new layer slowly
        sec += (
            2 * hop((z0 + z1) / 2 + 5) + hop(math.dist(at, ring[0])) + (0.5 + (a if open_ else 0)) / min(feed, PLUNGE)
        )
        at = ring[-1]
    return n, n * sec + hop(AWAY(lanes[0][1][0]))


AWAY = lambda first: 60.0  # noqa: E731. Way of the spindle to the first point of an area


def hop(way):
    v, a = P['fast'], P['accel']
    return way / v + v / a if way > v * v / a else 2 * math.sqrt(way / a)


def facing(block, high, metal):
    """Takes `high` mm off the whole upper face, to and fro along the longer side: steps as plan() gives them, counted from the raw face."""
    X, Y = block[:2]
    along = X >= Y
    a, b = (X, Y) if along else (Y, X)
    best = None
    for c in [c for c in CUTTERS if c['kind'] in ('mill', 'feed') and c['dia'] == 10 and c['reach'] < 30]:
        d = c['dia']
        inside = min(0.35 * d, b / 2)  # the first and the last lane, so that the cutter stands over the edge a little
        n = max(1, math.ceil((b - 2 * inside) / (0.7 * d) - 1e-6) + 1) if b > 2 * inside + 0.01 else 1
        at = [inside + (b - 2 * inside) * i / max(1, n - 1) for i in range(n)] if n > 1 else [b / 2]
        way = [(-d / 2 - 1, at[0])]
        for i, v in enumerate(at):
            way += [(0.0 if i % 2 else a, v)]
            if i + 1 < n:
                way += [(0.0 if i % 2 else a, at[i + 1])]
        way = [p if along else (p[1], p[0]) for p in way]
        h, GX, GY = grid(block)
        lanes = [(True, way, lane(np.ones((len(GX), len(GY)), bool), GX, GY, h, way, d))]
        steps = [(c_, 0.0, high, n_, l_, s_) for c_, _, _, n_, s_, l_ in jobs_of(c, metal, 0.0, high, lanes)]
        if best is None or sum(q[5] for q in steps) < sum(q[5] for q in best):
            best = steps
    return best


def plan(shape, block, metal, title):
    """The same shape with the cutters of the cell: [(cutter, z0, z1, passes, lanes, seconds)] in the order of work, and the depth map. Nothing if no cutter reaches it.
    shape: what layers() gives."""
    import shapely
    import shapely.geometry as G

    O = generator()
    keep, ends, stock = shape
    made = O.outline(keep, ends, stock, block[2], 1, metal == 'steel', title, lambda *_: 1)
    if not made:
        return None
    h, X, Y = grid(block)
    deep = np.zeros((len(X), len(Y)))
    left, gone = {}, {}  # of each layer: cells that still stand, and the areas that are cut away
    out = []
    lines = lambda g: [list(q.coords) for q in (g.geoms if hasattr(g, 'geoms') else [g]) if q.geom_type in ('LineString', 'LinearRing') and q.length > 0.05]  # fmt: skip
    for d, all_ in made[3].items():
        own = sorted((c for c in MILLS if c['dia'] == d), key=lambda c: c['reach'])
        # One way of work for each length of cutter, or a cutter would come into a block before the one above it is clear
        got = {c['id']: [[], [], [], []] for c in own}
        for z0, z1, areas, _ in all_:
            mask = left.setdefault((z0, z1), np.ones((len(X), len(Y)), bool))
            solid = shapely.union_all([a for a, z in zip(keep, ends) if z <= z1 + 0.01])
            for segs, area, _ in areas:
                before = mask.copy()
                lanes = [(o, q, lane(mask, X, Y, h, q, d)) for o, q in segs]
                rest = stock.difference(solid)
                near = rest.buffer(d / 2 + 0.2)

                def clear(done, full, m, skin=0.0):
                    """The full plan again, only where the ways done so far leave metal: middles, sharp corners, narrow places. The skin on the walls is for later."""
                    if full.is_empty:
                        return []
                    stays = full.buffer(d / 2 - 0.02, quad_segs=10).intersection(stock)
                    if done:
                        stays = stays.difference(
                            G.MultiLineString([q for _, q, _ in done]).buffer(d / 2 + 0.01, quad_segs=10)
                        )
                    if skin:
                        stays = shapely.union_all([stays.buffer(-skin / 2 - 0.02).buffer(skin / 2 + 0.02), stays.difference(solid.buffer(skin + 0.1))])  # fmt: skip
                    stays = stays.buffer(-0.02)
                    if stays.is_empty:
                        return []
                    some = full.intersection(stays.buffer(0.02 + d / 2))
                    return [
                        (q[0] != q[-1], q, lane(m, X, Y, h, q, d))
                        for q in lines(shapely.line_merge(some) if some.geom_type == 'MultiLineString' else some)
                    ]

                def loops(c):
                    """Wide steps from the outside towards the part, and after them short ways that clear what stays between them."""
                    m = before.copy()
                    rings = lambda step: [q for lv in O.paths(c, step * d / 2)[::-1] for r in lv for q in lines(shapely.line_merge(G.LineString(r.simplify(0.01).coords).intersection(near)))]  # fmt: skip
                    out = [(q[0] != q[-1], q, lane(m, X, Y, h, q, d)) for q in rings(1.35)]
                    return out, clear(out, G.MultiLineString(rings(0.9)), m), m

                # The generator leaves small rests where they do not matter. A slim cutter must not run into them from above.
                swept, top = (
                    G.MultiLineString([q for _, q in segs]).buffer(d / 2 - 0.02, quad_segs=10).intersection(stock),
                    z0,
                )
                if d < 10:
                    for up, down in sorted(gone, reverse=True):
                        if up >= z0:
                            continue
                        if len(gone[up, down]) > 1:
                            gone[up, down] = [shapely.union_all(gone[up, down])]
                        if swept.difference(gone[up, down][0]).buffer(-0.05).is_empty:
                            break
                        top = up
                        gone[up, down].append(swept)
                gone.setdefault((z0, z1), []).append(swept.buffer(0.03))
                wide, more, rough, posts, skin, thin = lanes, [], [], [], [], []
                if d == 10:
                    wide, more, _ = loops(area.buffer(-0.02))
                    rough, posts, m = loops(area.buffer(-0.02 - SKIN))
                    # what is left for the end mill: places too narrow for the first cutter, and the skin on the walls
                    thin = clear(rough + posts, G.MultiLineString([q for _, q in segs]), m, SKIN)
                    wall = (
                        solid.buffer(d / 2 + 0.01, quad_segs=10)
                        .boundary.intersection(area)
                        .intersection(stock.buffer(d / 2 - 0.5))
                    )
                    wall = shapely.line_merge(wall) if wall.geom_type == 'MultiLineString' else wall
                    skin = [
                        (q[0] != q[-1], q, [(math.dist(a, b), 0.03) for a, b in zip(q, q[1:])]) for q in lines(wall)
                    ]
                a = top
                while a < z1 - 1e-6:
                    c = min((c for c in own if c['reach'] > a + 1e-6), key=lambda c: c['reach'])
                    b = min(z1, c['reach'])
                    b = a + (b - a) / math.ceil(
                        (b - a) / max(d, 6.0) - 1e-6
                    )  # down in blocks as high as the cutter is wide
                    ways = got[c['id']]
                    ways[0] += jobs_of(c, metal, a, b, lanes)
                    ways[1] += jobs_of(c, metal, a, b, wide) + jobs_of(c, metal, a, b, more)
                    if d == 10:
                        rest = jobs_of(c, metal, a, b, thin) + (
                            [(c, a, b, *job(c, metal, a, b, skin, wide=0.03), skin)] if skin else []
                        )
                        f = min((f for f in FAST if f['reach'] >= b - 1e-6), key=lambda f: f['reach'])
                        ways[2] += (
                            jobs_of(f, metal, a, b, rough, off=SKIN / 2)
                            + jobs_of(f, metal, a, b, posts, off=SKIN / 2)
                            + rest
                        )
                        ways[3] += (
                            jobs_of(c, metal, a, b, rough, off=SKIN / 2)
                            + jobs_of(c, metal, a, b, posts, off=SKIN / 2)
                            + rest
                        )
                    a = b
                np.maximum(deep, np.where(before & ~mask, z1, 0.0), out=deep)
        for c in own:
            ways = [w for w in got[c['id']] if w]
            if ways:
                best = min(
                    ways, key=lambda w: sum(q[4] for q in w) + 9 * len({q[0]['id'] for q in w})
                )  # 9 s: the blanks of a pallet share a change of cutter
                best.sort(key=lambda q: q[0]['kind'] == 'mill')  # the high-feed cutter goes first through all blocks
                out += [(c_, a, b, n, lanes, sec) for c_, a, b, n, sec, lanes in best if n]
    return out, deep


def program(steps, block, metal, title, notes=(), turned=''):
    """The plan as a program that the cell can run. notes: more lines for the head. turned: said if the longer side does not run as in the drawing."""
    f = lambda v: f'{v:.3f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}.'
    t = [
        f'({title.upper()[:60]})',
        f'(OUTLINE{turned}, BLOCK {block[0]:g} X {block[1]:g} X {block[2]:g})',
        *notes,
        'G17 G21 G40 G49 G80 G90',
    ]
    return '\n'.join([*t, *cuts(steps, metal), 'M9', 'G0 Z50. M5', 'G91 G28 Z0', 'M30', ''])


def cuts(steps, metal):
    """The lines of these steps, each cutter with its call."""
    f = lambda v: f'{v:.3f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}.'
    t, no, now = [], {}, ''
    for c, z0, z1, n, lanes, _ in steps:
        rpm, feed, _ = limits(c, metal)
        if c['id'] != now:
            now = c['id']
            no.setdefault(now, len(no) + 1)
            t += ['M9', 'G0 Z50. M5'] * bool(t)
            t += [
                f'(T{no[c["id"]]} {"FEED" if c["kind"] == "feed" else "MILL"} {c["dia"]:g} {c["id"]})',
                f'T{no[c["id"]]} M6',
                f'S{rpm:.0f} M3',
                'G0 G54 X-20. Y-20.',
                f'G43 H{no[c["id"]]} Z10. M8',
            ]
        F = 60 * feed
        for i in range(n):
            up, z = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            for open_, q, _ in lanes:
                t += ['G0 Z5.', f'G0 X{f(q[0][0])} Y{f(q[0][1])}', f'G0 Z{f(-up + 0.5)}']
                if open_:
                    t.append(f'G1 Z{f(-z)} F{min(F, 60 * PLUNGE):.0f}')
                else:  # down a slope along the track, then one full lap
                    t.append(f'G1 Z{f(-up)} F{min(F, 60 * PLUNGE):.0f}')
                    whole = sum(math.dist(a, b) for a, b in zip(q, q[1:]))
                    slope, gone, ring = min(whole, 14 * (z - up)), 0.0, q
                    for k, (p0, p1) in enumerate(zip(ring, ring[1:])):
                        way = math.dist(p0, p1)
                        if way < 1e-9:
                            continue
                        end = min(1.0, (slope - gone) / way)
                        x, y = (u + (v - u) * end for u, v in zip(p0, p1))
                        gone += end * way
                        t.append(f'G1 X{f(x)} Y{f(y)} Z{f(-up - (z - up) * min(1, gone / slope))} F{F / 2:.0f}')
                        if gone > slope - 1e-6:
                            q = [(x, y), *ring[k + 1 :], *ring[1 : k + 1], (x, y)]
                            break
                t += [f'G1 X{f(x)} Y{f(y)}' + (f' F{F:.0f}' if not j else '') for j, (x, y) in enumerate(q[1:])]
        t += ['G0 Z5.']
    return t


def run(chain):
    way = np.array([q[0] for q in chain])
    top = np.array([q[1] for q in chain])
    d = np.array([q[2:] for q in chain]) / way[:, None]
    turn = np.full(len(chain) + 1, 1e9)
    bend = np.clip((d[:-1] * d[1:]).sum(1), -1, 1)
    half = np.sqrt((1 - bend) / 2)  # sine of half the change of direction
    turn[1:-1] = np.sqrt(P['accel'] * P['corner'] * np.sqrt(1 - half**2) / np.maximum(1 - np.sqrt(1 - half**2), 1e-9))
    return speeds(way, top, turn)


# --- holes


def rings(wide, dia, core):
    """Radii on which the middle of a cutter runs, from the inside out, so that no post stays in the middle: [(radius, share of the diameter that cuts)]."""
    last, out = (wide - dia) / 2, []
    free = core / 2 if core >= dia else 0.0
    while not out or out[-1][0] < last - 0.001:
        r = min(last, free if free else 0.45 * dia)
        out.append((r, min(1.0, max(0.05, (r + dia / 2 - free) / dia)) if free else 1.0))
        free = r + dia / 2
    return out


def hole(kind, d, deep, start, metal, circle, core=0.0, through=True):
    """What the cell does for one hole, or the reason why it cannot: [dict(cutter, s, way, ...)].

    start: depth of its upper end. core: width of a hole that is there already and as deep. through: no floor that has to become flat.
    """
    m = METAL[metal]
    low = start + deep
    go = 0.35 + 2 * (start + 4) / P['fast']  # to the hole, down and up

    def drills(wide, core):
        """Drills one after the other up to this size. In steel a thinner one goes first, or the spindle would stall."""
        out = []
        for d_ in (4.2, 6.5, 8.0) if metal == 'steel' else (8.0,):
            if d_ > wide + 0.02 or deep < d_:
                break
            if d_ <= core + 0.02:
                continue
            c = min((c for c in CUTTERS if c['kind'] == 'drill' and c['dia'] >= d_ - 0.01 and c['dia'] <= d_ + 0.31 and c['reach'] >= low), key=lambda c: c['dia'], default=None)  # fmt: skip
            if not c:
                return [], core
            out.append(bore(c, core))
            core = c['dia']
        return out, core

    def bore(c, core):
        """One drill. core: hole that is there already."""
        d = c['dia']
        rpm = max(P['spindle_rpm_min'], min(P['spindle_rpm_max'], m['vc_drill'] * 1000 / math.pi / d))
        turn = m['feed_drill'] * d  # mm for one turn, less if torque or push do not allow it
        edge = lambda: m['kc'] * m['rake'] * (turn / 2) ** -m['mc'] * turn  # N for each mm of the cutting edge
        tip = 1.0 if core else 1.4  # the tip of a drill in full metal cuts badly
        while (
            edge() * (d * d - core * core) / 8000 > P['use'] * P['spindle_Nm']
            or edge() * (d - core) / 2 * 0.88 * tip > P['drill_N']
        ):
            turn *= 0.95
        s = go + (deep + 2) / (turn * rpm / 60) + (deep / (2 * d) * 0.4 if deep > 3 * d else 0)
        return dict(cutter=c['id'], s=s, way='drill', dia=d, rpm=rpm, feed=turn * rpm)

    def spiral(wide, core):
        """Largest end mill that fits into the hole and reaches its lower end. It may widen a hole that was drilled first."""
        best, least = None, 0.0
        for first, open_ in (([], core), drills(wide - 0.3, core)):
            for c in sorted(MILLS, key=lambda c: (-c['dia'], c['reach'])):
                if c['dia'] <= 0.8 * wide and c['reach'] >= low - 0.01:
                    rpm, feed, take = limits(c, metal)
                    ways, s = [], go
                    turns = rings(wide, c['dia'], open_)
                    if first and not through and turns[0][0] > c['dia'] / 2:
                        continue  # the point of the drill would leave a cone in the middle of the floor
                    for r, share in turns:
                        step = min(
                            0.10 * c['dia'] if share == 1.0 else 0.5 * c['dia'],
                            deepest(c, metal, max(0.1, share), P['off_mm']),
                        )
                        # of the middle of the cutter
                        v = min(feed * r / (r + c['dia'] / 2), take / (share * c['dia'] * step))
                        s += (deep / step + 2) * 2 * math.pi * r / v
                        ways.append((r, step, 60 * v))
                    whole = s + sum(q['s'] for q in first)
                    if best is None or whole < least:
                        best, least = [*first, dict(cutter=c['id'], s=s, way='rings', rings=ways, wide=wide, rpm=rpm)], whole  # fmt: skip
        return best

    if kind in ('spot', 'countersink'):
        c = next(c for c in CUTTERS if c['kind'] == 'chamfer')
        if (
            start > 0.3 and core < c['dia'] + 0.2
        ):  # the cutter is wider than the hole or pocket above, as far as we know
            return (
                [] if kind == 'spot' else 'countersink in a pocket: by hand'
            )  # drills of carbide find their own middle
        if kind == 'countersink' and deep > c['edge'] + 0.01:
            return f'countersink {deep:.1f} mm deep: by hand'
        rpm = max(P['spindle_rpm_min'], min(P['spindle_rpm_max'], m['vc_drill'] * 1000 / math.pi / c['dia']))
        return [dict(cutter=c['id'], s=go + 0.6, way='point', rpm=rpm, feed=0.05 * rpm)]
    if kind in ('drill', 'flat drill'):
        own = [c for c in CUTTERS if c['kind'] == 'drill' and abs(c['dia'] - d) <= 0.15 and c['dia'] <= d + 0.02 and c['reach'] >= low]  # fmt: skip
        if own and kind == 'drill':
            c = max(own, key=lambda c: c['dia'])
            before, open_ = drills(c['dia'] - 0.5, core) if metal == 'steel' and d > 6 else ([], core)
            return [*before, bore(c, open_)]
        return spiral(d, core) or f'hole {d:g} mm, {low:.0f} mm deep: no cutter is so slim and so long'
    if kind == 'tap':
        c = next((c for c in CUTTERS if c['kind'] == 'thread' and d in THREADS.get(c['id'], ())), None)
        if not c or c['reach'] < low - 0.01:
            return f'thread M{d:g}, {low:.0f} mm deep: by hand'
        rpm = max(P['spindle_rpm_min'], min(P['spindle_rpm_max'], 0.4 * m['vc_mill'] * 1000 / math.pi / c['dia']))
        v = rpm / 60 * c['flutes'] * 0.012 * (d - c['dia']) / d  # of the middle, 0.012 mm for a tooth
        return [dict(cutter=c['id'], s=go + (deep / PITCH[d] + 1.5) * math.pi * (d - c['dia']) / v, way='thread', rpm=rpm, feed=60 * v, dia=c['dia'])]  # fmt: skip
    if kind == 'reamer':
        if low > 40 or d > 6.1:
            return spiral(d, core) or f'pin hole {d:g} mm, {low:.0f} mm deep: by hand'
        return [dict(cutter='R', s=go + 2 * (deep + 2) / 12, way='ream', rpm=P['spindle_rpm_min'], feed=720.0)]
    if kind == 'bore':
        if low > 40 or not 13.9 <= d <= 40.1:
            return f'bearing seat {d:g} mm, {low:.0f} mm deep: by hand'
        before = [] if core >= d - 0.75 else spiral(d - 0.3, core)
        if before is None:
            return f'bearing seat {d:g} mm, {low:.0f} mm deep: by hand'
        return [*before, dict(cutter='B', s=go + 2 * (deep + 2) / 6, way='bore', rpm=P['spindle_rpm_min'], feed=360.0)]
    if kind == 'mill':
        return spiral(circle, core) or f'hole {circle:g} mm, {low:.0f} mm deep: no cutter is so slim and so long'
    return f'{kind} {d:g}: by hand'


def drilling(tools, metal, block):
    """All steps of the holes of one program: (steps, number of holes, [(reason, x, y)] of those by hand). Steps stand in an order that is allowed."""
    steps, count, hand, spots = [], 0, [], {}
    for (kind, d), _, _, cycles in tools:
        if (
            kind == 'mill'
        ):  # one hole is a run of turns round the same middle. Wide ones have several rings, some have steps
            seen = {}
            for x, y, _, z, r in cycles:
                q = seen.setdefault((round(x, 2), round(y, 2)), {})
                q[round(2 * r + d, 2)] = min(q.get(round(2 * r + d, 2), 0.0), z)
            cycles = []
            for (x, y), q in seen.items():
                top = 0.0
                for z in sorted(set(q.values()), reverse=True):  # the widest ring that goes so deep
                    cycles.append((x, y, 2.0 + top, z, max(w for w, z_ in q.items() if z_ <= z)))
                    top = z
        for c in cycles:
            here = spots.setdefault((round(c[0], 2), round(c[1], 2)), dict(open=[], hand=False, at=c[:2]))
            start = max(0.0, (5.0 if kind == 'tap' else 2.0) - c[2])
            low, through = -c[3], -c[3] >= block[2]
            if kind == 'drill':  # up to here the hole has its full width
                full = low - 0.3 * d
            else:
                full = low
            ends = start if kind in ('spot', 'countersink') else min(full, block[2])  # a point needs room above it only
            core = max((w for w, z in here['open'] if z >= ends - 0.05), default=0.0)
            shoulder = max((z for w, z in here['open']), default=0.0)  # of the hole that is there
            count += 1
            if here['hand'] and kind in ('tap', 'reamer', 'bore'):
                hand.append((f'{kind} {d:g} in a hole made by hand', *here['at']))
                continue
            got = hole(kind, d, low - start, start, metal, c[4] if len(c) > 4 else 0, core, through)
            if isinstance(got, str):
                hand.append((got, *here['at']))
                here['hand'] = True
                continue
            wide = c[4] if len(c) > 4 else d
            for q in got:
                q |= dict(x=here['at'][0], y=here['at'][1], start=start, kind=kind, d=d)
                if q['way'] == 'drill':  # the points of all drills end where the drill of the old program ends
                    q['low'] = low if through or kind == 'drill' else low - 0.05
                    if through:
                        q['low'] = min(q['low'], block[2] + INTO)
                elif q['way'] == 'rings':  # flat, so it stops where a drill would have its full width
                    q['low'] = block[2] + 0.2 if through else full
                elif kind == 'spot':  # only a start for the drill, so the length of the edge is enough
                    q['low'] = min(low, start + 4.8)
                elif q['way'] == 'thread':
                    q['low'] = min(low, block[2] + 0.5 if shoulder >= block[2] else shoulder)
                else:
                    q['low'] = low
                q['r'] = {'point': low, 'rings': q.get('wide', 0) / 2}.get(q['way'], wide / 2)
                steps.append(q)
            if kind not in ('spot', 'countersink', 'tap'):
                here['open'].append((wide, block[2] + 1 if full >= block[2] - 0.01 else full))
    return steps, count, hand


def holes(tools, metal, block=(0.0, 0.0, math.inf)):
    """Seconds of each cutter, number of holes, reasons for those by hand."""
    steps, count, hand = drilling(tools, metal, block)
    seconds = {}
    for q in steps:
        seconds[q['cutter']] = seconds.get(q['cutter'], 0.0) + q['s']
    return seconds, count, [q[0] for q in hand]


def in_order(steps):
    """The steps sorted by cutter with as few changes as possible. Where two holes touch, the older step stays first."""
    before = [
        {
            j
            for j in range(i)
            if math.hypot(steps[j]['x'] - q['x'], steps[j]['y'] - q['y']) < steps[j]['r'] + q['r'] + 0.1
        }
        for i, q in enumerate(steps)
    ]
    name = lambda i: (steps[i]['cutter'], steps[i]['d'] if steps[i]['cutter'] in 'RB' else 0)
    left, done, out = list(range(len(steps))), set(), []
    while left:
        runs = {}
        for i in left:
            if name(i) not in runs:
                got = set(done)
                run = [j for j in left if name(j) == name(i) and before[j] <= got and not got.add(j)]
                runs[name(i)] = run
        best = max(runs.values(), key=lambda run: (len(run) == sum(name(j) == name(run[0]) for j in left) if run else False, len(run)))  # fmt: skip
        out += best
        done |= set(best)
        left = [i for i in left if i not in done]
    return [steps[i] for i in out]


def drill_program(steps, hand, block, title, first=(), face=0.0):
    """The holes as a program that the cell can run. Sizes of reamer and boring head stand at the tool: a person sets them before.
    first: lines that take `face` mm off before anything else. All depths count from the raw face then."""
    f = lambda v: f'{v + 0.0:.3f}'.rstrip('0').rstrip('.') if abs(v - round(v)) > 5e-4 else f'{round(v)}.'
    t = [
        f'({title.upper()[:60]})',
        f'(HOLES, BLOCK {block[0]:g} X {block[1]:g} X {block[2]:g})',
        'G17 G21 G40 G49 G80 G90 G94',
    ]
    if first:
        t.insert(2, f'(FACE {face:g})')
    t += [f'(BY HAND X{f(x)} Y{f(y)} {why.upper()})' for why, x, y in hand]
    t += first
    no, now = {'face': 1} if first else {}, first or None
    for q in in_order(steps):
        c = next(c for c in CUTTERS if c['id'] == q['cutter'])
        size = q['d'] if q['cutter'] in 'RB' else c['dia']
        key = q['cutter'], size
        if key != now:
            no.setdefault(key, len(no) + 1)
            t += ['G80', 'M9', 'G0 Z50. M5'] if now else []
            t += [f'(T{no[key]} {c["kind"].upper()} {size:g} {c["id"]})', f'T{no[key]} M6', f'S{q["rpm"]:.0f} M3', f'G0 G54 X{f(q["x"])} Y{f(q["y"])}', f'G43 H{no[key]} Z10. M8']  # fmt: skip
            now = key
        x, y, start, low = q['x'], q['y'], q['start'] + face, q['low'] + face
        up = 2.0 - start
        at = f'X{f(x)} Y{f(y)}'
        if q['way'] == 'drill':
            peck = low - start > 3 * q['dia']
            t.append(f'G98 G8{3 if peck else 1} {at} Z{f(-low)} R{f(up)}' + (f' Q{f(2 * q["dia"])}' if peck else '') + f' F{q["feed"]:.0f}')  # fmt: skip
        elif q['way'] == 'point':
            t.append(f'G98 G82 {at} Z{f(-low)} R{f(up)} P200 F{q["feed"]:.0f}')
        elif q['way'] in ('ream', 'bore'):
            t.append(f'G98 G85 {at} Z{f(-low)} R{f(up)} F{q["feed"]:.0f}')
        elif q['way'] == 'thread':  # from the bottom up and against the clock: a right-hand thread, cut with the feed
            r, pitch = (q['d'] - q['dia']) / 2, PITCH[q['d']]
            t += ['G80', f'G0 {at}', f'G0 Z{f(up)}', f'G0 Z{f(-low)}', f'G1 X{f(x + r)} F{q["feed"] / 2:.0f}']
            z = low
            while z > start - pitch:
                z -= pitch
                t.append(f'G3 X{f(x + r)} Y{f(y)} I{f(-r)} J0. Z{f(-z)} F{q["feed"]:.0f}')
            t += [f'G1 X{f(x)}', 'G0 Z10.']
        else:
            t += ['G80', f'G0 {at}', f'G0 Z{f(up)}']
            for r, step, feed in q['rings']:
                n = max(1, math.ceil((low - start) / step))
                t += [f'G0 {at}', f'G0 Z{f(0.3 - start)}', f'G1 X{f(x + r)} F{feed:.0f}']
                t += [f'G3 X{f(x + r)} Y{f(y)} I{f(-r)} J0. Z{f(-start - (low - start) * i / n)} F{feed:.0f}' for i in range(1, n + 1)]  # fmt: skip
                t += [f'G3 X{f(x + r)} Y{f(y)} I{f(-r)} J0. F{feed:.0f}', f'G1 X{f(x)}', f'G0 Z{f(up)}']
            t.append('G0 Z10.')
    return '\n'.join([*t, 'G80', 'M9', 'G0 Z50. M5', 'G91 G28 Z0', 'M30', ''])


def press_on(c, metal):
    """Largest force in N with which a cutter pushes a blank aside. More than half wide, two teeth cut at once."""
    most = 0.0
    for w in WIDTHS:
        a = min(10.0, deepest(c, metal, w, SKIN / 2 if c['kind'] == 'feed' or w > 0.1 else P['off_mm']))
        chip = tooth(c, metal)[2] * (1.0 if w >= 0.5 else 2 * math.sqrt(w * (1 - w)))
        lead = math.radians(c['lead'])
        side = math.hypot(1.0, METAL[metal]['radial'] * math.sin(lead)) / math.sin(lead)
        most = max(most, press(metal, chip) * chip * a * side * (2 if w > 0.5 else 1))
    return most


def need(r, across, high, face):
    """Force in N of all clamps together that holds this blank twice as hard as the cutters push. r: a row of work.csv.
    across: from the stop to the clamps. high: height of the block. face: height on which a clamp touches it. All in mm.
    """
    most = 0.0
    for q in r['cutters'].split():
        c = next(c for c in CUTTERS if c['id'] == q.split(':')[0])
        if (c['id'], r['metal']) not in DEPTHS:
            continue  # drills push down
        above = max(
            (o['reach'] for o in MILLS + FAST if o['dia'] == c['dia'] and o['reach'] < c['reach'] - 1), default=0.0
        )
        f = 2 * press_on(c, r['metal'])
        # friction on both sides, and the height of the clamp, hold the blank down
        most = max(most, f * max(4.0, high - above) / (P['clamp_mu'] * across + face / 2), f / (2 * P['clamp_mu']))
    return most


# --- all programs


def place(block):
    """Fits the blank on the pallet, lying along or across?"""
    x, y, z = block
    return z <= ROOM[2] and (x <= ROOM[0] and y <= ROOM[1] or y <= ROOM[0] and x <= ROOM[1])


def one(job):
    name, part, pieces, metal, text, write, side, other = job
    face, extra = float(side.get('face') or 0), float(side.get('extra') or 0)
    # a program that only takes metal off has none of the line: other is its block
    block, tools = read(text or other)
    raw = block[0], block[1], block[2] + face + extra  # as it stands on the pallet
    row = dict(program=name, part=part, pieces=pieces, metal=metal, x=raw[0], y=raw[1], z=round(raw[2], 3))
    outline = not text or '(OUTLINE' in text
    row |= dict(kind='outline' if outline else 'holes', holes=0, cut_mm3=0, seconds=0, cutters='', passes=0, left_mm3=0, over_mm3=0, hand='', face=f'{face:g}', extra=f'{extra:g}')  # fmt: skip
    if not place(raw):
        return row | dict(hand='too big')
    first = facing(raw, face, metal) if face else []
    if not outline:
        steps, count, hand = drilling(tools, metal, block)
        sec = holes(tools, metal, block)[0]
        for c, *_, s in first:
            sec[c['id']] = sec.get(c['id'], 0.0) + s
        if write and (steps or first):
            to = pathlib.Path(write).parent / 'drilling' / name.split('/', 1)[1].replace('/', '_')
            text = drill_program(steps, hand, raw, part, cuts(first, metal), face)
            to.write_text(text, encoding='ascii', errors='replace')
        return row | dict(holes=count, seconds=round(sum(sec.values()), 1), cutters=' '.join(f'{k}:{v:.1f}' for k, v in sec.items()),
                          hand=f'{len(hand)} of {count}, {hand[0][0]}' if hand else '')  # fmt: skip
    old, gone = np.zeros([len(q) for q in grid(block)[1:]]), 0.0
    steps, new, notes = [], old, [f'(FACE {face:g})'] if face else []
    if text:
        old, what = cut(tools, block), layers(tools, block)
        if side.get('leaves') == '1':  # what the first side has cut through is gone
            import sides

            what = sides.rest(read(other), block, what, text)
            gone = sides.mirrored_map(cut(read(other)[1], block), text)
            notes += [f"(AFTER {side['after'].split('/')[-1]})"]
        if all(k.equals(what[2]) for k in what[0]):  # nothing stays for this side
            if not first:
                return row | dict(hand=DONE)
        else:
            got = plan(what, block, metal, part)
            if not got:
                return row | dict(hand='no cutter reaches it')
            steps, new = got
    h, *_ = grid(block)
    steps = first + [(c, z0 + face, z1 + face, n, lanes, s) for c, z0, z1, n, lanes, s in steps]
    if write:
        (pathlib.Path(write) / name.split('/')[-1]).write_text(
            program(steps, raw, metal, part, notes, ' TURNED' * (not text and is_turned(other))),
            encoding='ascii',
            errors='replace',
        )
    # a cell of the grid on an edge may belong to either program
    edge = np.zeros_like(old, bool)
    for ax in (0, 1):
        for s in (1, -1):
            edge |= abs(np.roll(old, s, ax) - old) > 0.05
    stands = lambda deep: np.maximum(block[2] - gone - deep, 0.0)  # mm of metal in each column when both sides are done
    more = np.where(edge, 0, stands(new) - stands(old))
    by, passes = {}, 0
    for c, _, _, n, _, sec in steps:
        by[c['id']] = by.get(c['id'], 0.0) + sec
        passes += n
    return row | dict(cut_mm3=round(float(new.sum()) * h * h), seconds=round(sum(by.values()), 1), passes=passes,
                      cutters=' '.join(f'{k}:{v:.1f}' for k, v in by.items()),
                      left_mm3=round(float(more[more > 0.05].sum()) * h * h), over_mm3=round(float(-more[more < -0.05].sum()) * h * h))  # fmt: skip


def is_steel(text):
    return steel(read(text)[1])


def jobs(write, every=map, home=HOME):
    """One job for each program of the line. home: the mill whose data/sides.csv says in which order the sides are cut."""
    many = {r['name']: int(r['number']) for q in ('units', 'feeds') for r in table(DESIGN / f'Units/{q}.csv')}
    out = []
    side = {r['program']: r for r in table(home / 'data/sides.csv') if not r['where']}
    own = {}  # part -> its sides that only take metal off, each with its block
    for n, r in side.items():
        if r['block']:
            x, y, z, *t = r['block'].split(':')
            own.setdefault(r['part'], {})[n] = f'(OUTLINE{" TURNED" if t else ""}, BLOCK {x} X {y} X {z})\n'
    parts = [(r, [(n, (DESIGN / 'Outlines' / n).read_text(encoding='ascii', errors='replace')) for n in r['programs'].split()]) for r in table(DESIGN / 'Outlines/index.csv')]  # fmt: skip
    hard = every(is_steel, [t for _, texts in parts for _, t in texts])
    for r, texts in parts:
        metal = 'steel' if any([next(hard) for _ in texts]) else 'soft'
        by = {f'Outlines/{n}': t for n, t in texts}
        out += [(n, r['key'], many.get(r['key'], 1), metal, t, write, side.get(n, {}), by.get(side.get(n, {}).get('after'), '')) for n, t in by.items()]  # fmt: skip
        out += [
            (n, r['key'], many.get(r['key'], 1), metal, '', write, side[n], t) for n, t in own.pop(r['key'], {}).items()
        ]
    grade = {}
    for f in [*sorted(DESIGN.glob('Machines/*/parts.csv')), DESIGN / 'Frame/parts.csv']:
        for r in table(f):
            grade[f.parent.name, r['no']] = r['grade']
    for r in table(DESIGN / 'Programs/index.csv'):
        if not r['program']:
            continue
        g = grade.get((r['machine'], r['part']), 'EN AW')  # drill jigs are aluminium
        metal = 'steel' if re.match(r'S\d|steel|C45|drawn|tool|EN 1\.|stainless', g) else 'soft'
        text = (DESIGN / 'Programs' / r['program']).read_text(encoding='ascii', errors='replace')
        part = f'{r["machine"]}_{r["part"]}'
        out.append(
            (f'Programs/{r["program"]}', part, 1, metal, text, write, side.get(f'Programs/{r["program"]}', {}), '')
        )
        out += [(n, part, 1, metal, '', write, side[n], t) for n, t in own.pop(part, {}).items()]
    return out


def main():
    out, only = HOME / 'proof', set(sys.argv[1:])  # names of programs: the others keep their rows and files
    if (
        '--sides' in only
    ):  # those that data/sides.csv makes different from the programs of the line, and those that it did before
        now = {r['program']: (r['face'], r['extra'], r['leaves']) for r in table(HOME / 'data/sides.csv') if not r['where']}  # fmt: skip
        was = {r['program']: (r['face'], r['extra']) for r in table(HOME / 'data/work.csv')}
        only = {n.split('/')[-1] for n in now.keys() | was.keys() if set(now.get(n, '0')) | set(was.get(n, '0')) != {'0'}}  # fmt: skip
    for d in (out, HOME / 'drilling'):
        d.mkdir(exist_ok=True)
        for old in d.glob('*.nc'):
            if not only or old.name in only:
                old.unlink()
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 12))) as ex:
        J = jobs(str(out), ex.map)
        known = {j[0] for j in J}
        J = [j for j in J if not only or j[0].split('/')[-1] in only]
        J.sort(key=lambda j: -len(j[4]))  # the longest first and one by one, so that nobody waits for them at the end
        rows = [
            q
            for n in (1, 16)
            for q in ex.map(one, [j for j in J if ('(OUTLINE' in (j[4] or '(OUTLINE')) == (n == 1)], chunksize=n)
        ]
    if only:
        old = {r['program']: r for r in table(HOME / 'data/work.csv')}
        rows = [{k: str(v) for k, v in r.items()} for r in rows]
        print('rows that changed:', *(r['program'] for r in rows if old.get(r['program']) != r))
        rows = [r for n, r in (old | {r['program']: r for r in rows}).items() if n in known]
    rows.sort(key=lambda r: r['program'])
    with open(HOME / 'data/work.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    v = lambda r, k: float(r[k] or 0)  # noqa: E731
    good = [r for r in rows if v(r, 'seconds')]
    print(
        f'{len(rows)} programs, {len(good)} for the cell, {sum(v(r, "seconds") * v(r, "pieces") for r in good) / 3600:.0f} h of cutting'
    )
    print('takes too much:', sum(v(r, 'over_mm3') > 5 for r in good), '| leaves metal:', sum(v(r, 'left_mm3') > max(20, 0.03 * v(r, 'cut_mm3')) for r in good if r['kind'] == 'outline'))  # fmt: skip


if __name__ == '__main__':
    main()
