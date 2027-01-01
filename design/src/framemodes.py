"""Does the shared frame shake? Beam model of the whole frame with everything that stands on it: lowest natural frequencies, and how far each machine moves when an axis on the frame starts.

    python -B src/framemodes.py            calculate, write data/frame_modes.csv and data/frame_sway.csv, the same with _first for the first line, and data/frame_strength.csv
    python -B src/framemodes.py --check    the same without writing, exit code 1 if the tables are older than the frame
    python -B src/framemodes.py --test     plants faults in the frame of the first line, and the strength has to show each

A machine's tool and its workpiece stand on one base plate. When the frame sways, both go along: the tool lags behind only by its own sag under gravity times the shaking divided by g.
So a swaying frame does not spoil the work, as long as the machine itself is stiff. may_sag_mm in data/frame_sway.csv says how stiff. The lift and its cart stand on the floor slab.
Every tube, flat and shelf panel of Frame/parts.csv is a beam with its real section (a panel is two end bars, its ribs and a stiff sheet). Beams are joined where Frame/joints.csv has
a screw, a splice, a weld or an anchor, with a spring for the joint. Parts that only touch carry weight and nothing else. The weights of the machines come from data/machines.csv and lie on
the panels they stand on. Not known before the frame stands: the stiffness of a screwed joint and of the slab, so all is calculated three times, with soft, middle and stiff joints.

The first line has fewer machines, and inputs/frame_users.csv says which parts of the frame stand there for machines that wait. They are left out, so the frame of the first line is calculated by itself.
Machines that may come back soon count in it: the options of docs/options.md and the eight docks that wait.
"""

import concurrent.futures, csv, json, math, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
sys.path.insert(0, str(H / 'src'))
import first_places, lightframe, lightparts

STEEL, ALU = (210e3, 7.85e-9), (70e3, 2.70e-9)  # N/mm2, t/mm3
# N/mm along and N mm/rad around a joint of this kind. Assumed: a bolted lap joint in 3 to 9 mm steel gives 0.02 to 0.05 mm under 1000 N
JOINT = {
    'screw': (4e4, 1.5e7),
    'splice plate': (6e4, 3e7),
    'fillet weld': (3e5, 2e8),
    'floor anchor': (1e5, 5e7),
    'grating clip': (5e3, 0.0),
}
TOUCH = 5e4  # N/mm downwards where one part lies on another
SPREAD = dict(soft=1 / 3, middle=1.0, stiff=3.0)
DAMP = 0.02  # of critical: bolted steel racks lie between 0.01 and 0.03
OUT = (
    'Bed sill',
    'Nest plate',
    'Drawer post N',
    'Nest spacer',
    'Mast dock',
    lightparts.SOLE,
)  # on the floor by themselves
G_ = 9.81


def section(name, size, wall):
    """Area and second moments about the two axes across the beam, and torsion: (long axis, A, {axis: I}, J)."""
    k = size.index(max(size))
    a, b = (i for i in range(3) if i != k)
    p, q, t = size[a], size[b], wall or 0
    rect = lambda w, h: w * h**3 / 12
    A = p * q - max(0, p - 2 * t) * max(0, q - 2 * t) if t else p * q
    # bending about axis a moves the beam along b
    I = {
        a: rect(p, q) - (rect(p - 2 * t, q - 2 * t) if t else 0),
        b: rect(q, p) - (rect(q - 2 * t, p - 2 * t) if t else 0),
    }
    if t:
        m = (p - t) * (q - t)
        J = 4 * m * m * t / (2 * (p + q - 2 * t))
    else:
        w, h = sorted((p, q))
        J = h * w**3 / 3 * (1 - 0.63 * w / h)
    return k, A, I, J


