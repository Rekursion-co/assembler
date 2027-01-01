"""Starts the control program with what the first line really has: the machines, drives and modules of planning/first_line.csv, and not those of the whole study.
site.json is the one that run.py --templates writes. The drives, their numbers and their makes stand on the simulated cable as design/FirstLine/Electrical/drives.csv lists them, the modules on their lines as in rails.csv.
All machines are switched on together and begin a job. Then the line is built wrong in many ways, and the program has to say what is wrong. Everything runs in calculated time through the stand-ins of standin.py.
"""

import csv, json, pathlib, random, re, sys, time, types

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import air, ethercat, line, modbus, modules, recipes, registers, ring, run, runtime as R, bus as B, simhw, simring, standin

E = H.parent / 'FirstLine/Electrical'
CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
[recipes.short(c) for c in CFG['machines'].values()]  # little heat and short waits, test_process.py runs the real ones


def built():
    """What stands in the first line by its own lists: rows of its drives, its modules."""
    rd = lambda f: list(csv.DictReader(open(E / f, encoding='utf-8-sig', newline='')))
    rails, free = {r['rail'] for r in rd('rails.csv')}, {(r['rail'], r['slot']) for r in rd('empty_modules.csv')}
    return rd('drives.csv'), [
        r for r in modules.addresses() if r['rail'] in rails and (r['rail'], r['slot']) not in free
    ]


LOAD = dict(
    fc=3, form='int32 hi', places=[0, 2, 4, 6]
)  # registers of the load cell module as registers.py would find them, made up


