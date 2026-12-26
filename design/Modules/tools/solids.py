"""Solids, screws, drawings and tables for the modules that are drawn with FreeCAD. Used by <module>/src/build.py.

Millimetres. add() puts a part into PARTS, screw() a joint into JOINTS, drill() cuts all holes and says what is wrong with them, write() makes the STEP files and tables.
A part belongs to a group. Parts of one group move together.
"""

import FreeCAD  # isort: skip  (removes names that were imported before it)
import csv
import json
import math

import MeshPart
import Part

V = FreeCAD.Vector
CLEAR = {'M2': 2.4, 'M2.5': 2.9, 'M3': 3.4, 'M4': 4.5, 'M5': 5.5, 'M6': 6.6}
CORE = {'M2': 1.6, 'M2.5': 2.05, 'M3': 2.5, 'M4': 3.3, 'M5': 4.2, 'M6': 5.0}
HEAD = {'M2': (3.8, 2.0), 'M2.5': (4.5, 2.5), 'M3': (5.5, 3.0), 'M4': (7.0, 4.0), 'M5': (8.5, 5.0), 'M6': (10.0, 6.0)}  # ISO 4762
SUNK = {'M3': 6.72, 'M4': 8.96, 'M5': 11.2, 'M6': 13.44}  # ISO 10642, theoretical diameter of the head
AL, ST = 'EN AW-6082', 'steel S235'


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def rod(d, p, way, long):
    return Part.makeCylinder(d / 2, long, V(*p), V(*way))


def cz(d, x, y, z0, z1):
    return rod(d, (x, y, z0), (0, 0, 1), z1 - z0)


def cx(d, y, z, x0, x1):
    return rod(d, (x0, y, z), (1, 0, 0), x1 - x0)


def cy(d, x, z, y0, y1):
    return rod(d, (x, y0, z), (0, 1, 0), y1 - y0)


def cut(a, *b):
    b = [q for q in b if q]
    return a.cut(Part.makeCompound(b)) if b else a


def fuse(a, *b):
    return a.fuse(list(b)).removeSplitter()


def slab(points, axis, a, b):
    """Plate with the outline points, thick from a to b along axis."""
    put = {'x': lambda u, v: V(a, u, v), 'y': lambda u, v: V(u, a, v), 'z': lambda u, v: V(u, v, a)}[axis]
    w = [put(*p) for p in points]
    way = {'x': V(b - a, 0, 0), 'y': V(0, b - a, 0), 'z': V(0, 0, b - a)}[axis]
    return Part.Face(Part.makePolygon(w + w[:1])).extrude(way)


PARTS, JOINTS = {}, []


def add(name, solid, group, stuff, note='', count=1, buy='', wire=''):
    assert name not in PARTS, name
    PARTS[name] = dict(solid=solid, group=group, stuff=stuff, note=note, count=count, buy=buy, wire=wire)


def screw(size, long, through, into, points, way, sunk=False, deep=None, sink=0.0, out=0.0, note=''):
    """Screws with the seat of the head at points. through = parts with a clearance hole, into = part with the thread. deep = depth of the thread hole from the joint.
    sink = depth of the counterbore for the head. out = how far the tip may stick out behind a hole that goes through."""
    JOINTS.append(dict(size=size, long=long, through=through, into=into, points=points, way=way, sunk=sunk, deep=deep, sink=sink, out=out, note=note))


def share(a, b):
    return a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0.0


def reach(solid, o, w, long):
    """Where a line from o along w enters and leaves the solid, measured from o."""
    c = solid.common(rod(0.2, o, w, long))
    if c.Volume < 1e-6:
        return None
    b, k = c.BoundBox, [abs(v) for v in w].index(1)
    a = sorted(w[k] * (v - o[k]) for v in ((b.XMin, b.YMin, b.ZMin)[k], (b.XMax, b.YMax, b.ZMax)[k]))
    return a


