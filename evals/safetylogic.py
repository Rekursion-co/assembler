"""Plays the safety circuit with every single fault: each wire broken, each contact welded or dead, each coil or output stuck, each core shorted to 24 V, any two cores of one cable together.

Reads only Electrical/Safety/wiring.csv, contacts.csv and logic.csv, no code of the design. Each fault is put in before the start and again while the line runs. Then somebody
presses a button, opens a door or smoke is seen, and later tries to start again. What must hold with any one fault:

1. power goes within two seconds of a stop button or a door that is pulled open
2. no lock gets current before power is off and the longest stop is over
3. power never comes back without a reset button          4. power never comes while a door is open or a stop button is in
5. a main contactor or lock relay that hangs is noticed before the next start

python ../evals/safetylogic.py          one line for each broken rule, exit code 1 if there is one
python ../evals/safetylogic.py --write  writes Electrical/Safety/faults.csv: what each fault does and whether the next start shows it
python ../evals/safetylogic.py --bad    builds wrong circuits on purpose and fails if one of them is not noticed
"""

import collections as C
import concurrent.futures as cf
import copy
import csv
import functools
import itertools
import pathlib
import sys

D = pathlib.Path(__file__).resolve().parents[1] / 'design/Electrical'
rd = lambda p: list(csv.DictReader(open(D / p, encoding='utf-8-sig', newline='')))
RELAY_S = 0.05  # pull in and drop out
CONTACTOR_S = 0.05
GONE_S = 2.0
SCREENED = 'WY'  # cables of one core with an earthed screen: a hurt core touches zero before it can touch 24 V
JOBS = 3
PLUS = {'X24S', 'X24L', 'X24C'}
ZERO = 'X0V'
TEST = {'13', '14', '15', '16'}
OUT = ('5', '6', '9', '10')


class Net:
    """Which sources each terminal is joined to, for a set of closed contacts."""

    def __init__(s, wires, shorts):
        s.w = [((a, i), (b, j)) for a, i, b, j in wires] + shorts
        s.pins = {p for w in s.w for p in w}
        s.memo = {}

    def __call__(s, closed):
        if closed not in s.memo:
            up = {}

            def top(p):
                while up.get(p, p) != p:
                    p = up[p]
                return p

            for a, b in itertools.chain(s.w, closed):
                up[top(a)] = top(b)
            have = C.defaultdict(set)
            for p in s.pins:
                if p[0] in PLUS or p[0] == ZERO or p[0] == 'A1' and p[1] in TEST | set(OUT):
                    have[top(p)].add('0' if p[0] == ZERO else p[0] if p[0] in PLUS else p[1])
            s.memo[closed] = {p: frozenset(have.get(top(p), ())) for p in s.pins}
        return s.memo[closed]


