"""What the program believes after something went wrong in the middle of a job, tried on every machine in simulated time.
Crash in the middle of a move, a record cut short, an axis pushed by hand while the power was off. Nothing may move until a person has looked, and at the end every axis stands where the program says.

python test_recovery.py             all machines
python test_recovery.py --planted   puts ten faults in, one at a time. Each one must be noticed
"""

import json, pathlib, random, struct, sys, tempfile, time, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import ethercat as E, runtime as R, simhw, test_hardware as T


def journal():
    """Lines cut short, at the end and in the middle, never take other lines with them."""
    bad = []
    p = pathlib.Path(tempfile.mkdtemp()) / 'j.jsonl'
    j = R.Journal(p)
    j.put(machine='A', job='x', step=1, at={'a': -8.0}, broken=False)
    with open(p, 'a', encoding='utf-8') as f:
        f.write('{"machine": "A", "job": "x", "st')  # the power went here
    j = R.Journal(p)
    j.mem['A']['at'] == {'a': -8.0} or bad.append('last whole line lost')
    j.put(machine='A', job='x', step=2, at={'a': -418.0}, broken=False)
    j = R.Journal(p)
    j.mem['A']['at'] == {'a': -418.0} or bad.append('a line written after a cut line is lost')
    j = R.Journal(p, live=True)
    n = j.put(machine='B', job='x', step=1, at={}, to={'b': 1.0})
    t = time.monotonic()
    while not j.safe(n) and time.monotonic() - t < 5:
        time.sleep(0.001)
    j.safe(n) and R.Journal(p).mem.get('B', {}).get('to') == {'b': 1.0} or bad.append('a move is not on the disk')
    return bad


def slow():
    """A spindle goes slowly over its flag, often less than one step of the encoder between two readings. The flag has to be met wherever it stands, and its other end never."""
    turn, lost, wrong = 360 * 33.333, 0, 0
    for i in range(100):
        d = E.Drive('X.1')
        d.ok, d.sure, d.free, d.per, d.edge, d.want = True, True, 'whole', 33.333, 50.0, True
        flag = 50.0 + i / 100

        def go(a, z, sec=1.0):
            d.met = d.di = None
            d.plan = 'go', a, z, 0.0, sec
            d.status = 0x27
            for k in range(int(sec / E.CYCLE) + 2):
                d.out(k * E.CYCLE)
                on = (d.target - flag) % turn >= turn / 2
                d.into(struct.pack(E.TX, 0x27, round(d.target), 0, E.HOME if on else 0), k * E.CYCLE)
            return d.met

        wrong += go(0.0, 73.0) is not None  # away from home it does not count
        m = go(73.0, 27.0)
        lost += m is None or abs(m - flag) > 1.5
        wrong += go(turn / 2 - 20, turn / 2 + 80) is not None
    return [f'{lost} of 100 slow ways over the flag not noticed'] * (lost > 0) + [
        f'{wrong} times the wrong end of the flag, or on the wrong way'
    ] * (wrong > 0)


def late():
    """Every kind of axis with a real home switch, which goes off later than it comes on: out as far as swing() says and back, then its whole way and back. The switch is met where it stands, and no axis that is in order stops.
    At last a belt jumps by 2 mm or degrees: that has to be noticed on the next way home."""
    bad = []
    for unit, lo, hi, edge in (
        ('mm', 0, 400, 1.5),
        ('mm', -50, 0, -1.5),
        ('mm', -50, 0, -0.6),
        ('mm', 0, 3, 1.0),
        ('degree', 0, 90, 1.5),
        ('degree', 0, 360, 1.5),
        ('degree', 0, 3600, 1.5),
        ('degree', -3600, 0, -1.5),
    ):
        a = dict(unit=unit, edge=edge)
        side, per = (1 if edge > 0 else -1), 100.0
        d = E.Drive('X.1')
        d.ok, d.per, d.edge, d.want, d.round = True, per, edge * per, True, unit == 'degree'
        slip = [0.0]
        sw = simhw.HomeSwitch(a, lambda: d.target / per + slip[0], lambda: 0.0)

        def go(z, sec):
            d.plan = 'go', d.target, z * per, 0.0, sec
            d.status = 0x27
            for k in range(int((sec + 1.0) / E.CYCLE)):  # and it stands there for a second
                d.out(k * E.CYCLE)
                d.into(struct.pack(E.TX, 0x27, round(d.target), 0, E.HOME if sw() else 0), k * E.CYCLE)

        say = lambda t: bad.append(f'{unit} from {lo} to {hi}, switch at {edge}: {t}')
        go(edge + side * E.swing(a), 2.0)
        d.met = None
        go(edge - side * 0.7 * min(1.0, abs(edge) / 1.5), 2.0)
        if d.met is None or abs(d.met / per - edge) > 0.05:
            say(f'the reference finds {d.met and round(d.met / per, 2)}')
        d.sure = True
        go(0.0, 1.0)
        far = hi if side > 0 else lo
        for z in (far, 0.0):
            go(z, max(2.0, abs(far) / 400))
        if d.slip:
            say(f'lost its place by {d.slip:.1f} although it is in order')
        d.slip = 0.0
        for by in (2.0, -2.0) if abs(far) > 10 else ():  # to either side
            d.slip, d.off_home, slip[0] = 0.0, False, 0.0
            go(edge + side * E.swing(a), 1.0)
            go(0.0, 1.0)
            if d.slip or d.off_home:
                say('stops at home although it is in order')
            go(far, max(2.0, abs(far) / 400))
            slip[0] = by
            go(0.0, max(2.0, abs(far) / 400))
            if not d.slip and not d.off_home:
                say(f'a belt that jumped by {by:g} is not noticed')
        if abs(far) > 400:  # an axis that never turns back: it meets its flag on the way out only
            for by in (0.0, 20.0, -20.0):
                d.slip, d.off_home, slip[0] = 0.0, False, 0.0
                go(0.0, 9.0)
                d.slip, slip[0] = 0.0, by
                go(far, abs(far) / 400)
                if bool(d.slip) != bool(by):
                    say(f'on the way out only, a belt that jumped by {by:g}: {d.slip:.1f}')
    return bad


