"""The cells on real wires: joins drives, CAN line, RS485 modules and small actuators into the bus that cells.py asks for. One program runs one cell, because each cell has its own contactors.
The channels come from electrical/channels.csv of each cell, the drives from its devices.csv, the motors on the CAN line from cells/can.csv.
python cellbus.py            says for each cell what is still missing before the program can run it on hardware. Never yet run on real hardware
python cellbus.py --test     every signal goes through real frames to a made-up module and back. Planted mix-ups of wires and addresses have to be noticed
"""

import csv, json, pathlib, random, re, sys, threading, time, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import bus as B, cells, ethercat, odrive, registers
from modbus import FAST, Module

DANGER = r'heater|pump|motor|laser|valve|magnet|leak|mist|lock|fan'  # goes off by itself when the program no longer renews it
BEAM = cells.BEAM  # within half a second, because the head stands still by then


OWN = {
    # our own input board of the gauge cell, function 4 from register 0: 4942h, version, state bits, probe x, y and z in 0.1 um, shaking in 0.1 mm/s2, angle of the wrist
    # in 0.01 degree, counter of its readings. It is the card C1 with the program c1gauge, see electronics/C1/gauge. Both are simulated, nobody has built them
    'IB': dict(fc=4, form='int16', places=list(range(9))),
}
IB_MARK, IB_VERSION = 0x4942, 1
AMPS = 20.0  # A. The current of a motor on the CAN line is known, all others have to be measured


def channels(cell):
    return cells.channels(cell)


def devices(cell):
    return B.rd(H.parent / cell / 'electrical/devices.csv')


def returns(cell):
    """Locks after which the power comes back by itself: the safety program looks at them behind the blue button. Nobody can reach in through them."""
    d = H.parent / cell / 'electrical'
    if not (d / 'logic.csv').exists():
        return set()
    L = {r['name']: r['inputs'].split() for r in B.rd(d / 'logic.csv')}
    late = {t for k, I in L.items() if k.endswith('_RUN') for n in I if not n.endswith('_RST') for t in L.get(n, ())}
    return {r['use'].split(',')[0] for r in B.rd(d / 'wires.csv') if f"{r['to_device']}:{r['to_terminal']}" in late}


def can(cell):
    """Motors on the CAN line: name of the drive as the program calls it -> row of cells/can.csv."""
    dev = {d['name']: d for d in devices(cell)}
    return {f"{cell}-{dev[r['device']]['driven_by'].split()[0]}": r for r in B.rd(H / 'cells/can.csv') if r['cell'] == cell}  # fmt: skip


def motor(name, r, hw=None):
    """One motor of the CAN line from its row of cells/can.csv."""
    v = lambda k: float(r[k] or 4.0)
    return odrive.Drive(name, int(r['node']), r['task'], v('top_rps'), v('most_A'), v('up_s'), v('down_s'), hw)


def facts(cell, q=None):
    """What each EtherCAT drive of the cell has to be told, from devices.csv: motor, its current, brake, and whether the program needs its torque."""
    q = q or cells.load(cell)
    push = {s['at'][1] for s in q['signals'].values() if s['kind'] == 'current'}
    spin = {s['at'][1] for s in q['signals'].values() if s['kind'] == 'spindle' and s['at'][0] == 'drive'}
    out = {}
    for d in devices(cell):
        a = d['driven_by'].split()
        if d['kind'] != 'motor' or not a or 'ODrive' in d['driven_by'] or not re.fullmatch(r'U\d+(\.\d)?', a[0]):
            continue
        n = f'{cell}-{a[0]}'
        r = dict(
            motor=d['item'], mA=round(1000 * float(d['amps'])), brake='yes' if 'brake' in d['safe_state'] else 'no'
        )
        if n in spin:
            r['task'] = 'speed'
        if n in push and a[1] == 'D4':
            r['torque'] = True
        out[n] = r
    return out


def baud(cell, line):
    """All modules of a line speak at one speed. The temperature controller knows nothing above 38,400."""
    slow = any(r['type'] == 'TC1' and r['bus'] == f'RS485 line {line}' for r in channels(cell))
    return registers.TK4S['most_baud'] if slow else FAST


