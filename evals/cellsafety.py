"""Plays the safety circuit of each cell with every single fault: each wire broken, each contact welded or dead, each contactor, relay or output stuck, each core shorted to 24 V, any two cores of one cable together, each speed sensor dead.

Reads only design/<cell>/electrical and the folder of its set, design/Electrical/Cells for the four cells of the line: wires.csv, contacts.csv, logic.csv, and the times in design/inputs/cell_electric.csv. No code of the design. Each fault is put in before the
start and again while the cell runs. Then somebody presses a stop button, the line stops, a hatch is forced or opened, the wheel turns too fast, and later somebody tries to start again. With any one fault:

1. power goes in time after a stop button, a forced hatch, a stop of the line or a wheel that is too fast
2. no lock gets current before power is off and everything has run down
3. power never comes back without the blue button. Only after a stop of the line it does, because the line has its own reset and its own horn
4. power never comes while a hatch is open or a stop button is in
5. a contactor or a contact of the line that hangs is noticed before the next start, a lock relay before the next start with the blue button
6. the laser loses its mains within 0.3 s when leaf, cover or scrap drawer opens, and never has mains while one of them is open
7. the heaters lose their mains when a zone gets too hot, whatever part hangs
8. a contact that hangs at one switch of the laser box is not forgotten when somebody opens and shuts another one
9. the tray lift has no power while the shutter of the axis cell is open, and the lock of its door gets no current then
10. the axis cell has no power while its shutter and the door of the lift are open together. One of them alone does not stop it
11. the long mill, where a person can climb in through the hatch, does not start after it was open before somebody pressed the button beside it (F153)

A key that breaks off inside its lock is not among the faults: one lock for one hatch cannot see that, a person has to accept it (EN ISO 14119).

python evals/cellsafety.py          one line for each broken rule, exit code 1 if there is one
python evals/cellsafety.py --write  writes design/<cell>/electrical/faults.csv: what each fault does and when somebody notices it
python evals/cellsafety.py --test   builds wrong circuits on purpose and fails if one of them is not noticed
"""

import collections as C
import concurrent.futures as cf
import copy
import csv
import io
import itertools
import pathlib
import re
import sys

D = pathlib.Path(__file__).resolve().parents[1] / 'design'
rd = lambda p: list(csv.DictReader(open(D / p, encoding='utf-8-sig', newline='')))
SETS = {
    'Electrical/Cells': ('Motors', 'Mill', 'Lathe', 'Gauge'),
    'Electrical/AxisCabinet': ('Lift', 'Axis'),
    'Electrical/LongMillCabinet': ('LongMill',),
}  # what shares a controller
CELLS = tuple(c for s in SETS.values() for c in s)
WAY = {
    'Axis': ('Lift', 'Shutter switch', 'Axis lift door lock')
}  # whose tables hold the two openings in a row that lead to this cell
RELAY_S = 0.05  # pull in and drop out
EXTRA_S = 0.6  # filter, bus of the controller (44 ms, manual) and contactors, rounded up
BEAM_S = 0.3
SPEED_S = 2.0  # time in which the speed module sees that its two sensors differ, manual page 40
LINE_LATE_S = 1.5  # K2 of the line drops later than K5, design/Electrical/Safety/logic.csv
JOBS = 2
PLUS = {'X24A', 'X24B', 'LINE24'}
MODULES = ('A10', 'A11', 'A12', 'A13', 'A14', 'A15')
TESTS = {f'{m}:{t}' for m in MODULES for t in (13, 14, 15, 16)}
OUT = {f'{m}:{t}' for m in MODULES for t in (5, 6, 8, 9, 10, 12)}
MI8_TESTS = (9, 10, 11, 12)  # the MI8 has other terminals and no outputs, manual page 26
SCREENED = 'WY'  # cables of one core with an earthed screen: a hurt core touches zero before it can touch 24 V


class Net:
    """Which sources each terminal is joined to, for a set of closed contacts."""

    def __init__(s, wires, shorts=(), mi8=()):
        s.w = [((a, i), (b, j)) for a, i, b, j in wires] + list(shorts) + [(('line feed', '+'), ('power K2', '13'))]
        s.pins = {p for w in s.w for p in w}
        s.memo = {}
        s.live = TESTS | OUT
        for m in mi8:
            s.live = {k for k in s.live if not k.startswith(m)} | {f'{m}:{t}' for t in MI8_TESTS}

    def source(s, p):
        d, t = p
        if d in PLUS:
            return d
        if d == 'X0C':
            return '0'
        if d == 'line feed':
            return 'LINE24'
        if f'{d}:{t}' in s.live or d == 'A14' and t in ('5', '6', '9', '10') or t == 'out':
            return f'{d}:{t}'
        return None

    def __call__(s, closed):
        if closed not in s.memo:
            up = {}

            def top(p):
                while up.get(p, p) != p:
                    p = up[p]
                return p

            for a, b in itertools.chain(s.w, closed):
                a, b = top(a), top(b)
                if a != b:
                    up[a] = b
            have = C.defaultdict(set)
            for p in s.pins:
                if q := s.source(p):
                    have[top(p)].add(q)
            s.memo[closed] = {p: frozenset(have.get(top(p), ())) for p in s.pins}
        return s.memo[closed]


