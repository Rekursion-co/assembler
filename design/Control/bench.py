"""The bench test of one machine. A person plugs it in, measures the supplies and answers a few questions; the rest runs alone and ends in a report.
python bench.py MACHINE CARD PORT       on the bench (first use of the real buses, never yet done)
python bench.py --test                  puts wiring and mechanical faults into simulated machines and checks that each is found
python bench.py MACHINE CARD PORT --line   the same on the finished line, with all other drives connected
While a person answers, the buses go on: a drive that hears nothing for 0.1 s switches off.
What a person does: supplies (volts), emergency stop, direction and length of one small move per axis, a target in front of each sensor that never changed. Everything else needs nobody.
"""

import json, pathlib, sys, threading, time, random, collections as C, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import runtime as R
from bus import FULL
from ethercat import swing

SAG, LAG, SLOW = (
    0.1,
    0.75,
    20.0,
)  # mm or degrees: sinking on the brake, lag in a fast move. mm/s while looking for the ends


class Bench:
    def __init__(s, m, cfg, bus, ask, dt=R.TICK, times=3, some=None):
        s.times, s.some = times, some
        s.m, s.cfg, s.bus, s.ask, s.dt = m, cfg, bus, ask, dt
        s.c = cfg['machines'][m]
        s.bad = []
        s.edges = {}
        s.note = {}
        s.t = 0.0
        s.hands = 0

    span = 0.0, FULL  # what a small drive tells at both ends of its stroke
    slack = 0.0  # mm that an axis may want beyond the stroke of its small drive
    skip = False
    trials = False  # also run the lists that are for the computer only
    live = False  # True with a real person: the question gets a thread of its own
    think = 5.0  # s that the simulated person takes for an answer

    def wait(s, sec, until=None):
        t = 0.0
        while t < sec:
            s.bus.step(s.dt)
            s.bus.safety()
            t += s.dt
            s.t += s.dt
            if until and until():
                return True
        return until is None

    def person(s, *q):
        s.hands += 1
        if not s.live:
            s.wait(s.think)
            return s.ask(*q)
        a = []
        T = threading.Thread(target=lambda: a.append(s.ask(*q)), daemon=True)
        T.start()
        while T.is_alive():
            s.bus.step(s.dt)
            s.bus.safety()
        return a[0] if a else None

    def fault(s, *x):
        s.bad.append(' '.join(str(v) for v in x))

    def go(s, d, a, z, sec):
        s.bus.move(d, z, sec, 0.0)
        ok = s.wait(sec + 1.5, lambda: s.bus.standstill(d))
        s.bus.halt(d)
        return ok

    def run(s, parts=('modules', 'supplies', 'axes', 'brakes', 'fast', 'heaters', 'lists', 'sensors')):
        for f in (getattr(s, p) for p in parts):
            n = len(s.bad)
            f()
            if len(s.bad) > n and f in (s.modules, s.supplies, s.axes):
                break  # what follows would run a machine that is wired wrongly
        return dict(
            machine=s.m,
            passed=not s.bad,
            faults=s.bad,
            minutes=round(s.t / 60, 1),
            questions=s.hands,
            measured=s.note,
            edge=s.edges,
        )

    def modules(s):
        s.wait(2.0)
        [s.fault(q.lost) for q in s.bus.by[s.m] if q.lost or q.seen < 0]
        for a in s.c['axes'].values():
            for d in a['drives']:
                if s.bus.servo(d) and s.bus.error(d):
                    s.fault('drive', d, s.bus.error(d))

    def meet(s, n, a, d):
        """A small actuator tells its place as a part of its stroke. Which way it points and where the home of the axis lies is found with one small move and two questions."""
        S = a.get('stroke', 50.0)
        u = a['per_mm']
        C_ = s.bus.cal.setdefault('small', {})
        st = s.bus.state[d]
        C_[d] = dict(zero=0.0, sign=1.0, stroke=S, lo=s.span[0], hi=s.span[1])
        st.update(plan=None, target=None)
        s.wait(0.5)
        x = s.bus.position(d) / u
        if not 0 <= x <= S:
            s.fault(n, f'{d} tells an impossible place')
            return False
        go = S / 15 if x < S / 2 else -S / 15
        w0 = s.person('where', d)
        ok = s.go(d, a, (x + go) * u, abs(go) / a.get('speed', 8.0) + 1.0)
        w = s.person('where', d)
        r = None if w is None or w0 is None else w - w0
        if r is None or not ok or abs(abs(r) / abs(go) - 1) > 0.25:
            s.fault(n, f'{d}: told {go:.3g}, moved {r}')
            return False
        y = s.bus.position(d) / u
        sg = 1.0 if r * go > 0 else -1.0
        C_[d].update(zero=round(y - sg * w, 4), sign=sg)
        st.update(plan=None, target=None)
        lo, hi = a['limits']
        e = [C_[d]['zero'] + sg * v for v in (lo, hi)]
        if min(e) < -s.slack or max(e) > S + s.slack:
            s.fault(
                n, f'{d}: the axis needs {min(e):.1f} to {max(e):.1f} mm of a stroke of {S:g}: fit it further along'
            )
            return False
        s.wait(0.3)
        s.go(d, a, 0.0, abs(w) / a.get('speed', 8.0) + 2.0)
        return True

    def supplies(s):
        for v in (24.0, 12.0, 5.0):
            x = self_v = s.person('volts', v)
            if x is not None and abs(x - v) > 0.05 * v:
                s.fault(f'supply {v:g} V shows {x}')
        if s.person('stop') is False:
            s.fault('the emergency stop does not take the power away')
            return
        if s.bus.safety():
            s.fault('the program does not see the emergency stop')
        s.person('release')
        D = [d for _, _, d in s.servos()]
        if not s.wait(40.0, lambda: s.bus.safety() and all(s.bus.chain.d[d].ok and not s.bus.error(d) for d in D)):
            s.fault('does not come back after the emergency stop:', *{s.bus.error(d) for d in D if s.bus.error(d)})

    def servos(s):
        return [(n, a, d) for n, a in s.c['axes'].items() for d in a['drives'] if s.bus.servo(d)]

    def on(s, D, v):
        for d in D:
            s.bus.torque(d, v)
            s.bus.brake(d, v)
        # a D4 first proves the encoder of a motor with a brake and learns its load: up to 3 s on a belt
        return s.wait(4.0, lambda: all(s.bus.enabled(d) == v for d in D))

    def axes(s):
        for n, a in s.c['axes'].items():
            if a['kind'] == 'hand':
                continue
            D = a['drives']
            u = a['per_mm']
            lo, hi = a['limits']
            if a['unit'] == 'degree' and hi - lo > 400:
                lo, hi = (0.0, 360.0) if hi > 1 else (-360.0, 0.0)  # a spindle has no ends: one turn
            if a['kind'] == 'servo':
                if not s.on(D, True):
                    s.fault(n, 'drive does not switch on')
                    continue
                for d in D:  # each side of a pair alone, 0.25 mm: that much a gantry can take. Alone standing axes 2 mm
                    x = 0.25 if len(D) > 1 else 2.0
                    z = x if hi > 1 else -x
                    p0 = s.bus.position(d)
                    s.go(d, a, p0 + z * u, 1.0)
                    r = s.person('moved', d, z)
                    if r is None or abs(r - z) > 0.1 * abs(z) + 0.03:
                        s.fault(
                            n,
                            f'drive {d}: told {z:g}, moved {r}'
                            + (' the wrong way' if r is not None and r * z < 0 else ''),
                        )
                        s.on(D, False)
                        break
                    s.go(d, a, p0, 1.0)
                else:  # both ends, slowly and with little torque
                    got = []
                    for z in (lo, hi):
                        T = max(abs(z * u - s.bus.position(D[0])) / u / SLOW, 0.5)
                        [s.bus.move(d, z * u, T * 1.9, 0.0) for d in D]
                        stuck = [False]

                        def there():
                            stuck[0] = stuck[0] or any(abs(s.bus.demand(d) - s.bus.position(d)) / u > LAG for d in D)
                            return stuck[0] or all(s.bus.standstill(d) for d in D)

                        s.wait(T * 1.9 + 2, there)
                        got.append(round(s.bus.position(D[0]) / u, 2))
                        [s.bus.halt(d) for d in D]
                        s.wait(0.3)
                        if stuck[0]:
                            s.fault(n, f'stops at {got[-1]}, should reach {z:g}')
                            break
                    T = max(abs(s.bus.position(D[0]) - 0) / u / SLOW, 0.5) * 1.9
                    [s.bus.move(d, 0.0, T, 0.0) for d in D]
                    s.wait(T + 2, lambda: all(s.bus.standstill(d) for d in D))
                    s.note[n] = got
                    for d in (
                        D if 'edge' in a else ()
                    ):  # where the home switch really changes: a slow pass, then the place is noted
                        way = 1 if a['edge'] > 0 else -1
                        q = way * min(1.0, abs(a['edge']) / 1.5)
                        out = a['edge'] + way * swing(a)
                        T = max(1.0, swing(a) / (8.0 if a['unit'] == 'degree' else 1.4)) + 0.5
                        (
                            [s.go(d_, a, out * u, T) for d_ in [d]]
                            if len(D) == 1
                            else [s.bus.move(d_, out * u, T, 0.0) for d_ in D]
                        )
                        s.wait(T + 1.5, lambda: all(s.bus.standstill(d_) for d_ in D))
                        s.bus.met(d, True)
                        [s.bus.move(d_, (a['edge'] - 0.7 * q) * u, T, 0.0) for d_ in D]
                        s.wait(T + 1.5, lambda: all(s.bus.standstill(d_) for d_ in D))
                        m = s.bus.met(d)
                        if m is None:
                            s.fault(n, f'drive {d}: the home switch does not change near {a["edge"]:g}')
                        else:
                            s.bus.ref[d] = s.bus.chain.d[d].edge = m
                            s.edges[d] = round(m / u, 3)
                            s.bus.chain.d[d].slip = 0.0
                        [s.bus.move(d_, 0.0, 1.0, 0.0) for d_ in D]
                        s.wait(2.5, lambda: all(s.bus.standstill(d_) for d_ in D))
                    s.on(D, False)
            else:
                for d in D:
                    if s.bus.small[d]['how'] == 'follow' and not s.meet(n, a, d):
                        continue
                    k = s.bus.small[d]['how']
                    far = hi if hi > -lo else lo
                    z = round(far - 0.02 * (1 if far > 0 else -1), 3)
                    # a gear motor has its own speed: 295 mm of a shutter take 8 s
                    T = (
                        abs(z) / a.get('speed', 8.0) + 0.5
                        if k == 'follow'
                        else max(5.0, abs(z) / a.get('rate', 1e9) * 1.3 + 2.0)
                    )
                    p0 = s.bus.position(d)
                    ok = s.go(d, a, z * u, T)
                    S_ = a.get('stroke', 50.0)
                    r = s.person('moved', d, z if k != 'grip' else None)
                    tol = 0.3 * S_ / 50 + a.get('inpos', 0.3) if k == 'follow' else 2.0
                    if not ok:
                        s.fault(n, f'{d} does not arrive')
                    elif k != 'grip' and (r is None or abs(r - z) > tol):
                        s.fault(n, f'{d}: told {z:g}, moved {r}')
                    s.go(d, a, p0, T)

    def brakes(s):
        for n, a, d in s.servos():
            if '/Z' not in n:
                continue
            p = s.bus.position(d)
            s.on([d], True)
            s.on([d], False)
            s.wait(1.0)
            x = abs(s.bus.position(d) - p) / a['per_mm']
            s.note[n + ' sag'] = round(x, 3)
            if x > SAG:
                s.fault(n, f'sinks {x:.2f} on its brake')

    def fast(s):
        for n, a in s.c['axes'].items():
            D = [d for d in a['drives'] if s.bus.servo(d)]
            if not D:
                continue
            v = max([abs(q['to'][n]) / q['seconds'] for L in s.c['moves'].values() for q in L if n in q['to']] + [10.0])
            far = max(a['limits'], key=abs) * 0.9
            far = max(-3600.0, min(3600.0, far))
            T = max(abs(far) / v, 0.15)
            worst = [0.0]
            s.on(D, True)
            for z in (far, 0.0):
                [s.bus.move(d, z * a['per_mm'], T, 0.0) for d in D]

                def look():
                    worst[0] = max(worst[0], *(abs(s.bus.demand(d) - s.bus.position(d)) / a['per_mm'] for d in D))
                    return all(s.bus.standstill(d) for d in D)

                s.wait(T + 2.0, look)
            s.on(D, False)
            lim = LAG + 0.015 * 1.9 * abs(far) / T
            s.note[n + ' lag'] = round(worst[0], 2)
            if worst[0] > lim:
                s.fault(n, f'lags {worst[0]:.2f} at speed, {lim:.2f} allowed')

    def heaters(s):
        """Each heater alone with full power until it is 8 K warmer. Its own two sensors have to follow, no other heater may get warm, and nothing may go on once it is off."""
        H_ = s.c.get('heaters', {})
        all_ = lambda: {n: [s.bus.temp((s.m, *a)) for a in h['sensors']] for n, h in H_.items()}
        put = lambda h, v, keys=('main', 'power'): [s.bus.write((s.m, *h[k]), v) for k in keys]
        for n, h in H_.items():
            a = all_()
            if any(not -20 < v < 100 for v in a[n]) or abs(a[n][0] - a[n][1]) > 6:
                s.fault(n, 'sensors show', *(round(v) for v in a[n]))
                continue
            for k in ('main', 'power'):  # one switch alone must not heat
                put(h, 'on', (k,))
                s.wait(20.0)
                put(h, 'off')
                if max(x - y for x, y in zip(all_()[n], a[n])) > 2:
                    s.fault(n, f'gets warm although only "{k}" is on')
            put(h, 'on')
            ok = s.wait(180.0, lambda: min(x - y for x, y in zip(all_()[n], a[n])) > 8)
            put(h, 'off')
            b = all_()
            s.note[n + ' K'] = [round(x - y, 1) for x, y in zip(b[n], a[n])]
            if not ok:
                s.fault(n, 'does not get warm, sensors rose by', *s.note[n + ' K'])
            for o in H_:
                if o != n and max(x - y for x, y in zip(b[o], a[o])) > 3:
                    s.fault(n, 'heats', o)
            s.wait(20.0)
            c = all_()[n]
            s.wait(20.0)
            if max(x - y for x, y in zip(all_()[n], c)) > 1:
                s.fault(n, 'goes on getting warmer after it was switched off')

    def lists(s):
        """Every move list three times (once in the trials) by the real control program. What the sensors show each time alike is learned."""
        P = R.Plant(dict(machines={s.m: s.c}, interlocks=[]), s.bus)
        x = P.m[s.m]
        s.seen = C.defaultdict(set)
        x.teach = {}

        def tick(sec, ok):
            t = 0.0
            while t < sec:
                P.tick(s.dt)
                t += s.dt
                s.t += s.dt
                if (
                    s.skip and x.cool and not x.moving
                ):  # trial on the computer: nothing happens while a small actuator cools, so jump to the end of the pause
                    j_ = max(0.0, 4 * (max(x.heat.values()) - 0.69 * R.HOT))
                    x.heat = {k: max(0.0, v - j_ / 4) for k, v in x.heat.items()}
                    s.t += j_
                [s.seen[k].add(v) for k, v in x.image().items()]
                [s.bus.turned(k) for k in s.bus.hand]
                x.release = bool(x.serving)
                if ok():
                    return True
            return False

        for _ in range(3):
            x.reset = True
            tick(2.0, lambda: x.state == 'STANDBY')
            x.start = True
            tick(4.0, lambda: x.state == 'READY')
        for _ in range(s.times):
            for q in [
                q
                for q in s.c['moves']
                if not q.endswith('back)')
                and s.c['moves'][q]
                and (q == R.JOB or s.trials and q not in s.c.get('half', ()))
            ][: s.some]:
                s.person('piece')
                x.taken()
                for j in (j for j in (q, q + ' (way back)') if j in s.c['moves']):
                    k = len(x.done)
                    P.ask(s.m, j)
                    if (
                        not tick(
                            6 * sum(v['seconds'] for v in s.c['moves'][j])
                            + 60
                            + sum(
                                r.get('most', r.get('value', 0.0) + 60)
                                for L in s.c.get('recipe', {}).get(j, {}).values()
                                for r in L
                            ),
                            lambda: len(x.done) > k or x.state in ('FAULT', 'NEED_PERSON'),
                        )
                        or x.state != 'READY'
                    ):
                        s.fault(j, 'step', x.k + 1, x.state, x.fault or x.latch)
                        return
        s.learned = R.settle(x.teach)
        x.stop = True
        tick(2.0, lambda: x.state == 'STANDBY')
        s.note['steps with a sensor that differed'] = sum(v is None for r in s.learned.values() for v in r.values())

    def sensors(s):
        for i in s.c['inputs']:
            if len(getattr(s, 'seen', {}).get(i['use'], (0, 1))) > 1:
                continue  # it changed while the machine ran
            a = (s.m, i['slot'], i['channel'])
            if i['use'].endswith(' ready'):  # simply has to be on
                if not s.bus.read(a):
                    s.fault('sensor', i['use'], 'is off')
                continue
            v0 = s.bus.read(a)
            s.person('target', i['use'], True)
            s.wait(0.5)
            v1 = s.bus.read(a)
            s.person('target', i['use'], False)
            s.wait(0.3)
            if v0 == v1:
                s.fault('sensor', i['use'], 'does not change')


