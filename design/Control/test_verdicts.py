"""Meters on simulated relays, inputs and wires, with good and bad parts and with faults of the meter itself; then whole move lists with cameras and meters, where a bad part, a blurred picture or a dead camera must stop the machine before its next move."""

import json, csv, math, pathlib, random, struct, sys, time, threading, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import numpy as np, runtime as R, simhw, registers, instruments as I, eyes as EY, recipes

CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
[
    recipes.short(c) for c in CFG['machines'].values()
]  # little heat and short waits here, test_process.py runs the real ones
TAB = list(csv.DictReader(open(H / 'address.csv', encoding='utf-8')))
one = lambda m: dict(machines={m: CFG['machines'][m]}, interlocks=[])
MAP = {'LC3': dict(fc=4, form='int32 hi', places=[0, 2, 4, 6])}


class Bridge(simhw.SimModule):
    def __init__(s):
        super().__init__('AI8')
        s.kind = 'LC3'
        s.count = lambda c: 0

    def answer(s, fc, b):
        a, n = struct.unpack('>HH', b[:4])
        w = struct.unpack('>8H', b''.join(struct.pack('>i', int(s.count(c))) for c in range(4)))
        return (fc, struct.pack(f'>B{n}H', 2 * n, *w[a : a + n])) if fc == 4 and a + n <= 8 else (fc | 0x80, b'\2')


def rig(m, rng, **k):
    registers.known = lambda: MAP
    w, b = None, None
    w0 = simhw.World.__init__

    def init(s, cfg, table, rng, **q):
        w0(s, cfg, table, rng, **q)
        for r in table:
            if r['machine'] == m and r['module'] == 'LC3':
                x = Bridge()
                s.M[m, '', r['slot']] = x
                s.port.setdefault(int(r['line']), simhw.SimPort({}, rng)).M[int(r['address'])] = x

    simhw.World.__init__ = init
    try:
        return simhw.rig(one(m), TAB, rng, drop=0.002, spoil=0.002, **k)
    finally:
        simhw.World.__init__ = w0


class Part:
    """Wires between the probes: (a, b) -> ohm. Relays: stuck (always closed), dead (never closes). leak: probe -> ohm to 0 V."""

    def __init__(s, w, sc, net, rng, stuck=(), dead=(), leak=None, supply=5.0, drift=1.0):
        s.w, s.sc, s.net, s.rng, s.stuck, s.dead, s.leak, s.supply, s.drift = (
            w,
            sc,
            net,
            rng,
            set(stuck),
            set(dead),
            leak or {},
            supply,
            drift,
        )
        M = w.M
        m = sc.m
        s.M = {sl: M[m, '', str(sl)] for sl, _ in sc.all}
        q = M[m, '', str(sc.v1[0])]
        old = q.ana
        q.ana = lambda i: s.volt(i + 1) if (sc.v1[0], i + 1) in (sc.v1, sc.v2) else old(i)

    def closed(s, r):
        q = s.M[r[0]]
        q.tick()
        return r in s.stuck or r not in s.dead and q.coil[r[1] - 1]

    def volt(s, ch):
        sc = s.sc
        n = 2 + 32
        G = np.zeros((n, n))
        J = np.zeros(n)
        off = (
            0 if not (set(sc.src) & set(sc.ret)) or sc.m != 'C-Passive-scanner' else 16
        )  # nodes: source rail, return rail, probes

        def g(a, b, r):
            for i, j in ((a, b), (b, a)):
                if i is not None:
                    G[i, i] += 1 / r
                if i is not None and j is not None:
                    G[i, j] -= 1 / r

        for i in range(n):
            G[i, i] += 1e-9
        G[0, 0] += 1 / 220
        J[0] += s.supply / 220
        g(0, None, 10e3)
        g(1, None, 10.0 * s.drift)
        [g(0, 2 + p, 0.1) for p, r in sc.src.items() if s.closed(r)]
        [g(1, 2 + off + p, 0.1) for p, r in sc.ret.items() if s.closed(r)]
        [g(0, 1, max(o, 0.1) * s.drift) for r, o in sc.ref.values() if s.closed(r)]
        [g(2 + a, 2 + off + b, o) for (a, b), o in s.net.items()]
        [g(2 + p, None, o) for p, o in s.leak.items()]
        v = np.linalg.solve(G, J)
        return 1000 * v[0 if (sc.v1[1]) == ch else 1] + s.rng.gauss(0, 1.5)


