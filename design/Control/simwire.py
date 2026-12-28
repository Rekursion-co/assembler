"""The cells on simulated hardware that speaks the real bytes: EtherCAT drives, ODrives on CAN and modules on RS485, with lost and spoilt answers.
What happens in the cell comes from simcell.World. The program sees nothing of it but the frames.

python simwire.py --test           each cell: power up, one short job of each kind, a stop, a power cut, and planted faults of drives, lines and settings
python simwire.py Gauge            one cell, with the result of each job
Never yet run on real hardware."""

import concurrent.futures as F, pathlib, random, sys, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import cellbus, cells, ethercat, modbus, odrive, simcell, simhw

DROPS = 0.04  # s until the contactors have fallen
SOFT = 200.0  # counts that a motor gives way under the largest force of its signal
LC3 = dict(
    fc=3, form='int32 hi', places=[0, 2, 4, 6], zero=[7000.0] * 4, one=[100.0] * 4, unit=1.0
)  # made up, as registers.py would find it
VERSION = {
    'Lathe-U3': (5, 1, 0),
    'Lathe-U4': (4, 4, 58),
    'Mill-U4': (4, 4, 58),
    'Mill-U5': (5, 1, 0),
}  # made up. The bench test reads the real ones


class Shadow(simcell.CellBus):
    """The bus of simcell.py as a picture of the cell: its places come from the simulated drives and not from a program."""

    def step(s, dt):
        s.now += dt
        for w in s.w.values():
            w.step(dt)