def drill():
    """Cuts all holes of the joints into the parts that are made here. Returns what is wrong with them."""
    bad = []
    before = {n: q['solid'].copy() for n, q in PARTS.items()}
    ours = lambda n: n in PARTS and PARTS[n]['stuff'] not in ('bought', 'work')  # noqa: E731
    for j in JOINTS:
        w, (size, long) = V(*j['way']), (j['size'], j['long'])
        d, h = CLEAR[size], HEAD[size]
        for p in j['points']:
            o, end = V(*p), 0.0
            for i, n in enumerate(j['through']):
                if not ours(n):
                    continue
                r = reach(before[n], o, w, 200)
                assert r, (n, p, 'the screw misses the part')
                end = max(end, r[1])
                back = j['sink'] + 0.01
                tools = [rod(d, o - w * back, w, r[1] + back + 0.01)]
                if i == 0 and j['sunk']:
                    s = SUNK[size]
                    tools.append(Part.makeCone(s / 2 + 0.1, d / 2, (s - d) / 2 + 0.1, o, w))
                    if before[n].common(rod(s + 1, o, w, 0.5)).Volume < 0.99 * math.pi * (s + 1) ** 2 / 4 * 0.5:
                        bad.append(f'{n}: the sunk head {size} at {p} lies over an edge')
                elif i == 0 and j['sink']:
                    tools.append(rod(h[0] + 1.0, o - w * back, w, back))
                PARTS[n]['solid'] = PARTS[n]['solid'].cut(Part.makeCompound(tools))
                seat = o + w * max(r[0], 0.0)
                PARTS[n].setdefault('holes', []).append((round(seat.x, 2), round(seat.y, 2), round(seat.z, 2), j['way'], d, round(r[1] - max(r[0], 0.0), 2), 'sunk head' if i == 0 and j['sunk'] else f'counterbore {h[0] + 1:g} x {j["sink"]:g}' if i == 0 and j['sink'] else 'through', size))
            n = j['into']
            if ours(n) and j['deep']:
                r = reach(before[n], o, w, 200)
                assert r, (n, p, 'the thread is not in the part')
                end = r[0]
                e = o + w * r[0]
                need = min(j['deep'], long - end)
                full = before[n].common(rod(float(size[1:]) * 1.4, e, w, need)).Volume / (math.pi * (float(size[1:]) * 0.7) ** 2 * need) if need > 0 else 0
                if full < 0.985:
                    bad.append(f'{n}: thin wall round the thread {size} at {[round(v, 1) for v in e]}, only {full:.0%} is there')
                PARTS[n]['solid'] = PARTS[n]['solid'].cut(rod(CORE[size], e, w, j['deep']))
                PARTS[n].setdefault('holes', []).append((round(e.x, 2), round(e.y, 2), round(e.z, 2), j['way'], CORE[size], j['deep'], 'thread', size))
            if 'clamped' in j and abs(j['clamped'] - end) > 0.02:
                bad.append(f'{j["through"]} to {n}: the screws of one joint clamp {j["clamped"]:.2f} and {end:.2f} mm')
            j['clamped'] = end
        in_thread = long - j['clamped']
        d0 = float(size[1:])
        soft = ours(j['into']) and PARTS[j['into']]['stuff'].startswith(AL)
        if j['deep'] and ours(j['into']) and in_thread > j['deep'] + j['out'] + 0.01:
            bad.append(f'{j["through"]} to {j["into"]}: {size}x{long} is {in_thread - j["deep"]:.1f} mm too long for its hole')
        if in_thread < (1.4 if soft else 0.95) * d0:
            bad.append(f'{j["through"]} to {j["into"]}: {size}x{long} holds only {in_thread:.1f} mm in the thread')
    # no two holes of a part may meet
    for n, q in PARTS.items():
        H = q.get('holes', [])
        axes = [rod(a[4], V(*a[:3]), V(*a[3]), a[5]) for a in H]
        for i in range(len(H)):
            for k in range(i + 1, len(H)):
                if H[i][3] != H[k][3] and share(axes[i], axes[k]) > 0.01:
                    bad.append(f'{n}: holes at {H[i][:3]} and {H[k][:3]} meet')
    return bad


DENSITY = {'EN AW': 2.70, 'steel': 7.85, 'stain': 7.90, 'PETG,': 1.27, 'PEEK ': 1.85, 'polyc': 1.20, 'glass': 2.5}
WAY = {(1, 0, 0): '+x', (-1, 0, 0): '-x', (0, 1, 0): '+y', (0, -1, 0): '-y', (0, 0, 1): '+z', (0, 0, -1): '-z'}


TURNS = (
    FreeCAD.Matrix(),  # from above: x right, y up
    FreeCAD.Matrix(1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1),  # from the south: x right, z up
    FreeCAD.Matrix(0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 1),  # from the east: y right, z up
)


