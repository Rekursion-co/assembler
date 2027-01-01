"""One product runs through the whole line on simulated machines: 17 steps, 15 machines, a simulated person who carries and confirms and hands the board over from the aisle. The same product also runs with the loader N18 (inputs/line_loader.csv). Then the ways it can go wrong, and faulty copies of the list and of the sender that this test has to notice.
The route of the board, the places where a machine stands still for the carrier and the rule "N18 stands still at the place of its neighbour" are written here once more, by themselves, and not read from the list.

python test_line.py            all cases
python test_line.py good       only one of them, or "faulty" for the eleven faulty copies. "good" and "loader" run with the real times and heating curves, the others ten times faster and without heating
H-Polymer prints only the first and last lines of its list here. products.py checks every target of the whole list.
"""

import concurrent.futures as F, json, pathlib, sys, tempfile, types

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import line, products, runtime as R, sim

ROUTE = [
    'L-Lot-gate',
    'L-Issue-rack',
    'N17',
    'N18',
    'C-Board-production',
    'C-Passive-scanner',
    'N11',
    'N19',
    'L-Dispatch-station',
]
GUEST = {
    'N16': (-970.0, -24.0),
    'N08': (0.0, 0.0),
    'N09': (0.0, -24.0),
}  # who works while N18 stands. Carriage and lift of N18 then, read by hand from the study: N16 at the far end, N09 at the near end, N08 at the seat
LEADS, SCREWS, PARTS = 5, 4, 18
HAND = {
    'N16': {'N16/X1': 175.0, 'N16/Z6': 17.0},
    'N08': {'N08/Y2': 255.0, 'N08/Z4': 0.0, 'N08/X1': -112.0, 'N08/Y3': -100.0},
    'N09': {'N09/Y1': -435.0, 'N09/Z3': 17.0},
}  # where a machine has to stand still while the carrier is set down or taken out by hand, read by hand from the study


class Eyes:
    """Cameras and meters that say yes, but for the checks in bad."""

    def __init__(s, bad=()):
        s.bad, s.asked = set(bad), []

    def ask(s, m, q, expect=None):
        s.asked.append((m, q['check']))
        return q['check']

    def answer(s, k):
        return dict(ok=k not in s.bad, value=None, why='planted' if k in s.bad else '')

    def tick(s):
        pass

    def cancel(s, k):
        pass


def config(quick, rows=None):
    P = products.join(json.loads((H / 'plant.json').read_text(encoding='utf-8')))
    names = {r['machine'] for r in rows or line.table()} - {''} | {'N01', 'N04'}
    c = dict(machines={n: P['machines'][n] for n in sorted(names)}, interlocks=P['interlocks'])
    q = c['machines']['H-Polymer']
    n = len(q['moves']['SB8'])
    q['moves']['SB8'] = q['moves']['SB8'][:60] + q['moves']['SB8'][-11:]
    for k in ('acts', 'recipe'):
        if q.get(k, {}).get('SB8'):
            q[k]['SB8'] = {str(int(i) if int(i) < 60 else int(i) - n + 71): v for i, v in q[k]['SB8'].items()}
    if quick:
        for q in c['machines'].values():
            q['recipe'] = {}
            for a in q['axes'].values():
                a.pop('speed', None)
            for L in q['moves'].values():
                for m in L:
                    m['seconds'] = max(0.05, m['seconds'] / 10)
    return c


