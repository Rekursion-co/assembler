"""Does the work end where it has to when nothing stands where the drawing says? The real control program runs the four machines on simulated drives. Work, tools, cameras and seats are up to half a millimetre away,
every camera is tilted by one degree and mounted any way round, and it shows a mark only when the mark is in its picture (Control/sight.csv). First the offsets are taught with a test piece, then a displaced part is worked on.
Then faults are planted in the plan: each must be noticed, here or by the program itself."""

import copy, csv, json, math, pathlib, random, sys, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import aims, products
from runtime import Plant
from sim import SimBus

CFG = products.join(json.loads((H / 'plant.json').read_text(encoding='utf-8')))
SEE = {(r['machine'], r['check']): r for r in csv.DictReader(open(H / 'sight.csv', encoding='utf-8'))}
GOOD = 0.1  # mm: farthest the work may be from its place at the end
PARTS = 18  # on the board SB8
ERR = 0.5  # mm: how far work, tool and seat are away in each direction
turned = lambda v, deg: aims.spin(v, math.radians(deg))


def ever(m, job='nominal'):
    """Places of all axes in the drawing after each move, names of the steps."""
    at, out = dict.fromkeys(CFG['machines'][m]['axes'], 0.0), []
    for q in CFG['machines'][m]['moves'][job]:
        at = {**at, **q['to']}
        out.append(at)
    N = CFG['machines'][m]['names']
    if job in N:
        return out, N[job]
    # a product list of N08 has no names. A part is set down wherever the tip goes down away from the tapes, which begin at X 150
    return out, ['Journal release' if p['N08/Z4'] < -1 and p['N08/X1'] < 100 else '' for p in out]


class Cam:
    """A real camera: which way round, how far beside, how wide. It says nothing when the mark is not wholly in the picture."""

    def __init__(s, m, check, rng, off=None):
        r = SEE[m, check]
        s.w, s.h = (float(v) / 2 for v in r['field_mm'].split(' x '))
        tilt = float(r['distance_mm']) * math.tan(math.radians(1.0))
        a = rng.uniform(0, 2 * math.pi)
        s.off = off or [tilt * math.cos(a) + rng.uniform(-0.3, 0.3), tilt * math.sin(a) + rng.uniform(-0.3, 0.3)]
        s.rot, s.mir = rng.choice((0, 90, 180, 270)) + rng.uniform(-3, 3), rng.choice((1, -1))
        s.rng, s.size = rng, max(map(float, r['must_see_mm'].split('x'))) / 6

    def turn(s, v):
        v = turned(v, s.rot)
        return [v[0], v[1] * s.mir]

    def show(s, n):
        u = [x + s.rng.gauss(0, 0.002) for x in s.turn(n)]
        if abs(u[0]) > s.w - s.size or abs(u[1]) > s.h - s.size:
            return dict(ok=None, value=None, why='mark not found')
        return dict(ok=math.hypot(*u) < 0.03, value=tuple(round(x, 4) for x in u), why='')


