"""Build32 detail design. Finalises one machine at a time from the pinned R3 geometry (read only).

For each machine: purchased-unit merging, joint selection, hole placement, strength, driver access and a
collision-free assembly order found by disassembly planning. A machine closes only when every check passes.
Units mm, N, MPa, kg. Offline engineering calculation. It does not authorise hardware.
"""

import csv, json, math, re, sys, itertools, collections, pathlib, concurrent.futures as cf
import numpy as np

HERE = pathlib.Path(__file__).resolve().parents[1]
FAC = HERE / 'study'
FAB = {'aluminium', 'steel', 'acetal', 'copper', 'g10'}
RHO = dict(
    aluminium=2.70, steel=7.85, acetal=1.41, copper=8.96, rubber=1.2, glass=2.5, pcb=1.9, bought=4.0, g10=1.85, pc=1.2
)
#        As mm2, clearance, tap drill, SHCS head dia, head h, counterbore
SCREW = {
    2: (2.07, 2.4, 1.6, 3.8, 2.0, 4.4),
    2.5: (3.39, 2.9, 2.05, 4.5, 2.5, 5.0),
    3: (5.03, 3.4, 2.5, 5.5, 3.0, 6.5),
    4: (8.78, 4.5, 3.3, 7.0, 4.0, 8.0),
    5: (14.2, 5.5, 4.2, 8.5, 5.0, 10.0),
    6: (20.1, 6.6, 5.0, 10.0, 6.0, 11.0),
    7: (28.9, 7.6, 6.0, 11.0, 7.0, 12.0),  # only the heat break of the printer, no planner picks it
    8: (36.6, 9.0, 6.8, 13.0, 8.0, 15.0),
}
LONGEST = {2: 20, 2.5: 30, 3: 50, 4: 100, 5: 120, 6: 150, 8: 150}  # what shops keep on the shelf
LENGTHS = [4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 130, 140, 150]
ENGAGE = dict(steel=1.0, bought=1.0, aluminium=1.5, copper=1.5, acetal=2.0, g10=2.0)
SHEAR = dict(steel=210, aluminium=140, copper=110, acetal=35, bought=140, g10=40)  # thread shear, MPa
MU, SF_SLIP, SF_THREAD, SF_BOND = 0.15, 2.0, 2.0, 5.0
BOND = dict(
    rubber=1.0, glass=2.0, copper=4.0, aluminium=8.0, steel=8.0, pcb=4.0, bought=4.0, acetal=0.6, g10=8.0, pc=0.0
)  # lap shear allowables before SF
KEY = 62.0  # straight hex key/bit reach outside the head
EPS = 0.02


def made_here(m, n):
    """Steel slides that parts.txt says are made here: they get a drawing and are not counted as half of a bought guide."""
    import parts, slidein

    try:
        return (m, n) in slidein.HIDDEN or parts.route(m, n)['route'] == 'make:steel'
    except KeyError:
        return False


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class Part:
    def __init__(s, p):
        s.id = p['id']
        s.name = p['name']
        s.mat = p.get('material') or 'aluminium'
        s.shape = p['shape']
        s.group = p.get('group', '')
        s.size = [float(v) for v in p['size']]
        s.c = [float(v) for v in p['centre']]
        s.lo = [c - z / 2 for c, z in zip(s.c, s.size)]
        s.hi = [c + z / 2 for c, z in zip(s.c, s.size)]
        s.kg = float(p.get('product_g') or 0) / 1000
        s.holes = []
        s.note = []
        s.family = p.get('family', '')
        s.payload = bool(p.get('payload'))
        s.spigots = []
        s.fit = ''
        s.slides = set()
        s.bore = 0
        s.void = None

    def boxes(s):
        if s.shape != 'ring':
            return [(s.lo, s.hi)]
        k, u, v = 2, 0, 1
        q = 0.7071 * s.bore / 2  # square inscribed in the real bore
        out = []
        for ax, ot in ((u, v), (v, u)):
            for sg in (-1, 1):
                lo, hi = s.lo[:], s.hi[:]
                if sg < 0:
                    hi[ax] = s.c[ax] - q
                else:
                    lo[ax] = s.c[ax] + q
                out.append((lo, hi))
        return out

    @property
    def ax(s):
        return 'xyz'.find(s.shape) if s.shape in ('x', 'y', 'z') else -1


def hit(alo, ahi, blo, bhi, e=EPS):
    return all(alo[i] < bhi[i] - e and blo[i] < ahi[i] - e for i in range(3))


class Unit:
    def __init__(s, uid, parts):
        s.id = uid
        s.parts = parts
        s.bx = [b for p in parts for b in p.boxes()]

    @property
    def kg(s):
        return sum(p.kg for p in s.parts)


def contact(a, b, pref):
    """Facing axis, which part is on the + side, gap and shared rectangle."""
    best = None
    for k in range(3):
        g1, g2 = b.lo[k] - a.hi[k], a.lo[k] - b.hi[k]
        gap = max(g1, g2)
        o = [i for i in range(3) if i != k]
        r = [(max(a.lo[i], b.lo[i]), min(a.hi[i], b.hi[i])) for i in o]
        span = [h - l for l, h in r]
        if min(span) <= 0.01:
            continue
        sc = (abs(gap) if gap > -EPS else 50 + abs(gap)) - (0.5 if k == pref else 0) - 1e-6 * span[0] * span[1]
        if best is None or sc < best[0]:
            best = (sc, k, 1 if g1 >= g2 else -1, gap, o, r, span)
    return best


def shrink(p, k, o, r):
    """Limit the usable rectangle for round parts."""
    if p.shape == 'box' or p.shape == 'ring':
        return r
    if p.ax == k:  # end face: inscribed square
        h = p.size[o[0]] / 2 * 0.7071
        return [(max(l, p.c[i] - h), min(u, p.c[i] + h)) for (l, u), i in zip(r, o)]
    w = [i for i in o if i != p.ax]  # flat milled on a round, 60% of the diameter
    out = []
    for (l, u), i in zip(r, o):
        if i in w:
            h = 0.3 * p.size[i]
            out.append((max(l, p.c[i] - h), min(u, p.c[i] + h)))
        else:
            out.append((l, u))
    return out


def pattern(r, d, inset, load_n):
    """Candidate screw patterns inside rectangle r, richest first."""
    axes = []
    for l, u in r:
        a, b = l + inset, u - inset
        if b < a - 1e-9:
            return []
        L = b - a
        m = min(8, int(L / (4 * d)))
        row = [a + L * i / m for i in range(m + 1)] if m > 1 else [(a + b) / 2]
        full = (
            [a + L * i / max(1, m) for m in [max(1, math.ceil(L / 90))] for i in range(m + 1)]
            if L >= 3 * d
            else [(a + b) / 2]
        )
        ends = [a, b] if L >= 3 * d else [(a + b) / 2]
        t3 = [a + L * 0.25, a + L * 0.75] if L * 0.5 >= 3 * d else [(a + b) / 2]
        t4 = [a + L * 0.12, a + L * 0.62] if L * 0.5 >= 3 * d else [a + L * 0.3]
        t5 = [a + L * 0.38, a + L * 0.88] if L * 0.5 >= 3 * d else [a + L * 0.7]
        axes.append([full, ends, t3, t4, t5, [(a + b) / 2], row])
    seen = []
    for i in range(7):
        for j in range(7):
            pts = [(x, y) for x in axes[0][i] for y in axes[1][j]]
            if len(pts) > 24:
                continue
            if len(pts) == 4 and load_n < 500:
                pts = [pts[0], pts[3]] if i == j else pts
            if pts not in seen:
                seen.append(pts)
    return seen


def ring_ok(p, k, x, rad):
    """Hole centre x (3-vector) stays inside the wall of a ring part."""
    if p.void and k != 0 and p.void[0] - rad - 1.1 < x[0] < p.void[1] + rad + 1.1:
        return False
    if p.shape != 'ring':
        return True
    if k != 2:
        return False
    t = math.hypot(x[0] - p.c[0], x[1] - p.c[1])
    return p.bore / 2 + rad + 0.6 <= t <= p.size[0] / 2 - rad - 0.6