class Circuit:
    """Tables of one cell and what the cells share."""

    def __init__(s, name):
        s.name = name
        folder, s.set = next((k, v) for k, v in SETS.items() if name in v)
        a, b = f'{folder}/', f'{name}/electrical/'
        dev = [d for d in rd(a + 'devices.csv') if d['name'] in MODULES]
        s.modules, s.mi8 = [d['name'] for d in dev], tuple(d['name'] for d in dev if d['item'] == 'MI8')
        W = [r for p in (a, b) for r in rd(p + 'wires.csv') if r['safety'] == 'yes']
        other, *s.way = WAY.get(name, ('',))
        other += '/electrical/'
        channel = tuple(f'{d}, channel' for d in s.way)  # so begins the use of their wires
        more = [r for r in rd(other + 'wires.csv') if r['use'].startswith(channel)] if s.way else []
        W += more
        heat = [r for r in W if 'temperature controllers' in r['use'] or 'thermostats' in r['use'] or r['use'] == 'coil']  # fmt: skip
        vent = [r for r in W if 'vents in a stop' in r['use']]
        W = [r for r in W if r not in heat + vent]
        ends = lambda r: (r['from_device'], r['from_terminal'], r['to_device'], r['to_terminal'])
        own = lambda e: tuple(f'{name} {x}' if isinstance(x, str) and x.startswith('Stop button') else x for x in e)
        s.wires = [own(ends(r)) for r in W]
        s.cables = [r['cable'] for r in W]
        s.numbers = [r['wire'] for r in W]
        s.contacts = [
            (r['device'], r['terminal_a'], r['terminal_b'], r['closed_at_rest'] == 'yes', 'line late' if r['device'] == 'power K2' else r['worked_by'])  # fmt: skip
            for p in (a, b, *([other] if s.way else []))
            for r in rd(p + 'contacts.csv')
            if p != other or r['device'] in s.way and r['terminal_a'] in ('11', '21', 'door 1', 'bolt 1')
        ]
        L = {p: rd(p + 'logic.csv') for p in (a, b, *([other] if s.way else []))}
        pins = {f"{r['to_device']}:{r['to_terminal']}" for r in more}
        gates = [r for r in L.pop(other, []) if r['block'] == 'E-GATE' and set(r['inputs'].split()) <= pins]
        s.logic = [(r['name'], r['block'], r['inputs'], r['value']) for r in [*L[a], *gates, *L[b]]]
        S = {(r['cell'], r['key']): r['value'] for r in rd('inputs/cell_electric.csv')}
        s.coast, s.down, s.wait = (float(S[name, k]) for k in ('coast_s', 'run_down_s', 'wait_s'))
        s.line_wait = float(S['*', 'line_wait_s'])
        s.rpm = [float(S[name, k]) for k in ('large_rpm_max', 'small_rpm_max')] if (name, 'large_rpm_max') in S else []
        s.teeth = float(S.get((name, 'teeth'), 0))
        s.refresh()

    def refresh(s):
        coil = {(a, i): b for a, i, b, j in s.wires if j == 'A1'}
        role = {}
        for n, block, inputs, _ in s.logic:
            if block == 'OSSD DOUBLE':
                role[n[-2:]] = [coil[tuple(q.split(':'))] for q in inputs.split()[:2] if tuple(q.split(':')) in coil]
        s.power, s.unlock, s.beam = role.get('KF', []), role.get('UF', []), role.get('LF', [])
        s.coils = sorted({b for a, i, b, j in s.wires if j == 'A1'})
        s.locks = sorted({b for a, i, b, j in s.wires if j == 'E1'})
        by = {c[4] for c in s.contacts}
        s.run = next(r[0] for r in s.logic if r[0].endswith('_RUN'))
        s.buttons = sorted(b for b in by if b.startswith('Open button'))
        s.button = {}  # the button whose contact leads to the solenoid of a lock
        for k in s.locks:
            s.button[k] = next((b for b in s.buttons if s.same(b, k)), s.buttons[0])
        s.boards = sorted(b for b in by if b.startswith('Contact board'))
        s.leaf = sorted(b for b in by if 'leaf' in b)
        s.cover = sorted(b for b in by if 'cover' in b or 'drawer' in b)
        s.shutter = [] if s.way else sorted(b for b in by if 'Shutter' in b)
        s.line = any(r[0] == 'LINE' for r in s.logic)
        s.stops = sorted(b for b in by if b.startswith(f'{s.name} Stop button'))
        s.seen = 'Seen button' in by  # a button beside a hatch through which a person can climb in
        # what each input must see: taken from the healthy circuit at rest, this is what the program of the controller is told
        n = Net(s.wires, mi8=s.mi8)(frozenset(((d, a), (d, b)) for d, a, b, rest, w in s.contacts if rest))
        plus = {k for m in s.mi8 for k in (f'{m}:{t}' for t in MI8_TESTS)}
        tests = {k for k in TESTS if not k.startswith(s.mi8 or '-')} | plus
        s.tests = {p: set(v & tests) for p, v in n.items()}

    def same(s, button, lock):
        """Do wires alone lead from the contact of this button to this solenoid?"""
        here, more = {(button, '14')}, True
        while more:
            new = {q for a, i, b, j in s.wires for p, q in (((a, i), (b, j)), ((b, j), (a, i))) if p in here} - here
            here |= new
            more = bool(new)
        return (lock, 'E1') in here


