"""Runs the part of the program that talks to real hardware, through stand-ins for the packages pysoem and serial (standin.py), in real time.
Two machines alone on the full line of 56 drives: first start, a job, a drive that drops out, an adapter that is pulled, an emergency stop with drives that need long to start, two swapped drives,
new modules that get their address, and the bench test with a person who takes his time. What it cannot show: whether the real drives and modules behave as their manuals say.
"""

import collections, json, pathlib, random, sys, tempfile, threading, time, types

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import bench, bus as B, ethercat, modbus, run, simhw, standin

CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
TAB = B.rd(H / 'address.csv')
GAP = 0.08  # s between two exchanges that a computer at rest never needs. From 0.1 s on all drives let go


def world(*M, seed=3):
    c = dict(machines={m: dict(CFG['machines'][m], serve={}) for m in M}, interlocks=[])
    T = [r for r in TAB if r['machine'] in M]
    w = simhw.World(c, T, random.Random(seed), drop=0.002, spoil=0.002)
    own = min(
        i for i in range(1, 9) if i not in w.port
    )  # a line with nothing on it but the safety input and the thermometers of the cabinets
    w.port[own] = simhw.SimPort({60: simhw.switch(lambda: w.power), 61: simhw.warm()}, random.Random(5), 0.002, 0.002)
    return c, w, own


def site(own):
    return dict(
        run.SITE,
        lines={str(i): f'line{i}' for i in range(1, 9)},
        safety=dict(line=own, address=60, channel=1),
        air=dict(line=own, address=61),
        ethercat_card='none',
        ethercat_back='',  # one cable only, as with a line that has no second one. ring.py and test_firstline.py try both
    )


class Trace:
    """Writes down all the time what the threads do: rounds of the program, exchanges with the drives, questions on the serial lines, drives that let go, and which machine stopped with which words.
    Kept in a file only when a look fails. slow: this many ms of delay are put into the exchange with the drives now and then, seed says where.
    """

    def __init__(s, slow=0, seed=1):
        s.last, s.pause = None, 0.0  # start of the last exchange, longest gap that nobody planned
        s.t0, s.L, s.slow, s.rng, s.on = time.monotonic(), collections.deque(maxlen=200000), slow / 1000, random.Random(seed), True  # fmt: skip

    def note(s, kind, *a):
        s.L.append((time.monotonic() - s.t0, kind, *a))

    def watch(s, f, p):
        whole, tick, cycle, states, C = f.bus.chain.master.exchange, f.plant.tick, f.bus.chain.cycle, {}, f.bus.chain

        def cycles(now):
            t = time.monotonic()
            if s.last and C.power and not C.back:
                s.pause = max(s.pause, t - s.last)
            cycle(now)
            s.last = None if C.young or C.back else t  # setting up the line takes its time

        def exchange(B):
            t = time.monotonic()
            late = s.slow if s.slow and s.on and s.rng.random() < 1 / 120 else 0.0
            before = s.rng.random() < 0.5
            time.sleep(late if before else 0)
            R, w = whole(B)
            time.sleep(0 if before else late)
            gone = [i + 1 for i, r in enumerate(R) if r is None]
            s.note('exchange', round(1000 * (time.monotonic() - t), 1), round(1000 * late), w, gone if len(gone) < 9 else f'{len(gone)} drives')  # fmt: skip
            return R, w

        def rounds(dt):
            t = time.monotonic()
            tick(dt)
            far = [(n, round(f.bus.demand(d) / a['per_mm'], 2), round(f.bus.position(d) / a['per_mm'], 2)) for m in f.plant.m.values() for n, a in m.cfg['axes'].items() if n in m.moving for d in a['drives']]  # fmt: skip
            s.note('round', round(1000 * dt, 1), round(1000 * (time.monotonic() - t), 1), far)
            for n, m in f.plant.m.items():
                if states.get(n) != (q := (m.state, m.latch or m.fault)):
                    states[n] = q
                    s.note('machine', n, *q)

        def asks(i, l, ask):
            def one(addr, fc, *a):
                t = time.monotonic()
                try:
                    return ask(addr, fc, *a)
                except Exception as e:
                    s.note('no answer', f'line {i}', addr, fc, f'{type(e).__name__} {e}')
                    raise
                finally:
                    s.note('asked', f'line {i}', addr, round(1000 * (time.monotonic() - t), 1))

            return one

        f.bus.chain.master.exchange, f.plant.tick, f.bus.chain.cycle = exchange, rounds, cycles
        for i, Q in f.bus.row.items():
            for l in {id(q.line): q.line for q in Q}.values():
                l.ask = asks(i, l, l.ask)
        p.last.told = lambda names, gap: s.note('let go', names[0], f'{1000 * gap:.0f} ms without data')

    def gaps(s, since=0.0):
        """The longest time between two exchanges, two rounds and two answers of each line, in ms."""
        old, far = {}, {}
        for t, kind, *a in list(s.L):
            k = f'{kind} {a[0]}' if kind == 'asked' else kind
            if kind in ('exchange', 'round', 'asked') and t >= since:
                far[k] = max(far.get(k, 0.0), t - old.get(k, t))
                old[k] = t
        return {k: round(1000 * v) for k, v in far.items()}

    def keep(s, why):
        f = pathlib.Path(tempfile.mkdtemp()) / 'trace.txt'
        L = list(s.L)
        f.write_text(why + '\n' + '\n'.join(f'{q[0]:9.4f} ' + ' '.join(map(str, q[1:])) for q in L), encoding='utf-8')
        now = L[-1][0] if L else 0.0
        first = next((q[2] for q in L if q[1] == 'let go'), None)  # of a whole line that lets go, one is enough here
        print(f'      trace: {f}. Longest gaps of the last 5 s in ms: {s.gaps(now - 5)}')
        [
            print(f'      {q[0]:9.4f}', *q[1:])
            for q in L
            if q[1] in ('machine', 'let go', 'no answer')
            and q[0] > now - 5
            and not (q[1] == 'let go' and q[2] != first)
        ][-12:]


