"""Turns the CAD solids and the schedule of the design into simulation/factory.js, the data behind simulation/index.html.
Start with FreeCAD's own Python: python -B simulation/export.py [folder with the STEP files, design/ when left out]

What comes from the design: every solid, its place in the machine and in the line, the end of its last work step, the order of assembly, the time on the bench, the test, the day
it goes into the line, and the travel of every axis. What is made up for the picture: the places on the floor, the flight of the parts and the look of the workshop.
Holes under 10 mm are left out, so that a browser can draw it. The schedule counts brackets,
drive parts and units for each machine without naming them. So each of them takes the end of one of these unnamed jobs, in their order.
"""

import FreeCAD, MeshPart, Part  # first, its start-up removes names imported before it
import base64, collections as C, csv, json, math, pathlib, sys, zlib
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ROOT / 'design'
STEP = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else D
sys.path.insert(0, str(D / 'src'))
import bodies, rails

DAY = 86400.0
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
FINE = 5.0  # mm, radius of the largest hole that is left out
COLOURS = ('frame', 'aluminium', 'steel', 'bought', 'motor', 'plastic', 'copper', 'glass', 'made')


def look(material, name='', role=''):
    m, n = material.lower(), name.lower()
    if role == 'motor' or 'motor' in n and role in ('unit piece', 'motor') and 'plate' not in n:
        return 'motor'
    if role in ('piece', 'unit piece', 'band'):
        return 'made'
    for words, c in (
        (('glass', 'polycarb', 'clear'), 'glass'),
        (('copper', 'brass', 'bronze'), 'copper'),
        (('steel', 'iron'), 'steel'),
        (('alu',), 'aluminium'),
        (('acetal', 'rubber', 'plastic', 'g10', 'pcb', 'petg'), 'plastic'),
    ):
        if any(w in m for w in words):
            return c
    return 'bought'


# ---------------------------------------------------------------- shapes
def box(lo, hi):
    v = np.array([[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)], float)
    f = [
        (0, 2, 3),
        (0, 3, 1),
        (4, 5, 7),
        (4, 7, 6),
        (0, 1, 5),
        (0, 5, 4),
        (2, 6, 7),
        (2, 7, 3),
        (0, 4, 6),
        (0, 6, 2),
        (1, 3, 7),
        (1, 7, 5),
    ]
    return v, np.array(f)


def rod(lo, hi, ax, n=14):
    lo, hi = np.array(lo, float), np.array(hi, float)
    a, b = [i for i in range(3) if i != ax]
    if ax == 1:
        a, b = b, a
    c, r = (lo + hi) / 2, (hi - lo) / 2
    v = np.zeros((2 * n + 2, 3))
    for i in range(n):
        w = 2 * math.pi * i / n
        for j, z in ((0, lo[ax]), (1, hi[ax])):
            v[2 * i + j, a], v[2 * i + j, b], v[2 * i + j, ax] = c[a] + r[a] * math.cos(w), c[b] + r[b] * math.sin(w), z
    v[2 * n], v[2 * n + 1] = c, c
    v[2 * n, ax], v[2 * n + 1, ax] = lo[ax], hi[ax]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [
            (2 * i, 2 * j, 2 * j + 1),
            (2 * i, 2 * j + 1, 2 * i + 1),
            (2 * n, 2 * j, 2 * i),
            (2 * n + 1, 2 * i + 1, 2 * j + 1),
        ]
    return v, np.array(f)