class Plant:
    def __init__(s, circuit, fault, nets):
        _, s.contacts, s.logic, s.longest = circuit
        s.fault, s.fault_on = fault, False
        s.base, s.bad = nets
        s.t = 0.0
        s.hand = {}  # what people hold: device -> worked
        s.coil = C.defaultdict(bool)  # coil has current
        s.pulled = C.defaultdict(bool)  # contacts have moved
        s.due = {}
        s.v = C.defaultdict(bool)
        s.mem = {}
        s.fuse = set()
        s.dead = False
        s.out = dict.fromkeys(OUT, False)
        s.log = []
        s.kick = set()
        s.slack = frozenset()  # locks whose contacts are open: no supply for the receiver, or current in the solenoid

    def twin(s, fault):
        nets = s.base, s.bad
        s.base = s.bad = None
        q = copy.deepcopy(s)
        (s.base, s.bad), (q.base, q.bad), q.fault = nets, nets, fault
        return q

    def wake(s, t):
        s.kick.add(round(t, 4))

    def closed(s):
        c = []
        for d, a, b, rest, by in s.contacts:
            on = s.pulled[by] or s.hand.get(by, False) or by in s.slack
            if s.fault_on and s.fault[0] == 'stuck' and s.fault[1][0] == by:
                on = s.fault[1][1]
            shut = rest != on
            if s.fault_on and s.fault[0] == 'contact' and s.fault[1][0] == (d, a, b):
                shut = s.fault[1][1]
            if shut:
                c.append(((d, a), (d, b)))
        return frozenset(c)

    def nets(s):
        n = (s.bad if s.fault_on else s.base)(s.closed())
        for x in n.values():
            if '0' in x:
                s.fuse |= x & PLUS
        return n

    def has(s, n, p):
        """24 V at this terminal: from a feed whose fuse is whole or from an output that is on."""
        x = n.get(p, frozenset())
        hung = s.fault[1] if s.fault_on and s.fault[0] == 'output' else None
        return '0' not in x and any(k in PLUS and k not in s.fuse or s.out.get(k) or k == hung for k in x)

    def bits(s, n):
        """The controller reads its inputs, works through its table once and sets its outputs."""
        live = s.has(n, ('A1', '1')) and '0' in n.get(('A1', '4'), ())
        if not live:
            s.v.clear()
            s.mem.clear()
            s.out = dict.fromkeys(OUT, False)
            return
        for o in OUT:  # test pulses show a strange 24 V on an output that should be off, or on another output
            x = n.get(('A1', o), frozenset())
            if x & (PLUS - s.fuse) or len(x & set(OUT)) > 1:
                s.dead = True
        t = s.t

        def clean(q):
            return n.get(('A1', str(q)), frozenset())

        for name, block, inputs, value, unit in s.logic:
            I = inputs.split()
            val = lambda k: s.has(n, ('A1', k)) if k.isdigit() else s.v[k]
            if block in ('E-STOP', 'E-GATE'):
                want = [next(iter(s.tests[k])) if len(s.tests[k]) == 1 else None for k in I]
                a, b = (clean(k) == {w} for k, w in zip(I, want))
                m = s.mem.setdefault(name, dict(since=None, err=False))
                if a != b:
                    m['since'] = t if m['since'] is None else m['since']
                    s.wake(m['since'] + 0.5)
                    if t - m['since'] >= 0.5 - 1e-6:
                        m['err'] = True
                else:
                    m['since'] = None
                    if not a:
                        m['err'] = False  # both have been open together: good again
                s.v[name] = a and b and not m['err']
            elif block == 'USER RESTART MONITORED':
                m = s.mem.setdefault(name, dict(q=False, up=None, old=None))
                x, r = val(I[0]), val(I[1])
                if m['old'] is False and r:
                    m['up'] = t
                if m['old'] and not r and m['up'] is not None:
                    if 0.25 <= t - m['up'] <= 5 and x:
                        m['q'] = True
                    m['up'] = None
                m['old'] = r
                m['q'] = m['q'] and x
                s.v[name] = m['q']
            elif block == 'AND':
                s.v[name] = all(map(val, I))
            elif block == 'OR':
                s.v[name] = any(map(val, I))
            elif block == 'NOT':
                s.v[name] = not val(I[0])
            elif block.startswith('DELAY'):
                rise = 'rising' in block
                x = val(I[0])
                m = s.mem.setdefault(name, dict(t=None))
                if x == rise:
                    m['t'] = t if m['t'] is None else m['t']
                    ready = t - m['t'] >= float(value) - 1e-6
                    s.wake(m['t'] + float(value))
                    s.v[name] = ready if rise else not ready and s.v[name]
                else:
                    m['t'] = None
                    s.v[name] = not rise
            elif block == 'OSSD DOUBLE':
                m = s.mem.setdefault(name, dict(want=None, t=t, err=False))
                want = val(I[2]) and not m['err']
                if want != m['want']:
                    m['want'], m['t'] = want, t
                    s.wake(t + float(value))
                if t - m['t'] >= float(value) - 1e-6 and val(I[3]) == want:
                    m['err'] = True
                    want = False
                s.v[name] = m['err']
                s.out[I[0]] = s.out[I[1]] = want and not s.dead
            elif block == 'OSSD SINGLE':
                s.out[I[0]] = val(I[1]) and not s.dead
            else:
                raise SystemExit(f'unknown block {block}')
        if s.dead:
            s.out = dict.fromkeys(OUT, False)

    def settle(s, until):
        """Goes on to a time. Jumps from event to event."""
        while True:
            for _ in range(60):  # let everything that has no delay come to rest
                n = s.nets()
                old = (dict(s.out), dict(s.v))
                s.bits(n)
                for k in COILS:
                    on = s.has(n, (k, 'A1')) and '0' in n.get((k, 'A2'), ())
                    if on != s.coil[k]:
                        s.coil[k] = on
                        s.due[k] = s.t + RELAY_S
                        s.wake(s.t + RELAY_S)
                    if k in s.due and s.t >= s.due[k] - 1e-6:
                        del s.due[k]
                        s.pulled[k] = s.coil[k]
                        old = None
                earth = lambda b: '0' in n.get((b, '0V'), ())
                slack = frozenset(b for b in LOCKS if not (s.has(n, (b, 'R+')) and earth(b)) or s.has(n, (b, 'S+')))
                if slack != s.slack:
                    s.slack = slack
                    old = None
                if old == (s.out, dict(s.v)):
                    break
            else:
                s.log.append((s.t, 'never comes to rest'))
            real = lambda k: (
                s.fault[1][1] if s.fault_on and s.fault[0] == 'stuck' and s.fault[1][0] == k else s.pulled[k]
            )
            power = real('K1') and real('K2')
            n = s.nets()
            locks = tuple(s.has(n, (b, 'S+')) and '0' in n.get((b, '0V'), ()) for b in LOCKS)
            if not s.log or s.log[-1][1:] != (power, locks, s.v['RUN']):
                s.log.append((s.t, power, locks, s.v['RUN']))
            later = [k for k in s.kick if k > s.t + 1e-6]
            s.kick = set(later)
            nxt = min(later, default=1e9)
            if nxt >= until - 1e-9:
                s.t = until
                return
            s.t = nxt

    @property
    def power(s):
        return s.log[-1][1]


