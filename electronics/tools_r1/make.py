"""Makes everything that the board maker and the machines need for R1, and checks it: python make.py

Writes ../R1/made: Gerber X2 of all layers, holes, paste, one placing list for each variant, field.csv, paths.csv, netlist.csv and board.png.
The tracks come from lay.py. Ends with an error if a check fails.
"""

import collections
import csv
import json
import math
import sys

import numpy as np
import shapely
import shapely.geometry as G
from shapely.ops import unary_union as join
from shapely.strtree import STRtree

import lay
from lay import DRILL, HERE, MARKS, RING, c

R1 = HERE.parent / 'R1'
OUT = R1 / 'made'
W, D, RULE = c.W, c.D, {k: float(v) for k, v in c.RULE.items() if v}
EDGE, RULE_GAP = RULE['edge.copper'], RULE['gap.copper']
CLEAR, MASK, PASTE = (
    0.25,
    0.05,
    0.03,
)  # mm: poured ground to other copper; opening of the mask larger than the pad; opening of the stencil smaller
LAYERS = ('top', 'plane', 'supply', 'bottom')
bad = []


def fail(text):
    bad.append(text)


def poly(s):
    if s[0] == 'r':
        return G.box(s[1] - s[3], s[2] - s[4], s[1] + s[3], s[2] + s[4])
    if tuple(s[1:3]) == tuple(s[3:5]):
        return G.Point(s[1], s[2]).buffer(s[5], 16)
    return G.LineString([s[1:3], s[3:5]]).buffer(s[5], 8)


def pieces(g):
    return [
        q
        for p in getattr(g, 'geoms', [g])
        for q in (pieces(p) if hasattr(p, 'geoms') else [p])
        if q.geom_type == 'Polygon' and not q.is_empty
    ]


def tiles(g, size=8.0):
    """Cuts a large area into small ones. Questions about them are answered a hundred times faster."""
    if g.is_empty:
        return []
    a, b, e, d = g.bounds
    if max(e - a, d - b) <= size:
        return pieces(g)
    if e - a > d - b:
        m = (a + e) / 2
        halves = (a - 1, b - 1, m, d + 1), (m, b - 1, e + 1, d + 1)
    else:
        m = (b + d) / 2
        halves = (a - 1, b - 1, e + 1, m), (a - 1, m, e + 1, d + 1)
    return [t for h in halves for t in tiles(shapely.make_valid(shapely.clip_by_rect(g, *h)), size)]


