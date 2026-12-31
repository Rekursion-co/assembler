"""The made pieces that bolt every linear unit, rail, screw line and rack of stages.json to the machine. Each piece starts at the screw holes already planned
for the drawn stage, or at a face of the neighbouring part, and runs through free space to the bought part. Free means: in every recorded pose, clear of the
machine, its neighbours, all motors and all pieces placed before. Writes Stages/adapters.csv and Stages/shapes.json."""

import random, csv, json, math, pathlib, re, sys, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np
import holders, stages, bodies
from brackets import swept, box
from stages import FIX, find

H = pathlib.Path(__file__).resolve().parents[1]
rd = stages.rd
HOUSE = {
    (e['machine'], e['item'])
    for f in ('plan', 'own')
    if (H / f'Slides/{f}.json').exists()
    for e in json.loads((H / f'Slides/{f}.json').read_text())
}
NEEDLESS = {(r['machine'], r['item']) for r in rd(H / 'Parts/choice.csv') if r['how'] == 'none'}
G = 4.0
E_AL = 69e3
SECTIONS = [
    (24.0,) * 3,
    (16.0,) * 3,
    (12.0,) * 3,
    (6.0, 24.0, 24.0),
    (24.0, 6.0, 24.0),
    (24.0, 24.0, 6.0),
    (9.0,) * 3,
    (6.0, 14.0, 14.0),
    (14.0, 6.0, 14.0),
    (14.0, 14.0, 6.0),
]


def touch(a, b, k, s, area=100.0):
    """True if face (k, s) of box a lies on box b with at least this contact area."""
    if abs((a[1][k] if s > 0 else a[0][k]) - (b[0][k] if s > 0 else b[1][k])) > 0.6:
        return False
    w = [min(a[1][i], b[1][i]) - max(a[0][i], b[0][i]) for i in range(3) if i != k]
    return min(w) >= 6 and w[0] * w[1] >= area


def last_mm(c, h, near, ob):
    """End of a bar at this place, drawn out to the face of the nearest target. Returns the box, whether it is free, and the target."""
    e = np.array([c - h, c + h])
    t = min(near, key=lambda t: float(np.linalg.norm(np.maximum(np.maximum(t[0] - e[1], e[0] - t[1]), 0))))
    for i in range(3):
        if t[0][i] > e[1][i]:
            e[1][i] = t[0][i]
        elif t[1][i] < e[0][i]:
            e[0][i] = t[1][i]
    return e, bool(stages.clear(e[None, 0], e[None, 1], ob)[0]), t


def barred(b, k, h_):
    """Thickness of the bar behind a small rail: what is left beside the rail and its carriage. The width of the carriage tells the size of the rail."""
    w = next(i for i in range(3) if i not in (k, h_))
    wd = b[1][w] - b[0][w]
    return b[1][h_] - b[0][h_] - (6 if wd < 13 else 8 if wd < 18 else 10 if wd < 21 else 13 if wd < 28 else 16)


def slab(b, ax, up, ob, most=8.0):
    """Foot or flange: this box made as thick as there is room for along one axis, away from the face it lies on. up: the face is its low side."""
    for th in (most, 6.0, 5.0, 4.0, 3.0):
        t = b.copy()
        t[(1, ax) if up else (0, ax)] = t[(0, ax) if up else (1, ax)] + (th if up else -th)
        if stages.clear(t[None, 0], t[None, 1], ob)[0]:
            return t


REACH = [110.0]  # how far from a body to look for something to hold on to; doubled for what finds nothing


def route(B, faces, T, ob, w, zone, k_long):
    """Shortest bar of cross section w (x, y, z) from a face of box B to one of the boxes T, moving along the axes. Returns its boxes and length."""
    best = None
    h = np.array(w, float) / 2
    for ax, sd in faces:
        lo, hi = B[0].copy(), B[1].copy()
        lo[k_long], hi[k_long] = zone
        R0, R1 = lo - REACH[0], hi + REACH[0]
        near = [t for t in T if np.all(t[0] < R1) and np.all(t[1] > R0)]
        if not near:
            continue
        o = (lo + hi) / 2
        o[ax] = (B[1][ax] + h[ax]) if sd > 0 else (B[0][ax] - h[ax])
        n0 = np.floor((o - R0) / G).astype(int)
        n1 = np.floor((R1 - o) / G).astype(int)
        N = n0 + n1 + 1
        org = o - n0 * G
        free = np.ones(N, bool)
        idx = lambda a, b: tuple(
            slice(
                int(max(math.ceil((a[i] - org[i]) / G - 1e-6), 0)),
                int(max(math.floor((b[i] - org[i]) / G + 1e-6) + 1, 0)),
            )
            for i in range(3)
        )
        for b in ob[np.all((ob[:, 0] < R1 + h) & (ob[:, 1] > R0 - h), 1)]:
            free[idx(b[0] - h + 0.15, b[1] + h - 0.15)] = False
        goal = np.zeros(N, bool)
        for t in near:
            for i in range(3):
                e = np.full(3, 0.0)
                e[i] = h[i] + G - 0.1
                goal[idx(t[0] - e, t[1] + e)] = True
        start = np.zeros(N, bool)
        a, b = lo.copy(), hi.copy()
        a[ax] = o[ax] - 0.5
        b[ax] = o[ax] + 0.5
        start[idx(a, b)] = True
        start &= free
        goal &= free
        if not start.any() or not goal.any():
            continue
        M = np.array(N) + 2
        sh = (int(M[1] * M[2]), int(M[2]), 1)
        pad = lambda v: np.pad(v, 1).ravel()
        open_, end = pad(free), pad(goal)
        fr = np.flatnonzero(pad(start))
        dist = np.full(open_.size, -1, np.int32)
        dist[fr] = 0
        open_[fr] = False
        d = 0
        found = fr[end[fr]]  # only the front of the search is looked at in each step
        while len(fr) and not len(found) and d * G < REACH[0] * 2:
            d += 1
            nx = np.concatenate([fr + v for v in (*sh, *(-v for v in sh))])
            nx = nx[open_[nx]]
            open_[nx] = False
            fr = np.unique(nx)
            dist[fr] = d
            found = fr[end[fr]]
        if not len(found) or (best and d * G >= best[1]):
            continue
        dist = dist.reshape(M)[1:-1, 1:-1, 1:-1]
        P = np.stack(np.unravel_index(found, M), 1) - 1
        c = (lo + hi) / 2
        P = P[np.argsort(np.abs(org + P * G - c).sum(1), kind='stable')][:60]
        p = next((v for v in P if last_mm(org + v * G, h, near, ob)[1]), None)
        if p is None:
            continue
        path = [p]
        last = None
        while dist[tuple(p)] > 0:
            opt = [
                (j, s)
                for j in range(3)
                for s in (1, -1)
                if 0 <= p[j] + s < N[j] and dist[tuple(p + s * (np.arange(3) == j))] == dist[tuple(p)] - 1
            ]
            j = last if last in opt else opt[0]
            p = p + j[1] * (np.arange(3) == j[0])
            path.append(p)
            last = j
        path = [org + v * G for v in path[::-1]]
        seg = [[path[0], path[0]]]
        for v in path[1:]:
            a, b = seg[-1]
            mv = np.flatnonzero(np.abs(v - b) > 0.1)[0]
            if np.all(np.delete(np.abs(b - a), mv) < 0.1):
                seg[-1][1] = v
            else:
                seg.append([b, v])
        bx = [np.array([np.minimum(a, b) - h, np.maximum(a, b) + h]) for a, b in seg]
        e, _, t = last_mm(path[-1], h, near, ob)
        u_ = np.array([np.minimum(bx[-1][0], e[0]), np.maximum(bx[-1][1], e[1])])
        bx = (
            bx[:-1] + [u_] if stages.clear(u_[None, 0], u_[None, 1], np.concatenate([ob, B[None]]))[0] else bx + [e]
        )  # close the last few millimetres to the target face, with a block of its own where the bar would hit something
        best = (bx, d * G, (ax, sd), t)
    return best