COILS, LOCKS, DOORS = ('K1', 'K2', 'K3', 'K5', 'K6'), ('B1', 'B2', 'B3'), '123'


def load():
    wires = [(r['from_device'], r['from_terminal'], r['to_device'], r['to_terminal']) for r in rd('Safety/wiring.csv')]
    cables = [r['cable'] for r in rd('Safety/wiring.csv')]
    contacts = [
        (r['device'], r['terminal_a'], r['terminal_b'], r['closed_at_rest'] == 'yes', r['worked_by'])
        for r in rd('Safety/contacts.csv')
    ]
    logic = [(r['name'], r['block'], r['inputs'], r['value'], r['unit']) for r in rd('Safety/logic.csv')]
    longest = max(float(r['stop_s']) for r in rd('stopping.csv'))
    return (wires, contacts, logic, longest), cables


def tests(circuit):
    """The test output that each input must see, taken from the healthy circuit at rest: this is what the program of the controller is told."""
    wires, contacts, logic, _ = circuit
    good = frozenset(((d, a), (d, b)) for d, a, b, rest, by in contacts if rest != (by == 'K6'))
    n = Net(wires, [])(good)
    return {str(k): set(n.get(('A1', str(k)), ())) & TEST for k in range(17, 25)}


def press(p, d, s=0.5):
    p.hand[d] = True
    p.settle(p.t + s)
    p.hand[d] = False
    p.settle(p.t + 0.2)


def start(p):
    for d in DOORS:
        press(p, 'SB' + d)
    p.settle(p.t + 8)