def views(s):
    """Visible edges from above, from the south and from the east, as lines that start at the lower left corner of the part, and the corners of the outline."""
    import TechDraw

    out, corners = [], []
    b = s.optimalBoundingBox(False)  # BoundBox follows the mesh, which cuts the corners of round parts
    low = (b.XMin, b.YMin, b.ZMin)
    for turn, (i, j) in zip(TURNS, ((0, 1), (0, 2), (1, 2))):
        c = s.copy()
        c.transformShape(turn, True)
        q = c.optimalBoundingBox(False)
        assert abs(q.XMin - low[i]) < 0.05 and abs(q.YMin - low[j]) < 0.05, f'the view is turned: {q}, {b}'
        c.translate(V(-(q.XMin + q.XMax) / 2, -(q.YMin + q.YMax) / 2, -(q.ZMin + q.ZMax) / 2))
        lines, ends = [], set()
        for g in TechDraw.projectEx(c, V(0, 0, 1))[:4]:
            for e in g.Edges:
                line = 'Line' in str(e.Curve)
                p = [[round(k.x + q.XLength / 2, 2) + 0.0, round(k.y + q.YLength / 2, 2) + 0.0] for k in e.discretize(2 if line else 49)]
                lines.append(p)
                if line:
                    ends |= {tuple(p[0]), tuple(p[-1])}
        flat = [k for l in lines for k in l]
        assert abs(max(k[0] for k in flat) - q.XLength) < 0.1 and abs(max(k[1] for k in flat) - q.YLength) < 0.1, 'the view does not fit the part'
        out.append(lines)
        corners.append(sorted(ends) if len(ends) > 4 else [])
    return out, corners


def table_of(path, head, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def write(out):
    """STEP files, parts, holes, boxes and joints into the folder out, shapes for the drawings into out/src/look.json."""
    step = out / 'step'
    step.mkdir(exist_ok=True)
    made, holes, boxes, look, sheets = [], [], [], {}, {}
    no = 0
    for n, q in PARTS.items():
        s = q['solid']
        b = s.BoundBox
        size = [round(v, 2) for v in (b.XLength, b.YLength, b.ZLength)]
        boxes.append((n, q['group'], *(round(v, 2) + 0.0 for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax))))
        mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.4, AngularDeflection=0.5)
        look[n] = ([[round(c, 2) for c in p.Vector] for p in mesh.Points], [list(f.PointIndices) for f in mesh.Facets], q['group'], q['stuff'])
        if q['stuff'] in ('bought', 'work', 'made here'):
            continue
        no += 1
        each = s.copy()
        if q['count'] > 1 and len(s.Solids) > 1:
            each = s.Solids[0]
        b = each.optimalBoundingBox(False)
        low, top = (b.XMin, b.YMin, b.ZMin), (b.XMax, b.YMax, b.ZMax)
        size = [round(v, 2) for v in (b.XLength, b.YLength, b.ZLength)]
        own = [h for h in q.get('holes', []) if all(low[k] - 0.1 <= h[k] <= top[k] + 0.1 for k in range(3))]
        rho = next(v for k, v in DENSITY.items() if q['stuff'].startswith(k))
        made.append((no, n, q['count'], q['stuff'], 'x'.join(f'{v:g}' for v in size), round(each.Volume * rho / 1e6, 3), len(own), q['group'], q['note']))
        s.exportStep(str(step / f'{n}.step'))
        mine = sorted((WAY[h[3]], *(round(h[k] - low[k], 2) + 0.0 for k in range(3)), h[4], h[5], h[7] + ' ' + h[6]) for h in own)
        holes += [(n, *h) for h in mine]
        seen, corners = views(each)
        sheets[n] = dict(views=seen, corners=corners, holes=mine, stuff=q['stuff'], note=q['note'], count=q['count'], size=size, kg=made[-1][5])
    table_of(out / 'parts.csv', 'no name quantity material size_mm kg_each holes group note'.split(), made)
    table_of(out / 'holes.csv', 'part driven x y z dia deep note'.split(), holes)
    table_of(out / 'boxes.csv', 'part group x0 y0 z0 x1 y1 z1'.split(), boxes)
    rows = []
    for i, j in enumerate(JOINTS):
        name = f"{'ISO 10642' if j['sunk'] else 'ISO 4762'} {j['size']}x{j['long']}"
        into = PARTS[j['into']]['stuff'] if j['into'] in PARTS else 'other'
        rows.append((i + 1, name, len(j['points']), ' + '.join(j['through']), j['into'], into, WAY[j['way']], round(j['clamped'], 2), round(j['long'] - j['clamped'], 2), j['deep'] or '', ' | '.join(' '.join(f'{v:g}' for v in p) for p in j['points']), j['note']))
    table_of(out / 'joints.csv', 'no screw count holds into into_material way clamped_mm in_thread_mm thread_deep_mm places note'.split(), rows)
    Part.makeCompound([q['solid'] for q in PARTS.values()]).exportStep(str(out / 'assembly.step'))
    (out / 'src/look.json').write_text(json.dumps(dict(solids=look, sheets=sheets)), encoding='utf-8')
    print(len(made), 'made parts,', round(sum(m[2] * m[5] for m in made), 1), 'kg,', sum(r[2] for r in rows), 'screws')
