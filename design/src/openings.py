"""Every machine is loaded from the aisle. The study's front straps stood every 245 mm and left 173 mm between them, so trays could not pass.
This finds the way straight out for each work piece, then moves the straps that stand in it to the nearest free place on the same shelf edge.
Writes openings.csv (what passes where) and straps.json (new strap positions, read by frame.py). Run with --check to test the result against the finished frame.
"""

import csv, json, pathlib, sys

sys.dont_write_bytecode = True
import numpy as np, rails

H = pathlib.Path(__file__).resolve().parents[1]
SIDE = 15.0
LIFTS = (0, 3, 8, 15, 30, 60, 120, 200)  # clearance each side of the piece; how far it may first be raised, mm
PART = {'N05': 'stock'}  # tools are changed at the magazine; the test piece in the spindle stays there
BODY = (1300.0, 1700.0)  # a person at the south and north shelf needs the aisle free this far
FLOOR, LAST_X = 923.0, 4780.0  # top of the floor of the aisle and its end towards the lift: WALK_X of frame.py
POST = 2138  # strap below the tunnel post that stands at x 2160 to 2236
OWN = {'N17': 'moves its own tote on belts', 'N01': 'the crane itself'}


def frame_rows():
    return json.loads((H / 'data/frame_source.json').read_text())


def transform(n):
    d, M = rails.mounts()
    a, t = M[n], d[n]

    def f(lo, hi):
        p = [np.array(c, float) * a['sign'] + a['offset'] for c in (lo, hi)]
        if t['yaw']:
            p = [np.array([-q[1], q[0], q[2]]) for q in p]
        p = [q + np.array(t['offset']) for q in p]
        return np.minimum(*p), np.maximum(*p)

    return f


LANE = {}  # way out of each work piece, room coordinates
AISLE = [[44, 880, 893], [4540, 2120, 2795]]  # standing room above the floor
PIECE = {}  # work piece and the machine's own parts in the hand-over pose, for layout.py


def real_bodies(g):
    """{machine: motors, stages, brackets and bought items at their real size and place, with the group that carries them}, and the drawn parts they replace."""
    import bodies, re

    E = {m: list(L) for m, L in bodies.load(motors=False).items()}
    bare = lambda t: re.sub(r' wall ?\d', '', t)
    for f, name in (('data/motor_space.csv', 'motor'), ('Parts/choice.csv', '')):
        for r in csv.DictReader(open(H / f, encoding='utf-8')):
            size = r['box'] or r.get('body_mm', '')
            if not r['centre'] or size.count('x') != 2 or r['machine'] not in g:
                continue
            gr = r.get('group') or next(
                (p['group'] for p in g[r['machine']]['parts'] if bare(p['name']) == r['item'].split(' + ')[0]), 'fixed'
            )
            E.setdefault(r['machine'], []).append(
                dict(
                    name=(r['item'] + ' ' + name).strip(),
                    group=gr,
                    centre=[float(v) for v in r['centre'].split()],
                    size=[float(v) for v in size.split('x')],
                )
            )
    return E, bodies.replaced()


def control_rails():
    out = []
    for r in csv.DictReader(open(H / 'Electrical/rails.csv', encoding='utf-8')):
        lo = np.array([float(r[k]) for k in 'xyz'])
        out.append(('control rail ' + r['rail'], lo, lo + [float(v) for v in r['box'].split('x')]))
    return out


