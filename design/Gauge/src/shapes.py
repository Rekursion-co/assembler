"""True shapes of the made parts of the line and of its own cells, for the gauge cell. Writes data/part_shapes.csv and data/shape_of.csv.

python design/Gauge/src/shapes.py [--solids <folder>] [--check | --test]. A shape is a stack of flat layers along one axis with round holes in all
three directions, measured in mm from its lowest corner as on its drawing. Equal shapes stand in the table once.

Parts of the machines and the frame come from their boxes and hole tables. Brackets, drive parts, slides, units and holders come from
their solids, which are not in the repository: --solids names the design folder in which rebuild.sh has made them. A solid counts only if its size and volume
are those of the lists in this repository, so an old one is noticed. Without --solids the saved shapes of these parts are kept, as long as the lists still
name the same size and volume. Reading a solid needs FreeCAD's Python, see design/rebuild.sh.
"""

import sys

if '--read' in sys.argv:  # in FreeCAD's Python. Its start-up removes names that were imported before it
    import FreeCAD  # noqa: F401
    import Part

import collections as C
import csv
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import sys  # noqa: F811
import tempfile

import shapely
import shapely.affinity
import shapely.geometry as G
from shapely.ops import unary_union

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
SHAPES, NAMES = HOME / 'data/part_shapes.csv', HOME / 'data/shape_of.csv'
CELLS = 'Motors', 'Mill', 'Lathe', 'Gauge', 'Linear'
FREECAD = os.environ.get('FREECAD_PYTHON', 'C:/Program Files/FreeCAD 26.3/bin/python.exe')
FINE = 0.02  # mm, a round outline is kept as straight pieces that leave it by no more
DENSE = {'steel': 7.85, 'aluminium': 2.7}


def rd(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: float(r['value']) for r in rd('Gauge/inputs/process.csv')}


# --- a body: layers along the axis k, and holes. Everything from the lowest corner


def whole(holes, sinks):
    """The cone of a countersink ends a little before the bore begins, because its angle is not quite 90 degrees. Such a skin is no metal."""
    out = list(holes)
    for k, x, y, at, way, big, small in sinks:
        own = sorted((h for h in out if h[0] == k and abs(h[1] - x) + abs(h[2] - y) < 0.03 and abs(h[5] - small) < 0.03), key=lambda h: h[3])  # fmt: skip
        for a, b in zip(own, own[1:]):
            if 0 < b[3] - a[4] < 0.3 and a[4] - 0.3 < at + way * (big - small) / 2 < b[3] + 0.3:
                i = out.index(a)
                out[i] = (*a[:4], b[4], a[5])
                out.remove(b)
                break
    return out


class Body:
    """size: x y z. k: the axis along which it is a stack. layers: (from, to, area in the two other axes, the lower axis first).
    holes: (axis, a, b, from, to, diameter). sinks: (axis, a, b, face, way into the metal, diameter at the face, diameter of the hole).
    """

    def __init__(s, size, k, layers, holes, sinks=()):
        s.size, s.k, s.layers, s.sinks = size, k, layers, list(sinks)
        s.holes = whole(holes, s.sinks)

    def volume(s):
        """mm3. Holes that cross each other are counted once by cutting them layer by layer."""
        v = 0.0
        a, b = (i for i in range(3) if i != s.k)
        for lo, hi, A in s.layers:
            own = {lo, hi}
            for h in s.holes:
                if h[0] == s.k:
                    own |= {q for q in h[3:5] if lo < q < hi}
                else:
                    up = h[1] if s.k < 3 - s.k - h[0] else h[2]
                    own |= {q for i in range(-4, 5) if lo < (q := up + h[5] / 2 * math.sin(math.pi * i / 8)) < hi}
            cut = sorted(own)
            for p, q in zip(cut, cut[1:]):
                m, gone = (p + q) / 2, []
                for k, x, y, u, w, d in s.holes:
                    if k == s.k:
                        if u < m < w:
                            gone.append(G.Point(x, y).buffer(d / 2, 32))
                        continue
                    # x is the lower one of the two axes across the hole
                    up, side = (x, y) if s.k < 3 - s.k - k else (y, x)
                    if abs(m - up) < d / 2:
                        # as wide as the round hole is on average between these two heights
                        R = d / 2
                        half = (
                            lambda t: (t * math.sqrt(max(R * R - t * t, 0)) + R * R * math.asin(max(-1, min(1, t / R))))
                            / 2
                        )  # noqa: E731, B023
                        half = (half(min(q - up, R)) - half(max(p - up, -R))) / (q - p)
                        box = (u, side - half, w, side + half) if k == a else (side - half, u, side + half, w)
                        gone.append(G.box(*box))
                v += (A.difference(unary_union(gone)).area if gone else A.area) * (q - p)
        for k, x, y, at, way, big, small in s.sinks:
            h = (big - small) / 2
            v -= math.pi * h / 12 * (big * big + big * small + small * small) - math.pi * small * small / 4 * h
        return v


def number(v):
    return f'{round(v, 2) + 0.0:g}'


def ring_text(r):
    p = [(round(x, 2), round(y, 2)) for x, y in r.coords[:-1]]
    p = [q for i, q in enumerate(p) if q != p[i - 1]]
    i = p.index(min(p))
    return ' '.join(f'{number(x)} {number(y)}' for x, y in p[i:] + p[:i])