def run(b, gen, mods, most=120.0):
    b.quick |= mods
    t0 = b.now
    while b.now - t0 < most:
        try:
            next(gen)
        except StopIteration as e:
            return e.value, b.now - t0
        b.step(R.TICK)
    return dict(ok=None, value=None, why='never ends'), most


def meter(a):
    m, case = a
    rng = random.Random(str(a))
    w, b = rig(m, rng)
    M = I.meters(b, dict(loop=0.001))
    q = M[m]
    bad = []
    say = lambda *x: bad.append((m, case, *x))
    if m == 'E-Harness':
        r = dict(good=12.4, high=25.0, broken=1e7, short=1.0)[case]
        sw = w.M[m, '', str(q.switch[0])]
        w.M[m, '', str(q.read[0])].count = lambda c: (
            rng.gauss(4000, 60) + (min(r, 20000.0) * 1000 * (r < 1e6 or 1) if sw.coil[q.switch[1] - 1] else 0)
            if c == q.read[1] - 1
            else 0
        )
        v, t = run(b, I.program(M, m, 'loop'), q.mods())
        [b.step(0.01) for _ in range(40)]
        if v['ok'] is not (case == 'good'):
            say(v)
        if sw.coil[q.switch[1] - 1]:
            say('current stays on')
        return m, case, t, bad
    if m == 'C-Passive-scanner':
        want = [tuple(p) for p in EY.references()['contact map'][m]]  # the map of the board that the line makes
        dut = {p: 0.4 + 0.2 * i for i, p in enumerate(want)}
        other = (1, 3)
    else:
        want = [(0, 1), (0, 2), (1, 2), (4, 9), (10, 15)]
        dut = {(0, 1): 0.3, (1, 2): 0.3, (4, 9): 0.5, (10, 15): 0.2}
        other = (3, 7)
    k = {}
    expect = False
    if case == 'good':
        expect = True
    if case == 'open':
        dut.pop(want[-1])
    if case == 'joined':
        dut[other] = 0.5
    if case == 'poor contact':
        dut[want[-1]] = 60.0
    if case == 'weak path':
        dut[other] = 3000.0
    if case == 'relay stuck':
        k['stuck'] = [q.src[want[0][0]], q.ret[want[0][1]]]
        expect = None
    if case == 'relay dead':
        k['dead'] = [q.src[want[-1][0]]]
        expect = None if m == 'E-Distribution' else False
    if case == 'supply lost':
        k['supply'] = 0.0
        expect = None
    if case == 'leak':
        k['leak'] = {want[0][0]: 60.0}
        expect = None
    p = Part(w, q, dut, rng, **k)
    v, t = run(b, I.program(M, m, 'contact map', want), q.mods())
    if v['ok'] is not expect:
        say(v)
    [b.step(0.01) for _ in range(60)]
    if any(any(x.coil) for x in p.M.values()):
        say('relays stay closed')
    if m == 'C-Passive-scanner' and case in ('good', 'supply lost'):
        v, t2 = run(b, I.program(M, m, 'reference'), q.mods())
        if v['ok'] is not (True if case == 'good' else None):
            say('reference', v)
        if case == 'good':
            p.drift = 1.3
            v, _ = run(b, I.program(M, m, 'reference'), q.mods())
            if v['ok'] is True:
                say('drift not noticed', v)
    return m, case, t, bad


