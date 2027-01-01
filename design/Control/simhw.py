"""Simulated hardware that speaks the real bytes: CiA 402 drives with a load on the shaft, and Modbus modules with sensors and small actuators wired to them. Faults can be put in."""

import struct, zlib, sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sim
from modbus import crc
from ethercat import RX, TX, CYCLE, layout

L12 = 3300  # mV at full stroke. Data sheet of the Actuonix L12 -I: 0 to 3.3 V. Written here on its own, so that a wrong number in the program shows


TC = dict(
    fc=4, form='int16', places=[0, 1], zero=[0.0, 0.0], one=[400.0, 400.0], unit=40.0
)  # a temperature module that shows tenths of a degree


NO_MOTOR = 0xFF01  # own code of the step drive D4, electronics/D4/core/src/axis.rs


class SimDrive:
    """Status word, brake and shaft. travel: hard ends in counts. gravity: sinks when nothing holds it."""

    def __init__(s, travel, gravity=0.0):
        s.st = 0x40
        s.p = 0.0
        s.dir = 1
        s.scale = 1.0
        s.lo, s.hi = travel
        s.g = gravity
        s.brake = True
        s.err = 0
        s.old = 0
        s.tq = 0
        s.lost = False
        s.drag = 0.0
        s.t = 0
        s.window = 9e9
        s.slip = False
        s.base = 0.0
        s.sw = lambda: False
        s.gone = False  # base: true place when the counter was at 0. sw: home switch. gone: no power
        s.mode = 8  # 9: keeps a speed
        s.v, s.jam, s.push = 0.0, False, lambda: 0.0  # counts/s. push: load on the shaft in 0.1 % of its torque
        s.soft = 0.0  # counts that it gives way under its whole torque
        s.here = lambda: True  # is there a motor at all: in the axis cell it comes with its tray

    def round(s, b):
        c, target = struct.unpack(RX, b)
        k = s.st & 0x6F
        target += s.base
        if s.err and s.st & 0x4F != 8:
            s.st = 8
        elif s.st & 0x4F == 8:
            if c & 0x80 and not s.old & 0x80:
                s.err = 0
                s.st = 0x40
        elif c & 0x82 == 0 and c & 7 == 0:
            s.st = 0x40
        elif s.st == 0x40 and c & 0x87 == 6:
            s.st = 0x21
            s.t = 0
        elif s.st == 0x21 and c & 0x8F == 7:
            s.st = 0x23
        elif s.st == 0x23 and c & 0x8F == 15:
            s.t += 1
            s.st = 0x27 if s.t > 20 else 0x23
            if not s.here():
                s.err, s.st = NO_MOTOR, 8
        elif s.st == 0x27 and c & 0x8F != 15:
            s.st = 0x21 if c & 7 == 6 else 0x40
        s.old = c
        on = s.st == 0x27
        s.brake = not on
        s.tq = 0
        if s.mode == 9:
            to = target - s.base if on and not s.jam else 0.0
            s.v += max(-13000.0, min(13000.0, to - s.v)) * (1 if on or s.jam else 0.02)
            s.p += s.v * CYCLE
            n = (int(round(s.p - s.base)) + 2**31) % 2**32 - 2**31
            return struct.pack(TX, s.st, n, s.err, 0)
        if on:
            target -= s.push() / 1000 * s.soft
            want = min(max(target, s.lo), s.hi)
            s.tq = min(1000, int(100 + abs(target - want) / 200))
            s.p += (want - s.p) * (0.75 - s.drag)
        elif s.g and s.slip:
            s.p = max(s.lo, s.p - s.g)
        return struct.pack(TX, s.st, int(round(s.p - s.base)), s.err, int(s.sw()) << 2)  # bit 2 is the home switch

    def cut(s, off, moved=0.0):
        """The contactors take the power: a step motor drive forgets its count, the axis may move a little meanwhile."""
        if off and not s.gone:
            s.p += moved if s.st == 0x27 else 0.0  # without torque before, nothing lets go now
            s.st = 0x40
            s.brake = True
        if s.gone and not off:
            s.base = s.p if s.inc else s.base
        s.gone = off

    inc = True


