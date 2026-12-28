"""Seams of the laser box in the motor cell: is every seam covered, or do two edges only stand beside each other?

    python design/src/cellseams.py           straight rays along x, y and z from both rooms of the box, 0.25 mm apart, within 30 mm of each edge.
                                             Each part has to reach 0.7 mm over the edge of the next one
    python design/src/cellseams.py --test    plants four slits, and each has to be noticed

A ray that leaves without meeting a part is a slit that one can look through. The light model in verify/src/models/laserbox.rs follows the
light round corners as well, but its rays are far apart and can miss a slit of half a millimetre. This check cannot see round corners.
"""

import sys

import numpy as np

import cellparts as cp

# the two rooms inside the walls: x, y, z from and to
ROOMS = [((4333.5, 44.5, 927.0), (4638.0, 492.0, 1354.0)), ((4450.5, 526.5, 927.0), (4700.0, 602.5, 1354.0))]
STEP, BAND = 0.25, 30.0  # mm between two rays, and how far from an edge they start
DECK = 927.0  # top of the decks
LAP = 0.7  # mm that a part must reach over the edge of the next one, half of it for each of the two
INSIDE, OUTSIDE = 60.0, 60.0  # mm of the way before and behind the wall on which something has to stop the ray


# Seams where two edges meet and no part can reach over. (room, wall, x, y, z of a box round it, what closes it)
SEALED = [
    (1, 'y 44.5', (4333, 44, 1353, 4335, 46, 1354), 'three sheets meet, black silicone'),
    (1, 'y 44.5', (4637, 44, 1353, 4638, 46, 1354), 'three sheets meet, black silicone'),
    (1, 'z 1354', (4333, 44, 1353, 4335, 46, 1354), 'the same corner from below'),
    (1, 'z 1354', (4637, 44, 1353, 4638, 46, 1354), 'the same corner from below'),
    (1, 'y 492', (4448, 492, 1353, 4449, 492, 1354), 'three sheets meet, black silicone'),
    (2, 'x 4450.5', (4450, 601, 927, 4451, 602.5, 1354), 'the corner bar behind it is screwed to both, the joint is 9.5 mm deep'),
    (2, 'x 4700', (4700, 601, 927, 4700, 602.5, 1354), 'the corner bar behind it is screwed to both, the joint is 9.5 mm deep'),
    (2, 'x 4700', (4700, 526, 1353, 4700, 529, 1354), 'three sheets meet, black silicone'),
    (2, 'y 526.5', (4639, 526, 1341, 4700, 527, 1354), 'the roof lies on the wall and on its folded edge, black silicone above the folded edges of the two walls beside it'),
    (2, 'y 602.5', (4643, 602, 1353, 4668, 603, 1354), 'the roof lies on the frame, the clamp of the door motor stands in its notch'),
]  # fmt: skip


def left(parts, P, k, a, b, lap):
    """The rays that no part stops between a and b. lap: a wall only counts from there inside its edges."""
    i, j = [v for v in range(3) if v != k]
    # the walls first, they stop nearly all rays
    for p in sorted(parts, key=lambda p: -p.size[i] * p.size[j]):
        u, v = max(a, p.lo[k]), min(b, p.hi[k])
        if not len(P) or v <= u:
            continue
        on = np.nonzero(((P > p.lo) & (P < p.hi))[:, [i, j]].all(1))[0]
        ends = sorted({min(max(e, u), v) for q in p.add + p.cut for e in (q.min[k], q.max[k])})
        gone = np.zeros(len(P), bool)
        for u, v in zip(ends, ends[1:]):
            on = on[~gone[on]]
            if v - u > 0.01 and len(on):
                Q = P[on]
                Q[:, k] = (u + v) / 2
                hit = p.has(Q)
                for m, n in ((-1, 0), (1, 0), (0, -1), (0, 1)) if lap else ():
                    R = Q[hit]
                    R[:, i] += m * lap
                    R[:, j] += n * lap
                    R[:, 2] = np.maximum(
                        R[:, 2], DECK + 0.01
                    )  # a wall stands on the deck, black silicone closes that line
                    hit[hit] = p.has(R)
                gone[on[hit]] = True
        P = P[~gone]
    return P


