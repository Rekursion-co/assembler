"""Do the steps without a moving axis do their work? The oven, the heated chuck and nozzle, the air lock, the belts and reels, saw and lathe, on simulated machines.
The heated bodies are simple: one mass, one loss, two sensors that lag by three seconds, and a board that follows the air of the oven (sim.py, BODY and BEHIND). A pass says that program and recipe fit together. verify/ has the oven in detail, and the real curve needs the 30 coupons.

python test_process.py              all cases
python test_process.py oven dead    some of them
"""

import concurrent.futures as F, csv, json, pathlib, random, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import runtime as R, sim

CFG = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
PASTE = dict(
    peak=(230, 250), liquid=(30, 100), soak=(0, 120), warming=(0.5, 2.5), rise=3.0, fall=-6.0
)  # data sheet of Indium5.1ATR, form 98521 R2, acceptable. The paste that is bought decides
LIQUID, SOLID = 217.0, 210.0


class Run:
    def __init__(s, m, bytes_=False):
        c = dict(CFG['machines'][m], looks={})
        s.m, cfg = m, dict(machines={m: c}, interlocks=[])
        if bytes_:
            import simhw

            tab = list(csv.DictReader(open(H / 'address.csv', encoding='utf-8')))
            s.w, s.bus = simhw.rig(cfg, tab, random.Random(3), drop=0.002, spoil=0.002)
            s.ovens = {k[2]: o for k, o in s.w.ovens.items()}
        else:
            s.bus = sim.SimBus(cfg)
            s.ovens = {k[1]: o for k, o in s.bus.ovens.items()}
        s.P = R.Plant(cfg, s.bus)
        s.x = s.P.m[m]
        s.t = 0.0
        s.bad = []
        s.trace = []
        s.ready()

    def until(s, f, most, each=lambda: None):
        end = s.t + most
        while s.t < end:
            s.P.tick()
            s.t += R.TICK
            each()
            if f():
                return True
        return False

    def ready(s):
        s.x.reset = True
        s.until(lambda: s.x.state in ('STANDBY', 'READY'), 12)
        s.x.start = True
        s.need(s.until(lambda: s.x.state in ('READY', 'RUN'), 6), 'does not get ready', s.x.state, s.x.latch)

    def need(s, ok, *what):
        ok or s.bad.append(' '.join(str(w) for w in what))
        return ok

    def note(s):
        s.trace.append(
            (s.t, s.x.k, bool(s.x.moving), *(o.T for o in s.ovens.values()), *(o.board for o in s.ovens.values()))
        )

    def job(s, most, stop=lambda: False, name='nominal'):
        s.need(s.P.ask(s.m, name), 'job refused')
        return s.on(most, stop)

    def on(s, most, stop=lambda: False):
        n = len(s.x.done)
        s.until(lambda: len(s.x.done) > n or s.x.state in ('FAULT', 'NEED_PERSON') or stop(), most, s.note)
        return len(s.x.done) > n

    def emergency(s, sec=5.0):
        """Stop button, then a person puts it right again."""
        s.bus.safe = False
        s.until(lambda: False, sec)
        o = [
            (n, k)
            for n, h in s.x.cfg['heaters'].items()
            for k in ('main', 'power')
            if s.bus.outs.get((s.m, *h[k])) == 'on'
        ]
        s.need(not o, 'heater still switched on after a stop:', o)
        s.bus.safe = True
        s.until(lambda: False, 0.5)
        s.ready()
        [s.x.seen(n) for n in list(s.x.check)]
        s.need(not s.x.go_on(), 'cannot go on')


def curve(r):
    """The figures of a solder curve, on the board and not in the air."""
    T = [q[-1] for q in r.trace]
    top = T.index(max(T))
    n = round(3 / R.TICK)
    slope = [(T[i + n] - T[i]) / 3 for i in range(0, len(T) - n, 25)]
    return dict(
        peak=max(T),
        liquid=sum(v > LIQUID for v in T) * R.TICK,
        soak=sum(140 < v < 170 for v in T[:top]) * R.TICK,
        warming=(T[top] - T[0]) / max(1.0, top * R.TICK),
        rise=max(slope),
        fall=min(slope),
        moved_hot=max([q[-1] for q in r.trace if q[2] and q[1] >= 6] or [0]),
    )


def fits(r, c):
    for k in ('peak', 'liquid', 'soak', 'warming'):
        r.need(PASTE[k][0] <= c[k] <= PASTE[k][1], k, round(c[k], 1), 'outside', PASTE[k])
    r.need(c['rise'] <= PASTE['rise'], 'gets hot too quickly', round(c['rise'], 2), 'K/s')
    r.need(c['fall'] >= PASTE['fall'], 'gets cold too quickly', round(c['fall'], 2), 'K/s')
    r.need(c['moved_hot'] < SOLID, 'the board moves while the solder is soft', round(c['moved_hot']))