def ways(solid, real=False):
    """For each machine: the pose, group and lift with the fewest parts in the way of the main work piece, going straight to the aisle."""
    g = json.loads((H / 'data/source.json').read_text())
    W = rails.world()
    out = []
    EX, GONE = real_bodies(g) if real else ({}, {})
    mine = lambda m: [p for p in g[m]['parts'] if not p['payload'] and p['id'] not in GONE.get(m, ())] + EX.get(m, [])
    REST = {}  # every machine as it stands when the door opens: at rest, in the pose its record starts with
    for n in W:
        m = 'N02' if n.startswith('N02') else n
        f = transform(n)
        o = (g[m]['poses'] or [{}])[0]
        z = [0, 0, 0]
        REST[n] = [
            f(
                *(
                    np.array(p['centre']) + s * np.array(p['size']) / 2 + np.array((o.get(p['group']) or z)[:3], float)
                    for s in (-1, 1)
                )
            )
            for p in mine(m)
        ]
    for n in sorted(W):
        if n.startswith('N02') or n in OWN:
            continue
        q = g[n]
        f = transform(n)
        lo0, hi0 = W[n][0][:, 0].min(0), W[n][0][:, 1].max(0)
        side = 1 if (lo0[1] + hi0[1]) / 2 > 1500 else -1
        z = [0, 0, 0]
        bx = lambda p, o: f(
            *(
                np.array(p['centre']) + s * np.array(p['size']) / 2 + np.array((o.get(p['group']) or z)[:3], float)
                for s in (-1, 1)
            )
        )
        pay = [p for p in q['parts'] if p['payload']]
        row = dict(
            machine=n,
            side='north' if side > 0 else 'south',
            piece='',
            kg='',
            size='',
            x0='',
            x1='',
            z0='',
            z1='',
            pose='',
            lift='',
            own='',
            frame='',
            neighbour='',
            reach_mm='',
            above_floor_mm='',
            by_hand='',
        )
        if not pay:
            out.append(dict(row, piece='none'))
            continue
        w = {}
        [w.__setitem__(p['group'], w.get(p['group'], 0) + p['product_g']) for p in pay]
        k = max(w, key=w.get)
        ps = [p for p in pay if p['group'] == k]
        if n in PART:
            k = PART[n]
            ps = [p for p in pay if p['group'].startswith(k)]
            w[k] = max(p['product_g'] for p in ps)
        best = None
        for i, o in enumerate(q['poses'] or [{}]):
            own = [(p['name'], *bx(p, o)) for p in mine(n)]
            A = [bx(p, o) for p in ps]
            a = np.min([v for v, _ in A], 0) + 1
            b = np.max([v for _, v in A], 0) - 1
            for dz in LIFTS:
                sl, sh = a + [0, 0, dz], b + [0, 0, dz]
                if side > 0:
                    sl[1] = min(sl[1], BODY[1])
                else:
                    sh[1] = max(sh[1], BODY[0])
                top = b + [0, 0, dz]
                bot = np.array([a[0], a[1], b[2] - 1])
                hit = {
                    nm
                    for nm, lo, hi in own
                    if np.all(lo < sh) and np.all(hi > sl) or dz and np.all(lo < top) and np.all(hi > bot)
                }
                fr = [s[0] for s in solid if np.all(s[1] < sh) and np.all(s[2] > sl)]
                c = (len(fr), len(hit), dz, i) if real else (len(hit), len(fr), dz, i)
                if best is None or c < best[0]:
                    best = (c, sl, sh, hit, fr, a, b)
        c, sl, sh, hit, fr, a, b = best
        mid = (a + b) / 2
        reach = max(0, (mid[1] - 2131) if side > 0 else 864 - mid[1])
        high = a[2] - FLOOR
        PIECE[n] = (
            a + [0, 0, c[2]],
            b + [0, 0, c[2]],
            [
                (lo, hi)
                for nm, lo, hi in [
                    (p['name'], *bx(p, (q['poses'] or [{}])[c[3]])) for p in q['parts'] if not p['payload']
                ]
            ],
            len(hit),
        )
        LANE[n] = [sl.round(1).tolist(), sh.round(1).tolist()]
        near = sorted({k for k, B in REST.items() if k != n for lo, hi in B if np.all(lo < sh) and np.all(hi > sl)})
        how = (
            'kneel'
            if high < 350 or mid[0] < 2236 and side < 0 and a[2] < 1850
            else 'stand (with N18 in the 460 mm gap beside its tunnel)' if mid[0] < 2236 else 'stand'
        )
        how += ', with tongs or a hand-held suction cup' if reach > 600 else ''
        how += ', turn or tilt it past ' + sorted(hit)[0] if hit else ''
        how += f', reach {mid[0] - LAST_X:.0f} mm sideways past the end of the floor' if mid[0] > LAST_X else ''
        out.append(
            dict(
                row,
                piece=k,
                kg=round(w[k] / 1000, 2),
                size='x'.join(f'{v:.0f}' for v in b - a + 2),
                x0=round(a[0] - 1),
                x1=round(b[0] + 1),
                z0=round(sl[2] - 1),
                z1=round(sh[2] + 1),
                pose=c[3],
                lift=c[2],
                own=' | '.join(sorted(hit)),
                frame=' | '.join(sorted(set(fr))),
                neighbour=' | '.join(near),
                reach_mm=round(reach),
                above_floor_mm=round(high),
                by_hand=how,
            )
        )
    return out


