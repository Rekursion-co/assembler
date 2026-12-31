"""The parts of a cell as a workshop sees them: which holes, threads, bores and pockets each made part gets, and which fits. Read by cellsheets.py and cellorder.py.

A cell is drawn as boxes and round bars, with a list of screws and a list of what else holds the parts (design/Motors/src/kit.py). The holes for the screws are not in
the shapes. Here every screw is followed through the parts that it joins. The last part gets the thread, the parts before it a clearance hole, and the first one a round
pocket when the head is sunk. A bearing, shaft or rail beside a bore or a face decides about its fit. Nothing here knows the name of a single part.
"""

import ast, collections as C, csv, math, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np

import cellpattern
import cellsets
import fits

H = pathlib.Path(__file__).resolve().parents[1]
CELLS = cellsets.DRAWN
UNITS = {  # no cells, but made and drawn the same way
    'Linear': 'our own linear unit',  # two cells of the first line stand on it
    'Mill/pallet': 'the pallets of the mill cell',
    'Mill/clip': 'the tool clip of both mills',
    'LongMill/bed': 'the strips and clamps of the long mill',
    'LongMill/head': 'the angle heads of the long mill',
    'Axis/bench': 'the levers, the pen and the socket of the axis cell',
}
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
N = lambda v: f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) > 0.004 else '0'


def literal(file, name):
    """A table of numbers out of another script, without running that script."""
    for q in ast.parse((H / 'src' / file).read_text(encoding='utf-8')).body:
        if isinstance(q, ast.Assign) and any(getattr(t, 'id', '') == name for t in q.targets):
            return ast.literal_eval(q.value)
    raise KeyError(f'{file} has no table {name}')


DRILL = literal('sheets.py', 'DRILL')  # screw: core hole
GRIP = literal('fixings.py', 'GRIP')  # clamping force that the joints of the line count on, thread in aluminium
LEAD = literal('fixings.py', 'LEAD')  # a blind hole is this much deeper than its thread
LENGTHS = literal('fixings.py', 'LENGTHS')  # stocked lengths, ISO 4762
STEEL_NM = literal('release.py', 'TORQUE')  # thread in steel
CLEAR = {2: 2.4, 2.5: 2.9, 3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0, 10: 11.0}  # ISO 273, medium
HEAD = {3: 5.5, 4: 7.0, 5: 8.5, 6: 10.0, 8: 13.0, 10: 16.0}  # ISO 4762
POCKET = {**literal('fixings.py', 'POCKET'), 8: 15.0}
LENGTHS[8] = (12, 16, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100)
LEAD[8] = 2.5
GRIP[8] = 12400.0  # as many N/mm2 of the thread as M3 to M6
SOFT = ('PETG', 'POM', 'PTFE', 'GPO', 'polyurethane')  # a thread in it does not last
DENSITY = {  # g/cm3
    'EN AW-6082': 2.70, 'EN AW-5754': 2.67, 'S275': 7.85, 'C45': 7.85, 'Cf53': 7.85, 'brass': 8.5, 'bronze': 8.8, 'copper': 8.9, 'PETG': 1.27, 'POM-C': 1.41, 'GPO-3': 1.85,
    'plastic with PTFE': 1.6, 'felt': 0.3, 'PTFE': 2.2, 'mineral': 2.3, 'polyurethane': 1.2, 'polycarbonate': 1.2,
    'plywood': 0.65, 'spring steel': 7.9,
}  # fmt: skip
CUT = ('mill', 'bar', 'turn')  # made by taking metal away
WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'eight': 8, 'ten': 10}
NAMED = re.compile(
    r'\bM\d+|\bscrews?\b|\brivets?\b|\banchors?\b|\bstraps?\b|\bbrackets?\b|\bangles?\b|\bhinge\b|\bpins?\b|\bpinned\b|\bkey\b|\bclips?\b|\bclipped\b|\bthread\b|\bband\b'
)
IN_WORDS = ' thread '
PITCH = {'M3': 0.5, 'M4': 0.7, 'M5': 0.8, 'M6': 1.0, 'M8': 1.25, 'M10': 1.5, 'M12': 1.75, 'M16': 2.0}  # ISO 261, coarse


