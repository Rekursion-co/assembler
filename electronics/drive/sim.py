"""Runs the program of the drive boards on a calculated motor: python sim.py [--check | --test]

Without a word it writes made/sim.csv and made/figures.csv. --check does the same and compares. --test breaks program, sensors, wires and machine one after the other: each fault has to turn a result red.
The steps of 1/16,000 s are done by motor.mjs with the program in program.mjs. Here stand the cases, the limits and the judgement. Under a minute.
"""

import csv
import io
import json
import math
import pathlib
import subprocess
import sys
import tempfile

import motor as M
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
WARM = 45.0  # degrees around the motor inside a machine, assumed
TOP = 110.0  # degrees that a winding may have for ever. Its wire is made for 155
CASE = {'A15': (18.0, 8.0), 'A15L': (15.0, 6.0), 'M36': (12.0, 3.0), 'M20': (28.0, 8.0)}  # K for 1 W: case to air (10 W/m2K on its skin), winding to case. Assumed


def settings():
    with open(HERE / 'settings.csv', encoding='utf-8') as f:
        return {r['name']: {k: v if k in ('name', 'motor', 'note') else int(v) for k, v in r.items()} for r in csv.DictReader(f)}


SET = settings()
MOT = M.motors()


def screw(mu, newton):
    """M3 x 0.5: Nm at the shaft that the load alone gives, and Nm of friction. Flank 60 degrees, middle of the thread 2.675 mm. The bearing adds 0.5 mNm."""
    r, slope, rub = 1.3375e-3, math.atan(0.5 / (math.pi * 2.675)), math.atan(mu / math.cos(math.radians(30)))
    up, down = newton * r * math.tan(slope + rub), newton * r * math.tan(rub - slope)
    return (up - down) / 2, (up + down) / 2 + 5e-4


def plant(name, newton=0.0, at=0.0, mu=0.15, **more):
    """The machine for one kind of board. The windings are warm (R + 15 %), the magnets 5 % weaker than drawn."""
    q = SET[name]
    m = MOT[q['motor']]
    h, _ = M.halls(q['motor'])
    v = dict(R=m['R'] * 1.15, L=m['L'], psi=m['psi'] * 0.95, pp=m['pp'], J=m['J'], a1=h[0], a2=h[1], b1=h[2], b2=h[3], ha0=12, hb0=-9, second=6, V=24.0)
    if q['rods']:
        push, fric = screw(mu, newton)
        lead = q['lead_um'] / 1000
        v |= dict(V=12.0, lead=lead, push=push, fric=fric + 1e-3, low=-0.25, high=q['stroke_um'] / 1000 + 0.25, J=m['J'] + 2e-8, rests=0.05, theta=2 * math.pi * at / lead, rods_=q['rods'], rod0=33.75 if name == 'a15' else 13.75)
    elif name == 'm20':
        v |= dict(fric=1e-3, push=0.0, J=m['J'] + 5e-7, theta=2 * math.pi * at)
    elif name == 'm36_pump':
        v |= dict(fric=0.01, crank=0.05, J=m['J'] + 2e-6, theta=at)
    elif name == 'm36_fan':
        v |= dict(fric=0.003, fan=0.075 / 314**2, J=m['J'] + 3e-5, theta=at)
    else:
        v |= dict(fric=0.02, J=m['J'] + 1e-6, theta=at)
    return v | more


def bench():
    out = [dict(name=k, set=SET[k], plant=plant(k, at=0.2 if SET[k]['rods'] else 0.13)) for k in ('a15', 'a15l', 'm20', 'm36_gear')]
    out[3]['plant'] |= dict(fric=0.002)  # without its load
    out.append(dict(name='', what='wires of the motor changed over', set=SET['a15'], plant=plant('a15', at=12.0, swap=1)))
    out.append(dict(name='', what='one Hall sensor dead', set=SET['a15'], plant=plant('a15', at=12.0, dead_a=1)))
    out.append(dict(name='', what='something in the way of the rod', set=SET['a15'], plant=plant('a15', at=12.0, high=20.0)))
    return out


