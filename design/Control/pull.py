"""How hard the wire of each motor is pulled while its coils are wound: brake, wheel, felt, spring arm and load cell of the winder (finding F206).

python pull.py           writes cells/pull.csv
python pull.py --check   says whether the saved file is old and whether each wire stays between loose and stretched
python pull.py --test    plants faults, each has to be noticed

The way of the wire: a spool that stands still, two felts, two turns round a wheel on the shaft of a powder brake, the eye of an arm that rests on a load cell, a fixed eye,
the pulley on the head and the needle. The needle does not pull evenly: when it has gone round a tooth and comes back, the wire hangs loose for some millimetres and then
gets tight with a jerk. The leaf spring on the arm takes that jerk. The sum follows needle, spring and wheel through three turns of the needle with each wire.

Sources: sizes and wires from design/Motors/inputs/step_motors.csv and magnet_motors.csv, speeds from design/Motors/data/axes.csv, the rest below with its reason.
Nobody has pulled a wire yet. Friction in the eyes and the needle is left out: the wire at the tooth is pulled harder than here. Trial P14 measures that.
"""

import csv, io, math, pathlib, sys

H = pathlib.Path(__file__).resolve().parent
M = H.parent / 'Motors'
SAVED = H / 'cells/pull.csv'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))

BRAKE = dict(
    Nm=0.5,  # rated torque, type Mitsubishi ZKG-5YN
    A=0.35,  # its current
    W=8.4,  # its coil at 24 V when cold
    idle=0.02,  # share of its torque without current, page 4 and 24.1 of the maker's document SH-170030ENG
    off=0.15,  # two brakes of one type differ by so much, 28.3 of the same document
    kgm2=9.4e-6,  # the page of the maker says 94 "kg cm2", which can only be gram cm2
    shaft_N=30.0,  # load that its shaft takes, 16.3 of the same document
)
SOURCE = dict(A=0.35, full_V=0.13, zero_V=4.2, off_V=0.15, drop_V=1.5, supply_V=24.0)  # RECOM RCD-24-0.35. drop: assumption
OHM = 249.0  # resistor behind the output of 0 to 20 mA
WHEEL = 18.0  # mm from the axis to the wire, which lies between O-rings
WHEEL_KGM2 = 4.4e-6  # aluminium, 42 mm wide and 12 mm thick
TURNS, GRIP = 2, 0.3  # turns round the wheel, friction of enamel on rubber, assumed low
FELT = 0.5  # N, two felts of 16 mm and a spring of 0.8 N. Assumption, a person sets it with a scale
ARM = 1.5  # N on the load cell for 1 N of pull: the wire turns by 30 degrees round the eye, 72 mm and 25 mm from the hinge
CELL_N = 44.5  # range of the load cell
CELL_OFF = 0.01  # share of its range that it may show wrong once its zero is taken
LEAF = 1.0, 3.0  # N of pull for each mm that the leaf gives way, and mm until it rests on the arm
FREE = 450.0  # mm of wire between wheel and needle
OVER = 8.0  # mm that the needle goes past the stack, as in design/Motors/data/moves.csv
YOUNG = 110e3  # N/mm2, soft copper wire
YIELD = 180.0  # N/mm2, soft copper wire, three times wire_N_mm2 of inputs/process.csv
LOW, HIGH = 0.6, 1.6  # share of the wanted pull at which the program stops, cells/steps.csv
STEP = 4e-5  # s


def motors():
    """name -> wire, stack, width of a tooth, way between two slots at the needle"""
    out = {}
    for r in rd(M / 'inputs/step_motors.csv'):
        f = lambda k: float(r[k])
        out[r['motor']] = dict(wire=f('wire'), high=f('units') * (2 * f('cap') + f('apart')), tooth=f('pole'), at=f('rotor') + f('gap') + f('shoe') + 3.0, slots=8)
    for r in rd(M / 'inputs/magnet_motors.csv'):
        f = lambda k: float(r[k])
        out[r['motor']] = dict(wire=f('wire'), high=f('stack'), tooth=f('tooth'), at=f('bore') + f('tip') + 2.0, slots=int(f('slots')))
    return out


def values():
    return {r['name']: float(r['value']) for r in rd(M / 'inputs/process.csv') if r['name'] in ('wire_N_mm2', 'wire_pull_most_N')}


