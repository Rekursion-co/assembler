"""The four cells, the axis cell and its lift without hardware: drives with following error, home switches, spindles, fans, air, heaters, parts, tools and people. For test_cells.py and a try at home:

python simcell.py Gauge              the page of the cell on this computer with simulated hardware, ten times faster than real. Press Go. The person at the hatch is played too
python simcell.py Gauge --speed 1    in real time
python simcell.py Gauge --once       without the page: prints what happens until the list is finished

Faults are planted here: a stuck signal, a blocked axis, a dead fan, an empty tray. The program does not know about them, it only sees its signals.
Not exact physics: times and stiffness are chosen near what the tables say, so that every order has something to wait for.
"""

import bisect, copy, json, math, pathlib, random, re, sys, zlib, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import cells, jobs, pull, runtime as R, simaxis, simhw, torque, track, trays, turn

STAR, CONE = (0.03, -0.02), (
    -0.04,
    0.05,
)  # mm along X and Y that ball and cone of the gauge cell stand beside their drawn places
CLOSES = re.compile('takes (it from|the plate)|jaws close')  # moves of the jaws of the gauge cell onto a part
# what the certificates and the micrometer say about the masters of the gauge cell, and it is true here
MASTERS = dict(rings={'40': 40.0012, '25': 24.9991, '16': 16.0014}, step=13.004, micro=0.001, bar=0.004)
HIGH = 0.3  # mm that the ring stands higher over the ball than drawn while nothing presses on it: its stop
LIES = dict(across=0.08, along=-0.06, askew=0.0004, wide=0.05, long=-0.04, hole=0.03, pad=0.05, low=0.12, tilt=0.0004)
LAG = 0.012  # s that a drive runs behind
ROOM = 25.0
DELAY = (
    0.03  # s from a touch until the program can read it: 12 ms of the board, the rest is the line, electronics/C1/gauge
)


def wrist(c):
    """What the sensor on the wheel of the wrist shows at the angle c. Its magnet sits anyhow, the sensor counts the other way round and is not quite even."""
    return (211.3 - c + 0.5 * math.sin(math.radians(c + 30))) % 360


class CellBus:
    def __init__(s, cfg, seed=1, dt=0.02):
        s.cfg, s.now, s.rng = cfg, 0.0, random.Random(seed)
        s.cal = dict(
            zero=ZERO,
            give={f'{k} spring switch': (q['load'] + q['rate'] * q['switch']) / q['bends'] for k, q in SPRING.items()},
            angle={'Wrist angle sensor': [[c, round(wrist(c), 2)] for c in (-90, 0, 90, 180)]},
            place=dict(ball=list(STAR), cone=list(CONE), high=HIGH),
            masters=copy.deepcopy(MASTERS),
        )
        if 'Axis' in {c['cell'] for c in cfg['machines'].values()}:
            s.cal['camera'] = simaxis.CAL
        s.d, s.ref = {}, {}
        s.w = {}
        s.at = {}
        for m, c in cfg['machines'].items():
            if c['cell'] not in s.w:
                s.w[c['cell']] = World(s, c['cell'], cells.load(c['cell'], c.get('folder')))
            w = s.w[c['cell']]
            w.slow = max(c.get('short', 1.0), 0.03)
            w.short = c.get('short', 1.0)
            for n, a in c['axes'].items():
                w.axis[n] = a
                w.unit[n] = m
                for d in a['drives']:
                    s.d[d] = C.defaultdict(float, p=0.0, dem=0.0, e=0.0, plan=None, rest=None, on=False, want=False, br=True, brat=-9.0, stuck=False, err='', axis=n, cell=c['cell'], per=a['per_mm'], sure=a.get('edge') is None, met=None, edge=a.get('edge'))  # fmt: skip
                    s.ref[d] = (a.get('edge') or 0.0) * a['per_mm']
        for c, w in s.w.items():
            for n, q in w.q['signals'].items():
                s.at[tuple(q['at'])] = (c, n)
            for n, h in w.q['heaters'].items():
                w.hot[n] = ROOM
                for k in ('power', 'main'):
                    s.at[(c, *h[k])] = (c, f'{n} relay')
                s.at[(c, *h['sensors'][0])] = (c, n)

    # --- drives ---
    def step(s, dt):
        s.now += dt
        for w in s.w.values():
            w.step(dt)
        power = {n: w.power() for n, w in s.w.items()}
        for k, d in s.d.items():
            if d['plan'] is None and d['rest'] == (
                d['on'],
                d['want'],
                d['err'],
                d['stuck'],
                d['p'],
                d['dem'],
                d['e'],
                power[d['cell']],
            ):
                continue  # nothing has changed since it came to rest
            w = s.w[d['cell']]
            if not power[d['cell']]:
                d['on'], d['since'], d['plan'] = False, 0.0, None
                if d['edge'] is not None:
                    d['sure'] = False
            elif d['want'] and not d['err'] and not d['on']:
                d['since'] += dt
                d['on'] = d['since'] > 0.15
            elif not d['want'] or d['err']:
                d['on'], d['since'], d['plan'] = False, 0.0, None
            q = d['plan']
            if q:
                if q[0] == 'track':
                    _, t, i, per = q
                    d['dem'] = t.place(t.run(s.now))[i] * per
                    if t.over():
                        d['plan'] = None
                else:
                    _, a, z, t0, T, r = q
                    u = min((s.now - t0) / T, 1.0)
                    d['dem'] = a + (z - a) * (track.even(u, r) if r is not None else 10 * u**3 - 15 * u**4 + 6 * u**5)
                    if u >= 1.0:
                        d['plan'] = None
            elif d['on'] is False:
                d['dem'] = d['p'] + d['e']
                if not d['want'] or d['err'] or not power[d['cell']]:
                    d['rest'] = (d['on'], d['want'], d['err'], d['stuck'], d['p'], d['dem'], d['e'], power[d['cell']])
                continue
            if d['stuck'] or not d['on']:
                continue
            to = d['dem'] - d['e'] - d.get('back', 0.0)  # back: this motor of a pair stays behind the other one
            stop = w.stop(d['axis'])
            if stop is not None:
                z = stop[0] * d['per']
                to = min(to, z) if stop[1] > 0 else max(to, z)
            old = d['p']
            d['p'] += (to - d['p']) * (1 - math.exp(-dt / LAG))
            if abs(d['p'] - to) < 0.002 * d['per']:
                d['p'] = to
                if stop is None and d['plan'] is None:
                    d['rest'] = (d['on'], d['want'], d['err'], d['stuck'], d['p'], d['dem'], d['e'], power[d['cell']])
            if d['edge'] is not None and not w.blind(d['axis']):
                e, side, deg = d['edge'] * d['per'], 1 if d['edge'] > 0 else -1, w.axis[d['axis']]['unit'] == 'degree'
                if deg:  # it comes by once in every turn
                    turn = 360.0 * d['per']
                    e += turn * round((d['p'] - e) / turn)
                # it counts when it comes on, on the way home, and before that it has to be off: that takes some way, see simhw.HomeSwitch
                if (d['p'] - e) * side >= simhw.HomeSwitch.LATE['degree' if deg else 'mm'] * d['per']:
                    d['off'] = True
                elif (d['p'] - e) * side < 0 and d.pop('off', False) and (d['p'] - old) * side < 0:
                    d['met'] = e + d['e']

    def here(s, k, z):
        if s.w[s.d[k]['cell']].axis[s.d[k]['axis']]['kind'] == 'small':
            return  # it measures its own place, bus.Bus.here leaves it out too
        s.d[k]['e'] = z - s.d[k]['p']
        s.d[k]['dem'] = z

    def position(s, k):
        return s.d[k]['p'] + s.d[k]['e']

    def demand(s, k):
        return s.d[k]['dem']

    def standstill(s, k):
        return s.d[k]['plan'] is None and (s.d[k]['stuck'] or not s.d[k]['on'] or abs(s.d[k]['dem'] - s.position(k)) < 0.03 * s.d[k]['per'] or s.w[s.d[k]['cell']].stop(s.d[k]['axis']) is not None)  # fmt: skip

    def torque(s, k, on):
        s.d[k]['want'] = on

    def enabled(s, k):
        return s.d[k]['on']

    def brake(s, k, open_):
        d = s.d[k]
        if open_ == d['br']:
            d['br'], d['brat'] = not open_, s.now

    def brake_set(s, k):
        return s.d[k]['br'] and s.now - s.d[k]['brat'] > 0.04

    def move(s, k, z, sec, dist, ramp=None):
        d = s.d[k]
        d['plan'] = 'go', d['dem'], z, s.now, max(sec, 0.02), ramp

    def follow(s, k, way, i, per):
        s.d[k]['plan'] = 'track', way, i, per

    def halt(s, k, *sec):
        d = s.d[k]
        if d['plan'] and d['plan'][0] == 'track':
            d['plan'][1].stopping = True
        else:
            d['plan'] = None

    # --- the board of the probe and the glass scales ---
    def still(s, a):
        w = s.w[s.at[a][0]]
        return w.frozen is not None or s.now - DELAY - w.calm > 0.2

    def lost(s, a):
        return False

    def silent(s, a):
        w = s.w[s.at[a][0]]
        return 0.02 if w.frozen is None else s.now - w.frozen[0]

    def length(s, a):
        return s.read(a)

    def correct(s, k, by):
        d = s.d[k]
        d['e'] -= by
        d['dem'] -= by
        d['sure'] = True

    def unsure(s, k):
        return s.d[k]['edge'] is not None and not s.d[k]['sure']

    def met(s, k, new=False):
        if new:
            s.d[k]['met'] = None
        return s.d[k]['met']

    def error(s, k):
        return s.d[k]['err']

    def clear(s, k):
        if s.d[k].get('once'):
            s.d[k]['err'] = ''

    def safety(s):
        return True

    # --- signals ---
    def write(s, a, v):
        if a in s.at:
            c, n = s.at[a]
        else:
            c, n = s.at[(a[0].split()[0], *a[1:])]
        s.w[c].put(n, v == 'on')

    def dial(s, a, mA):
        c, n = s.at[a]
        q = s.w[c].q['signals'][n]
        s.w[c].set[n] = cells.asked(q, mA)

    def spin(s, a, rpm):
        c, n = s.at[a]
        s.w[c].set[n] = rpm

    def speed(s, a):
        c, n = s.at[a]
        return s.w[c].shown(n)

    def read(s, a):
        c, n = s.at[a]
        return s.w[c].shown(n)

    def level(s, a):
        c, n = s.at[a]
        w = s.w[c]
        q = w.q['signals'][n]
        if n in w.wire:
            return w.wire[n]
        v = w.shown(n)
        full = q['full']
        if q.get('range') == 'button':
            return ZERO.get(n, 500.0) + 4000 * v / full
        if q.get('range', '4-20') != '4-20':
            return v / full * {'volt': 5000, 'place': cells.PLACE}[q['range']] if q['range'] != 'mA' else v * 1000
        return 12000 + v / full * 8000 if q.get('low', 0) <= -0.2 * full else 4000 + v / full * 16000

    def temp(s, a):
        c, n = s.at[(a[0].split()[0], *a[1:])]
        w = s.w[c]
        return 1370.0 if n in w.wire else w.hot[n] + s.rng.uniform(-0.2, 0.2)

    def load(s, k):
        d = s.d[k]
        w = s.w[d['cell']]
        n = next((n for n, q in w.q['signals'].items() if q['at'] == ['drive', k] and q['kind'] == 'current'), None)
        return w.shown(n) / w.q['signals'][n]['full'] if n else 0.0

    def picture(s, a, key=None):
        return s.w[s.at[a][0]].own.picture()

    def lag(s, k):
        d = s.d[k]
        n = next((n for n, q in s.w[d['cell']].q['signals'].items() if q['at'] == ['drive', k]), None)
        w = s.w[d['cell']]
        return w.stuck[n] if n in w.stuck else abs(d['dem'] - s.position(k)) / d['per']


