"""What a machinist has to know about a solid, read from its STEP file: faces, bores, outside diameters, tapers, slots, corners, slanted faces, and the lines of three
views. Runs in FreeCAD's Python and is started by sheets.py:  partgeo.py <number> <of how many> <list.json> <result.json>
All sizes in mm from the lowest corner of the part. Nothing is merged: two bearing seats with a gap between them stay two bores.
"""

import FreeCAD, Part, TechDraw  # first, its start-up removes names imported before it
import json, math, sys, collections as C

V = FreeCAD.Vector
FULL = 2 * math.pi - 0.05
KEYS = ('XMin', 'YMin', 'ZMin', 'XMax', 'YMax', 'ZMax')
VIEWS = (  # the direction to the eye, then how the lines of TechDraw turn into the two axes of the view
    ('from above', 0, 1, V(0, 0, 1), lambda x, y: (x, y)),
    ('from the front', 0, 2, V(0, -1, 0), lambda x, y: (y, -x)),
    ('from the right', 1, 2, V(1, 0, 0), lambda x, y: (-y, x)),
)
r2 = lambda v: round(v + 0.0, 2)


def box(s):
    """The exact box. The quick one is too large where a bore is open at the side."""
    q = s.optimalBoundingBox(False, False)
    return [getattr(q, k) for k in KEYS]


kind = lambda f: type(f.Surface).__name__


def inward(f, c):
    """True when the face looks at its own axis: a hole and not a pin."""
    u0, u1, v0, v1 = f.ParameterRange
    m = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2), f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    a = c.Axis
    r = m[0] - c.Center
    r = r - a * r.dot(a)
    return m[1].dot(r) < 0


def angles(f, c, k):
    """Middle direction and width of a round face that is not closed, in the plane across the axis."""
    P = [
        f.valueAt(u, (f.ParameterRange[2] + f.ParameterRange[3]) / 2)
        for u in (f.ParameterRange[0], sum(f.ParameterRange[:2]) / 2, f.ParameterRange[1])
    ]
    i, j = [q for q in range(3) if q != k]
    return [[r2(p[i]), r2(p[j])] for p in P]


