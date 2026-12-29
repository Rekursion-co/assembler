"""Does this computer keep time? The drives let go when nothing has come to them for 100 ms, and then all machines on that cable stop. So it is measured before the first job.

python run.py --pace            60 minutes with all drives, modules, cameras and the page of the line. No motor gets power. Writes pace.json
python run.py Motors --pace     the same for one of the cells, writes pace_Motors.json
python pace.py --test           plants faults, each has to be noticed

Without a passed measurement of this computer the program of the line does not start, and a gap over the limit at work takes the pass away again (finding F190, START.md section 2).
"""

import json, pathlib, platform, shutil, subprocess, sys, tempfile, threading, time, urllib.request
import bus, ethercat

HERE = pathlib.Path(__file__).parent
LIMIT = (
    ethercat.LET_GO / 2
)  # s. Two gaps of this length one after the other are as long for the drives as one of 100 ms
AIM = 0.008  # s, up to here nobody notices anything
MINUTES = 60
COPY = 200  # MB, the file that is copied all the time meanwhile
AT_WORK = 'at work'


def file(name='', folder=HERE):
    return folder / (f'pace_{name}.json' if name else 'pace.json')


def computer():
    """A new computer, a new kernel or another Python has to be measured again."""
    return dict(computer=platform.node(), system=platform.release(), python=platform.python_version())


class Watch:
    """Looks at every round of the drives, also while they have no power."""

    def __init__(s, chain):
        s.rounds, s.longest, s.over, s.near, s.was = 0, 0.0, 0, 0, {}
        for i, x in enumerate(getattr(chain, 'lines', [chain])):
            x.cycle = s.wrap(i, x.cycle)

    def wrap(s, i, cycle):
        def one(now):
            s.add(i, now)
            return cycle(now)

        return one

    def add(s, i, now):
        gap = now - s.was.get(i, now)
        s.was[i] = now
        s.rounds += i == 0
        s.longest = max(s.longest, gap)
        s.over += gap >= LIMIT
        s.near += gap >= AIM

    def end(s, now):
        """The last gap has no round behind it."""
        for i in list(s.was):
            s.add(i, now)


def wrong(r):
    """'' or why these numbers are no pass."""
    if r.get('power'):
        return 'a motor had power meanwhile: somebody has to look why, before anything else'
    if r['minutes'] < MINUTES - 0.1:
        return f"it was measured for {r['minutes']:.0f} minutes and not for {MINUTES}"
    if r['longest_ms'] >= 1000 * LIMIT:
        return f"the longest gap was {r['longest_ms']:.0f} ms, and the limit is {1000 * LIMIT:.0f} ms"
    if r['rounds'] < 0.9 * r['minutes'] * 60 / bus.CYCLE:
        return f"only {r['rounds']} rounds came to the drives in {r['minutes']:.0f} minutes"
    return ''


def left(name='', folder=HERE, here=None):
    """'' or why this computer has to be measured before it may work."""
    f = file(name, folder)
    how = f"python run.py {name + ' ' if name else ''}--pace"
    if not f.exists():
        return f'nobody has measured whether this computer keeps time: {how}'
    r = json.loads(f.read_text(encoding='utf-8'))
    if any(r.get(k) != v for k, v in (here or computer()).items()):
        return f'the computer, its system or its Python is another one than on the day of the measurement: {how}'
    if why := r.get(AT_WORK) or wrong(r):
        return f'the computer does not keep time, {why}. Find the reason, START.md section 2, then {how}'
    return ''


def broke(gap, name='', folder=HERE):
    """A gap at work. What runs goes on, but the next start asks for a new measurement."""
    f = file(name, folder)
    if gap < LIMIT or not f.exists():
        return False
    r = json.loads(f.read_text(encoding='utf-8'))
    if AT_WORK not in r:
        r[AT_WORK] = f'a gap of {1000 * gap:.0f} ms at work on {time.strftime("%Y-%m-%d %H:%M")}'
        f.write_text(json.dumps(r, indent=1), encoding='utf-8')
    return True


