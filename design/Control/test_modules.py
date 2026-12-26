"""Do the added machines work with the real control program? A made-up board with one part for every lane and pocket is built and tested by N21 on simulated drives.
Then the real boards of electronics/. The parts lie beside their places, the board lies turned and shifted, and the cameras are mounted any way round. Every part has to end where the drawing wants it.
Then faults are planted, and each has to stop the machine. python test_modules.py"""

import copy, importlib.util, json, math, pathlib, random, sys, tempfile

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import aims, line, modules
from runtime import Plant, TICK
from sim import SimBus

ROOM = 0.06  # mm: farthest a part may end beside its place. The other causes stand in Modules/N21/accuracy.csv
turned = lambda v, deg: aims.spin(v, math.radians(deg))


def load(name):
    s = importlib.util.spec_from_file_location(f'n21_{name}', H.parent / f'Modules/N21/src/{name}.py')
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


J, loader = load('jobs'), load('loader')


def board():
    """One part from each lane and each pocket, near the corners and in the middle."""
    F = [
        ('L1', 6.4, 6.4, 1.0, '505'),
        ('L2', 10.0, 10.0, 1.6, '505'),
        ('L3', 7.0, 12.0, 4.5, '506'),
        ('L4', 13.0, 13.0, 14.0, '508'),
        ('L5', 12.0, 12.0, 1.6, '506'),
        ('L6', 24.0, 9.0, 10.0, '508'),
        ('P1', 25.0, 9.0, 10.0, '508'),
        ('P1', 25.0, 9.0, 10.0, '508'),
        ('P2', 13.0, 10.0, 21.0, '508'),
        ('P4', 9.0, 25.0, 10.0, '506'),
    ]
    X = [(-55, 42), (-50, -42), (0, 0), (65, 40), (60, -40), (30, 20), (30, -20), (-20, 30), (-20, -30), (68, 0)]
    keys = 'feeder long_mm wide_mm high_mm nozzle'.split()
    return [
        dict(zip(keys, f), ref=f'U{i}', part='', x_mm=x, y_mm=y, turn_deg=t, gram=2.0, load='1', pitch_mm=16.0)
        for i, (f, (x, y), t) in enumerate(zip(F, X, (0, 90, 180, 270, 0, 90, 0, 180, 90, 45)))
    ]


def plan(parts):
    L = [J.place('demo', '1', parts), J.test('demo')]
    return dict(machines=dict(N21=J.machine(L)), interlocks=[])


class World:
    """Where board and parts really are, and what the cameras of N21 show of it. Directions of the axes X and Y."""

    def __init__(s, bus, cfg, parts, rng, still=False):
        s.bus, s.c, s.parts, s.rng = bus, cfg['machines']['N21'], sorted(parts, key=lambda p: p['nozzle']), rng
        far = 0.0 if still else 1.0
        s.shift = [far * rng.uniform(-0.5, 0.5) for _ in 'xy']  # board on its cart
        s.turn = far * rng.uniform(-0.25, 0.25)
        s.eye = {
            c: ([rng.uniform(-0.3, 0.3) for _ in 'xy'], rng.choice((0, 90, 180, 270)) + rng.uniform(-2, 2), m)
            for c, m in (('camera down', 1), ('camera up', -1))
        }
        s.hang = [([far * rng.uniform(-0.4, 0.4) for _ in 'xy'], far * rng.uniform(-4, 4)) for _ in parts]
        s.end, s.asked, s.spoil = [], [], None

    def at(s, a):
        q = s.c['axes'][a]
        return s.bus.position(q['drives'][0]) / q['per_mm']

    def show(s, camera, v):
        off, rot, mirror = s.eye[camera]
        v = turned([v[0] + off[0], v[1] + off[1]], rot)
        return [v[0] + s.rng.gauss(0, 0.004), mirror * v[1] + s.rng.gauss(0, 0.004)]

    def real(s, x, y):
        """A point of the drawing of the board, where it really is."""
        v = turned([x, y], s.turn)
        return [v[0] + s.shift[0], v[1] + s.shift[1]]

    def ask(s, m, q, expect=None):
        s.asked.append(q['check'])
        p = [s.at(J.X) + J.PARK[0], s.at(J.Y) + J.PARK[1]]
        if s.spoil == q['check']:
            return dict(ok=False, value=None, why='planted')
        if q['check'] in ('glass mark', 'board test'):
            return dict(ok=True, value=(0.0, 0.0), why='')
        if q['check'] == 'board mark':
            w = s.real(*J.on_board(*J.MARKS[q['nr'] - 1]))
            v = s.show('camera down', [w[i] - p[i] - J.DOWN[i] for i in (0, 1)])
            return dict(ok=True, value=tuple(v), why='')
        # the part hangs beside the nozzle and turns with it
        i = q['nr'] - 1
        t, up = s.at(J.R), J.PLACES['camera up']
        v = turned(s.hang[i][0], t)
        w = s.show('camera up', [p[k] + v[k] - up[k] for k in (0, 1)])
        off, rot, mirror = s.eye['camera up']
        a = math.radians(t + s.hang[i][1] + (0.0 if s.parts[i]['long_mm'] >= s.parts[i]['wide_mm'] else 90.0) + rot)
        long = math.degrees(math.atan2(mirror * math.sin(a), math.cos(a))) % 180.0
        return dict(ok=True, value=(*w, long), why='')

    def answer(s, k):
        return k

    def cancel(s, k):
        pass

    def tick(s):
        pass

    def put(s):
        """The valve has let go: here the part lies now, and how far that is from where its pads are."""
        i = len(s.end)
        t = s.at(J.R)
        v = turned(s.hang[i][0], t)
        p = s.parts[i]
        want = s.real(*J.on_board(p['x_mm'], p['y_mm']))
        d = math.dist([s.at(J.X) + J.PARK[0] + v[0], s.at(J.Y) + J.PARK[1] + v[1]], want)
        w = t + s.hang[i][1] - (p['turn_deg'] + 90.0 + s.turn)
        high = s.at(J.Z) + J.PARK[2] - J.BOARD - p['high_mm']
        s.end.append((d, abs((w + 180) % 360 - 180), high))