class Plant:

    def __init__(s, c, fault, nets):
        s.c, s.fault, s.fault_on = c, fault, False
        s.base, s.bad = nets
        s.t = 0.0
        s.hand = {}
        s.coil, s.pulled, s.due = C.defaultdict(bool), C.defaultdict(bool), {}
        s.v, s.mem = C.defaultdict(bool), {}
        s.fuse, s.dead, s.out = set(), False, C.defaultdict(bool)
        s.log, s.kick, s.slack = [], set(), frozenset()
        s.rpm, s.stands = 0.0, 0.0  # speed of the wheel, and when it stands if nothing brakes it

    def twin(s, fault):
        keep = s.base, s.bad, s.c
        s.base = s.bad = s.c = None
        q = copy.deepcopy(s)
        s.base, s.bad, s.c = q.base, q.bad, q.c = keep
        q.fault = fault
        return q

    def wake(s, t):
        s.kick.add(round(t, 4))

    def hung(s, kind, k):
        return s.fault[1][1] if s.fault_on and s.fault[0] == kind and s.fault[1][0] == k else None

    def closed(s):
        out = []
        for d, a, b, rest, by in s.c.contacts:
            on = s.pulled[by] or s.hand.get(by, False) or by in s.slack
            if (h := s.hung('stuck', by)) is not None:
                on = h
            shut = rest != on
            if (h := s.hung('contact', (d, a, b))) is not None:
                shut = h
            if shut:
                out.append(((d, a), (d, b)))
        return frozenset(out)

    def nets(s):
        n = (s.bad if s.fault_on else s.base)(s.closed())
        for x in n.values():
            if '0' in x:
                s.fuse |= x & PLUS
        return n

    def has(s, n, p):
        """24 V at this terminal: from a feed whose fuse is whole or from an output that is on."""
        x = n.get(p, frozenset())
        if '0' in x:
            return False
        lone = '0' in n.get(('power X0V', '0'), ())  # the signal of the line comes back over the common zero
        return any(k in PLUS and k not in s.fuse and (k != 'LINE24' or lone) or s.out.get(k) or s.hung('output', k) for k in x)  # fmt: skip

    def pulses(s, n, k):
        """Frequency at an input of the speed module. A sensor gives pulses only with plus and zero, and if nothing else holds its wire."""
        x = n.get(('A14', k), frozenset())
        if len(x) != 1:
            return 0.0
        d, t = next(iter(x)).split(':')
        if t != 'out' or s.hung('sensor', d) is not None:
            return 0.0
        plus, zero = (n.get((d, k), frozenset()) for k in '+-')
        feed = plus & {'A14:5', 'A14:9'} and zero & {'A14:6', 'A14:10'} and not plus & zero and not zero & PLUS
        return s.rpm / 60 * s.c.teeth if feed else 0.0

    def bits(s, n):
        """The controller reads its inputs, works through its table once and sets its outputs."""
        if not all(s.has(n, (m, '1')) and '0' in n.get((m, '4'), ()) for m in s.c.modules):
            s.v.clear()
            s.mem.clear()
            s.out.clear()
            return
        safe = {q for _, b, i, _ in s.c.logic if b == 'OSSD DOUBLE' for q in i.split()[:2]}
        for o in safe:  # test pulses show a strange 24 V on an output that should be off, or on another output
            x = n.get(tuple(o.split(':')), frozenset())
            if x & (PLUS - s.fuse) or len(x & safe) > 1:
                s.dead = True
        t = s.t
        val = lambda k: s.has(n, tuple(k.split(':'))) if ':' in k else s.v[k]
        for name, block, inputs, value in s.c.logic:
            I = inputs.split()
            m = s.mem.setdefault(name, dict(since=None, err=False, q=False, up=None, old=None, t=None, want=None))
            if block in ('E-STOP', 'E-GATE'):
                a, b = (
                    len(w := s.c.tests.get(tuple(k.split(':')), ())) == 1 and set(n.get(tuple(k.split(':')), ())) == w
                    for k in I
                )
                if a != b:
                    m['since'] = t if m['since'] is None else m['since']
                    s.wake(m['since'] + 0.5)
                    m['err'] |= t - m['since'] >= 0.5 - 1e-6
                else:
                    m['since'] = None
                    m['err'] &= a  # both have been open together: good again
                s.v[name] = a and b and not m['err']
            elif block == 'USER RESTART MONITORED':
                x, r = val(I[0]), val(I[1])
                if m['old'] is False and r:
                    m['up'] = t
                if m['old'] and not r and m['up'] is not None:
                    m['q'] |= 0.25 <= t - m['up'] <= 5 and x
                    m['up'] = None
                m['old'] = r
                m['q'] &= x
                s.v[name] = m['q']
            elif block == 'AND':
                s.v[name] = all(map(val, I))
            elif block == 'OR':
                s.v[name] = any(map(val, I))
            elif block == 'NOT':
                s.v[name] = not val(I[0])
            elif block == 'XOR':
                s.v[name] = val(I[0]) != val(I[1])
            elif block == 'SR FLIP FLOP':
                m['q'] |= val(I[0])
                s.v[name] = m['q']
            elif block.startswith('DELAY'):
                rise, x = 'rising' in block, val(I[0])
                if x == rise:
                    m['t'] = t if m['t'] is None else m['t']
                    ready = t - m['t'] >= float(value) - 1e-6
                    s.wake(m['t'] + float(value))
                    s.v[name] = ready if rise else not ready and s.v[name]
                else:
                    m['t'] = None
                    s.v[name] = not rise
            elif block in ('SPEED CONTROL', 'STAND STILL'):
                f = [s.pulses(n, k.split(':')[1]) for k in I[:2]]
                if abs(f[0] - f[1]) > 0.05 * max(f):
                    m['since'] = t if m['since'] is None else m['since']
                    s.wake(m['since'] + SPEED_S)
                    m['err'] |= t - m['since'] >= SPEED_S - 1e-6
                else:
                    m['since'] = None
                if block == 'STAND STILL':
                    s.v[name] = max(f) < float(value) and not m['err']
                else:
                    lo, hi = map(float, value.split('/'))
                    s.v[name] = max(f) / s.c.teeth * 60 <= (hi if val(I[2]) else lo) and not m['err']
            elif block == 'OSSD DOUBLE':
                want = val(I[2]) and not m['err']
                if want != m['want']:
                    m['want'], m['t'] = want, t
                    s.wake(t + float(value))
                if t - m['t'] >= float(value) - 1e-6 and val(I[3]) == want:
                    m['err'], want = True, False
                s.v[name] = m['err']
                s.out[I[0]] = s.out[I[1]] = want and not s.dead
            elif block == 'STATUS':
                s.out[I[0]] = val(I[1]) and not s.dead
            else:
                raise SystemExit(f'unknown block {block}')
        if s.dead:
            s.out.clear()

    def real(s, k):
        h = s.hung('stuck', k)
        return s.pulled[k] if h is None else h

    def settle(s, until):
        """Goes on to a time. Jumps from event to event."""
        c = s.c
        while True:
            for _ in range(80):
                n = s.nets()
                old = (dict(s.out), dict(s.v))
                s.bits(n)
                for k in c.coils:
                    on = s.has(n, (k, 'A1')) and '0' in n.get((k, 'A2'), ())
                    if on != s.coil[k]:
                        s.coil[k] = on
                        s.due[k] = s.t + RELAY_S
                        s.wake(s.t + RELAY_S)
                    if k in s.due and s.t >= s.due[k] - 1e-6:
                        del s.due[k]
                        s.pulled[k] = s.coil[k]
                        old = None
                pull = [b for b in c.locks if s.has(n, (b, 'E1')) and '0' in n.get((b, 'E2'), ())]
                slack = frozenset(f'{b} bolt' for b in (*c.locks, *c.way) if b in pull or s.hand.get(b))
                if slack != s.slack:
                    s.slack, old = slack, None
                power = all(map(s.real, c.power))
                if c.rpm:  # the drive has failed and does not brake: the worst case for the locks
                    if power and s.v[c.run] and not s.rpm:
                        s.rpm, old = 0.9 * c.rpm[0], None
                    if s.rpm and power:
                        s.stands = s.t + c.down
                    if s.rpm and not power:
                        s.wake(s.stands)
                        if s.t >= s.stands - 1e-6:
                            s.rpm, old = 0.0, None
                if old == (dict(s.out), dict(s.v)):
                    break
            else:
                s.log.append((s.t, 'never comes to rest'))
            state = (power, bool(c.beam) and all(map(s.real, c.beam)), tuple(pull), s.v[c.run])
            if not s.log or s.log[-1][1:] != state:
                s.log.append((s.t, *state))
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

    def since(s, i, t0, t1=1e9):
        """[(from, to)] times after t0 in which column i of the log was true."""
        L = [x for x in s.log if len(x) > 2]
        spans = [(x[0], (L[k + 1][0] if k + 1 < len(L) else s.t)) for k, x in enumerate(L) if x[i]]
        return [(max(a, t0), min(b, t1)) for a, b in spans if b > t0 + 1e-6 and a < t1 - 1e-6]