def anew(c, m, what, old, J):
    """The program starts again on the same machine: everything stands where it stood, small drives count from zero."""
    w, b = simhw.rig(c, T.TAB, random.Random(m + what))
    for d in w.dr:
        w.dr[d].p = old.dr[d].p
        w.dr[d].base = old.dr[d].p if w.dr[d].inc else 0.0
    for d in w.act:
        w.act[d].x, w.act[d].zero, w.act[d].sign, w.act[d].stroke = (
            getattr(old.act[d], k) for k in ('x', 'zero', 'sign', 'stroke')
        )
        w.act[d].v = old.act[d].v
    b.cal = w.cal()
    for k, r in b.ref.items():
        b.ref[k] = b.chain.d[k].edge = b.cal['edge'][k] * w.per[k]['per_mm']
    for d in b.chain.d.values():  # its first round came before everything was put in its place
        d.ok, d.cold, d.raw, d.di = False, True, 0, None
    P = R.Plant(c, b, J)
    P.world = w
    return w, b, P, P.m[m]


def restart(m):
    """Spindles and rollers do not turn back. After a job, a power cut and a new start of the program, the next job must run all the same."""
    c = T.one(m)
    turns = [n for n, a in c['machines'][m]['axes'].items() if a.get('turns') or a.get('feed')]
    if not turns:
        return m, 0, []
    w, b = simhw.rig(c, T.TAB, random.Random(m))
    J = tempfile.mkdtemp() + '/j'
    P = R.Plant(c, b, J)
    P.world = w
    x = P.m[m]
    for again in (0, 1, 2):
        if again:
            w, b, P, x = anew(c, m, 'restart', w, J)
        if not T.ready(P, m):
            return m, 1, [(m, 'restart', again, 'not ready', x.state, x.fault or x.latch)]
        for job in ('nominal', 'nominal (way back)'):
            k = len(x.done)
            x.taken(job)
            if c['machines'][m]['moves'].get(job) and not (
                P.ask(m, job)
                and T.until(P, m, lambda x: len(x.done) > k or x.state in ('FAULT', 'NEED_PERSON'), 3000.0)
                and x.state == 'READY'
            ):
                return m, 1, [(m, 'restart', again, job, x.state, x.k, x.fault or x.latch, x.hold)]
    for n, a in c['machines'][m]['axes'].items():  # the belt jumps a tooth: the flag comes 20 degrees late
        if a.get('turns') == 'whole' and 'edge' in a:
            w.off[a['drives'][0]] += 20
            x.taken('nominal')
            P.ask(m, 'nominal')
            T.until(P, m, lambda x: not x.job or x.state in ('FAULT', 'NEED_PERSON'), 3000.0)
            if 'lost its place' not in x.fault + x.latch:
                return m, 1, [(m, 'a jumped belt is not noticed', x.state, x.fault or x.latch)]
    return m, 1, []


