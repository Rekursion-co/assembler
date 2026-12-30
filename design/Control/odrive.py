"""Motors on an ODrive S1 or Pro, over CAN: the wheels and spindles of the cells, and the work spindle of the lathe, which has to keep its angle.

After the public protocol CANSimple, version 2: https://docs.odriverobotics.com/v/latest/manual/can-protocol.html, read 28 December 2026. Numbers of the states
and errors: the API reference of the same site. Numbers of the control and input modes: the list of the ROS message of CANSimple, read in a search result.
The real line needs Linux: the adapter of the maker shows up there as can0 without a driver of its own.

What the bench test has to store in each drive, because this protocol cannot set it: node number, 1 Mbit/s, heartbeat every 100 ms, encoder estimates every 4 ms,
currents every 20 ms, input_vel_scale 100, the watchdog at 0.25 s, data of motor, encoder and brake resistor. A watchdog that is not set is not noticed here.

python odrive.py --test    speeds, a thread that shares its clock with a slide, a power cut, and planted faults of drive, wires and settings. Never yet run on a real drive
"""

import collections as C, math, struct, sys
import track

sys.dont_write_bytecode = True

CYCLE = 0.004
IDLE, LOOP = 1, 8  # axis states
SPEED, PLACE, DIRECT = 2, 3, 1  # control modes, input mode
VERSION, HEART, WHY, STATE, HERE, MODE, POS, VEL, LIMITS, AMPS, CLEAR, ZERO = 0x00, 0x01, 0x03, 0x07, 0x09, 0x0B, 0x0C, 0x0D, 0x0F, 0x14, 0x18, 0x19  # fmt: skip
SCALE = 100  # steps of the speed that goes with a place, for one turn a second. The value from the factory, 1000, ends at 32 turns/s
COUNTS = 8192  # of one turn, as in cells/<Cell>.json
DEAD = 0.35  # s without a heartbeat
STALE = 0.1  # s without a place while the motor is under power
FAR = 1000.0  # turns. A place comes as a float with 24 bits: further out it gets too coarse
ERRORS = {
    0x1: 'it still starts', 0x2: 'fault inside the drive', 0x4: 'fault of its clock', 0x8: 'no angle from the encoder', 0x10: 'its settings do not fit',
    0x20: 'fault of the power stage', 0x40: 'an input is missing', 0x100: 'too many volts: look at the brake resistor', 0x200: 'too few volts',
    0x400: 'too much current from the supply', 0x800: 'too much current back into the supply: look at the brake resistor', 0x1000: 'too much current in the motor',
    0x2000: 'the motor is too hot', 0x4000: 'the drive is too hot', 0x8000: 'too fast', 0x10000: 'beyond its limits', 0x20000: 'it asks for more current than allowed',
    0x1000000: 'it had no order for 0.25 s', 0x2000000: 'stopped over the line', 0x4000000: 'the encoder does not follow the motor',
    0x8000000: 'no brake resistor', 0x10000000: 'a thermometer is not connected', 0x40000000: 'its calibration is wrong',
}  # fmt: skip


def words(bits):
    return ', '.join(t for b, t in ERRORS.items() if bits & b) or f'code {bits:X}h'


class Can:
    """The real line: SocketCAN of Linux, without a further package."""

    def __init__(s, name='can0'):
        import socket

        s.p = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        s.p.bind((name,))
        s.p.setblocking(False)

    def send(s, i, data=b'', ask=False):
        try:
            s.p.send(struct.pack('<IB3x8s', i | 0x40000000 * ask, len(data), data))
            return True
        except OSError:
            return False  # nobody takes the frames: no drive on the line, or a broken wire

    def recv(s):
        out = []
        while len(out) < 200:
            try:
                i, n, d = struct.unpack('<IB3x8s', s.p.recv(16))
            except OSError:
                break
            if not i & 0xE0000000:
                out.append((i & 0x7FF, d[:n]))
        return out


