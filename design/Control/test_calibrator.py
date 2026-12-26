"""Does the added module N22 calibrate every kind of sensor? The control program is the real one, the card C1 and the sensors run their real programs too, and between them lies the physics of physics/nest.py.
At the end every sensor is put in front of known things, and what it shows is compared with them. Then faults are planted, and each has to end where it should: a bad sensor is refused, a bad machine stops. python test_calibrator.py
"""

import concurrent.futures as F, json, math, pathlib, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(H), str(H.parents[1] / 'physics')]
import calibrator, modbus
from calibrator import PRESS, SLED
from nest import Nest
from runtime import Plant, TICK
from sim import SimBus

N22 = H.parent / 'Modules/N22'
GEO = {r['name']: float(r['value']) for r in calibrator.rd(N22 / 'geometry.csv')}
RECIPE = {r['sensor']: r for r in calibrator.rd(N22 / 'recipes.csv')}
LONG = 200  # s: longest time for one sensor


def start(c, machine, sensor, seed, fault, cal):
    """Bus, simulated nest and control program, switched on and ready for a job."""
    import eyes

    bus = SimBus(c)
    bus.cfg, bus.quick = c, set()  # as the real bus has them
    nest = Nest(sensor, seed, fault)
    nest.follow(bus, machine)
    E = eyes.Eyes(bus, None, cal=dict(modules=dict(cal, N22=dict(card=modbus.Line(nest)))), table={})
    q = E.meter[machine]
    q = getattr(q, 'cal', None) or q
    q.pool = None  # the simulated card answers at once
    got = []
    P = Plant(c, bus, None, None, E)
    m = P.m[machine]
    note = P.j.note
    P.j.note = lambda **r: (got.append(r), note(**r))[1]
    [P.tick() for _ in range(40)]
    m.reset = True
    P.tick()
    m.start = True
    [P.tick() for _ in range(60)]
    return bus, nest, P, m, q, got


def run(sensor, seed=1, fault='', spoil=None):
    """The bench of N22: one sensor, one job. Gives what the test has to know about it."""
    P = json.loads((N22 / 'plan.json').read_text(encoding='utf-8'))
    bus, nest, P, m, q, got = start(
        dict(machines=P['machines'], interlocks=[]), 'N22', sensor, seed, '' if fault == 'stop' else fault, {}
    )
    past = calibrator.PAST
    if spoil == 'stuck':
        bus.stuck['D3-02.1'] = True
    if spoil == '24 V':
        q.recipe[sensor] = dict(q.recipe[sensor], supply_V='24')
    if spoil == 'short table':
        calibrator.PAST = 0.98
    assert P.ask('N22', f'calibrate {sensor}'), (m.state, m.fault)
    n = 0
    while m.job and m.state in ('READY', 'RUN') and n < 60000:
        P.tick(TICK)
        n += 1
        if fault == 'stop' and n == 1500:
            m.stop = True
    calibrator.PAST = past
    done = [r for r in got if r.get('check') == 'calibrate']
    v = done[-1]['value'] if done else {}
    card = calibrator.Card(modbus.Line(nest))
    power = 0 if fault == 'card silent' else card.get('nest_supply') + card.get('output')
    out = dict(
        state=m.state,
        fault=m.fault,
        passed=bool(v and v['passed'] and done[-1]['ok']),
        why=v.get('why', ''),
        home=all(abs(nest.axis(a)) < 0.01 for a in (SLED, PRESS)),
        power=power,
        seconds=n * TICK,
        report=nest.report(),
    )
    nest.close()
    return out


def wrong(sensor, report):
    """What a calibrated sensor shows against what is really there."""
    r, S = RECIPE[sensor], report['shows']
    if any(x is None for _, _, x in S):
        return 'does not switch'
    off = [x - t for _, t, x in S]
    if r['how'] == 'distance':
        # each machine sets its own zero with a part of the same kind, so that only the shape of the line counts here
        zero = sum(off) / len(off)
        bad = max(abs(x - zero) for x in off)
        return '' if bad <= float(r['good']) and abs(zero) < 0.3 else f'{bad:.4f} mm wrong, zero {zero:+.3f} mm'
    if r['how'] == 'force':
        return '' if max(map(abs, off)) <= float(r['good']) else f'{max(off, key=abs):+.2f} N wrong'
    if r['how'] == 'metal':
        return (
            '' if [s[0] for s in S] == ['on', 'off'] and max(map(abs, off)) <= float(r['good']) else f'switches at {S}'
        )
    if r['how'] == 'beam':  # between both limits, with 15 % for the lamp above and what noise does to a slow rise
        return (
            ''
            if float(r['from']) / 10 * 0.8 < S[0][2] < float(r['to']) / 10 * 1.25
            else f'switches at {S[0][2]:.0f} nW/mm2'
        )
    if r['how'] == 'card':
        return '' if abs(off[0]) < 2.0 else f'sees white at {S[0][2]:.1f} mm'
    return '' if S[0][2] == 1 else 'does not send'