def line_test(bad, say, slow=0, seed=1):
    m = 'N04'
    c, w, own = world(m, 'N05')
    line = ethercat.layout(run.on_the_cable({}))
    boot = [0.0]
    p, S = standin.install(w, line, lambda: boot[0], number=ethercat.numbers(), make=ethercat.makes())
    go = standin.turn(w)
    trace = Trace(slow, seed)
    ok = lambda v, t: v or (
        bad.append(t),
        say('wrong: ' + t, *(f'| {q.name} {q.state} {q.latch or q.fault}' for q in (x, y)), f.bus.err),
        trace.keep(t),
    )
    f = run.Factory(c, site(own), [m, 'N05'], cal=w.cal(), learned={}, journal=tempfile.mkdtemp() + '/j', page=0)
    x, y = f.plant.m[m], f.plant.m['N05']
    trace.watch(f, p)
    T = threading.Thread(target=f.run, daemon=True)
    T.start()

    def until(g, sec):
        t = time.monotonic()
        while time.monotonic() - t < sec:
            if g():
                return True
            time.sleep(0.01)
        return False

    def up(sec=8.0):
        for state, order in (('STANDBY', 'reset'), ('READY', 'start')):
            [setattr(z, order, True) for z in (x, y) if z.state != 'READY']
            until(lambda: all(z.state in (state, 'READY') for z in (x, y)), sec)
        return x.state == y.state == 'READY'

    ok(up(), 'one machine alone does not start on the full line')
    D = [d for a in x.cfg['axes'].values() for d in a['drives'] if f.bus.servo(d)]
    par = {n: (s.par, k) for s in p.last.slaves for k, n in enumerate(s.names) if n in D}
    for d, (q, k) in par.items():
        r = ethercat.listed()[d]
        if '.' in d and q.get((0x2303 + 0x800 * k, 0)) != ethercat.AMP[r['motor']]:
            bad.append(f'{d}: current of the motor not set')
    f.plant.ask(m, 'nominal')
    ok(until(lambda: x.k > 1, 20.0), 'job does not run')
    far = [(d, w.place(d), f.bus.position(d) / w.per[d]['per_mm']) for d in D]
    ok(all(abs(a - b) < 1.0 for _, a, b in far), f'program and axis do not agree on the place: {far}')
    say('two machines on the full line, job runs')
    ok(y.state == 'READY', 'a job of one machine stops another one')
    d = next(d for d in D if '.' in d)
    unit = next(s for s in p.last.slaves if d in s.names)
    t = time.monotonic()
    unit.gone = True
    ok(until(lambda: x.state == 'FAULT', 1.0) and 'lost' in x.latch, 'a drive that drops out is not noticed')
    took = time.monotonic() - t
    time.sleep(0.5)
    unit.gone = False
    time.sleep(2.0)
    ok(y.state == 'READY', 'a lost drive stops another machine')
    ok(not any(s.rude for s in p.last.slaves), 'a drive was set up anew while motors were under power')
    y.stop = True
    ok(until(lambda: unit.state == standin.OP, 5.0), 'a drive that dropped out does not come back')
    x.drop()
    [x.seen(n) for n in list(x.check)]
    ok(up(), 'not ready after the drive came back')
    say(f'drive lost, noticed after {took:.2f} s, and back')
    whole = f.bus.chain.cycle

    def slow(now):  # the computer stands still for longer than the watchdog of the drives
        f.bus.chain.cycle = whole
        trace.last = None  # planned
        time.sleep(0.3)
        whole(now)

    f.bus.chain.cycle = slow
    ok(until(lambda: x.state == 'FAULT', 1.0), 'drives that switched off by their watchdog are not noticed')
    ok(
        until(lambda: all(s.state == standin.OP for s in p.last.slaves), 4.0) and up(),
        'not ready after a pause of 0.3 s',
    )
    ok(not any(s.rude for s in p.last.slaves), 'a drive was set up anew while motors were under power')
    say('pause of the computer of 0.3 s')
    i = f'line{next(int(r["line"]) for r in TAB if r["machine"] == m)}'
    n = S.opened
    S.gone.add(i)
    t1 = time.monotonic()
    ok(until(lambda: x.state == 'FAULT', 0.5), 'a pulled adapter is not noticed within 0.5 s')
    line_s = time.monotonic() - t1
    time.sleep(0.6)
    S.gone.discard(i)
    ok(up() and S.opened > n, 'the port is not opened anew')
    S.gone.add(f'line{own}')
    t1 = time.monotonic()
    ok(until(lambda: x.state == 'SAFE_OFF', 0.5), 'without the safety input the program goes on for more than 0.5 s')
    own_s = time.monotonic() - t1
    S.gone.discard(f'line{own}')
    until(lambda: f.bus.safe_in(), 3.0)
    say(f'adapters pulled and put back: stop after {line_s:.2f} s, with the safety input after {own_s:.2f} s')
    boot[0] = 8.0
    w.power = False
    ok(until(lambda: x.state == 'SAFE_OFF', 1.0), 'emergency stop not seen')
    time.sleep(0.3)
    w.power = True
    ok(until(lambda: not f.bus.chain.back and f.bus.safe_in(), 20.0), 'drives that need 8 s to start are given up')
    ok(up(), 'not ready after drives that need 8 s to start')
    say('emergency stop, drives need 8 s to start')
    f.over = True
    T.join(5)
    go.clear()
    try:
        standin.install(w, line, swapped=(3, 9))
        boot[0] = 0.0
        ethercat.Soem('none', line)
        bad.append('two swapped drives are not noticed')
    except RuntimeError as e:
        if 'number 9 (D1-09) stands where number 3 (D1-03)' not in str(e):
            bad.append(f'swapped drives: {e}')
    return trace.pause


