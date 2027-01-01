"""The cells on simulated hardware that speaks the real bytes: EtherCAT drives, ODrives on CAN and modules on RS485, with lost and spoilt answers.
What happens in the cell comes from simcell.World. The program sees nothing of it but the frames.

python simwire.py --test           each cell: planted faults of drives, lines, modules and settings, then one job with faults in the middle, until it is finished. Of the motor cell only
                                   the first sheet, until a hand has it. About four minutes with three processes
python simwire.py --test --long    the motor cell until its motor is finished: about twelve minutes
python simwire.py Gauge            one cell, with one line for each fault
python simwire.py --live           the lathe cell as run.py starts it on real hardware: real time, a thread for each line, the page. A stop, a program that hangs, an orderly end
Never yet run on real hardware."""

import multiprocessing, pathlib, random, sys, tempfile, threading, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import cellbus, cells, ethercat, modbus, odrive, shop, simcell, simhw, test_cells
import workers

RING = -3100.0, 81230.0  # counts of a load cell module: without a load, and for each Nm. Made up
DROPS = 0.04  # s until the contactors have fallen
SOFT = 20.0  # counts that a step motor gives way under all its torque: a quarter of a wave of its 50 teeth, 1.8 degrees. A drive that corrects its place may show less, or nothing
VERSION = {
    'Lathe-U3': (5, 1, 0),
    'Lathe-U4': (4, 4, 58),
    'Mill-U4': (4, 4, 58),
    'Mill-U5': (5, 1, 0),
    'LongMill-U3': (4, 4, 58),
    'LongMill-U4': (5, 1, 0),
}  # made up. The bench test reads the real ones


class Shadow(simcell.CellBus):
    """The bus of simcell.py as a picture of the cell: its places come from the simulated drives and not from a program."""

    def step(s, dt):
        s.now += dt
        for w in s.w.values():
            w.step(dt)