def maps_of(cell):
    """Registers of the modules that are not from the usual maker: found on the bench, or printed by their maker."""
    out = dict(OWN)
    if any(d['part_number'].startswith('TK4S') for d in devices(cell)):
        out['TC1'] = registers.TK4S['map']
    return out | registers.known()


def fitted(a):
    """A small drive as the drawing has it: its rod comes out along the longer side of its way, and the way fills its stroke. The bench test finds the real numbers."""
    lo, hi = a['limits']
    out = hi > -lo
    return dict(
        zero=max(-lo if out else hi, 0.0), sign=1.0 if out else -1.0, stroke=a['stroke'], lo=0.0, hi=cells.PLACE
    )


class Drives:
    """Both kinds of drives as one: the EtherCAT line, and the motors on the CAN line. The CAN line runs in the same round, so a slide and the work spindle keep to one clock."""

    def __init__(s, *lines):
        s.lines = [x for x in lines if x]
        s.of = {k: x for x in s.lines for k in x.d}
        s.d = {k: x.d[k] for k, x in s.of.items()}
        for x in s.lines:
            x.clock = s.lines[0].clock
        s.bad = 0

    def cycle(s, now):
        for x in s.lines:
            x.cycle(now)

    def supply(s, on):
        for x in s.lines:
            x.supply(on)

    def __getattr__(s, name):
        if name.startswith('_'):
            raise AttributeError(name)
        return lambda k, *a, **b: getattr(s.of[k], name)(k, *a, **b)


