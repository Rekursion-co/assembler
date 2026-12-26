"""N22 alone on a bench: a person lays one sensor after another into the nest, closes the lid and presses Enter.

    python3 bench.py "T1 30" --net eth0 --card /dev/ttyUSB0     calibrates sensors of this kind, names in ../recipes.csv
    python bench.py --test                                      anywhere, with made-up drives and person. Card and sensor run their real programs, see physics/nest.py

The same program as in the line does the work: runtime.py watches both axes, calibrator.py measures. Results go to records.jsonl in the folder where it is started.

It does not start before a person who may judge them has signed the hazards of the bench in ../hazards.csv. --trial lets the trials run before that.

The lid has two switches. Each works a relay of its own with forced contacts, and both relays cut the 48 V of the motors. That works without this program.
The program reads one contact of each relay through the inputs X1 and X2 of the card C1. It starts only when both have opened since the last sensor and both are closed now, so a relay that sticks is noticed at the next sensor.
"""

import argparse
import json
import pathlib
import sys
import threading
import time

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parents[1] / 'Control'))
import calibrator  # noqa: E402
import eyes  # noqa: E402
from runtime import TICK, Plant  # noqa: E402

BOTH = 0b11000  # bits of the register inputs: X1 and X2
APART = 0.5  # s: longest time in which only one of the two relays may have moved


def unsigned(hazards):
    """Hazards of the bench that nobody has signed yet. Without these signatures only trials are allowed."""
    return [r['hazard'] for r in hazards if r['where'] == 'N22 on a bench' and not (r['checked_by'].strip() and r['date'].strip())]


class Lid:
    """What the two relays of the lid say. read() gives the register inputs of C1."""

    def __init__(s, read, clock):
        s.read, s.clock = read, clock
        s.bits, s.since, s.opened, s.stuck, s.last = 0, None, False, '', -1.0

    def look(s):
        if s.clock() - s.last < 0.05:
            return
        s.last = s.clock()
        try:
            s.bits = s.read() & BOTH
        except calibrator.LOST:
            s.bits = 0
        if s.bits in (0, BOTH):
            s.since = None
            s.opened = s.opened or not s.bits
        else:
            s.since = s.since or s.clock()
            if s.clock() - s.since > APART:
                s.stuck = f'relay {2 if s.bits & 8 else 1} of the lid has opened and the other one has not: cut the power and change it'

    def safe(s):
        s.look()
        return s.bits == BOTH and not s.stuck


class Table:
    def __init__(s, bus, cfg, card, clock, said=print, records=None, later=True):
        s.bus, s.said, s.records = bus, said, records
        s.lid = Lid(lambda: card.get('inputs'), clock)
        bus.safe_in = s.lid.safe
        s.eyes = eyes.Eyes(bus, None, cal=dict(modules=dict(N22=dict(card=card.line))), table={})
        s.eyes.meter['N22'].card = card  # one card, one lock
        if not later:
            s.eyes.meter['N22'].pool = None
        s.plant = Plant(cfg, bus, None, None, s.eyes)
        s.m = s.plant.m['N22']
        s.got = []
        note = s.plant.j.note
        s.plant.j.note = lambda **r: (s.got.append(r), note(**r))[1]

    def spin(s, sec, until=lambda: False):
        t0 = s.bus.now
        while s.bus.now - t0 < sec:
            s.plant.tick(TICK)
            if until():
                return True
        return until()

    def start(s):
        """Enter was pressed: reset, start, and the way to READY."""
        if s.lid.stuck:
            return s.lid.stuck
        if not s.lid.opened:
            return 'open the lid first: both of its relays have to show that they let go'
        if not s.lid.safe():
            return 'the lid is open'
        s.m.reset = True
        s.spin(0.3)
        s.m.start = True
        return '' if s.spin(12.0, lambda: s.m.state == 'READY') else f'not ready: {s.m.fault or s.m.state}'

    def one(s, sensor):
        """Calibrates the sensor in the nest. Gives its record, or a text that says why there is none."""
        why = s.start()
        if why:
            return why
        s.lid.opened = False
        s.got.clear()
        if not s.plant.ask('N22', f'calibrate {sensor}'):
            return f'the job was not taken: {s.m.fault or s.m.state}'
        s.spin(800.0, lambda: not s.m.job or s.m.state not in ('READY', 'RUN'))
        r = next((q for q in s.got if q.get('check') == 'calibrate'), None)
        if r is None or r['ok'] is not True or s.m.state != 'READY':
            return f'stopped: {s.m.fault or s.lid.stuck or "the lid was opened" if s.m.state != "READY" else "no record"}'
        if s.records:
            with open(s.records, 'a', encoding='utf-8') as f:
                f.write(json.dumps(r['value']) + '\n')
        return r['value']


