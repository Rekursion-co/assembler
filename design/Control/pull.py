"""How hard the wire of each motor is pulled while its coils are wound: brake, wheel, felt, spring arm and load cell of the winder (finding F206).

python pull.py           writes cells/pull.csv
python pull.py --check   says whether the saved file is old and whether each wire stays between loose and stretched
python pull.py --test    plants faults, each has to be noticed

The way of the wire: a spool that stands still, two felts, three turns round a wheel on the shaft of a powder brake, up to a small pulley on a leaf spring and down again,
a second small pulley, a ceramic eye, another one in front of the head, the pulley on the head and the needle. Eyes and needle rub, so the tooth gets about half as much
again as the load cell shows. The program is told the pull at the load cell, and wire_N_mm2 of design/Motors/inputs/process.csv is what the tooth shall get.
The thinnest wire gets a little more than that, because the brake drags without current too. The needle does not pull evenly: when it has gone round a tooth and comes back, some millimetres of wire are
too much, and then it pulls again with a jerk. A brake cannot take wire back. The leaf spring does it: it holds 15 mm of wire with a soft strip and 19 mm more with a stiff one,
so the wire stays tight while the needle turns back and while it stands. The sum follows needle, spring and wheel through three turns of the needle with each wire.

Sources: sizes and wires from design/Motors/inputs/step_motors.csv and magnet_motors.csv, speeds from design/Motors/data/axes.csv, the rest below with its reason.
Nobody has pulled a wire yet, and the brake that will be bought is a copy whose sheet nobody has seen. Trial P14 measures the pull with a spring scale.
"""

import csv, io, math, pathlib, sys

H = pathlib.Path(__file__).resolve().parent
M = H.parent / 'Motors'
SAVED = H / 'cells/pull.csv'
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))