class Wires(B.Bus):
    """Bus of a cell. chain: Drives, an EtherCAT line, or None. lines: number -> modbus.Line. safe: only for tests, otherwise the two signals of the safety relay count."""

    def __init__(s, cfg, chain, lines, cal=None, safe=None, maps=None, table=channels):
        s.cfg, s.chain, s.lines = cfg, chain, lines
        s.safe_in = safe or s._safe
        s.cal = cal or {}
        s.now = s.t_ec = 0.0
        s.mod, s.by, s.row = {}, C.defaultdict(list), C.defaultdict(list)
        s.next, s.turn, s.quick, s.hand, s.ref = C.Counter(), C.Counter(), set(), {}, {}
        s.done_at, s.unknown, s.small, s.full, s.two, s.can, s.turns = C.defaultdict(float), [], {}, {}, {}, {}, []
        names = {}  # small drive -> its two channels
        s.gate = []
        s.eyes, s.shots, s.aside = (
            {},
            {},
            True,
        )  # camera -> what takes a picture with it, and the picture that was asked for last
        for cell in dict.fromkeys(c['cell'] for c in cfg['machines'].values()):
            known = maps_of(cell) if maps is None else maps
            q_ = cells.load(cell)
            sig = {tuple(q['at']): (n, q) for n, q in q_['signals'].items()}
            for r in table(cell):
                at = cell, r['module'], int(r['channel'])
                n, g = sig.get(at, (r['device'], {}))
                s.full[at] = g.get('full', 1.0)
                s.two[at] = 'low' in g and g['low'] <= -0.2 * g['full'] and g['kind'] == 'ai'
                if r['type'] == 'USB':
                    s.eyes[at] = None  # run.py puts the camera of site.json here
                    continue
                if r['type'] == 'CAN':
                    s.can[at] = next(k for k, w in can(cell).items() if w['device'] == r['device'])
                    continue
                if r['type'] not in B.KNOWN and r['type'] not in known:
                    s.unknown.append(r)
                    continue
                q = s.mod.get((cell, '', r['module']))
                if q is None:
                    line = int(r['bus'].split()[-1])
                    q = Module(lines[line], int(r['address']), r['type'], f"{cell} {r['module']} {r['type']}")
                    q.uses = {}
                    q.range = [3] * 8 if r['type'] == 'AI8' else None  # 3: 4 to 20 mA in uA. 0: 0 to 5 V in mV
                    q.map = dict(known[r['type']]) if r['type'] in known else None
                    s.mod[cell, '', r['module']] = q
                    s.row[line].append(q)
                    s.by[cell].append(q)
                q.uses[at[2]] = n
                if g.get('line'):  # this output rests at 20 mA. At 0 it would pull with all it has
                    q.mA[at[2] - 1] = 20.0
                if r['type'] == 'AI8' and g.get('range', '4-20') != '4-20':
                    q.range[at[2] - 1] = 0
                if r['direction'] == 'out' and r['type'] in ('DIO8', 'RL8') and re.search(DANGER, n, re.I):
                    i = at[2] - (9 if r['type'] == 'DIO8' else 1)
                    (q.fast if n == BEAM else q.short).add(i)
                if r['signal'].startswith('place'):
                    names.setdefault(f"{cell}/{r['device']}", {})['setpoint' if r['direction'] == 'out' else 'position'] = (r['module'], at[2], r['type'])  # fmt: skip
                if n in ('Cell may run', 'Power is on') or r['type'] in ('IB', 'LC3'):
                    s.quick.add(q)  # asked every second time on its line
                if n in ('Cell may run', 'Power is on'):
                    s.gate.append(at)
            s.turns += [g['at'][1] if g['at'][0] == 'drive' else s.can[tuple(g['at'])] for g in q_['signals'].values() if g['kind'] == 'spindle' and (g['at'][0] == 'drive' or tuple(g['at']) in s.can)]  # fmt: skip
        s.turns = [k for k in s.turns if chain and k in chain.d]
        for u, c in cfg['machines'].items():
            s.by[u] = s.by[c['cell']]
            for n, a in c['axes'].items():
                for d in a['drives']:
                    if a['kind'] == 'small':
                        s.small[d] = dict(machine=u, axis=n, how='follow', w=names[d])
                    elif chain:
                        chain.d[d].round = a['unit'] == 'degree'
                        if a.get('feed') or a.get('turns'):
                            chain.d[d].free, chain.d[d].per = a.get('turns') or 'feed', a['per_mm']
                        if 'edge' in a:
                            s.ref[d] = s.cal.get('edge', {}).get(d, a['edge']) * a['per_mm']
                            chain.place(d, 0.0, s.ref[d], a['per_mm'])
        s.state = {d: dict(target=None, plan=None, v=0.0) for d in s.small}

    def _safe(s):
        """The relay lets the cell run and its contactors are shut. An old answer counts as no."""
        return bool(s.gate) and all(s.read(a) and s.now - s.mod[s._at(a)].seen < 0.3 for a in s.gate)

    def _at(s, a):
        return a[0].split()[0], '', str(a[1])  # a heater hangs on the unit, its module on the cell

    def m(s, d, key):
        w = s.small[d]
        slot, c, _ = w['w'][key]
        return s.mod[s._at((w['machine'], slot))], c

    def _cal(s, d):
        a = s.cfg['machines'][s.small[d]['machine']]['axes'][s.small[d]['axis']]
        return s.cal.get('small', {}).get(d) or fitted(a)

    def write(s, a, v):
        q = s.mod[s._at(a)]
        q.out[a[2] - (9 if q.kind == 'DIO8' else 1)] = v == 'on'

    def read(s, a):
        q = s.mod[s._at(a)]
        return q.di[(a[2] - 1) % 8] and not q.lost

    def lost(s, a):
        """The module does not answer: what it shows is no news."""
        return bool(s.mod[s._at(a)].lost)

    def reads(s, a):
        """How often this input has been read."""
        return s.mod[s._at(a)].n

    def dial(s, a, mA):
        s.mod[s._at(a)].mA[a[2] - 1] = mA

    def _board(s, q, a):
        """A reading of our own board. None: it says itself that this sensor is not sound, or it repeats an old reading."""
        w = [int(v) & 0xFFFF for v in q.val]
        if len(w) < 9 or w[0] != IB_MARK or w[1] != IB_VERSION:
            return None
        if w[8] != getattr(q, 'count', None):
            q.count, q.moved = w[8], s.now
        if s.now - q.moved > 0.5 or not w[2] >> [0, 1, 2][a[2] - 1] & 1:
            return None
        x, y, z = q.val[3:6]
        return ((x * x + y * y + z * z) ** 0.5 / 1e4, q.val[6] / 10, (w[7]) / 100)[a[2] - 1]

    def still(s, a):
        """The board says that the ball has come to rest and that its mean is whole. Before that the mean still holds readings of the way."""
        q = s.mod[s._at(a)]
        return q.kind != 'IB' or not q.lost and bool(q.val[2] & 8)

    def silent(s, a):
        """Seconds since the board has shown a new reading."""
        q = s.mod[s._at(a)]
        s._board(q, a)
        return s.now - getattr(q, 'moved', -9.0)

    def length(s, a):
        """mm that a glass scale has counted since its counter got its power. None: no answer."""
        q, c = s.mod[s._at(a)], a[2] - 1
        return None if q.lost or q.map is None else (q.val[c] - q.map['zero'][c]) / q.map['one'][c] * q.map['unit']

    def level(s, a):
        """uA of a 4 to 20 mA signal, or mV. Modules that send numbers are shown the same way."""
        q = s.mod[s._at(a)]
        if q.lost:
            return 0
        if q.kind == 'IB':
            v = s._board(q, a)
        elif q.map:
            c = s.cal.get('ring', {}).get(q.uses.get(a[2]))
            v = (q.val[a[2] - 1] - q.map['zero'][a[2] - 1]) / q.map['one'][a[2] - 1] * q.map['unit'] if c is None else (q.val[a[2] - 1] - c['zero']) * c['one']  # fmt: skip
        else:
            return q.an[a[2] - 1]
        at = a[0].split()[0], str(a[1]), a[2]
        if v is not None and s.two.get(at):  # shows to both sides of zero
            return 12000 + 8000 * v / s.full[at]
        return 0 if v is None else 4000 + 16000 * v / s.full[at]

    def count(s, a):
        """What a module that only counts shows, before anybody has said what it means."""
        q = s.mod[s._at(a)]
        return None if q.lost or not q.map else q.val[a[2] - 1]

    def picture(s, a, key):
        """A picture that was taken after somebody asked for it with this key, or None while there is none yet. The camera needs up to a second, so it works beside the lines."""
        q = s.shots.get(a)
        if q is None or q['key'] != key and q['done'] or q['done'] and q['img'] is None:
            q = s.shots[a] = dict(key=key, done=False, img=None)
            if s.aside:
                threading.Thread(target=s._shoot, args=(a, q), daemon=True).start()
            else:  # simulated time does not wait for a thread
                s._shoot(a, q)
        return q['img'] if q['done'] and q['key'] == key else None

    def _shoot(s, a, q):
        try:
            q['img'] = s.eyes[a]() if s.eyes.get(a) else None
        except Exception as e:  # noqa: BLE001  a camera may fail in many ways, the program says that no picture comes
            q['why'] = str(e)
        if q['img'] is None and s.aside:
            time.sleep(0.5)  # not again at once
        q['done'] = True

    def temp(s, a):
        """Degrees C. Far too hot stands for: nobody knows. The controller shows 30000 and more, or -30000, when its sensor is open or outside its range."""
        q, c = s.mod[s._at(a)], a[2]
        if q.lost or abs(q.val[c - 1]) >= 30000:
            return 9999.0
        return (q.val[c - 1] - q.map['zero'][c - 1]) / q.map['one'][c - 1] * q.map['unit']

    def lag(s, k):
        """How far a small drive hangs behind what it was told, in mm. After a move it holds the place that it reached, and what was missing to its goal is the lag."""
        w, st = s.small[k], s.state[k]
        a = s.cfg['machines'][w['machine']]['axes'][w['axis']]
        t = st['target'] if st['plan'] or st.get('goal') is None else st['goal']
        return abs(t - s._pos(k)) / a['per_mm'] if t is not None else 0.0

    # --- motors that keep a speed ---
    def _motor(s, a):
        return a[1] if a[0] == 'drive' else s.can[a]

    def spin(s, a, rpm):
        k = s._motor(a)
        if rpm and s.chain.error(k):
            s.chain.clear(k)  # somebody has looked at it and started the job again
        s.chain.spin(k, rpm / 60)

    def speed(s, a):
        v = s.chain.speed(s._motor(a))
        return None if v is None else v * 60

    def load(s, k):
        """Share of the largest value of this signal. None before the bench test has found what the drive shows without a load and with a known one."""
        v = s.chain.load(k)
        if k in s.can.values() or isinstance(s.chain.d[k], odrive.Drive):
            return None if v is None else v / AMPS
        c = s.cal.get('load', {}).get(k)
        return None if v is None or c is None else (v - c['zero']) / c['full']

    def error(s, k):
        e = super().error(k)
        return e or next((f'{n}: {s.chain.error(n)}' for n in s.turns if s.chain.error(n)), '')

    def clear(s, k):
        super().clear(k)
        [s.chain.clear(n) for n in s.turns if s.chain.error(n)]