def room():
    """More places at the front that stay free for loading, inputs/loading_room.csv: (north, x0, x1, z0, z1, machine)."""
    with open(H / 'inputs/loading_room.csv', encoding='utf-8', newline='') as f:
        return [
            (r['side'] == 'north', *(float(r[k]) for k in ('x0', 'x1', 'z0', 'z1')), r['machine'])
            for r in csv.DictReader(f)
        ]


def slanting(g):
    """Long pieces that go in slanting, inputs/loading_ways.csv: x and z of the lower front edge in the machine and the angle, nose down.
    What do they meet on the way, with everything at its real size and that much air over and under them?"""
    EX, GONE = real_bodies(g)
    pose = {r['machine']: int(r['pose'] or 0) for r in csv.DictReader(open(H / 'data/openings.csv', encoding='utf-8'))}
    out = []
    for r in csv.DictReader(open(H / 'inputs/loading_ways.csv', encoding='utf-8')):
        m, air = r['machine'], float(r['air'])
        o = g[m]['poses'][pose[m]]
        place = lambda p: np.array(p['centre'], float) + np.array((o.get(p['group']) or [0, 0, 0])[:3], float)
        goods = [p for p in g[m]['parts'] if p['payload'] and p['group'] == r['piece']]
        lo = np.min([place(p) - np.array(p['size']) / 2 for p in goods], axis=0)
        hi = np.max([place(p) + np.array(p['size']) / 2 for p in goods], axis=0)
        long, wide, high = hi - lo
        P = [p for p in g[m]['parts'] if not p['payload'] and p['id'] not in GONE.get(m, ())] + EX.get(m, [])
        P = [
            p for p in P if abs(place(p)[1] - (lo[1] + hi[1]) / 2) < (wide + p['size'][1]) / 2 - 0.5
        ]  # beside it is another matter
        mid = np.array([place(p)[[0, 2]] for p in P])
        half = np.array([p['size'] for p in P], float)[:, [0, 2]] / 2
        way = np.array([[float(v) for v in q.split()] for q in r['way'].split('|')])
        s = -1 if r['nose'] == '-x' else 1
        met = {}
        for a, b in zip(way, way[1:]):
            for u in np.linspace(0, 1, int(max(abs(b - a) / (3, 1, 0.5))) + 2):
                x, z, deg = a + (b - a) * u
                c, d = np.cos(np.radians(deg)), np.sin(np.radians(deg))
                along, up = np.array([s * c, -d]), np.array([s * d, c])
                to = mid - ([x, z] - along * long / 2 + up * high / 2)
                size = np.array([long / 2, high / 2 + air])
                R = np.abs(np.array([along, up]))
                hit = np.all(np.abs(to) < half + size @ R - 0.01, axis=1)
                hit &= np.all(np.abs(to @ np.array([along, up]).T) < size + half @ R.T - 0.01, axis=1)
                met.update((P[i]['name'], f'at x {x:.0f}') for i in np.flatnonzero(hit))
        out += [(m, f"{r['piece']} meets {n} {w}") for n, w in met.items()]
    return out


