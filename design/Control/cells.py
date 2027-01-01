"""Runs the four cells Motors, Mill, Lathe and Gauge, the axis cell and its tray lift, from a list of jobs, with the same program as all other machines (runtime.py).

What is the same: the state table, the drives, the records on the disk, hand mode, the way back step by step.
What a cell adds: signals with a sentence for the person, proofs after each step, watched conditions while it works, ways of several axes, going on after a stop with the tool lifted off,
and a gate that lets no axis take a way that was not played before in the collision check (moves.csv) or tried as a way home (build_cells.py --ways).

Data: cells/<Cell>.json, written by build_cells.py. Nothing about a cell stands in this file except how its jobs are put together (jobs.py part at the end).
Never yet run on hardware. Tests: test_cells.py with the simulated hardware of simcell.py.
"""

import ast, csv, functools, json, math, operator, pathlib, re, sys, time, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import runtime as R, disc, jobs, lie, longbed, partlists, probing, track, trays, turn

CELLS = ('Motors', 'Mill', 'Lathe', 'Gauge', 'Axis', 'Lift', 'LongMill')
ASIDE = (
    10.0  # degrees: the disc works from 4.4 before to 0 behind each of its places, so between them nothing falls apart
)
TURNS = 3.0  # degrees: a disc that turns less does it on the way of another axis, and may stop anywhere on it
PACE = jobs.PACE  # share of the speed and acceleration of axes.csv that a move may take
BESIDE = (
    5.0  # mm or degrees: so far from its line may an axis stand after a stop. Assumed, to be measured on the machine
)
TIGHT = 0.12  # mm or degrees: so far may a place be from the played one
STILL = 1.2  # s without a pulse: it stands
COARSE, FINE = (
    0.25,
    0.02,
)  # mm in which a cutter comes to its setter, first to find it and then to measure it. The probe comes to a blank in the same steps
READS = 30  # and so many readings without a change: a fast pulse that is read now and then looks the same by chance, half of the times
BEAM, STANDS = (
    'Laser source beam',
    1.0,
)  # s that the beam may stay at one place: laserbox.stop counts with beam_stays_s of process.csv
TRIM = (
    2.4,
    0.3,
    0.6,
)  # s of running wire for one look, and how far the brake may be off its curve: a share, and N. More is no old brake, there something is wrong
HOME_FIRST = {
    'Axis/X': 'Axis/Pull',
    'Axis/Shutter': 'Axis/Pull',
}  # in hand mode: this axis stands still until the other one is home
BLINK = 0.15  # s: a watched signal may be wrong for so long before it counts
WIRE = 3600.0, 20800.0  # uA: outside of these the wire of an analog sensor is broken or shorted
LIFT_S = 0.6
MEANS, EVEN = 10, 0.05  # so many readings make a mean, and so far an axis may be off its speed meanwhile, as a share
QUICK = 0.04  # s to stop an axis that comes slowly to the ball of the probe
SILENT = 0.1  # s without a new reading of the probe while a part comes to it: 16 rounds of its board
UNDONE = (
    'The axis cell has shut its shutter, but the tray still lies on the strips: look why it was not taken',
    'The axis cell has shut its shutter, but no tray is seen on the strips: look where it is',
)
LATE = 'The shutter of the axis cell is open for more than 3 minutes: look at the axis cell first. When its shutter is shut, press Reset'
ALREADY = 'The strips of the lift show already what the axis cell should do now. Look whether its shutter is shut and whether the tray is where it belongs'
LEAVES = 1.0  # mm after which the ball has to be free when the way begins at a face
RESTS = 0.3  # s until the mean of the probe holds nothing of the last step, electronics/C1/gauge
# s for which the step in the plate of the masters and the chart of the arm count. Assumption
DAY, MONTH = 86400.0, 35 * 86400.0
CROSS = 30.0  # mm beside the two lines along which the ground bar has shown the arm. Farther aside nobody knows how straight it runs
ALIKE = 0.004  # mm that the rings of the plate may differ in what they say about the ball. More means dirt, or a size that was typed wrong. Assumption
HOLE_AT = 0.02  # mm, one sigma: how far a hole may lie beside its place, seen from the sides of its part. Assumption
STAYS = 0.004  # mm between two touches of the same place of the ground bar. More means that it has moved. Assumption
GROWS = dict(alu=23.0e-6, steel=11.5e-6)  # 1/K, as design/Gauge/src/work.py counts. The master rings are of steel
PASS = 180.0  # s that a neighbour may need with its shutter open. After a longer time without power a person has to look. Assumption
BACK = 5.0  # s after the shutter is shut until the power is back by itself. Later than that something else has taken it away
SETTLE = 8.0  # s with power until the sensor has to show what the neighbour has done
APART = 0.1  # mm between a glass scale and its motor: more than the errors of a screw
TRAY = ('neighbour', 'lies', 'camera', 'seat', 'screw', 'tighten', 'trace', 'straight', 'runin', 'play')  # trays.py
WHOLE = ('person', 'ask', 'stay', 'pass')  # orders that wait for somebody and have no time limit


rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def coming(cell):
    """Channels that the program already uses and the wire list does not have yet, with the reason. A cell with one of them does not start on hardware."""
    return [r for r in rd(H / 'cells/coming.csv') if r['cell'] == cell]


def channels(cell):
    """The wire list of a cell with what is still to come. A device of coming.csv takes the place of the one with the same name."""
    new = coming(cell)
    old = rd(H.parent / cell / 'electrical/channels.csv')
    return [r for r in old if r['device'] not in {q['device'] for q in new}] + [{k: q[k] for k in old[0]} for q in new]


class Table(dict):
    """The file of a cell. Nobody changes it, so copies of a machine share it."""

    def __deepcopy__(s, memo):
        return s


class Lists(dict):
    """The lists of a cell. The one of a turned part is made from its short plan when somebody asks for it."""

    def __init__(s, L, q):
        super().__init__(L)
        s.q = q

    def __contains__(s, n):
        return super().__contains__(n) or n in s.q['turned']

    def __missing__(s, n):
        plan = s.q['turned'][n]
        L = turn.rows(s.q['place'], plan)
        if turn.sign(L) != plan['sign']:
            raise ValueError('the moves of this part are not the ones that were checked: run design/Lathe/src/turned.py and build_cells.py')  # fmt: skip
        s[n] = L
        return L

    def get(s, n, other=None):
        return s[n] if n in s else other


def load(cell, folder=None):
    """The file of a cell, one copy for all who ask."""
    return _load(cell, folder)


@functools.lru_cache(None)
def _load(cell, folder):
    q = Table(json.loads((pathlib.Path(folder or H / 'cells') / f'{cell}.json').read_text(encoding='utf-8')))
    q['ways'] = {}
    if 'turned' in q:
        q['lists'] = Lists(q['lists'], q)
    if cell == 'Gauge':
        q['lists'] = partlists.Lists(q)
    if cell == 'Axis':  # each tray also works in the second place of the table, and was played there
        two = {f'{n}, place 2': trays.second(L, q['second'], q['fixed']) for n, L in q['lists'].items() if not n.startswith('tray of')}  # fmt: skip
        q['lists'] |= two
        q['played'] = sorted([*q['played'], *two])
    return q


tree = functools.lru_cache(1 << 14)(lambda t: ast.parse(t, mode='eval').body)
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def calc(t, values):
    """A number of steps.csv: digits, names of process.csv or of the job, + - * / and brackets."""

    def f(e):
        if isinstance(e, ast.Constant):
            return float(e.value)
        if isinstance(e, ast.Name):
            return float(values[e.id])
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
            return -f(e.operand)
        return OPS[type(e.op)](f(e.left), f(e.right))

    return f(tree(str(t)))


def fill(t, par):
    return re.sub(r'\{(\w+)\}', lambda m: str(par[m[1]]), t) if '{' in t else t


def config(names=CELLS, short=1.0, folder=None):
    """The units of these cells as machines for runtime.Plant."""
    out = {}
    for c in names:
        q = load(c, folder)
        for u, A in q['units'].items():
            n = c if len(q['units']) == 1 else f'{c} {u}'
            hot = q['heaters'] if u == 'hall' else {}
            out[n] = dict(cell=c, unit=u, axes={k: dict(v) for k, v in A.items()}, moves={}, inputs=[], outputs=[], recipe={}, heaters=hot, short=short, folder=folder)  # fmt: skip
    return dict(machines=out, interlocks=[])


# --- ways that were played ---
class Ways:
    """Straight pieces between places of all axes of a unit. A move is allowed when both ends lie on the same piece."""

    def __init__(s, names, pieces, rooms=(), fold=None, apart=None):
        """fold: an axis with equal places all round, its first place and the angle between two: the tool disc of the mill.
        apart: (axis, other): while the other one stands at home, a plane separates this axis from everything else (build_cells.py proves it).
        """
        import numpy as np

        s.np, s.names, s.fold, s.apart = np, list(names), fold, apart
        s.turning, s.plain = None, None
        if fold or apart:
            s.plain = list(pieces)
        if apart:
            l, m = (s.names.index(n) for n in apart)
            pieces = [tuple((*p[:l], 0.0, *p[l + 1 :]) for p in (a, b)) if a[m] == b[m] == 0 and a[l] == b[l] else (a, b) for a, b in pieces]  # fmt: skip
        if fold:
            i = s.names.index(fold[0])
            on = lambda p: (*p[:i], s._fold(p[i]), *p[i + 1 :])
            turns = [(on(a), on(b)) for a, b in pieces if abs(a[i] - b[i]) > TURNS]
            pieces = [(on(a), on(b)) for a, b in pieces if abs(a[i] - b[i]) <= TURNS]
            s.turning = Ways(names, turns)
            s.still = {(a, b) for a, b in turns if a == b} | {(a, a) for a, b in turns}
        L = sorted({(tuple(a), tuple(b)) for a, b in pieces if a != b})
        s.P = np.array([a for a, _ in L], float).reshape(len(L), len(s.names))
        s.D = np.array([b for _, b in L], float).reshape(len(L), len(s.names)) - s.P
        s.L2 = (s.D**2).sum(1)
        s.rooms = s.boxes(rooms)
        s.graph = None

    def __deepcopy__(s, memo):
        return s

    def _fold(s, v):
        v = round(v - s.fold[1], 3) % s.fold[2]
        return 0.0 if v > s.fold[2] - 0.05 else v

    def boxes(s, rooms):
        return [tuple(s.np.array([q[n] for n in s.names], float) for q in r[:2]) for r in rooms]

    def on(s, p, slack):
        """Which pieces pass through this place."""
        np = s.np
        if not len(s.P):
            return np.zeros(0, bool)
        u = np.clip(((p - s.P) * s.D).sum(1) / s.L2, 0, 1)
        return (abs(s.P + u[:, None] * s.D - p) <= slack).all(1)

    def free(s, a, b, slack):
        if s.apart:
            l, m = s.apart
            if max(abs(a[m]), abs(b[m])) <= slack[m] and abs(a[l] - b[l]) <= slack[l]:
                a, b = a | {l: 0.0}, b | {l: 0.0}
        if s.fold:
            n = s.fold[0]
            if s._turned(a, b, slack):
                return True
            far = abs(a[n] - b[n]) > TURNS
            a, b = a | {n: s._fold(a[n])}, b | {n: s._fold(b[n])}
            if far:  # the disc turns: only where it turned when it was played
                w = tuple(slack[k] for k in s.names)
                at, to = (tuple(q[k] for k in s.names) for q in (a, b))
                near = lambda p, q: all(abs(x - y) <= z for x, y, z in zip(p, q, w))
                return (
                    s.turning.free(a, b, slack)
                    if at != to and not near(at, to)
                    else any(near(at, p) for p, _ in s.still)
                )
        return s._free(a, b, slack)

    def _turned(s, a, b, slack):
        """Is this a part of one turn that was played? After a stop the table may stand between two of its equal places. The same turn may begin at each of them."""
        n, _, pitch = s.fold
        i = s.names.index(n)
        lo, hi = sorted((a[n], b[n]))
        for p, q in s.plain:
            if abs(p[i] - q[i]) <= TURNS or any(
                max(abs(p[k] - q[k]), abs(a[m] - p[k]), abs(b[m] - p[k])) > slack[m]
                for k, m in enumerate(s.names)
                if k != i
            ):
                continue
            u, v = sorted((p[i], q[i]))
            j = math.ceil((hi - v - slack[n]) / pitch)  # so many places further
            if u + j * pitch - slack[n] <= lo:
                return True
        return False

    def _free(s, a, b, slack):
        np = s.np
        a, b, w = (np.array([q[n] for n in s.names], float) for q in (a, b, slack))
        if (abs(a - b) <= w).all():
            return True
        if (s.on(a, w) & s.on(b, w)).any():
            return True
        N = np.unique(np.vstack([s.P, s.P + s.D]), axis=0) if len(s.P) else np.zeros((0, len(a)))
        u = ((N - a) @ (b - a)) / ((b - a) ** 2).sum()  # one move over several played pieces that lie in one line
        j = np.where((abs(a + u[:, None] * (b - a) - N) <= w).all(1) & (u > 0) & (u < 1))[0]
        L = [a, *N[j[np.argsort(u[j])]], b]
        if len(L) > 2 and all((s.on(p, w) & s.on(q, w)).any() for p, q in zip(L, L[1:])):
            return True
        return any(((lo - w <= a) & (a <= hi + w) & (lo - w <= b) & (b <= hi + w)).all() for lo, hi in s.rooms)

    def _graph(s):
        np = s.np
        N = np.unique(np.round(np.vstack([s.P, s.P + s.D]), 3), axis=0)
        near = C.defaultdict(dict)
        tight = np.full(len(s.names), 0.02)
        lies = np.array([s.on(p, tight) for p in N])  # node x piece
        for i in range(len(s.P)):
            j = np.where(lies[:, i])[0]
            u = (N[j] - s.P[i]) @ s.D[i]
            for x, a in enumerate(j):
                for y, b in enumerate(j):
                    if a != b:
                        w = float(abs(N[a] - N[b]).max()) + 40.0  # each stop costs time
                        if w < near[a].get(b, 9e9):
                            near[a][b] = w
        s.graph = N, near

    def snap(s, a, creep):
        """The played place that belongs to a. An axis that stopped on a force stands a little beside it, at most its creep."""
        np = s.np
        if s.plain:
            return Ways(s.names, s.plain).snap(a, creep)
        A, w = (np.array([q[n] for n in s.names], float) for q in (a, creep))
        j = np.where(s.on(A, w + TIGHT))[0]
        if not len(j) or s.on(A, np.full(len(w), TIGHT)).any():
            return a
        F = np.array([s._foot(i, A[None])[0] for i in j])
        f = F[abs(F - A).sum(1).argmin()]
        return a | {n: float(z) for n, z, c in zip(s.names, f, w) if c}

    def route(s, a, b):
        """Shortest way over played pieces from a to b, as places after a. None: there is none."""
        import heapq

        np = s.np
        if s.plain:
            return Ways(s.names, s.plain).route(a, b)
        s.graph or s._graph()
        N, near = s.graph
        A, B = (np.array([q[n] for n in s.names], float) for q in (a, b))
        w = np.full(len(s.names), TIGHT)
        ends = {}
        for k, p in (('a', A), ('b', B)):
            on = s.on(p, w)
            ends[k] = {
                j for i in np.where(on)[0] for j in np.where((abs(s._foot(i, N) - N) <= 0.02).all(1))[0].tolist()
            }
            if (on & s.on(B if k == 'a' else A, w)).any():
                return [dict(b)]
        if not ends['a'] or not ends['b']:
            return None
        best = {j: float(abs(N[j] - A).max()) for j in ends['a']}
        come, heap = {}, [(v, j) for j, v in best.items()]
        heapq.heapify(heap)
        while heap:
            v, j = heapq.heappop(heap)
            if v > best[j]:
                continue
            if j in ends['b']:
                L = [j]
                while L[-1] in come:
                    L.append(come[L[-1]])
                out = [dict(zip(s.names, map(float, N[j]))) for j in L[::-1]]
                return [p for p in out if max(abs(p[n] - a[n]) for n in p) > 0.02] + [dict(b)]
            for k, c in near[j].items():
                if v + c < best.get(k, 9e9) - 1e-9:
                    best[k], come[k] = v + c, j
                    heapq.heappush(heap, (v + c, k))
        return None

    def _foot(s, i, N):
        np = s.np
        u = np.clip(((N - s.P[i]) @ s.D[i]) / s.L2[i], 0, 1)
        return s.P[i] + u[:, None] * s.D[i]


def pieces(q, unit, lists):
    """All straight pieces that this unit went in the given lists, without axes that turn something round."""
    A = {n: a for n, a in q['units'][unit].items() if not a.get('round') and not a.get('feed')}
    out = []
    for name in lists:
        at = dict.fromkeys(A, 0.0)
        for r in q['lists'][name]:
            if r[7] == unit and r[3]:
                for p in r[8]['points'][1:-1] if len(r) > 8 and r[8] and 'follow' in r[8] else ():
                    new = at | dict(zip(r[8]['names'], p))
                    out.append((tuple(at.values()), tuple(new.values())))
                    at = new
                new = at | {n: v for n, v in r[3].items() if n in A}
                out.append((tuple(at.values()), tuple(new.values())))
                at = new
        for job, to in q['links']:
            if jobs.linked(q, job, name):
                new = at | {n: v for n, v in to.items() if n in A}
                out.append((tuple(at.values()), tuple(new.values())))
                at = new
    return list(A), out


def ways(q, unit, name=''):
    """The played ways of a unit over all lists. The winder has another pitch for each core, so there every list stands alone. So does each tray of the axis cell, with the ways that fetch it, and each height of blanks in the long mill."""
    alone = unit in ('wind', 'Axis', 'LongMill')
    key = (unit, name) if alone else unit
    if key not in q['ways']:
        fold = None
        if q['cell'] == 'Mill':
            place = jobs.blocks(q)['place']
            fold = 'Mill/Disc', place[0] - ASIDE, place[0] - place[1]
        if unit == 'LongMill' and longbed.made(name):
            fold = 'LongMill/Disc', longbed.blocks(q, name)['place'][0] - ASIDE, longbed.ANGLE
        if unit == 'wind':
            c = max(r[3].get('wind/Wind C', 0.0) for r in q['lists'][name])
            fold = 'wind/Wind C', 0.0, 2 * c  # the needle stood half a slot to each side of a tooth
        q['ways'][key] = Ways(*pieces(q, unit, jobs.of(q, name) if alone else q['played']), fold=fold, apart=q['values'].get('apart'))  # fmt: skip
    return q['ways'][key]