def known(w):
    """What teaching with a test piece would have found: how this camera shows the axes and where the nozzle is in its picture."""
    out = {}
    for c, k in (('camera down', 'board mark'), ('camera up', 'part turn')):
        off, rot, m = w.eye[c]
        see = lambda v: (lambda u: [u[0], m * u[1]])(turned(v, rot))
        sign = -1 if c == 'camera down' else 1
        out[f'N21|{k}'] = dict(J=[see([sign, 0.0]), see([0.0, sign])], zero=see(off), seen=[])
    up = J.PLACES['camera up']
    out['N21|part turn'].update(way=1, at=[up[0] - J.PARK[0], up[1] - J.PARK[1]])
    return out


def run(seed, spoil=None, still=False, break_=None, parts=None):
    """The whole placing job and the test. Gives the machine and what became of the parts."""
    rng = random.Random(seed)
    parts = parts or board()
    c = plan(parts)
    if break_:
        break_(c)
    bus = SimBus(c)
    w = World(bus, c, parts, rng, still)
    P = Plant(c, bus, None, None, w)
    m = P.m['N21']
    m.aim.J, m.aim.keep = known(w), lambda *a: None
    w.spoil = spoil
    old = bus.write

    def write(a, v):
        if a[1:] == J.OUT['vacuum'] and v == 'off' and bus.outs.get(a) == 'on':
            w.put()
        old(a, v)

    bus.write = write
    [P.tick() for _ in range(40)]
    m.reset = True
    P.tick()
    m.start = True
    [P.tick() for _ in range(60)]
    t = {}
    for job in c['machines']['N21']['products']:
        assert P.ask('N21', job), (job, m.state, m.fault)
        n = 0
        while m.job and m.state in ('READY', 'RUN') and n < 400000:
            P.tick(TICK)
            n += 1
        t[job] = n * TICK
        if m.fault:
            break
    return m, w, t


def carried():
    """N18 stands still at the right place at each of its five stops, and it ends at home."""
    way, stops = J.carrier()
    at, bad = {}, []
    want = dict(print=(-970, -24), small=(0, 0), big=(-970, -24), oven=(0, -24), test=(-970, -24))
    for i, q in enumerate(way):
        at.update(q['to'])
        for s, k in stops.items():
            if k == i + 1 and (at.get('N18/X1', 0.0), at.get('N18/Z4', 0.0)) != want[s]:
                bad.append(f'N18 stands at {at} for {s}')
    if any(abs(at.get(a, 0.0)) > 0.01 for a in ('N18/X1', 'N18/Z2', 'N18/Z3', 'N18/Z4', 'N18/Z5')):
        bad.append('N18 does not end at home')
    return bad