class Hard:
    """Drives, modules and lines of one cell, and what happens in it."""

    def __init__(s, cell, seed=1, short=0.02, drop=0.002, spoil=0.002, table=cellbus.channels, B=None):
        s.name, s.rng, s.bus = cell, random.Random(seed), None
        s.leads = B is None  # two cells that give each other parts stand in one picture, and one of them moves it on
        s.cfg = cfg = cells.config([cell], short)
        s.B = B or Shadow(cfg, seed)
        s.w = s.B.w[cell]
        s.q = s.w.q
        s.fact = cellbus.facts(cell, s.q)
        s.fell, s.was = 0.0, False
        s.per, s.axis = {}, {}
        for u, c in cfg['machines'].items():
            for n, a in c['axes'].items():
                for d in a['drives']:
                    s.per[d], s.axis[d] = a, n
        s.dr, s.can, s.act = {}, {}, {}
        s.homes = {}  # the home switches, each remembers whether it is on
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
        s.press = {
            d: 0.0 for d in s.dr if d in s.force
        }  # force of a motor in 0.1 % of the largest one, new in every round of the modules
        for d in s.press:
            s.dr[d].push = lambda d=d: s.press[d]
        for d, a in s.per.items():
            if a['kind'] == 'small':
                s.act[d] = cells.PLACE * cellbus.fitted(a)['zero'] / a['stroke']  # mV of its answer
            if a.get('loose'):  # its motor and its home switch come with the tray
                n = int(s.axis[d][-1])
                s.dr[d].here = lambda n=n: s.w.own.trays[n] and 'plug' not in s.w.gone
                s.dr[d].sw = lambda n=n, d=d, a=a: s.w.own.at_mark(n, s.dr[d].p / a['per_mm'])
        s.M = {}
        P = {}
        for r in table(cell):
            if r['type'] in ('CAN', 'USB', 'BUS'):
                continue
            k = r['module']
            if k not in s.M:
                m = s.M[k] = simhw.SimModule(r['type'])
                m.now = lambda: s.B.now
                m.inp, m.ana = (lambda i, k=k: s.inp(k, i)), (lambda i, k=k: s.ana(k, i))
                if m.kind == 'IB':
                    m.board = s.board
                P.setdefault(int(r['bus'].split()[-1]), {})[int(r['address'])] = m
        s.R = {(r['module'], int(r['channel'])): r for r in cellbus.channels(cell)}  # how it is really wired
        s.sig = {tuple(q['at'][1:]): (n, q) for n, q in s.q['signals'].items() if q['at'][0] == cell}
        s.hot = {tuple(h[k]): n for n, h in s.q['heaters'].items() for k in ('power',)}
        s.port = {i: simhw.SimPort(m, s.rng, drop, spoil, cellbus.baud(cell, i)) for i, m in P.items()}
        s.master = simhw.SimMaster(s.dr, [d for d, f in s.fact.items() if f.get('torque')])
        s.line = simhw.SimCan(s.can.values())
        chain = ethercat.Chain(s.master, list(s.dr), facts=s.fact)
        lines = [chain]
        if s.can:
            D = cellbus.can(cell)
            lines.append(odrive.Line(s.line, [cellbus.motor(d, r, VERSION[d]) for d, r in D.items()]))
        s.chain = cellbus.Drives(*lines)
        s.maps = dict(LC3=dict(fc=3, form='int32 hi', places=[0, 2, 4, 6], zero=[0.0] * 4, one=[1.0] * 4, unit=1.0), ENC2=dict(fc=3, form='int32 hi', places=[0, 2], zero=[0.0, 0.0], one=[1e4, 1e4], unit=10.0)) | cellbus.maps_of(cell)  # fmt: skip
        s.cal = dict(
            edge={d: a['edge'] + s.shift[d] for d, a in s.per.items() if 'edge' in a and d in s.dr},
            small={d: cellbus.fitted(a) for d, a in s.per.items() if d in s.act},
            zero=s.B.cal['zero'],
            give=s.B.cal['give'],
            angle=s.B.cal['angle'],
            place=s.B.cal['place'],
            masters=s.B.cal['masters'],
            camera=s.B.cal.get('camera'),
            ring={n: dict(zero=RING[0] + 40.0 * i, one=1.0 / RING[1]) for i, n in enumerate(s.rings())},
            load={d: dict(zero=0.0, full=1000.0 if s.fact[d].get('torque') else SOFT) for d in s.force if d in s.dr},
        )  # fmt: skip

    # --- what the wires show ---
    def switch(s, d):
        """The home switch, see simhw.HomeSwitch: it goes off later than it comes on."""
        a = s.per[d]
        if d not in s.homes:
            s.homes[d] = simhw.HomeSwitch(
                a, lambda: s.dr[d].p / a['per_mm'], lambda: s.shift[d] * (1 if a['edge'] > 0 else -1)
            )
        on = s.homes[d]()
        return on and not s.w.blind(s.axis[d])

    def rings(s):
        """Torque rings: load cells at a module that only counts."""
        return [
            n for (k, _), (n, q) in sorted(s.sig.items()) if k in s.M and s.M[k].kind == 'LC3' and q['kind'] == 'ai'
        ]

    def inp(s, k, i):
        if s.w.plant is None:
            return False
        for c in (i + 1, i + 9):
            r = s.R.get((k, c))
            if r and r['direction'] == 'in' and r['kind'] == 'di' and (k, c) in s.sig:
                return bool(s.w.shown(s.sig[k, c][0]))
        return False

    def ana(s, k, i):
        if s.w.plant is None:
            return 4000
        c = i + 1
        kind = s.M[k].kind
        w = s.w
        if kind == 'TC1':
            n = next(n for n, h in s.q['heaters'].items() if h['sensors'][0] == [k, c])
            return w.wire[n] if n in w.wire else round(10 * w.hot[n])
        if kind == 'ENC2':
            return 1000 * w.shown(s.sig[k, c][0]) if (k, c) in s.sig else 0.0  # steps of 1 um
        r = s.R.get((k, c))
        if r and f"{s.name}/{r['device']}" in s.act:
            return round(s.act[f"{s.name}/{r['device']}"])
        if (k, c) not in s.sig:
            return 4000
        n, q = s.sig[k, c]
        if kind == 'LC3':  # a broken wire drives the amplifier to its end
            return 2**23 if n in w.wire else RING[0] + 40.0 * s.rings().index(n) + RING[1] * w.shown(n)
        if n in w.wire:
            return w.wire[n]
        v, full = w.shown(n), q['full']
        if q.get('range') == 'button':
            return simcell.ZERO.get(n, 500.0) + 4000 * v / full
        if q.get('range', '4-20') != '4-20':
            return v / full * {'volt': 5000, 'place': cells.PLACE}[q['range']] if q['range'] != 'mA' else v * 1000
        return 12000 + v / full * 8000 if q.get('low', 0) <= -0.2 * full else 4000 + v / full * 16000

    def board(s):
        """The card C1 with the program c1gauge, electronics/C1/gauge: it knows of a touch after 12 ms."""
        w = s.w
        if w.plant is None:
            return 0, 0, 0, 15, 0, 8 + 32
        if w.own:  # the axis cell has the same board without a wrist
            v = w.shown('Probe body')
            return round(1e4 * v), 0, 0, 0, 0, 8 + 16 * (v >= 0.05) + 32
        v, n = w.ball(0.012) if 'Probe body' not in w.stuck else w.stuck['Probe body'], w.push()[1]
        x, y, z = (round(1e4 * v * (n == a) * (-1 if a == 'Z' else 1)) for a in 'XYZ')
        still = s.B.now - 0.012 - w.calm > 0.2
        return (
            x,
            y,
            z,
            round(10 * w.shown('Shake sensor')),
            round(100 * w.shown('Wrist angle sensor')) % 36000,
            8 * still + 16 * (v >= 0.05) + 32,
        )

    # --- the cell itself ---
    def world(s, dt):
        w = s.w
        now = w.power()
        s.fell = 0.0 if now else s.fell + dt
        on = s.was if not now and s.fell < DROPS else now
        if on != s.was:
            s.was = on
            for x in [*s.dr.values(), *s.can.values()]:
                x.cut(not on)
        for d, x in s.dr.items():
            a = s.per.get(d)
            if a:
                y = s.B.d[d]
                y['p'], y['plan'], y['on'] = x.p, s.bus.chain.of[d].d[d].plan, x.st == 0x27
        for d in s.press:
            s.press[d] = 1000 * w.shown(s.force[d][0]) / s.force[d][1]
        for d, x in s.can.items():
            if d in s.per:
                s.B.d[d]['p'], s.B.d[d]['plan'] = x.x * odrive.COUNTS, s.bus.chain.d[d].plan
        for d, uA in s.act.items():  # follows its setpoint, unless something stands in its way
            a, y = s.per[d], s.B.d[d]
            slot, c, _ = s.bus.small[d]['w']['setpoint']
            to = s.M[slot].hold[c - 1]
            way = a['limits']  # it fills the stroke, and the rod comes out along the longer side
            sg = 1.0 if way[1] > -way[0] else -1.0
            home = max(-way[0] if sg > 0 else way[1], 0.0)
            z = y['p'] / a['per_mm']
            if on and to >= 3900 and not y['stuck']:
                goal = ((to - 4000) / 16000 * a['stroke'] - home) * sg
                z += max(-1.3 * a['speed'] * dt, min(1.3 * a['speed'] * dt, goal - z))
                stop = w.stop(s.axis[d])
                if stop:
                    z = min(z, stop[0]) if stop[1] > 0 else max(z, stop[0])
            y['p'], y['plan'] = z * a['per_mm'], s.bus.state[d]['plan']
            s.act[d] = cells.PLACE * (z * sg + home) / a['stroke']
        for (k, c), (n, q) in s.sig.items():
            if q['kind'] == 'do':
                m = s.M[k]
                m.tick()
                w.put(n, m.coil[c - (9 if m.kind == 'DIO8' else 1)])
            elif q['kind'] == 'dial':
                w.set[n] = cells.asked(q, s.M[k].hold[c - 1] / 1000)
        for (k, c), n in s.hot.items():
            m = s.M[k]
            m.tick()
            w.put(f'{n} relay', m.coil[c - (9 if m.kind == 'DIO8' else 1)])
        s.leads and s.B.step(dt)
        for n, q in s.q['signals'].items():  # the wheels turn as their drives turn them
            if q['kind'] == 'spindle':
                d = s.bus._motor(tuple(q['at']))
                w.rpm[n] = 60 * (s.can[d].v if d in s.can else s.dr[d].v / ethercat.TURNS)

    # --- the bus of the program ---
    def connect(s, cal=None, table=cellbus.channels, cycle=ethercat.CYCLE):
        """All in one thread and in simulated time. cal: what the bench test has found, or nothing yet. cycle: longer than real only where no motor turns, to save time."""
        s.bus = b = cellbus.Wires(
            s.cfg,
            s.chain,
            {i: modbus.Line(p) for i, p in s.port.items()},
            s.cal if cal is None else cal,
            maps=s.maps,
            table=table,
        )
        s.free = dict.fromkeys(s.port, 0.0)  # when each line has finished its last question
        s.old = {}  # module -> longest time without an answer, output -> longest time without being renewed

        def step(dt, asks=None):
            s.world(dt)
            b.now += dt
            while b.t_ec < b.now - 1e-9:
                b.t_ec += cycle
                s.line.step(cycle)
                b.chain.cycle(b.t_ec)
            for d in b.small:
                b._small(d)
            for i in b.row:
                while s.free[i] < b.now:
                    u = s.port[i].used
                    b.poll_line(i)
                    s.free[i] = max(s.free[i], b.now - dt) + s.port[i].used - u + 0.0005
                for q in b.row[i]:
                    if b.now > 3.0 and q.seen > 0:
                        s.old[q.name] = max(s.old.get(q.name, 0.0), b.now - q.seen)
                    for j in q.fast:
                        if q.out[j] and j in q.renewed:
                            s.old['beam'] = max(s.old.get('beam', 0.0), b.now - q.renewed[j])

        b.step, b.aside = step, False
        for at in b.eyes if s.w.own else ():  # the cameras of the other cells have no program yet
            b.eyes[at] = s.w.own.picture
        return b


