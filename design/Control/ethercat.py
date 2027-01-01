"""The motor drives on one EtherCAT line, after the public standard CiA 402: cyclic synchronous position (mode 8), one new target every 4 ms.
Two kinds: the step drive CL57E-4A for four motors (names D1-03.1 to D1-03.4) and the A6-EC servo (one motor, name without a point).
The step drive follows its maker's manual (Xin Lichuan, OL57E-4A/CL57E-4A, https://en.xlichuan.com/product-xq/202.html): the objects of motor n lie 0x800 x n higher; two groups of process data each way with 12 entries at most;
the home switch is input 1 and shows as bit 2 of 60FDh; pulses per turn, current and brake output have to be set, because their values from the factory do not fit.
The manual contradicts itself about the pulses per turn from the factory (10000 or 4000) and names the brake as a use of the output only in the table of its PC program. So: to be confirmed on the first drive.
The manual of the servo could not be read. To be confirmed on the first servo: that it takes the same process data and a 4 ms cycle, and works its brake output by itself.
A servo that drives a pump gets a speed instead of a place: mode 9, object 60FFh, in counts a second. That this one takes it, and in this unit, is also open. The speed it really has
is taken from its places, so a wrong unit stops the job and does no harm. Our own step drive D4 can also say its torque (6077h). The CL57E-4A has no such object:
its manual lists only the position error, and how that follows the force has to be measured on the bench.

Step motors have an encoder that only counts, and a stop takes the 48 V away from the drives too. So the program remembers where each axis stood, takes that as its place when the power returns,
and before the next job drives slowly over the home switch of the axis to correct it (runtime.py, reference). Each later pass over the switch is a free check that no step was lost.
"""

import csv, struct, math, pathlib, threading, time
import track

CYCLE = 0.004
LET_GO = 0.1  # s without data after which a drive lets go by itself: how the chips of this bus are delivered. To be confirmed on the first drive
RX, TX = (
    '<Hi',
    '<HiHI',
)  # for one motor. To the drive: control word, target. From it: status word, position, error, inputs
BOOT = (
    4.0  # s from power to the first try to set the line up, assumed. Drives that need longer are asked again every 2 s
)
SHORT = 400  # microseconds that the library waits for data from one side when the other one is open. With 2000 a round would last longer than CYCLE
HOP = 1000  # ns from one drive to the next, assumed. It only sets how even the clocks of the drives run
AGAIN = 2.0
MAP = {0x1600: (0x60400010, 0x607A0020), 0x1A00: (0x60410010, 0x60640020, 0x603F0010, 0x60FD0020)}
SPEED, TORQUE = 0x60FF0020, 0x60770010  # instead of the place, and behind the other four
TURNS = 131072  # counts of one turn of the servo
ENTRIES = 12  # most entries in one group of process data
HOME = 4  # bit 2 of 60FDh
TURN = 4000  # counts of the encoder and pulses for one turn of a step motor
AMP = {
    'CS-42': 2500,
    'CS-42S': 2200,  # 1.5 times the torque of the belts of N01, N17 and N18. Its windings may take 2.8 A together
    'CS-42P': 1000,
    'CS-57': 5000,
    'CS-57S': 5600,  # the same for the press of N07: may take 7.1 A
    'CS-20H': 600,
    '17LS13': 400,
    '17HS19E': 1000,
}  # mA, src/drives.py. The last two are the sled and the press of N22, half of what its motor stands
BLIND = {'CS-20H', '17LS13', 'M20'}  # no encoder: runs in open loop
STEP_DRIVE = (
    'CL57E-4A'  # what stands in the cabinets. 'EST60X2' (two motors) is the second source, see Papers/Step_drive.md
)
PLACES = {'CL57E-4A': 4, 'EST60X2': 2}  # motors on one step drive
OURS = (
    0,
    0x44340001,
)  # maker and product that our own step drive D4 gives, electronics/D4/esi.py. The numbers of the bought drives are not known yet
SLIP = 0.5  # mm or degrees: a home switch met further from its place than this means lost steps
DARK = 0.5  # s that an axis may stand at home while its home switch is off
OUT_MM, OUT_DEG = (
    1.5,
    12.0,
)  # how far an axis goes past the place where its home switch comes on before it returns over it, see swing()