class Model:
    def __init__(s):
        s.x, s.K, s.M = [], [], []  # places of the nodes, (nodes, matrix) of each element, masses
        s.tube = (
            []
        )  # (part, matrix of the element, its nodes, axis, area, second moments, half thickness) of every bar that is no shelf panel

    def node(s, p):
        s.x.append(np.array(p, float))
        return len(s.x) - 1

    def beam(s, i, j, E, A, I, J, k):
        """Beam along axis k between two nodes, I by global axis."""
        L = abs(s.x[j][k] - s.x[i][k])
        if L < 1:
            return s.link(i, j, (s.x[i] + s.x[j]) / 2, 1e7, 1e11)
        if s.x[j][k] < s.x[i][k]:
            i, j = j, i
        G = E / 2.6
        K = np.zeros((12, 12))

        def put(d, v):
            for a in range(len(d)):
                for b in range(len(d)):
                    K[d[a], d[b]] += v[a][b]

        put((k, 6 + k), [[E * A / L, -E * A / L], [-E * A / L, E * A / L]])
        put((3 + k, 9 + k), [[G * J / L, -G * J / L], [-G * J / L, G * J / L]])
        for r in (q for q in range(3) if q != k):  # bending about r moves along t
            t = 3 - k - r
            g = np.linalg.det(np.eye(3)[[r, k, t]])  # rotation about r by +1 moves the end of the beam along t by g
            c = E * I[r] / L**3
            B = c * np.array(
                [
                    [12, 6 * L * g, -12, 6 * L * g],
                    [6 * L * g, 4 * L * L, -6 * L * g, 2 * L * L],
                    [-12, -6 * L * g, 12, -6 * L * g],
                    [6 * L * g, 2 * L * L, -6 * L * g, 4 * L * L],
                ]
            )
            put((t, 3 + r, 6 + t, 9 + r), B)
        s.K.append(((i, j), K))

    def bar(s, i, j, EA):
        """Pulls and pushes only along its own line: a brace, or the shear of a sheet."""
        d = s.x[j] - s.x[i]
        L = np.linalg.norm(d)
        v = np.concatenate([d / L, np.zeros(3), -d / L, np.zeros(3)])
        s.K.append(((i, j), EA / L * np.outer(v, v)))

    def arm(s, i, p):
        """Movement of a point fixed to node i."""
        r = np.array(p) - s.x[i]
        T = np.eye(6)
        T[:3, 3:] = [[0, r[2], -r[1]], [-r[2], 0, r[0]], [r[1], -r[0], 0]]
        return T

    def link(s, i, j, p, kt, kr, only=None):
        """Spring at the point p between two nodes, or between a node and the floor. only: works along one axis."""
        D = np.diag([kt] * 3 + [kr] * 3) if only is None else np.diag([kt if q == only else 0.0 for q in range(6)])
        if j is None:
            T = s.arm(i, p)
            return s.K.append(((i,), T.T @ D @ T))
        T = np.hstack([s.arm(i, p), -s.arm(j, p)])
        s.K.append(((i, j), T.T @ D @ T))

    def mass(s, i, m, p=None):
        T = s.arm(i, s.x[i] if p is None else p)
        s.M.append((i, T.T @ np.diag([m] * 3 + [m * 100.0] * 3) @ T))

    def blocks(s):
        """Stiffness in slabs across the length of the frame, so wide that a beam reaches the next slab at most: (order of the nodes, own blocks, blocks to the slab before)."""
        wide = max(max(s.x[i][0] for i in n) - min(s.x[i][0] for i in n) for n, _ in s.K if len(n) > 1) + 1
        slab = [int((x[0] - min(q[0] for q in s.x)) // wide) for x in s.x]
        N = [[i for i, b in enumerate(slab) if b == a] for a in range(max(slab) + 1)]
        place = {i: (a, 6 * n) for a, v in enumerate(N) for n, i in enumerate(v)}
        D = [np.eye(6 * len(v)) * 1e-3 for v in N]
        E = [None] + [np.zeros((6 * len(b), 6 * len(a))) for a, b in zip(N, N[1:])]
        for nodes, k in s.K:
            for p, i in enumerate(nodes):
                for q, o in enumerate(nodes):
                    (a, u), (b, v) = place[i], place[o]
                    part = k[6 * p : 6 * p + 6, 6 * q : 6 * q + 6]
                    if a == b:
                        D[a][u : u + 6, v : v + 6] += part
                    elif a == b + 1:
                        E[a][u : u + 6, v : v + 6] += part
        return N, D, E


class Solver:
    """Cholesky factor of the slabs. Solves for forces on the nodes, one row of 6 per node."""

    def __init__(s, m):
        s.N, D, E = m.blocks()
        s.n = len(m.x)
        s.I, s.B = [], [None]
        for a, d in enumerate(D):
            if a:
                s.B.append(E[a] @ s.I[-1].T)
                d = d - s.B[-1] @ s.B[-1].T
            s.I.append(np.linalg.inv(np.linalg.cholesky(d)))

    def __call__(s, F):
        F = F.reshape(s.n, 6, -1)
        y = []
        for a, v in enumerate(s.N):
            f = F[v].reshape(6 * len(v), -1)
            y.append(s.I[a] @ (f - (s.B[a] @ y[-1] if a else 0)))
        X = np.zeros_like(F)
        x = None
        for a in range(len(s.N) - 1, -1, -1):
            x = s.I[a].T @ (y[a] - (s.B[a + 1].T @ x if a + 1 < len(s.N) else 0))
            X[s.N[a]] = x.reshape(len(s.N[a]), 6, -1)
        return X


def weights(first=False, each=None):
    """Weight on each part of the frame, for the whole line or for the first line with its options and all docks. each: as in lightframe.loads()."""
    every = {}
    W, lost = lightframe.loads(every)
    if first:
        P = first_places.Places()
        stays = {k: v for k, v in every.items() if not P.nobody('N02' if k.startswith('N02') else k) or k in P.options}
        W = C.Counter()
        for v in stays.values():
            W.update(v)
        every = stays
    if each is not None:
        each.update(every)
    return W, lost


def build(soft=1.0, braces=(), first=False, without=()):
    """The frame as a model. Returns it with the node of every panel and the weights on it. without: more kinds of parts that are not there."""
    L = lightparts.Lists()
    m = Model()
    grade = {i: r['grade'] for r in rd('Frame/parts.csv') for i in r['ids'].split()}
    W, lost = weights(first)
    J = rd('Frame/joints.csv')
    gone = (*OUT, *without, *(first_places.Places().frame_out() if first else ()))
    body = {i: L.name(i) for i in L.src if L.name(i) not in (*gone, 'Walkway panel')}
    off = {L.name(str(i)) for i in W if W[i] and str(i) not in body}
    assert not off - {*OUT, 'Walkway panel'}, f'something stands on {off}, and the first line does not have it'
    touch = {}
    for j in J:  # places where two bodies meet
        a, b = j['part_a'], j['part_b']
        if 'B001' in (a, b):
            a, b = (b, a) if a == 'B001' else (a, b)
            if a in body:
                lo, size = L.box[a][:2]
                touch[j['key']] = a, None, [[lo[0] + size[0] / 2, lo[1] + size[1] / 2, 0.0]], j
            continue
        if a not in body or b not in body:
            continue
        lo = [max(L.box[a][0][k], L.box[b][0][k]) for k in range(3)]
        hi = [min(L.box[q][0][k] + L.box[q][1][k] for q in (a, b)) for k in range(3)]
        lo, hi = [min(p, q) for p, q in zip(lo, hi)], [max(p, q) for p, q in zip(lo, hi)]
        p = [(u + v) / 2 for u, v in zip(lo, hi)]
        d = [v - u for u, v in zip(lo, hi)]
        k = d.index(max(d))
        P = [p]
        if d[k] > 150:
            P = [[q + (s * d[k] / 3 if i == k else 0) for i, q in enumerate(p)] for s in (-1, 1)]
        touch[j['key']] = a, b, P, j
    at = C.defaultdict(list)  # line -> places of its nodes along it
    line = {}

    def lines(i):
        """The beams of a body: (key, axis, the two fixed coordinates)."""
        lo, size, w = L.box[i]
        c = [p + q / 2 for p, q in zip(lo, size)]
        if body[i] == 'Shelf panel':
            return [((i, e), 0, [None, lo[1] + (20 if e == 0 else size[1] - 20), lo[2] + 11]) for e in (0, 1)]
        k = size.index(max(size))
        return [((i, 0), k, [None if q == k else c[q] for q in range(3)])]

    for i in body:
        for key, k, c in lines(i):
            line[key] = k, c
            at[key] += [L.lo(i, k), L.hi(i, k)]
            if body[i] == 'Shelf panel':
                n = int(re.search(r'(\d) ribs', L.light[L.id[i]]['now'])[1])
                at[key] += [L.lo(i, 0) + L.box[i][1][0] * (q + 1) / (n + 1) for q in range(n)]

    def nearest(i, p):
        return min(
            (key for key, *_ in lines(i)),
            key=lambda key: sum((p[q] - c) ** 2 for q, c in enumerate(line[key][1]) if c is not None),
        )

    for a, b, P, j in touch.values():
        for p in P:
            for i in (a, b):
                if i:
                    key = nearest(i, p)
                    at[key].append(min(max(p[line[key][0]], L.lo(i, line[key][0])), L.hi(i, line[key][0])))
    nodes = {}
    for key, v in at.items():
        k, c = line[key]
        keep = []
        for t in sorted(v):
            if not keep or t - keep[-1] > 45:
                keep.append(t)
        nodes[key] = [(t, m.node([t if q == k else c[q] for q in range(3)])) for t in keep]
    find = lambda key, t: min(nodes[key], key=lambda q: abs(q[0] - t))[1]
    weight = 0.0
    for i, n in body.items():
        lo, size, wall = L.box[i]
        E, rho = ALU if grade[i].startswith('EN AW') else STEEL
        kg = float(L.part[L.id[i]]['kg']) if L.id[i] not in L.light else float(L.light[L.id[i]]['kg'])
        kg /= len(L.part[L.id[i]]['ids'].split())
        weight += kg
        load = W.get(int(i), 0.0)
        every = [q for key, *_ in lines(i) for _, q in nodes[key]]
        [m.mass(q, kg / 1000 / len(every)) for q in every]
        [
            m.mass(q, load / 1000 / len(every), m.x[q] + [0, 0, 150]) for q in every if load
        ]  # centre of a machine above its shelf
        if n == 'Shelf panel':
            r = int(re.search(r'(\d) ribs', L.light[L.id[i]]['now'])[1])
            for e in (0, 1):
                v = nodes[i, e]
                for (_, p), (_, q) in zip(v, v[1:]):  # end bar 40 x 20 with the sheet on it
                    m.beam(p, q, STEEL[0], 960, {1: 5.5e4, 2: 1.6e5}, 6e4, 0)
            I, _ = lightframe.ribbed(size[0], size[1], r)
            for q in range(r):
                x = lo[0] + size[0] * (q + 1) / (r + 1)
                a, b = find((i, 0), x), find((i, 1), x)
                m.beam(a, b, STEEL[0], 100 + size[0] * 2 / r, {0: I / r, 2: 5e6}, 500, 1)
            a0, a1, b0, b1 = nodes[i, 0][0][1], nodes[i, 0][-1][1], nodes[i, 1][0][1], nodes[i, 1][-1][1]
            d = math.dist(m.x[a0], m.x[b1])
            EA = (
                STEEL[0] / 2.6 * 2.0 * d**3 / (size[0] * (size[1] - 40)) / 2
            )  # two diagonals as stiff in shear as the sheet of 2 mm
            m.bar(a0, b1, EA), m.bar(a1, b0, EA)
        else:
            k, A, I, Jt = section(n, list(size), wall)
            v = nodes[i, 0]
            for (_, p), (_, q) in zip(v, v[1:]):
                m.beam(p, q, E, A, I, Jt, k)
                m.tube.append((i, m.K[-1], k, A, I, [s / 2 for s in size]))
    for a, b, P, j in touch.values():
        kt, kr = JOINT.get(j['type'], (0, 0))
        for p in P:
            i = find(nearest(a, p), p[line[nearest(a, p)][0]])
            if b is None:
                if j['type'] == 'floor anchor':
                    m.link(i, None, p, kt * soft, kr * soft)
                else:
                    m.link(i, None, p, TOUCH * soft, 0, only=2)
                continue
            o = find(nearest(b, p), p[line[nearest(b, p)][0]])
            if kt:
                m.link(i, o, p, kt * soft / len(P), kr * soft / len(P))
            elif abs(L.hi(a, 2) - L.lo(b, 2)) < 1 or abs(L.hi(b, 2) - L.lo(a, 2)) < 1:
                m.link(i, o, p, TOUCH * soft / len(P), 0, only=2)
    for p, q, EA in braces:  # flat steel braces: from point to point, each end on the nearest node
        i, j = (min(range(len(m.x)), key=lambda n: np.linalg.norm(m.x[n] - np.array(v))) for v in (p, q))
        m.bar(i, j, EA)
    for i in (
        i for i in L.src if L.name(i) == 'Walkway panel'
    ):  # loose on clips: weight on the deck beams, no stiffness
        kg = float(L.part[L.id[i]]['kg']) / len(L.part[L.id[i]]['ids'].split())
        weight += kg
        lo, size = L.box[i][:2]
        ends = [
            min(
                (q for key in nodes if body[key[0]] == 'Deck beam' for _, q in nodes[key]),
                key=lambda q: np.linalg.norm(m.x[q] - [x, lo[1] + size[1] / 2, 850]),
            )
            for x in (lo[0], lo[0] + size[0])
        ]
        [m.mass(q, kg / 2000) for q in ends]
    # what a machine can stand on: the shelf panels and the floor plates of the tunnel
    panel = {i: [q for key, *_ in lines(i) for _, q in nodes[key]] for i in body if W.get(int(i))}
    return m, panel, W, weight, lost


def modes(m, n=14, keep=8):
    """Lowest natural frequencies by iteration with a few vectors at once: (Hz, shapes with mass 1, solver)."""
    solve = Solver(m)
    M = np.zeros((len(m.x), 6, 6))
    for i, q in m.M:
        M[i] += q
    X = np.random.default_rng(1).standard_normal((len(m.x), 6, n))
    old = np.zeros(n)
    for _ in range(80):
        F = np.einsum('iab,ibn->ian', M, X)
        X = solve(F)
        k = np.einsum('ian,iam->nm', X, F)  # X' K X, because K X = F
        g = np.einsum('ian,iab,ibm->nm', X, M, X)
        li = np.linalg.inv(np.linalg.cholesky(g))
        w, v = np.linalg.eigh(li @ k @ li.T)
        X = X @ (li.T @ v)
        f = np.sqrt(w) / 2 / math.pi
        if np.all(abs(f[:keep] - old[:keep]) < 1e-5 * f[:keep]):
            break
        old = f
    return f[:keep], X[:, :, :keep], solve, M


ACC = 0.5  # m/s2: the acceleration of every axis, as in drives.py
STEP = 4.0  # start and stop in the worst rhythm: each swings the frame to twice its steady deflection
TASK = 0.05  # mm: the tightest task that planning/machines.csv sets a machine
SHARE = 0.2  # part of it that the frame may use up
RATE = (
    0.5 * 4 / 6
)  # pushes in a second: half of the machines work, and each moves every 6 s with two starts and two stops. Assumption


def moving():
    """Heaviest mass that one level axis of each machine moves, kg. Turning, feeding and lifting axes do not push the frame sideways."""
    out = C.defaultdict(float)
    for r in rd('data/axes.csv'):
        if r['axis'].split('/')[1][0] in 'XY':
            out[r['machine']] = max(out[r['machine']], float(r['moved_kg'] or 0))
    for cell in ('Motors', 'Lathe', 'Gauge', 'Axis'):  # the cells start harder than the machines: counted as more mass
        for r in rd(f'{cell}/data/axes.csv'):
            if r['kind'] == 'slide' and r['way'].split()[2] in ('0', '0.0'):
                out[cell] = max(out[cell], float(r['moved_kg']) * float(r['accel']) / 1000 / ACC)
    return out


def sway(m, solve, M, panel, f, X, first=False):
    """For every machine on the shelves: how far its place moves, and how hard it is shaken, when the worst axis anywhere on the frame starts and stops."""
    import rails

    each = {}
    weights(first, each)
    d, Mt = (dict(v) for v in rails.mounts(False))
    names = list(each)
    mv = moving()
    x = np.array(m.x)
    at = {
        n: [(q, w / sum(each[n].values()) / len(panel[str(i)])) for i, w in each[n].items() for q in panel[str(i)]]
        for n in names
    }
    F = np.zeros((len(m.x), 6, 2 * len(names)))
    for c, n in enumerate(names):
        for q, w in at[n]:
            F[q, 0, 2 * c] += w
            F[q, 1, 2 * c + 1] += w
    U = solve(F)  # mm per N
    P = np.array([[sum(w * X[q, a] for q, w in at[n]) for a in (0, 1)] for n in names])  # machine, direction, mode
    load = np.array(
        [mv[n if n in mv else n.split('-')[0]] * ACC for n in names]
    )  # N, the same along x and y: a machine may stand turned
    push = np.repeat(load, 2)
    out = []
    for c, n in enumerate(names):
        u = np.array([sum(w * U[q, a] for q, w in at[n]) for a in (0, 1)])
        move = STEP * abs(u) * push  # mm, by each push
        # mm/s2 for 1 N: the start and stop in all slow shapes together, or a push that repeats exactly at the pitch of one shape
        both = np.einsum('ak,bck->abck', abs(P[c]), abs(P)).reshape(2, -1, P.shape[2])
        per = np.maximum(STEP * both.sum(2), 4 / math.pi / 2 / DAMP * both.max(2))
        shake = per * push
        # the others push at any time: what is left of all their pushes adds up like noise
        others = (load[:, None] * both.reshape(2, len(names), 2, -1).sum(2)) ** 2
        others[:, c] = 0
        usual = np.sqrt((others / (8 * DAMP * 2 * math.pi * f)).sum((1, 2)) * RATE)
        a, b = np.unravel_index(move.argmax(), move.shape)
        g, h = np.unravel_index(shake.argmax(), shake.shape)
        out.append(
            dict(
                machine=n,
                height_mm=round(float(np.mean([x[q][2] for q, _ in at[n]]))),
                moves_mm=round(float(move[a, b]), 4),
                along='xy'[a],
                moved_by=names[b // 2],
                shaken_mm_s2=round(float(shake[g, h]), 1),
                per_N=round(float(per[g, h]), 2),
                shaken_by=names[h // 2],
                push_N=round(float(push[h]), 2),
                usual_mm_s2=round(float(usual.max()), 2),
                may_sag_mm=round(G_ * 1000 * TASK * SHARE / max(float(shake[g, h]), 1e-9), 2),
            )
        )
    return out


SIDE = 0.1  # of all weight, pushed sideways: far more than every axis together. Assumption, and no proof against an earthquake
UP = 1.5  # times the weight, as for the shelves
LEAST, TIPS = (
    1.5,
    10.0,
)  # lowest safety of a bar, and of the whole frame against tipping over: above 10 EN 1993-1-1 asks for no finer calculation
YIELD = {'tube': lightframe.FY['tube'], 'bar': lightframe.FY['flat'], 'EN AW': 240.0}  # N/mm2


def strength(m, solve, M, f, X, L):
    """Stress in every bar of the frame under its weight and a push from the side, and how many times the weight until the whole frame tips over sideways."""
    F = np.zeros((len(m.x), 6, 3))
    F[:, :, 0] = -UP * G_ * 1000 * M[:, :, 2]
    F[:, :, 1] = SIDE * G_ * 1000 * M[:, :, 0]
    F[:, :, 2] = SIDE * G_ * 1000 * M[:, :, 1]
    U = solve(F)
    worst, soft = {}, np.zeros((X.shape[2], X.shape[2]))
    for i, ((a, b), K), k, A, I, half in m.tube:
        v = K @ np.concatenate([U[a], U[b]])  # forces on both ends, for the weight and for the two pushes
        o = [q for q in range(3) if q != k]
        stress = lambda w, e: abs(w[6 * e + k]) / A + sum(abs(w[6 * e + 3 + r]) * half[3 - k - r] / I[r] for r in o)
        s = max(stress(v[:, 0], e) + max(stress(v[:, 1], e), stress(v[:, 2], e)) for e in (0, 1))
        if s > worst.get(i, 0):
            worst[i] = s
        # the weight alone: a bar that is pressed pushes itself further out of line
        push = abs(v[k, 0]) / UP * (1 if (v[k, 0] > 0) == (m.x[b][k] > m.x[a][k]) else -1)
        d = X[b][o] - X[a][o]
        soft += push / abs(m.x[b][k] - m.x[a][k]) * d.T @ d if abs(m.x[b][k] - m.x[a][k]) > 1 else 0
    w = (2 * math.pi * f) ** 2
    falls = np.linalg.eigvalsh(soft / np.sqrt(np.outer(w, w))).max()
    out = C.OrderedDict()
    for i, s in sorted(worst.items(), key=lambda q: -q[1]):
        no = L.id[i]
        kind = 'tube' if no in L.light else 'EN AW' if L.part[no]['grade'].startswith('EN AW') else 'bar'
        if out.get(L.name(i), (0,))[0] < s / YIELD[kind]:
            out[L.name(i)] = s / YIELD[kind], s, YIELD[kind], no
    return out, 1 / max(falls, 1e-9)


def main(braces=(), show=True, first=False, without=(), only=SPREAD):
    """(pitches, sway of each machine, strength of each kind of bar)"""
    A, B, S = [], {}, []
    L = lightparts.Lists()
    for name, k in ((n, SPREAD[n]) for n in only):
        m, panel, W, weight, lost = build(k, braces, first, without)
        assert not lost, lost
        f, X, solve, M = modes(m, 20, 12)
        x = np.array(m.x)
        for i in range(12):
            v = X[:, :3, i]
            e = np.einsum('ia,i->a', v**2, M[:, 0, 0])
            q = int(np.argmax(np.linalg.norm(v, axis=1)))
            A.append(
                dict(
                    joints=name,
                    no=i + 1,
                    Hz=round(f[i], 2),
                    **{f'share_{a}': round(e[j] / e.sum(), 2) for j, a in enumerate('xyz')},
                    most_at=' '.join(f'{c:.0f}' for c in x[q]),
                    frame_kg=round(weight),
                    machines_kg=round(sum(W.values())),
                )
            )
        B[name] = sway(m, solve, M, panel, f, X, first)
        bars, tips = strength(m, solve, M, f, X, L)
        line = dict(line='first line' if first else 'whole line', joints=name)
        S.append(dict(line, part='the whole frame', no='', stress_MPa='', limit_MPa='', safety=round(tips, 1), what='times the weight until it tips over sideways'))  # fmt: skip
        S += [dict(line, part=n, no=no, stress_MPa=round(s, 1), limit_MPa=round(y), safety=round(1 / q, 1), what=f'{UP:g} times the weight and {SIDE:.0%} of it from the side') for n, (q, s, y, no) in bars.items()]  # fmt: skip
        if show:
            w = B[name]
            print(
                f"{name}: lowest {', '.join(f'{v:.2f}' for v in f[:5])} Hz | place that moves most",
                max(w, key=lambda r: r['moves_mm']),
                '| shaken most',
                max(w, key=lambda r: r['shaken_mm_s2']),
                flush=True,
            )
    return A, B, S


def textbook():
    """The solver on a case with a known answer: a square tube clamped at one end, along each axis. Largest error, share."""
    E, A, I, L, n = STEEL[0], 301.0, 3.5e4, 1000.0, 20
    right = 3.516 / 2 / math.pi * math.sqrt(E * I / (STEEL[1] * A * L**4))
    out = 0.0
    for k in range(3):
        m = Model()
        N = [m.node([L * i / n if a == k else 0.0 for a in range(3)]) for i in range(n + 1)]
        others = [a for a in range(3) if a != k]
        [m.beam(a, b, E, A, {others[0]: I, others[1]: I * 4}, 5e4, k) for a, b in zip(N, N[1:])]
        for i in N:
            w = STEEL[1] * A * L / n * (0.5 if i in (N[0], N[-1]) else 1)
            m.M.append((i, np.diag([w] * 3 + [w * 1e-3] * 3)))
        m.link(N[0], None, [0, 0, 0], 1e9, 1e13)
        f = modes(m, 6, 2)[0]
        out = max(out, abs(f[0] / right - 1), abs(f[1] / right / 2 - 1))  # four times the I: twice the pitch
    return out


def write(name, R):
    with open(H / 'data' / name, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(R[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(R)


def one(q):
    return main(first=q[0], only=(q[1],))


def weak(S):
    """What of the strength of the first line is below its limit."""
    return [f"{r['part']} {r['no']}: {r['safety']}".replace(' :', ':') for r in S if r['line'] == 'first line' and r['safety'] < (LEAST if r['no'] else TIPS)]  # fmt: skip


def planted(kind):
    """Does the calculation notice that this kind of part is missing?"""
    try:
        return weak(main(first=True, without=(kind,), only=('soft',), show=False)[2])
    except AssertionError as e:
        return [str(e)]


def test():
    kinds = '', 'Deck foot', 'Shelf tie', 'Nose web', 'Sill', 'Shelf panel'
    with concurrent.futures.ProcessPoolExecutor(5) as pool:
        said = dict(zip(kinds, pool.map(planted, kinds)))
    blind = [f'nobody notices a frame without its parts {k}' for k, v in said.items() if k and not v]
    blind += [f'the frame as it is: {v}' for v in said['']]
    print(f'{len(kinds) - 1} planted mistakes, not noticed: {len(blind)}', *blind, sep='\n   ')
    return bool(blind)


def table(B):
    return [dict(joints=k, **r) for k, v in B.items() for r in v]


def pitch(first):
    return modes(build(first=first)[0])[0][:5]


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(test())
    if '--check' in sys.argv:
        wrong = weak([{**r, 'safety': float(r['safety'])} for r in rd('data/frame_strength.csv')])
        with concurrent.futures.ProcessPoolExecutor(2) as pool:
            for name, new in zip(('frame_modes.csv', 'frame_modes_first.csv'), pool.map(pitch, (False, True))):
                old = [float(r['Hz']) for r in rd(f'data/{name}') if r['joints'] == 'middle'][:5]
                wrong += [f'{name}: {a:.2f} Hz in the table, {b:.2f} now' for a, b in zip(old, new) if abs(a - b) > 0.03 * b]  # fmt: skip
        print('frame modes: tables and frame', 'differ: ' + '; '.join(wrong) if wrong else 'agree')
        off = textbook()
        print(f'clamped tube: {off:.1%} beside the formula')
        sys.exit(1 if wrong or off > 0.02 else 0)
    with concurrent.futures.ProcessPoolExecutor(3) as pool:  # each kind of joint by itself
        todo = [(line, n) for line in (False, True) for n in SPREAD]
        got = dict(zip(todo, pool.map(one, todo)))
    strong = []
    for line, end in ((False, ''), (True, '_first')):
        A, B = [], {}
        for n in SPREAD:
            a, b, s = got[line, n]
            A, B, strong = A + a, B | b, strong + s
        write(f'frame_modes{end}.csv', A)
        write(f'frame_sway{end}.csv', table(B))
    write('frame_strength.csv', strong)
    print('first line, too weak:', weak(strong) or 'nothing')
