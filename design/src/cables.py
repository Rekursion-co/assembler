"""Room for the cables of every moving group. Motors and sensors ride on moving parts. Their cables run in spiral wrap from a clamp on the moving part to a clamp on
the part that carries it. This script looks for a free place for that loop: clear of every body of the machine and of its neighbours, in every recorded pose.

A straight move gets a flat U loop. A turning group gets a coil in a free ring about its axis. Where neither fits and only small currents flow, flat cable does it. A group that rides on another moving group ends its loop there, and the
next loop starts there. Writes data/cable_loops.csv. python cables.py [MACHINE ...] prints only. --seed puts a body into every loop: all of them must be found.
"""

import collections as C, concurrent.futures as cf, csv, itertools, json, math, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np
from brackets import box, swept

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
AIR = 4.0  # mm: wall of the spiral wrap, 1 mm, and 1 mm of air, on both sides
TIGHT = 10.0  # straight piece between clamp and bend
CLIP = 20.0  # length of a clamp along the cable
SMALL = 3.0  # degrees, a turn that a slack loop takes without a coil
ANGLE = 120.0  # longest strap on a moving part, both legs together
POST = 250.0  # longest post for the clamp that stands still on the machine, flat bar 20 x 5
# Radius of the middle of the cable in the bend, 7.5 times its thickness (assumption: the usual limit of makers for cables that move, to be compared with the sheet of
# the bought cable). Cables of step and servo motors are taken as 6 mm thick, leads of sensors, cameras and small actuators as 4 mm.
THICK, THIN = 45.0, 30.0
SECTION = {
    True: 2 * 6.0**2,
    False: 4.0**2,
}  # squared thickness: a motor has one cable for its current and brake and one for its encoder, all others have one lead
# The air hose of a machine with a suction tool, outside 6 or 4 mm: it may bend round 15 or 10 mm, and it is never laid flat
AIR_HOSE = {'6x4': 'air hose 6 mm', '4x2.5': 'air hose 4 mm'}
# Where a round bundle finds no place and only small currents flow: flat cable with 10 cores at 1 mm, 0.3 mm thick and 11 mm wide, up to 1.2 A for each core (Molex
# Premo-Flex). Radius 10 mm: bench trial with the bought cable, planning/trials.csv
FLAT_R, LAYER, FLAT_W = 10.0, 0.5, 15.0
SIDEWAYS = 90.0  # so far a loop may be pushed across its own direction
nm = lambda s: re.sub(r' wall ?\d', '', s)


def still(q, a, b):
    """True when two groups never move against each other."""
    if q['spin'].get(a) != q['spin'].get(b):
        return False
    z = [0, 0, 0]
    d = [[o.get(a, z)[i] - o.get(b, z)[i] for i in range(3)] for o in q['poses'] or [{}]]
    return all(abs(v[i] - d[0][i]) < 0.05 for v in d for i in range(3))


def travel(q, g, h):
    """Smallest and largest place of group g seen from group h."""
    z = [0, 0, 0]
    d = np.array([[o.get(g, z)[i] - o.get(h, z)[i] for i in range(3)] for o in q['poses'] or [{}]], float)
    return d.min(0), d.max(0)


def parents(q, gs, ed):
    """Which group carries which: from the drives between them, else the group against which it moves in the fewest directions."""
    root = 'fixed' if 'fixed' in gs else max(gs, key=lambda g: sum(p['group'] == g for p in q['parts']))
    up = {root: None}
    for g in gs:
        if g != root and still(q, g, root):
            up[g] = None

    def dof(g, h):
        a, b = travel(q, g, h)
        return sum((b - a) > 5.0) + (q['spin'].get(g) != q['spin'].get(h))

    far = lambda g, h: round(float(np.max(np.subtract(*travel(q, g, h)[::-1]))), 1)
    # always the group that hangs on the tree most simply. Then a drive between the two decides, then the shorter way (telescopes)
    while gs - set(up):
        rest = [(g, h) for g in gs - set(up) for h in up]
        # two sides that only move alike do not carry each other: without a drive between them they count like one step
        *_, b, a = min(
            (max(dof(g, h), h not in ed.get(g, ())), h not in ed.get(g, ()), far(g, h), h != root, g, h)
            for g, h in rest
        )
        up[b] = a
    return up, root