def networks(circuit, fault, base):
    """The healthy network and the one with the fault. They remember what they have worked out, so all stories of a fault share them."""
    kind, what = fault
    if kind not in ('broken', 'short'):
        return base, base
    return base, Net(
        [w for i, w in enumerate(circuit[0]) if not (kind == 'broken' and i == what)], what if kind == 'short' else []
    )


def begin(circuit, T, fault, early, nets):
    """Switches the supply on and starts the line. early: the fault is there from the beginning. Otherwise it comes while the line runs."""
    p = Plant(circuit, fault, nets)
    p.tests = T
    p.fault_on = early
    p.settle(0.5)
    start(p)
    return p


def play(circuit, p, fault, demand):
    """One story after the start. Returns (broken rules, power after the demand is gone and all buttons were pressed)."""
    p = p.twin(fault)
    out = []
    p.fault_on = True
    p.settle(p.t + 2)
    still = p.power
    t0 = p.t
    kind, d = demand
    door = d[-1] if kind == 'open' else d if kind == 'force' else None
    if kind == 'open':
        press(p, d)
    else:
        p.hand['B' + d if kind == 'force' else d] = True
    p.settle(t0 + GONE_S)
    if p.power:
        out.append((1, 'power stays on') if kind in ('stop', 'force') else (7 + 1, f'the line does not stop: {kind}'))
    p.settle(t0 + 25)
    opened = True
    if kind == 'open':
        p.hand[d] = True
        p.settle(p.t + 2)
        got = p.log[-1][2]
        p.hand[d] = False
        opened = got['123'.index(door)]
        if opened:
            p.hand['B' + door] = True
        p.settle(p.t + 1)
    t1 = p.t
    for r in DOORS:  # somebody tries to start although the door is open or the button is in
        press(p, 'SB' + r)
    p.settle(p.t + 8)
    if opened and (still or p.power) and any(x[1] for x in p.log if x[0] > t0 + GONE_S):
        out.append((4, 'power comes while it must not'))
    p.hand = {}
    t2 = p.t
    p.settle(t2 + 12)
    if any(x[1] for x in p.log if x[0] > t2) and not (4, 'power comes while it must not') in out:
        out.append((3, 'power comes back alone'))
    start(p)
    # locks: from the end of the permission to the end of the longest stop, and never with power
    last_run, power = 0.0, False
    for x in p.log:
        if len(x) == 2:
            out.append((0, x[1]))
            continue
        t, pw, lk, run = x
        if any(lk) and pw:
            out.append((2, 'a lock opens with power on'))
        if any(lk) and pw is False and t > t0 and t < t0 + circuit[3]:
            out.append((2, 'a lock opens before the longest stop is over'))
    first = next((x[0] for x in p.log if len(x) > 2 and any(x[2]) and x[0] > t0), None)
    if first is not None and first - t0 < 15:
        out.append((9, f'a lock opens after {first - t0:.0f} s instead of 17 s'))
    if kind == 'open' and not opened:
        out.append((8, 'door stays locked'))
    return out, p.power


def faults(circuit, cables):
    wires, contacts = circuit[:2]
    F = [('none', None)]
    F += [('stuck', (k, v)) for k in COILS for v in (True, False)]
    F += [('output', o) for o in OUT]
    F += [('contact', ((d, a, b), v)) for d, a, b, rest, by in contacts for v in (True, False)]
    F += [('broken', i) for i in range(len(wires))]
    for i, w in enumerate(wires):  # a core that touches 24 V
        if w[0] not in PLUS | {ZERO} and w[2] != ZERO and cables[i] != 'cabinet':
            core = (w[2], w[3]) if w[0] == 'XS' else (w[0], w[1])
            F.append(('short', [(core, (ZERO, '0') if cables[i].startswith(SCREENED) else ('X24S', '+'))]))
    for c in sorted(set(cables) - {'cabinet'}):
        ends = [w[2:4] if w[0] == 'XS' else w[0:2] for w, k in zip(wires, cables) if k == c]
        F += [('short', [(a, b)]) for a, b in itertools.combinations(ends, 2)]
    return F


