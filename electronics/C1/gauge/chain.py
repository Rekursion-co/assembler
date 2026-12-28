"""The whole chain of the touch probe, calculated: ball, star of three arms, gauges, converter, program of the card, registers, driver of the control computer.

The program of the card runs as its twin in program.py. The driver is the real one, design/Control/cellbus.py.
python chain.py           works everything out and writes budget.csv, figures.csv, faults.csv, constants.csv, star.svg, parts/*.dxf, core/tests/same.txt and the tables in README.md
python chain.py --check   says whether the saved files are old and whether every limit is met
python chain.py --test    changes the program, the wiring and the probe in ways that are wrong. Each has to be noticed
"""

import csv
import io
import json
import math
import pathlib
import random
import re
import struct
import sys
import types

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(ROOT / 'design/Control')]
import program as P  # noqa: E402
import star as St  # noqa: E402

BALL_Z = 1498.0  # middle of the ball in the gauge cell
CARD = 'M3'  # its name in the wire lists of the gauge cell
SAME_PRICE = {  # name in price.csv: name in design/Gauge/inputs/prices.csv and how many ours it holds
    'strain gauge': ('eight strain gauges', 8),
    'stylus': ('stylus M2 with a ball of 2 mm', 1),
    'star': ('star of the probe', 1),
    'ring': ('ring of the probe', 1),
    'plate of the hub': ('hub plate of the probe', 1),
    'board': ('board of the probe', 1),
    'glue': ('glue for strain gauges', 1),
    'epoxy': ('epoxy of two parts', 1),
    'ten sheets': ('spring steel sheet 0.2 mm', 1),
}
STEPS = 128 * 2**23  # steps of the converter for 1 V/V
WAYS = {'x': (1, 0, 0), 'x back': (-1, 0, 0), 'y': (0, 1, 0), 'y back': (0, -1, 0), 'down': (0, 0, -1)}


