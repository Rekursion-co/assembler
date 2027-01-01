"""A place for every screw between the stages, their adapter pieces and the machine. joins.py left these joints as 'new holes'. For each touching face this finds
room for two or more screws, uses the maker's own threads where a bought part has them, and checks the grip against load and moment. Writes Stages/fixings.csv.
usage: fixings.py [folder with the stage data, default this one] [file to write]"""

from moments import PAIR
import motorend
import csv, functools, json, math, pathlib, re, sys, itertools, collections as C, bodies

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
A_ = [a for a in sys.argv[1:] if a[0] != '-']
SRC = pathlib.Path(A_[0]).resolve() if A_ else H
OUT = pathlib.Path(A_[1]) if len(A_) > 1 else H / 'Stages/fixings.csv'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
HEAD = {3: 5.5, 4: 7.0, 5: 8.5, 6: 10.0}
POCKET = {3: 6.5, 4: 8.0, 5: 10.0, 6: 11.0}
GRIP = {3: 1700.0, 4: 3000.0, 5: 4800.0, 6: 6800.0}
MU = 0.15  # head of a socket screw, mm; clamping force of an 8.8 screw tightened for an aluminium thread, N; dry friction
# the maker's threads on the top of a carriage or slider: spacing along and across, thread, depth
OWN = {
    'MGN9C': (10, 15, 3, 3.0),
    'MGN9H': (16, 15, 3, 3.0),
    'MGN12C': (15, 20, 3, 3.5),
    'MGN12H': (20, 20, 3, 3.5),
    'MGN15C': (20, 25, 3, 4.0),
    'MGN15H': (25, 25, 3, 4.0),
    'MGN7C': (8, 12, 2, 2.5),
    'MGN7H': (13, 12, 2, 2.5),
    'HGH15CA': (26, 26, 4, 5.0),
    'KK40': (20, 18, 3, 4.5),
    'KK50': (30, 25, 4, 6.5),
    'KK60': (30, 30, 5, 8.0),
}
BASE = {
    'KK40': (60, 18, 3),
    'KK50': (80, 25, 4),
    'KK60': (100, 30, 5),
}  # base holes: pitch along, spacing across, screw. Heads inside the rail, thread in the piece below
FIRST = {
    'KK40': {100: 20, 150: 15, 200: 40},
    'KK50': {150: 35, 200: 20, 250: 45, 300: 30},
    'KK60': {150: 25},
}
LENGTHS = {
    2: (4, 5, 6, 8, 10, 12, 16, 20),
    3: (5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 50),
    4: (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80),
    5: (8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100),
    6: (10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100),
}  # ISO 4762, stocked everywhere
LEAD = {
    2: 0.8,
    3: 1.0,
    4: 1.4,
    5: 1.6,
    6: 2.0,
}  # a blind hole is drilled deeper than its thread by the first turns of a bottoming tap
WASHER = {2: 0.3, 3: 0.5, 4: 0.8, 5: 1.0, 6: 1.6}


def screw(M, total, sink, most, blind, maker, V, p, k, d):
    """A length that exists: (length, washer, under the head, sunk, screw in the thread). The head is sunk a little when no length fits otherwise. most: how deep the screw may go."""
    lo = (0.66 if maker else 1.0) * M
    # hardened carriages hold with four turns
    hi = most - (0.3 if maker else LEAD[M] if blind else 0.0)
    want = min(hi, 1.5 * M)
    best = None
    for L in LENGTHS[M]:
        for w in (0.0, WASHER[M]):
            for e in (
                [L - w - total]
                if w
                else [L - total, L - total + sink, *np.arange(math.ceil(lo * 10) / 10, hi + 0.01, 0.1)]
            ):
                s = 0.0 if w else round(total + e - L, 2)
                if (
                    not lo - 0.01 <= e <= hi + 0.01
                    or s < -0.01
                    or 0.01 < s < 0.5
                    or total - s < min(total, max(2.8, 0.8 * M)) - 0.01
                ):
                    continue
                if s > 0.3:
                    top = p.copy()
                    top[k] -= d * (total - s)
                    if reach(top, k, -d, POCKET.get(M, 2.0 * M), V) < s:
                        continue
                c = 0.3 * abs(s - sink) + abs(e - want) / M + (0.4 if w else 0) + (0.2 if s and not sink else 0)
                if best is None or c < best[0] - 1e-6:
                    best = c, L, w, total - s, max(s, 0.0), e
    return best and best[1:]


unit_ = lambda q: next((f for f in BASE if f in q['unit']), '')
arr = lambda b: np.array([b[:3], b[3:]], float)
BORE = {
    '8 x 5': (17.0, 18.2),
    '8 x 10': (17.0, 18.2),
    '8 x 2': (17.0, 16.2),
    '10 x 10': (22.0, 24.2),
}  # seat of the bearing, hole for the nut
KEYS = {}  # holes for the key to the motor screws, right through some bearing blocks: list of boxes -> [(centre, axis)]
SEAT = 5.0  # mm of the part itself under a head that is sunk into it, when a spacer plate lies below
STACK = {}  # list of boxes with a spacer plate at its end -> (the boxes without it, thickness of the plate)
VOID = {}  # bores of the bearing blocks and nut housings: list of boxes -> (centre, radius, axis, from, to)


def bores(b, role, k, line, s):
    """The seat of the bearing, open to the side s, and the smaller hole behind it, or the hole for the nut."""
    c = b.mean(0)
    lo, hi = b[0][k], b[1][k]
    R = BORE[line][role == 'nut'] / 2
    if role == 'nut':
        return [(c, R, k, lo, hi)]
    deep = min(hi - lo - 3.0, 12.0 if R < 10 else 14.0) if role == 'fixed block' else min(hi - lo - 2.5, 7.0)
    return [(c, R, k, hi - deep, hi) if s > 0 else (c, R, k, lo, lo + deep), (c, R - 2.5, k, lo, hi)]


class Chain:
    """The holes of a solid that has several names: the lists stay alive, so later screws are seen too."""

    def __init__(s, L):
        s.L = L

    def __iter__(s):
        return (v for l in s.L for v in l)


def keys_(name):
    """'bed with J046' and 'J420+J421' are one solid each, drawn on two sheets: both names."""
    base, _, js = name.partition(' with J')
    return [
        *(base.split('+') if re.fullmatch(r'J\d+(\+J\d+)*', base) else [base]),
        *(('J' + js).split('+') if js else []),
    ]


def past_keys(A, p, k, d, ta, sink):
    """A sunk head must not sit just above a hole for a key: then it goes higher, with 6 mm of metal under it."""
    for c, kb in KEYS.get(id(A), ()):
        side = next(i for i in range(3) if i not in (k, kb))
        far = (p[k] - c[k]) * d  # from the joint to the hole
        if k != kb and abs(p[side] - c[side]) < 4.0 and sink > 0.3 and far - 2 < ta < far + 7.75 < ta + sink:
            ta, sink = far + 7.75, ta + sink - far - 7.75
    return ta, sink


def reach(p, k, d, dia, V):
    """How deep a hole of this diameter may go before it comes within 1 mm of a bore."""
    out = 1e9
    for c, R, kb, lo, hi in V:
        if k == kb:
            if (
                math.dist([p[i] for i in range(3) if i != k], [c[i] for i in range(3) if i != k]) < R + dia / 2 + 0.6
                and (hi - p[k] if d > 0 else p[k] - lo) > 0.3
            ):
                out = min(out, (lo - p[k] if d > 0 else p[k] - hi) - 1.0)
            continue
        r3 = next(i for i in range(3) if i not in (k, kb))
        u = abs(p[r3] - c[r3]) - dia / 2 - 0.6
        if (c[k] - p[k]) * d < 0 or not lo - dia / 2 - 0.6 < p[kb] < hi + dia / 2 + 0.6 or u >= R:
            continue
        out = min(out, abs(c[k] - p[k]) - math.sqrt(R * R - max(u, 0.0) ** 2) - 1.0)
    return max(out, 0.0)


def others(V, p, k):
    """The bores without the one of this screw itself, which is already there from the run before."""
    return [
        v
        for v in V
        if v[2] != k or math.dist([p[i] for i in range(3) if i != k], [v[0][i] for i in range(3) if i != k]) > 0.3
    ]


def solid(p, S):
    x, y, z = float(p[0]), float(p[1]), float(p[2])
    for b in S:
        l, h = b[0], b[1]
        if l[0] - 1e-6 < x < h[0] + 1e-6 and l[1] - 1e-6 < y < h[1] + 1e-6 and l[2] - 1e-6 < z < h[2] + 1e-6:
            return True
    return False


WIDE = 14  # mm, room for an idler of the belt loops
MOST = 80.0  # mm: run() looks no farther. A screw has to go in from the other side, so a part that reaches this has no way in


def run(p, k, d, S, most=MOST):
    """How far material goes on from this point of the face, in direction d along axis k, but no farther than most."""
    t = 0.0
    q = p.copy()
    while t < most:
        q[k] = p[k] + d * (t + 0.25)
        b = [b for b in S if np.all(q > b[0]) and np.all(q < b[1])]
        if not b:
            return t
        t = max(abs((x[1] if d > 0 else x[0])[k] - p[k]) for x in b)
    return most


