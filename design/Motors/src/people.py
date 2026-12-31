"""How often the motor cell needs a person, for how long, and how many days a set of motors takes with somebody there for 24, 16 or 8 hours a day: data/people.csv.

python design/Motors/src/people.py           plays the set and writes the table, some minutes
python design/Motors/src/people.py --check   plays one row again and compares

It plays all motors through the stations by the rule of the control program, design/Control/shop.py: the stations work until nothing can go on without a person, then the cell asks once
for everything that waits. Before the door opens all work ends. Only the cutter rests between two sheets, and a stator below 60 °C stays on its block. The person stays while the next thing
is less than five minutes away. The model motormaking of verify/ plays the same, and both have to agree. design/src/first_days.py plays the motors of the first line with it.

The times of the stations are calculated from data/moves.csv and inputs/process.csv. The minutes of a person are assumptions, nobody has timed one.
"""

import collections as C
import math
import sys

from kit import table, write

f = float
P = {r['name']: f(r['value']) for r in table('inputs/process.csv')}
AXES = {r['axis']: r for r in table('data/axes.csv')}
COOL = {r['motor']: (f(r['hot_s']), f(r['seconds'])) for r in table('data/cooling.csv')}
STEEL = 7.65e-6 * 1e9 * 460.0  # J/m3K, as in motormaking.rs
FILL = 0.96  # of a stack is steel
NEVER = math.inf
MOVES = C.defaultdict(list)
for r_ in table('data/moves.csv'):
    MOVES[r_['motor']].append(r_)
HEAD = {r['motor']: f(r['head']) for r in table('data/pieces.csv') if r['piece'] == 'wound'}

NEW, CUT, FOIL, BOND, COAT, BLOCK, TABLE, CLAWS, WIND, ROUND, PRESS, PORT, CAPS, CARRY, JOIN, TEST, OUT, SMALL, CLEAR = range(19)
NOBODY, INSIDE, AT_PORT = range(3)
# from which station the piece comes, where it goes, what has to be over, what has to have begun, who does something first
STEPS = {
    NEW: (None, None, (), (), INSIDE),  # needle, wheels, rings and strip of a new kind
    CUT: (None, 'cut', (NEW,), (), NOBODY),
    FOIL: ('cut', 'cut', (CUT,), (), INSIDE),
    BOND: ('cut', 'press', (FOIL,), (), NOBODY),
    COAT: ('press', 'coat', (BOND,), (), NOBODY),
    BLOCK: ('coat', 'block', (COAT,), (), NOBODY),
    TABLE: ('block', 'grind', (BLOCK,), (), NOBODY),
    CLAWS: ('grind', 'grind', (TABLE,), (), INSIDE),
    WIND: ('grind', 'wind', (CLAWS,), (), INSIDE),
    ROUND: (None, 'grind', (WIND,), (), NOBODY),
    PRESS: ('cut', 'press', (FOIL,), (COAT,), NOBODY),
    PORT: ('press', 'port', (PRESS,), (), NOBODY),
    CAPS: ('port', None, (PORT,), (), AT_PORT),
    CARRY: ('wind', 'join', (WIND, CAPS), (), NOBODY),
    JOIN: ('join', 'join', (CARRY, ROUND), (), INSIDE),
    TEST: ('join', 'test', (JOIN,), (), INSIDE),
    OUT: ('test', None, (TEST,), (), INSIDE),
    SMALL: ('wind', 'port', (WIND, PORT), (), NOBODY),
    CLEAR: ('port', None, (SMALL,), (), AT_PORT),
}
JOINED = (NEW, CUT, FOIL, BOND, COAT, BLOCK, TABLE, CLAWS, WIND, ROUND, PRESS, PORT, CAPS, CARRY, JOIN, TEST, OUT)
SINGLE = (NEW, CUT, FOIL, BOND, COAT, BLOCK, TABLE, CLAWS, WIND, PRESS, PORT, SMALL, CLEAR)  # a person puts these together
BY_HAND = {BOND, COAT, BLOCK, TABLE, PRESS, PORT, CAPS, CARRY, SMALL}


def seconds(way, v, a):
    return 2 * math.sqrt(way / a) if way < v * v / a else way / v + v / a


def pace(axis):
    return f(AXES[axis]['speed']), f(AXES[axis]['accel'])