def oven(bytes_=False):
    r = Run('N09', bytes_)
    r.need(r.job(1500), 'did not finish', r.x.latch)
    c = curve(r)
    fits(r, c)
    return r, {k: round(v, 1) for k, v in c.items()}


def oven_bytes():
    return oven(True)


def its(r):
    """The oven of N09. Its temperature module moves on the rail when a wire is added or dropped."""
    return r.ovens[str(r.x.cfg['heaters']['Oven heater']['sensors'][0][0])]


def fault(kind, words, at=lambda r: True):
    """The oven gets a fault on the way. The program has to stop it and to say why."""
    r = Run('N09')
    o = its(r)
    r.job(1500, lambda: at(r))
    o.fault = kind
    r.need(not r.on(1500), 'nobody noticed:', kind)
    r.need(any(w in r.x.latch for w in words), 'other reason:', r.x.latch)
    r.until(lambda: False, 1.0)
    h = r.x.cfg['heaters']['Oven heater']
    r.need(r.bus.outs[('N09', *h['main'])] == 'off', 'contactors stay closed')
    r.until(lambda: False, 60)
    top = max(q[3] for q in r.trace)
    r.need(top < h['limit'], 'reached', round(top), 'the limit is', h['limit'])
    return r, r.x.latch


dead = lambda: fault('dead', ['does not get warmer'], lambda r: its(r).T > 60)
stuck = lambda: fault('stuck', ['hotter than asked'], lambda r: its(r).T > 60)
sensor = lambda: fault('sensor', ['broken'], lambda r: its(r).T > 60)


def stop_soak():
    """Stopped in the soak: goes on from the start of the curve and still gives a good one."""
    r = Run('N09')
    r.job(1500, lambda: its(r).T > 160)
    r.emergency()
    r.trace.clear()
    r.need(r.on(1500), 'did not finish after the stop', r.x.latch)
    top = max(q[-1] for q in r.trace)
    r.need(PASTE['peak'][0] <= top <= PASTE['peak'][1], 'peak', round(top))
    return r, round(top)


def stop_cooling():
    """Stopped after the peak: must not solder the same board a second time."""
    r = Run('N09')
    r.job(1500, lambda: r.x.k == 6 and not r.x.hot and r.x.cooked[1] == 5)
    a = its(r).board
    r.emergency()
    r.trace.clear()
    r.need(r.on(1500), 'did not finish after the stop', r.x.latch)
    top = max(q[-1] for q in r.trace)
    r.need(top <= a + 1, 'heated again to', round(top))
    return r, f'{a:.0f}, afterwards at most {top:.0f}'


def printer():
    """No plastic is pushed through a cold nozzle, also not after a stop in the middle of the print."""
    r = Run('H-Polymer')
    f = [n for n, a in r.x.cfg['axes'].items() if a.get('feed')][0]
    nozzle = r.ovens[str(r.x.cfg['heaters']['heater']['sensors'][0][0])]
    chuck = r.ovens[str(r.x.cfg['heaters']['Heated chuck strips']['sensors'][0][0])]
    cold = []
    look = (
        lambda: f in r.x.moving and (nozzle.T < 225 or chuck.T < 70) and cold.append((round(nozzle.T), round(chuck.T)))
    )
    r.job(6000, lambda: look() or r.x.k == 17)
    at = r.x.k
    r.emergency(120.0)
    got = nozzle.T
    r.need(r.on(9000, lambda: bool(look()) and False), 'did not finish', r.x.latch, r.x.state)
    r.need(not cold, 'pushes plastic at', cold[:1])
    r.need(got < 200 and at == 17, 'the nozzle did not cool in the stop, this case proves nothing', got)
    return r, f'nozzle cooled to {got:.0f} in the stop'


def lock():
    """The doors of the air lock stay shut for the whole exchange."""
    r = Run('N18')
    want = [L for L in r.x.cfg['recipe']['nominal'].values()]
    r.need(r.job(3000), 'did not finish', r.x.latch)
    still = {}
    for t, k, moving in r.trace:
        if not moving and str(k) in r.x.cfg['recipe']['nominal']:
            still[k] = still.get(k, 0) + R.TICK
    r.need(len(still) == len(want) and min(still.values()) >= 60, 'waits', still)
    return r, f'{len(still)} times {min(still.values()):.0f} s'