def press(p, d, s=0.5):
    p.hand[d] = True
    p.settle(p.t + s)
    p.hand[d] = False
    p.settle(p.t + 0.2)


def start(p):
    press(p, 'Reset button')
    p.settle(p.t + 1)


def networks(c, fault, base):
    """The healthy network and the one with the fault. They remember what they have worked out, so all stories of a fault share them."""
    kind, what = fault
    if kind not in ('broken', 'short'):
        return base, base
    return base, Net([w for i, w in enumerate(c.wires) if not (kind == 'broken' and i == what)], what if kind == 'short' else (), c.mi8)  # fmt: skip


def begin(c, fault, early, nets):
    p = Plant(c, fault, nets)
    p.fault_on = early
    if c.rpm:
        p.hand['Small wheel switch'] = True  # a large wheel is on: the cover of the small one is not there
    p.settle(0.5)
    if c.seen:
        press(p, 'Seen button')
    start(p)
    return p


def play(c, p, fault, demand):
    """One story after the start. Returns (broken rules, power after everything is good again and the blue button was pressed)."""
    p = p.twin(fault)
    out = []
    p.fault_on = True
    kind, d = demand
    button = c.button.get(d) or next(iter(c.button.values()), None)
    if kind == 'cover off':  # a small wheel runs fast under its cover, then somebody takes the cover off
        p.hand['Small wheel switch'] = False
        p.settle(p.t + 1)
        p.rpm = 0.8 * c.rpm[1]
    p.settle(p.t + 2.1)
    still, t0 = p.power, p.t
    most = c.coast + EXTRA_S
    if kind in ('stop', 'force', 'shutter', 'shutter hold'):
        p.hand[d] = True
    elif kind == 'way':
        p.hand |= dict.fromkeys(c.way, True)
    elif kind == 'line':  # its contactors open 1.5 s after K5
        p.hand['line'] = True
        p.settle(t0 + LINE_LATE_S)
        p.hand['line late'] = True
        if fault[0] != 'none':  # with one contact hanging the other one stops the cell
            most += LINE_LATE_S
    elif kind == 'fast':
        p.rpm, most = 1.2 * c.rpm[0], EXTRA_S
    elif kind == 'cover off':
        p.hand['Small wheel switch'], most = True, EXTRA_S
    elif kind == 'open':
        press(p, button)
    elif kind == 'hold':  # somebody holds the button from the first moment on and pulls
        p.hand[button] = True
    p.settle(t0 + most)
    if kind == 'one of two':  # the other one is shut, so the cell goes on
        p.hand[d] = True
        p.settle(p.t + most + 1)
        if not p.power:
            out.append((8, f'{d} alone stops the cell'))
        p.hand = {}
        p.settle(p.t + 1)
        start(p)
        return finish(c, p, out, t0), p.power
    if kind in ('leaf',):
        p.hand[d] = True
    elif p.power:
        out.append((1, 'power stays on') if kind not in ('open', 'hold') else (8, 'the cell does not stop'))
    opened = True
    if kind.startswith('shutter'):  # nobody touches the blue button here
        t1 = p.t
        p.hand[button] = kind == 'shutter hold'
        p.settle(t1 + c.coast + c.wait + c.down + 3)
        if p.since(1, t1 + 0.01):
            out.append((9, 'power while the shutter is open'))
        if p.since(3, t0):
            out.append((9, 'the lock opens while the shutter is open'))
        p.hand = {}
        p.settle(p.t + 2)
        if kind == 'shutter hold':
            start(p)
        return finish(c, p, out, t0), p.power
    if kind in ('open', 'hold'):
        p.settle(t0 + c.coast + c.wait + c.down + 3)
        p.hand[button] = True
        p.settle(p.t + 1)
        opened = (d if d in c.locks else c.locks[0]) in p.log[-1][3]
        if opened:
            for x in [d] if d in c.locks else [c.locks[0], d]:
                p.hand[x] = True
            p.settle(p.t + 0.7)
        p.hand[button] = False
        p.settle(p.t + 1)
    if kind == 'leaf':
        t1 = p.t
        p.settle(t1 + 5)
        if p.since(2, t1 + BEAM_S):
            out.append((6, 'the laser keeps its mains'))
        p.hand[d] = False
        p.settle(p.t + 2)
        after = p.power and p.log[-1][2]
        return finish(c, p, out, t0), after
    p.settle(
        max(p.t, t0 + most, t0 + c.line_wait if kind == 'line' else 0) + 1
    )  # so long the line keeps its doors locked
    if kind != 'line' and c.beam and p.since(2, t0 + BEAM_S):
        out.append((6, 'the laser keeps its mains'))
    wrong_state = kind in ('stop', 'force', 'line', 'way') or kind in ('open', 'hold') and opened
    t1 = p.t
    if wrong_state:  # somebody tries to start although a hatch is open or a stop button is in
        start(p)
        p.settle(p.t + 3)
        if (still or p.power) and p.since(1, t1 + 0.01):
            out.append((4, 'power comes while it must not'))
    late = [k for k in ('line', 'line late') if p.hand.get(k)]
    p.hand = {'Small wheel switch': True} if c.rpm else {}
    t2, on = p.t, p.power
    p.settle(t2 + max(12, c.down + 2 if c.rpm else 0))
    back = not on and p.since(1, t2) and not any(x[0] == 4 for x in out)
    if back and not late:
        out.append((3, 'power comes back alone'))
    start(p)
    p.settle(p.t + 1)
    if c.seen:
        if d == 'Hatch lock' and opened and p.power:
            out.append((11, 'the cell starts although nobody has looked into the hatch'))
        if not p.power:
            press(p, 'Seen button')
            start(p)
            p.settle(p.t + 1)
    if kind in ('open', 'hold') and not opened:
        out.append((8, 'the hatch stays locked'))
    return finish(c, p, out, t0), p.power and (not c.beam or p.log[-1][2])