# Springs under the work of the motor cell that stand under load (design/Motors). bends: N for each mm that press and screw give way, assumed until the bench test has found it.
SPRING = dict(
    Press=dict(axis='press/Press Z', what='hot plate down', up='hot plate up', load=2400.0, rate=720.0, switch=0.25, stop=0.9, bends=20000.0, need=2500.0, top=3100.0),
    Join=dict(axis='join/Join Z', what='pin down', up='pin up', load=456.0, rate=285.0, switch=0.2, stop=1.1, bends=5000.0, need=500.0, top=800.0, beside='join/Join X'),
)  # fmt: skip


ZERO = {
    'Load cell': 430.0,
    'Wire load cell': 610.0,
}  # mV that each force button shows without a load. Its maker allows 300 to 700


# The force block: stacks of eight disc springs 20 x 10.2 x 0.8 beside each other, five under the press and one under the pin
BLOCK = dict(Press=('plate on the block', 5), Join=('pin on the block', 1))


def disc(x):
    """N of one stack of the force block that gives way by x mm. Almen and Laszlo."""
    wide, bore, t, h, d = 20.0, 10.2, 0.8, 0.55, 20 / 10.2
    k = ((d - 1) / d) ** 2 / ((d + 1) / (d - 1) - 2 / math.log(d)) / math.pi
    s = min(max(x, 0.0) / 8, h) / t
    flat = max(x - 8 * h, 0.0) * 50000  # then they lie on each other
    return 4 * 206000 / 0.91 * t**4 / (k * wide * wide) * s * ((h / t - s) * (h / t - s / 2) + 1) + flat