class Slowed:
    """Two machines on the full line in calculated time: a delay is exactly as long as asked for, however busy this computer is.
    takes: s that one exchange with the drives needs. While it is on its way the program goes on, as its threads do."""

    def __init__(s, seed=3, takes=0.002):
        import runtime

        s.t, s.takes, s.late, s.next, s.busy = 0.0, takes, 0.0, 0.0, False
        s.old = standin.time, ethercat.time, ethercat.threading
        standin.time = ethercat.time = types.SimpleNamespace(monotonic=lambda: s.t, sleep=lambda dt: None)
        ethercat.threading = types.SimpleNamespace(Thread=lambda target, args=(), daemon=True: types.SimpleNamespace(start=lambda: target(*args), is_alive=lambda: False, join=lambda *a: None))  # fmt: skip
        c, w, own = world('N04', 'N05', seed=seed)
        D = [d for m in c['machines'].values() for a in m['axes'].values() if a['kind'] == 'servo' for d in a['drives']]
        L = [
            d for d in ethercat.listed() if d in D or d.startswith('D1-01')
        ]  # and one drive of another machine before them
        s.w, line = w, ethercat.layout(L)
        s.p, _ = standin.install(w, line)
        chain = ethercat.Chain(ethercat.Soem('none', line), D, L)
        s.master, whole = chain.master, chain.master.exchange

        def exchange(B):
            s.on(max(-s.late, 0.0))
            R = whole(B)
            s.on(s.takes + max(s.late, 0.0))
            s.late = 0.0
            return R

        chain.master.exchange = exchange
        s.bus = type('Slow', (B.Bus,), dict(step=lambda b, dt: [b._small(d) for d in b.small], now=property(lambda b: s.t, lambda b, v: None)))(c, [r for r in TAB if r["machine"] in c["machines"]], chain, {i: modbus.Line(q) for i, q in w.port.items()}, w.cal(), lambda: w.power)  # fmt: skip
        s.plant = runtime.Plant(s.bus.cfg, s.bus, None, {})
        s.log, s.was = [], {}

    def end(s):
        standin.time, ethercat.time, ethercat.threading = s.old

    def on(s, sec):
        """Time goes by. The program and the serial lines go on in it."""
        to = s.t + sec
        while s.next <= to:
            s.t = max(s.t, s.next)
            s.next += 0.01
            s.w.step(0.01)
            [s.bus.poll_line(i) for i in s.bus.row for _ in range(2)]
            s.plant.tick(0.01)
            for n, m in s.plant.m.items():
                if s.was.get(n) != (q := (m.state, m.latch or m.fault)):
                    s.was[n] = q
                    s.log.append((round(s.t, 3), n, *q))
        s.t = to

    def run(s, until, sec, late=lambda: 0.0):
        """Rounds of 4 ms until it is so. late(): s that this exchange takes longer, below 0: before the drives have their data."""
        end = s.t + sec
        while s.t < end and not until():
            t = s.t
            s.late = late()
            s.bus.chain.cycle(s.t)
            s.on(max(0.0, t + ethercat.CYCLE - s.t))
        return bool(until())