class Line:
    """The first line with its program, in calculated time. change(q) may spoil what is built or what site.json says."""

    def __init__(s, change=lambda q: None, only=None):
        D, rails = built()
        q = types.SimpleNamespace(
            site=dict(run.first_site(), lines={str(i): f'line{i}' for i in range(1, 9)}),
            units=ethercat.layout([r['drive'] for r in D]),
            number=ethercat.numbers(),
            make={r['drive'].partition('.')[0]: r['board'] for r in D},
            rails=rails,
            silent=[],
            open=set(),
        )
        change(q)
        s.q, s.t, s.next = q, 0.0, 0.0
        names = only or q.site['installed']
        cfg = dict(machines={m: dict(CFG['machines'][m], serve={}) for m in names}, interlocks=[p for p in CFG['interlocks'] if all(k in names for k in p)])  # fmt: skip
        there = [r for r in rails if r['machine'] in names]
        s.old = standin.time, ethercat.time, ethercat.threading
        standin.time = ethercat.time = types.SimpleNamespace(monotonic=lambda: s.t, sleep=lambda dt: None)
        ethercat.threading = types.SimpleNamespace(Thread=lambda target, args=(), daemon=True: types.SimpleNamespace(start=lambda: target(*args), is_alive=lambda: False, join=lambda *a: None))  # fmt: skip
        s.w = w = simhw.World(cfg, there, random.Random(5))
        for i in range(1, 9):
            w.port.setdefault(i, simhw.SimPort({}, random.Random(i), 0.0, 0.0))
        w.port[int(q.site['safety']['line'])].M[int(q.site['safety']['address'])] = simhw.switch(lambda: w.power)
        s.warm = simhw.SimModule('AI8')  # the board A4 with its thermistors
        s.C = {'power': 31.0, 'D1': 28.0, 'D2': 27.0, 'room': 22.0}
        s.warm.ana = lambda i: s.volts(i)
        if q.site.get('air'):
            w.port[int(q.site['air']['line'])].M[int(q.site['air']['address'])] = s.warm
        [setattr(w.M[k], 'silent', True) for k in q.silent]
        s.used, s.wire = 0.0, simring.Wire(len(q.units), 'ethercat_back' in q.site)
        s.wire.cut |= q.open
        s.wire.look()
        ring.sight = lambda card: s.wire.plugs()[card == q.site.get('ethercat_back')]
        standin.install(w, q.units, number=q.number, make=q.make, wire=s.wire, spent=s._spent)
        tab = [r for r in run.on_the_rails(q.site) if r['machine'] in names]
        servo = [d for c in cfg['machines'].values() for a in c['axes'].values() if a['kind'] == 'servo' for d in a['drives']]  # fmt: skip
        s.chain, lines = run.real(q.site, tab, servo)
        lines = {i: modbus.Line(w.port[i]) for i in lines}  # the ports are open, now without waiting for each byte
        s.bus = type('Counted', (B.Bus,), dict(step=lambda b, dt: [b._small(d) for d in b.small], now=property(lambda b: s.t, lambda b, v: None)))(cfg, tab, s.chain, lines, w.cal(), maps=registers.known() | dict(TC1=simhw.TC, LC3=LOAD))  # fmt: skip
        run.safety_input(s.bus, q.site['safety'])
        m = run.air_input(s.bus, q.site['air']) if q.site.get('air') else None
        s.plant = R.Plant(cfg, s.bus, None, {})
        s.air = (
            air.Air('line', air.of_board(s.bus, m, air.table()), s.plant.j, clock=lambda: 1.8e9 + s.t) if m else None
        )
        s.gate = ring.Gate(s.chain, s.plant.j, lambda: s.t) if s.chain and s.chain.master.ring else None

    def volts(s, i):
        """mV at an input of the board, by the wires of Electrical/Cabinets/connections.csv and its settings."""
        ai = WORDS[3 + i]
        pin = {7: 'J10: 3', 8: 'J10: 8', 9: 'J11: 3', 10: 'J11: 8', 1: 'J7: 3'}.get(ai, '')
        far = WARM.get(pin, '')
        return (
            5000
            if pin == 'J7: 3' and far == 'A4'
            else round(air.volts(s.C[far.split()[0]])) if far.endswith('thermometer') else 0
        )

    def _spent(s, sec):
        s.used += sec

    def pull(s, *cut):
        s.wire.cut = set(cut)
        s.wire.look()

    def __enter__(s):
        return s

    def __exit__(s, *a):
        standin.time, ethercat.time, ethercat.threading = s.old

    def go(s, until, sec):
        """The program in rounds of 10 ms, the drives in rounds of 4 ms, each serial line twice in a round of the program."""
        end = s.t + sec
        while s.t < end:
            s.used = 0.0
            s.chain and s.chain.cycle(s.t)
            s.t += max(ethercat.CYCLE, s.used)
            if s.t >= s.next:
                s.next += 0.01
                s.w.step(0.01)
                [s.bus.poll_line(i) for i in s.bus.row for _ in range(2)]
                s.plant.tick(0.01)
                s.gate and s.gate.tick()
                s.air and s.air.tick()
                for m in s.plant.m.values():
                    m.release = bool(m.serving)  # the person presses the button
                if until():
                    return True
        return False

    def ready(s):
        for _ in range(3):
            for state, order in (('STANDBY', 'reset'), ('READY', 'start')):
                for m in s.plant.m.values():
                    if m.state != 'READY':
                        setattr(m, order, True)
                s.go(lambda: all(m.state in (state, 'READY') for m in s.plant.m.values()), 9.0)
            if all(m.state == 'READY' for m in s.plant.m.values()):
                return ''
        return '; '.join(f'{n}: {m.state} {m.latch or m.fault}' for n, m in s.plant.m.items() if m.state != 'READY')

    def jobs(s, sec=12.0, pulls=()):
        """All machines begin their job together. Short ones come to their end, the others have to go on without a fault: their whole lists run in test_hardware.py."""
        M = s.plant.m
        left = {n for n, m in M.items() if m.cfg['moves'].get(R.JOB)}
        begun = set()
        t0 = s.t
        pulls = list(pulls)  # (s after the beginning, cables that are open from then on)

        def push():
            while pulls and s.t - t0 > pulls[0][0]:
                s.pull(*pulls.pop(0)[1])
            for n in list(left - begun):
                if M[n].taken(R.JOB) and s.plant.ask(n, R.JOB):
                    begun.add(n)
            return s.t - t0 > sec or any(m.state in ('FAULT', 'NEED_PERSON') for m in M.values())

        s.go(push, sec + 1.0)
        kept = {
            a for p in s.plant.pairs for a, b in (p, p[::-1]) if b in begun
        }  # its partner works in the same room, so it has to wait
        bad = [f'{n} does not begin its job' for n in sorted(left - begun - kept)]
        bad += [f'{n}: {m.state} {m.latch or m.fault}' for n, m in M.items() if m.state not in ('READY', 'RUN')]
        bad += [
            f'{n} stands still in its job'
            for n in begun
            # refs: axes that still have to pass their home switch after the power came. Between that and the first move it rests for less than a second
            if M[n].state == 'RUN' and M[n].since > 2.0 and not (M[n].k or M[n].moving or M[n].todo or M[n].refs)
        ]
        return len(begun), sum(M[n].state == 'READY' for n in begun), bad