def test():
    """A person who opens and closes the lid, and one of the relays that sticks."""
    sys.path.insert(0, str(HERE.parents[2] / 'physics'))
    import modbus
    from nest import Nest
    from sim import SimBus

    bad = []

    def table(sensor):
        cfg = dict(machines=json.loads((HERE / 'plan.json').read_text(encoding='utf-8'))['machines'], interlocks=[])
        bus = SimBus(cfg)
        bus.cfg, bus.quick = cfg, set()
        nest = Nest(sensor, 4)
        nest.follow(bus, 'N22')
        nest.lid(0, 0)
        t = Table(bus, cfg, calibrator.Card(modbus.Line(nest)), lambda: bus.now, later=False)
        bus.safety = lambda: setattr(bus, 'safe', t.lid.safe()) or bus.safe
        t.spin(0.5)
        return t, nest

    t, nest = table('F1 222 N')
    if 'lid is open' not in t.start():
        bad.append('it starts with an open lid')
    nest.lid(1, 1)
    t.spin(0.5)
    r = t.one('F1 222 N')
    if not isinstance(r, dict) or not r['passed']:
        bad.append(f'the first sensor: {r}')
    if 'open the lid' not in str(t.one('F1 222 N')):
        bad.append('a second sensor without opening the lid')
    nest.lid(0, 0)
    t.spin(0.5)
    nest.lid(1, 1)
    t.spin(0.5)
    r = t.one('F1 222 N')
    if not isinstance(r, dict) or not r['passed']:
        bad.append(f'the second sensor: {r}')
    nest.lid(1, 0)  # only one relay lets go
    t.spin(1.0)
    nest.lid(1, 1)
    t.spin(0.5)
    if 'relay 2' not in str(t.one('F1 222 N')):
        bad.append('planted: a relay that sticks is not noticed')
    t, nest = table('F1 222 N')
    nest.lid(1, 1)
    t.spin(0.5)
    tick, n = t.plant.tick, [0]

    def open_lid(dt):
        n[0] += 1
        if t.m.job and t.bus.position('D3-02.2') > 1000:
            nest.lid(0, 0)
        tick(dt)

    t.plant.tick = open_lid
    r = t.one('F1 222 N')
    at = t.bus.position('D3-02.2')
    t.spin(1.0)
    if isinstance(r, dict) or t.m.state == 'RUN' or t.bus.enabled('D3-02.2') or abs(t.bus.position('D3-02.2') - at) > 1:
        bad.append(f'planted: the lid opens while the press moves: {t.m.state} {r}')
    row = dict(where='N22 on a bench', hazard='Crushing', checked_by='', date='')
    if unsigned([row]) != ['Crushing'] or unsigned([dict(row, checked_by='A. Person')]) != ['Crushing'] or unsigned([dict(row, checked_by='A. Person', date='2027-01-31')]):
        bad.append('the signatures are read wrongly')
    print('\n'.join(bad) or 'bench: two sensors calibrated, open lid, sticking relay, a lid opened on the way and a missing signature are noticed')
    return len(bad)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('sensor', nargs='?')
    a.add_argument('--net', help='network card with the step drive D4')
    a.add_argument('--card', help='serial port of the card C1')
    a.add_argument('--trial', action='store_true', help='for the trials S1 to S9 only: runs before the hazards are signed')
    a.add_argument('--test', action='store_true')
    a = a.parse_args()
    if a.test:
        return test()
    names = [r['sensor'] for r in calibrator.rd(HERE / 'recipes.csv')]
    if a.sensor not in names or not a.net or not a.card:
        print('sensor, --net and --card are needed. Sensors:', ', '.join(names))
        return 1
    left = unsigned(calibrator.rd(HERE / 'hazards.csv'))
    if left and not a.trial:
        print('Nobody has signed these hazards in hazards.csv:', ', '.join(left) + '. The press can crush a finger. For the trials of trials.csv start with --trial and have somebody beside you who has worked with drives.')
        return 1
    import ethercat
    import modbus
    import run

    facts = ethercat.listed()
    units = ethercat.layout(['D3-02.1', 'D3-02.2'])
    master = ethercat.Soem(a.net, units, facts, numbered=False)
    cfg = dict(machines=json.loads((HERE / 'plan.json').read_text(encoding='utf-8'))['machines'], interlocks=[])
    card = calibrator.Card(modbus.serial_line(a.card))
    bus = run.Alive(cfg, [], ethercat.Chain(master, ['D3-02.1', 'D3-02.2']), {}, {})
    t = Table(bus, cfg, card, time.monotonic, records=pathlib.Path('records.jsonl'))
    bus.begin()
    try:
        while True:
            t.spin(0.5)
            print(f'Lay a sensor {a.sensor} in, contacts down, and close the lid. Enter starts, q ends.')
            word = []
            q = threading.Thread(target=lambda: word.append(input()), daemon=True)
            q.start()
            t.spin(1e9, lambda: not q.is_alive())
            if word and word[0].strip().lower() == 'q':
                return 0
            r = t.one(a.sensor)
            print(r if isinstance(r, str) else ('GOOD ' if r['passed'] else 'BAD  ') + r['number'] + ' ' + r['why'])
    finally:
        bus.end()


if __name__ == '__main__':
    raise SystemExit(main())