def seg_ok(holes, k, sgn, p0, depth, rad):
    """New cylindrical cut against holes already in the same part (sampled segments)."""
    a = p0
    b = p0[:]
    b[k] += sgn * depth
    for h in holes:
        c = h['p']
        e = c[:]
        e[h['k']] += h['s'] * h['depth']
        need = rad + h['r'] + 0.8
        lo1, hi1 = [min(x, y) for x, y in zip(a, b)], [max(x, y) for x, y in zip(a, b)]
        lo2, hi2 = [min(x, y) for x, y in zip(c, e)], [max(x, y) for x, y in zip(c, e)]
        d2 = sum(
            max(0, l2 - h1, l1 - h2) ** 2 for l1, h1, l2, h2 in zip(lo1, hi1, lo2, hi2)
        )  # exact for axis-parallel segments
        if d2 < need * need:
            return False
    return True


RES = (
    {}
)  # holes that the units made here (Units/, Slides/own) need in a part of the machine: {part id: holes}. No other screw may cross them


def rod_end(p, k):
    """Is a joint along k on the rod end of a small actuator? That end has one thread M4 and no flange."""
    return p.mat == 'bought' and bool(re.search(r'actuator-?\d*$', p.name)) and p.size[k] == max(p.size)


def screw_options(a, b, info, load, nonstruct, others):
    """All geometrically valid screw joints for the pair, strongest first. others = list of parts, for proud-head clash."""
    _, k, sg, gap, o, r, span = info
    out = []
    res = (
        (lambda p: []) if RES.get('away', set()) & {a.id, b.id} else (lambda p: RES.get(p.id, []))
    )  # a joint of a replaced part is not made at all
    for head, thr, s in ((b, a, sg), (a, b, -sg)):  # s = outward direction from the thread part through the head part
        if head.name.startswith('Land ') and 'Strain bridge' in head.name:
            continue  # screwed from below, so the whole top face is left for the bond
        if head.mat in ('glass', 'rubber') or thr.mat in ('glass', 'rubber', 'pcb') or thr.mat not in ENGAGE:
            continue
        rr = shrink(thr, k, o, shrink(head, k, o, r))
        sp = [u - l for l, u in rr]
        if min(sp) <= 0:
            continue
        th, tt = head.size[k], thr.size[k]
        if rod_end(head, k):
            continue
        inner = (
            (head.hi[k] - thr.hi[k] if s > 0 else thr.lo[k] - head.lo[k])
            if thr.ax >= 0 and thr.ax != k and thr.mat == 'steel' and head.shape == 'box'
            else th
        )
        if 0.5 < inner < th - 0.5 and head.lo[k] < thr.c[k] < head.hi[k]:
            th = inner  # a pin inside its bore: the head sits between the outer face and the pin
        for d in (8, 6, 5, 4, 3, 2.5, 2):
            As, clr, tap, hd, hh, cb = SCREW[d]
            if rod_end(thr, k) and d != 4:
                continue
            if d >= 8 and load < 2000 and max(sp) < 120:
                continue
            if d >= 6 and min(th, tt) < 5:
                continue
            inset = max(1.25 * d, clr / 2 + 1.0) if d > 2.5 else clr / 2 + 1.0
            if min(sp) < 2 * inset:
                continue
            e = ENGAGE[thr.mat] * d
            if tt < e:
                if tt < 0.8 * d or thr.mat == 'acetal':
                    continue
                e = tt
            styles = []
            seat = max(1.0 * d if head.mat != 'acetal' else 1.5 * d, 1.5)
            if head.mat == 'bought':
                styles.append(('vendor flange', 0.0, min(th, max(4.0, d))))
            else:
                if th >= hh + seat and head.mat != 'pc':
                    styles.append(
                        (
                            'counterbore',
                            max(hh + 0.3, min(th - max(seat, 3 * d), 200 if head.payload and thr.payload else 110)),
                            None,
                        )
                    )
                if th >= 0.62 * d + 0.4 and head.mat != 'pc':
                    styles.append(('countersunk', 0.62 * d, None))
                if th >= 0.8:
                    styles.append(('pan head', 0.0, None))
            for style, cbd, vend in styles:
                grip = (vend if vend else th - (cbd if style == 'counterbore' else 0)) + max(gap, 0)
                if cbd > 110:
                    continue
                L = next((x for x in LENGTHS if LONGEST[d] >= x >= grip + e - 0.01), None)
                if L is None:
                    continue
                eng = L - grip
                depth = min(tt, eng + (0.5 * d if thr.mat != 'bought' else 0))
                if eng > tt + 0.01:
                    behind = thr.lo[k] if s > 0 else thr.hi[k]  # screw may only protrude into free space
                    L2 = [x for x in LENGTHS if grip + 0.8 * e <= x <= min(grip + tt, LONGEST[d])]
                    if L2:
                        L = L2[-1]
                        eng = L - grip
                        depth = tt
                    else:
                        continue
                Fv = 0.6 * 450 * As
                wash = math.pi / 4 * ((2.1 * d) ** 2 - clr**2)
                if 'acetal' in (head.mat, thr.mat) or head.mat in ('pcb', 'g10', 'pc'):
                    Fv = min(Fv, (15 if head.mat == 'pc' else 25) * wash)
                strip = SHEAR[thr.mat] * math.pi * d * eng * 0.5
                Fv = min(Fv, strip / SF_THREAD)
                each = MU * Fv  # friction only. Light plastic parts may bear on the screw shank instead
                if load <= 60 and {head.mat, thr.mat} & {'acetal', 'g10', 'pcb', 'pc'}:
                    each = max(
                        each, min(20 * d * min(th - (cbd if style == 'counterbore' else 0), eng), 0.3 * 800 * As)
                    )
                if 'Drawer post' in head.name + thr.name:
                    each = max(each, 0.3 * 800 * As)  # a static standoff may bear on its screw shank
                need = max(1, math.ceil(SF_SLIP * load / each))
                # two hardened dowels may carry the shear on structural joints; screws then only clamp (slip SF >= 0.5)
                dow = 0
                fits = [p for p in pattern(rr, d, inset, load) if len(p) >= need]
                if (
                    not fits
                    and not nonstruct
                    and min(sp) >= 14
                    and head.mat in ('steel', 'aluminium', 'bought')
                    and thr.mat in ('steel', 'aluminium', 'bought')
                    and d >= 4
                ):
                    dd = min(8, max(4, d))
                    bear = min(160 if 'aluminium' in (head.mat, thr.mat) else 250, 250) * dd * min(1.5 * dd, th / 2, tt)
                    if 2 * min(0.6 * 600 * math.pi * dd * dd / 4, bear) >= SF_SLIP * load:
                        dow = dd
                        need = max(2, math.ceil(0.5 * load / (MU * Fv)))
                ringp = head if head.shape == 'ring' else thr if thr.shape == 'ring' else None

                def patterns():
                    if ringp is None or k != 2:
                        return pattern(rr, d, inset, load)
                    pc = (ringp.bore + ringp.size[0]) / 4  # bolt circle in the middle of the wall
                    c = [
                        [
                            (
                                ringp.c[0] + pc * math.cos(t0 + 2 * math.pi * i / nn),
                                ringp.c[1] + pc * math.sin(t0 + 2 * math.pi * i / nn),
                            )
                            for i in range(nn)
                        ]
                        for nn in (4, 3, 2, 1)
                        for t0 in (math.pi / 4, 0, math.pi / 2, math.pi)
                    ]
                    return [
                        q
                        for q in c
                        if all(
                            rr[0][0] + clr / 2 <= x <= rr[0][1] - clr / 2
                            and rr[1][0] + clr / 2 <= y <= rr[1][1] - clr / 2
                            for x, y in q
                        )
                    ]

                pats = [p for p in patterns() if len(p) >= need]
                if 'Drawer post' not in head.name + thr.name and any(
                    p.name.startswith(('Interface', 'Nest spacer')) for p in (head, thr)
                ):  # leave the post positions free
                    po = [
                        q
                        for q in others
                        if q.name.startswith('Drawer post')
                        and max(abs(q.c[2] - head.c[2]), abs(q.c[2] - thr.c[2])) < 130
                    ]
                    pats = [
                        p
                        for p in pats
                        if all(max(abs(x - q.c[o[0]]), abs(y - q.c[o[1]])) > 9 for x, y in p for q in po)
                    ]
                if 'golden bridge' in (head.name, thr.name):
                    pats = [
                        p for p in pats if d <= 3 and all(abs(y - head.c[o[1]]) < 3 for x, y in p)
                    ]  # contact rows fill these boards, see boards.py
                if 'Contact board 0' in (head.name, thr.name):
                    pats = [
                        p for p in pats if all(abs(x - head.c[o[0]] - 18 * i) > 5 for x, y in p for i in range(-2, 3))
                    ]
                face = head.hi[k] if s > 0 else head.lo[k]
                tface = thr.hi[k] if s > 0 else thr.lo[k]
                for pts in pats:
                    ok = True
                    H = []
                    T = []
                    for x, y in pts:
                        p = [0, 0, 0]
                        p[o[0]], p[o[1]] = x, y
                        rad = cb / 2 if style == 'counterbore' else hd / 2
                        if (
                            head.mat != 'bought'
                            and head.shape == 'box'
                            and any(p[i] - rad < head.lo[i] + 0.3 or p[i] + rad > head.hi[i] - 0.3 for i in o)
                        ):
                            ok = False
                            break
                        q = p[:]
                        q[k] = face
                        t = p[:]
                        t[k] = tface
                        if not ring_ok(
                            head,
                            k,
                            q,
                            max(clr, cb if style == 'counterbore' else 2 * d if style == 'countersunk' else clr) / 2,
                        ) or not ring_ok(thr, k, t, d / 2):
                            ok = False
                            break
                        if head.mat != 'bought':
                            if style == 'counterbore':
                                if not seg_ok(head.holes + H + res(head), k, -s, q, cbd, cb / 2):
                                    ok = False
                                    break
                            if not seg_ok(head.holes + H + res(head), k, -s, q, th, clr / 2):
                                ok = False
                                break
                            H.append(
                                dict(
                                    p=q,
                                    k=k,
                                    s=-s,
                                    depth=th,
                                    r=(cb / 2 if style == 'counterbore' and cbd > th * 0.5 else clr / 2),
                                    d=clr,
                                    kind='clearance',
                                    style=style,
                                    cb=cb if style == 'counterbore' else (2 * d if style == 'countersunk' else 0),
                                    cbd=cbd,
                                    M=d,
                                )
                            )
                        if thr.mat != 'bought':
                            if not seg_ok(thr.holes + T + res(thr), k, -s, t, depth, d / 2):
                                ok = False
                                break
                            T.append(
                                dict(
                                    p=t,
                                    k=k,
                                    s=-s,
                                    depth=depth,
                                    r=d / 2,
                                    d=tap,
                                    kind='tapped',
                                    M=d,
                                    thread=min(eng, depth),
                                    through=depth >= tt - 0.01,
                                )
                            )
                    if ok:
                        for rp in (head, thr):
                            if (
                                rp.ax >= 0
                                and rp.ax != k
                                and 'Mill a flat 0.6 dia wide at each cross-drilled screw' not in rp.note
                            ):
                                rp.note.append('Mill a flat 0.6 dia wide at each cross-drilled screw')
                        cap = len(pts) * each
                        if dow:
                            cap = 2 * min(0.6 * 600 * math.pi * dow * dow / 4, bear)
                        out.append(
                            dict(
                                type='screw',
                                head=head.id,
                                thread=thr.id,
                                M=d,
                                L=L,
                                n=len(pts),
                                style=style,
                                axis=k,
                                dir=s,
                                pts=[(x, y) for x, y in pts],
                                o=o,
                                face=face,
                                dowel=dow,
                                Fv=round(Fv),
                                proud=hh if style in ('pan head', 'vendor flange') else 0,
                                cap=cap,
                                SF=cap / max(load, 1e-6),
                                H=H,
                                T=T,
                                washer=2.1 * d,
                                headd=hd,
                            )
                        )
                        break
                if out and out[-1]['M'] == d and out[-1]['head'] == head.id and out[-1]['style'] == style:
                    break
    ideal = 6 if load > 1000 else 5 if load > 300 else 4
    out.sort(key=lambda q: (q['SF'] < SF_SLIP, q['style'] == 'pan head', abs(q['M'] - ideal), -q['n']))
    keep = []
    for q in out:
        if sum(x['head'] == q['head'] for x in keep) < 5:
            keep.append(q)
    return keep