class World:
    """What happens in one cell: air, suction, speeds, parts, tools, people."""

    def __init__(s, bus, name, q):
        s.bus, s.name, s.q = bus, name, q
        s.plant = None
        s.axis, s.unit = {}, {}
        s.out, s.when, s.set = {}, {}, C.defaultdict(float)
        s.wire_end = ''  # of the winder: '', laid, cutter or tooth
        s.rpm = C.defaultdict(float)
        s.hot = {}
        s.stuck, s.wire, s.dead = {}, {}, set()  # signal -> value, signal -> uA, outputs without effect
        s.coil, s.laid, s.cups = (
            0.352,
            {},
            {},
        )  # mm, the real sheet of the coil that is in. The sheets that lie in the stator and in the rotor of each motor
        s.cut = [0.0, 0.0]  # seconds along the outline of a sheet, and seconds of them with beam and air
        s.sheet = False  # a sheet hangs at the magnet
        s.slip = {}  # spindle -> share of the speed that it really reaches
        s.gone = set()  # part, tool, strip, wire, screw, pallet, cap: what is missing
        s.shut, s.ok, s.mains = True, False, True
        s.bar = dict(Gauge=0.0, Motors=4.0).get(name, 0.0)
        s.air = lambda: 7.5  # the mill takes its air from the motor cell: join() sets this
        s.leak = 0.0
        s.tray = 1
        s.trays = [1] * 4  # the long mill: metal of each chip tray, 1 aluminium, 2 steel
        s.filled = {}
        s.tool = None
        s.disc = None  # what the person has put into the disc of a mill. None: what the program believes
        s.fresh = []  # cutters that came new into their holders
        s.rack = dict(enumerate(jobs.longbed.racks(q), 1)) if name == 'LongMill' else {}  # angle heads in their forks
        s.raised = None  # the long mill: mm of the second strips that lie on its bed. None: nobody has touched them yet
        s.longer = {}  # cutter -> mm that its holder is longer than the table says, where it is not as at the beginning
        s.hangs = s.table = False
        s.turns = (
            'lost',
            -9.0,
        )  # the turntable in the pit of the long mill: lost, there, moves or done, and since when. It has a control of its own
        s.turned, s.left = 0, None  # how often it has moved, and where the cutter stood when it began
        s.beside, s.empty = (
            {},
            set(),
        )  # (pallet, number of a blank) -> mm to the right, away from its bar, too high, too long. Places where no blank lies
        s.give, s.table_ = (
            0.04,
            {},
        )  # mm that the stylus gives way before the probe says it. The boxes of the pallet that is on the table
        s.star, s.cone = dict(zip('XY', STAR)), dict(zip('XY', CONE))
        s.size = 0.0
        s.high = HIGH
        s.hang = None  # mm before its end at which a way down puts the part on the ball of the probe
        s.felt = C.deque([(-9.0, 0.0)], 50)  # when the push at the ball has changed, and to what
        s.calm = -9.0  # since when it is the same
        s.pushed = 0.0  # the farthest of all
        s.frozen = None  # since when the board of the probe says the same, and what
        s.wrist = 0.0  # degrees that the wheel of the wrist has slipped
        s.slid = C.defaultdict(float)  # mm that an axis has slipped behind its motor
        s.faces = None, []
        # how the part lies in the hand: across, along (mm), askew (radians), wide, long (mm more than drawn), hole (mm that its holes stand off along it).
        # pad: how far the fixed pad stands behind its place. low: mm that its lower side lies higher than drawn, tilt: and so much more for each mm along the hand
        s.lies = C.defaultdict(float, LIES)
        s.sides = {}  # step -> direction in the hand to which the edge that is cut there looks, angle of the wrist
        s.deep, s.over = {}, (
            None,
            {},
        )  # step -> how much less deep than it should the cone has cut, mm: (least, most). mm over the ring by step, as the list says
        s.temp = dict(Part=21.0, Master=21.0)
        s.plate = 0.06, 0.15  # mm across and along that the plate of the masters lies beside its place in the hand
        s.arm, s.wave = (
            0.012,
            60.0,
        )  # mm that the slides of the arm run from straight, up and down, and how long their waves are
        s.hollow = 0.0, 0.0  # mm that a part is hollow at the side that lies below at first, and at the other one
        s.deeper = 0.0  # mm that the floors of a part lie deeper than drawn
        s.offs = {}  # step -> how much farther from the edge the cone has run than it should, mm: (least, most)
        s.slow = 1.0  # tests: share of the warming time
        s.short = 1.0  # tests: share of all waiting times
        s.slab = s.carried = s.stator = (
            None  # °C of the stator on the cooling block, in the hand and on the grinding table
        )
        s.lag = 1.0  # tests: how much longer it takes to cool than calculated
        s.leaky, s.loose = (
            0.0,
            False,
        )  # kohm from a winding to the stack, 0: none. A pin or a wire of the leak test hangs loose
        s.strong, s.rubs = (
            1.0,
            0.0,
        )  # the motor under test: its voltage and torque as a share of a good one, and Nm with which it rubs
        s.spun = 0.0, 0.0, 0.0  # s, degrees and turns a minute of the load when somebody last looked
        s.motors, s.volts = None, {}  # what a good motor shows, and that for each speed that came up
        s.err = 0.03  # mm that the turning tool stands farther out than anybody thinks
        s.cuts = {}  # last cut of a fit -> (that error, how much deeper the slide went than on the drawing)
        s.soft, s.thick, s.most = (
            {},
            0.0,
            {},
        )  # springs: share of their load. mm that the work is higher than on the drawing. largest force
        s.strips, s.pull, s.open = (
            False,
            None,
            False,
        )  # lift: a tray lies on it, since when the axis cell is at it, and its shutter is open
        s.harm = ''  # what would have spoiled a part or a tool, seen from the machine and not from the program
        s.was = s.slow_s = s.dry_s = 0.0
        s.own = simaxis.Bench(s) if name == 'Axis' else None

    # helpers
    def m(s, n):
        return s.plant.m[s.unit[n]]

    def z(s, n):
        a = s.axis[n]
        return s.bus.d[a['drives'][0]]['p'] / a['per_mm']

    def power(s):
        return s.ok and s.shut and s.mains and not s.open

    def modules_start(s):
        """A new start of the program puts every output off and every analog output to zero, modbus.Module.start."""
        for n, v in s.out.items():
            if v:
                s.out[n], s.when[n] = False, s.bus.now
        s.set.clear()

    def put(s, n, v):
        if s.out.get(n, False) != v:
            s.out[n], s.when[n] = v, s.bus.now

    def on(s, n, after=0.0):
        """The output is on for so long, and what hangs on it works."""
        return s.power() and s.out.get(n, False) and n not in s.dead and s.bus.now - s.when.get(n, -9) >= after

    def step(s, dt):
        if not s.shut:
            s.ok = False
        for n, q in s.q['signals'].items():
            if q['kind'] in ('dial', 'spindle'):
                want = (
                    s.set.get(n, 0.0)
                    if s.power() and n not in s.dead and ('enable' not in q or s.on(q['enable']))
                    else 0.0
                )
                rest = (
                    q['line'][0][0] if 'line' in q and want else 0.0
                )  # what a brake drags without current stays as it is
                want = rest + (want - rest) * s.slip.get(n, 1.0)
                if 'line' in q:  # its resistor lets no more current through
                    want = min(want, pull.highest())
                up = q['full'] * (
                    1.0 if n == 'Laser source power' else dt / 0.1 if 'line' in q else dt / 4
                )  # light needs no time, a powder brake a tenth of a second
                if n.endswith(' place out') and (n not in s.set or not s.power()):
                    continue  # without an order, and without power, its screw holds it where it is
                s.rpm[n] += max(-up, min(up, want - s.rpm[n]))
        if s.name == 'Gauge' and s.plant:
            s._probe()
        if s.name == 'Gauge':
            s.bar = min(
                s.bar + (max(0.0, 3.33 - 1.42 * s.bar) / 114 * dt if s.on('Air pump run') else 0.0), 2.3
            )  # litres a minute of our own pump at that pressure, into 1.9 litres
            s.bar = max(0.0, s.bar - 0.05 * dt * (s.on('Puff valve') + s.on('Cutter air valve')) - s.leak * dt)
        if s.name == 'Motors':
            s.bar += (
                (0.08 * dt if s.rpm['Air pump motor'] > 900 else 0.0)
                - s.leak * dt
                - (0.03 * dt if s.on('Air dryer and valves cutting air') else 0.0)
            )
            s.bar = max(0.0, s.bar)
            s._sheet(dt)
            s._cools(dt)
            s._wire_end()
            s._pressed()
            for n, T in s.hot.items():
                P = 400.0 if (s.on(f'{n} relay') or f'{n} relay' in s.stuck) and s.power() else 0.0
                s.hot[n] += dt * (P - 1.1 * (T - ROOM)) / (700.0 * s.slow)
        if s.name in ('Mill', 'LongMill'):
            s._tool()
        if s.name == 'LongMill':
            s._table()
        if s.name == 'Lift' and 'Axis' not in s.bus.w:
            s._axis_cell(dt)
        if s.name == 'Axis':
            s.own.step(dt)
        if s.name == 'Lathe':
            s._bar(dt)

    def _wire_end(s):
        """The leaf pulls the wire back out of the needle as soon as nothing holds its end: not the cutter, and not yet the first tooth."""
        m = s.plant.m.get('Motors wind') if s.plant else None
        L = m.cfg['moves'].get(m.job) or () if m else ()
        w = L[m.k]['what'].split(': ')[-1] if m and m.k < len(L) else ''
        shut = s.rpm['Cutter drive place out'] > 20
        if w == 'to the next tooth' and s.wire_end == 'cutter':
            s.wire_end = 'tooth'
        elif shut and (s.wire_end == 'laid' or s.wire_end == 'tooth' and w in ('down to the blade', 'needle up')):
            s.wire_end = 'cutter'
        elif not shut and s.wire_end == 'cutter':
            s.wire_end = ''

    def _sheet(s, dt):
        """A sheet comes free only when beam and air went along its whole outline, and moves only with the magnet."""
        m = s.plant.m.get('Motors cut') if s.plant else None
        if m is None:
            return
        L = m.cfg['moves'].get(m.job) or ()
        w = L[m.k]['what'].split(': ')[-1] if m.k < len(L) else ''
        if w == 'head over the strip':
            s.cut = [0.0, 0.0]
        elif w == 'cuts' and m.moving:
            s.cut[0] += dt
            s.cut[1] += dt * (s.on('Laser source beam') and s.rpm['Laser source power'] > 3 and s.on('Air dryer and valves cutting air'))  # fmt: skip
        elif w == 'magnet up' and m.moving and s.last('cut/Stacker lift')[0] == 'magnet down':
            s.sheet = s.sheet or s.on('Stacker magnet', 0.2) and s.cut[1] > 0.9 * s.cut[0] > 0 and 'sheet' not in s.gone
        elif w == 'stacker over the strip':
            s.sheet = False
        elif w == 'magnet up' and s.sheet and s.last('cut/Stacker lift')[0].startswith('sheet down on the'):
            to = s.laid if s.last('cut/Stacker lift')[0].endswith('stators') else s.cups
            to.setdefault(m.spec.get('nr'), {})[m.k] = s.coil

    def _cools(s, dt):
        """The hand brings a stator from the oven to the block, and there it gets cold in the time of design/Motors/src/cooling.py. The wheel spoils a warm one, and a hot one burns a person."""
        P = s.q['values']
        for u in ('hand', 'grind') if s.plant and 'Motors grind' in s.plant.m else ():
            m = s.plant.m[f'Motors {u}']
            L = m.cfg['moves'].get(m.job) or ()
            if m.k >= len(L):
                continue
            w = L[m.k]['what']
            if u == 'hand' and w == 'strip: grip':
                s.carried = s.hot['Oven heater']
            elif u == 'hand' and w == 'cool: open' and s.carried is not None:
                if s.slab is not None:
                    s.harm = s.harm or 'the hand puts a stator down on another one'
                s.slab, s.carried, s.need = s.carried, None, (s.q['hots'][m.spec['list']], s.q['cools'][m.spec['list']])
            elif u == 'hand' and w == 'cool: grip' and s.slab is not None:
                s.carried, s.slab = s.slab, None
            elif u == 'hand' and w == 'grind: open' and s.carried is not None:
                s.stator, s.carried = s.carried, None
            elif u == 'grind' and s.stator is not None:
                if (
                    m.moving
                    and s.rpm['Spindle motor speed'] > 1000
                    and s.stator > P['grind_C'] + 1.0
                    and w.endswith('along the bore')
                ):
                    s.harm = s.harm or f'the wheel grinds a stator of {s.stator:.0f} °C: its bore will be too tight'
        if s.slab is not None:
            over = lambda k: P[k] - P['cell_C']
            fast = math.log(over('bond_C') / over('touch_C')) / s.need[0] if s.slab > P['touch_C'] else math.log(over('touch_C') / over('grind_C')) / (s.need[1] - s.need[0])  # fmt: skip
            s.slab += (P['cell_C'] - s.slab) * min(1.0, dt / (s.short * s.lag) * fast)
            if not s.shut and s.slab > P['touch_C'] + 2.0:
                s.harm = s.harm or f'a person reaches into the cell beside a stator of {s.slab:.0f} °C'

    def _bar(s, dt):
        """A turned part: chips only with coolant and a bar that turns. The place of the slide in a last cut decides what the part has in the end."""
        m = s.plant.m.get('Lathe') if s.plant else None
        C, was = s.z('Lathe/C'), s.was
        s.was = C
        w = getattr(m, 'run', None)
        L = m.cfg['moves'].get(m.job) or () if m else ()
        if w is None or m.state != 'RUN' or not m.moving or m.k >= len(L) or 'spin' not in L[m.k].get('way', ()):
            return
        way, t = L[m.k]['way'], w.now
        i = max(bisect.bisect_right(w.t, t) - 1, 0)
        if i < len(w.leg) and w.leg[i][1] < 0.9 * turn.RAPID and w.rate == 1.0 and max(1.0, w.UP) < t < w.seconds - 1.0:
            s.dry_s = 0.0 if s.shown('Tool coolant flow') else s.dry_s + dt
            if s.dry_s > 0.3:
                s.harm = s.harm or f"{L[m.k]['what']}: cuts without coolant"
            s.slow_s = s.slow_s + dt if abs(C - was) < 0.8 * w.fast * dt else 0.0
            if s.slow_s > 0.3:  # the drive itself says so sooner, by its lag
                s.harm = s.harm or f"{L[m.k]['what']}: cuts and the bar does not turn"
        if 'zero' in way:
            P = way['points']
            (z0, x), (z1, _) = max(((a, b) for a, b in zip(P[3:-3], P[4:-3]) if abs(a[1] - b[1]) < 1e-6), key=lambda q: abs(q[1][0] - q[0][0]))  # fmt: skip
            by = s.z('Lathe/X') - x
            if abs(s.z('Lathe/Z') - (z0 + z1) / 2) < abs(z1 - z0) / 3 and abs(by) < 0.25:
                s.cuts[m.job, m.k] = s.err, by

    def typed(s, m):
        """What an honest person reads from the micrometer."""
        r, dice = m.number, s.bus.rng
        if r['do'] == 'coil':
            return round(s.coil + dice.uniform(-0.002, 0.002), 3)
        if not r['judge']:
            s.err = dice.uniform(-0.05, 0.05)
            return round(r['value'] + 2 * s.err + dice.uniform(-0.002, 0.002), 3)
        cuts = [v for (job, _), v in sorted(s.cuts.items(), key=lambda q: q[0][1]) if job == m.job]
        err, by = cuts[r['cut']] if r['cut'] >= 0 else (0.0, 0.0)
        return round(r['value'] + 2 * (err - by) + dice.uniform(-0.002, 0.002), 3)

    # the probe of the gauge cell
    def true(s, n):
        """Where the slide is. Its screw is not perfect, so that differs from what the motor knows."""
        z = s.z(n)
        return z + 0.012 * math.sin(z / 37.0) + s.slid[n]

    def push(s):
        """(mm, axis along which) the ball is pushed now."""
        m = s.m('Gauge/X')
        L = m.cfg['moves'].get(m.job) or ()
        i = m.k
        if not L or m.job == R.BY_HAND:
            return 0.0, 'X'
        if s.faces[0] != (id(L), i):
            F = []
            for j in (i, i - 1):
                w = L[j]['what'] if 0 <= j < len(L) else ''
                a, b = (m.planned(m.job, j), m.planned(m.job, j + 1)) if w.startswith('probe: ') else ({}, {})
                if w.startswith('probe: touches'):
                    n = max(L[j]['to'], key=lambda n: abs(b[n] - a[n]))
                    way = 1 if b[n] > a[n] else -1
                    d = (way, 0) if n[-1] == 'X' else (0, -way)
                    h = s.from_hand('ball', b)
                    if n == 'Gauge/Z':
                        F.append((n, b[n] - s.below(m, j, h, b, w.endswith('floor')), way, None))
                        continue
                    e = s.behind(j, 'ball', b, d, w.endswith(('hole', 'ring')))
                    if w.endswith('ring'):
                        r = min(s.q['stand']['rings'], key=lambda q: math.dist(q[:2], h))[2]
                        e += (MASTERS['rings'][f'{r:g}'] - r) / 2
                    if w.endswith(('hole', 'ring')):  # it is round: beside its middle the ball meets the wall sooner
                        k = next(k for k in range(j, len(L)) if L[k]['what'] == 'probe: to the middle')
                        a, o = abs(b[n] - m.planned(m.job, k + 1)[n]), 'Y' if n[-1] == 'X' else 'X'
                        aside = s.star[o] + s.behind(j, 'ball', b, (1, 0) if o == 'X' else (0, -1), True)
                        e -= a - math.sqrt(a * a - aside * aside)
                    F.append((n, b[n] + way * e, way, w.endswith('ring')))
                elif w == 'probe: down':
                    F.append(('Gauge/Z', b['Gauge/Z'], -1, False))
            s.faces = (id(L), i), F
        out = 0.0, 'X'
        for n, z, way, ring in s.faces[1]:
            if ring is None:  # the lower side or a floor comes down on it
                v = z - s.z(n)
            elif n == 'Gauge/Z':
                v = 0.0 if s.hang is None else s.hang - abs(s.z(n) - z)
            else:
                v = way * (s.true(n) - z) - (s.star[n[-1]] * way + s.size)
            out = max(out, (v, n[-1]))
        return out

    def below(s, m, j, h, at, floor):
        """mm that the arm goes farther down than drawn until the ball meets this place: how the part hangs, how high its lower side or its floor lies there, and how high the arm runs."""
        y = s.up(h[1]) + s.arm * (math.sin(at['Gauge/Y'] / s.wave) + 0.7 * math.cos(at['Gauge/X'] / s.wave / 1.25))
        if m.spec['list'] in s.q['stand']['masters']:  # both are flat, and only the plate has a floor
            return y + (MASTERS['step'] - s.q['stand']['step']) * floor
        turned = any(q['what'] == 'turner: jaws close' for q in m.cfg['moves'][m.job][:j])
        return y + s.hollow[turned] * (1 - min(abs(h[1]) / 40.0, 1.0)) + s.deeper * floor

    def up(s, u):
        """mm that the lower side of the real part lies higher than drawn, so far along the hand."""
        return s.lies['low'] + s.lies['tilt'] * u

    def ringless(s, m, k):
        """mm that the list wants between the ring and the part at the step of now. Read from the list and not from what the program has made of it."""
        L = m.cfg['moves'].get(m.job) or ()
        if s.over[0] != id(L):
            by, out = 0.0, {}
            for r in s.q['lists'][m.spec['list']]:
                by = ((r[9] if len(r) > 9 else {}).get('raised', 0.0) if r[1] != 'cutter' or not r[2].startswith('along') else by)  # fmt: skip
                out[r[0]] = by
            s.over = id(L), out
        return s.over[1].get(L[k].get('step'), 0.0)

    def from_hand(s, tool, at):
        """Place of a tool of the bench in the hand (across, along), and the angle of the hand."""
        P, c = s.q['stand'], math.radians(at['Gauge/C'])
        x, y = P[tool][0] - P['hand'][0] - at['Gauge/X'], P[tool][1] - P['hand'][1] + at['Gauge/Y']
        return x * math.cos(c) + y * math.sin(c), y * math.cos(c) - x * math.sin(c)

    def moved(s, j, v, u, hole):
        """How far this point of the part lies beside its drawn place at step j. The jaws keep the middle, the pads put the end to where they stand."""
        m, L = s.m('Gauge/X'), s.lies
        if m.spec['list'] in s.q['stand']['masters']:
            return s.plate
        again = [q['what'] for q in m.cfg['moves'][m.job][:j]]
        dv, du = L['across'], L['long'] / 2 + L['pad'] if 'turner: jaws close' in again else L['along']
        grow = (0.0, L['hole']) if hole else (L['wide'] / 2 * math.copysign(1, v), L['long'] / 2 * math.copysign(1, u))
        return dv - L['askew'] * u + grow[0], du + L['askew'] * v + grow[1]

    def behind(s, j, tool, at, d, hole):
        """How much later the face that looks along d in the room comes to the ball."""
        c = math.radians(at['Gauge/C'])
        x, y = s.moved(j, *s.from_hand(tool, at), hole)
        return -(x * (d[0] * math.cos(c) + d[1] * math.sin(c)) + y * (d[1] * math.cos(c) - d[0] * math.sin(c)))

    def _cone(s, m, L):
        """How far the cone runs beside its place at the edge of the real part."""
        w = L[m.k]['what'] if m.moving and m.k < len(L) else L[m.k - 1]['what'] if m.k else ''
        if m.state != 'RUN' or not w.startswith(('cutter: along', 'cutter: into the hole')):
            return
        a = m.planned(m.job, m.k)
        real = {n: s.true(n) - s.cone[n[-1]] for n in ('Gauge/X', 'Gauge/Y')} | {'Gauge/C': s.z('Gauge/C')}
        (v, u), (v0, u0) = s.from_hand('cone', real), s.from_hand('cone', a)
        if w.endswith('hole'):
            if m.moving:
                return  # it still comes down
            x, y = s.moved(m.k, v0, u0, True)
            off = math.hypot(v - v0 - x, u - u0 - y)
        elif m.moving:
            v1, u1 = s.from_hand('cone', m.planned(m.job, m.k + 1))
            if 'cuts' in L[m.k]:  # one way of many pieces: the one on which it is just now
                if not m.run:
                    return
                P, i = L[m.k]['way'], min(bisect.bisect(m.run.t, m.run.now), len(m.run.t) - 1)
                a = [a | dict(zip(P['names'], p)) for p in P['points'][i - 1 : i + 1]]
                (v0, u0), (v1, u1), a = s.from_hand('cone', a[0]), s.from_hand('cone', a[1]), a[0]
            # the rim of a hole lies where the hole is, and does not go out with the sides of a part that is too wide
            inside = any(q['hole'] and math.dist((v0, u0), q['hole']) < math.dist(q['h'], q['hole']) for q in m.faces)
            x, y = s.moved(m.k, v, u, inside)
            n = u1 - u0, v0 - v1  # square to the way, away from the part
            if math.hypot(*n) < 1e-6:
                return  # a row that goes nowhere
            k = math.copysign(1 / math.hypot(*n), n[0] * (v0 + v1) + n[1] * (u0 + u1))
            off = k * ((v - v0 - x) * n[0] + (u - u0 - y) * n[1])
            s.sides[m.k] = tuple(round(k * q, 3) + 0.0 for q in n), a['Gauge/C']
        else:
            return
        k = m.k if m.moving else m.k - 1
        less = s.z('Gauge/Z') - a['Gauge/Z'] + s.up(u) - s.high
        less = less if s.ringless(m, k) else max(less, 0.0)  # the ring goes along with the part, as far as its stop
        lo, hi = s.deep.get(k, (less, less))
        s.deep[k] = min(lo, less), max(hi, less)
        if abs(less) > 0.15:
            s.harm = s.harm or f'the chamfer is spoiled: the cone cuts {-less:+.2f} mm too deep'
        lo, hi = s.offs.get(k, (off, off))
        s.offs[k] = min(lo, off), max(hi, off)
        if abs(off) > 0.15:  # of 0.3 mm
            s.harm = s.harm or f'the chamfer is spoiled: the cone runs {off:+.2f} mm beside its place at the edge'

    def _probe(s):
        v, n = s.push()
        v = max(v, 0.0)
        s.pushed = max(s.pushed, v)
        if abs(v - s.felt[-1][1]) > 1e-5:
            s.felt.append((s.bus.now, v))
            s.calm = s.bus.now
        if v > (0.953 if n == 'Z' else 1.25):  # electronics/C1/gauge: there its steel gives way
            s.harm = s.harm or f'the star of the probe is broken: pushed {v:.2f} mm along {n}'
        m = s.m('Gauge/X')
        L = m.cfg['moves'].get(m.job) or ()
        if L and m.job != R.BY_HAND:
            s._cone(m, L)
        if abs(s.wrist) > 2 and m.moving and m.k < len(L) and L[m.k]['what'] == 'load: down':
            s.harm = s.harm or 'the jaws hit the part, because the wrist stands askew'

    def ball(s, late):
        """What the board shows: a little late, and just after a step its mean still holds the step."""
        if s.frozen is not None:
            return s.frozen[1]
        t = s.bus.now - late
        v, old, since = next(((v, s.felt[i - 1][1] if i else v, t0) for i, (t0, v) in reversed([*enumerate(s.felt)]) if t0 <= t), (0.0, 0.0, 0.0))  # fmt: skip
        m = s.m('Gauge/X')
        alu = (m.spec or {}).get('par', {}).get('metal') != 'steel' and not any(ring for *_, ring in s.faces[1])
        dent = 0.00045 if any(n == 'Gauge/Z' for n, *_ in s.faces[1]) else 0.0000493
        v -= dent if alu and v > dent else 0.0
        return max(v + max(-0.0035, min(0.0035, old - v)) * math.exp(-(t - since) / 0.055), 0.0)

    def freeze(s):
        s.frozen = s.bus.now, s.ball(DELAY)

    def _tool(s):
        """The clip gives its tool to the spindle when the drawbar comes up there, and takes it back when it goes down."""
        X, Z, D = (s.z(f'{s.name}/{n}') for n in ('X', 'Z', 'Disc'))
        place = round((30.481 - D) / 22.5) % 16
        at = -342.071 if s.name == 'Mill' else -384.071
        free = s.on('Air valves drawbar', 0.2) and s.air() > 5.5
        if abs(X - at) < 1 and abs(Z - 40) < 1:
            if not free and s.tool is None and s.filled.get(place, 'tool' not in s.gone):
                s.tool, s.filled[place] = place, False
            elif free and s.tool is not None:
                s.tool, s.filled[place] = None, True
        if s.name == 'LongMill':
            s._rack(X, Z, free)
            return
        a, L = s.z('Mill/Arm'), abs(math.remainder(s.z('Mill/Lift'), 130))
        if a > 179:
            s.hangs = L < 4 and 'pallet' not in s.gone
            s.table = False
        elif a < 1 and s.hangs:
            s.table, s.hangs = True, False
        if s.table and a > 1:
            s.table, s.hangs = False, True

    def feels(s):
        """The ball of the probe: at the setter, at a face of a blank, or at anything else that stands in its way. The blanks lie a little beside their places, as a person lays them in."""
        n = f'{s.name}/Z'
        if s.stands() != jobs.disc.PROBE or 'battery' in s.gone:
            return False
        v, what = s.q['values'], s.last(n)[0]
        z = s.z(n) - v['setter_Z'][jobs.disc.PROBE] - s.longer.get(jobs.disc.PROBE, by_hand(jobs.disc.PROBE)) + s.give
        if what.startswith('touches it with'):
            return z < 0
        m = s.m(n)
        L = m.cfg['moves'].get(m.job) or ()
        if m.k >= len(L) or not L[min(m.k, len(L) - 1)]['what'].startswith('probe') and not what.startswith('touches '):
            return False
        r = next(
            (
                r
                for k in range(m.k, len(L) + 1)
                for r in m.cfg['recipe'][m.job].get(str(k), ())
                if r['do'] == 'meet' and 'pallet' in r
            ),
            None,
        )
        par = m.spec['par']
        one = next((p for p in par.get('pallets') or [dict(par, name=par.get('load', m.spec['list']))] if r and p['name'] == r['pallet']), None)  # fmt: skip
        if one is None or 'programs' not in one:  # a pallet without programs is bare
            return False
        long = s.name == 'LongMill'  # there the blanks lie along the bed, and Y counts to the back
        u, w, h = s.z(f'{s.name}/X') - v['corner_x'], v.get('y_way', -1) * (s.z(f'{s.name}/Y') - v['corner_y']), z - v['deck']  # fmt: skip
        if (key := str(one)) not in s.table_:
            stood, _, L = jobs.around(s.q, one, s.name)
            s.table_ = {key: ([q[5] for q in stood], {(i, k): e for i, k, e in L})}
        boxes, faces = s.table_[key]
        ball = v['probe']['ball']
        for i, (_, x0, y0, x1, y1, top) in enumerate(boxes):
            if (one['name'], i) in s.empty:
                continue
            du, dw, dh, longer = s.beside.get((one['name'], i)) or aside(one['name'], i)
            more = longer, 0.0
            if long:  # it is laid in along Y, and lies as high as the strips below it
                du, dw, more = dw, du, more[::-1]
                dh += (s.raised or 0.0) - par.get('up', 0.0)
            at = lambda side, k, other: faces[i, side][1][k] if (i, side) in faces else other  # noqa: B023, E731
            # its faces may lie further in than its block
            in_u = at('left', 0, x0 - ball) + du <= u <= at('right', 0, x1 + ball) + du + more[0]
            in_w = at('front', 1, y0 - ball) + dw <= w <= at('behind', 1, y1 + ball) + dw + more[1]
            a = faces[i, 'top'][1]
            if math.dist((u, w), a[:2]) < 2:  # and its top may be a step
                top = a[2]
            if in_u and in_w and h <= top + dh:
                return True
        return any(
            x0 - ball < u < x1 + ball and y0 - ball < w < y1 + ball and h < top
            for _, x0, y0, x1, y1, top in one.get('bars', ())
        )

    def _rack(s, X, Z, free):
        """A fork gives its angle head to the spindle, and takes it back."""
        for k, (take, _, _) in enumerate(jobs.longbed.racks(s.q).values(), 1):
            at = {n[-1]: z for r in take if r[2] in ('over the head', 'down over the head') for n, z in r[3].items()}
            if abs(X - at['X']) < 1 and abs(Z - at['Z']) < 1 and abs(s.z('LongMill/Y') - at['Y']) < 1:
                if not free and s.tool is None and s.rack.get(k):
                    s.tool, s.rack[k] = ('head', s.rack[k]), ''
                elif free and isinstance(s.tool, tuple):
                    s.harm = s.harm or ('two angle heads meet in one fork' if s.rack.get(k) else '')
                    s.tool, s.rack[k] = None, s.tool[1]

    def stands(s):
        """The cutter that is really in the spindle."""
        if isinstance(s.tool, tuple):
            return s.tool[1]
        d = s.disc or s.m(f'{s.name}/Z').disc
        return d[s.tool] if d and s.tool is not None else ''

    def setter(s):
        """No holder is as long as the table says: a person sets it by hand, on half a millimetre."""
        n, c = f'{s.name}/Z', s.stands()
        at = s.q['values']['setter_Z'].get(jobs.disc.kind(c) if c else '')
        if not s.last(n)[0].startswith('touches it') or 'broken' in s.gone or at is None:
            return False
        return s.z(n) < at + s.longer.get(c, by_hand(c))

    # --- contact with parts ---
    def last(s, n):
        """The last move of the unit of this axis that went to its end, and where the drawing has the axis now."""
        m = s.m(n)
        L = m.cfg['moves'].get(m.job) or ()
        if not m.job or not L or not m.k:
            return '', 0.0, 1
        q = L[min(m.k, len(L)) - 1]
        z = m.planned(m.job, m.k).get(n, 0.0)
        z0 = m.planned(m.job, m.k - 1).get(n, 0.0) if m.k else 0.0
        return q['what'].split(': ')[-1], z, 1 if z >= z0 else -1

    def beyond(s, n, pat, e):
        """How far this axis stands behind the face of the part, mm."""
        w, z, way = s.last(n)
        if not w.startswith(pat):
            return 0.0
        return max(0.0, way * (s.z(n) - z) - e)

    def stop(s, n):
        """A weak actuator stops at the part: (place, side)."""
        a = s.axis[n]
        if a['kind'] != 'small' or s.unit[n] not in s.plant.m:
            return None
        w, z, way = s.last(n)
        if n == 'cut/Stacker lift' and w.startswith('sheet down') and s.sheet:
            return z + 0.05, 1
        if n == 'hand/Runner finger 1' and s.held():
            return s.held()
        if n == 'test/Test contacts' and w == 'contacts' and 'part' not in s.gone:
            return z + 0.05, 1
        return None

    def springs(s, k):
        """(how far the springs under this work have given way in mm, force in N). They stand under load, so nothing gives way before that load, only the press bends a little."""
        q = SPRING[k]
        m = s.m(q['axis'])
        L = m.cfg['moves'].get(m.job) or ()
        what, stacks = BLOCK[k] if L and m.spec['list'] == 'force block' else (q['what'], 0)
        first = (
            m.spec.get('rows', (0,))[0] if L else 0
        )  # the plate goes down twice, and the cups of a rotor are not as high as the stator
        z = next((x[3][q['axis']] for x in s.q['lists'][m.spec['list']][first:] if x[2] == what), None) if L else None  # fmt: skip
        load = q['load'] * s.soft.get(k, 1.0)
        rest = 0.0 if load else 0.3  # a stack of springs without load stands lower
        if z is not None and 'beside' in q:
            # pin, glue and driver hang on one head, and only the pin has springs. The glue ends 5 mm higher
            rows = s.q['lists'][m.spec['list']]
            i = next(i for i, x in enumerate(rows) if x[2] == what)
            over = next(x[3][q['beside']] for x in reversed(rows[:i]) if q['beside'] in x[3])
            if abs(s.z(q['beside']) - over) > 1.0:
                return rest, 0.0
        if z is None or 'stack' in s.gone:
            return rest, 0.0
        if stacks:
            return s.block(q, s.z(q['axis']) - z, load, rest, stacks)
        par, new = m.spec['par'], s.q['values']['sheet']
        stator = par.get('piece', 'stator stack') == 'stator stack'
        high = sum(t + new / jobs.FILL - new for t in (s.laid if stator else s.cups).get(m.spec.get('nr'), {}).values())
        if not stator and par.get('cups', 1) > 1:  # the foils between them
            high += par['rotor_high'] - par['cups'] * par['cup_high']
        x = max(0.0, s.z(q['axis']) - z + high - par['high'] + s.thick)
        p = min(max((q['bends'] * x - load) / (q['bends'] + q['rate']), rest), q['stop'])
        return p, max(q['bends'] * (x - p), 0.0)

    def block(s, q, x, load, rest, stacks):
        """The same with the force block under them: press, springs and block give way one behind the other under one force."""
        if x <= 0 or 'stack' in s.gone:
            return rest, 0.0
        low, high = 0.0, 3.0  # mm that the block gives way
        for _ in range(30):
            b = (low + high) / 2
            F = disc(b) * stacks * s.soft.get('block', 1.0)
            p = min(max((F - load) / q['rate'], rest if F else 0.0), q['stop'])
            low, high = (b, high) if b + p + F / q['bends'] < x else (low, b)
        return p, F

    def _pressed(s):
        """A stack or a joint that never felt its force, or too much of it, is scrap."""
        for k, q in SPRING.items():
            m = s.m(q['axis']) if s.plant and s.unit.get(q['axis']) in s.plant.m else None
            L = m.cfg['moves'].get(m.job) or () if m else ()
            x = L[m.k] if m and m.k < len(L) else {}
            w = (
                x['what'] if x and q['axis'] in m.moving and m.moving[q['axis']] == x['to'].get(q['axis']) else ''
            )  # and not a step of the order that presses
            if w.endswith(q['up']) and s.most.get(k) is not None:
                F = s.most.pop(k)
                if not q['need'] <= F <= q['top']:
                    s.harm = s.harm or f'{k}: went up after {F:.0f} N'
            elif w.endswith(q['what']) or s.most.get(k) is not None:
                s.most[k] = max(s.most.get(k) or 0.0, s.springs(k)[1])

    def held(s):
        """The fingers stand at a piece: after a grip until they open."""
        m = s.m('hand/Runner finger 1')
        L = m.cfg['moves'].get(m.job) or ()
        n = 'hand/Runner finger 1'
        at, out = dict.fromkeys(m.goal, 0.0) | m.spec.get('at', {}) if m.spec else {}, None
        for q in L[: m.k]:
            if n in q['to']:
                way = 1 if q['to'][n] >= at.get(n, 0) else -1
                out = (q['to'][n] + way * 0.05, way) if q['what'].endswith('grip') and 'part' not in s.gone else None
            at |= q['to']
        s.grips = out if m.job else getattr(s, 'grips', None)
        return s.grips

    def blind(s, n):
        return f'{n} home' in s.dead

    # --- what the signals show ---
    def shown(s, n):
        if n in s.stuck:
            return s.bus.rng.random() < 0.5 if s.stuck[n] == 'pulses' else s.stuck[n]
        q = s.q['signals'][n]
        if n == 'Cell may run':
            return s.ok and s.shut and not s.open
        if n == 'Power is on':
            return s.power()
        if n in ('Cabinet thermometer', 'Cells cabinet thermometer'):
            return 31.0
        k = q['kind']
        if k == 'spindle':
            return s.rpm[n]
        if k == 'turns':
            return s._turns(n) and s.bus.rng.random() < 0.5
        return getattr(s, '_' + s.name)(n)

    def _turns(s, n):
        run = n.rsplit(' ', 1)[0] + ' run'
        if n == 'Wire sensor':
            return (
                'wire' not in s.gone
                and s.wire_end
                and any(
                    s.bus.d[d]['plan']
                    for a in ('wind/Wind Z', 'wind/Wind C', 'wind/Wind X')
                    for d in s.axis[a]['drives']
                )
            )
        dial = n.rsplit(' ', 1)[0] + ' speed'
        return s.rpm[dial] > 50 if dial in s.q['signals'] else s.on(run, 0.3)

    def _Gauge(s, n):
        if n == 'Suction switch':
            return s.on('Fan run', 1.0) and 'hose' not in s.gone
        if n == 'Air pressure':
            return s.bar > 1.5
        if n.startswith('Cassette code'):
            return s.tray == int(n[-1])
        if n == 'Probe body':
            return s.ball(DELAY) + s.bus.rng.uniform(0, 0.0001)
        if n == 'Wrist angle sensor':
            return wrist(s.z('Gauge/C') + s.wrist)
        if n.endswith(' scale'):
            return 41.7 + s.true(f'Gauge/{n[0]}')
        if n == 'Shake sensor':
            return 1.5 if s.bus.d[s.axis['Gauge/X']['drives'][0]]['plan'] else 0.05  # the arm shakes the shelf
        if n.endswith('thermometer'):
            return s.temp[n.split()[0]]
        if n == 'Grip motor current':
            m = s.m('Gauge/Grip')
            L = [(j, q['to']['Gauge/Grip']) for j, q in enumerate(m.cfg['moves'].get(m.job, ())) if CLOSES.search(q['what']) and 'Gauge/Grip' in q['to']]  # fmt: skip
            if 'part' in s.gone or not L:
                return 0.0
            # where the faces of the part are in this grip. Turned over it may be held at a narrower place
            G = next((z for j, z in reversed(L) if j <= m.k), L[0][1])
            return max(0.0, s.z('Gauge/Grip') - G - 0.3) * 80
        if n == 'Pad motor current':
            L = s.m('Gauge/Pad')
            G = max((q['to'].get('Gauge/Pad', 0) for q in L.cfg['moves'].get(L.job, ())), default=0)
            return 0.0 if 'part' in s.gone or not G else max(0.0, s.z('Gauge/Pad') - G - 0.5) * 35

    def _Axis(s, n):
        return s.own.shown(n)

    def _Lift(s, n):
        if n.endswith('gap switch'):
            return 'nut' not in s.gone
        return s.strips and 'crooked' not in s.gone

    def _axis_cell(s, dt):
        """The neighbour of the lift: when the lift offers it, it opens its shutter, takes the tray or brings one, and shuts it again. An open shutter cuts the power of the lift."""
        c = s.plant and next((m.cell for m in s.plant.m.values() if getattr(m, 'cell', None) and m.cell.name == 'Lift'), None)  # fmt: skip
        if c is None:
            return
        if s.pull is None:
            o = 'neighbour' not in s.gone and c.offers()
            if o and c.shutter(True):
                s.pull = [s.bus.now, o[1]]
            return
        t = s.bus.now - s.pull[0]
        s.open = 1.0 < t < 11.0 or 'shutter' in s.gone
        if 7.0 < t < 11.0 and 'pull' not in s.gone:
            s.strips = bool(s.pull[1])
        if t > 11.5 and not s.open:
            c.shutter(False)
            s.pull = None

    def _Lathe(s, n):
        if n == 'Turret pin sensor':
            return not s.on('Turret lock', 0.1) and abs(math.remainder(s.z('Lathe/Turret'), 60)) < 1.0
        if n in (
            'Coolant flow',
            'Coolant flow 2',
            'Tool coolant flow',
        ):  # three pumps, each with a flow switch of its own
            return (
                s.on('Coolant pump run' if n == 'Coolant flow' else n.replace('flow', 'pump'), 1.0)
                and not {'hose', 'coolant'} & s.gone
            )
        if n == 'Seal air switch':
            return s.on('Seal air', 0.1) and s.air() > 2.0
        if n == 'Coolant level':
            return 'coolant' not in s.gone
        if n.startswith('Tray code'):
            return s.tray == int(n[-1])
        if n == 'Tail motor current':
            m = s.m('Lathe/Tail')
            z = next((q['to']['Lathe/Tail'] for q in m.cfg['moves'].get(m.job, ()) if 'centre into' in q['what']), None)
            return (
                0.0 if 'part' in s.gone or z is None or not s._tail() else max(0.0, z - s.z('Lathe/Tail') - 0.1) * 200
            )
        if n == 'Work motor current':
            return 3.0 if any(s.bus.d[d]['plan'] for d in s.axis['Lathe/C']['drives']) else 0.2
        return 0.0

    def tested(s):
        """The motor under test and how fast the load turns it: (its numbers, turns a minute). None: nothing is coupled to the load."""
        m = s.m('test/Test load')
        t, z, n = s.spun
        now = s.bus.now, s.z('test/Test load')
        if now[0] - t > 0.03:
            n = abs(now[1] - z) / (now[0] - t) / 6 if now[0] - t < 0.5 else 0.0
            s.spun = (*now, n)
        if m.job is None or not m.spec or 'torque' in s.gone:
            return None, n
        s.motors = s.motors or torque.motors()
        return s.motors.get(torque.kind(m.spec['list'])), n

    def turned_by_load(s):
        """Volts behind both windings that the motor gives when it is turned. A pin or a wire that hangs loose: nothing."""
        q, n = s.tested()
        if q is None or s.loose or n < 20:
            return 0.0
        k = q['volt'], round(n / 10), s.strong
        if k not in s.volts:
            s.volts[k] = max(0.0, torque.shown(q, 10 * k[1], s.strong, 90)[0])
        return s.volts[k]

    def leaks(s):
        """Volts behind both windings: 48 V over 100 kohm, winding A, 47 kohm, winding B, 180 and 20 kohm, stack."""
        z = s.z('test/Test contacts')
        m = s.m('test/Test contacts')
        L = m.cfg['moves'].get(m.job) or ()
        there = next((q['to']['test/Test contacts'] for q in L if q['what'].endswith('contacts')), None)
        if not s.on('Leak test puts', 0.05) or there is None or z < there - 0.3 or s.loose:
            return 0.0
        G = 1 / s.leaky if s.leaky else 0.0  # a leak at winding B
        up, down = 1 / 147, 1 / 200
        return 48.0 * up / (up + down + G)

    def _tail(s):
        """The centre presses after it went into the work until it goes back."""
        m = s.m('Lathe/Tail')
        L = m.cfg['moves'][m.job]
        i = next(i for i, q in enumerate(L) if 'centre into' in q['what'])
        j = next((x for x, q in enumerate(L) if x > i and 'Lathe/Tail' in q['to']), len(L))
        return i < m.k <= j

    def _table(s):
        """The turntable answers to go: it moves, and says ready when it stands at its angle or turns evenly. Without the voltage behind the contactors it cuts its own motor. After that it goes back to where it was."""
        (now, since), go = s.turns, s.out.get('Turntable go', False) and 'Turntable go' not in s.dead
        long = s.bus.now - since
        new = now
        if not s.power() or 'table' in s.gone:
            new = 'lost'
        elif now == 'lost':
            new = 'there' if long > 2.0 else now
        elif go and now == 'there':
            new, s.turned = 'moves', s.turned + 1
        elif now == 'moves' and long > 4.0:
            new = 'done'
        elif now == 'done' and not go:
            new = 'there'
        if new != now or new == 'lost' and not s.power():
            s.turns = new, s.bus.now
        at = [round(s.z(f'LongMill/{n}'), 2) for n in 'XYZ']
        if new != 'moves':
            s.left = at
        elif max(abs(a - b) for a, b in zip(at, s.left)) > 0.02:
            s.harm = 'the cutter moves while the turntable turns the part'

    def _LongMill(s, n):
        if n == 'Turntable ready':
            return s.turns[0] in ('there', 'done')
        if n.startswith('Tray ') and ' code ' in n:
            return s.trays[int(n.split()[1]) - 1] == int(n[-1])
        return s._Mill(n)

    def _Mill(s, n):
        down = s.on('Air valves drawbar', 0.2) and s.air() > 5.5
        if n == 'Tool released':
            return down
        if n == 'Tool held':
            return not down and s.tool is not None
        if n == 'Tool setter':
            return s.setter()
        if n == 'Probe':
            return s.feels()
        if n == 'Air pressure':
            return s.air() > 6.0
        if n.startswith('Bin code'):
            return s.tray == int(n[-1])
        if n == 'Filter thermostat':
            return 'fire' not in s.gone
        if n == 'Filter thermometer':
            return 85.0 if 'fire' in s.gone else 27.0
        if n == 'Blow air switch':
            return (s.on('Air valves cone air', 0.1) or s.on('Air valves seal air', 0.1)) and s.air() > 2.0
        if n == 'Suction switch':
            return s.rpm['Suction motor'] > 5000 and 'hose' not in s.gone
        if n == 'Spindle water':
            return s.on('Water pump', 1.0) and 'water' not in s.gone
        if n == 'Pallet sensor':
            return 'pallet' not in s.gone and s.z('Mill/Arm') > 170
        if n == 'Pallet seated':
            return s.table and 'crooked' not in s.gone
        if n == 'Clamp motor current':
            return max(0.0, s.z('Mill/Clamp') - 2.7) * 9000 if s.table else 0.0
        return 0.0

    def _Motors(s, n):
        if n == 'Laser has mains':
            return s.power() and s.z('cut/Door') < 1.0 and 'leaf' not in s.gone
        if n == 'Laser source ready':
            return s.power() and 'laser' not in s.gone
        if n == 'Laser source fault':
            return 'laser' in s.gone
        if n == 'Laser head':
            return 0.98 if 'flat' not in s.gone else 2.4
        if n == 'Air pressure':
            return s.bar
        if n == 'Suction switch':
            return s.rpm['Filter fan speed'] > 1000 and 'hose' not in s.gone
        if n == 'Strip sensor':
            return 'strip' not in s.gone
        if n.endswith('thermostat'):
            return s.hot[n.split()[0] + ' heater'] < 250
        if n == 'Heaters are cut':
            return not s.power()
        if n.endswith(' spring switch'):
            k = n.split()[0]
            return s.springs(k)[0] >= SPRING[k]['switch']
        if n == 'Driver motor current':
            return s.beyond('join/Join driver', 'screws', 30) * 0.02 if 'screw' not in s.gone else 0.0
        if n == 'Cutter drive place':
            return s.rpm['Cutter drive place out']
        if n in ('Powder air switch', 'Glue air switch'):
            return s.on(f"Air dryer and valves {n.split()[0].lower()} air", 0.1) and s.bar > 2.0
        if n == 'Wire load cell':
            if 'wire' in s.gone or not s.wire_end:
                return 0.0
            return max(s.rpm['Wire brake'], pull.full()[1]) * (
                0.5 if 'arm' in s.gone else 1.0
            )  # while the needle stands the leaf holds the wire with the same pull
        if n == 'Leak test volts':
            return s.leaks() or s.turned_by_load()
        if n == 'Load cell':  # what the motor takes to turn. A good one needs half of what it may
            q, v = s.tested()
            return 0.0 if q is None or v < 20 else (torque.drag(q, v) / 2 + s.rubs) / torque.LEVER
        return 0.0


