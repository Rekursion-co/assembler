"""How a part really lies in the hand of the gauge cell, from what the ball has found. The cutter then follows the real edge and not the one of the drawing.

The place of a point is counted in the hand: across the jaws (v) and along the part (u), both from the middle of the hand.
Each touch says how far a face lies behind its drawn place. From all of them follow a shift and an angle of the whole part, and for each face what is left:
the part is a little larger or smaller there. A chamfer needs both. Where nobody has touched, only the shift and the angle count.

python lie.py --test   made up parts that lie beside their place, and mistakes that have to be noticed
"""

import math, random, sys

SHIFT = 0.6  # mm, so far beside its played place the arm may go: up to there the ways are free, creep of X and Y in cells/axes.csv
TILT = 0.3  # degrees that a part may stand askew between the jaws. More means that something lies between. Assumption
STANDS, STEP = (
    math.radians(0.1),
    0.02,
)  # one sigma: how far a part stands askew in clean jaws, and mm that one of its faces lies beside where it should. Assumptions
MOVED = 0.05  # mm, more says that the ball no longer stands where the first piece has found it
FAR = 100.0  # mm: at this distance the angle weighs as much as the shift
LOW = 0.6  # mm, the same for the height of the arm where no ring sets the depth of the cut
SPAN = 20.0  # mm along the part, from there on two touches of the lower side say how much it hangs down at one end. Nearer ones would only magnify their errors


class Beside(Exception):
    """What is wrong with the part, in one sentence."""


