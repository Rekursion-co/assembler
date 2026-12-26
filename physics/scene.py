"""Plays one scene: the real control program of design/Control drives the simulated factory. Started by `verify physics`, which judges the report.

python physics/scene.py '{"scene": "product"}' report.json
scene: product (one board through the whole line), all (every machine runs its list at the same time) or the name of a machine, which runs its own list alone.
case: likely or bad. change: other physical values. joints: soft, middle, stiff. motors: usual or unlucky, the made ones of design/Motors. events: [[seconds, "jam N08/X1"], [seconds, "mains off"]]. most: seconds.
"""

import json
import pathlib
import sys

sys.dont_write_bytecode = True
from world import Bus  # noqa: E402
import products  # noqa: E402  design/Control
import runtime as R  # noqa: E402
import test_line  # noqa: E402


def options(o):
    return {k: o[k] for k in ('case', 'change', 'joints', 'motors') if k in o}


def product(o):
    """From the first part out of the store to the finished device. A simulated person carries and confirms."""
    made = []

    def bus(c):
        made.append(Bus(c, **options(o)))
        made[0].events = o.get('events', [])
        return made[0]

    r = test_line.Run(None, False, bus=bus)
    b = made[0]
    b.has_job = lambda m: r.P.m[m].job
    r.L.begin('SB8-TEST')
    done = r.until(lambda: all(q['state'] == 'done' for q in r.L.st.values()), o.get('most', 9000), True)
    r.whole()
    open_ = [f"{n}: {q['state']} {q['why']}" for n, q in r.L.st.items() if q['state'] not in ('done', 'wait')]
    return b, r.P, done, r.bad + open_


def machines(o, names):
    """Each of these machines runs its own list once, all at the same time."""
    P = products.join(json.loads((R.H / 'plant.json').read_text(encoding='utf-8')))
    names = [n for n in names or P['machines'] if P['machines'][n]['moves'].get('nominal')]
    c = dict(
        machines={n: P['machines'][n] for n in names},
        interlocks=[p for p in P['interlocks'] if all(q in names for q in p)],
    )
    b = Bus(c, **options(o))
    b.events = o.get('events', [])
    p = R.Plant(c, b)
    b.has_job = lambda m: p.m[m].job
    for m in p.m.values():
        m.reset = True
    left = set(names)
    while left and b.now < o.get('most', 3000):
        p.tick()
        for n in list(left):
            m = p.m[n]
            m.start = m.start or m.state == 'STANDBY'
            m.release = m.release or bool(m.at_wait) or m.serving is not None
            if m.done or m.latch:
                left.discard(n)
            elif m.state == 'READY' and not m.job:
                p.ask(n, 'nominal')
    return b, p, not left, [f'{n}: not finished' for n in sorted(left)]


def main():
    o = json.loads(sys.argv[1])
    b, p, done, bad = (
        product(o) if o['scene'] == 'product' else machines(o, [] if o['scene'] == 'all' else [o['scene']])
    )
    out = b.ask('report')
    out['done'] = done
    out['open'] = bad
    out['stops'] = {n: str(m.latch or m.fault) for n, m in p.m.items() if m.latch or m.fault}
    pathlib.Path(sys.argv[2]).write_text(json.dumps(out), encoding='utf-8')
    b.close()


if __name__ == '__main__':
    main()
