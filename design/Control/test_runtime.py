"""Runs every move list of every machine on the simulated bus and then breaks things on purpose. Fails if a list does not finish at home, if a machine keeps moving
after a fault, starts without a reset, or moves two interlocked machines at once."""

import json, pathlib, random, sys, tempfile, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import concurrent.futures as cf
from runtime import Plant, settle, TICK
from sim import SimBus
import recipes

CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
[
    recipes.short(c) for c in CFG['machines'].values()
]  # little heat and short waits here, test_process.py runs the real ones
one = lambda n: dict(machines={n: CFG['machines'][n]}, interlocks=[])


def wake(P, m):
    for k in range(40):
        P.tick()
    m.reset = True
    P.tick()
    m.start = True
    for k in range(60):
        P.tick()


def play(P, m, job, stop=None, dt=TICK):
    m.taken(job)
    assert P.ask(m.name, job), (m.name, job, m.state, m.fault)
    n = 0
    while m.job and n < 240000:  # with the pauses in which small actuators cool
        P.tick(dt)
        n += 1
        m.release = bool(m.serving)
        if stop and stop(n):
            return n
        if m.state in ('FAULT', 'NEED_PERSON', 'SAFE_OFF', 'STANDBY'):
            return n
    return n


def teach(name):
    c = one(name)
    runs = {}
    out = []
    for r in range(2 if c['machines'][name]['axes'] else 0):
        b = SimBus(c)
        P = Plant(c, b)
        m = P.m[name]
        m.teach = runs
        wake(P, m)
        for j in c['machines'][name]['moves']:
            play(P, m, j, dt=0.1)  # coarse rounds: only what the sensors show at the end of a step is kept
        if m.state != 'READY' or len(m.done) != len(c['machines'][name]['moves']):
            out.append(f'teach run ends in {m.state}: {m.fault}')
    return name, settle(runs), out


def machine(a):
    name, part, L = a
    out = []
    c = one(name)
    t = 0
    if not c['machines'][name]['axes']:
        return name, 0, 0, []
    b = SimBus(c)
    P = Plant(c, b, learned=L)
    m = P.m[name]
    wake(P, m)
    jobs = list(c['machines'][name]['moves'])
    for j in jobs if part == 'lists' else []:
        t += play(P, m, j)
    if part == 'faults':
        pass
    elif m.state != 'READY' or m.done != jobs:
        out.append(f'run ends in {m.state} after {len(m.done)} of {len(jobs)}: {m.fault}')
    if part == 'lists':
        if any(abs(v) > 0.05 for v in m.goal.values()):
            out.append(f'not at home at the end: {m.goal}')
        return name, t, 0, out
    # 2 faults in the middle of the longest list
    rng = random.Random(name)
    job = max(jobs, key=lambda j: len(c['machines'][name]['moves'][j]))
    drv = [d for a in c['machines'][name]['axes'].values() for d in a['drives']]
    tried = 0
    for kind in ('safety', 'drive', 'lost', 'stuck', 'sensor', 'level', 'power', 'stop'):
        if kind == 'level' and not c['machines'][name]['watches']:
            continue  # no analog signal tells anything about its part
        for go in range(3):
            tmp = tempfile.TemporaryDirectory()
            jp = pathlib.Path(tmp.name) / 'j'
            b = SimBus(c)
            P = Plant(c, b, journal=jp, learned=L)
            m = P.m[name]
            wake(P, m)
            at = rng.randrange(5, 400)
            hit = [0]

            def stop(n):
                if n == at:
                    d = rng.choice(drv)
                    hit[0] = 1
                    if kind == 'safety':
                        b.safe = False
                    if kind == 'drive':
                        b.err[d] = 'overcurrent'
                    if kind == 'lost':
                        b.lost.add(d)
                    if kind == 'stuck':
                        b.stuck[d] = 1
                    if kind == 'stop':
                        m.stop = True
                    if kind == 'sensor':
                        for i in c['machines'][name]['inputs']:
                            a = (name, i['slot'], i['channel'])
                            b.act[a] = not b.read(a)
                    if kind == 'level':  # the part is lost, or the air stays away: inputs/watches.csv
                        w = rng.choice(c['machines'][name]['watches'])
                        low = (w['low'] + w['high']) / 2 if w['outside'] else w['low'] - 50
                        b.shows.update({(name, *a): low for a in w['at']})
                        hit.append(w['use'])
                    if kind == 'power':
                        return True
                return False

            play(P, m, job, stop)
            if not hit[0]:
                tmp.cleanup()
                continue
            tried += 1
            P.tick()
            if kind == 'power':  # new program, same machine: it must know where it stands and ask for a reset
                pos = {k: v['p'] for k, v in b.d.items()}
                b2 = SimBus(c)
                [b2.d[k].update(p=v, dem=v) for k, v in pos.items()]
                P = Plant(c, b2, journal=jp, learned=L)
                m = P.m[name]
                m.start = True
                for k in range(80):
                    P.tick()
                if m.state != 'SAFE_OFF' or any(v['on'] for v in b2.d.values()):
                    out.append(f'power cut at {at}: starts without a reset')
                m.reset = True
                P.tick()
                m.start = True
                P.tick()
                P.tick()
                true = all(
                    abs(b2.position(d) / a['per_mm'] - m.goal[n]) < 0.25
                    for n, a in c['machines'][name]['axes'].items()
                    for d in a['drives']
                )
                if (m.state == 'ENERGISE') != true and m.state != 'NEED_PERSON':
                    out.append(f'power cut at {at}: {m.state} though the record is {"right" if true else "wrong"}')
                tmp.cleanup()
                continue
            k = 0
            while kind == 'stuck' and m.job and m.state == 'RUN' and k < 40000:
                P.tick(0.05)
                k += 1  # a jam shows only when that axis is asked to move
            if kind == 'stuck' and not m.job:
                tmp.cleanup()
                continue
            for k in range(120):
                P.tick()
            still = [v['p'] for v in b.d.values()]
            m.start = True
            for k in range(60):
                P.tick()
            if [v['p'] for v in b.d.values()] != still:
                out.append(f'{kind} at {at}: still moves, {m.state}')
            if kind in ('safety', 'drive', 'lost') and any(v['on'] for k, v in b.d.items() if k not in b.lost):
                out.append(f'{kind} at {at}: torque stays on in {m.state}')
            if kind == 'level' and (m.job and m.state == 'RUN' or hit[1] not in m.why()):
                out.append(f'level at {at}: {hit[1]} lost and {m.state}, {m.why()}')
            if kind == 'stuck' and m.state != 'FAULT':
                out.append(f'stuck drive at {at} not noticed')
            tmp.cleanup()
    return name, t, tried, out