def polygons(A):
    return [g for g in (A.geoms if hasattr(A, 'geoms') else [A]) if isinstance(g, G.Polygon) and g.area > 0.02]


def text_of(b):
    """The columns of a shape. The areas are cleaned first, so that equal parts give equal text."""
    layers = []
    for lo, hi, A in b.layers:
        A = shapely.set_precision(A.simplify(0.004), 0.01)
        if A.is_empty and hi - lo < 0.05:
            continue
        gs = [shapely.geometry.polygon.orient(g) for g in polygons(A)]
        t = '/'.join(sorted(';'.join([ring_text(g.exterior), *sorted(ring_text(q) for q in g.interiors)]) for g in gs))
        if layers and layers[-1][2] == t:
            layers[-1][1] = hi
        else:
            layers.append([lo, hi, t])
    return dict(
        size='x'.join(number(v) for v in b.size),
        along='xyz'[b.k],
        layers='|'.join(f'{number(p)} {number(q)}:{t}' for p, q, t in layers),
        holes='|'.join(sorted('xyz'[k] + ' ' + ' '.join(number(v) for v in q) for k, *q in b.holes)),
        sinks='|'.join(sorted('xyz'[k] + ' ' + ' '.join(number(v) for v in q) for k, *q in b.sinks)),
    )


def body_of(r):
    """The other way round: a body from a row of data/part_shapes.csv."""
    pairs = lambda t: [(float(x), float(y)) for x, y in zip(t.split()[::2], t.split()[1::2])]  # noqa: E731
    layers = []
    for q in r['layers'].split('|'):
        ends, t = q.split(':')
        gs = [G.Polygon(pairs(v[0]), [pairs(w) for w in v[1:]]) for v in (g.split(';') for g in t.split('/'))]
        layers.append((*map(float, ends.split()), gs[0] if len(gs) == 1 else G.MultiPolygon(gs)))
    tab = lambda t: [('xyz'.index(q[0]), *map(float, q[2:].split())) for q in t.split('|') if q]  # noqa: E731
    return Body([float(v) for v in r['size'].split('x')], 'xyz'.index(r['along']), layers, tab(r['holes']), tab(r['sinks']))  # fmt: skip


# --- parts that are drawn as boxes and rods


def stack(add, cut, k):
    """Layers along k of bodies (kind, lo, hi, r), or None if a rod lies across. kind: box, or the axis of a rod."""
    if any(q[0] not in ('box', k) for q in add + cut):
        return None
    a, b = (i for i in range(3) if i != k)
    levels = sorted({round(q[i][k], 3) for q in add + cut for i in (1, 2)})
    lo, hi = min(q[1][k] for q in add), max(q[2][k] for q in add)
    levels = [v for v in levels if lo - 1e-6 <= v <= hi + 1e-6]
    out = []

    def area(q):
        if q[0] == 'box':
            return G.box(q[1][a], q[1][b], q[2][a], q[2][b])
        n = max(16, math.ceil(math.pi / math.acos(1 - FINE / q[3]) / 4) * 4) if q[3] > FINE else 16
        m = [(q[1][i] + q[2][i]) / 2 for i in (a, b)]
        return G.Polygon([(m[0] + q[3] * math.cos(2 * math.pi * i / n), m[1] + q[3] * math.sin(2 * math.pi * i / n)) for i in range(n)])  # fmt: skip

    for p, q in zip(levels, levels[1:]):
        if q - p < 0.005:
            continue
        m = (p + q) / 2
        inside = lambda s: [area(v) for v in s if v[1][k] < m < v[2][k]]  # noqa: E731, B023
        A = unary_union(inside(add)).difference(unary_union(inside(cut)))
        if A.is_empty:
            return None
        if out and out[-1][2].symmetric_difference(A).area < 0.01:
            out[-1][1] = q
        else:
            out.append([p, q, A])
    return [tuple(q) for q in out]


def drawn(add, cut, holes, sinks=()):
    """Body from boxes and rods in any place. Rods that only cut, right through metal, become holes."""
    lo = [min(q[1][i] for q in add) for i in range(3)]
    size = [max(q[2][i] for q in add) - lo[i] for i in range(3)]
    move = lambda q: (q[0], [v - w for v, w in zip(q[1], lo)], [v - w for v, w in zip(q[2], lo)], q[3])  # noqa: E731
    add, cut = [move(q) for q in add], [move(q) for q in cut]
    holes, sinks = list(holes), list(sinks)
    outline = []
    for q in cut:
        if q[0] == 'box':
            outline.append(q)
            continue
        k = q[0]
        a, b = (i for i in range(3) if i != k)
        u, w = max(q[1][k], 0.0), min(q[2][k], size[k])
        x, y = ((q[1][i] + q[2][i]) / 2 for i in (a, b))
        full = [p for p in add if p[1][k] < w - 0.01 and p[2][k] > u + 0.01]
        inside = all(
            min(x - p[1][a], p[2][a] - x, y - p[1][b], p[2][b] - y) > q[3] - 0.01
            or min(x + q[3] - p[1][a], p[2][a] - x + q[3], y + q[3] - p[1][b], p[2][b] - y + q[3]) < 0.01
            for p in full
        )
        if w - u < 0.01:
            continue
        if inside and full:
            holes.append((k, x, y, u, w, 2 * q[3]))
        else:
            outline.append(q)
    best = None
    for k in range(3):
        L = stack(add, outline, k)
        if L and (best is None or (len(L), size[k]) < (len(best[1]), size[best[0]])):
            best = k, L
    if best is None:
        return 'round in more than one direction'
    return Body(size, best[0], best[1], [tuple(h) for h in clipped(holes, size)], sinks)