PAGE = 'https://www.mitsubishielectric.co.jp/fa/products/drv/clutch/pmerit/powder_brake/zkg-yn.html'  # its three curves, read by eye
BRAKE = dict(
    Nm=0.5,  # rated torque, type Mitsubishi ZKG-5YN
    A=0.35,  # its current
    W=8.4,  # its coil at 24 V when cold
    curve=(
        (0, 0.016),
        (0.05, 0.07),
        (0.10, 0.14),
        (0.15, 0.24),
        (0.20, 0.39),
        (0.25, 0.53),
        (0.30, 0.68),
        (0.35, 0.85),
    ),  # A, Nm when new. The first is the torque without current
    off=0.15,  # two brakes of one type differ by so much, 28.3 of the maker's document SH-170030ENG
    slip_W=18.0,  # heat of the slip that it takes for ever, from 0 to 1,800 turns a minute
    rpm=(5.0, 15.0),  # it can be used from 5 turns a minute, and its torque is even from 15, 28.5 of the same document
    kgm2=9.4e-6,  # the page of the maker says 94 "kg cm2", which can only be gram cm2
)
SOURCE = dict(
    A=0.35, full_V=0.13, zero_V=4.2, off_V=0.15, drop_V=1.5, supply_V=24.0
)  # RECOM RCD-24-0.35. drop: assumption
OHM = 249.0  # resistor behind the output of 0 to 20 mA
# A resistor in line with the coil. The source alone gives 350 mA as soon as its control wire breaks or the program is off: 35 N in the wire, more than load cell and leaf
# are made for. With it no more current can flow than the 24 V drive through both, also when the source itself is short-circuited. Yageo SQP500JB-39R
LIMIT = dict(ohm=39.0, off=0.05, W=5.0)
COPPER = 0.0039  # share by which the ohms of the coil rise for each degree
CELSIUS = (
    5.0,
    20.0,
    60.0,
)  # of the coil: coldest, usual, warmest. It gets 2.5 of the 8.4 W that it is made for. Assumption
SUPPLY_V = 24.5  # the most that the supply gives, 2 % over its 24 V
WHEEL = (
    24.4  # mm from the axis to the wire, which lies between O-rings: 24.1 for the thinnest one, 24.7 for the thickest
)
WHEEL_KGM2 = 1.35e-5  # aluminium wheel with its O-rings, from its shape in design/Motors/src/cell.py
TURNS, GRIP = 3, 0.3  # turns round the wheel, friction of enamel on rubber, assumed low
FELT = 0.1  # N, two felts of 16 mm and a light spring. Assumption, a person sets it with a scale
PULLEY = 12.0, 0.04  # mm radius of the two small pulleys, and N at the wire that a ball bearing takes: assumption
GUIDE = 8.0  # mm radius of the pulley on the head, design/Motors/src/cell.py
RUB = 0.15, 0.1, 0.2  # friction of enamel with its wax on ceramic and on the needle: usual, least and most. Assumption
EYES = (
    2,
    40.0,
)  # so many fixed eyes behind the load cell, and degrees that the wire turns in each at most, from the shape
NEEDLE = 90.0  # degrees that the wire turns at the end of the needle
ARM = 1.4  # N on the load cell for 1 N of pull: the wire goes up and down again, 47 mm from the hinge, and the cell stands 67 mm from it
# Range of the load cell in N, and the share of it that it may show wrong once its zero is taken. Our own force button is calculated with 0.4 % after its calibration on
# the bench N22 and 0.5 % for 20 degrees, electronics/F1/README.md. Nobody has built one. The way back is a button of TE in the same pocket:
# the one for 44.5 N takes 36 weeks, the one for 111 N is in stock at several dealers (seen 1 January 2027), but too rough for the wires of M20, M15 and M15L
CELLS = {'force button F1 44 N': (44.0, 0.009), 'load cell FX293X-040B-0010-L': (44.5, 0.01)}
CELL = 'force button F1 44 N'  # what the motor cell buys, design/Motors/data/parts.csv
CELL_N = CELLS[CELL][0]
# The leaf: N at the pulley for each mm, first the soft strip, then both. From 3.4 N on it rests on the stiff strip, at 48 N on the stop screw.
# Sizes and stress from design/Motors/src/cell.py
LEAF = (0.45, 3.4), (4.7, 48.0)
FREE = 450.0  # mm of wire between wheel and needle
OVER = 8.0  # mm that the needle goes past the stack, as in design/Motors/data/moves.csv
YOUNG = 110e3  # N/mm2, soft copper wire
YIELD = 180.0  # N/mm2, soft copper wire that has been bent once, for the force that a pulley takes
LOW, HIGH = 0.6, 1.6  # share of the wanted pull at which the program stops, cells/steps.csv
IDLE = 1.25  # so many times more than the brake without current gives is asked of it at least. The program could not correct less
SLACK = 0.1  # share of the wanted pull that has to stay when the needle turns back
# mm and N/mm2: the most that a maker of such wire allows while it is wound. 186 cN for 0.17 mm to 1287 cN for 0.5 mm, seen 29 December 2026:
# https://www.elektrisola.com/Attachments/TechnicalDataBySize/ELEKTRISOLA_EnCuWire_IECJIS_Datasheet_eng.pdf
MOST = (0.17, 82.0), (0.2, 78.6), (0.25, 74.6), (0.335, 70.1), (0.5, 65.5)
JERK = 1.35  # so many times more for the few milliseconds of a jerk, with the most friction. Assumption, the resistance of the winding shows it
STEP = 4e-5  # s


def motors():
    """name -> wire, stack, width of a tooth, way between two slots at the needle"""
    out = {}
    for r in rd(M / 'inputs/step_motors.csv'):
        f = lambda k: float(r[k])
        out[r['motor']] = dict(
            wire=f('wire'),
            high=f('units') * (2 * f('cap') + f('apart')),
            tooth=f('pole'),
            at=f('rotor') + f('gap') + f('shoe') + 3.0,
            slots=8,
        )
    for r in rd(M / 'inputs/magnet_motors.csv'):
        f = lambda k: float(r[k])
        out[r['motor']] = dict(
            wire=f('wire'), high=f('stack'), tooth=f('tooth'), at=f('bore') + f('tip') + 2.0, slots=int(f('slots'))
        )
    return out


