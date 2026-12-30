"""Runs every move list through the real drivers against simulated hardware that speaks the real bytes, with lost and spoilt answers on the lines, then puts in faults of the wiring and the bus."""

import csv, json, math, pathlib, random, sys, time, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import runtime as R, simhw, recipes

CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
[
    recipes.short(c) for c in CFG['machines'].values()
]  # little heat and short waits here, test_process.py runs the real ones
TAB = list(csv.DictReader(open(H / 'address.csv', encoding='utf-8')))
one = lambda m: dict(machines={m: CFG['machines'][m]}, interlocks=[])


def until(P, m, ok, most):
    t = 0.0
    while t < most:
        P.tick()
        t += R.TICK
        if t % 1 < R.TICK:
            [P.bus.turned(k) for k in P.bus.hand]
            P.m[m].release = bool(P.m[m].serving)  # the person presses the button
        if ok(P.m[m]):
            return True
    return False


def ready(P, m):
    for _ in range(3):
        if (
            P.m[m].state == 'NEED_PERSON'
        ):  # a winch that stopped half way has no known place: the person winds it to the bottom
            for d, w in P.bus.small.items():
                if w['how'] == 'winch':
                    P.world.act[d].v = 0.0
                    P.m[m].goal[w['axis']] = 0.0
        P.m[m].reset = True
        until(P, m, lambda x: x.state == 'STANDBY', 9.0)
        P.m[m].start = True
        if until(P, m, lambda x: x.state == 'READY', 4.0):
            return True
    return False


