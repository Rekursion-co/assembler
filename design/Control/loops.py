"""Cables and hoses that bend beside a moving group of a cell, as boxes for any place of the axes.

design/<Cell>/data/loops.csv says where each one is clamped and which shape it has. design/src/cellloops.py found them for the played programs.
A way home or a turned part stands at places that no program had, so build_cells.py and design/Lathe/src/turned.py look at the loops once more.
"""

import csv, math, pathlib, sys

import numpy as np

D = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(D / 'src'))


def rows(cell):
    p = D / cell / 'data/loops.csv'
    return list(csv.DictReader(open(p, encoding='utf-8-sig', newline=''))) if p.exists() else []


class Loop:
    """One bundle: two legs with a bend for a straight way, or a bow round an axis."""

    def __init__(s, r, at):
        """at: a point on the axis that the group turns round, or None."""
        six = lambda t: np.array([float(v) for v in t.split()]).reshape(2, 3)
        w = r['shape'].split()
        s.name, s.group, s.on, s.axis = r['loop'], r['group'], r['carried_by'], r['axis']
        s.low, s.high = float(r['low']), float(r['high'])
        s.moving, s.still = six(r['clamp_moving']), six(r['clamp_still'])
        s.kind, s.k, s.v, s.at = w[0], 'xyz'.index(w[1]), [float(v) for v in w[2 if w[0] == 'bow' else 3 :]], at

    def boxes(s, own, on):
        """own, on: how the group and the one that carries it stand now, each as (turn, shift). Boxes (low, high) as the carrier sees them."""
        seen = lambda p: on[0].T @ (own[0] @ p + own[1] - on[1])
        k = s.k
        if s.kind == 'U':
            up, reach, bend = s.v
            a, f = s.moving.copy(), s.still
            a[:, k] += seen(s.moving[0])[k] - s.moving[0][k]
            front = int(up > 0)
            p = (a[front][k] + f[front][k]) / 2 + up * reach
            across = next((i for i in range(3) if i != k and abs(a[0][i] - f[0][i]) > bend), (k + 1) % 3)
            end = p + up * (bend + (a[1][across] - a[0][across]) / 2)
            out = []
            for b in (a, f):
                b = b.copy()
                b[front][k] = p
                out.append((b[0], b[1]))
            lo, hi = np.minimum(a[0], f[0]), np.maximum(a[1], f[1])
            lo[k], hi[k] = min(p, end), max(p, end)
            return [*out, (lo, hi)]
        start, span, r, z, thick = s.v
        i, j = [q for q in range(3) if q != k]
        sign = 1.0 if (i + 1) % 3 == j else -1.0

        def spot(deg, r):
            p = np.zeros(3)
            p[i], p[j], p[k] = s.at[i] + r * math.cos(math.radians(deg)), s.at[j] + sign * r * math.sin(math.radians(deg)), z  # fmt: skip
            return p

        q = seen(spot(0.0, 100.0))
        turned = math.degrees(math.atan2(sign * (q[j] - s.at[j]), q[i] - s.at[i]))
        way = math.copysign(1.0, span)
        bow = way * (
            (abs(span) + way * turned - 48.0) % 360.0 + 48.0
        )  # between 50 and 405 degrees, so only one turn fits
        out = []
        for n in range(41):
            f = n / 40
            p = spot(start + bow * f, r + (r * span / bow - r) * min(min(f, 1 - f) * 8, 1.0))
            out.append((p - thick / 2, p + thick / 2))
        return out


class Look:
    """Which cables touch something while the axes stand at a place. The shapes and the question are those of design/src/cellclash.py."""

    def __init__(s, cell, table=None):
        import cellclash

        s.cc = cellclash
        s.c = c = cellclash.Cell(cell)
        at = {a.group: a.at for a in c.axes if a.turns}
        s.L = [Loop(r, at.get(r['group'])) for r in (rows(cell) if table is None else table)]
        s.around = [r['of'] for r in c.T['around']]
        s.fixed = [np.array([[float(r[k + e]) for k in 'xyz'] for r in c.T['around']]).reshape(-1, 3) for e in '01']
        s.of = {}  # group -> numbers of its parts, middles and half sizes of their boxes
        for g in dict.fromkeys(b.group for b in c.parts):
            on = np.array([i for i, b in enumerate(c.parts) if b.group == g])
            lo, hi = np.array([c.parts[i].lo for i in on]), np.array([c.parts[i].hi for i in on])
            s.of[g] = on, (lo + hi) / 2, (hi - lo) / 2
        s.seen, s.met = {}, {}

    def chain(s, group):
        """Numbers of the axes that carry this group."""
        i = s.c.carries.get(group)
        return frozenset() if i is None else s.chain(s.c.axes[i].on) | {i}

    def hits(s, place):
        """place: axis -> where it stands. Pairs (cable, part)."""
        c, cc = s.c, s.cc
        at = [place[a.name] for a in c.axes]
        key = tuple(round(v / 3) for v in at)
        if key in s.seen:
            return s.seen[key]
        known, out = {}, []
        lo, hi = np.empty((len(c.parts), 3)), np.empty((len(c.parts), 3))
        for g, (on, m, e) in s.of.items():
            R, q = c.pose(g, at, known)
            m, e = m @ R.T + q, e @ np.abs(R).T
            lo[on], hi[on] = m - e, m + e
        for n, q in enumerate(s.L):
            on = c.pose(q.on, at, known)
            all_ = [cc.Body(q.name, q.on, [cc.Shape('box', a, b)], []) for a, b in q.boxes(c.pose(q.group, at, known), on)]  # fmt: skip
            own = {i for i, a in enumerate(c.axes) if a.group == q.group}  # it bends the cable
            maybe = set()
            for me in all_:
                mlo, mhi = cc.bounds(on, me.lo, me.hi)
                maybe |= {int(i) for i in np.where(((lo < mhi) & (hi > mlo)).all(1))[0]}
                near = ((s.fixed[0] < mhi - 0.12) & (s.fixed[1] > mlo + 0.12)).all(1)
                out += [(q.name, s.around[i]) for i in np.where(near)[0]]
            for i in maybe:
                b = c.parts[i]
                turns = own | (s.chain(q.on) ^ s.chain(b.group))  # what carries both changes nothing between them
                k = n, i, *(at[j] for j in sorted(turns))
                if k not in s.met:
                    s.met[k] = any(cc.clash(me, on, b, c.pose(b.group, at, known)) is not None for me in all_)
                if s.met[k]:
                    out.append((q.name, b.name))
        s.seen[key] = out = sorted(set(out))
        return out
