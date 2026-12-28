"""Turned parts of the lathe cell: makes the moves from a short plan.

A plan says what each tool has to leave (design/Lathe/src/turned.py writes and checks it). Here every pass of it becomes a way of the
carriage, always the same one. So the file of the cell stays small, and a job can go on after the program was started anew.
All sizes in mm. In a plan z counts from the finished end into the work, r is the radius.
"""

import hashlib, json, math

import track

FRONT = 2.0  # in front of the raw end the tool moves fast
SAFE = 0.5  # beside the work as well
RAPID = 60.0  # mm/s over both axes together
ACCEL = 240.0  # mm/s2, the slower one of the two can follow
CORNER = 0.01
Z, X, C, TURRET = 'Lathe/Z', 'Lathe/X', 'Lathe/C', 'Lathe/Turret'
NAMES = dict(turn='turns round', bore='bores out', drill='drills in', ream='reams', sink='countersinks')


def deep(line, r):
    """How far a tool that stands at radius r gets into the work before it meets the line (z, r) from outside."""
    if line[0][1] > r + 1e-9:
        return None
    for (z0, r0), (z1, r1) in zip(line, line[1:]):
        if r1 > r + 1e-9:
            return z0 + (z1 - z0) * (r - r0) / (r1 - r0) if r1 > r0 and r >= r0 else z0
    return line[-1][0]


def levels(a, b, by):
    """From a to b in equal steps of at most by."""
    n = max(math.ceil(abs(b - a) / by - 1e-6), int(abs(b - a) > 1e-6))
    return [a + (b - a) * (i + 1) / n for i in range(n)]


def layers(top, flats, by):
    """Radii of the passes from top to the lowest flat piece. Each flat piece gets a pass of its own."""
    out = []
    for r in sorted({round(v, 4) for v in flats if v < top - 1e-6}, reverse=True):
        out += levels(top, r, by)
        top = r
    return out


def round_(o):
    """Outside: the raw end off, then layer after layer, then along the line. A line with a fit is left for a second way."""
    P, L, raw, r0 = [], [tuple(p) for p in o['line']], o['raw'], o['r0']
    f, last, left = o['feed'], o['last_feed'], o['last']
    out = r0 + SAFE
    P.append((-raw - FRONT, out, RAPID))
    floor = o.get('hollow', 0.0) - 0.2
    if raw:
        for z in levels(-raw, 0.0, o['cut']):
            P += [(z, out, RAPID), (z, floor, f if z < 0 else last), (z - SAFE, floor, RAPID), (z - SAFE, out, RAPID)]
    if len(L) > 1:
        stop = o.get('left', left) if o.get('fit') else left
        for r in layers(r0, [b + stop for _, b in L], o['cut']):
            z = deep([(a - left, b + stop) for a, b in L], r)
            if z is not None and z > 0:
                P += [(-FRONT, r, RAPID), (z, r, f), (z - SAFE, r + SAFE, f), (-FRONT, r + SAFE, RAPID)]
    ways = [P]
    if len(L) > 1:
        path = lambda by: [(-FRONT, L[0][1] + by, RAPID), *((z - by, r + by, last) for z, r in L), (L[-1][0] - by, out, last)]  # fmt: skip
        if o.get('fit'):  # two equal cuts: what the first one left is measured, the second one takes it off
            P += path(left)
            P += [(-FRONT, out, RAPID)]
            ways.append(path(0.0))
        else:
            P += path(0.0)
    return ways


def inside(o):
    """A hole made wider, from its middle outwards."""
    L, r0 = [tuple(p) for p in o['line']], o['r0']
    f, last, left = o['feed'], o['last_feed'], o['last']
    bottom = L[-1][0]
    into = max(r0 - 0.3, o['least'])
    P = [(-FRONT, into, RAPID)]
    flip = lambda by: [(a - (left if a == bottom and not o['through'] else 0.0), -b + by) for a, b in L]
    for r in [-v for v in layers(-r0, [left - b for _, b in L[1:]], o['cut'])]:
        z = deep([(a, b + left) for a, b in flip(0.0)], -r)
        if z is not None and z > 0:
            P += [
                (-FRONT, r, RAPID),
                (z, r, f),
                (z - SAFE, max(r - SAFE, into), f),
                (-FRONT, max(r - SAFE, into), RAPID),
            ]
    path = lambda by: [(-FRONT, L[0][1] - by, RAPID), *((z - (by if z > 0.5 and not o['through'] else 0.0), r - by, last) for z, r in L), (bottom - by, into, last), (-FRONT, into, RAPID)]  # fmt: skip
    if o.get('fit'):
        P += path(left)
        return [P, path(0.0)]
    return [P + path(0.0)]


def hole(o):
    """Straight in along the middle, with breaks for the chips."""
    P, z, end = [(-FRONT, 0.0, RAPID)], o.get('from', 0.0), o['z']
    for q in levels(z, end, o.get('peck', 9e9)):
        P += [(max(z - 0.3, -FRONT), 0.0, RAPID), (q, 0.0, o['feed']), (-FRONT, 0.0, RAPID)]
        z = q
    return [P]


def shapes(o):
    return dict(turn=round_, bore=inside).get(o['do'], hole)(o)