def machine(a):
    m, part = a
    bad = []
    c = one(m)
    if not c['machines'][m]['axes']:
        return m, 0, 0.0, 0, 0, bad
    w, b = simhw.rig(c, TAB, random.Random(m), drop=0.002, spoil=0.002)
    P = R.Plant(c, b)
    P.world = w
    x = P.m[m]
    n = 0
    if not ready(P, m):
        return m, 0, 0.0, 0, 0, [(m, 'does not get ready', x.state, x.fault, x.latch)]
    for name, seq in c['machines'][m]['moves'].items() if part == 'lists' else ():
        if name.endswith('(way back)') or not seq:
            continue
        for q in (name, name + ' (way back)'):
            if q not in c['machines'][m]['moves']:
                continue
            sec = sum(s['seconds'] for s in c['machines'][m]['moves'][q])
            k = len(x.done)
            if (
                not (x.taken(q) and P.ask(m, q))
                or not until(
                    P, m, lambda x: len(x.done) > k or x.state in ('FAULT', 'NEED_PERSON'), 6 * sec + 30 + 2 * len(seq)
                )
                or x.state != 'READY'
            ):
                bad.append((m, q, x.state, x.fault or x.latch, x.k, len(seq)))
                return m, n, w.t, 0, 0, bad
            n += 1
            on = [k for k, (r, i) in w.valve.items() if w.M[r].coil[i]]
            on and name not in c['machines'][m].get('half', ()) and bad.append((m, q, 'valve still open at the end'))
            off = [
                (a, round(w.place(d), 2), x.goal[a])
                # a belt or a spindle that counts from zero again has not gone back
                for a, v in c['machines'][m]['axes'].items()
                for d in v['drives']
                if (d in w.dr or d in w.small and w.small[d]['how'] == 'follow')
                and not v.get('feed')
                and v.get('turns') != 'free'
                and abs((math.remainder if v.get('turns') else lambda z, _: z)(w.place(d) - x.goal[a], 360))
                > (0.1 if d in w.dr else max(0.3, v.get('inpos', 0)))
            ]
            if off:
                bad.append((m, q, 'stands wrong', off[:2]))
                return m, n, w.t, 0, 0, bad
    # a stop takes the power from the drives while everything stands at home: the axes move a little, the counters start anew. The next job must first find the exact places again
    inc = [d for d in w.dr if d in b.ref]
    jobs = [
        q
        for q, s in c['machines'][m]['moves'].items()
        if s and not q.endswith('back)') and q + ' (way back)' in c['machines'][m]['moves']
    ]
    ref = 0
    if inc and jobs and part == 'power':
        q = min(jobs, key=lambda q: sum(s['seconds'] for s in c['machines'][m]['moves'][q]))

        def cut():
            w.power = False
            until(P, m, lambda x: x.state == 'SAFE_OFF', 1.0)
            until(P, m, lambda x: False, 1.0)
            w.power = True

        def go(q):
            k = len(x.done)
            sec = sum(s['seconds'] for s in c['machines'][m]['moves'][q])
            x.taken(q)
            P.ask(m, q)
            return (
                until(
                    P, m, lambda x: len(x.done) > k or x.state in ('FAULT', 'NEED_PERSON'), 6 * sec + 60 + 8 * len(inc)
                )
                and x.state == 'READY'
            )

        cut()
        wrong = max(abs(w.place(d)) for d in inc)
        if not ready(P, m):
            bad.append((m, 'does not start again after a power cut', x.state, x.fault, x.latch))
        elif not go(q) or not go(q + ' (way back)'):
            bad.append((m, 'job after a power cut', q, x.state, x.fault or x.latch))
        else:
            ax = {d: a for a in c['machines'][m]['axes'].values() for d in a['drives']}
            inc = [d for d in inc if not ax[d].get('feed') and ax[d].get('turns') != 'free']
            home = lambda d: abs(math.remainder(w.place(d), 360) if ax[d].get('turns') else w.place(d))
            off = max((home(d) for d in inc), default=0.0)
            ref = len(x.log)
            (any(home(d) > max(0.06, 1.0 / w.per[d]['per_mm']) for d in inc) or ref < len(inc)) and bad.append(
                (m, 'place after a power cut', round(wrong, 2), round(off, 3), ref, len(inc))
            )
        for what, put, clear, says in (
            (
                'home switch dead',
                lambda d: w.dead.add(d),
                lambda d: w.dead.discard(d),
                'no signal from the home switch',
            ),
            (
                'axis pushed away',
                lambda d: setattr(
                    w.dr[d], 'p', w.dr[d].p + w.per[d]['per_mm'] * (1.1 if w.per[d]['edge'] > 0 else -1.1)
                ),
                lambda d: None,
                'home switch',
            ),
        ):
            d = inc[len(inc) // 2]
            cut()
            put(d)
            f0 = ready(P, m) and not go(q)
            f0 and says.split()[-1] in x.fault + x.latch or 'away' in x.fault + x.latch or bad.append(
                (m, what, 'not noticed', x.state, x.fault, x.latch)
            )
            clear(d)
            x.job = None
            x.k = 0
            x.moving = {}
            x.refs = None
            cut()
            [setattr(w.dr[d], 'p', 0.0) for d in inc]
            [x.at_home(n) for n, a in x.cfg['axes'].items() if 'edge' in a]
            ready(P, m) and go(q) and go(q + ' (way back)') or bad.append(
                (m, what, 'does not recover', x.state, x.fault, x.latch)
            )
    if part == 'power':
        return (
            m,
            0,
            w.t,
            3 * bool(inc and jobs),
            sum(l.bad for l in {id(q.line): q.line for q in b.by[m]}.values()),
            bad,
        )
    if part == 'lists':
        return m, n, w.t, 0, sum(l.bad for l in {id(q.line): q.line for q in b.by[m]}.values()), bad
    # faults: each must stop the machine and be named, and clear again
    f = [0]
    jobs = [q for q, s in c['machines'][m]['moves'].items() if s and not q.endswith('back)')]
    q = max(jobs, key=lambda q: sum(s['seconds'] for s in c['machines'][m]['moves'][q]))
    dr = list(w.dr.values())

    def rest(what):
        """No button takes a job away while an axis moves. The program has to notice by itself that all stand, and note where."""
        if not until(P, m, lambda x: not x.moving, 8.0):
            bad.append((m, what, 'never notes where it stopped', x.state, str(x.moving)))
            x.moving = {}

    def fault(what, put, clear, says, most=8.0):
        if x.state != 'READY' and not ready(P, m):
            bad.append((m, what, 'not ready before', x.state, x.latch))
            return
        x.goal.update({n: b.position(a['drives'][0]) / a['per_mm'] for n, a in x.cfg['axes'].items()})
        x.taken()
        P.ask(m, q)
        until(P, m, lambda x: bool(x.moving), 3.0)
        put()
        hit = until(P, m, lambda x: x.state in ('FAULT', 'SAFE_OFF', 'NEED_PERSON'), most)
        f[0] += 1
        if not hit or says not in (x.fault + x.latch + x.state):
            bad.append((m, what, x.state, x.fault, x.latch))
        clear()
        rest(what)
        x.job = None
        x.k = 0
        if not ready(P, m):
            bad.append((m, what, 'does not recover', x.state, x.latch))

    if dr:
        fault('drive fault', lambda: setattr(dr[0], 'err', 0x7305), lambda: None, 'fault 7305h')
        fault(
            'drive lost',
            lambda: setattr(dr[-1], 'lost', True),
            lambda: setattr(dr[-1], 'lost', False),
            'lost from the bus',
        )
        fault('cable cut for a second', lambda: setattr(w.master, 'cut', 250), lambda: None, 'lost from the bus')
        n0 = f[0]
        w.master.cut = 2
        until(P, m, lambda x: False, 0.1)
        f[0] += 1
        if x.state != 'READY':
            bad.append((m, 'two missed rounds must not stop it', x.state))
    if w.valve:  # the piece is not taken, and the piece comes loose on the way
        q = next(q for q, A in c['machines'][m]['acts'].items() if any(a.get('level') for L in A.values() for a in L))
        fault('cup leaks', lambda: setattr(w, 'leak', True), lambda: setattr(w, 'leak', False), 'vacuum', 90.0)
        A = c['machines'][m]['acts'][q]
        on = min(int(k) for k, L in A.items() if any(a.get('level') for a in L))
        x.goal.update({n: b.position(a['drives'][0]) / a['per_mm'] for n, a in x.cfg['axes'].items()})
        x.taken()
        P.ask(m, q)
        if until(P, m, lambda x: x.k > on and bool(x.held) and bool(x.moving), 60.0):
            w.leak = True
            hit = until(P, m, lambda x: x.state == 'FAULT', 2.0)
            f[0] += 1
            hit and 'vacuum lost' in x.fault + x.latch or bad.append((m, 'vacuum lost on the way', x.state, x.latch))
            w.leak = False
            rest('vacuum lost on the way')
            x.job = None
            x.k = 0
            x.taken()
        ready(P, m) or bad.append((m, 'does not recover from lost vacuum', x.state, x.latch))
    ask = sorted(k for k, q in w.M.items() if q.kind != 'LC3')  # no round of the program asks a load cell module
    if ask:
        k = ask[0]
        fault(
            'module silent',
            lambda: setattr(w.M[k], 'silent', True),
            lambda: setattr(w.M[k], 'silent', False),
            'does not answer',
        )
    # the computer stops: whatever is dangerous when forgotten must go off by itself
    for mod in b.by[m]:
        for i in mod.short:
            mod.out[i] = True
    until(P, m, lambda x: False, 1.0)
    hot = [(k, i) for k, mod in b.mod.items() for i in mod.short]
    f[0] += bool(hot)
    if not all(
        w.M[k].coil[i]
        for k, i in hot
        if 'up' not in b.mod[k].uses.get(i + 1, '')
        and 'down' not in b.mod[k].uses.get(i + 1, '')
        and 'brake' not in b.mod[k].uses.get(i + 1, '')
        and 'solenoid' not in b.mod[k].uses.get(i + 1, '')
    ):
        bad.append((m, 'output did not come on'))
    w.t += 3.2
    [w.M[k].tick() for k, _ in hot]
    if any(w.M[k].coil[i] for k, i in hot):
        bad.append((m, 'output stays on without the computer'))
    return m, n, w.t, f[0], sum(l.bad for l in {id(q.line): q.line for q in b.by[m]}.values()), bad


def main():
    t = time.time()
    M = sorted(
        CFG['machines'], key=lambda m: -sum(s['seconds'] for v in CFG['machines'][m]['moves'].values() for s in v)
    )
    only = sys.argv[1:] or M
    with F.ProcessPoolExecutor(12) as ex:
        Z = list(ex.map(machine, [(m, p) for p in ('lists', 'power', 'faults') for m in only], chunksize=1))
    bad = [x for z in Z for x in z[5]]
    print(
        f"drivers on simulated hardware: {len(only)} machines, {sum(z[1] for z in Z)} move lists, {sum(z[2] for z in Z) / 3600:.1f} h of machine time, {sum(z[3] for z in Z)} faults put in, {sum(z[4] for z in Z)} spoilt or lost answers repeated, wrong {len(bad)}, {time.time() - t:.0f} s"
    )
    [print('  ', str(x)[:260]) for x in bad[:14]]
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