def mesh(s):
    """Triangles of a solid without its small holes."""
    b = s.BoundBox
    lo, hi = (b.XMin, b.YMin, b.ZMin), (b.XMax, b.YMax, b.ZMax)
    V, F = [], []
    keep = []
    for f in s.Faces:
        q = f.Surface
        kind = type(q).__name__
        if kind in ('Cylinder', 'Cone') and (
            q.Radius <= FINE + 0.6 if kind == 'Cylinder' else f.BoundBox.DiagonalLength < 5 * FINE
        ):
            u0, u1, v0, v1 = f.ParameterRange
            p, nm = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2), f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
            c = q.Center if kind == 'Cylinder' else q.Apex
            to = p - c
            to = to - q.Axis * to.dot(q.Axis)
            if to.dot(nm) < 0:
                continue  # wall of a small hole
        if kind == 'Plane' and len(f.Wires) > 1:
            big = [w for w in f.Wires if w.BoundBox.DiagonalLength > 2 * FINE * 1.5]
            out = f.OuterWire
            try:
                g = Part.Face([out] + [w for w in big if not w.isSame(out)])
                f = g if g.Area > 0 else f
            except Exception:
                pass
        keep.append((f, kind))
    if all(k == 'Plane' for _, k in keep) and len(keep) <= 6 + 40:
        vol = s.Volume
        if vol > 0.93 * (hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2]):
            return box(lo, hi)
    g = MeshPart.meshFromShape(
        Shape=Part.Compound([f for f, _ in keep]),
        LinearDeflection=0.4 if b.DiagonalLength < 80 else 1.2,
        AngularDeflection=0.7,
        Relative=False,
    )
    v, f = g.Topology
    if f:
        V.append(np.array([(p.x, p.y, p.z) for p in v]))
        F.append(np.array(f))
    if not V:
        return box(lo, hi)
    V, F = np.concatenate(V), np.concatenate(F)
    q, inv = np.unique(np.round(V, 1), axis=0, return_inverse=True)
    F = inv.reshape(-1)[F]
    return q, F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]


def load(p):
    s = Part.read(str(p))
    return s.Solids or [s]


# ---------------------------------------------------------------- one machine
def machine(m, q, B, gone):
    """[(name, look, group, step, id of the study, V, F)] of one machine in its own coordinates."""
    ids = {p['id']: p for p in q['parts']}
    step = {}
    for i, r in enumerate(rd(D / f'Machines/{m}/sequence.csv')):
        for k in r['members'].split():
            step.setdefault(k, i)
    last = max(step.values(), default=0)
    span = lambda L: (
        np.min([np.array(p['centre']) - np.array(p['size']) / 2 for p in L], 0),
        np.max([np.array(p['centre']) + np.array(p['size']) / 2 for p in L], 0),
    )
    items = []
    for r in rd(D / f'Machines/{m}/parts.csv'):
        L = [ids[i] for i in r['ids'].split() if i in ids]
        if L:
            items.append((r, L, *span(L)))
    out, used = [], set()
    for s in load(STEP / f'Machines/{m}/assembly.step'):
        b = s.BoundBox
        lo, hi = np.array([b.XMin, b.YMin, b.ZMin]), np.array([b.XMax, b.YMax, b.ZMax])
        best = max(
            items,
            key=lambda e: np.prod(np.clip(np.minimum(hi, e[3]) - np.maximum(lo, e[2]), 0, None))
            / max(1e-9, np.prod(np.maximum(hi, e[3]) - np.minimum(lo, e[2]))),
        )
        r, L = best[0], best[1]
        if all(p['id'] in gone for p in L):
            continue
        k = min(step.get(p['id'], last) for p in L)
        out.append(
            (r['name'].split(' (')[0], look(L[0]['material'], r['name']), L[0]['group'], k, L[0]['id'], *mesh(s))
        )
    names = {p['name']: step.get(p['id'], last) for p in q['parts']}
    J = {p.name.split('_')[0]: p for p in (STEP / 'Stages').glob('J*.step')}
    U = {p.stem: p for f in ('Units', 'Slides') for p in (STEP / f).glob('*.step')}
    seen = C.defaultdict(list)
    for b in B:
        lo, hi = np.array(b['centre']) - np.array(b['size']) / 2, np.array(b['centre']) + np.array(b['size']) / 2
        k = names.get(b['of'][1], last) + 0.5
        n = b['name'].split(' ')[0]
        if b['role'] == 'piece' and n in J:
            seen[n].append((lo, hi, b, k))
            continue
        ax = {'x': 0, 'y': 1, 'z': 2}.get(b.get('shape'))
        d = hi - lo
        if b['role'] in ('screw line', 'screw', 'coupling') or b['role'] == 'motor' and ax is None and 0:
            ax = int(np.argmax(d))
        v, f = rod(lo, hi, ax) if ax is not None else box(lo, hi)
        out.append((b['name'], look('', b['name'], b['role']), b['group'], k, '', v, f))
    for n, L in seen.items():
        v, f = mesh(load(J[n])[0])
        lo = np.min([e[0] for e in L], 0)
        w = np.max([e[1] for e in L], 0) - lo
        if np.abs(np.ptp(v, 0) - w).max() < 3:
            v = v - v.min(0) + lo
            out.append((L[0][2]['name'], 'made', L[0][2]['group'], L[0][3], '', v, f))
        else:
            for a, b_, b, k in L:
                out.append((b['name'], 'made', b['group'], k, '', *box(a, b_)))
    out.sort(key=lambda e: e[3])
    return out


