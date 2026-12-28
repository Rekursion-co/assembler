"""The second way to the drives: a cable from the last drive back to a second network port of the computer. With it one open cable, or one drive without supply, cuts nobody else off.
The library sends its data in at both ends and hides the break. So this file asks each drive now and then whether it sees its neighbours, and names the place. What has begun goes on. Before new work starts, somebody closes the ring or says that the line may go on without the second way until the next day.
python ring.py                  the test on the real line: a person pulls cables on purpose, and the program has to say which. Writes ring.json
python ring.py --test           the same on a simulated line with 44 drives, and planted mistakes
Two registers of the bus are read, they are the same in every drive: 0110h says whether IN and OUT have a partner, 0310h counts how often each of them lost it.
"""

import csv, json, pathlib, sys, time, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))

SEES, LOST = 0x0110, 0x0310
EVERY = 25  # rounds between two questions while all is well: 44 drives take 4.4 s
STAYS = 12 * 3600.0  # s for which a person may go on without the second way. After that somebody is asked again
CALM = 2.0  # s without a change before the place counts: while a plug is pulled the contacts bounce
FILE = H / 'ring.json'


def sight(card):
    """Does this network card see something at the other end? Linux says so in a file."""
    try:
        return pathlib.Path(f'/sys/class/net/{card}/carrier').read_text().strip() == '1'
    except OSError:  # switched off, or not there
        return False


def labels(names, first=None):
    """Number of each cable as it stands on both of its ends: place of the cable -> number. From the wire list of the first line."""
    f = first or H.parent / 'FirstLine/Electrical/connections.csv'
    try:
        R = [r for r in csv.DictReader(open(f, encoding='utf-8-sig')) if r['use'] == 'EtherCAT from drive to drive']
    except OSError:
        return {}
    to = {r['to_device']: r['wire'] for r in R}
    out = {i: to[n] for i, n in enumerate(names) if n in to}
    back = next((r['wire'] for r in R if r['to_device'].endswith('PC1')), None)
    return out | ({len(names): back} if back and names and any(r['from_device'] == names[-1] and r['to_device'].endswith('PC1') for r in R) else {})  # fmt: skip


