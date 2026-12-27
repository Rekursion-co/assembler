"""Builds the solids of cell parts from boxes, round bars and holes, and reads features and three views from them. Runs in FreeCAD's Python and is started by cellsheets.py:
cellsolid.py <number> <of how many> <list.json> <result.json>. The solids are not kept."""

import FreeCAD, Part  # first, its start-up removes names imported before it
import json, pathlib, sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import partgeo as g

V = FreeCAD.Vector


def body(q):
    """q: kind, lower corner, upper corner, radius, inner radius, axis"""
    kind, lo, hi, r, inner, k = q
    if kind == 'box':
        return Part.makeBox(*(b - a for a, b in zip(lo, hi)), V(*lo))
    way = V(*(1.0 if i == k else 0.0 for i in range(3)))
    s = Part.makeCylinder(r, hi[k] - lo[k], V(*lo), way)
    return s.cut(Part.makeCylinder(inner, hi[k] - lo[k], V(*lo), way)) if inner else s


def one(p):
    A, B = [body(q) for q in p['add']], [body(q) for q in p['cut']]
    s = A[0].multiFuse(A[1:]) if len(A) > 1 else A[0]
    s = s.cut(B) if B else s
    n = len(s.Solids)
    s = g.whole(s.Solids[0]) if n == 1 else s
    F = g.features(s)
    F['pieces'], F['views'] = n, g.lines(s)
    F['corner'] = g.box(s)[:3]
    return F


if __name__ == '__main__':
    i, n = int(sys.argv[1]), int(sys.argv[2])
    R = {}
    for key, p in list(json.load(open(sys.argv[3], encoding='utf-8')).items())[i::n]:
        try:
            R[key] = one(p)
        except Exception as x:
            R[key] = dict(error=f'{type(x).__name__}: {x}')
    json.dump(R, open(sys.argv[4], 'w'))