def clipped(holes, size):
    for k, x, y, u, w, d in holes:
        u, w = max(u, 0.0), min(w, size[k])
        if w - u > 0.01:
            yield k, x, y, u, w, d


def machine_parts():
    """Every made part of the machines and of the frame, as in design/src/solidcheck.py: boxes, discs, spigots, and the holes of its table."""
    src = json.loads((DESIGN / 'data/source.json').read_text(encoding='utf-8'))
    frame = json.loads((DESIGN / 'data/frame_source.json').read_text(encoding='utf-8'))
    bore = json.loads((DESIGN / 'study/R3/Handoff/cuts.json').read_text())
    light = {r['no'] for r in rd('Frame/light.csv')}
    welded = {(r['machine'], r['part']) for r in rd('data/welds.csv')}
    bodies = {m: {p['id']: p for p in v['parts']} for m, v in src.items()}
    bodies['Frame'] = {str(r[9]): dict(id=str(r[9]), shape='box', size=r[4:7], centre=[r[k] + r[k + 3] / 2 for k in (1, 2, 3)]) for r in frame}  # fmt: skip
    for m in sorted(bodies):
        base = 'Frame' if m == 'Frame' else f'Machines/{m}'
        by = C.defaultdict(list)
        for h in rd(f'{base}/holes.csv'):
            by[h['item']].append(h)
        for r in rd(f'{base}/parts.csv'):
            if r['make'] != 'MAKE' or r['ids'] == 'B001':  # the floor of the hall is on the list of the frame
                continue
            name = f'{m}_{r["no"]}'
            if m == 'Frame' and r['no'] in light:
                yield name, r['size'], 'welded from tubes and ribbed sheets', ''
                continue
            if (m, r['no']) in welded:
                yield name, r['size'], 'welded, its pieces are pulled by the seams', ''
                continue
            yield name, r['size'], one_drawn(m, r, [bodies[m][i] for i in r['ids'].split()], by[r['no']], bore), r['kg']


def one_drawn(m, r, own, table, bore):
    add, holes, sinks = [], [], []
    if not own:  # a spacer: a plain block, drilled together with its neighbour
        return drawn([('box', [0.0] * 3, [float(v) for v in r['size'].split('x')], 0)], [], [])
    for p in own:
        lo = [c - s / 2 for c, s in zip(p['centre'], p['size'])]
        hi = [c + s / 2 for c, s in zip(p['centre'], p['size'])]
        if p['shape'] == 'box':
            add.append(('box', lo, hi, 0))
            continue
        k = 2 if p['shape'] == 'ring' else 'xyz'.index(p['shape'])
        a, b = (i for i in range(3) if i != k)
        if abs(p['size'][a] - p['size'][b]) > 0.01:
            return 'a round part with a square opening'
        add.append((k, lo, hi, p['size'][a] / 2))
        if p['shape'] == 'ring':
            d = bore.get(f'{m}_{p["id"]}', {}).get('dia', p['size'][a] * 0.6)
            holes.append((k, p['centre'][a], p['centre'][b], lo[k], hi[k], d))
    for h in table:
        k, way = 'xyz'.index(h['axis']), 1 if float(h['into']) > 0 else -1
        a, b = (i for i in range(3) if i != k)
        c = [float(h[q]) for q in 'xyz']
        dia, deep = float(h['dia']), float(h['depth'])
        ends = sorted((c[k], c[k] + way * deep))
        if h['kind'] in ('spigot', 'stud'):
            lo, hi = [v - dia / 2 for v in c], [v + dia / 2 for v in c]
            lo[k], hi[k] = ends
            add.append((k, lo, hi, dia / 2))
            continue
        holes.append((k, c[a], c[b], *ends, dia))
        big, sunk = float(h['cbore'] or 0), float(h['cbore_depth'] or 0)
        if h['style'] == 'counterbore' and big:
            holes.append((k, c[a], c[b], *sorted((c[k], c[k] + way * sunk)), big))
        if h['style'] == 'countersunk' and big:
            sinks.append((k, c[a], c[b], c[k], way, big, dia))
    lo = [min(q[1][i] for q in add) for i in range(3)]
    ab = lambda k: [i for i in range(3) if i != k]  # noqa: E731
    holes = [(k, x - lo[ab(k)[0]], y - lo[ab(k)[1]], u - lo[k], w - lo[k], d) for k, x, y, u, w, d in holes]
    sinks = [(k, x - lo[ab(k)[0]], y - lo[ab(k)[1]], at - lo[k], way, g, d) for k, x, y, at, way, g, d in sinks]
    return drawn(add, [], holes, sinks)


