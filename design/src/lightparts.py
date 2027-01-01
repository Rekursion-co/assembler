"""The frame lists that a workshop builds from. frame.py calculates the shared frame with solid bars and plates (data/frame_solid/). lightframe.py replaces 385 of these parts with
tubes and ribbed sheets. This script gives every joint of a replaced part a new set of screws that fits the tube, and writes the final lists in Frame/: parts, holes, screws, joints and
sequence. No replaced part, no old hole and no old screw stays in them.

    python -B src/lightparts.py            write the lists, then check them
    python -B src/lightparts.py --check    only check the lists in Frame/

What is checked: every hole of a light part lies on a flat wall with metal round it, no two holes meet, both sides of every screw are on one line, no screw head sits in a closed tube, every
joint holds twice its load, the new outsides touch no other part, and every part in the lists exists in the model. Holes that belong to screws are given in the coordinates of the line.
"""

import csv, itertools, json, math, pathlib, re, sys, collections as C

import finish

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H / 'src')]
import lightframe  # noqa: E402

F, SOLID = H / 'Frame', H / 'data/frame_solid'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
base = lambda n: re.sub(r'[-\d. ]+$', '', n)
NUT = {4: 6.0, 5: 7.0, 6: 9.0, 10: 13.0}  # hole for a rivet nut, usual size of the makers
CORE = {2: 1.6, 2.5: 2.05, 4: 3.3, 5: 4.2, 6: 5.0, 8: 6.8}  # ISO 2306
CLEAR = {2: 2.4, 2.5: 2.9, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0}
HEAD = {4: 7.0, 5: 8.5, 6: 10.0, 8: 13.0}
ACCESS = {4: 9.0, 5: 11.0, 6: 12.0}  # the head of the screw goes in through this hole
GRIP = {4: 8, 5: 9, 6: 11}  # length of thread that a rivet nut needs
TORQUE = {
    2: 0.3,
    2.5: 0.6,
    4: 2.0,
    5: 4.0,
    6: 7.0,
    8: 16.0,
}  # lower than for solid steel, because walls and rivet nuts are thin
HOLD = {
    2: 250.0,
    2.5: 400.0,
    4: 1300.0,
    5: 2200.0,
    6: 3300.0,
    8: 6000.0,
}  # N for one screw in a rivet nut or a 6 mm wall. The check asks for twice the load
LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50)
ANCHOR = {8: 6000.0, 10: 9000.0}  # as in frame.py: one wedge anchor in C25
SOLE = 'Interface: sole plate of lock unit under nest'


def outside(name, lo, size):
    """Corner and size of the light part that stands in the place of a solid one, and the thickness of its walls (0 for sheet)."""
    n = base(name)
    (x, y, z), (a, b, c) = lo, size
    if n == 'Bed sill':  # tube 75 x 50 lying on two levelling screws, top at 95
        return ([x, y - 7.5, z + 20], [a, 50, 75], 3) if a > b else ([x - 7.5, y, z + 20], [50, b, 75], 3)
    if n == 'Nest plate':
        return [x, y, z + c - 5], [a, b, 5], 0
    if n == 'Edge standard':  # flush with the shelf
        return [x + 1, y + (2 if y < 100 else 0), z], [30, 30, c], 3
    if n == 'Roof tie':
        return [x - 4, y, z], [40, b, 40], 3
    if n == 'Deck beam':
        return [x - 2, y, z], [100, b, 100], 9
    if n == 'Deck foot':  # wider towards the middle of the line
        return [x - 2, y - (0 if y < 100 else 10), z], [100, 50, c], 6
    if n == 'Sill':  # wider towards the middle of the shelf, top level with the deck beams
        return [x + 2, y - (10 if y in (824, 2924) else 0), z - 5], [a - 4, 50, 100], 6
    return [x, y, z], [a, b, c], 0  # shelf panel: same outside