def values():
    return {
        r['name']: float(r['value'])
        for r in rd(M / 'inputs/process.csv')
        if r['name'] in ('wire_N_mm2', 'wire_pull_most_N')
    }


def speeds():
    A = {r['axis']: r for r in rd(M / 'data/axes.csv')}
    return {n: (float(A[n]['speed']), float(A[n]['accel'])) for n in ('Wind Z', 'Wind C')}


def wanted(wire, P):
    """The pull at the load cell with which the tooth gets wire_N_mm2."""
    T = P['wire_N_mm2'] * math.pi / 4 * wire**2 / more(RUB[0]) - stiff(wire)
    return min(max(T, IDLE * full()[1]), P['wire_pull_most_N'])


def coil(celsius):
    """Ohms of the coil."""
    return BRAKE['W'] / BRAKE['A'] ** 2 * (1 + COPPER * (celsius - 20))


def limit(volts, celsius, ohm):
    """A that can flow through coil and resistor."""
    return min(SOURCE['A'], volts / (coil(celsius) + ohm))


def torque(A):
    c = BRAKE['curve']
    return next((p + (A - a) / (b - a) * (q - p) for (a, p), (b, q) in zip(c, c[1:]) if A <= b), c[-1][1])


def at_wire(Nm):
    return Nm / WHEEL * 1000 + FELT + PULLEY[1]


def full():
    """Pull with the most current that the resistor lets through, and without any: (N, N)."""
    A = limit(SOURCE['supply_V'] - SOURCE['drop_V'], CELSIUS[1], LIMIT['ohm'])
    return at_wire(torque(A)), at_wire(torque(0.0))


def highest():
    """The most that the brake can ever pull with, whatever program, module and source do: a strong brake, a cold coil, a high supply."""
    return at_wire(torque(limit(SUPPLY_V, CELSIUS[0], LIMIT['ohm'] * (1 - LIMIT['off']))) * (1 + BRAKE['off']))


def current(pull):
    """A through the brake for this pull. Felts and bearings pull too."""
    Nm = (pull - FELT - PULLEY[1]) * WHEEL / 1000
    c = BRAKE['curve']
    if Nm <= c[0][1]:
        return 0.0
    for (a, p), (b, q) in zip(c, c[1:]):
        if Nm <= q:
            return a + (Nm - p) / (q - p) * (b - a)
    return c[-1][0]


def most(wire):
    """N/mm2 that the wire may be pulled with, from the table of its maker."""
    M_ = [(0.0, MOST[0][1]), *MOST, (9.9, MOST[-1][1])]
    return next(p + (wire - a) / (b - a) * (q - p) for (a, p), (b, q) in zip(M_, M_[1:]) if a <= wire <= b)


def bend(wire, r):
    """N that it takes to bend a soft wire round a pulley and straight again. This stays in the wire behind the pulley."""
    return 2 * YIELD * wire**3 / 6 / r


def stiff(wire):
    """N that half of the pulley at the leaf, the second one and the one on the head add behind the load cell."""
    return bend(wire, PULLEY[0]) * 1.5 + bend(wire, GUIDE) + 2 * PULLEY[1]


def more(rub):
    """So many times higher gets the pull in the eyes and at the end of the needle."""
    return math.exp(rub * (EYES[0] * EYES[1] + NEEDLE) * math.pi / 180)


def tooth(T, wire, rub):
    """The pull at the tooth, when the load cell shows T."""
    return (T + stiff(wire)) * more(rub)


def spring(gap, hard, leaf):
    """Pull of a wire that is gap mm too short. One mm at the pulley is two mm of wire, and it feels the wire twice."""
    g = T = 0.0
    if gap <= 0:
        return 0.0
    for k, end in leaf:
        soft = 1 / (1 / hard + 4 / k)
        if gap <= g + (end / 2 - T) / soft:
            return T + (gap - g) * soft
        g, T = g + (end / 2 - T) / soft, end / 2
    return T + (gap - g) * hard


