"""Milling programs for every made block with holes: one file for each part and side, written from the hole tables. Writes Programs/.

    python -B programs.py            write all programs, read them back, compare
    python -B programs.py --check    only read back and compare

The reader is a small interpreter of its own. It turns each program back into holes in machine coordinates and compares them with holes.csv, which solids.sh has
compared with the 3D solids. Not covered: outlines of stepped brackets, turning, where the clamps sit. Speeds are common values for drilling 6082, to be tuned on the mill.

A part whose holes lie further apart than the table travels gets several set-ups. Every later one has its zero in a hole that is already there.
Holes in the end of a bar that would stand higher than STAND are not milled: by_hand.csv lists them, with a drill jig for each pattern (Programs/Jigs).
"""

import csv, math, re, sys, json, collections as C, pathlib, shutil
import turnedends

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Programs'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
PITCH = {2: 0.4, 2.5: 0.45, 3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 7: 1.0, 8: 1.25, 10: 1.5}
# drill up to dia, flute of a normal and a long drill, whole length of a normal, long and extra long drill (DIN 338, DIN 340, DIN 1869)
FLUTE = [
    (1.7, 20, 45, 43, 70, 115),
    (2.1, 24, 56, 49, 85, 125),
    (2.6, 30, 62, 57, 95, 140),
    (3.0, 33, 66, 61, 100, 150),
    (3.4, 36, 73, 70, 112, 165),
    (4.0, 43, 78, 75, 119, 175),
    (4.5, 47, 82, 80, 126, 185),
    (5.0, 52, 87, 86, 132, 195),
    (6.0, 57, 91, 93, 139, 205),
    (6.7, 63, 97, 101, 148, 215),
    (8.0, 75, 109, 117, 165, 240),
    (9.0, 81, 115, 125, 175, 250),
    (10.0, 87, 121, 133, 184, 265),
    (13.2, 101, 134, 151, 205, 295),
]
XLONG = {
    2.6: (180, 225),
    3.0: (190, 240),
    3.4: (210, 265),
    4.0: (220, 280),
    4.5: (235, 295),
    5.0: (245, 315),
    6.0: (260, 330),
    6.7: (275, 350),
}  # DIN 1869 rows 2 and 3, whole length
TRAVEL = (980.0, 480.0)  # the table of the first mill travels 1000 x 500 mm, less 20 to find the zero
STAND = 400.0  # assumed: 650 mm from table to spindle nose, less 80 for board and clamps and 170 for chuck and drill. Measure it on the mill that is bought
JIG = 20.0  # thickness of a drill jig
JIG_FROM = 100.0  # a jig that is wider both ways only gets the corner beside its holes: the rest of the plate would guide nothing
JIG_EDGE, JIG_LEAST = 15.0, 60.0  # metal beyond the last hole, and enough length on an edge to lay it flush
SLIM = 8.2  # radius of an ER11M nut on a straight extension 200 mm long, for holes beside a tall part
GRIP, NUT, CHUCK, NOSE = (
    25.0,
    15.0,
    200.0,
    50.0,
)  # mm of drill inside the chuck, radius of the chuck nut, longest slim chuck, radius of the spindle nose
METAL = {
    'EN AW': (60, 0.02, 600),
    'alumi': (60, 0.02, 600),
    'S275J': (25, 0.015, 250),
    'C45 g': (20, 0.012, 250),
    'CW004': (45, 0.015, 400),
    'POM-C': (60, 0.025, 600),
    'G10/F': (40, 0.012, 400),
    'polyc': (30, 0.02, 400),
    'EN 1.': (12, 0.01, 200),
}  # drilling m/min, feed per mm of diameter, tapping rpm
SOFT = ('NBR', 'boros', 'scoring')  # punched, cut with water or bought with their holes
# direction of X, Y on the table for each side the tool comes from: (axis, tool direction) -> two machine directions. X, Y and up are right-handed
VIEW = {
    ('z', -1): ((0, 1), (1, 1)),
    ('z', 1): ((0, 1), (1, -1)),
    ('y', -1): ((0, 1), (2, -1)),
    ('y', 1): ((0, 1), (2, 1)),
    ('x', -1): ((1, 1), (2, 1)),
    ('x', 1): ((1, 1), (2, -1)),
}
f = lambda v: f'{v:.3f}'.rstrip('0').rstrip('.') if abs(v) > 5e-4 else '0'
BORE = 13.2  # wider holes are milled in a spiral, not drilled
BY_HAND = 4.0  # minutes for a hole with the angle drill and the fitted part as a jig. Assumed


def after_weld(h, b, lo, hi, grade):
    """How a hole of a welded part is made. No hole is made before the welding, because the seams pull the pieces out of place. First choice is the mill from the side of the
    drawing, then from the other side where the hole goes right through its piece, last the hand drill with the fitted part as a jig. Returns 'mill' or 'hand' and the hole.
    """
    k = 'xyz'.index(h['axis'])
    d = 1 if float(h['into']) > 0 else -1

    def free(q, s):
        return not any('NO REACH' in v for v in side([q], lo, hi, (q['axis'], s), Tools(), '', b, grade)[2])

    if h['kind'] in ('spigot', 'stud') or free(h, d):
        return 'mill', h
    p = [float(h[c]) for c in 'xyz']
    end = p[k] + d * float(h['depth'])
    out = any(
        abs(q['centre'][k] + d * q['size'][k] / 2 - end) < 0.05
        and all(abs(p[i] - q['centre'][i]) < q['size'][i] / 2 for i in range(3) if i != k)
        for q in b
    )
    if out and h['style'] not in ('counterbore', 'countersunk') and float(h['thread'] or 0) in (0, float(h['depth'])):
        q = dict(h, into=str(-d), **{h['axis']: str(round(end, 3))})
        if free(q, -d):
            return 'mill', q
    return 'hand', h