class Lists:
    def __init__(s):
        s.src = {str(r[9]): r for r in json.loads((H / 'data/frame_source.json').read_text())}
        s.part = {r['no']: r for r in rd(SOLID / 'parts.csv')}
        s.light = {r['no']: r for r in rd(F / 'light.csv')}
        s.id = {i: no for no, r in s.part.items() for i in r['ids'].split()}
        s.box = {}
        for i, r in s.src.items():
            no = s.id[i]
            s.box[i] = outside(r[0], r[1:4], r[4:7]) if no in s.light else (list(r[1:4]), list(r[4:7]), None)
        s.holes, s.screws, s.joints, s.new, s.bad, s.metal = [], [], [], {}, [], C.Counter()
        s.at = C.defaultdict(list)  # (part, axis) -> holes already there: u, v, radius

    name = lambda s, i: base(s.src[i][0])

    def lo(s, i, k):
        return s.box[i][0][k]

    def hi(s, i, k):
        return s.box[i][0][k] + s.box[i][1][k]

    def flat(s, i, k, r):
        """Where a hole of radius r may sit across the part along axis k: off the corners of a tube, 1.5 mm of metal beside it in a plate."""
        w = s.box[i][2]
        e = w + r + 1 if w else r + 2
        return s.lo(i, k) + e, s.hi(i, k) - e

    def both(s, i, j, k, r):
        (a, b), (c, d) = s.flat(i, k, r), s.flat(j, k, r)
        return max(a, c), min(b, d)

    def hole(s, joint, i, p, k, into, dia, depth, kind, M='', style='', cb=0, cbd=0, thread=0):
        s.holes.append(
            dict(
                item=s.id[i],
                joint=joint,
                part=i,
                name=s.src[i][0],
                **{c: round(v, 3) for c, v in zip('xyz', p)},
                axis='xyz'[k],
                into=into,
                dia=dia,
                depth=round(depth, 3),
                kind=kind,
                M=M,
                style=style,
                cbore=cb,
                cbore_depth=cbd,
                thread=thread,
            )
        )
        u = [q for q in range(3) if q != k]
        s.at[i, k].append((p[u[0]], p[u[1]], max(dia, cb) / 2, p[k], into, depth))

    def free(s, i, k, u, v, r, gap=2.0):
        return all(math.hypot(u - a, v - b) >= r + q + gap for a, b, q, *_ in s.at[i, k])

    def bolt(s, joint, head, thread, k, way, pts, M):
        """Screws along axis k, driven in the direction `way` from part head into part thread. pts: places in the two other axes. Makes the holes of both parts and of the driver."""
        o = [q for q in range(3) if q != k]
        face = s.hi(head, k) if way > 0 else s.lo(head, k)  # where the two parts meet
        nh, nt = s.name(head), s.name(thread)
        wall = s.box[head][2]
        end = {('Deck beam', 1): 6, ('Edge standard', 2): 8, ('Deck foot', 2): 8}.get((nt, k))
        tube = bool(wall)
        th = wall if tube else s.box[head][1][k]
        th = 22.0 if nh == 'Shelf panel' and k == 2 else th
        cbd = 4.4 if nh == 'Shelf panel' else 0.0  # head sunk in the end bar, so that the machine stands flat
        style = (
            'counterbore'
            if cbd
            else 'countersunk' if nh in ('Nose web', 'Shelf tie', 'Tunnel riser', 'Rear anchor') else ''
        )
        tw = s.box[thread][2]
        if end:
            kind, dt = 'tapped', float(end)
        elif tw == 3:
            kind, dt = 'rivet nut', 3.0
        elif tw:
            kind, dt = 'tapped', float(tw)
        else:  # end bar of a shelf panel or a solid part
            kind, dt = 'tapped', min(2.0 * M + 4, s.box[thread][1][k], 20.0)
        sink = 0.5 * HEAD.get(M, 2 * M) if style == 'countersunk' else 0
        need = th - cbd + (GRIP[M] if kind == 'rivet nut' else min(dt, 1.5 * M))
        L = next(q for q in LENGTHS if q >= need - 0.01)
        if kind == 'tapped' and not (end or tw) and L > th - cbd + dt - 1:
            L = max(q for q in LENGTHS if q <= th - cbd + dt - 1)
        no = {q: s.id[q] for q in (head, thread)}
        for u, v in pts:
            p = [0.0] * 3
            p[o[0]], p[o[1]], p[k] = u, v, face - way * th
            cb = round(HEAD[M] + 1, 1) if cbd else round(2 * (sink + 0.3), 1) if sink else 0
            s.hole(
                joint,
                head,
                p,
                k,
                way,
                CLEAR[M],
                th,
                'clearance',
                M,
                style,
                cb,
                cbd or (round((cb - CLEAR[M]) / 2, 2) if cb else 0),
            )
            if tube:
                q = list(p)
                q[k] = s.lo(head, k) if way > 0 else s.hi(head, k)
                s.hole(joint, head, q, k, way, ACCESS[M], wall, 'access')
            q = list(p)
            q[k] = face
            s.hole(
                joint,
                thread,
                q,
                k,
                way,
                CORE[M] if kind == 'tapped' else NUT[M],
                dt,
                kind,
                M,
                thread=min(dt, L - th + cbd) if kind == 'tapped' else 0,
            )
            s.screws.append(
                dict(
                    joint=joint,
                    head_item=no[head],
                    head_part=head,
                    thread_item=no[thread],
                    thread_part=thread,
                    **{c: round(w, 3) for c, w in zip('xyz', p)},
                    axis='xyz'[k],
                    driver_side=way,
                    M=M,
                    L=L,
                    head_dia=HEAD.get(M, 2 * M),
                    style=style or 'on the surface',
                    slides='',
                )
            )
        if not pts:
            s.bad.append(('no place for a screw', joint, nh, head, nt, thread))
        s.metal[kind, M] += len(pts)
        s.new[joint] = (
            'screw',
            M,
            L,
            len(pts),
            dict(tapped='into the thread of the wall', **{'rivet nut': 'into rivet nuts'})[kind]
            + (', head inside the tube, driver through the hole on the other side' if tube else ''),
        )

    def spread(s, i, j, k, reg, n, r, rt, step=2.0):
        """n places in the rectangles reg, as far from each other as they go, clear of all holes that parts i and j have on that side."""
        G = []
        for (u0, u1), (v0, v1) in reg:
            if u1 < u0 - 0.01 or v1 < v0 - 0.01:
                continue
            U = [
                u0 + (u1 - u0) * a / max(1, round((u1 - u0) / step)) for a in range(max(1, round((u1 - u0) / step)) + 1)
            ]
            V = [
                v0 + (v1 - v0) * a / max(1, round((v1 - v0) / step)) for a in range(max(1, round((v1 - v0) / step)) + 1)
            ]
            G += [(u, v) for u in U for v in V if s.free(i, k, u, v, r) and s.free(j, k, u, v, rt)]
        if not G:
            return []
        c = [sum(q[a] for q in G) / len(G) for a in (0, 1)]
        out = [max(G, key=lambda q: (math.dist(q, c), q))]
        while len(out) < n:
            q = max(G, key=lambda q: (min(math.dist(q, w) for w in out), q))
            if min(math.dist(q, w) for w in out) < 2 * r + 3:
                break
            out.append(q)
        return [(round(a, 1), round(b, 1)) for a, b in sorted(out)]

    def column(s, i, j, zs, M, r):
        """x in the middle of the common flat of a standard and what is screwed to it, one screw above the other."""
        a, b = s.both(i, j, 0, r)
        if b < a:
            s.bad.append(('no common flat', s.name(i), i, s.name(j), j, round(a, 1), round(b, 1)))
        return [(round((a + b) / 2, 1), round(z, 1)) for z in zs]