def slits(parts):
    """[(room, wall, from and to, rays, open or what closes it)] of each patch of rays that nothing stops."""
    out = []
    for number, (lo, hi) in enumerate(np.array(ROOMS), 1):
        for k in range(3):
            i, j = [v for v in range(3) if v != k]
            for side in (-1, 1):
                if k == 2 and side < 0:
                    continue  # the shelf closes the box below
                face = hi[k] if side > 0 else lo[k]
                a, b = sorted((face - side * INSIDE, face + side * OUTSIDE))
                g = [np.arange(lo[v] + STEP / 2, hi[v], STEP) for v in (i, j)]
                U, V = (q.ravel() for q in np.meshgrid(*g, indexing='ij'))
                other = np.array(ROOMS[2 - number])
                door = np.zeros(len(U), bool)
                if other[0][k] < face + side * 40 < other[1][k]:  # here the ray only gets into the other room
                    door = (U > other[0][i] - 1.5) & (U < other[1][i] + 1.5) & (V > other[0][j]) & (V < other[1][j])
                edge = ~door & (np.minimum.reduce([U - lo[i], hi[i] - U, V - lo[j], hi[j] - V]) < BAND)
                P = np.zeros((edge.sum(), 3))
                P[:, i], P[:, j], P[:, k] = U[edge], V[edge], face
                wall = f'{"xyz"[k]} {face:g}'
                for q in patches(left(parts, P, k, a, b, LAP), i, j):
                    where = ', '.join(f'{"xyz"[v]} {q[:, v].min() - STEP / 2:.2f} to {q[:, v].max() + STEP / 2:.2f}' for v in (i, j))  # fmt: skip
                    state = 'edge beside edge'
                    if len(left(parts, q, k, a, b, 0)):
                        state = 'open'
                    else:
                        for room, at, box, how in SEALED:
                            if (room, at) == (number, wall) and (q >= box[:3]).all() and (q <= box[3:]).all():
                                state = how
                    out.append((number, wall, where, len(q), state))
    return out


def patches(P, i, j):
    """Rays side by side are one slit."""
    left = {(int(p[i] // STEP), int(p[j] // STEP)): n for n, p in enumerate(P)}
    while left:
        todo, own = [next(iter(left))], []
        own.append(left.pop(todo[0]))
        while todo:
            a, b = todo.pop()
            for q in ((a + m, b + n) for m in (-1, 0, 1) for n in (-1, 0, 1)):
                if q in left:
                    own.append(left.pop(q))
                    todo.append(q)
        yield P[own]


def faults(cell):
    """The same cell with a slit in it: (what is wrong, how to make it, how to undo it)."""
    by = {p.name: p for p in cell.parts}

    def shift(name, which, end, k, by_mm):
        p = by[name]
        q = p.add[which]

        def go(s=1):
            for v in ('lo', 'hi') if end == 'both' else (end,):
                getattr(q, v)[k] += s * by_mm
            q.min, q.max = q.lo.copy(), q.hi.copy()

        return go, lambda: go(-1)

    yield 'the edge of the roof ends 0.5 mm beside the west wall, over the notch of the front wall', *shift(
        'Roof', 5, 'lo', 0, 3.5
    )
    yield 'the edge of the roof only just reaches the end of the west wall', *shift('Roof', 5, 'lo', 0, 3.0)
    yield 'the front wall ends 1 mm before the folded edge of the corner', *shift('Front wall', 0, 'hi', 0, -13.0)
    yield 'the frame of the door ends 1 mm above the deck', *shift('Door frame', 0, 'lo', 2, 1.0)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cell = cp.Cell('Motors')
    parts = [p for p in cell.parts if p.lo[0] < 4800 and p.hi[0] > 4270 and p.hi[2] > 900]
    bad = lambda: [s for s in slits(parts) if s[4] in ('open', 'edge beside edge')]
    if '--test' in sys.argv:
        known, seen = {s[:3] for s in bad()}, []
        for what, make, undo in faults(cell):
            make()
            new = [s for s in bad() if s[:3] not in known]
            undo()
            seen.append(bool(new))
            print(
                f"    {'yes' if new else 'NO '} {what}"
                + (f'  ->  {new[0][1]}: {new[0][2]}, {new[0][4]}' if new else '')
            )
        print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
        return not all(seen)
    out = slits(parts)
    n = [sum(s[4] == w for s in out) for w in ('open', 'edge beside edge')]
    print(
        f'laser box: {n[0]} slits that one can look through, {n[1]} seams with edge beside edge, {len(out) - sum(n)} that are closed another way'
    )
    for room, wall, where, rays, state in out:
        print(f'    room {room}, wall at {wall}: {where}, {rays} rays: {state}')
    return sum(n) > 0


if __name__ == '__main__':
    sys.exit(main())