FAULTS = (
    'none',
    'direction',
    'wrong gearing',
    'travel too short',
    'brake slips',
    'module missing',
    'sensor dead',
    'supply low',
    'stop not wired',
    'stiff axis',
    'actuator stuck',
    'drive missing',
    'home switch dead',
    'other signal scale',
    'heater dead',
    'heater switch stuck',
    'thermocouple broken',
)


def trial(a):
    """One machine, one fault, simulated down to the bytes, with a simulated person who measures what really happened."""
    import test_hardware as T, simhw

    m, f = a
    c = T.one(m)
    rng = random.Random(m + f)
    held = set()
    ref = {}
    make = simhw.World.__init__

    def world(s, *x, **k):
        make(s, *x, **k)
        see = s.sees
        s.sees = lambda k_, i: see(k_, i) != (
            s.sens[k_].get(i, (0, 0, ''))[2] in held and s.sens[k_][i][2] not in s.dead
        )
        D = [d for d in s.dr if f not in ('brake slips',) or s.dr[d].g]
        x = rng.choice(D) if D else None
        s.hit = x
        if f == 'direction' and x:
            s.dr[x].dir = -1
        if f == 'wrong gearing' and x:
            s.dr[x].scale = 2.0
        if f == 'travel too short' and x:
            q = s.dr[x]
            u = s.per[x]['per_mm']
            q.lo, q.hi = (
                (q.lo, 0.7 * s.per[x]['limits'][1] * u)
                if s.per[x]['limits'][1] > 1
                else (0.7 * s.per[x]['limits'][0] * u, q.hi)
            )
        if f == 'brake slips' and x:
            s.dr[x].slip = True
        if f == 'stiff axis' and x:
            s.dr[x].drag = 0.74
        if f == 'drive missing' and x:
            s.dr[x].lost = True
        if f == 'module missing' and s.M:
            q = rng.choice(list(s.M.values()))
            q.silent = True
            s.hit = 'm'
        if f == 'sensor dead':
            L = [v for d in s.sens.values() for v in d.values()]
            s.hit = rng.choice(L)[2] if L else None
            s.dead.add(s.hit)
        if f == 'actuator stuck':
            L = [d for d in s.act if s.small[d]['how'] != 'pulse' and s.small[d]['how'] != 'grip']
            s.hit = rng.choice(L) if L else None
            s.hit and setattr(s.act[s.hit], 'stuck', True)
        if f in ('supply low', 'stop not wired', 'none'):
            s.hit = f
        if f == 'other signal scale':
            s.hit = None
        if f == 'other signal scale' and any(q['how'] == 'follow' for q in s.small.values()):
            s.full = 5000  # an actuator of another make: 0 to 5 V
            s.hit = f
        if f in ('heater dead', 'heater switch stuck', 'thermocouple broken'):
            q = rng.choice(list(s.ovens.values())) if s.ovens else None
            s.hit = q and f
            if q:
                q.fault = dict(zip(FAULTS[-3:], ('dead', 'stuck', 'sensor')))[f]
        if f == 'home switch dead':
            L = [d for d in s.dr if 'edge' in s.per[d]]
            s.hit = rng.choice(L) if L else None
            s.dead.add(s.hit)

    simhw.World.__init__ = world
    try:
        w, b = simhw.rig(c, T.TAB, rng, drop=0.002, spoil=0.002)
    finally:
        simhw.World.__init__ = make
    if w.hit is None:
        return None
    for d in b.ref:
        b.ref[d] = b.chain.d[d].edge = (
            w.per[d]['edge'] * w.per[d]['per_mm']
        )  # the bench does not know yet where the switches really sit

    def ask(kind, *q):
        if kind == 'volts':
            return 19.0 if f == 'supply low' and q[0] == 24.0 else q[0]
        if kind == 'stop':
            w.power = f == 'stop not wired'
            b.step(0.01)
            for _ in range(60):
                b.step(0.01)
            return not w.power
        if kind == 'release':
            w.power = True
        if kind == 'moved':
            return None if q[1] is None else round(w.place(q[0]), 4 if 'R7' in q[0] else 2)
        if kind == 'where':
            return round(w.place(q[0]), 4 if 'R7' in q[0] else 2)
        if kind == 'target':
            (held.add if q[1] else held.discard)(q[0])

    b.cal['small'] = {}
    [
        setattr(
            w.act[d],
            'x',
            min(
                max(w.act[d].x + w.act[d].sign * rng.uniform(-0.8, 0.8) * min(1.0, w.act[d].stroke / 30), 0.0),
                w.act[d].stroke,
            ),
        )
        for d in w.act
        if w.small[d]['how'] == 'follow'
    ]  # nor how the small actuators sit
    r = Bench(m, c, b, ask, times=1, some=None if f == 'none' else 1)
    r.trials = True
    r.skip = True
    r = r.run()
    return (
        m,
        f,
        r['passed'] == (f == 'none'),
        r,
    )  # with a fault in it only the first list is played; the sound machines play all