def cell_parts():
    """The made parts of our own cells and of the linear unit: data/shapes.csv with the holes of build/holes.csv."""
    for cell in CELLS:
        shape, table = C.defaultdict(lambda: ([], [])), C.defaultdict(list)
        for r in rd(f'{cell}/data/shapes.csv'):
            p, q = ([float(r[f'{c}{i}']) for c in 'xyz'] for i in '01')
            if r['shape'] == 'box':
                shape[r['no']][r['what'] == 'cut'].append(('box', p, q, 0, 0))
                continue
            k = max(range(3), key=lambda i: abs(p[i] - q[i]))
            if sum(abs(p[i] - q[i]) > 0.01 for i in range(3)) > 1:
                k = 9  # it lies at an angle
            R = float(r['r'])
            lo = [min(u, v) - (R if i != k else 0) for i, (u, v) in enumerate(zip(p, q))]
            hi = [max(u, v) + (R if i != k else 0) for i, (u, v) in enumerate(zip(p, q))]
            shape[r['no']][r['what'] == 'cut'].append((k, lo, hi, R, float(r['inner'] or 0)))
        for h in rd(f'{cell}/build/holes.csv'):
            if h['who'] == 'make':
                table[h['part']].append(h)
        parts = {r['name']: r for r in rd(f'{cell}/data/parts.csv')}
        for r in rd(f'{cell}/build/cut_list.csv'):
            for name in r['parts'].split(' + '):
                size = 'x'.join(r[k] for k in ('thickness_or_diameter_mm', 'width_mm', 'length_mm') if r[k])
                yield f'{cell}: {name}', size, r, one_cell(shape[parts[name]['no']], table[name]), parts[name]['kg']


def one_cell(shape, table):
    add, cut = shape
    if any(q[0] == 9 for q in add + cut):
        return 'a round face lies at an angle'
    lo = [min(q[1][i] for q in add) for i in range(3)]
    holes = []
    for k, u, w, _, inner in add:
        if inner and k != 'box':
            a, b = (i for i in range(3) if i != k)
            holes.append(
                (k, (u[a] + w[a]) / 2 - lo[a], (u[b] + w[b]) / 2 - lo[b], u[k] - lo[k], w[k] - lo[k], 2 * inner)
            )
    for h in table:
        k, way = 'xyz'.index(h['way'][1]), 1 if h['way'][0] == '+' else -1
        c = [float(h[q]) for q in 'xyz']
        a, b = (i for i in range(3) if i != k)
        holes.append((k, c[a], c[b], *sorted((c[k], c[k] + way * float(h['depth']))), float(h['dia'])))
    # a cell draws the room of a bore a little wider than the bore that is made. The size to make counts, or the ball would stop before the wall
    made = lambda q: next((h[5] / 2 for h in holes if q[0] == h[0] and abs(2 * q[3] - h[5]) < 0.11 and math.dist([(q[1][i] + q[2][i]) / 2 - lo[i] for i in range(3) if i != q[0]], h[1:3]) < 0.06), q[3])  # noqa: E501, E731  # fmt: skip
    got = drawn([q[:4] for q in add], [q[:3] + (q[3] if q[0] == 'box' else made(q),) for q in map(tuple, cut)], holes)
    if isinstance(got, Body):
        # the tables name a bore twice, once as a shape and once as a hole to make
        seen = []
        for h in sorted(got.holes, key=lambda h: (h[0], h[3] - h[4])):
            if not any(p[0] == h[0] and math.dist(p[1:3], h[1:3]) < 0.06 and abs(p[5] - h[5]) < 0.11 and p[3] - 0.2 < h[3] and h[4] < p[4] + 0.2 for p in seen):  # fmt: skip
                seen.append(h)
        got.holes = seen
    return got


# --- parts that are solids


def solid_list():
    """Name, file, size, volume in cm3 or 0, and mass, of every part that has a solid, from the lists in the repository."""
    for r in rd('Stages/adapters.csv'):
        if r['no']:
            yield r['no'], f'Stages/{r["no"]}_*.step', r['size'], float(r['volume_cm3'] or 0), 0.0
    for r in rd('Stages/stageparts.csv'):
        yield r['name'], f'Stages/made/{r["name"]}.step', r['size'], 0.0, float(r['kg'] or 0)
    for d in ('Slides/slides', 'Slides/own', 'Units/units', 'Units/feeds'):
        for r in rd(f'{d}.csv'):
            yield r['name'], f'{d.split("/")[0]}/{r["name"]}.step', r['size'], float(r['volume_cm3'] or 0), 0.0
    for r in rd('Holders/holders.csv'):
        if 'milled' in r['material'] or 'steel' in r['material']:
            yield r['no'], f'Holders/{r["no"]}_*.step', r['size'], float(r['volume_cm3'] or 0), 0.0