def items(whole=False):
    """Every drawing with holes: folder, row of the part list, box in machine coordinates, holes. A welded part comes as a whole, because all its holes are made after the
    welding. Its holes that no machine can reach come once more under the name 'by hand'."""
    welded = (
        {(x['machine'], x['part']) for x in rd(H / 'data/welds.csv')}
        if not whole and (H / 'data/welds.csv').exists()
        else set()
    )
    src = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))
    light = {
        r['no'] for r in rd(H / 'Frame/light.csv')
    }  # tubes and ribbed sheets: sawn, welded and drilled from Frame/light_drawings.pdf
    for d in sorted((H / 'Machines').iterdir()) + [H / 'Frame']:
        by = C.defaultdict(list)
        [by[h['item']].append(h) for h in rd(d / 'holes.csv')]
        bod = {p['id']: p for p in src[d.name]['parts']} if d.name in src else frame_bodies()
        for r in rd(d / 'parts.csv'):
            if r['make'] != 'MAKE' or r['no'] not in by or d.name == 'Frame' and r['no'] in light:
                continue
            b = [bod[i] for i in r['ids'].split()]
            lo = [min(p['centre'][k] - p['size'][k] / 2 for p in b) for k in range(3)]
            hi = [max(p['centre'][k] + p['size'][k] / 2 for p in b) for k in range(3)]
            if (d.name, r['no']) not in welded:
                yield d.name, r, lo, hi, by[r['no']], b
                continue
            ways = [after_weld(h, b, lo, hi, r['grade']) for h in by[r['no']]]
            for way, name in (('mill', ', after welding'), ('hand', ', after welding by hand')):
                hs = [h for w, h in ways if w == way]
                if hs:
                    yield d.name, dict(r, name=r['name'] + name), lo, hi, hs, b


def frame_bodies():
    import frame

    return {str(p['id']): p for p in frame.source()[0]['parts']}


class Tools:
    def __init__(s):
        s.t = {}

    def __call__(s, kind, dia, reach=0):
        k = (kind, round(dia, 3), reach)
        return s.t.setdefault(k, len(s.t) + 1)


def reach_of(d, deep, need, nose=0.0):
    """Shortest drill whose flute covers the hole it makes and whose free length covers everything down to its bottom. nose: from the tip to what the spindle nose must stay above."""
    q = next(q for q in FLUTE if d <= q[0])
    for name, flute, whole in (
        ('normal', q[1], q[3]),
        ('long', q[2], q[4]),
        ('extra long', q[5] - 60, q[5]),
        *(('extra long ' + str(w), w - 60, w) for w in XLONG.get(q[0], ())),
    ):
        if deep <= flute and need <= whole - GRIP and nose <= whole - GRIP + CHUCK - 3:
            return name
    return 'too deep'


def flat_xy(p, key, lo, hi):
    """Place of a point on the table: the longer side of the block lies along X."""
    (a, sa), (b, sb) = VIEW[key]
    W, D = hi[a] - lo[a], hi[b] - lo[b]
    u = p[a] - lo[a] if sa > 0 else hi[a] - p[a]
    v = p[b] - lo[b] if sb > 0 else hi[b] - p[b]
    return (v, W - u) if D > W else (u, v)


def setups(hs, key, lo, hi):
    """The holes of one side in groups that the table can reach: (holes, zero). zero is None for the corner of the block, or (x, y, 1 or -1 when the part is turned by 180 degrees, drill)
    for a hole made in an earlier set-up. None when the part is too wide for the mill even when it is turned."""
    TX, TY = TRAVEL
    Q = [(*flat_xy([float(h[c]) for c in 'xyz'], key, lo, hi), h) for h in hs]
    V = [q[1] for q in Q]
    if max(V) - min(V) > 2 * TY - 40:
        return None
    mid = (max(V) + min(V)) / 2 if max(V) - min(V) > TY else max(V)
    out, done = [], []
    for R, rot in (([q for q in Q if q[1] <= mid], 1), ([q for q in Q if q[1] > mid], -1)):
        while R:
            if not done:
                x0, zero = min(q[0] for q in R), None
                take = [q for q in R if q[0] <= x0 + TX]
            else:
                best = None
                for r in done:
                    h = r[2]
                    if h['kind'] not in ('tapped', 'clearance') or float(h['dia']) > 13 or float(h['depth']) < 5:
                        continue  # the shank of its drill has to stand in it
                    x0 = min(r[0], min(q[0] for q in R))
                    if r[0] > x0 + TX:
                        x0 = r[0] - TX
                    t = [q for q in R if x0 <= q[0] <= x0 + TX and abs(q[1] - r[1]) <= TY]
                    c = (len(t), -min((math.dist(q[:2], r[:2]) for q in t), default=0.0))
                    if t and (best is None or c > best[0]):
                        best = c, r, t
                if not best:
                    return None
                _, r, take = best
                zero = (r[0], r[1], rot, float(r[2]['dia']))
            out.append(([q[2] for q in take], zero))
            done += take
            R = [q for q in R if not any(q is t for t in take)]
    return out


def under_metal(hs, bod):
    """Holes that start on a face inside the block. Behind a wider hole on the same line they are drilled after it, plain ones come from the free side.
    A countersink inside a pocket is left for the bench. The rest is reported by side() as out of reach."""
    out, bench = [], []
    line = lambda h: (h['axis'], *(round(float(h[c]), 2) for c in 'xyz' if c != h['axis']))
    for h in hs:
        k, s = 'xyz'.index(h['axis']), 1 if float(h['into']) > 0 else -1
        p = [float(h[c]) for c in 'xyz']
        end = p[k] + s * float(h['depth'])
        on = [q for q in bod if all(abs(p[i] - q['centre'][i]) < q['size'][i] / 2 for i in range(3) if i != k)]
        span = [((q['centre'][k] - s * q['size'][k] / 2) * s, (q['centre'][k] + s * q['size'][k] / 2) * s) for q in on]
        before = [a for a in span if a[0] < p[k] * s - 0.05]  # metal between the tool and the start of the hole
        after = [a for a in span if a[1] > end * s + 0.05]
        if h['kind'] in ('spigot', 'stud') or not before:
            out.append(h)
        elif any(
            line(q) == line(h)
            and (float(q['into']) > 0) == (s > 0)
            and float(q['dia']) >= float(h['dia'])
            and float(q['xyz'[k]]) * s <= min(a[0] for a in before) + 0.05
            and float(q['xyz'[k]]) * s + float(q['depth']) >= p[k] * s - 0.05
            for q in hs
            if q is not h
        ):
            out.append(dict(h, behind=1))
        elif h['kind'] == 'clearance' and not after and h['style'] != 'counterbore':
            out.append(dict(h, into=-s, style='', cbore=0, cbore_depth=0) | {'xyz'[k]: end})
            bench += [h] if h['style'] else []
        else:
            out.append(h)
    return out, bench