class Later:
    """Answers after two seconds of the simulated clock, or never. A real thread would race against a clock that runs faster than the day."""

    def __init__(s, bus):
        s.bus = bus

    def submit(s, ask, what):
        s.t0, s.give = s.bus.now, ask(what)
        return s

    def done(s):
        return s.give is not None and s.bus.now - s.t0 > 2.0

    def result(s):
        return s.give


class Now(Later):
    """The same without any waiting."""

    def done(s):
        return True


def tester():
    """The board test reads its steps, stops at the first wrong value and always takes the power away."""
    c = plan(board())
    bad = []
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / 'electronics/demo'
        f.mkdir(parents=True)
        (f / 'tests.csv').write_text(
            'step,kind,what,low,high\n24 V on,on,logic,,\nwait,wait,0.5,,\n3.3 V,volts,2,3.2,3.4\nprogram,load,demo.elf,,\nsum,ask,sum,1,1\noff,off,logic,,\n'
        )
        old, modules.B = modules.B, pathlib.Path(d) / 'design'
        for name, volt, answer, want in (
            ('good', 3300.0, dict(ok=True, value=1), True),
            ('3.3 V missing', 0.0, dict(ok=True, value=1), False),
            ('program not taken', 3300.0, dict(ok=False, why='no chip'), False),
            ('wrong sum', 3300.0, dict(ok=True, value=0), False),
            ('loader silent', 3300.0, None, None),
        ):
            bus = SimBus(c)
            bus.cfg = c  # as the real one
            bus.shows['N21', '4', 2] = volt
            t = modules.Tester(bus, 'N21', '', lambda q, a=answer: a)
            t.pool = Later(bus)
            g, out = t.program('demo'), None
            while out is None:
                try:
                    next(g)
                    bus.step(TICK)
                except StopIteration as e:
                    out = e.value
            if out['ok'] is not want:
                bad.append(f'board test, {name}: {out}')
            if bus.outs.get(('N21', *J.OUT['logic'])) != 'off':
                bad.append(f'board test, {name}: the power stays on')
        modules.B = old
    return bad


def real():
    """The boards of electronics/, each filling of lanes once. Gives what is wrong, how many parts were placed and the farthest one."""
    bad, n, far = [], 0, 0.0
    number = ('x_mm', 'y_mm', 'turn_deg', 'long_mm', 'wide_mm', 'high_mm', 'gram')
    for name, rows in J.boards().items():
        rows = [r | {k: float(r[k]) for k in number} for r in rows]
        for load in sorted({r['load'] for r in rows}):
            parts = [r for r in rows if r['load'] == load]
            m, w, _ = run(11, parts=parts)
            out = max((e[0] for e in w.end), default=9.0)
            n, far = n + len(w.end), max(far, out)
            if (
                m.fault
                or len(w.end) != len(parts)
                or out > ROOM
                or any(e[1] > 0.3 or abs(e[2] + J.PRESS) > 0.05 for e in w.end)
            ):
                bad.append(f'{name} {load}: {len(w.end)} of {len(parts)} parts, farthest {out:.3f} mm, {m.fault}')
    return bad, n, far


def plans():
    """Every test plan of electronics/ once, with a loader that knows only what loader.json knows, and with good answers. Then with one value after the other too low, in the last piece that has it."""
    c = plan(board())
    bad, n = [], 0
    chips = loader.Loader()
    for name, rows in J.tests().items():
        q = chips.table(name.partition('_')[0])
        want = [r for r in rows if r['kind'] in ('volts', 'ask')]
        left = {}  # what the last program has to have said of each chip

        def answer(text, low=None):
            k, _, rest = text.partition('?')
            p = dict(x.split('=', 1) for x in rest.split('&'))
            what, pad = chips.split(q, p['board'], p['what'])
            if k == 'load':
                left[pad] = what
                return dict(ok=bool(loader.FILE.fullmatch(what)), why=f'no program {what}')
            if what not in q['values'] or pad not in left:
                return dict(ok=False, why=f'no value {what}')
            r = next(r for r in want if r['what'] == p['what'] and r['kind'] == 'ask')
            return dict(ok=True, value=float(r['low']) - 1 if r is low else (float(r['low']) + float(r['high'])) / 2)

        for low in [None, *{(r['kind'], r['what'].partition('@')[0]): r for r in want}.values()]:
            bus = SimBus(c)
            bus.cfg = c  # as the real one
            left.clear()
            t = modules.Tester(bus, 'N21', '', lambda text, low=low: answer(text, low))
            meter, wait = iter([r for r in want if r['kind'] == 'volts']), t.fresh

            def fresh(slot, bus=bus, meter=meter, wait=wait, low=low):
                r = next(meter)  # one input may be asked twice, with the supply off and on
                bus.shows['N21', '4', int(r['what'])] = (
                    1000 * float(r['low']) - 50 if r is low else 500 * (float(r['low']) + float(r['high']))
                )
                yield from wait(slot)

            t.fresh = fresh
            t.pool = Now(bus)
            g, out = t.program(name), None
            while out is None:
                try:
                    next(g)
                    bus.step(TICK)
                except StopIteration as e:
                    out = e.value
            n += 1
            if out['ok'] is not (low is None):
                bad.append(f'{name}: {out["why"] or "a value that is too low passes: " + low["step"]}')
            if t.on or 'on' in {bus.outs.get(('N21', *J.OUT[k])) for k in ('logic', 'motor')}:
                bad.append(f'{name}: the power stays on')
            if low is None and any('test' in w for w in left.values()):
                bad.append(f'{name}: a chip keeps its test program')
            if low is None and q.get('places') and set(left) != set(q['places'].values()):
                bad.append(f'{name}: {len(left)} of {len(q["places"])} pieces get a program')
    return bad, n