def read_solid(path):
    """Runs in FreeCAD's Python. The body as plain numbers, or why it is no stack of flat layers."""
    from FreeCAD import Vector as V
    from outlines import poly

    s = Part.read(str(path)).Solids[0]
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    size = [bb.XLength, bb.YLength, bb.ZLength]
    out = dict(size=size, volume=s.Volume, why='')
    unit = lambda k: V(*[float(i == k) for i in range(3)])  # noqa: E731
    span = lambda f, k: ((f.BoundBox.XMin, f.BoundBox.XMax), (f.BoundBox.YMin, f.BoundBox.YMax), (f.BoundBox.ZMin, f.BoundBox.ZMax))[k]  # noqa: E731  # fmt: skip
    walls, sinks, fill = C.defaultdict(list), [], []
    for f in s.Faces:
        c, kind = f.Surface, type(f.Surface).__name__
        if kind not in ('Plane', 'Cylinder', 'Cone'):
            return dict(out, why='a curved face')
        if kind == 'Plane':
            continue
        k = max(range(3), key=lambda i: abs(c.Axis[i]))
        if abs(c.Axis[k]) < 0.9999:
            return dict(out, why='a round face lies at an angle')
        u0, u1, v0, v1 = f.ParameterRange
        p, n = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2), f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        r = p - c.Center
        r[k] = 0
        if n.dot(r) > 0:
            continue
        a, b = (i for i in range(3) if i != k)
        lo, hi = span(f, k)
        if kind == 'Cylinder':
            walls[k, round(c.Center[a], 2), round(c.Center[b], 2), round(2 * c.Radius, 2)].append((lo, hi, abs(u1 - u0)))  # fmt: skip
        elif abs(u1 - u0) > 6.2:
            R = []
            for e in f.Edges:
                if type(e.Curve).__name__ == 'Circle':
                    R.append((e.Curve.Center[k], e.Curve.Radius))
            R = sorted(set((round(z, 3), round(q, 3)) for z, q in R), key=lambda q: -q[1])
            if len(R) != 2:
                return dict(out, why='a cone that is no countersink')
            way = 1 if R[1][0] > R[0][0] else -1
            sinks.append((k, c.Center[a], c.Center[b], R[0][0], way, 2 * R[0][1], 2 * R[1][1]))
            at = [0.0] * 3
            at[a], at[b], at[k] = c.Center[a], c.Center[b], R[0][0]
            fill.append(Part.makeCylinder(R[0][1] + 0.005, abs(R[1][0] - R[0][0]), V(*at), unit(k) * way))
    holes = []
    for (k, x, y, d), F in walls.items():
        ends = sorted({round(q, 3) for f in F for q in f[:2]})
        run = None
        for u, w in zip(ends, ends[1:]):
            if w - u < 0.005:
                continue
            m = (u + w) / 2
            if sum(f[2] for f in F if f[0] < m < f[1]) >= 6.2:
                run = [run[0], w] if run and abs(run[1] - u) < 0.01 else run and holes.append((k, x, y, *run, d)) or [u, w]  # fmt: skip
        if run:
            holes.append((k, x, y, *run, d))
    a_b = lambda k: [i for i in range(3) if i != k]  # noqa: E731
    holes = through(holes, sinks)
    for k, x, y, u, w, d in holes:
        at = [0.0] * 3
        at[a_b(k)[0]], at[a_b(k)[1]], at[k] = x, y, u
        fill.append(Part.makeCylinder(d / 2 + 0.005, w - u, V(*at), unit(k)))
    S = s.fuse(fill).common(Part.makeBox(*size)).removeSplitter() if fill else s
    fits = []
    for k in range(3):
        ok = True
        for f in S.Faces:
            n = abs(f.Surface.Axis[k]) if type(f.Surface).__name__ != 'Plane' else abs(f.normalAt(0, 0)[k])
            ok &= n > 0.9999 if type(f.Surface).__name__ == 'Cylinder' else type(f.Surface).__name__ == 'Plane' and (n > 0.9999 or n < 1e-4)  # fmt: skip
        if ok:
            fits.append(k)
    if not fits:
        cone = any(type(f.Surface).__name__ == 'Cone' for f in S.Faces)
        return dict(out, why='a sloped face' if not cone else 'a cone on its outside')
    best = None
    for k in fits:
        lev = sorted({round(v.Point[k], 3) for v in S.Vertexes} | {0.0, round(size[k], 3)})
        lev = [v for i, v in enumerate(lev) if i == 0 or v - lev[i - 1] > 0.012]
        if best is None or (len(lev), size[k]) < (len(best[1]), size[best[0]]):
            best = k, lev
    k, lev = best
    layers = [(u, w, poly(S, k, (u + w) / 2).simplify(FINE / 2)) for u, w in zip(lev, lev[1:])]
    whole = sum((w - u) * A.area for u, w, A in layers)
    if abs(whole - S.Volume) > 0.006 * S.Volume + 1:  # thin round pins lose this much by their straight pieces
        return dict(out, why=f'its layers hold {whole / S.Volume:.3f} of its volume')
    return dict(out, k=k, layers=[(u, w, shapely.to_wkt(A, 4)) for u, w, A in layers], holes=holes, sinks=sinks)


def through(holes, sinks):
    """A screw hole goes on through its countersink up to the face. Its wall ends where the cone begins, so the pieces are joined."""
    out = [list(h) for h in holes]
    for k, x, y, at, way, big, small in sinks:
        deep = at + way * (big - small) / 2
        own = [h for h in out if h[0] == k and abs(h[1] - x) + abs(h[2] - y) < 0.03 and abs(h[5] - small) < 0.03]
        on = [h for h in own if h[3] - 0.03 <= deep <= h[4] + 0.03 or h[3] - 0.03 <= at <= h[4] + 0.03]
        ends = [deep, at] + [v for h in on for v in h[3:5]]
        out = [h for h in out if h not in on] + [[k, x, y, min(ends), max(ends), small]]
    return [tuple(h) for h in out]