class Plant(R.Plant):
    """Units that stand ready without a job change nothing: here they are asked only now and then. That makes a long play three times as fast."""

    turn = 0

    def tick(s, dt=R.TICK):
        s.bus.step(dt)
        s.turn += 1
        for m in s.m.values():
            w = s.bus.w[m.cfg['cell']]
            seen = w.power(), w.shut, w.ok
            if (
                s.turn % 10
                and not m.job
                and m.state == 'READY'
                and not (m.stop or m.latch or m.hand)
                and getattr(m, 'saw', None) == seen
            ):
                m.t += dt
                continue
            m.saw = seen
            try:
                m.tick(True, dt)
            except Exception as e:
                m.broke(e)


class Person:
    """Does what the page asks for: opens the cell, does the work, shuts it, presses the buttons. In no hurry: a second for each thing."""

    def __init__(s, plant, bus):
        s.plant, s.bus = plant, bus
        s.t = {}
        s.said = []

    def tick(s, cell):
        w = s.bus.w[cell.name]
        t = s.bus.now
        if t < s.t.get(cell.name, 0):
            return
        s.t[cell.name] = t + 0.5
        v = cell.visit
        ask = any(m.at_wait for m in cell.m.values())
        if v and not v['opened']:
            s.said.append(v['say'])
            w.shut = False
            s.reads(w, v['say'])
            if cell.name == 'Lift' and ('tray' not in w.gone if 'Lay the tray' in v['say'] else 'take' not in w.gone):
                w.strips = 'Lay the tray' in v['say']
        elif v and not w.shut:
            w.shut = True
        elif v and not w.ok:
            w.ok = True
        elif v and not v['done']:
            cell.done()
        elif ask:
            s.said += [m.at_wait for m in cell.m.values() if m.at_wait]
            cell.done(next((w.typed(m) for m in cell.m.values() if m.number), None))

    def reads(s, w, text):
        """Does in the cell what the sentence says."""
        text, _, rack = text.partition('Then look at the rack')
        for k, head in re.findall(r'place (\d+): (\w+(?:\.\d)?) in place of', rack):
            if 'heads' not in w.gone:  # in a test somebody may forget it
                w.rack[int(k)] = head
        L = re.findall(r'place (\d+): (\w+(?:\.\d)?)( new)?', text) if 'cutters in the disc' in text else []
        if L:
            w.disc = w.disc or [''] * 16
        for k, c, new in L:
            w.disc[int(k) - 1] = c
            if new and c not in w.gone:  # in a test somebody may forget it
                w.fresh.append(c)
                w.longer[c] = by_hand(f'{c} {len(w.fresh)}')
        if L and 'mixed up' in w.gone:  # the first two of them in each other's place
            a, b = (int(k) - 1 for k, *_ in L[:2])
            w.disc[a], w.disc[b] = w.disc[b], w.disc[a]
        if m := re.search(r'screw the second strips of (\d+) mm', text):
            w.raised = int(m[1]) if 'strips' not in w.gone else w.raised
        elif 'take every second strip off' in text:
            w.raised = 0 if 'strips' not in w.gone else w.raised
        if m := re.search(r'of the dropped job out of: ([\w, ]+)', text):
            if re.search(r'\bcool\b', m[1]):
                w.slab = None
            if re.search(r'\bgrind\b', m[1]):
                w.stator = None
            w.carried = None if 'the hand' in m[1] else w.carried
        if 'its end into the open cutter' in text:
            w.gone.discard('wire')  # a new one
            w.wire_end = 'laid' if w.rpm['Cutter drive place out'] < 2 else ''
        for i, metal in enumerate(('aluminium', 'steel'), 1):
            if f'the chip bin for {metal} in' in text:
                w.trays = [t if f'tray {k}' in w.gone else i for k, t in enumerate(w.trays, 1)]
                w.tray = w.tray if 'bin' in w.gone else i