# --- what is missing ---
def bench(cell):
    """What the bench test of this cell has found: edge (home switches), small (small drives), load (what a drive shows without and with a known force), can (version of each ODrive), and what a person has done or read off, each with a name and a date: give (how far a press bends until the switch of its springs comes), numbered, passed, signed, ib (version of the board of the probe), angle (what the sensor of the wrist shows at each of its places), laser (answer of its maker)."""
    f = H / f'bench_{cell}.json'  # belongs to one cell that somebody has built, never in the repository
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}


def lacks(cell, has=None, known=None, wait=None):
    """Everything that the program needs from the hardware of this cell and cannot reach yet. Sentences. Each of them keeps the cell from starting."""
    q, out = cells.load(cell), []
    used = {r['name'] for r in q['rules'] if 'name' in r}
    kind = lambda k: [n for n, s in q['signals'].items() if s['kind'] == k]
    say = lambda L, t: L and out.append(f"{', '.join(L)}: {t}")
    has, known, F = has or bench(cell), maps_of(cell) if known is None else known, facts(cell, q)
    asked = {s['at'][1] for s in q['signals'].values()} | {k[-2] for h in q['heaters'].values() for k in (h['main'], *h['sensors'])}  # fmt: skip
    say(
        [r['device'] for r in (cells.coming(cell) if wait is None else wait)],
        'the wire list does not have it yet, see cells/coming.csv',
    )
    if kind('ib') and 'ib' not in has:
        say(kind('ib'), 'the input board is the card C1 with the program c1gauge, see electronics/C1/gauge. It is simulated, never built. The bench test has to read its version and to push the ball')  # fmt: skip
    say([n for n in kind('ib') if 'axis' in q['signals'][n] and n not in has.get('angle', {})], 'the bench test has to find what it shows at each place of its axis')  # fmt: skip
    say(sorted({r['type'] + ' ' + r['module'] for r in channels(cell) if r['module'] in asked and r['type'] not in (*B.KNOWN, *known, 'CAN', 'IB', 'USB')}), 'nobody knows its registers. Ask the seller for the Modbus list, or find them on the bench: python registers.py')  # fmt: skip
    rings = [
        n
        for n in kind('ai')
        if any(r['type'] == 'LC3' and r['module'] == q['signals'][n]['at'][1] for r in channels(cell))
    ]
    say([n for n in rings if n not in has.get('ring', {})], 'the bench test has to find what it shows without a load and under a known torque')  # fmt: skip
    say([n for n in kind('ai') if q['signals'][n].get('range') == 'button' and n not in has.get('zero', {})], 'the bench test has to find what it shows without a load')  # fmt: skip
    say(kind('camera') if 'camera' not in has else [], 'the bench test has to find where it stands: the upright driver makes its dots on a card')  # fmt: skip
    push = [n for n in kind('current') if q['signals'][n]['at'][1] not in {k for k in can(cell)} and q['signals'][n]['at'][1] not in has.get('load', {})]  # fmt: skip
    say([n for n in push if F[q['signals'][n]['at'][1]].get('torque')], 'the drive sends its torque. The bench test has to find how much that is in N, with a force gauge')  # fmt: skip
    say([n for n in push if not F[q['signals'][n]['at'][1]].get('torque')], 'this drive does not know its torque, only how far the motor hangs behind: 20 counts of 4000 at most, and perhaps nothing while it stands. Whether that follows the force has to be seen on the bench, with a force gauge. If not, the motor has to move to a D4, which sends its torque')  # fmt: skip
    say([r['name'] for r in q['rules'] if r['do'] == 'press' and r['name'] not in has.get('give', {})], 'the bench test has to find how far the press bends until this switch comes, with a block of known height under it')  # fmt: skip
    say([k for k in can(cell) if k not in has.get('can', {})], 'ODrive: node number and settings have to be stored, see odrive.py, and its version noted')  # fmt: skip
    if any('laser' in n.lower() for n in used) and 'laser' not in has:
        out.append('Laser source: its maker has to confirm the inputs and 300 W without a break (F109)')
    if not has.get('numbered'):
        out.append(f'{len(F)} motors on EtherCAT drives: nobody has numbered the drives on their line')
    if not has.get('passed'):
        out.append(f'no bench test, or a part of it is missing: python cellbench.py {cell} leads through it')
    if not has.get('signed'):
        out.append('nobody has signed the tests of its hatches, its emergency stop and its contactors')
    return out