def milliamp(amps):
    """The source works the other way round: 0.13 V gives all, 4.2 V nothing."""
    return (SOURCE['zero_V'] - amps / SOURCE['A'] * (SOURCE['zero_V'] - SOURCE['full_V'])) / OHM * 1000


def line():
    """Pull and mA of the output, from the brake without current to its full one. cells.py tells the output what it reads here."""
    top = limit(SOURCE['supply_V'] - SOURCE['drop_V'], CELSIUS[1], LIMIT['ohm'])
    return [[round(at_wire(torque(A)), 3), round(milliamp(A), 3)] for A in [a for a, _ in BRAKE['curve'] if a < top] + [top]]  # fmt: skip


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


def wind(m, pull, V, turns=3):
    """What the wire feels at the leaf: highest and lowest pull, mean while it runs, highest and mean speed, mm/s."""
    at, turn = needle(m, V)
    hard = YOUNG * math.pi / 4 * m['wire'] ** 2 / FREE  # N for each mm that the wire itself gets longer
    c = Coil(m)
    first = c.long(at(0.0))
    r = WHEEL
    J = (BRAKE['kgm2'] + WHEEL_KGM2) * 1e6 / r**2 / 1000  # N for each mm/s2 of wire
    w = s = 0.0  # speed of the wheel at the wire and how much it gave out
    top, least, tight, n, fast, way = 0.0, 1e9, 0.0, 0, 0.0, 0.0
    t, end = 0.0, turns * turn
    while t < end:
        T = spring(c.long(at(t)) - first - s, hard, LEAF)
        if w > 0 or T > pull:
            w = max(0.0, w + (T - pull) / J * STEP)
        s += w * STEP
        if t > turn / 2:  # the first corners come from a wire that lies nowhere yet
            top, least, fast, way = max(top, T), min(least, T), max(fast, w), way + w * STEP
            if w > 5:
                tight, n = tight + T, n + 1
        t += STEP
    return dict(top=top, least=least, mean=tight / max(n, 1), fast=fast, run=way / (end - turn / 2), turn=turn)


def table(only=None):
    P, V, out = values(), speeds(), []
    for name, m in motors().items():
        if only and name not in only:
            continue
        want = wanted(m['wire'], P)
        area = math.pi / 4 * m['wire'] ** 2
        amps = current(want)
        ohm = coil(CELSIUS[2])
        weak = current(
            at_wire((want - FELT - PULLEY[1]) * WHEEL / 1000 / (1 - BRAKE['off']))
        )  # what the weakest brake of this type needs
        q = wind(m, want, V)
        slow = min(
            V['Wind Z'][0], V['Wind C'][0] * math.pi / 180 * m['at']
        )  # the steady speed on the slower side of the tooth
        rpm = lambda v: v / (2 * math.pi * WHEEL) * 60
        out.append(
            dict(
                motor=name,
                wire_mm=m['wire'],
                pull_N=round(want, 2),
                tooth_N=round(tooth(want, m['wire'], RUB[0]), 2),
                tooth_N_mm2=round(tooth(want, m['wire'], RUB[0]) / area, 1),
                idle_N=round(full()[1], 2),
                reserve_N=round(want - full()[1], 2),
                brake_Nm=round((want - FELT - PULLEY[1]) * WHEEL / 1000, 3),
                brake_A=round(amps, 3),
                coil_V=round(amps * ohm, 1),
                weak_V=round(weak * (ohm + LIMIT['ohm'] * (1 + LIMIT['off'])), 1),
                output_mA=round(milliamp(amps), 2),
                load_cell_N=round(want * ARM, 1),
                turn_s=round(q['turn'], 2),
                slow_rpm=round(rpm(slow)),
                fast_rpm=round(rpm(q['fast'])),
                slip_W=round(want * q['fast'] / 1000, 1),
                coil_W=round(amps**2 * ohm, 1),
                lowest_N=round(q['least'], 2),
                highest_N=round(q['top'], 2),
                least_N_mm2=round(tooth(want, m['wire'], RUB[1]) / area),
                most_N_mm2=round(tooth(q['top'], m['wire'], RUB[2]) / area),
            )
        )
    return out