def steps(m):
    """What the control program moves together: for every step the ways of its axes, also on the way back after a stop."""
    out = []
    P = json.loads((H / 'Control/plant.json').read_text(encoding='utf-8'))['machines'].get(m, {}).get('moves', {})
    for name, L in P.items():
        at = C.Counter()
        if name.endswith(' (way back)'):
            for x in P[name[:-11]]:
                at.update({a: v - at[a] for a, v in x['to'].items()})
        for x in L:
            out.append([abs(v - at[a]) for a, v in x['to'].items() if abs(v - at[a]) > 0.05])
            at.update({a: v - at[a] for a, v in x['to'].items()})
    return out


def real(m, q):
    """The recorded moves without the jumps to the start that the program does not make: there it goes back step by step, over the same ground as on the way out.
    A jump is real when one step of the program holds all its ways. Belts and leaves make a half or a fifth of the way of their axis.
    """
    S = steps(m)
    z = [0, 0, 0]
    own = {p['group'] for p in q['parts'] if not p['payload']}  # a work piece that starts again is the next job

    def ways(i):
        a, b = q['poses'][i], q['poses'][0]
        return {round(abs(float(v)), 1) for g in own for v in np.subtract(a.get(g, z), b.get(g, z))} - {0.0}

    fits = lambda v, s: any(abs(v * k - w) < 1.0 for w in s for k in (1, 2)) or any(
        v < w and v % (w / 5) < 0.5 for w in s
    )
    return [[i, j] for i, j in q['moves'] if j or i < 2 or not S or any(all(fits(v, s) for v in ways(i)) for s in S)]


def wide(load):
    """Width of a round bundle with its wrap and air. The cables fill about 70 % of it. load: sum of the squared thicknesses."""
    return max(12, math.ceil(1.2 * math.sqrt(load) + AIR))


def clear(lo, hi, O):
    """Which of these candidate boxes meet no obstacle. lo, hi: n x 3; O: m x 2 x 3."""
    ok = np.ones(len(lo), bool)
    for i in range(0, len(lo), 4000):
        a, b = lo[i : i + 4000, None], hi[i : i + 4000, None]
        ok[i : i + 4000] = ~np.any(np.all((a < O[None, :, 1] - 0.05) & (b > O[None, :, 0] + 0.05), axis=2), axis=1)
    return ok


CELL = 4.0  # mm


class Grid:
    """Cells that any obstacle touches, summed up along all axes: a box can be asked in one step, however many obstacles there are."""

    def __init__(s, O, lo, hi):
        s.lo = np.asarray(lo, float)
        n = np.ceil((np.asarray(hi, float) - s.lo) / CELL).astype(int)
        O = np.unique(np.round(O, 1), axis=0)
        O = O[np.all((O[:, 0] < s.lo + n * CELL) & (O[:, 1] > s.lo), axis=1)]
        occ = np.zeros(n, np.int32)
        a = np.clip(np.floor((O[:, 0] + 0.05 - s.lo) / CELL), 0, n).astype(int)
        b = np.clip(np.ceil((O[:, 1] - 0.05 - s.lo) / CELL), 0, n).astype(int)
        for (i, j, k), (u, v, w) in zip(a, b):
            occ[i:u, j:v, k:w] = 1
        s.n = n
        s.near = O
        s.sum = np.zeros(n + 1, np.int64)
        s.sum[1:, 1:, 1:] = occ.cumsum(0).cumsum(1).cumsum(2)

    def free(s, lo, hi):
        """Boxes that lie in the grid and touch no occupied cell."""
        a = np.floor((lo - s.lo) / CELL + 1e-6).astype(int)
        b = np.ceil((hi - s.lo) / CELL - 1e-6).astype(int)
        ok = np.all(a >= 0, axis=1) & np.all(b <= s.n, axis=1)
        a, b = np.clip(a, 0, s.n), np.clip(b, 0, s.n)
        v = 0
        for c in itertools.product((0, 1), repeat=3):
            q = [np.where(c[i], b[:, i], a[:, i]) for i in range(3)]
            v = v + (1 if sum(c) % 2 else -1) * s.sum[q[0], q[1], q[2]]
        return ok & (v == 0)