def forgotten(c, f, two):
    """Rule 8. A contact hangs at one switch of the laser box. Its switch opens and shuts, then another one. Names the switches after which the laser has mains again."""
    if f[0] != 'contact' or not f[1][1] or f[1][0][0] not in c.leaf + c.cover:
        return []
    out, own = [], f[1][0][0]
    for other in c.leaf + c.cover:
        if other != own:
            p = begin(c, f, True, two)
            press(p, own, 1.0)
            press(p, other, 1.0)
            start(p)
            p.settle(p.t + 2)
            if p.log[-1][2]:
                out.append(other)
    return out


def finish(c, p, out, t0):
    """Rule 2 over the whole story."""
    on = p.since(1, 0)
    for a, b in p.since(3, 0):
        if any(x < b - 1e-6 and y > a + 1e-6 for x, y in on):
            out.append((2, 'a lock opens with power on'))
        elif any(y <= a + 1e-6 and a - y < c.down for x, y in on):
            out.append((2, f'a lock opens {min(a - y for x, y in on if y <= a + 1e-6):.0f} s after power and not after {c.down:.0f}'))  # fmt: skip
    out += [(0, x[1]) for x in p.log if len(x) == 2]
    if not c.locks and c.coast + EXTRA_S + c.down > c.line_wait:
        out.append((1, 'something still turns when the doors of the line open'))
    return out


def demands(c):
    D_ = [('stop', x) for x in c.stops]
    D_ += [('stop', f'{c.set[(c.set.index(c.name) + 1) % len(c.set)]} Stop button')] if len(c.set) > 1 else []
    D_ += [('line', '')] if c.line else []
    D_ += [(k, x) for x in c.shutter for k in ('shutter', 'shutter hold')]
    D_ += [('force', x) for x in c.locks + c.boards + c.cover]
    D_ += [('leaf', x) for x in c.leaf]
    D_ += [('way', ' and '.join(c.way))] + [('one of two', x) for x in c.way] if c.way else []
    if c.locks:
        D_ += [('open', x) for x in (c.boards or c.locks)] + [('hold', (c.boards or c.locks)[0])]
    if c.rpm:
        D_ += [('fast', ''), ('cover off', '')]
    return D_


def faults(c):
    F = [('none', None)]
    F += [('stuck', (k, v)) for k in c.coils for v in (True, False)]
    F += [('output', (o, True)) for o in sorted({q for _, b, i, _ in c.logic if b in ('OSSD DOUBLE', 'STATUS') for q in i.split()[: 2 if b[0] == 'O' else 1]})]  # fmt: skip
    F += [('contact', ((d, a, b), v)) for d, a, b, rest, by in c.contacts for v in (True, False)]
    F += [('sensor', (d, False)) for d in sorted({w[2] for w in c.wires if w[3] == 'out'})]
    F += [('broken', i) for i in range(len(c.wires))]
    strip = lambda d: d in ('XA', 'X0C') or d in PLUS or d in c.modules
    for i, w in enumerate(c.wires):
        if c.cables[i] != 'cabinet' and 'power X0V' not in w:
            core = (w[2], w[3]) if strip(w[0]) else (w[0], w[1])
            F.append(('short', ((core, ('X0C', '0') if c.cables[i].startswith(SCREENED) else ('X24B', '+')),)))
    for k in sorted(set(c.cables) - {'cabinet'}):
        ends = [w[2:4] if strip(w[0]) else w[0:2] for w, q in zip(c.wires, c.cables) if q == k]
        F += [('short', ((a, b),)) for a, b in itertools.combinations(ends, 2)]
    return F