IN = lambda mA: round(mA * 1000)  # noqa: E731


def cases():
    out = []

    def add(group, name, uses, ms, todo=(), like=None, **k):
        out.append(dict(group=group, name=name, uses=uses, set=SET[like or uses], ms=ms, todo=sorted(todo, key=lambda q: q[0]), **k))

    # ---- actuators: whole stroke and back against the load, from twelve places at power on
    for kind, newton in (('a15', 30.0), ('a15l', 45.0)):
        S = SET[kind]['stroke_um'] / 1000
        for i in range(12):
            at = S * (i + 0.37 * (i % 3) / 3) / 12
            add('stroke', f'{kind} from {at:.2f} mm', kind, 5200, [(150, 'ua', IN(20)), (2700, 'mark', 0), (2701, 'ua', IN(4)), (5190, 'mark', 0)], plant=plant(kind, newton, at), seed=11 + i)
        # small steps from both sides, warm sensors
        steps = [4 + 16 * q for q in (0.5, 0.52, 0.5, 0.48, 0.5, 0.504, 0.5, 0.496, 0.5)]
        todo = [(150, 'ua', IN(steps[0]))] + [(1500 + 250 * i, 'ua', IN(v)) for i, v in enumerate(steps[1:])] + [(1490 + 250 * i, 'mark', 0) for i in range(len(steps))]
        add('again', f'{kind} small steps', kind, 3700, todo, plant=plant(kind, newton, S / 3, drift_a=30, drift_b=-30, rod_gain=0.93, rod_off=10), want=steps)
        # stop of the supply in the middle, for 0.3 s
        add('cut', f'{kind} power cut on its way', kind, 3000, [(150, 'ua', IN(16)), (600, 'V', 0.0), (900, 'V', 12.0), (2990, 'mark', 0)], plant=plant(kind, newton, 0.0))
        # held without current, load pushing in, little friction
        add('hold', f'{kind} holds without current', kind, 3200, [(150, 'ua', IN(12)), (2000, 'mark', 0), (2001, 'ua', 0), (3190, 'mark', 0)], plant=plant(kind, newton, S / 2 - 1, mu=0.10))
        # in the way
        add('stall', f'{kind} blocked at half way', kind, 2500, [(150, 'ua', IN(20))], plant=plant(kind, 0.0, S / 3) | dict(high=S / 2))
        # wrong orders
        add('orders', f'{kind} 0 mA', kind, 900, [(150, 'mark', 0), (151, 'ua', 0), (890, 'mark', 0)], plant=plant(kind, newton, S / 2))
        add('orders', f'{kind} 3.5 mA', kind, 900, [(150, 'mark', 0), (151, 'ua', IN(3.5)), (890, 'mark', 0)], plant=plant(kind, newton, S / 2))
        add('beyond', f'{kind} 24 mA', kind, 2700, [(150, 'ua', IN(24)), (2690, 'mark', 0)], plant=plant(kind, newton, S * 0.7))
        add('blind', f'{kind} Hall sensor of the shaft breaks', kind, 1400, [(150, 'ua', IN(20)), (400, 'dead_a', 1)], plant=plant(kind, newton, 0.0))
        add('blind', f'{kind} Hall sensor of the rod breaks', kind, 1400, [(150, 'ua', IN(20)), (300, 'rod_dead', 1 if kind == 'a15' else 3)], plant=plant(kind, newton, S * 0.2))
        add('weak', f'{kind} 7 V', kind, 800, [(150, 'ua', IN(20)), (790, 'mark', 0)], plant=plant(kind, newton, S / 2) | dict(V=7.8))
    # ---- M36: from 24 angles
    for kind in ('m36_pump', 'm36_fan', 'm36_gear'):
        for i in range(24):
            add('start', f'{kind} from {15 * i} degrees', 'm36_gear', 2600 if kind == 'm36_fan' else 1600, [(20, 'ua', 24000)], like=kind, plant=plant(kind, at=math.radians(15 * i)), seed=i)
    add('flip', 'm36_gear wires changed over', 'm36_gear', 1400, [(0, 'flip', 1)], plant=plant('m36_gear'))
    add('flip', 'm36_gear wires as drawn', 'm36_gear', 1400, [], plant=plant('m36_gear'))
    add('half', 'm36_pump 2.5 V at RUN', 'm36_gear', 1600, [(20, 'ua', 2500)], like='m36_pump', plant=plant('m36_pump'))
    add('stand', 'm36_pump 0 V at RUN', 'm36_gear', 500, [], like='m36_pump', plant=plant('m36_pump'))
    add('stand', 'm36_fan runs out', 'm36_gear', 3500, [(20, 'ua', 24000), (2500, 'ua', 0)], like='m36_fan', plant=plant('m36_fan'))
    add('lock', 'm36_pump locked', 'm36_gear', 2500, [(20, 'ua', 24000)], like='m36_pump', plant=plant('m36_pump', at=1.0) | dict(locked=1))
    add('lock', 'm36_gear locked', 'm36_gear', 2500, [], plant=plant('m36_gear', at=1.0) | dict(locked=1))
    add('blind', 'm36_pump Hall sensor breaks', 'm36_gear', 1600, [(20, 'ua', 24000), (900, 'dead_a', 1)], like='m36_pump', plant=plant('m36_pump'))
    add('trip', 'm36_pump comparator trips', 'm36_gear', 1600, [(20, 'ua', 24000), (900, 'trip', 1), (902, 'trip', 0)], like='m36_pump', plant=plant('m36_pump'))
    add('hot', 'm36_pump chip at 110 degrees', 'm36_gear', 1600, [(20, 'ua', 24000), (900, 'warm', 110)], like='m36_pump', plant=plant('m36_pump'))
    # ---- M20: a quarter of a turn and back, cold and with the drift of its sensors
    for name, d in (('cold', 0), ('drift 0.5 mT', 37)):
        for i in range(4):
            add('turn', f'm20 {name} {i}', 'm20', 1700, [(150, 'ua', IN(20)), (900, 'mark', 0), (901, 'ua', IN(4)), (1690, 'mark', 0)], plant=plant('m20', at=0.02 + 0.05 * i, push=5e-3 * (i % 2)) | dict(drift_a=d * (1 if i < 2 else -1), drift_b=d * (1 if i % 2 else -1)))
    return out