def pieces(s, i, holes):
    """The steel of light part i as boxes (corner, size): what is welded together, and what is hollow. holes: the holes of this part."""
    n, (lo, size, w) = s.name(i), s.box[i]
    fl = [(tuple(float(h[c]) for c in 'xyz'), h) for h in holes]
    if n == 'Nest plate':
        return [(lo, size)], []
    if n == 'Shelf panel':
        (x, y, z), (a, b, c) = lo, size
        m = int(re.search(r'(\d) ribs', s.light[s.id[i]]['now'])[1])
        add = [([x, y, z + c - 2], [a, b, 2]), ([x, y, z], [a, 40, c - 2]), ([x, y + b - 40, z], [a, 40, c - 2])]
        add += [([x + a * (q + 1) / (m + 1) - 2.5, y + 40, z], [5, b - 80, c - 2]) for q in range(m)]
        for (u, v, _), h in fl:  # blocks 40x40x20 under the sheet, where something stands in the middle of the panel
            if h['axis'] == 'z' and 40 < v - y < b - 40 and not h['joint'].startswith('UNIT-'):
                x0, y0 = min(max(u - 20, x), x + a - 40), v - 20
                add.append(([x0, y0, z], [40, 40, c - 2]))
        return add, []
    k = size.index(max(size))
    ends = {'Deck beam': (6, 6), 'Deck foot': (8, 8), 'Edge standard': (0, 8)}.get(n, (0, 0))
    a, b = [q + w for q in lo], [q - 2 * w for q in size]
    a[k], b[k] = lo[k] + (ends[0] or -1), size[k] - (ends[0] or -1) - (ends[1] or -1)
    add, cut = [(lo, size)], [(a, b)]
    if n == 'Deck foot':
        add.append(([lo[0] - 40, lo[1], 0], [180, 50, 8]))
    if n == 'Edge standard' and any(h['kind'] == 'anchor' for _, h in fl):
        add.append(([lo[0] - 45, lo[1], 0], [120, 30, 8]))
    if n == 'Sill':  # one leg of the angle on the beam, the other on the side of the sill
        for y, d in {(p[1], int(float(h['into']))) for p, h in fl if h['axis'] == 'x' and h['kind'] == 'clearance'}:
            x = next(p[0] for p, h in fl if h['axis'] == 'x' and p[1] == y and int(float(h['into'])) == d)
            up = y > lo[1] + size[1]
            y0 = lo[1] + size[1] if up else lo[1] - 50
            y1 = lo[1] + size[1] if up else lo[1] - 5
            z = lo[2] + 5
            add += [([min(x, x + 5 * d), y0, z], [5, 50, 90]), ([x - 45 if d > 0 else x - 5, y1, z], [50, 5, 90])]
    return add, cut