def straps(rows):
    return [(i, r) for i, r in enumerate(rows) if r[0].startswith('Nose web')]


def main():
    import frame

    rows = frame.rows(False)
    solid = [
        (r[0], np.array(r[1:4], float), np.array(r[1:4], float) + np.array(r[4:7], float))
        for r in rows
        if not r[0].startswith('Nose web')
    ]
    W = ways(solid)
    S = straps(rows)
    out = {}
    bad = []
    need = [
        (w['side'] == 'north', w['x0'] - SIDE, w['x1'] + SIDE, w['z0'] - 5, w['z1'] + 5, w['machine'])
        for w in W
        if w['piece'] != 'none'
    ] + room()
    # what a machine moves out through the front stays free as well
    G = rails.world()
    src = json.loads((H / 'data/source.json').read_text())
    more = {}  # its drives need their room too
    for n in G:
        m = 'N02' if n.startswith('N02') else n
        f = transform(n)
        ps = src[m]['poses'] or [{}]
        for gr, lo, hi in json.loads((H / 'inputs/drive_room.json').read_text())['room'].get(m, []):
            v = np.array([(o.get(gr) or [0, 0, 0])[:3] for o in ps], float)
            more.setdefault(n, []).append(np.stack(f(np.array(lo) + v.min(0), np.array(hi) + v.max(0))))
    poke = [
        (n, b[0], b[1])
        for n, (B, _) in G.items()
        for b in [*B, *more.get(n, [])]
        if n != 'N01' and (b[1][1] > 2131 > b[0][1] or b[1][1] > 864 > b[0][1])
    ]
    for key in sorted({(r[2] > 1500, r[3]) for _, r in S}):
        row = sorted(((i, r) for i, r in S if (r[2] > 1500, r[3]) == key), key=lambda v: v[1][1])
        top = key[1] + row[0][1][6]
        no = [(a, b) for n, a, b, z0, z1, _ in need if n == key[0] and z0 < top and z1 > key[1]] + [
            (b0[0] - 2, b1[0] + 2)
            for _, b0, b1 in poke
            if b0[2] < top - 0.5
            and b1[2] > key[1]
            and (b0[1] < 2136 and b1[1] > 2131 if key[0] else b0[1] < 870 and b1[1] > 864)
        ]
        seams = [32 + 410 * i for i in range(15)]
        taken = []
        free = (
            lambda x, w: all(x >= b or x + w <= a for a, b in no)
            and all(x >= b + 3 or x + w + 3 <= a for a, b in taken)
            and all(not (s - 9 < x + e < s + 9) for s in seams for e in (w / 2 - 20, w / 2 + 20))
        )
        under = (
            min(row, key=lambda v: abs(v[1][1] - POST)) if key == (False, 893) else None
        )  # one strap goes under the moved tunnel post
        if under:
            out[str(under[1][9])] = [under[1][1], POST]
            row.remove(under)
            assert all(POST >= b or POST + 120 <= a for a, b in no), 'no room under the post'
        stay = [(i, r) for i, r in row if all(r[1] >= b or r[1] + r[4] <= a for a, b in no)]
        taken = [
            (r[1], r[1] + r[4]) for _, r in stay if not (under and r[1] < POST + 123 and r[1] + r[4] > POST - 3)
        ] + ([(POST, POST + 120)] if under else [])
        stay = [v for v in stay if (v[1][1], v[1][1] + v[1][4]) in taken]
        lo, hi = row[0][1][1], row[-1][1][1] + row[-1][1][4]
        for i, r in row:
            if (i, r) in stay:
                continue
            c = [x for d in range(1, 600) for x in (r[1] - d, r[1] + d) if lo <= x and x + r[4] <= hi and free(x, r[4])]
            if not c:
                out[str(r[9])] = [r[1], None]
                continue
            out[str(r[9])] = [r[1], c[0]]
            taken.append((c[0], c[0] + r[4]))
        at = sorted(taken)
        span = max(b[0] - a[1] for a, b in zip(at, at[1:]))
        print(
            'north' if key[0] else 'south',
            f'shelf z {key[1]:.0f}',
            'straps',
            len(row),
            'moved',
            sum(1 for i, r in row if out.get(str(r[9]), [0, None])[1] is not None),
            'left out',
            sum(1 for i, r in row if str(r[9]) in out and out[str(r[9])][1] is None),
            'widest gap',
            round(span),
        )
        bad.append((span, key))
    for r in rows:  # the post under the tunnel of N18, on the machine's side of its bearer
        if r[0] == 'Tunnel riser' and r[1] > 2100 and r[2] > 500:
            out[str(r[9])] = [2210, 2160, 76]
    (H / 'data/straps.json').write_text(
        json.dumps(
            dict(
                reason='The strap stood in front of the opening through which the machine behind it is loaded. A left-out strap had no free place on its shelf edge.',
                moved=out,
            ),
            indent=1,
        )
    )
    (H / 'data/lanes.json').write_text(
        json.dumps(dict(aisle=AISLE, way=LANE))
    )  # electrical.py keeps the control rails out of these
    with open(H / 'data/openings.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, W[0], lineterminator='\n')
        w.writeheader()
        w.writerows(W)
    print('own parts in the way', [(w['machine'], w['own']) for w in W if w['own']])
    print('frame in the way besides straps', [(w['machine'], w['frame']) for w in W if w['frame']])


def edges(rows):
    """The front edge of each shelf as beams between neighbouring straps: a 22 mm plate, half a shelf's load on 205 mm of its depth, at 1.5 times gravity. Straps above press on it where they stand."""
    g = json.loads((H / 'data/source.json').read_text())
    W = rails.world()
    kg = {m: sum(p['product_g'] for p in q['parts']) / 1000 for m, q in g.items()}
    worst = []
    E = 69e3
    I = 205 * 22**3 / 12
    for north in (False, True):
        P = {}  # load that each strap brings down, by level
        for z in (2322.0, 1853.0, 1384.0):
            below = sorted(
                (
                    r
                    for r in rows
                    if r[0].startswith(('Nose web', 'Tunnel riser'))
                    and (r[2] > 1500) == north
                    and abs(r[3] + r[6] - z) < 12
                    and 800 < r[2] < 2200
                ),
                key=lambda r: r[1],
            )
            if not below:
                continue
            xs = [(r[1], r[1] + r[4]) for r in below]
            x0, x1 = xs[0][0], xs[-1][1]
            q = np.full(int(x1 - x0) + 1, 1.5 * 9.81 * 828 * 22 * 2.7e-6 / 2)  # half the plate, N per mm
            for n, (B, _) in W.items():
                lo, hi = B[:, 0].min(0), B[:, 1].max(0)
                if n != 'N01' and abs(lo[2] - z) < 60 and ((lo[1] + hi[1]) / 2 > 1500) == north:
                    a, b = int(max(0, lo[0] - x0)), int(min(len(q), hi[0] - x0))
                    if b > a:
                        q[a:b] += (
                            1.5
                            * 9.81
                            * kg['N02' if n.startswith('N02') else n]
                            * (4 if n.startswith('N02') and abs(lo[2] - z) < 5 else 1)
                            / 2
                            / (b - a)
                        )
            pts = [(c - x0, v) for (c, v) in P.get('up', [])]
            load = {}
            k = np.arange(len(q))
            mids = [(a + b) / 2 - x0 for a, b in xs]
            for i in range(len(xs) - 1):
                a, b = xs[i][1] - x0, xs[i + 1][0] - x0
                L = b - a
                w = q[int(a) : int(b)].sum()
                p = [(c, v) for c, v in pts if a < c < b]
                M = w * L / 8 + sum(v * (c - a) * (b - c) / L for c, v in p)
                d = 5 * w * L**3 / 384 / E / I + sum(v * L**3 / 48 / E / I for c, v in p)
                worst.append((round(d, 3), round(M * 11 / I, 1), 'north' if north else 'south', z, round(L)))
            for i, m in enumerate(mids):
                a = (mids[i - 1] + m) / 2 if i else 0
                b = (m + mids[i + 1]) / 2 if i + 1 < len(mids) else len(q)
                load[i] = q[int(a) : int(b)].sum() + sum(v for c, v in pts if a <= c < b)
                t = below[i][5]
                L = below[i][6]
                worst.append(
                    (0, 0, 'strap', round(load[i] / (np.pi**2 * 2e5 * below[i][4] * t**3 / 12 / L**2), 3), below[i][0])
                )
            P['up'] = [(m + x0, load[i]) for i, m in enumerate(mids)]
    return (
        max(v for v in worst if v[2] != 'strap'),
        max(v[1] for v in worst if v[2] != 'strap'),
        max((v[3], v[4]) for v in worst if v[2] == 'strap'),
    )


def final():
    """The list for the people who load the machines, with everything at its real size."""
    W = ways(
        [(r[0], np.array(r[1:4], float), np.array(r[1:4], float) + np.array(r[4:7], float)) for r in frame_rows()]
        + control_rails(),
        True,
    )
    with open(H / 'data/openings.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, W[0], lineterminator='\n')
        w.writeheader()
        w.writerows(W)


def check():
    rows = frame_rows()
    d, st, eu = edges(rows)
    solid = [
        (r[0], np.array(r[1:4], float), np.array(r[1:4], float) + np.array(r[4:7], float)) for r in rows
    ] + control_rails()
    W = ways(solid, True)
    bad = (
        [(w['machine'], w['frame']) for w in W if w['frame']]
        + [(w['machine'], 'behind ' + w['neighbour']) for w in W if w['neighbour']]
        + [
            (w['machine'], 'behind N18')
            for w in W
            if w['by_hand']
            and w['machine'] != 'N18'
            and w['side'] == 'south'
            and w['z0'] > 1800
            and (w['x0'] + w['x1']) / 2 < 2236
        ]
        + [
            (w['machine'], 'out of reach')
            for w in W
            if w['by_hand']
            and (
                w['reach_mm'] > 800
                or w['above_floor_mm'] > 1700
                or float(w['kg']) > 10
                or (w['x0'] + w['x1']) / 2 > LAST_X + 600
            )
        ]
    )
    bad += [
        (m, 'room for loading taken by ' + r[0])
        for north, x0, x1, z0, z1, m in room()
        for r in rows
        if (r[2] > 1500) == north
        and r[2] < 2136 - 1
        and r[2] + r[5] > 864 + 1
        and r[1] < x1
        and r[1] + r[4] > x0
        and r[3] < z1
        and r[3] + r[6] > z0
    ]
    bad += slanting(json.loads((H / 'data/source.json').read_text()))
    bad += [
        (n, 'stands in the aisle')
        for n, a, b in control_rails()
        if np.all(a < np.array(AISLE[1]) - 1) and np.all(b > np.array(AISLE[0]) + 1)
    ]
    far = [w for w in W if w['by_hand']]
    print(
        f"by hand from the floor: {len(far)} | farthest {max((w['reach_mm'], w['machine']) for w in far)} | highest {max((w['above_floor_mm'], w['machine']) for w in far)} | heaviest {max((float(w['kg']), w['machine']) for w in far)} | with a tool {sum(w['reach_mm'] > 600 for w in far)}"
    )
    print(
        'openings',
        sum(w['piece'] != 'none' for w in W),
        'work pieces |',
        'frame in the way',
        bad,
        '| to be turned or tilted past an own part',
        {w['machine']: w['own'] for w in W if w['own']},
    )
    print(
        f'shelf edges at 1.5 g: most bend {d[0]} mm ({d[2]} shelf {d[3]:.0f}, {d[4]} mm between straps), highest stress {st} MPa, fullest strap {eu[0]:.0%} of its buckling load'
    )
    return 1 if bad or d[0] > 0.5 or st > 80 or eu[0] > 0.5 else 0


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else final() if '--real' in sys.argv else main())