def load(over, page, megabytes=COPY):
    """What else keeps the computer busy meanwhile: a big file is copied again and again, and somebody looks at the page."""
    with tempfile.TemporaryDirectory(prefix='pace-') as d:
        a, b = pathlib.Path(d) / 'a', pathlib.Path(d) / 'b'
        with open(a, 'wb') as f:
            for _ in range(megabytes):
                f.write(bytes(1 << 20))

        def copies():
            while not over():
                shutil.copyfile(a, b)

        T = threading.Thread(target=copies, daemon=True)
        T.start()
        while not over():
            try:
                urllib.request.urlopen(page + '/state', timeout=5).read()
            except OSError:
                pass  # the page is tested elsewhere
            time.sleep(0.5)
        T.join(60)


def measure(F, name='', minutes=MINUTES, folder=HERE, megabytes=COPY):
    """F: the factories that one program runs together. Returns what was measured, with 'wrong' when it is no pass."""
    W, t0, power = [Watch(f.bus.chain) for f in F], time.monotonic(), []
    for f, w in zip(F, W):
        f.gap = lambda w=w: w.longest  # the bus itself does not count while the drives are without power
        f.bus.safe_in = lambda: False  # as after an emergency stop: no drive gets an order to switch on
        f.page.note = 'IT IS MEASURED WHETHER THE COMPUTER KEEPS TIME. No motor gets power, and no job starts'
    gone = lambda: time.monotonic() - t0

    def over():
        for f in F:
            power.extend(k for k in f.bus.chain.d if k not in power and f.bus.chain.enabled(k))
        return gone() > 60 * minutes or bool(power)

    T = threading.Thread(target=load, args=(over, f'http://127.0.0.1:{F[0].port}', megabytes), daemon=True)
    T.start()
    F[0].run(until=over, others=F[1:])
    end = gone()
    T.join(60)
    r = result(W, end / 60, power)
    file(name, folder).write_text(json.dumps(r, indent=1), encoding='utf-8')
    return r


def result(W, minutes, power=()):
    r = computer() | dict(
        date=time.strftime('%Y-%m-%d %H:%M'),
        minutes=round(minutes, 1),
        rounds=min(w.rounds for w in W),
        longest_ms=round(1000 * max(w.longest for w in W), 1),
        over_limit=sum(w.over for w in W),
        over_aim=sum(w.near for w in W),
        power=list(power),
    )
    return r | dict(wrong=wrong(r))


def say(r):
    print(
        f"{r['minutes']:.0f} minutes, {r['rounds']} rounds, longest gap {r['longest_ms']:g} ms, {r['over_aim']} gaps from {1000 * AIM:.0f} ms on, {r['over_limit']} from {1000 * LIMIT:.0f} ms on"
    )
    print('NOT PASSED: ' + r['wrong'] if r['wrong'] else 'PASSED. ' + ('It is better below 8 ms: look at START.md, section 2' if r['longest_ms'] >= 1000 * AIM else 'Nobody will notice such gaps'))  # fmt: skip
    return 1 if r['wrong'] else 0


class Sleeper:
    """How busy the computer is itself, for tests that run on any computer: a program of its own that only sleeps for 4 ms, again and again, and says when it woke up late."""

    CODE = """import time
t = begin = time.monotonic()
while t < begin + 1800:
    time.sleep(0.004)
    n = time.monotonic()
    n - t > 0.008 and print(n, n - t, flush=True)
    t = n"""

    def __init__(s):
        s.L = [(0.0, 0.004)]
        s.p = subprocess.Popen([sys.executable, '-B', '-c', s.CODE], stdout=subprocess.PIPE, text=True)
        threading.Thread(target=lambda: s.L.extend(tuple(map(float, r.split())) for r in s.p.stdout), daemon=True).start()  # fmt: skip

    def worst(s, since=0.0):
        """Its longest gap from this moment on, in s."""
        return max(gap for t, gap in list(s.L) if t >= since or not t)

    def close(s):
        s.p.kill()
        s.p.wait()
        return s.worst()