def joints(s):
    """Every joint in which a light part takes part. Order: bolted structure first, then what can move out of its way."""
    solid = {j['key']: j for j in rd(SOLID / 'joints.csv')}
    old = C.defaultdict(list)
    [old[h['joint']].append(h) for h in rd(SOLID / 'holes.csv')]
    J = C.defaultdict(list)
    for key, j in solid.items():
        a, b = j['part_a'], j['part_b']
        if 'B001' not in (a, b) and not {j['a'], j['b']} & s.light.keys():
            continue
        n = lambda i: 'Floor slab' if i == 'B001' else s.name(i)
        J[tuple(sorted((n(a), n(b))))].append((key, *sorted((a, b), key=n), j))
    done = set()

    def each(p, q, real=True):  # key, the part named p, the part named q
        for key, a, b, j in sorted(J[tuple(sorted((p, q)))], key=lambda t: t[0]):
            done.add(key)
            if real and j['type'] == 'contact land':
                continue
            yield key, *((a, b) if p <= q else (b, a)), j

    way = lambda i: 1 if s.lo(i, 1) < 100 else -1  # the front row is driven towards +y, the back row towards -y
    for key, beam, foot, j in each('Deck beam', 'Deck foot', False):
        x, y = (s.lo(foot, k) + s.box[foot][1][k] / 2 for k in (0, 1))
        near = (-10, 14) if y < 100 else (-14, 10)  # off the end plate of the beam
        s.bolt(key, beam, foot, 2, -1, [(x + a, y + b) for a in (-30, 30) for b in near], 6)
    for key, foot, _, j in each('Deck foot', 'Floor slab', False):
        x, y = (s.lo(foot, k) + s.box[foot][1][k] / 2 for k in (0, 1))
        for a in (-75, 75):
            s.hole(key, foot, [x + a, y, 8.0], 2, -1, 11.0, 8.0, 'anchor', 10)
        s.new[key] = ('floor anchor', 10, 90, 2, 'foot plate 180x50x8, 40 mm longer than the tube on both sides')
    footed = {s.lo(i, 0) + 3 for i in s.src if s.name(i) == 'Deck foot'}
    for key, st, _, j in each('Edge standard', 'Floor slab', False):
        if s.lo(st, 0) in footed:
            s.new[key] = ('contact land', '', '', 0, 'stands on the floor, held by the deck foot')
            continue
        x, y = (s.lo(st, k) + 15 for k in (0, 1))
        for a in (-45, 45):
            s.hole(key, st, [x + a, y, 8.0], 2, -1, 11.0, 8.0, 'anchor', 10)
        s.new[key] = ('floor anchor', 10, 90, 2, 'foot plate 120x30x8 welded to the lower end')
    for key, st, beam, j in each('Edge standard', 'Deck beam', False):
        z = s.lo(beam, 2)
        s.bolt(key, st, beam, 1, way(st), s.column(st, beam, [z + q for q in (20, 40, 60, 80)], 6, 3.3), 6)
    for key, st, foot, j in each('Edge standard', 'Deck foot', False):
        s.bolt(key, st, foot, 1, way(st), s.column(st, foot, (60, 280, 500, 733), 6, 3.3), 6)
    for key, st, sill, j in each('Edge standard', 'Sill'):
        z = s.lo(sill, 2)
        s.bolt(key, st, sill, 1, way(st), s.column(st, sill, [z + q for q in (20, 40, 60, 80)], 6, 3.3), 6)
    for key, st, b, j in each('Edge standard', 'Tunnel bearer', False):
        z = s.lo(b, 2)
        s.bolt(key, st, b, 1, way(st), s.column(st, b, [z + q for q in (15, 38, 62, 85)], 6, 3.3), 6)
    for key, st, tie, j in each('Edge standard', 'Roof tie', False):
        x, y = (s.lo(st, k) + 15 for k in (0, 1))
        s.bolt(key, tie, st, 2, -1, [(x + a, y + b) for a in (-8, 8) for b in (-8, 8)], 5)
    lost = {}  # panels that reach a standard by a few millimetres only
    # every panel that touches an upright is screwed to it: without these screws the upper shelves sway at 1 Hz (framemodes.py)
    for key, st, p, j in each('Edge standard', 'Shelf panel', False):
        z = s.lo(p, 2) + 10
        a, b = s.both(st, p, 0, ACCESS[4] / 2)
        pts = [(a, z), (b, z)] if b - a >= 11 else [((a + b) / 2, z)] if b >= a else []
        if not pts:
            lost[p] = st
            s.new[key] = (
                'contact land',
                '',
                '',
                0,
                'too narrow for a screw, held by the splice plate to the next panel',
            )
            continue
        s.bolt(key, st, p, 1, way(st), pts, 4)
    for q in ('Rear anchor', 'Shelf tie', 'Tunnel riser'):
        for key, st, p, j in each('Edge standard', q, q == 'Shelf tie'):
            z0, z1 = max(s.lo(p, 2) + 12, s.lo(st, 2) + 14), min(s.hi(p, 2) - 12, s.hi(st, 2) - 14)
            n = 6
            zs = [z0 + (z1 - z0) * i / (n - 1) for i in range(n)]
            zs = [z for z in zs if s.free(st, 1, s.column(st, p, [z], 5, 4)[0][0], z, 6)]
            s.bolt(key, p, st, 1, -way(st), s.column(st, p, zs, 5, 4.2), 5)
    for key, beam, sill, j in each(
        'Deck beam', 'Sill', False
    ):  # angle on the end of the sill, two M8 into the wall of the beam
        side = 1 if s.lo(sill, 0) > s.lo(beam, 0) else -1  # the sill lies on this side of the beam
        x = s.hi(beam, 0) if side > 0 else s.lo(beam, 0)
        inner = s.src[sill][2] in (36, 2136)  # towards the middle of the shelf
        y = s.hi(sill, 1) + 30 if inner else s.lo(sill, 1) - 30
        for z in (s.lo(sill, 2) + 25, s.lo(sill, 2) + 75):
            s.hole(key, sill, [x + 5 * side, y, z], 0, -side, CLEAR[8], 5.0, 'clearance', 8)
            s.hole(key, beam, [x, y, z], 0, -side, CORE[8], 9.0, 'tapped', 8, thread=9.0)
            s.screws.append(
                dict(
                    joint=key,
                    head_item=s.id[sill],
                    head_part=sill,
                    thread_item=s.id[beam],
                    thread_part=beam,
                    x=x + 5 * side,
                    y=y,
                    z=z,
                    axis='x',
                )
                | dict(driver_side=-side, M=8, L=16, head_dia=13.0, style='on the surface', slides='')
            )
        s.metal['tapped', 8] += 2
        s.new[key] = (
            'screw',
            8,
            16,
            2,
            'angle 50x50x5 welded to the end of the sill, thread through the wall of the beam',
        )
    for q, n in (('Deck beam', 4), ('Sill', 4)):
        for key, t, p, j in each(q, 'Shelf panel'):
            x = [max(s.lo(t, 0) + s.box[t][2] + 3, s.lo(p, 0) + 7), min(s.hi(t, 0) - s.box[t][2] - 3, s.hi(p, 0) - 7)]
            reg = []
            for y0, y1 in ((s.lo(p, 1) + 7, s.lo(p, 1) + 33), (s.hi(p, 1) - 33, s.hi(p, 1) - 7)):
                m = s.box[t][2] + 3
                reg.append((x, (max(y0, s.lo(t, 1) + m), min(y1, s.hi(t, 1) - m))))
            pts = s.spread(p, t, 2, reg, n, 4.0, 1.7)
            if len(pts) < 2:
                s.bad.append(('too few places', key, q, 'Shelf panel', len(pts)))
            s.bolt(key, p, t, 2, -1, pts, 4)
    for key, web, p, j in each('Nose web', 'Shelf panel'):
        if j['type'] != 'screw':
            continue  # splice plates are drilled together when they are fitted
        M = float(re.match(r'M([\d.]+)', j['screw'])[1])
        z = s.lo(p, 2) + 10
        w = 1 if s.lo(web, 1) < s.lo(p, 1) else -1
        a, b = s.both(web, p, 0, M / 2 + 1.5)
        pts = [(a, z), (b, z)] if b - a > 2 * M + 4 else [((a + b) / 2, z)]
        s.bolt(key, web, p, 1, w, [q for q in pts if s.free(p, 1, *q, M / 2)] or pts[:1], int(M) if M == int(M) else M)
    for key, sole, p, j in each(SOLE, 'Shelf panel'):
        a, b = s.both(sole, p, 0, 4.2)
        c, d = s.both(sole, p, 1, 4.2)
        reg = [((x, x), (y, y)) for x in (a, b) for y in (c, d)]
        pts = [(x[0], y[0]) for x, y in reg]
        s.bolt(key, sole, p, 2, -1, pts, 4)
        s.new[key] = (*s.new[key][:4], 'into blocks 40x40x20 welded under the sheet')
    for key, sill, plate, j in each('Bed sill', 'Nest plate'):
        a, b = s.both(sill, plate, 0, 4.5)
        y = s.lo(sill, 1) + 25
        s.bolt(key, plate, sill, 2, -1, [(x, y) for x in (a + 40, (a + b) / 2, b - 40)], 5)
    for key, sill, _, j in each('Bed sill', 'Floor slab', False):
        x0, x1, y = s.lo(sill, 0), s.hi(sill, 0), s.lo(sill, 1) + 25
        for q in (0.25, 0.75):
            x = x0 + (x1 - x0) * q
            s.hole(key, sill, [x, y, s.lo(sill, 2) + 3], 2, -1, 9.0, 3.0, 'anchor', 8)
            s.hole(key, sill, [x, y, s.hi(sill, 2)], 2, -1, 18.0, 3.0, 'access')
        for x in (x0 + 60, x1 - 60):
            s.hole(key, sill, [x, y, s.lo(sill, 2)], 2, 1, NUT[10], 3.0, 'rivet nut', 10)
        s.new[key] = (
            'floor anchor',
            8,
            75,
            2,
            'nut on the lower wall, spanner through the hole above. Two M10 levelling screws below',
        )
    on = C.defaultdict(set)
    [on[q['head_part']].add(q['thread_part']) for q in s.screws]
    for key, a, b, j in each('Shelf panel', 'Shelf panel', False):
        held = [
            p for p, q in ((a, b), (b, a)) if p in lost and q in on[lost[p]]
        ]  # the neighbour is screwed to that standard
        if j['type'] == 'contact land' and not held:
            continue
        [lost.pop(p) for p in held]
        s.new[key] = (
            'splice plate',
            5,
            12,
            4,
            'steel plate 80x40x4 under both edges, in the end bars, 2x M5 each side, match drilled',
        )
    s.bad += [('panel without a hold', s.name(p), p, 'standard', st) for p, st in lost.items()]
    for q in ('Shelf tie', 'Tunnel riser'):
        list(each(q, 'Shelf panel'))
    for p, q in (('Deck beam', 'Nose web'), ('Deck beam', 'Walkway panel')):
        list(each(p, q, False))
    for q in (
        'Drawer post N',
        'Nest spacer',
        SOLE,
        'Mast dock',
        'Tunnel divider',
        'Bearer cheek',
    ):  # not light, on the floor or on each other
        list(each('Floor slab', q, False))
    for k, L in J.items():
        for key, a, b, j in L:
            if key not in done and j['type'] != 'contact land':
                s.bad.append(('joint of a light part without a rule', *k, j['type'], key))
    small(s)
    return solid, old