def machine(m):
    bad = []
    c = T.one(m)
    q = c['machines'][m]
    edge = [n for n, a in q['axes'].items() if 'edge' in a]
    jobs = [k for k, L in q['moves'].items() if any(n in s['to'] for s in L for n in edge) and not k.endswith('back)')]
    if not jobs:
        return m, 0, bad
    job = max(jobs, key=lambda k: len(q['moves'][k]))
    seq = q['moves'][job]
    at = next(
        i for i, s in enumerate(seq) if any(n in s['to'] and abs(s['to'][n]) > 5 for n in edge) or i == len(seq) - 1
    )
    axis = next((n for n in edge if n in seq[at]['to']), None)
    if axis is None:
        return m, 0, bad
    here, late, z = dict.fromkeys(edge, 0.0), (at, axis), {}
    for i, s in enumerate(seq):  # a later move of an axis that is already away: the way back would take it out again
        z = {n: s['to'][n] for n in edge if n in s['to']}
        far = next((n for n in z if abs(here[n]) > 5 and abs(z[n] - here[n]) > 5), None)
        if far:
            late = i, far
            break
        here.update(z)
    n = 0
    for what, push, (at, axis) in (
        ('crash', 0.0, (at, axis)),
        ('stop', 0.0, (at, axis)),
        ('stop', 2.0, (at, axis)),
        ('stop', 20.0, late),
    ):
        n += 1
        w, b = simhw.rig(c, T.TAB, random.Random(m + what))
        J = tempfile.mkdtemp() + '/j'
        P = R.Plant(c, b, J)
        P.world = w
        x = P.m[m]
        if not T.ready(P, m) or not P.ask(m, job):
            bad.append((m, what, 'does not start', x.state, x.fault or x.latch))
            continue
        if not T.until(P, m, lambda x: x.k == at and not x.refs and axis in x.moving, 900.0):
            bad.append((m, what, 'does not get to its move', x.state, x.k, x.fault or x.latch))
            continue
        T.until(P, m, lambda x: False, 0.4 * min(seq[at]['seconds'], 5.0))
        D = q['axes'][axis]['drives']
        z = w.place(D[0])
        far = -min(push, max(abs(z) - 0.5, 0.0)) * (1 if z > 0 else -1)  # towards home: there is room
        if what == 'crash':  # another program starts on the same machine, whose counters have begun anew
            w.power = False
            w.step(0.01)
            w.power = True
            w.step(0.01)
            w, b, P, x = anew(c, m, what, w, J)
        else:
            w.power = False
            T.until(P, m, lambda x: False, 1.0)
            for d in D:
                w.dr[d].p += far * w.per[d]['per_mm']
            w.power = True
            T.until(P, m, lambda x: False, 6.0)
        p0 = {d: w.dr[d].p for d in w.dr}
        for _ in range(2):
            x.reset = True
            T.until(P, m, lambda x: x.state == 'STANDBY', 9.0)
            x.start = True
            T.until(P, m, lambda x: x.state == 'READY', 3.0)
        P.ask(m, job)
        T.until(P, m, lambda x: False, 3.0)
        gone = max(abs(w.dr[d].p - p0[d]) / w.per[d]['per_mm'] for d in w.dr)
        if gone > 0.5:
            bad.append((m, what, push, f'moves {gone:.1f} by itself', x.state))
            continue
        if axis not in x.check:
            bad.append((m, what, push, 'does not ask anybody to look', x.state, dict(x.check), x.fault or x.latch))
            continue
        # the person stops the machine, drops the job, puts every doubtful axis on its home mark by hand, and lets the others go back step by step
        x.stop = True
        T.until(P, m, lambda x: x.state == 'STANDBY', 3.0)
        x.drop()
        why = x.by_hand(True)
        small = [a for a in x.check if any(d in w.act for d in q['axes'][a]['drives'])]
        for a in (a for a in list(x.check) if a not in small):
            for d in q['axes'][a]['drives']:
                w.dr[d].p = 0.0
            T.until(P, m, lambda x: False, 0.2)
            x.at_home(a)
        if not T.ready(P, m):
            bad.append((m, what, push, 'not ready in hand mode', x.state, x.fault or x.latch))
            continue
        for a in small:  # nobody can push these by hand: they go home with the buttons on the page
            for _ in range(20):
                if abs(x.goal[a]) < 0.1 or x.jog(a, max(-10.0, min(10.0, -x.goal[a]))):
                    break
                T.until(P, m, lambda x: not x.job or x.state in ('FAULT', 'NEED_PERSON'), 60.0)
            x.at_home(a)
            T.until(P, m, lambda x: False, 0.2)
        put = [d for a in x.homed for d in q['axes'][a]['drives']]
        out = [0.0]

        def still():  # what the person has put home stays there
            out[0] = max([out[0], *(abs(w.place(d)) for d in put)])
            return True

        for _ in range(3 * len(seq)):
            if why or not x.trail:
                break
            why = x.back()
            T.until(
                P,
                m,
                lambda x: still() and not x.job and x.state == 'READY' or x.state in ('FAULT', 'NEED_PERSON'),
                900.0,
            )
        why = (
            why
            or (out[0] > 0.5 and f'the way back moves an axis by {out[0]:.0f} that was put home')
            or x.let_go()
            or x.by_hand(False)
        )
        if why:
            bad.append((m, what, push, 'hand mode', why, x.state, x.latch))
            continue
        k = len(x.done)
        sec = sum(s['seconds'] for s in seq)
        ok = (
            T.ready(P, m)
            and P.ask(m, job)
            and T.until(
                P, m, lambda x: len(x.done) > k or x.state in ('FAULT', 'NEED_PERSON'), 6 * sec + 60 + 8 * len(edge)
            )
        )
        if not ok or x.state != 'READY':
            bad.append((m, what, push, 'next job', x.state, x.k, x.fault or x.latch, x.hold))
            continue
        off = max(abs(w.place(d) - x.goal[a]) for a in edge for d in q['axes'][a]['drives'])
        if off > 0.1:
            bad.append((m, what, push, f'stands {off:.2f} wrong after the next job'))
    return m, n, bad