@functools.cache
def numbers():
    """The number on each wire, in the order of the list."""
    return [r['wire'] for r in rd('Safety/wiring.csv')]


def say(f, circuit, cables):
    k, w = f
    if k == 'broken':
        a = circuit[0][w]
        return f'wire {numbers()[w]} broken, {a[0]}:{a[1]} to {a[2]}:{a[3]}'
    if k == 'contact':
        return f"{w[0][0]} contact {w[0][1]}-{w[0][2]} {'always closed' if w[1] else 'always open'}"
    if k == 'stuck':
        return f"{w[0]} {'does not drop out, all contacts' if w[1] else 'does not pull in'}"
    if k == 'output':
        return f'output on terminal {w} stays at 24 V'
    if k == 'short':
        a, b = w[0]
        return f'{a[0]}:{a[1]} touches {b[0]}:{b[1]}' + (
            ' (24 V)' if b[0] == 'X24S' else ' (its earthed screen)' if b[0] == ZERO else ''
        )
    return 'no fault'


DEMANDS = (
    [('stop', f'S{i}') for i in range(1, 7)]
    + [('smoke', f'BF{i}') for i in range(1, 5)]
    + [('force', d) for d in DOORS]
    + [('open', k + d) for d in DOORS for k in ('OA', 'OI')]
)


def check(circuit, cables, short=False, part=0, parts=1):
    """[(fault, broken rules, notes, shows)]"""
    T = tests(circuit)
    R = []
    base = Net(circuit[0], [])
    healthy = begin(circuit, T, ('none', None), True, (base, base))
    for f in faults(circuit, cables)[part::parts]:
        name = say(f, circuit, cables)
        mine = [d for d in DEMANDS if d[1] in name or d[0] == 'force' and 'B' + d[1] in name]
        rest = [('stop', 'S1'), ('force', '1'), ('open', 'OA1')]
        many = DEMANDS if f[0] in ('none', 'stuck') else [*dict.fromkeys(mine + rest)]
        two = networks(circuit, f, base)
        broken, notes, runs, again = C.Counter(), C.Counter(), 0, 0
        for p in (begin(circuit, T, f, True, two), healthy):
            if not p.power:
                continue  # the fault shows itself at once: the line does not start
            p.base, p.bad = two
            for d in many:
                out, after = play(circuit, p, f, d)
                runs += 1
                again += after
                for no, text in set(out):
                    (broken if no < 8 else notes)[f'{no}: {text} ({d[0]} {d[1]})' if no < 8 else text] += 1
        if f[0] == 'stuck' and f[1][0] in ('K1', 'K2', 'K3') and f[1][1] and again:
            broken[f'5: {f[1][0]} does not drop out and the line starts again'] += 1
        R.append((name, dict(broken), dict(notes), runs, again))
        if short and (broken or f[0] == 'none' and (again < runs or notes)):
            return R
    return R


