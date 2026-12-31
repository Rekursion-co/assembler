"""Starts the factory: drives, terminal modules, cameras, meters, operator page and records in one program.
python run.py --templates            writes site.json and cameras.csv to be filled in once: network card, serial ports, vision computers, camera devices
python run.py --check [M1,M2]        says for every machine what is still missing before it may run
python run.py --pace                 measures for an hour whether this computer keeps time, see pace.py. Also with the name of a cell
python run.py --backup FOLDER        copies settings, signatures, bench tests, the measurement of --pace, learned pictures and records
python run.py --restore FOLDER       brings such a copy back, and first copies what stands here now
python run.py [CELL] --validation    for the person who tests the safety of the line (V1 to V11) or of one cell. Needs the first group of signatures, see release.py
python run.py Gauge                  a cell beside the line (Motors, Mill, Lathe, Gauge, Axis, Lift, LongMill): says what is still missing before it can run on hardware, see cellbus.py. Runs it when nothing is missing
python run.py Gauge --list           writes the work of one line into the list of this cell, before its program starts. --some also when a part of it cannot run yet
python run.py [M1,M2]                runs the named machines, or all that are ready. A machine that has not passed its bench test, or has something left to be taught, is left out
python run.py --test                 the whole program against simulated hardware in real time, with stops, lost cables and a program that hangs
The first start, step by step: START.md
Threads: the EtherCAT round every 4 ms, one for each RS485 line, the program itself every 10 ms. If the program stops answering for 0.3 s, the EtherCAT thread brakes every axis by itself.
The emergency stop does not depend on any of this: it is wired. Never yet run on real hardware."""

import csv, json, pathlib, secrets, sys, threading, time, traceback, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import runtime as R, air, bus as B, ethercat, modules, pace

SITE = dict(
    ethercat_card='eth1',
    ethercat_back='eth0',
    lines={str(i): f'/dev/assembler/line{i}' for i in range(1, B.LINES + 1)},
    safety=dict(
        line=8,
        address=60,
        channel=1,
        note='DIO8 module in the power cabinet, input 1: the output of the safety controller that drops at once, before the contactors open. It is the first module on line 8, see FirstLine/Electrical/bus.csv. Number it alone on the line with: python modbus.py --number PORT safety 1',
    ),
    air=dict(
        line=8,
        address=61,
        note='rail board R1 A4 in the power cabinet, the second module on line 8. It answers as AI8: thermistors in the cabinets power, D1 and D2 and in the room, Control/air.csv. Its address is in design/Electrical/cabinet_board.csv',
    ),
    turned=[],
    numbered=True,
    vision={'pc1': 'http://10.0.0.11:8090'},
    records='records/journal.jsonl',
    page=8080,
    installed=[],
    empty_rails=[],
    empty_places=[],
    note='installed: names of the machines whose drives and modules are connected now. Empty = all. At first the machines of the first line, see planning/first_line.csv. empty_rails: mounting rails of these machines that are not there yet. empty_places: modules on their rails that are not there, as rail/slot, because no program reads them. ethercat_card and ethercat_back: the two network ports where the cable to the first drive and the cable from the last drive end. Without the second cable leave ethercat_back empty. turned: names of the drives whose motor runs the wrong way. numbered: every drive carries its place on the line in its memory. vision: computers that the cameras hang on',
)
CAM = ('name', 'machine', 'camera', 'computer', 'device', 'exposure')
ALIVE = 0.3  # s without a sign of life from the program before the axes are braked
FRESH = 0.3  # s: an older answer of the safety input counts as stopped


def first_line():
    """Machines of the first line. planning/first_line.csv names the places that wait for the second one, and the options that can be added."""
    waits = {r['place'] for r in B.rd(H.parents[1] / 'planning/first_line.csv') if r['state'] in ('waits', 'option')}
    return [m for m in json.loads((H / 'plant.json').read_text(encoding='utf-8'))['machines'] if m not in waits]


def empty_rails():
    """Rails that wait although their machine works: N02 has a group of docks less at first."""
    waits = {r['place'] for r in B.rd(H.parents[1] / 'planning/first_line.csv') if r['state'] in ('waits', 'option')}
    return sorted({r['rail'] for r in B.rd(H / 'address.csv') if r['rail'] in waits and r['machine'] not in waits})


def empty_places():
    """Modules that the first line does without, because no program reads them."""
    return [f"{r['rail']}/{r['slot']}" for r in B.rd(H.parent / 'FirstLine/Electrical/empty_modules.csv')]


def on_the_rails(site):
    """The modules that are there: rows of address.csv without those of the empty rails and places."""
    gone, free = site.get('empty_rails', ()), site.get('empty_places', ())
    return [r for r in modules.addresses() if r['rail'] not in gone and f"{r['rail']}/{r['slot']}" not in free]


def on_the_cable(site):
    """{motor: row of the drive list} of the machines that stand here. Only their drives answer: the first line has fewer than the study."""
    here, more = site.get('installed'), set(site.get('modules', {}))
    study = set(json.loads((H / 'plant.json').read_text(encoding='utf-8'))['machines'])
    return {n: r for n, r in ethercat.listed().items() if r['machine'] in (more | set(here or study))}


def cable_list(site):
    """The drives in the order of the cable: place, name, number for its memory, kind, machines. For the person who numbers them."""
    L, no, kind = on_the_cable(site), ethercat.numbers(), ethercat.makes()
    out = []
    for i, u in enumerate(ethercat.layout(L)):
        n = ethercat.name_of(u)
        out.append((i + 1, n, no[n], kind.get(n, 'not in the lists of the first line'), ' '.join(sorted({L[d]['machine'] for d in u if d}))))  # fmt: skip
    return out