class SimMaster:
    def __init__(s, D, torque=()):
        """torque: names of motors whose drive sends it with every answer, also for the other motors on it."""
        s.D = D
        s.units = layout(D)
        s.tell = [bool(set(torque) & set(u)) for u in s.units]
        s.cut = 0
        s.n = 0
        s.k = struct.calcsize(RX), struct.calcsize(TX)
        s.starts = 0

    def restart(s):
        s.starts += 1

    def exchange(s, B):
        s.n += 1
        if s.cut:
            s.cut -= 1
            return [None] * len(B), 0
        R = []
        k, t = s.k
        for u, b, more in zip(s.units, B, s.tell):
            assert len(b) == k * len(u)
            L = [s.D[n] for n in u if n]
            tail = lambda n: struct.pack('<h', round(s.D[n].push() if n else 0)) if more else b''
            R.append(
                None
                if any(d.lost or d.gone for d in L)
                else b''.join(
                    (s.D[n].round(b[i * k : i * k + k]) if n else bytes(t)) + tail(n) for i, n in enumerate(u)
                )
            )
        return R, 3 * sum(r is not None for r in R)


class SimModule:
    def __init__(s, kind):
        s.kind = kind
        n = 16 if kind == 'RL16' else 8
        s.coil = [False] * n
        s.until = [None] * n
        s.hold = [0] * 8
        s.range = [2] * 8
        s.inp = lambda i: False
        s.ana = lambda i: 0
        s.silent = False
        s.now = lambda: 0.0
        s.digits = 1  # of the temperature controller
        s.sound, s.frozen, s.kept = (
            7,
            False,
            None,
        )  # of our own input board: which sensors are sound, and whether it repeats its last answer
        s.board = lambda: (
            0,
            0,
            round(1e4 * s.ana(0)),
            round(10 * s.ana(1)),
            round(100 * s.ana(2)),
            8 + 32,
        )  # x, y, z, shaking, angle, bits 3 to 5

    def tick(s):
        for i, u in enumerate(s.until):
            if u is not None and s.now() >= u:
                s.coil[i] = False
                s.until[i] = None

    def answer(s, fc, b):
        s.tick()
        a, n = struct.unpack('>HH', b[:4])
        bad = lambda k: (fc | 0x80, bytes([k]))
        pack = lambda V: bytes([(len(V) + 7) // 8]) + sum(bool(v) << i for i, v in enumerate(V)).to_bytes(
            (len(V) + 7) // 8, 'little'
        )
        io = s.kind in ('DIO8', 'RL8', 'RL16')
        if fc == 1 and io and a + n <= len(s.coil):
            return fc, pack(s.coil[a : a + n])
        if fc == 2 and s.kind in ('DIO8', 'RL8') and a + n <= 8:
            return fc, pack([s.inp(i) for i in range(a, a + n)])
        if fc == 5 and io and a < len(s.coil) and n in (0, 0xFF00):
            s.coil[a] = n > 0
            s.until[a] = None
            return fc, b[:4]
        if fc == 5 and io and 0x200 <= a < 0x200 + len(s.coil):
            s.coil[a - 0x200] = True
            s.until[a - 0x200] = s.now() + n / 10
            return fc, b[:4]
        if fc == 15 and io and a + n <= len(s.coil):
            v = int.from_bytes(b[5:], 'little')
            for i in range(n):
                s.coil[a + i] = bool(v >> i & 1)
                s.until[a + i] = None
            return fc, b[:4]
        if fc == 4 and s.kind == 'AI8' and a + n <= 8:
            V = [int(min(max(s.ana(i), 0), 20000 if s.range[i] in (2, 3) else 5000)) for i in range(a, a + n)]
            return fc, struct.pack(f'>B{n}H', 2 * n, *V)
        if fc == 4 and s.kind == 'TC1' and 0x3E8 <= a and a + n <= 0x3F0:  # as the maker of the TK4S prints it
            v = s.ana(0)
            v = v if abs(v) >= 30000 else v if s.digits else round(v / 10)
            return fc, struct.pack(f'>B{n}h', 2 * n, *[v, s.digits, 0, 0, 0, 0, 0, 0][a - 0x3E8 : a - 0x3E8 + n])
        if fc == 4 and s.kind == 'IB' and a + n <= 9:
            if not s.frozen or s.kept is None:
                *V, bits = s.board()
                s.kept = [
                    0x4942,
                    1,
                    s.sound | bits,
                    *V,
                    int(s.now() * 165 + 0.5) % 30000,
                ]  # 165 rounds of its three arms a second
            v = s.kept
            return fc, struct.pack(f'>B{n}H', 2 * n, *(x & 0xFFFF for x in v[a : a + n]))
        if fc == 3 and s.kind == 'ENC2' and a + n <= 4:  # made up: its maker has not published a list of its registers
            v = [x for i in range(2) for x in struct.unpack('>HH', struct.pack('>i', round(s.ana(i))))]
            return fc, struct.pack(f'>B{n}H', 2 * n, *v[a : a + n])
        if (
            fc == 3 and s.kind == 'LC3' and a + n <= 8
        ):  # made up: nobody knows its real registers yet. Load cells of the 56 machines, no cell has this module
            v = [x for i in range(4) for x in struct.unpack('>HH', struct.pack('>i', round(s.ana(i))))]
            return fc, struct.pack(f'>B{n}H', 2 * n, *v[a : a + n])
        if fc == 4 and s.kind == 'TC1' and a + n <= 2:
            return fc, struct.pack(f'>B{n}h', 2 * n, *(s.ana(i) for i in range(a, a + n)))
        if fc == 3 and s.kind == 'AI8' and 0x1000 <= a and a + n <= 0x1008:
            return fc, struct.pack(f'>B{n}H', 2 * n, *s.range[a - 0x1000 : a - 0x1000 + n])
        if fc == 16 and (s.kind == 'AI8' and 0x1000 <= a <= 0x1007 or s.kind == 'AO8' and a < 8):
            V = struct.unpack(f'>{n}H', b[5:])
            (s.range if s.kind == 'AI8' else s.hold).__setitem__(slice(a & 0xFF, (a & 0xFF) + n), list(V))
            return fc, b[:4]
        return bad(1 if fc not in (1, 2, 3, 4, 5, 6, 15, 16) else 2)


class SimODrive:
    """A drive on the CAN line, after the tables of the maker, written on its own and not with the numbers of odrive.py. inertia: s from rest to 300 turns/s with all its current."""

    def __init__(s, node, hw, scale=1000, inertia=1.0):
        s.node, s.hw, s.scale, s.inertia, s.protocol = node, hw, scale, inertia, 2
        s.stuck = s.dark = s.deaf = s.off = False
        s.gain, s.mute, s.top, s.watch = 1.0, set(), 50.0, 0.25
        s.start()

    def start(s):
        s.state, s.err, s.why, s.x, s.v, s.want, s.ff, s.mode, s.fed, s.t = 1, 0, 0, 0.0, 0.0, 0.0, 0.0, 0, 0.0, 0.0

    def cut(s, off):
        """Without power it forgets its turns. The wheel runs down."""
        s.off = off
        if not off:
            s.start()

    def fault(s, bits):
        s.err, s.why, s.state = bits, bits, 1

    def take(s, i, d, ask):
        if i >> 5 != s.node or s.off or s.dark or s.deaf:
            return []
        c = i & 31
        back = lambda f, *v: [(i, struct.pack('<' + f, *v))]
        if ask:
            return back('8B', s.protocol, *s.hw, 0, 6, 11, 0) if c == 0 else back('II', s.err, s.why) if c == 3 else []
        if c == 7:
            n = struct.unpack('<I', d)[0]
            if n == 8 and not s.err or n == 1:
                s.state, s.fed = n, 0.0
        elif c == 11:
            s.mode = struct.unpack('<II', d)[0]
        elif c == 12:
            p, v, _ = struct.unpack('<fhh', d)
            s.want, s.ff, s.fed = p, v / s.scale, 0.0
        elif c == 13:
            s.want, s.fed = struct.unpack('<ff', d)[0], 0.0
        elif c == 15:
            s.top = struct.unpack('<ff', d)[0]
        elif c == 24:
            s.err = s.why = 0
        elif c == 25 and s.state == 1:
            s.x = struct.unpack('<f', d)[0]
        return []

    def step(s, dt):
        s.t += dt
        s.fed += dt
        if s.state == 8 and s.fed > s.watch:
            s.state, s.why = 1, 0x1000000
        a = 300.0 / s.inertia * dt
        if s.stuck:
            s.v = 0.0
        elif s.state == 8 and not s.off:
            to = s.want * s.gain if s.mode == 2 else s.ff + 25.0 * (s.want - s.x)
            to = min(max(to, -s.top * 1.5), s.top * 1.5)
            s.v += min(max(to - s.v, -a * 10), a * 10)
        else:
            s.v -= s.v * min(dt / 6.0, 1.0)
        s.x += s.v * dt
        if s.off or s.dark:
            return []
        out = []
        n = round(s.t / dt)
        say = lambda c, f, *v: c in s.mute or out.append((s.node << 5 | c, struct.pack('<' + f, *v)))
        n % max(round(0.1 / dt), 1) or say(1, 'IBBBB', s.err, s.state, 0, 0, 0)
        say(9, 'ff', s.x, s.v)
        n % 5 or say(20, 'ff', 0.0, 2.0 + abs(s.v) / 50 if s.state == 8 else 0.0)
        return out


class SimCan:
    """The line with its drives. lose: share of frames that vanish, which a real line only does while a plug is loose."""

    def __init__(s, drives, seed=4):
        import random

        s.D, s.box, s.lose, s.rng = list(drives), [], 0.0, random.Random(seed)

    def send(s, i, data=b'', ask=False):
        assert i < 0x800 and len(data) <= 8
        if s.rng.random() >= s.lose:
            [s.box.extend(d.take(i, data, ask)) for d in s.D]
        return any(not d.off and not d.dark for d in s.D)

    def recv(s):
        out, s.box = [f for f in s.box if s.rng.random() >= s.lose], []
        return out

    def step(s, dt):
        for _ in range(max(1, round(dt / 0.004))):
            for d in s.D:
                s.box += d.step(0.004)


def switch(on):
    """The module of the safety input: its first input follows on()."""
    m = SimModule('DIO8')
    m.inp = lambda i: i == 0 and bool(on())
    return m


def warm(t=28.0):
    """The board with the thermometers of the cabinets: t °C at each, and the 5 V that they get."""
    import air

    m, at = SimModule('AI8'), {int(r['channel']) - 1: r['cabinet'] for r in air.table() if r['program'] == 'line'}
    m.ana = lambda i: 5000.0 if at.get(i) == '5 V' else air.volts(t) if i in at else 0.0
    return m


TURN = 0.005  # s until a module begins to answer. Assumption, only the maker of the TK4S gives it: 5 ms at least


class SimPort:
    """One line with its modules. drop and spoil: share of answers that vanish or arrive wrong. used: seconds that the line was busy."""

    def __init__(s, M, rng, drop=0.0, spoil=0.0, baud=115200):
        s.M, s.rng, s.drop, s.spoil, s.buf = M, rng, drop, spoil, b''
        s.char, s.used, s.wait = 11 / baud, 0.0, 0.02 if baud > 50000 else 0.03

    def flush(s):
        s.buf = b''

    def write(s, q):
        assert crc(q[:-2]) == q[-2:]
        s.used += (len(q) + 7) * s.char + TURN  # with 3.5 characters of silence before and after
        m = s.M.get(q[0])
        if m is None or m.silent or s.rng.random() < s.drop:
            return
        fc, r = m.answer(q[1], q[2:-2])
        r = bytes([q[0], fc]) + r
        r += crc(r)
        if s.rng.random() < s.spoil:
            i = s.rng.randrange(len(r))
            r = r[:i] + bytes([r[i] ^ 1 << s.rng.randrange(8)]) + r[i + 1 :]
        s.buf = r

    def read(s, n):
        r, s.buf = s.buf[:n], s.buf[n:]
        s.used += len(r) * s.char if len(r) == n else s.wait  # modbus.Port waits so long for the rest
        return r


class Act:
    """A small actuator: follows its setpoint, answers with 0 to 3.3 V."""

    def __init__(s, zero, sign, stroke):
        s.zero, s.sign, s.stroke = zero, sign, stroke
        s.x = zero
        s.stuck = False
        s.go = False


def act_(a, lo, hi, rng):
    """However it was fitted: pointing either way, home anywhere in its stroke where the way still fits, stroke up to 1 % off."""
    S = a.get('stroke')
    if not S:
        return Act(3.0 - lo, 1.0, max(20.0, hi - lo + 8))
    assert S > 1.02 * (hi - lo), ('stroke too short', S, lo, hi)
    sg = rng.choice((1.0, -1.0))
    L, U = (-lo, S - hi) if sg > 0 else (hi, S + lo)
    g = min(1.2, (U - L) / 3)
    return Act(rng.uniform(L + g, U - g), sg, S * rng.uniform(0.99, 1.01))


class HomeSwitch:
    """A home switch as it really is: on at the home side of its place, and off again only some way behind it. A turning axis has half a disc for a flag, which comes by at every turn, both its ends late.
    place(): where the axis stands, mm or degrees. off(): how far the switch sits from its drawn place."""

    LATE = dict(
        mm=0.8, degree=6.0
    )  # the most that the data sheet of the lever switch SS-01GL allows, and more than our coil I1 needs at its flags
    PIN = 0.12  # mm, switch with a pin, for an axis with less than 1 mm to its switch

    def __init__(s, a, place, off):
        s.a, s.place, s.off, s.on = a, place, off, None
        s.late = s.PIN if abs(a['edge']) < 1.0 else s.LATE[a['unit']]

    def __call__(s):
        e, turns = s.a['edge'], s.a['unit'] == 'degree'
        x = s.place() * (1 if e > 0 else -1) - abs(e) - s.off()
        if turns:
            x = (x + 180) % 360 - 180
        if x < 0:
            s.on = True
        elif s.late <= x and not (turns and x > 180 - s.late):
            s.on = False
        elif s.on is None:
            s.on = x < s.late
        return s.on


class World:
    """The hardware of the machines in cfg, wired as the terminal tables say."""

    full = L12

    def __init__(s, cfg, table, rng, drop=0.0, spoil=0.0):
        import bus

        s.t = 0.0
        s.small = bus.small(cfg, table)
        s.dr = {}
        s.act = {}
        s.M = {}
        s.kind = {}
        s.sens = {}
        s.dead = set()
        s.drift = 0.0  # share of the stroke by which the small actuators stop beside their setpoint
        s.power = True
        s.off = {}
        s.rng = rng
        s.was = True
        per = {}
        for m, c in cfg['machines'].items():
            for n, a in c['axes'].items():
                for d in a['drives']:
                    per[d] = a
                    lo, hi = a['limits']
                    if a['kind'] == 'servo':
                        s.dr[d] = SimDrive(
                            (
                                (-9e12, 9e12)
                                if a.get('feed') or a.get('turns')
                                else ((lo - 3) * a['per_mm'], (hi + 3) * a['per_mm'])
                            ),
                            gravity=a['per_mm'] * 0.05 if '/Z' in n else 0.0,
                        )
                        s.dr[d].inc = 'edge' in a or bool(
                            a.get('feed') or a.get('turns') and '.' in d
                        )  # the big servos keep their count without power
                        s.off[d] = rng.uniform(-0.3, 0.3) * min(1.0, abs(a.get('edge', 1.5)) / 1.5)
                        if 'edge' in a:
                            h = HomeSwitch(a, lambda d=d: s.place(d), lambda d=d: s.off[d])
                            s.dr[d].sw = lambda d=d, h=h: h() and d not in s.dead
                    elif a['kind'] == 'small':
                        s.act[d] = act_(a, lo, hi, rng)
                        s.act[d].v = 0.0
                        s.act[d].on = -1.0
                        s.act[d].far = hi if hi > 1 else lo
        s.ovens = {}
        for m, c in cfg['machines'].items():
            for n, h in c.get('heaters', {}).items():
                s.ovens[m, '', str(h['sensors'][0][0])] = sim.Oven(m, n, lambda a, m=m: s.coil(m, a), h, c)
        rows = [
            r
            for r in table
            if r['machine'] in cfg['machines'] and (r['module'] in bus.KNOWN or r['module'] in ('TC1', 'LC3'))
        ]
        P = {}
        for r in rows:
            q = SimModule(r['module'])
            q.now = lambda: s.t
            k = r['machine'], r['rail'][-1] if r['machine'] == 'N02' else '', r['slot']
            s.M[k] = q
            P.setdefault(int(r['line']), {})[int(r['address'])] = q
            s.sens[k] = {}
            q.inp = lambda i, k=k: s.sees(k, i)
            q.ana = (
                (lambda i, k=k: int(10 * s.ovens[k].shows(i + 1)))
                if r['module'] == 'TC1'
                else lambda i, k=k: s.shows(k, i)
            )
        s.port = {i: SimPort(M, rng, drop, spoil) for i, M in P.items()}
        s.master = SimMaster(s.dr)
        s.wire = {}
        for d, w in s.small.items():
            u = 'A' if w['machine'] == 'N02' else ''
            for key, (sl, c, kind) in w['w'].items():
                s.wire[(w['machine'], u, sl), c, key] = d
        s.inw = {
            (k, (c - 1) % 8): (key, d)
            for (k, c, key), d in s.wire.items()
            if key in ('at top', 'at bottom', 'ready', 'in position')
        }
        s.anw = {(k, c - 1): d for (k, c, key), d in s.wire.items() if key == 'position'}
        s.outw = {}
        for (k, c, key), d in s.wire.items():
            s.outw.setdefault(d, {})[key] = (k, (c - 1) % 8)
        for m, c in cfg['machines'].items():
            names = sorted(n for n, a in c['axes'].items() if a['kind'] != 'hand')
            for i in c['inputs']:
                k = m, 'A' if m == 'N02' else '', i['slot']
                j = (int(i['channel']) - 1) % 8
                if (k, j) in s.inw:
                    continue
                if not names:
                    s.sens[k][j] = None, 0.0, i['use']
                    continue  # only turned by hand
                h = zlib.crc32((m + i['use']).encode())
                a = c['axes'][names[h % len(names)]]
                s.sens[k][j] = (
                    a['drives'][0],
                    (a['limits'][0] + a['limits'][1]) * (0.2 + 0.6 * (h >> 8) % 100 / 100),
                    i['use'],
                )
        s.per = per
        s.leak = False
        s.valve = {}
        s.press = {}
        for m, c in cfg['machines'].items():
            for q in c.get('acts', {}).values():
                for L in q.values():
                    for a in L:
                        if a.get('level'):
                            s.valve[(m, '', str(a['level'][0])), a['level'][1] - 1] = (m, '', str(a['out'][0])), a[
                                'out'
                            ][1] - (9 if s.M[m, '', str(a['out'][0])].kind == 'DIO8' else 1)

    def coil(s, m, a):
        q = s.M[m, '', str(a[0])]
        q.tick()
        return q.coil[a[1] - (9 if q.kind == 'DIO8' else 1)]

    def place(s, d):
        return (
            s.dr[d].p / s.per[d]['per_mm'] * s.dr[d].dir * s.dr[d].scale
            if d in s.dr
            else s.act[d].v if s.small[d]['how'] != 'follow' else (s.act[d].x - s.act[d].zero) * s.act[d].sign
        )

    def sees(s, k, i):
        if (k, i) in s.inw:
            key, d = s.inw[k, i]
            a = s.act[d]
            return {
                'at top': a.v >= a.far - 0.5,
                'at bottom': a.v <= 0.5,
                'ready': True,
                'in position': a.on >= 0 and s.t - a.on > (max(map(abs, s.per[d]['limits'])) / s.per[d]['rate'] if 'rate' in s.per[d] else 0.15),  # fmt: skip
            }[key]
        x = s.sens[k].get(i)
        return bool(x) and x[0] is not None and x[2] not in s.dead and abs(s.place(x[0])) > abs(x[1])

    def shows(s, k, i):
        v = s.valve.get((k, i))
        if v is not None:
            return 1000 if s.leak else 4200 if s.M[v[0]].coil[v[1]] else 1000
        d = s.anw.get((k, i))
        return (
            s.act[d].x / s.act[d].stroke * s.full if d else s.press.get((k, i), 4000) if s.M[k].range[i] == 3 else 0
        )  # no pressure is 4 mA

    def step(s, dt):
        s.t += dt
        [o.step(dt, s.power) for o in s.ovens.values()]
        if s.power != s.was:
            s.was = s.power
            [
                q.cut(
                    not s.power,
                    (
                        s.rng.uniform(-0.3, 0.3) * min(1.0, abs(s.per[d].get('edge', 1.5)) / 1.5) * s.per[d]['per_mm']
                        if q.inc and not s.power
                        else 0.0
                    ),
                )
                for d, q in s.dr.items()
            ]
        for d, w in s.small.items():
            a = s.act[d]
            o = {
                k: (s.M[r].coil[i] if s.M[r].kind != 'AO8' else s.M[r].hold[i])
                for k, (r, i) in s.outw[d].items()
                if k not in ('position', 'at top', 'at bottom', 'ready', 'in position')
            }
            for r, _ in s.outw[d].values():
                s.M[r].tick()
            if not s.power or a.stuck:
                continue
            if w['how'] == 'follow' and o['setpoint'] >= 3900:
                q = s.per[d]
                z = min(max((o['setpoint'] / 1000 - 4) / 16 + s.drift, 0.0), 1.0) * a.stroke
                b = q.get('inpos', 0.2) - 0.15 * q.get('stroke', 30.0) / 30 if 'speed' in q else 0.02
                v = 1.2 * q.get('speed', 50.0)
                a.go = abs(z - a.x) > (0.3 * b if a.go else 0.8 * b)
                if a.go:
                    a.x += max(-v * dt, min(v * dt, z - a.x))
            elif w['how'] == 'winch' and o['brake']:
                assert not (o['up'] and o['down'])
                a.v = min(max(a.v + (o['up'] - o['down']) * s.per[d].get('rate', 100.0) * dt, 0.0), a.far)
            elif w['how'] == 'grip':
                a.on = (a.on if a.on >= 0 else s.t) if o['start'] else -1.0
            elif w['how'] == 'pulse':
                a.v = a.far if o['on'] else 0.0

    def cal(s):
        """What a faultless bench test would have found."""
        return dict(
            home={},
            edge={
                d: (abs(s.per[d]['edge']) + o) * (1 if s.per[d]['edge'] > 0 else -1)
                for d, o in s.off.items()
                if 'edge' in s.per[d]
            },
            small={
                d: dict(zero=a.zero, sign=a.sign, stroke=a.stroke, lo=0.0, hi=float(s.full)) for d, a in s.act.items()
            },
        )


def rig(cfg, table, rng, cal=None, **k):
    """World and bus joined: every step of the bus also moves the world."""
    from bus import Bus
    from ethercat import Chain
    from modbus import Line
    import registers

    w = World(cfg, table, rng, **k)
    b = Bus(
        cfg,
        table,
        Chain(w.master, list(w.dr)) if w.dr else None,
        {i: Line(p) for i, p in w.port.items()},
        w.cal() if cal is None else cal,
        lambda: w.power,
        {**registers.known(), 'TC1': TC},
    )
    old = b.step

    def step(dt):
        w.step(dt)
        old(dt)

    b.step = step
    [step(0.01) for _ in range(30)]
    return w, b