def with_pin(hs, key, lo, hi, bod, every):
    """Set-ups of a wide plate that has no hole in reach of both halves: one small blind hole more, for the pin that carries the zero over. every: all holes of the part."""
    k = 'xyz'.index(key[0])
    a, b = (i for i in range(3) if i != k)
    top = lo[k] if key[1] > 0 else hi[k]
    P = [
        (*(float(h[c]) for c in 'xyz'), max(float(h['dia']), float(h['cbore'] or 0)) / 2)
        for h in every
        if h['axis'] == key[0]
    ]
    box = [[(q['centre'][i] - q['size'][i] / 2, q['centre'][i] + q['size'][i] / 2) for i in range(3)] for q in bod]
    box = [q for q in box if abs(q[k][0 if key[1] > 0 else 1] - top) < 0.05]  # bodies that reach the upper face
    best = None
    for i in range(1, 24):
        for j in range(1, 24):
            p = [0.0] * 3
            p[a], p[b] = (round(lo[q] + (hi[q] - lo[q]) * n / 24) for q, n in ((a, i), (b, j)))
            p[k] = top
            if not any(all(q[c][0] + 12 < p[c] < q[c][1] - 12 for c in (a, b)) for q in box):
                continue
            if any(math.hypot(p[a] - q[a], p[b] - q[b]) < q[3] + 10 for q in P):
                continue
            pin = dict(hs[0], joint='pin for the zero', kind='clearance', dia='5', depth='6', M='', style='', cbore='0')
            pin |= dict(cbore_depth='0', thread='0') | {c: str(v) for c, v in zip('xyz', p)}
            G = setups([*hs, pin], key, lo, hi)
            if G and (best is None or len(G) < len(best)):
                best = G
    return best


def both_ends(hs, lo, hi):
    """A plain hole through a long block, more than 25 times as deep as it is wide, is drilled from both ends: a drill that long runs off."""
    out = []
    for h in hs:
        k, s = 'xyz'.index(h['axis']), 1 if float(h['into']) > 0 else -1
        d, dep, cb = float(h['dia']), float(h['depth']), float(h['cbore_depth'] or 0)
        if h['kind'] != 'clearance' or dep - cb < 25 * d or dep < hi[k] - lo[k] - 0.1:
            out.append(h)
            continue
        half = round((dep - cb) / 2 + 1, 2)
        far = float(h['xyz'[k]]) + s * dep
        out += [
            dict(h, depth=cb + half, met=1),
            dict(h, depth=half, met=1, into=-s, style='', cbore=0, cbore_depth=0) | {'xyz'[k]: far},
        ]
    return out


def rings(r, dia):
    """Radii of the spirals for a wide bore: the first one clears the middle, each next one takes at most 0.8 of the tool."""
    a = 0.45 * dia
    n = max(0, math.ceil((r - a) / (0.8 * dia)))
    return [a + (r - a) * i / n for i in range(n + 1)] if n else [r]