def say(f, c):
    k, w = f
    if k == 'broken':
        a = c.wires[w]
        return f'wire {c.numbers[w]} broken, {a[0]}:{a[1]} to {a[2]}:{a[3]}'
    if k == 'contact':
        return f"{w[0][0]} contact {w[0][1]}-{w[0][2]} {'always closed' if w[1] else 'always open'}"
    if k == 'stuck':
        return f"{w[0]} {'does not drop out, all contacts' if w[1] else 'does not pull in'}"
    if k == 'output':
        return f'output {w[0]} stays at 24 V'
    if k == 'sensor':
        return f'{w[0]} gives no pulses'
    if k == 'short':
        a, b = w[0]
        return f'{a[0]}:{a[1]} touches {b[0]}:{b[1]}' + (' (24 V)' if b[0] == 'X24B' else ' (its earthed screen)' if b[0] == 'X0C' else '')  # fmt: skip
    return 'no fault'


def check(c, short=False, part=0, parts=1):
    """[(fault, broken rules, notes, stories, stories after which the cell started again)]"""
    R, DD, base = [], demands(c), Net(c.wires, mi8=c.mi8)
    healthy = begin(c, ('none', None), True, (base, base))
    for f in faults(c)[part::parts]:
        name, two = say(f, c), networks(c, f, base)
        broken, notes, runs, again, blue = C.Counter(), C.Counter(), 0, 0, 0
        for p in (begin(c, f, True, two), healthy):
            if not p.power:
                continue  # the fault shows itself at once: the cell does not start
            p.base, p.bad = two
            for d in DD:
                out, after = play(c, p, f, d)
                runs += 1
                again += bool(after)
                if f[0] == 'stuck' and d[0] not in (
                    ('line', 'shutter', 'one of two') if f[1][0] in c.unlock else ('leaf', 'one of two')
                ):
                    blue += bool(
                        after
                    )  # the leaf and one of two doors do not switch the contactors of the cell, and line and shutter start it without the button
                if d[0] == 'line' and after and f[0] == 'contact' and f[1][0][0].startswith('power') and f[1][1]:
                    broken[f'5: {f[1][0][0]} hangs and the cell starts again'] += 1
                for no, text in set(out):
                    (broken if no != 8 else notes)[f'{no}: {text} ({d[0]} {d[1]})' if no != 8 else text] += 1
        if f[0] == 'stuck' and f[1][1] and f[1][0] in c.power + c.unlock + c.beam and blue:
            broken[f'5: {f[1][0]} does not drop out and the cell starts again'] += 1
        for other in forgotten(c, f, two):
            broken[f'8: {f[1][0][0]} hangs, and that is forgotten when {other} opens'] += 1
        R.append((name, dict(broken), dict(notes), runs, again))
        if short and (broken or f[0] == 'none' and (again < 2 * len(DD) or notes)):
            break
    return R


def heat(rows=None, contacts=None):
    """Rule 7. Returns [(fault, True if the heaters keep their mains)] and the number of faults."""
    rows = rows or rd('Motors/electrical/wires.csv')
    K = ['Heater contactor 1', 'Heater contactor 2']
    coil = [r for r in rows if r['safety'] == 'yes' and ('temperature controllers' in r['use'] or 'thermostats' in r['use'] or r['use'] == 'coil')]  # fmt: skip
    mains = [r for r in rows if 'heater supply' in r['use'] or 'mains of' in r['use'] and r['from_device'] in K]
    end = lambda r: ((r['from_device'], r['from_terminal']), (r['to_device'], r['to_terminal']))
    limit = {}  # device with a contact that opens when its zone is too hot
    for r in coil:
        for d, t in end(r):
            if re.fullmatch(r'M\d+', d) or d.endswith('thermostat'):
                limit.setdefault(d, set()).add(t)
    dev = {r['name']: r for r in rd('Motors/electrical/devices.csv')}
    tc = {r['module']: r['device'].split()[0] for r in rd('Motors/electrical/channels.csv') if r['kind'] == 'tc'}
    zone = {d: tc.get(d) or d.split()[0] for d in limit}
    bad, n = [], 0
    F = [('none', None)] + [('welded', d) for d in limit] + [('stuck', k) for k in K]
    F += [('24 V', (r, e)) for r in coil for e in end(r) if not e[0].startswith('X')]
    for hot in sorted(set(zone.values())):
        for kind, what in F:
            n += 1
            up = {}

            def top(p):
                while up.get(p, p) != p:
                    p = up[p]
                return p

            pairs = [end(r) for r in coil]
            for d, tt in limit.items():
                if len(tt) == 2 and (zone[d] != hot or (kind, what) == ('welded', d)):
                    pairs.append(tuple((d, t) for t in sorted(tt)))
            plus = [e for p in pairs for e in p if e[0].startswith('Xlimits')]  # the comb of the fuse for these coils
            pairs += [(plus[0], e) for e in plus]
            if kind == '24 V':
                pairs.append((what[1], plus[0]))
            for a, b in pairs:
                up[top(a)] = top(b)
            on = {k: top((k, 'A1')) == top(plus[0]) or (kind, what) == ('stuck', k) for k in K}
            up.clear()
            M = [end(r) for r in mains]
            for k in K:
                if on[k]:
                    M += [((k, '1/L1'), (k, '2/T1')), ((k, '3/L2'), (k, '4/T2'))]
            for a, b in M:
                up[top(a)] = top(b)
            first = next(e for r in mains for e in end(r) if e[0].startswith('FB'))
            supply = next(e for r in mains for e in end(r) if dev.get(e[0], {}).get('kind') == 'supply')
            if top(first) == top(supply):
                text = what if isinstance(what, str) else f'{what[1][0]}:{what[1][1]}' if what else ''
                bad.append(f'{hot} too hot, {kind} {text}')
    return bad, n


