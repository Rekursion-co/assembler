"""The program of the gauge card a second time, number for number as in core/src: the simulation in chain.py runs it, and core/tests/same.rs asks the Rust program for the same numbers.

Only whole numbers, and every division rounds down, so both have to agree to the last digit.
"""

VERSION = 1
MARK = 0x4942
WORDS = 22  # registers that the card shows
ROUNDS = 32  # of the three arms in one mean: 0.2 s
BETWEEN = 8  # rounds from one look at a wire to the next
JUMP = 5_000  # nm: two rounds in a row so far from the mean, and the mean begins again
STILL = 500  # nm between the older and the newer half
TOUCH = 50_000  # nm
FAR = (900_000, 900_000, 900_000)  # nm along x, y, z, as the control program allows. Straight down the star breaks at 0.95 mm
BACK = 20_000  # nm: so near to zero ends "too far"
FREE = 10_000  # nm: closer to zero than this the ball counts as free and the zero may follow
WANDER = 60_000  # nm that the zero may lie away from the one that was kept
TRACK = 16  # 1/256 of a step of the converter that the zero follows in one round, about 0.5 um a minute
QUIET_MS = 3_000  # before the zero follows. The cell rests the ball for less
SILENT_MS = 50
SAME = 20  # rounds with the same three numbers
FULL = 8_380_000
MIDDLE, AWAY = (
    5_036,
    150,
)  # of 10000: where an input rests while the current of 10 uA looks for a broken wire, and how far off it may be
MOST = 5_000_000  # nm

ARMS = (0x2E, 0x4E, 0x5E)  # register 0 of the converter: arm against the pair at rest, gain 128
LOOKS = (0x81, 0x91, 0xA1, 0xB1)  # one input against 0 V, without the amplifier
RATE, BURN = (
    0xA0,
    0xA1,
)  # register 1: 600 conversions a second, one at a time, and with the current that finds a broken wire
BEFORE_US, AFTER_US = 2_000, 3_500  # for the capacitors at the inputs

OPEN, TOO_FAR, SILENT, STUCK, WANDERED, BLANK, NO_ZERO = (1 << i for i in range(7))


def shift(v, n):
    return (v + (1 << (n - 1))) >> n


def root(v):
    """Whole square root, bit by bit."""
    r, bit = 0, 1 << 62
    while bit > v:
        bit >>= 2
    while bit:
        if v >= r + bit:
            v, r = v - r - bit, (r >> 1) + bit
        else:
            r >>= 1
        bit >>= 2
    return r


class Constants:
    def __init__(s, slope, cubic, zero, floor=2560, address=3, known=True):
        """slope: nm for 65536 steps of the converter, three axes of three arms. cubic: nm3 / 2^64. zero: steps. floor: noise of the shake sensor."""
        s.slope, s.cubic, s.zero = [list(r) for r in slope], list(cubic), list(zero)
        s.floor, s.address, s.known = floor, address, known


