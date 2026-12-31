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
            s.exportStep(f"{folder}/{m['kind']}_{k}.step")
        out['cut'][k] = [half(s, a, 60.0) for a in m['angles']]
    K = list(S)
    for i, a in enumerate(K):
        for b in K[i + 1 :]:
            if S[a].BoundBox.intersect(S[b].BoundBox):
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