def wrong():
    """Circuits with one mistake each. Every one of them must be noticed."""
    (W, K, L, s), cab = load()
    cut = lambda a, b: [w for w in W if not (w[:2] == a and w[2:] == b)]

    def swap(old, new):
        return [tuple(new if x == old else x for x in ((w[0], w[1]), (w[2], w[3]))) for w in W]

    flat = lambda P: [(*a, *b) for a, b in P]
    change = lambda n, **k: [
        (a, k.get('block', b), k.get('inputs', c), k.get('value', d), u) if a == n else (a, b, c, d, u)
        for a, b, c, d, u in L
    ]
    keep = lambda w: [c for x, c in zip(W, cab) if x in w]
    feed = [w for w in W if w[:2] == ('K1', '22') and w[2] == 'XS']  # the way of the locks over the contact of K1
    direct = [w for w in W if w not in feed] + [('X24L', '+', *w[2:]) for w in feed]
    return {
        'door locks fed without the contact of K1, and lock relay without its delay': (
            (direct, K, change('STILL', value='0.1'), s),
            None,
        ),
        'lock relay ignores whether power is off': ((W, K, change('UNLOCK', block='OR', inputs='ASK'), s), cab),
        'both contactors on one output': ((flat(swap(('A1', '6'), ('A1', '5'))), K, L, s), cab),
        'both inputs of the emergency stop on chain A': (
            ([*cut(('K6', '24'), ('A1', '18')), ('K6', '14', 'A1', '18')], K, L, s),
            None,
        ),
        'chain B not connected to the smoke relay': (
            (cut(('K6', '24'), ('A1', '18')) + [('XS', '14', 'A1', '18')], K, L, s),
            None,
        ),
        'no feedback of the contactors': ((W, K, change('KFAULT', value='999'), s), cab),
        'start without reset': ((W, K, change('RUN', inputs='D1 D2 D3 ES'), s), cab),
        'reset only at one door': ((W, K, change('P2', inputs='D2 BUTTON2'), s), cab),
        'power goes ten seconds late': ((W, K, change('POWER', value='10'), s), cab),
        'solenoid of a lock in a cable without a screen': ((W, K, L, s), [c.replace('WY', 'WZ') for c in cab]),
    }


def main():
    circuit, cables = load()
    if '--bad' in sys.argv:
        miss = []
        for name, (c, cab) in wrong().items():
            cab = cab or ['cabinet' if w[0] in PLUS or w[2] == 'K3' else 'cabinet' for w in c[0]]
            R = check(c, cab, short=True)
            hit = [(r[0], list(r[1])[:1]) for r in R if r[1]]
            fine = R[0][3] == R[0][4] == 2 * len(DEMANDS) and not R[0][2]
            print(f'{name}:', hit[0] if hit else 'the healthy circuit does not work' if not fine else 'NOT NOTICED')
            if not hit and fine:
                miss.append(name)
        print(len(wrong()), 'wrong circuits,', len(miss), 'not noticed')
        return bool(miss)
    with cf.ProcessPoolExecutor(JOBS) as ex:
        P = list(ex.map(check, *zip(*[(circuit, cables, False, i, JOBS) for i in range(JOBS)])))
    R = [P[i % JOBS][i // JOBS] for i in range(sum(map(len, P)))]
    bad = [(n, list(b)) for n, b, *_ in R if b]
    fine = R[0][3] == R[0][4] == 2 * len(DEMANDS) and not R[0][2]
    hidden = [
        r for r in R[1:] if r[3] > 0 and r[4] == r[3] and not r[2]
    ]  # everything went on as if nothing had happened
    if '--write' in sys.argv:
        with open(D / 'Safety/faults.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['fault', 'dangerous', 'other_effect', 'noticed'])
            for n, b, o, runs, again in R[1:]:
                w.writerow(
                    [
                        n,
                        '; '.join(sorted(b)) or 'no',
                        '; '.join(sorted(o)),
                        (
                            'at once, the line does not start'
                            if not runs
                            else (
                                'only by the yearly test of every contact'
                                if again == runs and not o
                                else 'when this part is used next' if again else 'at the next start'
                            )
                        ),
                    ]
                )
    for n, b in bad[:40]:
        print('DANGER', n, '|', '; '.join(b[:3]))
    print(
        f'{len(R) - 1} single faults, {2 * len(DEMANDS)} stories without a fault {"all right" if fine else "WRONG " + str(R[0])} | dangerous faults {len(bad)} | '
        f'faults that a start does not show {len(hidden)}'
    )
    return bool(bad) or not fine


if __name__ == '__main__':
    sys.exit(main())