def core(name):
    """Core hole of a thread: its name less the pitch, ISO 965. Pipe threads as in ISO 7 and ASME B1.20.1."""
    if name in ('G1/4', 'NPT 1/4', 'G1/8'):
        return {'G1/4': 11.8, 'NPT 1/4': 11.1, 'G1/8': 8.8}[name]
    M, _, p = name.partition(' x ')
    return float(M[1:]) - (float(p) if p else PITCH[M])


OWN_THREAD = re.compile(r'\bM(\d+) ?x ?([\d.]+)\b(?! *mm)')  # M72 x 1.5: a thread on the part itself


def torque(M, material):
    """Nm. Steel holds the full torque. Everything else gets the clamping force that the joints of the line count on."""
    if re.match(r'[SC]\d', material) and M in STEEL_NM:
        return STEEL_NM[M]
    return round(0.2 * GRIP[M] * M / 1000, 1) if M in GRIP else None


class Shape:
    def __init__(s, r):
        s.lo = np.array([float(r[k]) for k in ('x0', 'y0', 'z0')])
        s.hi = np.array([float(r[k]) for k in ('x1', 'y1', 'z1')])
        s.rod = r['shape'] == 'rod'
        s.r, s.inner, s.k = float(r['r'] or 0), float(r['inner'] or 0), None
        s.row = None  # the pattern that it belongs to
        s.c = (s.lo + s.hi) / 2
        L = s.hi - s.lo
        s.lean = (
            s.rod and int(np.sum(np.abs(L) > 0.01)) > 1
        )  # a round bar or hole that is not along x, y or z. Its k stays None
        if s.rod:
            s.long = float(np.linalg.norm(L))
            s.d = L / s.long
            if not s.lean:  # some are written from the far end to the near one
                s.k = int(np.argmax(np.abs(L)))
                s.lo, s.hi = np.minimum(s.lo, s.hi), np.maximum(s.lo, s.hi)
        e = s.r * np.sqrt(np.maximum(0, 1 - s.d**2)) if s.rod else np.zeros(3)
        s.min, s.max = np.minimum(s.lo, s.hi) - e, np.maximum(s.lo, s.hi) + e
        s.size = s.max - s.min

    def has(s, P, tight=0.0):
        """Which points lie in it. tight > 0: only those that lie deeper inside."""
        if not s.rod:
            return np.all((P > s.lo + tight) & (P < s.hi - tight), axis=1)
        if s.lean:
            t = (P - s.lo) @ s.d
            d = np.linalg.norm(P - s.lo - t[:, None] * s.d, axis=1)
            return (t > tight) & (t < s.long - tight) & (d < s.r - tight) & (d > (s.inner + tight if s.inner else -1))
        i, j = [q for q in range(3) if q != s.k]
        d = np.hypot(P[:, i] - s.c[i], P[:, j] - s.c[j])
        t = P[:, s.k]
        inside = (t > s.lo[s.k] + tight) & (t < s.hi[s.k] - tight) & (d < s.r - tight)
        return inside & (d > s.inner + tight) if s.inner else inside

    def cross(s, p, k):
        """Where a line along axis k through p runs in it."""
        o = [q for q in range(3) if q != k]
        if s.lean:  # fine steps are enough, no screw of the cells depends on it
            t = np.arange(s.min[k], s.max[k] + 0.02, 0.02)
            P = np.tile(np.asarray(p, float), (len(t), 1))
            P[:, k] = t
            on = np.diff(np.concatenate([[0], s.has(P).astype(int), [0]]))
            return [(t[a], t[b - 1]) for a, b in zip(np.nonzero(on > 0)[0], np.nonzero(on < 0)[0]) if b - a > 1]
        if not s.rod or s.k == k:
            if s.rod:
                d = math.dist([p[q] for q in o], [s.c[q] for q in o])
                ok = d < s.r and (not s.inner or d > s.inner)
            else:
                ok = all(s.lo[q] < p[q] < s.hi[q] for q in o)
            return [(s.lo[k], s.hi[k])] if ok else []
        m = next(q for q in o if q != s.k)
        if not s.lo[s.k] < p[s.k] < s.hi[s.k] or abs(p[m] - s.c[m]) >= s.r:
            return []
        h = math.sqrt(s.r**2 - (p[m] - s.c[m]) ** 2)
        if s.inner > abs(p[m] - s.c[m]):
            g = math.sqrt(s.inner**2 - (p[m] - s.c[m]) ** 2)
            return [(s.c[k] - h, s.c[k] - g), (s.c[k] + g, s.c[k] + h)]
        return [(s.c[k] - h, s.c[k] + h)]