def access(p, k, d, deep, M, S):
    """The head lies this deep behind the face and goes out along -d. Is more metal of the same part in front of it, across a gap? Then the hole for the head goes on through that too. Returns how deep it has to be."""
    o = [i for i in range(3) if i != k]
    r = HEAD[M] / 2 + 0.3
    while True:
        far = deep
        for lo, hi in ((b[0], b[1]) for b in S):
            if all(lo[i] < p[i] + r and hi[i] > p[i] - r for i in o):
                near, end = sorted(((lo[k] - p[k]) * -d, (hi[k] - p[k]) * -d))
                if end > far + 0.3 and near < deep + M + 45.0:
                    far = end
        if far == deep:
            return deep
        deep = far


def ring(p, k, r):
    o = [i for i in range(3) if i != k]
    out = [p]
    for a in range(8):
        q = p.copy()
        q[o[0]] += r * math.cos(a * math.pi / 4)
        q[o[1]] += r * math.sin(a * math.pi / 4)
        out.append(q)
    return out


NECK = 60.0  # MPa for EN AW-6082-T6 that is loaded again and again. S275 holds more


def neck(A, B, F, Mo):
    """Stress in MPa where two bodies of one block are joined: pull and bending about the weak axis of all the faces they share in one plane."""
    best = 1e9
    L = [(k, x, lo, hi) for k, _, x, lo, hi in shared(A, B)]
    for k, x in {(k, round(x, 1)) for k, x, *_ in L}:
        R = [(lo, hi) for k_, x_, lo, hi in L if k_ == k and abs(x_ - x) < 0.6]
        a = np.min([lo for lo, _ in R], 0)
        n = np.ceil((np.max([hi for _, hi in R], 0) - a) / 0.25).astype(int)
        q = np.stack(np.meshgrid(*(a[i] + 0.25 * (np.arange(n[i]) + 0.5) for i in (0, 1)), indexing='ij'), -1)
        q = q[np.any([np.all((q > lo) & (q < hi), -1) for lo, hi in R], 0)]
        q = q - q.mean(0)
        w, v = np.linalg.eigh(q.T @ q * 0.25**2)
        s = F / (len(q) * 0.25**2) + max(Mo * np.abs(q @ v[:, i]).max() / max(w[i], 1e-9) for i in (0, 1))
        best = min(best, s)
    return best


def shared(A, B):
    return faces(A, B, 0.9)


def faces(A, B, least=5.9):
    """Every rectangle where a box of A lies on a box of B: axis, direction from A to B, plane, low and high corner."""
    out = []
    for a in A:
        for b in B:
            for k in range(3):
                o = [i for i in range(3) if i != k]
                lo, hi = np.maximum(a[0], b[0]), np.minimum(a[1], b[1])
                if min(hi[o] - lo[o]) < least:
                    continue
                for d, x, y in ((1, a[1][k], b[0][k]), (-1, a[0][k], b[1][k])):
                    if abs(x - y) <= 0.6:
                        out.append((k, d, x, lo[o], hi[o]))
    return sorted(out, key=lambda f: -np.prod(f[4] - f[3]))


GLUE = 5.0  # MPa allowed: a toughened two-part epoxy on ground and cleaned metal holds 20 to 25 when new, 15 after years of damp and oil, a third of that is used
# joints worked out by hand, because the load does not go through the screws: axis, item, body, side: (safety, how). The boxes that make it possible are in extend.py
PROVEN = {
    ('N16/Z6', 'Lift stage R', 'carriage', 'body'): lambda F, M: PROVEN['N16/Z6', 'Lift stage R', 'carriage', 'direct'](
        F, M
    ),
    ('N16/Z6', 'Lift stage R', 'carriage', 'direct'): lambda F, M: (
        min(2 * GRIP[3] * MU / F, 6 * 12 * 60 / (M / 29)),
        'two M3 carry the load. The turning moment goes into two ears that hold the carriage on both sides: a pair of forces 29 mm apart on 6 x 12 mm of aluminium at 60 MPa allowed. Mill the pocket 0.02 mm wider than the carriage, set it with paste',
    ),
    ('N16/Z6', 'Lift stage L', 'carriage', 'body'): lambda F, M: PROVEN['N16/Z6', 'Lift stage R', 'carriage', 'direct'](
        F, M
    ),
    ('N16/Z6', 'Lift stage L', 'carriage', 'direct'): lambda F, M: PROVEN[
        'N16/Z6', 'Lift stage R', 'carriage', 'direct'
    ](F, M),
    **{
        ('H-Polymer/Y2', f'transfer drive{s}', 'carriage', 'machine'): lambda F, M: (
            1 / (F / (MU * 2 * GRIP[4]) + M / (2 * GRIP[4] * 10) + F * 18 / (MU * 2 * GRIP[4] * 5.5)),
            'the moment is the weight 173 mm out along the rail (Stages/moments.csv: yaw only, no roll). It bends the joint over its long side of 20 mm. Only the 18 mm between carriage and plate turn it about its screws',
        )
        for s in ('-1', '1')
    },
    ('N07/Z8', 'shear drive', 'carriage', 'machine'): lambda F, M: (
        2 * 16 * 60 / F,
        'the blade stands on a ledge of the bracket (2 x 16 mm, 60 MPa allowed), which takes the cutting force. Two countersunk M3 x 8 through holes ground in the 2 mm blade only hold it flat; heads flush',
    ),
}
DRAWN = {
    ('E-Rotary/Z2', 'braked Z guide-40', 'carriage'),
    ('E-Rotary/Z2', 'braked Z guide16', 'carriage'),
}  # screwed by the holes that the drawing of the unit already has: there is only room for flush heads
TIGHT = {'H-Finishing/Z3'}  # the heads pass close to the carriage
TO = {
    ('L-Issue-rack/X1', 'X motor guide-185', 'carriage'): ('X motor guide-105', 'carriage')
}  # this bracket is screwed to the bracket on that body, because the bracket covers the maker's holes
ONLYGLUE = {
    ('C-Offline-controls/Y1', 'Brake belt axis0', 'unit'),
    ('H-Stock-saw/Z5', 'Z screw column', 'unit'),
    ('L-Recovery-bench/Z3', 'Braked rack drive', 'unit'),
    ('H-Polymer/Y2', 'transfer drive-1', 'carriage'),
    ('H-Polymer/Y2', 'transfer drive1', 'carriage'),
    ('C-Board-production/Z3', 'Brake lift stage-1', 'nut'),
    ('C-Board-production/Z3', 'Brake lift stage1', 'carriage'),
    ('C-Board-production/Z3', 'Brake lift stage1', 'nut'),
    ('C-Forge-verification/X1', 'X linear motor', 'carriage'),
    ('C-Passive-scanner/Z2', 'Servo wedge liftL', 'nut'),
    ('E-Linear/X1', 'F240 X motor rail', 'unit'),
    ('E-Storage/Y2', 'Servo Y', 'tie to Guide'),
    ('H-Datum-fixture/Z2', 'Brake ram', 'rack'),
    ('H-Polymer/Y3', 'Y linear motor1', 'tie to carriage of Y linear motor1'),
    ('L-Dispatch-station/Y1', 'Belt servo axis', 'tie to Home switch'),
    ('N07/Y2', 'Y servo rail second stage', 'belt clamp'),
    ('N08/Y3', 'Y linear motor-1', 'carriage'),
    ('N08/Y3', 'Y linear motor1', 'carriage'),
    ('N09/Z3', 'Servo wedge liftR', 'carriage'),
    ('N18/Z4', 'Cross wedge-1', 'carriage'),
    ('N18/Z4', 'Cross wedge1', 'carriage'),
    ('N10/Y3', 'servo rail1', 'unit'),
    ('N14/X1', 'X motor', 'tie to unit of X motor'),
    ('N16/Y4', 'Print rail', 'free block'),
    ('S-Dry-exchange/X2', 'exit slide', 'carriage'),
    ('S-Service-cassette/Y2', 'PlugDrive', 'unit'),
    ('S-Service-cassette/Y2', 'PlugDrive', 'tie to DatumEye'),
}  # axis, item, body: glued to a bought unit, because extend.py finds no way to a hole of the maker. Safety at least 2.5 on a third of the strength
OUTER = {
    ('H-Finishing/X1', 'J142')
}  # the joint to the machine part has the smaller face: its screws are placed before those to the body
NOGLUE = {'N01/Z4', 'N01/Z6'}  # the lifting axes hang on screws and dowels only


@functools.cache
def vectors():
    """The moment on each carriage about x, y and z, Nmm: Stages/moments.csv gives it about the axis across, the axis of the face and the travel."""
    out = {}
    way = {
        (r['axis'], r['item']): (s['faces'][0][0], r['_k'])
        for r in json.loads((SRC / 'data/stages.json').read_text())
        for s in r['_solids']
        if s['role'] == 'carriage' and s['faces']
    }
    for r in rd(SRC / 'Stages/moments.csv'):
        if (r['axis'], r['item']) in way:
            face, k = way[r['axis'], r['item']]
            v = [0.0] * 3
            v[3 - face - k], v[face], v[k] = (float(r[c]) * 1000 for c in ('pitch_Nm', 'yaw_Nm', 'roll_Nm'))
            out[r['axis'], r['item']] = v
    return out