def side(hs, lo, hi, key, T, title, bod, grade, zero=None, nth=''):
    """One clamping. Returns the program, its time and what a person has to know."""
    k = 'xyz'.index(key[0])
    s = key[1]
    (a, sa), (b, sb) = VIEW[key]
    W, D, Z = hi[a] - lo[a], hi[b] - lo[b], hi[k] - lo[k]
    turn = D > W
    note = []
    ops = C.defaultdict(list)
    vc, fd, rpm = next(v for g, v in METAL.items() if grade.startswith(g))

    def wall(p, top, rad):  # how far the same block stands above the hole's face within a radius
        return max(
            [0.0]
            + [
                top
                - (
                    b_['centre'][k] - b_['size'][k] / 2 - lo[k]
                    if s > 0
                    else hi[k] - b_['centre'][k] - b_['size'][k] / 2
                )
                for b_ in bod
                if sum(max(0.0, abs(p[q] - b_['centre'][q]) - b_['size'][q] / 2) ** 2 for q in (a, b)) < rad * rad
            ]
        )

    for h in hs:
        p = [float(h[c]) for c in 'xyz']
        u = p[a] - lo[a] if sa > 0 else hi[a] - p[a]
        v = p[b] - lo[b] if sb > 0 else hi[b] - p[b]
        top = p[k] - lo[k] if s > 0 else hi[k] - p[k]
        if turn:
            u, v = v, W - u
        if zero:
            u, v = (u - zero[0]) * zero[2], (v - zero[1]) * zero[2]
        d, dep, kind = float(h['dia']), float(h['depth']), h['kind']
        if kind in ('spigot', 'stud'):
            note.append(f'{kind} dia {f(d)} on the lathe')
            continue
        thr = top + dep > Z - 0.05
        pil = d if kind in ('tapped', 'clearance') else d - 0.3
        tip = 0.3 * pil
        if (
            d > BORE
        ):  # spirals with a 10 mm end mill from the middle outwards, so that no core is left. A fit gets its last cut with the boring head
            for r in rings((pil - 10.0) / 2, 10.0):
                ops[2, 'mill', 10.0, ''].append((u, v, top, dep + (1.0 if thr else 0), r))
            if kind != 'clearance':
                ops[8, 'bore', d, ''].append((u, v, top, dep, 0))
            continue
        flat = not thr and top + dep + tip > Z - 0.4
        if flat:
            note.append(f'drill dia {f(pil)} ground flat, {f(Z - top - dep)} mm left under the hole')
        end = dep + (tip + 1.0 if thr else 0 if flat else tip)
        cb, cbd = (float(h['cbore']), float(h['cbore_depth'])) if h['style'] == 'counterbore' else (0.0, 0.0)
        near, far = wall(p, top, NUT), wall(p, top, NOSE)
        if wall(p, top, 0.3) > 0.05 and not h.get('behind'):
            note.append(f'NO REACH: {f(wall(p, top, 0.3))} mm of solid metal lie above this hole')
        high = far > CHUCK + 20  # a spot drill or an end mill would not come down here
        sunk = cbd > 12.0 or cbd > 0 and high
        if h.get('met'):
            note.append('hole drilled from both ends')
        slim = (
            near > 0
            and reach_of(pil, end - cbd if sunk else end, end + near + 2) == 'too deep'
            and reach_of(pil, end - cbd if sunk else end, end + wall(p, top, SLIM) + 2) != 'too deep'
        )
        if slim:
            near = wall(p, top, SLIM)
            note.append('slim chuck extension')
        L = reach_of(pil, end - cbd if sunk else end, end + near + 2, end + far)
        if L == 'too deep':
            note.append(f'NO REACH: dia {f(pil)}, {f(end + near)} mm below the block beside it')
        if (
            sunk
        ):  # deep screw head: drilled at the head's diameter, then a flat drill for the seat, then the small hole from there
            L1 = reach_of(cb, cbd, cbd + near + 2, cbd + far)
            if high:
                note.append('no spot drill beside the tall block: start with three short pecks')
            else:
                ops[0, 'spot', 12.0, ''].append((u, v, top, 1.5, 0))
            ops[1, 'drill', cb, L1].append((u, v, top, cbd, 0))
            ops[2, 'flat drill', cb, L1].append((u, v, top, cbd, 0))
            ops[3, 'drill', pil, L].append((u, v, top + cbd, end - cbd, 0))
            if L1 == 'too deep':
                note.append(f'NO REACH: dia {f(cb)}, {f(cbd + near)} mm')
        else:
            if h.get('behind'):
                pass  # the wider hole before it guides the drill
            elif high:
                note.append('no spot drill beside the tall block: start with three short pecks')
            else:
                ops[0, 'spot', 6.0 if pil < 5.9 else 12.0, ''].append((u, v, top, min(pil / 2 + 0.1, dep), 0))
            ops[3 if h.get('behind') else 1, 'flat drill' if flat else 'drill', pil, L].append((u, v, top, end, 0))
            if cbd:
                ops[4, 'mill', 10.0 if cb > 15 else 6.0 if cb > 7.4 else 4.0 if cb > 4.9 else 3.0, ''].append(
                    (u, v, top, cbd, cb)
                )
        if h['style'] == 'countersunk':
            ops[5, 'countersink', 90.0, ''].append((u, v, top, (float(h['cbore'])) / 2, 0))
        if kind == 'tapped':
            ops[6, 'tap', float(h['M']), ''].append(
                (
                    u,
                    v,
                    top,
                    float(h['thread'])
                    + (0 if not thr else min(2 * PITCH[float(h['M'])], end - float(h['thread']) - 0.2)),
                    0,
                )
            )
        if kind == 'reamed' or kind == 'bearing bore':
            ops[7, 'reamer', d, ''].append((u, v, top, dep + (1.0 if thr else 0), 0))
    if not ops:
        return None, 0, note, 0
    X, Y = (D, W) if turn else (W, D)
    L = [
        '%',
        f"({title})",
        f'(SIDE {key[0]}{"+" if s > 0 else "-"}{" TURNED" if turn else ""}, BLOCK {f(X)} X {f(Y)} X {f(Z)})',
        (
            '(X0 Y0 = LOWER LEFT CORNER, Z0 = TOP. BOARD UNDER THE PART)'
            if not zero
            else f"(X0 Y0 = HOLE AT X{f(zero[0])} Y{f(zero[1])} FROM THE LOWER LEFT CORNER{', PART TURNED BY 180' if zero[2] < 0 else ''}. Z0 = TOP. BOARD UNDER THE PART)"
        ),
        *(
            [
                f'(SET-UP {nth}{"" if not zero else ". PUT THE SHANK OF A DRILL " + f(zero[3]) + " IN THAT HOLE AND INDICATE IT, THEN THE LONG EDGE"})'
            ]
            if nth
            else []
        ),
        'G21 G17 G40 G49 G80 G90 G94',
    ]
    sec = 40.0
    for (o, kind, dia, ln), P in sorted(ops.items()):
        t = T(kind, dia, ln)
        cut = math.pi * (6.0 if kind in ('spot', 'countersink') else dia) / 1000
        n = (
            min(
                8000,
                round(
                    {
                        'drill': 1.0,
                        'flat drill': 0.8,
                        'spot': 1.2,
                        'mill': 2.5,
                        'countersink': 0.5,
                        'reamer': 0.2,
                        'bore': 1.2,
                        'tap': 0,
                    }[kind]
                    * vc
                    / cut,
                    -1,
                ),
            )
            if kind != 'tap'
            else rpm
        )
        L += [
            f'(T{t} {kind.upper()} {f(dia)}{" " + ln.upper() if ln not in ("", "normal") else ""})',
            f'T{t} M6',
            f'S{n:.0f} M3',
            f'G0 G54 X{f(P[0][0])} Y{f(P[0][1])}',
            f'G43 H{t} Z10. M8',
        ]
        sec += 12
        left = list(P)
        at = left[0]
        P = []
        while left:
            at = min(left, key=lambda q: (round((q[0] - at[0]) ** 2 + (q[1] - at[1]) ** 2, 4), q[2], left.index(q)))
            left.remove(at)
            P.append(at)  # nearest next. On one line the hole above comes first
        for u, v, top, dep, r in P:
            z, R = f(-top - dep), f(2 - top)
            sec += 1.2 + 2 * top / 150
            if kind == 'mill':  # spiral down, one flat turn, back to the middle
                r = r if o == 2 else (r - dia) / 2
                F = n * fd * 8
                N = max(1, math.ceil(dep / 1.5))
                L += [f'G0 X{f(u)} Y{f(v)}', f'G0 Z{R}', f'G1 X{f(u + r)} F{F:.0f}', f'G1 Z{f(-top)} F200']
                L += [
                    f'G3 X{f(u + r)} Y{f(v)} I{f(-r)} J0 Z{f(-top - dep * (i + 1) / N)} F{F / 2:.0f}' for i in range(N)
                ] + [f'G3 X{f(u + r)} Y{f(v)} I{f(-r)} J0 F{F:.0f}', f'G1 X{f(u)}', 'G0 Z10.']
                sec += (N * 2 + 1) * 2 * math.pi * max(r, 0.5) / F * 60 + 1.5
            elif kind == 'tap':
                F = n * PITCH[dia]
                L.append(f'G98 G84 X{f(u)} Y{f(v)} Z{z} R{f(5 - top)} F{f(F)}')
                sec += 2 * (dep + 5) / F * 60 + 0.5
            elif kind in ('reamer', 'bore'):
                F = n * (0.15 if kind == 'reamer' else 0.06)
                L.append(f'G98 G85 X{f(u)} Y{f(v)} Z{z} R{R} F{F:.0f}')
                sec += 2 * (dep + 2) / F * 60
            else:
                F = min(1200.0, n * fd * max(dia if 'drill' in kind else 3.0, 1.0))
                deep = 'drill' in kind and dep > 3 * dia
                q = max(1.0, dia)
                L.append(
                    f'G98 G8{3 if deep else 2 if kind != "drill" else 1} X{f(u)} Y{f(v)} Z{z} R{R} '
                    + (f'Q{f(q)} ' if deep else 'P200 ' if kind != 'drill' else '')
                    + f'F{F:.0f}'
                )
                sec += (dep + 2) / F * 60 + (dep / q * 0.6 if deep else 0)
        L += ['G80', 'M9', 'G0 Z50. M5']
    return (
        '\n'.join(L + ['G91 G28 Z0', 'G90', 'M30', '%', '']),
        sec,
        note,
        sum(len(v) for (o, kd, *_), v in ops.items() if o in (1, 2) and 'flat' not in kd or o == 1),
    )