class Drive:
    def __init__(s, name, node, task, top, amps, up=4.0, down=4.0, hw=None, sign=1):
        """task: 'place' or 'speed'. top: turns/s. hw: version that the bench test read from this drive."""
        s.name, s.node, s.task, s.top, s.amps, s.up, s.down, s.hw, s.sign = name, node, task, top, amps, up, down, hw, sign  # fmt: skip
        s.want = False  # under power
        s.seen = s.fresh = -9.0  # last heartbeat, last place
        s.known = False  # it has said who it is and has its limits
        s.heard = None  # version that it says it is
        s.state, s.bits, s.why, s.wrong = 0, 0, 0, ''
        s.raw = s.vel = s.amp = 0.0  # turns, turns/s, A
        s.home, s.per, s.at = 0.0, 1.0, 0.0  # counts, as in ethercat.py
        s.target, s.v, s.plan, s.goal = 0.0, 0.0, None, 0.0
        s.since = s.asked = s.off_at = s.behind = -9.0
        s.zeroing = s.said = False
        s.free = 'free'
        s.sure, s.edge = True, None
        s.status = 0
        s.opened = s.shut = False

    ok = property(lambda s: s.known)

    @ok.setter
    def ok(s, v):  # run.py sets it to False when the line does not work
        s.known = s.known and v

    # --- one round ---
    def out(s, now, pace):
        """Frames for this moment."""
        F = []
        put = lambda c, f='', *v: F.append((s.node << 5 | c, struct.pack('<' + f, *v), False))
        ask = lambda c: F.append((s.node << 5 | c, b'', True))
        late = now - s.asked > 0.2  # an order that got no answer is given again, but not in every round
        if now - s.seen > DEAD:
            s.known, s.said, s.plan, s.state, s.goal, s.v = False, False, None, 0, 0.0, 0.0
            s.zeroing = False
            return F
        if not s.known:
            if late:
                s.asked = now
                ask(VERSION)
            return F
        if s.state != LOOP:
            s.v, s.plan = 0.0, None
            s.target = s.raw * COUNTS
            if s.want and s.said and not s.bits and now - s.since > 0.5:  # it went off by itself
                if late:
                    s.asked = now
                    ask(WHY)
                s.wrong = s.wrong or 'the drive has switched itself off'
            if s.want and not s.bits and not s.wrong and late:
                s.asked = now
                if s.task == 'place' and abs(s.raw) > FAR and not s.zeroing:
                    s.at, s.zeroing = s.raw * COUNTS - s.home, True
                    put(ZERO, 'f', 0.0)
                    return F
                put(LIMITS, 'ff', s.top, s.amps)
                put(MODE, 'II', PLACE if s.task == 'place' else SPEED, DIRECT)
                put(POS, 'fhh', s.raw * s.sign, 0, 0) if s.task == 'place' else put(VEL, 'ff', 0.0, 0.0)
                put(STATE, 'I', LOOP)
            return F
        if not s.said:
            s.said, s.since = True, now
        if s.task == 'speed':
            by = s.top * CYCLE
            old = s.v
            s.v = min(s.goal, s.v + by / s.up) if s.goal > s.v else max(s.goal, s.v - by / s.down)
            if s.goal or s.v or abs(s.vel) > 0.5:
                s.off_at = now
            put(VEL, 'ff', s.v * s.sign, 0.0)
            s.want = s.want and (s.goal > 0 or now - s.off_at < 0.3)
            s.behind = now if abs(s.v - s.vel) < 0.1 * s.top or old != s.v and now - s.since < 0.3 else s.behind
        else:
            s.step(pace)
            put(POS, 'fhh', s.target / COUNTS * s.sign, max(-32767, min(32767, round(s.v / COUNTS * SCALE * s.sign))), 0)  # fmt: skip
            s.behind = now if abs(s.target / COUNTS - s.raw) < 0.25 + 0.03 * abs(s.v) / COUNTS else s.behind
        if now - s.behind > 0.5 and s.said and now - s.since > 1.0:
            s.wrong = s.wrong or ('it does not come to its speed' if s.task == 'speed' else 'it hangs behind its place: look for a jam, and for input_vel_scale in the drive')  # fmt: skip
        if now - s.fresh > STALE and now - s.since > 0.2:
            s.wrong = s.wrong or 'it does not send its place'
        if s.wrong:
            s.want, s.goal = False, 0.0
        if not s.want:
            put(STATE, 'I', IDLE)
            s.said = False
        return F

    def step(s, now):
        """The next place of a move. The same plans as in ethercat.py."""
        old, p = s.target, s.plan
        if p is None:
            s.v = 0.0
            return
        k = p[0]
        if k == 'track':
            _, w, i, per, base = p
            s.target = w.place(w.run(now))[i] * per + base
            over = w.over()
        elif k in ('go', 'even'):
            _, a, z, t0, T, r = p
            u = min(max((now - t0) / T, 0.0), 1.0)
            s.target = a + (z - a) * (10 * u**3 - 15 * u**4 + 6 * u**5 if r is None else track.even(u, r))
            over = u >= 1.0
        else:
            _, a, v, t0, T = p
            u = min((now - t0) / T, 1.0)
            s.target, over = a + v * T * (u - u * u / 2), u >= 1.0
        s.v = (s.target - old) / CYCLE
        if over:
            s.plan, s.v = None, 0.0

    def take(s, c, d, now):
        """One frame from the drive."""
        if c == HEART and len(d) >= 5:
            s.bits, s.state = struct.unpack('<IB', d[:5])
            s.seen = now
        elif c == VERSION and len(d) >= 4 and not s.known:
            s.heard = tuple(d[1:4])
            if d[0] != 2:
                s.wrong = f'it speaks version {d[0]} of the protocol and not 2'
            elif s.hw and tuple(d[1:4]) != tuple(s.hw):
                s.wrong = f'another drive answers here: version {d[1]}.{d[2]}.{d[3]} and not {".".join(map(str, s.hw))}. Look whether two of them have changed places'  # fmt: skip
            else:
                s.known = True
                s.behind = now
        elif c == HERE and len(d) == 8:
            a, v = struct.unpack('<ff', d)
            if math.isfinite(a) and math.isfinite(v):
                s.raw, s.vel, s.fresh = a * s.sign, v * s.sign, now
                if s.zeroing and abs(a) < 1.0:
                    s.zeroing = False
                    s.home = s.raw * COUNTS - s.at
        elif c == AMPS and len(d) == 8:
            s.amp = struct.unpack('<ff', d)[1]
        elif c == WHY and len(d) == 8:
            s.why = struct.unpack('<II', d)[1]


