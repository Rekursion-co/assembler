"""Finds out by itself in which registers an unknown RS485 module (load cell, temperature, counter) shows its value, because the makers' lists are not available before the modules are bought.
A person puts nothing, one load, two loads and a pull the other way on one channel. The program reads every register each time and keeps the ones that follow. Result: registers.json, used by bus.py.
python registers.py KIND PORT ADDRESS     on the real line, one module alone (never yet done)
python registers.py --test                160 made-up modules with different number formats, dead registers, counters and noise
"""

import json, math, pathlib, struct, sys, random

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
from modbus import Line, Lost, Refused

FILE = H / 'registers.json'
FORM = {
    'float hi': (2, lambda a, b: struct.unpack('>f', struct.pack('>HH', a, b))[0]),
    'float lo': (2, lambda a, b: struct.unpack('>f', struct.pack('>HH', b, a))[0]),
    'int32 hi': (2, lambda a, b: struct.unpack('>i', struct.pack('>HH', a, b))[0]),
    'int32 lo': (2, lambda a, b: struct.unpack('>i', struct.pack('>HH', b, a))[0]),
    'int16': (1, lambda a: struct.unpack('>h', struct.pack('>H', a))[0]),
}
TK4S = dict(
    # Autonics TK series, communication manual of the maker, https://cdn.automationdirect.com/static/manuals/autonics/autonicstkcommunicationsmanual.pdf, read 28 December 2026.
    # Function 4: 03E8h the temperature, 03E9h how many digits stand behind the point. 31000: the sensor is open, 30000 and -30000: outside its range.
    # Its own settings, by hand at its keys: address, 38.4 kbit/s, no parity, one stop bit, sensor K with one digit behind the point. Address and speed come into force after switching on anew
    map=dict(fc=4, form='int16', places=[0x3E8], zero=[0.0], one=[400.0], unit=40.0, digits=(0x3E9, 1)),
    most_baud=38400,
)
UNIT = {'LC3': 1.0, 'TC1': 40.0, 'ENC2': 10.0}  # one step below: a test weight, 40 degrees, 10 mm
STEPS = {
    'LC3': (
        (0.0, 1.0, 2.0, -1.0),
        0.02,
        (
            'nothing on the cell',
            'one test weight on it',
            'two equal test weights on it',
            'pull it the other way with one test weight',
        ),
    ),
    'TC1': (
        (0.0, 1.0, 2.0, None),
        0.12,
        ('sensor in ice water', 'sensor in water of 40 degrees', 'sensor in water of 80 degrees', ''),
    ),
    'ENC2': (
        (0.0, 1.0, 2.0, -1.0),
        0.01,
        (
            'slide at the mark',
            'slide 10 mm to the right of the mark',
            'slide 20 mm to the right',
            'slide 10 mm to the left of the mark',
        ),
    ),
}


def decode(form, w):
    n, f = FORM[form]
    return f(*w[:n])