def read(text, tool):
    """Independent reader: every place a tool cuts, as (kind, diameter, x, y, top of cut, bottom of cut, circle), and any fast move below the top of a hole just cut."""
    x = y = 0.0
    z = 50.0
    S = 600.0
    R = None
    cut = []
    bad = []
    T = None
    on = False
    mode = None
    spiral = None
    for ln in text.splitlines():
        ln = re.sub(r'\(.*?\)', '', ln).strip()
        if not ln or ln == '%':
            continue
        w = [(a, float(b)) for a, b in re.findall(r'([A-Z])(-?[\d.]+)', ln)]
        g = [b for a, b in w if a == 'G']
        v = {a: b for a, b in w if a not in 'GM'}
        m = [b for a, b in w if a == 'M']
        if 'T' in v:
            T = tool[int(v['T'])]
            on = False
        if 3 in m:
            on = True
            S = v.pop('S')
        if 91 in g:
            break
        for q in g:
            if q in (0, 1, 3, 81, 82, 83, 84, 85, 80):
                mode = q
        if mode in (81, 82, 83, 84, 85) and 'X' in v:
            x, y = v['X'], v['Y']
            cut.append((T[0], T[1], x, y, v['R'], v['Z'], 0.0))
            z = 10.0
            if not on or z < 5:
                bad.append('cycle without spindle')
            if v['Z'] > v['R']:
                bad.append('cycle upwards')
            if mode == 84 and abs(v['F'] / S - PITCH[T[1]]) > 1e-4:
                bad.append('feed does not match the thread')
        elif mode in (0, 1, 3) and set(v) & set('XYZ'):
            nx, ny, nz = v.get('X', x), v.get('Y', y), v.get('Z', z)
            if mode == 0 and (nx, ny) != (x, y) and z < 10 - 1e-6:
                bad.append('fast sideways while low')
            if mode == 0 and nz < z and spiral is None and nz < 0 and T[0] != 'mill':
                bad.append('fast into the part')
            if mode == 3:
                r = abs(v['I'])
                cut.append((T[0], T[1], x - r, y, None, nz, 2 * r + T[1]))
            x, y, z = nx, ny, nz
    return cut, bad


def travel(text, tool):
    """How far the table moves between the first and the last place of a program, its zero included when that is a hole."""
    P = [(c[2], c[3]) for c in read(text, tool)[0]] + ([(0.0, 0.0)] if 'X0 Y0 = HOLE' in text else [])
    return tuple(max(q[i] for q in P) - min(q[i] for q in P) for i in (0, 1)) if P else (0, 0)


def covered(hs, got):
    """Every hole of the drawing must be made by the set-ups and the drilling by hand together, down to its whole depth."""
    line = lambda h: (h['axis'], *(round(float(h[c]), 2) for c in 'xyz' if c != h['axis']))
    have = C.defaultdict(list)
    for h in got:
        a = float(h[h['axis']])
        have[line(h)].append(sorted((a, a + float(h['depth']) * (1 if float(h['into']) > 0 else -1))))
    out = []
    for h in hs:
        a = float(h[h['axis']])
        x, end = sorted((a, a + float(h['depth']) * (1 if float(h['into']) > 0 else -1)))
        for p, q in sorted(have[line(h)]):
            x = max(x, q) if p <= x + 0.01 else x
        if x < end - 0.01:
            out.append(f"{h['joint']}: hole {h['dia']} x {h['depth']} is made by no set-up")
    return out


def partners(m, seen={}):
    """Joint -> the parts that have a hole in it."""
    if m not in seen:
        seen[m] = C.defaultdict(set)
        [
            seen[m][h['joint']].add(h['name'])
            for h in rd((H / 'Frame' if m == 'Frame' else H / 'Machines' / m) / 'holes.csv')
        ]
    return seen[m]


def corner(long, at):
    """Along one side of a jig: how much of it is needed, from the end that is nearer to the holes, and where it begins."""
    low, high = max(at) + JIG_EDGE, long - min(at) + JIG_EDGE
    need = max(JIG_LEAST, math.ceil(min(low, high)))
    return (long, 0.0) if need >= long else (need, 0.0 if low <= high else round(long - need, 2))