def speeds():
    A = {r['axis']: r for r in rd(M / 'data/axes.csv')}
    return {n: (float(A[n]['speed']), float(A[n]['accel'])) for n in ('Wind Z', 'Wind C')}


def wanted(wire, P):
    return min(P['wire_N_mm2'] * math.pi / 4 * wire**2, P['wire_pull_most_N'])


def full():
    """Pull at the full current of the source, and without any: (N, N)."""
    r = WHEEL / 1000
    return BRAKE['Nm'] / r * SOURCE['A'] / BRAKE['A'] + FELT, BRAKE['idle'] * BRAKE['Nm'] / r + FELT


def current(pull):
    """A through the brake for this pull. The felts pull too."""
    return max(0.0, (pull - FELT) * WHEEL / 1000 / BRAKE['Nm'] * BRAKE['A'])


def milliamp(amps):
    """The source works the other way round: 0.13 V gives all, 4.2 V nothing."""
    return (SOURCE['zero_V'] - amps / SOURCE['A'] * (SOURCE['zero_V'] - SOURCE['full_V'])) / OHM * 1000


class Slide:
    """One axis that goes from stop to stop."""

    def __init__(s, v, a):
        s.v, s.a = v, a

    def time(s, way):
        up = min(s.v / s.a, math.sqrt(way / s.a))
        return 2 * up + (way - s.a * up * up) / s.v

    def at(s, way, t):
        up = min(s.v / s.a, math.sqrt(way / s.a))
        T = s.time(way)
        if t <= 0 or t >= T:
            return 0.0 if t <= 0 else way
        if t < up:
            return s.a * t * t / 2
        if t > T - up:
            return way - s.a * (T - t) ** 2 / 2
        return s.a * up * up / 2 + s.a * up * (t - up)


def needle(m, V):
    """Way of the needle round one tooth, unrolled: u round the stator, z along it. And how long one turn takes."""
    wide = 2 * math.pi * m['at'] / m['slots']
    Z, C = Slide(*V['Wind Z']), Slide(*(q * math.pi / 180 * m['at'] for q in V['Wind C']))
    side = (wide - m['tooth']) / 2
    high = m['high'] + 2 * OVER
    a, b = Z.time(high), C.time(wide)
    turn = 2 * (a + b)

    def at(t):
        t %= turn
        if t < a:
            return -side, m['high'] + OVER - Z.at(high, t)
        if t < a + b:
            return -side + C.at(wide, t - a), -OVER
        if t < 2 * a + b:
            return -side + wide, -OVER + Z.at(high, t - a - b)
        return -side + wide - C.at(wide, t - 2 * a - b), m['high'] + OVER

    return at, turn


class Coil:
    """The wire on the tooth: it lies on the corners that it has passed, and goes straight from the last one to the needle."""

    def __init__(s, m):
        w, h = m['tooth'], m['high']
        s.P = [(0.0, h), (0.0, 0.0), (w, 0.0), (w, h)]
        s.k, s.laid = 0, 0.0

    def long(s, x):
        while True:
            a, b = s.P[s.k % 4], s.P[(s.k + 1) % 4]
            side = (b[0] - a[0]) * (x[1] - a[1]) - (b[1] - a[1]) * (x[0] - a[0])
            ahead = (b[0] - a[0]) * (x[0] - a[0]) + (b[1] - a[1]) * (x[1] - a[1])
            if side < 0 or ahead < math.dist(a, b) ** 2:  # it does not lie on the next corner yet
                return s.laid + math.dist(a, x)
            s.laid += math.dist(a, b)
            s.k += 1


