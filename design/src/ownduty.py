"""What each place asks of our own pumps, gears, fans, grippers and rollers, and what the drawn thing gives by calculation. Nothing here has been measured.

python src/ownduty.py           writes Motors/made/duty.csv
python src/ownduty.py --check   says whether the saved file belongs to the newest sizes, and whether inputs/drive_times.csv has the speeds of the drawn gear and gripper

The needs stand in Motors/inputs/own_duty.csv with the file that they come from. The sizes come from ownheads.py, the torque from Motors/data/motors.csv (the unlucky motor).
"""

import csv, functools, io, math, pathlib, sys

sys.dont_write_bytecode = True
import ownheads as h, ownparts

H = pathlib.Path(__file__).resolve().parents[1]
rd = ownparts.rd
f = float
AIR, GAS, WARM, HEAT = 101325.0, 287.0, 305.0, 1.4  # Pa, J/kg K, K, cp/cv
WATER, THICK = 1000.0, 1e-3  # kg/m3, Pa s
GIVE = 0.88  # part of the swept room that is left when the rubber gives way: assumption
OUT = H / 'Motors/made/duty.csv'


def torque(motor, rpm):
    """Nm of the unlucky motor at this speed. Beyond the last point of its curve: nothing."""
    P = [tuple(map(f, p.split(':'))) for p in next(r for r in rd('Motors/data/motors.csv') if r['motor'] == motor)['curve_unlucky'].split()]  # fmt: skip
    for (a, x), (b, y) in zip(P, P[1:]):
        if a <= rpm <= b:
            return x + (y - x) * (rpm - a) / (b - a)
    return 0.0


# ---------------------------------------------------------------- pump


def hole(p, q, size):
    """kg/s of air through a hole from p to q."""
    r = max(q / p, 0.528)
    return 0.62 * size * p * math.sqrt(2 * HEAT / ((HEAT - 1) * GAS * WARM) * max(0.0, r ** (2 / HEAT) - r ** ((HEAT + 1) / HEAT)))  # fmt: skip


@functools.lru_cache(None)
def air(kind, rpm, low, high):
    """L/min of free air and the highest torque on the shaft, for a pump between two pressures (Pa). Time steps over six turns, the last one counts."""
    q, A = h.PUMP[kind], h.area() * 1e-6
    e, room, size, n = q['throw'] * 1e-3, h.dead(kind) * 1e-9, 4 * math.pi * (h.HEAD['hole'] * 1e-3) ** 2, 1.2
    w, N = rpm / 60 * 2 * math.pi, 1500
    dt, p, a = 2 * math.pi / w / N, low, 0.0
    for turn in range(6):
        out, most = 0.0, 0.0
        for _ in range(N):
            v, dv = room + A * e * (1 - math.cos(a)), A * e * math.sin(a) * w
            i = o = 0.0
            if low - p > 300:  # a tongue opens at 3 mbar and stands wide open at 9
                i = hole(low, p, size * min(1.0, (low - p - 300) / 600 + 0.15))
            elif p > low:
                i = -hole(p, low, 0.02e-6)
            if p - high > 300:
                o = hole(p, high, size * min(1.0, (p - high - 300) / 600 + 0.15))
            elif high > p:
                o = -hole(high, p, 0.02e-6)
            p = max(500.0, p + (n * GAS * WARM * (i - o) - n * p * dv) / v * dt)
            a += w * dt
            out += o * dt
            most = max(most, -(p - AIR) * A * e * math.sin(a))
    return out * rpm / (AIR / (GAS * 293)) * 1000 * GIVE, most


def stalls(kind):
    """bar over the room at which the motor cannot turn the shaft any more, when the outlet is shut. Water stops it in the middle of a stroke.
    Air gives way until the rod is nearly up, where the pin has the better lever: so it stops later, and the higher of the two counts.
    """
    e, A, T = h.PUMP[kind]['throw'] * 1e-3, h.area() * 1e-6, torque('M36', 0)
    wet = T / (A * e) / 1e5
    dry = next(b / 20 for b in range(10, 120) if air(kind, 600, AIR, AIR + b * 5e3)[1] >= T)
    return max(wet, dry)