def lists(bad):
    """The program and the lists of the first line have to mean the same drives and rails."""
    D, rails = built()
    site = run.first_site()
    want, have = {r['drive'] for r in D}, set(run.on_the_cable(site))
    if want != have:
        bad.append(f'site.json expects other motors than the lists of the first line: {sorted(want ^ have)[:6]}')
    mine = {r['rail'] for r in run.on_the_rails(site) if r['machine'] in site['installed']}
    if mine != {r['rail'] for r in rails if r['machine'] in site['installed']}:
        bad.append('site.json expects other rails than the lists of the first line')
    key = lambda L: {(r['rail'], r['slot'], r['module']) for r in L if r['machine'] in site['installed']}
    if odd := key(run.on_the_rails(site)) ^ key(rails):
        bad.append(f'site.json expects other modules than the lists of the first line: {sorted(odd)[:6]}')
    order = [n for _, n, *_ in run.cable_list(site)]
    wires = [r for r in csv.DictReader(open(E / 'connections.csv', encoding='utf-8-sig')) if r['use'] == 'EtherCAT from drive to drive' and re.match('IN|NET in', r['to_terminal'])]  # fmt: skip
    if order != [r['to_device'] for r in wires]:
        bad.append('the cable goes from drive to drive in another order than the program expects')
    return len(D), len(order), len(mine)


LAST = len({r['drive'].partition('.')[0] for r in built()[0]})  # the cable from the last drive back to the computer
PULLS = (
    (2.0, (20,)),
    (3.5, ()),
    (5.0, (0,)),
    (6.5, ()),
    (8.0, (LAST,)),
    (9.5, (31,)),
    (10.5, ()),
)  # one cable after the other while all machines work, two at once never. The first and the last one lead to the computer


def two_ways(x, bad):
    """After the jobs: a second cable opens too. Only the machines between the two may stop, and they have to say why."""
    M = x.plant.m
    x.pull(12)
    # the program asks one drive after the other, and then waits until the contacts are calm. No break may take longer to find
    x.go(lambda: False, ring.EVERY * len(x.chain.master.names) * ethercat.CYCLE + ring.CALM + 0.5)
    if any(m.state in ('FAULT', 'NEED_PERSON') for m in M.values()):
        bad.append('one open cable stops a machine')
    if x.chain.master.ring.cable(12) not in x.gate.blocked():
        bad.append(f'one open cable: the page says {x.gate.blocked() or "nothing"}')
    x.pull(12, 15)
    x.go(lambda: False, 3.0)
    cut = set(x.chain.master.names[12:15])
    hit = {k for k, m in M.items() if any(d.partition('.')[0] in cut for a in m.cfg['axes'].values() if a['kind'] == 'servo' for d in a['drives'])}  # fmt: skip
    down = {k: m.latch or m.fault for k, m in M.items() if m.state in ('FAULT', 'NEED_PERSON')}
    if set(down) != hit:
        bad.append(f'two open cables: these stop {sorted(down)}, and these hang between them {sorted(hit)}')
    if not all('two cables are open' in str(v) for v in down.values()):
        bad.append(f'two open cables: a machine says {[v for v in down.values() if "two cables" not in str(v)][:1]}')
    if any(x.w.dr[d].st == 0x27 for d in x.w.dr if d.partition('.')[0] in cut):
        bad.append('a motor without data still turns')
    x.pull()
    x.go(lambda: not x.chain.master.lost and not x.gate.blocked(), 20.0)
    if x.chain.master.lost or x.gate.blocked():
        bad.append('the drives do not come back after both cables are in again')
    return len(hit)


