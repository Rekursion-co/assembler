"""Joins the servo line and the RS485 lines into the one bus that runtime.py asks for. SimBus in sim.py has the same functions.
python bus.py writes address.csv: which module sits on which line with which address.
"""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
sys.path.insert(0, str(H))
from modbus import Module, Line, HOLD
from ethercat import Chain, CYCLE

rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
KNOWN = ('DIO8', 'RL8', 'RL16', 'AO8', 'AI8')
LINES = 8
TAKEN = {60}  # address of the safety input, see run.py
FULL = 3300.0  # mV: position signal of a small actuator at full stroke, 0 to 3.3 V by the data sheet of the Actuonix L12 -I
REST = 0.4  # s without a move before a small actuator counts as standing beside its goal
DRIFT = 0.02  # share of its stroke that the setpoint may be moved to bring it there
DANGER = r'heater|chuck|(?<!vacuum )pump|cooling|winch|hoist|lift|solenoid| up$| down$| brake$'  # never left on without somebody asking for it


def addresses():
    """Rails are dealt to the eight lines so that every line has about the same number of modules.
    A module keeps the line and address it once got, because the number is stored in the module itself. Only new modules get a new one, on the line of their rail.
    """
    R = []
    for f in sorted((B / 'Machines').glob('*/terminals*.csv')):
        T = C.OrderedDict()
        for t in rd(f):
            if t['terminal'] in KNOWN + ('LC3', 'TC1'):
                T.setdefault(t['slot'], (t['terminal'], []))[1].append(t)
        rail = f.parent.name + (f.stem[-2:] if '_' in f.stem else '')
        R.append((rail.replace('_', '-'), f.parent.name, T))
    f = H / 'address.csv'
    old = (
        {(r['rail'], r['slot'], r['module']): (int(r['line']), int(r['address'])) for r in rd(f)} if f.exists() else {}
    )
    now = {(rail, slot, kind) for rail, _, T in R for slot, (kind, _) in T.items()}
    old = {k: v for k, v in old.items() if k in now}
    home = {k[0]: v[0] for k, v in old.items()}
    used = C.defaultdict(set)
    [used[i].add(a) for i, a in old.values()]
    out = []
    for rail, m, T in sorted(R, key=lambda r: -len(r[2])):
        i = home.get(rail) or min(range(1, LINES + 1), key=lambda i: (len(used[i]), i))
        for slot, (kind, u) in T.items():
            line, a = old.get((rail, slot, kind)) or (i, next(a for a in range(1, 248) if a not in used[i] | TAKEN))
            used[line].add(a)
            out.append(dict(line=line, address=a, rail=rail, machine=m, slot=slot, module=kind, uses=len(u)))
    out.sort(key=lambda r: (r['line'], r['address']))
    with open(H / 'address.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    return out


def small(cfg, table):
    """How each small actuator is wired: setpoint and position, up and down contacts, gripper signals or one contact."""
    out = {}
    ch = C.defaultdict(list)
    [ch[r['machine'], r['slot']].append(r) for r in table]
    for m, c in cfg['machines'].items():
        T = [dict(t, rail=m) for f in sorted((B / 'Machines' / m).glob('terminals*.csv')) for t in rd(f)]
        for n, a in c['axes'].items():
            if a['kind'] != 'small':
                continue
            U = C.OrderedDict()
            for t in T:
                g = re.match(
                    rf'(?:N02-\d+ )?{re.escape(n)}([a-z]?) (.*?) ?(setpoint|position|at top|at bottom|up|down|brake|ready|in position|start|direction|)$',
                    t['use'],
                )
                if g:
                    U.setdefault(g[1], {})[g[3] or 'on'] = (t['slot'], int(t['channel']), t['terminal'])
            for i, d in enumerate(a['drives']):
                w = list(U.values())[i]
                out[d] = dict(
                    machine=m,
                    axis=n,
                    how='follow' if 'setpoint' in w else 'winch' if 'up' in w else 'grip' if 'start' in w else 'pulse',
                    w=w,
                )
    return out


class Bus:
    """chain: servo drives. lines: number -> Line. cal: what the bench test found (home of every drive, stretch and direction of every small actuator)."""

    def __init__(s, cfg, table, chain, lines, cal=None, safe=lambda: True, maps=None):
        s.cfg, s.chain, s.safe_in, s.lines = cfg, chain, safe, lines
        s.cal = cal if cal is not None else {}
        s.now = 0.0
        s.mod = {}
        s.by = C.defaultdict(list)
        s.row = C.defaultdict(list)
        s.next = C.Counter()
        s.turn = C.Counter()
        s.unknown = []
        s.small = small(cfg, table)
        s.state = {}
        s.done_at = C.defaultdict(float)
        s.t_ec = 0.0
        import registers

        maps = registers.known() if maps is None else maps
        s.quick = set()
        T, A = {}, {}
        for m in cfg['machines']:
            for f in sorted((B / 'Machines' / m).glob('terminals*.csv')):
                for t in rd(f):
                    k = m, f.stem[-1] if '_' in f.stem else '', t['slot'], int(t['channel'])
                    T[k], A[k] = t['use'], t['setting']
        for r in table:
            if r['machine'] not in cfg['machines']:
                continue
            if r['module'] not in KNOWN and r['module'] not in maps:
                s.unknown.append(r)
                continue  # load cell and temperature modules: registers.py must find their registers first
            q = Module(
                lines[int(r['line'])], int(r['address']), r['module'], f"{r['rail']} slot {r['slot']} {r['module']}"
            )
            u = r['rail'][-1] if r['machine'] == 'N02' else ''
            q.uses = {c: v for (m, u_, sl, c), v in T.items() if (m, u_, sl) == (r['machine'], u, r['slot'])}
            first = {'DIO8': 9, 'RL8': 1}.get(r['module'])
            q.short = {
                c - first for c, v in q.uses.items() if first and 0 <= c - first < 8 and re.search(DANGER, v, re.I)
            }  # outputs are channels 9 to 16 of DIO8, 1 to 8 of RL8
            if r['module'] == 'AI8':
                q.range = [
                    3 if A.get((r['machine'], u, r['slot'], c), '').startswith('4 to 20 mA') else 0 for c in range(1, 9)
                ]  # 3: 4 to 20 mA, read in uA. 0: 0 to 5 V, read in mV. The wire list says it, src/cores.py
            if r['module'] in maps:
                q.map = dict(maps[r['module']])
            s.mod[r['machine'], u, r['slot']] = q
            s.by[r['machine']].append(q)
            s.row[int(r['line'])].append(q)
        for a in (a for c in cfg['machines'].values() for a in c['axes'].values() if chain):
            for d in a['drives']:
                if d in chain.d:
                    chain.d[d].round = a['unit'] == 'degree'
        for a in (
            a
            for c in cfg['machines'].values()
            for a in c['axes'].values()
            if chain and (a.get('feed') or a.get('turns'))
        ):
            for d in a['drives']:
                if d in chain.d:
                    chain.d[d].free = a.get('turns') or 'feed'
                    chain.d[d].per = a['per_mm']
        s.hand = {
            d: dict(at=0.0, ask=None)
            for m in cfg['machines'].values()
            for a in m['axes'].values()
            if a['kind'] == 'hand'
            for d in a['drives']
        }  # turned by a person: the screen shows the target, the button calls turned()
        for d, w in s.small.items():
            s.state[d] = dict(target=None, plan=None, v=0.0)
        s.home = {k: v for k, v in s.cal.get('home', {}).items()}
        for k, v in s.home.items():
            if chain and k in chain.d:
                chain.d[k].home = v
        s.ref = {}
        E = s.cal.get('edge', {})
        for c in cfg['machines'].values():
            for a in c['axes'].values():
                for d in a['drives']:
                    if chain and d in chain.d and 'edge' in a:
                        s.ref[d] = E.get(d, a['edge']) * a['per_mm']
                        chain.place(
                            d, 0.0, s.ref[d], a['per_mm']
                        )  # where the switch really changes was measured in the bench test

    def m(s, d, key):
        w = s.small[d]
        sl, c, _ = w['w'][key]
        return s.mod[w['machine'], 'A' if w['machine'] == 'N02' else '', sl], c

    # --- the round ---
    def poll_line(s, i):
        Q = [q for q in s.row[i] if q in s.quick]  # a meter that is measuring gets every second question of its line
        if Q and s.turn[i] % 2:
            q = Q[s.turn[i] // 2 % len(Q)]
        else:
            q = s.row[i][s.next[i] % len(s.row[i])]
            s.next[i] += 1
        s.turn[i] += 1
        q.poll(s.now)

    def step(s, dt, asks=2):
        """In the tests this runs everything; on the real computer the EtherCAT round and each RS485 line have a thread of their own that call cycle() and poll_line()."""
        s.now += dt
        while s.chain and s.t_ec < s.now - 1e-9:
            s.t_ec += CYCLE
            s.chain.cycle(s.t_ec)
        for d in s.small:
            s._small(d)
        for i in s.row:
            [s.poll_line(i) for _ in range(asks)]

    def safety(s):
        v = s.safe_in()
        if s.chain:
            s.chain.supply(v)
        return v

    # --- the place of a step motor axis after a power cut ---
    def here(s, k, z):
        """The journal says where this axis stood when the program last ran."""
        if k in s.ref:
            s.chain.place(k, z, s.ref[k], s.chain.d[k].per)
        elif s.servo(k) and s.chain.d[k].free in ('free', 'whole'):
            s.chain.place(k, z, None, s.chain.d[k].per)

    def passed(s, k):
        """The home switch of this axis has been off for a tenth of a second: far enough past it, also when its contact bounces."""
        return s.chain.d[k].gone * CYCLE > 0.1

    def unsure(s, k):
        return k in s.ref and not s.chain.d[k].sure

    def met(s, k, new=False):
        return s.chain.met(k, new)

    def correct(s, k, by):
        s.chain.shift(k, by)

    def servo(s, d):
        return bool(s.chain) and d in s.chain.d

    # --- small actuators ---
    def _cal(s, d):
        return s.cal.get('small', {}).get(d, dict(zero=2.0, sign=1.0, stroke=50.0, lo=0.0, hi=FULL))

    def _pos(s, d):
        w = s.small[d]
        st = s.state[d]
        a = s.cfg['machines'][w['machine']]['axes'][w['axis']]
        if w['how'] == 'follow':
            q, c = s.m(d, 'position')
            k = s._cal(d)
            x = (q.an[c - 1] - k['lo']) / (k['hi'] - k['lo']) * k['stroke']
            return (x - k['zero']) * k['sign'] * a['per_mm']
        if w['how'] == 'winch':
            (q, c), (r, e) = s.m(d, 'at top'), s.m(d, 'at bottom')
            far = a['limits'][1] if a['limits'][1] > 1 else a['limits'][0]
            far = round(far - 0.02 * (1 if far > 0 else -1), 3) * a['per_mm']
            return far if q.di[(c - 1) % 8] else 0.0 if r.di[(e - 1) % 8] else far / 2
        if w['how'] == 'grip':
            return st['v']  # the gripper only reports that it is done; its place comes from the axis that carries it
        return st['v']

    def _small(s, d):
        w = s.small[d]
        st = s.state[d]
        p = st['plan']
        if not s.safe_in():
            st['plan'] = None
            st['target'] = None
            st['goal'] = None
        if w['how'] == 'follow':
            q, c = s.m(d, 'setpoint')
            k = s._cal(d)
            a = s.cfg['machines'][w['machine']]['axes'][w['axis']]
            if q.seen < 0 or s.m(d, 'position')[0].seen < 0:
                return
            if st['target'] is None:
                st['target'] = s._pos(d)  # start from where it stands
            x = s._pos(d)
            if abs(x - st.get('last', x + 9e9)) > 0.05 * a['per_mm'] * a.get('stroke', 50.0) / 50.0:
                st['last'] = x
                st['rest'] = s.now
            u = 1.0
            goal = p[1] if p else st.get('goal')
            near = a.get('inpos', 0.15) * a['per_mm']
            if p:
                u = min((s.now - p[2]) / p[3], 1.0)
                st['target'] = p[0] + (p[1] - p[0]) * (10 * u**3 - 15 * u**4 + 6 * u**5)
                if u >= 1 and abs(x - goal) < near and s.now - st['rest'] > 0.25:
                    st['plan'] = None
                    st['target'] = x
                    st['goal'] = goal
                    s.done_at[d] = s.now  # it stands: hold it where it is, so it does not push on against a stop
            if goal is not None and u >= 1 and abs(x - goal) >= near and s.now - st['rest'] > REST:
                # Setpoint and position drift apart with heat and age. It rests beside its goal, on the way or while it holds: the setpoint goes on
                # by the rest of the way, but never further than DRIFT. Whatever is worse is a fault, runtime.py stops when the time is over
                far = DRIFT * a.get('stroke', k['stroke']) * a['per_mm']
                st['trim'] = min(max(st.get('trim', 0.0) + goal - x, -far), far)
                st['rest'] = s.now
            x = (st['target'] + st.get('trim', 0.0)) / a['per_mm'] / k['sign'] + k['zero']
            q.mA[c - 1] = 4 + 16 * min(max(x / k['stroke'], 0.0), 1.0)
        elif w['how'] == 'winch':
            on = lambda key, v: s.m(d, key)[0].out.__setitem__(s.m(d, key)[1] - 1, v)
            up = bool(p) and p[1] > s._pos(d) + 1
            down = bool(p) and p[1] < s._pos(d) - 1
            on('up', up and not down)
            on('down', down and not up)
            on('brake', up or down)
            if p and not up and not down:
                st['plan'] = None
                s.done_at[d] = s.now
        elif w['how'] == 'pulse':
            q, c = s.m(d, 'on')
            q.out[c - 1] = bool(p and p[1] or not p and st['v'])
            if p and s.now - p[2] > 0.3:
                st['v'] = p[1]
                st['plan'] = None
                s.done_at[d] = s.now
        elif w['how'] == 'grip':
            q, c = s.m(d, 'start')
            r, e = s.m(d, 'direction')
            g, f = s.m(d, 'in position')
            if p:
                r.out[(e - 1) % 8] = abs(p[1]) > abs(p[0])
                q.out[(c - 1) % 8] = (
                    s.now - p[2] > 0.05
                )  # direction first: shut when the fingers leave their open place at 0. Then start
                if s.now - p[2] > max(p[3], 0.3) and g.di[(f - 1) % 8]:
                    st['v'] = p[1]
                    st['plan'] = None
                    q.out[(c - 1) % 8] = False
                    s.done_at[d] = s.now

    # --- what runtime.py asks for ---
    def torque(s, k, on):
        if s.servo(k):
            s.chain.torque(k, on)

    def enabled(s, k):
        return s.chain.enabled(k) if s.servo(k) else s.safe_in() and not s.error(k)

    def brake(s, k, open_):
        if s.servo(k):
            s.chain.brake(k, open_)

    def brake_set(s, k):
        return s.chain.brake_set(k) if s.servo(k) else True  # screws and worms hold by themselves

    def follow(s, k, way, i, per):
        s.chain.follow(k, way, i, per)
        s.done_at[k] = 9e9

    def move(s, k, z, sec, dist, ramp=None):
        if s.servo(k):
            s.chain.move(k, z, sec, dist, ramp)
            s.done_at[k] = 9e9
        elif k in s.small:
            s.state[k]['plan'] = (
                s._pos(k) if s.small[k]['how'] != 'follow' else s.state[k]['target'],
                z,
                s.now,
                max(sec, 0.05),
            )
            s.state[k]['goal'] = None
            s.done_at[k] = 9e9
        elif k in s.hand:
            s.hand[k]['ask'] = z

    def turned(s, k):
        h = s.hand[k]
        if h['ask'] is not None:
            h.update(at=h['ask'], ask=None)

    def halt(s, k, *sec):
        (
            s.chain.halt(k, *sec)
            if s.servo(k)
            else s.state[k].update(plan=None) if k in s.small else s.hand[k].update(ask=None)
        )

    def standstill(s, k):
        """Not moving, and every sensor of the machine has been read since."""
        if k in s.hand:
            return s.hand[k]['ask'] is None
        if s.servo(k):
            if s.chain.moving(k):
                return False
            if s.done_at[k] == 9e9:
                s.done_at[k] = s.now
        elif k in s.small:
            if s.state[k]['plan']:
                return False
            if s.done_at[k] == 9e9:
                s.done_at[k] = s.now
        m = k.split('/')[0] if not s.servo(k) else s.owner(k)
        return all(q.seen > s.done_at[k] for q in s.by[m])

    def owner(s, k):
        if not hasattr(s, '_own'):
            s._own = {d: m for m, c in s.cfg['machines'].items() for a in c['axes'].values() for d in a['drives']}
        return s._own[k]

    def position(s, k):
        return s.chain.position(k) if s.servo(k) else s._pos(k) if k in s.small else s.hand[k]['at']

    def demand(s, k):
        return s.chain.demand(k) if s.servo(k) else s._pos(k) if k in s.small else s.hand[k]['at']

    def clear(s, k):
        if s.servo(k):
            s.chain.clear(k)

    def error(s, k):
        e = s.chain.error(k) if s.servo(k) else ''
        return e or next((q.lost for q in s.by[s.owner(k)] if q.lost), '')

    def write(s, a, v):
        m, sl, c = a
        q = s.mod[m, 'A' if m == 'N02' else '', str(sl)]
        i = c - 9 if q.kind == 'DIO8' else c - 1
        if v == 'pulse':
            q.pulse.append(i)
        else:
            q.out[i] = v == 'on'

    def dial(s, a, mA):
        """Current of an analog output: the speed asked of a spindle."""
        m, sl, c = a
        s.mod[m, '', str(sl)].mA[c - 1] = mA

    def level(s, a):
        m, sl, c = a
        return s.mod[m, '', str(sl)].an[c - 1]

    def temp(s, a):
        """Degrees C. Zero and scale were found in ice water and in warm water, see registers.py."""
        m, sl, c = a
        q = s.mod[m, '', str(sl)]
        return (q.val[c - 1] - q.map['zero'][c - 1]) / q.map['one'][c - 1] * q.map['unit']

    def read(s, a):
        m, sl, c = a
        q = s.mod.get((m, 'A' if m == 'N02' else '', sl))
        return bool(q and q.di[(int(c) - 1) % 8])


if __name__ == '__main__':
    T = addresses()
    n = C.Counter(r['line'] for r in T)
    print(
        'modules',
        len(T),
        'on',
        len(n),
        'lines',
        dict(n),
        '| register numbers still to come from the maker',
        dict(C.Counter(r['module'] for r in T if r['module'] not in KNOWN)),
    )