def main():
    t = time.time()
    import test_hardware as T

    M = sorted(m for m, c in T.CFG['machines'].items() if c['axes'])
    J = [(m, 'none') for m in M] + [
        (m, f) for i, m in enumerate(M) for k, f in enumerate(FAULTS[1:]) if '--all' in sys.argv or (k - i) % 4 == 0
    ]  # every machine with three of the faults; --all tries every fault on every machine (20 minutes)
    J.sort(
        key=lambda j: -sum(s['seconds'] for v in T.CFG['machines'][j[0]]['moves'].values() for s in v)
        * (1 if j[1] in ('none', 'sensor dead') else 0.2)
    )
    with F.ProcessPoolExecutor(15) as ex:
        Z = [z for z in ex.map(trial, J, chunksize=1) if z]
    bad = [z for z in Z if not z[2]]
    good = [z[3] for z in Z if z[1] == 'none']
    print(
        f"bench test: {len(good)} sound machines passed {sum(g['passed'] for g in good)}, {len(Z) - len(good)} machines with one fault each, not noticed {sum(z[1] != 'none' for z in bad)} | alone {sum(g['minutes'] for g in good) / 60:.1f} h, questions {sum(g['questions'] for g in good)} | {time.time() - t:.0f} s"
    )
    for z in bad[:8]:
        print('  ', z[0], z[1], str(z[3]['faults'])[:200])
    (H / 'bench_trials.json').write_text(
        json.dumps(dict(machines=[{k: g[k] for k in ('machine', 'minutes', 'questions')} for g in good]), indent=0)
    )
    return bad