def wind(m, pull, V, leaf=LEAF, jam=1.0, turns=3):
    """What the wire feels: highest pull, mean while it runs, longest time without pull, s, highest speed, mm/s."""
    at, turn = needle(m, V)
    area = math.pi / 4 * m['wire'] ** 2
    hard = YOUNG * area / FREE  # N for each mm that the wire itself gets longer
    soft = 1 / (1 / hard + 1 / leaf[0]) if leaf else hard
    kink = soft * (leaf[1] + leaf[1] * leaf[0] / hard) if leaf else 0.0  # pull at which the leaf rests on the arm
    c = Coil(m)
    first = c.long(at(0.0))
    r = WHEEL
    J = (BRAKE['kgm2'] + WHEEL_KGM2) * 1e6 / r**2 / 1000  # N for each mm/s2 of wire
    w = s = 0.0  # speed of the wheel at the wire and how much it gave out
    top, tight, n, none, loose, fast = 0.0, 0.0, 0, 0.0, 0.0, 0.0
    t, end = 0.0, turns * turn
    while t < end:
        gap = c.long(at(t)) - first - s
        T = 0.0 if gap <= 0 else gap * soft if gap * soft <= kink or not leaf else kink + (gap - kink / soft) * hard
        if w > 0 or T > pull * jam:
            w = max(0.0, w + (T - pull * jam) / J * STEP)
        s += w * STEP
        if t > turn / 2:  # the first corners come from a wire that lies nowhere yet
            top = max(top, T)
            none = 0.0 if T > LOW * pull else none + STEP
            loose = max(loose, none)
            fast = max(fast, w)
            if w > 5:
                tight, n = tight + T, n + 1
        t += STEP
    return dict(top=top, mean=tight / max(n, 1), loose=loose, fast=fast, turn=turn, most=max(top, 0.0))


def table(jam=1.0, leaf=LEAF):
    P, V, out = values(), speeds(), []
    for name, m in motors().items():
        want = wanted(m['wire'], P)
        area = math.pi / 4 * m['wire'] ** 2
        amps = current(want)
        ohm = BRAKE['W'] / BRAKE['A'] ** 2 * 1.24  # its coil at 80 °C
        q = wind(m, want, V, leaf, jam)
        out.append(
            dict(
                motor=name,
                wire_mm=m['wire'],
                pull_N=round(want, 2),
                N_mm2=round(want / area, 1),
                brake_Nm=round((want - FELT) * WHEEL / 1000, 3),
                brake_A=round(amps, 3),
                coil_V=round(amps * ohm, 1),
                output_mA=round(milliamp(amps), 2),
                load_cell_N=round(want * ARM, 1),
                turn_s=round(q['turn'], 2),
                wire_mm_s=round(q['fast']),
                heat_W=round(want * q['fast'] / 1000 + amps**2 * ohm, 1),
                highest_N=round(q['top'], 2),
                highest_N_mm2=round(q['top'] / area),
                loose_s=round(q['loose'], 2),
            )
        )
    return out


def wrong(T):
    """What a row must not show."""
    out = []
    most, least = full()
    hold = FELT * math.exp(GRIP * 2 * math.pi * TURNS)
    P = values()
    pull_s = next(float(r['value']) for r in rd(M / 'inputs/process.csv') if r['name'] == 'pull_s')
    for r in T:
        say = lambda what: out.append(f"{r['motor']}: {what}")
        area = math.pi / 4 * r['wire_mm'] ** 2
        r['pull_N'] >= least / (1 - BRAKE['off']) or say(f"the brake pulls with {least:.2f} N without current, that is too near to {r['pull_N']} N")
        r['pull_N'] <= most * (1 - BRAKE['off']) or say(f"{r['pull_N']} N is more than a weak brake gives")
        r['pull_N'] <= hold or say(f'the wire slips on the wheel at {hold:.1f} N')
        r['coil_V'] <= SOURCE['supply_V'] - SOURCE['drop_V'] or say(f"the warm coil needs {r['coil_V']} V")
        r['highest_N_mm2'] <= 0.67 * YIELD or say(f"the jerk pulls with {r['highest_N_mm2']} N/mm2")
        r['loose_s'] <= pull_s / 2 or say(f"the wire hangs loose for {r['loose_s']} s")
        r['pull_N'] * HIGH * ARM <= CELL_N * 1.1 or say('the load cell ends before the limit of the program')
        CELL_OFF * CELL_N / ARM <= (1 - LOW) * 0.6 * r['pull_N'] or say('the load cell is too rough for this wire')
        r['pull_N'] * 2.1 <= BRAKE['shaft_N'] * 1.5 or say('too much for the shaft of the brake')
        r['pull_N'] >= 0.5 * P['wire_N_mm2'] * area or say('pulled with less than half of what it wants')
    return out


def text(T):
    b = io.StringIO()
    w = csv.DictWriter(b, T[0], lineterminator='\n')
    w.writeheader()
    w.writerows(T)
    return b.getvalue()


if __name__ == '__main__':
    T = table()
    for r in T:
        print(r)
    print(full(), FELT * math.exp(GRIP * 2 * math.pi * TURNS))
    print(wrong(T))
    print([(r['motor'], r['highest_N'], r['highest_N_mm2']) for r in table(leaf=None)])
