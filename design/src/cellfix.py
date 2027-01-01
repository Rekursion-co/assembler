"""What holds a part when no list of screws says it, the sizes that the shapes of a cell cannot show, and the welds. Read by cellsheets.py and cellpoints.py.

inputs/cell_fixings.csv sorts every fixing that stands in the cell in words only into one of three ways. A real screw or pin of the cell needs no row.
  holes    the holes are drawn in the shape of the part. The other half of the joint belongs to the line, a shelf panel or the floor, and it is worked out here what the
           screw meets there: the end bar of the panel takes a thread, its thin sheet a rivet nut, and a bar of the frame a thread through its wall. Or it is
           a row of blind rivets through two sheets
  marked   a bought part whose holes nobody has published: put it in its place, mark, drill. The room for the hole is measured here over the whole face where the two
           touch, so it is safe wherever the maker has put the holes
  none     no screw at all: a fit, a pin, glue, a magnet, a hook, a belt. The words of the cell say which, with their sizes, and they go on the sheets of both parts
inputs/cell_questions.csv has what is left after that: questions that a maker, a trial or a signature has to answer.
inputs/cell_gates.csv says what has to wait for each open point, who settles it, and what is done if the answer is bad.
inputs/cell_sizes.csv has the sizes behind words such as "groove" or "blades", inputs/cell_welds.csv the seams. A row may name several parts with * and ?.
"""

import collections as C, fnmatch, json, math, re, sys

sys.dont_write_bytecode = True
import numpy as np

import cellparts as cp
import lightparts

N = cp.N
RIVET_NUT = {
    4: (6.0, 11.0),
    5: (7.0, 13.5),
    6: (9.0, 15.5),
    8: (11.0, 18.0),
}  # hole, length behind the sheet: common flat head steel type (assumption)
INSERT = {
    3: (4.0, 5.7, 0.5),
    4: (5.6, 8.1, 1.0),
    5: (6.4, 9.5, 1.8),
}  # brass insert for plastic, melted in: hole, length, Nm. Common type, assumption
SEAM = {'EN': 88.0, 'S2': 233.0, 'C4': 233.0}  # MPa beside a seam, from welds.py
FILLER = {'EN': '5356', 'S2': 'G3Si1', 'C4': 'G3Si1'}
HOLE = {
    'thread': 'thread in the made part',
    'clear': 'through hole in the made part, the thread is in the bought part',
    'nut': 'through hole with washer and lock nut',
    'rivet nut': 'rivet nut',
    'insert': 'brass insert, melted in',
}


HOLDS = {  # what has to stand in the words of a fixing without a screw
    'thread': r'thread (M\d|G\d|NPT)|its thread',  # inputs/cell_sizes.csv has the size of a turned end
    'glue': r'glue|epoxy|retaining compound|silicone',
    'pin': r'pins? Ø?\d|Ø\d.*pin',
    'key': r'key \d+ x \d',
    'fit': r'[HNG]\d/h\d|Ø\d[\d.]* in|play|slides in its bore',  # the sheet of the bore has its limits
    'clip': r'(clip|ring|wire|washer).*\d|\d.*(clip|ring|wire|washer)',
    'weight': r'weight|\bN\b',
    'magnet': r'magnets? .*\d|\d.*magnet',
    'hook': r'hook|hang|tongue|slot',
    'snap': r'snap',
    'cast': r'epoxy|resin|mm',
    'own': r'Motors/made/\w+\.pdf',  # our own fans bring their screws: they stand in the parts list of the fan, and its sheets show them
}


# nothing else keeps these on the shelf or the floor, all others need a row
ON_IT = re.compile(r'stands on it|lies on it|feet|magnets')
WASHERS = 3.0  # mm at most between a part and the bar of the frame that holds it
RIM = 40.0  # the bar at each end of a shelf panel
THICK = 22.0  # of a shelf panel
LENGTHS = {
    4: (8, 10, 12, 16, 20, 25, 30, 35, 40),
    5: (10, 12, 16, 20, 25, 30, 35, 40),
    6: (12, 16, 20, 25, 30, 35, 40, 45, 50),
}  # ISO 4762


def length(Q, M, hole, kind):
    """Shortest usual screw that does it: from the seat of its head in the part through the thread behind."""
    if hole == 'anchor':
        return ''
    deep = [q.b - q.a for _, q in Q]
    if kind == 'from below':  # through the end bar, or through the thin sheet, and a washer
        clamp, least, most = Q[0][1].clamp + 1, 1.35 * M, min(deep) - 1
    else:
        clamp = max(deep)
        least, most = (1.35 * M, 18.0) if hole == 'thread' else (2 + 1.2 * M, 2 + RIVET_NUT[M][1])
    L = [v for v in LENGTHS[M] if least <= v - clamp <= most]
    if not L:
        sys.exit(f'no usual length of M{M} for {N(clamp)} mm under its head')
    return N(L[0])