def solids(folder, wanted):
    """Reads the solids of the wanted parts, two at a time. What was read is kept outside the project by the content of the solid."""
    folder, keep = pathlib.Path(folder), pathlib.Path(tempfile.gettempdir()) / 'assembler_gauge_shapes'
    keep.mkdir(exist_ok=True)
    own = hashlib.sha256(pathlib.Path(__file__).read_text(encoding='utf8').split('def read_solid(')[1].split('def solids(')[0].encode()).hexdigest()  # fmt: skip
    todo, out, at = [], {}, {}
    for name, file, *_ in solid_list():
        if name not in wanted:
            continue
        f = sorted(folder.glob(file))
        if not f:
            out[name] = dict(why='no solid', size=[0, 0, 0], volume=0)
            continue
        text = re.sub(r'FILE_NAME\(.*?\);', '', f[0].read_text(encoding='utf8', errors='replace'), flags=re.S)
        at[name] = keep / hashlib.sha256((own + text).encode()).hexdigest()[:32]
        if not at[name].exists():
            todo.append((str(f[0]), str(at[name])))
    lists = [keep / f'todo_{i}.json' for i in range(2)]
    for i, t in enumerate(lists):
        t.write_text(json.dumps(todo[i::2]))
    runs = [subprocess.Popen([FREECAD, '-B', '-W', 'ignore', __file__, '--read', str(t)]) for t in lists if len(todo)]
    if any([p.wait() for p in runs]):
        raise SystemExit('reading the solids failed')
    return out | {n: json.loads(p.read_text()) for n, p in at.items()}


def read_many(path):
    """The other half of solids(), in FreeCAD's Python."""
    sys.path.insert(0, str(DESIGN / 'src'))
    for file, to in json.loads(pathlib.Path(path).read_text()):
        try:
            got = read_solid(file)
        except Exception as e:
            got = dict(why=f'{type(e).__name__}: {e}'[:80], size=[0, 0, 0], volume=0)
        pathlib.Path(to).write_text(json.dumps(got))


# --- does it fit


def lays(size):
    """The ways to lay a part in the tray that fit the cell by size, the flattest first: (axis upright, axis between the jaws)."""
    out = []
    for up in range(3):
        for across in range(3):
            if across == up:
                continue
            w, t, long = size[across], size[up], size[3 - up - across]
            if w > P['wide_mm'] + 0.5 or t > P['thick_mm'] + 0.5 or long > P['long2_mm'] or long < P['short_mm'] - 0.1:
                continue
            if t < P['thin_mm'] - 0.01 or long > P['long_mm'] and (w > P['wide2_mm'] or t > P['thick2_mm']):
                continue
            if min(w, long) < P['slim_mm'] - 0.05 and w < 5:
                continue
            out.append((up, across))
    return sorted(out, key=lambda q: (size[q[0]], size[q[1]]))


def outside(size, kg):
    """Why a part of this size and mass is not for the cell, or an empty text."""
    c, b, a = sorted(size)
    lim = lambda k: f'{P[k]:g} mm'  # noqa: E731
    if c < P['thin_mm'] - 0.01:
        return f'thinner than {lim("thin_mm")}'
    if a > P['long2_mm']:
        return f'longer than {lim("long2_mm")}'
    if a < P['short_mm'] - 0.1:
        return f'shorter than {lim("short_mm")}'
    if b < P['slim_mm'] - 0.05:
        return f'slimmer than {lim("slim_mm")}'
    if not lays(size):
        return f'too wide or too thick for the jaws: {lim("wide_mm")} by {lim("thick_mm")}, over {lim("long_mm")} long {lim("wide2_mm")} by {lim("thick2_mm")}'  # fmt: skip
    return f'heavier than {P["heavy_kg"]:g} kg' if kg > P['heavy_kg'] else ''


# --- all together


def sizes(text):
    return sorted(float(v) for v in re.findall(r'[\d.]+', text)[:3])