def layout(names, places=None):
    """Names in the order of the line, one list for every drive. A step drive always has all its places, None where no motor is connected.
    With the drive for two motors, places 1 and 2 of a group are one drive, 3 and 4 the next. A drive without any motor is not fitted.
    """
    places = places or PLACES[STEP_DRIVE]
    G = {}
    for n in sorted(names):
        u, _, k = n.partition('.')
        g = G.setdefault(u, [None] * (4 if k else 1))
        g[int(k) - 1 if k else 0] = n
    return [
        g[i : i + places] for g in G.values() for i in range(0, len(g), places) if len(g) == 1 or any(g[i : i + places])
    ]


def listed():
    """All drives of the factory by name, from the drive list."""
    f = pathlib.Path(__file__).resolve().parents[1] / 'Electrical/drives.csv'
    import modules

    more = modules.rows(modules.present(), 'drives')
    return {r['drive']: r for r in [*csv.DictReader(open(f, encoding='utf-8-sig', newline='')), *more]}


def numbers(every=None):
    """The number that each drive carries in its memory: its place on the full line of the study, 1 for the first. A shorter line leaves numbers out, so a machine that is added later changes none."""
    return {next(filter(None, u)).partition('.')[0]: i + 1 for i, u in enumerate(layout(every or listed()))}


def name_of(unit):
    return next(filter(None, unit)).partition('.')[0]


def makes():
    """Which drive really stands at each place: the bought one or our own D4. From the lists of the first line, because the study knows only the bought one."""
    f = pathlib.Path(__file__).resolve().parents[1] / 'FirstLine/Electrical/drives.csv'
    return {r['drive'].partition('.')[0]: r['board'] for r in csv.DictReader(open(f, encoding='utf-8-sig', newline=''))}


def hangs(names):
    """Axes of these motors that can fall. A brake alone says nothing: a level axis has one too, so that a hand cannot push it."""
    f = pathlib.Path(__file__).resolve().parents[1] / 'data/axes.csv'
    up = {r['axis'] for r in csv.DictReader(open(f, encoding='utf-8-sig', newline='')) if r['dir'] == 'z'}
    L = listed()
    return sorted({L[n]['axis'] for n in names if n in L and L[n]['axis'] in up})