def ways_of(q, unit, name, rooms):
    """The played ways of the list of a job. A list that is only made from played ones, like a turned part, brings its own."""
    out = ways(q, unit, name) if name in q['played'] or name == 'mill' or longbed.made(name) else Ways(*pieces(q, unit, [name]))  # fmt: skip
    out.rooms = out.boxes(rooms) if q['cell'] == 'Lathe' else []
    return out


def unplayed(q, unit, spec):
    """(moves of this job, '' or the first one that the machine would refuse because nobody has played its way). veto() of a unit says the same, but only when the job has come that far."""
    L, rooms = make(q, unit, spec)['moves'], jobs.rooms(q, unit, spec)
    on = ways_of(q, unit, spec['list'], rooms)
    at = dict.fromkeys(on.names, 0.0)
    at |= {n: z for n, z in (spec.get('at') or {}).items() if n in at}
    tight = dict.fromkeys(at, TIGHT)
    for k, m in enumerate(L):
        b = at | {n: z for n, z in m['to'].items() if n in at}
        if 'kept' in m:
            good = True
        elif 'way' in m and 'cuts' not in m:
            box = [m['way']['room']] if 'room' in m['way'] else rooms
            good = box and all(inside(p, box) for p in (at, b))
        else:
            good = 'cuts' in m or on.free(at, b, tight)
        if not good:
            return L, f"step {k}, {m['what']}: nobody has played the way from {at} to {b}"
        at = b | {n: z for n, z in m.get('drawn', {}).items() if n in b}
    return L, ''


def between(q, name):
    """Is every place of this list between the places of played lists with the same steps? '' or why not."""
    L = q['lists'][name]
    like = [
        q['lists'][p]
        for p in q['played']
        if len(q['lists'][p]) == len(L) and all(a[1:3] == b[1:3] and a[4] == b[4] for a, b in zip(L, q['lists'][p]))
    ]
    if not like:
        return f'no list with the steps of {name} was played'
    A = {n: a for u in q['units'].values() for n, a in u.items()}
    for i, r in enumerate(L):
        for n, v in r[3].items():
            if A[n].get('round'):
                continue
            w = [p[i][3][n] for p in like if n in p[i][3]]
            if not w or not min(w) - 0.05 <= v <= max(w) + 0.05:
                return f"{name}, step {i + 1} {r[2]}: {n.split('/')[1]} {v:g} lies outside of what was played, {min(w, default=0):g} to {max(w, default=0):g}"
    return ''


# --- from played rows to moves and orders ---
PLACE = 3300.0  # mV that our own actuator A15 gives with its rod fully out, electronics/A15
CHANGE = ('feed', 'pace', 'time', 'turns', 'lift', 'short', 'skip', 'kept')


def output(q, v):
    """mA for this value. Most outputs rise from their zero to the full value. One with a line of its own goes from point to point, and it rests at 20 mA."""
    if 'line' not in q:
        u = v / q['full']
        return min(4 + 16 * u if q['range'] == '4-20' else 20 * u, 20.0)
    L = q['line']
    if not v:
        return 20.0
    for (a, p), (b, r) in zip(L, L[1:]):
        if v < b:
            return min(p, p + (v - a) / (b - a) * (r - p))
    return L[-1][1]


def asked(q, mA):
    """The other way round: what this current asks for."""
    if 'line' not in q:
        return (max(mA - 4, 0) / 16 if q['range'] == '4-20' else mA / 20) * q['full']
    L = q['line']
    if mA >= L[0][1]:
        return 0.0
    for (a, p), (b, r) in zip(L, L[1:]):
        if mA > r:
            return a + (mA - p) / (r - p) * (b - a)
    return L[-1][0]


class Maker:
    """Turns rows of a played list into the moves and orders of one unit."""

    def __init__(s, q, unit, name, par):
        s.q, s.unit, s.name, s.par, s.base = q, unit, name, par, par
        s.sig, s.A = q['signals'], q['units'][unit]
        s.val = q['values'] | {k: v for k, v in par.items() if isinstance(v, (int, float))}
        s.known = (
            {}
        )  # what fit() has found: a job begins while other units of its cell work, and the program may not stand still for that (run.py, ALIVE)
        s.rules = [
            r
            for r in q['rules']
            if r.get('unit', unit) == unit and re.fullmatch(r.get('job', '.*'), name) and (not r.get('if') or par.get(r['if']))  # fmt: skip
        ]
        s.moves, s.orders, s.names = [], C.defaultdict(list), []
        s.is_on, s.speed = set(), {}
        s.at = dict.fromkeys(s.A, 0.0)
        s.place = q.get('stand')
        s.own, s.raised = (
            {},
            0.0,
        )  # what only this row says. mm that the part stays over the ring until it goes up again
        s.mid, s.pads = (
            None,
            None,
        )  # gauge cell: middle of the hole over the ball, and where the hand stood when the pads took the part

    # --- the gauge cell: which face the ball touches and which edge the cone follows, seen from the hand. See lie.py ---
    def hand(s, at):
        """Where the hand stands in the room: x, y and its angle."""
        return s.place['hand'][0] + at['Gauge/X'], s.place['hand'][1] - at['Gauge/Y'], at['Gauge/C']

    def spot(s, tool, at):
        x, y, c = s.hand(at)
        return [round(v, 3) + 0.0 for v in lie.turn(s.place[tool][0] - x, s.place[tool][1] - y, -c)]

    def cut(s, row, ahead):
        """Where the cone stands at the end of this way, and the directions of the edges that it follows there."""
        if row[1] != 'cutter' or not {'Gauge/X', 'Gauge/Y'} & row[3].keys() or 'Gauge/C' in row[3]:
            return None
        a, b = s.spot('cone', s.at), s.spot('cone', s.at | row[3])
        first = lambda r: dict(zip(r[8]['names'], r[8]['points'][1])) if len(r) > 8 and r[8] else r[3]
        if row[2].startswith('hole '):
            return dict(h=b, hole=True)
        down = next((r for r in ahead[:1] if r[2].startswith('down ')), None)
        up = s.raised or down and len(down) > 9 and down[9].get('raised', 0.0)
        more = dict(raised=up) if up else {}
        on = [row[2].startswith('along')]
        L = [(a, b)] if on[0] else []
        after = next((r for r in ahead if {'Gauge/X', 'Gauge/Y'} & r[3].keys()), None)
        if after and after[2].startswith('along'):
            L.append((b, s.spot('cone', s.at | row[3] | first(after))))
        T = [[round((q[i] - p[i]) / math.dist(p, q), 4) + 0.0 for i in (0, 1)] for p, q in L if math.dist(p, q) > 0.01]
        return (
            dict(h=b, along=T, **more) if L else None
        )  # a way that is too short to have a direction still goes with the part

    def touched(s, r, row):
        """Which face of the part comes to the ball."""
        n = r['axis'][-1]
        if n not in 'XY':
            return None
        d = (r['way'], 0) if n == 'X' else (0, -r['way'])
        c = s.at['Gauge/C']
        return dict(h=s.spot('ball', s.at), n=[round(v, 3) + 0.0 for v in lie.turn(*d, -c)], c=c, hole=s.mid if row[2].endswith(('the hole', 'the ring')) else None)  # fmt: skip

    def fit(s, row):
        """The rules of steps.csv for this row."""
        k = tuple(row[i] for i in (1, 2, 4))
        if k not in s.known:
            s.known[k] = [r for r in s.rules if r.get('station') not in ('start', 'end') and all(re.fullmatch(r.get(n, '.*'), t) for n, t in zip(('station', 'what', 'act'), k))]  # fmt: skip
        return [r for r in s.known[k] if not r.get('axis') or f"{s.unit}/{r['axis']}" in row[3]]

    def say(s, r, q, on=1):
        return fill(r.get('say') or q.get('say' if on else 'say_off') or q.get('say') or '', s.par | dict(name=r.get('name', '')))  # fmt: skip

    def seconds(s, to):
        t = 0.3
        for n, v in to.items():
            a, d = s.A[n], abs(v - s.at[n])
            t = max(t, 1.875 * d / (PACE * a['v']), math.sqrt(5.7735 * d / (PACE * a['a'])))
        return round(t, 3)

    def proofs(s, X, on, r):
        """What has to be seen after switching X, and what is watched from then on."""
        q, out = s.sig[X], []
        for p in q.get('proof', ()):
            g = s.sig[p]
            if on:
                out += [dict(do='prove', what=p, want=1, most=q.get('most_s', g.get('most_s', 5)), say=g.get('say', '')), dict(do='guard', what=p, want=1, say=g.get('say', ''))]  # fmt: skip
            elif g.get('rests') == 0:
                out.append(dict(do='prove', what=p, want=0, most=15.0, say=g.get('say_off', '')))
        return out

    def expand(s, r):
        """One rule of steps.csv as orders for the unit."""
        d, X = r['do'], fill(r.get('name', ''), s.par)
        v = calc(fill(r['value'], s.par), s.val) if 'value' in r and d not in ('keep', 'trim') else None
        lo, hi = (calc(fill(r[k], s.par), s.val) if k in r else None for k in ('low', 'high'))
        q = s.sig.get(X, {})
        most = calc(r['most_s'], s.val) if 'most_s' in r else q.get('most_s', 5.0)
        if d == 'on':
            if X in s.is_on:
                return []
            s.is_on.add(X)
            rest = [o for p in s.proofs(X, 0, r) for o in [p]]
            return [*rest, dict(do='put', what=X, v='on'), *s.proofs(X, 1, r)]
        if d == 'off':
            if X not in s.is_on and r.get('station') != 'start':  # from the job before it may still be on
                return []
            s.is_on.discard(X)
            return [*(dict(do='free', what=p) for p in q.get('proof', ())), dict(do='put', what=X, v='off'), *s.proofs(X, 0, r)]  # fmt: skip
        if d == 'spin':
            if s.speed.get(X, 0.0) == v:
                return []
            old, s.speed[X] = s.speed.get(X, 0.0), v
            own = [X] if q['kind'] == 'spindle' else []
            free = [dict(do='free', what=p) for p in own + q.get('proof', [])]
            on = [dict(do='put', what=q['enable'], v='on' if v else 'off')] if 'enable' in q else []
            if not v:
                still = [dict(do='within', what=X, low=-60.0, high=60.0, most=40.0, say=q['say_off'])] if own else []
                return [*free, dict(do='dial', what=X, value=0.0), *on, *still, *s.proofs(X, 0, r)]
            rest = [] if old else s.proofs(X, 0, r)
            band = lambda a, b: dict(
                zip(('low', 'high'), sorted((a * v, b * v)))
            )  # an angle head turns the other way round for its drill at the back
            speed = [dict(do='within', what=X, **band(0.96, 1.04), most=q.get('most_s', 15.0), say=q['say']), dict(do='guard', what=X, **band(0.8, 1.12), say=q['say'])] if own else []  # fmt: skip
            return [*free, *rest, dict(do='dial', what=X, value=v), *on, *speed, *s.proofs(X, 1, r)]
        if d == 'prove':
            return [dict(do=d, what=X, want=int(v), most=most, say=s.say(r, q, v))]
        if d in ('guard', 'watch'):
            band = {} if v is not None else dict(low=lo if lo is not None else q.get('low', -9e9), high=hi if hi is not None else q.get('high', 9e9))  # fmt: skip
            want = {} if v is None else dict(want=int(v))
            more = dict(grace=4.0) if d == 'watch' else dict(allow=calc(r['most_s'], s.val)) if 'most_s' in r else {}
            if v is not None and lo is not None:  # it shows something only while the axis moves. low: s until it has to
                more['grace'] = lo
            return [dict(do='guard', what=X, say=s.say(r, q, 1 if v is None else v), **want, **band, **more)]
        if d == 'free':
            return [dict(do=d, what=X)]
        if d == 'within':
            return [dict(do=d, what=X, low=lo if lo is not None else q['low'], high=hi if hi is not None else q['high'], most=most, say=s.say(r, q))]  # fmt: skip
        if d == 'dial':
            if v > q.get('high', 9e9):
                raise ValueError(q['say'])
            return [dict(do=d, what=X, value=v)]
        if d == 'keep':
            return [dict(do=d, what=X, by=r['value'], low=lo, high=hi)]
        if d == 'trim':
            by, runs = r['value'].split('/')
            return [dict(do=d, what=X, by=by, runs=runs, want=lo, say=s.say(r, s.sig[by]))]
        if d in ('touch', 'squeeze', 'length'):
            n = max(s.moved, key=lambda n: abs(s.moved[n][1] - s.moved[n][0]))
            a, b = s.moved[n]
            if d == 'length':
                return [dict(do=d, what=X, axis=n, way=1 if b > a else -1, reach=v, short=s.held_back, cutter=s.par.get('cutter', ''), say=s.say(r, q))]  # fmt: skip
            out = dict(do=d, what=X, axis=n, way=1 if b > a else -1, reach=v, low=lo, high=hi, say=s.say(r, q))
            if q['kind'] == 'ib' and s.par.get('metal') == 'alu' and not s.on_ring:  # the ball dents it more than steel
                out['dent'] = s.val['dent_down' if n.endswith('/Z') else 'dent_side']
            if q['kind'] == 'ib' and s.place and (f := s.touched(out, s.now)):
                out['face'] = f
                if f['hole']:
                    s.line = dict(n=f['n'], c=f['c'], mid=f['hole'], half=round(math.dist(f['h'], f['hole']), 4))
                    if s.on_ring:
                        d_ = min(s.q['stand']['rings'], key=lambda q: math.dist(q[:2], s.mid))[2]
                        out |= dict(size=[f'ring {d_:g}', 'ring', d_], line=s.line)
            if q['kind'] == 'ib' and s.place and s.now[2] == 'touches the lower side':
                out['below'] = s.spot('ball', s.at)
            if (
                q['kind'] == 'ib'
                and s.place
                and s.name in s.place.get('masters', ())
                and s.now[2].endswith((' side', ' floor'))
            ):
                out['size'] = ['master', s.now[2].split()[-1], 0.0]
            if 'size' in s.own:
                out['size'] = [s.own['size'], s.now[2].split()[-1], s.own['drawn']]
                if 'hole' in s.now[2]:
                    out['line'] = s.line
            return [out]
        if d == 'feel':  # held: the way begins where the ball still touches the face before
            held = any(o['do'] == 'touch' for o in s.orders[len(s.moves)])
            return [dict(do=d, what=X, low=lo, high=hi, rest=v, held=held, grace=0.0, most=1.0, say=s.say(r, q))]
        if d == 'angle':
            return [dict(do=d, what=X, value=v, most=most, say=s.say(r, q))]
        if d == 'meet':  # at the setter the row says nothing about it, there it is the axis that just came down
            n = max(s.moved, key=lambda n: abs(s.moved[n][1] - s.moved[n][0]))
            a, b = s.moved[n]
            return [dict(do=d, what=X, short=probing.START, reach=probing.BEYOND, say=s.say(r, q)) | dict(axis=n, way=1 if b > a else -1) | {k: s.own[k] for k in ('axis', 'way', 'blank', 'of', 'side', 'program', 'last', 'pallet') if k in s.own}]  # fmt: skip
        if d in ('scales', 'sizes'):
            return [dict(do=d, what=X)]
        if d == 'held':
            return [dict(do=d, what=X, **s.pads, b=s.hand(s.at))]
        if d == 'press':
            n = max(s.moved, key=lambda n: abs(s.moved[n][1] - s.moved[n][0]))
            a, b = s.moved[n]
            tall, high = s.par.get('tall', 0.0), s.par.get('high', 0.0)
            piece = s.par.get('piece', '')
            return [dict(do=d, what=X, axis=n, way=1 if b > a else -1, short=s.held_back, travel=v, wide=lo, more=hi, tall=tall, high=high, piece=piece, say=s.say(r, q), early=s.say(r if 'say' in r else dict(name=X), q, 0))]  # fmt: skip
        if d == 'coil':
            return [dict(do=d, what=X, value=v, low=lo, high=hi, judge=False, say=s.say(r, q), most=9e9)]
        if d == 'filled':
            return [dict(do=d, what='disc', now=s.par['now'], new=s.par['fresh'])]
        if d == 'holder':
            return [dict(do=d, what=X, value=v, say=s.say(r, q), most=9e9)]
        if d == 'wear':
            h = s.val['wear_h_steel' if s.par.get('steel') else 'wear_h_soft']
            sec = way_of(s.moves[-1]['way']).seconds if 'way' in s.moves[-1] else s.moves[-1]['seconds']
            return [dict(do=d, what=X, by=round(sec / 3600 / h, 5))]
        if d in ('count', 'swept', 'raised'):
            return [dict(do=d, what=X)]
        if d == 'measure' and s.place and s.name not in s.q['played']:
            return []  # its touches know their size, see _sizes(). Other holes only say where the part is
        if d == 'ring':
            d_ = min(s.q['stand']['rings'], key=lambda q: math.dist(q[:2], s.mid))[2]
            return [dict(do=d, what=X, value=v, ring=f'{d_:g}', say=s.say(r, q))]
        if d == 'measure' and s.place:
            return [dict(do=d, what=X, value=v, line=s.line, say=s.say(r, q))]
        if d == 'verdict' and lo is not None:
            return [dict(do=d, what=X, low=lo, high=hi, say=s.say(r, q))]
        if d == 'least':
            return [dict(do=d, what=X, low=lo, begin=True, say=s.say(r, q))]
        if d == 'mean':  # while this axis runs with this speed, some time after it has reached it
            return [dict(do=d, what=X, axis=f"{s.unit}/{r['axis']}", speed=v, settle=lo, begin=True, say=s.say(r, q))]
        if d == 'rise':
            return [dict(do=d, what=X, low=lo, high=hi, say=s.say(r, q))]
        if d in ('measure', 'verdict', 'same', 'step', 'chart'):
            return [dict(do=d, what=X, value=v, say=s.say(r, q))]
        if d == 'wait':
            return [dict(do=d, what=X, value=v)]
        if d in TRAY:
            return [s.tray(r, d, X, v, lo, hi, most, s.say(r, q))]
        if d == 'heat':
            return [dict(do=d, what=X, value=v, rate=1.5, most=1800.0)]
        if d in ('typed', 'judged'):
            return [dict(do='typed', what=X, value=v, low=lo, high=hi, judge=d == 'judged', cut=s.par.get('cut', -1), say=s.say(r, q), most=9e9)]  # fmt: skip
        if (
            d == 'thread'
        ):  # the wire of this motor has to lie in the closed cutter. If not, the cutter opens, a person lays it in, and the cutter shuts
            # a new kind of motor gets its wire with its needle, so there a person comes in any case
            out, wire, band = X + ' out', s.par['motor'], dict(low=lo, high=hi)
            old = {} if 'if' in r else dict(wire=wire)
            return [
                dict(do='opens', what=X, drive=out, wire=old.get('wire'), **band, most=most, say=q['say_off']),
                dict(do='person', what=X, **old, say=s.say(r, q), most=9e9),
                dict(do='dial', what=out, value=v),
                dict(do='within', what=X, **band, most=most, say=q['say']),
                dict(do='wire', what=X, wire=wire),
            ]
        if d == 'wire':  # 1: the cutter holds the end of it, 0: the needle has it
            return [dict(do=d, what=X, wire=s.par['motor'] if v else None)]
        if d in WHOLE:
            return [dict(do=d, what=X, say=s.say(r, q), most=9e9, **(dict(want=int(v)) if d == 'pass' else {}))]
        raise ValueError(f'unknown rule {d}')

    def run_in(s, place):
        """The axis in the tray. Its list says where its home mark, its ball and its ends are. Several axes may share a tray, so the stroke is that of this axis."""
        q, p = s.own['run'], s.par
        return dict(motor=f'Axis/Tray motor {place}', place=place, lead=p['lead'], kind=p['kind'], speed=s.val['run_mm_s'], stroke=min(p.get('stroke', q['stroke']), q['stroke']), at=q['at'], room=q['room'])  # fmt: skip

    def tray(s, r, d, X, v, lo, hi, most, say):
        """Orders of the axis cell, see trays.py."""
        out, own, p = dict(do=d, what=X, value=v or 0.0, most=9e9, say=say), s.own, s.par
        place = p.get('place', 1)
        if d == 'neighbour':
            return dict(do=d, what='', want=int(v), most=9e9)
        if d == 'lies':
            return dict(do=d, what='', want=int(v), place=int(X), most=9e9)
        if d == 'camera':
            return out | dict(see=own['see'], first=own['first'], most=most)
        if d == 'runin':
            return out | s.run_in(place) | dict(times=int(s.val['runin_times']))
        if d == 'play':
            return out | s.run_in(place) | dict(low=lo, high=hi, home=s.val['home_mm'])
        if d not in ('seat', 'screw', 'tighten'):
            return out
        side = next(n for n in s.now[3] if n in ('Axis/Upright', 'Axis/Y'))
        a, b = s.at[side], s.now[3][side]
        out |= dict(axis=side, way=1 if b > a else -1, turn='Axis/Upright turn' if side == 'Axis/Upright' else 'Axis/Side turn')  # fmt: skip
        if d == 'seat':
            return out | dict(load=X, low=lo, must='say' in r)
        out |= dict(load='Upright load' if side == 'Axis/Upright' else 'Y load', press=s.val['set_down_N'], touch=s.val['set_down_N'] / 2, nr=own['nr'], turns=own['turns'], hard=out['turn'].split('/')[1] + ' load', idle=s.val['idle_Nm'])  # fmt: skip
        if d == 'tighten':
            return out | {'to': b}
        n = min(out['turns'], abs(b - a) / lo)
        return out | {'from': a, 'to': b} | dict(low=lo, high=hi, turns=round(n, 3), free=round(abs(b - a) - n * lo, 3), retry=int(s.val['retry']), beside=s.val['beside_mm'], held=s.before == 'key to its screw', side=['Axis/X', 'Axis/Y' if side == 'Axis/Upright' else 'Axis/Side'])  # fmt: skip

    def put(s, r, k):
        s.orders[k] += s.expand(r)

    def edge(s, which):
        s.par = s.base
        for r in s.rules:
            if r.get('station') == which:
                s.put(r, len(s.moves))

    def row(s, row, ahead=()):
        """One played row: orders before it, the move, orders after it. ahead: the next ones. row[8]: a way of several pieces. row[9]: names that hold only for this row."""
        s.own = (len(row) > 9 and row[9]) or {}
        s.par = s.base | {k: fill(v, s.base) if isinstance(v, str) else v for k, v in s.own.items()}
        fit = s.fit(row)
        s.before, s.now, s.on_ring = (getattr(s, 'now', None) or row)[2], row, row[2].endswith('the ring')
        cut = None
        if s.place:
            s.raised = s.own.get('raised', s.raised if row[2].startswith('along') else 0.0)
            cut = s.cut(row, ahead)
            if row[2] == 'over the ball':
                s.mid = s.spot('ball', s.at | row[3])
            elif row[2] == 'pads close':
                s.pads = dict(a=s.hand(s.at), over=False)
            elif row[2] == 'turns it over':
                s.pads['over'] = True
        for r in fit:
            if r.get('when') == 'before' and r['do'] not in CHANGE:
                s.put(r, len(s.moves))
        to = {n: v for n, v in row[3].items() if n in s.A}
        way = row[8] if len(row) > 8 else None
        if way and any(n not in s.A for n in way['names']):
            raise ValueError(f'{row[2]}: this unit does not move all axes of the way')
        m = dict(step=row[0], what=f'{row[1]}: {row[2]}')
        last = getattr(s, 'moved', {})
        s.moved = {n: (s.at[n], v) for n, v in to.items()}
        if not any(a != b for a, b in s.moved.values()):
            s.moved = last if to else s.moved or last
        for r in fit:
            if r['do'] not in CHANGE:
                continue
            if r['do'] == 'skip':  # an order does this move, together with another one
                to = {}
                continue
            if r['do'] == 'kept':
                m['kept'] = True
                continue
            v = calc(fill(r['value'], s.par), s.val)
            n = f"{s.unit}/{r['name']}" if 'name' in r else ''
            if r['do'] == 'turns':
                to[n] = s.at[n] + 360.0 * v
            elif r['do'] == 'lift':
                m['lift'] = [n, v]
            elif (
                r['do'] == 'short'
            ):  # stops so far before the played place. The rest is for the order that feels its way
                n = max(s.moved, key=lambda n: abs(s.moved[n][1] - s.moved[n][0]))
                s.held_back = v = v + s.par.get('tall', 0.0)  # a higher stack is met sooner
                m['drawn'] = {n: to[n]}  # the ways that follow were played from there
                to[n] -= math.copysign(v, to[n] - s.at[n])
            else:
                m[r['do']] = v
        if s.place and 'feed' in s.own:  # the planner knows better what the tool meets on this way
            m['feed'] = s.own['feed']
            m.pop('time', None)
        both = {'Gauge/X', 'Gauge/Y'} if s.place and {'Gauge/X', 'Gauge/Y'} & to.keys() else set()
        to |= {
            n: s.at[n] for n in both if n not in to
        }  # after a corrected way either of them may stand beside its place
        if way is None:
            to = {n: v for n, v in to.items() if n in both or abs(v - s.at[n]) > 1e-6 or s.A[n].get('feed')}
        if 'hole' in s.own:
            m['hole'] = s.own['hole']
        if to:
            m |= dict(to=to, seconds=s.seconds(to)) | (dict(cut=cut) if cut else {})
            if s.raised:
                m['low'] = s.spot('cone', s.at | to)
            if way:
                m['way'] = way
                if 'follow' in way:
                    h = [s.spot('cone', s.at | dict(zip(way['names'], p))) for p in way['points']]
                    to_ = [[round((b[i] - a[i]) / math.dist(a, b), 4) + 0.0 for i in (0, 1)] for a, b in zip(h, h[1:])]
                    m['cuts'] = [dict(cut, h=p, along=to_[max(i - 1, 0) : i + 1]) for i, p in enumerate(h)]
                    m['seconds'] = round(way_of(way).seconds, 3)
            elif 'pace' in m:  # a long way at an even speed, with the slope of its slowest axis
                m['feed'], a = m.pop('pace'), min(PACE * s.A[n]['a'] for n in to)
                m['long'] = d = max(abs(v - s.at[n]) for n, v in to.items())
                m['ramp'], m['seconds'] = a, round(track.even_time(d, m['feed'], a)[0], 3)
            elif 'feed' in m:
                d = math.sqrt(sum((v - s.at[n]) ** 2 for n, v in to.items() if s.A[n]['unit'] == 'mm')) or max(abs(v - s.at[n]) for n, v in to.items())  # fmt: skip
                m['seconds'] = max(m['seconds'], round(track.even_time(d, m['feed'], 400.0)[0], 3))
                m['long'] = d
            elif 'time' in m:
                m['seconds'] = max(m['seconds'], m['time'])
            s.moves.append(m)
            s.at.update({n: 0.0 if s.A[n].get('feed') else v for n, v in to.items()})
        if any(r['do'] == 'feel' for r in fit):  # only on the way: after it the ball may touch
            s.orders[len(s.moves)] += [dict(do='free', what=fill(r['name'], s.par)) for r in fit if r['do'] == 'feel']
        for r in fit:
            if r.get('when') == 'after' and r['do'] not in CHANGE:
                s.put(r, len(s.moves))
            if r['do'] == 'watch':
                s.orders[len(s.moves)].append(dict(do='free', what=fill(r['name'], s.par)))
            if r['do'] in ('least', 'mean') and to:
                s.orders[len(s.moves)] += [q | dict(begin=False) for q in s.expand(r)]

    def done(s):
        return dict(moves=s.moves, recipe={str(k): v for k, v in s.orders.items() if v}, end=dict(s.at))