def own(gap, load):
    """'' or that a gap is too long for this load. A program that only sleeps shows what the computer does to every program, so what goes far beyond that comes from ours."""
    if gap < LIMIT or gap <= 0.02 + 2 * load:
        return ''
    return f'the longest gap was {1000 * gap:.0f} ms, and a program that only sleeps had {1000 * load:.0f} ms at most: that comes from our own program'


class Line:
    """A made-up line of drives for the test."""

    d = ('U1',)

    def __init__(s):
        s.on = False

    def cycle(s, now):
        pass

    def enabled(s, k):
        return s.on


def test():
    miss, n = [], 0

    def play(minutes=MINUTES, gaps=(), every=bus.CYCLE):
        """A measurement without waiting for it. gaps: (minute, s)."""
        x = Line()
        w, t, G = Watch(x), 0.0, sorted(gaps)
        while t < 60 * minutes:
            x.cycle(t)
            t += G.pop(0)[1] if G and t >= 60 * G[0][0] else every
        w.end(t)
        return result([w], minutes)

    def case(name, got, want):
        nonlocal n
        n += 1
        if (want not in got) if want else got:
            miss.append(f'{name}: {got or "not noticed"}')

    good = play(gaps=[(5, 0.02), (30, 0.049)])
    case('120 ms on a computer that is as busy', own(0.12, 0.08), '')
    case('120 ms on a computer with nothing to do', own(0.12, 0.01), 'our own program')
    case('short gaps', good['wrong'], '')
    case('one gap of 51 ms in an hour', play(gaps=[(59, 0.051)])['wrong'], 'the longest gap')
    case('the program stands still at the end', play(gaps=[(59.99, 1.0)])['wrong'], 'the longest gap')
    case('only two minutes', play(2)['wrong'], 'and not for')
    case('every second round is missing', play(every=2 * bus.CYCLE)['wrong'], 'rounds came')
    case('a motor gets power', wrong(good | dict(power=['U1'])), 'had power')
    d = pathlib.Path(tempfile.mkdtemp(prefix='pace-'))
    case('never measured', left('', d), 'nobody has measured')
    file('', d).write_text(json.dumps(good), encoding='utf-8')
    case('measured and passed', left('', d), '')
    case('the line was measured and not the cell', left('Motors', d), 'nobody has measured')
    case('another kernel', left('', d, computer() | dict(system='another one')), 'another one')
    broke(0.03, '', d)
    case('a short gap at work', left('', d), '')
    broke(0.12, '', d)
    case('a long gap at work', left('', d), 'at work')
    bad = play(gaps=[(1, 0.2)])
    file('', d).write_text(json.dumps(bad), encoding='utf-8')
    case('measured and not passed', left('', d), 'the longest gap')
    # the real program with a simulated cell: does it hold every motor without power, and does it see a program that stands still?
    import simwire

    for name, hang, want in (('a cell in real time', 0.0, ''), ('it stands still for 0.3 s', 0.3, 'the longest gap')):
        z = Sleeper()
        r = simwire.paced('Gauge', d, 0.1, hang)
        busy = z.close()
        print(f"   {name}: longest gap {r['longest_ms']:.0f} ms, a program that only sleeps had {1000 * busy:.0f} ms")
        why = wrong(r | dict(minutes=float(MINUTES), rounds=10**9)) if hang else own(r['longest_ms'] / 1000, busy)
        case(name, why, want)
        case(name + ', no motor gets power', ', '.join(r['power']), '')
        case(name + ', the rounds are counted', '' if r['rounds'] > 300 else f"{r['rounds']} rounds in 6 s", '')
    print(*miss, sep='\n') if miss else None
    print(f'pace.py: {n} cases, {len(miss)} wrong')
    return 1 if miss else 0


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else print(__doc__))
