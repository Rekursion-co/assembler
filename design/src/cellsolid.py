"""Builds the solids of cell parts from boxes, round bars and holes, and reads features and three views from them. Runs in FreeCAD's Python and is started by cellsheets.py:
cellsolid.py <number> <of how many> <list.json> <result.json>. The solids are not kept, unless a folder for STEP files stands behind it (partmodels.py).
"""

import FreeCAD, Part  # first, its start-up removes names imported before it
import json, pathlib, sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import partgeo as g

V = FreeCAD.Vector


def body(q):
    """q: kind, lower corner or start, upper corner or end, radius, inner radius"""
    kind, lo, hi, r, inner = q
    if kind == 'box':
        return Part.makeBox(*(b - a for a, b in zip(lo, hi)), V(*lo))
    way = V(*hi) - V(*lo)
    s = Part.makeCylinder(r, way.Length, V(*lo), way)
    return s.cut(Part.makeCylinder(inner, way.Length, V(*lo), way)) if inner else s


def one(p, step=None):
    A, B = [body(q) for q in p['add']], [body(q) for q in p['cut']]
    s = A[0].multiFuse(A[1:]) if len(A) > 1 else A[0]
    s = s.cut(B) if B else s
    n = len(s.Solids)
    volume = s.Volume  # joining split faces has turned a face inside out once, the volume was wrong after it
    s = g.whole(s.Solids[0]) if n == 1 else s
    corner = [round(v, 3) + 0.0 for v in g.box(s)[:3]]
    s.translate(
        V(*(-v for v in corner))
    )  # a cut may take the corner away. All sizes count from the corner that is left
    if step:
        s.exportStep(step)
        return dict(
            size=[round(b - a, 2) for a, b in zip(g.box(s)[:3], g.box(s)[3:])],
            cm3=volume / 1000,
            solids=n,
            valid=s.isValid(),
        )
    F = g.features(s)
    F['pieces'], F['views'], F['corner'], F['volume'] = n, g.lines(s), corner, round(volume, 1)
    return F


if __name__ == '__main__':
    i, n = int(sys.argv[1]), int(sys.argv[2])
    R = {}
    for key, p in list(json.load(open(sys.argv[3], encoding='utf-8')).items())[i::n]:
        try:
            R[key] = one(p, str(pathlib.Path(sys.argv[5]) / f'{key}.step') if len(sys.argv) > 5 else None)
        except Exception as x:
            R[key] = dict(error=f'{type(x).__name__}: {x}')
    json.dump(R, open(sys.argv[4], 'w'))