def gap_test(bad, say):
    """What a late exchange with the drives does to two machines on one line, both at work. The table in START.md, section 2, comes from here."""

    def both(what, late=lambda r, t: 0.0, stops=(), words='', sec=99.0, before=lambda r: None):
        r = Slowed()
        try:
            M = r.plant.m
            for state, order in (('STANDBY', 'reset'), ('READY', 'start')):
                [setattr(q, order, True) for q in M.values()]
                if not r.run(lambda: all(q.state == state for q in M.values()), 9.0):
                    return bad.append(f'{what}: not ready, {r.log[-2:]}')
            asked = [r.plant.ask(n, 'nominal') for n in M]
            r.log.clear()
            before(r)
            t0 = r.t
            rest = [q for n, q in M.items() if n not in stops]
            r.run(lambda: r.t - t0 > sec or rest and not any(q.job for q in rest), 99.0, lambda: late(r, r.t - t0))
            if any(q.job for q in rest):
                bad.append(f'{what}: {[q.name for q in rest if q.job]} did not come to the end of the job')
            said = {n: w for _, n, _, w in reversed(r.log) if w}
            if not all(asked) or set(said) != set(stops) or not all(words in w for w in said.values()):
                bad.append(f'{what}: {said or "nothing stopped"}, asked {asked}')
            if not stops:
                far = [(d, r.w.place(d), r.bus.position(d) / r.w.per[d]['per_mm']) for d in r.bus.chain.d]
                if any(abs(a - b) > 0.1 for _, a, b in far):
                    bad.append(f'{what}: program and axis do not agree on the place at the end: {far}')
            if any(x.rude for x in r.p.last.slaves):
                bad.append(
                    f'{what}: a drive was set up anew while motors were under power, which holds up the whole line'
                )
            return r.t - t0
        finally:
            r.end()

    whole = both('no delay')
    for ms, seed in ((5, 3), (20, 1), (90, 2)):
        rng = random.Random(seed)
        n = [0]

        def late(r, t):
            n[0] += (hit := rng.random() < 1 / 60)
            return ms / 1000 * hit

        took = both(f'delays of {ms} ms', late)
        if took and whole and (took - whole > 0.05) != (ms > 5) or took and took - whole > n[0] * ms / 1000 + 0.1:
            bad.append(f'{n[0]} delays of {ms} ms: {took:.2f} s instead of {whole:.2f} s')
        say(f'{n[0]} delays of {ms} ms: nothing stops, {took or 0:.1f} s instead of {whole or 0:.1f} s')
    once = lambda s: lambda r, t, n=[0]: s if t > 1.0 and not n[0] and not n.__setitem__(0, 1) else 0.0
    both('one delay of 120 ms', once(0.12), ('N04', 'N05'), 'The computer or its network card stood still', 3.0)

    twice = lambda r, t, n=[]: 0.0 if t < 1.0 or len(n) > 1 else n.append(t) or (0.07, -0.07)[len(n) - 1]
    both(
        'two delays of 70 ms, one behind the other',
        twice,
        ('N04', 'N05'),
        'The computer or its network card stood still',
        3.0,
    )

    def drop(cuts):
        def f(r, t):
            L = r.p.last.slaves
            i = next(i for i, x in enumerate(L) if any((n or '').startswith('D1-10') for n in x.names))
            for k, x in enumerate(L):
                x.gone = 1.0 < t < 2.5 and (k == i or cuts and k > i)
            return 0.0

        return f

    both(
        'a drive of N04 falls out and comes back', drop(False), ('N04',), 'It comes back when all machines are stopped'
    )
    r = []
    both('a drive of N04 cuts off those behind it', drop(True), ('N04', 'N05'), 'lost from the bus', 3.0, r.append)
    if 'All drives from D1-10 on are silent' not in (r[0].plant.m['N05'].latch or r[0].plant.m['N05'].fault):
        bad.append(f"N05 does not say which drive cut it off: {r[0].plant.m['N05'].latch}")
    say('late exchanges, a lost drive, a cut line')