def small(s):
    """Holes in the shelves for a small unit that stands on them: inputs/shelf_holes.csv. An opening is a bare hole in the sheet between two ribs, a rivet nut sits in the sheet, a thread is cut in the end bar."""
    for r in rd(H / 'inputs/shelf_holes.csv'):
        x, y, z, M = float(r['x']), float(r['y']), float(r['z']), int(r['M'] or 0)
        on = [i for i in s.src if s.name(i) == 'Shelf panel' and abs(s.hi(i, 2) - z) < 0.01]
        on = [i for i in on if s.lo(i, 0) < x < s.hi(i, 0) and s.lo(i, 1) < y < s.hi(i, 1)]
        if len(on) != 1:
            s.bad.append(('no shelf panel for this hole', r['unit'], r['what'], x, y))
            continue
        dia, deep = {'opening': (float(r['dia'] or 0), 2.0), 'rivet nut': (M + 2.0, 2.0), 'tapped': (CORE.get(M, 0), 17.5)}[r['kind']]  # fmt: skip
        s.hole('UNIT-' + r['unit'], on[0], [x, y, z], 2, -1, dia, deep, r['kind'], M or '', thread=12.0 if r['kind'] == 'tapped' else 0)  # fmt: skip
        # the hole ends in the solid bar, so it is deeper than the thread: a tap needs room for its lead