def make(q, unit, spec):
    """The moves and orders of a job. spec: what the queue and the records keep: list, rows, parameters. See jobs.py."""
    m = Maker(q, unit, spec['list'], jobs.params(q, spec))
    m.at.update({n: z for n, z in spec.get('at', {}).items() if n in m.at})
    edges = not spec.get('home')  # on the way home after a dropped job nothing is worked on and nothing is asked
    edges and m.edge('start')
    L = jobs.rows(q, unit, spec)
    for i, r in enumerate(L):
        m.row(r, L[i + 1 : i + 4])
    if any(
        'low' in r for r in m.moves
    ):  # before the first move: later the part would hang in the jaws and nobody could finish it
        m.orders[0].insert(0, dict(do='height', what='ring over the ball'))
    edges and m.edge('end')
    out = m.done()
    if q['cell'] == 'Motors':
        jobs.cold(out, m.par)
    return out


# --- one unit of a cell ---
def turned(seen, c):
    """What the sensor of a wrist shows at the angle c. seen: pairs of angle and reading from the bench test, in the order of the angles."""
    if not seen:
        return c
    L = [list(map(float, seen[0]))]
    for a, v in seen[1:]:  # the reading begins again at 360
        L.append([a, L[-1][1] + (v - L[-1][1] + 180.0) % 360.0 - 180.0 if abs(a - L[-1][0]) < 180 else v])
    if len(L) == 1:
        return L[0][1] + c - L[0][0]
    i = min(max(sum(a <= c for a, _ in L) - 1, 0), len(L) - 2)
    (a, v), (b, w) = L[i], L[i + 1]
    return v + (w - v) * (c - a) / (b - a)


class Notes:
    """The records of a unit: each line also keeps the order and the place on a way at which it stands."""

    def __init__(s, j, unit):
        s.j, s.unit = j, unit

    def __getattr__(s, n):
        if n == 'j' or n.startswith('__'):
            raise AttributeError(n)  # a copy is being made
        return getattr(s.j, n)

    def put(s, **r):
        return s.j.put(**r, **s.unit.keeps_())