class Part:
    def __init__(s, r):
        s.no, s.name, s.group, s.make, s.material, s.note = int(r['no']), *(
            r[k] for k in ('name', 'group', 'make', 'material', 'note')
        )
        s.listed_kg, s.usd = float(r['kg'] or 0), r['usd']
        s.add, s.cut, s.bought = [], [], r['make'] == 'buy'
        s.holes, s.bores, s.pins, s.pockets, s.seats, s.leans = [], [], [], [], [], []
        s.patterns, s.details, s.pieces = [], [], None  # pieces: how many the workshop makes, if not one of each
        s.drawn = s.bought and 'to our drawing' in s.note  # the maker needs a sheet
        s.grade = s.stock = ''  # better words for what it is made from

    def close(s):
        s.lo = np.min([q.min for q in s.add], axis=0)
        s.hi = np.max([q.max for q in s.add], axis=0)
        s.size = s.hi - s.lo
        s.org = (
            s.lo.copy()
        )  # corner that the sheets measure from. cellsheets.py moves it where a cut takes the corner away

    def has(s, P, tight=0.0):
        P = np.atleast_2d(np.asarray(P, float))
        out = np.zeros(len(P), bool)
        near = np.all((P > s.lo + tight) & (P < s.hi - tight), axis=1)
        if near.any():
            Q = P[near]
            a = np.zeros(len(Q), bool)
            for q in s.add:
                a |= q.has(Q, tight)
            for q in s.cut:
                a &= ~q.has(Q, -tight)
            out[near] = a
        return out

    def spans(s, p, k):
        """Pieces of the line along axis k through p that lie in the metal, joined where two shapes touch."""
        if any(not s.lo[q] <= p[q] <= s.hi[q] for q in range(3) if q != k):
            return []
        A = [v for q in s.add for v in q.cross(p, k)]
        B = [v for q in s.cut for v in q.cross(p, k)]
        z = sorted({v for q in A + B for v in q})
        out = []
        for a, b in zip(z, z[1:]):
            m = (a + b) / 2
            if b - a > 1e-6 and any(u < m < v for u, v in A) and not any(u < m < v for u, v in B):
                if out and a - out[-1][1] < 1e-6:
                    out[-1][1] = b
                else:
                    out.append([a, b])
        return out


class Hole:
    """One step of a hole. a, b: from and to along the axis in the world, w: +1 or -1, the way of the screw."""

    def __init__(s, kind, part, k, w, c, a, b, d, M=0, screw=None, through=False, thread=0.0, other=''):
        s.kind, s.part, s.k, s.w, s.c, s.a, s.b, s.d = kind, part, k, w, np.array(c, float), min(a, b), max(a, b), d
        s.M, s.screw, s.through, s.thread, s.other = M, screw, through, thread, other
        s.fit, s.near = '', ''


class Screw:
    def __init__(s, i, r):
        s.i, s.M, s.size, s.long, s.sink = i, float(r['size'][1:]), r['size'], float(r['long']), float(r['sink'])
        s.M = int(s.M) if s.M == int(s.M) else s.M
        s.at = np.array([float(r[k]) for k in 'xyz'])
        way = [int(float(v)) for v in r['way'].split()]
        s.k = next(q for q in range(3) if way[q])
        s.w = way[s.k]
        s.names = r['parts'].split(' + ')
        s.text = f"{s.size}x{s.long:g}"
        s.nm = None  # torque that this joint asks for, if it is not the usual one

    def to(s, t):
        """Place on the axis, t mm behind the point where the head sits before it is sunk."""
        p = s.at.copy()
        p[s.k] += s.w * t
        return p