def whole(a):
    """One move list with cameras. The pictures are the made-up ones of test_vision.py."""
    m, case = a
    import test_vision as V, vision
    from sim import SimBus

    T = vision.table()
    c = one(m)
    b = SimBus(c)
    bad = []
    say = lambda *x: bad.append((m, case, *x))
    L = [
        q
        for k in sorted(c['machines'][m]['looks']['nominal'], key=int)
        for q in c['machines'][m]['looks']['nominal'][k]
    ]
    hit = len(L) // 2
    count = [0]

    class Fake(EY.Eyes):
        def __init__(s):
            s.bus = b
            s.table = T
            s.want = lambda *k: 'x'
            s.pool = F.ThreadPoolExecutor(2)
            s.on = []
            s.meter = {}

        def _shot(s, m, q, want):
            i = count[0]
            count[0] += 1
            now = i >= hit
            if case == 'camera dead' and now:
                raise OSError('no picture')
            if case == 'blurred once' and i == hit:
                return dict(ok=None, value=None, why='blurred')
            if case == 'blurred' and now:
                return dict(ok=None, value=None, why='blurred')
            if case == 'camera hangs' and now:
                time.sleep(1.5)
            val = 1.0
            if q.get('aim'):  # a mark that lies where it should: the picture shows how far the axes stand from there
                at = {**x.plan, **dict(x.out)}
                pos = (
                    lambda n: b.position(c['machines'][m]['axes'][n]['drives'][0])
                    / c['machines'][m]['axes'][n]['per_mm']
                )
                val = [
                    pos(n) - at[n] + (3 * q['aim']['reach'] if case == 'bad part' and now else 0.0)
                    for n in q['aim']['axes']
                ]
                if q['aim']['how'] == 'part':
                    val.append(pos(q['aim']['turn']))
            return dict(
                ok=not (case == 'bad part' and now), value=val, why='too large' if case == 'bad part' and now else ''
            )

    old = EY.SHOT
    EY.SHOT = 0.3 if case == 'camera hangs' else 8.0
    e = Fake()
    if case == 'not taught':
        e.want = lambda *k: None
    P = R.Plant(c, b, eyes=e)
    x = P.m[m]
    import aims

    know = {}
    for k, v in x.cfg['looks']['nominal'].items():
        for q in (q for q in v if q.get('aim')):
            at = x.planned('nominal', int(k))
            know[f'{m}|{q["check"]}'] = dict(
                J=[[1.0, 0.0], [0.0, 1.0]], zero=[0.0, 0.0], way=1, at=[at[n] for n in q['aim']['axes']]
            )
    x.aim = aims.Aim(x.cfg, know, lambda *a_: None, [], m)
    [P.tick() for _ in range(40)]
    x.reset = True
    P.tick()
    x.start = True
    [P.tick() for _ in range(60)]
    if not P.ask(m, 'nominal'):
        say('job refused', x.state, x.fault)
    n = 0
    while x.job and x.state not in ('FAULT', 'NEED_PERSON', 'SAFE_OFF', 'STANDBY') and n < 40000:
        P.tick(0.05 if x.asking is None else 0.01)
        n += 1
        if x.asking is not None:
            time.sleep(0.0005)
    notes = [r for r in P.j.lines if 'check' in r]
    fine = case in ('good', 'blurred once')
    if fine and (x.state != 'READY' or len([r for r in notes if r['ok'] is True]) != len(L)):
        say('good part does not get through', x.state, x.latch, len(notes), len(L))
    if not fine:
        k = x.k
        at = {d: b.position(d) for a_ in x.cfg['axes'].values() for d in a_['drives']}
        [P.tick() for _ in range(150)]
        if case == 'not taught' and not any(
            q['by'] == 'camera' and T[m, q['camera'], q['check']]['tool'] in EY.NEED for q in L
        ):
            pass
        elif x.state != 'FAULT' or not x.latch:
            say('goes on', x.state, x.latch)
        elif any(abs(b.position(d) - v) > 1e-6 for d, v in at.items()):
            say('moves after the refusal')
        elif case in ('blurred', 'camera dead') and count[0] != hit + 3:
            say('tries', count[0] - hit)
    EY.SHOT = old
    e.pool.shutdown(wait=False)
    return m, case, n * 0.05, bad