class Unit(trays.Orders, R.Machine):
    def __init__(s, name, cfg, bus, journal, learned=None):
        s.q, s.unit = load(cfg['cell'], cfg.get('folder')), cfg['unit']
        s.sig = s.q['signals']
        s.cell = None
        s.spec = None
        s.guards, s.regs, s.pulse, s.reg_t = {}, {}, {}, {}
        s.lit = set()  # outputs that stay on only while the unit works
        s.tau = 0.0
        s.run = None  # the way that several axes go together just now
        s.real = None  # the way along an edge, and the same way along the real edge
        s.re = None  # orders that come first after a stop
        s.re_new = True
        s.beam = None  # since when the head stands at this place with the beam on
        s.swing = None  # the axis that was on its way over its home switch when the unit stopped
        s.lifted = None
        s.marks = []
        s.peak = {}  # signal -> the most that it has shown since the order 'least'
        s.means, s.meant = {}, C.defaultdict(
            list
        )  # signal -> its readings since the order 'mean', and the means before
        s.base = {}  # axis -> what its glass scale showed at home, less the place of the motor
        s.wants = s.typed = None  # the size that a person has to type, and what was typed
        s.results = []
        s.began = 0.0
        s.rests = False  # the cutter waits between two sheets
        s.clock = {}  # (job, order) -> when a stator on the block began to cool
        s.nominal = None
        s.short = cfg.get('short', 1.0)  # tests: share of all waiting times
        r = journal.mem.get(name) or {}
        s.ended = r.get(
            'ended'
        )  # the last job that came to its end, and what it measured: the list may not have heard of it
        spec = r.get('spec')
        if spec and r.get('job'):
            s.fit(r['job'], spec, cfg)
        elif (s.ended or {}).get('spec'):  # it may stand away from home: the last list knows the way
            s.fit('the last job', s.ended['spec'], cfg)
        if cfg['cell'] == 'Axis':
            cfg = s.trays_new(r, cfg)
        super().__init__(name, cfg, bus, journal, learned)
        s.ring = r.get('ring')  # how much too large the probe has shown a ring of known size, and when
        s.deep = r.get('deep')  # the same of a step of known depth
        s.trim = r.get('trim') or {}  # output and wanted pull -> what the brake had to be told for it the last time
        s.chart = r.get('chart')  # how far the arm runs from straight, seen at a ground bar, and when
        s.faces = []  # what the ball has found at the part in the hand, see lie.py
        s.front = None  # after the pads: the direction, seen from the hand, that the end at the fixed pad looks to
        s.lay = r.get('lay')  # the long mill: what lay on its bed last. None: nobody knows, so it has to be cleaned
        s.seats = (
            r.get('seats') or {}
        )  # a mill: how far the blanks of the pallet lie beside their places, as the probe found them
        s.raised = r.get('raised')  # the long mill: mm of the second strips on its bed. None: nobody knows
        s.disc = r.get('disc')  # the mills: which cutter stands in which place of the disc. None: nobody knows
        s.tools = r.get('tools') or {}  # cutter -> mm that its holder was shorter than the table says, the last time
        s.worn = r.get('worn') or {}  # cutter -> which share of its life is gone
        s.asked = r.get('asked') or []  # cutters that a person was asked to replace and that nobody has measured since
        s.pad = r.get(
            'pad', 0.0
        )  # how far behind its drawn place the fixed pad puts the end of a part. The last part has shown it
        s.aside = 0.0  # mm that the cutter went beside its played way at most
        s.first = False  # a person knows that this is a first piece
        s.lows, s.sized = (
            [],
            {},
        )  # what the ball has found below in this grip, and all touches for a size of the inspection plan
        s.unseen = set()  # ways of the cutter along an edge that nobody has touched
        s.astray(r)
        s.j = Notes(journal, s)
        s.sure = all(not a.get('edge') for a in cfg['axes'].values())
        s.put_off = []  # axes that look for their home mark as soon as nothing holds them any more
        if spec and r.get('job'):
            s.job, s.k, s.trail = r['job'], r['step'], None
            s.cooked = [s.k, r.get('order', 0), None]
            s.tau, s.swing = r.get('tau', 0.0), r.get('swing')
            s.marks, s.results, s.base = r.get('marks', []), r.get('results', []), r.get('base', {})
            s.meant.update(r.get('meant', {}))
            s.faces, s.front, s.unseen = r.get('faces', []), r.get('front'), set(r.get('unseen', ()))
            s.lows, s.sized = r.get('lows', []), r.get('sized', {})
            s.acted = s.k
            s.hold = 'the program was started anew in the middle of this job'
            s.cut = True
            s.re = s.again_()
            # who heats begins from the front, as after any stop. And nobody knows how long the block had its stator already
            if cfg.get('heaters') or s.unit == 'cool':
                s.cooked, s.re = [-1, 0, None], None
            if s.check and s.lost():
                s.hold = 'nobody knows where the tool stood on its way: take the work out and bring the axes home'

    def astray(s, r):
        """The program or the whole computer went out in the middle of a move: the record knows the start and the end of it, and the axis stands somewhere between."""
        s.stray = {}  # axis -> what to say. Nobody can confirm its place, only its home mark helps
        s.fresh = set()  # small drives measure their own place
        if r.get('broken'):
            return  # the old program still saw where everything came to a stop
        for n in {*(r.get('to') or ()), r.get('swing')} & s.goal.keys():
            a = s.cfg['axes'][n]
            s.check.pop(n, None)
            if a['kind'] == 'small':
                s.fresh.add(n)
            elif a.get('turns') != 'free':  # what turns freely may stand anywhere
                s.stray[n] = s.check[n] = 'the program went out while it moved: nobody knows where it stands'

    def seen(s, n):
        if n in s.stray:
            return f'{s.stray[n]}. Bring it to its home mark in hand mode'
        return super().seen(n)

    def at_home(s, n):
        super().at_home(n)
        s.stray.pop(n, None)

    def before(s, n):
        """The axis that has to be home before this one may move in hand mode, or ''. The hook of the axis cell reaches through the shutter for its trays."""
        first = HOME_FIRST.get(n, '')
        out = first in s.cfg['axes'] and (first in s.stray or first in s.check or abs(s.goal[first]) > 1.0)
        return first if out else ''

    def jog(s, n, by, side=None):
        if first := s.before(n):
            return f"First bring {first.split('/')[1]} home: it may still reach through the shutter"
        return super().jog(n, by, side)

    def by_hand(s, on):
        why = super().by_hand(on)
        if on and not why:
            for n in [
                n for n in s.stray if s.cfg['axes'][n].get('feed')
            ]:  # a strip has no home mark: what was fed in is new now
                s.stray.pop(n), s.check.pop(n, None)
        return why

    def _go(s, to, sec):
        if s.job and s.job != R.BY_HAND:  # first the record, then the move, like the moves of the list
            s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), to=dict(to), out=[])
        super()._go(to, sec)

    def fit(s, job, spec, cfg=None):
        """Takes a job into the lists of the base class."""
        cfg = cfg or s.cfg
        s.spec, s.clock = spec, {}
        q = make(s.q, s.unit, spec)
        if s.short != 1.0:
            for L in q['recipe'].values():
                for r in L:
                    if r['do'] == 'wait':
                        r['value'] = round(r['value'] * s.short, 2)
        cfg['moves'] = {job: q['moves']}
        cfg['recipe'] = {job: q['recipe']}
        cfg['products'] = [job]
        s.end = q['end']
        L = spec['list']
        s.rooms = jobs.rooms(s.q, s.unit, spec)
        s.ways = ways_of(s.q, s.unit, L, s.rooms)
        s.last = None

    def give(s, job, spec):
        """A new job. '' or why not."""
        if s.job or s.state != 'READY' or s.hand or s.check:
            return 'not ready'
        if not spec.get('home') and (longbed.made(spec['list']) or 'pallets' in spec.get('par', {})):
            # the records know what lay on the bed last and what stands in the disc, the list of jobs does not
            spec = spec | dict(par=spec['par'] | dict(was=s.lay, raised=s.raised, disc=s.disc, worn=s.worn))
        old = s.spec
        try:
            s.fit(job, spec)
        except ValueError as e:  # a job that must not run: its sentence says why
            s.spec = old
            return str(e)
        if spec.get('home') or 'at' in spec:
            s.trail = None  # the job begins where the unit stands
        s.guards, s.regs, s.marks, s.results, s.peak = {}, {}, [], [], {}
        s.means, s.meant = {}, C.defaultdict(list)
        s.faces, s.front, s.first, s.unseen, s.lows, s.sized = [], None, False, set(), [], {}
        s.tau, s.run, s.re, s.lifted = 0.0, None, None, None
        s.nominal = s.wants = None
        return ''

    def keeps_(s):
        if not s.job or s.job == R.BY_HAND:
            return dict(spec=None, ended=s.ended, **s.known())
        return dict(
            spec=s.spec,
            ended=s.ended,
            order=s.cooked[1] if s.cooked[0] == s.k else 0,
            tau=round(s.run.now if s.run else s.tau, 4),
            marks=s.marks[-4:],
            results=s.results,
            swing=s.swing,
            **(dict(base=s.base) if s.base else {}),
            **(dict(meant=s.meant) if s.meant else {}),
            **(dict(faces=s.faces, front=s.front, unseen=sorted(s.unseen)) if s.faces else {}),
            **(dict(lows=s.lows) if s.lows else {}),
            **(dict(sized=s.sized) if s.sized else {}),
            **s.known(),
        )

    def known(s):
        """What the cell has learned and needs for the next part."""
        own = s.trays_known() if s.cell and s.cell.name == 'Axis' else {}
        return {
            k: v
            for k, v in dict(
                ring=s.ring,
                deep=s.deep,
                chart=s.chart,
                pad=s.pad,
                trim=s.trim,
                lay=s.lay,
                raised=s.raised,
                seats=s.seats,
                disc=s.disc,
                tools=s.tools,
                worn=s.worn,
                asked=s.asked,
            ).items()
            if v
        } | own

    def way(s, m):
        """The way of a move. A milling program goes as much lower as the setter found the cutter shorter, a last cut as much deeper as the person measured too much."""
        w = m['way']
        if 'follow' in w:
            if s.real is None or s.real[0] is not w:  # after a new start of the program: the faces are in the record
                s.real = w, w | dict(points=[list(s.follow(m, i).values()) for i in range(len(w['points']))])
            return way_of(s.real[1])
        return way_of(w, -s.marks[-1] if w.get('zero') and s.marks else 0.0, s.beside_(w))

    def beside_(s, w):
        """How far each blank of this way lies beside its place, in the directions of the axes: ((X, Y, Z), ...), or nothing for a way without blanks."""
        if 'whose' not in w:
            return ()
        L = s.seats.get('on') if s.seats.get('of') == w['found'] else None
        n = {q[0] for q in w['whose'] if q}
        if not L or any(str(i) not in L for i in n):
            return None
        return tuple(tuple(L.get(str(i), ())) for i in range(max(n) + 1))

    def planned(s, job, k):
        """Where the drawing has all axes after so many moves. A trip of the hand starts where the trip before it ended."""
        at = dict.fromkeys(s.goal, 0.0)
        at.update({n: z for n, z in ((s.spec or {}).get('at') or {}).items() if n in at})
        for q in s.cfg['moves'].get(job, ())[:k]:
            at.update(q['to'])
        return at

    def way_home(s):
        """The job that brings the unit home after a dropped one, only over ways that were played. None: a person has to do it in hand mode."""
        A = s.cfg['axes']
        if s.spec is None or not s.ways.names:
            return None
        at = {n: s.goal[n] for n in s.ways.names}
        go = []
        off = {'Lathe': 'Lathe/X', 'Mill': 'Mill/Z', 'LongMill': 'LongMill/Z'}.get(s.cell.name)
        L = s.cfg['moves'].get((s.trail or [''])[0]) or ()
        m = L[s.trail[1]] if s.trail and s.trail[1] < len(L) else {}
        room = m['way']['room'] if 'room' in m.get('way', ()) else None
        cut = [(*m['way']['room'], at | m['way'].get('leave', dict(zip(m['way']['names'], m['way']['points'][0]))))] if 'room' in m.get('way', ()) else []  # fmt: skip
        out = 0  # so many moves stay in the room of the cutter, which was played as a box and not as lines
        if 'out' in m.get('way', ()) and inside(at, cut):  # a turning tool: out of the bore or off the work, then back
            p = at
            for to in s.outs(m['way']):
                go += [p | to] if any(abs(p[n] - z) > 0.004 for n, z in to.items()) else []
                p = p | to
            out = len(go) if 'whole' in m['way'] else 0  # an angle head was never played at this bar
        else:  # out of the work first, then to the place where the played list came in
            for lo, hi, node in [*cut, *s.rooms]:
                if off and inside(at, [(lo, hi)]):
                    go = [p for p in ({**at, off: node[off]}, node) if any(abs(p[n] - at[n]) > 0.004 for n in p)]
                    break
            out = len(go) if room and cut else 0
        L = s.ways.route(go[-1] if go else s.ways.snap(at, s.slack), dict.fromkeys(at, 0.0))
        if L is None:
            return None
        turn = {n for n, a in A.items() if a.get('feed') or a.get('turns') == 'free'}
        table = {n: 360.0 * round(z / 360) for n, z in s.goal.items() if A[n].get('turns') == 'whole' and n not in at}  # it may turn anywhere, so it is in no way  # fmt: skip
        L = [*L, table] if any(abs(z - s.goal[n]) > 0.1 for n, z in table.items()) else L
        return dict(list=s.spec['list'], par=s.spec.get('par', {}), home=True, route=go + L, at={n: 0.0 if n in turn else z for n, z in s.goal.items()}, **(dict(room=[*room, out]) if out else {}))  # fmt: skip

    def outs(s, w):
        """How the tool leaves the work in the middle of this way. A thread cutter of an angle head goes to the middle of its hole first."""
        h = w.get('holes')
        if not h or h['way'] * (s.goal[h['axis']] - h['start']) < 0.01:
            return w['out']
        by = (s.seats.get('on') or {}).get(str(h['blank']), (0.0, 0.0, 0.0))
        X, _, Z = w['names']
        at = [(x + by[0], z + by[2]) for x, z in h['at']]
        x, z = min(at, key=lambda q: math.dist(q, (s.goal[X], s.goal[Z])))
        return [{X: x, Z: z}, *w['out']]

    @property
    def slack(s):
        return {n: s.cfg['axes'][n]['creep'] for n in s.ways.names}

    def lost(s):
        L = s.cfg['moves'].get(s.job) or ()
        return s.k < len(L) and ('way' in L[s.k] or 'lift' in L[s.k])

    # --- signals ---
    def sees(s, n):
        """What a signal shows now, in its own unit. None: no believable value, for example a broken wire."""
        q = s.sig[n]
        k, at = q['kind'], tuple(q['at'])
        if k == 'di':
            return bool(s.bus.read(at))
        if k == 'turns':
            v, p = bool(s.bus.read(at)), s.pulse.get(n)
            k = s.bus.reads(at) if hasattr(s.bus, 'reads') else None  # simulated signals are all fresh in every round
            if p is None or p[0] != v:
                p = s.pulse[n] = [v, s.t if p else -9.0, k]
            if s.t - p[1] < STILL:
                return True
            if k is not None and k - p[2] < READS:
                return True if p[1] >= 0 else None  # too few readings to say that it stands
            return False
        if k == 'current':
            v = s.bus.load(at[1])
            return None if v is None else v * q['full']
        if k == 'lag':
            return s.bus.lag(at[1])
        if k == 'spindle':
            return s.bus.speed(at)
        if k == 'scale':
            return s.bus.length(at)
        if k == 'heat':
            v = s.bus.temp(at)
            return v if -20 < v < 1300 else None  # a broken wire shows the highest value
        u, full = s.bus.level(at), q['full']
        if (
            q.get('range') == 'volt'
        ):  # mV, 0 to 5 V for the whole range. A broken wire shows 0, so the lowest good value has to be higher
            return u / 5000 * full if u < 5400 else None
        if (
            q.get('range') == 'button'
        ):  # a force button with its own amplifier: 0.5 V without a load, 4.5 V at its full range
            zero = getattr(s.bus, 'cal', {}).get('zero', {}).get(n, 500.0)  # each button has its own, 300 to 700 mV
            return (u - zero) / 4000 * full if 150 <= u <= 4900 else None
        if q.get('range') == 'place':  # mV, see PLACE. A broken wire shows 0, so it shows with the next move
            return u / PLACE * full if u < 1.1 * PLACE else None
        if q.get('range') == 'mA':
            return u / 1000  # mV at the resistor of 1 kohm
        if not WIRE[0] <= u <= WIRE[1]:
            return None
        return (u - 12000) / 8000 * full if q.get('low', 0) <= -0.2 * full else (u - 4000) / 16000 * full

    def good(s, r, v):
        return v is not None and (bool(v) == bool(r['want']) if 'want' in r else r['low'] <= v <= r['high'])

    def shown(s, n):
        v = s.sees(n)
        return 'no signal' if v is None else ('on' if v else 'off') if isinstance(v, bool) else f'{v:.3g}'

    def fail(s, r):
        """Stops with one sentence that says what to do."""
        v = s.sees(r['what']) if s.sig.get(r.get('what'), {'kind': 'do'})['kind'] not in ('do', 'dial') else 0
        wire = f"{r['what']} gives no signal: its wire is broken or its module is off. Somebody has to check it"
        if s.cell and r.get('what') == s.q.get('coil'):  # the coil is empty: the next one has another thickness
            s.cell.thread(None)
        s.latch = s.latch or (wire if v is None else f"{r['say']} ({r['what']})")
        return False

    def fault_now(s):
        f = super().fault_now()
        if f or s.state != 'RUN' or s.latch:
            return f
        s.felt_stop()
        if BEAM in s.lit:
            at = [
                s.bus.position(a['drives'][0]) / a['per_mm']
                for a in s.cfg['axes'].values()
                if a['unit'] == 'mm' and a['kind'] == 'servo'
            ]
            if s.beam is None or any(abs(x - y) > 0.05 for x, y in zip(at, s.beam[1])):
                s.beam = [s.t, at]
            if s.t - s.beam[0] > STANDS:
                s.latch = 'The laser is on but its head stands still. Look whether the axes of the cut are free, and whether the floor of the scrap drawer is damaged'
                return s.latch
        else:
            s.beam = None
        for n in s.peak:
            s.peak[n] = max(s.peak[n], abs(s.sees(n) or 0.0))
        for n, q in s.means.items():
            s.sample(n, q)
        for n, g in s.guards.items():
            if g['do'] == 'feel':
                if s.felt(n, g):
                    return s.latch
                continue
            v = s.sees(n)  # looks in any case: pulses are counted from the first moment on
            good = s.good(g, v) or v is None and s.sig[n]['kind'] == 'turns'
            if good or s.t < g['from']:
                g['bad'] = 0.0
                continue
            g['bad'] += s.dt
            if g['bad'] > g.get('allow', BLINK):
                s.fail(g)
                return s.latch
        return ''

    def stands(s, n):
        a = s.cfg['axes'][n]
        return s.bus.position(a['drives'][0]) / a['per_mm']

    def felt(s, n, g):
        """The ball on the way to a part. The star of the probe breaks when it is pushed too far, so the axis stops at once when it would come to that before the end of its way."""
        to = {a: z for a, z in s.moving.items() if s.cfg['axes'][a]['unit'] == 'mm'}
        if not to:
            return ''
        v, at = s.sees(n), {a: s.stands(a) for a in to}
        left = max(abs(z - at[a]) for a, z in to.items())
        gone = max(abs(at[a] - g['at'].get(a, at[a])) for a in to)
        if v is None or s.bus.silent(tuple(s.sig[n]['at'])) > SILENT:
            s.hangs(g, v)
        elif v < g['low']:
            g['free'] = True
        elif g['free'] and v + left > g['rest'] or not g['free'] and (gone > LEAVES or v > g['v0'] + g['low']):
            s.fail(g)
        if s.latch:
            [s.bus.halt(d, QUICK) for a in s.moving for d in s.cfg['axes'][a]['drives']]
        return s.latch

    # --- orders ---
    def order(s, r, new):
        if new:
            s.began = s.t
            s.nominal = None
            if r['do'] == 'prove' and s.sig.get(r.get('what'), {}).get('kind') == 'turns':
                s.pulse.pop(r['what'], None)
        done = getattr(s, '_' + r['do'])(r, new)
        if done and s.re is None:
            s.saved = s.cooked[1] + 1
        return done

    def _late(s, r):
        return s.t - s.began > r.get('most', 5.0)

    def _swept(s, r, new):
        """A person has cleaned the bed and changed trays and bin, and the switches show the new ones. From here on it is the bed of this metal."""
        s.lay = r['what']
        return True

    def _raised(s, r, new):
        """A person has put the second strips on the bed, or has taken them off."""
        s.raised = float(r['what'])
        return True

    def _filled(s, r, new):
        """A person has changed cutters in the disc."""
        s.disc = r['now']
        s.worn = {c: v for c, v in s.worn.items() if c not in r['new']}
        s.asked = sorted({*s.asked, *r['new']})
        return True

    def _wear(s, r, new):
        """The cutter has worked as long as this move took."""
        s.worn = s.worn | {r['what']: round(s.worn.get(r['what'], 0.0) + r['by'], 5)}
        return True

    def _length(s, r, new):
        """How much shorter this cutter is than the table says. Feels for the setter in coarse steps, goes back until it is free again, and comes once more: to the last place where nothing touched, and from there in fine ones."""
        n, way, z = r['axis'], r['way'], s.goal[r['axis']]
        z0 = s.planned(s.job, s.k)[n]
        if s.nominal is None and abs(z - z0) > 0.004:  # after a stop in the middle of it: begin where nothing touches
            s._go({n: z0}, 0.2)
            s.seek = True
            return False
        s.nominal = q = s.nominal or dict(step=COARSE, got=None, far=0.0)
        if q['got'] is None:
            v = s.sees(r['what'])
            if v is None:
                return s.fail(r)
            if v and q['step'] == COARSE:
                if not q['far']:
                    s.latch = f"Cutter {r['cutter']} is more than {r['short']:g} mm longer than the table says, or the setter sticks: look which cutter stands in this place of the disc ({r['what']})"
                    return False
                q.update(step=FINE, back=2)
                s._go({n: z - way * 2 * COARSE}, 0.2)
                s.seek = True
                return False
            back = q.pop('back', 0)
            if v and back:
                s.latch = f"The setter still shows a touch although the cutter went back: clean it ({r['what']})"
                return False
            if back == 2:
                q['back'] = 1
                s._go({n: z + way * COARSE}, 0.2)
                s.seek = True
                return False
            lo, hi = s.cfg['axes'][n]['limits']
            if v:
                q['got'] = round(way * (z - z0) - r['short'], 4)
                s.marks.append(q['got'])
            elif way * (z - z0) >= r['reach'] - 1e-6 or not lo <= z + way * q['step'] <= hi:
                return s.fail(r)
            else:
                q['far'] += 1
                s._go({n: z + way * q['step']}, 0.2 if q['step'] == COARSE else 0.1)
                s.seek = True
                return False
        if abs(z - z0) > 0.004:
            s._go({n: z0}, 0.2)
            s.seek = True
            return False
        return True

    def _meet(s, r, new):
        """The probe comes to a face in coarse steps. Between the last place where it was free and the first one where it was not, it looks at the middle again and again.
        Where the face is counts from its drawn place, and the last touch of a blank says how that lies. A blank that lies badly stops the cell before anything turns.
        """
        n, way, z = r['axis'], r['way'], s.goal[r['axis']]
        z0 = s.planned(s.job, s.k)[n]
        q = s.nominal = s.nominal or dict(free=None, met=None)
        if q['free'] is None:  # also after a stop in the middle of it: begin where nothing touches
            if abs(z - z0) > 0.004:
                return s._feels(n, z0)
            v = s.sees(r['what'])
            if v is None:
                return s.fail(r)
            if v:
                s.latch = f"The probe says that it is touched, and it stands free. Look at its stylus, at the light of the probe and at its receiver ({r['what']})"
                return False
            q['free'] = z
            return s._feels(n, z + way * COARSE)
        if q.get('got') is None:
            v = s.sees(r['what'])
            if v is None:
                return s.fail(r)
            q['met' if v else 'free'] = z
            if q['met'] is None:
                if way * (z - z0) >= r['short'] + r['reach'] - 1e-6:
                    where = f"Blank {r['blank'] + 1} ({r['program']})" if 'blank' in r else 'The setter'
                    s.latch = f"{where} is not where it should be, or the probe says nothing. Look at the blank, at the light of the probe, its battery and its receiver ({r['what']})"
                    return False
                return s._feels(n, z + way * min(COARSE, r['short'] + r['reach'] - way * (z - z0)))
            if abs(q['met'] - q['free']) > probing.FINE:
                return s._feels(n, (q['met'] + q['free']) / 2)
            q['got'] = round(way * (q['met'] - z0) - r['short'], 4)
            s._go({n: z0}, 0.15)
            s.seek = True
            return False
        if abs(z - z0) > 0.004:
            s._go({n: z0}, 0.15)
            s.seek = True
            return False
        return s._found(r, q['got'])

    def _feels(s, n, z):
        s._go({n: z}, 0.08)
        s.seek = True
        return False

    def _found(s, r, got):
        """What one touch says. blank: number on the pallet. The first one of a pallet makes an empty list."""
        P = s.q['values']['probe']
        if 'blank' not in r:  # at the setter, just after the setter itself has measured the probe
            if abs(s.marks[-1]) > P['long']:
                s.latch = f"The probe is {abs(s.marks[-1]):.2f} mm {'shorter' if s.marks[-1] > 0 else 'longer'} than its table says: set it in its holder again, at the setter ({r['what']})"
                return False
            if abs(got - s.marks[-1]) > P['agree']:
                s.latch = f"The setter and the probe do not agree about its length, they are {abs(got - s.marks[-1]):.2f} mm apart. Look whether the stylus sits tight ({r['what']})"
                return False
            s.seats = {}
            return True
        i = str(r['blank'])
        if r['side'] == 'top':
            got -= s.marks[-1]  # a shorter probe meets the same face lower
        old = s.seats if s.seats.get('of') == r['pallet'] else {}
        s.seats = dict(
            of=r['pallet'],
            on=old.get('on', {}),
            met=(old.get('met', {}) if old.get('nr') == i else {}) | {r['side']: got},
            nr=i,
        )
        if not r['last']:
            return True
        by, why = probing.lies(s.seats['met'], P)
        if why:
            s.latch = f"Blank {r['blank'] + 1} of {r['of']} ({r['program']}) {why}"
            return False
        back = s.q['values'].get('y_way', -1)  # in the mill cell the table brings the blanks, so Y runs the other way
        s.seats['on'] = s.seats['on'] | {i: [by[0], back * by[1], by[2]]}
        return True

    def _holder(s, r, new):
        """No two holders are set equally by hand. Another length than the last time means another holder in this place, or a new cutter in the old one: only a person knows which.
        And a new cutter that is exactly as long as the old one is probably the old one."""
        n, got, old = r['what'], s.marks[-1], s.tools.get(r['what'])
        if old is not None and n in s.asked and abs(got - old) <= 1.5 * FINE:
            if not s._ask(r | dict(say=f'Cutter {n} should be a new one, but it is exactly as long as the old one. Look at it. If it is new press Done. If not press Stop and drop this job'), new):  # fmt: skip
                return False
        elif old is not None and n not in s.asked and abs(got - old) > r['value']:
            more = f"{abs(got - old):.2f} mm {'shorter' if got > old else 'longer'}"
            if not s._ask(r | dict(say=f"{r['say']} It is {more} than the last time"), new):
                return False
        s.tools = s.tools | {n: got}
        s.asked = [c for c in s.asked if c != n]
        return True

    def _put(s, r, new):
        n = r['what']
        s.bus.write(tuple(s.sig[n]['at']), r['v'])
        (s.lit.add if r['v'] == 'on' else s.lit.discard)(n)
        s.pause = s.t + 0.1
        return True

    def _dial(s, r, new):
        q = s.sig[r['what']]
        if r['value'] > q.get('high', 9e9):  # the last gate before the output, whoever asked
            s.bus.dial(tuple(q['at']), output(q, 0.0))
            return s.fail(q | dict(what=r['what']))
        if q['kind'] == 'spindle':
            s.bus.spin(tuple(q['at']), r['value'])
        else:
            v = s.trim.get(
                f"{r['what']} {r['value']:g}", r['value']
            )  # what the brake needed the last time for this pull
            s.bus.dial(tuple(q['at']), output(q, v))
        (s.lit.add if r['value'] else s.lit.discard)(r['what'])
        return True

    def _prove(s, r, new):
        s.doing = f"waits for {r['what']}"
        ok = s.good(r, s.sees(r['what']))
        if s.sig[r['what']]['kind'] == 'turns' and not r['want'] and s.t - s.began < STILL + 0.1:
            return False  # it takes a moment to see that nothing turns
        return ok or s._late(r) and s.fail(r)

    def _within(s, r, new):
        s.doing = f"waits for {r['what']}"
        return s.good(r, s.sees(r['what'])) or s._late(r) and s.fail(r)

    def _guard(s, r, new):
        g = r.get('grace', 0.0)
        if s.sig.get(r['what'], {}).get('kind') == 'turns' and r.get('want') and not s.sees(r['what']):
            g = max(g, STILL)  # nobody has counted its pulses until now, the last one may be old
        s.guards[r['what']] = r | {'bad': 0.0, 'from': s.t + g}
        return True

    def _free(s, r, new):
        s.guards.pop(r['what'], None)
        s.regs.pop(r['what'], None)
        return True

    def _least(s, r, new):
        """A sensor that lives shows something while the axis moves. One that always says nothing would never say that something is wrong."""
        if r['begin']:
            s.peak[r['what']] = 0.0
            return True
        top = s.peak.pop(r['what'], None)
        return top is None or top >= r['low'] or s.fail(r)  # None: there was a stop on the way

    def _mean(s, r, new):
        """The mean of a signal while an axis runs with an even speed, see sample()."""
        if r['begin']:
            s.means[r['what']] = dict(r, seen=[], last=None, even=None)
        elif q := s.means.pop(r['what'], None):
            s.meant[r['what']].append(sum(q['seen']) / len(q['seen']) if len(q['seen']) >= MEANS else None)
        return True

    def sample(s, n, q):
        """A reading counts when the axis has had its speed for so long. After a stop on the way it has to get it again."""
        z = s.stands(q['axis'])
        if q['last'] and s.t > q['last'][0]:
            v = abs(z - q['last'][1]) / (s.t - q['last'][0])
            if abs(v - q['speed']) > EVEN * q['speed']:
                q['even'] = None
            elif q['even'] is None:
                q['even'] = s.t
        if not q['last'] or s.t > q['last'][0]:
            q['last'] = s.t, z
            if q['even'] is not None and s.t - q['even'] > q['settle'] and (v := s.sees(n)) is not None:
                q['seen'].append(v)

    def _rise(s, r, new):
        """By how much the last mean is higher than the one before."""
        L = s.meant.pop(r['what'], [])[-2:]
        if len(L) < 2 or None in L:
            s.latch = f"Nobody has read {r['what']} while the axis had its speed. Look whether it turns, then test this piece again"
            return False
        d = L[1] - L[0]
        ok = r['low'] <= d <= r['high']
        s.results.append(dict(what=f"{r['what']}, fast less slow", off=round(d, 3), ok=ok, why=r['say']))
        s.j.note(machine=s.name, job=s.job, step=s.k, check=f"{r['what']}, fast less slow", value=round(d, 3), ok=ok)
        return True

    def _feel(s, r, new):
        """From now on the probe is watched until the axis has arrived. rest: so far may the ball be pushed at the end of the way."""
        v = s.sees(r['what'])
        if v is None or s.bus.silent(tuple(s.sig[r['what']]['at'])) > SILENT:
            return s.hangs(r, v) if s._late(r) else False
        at = {n: s.stands(n) for n in s.goal}
        if v >= r['low']:
            plan, way = (
                s.planned(s.job, s.k),
                s.cfg['moves'][s.job][s.k]['to'],
            )  # the jaws may stand elsewhere, they hold a part
            if not r['held'] or v > r['high'] or any(abs(at[n] - plan[n]) > LEAVES for n in way):
                return s.fail(r)  # after a stop: the ball still touches, and the way would push it further
        s.guards[r['what']] = r | dict(bad=0.0, free=v < r['low'], v0=v, at=at)
        return True

    def hangs(s, r, v):
        if v is None:
            return s.fail(r)
        s.latch = f"{r['what']} gives no new reading while the part comes to the ball: its board hangs. Take its plug out and in again, then drop this job"
        return False

    def _angle(s, r, new):
        """The sensor on the wheel of the wrist against the motor that turns its worm."""
        q, v = s.sig[r['what']], s.sees(r['what'])
        if v is not None:
            seen = getattr(s.bus, 'cal', {}).get('angle', {}).get(r['what'])
            off = (v - turned(seen, s.stands(q['axis'])) + 180.0) % 360.0 - 180.0
            if abs(off) <= r['value']:
                return True
        if not s._late(r):
            return False
        if v is None:
            return s.fail(r)
        s.latch = f"{r['say']} ({r['what']} shows {off:+.1f} degrees)"
        return False

    def _scales(s, r, new):
        """At home, before the first way of a job: from here on each glass scale and its motor have to say the same."""
        for n, q in s.sig.items():
            if q['kind'] == 'scale' and q['axis'] in s.goal:
                v = s.sees(n)
                if v is None:
                    return s.fail(dict(what=n, say=q['say'])) if s._late(r) else False
                s.base[q['axis']] = round(v - s.stands(q['axis']), 5)
        return True

    def true(s, n):
        """Where an axis really stands: its glass scale knows it better than the screw behind its motor. None: the two do not agree."""
        name = next((k for k, q in s.sig.items() if q['kind'] == 'scale' and q['axis'] == n), None)
        if name is None:
            return s.goal[n]
        v, base = s.sees(name), s.base.get(n)
        if v is None:
            s.fail(dict(what=name, say=''))
            return None
        off = 9.0 if base is None else v - base - s.stands(n)
        if abs(off) > APART:
            s.latch = f"{s.sig[name]['say']} ({name}{'' if base is None else f' shows {off:+.2f} mm'})"
            return None
        return v - base

    def _keep(s, r, new):
        s.regs[r['what']] = r
        return True

    def _trim(s, r, new):
        s.regs[r['what']] = r | dict(seen=[], since=None)
        return True

    def trims(s, n, r):
        """Brings the pull of the wire to what it has to be: no two powder brakes are alike, and each gets weaker with the years. It looks only while the wire runs,
        and it takes the higher half of what it saw: while the needle turns back the brake stands and the leaf holds the wire with less.
        """
        v = s.sees(r['by'])
        if n not in s.lit or v is None or not s.sees(r['runs']):
            r.update(seen=[], since=None)
            return
        if r['since'] is None:
            r['since'] = s.t
        r['seen'].append(v)
        if s.t - r['since'] < TRIM[0]:
            return
        top = sorted(r['seen'])[len(r['seen']) // 2 :]
        key, want = f"{n} {r['want']:g}", r['want']
        v = s.trim.get(key, want) + 0.7 * (want - sum(top) / len(top))
        r.update(seen=[], since=None)
        if abs(v - want) > TRIM[1] * want + TRIM[2]:
            s.latch = s.latch or f"{r['say']} ({n}, {r['by']})"  # either of them may be the one that lies
            return
        s.trim[key] = v = round(max(v, s.sig[n]['line'][0][0]), 3)  # less than without current is not to be had
        s.bus.dial(tuple(s.sig[n]['at']), output(s.sig[n], v))

    def _wait(s, r=None, new=None):
        if r is None:  # the base class has a step of the same name
            return super()._wait()
        return s.t - s.began >= r['value'] * s.short

    def _ask(s, r, new):
        s.since = 0.0
        if s.at_wait != r['say']:
            s.at_wait, s.release = r['say'], False
            return False
        if s.release:
            s.release, s.at_wait = False, ''
            return True
        return False

    @property
    def number(s):
        """The order that waits for a size just now."""
        return s.wants if s.wants and s.at_wait == s.wants['say'] else None

    def _typed(s, r, new):
        """A person types what he has measured. What a cut left too much is taken off by the next one, or the size at the end is judged."""
        s.since = 0.0
        if s.number is not r:
            s.at_wait, s.release, s.wants, s.typed = r['say'], False, r, None
            return False
        if not s.release or s.typed is None:
            return False
        v, s.wants, s.at_wait, s.release = s.typed, None, '', False
        ok = not r['judge'] or r['low'] <= v <= r['high']
        if r['judge']:
            why = f"{r['what']} has {v:.3f} mm, good is {r['low']:.3f} to {r['high']:.3f}"
            s.results.append(dict(what=r['what'], off=round(v - r['value'], 4), ok=ok, why=why))
        else:
            s.marks.append(round((r['value'] - v) / 2, 4))
        s.j.note(machine=s.name, job=s.job, step=s.k, check=r['what'], value=v, ok=ok)
        return True

    def _coil(s, r, new):
        """The thickness of a new coil decides how many sheets a stack gets and where the press meets it, so nothing goes on without it."""
        s.since = 0.0
        c = s.cell
        if c is None:
            return True
        if c.coil is None:
            if s.number is not r:
                s.at_wait, s.release, s.wants, s.typed = r['say'], False, r, None
            if not s.release or s.typed is None:
                return False
            c.thread(s.typed)
            s.j.note(machine=s.name, job=s.job, step=s.k, check=r['what'], value=s.typed, ok=True)
        if s.wants is r:  # or another unit has asked for the same coil and got it
            s.wants, s.at_wait, s.release = None, '', False
        par = s.spec.get('par', {})
        old = par.get('sheet', [])
        if s.unit == 'cut' and 'high' in par and (not old or old[-1][1] != c.coil):
            n = sum(
                q['what'].endswith('sheet down on the stators') for q in s.cfg['moves'][s.job][: s.k]
            )  # so many lie in the stator, and the next one comes from the new coil
            s.fit(s.job, s.spec | dict(par=par | dict(sheet=[q for q in old if q[0] < n] + [[n, c.coil]])))
        return True

    def _count(s, r, new):
        p = s.spec['par']
        T = [t for _, t in jobs.rotor_sheets(s.q, p)] if r['what'].startswith('rotor') else jobs.sheets(s.q, p)
        foils = p['rotor_high'] - p['cups'] * p['cup_high'] if r['what'].startswith('rotor') and p.get('cups', 1) > 1 else 0.0  # fmt: skip
        s.results.append(dict(what=r['what'], off=0.0, ok=True, n=len(T), high=round(sum(T) + foils, 3)))
        return True

    def _person(s, r, new):
        return bool(r.get('wire')) and s.cell.wire == r['wire'] or s.cell.visited(s, r)

    def _opens(s, r, new):
        """Another motor has another wire, and a torn one has to be threaded again: the cutter opens before a person comes. An end that it still holds stays where it is."""
        if new:
            if r['wire'] and s.cell.wire == r['wire'] and s.good(r, s.sees(r['what'])):
                return True
            s.cell.holds(None)
            s._dial(dict(what=r['drive'], value=0.0), True)
        s.doing = f"waits for {r['what']}"
        return s.good(dict(low=-1.0, high=2.0), s.sees(r['what'])) or s._late(r) and s.fail(r)

    def _wire(s, r, new):
        s.cell.holds(r['wire'])
        return True

    def _pass(s, r, new):
        return s.cell.passed(s, r)

    def _stay(s, r, new):
        s.doing = r['what']
        return s.cell is None or s.cell.over

    def _hall(s, r, new):
        """After a stop the common fan and pump start first: they prove their sensors at rest, and a station would take that for a fault."""
        s.doing = f"waits for {r['what']}"
        m = s.cell and s.cell.m.get('hall')
        return not m or not m.job or s.cell.staying(m)

    def _touch(s, r, new):
        """Creeps on until the signal comes, keeps how far that was, and goes back to the played place."""
        z0 = s.planned(s.job, s.k)[r['axis']]
        if s.nominal is None:
            s.nominal = dict(got=None)
        q = s.nominal
        z = s.goal[r['axis']]
        if q['got'] is None:
            v = s.sees(r['what'])
            if v is None:
                return s.fail(r)
            hit = v if isinstance(v, bool) else v >= r['low']
            if hit and not isinstance(v, bool) and r.get('high') is not None and v > r['high']:
                s.latch = f"The part stands closer than it may: look how it lies ({r['what']})"
                return False
            if hit and s.sig[r['what']]['kind'] == 'ib':  # the mean of the board still holds readings of the last step
                q.setdefault('rest', s.t)
                if s.t - q['rest'] < RESTS or not s.bus.still(tuple(s.sig[r['what']]['at'])):
                    if s.t - q['rest'] > 4.0:
                        s.latch = f"The ball does not come to rest: wait until nothing shakes the cell and go on ({r['what']})"
                    return False
                at = s.true(r['axis'])
                if at is None:
                    return False
                q['got'] = r['way'] * (at - z0) - v - r.get('dent', 0.0)
                s.marks.append(round(q['got'], 5))
                if 'face' in r:
                    f = r['face'] | dict(got=round(q['got'] - r['way'] * s.stand('ball')['XY'.index(r['axis'][-1])], 4))
                    if (
                        s.front and not f['hole'] and lie.like(f['n'], s.front)
                    ):  # the pad does not stand where the last part has shown it
                        s.faces, s.pad = lie.carry(s.faces, s.front, f['got'] - s.pad), f['got']
                    s.faces = lie.add(s.faces, f)
                if 'below' in r:  # the same place again replaces what was found there before
                    s.lows = [q_ for q_ in s.lows if math.dist(q_[0], r['below']) > 0.05] + [[r['below'], round(q['got'], 4)]]  # fmt: skip
                if 'size' in r:
                    no, what, drawn = r['size']
                    L = s.sized.setdefault(no, [])
                    L[:] = [t for t in L if t[0] != s.k] + [[s.k, what, round(q['got'], 5), drawn, r.get('below')]]
                    if 'line' in r:  # the sides of this grip say how far beside its middle the ball goes through
                        L[-1].append(r['line'] | dict(beside=lie.lateral(s.faces, r['line'], s.stand('ball'))))
            elif hit:
                q['got'] = r['way'] * (z - z0) - (0.0 if isinstance(v, bool) or s.sig[r['what']]['kind'] == 'lag' else v)  # fmt: skip
                s.marks.append(round(q['got'], 4))
            elif r['way'] * (z - z0) >= r['reach'] - 1e-6:
                return s.fail(r)
            else:
                step = max(r['reach'] / 8, 0.05)
                q.pop('rest', None)
                s._go({r['axis']: z + r['way'] * min(step, r['reach'] - r['way'] * (z - z0))}, 0.2)
                s.seek = True
                return False
        if abs(z - z0) > 0.004:
            s._go({r['axis']: z0}, 0.2)
            s.seek = True
            return False
        return True

    def _squeeze(s, r, new):
        """Creeps on until the motor needs its current: the part is held. Stays there."""
        z0 = s.planned(s.job, s.k)[r['axis']]
        if new and not s.moving:
            a = s.cfg['axes'][r['axis']]
            at = round(s.bus.position(a['drives'][0]) / a['per_mm'], 3)
            if s.re or abs(at - s.goal[r['axis']]) > 0.1:
                s.goal[r['axis']] = (
                    at  # after a stop: from where the part holds the axis, not from where it wanted to go
                )
        z = s.goal[r['axis']]
        v = s.sees(r['what'])
        if v is None or r.get('high') is not None and v > r['high']:
            return s.fail(r)
        if v >= r['low']:
            return True
        if r['way'] * (z - z0) >= r['reach'] - 1e-6:
            return s.fail(r)
        # a small drive reports 'not there' when it lags by more than inpos: so it creeps up to its force in small steps
        step = 0.04 if s.sig[r['what']]['kind'] == 'lag' else max(r['reach'] / 10, 0.02)
        s._go({r['axis']: z + r['way'] * min(step, r['reach'] - r['way'] * (z - z0))}, 0.2)
        s.seek = True
        return False

    def _press(s, r, new):
        """Presses on springs that stand under load: slowly on until their switch comes, then a little further. Where that has to happen is counted from the height that the work has to have.
        So a missing sheet and something that lies in between are noticed, and the place of the switch is the measured height. give: how far the press itself bends until then, from the bench test.
        """
        n = r['axis']
        if new and not s.moving:
            a = s.cfg['axes'][n]
            at = round(s.bus.position(a['drives'][0]) / a['per_mm'], 3)
            if s.re or abs(at - s.goal[n]) > 0.1:
                s.goal[n] = at
        z, on = s.goal[n], s.sees(r['what'])
        give = getattr(s.bus, 'cal', {}).get('give', {}).get(r['what'], 0.0)
        far = r['way'] * (z - s.planned(s.job, s.k)[n]) - r['short'] - give
        if s.nominal is None:
            s.nominal = dict(got=None, back=on and s.re is None)
            if on and s.re is not None:
                return True  # after a stop: the screw and the brake have kept the springs down
        if s.nominal['back'] and on:
            # a stop has cut off the last tenths of this press, and nobody has written down where the switch came: up until it lets go, then down once more
            gone = r['way'] * (z - s.planned(s.job, s.k)[n])
            if gone < 0.01:
                return s.fail(dict(r, say=r['early']))  # it was on before the press began
            s._go({n: z - r['way'] * min(0.1, gone)}, 0.2)
            s.seek = True
            return False
        s.nominal['back'] = False
        q, due = s.nominal, r['travel'] - r['tall']
        if q['got'] is None and on:
            if far < due - r['wide'] - 1e-6:
                return s.fail(dict(r, say=r['early']))
            q['got'] = far
            high = round(r['high'] + r['travel'] - far, 3)
            s.j.note(machine=s.name, job=s.job, step=s.k, check=r['piece'] or r['what'], value=high, ok=True)
            if r['piece']:
                s.results.append(dict(what=r['piece'], off=round(high - r['high'], 3), ok=True, high=high))
        end = due + r['wide'] if q['got'] is None else q['got'] + r['more']
        if far < end - 1e-6:
            step = 0.03 if q['got'] is None else r['more']
            s._go({n: z + r['way'] * min(step, end - far)}, 0.2)
            s.seek = True
            return False
        return True if on else s.fail(r)

    # --- the gauge cell: where the part really lies. See lie.py ---
    def stand(s, tool):
        """How far ball or cone stands beside its drawn place, as X and Y count. The first piece has shown it."""
        return (getattr(s.bus, 'cal', {}).get('place') or {}).get(tool, (0.0, 0.0))

    def over(s, n, a, m, pair):
        """A cut that follows the real edge, at the very end of an axis. The carriages have 2 mm of air there, and the ways are free as far as the program corrects them."""
        return lie.SHIFT if 'cut' in m and n in ('Gauge/X', 'Gauge/Y') else super().over(n, a, m, pair)

    def found(s, to, m):
        """The cutter follows the edge that the ball has found, a driver goes to the hole that the camera has found."""
        if s.job != R.BY_HAND and ('kept' in m or 'hole' in m):
            return s.aimed(to, m)
        if s.job == R.BY_HAND or not ('cut' in m or 'low' in m):
            return to
        if 'cut' in m and not getattr(s.bus, 'cal', {}).get('place') and not s.first:
            s.first = True
            s.latch = 'Nobody has measured a first piece, so nobody knows how exactly cutter and ball stand. Go on only with a test block, then measure it: python cellbench.py Gauge first'
            return to
        try:
            if 'cuts' not in m:
                return to | s.follow(m)
            s.real = None  # the ball may have found more since then
            return to | dict(zip(m['way']['names'], s.way(m).points[-1]))
        except lie.Beside as e:
            s.latch = str(e)
            return to

    def follow(s, m, i=None):
        """Where the arm has to stand so that the cone meets the real edge. i: at this point of a way along it."""
        P, to, c, low = s.q['stand'], m['to'], m.get('cut'), m.get('low')
        plan = s.planned(s.job, s.k + 1)
        if i is not None:
            to = plan = dict(zip(m['way']['names'], m['way']['points'][i]))
            c = m['cuts'][i]
            low = low and c['h']
        out = {n: to[n] for n in ('Gauge/X', 'Gauge/Y', 'Gauge/Z') if n in to}
        if low:  # the ring does not touch the part, so the arm sets how deep the cone cuts
            out['Gauge/Z'] = round(plan['Gauge/Z'] + lie.under(s.lows, low, s.stand('high'), P['straight']), 4)
        if c:
            sure = bool(getattr(s.bus, 'cal', {}).get('place'))
            # the ring wears, and that only ever makes a chamfer wider: so a little less than drawn
            x, y = lie.aside(s.faces, c, P['apart'], P['straight'], sure, P['wide'] - P['aim'] if sure else 0.0)
            s.aside = max(s.aside, math.hypot(x, y))
            if lie.blind(s.faces, c, P['apart']):
                s.unseen.add(s.k)
            x, y = lie.turn(x, y, s.goal['Gauge/C'])
            cone = s.stand('cone')
            # the cone stands still, so the hand goes the other way. Y counts against y of the room
            out |= {'Gauge/X': round(to['Gauge/X'] - x + cone[0], 4), 'Gauge/Y': round(to['Gauge/Y'] + y + cone[1], 4)}
        return out

    def _held(s, r, new):
        """The pads have had the part, and the jaws have it again."""
        s.faces = lie.regrip(s.faces, r['a'], r['b'], s.q['stand']['turn'] if r['over'] else None, s.pad)
        s.front = [round(v, 3) + 0.0 for v in lie.turn(0.0, -1.0, -r['b'][2])]
        s.lows = []
        return True

    def _height(s, r, new):
        """This list cuts where the ring does not touch. The first piece has to say how high the cone stands over the ball."""
        if 'high' in (getattr(s.bus, 'cal', {}).get('place') or {}):
            return True
        s.latch = 'This part has edges that are cut without the ring, and nobody has measured how high the ring stands over the ball: drop this job, then python cellbench.py Gauge first'
        return False

    def _sizes(s, r, new):
        """What the ball has found besides the bores, for the record: how much wider and longer than drawn the part is, and how far the ball stands beside its place."""
        small = s.ring['by'] if s.ring else 0.0
        L = [(k, lie.size(s.faces, n)) for k, n in (('width', [1, 0]), ('length', [0, 1]))]
        L = [(k, v + small) for k, v in L if v is not None] + [('ball beside its place', v) for v in lie.ball(s.faces)[:1] if v is not None]  # fmt: skip
        L += [('ways along edges that nobody has touched', len(s.unseen))] if s.unseen else []
        for k, v in L:
            v = round(v, 4) + 0.0
            s.results.append(dict(what=k, off=v, ok=True))
            s.j.note(machine=s.name, job=s.job, step=s.k, check=k, value=v, ok=True)
        for q in s.judged():
            s.results.append(q)
            s.j.note(machine=s.name, job=s.job, step=s.k, check=q['what'], value=q['off'], ok=q['ok'], hand='hand' in q)
        return True

    def judged(s):
        """Every size of the inspection plan that the ball was sent to. Good and bad only count when the size is farther from its limit than the cell can be wrong. All others are for a person."""
        T, v, out = s.q['sizes'], s.q['values'], []
        own = [T[n] for n in s.spec.get('par', {}).get('sizes', '').split() if n in T]
        held = sorted(int(k) for k, L in s.cfg['recipe'][s.job].items() if any(r['do'] == 'held' for r in L))
        warm = [s.sees(n) for n in ('Part thermometer', 'Master thermometer')]
        for no in s.sized:
            q = T.get(no)
            if q is None or q not in own:
                continue  # a master, or another part with the same list has this size and this one has not
            what, L = f"{q['what'].split(':')[0]} ({no})", s.sized[no]
            low, high = q['size'] + q['low'], q['size'] + q['high']
            err = by = None
            if q['kind'] == 'bore':
                d, far, half = s.wide(L)
                d += L[0][3]
                by = 'nobody has measured the master plate'
                if far is None:
                    by = 'its list has not touched the sides of the part before, so nobody knows whether the ball went through the middle'
                elif s.ring and not s.ring.get('typed'):
                    by = 'nobody has typed what the certificate of the master plate says: python cellbench.py Gauge masters'
                elif (
                    s.ring and None not in warm
                ):  # what is known of the ring counts, so what changes slowly and what grows with the room falls out
                    d -= s.ring['by'] + q['size'] * (GROWS[s.metal] * (warm[0] - 20) - GROWS['steel'] * (warm[1] - 20))
                    by = 'it is too near to its limit for the cell'
                    err = v['guard'] * math.hypot(
                        q['sure'], v['drift_um'] / 1000 * (time.time() - s.ring['at']) / 60, 2 * far * HOLE_AT / half
                    )
            elif q['kind'] == 'depth':
                at = {k: [t[2] for t in L if t[1] == k] for k in ('floor', 'side')}
                d = L[0][3] + sum(at['floor']) / len(at['floor']) - sum(at['side']) / len(at['side'])
                by = 'nobody has measured the slot in the master plate today, or typed how deep it is: python cellbench.py Gauge masters'
                if s.deep and time.time() - s.deep['at'] < DAY and None not in warm:
                    d -= s.deep['by'] + q['size'] * (GROWS[s.metal] * (warm[0] - 20) - GROWS['steel'] * (warm[1] - 20))
                    by = 'it is too near to its limit for the cell'
                    # the step is the difference of two readings of a micrometer
                    err = v['guard'] * math.hypot(q['sure'], s.masters.get('micro', 0.0) * math.sqrt(2 / 3))
            else:  # both faces were touched, each in its own grip. Nobody knows which of them carries the rail
                # one good face of two is not enough to pass, and one bad face not enough to throw the part away
                G = C.defaultdict(list)
                for t in L:
                    G[sum(k <= t[0] for k in held)].append(t)
                D, by = s.flat(q, list(G.values()))
                d, least, low = max(D), min(D), -9.0
                if not by:
                    by = 'it is too near to its limit for the cell, or only one of its two faces is good'
                    err = v['guard'] * math.hypot(q['sure'], s.masters.get('bar', 0.0) / math.sqrt(12))
            least = d if q['kind'] != 'flat' else least
            r = dict(what=what, off=round(d - q['size'], 4), ok=True)
            if err is not None and low + err <= d <= high - err:
                pass
            elif err is not None and not low - err < least < high + err:
                good = f'at most {high:.3f}' if q['kind'] == 'flat' else f'{low:.3f} to {high:.3f}'
                r |= dict(ok=False, why=f"{what} has {d:.3f} mm, good is {good}. {q['wrong']}")
            else:
                r |= dict(hand=True, why=f'measure by hand: {what}, the cell finds {d:.3f} mm. {by[0].upper()}{by[1:]}')
            out.append(r)
        return out

    def wide(s, L):
        """(how much wider than drawn a bore is, how far beside its middle the ball went through at most, half of its way) from all touches. The ball goes along a line: beside the middle it finds a chord."""
        A = [t[5] for t in L]
        if any(a['beside'] is None for a in A):
            return 2 * sum(t[2] for t in L) / len(L), None, A[0]['half']
        d = sum(2 * t[2] + lie.chord(a['half'] + t[2], a['beside']) for t, a in zip(L, A)) / len(L)
        return d, max(abs(a['beside']) for a in A), A[0]['half']

    def flat(s, q, faces):
        """How far each of the touched faces lies from flat, without what the arm adds to it, and why a person has to look at it all the same."""
        by, D = '', []
        if q['size'] or q['low']:
            by = 'the ball finds how flat a face is, and not where it lies'
        elif len(faces) < 2 or any(len({tuple(t[4]) for t in F}) < 5 for F in faces):
            by = 'its list does not touch both faces at five places or more'
        elif not s.chart:
            by = 'nobody has measured with the ground bar how straight the arm runs'
        elif not s.masters:
            by = 'nobody has typed how flat the ground bar is: python cellbench.py Gauge masters'
        elif time.time() - s.chart['at'] > MONTH:
            by = 'the job ground bar was done more than five weeks ago'
        for F in faces:
            P = []
            for k, _, got, _, h, *_ in F:
                off = lie.read(*s.along(k)) if s.chart else 0.0
                if off is None:
                    by, off = by or 'the ground bar has not shown the arm where it was touched', 0.0
                P.append((h, got - off))
            D.append(lie.plane(P))
        return D, by

    def along(s, k):
        """The chart that counts at the touch before step k, and where on it the arm stood."""
        at = s.planned(s.job, k)
        n, m = 'YX' if abs(math.sin(math.radians(at['Gauge/C']))) < 0.5 else 'XY'
        L, aside = s.chart[n]
        return L if abs(at[f'Gauge/{m}'] - aside) <= CROSS else [[9e9, 0.0]] * 2, at[f'Gauge/{n}']

    @property
    def masters(s):
        """What a person has typed about the masters: rings (mm by nominal size), step (mm), bar (mm from flat)."""
        return getattr(s.bus, 'cal', {}).get('masters') or {}

    @property
    def metal(s):
        return 'steel' if (s.spec or {}).get('par', {}).get('metal') == 'steel' else 'alu'

    def _measure(s, r, new):
        """The last two touches of a bore. Both go the same amount too far when the bore is too large."""
        if len(s.marks) >= 2:
            d, more = s.marks[-1] + s.marks[-2], {}
            if 'line' in r:
                d += lie.chord(r['line']['half'] + d / 2, lie.lateral(s.faces, r['line'], s.stand('ball')) or 0.0)
            if s.ring:  # only the difference to the ring counts, so what changes slowly falls out
                d -= s.ring['by']
                more = dict(ring=s.ring['by'], minutes=round((time.time() - s.ring['at']) / 60))
            d = round(d, 4)
            s.results.append(dict(what=r['what'], off=d, ok=abs(d) <= r['value'], **more))
            s.j.note(machine=s.name, job=s.job, step=s.k, check=r['what'], value=d, ok=abs(d) <= r['value'], **more)
        return True

    def _ring(s, r, new):
        """The same with a ring of known size: what the probe shows too much. The mean of all rings of the plate, the first one begins anew."""
        T = s.sized[f"ring {r['ring']}"]
        if all(abs(lie.dot(t[5]['n'], T[0][5]['n'])) > 0.5 for t in T):
            return True  # only the touches across to these say how far beside the middle they went
        for t in T:
            t[5]['beside'] = lie.lateral(s.faces, t[5], s.stand('ball'))
        true = s.masters.get('rings', {}).get(r['ring'])
        d = s.wide(T)[0] - (true - float(r['ring']) if true else 0.0)
        L = [q['off'] for q in s.results if q['what'] == r['what']] + [round(d, 4)]
        ok, why = abs(d) <= r['value'], {}
        if not ok:
            why = dict(why=f"the bore of {r['ring']} mm in the master plate looks {d:+.3f} mm too large: is it this plate, and is the ball tight?")  # fmt: skip
        elif max(L) - min(L) > ALIKE:
            ok = False
            why = dict(why=f'the bores of the master plate do not agree, by {max(L) - min(L):.3f} mm: wipe them and the ball, and compare what was typed with its certificate')  # fmt: skip
        s.results.append(dict(what=r['what'], off=round(d, 4), ok=ok, **why))
        s.j.note(machine=s.name, job=s.job, step=s.k, check=r['what'], value=round(d, 4), ok=ok)
        if not ok:
            s.ring = None
        elif s.ring is not None or len(L) == 1:  # one bad ring spoils the whole plate
            s.ring = dict(by=round(sum(L) / len(L), 5), at=round(time.time()), **(dict(typed=True) if true else {}))
        return True

    def _step(s, r, new):
        """The step in the plate of the masters: what the cell finds too much of a depth."""
        at = {k: [t[2] for t in s.sized.get('master', ()) if t[1] == k] for k in ('floor', 'side')}
        deep, true = s.q['stand']['step'], s.masters.get('step')
        d = sum(at['floor']) / len(at['floor']) - sum(at['side']) / len(at['side']) + deep - (true or deep)
        ok = abs(d) <= r['value']
        why = {} if ok else dict(why=f'the slot in the plate looks {d:+.3f} mm deeper than it was typed: wipe it, and measure it again with the micrometer')  # fmt: skip
        s.results.append(dict(what=r['what'], off=round(d, 4), ok=ok, **why))
        s.j.note(machine=s.name, job=s.job, step=s.k, check=r['what'], value=round(d, 4), ok=ok)
        s.deep = dict(by=round(d, 5), at=round(time.time())) if ok and true else None
        return True

    def _chart(s, r, new):
        """How far the arm runs from straight, along it and along the cell. The ground bar counts as straight."""
        out = dict(at=round(time.time()))
        for n, m, turned in (('Y', 'X', False), ('X', 'Y', True)):
            P, line = C.defaultdict(list), []
            for k, _, got, *_ in s.sized.get('master', ()):
                at = s.planned(s.job, k)
                if (abs(at['Gauge/C']) > 45) == turned:
                    P[at[f'Gauge/{n}']].append(got)
                    line.append(at[f'Gauge/{m}'])
            # the bar may lie a few degrees askew in the jaws, so its touches lie to both sides of the line that counts
            aside = (min(line) + max(line)) / 2
            moved = max((max(g) - min(g) for g in P.values()), default=9.0)
            if moved > STAYS:
                s.latch = f'The ground bar has moved in the jaws by {moved:.3f} mm while it was measured: wipe the bar and the jaws, then drop this job and begin again'  # fmt: skip
                return False
            out[n] = [lie.chart([(z, g) for z, L in P.items() for g in L]), aside]
            far = max(z for _, z in out[n][0]) - min(z for _, z in out[n][0])
            ok = far <= r['value']
            why = {} if ok else dict(why=f"the arm runs {far:.3f} mm from straight along {n}: wipe the bar and measure again. If it stays so, look at its rails and their screws")  # fmt: skip
            s.results.append(dict(what=f"{r['what']} along {n}", off=round(far, 4), ok=ok, **why))
            s.j.note(machine=s.name, job=s.job, step=s.k, check=f"{r['what']} along {n}", value=round(far, 4), ok=ok)
            if not ok:
                out = None
                break
        s.chart = out
        return True

    def _same(s, r, new):
        """The last two touches found the same place: the cutter is as long as before its work."""
        d = abs(s.marks[-1] - s.marks[-2]) if len(s.marks) > 1 else 0.0
        if d <= r['value']:
            return True
        s.latch = f"{r['say']} ({d:.2f} mm shorter)"
        return False

    def _verdict(s, r, new):
        v = s.sees(r['what'])
        if v is None:
            return s.fail(r)
        ok = r['low'] <= v <= r['high'] if 'low' in r else v <= r['value']
        s.results.append(dict(what=r['what'], off=round(v, 4), ok=ok, why=r['say']))
        s.j.note(machine=s.name, job=s.job, step=s.k, check=r['what'], value=v, ok=ok)
        return True

    def _lift(s, r, new):
        """The tool leaves the work before anything turns, and comes back when it turns."""
        n, z = r['axis'], r['to']
        if abs(s.goal[n] - z) < 0.004:
            return True
        s._go({n: z}, LIFT_S)
        s.seek = True
        return False

    def _join(s, r, new):
        """Back to the exact place on the way at which it was left."""
        to = {n: z for n, z in r['to'].items() if abs(z - s.goal[n]) > 0.004}
        if not to:
            return True
        A = s.cfg['axes']
        far = {n: abs(z - s.goal[n]) for n, z in to.items()}
        sec = [max(1.875 * d / (PACE * A[n]['v']), math.sqrt(5.7735 * d / (PACE * A[n]['a']))) for n, d in far.items()]
        s._go(to, max(LIFT_S, *sec))
        s.seek = True
        return False

    # --- after a stop ---
    def standing_orders(s):
        """What was switched on, turned and watched at this place of the list."""
        on, dial, guard, regs = {}, {}, {}, {}
        s.pressed = {}  # signal -> the order that pressed until it came
        Q = s.cfg['recipe'].get(s.job, {})
        for k in range(s.k + 1):
            L = Q.get(str(k), ())
            for r in L[: s.cooked[1]] if k == s.k and s.cooked[0] == s.k else () if k == s.k else L:
                if r['do'] == 'put':
                    on[r['what']] = r['v']
                elif r['do'] == 'dial':
                    dial[r['what']] = r['value']
                elif r['do'] in ('guard', 'feel'):
                    guard[r['what']] = r
                    if r.get('want') == 0:
                        # the pin is up again, and another tool may hang on the same axis now
                        s.pressed.pop(r['what'], None)
                elif r['do'] in ('squeeze', 'press'):
                    s.pressed[r['what']] = r
                elif r['do'] == 'free':
                    guard.pop(r['what'], None)
                    regs.pop(r['what'], None)
                    s.pressed.pop(r['what'], None)
                elif r['do'] in ('keep', 'trim'):
                    regs[r['what']] = r
        return on, {n: v for n, v in dial.items() if v}, guard, regs

    def again_(s):
        """The orders that bring back everything before the job goes on: conditions first, then the tool off the work, then what turns, then back."""
        on, dial, guard, regs = s.standing_orders()
        own = {p for n in [*dial, *(n for n, v in on.items() if v == 'on')] for p in [n, *s.sig[n].get('proof', ())]}
        late = lambda r: dict(r, do='prove' if 'want' in r else 'within', most=20.0)
        # pull and pulses of the wire show something only while the needle runs, and only with the brake on. So they are watched again, but nobody waits for them at rest
        runs = {n for r in regs.values() if r['do'] == 'trim' for n in (r['by'], r['runs'])}
        moves = lambda n, g: 'grace' in g or n in runs
        press = lambda n: [s.pressed[n]] if n in s.pressed else []  # without power the force went away
        hall = [dict(do='hall', what='air, suction and heat')] if s.unit != 'hall' and 'hall' in s.q['units'] else []
        first = [
            *hall,
            *regs.values(),
            *(q for n, g in guard.items() if n not in own and not moves(n, g) for q in (*press(n), late(g), g)),
        ]
        enable = {s.sig[n].get('enable') for n in dial}
        put = [dict(do='put', what=n, v='on') for n, v in on.items() if v == 'on' and n not in enable]
        turn = [o for n, v in dial.items() for o in [dict(do='dial', what=n, value=v), *([dict(do='put', what=s.sig[n]['enable'], v='on')] if 'enable' in s.sig[n] else [])]]  # fmt: skip
        proof = [q for n, g in guard.items() if n in own for q in (late(g), g)]
        watch = [
            g for n, g in guard.items() if n not in own and moves(n, g)
        ]  # they show something only while the axis moves
        slow = [p for p in proof if s.sig[p['what']]['kind'] == 'spindle']
        for p in slow:  # not only fast enough to be allowed: at its speed
            if p['do'] == 'within':
                lo, hi = sorted(k * dial.get(p['what'], 0) for k in (0.96, 1.04))
                p.update(low=lo, high=hi)
        L = s.cfg['moves'].get(s.job) or []
        m = L[s.k] if s.k < len(L) else {}
        off, back = [], []
        if 'spin' in m.get('way', ()) or 'whole' in m.get(
            'way', ()
        ):  # nobody starts a bar with the tool in it: out of the work, and the whole way once more. The drill of an angle head leaves its hole along itself
            start = dict(zip(m['way']['names'], m['way']['points'][0]))
            s.tau = 0.0
            if any(abs(s.goal[n] - z) > 0.004 for n, z in start.items()):
                off = [dict(do='join', what='', to=p) for p in s.outs(m['way'])]
            return [*first, *off, *put, *turn, *proof, *watch] or None
        inside = s.tau > 0 or any(abs(s.goal[n] - s.planned(s.job, s.k)[n]) > 0.004 for n in m.get('to', ()))
        if m.get('lift') and dial and inside:
            n, by = m['lift']
            z = s.goal[n] + by if 'way' in m else by
            lo, hi = s.cfg['axes'][n]['limits']
            off = [dict(do='lift', what='', axis=n, to=min(max(z, lo), hi))]
        if m.get('way') and s.tau > 0:
            w = s.way(m)
            back = [dict(do='join', what='', to=dict(zip(w.names, w.place(s.tau))))]
        elif off:
            back = [dict(do='lift', what='', axis=off[0]['axis'], to=s.goal[off[0]['axis']])]
        Q = s.cfg['recipe'].get(s.job, {}).get(str(s.k), ()) if s.cooked[0] == s.k else ()
        if means := [r for r in Q[: s.cooked[1]] if r['do'] == 'mean' and r['begin']]:
            # what is left of the turn may be too short to read anything: back to where it began, and the whole turn once more
            start = s.planned(s.job, s.k)
            back = [dict(do='join', what='', to={r['axis']: start[r['axis']] for r in means}), *means]
        return [*first, *off, *put, *turn, *proof, *back, *watch] or None

    def _cook(s):
        if s.re is not None:
            while s.re:
                new, s.re_new = s.re_new, False
                s.since = 0.0
                if not s.order(s.re[0], new):
                    return True
                s.re.pop(0)
                s.re_new = True
                if s.moving:
                    return True
            s.re = None
        if s.unit == 'cut' and s.cell and s.between():
            s.since, s.doing = 0.0, 'waits between two sheets until the person has gone'
            return True
        n = s.cooked[1]
        i = n if s.cooked[0] == s.k else 0
        if s.unit == 'cool' and i < len(s.cfg['recipe'].get(s.job, {}).get(str(s.k), ())):
            # a stator on the block cools on while a door is open: its clock does not begin anew after a stop
            s.cooked = [s.k, i, s.clock.setdefault((s.job, i), s.t)]
        busy = super()._cook()
        if s.cooked[1] != n and s.job:
            s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), out=[])
        return busy

    def between(s):
        """The cutter of the motor cell works 40 minutes on one stack. A person whom only the cutter keeps away comes in between two sheets: then the beam is off and no sheet hangs on the magnet."""
        L = s.cfg['moves'].get(s.job, ())
        here = s.k < len(L) and L[s.k]['what'].split(': ')[-1] == 'head over the strip'
        s.rests = bool(here and not s.moving and (s.cell.visit or s.cell.wanted and s.cell.quiet(s) and s.cell.calls()))
        return s.rests

    def _quiet(s):
        """Any stop: everything that turns, cuts or blows goes off. What holds a part stays."""
        for n in list(s.lit):
            q = s.sig[n]
            if q.get('stop') == 'off':
                if q['kind'] in ('dial', 'spindle'):
                    s._dial(dict(what=n, value=0.0), True)
                else:
                    s.bus.write(tuple(q['at']), 'off')
                    s.lit.discard(n)
        s.regs, s.guards = {}, {}

    def _reference(s):
        n = s.refs[0]
        if not s.phase and s.hooked(n):
            s.put_off.append(s.refs.pop(0))
            return
        a = s.cfg['axes'][n]
        d = a['drives'][0]
        if s.phase and s.bus.standstill(d) and abs(s.bus.position(d) / a['per_mm'] - s.moving.get(n, 0.0)) > 0.3:
            return  # the power went away on this piece: it stands, but not where it was sent. The stop follows in the next round
        if n == 'Axis/Shutter' and not s.phase and s.cell.lift and not s.cell.lift.swings(s):
            s.since, s.doing = 0.0, 'waits until the lift stands: the shutter looks for its home mark'
            return
        super()._reference()

    def _run(s, seq):
        if s.refs is None:
            s.put_off = []
        elif s.put_off and not s.refs and not s.moving and not s.hooked(s.put_off[0]):
            s.refs, s.put_off, s.phase = s.put_off, [], 0
        if s.swing and not s.refs and s.job != R.BY_HAND:
            A = s.cfg['axes']
            # it stands beside its home by the swing at most, and swings again now
            s.refs = [n for n, a in A.items() if 'edge' in a and (n == s.swing or abs(s.goal[n]) < 0.1 and any(s.bus.unsure(d) for d in a['drives']))]  # fmt: skip
            s.phase = 0
        super()._run(seq)

    # --- moves ---
    def veto(s, to):
        if s.job == R.BY_HAND:
            return ''
        L = s.cfg['moves'][s.job]
        plan = s.planned(s.job, s.k)
        for q in L[: s.k]:
            plan.update({n: q.get('drawn', {}).get(n, z) for n, z in q['to'].items()})
        A = s.cfg['axes']
        a = {n: plan[n] if abs(plan[n] - s.goal[n]) <= A[n]['creep'] + 0.05 else s.goal[n] for n in s.ways.names}
        m = L[s.k]
        if 'kept' in m:
            return ''  # it stands and stays there
        if 'cut' in m or 'hole' in m:  # its ways were looked at with room for what found() adds
            to = m['to']
        b = a | {n: z for n, z in to.items() if n in a}
        if s.k == 0 and (s.spec or {}).get('route'):
            a = s.ways.snap(a, s.slack)
            b = a | {n: z for n, z in to.items() if n in a}
        if 'cuts' in m:
            P = [a | dict(zip(m['way']['names'], p)) for p in m['way']['points']]
            on = Ways(list(a), [(tuple(p.values()), tuple(q.values())) for p, q in zip(P, P[1:])])
            tight = dict.fromkeys(a, TIGHT)
            if on.snap(a, dict.fromkeys(a, lie.SHIFT + 0.4)) is None or not all(s.ways.free(p, q, tight) for p, q in zip(P, P[1:])):  # fmt: skip
                return f"{m['what']}: this way was never played on the computer, the job must not run"
        elif 'way' in m:
            if s.beside_(m['way']) is None:
                return (
                    f"{m['what']}: nobody has found the blanks of {m['way']['found']}, the probe has to do that first"
                )
            box = [m['way']['room']] if 'room' in m['way'] else s.rooms
            if not box or not all(
                inside(p, box) for p in (a, b, *(dict(zip(s.way(m).names, p)) for p in s.way(m).points))
            ):
                return 'this way leaves the room that was played on the computer: the job must not run'
        elif s.k < (s.spec or {}).get('room', (0, 0, 0))[2] and all(inside(p, [s.spec['room']]) for p in (a, b)):
            pass  # out of the work: up first, then over the blanks to where the cutter came in
        elif not s.ways.free(a, b, dict.fromkeys(a, TIGHT)) and not s.beside(plan, a, b):
            return f"{m['what']}: this way was never played on the computer, the job must not run"
        return s.cell.clear(s, m) if s.cell else ''

    def beside(s, plan, a, b):
        """After a stop on the way. Each axis runs out on its own ramp, so the unit may stand a little beside its line. From there to the end it only comes nearer to the line."""
        p = {n: plan[n] for n in a}
        far = sum((b[n] - p[n]) ** 2 for n in a)
        if not far:
            return False
        u = min(max(sum((a[n] - p[n]) * (b[n] - p[n]) for n in a) / far, 0.0), 1.0)
        off = max(abs(p[n] + u * (b[n] - p[n]) - a[n]) - s.slack[n] for n in a)
        return off <= BESIDE and s.ways.free(p, b, dict.fromkeys(a, TIGHT))

    def send(s, to, m):
        s.run = None
        if s.job != R.BY_HAND and 'way' in m:
            w = s.way(m)
            w.begin(s.tau)
            s.run = w
            if 'spin' in m['way']:  # its angle does not matter: it counts from zero for each way
                n = m['way']['spin'][0]
                [s.bus.correct(d, s.goal[n] * s.cfg['axes'][n]['per_mm']) for d in s.cfg['axes'][n]['drives']]
                s.goal[n] = 0.0
                s.moving = s.moving | {n: w.turned(w.seconds)}
            s.limit = 1.5 * (w.seconds - w.now) + 10.0
            for i, n in enumerate(w.names):
                a = s.cfg['axes'][n]
                [s.bus.follow(d, w, i, a['per_mm']) for d in a['drives']]
        elif s.job != R.BY_HAND and 'feed' in m and m.get('long'):
            plan = s.planned(s.job, s.k)
            n = max(m['to'], key=lambda n: abs(m['to'][n] - plan[n]))
            left = abs(to[n] - s.goal[n]) / max(abs(m['to'][n] - plan[n]), 1e-9)
            sec, ramp = track.even_time(m['long'] * min(left, 1.0), m['feed'], m.get('ramp', 400.0))
            sec = max(sec, m['seconds'] * min(left, 1.0), 0.05)
            s.limit = 1.5 * sec + 5.0
            for n, z in to.items():
                a = s.cfg['axes'][n]
                [s.bus.move(d, z * a['per_mm'], sec, abs(z - s.goal[n]) * a['per_mm'], ramp) for d in a['drives']]
        else:
            super().send(to, m)

    def _turned(s):
        if s.spec and 'rows' in s.spec:
            for n, a in s.cfg['axes'].items():  # part of a list: only what turns freely starts anew
                by = 0.0 if 'turns' not in a else s.goal[n] if a['turns'] == 'free' else 360.0 * round(s.goal[n] / 360)
                if abs(by) > 0.004:
                    [s.bus.correct(d, by * a['per_mm']) for d in a['drives']]
                    s.goal[n] = round(s.goal[n] - by, 3)
        else:
            super()._turned()

    # --- the round ---
    def tick(s, safe, dt=R.TICK):
        if s.sig and 'Cell may run' in s.sig:
            safe = safe and s.sees('Cell may run') and s.sees('Power is on')
        was, job, k, on = s.state, s.job, s.k, bool(s.moving)
        if s.cell:
            s.cell.before(s, safe)
        refs = list(s.refs or ()) if was == 'RUN' else []
        if refs and s.swing != refs[0]:
            s.swing = refs[0]  # goes into the record, before it swings far
            s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), out=[])
        for n in s.fresh if s.state != 'READY' else ():
            s.goal[n] = round(s.bus.position(s.cfg['axes'][n]['drives'][0]) / s.cfg['axes'][n]['per_mm'], 3)
        if s.state == 'READY':
            s.fresh = set()
        super().tick(safe, dt)
        if was == s.state == 'RUN' and not s.refs and s.swing:
            s.swing = None
            if s.job:
                s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), **(dict(to=dict(s.moving)) if s.moving else {}), out=[])  # fmt: skip
        if s.state == 'RUN' and s.k != k:
            s.tau, s.run = 0.0, None
        if s.curve is not None and s.state == 'RUN' and s.moving:  # the ball runs along a rail
            s.curve.append((s.stands('Axis/Y'), s.sees('Probe body') or 0.0))
        if s.state != 'RUN':
            s.trap, s.curve = None, None
            if not s.moving and getattr(s, 'spare', None):
                s.unplug()  # without a job nobody drives the motor in a tray
        if s.run and not s.moving:
            s.tau = s.run.now if s.run.now < s.run.seconds else 0.0
        if was == 'RUN' and s.state != 'RUN':
            s._quiet()
            s.stopped = True
            s.peak = {}  # what is left of the way may be too short to feel anything
        if s.state not in ('RUN', 'READY') and s.job and s.job != R.BY_HAND and not s.moving:
            if s.run:
                s.tau, s.run = s.run.now, None
                s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), broken=True)
            s.re, s.re_new = 'soon', True
        if s.re == 'soon' and s.state == 'READY':
            s.re = s.again_()
        if s.cell:
            s.cell.after(s, was)
        if job and not s.job and job != R.BY_HAND and s.state == 'READY':
            s._quiet()
            s.guards = {}
            s.ended = dict(
                nr=(s.spec or {}).get('nr'), chunk=(s.spec or {}).get('chunk'), results=s.results, spec=s.spec
            )
            s.j.put(machine=s.name, job=None, step=0, at=dict(s.goal))
        for n, r in s.regs.items() if s.state == 'RUN' else ():
            if r['do'] == 'trim':
                s.trims(n, r)
                continue
            v = s.sees(r['by'])
            low, high = (r['low'], r['high']) if r.get('low') is not None else (0.5, 0.5)
            v = float(v) if v is not None else high + 1
            if v < low and n not in s.lit or v > high and n in s.lit:
                if s.sig[n]['kind'] == 'spindle':
                    s._dial(dict(what=n, value=0.6 * s.sig[n]['full'] if v < low else 0.0), True)
                else:
                    s._put(dict(what=n, v='on' if v < low else 'off'), True)
                s.reg_t[n] = s.t
            for p in s.sig[n].get('proof') or ([n] if s.sig[n]['kind'] == 'spindle' else []):
                q = s.sig[p]
                v = s.sees(p)  # looks also before it counts, so that no old pulse is taken for a missing one
                if v is None and q['kind'] == 'turns':
                    continue
                late = n in s.lit and s.t - s.reg_t.get(n, s.t) > q.get('most_s', 8.0)
                if late and (v or 0) < (0.3 * q['full'] if q['kind'] == 'spindle' else 1):
                    s.latch = s.latch or f"{q['say']} ({p})"

    def bent(s):
        """A mill that stops while X and the disc bring a holder out of its clip or into it may have pushed it against one arm of this clip."""
        L = s.cfg['moves'].get(s.job) or ()
        m = L[s.k] if s.k < len(L) else {}
        if not m.get('what', '').endswith((' out of the clip', ' into the clip')) or 'to' not in m:
            return ''
        B = longbed.blocks(s.q, s.spec['list']) if s.unit == 'LongMill' else jobs.blocks(s.q)
        at = m['to'][f'{s.unit}/Disc']
        off = [abs((z - at + 180) % 360 - 180) for z in B['place']]
        return f'. Look at the clip of place {off.index(min(off)) + 1} in the disc before the next tool goes in: do both arms stand as they should, and do they still hold?'

    def words(s):
        """State in words, and the next thing for a person: (state, sentence)."""
        f = s.latch or s.fault
        if s.cell and s.cell.visit and s in s.cell.visit['units']:
            if s.cell.visit['unit'] is not s:
                return 'waiting for a person', ''  # the first of them says it all
            return 'waiting for a person', s.cell.visit['say'] + (
                '. Press Open at the cell, wait until the lock may open, press it again, hold it and pull'
                if not s.cell.visit['opened']
                else '. Then press the blue button at the cell and Done here'
            )
        if (
            s.cell
            and s.cell.handing
            and s.cell.handing['unit'] is s
            and not f
            and not s.at_wait
            and not s.cell.handing['late']
        ):
            return 'waiting for its neighbour', s.cell.handing['say']
        if s.at_wait:
            return 'waiting for a person', s.at_wait + ('. Type it, then press Done here' if s.number else '. Then press Done here')  # fmt: skip
        if s.state == 'SAFE_OFF' and s.cell and s.cell.handing and s.cell.handing['late'] == 'long':
            return 'off', LATE
        if s.state == 'SAFE_OFF':
            n = 'Cell may run' if not s.sees('Cell may run') else 'Power is on'
            return 'off', s.sig[n]['say'] if not (s.sees('Cell may run') and s.sees('Power is on')) else 'Press Reset'
        if s.state in ('FAULT', 'NEED_PERSON'):
            return 'fault', advice(f) + s.bent() + '. Then press Reset'
        if s.stray:
            L = ', '.join(n.split('/')[1] for n in s.stray)
            if any(s.cfg['axes'][n].get('feed') for n in s.stray):
                return 'stopped', f'The program went out while {L} moved, and nobody knows how much came in. Press Drop, then switch hand mode of {s.unit} on and off'  # fmt: skip
            first = '' if s.spec and s.spec.get('home') else 'Press Drop. When the pieces are out, '
            return 'stopped', f'The program went out while {L} moved, and nobody knows where it stands. {first}Switch on hand mode of {s.unit}, bring {L} to the home mark with its buttons, press It stands on its home mark, bring the other axes home and end hand mode'  # fmt: skip
        if s.check:
            return 'stopped', 'Look whether these stand where the page says: ' + ', '.join(n.split('/')[1] for n in s.check)  # fmt: skip
        if s.hold:
            return 'stopped', f'{s.hold}. Press Go on or Drop'
        if s.state == 'RUN':
            if s.refs:
                return 'homing', ''
            if s.re:
                return 'recovery after a stop', s.doing
            return ('start checks' if not s.k and s.cooked[1] < len(s.cfg['recipe'].get(s.job, {}).get('0', ())) else 'running'), s.doing  # fmt: skip
        return dict(STANDBY='off', ENERGISE='start checks', READY='ready').get(s.state, 'stopping'), (
            'Press Start' if s.state == 'STANDBY' else ''
        )