def tool_boxes(q, parts):
    """Driver envelope outside the head for every screw."""
    out = []
    for x, y in q['pts']:
        lo = [0, 0, 0]
        hi = [0, 0, 0]
        w = q['headd'] / 2 + 0.5
        lo[q['o'][0]], hi[q['o'][0]] = x - w, x + w
        lo[q['o'][1]], hi[q['o'][1]] = y - w, y + w
        a, b = q['face'], q['face'] + q['dir'] * KEY
        lo[q['axis']], hi[q['axis']] = min(a, b), max(a, b)
        out.append((lo, hi))
    return out


GUIDE = re.compile(r'rail|runner|way|guide|track|shoe|slide|stage|carriage|truck', re.I)


def load_inputs():
    g = json.loads((HERE / 'data/source.json').read_text())
    force = {x['key']: float(x['force']) for x in rd(FAC / 'R3/final/forces.csv')} | {
        l['key']: l['N'] for q in g.values() for l in q['links'] if 'N' in l
    }
    proc = collections.Counter()
    with open(FAC / 'R51/parts/events.csv', encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            v = float(x['force150_N'] or 0)
            proc[x['owner']] = max(proc[x['owner']], v)
    return g, force, dict(proc)


NONSTRUCT = re.compile(
    r'sensor|camera|probe|reader|switch|imager|laser|optic|label|strobe|light|flag|stripe|eye|code|rfid|vision|fiducial|target|encoder|scale|gauge|monitor|witness|shield|guard|cover|lid|window|pane|cable|harness|plug|connector|board|bridge [abc]\b|cpu|sample|coupon|article|work|dummy|bag|parcel|tote|carton|wire',
    re.I,
)

# Study splits that are one purchased item
SETS = [
    ('A-Service-holder', r'^spring lock(old|new)(-?1) wall', r'^shoe(old|new)(-?1)$', 'spring plunger with nose'),
    ('C-Receiver-adapter', r'^spring(\d)\d$', r'^spring(\d)\d$', 'spring contact strip'),
]
# One-at-a-time decisions where the study geometry had no workable joint
DECIDE = {
    ('N12', 'RGuideShoe'): (
        'mat',
        'aluminium',
        'Acetal cannot hold the 2.1 kN design load on 50 x 15 mm. Hard-anodised 6082 shoe with a bonded 2 mm acetal wear strip.',
    ),
    ('N12', 'LGuideShoe'): ('mat', 'aluminium', 'Matches RGuideShoe.'),
    ('C-Dry-pattern-bench', 'scribe'): (
        'fit',
        'clampbar',
        '0.2 mm blade held in a slot by a clamp bar and two M2 screws, set to depth on a gauge.',
    ),
    ('N07', 'guillotine'): (
        'fit',
        'clampbar',
        '2 mm blade held by a 5 mm steel clamp bar and two M3 screws in the drive slide.',
    ),
    ('L-Issue-rack', 'overhang'): (
        'fit',
        'solid',
        'Bridge and overhang cut from one 6082 billet. A 4 mm contact strip cannot carry 1.6 kN.',
    ),
}

# Load paths the study never had
EXTRA = [
    (
        'N16',
        'Pressure servo',
        'Print rail',
        'The print head was carried only by the foil. Bolt its servo to the print rail carriage.',
    )
]

BORE = json.loads((FAC / 'R3/Handoff/cuts.json').read_text())


def build(m, src, force, proc):
    parts = {p['id']: Part(p) for p in src['parts']}
    log = []
    for p in parts.values():
        if m == 'FRAME' and p.name == 'Deck beam':
            gap = json.loads((HERE / 'inputs/changes.json').read_text())['deck_beam_gap']
            p.void = [p.lo[0] + v for v in gap]
        if p.shape == 'ring':
            p.bore = BORE.get(m + '_' + p.id, {}).get('dia', p.size[0] * 0.6)
    unit_of = {}
    groups = collections.defaultdict(list)
    for p in parts.values():
        w = re.match(r'^(.*) wall ?[1-9]$', p.name)
        groups['W:' + w.group(1) if w and p.mat == 'bought' else p.id].append(p.id)
    par = {i: i for i in parts}

    def find(i):
        while par[i] != i:
            i = par[i]
        return i

    def join(a, b):
        a, b = find(a), find(b)
        if a != b:
            par[max(a, b)] = min(a, b)

    for k, v in groups.items():
        for i in v[1:]:
            join(v[0], i)
        if len(v) > 1:
            log.append(f'{len(v)} envelope walls become one purchased unit: {k[2:]}')
    motion = []
    fixed = []
    links = list(src['links'])
    for mod, x, y, why in EXTRA:
        if mod == m:
            ids = [next(p.id for p in parts.values() if p.name == n) for n in (x, y)]
            links.append(dict(parts=ids, kind='rebated flange', key=f'{m}-ADD-{ids[0]}-{ids[1]}', axis=None))
            log.append(f'{x} + {y}: {why}')
    for l in links:
        a, b = (parts[i] for i in l['parts'])
        if l['kind'] == 'same unit':
            join(a.id, b.id)
            log.append(f'{a.name} + {b.name}: one purchased item')
            continue
        if l['kind'].startswith(('slide', 'spin', 'opposed')):
            motion.append(l)
            if (
                l['kind'].startswith('slide')
                and a.shape == b.shape == 'box'
                and all(p.mat in ('steel', 'bought') for p in (a, b))
                and GUIDE.search(a.name)
                and GUIDE.search(b.name)
                and 'steel' in (a.mat, b.mat)
            ):
                for p in (a, b):
                    if p.mat == 'steel' and not made_here(m, p.name):
                        p.mat = 'bought'
                        p.family = 'linear guide'
                        p.note.append('purchased matched guide, was fabricated')
                join(a.id, b.id)
                a.slides.add(b.id)
                b.slides.add(a.id)
                log.append(f'{a.name} + {b.name}: purchased matched linear guide set')
            elif l['kind'].startswith('slide') and a.mat == b.mat == 'bought':
                join(a.id, b.id)
                a.slides.add(b.id)
                b.slides.add(a.id)
            elif l['kind'].startswith('spin') and (a.mat == 'bought') != (b.mat == 'bought'):
                pass
        else:
            fixed.append(l)
    stem = lambda n: re.sub(r'-?\d+$|^[LR](?=[A-Z])', '', n)
    rails = {(stem(p.name), tuple(sorted(p.size))) for p in parts.values() if p.family == 'linear guide'}
    for p in parts.values():
        if (
            p.mat == 'steel'
            and (m, p.name) != ('N03', 'shoe1')
            and not made_here(m, p.name)
            and (stem(p.name), tuple(sorted(p.size))) in rails
        ):
            p.mat = 'bought'
            p.family = 'linear guide'
            p.note.append('second rail of a purchased matched pair')
            log.append(f'{p.name}: bought with its matching rail')
    for mod, r1, r2, what in SETS:
        if mod != m:
            continue
        A = [(re.match(r1, p.name), p) for p in parts.values()]
        B_ = [(re.match(r2, p.name), p) for p in parts.values()]
        for x, p in A:
            for y, q in B_:
                if x and y and p is not q and x.groups()[:2] == y.groups()[:2]:
                    p.mat = 'bought'
                    q.mat = 'bought'
                    q.family = what
                    if find(p.id) != find(q.id):
                        join(p.id, q.id)
                        log.append(f'{p.name} + {q.name}: one purchased {what}')
    for (mod, nm), (kind, val, why) in DECIDE.items():
        for p in parts.values():
            if mod == m and nm in p.name:
                if kind == 'mat':
                    if p.mat in RHO and val in RHO:  # the weight of the list follows the material
                        p.kg *= RHO[val] / RHO[p.mat]
                    p.mat = val
                else:
                    p.fit = val
                if why not in p.note:
                    p.note.append(why)
        if mod == m:
            log.append(f'{nm}: {why}')
    return parts, par, find, join, fixed, motion, log


def swept(boxes, k, sg, far=4000):
    out = []
    for lo, hi in boxes:
        lo, hi = lo[:], hi[:]
        if sg > 0:
            hi[k] += far
        else:
            lo[k] -= far
        out.append((lo, hi))
    return out


def shift(boxes, k, d):
    return [
        ([v + (d if i == k else 0) for i, v in enumerate(lo)], [v + (d if i == k else 0) for i, v in enumerate(hi)])
        for lo, hi in boxes
    ]


def clash(A, B):
    if len(A) * len(B) < 60 and not isinstance(B, np.ndarray):
        return any(hit(a[0], a[1], b[0], b[1]) for a in A for b in B)
    a, b = np.asarray(A, float), np.asarray(B, float)
    if not len(b) or not len(a):
        return False
    return bool(((a[:, None, 0] < b[None, :, 1] - EPS) & (b[None, :, 0] < a[:, None, 1] - EPS)).all(2).any())


def inflate(boxes, e):
    return [([v + e for v in lo], [v - e for v in hi]) for lo, hi in boxes]


DIRS = [(2, 1), (1, -1), (1, 1), (0, 1), (0, -1), (2, -1)]


def way_out(bx, rest, only=None, least=0):
    """Straight withdrawal, or a short lift followed by a straight withdrawal. rest = list of box lists already overlapping pairs removed."""
    rest = (
        rest
        if isinstance(rest, list) and rest and isinstance(rest[0], np.ndarray)
        else [np.asarray([b for r in rest for b in r], float).reshape(-1, 2, 3)]
    )
    D1 = DIRS if only is None else [only]
    for k, sg in D1:
        if not any(clash(swept(bx, k, sg), r) for r in rest):
            return [(k, sg, 0)]
    for k, sg in D1:
        for d in [v for v in (3, 12, 30, 80, 160) if v >= least]:
            far = [
                (
                    [min(a, a + (sg * d if i == k else 0)) for i, a in enumerate(lo)],
                    [max(a, a + (sg * d if i == k else 0)) for i, a in enumerate(hi)],
                )
                for lo, hi in bx
            ]
            if any(clash(far, r) for r in rest):
                break
            m = shift(bx, k, sg * d)
            for k2, s2 in DIRS:
                if k2 != k and not any(clash(swept(m, k2, s2), r) for r in rest):
                    return [(k, sg, d), (k2, s2, 0)]
    return None


HOLD = dict(
    steel=8.0, aluminium=8.0, copper=8.0, g10=5.0, acetal=1.0, rubber=1.0
)  # shear on a reamed bore with retaining compound or interference, MPa
STUD = [(12, 4), (20, 5), (30, 8), (1e9, 12)]


def embed(a, b, j):
    """Real seat for a round part: a reamed bore in the host and, where the study only touched, a longer pin. Returns the option or None."""
    rnd = [p for p in (a, b) if p.ax >= 0]
    if not rnd:
        return None
    pin = min(rnd, key=lambda p: p.size[(p.ax + 1) % 3])
    host = b if pin is a else a
    k = pin.ax
    o = [i for i in range(3) if i != k]
    d = pin.size[o[0]]
    if host.shape == 'ring' and k != 2:
        return None
    if any(not host.lo[i] + 0.2 < pin.c[i] < host.hi[i] - 0.2 for i in o):
        return None
    up = pin.c[k] > host.c[k]
    face = host.hi[k] if up else host.lo[k]
    end = pin.lo[k] if up else pin.hi[k]
    depth = (face - end) * (1 if up else -1)
    s = -1 if up else 1
    if depth < -0.5:
        return None
    if {'pcb'} & {a.mat, b.mat}:
        return dict(type='soldered', n=0, SF=5.0, axis=k)
    if a.mat == b.mat == 'bought':
        return dict(type='vendor coupling', n=0, SF=5.0, axis=k)
    wall = min(min(pin.c[i] - host.lo[i], host.hi[i] - pin.c[i]) for i in o) - 0.8
    if 'bought' in (a.mat, b.mat):
        M = next(m for lim, m in STUD if d <= lim) if d > 5 else 2 if d < 4 else 2.5
        eng = 1.5 * M
        cap = 0.5 * 140 * math.pi * M * eng / 2
        p = pin.c[:]
        p[k] = face
        if host.mat == 'bought':
            return dict(
                type='threaded stud',
                n=0,
                SF=round(cap / j['load'], 1),
                axis=k,
                S=[dict(p=p, k=k, s=s, depth=eng, r=M / 2, d=M, kind='stud', M=M)],
                pin=pin.id,
                host=host.id,
                away=-s,
                e=eng,
            )
        t = host.size[k]
        tap = SCREW[M][2] if M in SCREW else 10.2
        eng = min(eng, t)
        if t < 0.6 * M or wall < M / 2 or host.mat not in SHEAR:
            return None
        h = dict(
            p=p,
            k=k,
            s=s,
            depth=min(t, eng + 0.5 * M),
            r=M / 2,
            d=tap,
            kind='tapped',
            M=M,
            thread=eng,
            through=eng + 0.5 * M >= t,
        )
        if not seg_ok(host.holes, k, s, p, h['depth'], M / 2) or not ring_ok(host, k, p, M / 2):
            return None
        return dict(
            type='threaded stud',
            n=0,
            SF=round(0.5 * SHEAR[host.mat] * math.pi * M * eng / 2 / j['load'], 1),
            axis=k,
            HH=[h],
            pin=pin.id,
            host=host.id,
            away=-s,
            e=eng,
        )
    if host.mat not in HOLD or pin.mat not in FAB:
        return None
    if depth > 0.5:
        ds, e, new = d, min(depth, host.size[k]), 0
    else:
        ds = d if d <= 10 else min(0.6 * d, 20)
        ds = min(ds, 2 * wall)
        e = new = min(1.5 * ds, host.size[k], 25)
    if ds < 1 or ds / 2 > wall or e < min(0.5 * ds, 1.5):
        return None
    p = pin.c[:]
    p[k] = face
    h = dict(
        p=p, k=k, s=s, depth=e, r=ds / 2, d=round(ds, 2), kind='reamed', M=0, thread=0, through=e >= host.size[k] - 0.01
    )
    if not seg_ok(host.holes, k, s, p, e, ds / 2) or not ring_ok(host, k, p, ds / 2):
        return None
    SF = round(min(HOLD[host.mat], HOLD.get(pin.mat, 8)) * math.pi * ds * e / j['load'], 1)
    return dict(
        type='press spigot' if new else 'shaft fit',
        n=0,
        SF=SF,
        axis=k,
        HH=[h],
        S=[dict(p=p, k=k, s=s, depth=e, r=ds / 2, d=round(ds, 2), kind='spigot', M=0)] if new else [],
        pin=pin.id,
        host=host.id,
        away=-s,
        e=e,
    )


BALL = {
    4: ('MR104ZZ', 10, 4),
    5: ('MR115ZZ', 11, 4),
    6: ('686ZZ', 13, 5),
    7: ('687ZZ', 14, 5),
    8: ('688ZZ', 16, 5),
    10: ('61800-2Z', 19, 5),
    12: ('61801-2Z', 21, 5),
    15: ('61802-2Z', 24, 5),
    20: ('61804-2Z', 32, 7),
}


def roller(a, b):
    """Shaft running in a purchased ball bearing pressed into its host."""
    rnd = [p for p in (a, b) if p.ax >= 0 and p.mat == 'steel']
    if not rnd:
        return None
    pin = min(rnd, key=lambda p: p.size[(p.ax + 1) % 3])
    host = b if pin is a else a
    k = pin.ax
    o = [i for i in range(3) if i != k]
    d = pin.size[o[0]]
    if host.shape != 'box' or host.mat not in ('aluminium', 'steel', 'acetal'):
        return None
    sh = max((q for q in BALL if q <= d + 0.01), default=0)
    if not sh or any(not host.lo[i] < pin.c[i] < host.hi[i] for i in o):
        return None
    code, D, w = BALL[sh] if not pin.name.startswith('Line shaft') else ('6002-2RS', 32, 9)
    up = pin.c[k] > host.c[k]
    face = host.hi[k] if up else host.lo[k]
    if (
        host.size[k] < w + 1
        or min(min(pin.c[i] - host.lo[i], host.hi[i] - pin.c[i]) for i in o) < D / 2 + 1.5
        or abs((pin.lo[k] if up else pin.hi[k]) - face) > 0.5
        and not (abs(d - sh) < 0.05 and pin.lo[k] <= host.lo[k] + 0.5 and pin.hi[k] >= host.hi[k] - 0.5)
    ):
        return None  # ends at the plate, or runs through it at full size
    p = pin.c[:]
    p[k] = face
    s = -1 if up else 1
    if not seg_ok(host.holes, k, s, p, w, D / 2):
        return None
    return dict(
        type='ball bearing',
        n=0,
        SF=5,
        axis=k,
        fit=code,
        HH=[dict(p=p, k=k, s=s, depth=w, r=D / 2, d=D, kind='bearing bore', M=0, thread=0, through=False)],
        S=[dict(p=p, k=k, s=s, depth=w, r=sh / 2, d=sh, kind='spigot', M=0)],
        pin=pin.id,
        host=host.id,
        away=-s,
        e=w,
    )


def shank(a, b, j):
    """Shank of a purchased pin or plunger in a made part, or a turned end in a purchased hollow shaft."""
    kind, dim = j['seat'].split(' ')
    d, dep = (float(v) for v in dim.split('x'))
    pin = next((p for p in (a, b) if (p.mat == 'bought') == (kind != 'hollow')), None)
    if not pin or a.mat == b.mat:
        return None
    host = b if pin is a else a
    k = min(range(3), key=lambda i: abs(max(pin.lo[i] - host.hi[i], host.lo[i] - pin.hi[i])))
    up = pin.c[k] > host.c[k]
    p = pin.c[:]
    s = -1 if up else 1
    if kind == 'thread':
        c = [q for q in j['unit'] if q.id != pin.id] + [pin]
        p = [(min(q.lo[i] for q in c) + max(q.hi[i] for q in c)) / 2 for i in range(3)]
    p[k] = (pin.lo[k] if up else pin.hi[k]) if kind == 'hollow' else host.hi[k] if up else host.lo[k]
    if kind == 'hollow':
        T = 0.5 * 90 * math.pi * d**3 / 16 / 1000
        return dict(
            type='keyed shaft end',
            n=0,
            SF=round(max(2, T / 5), 1),
            axis=k,
            S=[dict(p=p, k=k, s=s, depth=dep, r=d / 2, d=d, kind='spigot', M=0)],
            pin=pin.id,
            host=host.id,
            away=-s,
            e=dep,
            torque_Nm=round(T, 1),
        )
    h = dict(
        p=p,
        k=k,
        s=s,
        depth=min(dep, host.size[k]),
        r=d / 2,
        d=d if kind == 'shank' else SCREW[int(d)][2],
        kind='reamed' if kind == 'shank' else 'tapped',
        M=0 if kind == 'shank' else int(d),
        thread=0 if kind == 'shank' else min(dep, host.size[k]),
        through=dep >= host.size[k],
    )
    if (
        not seg_ok(host.holes, k, s, p, h['depth'], d / 2)
        or min(min(p[i] - host.lo[i], host.hi[i] - p[i]) for i in range(3) if i != k) < d / 2 + 1
    ):
        return None
    return dict(
        type='pressed shank' if kind == 'shank' else 'threaded body',
        n=0,
        SF=round(8.0 * math.pi * d * h['depth'] / j['load'], 1),
        axis=k,
        HH=[h],
        pin=pin.id,
        host=host.id,
        away=-s,
        e=h['depth'],
    )


def coax2(a, b):
    return any(sum(abs(a.c[i] - b.c[i]) < 0.3 for i in o) == 2 for o in ((0, 1), (0, 2), (1, 2))) and hit(
        a.lo, a.hi, b.lo, b.hi
    )


def output(a, b, j, rv):
    """Moving rod of a purchased actuator into a tapped end of the driven part."""
    pin = next((p for p in (a, b) if p.mat in SHEAR and p.mat != 'bought'), None)
    host = next((p for p in (a, b) if p.mat == 'bought'), None)
    if not pin or not host or pin.shape == 'ring':
        return None
    k = pin.ax if pin.ax >= 0 else rv.index(max(rv)) if isinstance(rv, list) else -1
    if k < 0:
        return None
    o = [i for i in range(3) if i != k]
    if any(
        not pin.lo[i] - 6 < host.c[i] < pin.hi[i] + 6 and not host.lo[i] < pin.c[i] < host.hi[i] for i in o
    ) and not all(pin.lo[i] - 40 < host.c[i] < pin.hi[i] + 40 for i in o):
        return None
    up = pin.c[k] > host.c[k]
    M = max((q for q in (2, 2.5, 3, 4, 5, 6, 8) if q <= 0.5 * min(pin.size[i] for i in o)), default=0)
    if not M or pin.size[k] < 2.2 * M:
        return None
    p = pin.c[:]
    p[k] = pin.lo[k] if up else pin.hi[k]
    s = 1 if up else -1
    dep = 2 * M
    if not seg_ok(pin.holes, k, s, p, dep, M / 2):
        return None
    return dict(
        type='actuator rod',
        n=0,
        SF=round(0.5 * SHEAR[pin.mat] * math.pi * M * 1.5 * M / 2 / j['load'], 1),
        axis=k,
        HH=[dict(p=p, k=k, s=s, depth=dep, r=M / 2, d=SCREW[M][2], kind='tapped', M=M, thread=1.5 * M, through=False)],
        pin=pin.id,
        host=pin.id,
        away=s,
        e=2 * M,
    )


ACTU = re.compile(
    r'servo|motor|drive|driven|belt|screw|stage|lift|ram|cylinder|slide|way|rail|guide|track|wedge|cascade|toggle|conveyor|spindle|chuck|gripper|press|column|plunge|feed|payoff|jack|coupler|shutter|expander|solenoid|pinion|applicator|indexer|capstan|bearing|cassette|actuator|worm|wrist|head|theta|servo|truck|runner|carriage|follower|cam',
    re.I,
)
STILL = re.compile(
    r'sensor|switch|probe|eye|camera|scale|reader|rail shoe|board|pcb|connector|catch|magnet|baffle|wall|clear beam|sill|load ?cell|gauge|laser|cable guide|leak|button|tape|dummy|liner|bin|lamp|light|scan',
    re.I,
)


def solve(args):
    """Parts that end up as one machined piece are one body from the start, so repeat until no new pair is merged."""
    if args[0] == 'FRAME':
        return solve_once(args)
    whole = {}
    for _ in range(8):
        r = solve_once(args, whole)
        more = {
            j['key']: (j['a'], j['b'])
            for j in r['joints']
            if j.get('joint', {}).get('type') == 'one piece' and j['key'] not in whole
        }
        if not more:
            return r
        whole.update(more)
    raise RuntimeError(args[0] + ': pieces keep merging')


def solve_once(args, whole=()):
    m, src, force, proc = args
    parts, par, find, join, fixed, motion, log = build(m, src, force, proc)
    R_ = src.get('rel', {})
    freed = []
    RES.clear()
    if m != 'FRAME':
        import slidein

        RES.update(slidein.reserved(m, parts))

    def relv(a, b):
        return 0 if a.group == b.group else R_.get(f'{min(a.group, b.group)}|{max(a.group, b.group)}', 0)

    def rel(a, b):
        v = relv(a, b)
        return max(v) if isinstance(v, list) else v

    def mover(a, b):
        return any(
            p.mat == 'bought'
            and ACTU.search(p.name)
            and not (STILL.search(p.name) and not re.search('servo|motor|drive', p.name, re.I))
            for p in (a, b)
        )

    Fp = max(100.0, proc.get(m, 0))
    plist = list(parts.values())
    new = []
    J = []

    def info_for(a, b, l, f, moving=False):
        info = contact(a, b, l.get('axis') if l.get('axis') is not None else 2)
        ns = (
            bool(NONSTRUCT.search(a.name) or NONSTRUCT.search(b.name))
            or bool({a.mat, b.mat} & {'glass', 'rubber', 'pcb', 'copper'})
            or l['kind'] in ('detent seat', 'park clamp', 'stand-off clamp', 'clamp')
        )
        light = min(a.kg, b.kg) < 0.15
        load = max(5 * f, 10.0) + (0 if ns else (Fp if not light else 0.25 * Fp))
        j = dict(
            key=l['key'],
            a=a.id,
            b=b.id,
            kind=l['kind'],
            reaction_N=round(f, 3),
            load=load,
            ns=ns,
            info=info,
            moving=moving,
        )
        if info:
            j.update(axis=info[1], gap=round(info[3], 3), span=[round(x, 2) for x in info[6]])
        return j

    for l in sorted(fixed, key=lambda l: (l['kind'] != 'base flange', -force.get(l['key'], 0))):
        a, b = (parts[i] for i in l['parts'])
        if find(a.id) == find(b.id):
            continue
        mv = rel(a, b)
        if l['kind'] in ('bearing seat', 'probe seat') or l['kind'].startswith(('shank ', 'thread ', 'hollow ')):
            J.append(info_for(a, b, l, 2.0))
            J[-1].update(mv=mv, seat=l['kind'])
            continue
        if a.payload != b.payload or (a.payload and mv):
            freed.append(dict(a=a.id, b=b.id, why='work rests here', mm=mv))
            continue
        if mv and not mover(a, b):
            freed.append(dict(a=a.id, b=b.id, why='moving contact', mm=mv))
            continue
        J.append(info_for(a, b, l, force.get(l['key'], 0.0)))
        J[-1]['mv'] = mv
    for l in motion:
        a, b = (parts[i] for i in l['parts'])
        if find(a.id) == find(b.id):
            continue
        if a.payload != b.payload:
            freed.append(dict(a=a.id, b=b.id, why='work rests here', mm=rel(a, b)))
            continue
        if (a.mat == 'bought') != (b.mat == 'bought') and mover(a, b):
            J.append(info_for(a, b, l, force.get(l['key'], 0.0), True))
        else:
            j = info_for(a, b, l, force.get(l['key'], 0.0), True)
            j['bearing'] = True
            j['spin'] = l['kind'].startswith('spin')
            J.append(j)
    for a, b in (whole.values() if whole else ()):
        join(a, b)
    solid = [j for j in J if find(j['a']) == find(j['b'])]
    J = [j for j in J if find(j['a']) != find(j['b'])]  # inside one machined piece
    for j in solid:
        j['opt'] = []
        j['alt'] = []
        j['done'] = True
        j['joint'] = dict(type='one piece' if j['key'] in whole else 'contact land', n=0, SF=99)
    # methods available for every contact, independent of assembly order
    for j in J:
        if j.get('seat', '').startswith('thread'):
            j['unit'] = [p for i in (j['a'], j['b']) for p in plist if p.mat == 'bought' and find(p.id) == find(i)]
    for j in J:
        a, b = parts[j['a']], parts[j['b']]
        j['opt'] = []
        j['alt'] = []
        if a.payload and b.payload and j.get('bearing'):
            j['alt'] = [dict(type='workpiece', n=0, SF=99, fit='work held together, not a joint of the machine')]
            continue
        if j.get('seat') == 'probe seat':
            j['alt'] = [dict(type='probe seat', n=0, SF=11, fit='receptacle pressed in a 2.0 mm reamed bore')]
            continue
        if ' ' in j.get('seat', '') and j['seat'][-1].isdigit():
            q = shank(a, b, j)
            if q:
                j['alt'] = [dict(type='embed', n=0, SF=q['SF'])]
            continue
        if j.get('seat') == 'bearing seat' or j.get('spin'):
            if roller(a, b):
                j['alt'] = [dict(type='embed', n=0, SF=5)]
                j['roll'] = True
                continue
        if j.get('bearing'):
            apart = math.sqrt(sum(max(0, a.lo[i] - b.hi[i], b.lo[i] - a.hi[i]) ** 2 for i in range(3)))
            if apart > 1.5:
                continue  # a slide needs its two faces together
            area = j['span'][0] * j['span'][1] if 'span' in j else 0
            soft = {a.mat, b.mat} & {'acetal', 'g10', 'rubber', 'bought'}
            j['alt'] = [
                dict(
                    type='plain slide',
                    n=0,
                    SF=round(2.0 * max(area, 1) / max(j['load'], 1), 1),
                    fit='runs directly' if soft else '0.5 mm UHMW-PE slide tape in a 0.5 mm recess',
                )
            ]
            continue
        g = j.get('gap', 99)
        area = j['span'][0] * j['span'][1] if 'span' in j else 0
        if j['info'] and g <= 60:
            j['opt'] = 'screw'
        mv = j.get('mv') or j['moving']
        coax = a.ax >= 0 and a.ax == b.ax and all(abs(a.c[i] - b.c[i]) < 0.3 for i in range(3) if i != a.ax)
        if (
            a.mat == b.mat
            and a.mat in FAB
            and a.group == b.group
            and g <= 0.3
            and not mv
            and max(max(a.size), max(b.size)) < (150 if m == 'FRAME' else 720)
        ):
            j['alt'].insert(0 if coax else 99, dict(type='one piece', n=0, SF=99))
        if j.get('mv') or j['moving']:
            q = output(a, b, j, relv(a, b))
            if q:
                j['alt'].append(dict(type='embed', n=0, SF=q['SF']))
                j['out'] = relv(a, b)
        ro = next((p for p in (a, b) if p.shape == 'ring' and p.mat in ('rubber', 'bought')), None)
        if ro and coax2(a, b):
            j['alt'].append(dict(type='stretch fit', n=0, SF=3, fit='elastic ring on its shaft'))
        q = embed(a, b, j)
        if (
            q
            and q['SF'] >= SF_SLIP
            and (coax or not j['info'] or j.get('axis') == q['axis'] or q['type'] == 'shaft fit')
        ):
            j['alt'].insert(0 if q['type'] == 'shaft fit' else 99, dict(type='embed', n=0, SF=q['SF']))
        lo = min(BOND[a.mat], BOND[b.mat]) * area
        if g <= 0.5 and lo / SF_BOND >= j['load'] and not mv:
            j['alt'].append(dict(type='bond', n=0, SF=round(lo / j['load'], 1)))
        fit = a.fit or b.fit
        if fit == 'solid' and a.mat != b.mat:
            fit = ''
        if fit:
            j['alt'].insert(
                0,
                dict(
                    type={
                        'press': 'shaft fit',
                        'clevis': 'clevis pin',
                        'shoulder': 'shoulder screw',
                        'clampbar': 'clamp bar',
                        'solid': 'one piece',
                    }[fit],
                    n=0,
                    SF=5,
                    fit=fit,
                ),
            )
            j['opt'] = [] if fit != 'shoulder' else j['opt']
        j['alt'] = [q for q in j['alt'] if q['SF'] >= 1.0]
    for j in J:
        if m == 'C-Forge-verification' and {parts[j['a']].name, parts[j['b']].name} == {
            'socket plate web 4',
            'force cell',
        }:
            j['alt'] = [dict(type='bond', n=0, SF=9, fit='the whole 12 x 16 mm plate is glued on')]
        if not j['alt'] and not (
            j['opt'] == 'screw'
            and any(
                q['SF'] >= SF_SLIP
                for q in screw_options(parts[j['a']], parts[j['b']], j['info'], j['load'], j['ns'], plist)
            )
        ):
            j['nojoin'] = True
    # connected units (merged purchased envelopes) and a monotone disassembly: removing a unit never blocks another
    loose = {i for i, p in parts.items() if p.payload}
    units = {}
    for i in parts:
        units.setdefault(find(i), []).append(i)
    root = (
        find('B001')
        if 'B001' in parts and 'B001' not in loose
        else find(
            max(
                (p for p in parts.values() if not p.payload and (p.group == 'fixed' or 'B001' in loose)),
                key=lambda p: p.kg,
            ).id
        )
    )
    UB = {u: [b for i in v for b in parts[i].boxes()] for u, v in units.items()}
    over = {(u, v) for u, v in itertools.combinations(UB, 2) if clash(UB[u], UB[v])}
    over |= {(v, u) for u, v in over}
    LU = {u for u, v in units.items() if any(i in loose for i in v)}
    remain = set(units) - LU
    steps = []
    land = 0
    reasons = {}
    uj = collections.defaultdict(list)
    for j in J:
        uj[find(j['a'])].append(j)
        uj[find(j['b'])].append(j)

    def reach(sub):
        """Units still connected to the root without the set sub."""
        seen = {root}
        st = [root]
        while st:
            u = st.pop()
            for w in nbr[u]:
                if w in remain and w not in sub and w not in seen:
                    seen.add(w)
                    st.append(w)
        return seen

    UI = {u: n for n, u in enumerate(sorted(units))}
    BA = np.asarray([b for u in sorted(units) for b in UB[u]], float)
    BU = np.asarray([UI[u] for u in sorted(units) for _ in UB[u]])
    near = collections.defaultdict(set)
    for u, v in over:
        near[u].add(v)

    def attempt(sub, last=False):
        rest = sorted(remain - sub)
        sub = sorted(sub)
        bx = [b for u in sub for b in UB[u]]
        flag = np.zeros(len(UI), bool)
        flag[[UI[v] for v in rest]] = True
        live = BA[flag[BU]]
        for u in sub:
            for v in near[u]:
                flag[UI[v]] = False
        R = [BA[flag[BU]]]
        p = way_out(bx, R)
        if p is None:
            return None, 'no insertion path'
        js = [
            j
            for u in sub
            for j in uj[u]
            if not j.get('done')
            and ((find(j['a']) in sub) != (find(j['b']) in sub))
            and (find(j['a']) in rest or find(j['b']) in rest)
        ]
        if not js:
            return None, 'no joint to the remaining machine'
        kg = sum(parts[i].kg for u in sub for i in units[u])
        chosen = []
        deferred = []
        need = max(10.0, 5 * sum(j['reaction_N'] for j in js))
        structural = [j for j in js if not j['ns']] or js
        allrest = np.concatenate([live, np.asarray(bx, float)])
        axial = None
        for j in sorted(js, key=lambda j: (j['ns'], -j['load'])):
            a, b = parts[j['a']], parts[j['b']]
            q = None
            if j['opt'] == 'screw':
                sig = (len(a.holes), len(b.holes))
                if j.get('memo', (None,))[0] != sig:
                    j['memo'] = (
                        sig,
                        [c for c in screw_options(a, b, j['info'], j['load'], j['ns'], plist) if c['SF'] >= SF_SLIP],
                    )
                for c in j['memo'][1]:
                    if c['SF'] < SF_SLIP:
                        continue
                    # a carriage on its own rail is slid clear of the screw being driven
                    sl = {x for pid in (c['head'],) for x in parts[pid].slides}
                    ar = (
                        allrest
                        if not sl
                        else [b for v in rest + sub for i in units[v] if i not in sl for b in parts[i].boxes()]
                    )
                    if rod_end(
                        parts[c['thread']], c['axis']
                    ):  # its group is driven to where the screw is free: a hook turns with its head
                        ar = [
                            b
                            for v in rest + sub
                            for i in units[v]
                            if parts[i].group == parts[c['thread']].group
                            for b in parts[i].boxes()
                        ]
                    if not clash(inflate(tool_boxes(c, plist), 0.1), ar):
                        q = c
                        break
            for x in j['alt'] if q is None else []:
                if x['type'] == 'bond' and not j['ns'] and j['load'] > 100 and not last:
                    continue
                if x['type'] == 'embed':  # pins leave along their own axis
                    x = (
                        shank(a, b, j)
                        if ' ' in j.get('seat', '') and not j.get('roll')
                        else (
                            roller(a, b)
                            if j.get('roll')
                            else (output(a, b, j, j['out']) if 'out' in j else None) or embed(a, b, j)
                        )
                    )
                    if not x or x['SF'] < SF_SLIP:
                        continue
                    if 'away' in x:
                        sg = x['away'] if find(x['pin']) in sub else -x['away']
                        if axial and axial != (x['axis'], sg):
                            continue
                        p2 = way_out(bx, R, (x['axis'], sg), x['e'])
                        if p2 is None:
                            continue
                        p = p2
                        axial = (x['axis'], sg)
                q = x
                break
            if q is None:
                deferred.append(j)
                continue
            chosen.append((j, q))
            for h in q.get('H', []) + q.get('T', []) + q.get('HH', []) + q.get('S', []):
                h['key'] = j['key']
            if q.get('HH'):
                parts[q['host']].holes += q['HH']
                q.setdefault('fit', q['type'])
            if q.get('S'):
                parts[q['pin']].spigots += q['S']
            if q['type'] == 'screw':
                parts[q['head']].holes += q['H']
                parts[q['thread']].holes += q['T']
            if len(chosen) >= (3 if kg > 5 else 2):
                break
        if not chosen:
            return None, 'no accessible joint'
        return (p, js, chosen), ''

    groups = collections.defaultdict(set)
    for u, v in units.items():
        for i in v:
            groups[parts[i].group].add(u)

    def commit(u, sub, r):
        steps.append((u, set(sub), *r))
        for j in r[1]:
            j['done'] = True
            j['joint'] = dict(next((q for jj, q in r[2] if jj is j), dict(type='contact land', n=0)))

    def linked(x):
        x = set(x)
        a = next(iter(x))
        seen = {a}
        st = [a]
        while st:
            u = st.pop()
            for j in uj[u]:
                w = find(j['b']) if find(j['a']) == u else find(j['a'])
                if w in x and w not in seen and not j.get('done') and (j['opt'] == 'screw' or j['alt']):
                    seen.add(w)
                    st.append(w)
        return seen == x

    nbr = {}
    for u in units:
        nbr[u] = []
        for j in uj[u]:
            if not (j.get('dead') or j.get('nojoin')):
                w = find(j['b']) if find(j['a']) == u else find(j['a'])
                if w != u:
                    nbr[u].append(w)

    def cutpoints():
        """Units whose removal would leave something hanging (iterative Tarjan over the remaining joint graph)."""
        num = {root: 0}
        low = {root: 0}
        art = set()
        kids = 0
        n = 1

        def nb(u):
            return (w for w in nbr[u] if w in remain)

        st = [(root, None, nb(root))]
        while st:
            u, p, it = st[-1]
            for w in it:
                if w not in num:
                    num[w] = low[w] = n
                    n += 1
                    st.append((w, u, nb(w)))
                    break
                if w != p:
                    low[u] = min(low[u], num[w])
            else:
                st.pop()
                if st:
                    q = st[-1][0]
                    low[q] = min(low[q], low[u])
                    if q != root and low[u] >= num[q]:
                        art.add(q)
        return art, len(num)

    failed = {}

    def dismantle(rem, rt):
        """Remove units one at a time; when stuck lift out a sub-assembly and dismantle that on the bench. Returns units left."""
        nonlocal remain, root
        keep = remain, root
        remain, root = set(rem), rt
        left = {}
        while len(remain) > 1:
            cand = sorted(
                remain - {root}, key=lambda u: (-max(b[1][2] for b in UB[u]), min(parts[i].kg for i in units[u]), u)
            )
            hit_ = False
            art, size = cutpoints()
            big = len(remain) > 300
            for last in (False, True):
                for u in (
                    [u for u in cand if len(steps) - failed.get(u, -99) > 15]
                    + [u for u in cand if len(steps) - failed.get(u, -99) <= 15]
                    if big
                    else cand
                ):
                    if u in art or size != len(remain):
                        reasons[u] = 'holds other parts'
                        continue
                    r, w = attempt({u}, last)
                    if r is None:
                        reasons[u] = w
                        failed[u] = len(steps)
                        continue
                    commit(u, {u}, r)
                    remain.discard(u)
                    hit_ = True
                    break
                if hit_:
                    break
                opts = set()
                for u in (cand if len(remain) < 300 else sorted(art)):
                    x = remain - reach({u})
                    if 1 < len(x) < len(remain) and linked(x):
                        opts.add(frozenset(x))
                for gs in (groups[k] for k in sorted(groups)):
                    x = (gs & remain) - {root}
                    if 1 < len(x) < len(remain) - 1 and linked(x) and len(reach(x)) == len(remain) - len(x):
                        opts.add(frozenset(x))
                for j in (J if len(remain) < 300 else []):
                    x = {find(j['a']), find(j['b'])}
                    if len(x) == 2 and x <= remain - {root} and linked(x) and len(reach(x)) == len(remain) - 2:
                        opts.add(frozenset(x))
                for x in sorted(opts, key=lambda x: (len(x), sorted(x))):
                    r, w = attempt(set(x), last)
                    if r is None:
                        continue
                    sr = min(x, key=lambda u: (-sum(parts[i].kg for i in units[u]), u))
                    commit(sr, x, r)
                    hit_ = True
                    left.update(dismantle(x, sr))
                    remain -= x
                    break
                if hit_:
                    break
            if not hit_:
                break
        if rt != keep[1]:
            steps.append((rt, {rt}, None, [], []))  # built first: this unit starts the bench sub-assembly
        left.update({u: reasons.get(u, '?') for u in remain if u != root})
        remain, root = keep
        return left

    held = lambda st, pool: (lambda seen: seen)(walk(st, pool))

    def walk(st, pool):
        seen = {st}
        q = [st]
        while q:
            u = q.pop()
            for w in nbr[u]:
                if w in pool and w not in seen:
                    seen.add(w)
                    q.append(w)
        return seen

    main = walk(root, remain)
    drift = remain - main
    open_units = dismantle(main, root)
    # loose tooling and work are built on the bench as their own assemblies
    todo = set(LU)
    kits = []
    while todo:
        u = max(sorted(todo), key=lambda u: sum(parts[i].kg for i in units[u]))
        c = walk(u, LU)
        todo -= c
        kits.append(sorted(c))
        if len(c) > 1:
            steps.append((u, {u}, None, [], []))
            mark = len(steps)
            open_units.update(dismantle(c, u))
    isl = []
    todo = set(drift)
    while todo:
        u = max(sorted(todo), key=lambda u: sum(parts[i].kg for i in units[u]))
        c = walk(u, drift)
        todo -= c
        isl.append(sorted(c))
        open_units.update({v: 'no load path to the machine' for v in c})
    # spacers where the study left a real gap between bolted faces
    for u, sub, p, js, ch in steps:
        for j, q in ch:
            if q['type'] in ('screw', 'bond') and j.get('gap', 0) > 0.1:
                new.append(
                    dict(
                        key=j['key'],
                        size=[*(round(x, 2) for x in j['span']), j['gap']],
                        axis=j['axis'],
                        material='aluminium' if j['gap'] >= 1 else 'steel shim',
                    )
                )
    return dict(
        module=m,
        parts=parts,
        units=units,
        root=root,
        joints=J + solid,
        steps=steps,
        open=open_units,
        spacers=new,
        log=log,
        Fp=Fp,
        loose=loose,
        kits=kits,
        islands=isl,
        freed=freed,
    )


if __name__ == '__main__':
    import time

    t = time.time()
    g, force, proc = load_inputs()
    names = sys.argv[1:] or list(g)
    with cf.ProcessPoolExecutor(8) as ex:
        res = list(ex.map(solve, [(n, g[n], force, proc) for n in names]))
    tot = collections.Counter()
    op = collections.Counter()
    for r in res:
        c = collections.Counter(j.get('joint', dict(type='unplaced'))['type'] for j in r['joints'])
        tot.update(c)
        op.update(r['open'].values())
        P = r['parts']
        nm = lambda c: ' + '.join(P[i].name for u in c for i in r['units'][u][:1])
        for w_ in r['islands']:
            print('    ISLAND', r['module'], '|', nm(w_)[:230])
        print(
            f"{r['module']:22} parts={len(r['parts'])} units={len(r['units'])} steps={len(r['steps'])} spacers={len(r['spacers'])} OPEN={len(r['open'])}",
            dict(c),
            (
                {r['parts'][r['units'][k][0]].name: v for k, v in list(r['open'].items())[:9] if v[:7] != 'no load'}
                if r['open']
                else ''
            ),
        )
    print(tot, op, round(time.time() - t, 1), 's')