def joined():
    """The plan of N21 beside that of the line: no axis, drive or address twice, and every job of a board has its places."""
    P = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    before = {d for c in P['machines'].values() for a in c['axes'].values() for d in a['drives']}
    modules.join(P, ['N21'])
    c, bad = P['machines']['N21'], []
    mine = [d for a in c['axes'].values() for d in a['drives']]
    if set(mine) & before or len(set(mine)) != 4:
        bad.append(f'drives of N21 {mine}')
    at = [(r['line'], r['address']) for r in modules.addresses()]
    bad += [f'line {q[0]} address {q[1]} twice' for q in sorted(set(at)) if at.count(q) > 1]
    for job in [*(f'{name} 1' for name in J.boards()), *(f'{name} test' for name in J.tests())]:
        if job not in c['products']:
            bad.append(f'no job {job}')
    bad += [
        f'{b} has parts but no test'
        for b in {n.partition('_')[0] for n in J.boards()} - {n.partition('_')[0] for n in J.tests()}
    ]
    if 'finish' not in P['machines']['N18']['moves']:
        bad.append('N18 does not know the way to N21')
    return bad


def main():
    wrong, n, most = real()
    more, runs = plans()
    bad = carried() + tester() + joined() + wrong + more
    far, wide = 0.0, 0.0
    for seed in range(4):
        m, w, t = run(seed)
        if m.state != 'READY' or m.fault:
            bad.append(f'run {seed} ends in {m.state}: {m.fault}')
            continue
        if len(w.end) != len(w.parts) or 'board test' not in w.asked:
            bad.append(f'run {seed}: {len(w.end)} of {len(w.parts)} parts placed')
        far, wide = max(far, *(e[0] for e in w.end)), max(wide, *(e[1] for e in w.end))
        if any(abs(e[2] + J.PRESS) > 0.05 for e in w.end):
            bad.append(f'run {seed}: a part is set down at the wrong height')
        if any(abs(v) > 0.05 for v in m.goal.values()):
            bad.append(f'run {seed}: not at home at the end {m.goal}')
    if far > ROOM or wide > 0.3:
        bad.append(f'parts end {far:.3f} mm and {wide:.2f} degrees beside their place')
    for s in ('glass mark', 'board mark', 'part turn', 'board test'):
        m, w, _ = run(9, spoil=s)
        if not m.fault:
            bad.append(f'planted: a bad answer to {s} is not noticed')
        if s != 'board test' and w.asked.count('board test'):
            bad.append(f'planted: the machine goes on after a bad {s}')

    def forget(c):
        for L in c['machines']['N21']['looks']['demo 1'].values():
            for q in L:
                q['use'] = []

    m, w, _ = run(9, break_=forget)
    if max(e[0] for e in w.end) <= ROOM:
        bad.append('planted: corrections that are never used are not noticed')
    print(
        '\n'.join(bad)
        or f'N21 places a made-up board of {len(board())} parts within {far:.3f} mm and {wide:.2f} degrees in {t["demo 1"] / 60:.1f} min and tests it in {t["demo test"]:.0f} s. {n} parts of {len(J.boards())} real boards, farthest {most:.3f} mm. {len(J.tests())} test plans in {runs} runs'
    )
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