def turn(x, y, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return x * c - y * s, x * s + y * c


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def like(a, b, by=0.05):
    return math.dist(a, b) < by


def add(faces, f):
    """A new touch. It replaces the same one of before, and what was only carried over from the grip before for this face."""
    old = lambda q: (
        like(q['n'], f['n'])
        and (q['hole'] is None) == (f['hole'] is None)
        and (like(q['h'], f['h']) and q['c'] == f['c'] or q['c'] is None and abs(dot(q['h'], q['n']) - dot(f['h'], f['n'])) < 1.0 and (not f['hole'] or like(q['hole'], f['hole'], 1.0)))  # fmt: skip
    )
    return [q for q in faces if not old(q)] + [f]


def seen(faces):
    """One line for each place that was touched. A ball that stands beside its place shows when the wrist has turned the part by half a turn, and is taken off."""
    out, by = [], [v or 0.0 for v in ball(faces)]
    for f in faces:
        if f['c'] is not None:
            x, y = turn(*f['n'], f['c'])
            f = f | dict(got=f['got'] - by[0] * x + by[1] * y)
        q = next((q for q in out if like(q['h'], f['h']) and like(q['n'], f['n']) and (q['hole'] is None) == (f['hole'] is None)), None)  # fmt: skip
        if q is None:
            out.append(q := dict(h=f['h'], n=f['n'], hole=f['hole'], all=[]))
        q['all'].append(f['got'])
    return [q | dict(got=sum(q['all']) / len(q['all'])) for q in out]


def sides(P):
    """The touched places of the outside, by face."""
    G = []
    for q in (q for q in P if q['hole'] is None):
        g = next((g for g in G if like(g[0]['n'], q['n']) and abs(dot(g[0]['h'], q['n']) - dot(q['h'], q['n'])) < 1.0), None)  # fmt: skip
        G.append([q]) if g is None else g.append(q)
    return G


def holes(P):
    """(middle, direction, how far the middle lies beside its place in this direction, how far from the middle the ball stood) of each hole that was touched on two opposite sides.
    A bore and a smaller hole behind it have the same middle: each of them counts for itself."""
    out, half = [], lambda q: math.dist(q['h'], q['hole'])
    for i, a in enumerate(P):
        for b in P[:i]:
            if a['hole'] and b['hole'] and like(a['hole'], b['hole'], 1.0) and like(a['n'], [-v for v in b['n']]) and abs(half(a) - half(b)) < 0.3:  # fmt: skip
                out.append((a['hole'], a['n'], (b['got'] - a['got']) / 2, half(a)))
    return out


def fit(P):
    """(across, along, angle in radians) of the whole part, least squares. The outside decides, holes only help where it says nothing. What no touch says stays zero.
    Touches near each other show an angle that is not there when one of the two faces lies a little beside the other. So an angle has to be worth more than what is likely anyway.
    """
    row = lambda h, n: (-n[0], -n[1], (n[0] * h[1] - n[1] * h[0]) / FAR)
    L = [(row(q['h'], q['n']), q['got']) for q in P if q['hole'] is None]
    L += [([0.01 * v for v in row(h, n)], -0.01 * m) for h, n, m, _ in holes(P)]
    L += [((0.0, 0.0, STEP / STANDS / FAR), 0.0)]
    M = [[sum(a[i] * a[j] for a, _ in L) + (1e-7 if i == j else 0.0) for j in range(3)] + [sum(a[i] * g for a, g in L)] for i in range(3)]  # fmt: skip
    for i in range(3):
        k = max(range(i, 3), key=lambda k: abs(M[k][i]))
        M[i], M[k] = M[k], M[i]
        for j in range(3):
            if j != i:
                w = M[j][i] / M[i][i]
                M[j] = [a - w * b for a, b in zip(M[j], M[i])]
    x, y, a = (M[i][3] / M[i][i] for i in range(3))
    return x, y, a / FAR


def at(lies, h):
    """How far a point of the part lies beside its drawn place."""
    return lies[0] - lies[2] * h[1], lies[1] + lies[2] * h[0]


def rest(q, lies):
    """How far a touched place lies behind where the shift and the angle of the part would have it."""
    return q['got'] + dot(q['n'], at(lies, q['h']))


def ball(faces):
    """How far the ball stands beside its place along X and Y, as the axes count: what is left when the same face was touched with the wrist half a turn on. None: nobody can say."""
    out = [[], []]
    for i, a in enumerate(faces):
        for b in faces[:i]:
            if None in (a['c'], b['c']) or abs(abs(a['c'] - b['c']) - 180.0) > 0.1 or not (like(a['h'], b['h']) and like(a['n'], b['n'])):  # fmt: skip
                continue
            x, y = turn(*a['n'], a['c'])
            k = int(abs(y) > abs(x))
            out[k].append((a['got'] - b['got']) / 2 * (-y if k else x))
    return [sum(L) / len(L) if L else None for L in out]


def lateral(faces, line, star):
    """How far the middle of a hole lies beside the line along which the ball goes through it, mm. None: no touch says so.
    line: n, direction in the hand, c, angle of the wrist, mid, drawn middle of the hole. star: how far the ball is known to stand beside its place.
    """
    P, n = seen(faces), line['n']
    if not any(abs(dot(q['n'], (-n[1], n[0]))) > 0.7 for q in P):
        return None
    x, y = at(fit(P), line['mid'])
    for mid, k, m, _ in holes(P):  # the hole itself knows better than the sides of the part
        if like(mid, line['mid'], 1.0):
            r = m - dot(k, (x, y))
            x, y = x + r * k[0], y + r * k[1]
    left = [v or 0.0 for v in ball(faces)]
    x, y = turn(x, y, line['c'])
    a, b = turn(*n, line['c'])
    return a * (y + star[1] + left[1]) - b * (x - star[0] - left[0])


def chord(half, beside):
    """How much wider a round hole is than what the ball finds on a line beside its middle, mm."""
    return 2 * (math.hypot(half, beside) - half)


def check(faces, straight, sure):
    """straight: how far one face may be from a straight line, plus or minus. sure: the first piece has said where the ball stands."""
    P = seen(faces)
    lies = fit(P)
    if abs(math.degrees(lies[2])) > TILT:
        raise Beside(f'The part stands {math.degrees(lies[2]):+.2f} degrees askew between the jaws: take it out, clean the jaws and lay it straight')  # fmt: skip
    for g in sides(P):
        r = [rest(q, lies) for q in g]
        if max(r) - min(r) > 2 * straight:
            raise Beside(f'A side of the part is {max(r) - min(r):.2f} mm from straight: look for a burr or a chip at its edge')  # fmt: skip
    if sure and any(v is not None and abs(v) > MOVED for v in ball(faces)):
        raise Beside('The ball no longer stands where the first piece has found it: look at it, then measure a first piece again (python cellbench.py Gauge first)')  # fmt: skip
    return P, lies


def near(P, cut, apart):
    """The touched sides whose edge the cone follows here. raised: the cone cuts with a thinner part of itself, so it runs that much nearer.
    Round a corner it belongs to both sides, and there the corner is where the two of them meet. Without this the way would jump by what each side is off.
    """
    by = apart - cut.get('raised', 0.0)
    out = []
    for g in sides(P):
        n = g[0]['n']
        far = dot(cut['h'], n) - dot(g[0]['h'], n)
        if any(abs(dot(n, t)) < 0.03 and abs(far - by) < 0.5 or min(map(abs, t)) > 0.03 and dot(n, cut['h']) > 0 and by - 3.0 < far < by + 0.5 for t in cut.get('along', ())):  # fmt: skip
            out.append(g)
    return out


def rim(P, cut, apart):
    """The touched hole into which the cone goes, or round whose edge it runs inside."""
    by, h = apart - cut.get('raised', 0.0), cut['h']
    return [
        q for q in holes(P) if (like(q[0], h, 1.0) if cut.get('hole') else abs(math.dist(q[0], h) - q[3] + by) < 0.3)
    ]


def aside(faces, cut, apart, straight=0.08, sure=True, out=0.0):
    """How far the cone has to go beside its played place, in the hand. cut: h, where it stands. along: directions of the edges that it follows there. hole: it goes into a hole.
    apart: how much farther from the face the middle of the cone runs than the ball stood.
    out: how much farther than drawn the cone stays away from an edge that was touched. The ring sets the depth in a small hole, so nothing changes there.
    """
    P, lies = check(faces, straight, sure)
    h = cut['h']
    x, y = at(lies, h)
    inner, own = rim(P, cut, apart), (0.0, 0.0)
    for mid, n, m, _ in inner:  # a bore and the hole behind it say the same thing: it counts once
        r = m - dot(n, at(lies, mid)) - dot(n, own)
        own = own[0] + r * n[0], own[1] + r * n[1]
    x, y = x + own[0], y + own[1]
    if inner and not cut.get('hole'):  # round the edge of a hole the cone runs inside
        mid = inner[0][0]
        far = math.dist(mid, h)
        x, y = x - out * (h[0] - mid[0]) / far, y - out * (h[1] - mid[1]) / far
    for g in [] if inner else near(P, cut, apart):
        n, r = g[0]['n'], sum(rest(q, lies) for q in g) / len(g) - out
        x, y = x - r * n[0], y - r * n[1]
    if math.hypot(x, y) > SHIFT:
        raise Beside(f'The part lies {math.hypot(x, y):.2f} mm beside its place in the hand: take it out and lay it against the stops of the tray')  # fmt: skip
    return x, y


def blind(faces, cut, apart):
    """Has nobody touched an edge that the cone follows here, or a hole and the sides that say where it is?"""
    P = seen(faces)
    inner = rim(P, cut, apart)
    if cut.get('hole') or inner:
        at_ = [q[1] for q in inner] + [q['n'] for q in P if q['hole'] is None]
        return not all(any(abs(n[i]) > 0.7 for n in at_) for i in (0, 1))
    G = near(P, cut, apart)
    return not all(any(abs(dot(g[0]['n'], t)) < 0.03 for g in G) or G and min(map(abs, t)) > 0.03 for t in cut['along'])


def bent(lows):
    """How far the places of one face lie from a straight line along the part, the highest to the lowest."""
    m, slope, u = level(lows)
    r = [g - m - slope * (q[1] - u) for q, g in lows]
    return max(r) - min(r)


def plane(lows):
    """How far the places of one face lie from a plane, the highest to the lowest. However the part hangs, a flat face has 0."""
    import numpy as np

    A = np.array([[1.0, *q] for q, _ in lows])
    g = np.array([g for _, g in lows])
    left = g - A @ np.linalg.lstsq(A, g, rcond=None)[0]
    return float(left.max() - left.min())


def level(lows):
    """(mean, slope along the part, where the mean lies) of what the ball has found at the lower side."""
    m, U = sum(g for _, g in lows) / len(lows), [q[1] for q, _ in lows]
    u = sum(U) / len(U)
    if max(U) - min(U) < SPAN:
        return m, 0.0, u
    return m, sum((q[1] - u) * (g - m) for q, g in lows) / sum((v - u) ** 2 for v in U), u


def chart(points):
    """How far a face or the arm lies from a straight line. points: (place, what the ball has found there). [[place, mm]], by place, the mean where it was twice."""
    at = {}
    for z, g in points:
        at.setdefault(next((k for k in at if abs(k - z) < 0.05), z), []).append(g)
    L = [(z, sum(g) / len(g)) for z, g in sorted(at.items())]
    if len(L) < 3:
        raise Beside(f'{len(L)} places do not show how straight something is')
    m, u = sum(g for _, g in L) / len(L), sum(z for z, _ in L) / len(L)
    slope = sum((z - u) * (g - m) for z, g in L) / sum((z - u) ** 2 for z, _ in L)
    return [[round(z, 3), round(g - m - slope * (z - u), 5)] for z, g in L]


def read(chart_, z, more=10.0):
    """What a chart shows at this place, straight between two of its points and a little beyond its ends. None: farther outside."""
    if not chart_[0][0] - more <= z <= chart_[-1][0] + more:
        return None
    i = min(max(sum(z > q[0] for q in chart_), 1), len(chart_) - 1)
    (a, p), (b, q) = chart_[i - 1], chart_[i]
    return p + (q - p) * (z - a) / (b - a)


def under(lows, h, high, straight=0.08):
    """How much higher than planned the arm has to stand at a cut whose depth it sets itself. lows: places of the lower side in the hand, and how much farther than drawn the arm went down until the ball touched there.
    h: where the cone stands in the hand. high: how much higher over the ball than drawn it stands. The first piece has shown that.
    """
    if not lows:
        raise Beside('Nobody has touched the lower side of the part, so nobody knows how deep the cone would cut')
    m, slope, u = level(lows)
    if abs(math.degrees(math.atan(slope))) > TILT:
        raise Beside(f'The part hangs {math.degrees(math.atan(slope)):+.2f} degrees down at one end: take it out, clean the jaws and lay it flat into the tray')  # fmt: skip
    if bent(lows) > 2 * straight:
        raise Beside(f'The lower side of the part is {bent(lows):.2f} mm from flat: look for a burr or a chip below')
    z = high - m - slope * (h[1] - u)
    if abs(z) > LOW:
        raise Beside(f"The lower side of the part lies {abs(z - high):.2f} mm too {'low' if z > high else 'high'}: take it out and lay it flat into the tray")  # fmt: skip
    return z


def regrip(faces, a, b, line, pad):
    """The pads have had the part, and the jaws have taken it again. The jaws find the same middle and the same angle as before, the fixed pad says where its end is.
    a, b: hand (x, y, angle) in the room when the pads closed and when the jaws did. line: x of the line round which the pads have turned the part over, or None. pad: how far behind its drawn place that pad puts an end.
    """
    P = seen(faces)
    lies = fit(P)

    def new(h, way=False):
        x, y = turn(*h, a[2])
        if not way:
            x, y = x + a[0], y + a[1]
        if line is not None:
            x = -x if way else 2 * line - x
        return [round(v, 3) + 0.0 for v in turn(*((x, y) if way else (x - b[0], y - b[1])), -b[2])]

    Q = [
        dict(
            h=new(q['h']),
            n=new(q['n'], True),
            hole=q['hole'] and new(q['hole']),
            got=rest(q, lies),
        )
        for q in P
    ]
    front = turn(0.0, -1.0, -b[2])
    x, y, w = lies
    if abs(front[1]) > 0.9:  # its end looks at the fixed pad
        L = [q['got'] for q in Q if q['hole'] is None and like(q['n'], front)]
        y = ((sum(L) / len(L) if L else 0.0) - pad) / front[1]
    return [q | dict(c=None, got=round(q['got'] - dot(q['n'], at((x, y, w), q['h'])), 4)) for q in Q]


def carry(faces, front, by):
    """The end at the fixed pad lies this much farther back than what was carried over from the grip before has counted with. So all of that lies there too, also a hole that nobody touches again."""
    return [q | dict(got=round(q['got'] + by * dot(q['n'], front), 4)) if q['c'] is None else q for q in faces]


def size(faces, n):
    """How much wider than drawn the part is along n. None: nobody has touched both sides."""
    G = {k: [q['got'] for g in sides(seen(faces)) for q in g if like(q['n'], [k * v for v in n])] for k in (1, -1)}
    return None if not all(G.values()) else -sum(sum(L) / len(L) for L in G.values())


# --- the proof: parts whose place is known ---
class Part:
    """A block with a hole that lies beside its place."""

    def __init__(s, dice, much=1.0):
        r = lambda a: dice.uniform(-a, a) * much
        s.long, s.wide = dice.uniform(60, 300), dice.uniform(30, 120)
        s.lies = r(0.15), r(0.15), math.radians(r(0.05))
        s.more = {
            (1, 0): r(0.05),
            (-1, 0): r(0.05),
            (0, 1): r(0.05),
            (0, -1): r(0.05),
        }  # mm that a face stands farther out
        s.hole = [0.2 * s.wide, -0.3 * s.long], [r(0.05), r(0.05)]
        s.ball = r(0.1), r(0.1)

    def off(s, h, n):
        """How far the real face stands farther out than drawn, along n."""
        return dot(n, at(s.lies, h)) + s.more[tuple(n)]

    def touches(s):
        L = []

        def touch(h, n, hole, c, out):
            x, y = turn(*n, c)
            L[:] = add(
                L,
                dict(h=h, n=n, hole=hole, c=c, got=-out + s.ball[0] * x - s.ball[1] * y),
            )

        for c in (0.0, 180.0):
            for k in (-1, 1):
                for u in (-0.45 * s.long, 0.2 * s.long):
                    h, n = [k * (s.wide / 2 + 1), u], [k, 0]
                    touch(h, n, None, c, s.off(h, n))
            k = -1 if c == 0 else 1
            h, n = [0.0, k * (s.long / 2 + 1)], [0, k]
            touch(h, n, None, c, s.off(h, n))
        m, r = s.hole
        for k in (-1, 1):
            d = at(s.lies, m)[1] + r[1]
            touch([m[0], m[1] - 5 * k], [0, k], m, 0.0, k * d)
        return L

    def cuts(s, on=0.0):
        """(cut, how far the cone has to go) for the four edges, the corners and the edge of the hole. on: mm that the hand holds it farther along."""
        out, side = [], lambda c, n: (c | dict(h=(h := [c['h'][0], c['h'][1] + on])), n, s.off(h, n))
        for n in s.more:
            t = [abs(n[1]), abs(n[0])]
            for w in (-0.4, 0.4):
                h = [
                    n[0] * (s.wide / 2 + 2.7) + t[0] * w * s.wide,
                    n[1] * (s.long / 2 + 2.7) + t[1] * w * s.long,
                ]
                out.append(side(dict(h=h, along=[t]), n))
        for a in (1, -1):  # round a corner, where the two edges meet
            for b in (1, -1):
                h = [a * (s.wide / 2 + 1.9), b * (s.long / 2 + 1.9)]
                out += [side(dict(h=h, along=[[0.7071, -0.7071 * a * b]]), n) for n in ((a, 0), (0, b))]
        h = [s.hole[0][0] + 2.3, s.hole[0][1] + 2.4 + on]  # and round the edge of the hole, 3.3 mm from its middle
        out.append((dict(h=h, along=[[0.7071, -0.7071]]), (0, 1), at(s.lies, h)[1] + s.hole[1][1]))
        out.append((dict(h=[h[0] + 0.9 * 0.69, h[1] + 0.9 * 0.72], along=[[0.7071, -0.7071]], raised=0.9), (0, 1), at(s.lies, h)[1] + s.hole[1][1]))  # fmt: skip
        return out


def test():
    dice, bad, n = random.Random(4), [], 0
    look = lambda F, p, sure=True: max(abs(dot(aside(F, c, 1.7, sure=sure), n) - w) for c, n, w in p.cuts())

    def deep(F, p, by=0.0):
        h = [p.hole[0][0], p.hole[0][1] + by]
        return abs(aside(F, dict(h=h, hole=True), 1.7)[1] - at(p.lies, h)[1] - p.hole[1][1])

    def part(ball=False, **more):
        p = Part(dice)
        if not ball:
            p.ball = 0.0, 0.0
        for k, v in more.items():
            setattr(p, k, v)
        return p

    def held(F, over, pad, b=(400.0, 270.0, 0.0)):
        return regrip(F, (400.0, 300.0, 0.0), b, 400.0 if over else None, pad)

    def after(p, over, pad):
        """The same part in its next grip: turned over or not, 30 mm farther along, its end where the pad puts it."""
        q = part(long=p.long, wide=p.wide)
        mid = p.lies[0] + (p.more[1, 0] - p.more[-1, 0]) / 2  # the jaws hold the faces, so their middle stays
        q.more = {(-k[0] if over else k[0], k[1]): v for k, v in p.more.items()}
        q.lies = (
            mid - (q.more[1, 0] - q.more[-1, 0]) / 2,
            pad + q.more[0, -1],
            p.lies[2],
        )
        q.hole = [-p.hole[0][0] if over else p.hole[0][0], p.hole[0][1]], p.hole[1]
        return q

    def worst(F, q):
        return max(abs(dot(aside(F, c, 1.7), k) - w) for c, k, w in q.cuts(30.0))

    # sound parts: the edges are found to a few um
    a, b, c, d = 0.0, 0.0, 0.0, 0.0
    for i in range(300):
        p = part(ball=True)
        a = max(a, abs(ball(p.touches())[0] - p.ball[0]))
        p.ball = 0.0, 0.0
        F = p.touches()
        b, c = max(b, look(F, p)), max(c, deep(F, p))
        c = max(c, deep(held(F, i % 2, 0.05), after(p, i % 2, 0.05), 30.0))
        pad = dice.uniform(-0.1, 0.1)
        d = max(d, worst(held(F, i % 2, pad), after(p, i % 2, pad)))
        w = size(F, [1, 0]) - p.more[1, 0] - p.more[-1, 0]
        b = max(b, abs(w))
    for what, v in (
        ('the ball', a),
        ('an edge', b),
        ('a hole', c),
        ('an edge after the pads', d),
    ):
        n += 1
        if v > 0.01:  # a true angle counts a little less than it is, see fit()
            bad.append(f'{what} is found {v:.4f} mm beside its place')

    # a bore with a smaller hole behind it, which has the same middle and lies 0.05 mm beside its place
    p = part(hole=[[3.0, -4.0], [0.0, 0.05]])
    m, d = p.hole[0], at(p.lies, p.hole[0])[1] + 0.05
    two = lambda F: [*F, *(dict(h=[m[0], m[1] - 2.5 * k], n=[0, k], hole=m, c=0.0, got=-k * d) for k in (-1, 1))]
    edge = dict(h=[m[0], m[1] + 3.3], along=[[1.0, 0.0]])  # the cone inside, round the edge of the wider one
    for what, v in (
        ('the smaller hole', deep(two(p.touches()), p)),
        ('the edge of the bore', abs(aside(two(p.touches()), edge, 1.7)[1] - at(p.lies, edge['h'])[1] - 0.05)),
    ):
        n += 1
        if v > 0.01:
            bad.append(f'a bore with a hole behind it: {what} is found {v:.4f} mm beside its place')
    # 9 mm between two touches of a stepped side, one step 0.05 mm beside the other: no crooked part, and no way that goes askew
    n += 1
    g = lambda v, u, k, got: dict(h=[v, u], n=k, hole=None, c=0.0, got=got)
    tiny = [g(-4.2, -15.0, [-1, 0], 0.061), g(0.6, -6.0, [-1, 0], 0.107), g(6.9, -10.0, [1, 0], -0.109), g(3.1, -18.0, [0, -1], -0.039)]  # fmt: skip
    w = check(tiny, 0.08, True)[1][2]
    if abs(math.degrees(w)) > 0.1:
        bad.append(f'a short part with a step looks {math.degrees(w):+.2f} degrees askew')
    # the pad stands 0.05 mm beside where the last part has shown it: what was carried over goes along when the end is touched
    n += 1
    p = part(lies=(0.0, 0.0, 0.0), hole=[[3.0, -4.0], [0.0, 0.0]])
    F, front = held(p.touches(), False, 0.0), [0.0, -1.0]
    F = carry(F, front, 0.05)
    v = next(q[2] for q in holes(F)) - p.more[0, -1]
    if abs(v - 0.05) > 0.002 or any(q['c'] is not None for q in F):
        bad.append(f'after the pads a hole is taken to lie {v:+.3f} mm along, right is +0.050')

    # mistakes of the program: the cone would run beside the edge, so they must not pass
    big = dict(
        lies=(0.12, 0.1, 0.0008),
        more={(1, 0): 0.05, (-1, 0): -0.04, (0, 1): 0.05, (0, -1): 0.03},
    )
    p = part(**big)
    p.hole = p.hole[0], [0.0, 0.08]
    F = p.touches()
    flip = lambda F, **k: [q | {a: f(q) for a, f in k.items()} for q in F]
    q = after(p, True, 0.08)
    H = held(F, True, 0.08)
    for what, v in (
        ('the sign of all touches is wrong', lambda: look(flip(F, got=lambda q: -q['got']), p)),
        ('left and right are swapped', lambda: look(flip(F, n=lambda q: [-q['n'][0], q['n'][1]], h=lambda q: [-q['h'][0], q['h'][1]]), p)),
        ('front and back are swapped', lambda: look(flip(F, n=lambda q: [q['n'][0], -q['n'][1]], h=lambda q: [q['h'][0], -q['h'][1]]), p)),
        ('nobody uses the touches', lambda: look([], p)),
        ('the pads turn the part over and nobody counts with it', lambda: deep(held(F, False, 0.08), q, 30.0)),
        ('the place of the pad has the wrong sign', lambda: worst(held(F, True, -0.08), q)),
        ('the jaws take the part at another place and nobody counts with it', lambda: worst(held(F, True, 0.08, (400.0, 300.0, 0.0)), q)),
        ('the touches before the pads are taken as they are', lambda: worst(F, q)),
    ):  # fmt: skip
        n += 1
        if v() < 0.04:
            bad.append(f'not noticed: {what}, {v():.3f} mm')
    if worst(H, q) > 0.01:
        bad.append(f'the planted part itself is found {worst(H, q):.4f} mm beside its place')

    # parts that lie too far off, both ways round: a person has to look
    def one(k, by):
        """One touch of one place is wrong, in both positions of the wrist."""
        return flip(
            F,
            got=lambda q: q['got'] + (by if like(q['n'], k) and q['h'][1] < 0 else 0.0),
        )

    small = dict(more=dict.fromkeys(big['more'], 0.0))
    for what, G, sure, word in (
        *((f'the part lies {v:+} mm across', part(lies=(v, 0.0, 0.0), **small).touches(), True, 'beside its place') for v in (0.7, -0.7)),
        *((f'the part lies {v:+} mm along', part(lies=(0.0, v, 0.0), **small).touches(), True, 'beside its place') for v in (0.7, -0.7)),
        *((f'the part stands {v:+} degrees askew', part(lies=(0.0, 0.0, math.radians(v)), **small).touches(), True, 'askew') for v in (0.4, -0.4)),
        *((f'a burr of {v:+} mm at one touch', one([1, 0], v), True, 'straight') for v in (0.4, -0.4)),
        *((f'the ball stands {v:+} mm beside its place', part(ball=True, ball_=0, lies=(0.0, 0.0, 0.0)), True, 'ball no longer') for v in (0.07, -0.07)),
    ):  # fmt: skip
        n += 1
        if isinstance(G, Part):
            G.ball = (0.07 if '+' in what else -0.07), 0.0
            G = G.touches()
        try:
            for c, _, _ in p.cuts():
                aside(G, c, 1.7, sure=sure)
            bad.append(f'not noticed: {what}')
        except Beside as e:
            if word not in str(e):
                bad.append(f'{what}: {e}')

    # the cone stays a little farther away from every edge that was touched, and a small hole stays as it is
    n += 1
    p = part(**big)
    F, off = p.touches(), 0.0
    for c, k, _ in p.cuts():
        a, b = aside(F, c, 1.7), aside(F, c, 1.7, out=0.02)
        r = [b[i] - a[i] for i in (0, 1)]
        inside = math.dist(c['h'], p.hole[0]) < 5.0
        way = [(c['h'][i] - p.hole[0][i]) / math.dist(c['h'], p.hole[0]) for i in (0, 1)]
        off = max(off, abs(dot(r, way) + 0.02) if inside else abs(dot(r, k) - 0.02))
    c = dict(h=p.hole[0], hole=True)
    off = max(off, math.dist(aside(F, c, 1.7), aside(F, c, 1.7, out=0.02)))
    if off > 1e-6:
        bad.append(f'the cone does not stay 0.02 mm farther away: {off:.4f} mm')

    # how high the arm has to stand where it sets the depth itself. low: mm that the part hangs lower than drawn, lean: and farther along per mm
    def hung(low, lean, U=(-40.0, 40.0), burr=0.0):
        return [([0.0, u], -low - lean * u - burr * (i == 0)) for i, u in enumerate(U)]

    for low, lean, U, h, want in (
        (0.2, 0.0, (-40.0, 40.0), [9.0, 30.0], 0.5), (-0.2, 0.0, (-40.0, 40.0), [9.0, 30.0], 0.1),
        (0.1, 0.004, (-40.0, 40.0), [9.0, 30.0], 0.52), (0.1, -0.004, (-40.0, 40.0), [9.0, 30.0], 0.28), (0.0, 0.004, (0.0, 80.0), [9.0, -30.0], 0.18),
        (0.1, 0.0, (5.0,), [9.0, 30.0], 0.4),
        (0.1, 0.004, (-5.0, 5.0), [9.0, 30.0], 0.4),  # too near to each other for a slope: 0.01 mm of dirt would tilt the whole way
    ):  # fmt: skip
        n += 1
        z = under(hung(low, lean, U), h, 0.3)
        if abs(z - want) > 1e-6:
            bad.append(f'a part {low:+} mm lower, {lean:+} per mm: the arm goes {z:+.4f} mm up and not {want:+}')
    for what, L, word in (
        ('nobody has touched the lower side', [], 'Nobody has touched'),
        ('the part hangs 0.5 mm too low', hung(0.5, 0.0), 'too low'), ('the part hangs 1 mm too high', hung(-1.0, 0.0), 'too high'),
        ('the part leans', hung(0.0, 0.006), 'hangs'), ('the part leans the other way', hung(0.0, -0.006), 'hangs'),
        ('a burr below', hung(0.0, 0.0, (-40.0, 0.0, 40.0, 60.0), 0.4), 'hangs|flat'),
    ):  # fmt: skip
        n += 1
        try:
            under(L, [0.0, 0.0], 0.3)
            bad.append(f'not noticed: {what}')
        except Beside as e:
            if not any(w in str(e) for w in word.split('|')):
                bad.append(f'{what}: {e}')
    print(
        f'lie.py: {n} looks at made up parts, 4 of them at 300 sound ones each, wrong {len(bad)}',
        *bad,
        sep='\n  ',
    )
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(test() if sys.argv[1:] == ['--test'] else print(__doc__))