class Rig(Hard, test_cells.Rig):
    """The cell with its program, all in one thread and in simulated time."""

    def __init__(s, cell, journal=None, **k):
        Hard.__init__(s, cell, **k)
        s.connect(table=k.get('table', cellbus.channels))
        cfg, b = s.cfg, s.bus
        s.P = P_ = simcell.R.Plant(cfg, b, journal)
        s.w.plant = P_
        s.cell = cells.Cell(cell, P_)
        s.K = {cell: s.cell}
        simcell.beside(s.B, s.K)
        s.man = simcell.Person(P_, s.B)
        s.S = shop.shop(s.cell)
        s.S.care.rest()
        if cell == 'Axis':  # a person has looked at the first axis of each kind
            s.S.unit().homes = s.w.own.homes(s.cell.q['work'])
        s.seen, s.last, s.used, s.moves = [], {}, [], []
        assert s.go_on() is True, s.bad()

    # --- a person ---
    def tick(s, dt=0.02):
        s.P.tick(dt)
        s.S.tick(dt)
        s.man.tick(s.cell)

    def go(s, sec, until=None):
        t = s.B.now
        while s.B.now - t < sec:
            s.tick()
            if until and until():
                return True
        return not until


# --- test ---
FIRST = 560.0  # s of the motor cell until the first sheet is cut, lifted and taken over
SHORT = dict(
    Gauge=('bearing block', dict(list='bearing block', par=dict(metal='alu')), 1),
    Lift=('both ways', dict(list='Axis lift', par=dict(trip='both')), 1),
    Axis=(test_cells.UNIT[1], dict(list=test_cells.UNIT[1], par=test_cells.UNIT[2]), 1),
    Lathe=('longest screw', dict(list='longest screw', par=dict(metal='steel')), 1),
    Mill=('one pallet', dict(list='mill', par=dict(metal='steel', rpm=6000, pallets=[dict(name='pallet 1', dry=True, cutters=['E10', 'D3.3'])])), 2),  # fmt: skip
    LongMill=('one load', dict(list='bed at 60 mm', par=dict(metal='steel', rpm=6000, dry=True, cutters=['E10', 'D3.3'], programs=[])), 1),  # fmt: skip
    Motors=('M42B', dict(list='M42B', par=dict(motor='M42B', metal='steel', slots=8, bond_s=545, pull_N=6.17) | test_cells.SMALL | test_cells.torque.par('M42B')), 1),  # fmt: skip
)