def features(s):
    L = box(s)[3:]
    F = dict(
        size=[round(v, 3) for v in L],
        volume=round(s.Volume, 1),
        hole=[],
        pin=[],
        cone=[],
        arc=[],
        slant=[],
        other=[],
        level=[set(), set(), set()],
    )
    G, K = C.defaultdict(list), C.defaultdict(list)
    for f in s.Faces:
        t, c = kind(f), f.Surface
        if t == 'Plane':
            n = f.normalAt(0, 0)
            k = max(range(3), key=lambda i: abs(n[i]))
            if abs(n[k]) > 0.99999:
                F['level'][k].add(r2(f.Vertexes[0].Point[k]))
            else:
                F['slant'].append(
                    dict(
                        normal=[round(v, 4) for v in n], at=sorted({tuple(r2(v) for v in q.Point) for q in f.Vertexes})
                    )
                )
            continue
        if t in ('Cylinder', 'Cone'):
            k = max(range(3), key=lambda i: abs(c.Axis[i]))
            if abs(c.Axis[k]) > 0.99999:
                b = f.BoundBox
                a = 'XYZ'[k]
                u0, u1, v0, v1 = f.ParameterRange
                e = (r2(getattr(b, a + 'Min')), r2(getattr(b, a + 'Max')), abs(u1 - u0))
                if t == 'Cylinder':
                    q = [r2(v) for v in c.Center]
                    q[k] = 0.0
                    G[k, *q, r2(2 * c.Radius), inward(f, c)].append((*e, angles(f, c, k)))
                else:
                    q = f.valueAt(u0, v0), f.valueAt(u0, v1)
                    o = c.Apex
                    rad = [math.hypot(*[p[i] - o[i] for i in range(3) if i != k]) for p in q]
                    m = [r2(v) for v in o]
                    m[k] = 0.0
                    ends = sorted(((r2(p[k]), r2(2 * x)) for p, x in zip(q, rad)))
                    K[k, *m, inward(f, c), ends[0], ends[1]].append(e[2])
                continue
            along = [(q.Point - c.Center).dot(c.Axis) for q in f.Vertexes]
            ends = [[r2(v) for v in c.Center + c.Axis * w] for w in (min(along), max(along))]
            F['slant'].append(
                dict(
                    normal=[round(v, 4) for v in c.Axis],
                    round=r2(2 * getattr(c, 'Radius', 0)),
                    hollow=inward(f, c),
                    at=[tuple(r2(v) for v in q.Point) for q in f.Vertexes],
                    ends=ends,
                )
            )
            continue
        b = f.BoundBox
        F['other'].append(
            dict(
                kind=t,
                box=[r2(getattr(b, q)) for q in KEYS],
                r=r2(getattr(c, 'MinorRadius', getattr(c, 'Radius', 0)) or 0),
            )
        )
    for (k, x, y, z, d, hollow), Q in sorted(G.items()):
        Q.sort(key=lambda q: q[:3])
        runs = []
        for a, b, w, m in Q:
            if runs and a <= runs[-1][1] + 0.03 and (a < runs[-1][1] - 0.03 or runs[-1][2] > FULL):
                runs[-1][1] = max(b, runs[-1][1])
                runs[-1][2] += w
                runs[-1][3].append(m)
            elif runs and a <= runs[-1][1] + 0.03 and abs(runs[-1][2] - w) < 0.02:
                runs[-1][1] = b  # the same open round goes on
            else:
                runs.append([a, b, w, [m]])
        for a, b, w, M in runs:
            e = dict(axis='xyz'[k], x=x, y=y, z=z, d=d, a=a, b=b)
            if w > FULL:
                F['hole' if hollow else 'pin'].append(e)
            else:
                F['arc'].append(dict(e, hollow=hollow, turn=round(math.degrees(min(w, 2 * math.pi))), ends=M))
    for (k, x, y, z, hollow, p, q), w in sorted(K.items()):
        F['cone'].append(
            dict(
                axis='xyz'[k],
                x=x,
                y=y,
                z=z,
                a=p[0],
                b=q[0],
                d0=p[1],
                d1=q[1],
                hollow=hollow,
                turn=round(math.degrees(min(sum(w), 2 * math.pi))),
            )
        )
    F['level'] = [sorted(v) for v in F['level']]
    F['slant'].sort(key=lambda q: q['at'])
    F['other'].sort(key=lambda q: q['box'])
    return F


def lines(s):
    out = []
    for name, i, j, d, turn in VIEWS:
        r = TechDraw.projectEx(s, d)
        seen, hid = [], []
        for n, g in enumerate(r):
            for e in g.Edges if n not in (4, 9) and g.Edges else ():
                try:
                    if type(e.Curve).__name__ in ('Line', 'LineSegment'):
                        P = [q.Point for q in e.Vertexes]
                    else:
                        P = e.discretize(Deflection=max(0.02, s.BoundBox.DiagonalLength / 4000))
                except Exception:
                    continue
                Q = [turn(p[0], p[1]) for p in P]
                if len(Q) > 1 and math.dist(Q[0], Q[1]) + len(Q) > 2.01:
                    (seen if n < 5 else hid).append([[r2(a), r2(b)] for a, b in Q])
        out.append(dict(name=name, i=i, j=j, seen=seen, hidden=hid))
    return out


def whole(s):
    """A face that is only cut in two by a line, without a step, is one face."""
    try:
        q = s.removeSplitter()
    except Exception:  # FreeCAD cannot do it for one rail: its split faces stay
        return s
    q = q.Solids[0] if len(q.Solids) == 1 else s
    return q if q.isValid() and abs(q.Volume - s.Volume) < 1e-3 * max(1, s.Volume**0.5) else s


def one(path):
    S = Part.read(path).Solids
    s = whole(max(S, key=lambda q: q.Volume))
    b = box(s)
    s.translate(V(*(-v for v in b[:3])))
    F = features(s)
    F['pieces'] = len(S)
    F['views'] = lines(s)
    return F


if __name__ == '__main__' and len(sys.argv) > 4:
    i, n = int(sys.argv[1]), int(sys.argv[2])
    R = {}
    for p in json.load(open(sys.argv[3], encoding='utf-8'))[i::n]:
        try:
            R[p] = one(p)
        except Exception as x:
            R[p] = dict(error=f'{type(x).__name__}: {x}')
    json.dump(R, open(sys.argv[4], 'w'))