def advice(f):
    """A fault of the base class as one sentence that says what to do."""
    n = f.split(':')[0].split('/')[-1]
    if 'lags behind' in f or 'not finished in the time' in f and '/' in f:
        return f'{n} is blocked or its motor is too weak: look what is in its way ({f})'
    if 'home switch' in f or 'away from where' in f:
        return f'{n} does not find its home switch: look at the switch and at the place of the axis ({f})'
    m = re.search(r'reports (\w+ M\d+ \w+): (.*)', f)
    if (
        m
    ):  # every signal of the cell hangs on its modules, so all units stop, and the drive that is named has nothing to do with it
        does = 'does not answer: look at its plug, its 24 V and the wire of its line' if 'not answer' in m[2] else m[2]
        return f'The terminal module {m[1]} {does}'
    if 'reports' in f and n.startswith('Tray motor'):
        return f'The motor in the tray does not answer: look whether it is plugged in, whether the tray lies against its stop and whether the pins under it are clean ({f})'
    if 'reports' in f:
        return f'The drive of {n} has a fault: look at its cable and switch the cell off and on ({f})'
    if 'sides are' in f:
        return f'The two sides of {n} do not stand level: set them straight in hand mode ({f})'
    if ('°C' in f or 'warm' in f) and 'The room' not in f:
        return f'{n}: the heater or its sensor is broken, call somebody ({f})'
    return f


