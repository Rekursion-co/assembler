"""Machines that are added to the line later. Each one brings its own plan: Modules/<name>/plan.json. The line runs without them.
site.json names them: "modules": {"N21": {"tester": "http://192.168.10.31:8091"}, "N22": {"card": "/dev/ttyUSB8"}}. run.py calls join(), instruments.py takes the board test from Tester and the calibration of sensors from calibrator.py.
N22 stands inside N21 when both are named, alone on a bench otherwise.
"""

import csv, json, pathlib, sys, urllib.request, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
LOST = 3.0  # s: longest wait for a module of the bus
JOINED = []  # names of the modules in the plan of this program


def plan(name):
    f = B / 'Modules' / name / 'plan.json'
    if not f.exists():
        raise FileNotFoundError(f'the module {name} has no plan: python Modules/{name}/src/jobs.py')
    return json.loads(f.read_text(encoding='utf-8'))


def join(P, names):
    """Puts the machines of the modules and the longer lists of their neighbours into the plan of the line."""
    import aims

    JOINED[:] = names
    for n in names:
        q = plan(n)
        aims.AIM.update(q['aim'])
        host = next((h for h in q.get('inside', {}) if h in names), None)
        for m, c in {} if host else q['machines'].items():
            assert m not in P['machines'], f'{m} is in the line already'
            P['machines'][m] = c
        for m, c in {**q['more'], **({host: q['inside'][host]} if host else {})}.items():
            old = P['machines'][m]
            for k in ('axes', 'moves', 'acts', 'looks', 'names'):
                if k in c:
                    old[k] = {**(old.get(k) or {}), **c[k]}
            old['products'] = sorted({*old.get('products', []), *c['products']})
            for a, (lo, hi) in c.get('reach', {}).items():
                old['axes'][a]['limits'] = [min(lo, old['axes'][a]['limits'][0]), max(hi, old['axes'][a]['limits'][1])]
            waits = {str(k): step for step, k in c.get('stops', {}).items()}
            if waits:
                old['waits'] = {**(old.get('waits') or {}), **{j: waits for j in c['products']}}
    return P


def home_of(name, names):
    """The machine of the plan to which the axes of a module belong."""
    return next((h for h in plan(name).get('inside', {}) if h in names), name)


def present():
    """Modules whose plan has been written, joined or not."""
    return sorted(f.parent.name for f in (B / 'Modules').glob('*/plan.json'))


def rows(names, key):
    """What the modules add to a table: address, drives or cameras."""
    return [r for n in names for r in plan(n)[key]]


def addresses():
    """address.csv with the lines of all modules. Who has no such machine never asks for them."""
    with open(H / 'address.csv', encoding='utf-8-sig', newline='') as f:
        return [*csv.DictReader(f), *rows(present(), 'address')]


class Tester:
    """The board test of N21. It presses nothing itself: the job has set the probes on the board and waits.

    tests.csv of a board says step by step what to switch, what to measure and between which limits. A variant has its own: board R1_N is tests_N.csv of R1. The loader is a small computer beside the machine, Modules/N21/src/loader.py.
    kind: on, off (name of an output of N21) | wait (seconds) | volts (channel 1 to 7 of the 0 to 5 V inputs, low, high. Channel 8 is the vacuum) | load (firmware file) | ask (a value that the program on the board has measured, low, high)
    """

    def __init__(s, bus, name, where, ask=None):
        s.bus, s.m, s.where = bus, name, where
        s.ask = ask or s.http
        q = bus.cfg['machines'][name]
        s.out = {o['use']: (o['slot'], int(o['channel'])) for o in q['outputs']}
        s.on = set()
        s.cal = None  # the calibrator, when N22 stands in this machine
        s.pool = F.ThreadPoolExecutor(1)

    def http(s, what):
        with urllib.request.urlopen(f'{s.where}/{what}', timeout=60) as r:
            return json.loads(r.read())

    def mods(s):
        return {q for k, q in getattr(s.bus, 'mod', {}).items() if k[0] == s.m}

    def off(s):
        """Power away from the board, whatever has happened."""
        for n in sorted(s.on):
            s.bus.write((s.m, *s.out[n]), 'off')
        s.on.clear()
        if s.cal:
            s.cal.off()

    def wait(s, sec):
        t0 = s.bus.now
        while s.bus.now - t0 < sec:
            yield

    def fresh(s, slot):
        """Until the module has answered once more. Without modules, in the simulation, half a second."""
        q = getattr(s.bus, 'mod', {}).get((s.m, '', slot))
        t0 = s.bus.now
        if q is None:
            yield from s.wait(0.5)
            return
        while q.lost or q.seen <= t0:
            if s.bus.now - t0 > LOST:
                raise OSError(q.lost or f'{q.name} does not answer')
            yield

    def asked(s, what):
        """An answer of the loader. Nothing else in the factory waits for it."""
        j = s.pool.submit(s.ask, what)
        t0 = s.bus.now
        while not j.done():
            if s.bus.now - t0 > 60:
                raise OSError('the loader does not answer')
            yield
        return j.result()

    def program(s, board):
        """Runs all steps and stops at the first one that is wrong."""
        got = {}
        board, _, variant = board.partition('_')
        try:
            table = B.parent / 'electronics' / board / f'tests{variant and "_" + variant}.csv'
            for r in csv.DictReader(open(table, encoding='utf-8-sig')):
                k, what = r['kind'], r['what']
                if k in ('on', 'off'):
                    s.bus.write((s.m, *s.out[what]), k)
                    (s.on.add if k == 'on' else s.on.discard)(what)
                elif k == 'wait':
                    yield from s.wait(float(what))
                elif k in ('load', 'ask'):
                    a = yield from s.asked(f'{k}?board={board}&what={what}')
                    if not a['ok']:
                        return dict(ok=False, value=got, why=f"{r['step']}: {a['why']}")
                    if k == 'ask':
                        got[r['step']] = v = float(a['value'])
                        if not float(r['low']) <= v <= float(r['high']):
                            return dict(ok=False, value=got, why=f"{r['step']}: {v:g}, not {r['low']} to {r['high']}")
                elif k == 'volts' and what in '1234567':
                    yield from s.fresh('4')
                    v = s.bus.level((s.m, '4', int(what))) / 1000.0
                    got[r['step']] = round(v, 3)
                    if not float(r['low']) <= v <= float(r['high']):
                        return dict(ok=False, value=got, why=f"{r['step']}: {v:.2f} V, not {r['low']} to {r['high']}")
                else:
                    raise ValueError(f'{board}: a test cannot do {k}')
            return dict(ok=bool(got), value=got, why='' if got else 'nothing was measured')
        except OSError as e:
            return dict(ok=None, value=None, why=str(e))
        finally:
            s.off()