class World:
    """Where things really are, in the directions of the axes that go to them. tool: the tool is right when its axes stand so far from the drawing."""

    def __init__(s, m, rng, big=1.0):
        s.m, s.rng = m, rng
        r2 = lambda e=ERR: [rng.uniform(-e, e), rng.uniform(-e, e)]
        s.look, s.name = ever(m)
        s.tool = r2(0.3)
        s.chk = next(k.split('|')[1] for k in aims.AIM if k.startswith(m + '|') and k != 'N08|part turn')
        s.cam = Cam(m, s.chk, rng)
        s.up = Cam(m, 'part turn', rng) if m == 'N08' else None
        s.A = aims.AIM[f'{m}|{s.chk}']['axes']
        s.at, s.high = {}, {}  # the places where the marks really can be seen, and the heights at which they are sharp
        s.up_at = [s.look[12][n] for n in s.A] if m == 'N08' else None
        for T in ('looks', 'teach'):
            for k, L in CFG['machines'][m].get(T, {}).get('nominal', {}).items():
                for o in L:
                    if o['check'] == s.chk:
                        p = {**(s.look[int(k) - 1] if int(k) else {}), **dict(o.get('at', ()))}
                        s.at[T, o['nr']] = [p[n] for n in s.A]
                        s.high[T, o['nr']] = {n: z for n, z in p.items() if n.split('/')[1][0] == 'Z'}
        s.seat = r2(0.3)
        s.new(big)

    def new(s, big=1.0, bent=0.0):
        """The next piece of work: it lies somewhere else."""
        r2 = lambda e: [s.rng.uniform(-e, e), s.rng.uniform(-e, e)]
        s.d = [v * big for v in (s.rng.choice((-1, 1)) * ERR * s.rng.uniform(0.8, 1.0) for _ in 'xy')]
        s.w = s.rng.uniform(-0.08, 0.08) if s.m in ('N08', 'N16') else 0.0
        s.bent = bent
        s.hang, s.skew = r2(0.12), s.rng.uniform(-5, 5)
        s.grip = None
        s.err = []

    def work(s, job):
        """From here on the machine runs another list. The marks and the camera that looks up stay where they are."""
        s.look, s.name = ever(s.m, job)

    def lies(s, P):
        """Displacement of the work at the place P of the camera."""
        c = s.at['looks', 1]
        w = math.radians(s.w)
        return [s.d[0] - w * (P[1] - c[1]), s.d[1] + w * (P[0] - c[0])]

    def board(s, P, r7):
        """N16: how far the axes have to go so that the point of the board that belongs to P stands under its opening. The fork turns the board 180 mm away from its middle."""
        w = math.radians(s.w + r7 - 0.06)
        c = [s.at['looks', 1][0] + 70, s.at['looks', 1][1] - 50]
        return [s.d[0] - w * (P[1] - c[1] - 180), s.d[1] + w * (P[0] - c[0])]

    def picture(s, o, now, teaching):
        a = [now[n] for n in s.A]
        if o['check'] == 'part turn':
            P = s.up_at
            v = turned(s.hang, now['N08/R5'])
            r = s.up.show([x - p - u + e + c for x, p, u, e, c in zip(a, P, s.tool, v, s.up.off)])
            t = s.up.turn(turned([1, 0], now['N08/R5'] + s.skew))
            if r['value']:
                r['value'] = (*r['value'], round(math.degrees(math.atan2(t[1], t[0])) % 180 + s.rng.gauss(0, 0.02), 3))
            return r
        P = s.at['teach' if o.get('teach') else 'looks', o['nr']]
        if any(
            abs(now[n] - z) > float(SEE[s.m, s.chk]['sharp_mm'])
            for n, z in s.high['teach' if o.get('teach') else 'looks', o['nr']].items()
        ):
            return dict(ok=None, value=None, why='blurred')
        if s.m == 'N16':
            n = [p + e - x for p, e, x in zip(P, s.board(P, now['N16/R7']), a)]
            n[0] += s.bent * (o['nr'] == 2)
            return s.cam.show(n)
        d = s.lies(P)
        if o.get('teach'):  # what the tool has put here, or the panel that a person has pushed into its seat
            d = s.seat if s.m == 'N14' else s.dot
        elif s.bent and o['nr'] == 2:
            d = [d[0] + s.bent, d[1]]
        return s.cam.show([p + e + c - x for p, e, c, x in zip(P, d, s.cam.off, a)])

    def done(s, k, now, teaching=False):
        """After move k: how far is the work from its place?"""
        a = [now[n] for n in s.A]
        plan = [s.look[k][n] for n in s.A]
        go = [x - p for x, p in zip(a, plan)]
        e = s.name[k]
        if s.m == 'N16' and ('Foil contact' in e or 'Print' in e):
            s.err += [
                math.dist(go, s.board([plan[0] + x, plan[1] + y], now['N16/R7'])) for x in (0, 80) for y in (0, 60)
            ]
        if s.m == 'N08' and 'Journal release' in e:
            v = turned(s.hang, now['N08/R5'])
            P = [p + x for p, x in zip(plan, aims.arm(CFG['machines']['N08'], s.chk, aims.AIM['N08|board mark']))]
            s.dot = [g - u + h for g, u, h in zip(go, s.tool, v)]
            s.err.append(math.dist(s.dot, s.lies(P)))
            s.err.append(
                abs(aims.half(now['N08/R5'] + s.skew - s.look[k]['N08/R5'] - s.w)) * 0.1
            )  # one degree counts as 0.1 mm
            if not teaching:  # the next part hangs differently
                s.hang, s.skew = [s.rng.uniform(-0.12, 0.12) for _ in 'xy'], s.rng.uniform(-5, 5)
        if s.m == 'N11' and ('Touch thread' in e or 'Drive' in e):
            s.dot = [g - u for g, u in zip(go, s.tool)]
            s.err.append(math.dist(s.dot, s.lies(plan)))
        if s.m == 'N14':
            if e.startswith('seal') or e.startswith('recheck'):
                s.grip = [g - d for g, d in zip(go, s.d)]
            if e.startswith('seat') and s.grip:
                s.err.append(math.dist([g - h for g, h in zip(go, s.grip)], s.seat))