def plant(fault):
    """Puts one fault back that this program once had, and says whether the test notices it."""
    if fault == 'nobody is asked':
        R.Machine._after_cut = lambda s: setattr(s, 'cut', False)
    if fault == 'moves are not recorded':
        put = R.Journal.put
        R.Journal.put = lambda s, **r: s.asked if r.get('to') else put(s, **r)
    if fault == 'reading ends at a broken line':

        def load(s):
            for line in s.path.read_text(encoding='utf-8').splitlines() if s.path and s.path.exists() else ():
                try:
                    r = json.loads(line)
                except ValueError:
                    break
                s.mem[r['machine']] = r

        R.Journal._load = load
    if fault == 'way back forgets the home mark':
        back = R.Machine.back
        R.Machine.back = lambda s: (s.homed.clear(), back(s))[1]
    if fault == 'way taken from two readings':
        into = E.Drive.into
        E.Drive.into = lambda s, b, now: (setattr(s, 'was', s.raw), into(s, b, now))[1]
        E.Drive.back = property(lambda s: s.raw < s.__dict__.get('was', 0), lambda s, v: None)
    if fault == 'a switch counts both ways':
        into_ = E.Drive.into

        def both(s, b, now):
            was, old = s.di, s.raw
            into_(s, b, now)
            if was and not s.di and s.edge is not None:
                s.met = (s.raw + old) / 2 - s.home
                off = s.met - s.edge
                if s.sure and abs(off) > E.SLIP * s.per + abs(s.raw - old):
                    s.slip = off / s.per

        E.Drive.into = both
    if fault == 'the swing ends before the switch is off':
        E.swing = R.swing = lambda a: 0.7 * min(1.0, abs(a['edge']) / 1.5)
    if fault == 'nobody looks at the switch on the way out':
        way = E.Drive.into

        def home_only(s, b, now):
            old = s.slip
            way(s, b, now)
            if s.edge is not None and s.back != (s.edge > 0):
                s.slip = old

        E.Drive.into = home_only
    if fault == 'nobody looks at the switch at home':
        E.DARK = 1e9
    if fault == 'the flag of a turning axis comes only once':
        E.Drive.round = property(lambda s: False, lambda s, v: None)
    bad = journal() + slow() + late()
    for m in ('N04', 'N19'):
        bad += machine(m)[2]
    return fault, len(bad)


FAULTS = (
    'nobody is asked',
    'moves are not recorded',
    'reading ends at a broken line',
    'way back forgets the home mark',
    'way taken from two readings',
    'a switch counts both ways',
    'the swing ends before the switch is off',
    'the flag of a turning axis comes only once',
    'nobody looks at the switch at home',
    'nobody looks at the switch on the way out',
)


def planted():
    with F.ProcessPoolExecutor(6, max_tasks_per_child=1) as ex:
        Z = dict(ex.map(plant, ('none', *FAULTS)))
    [print(f"  {'noticed' if n else 'not noticed' if k != 'none' else 'no alarm'}: {k}") for k, n in Z.items()]
    return Z['none'] or not all(Z[k] for k in FAULTS)


def main():
    if '--planted' in sys.argv:
        return planted()
    t = time.time()
    bad = journal() + slow() + late()
    M = sorted(T.CFG['machines'], key=lambda m: -sum(len(L) for L in T.CFG['machines'][m]['moves'].values()))
    with F.ProcessPoolExecutor(15) as ex:
        Z = ex.map(machine, M)
        A = list(ex.map(restart, M))
        Z = list(Z)
    [bad.extend(z[2]) for z in Z + A]
    print(
        f'after a crash or stop in the middle of a move: {sum(z[1] > 0 for z in Z)} machines, {sum(z[1] for z in Z)} cases, {time.time() - t:.0f} s | {sum(z[1] for z in A)} machines with belts or spindles start again after a finished job | wrong {len(bad)}'
    )
    [print('  ', *b) if isinstance(b, tuple) else print('  ', b) for b in bad[:12]]
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