def linked(B, faces, T, ob, w, zones, k_long):
    """True if a bar of cross section w can run from one of these faces of B to one of the boxes T: the same grid as route(), but only whether, not how."""
    from scipy.ndimage import label

    h = np.array(w, float) / 2
    R0, R1 = B[0] - REACH[0], B[1] + REACH[0]
    near = [t for t in T if np.all(t[0] < R1) and np.all(t[1] > R0)]
    if not near:
        return False
    ob = ob[np.all((ob[:, 0] < R1 + h) & (ob[:, 1] > R0 - h), 1)]
    for ax, sd in faces:
        o = B.mean(0)
        o[ax] = (B[1][ax] + h[ax]) if sd > 0 else (B[0][ax] - h[ax])
        n0 = np.floor((o - R0) / G).astype(int)
        n1 = np.floor((R1 - o) / G).astype(int)
        N = n0 + n1 + 1
        org = o - n0 * G
        lim = lambda a, b: (
            np.maximum(np.ceil((a - org) / G - 1e-6), 0).astype(int),
            np.maximum(np.floor((b - org) / G + 1e-6).astype(int) + 1, 0),
        )
        cut = lambda a, b: tuple(slice(int(v), int(z)) for v, z in zip(*lim(a, b)))
        free = np.ones(N, bool)
        for a, b in zip(*lim(ob[:, 0] - h + 0.15, ob[:, 1] + h - 0.15)):
            free[a[0] : b[0], a[1] : b[1], a[2] : b[2]] = False
        start = np.zeros(N, bool)
        for z in zones:
            a, b = B[0].copy(), B[1].copy()
            a[k_long], b[k_long] = z
            a[ax] = o[ax] - 0.5
            b[ax] = o[ax] + 0.5
            start[cut(a, b)] = True
        start &= free
        if not start.any():
            continue
        goal = np.zeros(N, bool)
        for t in near:
            for i in range(3):
                e = np.zeros(3)
                e[i] = h[i] + G - 0.1
                goal[cut(t[0] - e, t[1] + e)] = True
        goal &= free
        if not goal.any():
            continue
        lab = label(free)[0]
        hit = np.zeros(lab.max() + 1, bool)
        hit[lab[start]] = True
        P = np.argwhere(goal & hit[lab])
        if not len(P):
            continue
        P = P[np.argsort(np.abs(org + P * G - B.mean(0)).sum(1), kind='stable')]
        P = P[:60] if len(P) <= 60 else np.concatenate([P[:40], P[40 :: max((len(P) - 40) // 40, 1)]])
        if any(last_mm(org + v * G, h, near, ob)[1] for v in P):
            return True
    return False


def grow(b, ob, lim, axes, step=2.0):
    """Widens a box along the given axes inside lim as long as it stays free."""
    b = b.copy()
    for i in axes:
        for s in (0, 1):
            while True:
                t = b.copy()
                t[s, i] += step if s else -step
                if (
                    (s and t[1, i] > lim[1][i] + 0.01)
                    or (not s and t[0, i] < lim[0][i] - 0.01)
                    or not stages.clear(t[None, 0] - 0.1 * 0, t[None, 1], ob)[0]
                ):
                    break
                b = t
    return b


def thick(bxs, ob, most=32.0):
    """Lets every part of a bar grow sideways into free space, up to this width."""
    out = []
    for b in bxs:
        d = b[1] - b[0]
        L = int(np.argmax(d))
        c = b.mean(0)
        lo, hi = np.minimum(b[0], c - most / 2), np.maximum(b[1], c + most / 2)
        lo[L], hi[L] = b[0][L], b[1][L]
        out.append(grow(b, ob, [lo, hi], [i for i in range(3) if i != L]))
    return out


def sag(bxs, F, M):
    """Bending at the body, in mm: a bar held at its far end, with this force in N and moment in Nmm at the body, about its weaker side."""
    a = 0.0
    d = 0.0
    for i, b in enumerate(bxs):
        z = b[1] - b[0]
        L = int(np.argmax(z))
        w, h = sorted(np.delete(z, L))
        I = h * w**3 / 12
        ln = max(z[L] - (w if len(bxs) > 1 else 0), 4.0)
        d += (F * ((a + ln) ** 3 - a**3) / 3 + M * ((a + ln) ** 2 - a**2) / 2) / I / E_AL
        a += ln
    return d


MOM = (
    {
        (r['axis'], r['item']): max(float(r[k]) for k in ('pitch_Nm', 'yaw_Nm', 'roll_Nm')) * 1000
        for r in rd(H / 'Stages/moments.csv')
    }
    if (H / 'Stages/moments.csv').exists()
    else {}
)


def stiff(y, bend):
    """A piece that would bend more than 0.08 mm in aluminium is made in steel, three times as stiff."""
    if bend > 0.08:
        y.update(material='steel', bend_mm=round(bend * E_AL / 206e3, 3))


def b_of(t):
    return np.array(
        [[c - v / 2 for c, v in zip(t['centre'], t['size'])], [c + v / 2 for c, v in zip(t['centre'], t['size'])]]
    )


GREW = {
    ('N15', 'guide-1'),
    ('N15', 'guide1'),
}  # parts that were made larger into the place of the old drawn drive: the space of that drive is not free there


def one(a):
    """All brackets of one machine. If one finds no way, it is placed first in the next round; the best round counts."""
    best = None
    first = []
    faults = lambda out: list(
        dict.fromkeys(
            (r['item'], r['role'], r['group'])
            for r, _ in out
            if r['joint'] == 'NO WAY' or float(r['bend_mm'] or 0) > 0.1
        )
    )
    for _ in range(6):
        out = attempt(a, first)
        bad = faults(out)
        if best is None or len(bad) < best[0]:
            best = len(bad), out, bad
        new = [b for b in bad if b not in first and not b[1].startswith('tie')]
        if not new:
            break
        first = new + first
    rng = random.Random(1)
    names = [(r['item'], s['role'], s['group']) for r in a[2] for s in r['_solids'] if s['faces']]
    at = {
        (r['item'], s['role'], s['group']): (np.array(s['lo'], float), np.array(s['hi'], float))
        for r in a[2]
        for s in r['_solids']
    }
    for n in range(24):  # two bodies that shut each other out: try the bodies round them in other orders
        if not best[0]:
            break
        hot = [b for b in best[2] if b in at]
        near = [
            v
            for v in dict.fromkeys(names)
            if any(np.all(at[v][0] < at[b][1] + 90) and np.all(at[v][1] > at[b][0] - 90) for b in hot)
        ] or list(dict.fromkeys(names))
        rng.shuffle(near)
        out = attempt(a, near[: rng.randint(1, len(near))])
        bad = faults(out)
        if len(bad) < best[0]:
            best = len(bad), out, bad
    return best[1]


def attempt(a, first):
    m, q, L, holes, scr, ext, taken = a
    out = []
    taken = list(taken)
    P = {p['id']: p for p in q['parts']}
    poses = q['poses'] or [{}]
    trav = {}
    gone_ = {i for r in L for i in r['_mem']}
    for r in L:
        taken += [
            dict(
                centre=[(a + b) / 2 for a, b in zip(s['lo'], s['hi'])],
                size=[b - a for a, b in zip(s['lo'], s['hi'])],
                group=s['group'],
                of=(r['axis'], r['item'], s['role']),
                mount=bool(s['faces']),
                **(
                    {'bar': bar_(s, r['_k']), 'strong': barred((s['lo'], s['hi']), r['_k'], s['faces'][0][0]) > 15}
                    if s['role'] == 'rail' and s['faces']
                    else {}
                ),
            )
            for s in r['_solids']
        ]
    tasks = []
    rank = [
        'carriage',
        'nut',
        'belt clamp',
        'pulley block',
        'rack',
        'gearbox',
        'motor',
        'rail',
        'unit',
        'fixed block',
        'free block',
    ]
    for r in L:
        mem = set(r['_mem'])
        own = [P[i] for i in mem if i in P]
        k = r['_k']
        elo = np.min([box(p)[0] for p in own], 0).astype(float)
        ehi = np.max([box(p)[1] for p in own], 0).astype(float)
        g0 = (
            [p['group'] for p in own if stages.nm(p['name']) == r['item'].split(' + ')[0]] or [r['_solids'][0]['group']]
        )[0]
        pads = C.defaultdict(list)
        for oth in {
            (s['thread_part'] if s['head_part'] in mem else s['head_part'])
            for s in scr
            if (s['head_part'] in mem) != (s['thread_part'] in mem)
        }:
            if oth not in P or P[oth]['payload'] or oth in gone_:
                continue
            by = C.defaultdict(list)
            [
                by[h[2], h[3]].append(h)
                for h in holders.screws([s for s in scr if oth in (s['head_part'], s['thread_part'])], holes, mem)
            ]
            for (kk, d), hs in by.items():
                pt = np.array([h[1] for h in hs])
                M = max(h[4] for h in hs)
                t = max(8.0, max(h[5] for h in hs) + 1.5)
                lo, hi = pt.min(0) - M - 2, pt.max(0) + M + 2
                lo[kk], hi[kk] = sorted((pt[0][kk], pt[0][kk] + d * t))
                pads[P[oth]['group']].append((np.array([lo, hi]), hs, P[oth]['name']))
        tasks += [
            (r, s, mem, k, elo, ehi, pads)
            for s in sorted((s for s in r['_solids'] if s['faces']), key=lambda s: rank.index(s['role']))
        ]
    linked = set()
    old, piece = pieces(q, L)
    drawn = {find(old, ('p', p['id'])) for p in q['parts'] if not p['payload'] and p['id'] not in gone_}
    mine_ = {(r['axis'], r['item'], s['role'], s['group']): piece(r, s['group']) for r in L for s in r['_solids']}
    SEAT = ('rail', 'unit')

    def again(todo):
        """Hands out the bodies. One that finds no way waits until others are fixed, because their pieces may carry it."""
        while todo:
            later = []
            done = False
            for t in todo:
                n, nt = len(out), len(taken)
                yield t
                new = [v[0] for v in out[n:]]
                if new and any(v['joint'] == 'NO WAY' for v in new):
                    later.append((t, out[n:]))
                    del out[n:]
                    del taken[nt:]
                elif new:
                    linked.add((t[0]['axis'], t[0]['item'], t[1]['role'], t[1]['group']))
                    done = True
            if not done and REACH[0] == 110.0 and later:
                REACH[0] = 230.0
                todo = [t for t, _ in later]
                continue
            if not done:
                out.extend(v for _, o in later for v in o)
                break
            REACH[0] = 110.0
            todo = [t for t, _ in later]
        REACH[0] = 110.0

    for r, s, mem, k, elo, ehi, pads in again(
        sorted(
            tasks,
            key=lambda t: (
                first.index((t[0]['item'], t[1]['role'], t[1]['group']))
                if (t[0]['item'], t[1]['role'], t[1]['group']) in first
                else 99
            ),
        )
    ):
        gr = s['group']
        B = np.array([s['lo'], s['hi']], float)
        if gr not in trav:
            ids, bx = stages.travels(q, gr)
            bx = stages.loose(q, ids, bx, gr)
            T_ = np.array([(p.get(gr) or [0, 0, 0])[:3] for p in poses], float)
            e = np.stack([ext[:, 0] - T_.max(0), ext[:, 1] - T_.min(0)], 1)
            trav[gr] = ids, bx, e
        ids, bx, e = trav[gr]
        lim = B[0] - 280, B[1] + 280
        nearb = lambda v: v[np.all((v[:, 0] < lim[1]) & (v[:, 1] > lim[0]), 1)]
        thr = stages.THROUGH.get((m, r['item']))
        skip = gone_ | (
            {p['id'] for p in q['parts'] if p['name'] == thr[0]} if thr and s['role'] in ('nut', 'carriage') else set()
        )
        mine = np.concatenate([np.array([b for t in taken for b in swept(q, t, gr)], float).reshape(-1, 2, 3)])
        isu = np.array([str(i)[0] == 'U' for i in ids], bool)
        ob = np.concatenate([nearb(bx[~np.isin(ids, list(skip)) & ~isu]), nearb(e)])
        ob = stages.outer(ob)
        ob = stages.carves(ob, [P[i] for i in gone_ if i in P and P[i]['group'] == gr])
        ob = np.concatenate(
            [
                ob,
                nearb(bx[isu]),
                nearb(mine),
                *[np.array([box(p)], float) for p in q['parts'] if (m, p['name']) in GREW and p['group'] == gr],
            ]
        )
        peers = [
            p
            for p in q['parts']
            if p['group'] == gr and not p['payload'] and p['id'] not in gone_ and (m, p['name']) not in NEEDLESS
        ]
        peers = [p for p in peers if p['material'] not in bodies.WEAK or (m, bodies.bare(p['name'])) in HOUSE] or peers
        pb = [np.array(box(p), float) for p in peers]
        row = dict(
            machine=m,
            axis=r['axis'],
            item=r['item'],
            role=s['role'],
            group=gr,
            joint='',
            to='',
            bar='',
            length='',
            bend_mm='',
            beam_mm='',
            volume_cm3='',
            boxes=0,
            screws='',
            material='aluminium',
        )
        full_ = B
        bar = B.copy()
        if s['role'] == 'rail':
            h_, u_ = s['faces'][0]
            th_ = barred(B, k, h_)
            bar[0, h_], bar[1, h_] = (B[1, h_] - th_, B[1, h_]) if u_ > 0 else (B[0, h_], B[0, h_] + th_)
        carried = [np.array(c, float) for gg, c in r['_carry'] if gg == gr]
        kb = lambda t: (*t['of'], t['group'])
        own_ = (r['axis'], r['item'])
        pc_ = mine_[r['axis'], r['item'], s['role'], gr]
        near_t = [
            t
            for t in taken
            if t['group'] == gr
            and not t.get('adapter')
            and kb(t) in linked
            and (
                (
                    t['of'][:2] != own_
                    and (
                        t['of'][2] in ('carriage', 'nut', 'unit', 'rail', 'rack')
                        or t['of'][2] == 'motor'
                        and t.get('mount')
                    )
                )
                or (
                    (
                        s['role'] == 'pulley block'
                        or pc_ not in drawn
                        or t.get('strong')
                        and s['role'] in ('fixed block', 'free block')
                    )
                    and t['of'][:2] == own_
                    and t['of'][2] == 'rail'
                )
            )
        ]
        near_stage = [back(b_of(t), t) for t in near_t]
        names = (
            [p['name'] for p in peers]
            + ['moving face of the lift under it'] * len(carried)
            + [f"{t['of'][2]} of {t['of'][1]}" for t in near_t]
        )
        keys = [('p', p['id']) for p in peers] + [('c', gr)] * len(carried) + [('b', kb(t)) for t in near_t]
        pb = pb + carried + near_stage
        row['_k'] = (r['axis'], r['item'], s['role'], gr)
        if (
            pc_ not in drawn
            and not carried
            and not any(mine_[k_] == pc_ for k_ in linked)
            and not (s['role'] in ('carriage', 'nut') and any(p['material'] not in bodies.WEAK for p in peers))
        ):  # nothing drawn is left in this group: its first rail or unit is the base that the others hold on to. A carriage always gets its own screws where the group has a part
            base = s['role'] in SEAT or not any(
                t[1]['role'] in SEAT and mine_[t[0]['axis'], t[0]['item'], t[1]['role'], t[1]['group']] == pc_
                for t in tasks
            )
            row.update(joint='base of its group' if base else 'NO WAY')
            row['_t'] = ('b', row['_k'])
            out.append((row, None))
            continue
        twin_ = [
            t
            for t in taken
            if t.get('adapter') and t['group'] == gr and (t['of'][0] == r['axis'] or mine_.get(kb(t)) == pc_)
        ]
        twin = [b_of(t) for t in twin_]
        keys += [('b', kb(t)) for t in twin_]
        fcs = stages.faces_(s, k)
        kz, cut = stages.spans(s, k)
        long_ = len(cut) > 1
        sup = []
        Fb = float(r.get('_beam') or 60.0)
        enough = lambda: bool(sup) and (not long_ or stages.beam(s, k, sup, Fb) <= stages.BEND * 1.02)
        lim_ = lambda b, ax: (
            b
            if ax == kz
            else np.array(
                [np.where(np.arange(3) == kz, cut[0][0], b[0]), np.where(np.arange(3) == kz, cut[-1][1], b[1])]
            )
        )  # only the stretch where a bracket may take hold
        for n, b, y_ in sorted(
            zip(names + ['the piece of the other side'] * len(twin), pb + twin, keys),
            key=lambda v: -(min(B[1][k], v[1][1][k]) - max(B[0][k], v[1][0][k])),
        ):
            if not any(
                touch(lim_(bar if s['role'] == 'rail' and tuple(f) != tuple(s['faces'][0]) else B, f[0]), b, *f)
                for f in fcs
            ):
                continue
            sup.append((max(B[0][k], b[0][k]), min(B[1][k], b[1][k])))
            out.append((dict(row, joint='bolts straight on', to=n, _t=y_), None))
            if enough():
                break
        note_ = lambda: long_ and sup and out[-1][0].update(beam_mm=round(stages.beam(s, k, sup, Fb), 3))
        if enough():
            note_()
            continue
        used = set()
        while not enough():  # plates in gaps of up to 14 mm
            sp = None
            for n, b, y_ in zip(names, pb, keys):
                if y_ in used:
                    continue
                for ax, sd in fcs:
                    B = lim_(bar if (s['role'] == 'rail' and (ax, sd) != tuple(s['faces'][0])) else full_, ax)
                    gap = b[0][ax] - B[1][ax] if sd > 0 else B[0][ax] - b[1][ax]
                    c = np.array([np.maximum(B[0], b[0]), np.minimum(B[1], b[1])])
                    c[0, ax], c[1, ax] = (B[1][ax], b[0][ax]) if sd > 0 else (b[1][ax], B[0][ax])
                    wd = [c[1, i] - c[0, i] for i in range(3) if i != ax]
                    if not 0.5 < gap <= 14 or min(wd) < 6 or wd[0] * wd[1] < 100:
                        continue
                    for f in ((0, 1), (0, 0.5), (0.5, 1), (0.25, 0.75), (0, 0.3), (0.7, 1)):
                        d = c.copy()
                        d[0, k], d[1, k] = c[0, k] + f[0] * (c[1, k] - c[0, k]), c[0, k] + f[1] * (c[1, k] - c[0, k])
                        if (
                            (k == ax and f != (0, 1))
                            or min(d[1, i] - d[0, i] for i in range(3) if i != ax) < 6
                            or not stages.clear(d[None, 0], d[None, 1], ob)[0]
                        ):
                            continue
                        if sp is None or np.prod(d[1] - d[0]) / gap > np.prod(sp[0][1] - sp[0][0]) / sp[1]:
                            sp = d, gap, n, y_
                        break
            B = full_
            if sp is None:
                break
            used.add(sp[3])
            sup.append((sp[0][0][k], sp[0][1][k]))
            ob = np.concatenate([ob, sp[0][None]])
            taken.append(
                dict(
                    centre=[float(v) for v in sp[0].mean(0)],
                    size=[float(v) for v in sp[0][1] - sp[0][0]],
                    group=gr,
                    adapter=True,
                    of=(r['axis'], r['item'], s['role']),
                )
            )
            out.append(
                (
                    dict(
                        row,
                        _t=sp[3],
                        joint='spacer plate',
                        to=sp[2],
                        bar=f'{sp[1]:.1f} mm',
                        length=round(max(sp[0][1] - sp[0][0])),
                        bend_mm=0,
                        boxes=1,
                    ),
                    dict(
                        add=[[round(float(v), 2) for v in [*sp[0][0], *sp[0][1]]]],
                        cut=[],
                        holes=[],
                        body=[*map(float, B[0]), *map(float, B[1])],
                    ),
                )
            )
        if enough():
            note_()
            continue
        zones = stages.zones_(s, k)[1]
        none = 0
        far_ = lambda z: min(
            (
                float(
                    np.linalg.norm(
                        np.maximum(
                            np.maximum(
                                b[0] - np.where(np.arange(3) == kz, z[1], B[1]),
                                np.where(np.arange(3) == kz, z[0], B[0]) - b[1],
                            ),
                            0,
                        )
                    )
                )
                for b in pb
            ),
            default=0.0,
        )
        if s['role'] == 'rack':
            zones = sorted(zones, key=far_)
        for z in zones:
            if long_ and any(b > z[0] and a < z[1] for a, b in sup):
                continue

            def build(kind, f, pl):
                """The boxes of this piece with its foot on the body and its flange on the target, and a penalty where either gives too little face for screws."""
                bxs, ln, (ax, sd), t = f
                add = [b.copy() for b in bxs]
                pad = next((p for p in pl if kind == 'planned holes' and np.allclose(p[0], t)), None)
                foot = bxs[0].copy()
                foot[0, ax], foot[1, ax] = (B[1][ax], B[1][ax] + 8) if sd > 0 else (B[0][ax] - 8, B[0][ax])
                li = lim_(B, ax).copy()
                li[0, k] = max(li[0, k], (foot[0, k] + foot[1, k]) / 2 - 35)
                li[1, k] = min(li[1, k], (foot[0, k] + foot[1, k]) / 2 + 35)
                at_ = foot
                foot = slab(foot, ax, sd > 0, ob)
                foot is None or add.append(grow(foot, ob, li, [i for i in range(3) if i != ax]))
                if pad:
                    add.append(pad[0])
                elif (
                    kind == 'new holes'
                ):  # a flange on the neighbour, for two or more screws: it reaches at least 16 mm onto it where there is room
                    e = bxs[-1]
                    tk = max(range(3), key=lambda i: max(t[0][i] - e[1][i], e[0][i] - t[1][i]))
                    fl = e.copy()
                    up = e[1][tk] <= t[0][tk] + 0.1
                    fl[0, tk], fl[1, tk] = (t[0][tk] - 8, t[0][tk]) if up else (t[1][tk], t[1][tk] + 8)
                    fl = slab(fl, tk, not up, ob)
                    mid_ = (e[0] + e[1]) / 2
                    fl is None or add.append(
                        grow(
                            fl,
                            ob,
                            [
                                np.maximum(t[0], np.minimum(mid_ - 24, t[1] - 16)),
                                np.minimum(t[1], np.maximum(mid_ + 24, t[0] + 16)),
                            ],
                            [i for i in range(3) if i != tk],
                        )
                    )

                def face(T_):
                    best_ = 0.0
                    for b in add:
                        for i in range(3):
                            if min(abs(b[1][i] - T_[0][i]), abs(b[0][i] - T_[1][i])) > 0.6:
                                continue
                            v = sorted(min(b[1][j], T_[1][j]) - max(b[0][j], T_[0][j]) for j in range(3) if j != i)
                            best_ = max(best_, min(v[0], 12.0) if v[0] > 0 and v[1] >= 13 else 0.0)
                    return best_

                q_ = min(face(B), 12.0 if pad or kind == 'same piece' else face(t))
                return add, at_, 0.0 if q_ >= 9.9 or m == 'N16' else 60.0 if q_ >= 5.9 else 170.0, pad

            got = None
            pl = [p for p in pads.get(gr, []) if stages.clear(p[0][None, 0], p[0][None, 1], ob)[0]]
            made_ = [
                t
                for t in taken
                if t.get('adapter') and t['group'] == gr and (t['of'][0] == r['axis'] or mine_.get(kb(t)) == pc_)
            ]
            made = [b_of(t) for t in made_]
            F = float(r['load_N'] or 0) + 30 if s['role'] != 'rack' or not sup else float(r['load_N'] or 0) * 0.36 + 15
            Mo = MOM.get((r['axis'], r['item']), 0.0) if s['role'] in ('carriage', 'unit', 'rail') else 0.0
            Mo = Mo / 2 if len(zones) == 2 else Mo
            cand = []
            for w in SECTIONS:
                for kind, T in (('planned holes', [p[0] for p in pl]), ('same piece', made), ('new holes', pb)):
                    if not T:
                        continue
                    f = route(B, s['faces'], T, ob, w, z, kz)
                    f2 = route(bar, fcs[1:], T, ob, w, z, kz) if len(fcs) > len(s['faces']) else None
                    f = min((v for v in (f, f2) if v), key=lambda v: v[1], default=None)
                    if not f:
                        continue
                    f = (thick(f[0], ob), *f[1:])
                    bend = sag(f[0], F, Mo)
                    made_of = build(kind, f, pl)
                    cand.append(
                        (
                            (0 if kind != 'new holes' else 25)
                            + f[1]
                            + (200 + 40 * bend if bend > 0.08 else 0)
                            - sorted(w)[0] * 0.5
                            + made_of[2],
                            w,
                            kind,
                            f,
                            bend,
                            made_of,
                        )
                    )
                if cand and min(v[0] - v[5][2] for v in cand) < 60:
                    break
            got = min(cand, key=lambda v: v[0], default=None)
            y = dict(row)
            if not got:
                none += 1
                continue
            _, w, kind, (bxs, ln, (ax, sd), t), bend, (add, foot, _, pad) = got
            sup.append((max(foot[0, k], B[0][k]), min(foot[1, k], B[1][k])))
            to = (
                pad[2]
                if pad
                else (
                    'the piece before'
                    if kind == 'same piece'
                    else next(n for n, b in zip(names, pb) if np.allclose(b, t))
                )
            )
            y['_t'] = (
                next((('p', p['id']) for p in peers if p['name'] == pad[2]), None)
                if pad
                else (
                    next(('b', kb(v)) for v, b in zip(made_, made) if np.allclose(b, t))
                    if kind == 'same piece'
                    else next(y_ for y_, b in zip(keys, pb) if np.allclose(b, t))
                )
            )
            y.update(
                joint=kind,
                to=to,
                bar='x'.join(f'{v:.0f}' for v in w),
                length=round(ln),
                bend_mm=round(bend, 3),
                boxes=len(add),
                screws=len(pad[1]) if pad else '',
            )
            stiff(y, bend)
            taken += [
                dict(
                    centre=[float(v) for v in (b[0] + b[1]) / 2],
                    size=[float(v) for v in b[1] - b[0]],
                    group=gr,
                    adapter=True,
                    of=(r['axis'], r['item'], s['role']),
                )
                for b in add
            ]
            out.append(
                (
                    y,
                    dict(
                        add=[[round(float(v), 2) for v in [*b[0], *b[1]]] for b in add],
                        cut=[],
                        holes=bodies.reachable(
                            row['machine'],
                            [
                                [h[0], *[round(float(v), 2) for v in h[1]], h[2], h[3], h[4], h[5], h[6], 5.0]
                                for h in (pad[1] if pad else [])
                            ],
                        ),
                        body=[*map(float, B[0]), *map(float, B[1])],
                    ),
                )
            )
            B_ = None
            ob = np.concatenate([ob, np.array(add)])
        if not enough():
            out.append(
                (
                    dict(
                        row,
                        joint='NO WAY',
                        length='' if not sup else 'too far past its last support',
                        bend_mm='' if not sup or not long_ else round(stages.beam(s, k, sup, Fb), 3),
                    ),
                    None,
                )
            )
        note_()
        if enough() and none:
            out[-1][0].update(joint='held at one end' if out[-1][0]['joint'] == 'new holes' else out[-1][0]['joint'])
    # what the drawn stage held together and the new pieces leave apart gets a tie bar
    fc = [(i, d) for i in range(3) for d in (1, -1)]
    failed = {}
    for _ in range(40):
        todo = [
            v for v in islands(q, L, out) if (v[0], frozenset(v[1]), frozenset(v[2])) not in failed
        ]  # what failed is tried again once there is more to hold on to
        if not todo:
            break
        gr, isle, main_ = todo[0]
        if any(n[0] == 'p' and str(n[1]).startswith('U') and P[n[1]]['name'].endswith(' motor') for n in isle):
            failed[gr, frozenset(isle), frozenset(main_)] = None
            continue  # a unit of Units/ is screwed on by its own plates, the check held checks it
        if gr not in trav:
            ids, bx = stages.travels(q, gr)
            bx = stages.loose(q, ids, bx, gr)
            T_ = np.array([(v.get(gr) or [0, 0, 0])[:3] for v in poses], float)
            trav[gr] = ids, bx, np.stack([ext[:, 0] - T_.max(0), ext[:, 1] - T_.min(0)], 1)

        def places(nodes):
            out_ = []
            for n in nodes:
                if n[0] == 'p':
                    out_.append((n, np.array(box(P[n[1]]), float), P[n[1]]['name'], {n[1]}))
                elif n[0] == 'b':
                    out_ += [
                        (
                            n,
                            back(b_of(t), t),
                            'the new piece' if t.get('adapter') else f"{t['of'][2]} of {t['of'][1]}",
                            set(),
                        )
                        for t in taken
                        if (*t['of'], t['group']) == n[1]
                        and (
                            t.get('adapter')
                            or t['of'][2] in ('carriage', 'nut', 'unit', 'rail', 'rack')
                            or (t['of'][2] == 'motor' and t.get('mount'))
                        )
                    ]
            return sorted(out_, key=lambda v: -np.prod(v[1][1] - v[1][0]))

        S_, T_ = places(isle)[:8], places(main_)
        if (
            not S_
            or not T_
            or all(n[0] == 'b' and any(v['joint'] == 'NO WAY' and v.get('_k') == n[1] for v, _ in out) for n in isle)
        ):
            failed[gr, frozenset(isle), frozenset(main_)] = None
            continue  # a body without a way is reported already
        got = None
        ids, bx, e = trav[gr]
        r = min(
            (r for r in L if any(s['group'] == gr for s in r['_solids'])),
            key=lambda r: min(
                float(np.linalg.norm(np.maximum(np.maximum(np.array(s['lo']) - b[1], b[0] - np.array(s['hi'])), 0)))
                for s in r['_solids']
                if s['group'] == gr
                for _, b, _, _ in S_
            ),
        )
        base_ = dict(
            machine=m,
            axis=r['axis'],
            item=r['item'],
            role='',
            group=gr,
            joint='NO WAY',
            to='',
            bar='',
            length='',
            bend_mm='',
            beam_mm='',
            volume_cm3='',
            boxes=0,
            screws='',
            material='aluminium',
        )
        TB = [t[1] for t in T_]
        hit = next(((a, t) for a in S_ for t in T_ for f in fc if touch(a[1], t[1], *f, 60.0)), None)
        if hit:
            a, t = hit
            out.append((dict(base_, role='tie to ' + a[2], joint='bolts straight on', to=t[2], _k=a[0], _t=t[0]), None))
            continue
        for a in S_:
            B = a[1]
            k = int(np.argmax(B[1] - B[0]))
            lim = B[0] - 260, B[1] + 260
            nearb = lambda v: v[np.all((v[:, 0] < lim[1]) & (v[:, 1] > lim[0]), 1)]
            ob = np.concatenate(
                [
                    stages.outer(np.concatenate([nearb(bx[~np.isin(ids, list(gone_ | a[3]))]), nearb(e)])),
                    nearb(np.array([b for t in taken for b in swept(q, t, gr)], float).reshape(-1, 2, 3)),
                ]
            )
            for w in SECTIONS:
                f = route(B, fc, TB, ob, w, (B[0][k], B[1][k]), k)
                if f and (got is None or f[1] - sorted(w)[0] * 0.5 < got[0]):
                    got = f[1] - sorted(w)[0] * 0.5, w, f, a, ob
            if got and got[0] < 40:
                break
        if not got:
            failed[gr, frozenset(isle), frozenset(main_)] = dict(base_, role='tie to ' + S_[0][2], _k=S_[0][0])
            continue
        _, w, (bxs, ln, (ax, sd), t), a, ob = got
        bxs = thick(bxs, np.concatenate([ob, a[1][None]]))
        kg = max(sum(float(P[n[1]].get('product_g', 0)) / 1000 for n in isle if n[0] == 'p'), 0.05)
        bend = sag(
            bxs, kg * 9.81 * 2 + (30 if kg > 0.3 else 5) + (float(r['load_N'] or 0) if a[0][0] == 'b' else 0.0), 0.0
        )
        tg = next(v for v in T_ if np.allclose(v[1], t))
        of = (r['axis'], r['item'], 'tie ' + a[2])
        row = dict(
            base_,
            role='tie to ' + a[2],
            joint='tie bar',
            to=tg[2],
            bar='x'.join(f'{v:.0f}' for v in w),
            length=round(ln),
            bend_mm=round(bend, 3),
            boxes=len(bxs),
            _k=a[0],
            _t=tg[0],
            _also=('b', (*of, gr)),
        )
        stiff(row, bend)
        taken += [
            dict(
                centre=[float(v) for v in b.mean(0)],
                size=[float(v) for v in b[1] - b[0]],
                group=gr,
                adapter=True,
                of=of,
            )
            for b in bxs
        ]
        out.append(
            (
                row,
                dict(
                    add=[[round(float(v), 2) for v in [*b[0], *b[1]]] for b in bxs],
                    cut=[],
                    holes=[],
                    body=[*map(float, a[1][0]), *map(float, a[1][1])],
                ),
            )
        )
    out += [
        (failed[k_], None)
        for k_ in ((v[0], frozenset(v[1]), frozenset(v[2])) for v in islands(q, L, out))
        if failed.get(k_)
    ]
    return out


def bar_(s, k):
    b = np.array([s['lo'], s['hi']], float)
    h_, u_ = s['faces'][0]
    th = barred(b, k, h_)
    b[(0, h_) if u_ > 0 else (1, h_)] = b[1, h_] - th if u_ > 0 else b[0, h_] + th
    return b


def back(b, t):
    """Of a rail only the bar behind it takes screws from another part."""
    return t.get('bar', b)


def pieces(q, L):
    """Which parts of a group the drawn design joined to one piece. Returns the parent table and piece(stage, group): the piece that a body of this stage belongs to."""
    P = {p['id']: p for p in q['parts']}
    old = {}
    for l in q['links']:
        a = [i for i in l['parts'] if i in P and not P[i]['payload']]
        for i, j in zip(a, a[1:]):
            if P[i]['group'] == P[j]['group'] and FIX(l['kind']):
                old[find(old, ('p', i))] = find(old, ('p', j))
    for r in L:  # a drawn stage was one bought unit
        by = C.defaultdict(list)
        [by[P[i]['group']].append(i) for i in r['_mem'] if i in P]
        for v in by.values():
            [old.__setitem__(find(old, ('p', v[0])), find(old, ('p', i))) for i in v[1:]]

    def piece(r, gr):
        i = next((i for i in r['_mem'] if i in P and P[i]['group'] == gr), None) or next(
            (p['id'] for p in q['parts'] if p['name'] == r['_mate'] and p['group'] == gr), None
        )
        return find(old, ('p', i)) if i else ('i', r['item'].replace(' second stage', ''), gr)

    return old, piece


def islands(q, L, out):
    """Is every moving group one rigid piece again? Parts and stage bodies that the drawn design joined, but which the new pieces leave apart: [(group, what)]."""
    gone = {i for r in L for i in r['_mem']}
    P = {p['id']: p for p in q['parts']}
    new = {}
    f = find
    old, piece = pieces(q, L)
    for l in q['links']:
        a = [i for i in l['parts'] if i in P and not P[i]['payload'] and i not in gone]
        for i, j in zip(a, a[1:]):
            if P[i]['group'] == P[j]['group'] and FIX(l['kind']):
                new[f(new, ('p', i))] = f(new, ('p', j))
    seen = C.defaultdict(set)
    for r, _ in out:
        if r['joint'] == 'NO WAY' or not r.get('_t'):
            continue
        a, b = r['_k'], r['_t']
        a = a if a[0] in ('p', 'b') and len(a) == 2 else ('b', a)
        new[f(new, a)] = f(new, b)
        if r.get('_also'):
            new[f(new, r['_also'])] = f(new, a)
    for r in L:  # the bodies stand for the drawn stage they replace
        for s in r['_solids']:
            if not s['faces']:
                continue
            b = ('b', (r['axis'], r['item'], s['role'], s['group']))
            seen[s['group'], piece(r, s['group'])].add(b)
    for i, p in P.items():
        if i in gone or p['payload'] or ('p', i) not in old:
            continue
        c = f(old, ('p', i))
        mates = [k for k in seen if k == (p['group'], c)]
        [seen[k].add(('p', i)) for k in mates]
    res = []
    for (gr, _), v in seen.items():
        by = C.defaultdict(list)
        [by[f(new, x)].append(x) for x in v]
        if len(by) > 1:
            whole = C.defaultdict(list)
            [whole[f(new, x)].append(x) for x in list(new)]
            big = max(by, key=lambda c: (len(by[c]), len(whole[c])))
            res += [
                (gr, sorted(whole[c], key=str), sorted(whole[big], key=str)) for c in sorted(by, key=str) if c != big
            ]
    return res


def main(only=()):
    import rails, bodies

    MATE = {(r['axis'], r['item']): r['drives'] for r in rd(H / 'data/stages.csv')}
    g = bodies.real(json.loads((H / 'data/source.json').read_text()))
    J = C.defaultdict(list)
    [
        J[r['machine']].append(r)
        for r in json.loads((H / 'data/stages.json').read_text())
        if r['_solids'] and (not only or r['machine'] in only)
    ]
    W = rails.world()
    fr = rails.frame()
    items = {(r['machine'], r['item'].split(' + ')[0]) for L in J.values() for r in L}
    for m, L in J.items():
        P = {p['id']: p for p in g[m]['parts']}
        for r in L:
            r['_carry'] = []
            mem = set(r['_mem'])
            gone = {i for v in L for i in v['_mem']}
            r['_mate'] = MATE.get((r['axis'], r['item']), '')
            for l in g[m]['links']:
                a = [i for i in l['parts'] if i in P]
                if len(a) != 2 or len(set(a) & mem) != 1 or not l['kind'].startswith(('slide', 'spin')):
                    continue
                own, oth = (P[a[0]], P[a[1]]) if a[0] in mem else (P[a[1]], P[a[0]])
                if (
                    (m, stages.nm(oth['name'])) in items
                    or oth['id'] in gone
                    or oth['payload']
                    or oth['group'] in (own['group'], r['_h'])
                ):
                    continue  # a real stage brings its own carriage, and the part it drives does not carry it
                o, t = box(own), box(oth)
                k = max(range(3), key=lambda i: max(o[0][i] - t[1][i], t[0][i] - o[1][i]))
                b = [list(map(float, t[0])), list(map(float, t[1]))]
                if o[0][k] >= t[1][k] - 0.5:
                    b[0][k] = b[1][k] - 8
                elif t[0][k] >= o[1][k] - 0.5:
                    b[1][k] = b[0][k] + 8
                else:
                    continue
                if stages.nm(own['name']) == stages.nm(r['item'].split(' + ')[0]):
                    r['_carry'].append((own['group'], b))
    jobs = [
        (
            m,
            g[m],
            L,
            rd(H / 'Machines' / m / 'holes.csv')
            + rd(H / f'data/drawn_holes/{m}.csv'),  # also the patterns of drawn drives: a bracket may take one over
            rd(H / 'Machines' / m / 'screws.csv'),
            rails.outside(W, fr, m),
            bodies.reserved(m),
        )
        for m, L in sorted(J.items(), key=lambda v: -len(v[1]) * (1 + len(g[v[0]]['moves']) / 40))
    ]
    with cf.ProcessPoolExecutor(12) as ex:
        R = [v for o in ex.map(one, jobs) for v in o]
    R.sort(key=lambda v: (v[0]['axis'], v[0]['item']))
    return R


if __name__ == '__main__':
    import time

    t = time.time()
    only = [a for a in sys.argv[1:] if a[0] != '-']
    R = main(only)
    print(
        len(R),
        C.Counter(r['joint'] for r, _ in R),
        C.Counter((r['role'], r['joint']) for r, _ in R if r['joint'] == 'NO WAY'),
        round(time.time() - t, 1),
        's',
    )
    for r, _ in R:
        if r['joint'] == 'NO WAY' or float(r['bend_mm'] or 0) > 0.1 or '-v' in sys.argv:
            print(
                '  ',
                r['axis'],
                '|',
                r['item'],
                '|',
                r['role'],
                '@' + r['group'],
                r['joint'],
                r['bar'],
                r['length'],
                r['bend_mm'],
                r['to'],
            )
    if not only:
        D = H / 'Stages'
        D.mkdir(exist_ok=True)
        shapes = {}
        for i, (r, s) in enumerate((v for v in R if v[1]), 1):
            r['no'] = f'J{i:03d}'
            shapes[r['no']] = s
            r['volume_cm3'] = round(sum(np.prod(np.array(b[3:]) - np.array(b[:3])) for b in s['add']) / 1000, 1)
        with open(D / 'adapters.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(
                f,
                ['no', *R[0][0].keys()] if 'no' not in R[0][0] else list(R[0][0]),
                lineterminator='\n',
                extrasaction='ignore',
            )
            w.writeheader()
            w.writerows(r for r, _ in R)
        (D / 'shapes.json').write_text(json.dumps(shapes))