def pairs():
    bad = []
    n = 0
    for a, b_ in CFG['interlocks']:
        c = dict(machines={k: CFG['machines'][k] for k in (a, b_)}, interlocks=[[a, b_]])
        b = SimBus(c)
        P = Plant(c, b)
        [wake(P, P.m[k]) for k in (a, b_)]
        todo = {k: list(c['machines'][k]['moves']) for k in (a, b_)}
        away = lambda k: any(
            abs(b.position(d) / x['per_mm']) > 0.5 for x in c['machines'][k]['axes'].values() for d in x['drives']
        )
        for _ in range(200000):
            for k in (a, b_):
                if todo[k] and P.m[k].taken(todo[k][0]) and P.ask(k, todo[k][0]):
                    todo[k].pop(0)
            P.tick()
            n += 1
            if away(a) and away(b_):
                bad.append((a, b_))
                break
            if not any(todo.values()) and not P.m[a].job and not P.m[b_].job:
                break
        if any(todo.values()):
            bad.append((a, b_, 'never finished', todo))
    return n, bad


if __name__ == '__main__':
    t0 = time.time()
    bad = []
    ticks = faults = 0
    names = sorted(CFG['machines'], key=lambda n: -sum(len(q) for q in CFG['machines'][n]['moves'].values()))
    with cf.ProcessPoolExecutor(10) as ex:
        T = {n: L for n, L, o in ex.map(teach, names) if not bad.extend((n, v) for v in o)}
        for n, t, f, o in ex.map(machine, [(n, p, T[n]) for n in names for p in ('lists', 'faults')]):
            ticks += t
            faults += f
            bad += [(n, v) for v in o]
    k, p = pairs()
    bad += p
    [print('  ', b) for b in bad[:30]]
    print(
        f'{len(names)} machines, {ticks * TICK / 3600:.1f} h of machine time, {faults} faults put in, interlocks {len(CFG["interlocks"])} over {k} rounds, wrong {len(bad)}, {time.time() - t0:.0f} s'
    )
    sys.exit(1 if bad else 0)