class Ring:
    """names: the drives in the order of the cable. read(i, register, bytes): of drive i, None when it does not answer. plugs(): what the two ports of the computer see."""

    def __init__(s, names, read, plugs, label=None, ports=('LAN2', 'LAN1')):
        s.names, s.read, s.plugs, s.label, s.at_pc = list(names), read, plugs, label or {}, ports
        s.short = C.Counter()  # (cable, its end) -> connection lost and back between two questions
        s.new()

    def new(s):
        """The line was set up anew: all is asked once more."""
        n = len(s.names)
        s.port = [[True, True] for _ in range(n)]
        s.deaf = set()
        s.count = [None] * n
        s.at, s.quick, s.n = 0, n, 0
        s.todo = n  # drives that nobody has asked yet
        s.ends = (True, True)

    def look(s, odd=False):
        """Once in each round. odd: this round was not as usual, so all drives are asked quickly."""
        if odd:
            s.quick = len(s.names)
        s.n += 1
        if s.n % 10 == 0 or odd:
            s.ends = s.plugs()
        if not s.quick and s.n % EVERY:
            return
        near = sorted({i for k in s.open() for i in (k - 1, k) if 0 <= i < len(s.names)} | s.deaf)
        if near and not s.quick and s.n % (2 * EVERY):
            # every second question goes to the drives beside the open place: is it shut again?
            i = near[s.n // (2 * EVERY) % len(near)]
        else:
            s.quick = max(0, s.quick - 1)
            i, s.at = s.at, (s.at + 1) % len(s.names)
            s.todo = max(0, s.todo - 1)
        b = s.read(i, SEES, 2)
        c = s.read(i, LOST, 2) if b is not None else None
        if c is None:
            s.deaf.add(i)
            s.count[i] = None
            s.quick = s.quick or 2  # its neighbours
            return
        w = int.from_bytes(b, 'little')
        old, now = s.port[i], [w & 0x0300 == 0x0200, w & 0x0C00 == 0x0800]
        if now != old or i in s.deaf:
            s.quick = max(s.quick, len(s.names) - 1)
        for p in (0, 1):
            more = c[p] - s.count[i][p] if s.count[i] else 0
            if more > 0 and now[p] and old[p] and i not in s.deaf:
                s.short[i + p, p] += more
        s.port[i], s.count[i] = now, list(c)
        s.deaf.discard(i)

    def open(s):
        """The cables without a connection. Cable k comes before drive k, the last one leads back to the computer."""
        n = len(s.names)
        out = {k for k, ok in ((0, s.ends[0]), (n, s.ends[1])) if not ok}
        for i in set(range(n)) - s.deaf:
            out |= {i + p for p in (0, 1) if not s.port[i][p]}
        return out

    def cable(s, k):
        n = len(s.names)
        a = f'{s.names[k - 1]} OUT' if k else f'port {s.at_pc[0]} of the computer'
        b = f'{s.names[k]} IN' if k < n else f'port {s.at_pc[1]} of the computer'
        return f'cable {s.label.get(k)}, ' * (k in s.label) + f'from {a} to {b}'

    def groups(s):
        """Runs of neighbours that do not answer: [(first, last)]."""
        out = []
        for i in sorted(s.deaf):
            if out and out[-1][1] == i - 1:
                out[-1] = out[-1][0], i
            else:
                out.append((i, i))
        return out

    def silent(s, a, b):
        """Why the drives a to b do not answer, for the machines that hang on them."""
        if a == b:
            return f'{s.names[a]} does not answer: it has no supply, or its network plugs are out. All other drives are reached from both sides'
        return f'{s.names[a]} to {s.names[b]} do not answer. Either they have no supply, or two cables are open: {s.cable(a)}, and {s.cable(b + 1)}'

    def says(s):
        """'' while all is well, otherwise where the line is open."""
        L = [s.silent(a, b) for a, b in s.groups()]
        near = {k for a, b in s.groups() for k in (a, b + 1)}
        L += [f'No connection: {s.cable(k)}' for k in sorted(s.open() - near)]
        return '. '.join(L)

    def loose(s):
        """Cables that lost their connection for a moment and look sound again."""
        n = C.Counter()
        for (k, p), v in list(s.short.items()):
            n[k] = max(n[k], v)
        return '. '.join(f'{s.cable(k)[0].upper()}{s.cable(k)[1:]}: lost its connection {v} times for a moment. Push both plugs home or change it' for k, v in sorted(n.items()) if v > 1)  # fmt: skip

    def one_sided(s):
        """A frame that has to come back through this cable will not come."""
        return not all(s.ends) or 0 in s.open() or len(s.names) in s.open()


class Gate:
    """What the program does with it: work that has begun goes on, new work waits until the ring is shut again or a person has said that the line may go on without it."""

    def __init__(s, chain, journal, clock=time.time, untested=''):
        """untested: what proof() says."""
        s.untested = untested
        s.chain, s.ring, s.j, s.clock = chain, chain.master.ring, journal, clock
        s.seen, s.t, s.place = '', -9.0, ''
        old = journal.mem.get('drives', {})
        s.until, s.where = old.get('until', 0.0), old.get('place', '')

    def _asleep(s):
        """In a stop the drives have no supply, and just after it the line is set up anew: then nobody can say anything about cables."""
        c = s.chain
        return not c.power or c.back or c.young or not c.rounds

    def tick(s):
        if s._asleep():
            s.seen, s.t = '', s.chain.now
            return
        now = s.ring.says()
        if now != s.seen:
            s.seen, s.t = now, s.chain.now
        if s.seen == s.place or s.chain.now - s.t < CALM or s.ring.todo:
            return
        s.place = s.seen
        if s.place != s.where:  # another place, or shut again: the leave was for the old one
            s.until, s.where = 0.0, s.place
        s.j.put(machine='drives', place=s.place, until=s.until)
        print(f'{time.strftime("%Y-%m-%d %H:%M:%S")} ' + (f'second way to the drives open. {s.place}' if s.place else 'second way to the drives shut again'), flush=True)  # fmt: skip

    def blocked(s):
        """'' or why no new work begins."""
        if s._asleep() or not s.place or s.clock() < s.until:
            return ''
        return f'one of the two ways to the drives is open. {s.place}. Repair it first, or press "Go on without the second way"'

    def accept(s):
        """A person has read where it is open and takes the risk for some hours: if a second cable opens now, the machines behind it stop."""
        if not s.place:
            return 'both ways to the drives are there'
        s.until, s.where = s.clock() + STAYS, s.place
        s.j.put(machine='drives', place=s.place, until=s.until)
        return ''

    def view(s):
        left = max(0.0, s.until - s.clock()) / 3600
        if s.place:
            text = f'One of the two ways to the drives is open. {s.place}. What runs goes on. ' + (f'New work may begin for {left:.1f} h more' if left else 'New work waits')  # fmt: skip
        else:
            text = s.ring.loose() or s.untested
        return dict(text=text, ask=bool(s.place) and not left)


def supplies(names):
    """Supply of motors -> (machines on it, drives that go dark with it), from the list of the first line. Our own drive D4 has a second supply for its electronics and passes the data on."""
    out = C.defaultdict(lambda: (set(), set(), set()))
    for r in csv.DictReader(open(H.parent / 'FirstLine/Electrical/drives.csv', encoding='utf-8-sig')):
        m, all_, dark = out[r['breaker']]
        u = r['drive'].partition('.')[0]
        m.add(r['machine'])
        all_.add(u)
        if r['board'] != 'D4':
            dark.add(u)
    return {k: (m, dark) for k, (m, all_, dark) in sorted(out.items()) if all_ <= set(names)}


NAMED, BACK = (
    10.0,
    60.0,
)  # s in which the program has to name the place, and in which drives that were cut off have to be back
MOST = 0.1  # s without data after which a drive lets go


class Trial:
    """The test with a person. The motors stay off. ask(text) gives what the person types. turn(sec) lets the time pass while the exchange goes on."""

    def __init__(s, chain, ask, turn, say=print):
        s.chain, s.m, s.ring, s.ask, s.turn, s.say = chain, chain.master, chain.master.ring, ask, turn, say
        s.names, s.bad, s.rows = s.ring.names, [], []
        s.last, s.worst = [s.chain.now] * len(s.names), [0.0] * len(s.names)
        plain = s.m.exchange

        def exchange(B):
            R, w = plain(B)
            for i, r in enumerate(R):
                if r is not None:
                    s.worst[i] = max(s.worst[i], s.chain.now - s.last[i])
                    s.last[i] = s.chain.now
            return R, w

        s.m.exchange = exchange

    def until(s, ok, sec):
        """Waits until this is so. Gives the s, or None."""
        t = 0.0
        while t < sec:
            if ok():
                return t
            s.turn(0.1)
            t += 0.1
        return None

    def whole(s, sec=NAMED):
        return s.until(lambda: not s.ring.todo and not s.ring.says() and not s.m.lost, sec) is not None

    def step(s, what, please, find, away=(), check=None):
        """One fault. find: (open cables, silent drives) that the program has to name. away: drives that may lose the data. check(found): '' or what the person says against it."""
        s.worst = [0.0] * len(s.names)
        s.last = [s.chain.now] * len(s.names)
        s.ask(please)
        got = lambda: (s.ring.open(), {s.names[i] for i in s.ring.deaf})
        t = s.until(lambda: got() == find if find else any(got()), NAMED)
        s.turn(1.0)
        found = got()
        text = s.ring.says()
        s.say(f'   the program says: {text or "all is well"}')
        why = '' if t is not None and (not find or found == find) else f'not named within {NAMED:.0f} s' if t is None else 'another place is named'  # fmt: skip
        why = why or (check(found) if check else '')
        s.turn(0.5)
        away = away or found[1]
        long_ = max((s.chain.now - s.last[i] if s.chain.now - s.last[i] > 0.5 else s.worst[i] for i, n in enumerate(s.names) if n not in away), default=0.0)  # fmt: skip
        if long_ >= MOST:
            why = why or f'drives that should go on were without data for {1000 * long_:.0f} ms'
        s.rows.append(dict(what=what, says=text, named_s=t, silence_ms=round(1000 * long_, 1), good=not why))
        if why:
            s.bad.append(f'{what}: {why}')
        s.ask('Put everything back as it was, then press Enter')
        if not s.whole(BACK if away else NAMED):
            s.bad.append(
                f'{what}: after the repair the program still says: {s.ring.says() or "drives have not come back"}'
            )

    def number(s, typed, found):
        """Does the number that the person reads on the cable belong to the place that was named?"""
        k = next(iter(found[0]), None) if len(found[0]) == 1 else None
        if k is None:
            return 'the program does not name one cable'
        return (
            ''
            if str(s.ring.label.get(k, '')) == typed.strip()
            else f'the cable carries the number {typed}, the program names {s.ring.label.get(k)}'
        )

    def run(s, blind=3):
        n = len(s.names)
        if not s.whole():
            return [f'before the test: {s.ring.says() or "not all drives answer"}']
        s.step('return cable', f'Pull {s.ring.cable(n)} at the computer, then press Enter', ({n}, set()))
        s.step('first cable', f'Pull {s.ring.cable(0)} at the computer, then press Enter', ({0}, set()))
        for i in range(blind):
            s.step(f'any cable {i + 1}', 'Pull one network plug at a drive, each time another one. Do not say which. Press Enter', None, check=lambda f: s.number(s.ask('Which number stands on this cable?'), f))  # fmt: skip
        B = supplies(s.names)
        for b in (min(B, key=lambda b: (len(B[b][1]) < 2, len(B[b][1]))),) if B else ():
            want = beside(s.names, B[b][1])
            s.step(
                f'supply {b}', f'Open the breaker {b}: {", ".join(sorted(B[b][1]))} go dark. Press Enter', want, want[1]
            )
        a, b = n // 3, n // 3 + 3
        s.step('two cables', f'Pull two: {s.ring.cable(a)}, and {s.ring.cable(b)}. Press Enter', beside(s.names, set(s.names[a:b])), set(s.names[a:b]))  # fmt: skip
        return s.bad


def beside(names, dark):
    """What the program finds when these drives do not answer: the cables that their neighbours see open, and all drives that nobody reaches."""
    import simring

    w = simring.Wire(len(names), True)
    w.dead = {i for i, n in enumerate(names) if n in dark}
    there = set(w.exchange([60], 1.0)[0])
    out = {i + p for i in there for p in (0, 1) if not w.ports(i)[p]}
    out |= {k for k, on in zip((0, len(names)), w.plugs()) if not on}  # and what the computer sees at its own ports
    return out, {n for i, n in enumerate(names) if i not in there}


def proof(names):
    """'' or why the test with a person has to be done (again)."""
    try:
        r = json.loads(FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return 'nobody has tested the second way to the drives yet: python ring.py'
    if not r.get('good'):
        return 'the test of the second way to the drives has not passed: python ring.py'
    if r['names'] != list(names):
        return 'other drives are on the cable since the second way was tested: python ring.py'
    return ''


class Sim:
    """A simulated line in calculated time, with a person who does what the test asks. slips: what goes wrong."""

    def __init__(s, n=44, names=None, slips=(), short=True, back=True):
        import random, ethercat, run, simhw, simring, standin, types

        s.names = names or [n_ for _, n_, *_ in run.cable_list(run.first_site())][:n]
        s.t, s.slips = 0.0, slips
        s.old = standin.time, ethercat.time, ethercat.threading
        standin.time = ethercat.time = types.SimpleNamespace(monotonic=lambda: s.t, sleep=lambda dt: None)
        ethercat.threading = types.SimpleNamespace(Thread=lambda target, args=(), daemon=True: types.SimpleNamespace(start=lambda: target(*args), is_alive=lambda: False, join=lambda *a: None))  # fmt: skip
        s.keep = ethercat.SHORT
        if not short:
            ethercat.SHORT = 2000
        s.wire = simring.Wire(len(s.names), back)
        listed = [r for r in ethercat.listed() if r.partition('.')[0] in s.names]
        s.units = ethercat.layout(listed)
        s.used = 0.0  # s of the round that the exchange has taken

        def spent(sec):
            s.used += sec

        no = ethercat.numbers()
        world = types.SimpleNamespace(power=True, dr={})
        standin.install(world, s.units, number=no, make=ethercat.makes(), wire=s.wire, spent=spent)
        s.world = world
        s.start = lambda: ethercat.Soem('eth1', s.units, ethercat.listed(), True, False, no, ethercat.makes(), 'eth0' if back else None)  # fmt: skip
        s.listed, s.ethercat, s.standin = listed, ethercat, standin
        s.slow, s.took = 0.0, []

    def __enter__(s):
        return s

    def __exit__(s, *a):
        s.standin.time, s.ethercat.time, s.ethercat.threading = s.old
        s.ethercat.SHORT = s.keep

    def open(s):
        global sight
        sight = lambda card: s.wire.plugs()[card == 'eth0']
        s.m = s.start()
        if s.m.ring:
            s.m.ring.plugs = s.wire.plugs
        s.chain = s.ethercat.Chain(s.m, [], s.listed)
        return s.chain

    def turn(s, sec):
        end = s.t + sec
        while s.t < end:
            s.used = 0.0
            s.chain.cycle(s.t)
            s.slow = max(s.slow, s.used)
            s.took.append(s.used)
            s.t += max(s.ethercat.CYCLE, s.used)

    def person(s):
        """Does what the test asks for. Gives the answer."""
        rng = __import__('random').Random(3)
        w, r, n = s.wire, s.m.ring, len(s.names)

        def ask(text):
            if text.startswith('Put everything back'):
                if 'forgets' not in s.slips:
                    w.cut, w.dead = set(), set()
            elif text.startswith('Which number'):
                return '999' if 'misreads' in s.slips else str(r.label.get(s.pulled, ''))
            elif text.startswith('Pull one'):
                s.pulled = rng.randrange(1, n)
                w.cut = {s.pulled}
            elif text.startswith('Open the breaker'):
                dark = supplies(s.names)[text.split()[3].rstrip(':')][1]
                w.dead = {i for i, u in enumerate(s.names) if u in dark}
            else:
                w.cut = {k for k in range(n + 1) if r.cable(k) in text}
                if 'wrong cable' in s.slips:
                    w.cut = {min(w.cut) + 1}
            if 'second break' in s.slips and w.cut:
                w.cut |= {5}
            w.look()
            return ''

        return ask


def each_break(x, bad):
    """Every cable and every drive once: who loses the data, what is said, how soon, and is all well again after it?"""
    n, late, slow, most = len(x.names), 0.0, 0.0, 0.0
    faults = [({k}, set()) for k in range(n + 1)] + [(set(), {i}) for i in range(n)]
    faults += [({a, b}, set()) for a in range(0, n, 5) for b in range(a + 1, n + 1, 7)]
    r = x.m.ring
    for cut, dead in faults:
        what = 'cables ' + ' '.join(map(str, cut)) if cut else f'supply of {x.names[min(dead)]}'
        x.wire.cut, x.wire.dead = set(cut), set(dead)
        x.wire.look()
        there = set(x.wire.exchange([60], 1.0)[0])
        away = {x.names[i] for i in range(n) if i not in there}
        want = beside(x.names, away) if away else (cut, set())
        t0 = x.t
        while x.t < t0 + 8 and (r.open(), {x.names[i] for i in r.deaf}) != want:
            x.turn(0.02)
        late = max(late, x.t - t0)
        x.turn(0.3)
        x.took = []
        x.turn(0.3)
        slow, most = max(slow, sorted(x.took)[len(x.took) // 2]), max(most, *x.took)
        if (r.open(), {x.names[i] for i in r.deaf}) != want:
            bad.append(f'{what}: named {sorted(r.open())} {sorted(r.deaf)}, that is wrong')
        if {x.names[i] for i in x.m.lost} != away:
            bad.append(f'{what}: other drives have lost the data than the cable lets through')
        if len(cut) == 1 and r.cable(min(cut)) not in r.says() or dead and x.names[min(dead)] not in r.says():
            bad.append(f'{what}: the text does not name it: {r.says()}')
        x.wire.cut, x.wire.dead = set(), set()
        x.wire.look()
        t0 = x.t
        while x.t < t0 + 20 and (r.says() or x.m.lost):
            x.turn(0.1)
        if r.says() or x.m.lost:
            bad.append(f'{what}: does not come back: {r.says()}')
            break
    return len(faults), late, slow, most


def gates(x, bad):
    """New work waits, begun work goes on, and the leave of a person ends with the place or after its hours."""
    import types

    import runtime as R

    j, day = R.Journal(None), [1e6]
    g = Gate(x.chain, j, lambda: day[0])

    def pull(*cut):
        x.wire.cut = set(cut)
        x.wire.look()
        for _ in range(80):
            x.turn(0.1)
            g.tick()

    ok = lambda what, yes: yes or bad.append('gate: ' + what)
    pull()
    ok('new work is refused while all is well', not g.blocked())
    pull(20)
    ok('new work begins although a cable is open', x.m.ring.cable(20) in g.blocked())
    ok('the page does not ask', g.view()['ask'])
    ok('a person may not go on', g.accept() == '' and not g.blocked() and not g.view()['ask'])
    h = Gate(x.chain, j, lambda: day[0])
    for _ in range(40):
        x.turn(0.1)
        h.tick()
    ok('a restart forgets that a person has said go on', not h.blocked())
    day[0] += STAYS + 1
    ok('the leave does not end', g.blocked())
    g.accept()
    pull(30)
    ok('the leave holds for another cable too', x.m.ring.cable(30) in g.blocked())
    x.chain.supply(False)
    g.tick()
    ok('in a stop the cables are blamed', not g.blocked())
    x.chain.supply(True)
    pull()
    x.turn(3.0)
    ok('shut again, and new work still waits', not g.blocked() and not g.view()['text'])
    ok('it is not in the records', len([r for r in j.lines if r['machine'] == 'drives']) >= 5)
    import line, screen

    plant = types.SimpleNamespace(m={}, j=j, bus=types.SimpleNamespace(safety=lambda: True), pairs=())
    l = line.Line(plant, None, [dict(step='1', machine='', job='', needs='', before='by hand', after='', times='1', clear='', check='', at='')])  # fmt: skip
    p = screen.Screen(plant, l)
    l.gate = p.gate = g
    ok('a product does not begin', l.begin('A-1') == '')
    pull(12)
    l.tick()
    ok('the product that has begun does not go on', l.ok('1') == '' and l.st['1']['state'] == 'done')
    ok('a second product begins', 'cable' in l.begin('A-2'))
    p.n = 0
    p.tick()
    ok('the page does not say it', b'one way' not in p.text and x.m.ring.names[12].encode() in p.text)
    ok('the button does nothing', p.order(dict(machine='drives', action='one way')) == '')
    p.tick()
    ok('the second product does not begin after the button', l.begin('A-2') == '')
    pull()


def test():
    t, bad = time.time(), []
    with Sim() as x:
        x.open()
        trial = Trial(x.chain, x.person(), x.turn, lambda t: None)
        bad += [f'the test with a person: {b}' for b in trial.run()]
        many = len(trial.rows)
        silence = max(r['silence_ms'] for r in trial.rows)
        n, late, slow, most = each_break(x, bad)
        gates(x, bad)
        if slow > x.ethercat.CYCLE or most > MOST / 10:
            bad.append(f'with a break a round takes {1000 * slow:.1f} ms, the longest one {1000 * most:.1f} ms')
        x.wire.lost[7][1] += 1  # a plug that shakes, back before anybody looks
        x.turn(6.0)
        x.wire.lost[7][1] += 1
        x.turn(6.0)
        if x.m.ring.cable(8) not in x.m.ring.loose().replace('Cable', 'cable'):
            bad.append(f'a loose plug is not named: {x.m.ring.loose()}')
    planted = 0

    def seen(what, yes):
        nonlocal planted
        planted += 1
        yes or bad.append(f'planted, not noticed: {what}')

    # the line is built or started wrong
    with Sim() as x:
        x.wire.cut = {17}
        x.wire.look()
        x.open()
        x.turn(1.0)
        seen('a cable is open at the start', x.m.ring.open() == {17} and not x.m.lost)
    with Sim() as x:
        x.wire.cut = {len(x.names)}
        x.wire.look()
        x.open()
        x.turn(1.0)
        seen('nobody has put the second cable in', x.m.ring.open() == {len(x.names)})
    for what, change, words in (
        ('the two cables interchanged at the computer', lambda w: setattr(w, 'crossed', True), 'interchanged at the computer'),  # fmt: skip
        ('IN and OUT interchanged at a drive', lambda w: w.turned.add(9), 'drives answer'),
        ('two cables open at the start', lambda w: w.cut.update((5, 9)), 'No answer from'),
        ('a drive without supply at the start', lambda w: w.dead.add(3), 'No answer from'),
    ):
        with Sim() as x:
            change(x.wire)
            x.wire.look()
            global sight
            try:
                sight = lambda card: x.wire.plugs()[card == 'eth0']
                x.start()
                seen(what, False)
            except RuntimeError as e:
                seen(f'{what}: {e}', words in str(e))
    with Sim(back=False) as x:
        x.open()
        x.wire.cut = {20}
        x.wire.look()
        x.turn(1.0)
        seen('one cable only: what lies behind the break is lost', len(x.m.lost) == len(x.names) - 20 and x.m.ring is None)  # fmt: skip
    # the person or the program makes a mistake in the test on the line
    for slip in ('wrong cable', 'misreads', 'forgets', 'second break'):
        with Sim(slips=(slip,)) as x:
            x.open()
            seen(f'the person: {slip}', Trial(x.chain, x.person(), x.turn, lambda t: None).run(1))

    def spoil(what, change, **k):
        with Sim(**k) as x:
            x.open()
            change(x)
            tr = Trial(x.chain, x.person(), x.turn, lambda t: None)
            seen(what, tr.run(2))

    shift = lambda x: x.m.ring.label.update({k: str(int(v) + 1) for k, v in x.m.ring.label.items()})

    def swap(x):
        real, s = x.m.ring.read, x.m.ring
        turn = {0x0200: 0x0800, 0x0100: 0x0400}

        def read(i, a, n):
            b = real(i, a, n)
            if a != SEES or b is None:
                return b
            w = int.from_bytes(b, 'little')
            return ((0x0800 if w & 0x0200 else 0x0400) | (0x0200 if w & 0x0800 else 0x0100)).to_bytes(n, 'little')

        s.read = read

    person = Sim.person
    spoil('the program takes IN for OUT', swap)
    spoil('the program asks nobody', lambda x: setattr(x.m.ring, 'look', lambda odd=False: None))
    spoil('the program asks too rarely', lambda x: setattr(x.m.ring, 'look', lambda odd=False, f=x.m.ring.look: x.t % 40 < 0.004 and f()))  # fmt: skip
    spoil('the data do not go round', lambda x: setattr(x.wire, 'back', False))
    spoil('the ports of the computer interchanged in the texts', lambda x: setattr(x.m.ring, 'plugs', lambda: x.wire.plugs()[::-1]))  # fmt: skip
    # numbers on the cables that are not those of the list
    with Sim() as x:
        x.open()
        ask = x.person()
        real = dict(x.m.ring.label)
        x.m.ring.label = {k: real.get(k + 1, '0') for k in real}
        seen('the cables carry other numbers than the list', Trial(x.chain, lambda t: real.get(x.pulled, '') if t.startswith('Which') else ask(t), x.turn, lambda t: None).run(2))  # fmt: skip
    with Sim(short=False) as x:
        x.open()
        x.wire.cut = {0}
        x.wire.look()
        x.turn(1.0)
        x.slow = 0.0
        x.turn(0.2)
        seen('the library waits too long for the open side', x.slow > x.ethercat.CYCLE)
    print(f'second way to the drives: 44 drives, {n} breaks named after {late:.1f} s at most, a round takes {1000 * slow:.1f} ms with a break, {1000 * most:.1f} ms when the program also asks for the states | test with a person: {many} faults, longest silence {silence} ms | planted {planted} | {time.time() - t:.0f} s | wrong {len(bad)}')  # fmt: skip
    [print('  ', b) for b in bad[:40]]
    return bad


def main():
    if '--test' in sys.argv:
        return 1 if test() else 0
    import ethercat, run, threading

    if '--supplies' in sys.argv:
        L = [n for _, n, *_ in run.cable_list(run.first_site())]
        print('what goes dark, machines that stand still, drives that lose the data although they have supply')
        for k, (m, dark) in supplies(L).items():
            print(
                f'{k}: {", ".join(sorted(dark))} | {", ".join(sorted(m))} | {", ".join(sorted(beside(L, dark)[1] - dark))}'
            )
        return 0
    f = H / 'site.json'
    site = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    if not site.get('ethercat_back'):
        print('site.json does not name a second network card (ethercat_back)')
        return 1
    line, no, kind = list(run.on_the_cable(site)), ethercat.numbers(), ethercat.makes()
    m = ethercat.Soem(site['ethercat_card'], ethercat.layout(line), ethercat.listed(), True, False, no, kind, site['ethercat_back'])  # fmt: skip
    c, go = ethercat.Chain(m, [], line), [True]

    def rounds():
        n = t0 = time.monotonic()
        while go[0]:
            c.cycle(time.monotonic() - t0)
            n = max(n + ethercat.CYCLE, time.monotonic() - ethercat.CYCLE)
            time.sleep(max(0.0, n - time.monotonic()))

    t = threading.Thread(target=rounds, daemon=True)
    t.start()
    print('The motors stay off. Nobody works at the machines. Keep one hand off the plugs that you are not asked for.')
    tr = Trial(c, lambda s: input(s + ' '), time.sleep)
    bad = tr.run()
    go[0] = False
    t.join()
    FILE.write_text(json.dumps(dict(good=not bad, date=time.strftime('%Y-%m-%d %H:%M'), who=input('Your name: '), names=tr.names, steps=tr.rows, bad=bad), indent=1), encoding='utf-8')  # fmt: skip
    print('PASSED' if not bad else 'NOT PASSED:\n   ' + '\n   '.join(bad))
    return 1 if bad else 0


if __name__ == '__main__':
    import ring  # the bus asks the module of this name, not this file as a program

    sys.exit(ring.main())