def by_hand(c):
    """mm by which a person sets this holder too long or too short, half a millimetre at most. The probe is set again until it is within 0.3 mm."""
    return (zlib.crc32(c.encode()) % 100 / 100 - 0.5) * (0.5 if c == jobs.disc.PROBE else 1.0)


def aside(pallet, i):
    """How a person has laid in this blank: mm along (to the right, or to the back in the long mill), away from its bar or stop, too high as its plate is, too long as it was sawn."""
    c = zlib.crc32(f'{pallet} {i}'.encode())
    return c % 100 / 100 - 0.5, c // 100 % 100 / 400, c // 10000 % 100 / 250 - 0.2, c // 1000000 % 100 / 200


def world(names, short=0.02, journal=None, folder=None, dt=0.02, seed=1, cells_=None):
    """Plant, bus, cells and person, ready to be switched on."""
    cfg = cells.config(names, short, folder)
    bus = CellBus(cfg, seed, dt)
    plant = Plant(cfg, bus, journal)
    join(plant, bus)
    out = {c: cells.Cell(c, plant) for c in names}
    beside(bus, out)
    return plant, bus, out, Person(plant, bus)


def beside(bus, out):
    """The axis cell needs its lift. Alone it gets one that is always ready."""
    trays.meet(out)
    if 'Axis' in out and 'Lift' not in out:
        out['Axis'].lift = bus.w['Axis'].own.lift