class Run:
    def __init__(s, rows=None, quick=True, bad=(), asleep=(), path=None, sender=line.Line, bus=sim.SimBus):
        s.c = config(quick, rows)
        s.bus = bus(s.c)  # physics/ puts a bus with masses, voltages and temperatures here
        s.eyes = Eyes(bad)
        s.P = R.Plant(s.c, s.bus, None, None, s.eyes)
        s.P.live = True  # only lists that the real machine may run
        s.L = sender(s.P, path, rows)
        s.t = 0.0
        s.jobs = []  # machine, job, start, end
        s.now = {}
        s.bad = []
        s.asleep = set(asleep)
        s.aisle = not any(r['machine'] == 'N18' for r in s.L.T)
        s.board = []  # by hand from the aisle: machine, 'in' or 'out', time
        for n, m in s.P.m.items():
            if n not in s.asleep:
                m.reset = True
        s.until(lambda: s.t > 1, 5)
        s.until(lambda: all(m.state == 'STANDBY' for n, m in s.P.m.items() if n not in s.asleep), 20)
        for n, m in s.P.m.items():
            m.start = n not in s.asleep
        s.until(lambda: all(m.state == 'READY' for n, m in s.P.m.items() if n not in s.asleep), 20)

    def until(s, f, most, person=False):
        end = s.t + most
        while s.t < end:
            s.round()
            s.L.tick()
            s.t += R.TICK
            s.watch()
            if person:
                [s.L.ok(n) for n, q in s.L.st.items() if q['state'] in ('before', 'after')]
                for n, h in s.hands():
                    s.bus.turned(h)
                for n in HAND if s.aisle else ():
                    s.hand_over(n)
            if f():
                return True
        return False

    def round(s):
        """As Plant.tick, but a machine without a job is asked only ten times a second. That saves most of the time."""
        s.n = getattr(s, 'n', 0) + 1
        s.bus.step(R.TICK)
        for m in s.P.m.values():
            if m.job or m.state not in ('READY', 'SAFE_OFF') or s.n % 10 == 0:
                m.tick(s.bus.safe, R.TICK)

    def hands(s):
        h = getattr(s.bus, 'hand', {})
        return [(d, d) for d, q in h.items() if q.get('ask') is not None]

    def hand_over(s, n):
        """The person sets the carrier down or takes it out, and only then presses the button. Half a second in between, in which nothing may move."""
        m = s.P.m[n]
        if not m.at_wait:
            return s.asked.pop(n, None) if hasattr(s, 'asked') else None
        s.asked = getattr(s, 'asked', {})
        t = s.asked.setdefault(n, s.t)
        if m.moving or any(abs(m.goal[a] - z) > 0.1 for a, z in HAND[n].items()):
            s.bad.append(f'{n} asks for the carrier but does not stand still at the aisle')
        if s.t - t > 0.5 and not m.release:
            here = [b for b in s.board if b[0] == n]
            s.board.append((n, 'out' if len(here) % 2 else 'in', s.t))
            m.release = True
            s.asked.pop(n)

    def watch(s):
        for n, m in s.P.m.items():
            if m.job and n not in s.now:
                s.now[n] = (m.job, s.t)
            elif not m.job and n in s.now:
                s.jobs.append((n, *s.now.pop(n), s.t))
        for n, (x, z) in GUEST.items():
            if not s.aisle and s.P.m[n].job:
                h = s.P.m['N18']
                if (
                    h.moving
                    or abs(h.goal['N18/X1'] - x) > 0.1
                    or abs(h.goal['N18/Z4'] - z) > 0.1
                    or h.goal['N18/Z5'] > 0.1
                    and n == 'N08'
                ):
                    w = f'N18 is not at rest at the place of {n} while it works'
                    w in s.bad or s.bad.append(w)

    def whole(s):
        """What has to be true of a finished product, by the rules of this file."""
        E = {}
        [E.setdefault(n, []).append((a, b)) for n, j, a, b in s.jobs]
        way = [q for m in ROUTE for q in (('N16', 'N08', 'N09') if m == 'N18' and s.aisle else (m,))]
        for a, b in zip(way, way[1:]):
            if a not in E or b not in E:
                s.bad.append(f'{a} or {b} has not worked')
            elif E[b][0][0] < E[a][-1][1]:
                s.bad.append(f'{b} starts before {a} is finished')
        for a, b in (
            ('N16', 'N08'),
            ('N08', 'N09'),
            ('N07', 'N19'),
            ('E-Harness', 'N19'),
            ('H-Polymer', 'N10'),
            ('N10', 'N11'),
        ):
            if a not in E or b not in E or E[b][0][0] < E[a][-1][1]:
                s.bad.append(f'{b} starts before {a} is finished')
        n = lambda m, w: sum(q == m and not j.endswith('back)') for q, j, *_ in s.jobs) == w or s.bad.append(
            f'{m} does not work {w} times'
        )
        n('N07', LEADS), n('E-Harness', LEADS), n('N11', SCREWS), n('N18', int(not s.aisle)), n('N16', 1), n(
            'N08', 1
        ), n('N09', 1)
        if s.aisle and [b[:2] for b in s.board] != [(m, w) for m in ('N16', 'N08', 'N09') for w in ('in', 'out')]:
            s.bad.append(f'the board goes a wrong way: {[" ".join(b[:2]) for b in s.board]}')
        if s.eyes.asked.count(('N08', 'part turn')) != PARTS:
            s.bad.append('N08 has not placed every part')
        away = [
            m
            for m, x in s.P.m.items()
            if any(abs(z) > 0.6 for a, z in x.goal.items() if not x.cfg['axes'][a].get('turns'))
        ]
        if away:
            s.bad.append(f'not at home at the end: {away}')
        return s.bad