def finds():
    return [dict(name=f'{k} {n}', uses=k, set=SET[k], plant=plant(k), gain=g, off=o, shaft=d) for k in ('a15', 'a15l') for n, g, o, d in (('as on the bench', 0.0, 0.0, 0.0), ('warm', 0.10, 10.0, 40.0), ('twice that', 0.20, 20.0, 80.0))]


def run(todo, benches, found=()):
    s = np.arange(-45, 45, 0.02)
    field = [round(float(v) * 1e3, 3) for v in M.rod_field(s)]
    with tempfile.TemporaryDirectory() as t:
        a, b = pathlib.Path(t) / 'cases.json', pathlib.Path(t) / 'results.json'
        a.write_text(json.dumps(dict(field=field, bench=benches, cases=todo, finds=list(found))), encoding='utf-8')
        r = subprocess.run(['node', str(HERE / 'motor.mjs'), str(a), str(b)], capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stderr)
        return json.loads(b.read_text(encoding='utf-8'))


if __name__ == '__main__':
    import time

    t = time.time()
    C = cases()
    got = run(C, bench(), finds())
    print(time.time() - t, 's')
    for q in got['taught']:
        print(q)
    print(got['lost'])
    for r in got['results']:
        print(r['group'], '|', r['name'], '|', round(r['x'], 3), r['state'], r['why'], 'om', round(r['om'], 1), 'first', r['first'], 'sup', round(r['supply_max'], 2), 'heat', round(r['heat'], 2), 'fits', r['fits'], [(m['ms'], round(m['x'], 3)) for m in r['marks']][:4])