def by_hand(m, r, key, hs, lo, hi, how, jigs):
    """Lines for the bench: holes in the end of a bar too tall for the mill, with a jig, and plates too wide for it."""
    k = 'xyz'.index(key[0])
    Q = sorted(
        ((*(round(q, 2) for q in flat_xy([float(h[c]) for c in 'xyz'], key, lo, hi)), i) for i, h in enumerate(hs))
    )
    X, Y = sorted((hi[a] - lo[a] for a in range(3) if a != k), reverse=True)
    jig = ''
    if how == 'jig':
        pat = (round(X, 2), round(Y, 2), *((u, v, float(hs[i]['dia'])) for u, v, i in Q))
        if pat not in jigs:
            (a, x0), (b, y0) = ((round(X, 2), 0.0), (round(Y, 2), 0.0)) if min(X, Y) <= JIG_FROM else (corner(round(X, 2), [q[0] for q in Q]), corner(round(Y, 2), [q[1] for q in Q]))  # fmt: skip
            flush = f', flush at x {X if x0 else 0:g} y {Y if y0 else 0:g} of by_hand.csv' if (a, b) != (round(X, 2), round(Y, 2)) else ''  # fmt: skip
            jigs[pat] = (
                f"{m} {r['no']} side {key[0]}{'+' if key[1] > 0 else '-'}{flush}",
                [a, b, JIG],
                [
                    dict(
                        joint=f'hole {n + 1}',
                        part='',
                        x=round(u - x0, 2),
                        y=round(v - y0, 2),
                        z=JIG,
                        axis='z',
                        into=-1,
                        dia=hs[i]['dia'],
                        depth=JIG,
                    )
                    | dict(kind='clearance', M='', style='', cbore=0, cbore_depth=0, thread=0)
                    for n, (u, v, i) in enumerate(Q)
                ],
            )
        jig = f'J{list(jigs).index(pat) + 1:02d}'
    out = []
    for u, v, i in Q:
        h = hs[i]
        top = float(h['xyz'[k]]) - lo[k] if key[1] > 0 else hi[k] - float(h['xyz'[k]])
        out.append(
            dict(machine=m, part=r['no'], name=r['name'], side=key[0] + ('+' if key[1] > 0 else '-'), block=r['size'])
            | dict(how=how, jig=jig, joint=h['joint'])
            | dict(fits='; '.join(sorted(partners(m)[h['joint']] - {h['name'], r['name']})))
            | dict(x_mm=u, y_mm=v, below_face_mm=round(abs(top), 2))
            | dict(drill_mm=h['dia'], depth_mm=h['depth'], M=h['M'] if h['kind'] == 'tapped' else '')
            | dict(thread_mm=h['thread'] if h['kind'] == 'tapped' else '', head=h['style'], head_mm=h['cbore'] or '')
        )
    return out


def compare(name, key, turned, text, tool, lo, hi, hs):
    """Holes of the program against the hole table, both in machine coordinates."""
    cut, bad = read(text, tool)
    k = 'xyz'.index(key[0])
    s = key[1]
    (a, sa), (b, sb) = VIEW[key]
    W = hi[a] - lo[a]
    Z = hi[k] - lo[k]
    got = C.defaultdict(list)
    zero = re.search(r'X0 Y0 = HOLE AT X(\S+) Y(\S+) FROM THE LOWER LEFT CORNER(, PART TURNED BY 180)?', text)
    for kind, d, x, y, R, z, cir in cut:
        if zero:
            r_ = -1 if zero[3] else 1
            x, y = float(zero[1]) + r_ * x, float(zero[2]) + r_ * y
        if turned:
            x, y = W - y, x
        p = [0.0] * 3
        p[a] = lo[a] + x if sa > 0 else hi[a] - x
        p[b] = lo[b] + y if sb > 0 else hi[b] - y
        q = next((q for q in got if abs(q[0] - p[a]) < 0.02 and abs(q[1] - p[b]) < 0.02), (p[a], p[b]))
        got[q].append((kind, d, z, cir))
        if -z > Z + 6:
            bad.append(f'{kind} goes {-z - Z:.1f} mm below the part')
    used = set()
    near = lambda A, B, e=0.02: abs(A - B) < e
    for h in hs:
        if h['kind'] in ('spigot', 'stud'):
            continue
        p = [float(h[c]) for c in 'xyz']
        q = next((q for q in got if abs(q[0] - p[a]) < 0.02 and abs(q[1] - p[b]) < 0.02), None)
        G = got.get(q, [])
        d, dep = float(h['dia']), float(h['depth'])
        top = p[k] - lo[k] if s > 0 else hi[k] - p[k]
        used.add(q)
        thr = top + dep > Z - 0.05
        dr = [g for g in G if 'drill' in g[0] or g[0] == 'mill' and g[3] > BORE - 0.5]
        want = d if h['kind'] in ('tapped', 'clearance') else d - 0.3
        if not any(
            near(g[1] if 'drill' in g[0] else g[3], want)
            and -g[2] > top + dep - 0.02
            and (thr or -g[2] < top + dep + 0.3 * want + 0.02)
            for g in dr
        ):
            bad.append(f"{h['joint']}: no hole {d} x {dep}")
        W_ = [(i, g) for i, g in enumerate(G) if g[0] == 'mill' and g[3] < want + 0.02 and -g[2] > top + 0.01]
        if (
            d > BORE and h['kind'] != 'counterbore' and W_
        ):  # does a core stay, and is the metal above this bore gone before?
            c, was = 0.0, 0.0
            for x in sorted({round(g[3], 3) for _, g in W_ if -g[2] > top + dep - 0.02}):
                c, was = max(c, x - 2 * 10.0 - was), x
            if c > 0.02:
                bad.append(f"{h['joint']}: a core of {c:.1f} mm stays in the bore {d}")
            for e in hs:
                t2 = float(e['xyz'[k]]) - lo[k] if s > 0 else hi[k] - float(e['xyz'[k]])
                on = all(abs(float(e['xyz'[i]]) - p[i]) < 0.02 for i in (a, b))
                if on and t2 < top - 0.02 and float(e['dia']) > BORE:
                    w2 = float(e['dia']) - (0.3 if e['kind'] != 'clearance' else 0)
                    if min(i for i, _ in W_) < min((i for i, g in enumerate(G) if near(g[3], w2)), default=1e9):
                        bad.append(f"{h['joint']}: bore {d} is started before the bore above it")
        if h['kind'] == 'tapped' and not any(
            g[0] == 'tap'
            and near(g[1], float(h['M']))
            and -g[2] > top + float(h['thread']) - 0.02
            and any(-e[2] >= -g[2] + 0.1 for e in dr)
            for g in G
        ):
            bad.append(f"{h['joint']}: thread M{h['M']} missing or deeper than its hole")
        if h['kind'] in ('reamed', 'bearing bore') and not any(g[0] in ('reamer', 'bore') and near(g[1], d) for g in G):
            bad.append(f"{h['joint']}: fit missing")
        if h['style'] == 'counterbore' and not any(
            (g[0] == 'mill' and near(g[3], float(h['cbore'])) or g[0] == 'flat drill' and near(g[1], float(h['cbore'])))
            and near(-g[2], top + float(h['cbore_depth']))
            for g in G
        ):
            bad.append(f"{h['joint']}: counterbore missing")
        if h['style'] == 'countersunk' and not any(
            g[0] == 'countersink' and near(-g[2], top + float(h['cbore']) / 2) for g in G
        ):
            bad.append(f"{h['joint']}: countersink missing")
    bad += [f'cuts at {q} where the drawing has no hole' for q in got if q not in used]
    return bad