def cell_sites():
    """Network card, CAN adapter and serial ports of each cell, to be filled in. A cell may have a computer of its own: then only its part counts there."""
    import cellbus, cells

    out = {}
    own = dict(Lift='eth1', Axis='eth2', LongMill='eth3')  # they share the computer of their cabinet
    pages = ('Motors', 'Mill', 'Lathe', 'Gauge', 'Lift', 'Axis', 'LongMill')
    for i, c in enumerate(cells.CELLS):
        on = sorted({r['bus'].split()[-1] for r in cellbus.channels(c) if r['bus'].startswith('RS485')})
        out[c] = dict(ethercat_card=own.get(c, f'eth{i + 2}'), lines={n: f'/dev/serial/by-path/{c}-line{n}' for n in on}, page=8081 + pages.index(c))  # fmt: skip
        if cellbus.can(c):
            out[c]['can'] = f'can{i}'
        if c in ('Mill', 'LongMill'):
            out[c]['nc'] = ''  # folder of the milling programs
        if c == 'Axis':
            out[c]['camera'] = dict(device='/dev/v4l/by-path/Axis-camera', exposure=100)
    return out


def first_site():
    """site.json as it is written for the first line, with a code for the page."""
    return SITE | dict(page_code=f'{secrets.randbelow(10**8):08d}', installed=first_line(), empty_rails=empty_rails(), empty_places=empty_places(), cells=cell_sites())  # fmt: skip


def templates():
    for f, make in (
        (
            H / 'site.json',
            lambda f: f.write_text(json.dumps(first_site(), indent=1), encoding='utf-8'),
        ),
        (H / 'cameras.csv', cams),
    ):
        if f.exists():
            print(f.name, 'exists, left as it is')
        else:
            make(f)
            print(f.name, 'written')