def clock_test(bad):
    """The slides of the lathe hang on one line and its work spindle on another. In a gap both have to wait for the same time, or the thread gets a step."""
    import cellbus, odrive

    ring = ethercat.Chain(types.SimpleNamespace(exchange=lambda B: ([], 0)), [])
    can = odrive.Line(types.SimpleNamespace(recv=lambda: [], send=lambda *a: True), [])
    both = cellbus.Drives(ring, can)
    for now in (0.004, 0.008, 0.068, 0.072):
        both.cycle(now)
    if abs(ring.pace - 0.020) > 1e-9 or can.pace != ring.pace:
        bad.append(
            f'after a gap of 60 ms the slides are at {ring.pace:.3f} s and the spindle at {can.pace:.3f} s, both should be at 0.020'
        )


def person_test(bad, say):
    """The bench test with answers that take three seconds. Only the parts with the emergency stop and the first axis: the rest is the same program as in bench.py --test."""
    m = 'N05'
    c, w, _ = world(m)
    i = min(int(r['line']) for r in TAB if r['machine'] == m)
    w.port[i].M[60] = simhw.switch(lambda: w.power)
    D = [d for a in c['machines'][m]['axes'].values() for d in a['drives'] if d in w.dr]
    standin.install(w, ethercat.layout(bench.run_units(D)))
    go = standin.turn(w)
    asked = []

    def ask(kind, *q):
        asked.append(kind)
        time.sleep(3.0 if kind != 'volts' else 0.5)
        if kind == 'volts':
            return q[0]
        if kind in ('stop', 'release'):
            w.power = kind == 'release'
            time.sleep(0.5)
            return True
        return round(w.place(q[0]), 2)

    ends = bench.Bench.axes

    def first(s):  # only the first axis
        n = next(n for n, a in s.c['axes'].items() if a['kind'] == 'servo')
        s.c = dict(
            s.c, axes={n: dict(s.c['axes'][n], limits=[-8.0, 0.0] if s.c['axes'][n]['limits'][1] < 1 else [0.0, 8.0])}
        )
        ends(s)

    bench.Bench.axes = first
    try:
        r = bench.real(m, 'none', f'line{i}', ask=ask, save=False, parts=('modules', 'supplies', 'axes'))
    finally:
        bench.Bench.axes = ends
        go.clear()
    if not r['passed'] or 'release' not in asked:
        bad.append(f'bench test with a slow person: {r["faults"]}')
    say(f'bench test, {len(asked)} questions')


