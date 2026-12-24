"""Draws any solid: three views with outside sizes and a table of its round holes. Used for the hand stations, brackets and stage parts. Needs FreeCAD's Python."""

import math

AX = [((0, 1), 2, 'from above'), ((0, 2), 1, 'from the front'), ((1, 2), 0, 'from the side')]


def metal(s, o, k, at, d, a, b):
    """Volume of the solid inside a cylinder of diameter d along axis k from a to b, all measured from the corner o."""
    import FreeCAD, Part

    p, n = [at[i] + o[i] for i in range(3)], [0, 0, 0]
    p[k], n[k] = a + o[k], 1
    return s.common(Part.makeCylinder(d / 2 - 0.05, b - a, FreeCAD.Vector(*p), FreeCAD.Vector(*n))).Volume


def runs(s, o, key, F):
    """The pieces of wall on one line, joined to one hole where only air lies between them."""
    k, *at, d = key
    R = [list(F[0])]
    for a, b, w in F[1:]:
        if a <= R[-1][1] + 0.05 or metal(s, o, k, at, d, R[-1][1], a) < 0.5:
            R[-1][1], R[-1][2] = max(b, R[-1][1]), R[-1][2] + w
        else:
            R.append([a, b, w])
    return [(a, b) for a, b, w in R if w > 4.4 or len(R) == 1]


def holes(s):
    """Round holes and bores as (axis, x, y, z, diameter, depth, through), measured from the lowest corner of the part. Outside round faces are left out.
    Two holes on one line that come from opposite sides stay two when metal stands between them. Across air they are one hole for one drill.
    """
    bb = s.BoundBox
    o = (bb.XMin, bb.YMin, bb.ZMin)
    L = (bb.XLength, bb.YLength, bb.ZLength)
    G = {}
    for f in s.Faces:
        c = f.Surface
        if type(c).__name__ != 'Cylinder':
            continue
        k = max(range(3), key=lambda i: abs(c.Axis[i]))
        if abs(c.Axis[k]) < 0.999:
            continue
        u0, u1, v0, v1 = f.ParameterRange
        p = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        r = p - c.Center
        r[k] = 0
        if n.dot(r) > 0:
            continue  # points away from the axis: an outside face
        a, b = sorted(f.BoundBox.__getattribute__('XYZ'[k] + q) - o[k] for q in ('Min', 'Max'))
        q = [round(c.Center[i] - o[i], 2) for i in range(3)]
        q[k] = 0
        G.setdefault((k, *q, round(2 * c.Radius, 2)), []).append((a, b, abs(u1 - u0)))
    out = []
    for (k, x, y, z, d), a, b in (
        (key, a, b)
        for key, F in sorted(G.items())
        if sum(q[2] for q in F) >= 6.2  # less is part of a round corner, not a hole
        for a, b in runs(s, o, key, sorted(F))
    ):
        P = [x, y, z]
        P[k] = round(b if L[k] - b < a else a, 2) if a > 0.02 or b < L[k] - 0.02 else round(b, 2)
        out.append(('xyz'[k], *P, d, round(b - a, 2), a < 0.02 and b > L[k] - 0.02))
    return out


def sheet(pdf, s, title, lines, tab=None):
    """One page. lines: text under the title. tab: rows of the hole table, made from the solid when missing."""
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    bb = s.BoundBox
    L = (bb.XLength, bb.YLength, bb.ZLength)
    o = (bb.XMin, bb.YMin, bb.ZMin)
    fig = plt.figure(figsize=(11.7, 8.3))
    H = holes(s) if tab is None else tab
    m = max(L[0] + L[1], L[1] + L[2], 1.0)
    sc = min(5.0 / (L[0] + L[1]), 5.9 / (L[2] + L[1]), 5.0)
    at = {(0, 2): (0.07, 0.11), (1, 2): (0.07 + (L[0] * sc + 0.9) / 11.7, 0.11)}
    at[0, 1] = (0.07, 0.11 + (L[2] * sc + 0.9) / 8.3)
    lev = [
        sorted({round((v.Point[i]) - o[i], 2) for e in s.Edges if type(e.Curve).__name__ == 'Line' for v in e.Vertexes})
        for i in range(3)
    ]
    for (a, b), k, name in AX:
        ax = fig.add_axes([*at[a, b], L[a] * sc / 11.7, L[b] * sc / 8.3])
        ax.set_xlim(0, L[a])
        ax.set_ylim(0, L[b])
        ax.axis('off')
        for e in s.Edges:
            try:
                P = e.discretize(2 if type(e.Curve).__name__ == 'Line' else 24)
            except Exception:
                continue
            ax.plot([p[a] - o[a] for p in P], [p[b] - o[b] for p in P], '-k', lw=0.55, clip_on=False)
        for n, h in enumerate(H):
            if h[0] == 'xyz'[k]:
                ax.plot(h[1 + a], h[1 + b], '+', color='#b00', ms=5, mew=0.5, clip_on=False)
                ax.annotate(
                    str(n + 1),
                    (h[1 + a], h[1 + b]),
                    fontsize=5,
                    color='#b00',
                    xytext=(2, 2),
                    textcoords='offset points',
                )
        for i, side in ((a, 0), (b, 1)):  # every step, measured from the lowest corner
            last = -99.0
            for v in lev[i]:
                if len(lev[i]) > 24 and v not in (0, lev[i][-1]) or (v - last) * sc < 0.09 and v != lev[i][-1]:
                    continue
                last = v
                ax.annotate(
                    f'{v:g}',
                    (v, 0) if side == 0 else (0, v),
                    xytext=(0, -5) if side == 0 else (-3, 0),
                    textcoords='offset points',
                    ha='center' if side == 0 else 'right',
                    va='top' if side == 0 else 'center',
                    rotation=90 if side == 0 else 0,
                    fontsize=5.5,
                )
        ax.annotate(name, (0, L[b]), xytext=(0, 4), textcoords='offset points', fontsize=5.5, color='#555')
    fig.text(0.60, 0.95, title, fontsize=11, weight='bold')
    y = 0.925
    for l in lines:
        fig.text(0.60, y, l[:95], fontsize=7)
        y -= 0.017
    fig.text(
        0.60,
        y - 0.005,
        f"{'No.':<4} {'from':<4} {'x':<8} {'y':<8} {'z':<8} {'dia':<7} deep",
        fontsize=6,
        family='monospace',
        color='#b00',
    )
    y -= 0.02
    for n, h in enumerate(H[:46]):
        fig.text(
            0.60,
            y,
            f'{n + 1:<4} {h[0]:<4} {h[1]:<8g} {h[2]:<8g} {h[3]:<8g} {h[4]:<7g} '
            + ('through' if h[6] else f'{h[5]:g}')
            + (f'  {h[7]}' if len(h) > 7 else ''),
            fontsize=6,
            family='monospace',
        )
        y -= 0.0148
    if len(H) > 46:
        fig.text(0.60, y, f'and {len(H) - 46} more in the hole table file', fontsize=6)
    fig.text(
        0.05,
        0.02,
        'mm. From the lowest corner of the part. General tolerance ISO 2768-mK, edges broken 0.3. Not signed off.',
        fontsize=6,
        color='#555',
    )
    pdf.savefig(fig)
    plt.close(fig)