class Cell:
    def __init__(s, name):
        s.name, d = name, f'{name}/data'
        s.parts = [Part(r) for r in rd(f'{d}/parts.csv')]
        s.order = cellpattern.take(s)
        s.by = {p.name: p for p in s.parts}
        ours = lambda names: all(n in s.by for n in names)
        for r in rd(f'{d}/shapes.csv'):
            if r['name'] in s.by:
                (s.by[r['name']].add if r['what'] == 'add' else s.by[r['name']].cut).append(Shape(r))
        [p.close() for p in s.parts]
        s.screws = [Screw(i, r) for i, r in enumerate(rd(f'{d}/screws.csv'), 1) if ours(r['parts'].split(' + '))]
        s.held = [r for r in rd(f'{d}/held.csv') if r['part'] in s.by]
        s.around = [tuple(float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1')) for r in cellpattern.some(f'{d}/around.csv')]  # fmt: skip
        s.patterns, s.limits = cellpattern.patterns(name), cellpattern.limits(name)
        for r in cellpattern.some(f'{d}/details.csv'):
            s.by[r['part']].details.append(r)
        s.points = []
        s.facts = rd('inputs/cell_bought.csv')
        s.ties = C.defaultdict(list)
        for r in s.held:
            s.ties[r['part']].append((r['by'], r['how'], True))
            s.ties[r['by']].append((r['part'], r['how'], False))
        s.follow()
        cellpattern.pull(s)
        s.bored()
        s.pocketed()
        s.railed()

    def point(s, kind, parts, what, do, weight, count=1):
        s.points.append(dict(kind=kind, parts=parts, what=what, do=do, weight=weight, count=count))

    def fact(s, p):
        return next((r for r in s.facts if p.bought and p.material.startswith(r['item'])), None)

    # ---------------------------------------------------------------- the screws

    def follow(s):
        for q in s.screws:
            P = [s.by[n] for n in q.names]
            tip = q.sink + q.long
            q.spans, whole, tubed = [], [], []
            for p in P:
                L = [sorted(((a - q.at[q.k]) * q.w, (b - q.at[q.k]) * q.w)) for a, b in p.spans(q.at, q.k)]
                whole.append((min(L)[0], max(L)[1]) if L else None)  # a plug lies inside the tube before it
                tubed.append(next((j for j, v in enumerate(whole[:-1]) if L and v and P[j].make == 'bar' and v[0] < whole[-1][0] - 0.3 and whole[-1][1] < v[1] - 0.3), None))  # fmt: skip
                q.spans.append([v for v in sorted(L) if v[1] > 0.05 and v[0] < tip - 0.05])
            if len(P) == 1:  # it closes a slit: the head on one side of it, the thread on the other
                P, q.spans = P * 2, [q.spans[0][:1], q.spans[0][1:]]
            q.bite = q.head = q.gap = None
            if not q.spans[0]:
                s.point('screw beside its part', [P[0].name], f'{q.text} does not meet it', 'Move the screw', 1)
                continue
            first = q.spans[0][0]
            q.head = first[0]  # 0: the head stands on the part
            under = first[1]
            for a, b in sorted(v for j, L in enumerate(q.spans[:-1]) if j == 0 or tubed[j] == 0 for v in L):
                under = max(under, b) if a < under + 0.3 else under
            q.under = under - q.sink
            on = lambda t: q.at[q.k] + q.w * t
            for i, (p, L) in enumerate(zip(P, q.spans)):
                last = i == len(P) - 1
                if not last:
                    if i == 0 and q.sink > 0.01:
                        s.hole(
                            'head', p, q, on(first[0]), on(min(q.sink, first[1]) if 0 in tubed else q.sink), POCKET[q.M]
                        )
                    elif tubed[i] == 0 and L and L[0][0] < q.sink - 0.01:
                        s.hole('head', p, q, on(L[0][0]), on(q.sink), POCKET[q.M])
                    for a, b in L:
                        a = max(a, q.sink) if i == 0 or tubed[i] == 0 else a
                        if b > a + 0.01:
                            s.hole('clear', p, q, on(a), on(b), CLEAR[q.M], through=True)
                elif L:
                    a, b = L[0]
                    q.bite, q.free = min(tip, b) - a, b - tip
                    need = min(tip, b) - a + 1.0
                    deep = need + LEAD[q.M]
                    through = deep > b - a - 1.0
                    if p.bought:
                        s.hole('thread', p, q, on(a), on(min(tip, b)), DRILL[q.M], thread=q.bite)
                    elif through:
                        s.hole('thread', p, q, on(a), on(b), DRILL[q.M], through=True, thread=b - a)
                    else:
                        s.hole('thread', p, q, on(a), on(a + deep), DRILL[q.M], thread=need)
                    prev = q.spans[i - 1]
                    if any(t is not None for t in tubed):
                        prev = [max((v for M in q.spans[:i] for v in M if v[1] < a + 0.3), key=lambda v: v[1])]
                    q.gap = a - prev[-1][1] if prev and len(q.names) > 1 else None

    def hole(s, kind, p, q, a, b, d, **k):
        h = Hole(kind, p, q.k, q.w, q.at, a, b, d, q.M, q, **k)
        h.other = ' and '.join(n for n in q.names if n != p.name)
        p.holes.append(h)

    # ---------------------------------------------------------------- bores, shafts and their fits

    def touch(s, p, k, c, r, lo, hi):
        """From and to where a round face of radius r has metal on its outside, and the share of the turn that has it."""
        ends = {v for q in p.add + p.cut for v in (q.min[k], q.max[k])}
        # a pin across a ring only meets metal between the inner and the outer face of the ring
        ends |= {
            q.c[k] + v for q in p.add if q.rod and q.inner and q.k != k and not q.lean for v in (-q.inner, q.inner)
        }
        z = sorted({v for v in ends if lo < v < hi} | {lo, hi})
        out = []
        i, j = [q for q in range(3) if q != k]
        g = np.radians(np.arange(0, 360, 10) + 3)
        for a, b in zip(z, z[1:]):
            if b - a < 0.02:
                continue
            P = np.zeros((len(g), 3))
            P[:, i], P[:, j], P[:, k] = c[i] + (r + 0.08) * np.cos(g), c[j] + (r + 0.08) * np.sin(g), (a + b) / 2
            f = p.has(P).mean()
            if f > 0.02:
                if out and a - out[-1][1] < 0.02 and abs(f - out[-1][2]) < 0.01:
                    out[-1][1] = b
                else:
                    out.append([a, b, f])
        return out

    def mates(s, p, k, c, a, b):
        """Round shapes of other parts on the same axis: (part, outer radius, inner radius, from, to)."""
        out = []
        o = [q for q in range(3) if q != k]
        for m in s.parts:
            if m is p or any(m.lo[q] > c[q] + 0.1 or m.hi[q] < c[q] - 0.1 for q in o) or m.lo[k] > b or m.hi[k] < a:
                continue
            for q in m.add:
                if q.rod and q.k == k and all(abs(q.c[v] - c[v]) < 0.06 for v in o):
                    u, v = max(a, q.lo[k]), min(b, q.hi[k])
                    if v - u > 0.4:
                        bore = [e.r for e in m.cut if e.rod and e.k == k and all(abs(e.c[w] - c[w]) < 0.06 for w in o)]
                        out.append((m, q.r, q.inner or max([e for e in bore if e < q.r] or [0.0]), u, v))
            for e in m.cut:  # a bore in a plate: everything outside of it is metal
                if e.rod and e.k == k and all(abs(e.c[v] - c[v]) < 0.06 for v in o):
                    u, v = max(a, e.lo[k], m.lo[k]), min(b, e.hi[k], m.hi[k])
                    if v - u > 0.4 and not any(w[0] is m and w[2] == e.r for w in out):
                        out.append((m, math.inf, e.r, u, v))
        return out

    def how(s, a, b):
        return ', '.join(t for n, t, _ in s.ties[a] if n == b)

    def fit(s, p, k, c, r, a, b, hollow):
        """(nominal diameter, fit or nothing, what sits there)"""
        best = None
        for m, ro, ri, u, v in s.mates(p, k, c, a, b):
            gap = r - ro if hollow else (ri - r if ri else math.inf)
            # a bearing decides on its bore, even if a longer spacer sits beside it
            rank = round(gap, 2), 'bearing' not in m.material, -(v - u)
            if -0.06 < gap < 2.0 and (best is None or rank < best[0]):
                best = rank, m, ro if hollow else ri
        if best is None:
            for m, *_ in s.mates(p, k, c, a, b):
                if hollow and m.bought and any({p.name, m.name} <= set(q.names) for q in s.screws):
                    return 2 * r, ' +0.1/0', f'the collar of {m.name} goes in'
            return 2 * r, '', ''
        (gap, *_), m, ro = best
        if hollow and 'rivet' in m.material:  # it swells when it is set, the makers want 0.1 mm of air
            return 2 * r, ' +0.1/0', m.name
        how = s.how(p.name, m.name)
        own = re.search(r'\bthread ((?:M\d+(?: x [\d.]+)?|G\d/\d|NPT \d/\d))', how)
        if own and gap < 1.2:
            return 2 * r, IN_WORDS + own[1], m.name
        if hollow and 'retaining ring' in m.material:  # DIN 472: H12 for the groove, the ring springs into it
            return 2 * r, ' +0.2/0', f'groove for {m.name}'
        if gap > 0.06:
            # a small play is lost if both sizes may be wrong by the general tolerance
            limit = '' if gap > 0.3 else ' +0.1/0' if hollow else ' 0/-0.1'
            return 2 * r, limit, f'free for {m.name}, {N(2 * gap)} play'
        # one of the two is drawn a little smaller so that they do not collide. Both are named after the round size
        d = next((v for v in (2 * r, 2 * ro) if abs(v - round(v)) < 0.011), 2 * r)
        if not hollow:
            code = 'h6'  # all shafts are h6, the bore decides how tight it gets
        elif 'bearing' in m.material and re.search(r'bearing 7|P5|P4|hybrid', m.material):
            code = 'H6'
        elif re.search(r'press', how):
            code = 'N7'
        elif re.search(r'turn|slide|runs', how):
            code = 'G7'
        else:
            code = 'H7'
        if re.search(r'cast|weld|\bits cone\b', how):  # a cone is drawn in steps, and nobody makes the steps
            code = ''
        return d, code if d <= 180 else '', m.name

    def bored(s):
        for p in s.parts:
            if p.bought:
                continue
            seen = set()
            for q in p.cut:
                if q.row:
                    continue
                if q.lean:
                    s.leaning(p, q)
                elif q.rod:
                    s.round(p, q.k, q.c, q.r, q.lo[q.k], q.hi[q.k], True, seen)
            for q in p.add:
                if q.rod and not q.lean:
                    s.round(p, q.k, q.c, q.r, q.lo[q.k], q.hi[q.k], False, seen)
                    if q.inner:
                        s.round(p, q.k, q.c, q.inner, q.lo[q.k], q.hi[q.k], True, seen)

    def leaning(s, p, q):
        """A bore that leans: what sits in it gives it its size."""
        best = None
        for m in s.parts:
            for e in m.add if m is not p else ():
                if (
                    e.lean
                    and abs(e.d @ q.d) > 0.99999
                    and np.linalg.norm(np.cross(e.c - q.lo, q.d)) < 0.06
                    and e.max[2] > q.min[2]
                    and e.min[2] < q.max[2]
                ):
                    gap = round(q.r - e.r, 2)
                    if -0.06 < gap < 2.0 and (best is None or gap < best[0]):
                        best = gap, m, e.r
        d, fit, near = 2 * q.r, '', best[1].name if best else ''
        if best and best[0] <= 0.06:
            d, fit = next((v for v in (2 * q.r, 2 * best[2]) if abs(v - round(v)) < 0.011), d), 'H7'
        p.leans.append(dict(q=q, name=d, fit=fit, near=near))

    def round(s, p, k, c, r, a, b, hollow, seen):
        lo, hi = max(a, p.lo[k]), min(b, p.hi[k])
        if hi - lo < 0.02:
            return
        if hollow:
            for u, v, f in s.touch(p, k, c, r, lo, hi):
                key = (k, *np.round(c, 2)[[q for q in range(3) if q != k]], round(r, 2), round(u, 2), round(v, 2))
                if key in seen:
                    continue
                seen.add(key)
                h = Hole('bore', p, k, 1, c, u, v, 2 * r, through=u < p.lo[k] + 0.02 and v > p.hi[k] - 0.02)
                d, h.fit, h.near = s.fit(p, k, c, r, u, v, True)
                h.open, h.name = f < 0.97, d
                p.bores.append(h)
        else:
            h = Hole('pin', p, k, 1, c, lo, hi, 2 * r)
            d, h.fit, h.near = s.fit(p, k, c, r, lo, hi, False)
            h.open, h.name = False, d
            p.pins.append(h)

    # ---------------------------------------------------------------- pockets and slots

    def pocketed(s):
        for p in s.parts:
            if p.bought:
                continue
            for q in p.cut:
                if q.rod or q.row:
                    continue
                lo, hi = np.maximum(q.lo, p.lo), np.minimum(q.hi, p.hi)
                if np.any(hi - lo < 0.02):
                    continue
                walls = {}
                for k in range(3):
                    i, j = [v for v in range(3) if v != k]
                    U, V = np.meshgrid(*(np.linspace(lo[v] + 0.1, hi[v] - 0.1, 13) for v in (i, j)))
                    for w, x in ((-1, lo[k] - 0.15), (1, hi[k] + 0.15)):
                        P = np.zeros((U.size, 3))
                        P[:, i], P[:, j], P[:, k] = U.ravel(), V.ravel(), x
                        walls[k, w] = float(p.has(P).mean())
                open_ = [('-+'[w > 0]) + 'xyz'[k] for (k, w), f in walls.items() if f < 0.02]
                p.pockets.append(
                    {'lo': lo, 'hi': hi, 'wall': walls, 'radius': None, 'from': open_, 'play': s.play(p, lo, hi, walls)}
                )

    def play(s, p, lo, hi, walls):
        """What sits in a pocket or slot between two walls: [axis, width, limit, part, play, from, to]. The least play for each axis."""
        best = {}
        if p.make == 'cast':
            return []
        for m in s.parts:
            if m is p or m.make == 'cast' or np.any((m.hi < lo + 0.1) | (m.lo > hi - 0.1)):
                continue
            E = [e for e in m.add if np.all((e.max > lo + 0.1) & (e.min < hi - 0.1))]
            if not E:
                continue
            a, b = np.min([e.min for e in E], 0), np.max([e.max for e in E], 0)
            for k in range(3):
                free = float(hi[k] - lo[k] - b[k] + a[k])
                if a[k] < lo[k] - 0.06 or b[k] > hi[k] + 0.06 or free > 0.62 or min(walls[k, -1], walls[k, 1]) < 0.3:
                    continue
                if k in best and best[k][4] <= free:
                    continue
                best[k] = [
                    k,
                    float(hi[k] - lo[k]),
                    ' +0.1/0' if free > 0.06 else ' +0.05/0',
                    m.name,
                    max(0.0, free),
                    float(a[k]),
                    float(b[k]),
                ]
                pin = next(
                    (
                        h
                        for h in m.pins
                        if h.k != k and not h.fit and len(E) == 1 and E[0].rod and abs(h.d - 2 * E[0].r) < 0.01
                    ),
                    None,
                )
                if pin and free > 0.06:
                    pin.fit, pin.near = ' 0/-0.1', f'runs in {p.name}, {N(free)} play'
        return [best[k] for k in sorted(best)]

    # ---------------------------------------------------------------- faces that carry rails and blocks

    def railed(s):
        """Faces of made parts that a rail or a block lies on: [part, axis across, height, side, rail part, axis along]."""
        for m in s.parts:
            if not m.bought or not re.match(r'(rail|block) ', m.material):
                continue
            for q in s.screws:
                if m.name not in q.names:
                    continue
                other = [s.by[n] for n in q.names if n != m.name and not s.by[n].bought]
                for p in other:
                    face = None
                    if abs(m.lo[q.k] - p.hi[q.k]) < 0.05:
                        face = p.hi[q.k], 1
                    elif abs(m.hi[q.k] - p.lo[q.k]) < 0.05:
                        face = p.lo[q.k], -1
                    else:  # a step or a pocket in the part
                        for x, w in ((m.lo[q.k], 1), (m.hi[q.k], -1)):
                            t = q.at.copy()
                            o = [v for v in range(3) if v != q.k]
                            t[o] = np.clip(q.at[o] + 4.0, m.lo[o] + 0.5, m.hi[o] - 0.5)
                            t[q.k] = x - w * 0.2
                            if p.has(t)[0]:
                                face = x, w
                    if face and not any(e[0] is m and e[1] == q.k for e in p.seats):
                        L = m.size.copy()
                        L[q.k] = 0
                        p.seats.append((m, q.k, *face, int(np.argmax(L))))


def slides(cell):
    """Made parts that slide on pins in their own slots: how far they go, and what lies beside their way. Boxes only."""
    out = []
    for r in cell.held:
        p = cell.by[r['part']]
        if p.bought or not re.search(r'\bslides?\b', r['how']):
            continue
        way = []
        for q in p.pockets:
            for k, *_ in q['play']:
                for m in cell.parts:
                    if m is p or len(m.add) == 0 or not m.add[0].rod or m.add[0].lean or m.add[0].k == k:
                        continue
                    e, a = m.add[0], 3 - k - m.add[0].k
                    if np.all((e.max > q['lo'] + 0.1) & (e.min < q['hi'] - 0.1)) and q['hi'][a] - q['lo'][a] > 1.2 * (
                        q['hi'][k] - q['lo'][k]
                    ):
                        way.append((a, float(e.min[a] - q['lo'][a]), float(q['hi'][a] - e.max[a]), k, e.k, m))
        if not way:
            continue
        a, k, n = way[0][0], way[0][3], way[0][4]  # along its way, across it, through the plate
        up, down = min(w[1] for w in way), min(w[2] for w in way)
        with_it, todo = {p.name}, [p.name]  # what is screwed or fixed to it goes with it
        while todo:
            x = todo.pop()
            for o in [m for q in cell.screws if x in q.names for m in q.names] + [
                b for b, h, _ in cell.ties[x] if not re.search(r'\bslides?\b|hangs', h)
            ]:
                if o in cell.by and o not in with_it:
                    with_it.add(o)
                    todo.append(o)
        near = []
        for t, end in ((0.0, 'as drawn'), (up if up > down else -down, 'at the other end')):
            for m in cell.parts:
                if m.name in with_it or m.bought or any(m is w[5] for w in way):
                    continue
                gaps = []
                for e in p.add:
                    for f in m.add:
                        lo, hi = e.min.copy(), e.max.copy()
                        lo[a], hi[a] = lo[a] + t, hi[a] + t
                        g = np.maximum(lo - f.max, f.min - hi)
                        if 0 <= g[n] <= 3.5 and g[k] < -0.5:
                            gaps.append((float(g[a]), float(g[n]), float(min(hi[k], f.max[k]) - max(lo[k], f.min[k]))))
                if not gaps:
                    continue
                over = [g for g in gaps if g[0] < -0.5]
                near.append(
                    dict(
                        part=m.name,
                        end=end,
                        free=min(g[0] for g in gaps),
                        apart=min(g[1] for g in over or gaps),
                        laps=max((g[2] for g in over), default=0.0),
                    )
                )
        out.append(
            dict(part=p, along=a, across=k, through=n, up=up, down=down, pins=[w[5].name for w in way], near=near)
        )
    return out


def mouths(cell):
    """Bought parts that something is put into: play on two sides. The key of a lock, for instance."""
    out = []
    for m in cell.parts:
        if not m.bought or re.match(r'(rail|block|worm)', m.material):
            continue
        for q in m.cut:
            if q.rod:
                continue
            for p in cell.parts:
                if (
                    p is m
                    or re.search('runs|slides|belt|cast|clip', cell.how(p.name, m.name) + cell.how(m.name, p.name))
                    or cell.how(p.name, m.name)
                    or cell.how(m.name, p.name)
                ):
                    continue
                E = [e for e in p.add if np.all((e.max > q.lo + 0.1) & (e.min < q.hi - 0.1))]
                for e in E:
                    g = [(float(e.min[k] - q.lo[k]), float(q.hi[k] - e.max[k])) for k in range(3)]
                    K = [k for k in range(3) if min(g[k]) > 0.02 and sum(g[k]) < 2.0]
                    if len(K) == 2:
                        out.append((p, m, [(k, *g[k]) for k in K]))
    return out


if __name__ == '__main__':
    for n in CELLS:
        c = Cell(n)
        made = [p for p in c.parts if not p.bought]
        print(
            n,
            len(made), 'made', sum(len(p.holes) for p in made), 'holes', sum(len(p.bores) for p in made), 'bores',
            C.Counter(h.fit for p in made for h in p.bores + p.pins), sum(len(p.pockets) for p in made), 'pockets',
            sum(len(p.seats) for p in made), 'seats', c.points,
        )  # fmt: skip