def main():
    if '--test' in sys.argv:
        return test()
    for c in cells.CELLS:
        L = lacks(c)
        print(f'{c}: not ready for hardware, {len(L)} things are missing')
        [print('  ', t) for t in L]
    print(
        'All of it runs on simulated hardware: python simcell.py Gauge. With the real frames of all drives and modules: python simwire.py --test'
    )
    return 0


# --- test ---
def rig(cell, table=channels):
    """The units of a cell, their wires, and made-up modules at the addresses of the wiring list."""
    import modbus, simhw

    cfg = cells.config([cell])
    rng = random.Random(3)
    M = C.defaultdict(dict)
    for r in channels(cell):
        if r['type'] in B.KNOWN:
            M[int(r['bus'].split()[-1])].setdefault(int(r['address']), simhw.SimModule(r['type']))
    lines = {i: modbus.Line(simhw.SimPort(m, rng)) for i, m in M.items()}
    b = Wires(cfg, None, lines, safe=lambda: True, maps={}, table=table)
    sim = {(cell, r['module']): M[int(r['bus'].split()[-1])][int(r['address'])] for r in channels(cell) if r['type'] in B.KNOWN}  # fmt: skip
    for m in sim.values():
        m.now = lambda: b.now
        m.x, m.a = [False] * 16, [12000] * 8
        m.inp = lambda i, m=m: m.x[i]
        m.ana = lambda i, m=m: m.a[i]
    return cfg, b, sim