class Copper:
    """All copper of the board: s.items = (net, layer, shape, what). s.fill = poured areas of each layer."""

    def __init__(s):
        s.board = c.board()
        kept = json.loads((R1 / 'tracks.json').read_text(encoding='utf-8'))
        if kept['key'] != lay.key():
            sys.exit('The tracks are older than the circuit. Run: python lay.py')
        s.tracks = kept['tracks']
        s.pads = [(r, pin, net, ('r', x, y, w, h)) for r, pin, net, x, y, w, h in c.pads(s.board.parts)]
        s.pads += [
            (f'P{n}', '1', c.FIELD.get(n, ''), ('s', *c.field(n), *c.field(n), RULE['field.pad'] / 2))
            for n in range(1, 65)
        ]
        s.lines = [
            (net, LAYERS.index(t[0]), ('s', *t[1:])) for net, ts in kept['tracks'].items() for t in ts if t[0] != 'via'
        ]
        s.vias = [(net, t[1], t[2]) for net, ts in kept['tracks'].items() for t in ts if t[0] == 'via']
        s.heat = lay.heat_holes(s.board.parts)
        s.vias += [('GND', x, y) for x, y in s.heat]
        s.pour()

    def pour(s):
        rim = G.box(-W / 2, -D / 2, W / 2, D / 2).buffer(-EDGE - 0.02, join_style=2)
        screws = join([G.Point(p).buffer(c.HOLE[1] / 2 + 0.2, 32) for p in c.HOLES])
        marks = join([G.Point(p).buffer(1.6, 32) for p in MARKS])
        s.fill = {}
        for q in (0, 3):  # ground on the outer layers
            other = [poly(sh).buffer(CLEAR, 4) for net, k, sh in s.lines if k == q and net != 'GND']
            other += [G.Point(x, y).buffer(RING / 2 + CLEAR, 4) for net, x, y in s.vias if net != 'GND']
            spokes = []
            if q == 0:
                for ref, pin, net, sh in s.pads:
                    p = poly(sh)
                    if net != 'GND':
                        other.append(p.buffer(CLEAR, 4))
                    elif (
                        not (pin == '9' and ref[0] == 'U') and ref[0] != 'P'
                    ):  # four spokes, so that both ends of a part melt at the same time
                        other.append(p.buffer(0.25, 4))
                        x, y = p.centroid.x, p.centroid.y
                        a, b, e, d = p.bounds
                        w = min(0.5, 0.8 * min(e - a, d - b)) / 2
                        spokes += [G.box(a - 0.4, y - w, e + 0.4, y + w), G.box(x - w, b - 0.4, x + w, d + 0.4)]
                other.append(marks)
            solid = join(
                [poly(sh).buffer(CLEAR, 4) for net, k, sh in s.lines if k == q and net != 'GND']
                + [G.Point(x, y).buffer(RING / 2 + CLEAR, 4) for net, x, y in s.vias if net != 'GND']
            )
            solid = join(
                [solid] + [poly(p[3]).buffer(CLEAR, 4) for p in s.pads if q == 0 and p[2] != 'GND'] + [marks] * (q == 0)
            )
            f = rim.difference(join(other)).difference(screws)
            if spokes:
                f = f.union(join(spokes).difference(solid)).intersection(rim).difference(screws)
            f = f.buffer(-0.1, 2).buffer(0.1, 2)
            s.fill[q] = [('GND', g) for g in pieces(f) if g.area > 0.6]
        s.tie()
        holes = join([G.Point(x, y).buffer(RING / 2 + 0.2, 4) for net, x, y in s.vias if net != 'GND'])
        s.fill[1] = [
            ('GND', g) for g in pieces(rim.difference(screws).difference(holes)) if g.area > 0.6
        ]  # crumbs between holes are left out
        s.fill[2] = [(net, g) for net in c.ZONES for g, _ in lay.zone(net, s.tracks, s.ties)]

    def tie(s):
        """Holes that join the poured ground of the outer layers to the plane, 5 mm apart, and two in every island that has room."""
        keep = [G.Point(x, y) for _, x, y in s.vias]
        tree = STRtree(keep)
        inpad = STRtree([poly(p[3]).buffer(RING / 2 + (0.05 if p[2] == 'GND' else 0.2), 4) for p in s.pads])
        deep = {q: STRtree([t for _, g in s.fill[q] for t in tiles(g.buffer(-RING / 2 - 0.02, 2))]) for q in (0, 3)}
        lines = {
            q: STRtree([poly(sh).buffer(RING / 2 + 0.2, 4) for n, k, sh in s.lines if k == q and n != 'GND'])
            for q in (0, 2, 3)
        }
        mine = []

        grid = [(-W / 2 + 0.5 * i, -D / 2 + 0.5 * j) for i in range(1, int(2 * W)) for j in range(1, int(2 * D))]
        pts = shapely.points(np.array(grid))
        hit = lambda t, **how: np.isin(np.arange(len(grid)), t.query(pts, **how)[0])  # noqa: E731
        room = ~hit(inpad, predicate='intersects') & ~hit(tree, predicate='dwithin', distance=0.85)
        for t in lines.values():
            room &= ~hit(t, predicate='intersects')
        room &= [
            abs(x) <= W / 2 - EDGE - 0.4
            and abs(y) <= D / 2 - EDGE - 0.4
            and all(math.dist((x, y), h) >= c.HOLE[1] / 2 + 0.6 for h in c.HOLES)
            and all(math.dist((x, y), m) >= 2 for m in MARKS)
            for x, y in grid
        ]
        over = {q: room & hit(deep[q], predicate='intersects') for q in (0, 3)}
        free = [g for g, a, b in zip(grid, over[0], over[3]) if a and b]
        cell = collections.defaultdict(list)

        def far(x, y, d):
            i, j = int(x // 5), int(y // 5)
            return all(math.dist((x, y), m) > d for a in (-1, 0, 1) for b in (-1, 0, 1) for m in cell[i + a, j + b])

        def put(x, y):
            mine.append((x, y))
            cell[int(x // 5), int(y // 5)].append((x, y))

        for g in free:
            if far(*g, 5.0):
                put(*g)
        near = STRtree(pts)
        ground = [(x, y) for n, x, y in s.vias if n == 'GND']
        for q in (0, 3):
            for _, f in s.fill[q]:
                have = int(shapely.intersects_xy(f, *np.array(mine + ground).T).sum())
                for i in near.query(f, 'contains') if have < 2 else ():
                    x, y = grid[i]
                    if have >= 2:
                        break
                    if over[q][i] and far(x, y, 0.95):
                        put(x, y)
                        have += 1
        s.ties = mine
        s.vias += [('GND', x, y) for x, y in mine]
        # islands that no hole of the ground reaches well hang in the air: away with them
        for q in (0, 3):
            hold = STRtree([G.Point(x, y).buffer(RING / 2 - 0.15) for n, x, y in s.vias if n == 'GND'])
            s.fill[q] = [(n, g) for n, g in s.fill[q] if len(hold.query(g, 'intersects'))]

    def shapes(s):
        out = [(net or f'{r}.{p}', 0, poly(sh), f'{r}.{p}') for r, p, net, sh in s.pads]
        out += [(net, q, poly(sh), 'track') for net, q, sh in s.lines]
        out += [(net, q, G.Point(x, y).buffer(RING / 2, 16), 'via') for net, x, y in s.vias for q in range(4)]
        return out + [
            (net, q, t, f'area {i}') for q in range(4) for i, (net, g) in enumerate(s.fill[q]) for t in tiles(g)
        ]


# --- checks -------------------------------------------------------------------------------------------------------


def check(s):
    items = s.shapes()
    root = list(range(len(items)))

    def top(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    least = {}
    for q in range(4):
        at = [i for i, it in enumerate(items) if it[1] == q]
        shapes = [items[i][2] for i in at]
        tree = STRtree(shapes)
        a, b = tree.query(shapes, predicate='dwithin', distance=RULE_GAP + 0.1)
        for i, j in zip(a, b):
            if i < j:
                m, n = items[at[i]], items[at[j]]
                if m[0] == n[0]:
                    if m[2].intersects(n[2]):
                        root[top(at[i])] = top(at[j])
                else:
                    d = m[2].distance(n[2])
                    least[q] = min(least.get(q, 9), d)
                    if d < RULE_GAP - 1e-4:
                        fail(
                            f'gap {d:.3f} mm on {LAYERS[q]} between {m[0]} ({m[3]}) and {n[0]} ({n[3]}) at {m[2].centroid.x:.1f}, {m[2].centroid.y:.1f}'
                        )
        rim = G.box(-W / 2, -D / 2, W / 2, D / 2).buffer(-EDGE + 1e-3, join_style=2)
        for sh, i in zip(shapes, at):
            if not rim.contains(sh):
                fail(f'{items[i][0]} {items[i][3]} on {LAYERS[q]} is too near to the edge')
    whole = {}  # the tiles of an area belong together
    for i, it in enumerate(items):
        if it[3].startswith('area'):
            root[top(i)] = top(whole.setdefault((it[1], it[3]), i))
    vias = collections.defaultdict(list)
    for i, it in enumerate(items):
        if it[3] == 'via':
            vias[it[0], round(it[2].centroid.x, 3), round(it[2].centroid.y, 3)].append(i)
    for v in vias.values():
        for i in v[1:]:
            root[top(i)] = top(v[0])
    nets = collections.defaultdict(set)
    for i, it in enumerate(items):
        if it[3] not in ('track', 'via'):
            nets[it[0]].add(top(i))
    apart = {n: len(v) for n, v in nets.items() if len(v) > 1}
    lost = collections.defaultdict(list)
    for n in apart:
        groups = collections.defaultdict(list)
        for i, it in enumerate(items):
            if it[0] == n and it[3] not in ('track', 'via'):
                groups[top(i)].append(it[3])
        for g in sorted(groups.values(), key=len)[:-1]:
            lost[n].append(' '.join(g[:4]))
        fail(f'net {n} is in {apart[n]} pieces: ' + '; '.join(lost[n][:3]))
    pts = np.array([(x, y) for _, x, y in s.vias])
    d = shapely.distance(shapely.points(pts)[:, None], shapely.points(pts)[None, :])
    np.fill_diagonal(d, 9)
    if d.min() - DRILL < 0.25 - 1e-6:
        fail(f'holes only {d.min() - DRILL:.2f} mm apart')
    warm = {(round(x, 3), round(y, 3)) for x, y in s.heat}
    tree = STRtree([poly(p[3]) for p in s.pads])
    for n, x, y in s.vias:
        if (round(x, 3), round(y, 3)) not in warm and len(tree.query(G.Point(x, y).buffer(DRILL / 2), 'intersects')):
            fail(f'hole of {n} at {x}, {y} stands in a pad')
    for x, y in c.HOLES:
        h = G.Point(x, y).buffer(c.HOLE[1] / 2)
        for n, q, sh, what in items:
            if sh.intersects(h):
                fail(f'{n} {what} on {LAYERS[q]} is under the screw at {x}, {y}')
    field = {p[0]: p[3][1:3] for p in s.pads if p[0][0] == 'P'}
    for n in range(1, 65):
        want = (
            RULE['field.x1'] if n <= 32 else RULE['field.x2'],
            RULE['field.y1'] + ((n - 1) % 32) * RULE['field.pitch'],
        )
        if math.dist(field[f'P{n}'], want) > 1e-3:
            fail(f'test pad {n} is not at its place')
    fr = c.frames(s.board.parts, 0.1)
    boxes = {k: G.box(*v) for k, v in fr.items()}
    names = list(boxes)
    tree = STRtree(list(boxes.values()))
    for i, k in enumerate(names):
        for j in tree.query(boxes[k], 'overlaps'):
            if i < j and boxes[k].intersection(boxes[names[j]]).area > 1e-6:
                fail(f'{k} and {names[j]} overlap')
        x0, y0, x1, y1 = fr[k]
        lim = 0.0 if k[0] == 'J' else RULE['edge.part']
        if min(x0 + W / 2, W / 2 - x1, y0 + D / 2, D / 2 - y1) < lim - 0.1 - 1e-6:
            fail(f'{k} is too near to the edge')
        for n in range(1, 65):
            if boxes[k].intersects(G.Point(c.field(n)).buffer(RULE['field.pad'] / 2 + 0.1)):
                fail(f'{k} covers the test pad {n}')
        for m in MARKS:
            if boxes[k].intersects(G.Point(m).buffer(1.5)):
                fail(f'{k} covers a mark')
    for m in MARKS:
        for n, q, sh, what in items:
            if q == 0 and sh.intersects(G.Point(m).buffer(1.499)):
                fail(f'{n} {what} is in the free circle of a mark')
    plane = [g for _, g in s.fill[1]]
    big = max(g.area for g in plane)
    if len([g for g in plane if g.area > 1.0]) != 1:
        fail(f'the plane of 0 V is in {len(plane)} pieces')
    return least, big / (W * D)


def paths(s):
    """For each net that carries power: the narrowest track on the best way between its large pads, the length of that way, and the holes in parallel to the planes."""
    out = []
    kind = {p['ref']: p['kind'] for p in s.board.parts}
    planes = {'GND', *c.ZONES}
    for net, want in sorted(c.WIDE.items()):
        nodes = [(p[0] + '.' + p[1], 0, poly(p[3]), 99.0, 0.0) for p in s.pads if p[2] == net]
        nodes += [('track', q, poly(sh), 2 * sh[5], math.dist(sh[1:3], sh[3:5])) for n, q, sh in s.lines if n == net]
        nodes += [
            ('via', q, G.Point(x, y).buffer(RING / 2), 0.0, 0.0) for n, x, y in s.vias if n == net for q in (0, 3)
        ]
        heavy = [
            i
            for i, n in enumerate(nodes)
            if n[0] not in ('track', 'via') and (kind.get(n[0].split('.')[0], 'x') in lay.HEAVY or n[0][0] == 'J')
        ]
        if len(heavy) < 2:
            continue
        tree = STRtree([n[2] for n in nodes])
        near = {
            i: [int(j) for j in tree.query(n[2], 'intersects') if j != i and nodes[j][1] == n[1]]
            for i, n in enumerate(nodes)
        }
        for i, n in enumerate(nodes):
            if n[0] == 'via':
                near[i] += [
                    j
                    for j, m in enumerate(nodes)
                    if m[0] == 'via' and j != i and m[2].centroid.distance(n[2].centroid) < 1e-6
                ]
        import heapq

        best = {heavy[0]: (99.0, 0.0)}  # widest way first, then the shortest
        heap = [(-99.0, 0.0, heavy[0])]
        done = set()
        while heap:
            w, far, i = heapq.heappop(heap)
            if i in done:
                continue
            done.add(i)
            for j in near[i]:
                v = min(-w, nodes[j][3]) if nodes[j][0] != 'via' else -w
                g = far + nodes[j][4]
                if j not in best or (v, -g) > (best[j][0], -best[j][1]):
                    best[j] = (v, g)
                    heapq.heappush(heap, (-v, g, j))
        got = [best.get(i, (0, 0)) for i in heavy[1:]]
        out.append(
            [
                net,
                want,
                round(min(g[0] for g in got), 3),
                round(max(g[1] for g in got), 1),
                sum(1 for n in nodes if n[0] == 'via') // 2,
            ]
        )
    near = collections.Counter()
    for net in sorted(planes):  # holes that lead from each large pad to its plane
        ways = [n for n in s.lines if n[0] == net]
        holes = [(x, y) for n, x, y in s.vias if n == net]
        for ref, pin, n, sh in s.pads:
            if n != net or kind.get(ref, 'P') not in lay.HEAVY and ref[0] != 'J':
                continue
            blob = poly(sh)
            for _ in range(60):
                more = join([blob] + [poly(t[2]) for t in ways if t[1] == 0 and poly(t[2]).intersects(blob)])
                if more.area < blob.area + 1e-6:
                    break
                blob = more
            k = sum(blob.intersects(G.Point(h).buffer(RING / 2)) for h in holes)
            near[f'{net} {ref}.{pin}'] = k
    return out, near


def loads(parts):
    """Which machine places a kind, and in which load and lane its reel lies. The same for all variants."""
    n8, n12, big, pocket, out = [], [], [], [], {}
    count = collections.Counter(p['kind'] for p in c.board().parts)
    for k in sorted(parts, key=lambda k: -count[k]):
        r = parts[k]
        if not count[k]:
            continue
        x, y = c.LAND[c.KIND[k][1]][1] if k in c.KIND else (0, 0)
        tape, high = r['tape_mm'], float(r['height_mm'])
        small = high <= RULE['N08.high'] and max(x, y) <= RULE['N08.x'] and min(x, y) <= RULE['N08.y']
        if tape == '8' and small:
            n8.append(k)
        elif tape == '12' and small:
            n12.append(k)
        elif tape in ('tray', 'tube'):
            pocket.append(k)
        else:
            big.append(k)
        if high > RULE['N21.high'] or max(x, y) > RULE['N21.x'] or float(r['mass_g']) > RULE['N21.gram']:
            fail(f'{k} is too large or too heavy for N21')
    for i, k in enumerate(n8):
        out[k] = ('N08', i // int(RULE['N08.lanes8']) + 1, f'8 mm lane {i % int(RULE["N08.lanes8"]) + 1}')
    for i, k in enumerate(n12):
        out[k] = ('N08', i // int(RULE['N08.lanes12']) + 1, f'12 mm lane {i % int(RULE["N08.lanes12"]) + 1}')
    lanes = [(1, 12), (2, 16), (3, 16), (4, 24), (5, 24), (6, 44)]  # design/Modules/N21/lanes.csv
    used = collections.defaultdict(set)
    for k in big:
        pocket_mm = c.LAND[c.KIND[k][1]][1][0] + 0.4  # a tape of 24 mm has room for 20.1 mm, one of 44 mm for 35 mm
        w = {'NO DATA': 24 if pocket_mm <= 20.1 else 44}.get(parts[k]['tape_mm']) or int(parts[k]['tape_mm'])
        load, lane = next(((n, i) for n in range(1, 9) for i, m in lanes if m == w and i not in used[n]), (9, 0))
        used[load].add(lane)
        out[k] = ('N21', load, f'lane {lane} ({w} mm)')
    for i, k in enumerate(pocket):
        out[k] = ('N21', 1, f'pocket {i + 1}')
    if max(v[1] for v in out.values() if v[0] == 'N08') > RULE['N08.loads']:
        fail('too many kinds for N08')
    if max(v[1] for v in out.values() if v[0] == 'N21') > RULE['N21.loads']:
        fail('too many kinds for N21')
    if len(pocket) > RULE['N21.pockets']:
        fail('too many kinds for the pocket plate')
    return out


# --- Gerber -------------------------------------------------------------------------------------------------------


def num(v):
    return str(int(round(v * 1e6)))


class Gerber:
    def __init__(s, what, dark=True):
        s.head = [
            '%TF.GenerationSoftware,Assembler,make.py,1*%',
            '%TF.SameCoordinates,Original*%',
            f'%TF.FileFunction,{what}*%',
            f'%TF.FilePolarity,{"Positive" if dark else "Negative"}*%',
            '%FSLAX46Y46*%',
            '%MOMM*%',
        ]
        s.tools, s.body, s.now = {}, [], None

    def tool(s, shape):
        shape = tuple(round(v, 4) if i else v for i, v in enumerate(shape))
        s.tools.setdefault(shape, 10 + len(s.tools))
        if s.now != shape:
            s.body.append(f'D{s.tools[shape]}*')
            s.now = shape

    def flash(s, shape, x, y):
        s.tool(shape)
        s.body.append(f'X{num(x)}Y{num(y)}D03*')

    def line(s, x0, y0, x1, y1, w):
        s.tool(('C', w))
        s.body += [f'X{num(x0)}Y{num(y0)}D02*', f'X{num(x1)}Y{num(y1)}D01*']

    def area(s, g):
        """An area with holes becomes simple pieces without holes, so that nothing depends on the order."""
        for piece in simple(g):
            pts = list(piece.exterior.coords)
            s.body += [
                'G36*',
                f'X{num(pts[0][0])}Y{num(pts[0][1])}D02*',
                *[f'X{num(x)}Y{num(y)}D01*' for x, y in pts[1:]],
                'G37*',
            ]

    def text(s):
        ad = [f'%ADD{n}{k[0]},{"X".join(f"{v:.4f}" for v in k[1:])}*%' for k, n in s.tools.items()]
        return '\n'.join([*s.head, *ad, '%LPD*%', 'G01*', *s.body, 'M02*']) + '\n'


def simple(g):
    if g.is_empty:
        return []
    if g.geom_type != 'Polygon':
        return [p for h in g.geoms if h.geom_type in ('Polygon', 'MultiPolygon') for p in simple(h)]
    if not g.interiors:
        return [g]
    a, b, e, d = g.bounds
    xs = sorted(h.centroid.x for h in g.interiors)
    x = xs[len(xs) // 2]  # cut through the middle of a hole. The halves overlap by a hair
    return simple(g.intersection(G.box(a - 1, b - 1, x + 0.002, d + 1))) + simple(
        g.intersection(G.box(x - 0.002, b - 1, e + 1, d + 1))
    )


STROKE = {  # letters of the print, on a grid of 4 x 6
    '0': '0006464000', '1': '143020', '2': '064644020040', '3': '0646400003430', '4': '4046 0602 0242', '5': '4606034340000', '6': '46060040430300', '7': '064620', '8': '0006464000 0343', '9': '40460603430',
    'J': '46401000 0002', 'R': '000646430300 0340', 'V': '062046', 'A': '002640 1333', 'L': '060040', 'S': '4606034340 0040', 'D': '000626424020 0020', 'I': '2620', 'O': '0006464000', 'G': '46060040432 3', 'N': '00064046',
    'B': '0006 0636 3633 0343 4340 4000', 'U': '06004046', 'P': '0006464303', 'M': '000624464 640', 'E': '46060040 0333', 'X': '0046 0640', '+': '2125 0343', '-': '0343', '/': '0046', '.': '2021', ' ': '',
}  # fmt: skip


def write_text(g, text, x, y, size=1.0, turn=0, w=0.15):
    u0 = -len(text) * 0.85 * size / 2
    for i, ch in enumerate(text):
        for stroke in STROKE.get(ch, '').split():
            pts = [(int(stroke[k]), int(stroke[k + 1])) for k in range(0, len(stroke) - 1, 2)]
            for (a, b), (e, f) in zip(pts, pts[1:]):
                p = c.turned(u0 + (i * 0.85 + a * 0.15) * size, (b / 6 - 0.5) * size, turn)
                q = c.turned(u0 + (i * 0.85 + e * 0.15) * size, (f / 6 - 0.5) * size, turn)
                g.line(x + p[0], y + p[1], x + q[0], y + q[1], w)


def write(name, text):
    (OUT / name).write_text(text, encoding='utf-8', newline='\n')


def table(name, head, rows):
    with open(OUT / name, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([head, *rows])


NAMES = {
    'J1': 'POWER',
    'J2': 'BUS',
    'J3': 'L1 L2',
    'J4': 'L3 L4',
    'J5': 'S1 S2',
    'J6': 'S3 S4',
    'J7': 'A1 A2',
    'J8': 'A3 A4',
    'J9': 'A5 A6',
    'J10': 'A7 A8',
    'J11': 'A9 A10',
}
NAMES |= {f'J{12 + k}': f'I{4 * k + 1}-{4 * k + 4}' for k in range(8)}


def gerbers(s):
    cu = [Gerber('Copper,L1,Top'), Gerber('Copper,L2,Inr'), Gerber('Copper,L3,Inr'), Gerber('Copper,L4,Bot')]
    mask, back, paste, silk, edge = (
        Gerber('Soldermask,Top', False),
        Gerber('Soldermask,Bot', False),
        Gerber('Paste,Top'),
        Gerber('Legend,Top'),
        Gerber('Profile,NP'),
    )
    for q in range(4):
        for _, g in s.fill[q]:
            cu[q].area(g)
        for _, x, y in s.vias:
            cu[q].flash(('C', RING), x, y)
    for _, q, sh in s.lines:
        cu[q].line(*sh[1:5], 2 * sh[5])
    for ref, pin, net, sh in s.pads:
        if sh[0] == 's':
            cu[0].flash(('C', 2 * sh[5]), sh[1], sh[2])
            mask.flash(('C', 2 * sh[5] + 2 * MASK), sh[1], sh[2])
            continue
        w, h = 2 * sh[3], 2 * sh[4]
        cu[0].flash(('R', w, h), sh[1], sh[2])
        mask.flash(('R', w + 2 * MASK, h + 2 * MASK), sh[1], sh[2])
        if pin == '9' and ref[0] == 'U' and w * h > 6:  # six windows of paste between the holes, about half of the pad
            for u in (-0.75, 0.75) if w < h else (-1.1, 0, 1.1):
                for v in (-1.1, 0, 1.1) if w < h else (-0.75, 0.75):
                    paste.flash(('R', 0.85, 0.75), sh[1] + u, sh[2] + v)
        else:
            paste.flash(('R', w - 2 * PASTE, h - 2 * PASTE), sh[1], sh[2])
    for m in MARKS:
        cu[0].flash(('C', 1.0), *m)
        mask.flash(('C', 3.0), *m)
    for x, y in c.HOLES:
        mask.flash(('C', c.HOLE[0]), x, y)
        back.flash(('C', c.HOLE[0]), x, y)
    box = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2), (-W / 2, -D / 2)]
    for a, b in zip(box, box[1:]):
        edge.line(*a, *b, 0.1)
    clear = STRtree(
        [poly(p[3]).buffer(0.25) for p in s.pads] + [G.Point(h).buffer(c.HOLE[0] / 2 + 0.3) for h in c.HOLES]
    )
    for p in s.board.parts:  # a dot at pin 1 of everything that has a right way round, a name at every socket
        if p['ref'][0] in 'UTDHBJ':
            pin, x, y, w, h = c.LAND[p['shape']][0][0]
            for u, v in ((x - w / 2 - 0.45, y), (x, y + h / 2 + 0.45), (x, y - h / 2 - 0.45), (x + w / 2 + 0.45, y)):
                a, b = c.turned(u, v, p['turn'])
                a, b = p['x'] + a, p['y'] + b
                if (
                    abs(a) < W / 2 - 0.5
                    and abs(b) < D / 2 - 0.5
                    and not len(clear.query(G.Point(a, b).buffer(0.2), 'intersects'))
                ):
                    silk.flash(('C', 0.4), a, b)
                    break
        if p['ref'][0] == 'J':
            write_text(silk, f'{p["ref"]} {NAMES[p["ref"]]}', p['x'], p['y'], 1.6, p['turn'] % 180, 0.2)
    for n in (1, 8, 16, 24, 32, 33, 40, 48, 56, 64):
        x, y = c.field(n)
        write_text(silk, str(n), x + (-2.2 if n <= 32 else 2.2), y, 1.0)
    write_text(silk, 'R1 RAIL BOARD', 32, -13.9 + 10.6, 1.6, 0, 0.2)
    drill = {DRILL: [(x, y) for _, x, y in s.vias], c.HOLE[0]: c.HOLES}
    files = {
        'top_copper': cu[0],
        'inner1_ground': cu[1],
        'inner2_supply': cu[2],
        'bottom_copper': cu[3],
        'top_mask': mask,
        'bottom_mask': back,
        'top_paste': paste,
        'top_silk': silk,
        'edge': edge,
    }
    for n, g in files.items():
        write(f'{n}.gbr', g.text())
    sizes = sorted(drill)
    rows = [
        row for i, d in enumerate(sizes) for row in [f'T{i + 1}', *[f'X{x:.3f}Y{y:.3f}' for x, y in sorted(drill[d])]]
    ]
    write(
        'holes.drl',
        '\n'.join(
            [
                'M48',
                '; #@! TF.FileFunction,MixedPlating,1,4',
                f'; holes of {DRILL} mm are plated and covered by the mask, holes of {c.HOLE[0]} mm are not plated',
                'METRIC,TZ',
                *[f'T{i + 1}C{d:.3f}' for i, d in enumerate(sizes)],
                '%',
                'G05',
                'G90',
                *rows,
                'M30',
            ]
        )
        + '\n',
    )
    return {d: len(v) for d, v in drill.items()}


def picture(s, name, variant):
    """The finished board from above, drawn from the same shapes as the Gerber files."""
    from PIL import Image, ImageDraw, ImageFont

    k = 12
    im = Image.new('RGB', (int(W * k), int(D * k)), (22, 84, 54))
    d = ImageDraw.Draw(im)
    P = lambda x, y: ((x + W / 2) * k, (D / 2 - y) * k)  # noqa: E731

    def area(g, col):
        for p in pieces(g):
            d.polygon([P(*q) for q in p.exterior.coords], fill=col)

    def rect(x0, y0, x1, y1, col, line=None):
        d.rectangle([*P(x0, y1), *P(x1, y0)], fill=col, outline=line)

    for _, g in s.fill[0]:
        for p in simple(g):
            area(p, (30, 104, 66))
    for _, q, sh in s.lines:
        if q == 0:
            area(poly(sh), (44, 128, 82))
    for _, x, y in s.vias:
        d.ellipse([*P(x - 0.3, y + 0.3), *P(x + 0.3, y - 0.3)], fill=(44, 128, 82))
        d.ellipse([*P(x - 0.12, y + 0.12), *P(x + 0.12, y - 0.12)], fill=(18, 62, 40))
    for _, _, _, sh in s.pads:
        area(poly(sh), (196, 200, 204))
    for m in MARKS:
        d.ellipse([*P(m[0] - 1.5, m[1] + 1.5), *P(m[0] + 1.5, m[1] - 1.5)], fill=(196, 178, 120))
        d.ellipse([*P(m[0] - 0.5, m[1] + 0.5), *P(m[0] + 0.5, m[1] - 0.5)], fill=(236, 226, 190))
    for x, y in c.HOLES:
        r = c.HOLE[0] / 2
        d.ellipse([*P(x - r, y + r), *P(x + r, y - r)], fill=(255, 255, 255))
    font = ImageFont.load_default(size=15)
    big = ImageFont.load_default(size=22)
    tone = {
        'R': (28, 28, 30),
        'C': (176, 142, 100),
        'H': (232, 226, 210),
        'U': (36, 36, 40),
        'T': (40, 40, 44),
        'D': (44, 44, 48),
        'F': (54, 92, 60),
        'L': (70, 70, 74),
        'J': (238, 236, 226),
        'B': (214, 216, 220),
    }
    for p in s.board.parts:
        if p['block'] not in c.FIT[variant]:
            continue
        bx, by = c.LAND[p['shape']][1]
        bx, by = (by, bx) if p['turn'] % 180 else (bx, by)
        a = p['ref'][0]
        rect(p['x'] - bx / 2, p['y'] - by / 2, p['x'] + bx / 2, p['y'] + by / 2, tone[a], (12, 12, 14))
        if a == 'J':
            for pin, u, v, w, h in c.LAND[p['shape']][0]:
                if pin[0] != 'T':
                    u, v = c.turned(u, v * 0.32, p['turn'])
                    rect(p['x'] + u - 0.9, p['y'] + v - 0.9, p['x'] + u + 0.9, p['y'] + v + 0.9, (60, 60, 60))
            d.text(P(p['x'], p['y']), p['ref'], font=big, fill=(180, 30, 30), anchor='mm')
        elif max(bx, by) > 2.4:
            d.text(
                P(p['x'], p['y']), p['ref'], font=font, fill=(235, 235, 235) if a != 'B' else (20, 20, 20), anchor='mm'
            )
    im.save(OUT / name, optimize=True)


def main():
    OUT.mkdir(exist_ok=True)
    s = Copper()
    least, share = check(s)
    parts = {r['kind']: r for r in csv.DictReader(open(R1 / 'parts.csv', encoding='utf-8')) if r['group'] == 'board'}
    for p in s.board.parts:
        if p['kind'] not in parts:
            fail(f'{p["ref"]} of the kind {p["kind"]} is not in parts.csv')
    place = loads(parts)
    for v in c.FIT:
        rows = [
            (*place[p['kind']], p['ref'], p['kind'], parts[p['kind']]['value'], p['x'], p['y'], p['turn'])
            for p in s.board.parts
            if p['block'] in c.FIT[v]
        ]
        table(
            f'place_{v}.csv',
            ('machine', 'load', 'lane', 'ref', 'kind', 'value', 'x_mm', 'y_mm', 'turn_deg'),
            sorted(rows),
        )
    table(
        'netlist.csv',
        ('net', 'ref', 'pin', 'kind', 'x_mm', 'y_mm', 'variants'),
        sorted(
            (
                net,
                r,
                pin,
                next((p['kind'] for p in s.board.parts if p['ref'] == r), 'test pad'),
                sh[1],
                sh[2],
                ' '.join(
                    v
                    for v in c.FIT
                    if r[0] == 'P' or next(p['block'] for p in s.board.parts if p['ref'] == r) in c.FIT[v]
                ),
            )
            for r, pin, net, sh in s.pads
            if net
        ),
    )
    links = {b: a for a, b in c.LINKS}
    known = {
        'L24IN': '24 V electronics, before the protection',
        'S24IN': '24 V switched, before the protection',
        'TYPE': '10 kOhm to 0 V says: this is an R1',
        'TERM': 'end of the 100 Ohm resistor of the bus',
    }
    known |= {
        'DI': 'input for 24 V, before its resistor',
        'AI': 'analog input at the plug',
        'AO': 'current output at the plug',
    }
    sort = (
        lambda n: known.get(n)
        or known.get(n[:2])
        or {'S': 'output, cut by a stop', 'L': 'output'}.get(n[:1] * (n[1:2].isdigit() and n[2:] in ('A', 'B')), '')
    )  # noqa: E731
    there = {v: {n for p in s.board.parts if p['block'] in c.FIT[v] for n in p['nets'].values()} for v in ('M', 'N')}
    rows = []
    for n in range(1, 65):
        net = c.FIELD.get(n, '')
        m, other = net if net in there['M'] else '', links.get(net) or (net if net in there['N'] else '')
        rows.append(
            (
                n,
                m,
                other,
                *c.field(n),
                sort(m or other) + (f'. Board N: {sort(other)}, through 1.5 kOhm' if net in links else ''),
            )
        )
    table('field.csv', ('pad', 'net_M', 'net_N', 'x_mm', 'y_mm', 'use'), rows)
    way, near = paths(s)
    table(
        'paths.csv',
        ('net', 'asked_mm', 'narrowest_mm', 'length_mm', 'holes'),
        way + [(k, '', '', '', v) for k, v in sorted(near.items())],
    )
    holes = gerbers(s)
    picture(s, 'board.png', 'MV')
    picture(s, 'board_N.png', 'N')
    print(
        f'{len(s.board.parts)} places for parts, {len(s.lines)} tracks, {len(s.vias)} holes of which {len(s.ties)} tie the ground, plane of 0 V covers {100 * share:.0f} % of the board'
    )
    print('smallest gaps:', ', '.join(f'{LAYERS[q]} {v:.3f} mm' for q, v in sorted(least.items())), '| holes:', holes)
    print('loads:', {m: max(v[1] for v in place.values() if v[0] == m) for m in ('N08', 'N21')})
    for w in way:
        if w[2] < 0.49 * w[1]:
            fail(f'the track of {w[0]} is only {w[2]} mm wide, {w[1]} mm asked')
    for k, v in near.items():
        if v == 0 and k.split()[0] != 'GND':
            fail(f'{k} has no hole to its plane')
    rows = [
        ('net pieces', 'every net is one piece', sum(b.startswith('net ') for b in bad)),
        ('gaps', f'at least {RULE_GAP} mm', sum(b.startswith('gap') for b in bad)),
        ('all checks', 'none may fail', len(bad)),
    ]
    table('checks.csv', ('check', 'limit', 'failures'), rows)
    print(f'{len(bad)} failures' if bad else 'all checks passed')
    for b in bad[:40]:
        print('  FAIL', b)
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