def hold(P, G, k, F, v):
    """Safety of screws at P with clamping forces G along axis k: friction against the pull F and the twist about k, clamping force against the tilt, with 5 mm of metal beyond the screws."""
    P, G = np.array(P, float), np.array(G, float)
    q = P - (P * G[:, None]).sum(0) / G.sum()
    q[:, k] = 0
    use = F / (MU * G.sum()) + abs(v[k]) / max(MU * (G * np.linalg.norm(q, axis=1)).sum(), 1e-9)
    for i in range(3):
        if i != k:
            use += abs(v[i]) / (G * (np.abs(q[:, 3 - i - k]) + 5)).sum()
    return 1 / max(use, 1e-9)


def meets(p, k, a, b, R, V):
    """Does a hole of radius R along k from a to b come within 1 mm of one of these bores?"""
    for c, r, kb, lo, hi in V:
        if kb == k:
            if (
                math.dist([p[i] for i in range(3) if i != k], [c[i] for i in range(3) if i != k]) < r + R + 1
                and lo < b
                and hi > a
            ):
                return True
        else:
            o = next(i for i in range(3) if i not in (k, kb))
            if (
                abs(p[o] - c[o]) < r + R + 1
                and lo - R - 1 < p[kb] < hi + R + 1
                and a < c[k] + r + 1
                and b > c[k] - r - 1
            ):
                return True
    return False


def crosses(g, k, d, M, A):
    """Does this screw, with its shaft and sunk head through A in direction d, run into another hole of A? g: place, clear length, thread, sunk length."""
    p, end = g[0], g[0][k] + d * (g[1] + g[3])
    a, b = sorted((p[k], end))
    return meets(p, k, a, b, 0.55 * M, others(VOID.get(id(A), ()), p, k))


def dowels(A, B, F, M_, pull, near=()):
    """Two hardened pins across the joint for the twist, when the friction under the screws is not enough. The screws then only clamp. Gives safety, size, length and the two places."""
    best = None
    VA, VB = [*VOID.get(id(A), ())], [*VOID.get(id(B), ())]
    for k, d, x, lo, hi in faces(A, B):
        tilt = pull * min(hi - lo) / 2 / max(M_, 1.0)
        for D in (6, 5, 4, 3):
            deep, m_ = 1.5 * D, D / 2 + 1.5
            if min(hi - lo) < 2 * m_:
                continue
            ok = []
            for u in np.linspace(lo[0] + m_, hi[0] - m_, max(int((hi[0] - lo[0] - 2 * m_) / 1.5), 1) + 1):
                for v in np.linspace(lo[1] + m_, hi[1] - m_, max(int((hi[1] - lo[1] - 2 * m_) / 1.5), 1) + 1):
                    p = np.insert(np.array([u, v]), k, x)
                    ta, tb = run(p, k, -d, A), run(p, k, d, B)
                    if not deep <= ta <= 30 or tb < deep:
                        continue
                    if solid(p - d * (ta + 1.5) * np.eye(3)[k], near):  # no way for the drill
                        continue
                    a, b = sorted((x - d * ta, x + d * min(tb, 2 * D)))
                    e = np.eye(3)[k]
                    if (
                        meets(p, k, a, b, D / 2, VA + VB)
                        or not all(solid(c, A) for s in (0.5, deep - 0.5) for c in ring(p - d * s * e, k, m_ - 0.1))
                        or not all(solid(c, B) for s in (0.5, deep - 0.5) for c in ring(p + d * s * e, k, m_ - 0.1))
                    ):
                        continue
                    ok.append((p, min(ta, 2 * D) + min(tb, 2 * D)))
            if len(ok) < 2:
                continue
            Q = np.array([q[0] for q in ok])
            S_ = np.linalg.norm(Q[:, None] - Q[None], axis=2)
            i, j = np.unravel_index(S_.argmax(), S_.shape)
            if S_[i, j] < 2.5 * D:
                continue
            each = M_ / S_[i, j] + F / 2
            carry = min(math.pi * D * D / 4 * 240, D * deep * 100)  # shear of the pin, pressure on the aluminium
            v = min(tilt, carry / each), D, min(ok[i][1], ok[j][1]), Q[i], Q[j]
            if best is None or v[0] > best[0]:
                best = v
    return best


def bond(
    A, B, F, M_
):  # best face to glue: area mm2, sides, stress, safety against 5 MPa. The moment is taken over the short side, which is the worst way to pull at it
    best = None
    for k, d, x, lo, hi in faces(A, B):
        a, c = sorted(np.asarray(hi, float) - np.asarray(lo, float))[-2:]
        a, c = max(a, 0.1), max(c, 0.1)
        a, c = min(a, c), max(a, c)
        s = F / (a * c) + M_ / (c * a * a / 6)
        v = (round(a * c), f'{a:.0f}x{c:.0f}', round(s, 2), round(GLUE / s, 1))
        if best is None or v[3] > best[3]:
            best = v
    return best


def place(A, B, wall, F, M_, shut=(), block=()):
    """First with the pocket of every sunk head whole inside the part. Only if that is not strong enough may a pocket be open at the side."""
    a = place_(A, B, wall, F, M_, shut, True, block)
    if a and a[0] >= 2:
        return a
    b = place_(A, B, wall, F, M_, shut, False, block)
    return b if b and (not a or b[0] > a[0] * 1.15) else a


def place_(A, B, wall, F, M_, shut, whole, block=()):
    """Screws through A into B on their largest common face. wall: boxes the head and the key must keep clear of. Returns the best pair or four found, and its safety."""
    best = None
    for k, d, x, lo, hi in faces(A, B)[:4]:
        o = [i for i in range(3) if i != k]
        for M in (5, 4, 3):
            e = 0.5 * M + (1.4 if M == 3 else 2)
            hd = HEAD[M] / 2 + 0.4
            X = np.arange(lo[0] + e, hi[0] - e + 0.01, 1.0)
            Y = np.arange(lo[1] + e, hi[1] - e + 0.01, 1.0)
            if not len(X) or not len(Y):
                continue
            if len(X) > 18:
                X = X[np.unique(np.linspace(0, len(X) - 1, 18).round().astype(int))]
            if len(Y) > 18:
                Y = Y[np.unique(np.linspace(0, len(Y) - 1, 18).round().astype(int))]
            ok = []
            for u, v in itertools.product(X, Y):
                p = np.zeros(3)
                p[k] = x
                p[o[0]], p[o[1]] = u, v
                ta = run(p, k, -d, A)
                tb = min(run(p, k, d, B), reach(p, k, d, 0.84 * M, VOID.get(id(B), ())))
                if id(A) in VOID and reach(p, k, -d, 1.1 * M, VOID[id(A)]) < ta:
                    continue  # the head would sit in the bore
                if ta < 2.8 or ta >= MOST or tb < 1.4 * M or access(p, k, d, ta, M, A) > ta + 0.3:
                    continue
                out_ = p - d * ta * np.eye(3)[k]  # where the head goes in. More of the same block may lie there
                L = np.array([out_ - hd, out_ + hd])
                L[0][k], L[1][k] = sorted((out_[k] - d * 0.2, out_[k] - d * 45.0))
                if any(np.all(b[0] < L[1] - 0.05) and np.all(b[1] > L[0] + 0.05) for b in block):
                    continue
                st = STACK.get(id(A))
                if st and not all(solid(c, st[0]) for c in ring(p - d * (st[1] + 0.5) * np.eye(3)[k], k, M / 2 + 1.1)):
                    continue  # the head would press on the spacer plate alone
                q = p.copy()
                q[k] -= d * 0.5
                r = p.copy()
                r[k] += d * 0.5
                if not all(solid(c, A) for c in ring(q, k, M / 2 + (1.1 if M == 3 else 1.2))) or not all(
                    solid(c, B) for c in ring(r, k, M / 2 + 1.0)
                ):
                    continue
                sink = (
                    max(ta - 6.0 - M, 0.0) if ta > 14 else 0.0
                )  # deep parts get the head sunk, so the screw stays short
                if st:  # never so deep that it sits in the spacer plate: then nothing would hold the part itself
                    sink = min(sink, max(ta - st[1] - SEAT, 0.0))
                if (
                    sink > 0.3
                    and id(A) in VOID
                    and reach(
                        [v - (d * (ta - sink) if i == k else 0) for i, v in enumerate(p)], k, -d, POCKET[M], VOID[id(A)]
                    )
                    < sink
                ):
                    continue  # the pocket for the head would meet another hole
                if (
                    whole
                    and sink > 0.3
                    and not all(
                        solid(c, A)
                        for z_ in (ta - sink + 0.3, ta - 0.3)
                        for c in ring(p - d * z_ * np.eye(3)[k], k, POCKET[M] / 2 + 0.2)
                    )
                ):
                    continue
                top = p.copy()
                top[k] -= d * (ta - sink)
                L = np.array([top - hd, top + hd])
                L[0][k], L[1][k] = sorted((top[k], top[k] - d * (M + 45.0)))
                own = [b for b in A if not sink]
                hit = any(np.all(b[0] < L[1] - 0.05) and np.all(b[1] > L[0] + 0.05) for b in [*wall, *own])
                if shut and not hit:
                    L[0][k], L[1][k] = sorted((top[k], top[k] - d * (sink + M + 45.0)))
                    hit = any(
                        np.all(b[0] < L[1] - 0.05) and np.all(b[1] > L[0] + 0.05) for b in shut
                    )  # bodies that undo.py has found in the way
                if hit:
                    continue
                ok.append((p, ta - sink, min(tb, 2.2 * M), sink))
            if len(ok) < 2:
                continue
            P = np.array([c[0] for c in ok])[:, o]
            D = np.linalg.norm(P[:, None] - P[None], axis=2)
            i, j = np.unravel_index(D.argmax(), D.shape)
            s = D[i, j]
            gap = max(
                HEAD[M] + 1, POCKET[M] + 0.8 if max(c[3] for c in ok) > 0.3 else 0.0
            )  # two sunk heads need metal between their pockets
            if s < gap:
                continue
            pick = [ok[i], ok[j]]
            line = (P[j] - P[i]) / s
            off = np.abs((P - P[i]) @ np.array([-line[1], line[0]]))
            far = np.where(off > gap)[0]
            if len(far):
                m_ = far[off[far].argmax()]
                pick.append(ok[m_])
                rest = [
                    n
                    for n in far
                    if ((P[n] - P[i]) @ np.array([-line[1], line[0]]))
                    * ((P[m_] - P[i]) @ np.array([-line[1], line[0]]))
                    < 0
                ]
                rest and pick.append(ok[max(rest, key=lambda n: off[n])])
            n = len(pick)
            w = max(min(hi - lo) / 2, 2.0)
            pull = GRIP[M] * n
            tilt = pull * w
            twist = MU * pull * s / 2
            safe = 1 / max(F / (MU * pull) + M_ / max(min(tilt, twist), 1e-9), 1e-9)
            if best is None or safe > best[0] * 1.15:
                best = safe, M, k, d, pick
        if best and best[0] > 3:
            break
    return best