def coolant(case):
    """N15 stands connected until it is released. The sockets may only part when both pressures are gone."""
    w, b = rig('N15', random.Random(case))
    P = R.Plant(one('N15'), b)
    x = P.m['N15']
    bad = []
    q = x.cfg['serve']['nominal']['8']
    coil = lambda k: w.M['N15', '', q[k][0]].coil[q[k][1] - 9]

    def until(f, sec):
        t = 0.0
        while t < sec:
            P.tick()
            t += R.TICK
            if f():
                return True
        return False

    until(lambda: False, 0.4)
    x.reset = True
    until(lambda: x.state == 'STANDBY', 9.0)
    x.start = True
    until(lambda: x.state == 'READY', 5.0)
    P.ask('N15', 'nominal')
    pr = {((('N15', '', p[0])), p[1] - 1) for p in q['pressure']}
    if not until(lambda: x.serving and coil('first') and coil('last'), 90.0):
        return [('N15', case, 'valves do not open', x.state, x.latch)]
    [w.press.__setitem__(p, 9000) for p in pr]
    if until(lambda: x.k != 8 or not coil('first'), 5.0):
        bad.append(('N15', case, 'goes on without being released'))
    if case == 'stop':
        w.power = False
        until(lambda: False, 1.0)
        return bad + ([('N15', case, 'valves stay open')] if coil('first') or coil('last') else [])
    x.release = True
    until(lambda: not coil('first'), 3.0)
    if case == 'good':
        if until(lambda: not coil('last') or x.k != 8, 5.0):
            bad.append(('N15', case, 'return closes under pressure'))
        [w.press.__setitem__(p, 4050) for p in pr]
        if not until(lambda: x.state == 'READY' and not x.job, 90.0):
            bad.append(('N15', case, 'does not finish', x.state, x.latch))
    else:
        if case == 'wire off':
            w.press[sorted(pr)[0]] = 0
        if not until(lambda: x.state == 'FAULT', 70.0) or x.k != 8:
            bad.append(('N15', case, 'not noticed', x.state, x.k))
    until(lambda: False, 0.5)
    return bad + ([('N15', case, 'valves stay open at the end')] if coil('first') or coil('last') else [])