def standing(r):
    """Faults of wires, drives and modules while the cell stands: (name, plant, heal, one of these words has to be in the sentence)."""
    out = []
    put = lambda x, a, v: lambda: setattr(x, a, v)
    for slot, m in r.M.items():
        if (r.name, '', slot) not in r.bus.mod:
            continue  # cells/left.csv says why no step uses it
        out.append((f'{slot} {m.kind} does not answer', put(m, 'silent', True), put(m, 'silent', False), [f'{slot} {m.kind}']))  # fmt: skip
    kinds = {}  # one motor of each kind
    for d, f in r.fact.items():
        if r.per.get(d, {}).get('loose'):
            continue  # nobody asks it before a tray is there
        kinds.setdefault((f.get('task'), f.get('torque'), f['mA']), d)
    for d in kinds.values():
        x, n = r.dr[d], [d.split('.')[0], r.axis.get(d, d).split('/')[-1]]  # up to four motors hang on one drive
        out.append((f'the cable of {d} is out', put(x, 'lost', True), put(x, 'lost', False), n))
        out.append((f'{d} reports a short circuit', put(x, 'err', 0x2310), lambda: None, n))
    for d, x in r.can.items():
        n = [d, r.axis.get(d, d).split('/')[-1]]
        out.append((f'the CAN plug of {d} is out', put(x, 'dark', True), put(x, 'dark', False), n))
        out.append((f'{d} reports a fault', lambda x=x: x.fault(0x10), lambda: None, n))
    for k, m in r.M.items():
        if m.kind == 'TC1':

            def coarse(m=m, k=k):  # somebody has changed it at its keys while the program was off
                m.digits = 0
                r.bus.mod[r.name, '', k].map.pop('asked', None)

            out.append((f'{k} TC1 shows whole degrees', coarse, put(m, 'digits', 1), ['digits behind the point']))
    out.append(('the mains fail', put(r.w, 'mains', False), put(r.w, 'mains', True), ['contactor', 'safety']))
    return out