def rows(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def table(head, body):
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(head)
    w.writerows(body)
    return f.getvalue()


def digits(a):
    """Seven digits, so that every computer gets the same numbers from here on."""
    return np.vectorize(lambda v: float(f'{v:.6e}'))(a)


class Truth:
    """What the three arms show for a push along one of the ways, as curves through points of the star."""

    def __init__(s, q):
        s.q, s.star = q, St.Star(q, BALL_Z - q['star_z_mm'])
        s.lever = BALL_Z - q['star_z_mm']
        at = np.array([0.1, 0.25, 0.4, 0.55, 0.7, 0.9, 1.2, 1.5])
        s.curve, s.force = {}, {}
        for n, way in WAYS.items():
            v = [s.star.push(way, a) for a in at]
            shown = digits([x[0] for x in v])
            # odd and even powers: a push the other way is not the mirror of this one
            s.curve[n] = np.linalg.lstsq(np.stack([at**k for k in range(1, 7)], 1), shown, rcond=None)[0]  # fmt: skip
            s.force[n] = dict(zip(at, [x[1] for x in v]))
            s.curve[n] = digits(s.curve[n])
        s.slope = digits(s.star.slope())
        s.breaks = s.star.breaks_at(WAYS['down'])
        s.breaks_aside = min(s.star.breaks_at(WAYS[w], 6.0) for w in ('x', 'y'))

    def arms(s, way, a):
        a = min(a, 1.6)
        return sum(s.curve[way][k - 1] * a**k for k in range(1, 7)) if a > 0 else np.zeros(3)


def constants(t):
    """What a person measures when the probe is set up: slopes from small pushes, bend of the line from far ones."""
    inv = np.linalg.inv(t.slope)  # mm for 1 V/V
    slope = [[round(v * 1e6 / STEPS * 65536) for v in r] for r in inv]
    cubic = []
    for axis, ways in enumerate((('x', 'x back'), ('y', 'y back'), ('down',))):
        a, b = [], []
        for w in ways:
            for d in np.linspace(0.1, 0.55, 10):
                v = float(inv[axis] @ t.arms(w, d)) * 1e6
                a.append(v**3 / 2**64)
                b.append(v - d * 1e6 * WAYS[w][axis])
        cubic.append(round(float(np.dot(a, b) / np.dot(a, a))))
    return slope, cubic


class Bench:
    """One card with its probe. `ball` gives way and push in mm for a time in ms. Faults are switched on by name."""

    def __init__(s, t, seed=1, noise=1.0, kept=None, only_probe=True):
        s.t, s.q, s.r = t, t.q, random.Random(seed)
        q = s.q
        s.noise = noise
        s.off = [s.r.uniform(-1, 1) * q['gauge_off'] / 2 for _ in range(3)]  # V/V of each arm against the pair at rest
        s.clock = 1 + s.r.uniform(-1, 1) * q['clock_off']
        s.gain = 1 + s.r.uniform(-1, 1) * q['gain_off']
        s.phase = s.r.uniform(0, 6.28)
        slope, cubic = CONST
        kept = kept if kept is not None else [round(v * STEPS * s.gain) for v in s.off]
        s.card = P.Card(P.Constants(slope, cubic, kept))
        s.ms, s.fault, s.moved = 0.0, set(), np.zeros(3)
        s.ball = lambda ms: ('x', 0.0)
        s.only = only_probe
        s.last = 0
        s.sensor, s.next_sample, s.next_pulse, s.told = Sensor(s), 0.0, 0.0, None
        s.shake, s.angle = 0.0, 40.0
        s.stuck = 1000

    def volts(s, ms):
        """V/V of the three arms and of the pair at rest, each from 0 V."""
        way, a = s.ball(ms)
        v = s.t.arms(way, a) + np.array(s.off) + s.moved
        return [0.5 + x for x in v] + [0.5]

    def code(s, reg0, reg1, ms):
        q, f = s.q, s.fault
        v = s.volts(ms)
        for k in range(4):  # a wire that is off leaves the capacitor alone, and the current of the test charges it
            if f'wire {k + 1}' in f:
                late = P.BEFORE_US / 1000 + q['convert_ms'] / 2
                v[k] = 0.5 + (q['burn_uA'] * late / q['filter_nF'] / q['supply_V'] if reg1 & 1 else 0)
        if 'supply wire' in f:
            v = [0.0] * 4
        if 'return wire' in f:
            v = [1.0] * 4
        if 'gauge open' in f:
            v[1] = 1.0
        pairs = {0x2: (0, 3), 0x4: (1, 3), 0x5: (2, 3)}
        n = reg0 >> 4
        if n in pairs:
            a, b = pairs[n]
            hum = q['hum_uV'] * math.sin(2 * math.pi * 0.05 * ms + s.phase) * s.noise
            wild = s.r.gauss(0, q['noise_uV']) * s.noise
            x = ((v[a] - v[b]) + (hum + wild) * 1e-6 / q['supply_V']) * STEPS * s.gain
            if 'wild' in f:
                x += 400_000
                f.discard('wild')
        else:
            extra = q['burn_uA'] * 1e-6 * (q['gauge_ohm'] / 2 + q['series_ohm']) / q['supply_V'] if reg1 & 1 else 0
            x = min(v[n - 8] + extra, 1.0) * 2**23
        if 'same numbers' in f:
            x = s.stuck * (1 + n)
        return max(-(2**23), min(2**23 - 1, round(x)))

    def run(s, ms, watch=None):
        """Goes on for so many ms. `watch(bench)` is called after every conversion and ends the run when it says True."""
        end = s.ms + ms
        while s.ms < end:
            reg0, reg1, rest = s.card.probe.ask()
            long = s.q['convert_ms'] * s.clock
            s.ms += rest / 1000 + long + 0.03  # talking to the converter
            now = int(s.ms)
            if 'converter silent' not in s.fault and 'program stands' not in s.fault:
                s.card.probe.converted(now, s.code(reg0, reg1, s.ms - long / 2))
            if not s.only and 'program stands' not in s.fault:
                s.others()
            if 'program stands' not in s.fault:
                s.card.tick(now)
            if watch and watch(s):
                return True
        return False

    def others(s):
        while s.next_sample <= s.ms:
            s.sensor.sample(s.next_sample)
            s.next_sample += 4.0
        for _ in range(2):
            q = s.card.shake.next(int(s.ms))
            if q:
                s.card.shake.answer(int(s.ms), s.sensor.talk(*q))
        while s.next_pulse <= s.ms:
            s.next_pulse += 1.0
            if 'wrist wire' not in s.fault:
                period = 32_000 if 'pulses of another kind' not in s.fault else 20_000
                parts = 16 + (s.angle + s.r.gauss(0, s.q['wrist_rms_deg']) * s.noise) % 360 / 360 * 4096
                if 'magnet gone' in s.fault:
                    parts = 12
                s.card.wrist.pulse(int(s.ms), period, round(period * parts / 4119))


class Sensor:
    """ADXL355 as its data sheet describes it."""

    def __init__(s, bench):
        s.b, s.set, s.new, s.v = bench, {}, False, [0, 0, 256_000]

    def sample(s, ms):
        if s.set.get(0x2D) != 0 or 'sensor stands' in s.b.fault:
            return
        rms = s.b.q['sensor_noise_ug'] * 1e-6 * math.sqrt(s.b.q['sensor_Hz']) * 256_000 * s.b.noise
        a = s.b.shake / 9806.65 * 256_000 * math.sin(2 * math.pi * s.b.q['arm_Hz'] * ms / 1000)
        lie = 0.6 if 'sensor hangs loose' in s.b.fault else 1.0
        base = [a, 0.3 * a, 256_000 * lie]
        s.v = [round(x + s.b.r.gauss(0, rms)) for x in base] if 'sensor repeats' not in s.b.fault else s.v
        s.new = True

    def talk(s, reg, value, n):
        if 'sensor wire' in s.b.fault:
            return None
        if value is not None:
            if reg == 0x2F:
                s.set = {0x2D: 1}
            else:
                s.set[reg] = value
            return b''
        if reg == 0:
            return bytes(P.ID) if 'other sensor' not in s.b.fault else bytes([0xAD, 0x1D, 0xFF])
        d = b''.join(((x & 0xFFFFF) << 4).to_bytes(3, 'big') for x in s.v)
        out = bytes([int(s.new), 0, 7, 0]) + d
        s.new = False
        return out


def driver():
    """The function of the control program that reads the card."""
    import cellbus

    s = types.SimpleNamespace(now=0.0)
    q = types.SimpleNamespace(val=[])

    def read(bench, channel):
        s.now = bench.ms / 1000
        w = bench.card.words()[:9]
        q.val = [v - 65536 if v > 32767 else v for v in w]  # it asks for whole numbers with a sign
        return cellbus_board(cellbus)(s, q, (None, None, channel))

    return read


def cellbus_board(m):
    for c in vars(m).values():
        if isinstance(c, type) and hasattr(c, '_board'):
            return c._board
    raise SystemExit('design/Control/cellbus.py has no reader for the card any more')


class Port:
    """The line between the real driver and the simulated card. Keeps the last question and answer."""

    def __init__(s, bench):
        s.b, s.q, s.a, s.left = bench, b'', b'', b''

    def flush(s):
        s.left = b''

    def write(s, q):
        import modbus

        at, n = struct.unpack('>HH', q[2:6])
        a = bytes([q[0], q[1], 2 * n]) + struct.pack(f'>{n}H', *s.b.card.words()[at : at + n])
        s.q, s.a = q, a + modbus.crc(a)
        s.left = s.a

    def read(s, n):
        r, s.left = s.left[:n], s.left[n:]
        return r


def push(b, way, a, ms):
    """The arm drives the ball to `a` mm in 0.2 s and rests there."""
    t0, (_, a0) = b.ms, b.ball(b.ms)
    b.ball = lambda now: (way, a0 + (a - a0) * min(1.0, (now - t0) / 200))
    b.run(ms)


def touches(t, n, seed=5):
    """So many pairs of touches, master and part, as the control program does them. Gives the errors of one touch in um for each way."""
    r, out = random.Random(seed), {}
    settle, read = PROCESS['settle_s'] * 1000, driver()
    for w in ('x', 'y', 'down'):
        e, whole, aside = [], [], 0.0
        for _ in range(n):
            b = Bench(t, seed=r.randrange(10**9))
            b.run(500)
            got = []
            for d in (0.0, r.gauss(0, 1) * t.q['differ_mm']):
                a = t.q['push_mm'] + d
                felt = a * (1 + r.gauss(0, t.q['creep_part']))
                push(b, w, felt, 200 + settle)
                v = read(b, 1)
                if v is None:
                    raise SystemExit('a good probe is reported as broken')
                got.append((v - a) * 1000)
                aside = max(aside, math.dist(b.card.probe.value, [x * a * 1e6 for x in WAYS[w]]) / 1000)
                push(b, w, 0.0, 700)
            e.append((got[1] - got[0]) / math.sqrt(2))
            whole.append(abs(got[0]))
        out[w] = (float(np.sqrt(np.mean(np.square(e)))), float(np.max(np.abs(e))), max(whole), aside)
    return out


def budget(t):
    """One sigma of one touch in um, part by part, for a push from the side and one straight down."""
    q, inv = t.q, np.linalg.inv(t.slope) * 1000  # um for 1 V/V
    lines = []
    hum_left = hum(q)
    for name, axis, way in (('side', 0, 'x'), ('down', 2, 'down')):
        row = float(np.sqrt((inv[axis] ** 2).sum()))
        same = abs(float(inv[axis].sum()))
        K = q['room_K_min'] * PROCESS['minutes']
        a = q['push_mm']
        g = lambda d: shown(t, way, d, axis)  # noqa: E731, B023
        bend = abs((g(a + 0.05) - g(a - 0.05)) / 0.1 - 1)
        parts = [
            ('noise of the converter', row * q['noise_uV'] * 1e-6 / q['supply_V'] / math.sqrt(P.ROUNDS)),
            ('50 Hz from the cable', row * q['hum_uV'] * 1e-6 / q['supply_V'] * hum_left / math.sqrt(2)),
            ('drift of the zero of the converter', same * q['offset_uV_K'] * K * 1e-6 / q['supply_V']),
            ('drift of its gain', q['gain_K'] * K * a * 1000),
            ('warm joints of copper and constantan', row * q['copper_uV_K'] * q['copper_K'] * 1e-6 / q['supply_V']),
            ('foil and glue remember the last push', q['creep_part'] * a * 1000),
            (
                'line that is not straight',
                bend * q['differ_mm'] * 1000 + 4 * q['bend_ppm'] * 1e-6 * q['differ_mm'] * 1000,
            ),
            ('steps of 0.1 um in the register', 0.1 / math.sqrt(12)),
        ]
        lines += [(name, *p) for p in parts]
        board = math.sqrt(sum(v * v for n, v in parts if n != 'foil and glue remember the last push'))
        lines += [(name, 'card alone', board), (name, 'together', math.sqrt(sum(v * v for _, v in parts)))]
    return lines


def hum(q):
    """What the mean over one window leaves of 50 Hz, for the worst speed of the converter's clock."""
    worst = 0.0
    for clock in np.linspace(1 - q['clock_off'], 1 + q['clock_off'], 41):
        p, at, t = P.Probe(P.Constants([[1] * 3] * 3, [0] * 3, [0] * 3)), [], 0.0
        long = q['convert_ms'] * clock
        while len(at) < P.ROUNDS:
            reg0, _, rest = p.ask()
            t += rest / 1000 + long + 0.03
            if reg0 == P.ARMS[0]:
                at.append(t - long / 2)
            p.converted(int(t), 5036 * 2**23 // 10000)
        worst = max(worst, abs(np.mean(np.exp(2j * math.pi * 0.05 * np.array(at)))))
    return float(worst * np.sinc(0.05 * q['convert_ms']))


def shown(t, way, d, axis):
    """What the program makes of a push of d mm, without any noise, in mm."""
    slope, cubic = CONST
    p = P.Probe(P.Constants(slope, cubic, [0] * 3))
    return abs(p.nm([round(v * STEPS * 256) for v in t.arms(way, d)], [0] * 3)[axis]) / 1e6


def approach(t):
    """The part stands 3 mm closer than planned and the ball meets it at full speed."""
    q = t.q
    v = math.sqrt(PROCESS['touch_ms2'] * 1000 * q['last_mm'])  # mm/s in the middle of the last way
    late = []
    for way in ('x', 'down'):
        for seed in range(12):
            b = Bench(t, seed=seed)
            b.run(900)
            t0 = b.ms + 1 + seed * 3.7
            b.ball = lambda now: (way, max(0.0, (now - t0) / 1000 * v))  # noqa: B023
            b.run(400, lambda b: b.card.probe.touched())
            late.append(b.ms - t0 - P.TOUCH / 1e6 / v * 1000)
    wait = max(late) + q['bus_ms'] + q['tick_ms']
    stop = v * v / (2 * PROCESS['accel_ms2'] * 1000)
    return dict(speed=v, card_ms=max(late), wait_ms=wait, stop_mm=stop, push_mm=P.TOUCH / 1e6 + v * wait / 1000 + stop)


# --- planted faults: name, what goes wrong, which registers have to show it, and within what time
def fault_cases(t):
    def plain(name):
        return lambda b: b.fault.add(name)

    def bent(b):
        b.moved = t.arms('down', 0.08)

    def tilt(b):
        t0 = b.ms
        b.ball = lambda now: ('x', (now - t0) / 200)

    def deep(b):
        t0 = b.ms
        b.ball = lambda now: ('down', (now - t0) / 200)

    def bare(b):
        b.card.c.known = False

    return [
        ('wire of arm 1 broken', plain('wire 1'), 1, 'open wire', 300),
        ('wire of arm 2 broken', plain('wire 2'), 1, 'open wire', 300),
        ('wire of arm 3 broken', plain('wire 3'), 1, 'open wire', 300),
        ('wire of the pair at rest broken', plain('wire 4'), 1, 'open wire', 300),
        ('supply wire of the probe broken', plain('supply wire'), 1, 'open wire', 300),
        ('return wire of the probe broken', plain('return wire'), 1, 'open wire', 300),
        ('one gauge torn', plain('gauge open'), 1, 'open wire', 300),
        ('ball pushed too far from the side', tilt, 1, 'too far', 300),
        ('ball pushed too far straight down', deep, 1, 'too far', 300),
        ('converter silent', plain('converter silent'), 1, 'silent', 100),
        ('converter repeats its numbers', plain('same numbers'), 1, 'stuck', 200),
        ('star bent by 0.08 mm, seen at the next start', bent, 1, 'zero wandered', 1500),
        ('no constants in the memory', bare, 1, 'no constants', 10),
        ('shake sensor does not answer', plain('sensor wire'), 2, 'silent', 700),
        ('shake sensor of another kind, seen at the next start', plain('other sensor'), 2, 'other sensor', 1500),
        ('shake sensor stands still', plain('sensor stands'), 2, 'silent', 700),
        ('shake sensor repeats its numbers', plain('sensor repeats'), 2, 'stuck', 100),
        ('shake sensor hangs loose', plain('sensor hangs loose'), 2, 'tilted', 1200),
        ('wire of the wrist sensor broken', plain('wrist wire'), 3, 'silent', 40),
        ('magnet of the wrist gone', plain('magnet gone'), 3, 'sensor says error', 20),
        ('pulses of the wrist sensor too short', plain('pulses of another kind'), 3, 'wrong length', 20),
        ('program stands still', plain('program stands'), 0, 'counter', 700),
    ]


BITS = {
    1: ['open wire', 'too far', 'silent', 'stuck', 'zero wandered', 'no constants', 'no zero yet'],
    2: ['silent', 'other sensor', 'stuck', 'tilted', 'window not full'],
    3: ['silent', 'sensor says error', 'wrong length', 'window not full'],
}


def faults(t, only=''):
    """Each fault alone on a card that worked before. The driver of the control computer has to get no value from that channel."""
    out = []
    for name, act, channel, reason, most in fault_cases(t):
        if only not in name:
            continue
        b, read = Bench(t, seed=3, only_probe=False), driver()
        b.run(1600)
        before = all(read(b, c) is not None for c in (1, 2, 3))
        act(b)
        if 'seen at the next start' in name:
            c, moved, f = b.card.c, b.moved, b.fault
            b = Bench(t, seed=3, only_probe=False, kept=c.zero)
            b.moved, b.fault = moved, f
            b.run(1600)
        t0, seen = b.ms, None
        while b.ms - t0 < most and seen is None:
            b.run(5)
            values = [read(b, c) for c in ((1, 2, 3) if channel == 0 else (channel,))]
            w = b.card.words()
            if channel == 0:
                hit = all(v is None for v in values)
            else:
                hit = values[0] is None and w[[9, 12, 13][channel - 1]] >> BITS[channel].index(reason) & 1
            seen = b.ms - t0 if hit else None
        others = channel == 0 or all(b.card.words()[2] >> c - 1 & 1 for c in (1, 2, 3) if c != channel)
        # repaired: everything has to come back without a new start
        b.fault, b.moved, b.card.c.known = set(), np.zeros(3), True
        b.ball = lambda ms: ('x', 0.0)
        b.run(2500)
        back = all(read(b, c) is not None for c in (1, 2, 3))
        out.append((name, reason, most, seen, before and others, back))
    return out


def creep(t):
    """The control program looks for a part in steps of 0.05 mm: the error in um at once after a step, 0.1 s and 0.3 s later."""
    b, out = Bench(t, seed=8), []
    b.run(500)
    push(b, 'x', 0.05, 200)
    for wait in (0, 100, 200):
        if wait:
            b.run(wait)
        out.append(math.dist((0, 0, 0), b.card.probe.value) / 1000 - 50)
    return out


def rest(t):
    """The zero follows a slow drift, and it does not eat a push that lies close to zero for a few seconds. Both in um."""
    b, whole = Bench(t, seed=9, noise=0.3), t.arms('down', 0.01)
    b.run(500)
    t0 = b.ms
    while b.ms - t0 < 40_000:
        b.moved = whole * (b.ms - t0) / 1_500_000  # 0.4 um a minute
        b.run(100)
    follows = abs(b.card.probe.value[2]) / 1000
    b = Bench(t, seed=9, noise=0.3)
    b.run(500)
    push(b, 'down', 0.004, 5_000)
    return follows, abs(abs(b.card.probe.value[2]) / 1000 - 4)


def lines_of(t):
    """What the shake and the wrist show for known shaking and turning."""
    out, read = [], driver()
    for a in (0.0, 3.0, 8.0, 20.0):
        b = Bench(t, seed=11, only_probe=False)
        b.shake, b.angle = a, 40.0 + a
        b.run(2500)
        out.append((a, read(b, 2), 40.0 + a, read(b, 3)))
    b = Bench(t, seed=12, only_probe=False)
    b.angle = 359.99  # half of the values lie past the zero
    b.run(1600)
    out.append((0.0, read(b, 2), 359.99, read(b, 3)))
    return out


def wiring(W):
    """Every wire at a terminal of C1 that carries the right net, no terminal with two wires, no input without a job."""
    nets = {f'{r["part"]}.{r["pin"]}': r['net'] for r in rows(HERE.parent / 'made/netlist.csv')}
    bad, used = [], {}
    for r in W:
        if not r['terminal']:
            continue
        if nets.get(r['terminal']) != r['net']:
            bad.append(
                f'{r["cable"]} {r["wire"]}: terminal {r["terminal"]} carries {nets.get(r["terminal"])}, not {r["net"]}'
            )
        if r['terminal'] in used:
            bad.append(f'{r["terminal"]} holds {used[r["terminal"]]} and {r["cable"]} {r["wire"]}')
        used[r['terminal']] = f'{r["cable"]} {r["wire"]}'
    want = {
        'S1P': 'arm 1',
        'S1N': 'arm 2',
        'S2P': 'arm 3',
        'S2N': 'pair at rest',
        'CAL': 'SDA',
        'SA': 'SCL',
        'SZ': 'PWM',
    }
    for net, wire in want.items():
        if [r['wire'] for r in W if r['net'] == net] != [wire]:
            bad.append(f'net {net} has to carry {wire}, and only that')
    return bad


def built_in(values):
    """The Rust program starts with the calculated constants when its flash is empty."""
    text = (HERE / 'core/src/lib.rs').read_text(encoding='utf-8')
    text = text[text.index('impl Default for Constants') :]
    got = [int(v) for v in re.findall(r'-?\d+', text[text.index('slope:') : text.index('zero:')])]
    return [] if got == values else [f'core/src/lib.rs has the constants {got}, they are {values}']


def price(P_):
    """The price list against that of the card."""
    card = next(float(r['value']) for r in rows(HERE.parent / 'price.csv') if r['name'] == 'board.each_USD')
    bad = [] if abs(float(P_[0]['each_USD']) - card) < 0.005 else [f'price.csv: the card costs US${card} now']
    cell = {r['item']: r for r in rows(ROOT / 'design/Gauge/inputs/prices.csv')}
    for ours, (theirs, pieces) in SAME_PRICE.items():
        each = next((float(r['each_USD']) for r in P_ if r['name'].startswith(ours)), 0.0)
        if theirs not in cell or abs(pieces * each - float(cell[theirs]['usd'])) > 0.005:
            bad.append(f'price.csv and design/Gauge/inputs/prices.csv do not agree about: {theirs}')
    return bad, {
        g: sum(float(r['count']) * float(r['each_USD']) for r in P_ if r['group'] == g)
        for g in ('card', 'probe', 'once')
    }


def written(files, sums):
    """README.md with its three tables put in anew."""
    text = (HERE / 'README.md').read_text(encoding='utf-8')
    get = lambda n: list(csv.reader(io.StringIO(files[n])))[1:]  # noqa: E731
    B = {(a, n): v for a, n, v in get('budget.csv')}
    names = list(dict.fromkeys(n for _, n in B))
    parts = {
        'budget': ['| Part of the error | from the side, um | straight down, um |', '|---|---|---|']
        + [f'| {n} | {B["side", n]} | {B["down", n]} |' for n in names],
        'figures': ['| Calculated or simulated | |', '|---|---|']
        + [f'| {n} | {v} {u} |' for n, v, u in get('figures.csv')],
        'faults': ['| Planted fault | Shown as | Seen after |', '|---|---|---|']
        + [f'| {n} | {r} | {s} ms |' for n, r, _, s in get('faults.csv')],
        'price': ['| | US$ |', '|---|---|']
        + [
            f'| the card, two terminals and the better cable | {sums["card"]:.2f} |',
            f'| gauges, stylus, sheet parts and board of the probe | {sums["probe"]:.2f} |',
            f'| glue and sheet, bought once and enough for many probes | {sums["once"]:.2f} |',
        ],
    }
    for n, lines in parts.items():
        a, b = text.index(f'<!-- {n} -->') + len(f'<!-- {n} -->'), text.index(f'<!-- end of {n} -->')
        text = text[:a] + '\n' + '\n'.join(lines) + '\n' + text[b:]
    return text


def vectors(t):
    """Three runs of the program, conversion by conversion, for the test of the Rust program."""
    import modbus

    out = []
    slope, cubic = CONST
    out.append(('constants', *[v for r in slope for v in r], *cubic, 111, -222, 333, 2560))
    b = Bench(t, seed=21, only_probe=False, kept=[111, -222, 333])
    b.off = [v / STEPS for v in (111, -222, 333)]
    real, talk = b.card.probe.converted, b.card.shake.answer
    pulse = b.card.wrist.pulse

    def converted(now, code):
        reg0, reg1, rest = b.card.probe.ask()
        out.append(('c', now, code, reg0, reg1, rest))
        real(now, code)

    def answer(now, data):
        out.append(('a', now, '' if data is None else 'x' + bytes(data).hex()))
        talk(now, data)

    def beat(now, period, high):
        out.append(('p', now, period, high))
        pulse(now, period, high)

    b.card.probe.converted, b.card.shake.answer, b.card.wrist.pulse = converted, answer, beat
    was = b.card.tick
    count, port = [0], Port(b)
    line = modbus.Line(port)

    def tick(now):
        was(now)
        out.append(('t', now))
        count[0] += 1
        if count[0] % 25 == 0:
            out.append(('w', *b.card.words(), *b.card.probe.zero))
            if line.words(b.card.c.address, 4, 0, 9) != b.card.words()[:9]:  # asked as cellbus.py does
                raise SystemExit('the driver reads other numbers than the card has sent')
            out.append(('q', port.q.hex(), port.a.hex()))

    b.card.tick = tick
    b.shake = 5.0
    b.run(700)
    b.angle = 359.98
    push(b, 'y back', 0.3, 500)
    b.fault.add('wild')
    push(b, 'y back', 0.0, 300)
    b.fault.add('wire 2')
    b.run(260)
    b.fault.clear()
    push(b, 'down', 1.3, 400)
    push(b, 'down', 0.0, 500)
    b.fault |= {'converter silent', 'sensor wire', 'wrist wire'}
    b.run(120)
    b.fault.clear()
    b.run(900)
    return out


def replay(lines):
    """Gives a fresh card nothing but the table, as core/tests/same.rs does. What the simulation has fed in and not written down shows here."""
    wrong, faults, first = [], [0, 0, 0], lines[0]
    c = P.Card(P.Constants([first[1:4], first[4:7], first[7:10]], first[10:13], first[13:16], first[16]))
    for i, (kind, *v) in enumerate(lines[1:]):
        if kind == 'c':
            if c.probe.ask() != tuple(v[2:]):
                wrong.append(f'line {i}: asks for {c.probe.ask()}')
            c.probe.converted(*v[:2])
        elif kind == 'a':
            if c.shake.next(v[0]) is None:
                wrong.append(f'line {i}: nothing to ask')
            c.shake.answer(v[0], bytes.fromhex(v[1][1:]) if v[1] else None)
        elif kind == 'p':
            c.wrist.pulse(*v)
        elif kind == 't':
            c.tick(*v)
        elif kind == 'w':
            if [*c.words(), *c.probe.zero] != v:
                wrong.append(f'line {i}: registers {c.words()}, and the table has {v[: P.WORDS]}')
            faults = [a | v[k] for a, k in zip(faults, (9, 12, 13))]
        elif struct.unpack('>9H', bytes.fromhex(v[1])[3:21]) != tuple(c.words()[:9]):
            wrong.append(f'line {i}: answer')
    # open wire, too far and silent have to be in it, or the comparison would prove little
    if faults[0] & 7 != 7 or not faults[1] & 1 or not faults[2] & 1:
        wrong.append(f'the table does not show every fault: {faults}')
    return wrong


def check_vectors(t, bad, spoil=lambda v: v):
    V = spoil(vectors(t))
    wrong = replay(V)
    bad += [f'core/tests/same.txt: {w}' for w in wrong[:10]]
    return V


PROCESS = {r['name']: float(r['value']) for r in rows(ROOT / 'design/Gauge/inputs/process.csv')}
SIGNAL = json.loads((ROOT / 'design/Control/cells/Gauge.json').read_text(encoding='utf-8'))['signals']['Probe body']
CONST = None


# --- checks: each gives lines of figures.csv or another table, and what is wrong
def check_star(t, bad):
    slit, far = St.tight(t.q)
    if slit < 0.3 or far > 17.5:
        bad.append(f'the star does not fit: slit {slit:.2f} mm, arms reach to {far:.1f} mm')
    force = {w: t.force[w][t.q['push_mm']] for w in ('x', 'down')}
    dents = {w: [1000 * St.dent(f, t.q[m], t.q) for m in ('ring_MPa', 'aluminium_MPa')] for w, f in force.items()}
    if force['down'] > 10:
        bad.append(f'the ball presses with {force["down"]:.1f} N')
    bad += St.faults(t.q)
    if t.q['stop_mm'] > t.breaks:
        bad.append(f'the stop is {t.q["stop_mm"]:.2f} mm away and the steel reaches its limit at {t.breaks:.2f} mm')
    if t.q['stop_mm'] < max(t.q['push_mm'], P.FAR[2] / 1e6):
        bad.append('the hub meets its stop before the card says that the push is too far')
    corner = max(math.hypot(*p) for p in St.flats(t.q)['hub'][0].exterior.coords)
    aside = t.q['stop_mm'] / corner * t.lever
    if aside > t.breaks_aside:
        bad.append(
            f'a push from the side ends at the stop after {aside:.1f} mm, the star breaks at {t.breaks_aside:.1f} mm'
        )
    return [
        ('push from the side, force', force['x'], 'N'),
        ('push straight down, force', force['down'], 'N'),
        ('push from the side, dent in aluminium less dent in the steel ring', dents['x'][1] - dents['x'][0], 'um'),
        (
            'push straight down, dent in aluminium less dent in the steel ring',
            dents['down'][1] - dents['down'][0],
            'um',
        ),
        ('push straight down at which the steel reaches its limit', t.breaks, 'mm'),
        ('push from the side at which the hub meets its stop', aside, 'mm'),
        ('push from the side at which the steel reaches its limit', t.breaks_aside, 'mm'),
        ('smallest slit of the star', slit, 'mm'),
        ('arms reach from the middle', far, 'mm'),
    ]


def drawn():
    """Shapes and screws of the probe as design/Gauge draws them."""
    data = ROOT / 'design/Gauge/data'
    return [r for r in rows(data / 'shapes.csv') if r['name'].split(' ')[0] == 'Probe'], [r for r in rows(data / 'screws.csv') if 'Probe star' in r['parts']]  # fmt: skip


def cell_faults(q, shapes, screws):
    """What the drawing of the gauge cell has otherwise than the calculation."""
    num = lambda r: [float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r', 'inner')]  # noqa: E731
    of = lambda name, what='add': [num(r) for r in shapes if r['name'] == name and r['what'] == what]  # noqa: E731
    bad = []

    def same(what, is_, should, off=0.005):
        if abs(is_ - should) > off:
            bad.append(f'design/Gauge: {what} is {is_:.3f}, calculated with {should:.3f}')

    want = 'body', 'cover', 'star', 'ring', 'ring 2', 'hub plate', 'hub plate 2', 'strip', 'board', 'nut', 'stem'
    gone = [n for n in want if not of(f'Probe {n}')]
    if gone or not of('Probe'):
        return [f'design/Gauge does not draw: {", ".join(gone) or "the stylus"}']
    z, half, plate = q['star_z_mm'], q['arm_thick_mm'] / 2, q['plate_mm']
    low = z - half - plate
    body = max(of('Probe body'), key=lambda r: r[6])
    x, y = body[:2]
    same('radius of the body', body[6], q['body_r_mm'])
    for n, a, b in (('star', z - half, z + half), ('ring', low, z - half), ('hub plate', low, z - half), ('ring 2', z + half, z + half + plate), ('hub plate 2', z + half, z + half + plate)):  # fmt: skip
        r = of(f'Probe {n}')[0]
        same(f'lower side of the {n}', r[2], a)
        same(f'upper side of the {n}', r[5], b)
    corner = max(math.hypot(*p) for p in St.flats(q)['hub'][0].exterior.coords)
    seats = [r for r in of('Probe body', 'cut') if r[6] > corner and r[5] > low]
    same('way of the hub to its stop', low - max((r[2] for r in seats), default=-99), q['stop_mm'])
    tip = max(r[5] for r in of('Probe'))
    same('middle of the ball', tip - q['ball_mm'], BALL_Z)
    # nut and stem go down with the hub, and the board lies below them
    under = min(r[2] for n in ('Probe nut', 'Probe stem') for r in of(n)) - q['stop_mm']
    if under < max(r[5] for r in of('Probe board')) + 0.3:
        bad.append('design/Gauge: stem or nut meet the board before the hub meets its stop')
    holes = [r[:2] for r in of('Probe body', 'cut') if r[6] and abs(r[6] - 0.8) < 0.01]
    places = lambda P_: sorted((round(a, 2), round(b, 2)) for a, b in P_)  # noqa: E731
    far = lambda A, B: len(A) != len(B) or any(
        math.dist(a, b) > 0.03 for a, b in zip(places(A), places(B))
    )  # noqa: E731
    if far(holes, [(x + a, y + b) for a, b in St.holes(q)]):
        bad.append('design/Gauge: the holes for the wires of the arms are at other places')
    if far([(float(r['x']), float(r['y'])) for r in screws], [(x + a, y + b) for a, b in St.screws(q)]):
        bad.append('design/Gauge: the screws of the rim are at other places')
    a, b, c, d = St.flats(q)['strip'][0].bounds
    strip = of('Probe strip')[0]
    for n, is_, should in zip(('left', 'near', 'right', 'far'), (strip[0] - x, strip[1] - y, strip[3] - x, strip[4] - y), (a, b, c, d)):  # fmt: skip
        same(f'{n} edge of the strip', is_, should)
    return bad


def cell_wires(W, wires):
    """Do the wire lists of the gauge cell lead the same wires to the same terminals of the card, at the right voltage?"""
    ours = {}
    for r in (r for r in W if r['wire'] != 'screen'):  # the screens stand in cables.csv
        known = '' if r['cable'] in ('bus', 'supply') else r['cable']
        ours[r['terminal']] = known, r['wire'], {'A33': 3.3, '5VS': 5.0, 'L24IN': 24.0}.get(r['net'])
    theirs = {}
    for r in wires:
        for a, b in (('from', 'to'), ('to', 'from')):
            if r[f'{a}_device'] == CARD:
                x = re.search(r'X\d+\.\d', r[f'{a}_terminal'])[0]
                theirs[x] = r[f'{b}_device'], r[f'{b}_terminal'], float(r['volts'])
    bad = []
    for x in sorted(ours.keys() | theirs.keys()):
        if x not in theirs or x not in ours:
            bad.append(f'terminal {x} has a wire only in {"wiring.csv" if x in ours else "design/Gauge/electrical"}')
            continue
        (device, wire, volts), (far, at, seen) = ours[x], theirs[x]
        if device and (device, wire) != (far, at):
            bad.append(f'terminal {x}: {device} {wire} here, {far} {at} in design/Gauge/electrical')
        if volts and abs(volts - seen) > 0.01:
            bad.append(f'terminal {x}: {volts:g} V here, {seen:g} V in design/Gauge/electrical')
    return bad


def check_cell(t, bad):
    bad += cell_faults(t.q, *drawn())
    bad += cell_wires(rows(HERE / 'wiring.csv'), rows(ROOT / 'design/Gauge/electrical/wires.csv'))
    return []


def check_budget(t, bad):
    B = budget(t)
    for a, n, v in B:
        if n == 'together' and v > PROCESS['probe_um']:
            bad.append(f'push from {a}: {v:.3f} um, and the cell counts on {PROCESS["probe_um"]} um')
    return B


def check_touches(t, bad, n=40):
    out = []
    for w, (sigma, most, whole, aside) in touches(t, n).items():
        if sigma > PROCESS['probe_um'] or most > 1.0 or whole > 3.0:
            bad.append(f'simulated touches {w}: {sigma:.3f} um one sigma, worst {most:.2f} um, against the true push {whole:.1f} um')  # fmt: skip
        if aside > 10.0:
            bad.append(f'simulated touches {w}: the push seems to come from another side, {aside:.0f} um off')
        out.append((f'simulated touches, {w}, one sigma', sigma, 'um'))
        out.append((f'simulated touches, {w}, largest error against the true push', whole, 'um'))
    return out


def check_approach(t, bad):
    A = approach(t)
    if A['push_mm'] > t.breaks:
        bad.append(
            f'the ball is pushed {A["push_mm"]:.2f} mm before the axis rests, the star breaks at {t.breaks:.2f} mm'
        )
    if max(P.FAR) / 1e6 > SIGNAL['high'] + 1e-9 or shown(t, 'down', t.breaks, 2) * 1e6 < P.FAR[2]:
        bad.append('the card calls a push too far later than the control program, or later than the star breaks')
    return [
        ('speed at which the ball can meet a part', A['speed'], 'mm/s'),
        ('card shows a touch of 0.05 mm after', A['card_ms'], 'ms'),
        ('card, line and program together', A['wait_ms'], 'ms'),
        ('way to stop', A['stop_mm'], 'mm'),
        ('push until the axis rests', A['push_mm'], 'mm'),
    ]


def check_creep(t, bad):
    e = creep(t)
    if abs(e[1]) > 2 or abs(e[2]) > 0.5:
        bad.append(f'after a step of 0.05 mm the probe is {e[1]:.2f} um off after 0.1 s and {e[2]:.2f} um after 0.3 s')
    return [(f'search in steps of 0.05 mm, error {w} after the step', abs(v), 'um') for w, v in zip(('at once', '0.1 s', '0.3 s'), e)]  # fmt: skip


def check_rest(t, bad):
    follows, eaten = rest(t)
    if follows > 0.15:
        bad.append(f'the zero does not follow a drift: {follows:.2f} um off after 40 s')
    if eaten > 0.15:
        bad.append(f'the zero eats {eaten:.2f} um of a light touch')
    return [('left of a drift of 0.4 um a minute', follows, 'um'), ('light touch of 4 um for 5 s, error', eaten, 'um')]


def check_faults(t, bad, only=''):
    F = faults(t, only)
    for n, r, m, s, sound, back in F:
        if s is None or not sound or not back:
            why = (
                'not noticed'
                if s is None
                else 'does not come back after the repair' if sound else 'a sound sensor is called broken'
            )
            bad.append(f'{n}: {why}')
    return [(n, r, m, '' if s is None else round(s)) for n, r, m, s, _, _ in F]


def check_lines(t, bad):
    out = []
    for a, k, angle, w in lines_of(t):
        if k is None or abs(k - a) > max(0.05 * a, 1.5):
            bad.append(f'shaking of {a} mm/s2 is shown as {k}')
        if w is None or abs((w - angle + 180) % 360 - 180) > 0.05:
            bad.append(f'wrist at {angle} degrees is shown as {w}')
        out.append((f'shaking of {a:g} mm/s2 is shown as', -1 if k is None else k, 'mm/s2'))
    return out[:-1]


def work(t):
    global CONST
    CONST = constants(t)
    bad, files = [], {}
    names = [f'slope_{a}{k}' for a in 'xyz' for k in (1, 2, 3)] + ['bend_x', 'bend_y', 'bend_z']
    values = [v for r in CONST[0] for v in r] + CONST[1]
    unit = lambda i: 'nm for 65536 steps' if i < 9 else 'nm3 / 2^64'  # noqa: E731
    files['constants.csv'] = table(['register', 'name', 'value', 'unit'], [(f'0x{0x600 + 2 * i:04X}', n, v, unit(i)) for i, (n, v) in enumerate(zip(names, values))])  # fmt: skip
    files['budget.csv'] = table(
        ['push', 'part', 'um_one_sigma'], [(a, n, f'{v:.3f}') for a, n, v in check_budget(t, bad)]
    )
    figures = []
    for check in (check_star, check_cell, check_touches, check_approach, check_creep, check_rest, check_lines):
        figures += check(t, bad)
    files['figures.csv'] = table(['what', 'value', 'unit'], [(n, f'{v:.3g}', u) for n, v, u in figures])
    files['faults.csv'] = table(['fault', 'shown_as', 'most_ms', 'seen_after_ms'], check_faults(t, bad))
    bad += wiring(rows(HERE / 'wiring.csv')) + built_in(values)
    files['core/tests/same.txt'] = '\n'.join(','.join(map(str, r)) for r in check_vectors(t, bad)) + '\n'
    files['star.svg'] = St.draw(t.q)
    files |= St.drawings(t.q)
    wrong, sums = price(rows(HERE / 'price.csv'))
    bad += wrong
    files['README.md'] = written(files, sums)
    return bad, files


def test(t):
    """One mistake after the other. Gives how many the checks have noticed."""
    global CONST
    CONST = constants(t)
    good = CONST

    def rewired(change):
        W = rows(HERE / 'wiring.csv')
        change({(r['cable'], r['wire']): r for r in W})
        return wiring(W)

    def move(cable, wire, terminal, net):
        return lambda W: W[cable, wire].update(terminal=terminal, net=net)

    def program(check, **new):
        def run():
            old, bad = {k: getattr(P, k) for k in new}, []
            try:
                for k, v in new.items():
                    setattr(P, k, v)
                check(t, bad)
            finally:
                for k, v in old.items():
                    setattr(P, k, v)
            return bad

        return run

    def set_up(check, change):
        def run():
            global CONST
            slope, cubic = [list(r) for r in good[0]], list(good[1])
            change(slope, cubic)
            CONST, bad = (slope, cubic), []
            check(t, bad)
            CONST = good
            return bad

        return run

    def numbers(check, **new):
        def run():
            old, bad = dict(t.q), []
            t.q.update(new)
            check(t, bad)
            t.q.clear()
            t.q.update(old)
            return bad

        return run

    def method(cls, name, new, check):
        def run():
            old, bad = getattr(cls, name), []
            setattr(cls, name, new(old))
            try:
                check(t, bad)
            finally:
                setattr(cls, name, old)
            return bad

        return run

    def swap(slope, cubic):
        for r in slope:
            r[0], r[2] = r[2], r[0]

    def turned(slope, cubic):
        for r in slope:
            r[1] = -r[1]

    def flat(slope, cubic):
        cubic[2] = 0

    def words(change):
        def new(old):
            def f(s):
                w = old(s)
                change(w)
                return w

            return f

        return new

    def spoiled(keep):
        def run():
            bad = []
            check_vectors(t, bad, lambda V: [r for r in V if keep(r)])
            return bad

        return run

    def drawing(which, **new):
        def run():
            shapes, screws = drawn()
            hit = [r for r in shapes if which(r)]
            if not hit:
                raise RuntimeError('this planted mistake changes nothing')
            for r in hit:
                r.update({k: str(v) for k, v in new.items()})
            return cell_faults(t.q, shapes, screws)

        return run

    def listed(which, **new):
        def run():
            wires = rows(ROOT / 'design/Gauge/electrical/wires.csv')
            hit = [r for r in wires if CARD in (r['from_device'], r['to_device']) and which(r)]
            if not hit:
                raise RuntimeError('this planted mistake changes nothing')
            for r in hit:
                r.update(new)
            return cell_wires(rows(HERE / 'wiring.csv'), wires)

        return run

    few = lambda t, bad: check_touches(t, bad, 3)  # noqa: E731
    one = lambda name: lambda t, bad: check_faults(t, bad, name)  # noqa: E731
    cases = [
        ('5 V at the shake sensor', lambda: rewired(move('Shake sensor', '3.3 V', 'X7.1', '5VS'))),
        ('clock of the shake sensor at terminal B', lambda: rewired(move('Shake sensor', 'SCL', 'X8.1', 'SB'))),
        ('two wires in one terminal', lambda: rewired(move('Wrist angle sensor', 'spare', 'X7.2', 'GND'))),
        ('arms 1 and 3 mixed up in the wiring list', lambda: rewired(move('Probe body', 'arm 1', 'X11.3', 'S2P'))),
        ('the mean never begins again', program(check_approach_and_creep, JUMP=10**9)),
        ('touch shown at 0.5 mm only', program(check_approach, TOUCH=500_000)),
        ('straight down allowed to 1.2 mm', program(check_approach, FAR=(1_200_000,) * 3)),
        ('the zero does not follow', program(check_rest, TRACK=0)),
        ('the zero follows too fast', program(check_rest, TRACK=4_000)),
        ('wires allowed to rest anywhere', program(one('wire of arm 2'), AWAY=6_000)),
        ('no wait for the capacitor before the look at a wire', program(one('wire of arm 2'), BEFORE_US=0, AWAY=600)),
        ('repeated numbers allowed', program(one('converter repeats'), SAME=10**9)),
        ('a silent converter allowed', program(one('converter silent'), SILENT_MS=10**9)),
        ('a bent star allowed', program(one('star bent'), WANDER=10**9)),
        ('any shake sensor allowed', program(one('another kind'), ID=(0xAD, 0x1D, 0xFF))),
        ('shake sensor never set up again', program(one('sensor stands'), AGAIN_MS=10**9)),
        (
            'noise of the shake sensor not taken off',
            method(P.Constants, '__init__', lambda f: lambda s, *a, **k: f(s, *a, **k | dict(floor=0)), check_lines),
        ),
        ('shake sensor scaled for 4 g', program(check_lines, G=128_000)),
        ('error of the wrist sensor not looked at', program(one('magnet'), W_ERROR=0)),
        ('another mark in register 0', program(few, MARK=0x4943)),
        (
            'two registers swapped',
            method(P.Card, 'words', words(lambda w: w.__setitem__(slice(6, 8), w[7:5:-1])), check_lines),
        ),
        ('counter always the same', method(P.Card, 'words', words(lambda w: w.__setitem__(8, 7)), few)),
        ('arms 1 and 3 mixed up in the constants', set_up(few, swap)),
        ('gauges of arm 2 glued the wrong way round', set_up(few, turned)),
        ('line straight down taken as straight', set_up(few, flat)),
        ('glue that forgets nothing', numbers(check_budget, creep_part=0.002)),
        ('star with arms of 0.5 mm', lambda: thick(t.q)),
        ('arms closer to the stem', numbers(check_star, arm_beside_mm=5.0)),
        ('old constants in the Rust program', lambda: built_in([v + 1 for r in good[0] for v in r] + good[1])),
        (
            'pulses after 3 s not written into the table for the Rust program',
            spoiled(lambda r: r[0] != 'p' or r[1] < 3000),
        ),
        ('one conversion missing in the table for the Rust program', spoiled(lambda r: r[:2] != ('c', 1502))),
        ('one answer of the shake sensor missing in the table', spoiled(lambda r: r[0] != 'a' or r[1] > 20)),
        ('stop of the hub 0.3 mm too deep', numbers(check_star, stop_mm=1.25)),
        ('stop of the hub too high', numbers(check_star, stop_mm=0.6)),
        ('ring so wide that it holds the gauges', numbers(check_star, grid_at_mm=14)),
        (
            'body turned with a deeper stop than calculated',
            drawing(lambda r: r['what'] == 'cut' and r['r'] == '12.6' and float(r['z1']) > 1452, z0=1453.1),
        ),
        ('star drawn 1 mm higher', drawing(lambda r: r['name'] == 'Probe star', z0=1456.8, z1=1457.0)),
        ('longer stylus', drawing(lambda r: r['name'] == 'Probe' and r['r'] == '1' and float(r['z1']) > 1490, z1=1504)),
        (
            'one hole for wires at another place',
            drawing(lambda r: r['name'] == 'Probe body' and r['r'] == '0.8' and float(r['y0']) < 2395, x0=5359),
        ),
        ('strip at rest shifted by 2 mm', drawing(lambda r: r['name'] == 'Probe strip', x0=5361.2, x1=5366.2)),
        ('board closer to the stem', drawing(lambda r: r['name'] == 'Probe board' and r['what'] == 'add', z1=1450.5)),
        (
            'ring left out of the drawing',
            lambda: cell_faults(t.q, [r for r in drawn()[0] if r['name'] != 'Probe ring 2'], drawn()[1]),
        ),
        ('one screw of the rim less', lambda: cell_faults(t.q, drawn()[0], drawn()[1][1:])),
        ('5 V at the shake sensor in the cell', listed(lambda r: r['to_device'] == 'Shake sensor', volts='5')),
        (
            'arm 1 at the terminal of arm 3 in the cell',
            listed(lambda r: r['to_terminal'] == 'arm 1', from_terminal='1 X11.3 S+'),
        ),
        ('no wire B from the rail to the card', listed(lambda r: r['to_terminal'] == 'X2.2 B', to_device='XB')),
        (
            'stylus dearer in the list of the cell',
            lambda: price([r | dict(each_USD='25') if 'stylus' in r['name'] else r for r in rows(HERE / 'price.csv')])[
                0
            ],
        ),
        ('card dearer than in the list', lambda: price([r | dict(each_USD='35') for r in rows(HERE / 'price.csv')])[0]),
        ('cable without a screen beside a motor', numbers(few, hum_uV=100.0)),
    ]
    found = 0
    for name, run in cases:
        try:
            bad = run()
        except SystemExit as e:
            bad = [str(e)]
        found += bool(bad)
        print(f'{"noticed" if bad else "NOT NOTICED"}: {name}' + (f' ({bad[0]})' if bad else ''), flush=True)
    print(f'{found} of {len(cases)} planted mistakes noticed')
    return found == len(cases)


def check_approach_and_creep(t, bad):
    check_approach(t, bad)
    check_creep(t, bad)


def thick(q):
    s, bad = St.Star(q | dict(arm_thick_mm=0.5), 39.0), []
    force, peak = s.push(WAYS['down'], q['push_mm'])[1:]
    if force > 10 or peak * q['steel_MPa'] > q['steel_most_MPa']:
        bad.append(f'the ball presses with {force:.0f} N')
    return bad


def main():
    t = Truth(St.inputs())
    if '--test' in sys.argv:
        sys.exit(not test(t))
    bad, files = work(t)
    for n in ('budget.csv', 'figures.csv', 'faults.csv'):
        print(files[n])
    for n, text in files.items():
        p = HERE / n
        if '--check' in sys.argv:
            if not p.exists() or p.read_text(encoding='utf-8') != text:
                bad.append(f'{n} is old: run chain.py')
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8', newline='\n')
    for b in bad:
        print('WRONG:', b)
    if not bad:
        print('chain.py: every limit is met, every planted fault of the sensors is noticed')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