class Line:
    """All drives on one CAN line. Answers the same questions as ethercat.Chain, places in counts from home."""

    def __init__(s, port, drives):
        s.port = port
        s.d = {d.name: d for d in drives}
        s.by = {d.node: d for d in drives}
        s.now, s.power, s.deaf, s.back = 0.0, True, 0, 0.0
        s.clock, s.pace = track.Clock(), 0.0
        assert len(s.by) == len(s.d), 'two drives with one number'

    def cycle(s, now):
        s.now, s.pace = now, s.clock(now)
        for i, data in s.port.recv():
            d = s.by.get(i >> 5)
            if d:
                d.take(i & 31, data, now)
        for d in s.d.values():
            for f in d.out(now, s.pace):
                s.deaf = 0 if s.port.send(*f) else s.deaf + 1

    def supply(s, on):
        """The contactors take the power from the drives as well. They start anew afterwards and stay off until somebody asks."""
        if s.power and not on:
            for d in s.d.values():
                d.at = d.raw * COUNTS - d.home
                d.want, d.goal, d.plan, d.known, d.said, d.wrong = False, 0.0, None, False, False, ''
                d.seen = -9.0
        if on and not s.power:
            s.back = s.now
            for d in s.d.values():
                d.home = -d.at  # the angle is counted from zero again
        s.power = on

    def place(s, k, at, edge=None, per=1.0):
        d = s.d[k]
        d.per, d.home = per, d.raw * COUNTS - at

    def shift(s, k, by):
        s.d[k].home += by

    def met(s, k, new=False):
        return None

    def torque(s, k, on):
        d = s.d[k]
        if d.task == 'place':
            d.want = on and not d.wrong
            if not on:
                d.goal = 0.0

    def enabled(s, k):
        d = s.d[k]
        return d.known and d.state == LOOP and d.said and not d.bits and not d.wrong

    brake = lambda s, k, open_: None  # nothing here can fall
    brake_set = lambda s, k: True

    def clear(s, k):
        d = s.d[k]
        if d.wrong or d.bits:
            s.port.send(d.node << 5 | CLEAR, b'\0', False)
            d.wrong, d.why, d.said, d.asked = '', 0, False, s.now
            if not d.known:
                d.seen = -9.0

    def move(s, k, z, sec, dist, ramp=None):
        d = s.d[k]
        d.plan = 'go' if ramp is None else 'even', d.target, z + d.home, s.pace, max(sec, 0.02), ramp

    def follow(s, k, way, i, per):
        d = s.d[k]
        d.plan = 'track', way, i, per, d.home

    def halt(s, k):
        d = s.d[k]
        d.goal = 0.0
        if d.plan and d.plan[0] == 'track':
            d.plan[1].stopping = True
        elif d.plan and d.plan[0] != 'stop':
            d.plan = 'stop', d.target, d.v, s.pace, 0.15

    moving = lambda s, k: bool(s.d[k].plan)
    position = lambda s, k: s.d[k].raw * COUNTS - s.d[k].home
    demand = lambda s, k: s.d[k].target - s.d[k].home

    def error(s, k):
        d = s.d[k]
        if not s.power:
            return ''
        if s.now - d.seen > DEAD and s.now - s.back > 5.0:
            return 'does not answer on the CAN line'
        if d.bits:
            return words(d.bits)
        return d.wrong + (f' ({words(d.why)})' if d.wrong and d.why else '')

    # --- what turns at a speed ---
    def spin(s, k, rps):
        d = s.d[k]
        if rps > d.top:
            raise ValueError(f'{k}: {rps:.0f} turns/s are more than the {d.top:.0f} that cells/can.csv allows')
        d.goal = rps if s.power and not d.wrong else 0.0
        d.want = d.want or d.goal > 0

    def speed(s, k):
        """turns/s, or None when nobody knows it."""
        d = s.d[k]
        return d.vel if s.now - d.fresh < 0.3 and not d.wrong and not d.bits else None

    def load(s, k):
        """A in the motor."""
        d = s.d[k]
        return d.amp if s.now - d.fresh < 0.3 else None


