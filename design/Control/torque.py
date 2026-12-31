"""What a good motor shows at the test station when the load turns it: the torque of small motors without a force that is too small to measure.

python torque.py           writes cells/torque.csv
python torque.py --check   says whether the saved file is old and whether each kind can be judged
python torque.py --test    plants faults, each has to be noticed

A motor of 0.02 Nm presses with 0.3 N on the force button, and the button is wrong by up to 0.4 N. So the torque is not measured with a force. The drive of the motor stays off, the
load motor turns it, and the cell reads the voltage that its windings give. Volts for each rad/s and Nm for each ampere are the same number, so a motor that gives a fifth less
torque for its current also gives a fifth less voltage, whether its magnets are weak, its gap is too wide or some turns are missing.
The voltage goes through the parts of the leak test: 100 kohm to 48 V that are off now, 47 kohm between both windings, 180 and 20 kohm to zero, and the analog input over the 20 kohm.
The lowest end of the windings hangs on zero through the diodes of the drive that is off. So the input sees a pulsing voltage, and a capacitor over the 20 kohm makes its mean of it.
The diode takes about 0.4 V. The load turns with two speeds and only the difference counts: so the diode falls out, and an input that shows a little too much as well.
The same turn shows with the force button how hard the motor drags. A rotor that rubs or a tight bearing is seen there.

Limits: 12 % to both sides of the wanted number. That number is calculated until somebody has measured three motors of a kind with a lever and weights (trial P15) and has typed the
mean of their voltages into design/Motors/inputs/torque_seen.csv. Before that the test finds a motor that differs, but nobody knows whether the calculated number is right.
Nobody has built or tried this.
"""

import csv, io, math, pathlib, sys

H = pathlib.Path(__file__).resolve().parent
M = H.parent / 'Motors'
SAVED = H / 'cells/torque.csv'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))

KINDS = (
    'M42',
    'M42P',
    'M57',
    'M60',
    'M60F',
    'M36',
    'M20',
)  # those that stand on the test nest. A brake or another tail changes nothing here
BETWEEN, UP, DOWN = 47e3, 180e3, 20e3  # ohm: between the windings, and the divider
FARAD = 10e-6  # over the 20 kohm
DIODE, DRIFT = (
    0.4,
    0.03,
)  # V that the diode of the drive takes at some microampere, and how much more at the faster speed. Assumption
INPUT = 5.0, 4096, 1.5  # V and steps of the analog input, and how many steps the mean of its readings may be wrong
FULL = 50.0  # V behind both windings at the end of the input, cells/signals.csv
TOP = 2000.0  # turns a minute, the load motor gives 2,160 with the pace of the program
MOST = 36.0  # V, highest voltage of one winding: far enough below the 48 V of the drive, into which its diodes would let the current go
STEADY = 4.0  # s at the even speed. After a stop on the way the load goes back and makes the whole turn once more
SETTLE = next(
    float(r['value']) for r in rd(M / 'inputs/process.csv') if r['name'] == 'settle_s'
)  # s of it that the capacitor gets before the reading counts
MAGNET_K, WARM = (
    0.0011,
    10.0,
)  # share that a magnet loses for each degree, and how many degrees a motor may be warmer or colder than those that set the number
SPREAD = 0.05  # good motors differ by so much from their mean. Assumption
LOW, HIGH = 0.88, 1.12  # limits as a share of the wanted number
LESS, WEAK = 0.80, 0.85  # what has to be found: a fifth less torque, magnets that are 15 % too weak
LEVER = 0.059  # m from the shaft of the load to the force button, design/Motors/src/cell.py
ZERO_N = 0.6  # the button may show so much without a load
BEARING = 0.03  # Nm that bearings and grease take at most. Assumption
RUB = 0.35  # Nm more, when a rotor rubs or a bearing is stuck. Has to be found. With M20 and M36 a hand feels less than that: it turns the shaft first
IRON = {
    'M42': 'CS-42S',
    'M42P': 'CS-42P',
    'M57': 'CS-57S',
    'M20': 'CS-20H',
}  # lines of design/Motors/data/made.csv. All others count like the M60


