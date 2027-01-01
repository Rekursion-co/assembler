"""Builds the parts of own motors as solids, looks for parts that run into each other, and cuts each motor open for its picture.
Runs in FreeCAD's Python and is started by ownmotors.py:  ownsolids.py <list.json> <folder> <result.json>"""

import FreeCAD, Part  # first, its start-up removes names imported before it
import json, math, sys

V = FreeCAD.Vector


def poly(P, a, b):
    P = [V(x, y, a) for x, y in P]
    return Part.Face(Part.makePolygon(P + P[:1])).extrude(V(0, 0, b - a))


def shape(o):
    kind, *v = o
    if kind == 'cyl':
        r, a, b, x, y = v
        return Part.makeCylinder(r, b - a, V(x, y, a))
    if kind == 'ring':
        i, r, a, b = v
        return Part.makeCylinder(r, b - a, V(0, 0, a)).cut(Part.makeCylinder(i, b - a + 2, V(0, 0, a - 1)))
    if kind == 'box':
        x0, x1, y0, y1, a, b = v
        return Part.makeBox(x1 - x0, y1 - y0, b - a, V(x0, y0, a))
    if kind == 'cylx':
        r, a, b, y, z = v
        return Part.makeCylinder(r, b - a, V(a, y, z), V(1, 0, 0))
    if kind == 'cyly':
        r, a, b, x, z = v
        return Part.makeCylinder(r, b - a, V(x, a, z), V(0, 1, 0))
    if kind == 'polyx':  # an outline in y and z, drawn out along x
        P, a, b = v
        P = [V(a, y, z) for y, z in P]
        return Part.Face(Part.makePolygon(P + P[:1])).extrude(V(b - a, 0, 0))
    if kind == 'polyy':  # an outline in x and z, drawn out along y
        P, a, b = v
        P = [V(x, a, z) for x, z in P]
        return Part.Face(Part.makePolygon(P + P[:1])).extrude(V(0, b - a, 0))
    if (
        kind == 'fan'
    ):  # blades of a wheel round z, each twisted from the hub to its tip: number, radii, middle in z, (long, degrees from the plane of the wheel) at both ends, thickness
        n, r0, r1, z, foot, tip, thick = v
        W = []
        for r, (long, deg) in ((r0, foot), (r1, tip)):
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            Q = [(a * long / 2, b * thick / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            Q = [V(r, a * c - b * s, z + a * s + b * c) for a, b in Q]
            W.append(Part.makePolygon(Q + Q[:1]))
        B = [Part.makeLoft(W, True, True) for _ in range(int(n))]
        for i, b in enumerate(B):
            b.rotate(V(0, 0, 0), V(0, 0, 1), 360 * i / n)
        return B[0].multiFuse(B[1:]).common(Part.makeCylinder(r1 - 0.05, 200, V(0, 0, z - 100)))
    if kind in (
        'turnx',
        'turnz',
    ):  # (radius, place along the axis) turned round an axis along x at (y, z), or along z at (x, y)
        P, p, q = v
        if kind == 'turnx':
            P, o, d = [V(a, p + r, q) for r, a in P], V(0, p, q), V(1, 0, 0)
        else:
            P, o, d = [V(p + r, q, a) for r, a in P], V(p, q, 0), V(0, 0, 1)
        return Part.Face(Part.makePolygon(P + P[:1])).revolve(o, d, 360)
    return poly(*v)


def solid(ops):
    """Everything that is added first, then everything that is taken away, in the order of the list."""
    s = None
    for i, (sign, o) in enumerate(ops):
        q = shape(o)
        if s is None:
            s = q
        elif sign > 0:
            s = s.fuse(q)
        else:
            s = s.cut(q)
    return s.removeSplitter()


def half(s, angle, far):
    """Outlines of the cut through one half plane: from the axis outwards at this angle, as [distance from the axis, z]."""
    c, w = math.cos(angle), math.sin(angle)
    b = s.BoundBox
    P = [V(c * u, w * u, z) for u, z in ((0, b.ZMin - 1), (far, b.ZMin - 1), (far, b.ZMax + 1), (0, b.ZMax + 1))]
    cut = Part.Face(Part.makePolygon(P + P[:1])).common(s)
    out = []
    for f in cut.Faces:
        out.append([[[round(p.x * c + p.y * w, 3), round(p.z, 3)] for p in w_.discretize(Deflection=0.02)] for w_ in f.Wires])  # fmt: skip
    return out


def one(m, folder):
    S = {}
    for p in m['parts']:
        if p['ops']:
            S[p['key']] = solid(p['ops'])
    out = dict(parts={}, clash=[], cut={})
    for k, s in S.items():
        b = s.optimalBoundingBox(False, False)
        out['parts'][k] = dict(volume=round(s.Volume, 2), solids=len(s.Solids), valid=s.isValid(), box=[round(v, 3) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)])  # fmt: skip
        if k in m['draw']:
            # a soft part is drawn as it is cut, and stands bent in its place
            flat = m.get('flat', {}).get(k)
            q = solid(flat) if flat else s
            if len(q.Solids) > 1 and max(v.Volume for v in q.Solids) - min(v.Volume for v in q.Solids) < 0.01:
                q = q.Solids[0]  # several equal pieces stand in the motor, and the workshop makes one after the other
            q.exportStep(f"{folder}/{m['kind']}_{k}.step")
        out['cut'][k] = [half(s, a, m.get('far', 60.0)) for a in m['angles']]
    K = list(S)
    ghost = set(m.get('ghost', ()))  # parts of the motor behind the head: they were looked at with their own kind
    for i, a in enumerate(K):
        for b in K[i + 1 :]:
            if not {a, b} <= ghost and S[a].BoundBox.intersect(S[b].BoundBox):
                v = S[a].common(S[b]).Volume
                if v > 0.01:
                    out['clash'].append([a, b, round(v, 2)])
    return out


if __name__ == '__main__' and len(sys.argv) > 3:
    R = {}
    for m in json.load(open(sys.argv[1], encoding='utf-8')):
        try:
            R[m['kind']] = one(m, sys.argv[2])
        except Exception as x:
            R[m['kind']] = dict(error=f'{type(x).__name__}: {x}')
    json.dump(R, open(sys.argv[3], 'w'))