def all_panels():
    """Every shelf panel: x, y, height of its upper side, size along x and y, number, middle of its ribs along x. As lightparts.py builds it."""
    if not PANELS:
        light = {r['id']: r['now'] for r in cp.rd('Frame/light.csv')}
        for r in json.loads((cp.H / 'data/frame_source.json').read_text()):
            if r[0].startswith('Shelf panel'):
                m = int(re.search(r'(\d) ribs', light[str(r[9])])[1])
                ribs = [r[1] + r[4] * (q + 1) / (m + 1) for q in range(m)]
                PANELS.append((r[1], r[2], r[3] + r[6], r[4], r[5], r[9], ribs))
    return PANELS


def panel(x, y, top):
    """The shelf panel under a point: its number, from and to along y, middle of its ribs along x, from and to along x."""
    for x0, y0, z, a, b, i, ribs in all_panels():
        if abs(z - top) < 4 and x0 <= x <= x0 + a and y0 <= y <= y0 + b:
            return i, y0, y0 + b, ribs, (x0, x0 + a)
    sys.exit(f'no shelf panel at x {x:.0f} y {y:.0f} z {top:.0f}')


def bars():
    """The steel bars of the frame as they are built: name, lower and upper corner, thickness of their walls. A flat bar is as thick as it is thin."""
    if not BARS:
        P = lightparts.Lists()
        for i, r in P.src.items():
            lo, size, wall = P.box[i]
            if r[7] == 'steel':
                BARS.append((f'{lightparts.base(r[0]).lower()} {i} of the frame', lo, [u + v for u, v in zip(lo, size)], wall or min(size)))  # fmt: skip
    return BARS


PANELS, BARS = [], []


def hits_key(q, head, M, hit):
    """What is in the way of every tool for the screw in this hole, or nothing. head: on which side of the part it is, along the axis of the hole."""
    flat, long, short = co_key(M)
    up = np.eye(3)[q.k] * head
    e, f = np.eye(3)[[v for v in range(3) if v != q.k]]
    foot = np.array(q.c, float)
    foot[q.k] = (q.b if head > 0 else q.a) + head * 0.2
    ring = [(r, g) for r in (1.0, 0.5, 0.0) for g in np.radians(np.arange(0, 360, 20 if r else 360))]

    def rod(rad, a, b):
        return np.array([foot + up * z + rad * r * (math.cos(g) * e + math.sin(g) * f) for z in np.arange(a, b, 1.5) for r, g in ring])  # fmt: skip

    stop = hit(rod(cp.HEAD[M] / 2 + 0.3, 0, M))
    if stop:
        return stop
    best = hit(np.concatenate([rod(0.7 * flat + 0.5, M, 100), rod(14.0, 104, 200)]))
    for down, arm in ((short, long), (long, short)):
        if not best:
            return []
        z = 0.6 * M + down
        if hit(rod(0.6 * flat + 0.3, M, z)):
            continue
        free = [not hit(np.array([foot + up * (z + v) + r * (math.cos(g) * e + math.sin(g) * f) for r in np.arange(2.0, arm, 1.5) for v in (-0.6 * flat, 0.0, 0.6 * flat)])) for g in np.radians(np.arange(0, 360, 10))]  # fmt: skip
        if any(all(free[(i + k) % 36] for k in range(7)) for i in range(36)):
            return []
    return best


def co_key(M):
    import cellorder

    return cellorder.KEY[M]


def rows(file, cell):
    return [r for r in cp.rd(f'inputs/{file}.csv') if fnmatch.fnmatchcase(cell, r['cell'])]


def only(L, a, b, what):
    M = [r for r in L if fnmatch.fnmatchcase(a, r['part']) and fnmatch.fnmatchcase(b, r['by'])]
    if len(M) > 1:
        sys.exit(f'{what}: {len(M)} rows for {a} + {b}: ' + ', '.join(f"{r['part']} + {r['by']}" for r in M))
    return M[0] if M else None


def face(a, b, most=1.0):
    """The largest flat place where two parts lie on each other: axis, which way it is from the face into b, height, from and to."""
    best = None
    for e in a.add:
        for f in b.add:
            for k in range(3):
                i, j = [v for v in range(3) if v != k]
                lo, hi = np.maximum(e.min, f.min), np.minimum(e.max, f.max)
                area = max(0, hi[i] - lo[i]) * max(0, hi[j] - lo[j])
                for w, gap, x in ((1, f.min[k] - e.max[k], f.min[k]), (-1, e.min[k] - f.max[k], f.max[k])):
                    if abs(gap) <= most and area > 1 and (best is None or area > best[0]):
                        best = area, k, w, float(x), lo.copy(), hi.copy()
    return best and best[1:]