def write(s, solid, old):
    """All lists: what frame.py says about the parts that stay, and the new holes of everything that touches a light part."""
    touched = {k for k, v in s.new.items()}
    keep = [h for k, v in old.items() if k not in touched for h in v]
    assert not [h for h in keep if h['item'] in s.light], [h for h in keep if h['item'] in s.light][:3]
    holes = sorted(
        keep + s.holes,
        key=lambda h: (h['item'], h['joint'], str(h['axis']), float(h['z']), float(h['y']), float(h['x'])),
    )
    screws = [r for r in rd(SOLID / 'screws.csv') if r['joint'] not in touched] + s.screws
    n = C.Counter(str(h['item']) for h in holes)
    parts = []
    for no, r in s.part.items():
        if no in s.light:
            q = s.light[no]
            r = r | dict(
                grade=lightframe.SAID,
                size='x'.join(f'{v:g}' for v in s.box[r['ids'].split()[0]][1]),
                kg=q['kg'],
                finish=finish.PAINTED,
                load=q['load_N'],
            )
        parts.append(r | dict(holes=n[no]))
    J = []
    for key, j in solid.items():
        if key in s.new:
            t, M, L, k, fit = s.new[key]
            screw = t in ('screw', 'splice plate')
            hold = k * (ANCHOR[M] if t == 'floor anchor' else HOLD.get(M, 0)) if k else 0
            j = j | dict(
                type=t,
                screw=f'M{M}x{L}' if screw else '',
                n=k,
                style='',
                dowels='',
                torque_Nm=TORQUE[M] if screw else '',
                clamp_N='',
                SF=round(hold / float(j['design_N']), 2) if k else '',
                fit=fit,
            )
        J.append(j)
    seq = rd(SOLID / 'sequence.csv')
    place = {i: k for k, r in enumerate(seq) for i in r['members'].split()}
    text = {
        j['key']: f"{j['key']}:{j['type']}" + (f" {j['n']}x{j['screw']} {j['torque_Nm']} Nm" if j['screw'] else '')
        for j in J
    }
    said = {q.split(':')[0]: k for k, r in enumerate(seq) for q in r['joints'].split('; ') if q}
    for r in seq:
        r['joints'] = '; '.join(
            text.get(q.split(':')[0], q)
            for q in r['joints'].split('; ')
            if q and text.get(q.split(':')[0], '') and 'contact land' not in text[q.split(':')[0]]
        )
    for j in J:
        if j['key'] in s.new and j['key'] not in said and j['type'] != 'contact land':
            r = seq[max(place[i] for i in (j['part_a'], j['part_b']))]
            r['joints'] = '; '.join(q for q in (r['joints'], text[j['key']]) if q)
            r['minutes'] = round(float(r['minutes']) + 0.35 * int(j['n']), 1)
    for r in seq:
        i = r['members'].split()[0]
        if s.id.get(i) in s.light:
            r['fit'] = r['fit'].replace(s.src[i][0], s.src[i][0] + ', light part', 1)

    def save(name, R):
        with open(F / name, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, R[0], lineterminator='\n')
            w.writeheader()
            w.writerows(R)

    save('parts.csv', parts)
    save('holes.csv', holes)
    save('screws.csv', screws)
    save('joints.csv', J)
    save('sequence.csv', seq)
    out = []
    for h in s.holes:
        if h['item'] not in s.light:
            continue
        lo, size, _ = s.box[h['part']]
        k = 'xyz'.index(h['axis'])
        how = {
            'clearance': 'through',
            'tapped': f"thread M{h['M']} through" if s.box[h['part']][2] else f"thread M{h['M']} x {h['thread']:g}",
            'rivet nut': f"rivet nut M{h['M']}",
            'opening': 'opening, break the edge',
            'access': 'hole for the driver, closed with a plastic plug',
            'anchor': f"anchor M{h['M']}",
        }[h['kind']] + (', counterbore 8 x 4.4' if h['style'] == 'counterbore' else '')
        if s.name(h['part']) == 'Shelf panel' and s.new.get(h['joint'], [''] * 5)[4].startswith('into blocks'):
            how += ' in a block 40x40x20 welded under the sheet'
        p = [round(h[c] - v, 1) for c, v in zip('xyz', lo)]
        out.append(
            dict(
                no=h['item'], name=s.name(h['part']), joint=h['joint'], face=('-' if h['into'] > 0 else '+') + 'xyz'[k]
            )
            | dict(x=p[0], y=p[1], z=p[2], drill_mm=h['dia'], how=how)
        )
    save('light_holes.csv', sorted(out, key=lambda r: (r['no'], r['face'], r['how'], r['x'], r['y'], r['z'])))
    G = C.defaultdict(list)
    for j in J:
        if j['key'] in s.new and j['type'] != 'contact land':
            G[tuple(sorted((base(j['name_a']), base(j['name_b'])))), j['type'], j['screw'], j['fit']].append(j)
    save(
        'light_joints.csv',
        [
            dict(
                joint=' + '.join(k),
                number=len(v),
                type=t,
                screws=' or '.join(sorted({str(j['n']) for j in v})) + f' x {w or "anchor"}',
                how=fit,
            )
            | dict(largest_N=round(max(float(j['design_N']) for j in v)), lowest_SF=min(float(j['SF'] or 0) for j in v))
            for (k, t, w, fit), v in sorted(G.items())
        ],
    )
    light = sum(float(r['kg']) for r in parts if r['no'] in s.light)
    made = [r for r in parts if r['make'] == 'MAKE' and r['name'] != 'Floor slab']
    buy = [r for r in parts if r['make'] == 'BUY']
    t = [
        '# The shared frame',
        '',
        f"{len(made)} made parts, {sum(float(r['kg']) for r in made):,.0f} kg, and {len(buy)} bought panels. {len(s.light)} parts are light steel: tubes, and sheets with ribs ({light:,.0f} kg). "
        f"The others are cut from bar or plate. {len(screws)} screws, lowest safety factor {min(float(j['SF']) for j in J if j['SF']):g}. **Not released for manufacture or operation.**",
        '',
        '| To build it you need | File |',
        '|---|---|',
        '| Parts, with the size that is really made | [parts.csv](parts.csv) |',
        '| Holes, in the coordinates of the line | [holes.csv](holes.csv) |',
        '| Screws, joints and torque | [screws.csv](screws.csv), [joints.csv](joints.csv) |',
        '| Order of assembly | [sequence.csv](sequence.csv) |',
        '| Sheets of the light parts, holes from the corner of each part | [light_drawings.pdf](light_drawings.pdf), [light_holes.csv](light_holes.csv) |',
        '| Sheets of all other parts | [drawings.pdf](drawings.pdf) |',
        '| Steel to saw for the light parts: every length with its pieces, its parts and its grade | [light_cuts.csv](light_cuts.csv) |',
        '| Steel to buy for them | [light_stock.csv](light_stock.csv) |',
        '| Why a light part is strong enough | [light.csv](light.csv), [light_joints.csv](light_joints.csv) |',
        '| Panels of the guard round the line | [guard.csv](guard.csv), [guard_extra.csv](guard_extra.csv) with hoods, steps and cabinet stands, [guard_buy.csv](guard_buy.csv) |',
        '',
        'The first calculation used solid bars and plates. It stays in `data/frame_solid/`, because the way of assembly was checked with it. Do not build from that folder.',
        '',
        '`python -B src/frame.py --draw` makes all of this, `python -B src/lightparts.py --check` tests it.',
        '',
        '## Still needs physical or vendor evidence',
        '',
        '- A bump test on the loaded frame. The beam model (`src/framemodes.py`, [frame_modes.csv](../data/frame_modes.csv), [frame_sway.csv](../data/frame_sway.csv)) gives 1.4 to 2.7 Hz with assumed joints. That does not harm the work, as long as the tool of a machine sags less than the last column says. The same model for the first line: [frame_modes_first.csv](../data/frame_modes_first.csv), [frame_sway_first.csv](../data/frame_sway_first.csv), and for both [frame_strength.csv](../data/frame_strength.csv).',
        '- The first line does without the tunnel over the aisle, [loose.csv](../FirstLine/Frame/loose.csv). The drawn tunnel needs screws at the top of its front posts before anybody builds it: finding F362.',
        '- A pull test of one rivet nut of each size in the real tube.',
        '- A competent person must sign the drawings and the machine risk assessment.',
    ]
    (F / 'README.md').write_text('\n'.join(t) + '\n', encoding='utf-8', newline='\n')
    return J


