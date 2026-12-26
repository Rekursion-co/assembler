"""Calibrates one sensor that lies in the nest of the added module N22. It moves the sled and the press of N22 and talks to the card C1 (electronics/C1/registers.csv and jobs.csv).
instruments.py runs it for the check 'calibrate', in the line inside N21 and on a bench alone. Nothing here switches a machine on: the axes belong to a machine of runtime.py, which cuts them at any stop.

Modules/N22/recipes.csv says for each sensor what to do. how: distance (sled in front of the white target), force (press on the button), metal (steel target above the coil), and for light gates beam (receiver below a sender), card (white card above a gate that looks at surfaces), lamp (sender below a receiver).
A sensor that is not good enough is no fault of the machine: the answer is ok with passed = False, and the record says why. ok = None means that machine or card had a problem.
"""

import csv, math, pathlib, statistics, sys, threading, concurrent.futures as F

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import modbus

B = H.parent
C1 = B.parent / 'electronics/C1'
SLED, PRESS = 'N22/Y1', 'N22/Z2'
SPEED = {SLED: (40.0, 400.0), PRESS: (2.0, 20.0)}  # mm/s and mm/s2 at most, Modules/N22/axes.csv
SETTLE = 0.15  # s after a move
STIFF = 6.0  # 1/mm: no sensor reaches its full force on less than a sixth of a millimetre, with nest, cell and frame
KIND = {1: 'T1', 2: 'G1', 3: 'I1', 4: 'F1'}
SPOT = 0.007  # mm from one spot to the next: other grains of the target, other light
PAST = 1.03  # the table of a force button goes so far past its range: the program stops within 0.02 of a force, and just above its table the button already shows an overload
FULL = 200000  # thousandths of the usual light: end of the table of a light gate


def rd(f):
    with open(f, encoding='utf-8-sig', newline='') as h:
        return list(csv.DictReader(h))


LOST = (OSError, modbus.Lost, modbus.Refused)


class Problem(Exception):
    """Machine or card, not the sensor."""


class Refused(Exception):
    """The sensor is not good enough."""


class Card:
    """C1 by the names of its registers. line: modbus.Line."""

    def __init__(s, line, addr=247, table=None):
        s.line, s.addr, s.one = line, addr, threading.Lock()
        s.reg = {
            r['name']: (int(r['register'], 16), int(r['words']), r['unit']) for r in table or rd(C1 / 'registers.csv')
        }
        s.why = {int(r['job']): r['name'] for r in rd(C1 / 'jobs.csv') if r['job'].isdigit() and int(r['job']) >= 10}

    def get(s, name):
        a, n, _ = s.reg[name]
        with s.one:
            w = s.line.words(s.addr, 3, a, n)
        if n == 1:
            return w[0]
        if n == 2:
            v = w[0] << 16 | w[1]
            return v - (1 << 32) if v >> 31 else v
        return w

    def set(s, name, v):
        a, n, _ = s.reg[name]
        with s.one:
            s.line.regs(s.addr, a, [round(v) & 0xFFFF] if n == 1 else [round(v) >> 16 & 0xFFFF, round(v) & 0xFFFF])

    def point(s, i, raw, value, spread=0):
        """One line of the table that the card sends to the sensor."""
        raw, value = round(raw), round(value)
        with s.one:
            s.line.regs(
                s.addr,
                s.reg['point'][0] + 8 * i,
                [
                    raw >> 16 & 0xFFFF,
                    raw & 0xFFFF,
                    value >> 16 & 0xFFFF,
                    value & 0xFFFF,
                    min(math.ceil(spread), 65535),
                    0,
                    0,
                    1,
                ],
            )