def product(rows=None, quick=True, **w):
    r = Run(rows, quick, **w)
    r.L.begin('SB8-TEST')
    if not r.until(lambda: all(q['state'] == 'done' for q in r.L.st.values()), 400 if quick else 9000, True):
        r.bad.append(
            'not finished: '
            + ', '.join(f"{n} {q['state']} {q['why']}" for n, q in r.L.st.items() if q['state'] not in ('done', 'wait'))
        )
    r.whole()
    return r


def good():
    r = product(quick=False)
    return (
        r.bad,
        f'{len(r.jobs)} jobs in {len({j[0] for j in r.jobs})} machines, {r.t / 60:.0f} min of machine time with one lead after the other. The board by hand: '
        + ', '.join(f'{m} {w} {t / 60:.1f}' for m, w, t in r.board),
    )


def loader():
    """With N18: it carries the board through all three machines and stands still at each of them."""
    r = product(line.table('line_loader'), quick=False)
    return r.bad, f'{r.t / 60:.0f} min, nobody touches the board between N17 and C-Board-production'


def verdict(name='line'):
    """The camera refuses the paste: the board goes no further, the leads go on. A loader stays where it is."""
    r = Run(line.table(name), bad=['paste'])
    r.L.begin('SB8-TEST')
    r.until(lambda: False, 400, True)
    b = [] if r.P.m['N16'].state in ('FAULT', 'NEED_PERSON') else ['N16 goes on with bad paste']
    if any(n in ('N08', 'N09') for n, *_ in r.jobs) or r.L.st['place']['state'] != 'wait':
        b.append('the next machine starts after a bad verdict')
    if not r.aisle and r.P.m['N18'].at_wait != 'print':
        b.append('N18 leaves')
    if len(r.board) > 1:
        b.append('the page asks for the carrier although nobody has decided')
    if not r.L.st['print']['why']:
        b.append('the page does not say why')
    if r.L.st['leads']['state'] != 'done':
        b.append('the leads stop too')
    return b, r.L.st['print']['why']


def dropped():
    """A person drops the job of N08 on the way."""
    r = Run()
    r.L.begin('SB8-TEST')
    r.until(lambda: r.P.m['N08'].job and r.P.m['N08'].k > 30, 900, True)
    m = r.P.m['N08']
    m.stop = True
    r.until(lambda: m.state not in ('RUN', 'STOPPING'), 5)
    m.drop()
    r.until(lambda: False, 5, True)
    q = r.L.st['place']
    b = [] if q['state'] == 'look' else ['a dropped job counts as done: ' + q['state']]
    b += [] if r.L.decide('place', 'again') else ['goes on although N08 is not at home']
    b += ['N09 has started'] if any(j[0] == 'N09' for j in r.jobs) or r.P.m['N09'].job else []
    return b, q['why']