def feeds():
    """Every belt, roll and reel brings what the job asks for, also when it is stopped on the way."""
    out = []
    for m in [
        m for m, c in CFG['machines'].items() if any(a.get('feed') for a in c['axes'].values()) and m != 'H-Polymer'
    ]:
        for stop in (False, True):
            r = Run(m)
            c = r.x.cfg
            c['recipe'] = {}
            A = {n: a for n, a in c['axes'].items() if a.get('feed')}
            want = {n: sum(q['to'].get(n, 0.0) for q in c['moves']['nominal']) for n in A}
            total = dict.fromkeys(A, 0.0)
            old = r.bus.correct

            def correct(d, by, total=total, A=A, old=old):
                n = next(n for n, a in A.items() if d in a['drives'])
                total[n] += by / A[n]['per_mm'] / len(A[n]['drives'])
                old(d, by)

            r.bus.correct = correct
            if stop:
                F_ = [n for n in A]
                r.job(
                    3000,
                    lambda: any(
                        n in r.x.moving
                        and abs(r.bus.position(A[n]['drives'][0])) > 0.3 * abs(r.x.moving[n]) * A[n]['per_mm']
                        for n in F_
                    ),
                )
                r.bus.safe = False
                r.until(lambda: False, 1.0)
                r.bus.safe = True
                r.until(lambda: False, 0.5)
                r.ready()
                [r.x.seen(n) for n in list(r.x.check)]
                r.need(not r.x.go_on(), m, 'cannot go on')
                r.need(r.on(3000), m, 'did not finish', r.x.latch, r.x.fault)
            else:
                r.need(r.job(3000), m, 'did not finish', r.x.latch, r.x.fault)
            off = {n: round(total[n] - want[n], 2) for n in A if abs(total[n] - want[n]) > 0.15}
            r.need(not off, m, 'stopped on the way' if stop else '', 'brings the wrong amount', off, 'of', want)
            out.append(r)
    for r in out[1:]:
        out[0].bad += r.bad
    return out[0], f'{len(out)} jobs'


def spindles():
    """Way of the tool in each turn, taken from where the axes really are."""
    rows = list(csv.DictReader(open(H.parent / 'inputs/spindles.csv', encoding='utf-8')))
    got = {}
    first = None
    for s in rows:
        r = Run(s['machine'])
        first = first or r
        A = r.x.cfg['axes']
        at = lambda n: r.bus.position(A[n]['drives'][0]) / A[n]['per_mm']
        a, b = float(s['cut_from']), float(s['cut_to'])
        P = []
        r.job(600, lambda: P.append((at(s['spindle']), at(s['feed_axis']))) or False)
        worst = 0.0
        i = 0
        for j, (w, z) in enumerate(P):
            while i + 1 < j and P[i + 1][0] <= w - 360:
                i += 1  # the last moment before one whole turn
            if P[i][0] <= w - 360 and min(a, b) <= z <= max(a, b) and (P[j][1] - P[i][1]) * (b - a) > 0:
                worst = max(worst, abs(P[j][1] - P[i][1]) * 360 / (w - P[i][0]))
        rpm = max((P[j][0] - P[j - 10][0]) / 360 / (10 * R.TICK) * 60 for j in range(10, len(P)))
        first.need(0 < worst <= 1.05 * float(s['mm_per_turn']), s['machine'], 'cuts', round(worst, 3), 'mm in a turn')
        first.need(rpm <= 1.02 * float(s['rpm']), s['machine'], 'turns with', round(rpm))
        got[s['machine']] = f'{worst:.3f} mm in each turn, {rpm:.0f} rpm'
    return first, got


def holds():
    """Does every magnet and valve hold its piece exactly while the piece rides on its axis? The study says where axis and piece stand at each step, holds.csv says when it is held."""
    sys.path.insert(0, str(H.parent / 'src'))
    import re, actions, trace

    at = lambda pose, g: tuple(float(v) for v in (list(pose.get(g) or []) + [0.0] * 3)[:3])
    bad, rode, runs = [], 0, {}
    T = list(csv.DictReader(open(H.parent / 'inputs/holds.csv', encoding='utf-8')))
    for r in (r for r in T if r['piece']):
        m = r['machine']
        before = rode
        runs[m] = runs.get(m) or trace.run(m)['traces']
        for name in (q for q in CFG['machines'][m]['moves'] if q in runs[m]):
            tr = [s for s in runs[m][name] if 'move' in s]
            ev, pose = [''] + [s.get('event', '') for s in tr], [{}] + [s['move'] for s in tr]
            W = actions.holding(r, ev, len(ev), lambda i: i)
            for t in range(2, len(ev)):
                by = lambda g: tuple(round(a - b, 2) for a, b in zip(at(pose[t], g), at(pose[t - 1], g)))
                ride = by(r['carrier'])
                if max(map(abs, ride)) < 2:
                    continue  # magnets of N10 give way by a millimetre while the sheet bends
                along = any(by(g) == ride for g in r['piece'].split())
                held = any(i <= t and (j is None or t < j) for i, j in W)
                rode += along and held
                if along != held and not (along and r['empty'] and re.search(r['empty'], ev[t], re.I)):
                    bad.append(
                        f"{m} {r['output']} {name}, {ev[t][:30]}: "
                        + ('held, but it stays' if held else 'rides, but nothing holds it')
                    )
        if rode == before:
            bad.append(f'{m} {r["output"]}: never carries anything')
    return Note(bad), f'{len(T)} holders, {rode} steps with a piece on the way'