def walk(cell, table=channels):
    """Wrong signals. Each one is moved alone, and only this one may show it."""
    cfg, b, sim = rig(cell, table)
    q, bad, n = cells.load(cell), [], 0
    P = cells.R.Plant(cfg, b, None)
    u = next(iter(P.m.values()))
    real = {(cell, r['module'], int(r['channel'])): r for r in channels(cell)}

    def turn(k=12):
        for _ in range(k):
            b.step(0.02, 8)

    turn()
    S = {k: s for k, s in q['signals'].items() if s['at'][0] == cell and real[tuple(s['at'])]['type'] in B.KNOWN}
    own = C.defaultdict(set)  # setpoints of the small drives: they hold their place all the time
    [own[w['w']['setpoint'][0]].add(w['w']['setpoint'][1]) for w in b.small.values()]
    ins = [k for k, s in S.items() if s['kind'] in ('di', 'turns')]
    for k, s in S.items():
        _, slot, c = s['at']
        m = sim[cell, slot]
        n += 1
        if k in ins:
            m.x[(c - 1) % 8] = True
            turn(4)
            on = [x for x in ins if b.read(tuple(S[x]['at']))]
            m.x[(c - 1) % 8] = False
            on == [k] or bad.append(f'{k}: the program sees {on}')
        elif s['kind'] == 'do':
            u._put(dict(what=k, v='on'), True)
            turn(4)
            on = [(slot_, i) for (_, slot_), x in sim.items() if x.kind in ('DIO8', 'RL8') for i, v in enumerate(x.coil) if v]  # fmt: skip
            want = [(slot, c - (9 if m.kind == 'DIO8' else 1))]
            on == want or bad.append(f'{k}: on is {on} and not {want}')
            t = b.now  # the program hangs: nobody renews the output
            u._put(dict(what=k, v='off'), True)
            turn(4)
            any(x for y in sim.values() for x in y.coil) and bad.append(f'{k}: does not go off')
        elif s['kind'] == 'dial':
            v = min(0.5 * s['full'], s.get('high', 9e9))
            u._dial(dict(what=k, value=v, say=''), True)
            turn(4)
            r = real[tuple(s['at'])]['signal']
            mA = 1000 * (
                cells.output(s, v) if 'line' in s else 4 + 16 * v / s['full'] if '4 to 20' in r else 20 * v / s['full']
            )
            rest = {
                q['at'][2] - 1 for n_, q in S.items() if 'line' in q and q['at'][1] == slot and n_ != k
            }  # they show 20 mA while nothing is asked for
            got = {
                i: x
                for i, x in enumerate(m.hold)
                if x not in (0, 4000) and i + 1 not in own.get(slot, ()) and not (i in rest and x == 20000)
            }
            abs(got.pop(c - 1, 0) - mA) < 2 and not got or bad.append(f'{k}: {m.hold} uA')
            u._dial(dict(what=k, value=0.0, say=''), True)
            turn(4)
        elif s['kind'] == 'ai':
            volt = s['range'] in ('volt', 'button')  # both show half of their range at 2.5 V
            volt_mA = s['range'] == 'mA'  # mV at 1 kohm
            place = s['range'] == 'place'
            m.a[c - 1] = 2500 if volt else 1000 if volt_mA else round(cells.PLACE / 2) if place else 14000
            turn(4)
            want = 0.5 * s['full'] if volt or place else 1.0 if m.a[c - 1] == 1000 else 0.25 * s['full'] if s.get('low', 0) <= -0.2 * s['full'] else 0.625 * s['full']  # fmt: skip
            v = u.sees(k)
            m.a[c - 1] = 12000
            v is not None and abs(v - want) < 0.01 * s['full'] or bad.append(f'{k}: shows {v} and not {want}')
    for d in b.small:  # a small drive goes a third of its way, and the module answers with its place
        n += 1
        w = b.small[d]
        a = cfg['machines'][w['machine']]['axes'][w['axis']]
        (_, i, _), (_, j, _) = w['w']['setpoint'], w['w']['position']
        out = next(x for x in real.values() if x['device'] == d.split('/')[1] and x['direction'] == 'out')
        back = next(x for x in real.values() if x['device'] == d.split('/')[1] and x['direction'] == 'in')
        mo, mi = sim[cell, out['module']], sim[cell, back['module']]
        mi.a[int(back['channel']) - 1] = round(cells.PLACE * fitted(a)['zero'] / a['stroke'])  # it stands at home
        turn(20)
        for far in (0.9 * z for z in a['limits'] if abs(z) > 1):
            b.move(d, far * a['per_mm'], 0.5, 0.0)
            for _ in range(400):
                mi.a[int(back['channel']) - 1] = round(
                    cells.PLACE * max(mo.hold[int(out['channel']) - 1] - 4000, 0) / 16000
                )
                b.step(0.02, 8)
            x = b.position(d) / a['per_mm']
            abs(x - far) < 0.5 and b.standstill(d) and b.lag(d) < 0.1 or bad.append(f'{d}: stands at {x:.2f} and not at {far:.2f}')  # fmt: skip
    return n, bad