def working(r):
    """Faults during the job, in the order in which they can happen: (name, when, plant, heal, words)."""
    rpm = r.w.rpm
    put = lambda x, a, v: lambda: setattr(x, a, v)
    runs = lambda n, v: lambda: rpm[n] > v

    inside = lambda: not r.cell.visit and any(
        m.moving for m in r.cell.m.values()
    )  # nobody at the hatch, and something moves

    if r.name == 'Lift':
        x, w = r.dr['Lift-U1.1'], r.w
        high = lambda v: lambda: inside() and w.z('Lift/Axis lift') > v
        return [
            ('the tray falls off the strips on the way up', high(300.0), put(w, 'strips', False), put(w, 'strips', True), ['tray']),
            ('the lift is jammed', high(700.0), put(x, 'drag', 0.75), put(x, 'drag', 0.0), ['Axis lift']),
            ('the gap switch goes on the way', high(1100.0), lambda: w.gone.add('nut'), lambda: w.gone.discard('nut'), ['bronze nut']),
            ('the shutter of the axis cell stays open', lambda: w.pull is not None, lambda: w.gone.add('shutter'), lambda: w.gone.discard('shutter'), ['axis cell']),
        ]  # fmt: skip
    if r.name == 'Axis':
        w, own = r.w, r.w.own
        does = lambda what: lambda: not r.cell.visit and own.order() and own.order()['do'] == what  # noqa: E731
        gone = lambda n: (lambda: w.gone.add(n), lambda: w.gone.discard(n))  # noqa: E731
        ring = 'Upright torque ring'
        return [
            ('the tray sticks on its way in', lambda: inside() and own.hooked and own.z('Pull') > -500, put(r.dr['Axis-U1.3'], 'drag', 0.75), put(r.dr['Axis-U1.3'], 'drag', 0.0), ['Pull']),
            ('the camera gives no picture', does('camera'), lambda: w.dead.add('Camera'), lambda: w.dead.discard('Camera'), ['No picture']),
            ('the wire of the torque ring breaks while a screw is turned', does('tighten'), lambda: w.wire.update({ring: 0}), lambda: w.wire.pop(ring), [ring]),
            ('the axis in the tray is not plugged in', does('runin'), *gone('plug'), ['Tray motor', 'motor of the axis', 'motor in the tray']),
        ]  # fmt: skip
    if r.name == 'Lathe':
        a, b = r.can['Lathe-U4'], r.can['Lathe-U3']
        return [
            ('the wheel is blocked', runs('Spindle motor', 500), put(a, 'stuck', True), put(a, 'stuck', False), ['Lathe-U4', 'Spindle motor']),  # fmt: skip
            ('the wheel turns too slowly', runs('Spindle motor', 500), put(a, 'gain', 0.6), put(a, 'gain', 1.0), ['Lathe-U4', 'Spindle motor']),  # fmt: skip
            ('the work motor is blocked', lambda: abs(b.v) > 1, put(b, 'stuck', True), put(b, 'stuck', False), ['Lathe-U3', 'C']),  # fmt: skip
        ]
    if r.name in ('Mill', 'LongMill'):
        fan, turn = ('Mill-U5', 'Mill-U4') if r.name == 'Mill' else ('LongMill-U4', 'LongMill-U3')
        a, b = r.can[fan], r.can[turn]
        out = [
            ('the fan of the suction is blocked', runs('Suction motor', 5000), put(a, 'stuck', True), put(a, 'stuck', False), [fan, 'Suction']),  # fmt: skip
            ('the spindle turns too fast', runs('Spindle motor', 3000), put(b, 'gain', 1.4), put(b, 'gain', 1.0), [turn, 'Spindle motor']),  # fmt: skip
        ]
        if r.name == 'LongMill':  # one motor on each side of the bridge
            D, m = r.q['units']['LongMill']['LongMill/Y']['drives'], r.cell.m['LongMill']
            goes = lambda: inside() and 'LongMill/Y' in m.moving
            one, two = (r.dr[d] for d in D)
            level = two.p - one.p
            for d, x, side in zip(D, (one, two), ('left', 'right')):

                def heal(x=x):  # the bridge springs back into its square when no motor pushes any more
                    x.drag, two.p = 0.0, one.p + level

                out.append((f'the {side} motor of the bridge stops', goes, put(x, 'drag', 0.75), heal, [d, 'LongMill/Y']))  # fmt: skip
        return out
    if r.name == 'Gauge':
        m, w, g = next(m for m in r.M.values() if m.kind == 'IB'), r.w, r.cell.m['Gauge']
        comes = lambda rest: lambda: g.moving and any(q['do'] == 'feel' and q['rest'] == rest for q in g.guards.values())  # fmt: skip
        return [
            ('the wrist has slipped by 5 degrees', inside, put(w, 'wrist', 5.0), put(w, 'wrist', 0.0), ['The wrist']),
            ('a part comes down on the ball in the middle of its way', comes(0.0), put(w, 'hang', 10.0), put(w, 'hang', None), ['comes down on the ball']),
            ('a part stands 1 mm too close', comes(0.4), put(w, 'size', -1.0), put(w, 'size', 0.0), ['stands closer']),
            ('the input board hangs while a part comes to the ball', comes(0.0), put(m, 'frozen', True), put(m, 'frozen', False), ['no new reading']),
            ('the glass scale of Y stands still', comes(0.0), lambda: w.stuck.update({'Y scale': 0.0}), lambda: w.stuck.clear(), ['Y scale']),
            ('the input board repeats an old reading', inside, put(m, 'frozen', True), put(m, 'frozen', False), ['Probe', 'Shake', 'probe']),
            ('the input board says that its probe is not sound', inside, put(m, 'sound', 6), put(m, 'sound', 7), ['Probe', 'probe']),
        ]  # fmt: skip
    x = r.dr['Motors-U7']
    heat = lambda n: lambda: r.w.hot[n] > 30
    wire = lambda n, v: (lambda: r.w.wire.__setitem__(n, v), lambda: r.w.wire.pop(n))
    return [
        ('the air pump is jammed', runs('Air pump motor', 1000), put(x, 'jam', True), put(x, 'jam', False), ['air pump', 'Air pump']),  # fmt: skip
        (
            'the thermocouple of the press is broken',
            heat('Press heater'),
            *wire('Press heater', 31000),
            ['Press heater'],
        ),
        (
            'the thermocouple of the oven is outside its range',
            heat('Oven heater'),
            *wire('Oven heater', -30000),
            ['Oven heater'],
        ),
    ]


def stop(r, words, wait):
    """'' when the cell stands without power and has said one of these words."""
    t = r.B.now
    while (
        not r.bad()
        and (r.w.power() or r.cell.visit or r.cell.handing and not r.cell.handing['late'])
        and r.B.now - t < wait
    ):  # a person at the open hatch is no fault
        r.tick()
    said = r.bad()
    r.go(3.0)
    said = said or r.bad() or '; '.join(' '.join(m.words()) for m in r.cell.m.values())
    if not any(x in said for x in words):
        return f'the sentence does not name it: {said[:200]}'
    m = [m for m in r.cell.m.values() if m.latch or m.fault or not r.w.power()]
    on = [
        d
        for q in m
        for a in q.cfg['axes'].values()
        for d in a['drives']
        if (r.bus.enabled(d) if d in r.bus.chain.d else r.bus.state[d]['plan'])
    ]  # a small drive only stops, its screw holds
    lit = [k for q in m for k in q.lit if r.cell.q['signals'][k].get('stop') == 'off']
    return f'still under power: {on} {lit}' if on or lit else ''