def tour(q):
    """A walk through the recorded poses along the recorded moves."""
    todo = {(a, b) for a, b in q['moves'] if a != b}
    nxt = C.defaultdict(list)
    [nxt[a].append(b) for a, b in sorted(todo)]
    path, at = [0], 0
    while todo and len(path) < 90:
        c = [b for b in nxt[at] if (at, b) in todo]
        if c:
            b = at + 1 if at + 1 in c else c[0]
            todo.discard((at, b))
            path.append(b)
            at = b
            continue
        prev, Q = {at: None}, [at]
        hit = None
        for u in Q:
            if any((u, b) in todo for b in nxt[u]):
                hit = u
                break
            for b in nxt[u]:
                if b not in prev:
                    prev[b] = u
                    Q.append(b)
        if hit is None:
            break
        back = []
        while hit != at:
            back.append(hit)
            hit = prev[hit]
        path += back[::-1]
        at = path[-1]
    return path


def main():
    S = json.loads((D / 'data/source.json').read_text(encoding='utf-8'))
    B, gone = bodies.load(), bodies.replaced()
    T, M = rails.mounts()
    end, where, extra = {}, {}, C.defaultdict(dict)
    job = {}
    for r in rd(D / 'data/ops.csv'):
        job[r['job']] = (r['instance'], r['part'].split('/')[-1].split('#')[0])
    busy = C.defaultdict(list)
    done = []
    for r in rd(D / 'data/schedule_ops.csv'):
        a, b = float(r['start_s']) / DAY, float(r['end_s']) / DAY
        end[r['job']] = max(end.get(r['job'], 0), b)
        busy[r['station']].append((a, b))
        if r['job'] not in job:
            extra[r['machine']][r['job']] = max(extra[r['machine']].get(r['job'], 0), b)
    for j, t in end.items():
        if j in job:
            where[job[j]] = max(where.get(job[j], 0), t)
        done.append(t)
    bought = {
        (r['instance'], r['part'].split('/')[-1].split('#')[0])
        for r in rd(D / 'data/ops.csv')
        if r['route'] == 'supplier'
    }
    P = C.defaultdict(dict)
    for r in rd(D / 'data/schedule_people.csv'):
        P[r['machine']][r['task']] = (float(r['start_s']) / DAY, float(r['end_s']) / DAY)
    blob, at = [], 0

    def put(a):
        nonlocal at
        b = a.tobytes()
        b += b'\0' * (-len(b) % 4)
        blob.append(b)
        at += len(b)
        return at - len(b)

    types, tri = {}, 0
    for m in sorted(S):
        L = machine(m, S[m], B.get(m, []), gone.get(m, set()))
        lo, hi = np.min([v.min(0) for *_, v, f in L], 0), np.max([v.max(0) for *_, v, f in L], 0)
        o = np.round((lo + hi) / 2)
        o[2] = np.floor(lo[2])
        groups = sorted({e[2] for e in L}, key=lambda g: g != 'fixed')
        V, F, rng, n = [], [], [], 0
        for g in groups:
            a = sum(map(len, F))
            for i, e in enumerate(L):
                if e[2] == g:
                    v = np.round((e[5] - o) * 10).clip(-32767, 32767).astype('<i2')
                    V.append(np.column_stack([v, np.full(len(v), i, '<i2')]))
                    F.append(e[6] + n)
                    n += len(v)
            rng.append([g, 3 * a, 3 * (sum(map(len, F)) - a)])
        V, F = np.concatenate(V).astype('<i2'), np.concatenate(F)
        tri += len(F)
        q = S[m]
        path = tour(q)
        types[m] = dict(
            origin=o.tolist(),
            size=(hi - lo).round(1).tolist(),
            v=put(V),
            nv=len(V),
            f=put(F.astype('<u4')),
            nf=3 * len(F),
            groups=rng,
            pieces=[
                [
                    e[0],
                    COLOURS.index(e[1]),
                    round(e[3], 1),
                    e[4],
                    *((e[5].min(0) + e[5].max(0)) / 2 - o).round(1).tolist(),
                    *(np.ptp(e[5], axis=0)).round(1).tolist(),
                ]
                for e in L
            ],
            poses=[{g: [round(x, 1) for x in v] for g, v in q['poses'][i].items() if any(v)} for i in path],
            spin={
                g: [v[0], [round(a - b, 1) for a, b in zip(v[1], o)], q['angle'].get(g, 0)]
                for g, v in q['spin'].items()
            },
        )
        print(m, len(L), 'solids', len(F), 'triangles', len(path), 'poses', flush=True)
    machines = []
    for n in sorted(T):
        m = 'N02' if n.startswith('N02') else n
        if m not in types or n not in M:
            continue
        ty = types[m]
        a, t, w = M[n], T[n], P.get(n, {})
        if 'assemble' not in w:
            continue
        ready = max([v for (i, _), v in where.items() if i == n] or [w['assemble'][0]])
        ready = min(ready, w['assemble'][0])
        more = sorted(extra[n].values()) or [ready]
        many, k, made = sum(not p[3] and COLOURS[p[1]] == 'made' for p in ty['pieces']), 0, []
        for p in ty['pieces']:
            i, t_ = p[3], ready
            if (n, i) in bought or COLOURS[p[1]] in ('motor', 'bought'):
                t_ = 0.0
            elif (n, i) in where:
                t_ = where[n, i]
            elif not i and COLOURS[p[1]] == 'made':
                t_, k = more[k * len(more) // many], k + 1
            made.append(round(min(t_, w['assemble'][0]), 3))
        machines.append(
            dict(
                name=n,
                type=m,
                sign=a['sign'],
                mount=a['offset'],
                yaw=t['yaw'],
                offset=t['offset'],
                made=made,
                **{
                    k: [round(x, 3) for x in w[j]]
                    for k, j in (('build', 'assemble'), ('test', 'test on bench'), ('line', 'into the line'))
                    if j in w
                },
            )
        )
    fr = json.loads((D / 'data/frame_source.json').read_text())
    step = {}
    for i, r in enumerate(rd(D / 'Frame/sequence.csv')):
        [step.setdefault(k, i) for k in r['members'].split()]
    frame = [
        [
            r[0],
            *[round(v, 1) for v in r[1:7]],
            {'steel': 0, 'aluminium': 1}.get(r[7], 2),
            step.get(str(r[9]), len(step)),
            round(where.get(('Frame', str(r[9])), 0), 3),
        ]
        for r in fr
    ]
    use = {}
    for s, L in busy.items():
        h = np.zeros(int(16 / 0.05))
        for a, b in L:
            i, j = int(a / 0.05), int(b / 0.05)
            for k in range(i, min(j, len(h) - 1) + 1):
                h[k] += (min(b, (k + 1) * 0.05) - max(a, k * 0.05)) / 0.05
        use[s] = h.round(2).tolist()
    done.sort()
    names = (
        {r['id']: r for r in rd(ROOT / 'planning/machines.csv')} if (ROOT / 'planning/machines.csv').exists() else {}
    )
    cases = {r['case']: r for r in rd(D / 'data/schedule_cases.csv')}
    out = dict(
        colours=COLOURS,
        types=types,
        machines=machines,
        frame=frame,
        erect=P['Local-frames']['erect'],
        guard=P['Guard'].get('close it round the line', (0, 0)),
        dry=P['line']['dry run'],
        end=round(P['line']['dry run'][1] + 48 / 24, 2),
        plan=cases.get('Plan, no faults', {}).get('median_days'),
        likely=cases.get('Plan with breakdowns, scrap, bad deliveries and retests', {}).get('median_days'),
        use=use,
        parts=len(done),
        done=[round(done[int(i * (len(done) - 1) / 200)], 3) for i in range(201)],
        about={k: [r['name'], r['does'], r['family']] for k, r in names.items()},
    )
    raw = b''.join(blob)
    z = zlib.compress(raw, 9)
    js = json.dumps(out, separators=(',', ':'))
    z2 = zlib.compress(js.encode(), 9)
    (ROOT / 'simulation/factory.js').write_text(
        f'// Made by simulation/export.py from design/. Do not edit.\nconst FACTORY={{shapes:"{base64.b64encode(z).decode()}",plan:"{base64.b64encode(z2).decode()}"}};\n',
        encoding='ascii',
        newline='\n',
    )
    print(
        len(machines),
        'machines',
        len(frame),
        'frame parts',
        tri,
        'triangles',
        len(raw) >> 10,
        'kB raw',
        len(z) + len(z2) >> 10,
        'kB packed',
    )
    sys.stdout.flush()


main()