def cores():
    """The stators and rotors that the cell cuts: sizes in mm, turns, cups."""
    out = {}
    for r in table('inputs/step_motors.csv'):
        g = lambda k: f(r[k])  # noqa: B023
        out[r['motor']] = dict(half=g('half'), stack=g('units') * (2 * g('cap') + g('apart')), bore=g('rotor') + g('gap'), rotor=g('rotor'), slots=8.0, bottom=g('half') - g('yoke'), lip=g('rotor') + g('gap') + g('deep') + g('shoe'), tooth=g('pole'), round=False, turns=8 * g('turns'), row=r, cups=int(2 * g('units')), cup=g('cap'))  # fmt: skip
    for r in table('inputs/magnet_motors.csv'):
        g = lambda k: f(r[k])  # noqa: B023
        out[r['motor']] = dict(half=g('half'), stack=g('stack'), bore=g('bore'), rotor=g('flat') - g('magnet'), slots=g('slots'), bottom=g('half') - g('yoke'), lip=g('bore') + g('tip'), tooth=g('tooth'), round=True, turns=g('slots') * g('turns'), row=r, cups=1, cup=0.0)  # fmt: skip
    return out


def lines(c):
    """Lengths that the laser cuts for one sheet of the stator and one of the rotor."""
    row, ring = c['row'], lambda r: [2 * math.pi * r / 8] * 8
    stator = ring(c['half']) if c['round'] else [2 * c['half']] * 4
    arc = lambda r: 2 * math.pi * r / c['slots'] - c['tooth']
    side = c['bottom'] - c['lip']
    stator += [side, side, arc(c['bottom']), arc(c['lip']) / 3, arc(c['lip']) / 3, *[c['lip'] - c['bore']] * 2] * int(c['slots'])
    if c['round']:
        n = f(row['poles']) * f(row['split'])
        stator += [2 * math.pi * c['bore'] / c['slots'] * 0.8] * int(c['slots'])
        rotor = [2 * c['rotor'] * math.tan(math.pi / n)] * int(n)
    else:
        a, b, deep = 8 * f(row['per_pole']), f(row['pairs']), f(row['deep'])
        wide = 2 * math.pi * c['bore'] / b / 2
        stator += [wide] * int(2 * a) + [deep] * int(2 * a)
        rotor = [wide] * int(2 * b) + [deep] * int(2 * b)
    return stator + [2.5] * 16, rotor + ring(f(row['shaft']) / 2)


def sheets(c):
    """Sheets of the stator and of the rotor, as design/Control/jobs.py counts them."""
    n = math.floor(c['stack'] * FILL / P['sheet'] + 0.5)
    if c['cups'] < 2:
        return n, n
    one = P['sheet'] / FILL
    return n, min(max(math.floor(c['cup'] / one - 0.5) + 1, 1) * c['cups'], n)


def timing(name):
    """Seconds that the moves of one program take, for each station and for the hand."""
    at, out = {n: f(a['home']) for n, a in AXES.items()}, C.Counter()
    for r in MOVES.get(name, ()):
        to = [(q.split('=')[0], f(q.split('=')[1])) for q in r['to'].split(';') if '=' in q]
        t = max((seconds(abs(v - at[n]), *pace(n)) for n, v in to), default=0.0)
        at.update((n, 0.0 if n == 'Cut feed' else v) for n, v in to)
        out['runner' if any(n.startswith('Runner') for n, _ in to) else r['station']] += t
    return out