def water(kind, rpm, before, behind, load, soft=0.3):
    """L/min and highest torque with water: hoses as moving masses, soft hose as a spring. before, behind: metres of hose of 6 mm. load: Pa at Q in L/min."""
    e, A = h.PUMP[kind]['throw'] * 1e-3, h.area() * 1e-6
    size, d = 4 * math.pi * (h.HEAD['hole'] * 1e-3) ** 2, 6e-3
    a, w, dt = math.pi * d * d / 4, rpm * 2 * math.pi / 60, 4e-6
    k = 1.5
    give = lambda m: 2 * math.pi * 9e-6 * m / 2.5e6 * ((k * k + 1) / (k * k - 1) + 0.5)  # m3/Pa of silicone hose 6 x 9

    def rub(Q, m):
        v = Q / a
        if abs(v) < 1e-9:
            return 0.0
        re = abs(v) * d * WATER / THICK
        return (64 / re if re < 2300 else 0.3164 / re**0.25) * m / d * 0.5 * WATER * v * abs(v)

    p = ps = pd = Qs = Ql = th = 0.0
    N, got, most, low = int(1.0 / dt), 0.0, 0.0, 0.0
    for i in range(N):
        qi = 0.62 * size * math.sqrt(2 * (ps - p) / WATER) if ps > p else 0.0
        qo = 0.62 * size * math.sqrt(2 * (p - pd) / WATER) if p > pd else 0.0
        p = max(-97e3, p + (qi - qo - A * e * math.sin(th) * w) / 3e-12 * dt)
        Qs += (-ps - rub(Qs, before)) / (WATER * before / a) * dt
        ps = max(-97e3, ps + (Qs - qi) / give(before) * dt)
        Ql += (pd - rub(Ql, behind) - load(Ql * 6e4)) / (WATER * behind / a) * dt
        pd += (qo - Ql) / give(soft) * dt
        th += w * dt
        if i > N * 2 // 3:
            got += Ql * 6e4
            most, low = max(most, -p * A * e * math.sin(th)), min(low, p)
    return got / (N - N * 2 // 3 - 1) * GIVE, most, low / 1e5


def coolant():
    """Both lines of the lathe cell: L/min at the wheel, L/min at the tools of the turret, and the highest torque of a pump of the wheel. The pumps of the wheel are counted in step with each
    other: the worst case, because then the whole push goes through filter and nozzle at once."""
    P = {r['name']: f(r['value']) for r in rd('Lathe/inputs/process.csv')}
    n, W = P['coolant_pumps'], h.PUMP['M36A']['water']

    def way(Q, d, m):  # Pa in m metres of hose of d mm, Q in L/min
        v = Q / 6e4 / (math.pi * (d * 1e-3) ** 2 / 4)
        re = max(1.0, v * d * 1e-3 * WATER / THICK)
        return (64 / re if re < 2300 else 0.3164 / re**0.25) * m / (d * 1e-3) * 0.5 * WATER * v * v

    out = (
        lambda Q, d: 0.5 * WATER * (Q / 6e4 / (math.pi * (d * 1e-3) ** 2 / 4) / 0.8) ** 2
    )  # the nozzle lets 0.8 of its bore through
    up = 9.81 * P['coolant_lift_mm']
    wheel = (
        lambda Q: P['coolant_filter_bar'] * 1e5 * Q
        + P['coolant_radiator_bar'] * 1e5 * Q * Q
        + way(Q, 8, P['coolant_hose_m'])
        + out(Q, P['coolant_nozzle_mm'])
    )
    tools = lambda Q: way(Q, 5.5, P['coolant_hose_m']) + out(
        Q, math.hypot(P['coolant_turn_mm'], P['coolant_drill_mm'])
    )  # two bores side by side
    push = lambda F, k: lambda Q: math.copysign(F(abs(k * Q)), Q) + up
    a, t, _ = water('M36A', W, 0.1, 0.4, push(wheel, n))
    b, _, _ = water('M36A', W, 0.1, 0.4, push(tools, 1))
    return n * a, a, b, t


def bearing_hours(kind, rpm, newton):
    """Hours that nine of ten front bearings MR115 of the motor stand, with the pull of the rod outside of them. C = 713 N as in lists of makers."""
    k = ownparts.build('M36')
    front, rear = (sum(k[n]['ops'][0][1][3:5]) / 2 for n in ('front_bearing', 'rear_bearing'))
    arm = -h.HEAD['mid']
    load = newton * (rear + arm) / (rear - front) * 0.6  # the push swells and falls in each turn
    return (713 / load) ** 3 * 1e6 / 60 / rpm


# ---------------------------------------------------------------- the others


def worm(motor_rpm):
    """Torque at the wheel, speed of the wheel, and the angle of the thread against the angle of friction."""
    q = h.WORM
    steep = math.atan(q['pitch'] / (math.pi * q['mid']))
    rho = lambda mu: math.atan(mu / math.cos(math.radians(30)))
    eta = math.tan(steep) / math.tan(steep + rho(0.12))
    return torque('M20', motor_rpm) * q['teeth'] * eta, motor_rpm / q['teeth'], rho(0.08) / steep


def grip(newton):
    """Nm that the motor M15 needs for this force at the end of each finger, with the friction of pins, slots and thread (0.12)."""
    q, mu = h.GRIP, 0.12
    down, up, base = q['guide'] - q['tip'], q['cross'] - q['guide'], q['bore'] * 2 / 3
    side = newton * (1 + 2 * mu * down / base) / (1 - 2 * mu * up / base)
    along = 2 * side * math.tan(math.atan(q['travel'] / q['wedge']) + math.atan(mu))
    thread = math.atan(0.5 / (math.pi * 2.675)) + math.atan(mu / math.cos(math.radians(30)))
    return along * 1.3375e-3 * math.tan(thread) + along * mu * 0.1 * 2e-3


def grip_locks():
    """Angle of friction over the angle of the thread M3 x 0.5, with little friction (0.08). Over 1 it holds without current."""
    return math.atan(0.08 / math.cos(math.radians(30))) / math.atan(0.5 / (math.pi * 2.675))


def fan(kind, rpm, m3h):
    """Pa that a small printed fan gives at this flow. Two numbers of common small axial fans, taken down by a third to a half for the flat wheel and its gap."""
    q = h.FAN[kind]
    tip = math.pi * q['round'] * 1e-3 * rpm / 60
    a = math.pi / 4 * (q['round'] ** 2 - q['hub'] ** 2) * 1e-6
    phi = m3h / 3600 / (a * tip)
    return 0.17 * 0.6 * tip**2 * max(0.0, 1 - (phi / 0.20) ** 1.5)


CLEAN = 35 / 1.5  # Pa at 1 m/s through a new mat of G3: its shop gives 35 Pa and 1.5 m/s, own_bought.csv
FULL = 36.0  # the same when it has to be cleaned, chosen here. src/cabinetwarm.py says what the cabinets make of it
DUST = (CLEAN + FULL) / 2  # with half that dust
BEND = 3.2  # loss of the way between two slats, in and out and twice round a corner, in dynamic pressures. Assumption


def filter_loss(m3h, mat, mats, holes, dust=DUST):
    """Pa through mats of G3 and through what the air passes behind each other. mat: mm2 of one, holes: [(loss in dynamic pressures, mm2)]."""
    q = m3h / 3600
    return mats * dust * q / (mat * 1e-6) + sum(k * 0.6 * (q / (a * 1e-6)) ** 2 for k, a in holes)


def ring(kind):
    """mm2 in the ring round a wheel, without its hub."""
    q = h.FAN[kind]
    return math.pi / 4 * (q['round'] ** 2 - q['hub'] ** 2)


def way(kind, vent=True):
    """Mat and holes on the way of the air: grille and mat, ring, and the same grille and mat where it leaves the cabinet."""
    w, t = h.GRILLE[kind]['mat'][:2]
    mats = 1 + vent
    end = (
        [
            (1.5, math.prod(h.CHANNEL['fan']) - 36 * 36),
            (1.5, math.prod(h.CHANNEL['outlet'])),
            *[(1.5, h.GRILLE[kind]['sheet'][0] * sum(b - a for a, b in h.slots(kind)))] * 2,
        ]
        if kind == 'M36D'
        else []
    )  # both openings in the end wall of the cabinet, and both in the door
    return w * t, mats, [(1.5, ring(kind)), *[(BEND, h.between(kind))] * mats, *end]


def flows(kind, rpm, *way, more=lambda m3h: 0.0, dust=DUST):
    """m3/h where fan and filter agree. more: Pa of something bought at this flow."""
    a, b = 1.0, 400.0
    for _ in range(50):
        m = (a + b) / 2
        a, b = (m, b) if fan(kind, rpm, m) > filter_loss(m, *way, dust) + more(m) else (a, m)
    return a


def ef118(m3h):
    """Pa of the bought exhaust filter STEGO EF 118. Its maker gives no curve, but says that his filter fan falls from 55 to 42 m3/h with it.
    With the usual curve of a fan of 120 mm, 70 Pa and 160 m3/h (assumption), it takes 18 Pa at 42 m3/h."""
    usual = lambda q: 70.0 * (1 - (q / 160.0) ** 1.5)
    return (usual(42) - usual(55) / 55 * 42) / 42 * m3h


def drives(kind, m3h):
    """Torque of an unlucky motor over the torque of its wheel: a quarter of the power of the shaft goes into the air."""
    rpm = h.FAN[kind]['rpm']
    return torque('M36', rpm) / (m3h / 3600 * fan(kind, rpm, m3h) / 0.25 / (rpm * 2 * math.pi / 60))


def given():
    """{key of own_duty.csv: value}: what the drawn thing gives."""
    g = {}
    V, L, W = h.PUMP['M36P']['rpm'], h.PUMP['M36A']['rpm'], h.PUMP['M36A']['water']
    vac = lambda kPa: air('M36P', V, AIR - kPa * 1e3, AIR)
    g['vacuum_flow'], g['vacuum_deep'] = vac(58)[0], next(v for v in range(90, 40, -1) if vac(v)[0] > 0.2)
    g['vacuum_torque'] = torque('M36', V) / max(vac(v)[1] for v in (58, 70, 80))
    g['vacuum_amps'] = 1.2 / ((sum(vac(58)[1:]) * 0.4 * V * 2 * math.pi / 60 / 0.6 + 4) / 24)
    g['vacuum_bearing'] = bearing_hours('M36P', V, 58e3 * h.area() * 1e-6)
    jacket = lambda Q: 0.10e5 * Q * abs(Q)
    a, t, low = water('M36A', W, 0.1, 3.0, jacket)
    g['water_flow'], g['water_torque'] = a, torque('M36', W) / t
    g['coolant_flow'], g['coolant_each'], g['coolant_tools'], t = coolant()
    g['coolant_torque'] = torque('M36', W) / t
    q, t = air('M36A', L, AIR, AIR + 1.5e5)
    g['air_flow'], g['air_torque'] = q, torque('M36', L) / t
    g['air_bearing'] = bearing_hours('M36A', L, 1.5e5 * h.area() * 1e-6)
    g['shut_pressure'] = 4.0 / stalls('M36A')
    T, n, lock = worm(2400)
    g['winch_torque'], g['peel_torque'], g['winch_speed'], g['winch_lock'] = T, T, n, lock
    g['grip_force'] = next(v / 10 for v in range(300, 0, -1) if grip(v / 10) < torque('M15', 0) / 1.3)
    g['grip_way'], g['grip_lock'], g['grip_long'] = h.GRIP['travel'], grip_locks(), ownparts.build('A15G').said['long']
    turns = h.GRIP['wedge'] / 0.5
    g['grip_time'] = turns / (2400 / 60) + 0.05
    C, D = h.FAN['M36C']['rpm'], h.FAN['M36D']['rpm']
    g['cabinet_flow'], g['mill_flow'] = flows('M36C', C, *way('M36C')), flows('M36D', D, *way('M36D'))
    g['cabinet_dust'], g['mill_dust'] = flows('M36C', C, *way('M36C'), dust=FULL), flows('M36D', D, *way('M36D'), dust=FULL)  # fmt: skip
    g['bought_vent'] = g['cabinet_flow'] / flows(
        'M36C', C, *way('M36C', vent=False), more=lambda q: ef118(q) * DUST / CLEAN
    )
    g['cabinet_torque'], g['mill_torque'] = drives('M36C', g['cabinet_flow']), drives('M36D', g['mill_flow'])
    g['vent_loss'] = filter_loss(
        42, h.GRILLE['V120']['mat'][0] * h.GRILLE['V120']['mat'][1], 1, [(BEND, h.between('V120'))], CLEAN
    )
    g['vent_wire'], g['mill_wire'] = h.wire('V120'), h.wire('M36D')
    g['inlet_flow'] = flows('M36B', h.FAN['M36B']['rpm'], 56 * 56, 1, [(1.5, 56.4**2 - 36**2)])
    g['fan_torque'] = drives('M36B', g['inlet_flow'])
    g['oven_round'] = 2 * max(
        p[1][1][1][0] for p in [M for M in ownparts.build('M36H')['wheel']['ops'] if M[1][0] == 'poly']
    )
    g['oven_heat'] = hot_end()
    g['label_pull'] = torque('M20', 60) / 4.7e-3
    g['tip_torque'] = torque('M20', 60)
    g['tip_shaft'] = (
        2.4 + 0.0 + ownparts.build('M20A')['shaft']['ops'][0][1][3] - ownparts.build('M20A').said['long'] - 2.4
    )
    return g


def hot_end(oven=257.0, room=40.0):
    """°C at the front of the motor over the oven: heat that comes up the steel shaft, and what the fins and the stand give to the air."""
    shaft = 16.0 * math.pi * 9e-6 / 0.030  # W/K from the hot air to the sleeve, 30 mm of steel shaft in the roof
    fins = 25.0 * 4 * 2 * math.pi * (0.020**2 - 0.007**2)  # W/K, wind of the turning fins
    up = 16.0 * math.pi * 6.25e-6 / 0.007 + 0.02  # W/K on the way to the motor, with the air round it
    motor = 0.12  # W/K from motor and stand to the air
    a = shaft * oven + fins * room
    b = shaft + fins
    s = 1 / (1 / up + 1 / motor)
    sleeve = (a + s * room) / (b + s)
    return room + (sleeve - room) * s / motor + 1.5 / motor  # and its own 1.5 W


def table():
    g, out = given(), []
    for r in rd('Motors/inputs/own_duty.csv'):
        need, has = f(r['need']), g[r['key']]
        ok = has >= need if r['rule'] == 'least' else has <= need
        out.append(dict(kind=r['kind'], key=r['key'], place=r['place'], what=r['what'], rule=r['rule'], need=r['need'], gives=f'{has:.3g}' if has < 1000 else f'{has:.0f}', unit=r['unit'], margin=f"{(has / need if r['rule'] == 'least' else need / has):.2f}", met='yes' if ok else 'NO', need_is=r['need_is'], source=r['source'], how=r['how']))  # fmt: skip
    return out


def times(g):
    """inputs/drive_times.csv, the times of the program of the line, against what the drawn things give. A shutter may be up to 3 % faster than its line says, but not slower."""
    bad = []
    for r in rd('inputs/drive_times.csv'):
        if r['drive'] == 'M20G':
            has, start = g['winch_speed'] / 60 * math.pi * f(r['drum_mm']), 0.2
        else:
            has, start = h.GRIP['travel'] / (g['grip_time'] - 0.05), 0.05
        if not 0.97 * has <= f(r['mm_s']) <= has + 0.05 or f(r['start_s']) < start:
            bad.append(f"{r['axis']}: the table says {r['mm_s']} mm/s, {r['drive']} gives {has:.1f}")
    return bad


def main():
    R = table()
    slow = times(given())
    s = io.StringIO()
    w = csv.DictWriter(s, R[0], lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    bad = [r for r in R if r['met'] != 'yes']
    still = {r['made'] for r in rd('Motors/inputs/replaces.csv') if r['first_line'] == 'buy'}
    wrong = [r for r in bad if r['kind'] not in still]  # what misses a need may not take the place of the bought thing
    if '--check' in sys.argv:
        old = OUT.read_text(encoding='utf-8') if OUT.exists() else ''
        print(f"duty of our own pumps, gears and fans: {len(R)} needs, {len(bad)} not met, {len(wrong)} of them in a kind that the first line makes, {len(slow)} times of the program that do not fit" + ('' if old == s.getvalue() else ', the saved table is old'))  # fmt: skip
        print(*slow, sep='\n', end='\n' * bool(slow))
        return bool(wrong or slow) or old != s.getvalue()
    OUT.write_text(s.getvalue(), encoding='utf-8', newline='\n')
    for r in R:
        print(
            f"{r['kind']:5} {r['what'][:60]:60} {r['rule']} {r['need']:>7} has {r['gives']:>7} {r['unit']:6} x{r['margin']} {r['met']}"
        )
    print(*slow, sep='\n', end='\n' * bool(slow))
    return bool(wrong or slow)


if __name__ == '__main__':
    sys.exit(main())