def wrong(T):
    """What a row must not show."""
    out = []
    top = full()[0]
    hold = FELT * math.exp(GRIP * 2 * math.pi * TURNS)
    P = values()
    h = highest()
    if told := {r['material'] for r in rd(M / 'data/parts.csv') if r['name'] in ('Wire load cell', 'Load cell')} - {
        CELL
    }:
        out.append(f'the motor cell has another load cell than this file: {told}')
    for name, (most_N, off) in CELLS.items():
        if h * ARM > 0.8 * most_N:
            out.append(f'without its control wire the brake pulls with {h:.1f} N: {h * ARM:.0f} N at a load cell for {most_N:g} N')  # fmt: skip
        for q in T:
            if off * most_N / ARM > (1 - LOW) * q['pull_N']:
                out.append(f"{q['motor']}: {name} is too rough for this wire")
            if q['pull_N'] * HIGH * ARM > most_N * 1.02:
                out.append(f"{q['motor']}: {name} ends before the limit of the program")
    if 2 * h > LEAF[-1][1]:
        out.append(f'without its control wire the brake pulls with {h:.1f} N and bends the leaf over its stop')
    if (W := (limit(SUPPLY_V, CELSIUS[0], LIMIT['ohm'] * (1 - LIMIT['off'])) ** 2) * LIMIT['ohm']) > LIMIT['W'] / 2:
        out.append(f'the resistor gets {W:.1f} W')
    for r in T:
        say = lambda what: out.append(f"{r['motor']}: {what}")
        r['pull_N'] <= top * (1 - BRAKE['off']) or say(f"{r['pull_N']} N is more than a weak brake gives")
        r['brake_Nm'] <= BRAKE['Nm'] or say(f"{r['brake_Nm']} Nm is more than the rated torque")
        r['pull_N'] <= hold / 2 or say(f'the wire slips on the wheel at {hold:.1f} N')
        r['brake_A'] <= 0.9 * SOURCE['A'] or say(f"it needs {r['brake_A']} A, and the source gives {SOURCE['A']}")
        r['weak_V'] <= SOURCE['supply_V'] - SOURCE['drop_V'] or say(f"with a weak brake the warm coil and its resistor need {r['weak_V']} V")  # fmt: skip
        r['slow_rpm'] >= BRAKE['rpm'][1] or say(
            f"the brake turns with {r['slow_rpm']} turns a minute, too slow for an even torque"
        )
        r['slip_W'] <= BRAKE['slip_W'] / 2 or say(f"the brake gets {r['slip_W']} W")
        r['tooth_N_mm2'] <= most(r['wire_mm']) or say(
            f"the tooth gets {r['tooth_N_mm2']} N/mm2, more than the maker allows"
        )
        r['most_N_mm2'] <= JERK * most(r['wire_mm']) or say(f"a jerk pulls the wire with {r['most_N_mm2']} N/mm2")
        r['lowest_N'] >= SLACK * r['pull_N'] or say(
            f"the wire hangs loose, only {r['lowest_N']} N are left when the needle turns back"
        )
        r['least_N_mm2'] >= 0.6 * P['wire_N_mm2'] or say('pulled with much less than it wants')
    return out


def text(T):
    b = io.StringIO()
    w = csv.DictWriter(b, T[0], lineterminator='\n')
    w.writeheader()
    w.writerows(T)
    return b.getvalue()