def work(name, c):
    """Seconds of each step for one motor of this core, without the person."""
    k = name + 'B' if name + 'B' in MOVES else name
    t, L = timing(k), MOVES[k]
    v = min(pace('Cut Y')[0], P['laser_W'] / (P['cut_energy'] * P['sheet'] * P['kerf']))
    each = t['cut'] / sum(r['what'] == 'strip moves on' for r in L) + 4 * P['pierce_s'] + P['sheet_wait_s']
    n, m = sheets(c)
    whole, core = (sum(seconds(l, v, pace('Cut Y')[1]) for l in x) + each for x in lines(c))
    left = (P['plate_C'] - P['bond_C']) / (P['plate_C'] - 25)
    press = (c['stack'] / 2000) ** 2 / (P['through_W_mK'] / STEEL) * 4 / math.pi**2 * math.log(4 / math.pi / left) + P['bond_hold_s'] + t['press'] / 2  # fmt: skip
    wheel = lambda r: 2 * math.pi * r * c['stack'] * P['grind_stock'] / P['grind_mm3_s'] + t['grind']
    turn = 2 * seconds(c['stack'] + 2 * HEAD[k] + 4, *pace('Wind Z')) + 2 * seconds(360 / c['slots'], *pace('Wind C'))
    ways = sum(r['act'] in ('take', 'put') for r in L) / 2
    s = {
        CUT: n * whole + m * core,
        BOND: press,
        COAT: P['dip_s'] + P['cure_s'] + t['coat'] + t['strip'],
        BLOCK: COOL[name][1],
        CLAWS: wheel(c['bore']),
        WIND: c['turns'] * turn + c['slots'] * 6 + t['wind'],
        ROUND: wheel(c['rotor']),
        PRESS: press,
        JOIN: t['join'] + P['glue_s'],
        TEST: P['test_s'] + t['test'] + timing('test ' + name)['test'],
    }
    return dict(s=s, hand=t['runner'] / ways, hot=COOL[name][0], cups=c['cups'], joined=any(r['what'] == 'driver over a screw' for r in L))  # fmt: skip


WORK = {k: work(k, c) for k, c in cores().items()}


def core_of(made):
    n = made.replace('A15', 'M15')
    return n if n in WORK else next(k for k in WORK if len(n) == len(k) + 1 and n.startswith(k))