def room(cell, a, b):
    """Metal of b behind the face that a lies on, over the whole face, and what stands behind that metal."""
    F = face(a, b)
    if F is None:
        return None
    k, w, x, lo, hi = F
    i, j = [v for v in range(3) if v != k]
    step = max(1.0, math.sqrt((hi[i] - lo[i]) * (hi[j] - lo[j]) / 900))
    deep, ends = [], []
    for u in np.arange(lo[i] + 0.5, hi[i], step):
        for v in np.arange(lo[j] + 0.5, hi[j], step):
            p = np.zeros(3)
            p[i], p[j], p[k] = u, v, x - w * 0.3
            if not a.has(p)[0]:
                p[k] = x - w * 1.3
                if not a.has(p)[0]:
                    continue
            run = next((s for s in b.spans(p, k) if (abs(s[0] - x) if w > 0 else abs(s[1] - x)) < 0.6), None)
            if run is None:
                continue
            deep.append(run[1] - run[0])
            p[k] = run[1] if w > 0 else run[0]
            ends.append(p)
    if not deep:
        return None
    P = np.concatenate([np.array(ends) + np.eye(3)[k] * w * t for t in (0.5, 2.0, 4.0)])
    behind = [
        m.name for m in cell.parts if m is not b and np.all((m.lo < P.max(0)) & (m.hi > P.min(0))) and m.has(P).any()
    ]
    # other holes of this part that the workshop has to keep away from
    inside = [
        h
        for h in b.holes
        if h.kind != 'head' and h.k == k and lo[i] - 3 < h.c[i] < hi[i] + 3 and lo[j] - 3 < h.c[j] < hi[j] + 3
    ]
    return dict(k=k, w=w, x=x, lo=lo, hi=hi, least=float(min(deep)), most=float(max(deep)), behind=behind, holes=inside)