def step_cl57e(must, may, o, r):
    """One motor of the first source, after the manual of Xin Lichuan."""
    must(0x2301 + o, 0, 1 if r['motor'] in BLIND else 2, 2)  # open or closed loop
    must(0x2302 + o, 0, TURN, 2)
    must(0x2303 + o, 0, r.get('mA') or AMP[r['motor']], 2)
    may(0x230D + o, 0, TURN // 2, 2)  # largest lag: half a turn
    [must(0x2510 + i + o, 0, 1 if i == 0 else 0, 2) for i in range(4)]  # input 1 is the home switch, no other
    must(0x2403 + o, 0, int(r['brake'] == 'yes'), 2)
    if r['brake'] == 'yes':
        may(0x2520 + o, 0, 4, 2)  # output 1 is the brake: code 4 stands only in the table of the PC program


def step_est60x2(must, may, o, r):
    """One motor of the second source, after the Rtelligent manual V2.02. The brake has its own terminal, which the drive works by itself."""
    must(0x2011 + o, 0, 0 if r['motor'] in BLIND else 1, 2)  # open or closed loop
    must(0x2057 + o, 0, 1, 2)  # take the pulses per turn from the next object, also in closed loop
    must(0x2001 + o, 0, TURN, 2)
    must(0x2000 + o, 0, r.get('mA') or AMP[r['motor']], 2)
    may(0x2022 + o, 0, TURN // 2, 2)  # largest lag: half a turn
    [must(0x2007 + o, i, 3 if i == 1 else 0, 2) for i in (1, 2, 3, 4)]  # input 1 is the home switch, no other


STEP = {'CL57E-4A': step_cl57e, 'EST60X2': step_est60x2}


def runs(name, facts):
    """True when this drive keeps a speed and no place."""
    return bool(name and facts) and facts.get(name, {}).get('task') == 'speed'


def says(unit, facts):
    """True when the program needs the torque of a motor on this drive. Then all its motors send it, so that the list stays regular."""
    return bool(facts) and any(facts.get(n, {}).get('torque') for n in unit if n)


def setup(must, may, unit, facts, make=None):
    """Orders for one drive before it may run. must and may(index, sub, value, bytes): the second may be refused, it only makes things better.
    unit: names of its motors. facts: rows of the drive list."""
    n = len(unit)
    spin = n == 1 and runs(unit[0], facts)
    for sm, pdo in ((0x1C12, 0x1600), (0x1C13, 0x1A00)):
        must(sm, 0, 0, 1)
        M = MAP[pdo]
        if pdo == 0x1600 and spin:
            M = M[0], SPEED
        if pdo == 0x1A00 and says(unit, facts):
            M = *M, TORQUE
        E = [v + 0x8000000 * k for k in range(n) for v in M]
        size = ENTRIES // len(M) * len(M)  # whole motors only
        if len(E) <= ENTRIES:
            G = [E]
        else:
            half = -(-n // 2) * len(M)
            G = [E[:half], E[half:]]
        assert all(len(g) <= size for g in G)
        for i, g in enumerate(G):
            must(pdo + i, 0, 0, 1)
            [must(pdo + i, k + 1, v, 4) for k, v in enumerate(g)]
            must(pdo + i, 0, len(g), 1)
            must(sm, i + 1, pdo + i, 2)
        must(sm, 0, len(G), 1)
    for k, name in enumerate(unit):
        o = 0x800 * k
        must(0x6060 + o, 0, 9 if spin else 8, 1)
        may(0x60C2 + o, 1, 4, 1)
        may(0x60C2 + o, 2, -3, 1)  # cycle 4 ms, where the drive wants to be told
        r = facts.get(name)
        if n == 1:
            may(
                0x6072, 0, 1300, 2
            )  # servo: largest torque in 0.1 % of rated. The lift needs more than 100 % if its worm gear runs badly
            may(0x6065, 0, 20000, 4)
        elif r:
            STEP[make or STEP_DRIVE](must, may, o, r)


def state(w):
    for mask, v, n in (
        (0x4F, 0x08, 'fault'),
        (0x4F, 0x0F, 'fault'),
        (0x4F, 0x40, 'off'),
        (0x6F, 0x21, 'ready'),
        (0x6F, 0x23, 'on'),
        (0x6F, 0x27, 'enabled'),
        (0x6F, 0x07, 'stopping'),
    ):
        if w & mask == v:
            return n
    return 'starting'


LONG = struct.calcsize(TX)


def swing(a):
    """How far past the place where its home switch comes on this axis goes, before it comes back over it and takes its place from there. By then the switch has to be off again.
    A lever switch goes off up to 0.8 mm later than it comes on (Omron SS-01GL and SS-5GL, movement differential), our coil I1 and an inductive sensor some degrees later at a flag that turns.
    An axis with less than 1 mm to its switch has one with a pin (SS-5, 0.12 mm). room: all that an axis has, where it is not enough.
    """
    e = abs(a['edge'])
    if e < 1.0:
        return 0.7 * e / 1.5
    return min(OUT_DEG if a['unit'] == 'degree' else OUT_MM, a.get('room', 1e9) - e)


class Drive:
    def __init__(s, name):
        s.name = name
        s.want = False
        s.status = 0
        s.raw = 0
        s.err = 0
        s.torque = 0
        s.home = 0
        s.target = s.told = 0.0  # told: the target that went out in the same exchange in which raw came in
        s.plan = None
        s.ok = False
        s.end = 0.0
        s.v = 0.0
        s.clear = False
        s.quiet = 0
        s.off_at = 0.0
        s.why = 'lost from the bus. It comes back when all machines are stopped'
        s.opened = False
        s.shut = False
        s.edge = None
        s.per = 1.0
        s.di = None
        s.at = 0.0
        s.sure = '.' not in name
        s.met = None
        s.back = (
            False  # the way of the last order. Two readings in a row are often equal in a slow move and show no way
        )
        s.slip = 0.0
        s.dark = 0  # rounds that it has stood at home while its switch says it does not
        s.gone = 0  # rounds since its switch went off
        s.off_home = False
        s.free = ''  # feed: belts and reels count from zero after each move. free: a roller, only the record knows its angle. whole: a spindle whose encoder knows the angle, but not the number of turns
        s.round = False  # a turning axis: its flag may come by at every turn
        s.turn = 1  # -1: the motor sits the other way round, set in site.json
        s.task, s.goal, s.up = 'place', 0.0, TURNS * 25.0  # for a speed: counts/s, counts/s2
        s.speed, s.seen, s.since = 0.0, None, 0.0
        s.cold = True  # edge: counts from home where its switch changes. at: last known place. sure: place confirmed since the power came back

    def out(s, now):
        """now: time of the moves, see track.Clock."""
        st = state(s.status)
        c = (
            {'off': 6, 'ready': 7, 'on': 15, 'enabled': 15}.get(st, 0) if s.want else 6 if st == 'enabled' else 0
        )  # a fault stays until somebody presses reset
        if st == 'fault' and s.clear:
            c = 0x80 if s.quiet % 8 < 4 else 0
            s.quiet += 1  # the reset works on the rising edge
        if s.task == 'speed':
            by = s.up * CYCLE
            s.v = s.v + min(max(s.goal - s.v, -by), by) if st == 'enabled' else 0.0
            if s.goal or s.v:
                s.since = now
            s.want = s.want and now - s.since < 1.0  # it stands: no more power
            return struct.pack(RX, c, s.turn * int(round(s.v)))
        if st != 'enabled':
            s.plan = None
            s.target = float(s.raw)
            s.v = 0.0  # no jump when it is switched on
        elif s.plan and s.plan[0] == 'track':  # one axis of a way that several share, see track.py
            _, w, i, per, base = s.plan
            old = s.target
            s.target = w.place(w.run(now))[i] * per + base
            s.back = s.target < old
            s.v = (s.target - old) / CYCLE
            if w.over():
                s.plan = None
                s.end = now
                s.v = 0.0
        elif s.plan and s.plan[0] == 'even':
            _, a, z, t0, T, r = s.plan
            s.back = z < a
            old = s.target
            s.target = a + (z - a) * track.even((now - t0) / T, r)
            s.v = (s.target - old) / CYCLE
            if now - t0 >= T:
                s.plan = None
                s.end = now
                s.v = 0.0
        elif s.plan:
            k, a, z, t0, T = s.plan
            s.back = z < a if k == 'go' else z < 0
            u = min(max((now - t0) / T, 0.0), 1.0)
            old = s.target
            s.target = a + (z - a) * (10 * u**3 - 15 * u**4 + 6 * u**5) if k == 'go' else a + z * T * (u - u * u / 2)
            s.v = (s.target - old) / CYCLE
            if u >= 1.0:
                s.plan = None
                s.end = now
                s.v = 0.0
        return struct.pack(RX, c, s.turn * int(round(s.target)))

    def whole(s):
        """Keeps the angle and takes the number of turns from the record."""
        s.home += 360 * s.per * round((s.raw - s.home - s.at) / (360 * s.per))

    def into(s, b, now):
        was, old = s.status, s.raw
        s.status, raw, s.err, x = struct.unpack(TX, b[:LONG])
        if len(b) > LONG:
            s.torque = struct.unpack('<h', b[LONG:])[0] * s.turn
        if s.task == 'speed':  # it turns for hours, so its counter runs over. Only the way of one round is looked at
            if s.seen is not None and now > s.seen:
                way = (raw * s.turn - old + 2**31) % 2**32 - 2**31
                s.speed += (way / (now - s.seen) - s.speed) * min((now - s.seen) / 0.05, 1.0)
            s.seen = now
        s.raw = raw * s.turn
        if not s.ok and s.edge is not None:
            if s.cold:
                s.home = s.raw - s.at
                s.target = float(s.raw)
                s.slip = 0.0  # power is back: the counter starts anew, the axis stands where it stood
            s.sure = s.cold = False
            s.di = None
        if not s.ok and s.free and s.edge is None:
            if s.free == 'feed':
                s.home = s.raw
            elif s.free == 'whole':
                s.whole()
            elif s.cold:
                s.home = s.raw - s.at
            s.cold = False
            s.target = float(s.raw)
        s.ok = True
        on = bool(x & HOME)
        s.at = s.raw - s.home
        if (
            s.di is not None and on != s.di and s.edge is None and s.free == 'free'
        ):  # an axis in a tray: nobody knows its mark yet
            s.met = (s.raw + old) / 2 - s.home
        if s.di is not None and on != s.di and s.edge is not None:
            met = (s.raw + old) / 2 - s.home
            off = met - s.edge
            if s.round or s.free == 'whole':  # the flag comes by at every turn
                off = math.remainder(off, 360 * s.per)
                met = s.edge + off
            home, step = s.back == (s.edge > 0), SLIP * s.per + abs(s.raw - old)
            # it comes on, on the way home: that is the place. On the way out it goes off later than that, but not later than swing() allows. The other end of a flag does not count
            if on and home:
                s.met = met
            late = off if s.edge > 0 else -off
            if s.sure and (
                abs(off) > step
                if on and home
                else not (on or home) and not -step < late < step + (OUT_DEG if s.round else OUT_MM) * s.per
            ):
                s.slip = off / s.per
        s.di = on
        s.gone = 0 if on else s.gone + 1
        if s.edge is not None:
            x = s.at if not s.round else math.remainder(s.at, 360 * s.per)
            rests = s.sure and s.plan is None and state(s.status) == 'enabled' and abs(x) < 0.1 * abs(s.edge)
            s.dark = s.dark + 1 if rests and not on else 0
            s.off_home = s.off_home or s.dark * CYCLE > DARK
        if state(was) == 'enabled' != state(s.status):
            s.off_at = now
        if state(s.status) != 'fault':
            s.clear = False


class Chain:
    """All drives. master.exchange(list of bytes) gives (list of bytes, working counter); a full round counts 3 for each drive. None instead of bytes: this drive did not take part.
    names: the drives this program works with. line: every drive on the wire, when there are more; those that are not used get empty orders and stay off.
    """

    def __init__(s, master, names, line=None, turn=(), facts=None):
        """facts: only for drives with a task of their own, see runs() and says()."""
        s.master = master
        master.quiet = lambda: not any(d.ok and state(d.status) == 'enabled' for d in s.d.values())
        s.d = {n: Drive(n) for n in names}
        [setattr(s.d[n], 'turn', -1) for n in turn if n in s.d]
        s.units = [[n if n in s.d else None for n in u] for u in layout(line or names)]
        assert {n for u in s.units for n in u if n} == set(s.d), 'a drive is not on the line'
        s.bad = 0
        s.power = True
        s.back = 0.0
        s.young = 0  # rounds since the line was set up anew in which a drive may still be silent: the program looks in between two rounds
        s.why = ''
        s.blank = struct.pack(RX, 0, 0)
        s.long = [LONG + 2 * says(u, facts) for u in s.units]
        for n, d in s.d.items():
            d.task = 'speed' if runs(n, facts) else 'place'
        s.now = 0.0
        s.clock, s.pace = track.Clock(), 0.0
        s.all = layout(line or names)
        s.gap, s.gap_at, s.worst = (
            0.0,
            -9.0,
            0.0,
        )  # s between two exchanges: the last long one, when it was, the longest since the start
        s.rounds = 0

    def cycle(s, now):
        if s.power and not s.back and not s.young and s.rounds:
            s.worst = max(s.worst, now - s.now)
            if now - s.now > LET_GO / 2:  # two of them in a row are as long for the drives
                s.gap, s.gap_at = now - s.now, now
        s.now, s.pace = now, s.clock(now)
        if s.power and s.back:  # the drives have power again: wait until they answer, then set the line up anew
            if now < s.back + BOOT:
                return
            try:
                getattr(s.master, 'restart', lambda: None)()
            except Exception as e:  # not all there yet: ask again until they are
                s.why = str(e)
                s.back = now - BOOT + AGAIN
                return
            s.back = 0.0
            s.young = 3
            s.why = ''
            return  # setting up took time: the next round starts with a fresh clock
        R, wkc = s.master.exchange([b''.join(s.d[n].out(s.pace) if n else s.blank for n in u) for u in s.units])
        s.rounds += 1
        s.young = max(s.young - 1, 0)
        s.bad = 0 if wkc == 3 * len(s.units) else s.bad + 1
        for j, (u, r, k) in enumerate(zip(s.units, R, s.long)):
            for i, n in enumerate(u):
                if not n:
                    continue
                d = s.d[n]
                if r is not None:
                    d.into(r[i * k : i * k + k], now)
                    d.told = d.target
                elif s.bad >= 3 and d.ok:
                    d.ok = False
                    d.why = s._silent(j, R)
                    d.goal = 0.0
                    d.off_at = now + 0.2
                    d.plan = None  # its own watchdog (0.1 s) switches it off and shuts the brake

    def _silent(s, i, R):
        """Why drive i does not answer. A person should not look for a fault in a sound drive."""
        ring = getattr(s.master, 'ring', None)
        first = next(k for k in range(len(R) + 1) if all(r is None for r in R[k:]))
        if first == 0 and s.now - s.gap_at < 0.5:
            return f'lost from the bus: nothing came to the drives for about {1000 * s.gap:.0f} ms, so all of them let go. The computer or its network card stood still, not this drive'
        if first == 0 and ring:
            return f'lost from the bus, like all others: {ring.cable(0)}, and {ring.cable(len(R))} are both open, or the computer has lost its network cards'
        if first == 0:
            return 'lost from the bus, like all others: look at the first cable and at the network card'
        if ring:
            a, b = i, i
            while a and R[a - 1] is None:
                a -= 1
            while b + 1 < len(R) and R[b + 1] is None:
                b += 1
            return 'lost from the bus. ' + ring.silent(a, b)
        if first < i:
            return f'lost from the bus. All drives from {next(filter(None, s.all[first])).partition(".")[0]} on are silent (place {first + 1} of the line): look there, it cuts off those behind it'
        return 'lost from the bus. It comes back when all machines are stopped'

    def supply(s, on):
        """Told by the safety input. The contactors take the power from all drives, the program does not count that as a fault of the drives."""
        if on and not s.power:
            s.back = s.now + 1e-9
            for d in s.d.values():  # none counts as ready before the line is set up anew
                d.ok = False
                d.cold = True
        if s.power and not on:
            for d in s.d.values():
                d.cold = True
                d.goal = 0.0
                d.want = d.want and d.task == 'place'  # a pump does not start by itself when the power is back
        s.power = on

    def place(s, k, at, edge=None, per=1.0):
        d = s.d[k]
        d.at = at
        d.dark, d.off_home = 0, False
        d.edge = edge
        d.per = per
        d.home = d.raw - at if d.ok and (edge is not None or d.free == 'free') else d.home
        if d.ok and edge is None and d.free == 'whole':
            d.whole()
        d.sure = edge is None

    def shift(s, k, by):
        d = s.d[k]
        d.home += by
        d.at -= by
        d.sure = True
        d.slip, d.off_home = 0.0, False

    def met(s, k, new=False):
        d = s.d[k]
        if new:
            d.met = None
        return d.met

    # --- what runtime.py asks for, positions in counts from home ---
    def torque(s, k, on):
        d = s.d[k]
        d.shut &= on
        d.opened &= on
        new = on and not d.shut
        d.want = new

    def clear(s, k):
        s.d[k].clear = state(s.d[k].status) == 'fault'

    def enabled(s, k):
        return s.d[k].ok and state(s.d[k].status) == 'enabled'

    def brake(s, k, open_):
        """The drive works its brake by itself: open once it holds, shut before it lets go. So 'shut the brake' means 'switch off'."""
        d = s.d[k]
        if open_:
            d.opened = True
        elif d.opened:
            d.shut = True
            d.want = False

    def brake_set(s, k):
        return not s.enabled(k) and s.now - s.d[k].off_at > 0.1

    def move(s, k, z, sec, dist, ramp=None):
        """ramp: share of the time in which it speeds up. Between them the speed is even, as a wheel or a cutter needs it."""
        d = s.d[k]
        go = d.target, z + d.home, s.pace, max(sec, 0.02)
        d.plan = ('go', *go) if ramp is None else ('even', *go, ramp)

    def follow(s, k, way, i, per):
        """This drive takes the axis i of a shared way."""
        d = s.d[k]
        d.plan = 'track', way, i, per, d.home

    def spin(s, k, rps):
        """An even speed, until somebody asks for another one."""
        d = s.d[k]
        d.goal = rps * TURNS if s.power else 0.0
        d.since = s.pace
        d.want = d.want or d.goal != 0

    def speed(s, k):
        """turns/s as its places show it, None when the drive does not answer."""
        d = s.d[k]
        return d.speed / TURNS if d.ok and state(d.status) != 'fault' else None

    def load(s, k):
        """How hard the motor pushes: its torque in 0.1 %, or how many counts it hangs behind where the drive does not say a torque. The bench test finds what that is in N."""
        d = s.d[k]
        i = next(i for i, u in enumerate(s.units) if k in u)
        return (d.torque if s.long[i] > LONG else d.told - d.raw) if d.ok else None

    def halt(s, k, sec=0.15):
        d = s.d[k]
        d.goal = 0.0
        if d.plan and d.plan[0] == 'track':
            d.plan[1].stopping = True  # the shared clock slows down: all axes stay on their way
        elif d.plan and d.plan[0] in ('go', 'even'):
            d.plan = 'stop', d.target, d.v, s.pace, sec  # even braking within this time

    def moving(s, k):
        return bool(s.d[k].plan)

    def position(s, k):
        return s.d[k].raw - s.d[k].home

    def demand(s, k):
        return s.d[k].told - s.d[k].home

    def error(s, k):
        d = s.d[k]
        return (
            ''
            if not s.power
            else (
                (f'waiting for the drives: {s.why}' if s.why else '')
                if s.back or s.young
                else (
                    f'lost its place by {d.slip:.1f}'
                    if d.slip
                    else (
                        'stands at home, but its home switch is off: a belt has jumped, or the switch is dead'
                        if d.off_home
                        else ('' if d.ok and state(d.status) != 'fault' else (f'fault {d.err:04X}h' if d.ok else d.why))
                    )
                )
            )
        )


class Soem:
    """The real master: pysoem on Linux with a real-time kernel. units: every drive on the wire in its order.
    Each drive has to carry its number as its second address in its memory. SOEM's eepromtool writes it. So two swapped cables are found before anything moves.
    number: name of a drive -> its number. Without it, its place on this line, 1 for the first. make: name -> the drive that has to stand there, as far as somebody knows it.
    """

    def __init__(s, card, units, facts=None, numbered=True, read_back=False, number=None, make=None, back=None):
        """back: the network card where the cable from the last drive comes back, see ring.py."""
        import pysoem as p

        s.p = p
        s.m = p.Master()
        try:
            s.m.always_release_gil = True  # the other threads go on while a round is on the wire
        except AttributeError:
            pass  # before pysoem 1.1.10
        s.quiet = lambda: True
        if back and not numbered:
            raise RuntimeError(
                'with a second way to the drives each of them needs its number: a drive that comes back is known by it'
            )
        s.m.open(card, back) if back else s.m.open(card)
        s.units, s.facts, s.numbered = units, facts if facts is not None else listed(), numbered
        s.names = [name_of(u) for u in units]
        s.number = [(number or {}).get(n, i + 1) for i, n in enumerate(s.names)]
        s.make = make or {}
        s.read_back = read_back  # for the first test of a drive: costs some seconds at each start
        s.notes = []
        s.lost = set()
        s.busy = None
        s.t = 0.0
        s.w, s.seen = 0, 0.0  # the last working counter, and when the drives were asked for their state
        s.ring = None
        if back:
            import ring

            s.ring = ring.Ring(s.names, s._read, lambda: (ring.sight(card), ring.sight(back)), ring.labels(s.names))
        s.restart()

    def _read(s, i, a, n):
        """A register of drive i, or None."""
        try:
            return bytes(s.m.slaves[i]._fprd(a, n, SHORT))
        except s.p.WkcError:
            return None

    def _setup(s, i):
        x = s.m.slaves[i]

        sent = {}

        def must(a, b, v, k):
            z = int(v).to_bytes(k, 'little', signed=v < 0)
            x.sdo_write(a, b, z)
            sent[a, b] = z

        def may(a, b, v, k):
            try:
                must(a, b, v, k)
            except Exception as e:
                s.notes.append(f'{s.names[i]} does not take {a:04X}h: {e}')

        setup(must, may, s.units[i], s.facts)
        if s.read_back:
            odd = [f'{a:04X}h:{b:02d}' for (a, b), z in sent.items() if bytes(x.sdo_read(a, b))[: len(z)] != z]
            if odd:
                raise RuntimeError(f'{s.names[i]} did not keep ' + ', '.join(odd))

    def restart(s):
        """Sets the whole line up: at the start and each time the drives got their power back."""
        p = s.p
        if s.busy:
            s.busy.join(5.0)
        s.lost = set()
        s.notes = []
        s.m.state = p.INIT_STATE
        s.m.write_state()
        n = s.m.config_init()
        s.n = n
        there = [int.from_bytes(x.eeprom_read(4)[:2], 'little') for x in s.m.slaves] if s.numbered and n > 0 else []
        if n <= 0 and s.ring and any(s.ring.plugs()):
            raise RuntimeError(
                'no drive answers. The two network cables may be interchanged at the computer: '
                + s.ring.cable(0)
                + ', and '
                + s.ring.cable(len(s.names))
            )
        if n != len(s.units):
            raise RuntimeError(f'{max(n, 0)} drives answer, {len(s.units)} belong on the line' + s._differ(there))
        wrong = [(i, a) for i, a in enumerate(there) if a != s.number[i]]
        if wrong:
            who = dict(zip(s.number, s.names))
            raise RuntimeError(
                'drives in the wrong place or without a number: '
                + ', '.join(f'number {a}{f" ({who.get(a)})" * (a in who)} stands where number {s.number[i]} ({s.names[i]}) belongs' for i, a in wrong[:8])
            )  # fmt: skip
        odd = [
            f'{m} should be a {s.make[m]}, but {"our own D4" if ours else "another drive"} stands there'
            for m, x in zip(s.names, s.m.slaves)
            if m in s.make and (ours := (x.man, x.id) == OURS) != (s.make[m] == 'D4')
        ]
        if odd:
            raise RuntimeError('wrong kind of drive: ' + ', '.join(odd[:8]))
        for i, x in enumerate(s.m.slaves):
            x.config_func = lambda pos, i=i: s._setup(i)
        s.m.config_map()
        s.m.config_dc()
        if (
            s.ring
        ):  # the library measures the way to each drive wrongly when the data come from both sides, so write what it is about
            [x._fpwr(0x0928, int(i * HOP).to_bytes(4, 'little')) for i, x in enumerate(s.m.slaves)]
            s.ring.new()
        [x.dc_sync(True, int(CYCLE * 1e9)) for x in s.m.slaves]
        s.m.state_check(p.SAFEOP_STATE, 50000 * max(1, n))
        s.m.state = p.OP_STATE
        s.m.send_processdata()
        s.m.receive_processdata(2000)
        s.m.write_state()
        for _ in range(200):  # the drives go into operation only while data flow
            s.m.send_processdata()
            s.m.receive_processdata(2000)
            if s.m.state_check(p.OP_STATE, 20000) == p.OP_STATE:
                return
        s.m.read_state()
        raise RuntimeError(
            'not every drive went into operation: '
            + ', '.join(s.names[i] for i, x in enumerate(s.m.slaves) if x.state != p.OP_STATE)
        )

    def _differ(s, there):
        """The numbers that answer against those that belong here. Drives without a number say 0."""
        if not there:
            return ''
        who = dict(zip(s.number, s.names))
        lost = [who[a] for a in s.number if a not in there]
        more = [str(a) for a in there if a not in who]
        return f'. No answer from {", ".join(lost[:8])}' * bool(
            lost
        ) + f'. Not on the list: number {", ".join(more[:8])}' * bool(more)

    def exchange(s, B):
        for x, b in zip(s.m.slaves, B):
            x.output = b
        s.m.send_processdata()
        w = s.m.receive_processdata(SHORT if s.ring and s.ring.one_sided() else 2000)
        now, new, s.w = time.monotonic(), w != s.w, w
        if w <= 0:
            if s.ring:
                s.ring.ends = s.ring.plugs()
            return [None] * len(B), 0
        if w == 3 * len(B):
            s.lost = set()
        elif new or now - s.seen > 0.1:
            # the bytes of a drive that did not take part are old ones: find out which. That takes some ms
            s.seen = now
            s.m.read_state()
            s.lost = {i for i, x in enumerate(s.m.slaves) if x.state != s.p.OP_STATE}
            if s.lost and not (s.busy and s.busy.is_alive()) and time.monotonic() - s.t > 1.0:
                s.t = time.monotonic()
                s.busy = threading.Thread(target=s._fetch, args=(sorted(s.lost),), daemon=True)
                s.busy.start()
        if s.ring:
            s.ring.look(new)
        return [None if i in s.lost else bytes(x.input) for i, x in enumerate(s.m.slaves)], w

    def _fetch(s, L):
        """Brings drives back that fell out of operation. A drive that has lost its set-up comes back only when all machines are switched off. Whether they may move is decided by the program: their fault stays until a person resets it."""
        p = s.p
        for i in L:
            x = s.m.slaves[i]
            try:
                if x.state == p.SAFEOP_STATE + p.STATE_ERROR:
                    x.state = p.SAFEOP_STATE + p.STATE_ACK
                    x.write_state()
                elif x.state == p.SAFEOP_STATE:
                    x.state = p.OP_STATE
                    x.write_state()
                elif s.quiet():
                    # both hold up the whole program: the first reads the memory of the drive, up to 20 ms each time. So only while no motor is under power
                    if x.state == p.NONE_STATE:
                        x.is_lost = not x.recover(500)
                    else:
                        x.reconfig(500)
            except Exception as e:
                s.notes.append(f'{s.names[i]} does not come back: {e}')
                del s.notes[:-50]