def join(plant, bus):
    for w in bus.w.values():
        w.plant = plant
    for c in {'Mill', 'Lathe', 'LongMill'} & bus.w.keys() if 'Motors' in bus.w else ():
        bus.w[c].air = lambda: bus.w['Motors'].bar


def up(plant, bus, dt=0.02, sec=60.0, only=None):
    """A person switches the cells on: Reset at the cell, Reset and Start on the page."""
    for w in bus.w.values():
        w.shut, w.ok = True, True
    M = [m for m in plant.m.values() if only is None or m.name in only]
    t = 0.0
    while t < sec and any(m.state != 'READY' for m in M):
        for m in M:
            if m.state in ('SAFE_OFF', 'FAULT', 'NEED_PERSON'):
                m.reset = m.reset or m.wish <= 0
            elif m.state == 'STANDBY':
                m.start = True
        plant.tick(dt)
        t += dt
    return all(m.state == 'READY' for m in M)


def demo(cell):
    """Jobs to look at: what was played on the computer, small enough to wait for."""
    q = cells.load(cell)
    if cell == 'Mill':
        L = [dict(name=f'pallet {i + 1}', dry=True, cutters=c) for i, c in enumerate((['E10', 'D8'], ['T4'], ['P']))]
        return [('three pallets without material', dict(list='mill', pieces=3, par=dict(metal='alu', rpm=6000, pallets=L)))]  # fmt: skip
    if cell == 'LongMill':  # each height of blanks once, with one load of steel behind those of aluminium
        out = []
        for name, metal, cut in (('bed at 130 mm', 'alu', ['E10', 'T4']), ('bed at 60 mm', 'steel', ['D8', 'T4', 'E10'])):  # fmt: skip
            out.append((f'{name}, {metal}, without material', dict(list=name, par=dict(metal=metal, dry=True, rpm=6000, cutters=cut, programs=[]))))  # fmt: skip
        return out
    if cell == 'Motors':
        w = next(w for w in q['work'] if w[1] == 'M42B')
        return [
            (
                w[0],
                dict(
                    list='M42B',
                    par=w[2]
                    | dict(
                        sheets=2,
                        high=0.73,
                        turns=1,
                        grind_bore=8,
                        grind_rotor=8,
                        cups=2,
                        foils=1,
                        cup_high=0.365,
                        rotor_high=0.83,
                    ),
                ),
            )
        ]
    if cell == 'Lift':
        return [(w[0], dict(list=w[1], par=w[2])) for w in q['work']]
    if cell == 'Axis':  # one of each kind of tray
        out, seen = [], set()
        for w in q['work']:
            kind = w[1].split(' ', 1)[0]
            if kind not in seen:
                seen.add(kind)
                out.append((w[0], dict(list=w[1], par=w[2])))
        return out
    out = [(l, dict(list=l, par=dict(metal='alu' if cell == 'Gauge' or l.startswith('short part') else 'steel'))) for l in q['played'][:3]]  # fmt: skip
    turned = [(w[0], dict(list=w[1], par=w[2])) for w in q['work'] if w[1] in q.get('turned', ())]
    return out + turned[:2]