def place(g, side, o):
    """From a place on the work (z, r) to the axes Z and X."""
    end = g['nut'] + side['out']  # where the finished end stands
    z = lambda v: round(end - v - g['z0'] - o['tip'], 4)
    if o['do'] == 'turn':
        return lambda v, r: (z(v), round(g['x0'] - g['reach'] - r, 4))
    if o['do'] == 'bore':
        return lambda v, r: (z(v), round(g['x0'] - g['axial'] - (r - o['least']), 4))
    return lambda v, r: (z(v), round(g['x0'] - g['axial'], 4))


def way(g, side, o, pts, second=False):
    """Points of a tool as a way of the machine, out of the safe place and back into it."""
    to = place(g, side, o)
    P = [(to(z, r), f) for z, r, f in pts]
    home, back = g['safe'], g['back']
    front = to(-side['raw'] - FRONT - 1.0, 0.0)[0]
    L, F = [(home, back)], []
    for (z, x), f in [((front, back), RAPID), ((front, P[0][0][1]), RAPID), *P]:
        L.append((z, x))
        F.append(f)
    inner = o['do'] != 'turn'
    last = L[-1]
    for z, x in [(front, last[1]), (front, back), (home, back)] if inner else [(last[0], last[1] - 1.0), (last[0], back), (home, back)]:  # fmt: skip
        L.append((z, x))
        F.append(RAPID)
    by = 0.3 if second else 0.0
    ends = [
        *L,
        *([z, x + d] for z, x in L[3:-3] for d in (-by, by)),
    ]  # only the cut itself is put right after measuring
    lo, hi = ([f(q[i] for q in ends) for i in (0, 1)] for f in (min, max))
    fix = dict(g['fixed']) | {TURRET: g['place'][o['at']]}
    w = dict(names=[Z, X], points=[list(p) for p in L], feeds=F, accel=ACCEL, corner=CORNER, spin=[C, o['rpm'] * 6.0])
    w['room'] = [fix | {Z: lo[0], X: lo[1]}, fix | {Z: hi[0], X: hi[1]}]
    w['out'] = [{Z: front}, {X: back}, {Z: home}] if inner else [{X: back}, {Z: home}]
    if second:
        w |= dict(zero=X, free=True)
    return w


def rows(g, plan, unit='Lathe'):
    """The rows of a job, as program.py would write them: step, station, what, axes, act, piece, by, unit, way, words for this row."""
    out = []
    do = lambda what, station='turn', to=None, act='', w=None, **words: out.append([len(out) + 1, station, what, to or {}, act, plan['name'] if act else '', '', unit, w, words])  # fmt: skip
    for i, s in enumerate(plan['sides']):
        do('all away', 'load', dict(g['fixed']) | {TURRET: 0.0, Z: g['safe'], X: g['back']})
        do('other end into the collet' if i else 'bar in the collet', 'load', act='' if i else 'make', ask=s['ask'])
        for o in s['ops']:
            do(f"{o['at']} to the work", to={TURRET: g['place'][o['at']]})
            W = shapes(o)
            do(NAMES[o['do']], to={Z: g['safe'], X: g['back']}, w=way(g, s, o, W[0]))
            if len(W) > 1:
                do('all away', 'load', {X: g['back']})
                do('measured by hand', 'load', ask=o['ask'], of=o['of'], size=o['size'])
                do(NAMES[o['do']] + ' to size', to={Z: g['safe'], X: g['back']}, w=way(g, s, o, W[1], True))
    do('all away', 'load', {TURRET: 0.0})
    do('taken out', 'load', act='gone', ask=plan['ask'])
    for what, low, high, cut in plan['check']:
        do('size at the end', 'load', of=what, low=low, high=high, size=round((low + high) / 2, 4), cut=cut)
    do('all away', 'load', dict.fromkeys(g['fixed'], 0.0) | {X: 0.0})
    return out


class Turning(track.Track):
    """The tools move and the bar turns evenly. Both share one clock: after a stop the chips are as thick as before."""

    UP = halt = 0.6  # s to the full speed of the bar and back, also when somebody stops the cell

    def __init__(s, w, by=0.0):
        P = w['points']
        if by:
            i = w['names'].index(w['zero'])
            P = [*P[:3], *([*p[:i], p[i] + by, *p[i + 1 :]] for p in P[3:-3]), *P[-3:]]
        super().__init__(w['names'], P, w['feeds'], w['accel'], w.get('corner', 0.02))
        n, s.fast = w['spin']
        s.names.append(n)

    def turned(s, t):
        T, u = s.seconds, s.UP
        t = min(max(t, 0.0), T)
        full = s.fast * (T - u)
        return s.fast * t * t / 2 / u if t < u else full - s.fast * (T - t) ** 2 / 2 / u if t > T - u else s.fast * (t - u / 2)  # fmt: skip

    def place(s, t):
        return (*super().place(t), s.turned(t))


def sign(L):
    """A short mark of all rows. The plan carries the one of the rows that were checked."""
    return hashlib.sha256(json.dumps([r[1:5] + r[8:] for r in L], sort_keys=True).encode()).hexdigest()[:12]