def plants():
    """(what is wrong, value of this file that is changed, new value, wire that has to show it, word of the sentence)."""
    drag = tuple((a, q + 0.02) for a, q in BRAKE['curve'])
    return [
        ('the copy of the brake drags with twice as much', 'BRAKE', BRAKE | dict(curve=drag), 'M20', 'the maker'),
        ('a wheel of 36 mm, as in the first draft', 'WHEEL', 18.0, 'M20', 'the maker'),
        ('the felts are pressed with a whole newton', 'FELT', 1.0, 'M20', 'the maker'),
        ('a wheel of 90 mm', 'WHEEL', 45.0, 'M60S', 'rated torque'),
        ('no leaf spring, the pulley stands fixed', 'LEAF', ((1e5, 48.0),), 'M36', 'loose'),
        ('a leaf with one stiff strip', 'LEAF', ((30.0, 48.0),), 'M20', 'loose'),
        ('a heavy wheel of steel', 'WHEEL_KGM2', 2e-4, 'M20', 'a jerk'),
        ('one turn round the wheel', 'TURNS', 1, 'M60S', 'slips'),
        ('a source of 150 mA', 'SOURCE', SOURCE | dict(A=0.15), 'M60S', 'source gives'),
        ('a supply of 12 V', 'SOURCE', SOURCE | dict(supply_V=12.0), 'M60S', 'warm coil'),
        (
            'no resistor, and the output of the module stands at the end where the source gives all',
            'LIMIT',
            LIMIT | dict(ohm=0.0),
            'M60S',
            'at a load cell',
        ),
        ('a resistor of 27 ohm', 'LIMIT', LIMIT | dict(ohm=27.0), 'M60S', 'over its stop'),
        ('a resistor of 68 ohm', 'LIMIT', LIMIT | dict(ohm=68.0), 'M60S', 'warm coil'),
        ('a resistor for 2 W', 'LIMIT', LIMIT | dict(W=2.0), 'M60S', 'the resistor gets'),
        ('a brake for 2 W', 'BRAKE', BRAKE | dict(slip_W=2.0), 'M60S', 'gets'),
        ('a brake that is even from 60 turns a minute', 'BRAKE', BRAKE | dict(rpm=(20.0, 60.0)), 'M42', 'too slow'),
        ('the arm doubles the pull once more', 'ARM', 2.8, 'M60S', 'ends before'),
        ('a force button for 890 N', 'CELLS', {CELL: (890.0, 0.009)}, 'M20', 'too rough'),
        ('the bigger button of TE winds the thinnest wire', 'CELLS', {CELL: (111.2, 0.01)}, 'M20', 'too rough'),
        ('a force button that has lost its calibration', 'CELLS', {CELL: (44.0, 0.05)}, 'M20', 'too rough'),
        ('a load cell for 20 N', 'CELLS', {CELL: (20.0, 0.009)}, 'M60S', 'ends before'),
        (
            'the motor cell buys another load cell than this file says',
            'CELL',
            'load cell FX293X-040B-0010-L',
            'M20',
            'another load cell',
        ),
        ('the wire scrapes over eyes and needle', 'RUB', (0.15, 0.1, 0.45), 'M42', 'a jerk'),
        ('four eyes in place of two', 'EYES', (4, 40.0), 'M20', 'the maker'),
    ]


def test():
    bad, g = [], globals()
    for name, key, v, motor, word in (P := plants()):
        old, g[key] = g[key], v
        said = wrong(table([motor]))
        g[key] = old
        any(word in x for x in said) or bad.append(f'{name}: {said or "not noticed"}')
    for q in line():  # there and back
        abs(milliamp(current(q[0])) - q[1]) < 0.02 or bad.append(f'{q[0]} N does not give back {q[1]} mA')
    print(*bad, sep='\n') if bad else None
    print(f'pull.py: {len(P)} planted mistakes, {len(bad)} not noticed')
    return 1 if bad else 0


def main():
    if '--test' in sys.argv:
        return test()
    T = table()
    bad = wrong(T)
    if '--check' in sys.argv:
        old = SAVED.read_text(encoding='utf-8') if SAVED.exists() else ''
        old == text(T) or bad.append('cells/pull.csv is old: python pull.py')
    else:
        SAVED.write_text(text(T), encoding='utf-8', newline='\n')
    print(*bad, sep='\n') if bad else None
    a, b = full()
    print(f'pull.py: {len(T)} wires, {b:.2f} N without current, {a:.1f} N at the full one, never more than {highest():.1f} N, {len(bad)} wrong')  # fmt: skip
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