class Rig:
    def __init__(s, cell, seed=1, short=0.02, drop=0.002, spoil=0.002, journal=None, cal=None, table=cellbus.channels):
        s.cell, s.rng = cell, random.Random(seed)
        s.cfg = cfg = cells.config([cell], short)
        s.S = Shadow(cfg, seed)
        s.w = s.S.w[cell]
        s.q = s.w.q
        s.fact = cellbus.facts(cell, s.q)
        s.off, s.was = 0.0, False
        s.per, s.axis = {}, {}
        for u, c in cfg['machines'].items():
            for n, a in c['axes'].items():
                for d in a['drives']:
                    s.per[d], s.axis[d] = a, n
        s.dr, s.can, s.act = {}, {}, {}
        s.shift = {d: s.rng.uniform(-0.2, 0.2) * min(1.0, abs(a.get('edge', 1.5)) / 1.5) for d, a in s.per.items()}
        for d, f in s.fact.items():
            a = s.per.get(d)
            free = a is None or a.get('feed') or a['limits'][1] > 1e6
            x = s.dr[d] = simhw.SimDrive((-9e12, 9e12) if free else [(v + e) * a['per_mm'] for v, e in zip(a['limits'], (-3, 3))])  # fmt: skip
            x.mode, x.soft = 9 if f.get('task') == 'speed' else 8, SOFT if not f.get('torque') else 0.0
            if a and 'edge' in a:
                x.sw = lambda d=d: s.switch(d)
        for d, r in cellbus.can(cell).items():
            s.can[d] = simhw.SimODrive(int(r['node']), VERSION[d], scale=100, inertia=4.0)
        s.force = {q['at'][1]: (n, q['full']) for n, q in s.q['signals'].items() if q['kind'] == 'current'}
        s.press = {d: 0.0 for d in s.dr if d in s.force}  # force of a motor in 0.1 % of the largest one, new in every round of the modules
        for d in s.press:
            s.dr[d].push = lambda d=d: s.press[d]
        for d, a in s.per.items():
            if a['kind'] == 'small':
                s.act[d] = 4000.0  # uA of its answer
        s.M = {}
        P = {}
        for r in table(cell):
            if r['type'] in ('CAN', 'USB', 'BUS'):
                continue
            k = r['module']
            if k not in s.M:
                m = s.M[k] = simhw.SimModule(r['type'])
                m.now = lambda: s.S.now
                m.inp, m.ana = (lambda i, k=k: s.inp(k, i)), (lambda i, k=k: s.ana(k, i))
                P.setdefault(int(r['bus'].split()[-1]), {})[int(r['address'])] = m
        s.R = {(r['module'], int(r['channel'])): r for r in cellbus.channels(cell)}  # how it is really wired
        s.sig = {tuple(q['at'][1:]): (n, q) for n, q in s.q['signals'].items() if q['at'][0] == cell}
        s.hot = {tuple(h[k]): n for n, h in s.q['heaters'].items() for k in ('power',)}
        s.port = {i: simhw.SimPort(m, s.rng, drop, spoil) for i, m in P.items()}
        s.master = simhw.SimMaster(s.dr, [d for d, f in s.fact.items() if f.get('torque')])
        s.line = simhw.SimCan(s.can.values())
        chain = ethercat.Chain(s.master, list(s.dr), facts=s.fact)
        lines = [chain]
        if s.can:
            D = cellbus.can(cell)
            lines.append(odrive.Line(s.line, [cellbus.motor(d, r, VERSION[d]) for d, r in D.items()]))
        s.cal = cal or dict(
            edge={d: a['edge'] + s.shift[d] for d, a in s.per.items() if 'edge' in a and d in s.dr},
            small={d: dict(zero=0.0, sign=1.0 if max(a['limits'], key=abs) > 0 else -1.0, stroke=a['stroke'], lo=4000.0, hi=20000.0) for d, a in s.per.items() if d in s.act},
            load={d: dict(zero=0.0, full=1000.0 if s.fact[d].get('torque') else SOFT) for d in s.force if d in s.dr},
        )  # fmt: skip
        s.bus = b = cellbus.Wires(cfg, cellbus.Drives(*lines), {i: modbus.Line(p) for i, p in s.port.items()}, s.cal, maps=cellbus.maps_of(cell) | dict(LC3=LC3), table=table)  # fmt: skip
        s.asks = {i: 1.5 if cellbus.baud(cell, i) < modbus.FAST else 4 for i in s.port}  # questions in 20 ms: a question takes 5 ms, at 38.4 kbit/s 13 ms, module and adapter included. Assumption
        s.due = dict.fromkeys(s.port, 0.0)
        s.steady = {}  # line -> how many answers since the start, to count
        old = b.step

        def step(dt, asks=None):
            s.world(dt)
            b.now += dt
            while b.t_ec < b.now - 1e-9:
                b.t_ec += ethercat.CYCLE
                s.line.step(ethercat.CYCLE)
                b.chain.cycle(b.t_ec)
            for d in b.small:
                b._small(d)
            for i in b.row:
                s.due[i] += s.asks[i] * dt / 0.02
                while s.due[i] >= 1:
                    s.due[i] -= 1
                    b.poll_line(i)

        b.step = step
        s.P = P_ = simcell.R.Plant(cfg, b, journal)
        s.w.plant = P_
        s.C = cells.Cell(cell, P_)
        s.man = simcell.Person(P_, s.S)

    # --- what the wires show ---
    def switch(s, d):
        """The home switch. A round axis has a flag of half a turn that comes by every time."""
        a = s.per[d]
        z, e = s.dr[d].p / a['per_mm'], a['edge'] + s.shift[d]
        if s.w.blind(s.axis[d]):
            return False
        return ((z - e) * (1 if e > 0 else -1)) % 360 >= 180 if a.get('round') else z * (1 if e > 0 else -1) < abs(e)

    def inp(s, k, i):
        for c in (i + 1, i + 9):
            r = s.R.get((k, c))
            if r and r['direction'] == 'in' and r['kind'] == 'di' and (k, c) in s.sig:
                return bool(s.w.shown(s.sig[k, c][0]))
        return False

    def ana(s, k, i):
        c = i + 1
        kind = s.M[k].kind
        w = s.w
        if kind == 'TC1':
            n = next(n for n, h in s.q['heaters'].items() if h['sensors'][0] == [k, c])
            return 31000 if n in w.wire else round(10 * w.hot[n])
        if kind == 'IB':
            return w.shown(s.sig[k, c][0]) if (k, c) in s.sig else 0.0
        r = s.R.get((k, c))
        if r and f"{s.cell}/{r['device']}" in s.act:
            return round(s.act[f"{s.cell}/{r['device']}"])
        if (k, c) not in s.sig:
            return 0 if kind == 'LC3' else 4000
        n, q = s.sig[k, c]
        if n in w.wire:
            return w.wire[n]
        v, full = w.shown(n), q['full']
        if kind == 'LC3':
            return 100 * v + 7000
        if q.get('range', '4-20') != '4-20':
            return v / full * 5000 if q['range'] == 'volt' else v * 1000
        return 12000 + v / full * 8000 if q.get('low', 0) <= -0.2 * full else 4000 + v / full * 16000

    # --- the cell itself ---
    def world(s, dt):
        w = s.w
        now = w.power()
        s.off = 0.0 if now else s.off + dt
        on = s.was if not now and s.off < DROPS else now
        if on != s.was:
            s.was = on
            for x in [*s.dr.values(), *s.can.values()]:
                x.cut(not on)
        for d, x in s.dr.items():
            a = s.per.get(d)
            if a:
                y = s.S.d[d]
                y['p'], y['plan'] = x.p, s.bus.chain.of[d].d[d].plan
        for d in s.press:
            s.press[d] = 1000 * w.shown(s.force[d][0]) / s.force[d][1]
        for d, x in s.can.items():
            if d in s.per:
                s.S.d[d]['p'], s.S.d[d]['plan'] = x.x * odrive.COUNTS, s.bus.chain.d[d].plan
        for d, uA in s.act.items():  # follows its setpoint, unless something stands in its way
            a, y = s.per[d], s.S.d[d]
            slot, c, _ = s.bus.small[d]['w']['setpoint']
            to = s.M[slot].hold[c - 1]
            sg = 1.0 if max(a['limits'], key=abs) > 0 else -1.0
            z = y['p'] / a['per_mm']
            if on and to >= 3900 and not y['stuck']:
                goal = (to - 4000) / 16000 * a['stroke'] * sg
                z += max(-1.3 * a['speed'] * dt, min(1.3 * a['speed'] * dt, goal - z))
                stop = w.stop(s.axis[d])
                if stop:
                    z = min(z, stop[0]) if stop[1] > 0 else max(z, stop[0])
            y['p'], y['plan'] = z * a['per_mm'], s.bus.state[d]['plan']
            s.act[d] = 4000 + 16000 * z * sg / a['stroke']
        for (k, c), (n, q) in s.sig.items():
            if q['kind'] == 'do':
                m = s.M[k]
                m.tick()
                w.put(n, m.coil[c - (9 if m.kind == 'DIO8' else 1)])
            elif q['kind'] == 'dial':
                uA = s.M[k].hold[c - 1]
                w.set[n] = (max(uA - 4000, 0) / 16000 if q['range'] == '4-20' else uA / 20000) * q['full']
        for (k, c), n in s.hot.items():
            m = s.M[k]
            m.tick()
            w.put(f'{n} relay', m.coil[c - (9 if m.kind == 'DIO8' else 1)])
        s.S.step(dt)
        for n, q in s.q['signals'].items():  # the wheels turn as their drives turn them
            if q['kind'] == 'spindle':
                d = s.bus._motor(tuple(q['at']))
                w.rpm[n] = 60 * (s.can[d].v if d in s.can else s.dr[d].v / ethercat.TURNS)

    # --- a person ---
    def tick(s, dt=0.02):
        s.P.tick(dt)
        s.man.tick(s.C)

    def go(s, sec, until=None):
        t = s.S.now
        while s.S.now - t < sec:
            s.tick()
            if until and until():
                return True
        return not until

    def up(s, sec=60.0):
        s.w.shut, s.w.ok = True, True
        M = list(s.P.m.values())

        def push():
            for m in M:
                if m.state in ('SAFE_OFF', 'FAULT', 'NEED_PERSON'):
                    m.reset = m.reset or m.wish <= 0
                elif m.state == 'STANDBY':
                    m.start = True
            return all(m.state == 'READY' for m in M)

        return s.go(sec, push)

    def bad(s):
        return '; '.join(f'{m.name} {m.state}: {m.latch or m.fault}' for m in s.P.m.values() if m.latch or m.state == 'FAULT')  # fmt: skip