def cabinets(bad):
    """The thermometers of the cabinets, over the wires, the settings of the board and the bus into the program: each cabinet reads its own, heat stops the list of a product, a dead board stops no machine."""
    with Line(only=['N04']) as x:
        x.ready()

        def go(sec):
            for _ in range(int(sec / 10)):
                x.t += 10.0
                [x.bus.poll_line(int(x.q.site['air']['line'])) for _ in range(12)]
                x.air.tick()

        go(300)
        got = {c: x.air.T.get(c) for c in x.C}
        bad += [
            f'the thermometer {c} has {t} °C and the program reads {got[c]}'
            for c, t in x.C.items()
            if got[c] is None or abs(got[c] - t) > 0.2
        ]
        said = x.air.view()
        bad += [f'cool cabinets, and the page says {said}'] * bool(said)
        list_ = line.Line(x.plant, rows=[dict(r, machine='N04') for r in line.table()[:1]])
        list_.air = x.air
        x.C['D2'] = 39.6
        go(900)
        if 'cabinet D2 was too warm' not in list_.begin('X1') or list_.unit:
            bad.append('D2 is too hot, and a new product begins')
        x.C['D2'] = 27.0
        go(900)
        if x.air.accept(air.GO, 'D2') or list_.begin('X1'):
            bad.append('D2 is cool, somebody has pressed Go on, and nothing begins')
        x.warm.silent = True
        go(300)
        if len(x.air.view()) != 4 or x.air.blocked():
            bad.append(f'a dead board of the thermometers: {x.air.view()} {x.air.blocked()}')
    with Line(only=['N04']) as x:
        x.warm.silent = True
        if why := x.ready() or x.jobs(sec=3.0)[2]:
            bad.append(f'a dead board of the thermometers stops N04: {why}')


def unit(q, name):
    return next(i for i, u in enumerate(q.units) if ethercat.name_of(u) == name)


def swap(q, a, b):
    i, j = unit(q, a), unit(q, b)
    q.units[i], q.units[j] = q.units[j], q.units[i]


NAME = 'D1-10'
WRONG = (
    ('a drive is missing', lambda q: q.units.pop(unit(q, NAME)), f'No answer from {NAME}'),
    ('a drive too many', lambda q: q.units.insert(unit(q, 'D1-14'), ['D2-28.1', None, None, None]), f'Not on the list: number {ethercat.numbers()["D2-28"]}'),  # fmt: skip
    ('two drives swapped', lambda q: swap(q, 'D1-10', 'D1-11'), 'D1-11) stands where number 10 (D1-10) belongs'),
    ('a drive without a number', lambda q: q.number.update({NAME: 0}), f'number 0 stands where number 10 ({NAME})'),
    ('numbers counted from 1 to 44', lambda q: q.number.update({ethercat.name_of(u): i + 1 for i, u in enumerate(q.units)}), 'stands where'),  # fmt: skip
    ('our own drive where an axis can fall', lambda q: q.make.update({NAME: 'D4'}), f'{NAME} should be a CL57E-4A, but our own D4'),  # fmt: skip
    ('a bought drive where ours should stand', lambda q: q.make.update({'D1-11': 'CL57E-4A'}), 'D1-11 should be a D4, but another drive'),  # fmt: skip
    ('no drive answers', lambda q: q.units.clear(), 'no drive answers'),
    ('two cables are open', lambda q: q.open.update((5, 9)), 'No answer from'),
    (
        'one cable is open and there is no second way',
        lambda q: (q.open.add(9), q.site.pop('ethercat_back')),
        'No answer from',
    ),
    ('site.json expects the whole study', lambda q: q.site.update(installed=[]), 'No answer from'),
    ('a machine that is not there', lambda q: q.site['installed'].append('H-Mill-drill'), 'No answer from'),
)
QUIET = (
    ('the empty rail is expected', lambda q: q.site.update(empty_rails=[]), 'N02'),
    ('a module is dead', lambda q: q.silent.append(('N04', '', '2')), 'N04'),
    (
        'the load cell module of the test cell is not there',
        lambda q: q.silent.append(('E-Harness', '', '4')),
        'E-Harness',
    ),
    ('a load cell module is expected that nobody buys', lambda q: q.site.update(empty_places=[]), 'N17'),
)