def motors():
    """name -> V for each rad/s in one winding (peak), three phases or not, ohm-free numbers only; W of iron at 1,000 turns a minute"""
    made = {r['motor']: float(r['iron_W_krpm']) for r in rd(M / 'data/made.csv')}
    step = {r['motor'] for r in rd(M / 'inputs/step_motors.csv')}
    seen = {r['motor']: float(r['rise_V']) for r in rd(M / 'inputs/torque_seen.csv')}
    out = {}
    for r in rd(M / 'data/motors.csv'):
        k = r['motor']
        if k in KINDS:
            two = k in step
            # two windings: Nm = V s x A. Three: one and a half times that. Both with peak values
            volt = float(r['hold_Nm']) / (math.sqrt(2) * float(r['amps_rms']) * (1.0 if two else 1.5))
            out[k] = dict(
                volt=volt, two=two, iron=made[IRON.get(k, 'A6-400W')], hold=float(r['hold_Nm']), seen=seen.get(k)
            )
    return out


def shown(m, rpm, share=1.0, n=720):
    """(mean, highest) V behind both windings while the load turns the motor. share: of the voltage of a good one."""
    E = m['volt'] * rpm * math.pi / 30 * share
    down = UP + DOWN
    v = []
    for i in range(n):
        a = 2 * math.pi * i / n
        if m['two']:
            x, y = E * math.sin(a), E * math.cos(a)  # of both windings, from their + to their -
            # the current begins at the diode of one of the four ends. The one that lifts the last end highest carries it
            v.append(
                max(down / (down + BETWEEN) * (x + y - DIODE), down / (down + BETWEEN) * (y - DIODE), y - DIODE, -DIODE)
            )
        else:  # the adapter joins U to A+, V to A- and W to both ends of B
            u = [E * math.sin(a + k * 2 * math.pi / 3) for k in range(3)]
            v.append(u[2] - min(u) - DIODE)
    return sum(v) / n, max(v)


def speeds(m):
    """(slow, fast) in turns a minute, in steps of 50."""
    fast = min(TOP, MOST / m['volt'] * 30 / math.pi)
    fast = 100 * math.floor(fast / 100)
    return fast / 2, fast


def rise(m, share=1.0):
    a, b = speeds(m)
    return shown(m, b, share)[0] - shown(m, a, share)[0]


def error(m):
    """Share by which the measured difference may be wrong. What the station always shows wrong falls out when its own readings have set the number."""
    step = INPUT[2] * INPUT[0] / INPUT[1] * FULL / INPUT[0]
    late = math.exp(-SETTLE / (FARAD * UP * DOWN / (UP + DOWN)))  # what the capacitor still lacks
    return math.sqrt((math.sqrt(2) * step / rise(m)) ** 2 + (DRIFT / rise(m)) ** 2 + (MAGNET_K * WARM) ** 2 + late**2)


def drag(m, rpm):
    """Nm that a good motor takes at most: twice its iron, and its bearings. Eddy currents grow with the speed, the rest does not, so more than the speed it cannot be."""
    return 2 * m['iron'] / (1000 * math.pi / 30) * max(rpm / 1000, 1.0) + BEARING


def table():
    out = []
    for k, m in motors().items():
        a, b = speeds(m)
        want = m['seen'] or rise(m)
        out.append(dict(
            motor=k, slow_rpm=round(a), fast_rpm=round(b), slow_deg_s=round(a * 6), fast_deg_s=round(b * 6), slow_turns=round(a / 60 * STEADY), fast_turns=round(b / 60 * STEADY),
            slow_V=round(shown(m, a)[0], 2), fast_V=round(shown(m, b)[0], 2), peak_V=round(shown(m, b)[1], 1), rise_V=round(want, 2), rise_low_V=round(LOW * want, 2), rise_high_V=round(HIGH * want, 2),
            error_pct=round(100 * error(m), 1), less_torque_V=round(rise(m, LESS) / rise(m) * want, 2), weak_magnet_V=round(rise(m, WEAK) / rise(m) * want, 2), drag_N=round(drag(m, b) / LEVER + ZERO_N, 1),
            hold_N=round(m['hold'] / LEVER, 1), number='measured' if m['seen'] else 'calculated',
        ))  # fmt: skip
    return out