def run(m, world, learned, places=None, cfg=None, teaching=False, limit=400000, job='nominal'):
    """One job with the real program. Gives (state, why it stopped)."""
    c = cfg or CFG['machines'][m]
    b = SimBus(dict(machines={m: c}, interlocks=[]))
    pos = lambda n: b.position(c['axes'][n]['drives'][0]) / c['axes'][n]['per_mm']

    class Eyes:
        tick = cancel = lambda s, *a: None

        def ask(s, m_, o, e=None):
            return o

        def answer(s, o):
            if not o.get('aim'):
                return dict(ok=True, value=None, why='')
            return world.picture(o, {n: pos(n) for n in c['axes']}, teaching)

    P = Plant(dict(machines={m: c}, interlocks=[]), b, eyes=Eyes())
    x = P.m[m]
    x.aim = aims.Aim(c, learned, lambda *a: None, places if places is not None else [], m)
    for f, st in (('reset', 'STANDBY'), ('start', 'READY')):
        setattr(x, f, True)
        for _ in range(900):
            P.tick()
            if x.state == st:
                break
    P.ask(m, job, teach=teaching)
    k = 0
    for _ in range(limit):
        P.tick()
        x.release = bool(x.serving or x.saying or x.at_wait)
        [b.turned(d) for a in c['axes'].values() if a['kind'] == 'hand' for d in a['drives'] if hasattr(b, 'turned')]
        if x.k != k and x.job:
            k = x.k
            world.done(k - 1, {n: pos(n) for n in c['axes']}, teaching)
        if not x.job or x.state in ('FAULT', 'NEED_PERSON'):
            break
    else:
        return 'STUCK', ''
    return x.state, x.latch or x.fault


def taught(m, w, cfg=None):
    """The teaching routine: three runs with a test piece."""
    L = {}
    for _ in range(3):
        st, why = run(m, w, L, cfg=cfg, teaching=True)
        if st != 'READY':
            return L, why or st
        w.new()
    return L, ''


def trial(a):
    m, seed, case = a
    rng = random.Random(f'{m}{seed}')
    w = World(m, rng)
    cfg = copy.deepcopy(CFG['machines'][m])
    O = [o for T in ('looks', 'teach') for L in cfg.get(T, {}).get('nominal', {}).values() for o in L if o.get('aim')]
    if case == 'shift counts for every step':
        [o.update(use=list(range(min(o['use'], default=0), 999))) for o in O]
    if case == 'camera and tool at the same place':
        [o['aim'].update(arm=[0.0, 0.0]) for o in O if 'arm' in o['aim']]
    if case == 'no place of its own for the look':
        [o.pop('at', None) for o in O]
    L, why = taught(m, w, cfg)
    if case == 'offset not taught':
        [q.update(zero=None) for k, q in L.items() if k != 'N08|part turn']
    if case == 'offset taken as nothing':
        [q.update(zero=[0.0, 0.0]) for k, q in L.items() if k != 'N08|part turn']
    if why:
        return m, seed, case, 'teaching stops', why, None
    if case == 'far':
        w.new(4.0)
    if case == 'bent':
        w.new(bent=0.2)
    if case in ('camera and tool at the same place', 'good, board turned 0.2 degrees'):
        w.w = 0.2  # with this turn the good program must still pass, the planted fault must not
    job = next((j for j in ('SB8 aisle', 'SB8') if case.startswith(('good, ' + j, 'planted, ' + j))), 'nominal')
    if job != 'nominal':
        w.work(job)
    if case.startswith('planted'):  # the numbers of the short list of the study: only the first part is corrected
        [o.update(use=[13, 14, 15, 16]) for v in cfg['looks'][job].values() for o in v if 'use' in o]
    st, why = run(m, w, L, cfg=cfg, job=job)
    if job != 'nominal' and len(w.err) != 2 * PARTS:
        return m, seed, case, 'STUCK', f'{len(w.err) / 2:g} parts instead of {PARTS}', 9.0
    return m, seed, case, st, why, max(w.err, default=None)