def trial(cell, show=False, long=True):
    r = Rig(cell)
    bad, n = [], 0

    def fault(name, put, heal, words, wait):
        put()
        why = stop(r, words, wait)
        show and print(f'  {r.B.now:7.1f} s  {name}: {why or "noticed"}', flush=True)
        heal()
        r.w.mains = True
        if not why and r.go_on() is not True:
            why = f'does not go on afterwards: {r.bad()}'
        why and bad.append(f'{cell}, {name}: {why}')
        return not why

    for name, put, heal, words in standing(r):
        n += 1
        if not fault(name, put, heal, words, 10.0):
            return n, bad, r
    name, spec, r.w.tray = SHORT[cell]
    r.add(name, spec)
    r.S.going = True
    if cell == 'Motors':
        r.w.bar = 5.0
    for name, when, put, heal, words in working(r):
        n += 1
        why = r.run(until=when)
        if why or not (r.S.run() or r.S.next()):
            bad.append(f'{cell}, {name}: the job ended before: {why}')
            return n, bad, r
        if not fault(name, put, heal, words, 400.0):
            return n, bad, r
    if cell == 'Gauge':
        show and print(f'  the ball was pushed by {r.w.pushed:.2f} mm at most')
        if not 0.3 < r.w.pushed < 0.9:
            bad.append(f'Gauge: the ball was pushed by {r.w.pushed:.2f} mm')
    end = FIRST if cell == 'Motors' and not long else 9e9
    why = r.run(until=lambda: r.B.now > end)
    show and print(f'  {r.B.now:7.1f} s  the job: {why or "fine"}')
    if not why and end == 9e9 and r.S.count()['done'] != 1:
        why = f'counted wrongly: {r.S.count()}'
    why and bad.append(f'{cell}, the job after all faults: {why}')
    return n, bad, r


def both(job):
    t = time.time()
    n, bad, r = trial(*job)
    return job[0], n, bad, r.B.now, time.time() - t


class OwnTime(simhw.SimCan):
    """The CAN line in real time: whoever listens finds the frames since the last time."""

    def recv(s):
        s.step(ethercat.CYCLE)
        return super().recv()


class OwnTimeDrives(simhw.SimMaster):
    """The drives in real time: when nothing has come to them for 100 ms they let go by themselves, as real ones do, and are gone until the line has brought them back."""

    last, back, nap = None, 0.0, 0.0  # nap: so long the computer stands still, once

    def restart(s):
        s.last = None  # setting up the line takes its time
        super().restart()

    def exchange(s, B):
        z, s.nap = s.nap, 0.0
        time.sleep(z)
        now = time.monotonic()
        gap, s.last = now - s.last if s.last else 0.0, now
        if gap > ethercat.LET_GO:
            for d in s.D.values():
                d.st = 0x40
            s.back = now + 0.5
            s.told(gap)
        return super().exchange(B) if now > s.back else ([None] * len(B), 0)


GAP = 0.08  # s without a round of the made-up hardware: from 100 ms on real drives let go


def paced(cell, folder, minutes, nap=0.0):
    """pace.measure on a simulated cell in real time. nap: s that the computer stands still in the middle of it."""
    import pace, run

    h, go = Hard(cell), [True]
    h.line.__class__, h.master.__class__ = OwnTime, OwnTimeDrives
    h.master.told = lambda gap: None
    lines = {i: modbus.Line(p) for i, p in h.port.items()}

    def world():
        t = time.monotonic()
        while go[0]:
            time.sleep(0.01)
            n = time.monotonic()
            if h.bus:
                h.world(n - t)
            t = n

    f = run.works(cell, {}, (h.chain, lines), h.cal, None, h.maps, pathlib.Path(folder) / 'records', 0)
    h.bus, h.w.plant = f.bus, f.plant
    threading.Thread(target=world, daemon=True).start()
    threading.Timer(30 * minutes, setattr, (h.master, 'nap', nap)).start()
    r = pace.measure([f], cell, minutes, folder, 20)
    go[0] = False
    return r