def warm(sender=line.Line):
    """A cabinet gets too warm while N08 works and N18 waits beside it. What has begun comes to its end, nothing new begins. After Go on the product gets finished."""
    r, words = Run(sender=sender), ['']
    r.L.air = types.SimpleNamespace(blocked=lambda: words[0])
    r.L.begin('SB8-TEST')
    r.until(lambda: r.P.m['N08'].job and r.P.m['N08'].k > 30, 900, True)
    words[0], t = 'cabinet power was too warm', r.t
    guest = {q['machine'] for q in r.L.T if q['at']}
    r.until(lambda: False, 120, True)
    b = [
        f'{m} begins {j}'
        for m, j, a, _ in [*r.jobs, *((m, j, a, 0) for m, (j, a) in r.now.items())]
        if a > t + 0.1 and m not in guest and not j.endswith('(way back)')
    ]
    b += [f'{m} still works after two minutes' for m in r.now if m not in guest]
    b += [] if any(j[3] > t for j in r.jobs) else ['what had begun does not come to its end']
    b += (
        []
        if any('too warm' in q['why'] for q in r.L.st.values() if q['state'] == 'send')
        else ['the page does not say why nothing begins']
    )
    n = len(r.jobs)
    words[0] = ''
    r.until(lambda: all(q['state'] == 'done' for q in r.L.st.values()), 400, True)
    b += r.whole() + ([] if all(q['state'] == 'done' for q in r.L.st.values()) else ['does not go on when it is cool'])
    words[0] = 'cabinet power was too warm'
    b += [] if 'too warm' in r.L.begin('SB8-NEXT') else ['a new product begins in the heat']
    return b, f'{n} jobs before the stop had its way, {len(r.jobs) - n} after Go on'


def restart():
    """The program ends while N08 works. The new one knows what is done, sends nothing twice and asks a person."""
    f = pathlib.Path(tempfile.mkdtemp()) / 'j.line'
    r = Run(path=f)
    r.L.begin('SB8-TEST')
    r.until(lambda: r.P.m['N08'].job and r.P.m['N08'].k > 30, 900, True)
    done = {n for n, q in r.L.st.items() if q['state'] == 'done'}
    z = Run(path=f)
    z.until(lambda: False, 30, True)
    b = (
        []
        if z.L.unit == 'SB8-TEST' and done <= {n for n, q in z.L.st.items() if q['state'] == 'done'}
        else ['forgets what is done']
    )
    b += [
        f'{n} is sent once more'
        for n in ('gate', 'port', 'print')
        if any(j[0] == next(t['machine'] for t in z.L.T if t['step'] == n) for j in z.jobs)
    ]
    b += [] if z.L.st['place']['state'] == 'look' else ['a step that was at work goes on by itself']
    return b, f'{len(done)} steps known as done'


def asleep():
    """N16 is not switched on: its step waits and says so."""
    r = Run(asleep=['N16'])
    r.L.begin('SB8-TEST')
    r.until(lambda: False, 300, True)
    q = r.L.st['print']
    return (
        []
        if q['state'] == 'send' and 'not ready' in q['why'] and not r.now.get('N16')
        else ['sent to a machine that is not ready']
    ), q['why']


def rail():
    """N13 with a person: six times the page asks, the vacuum is proved before every lift, and a leak stops the lift."""
    import screen

    b = []
    for leak in (False, True):
        P = products.join(json.loads((H / 'plant.json').read_text(encoding='utf-8')))
        c = dict(machines={'N13': P['machines']['N13']}, interlocks=[])
        bus = sim.SimBus(c)
        p = R.Plant(c, bus)
        p.live = True
        page = screen.Screen(p)
        m = p.m['N13']
        valve, level = ('N13', *c['machines']['N13']['acts']['rail']['0'][-1]['out']), (
            'N13',
            *c['machines']['N13']['acts']['rail']['0'][-1]['level'],
        )
        texts, seen = [], []
        m.reset = True
        t = 0.0
        while t < 90 and not m.done and m.state != 'FAULT':
            if leak and m.k == 2:
                bus.leak.add(level)
            p.tick()
            page.tick()
            t += R.TICK
            if m.state == 'STANDBY':
                m.start = True
            if m.state == 'READY' and not m.job and not m.done:
                p.ask('N13', 'rail')
            if m.at_wait and (not texts or texts[-1] != m.at_wait):
                texts.append(m.at_wait)
                seen.append((m.at_wait.startswith('Vacuum holds'), bus.outs.get(valve) == 'on', bool(m.held)))
                page.order(dict(machine='N13', action='release')) and b.append('the button is refused')
            for d, q in getattr(bus, 'hand', {}).items():
                q.get('ask') is not None and bus.turned(d)
        if not leak:
            b += [] if m.done and len(texts) == 7 else [f'not finished: {len(texts)} {m.latch}']
            b += (
                []
                if all(on == holds and held == holds for holds, on, held in seen[:-1])
                else ['the vacuum is not on when the page says so']
            )
            b += [] if bus.outs.get(valve) == 'off' else ['the valve stays open']
        elif m.state != 'FAULT' or 'vacuum' not in m.latch:
            b.append('a leak is not noticed')
    return b, '7 questions, vacuum proved 3 times'


