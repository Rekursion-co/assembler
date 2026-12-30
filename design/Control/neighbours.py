"""What hangs beside the cutter of a mill, and what it would hit on the blanks that stand round the one that is being cut.

The nose of the spindle is 80 mm wide and the nozzle for the chips stands 60 mm out of its middle, but two blanks stand 14 mm apart. So a low blank beside
a high one can be cut only while all of this stays above the high one (finding F214). Three programs ask the same questions here: design/Mill/src/plan.py when it
packs the pallets, jobs.py before a spindle turns, and pallets.py that looks at the finished plan with the real milling programs.

All heights are mm over the board on which the blanks stand, all places are in the frame of the pallet or of the bed: x to the right, y away from the door.
A body is (name, 'round', 'cone' or 'box', x0, y0, x1, y1, low): beside the middle of the spindle, and low above the tip of the cutter. A round one has x1 as its radius,
and so has a cone, which begins with its point at low and has 90 degrees.
A level is [low, x0, y0, x1, y1]: so low comes the tip while the middle of the spindle is within this rectangle.
"""

import math

STEP = 4.0  # mm from level to level. The lowest place of each one counts, so a larger step only asks for more room


def levels(way, step=STEP):
    """Levels of a way of points (x, y, z, ...). A straight move belongs to the lower one of its ends, on its whole length."""
    out, last = {}, None
    for x, y, z, *_ in way:
        for a, b in ((x, y), last[:2]) if last else ((x, y),):
            low = min(z, last[2]) if last else z
            q = out.setdefault(math.floor(low / step), [low, a, b, a, b])
            q[0], q[1], q[2], q[3], q[4] = min(q[0], low), min(q[1], a), min(q[2], b), max(q[3], a), max(q[4], b)
        last = x, y, z
    keep = []
    for q in sorted(out.values()):  # what lies within a lower one says nothing new
        if not any(k[1] <= q[1] and k[2] <= q[2] and k[3] >= q[3] and k[4] >= q[4] for k in keep):
            keep.append(q)
    return keep


def fine(way, long=3.0):
    """As levels(), but one for each move, and a slanting move in pieces of this length. The rectangle round a whole program holds the clamps between two of its holes, and this one does not."""
    out, last = set(), None
    for x, y, z, *_ in way:
        n = 1 if not last or x == last[0] or y == last[1] else math.ceil(math.dist((x, y), last[:2]) / long)
        a = last or (x, y, z)
        P = [(a[0] + (x - a[0]) * i / n, a[1] + (y - a[1]) * i / n) for i in range(n + 1)]
        for p, q in zip(P, P[1:]):
            out.add((min(z, a[2]), min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])))
        last = x, y, z
    return sorted(out)


def laid(q, to):
    """A level of a program where its blank stands. to: gives for a point of the program its place on the pallet or on the bed."""
    (ax, ay), (bx, by) = to(q[1], q[2]), to(q[3], q[4])
    return [q[0], min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)]


def cutter(long, reach, r, shank, point, holder, heads):
    """Everything that moves with this cutter, over its tip. long: from the nose to the tip. point: a cone of 90 degrees and no cylinder.
    holder: [(name, radius, mm of its lower end below the nose)] from design/Mill/inputs/holder.csv, which the drawing of the holder reads too.
    heads: the bodies of the spindle over its nose, see design/Mill/src/space.py."""
    out = [('cutter', 'cone' if point else 'round', 0.0, 0.0, r, r, 0.0)]
    out += [(f'{name} of the holder', 'round', 0.0, 0.0, wide, wide, long - low) for name, wide, low in holder]
    if reach < long - max(low for *_, low in holder):
        out.append(('shank', 'round', 0.0, 0.0, shank, shank, reach))
    return out + [(*b[:6], b[6] + long) for b in heads]


def apart(q, body, box):
    """mm between a body that moves along this level and a box (x0, y0, x1, y1), seen from above. 0: they overlap."""
    _, shape, x0, y0, x1, y1, _ = body
    if shape != 'box':
        x0 = y0 = x1 = y1 = 0.0
    dx = max(box[0] - q[3] - x1, q[1] + x0 - box[2], 0.0)
    dy = max(box[1] - q[4] - y1, q[2] + y0 - box[3], 0.0)
    return max(math.hypot(dx, dy) - (body[4] if shape != 'box' else 0.0), 0.0)


def meets(L, under, bodies, others, beside, above):
    """What a cutter with these levels, on a blank whose underside lies `under` over the board, would hit: [(body, other, mm that it is too low)].
    others: (name, x0, y0, x1, y1, top). beside, above: mm of air that have to stay."""
    out = {}
    for name, x0, y0, x1, y1, top in others:
        for q in L:
            for b in bodies:
                deep = top + above - (under + q[0] + b[6])
                if deep <= 1e-6:
                    continue
                far = apart(q, b[:4] + (0.0, 0.0, b[6]) if b[1] == 'cone' else b, (x0, y0, x1, y1))
                if b[1] == 'cone':  # so far out it is higher by the same amount, and beyond its radius there is nothing
                    deep -= max(far - beside, 0.0)
                    far -= b[4]
                if deep > 1e-6 and far < beside - 1e-6:
                    out[b[0], name] = max(out.get((b[0], name), 0.0), deep)
    return [(a, b, round(d, 1)) for (a, b), d in out.items()]


def shadow(L, under, bodies, top, beside, above):
    """The rectangles into which nothing of this height may reach, beside a blank with these levels. As meets(), but round bodies count as square ones, so it asks for a little more."""
    out = []
    for q in L:
        for _, shape, x0, y0, x1, y1, low in bodies:
            deep = top + above - (under + q[0] + low)
            if deep > 1e-6:
                if shape == 'cone':
                    x1 = y1 = min(x1, deep)
                if shape != 'box':
                    x0, y0 = -x1, -y1
                out.append((q[1] + x0 - beside, q[2] + y0 - beside, q[3] + x1 + beside, q[4] + y1 + beside))
    keep = []
    for r in sorted(set(out), key=lambda r: (r[0] - r[2]) * (r[3] - r[1])):  # the largest first
        if not any(k[0] <= r[0] and k[1] <= r[1] and k[2] >= r[2] and k[3] >= r[3] for k in keep):
            keep.append(r)
    return keep