def hang(cell):
    """The program stops renewing: every output that may do harm goes off by itself. Seconds that the slowest and the beam of the laser took."""
    cfg, b, sim = rig(cell)
    P = cells.R.Plant(cfg, b, None)
    u, q = next(iter(P.m.values())), cells.load(cell)
    for _ in range(12):
        b.step(0.02, 8)
    D = [k for k, s in q['signals'].items() if s['kind'] == 'do' and re.search(DANGER, k, re.I)]
    [u._put(dict(what=k, v='on'), True) for k in D]
    for _ in range(12):
        b.step(0.02, 8)
    coil = lambda k: sim[cell, q['signals'][k]['at'][1]].coil[q['signals'][k]['at'][2] - (9 if sim[cell, q['signals'][k]['at'][1]].kind == 'DIO8' else 1)]  # fmt: skip
    if not all(coil(k) for k in D):
        return None
    t, off = b.now, {}
    while b.now < t + 6:
        b.now += 0.02
        for m in sim.values():
            m.tick()
        for k in D:
            if not coil(k):
                off.setdefault(k, b.now - t)
    return max((off.get(k, 99.0) for k in D), default=0.0), off.get(BEAM, 0.0)  # the tray lift has no output


def doors():
    """A cell starts only when nothing is missing. Each thing that is taken away has to be named."""
    bad, n = [], 0
    for c in cells.CELLS:
        push = {s['at'][1] for s in cells.load(c)['signals'].values() if s['kind'] == 'current'} - set(can(c))
        bends = {r['name'] for r in cells.load(c)['rules'] if r['do'] == 'press'}
        all_ = dict(load=dict.fromkeys(push, 1), can=dict.fromkeys(can(c), 1), ib=1, laser=1, numbered=1, passed=1, signed=1, give=dict.fromkeys(bends, 1), angle={'Wrist angle sensor': []})  # fmt: skip
        turns = [n for n, s in cells.load(c)['signals'].items() if n.endswith('torque ring')] if c == 'Axis' else []
        if c == 'Axis':
            all_ |= dict(ring=dict.fromkeys(turns, 1), camera=1)
        buttons = [n for n, s in cells.load(c)['signals'].items() if s.get('range') == 'button']
        all_ |= dict(zero=dict.fromkeys(buttons, 500.0))
        known = maps_of(c) | dict(ENC2={}, LC3={})  # a counter whose registers were found
        if lacks(c, all_, known, []):
            bad.append(f'{c}: does not start although nothing is missing: {lacks(c, all_, known, [])}')
        less = [dict(all_, load={k: 1 for k in push if k != x}) for x in push] + [dict(all_, can={k: 1 for k in can(c) if k != x}) for x in can(c)]  # fmt: skip
        less += [{k: v for k, v in all_.items() if k != x} for x in ('numbered', 'passed', 'signed', *dict(Gauge=['ib', 'angle'], Motors=['laser'], Axis=['ib', 'camera']).get(c, ()))]  # fmt: skip
        less += [dict(all_, give={k: 1 for k in bends if k != x}) for x in bends]
        less += [dict(all_, ring={k: 1 for k in turns if k != x}) for x in turns]
        less += [dict(all_, zero={k: 1 for k in buttons if k != x}) for x in buttons]
        n += len(less)
        bad += [f'{c}: starts, or names {lacks(c, q, known, [])}' for q in less if len(lacks(c, q, known, [])) != 1]
        n += 1
        if len(lacks(c, all_, known, [dict(device='x')])) != 1:
            bad.append(f'{c}: starts although the wire list lacks a device')
    n += 1
    if not any('registers' in x for x in lacks('Motors', dict(load={}), {})):
        bad.append('Motors: starts without the registers of its temperature module')
    n += 1
    if not any('registers' in x for x in lacks('Axis', dict(load={}), {})):
        bad.append('Axis: starts without the registers of its module for load cells')
    print(f'cells that lack something: {n - len(bad)} of {n} kept from starting')
    return bad