class New:
    """A serial line with one module as it comes from the shop: address 1, 9600 baud."""

    def __init__(s, half=False):
        s.addr, s.baud, s.at = 1, modbus.FAST if half else modbus.NEW, None

    def port(s, baud):
        class P:
            buf = b''

            def flush(p):
                p.buf = b''

            def write(p, q):
                if baud != s.baud or q[0] not in (0, s.addr) or modbus.crc(q[:-2]) != q[-2:]:
                    return
                a, v = int.from_bytes(q[2:4], 'big'), int.from_bytes(q[4:6], 'big')
                r = q[:-2]
                if q[1] == 3 and a == 0x4000:
                    r = bytes([q[0], 3, 2, 0, s.addr])
                elif q[1] == 6 and a == 0x4000:
                    s.addr = v
                elif q[1] == 6 and a == 0x2000 and v in (3, 5):  # the numbers of the maker, written here on their own
                    s.baud = 38400 if v == 3 else 115200
                else:
                    return
                p.buf = r + modbus.crc(r)

            def read(p, n):
                r, p.buf = p.buf[:n], p.buf[n:]
                return r

        return modbus.Line(P())


def number_test(bad):
    for k in range(1, 11):
        q = New(half=k == 10)
        for again in range(2):
            t = modbus.number(q.port, k + 20)
            if (q.addr, q.baud) != (k + 20, modbus.FAST) or again and 'already' not in t:
                bad.append(f'numbering a module: {t}, now {q.addr} at {q.baud}')
    for half in (False, True):  # the line of the motor cell, with its slow temperature controllers
        q = New(half)
        t = modbus.number(q.port, 7, 38400), modbus.number(q.port, 7, 38400)
        if (q.addr, q.baud) != (7, 38400) or 'already' not in t[1]:
            bad.append(f'numbering a module of a slow line: {t}, now {q.addr} at {q.baud}')
    old = [(r['rail'], r['slot'], r['line'], r['address']) for r in TAB]
    if len({(l, a) for _, _, l, a in old}) != len(old) or any(a == '60' for *_, a in old):
        bad.append('two modules with one address, or the address of the safety input given away')


def round_test(bad):
    """An axis at 300 mm/s that runs 15 ms behind is sound, also when a round came late and the next one follows at once. One that stands still is not."""
    import runtime as R

    place = lambda t: 1000 * t * t if t < 0.15 else 22.5 + 300 * (t - 0.15)  # mm, with a ramp of 2000 mm/s2
    for way, rounds in (('even', [0.01]), ('late', [0.019, 0.001]), ('very late', [0.05, 0.001, 0.001, 0.008])):
        for stuck in (False, True):
            m = R.Machine.__new__(R.Machine)
            m.cfg = dict(axes={'A': dict(drives=['d'], per_mm=400.0)})
            m.moving, m.held, m.hand, m.refs, m.was, m.looked_at, t, seen = {'A': 0.0}, [], False, False, {}, set(), 0.0, None  # fmt: skip
            for k in range(60):
                m.dt = rounds[k % len(rounds)]
                t += m.dt if m.dt > 0.002 else 0.0  # the drives get a new place only every few milliseconds
                at = 0.0 if stuck else place(max(0.0, t - 0.015))
                m.bus = types.SimpleNamespace(error=lambda d: '', demand=lambda d: place(t) * 400, position=lambda d: at * 400)  # fmt: skip
                if m.fault_now() and seen is None:
                    seen = t
            if stuck != (seen is not None) or stuck and seen > 0.12:
                bad.append(f'rounds {way}, axis {"stuck" if stuck else "sound"}: lag reported {"never" if seen is None else f"after {seen:.3f} s"}')  # fmt: skip


def main():
    bad = []
    t = time.monotonic()
    say = lambda *x: print(f'   {time.monotonic() - t:5.1f} s', *x, flush=True)
    number_test(bad)
    say('modules numbered')
    round_test(bad)
    clock_test(bad)
    say('late rounds')
    gap_test(bad, say)
    for k in range(
        3
    ):  # real time: a computer that is busy with something else makes gaps of its own, and says nothing about the program then
        more = []
        gap = line_test(more, say)
        if not more or gap < GAP or k == 2:
            break
        say(f'this computer stood still for {1000 * gap:.0f} ms by itself. Once more')
    if more and gap >= GAP:
        more.append(
            f'NOT JUDGED: this computer stood still for {1000 * gap:.0f} ms, three times out of three. Run it alone. When it stays so, the program itself makes the gap'
        )
    bad += more
    person_test(bad, say)
    print(
        f'way to real hardware through stand-ins: {time.monotonic() - t:.0f} s | wrong {len(bad)}',
        *bad,
        sep='\n   ' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
