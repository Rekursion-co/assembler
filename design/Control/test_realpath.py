"""Runs the part of the program that talks to real hardware, through stand-ins for the packages pysoem and serial (standin.py), in real time.
Two machines alone on the full line of 56 drives: first start, a job, a drive that drops out, an adapter that is pulled, an emergency stop with drives that need long to start, two swapped drives,
new modules that get their address, and the bench test with a person who takes his time. What it cannot show: whether the real drives and modules behave as their manuals say.
"""

import json, pathlib, random, sys, tempfile, threading, time, types

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import bench, bus as B, ethercat, modbus, run, simhw, standin

CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
TAB = B.rd(H / 'address.csv')


def world(*M, seed=3):
    c = dict(machines={m: dict(CFG['machines'][m], serve={}) for m in M}, interlocks=[])
    T = [r for r in TAB if r['machine'] in M]
    w = simhw.World(c, T, random.Random(seed), drop=0.002, spoil=0.002)
    own = min(i for i in range(1, 9) if i not in w.port)  # a line with nothing on it but the safety input
    w.port[own] = simhw.SimPort({60: simhw.switch(lambda: w.power)}, random.Random(5), 0.002, 0.002)
    return c, w, own


def site(own):
    return dict(
        run.SITE,
        lines={str(i): f'line{i}' for i in range(1, 9)},
        safety=dict(line=own, address=60, channel=1),
        ethercat_card='none',
    )


def line_test(bad, say):
    m = 'N04'
    c, w, own = world(m, 'N05')
    line = ethercat.layout(ethercat.listed())
    boot = [0.0]
    p, S = standin.install(w, line, lambda: boot[0])
    go = standin.turn(w)
    ok = lambda v, t: v or (bad.append(t), say('wrong: ' + t, x.state, x.latch or x.fault, f.bus.err))
    f = run.Factory(c, site(own), [m, 'N05'], cal=w.cal(), learned={}, journal=tempfile.mkdtemp() + '/j', page=0)
    x, y = f.plant.m[m], f.plant.m['N05']
    T = threading.Thread(target=f.run, daemon=True)
    T.start()

    def until(g, sec):
        t = time.monotonic()
        while time.monotonic() - t < sec:
            if g():
                return True
            time.sleep(0.01)
        return False

    def up(sec=4.0):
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
        if '3: 9' not in str(e):
            bad.append(f'swapped drives: {e}')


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
    say('late rounds')
    line_test(bad, say)
    person_test(bad, say)
    print(
        f'way to real hardware through stand-ins: {time.monotonic() - t:.0f} s | wrong {len(bad)}',
        *bad,
        sep='\n   ' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