def dump(line, addr, top=0x140):
    """All registers the module admits to have, in both tables. Blocks get smaller where it refuses."""
    out = {}
    for fc in (3, 4):
        todo = [(a, 16) for a in range(0, top, 16)]
        while todo:
            a, n = todo.pop()
            try:
                out.update({(fc, a + i): v for i, v in enumerate(line.words(addr, fc, a, n))})
            except Refused:
                if n > 1:
                    todo += [(a, n // 2), (a + n // 2, n // 2)]
            except Lost:
                if n > 1:
                    todo += [(a, n // 2), (a + n // 2, n // 2)]
    return out


def find(kind, reads):
    """reads: for every step a list of dumps. Gives every place and format that follows the load, with its error."""
    want, tol, _ = STEPS[kind]
    best = []
    keys = set.intersection(*[set(d) for R in reads for d in R])
    for fc, a in sorted(keys):
        for form, (n, _) in FORM.items():
            if n == 2 and (fc, a + 1) not in keys:
                continue
            V = [[decode(form, [d[fc, a + i] for i in range(n)]) for d in R] for R in reads]
            if not all(math.isfinite(v) and abs(v) < 1e12 for R in V for v in R):
                continue
            m = [sum(R) / len(R) for R in V]
            one = m[1] - m[0]
            noise = max(max(R) - min(R) for R in V)
            if abs(one) < 8 * noise or abs(one) < (1e-3 if n == 2 and form[0] == 'f' else 20):
                continue
            if form.startswith(
                'int32'
            ):  # two registers that do not belong together: the upper half stands still at some other number, or the lower half does not follow
                hi, lo = ([d[fc, a + i] for R in reads for d in R] for i in ((0, 1) if form.endswith('hi') else (1, 0)))
                if (
                    len(set(hi)) == 1
                    and hi[0] not in (0, 65535)
                    or max(lo) - min(lo) < min(1000, abs(one) / 2)
                    or set(lo) <= {0, 65535}
                ):
                    continue
            e = max(abs((m[i] - m[0]) / one - w) for i, w in enumerate(want) if w is not None and i < len(m))
            if e > tol:
                continue
            best.append(
                (round(noise / abs(one) + e, 4) + (0 if n == 2 else 0.002), fc, form, a)
            )  # 32 bits before 16 when both fit: the short one runs over with a larger load
    short = {
        (fc, a): e for e, fc, form, a in best if form == 'int16'
    }  # a 32 bit reading whose upper half alone says the same: the lower half is something else, such as a running counter
    return [
        b
        for b in best
        if not (b[2].startswith('int32') and short.get((b[1], b[3] + (b[2] == 'int32 lo')), 9) <= b[0] + 0.004)
    ]


def learn(kind, line, addr, person, channels):
    """person(text) returns when it is done."""
    got = []
    seen = []
    _, _, words = STEPS[kind]
    for c in range(channels):
        R = []
        for w in words:
            if w:
                person(f'channel {c + 1}: {w}')
                R.append([dump(line, addr) for _ in range(3)])
        g = find(kind, R)
        if not g:
            return None
        got.append({(fc, form, a): e for e, fc, form, a in g})
        seen.append(R)
    fits = []  # all channels use one format, and their places follow each other at equal distance
    for (fc, form, a), e in got[0].items():
        for step in range(FORM[form][0], 33) if channels > 1 else (0,):
            q = [got[i].get((fc, form, a + i * step)) for i in range(channels)]
            if None not in q:
                fits.append((max(q), step, a, fc, form))
    if not fits:
        return None
    e, step, a, fc, form = min(fits)
    n = FORM[form][0]
    mean = lambda R, p: sum(decode(form, [d[fc, p + i] for i in range(n)]) for d in R) / len(R)
    P = [a + i * step for i in range(channels)]
    zero = [mean(R[0], p) for R, p in zip(seen, P)]
    one = [(mean(R[2], p) - z) / 2 for R, p, z in zip(seen, P, zero)]
    return dict(fc=fc, form=form, places=P, zero=zero, one=one, unit=UNIT[kind])


def read(line, addr, m):
    """Values of all channels, as the module gives them."""
    if 'digits' in m and not m.get('asked'):  # a setting of the module that changes the size of all its numbers
        a, want = m['digits']
        got = line.words(addr, m['fc'], a, 1)[0]
        if got != want:
            raise Refused(f'shows {got} digits behind the point and not {want}: set it at its keys')
        m['asked'] = True
    n = FORM[m['form']][0]
    lo, hi = min(m['places']), max(m['places']) + n
    w = None
    if hi - lo <= 16 and not m.get('single'):
        try:
            w = line.words(addr, m['fc'], lo, hi - lo)
        except Refused:
            m['single'] = True  # this module gives only a few registers at a time
    return [decode(m['form'], w[p - lo : p - lo + n] if w else line.words(addr, m['fc'], p, n)) for p in m['places']]


def known():
    return json.loads(FILE.read_text()) if FILE.exists() else {}


class Fake:
    """A made-up module behind the real frames."""

    def __init__(s, rng, kind, ch):
        s.rng, s.kind, s.ch = rng, kind, ch
        s.x = [0.0] * ch
        s.fc = rng.choice((3, 4))
        s.form = rng.choice([f for f in FORM if kind != 'TC1' or f != 'x'])
        n = FORM[s.form][0]
        s.first = rng.choice((0, 0, 2, 7, 16, 30, 64, 100, 256))
        s.step = rng.choice((n, n, n + 2, 8))
        s.block = rng.choice((2, 4, 8, 16, 125))
        s.end = s.first + s.step * ch + rng.randrange(20)
        s.gain = {
            'LC3': rng.choice((-1, 1)) * rng.uniform(300, 4000) if n == 1 else rng.uniform(2000, 90000),
            'TC1': rng.uniform(300, 420),
            'ENC2': 2000.0 if n == 1 else rng.choice((2000.0, 10000.0, 40000.0)),
        }[kind]
        s.zero = {'LC3': rng.uniform(-900, 900), 'TC1': rng.uniform(-5, 5), 'ENC2': 0.0}[kind]
        s.t = 0
        s.junk = [rng.randrange(65536) for _ in range(s.end + 600)]
        s.raw = s.end + 3 if rng.random() < 0.4 else None

    def flush(s):
        s.buf = b''

    def val(s, c):
        return s.zero + s.gain * s.x[c] + s.rng.gauss(0, {'LC3': 2.0, 'TC1': 0.6, 'ENC2': 0.0}[s.kind])

    def cell(s, fc, a):
        n = FORM[s.form][0]
        for c in range(s.ch):
            i = a - s.first - c * s.step
            if fc == s.fc and 0 <= i < n:
                v = s.now[c]
                b = (
                    struct.pack('>f', v)
                    if s.form[0] == 'f'
                    else struct.pack('>i', round(v)) if n == 2 else struct.pack('>h', max(-32768, min(32767, round(v))))
                )
                w = struct.unpack(f'>{n}H', b)
                return w[i] if s.form.endswith('hi') or n == 1 else w[1 - i]
        if s.raw is not None and fc == s.fc and a == s.raw:
            return (
                int(s.now[0] / 7 + s.rng.uniform(-40, 40)) & 0xFFFF
            )  # raw reading of the converter: follows too, but with noise
        return s.junk[a] if a % 5 else (s.junk[a] + s.t) & 0xFFFF if a % 10 else 0

    def write(s, q):
        from modbus import crc

        s.t += 1
        fc = q[1]
        a, n = struct.unpack('>HH', q[2:6])
        top = s.end + 6
        s.now = [s.val(c) for c in range(s.ch)]
        r = (
            bytes([q[0], fc, 2 * n]) + b''.join(struct.pack('>H', s.cell(fc, a + i)) for i in range(n))
            if n <= s.block and a + n <= top
            else bytes([q[0], fc | 0x80, 2])
        )
        s.buf = r + crc(r)

    def read(s, n):
        r, s.buf = s.buf[:n], s.buf[n:]
        return r


def part(a):
    """One share of the made-up modules."""
    seed, N = a
    rng = random.Random(seed)
    bad = []
    for k in range(N):
        kind, ch = rng.choice((('LC3', 4), ('TC1', 2), ('ENC2', 2)))
        f = Fake(rng, kind, ch)
        line = Line(f, 1)
        want = STEPS[kind][0]

        def person(t, S=dict(zip(STEPS[kind][2], want))):
            c = int(t.split()[1][:-1]) - 1
            f.x = [0.0] * ch
            f.x[c] = S[t.split(': ')[1]]

        m = learn(kind, line, 1, person, ch)
        if not m:
            bad.append((k, kind, f.form, f.first, 'not found'))
            continue
        f.x = [rng.uniform(-1.5 if kind != 'TC1' else 0, 3.0) for _ in range(ch)]
        v = read(line, 1, m)
        g = [(a - f.zero) / f.gain for a in v]
        if any(abs(a - b) > 0.03 for a, b in zip(g, f.x)) and not (
            FORM[f.form][0] == 1 and max(abs(x * f.gain + f.zero) for x in f.x) > 32000
        ):
            bad.append((k, kind, f.form, f.first, m, g, f.x))
    return bad


def test(N=160):
    import concurrent.futures as F

    rng = random.Random(5)
    with F.ProcessPoolExecutor(8) as ex:
        bad = [b for L in ex.map(part, [(i, N // 16) for i in range(16)]) for b in L]
    # a dead channel must not be taken for a good one
    f = Fake(rng, 'LC3', 4)
    dead = learn('LC3', Line(f, 1), 1, lambda t: None, 4)
    bad += [('dead cell accepted', dead)] if dead else []
    [print('  ', *b) for b in bad[:8]]
    print(f'register finder: {N} made-up modules, wrong {len(bad)}')
    return bad


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(1 if test() else 0)
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    from modbus import serial_line

    kind, port, addr = sys.argv[1:]
    ch = {'LC3': 4, 'TC1': 2, 'ENC2': 2}[kind]
    m = learn(kind, serial_line(port), int(addr), lambda t: input(t + ', then Enter '), ch)
    if not m:
        sys.exit('no register follows the load: check wiring, address and the cell')
    K = known()
    K[kind] = m
    FILE.write_text(json.dumps(K, indent=1))
    print('stored', m)