def wrong(T):
    """What a row must not show."""
    out, load = [], next(r for r in rd(M / 'data/motors.csv') if r['motor'] == 'M57')
    curve = [tuple(map(float, q.split(':'))) for q in load['curve_unlucky'].split()]
    for r in T:
        say = lambda what: out.append(f"{r['motor']}: {what}")
        e, want = r['error_pct'] / 100, r['rise_V']
        for what, v in (('a fifth less torque', r['less_torque_V']), ('weak magnets', r['weak_magnet_V'])):
            if v * (1 + e) >= r['rise_low_V']:
                say(f'a motor with {what} may show {v * (1 + e):.2f} V and pass at {r["rise_low_V"]:g} V')
        if want * (1 - SPREAD) * (1 - e) <= r['rise_low_V'] or want * (1 + SPREAD) * (1 + e) >= r['rise_high_V']:
            say(f'a good motor may fail, the reading is wrong by {100 * e:.1f} %')
        if r['slow_V'] < 0.2:
            say(f"at the slow speed the input sees only {r['slow_V']} V")
        if r['peak_V'] > 44 or r['fast_V'] > 0.9 * FULL:
            say(f"{r['peak_V']} V at the fast speed: the diodes of the drive let current into its supply")
        n = r['fast_rpm']
        gives = next(p + (n - a) / (b - a) * (q - p) for (a, p), (b, q) in zip(curve, curve[1:]) if a <= n <= b)
        if (r['drag_N'] - ZERO_N) * LEVER > 0.8 * gives:
            say(
                f'the load motor gives {gives:.2f} Nm at {n} turns a minute, and a motor may drag with {(r["drag_N"] - ZERO_N) * LEVER:.2f}'
            )
        if STEADY < SETTLE + 1.5:
            say(f'{STEADY} s at the even speed are too short for a reading')
        if RUB / LEVER - ZERO_N <= r['drag_N']:
            say(f"a rotor that rubs with {RUB} Nm stays below {r['drag_N']} N")
    return out


def text(T):
    b = io.StringIO()
    w = csv.DictWriter(b, T[0], lineterminator='\n')
    w.writeheader()
    w.writerows(T)
    return b.getvalue()


kind = lambda name: name.removeprefix('test ').removesuffix('B')  # of a list of moves or of a motor with a brake


def par(name):
    """What the program of the cell needs for a motor, from the saved table."""
    r = next((r for r in rd(SAVED) if r['motor'] == kind(name)), None)
    return {n: float(r[c]) for n, c in dict(slow_deg='slow_deg_s', fast_deg='fast_deg_s', slow_turns='slow_turns', fast_turns='fast_turns', rise_low='rise_low_V', rise_high='rise_high_V', drag_N='drag_N').items()} if r else {}  # fmt: skip


def old():
    """What is wrong with the saved table, for build_cells.py."""
    T = table()
    return [f'cells/torque.csv: {x}' for x in wrong(T)] + (
        ['cells/torque.csv is old: python torque.py']
        if not SAVED.exists() or SAVED.read_text(encoding='utf-8') != text(T)
        else []
    )


def plants():
    """(what is wrong, value of this file that is changed, new value, word of the sentence)."""
    return [
        ('a capacitor ten times as large', 'FARAD', 100e-6, 'may fail'),
        ('the load turns with 200 turns a minute', 'TOP', 200.0, 'may'),
        ('the M57 turns as fast as the others', 'MOST', 90.0, 'diodes'),
        ('an input that is wrong by 20 steps', 'INPUT', (5.0, 4096, 20.0), 'may'),
        ('limits of 25 % to both sides', 'LOW', 0.75, 'may show'),
        ('limits of 5 % to both sides', 'LOW', 0.95, 'may fail'),
        ('motors that come hot from the oven', 'WARM', 90.0, 'may'),
        ('the button sits 400 mm from the shaft', 'LEVER', 0.4, 'rubs'),
        ('bearings that take 0.4 Nm', 'BEARING', 0.4, 'the load motor'),
        ('two diodes and a transistor in line', 'DIODE', 1.6, 'sees only'),
    ]


def test():
    bad, g = [], globals()
    for name, key, v, word in (P := plants()):
        was, g[key] = g[key], v
        said = wrong(table())
        g[key] = was
        any(word in x for x in said) or bad.append(f'{name}: {said or "not noticed"}')
    print(*bad, sep='\n') if bad else None
    print(f'torque.py: {len(P)} planted mistakes, {len(bad)} not noticed')
    return 1 if bad else 0


def main():
    if '--test' in sys.argv:
        return test()
    T = table()
    bad = old() if '--check' in sys.argv else wrong(T)
    if '--check' not in sys.argv:
        SAVED.write_text(text(T), encoding='utf-8', newline='\n')
    print(*bad, sep='\n') if bad else None
    print(f'torque.py: {len(T)} kinds of motors, the reading is wrong by {min(r["error_pct"] for r in T)} to {max(r["error_pct"] for r in T)} %, {sum(r["number"] == "measured" for r in T)} numbers are measured, {len(bad)} wrong')  # fmt: skip
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