def strap(E, own, O, along, most=None, screw=12.0):
    """A straight strap from this clamp to a body of the group that carries it, or None. own: its bodies, O: everything seen from that group."""
    most = most or ANGLE
    best = None
    B = np.asarray(own)
    gap_ = np.maximum(B[:, 0] - E[1], E[0] - B[:, 1])
    B = B[(np.maximum(gap_, 0).sum(1) <= most) & ((gap_ > 0.1 - screw).sum(1) <= 2)]
    B = B[np.argsort(np.maximum(np.maximum(B[:, 0] - E[1], E[0] - B[:, 1]), 0).sum(1))][:12]  # the nearest ones
    if not len(B):
        return None
    own = list(B)
    O = O[np.all((O[:, 0] < E[1] + most + screw) & (O[:, 1] > E[0] - most - screw), axis=1)]
    for b in own:
        for d in range(3):
            if d == along:
                continue
            o = [i for i in range(3) if i != d]
            lo, hi = np.maximum(E[0], b[0]), np.minimum(E[1], b[1])
            if any(hi[i] - lo[i] < screw - 0.1 for i in o):  # room for the screw
                continue
            for a, z in ((E[1][d], b[0][d]), (b[1][d], E[0][d])):
                gap = z - a
                if not -0.05 <= gap <= most or best and best[0] <= gap:
                    continue
                s = np.array([lo, hi])
                s[0][d], s[1][d] = a, max(z, a)
                if gap > 0.1 and not clear(s[:1], s[1:], O)[0]:
                    continue
                best = (gap, d, s, 1 if a == E[1][d] else -1)
    if best:
        return best
    for b in own:  # an angle: first out in direction d, then in direction e to the body
        for d, e in itertools.permutations(range(3), 2):
            i = 3 - d - e
            lo, hi = max(E[0][i], b[0][i]), min(E[1][i], b[1][i])
            if hi - lo < screw - 0.1 or d == along:
                continue
            for sd in (1, -1):
                n = np.array([E[0], E[1]])  # first leg
                n[0][i], n[1][i] = lo, hi
                if sd > 0:
                    x = max(b[0][d], E[1][d])
                    n[0][d], n[1][d] = E[1][d], x + screw
                    m = [x, x + screw]
                    if x + screw > b[1][d]:
                        continue
                else:
                    x = min(b[1][d], E[0][d])
                    n[0][d], n[1][d] = x - screw, E[0][d]
                    m = [x - screw, x]
                    if x - screw < b[0][d]:
                        continue
                for a, z in ((E[1][e], b[0][e]), (b[1][e], E[0][e])):
                    long = n[1][d] - n[0][d] + z - a
                    if z - a < -0.05 or long > most or best and best[0] <= long:
                        continue
                    f = n.copy()
                    f[0][d], f[1][d] = m
                    f[0][e], f[1][e] = min(a, E[0][e]) if a == E[1][e] else a, z if a == E[1][e] else E[1][e]
                    if clear(np.array([n[0], f[0]]), np.array([n[1], f[1]]), O).all():
                        best = (long, d, np.array([np.minimum(n[0], f[0]), np.maximum(n[1], f[1])]), sd)
    return best