class Fixings:
    def __init__(s, cell):
        s.cell, s.of, s.marked, s.bad = cell, {}, [], []
        s.sizes = rows('cell_sizes', cell.name)
        L = rows('cell_fixings', cell.name)
        used = set()
        for h in cell.held:
            r = only(L, h['part'], h['by'], 'inputs/cell_fixings.csv')
            if r is None:
                if h['by'] in ('shelf', 'floor') and not ON_IT.search(h['how']):
                    s.bad.append(dict(kind='fixing only in words', parts=[h['part']], what=f'"{h["how"]}" on the {h["by"]} does not say with which screws', do='Draw its holes in the cell and give it a row in inputs/cell_fixings.csv', weight=2, count=1, place=''))  # fmt: skip
                continue
            used.add(id(r))
            s.of[h['part'], h['by']] = r
            if r['way'] == 'marked':
                s.mark(h, r)
            elif r['way'] == 'holes':
                s.drawn(h, r)
            elif r['way'] == 'none':
                if not re.search(HOLDS[r['hole']], h['how']):
                    s.bad.append(dict(kind='fixing only in words', parts=[h['part'], h['by']], what=f'"{h["how"]}" does not say with which {r["hole"]} it holds', do='Name the size, the fit or the glue in the cell', weight=2, count=1, place=''))  # fmt: skip
            else:
                sys.exit(f"inputs/cell_fixings.csv: way {r['way']} is unknown")
        lost = [f"{r['part']} + {r['by']}" for r in L if id(r) not in used and r['cell'].lstrip('*') == cell.name]
        if lost:
            sys.exit('inputs/cell_fixings.csv, rows that fit no fixing any more: ' + ', '.join(lost))
        s.welds = welds(cell)

    def fail(s, a, b, what, do):
        s.bad.append(dict(kind='marked hole has no room', parts=[a, b], what=what, do=do, weight=1, count=1, place=''))

    def bores(s, p, d, axis=None):
        """Middle of every bore of this width that goes right through one wall of the part."""
        L = {(q.k, *np.round(q.c, 2)[[v for v in range(3) if v != q.k]]): q for q in p.bores if abs(q.d - d) < 0.02}
        return [q for q in L.values() if axis is None or q.k == axis]

    def drawn(s, h, r):
        """The part must have so many holes of this width as the row says. For the shelf it is worked out where each one meets the panel."""
        p, n, kind = s.cell.by[h['part']], int(r['count']), r['hole']
        if kind == 'rivet':
            o = s.cell.by[h['by']]
            # both sheets have the same cut, a bought strap as well. Two walls of a box may have their rivets in one line
            A, B = ({(q.k, *(round(float(v), 1) for v in (q.min + q.max) / 2)) for q in m.cut if q.rod and not q.lean and abs(q.r - 1.65) < 0.01} for m in (p, o))  # fmt: skip
            if len(A & B) != n:
                s.short(p, h['by'], len(A & B), 'Ø3.3 in both sheets', n)
            return
        M = int(r['screw'][1:])
        d = cp.DRILL[M] if kind == 'from below' else cp.CLEAR[M]
        L = s.bores(p, d, {'': None, 'frame': None, 'rear bar': 1}.get(kind, 2))
        if len(L) != n:
            s.short(p, h['by'], len(L), f'Ø{N(d)}', n)
        if kind == 'frame':
            return s.framed(p, h, r, M, L)
        G = C.OrderedDict()
        for q in L if kind else ():
            place = f"x {N(q.c[0])} y {N(q.c[1])}"
            if kind == 'anchor':
                G.setdefault(
                    ('floor slab', 'anchor', float(M), '60', '', 'concrete, 100 mm at least (assumption)'), []
                ).append((place, q))
                continue
            if (
                kind == 'rear bar'
            ):  # from behind into the edge of the panel, whose upper side lies at most 22 mm above the hole
                top = min((z for _, _, z, *_ in all_panels() if 0 < z - q.c[2] < THICK), default=0)
                i, y0, y1, ribs, wide = panel(q.c[0], RIM + 1, top)
                near = min(q.c[2] - top + THICK, top - q.c[2], q.c[0] - wide[0], wide[1] - q.c[0])
                if near < 1.5 * M or abs(q.b - y0) > 0.3:
                    s.fail(p.name, h['by'], f'the hole at {place} z {N(q.c[2])} does not lie on the rear edge of shelf panel {i}, or too near to its rim', 'Move it')  # fmt: skip
                G.setdefault((f'shelf panel {i}', 'thread', cp.DRILL[M], N(1.5 * M + cp.LEAD[M] + 1), N(1.5 * M + 1), 'the bar in the rear edge of the panel, 40 mm of steel'), []).append((f"x {N(q.c[0])} z {N(q.c[2])}", q))  # fmt: skip
                continue
            i, y0, y1, ribs, wide = panel(q.c[0], q.c[1], p.lo[2])
            solid = y0 + RIM > q.c[1] or q.c[1] > y1 - RIM  # over the end bar
            head = {4: 9, 5: 10, 6: 12}[M] / 2 if kind == 'from below' else RIVET_NUT[M][0] / 2 + 1
            near = min(
                [abs(q.c[0] - v) - 2.5 for v in ribs] + [abs(q.c[1] - v) for v in (y0 + RIM, y1 - RIM)]
                if not solid
                else [min(abs(q.c[1] - v) for v in (y0 + RIM, y1 - RIM)) + head - 0.5 * M - 2]
            )
            edge = min(q.c[0] - wide[0], wide[1] - q.c[0], q.c[1] - y0, y1 - q.c[1])
            if near < head or edge < head:
                s.fail(
                    p.name,
                    h['by'],
                    f'the hole at {place} meets a rib or the edge of shelf panel {i}, {N(min(near, edge))} mm are free',
                    'Move it',
                )
            what = f'shelf panel {i}'
            if kind == 'from below':
                q.clamp = THICK if solid else 2.0
                G.setdefault(
                    (what, 'clear', cp.CLEAR[M], 'through', '', 'open air under the panel, the head sits there'), []
                ).append((place, q))
            elif solid:
                G.setdefault(
                    (
                        what,
                        'thread',
                        cp.DRILL[M],
                        N(1.5 * M + cp.LEAD[M] + 1),
                        N(1.5 * M + 1),
                        'end bar, 20 mm of steel',
                    ),
                    [],
                ).append((place, q))
            else:
                G.setdefault(
                    (
                        what,
                        'rivet nut',
                        RIVET_NUT[M][0],
                        'through',
                        '',
                        'under the sheet of 2 mm, between the ribs, 20 mm are free',
                    ),
                    [],
                ).append((place, q))
        for (what, hole, drill, deep, thread, behind), Q in G.items():
            free = {'thread': '40' if kind == 'rear bar' else '20', 'anchor': '100'}.get(hole, '20')
            long = length(Q, M, hole, kind)
            if hole == 'thread':  # one mm deeper than the screw goes, and never less than usual
                t = max(1.5 * M, float(long) - min(q.b - q.a for _, q in Q)) + 1
                thread, deep = N(t), N(t + cp.LEAD[M])
            s.marked.append(dict(long=long, rear=kind == 'rear bar', part=p.name, holes_in=what, marked_from=p.name, count=len(Q), screw=r['screw'], hole=hole, drill=drill, thread=thread, deep=deep, free=free, behind=behind, nm=(cp.torque(M, 'S275') if hole == 'thread' else cp.torque(M, 'EN')) if hole != 'anchor' else None, measure=r['measure'], after=p.name, places='; '.join(t for t, _ in Q), pts=[q for _, q in Q], below=kind == 'from below', M=M))  # fmt: skip
        if kind == 'rivet nut' and RIVET_NUT[M][1] > 20:
            s.fail(p.name, h['by'], f'a rivet nut {r["screw"]} is longer than the ribs are high', 'Take a smaller one')

    def framed(s, p, h, r, M, L):
        """Screws into threads that are cut through the wall of a bar of the frame, marked from the holes of the part."""
        G = C.OrderedDict()
        for q in L:
            place = ' '.join(f'{a} {N(v)}' for a, v in zip('xyz', q.c))
            other = [v for v in range(3) if v != q.k]
            near = [
                (name, gap, wall, hi[q.k] - lo[q.k] - 2 * wall, head)
                for name, lo, hi, wall in bars()
                if all(lo[v] + 1.5 * M <= q.c[v] <= hi[v] - 1.5 * M for v in other)
                for gap, head in ((lo[q.k] - q.b, -1), (q.a - hi[q.k], 1))
                if -0.1 <= gap <= WASHERS
            ]
            if len(near) != 1:
                s.fail(
                    p.name, h['by'], f'behind the hole at {place} there are {len(near)} bars of the frame', 'Move it'
                )
                continue
            name, gap, wall, inside, head = near[0]
            if wall < M - 0.01:
                s.fail(
                    p.name,
                    h['by'],
                    f"{r['screw']} at {place} needs {M} mm of thread, the wall has {N(wall)}",
                    'Take a smaller screw',
                )
                continue
            G.setdefault((name, wall, inside), []).append((place, q, q.b - q.a + max(gap, 0), head))
        for (name, wall, inside), Q in G.items():
            clamp = max(c for _, _, c, _ in Q)
            long = next(v for v in LENGTHS[M] if v >= clamp + min(wall, 1.5 * M))
            if inside > 0 and long - clamp - wall > inside - 1:
                s.fail(
                    p.name, h['by'], f"{r['screw']} x {long} meets the far wall of the {name}", 'Take a shorter screw'
                )
            s.marked.append(dict(long=N(long), rear=False, part=p.name, holes_in=name, marked_from=p.name, count=len(Q), screw=r['screw'], hole='thread', drill=cp.DRILL[M], thread='through', deep='through', free=N(inside) if inside > 0 else r['free'], behind='the empty tube' if inside > 0 else r['behind'], nm=cp.torque(M, 'S275'), measure=r['measure'], after=p.name, places='; '.join(t for t, *_ in Q), pts=[q for _, q, *_ in Q], heads=[h for *_, h in Q], below=False, M=M))  # fmt: skip

    def short(s, p, by, n, what, need):
        s.bad.append(dict(kind='fixing only in words', parts=[p.name, by], what=f'{n} holes {what} are drawn, {need} are needed', do='Draw them in the cell', weight=2, count=1, place=''))  # fmt: skip

    def reach(s, steps, R):
        """Can the screws into the shelf and the floor be turned when the part is put in its place? A straight driver, or a hex key of ISO 2936 with 60 degrees to turn."""
        out = []
        at = {R.P[q].name: t for t in steps for q in t['parts']}
        disc = [(e, np.radians(np.arange(0, 360, 20 if e else 360))) for e in (1.0, 0.5, 0.0)]

        def column(q, rad, z0, z1):
            Z = np.arange(z0, z1, 1.5)
            return np.concatenate([np.column_stack([np.tile(q.c[0] + e * rad * np.cos(g), len(Z)), np.tile(q.c[1] + e * rad * np.sin(g), len(Z)), np.repeat(Z, len(g))]) for e, g in disc])  # fmt: skip

        for r in s.marked:
            t = at.get(r['part'])
            if 'pts' not in r or r['below'] or t is None:
                continue
            if r['rear']:  # a straight driver from behind, through the hole in the outer wall
                here = [p for i, p in enumerate(R.P) if getattr(p, 'add', None) and (i in t['parts'] or t['there'] >> i & 1)]  # fmt: skip
                for q in r['pts']:
                    Y = np.arange(q.a - 0.2, q.a - 110, -1.5)
                    P = np.concatenate([np.column_stack([np.repeat(q.c[0] + e * math.cos(w), len(Y)), Y, np.repeat(q.c[2] + e * math.sin(w), len(Y))]) for e in (0.0, cp.HEAD[r['M']] / 2 + 0.3) for w in np.radians(range(0, 360, 30))])  # fmt: skip
                    stop = [p.name for p in here if np.all((p.lo < P.max(0)) & (p.hi > P.min(0))) and p.has(P).any()]
                    if stop:
                        out.append(dict(kind='no key reaches', parts=[r['part'], *stop[:3]], what=f"the {r['screw']} at x {N(q.c[0])} z {N(q.c[2])} into {r['holes_in']}: {' and '.join(stop[:3])} in the way of the driver", do='Make the hole in the outer wall wider or move it', weight=1, count=1, place=''))  # fmt: skip
                continue
            here = [
                p for i, p in enumerate(R.P) if getattr(p, 'add', None) and (i in t['parts'] or t['there'] >> i & 1)
            ]

            def hit(P):
                lo, hi = P.min(0), P.max(0)
                return [p.name for p in here if np.all((p.lo < hi) & (p.hi > lo)) and p.has(P).any()]

            flat, long, short = co_key(r['M'])
            for n, q in enumerate(r['pts']):
                if 'heads' in r:  # into a bar of the frame, from any side
                    way = hits_key(q, r['heads'][n], r['M'], hit)
                    if way:
                        out.append(dict(kind='no key reaches', parts=[r['part'], *way[:3]], what=f"the {r['screw']} at {' '.join(f'{a} {N(v)}' for a, v in zip('xyz', q.c))} into {r['holes_in']}: {' and '.join(way[:3])} in the way of driver and hex key", do='Move the hole to a free place, or put this part in first with a row in inputs/cell_order.csv', weight=1, count=1, place=''))  # fmt: skip
                    continue
                top = q.b + 0.2  # the head stands on the part or in its pocket
                rad = cp.HEAD[r['M']] / 2 + 0.3
                stop = hit(column(q, rad, top, top + r['M']))
                found = not stop and not hit(np.concatenate([column(q, 0.7 * flat + 0.5, top + r['M'], top + 100), column(q, 14.0, top + 104, top + 200)]))  # fmt: skip
                for down, arm in ((short, long), (long, short)):
                    if found or stop:
                        break
                    z = top + 0.6 * r['M'] + down
                    if hit(column(q, 0.6 * flat + 0.3, top + r['M'], z)):
                        continue
                    free = [not hit(np.column_stack([q.c[0] + E * math.cos(w), q.c[1] + E * math.sin(w), z + V])) for w in np.radians(np.arange(0, 360, 10)) for E, V in [np.meshgrid(np.arange(2.0, arm, 1.5), (-0.6 * flat, 0.0, 0.6 * flat))] for E, V in [(E.ravel(), V.ravel())]]  # fmt: skip
                    found = any(all(free[(i + k) % 36] for k in range(7)) for i in range(36))
                if not found:
                    way = stop or hit(column(q, rad, top, top + 100)) or ['its neighbours']
                    out.append(dict(kind='no key reaches', parts=[r['part'], *way[:3]], what=f"the {r['screw']} at x {N(q.c[0])} y {N(q.c[1])} into {r['holes_in']}: {' and '.join(way[:3])} in the way of driver and hex key", do='Move the hole to a free place', weight=1, count=1, place=''))  # fmt: skip
        return out

    def mark(s, h, r):
        a, b = s.cell.by[h['part']], s.cell.by.get(h['by'])
        if a.bought == b.bought and not r['holes_in']:
            sys.exit(f"inputs/cell_fixings.csv: {a.name} + {b.name}: one part has to be bought and the other made")
        bought, made = (a, b) if a.bought else (b, a)
        if r['holes_in']:  # a bought box can be drilled as well
            made = s.cell.by[a.name if fnmatch.fnmatchcase(a.name, r['holes_in']) else b.name]
            bought = b if made is a else a
        M = int(r['screw'][1:])
        q = room(s.cell, bought, made)
        if q is None:
            s.fail(a.name, b.name, 'the two do not lie on each other, so no hole can be marked', 'Move them together')
            return
        least = (1.0 if re.match(r'[SC]\d', made.material) else 1.35) * M
        need = math.ceil(2 * least) / 2
        wall, stop = q['least'], [n for n in q['behind'] if n != bought.name]
        out = dict(part=bought.name, holes_in=made.name, marked_from=bought.name, count=int(r['count']), screw=r['screw'], hole=r['hole'], free=N(wall), nm=cp.torque(M, made.material), measure=r['measure'], after=a.name, room=q)  # fmt: skip
        hit = [n for n in stop if re.search(r'bearing|rail |block |ball screw|spindle', s.cell.by[n].material)]
        if r['hole'] == 'insert':
            drill, long, nm = INSERT[M]
            if wall < long + 2:
                s.fail(a.name, b.name, f"an insert {r['screw']} needs {N(long + 2)} mm of plastic, there are {N(wall)} mm", 'Make it thicker')  # fmt: skip
                return
            out.update(drill=drill, thread='', deep=N(long + 1), behind='plastic', nm=nm)
        elif r['hole'] == 'thread':
            deep = need + 1 + cp.LEAD[M]  # the thread is one mm longer than the screw needs it
            if wall >= deep + 1:
                out.update(drill=cp.DRILL[M], thread=N(need + 1), deep=N(deep), behind='metal')
            elif wall >= least - 0.01:
                out.update(drill=cp.DRILL[M], thread='through', deep='through', behind=r['behind'])
            else:
                s.fail(a.name, b.name, f"{r['screw']} needs {N(least)} mm of thread, the wall behind has {N(wall)} mm at its thinnest place", 'Take a nut or a rivet nut, or make the wall thicker')  # fmt: skip
                return
        else:
            out.update(drill=RIVET_NUT[M][0] if r['hole'] == 'rivet nut' else cp.CLEAR[M], thread='', deep='through', behind=r['behind'])  # fmt: skip
        if out['deep'] == 'through' and not r['behind']:
            s.fail(a.name, b.name, f"the hole comes out behind a wall of {N(wall)} mm" + (f", at {' and '.join(stop[:3])}" if stop else ''), 'Say in inputs/cell_fixings.csv what is behind it and why that does no harm')  # fmt: skip
        if out['deep'] == 'through' and hit:
            s.fail(a.name, b.name, f"the hole comes out at {' and '.join(hit[:3])}", 'Take a blind hole')
        s.marked.append(out)

    def text(s, p):
        """Lines for the sheet of a part."""
        out = []
        for i, r in enumerate(s.marked, 1):
            if r['holes_in'] == p.name:
                t = f"{r['count']} holes {r['screw']} marked from {r['part']}: "
                t += {'thread': f"drill {N(r['drill'])}, " + ('through' if r['deep'] == 'through' else f"{r['deep']} deep, thread {r['thread']}"), 'clear': f"Ø{N(r['drill'])} through", 'nut': f"Ø{N(r['drill'])} through, lock nut", 'insert': f"Ø{N(r['drill'])}, {r['deep']} deep, brass insert melted in", 'rivet nut': f"Ø{N(r['drill'])} through, rivet nut"}[r['hole']]  # fmt: skip
                out.append(t + f' (marked.csv, line {i})')
        for r in s.sizes:
            if fnmatch.fnmatchcase(p.name, r['part']):
                out.append(r['sizes'])
        for i, r in enumerate(s.welds, 1):
            if p.name in (r['part_a'], r['part_b']):
                o = r['part_b'] if r['part_a'] == p.name else r['part_a']
                out.append(f"Weld to {o}: {r['seam']} a{r['throat_mm']}, {r['where']} (welds.csv, line {i})" + (f". Leave 2 mm on: {r['mill_after']}" if r['mill_after'] and r['mill_part'] == p.name else ''))  # fmt: skip
        return out

    def said(s, p, words):
        """Does a row give the sizes behind these words?"""
        return any(fnmatch.fnmatchcase(p.name, r['part']) and r['words'] in words for r in s.sizes)

    def table(s, steps, R):
        """marked.csv. The step is the one that puts the bought part in its place."""
        at = {R.P[q].name: i for i, t in enumerate(steps, 1) for q in t['parts']}
        out = []
        for i, r in enumerate(s.marked, 1):
            o, q = s.cell.by.get(r['holes_in']), r.get('room')
            near = ''
            if q:
                O = o.org
                near = '; '.join(f"{'xyz'[v]} {N(q['lo'][v] - O[v])} to {N(q['hi'][v] - O[v])}" for v in range(3) if v != q['k'])  # fmt: skip
            out.append(
                dict(
                    no=i, step=at.get(r['after'], ''), marked_from=r['marked_from'], bought='yes' if r['marked_from'] in s.cell.by and s.cell.by[r['marked_from']].bought else 'no', holes_in=r['holes_in'], how_many=r['count'],
                    screw=r['screw'], long_mm=r.get('long', ''), hole=r['hole'], drill_mm=N(float(r['drill'])), hole_deep_mm=r['deep'], thread_mm=r['thread'], free_behind_mm=r['free'], behind=r['behind'], torque_Nm='ask' if r['nm'] is None else r['nm'],
                    face=r['places'] if 'places' in r else f"across {'xyz'[q['k']]} at {N(q['x'] - o.org[q['k']])}" if q else '', area=near, holes_already_there=len(q['holes']) if q else '', measure_after=r['measure'],
                )
            )  # fmt: skip
        return out