def main():
    t, bad = time.time(), []
    n = lists(bad)
    hit = 0
    with Line() as x:
        if len(x.chain.master.units) != n[1]:
            bad.append(f'{len(x.chain.master.units)} drives on the cable')
        why = x.ready()
        why and bad.append(f'the first line does not get ready: {why}')
        did, whole, more = (0, 0, []) if why else x.jobs(pulls=PULLS)
        bad += more
        hit = two_ways(x, bad)
        far = x.t
    seen = 0
    with Line(
        lambda q: q.site.pop('ethercat_back')
    ) as x:  # the same without the second way: the test has to see that machines stop
        x.ready()
        x.pull(20)
        x.go(lambda: False, 1.0)
        if any('lost from the bus' in str(m.latch or m.fault) for m in x.plant.m.values()):
            seen += 1
        else:
            bad.append('one way only: an open cable is not noticed')
    cabinets(bad)
    for what, change, words in WRONG:
        try:
            with Line(change, ['N04', 'N13']) if 'whole' not in what else Line(change, ['N04']):
                bad.append(f'{what}: not noticed')
        except RuntimeError as e:
            standin.time, ethercat.time, ethercat.threading = KEEP
            if words in str(e):
                seen += 1
            else:
                bad.append(f'{what}: says {e}')
    for what, change, m in QUIET:
        with Line(change, [m]) as x:
            if m in x.ready():
                seen += 1
            else:
                bad.append(f'{what}: {m} gets ready all the same')
    for what, add, words in (('an axis that can fall on our own drive', 'H-Mill-drill', 'H-Mill-drill/Z4 can fall'), ('a machine that site.json does not name', None, 'does not stand under "installed"')):  # fmt: skip
        site = run.first_site()
        site['installed'] += [add] if add else []
        m = 'H-Mill-drill'
        L = run.missing(CFG, site, [], [m]).get(m, [])
        if any(words in w for w in L):
            seen += 1
        else:
            bad.append(f'{what}: not said, {L[:3]}')
    site = run.first_site()
    asks = set()
    for m, L in run.missing(CFG, site, [], site['installed']).items():
        bad += [f'{m}: {w}' for w in L if 'can fall' in w or 'installed' in w]
        asks |= {m for w in L if 'registers of the LC3' in w}
    if asks != {'E-Harness'}:
        bad.append(f'registers of a load cell module are asked for at {sorted(asks)}, only E-Harness has one')
    total = len(WRONG) + len(QUIET) + 3
    print(f'program on the first line: {len(run.first_line())} machines, {n[1]} drives with {n[0]} motors, {n[2]} rails, {did} jobs begun together and {whole} of them done, {far:.0f} s of calculated time | {sum(bool(c) for _, c in PULLS)} network cables pulled one after the other meanwhile, two at once stop {hit} machines | built wrong in {total} ways, noticed {seen} | {time.time() - t:.0f} s | wrong {len(bad)}', *bad, sep='\n   ' if bad else ' ')  # fmt: skip
    return bad


WORDS = [
    int(v, 16)
    for v in next(csv.DictReader(open(H.parent / 'Electrical/cabinet_board.csv', encoding='utf-8')))['words'].split()
]
WARM = {r['from_terminal']: r['to_device'] for r in csv.DictReader(open(H.parent / 'Electrical/Cabinets/connections.csv', encoding='utf-8-sig')) if r['from_device'] == 'A4'}  # fmt: skip
WARM |= {r['to_terminal']: r['from_device'] for r in csv.DictReader(open(H.parent / 'Electrical/Cabinets/connections.csv', encoding='utf-8-sig')) if r['to_device'] == 'A4'}  # fmt: skip
KEEP = standin.time, ethercat.time, ethercat.threading
if __name__ == '__main__':
    sys.exit(1 if main() else 0)