def load():
    ST = json.loads((SRC / 'data/stages.json').read_text())
    SH = json.loads((SRC / 'Stages/shapes.json').read_text())
    AD = rd(SRC / 'Stages/adapters.csv')
    G = bodies.real(json.loads((SRC / 'data/source.json').read_text()))
    info = {(r['axis'], r['item']): r for r in rd(SRC / 'data/stages.csv')}
    mom = {
        (r['axis'], r['item']): max(float(r[k]) for k in ('pitch_Nm', 'yaw_Nm', 'roll_Nm')) * 1000
        for r in rd(SRC / 'Stages/moments.csv')
    }
    return ST, SH, AD, G, info, mom


def G_name(P, m, i):
    return P[m, i]['name'] if (m, i) in P else i


def machine(only):
    ST, SH, AD, G, info, mom = load()
    AD = [r for r in AD if r['machine'] == only]
    ST = [r for r in ST if r['machine'] == only]
    G = {only: G[only]}
    P = {(m, p['id']): p for m, q in G.items() for p in q['parts']}
    body = C.defaultdict(list)
    for r in ST:
        made = not info[r['axis'], r['item']]['part_number']
        for s in r['_solids']:
            b_ = (
                motorend.base_plate(s, r['_k'])[:2]
                if made and s['role'] == 'rail' and s['faces']
                else (s['lo'], s['hi'])
            )
            body[r['axis'], r['item'], s['role'], s['group']].append(np.array(b_, float))
    K = {(r['axis'], r['item']): r['_k'] for r in ST}
    walls = C.defaultdict(list)
    [
        walls[r['machine']].append((r['axis'], r['item'], np.array([s['lo'], s['hi']], float)))
        for r in ST
        for s in r['_solids']
    ]
    BANDS = (
        {(d['axis'], d['item']): d for d in json.loads((H / 'Stages/bands.json').read_text())}
        if (H / 'Stages/bands.json').exists()
        else {}
    )
    FACE = {
        (r['axis'], r['item'], s['role']): {(int(a), int(b)) for a, b in s['faces']}
        for r in ST
        for s in r['_solids']
        if s['role'] in ('unit', 'carriage')
    }  # the only sides that have the maker's holes: the base of a unit, the top of a carriage
    VOID.clear()
    KEYS.clear()
    STACK.clear()
    END = motorend.ends()
    SAME = C.defaultdict(set)
    for l in G[only]['links']:
        if l['kind'] == 'same unit':  # all boxes of one part, not only the next one
            a, b = l['parts']
            if G_name(P, only, a) != G_name(P, only, b):
                SAME[a].add(b)
                SAME[b].add(a)
                continue
            s_ = {a, b} | {x for x in SAME[a] | SAME[b] if G_name(P, only, x) == G_name(P, only, a)}
            [SAME[v].update(s_ - {v}) for v in s_]
    for r in ST:
        for s in r['_solids']:
            ln = info[r['axis'], r['item']]['line']
            key = r['axis'], r['item'], s['role'], s['group']
            e = END.get((r['axis'], r['item']))
            o_ = [i for i in range(3) if i != r['_k']]
            if s['role'] == 'fixed block' and e and motorend.keyholes(e, s['hi'][o_[0]] - s['lo'][o_[0]]):
                c = (np.array(s['lo'], float) + np.array(s['hi'], float)) / 2
                for u, v in itertools.product((-15.5, 15.5), repeat=2):
                    q = c.copy()
                    q[o_[0]] += u
                    q[o_[1]] += v
                    KEYS.setdefault(id(body[key]), []).append((q, r['_k']))
            if s['role'] in ('fixed block', 'free block', 'nut') and ln in BORE:
                VOID.setdefault(id(body[key]), []).extend(
                    bores(
                        np.array([s['lo'], s['hi']], float),
                        s['role'],
                        r['_k'],
                        ln,
                        END[r['axis'], r['item']]['s'] * (-1 if s['role'] == 'free block' else 1),
                    )
                )
    out = []
    bad = []
    one = []
    weak = []
    glued = []
    miss = []
    short = []
    weakbox = {}
    n = 0
    add = {no: [arr(b) for b in s['add']] for no, s in SH.items()}
    for (
        no,
        s,
    ) in (
        SH.items()
    ):  # holes the study planned in this bracket, cut as in holdersolid.py: a screw of another joint may not meet them
        for kind, *c, k, d, M, deep, head, under in s.get('holes', ()):
            if kind == 'bond':
                continue
            for R, a, b in (
                ((0.42 * M, -1.0, deep + 1.5),)
                if kind == 'thread'
                else (
                    ((M / 2, -1.0, deep),)
                    if kind in ('pin', 'tube')
                    else ((M / 2 + 0.25, -1.0, under), (head / 2 + 0.3, under, 400.0))
                )
            ):
                lo, hi = sorted((c[k] + d * a, c[k] + d * b))
                VOID.setdefault(id(add[no]), []).append((np.array(c, float), R, k, lo, hi))

    def put(r, a, b, res, how, joint, A, B):
        safe, M, k, d, pick = res
        maker = how == "maker's threads"
        for p, ta, tb, sink in pick:
            p = np.array(p, float)
            ta, sink = past_keys(A, p, k, d, ta, sink)
            real = run(p, k, d, B)
            self_ = lambda V: others(V, p, k)
            room = tb if maker else min(real, reach(p, k, d, 0.84 * M, self_(VOID.get(id(B), ()))))
            blind = room < real - 0.05
            full = tb
            w = 0.0
            q = screw(M, ta + sink, sink, room, True, maker, self_(VOID.get(id(A), ())), p, k, d) or (
                None
                if maker or blind
                else screw(M, ta + sink, sink, room, False, maker, self_(VOID.get(id(A), ())), p, k, d)
            )
            if q is None:
                short.append((r['axis'], r['item'], joint, a, b, M, round(ta, 1), round(sink, 1), round(room, 1), how))
                q = (next((v for v in LENGTHS[M] if v >= ta + 0.7 * M), LENGTHS[M][-1]), 0.0, ta, sink, tb)
            L_, w, ta, sink, e = q
            if not maker:
                tb = min(room, e + LEAD[M] + 0.5)
                if real - tb < 1.2 and not blind:
                    tb = real  # no thin skin at the end: the hole goes through
                full = tb if tb >= real - 0.05 else tb - LEAD[M]
            (a_, _, pa), (b_, _, pb) = a.partition(' with '), b.partition(' with ')
            for n_, u_, w_, D_ in (
                (a_, -d * (ta + sink), 0.0, 1.1 * M),
                (b_, 0.0, d * tb, 0.84 * M),
                *(
                    [(pa or pb, -d * (ta + sink), 0.0, 1.1 * M)] if pa or pb else []
                ),  # a spacer plate lets the screw pass
                *([(a, -d * (ta + sink), -d * ta, POCKET[M])] if sink > 0.3 else []),
            ):
                for key_ in keys_(n_):
                    BO.setdefault(key_, []).append(
                        (np.array(p, float), D_ / 2, k, min(p[k] + u_, p[k] + w_), max(p[k] + u_, p[k] + w_))
                    )
            out.append(
                dict(
                    machine=r['machine'],
                    axis=r['axis'],
                    item=r['item'],
                    joint=joint,
                    clear_part=a,
                    thread_part=b,
                    M=M,
                    along='xyz'[k],
                    into=d,
                    x=round(p[0], 2),
                    y=round(p[1], 2),
                    z=round(p[2], 2),
                    clear_mm=round(ta, 1),
                    sunk_mm=round(sink, 1),
                    thread_mm=round(tb, 1),
                    length=L_,
                    washer=w,
                    full_mm=round(full, 1),
                    safety=round(min(safe, 99), 1),
                    kind=how,
                )
            )

    ALIAS = {}  # parts milled from one block: a screw in one of them is a hole for the others too
    for r in rd(H / 'Machines' / only / 'joints.csv') if (H / 'Machines' / only / 'joints.csv').exists() else []:
        if r['type'] == 'one piece':
            s_ = ALIAS.get(r['name_a'], {r['name_a']}) | ALIAS.get(r['name_b'], {r['name_b']})
            [ALIAS.__setitem__(v, s_) for v in s_]
    for n_ in [
        p['name'] for (m_, _), p in P.items() if m_ == only and p['name'].endswith(' foot')
    ]:  # the foot that amend.py puts under a part is milled from the same block
        if any(m_ == only and p['name'] == n_[:-5] for (m_, _), p in P.items()):
            s_ = ALIAS.get(n_, {n_}) | ALIAS.get(n_[:-5], {n_[:-5]})
            [ALIAS.__setitem__(v, s_) for v in s_]

    f_ = H / 'Machines' / only / 'parts.csv'  # one line of the part list with several bodies is one block too
    BLOCK = [r['ids'].split() for r in rd(f_) if r['make'] == 'MAKE' and ' ' in r['ids']] if f_.exists() else []

    def same(n):  # the other parts that are milled from one block with this one
        n = n.partition(' with ')[0]
        ids = {i for q in BLOCK if any(P[only, i]['name'] == n for i in q if (only, i) in P) for i in q}
        return [
            np.array([np.array(p['centre']) - np.array(p['size']) / 2, np.array(p['centre']) + np.array(p['size']) / 2])
            for (m_, i_), p in P.items()
            if m_ == only and p['name'] != n and (p['name'] in ALIAS.get(n, ()) or i_ in ids)
        ]

    BO = {}
    KEEP = (
        []
    )  # bores by the name of the piece: holes on the drawing and screws placed before. Every list of boxes of that piece points to the same bores

    def reg(boxes_, name):
        ls = [BO.setdefault(key_, []) for key_ in dict.fromkeys(w for v in keys_(name) for w in (v, *ALIAS.get(v, ())))]
        L = ls[0]
        KEEP.append(boxes_)
        old = VOID.get(id(boxes_))
        isinstance(old, list) and L.extend(b for b in old if all(b is not x for x in L))
        VOID[id(boxes_)] = Chain(ls)
        return boxes_

    for h in rd(SRC / 'Machines' / only / 'holes.csv') if (SRC / 'Machines' / only / 'holes.csv').exists() else []:
        if '-BR' in h['joint'] or h['kind'] not in ('tapped', 'clearance', 'reamed'):
            continue
        k_, q_ = 'xyz'.index(h['axis']), [float(h[c]) for c in 'xyz']
        e_ = q_[k_] + float(h['into']) * float(h['depth'])
        BO.setdefault(h['name'], []).append(
            (np.array(q_), max(float(h['dia']), float(h['cbore'] or 0)) / 2, k_, min(q_[k_], e_), max(q_[k_], e_))
        )
    for r in (
        rd(H / 'Stages/fixings.csv') if (H / 'Stages/fixings.csv').exists() else []
    ):  # screws into the maker's own threads cannot move: the others keep clear of them from the start
        if r['machine'] != only or r['kind'][:5] != 'maker':
            continue
        k_, d_, M_, q_ = 'xyz'.index(r['along']), int(r['into']), int(r['M']), np.array([float(r[c]) for c in 'xyz'])
        t_, s_ = float(r['clear_mm']), float(r['sunk_mm'])
        for n_, u_, w_, D_ in (
            (r['clear_part'], -d_ * (t_ + s_), 0.0, 1.1 * M_),
            (r['thread_part'], 0.0, d_ * float(r['thread_mm']), 0.84 * M_),
            *([(r['clear_part'], -d_ * (t_ + s_), -d_ * t_, POCKET.get(M_, 2.0 * M_))] if s_ > 0.3 else []),
        ):
            for key_ in keys_(n_):
                BO.setdefault(key_, []).append(
                    (q_, D_ / 2, k_, min(q_[k_] + u_, q_[k_] + w_), max(q_[k_] + u_, q_[k_] + w_))
                )
    BEHIND = json.loads((H / 'Stages/behind.json').read_text()) if (H / 'Stages/behind.json').exists() else {}

    def far(an, bn):  # boxes of the bodies that shut this joint in, found by undo.py
        out_ = []
        for n_ in BEHIND.get(f'{only}|{an}|{bn}', ()):
            out_ += (
                add.get(n_)
                or [b for (a_, i_, r_, g_), L_ in body.items() if n_ == f'{r_} of {i_}' for b in L_]
                or [
                    np.array(
                        [
                            np.array(p['centre']) - np.array(p['size']) / 2,
                            np.array(p['centre']) + np.array(p['size']) / 2,
                        ]
                    )
                    for (m_, _), p in P.items()
                    if m_ == only and p['name'] == n_
                ]
            )
        return out_

    def bodyname(t):
        return f"{t[2]} of {t[1]}" if t[0] != 'p' else None

    for r in AD:
        m = r['machine']
        ke, te = eval(r['_k']) if r['_k'] else None, eval(r['_t']) if r['_t'] else None
        F = 30.0 + (float(info.get((r['axis'], r['item']), {}).get('load_N') or 0))
        Mo = mom.get((r['axis'], r['item']), 0.0) if r['role'] in ('carriage', 'unit', 'rail') else 0.0
        no = r['no']
        if r['joint'] == 'base of its group' or not ke:
            continue
        if r['role'] == 'tie to the new piece' and any(
            x['no']
            and x['joint'] == 'planned holes'
            and (x['axis'], x['item'], x['to']) == (r['axis'], r['item'], r['to'])
            for x in AD
        ):
            continue  # that piece already uses the planned holes of the part

        def boxes(t):
            if t[0] == 'p':
                return (
                    [
                        np.array(
                            [
                                np.array(P[m, i]['centre']) - np.array(P[m, i]['size']) / 2,
                                np.array(P[m, i]['centre']) + np.array(P[m, i]['size']) / 2,
                            ]
                        )
                        for i in (t[1], *sorted(SAME.get(t[1], ())))
                    ],
                    P[m, t[1]]['name'],
                    False,
                )  # with everything that is one piece with it
            t = t[1] if t[0] == 'b' else t
            nb = body.get(tuple(t), [])
            return nb, f'{t[2]} of {t[1]}', tuple(t)

        own, on, okey = boxes(ke)
        tgt, tn, tkey = boxes(te) if te else ([], '', False)
        near = [b for a_, i_, b in walls[m] if (a_, i_) == (r['axis'], r['item'])]
        notin = lambda S: [b for b in near if not any(np.allclose(b, s) for s in S)]
        pairs = []
        if no and r['joint'] == 'spacer plate' and te and (okey or tkey):
            if not okey:
                own, tgt, on, tn, okey, tkey = tgt, own, tn, on, tkey, okey
            plate = add[no]
            f_ = faces(plate, tgt)
            behind = 0.0  # metal of the part behind the plate
            if f_:
                k_, d_, x_, lo_, hi_ = f_[0]
                behind = run(np.insert((lo_ + hi_) / 2, k_, x_), k_, d_, tgt)
            if (
                okey[2] == 'carriage'
            ):  # the thread is in the carriage: the screw comes from the other side, through both
                pairs.append((own, [*plate, *tgt], on, tn + ' with ' + no, False, 'direct'))
            elif behind >= 4.2 and not tn.startswith('unit of '):  # 1.4 x M3 at least, see place_
                # one screw, one thread: it goes through the plate and holds in the part behind it
                e_ = float((plate[0][1] - plate[0][0])[k_])
                pairs.append(([*own, *plate], tgt, on, tn + ' with ' + no, False, 'direct'))
                STACK[id(pairs[-1][0])] = own, e_
                KEEP.append(own)
            else:  # hardened or too thin for a thread: the plate has it, and is glued on
                pairs.append((own, plate, on, no, False, 'direct'))
                pairs.append((plate, tgt, no, tn, False, 'glue'))
        elif no:
            pairs.append((add[no], own, no, on, okey, 'body'))
        if no and r['joint'] not in ('planned holes', 'spacer plate') and te:
            other = [x['no'] for x in AD if x['no'] and x['no'] != no and x['_k'] and tkey and eval(x['_k']) == tkey]
            if r['joint'] == 'same piece' and other:
                pairs.append((add[no], [b for o_ in other for b in add[o_]], no, '+'.join(other), False, 'piece'))
            elif (r['axis'], r['item'], r['role']) in TO:
                o_ = next(
                    x['no']
                    for x in AD
                    if x['no']
                    and x['axis'] == r['axis']
                    and (x['item'], x['role']) == TO[r['axis'], r['item'], r['role']]
                )
                pairs.append((add[no], add[o_], no, o_, False, 'piece'))
            else:
                pairs.append((add[no], tgt, no, tn, tkey, 'machine'))
        if (
            not no and r['to'] == 'the piece of the other side' and tkey
        ):  # it is bolted to the bracket of the other body, not to that body
            j_ = next((x['no'] for x in AD if x['no'] and x['_k'] and tuple(eval(x['_k'])) == tkey), None)
            if j_ and faces(own, add[j_]):
                tgt, tn, tkey = add[j_], j_, False
        if not no:
            if ke[0] == 'p' and tkey:
                own, tgt, on, tn, okey, tkey = tgt, own, tn, on, tkey, okey  # the stage body always comes first
            pairs.append((own, tgt, on, tn, False, 'direct'))
        if (r['axis'], no) in OUTER:
            pairs.reverse()
        for A, B, an, bn, bkey, side in pairs:
            sp = bn.partition(' with ')[2] if id(A) in STACK else ''
            reg(A, an + (' with ' + sp if sp else ''))
            reg(B, bn.partition(' with ')[0] if sp else bn)
            n += 1
            if side == 'body' and bn.startswith('pulley block of '):  # an idler on a pin, placed by extend.py
                h_ = next((h for h in SH[no]['holes'] if h[0] == 'pin'), None)
                wall = h_ and all(
                    solid(c_, A)
                    for t_ in (0.5, h_[7] - 0.5)
                    for c_ in ring(np.array(h_[1:4]) + h_[5] * t_ * np.eye(3)[h_[4]], h_[4], h_[6] / 2 + 1.5)
                )
                if not wall or h_[7] < 7.5:
                    bad.append((r['axis'], r['item'], r['role'], side, 'no metal for the pin of the idler', an, bn, h_))
                    continue
                pull, deep_ = 100 + 2 * F, h_[7]  # both strands, 50 N tension in each
                bend = pull * WIDE / 2 / (math.pi * 5**3 / 32)
                press = 6 * pull * (WIDE + deep_) / 2 / (5 * deep_**2)
                glued.append(
                    dict(
                        machine=m,
                        axis=r['axis'],
                        item=r['item'],
                        side=side,
                        part_a=an,
                        part_b=bn,
                        face_mm='pin 5',
                        area_mm2=round(math.pi * 5 * deep_),
                        load_N=round(pull),
                        moment_Nmm=round(pull * WIDE / 2),
                        stress_MPa=round(bend),
                        safety=round(min(600 / bend, 200 / press), 1),
                        how=f'the idler turns on a hardened pin 5 h6 x {WIDE + deep_:.0f}, glued {deep_:.0f} deep into the reamed hole of the bracket with retaining compound. Then glue the inner rings of its two bearings to the pin, 0.5 mm shim against the bracket',
                    )
                )
                continue
            role = bkey[2] if bkey else ''
            q = info.get(bkey[:2]) if bkey else None
            k_ = K.get(bkey[:2]) if bkey else None
            fam = (q['rail'].split()[0] if q and q['rail'] else '') if not (q and unit_(q)) else unit_(q)
            if {(*k_x[:3],) for k_x in (okey, bkey) if k_x} & DRAWN:
                glued.append(
                    dict(
                        machine=only,
                        axis=r['axis'],
                        item=r['item'],
                        side=side,
                        part_a=an,
                        part_b=bn,
                        face_mm='',
                        area_mm2='',
                        load_N=round(F),
                        moment_Nmm=round(Mo),
                        stress_MPa='',
                        safety=round(4 * GRIP[3] * MU / max(F + Mo * 2 / 15 * MU, 1), 1),
                        how='four M3x6 countersunk, drawn with the unit',
                    )
                )
                continue
            two = (
                PAIR.get(' '.join(q['rail'].split()[:2]), 0.0) if q and q['rail'] else 0.0
            )  # two carriages on one rail: their centres lie this far apart, there is nothing to screw into in the middle
            if role == 'carriage' and fam in OWN:  # the four threads of the carriage
                al, ac, M, dp = OWN[fam]
                got = []
                for k, d, x, lo, hi in [f_ for f_ in faces(A, B) if (f_[0], -f_[1]) in FACE[bkey[:3]]][:2]:
                    o = [i for i in range(3) if i != k]
                    if k == k_:
                        continue
                    c = B[0].mean(0)
                    for s1, s2, s3 in itertools.product((-1, 1), (-1, 1), (-1, 1) if two else (0,)):
                        p = c.copy()
                        p[k] = x
                        p[k_] += s1 * al / 2 + s3 * two / 2
                        w_ = next(i for i in o if i != k_)
                        p[w_] += s2 * ac / 2
                        q_ = p.copy()
                        q_[k] -= d * 0.5
                        ta = run(p, k, -d, A)
                        if 2.8 <= ta < MOST and all(solid(c_, A) for c_ in ring(q_, k, M / 2 + 1.0)):
                            sink = max(ta - 6 - M, 0) if ta > 12 else 0.0
                            whole_ = access(p, k, d, ta, M, A)
                            if whole_ < MOST:
                                got.append((p, ta - sink, dp, sink + whole_ - ta))
                    if len(got) >= 2:
                        break
                    got = []
                if (
                    len(got) >= 2
                    and two
                    and not all(sum((a[0][k_] - c[k_]) * v > 0 for a in got) >= 2 for v in (-1, 1))
                ):
                    bad.append((r['axis'], r['item'], r['role'], side, 'second carriage loose', an, bn))
                    miss.append(
                        dict(
                            axis=r['axis'],
                            item=r['item'],
                            role=r['role'],
                            group=r['group'],
                            side=side,
                            an=an,
                            bn=bn,
                            A=A,
                            B=B,
                            ar='',
                            br=role,
                            F=F,
                            Mo=Mo,
                        )
                    )
                    continue
                free = [g for g in got if not crosses(g, k, -d, M, A)]
                if len(free) >= 3 and not two:
                    got = (
                        free  # one of the maker's threads stays empty when its screw would cut a thread of the bracket
                    )
                if len(got) >= 2:
                    sf = hold(
                        [a[0] for a in got],
                        [GRIP[M]] * len(got),
                        k,
                        F,
                        vectors().get((r['axis'], r['item']), (Mo,) * 3),
                    )
                    if sf < (1.0 if len(got) >= (8 if two else 4) else 1.4):
                        weak.append(
                            (r['axis'], r['item'], r['role'], r['group'], side, round(sf, 2), an, bn, F, Mo, None)
                        )
                        weakbox[r['axis'], r['item'], an, bn] = A, B, '', role
                    put(
                        r,
                        an,
                        bn,
                        (sf, M, k, d, got),
                        "maker's threads",
                        side,
                        A,
                        B,
                    )
                    continue
            if (
                side == 'direct' and okey and okey[2] in ('carriage', 'unit') or role == 'unit'
            ):  # base holes of a unit, or a carriage straight under a part: thread or clearance in the made part, at the maker's pattern
                key = okey if side == 'direct' else bkey
                q = info[key[:2]]
                fam = unit_(q) or (q['rail'] or '-').split()[0]
                U, V = (A if id(A) in STACK else own, B) if side == 'direct' else (B, A)
                vn = bn if side == 'direct' else an
                un = on if side == 'direct' else bn
                k_ = K[key[:2]]
                got = []
                un_unit = key[2] == 'unit' and fam in BASE
                for k, d, x, lo, hi in [f_ for f_ in faces(U, V) if (f_[0], f_[1]) in FACE.get(key[:3], ())][:3]:
                    if k == k_:
                        continue
                    w_ = next(i for i in range(3) if i not in (k, k_))
                    c = U[0].mean(0)
                    if un_unit:
                        pi, ac, M = BASE[fam]
                        L = float(q['rail_mm'])
                        f0 = FIRST[fam].get(int(L), 50)
                        at = np.arange(f0, L - f0 + 1, pi) - L / 2
                        mid = c[k_]
                        pts = [(mid + a, s * ac / 2) for a in at for s in (-1, 1)]
                    elif fam in OWN:
                        al, ac, M, dp = OWN[fam]
                        two = PAIR.get(' '.join(q['rail'].split()[:2]), 0.0)
                        pts = [
                            (c[k_] + s1 * al / 2 + s3 * two / 2, s2 * ac / 2)
                            for s3 in ((-1, 1) if two else (0,))
                            for s1 in (-1, 1)
                            for s2 in (-1, 1)
                        ]
                    else:
                        break
                    for a, b in pts:
                        p = c.copy()
                        p[k] = x
                        p[k_] = a
                        p[w_] += b
                        q_ = p.copy()
                        q_[k] += d * 0.5
                        tb = run(p, k, d, V)
                        if id(U) in STACK and reach(p, k, d, 0.84 * M, others(VOID.get(id(V), ()), p, k)) < M + LEAD[M]:
                            continue  # another hole crosses here. The thread is not in the plate any more, so it needs this depth
                        if (tb >= 1.2 * M if un_unit else 2.8 <= tb < MOST) and all(
                            solid(c_, V) for c_ in ring(q_, k, M / 2 + 0.9)
                        ):
                            sink = 0.0 if un_unit or tb <= 12 else tb - 6 - M
                            if id(V) in STACK:
                                sink = min(sink, max(tb - STACK[id(V)][1] - SEAT, 0.0))
                            if not un_unit:  # the screw comes from this side
                                whole_ = access(p, k, -d, tb, M, V)
                                if whole_ >= MOST:
                                    continue
                                sink, tb = sink + whole_ - tb, whole_
                            got.append(
                                (
                                    p,
                                    5.0 + (STACK[id(U)][1] if id(U) in STACK else 0.0) if un_unit else tb - sink,
                                    min(tb, 2 * M) if un_unit else dp,
                                    sink,
                                )
                            )
                    if (
                        not un_unit and len(got) > 2
                    ):  # heads that undo.py found behind another part stay out, as long as two screws are left on each carriage
                        W_ = far(an, bn) + far(bn, an)

                        def covered(a):
                            L_ = np.array([a[0] - 3.0, a[0] + 3.0])
                            L_[0][k], L_[1][k] = sorted(
                                (a[0][k] + d * (a[1] + 0.1), a[0][k] + d * (a[1] + a[3] + 40.0))
                            )
                            return any(np.all(b[0] < L_[1] - 0.05) and np.all(b[1] > L_[0] + 0.05) for b in W_)

                        free_ = [a for a in got if not covered(a)]
                        got = (
                            free_
                            if len(free_) >= 2
                            and (not two or all(sum((a[0][k_] - c[k_]) * v > 0 for a in free_) >= 2 for v in (-1, 1)))
                            else got
                        )
                    if len(got) >= 2:
                        break
                    got = []
                if (
                    len(got) >= 2
                    and not un_unit
                    and two
                    and not all(sum((a[0][k_] - c[k_]) * v > 0 for a in got) >= 2 for v in (-1, 1))
                ):
                    bad.append((r['axis'], r['item'], r['role'], side, 'second carriage loose', un, vn))
                    miss.append(
                        dict(
                            axis=r['axis'],
                            item=r['item'],
                            role=r['role'],
                            group=r['group'],
                            side=side,
                            an=un,
                            bn=vn,
                            A=U,
                            B=V,
                            ar=key[2],
                            br='',
                            F=F,
                            Mo=Mo,
                        )
                    )
                    continue
                free = [g for g in got if un_unit or not crosses(g, k, d, M, V)]
                if len(free) >= 3 and not two:
                    got = free
                if len(got) >= 2:
                    sf = hold([a[0] for a in got], [GRIP[M]] * len(got), k, F, vectors().get(key[:2], (Mo,) * 3))
                    if sf < (1.0 if len(got) >= (8 if two else 4) else 1.4):
                        weak.append(
                            (r['axis'], r['item'], r['role'], r['group'], side, round(sf, 2), un, vn, F, Mo, None)
                        )
                        weakbox[r['axis'], r['item'], un, vn] = U, V, key[2], ''
                    if un_unit:
                        put(r, un, vn, (sf, M, k, d, got), "maker's base holes", side, U, V)
                    else:
                        put(r, vn, un, (sf, M, k, -d, got), "maker's threads", side, V, U)
                    continue
            band = BANDS.get((r['axis'], r['item']))
            strap = r['axis'] == 'H-Datum-fixture/Z2'
            if (
                (an.startswith('motor of ') or bn.startswith('motor of ')) and not band and not strap
            ):  # no room for a band: glued
                g_ = bond(A, B, F, max(Mo, 40.0 * F))
                if g_ and g_[3] >= 2.5:
                    glued.append(
                        dict(
                            machine=m,
                            axis=r['axis'],
                            item=r['item'],
                            side=side,
                            part_a=an,
                            part_b=bn,
                            face_mm=g_[1],
                            area_mm2=g_[0],
                            load_N=round(F),
                            moment_Nmm=round(max(Mo, 40.0 * F)),
                            stress_MPa=g_[2],
                            safety=g_[3],
                            how='toughened epoxy, no holes in the side of a gearhead and no room for a band. Grind the paint off first. Keep the spare motor with a bracket already glued on',
                        )
                    )
                else:
                    bad.append((r['axis'], r['item'], r['role'], side, 'glue too weak', an, bn, F, round(Mo), g_))
                continue
            if an.startswith('motor of ') or bn.startswith(
                'motor of '
            ):  # a gearhead has no holes in its side: a band clamp round the head and the pad, see bands.py
                glued.append(
                    dict(
                        machine=m,
                        axis=r['axis'],
                        item=r['item'],
                        side=side,
                        part_a=an,
                        part_b=bn,
                        face_mm='',
                        area_mm2='',
                        load_N=round(F),
                        moment_Nmm=round(Mo),
                        stress_MPa='',
                        safety=round(2 * (2000 if strap else band['pull_N'] * band['bands']) * MU * 2 / F, 1),
                        how=(
                            'steel strap, see Units/H-Datum-fixture_strap'
                            if r['axis'] == 'H-Datum-fixture/Z2'
                            else band['clamp'] + ', round the gearhead and through the slots of the bracket'
                        ),
                    )
                )
                continue
            whole = (
                A,
                B,
            )  # a bought unit or carriage is hardened: no holes of our own, only the maker's. If it is one piece with a bracket, the screws go into the bracket
            solid_ = [
                (
                    None
                    if n_.startswith(('unit of ', 'carriage of ')) and ' with J' not in n_
                    else (
                        [b for j_ in n_.split(' with ')[-1].split('+') for b in add.get(j_, ())]
                        if n_.startswith(('unit of ', 'carriage of '))
                        else S_
                    )
                )
                for n_, S_ in ((an, A), (bn, B))
            ]
            if (
                side != 'glue'
                and (solid_[0] is None or solid_[1] is None)
                and (r['axis'], r['item'], r['role']) not in ONLYGLUE
            ):
                bad.append((r['axis'], r['item'], r['role'], side, 'no hole of the maker', an, bn, F, round(Mo)))
                miss.append(
                    dict(
                        axis=r['axis'],
                        item=r['item'],
                        role=r['role'],
                        group=r['group'],
                        side=side,
                        an=an,
                        bn=bn,
                        A=A,
                        B=B,
                        ar=okey[2] if okey and an == on else '',
                        br=bkey[2] if bkey else '',
                        F=F,
                        Mo=Mo,
                    )
                )
                continue
            if solid_[0] is None or solid_[1] is None or side == 'glue':
                g_ = bond(A, B, F, Mo)
                if g_ and g_[3] >= 2.5:
                    glued.append(
                        dict(
                            machine=m,
                            axis=r['axis'],
                            item=r['item'],
                            side=side,
                            part_a=an,
                            part_b=bn,
                            face_mm=g_[1],
                            area_mm2=g_[0],
                            load_N=round(F),
                            moment_Nmm=round(Mo),
                            stress_MPa=g_[2],
                            safety=g_[3],
                            how='toughened epoxy, no holes in the bought part. Grind the face bright and degrease it. Warm to 150 C to take it off',
                        )
                    )
                    continue
                bad.append((r['axis'], r['item'], r['role'], side, 'glue too weak', an, bn, F, round(Mo), g_))
                continue
            A, B = solid_
            w1, w2 = far(an, bn), far(bn, an)
            res = place(A, B, notin(A) if side != 'direct' else [], F, Mo, w1, same(an)) or None
            Ar, Br = A, B
            if id(A) in STACK:  # from the other side the plate belongs to the part under it
                (Ar, e_), Br = STACK[id(A)], [*B, *add[sp]]
                STACK[id(Br)] = B, e_
                VOID[id(Ar)], VOID[id(Br)] = VOID.get(id(A), ()), VOID.get(id(B), ())
                KEEP.append(Br)
            rev = (
                place(Br, Ar, near if r['axis'] in TIGHT else [], F, Mo, w2 or w1, same(bn))
                if (res is None or res[0] < 2)
                and (
                    not bkey
                    or role in ('rail', 'fixed block', 'free block', 'nut', 'rack', 'belt clamp', 'pulley block')
                )
                else None
            )
            if w1 and res is None and rev is None:
                res = (
                    place(A, B, notin(A) if side != 'direct' else [], F, Mo, (), same(an)) or None
                )  # nothing keeps clear of the bodies in the way
            if res is None and rev is None and same(an):
                res = place(A, B, notin(A) if side != 'direct' else [], F, Mo, w1) or None
            if rev and (res is None or rev[0] > res[0]):
                put(r, bn, an, rev, 'new', side, Br, Ar)
                res = rev
            elif res:
                put(r, an, bn, res, 'new', side, A, B)
            elif side == 'piece':
                one.append(
                    (
                        no,
                        (
                            bn.split('+')[0]
                            if len(bn.split('+')) == 1
                            else min(
                                bn.split('+'),
                                key=lambda o_: sum(
                                    np.linalg.norm(np.maximum(np.maximum(a_[0] - b_[1], b_[0] - a_[1]), 0))
                                    for a_ in add[no][:1]
                                    for b_ in add[o_][:1]
                                ),
                            )
                        ),
                    )
                )
                one[-1] += (round(float(neck(add[no], add[one[-1][1]], F, Mo)), 1),)
                if one[-1][2] > NECK:
                    bad.append(
                        (
                            r['axis'],
                            r['item'],
                            r['role'],
                            side,
                            r['joint'],
                            an,
                            bn,
                            f'{one[-1][2]} MPa in the face of one block',
                        )
                    )
                continue  # too little face for screws: both are milled from one block
            else:
                A, B = whole
                g_ = bond(A, B, F, Mo) if r['axis'] not in NOGLUE else None
                if g_ and g_[3] >= 1.5:
                    glued.append(
                        dict(
                            machine=m,
                            axis=r['axis'],
                            item=r['item'],
                            side=side,
                            part_a=an,
                            part_b=bn,
                            face_mm=g_[1],
                            area_mm2=g_[0],
                            load_N=round(F),
                            moment_Nmm=round(Mo),
                            stress_MPa=g_[2],
                            safety=g_[3],
                            how='glue only, two 3 mm dowel pins drilled through both after curing where the face is 10 mm or wider',
                        )
                    )
                    continue
                bad.append(
                    (
                        r['axis'],
                        r['item'],
                        r['role'],
                        side,
                        r['joint'],
                        an,
                        bn,
                        [tuple(np.round(f[4] - f[3], 1)) for f in faces(A, B)[:2]],
                        F,
                        round(Mo),
                        g_,
                    )
                )
                miss.append(
                    dict(
                        axis=r['axis'],
                        item=r['item'],
                        role=r['role'],
                        group=r['group'],
                        side=side,
                        an=an,
                        bn=bn,
                        A=A,
                        B=B,
                        ar=okey[2] if okey and an == on else '',
                        br=bkey[2] if bkey else (okey or ('', '', ''))[2] if bn == on else '',
                        F=F,
                        Mo=Mo,
                    )
                )
                continue
            if res[0] < 1.5:
                weak.append(
                    (
                        r['axis'],
                        r['item'],
                        r['role'],
                        r['group'],
                        side,
                        round(float(res[0]), 2),
                        an,
                        bn,
                        F,
                        Mo,
                        bond(A, B, F, Mo) if r['axis'] not in NOGLUE else None,
                    )
                )
                weakbox[r['axis'], r['item'], an, bn] = (
                    A,
                    B,
                    okey[2] if okey and an == on else '',
                    bkey[2] if bkey else '',
                )
    for b in list(bad):
        if (*b[:4],) in PROVEN:
            x = next(v for v in miss if (v['axis'], v['item'], v['role'], v['side']) == b[:4])
            sf, how = PROVEN[b[:4]](x['F'], max(x['Mo'], 1.0))
            bad.remove(b)
            miss.remove(x)
            glued.append(
                dict(
                    machine=m,
                    axis=b[0],
                    item=b[1],
                    side=b[3],
                    part_a=x['an'],
                    part_b=x['bn'],
                    face_mm='',
                    area_mm2='',
                    load_N=round(x['F']),
                    moment_Nmm=round(x['Mo']),
                    stress_MPa='',
                    safety=round(sf, 1),
                    how=how,
                )
            )
            sf < 1.5 and bad.append(b)

    def pinned(a, i, an, bn, F, Mo, pull):
        """Only between parts made here: bought carriages, drives and hardened rails take no reamer."""
        for n_ in (an, bn):
            for w in re.split(r' with |\+', n_):
                if re.match(r'(carriage|unit|motor|nut|fixed block|free block|rack) of ', w):
                    return None
                if any(m_ == m and p['name'] == w and p.get('material') == 'bought' for (m_, _), p in P.items()):
                    return None
        A, B, *_ = weakbox[a, i, an, bn]
        v = dowels(A, B, F, Mo, pull, [b for a_, i_, b in walls[m] if (a_, i_) == (a, i)])
        return v if v and v[0] >= 1.5 else None

    for a, i, role, gr, side, s, an, bn, F, Mo, g_ in weak:  # several joints of one body carry the load together
        me = f'{role} of {i}'
        mine = {x['no'] for x in AD if x['no'] and (x['axis'], x['item'], x['role']) == (a, i, role)}

        def helps(x):
            """Side by side with this joint: from the same body to its brackets, or from the brackets of that body to what carries them. Not another bracket on the same base."""
            names = {w for v in (x['clear_part'], x['thread_part']) for w in re.split(r' with |\+', v)}
            return me in names if side == 'body' else bool(names & (mine | {me})) and x['joint'] != 'body'

        S = [x for x in out if x['axis'] == a and x['item'] == i and helps(x)]
        P_ = np.array([[x['x'], x['y'], x['z']] for x in S])
        G_ = np.array([GRIP[x['M']] if x['M'] in GRIP else 700.0 for x in S])
        k = 'xyz'.index(max('xyz', key=[x['along'] for x in S].count))
        safe = hold(P_, G_, k, F, vectors().get((a, i), (Mo,) * 3) if Mo else (0.0,) * 3)
        if safe >= (1.0 if 'carriage of' in an + bn and len(S) >= 4 else 1.4):
            continue
        safe = min(safe, 1.49)
        if safe < 1.5 and g_ and g_[3] >= 1.5:
            glued.append(
                dict(
                    machine=m,
                    axis=a,
                    item=i,
                    side=side,
                    part_a=an,
                    part_b=bn,
                    face_mm=g_[1],
                    area_mm2=g_[0],
                    load_N=round(F),
                    moment_Nmm=round(Mo),
                    stress_MPa=g_[2],
                    safety=g_[3],
                    how='glue under the screws of the list, which press the joint together while it cures',
                )
            )
        elif safe < 1.5 and (a, i, role, side) in PROVEN:
            sf, how = PROVEN[a, i, role, side](F, max(Mo, 1.0))
            glued.append(
                dict(
                    machine=m,
                    axis=a,
                    item=i,
                    side=side,
                    part_a=an,
                    part_b=bn,
                    face_mm='',
                    area_mm2='',
                    load_N=round(F),
                    moment_Nmm=round(Mo),
                    stress_MPa='',
                    safety=round(sf, 1),
                    how=how,
                )
            )
            sf < 1.5 and bad.append((a, i, role, side, 'grip', round(sf, 2), an, bn))
        elif safe < 1.5 and (pin := pinned(a, i, an, bn, F, Mo, G_.sum())):
            sf, D, long_, p, q = pin
            glued.append(
                dict(
                    machine=m,
                    axis=a,
                    item=i,
                    side=side,
                    part_a=an,
                    part_b=bn,
                    face_mm=f'2 pins {D}',
                    area_mm2='',
                    load_N=round(F),
                    moment_Nmm=round(Mo),
                    stress_MPa='',
                    safety=round(float(sf), 1),
                    how=f"set the joint, tighten its screws, then drill and ream through both parts for two dowel pins {D} m6 x {long_:.0f} (ISO 8734) at {' '.join(f'{v:.1f}' for v in p)} and {' '.join(f'{v:.1f}' for v in q)}. They take the twist, the screws only clamp",
                )
            )
        elif safe < 1.5:
            bad.append((a, i, role, side, 'grip', round(float(safe), 2), an, bn, F, round(Mo), g_))
            v_ = weakbox[a, i, an, bn]
            miss.append(
                dict(
                    axis=a,
                    item=i,
                    role=role,
                    group=gr,
                    side=side,
                    an=an,
                    bn=bn,
                    A=v_[0],
                    B=v_[1],
                    ar=v_[2] or (role if f'{role} of {i}' == an else ''),
                    br=v_[3] or (role if f'{role} of {i}' == bn else ''),
                    F=F,
                    Mo=Mo,
                )
            )
        else:
            for x in S:
                x['safety'] = max(x['safety'], round(float(safe), 1))
    for s_ in short:
        bad.append((s_[0], s_[1], '', s_[2], 'no screw length fits', *s_[3:]))
    return n, out, bad, one, glued, miss