# --- test ---
def test():
    import simhw, track, turn

    bad = []
    ok = lambda v, t: v or bad.append(t)

    def rig(**faults):
        D = [
            Drive('work', 1, 'place', 220, 40, hw=(5, 2, 0)),
            Drive('wheel', 2, 'speed', 330, 70, 4, 2, hw=(4, 4, 58)),
        ]
        sim = {1: simhw.SimODrive(1, (5, 2, 0), scale=100), 2: simhw.SimODrive(2, (4, 4, 58), scale=100, inertia=6.0)}
        for k, v in faults.items():
            n, a = k.split('_', 1)
            setattr(sim[int(n[1:])], a, v)
        c = simhw.SimCan(sim.values())
        return Line(c, D), sim, c

    def go(l, c, sec, each=None):
        for _ in range(round(sec / CYCLE)):
            t = l.now + CYCLE
            c.step(CYCLE)
            l.cycle(t)
            each and each(t)

    l, sim, c = rig()
    go(l, c, 0.6)
    ok(not l.error('work') and not l.error('wheel'), f"start: {l.error('work')} {l.error('wheel')}")
    ok(not l.enabled('work') and sim[1].state == IDLE, 'a motor is under power without being asked')
    l.spin('wheel', 283.3)
    top = [0.0]
    go(l, c, 6.0, lambda t: top.__setitem__(0, max(top[0], sim[2].v)))
    ok(abs(sim[2].v - 283.3) < 0.5 and abs(l.speed('wheel') - 283.3) < 0.5 and top[0] < 286, f'speed {sim[2].v:.1f}, most {top[0]:.1f}')  # fmt: skip
    l.spin('wheel', 0.0)
    go(l, c, 3.0)
    ok(abs(sim[2].v) < 0.5 and sim[2].state == IDLE, f'does not stop: {sim[2].v:.1f}')

    # a way that the work motor shares with a slide on the other line: both have to stay together, also through a stop
    l.torque('work', True)
    go(l, c, 0.5)
    ok(l.enabled('work'), 'does not come under power')
    w = dict(names=['Z', 'X'], points=[[0, 0], [0, 5], [0, 5], [60, 5], [60, 0], [0, 0]][:1] + [[0, 5], [60, 5], [60, 0], [0, 0]], feeds=[60, 2.0, 60, 60], accel=240.0, corner=0.01, spin=['C', 1800.0])  # fmt: skip
    per = COUNTS / 90
    for stop in (0, 1):
        k = turn.Turning(w)
        k.begin(0.0)
        before = l.position('work')
        l.shift('work', before)
        l.follow('work', k, 2, per)
        far = [0.0]

        def look(t):
            if k.last is not None:
                far[0] = max(far[0], abs(sim[1].x * COUNTS - l.d['work'].home - k.turned(k.now) * per) / per)
            if stop and 4.0 < k.now < 4.01:
                k.stopping = True

        go(l, c, k.seconds + 1.0, look)
        ok(far[0] < 6.0, f'the work hangs {far[0]:.1f} degrees behind the slide, stop {stop}')
        ok(not l.moving('work') and abs(l.position('work') - k.turned(k.now) * per) < 0.05 * per, f'does not end where it should, stop {stop}')  # fmt: skip
        ok(not l.error('work'), l.error('work'))
    # far away from zero the angle gets coarse: it is counted anew before the next job
    l.torque('work', False)
    go(l, c, 0.3)
    sim[1].x += 5000.0
    go(l, c, 0.1)
    was = l.position('work')
    l.torque('work', True)
    go(l, c, 1.0)
    ok(l.enabled('work') and abs(sim[1].x) < 1.0 and abs(l.position('work') - was) < 0.01 * COUNTS, f'the angle is not counted anew: {sim[1].x:.1f}')  # fmt: skip

    # the emergency stop takes the power away, and nothing starts by itself afterwards
    l.spin('wheel', 200.0)
    go(l, c, 5.0)
    where = l.position('work')
    l.supply(False)
    [d.cut(True) for d in sim.values()]
    go(l, c, 2.0)
    ok(not l.error('wheel') and l.speed('wheel') is None, 'power cut taken for a fault')
    [d.cut(False) for d in sim.values()]
    l.supply(True)
    go(l, c, 4.0)
    ok(sim[2].state == sim[1].state == IDLE and not l.error('work'), 'moves by itself after the power is back')
    ok(abs(l.position('work') - where) < 0.02 * COUNTS, 'the angle is lost with the power')
    l.spin('wheel', 100.0)
    l.torque('work', True)
    go(l, c, 4.0)
    ok(abs(sim[2].v - 100) < 0.5 and l.enabled('work'), 'does not come back after a power cut')

    # planted: each has to stop the motor and give a sentence
    def wheel(l, sim, c, f=None):
        l.spin('wheel', 200.0)
        go(l, c, 4.0)
        f and f()
        go(l, c, 3.0)
        return l.error('wheel') or (None if l.speed('wheel') is not None else 'no speed')

    def work(l, sim, c, f=None):
        l.torque('work', True)
        go(l, c, 0.6)
        l.move('work', 400 * COUNTS, 8.0, 0)
        go(l, c, 3.0)
        f and f()
        go(l, c, 3.0)
        return l.error('work')

    P = [
        ('the two drives have changed places', {}, wheel, lambda sim: [setattr(sim[1], 'hw', (4, 4, 58)), setattr(sim[2], 'hw', (5, 2, 0))]),
        ('another version of the protocol', {}, wheel, lambda sim: setattr(sim[2], 'protocol', 3)),
        ('the plug of the line falls off', dict(late=lambda sim: setattr(sim[2], 'dark', True)), wheel, None),
        ('the wheel is jammed', dict(late=lambda sim: setattr(sim[2], 'stuck', True)), wheel, None),
        ('the wheel runs away', dict(late=lambda sim: setattr(sim[2], 'gain', 1.4)), wheel, None),
        ('the encoder comes loose', dict(late=lambda sim: sim[2].fault(0x8)), wheel, None),
        ('the brake resistor is missing', dict(late=lambda sim: sim[2].fault(0x100)), wheel, None),
        ('the drive switches off and shows no error', dict(late=lambda sim: setattr(sim[2], 'state', IDLE)), wheel, None),
        ('no places from the drive', dict(late=lambda sim: setattr(sim[1], 'mute', {0x09})), work, None),
        ('no heartbeat', dict(late=lambda sim: setattr(sim[1], 'mute', {0x01})), work, None),
        ('the work is jammed', dict(late=lambda sim: setattr(sim[1], 'stuck', True)), work, None),
        ('input_vel_scale as it comes from the factory', {}, work, lambda sim: setattr(sim[1], 'scale', 1000)),
        ('the watchdog of the drive goes off', dict(late=lambda sim: setattr(sim[1], 'deaf', True)), work, None),
    ]  # fmt: skip
    miss = []
    for name, when, play, first in P:
        l, sim, c = rig()
        first and first(sim)
        go(l, c, 0.6)
        e = play(l, sim, c, (lambda: when['late'](sim)) if when else None)
        x = sim[2 if play is wheel else 1]
        still = not l.d[{wheel: 'wheel', work: 'work'}[play]].want or x.state != LOOP
        '-v' in sys.argv and print(f'   {name}: {e}')
        e and still or miss.append(f'{name}: {e}, under power {not still}')
        if name.startswith('the wheel is'):  # after somebody has looked it must run again
            x.stuck = False
            l.clear('wheel')
            go(l, c, 0.5)
            ok(not wheel(l, sim, c), f"does not run again after reset: {l.error('wheel')}")
    # the computer hangs: the drives have to switch off by themselves
    l, sim, c = rig()
    go(l, c, 0.6)
    wheel(l, sim, c)
    c.step(0.4)
    ok(sim[2].state == IDLE, 'the wheel goes on when the computer hangs')
    # too fast an order never reaches the drive
    try:
        l.spin('wheel', 400.0)
        bad.append('takes 400 turns/s')
    except ValueError:
        pass
    # some frames get lost: nothing may happen
    l, sim, c = rig()
    c.lose = 0.02
    go(l, c, 0.8)
    ok(not wheel(l, sim, c), f"2 % lost frames stop it: {l.error('wheel')}")
    print(f'odrive.py: {len(P) - len(miss)} of {len(P)} planted faults noticed, wrong {len(bad)}', *miss, *bad, sep='\n   ' if bad or miss else ' ')  # fmt: skip
    return 1 if bad or miss else 0


if __name__ == '__main__':
    if '--test' not in sys.argv:
        sys.exit(__doc__)
    sys.exit(test())