def live(cell='Lathe', show=False):
    """What run.works does with the wires. Everything is real but the hardware, and that lives in the same computer. When another program keeps this one busy, the made-up drives
    get no news and let go, as real ones do. The test measures its own gaps: a stop that comes together with one is no fault of the program. A person presses, and it goes on.
    """
    import run

    h, bad, gaps, busy = Hard(cell), [], [], []
    h.line.__class__, h.master.__class__ = OwnTime, OwnTimeDrives
    h.master.told = lambda gap: gaps.append((time.monotonic(), gap))
    folder = pathlib.Path(tempfile.mkdtemp(prefix='cells-'))
    lines = {i: modbus.Line(p) for i, p in h.port.items()}
    go = [True]

    def world():
        t = time.monotonic()
        while go[0]:
            time.sleep(0.01)
            n = time.monotonic()
            if n - t > GAP:
                gaps.append((n, n - t))
            if h.bus:
                h.world(n - t)
            t = n

    f = run.works(cell, {}, (h.chain, lines), h.cal, None, h.maps, folder / 'records', 0)
    h.bus, h.w.plant = f.bus, f.plant
    threading.Thread(target=world, daemon=True).start()
    man, hang = simcell.Person(f.plant, h.B), [0.0]
    old = f.plant.tick

    def tick(dt):
        if hang[0]:
            z, hang[0] = hang[0], 0.0
            time.sleep(z)
        old(dt)
        man.tick(f.cell)

    f.plant.tick = tick
    T = threading.Thread(target=f.run, daemon=True)
    T.start()
    m = f.cell.m[next(iter(f.cell.m))]
    t0 = time.monotonic()

    def until(g, sec, text, go_on=False):
        t = time.monotonic()
        show and print(f'  {t - t0:5.1f} s  waits: {text}? {m.state} {m.latch or m.fault}', flush=True)
        while time.monotonic() - t < sec:
            if g():
                return True
            time.sleep(0.05)
            if go_on and m.state == 'FAULT' and gaps and len(busy) < 5:
                busy.append(f'{m.latch or m.fault} after a gap of {1000 * max(z for _, z in gaps):.0f} ms')
                gaps.clear()
                up()
                ask('cell go on')
                t = time.monotonic()
        bad.append(f'{text}: {m.state} {m.words()} {f.bus.err}')

    ask = lambda a, x=None: f.page.q.put((cell, a, x))
    wheel = next((x for d, x in h.can.items() if cellbus.can(cell)[d]['task'] == 'speed'), None)

    def up():
        n = len(bad)
        for _ in range(5):
            del bad[n:]
            gaps.clear()
            h.w.ok = h.w.shut = True
            until(lambda: f.bus.read((cell, *f.cell.q['signals']['Cell may run']['at'][1:])), 5.0, 'the relay is not seen')  # fmt: skip
            ask('cell reset')
            until(lambda: m.state in ('STANDBY', 'READY'), 9.0, 'no reset')
            ask('cell start')
            until(lambda: m.state == 'READY', 6.0, 'does not get ready')
            if len(bad) == n or not gaps:
                return
            busy.append(f'{bad[-1]} after a gap of {1000 * max(z for _, z in gaps):.0f} ms')

    up()
    name, spec, h.w.tray = SHORT[cell]
    f.shop.add(name, spec)
    ask('list go')
    until(lambda: f.shop.care.open(), 5.0, 'nobody asks for the float of the coolant')
    time.sleep(0.5)
    if m.job:
        bad.append('a job begins before somebody has pushed the float down')
    h.w.gone.add('coolant')  # the person pushes the float down and lets it go
    time.sleep(2.0)
    h.w.gone.discard('coolant')
    until(lambda: wheel.v > 50 and m.job, 90.0, 'the wheel does not turn', True)
    hang[0] = 0.6
    until(lambda: m.latch and wheel.state == odrive.IDLE, 3.0, 'the program hung and nothing stopped')
    if 'stood still' not in (m.latch or ''):
        bad.append(f'the sentence does not say that the program hung: {m.latch}')
    up()
    ask('cell go on')
    until(lambda: m.state == 'RUN' and wheel.v > 50, 40.0, 'does not go on', True)
    far = f.gap()  # before the planted one
    h.master.nap = 0.15
    until(lambda: m.latch or m.fault, 3.0, 'the computer stood still for 150 ms and nothing stopped')
    if 'nothing came to the drives' not in (m.latch or m.fault):
        bad.append(f'the sentence does not say that the computer stood still: {m.latch or m.fault}')
    until(lambda: wheel.state == odrive.IDLE, 3.0, 'the wheel goes on although all drives have let go')
    f.over = True
    T.join(20.0)
    lit = [(k, i) for k, x in h.M.items() if x.kind in ('DIO8', 'RL8') for i, v in enumerate(x.coil) if v]
    if T.is_alive() or lit or wheel.state != odrive.IDLE or any(x.st == 0x27 for x in h.dr.values()):
        bad.append(f'after the end something is still on: {lit}')
    go[0] = False
    print(f'{cell} as on real hardware: {time.monotonic() - t0:.0f} s, {f.ticks} rounds of the program, {f.slow} late, {f.bus.late} late rounds of the drives, longest gap {1000 * far:.0f} ms, {len(busy)} stops because this computer was busy, wrong {len(bad)}', *(f'busy: {x}' for x in busy), *bad, sep='\n  ')  # fmt: skip
    return 1 if bad else 0