def main():
    import concurrent.futures as cf

    c = C.Counter(r['machine'] for r in rd(SRC / 'Stages/adapters.csv'))
    with cf.ProcessPoolExecutor(12) as ex:
        R = dict(zip([m for m, _ in c.most_common()], ex.map(machine, [m for m, _ in c.most_common()])))
    n = sum(R[m][0] for m in R)
    out = [v for m in sorted(R) for v in R[m][1]]
    bad = [v for m in sorted(R) for v in R[m][2]]
    (
        (OUT.parent / 'one_piece.json').write_text(json.dumps([v for m in sorted(R) for v in R[m][3]]))
        if OUT.name == 'fixings.csv'
        else None
    )
    O = [v for m in sorted(R) for v in R[m][3]]
    print(
        'pairs milled from one block',
        len(O),
        'highest stress in the shared face',
        max((v[2], *v[:2]) for v in O) if O else '-',
    )
    G = [v for m in sorted(R) for v in R[m][4]]
    if G and OUT.name == 'fixings.csv':
        with open(OUT.parent / 'glued.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, G[0], lineterminator='\n')
            w.writeheader()
            w.writerows(G)
    print('glued', len(G), 'lowest', min((x['safety'] for x in G), default='-'))
    with open(OUT, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, out[0], lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    return n, out, bad


if __name__ == '__main__':
    n, o, b = main()
    known = (
        {
            tuple(v.strip() for v in l.split('|')[:4])
            for l in (H / 'data/open_joints.txt').read_text(encoding='utf-8').splitlines()
            if l.strip() and l[0] != '#'
        }
        if (H / 'data/open_joints.txt').exists()
        else set()
    )
    new = [x for x in b if tuple(map(str, x[:4])) not in known]
    if '--accept' in sys.argv:
        (H / 'data/open_joints.txt').write_text(
            '# Joints that still need a small redesign by hand: the bracket touches its part on too narrow a face for two screws, or the grip is too weak. axis | item | body | side | what is wrong | pieces\n'
            + '\n'.join(
                ' | '.join(
                    [
                        *map(str, x[:4]),
                        ' '.join(str(v) for v in x[4:6]) if x[4] == 'grip' else str(x[4]),
                        ', '.join(str(v) for v in x[5:] if isinstance(v, str)),
                    ]
                )
                for x in b
            )
            + '\n',
            encoding='utf-8',
        )
    print(
        n,
        'joints |',
        len(o),
        'screws |',
        dict(C.Counter(x['kind'] for x in o)),
        '| M',
        dict(C.Counter(x['M'] for x in o)),
        '| open',
        len(b),
    )
    print(C.Counter((x[2], x[3], x[4]) for x in b).most_common(20))
    print('not on the list open_joints.txt:', len(new))
    [print('  ', x) for x in new[:40]]
    sys.exit(1 if new and '--accept' not in sys.argv else 0)