def in_order(count):
    """[(core, kind)] for {kind: pieces}: first the small motors, then those that the cell joins, one kind after the other. With the ones that take the place of scrap."""
    kinds = [k for k, n in count.items() if n]
    first = list(dict.fromkeys(core_of(k) for k in kinds))
    jobs = [(core_of(k), k) for k in kinds for _ in range(int(count[k]))]
    key = lambda j: (WORK[j[0]]['joined'], first.index(j[0]), kinds.index(j[1]))
    jobs.sort(key=key)
    more = math.ceil(len(jobs) * P['scrap'])
    return sorted(jobs + jobs[:: max(len(jobs) // more, 1)][:more], key=key) if jobs else []


def play(jobs, there=24.0, runs=24.0, together=True, first=False):
    """Plays these motors. there: hours of the day with somebody who comes. runs: hours of the day in which the cell may work, less than 24 while people build inside the same guard.
    together: one coming for everything that waits. first: no rotor is in hand, so one of each kind is made before all others, and its glue sets while the small motors are made."""
    day = runs * P['hours_a_day'] / 24 * 3600
    awake = day * min(there, runs) / runs  # refilling and cleaning take the same share of all hours
    at_once, n = int(P['at_once']), len(jobs)
    W = [WORK[c] for c, _ in jobs]
    ops = [JOINED if w['joined'] else SINGLE for w in W]
    task = P['visit_s'] - P['door_s']
    does = {NEW: P['new_kind_s'], CLAWS: P['grind_hand_s'], CAPS: P['port_s'], CLEAR: P['port_s'], OUT: P['port_s']}
    end, on = [dict.fromkeys(o, NEVER) for o in ops], {}
    t = hand = stands = dry = 0.0
    low, came, last, comes, opens = 0, None, 0.0, [], 0
    if first:
        for c in dict.fromkeys(j for j in jobs if WORK[j[0]]['joined']):
            w = WORK[c[0]]
            t += w['s'][CUT] / 2 + w['s'][PRESS] + 2 * w['hand'] + P['visit_s'] + P['new_kind_s']
        dry = t + P['rotor_glue_h'] / 24 * day

    def who(k, o):
        if o == FOIL and W[k]['cups'] < 2 or o == NEW and k and jobs[k] == jobs[k - 1]:
            return NOBODY
        return STEPS[o][4]

    def may(k, o):
        _, to, over, begun, _ = STEPS[o]
        e = end[k]
        if e[o] < NEVER or any(e[x] > t for x in over) or any(e[x] == NEVER for x in begun):
            return False
        if o == NEW:
            return k == low or jobs[k] == jobs[k - 1] and end[k - 1][CUT] < NEVER
        if o == JOIN and dry > t or to and on.get(to, k) != k or o == TABLE and 'grind' in on:
            return False
        if not k:
            return True
        b, w = end[k - 1], W[k - 1]
        if b.get(o, 0.0) == NEVER or o in (CUT, BOND) and b[PRESS] == NEVER:
            return False
        if o != BOND:
            return True
        # no stack waits hot: it goes into the press when the oven and the block will be free for it
        coated = b[COAT] if b[COAT] < NEVER else t + w['s'][COAT]
        left = b[BLOCK] - t if b[BLOCK] < NEVER else max(coated - t, 0.0) + w['s'][BLOCK]
        return left <= W[k]['s'][BOND] + W[k]['s'][COAT] + 2 * W[k]['hand']

    def go(k, o, at):
        nonlocal hand
        a, b, *_ = STEPS[o]
        if a and a != b and o != BOND:  # the stator leaves the rotor in the cutter
            on.pop(a, None)
        if o == JOIN and on.get('grind') == k:  # the person takes the ground rotor along
            del on['grind']
        if b:
            on[b] = k
        if o in BY_HAND:
            at = hand = max(hand, at) + W[k]['hand']
        end[k][o] = at + W[k]['s'].get(o, 0.0)

    def rests(k, o):
        return o == CUT or o == BLOCK and t >= end[k][o] - W[k]['s'][o] + W[k]['hot']

    while low < n:
        now = range(low, min(n, low + at_once))
        if t >= stands:
            moved = False
            for k in now:
                for o in ops[k]:
                    if (t >= hand or o not in BY_HAND) and who(k, o) == NOBODY and may(k, o):
                        go(k, o, t)
                        moved = True
            if moved:
                continue
            asks = [(k, o) for k in now for o in ops[k] if who(k, o) != NOBODY and may(k, o)]
            doors, port = ([q for q in asks if who(*q) == w] for w in (INSIDE, AT_PORT))
            run = [(k, o) for k in now for o in ops[k] if t < end[k][o] < NEVER]
            work_ = [end[k][o] - t for k, o in run if not rests(k, o)]
            quiet, somebody = t >= hand and not work_, t % day < awake
            if somebody and asks and (quiet or port and (came is not None and t >= hand or not together and not doors)):
                if came is None:
                    came = [t, 0]
                do = doors if quiet and doors else port[:1]
                do = do if together else do[:1]
                over = t + sum(does.get(o, task) for _, o in do)
                if who(*do[0]) == INSIDE:
                    over += P['door_s']
                    opens += 1
                    for k in now:  # the cutter rests
                        if t < end[k][CUT] < NEVER:
                            end[k][CUT] += over - t
                    stands = over
                came[1] += len(do)
                for q in do:
                    go(*q, over)
                t = last = over
                continue
            if came is not None:
                leads = [end[k][o] - t for k, o in run if any(who(k, x) != NOBODY and o in STEPS[x][2] for x in ops[k])]
                stay = P['stay_s']
                if not somebody or not asks and min(leads, default=NEVER) > stay or asks and (max(work_, default=0.0) > stay):  # fmt: skip
                    comes.append(((last - came[0]) / 60, came[1]))
                    came = None
        was = low
        while low < n and end[low][ops[low][-1]] <= t:
            low += 1
        if low == was:
            t += 20.0
    days, v = t / day, max(len(comes), 1)
    return dict(motors=n, days=round(days, 1), visits_a_day=round(len(comes) / days, 1), minutes=round(sum(m for m, _ in comes) / v, 1), things=round(sum(s for _, s in comes) / v, 1), openings_a_day=round(opens / days, 1))  # fmt: skip


def a_set():
    count = C.Counter()
    for r in table('inputs/replaces.csv'):
        count[r['made']] += int(f(r['pieces']))
    return in_order(count)


CASES = [(there, together, first) for first in (False, True) for there in (24, 16, 8) for together in (False, True) if together or not first]


def row(case, jobs):
    there, together, first = case
    return dict(set='first' if first else 'later', hours_with_a_person=there, asks='for all at once' if together else 'for each thing alone') | play(jobs, there, together=together, first=first)  # fmt: skip


def main():
    jobs = a_set()
    if '--check' in sys.argv:
        old, i = table('data/people.csv'), CASES.index((24, True, False))
        new = {k: str(v) for k, v in row(CASES[i], jobs).items()}
        print('data/people.csv is', 'the newest' if old[i] == new else f'old: {new}')
        return old[i] != new
    rows = []
    for c in CASES:
        rows.append(row(c, jobs))
        print(*rows[-1].values(), flush=True)
    write('data/people.csv', rows)
    return 0


if __name__ == '__main__':
    sys.exit(main())