def test():
    bad, n = doors(), 0
    for c in cells.CELLS:
        k, w = walk(c)
        n += k
        bad += [f'{c}, {x}' for x in w]
        s = hang(c)
        if s is None or s[0] > 3.2 or s[1] > 0.6:
            bad.append(f'{c}: outputs stay on after the program hangs: {s}')
    print(f'cells on wires: {n} signals and small drives, wrong {len(bad)}', *bad, sep='\n  ')

    # planted: somebody has mixed up the wires against the list. The walk has to see each one
    def swap(cell, f):
        T = [dict(r) for r in channels(cell)]
        f(T)
        return lambda _: T

    def pair(T, a, b_, k):
        x, y = (next(r for r in T if r['module'] == m and r['channel'] == c) for m, c in (a, b_))
        x[k], y[k] = y[k], x[k]

    def module(T, a, b_):
        for r in T:
            r['address'] = {a: b_, b_: a}.get(r['address'], r['address'])

    def shift(T):
        for r in T:
            if r['type'] == 'AI8' and r['signal'].startswith('place'):
                r['channel'] = str(int(r['channel']) + 1)

    P = [
        ('Gauge, two modules of the same kind with swapped addresses', 'Gauge', lambda T: module(T, '5', '7')),
        ('Lathe, two modules of another kind with swapped addresses', 'Lathe', lambda T: module(T, '3', '5')),
        ('Mill, two modules with swapped addresses', 'Mill', lambda T: module(T, '2', '3')),
        ('Motors, two modules with swapped addresses', 'Motors', lambda T: module(T, '7', '10')),
        ('Motors, places of the small drives one channel off', 'Motors', shift),
    ]
    miss = [name for name, c, f in P if not _fails(c, swap(c, f))]
    print(f'planted mix-ups of wires: {len(P) - len(miss)} of {len(P)} noticed', *miss)
    return 1 if bad or miss else 0


def _fails(cell, table):
    try:
        return bool(walk(cell, table)[1])
    except (KeyError, IndexError, ValueError):
        return True  # a channel that does not exist


if __name__ == '__main__':
    sys.exit(main())