def wrong():
    """[(what is wrong, cell, change)]. Every one of them must be noticed."""

    def logic(name, **k):
        def f(c):
            assert any(r[0] == name for r in c.logic), name
            c.logic = [(a, b, k.get('inputs', i), k.get('value', v)) if a == name else (a, b, i, v) for a, b, i, v in c.logic]  # fmt: skip

        return f

    def swap(old, new):
        def f(c):
            assert any(old in (w[:2], w[2:]) for w in c.wires), old
            c.wires = [tuple(x for e in (w[:2], w[2:]) for x in (new if e == old else e)) for w in c.wires]

        return f

    def direct(a, b):  # the way of the current of the solenoids no longer over the contacts of the contactors
        def f(c):
            old = [w for w in c.wires if w[:2] == (a, '22') and w[2] == b]
            assert old
            c.wires = [('X24B', '+', *w[2:]) if w in old else w for w in c.wires]

        return f

    def both(*F):
        def f(c):
            for g in F:
                g(c)

        return f

    def cables(old, new):
        def f(c):
            assert any(k.startswith(old) for k in c.cables)
            c.cables = [k.replace(old, new) for k in c.cables]

        return f

    def closed(device):  # its contacts are bridged
        def f(c):
            for d, a, b, rest, by in c.contacts:
                if d == device:
                    c.wires.append((d, a, d, b))
                    c.cables.append('cabinet')
                    c.numbers.append('bridge')

        return f

    def one_row(c):  # the drawer in one row with the cover, no inputs of its own
        cover, drawer = 'Laser cover switch', 'Scrap drawer switch'
        keep = [w for w in c.wires if drawer not in w]
        for a, b in (('11', '12'), ('21', '22')):
            last = next(w[2:] for w in keep if w[:2] == (cover, b))
            i, w = next((i, w) for i, w in enumerate(keep) if w[:2] == last)
            keep[i] = (*last, drawer, a)
            keep.append((drawer, b, *w[2:]))
        c.wires, c.cables, c.numbers = keep, ['cabinet'] * len(keep), ['?'] * len(keep)
        c.logic = [(a, b, ' '.join(x for x in i.split() if x != 'M_SCRAPDRAWER'), v) for a, b, i, v in c.logic if a != 'M_SCRAPDRAWER']  # fmt: skip

    return [
        ('solenoid not fed over the contactors, and its relays without a delay', 'Gauge', both(direct('K42', 'XA'), logic('G_STILL', value='0.1'))),  # fmt: skip
        ('lock relays do not ask whether power is off', 'Gauge', logic('G_FREE', inputs='G_ASK')),
        ('both contactors on one output', 'Gauge', swap(('A13', '6'), ('A13', '5'))),
        ('both channels of the lock on the same contact', 'Mill', lambda c: c.wires.__setitem__(slice(None), [w if w[2:] != ('A11', '18') else (*next(q[:2] for q in c.wires if q[2:] == ('A11', '17')), 'A11', '18') for w in c.wires])),  # fmt: skip
        ('no feedback of the contactors', 'Lathe', logic('L_KF', value='999')),
        ('no feedback of the laser contactors', 'Motors', logic('M_LF', value='999')),
        ('starts without the blue button', 'Mill', logic('F_RUN', inputs='F_OK LINE')),
        ('power goes ten seconds late', 'Motors', logic('M_POWER', value='10')),
        ('solenoid in a cable without a screen', 'Mill', cables('WY', 'WZ')),
        ('the cell does not ask the line', 'Motors', logic('M_RUN', inputs='M_RST')),
        ('nobody watches the two signals of the line', 'Gauge', logic('LATE', value='999')),
        ('the leaf does not switch the laser off', 'Motors', logic('M_BEAM', inputs='M_RUN M_LASERCOVER M_SCRAPDRAWER')),
        ('the cover does not switch the laser off', 'Motors', closed('Laser cover switch')),
        ('the scrap drawer does not switch the laser off', 'Motors', closed('Scrap drawer switch')),
        ('after the scrap drawer the laser needs no blue button', 'Motors', lambda c: logic('M_OK', inputs=next(r[2] for r in c.logic if r[0] == 'M_OK').replace(' M_SCRAPDRAWER', ''))(c)),  # fmt: skip
        ('drawer and cover in one row', 'Motors', one_row),
        ('limit of the small wheel for the large one', 'Lathe', logic('L_SPEED', value='17600/17600')),
        ('a wheel that is too fast keeps power for the time of a soft stop', 'Lathe', logic('L_POWER', inputs='L_COAST')),  # fmt: skip
        ('no wait and no standstill before the lock', 'Lathe', both(logic('L_FREE', inputs='L_STILL L_ASK L_GOOD'), logic('L_STILL', value='5'))),  # fmt: skip
        ('one hatch of the gauge cell bridged', 'Gauge', closed('Contact board 3')),
        ('second channel of the hatches bridged', 'Gauge', lambda c: (c.wires.append(('A12', '16', 'A12', '24')), c.cables.append('cabinet'), c.numbers.append('bridge'))),  # fmt: skip
        ('the lift does not ask the shutter', 'Lift', logic('T_RUN', inputs='T_RST ES')),
        ('the door of the lift opens while the shutter is open', 'Lift', logic('T_FREE', inputs='T_STILL T_ASK T_GOOD')),
        ('the lift goes on with an open door', 'Lift', closed('Axis lift door lock')),
        ('no feedback of the contactors of the lift', 'Lift', logic('T_KF', value='999')),
        ('one contact of the shutter does not count', 'Lift', closed('Shutter switch')),
        ('the axis cell does not ask the way to the lift', 'Axis', logic('A_OK', inputs='ES A_HATCH A11:20')),
        ('the axis cell only asks the shutter', 'Axis', logic('A_WAY', inputs='T_SHUTTER')),
        ('its own hatch counts as the way to the lift', 'Axis', logic('A_WAY', inputs='T_SHUTTER A_HATCH')),
        ('the way to the lift needs no blue button', 'Axis', both(logic('A_OK', inputs='ES A_HATCH A11:20'), logic('A_RUN', inputs='A_RST ES A_WAY'))),  # fmt: skip
        ('the lock of the axis cell opens while a motor may still turn', 'Axis', logic('A_STILL', value='0.5')),
        ('the axis cell believes that the door of the lift is always shut', 'Axis', closed('Axis lift door lock')),
        ('the axis cell goes on with an open hatch', 'Axis', closed('Hatch lock')),
        ('no feedback of the contactors of the axis cell', 'Axis', logic('A_KF', value='999')),
        ('the hatch of the axis cell opens with power on', 'Axis', logic('A_FREE', inputs='A_ASK')),
        ('the second stop button of the long mill does nothing', 'LongMill', closed('LongMill Stop button 2')),
        ('the long mill goes on with an open door', 'LongMill', closed('Door 2 lock')),
        ('the doors of the long mill open with power on', 'LongMill', logic('B_FREE', inputs='B_ASK')),
        ('no feedback of the contactors of the long mill', 'LongMill', logic('B_KF', value='999')),
        ('nobody has to look into the hatch of the long mill', 'LongMill', logic('B_OK', inputs='ES B_HATCH B_DOOR1 B_DOOR2 A11:6')),
        ('the doors of the long mill open while the spindle turns', 'LongMill', logic('B_STILL', value='5')),
        ('one speed sensor feeds both inputs', 'Lathe', lambda c: c.wires.__setitem__(slice(None), [w if w[:2] != ('A14', '11') else ('A14', '11', 'Wheel speed sensor 1', 'out') for w in c.wires])),  # fmt: skip
    ]