def inside(p, rooms):
    return any(
        all(lo.get(n, -9e9) - TIGHT <= z <= hi.get(n, 9e9) + TIGHT for n, z in p.items()) for lo, hi, *_ in rooms
    )


_WAYS = {}


def way_of(w, by=0.0, beside=()):
    """The track of a move. by: the axis 'zero' goes so much higher between its first two and last two points. beside: (X, Y, Z) by which each blank lies beside its place, see probing.py."""
    k = id(w), by, beside
    if k not in _WAYS:
        P = w['points']
        if by:
            i, top = w['names'].index(w['zero']), P[0][w['names'].index(w['zero'])]
            P = [*P[:2], *((*p[:i], min(p[i] + by, top), *p[i + 1 :]) for p in P[2:-2]), *P[-2:]]
        if beside:
            top = P[0][2]
            P = [
                (
                    p
                    if i is None
                    else (
                        p[0] + beside[i[0]][0],
                        p[1] + beside[i[0]][1],
                        p[2] if p[2] > top - 0.01 else min(p[2] + i[1] * beside[i[0]][2], top),
                    )
                )
                for p, i in zip(P, w['whose'])
            ]
        if len(_WAYS) > 50:
            _WAYS.clear()
        _WAYS[k] = (
            turn.Turning(w, by)
            if 'spin' in w
            else track.Track(w['names'], P, w['feeds'], w['accel'], w.get('corner', 0.02))
        ), w
    return _WAYS[k][0]