class Calibrator:
    """bus: the bus of the control program. per: counts of the drives for a millimetre, drives: their names, both from the axes of the machine."""

    def __init__(s, bus, m, card, geometry=None, recipes=None, later=True):
        s.bus, s.m, s.card = bus, m, card
        A = bus.cfg['machines'][m]['axes']
        s.axis = {a: (A[a]['drives'][0], A[a]['per_mm'], A[a]['limits']) for a in (SLED, PRESS)}
        s.geo = geometry or {r['name']: float(r['value']) for r in rd(B / 'Modules/N22/geometry.csv')}
        s.recipe = {r['sensor']: r for r in recipes or rd(B / 'Modules/N22/recipes.csv')}
        s.pool = F.ThreadPoolExecutor(1) if later else None
        s.used = False

    def mods(s):
        return set()

    def off(s):
        """Power away from the sensor, whatever has happened. The axes stay where they are: runtime.py looks after them."""
        if s.used:
            s.used = False
            try:
                s.card.set('job', 0)
                s.card.set('nest_supply', 0)
                s.card.set('output', 0)
            except LOST:
                pass  # the card switches the nest off by itself when nobody speaks to it

    # --- small steps ---
    def wait(s, sec):
        t0 = s.bus.now
        while s.bus.now - t0 < sec:
            yield

    def do(s, f, *a):
        """A call to the card. The rest of the factory does not wait for it."""
        if s.pool is None:
            yield
            return f(*a)
        j = s.pool.submit(f, *a)
        while not j.done():
            yield
        return j.result()

    def get(s, name):
        return (yield from s.do(s.card.get, name))

    def set(s, name, v):
        yield from s.do(s.card.set, name, v)

    def at(s, a):
        d, per, _ = s.axis[a]
        return s.bus.position(d) / per

    def go(s, a, z, settle=SETTLE):
        d, per, (lo, hi) = s.axis[a]
        if not lo - 0.001 <= z <= hi + 0.001:
            raise Problem(f'{a} cannot go to {z:.2f}')
        way = abs(z - s.at(a))
        if way < 0.5 / per:
            return
        v, acc = SPEED[a]
        sec = max(1.875 * way / v, math.sqrt(5.78 * way / acc), 0.05)
        s.bus.move(d, z * per, sec, way * per)
        yield
        t0 = s.bus.now
        while not s.bus.standstill(d):
            if s.bus.now - t0 > sec + 4.0:
                raise Problem(f'{a} does not arrive')
            if s.bus.error(d):
                raise Problem(f'{a}: {s.bus.error(d)}')
            yield
        if abs(s.at(a) - z) > 0.05:
            raise Problem(f'{a} stands at {s.at(a):.2f}, not at {z:.2f}')
        yield from s.wait(settle)

    def job(s, n, **given):
        """One job of the card. A reading in which something still moved or that was noisy is repeated twice."""
        for k, v in given.items():
            yield from s.set(k, v)
        for again in range(3):
            yield from s.set('job', n)
            t0 = s.bus.now
            while (state := (yield from s.get('state'))) == 1:
                if s.bus.now - t0 > 12.0:
                    raise Problem(f'job {n} of the card does not end')
                yield
            if state == 2:
                return
            why = yield from s.get('why')
            if why not in (13, 14) or again == 2:
                break
            yield from s.wait(0.3)
        text = f'{s.card.why.get(why, why)} in job {n}'
        raise (Problem if why in (13, 18) else Refused)(text)

    # --- one sensor ---
    def program(s, sensor):
        """sensor: name in recipes.csv, like 'T1 30-130'."""
        out = dict(sensor=sensor, passed=False, number='', points=[], checks=[], why='')
        s.used = True
        t0 = s.bus.now
        try:
            r = s.recipe[sensor]
            for a in (SLED, PRESS):
                if abs(s.at(a)) > 0.1:
                    raise Problem(f'{a} is not at home')
            f = yield from s.get('faults')
            if f & 0b1111110 & ~(0b1000 if r['how'] != 'force' else 0):
                raise Problem(f'the card reports a fault, bits {f:b}')
            yield from s.set('job', 0)
            yield from s.set('output', 0)
            yield from s.set('nest_supply', {5: 1, 24: 2}[int(r['supply_V'])])  # 24 V would burn a force button
            yield from s.wait(0.4)
            yield from s.job(1)
            kind, variant = (yield from s.get('kind')), (yield from s.get('variant'))
            out['number'] = ''.join(f'{w:04x}' for w in (yield from s.get('chip')))
            if KIND.get(kind) != r['kind'] or variant != int(r['variant']):
                raise Refused(f'this is {KIND.get(kind, kind)} variant {variant}, not {sensor}')
            yield from s.set('means', int(r['means']))
            yield from s.set('time', int(r['time_ms']))
            yield from getattr(s, 'card_' if r['how'] == 'card' else r['how'])(r, out)
            out['passed'] = True
        except Refused as e:
            out['why'] = str(e)
        except (Problem, *LOST) as e:
            yield from s.back(True)
            return dict(ok=None, value=out, why=str(e))
        try:
            yield from s.back(False)
        except Problem as e:
            return dict(ok=None, value=out, why=str(e))
        out['seconds'] = round(s.bus.now - t0, 1)
        return dict(ok=True, value=out, why=out['why'])

    def back(s, quiet):
        """Press up first, then the sled to where sensors are laid in."""
        try:
            yield from s.go(PRESS, 0.0)
            yield from s.go(SLED, 0.0)
        except Problem:
            if not quiet:
                raise

    @staticmethod
    def points(r):
        n, a, b = int(r['points']), float(r['from']), float(r['to'])
        return [a + (b - a) * i / (n - 1) for i in range(n)]

    @staticmethod
    def between(r):
        """Places for the check, never a point of the table."""
        P = Calibrator.points(r)
        return [(P[i] + P[i + 1]) / 2 for i in sorted({0, len(P) // 4, len(P) // 2, 3 * len(P) // 4, len(P) - 2})]

    def finish(s, r, n):
        yield from s.set('points', n)
        if r['trim'] == 'yes':
            yield from s.job(4)
        yield from s.job(3)

    def judge(s, r, out, want, source, spots=((None, None),)):
        """Reads the sensor with its new table and compares what its output shows with the reference, as the mean over a few spots."""
        got = []
        for axis, z in spots:
            if axis:
                yield from s.go(axis, z, 0.08)  # the sensor averages over its last pictures
            yield from s.job(7, source=source)
            now = []
            for k in ('error', 'paired', 'job_out', 'job_loop'):
                now.append((yield from s.get(k)))
            got.append(now)
        off, real, volt, amps = (statistics.fmean(c) for c in zip(*got))
        k = 1e6 if source == 1 else 1e3
        off, real = off / k, real / k
        name, shown = ('volt', volt / 1e6) if r['volt_to'] else ('loop', amps / 1e6)
        out['checks'].append([round(real, 4), round(off, 4), round(shown, 4)])
        if abs(off) > float(r['good']):
            raise Refused(f'{off:+.4f} {r["unit"]} wrong at {want:g}')
        a, b, lo, hi = float(r['from']), float(r['to']), float(r[name + '_from']), float(r[name + '_to'])
        mid = (a + b) / 2 if r['how'] == 'distance' else 0.0
        ideal = lo + (real + mid - a) / (b - a) * (hi - lo)
        if abs(shown - ideal) > float(r['good_out']):
            raise Refused(f'output shows {shown:.3f}, not {ideal:.3f} {"V" if name == "volt" else "mA"}')

    # --- the ways ---
    def warm(s, r):
        """Waits until the sensor gets warmer by less than 0.1 °C in this time."""
        t0, was = s.bus.now, None
        while True:
            yield from s.job(8)
            t = yield from s.get('raw_temperature')
            if was is not None and abs(t - was) < 1:
                return
            if s.bus.now - t0 > 400.0:
                raise Refused('its temperature does not settle')
            was = t
            yield from s.wait(float(r['warm_s']))

    def distance(s, r, out):
        """The zero of T1 is the middle of its range. Farther away counts up, and so does the scale when the sled goes south.
        One spot alone is wrong by the grain of the target, so each point of the table is the mean of many spots a few um apart.
        """
        a, b, n, many = float(r['from']), float(r['to']), int(r['points']), int(r['spots'])
        mid, half = (a + b) / 2, (b - a) / 2 * 1.01
        # sled axis: 0 at the place for laying in, minus is south. distance = white target - contact 3 - front of the sensor
        place = lambda d: s.geo['white_y'] - s.geo['load_y'] - float(r['front_mm']) - d
        spots = lambda d: [(SLED, place(d + SPOT * (k - (many - 1) / 2))) for k in range(many)]
        yield from s.go(SLED, place(mid))  # nearer or farther it sees nothing and gives no temperature either
        yield from s.warm(r)
        yield from s.set('scale_set', 0)
        for i in range(n):
            d, R, V = mid - half + 2 * half * i / (n - 1), [], []
            for axis, z in spots(d):
                yield from s.go(axis, z, 0.04)
                yield from s.job(8)
                R.append((yield from s.get('raw')))
                V.append((yield from s.get('scale')))
            v = statistics.fmean(V)
            if abs(v / 1e6 - (d - mid)) > 0.15:
                raise Problem(f'the scale shows {v / 1e6:.3f} mm, the motor {d - mid:.3f}')
            # the sensor moves along the target, so that a part of the spread is the way itself
            slope = (R[-1] - R[0]) / (V[-1] - V[0]) if V[-1] != V[0] else 0.0
            err = statistics.stdev(x - slope * y for x, y in zip(R, V)) / math.sqrt(many)
            yield from s.do(s.card.point, i, statistics.fmean(R), v, err)
            out['points'].append([round(v / 1e6, 4), round(statistics.fmean(R)), round(err, 1)])
        yield from s.finish(r, n)
        for d in reversed(Calibrator.between(r)):
            yield from s.judge(r, out, d, 1, spots(d))

    def under(s, r):
        """The sled brings the spot of the sensor below the tip."""
        yield from s.go(SLED, s.geo[f'{r["tip"]}_y'] - float(r['spot_mm']) - s.geo['load_y'])

    def force(s, r, out):
        """Up in steps, each point paired with the real force. Then down again for the check, so that hysteresis is seen too."""
        top = float(r['to'])
        most = min(1.1 * top, s.geo[f'{r["tip"]}_most_N'])
        cell = 1 if r['tip'] == 'force_1000' else 2
        yield from s.under(r)
        yield from s.set('cell', cell)
        yield from s.wait(0.5)
        yield from s.set('tare', 1)
        yield from s.wait(0.3)
        touch = s.geo[f'{r["tip"]}_z'] - s.geo['plane_z'] - float(r['high_mm'])
        z = touch - 3.0
        yield from s.go(PRESS, z)

        def now():
            yield from s.wait(int(r['time_ms']) / 1000.0 + 0.02)
            f = (yield from s.get('force')) / 1000.0
            if f > most:
                raise Refused(f'{f:.1f} N where {most:.0f} N are allowed')
            return f

        # the motor could break the cell, which stands 1.2 times its range. So the last way goes in steps, each shorter than a stiff sensor needs for too much force
        f, step = (yield from now()), 0.02
        while z < touch - 0.6 and abs(f) <= 0.01 * top:
            z += 0.2
            yield from s.go(PRESS, z)
            f = yield from now()
        if abs(f) > 0.01 * top:
            raise Refused(f'{f:.2f} N before the tip touches: the sensor lies wrong')
        while f < 0.01 * top:
            z += step
            if z > touch + 1.0:
                raise Refused('no force: is there a sensor?')
            yield from s.go(PRESS, z)
            f = yield from now()
        k = max(f / step, top / 1.5)  # N/mm, gets better with every step
        P = [f * PAST for f in Calibrator.points(r)]

        def reach(want):
            nonlocal z, f, k
            for _ in range(12):
                if abs(f - want) < 0.02 * top:
                    return
                old = f, z
                z = max(touch - 0.6, z + max(-0.3, min((1.1 * most - f) / STIFF / top, 0.9 * (want - f) / k)))
                yield from s.go(PRESS, z)
                f = yield from now()
                if abs(z - old[1]) > 1e-4 and (f - old[0]) / (z - old[1]) > 0:
                    k = max((f - old[0]) / (z - old[1]), 0.2 * k)
            raise Refused(f'the force does not reach {want:.1f} N')

        for i, want in enumerate(P):
            if want <= 0.0:
                yield from s.go(PRESS, touch - 0.6)
                yield from now()
            else:
                if i == 1 and P[0] <= 0.0:
                    yield from s.go(PRESS, z)
                    f = yield from now()
                yield from reach(want)
            yield from s.job(2, index=i, source=2)
            out['points'].append(
                [(yield from s.get('paired')) / 1000.0, (yield from s.get('raw')), (yield from s.get('raw_spread'))]
            )
        yield from s.finish(r, len(P))
        for want in reversed(Calibrator.between(r)):
            yield from reach(want)
            yield from s.judge(r, out, want, 2)

    def metal(s, r, out):
        """A switch: raw numbers over its whole way, limits at the places where it has to switch. Then the target passes them slowly and the real places are read."""
        yield from s.under(r)
        z = lambda high: s.geo['metal_z'] - s.geo['plane_z'] - float(r['high_mm']) - high
        on, off, ways = float(r['to']), float(r['from']), sorted(map(float, r['points'].split()), reverse=True)
        raw = {}
        for i, h in enumerate(ways):
            yield from s.go(PRESS, z(h))
            yield from s.job(2, index=i, source=0, given=round(h * 1e6))
            raw[h] = yield from s.get('raw')
            out['points'].append([h, raw[h], (yield from s.get('raw_spread'))])
        yield from s.finish(r, len(ways))
        yield from s.job(6, given=raw[on], given_2=raw[off])
        yield from s.edges(r, out, PRESS, z, on, off)

    def edges(s, r, out, axis, place, on, off):
        """Moves in steps of a fifth of the tolerance over both places and looks at the output."""
        good = float(r['good'])
        for name, want, way in (('on', on, -1), ('off', off, 1)):
            h = want - way * 3 * good
            yield from s.go(axis, place(h))
            yield from s.wait(0.1)
            first = (yield from s.get('inputs')) & 1
            found = None
            while abs(h - want) < 3.2 * good:
                h += way * good / 5
                yield from s.go(axis, place(h))
                if (yield from s.get('inputs')) & 1 != first:
                    found = h
                    break
            out['checks'].append([name, want, None if found is None else round(found, 3)])
            if found is None or abs(found - want) > good or first != (name == 'off'):
                raise Refused(f'switches {name} at {found if found is None else round(found, 2)} mm, not at {want:g}')

    def gate(s, r, out, dark, lit, worth):
        """Table and limits of a light gate from two raw numbers. Its line is straight, so the third point lies far up on it."""
        # the weakest eye and the weakest lamp of their data sheets: with less it switches on its own noise
        if lit - dark < int(r['least_raw']):
            raise Refused(f'it sees too little light: {dark} dark, {lit} lit')
        for i, v in enumerate((0, worth, FULL)):
            yield from s.do(s.card.point, i, dark + (lit - dark) * v / worth, v)
        out['points'] += [[0, dark, 0], [worth, lit, 0]]
        yield from s.finish(r, 3)
        yield from s.job(6, given=int(r['to']), given_2=int(r['from']))

    def look(s, r, out, name, want, high):
        """Light that the gate sees now, in thousandths, and its output. want None: only the output counts."""
        yield from s.job(7, source=0, given=want or 0)
        v, on = (yield from s.get('value')), bool((yield from s.get('inputs')) & 1)
        out['checks'].append([name, v, on])
        if want is not None and abs(v - want) > float(r['good']) / 1000 * max(want, 1000):
            raise Refused(f'{name}: it reads {v}, not {want}')
        if on != high:
            raise Refused(f'{name}: the output is {"on" if on else "off"}')

    def raw(s):
        yield from s.wait(0.05)
        yield from s.job(8)
        return (yield from s.get('raw'))

    def above(s, y, mm, r):
        """The gate goes below the lamp or the eye that looks down, and the press brings that to this distance."""
        yield from s.go(SLED, s.geo[y] - s.geo['load_y'])
        yield from s.go(PRESS, s.geo['ref_z'] - s.geo['plane_z'] - float(r['high_mm']) - mm)

    def beam(s, r, out):
        """A receiver below a sender of known light. Its output is on when the beam is broken."""
        yield from s.above('lamp_y', 100.0, r)
        dark = yield from s.raw()
        yield from s.set('output', 1)
        yield from s.wait(0.3)
        lit = yield from s.raw()
        worth = round(s.geo['lamp_light'] * 10)  # 1000 are 100 nW on each mm2
        yield from s.gate(r, out, dark, lit, worth)
        yield from s.wait(0.05)
        yield from s.look(r, out, 'beam', worth, False)
        yield from s.set('output', 0)
        yield from s.wait(0.1)
        yield from s.look(r, out, 'no beam', 0, True)

    def card_(s, r, out):
        """A gate that looks at surfaces: nothing above it, then a white card. Its output is on when something is near."""
        z = lambda mm: s.geo['card_z'] - s.geo['plane_z'] - 4.8 - mm
        dark = yield from s.raw()
        yield from s.go(SLED, s.geo['card_y'] - s.geo['load_y'])
        yield from s.go(PRESS, z(float(r['high_mm'])))
        lit = yield from s.raw()
        yield from s.gate(r, out, dark, lit, 1000)
        yield from s.look(r, out, 'white card', 1000, True)
        yield from s.go(PRESS, z(float(r['far_mm'])))
        yield from s.look(r, out, 'white card at the end of its range', None, True)
        yield from s.go(PRESS, 0.0)
        yield from s.go(SLED, 0.0)
        yield from s.look(r, out, 'nothing', 0, False)

    def lamp(s, r, out):
        """A sender stays dark until it has a table. The receiver that looks down says whether it is bright enough: its output goes through 10 kOhm to contact 5, and dark means on."""
        yield from s.above('eye_y', 100.0, r)
        yield from s.set('output', 1)
        yield from s.wait(0.3)
        before = (yield from s.get('loop')) / 1e6
        if before < 1.0:
            raise Problem(f'the receiver above the nest does not say dark: {before:.2f} mA')
        for i, v in enumerate((0, 1000, FULL)):
            yield from s.do(s.card.point, i, v, v)
        yield from s.finish(r, 3)
        yield from s.wait(0.3)
        after, on = (yield from s.get('loop')) / 1e6, bool((yield from s.get('inputs')) & 1)
        out['checks'].append(['sends', round(after, 3), on])
        if after > 0.2:
            raise Refused('too dark, less than half of the usual light')
        if not on:
            raise Refused('its output does not say that it sends')