class Probe:
    def __init__(s, c):
        s.c = c
        s.step = 0  # place in the round of all conversions
        s.now, s.last, s.held = [0, 0, 0], None, None
        s.ring, s.at, s.n = [[0, 0, 0] for _ in range(ROUNDS)], 0, 0
        s.jumps = s.calm = s.same = s.far = s.count = 0
        s.zero = [v << 8 for v in c.zero]
        s.taken = False
        s.wires, s.look = 15, [0] * 4  # no wire has been looked at yet
        s.too_far, s.heard, s.free_since = False, 0, 0
        s.fast, s.value, s.spread = [0, 0, 0], [0, 0, 0], 0

    def ask(s):
        """Registers 0 and 1 of the next conversion, and the rest in us before it starts."""
        if s.step < 3 * BETWEEN * 4 + 4 and s.step % (3 * BETWEEN + 1) == 3 * BETWEEN:
            return LOOKS[s.step // (3 * BETWEEN + 1)], BURN, BEFORE_US
        return ARMS[s.step % (3 * BETWEEN + 1) % 3], RATE, AFTER_US if s.step % (3 * BETWEEN + 1) == 0 else 0

    def converted(s, now, code):
        s.heard = now
        k, block = s.step % (3 * BETWEEN + 1), s.step // (3 * BETWEEN + 1)
        s.step = (s.step + 1) % (4 * (3 * BETWEEN + 1))
        if k == 3 * BETWEEN:
            s.look[block] = code * 10_000 >> 23
            good = abs(s.look[block] - MIDDLE) <= AWAY
            s.wires = s.wires & ~(1 << block) if good else s.wires | 1 << block
            return
        s.now[k % 3] = code
        if k % 3 == 2:
            s._round(now)

    def tick(s, now):
        if now - s.heard > SILENT_MS:
            s._again(now)

    def silent(s, now):
        return now - s.heard > SILENT_MS

    def _again(s, now):
        s.n = s.at = s.jumps = s.calm = 0
        s.free_since = now

    def _push(s, c):
        s.ring[s.at] = list(c)
        s.at, s.n = (s.at + 1) % ROUNDS, min(s.n + 1, ROUNDS)

    def _sum(s, first, many):
        """Sum of so many rounds, `first` counted from the oldest."""
        t = [0, 0, 0]
        for i in range(first, first + many):
            c = s.ring[(s.at + ROUNDS - s.n + i) % ROUNDS]
            t = [a + b for a, b in zip(t, c)]
        return t

    def nm(s, steps, zero):
        """steps and zero in 1/256 of a step of the converter."""
        out = []
        for m, cubic in zip(s.c.slope, s.c.cubic):
            v = shift(sum(a * (b - z) for a, b, z in zip(m, steps, zero)), 24)
            v = max(-MOST, min(MOST, v))
            q = v >> 6
            out.append(v - ((((q * q >> 12) * cubic) >> 20) * v >> 20))
        return out

    def mean(s):
        return [(v << 8) // max(s.n, 1) for v in s._sum(0, s.n)]

    def _round(s, now):
        s.count = s.count + 1 & 0xFFFF
        c = list(s.now)
        s.same = s.same + 1 if c == s.last else 0
        s.last = c
        s.fast = s.nm([v << 8 for v in c], s.zero)
        if s.n and any(abs(a - b) > JUMP for a, b in zip(s.fast, s.nm(s.mean(), s.zero))):
            s.jumps, s.calm = s.jumps + 1, 0
            if s.jumps == 1:
                s.held = c  # one wild round alone is left out
            else:
                held = s.held
                s._again(now)
                s._push(held)
                s._push(c)
        else:
            s.jumps, s.calm = 0, min(s.calm + 1, ROUNDS)
            s._push(c)
        mean = s.mean()
        s.value = s.nm(mean, s.zero)
        if s.n == ROUNDS:
            half = ROUNDS // 2
            old, new = ([(v << 8) // half for v in s._sum(i, half)] for i in (0, half))
            s.spread = max(abs(a - b) for a, b in zip(s.nm(old, s.zero), s.nm(new, s.zero)))
        else:
            s.spread = MOST
        far = any(abs(v) > f for v, f in zip(s.fast, FAR)) or any(abs(v) >= FULL for v in c)
        s.far = min(s.far + 1, 2) if far else 0
        if s.far == 2:
            s.too_far = True
        elif not far and all(abs(v) < BACK for v in s.value):
            s.too_far = False
        s._zero(now, mean)

    def _zero(s, now, mean):
        if s.wires or s.same >= SAME or not s.still() or s.too_far:
            s.free_since = now
            return
        if not s.taken:
            s.tare()
            return
        if any(abs(v) >= FREE for v in s.value):
            s.free_since = now
        if now - s.free_since >= QUIET_MS:
            s.zero = [z + max(-TRACK, min(TRACK, m - z)) for z, m in zip(s.zero, mean)]

    def still(s):
        return s.calm >= ROUNDS and s.spread < STILL

    def _near(s, at):
        return all(abs(v) <= WANDER for v in s.nm(at, [v << 8 for v in s.c.zero]))

    def tare(s):
        """The ball is free: what is measured now becomes 0. Refused when it moves or when it lies too far from the zero that was kept."""
        at = s.mean()
        if not s.still() or s.wires or not s._near(at):
            return False
        s.zero, s.taken = at, True
        return True

    def new_zero(s):
        """For the person who sets the probe up: the zero to keep, wherever it lies."""
        if not s.still() or s.wires:
            return False
        s.c.zero = [shift(v, 8) for v in s.mean()]
        s.zero, s.taken = [v << 8 for v in s.c.zero], True
        return True

    def faults(s, now):
        return (
            OPEN * (s.wires != 0)
            | TOO_FAR * s.too_far
            | SILENT * s.silent(now)
            | STUCK * (s.same >= SAME)
            | WANDERED * (not s._near(s.zero if s.taken else s.mean()))
            | BLANK * (not s.c.known)
            | NO_ZERO * (not s.taken)
        )

    def touched(s):
        return any(abs(v) >= TOUCH for v in s.fast)


# --- shake sensor ADXL355 on two wires
ID = (0xAD, 0x1D, 0xED)
SET = (
    (0x2F, 0x52, 10),
    (0x2C, 0x01, 0),
    (0x28, 0x04, 0),
    (0x2D, 0x00, 0),
)  # reset; 2 g; 250 a second; go. Last: ms of rest
READ_MS, GONE_MS, AGAIN_MS = 1, 100, 500
BLOCK, BLOCKS = 32, 8
G = 256_000  # steps for one g
S_SILENT, S_OTHER, S_STUCK, S_TILT, S_FRESH = (1 << i for i in range(5))


class Shake:
    def __init__(s, c):
        s.c, s.step, s.wait_until, s.asked = c, 0, 0, False
        s.other = False
        s.heard = 0
        s._again()

    def _again(s):
        s.blocks, s.done = [], [
            0,
            [0, 0, 0],
            [0, 0, 0],
        ]  # finished blocks; number, sums and sums of squares of the one at work
        s.last, s.same = None, 0
        s.amplitude, s.gravity = 0, 0

    def next(s, now):
        """What to say to the sensor now: (register, value to write or None, bytes to read)."""
        if s.asked or now < s.wait_until:
            return None
        s.asked = True
        if s.step < len(SET):
            return SET[s.step][0], SET[s.step][1], 0
        if s.step == len(SET):
            return 0x00, None, 3
        return 0x04, None, 13

    def answer(s, now, data):
        """data None: nobody has answered."""
        s.asked = False
        if data is None:
            s.step, s.wait_until = 0, now + AGAIN_MS
            return
        if s.step < len(SET):
            s.wait_until = now + SET[s.step][2]
            s.step += 1
        elif s.step == len(SET):
            s.other = tuple(data[:3]) != ID
            s.step, s.wait_until = (0, now + AGAIN_MS) if s.other else (s.step + 1, now + READ_MS)
            if not s.other:
                s.heard = now  # it has 0.1 s for its first values, or it would be set up again and again
        else:
            s.wait_until = now + READ_MS
            if data[0] & 1:
                s.heard = now
                v = [data[4 + 3 * i] << 12 | data[5 + 3 * i] << 4 | data[6 + 3 * i] >> 4 for i in range(3)]
                s.sample([x - (1 << 20) if x >> 19 else x for x in v])

    def tick(s, now):
        if s.silent(now):
            s._again()
            if s.step > len(SET):  # it was reset, or stands still: set it up again
                s.step, s.wait_until = 0, now + AGAIN_MS

    def silent(s, now):
        return now - s.heard > GONE_MS

    def sample(s, v):
        s.same = min(s.same + 1, 255) if v == s.last else 0
        s.last = v
        n, a, b = s.done
        s.done = [n + 1, [p + x for p, x in zip(a, v)], [p + x * x for p, x in zip(b, v)]]
        if n + 1 < BLOCK:
            return
        s.blocks = (s.blocks + [s.done])[-BLOCKS:]
        s.done = [0, [0, 0, 0], [0, 0, 0]]
        if len(s.blocks) < BLOCKS:
            return
        n, most, g = BLOCK * BLOCKS, 0, 0
        for i in range(3):
            a, b = sum(q[1][i] for q in s.blocks), sum(q[2][i] for q in s.blocks)
            most = max(most, (n * b - a * a) // (n * n))
            g += (a // n) ** 2
        s.amplitude = root(2 * max(0, most - s.c.floor))
        s.gravity = root(g)

    def shown(s):
        """0.1 mm/s2"""
        return min(32767, shift(s.amplitude * 25_105, 16))

    def faults(s, now):
        full = len(s.blocks) == BLOCKS
        return (
            S_SILENT * s.silent(now)
            | S_OTHER * s.other
            | S_STUCK * (s.same >= 10)
            | S_TILT * (full and not G * 9 // 10 <= s.gravity <= G * 11 // 10)
            | S_FRESH * (not full)
        )


# --- angle sensor of the wrist: pulses with 4119 parts in 1 ms
MEAN = 64
SHORT, LONG = 28_000, 37_000  # ticks of 1/32 us in one pulse
GONE = 20  # ms
W_SILENT, W_ERROR, W_LENGTH, W_FRESH = (1 << i for i in range(4))


class Wrist:
    def __init__(s):
        s.first, s.sum, s.n, s.angle, s.heard, s.bad = 0, 0, 0, 0, 0, W_FRESH

    def pulse(s, now, period, high):
        s.heard = now
        if not SHORT <= period <= LONG or high >= period:
            s.bad, s.n = W_LENGTH, 0
            return
        parts = high * 4119 * 16 // period  # 1/16 of a part
        if parts < 14 * 16:  # 12 parts are always high, four more say that the sensor trusts itself
            s.bad, s.n = W_ERROR, 0
            return
        at = min(max(parts - 256, 0), 65_535)
        if s.n == 0:
            s.first, s.sum = at, 0
        d = (at - s.first + 32_768) % 65_536 - 32_768  # past the zero the short way counts
        s.sum, s.n = s.sum + d, s.n + 1
        if s.n == MEAN:
            at = (s.first + s.sum // MEAN) % 65_536
            s.angle, s.n, s.bad = shift(at * 36_000, 16) % 36_000, 0, 0

    def faults(s, now):
        return W_SILENT * (now - s.heard > GONE) | s.bad


class Card:
    def __init__(s, c):
        s.c, s.probe, s.shake, s.wrist, s.now = c, Probe(c), Shake(c), Wrist(), 0

    def tick(s, now):
        s.now = now
        s.probe.tick(now)
        s.shake.tick(now)

    def words(s):
        """The registers 0 to 21 as the line sees them."""
        p, k, w, now = s.probe, s.shake, s.wrist, s.now
        f = [p.faults(now), k.faults(now), w.faults(now)]
        bits = sum((not x) << i for i, x in enumerate(f)) | p.still() << 3 | p.touched() << 4 | p.taken << 5
        place = [max(-32768, min(32767, (v + 50) // 100)) for v in p.value]
        raw = [h for v in p.now for h in (v >> 16, v)]
        more = [f[0], p.wires, min(p.spread, 65535), f[1], f[2], *raw, p.n, k.gravity * 2510 >> 16]
        return [x & 0xFFFF for x in [MARK, VERSION, bits, *place, k.shown(), w.angle, p.count, *more]]
