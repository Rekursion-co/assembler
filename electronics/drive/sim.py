"""Runs the program of the drive boards on a calculated motor: python sim.py [--check | --test]

Without a word it writes made/sim.csv and what the program for the chip takes from here (settings, tables, numbers for its test). --check does the same and compares. --test breaks program, sensors, wires and machine one after the other: each fault has to turn a result red.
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
# Fuse behind the 12 V of R1 (kind PTC2, groups V12A and V12B), SMD1812P260TF/16: what it holds at 50 degrees, and A -> s until it opens at 23 degrees, read off curve E of the data sheet (22-Jun-17 rev R, page 7). At 50 degrees its currents are taken smaller, as what it holds
HOLDS = 2.15
OPENS = [(a * HOLDS / 2.60, s) for a, s in ((5.0, 100), (7.0, 3.3), (8.0, 2.4), (10.0, 1.25), (20.0, 0.2))]
SMALL = [(a * 0.83 / 1.10, s) for a, s in ((1.80, 98.9), (1.97, 42.0), (3.0, 4.29), (4.05, 1.32), (10.1, 0.119))]  # SMD1812B110TF/33 of the 24 V groups, holds 0.83 A: only for --test


def lasts(amps):
    """Seconds until the fuse opens at 50 degrees. None: longer than the 99 s with which its curve ends."""
    if amps < OPENS[0][0]:
        return None
    x, y = zip(*((math.log(a), math.log(s)) for a, s in OPENS))
    return math.exp(float(np.interp(math.log(amps), x, y)))


def settings():
    with open(HERE / 'settings.csv', encoding='utf-8') as f:
        return {r['name']: {k: v if k in ('name', 'motor', 'note') else int(v or -1) for k, v in r.items()} for r in csv.DictReader(f)}


# Nm of friction, highest of the crank within a turn, of the air at full speed; inertia of the load in kgm2.
# Pumps: design/Motors/made/duty.csv gives how many times the torque of an unlucky motor (0.079 Nm) is over the highest one. Fans: design/src/ownduty.py gives 0.009, 0.011 and 0.007 Nm for m36_fan, m36_cabinet and m36_narrow with new mats and a wheel of 25 %, here they have a third to two thirds more. The others are assumed
LOAD = {'m36_vacuum': (0.010, 0.053, 0, 2e-6), 'm36_water': (0.008, 0.019, 0, 2e-6), 'm36_air': (0.010, 0.046, 0, 2e-6), 'm36_fan': (0.003, 0, 0.012, 3e-5), 'm36_cabinet': (0.003, 0, 0.0145, 3e-5), 'm36_narrow': (0.003, 0, 0.011, 2e-5), 'm36_oven': (0.003, 0, 0.015, 2e-5), 'm36_wire': (0.003, 0, 0.037, 3e-5)}
SET = settings()
MOT = M.motors()


THREAD = {'a15': (2.0, 0.4), 'a15l': (2.0, 0.4)}  # mm: diameter and pitch of the screw, actuator() in design/src/ownparts.py


def screw(mu, newton, d=2.0, pitch=0.4):
    """Nm at the shaft that the load alone gives, and Nm of friction. Flank 60 degrees. The bearing adds 0.5 mNm."""
    middle = d - 0.6495 * pitch
    r, slope, rub = middle / 2000, math.atan(pitch / (math.pi * middle)), math.atan(mu / math.cos(math.radians(30)))
    up, down = newton * r * math.tan(slope + rub), newton * r * math.tan(rub - slope)
    return (up - down) / 2, (up + down) / 2 + 5e-4


def plant(name, newton=0.0, at=0.0, mu=0.15, **more):
    """The machine for one kind of board. The windings are warm (R + 15 %), the magnets 5 % weaker than drawn."""
    q = SET[name]
    m = MOT[q['motor']]
    h, _ = M.halls(q['motor'])
    v = dict(R=m['R'] * 1.15, L=m['L'], psi=m['psi'] * 0.95, pp=m['pp'], J=m['J'], a1=h[0], a2=h[1], b1=h[2], b2=h[3], ha0=12, hb0=-9, second=6, V=24.0)
    if q['rods']:
        push, fric = screw(mu, newton, *THREAD[name])
        lead = THREAD[name][1]
        v |= dict(V=12.0, lead=lead, push=push, fric=fric + 1e-3, low=-0.25, high=q['stroke_um'] / 1000 + 0.25, J=m['J'] + 2e-8, rests=0.05, theta=2 * math.pi * at / lead, rods_=q['rods'], rod0=33.75 if name == 'a15' else 13.75)
    elif name == 'a15g':  # 0 is where the rubber of both fingers meets, the jaws can close 0.8 further
        v |= dict(lead=q['lead_um'] / 1000, fric=1.5e-3, low=-0.8, high=6.2, touch=0.0, J=m['J'] + 2e-8, theta=2 * math.pi * at / 0.5)
    elif name == 'm20a':
        v |= dict(fric=1e-3, J=m['J'] + 5e-7, theta=2 * math.pi * at)
    elif name == 'm20f':  # 2 N at the tape, 0.5 N more or less within a turn, bearings, roller and a full roll of labels. x is mm of tape
        v |= dict(lead=q['lead_um'] / 1000, fric=0.0094 + 0.0015, crank=0.0024, J=m['J'] + 1.5e-6, theta=2 * math.pi * at)
    elif name == 'm20g':  # half of its torque goes into the thread of the worm
        v |= dict(fric=0.009, J=m['J'] + 1e-7, theta=at)
    else:
        fric, crank, fan, J = LOAD[name]
        v |= dict(fric=fric, crank=crank, fan=fan / (q['speed'] / 1000 * 2 * math.pi) ** 2, J=m['J'] + J, theta=at)
    return v | more


def bench():
    out = [dict(name=k, what=k, set=SET[k], plant=plant(k, at=0.2 if SET[k]['rods'] else 0.13)) for k in ('a15', 'a15l', 'm20a', 'm36_vacuum', 'a15g', 'm20g', 'm20f')]
    out[2]['jig'] = 1
    for k in (3, 5):
        out[k]['plant'] |= dict(fric=0.001, crank=0)  # without a load
    out[4]['plant'] |= dict(theta=30.0, touch=None)  # without fingers
    out[6]['plant'] |= dict(fric=0.0015, crank=0)  # without a tape
    out.append(dict(name='', what='wires', set=SET['a15'], plant=plant('a15', at=12.0, swap=1)))
    out.append(dict(name='', what='sensor', set=SET['a15'], plant=plant('a15', at=12.0, dead_a=1)))
    out.append(dict(name='', what='stroke', set=SET['a15'], plant=plant('a15', at=12.0, high=20.0)))
    return out


def cases():
    out = []

    def add(group, name, uses, ms, todo=(), like=None, **k):
        out.append(dict(group=group, name=name, uses=uses, set=SET[like or uses], ms=ms, todo=sorted(todo, key=lambda q: q[0]), **k))

    mark = lambda ms: (ms, 'mark', 0)  # noqa: E731
    on = lambda ms, mA: (ms, 'ua', round(mA * 1000))  # noqa: E731
    # ---- actuators: whole stroke and back against the load, from twelve places
    # ---- two actuators on one fuse of R1: the load that they may move for ever, and the heaviest pair of the line with a poor grease
    for kind, newton, mu, rule in (('a15', 30.0, 0.15, 'holds'), ('a15', 35.0, 0.20, 'lasts'), ('a15l', 45.0, 0.15, 'holds'), ('a15l', 45.0, 0.20, 'lasts')):
        add('pair', f'{kind} with {newton:g} N, friction {mu:.2f}', kind, 2900, [on(150, 20), mark(2890)], plant=plant(kind, newton, 0.0, mu), rule=rule)
    # ---- 1.15 times the largest load of the line at friction 0.20
    for kind, newton in (('a15', 40.3), ('a15l', 51.8)):
        S = SET[kind]['stroke_um'] / 1000
        add('strong', f'{kind} {newton:g} N', kind, 10000, [on(150, 20), mark(9990)], plant=plant(kind, newton, 0.0, 0.20), goal=[S])
    for kind, newton in (('a15', 30.0), ('a15l', 45.0)):
        S = SET[kind]['stroke_um'] / 1000
        for i in range(12):
            at = S * (i + 0.37 * (i % 3) / 3) / 12
            add('stroke', f'{kind} from {at:.2f} mm', kind, 5200, [on(150, 20), mark(2700), on(2701, 4), mark(5190)], plant=plant(kind, newton, at), seed=11 + i, goal=[S, 0.0])
        steps = [0.5, 0.52, 0.5, 0.48, 0.5, 0.504, 0.5, 0.496, 0.5]
        todo = [on(150, 4 + 16 * steps[0])] + [on(1500 + 250 * i, 4 + 16 * v) for i, v in enumerate(steps[1:])] + [mark(1490 + 250 * i) for i in range(len(steps))]
        add('steps', f'{kind} small steps, warm sensors', kind, 3700, todo, plant=plant(kind, newton, S / 3, drift_a=30, drift_b=-30, rod_gain=0.93, rod_off=10), goal=[S * v for v in steps])
        add('cut', f'{kind} supply gone for 0.3 s on its way', kind, 3000, [on(150, 16), (600, 'V', 0.0), (900, 'V', 12.0), mark(2990)], plant=plant(kind, newton, 0.0), goal=[S * 0.75])
        for i in range(4):  # the kept place is lost, or somebody has turned the screw by three turns
            at = S * (0.11 + 0.23 * i)
            add('lost', f'{kind} kept place lost, {at:.1f} mm', kind, 2700, [on(150, 4 + 16 * (0.9 - 0.2 * i)), mark(2690)], plant=plant(kind, newton, at), kept=-1, seed=i, goal=[S * (0.9 - 0.2 * i)])
            add('lost', f'{kind} kept place wrong, {at:.1f} mm', kind, 2700, [on(150, 4 + 16 * (0.9 - 0.2 * i)), mark(2690)], plant=plant(kind, newton, at), off=3, seed=i, goal=[S * (0.9 - 0.2 * i)])
        add('hold', f'{kind} holds the load without current', kind, 3200, [on(150, 12), mark(2000), on(2001, 0), mark(3190)], plant=plant(kind, newton, S / 2 - 1, mu=0.10))
        add('stall', f'{kind} blocked at half way', kind, 2500, [on(150, 20)], plant=plant(kind, 0.0, S / 3) | dict(high=S / 2))
        for mA in (0, 3.5):
            add('orders', f'{kind} {mA} mA', kind, 900, [mark(150), on(151, mA), mark(890)], plant=plant(kind, newton, S / 2))
        add('beyond', f'{kind} 24 mA', kind, 2700, [on(150, 24), mark(2690)], plant=plant(kind, newton, S * 0.7), goal=[S])
        add('blind', f'{kind} Hall sensor of the shaft breaks', kind, 900, [on(150, 20), (400, 'dead_a', 1)], plant=plant(kind, newton, 0.0), at=400, why=3)
        add('blind', f'{kind} Hall sensor of the rod breaks', kind, 900, [on(150, 20), (300, 'rod_dead', 1 if kind == 'a15' else 3)], plant=plant(kind, newton, S * 0.2), at=300, why=4)
        add('blind', f'{kind} Hall sensor of the rod is dead at power on', kind, 900, [on(150, 20)], plant=plant(kind, newton, S * 0.2) | dict(rod_dead=1 if kind == 'a15' else 3), kept=-1, at=20, why=4)
        add('weak', f'{kind} 7.4 V', kind, 800, [mark(100), on(150, 20), mark(790)], plant=plant(kind, newton, S / 2) | dict(V=7.8))
    # ---- gripper: shut on a lead of 1.2 mm (the nut then stands 1.2 before the place where the fingers meet), shut on nothing, open
    shut, open_ = lambda ms: [(ms, 'flip', 1), (ms + 50, 'ua', 24000)], lambda ms: [(ms, 'flip', 0), (ms + 50, 'ua', 24000)]  # noqa: E731
    away = lambda ms: (ms, 'ua', 0)  # noqa: E731
    jaw = lambda at, **k: plant('a15g', at=at) | k  # noqa: E731
    for name, touch in (('a lead', 1.2), ('nothing', 0.0)):
        for kept in (True, False):
            todo = [mark(150), *open_(160), mark(900), away(910), *shut(950), mark(1700), away(1710), *open_(1750), mark(2500)]
            add('grip', f"shuts on {name}, {'place kept' if kept else 'place lost'}", 'a15g', 2520, todo, plant=jaw(touch - 0.5, touch=touch), lead=touch > 0, **({} if kept else dict(kept=-1)))
    add('grip rests', 'gripper gets its supply and no order', 'a15g', 900, [mark(150), mark(890)], plant=jaw(0.3, touch=1.2))
    add('grip rests', 'supply goes while it holds, little friction', 'a15g', 2500, [*shut(150), mark(1200), (1210, 'V', 0.0), mark(2490)], plant=jaw(4.0, touch=1.2))
    add('stall', 'gripper cannot open', 'a15g', 2500, open_(150), plant=jaw(1.0, touch=1.2) | dict(high=1.0, low=0.99))
    # ---- M36 and M20G: from 24 angles
    for kind, ms in (('m36_vacuum', 2100), ('m36_water', 1500), ('m36_air', 2100), ('m36_fan', 4600), ('m36_oven', 3400), ('m36_wire', 4600), ('m36_cabinet', 5200), ('m36_narrow', 5900), ('m20g', 1200)):
        base = 'm20g' if kind == 'm20g' else 'm36_vacuum'
        for i in range(24 if kind in ('m36_vacuum', 'm36_cabinet', 'm20g') else 8):
            deg = 15 * i if kind in ('m36_vacuum', 'm36_cabinet', 'm20g') else 45 * i
            way = -1 if kind == 'm20g' and i % 2 else 1
            add('start', f'{kind} from {deg} degrees', base, ms, [(0, 'flip', int(way < 0)), (20, 'ua', 24000), mark(ms - 510), mark(ms - 10)], like=kind, plant=plant(kind, at=math.radians(deg)), seed=i, turns=way * SET[kind]['speed'] / 1000)
            if kind in ('m36_vacuum', 'm36_cabinet') and i % 3 == 0:
                add('open', f'{kind} without sensors from {deg} degrees', base, ms, [mark(ms - 510), mark(ms - 10)], like=kind, plant=plant(kind, at=math.radians(deg)), seed=i, turns=SET[kind]['speed'] / 1000, open=1)
    add('half', 'm36_water 2.5 V at RUN', 'm36_vacuum', 1600, [(20, 'ua', 2500), mark(1090), mark(1590)], like='m36_water', plant=plant('m36_water'), turns=SET['m36_water']['speed'] / 2000)
    add('orders', 'm36_water 0 V at RUN', 'm36_vacuum', 900, [mark(150), mark(890)], like='m36_water', plant=plant('m36_water'))
    add('brake', 'm36_wire from full speed to 1 V at RUN', 'm36_vacuum', 5400, [(20, 'ua', 24000), (4400, 'ua', 1000)], like='m36_wire', plant=plant('m36_wire'))
    add('brake', 'm36_wire runs out', 'm36_vacuum', 4800, [(20, 'ua', 24000), (4400, 'ua', 0)], like='m36_wire', plant=plant('m36_wire'))
    out.append(dict(group='rush', name='m36_narrow asked for its speed at once', uses='m36_vacuum', set=SET['m36_narrow'] | dict(ramp=2000), ms=1500, todo=[mark(990), mark(1490)], plant=plant('m36_narrow')))
    for kind in ('m36_vacuum', 'm20g'):
        base = kind
        add('stall', f'{kind} locked', base, 2500, plant=plant(kind, at=1.0) | dict(locked=1))
        add('blind', f'{kind}: Hall sensor breaks', base, 1300, [(900, 'dead_a', 1)], plant=plant(kind), at=900, why=3)
        add('blind', f'{kind}: comparator trips', base, 1300, [(900, 'trip', 1), (902, 'trip', 0)], plant=plant(kind), at=900, why=2)
        add('blind', f'{kind}: chip at 110 degrees', base, 1300, [(900, 'warm', 110)], plant=plant(kind), at=900, why=6)
    # ---- label roller: a hundred pulses, then short runs from other angles. A pulse is 60 ms long
    pulse = lambda ms, way=0: [(ms - 1, 'flip', way), (ms, 'ua', 24000), (ms + 60, 'ua', 0)]  # noqa: E731
    roll = lambda n, first=300, each=700: [q for i in range(n) for q in (mark(first + each * i - 5), *pulse(first + each * i))] + [mark(first + each * n - 5)]  # noqa: E731
    add('label', 'a hundred labels', 'm20f', 300 + 700 * 100 + 10, roll(100), plant=plant('m20f', at=0.13), pitch=25.0)
    for i in range(8):
        add('label', f'six labels from {45 * i} degrees', 'm20f', 300 + 700 * 6 + 10, roll(6), plant=plant('m20f', at=i / 8), seed=i, pitch=25.0)
    add('label', 'kept length of 31.4 mm', 'm20f', 300 + 700 * 12 + 10, roll(12), plant=plant('m20f', at=0.4), cal=dict(label=31400), pitch=31.4)
    add('label', 'sensors drifted by 0.4 mT, 3 N', 'm20f', 300 + 700 * 12 + 10, roll(12), plant=plant('m20f', at=0.7, drift_a=30, drift_b=-30) | dict(fric=0.0141 + 0.0015), pitch=25.0)
    add('label step', 'twenty steps with 24 V at direction', 'm20f', 300 + 300 * 20 + 10, [q for i in range(20) for q in pulse(300 + 300 * i, 1)] + [mark(290), mark(300 + 300 * 20)], plant=plant('m20f', at=0.2), way=2.0)
    add('label twice', 'a second pulse while the label moves', 'm20f', 1300, [mark(290), *pulse(300), *pulse(420), mark(1290)], plant=plant('m20f', at=0.2), way=25.0)
    add('label stands', 'tape held for 2 s, then free', 'm20f', 7000, [mark(290), *pulse(300), (450, 'locked', 1), mark(1600), (2450, 'locked', 0), mark(6990)], plant=plant('m20f', at=0.2), way=25.0)
    add('label blind', 'Hall sensor breaks on the way and comes back', 'm20f', 7000, [mark(290), *pulse(300), (450, 'dead_a', 1), mark(700), (1500, 'dead_a', 0), mark(6900)], plant=plant('m20f', at=0.2), at=450, why=3)
    add('label rests', '24 V for the first time, start is high', 'm20f', 1500, [(0, 'ua', 24000), mark(150), mark(1490)], plant=plant('m20f', at=0.2))
    add('stall', 'm20f held for ever', 'm20f', 2500, [*pulse(150)], plant=plant('m20f', at=0.2) | dict(locked=1))
    # ---- the M20 as a suction tip: a quarter of a turn and back
    for name, d in (('cold', 0), ('drift', 37)):
        for i in range(4):
            add('tip' if not d else 'tip, drift', f'm20a {name} {i}', 'm20a', 2300, [on(150, 20), mark(1200), on(1201, 4), mark(2290)], plant=plant('m20a', at=0.02 + 0.06 * i, push=5e-4 * (i % 2)) | dict(drift_a=d * (1 if i < 2 else -1), drift_b=d * (1 if i % 2 else -1)), goal=[0.25, 0.0])
    return out


def finds():
    ways = (('as on the bench', 0.0, 0.0, 0.0), ('warm', 0.10, 10.0, 40.0), ('twice that', 0.20, 20.0, 80.0))
    return [dict(name=f'{k}, {n}', uses=k, set=SET[k], plant=plant(k), gain=g, off=o, shaft=d) for k in ('a15', 'a15l') for n, g, o, d in ways]


def run(todo, benches, found=()):
    field = [round(float(v) * 1e3, 3) for v in M.rod_field(np.arange(-45, 45, 0.02))]
    with tempfile.TemporaryDirectory() as t:
        a, b = pathlib.Path(t) / 'cases.json', pathlib.Path(t) / 'results.json'
        a.write_text(json.dumps(dict(field=field, bench=benches, cases=todo, finds=list(found))), encoding='utf-8')
        r = subprocess.run(['node', str(HERE / 'motor.mjs'), str(a), str(b)], capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stderr)
        return json.loads(b.read_text(encoding='utf-8'))


# --------------------------------------------------------------------------- what the results have to be
def judge(todo, benches, got):
    """Rows of made/sim.csv: group, what, value, unit, limit, ok."""
    out = []

    def say(group, what, value, unit, low=None, high=None, only=None):
        ok = value == only if only else (low is None or value >= low) and (high is None or value <= high)
        limit = only if only else 'only told' if low is None and high is None else f'{low:g} to {high:g}' if None not in (low, high) else f'at least {low:g}' if high is None else f'at most {high:g}'
        out.append([group, what, f'{value:.3g}' if isinstance(value, float) else value, unit, limit, 'yes' if ok else 'no'])

    by = {}
    for c, r in zip(todo, got['results']):
        by.setdefault((c['group'], c['set']['name']), []).append((c, r))
    off = lambda c, r: max(abs(m['x'] - g) for m, g in zip(r['marks'], c['goal']))  # noqa: E731
    pace = lambda r: (r['marks'][-1]['moved'] - r['marks'][-2]['moved']) / 0.5  # noqa: E731
    for (group, name), L in by.items():
        motor = SET[name]['motor']
        shell, inside = CASE[{'M15': 'A15', 'M15L': 'A15L'}.get(motor, motor)]
        orders = lambda c: next((t[0] for t in c['todo'] if t[1] == 'ua'), 110)  # noqa: E731
        mm = lambda text, high: say(group, f'{name}: {text}', max(off(c, r) for c, r in L), 'mm', high=high)  # noqa: E731
        if group == 'stroke':
            mm('farthest from the place wanted, whole stroke out and back against the load', 0.1)
            say(group, f'{name}: speed of the whole stroke, with start and end', min(SET[name]['stroke_um'] / (r['marks'][1]['went'] - 2701) for _, r in L), 'mm/s', low=9.0 if name == 'a15l' else 14.0)
            say(group, f'{name}: place back against the place of the rod', max(abs(m['out'] - m['x']) for _, r in L for m in r['marks']), 'mm', high=0.1)
            say(group, f'{name}: current from the supply, mean of 20 ms', max(r['supply_max'] for _, r in L), 'A', high=1.2)
            say(group, f'{name}: highest voltage when it stops', max(r['over'] for _, r in L), 'V', high=20)
            say(group, f'{name}: heat of the winding for one stroke out and back', max(r['heat'] for _, r in L), 'J')
        elif group == 'pair':
            for c, r in L:
                both, on = 2 * r['supply_max'], (r['marks'][-1]['went'] - orders(c)) / 1000
                if c['rule'] == 'holds':
                    say(group, f"two {c['name']} each on one fuse of R1 while they move", both, 'A', high=0.9 * HOLDS)
                else:
                    say(group, f"two {c['name']} each on one fuse of R1 while they move", both, 'A')
                    say(group, f"two {c['name']} each: seconds of the whole stroke for those that the fuse lasts at 50 degrees", on / (lasts(both) or 99), '', high=0.75)
        elif group == 'strong':
            mm('farthest from the place wanted, 1.15 times the largest load of the line at friction 0.20', 0.1)
            say(group, f'{name}: speed of the whole stroke with it', min(SET[name]['stroke_um'] / (r['marks'][0]['went'] - 150) for _, r in L), 'mm/s', low=4.0)
        elif group == 'steps':
            mm('farthest from the place wanted, steps of 0.4 and 2 % from both sides, sensors 40 K warmer', 0.1)
        elif group == 'cut':
            mm('farthest from the place wanted after a cut of the supply on its way', 0.1)
            say(group, f'{name}: time to write the place down when the supply goes', min(r.get('time_to_save', 0) for _, r in L), 'ms', low=0.4)  # the chip writes for 0.125 ms at most
        elif group == 'lost':
            mm('farthest from the place wanted when the kept place is lost or wrong by three turns', 0.1)
            say(group, f'{name}: runs that end without knowing the turn', sum(not r['known'] for _, r in L), 'runs', high=0)
        elif group == 'hold':
            say(group, f'{name}: creeps in a second without current, friction 0.10', max(abs(r['marks'][1]['x'] - r['marks'][0]['x']) for _, r in L), 'mm', high=0.02)
        elif group == 'beyond':
            mm('farthest from the end of the stroke at 24 mA', 0.05)
        elif group == 'orders':
            say(group, f'{name}: moves without an order (0 and 3.5 mA, or 0 V)', max(abs(r['marks'][1]['moved'] - r['marks'][0]['moved']) for _, r in L), 'turns', high=0.02)
        elif group == 'weak':
            say(group, f'{name}: moves below its least voltage', max(abs(r['marks'][1]['moved'] - r['marks'][0]['moved']) for _, r in L), 'turns', high=0.02)
        elif group == 'blind':
            for c, r in L:
                right = bool(r['first']) and r['first']['why'] == c['why']
                say(group, f"{c['name']}: bridges off after", max(r['first']['ms'] - c['at'], 0) if right else 9999, 'ms', high=12)
        elif group == 'stall':
            for c, r in L:
                f, begin = r['first'], orders(c)
                watt = f['heat'] / ((f['ms'] - begin + f['timer']) / 1000) if f else r['heat'] / ((c['ms'] - begin) / 1000)
                say(group, f"{c['name']}: winding after hours, tries and pauses go on", WARM + watt * (shell + inside), 'degrees C', high=TOP)
                say(group, f"{c['name']}: heat of the winding, mean of hours", watt, 'W')
                say(group, f"{c['name']}: current from the supply, mean of 20 ms", r['supply_max'], 'A', high=1.85 if 'a15' in name else 2.0)
                if name in ('a15', 'a15l') and f:  # the fuse of R1 feeds two. In the pause it cools down
                    both, on = 2 * r['supply_max'], (f['ms'] - begin) / 1000
                    say(group, f"{c['name']}, two on one fuse: seconds until they let go for those that the fuse lasts at 50 degrees", on / (lasts(both) or 99), '', high=0.33)
                    say(group, f"{c['name']}, two on one fuse: current that heats as much, mean of tries and pauses", both * math.sqrt(on / (on + f['timer'] / 1000)), 'A', high=HOLDS)
        elif group == 'grip':
            for c, r in L:
                a, b, d = r['marks'][1:4]
                say(group, f"{c['name']}: answers ready and in position after open, shut, open", ' '.join(str(m['io']) for m in (a, b, d)), '3 both, 2 in position only', only='3 3 3' if c['lead'] or not a else '3 2 3')
                say(group, f"{c['name']}: way of the nut that is open at the end", min(a['x'], d['x']), 'mm', low=6.0)
                say(group, f"{c['name']}: time to shut", b['went'] / 1000 - 1.0, 's', high=0.5 if c['lead'] else 0.6)
                if c['lead']:
                    say(group, f"{c['name']}: force of each finger", b['press'], 'N', low=6, high=14)
        elif group == 'grip rests':
            say(group, f'{name}: nut moves without an order, or when the supply goes', max(abs(r['marks'][1]['x'] - r['marks'][0]['x']) for _, r in L), 'mm', high=0.02)
        elif group == 'label':
            for c, r in L:
                x = [m['x'] for m in r['marks']]
                far = [v - x[0] - c['pitch'] * i for i, v in enumerate(x)]
                say(group, f"{c['name']}: farthest from its place after any of {len(x) - 1} labels", max(map(abs, far)), 'mm', high=0.8 if 'drifted' in c['name'] else 0.15)
                say(group, f"{c['name']}: farther at the end than after the first label", far[-1] - far[1], 'mm', low=-0.2, high=0.2)
                say(group, f"{c['name']}: longest time for a label, with 20 ms at rest", max(m['went'] - 295 - 700 * i for i, m in enumerate(r['marks'][1:])), 'ms', high=600)
                say(group, f"{c['name']}: answers ready and in position after each label", ' '.join(sorted({str(m['io']) for m in r['marks'][1:]})), '3 both', only='3')
            say(group, f'{name}: current from the supply, mean of 20 ms', max(r['supply_max'] for _, r in L), 'A', high=1.2)
            say(group, f'{name}: highest voltage when it stops', max(r['over'] for _, r in L), 'V', high=26)
            hot = max((r for _, r in L), key=lambda r: len(r['marks']))
            say(group, f'{name}: turns that the board counts after a hundred labels', hot['turn'], '', high=66)
            say(group, f'{name}: winding when a label comes every 0.7 s for ever', WARM + hot['heat'] / 70 * (shell + inside), 'degrees C', high=TOP)
        elif group in ('label step', 'label twice', 'label stands'):
            for c, r in L:
                m = r['marks']
                say(group, f"{c['name']}: way of the tape against {c['way']:g} mm", m[-1]['x'] - m[0]['x'] - c['way'], 'mm', low=-0.25, high=0.25)
                say(group, f"{c['name']}: answers at the end", str(m[-1]['io']), '3 both', only='3')
                if len(m) > 2:
                    say(group, f"{c['name']}: says in position while it is held", str(m[1]['io'] >> 1), '', only='0')
                    say(group, f"{c['name']}: fault that it finds", str(r['first'] and r['first']['why']), '1 it stands', only='1')
        elif group == 'label blind':
            for c, r in L:
                m = r['marks']
                right = bool(r['first']) and r['first']['why'] == c['why']
                say(group, f"{c['name']}: bridges off after", max(r['first']['ms'] - c['at'], 0) if right else 9999, 'ms', high=12)
                say(group, f"{c['name']}: answers when it is well again, until the next pulse", str(m[-1]['io']), '2 in position, not ready', only='2')
        elif group == 'label rests':
            say(group, f'{name}: tape that moves without a new pulse', max(abs(r['marks'][1]['x'] - r['marks'][0]['x']) for _, r in L), 'mm', high=0.02)
        elif group in ('start', 'half'):
            say(group, f'{name}: starts that reach the speed' + (' at 2.5 V' if group == 'half' else ', every second one with its wires changed over' if name == 'm20g' else ''), sum(abs(pace(r) / c['turns'] - 1) < 0.05 for c, r in L), f'of {len(L)}', low=len(L))
            if group == 'start':
                watt = max((r['marks'][1]['heat'] - r['marks'][0]['heat']) / 0.5 for _, r in L)
                say(group, f'{name}: winding when it runs for ever at this load', WARM + watt * (shell + inside), 'degrees C', high=TOP)
                say(group, f'{name}: current from the supply, mean of 20 ms', max(r['supply_max'] for _, r in L), 'A', high=2.0 if SET[name]['run_wire'] else 1.2)
        elif group == 'rush':
            say(group, f'{name}: current from the supply when the program asks for the speed at once', max(r['supply_max'] for _, r in L), 'A', high=1.5)
        elif group == 'open':
            say(group, f'{name}: starts that reach the speed when the board has no sensor and turns the field by itself', sum(abs(pace(r) / c['turns'] - 1) < 0.05 for c, r in L), f'of {len(L)}')
        elif group == 'brake':
            say(group, f'{name}: highest voltage when it slows down', max(r['over'] for _, r in L), 'V', high=26)
        elif group in ('tip', 'tip, drift'):
            say(group, f'{name}: farthest from the angle wanted, ' + ('sensors as on the bench' if group == 'tip' else 'zero of both sensors drifted by 0.5 mT'), 360 * max(off(c, r) for c, r in L), 'degrees', high=0.5 if group == 'tip' else None)
    for b, t in zip(benches, got['taught']):
        if b['name']:
            say('learn', f"{b['what']}: learned without a fault", int(t['bad'] == ''), '', low=1)
            say('learn', f"{b['what']}: time on the bench", t['seconds'], 's', high=12)
        else:
            say('learn', f"wrong {b['what']} found on the bench", int(t['bad'] == b['what']), '', low=1)
    for q in got['lost']:
        limit = None if 'twice' in q['name'] else 0
        say('find', f"{q['name']}: wrong place after power on, kept place there", q['kept_wrong'] + q['kept_none'], f"of {q['all']}", high=limit)
        say('find', f"{q['name']}: wrong place but sure of it, kept place lost", q['wrong'] + q['none'], f"of {q['all']}", high=None if limit is None else q['all'] // 1000)
        say('find', f"{q['name']}: not sure until the rod has moved, kept place lost", round(100 * q['unsure'] / q['all'], 1), '%')
    return out


# --------------------------------------------------------------------------- planted faults: name, groups that are run, group that has to turn red, what is changed
def flaw(name):
    return lambda C, B, F: [c.update(flaw={name: 1}) for c in C]


def setting(only, **k):
    return lambda C, B, F: [c.update(set=c['set'] | k) for c in C if c['set']['name'].startswith(only)]


def machine(**k):
    return lambda C, B, F: [c.update(plant=c['plant'] | k) for c in C]


def screws(mu, newton):
    def do(C, B, F):
        for c in C:
            q = c['set']
            if q['rods']:
                push, fric = screw(mu, newton)
                c['plant'] |= dict(push=push, fric=fric)

    return do


FAULTS = [
    ('program does not notice a stall', 'stall', flaw('stall')),
    ('program does not wait after a stall', 'stall', flaw('pause')),
    ('program does not look at the current from the supply', 'rush', flaw('limit')),
    ('program does not watch the sensors of the shaft', 'blind', flaw('blind')),
    ('program does not watch the sensors of the rod', 'blind', flaw('lost')),
    ('program believes any place at power on', 'blind', flaw('guess')),
    ('program takes 0 mA for an order', 'orders', flaw('deaf')),
    ('program brakes a fan within 0.1 s', 'brake', lambda C, B, F: [c.update(flaw=dict(brake=1), set=c['set'] | dict(ramp=500), plant=c['plant'] | dict(fan=0)) for c in C]),
    ('program does not see which wire is plus', 'start', flaw('flip')),
    ('gripper says ready with nothing between its fingers', 'grip', flaw('empty')),
    ('gripper comes loose with a quarter of its force only', 'grip', flaw('gentle')),
    ('gripper shuts with a third of its current', 'grip', setting('a15g', i_shut_mA=1000)),
    ('label roller says in position before the label is out', 'label', flaw('early')),
    ('label roller begins each label where the last one stopped', 'label', flaw('adds')),
    ('label roller never takes whole turns off', 'label', flaw('turns')),
    ('label roller takes a pulse while a label moves', 'label twice', flaw('twice')),
    ('setting: roller of 9.5 mm instead of 9.4', 'label', setting('m20f', lead_um=29845)),
    ('setting: two pairs of poles instead of four', 'start', setting('m36', pp=2)),
    ('setting: rests 0.3 mm beside the place', 'stroke', setting('a15', near_um=300)),
    ('setting: pitch of the screw 0.36 instead of 0.4', 'stroke', setting('a15', lead_um=360)),
    ('setting: works down to 5 V', 'weak', setting('a15', v_min_mV=5000)),
    ('setting: gain of the current loop ten times too high', 'stroke', setting('a15', kp_i=590, ki_i=720)),
    ('screw runs dry, friction 0.35', 'stroke', screws(0.35, 45.0)),
    ('load twice as high', 'stroke', screws(0.15, 90.0)),
    ('currents of the screw M3 x 0.5', 'strong', setting('a15', i_max_mA=2600)),
    ('the small fuse of the 24 V groups behind the 12 V', 'pair', lambda C, B, F: globals().update(HOLDS=0.83, OPENS=SMALL)),
    ('screw as slippery as a ball screw, friction 0.02', 'hold', screws(0.02, 45.0)),
    ('fan twice as heavy to turn as the motor can', 'start', machine(fan=0.3 / 520**2)),
    ('capacitors of the supply lost nine tenths', 'cut', machine(store=2e-6)),
    ('magnets of the rod half as strong', 'lost', machine(rod_gain=0.5)),
    ('magnet of the shaft half off its place', 'start', machine(a1=150, a2=0, b1=0, b2=150)),
    ('two wires of the motor changed over after the bench', 'stroke', machine(swap=1)),
    ('sensors of the shaft drift by 3 mT', 'tip', machine(drift_a=300, drift_b=-300)),
    ('bench: the magnets of the rod are missing', 'learn', lambda C, B, F: [b.update(plant=b['plant'] | dict(rod_gain=0.0)) for b in B[:2]]),
]  # fmt: skip


def for_the_chip():
    """core/src/sets.rs with the settings and two tables, and the numbers with which the tests of core/ compare both programs."""
    keys = [k for k in next(iter(SET.values())) if k not in ('name', 'motor', 'note', 'bridges')]
    yes = ('run_wire', 'brake', 'hold')
    body = [f"    (\"{n}\", Set {{ {', '.join(f'{k}: ' + (('true' if q[k] else 'false') if k in yes else f'{q[k]}') for k in keys)} }})," for n, q in SET.items() if n != 'm20a']
    at = {q['bridges']: i for i, q in enumerate(q for n, q in SET.items() if n != 'm20a') if q['bridges'] >= 0}
    table = lambda v, n: '\n'.join('    ' + ' '.join(f'{x},' for x in v[i : i + n]) for i in range(0, len(v), n))  # noqa: E731
    sine = [int(math.floor(16384 * math.sin(2 * math.pi * i / 1024) + 0.5)) for i in range(1024)]
    atan = [round(math.atan(2.0**-i) / (2 * math.pi) * 2**32) for i in range(16)]
    text = '//! Written by `python ../sim.py` from settings.csv. Do not change it by hand.\n\nuse crate::Set;\n\n#[rustfmt::skip]\n'
    text += f'pub const SETS: [(&str, Set); {len(body)}] = [\n' + '\n'.join(body) + '\n];\n\n'
    text += '/// Line of SETS for the solder bridges of the M36: bridge 1 counts 1, bridge 2 counts 2, bridge 3 counts 4. The others stand still.\n'
    text += f"pub const BRIDGES: [Option<u8>; 8] = [{', '.join(f'Some({at[k]})' if k in at else 'None' for k in range(8))}];\n\n"
    text += f'#[rustfmt::skip]\npub(crate) const ATAN: [u32; 16] = [\n{table(atan, 8)}\n];\n\n#[rustfmt::skip]\npub(crate) static SIN: [i16; 1024] = [\n{table(sine, 16)}\n];\n'
    with tempfile.TemporaryDirectory() as t:
        a, b = pathlib.Path(t) / 'sets.json', pathlib.Path(t) / 'same.txt'
        a.write_text(json.dumps(SET), encoding='utf-8')
        subprocess.run(['node', str(HERE / 'same.mjs'), str(a), str(b)], check=True)
        return {HERE / 'core/src/sets.rs': text, HERE / 'core/tests/same.txt': b.read_text(encoding='utf-8')}


def main():
    if '--test' in sys.argv:
        fuse = HOLDS, OPENS
        missed, only = 0, sys.argv[sys.argv.index('--test') + 1 :]
        for name, group, change in [f for f in FAULTS if not only or any(w in f[0] for w in only)]:
            C, B = [c for c in cases() if c['group'] == group], bench()
            C = C[::5] if len(C) > 40 else C[::3] if len(C) > 20 else C  # every fifth angle
            if group != 'learn':
                B = [b for b in B if b['name'] in {c['uses'] for c in C}]
            change(C, B, None)
            red = [r[1] for r in judge(C, B, run(C, B)) if r[0] == group and r[-1] == 'no']
            globals().update(HOLDS=fuse[0], OPENS=fuse[1])
            missed += not red
            print(f"{'found' if red else 'MISSED'}  {name}: {red[0] if red else ''}", flush=True)
        print(f'{missed} planted faults missed')
        sys.exit(bool(missed))
    C, B = cases(), bench()
    table = judge(C, B, run(C, B, finds()))
    text = io.StringIO()
    csv.writer(text, lineterminator='\n').writerows([['group', 'what', 'value', 'unit', 'limit', 'ok'], *table])
    bad = [r for r in table if r[-1] == 'no']
    for path, new in ({HERE / 'made/sim.csv': text.getvalue()} | for_the_chip()).items():
        if '--check' not in sys.argv:
            path.parent.mkdir(exist_ok=True)
            path.write_text(new, encoding='utf-8', newline='\n')
        elif not path.exists() or path.read_text(encoding='utf-8') != new:
            bad.append(['', f'{path.relative_to(HERE)} is not what the simulation gives', '', '', '', 'no'])
    print(f'{len(C)} runs, {len(table)} results, {len(bad)} outside their limits')
    print(*(f'{r[1]}: {r[2]} {r[3]}, {r[4]}' for r in bad), sep='\n')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