def cams(f):
    import eyes, vision

    s = H / 'site.json'
    site = json.loads(s.read_text(encoding='utf-8')) if s.exists() else SITE
    here = site.get('installed')
    K = sorted({(m, c) for m, c, _ in vision.table() if not here or m in here})
    pc = list(site['vision'])
    n = -(-len(K) // len(pc))
    with open(f, 'w', newline='', encoding='utf-8') as g:
        w = csv.writer(g, lineterminator='\n')
        w.writerow(CAM)
        w.writerows((eyes.name(m, c), m, c, pc[i // n], '', 100) for i, (m, c) in enumerate(K))


def missing(cfg, site, rows, only=()):
    """What still stands in the way, for each machine."""
    import aims, eyes, registers

    out = C.defaultdict(list)
    taught = eyes.missing()
    blind = aims.untaught(cfg)
    known = registers.known()
    tab = on_the_rails(site)
    cable, kind = on_the_cable(site), ethercat.makes()
    for m, c in cfg['machines'].items():
        if only and m not in only:
            continue
        mine = [d for a in c['axes'].values() if a['kind'] == 'servo' for d in a['drives']]
        if any(d not in cable for d in mine):
            out[m].append(
                'it does not stand under "installed" in site.json, so its drives are not expected on the cable'
            )
        out[m] += [
            f'{a} can fall, and {d.partition(".")[0]} is our own drive D4: a CL57E-4A has to stand there (finding F140)'
            for d in mine
            if kind.get(d.partition('.')[0]) == 'D4'
            for a in ethercat.hangs([d])
        ]
        f = H / f'bench_{m}.json'
        if not f.exists():
            out[m].append('no bench test yet: python bench.py ' + m)
        elif not json.loads(f.read_text())['passed']:
            out[m].append('bench test not passed')
        out[m] += [f'to be taught with good parts: {", ".join(map(str, k[1:]))}' for k in taught if k[0] == m]
        out[m] += [
            f'registers of the {k} module not found yet: python registers.py {k} PORT ADDRESS'
            for k in sorted({r['module'] for r in tab if r['machine'] == m} & {'LC3', 'TC1', 'ENC2'} - set(known))
        ]
        used = {
            (o['camera']) for L in c.get('looks', {}).values() for v in L.values() for o in v if o['by'] == 'camera'
        }
        have = {r['camera'] for r in rows if r['machine'] == m and r['device'] != ''}
        out[m] += [f'camera without a device: {k}' for k in sorted(used - have)]
        out[m] += [
            f'offset of the camera not taught yet: three teaching runs with the test piece for {k[1]}'
            for k in blind
            if k[0] == m
        ]
    return {m: v for m, v in out.items()}


def merge(names):
    """All that the bench tests have measured, as the bus and the program want it."""
    cal = dict(edge={}, small={}, home={})
    learned = {}
    for m in names:
        f = H / f'bench_{m}.json'
        if f.exists():
            r = json.loads(f.read_text())
            cal['edge'].update(r.get('edge', {}))
            cal['small'].update(r.get('small', {}))
            learned.update(r.get('learned', {}))
    return cal, learned


class Alive(B.Bus):
    """The bus with threads: step() only does what belongs to the program, the lines run by themselves."""

    clock = staticmethod(time.monotonic)
    t0 = None
    now = property(
        lambda s: s.clock() - s.t0 if s.t0 is not None else 0.0, lambda s, v: None
    )  # real time, also while the program hangs: otherwise fresh answers would look old

    def begin(s):
        s.t0 = s.clock()
        s.sign = s.clock()
        s.over = False
        s.late = 0
        s.err = ''
        s.T = []
        for i in s.row:
            s.T.append(threading.Thread(target=s._line, args=(i,), daemon=True))
        if s.chain:
            s.T.append(threading.Thread(target=s._drives, daemon=True))
        [t.start() for t in s.T]

    def _line(s, i):
        while not s.over:
            try:
                s.poll_line(i)
            except Exception as e:
                s.err = f'line {i}: {type(e).__name__} {e}'
                for q in s.row[
                    i
                ]:  # an unplugged adapter: none of its modules can be believed any more, which stops their machines
                    q.lost = q.lost or f'{q.name}: adapter of line {i} does not work ({type(e).__name__})'
                time.sleep(0.5)  # then the port is opened anew
            time.sleep(0.0005)

    def _drives(s):
        n = s.clock()
        quiet = False
        while not s.over:
            try:
                s.chain.cycle(s.clock() - s.t0)
            except Exception as e:
                s.err = f'drives: {type(e).__name__} {e}'
                s.chain.bad += 1
                [setattr(d, 'ok', False) for d in s.chain.d.values() if s.chain.bad >= 3]
                time.sleep(0.2)
            if s.clock() - s.sign > ALIVE and not quiet:
                quiet = True
                [s.chain.halt(k) for k in s.chain.d]
                s.stuck = True
            if s.clock() - s.sign <= ALIVE:
                quiet = False
            n += B.CYCLE
            w = n - s.clock()
            if w > 0:
                time.sleep(w)
            elif w < -B.CYCLE:
                s.late += 1
                n = s.clock()

    stuck = False

    def step(s, dt):
        s.sign = s.clock()
        for d in s.small:
            s._small(d)

    def end(s, keep=()):
        """Orderly end: everything braked and switched off, all outputs off, then the threads. keep: machines that hold a piece by vacuum. Their valves and pumps stay on."""
        for k in s.chain.d if s.chain else ():
            s.chain.halt(k)
        time.sleep(0.25)
        for k in s.chain.d if s.chain else ():
            s.chain.torque(k, False)
        for k, q in s.mod.items():
            q.out = [v and k[0] in keep and carries(q, i) for i, v in enumerate(q.out)]
            q.mA = [m if q.kind == 'AO8' else 0.0 for m in q.mA]
        time.sleep(1.2)
        s.over = True
        [t.join(2) for t in s.T]


def carries(q, i):
    """Does output i of a module carry a piece: vacuum valve or vacuum pump? Nothing else stays on after the end."""
    first = {'DIO8': 9, 'RL8': 1}.get(q.kind)
    return bool(first) and q.uses.get(i + first, '').startswith(('Vacuum valve', 'Vacuum pump'))


class Factory:
    """Everything together. hardware: (chain, lines, safe) for the test, otherwise opened from site.json."""

    def __init__(s, cfg, site, names, eyes=None, hardware=None, cal=None, learned=None, journal=None, page=None):
        s.cfg = dict(
            machines={m: cfg['machines'][m] for m in names},
            interlocks=[p for p in cfg['interlocks'] if all(q in names for q in p)],
        )
        tab = [r for r in on_the_rails(site) if r['machine'] in names]
        D = [d for m in names for a in cfg['machines'][m]['axes'].values() if a['kind'] == 'servo' for d in a['drives']]
        chain, lines = hardware or real(site, tab, D)
        c0, l0 = merge(names)
        s.bus = Alive(s.cfg, tab, chain, lines, c0 if cal is None else cal)
        safety_input(s.bus, site['safety'])  # before the threads start: they are made for the lines that have modules
        watch = air_input(s.bus, site['air']) if site.get('air') else None
        s.bus.begin()
        t = time.monotonic()
        while time.monotonic() - t < 6.0 and (
            any(q.seen < 0 for q in s.bus.mod.values()) or chain and not all(d.ok for d in chain.d.values())
        ):
            s.bus.step(R.TICK)
            s.bus.safety()
            time.sleep(0.01)  # every module and drive has to answer first
        s.plant = R.Plant(
            s.cfg, s.bus, journal, l0 if learned is None else learned, eyes(s.bus) if eyes else None, True
        )
        import screen, line

        rows = line.table('line_aisle') if '--aisle' in sys.argv else None  # without N18, see inputs/line_aisle.csv
        s.line = line.Line(s.plant, pathlib.Path(journal).with_suffix('.line') if journal else None, rows)
        s.page = screen.Screen(s.plant, s.line)
        s.port = s.page.serve(page if page is not None else site['page'], code=site.get('page_code', ''))
        s.gate = s.air = None
        if watch:
            s.air = s.line.air = s.page.air = air.Air('line', air.of_board(s.bus, watch, air.table()), s.plant.j)
        else:
            print('site.json has no entry "air": nobody looks at the fans and mats of the cabinets', flush=True)
        if chain and getattr(chain.master, 'ring', None):
            import ring

            s.gate = s.line.gate = s.page.gate = ring.Gate(chain, s.plant.j, untested=ring.proof(chain.master.names))
        s.over = False
        s.ticks = s.slow = 0

    def gap(s):
        """The longest time between two exchanges with the drives since the start, in s."""
        return max((x.worst for x in getattr(s.bus.chain, 'lines', [s.bus.chain]) if hasattr(x, 'worst')), default=0.0)

    def gaps(s):
        return (
            f'longest gap between two rounds of the drives: {1000 * s.gap():.0f} ms. From 100 ms on all of them let go'
        )

    told = 0.0
    paced = None  # name of the file in which pace.py has written that this computer keeps time. None: a test

    def round(s, dt):
        s.plant.tick(dt)
        s.line.tick(dt)
        s.gate and s.gate.tick()
        s.air and s.air.tick()
        s.page.tick()
        s.ticks += 1
        if s.gap() > max(0.02, 1.2 * s.told):
            s.told = s.gap()
            print(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {s.gaps()}', flush=True)
            if s.paced is not None and pace.broke(s.told, s.paced):
                print('from now on this computer counts as too slow, see START.md section 2. What runs goes on')
        if s.bus.stuck:  # it hung for a moment: the axes were braked, so every running machine reports it
            s.bus.stuck = False
            for m in s.plant.m.values():
                if m.state == 'RUN':
                    m.latch = 'the program stood still for a moment: axes were braked'

    def close(s):
        print(s.gaps())
        keep = s.plant.holding()
        if keep:
            print('still holding a piece, valve and pump stay on:', ', '.join(keep))
        s.bus.end(keep)
        s.page.web.shutdown()
        s.page.web.server_close()

    def run(s, until=None, others=()):
        """The program's own round. Whatever goes wrong here, the axes are braked and the outputs switched off. others: cells that work hand in hand with this one, in the same round."""
        try:
            n = last = time.monotonic()
            while not s.over and not (until and until()):
                now = time.monotonic()
                dt = min(now - last, 0.05)
                last = now
                dt = max(dt, 0.001)
                for f in (s, *others):
                    f.round(dt)
                n += R.TICK
                w = n - time.monotonic()
                if w > 0:
                    time.sleep(w)
                else:
                    s.slow += 1
                    n = time.monotonic()
        except KeyboardInterrupt:
            pass
        finally:
            for f in (s, *others):
                try:
                    f.close()
                except Exception as e:  # the outputs of the other cell have to go off too
                    print('at the end:', type(e).__name__, e, flush=True)


def safety_input(bus, q):
    """The module that shows the state of the safety controller. An old answer or none counts as stopped."""
    import modbus

    i = int(q['line'])
    m = modbus.Module(bus.lines[i], int(q['address']), 'DIO8', 'state of the safety controller')
    bus.row[i].append(m)
    bus.quick.add(m)  # asked every second time on its line
    bus.safe_in = lambda: m.seen >= 0 and not m.lost and bus.now - m.seen < FRESH and m.di[int(q['channel']) - 1]
    return m


def air_input(bus, q):
    """The board that reads the thermometers of the cabinets. When it is silent, air.py says so and no machine stops for it."""
    import modbus

    m = modbus.Module(bus.lines[int(q['line'])], int(q['address']), 'AI8', 'thermometers of the cabinets')
    bus.row[int(q['line'])].append(m)
    return m


def real(site, tab, D, line=None):
    """Opens the real buses. line: the drives on the wire, when they are not all of the factory (bench)."""
    import modbus

    need = {int(r['line']) for r in tab} | {int(site[k]['line']) for k in ('safety', 'air') if site.get(k)}
    lines = {i: modbus.serial_line(site['lines'][str(i)]) for i in need}
    if not D:
        return None, lines
    facts = ethercat.listed()
    line = line or list(on_the_cable(site))
    m = ethercat.Soem(site['ethercat_card'], ethercat.layout(line), facts, site.get('numbered', True), site.get('read_back', False), ethercat.numbers(facts), ethercat.makes(), site.get('ethercat_back'))  # fmt: skip
    return ethercat.Chain(m, D, line, site.get('turned', ())), lines


OURS = ('site.json', 'cameras.csv', 'release.csv', 'pace.json', 'pace_*.json', 'bench_*.json', 'learned/**/*', 'records/**/*', 'registers*.json', 'ring.json')  # fmt: skip


def ours(folder):
    """The files that belong to one line that somebody has built. Nobody can make them again from the repository."""
    return sorted({f for g in OURS for f in folder.glob(g) if f.is_file() and f.name != 'bench_trials.json'})


def copy(a, b):
    """Copies these files from one folder into another and reads every copy back."""
    import shutil

    F = [f.relative_to(a) for f in ours(a)]
    for f in F:
        (b / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a / f, b / f)
    if wrong := [str(f) for f in F if (a / f).read_bytes() != (b / f).read_bytes()]:
        raise SystemExit(f'the copy differs from the original: {", ".join(wrong)}')
    return len(F)


def backup(to, here=H):
    """Copies what this line has learned, its signatures and its settings. Returns the folder of the copy."""
    to, day = pathlib.Path(to), time.strftime('%Y-%m-%d_%H%M%S')
    z = next(p for p in (to / (day + x) for x in ('', *(f'_{i}' for i in range(2, 100)))) if not p.exists())
    print(f'{copy(here, z)} files copied to {z}')
    return z


def restore(source, here=H):
    """Brings a copy back. What stands here now is copied first, beside it, so nothing is lost. Files that only this folder has stay."""
    source = pathlib.Path(source)
    if not (source / 'site.json').is_file():
        E = sorted(p.parent.name for p in source.glob('*/site.json'))
        print(f'{source} is no copy made by --backup: site.json is missing.' + (f' Name one of its folders: {", ".join(E)}' if E else ''))  # fmt: skip
        return 1
    if ours(here):
        print('first what stands here now:')
        backup(source.parent / 'before_restore', here)
    n, more = copy(source, here), [f for f in ours(here) if not (source / f.relative_to(here)).exists()]
    print(f'{n} files brought back from {source}')
    if more:
        print(f'{len(more)} files are younger than this copy and stay: {", ".join(str(f.relative_to(here)) for f in more[:9])}')  # fmt: skip
    print('now: python run.py --check. On another computer measure again with --pace')
    return 0


def test():
    """Three machines in real time through the page: start, a job each, emergency stop, a hanging program, an unplugged adapter, orderly end.

    It runs on any computer, also on a busy one. So it waits in the time of the program and its drives, which stand still in a gap, and it measures the longest gap against that of
    another program that only sleeps, up to three times. What a busy computer does to every program is no fault of ours, and no proof for the computer of the line either: that one is measured with --pace.
    """
    import random, urllib.request, tempfile, simhw, modbus

    cfg = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    names = ['N04', 'N13', 'H-Datum-fixture']
    tab = [r for r in B.rd(H / 'address.csv') if r['machine'] in names]
    sub = dict(machines={m: dict(cfg['machines'][m], serve={}) for m in names}, interlocks=[])
    bad = []
    w = simhw.World(sub, tab, random.Random(3), drop=0.002, spoil=0.002)
    hw = ethercat.Chain(w.master, list(w.dr)), {i: modbus.Line(p) for i, p in w.port.items()}
    own = max(hw[1]) + 1  # the safety input hangs alone on a line of its own
    hw[1][own] = modbus.Line(simhw.SimPort({60: simhw.switch(lambda: w.power)}, random.Random(5), 0.002, 0.002))
    site = dict(safety=dict(line=own, address=60, channel=1))
    folder = tempfile.mkdtemp()
    f = Factory(
        dict(machines=sub['machines'], interlocks=[]), site, names, None, hw, w.cal(), {}, folder + '/j.jsonl', 0
    )
    hang = [0.0]
    go = [True]
    tick0 = f.plant.tick
    load, lived = pace.Sleeper(), [0.0]

    def tick(dt):
        if hang[0]:
            z = hang[0]
            hang[0] = 0.0
            time.sleep(z)
        lived[0] += dt
        tick0(dt)

    f.plant.tick = tick

    def world():
        t = time.monotonic()
        while go[0]:
            n = time.monotonic()
            w.step(n - t)
            t = n
            time.sleep(0.004)

    threading.Thread(target=world, daemon=True).start()
    T = threading.Thread(target=f.run, daemon=True)
    T.start()
    u = f'http://127.0.0.1:{f.port}'
    M = lambda: json.loads(urllib.request.urlopen(u + '/state').read())['machines']

    def do(m, a, x=None):
        urllib.request.urlopen(
            urllib.request.Request(
                u + '/do', json.dumps(dict(machine=m, action=a, arg=x)).encode(), {'Content-Type': 'application/json'}
            )
        ).read()

    def until(g, sec):
        t, a, b = time.monotonic(), lived[0], hw[0].pace
        while min(lived[0] - a, hw[0].pace - b) < sec and time.monotonic() - t < 10 * sec:
            if g(M()):
                return True
            time.sleep(0.05)
        return False

    t0 = time.monotonic()

    def ok(v, s_):
        if not v:
            bad.append((s_, {m: [v_[k] for k in ('state', 'fault', 'hold', 'check', 'said')] for m, v_ in M().items()}))
            print(f'   {time.monotonic() - t0:5.1f} s wrong:', *bad[-1], f.bus.err, flush=True)

    def up():
        for _ in range(3):
            for a, st in (('reset', 'STANDBY'), ('start', 'READY')):
                [do(m, a) for m in names if M()[m]['state'] != 'READY']
                until(lambda q: all(v['state'] in (st, 'READY') for v in q.values()), 9.0 if a == 'reset' else 3.0)
            if all(v['state'] == 'READY' for v in M().values()):
                return True
        return False

    ok(up(), 'does not get ready')
    [do(m, 'job', 'nominal') for m in names]
    # before the first step each axis looks for its home switch: N04 needs 10.5 s for its three and 2.2 s for the step
    ok(until(lambda q: all(v['state'] == 'RUN' and v['step'] > 0 for v in q.values()), 20.0), 'jobs do not run')
    hang[0] = 0.6
    ok(until(lambda q: any('stood still' in v['fault'] for v in q.values()), 3.0), 'hanging program not noticed')
    [setattr(x, 'job', None) for x in f.plant.m.values()]
    [setattr(x, 'k', 0) for x in f.plant.m.values()]
    [x.taken() for x in f.plant.m.values()]
    ok(up(), 'does not recover from hanging')
    [do(m, 'job', 'nominal') for m in names]
    until(lambda q: all(v['state'] == 'RUN' and v['step'] > 0 for v in q.values()), 15.0)
    w.power = False
    ok(until(lambda q: all(v['state'] == 'SAFE_OFF' for v in q.values()), 3.0), 'emergency stop')
    w.power = True
    ok(not until(lambda q: any(v['state'] == 'RUN' for v in q.values()), 0.5), 'runs again by itself')
    held = {m: f.plant.m[m].job for m in names}
    ok(up(), 'does not recover from the emergency stop')
    ok(not until(lambda q: any(v['state'] == 'RUN' for v in q.values()), 1.0), 'a job goes on without being asked')
    ok(all(M()[m]['hold'] for m in names if held[m]), 'does not say that a job is waiting')
    for m in names:
        [do(m, 'seen', c['axis']) for c in M()[m]['check']]
        do(m, 'go on')
    ok(until(lambda q: all(q[m]['state'] == 'RUN' or not q[m]['job'] for m in names), 4.0), 'does not go on when asked')
    away = [
        m for m in names if M()[m]['job']
    ]  # stopped on the way, dropped, and brought home by a person with the page alone
    [do(m, 'stop') for m in away]
    ok(until(lambda q: all(q[m]['state'] == 'STANDBY' for m in away), 4.0), 'stop')
    [do(m, a) for m in away for a in ('drop', 'hand')]
    ok(up(), 'not ready in hand mode')
    ok(all(M()[m]['byhand'] for m in away), 'no hand mode')
    for _ in range(60):
        back = [m for m in away if M()[m]['way']]
        if not back and not any(M()[m]['job'] for m in away):  # the last step has no way left but still moves
            break
        [do(m, 'back') for m in back]
        time.sleep(0.15)
        until(lambda q: all(not q[m]['job'] for m in away), 15.0)
    [do(m, 'auto') for m in away]
    ok(until(lambda q: not any(q[m]['byhand'] for m in away), 2.0), 'hand mode does not end at home')
    ok(all(abs(z) < 0.3 for x in f.plant.m.values() for z in x.goal.values()), 'not at home')

    print(f'   {time.monotonic() - t0:5.1f} s jobs, stops and going on done', flush=True)

    def pull(i, sec, hit, what):
        """Pulls the adapter of a line and puts it back."""
        p = w.port[i] if i in w.port else hw[1][i].port
        read = p.read
        t1 = time.monotonic()
        p.read = lambda n: (_ for _ in ()).throw(OSError('adapter gone'))
        good = until(lambda q: all(q[m]['state'] in ('SAFE_OFF', 'FAULT') for m in hit), 1.5)
        took = time.monotonic() - t1
        late = 2 * load.worst(t1) if load.worst(t1) > 0.02 else 0.0  # a busy computer
        ok(good and took < 0.5 + late, f'{what}: not noticed within {0.5 + late:.2f} s, {took:.2f} s')
        print(f'   {what}: {len(hit)} machines stopped after {took:.2f} s', flush=True)
        w.power = (
            i != own
        )  # with the safety input gone, the emergency stop is pressed: nobody may believe the old answer
        time.sleep(sec)
        ok(i != own or not f.bus.safe_in(), f'{what}: an old answer is believed')
        w.power = True
        p.read = read
        ok(up(), f'{what}: does not recover')

    i = next(iter(w.port))
    hit = sorted({k[0] for k, q in f.bus.mod.items() if q in f.bus.row[i]})
    pull(i, 0.3, hit, 'adapter of a line pulled')
    pull(own, 0.6, names, 'adapter of the safety input pulled')
    x = f.plant.m[names[0]]  # an error in the program at one machine: the others go on
    whole = x.fault_now
    x.fault_now = lambda: 1 / 0
    ok(until(lambda q: 'ZeroDivision' in q[names[0]]['fault'], 1.0), 'error in the program not shown')
    ok(all(M()[m]['state'] == 'READY' for m in names[1:]), 'an error at one machine stops the others')
    valves = lambda m: [k for k, (r, i) in w.valve.items() if k[0][0] == m and w.M[r].coil[i]]
    ok(all(valves(m) for m in f.plant.holding()), 'a held piece falls when another machine has an error')
    x.fault_now = whole
    ok(up(), 'does not recover from an error in the program')
    m = 'H-Datum-fixture'
    [do(m, a) for a in ('stop', 'hand')]
    until(lambda q: q[m]['state'] == 'STANDBY', 3.0)
    do(m, 'hand')
    do(m, 'let go')
    ok(until(lambda q: not q[m]['holds'], 2.0) and (time.sleep(0.5) or not valves(m)), 'does not let go')
    do(m, 'auto')
    ok(up(), 'not ready after letting go')
    do(m, 'job', 'nominal')
    ok(until(lambda q: q[m]['holds'], 20.0), 'does not take the piece')
    late = f.bus.late
    print(f'   {time.monotonic() - t0:5.1f} s cables and program errors done', flush=True)
    extra = next(k for k, q in f.bus.mod.items() if k[0] == 'N13' and q.kind == 'RL8')
    f.bus.mod[extra].out[7] = True  # an output that carries nothing is on: it has to go off, held piece or not
    f.over = True
    T.join(6)
    holds = f.plant.holding()
    on = [
        (k, i)
        for k, q in w.M.items()
        if q.kind != 'AO8'
        for i, v in enumerate(q.coil)
        if v and not (k[0] in holds and carries(f.bus.mod[k], i))
    ]
    en = [d for d in hw[0].d if ethercat.state(hw[0].d[d].status) == 'enabled']
    go[0] = False
    if T.is_alive():
        bad.append('does not end')
    if m not in holds or not all(valves(h) for h in holds):
        bad.append('the end of the program lets a held piece fall')
    if on or en:
        bad.append(('left on after the end', on[:3], en[:3]))
    busy = load.close()
    if why := pace.own(f.gap(), busy):
        bad.append(why)
    print(f'   {f.gaps()}. A program that only sleeps had {1000 * busy:.0f} ms meanwhile')
    print(
        f'whole program in real time: {len(names)} machines, {len(w.dr)} drives, {len(w.M)} modules, {f.ticks} rounds, {f.slow} late, drive rounds {hw[0].rounds}, {late} late | wrong {len(bad)}',
        *bad,
        sep='\n   ' if bad else ' ',
    )
    return bad, busy


def wires(cell, site, hardware=None, cal=None, table=None, maps=None):
    """The bus of one cell with its threads, as soon as its modules answer. site: its part of site.json, under cells. hardware: (Drives, lines) for the test."""
    import cellbus, cells, modbus, odrive

    class Live(Alive, cellbus.Wires):
        pass

    if hardware is None:
        F, can = cellbus.facts(cell), cellbus.can(cell)
        hw = cellbus.bench(cell).get('can', {})  # the bench test starts without it and reads it
        chain = ethercat.Chain(ethercat.Soem(site['ethercat_card'], ethercat.layout(list(F)), F, True, site.get('read_back', False)), list(F), list(F), site.get('turned', ()), F)  # fmt: skip
        line = odrive.Line(odrive.Can(site['can']), [cellbus.motor(d, r, hw.get(d)) for d, r in can.items()]) if can else None  # fmt: skip
        hardware = cellbus.Drives(chain, line), {int(i): modbus.serial_line(p, cellbus.baud(cell, int(i))) for i, p in site['lines'].items()}  # fmt: skip
    more = {k: v for k, v in dict(table=table, maps=maps).items() if v is not None}
    bus = Live(cells.config([cell]), *hardware, cellbus.bench(cell) if cal is None else cal, **more)
    for at in bus.eyes if site.get('camera') else ():
        import camera

        cam = camera.Cam(site['camera']['device'], site['camera'].get('exposure', 100))
        bus.eyes[at] = lambda: camera.grey(cam.shot())  # noqa: B023
    bus.begin()
    t = time.monotonic()
    while time.monotonic() - t < 8.0 and any(q.seen < 0 for q in bus.mod.values()):
        bus.step(R.TICK)
        bus.safety()
        time.sleep(0.01)  # every module has to answer first. The drives do when their contactors are shut
    return bus


def works(cell, site, hardware=None, cal=None, table=None, maps=None, journal=None, page=None, nc=None):
    """One cell on its own wires, with the threads and the page of the line."""
    import cells, panel, screen, shop

    f = Factory.__new__(Factory)
    f.bus = wires(cell, site, hardware, cal, table, maps)
    f.cfg = f.bus.cfg
    f.plant = R.Plant(f.cfg, f.bus, journal, live=True)
    f.cell = cells.Cell(cell, f.plant)
    f.shop = shop.shop(f.cell, pathlib.Path(journal).with_suffix('.list') if journal else None)
    f.line = f.shop
    f.page = screen.Screen(f.plant, cells={cell: panel.Panel(f.cell, f.shop, nc)})
    f.port = f.page.serve(page if page is not None else site['page'], code=site.get('page_code', ''))
    f.over, f.ticks, f.slow, f.gate, f.air = False, 0, 0, None, None
    name = f.cell.name
    if any(name in (r['program'], *r['stops'].split()) for r in air.table()):
        f.air = f.shop.air = f.page.air = air.Air(name, air.of_cell(f.cell), f.plant.j, folder=pathlib.Path(journal).parent if journal else None)  # fmt: skip
    return f


def cell(names):
    """Starts one cell, or says what keeps it from starting. The axis cell and its lift give each other trays, so one program runs both."""
    import cellbus, cells

    if {*names} != {'Axis', 'Lift'} and (len(names) != 1 or names[0] not in cells.CELLS):
        print('one cell for each program, only Axis,Lift together: ' + ', '.join(cells.CELLS))
        return 1
    left = {c: cellbus.lacks(c) for c in names}
    sites = json.loads((H / 'site.json').read_text(encoding='utf-8')) if (H / 'site.json').exists() else {}
    for c in names:
        if c not in sites.get('cells', {}):
            left[c].append('site.json does not name its network card, CAN adapter and serial ports: python run.py --templates')  # fmt: skip
        elif cells.load(c)['cell'] == 'Axis' and not sites['cells'][c].get('camera'):
            left[c].append('site.json does not name the camera of the axis cell')
        if left[c]:
            print(f'{c}: NOT READY, {len(left[c])} things are missing', *left[c], sep='\n   ')
    if any(left.values()):
        return 1
    import release

    trial = '--validation' in sys.argv
    open_ = {c: release.unsigned(trial, place=c) for c in names}
    for c, left in open_.items():
        if left:
            print(f'{c} STAYS OFF: {len(left)} signatures are missing, see python release.py {c}')
            print('  ', '; '.join(f'{k} {why}' for k, why in left))
    if any(open_.values()):
        return 1
    if not trial and '--pace' not in sys.argv and (slow := pace.left(names[0])):
        print(f'{names[0]} STAYS OFF: {slow}')
        return 1
    (H / 'records').mkdir(parents=True, exist_ok=True)
    F = {}
    for c in names:
        site = sites['cells'][c] | dict(page_code=sites.get('page_code', ''))
        F[c] = works(c, site, journal=H / f'records/{c}.jsonl', nc=site.get('nc'))
        print(f'{c} runs. Page: port {F[c].port}')
    meet(F)
    first, *others = F.values()
    if '--pace' in sys.argv:
        return pace.say(pace.measure(list(F.values()), names[0]))
    if trial:
        for f in F.values():
            f.page.note = 'SAFETY TESTS ARE RUNNING. This cell is not released. Only the person who does the tests gives orders, nobody reaches into it'
        print(first.page.note)
    first.paced = '' if trial else names[0]
    first.run(others=others)
    return 0


def waiting(path):
    """How many jobs of this list are not finished. Only read: shop.py would judge a job that was cut off, and that belongs to the program of the cell."""
    state = {}
    for l in path.read_text(encoding='utf-8').splitlines() if path.exists() else ():
        try:
            r = json.loads(l)
        except ValueError:
            continue  # cut short by a power cut
        if 'nr' in r:
            state[r['nr']] = r.get('state', state.get(r['nr']))
    return sum(s in ('waits', 'runs', 'look') for s in state.values())


def fill(cell, path, nc='', some=False):
    """Puts the work of one line onto the list that shop.py keeps on the disk. ('' or why not, what first_line() counted).
    Not from the page: to look at all programs of a mill takes many minutes, and the program of a running cell may not stand still.
    """
    import shop

    q = cell.q['cell']
    if q == 'Lift':
        return 'the axis cell orders the trips of its lift by itself', {}
    if q in ('Mill', 'LongMill') and not (nc and pathlib.Path(nc).is_dir()):
        return 'site.json has to name the folder of the milling programs, as nc of this cell (finding F04)', {}
    if left := waiting(path):
        return f'{left} jobs still stand on it. Finish or skip them first', {}
    new = shop.shop(cell)
    n = new.first_line(nc)
    if n['cannot'] and not some:
        return f"{n['cannot']} of {n['can'] + n['cannot']} jobs cannot run: " + '; '.join(n['why']), n
    path.parent.mkdir(parents=True, exist_ok=True)
    old = shop.shop(cell, path)
    for r in new.L:
        old.add(r['name'], r['spec'], r['minutes'], r['why'])
    return '', n


def lists(names):
    """python run.py CELL --list"""
    import simcell, socket

    sites = json.loads((H / 'site.json').read_text(encoding='utf-8')) if (H / 'site.json').exists() else {}
    bad = 0
    for c in names:
        site = sites.get('cells', {}).get(c, {})
        with socket.socket() as s:
            s.settimeout(1.0)
            if site.get('page') and s.connect_ex(('127.0.0.1', int(site['page']))) == 0:
                print(f'{c}: its program runs. End it first, it would not read the new list')
                bad += 1
                continue
        # a simulated cell only lends its tables here
        why, n = fill(simcell.world([c])[2][c], H / f'records/{c}.list', site.get('nc', ''), '--some' in sys.argv)
        print(f'{c}: NOT WRITTEN, {why}' if why else f"{c}: {n['can']} jobs wait on the list, {n['cannot']} cannot run")
        bad += bool(why)
    return 1 if bad else 0


def meet(F):
    """The axis cell and its lift know each other from now on. F: name -> Factory."""
    import shop, trays

    trays.meet({c: f.cell for c, f in F.items()})
    shop.pair({c: f.shop for c, f in F.items()})


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('-')]
    only = a[0].split(',') if a else []
    if '--templates' in sys.argv:
        templates()
        return 0
    if '--test' in sys.argv:
        # a computer that stands still itself proves nothing about the program, so then once more
        for left in (2, 1, 0):
            bad, busy = test()
            if not bad or busy < pace.LIMIT:
                break
            print(
                f'this computer was too busy for this test: a program that only sleeps stood still for {1000 * busy:.0f} ms. '
                + ('Once more' if left else 'Nothing is proved: run it again when the computer has less to do'),
                flush=True,
            )
        return 1 if bad else 0
    if '--drives' in sys.argv:
        s = H / 'site.json'
        site = json.loads(s.read_text(encoding='utf-8')) if s.exists() else first_site()
        print('place on the cable, drive, number for its memory, kind, machines')
        [print(f'{p:4} {n} {a:4}  {k:10} {m}') for p, n, a, k, m in cable_list(site)]
        return 0
    if '--backup' in sys.argv:
        backup(sys.argv[sys.argv.index('--backup') + 1])
        return 0
    if '--restore' in sys.argv:
        return restore(sys.argv[sys.argv.index('--restore') + 1])
    import cells

    if {*only} & {*cells.CELLS}:
        return lists(only) if '--list' in sys.argv else cell(only)
    if not (H / 'site.json').exists() or not (H / 'cameras.csv').exists():
        print('first: python run.py --templates, then fill in site.json and cameras.csv')
        return 1
    import products

    site = json.loads((H / 'site.json').read_text(encoding='utf-8'))
    cfg = modules.join(
        products.join(json.loads((H / 'plant.json').read_text(encoding='utf-8'))), site.get('modules', {})
    )
    rows = B.rd(H / 'cameras.csv')
    only = only or site.get('installed') or list(cfg['machines'])
    miss = missing(cfg, site, rows, only)
    ready = [m for m in only if not miss[m]]
    for m in only:
        print(f'{m:26}', 'ready' if not miss[m] else '; '.join(miss[m]))
    print(f'{len(ready)} of {len(only)} machines ready')
    import release

    trial = '--validation' in sys.argv
    left = release.unsigned(trial)
    if left:
        print(f'THE LINE STAYS OFF: {len(left)} signatures are missing, see python release.py')
        print('  ', '; '.join(f'{k} {why}' for k, why in left))
    slow = '' if trial or '--pace' in sys.argv else pace.left()
    if slow:
        print('THE LINE STAYS OFF:', slow)
    if '--check' in sys.argv or not ready or left or slow:
        return 0 if len(ready) == len(only) and not left and not slow else 1
    import eyes

    where = {(r['machine'], r['camera']): site['vision'][r['computer']] for r in rows}
    J = H / site['records']
    J.parent.mkdir(parents=True, exist_ok=True)
    loop = json.loads((H / 'learned/loop.json').read_text()) if (H / 'learned/loop.json').exists() else None
    f = Factory(
        cfg,
        site,
        ready,
        lambda b: eyes.Eyes(b, eyes.http(where), cal=dict(loop=loop, modules=site.get('modules', {}))),
        journal=J,
    )
    if '--pace' in sys.argv:
        return pace.say(pace.measure([f]))
    f.paced = ''
    if trial:
        f.page.note = 'SAFETY TESTS ARE RUNNING. The line is not released. Only the person who does the tests gives orders, nobody goes inside the guard'
        print(f.page.note)
    print(
        f'running. Page: http://this-computer:{f.port}'
        if site.get('page_code')
        else f'running. Page only on this computer: http://127.0.0.1:{f.port}. For a tablet, set page_code in site.json'
    )
    f.run()
    return 0


if __name__ == '__main__':
    sys.exit(main())