def whole_line():
    """Every made part: name, place, pieces in the first line and in the whole line, material, size as sawn. The parts of the machines
    that come after the first line follow at the end, with the material of their own lists."""
    cut = {r['no']: r for r in rd('FirstLine/Making/cut_list.csv')}
    times = C.Counter(r['module'] for r in rd('study/Continuity/graph.csv'))
    first = rd('FirstLine/Making/parts.csv')
    many = max(int(r['pieces']) for r in first if r['place'] == 'N02')  # winding cells in the first line
    for r in first:
        n = int(r['pieces'])
        all_ = (
            n if r['place'] == 'frame' else n * times['N02'] // many if r['place'] == 'N02' else n * times[r['place']]
        )
        yield dict(r, line=max(all_, n)), cut.get(r['cut'])
    known, metal = {r['part'] for r in first}, {}
    for r in rd('Parts/cut_list.csv'):
        for n in r['for'].split(';'):
            metal[re.sub(r'^(own|units|feeds)_', '', n.strip())] = r['material']
    for f, name in (('Stages/adapters', 'no'), ('Slides/slides', 'name'), ('Slides/own', 'name'), ('Units/units', 'name'), ('Units/feeds', 'name'), ('Holders/holders', 'no')):  # fmt: skip
        for r in rd(f'{f}.csv'):
            if (
                r[name]
                and r[name] not in known
                and not r.get('solid', '').startswith('one part with ')  # a bracket milled with another one: the whole counts
                and (f != 'Holders/holders' or 'milled' in r['material'] or 'steel' in r['material'])
            ):
                known.add(r[name])
                yield dict(
                    part=r[name], place=r['machine'], pieces=0, line=times[r['machine']], material=r['material']
                ), None
    for r in rd('Stages/stageparts.csv'):
        if r['name'] not in known:
            m = next((m for m in times if r['name'].startswith(m + '_')), '')
            yield dict(part=r['name'], place=m, pieces=0, line=times[m], material=metal.get(r['name'], '')), None
    for r in rd('Frame/parts.csv'):  # a line with more machines has all of the frame
        if r['make'] == 'MAKE' and float(r['kg']) > 0 and f'Frame_{r["no"]}' not in known:
            yield dict(part=f'Frame_{r["no"]}', place='frame', pieces=0, line=1, material=r['grade']), None
    for m in sorted(p.name for p in (DESIGN / 'Machines').iterdir()):
        for r in rd(f'Machines/{m}/parts.csv'):
            if r['make'] == 'MAKE' and r['ids'] != 'B001' and f'{m}_{r["no"]}' not in known:
                yield dict(part=f'{m}_{r["no"]}', place=m, pieces=0, line=times[m], material=r['grade']), None


def old_solid(q, size, cm3, kg, material):
    """Is this solid the one that the lists of today name? They round the size to half a millimetre, but not the volume."""
    if max(abs(u - w) for u, w in zip(sorted(q['size']), sizes(size))) > 0.6:
        return f'its solid is not the one of today: {size} in the list, {"x".join(number(v) for v in q["size"])} read'
    own = q['volume'] / 1000
    heavy = next((v for k, v in DENSE.items() if k in kind(material)), 0)
    if cm3 and abs(own - cm3) > 0.011 or not cm3 and kg and heavy and abs(own * heavy / 1000 - kg) > 0.02 * kg + 0.0006:
        return f'its solid is not the one of today: {cm3 or kg:g} {"cm3" if cm3 else "kg"} in the list, {own if cm3 else own * heavy / 1000:.3f} read'
    return ''


def kind(material):
    return (
        'aluminium'
        if re.match('EN AW|aluminium', material)
        else 'steel' if re.match('S[23]|C45|steel|EN 1', material) else ''
    )


def lost(b, volume):
    """Did a part of the metal get lost, or come in, on the way from the solid to layers and holes?"""
    v, t = body_of(text_of(b)).volume(), sorted(b.size)
    few = (
        8 + (0.006 if t[1] - t[0] < 0.02 or t[2] - t[1] < 0.02 else 0.002) * volume
    )  # mm3. Straight pieces make round pins smaller
    return f'its layers and holes lost something: {v / 1000:.2f} cm3, its solid {volume / 1000:.2f}' if abs(v - volume) > few else ''  # fmt: skip


def collect(folder=None):
    """Rows of both tables, and what is wrong."""
    shapes, names, bad = {}, [], []
    saved = {r['part']: r for r in table(NAMES)}
    kept = {r['shape']: r for r in table(SHAPES)}

    def put(b, material):
        """The number of the shape. A part that the cell cannot hold gets none, only the reason."""
        t = text_of(b)
        why = outside(b.size, body_of(t).volume() / 1e6 * DENSE.get(kind(material), 1.4))
        if why:
            return '', why
        no = 'S' + hashlib.sha256('|'.join(t.values()).encode()).hexdigest()[:7]
        shapes[no] = dict(shape=no, **t, cm3=round(body_of(t | dict(shape=no)).volume() / 1000, 2))
        return no, ''

    made = {n: (size, b, kg) for n, size, b, kg in machine_parts()}
    listed = {n: (size, cm3, kg) for n, _, size, cm3, kg in solid_list()}
    line = list(whole_line())
    wanted = {r['part'] for r, _ in line} & set(listed)
    got = solids(folder, wanted) if folder else {}
    for r, c in line:
        n, why, no, size, source = r['part'], '', '', '', ''
        if n in made:
            size, b, kg = made[n]
            source = 'boxes and holes of its tables'
            why = b if isinstance(b, str) else ''
            if not why:
                no, why = put(b, r['material'])
                far = max(abs(p - q) for p, q in zip(sizes(size), sorted(b.size)))
                if far > 0.06 and not (
                    b.size[0] == b.size[1] < 30 and far < 10
                ):  # a stud with a spigot: the list names the body alone
                    bad.append(f'{n}: the list says {size}, its boxes {b.size}')
        elif n in listed:
            size, cm3, kg = listed[n]
            source = f'its solid, {cm3:g} cm3 in the list' if cm3 else f'its solid, {kg:g} kg in the list'
            if n in got:
                q = got[n]
                why = q['why'] or old_solid(q, size, cm3, kg, r['material'])
                if not why and any(shapely.from_wkt(A).is_empty for *_, A in q['layers']):
                    why = 'it is not one piece'
                if not why:
                    b = Body(q['size'], q['k'], [(u, w, shapely.from_wkt(A)) for u, w, A in q['layers']], q['holes'], q['sinks'])  # fmt: skip
                    why = lost(b, q['volume'])
                    if not why:
                        no, why = put(b, r['material'])
                if 'today' in why or 'lost' in why:
                    bad.append(f'{n}: {why}')
            elif n in saved and saved[n]['size'] == size and saved[n]['source'] == source:
                why, no = saved[n]['why'], saved[n]['shape']
                if no:
                    shapes[no] = kept[no]
            else:
                why = 'its solid has not been read yet'
                bad.append(f'{n}: {why}. Run with --solids')
        else:
            why = 'no drawing with a shape'
        names.append(dict(part=n, shape=no, pieces=r['pieces'], line=r['line'], place=r['place'], material=r['material'], size=size or (c and c['cut']) or '', why=why, source=source))  # fmt: skip
    for n, size, r, b, kg in cell_parts():
        why = b if isinstance(b, str) else ''
        no, why = ('', why) if why else put(b, r['material'])
        names.append(dict(part=n, shape=no, pieces=1, line=1, place='cell ' + n.split(':')[0], material=r['material'], size=size if isinstance(b, str) else 'x'.join(number(v) for v in b.size), why=why, source='boxes, rods and holes of its cell'))  # fmt: skip
    return [shapes[k] for k in sorted(shapes)], names, bad