def check(s):
    """Reads the lists again and tests them against the model. Nothing of what write() knew is used, only the files and the outside of each part."""
    bad = list(s.bad)
    parts, holes, screws, J = (
        {r[k]: r for r in rd(F / 'parts.csv')} if n == 'parts' else rd(F / f'{n}.csv')
        for n, k in (('parts', 'no'), ('holes', ''), ('screws', ''), ('joints', ''))
    )
    fl = lambda r, *k: [float(r[q]) for q in k]
    for no, r in parts.items():
        ids = r['ids'].split()
        if ids == ['B001']:
            continue
        if any(i not in s.src for i in ids):
            bad.append(('part is not in the model', no, r['name']))
        elif (
            len(ids) == 1
            and r['make'] == 'MAKE'
            and max(abs(a - b) for a, b in zip(map(float, r['size'].split('x')), s.box[ids[0]][1])) > 0.01
        ):
            bad.append(('size differs from the model', no, r['name'], r['size']))
    have = {i for r in parts.values() for i in r['ids'].split()}
    bad += [('body of the model without a line', i, r[0]) for i, r in s.src.items() if i not in have]
    by = C.defaultdict(list)
    for h in holes:
        if h['item'] not in s.light:
            continue
        i, k = h['part'], 'xyz'.index(h['axis'])
        p, r = fl(h, *'xyz'), max(float(h['dia']), float(h['cbore'] or 0)) / 2
        lo, size, w = s.box[i]
        o = [q for q in range(3) if q != k]
        sheet = s.name(i) == 'Shelf panel'
        plate = (
            h['kind'] == 'anchor' and s.name(i) in ('Deck foot', 'Edge standard') or s.name(i) == 'Sill' and k == 0
        )  # on a plate or an angle outside the tube
        capped = (
            k == 1 and s.name(i) == 'Deck beam' or k == 2 and s.name(i) in ('Edge standard', 'Deck foot')
        )  # the hole is in the end plate itself
        long = size.index(max(size))
        gaps = []  # metal between the hole and the corner of the tube, its end plate or its open end
        for q in o:
            e = min(p[q] - lo[q], lo[q] + size[q] - p[q])
            if not w or capped:
                need = 0.9
            elif q == long:
                need = {'Deck beam': 6, 'Deck foot': 8, 'Edge standard': 8}.get(s.name(i), 1) + 0.9
            else:
                need = w + 0.9
            gaps.append((e - r - need, e))
        short, edge = min(gaps)
        if not plate and short < 0:
            bad.append(
                (
                    'hole on the corner of a tube or at an edge',
                    parts[h['item']]['name'],
                    h['item'],
                    h['joint'],
                    h['kind'],
                    round(edge, 1),
                )
            )
        unit = h['joint'].startswith('UNIT-')
        if unit and k == 2 and not lo[1] + 40 - r > p[1]:
            m = int(re.search(r'(\d) ribs', s.light[h['item']]['now'])[1])
            ribs = [lo[0] + size[0] * (q + 1) / (m + 1) for q in range(m)]
            if (
                h['kind'] == 'tapped'
                or lo[1] + size[1] - p[1] < 40 + r + 1
                or min(abs(p[0] - q) for q in ribs) < r + 3.5
            ):
                bad.append(('hole of a unit in a rib or a bar', h['item'], h['joint'], h['kind'], p))
        if (
            sheet
            and k == 2
            and not (unit and h['kind'] in ('opening', 'rivet nut'))
            and 'block' not in next((q['fit'] for q in J if q['key'] == h['joint']), '')
            and min(p[1] - lo[1], lo[1] + size[1] - p[1]) > 40 - r
        ):
            bad.append(('hole beside the end bar', h['item'], h['joint']))
        if sheet and h['kind'] == 'tapped' and float(h['depth']) < float(h['thread'] or 0) + 0.8 * float(h['M']):
            bad.append(('thread to the bottom of a hole that ends in the metal', h['item'], h['joint'], f"M{h['M']}", h['depth']))  # fmt: skip
        if sheet and k == 1 and not lo[2] + r <= p[2] <= lo[2] + 20 - r:
            bad.append(('hole above the end bar', h['item'], h['joint']))
        side = round(p[k] - lo[k], 1) if plate or not w else 'near' if p[k] - lo[k] < size[k] / 2 else 'far'
        by[i, k, side].append((p[o[0]], p[o[1]], r, h))
    for (i, k, _), L in by.items():
        for a, b in itertools.combinations(L, 2):
            if math.hypot(a[0] - b[0], a[1] - b[1]) < a[2] + b[2] + 1.0:
                bad.append(
                    ('holes meet', s.name(i), a[3]['item'], a[3]['joint'], a[3]['kind'], b[3]['joint'], b[3]['kind'])
                )
    at = C.defaultdict(set)
    [
        at[h['part'], h['axis'], h['kind'] in ('clearance',), h['joint']].add(
            tuple(round(float(h[c]), 2) for c in 'xyz' if c != h['axis'])
        )
        for h in holes
    ]
    for q in screws:
        if not {q['head_item'], q['thread_item']} & s.light.keys():
            continue
        p = tuple(round(float(q[c]), 2) for c in 'xyz' if c != q['axis'])
        if (
            p not in at[q['head_part'], q['axis'], True, q['joint']]
            or p not in at[q['thread_part'], q['axis'], False, q['joint']]
        ):
            bad.append(('screw without a hole on both sides', q['joint'], p))
        w = s.box[q['head_part']][2]
        if w and q['M'] != '8' and p not in at[q['head_part'], q['axis'], False, q['joint']]:
            bad.append(('head in a closed tube', q['joint'], p))
    n = C.Counter(q['joint'] for q in screws)
    for j in J:
        if j['type'] == 'screw' and n[j['key']] != int(j['n']):
            bad.append(('number of screws differs', j['key'], j['n'], n[j['key']]))
        if j['SF'] and float(j['SF']) < 2 and j['type'] != 'contact land':
            bad.append(('holds less than twice the load', j['key'], j['name_a'], j['name_b'], j['SF']))
    B = [(i, *s.box[i][:2]) for i in s.src]
    B += [
        (f'{i} foot plate', [s.lo(i, 0) - 40, s.lo(i, 1), 0], [180, 50, 8]) for i in s.src if s.name(i) == 'Deck foot'
    ]
    B += [
        (
            f'{h["part"]} angle',
            [min(float(h['x']), float(h['x']) + 45 * -float(h['into'])), float(h['y']) - 25, float(h['z']) - 20],
            [45, 50, 40],
        )
        for h in holes
        if h['kind'] == 'clearance' and h['axis'] == 'x' and s.src.get(h['part'], ['?'])[0] == 'Sill'
    ]
    was = lambda i: i in s.src and s.id[i] in s.light
    for (i, a, u), (j, b, v) in itertools.combinations(B, 2):
        if not (was(i) or was(j) or ' ' in i + j) or i.split()[0] == j.split()[0]:
            continue
        g = [min(a[k] + u[k], b[k] + v[k]) - max(a[k], b[k]) for k in range(3)]
        if min(g) > 0.05:
            bad.append(
                (
                    'light part runs into another part',
                    i,
                    s.name(i.split()[0]),
                    j,
                    s.name(j.split()[0]),
                    [round(q, 1) for q in g],
                )
            )
    return bad, len(holes), len(screws), J


def main():
    s = Lists()
    if '--check' not in sys.argv:
        write(s, *joints(s))
    bad, nh, ns, J = check(s)
    print(
        f"frame lists: {len(s.part)} lines, {len(s.light)} of them light parts | {nh} holes, {ns} screws | lowest safety factor of a joint {min(float(j['SF']) for j in J if j['SF'] and j['type'] != 'contact land')} | faults {len(bad)}"
    )
    print(C.Counter(b[0] for b in bad)) if bad else None
    [print('  ', *b) for b in bad[:40]]
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