def loop(q, g, h, see, own, R, load, small=None, flat=None):
    """Flat U loop for a straight move of g on h. Gives the row of the table, or the reason why there is none.
    small: (axis, mm) for a part that only tilts a little, the loop then takes this way to both sides.
    flat: (thickness, width) of a stack of flat cables instead of a round bundle."""
    a0, a1 = travel(q, g, h)
    if small:
        a0, a1 = a0.copy(), a1.copy()
        a0[small[0]] -= small[1]
        a1[small[0]] += small[1]
    way = a1 - a0
    k = int(np.argmax(way))
    screw = 8.0 if flat else 12.0  # M3 for a flat cable, M4 for a bundle
    s, across = float(way[k]), float(sorted(way)[1])
    if across > SIDEWAYS:
        return f'moves {s:.0f} and {across:.0f} mm in two directions against {h}'
    Oh, Og = see(h), see(g)
    fixed = h == 'fixed'
    P = np.array(own[g])
    lo_, hi_ = P[:, 0].min(0) - ANGLE, P[:, 1].max(0) + ANGLE
    far = 2 * R + max(wide(load), *(flat or [0])) + TIGHT
    G = Grid(Oh, lo_ + np.minimum(a0, 0) - far, hi_ + np.maximum(a1, 0) + far)
    if not fixed:  # a long post may leave the grid
        Oh = G.near
    Og = Og[np.all((Og[:, 0] < hi_ + 80) & (Og[:, 1] > lo_ - 80), axis=1)]
    for grid, n in ((12.0, 1), (12.0, 2), (12.0, 3), (4.0, 1), (4.0, 2), (4.0, 3)):
        W = wide(load / n)  # thick bundles may lie flat: up to three wraps side by side
        if n > 1 and (flat or W >= wide(load / (n - 1))):
            continue
        W, Q = flat or (W, n * W)
        found = []
        grid = max(grid, (np.prod(hi_ - lo_) / 6e5) ** (1 / 3))  # at most 600,000 places in each direction
        for a, up, side in itertools.product([i for i in range(3) if i != k], (1, -1), (1, -1)):
            t = 3 - k - a
            # moving end at rest pose 0: its clamp starts at u, the loop runs from there in the direction up
            u, v, w = np.meshgrid(*[np.arange(lo_[i], hi_[i], grid) for i in (k, a, t)], indexing='ij')
            u, v, w = u.ravel(), v.ravel(), w.ravel()
            E = np.zeros((len(u), 2, 3))  # clamp on the moving part, in the place of pose 0
            E[:, 0, k], E[:, 1, k] = u, u + CLIP
            E[:, 0, a], E[:, 1, a] = v, v + W
            E[:, 0, t], E[:, 1, t] = w, w + Q
            B = E.copy()  # whole room of the loop, seen from the carrier
            B[:, 0] += a0
            B[:, 1] += a1
            end = TIGHT + R + W / 2
            B[:, 1 if up > 0 else 0, k] += up * end
            B[:, 1 if side > 0 else 0, a] += side * 2 * R
            ok = G.free(B[:, 0], B[:, 1])
            E, B = E[ok], B[ok]
            near = np.full(len(E), 1e9)
            for b in P:  # a body of the group must stand beside the clamp
                gap = np.maximum(b[0] - E[:, 1], E[:, 0] - b[1])
                out = np.maximum(gap, 0).sum(1)
                near = np.where((gap > 0.1 - screw).sum(1) <= 2, np.minimum(near, out), near)
            E, B, near = E[near <= ANGLE], B[near <= ANGLE], near[near <= ANGLE]
            if not len(E):
                continue
            order = np.argsort(near)[:4000]
            for i in order[:: max(1, len(order) // 700)]:  # from all sides of the group, the shortest straps first
                leg = [
                    B[i].copy(),
                    B[i].copy(),
                ]  # both straight legs over the whole travel: no strap may cross the other one
                leg[0][0 if side > 0 else 1][a] = leg[0][1 if side > 0 else 0][a] - side * W
                leg[1][1 if side > 0 else 0][a] = leg[1][0 if side > 0 else 1][a] + side * W
                leg[0][0][k] -= s
                leg[0][1][k] += s
                x = strap(E[i], own[g], np.concatenate([Og, leg[0][None]]), k, None, screw)
                if not x:
                    continue
                for back in (
                    0.0,
                    0.25,
                    0.5,
                ):  # clamp on the carrier: other leg, from the middle of the travel back to its end. Farther back needs more cable, no more room
                    F = B[i].copy()
                    mid = (E[i, 0, k] + E[i, 1, k]) / 2 + (a0[k] + a1[k]) / 2 - up * back * s
                    F[0][k], F[1][k] = mid - CLIP / 2, mid + CLIP / 2
                    F[0 if side > 0 else 1][a] = F[1 if side > 0 else 0][a] - side * W
                    y = strap(F, own[h], np.concatenate([Oh, leg[1][None]]), k, POST if fixed else None, screw)
                    if y:
                        found.append((x[0] + y[0], i, B[i], E[i], F, x, y, a, back))
                        break
                if found and found[-1][1] == i:
                    break
        if found:
            _, _, B_, E_, F_, x, y, a, back = min(found, key=lambda f: f[0])
            return dict(
                shape='U loop' + (', flat cable' if flat else f', {n} flat' if n > 1 else ''),
                axis='xyz'[k],
                travel=round(s, 1),
                bend=R,
                room=B_,
                moving=E_,
                still=F_,
                strap_moving=x,
                strap_still=y,
                length=round(s / 2 + back * s + across + math.pi * R + 2 * TIGHT + 2 * CLIP),
            )
    return f'no free place for a loop of {s:.0f} mm travel'


def coil(q, g, h, see, own, R, W):
    """Coil round the axis of a turning group, with one to three turns. When the group turns, the coil opens or closes: a coil of n turns grows by angle / 360 / n of
    its radius. The free ring takes the narrow and the wide coil. Both clamps stand in the ring, one held by the turning group and one by the other.
    """
    ax, c = q['spin'].get(g) or q['spin'][h]
    deg = q.get('angle', {}).get(g if g in q['spin'] else h, 360.0)
    o = [i for i in range(3) if i != ax]
    a0, a1 = travel(q, g, h)
    if max(a1 - a0) > 0.05:
        return 'turns and moves against ' + h
    c = np.array([c[i] for i in o], float)

    def radii(B):
        lo, hi = B[:, 0][:, o] - c, B[:, 1][:, o] - c
        far = np.sqrt(np.maximum(np.abs(lo), np.abs(hi)) ** 2 @ np.ones(2))
        near = np.sqrt(np.maximum(np.maximum(lo, -hi), 0) ** 2 @ np.ones(2))
        return near, far

    with_ = [x for x in own if still(q, x, g)]
    turn = np.array([b for x in with_ for b in own[x]])  # bodies that turn with it keep their radius
    rest = see(h, but=with_)
    n1, f1 = radii(turn)
    n2, f2 = radii(rest)
    P = np.array(own[g])
    Og, Oh = see(g), see(h)
    lim = P[:, 0].min(0)[ax] - 60, P[:, 1].max(0)[ax] + 60
    L = []
    for n in (1, 2, 3):
        for z in np.arange(*lim, 3.0):
            top = z + n * W
            a = (turn[:, 0, ax] < top) & (turn[:, 1, ax] > z)
            b = (rest[:, 0, ax] < top) & (rest[:, 1, ax] > z)
            for r in np.arange(R - W / 2, f1.max() + 60, 3.0):
                w = W + r * deg / 360 / n
                if np.any((n1[a] < r + w) & (f1[a] > r)) or np.any((n2[b] < r + w) & (f2[b] > r)):
                    continue
                L.append((n * r * 2 * math.pi, n, z, r, w))
    for _, n, z, r, w in sorted(L)[:400]:
        got = []
        for group, O, height in (
            (g, Og, z + (n - 1) * W),
            (h, Oh, z),
        ):  # the turning clamp above, the other below, or the same ring
            for (e, f), sd in itertools.product((o, o[::-1]), (1, -1)):
                m = c[o.index(e)] + sd * (r + w / 2)
                E = np.zeros((2, 3))
                E[:, ax] = height, height + W
                E[:, e] = m - W / 2, m + W / 2
                E[:, f] = c[o.index(f)] - CLIP / 2, c[o.index(f)] + CLIP / 2
                x = strap(E, own[group], O, f)
                if x:
                    got.append((x, E))
                    break
        if len(got) == 2:
            lo, hi = np.zeros(3), np.zeros(3)
            lo[ax], hi[ax] = z, z + n * W
            for i, e in enumerate(o):
                lo[e], hi[e] = c[i] - r - w, c[i] + r + w
            return dict(
                shape=f'coil, {n} turn' + 's' * (n > 1),
                axis='xyz'[ax],
                travel=round(deg, 1),
                bend=round(r + W / 2),
                room=np.array([lo, hi]),
                inner=r,
                moving=got[0][1],
                still=got[1][1],
                strap_moving=got[0][0],
                strap_still=got[1][0],
                length=round(2 * math.pi * n * (r + w - W / 2) + 2 * CLIP),
            )
    return f'no free ring round the axis for {deg:.0f} degrees'


def bow(q, g, h, see, own, W):
    """Flat cable in a free bow beside the axis of a group that turns by up to 100 degrees. It stands on its edge between a clamp on the turning group, close to the
    axis, and one on the carrier farther out. The room lies on both sides of the clamps, so it does not matter which way the group turns.
    """
    ax, c = q['spin'].get(g) or q['spin'][h]
    deg = q.get('angle', {}).get(g if g in q['spin'] else h, 360.0)
    if deg > 100:
        return f'turns by {deg:.0f} degrees'
    o = [i for i in range(3) if i != ax]
    with_ = [x for x in own if still(q, x, g)]
    Oh, rest = see(h), see(h, but=with_)
    W = max(W, 8.0)  # the clamp block takes an M3 screw
    turn = np.array([b for x in with_ for b in own[x]])
    B = np.array(own[g])
    found = []
    for z in np.arange(B[:, 0].min(0)[ax] - 40, B[:, 1].max(0)[ax] + 40, 2.0):
        near = turn[(turn[:, 0, ax] < z + FLAT_W) & (turn[:, 1, ax] > z)]
        r0 = max([np.hypot(*[max(abs(b[0][i] - c[i]), abs(b[1][i] - c[i])) for i in o]) for b in near], default=0.0)
        for (e, f), sd, out, apart in itertools.product((o, o[::-1]), (1, -1), (0, 10, 20), (30, 24)):

            def at(r1, r2, f1, f2):
                """Box from r1 to r2 along the clamps and from f1 to f2 across them."""
                E = np.zeros((2, 3))
                E[:, ax] = z, z + FLAT_W
                E[:, e] = sorted((c[e] + sd * r1, c[e] + sd * r2))
                E[:, f] = c[f] + f1, c[f] + f2
                return E

            r1 = max(r0 + 2, 31.0) + out  # the axle, its bearings and its belt pulley stay inside
            r2, half = r1 + apart, FLAT_W / 2
            cable = (
                math.hypot(r1 + 4, r2 + 4) + 15
            )  # as long as the longest distance between the clamps, and 15 mm more
            room = [at(r1, r2 + 8, -65, 65), at(-8, r1, -65, -r1), at(-8, r1, r1, 65)]
            if not clear(np.array([b[0] for b in room]), np.array([b[1] for b in room]), rest).all():
                continue
            Eg, Eh = at(r1, r1 + W, -half, half), at(r2, r2 + W, -half, half)
            if not clear(Eg[:1], Eg[1:], turn)[0]:
                continue
            # the strap of the turning clamp sweeps the same ring as the clamp: the room must also be free at its height
            x, y = strap(Eg, own[g], turn, f, None, 8.0), strap(Eh, own[h], Oh, f, None, 8.0)
            if x and y:
                deep = [b.copy() for b in room]
                for b in deep:
                    b[0][ax], b[1][ax] = min(b[0][ax], x[2][0][ax]), max(b[1][ax], x[2][1][ax])
                inside = np.all(x[2][0][o] >= deep[0][0][o] - 0.1) and np.all(x[2][1][o] <= deep[0][1][o] + 0.1)
                if not inside or not clear(np.array([b[0] for b in deep]), np.array([b[1] for b in deep]), rest).all():
                    continue
                found.append((x[0] + y[0], cable, Eg, Eh, x, y, at(-8, r2 + 8, -65, 65)))
    if not found:
        return 'no free place for a bow'
    _, cable, Eg, Eh, x, y, room = min(found, key=lambda v: v[0])
    return dict(
        shape='free bow, flat cable',
        axis='xyz'[ax],
        travel=round(deg, 1),
        bend=FLAT_R,
        room=room,
        moving=Eg,
        still=Eh,
        strap_moving=x,
        strap_still=y,
        length=round(cable + 2 * CLIP),
    )


def riders(m, q, BOD, ms):
    """Moving groups with a motor or a wired device on them: {group: names}."""
    out = C.defaultdict(list)
    for b in BOD:
        if (
            b.get('role') == 'motor'
            or b.get('role') == 'unit piece'
            and re.search(r' (worm_|small_|fan_)?motor(_\d+)?$', b['name'])
        ):
            out[b['group']].append('!' * (not b.get('thin')) + b['name'])
    for r in ms:
        if r['machine'] == m and r['group'] and not r['result'].startswith('part of its stage'):
            out[r['group']].append('!' * (not r['motor'].startswith('Actuonix')) + r['item'] + ' motor')
    by = q['where']
    for w in rd(f'Machines/{m}/wires.csv'):
        for d in w['device'].split(' + '):
            if w['cable'] != 'motor cable' and by.get(d):
                out[by[d]].append(d)
    for r in rd('inputs/vacuum_lines.csv'):  # the hose to a suction tool rides in the same wrap
        if r['machine'] == m and r['group'] in {*by.values(), *(b['group'] for b in BOD)}:
            out[r['group']] = [d for d in out[r['group']] if not re.match('(vacuum|pressure) (switch|sensor)', d, re.I)]
            out[r['group']].append('~' + AIR_HOSE[r['hose']])
    return {g: sorted(set(v), key=lambda d: (not d.startswith('~'), d)) for g, v in out.items()}


def job(a, first=()):
    """All loops of one machine. first: groups that choose their place before the others."""
    m, q, BOD, ed, ms, far, seed = a
    parts = q['parts'] + BOD
    up, root = parents(q, {p['group'] for p in parts}, ed)
    own = C.defaultdict(list)
    for p in parts:
        own[p['group']].append(np.array(box(p), float))
    own = {g: v for g, v in own.items() if g in up}
    cache = {}
    extra = []
    loops = []

    def see(h, but=()):
        key = (h, tuple(sorted(but)))
        if key not in cache:
            L = [b for p in parts if p['group'] not in but for b in swept(q, p, h)]
            if still(q, h, root):
                L += [list(b) for b in far]
            cache[key] = np.array(L, float)
        more = [np.array(swept(q, p, h), float) for p in loops if p['group'] not in but]
        return np.concatenate([cache[key], *more, *[e[None] for e_, e in extra if e_ == h]])

    ride = riders(m, q, BOD, ms)
    need = {}
    for g, names in ride.items():
        while g is not None and up.get(g) is not None:
            need.setdefault(g, []).extend(names)
            g = up[g]
    out = []
    way = lambda g: round(float(np.max(np.subtract(*travel(q, g, up[g])[::-1]))), 1)
    for g in sorted(need, key=lambda g: (g not in first, -way(g), g)):  # the longest loop chooses its place first
        h = up[g]
        turns = q['spin'].get(g) != q['spin'].get(h)
        R = THICK if any(n.startswith('!') for n in need[g]) else THIN
        names = set(need[g])
        load = sum(float(n.split()[-2]) ** 2 if n.startswith('~') else SECTION[n.startswith('!')] for n in names)
        W = wide(load)
        need[g] = [n.lstrip('!~') for n in names]
        deg = q.get('angle', {}).get(g if g in q['spin'] else h, 360.0) if turns else 0
        if 0 < deg <= SMALL:  # a small tilt: a slack loop takes it
            ax, c = q['spin'].get(g) or q['spin'][h]
            arm = max(np.abs(b - np.array(c, float)).max() for b in own[g])
            tries = [loop(q, g, h, see, own, R, load, (i, arm * math.radians(deg))) for i in range(3)]
            r = next((v for v in tries if not isinstance(v, str)), tries[0])
        else:
            r = coil(q, g, h, see, own, R, W) if turns else loop(q, g, h, see, own, R, load)
        if isinstance(r, str) and not any(
            n.startswith(('!', '~')) for n in names
        ):  # only small currents: flat cable, one layer for each device
            W = LAYER * len(names) + AIR
            r2 = bow(q, g, h, see, own, W) if turns else loop(q, g, h, see, own, FLAT_R, load, flat=(W, FLAT_W))
            r = f'{r}, {r2}' if isinstance(r2, str) else r2
        row = dict(
            machine=m,
            group=g,
            carried_by=h,
            carries=len(set(need[g])),
            bundle_mm=W - AIR,
            what=', '.join(sorted(set(need[g]), key=lambda n: (not n.startswith('air hose'), n))[:4]),
        )
        if isinstance(r, str):
            row.update(result='OPEN: ' + r)
        else:
            B = r['room']
            if seed:  # a body of 6 mm in the middle of the room must be seen
                mid = B.mean(0)
                if 'inner' in r:
                    o = next(i for i in range(3) if i != 'xyz'.index(r['axis']))
                    mid[o] += r['inner'] + W / 2
                extra.append((h, np.array([mid - 3, mid + 3])))
                hit = not clear(B[:1], B[1:], see(h))[0]
                extra.pop()
                row.update(result='seeded body found' if hit else 'OPEN: seeded body not found')
            else:
                row.update(result='free')
            row.update(
                shape=r['shape'],
                axis=r['axis'],
                travel=r['travel'],
                bend_mm=r['bend'],
                wrap_mm=r['length'],
                centre=' '.join(f'{v:.1f}' for v in B.mean(0)),
                room_mm='x'.join(f'{v:.0f}' for v in B[1] - B[0]),
                strap_moving_mm=round(float(r['strap_moving'][0]), 1),
                strap_still_mm=round(float(r['strap_still'][0]), 1),
                clamp_moving=' '.join(f'{v:.1f}' for v in r['moving'].mean(0)),
                clamp_still=' '.join(f'{v:.1f}' for v in r['still'].mean(0)),
            )
            if 'inner' in r:  # as a square ring of four bars
                ax = 'xyz'.index(r['axis'])
                o = [i for i in range(3) if i != ax]
                for e, sd in itertools.product(o, (0, 1)):
                    b = B.copy()
                    b[1 - sd][e] = b[sd][e] + (1 - 2 * sd) * ((B[1][e] - B[0][e]) / 2 - r['inner'] * 0.7)
                    loops.append(
                        dict(centre=list(b.mean(0)), size=list(b[1] - b[0]), group=h, id='', name='cable loop')
                    )
            else:
                # the next loop of this machine keeps clear of this one
                loops.append(dict(centre=list(B.mean(0)), size=list(B[1] - B[0]), group=h, id='', name='cable loop'))
        out.append(row)
    shut = [r['group'] for r in out if r['result'].startswith('OPEN')]
    if (
        shut and not first
    ):  # another loop may stand in the only place of this one: once more, and this one chooses first
        again = job(a, shut)
        if sum(r['result'].startswith('OPEN') for r in again) < len(shut):
            return again
    return out


KEYS = 'machine group carried_by carries bundle_mm what result shape axis travel bend_mm wrap_mm centre room_mm clamp_moving clamp_still strap_moving_mm strap_still_mm'.split()


def main():
    import bodies, rails, slidein, stagecheck, switchholder

    only = [a for a in sys.argv[1:] if a[:2] != '--']
    g = json.loads((H / 'data/source.json').read_text())
    gone, BOD = bodies.replaced(), bodies.load()
    ms = rd('data/motor_space.csv')
    ed = C.defaultdict(lambda: C.defaultdict(set))
    link = lambda m, G: [ed[m][a].add(b) for a in G for b in G if a != b]
    for r in json.loads((H / 'data/stages.json').read_text()):
        # a belt also holds on to the frame, but only the guide says which part carries which
        link(r['machine'], {s['group'] for s in r['_solids'] if s['role'] != 'belt clamp'})
    for e in bodies.own():
        link(e['machine'], {b['group'] for b in e['boxes']})
    for e in slidein.mechanisms():
        link(e['machine'], {e['group'], *(s['group'] for s in e.get('sliders') or [])})
        for b in [*([e['box']] if e.get('box') else []), *e['act'], *(e.get('saddle') or [])]:
            BOD.setdefault(e['machine'], []).append(
                dict(
                    centre=[(u + v) / 2 for u, v in zip(*b)],
                    size=[v - u for u, v in zip(*b)],
                    group=e['group'],
                    id='',
                    name=e['item'] + ' motor',
                    role='motor',
                    thin=True,
                )
            )
        for s in e.get('sliders') or []:
            for b in [s['body'], *(s.get('lug') or [])]:
                BOD[e['machine']].append(
                    dict(
                        centre=[(u + v) / 2 for u, v in zip(*b)],
                        size=[v - u for u, v in zip(*b)],
                        group=s['group'],
                        id='',
                        name=e['item'] + ' slider',
                        role='mechanism',
                    )
                )
    for r in ms:
        if r['box'] and r['group'] and not r['result'].startswith('part of its stage'):
            BOD.setdefault(r['machine'], []).append(
                dict(
                    centre=[float(v) for v in r['centre'].split()],
                    size=[float(v) for v in r['box'].split('x')],
                    group=r['group'],
                    id='',
                    name=r['item'],
                    role='placed motor',
                )
            )
    U = switchholder.units()
    shapes = switchholder.turning(U=U)[1]
    for a in switchholder.AXES:  # the brackets with our own home switches ride on the plate of their drive
        for b in shapes[a['no']]['add']:
            BOD.setdefault(a['machine'], []).append(
                dict(
                    centre=[(u + v) / 2 for u, v in zip(b[:3], b[3:])],
                    size=[v - u for u, v in zip(b[:3], b[3:])],
                    group=U[a['foot'][0]][a['foot'][1]]['group'],
                    id='',
                    name=f"bracket {a['no']} of the home switch",
                    role='holder',
                )
            )
    W, fr = rails.world(), rails.frame()
    jobs = []
    for m in only or sorted(set(g) - {'N02'}):  # N02: only plunger, latch arm and keeper tongue move, none has a cable
        q = g[m]
        q['moves'] = real(m, q)
        q['where'] = {}  # group of every named part, also of those that a real body has replaced
        for p in q['parts']:
            q['where'].setdefault(nm(p['name']), p['group'])
        q['parts'] = [p for p in q['parts'] if p['id'] not in gone.get(m, ()) or p['payload']]
        jobs.append((m, q, BOD.get(m, []), ed[m], ms, rails.outside(W, fr, m), '--seed' in sys.argv))
    with cf.ProcessPoolExecutor(8) as ex:
        R = [r for v in ex.map(job, jobs) for r in v]
    bad = [r for r in R if r['result'].startswith('OPEN')]
    print(
        f'{len(R)} moving groups with cables | {len(R) - len(bad)} loops free | open {len(bad)} | wrap {sum(r.get("wrap_mm", 0) for r in R) / 1000:.1f} m'
    )
    [print('  ', r['machine'], r['group'], 'on', r['carried_by'], '|', r['result']) for r in bad]
    if not only and '--seed' not in sys.argv:
        with open(H / 'data/cable_loops.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, KEYS, restval='', lineterminator='\n')
            w.writeheader()
            w.writerows(R)
    if '--seed' in sys.argv:
        blind = [r for r in R if r['result'].endswith('not found')]
        print(sum(r['result'] == 'seeded body found' for r in R), 'seeded bodies found | not found', len(blind))
        return len(blind)
    return 0  # an open loop is counted by model electrical.cable_room


if __name__ == '__main__':
    sys.exit(bool(main()))