class Usb:
    """Stand-in for the video driver of a computer with seven equal cameras on one hub. An open camera takes its share of the 480 Mbit/s whether somebody wants pictures or not, as real ones do; when more is
    asked for than the hub can carry, pictures get lost."""

    CAP = 0.8 * 480e6 * 0.8  # bit/s that are left for pictures
    on, most, lost, lock = [], 0, 0, threading.Lock()

    def __init__(s, dev, how=0):
        s.dev, s.p, s.n, s.old = int(dev), {}, 0, 0
        with Usb.lock:
            Usb.on.append(s)
            Usb.most = max(Usb.most, len(Usb.on))

    def isOpened(s):
        return s.dev < 7

    def set(s, k, v):
        s.p[k] = v
        return True

    def need(s):
        import cv2

        w, h = (int(s.p.get(k, 640)) for k in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
        return (
            w * h * (1.6 if s.p.get(cv2.CAP_PROP_FOURCC) == cv2.VideoWriter_fourcc(*'MJPG') else 16) * 5
        )  # five pictures a second

    def grab(s):
        s.n += 1
        time.sleep(0.001)
        with Usb.lock:
            ok = sum(o.need() for o in Usb.on) <= s.CAP
            Usb.lost += not ok
        return ok

    def read(s):
        import cv2

        if not s.grab():
            return False, None
        im = np.full(
            (int(s.p[cv2.CAP_PROP_FRAME_HEIGHT]), int(s.p[cv2.CAP_PROP_FRAME_WIDTH]), 3), 10 * s.dev + 5, np.uint8
        )
        im[:8, :8] = s.n
        return True, im

    def release(s):
        with Usb.lock:
            if s in Usb.on:
                Usb.on.remove(s)


def pictures(spoil=''):
    """camera.py and eyes.http over a real connection: seven cameras on one hub, all asked at once. Each gives its own picture, none gets lost, one is open at a time, and the fourth picture of the driver comes."""
    import camera, cv2

    old = cv2.VideoCapture, camera.START, camera.Hub.take
    cv2.VideoCapture, camera.START = Usb, 0.0
    Usb.on, Usb.most, Usb.lost = [], 0, 0
    if spoil == 'all stay open':

        def take(s, cam):
            cam.c = cam.c or cam.open()
            return cam.read()

        camera.Hub.take = take
    if spoil == 'not compressed':
        Usb.CAP = 200e6  # two computers may still share a hub
        camera_open = camera.Cam._open
        camera.Cam._open = lambda s: (c := camera_open(s), c.p.pop(cv2.CAP_PROP_FOURCC))[0]
    cams = {f'c{i}': camera.Cam(str(i), '100') for i in range(8)}
    s = camera.server(cams, 0, lambda i: None)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    u = f'http://127.0.0.1:{s.server_address[1]}'
    g = EY.http({(f'c{i}', ''): u for i in range(9)})
    bad = []

    def ask(i, check='x'):
        try:
            r = g(f'c{i}', '', check, 1)
            return i, r
        except OSError as e:
            return i, e

    old_name, EY.name = EY.name, lambda m, *k: m
    try:
        with F.ThreadPoolExecutor(7) as ex:
            for i, im in ex.map(ask, [i for _ in range(2) for i in range(7)]):
                if not isinstance(im, np.ndarray) or im.shape != (1944, 2592, 3) or im[100, 100, 0] != 10 * i + 5:
                    bad.append(('camera', i, 'its picture is lost', str(im)[:60]))
                elif im[0, 0, 0] < 4:
                    bad.append(('old picture', int(im[0, 0, 0])))
        if Usb.most > 1:
            bad.append((Usb.most, 'cameras open at the same time'))
        if Usb.lost:
            bad.append((Usb.lost, 'pictures lost on the hub'))
        if not spoil:
            if len(ask(3, 'paste')[1]) != 4:
                bad.append('four pictures wanted')
            if not isinstance(ask(7)[1], OSError) or not isinstance(ask(8)[1], OSError):
                bad.append('a camera that is not there gives a picture')
            if not isinstance(ask(2)[1], np.ndarray):
                bad.append('no picture after a camera that was not there')
    finally:
        EY.name = old_name
        if spoil == 'not compressed':
            camera.Cam._open, Usb.CAP = camera_open, 0.8 * 480e6 * 0.8
        cv2.VideoCapture, camera.START, camera.Hub.take = old
        camera.HUB.now = None
        s.shutdown()
        s.server_close()
    return bad


def go(a):
    return ('N15', a[1], 0.0, coolant(a[1])) if a[0] == 'coolant' else meter(a[1:]) if a[0] == 'meter' else whole(a[1:])


def main():
    t0 = time.time()
    J = [('meter', 'E-Harness', c) for c in ('good', 'high', 'broken', 'short')] + [
        ('meter', m, c)
        for m in ('E-Distribution', 'C-Passive-scanner')
        for c in (
            'good',
            'open',
            'joined',
            'poor contact',
            'weak path',
            'relay stuck',
            'relay dead',
            'supply lost',
            'leak',
        )
    ]
    cams = [
        m
        for m, c in CFG['machines'].items()
        if c.get('looks', {}).get('nominal')
        and all(q['by'] == 'camera' for L in c['looks']['nominal'].values() for q in L)
    ]
    J += [
        ('whole', m, c)
        for m in cams
        for c in ('good', 'bad part', 'blurred once', 'blurred', 'camera dead', 'camera hangs', 'not taught')
    ]
    J += [('coolant', c) for c in ('good', 'stop', 'blocked', 'wire off')]
    with F.ProcessPoolExecutor(10) as ex:
        O = list(ex.map(go, J))
    bad = [b for o in O for b in o[3]] + pictures()
    bad += [('hub', x, 'is not noticed') for x in ('all stay open', 'not compressed') if not pictures(x)]
    [print('  ', *b) for b in bad[:20]]
    tm = {o[0]: round(o[2], 1) for j, o in zip(J, O) if j[0] == 'meter' and o[1] == 'good'}
    print(
        f"verdicts: {sum(j[0] == 'meter' for j in J)} runs of the meters, {len(cams)} machines with cameras in {sum(j[0] == 'whole' for j in J)} runs, 4 runs of the coolant station, seven cameras on one hub | seconds for one good part {tm} | wrong {len(bad)} | {time.time() - t0:.0f} s"
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