def together(show=False):
    """The axis cell and its lift in one program, as run.cell starts them: a tray goes from the lift into the cell, and the program hangs on the way."""
    import run, trays

    names, bad = ('Axis', 'Lift'), []
    B = Shadow(cells.config(names, 0.02), 1)
    h = {c: Hard(c, B=B) for c in names}
    h['Axis'].leads = True
    folder = pathlib.Path(tempfile.mkdtemp(prefix='cells-'))
    F = {c: run.works(c, {}, (x.chain, {i: modbus.Line(p) for i, p in x.port.items()}), x.cal, None, x.maps, folder / c, 0) for c, x in h.items()}  # fmt: skip
    for c, x in h.items():
        x.bus, x.w.plant = F[c].bus, F[c].plant
        for at in x.bus.eyes:
            x.bus.eyes[at] = x.w.own.picture
    run.meet(F)
    go, hang, hung = [True], [0.0], set()

    def world():
        t = time.monotonic()
        while go[0]:
            time.sleep(0.01)
            n = time.monotonic()
            for x in reversed(h.values()):
                x.world(n - t)
            t = n

    threading.Thread(target=world, daemon=True).start()
    a, b = (F[c] for c in names)
    man = {c: simcell.Person(f.plant, B) for c, f in F.items()}
    old = a.plant.tick

    def tick(dt):
        if hang[0]:
            z, hang[0] = hang[0], 0.0
            time.sleep(z)
        old(dt)
        hung.update(m.name for f in F.values() for m in f.plant.m.values() if 'stood still' in (m.latch or ''))
        for c, f in F.items():
            man[c].tick(f.cell)

    a.plant.tick = tick
    for f in F.values():
        f.shop.care.rest()
    T = threading.Thread(target=a.run, kwargs=dict(others=[b]), daemon=True)
    T.start()
    m = {c: next(iter(f.cell.m.values())) for c, f in F.items()}
    t0 = time.monotonic()

    said = {c: '' for c in names}
    stops = []  # sentences of stops that nobody has planted: another program has kept this computer busy

    def press():
        """A person presses what each page asks for. The lift gets its power back only when the axis cell has shut its shutter."""
        for c, x in m.items():
            h[c].w.ok = h[c].w.shut = True
            f = x.latch or x.fault
            if f and f != said[c]:
                stops.append(f'{c}: {f}')
            said[c] = f
            word = dict(SAFE_OFF='cell reset', FAULT='cell reset', STANDBY='cell start').get(x.state)
            word = word or x.state == 'READY' and (x.check and 'cell seen' or x.hold and 'cell go on')
            word and x.words()[0] in ('off', 'fault', 'stopped') and ask(
                c, word
            )  # while the shutter is open the page only says that it waits

    def until(g, sec, text, person=True):
        t = last = time.monotonic()
        show and print(f'  {t - t0:5.1f} s  waits: {text}?', *(f'{c} {x.state} {x.latch or x.fault}' for c, x in m.items()), sep=' | ', flush=True)  # fmt: skip
        while time.monotonic() - t < sec:
            if g():
                return True
            time.sleep(0.05)
            if person and time.monotonic() - last > 1.0:
                last = time.monotonic()
                press()
        bad.append(f'{text}: ' + ', '.join(f'{c} {x.state} {x.words()} {F[c].bus.err}' for c, x in m.items()))

    ask = lambda c, a_, x=None: F[c].page.q.put((c, a_, x))
    fine = lambda: all(x.state in ('READY', 'RUN') and not x.hold and not x.check for x in m.values())  # noqa: E731
    until(fine, 90.0, 'the cells do not get ready')
    a.shop.add(SHORT['Axis'][0], SHORT['Axis'][1])
    for c in names:
        ask(c, 'list go')
    until(lambda: m['Lift'].state == 'RUN' and m['Lift'].moving, 150.0, 'the axis cell orders no tray')
    hang[0] = 0.6
    until(lambda: m['Lift'].latch, 3.0, 'the program hung and the lift goes on', person=False)
    if 'Lift' not in {c for c in names for n in hung if m[c].name == n}:
        bad.append(f'the sentence does not say that the program hung: {m["Lift"].latch}')
    said |= {c: x.latch or x.fault for c, x in m.items()}
    until(fine, 90.0, 'what the page asks for does not help')
    until(lambda: (F['Lift'].cell.handing or {}).get('want') is not None or B.w['Axis'].own.trays[1], 400.0, 'the lift does not come up')  # fmt: skip
    until(lambda: B.w['Axis'].own.trays[1], 120.0, 'the axis cell does not take the tray')
    until(lambda: not F['Lift'].cell.handing and m['Lift'].state != 'SAFE_OFF' and not m['Lift'].latch, 60.0, 'the lift does not go on after the shutter is shut')  # fmt: skip
    until(lambda: m['Axis'].job and m['Axis'].state == 'RUN' and m['Axis'].moving, 60.0, 'the axis cell does not begin')
    a.over = True
    T.join(20.0)
    on = [(c, k, i) for c, x in h.items() for k, q in x.M.items() if q.kind in ('DIO8', 'RL8') for i, v in enumerate(q.coil) if v]  # fmt: skip
    on += [d for x in h.values() for d, q in x.dr.items() if q.st == 0x27]
    if T.is_alive() or on:
        bad.append(f'after the end something is still on: {on}')
    go[0] = False
    late = {c: f.bus.late for c, f in F.items()}
    print(f'Axis and Lift in one program as on real hardware: {time.monotonic() - t0:.0f} s, {a.ticks} rounds, {a.slow} late, late rounds of the drives {late}, {len(stops)} stops because this computer was busy, wrong {len(bad)}', *bad, sep='\n   ' if bad else ' ')  # fmt: skip
    return 1 if bad else 0


def main():
    if '--live' in sys.argv:
        return together('-v' in sys.argv) if 'Axis' in sys.argv else live(show='-v' in sys.argv)
    names = [c for c in cells.CELLS if c in sys.argv]
    if '--test' not in sys.argv and not names:
        print(__doc__)
        return 1
    bad, n = [], 0
    long, show = '--long' in sys.argv, bool(names)
    J = [(c, show, long) for c in names or cells.CELLS]
    if show:
        R = map(both, J)
    else:
        pool = multiprocessing.get_context('spawn').Pool(3)
        R = workers.results(pool, both, J)
    for c, k, b, cell_s, own in R:
        bad, n = bad + b, n + k
        print(f'{c}: {k} faults of wires, drives and modules, wrong {len(b)}, {cell_s:.0f} s of the cell in {own:.0f} s', flush=True)  # fmt: skip
    print(f'simwire.py: {n} planted faults, wrong {len(bad)}', *bad, sep='\n  ')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
