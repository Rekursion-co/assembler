"""Setpoint and position of a small actuator drift apart with heat and age. The real drivers must still bring it to its place, and must stop when it stands too far away.

python test_drift.py            the machines whose shortest job with such an actuator takes less than 10 s
python test_drift.py --all      every machine that has one, about three minutes
python test_drift.py --without  the same without the correction of bus.py: it has to fail
"""

import concurrent.futures as F
import json
import random
import sys

sys.dont_write_bytecode = True
import bus
import simhw
import test_hardware as T

FINE, FAR = 0.012, 0.05  # share of the stroke. electronics/R1: 0.0091 with all tolerances added


def small(m):
    return {n for n, a in T.CFG['machines'][m]['axes'].items() if a['kind'] == 'small' and 'speed' in a}


def job(m):
    """The shortest job that moves one of them."""
    S, M = small(m), T.CFG['machines'][m]['moves']
    fit = [q for q, s in M.items() if not q.endswith('back)') and any(S & set(x['to']) for x in s)]
    return min(fit, key=lambda q: sum(x['seconds'] for x in M[q])) if fit else None


def run(a):
    m, drift, with_it = a
    if not with_it:
        bus.DRIFT = 0.0
    c, q = T.one(m), job(m)
    w, b = simhw.rig(c, T.TAB, random.Random(m))
    P = T.R.Plant(c, b)
    P.world, x = w, P.m[m]
    w.drift = drift
    if not T.ready(P, m):
        return m, drift, 'stopped', 'does not get ready: ' + (x.fault or x.latch), 0.0
    sec = sum(s['seconds'] for s in c['machines'][m]['moves'][q])
    n = len(x.done)
    x.taken(q)
    P.ask(m, q)
    done = (
        T.until(P, m, lambda x: len(x.done) > n or x.state in ('FAULT', 'NEED_PERSON'), 6 * sec + 60)
        and x.state == 'READY'
    )
    S = {d: a for k, a in x.cfg['axes'].items() if k in small(m) for d in a['drives']}
    off = max(
        abs(w.place(d) - x.goal[k]) / x.cfg['axes'][k]['stroke'] for k in small(m) for d in x.cfg['axes'][k]['drives']
    )
    return m, drift, 'done' if done else 'stopped', x.fault or x.latch, off if S else 0.0


def main():
    with_it = '--without' not in sys.argv
    long = lambda m: sum(x['seconds'] for x in T.CFG['machines'][m]['moves'][job(m)])  # noqa: E731
    machines = sorted((m for m in T.CFG['machines'] if small(m) and job(m)), key=long)
    if '--all' not in sys.argv:
        machines = [m for m in machines if long(m) < 10]
    jobs = [(m, d, with_it) for d in (FINE, -FINE) for m in reversed(machines)] + [
        (m, FAR, with_it) for m in machines[::3]
    ]
    wrong = 0
    with F.ProcessPoolExecutor(6) as ex:
        for m, d, how, why, off in ex.map(run, jobs):
            ok = (how == 'stopped') if d == FAR else (how == 'done')
            if not ok:
                wrong += 1
                print('WRONG', m, f'{100 * d:+.1f} %', how, why, f'{100 * off:.2f} % beside its goal')
    print(json.dumps(dict(machines=len(machines), runs=len(jobs))))
    print('wrong', wrong)
    return wrong


if __name__ == '__main__':
    sys.exit(bool(main()))