def places():
    """A person brings the tool of N08 to the pocket of the feeder and says so. The next jobs go there, and only there."""
    m, bad = 'N08', []
    A = aims.Aim(
        CFG['machines'][m], {'N08|board mark': dict(J=[[1, 0], [0, 1]], zero=[1, 1], seen=[])}, lambda *a: None, [], m
    )
    at, name = ever(m)
    k = next(i for i, e in enumerate(name) if e.startswith('last feeder'))
    A.place(at[k], {**at[k], 'N08/X1': at[k]['N08/X1'] + 0.31, 'N08/Y3': at[k]['N08/Y3'] - 0.12}, name[k])
    for i, p in enumerate(at):
        same = all(p[n] == at[k][n] for n in p if n[4] != 'Z')
        d = [round(A.target(n, p, i) - p[n], 3) for n in ('N08/X1', 'N08/Y3')]
        if d != ([0.31, -0.12] if same else [0.0, 0.0]):
            bad.append(('taught place', name[i], d))
    if A.J['N08|board mark']['zero'] is not None:
        bad.append('the offset of the camera stays although the tool has moved')
    if not A.place(at[k], {**at[k], 'N08/X1': at[k]['N08/X1'] + 3.0}):
        bad.append('a tool 3 mm away is taught')
    return bad


def main(N=8):
    M = ['N08', 'N11', 'N14', 'N16']
    J = [(m, i, 'good') for m in M for i in range(N)]
    J += [('N08', i, 'good, board turned 0.2 degrees') for i in range(2)]
    J += [('N08', i, f'good, {j}, all parts of the board') for j in ('SB8', 'SB8 aisle') for i in range(2)]
    J += [('N08', 0, f'planted, {j}: moves of the study') for j in ('SB8', 'SB8 aisle')]
    J += [(m, i, 'far') for m in M for i in range(2)] + [(m, i, 'bent') for m in ('N08', 'N16') for i in range(2)]
    J += [(m, 0, c) for m in ('N08', 'N11', 'N14') for c in ('offset not taught', 'offset taken as nothing')]
    J += [('N14', 0, 'shift counts for every step'), ('N08', 0, 'camera and tool at the same place')]
    J += [(m, 0, 'no place of its own for the look') for m in ('N08', 'N11', 'N14', 'N16')]
    with F.ProcessPoolExecutor(8) as ex:
        O = list(ex.map(trial, J))
    bad, worst = places(), {}
    for m, i, case, st, why, e in O:
        if case.startswith('good'):
            worst[m] = max(worst.get(m, 0.0), e or 9.0)
            if st != 'READY' or e is None or e > GOOD:
                bad.append((m, i, case, st, why, e))
        elif st == 'READY' and e is not None and e <= GOOD:
            bad.append((m, i, case, 'is not noticed', e))
    [print('  ', *(b if isinstance(b, tuple) else (b,))) for b in bad[:15]]
    n = sum(not j[2].startswith('good') for j in J)
    print(
        f'aiming by camera: {len(J) - n} displaced parts after teaching, {n} planted faults | wrong {len(bad)} | farthest from its place, mm',
        {k: round(v, 3) for k, v in worst.items()},
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