def questions(cell):
    """What only a maker, a trial or a signature can answer, from inputs/cell_questions.csv: with whom to ask, and what the drawings take for granted until then."""
    out = []
    for r in rows('cell_questions', cell.name):
        P = r['parts'].split(' + ')
        lost = [p for p in P if p not in cell.by]
        if lost or r['kind'] not in ('maker', 'trial', 'signature') or not (r['question'] and r['whom'] and r['until']):
            sys.exit(f"inputs/cell_questions.csv, {cell.name}, {r['parts']}: " + (f'no part {lost[0]}' if lost else 'something is missing'))  # fmt: skip
        out.append(dict(kind=f"question for a {r['kind']}", parts=P, what=r['question'].rstrip('.'), do=f"Ask: {r['whom']}. Until then: {r['until']}", weight=2, count=1, place=''))  # fmt: skip
    return out


def gates(cell, points, steps, R):
    """What waits for each open point of weight 1 and 2: the order or the making of a part, a step of the sequence, or a task of FirstLine/Plan/before.csv.
    Only that waits, all the rest goes on. In the table * stands for the first part of the point."""
    L = rows('cell_gates', cell.name)
    at = {}
    for i, s in enumerate(steps, 1):
        for q in s['parts']:
            at.setdefault(R.P[q].name, i)
    for q in points:
        q.update(gate='', person='', fallback='')
        if q['weight'] > 2:
            continue
        both = ' + '.join(q['parts'])
        r = next(
            (r for r in L if fnmatch.fnmatchcase(q['kind'], r['kind']) and fnmatch.fnmatchcase(both, r['parts'])), None
        )
        if not r:
            continue
        what, name = r['gate'].split(' ', 1)
        known = [p for p in q['parts'] if p in cell.by]
        if name == '*':
            name = known[0]
            if what == 'order' and len(known) > 1:
                name += f" and {len(known) - 1} more"
        q.update(
            gate=f'{what} {name}' + (f', step {at.get(name)}' if what == 'mount' else ''),
            person=r['person'],
            fallback=r['fallback'],
        )