def away(m, n, z, at):
    """Does an axis stand somewhere else than the played list has it? What turns round counts without whole turns."""
    d = z - at
    return abs(math.remainder(d, 360.0) if m.cfg['axes'][n].get('round') else d) > 1.0


# --- one cell ---
QUIET = 'waits until the cell is quiet'
FIRST = (
    'test',
    'join',
    'wind',
    'grind',
    'cut',
    'hand',
)  # in this order a person does what waits: the last station first


def in_one(L):
    """The sentences of several units as one, for a person who comes once."""
    if len(L) == 1:
        return L[0]
    text = [re.sub(r'(\. Then|, then|, and then) shut the cell\.?$', '', t) for t in L]
    return (
        f'{len(L)} things wait for you. '
        + ' '.join(f'{i}) {t}.' for i, t in enumerate(text, 1))
        + ' Then shut the cell'
    )


class Cell:
    """The units of a cell together: who may enter where, hatches opened on purpose, the lamp, and the list of jobs."""

    def __init__(s, name, plant):
        s.name, s.plant, s.q = name, plant, load(name)
        s.m = {m.unit: m for m in plant.m.values() if getattr(m, 'spec', 0) != 0 and m.cfg.get('cell') == name}
        for m in s.m.values():
            m.cell = s
        s.visit = None
        s.handing = None
        s.lift = None  # the axis cell: its tray lift, see trays.meet()
        s.hot = lambda: False  # the motor cell: something stands free in it that is too hot to touch, shop.Flow says so
        s.coil = (
            None  # mm, what the micrometer showed on the sheet of the coil that is in now. None: nobody has typed it
        )
        s.wire = None  # the motor cell: the motor whose wire lies in the closed cutter. None: none, or nobody knows
        s.keep = lambda mm: None  # the list of jobs puts it on the disk
        s.note = lambda r: None
        s.over = False
        s.lamp = {}
        s.together = False  # the motor cell: one coming of a person for all units that wait for one
        s.calls = lambda: True  # and the list says when: nothing else can go on
        s.came = False  # a person has just pressed Done. The list takes note of it

    def thread(s, mm):
        s.coil = mm
        s.keep(mm)

    def holds(s, wire):
        if wire != s.wire:
            s.wire = wire
            s.note(dict(wire=wire))

    def clear(s, m, move):
        """The last gate in the motor cell: the hand reaches only into a station that stands as it was played, and no station moves round the hand."""
        hand = s.m.get('hand')
        if hand is None or m.spec is None:
            return ''
        if m is hand:
            if m.spec.get('home'):
                return ''
            at = jobs.pose(s.q, m.spec['list'], m.spec['rows'][0])
            for p in m.spec.get('near', ()):
                u = s.m.get(p)
                if u and (u.job or u.moving):
                    return f'{p} works while the hand wants to reach in'
                for n, z in u.goal.items() if u else ():
                    if away(u, n, z, at[n]):
                        return f"{n.split('/')[1]} stands at {z:.1f} and not at {at[n]:.1f}: the hand must not reach in"
        elif hand.job and (hand.spec or {}).get('home') or hand.job and m.unit in (hand.spec or {}).get('near', ()):
            return f'the hand reaches into {m.unit}'
        return ''

    @property
    def wanted(s):
        """A unit waits until the others are quiet, because a person has to come in."""
        return any(m.doing == QUIET for m in s.m.values() if m.job)

    def quiet(s, m):
        """Nobody else in the cell has work in his hands, and nothing hot stands free. Two units may want a person at the same moment: they stand, and the one gets him after the other."""
        return not s.hot() and all(o is m or not o.job or s.staying(o) or s.held(o) or s.staying(o, 'person') and not o.moving or o.unit == 'cool' or o.rests for o in s.m.values())  # fmt: skip

    @staticmethod
    def held(o):
        """It stands and waits for Go on or Drop: a person may come in, and it does not go on by itself afterwards."""
        return bool(o.hold) and o.state == 'READY' and not o.moving

    @staticmethod
    def step(o):
        """The order of its recipe that this unit works at now, or None."""
        L = o.cfg['recipe'].get(o.job, {}).get(str(o.k), ())
        return L[o.cooked[1]] if o.cooked[1] < len(L) else None

    @classmethod
    def staying(cls, o, do='stay'):
        r = cls.step(o)
        return r is not None and r['do'] == do

    def asking(s, o):
        """This unit stands at a step for a person and waits for one."""
        return bool(o.job) and o.state == 'RUN' and o.doing == QUIET and s.staying(o, 'person') and not o.moving

    # --- a person opens a hatch because the job asks for it ---
    def visited(s, m, r):
        if s.visit is None:
            m.doing = QUIET
            if s.quiet(m) and s.calls():
                M = [o for o in s.m.values() if o is m or s.together and s.asking(o)]
                M.sort(key=lambda o: FIRST.index(o.unit) if o.unit in FIRST else -1)
                s.visit = dict(
                    unit=M[0],
                    units=M,
                    say=in_one([r['say'] if o is m else s.step(o)['say'] for o in M]),
                    opened=False,
                    done=False,
                    held={o.unit for o in s.m.values() if o.unit != 'hall' and s.held(o)},
                )
                for o in M:
                    o.release = False
            return False
        v = s.visit
        if m not in v['units']:
            return False
        if v['opened'] and v['done'] and all(q.state in ('READY', 'RUN') for q in s.m.values()):
            v['units'].remove(m)
            s.visit = v if v['units'] else None
            return True
        if m.release and not v['opened']:
            m.release = False
            m.latch = 'No hatch was opened, or the safety controller did not notice it: press Open at the cell. If it was open somebody has to check the switches'
        return False

    # --- a neighbour takes a tray or brings one ---
    def offers(s):
        """What the neighbour may do now: (sentence, 1 for a tray that comes or 0 for one that goes), or None. Its program asks this before it opens its shutter."""
        h = s.handing
        ready = h and h['open'] is None and h['unit'].state == 'RUN' and not h['unit'].moving
        return (h['say'], h['want']) if ready else None

    def shutter(s, opens):
        """The program of the neighbour calls this just before it opens its shutter and when it is shut again. False: it must stay shut.
        While the shutter is open the safety circuit takes the power of this cell away, and gives it back by itself when it is shut, because no person reaches in there.
        Only in between these two calls this program goes on by itself. After any other loss of power a person presses Reset, Start and Go on.
        """
        h = s.handing
        if opens and not s.offers() or not h:
            return False
        h['open' if opens else 'shut'] = h['unit'].t
        return True

    def swings(s, by):
        """The neighbour looks for the home mark of its shutter: that opens it by 2 mm, and the safety circuit takes the power of this cell away. Nothing passes then. False: this cell moves, so the shutter has to wait. by: the unit that does it."""
        m, h = next(iter(s.m.values())), s.handing
        if m.state in ('SAFE_OFF', 'FAULT', 'STANDBY'):
            return True  # a person will start it
        if h and h['open'] is not None or m.moving or m.state != 'READY' and not h:
            return False
        old = h or dict(unit=m, say='The axis cell looks for the home mark of its shutter', what='', want=None, late=False, since=None)  # fmt: skip
        s.handing = old | dict(open=m.t, shut=None, away=None, back=None, by=by)
        return True

    def passed(s, m, r):
        """The neighbour is finished when the power went away, came back, and the sensor shows the other picture."""
        t, ok = m.t, m.sees(r['what']) == bool(r['want'])
        h = s.handing
        if h is None or h['unit'] is not m or h['say'] != r['say']:
            if m.at_wait == ALREADY:
                if not m.release:
                    return False
                m.at_wait, m.release = '', False
                return ok or bool(m.fail(r | dict(say='The sensor of the tray does not show what it should')))
            if ok:  # the program was started anew while the neighbour worked, or the sensor lies
                m.at_wait, m.release = ALREADY, False
                return False
            s.handing = dict(unit=m, say=r['say'], what=r['what'], want=r['want'], open=None, shut=None, away=None, back=None, late=False, since=None)  # fmt: skip
            return False
        m.doing = r['say']
        if h.get('by'):  # it was no exchange: as soon as the power is back it waits as before
            back = h['back'] if h['away'] is not None else h['shut']
            if h['shut'] is not None and back is not None and t - back > 2.0:
                h.update(open=None, shut=None, away=None, back=None, by=None)
            return False
        h['since'] = (h['since'] if h['since'] is not None else t) if ok else None
        why = ''
        if ok:
            if t - h['since'] < 1.0:
                return False
            if h['away'] is None:
                why = 'The sensor of the tray changes although the shutter of the axis cell was never open: look at the strips and at the sensor'
        elif h['late']:  # a person has looked and pressed Go on, so the neighbour may try again
            h.update(open=None, shut=None, away=None, back=None, late=False)
        elif h['back'] is not None and t - h['back'] > SETTLE:
            why = UNDONE[r['want']]
        if not ok and not why:
            return False
        s.handing = None
        return not why or bool(m.fail(r | dict(say=why)))

    def done(s, x=None):
        """The person has pressed Done on the page. x: the size that was asked for. '' or why it is not taken."""
        why = ''
        for m in s.m.values():
            r = m.number
            if r:
                lo, hi = (r['value'] - 2, r['value'] + 2) if r['judge'] else (r['low'], r['high'])
                if x is None or not lo <= x <= hi:
                    why = 'Type the size first' if x is None else f'{x:g} mm cannot be right, {lo:.2f} to {hi:.2f} is possible: measure again. If it is right, press Stop and Drop this job'  # fmt: skip
                    continue
                m.typed = x
            if m.at_wait:
                m.release = s.came = True
        if s.visit:
            s.came = True
            for m in s.visit['units']:
                m.release = True
            s.visit['done'] = s.visit['opened']
        return why

    def before(s, m, safe):
        h = s.handing
        if h and h['unit'] is m:
            if m.stop or m.latch:  # a person or a fault has stopped it, so a person starts it
                h['late'] = True
            if not safe and h['open'] is not None:
                h['away'], h['back'] = m.t if h['away'] is None else h['away'], None
                h['late'] = (
                    h['late'] or m.t - h['away'] > PASS and 'long' or h['shut'] is not None and m.t - h['shut'] > BACK
                )
            elif safe and h['shut'] is not None and h['away'] is not None and not h['late']:
                h['back'] = m.t if h['back'] is None else h['back']
                if m.t - h['back'] > 1.0:
                    m.reset = m.state == 'SAFE_OFF' or m.state == 'FAULT' and not (m.latch or m.fault)
                    m.start = m.state == 'STANDBY'
                    m.looked_at = set(m.cfg['axes'])  # the thread holds the slide, and nobody reaches it up there
            if h.get('by'):
                if h['shut'] is None and (h['by'].state != 'RUN' or not h['by'].refs):
                    h['shut'] = m.t
                if not m.job and h['shut'] is not None and (m.state == 'READY' or h['late']) and m.t - h['shut'] > 1.5:
                    s.handing = None
        v = s.visit
        if not v:
            return
        if not safe:
            v['opened'] = True
        elif v['done']:  # the person has shut the hatches, pressed Reset at the cell and Done on the page
            m.reset = m.state in ('SAFE_OFF', 'FAULT')
            m.start = m.state == 'STANDBY'
            m.looked_at = set(m.cfg['axes'])  # and has seen that nothing was pushed

    def after(s, m, was):
        h = s.handing
        if h and h['unit'] is m and h['away'] is not None and not h['late'] or s.visit and s.visit['opened'] and m.job and m.unit not in s.visit['held']:  # fmt: skip
            m.hold = ''
            m.refs = [] if m.k else m.refs
            m.check = {n: w for n, w in m.check.items() if 'power was away' not in w}

    def lights(s):
        """Red: a fault. Yellow: a person is wanted. Green: it works."""
        if 'Stack light red' not in s.q['signals']:
            return
        W = [m.words()[0] for m in s.m.values()]
        want = dict(red='fault' in W, yellow=any(w in ('waiting for a person', 'stopped') for w in W), green='running' in W)  # fmt: skip
        want = {f'Stack light {k}': v for k, v in want.items()}
        if 'Work light' in s.q['signals']:
            want['Work light'] = any(m.state not in ('SAFE_OFF', 'STANDBY') for m in s.m.values())
        for n, v in want.items():
            if s.lamp.get(n) != v:
                s.lamp[n] = v
                s.plant.bus.write(tuple(s.q['signals'][n]['at']), 'on' if v else 'off')