def main():
    import time, panel, screen, shop

    names = [c for c in cells.CELLS if c in sys.argv]
    if not names:
        print(__doc__)
        return 1
    speed = float(sys.argv[sys.argv.index('--speed') + 1]) if '--speed' in sys.argv else 10.0
    once, dt = '--once' in sys.argv, 0.05
    P, B, K, man = world(names)
    S = {c: shop.shop(K[c]) for c in names}
    shop.pair(S)
    for c in names:
        for name, spec in (
            demo(c) if not (c == 'Lift' and 'Axis' in names) else ()
        ):  # the axis cell orders its trays itself
            S[c].add(name, spec)
        B.w[c].tray = 2 if S[c].L and S[c].L[0]['spec']['par'].get('metal') == ('alu' if c == 'Lathe' else 'steel') else 1  # fmt: skip
    old, page = {}, None
    if once:
        up(P, B, dt)
        for s in S.values():
            s.going = True
            s.care.rest()  # nobody is there to answer what no sensor shows
    else:
        page = screen.Screen(P, cells={c: panel.Panel(K[c], S[c]) for c in names})
        print(f'simulated hardware. Page only on this computer: http://127.0.0.1:{page.serve(8080)}')
        for c in names:
            B.w[c].ok = True  # the blue button at the cell
    n = time.monotonic()
    while not once or any(s.run() or s.next() for s in S.values()):
        P.tick(dt)
        for c in names:
            S[c].tick(dt)
            man.tick(K[c])
            r = next((r for r in S[c].L if r['state'] == 'waits'), None)
            if r and not S[c].run():  # the person also changes the tray when the next job has another metal
                B.w[c].tray = 1 if (r['spec']['par'].get('metal', 'alu') != 'steel') == (c != 'Lathe') else 2
        for m in P.m.values():
            w = m.state, m.job, m.words()
            if w != old.get(m.name) and once:
                print(f'{B.now:8.1f} s  {m.name}: {w[2][0]}' + (f' ({w[2][1]})' if w[2][1] else ''))
            old[m.name] = w
        if once and any(m.latch for m in P.m.values()):
            break
        if page:
            page.tick()
            n += dt / speed
            time.sleep(max(0.0, n - time.monotonic()))
    for c in names:
        print(f'{c}: {S[c].count()}, simulated')
        for r in S[c].L:
            if r['state'] not in ('done', 'waits'):
                print(f"   {r['name']}: {r['state']}", *[q['why'] for q in r['results'] if not q['ok']], sep=' | ')
    return 0 if all(s.count()['left'] == 0 for s in S.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