def seam(a, b, sides):
    """Length of a fillet between two parts that touch: all round the face, along its two long sides, or along one of them."""
    F = face(a, b, 0.6)
    if F is None:  # a plate in the end of a tube, or a duct in the hole of a sheet: all round it
        for p, o in ((a, b), (b, a)):
            for q in o.cut:
                for e in p.add:
                    gap = [max(abs(e.min[v] - q.min[v]), abs(e.max[v] - q.max[v])) for v in range(3)]
                    v, w = sorted(range(3), key=lambda v: gap[v])[:2]
                    if gap[w] <= 0.6 and np.all(np.minimum(e.max, q.max) > np.maximum(e.min, q.min)):
                        return 2 * float(e.size[v] + e.size[w])
        return None
    k, w, x, lo, hi = F
    s = sorted(float(hi[v] - lo[v]) for v in range(3) if v != k)
    return {'all round': 2 * sum(s), 'both long sides': 2 * s[1], 'one long side': s[1]}[sides]


def welds(cell):
    """One line for each seam of the cell. The pairs come from the cell itself, how they are welded from inputs/cell_welds.csv."""
    L, out = rows('cell_welds', cell.name), []
    for h in cell.held:
        if not re.search('weld(?!ed nut)', h['how']) or h['by'] not in cell.by:
            continue
        r = only(L, h['part'], h['by'], 'inputs/cell_welds.csv')
        if r is None:
            continue
        a, b = cell.by[h['part']], cell.by[h['by']]
        long = seam(a, b, r['sides'])
        if long is None:
            sys.exit(f'{a.name} is welded to {b.name}, but the two do not touch')
        share = float(r['share'] or 1)  # broken seams: this part of the length
        wall = min(float(min(q.size)) for p in (a, b) for q in p.add if not q.rod)
        throat = float(r['throat_mm'])
        g = a.material[:2]
        out.append(
            dict(
                part_a=a.name, part_b=b.name, seam=r['seam'], throat_mm=N(throat), wall_mm=N(wall), length_mm=round(long * share), where=r['where'], filler=FILLER[g],
                holds_kN=N(round(long * share * throat * SEAM[g] / math.sqrt(3) / 2 / 1000, 1)), turn=r['turn'], against_warping=r['against_warping'], mill_part=fnmatch_one(r['mill_part'], a, b), mill_after=r['mill_after'], check=r['check'],
            )
        )  # fmt: skip
    return out


def fnmatch_one(want, a, b):
    return next((p.name for p in (a, b) if want and fnmatch.fnmatchcase(p.name, want)), '')