class Note:
    def __init__(s, bad):
        s.bad = bad


def half():
    """A list that stops with the piece in the air: the piece stays held, the next list is refused, a person takes the piece. The real machine does not start such a list at all."""
    first, n = None, 0
    for m, c in CFG['machines'].items():
        for q in c.get('half', ())[:1]:
            valve = {tuple(a['out']) for L in c['acts'][q].values() for a in L if a.get('level')}
            r = Run(m)
            first = first or r
            ends = len(r.x.done)
            r.P.ask(m, q)
            first.need(
                r.until(lambda: len(r.x.done) > ends, 900) and r.x.state == 'READY',
                m,
                q,
                'does not end',
                r.x.state,
                r.x.latch,
            )
            on = {o: r.bus.outs.get((m, *o)) for o in valve}
            first.need(r.x.held or r.x.locked, m, q, 'nothing holds the piece')
            first.need(not valve or 'on' in on.values(), m, q, 'the vacuum valve lets go', on)
            r.until(lambda: False, 1)
            first.need(not r.x.held or not r.x.fault_now(), m, q, 'the vacuum goes away', r.x.fault_now())
            first.need(not r.P.ask(m, 'nominal'), m, 'starts the next job with a piece in its grip')
            r.x.hand = True
            r.x.let_go()
            r.x.hand = False
            first.need(not r.x.held and not r.x.locked, m, 'a person cannot take the piece')
            r.P.live = True
            [setattr(r.x, 'trail', None), r.x.goal.update(dict.fromkeys(r.x.goal, 0.0))]
            first.need(not r.P.ask(m, q), m, 'the real machine starts a list that stops half way')
            n += 1
    return first, f'{n} machines'


def again():
    """Every machine does its job three times in a row. It must be at home after each way back, and no spindle, winder or screw may have turned back."""
    first, n, turns = None, 0, {}
    for m, c in CFG['machines'].items():
        if not c['moves'].get('nominal') or c.get('serve') or c.get('recipe'):
            continue
        r = Run(m)
        first = first or r
        for k in range(3):
            for q in ('nominal', 'nominal (way back)'):
                ends = len(r.x.done)
                ok = r.P.ask(m, q) and r.until(
                    lambda: len(r.x.done) > ends or r.x.state in ('FAULT', 'NEED_PERSON'), 2400
                )
                if not first.need(ok and r.x.state == 'READY', m, q, k + 1, 'stops', r.x.state, r.x.latch):
                    break
            else:
                away = {a: z for a, z in r.x.goal.items() if abs(z) > 0.1 + c['axes'][a].get('inpos', 0)}
                first.need(not away, m, 'not at home after job', k + 1, away)
                continue
            break
        for a in (a for a, v in c['axes'].items() if v.get('turns')):
            there = [s['to'][a] for s in c['moves']['nominal'] if a in s['to']]
            back = [s['to'][a] for s in c['moves']['nominal (way back)'] if a in s['to']]
            whole = c['axes'][a]['turns'] == 'whole'
            first.need(abs(back[-1] - there[-1]) <= 180 if back and whole else not back, m, a, 'turns back', back[-1:])
            turns[a] = round(there[-1] / 360)
        n += 1
    return first, f'{n} machines, turns that stay done: {turns}'


CASES = dict(
    again=again,
    holds=holds,
    half=half,
    oven=oven,
    oven_bytes=oven_bytes,
    dead=dead,
    stuck=stuck,
    sensor=sensor,
    stop_soak=stop_soak,
    stop_cooling=stop_cooling,
    printer=printer,
    lock=lock,
    feeds=feeds,
    spindles=spindles,
)


def case(n):
    r, got = CASES[n]()
    return n, r.bad, got


def main():
    names = sys.argv[1:] or list(CASES)
    wrong = 0
    with F.ProcessPoolExecutor(8) as ex:
        for n, bad, got in ex.map(case, names):
            wrong += bool(bad)
            print(f"{'wrong ' if bad else 'ok    '}{n:14s}", got, *bad[:4], sep='  ')
    print(f'process steps: {len(names)} cases, wrong {wrong}')
    return wrong


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(1 if main() else 0)