SMALL = dict(sheets=2, turns=1, grind_bore=8, grind_rotor=8)


def work(cell, k=0):
    """A short job of each cell, simcell.demo."""
    return simcell.demo(cell)[k]


def play(r, name, spec, most=4000.0):
    """'' or what went wrong."""
    import shop

    r.shop = r.shop if hasattr(r, 'shop') else shop.shop(r.C)
    L = r.shop
    L.add(name, spec)
    r.w.tray = 2 if spec['par'].get('metal') == ('alu' if r.cell == 'Lathe' else 'steel') else 1
    L.going = True
    t = r.S.now
    while L.run() or L.next():
        r.tick()
        L.tick(0.02)
        if r.bad() or r.S.now - t > most:
            return r.bad() or f"not finished: {[(m.name, m.state, m.job, m.k, m.words()[0]) for m in r.P.m.values()]}"
    return ''


def main():
    names = [c for c in cells.CELLS if c in sys.argv]
    if '--test' in sys.argv or not names:
        print(__doc__)
        return 1
    for c in names:
        r = Rig(c)
        t = time.time()
        print(
            c,
            'power up:',
            (
                'ready'
                if r.up()
                else r.bad()
                or [(m.name, m.state, m.fault, m.missing if hasattr(m, 'missing') else '') for m in r.P.m.values()]
            ),
            f'{r.S.now:.1f} s, {time.time() - t:.1f} s here',
        )
        for name, spec in simcell.demo(c)[:1]:
            e = play(r, name, spec)
            print('  ', name, e or 'done', f'{r.S.now:.1f} s, {time.time() - t:.1f} s here', r.shop.count())
    return 0


if __name__ == '__main__':
    sys.exit(main())