def guest(sensor='F1 222 N', seed=3):
    """The same inside N21: its head takes every sensor from the insert, lays it into the nest, waits, and puts it back into its own pocket."""
    import modules

    bad = []
    P = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    c = modules.join(dict(machines=dict(N18=P['machines']['N18']), interlocks=[]), ['N21', 'N22'])
    if 'N22' in c['machines']:
        return ['N22 stands alone although N21 is there'], 0, 0.0
    del c['machines']['N18']
    bus, card, P, m, _, _ = start(c, 'N21', sensor, seed, '', dict(N21=dict(tester='none')))
    at = {r['place']: [float(r[k]) for k in 'xyz'] for r in calibrator.rd(H.parent / 'Modules/N21/places.csv')}['park']
    head = lambda: [
        bus.position(c['machines']['N21']['axes'][a]['drives'][0]) / c['machines']['N21']['axes'][a]['per_mm'] + at[i]
        for i, a in enumerate(('N21/X1', 'N21/Y2', 'N21/Z3'))
    ]
    r = RECIPE[sensor]
    off = [float(r[f'nozzle_{k}_mm']) for k in 'xyz']
    down, write = [], bus.write

    def valve(a, v):
        if a == ('N21', '2', 6) and v != (bus.outs.get(a) or 'off'):
            down.append((v, [a - b for a, b in zip(head(), off)], card.axis(SLED), card.axis(PRESS)))
        write(a, v)

    bus.write = valve
    if not P.ask('N21', f'calibrate {sensor}'):
        return [f'N21 does not take the job: {m.state} {m.fault}'], 0, 0.0
    n = 0
    while m.job and m.state in ('READY', 'RUN') and n < 400000:
        high = head()[2]
        P.tick(TICK)
        n += 1
        if (abs(card.axis(SLED)) > 0.05 or card.axis(PRESS) > 0.05) and high < at[2] - 0.1:
            bad.append('the head is down while N22 moves')
            break
    if m.fault or m.state != 'READY':
        bad.append(f'N21 ends in {m.state}: {m.fault}')
    t = next(q for q in calibrator.rd(N22 / 'tray.csv') if q['sensor'] == sensor)
    pockets = int(t['columns']) * int(t['rows'])
    nest = [234.0, GEO['load_y'], GEO['plane_z']]
    if len(down) != 4 * pockets:
        bad.append(f'the vacuum switched {len(down)} times for {pockets} sensors')
    for i in range(0, len(down) - 3, 4):
        a, b, d, e = down[i : i + 4]
        if (
            math.dist(a[1], e[1]) > 0.02
            or math.dist(b[1], nest) > 0.3
            or math.dist(d[1], nest) > 0.3
            or abs(a[1][2] - float(t['bottom_z'])) > 0.02
        ):
            bad.append(f'sensor {i // 4 + 1} is taken or laid down at a wrong place')
    return bad, pockets, n * TICK


# fault: sensor and a part of the reason. A bad sensor is refused, and the machine is ready for the next one
SENSORS = {
    'dead sensor': ('T1 30', 'no answer'),
    'other variant': ('T1 30', 'not T1 30'),
    'blind': ('T1 30', 'noisy'),
    'output': ('F1 222 N', 'job 4'),
    'hysteresis': ('F1 44 N', 'wrong at'),
    'empty nest': ('F1 890 N', 'is there a sensor'),
    'weak ': ('G1 S', 'too dark'),
    'weak  ': ('G1 R', 'too little light'),
    'weak': ('G1 X', 'too little light'),
}
# the machine is bad: it stops
MACHINE = {
    'scale turned': ('T1 60', 'scale shows'),
    'card silent': ('T1 60', 'does not answer'),
    'bridge open': ('F1 44 N', 'reports a fault'),
    'stop': ('T1 60', ''),
}
# the program or a drive is wrong
PROGRAM = {'stuck': 'T1 60', '24 V': 'F1 222 N', 'short table': 'F1 222 N'}


def main():
    bad, said = [], []
    with F.ProcessPoolExecutor(4) as pool:
        good = {(n, k): pool.submit(run, n, k) for n in RECIPE for k in (1, 2, 3)}
        sensors = {f: pool.submit(run, n, 5, f.strip()) for f, (n, _) in SENSORS.items()}
        machine = {f: pool.submit(run, n, 5, f) for f, (n, _) in MACHINE.items()}
        program = {f: pool.submit(run, n, 5, '', f) for f, n in PROGRAM.items()}
        inside = pool.submit(guest)
        slow = {}
        for (n, k), j in good.items():
            q = j.result()
            if q['fault'] or not q['passed']:
                bad.append(f'{n}: {q["fault"] or q["why"] or "no record"}')
            elif not q['home'] or q['power'] or q['report']['dead']:
                bad.append(f'{n}: not at home, the nest still has power, or the sensor is broken')
            elif w := wrong(n, q['report']):
                bad.append(f'{n}, piece {k}: {w}')
            slow[n] = max(slow.get(n, 0), q['seconds'])
        bad += [f'{n} takes {t:.0f} s' for n, t in slow.items() if t > LONG]
        said += [f'{n} {t:.0f} s' for n, t in slow.items()]
        for f, j in sensors.items():
            q = j.result()
            if q['fault'] or q['passed'] or SENSORS[f][1] not in q['why']:
                bad.append(f'planted: {f.strip()} of {SENSORS[f][0]} is not refused ({q["fault"] or q["why"]})')
        for f, j in machine.items():
            q = j.result()
            if q['state'] in ('READY', 'RUN') and not q['fault'] or q['passed'] or MACHINE[f][1] not in q['fault']:
                bad.append(f'planted: {f} does not stop the machine ({q["state"]} {q["fault"]})')
        q = program['stuck'].result()
        if 'N22/Y1' not in q['fault']:
            bad.append('planted: a sled that does not move is not noticed')
        q = program['24 V'].result()
        if q['passed'] or not q['report']['dead']:
            bad.append('planted: 24 V on a force button do no harm here')
        q = program['short table'].result()
        if not wrong(PROGRAM['short table'], q['report']):
            bad.append('planted: a table that ends below the range is not noticed')
        wrongs, pockets, t = inside.result()
    bad += wrongs
    said.append(f'inside N21 {pockets} sensors of one insert in {t / 60:.0f} min')
    print(
        '\n'.join(bad)
        or 'N22 calibrates and checks: '
        + ', '.join(said)
        + f'. {len(SENSORS) + len(MACHINE) + len(PROGRAM)} planted faults found'
    )
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