def core_seen():
    """A wide bore without its inner spiral leaves a core. The reader has to find nothing in the good program and something in this one."""
    T, lo, hi = Tools(), [0.0] * 3, [60.0, 60.0, 20.0]
    h = dict(x=30, y=30, z=20, axis='z', into=-1, dia=35.0, depth=12, kind='bearing bore', M='', style='')
    h |= dict(cbore=0, cbore_depth=0, thread=12, joint='bore')
    good = side([h], lo, hi, ('z', -1), T, 'BORE', [], 'EN AW')[0]
    inner = re.search(r'G0 X30 Y30\nG0 Z[^\n]*\nG1.*?G0 Z10\.\n', good, re.S)[0]
    tool = {n: k[:2] for k, n in T.t.items()}
    see = [compare('bore', ('z', -1), False, q, tool, lo, hi, [h]) for q in (good, good.replace(inner, '', 1))]
    return not see[0] and any('core' in x for x in see[1])


def main():
    chk = '--check' in sys.argv
    T = Tools()
    I = []
    bad = []
    nh = 0
    if chk:
        tool = {int(r['T']): (r['kind'], float(r['dia_mm'])) for r in rd(OUT / 'tools.csv')}
        idx = {r['program']: r for r in rd(OUT / 'index.csv')}
    elif OUT.exists():
        shutil.rmtree(OUT)
    keep, hand, jigs, want = [], [], {}, {}

    def add(nc, m, r, key, text, cnt, sec, note, lo, hi, w, nth):
        """Saves or reads one program and measures it with the independent reader."""
        real = any(h['kind'] not in ('spigot', 'stud') for h in w)
        if text and not chk:
            (OUT / m).mkdir(parents=True, exist_ok=True)
            (OUT / nc).write_text(text, encoding='ascii', errors='replace', newline='\n')
        size = travel(text, {t: (k[0], k[1]) for k, t in T.t.items()} if not chk else tool) if text else (0, 0)
        high = hi['xyz'.index(key[0])] - lo['xyz'.index(key[0])]
        row = dict(
            program=nc if text else '',
            machine=m,
            part=r['no'],
            name=r['name'],
            side=key[0] + ('+' if key[1] > 0 else '-'),
            block=r['size'],
            holes=cnt,
            minutes=round(sec / 60, 1),
            set_up=nth,
            travel_mm='x'.join(f'{q:.0f}' for q in size),
            height_mm=round(high),
            note='; '.join(sorted(set(note))),
        )
        if not chk:
            I.append(row)
        elif text and any(str(row[c]) != idx[nc].get(c) for c in ('block', 'set_up', 'travel_mm', 'height_mm')):
            bad.append((nc, 'the index says something else than the program or the part list'))
        if text:
            keep.append((nc, key, ' TURNED,' in text[:300], text, lo, hi, w))
            if size[0] > 1000 or size[1] > 500 or high > STAND:
                bad.append(
                    (nc, f'travel {size[0]:.0f} x {size[1]:.0f} mm, height {high:.0f} mm: does not fit the mill')
                )
        elif real:
            bad.append((nc, 'program missing'))
        bad.extend((nc, q) for q in (idx[nc]['note'].split('; ') if chk and text else note) if 'NO REACH' in q)

    for m, r, lo, hi, hs, b in items():
        if r['grade'].startswith(SOFT):
            if not chk:
                I.append(
                    dict(dict.fromkeys(('set_up', 'travel_mm', 'height_mm'), ''))
                    | dict(
                        program='',
                        machine=m,
                        part=r['no'],
                        name=r['name'],
                        side='',
                        block=r['size'],
                        holes=len(hs),
                        minutes=0,
                        note=f"{r['grade']}: punched, cut with water or bought with its holes",
                    )
                )
            continue
        if r['name'].endswith('by hand'):  # listed, so that nobody forgets them
            for key in sorted({(h['axis'], 1 if float(h['into']) > 0 else -1) for h in hs}):
                same = [h for h in hs if (h['axis'], 1 if float(h['into']) > 0 else -1) == key]
                hand += by_hand(m, r, key, same, lo, hi, 'match', jigs)
            if not chk:
                I.append(
                    dict(
                        program='',
                        machine=m,
                        part=r['no'],
                        name=r['name'],
                        side='',
                        block=r['size'],
                        holes=len(hs),
                        minutes=len(hs) * BY_HAND,
                        note='angle drill, the fitted part is the jig: a seam or an upright is in the way of the spindle',
                    )
                )
            continue
        by = C.defaultdict(list)
        vh, bench = under_metal(both_ends(hs, lo, hi), b)
        for h in bench:
            key = h['axis'], 1 if float(h['into']) > 0 else -1
            hand += by_hand(m, r, key, [h], lo, hi, 'countersink in the pocket', jigs)
        want[m, r['no']], got = hs, []
        [by[h['axis'], 1 if float(h['into']) > 0 else -1].append(h) for h in vh]
        for key, v in sorted(by.items()):
            n = f"{m}/{r['no']}_{key[0]}{'p' if key[1] > 0 else 'n'}"
            k = 'xyz'.index(key[0])
            real = [h for h in v if h['kind'] not in ('spigot', 'stud')]
            wide = (
                sorted(hi[q] - lo[q] for q in range(3) if q != k)[0] > 1000
            )  # nothing holds a plate like that on the mill
            G = (
                None
                if wide
                else setups(real, key, lo, hi) or with_pin(real, key, lo, hi, b, vh) if real else [(v, None)]
            )
            if real and hi[k] - lo[k] > STAND or G is None:
                hand += by_hand(m, r, key, real, lo, hi, 'match' if G is None else 'jig', jigs)
                got += real
                continue
            G[0] = (G[0][0] + [h for h in v if h not in real], G[0][1]) if real else G[0]
            for q, (w, zero) in enumerate(G):
                nc = n + (f'_{q + 1}' if q else '') + '.nc'
                note, cnt, sec = [], 0, 0.0
                if not chk:
                    title = f"{m} {r['no']} {r['name']}".upper().replace('(', '').replace(')', '')
                    nth = f'{q + 1} OF {len(G)}' if len(G) > 1 else ''
                    text, sec, note, cnt = side(w, lo, hi, key, T, title, b, r['grade'], zero, nth)
                    if any('pin' in h['joint'] for h in w):
                        note.append('one hole of 5 mm more than on the drawing, for the pin')
                    if zero:
                        note.append(
                            f'zero in a hole of an earlier set-up{", part turned by 180 degrees" if zero[2] < 0 else ""}'
                        )
                    if len(b) > 1:
                        note.append(
                            'drill after welding'
                            if 'after welding' in r['name']
                            else (
                                'stepped block: outline first'
                                if turnedends.stepped(b) is None
                                else 'stepped round part: turn it first'
                            )
                        )
                else:
                    text = (OUT / nc).read_text() if nc in idx else None
                add(nc, m, r, key, text, cnt, sec, note, lo, hi, w, f'{q + 1} of {len(G)}')
                got += w
        bad += [(f"{m}/{r['no']}", x) for x in covered(hs, got)]
    for no, (name, size, w) in enumerate(jigs.values(), 1):  # a jig is a plate with the outline of the end it is put on
        r = dict(no=f'J{no:02d}', name='drill jig for ' + name, size='x'.join(f(q) for q in size))
        key, nc = ('z', -1), f'Jigs/J{no:02d}_zn.nc'
        text, sec, note, cnt = None, 0, [], 0
        if not chk:
            text, sec, note, cnt = side(
                w, [0, 0, 0], size, key, T, f"JIG {r['no']}", [dict(centre=[q / 2 for q in size], size=size)], 'S275J'
            )
        elif nc in idx:
            text = (OUT / nc).read_text()
        add(nc, 'Jigs', r, key, text, cnt, sec, note, [0, 0, 0], size, w, '1 of 1')
    plates = [
        dict(
            jig=f'J{no:02d}',
            fits=name,
            block='x'.join(f(q) for q in size),
            hole=i,
            x_mm=h['x'],
            y_mm=h['y'],
            drill_mm=h['dia'],
        )
        for no, (name, size, w) in enumerate(jigs.values(), 1)
        for i, h in enumerate(w, 1)
    ]  # whoever does not use our programs makes the jigs from this list
    if not chk:
        tool = {t: (k[0], k[1]) for k, t in T.t.items()}
        with open(OUT / 'tools.csv', 'w', newline='') as F:
            w = csv.writer(F, lineterminator='\n')
            w.writerow(['T', 'kind', 'dia_mm', 'length'])
            w.writerows((t, *k) for k, t in T.t.items())
        with open(OUT / 'index.csv', 'w', newline='', encoding='utf-8') as F:
            w = csv.DictWriter(F, I[0], lineterminator='\n')
            w.writeheader()
            w.writerows(I)
        with open(OUT / 'by_hand.csv', 'w', newline='', encoding='utf-8') as F:
            w = csv.DictWriter(F, hand[0], lineterminator='\n')
            w.writeheader()
            w.writerows(hand)
        with open(OUT / 'jigs.csv', 'w', newline='', encoding='utf-8') as F:
            w = csv.DictWriter(F, plates[0], lineterminator='\n')
            w.writeheader()
            w.writerows(plates)
    else:
        rows = [{k: str(v) for k, v in r.items()} for r in hand]
        if rows != rd(OUT / 'by_hand.csv'):
            bad.append(('by_hand.csv', 'does not match the hole tables'))
        if [{k: str(v) for k, v in r.items()} for r in plates] != rd(OUT / 'jigs.csv'):
            bad.append(('jigs.csv', 'does not match the hole tables'))
        extra = set(idx) - {q[0] for q in keep} - {''}
        bad += [(n, 'belongs to no part of the lists') for n in sorted(extra)]
    nh = sum(len(q[6]) for q in keep)
    for n, key, tu, text, lo, hi, v in keep:
        bad += [(n, x) for x in compare(n, key, tu, text, tool, lo, hi, v)]
    n, key, tu, text, lo, hi, v = next(
        q for q in keep if q[3].count('G84') > 1 and q[3].count('G81') + q[3].count('G83') > 1
    )  # spoil one good program in six ways: each must be noticed
    cyc = next(l for l in text.splitlines() if re.search('G8[13] ', l))
    tap = next(l for l in text.splitlines() if 'G84' in l)
    X = re.search(r'X(-?[\d.]+)', cyc)[1]
    Zs = re.search(r'Z(-?[\d.]+)', cyc)[1]
    spoil = dict(
        shifted=text.replace(cyc, cyc.replace('X' + X, f'X{float(X) + 1}')),
        shallow=text.replace(cyc, cyc.replace('Z' + Zs, f'Z{float(Zs) / 2}')),
        left_out=text.replace(cyc + '\n', ''),
        no_thread=text.replace(tap + '\n', ''),
        wrong_feed=text.replace(tap, tap + '9'),
        crash=text.replace(cyc, 'G0 Z-3.\n' + cyc),
    )
    far = text.replace(cyc, cyc.replace('X' + X, f'X{float(X) + 1100}'))
    seen = {q: bool(compare(n, key, tu, t, tool, lo, hi, v)) for q, t in spoil.items()}
    seen['too far'] = travel(far, tool)[0] > 1000
    seen['hole forgotten'] = bool(covered(v, v[1:]))
    seen['core left'] = core_seen()
    mins = sum(float(r['minutes']) for r in (rd(OUT / 'index.csv') if chk else I))
    print(
        f'programs {len(keep)} | holes {nh} | tools {len(tool)} | {mins / 60:.0f} h for one of each | wrong {len(bad)} | spoilt programs noticed {sum(seen.values())} of {len(seen)}'
    )
    [print('  ', *b) for b in bad[:12]]
    return 1 if bad or not all(seen.values()) else 0


if __name__ == '__main__':
    sys.exit(main())