def first():
    """The first line leaves machines out. None of them may be one that the product needs."""
    import run

    here = set(run.first_line())
    c = config(True)
    b = [f'{n} is missing in the first line' for n in c['machines'] if n not in here]
    return b, f"{len(here)} machines, {len(c['machines'])} of them for this product"


def edit(step, name='line', **w):
    L = line.table(name)
    next(r for r in L if r['step'] == step).update(w)
    return dict(rows=L)


class Hasty(line.Line):
    """Does not wait until N18 has come to the place."""

    def tick(s):
        for r in s.T:
            q = s.st.get(r['step'])
            if q and r['at'] and q['state'] == 'send' and r['machine'] == 'N08':
                s.P.m['N18'].at_wait = r['step']
        super().tick()


class Hot(line.Line):
    """Goes on in the heat."""

    air = property(lambda s: None, lambda s, v: None)


class Loose(line.Line):
    """Counts a job as finished when it has started."""

    def tick(s):
        super().tick()
        for r in s.T if s.unit else ():
            q = s.st[r['step']]
            if q['state'] == 'run':
                q['n'] = -1


# copies of list and sender with one mistake each. product() has to notice every one. With N18 a wrong "needs" alone does no harm for N08 and N09, because it comes to their place only after the step before: so "at" is taken away too
FAULTY = {
    'parts before paste': edit('place', needs='port'),
    'oven before parts': edit('solder', needs='print'),
    'screws before the test': edit('screws', needs='inserts'),
    'one lead too few': edit('wire', times='4'),
    'study list instead of the product': edit('place', job='nominal'),
    'a list for N18 although nobody brings the board': edit('solder', job='nominal'),
    'does not wait for the end': dict(sender=Loose),
    'goes on in the heat': lambda: warm(Hot)[0],
    'loader: parts before paste': edit('place', 'line_loader', needs='port', at=''),
    'loader: oven before parts': edit('solder', 'line_loader', needs='print', at=''),
    'loader: another list': edit('place', 'line_loader', job='nominal'),
    'loader: does not wait for N18': dict(rows=line.table('line_loader'), sender=Hasty),
}
CASES = dict(
    good=good,
    loader=loader,
    verdict=verdict,
    loader_verdict=lambda: verdict('line_loader'),
    dropped=dropped,
    warm=warm,
    restart=restart,
    asleep=asleep,
    rail=rail,
    first=first,
)


def case(n):
    if n in FAULTY and callable(FAULTY[n]):
        b = FAULTY[n]()
        return n, [] if b else ['not noticed'], f'noticed: {b[:1]}'
    if n in FAULTY:
        r = product(**FAULTY[n])
        return n, [] if r.bad else ['not noticed'], f'noticed: {r.bad[0] if r.bad else ""}'
    return n, *CASES[n]()


def main():
    names = [n for a in sys.argv[1:] for n in (FAULTY if a == 'faulty' else [a])] or [*CASES, *FAULTY]
    wrong = 0
    with F.ProcessPoolExecutor(3) as ex:
        for n, bad, got in ex.map(case, names):
            wrong += bool(bad)
            print(f"{'wrong ' if bad else 'ok    '}{n:34s}", got, *bad[:4], sep='  ')
    print(f'line: {len(names)} cases, wrong {wrong}')
    return wrong


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(1 if main() else 0)