def run(args):
    name, part = args
    return check(Circuit(name), False, part, JOBS)


def try_wrong(i):
    text, cell, change = wrong()[i]
    c = Circuit(cell)
    change(c)
    c.refresh()
    R = check(c, short=True)
    hit = next((f'{r[0]}: {next(iter(r[1]))}' for r in R if r[1]), None)
    if not hit and (R[0][4] < 2 * len(demands(c)) or R[0][2]):
        hit = 'the circuit without a fault does not work'
    return text, cell, hit


def main():
    if '--test' in sys.argv:
        with cf.ProcessPoolExecutor(JOBS) as ex:
            found = list(ex.map(try_wrong, range(len(wrong()))))
        rows = rd('Motors/electrical/wires.csv')
        tcs = next(r for r in rows if r['to_device'] == 'Heater contactor 1' and r['to_terminal'] == 'A1')
        for r in rows:
            if r['to_device'] == 'Heater contactor 2' and r['to_terminal'] == 'A1':
                r['from_device'], r['from_terminal'] = tcs['from_device'], tcs['from_terminal']
        bad, _ = heat(rows)
        found.append(('both heater contactors on the same limits', 'Motors', bad[0] if bad else None))
        for text, cell, hit in found:
            print(f'{cell}, {text}:', hit or 'NOT NOTICED')
        n = sum(bool(h) for _, _, h in found)
        print(f'{n} of {len(found)} wrong circuits noticed')
        return n < len(found)
    fail = False
    with cf.ProcessPoolExecutor(JOBS) as ex:
        P = list(ex.map(run, [(c, i) for c in CELLS for i in range(JOBS)]))
    for k, name in enumerate(CELLS):
        Q = P[k * JOBS : (k + 1) * JOBS]
        R = [Q[i % JOBS][i // JOBS] for i in range(sum(map(len, Q)))]
        bad = [(n, list(b)) for n, b, *_ in R if b]
        fine = R[0][3] == R[0][4] == 2 * len(demands(Circuit(name))) and not R[0][2]
        hidden = [r for r in R[1:] if r[3] > 0 and r[4] == r[3] and not r[2]]
        f = io.StringIO()
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['fault', 'dangerous', 'other_effect', 'noticed'])
        for n, b, o, runs, again in R[1:]:
            seen = 'at the next start'
            if not runs:
                seen = 'at once, the cell does not start'
            elif again == runs and not o:
                seen = 'only by the yearly test of every contact'
            elif again:
                seen = 'when this part is used next'
            w.writerow([n, '; '.join(sorted(b)) or 'no', '; '.join(sorted(o)), seen])
        path = D / name / 'electrical/faults.csv'
        if '--write' in sys.argv:
            path.write_text(f.getvalue(), encoding='utf-8', newline='\n')
        elif not path.exists() or path.read_text(encoding='utf-8') != f.getvalue():
            print(f'{name}: faults.csv is old, run this with --write')
            fail = True
        for n, b in bad[:20]:
            print('DANGER', name, n, '|', '; '.join(b[:3]))
        print(f'{name}: {len(R) - 1} single faults, {sum(r[3] for r in R)} stories, without a fault {"all right" if fine else "WRONG " + str(R[0])} | dangerous faults {len(bad)} | faults that only the yearly test shows {len(hidden)}')  # fmt: skip
        fail |= bool(bad) or not fine
    bad, n = heat()
    print(f'Heaters: {n} cases with a zone too hot and one part that hangs | heaters keep their mains {len(bad)}')
    for b in bad:
        print('DANGER Motors', b)
    return fail or bool(bad)


if __name__ == '__main__':
    sys.exit(main())