def table(path):
    if not path.exists():
        return []
    csv.field_size_limit(10**7)
    with open(path, encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with open(path, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def test():
    """Plants faults in one part of each kind. Every one has to be noticed."""
    names, shapes = table(NAMES), {r['shape']: r for r in table(SHAPES)}
    r = next(
        r
        for r in names
        if r['source'].startswith('its solid')
        and 'cm3' in r['source']
        and len(shapes.get(r['shape'], {}).get('holes', '')) > 60
    )
    b = body_of(shapes[r['shape']])
    cm3 = float(r['source'].split()[2])
    q = dict(size=b.size, volume=b.volume())
    q['volume'] = cm3 * 1000
    good = old_solid(q, r['size'], cm3, 0, r['material']) == '' and lost(b, q['volume']) == ''
    less = Body(b.size, b.k, b.layers, sorted(b.holes, key=lambda h: h[5])[:-1], b.sinks)
    slab = Body(b.size, b.k, [(lo, hi, A.buffer(-0.4)) for lo, hi, A in b.layers], b.holes, b.sinks)
    turned = Body(b.size, b.k, b.layers, [(k, x + 1, *h) for k, x, *h in b.holes], b.sinks)
    found = {
        'an old solid, 1 mm longer': old_solid(q | dict(size=[q['size'][0] + 1, *q['size'][1:]]), r['size'], cm3, 0, r['material']),
        'an old solid with 0.02 cm3 more': old_solid(q | dict(volume=q['volume'] + 20), r['size'], cm3, 0, r['material']),
        'a solid that weighs 4 % more': old_solid(q | dict(volume=q['volume'] * 1.04), r['size'], 0, cm3 * 2.7e-3, 'EN AW-6082-T6'),
        'a hole left out': lost(less, q['volume']),
        'an outline that shrinks by 0.4 mm': lost(slab, q['volume']),
        'a hole that moved by 1 mm gives another shape': text_of(turned) != text_of(b),
        'a mirrored part gives another shape': text_of(Body(b.size, b.k, [(lo, hi, shapely.affinity.affine_transform(A, [-1, 0, 0, 1, b.size[0 if b.k else 1], 0])) for lo, hi, A in b.layers], [(k, x + 0.0, y, *h) for k, x, y, *h in b.holes], b.sinks)) != text_of(b),  # fmt: skip
        'a hole that ends under its countersink': through([(2, 5, 5, 0, 1.5, 3.4)], [(2, 5, 5, 3, -1, 6.4, 3.4)]) == [(2, 5, 5, 0, 3, 3.4)],
    }  # fmt: skip
    for k, v in found.items():
        print('  yes' if v else '  NO ', k)
    print(f'planted faults noticed: {sum(map(bool, found.values()))} of {len(found)}, the sound part passes: {good}')
    return not (good and all(found.values()))


def main():
    if '--read' in sys.argv:
        return read_many(sys.argv[sys.argv.index('--read') + 1])
    if '--test' in sys.argv:
        return test()
    folder = sys.argv[sys.argv.index('--solids') + 1] if '--solids' in sys.argv else None
    shapes, names, bad = collect(folder)
    for b in bad[:40]:
        print('  ', b)
    if '--check' in sys.argv:
        text = lambda rows: [{k: str(v) for k, v in r.items()} for r in rows]  # noqa: E731
        old = [p.name for p, r in ((SHAPES, shapes), (NAMES, names)) if table(p) != text(r)]
        print('tables of the shapes that are old:', ', '.join(old) or 'none')
        # a part that does not agree with its list stands in the table with its reason, so only new ones count here
        return bool(old or any('Run with' in b for b in bad))
    write(SHAPES, shapes)
    write(NAMES, names)
    why = C.Counter(r['why'] for r in names if r['why'])
    print(f'{len(names)} parts, {sum(1 for r in names if r["shape"])} with a shape, {len(shapes)} different ones, {SHAPES.stat().st_size / 1e6:.2f} MB, {len(bad)} do not agree')  # fmt: skip
    for k, v in why.most_common():
        print(f'{v:5} {k}')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