def asking(kind, *q):
    """The questions to a real person, on the screen."""
    x = input(
        {
            'volts': 'Volts on the {} V rail (empty when there is none): ',
            'stop': 'Press the emergency stop and measure. Is the 48 V gone (y/n): ',
            'release': 'Release the emergency stop and reset the safety controller. Then Enter: ',
            'moved': 'Drive {}: should have moved {}. Measured with sign: ',
            'where': 'Drive {}: how far does the axis stand from its home mark now, with sign: ',
            'piece': 'Put a fresh work piece where the job begins. The machine moves after Enter, so hands out: ',
            'target': 'Sensor {}: hold a target there = {}. Enter: ',
        }[kind].format(*q)
    )
    return (
        x.strip().lower().startswith('y')
        if kind == 'stop'
        else float(x.replace(',', '.')) if x and kind in ('volts', 'moved', 'where') else None
    )


def real(m, card, port, line=False, ask=asking, save=True, **k):
    """One machine on the real buses. line: it hangs on the finished line, so all other drives answer too."""
    import bus, run

    cfg = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    cfg = dict(machines={m: cfg['machines'][m]}, interlocks=[])
    D = [d for a in cfg['machines'][m]['axes'].values() if a['kind'] == 'servo' for d in a['drives']]
    f = H / 'site.json'
    site = dict(run.SITE, **(json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}))
    T = [r for r in run.on_the_rails(site) if r['machine'] == m]
    site['ethercat_card'] = card
    site['air'] = None  # the thermometers of the cabinets hang on a line that one machine does not have
    n = {int(r['line']) for r in T}
    site['lines'] = dict(site['lines'], **{str(i): port for i in n})
    if not line:  # one adapter on the bench: the module of the safety input hangs on it too
        site['safety'] = dict(site['safety'], line=min(n))
        site['numbered'] = False
        site['ethercat_back'] = ''  # one cable from the computer to the first drive on the bench
    chain, lines = run.real(site, T, D, None if line else [d for d in run_units(D)])
    b = run.Alive(cfg, T, chain, lines)
    run.safety_input(b, site['safety'])
    b.begin()
    step = b.step

    def wait(dt):
        step(dt)
        time.sleep(dt)

    b.step = wait
    x = Bench(m, cfg, b, ask)
    x.live = True
    try:
        r = x.run(**k)
    finally:
        b.end()
    r.update(small=b.cal.get('small', {}), learned=getattr(x, 'learned', {}), date=time.strftime('%Y-%m-%d'))
    if save:
        (H / f'bench_{m}.json').write_text(json.dumps(r, indent=1))
        print(json.dumps(r, indent=1))
    return r


def run_units(D):
    """All motors that sit on the drives of D. Drives of a machine alone on the bench are wired in the order of their names."""
    import ethercat

    U = {d.partition('.')[0] for d in D}
    return [d for d in ethercat.listed() if d.partition('.')[0] in U]


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(1 if main() else 0)
    sys.exit(0 if real(*sys.argv[1:4], '--line' in sys.argv)['passed'] else 1)
