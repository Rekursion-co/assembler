"""The program of the four cells, the axis cell and its lift against simulated hardware (simcell.py): every kind of job, the played places, stops at random moments and the way back, planted faults.

python test_cells.py               the default, with three processes: 45 minutes on a busy computer
python test_cells.py --long        every played list, every fault, 60 stops for each cell
python test_cells.py Gauge         one cell, with one line for each fault

What this cannot see: whether real switches, drives and glue behave like the simulated ones. Nothing here has moved a motor.
"""

import copy, csv, json, math, multiprocessing, pathlib, random, re, sys, tempfile, time, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import build_cells, cellbench, cells, jobs, lie, longbed, panel, runtime as R, shop, simcell, torque, trays
import workers

DT = 0.05
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
SMALL = dict(
    sheets=2, high=0.73, turns=1, grind_bore=8, grind_rotor=8, cups=2, foils=1, cup_high=0.365, rotor_high=0.83
)
NC = """(TEST PLATE)
(OUTLINE, BLOCK 100 X 60 X 20)
G17 G21 G40 G49 G80 G90
(T1 MILL 10 E10)
T1 M6
S9000 M3
G0 G54 X-20. Y-20.
G43 H1 Z10. M8
G0 Z5.
G0 X-5.5 Y0
G0 Z0.5
G1 Z-2. F900
G1 X105.5 F2000
G1 Y65.5
G1 X-5.5
G1 Y0
G0 Z5.
G0 X30 Y30
G1 Z0 F900
G3 X30 Y30 I8. J0 Z-4
G3 X30 Y30 I8. J0
G0 Z5.
(T2 DRILL 3.3 D3.3)
T2 M6
S8000 M3
G0 X10 Y10
G0 Z2
G1 Z-20 F600
G0 Z2
M30
"""


_order = cells.Unit.order


def told(s, r, new):
    """The orders of a unit are written down, so that a fault can be planted just before the first one that has to notice it."""
    if new and getattr(s.bus, 'told', None):
        s.bus.told(s, r)
    return _order(s, r, new)


def fresh(s, memo):
    """The records of a copied machine: the last line of each unit is all that a new start needs."""
    j = R.Journal(None)
    j.mem = copy.deepcopy(s.mem)
    return j


cells.Unit.order = told
R.Journal.__deepcopy__ = fresh


# --- the played places, read from moves.csv and not through the generator ---
def places(cell):
    """List -> places of all driven axes after each row, from home."""
    p = H.parent / cell / 'data'
    home = {r['axis']: float(r['home']) for r in rd(p / 'axes.csv')}
    unit = {r['axis']: r['unit'] for r in rd(H / 'cells/axes.csv') if r['cell'] == cell and r['how'] == 'drive'}
    out, at = {}, {}
    for r in rd(p / 'moves.csv') if cell != 'Axis' else [r | dict(motor=n) for n, _, _, L, _ in build_cells._trays() for r in L]:  # fmt: skip
        L = out.setdefault(r['motor'], [])
        if not L:
            at = dict.fromkeys((f'{u}/{n}' for n, u in unit.items()), 0.0)
        for k, v in (q.split('=') for q in r['to'].split(';') if q):
            if k in unit:
                at[f'{unit[k]}/{k}'] = float(v) - home[k]
        L.append(dict(at))
    if cell == 'Axis':  # the same tray in the other place: the table goes 310 mm further, but not when it fetches a bit
        for n, _, _, L, _ in build_cells._trays():
            if n.startswith('tray of'):
                continue
            x, two = 0.0, []
            for r, at in zip(L, out[n]):
                if 'X=' in r['to']:
                    x = 0.0 if r['what'] in build_cells.fixed() else 310.0
                two.append(at | {'Axis/X': at['Axis/X'] - x})
            out[f'{n}, place 2'] = two
    return out


def same(m, a, b, wide=0.0, slots=1):
    """slots: the list shows one tooth, the job winds all of them, so the winder may stand at any slot."""
    for n, z in a.items():
        q = m.cfg['axes'].get(n)
        if q is None:  # the motor of an axis that is not plugged in any more
            continue
        if q.get('feed') or q.get('turns') == 'free':
            continue
        d = z - b[n]
        whole = 360.0 / slots if n == 'wind/Wind C' else 360.0
        near = max(
            q['creep'], q['inpos'] if q['kind'] == 'small' else 0.0
        )  # a small actuator that loses its power this near counts as in place, and nobody moves it again
        if abs(math.remainder(d, whole) if q.get('round') or whole < 360 else d) > near + 0.06 + wide:
            return False
    return True


class Rig:
    """A cell with its person and its list, and a record of all places at which a unit has finished a move. The places come from the drives, not from the program."""

    def __init__(s, cell, tray=1, seed=1):
        s.P, s.B, s.K, s.man = simcell.world([cell] if isinstance(cell, str) else cell, seed=seed)
        s.name = cell if isinstance(cell, str) else cell[0]
        s.cell, s.w = s.K[s.name], s.B.w[s.name]
        s.w.tray, s.w.trays = tray, [tray] * 4
        s.dt = DT
        s.S = shop.shop(s.cell)
        s.S.care.rest()  # looks at fixed intervals have a test of their own
        if s.name == 'Axis':
            m = s.S.unit()
            m.homes = s.w.own.homes(s.cell.q['work'])  # a person has looked at the first axis of each kind
            if tray == 2:  # a finished tray lies in the first place and goes out when the next one has come
                m.lying, s.w.own.trays[1] = {'1': [99, 'a finished tray']}, True
        s.seen, s.last, s.used, s.moves = [], {}, [], []
        s.watch()
        simcell.up(s.P, s.B, DT)

    def watch(s):
        s.B.told = lambda m, r: s.used.append((s.B.now, m.unit, r['do'], r.get('what', ''), r))

    def add(s, name, spec):
        return s.S.add(name, spec)

    def tick(s, dt=None):
        dt = dt or s.dt
        s.P.tick(dt)
        s.S.tick(dt)
        s.man.tick(s.cell)
        for m in s.cell.m.values():
            k = m.job, m.k
            old = s.last.get(m.unit)
            if m.moving and old != (k, 'moves'):
                s.moves += [(s.B.now, n) for n in m.moving]
                s.last[m.unit] = k, 'moves'
            elif old and old[1] == 'moves' and k != old[0]:
                s.last[m.unit] = k, ''
                at = {n: s.B.d[a['drives'][0]]['p'] / a['per_mm'] for n, a in m.cfg['axes'].items()}
                s.seen.append((m.unit, old[0][0], old[0][1], at))

    def run(s, most=6000.0, until=None):
        """'' when the list is finished, or what is wrong."""
        t = s.B.now
        while s.S.run() or s.S.home or s.S.going and s.S.next():
            s.tick()
            if until and until():
                return ''
            bad = s.bad()
            if bad:
                return bad
            if s.S.said:
                return s.S.said
            if s.name == 'Axis':  # what is wrong with an axis stands at its job, and the cell goes on
                r = next((r for r in s.S.L if r['state'] == 'look'), None)
                if r:
                    return r['why']
            if s.B.now - t > most:
                return f'not finished after {most:.0f} s: ' + '; '.join(
                    f'{m.name} {m.words()}' for m in s.cell.m.values() if m.job
                )
        return ''

    def bad(s):
        """The sentence of the first unit that stopped by itself, or what the machine did that would have spoiled something."""
        for m in s.cell.m.values():
            if m.state in ('FAULT', 'NEED_PERSON') and (m.latch or m.fault) or m.latch:
                return f'{m.name}: {m.words()[1] if m.state in ("FAULT", "NEED_PERSON") else cells.advice(m.latch)}'  # fmt: skip
        return s.w.harm

    def out(s):
        """The whole computer goes out at once, also in the middle of a move: the drives hear nothing any more and stop where they are."""
        for d in s.B.d.values():
            d['plan'] = None
        s.w.mains = False

    def anew(s, L=None):
        """The program was ended and is started again. It knows only what stands in its files. The machine stands where it is. L: the list as it stood in its file."""
        cfg = cells.config([s.name], s.P.m[next(iter(s.P.m))].short)
        d = pathlib.Path(tempfile.mkdtemp(prefix='cells-'))
        j = d / 'records'
        j.write_text(''.join(json.dumps(r) + '\n' for r in s.P.j.mem.values()), encoding='utf-8', newline='\n')
        L = json.loads(json.dumps(s.S.L)) if L is None else L
        s.w.modules_start()
        s.B.cfg = cfg
        s.P = simcell.Plant(cfg, s.B, j)
        simcell.join(s.P, s.B)
        coil, wire, s.cell = s.cell.coil, s.cell.wire, cells.Cell(s.name, s.P)
        s.cell.coil, s.cell.wire = coil, wire  # the list of jobs has written it down at once
        s.K = {s.name: s.cell}
        simcell.beside(s.B, s.K)
        s.man.plant = s.P
        old, s.S = s.S, shop.shop(s.cell)
        s.S.L, s.S.going, s.S.care.last = L, old.going, old.care.last
        s.S.found()
        s.last = {}

    def go_on(s, most=120.0):
        """A person resets, looks at the axes that the page names, starts and presses Go on."""
        t = s.B.now
        while s.B.now - t < most:
            for m in s.cell.m.values():
                if m.state in ('SAFE_OFF', 'FAULT', 'NEED_PERSON'):
                    s.w.shut = s.w.ok = s.w.mains = True
                    m.reset = m.reset or m.wish <= 0
                elif m.state == 'STANDBY':
                    m.start = True
                elif m.state == 'READY':
                    for n in list(m.check):  # an honest person: measures first
                        if m.stray:
                            assert m.seen(n) or n not in m.stray, f'{n}: a place that nobody knows was confirmed'
                            continue
                        off = s.off(m, n)
                        if abs(off) > 0.5:
                            raise RuntimeError(f'{n} stands {off:.2f} beside the place that the page asks for')
                        m.seen(n)
                    if any(q.stray for q in s.cell.m.values()):
                        return (
                            'stray' if all(q.state == 'READY' for q in s.cell.m.values()) else s.tick() or s.go_on(most)
                        )
                    if m.hold:
                        m.go_on()
            s.tick()
            if all(m.state in ('RUN', 'READY') and not m.hold and not m.check for m in s.cell.m.values()):
                return True
        return False

    def off(s, m, n):
        """How far an axis really stands from where the program believes it to be."""
        a = m.cfg['axes'][n]
        by = s.B.d[a['drives'][0]]['p'] / a['per_mm'] - m.goal[n]
        return (by + 180) % 360 - 180 if a.get('round') else by

    def rescue(s):
        """What the page asks for when nobody knows where an axis stands: drop the job, take the pieces out, bring the axes home in hand mode. '' or what went wrong."""
        lost = [m for m in s.cell.m.values() if m.stray]
        why = s.S.drop() if s.S.run() else ''
        nr = s.S.home and s.S.home['nr']
        # a unit in the work of another motor is not sent home. On hold it stands still until Go on. by_hand() finishes these motors afterwards.
        # Only a unit at an unknown place is brought home in any case, whatever it was doing
        other = [u for u, m in s.cell.m.items() if u != 'hall' and m not in lost and m.job and (m.spec or {}).get('nr') not in (None, nr)]  # fmt: skip
        waits = {u: dict(s.cell.m[u].goal) for u in other if s.cell.m[u].hold}
        t = s.B.now
        while not why and s.S.home and not s.S.home['asked']:
            if 'Press Go on: it lays it' in s.S.words():
                h = s.cell.m['hand']
                [h.seen(n) for n in list(h.check) if abs(s.off(h, n)) < 0.5]
                why = h.go_on()
                waits.pop('hand', None)
            s.tick()
            if s.B.now - t > 600:
                return 'nobody was asked to take the pieces out'
        for m in s.cell.m.values():
            [m.seen(n) for n in list(m.check) if abs(s.off(m, n)) < 0.5]
        for m in lost:
            why = why or m.by_hand(True)
            todo = list(m.cfg['axes'])
            while todo:
                n = todo.pop(0)
                a = m.cfg['axes'][n]
                if a.get('turns') == 'free' or a.get('feed'):
                    continue
                if (
                    first := m.before(n)
                ) and first in todo:  # the page names the axis that has to go home before this one
                    if not m.jog(n, 1.0).startswith('First bring'):
                        return f'{n} moves in hand mode while {first} is out'
                    todo.append(n)
                    continue
                while not why:  # the person looks at the mark, not at the number on the page
                    z = s.B.d[a['drives'][0]]['p'] / a['per_mm']
                    z = (z + 180) % 360 - 180 if a.get('round') else z
                    if abs(z) < 0.05:
                        break
                    why = m.jog(n, max(-10.0, min(10.0, -z)))
                    while not why and (m.job or m.moving or m.state != 'READY'):
                        s.tick()
                        why = s.bad()
                why = why or m.at_home(n) or ''
            why = why or m.by_hand(False)
        if why:
            return why
        while s.S.home or any(m.job and not m.hold and m.unit != 'hall' for m in s.cell.m.values()):
            s.tick()
            if s.bad() or s.B.now - t > 3000:
                return s.bad() or 'does not get home: ' + s.S.said
        moved = [u for u, at in waits.items() if s.cell.m[u].goal != at or not s.cell.m[u].hold]
        if moved:
            return f'in the work of another motor and yet not left alone: {moved}'
        far = [n for u, m in s.cell.m.items() if u not in other and not s.S.stays(m) for n, a in m.cfg['axes'].items() if a.get('turns') != 'free' and not a.get('feed') and abs(s.off(m, n) + (0 if a.get('round') else m.goal[n])) > 0.5]  # fmt: skip
        return f'not at home: {far}' if far else ''


# --- kinds of jobs ---
LONG = [15, 700, 1379, 1384, 2000, 2745]  # holes along a bar of 2,760 mm, two of them close to its middle


def folder():
    d = pathlib.Path(tempfile.mkdtemp(prefix='cells-'))
    (d / 'plate.txt').write_text(NC, encoding='utf-8')  # made up here: real programs are held back, finding F04
    (d / 'block.txt').write_text(NC.replace('X 20)', 'X 40)'), encoding='utf-8')
    for end, holes in (('xn', [(20, 10), (60, 30)]), ('xp', [(40, 20)])):  # both ends of a bar of 80 x 40 mm
        tool = lambda n, kind, size, c, z, rpm: f'(T{n} {kind} {size} {c})\nT{n} M6\nS{rpm} M3\nG0 G54 X{holes[0][0]}. Y{holes[0][1]}.\nG43 H{n} Z10. M8\n' + ''.join(f'G98 G81 X{x}. Y{y}. Z{z} R2. F229\n' for x, y in holes) + 'G80\nM9\nG0 Z50. M5\n'  # noqa: B023, E731  # fmt: skip
        two = tool(1, 'CHAMFER', 6, 'HC', -1, 3183) + tool(2, 'DRILL', 4.2, 'H4.2', -20, 4547)
        text = '(BAR)\n(HOLES, BLOCK 80 X 40 X 400)\nG17 G21 G40 G49 G80 G90 G94\n' + two + 'G91 G28 Z0\nM30\n'
        (d / f'bar_{end}.txt').write_text(text, encoding='utf-8')
        (d / f'deep_{end}.txt').write_text(text.replace('Z-20', 'Z-35'), encoding='utf-8')
        (d / f'other_{end}.txt').write_text(text.replace('H4.2', 'H2.5').replace('DRILL 4.2', 'DRILL 2.5').replace('Z-20', 'Z-15'), encoding='utf-8')  # fmt: skip
    # a part that a turntable turns between the cuts
    cut = lambda x: f'M21\nG0 X{x}. Y5.\nG0 Z0.5\nG1 Z-3. F500\nG1 Y20. F1500\nG1 Z10. F2000\n'  # noqa: E731
    text = '(RING)\n(HOLES, BLOCK 100 X 60 X 40)\nG17 G21 G40 G49 G80 G90 G94\n(T1 MILL 10 E10)\nT1 M6\nS9000 M3\nG0 G54 X50. Y5.\nG43 H1 Z10. M8\n' + cut(50) + cut(50) + cut(70) + 'G0 Z50. M5\n(T2 DRILL 3.3 D3.3)\nT2 M6\nS8000 M3\nG0 G54 X20. Y20.\nG43 H2 Z10. M8\n' + 'M21\nG98 G81 X20. Y20. Z-8. R2. F229\n' * 3 + 'M21\nG80\nG0 Z50. M5\nG91 G28 Z0\nM30\n'  # fmt: skip
    (d / 'ring.txt').write_text(text, encoding='utf-8')
    (d / 'early.txt').write_text(text.replace('M8\nM21\n', 'M8\n', 1), encoding='utf-8')
    (d / 'low.txt').write_text(text.replace('G1 Z10. F2000\nM21', 'M21', 1), encoding='utf-8')
    holes = ''.join(f'G98 G81 X{x}. Y16. Z-8. R2. F229\n' for x in LONG)
    (d / 'long.txt').write_text(f'(LONG BAR)\n(HOLES, BLOCK 2760 X 32 X 40)\nG17 G21 G40 G49 G80 G90 G94\n(T1 DRILL 3.3 D3.3)\nT1 M6\nS9000 M3\nG0 G54 X{LONG[0]}. Y16.\nG43 H1 Z10. M8\n{holes}G80\nM9\nG0 Z50. M5\nG91 G28 Z0\nM30\n', encoding='utf-8')  # fmt: skip
    return d


def hardest(q):
    """Lists of turned parts, the ones with the most fits, tools and ways first."""
    ops = lambda p: [o for s in p['sides'] for o in s['ops']]
    rank = lambda n: (sum(bool(o.get('fit')) for o in ops(q['turned'][n])), len(ops(q['turned'][n])), len(q['turned'][n]['check']))  # fmt: skip
    return sorted(q['turned'], key=rank, reverse=True)


def bar(q, name):
    """One turned part: (name, job, tray)."""
    par = next((w[2] for w in q['work'] if w[1] == name), None)
    if par is None:  # no part of the first line has this list
        par = dict(metal='steel' if ' steel ' in q['turned'][name]['sides'][0]['ask'] else 'alu')
    return name, dict(list=name, par=par), 1 if par['metal'] == 'steel' else 2


def plates(d, **more):
    """A pallet with two plates of 100 x 60 x 20, the second one turned, and what the probe needs of them, as cells/Mill.json has it for a real pallet."""
    return dict(name='pallet 1', cutters=['P', 'E10', 'D3.3'], order=['P', 'E10', 'D3.3'], programs=['plate.txt@20,20', 'plate.txt@200,30,90'], thicker=[0.0, 0.0], touch=['30:6:0;30:6:0;50:6:0;50:6:0;50:30;0'] * 2, nc=d) | more  # fmt: skip


def blanks(d, **more):
    """A load of the long mill: a blank with its long side across the bed, one along it, and one on a pallet of the mill cell."""
    at = ['block.txt@100,20,100,60', 'block.txt@300,1500,60,100', 'block.txt@10,10@250,800,340,400']
    return dict(metal='alu', load='load 1', stops=1, cutters=['P', 'E10', 'D3.3'], order=['P', 'E10', 'D3.3'], programs=at, thicker=[0.0] * 3, touch=['30:6:0;30:6:0;50:6:0;50:6:0;50:30;0'] * 3, nc=d) | more  # fmt: skip


def ring(d, name='ring.txt', **more):
    """The same load, and a turntable with a control of its own holds its first blank. It has to turn seven times."""
    return blanks(d, programs=[f'{name}@100,20,100,60', *blanks(d)['programs'][1:]]) | more


def tips(d, **more):
    """A load of the long mill whose bars get holes in their ends: one in both, one only in the end behind. They lie on second strips."""
    at = ['bar_xn.txt+bar_xp.txt@100,300,80,400', 'bar_xn.txt@400,300,80,400']
    end = '5:5:0;5:5:0;40:5:0;;40:5|35:5:0;35:5:0;;40:5:0;40:35'  # near the side that looks up
    return dict(metal='alu', load='load 1', stands='end', up=90.0, stops=0, cutters=['P'], order=['P'], programs=at, thicker=[0.0] * 2, touch=[f'{end}+{end}', end], nc=d) | more  # fmt: skip


def kinds(cell, long):
    """(name, spec, tray): every kind of job of a cell."""
    q = cells.load(cell)
    if cell == 'Gauge':
        L = q['played'] if long else ['bearing block', 'plate with the master rings', 'smallest part']
        return [(l, dict(list=l, par=dict(metal='alu')), 1) for l in L] + [
            ('steel', dict(list=L[0], par=dict(metal='steel')), 2)
        ]
    if cell == 'Lift':
        return [(w[2]['trip'], dict(list=w[1], par=w[2]), 1) for w in q['work']]
    if cell == 'Axis':  # one tray of each sort, or every kind of tray that the line needs, by turns in both places
        out, seen = [], set()
        for w in q['work']:
            sort = w[1] if long else ' '.join(re.split(r' \d+ mm', w[1]))
            if sort not in seen:
                seen.add(sort)
                out.append((w[1], dict(list=w[1], par=w[2]), 1 + len(out) % 2))
        return out
    if cell == 'Lathe':
        L = q['played'] if long else ['longest screw', 'short part, thick', 'ways of the shortest unit']
        real = {}
        for name, key, par, *_ in q['work']:
            if par.get('passes') and key not in q['played']:
                real.setdefault(key.split()[0], (f'real {key}', dict(list=key, par=par | dict(passes=6)), 1))
        return [(l, dict(list=l, par=dict(metal='alu' if l.startswith('short part') else 'steel')), 2 if l.startswith('short part') else 1) for l in L] + list(real.values()) + [bar(q, n) for n in hardest(q)[: None if long else 5]]  # fmt: skip
    if (
        cell == 'LongMill'
    ):  # every cutter over each height of blanks, and with programs: one blank as drawn, one turned, one on a pallet of the mill cell
        out, d = [], str(folder())
        for h in longbed.heights(q):
            B = list(longbed.blocks(q, f'bed at {h} mm')['tool'])
            # brush and probe alone are not played at every height. The machine refuses them there, and bedways.py runs each real load
            dry = lambda c, h=h: dict(list=f'bed at {h} mm', par=dict(metal='steel', rpm=6000, dry=True, cutters=[c], programs=[]))  # fmt: skip
            B = [c for c in B if c not in ('B', 'P') or not cells.unplayed(q, 'LongMill', dry(c))[1]]
            few = [B[i : i + 16] for i in range(0, len(B), 16)] if long else [B[:3]] if h == 120 else []
            out += [(f'{h} mm, {len(c)} cutters', dict(list=f'bed at {h} mm', par=dict(metal='steel', rpm=6000, dry=True, cutters=c, programs=[])), 1) for c in few]  # fmt: skip
        # at each height, because the bridge comes back to the disc in another way over high blanks
        out += [(f'from programs at {h} mm', dict(list=f'bed at {h} mm', par=blanks(d)), 1) for h in longbed.heights(q)]
        out.append(('ends of bars', dict(list='ends at 130 mm', par=tips(d)), 1))
        out.append(('a part on a turntable', dict(list='bed at 60 mm', par=ring(d)), 1))
        return out
    if cell == 'Mill':
        B = list(jobs.blocks(q)['tool'])
        d = str(folder())
        out = [('from programs', dict(list='mill', pieces=1, par=dict(metal='alu', pallets=[plates(d)])), 1)]
        few = [B[:16], B[16:], ['E10', 'P']] if long else [['E10', 'D8'], ['T4'], ['P', 'H10X']]
        out.append(('every cutter' if long else 'three pallets', dict(list='mill', pieces=3, par=dict(metal='steel', rpm=6000, pallets=[dict(name=f'pallet {i}', dry=True, cutters=c) for i, c in enumerate(few)])), 2))  # fmt: skip
        return out
    L = q['played'] if long else ['M42B']
    par = {}
    for w in q['work']:
        par.setdefault(w[1], w[2])
    return [
        (l, dict(list=l, par=(par.get(l) or par[l.removesuffix('B')]) | SMALL if l != 'force block' else {}), 1)
        for l in L
    ]


def covered(rig, spec, P):
    """'' or the first played place that the drives did not reach in its order. In the motor cell each piece of the list keeps its order, the pieces of different units overlap."""
    q, name = rig.cell.q, spec['list']
    if q['cell'] == 'Axis':
        name = rig.S.unit().ended['spec']['list']  # it has chosen the place by itself
    if name in q.get('turned', ()):
        at = {n: 0.0 for u in q['units'].values() for n in u}
        P = {name: [at := at | r[3] for r in q['lists'][name]]}
    if name not in P:
        return ''
    slots = spec['par'].get('slots', 1)
    if q['cell'] == 'Motors':
        todo = [(c['unit'], c['a'], c['b'], f'0.{i} ') for i, c in enumerate(jobs.phases(q, name))]
    else:
        todo = [(u, 0, len(P[name]), '') for u in q['units']]
    for u, a, b, job in todo:
        m = rig.cell.m[u]
        only = lambda at: {n: z for n, z in at.items() if n in m.cfg['axes']}
        want = [only(P[name][k]) for k in range(a, b) if q['lists'][name][k][7] == u and q['lists'][name][k][3]]
        got = [at for v, j, _, at in rig.seen if v == u and j.startswith(job)]
        old, i = only(P[name][a - 1]) if a else dict.fromkeys(m.cfg['axes'], 0.0), 0
        for w in want:
            if same(m, w, old, 0.0, slots):
                continue
            while i < len(got) and not same(m, w, got[i], 0.0, slots):
                i += 1
            if i == len(got):
                return f'{m.name} never came to {w}'
            old = got[i]
            i += 1
    return ''


def runs(cell, long, only=None):
    """Every kind of job from start to end. Every played place is reached in its order, and the program never says that something is wrong."""
    out, P = [], places(cell)
    K = [k for k in kinds(cell, long) if only is None or k[0] == only]
    for name, spec, tray in K:
        rig = Rig(cell, tray)
        why = rig.add(name, spec)
        rig.S.going = True
        why = why or rig.run() or covered(rig, spec, P)
        n = rig.S.count()
        if not why and (n['done'] != spec.get('pieces', 1) or n['scrap'] or n['left']):
            why = f'counted {n}'
        out += [f'{cell}, {name}: {why}'] if why else []
    return len(K), out


# --- one long play with copies of the machine on the way ---
class Film:
    """A job from start to end, with a copy of everything at many moments, so that a fault or a stop can begin anywhere without playing the start again."""

    def __init__(s, cell, spec, tray, each, n=1):
        """n: so many of the same job in the list. The motor cell works on several at once."""
        s.cell, s.spec, s.n = cell, spec, n
        rig = Rig(cell, tray)
        for _ in range(n):
            rig.add('job', spec)
        rig.S.going = True
        s.at, last = [], -99.0
        s.turns, was = [], None  # moments at which the list changed
        while not s.at or rig.S.run() or rig.S.next():
            if rig.B.now - last >= each and not rig.cell.visit:
                rig.B.told = None
                s.at.append((rig.B.now, copy.deepcopy(rig)))
                rig.watch()
                last = rig.B.now
            t = rig.B.now
            rig.tick()
            now = [(r['state'], dict(r.get('chunks', {}))) for r in rig.S.L]
            if now != was:
                s.turns.append(t)
            was = now
            bad = rig.bad()
            if bad:
                raise RuntimeError(f'{cell}: {bad}')
        s.used, s.moves, s.seen, s.end = rig.used, rig.moves, rig.seen, rig.B.now
        n = rig.S.count()
        s.why = '' if n['done'] == s.n * spec.get('pieces', 1) else f'counted {n}'
        s.why = s.why or (covered(rig, spec, places(cell)) if s.n == 1 else '')

    def before(s, t):
        """A copy of the last moment before t."""
        rig = copy.deepcopy(max((q for q in s.at if q[0] < t), key=lambda q: q[0], default=s.at[0])[1])
        rig.used = []
        rig.watch()
        return rig


# --- stops on the way ---
def given(rig):
    """The axis cell gives a screw or a measurement that a stop has cut off to a person, and says so. Then the tool does not go there a second time."""
    return any(
        'The cell was stopped' in r.get('why', '') for m in rig.cell.m.values() for r in getattr(m, 'results', ())
    )


def strayed(film, rig):
    """'' when every unit went to the same places as without the stop. With several motors on the way a stop may change whose turn is next, so each step of each job is looked up by itself."""
    if film.n == 1:
        for u in rig.cell.m:
            a, b = ([q for q in x.seen if q[0] == u] for x in (film, rig))
            if {q[2] for q in a} == {0}:
                continue  # no move of this list is its own: it goes to its place before its next work
            for x, y in zip(a, b):
                if x[2] != y[2] or not same(rig.cell.m[u], x[3], y[3]):
                    return f'{u} went to another place after the stop, step {y[2]}'
        return ''
    at = {q[:3]: q[3] for q in film.seen}
    for q in rig.seen:
        if q[:3] in at and not same(rig.cell.m[q[0]], at[q[:3]], q[3]):
            return f'{q[0]} went to another place after the stop, job {q[1]} step {q[2]}'
    return ''


def by_hand(film, rig):
    """The way back when nobody knows where an axis stands. The other motors are finished afterwards as if nothing had happened."""
    started = len(rig.S.run())
    why = rig.rescue()
    if why or film.n == 1:
        return why
    rig.S.going = False
    why = ('' if rig.go_on() is True else 'does not go on') or rig.run(12000.0)
    c = rig.S.count()
    if (
        why or c['done'] + c['scrap'] < started or c['scrap'] > 2
    ):  # at most two units stand at a place that nobody knows
        return why or f'{started} motors were on the way, counted {c}'
    return ''


def stops(film, n, seed, when=None):
    """Stop, open hatch, power cut or a new start of the program at random moments, then the way back: the same places come afterwards in the same order. when: (from, to) in s, only there."""
    rng, bad = random.Random(seed), []
    kind = C.Counter()
    for i in range(n):
        t = rng.uniform(*rng.choice(when)) if when else rng.uniform(1.0, film.end - 2.0)
        rig = film.before(t)
        while rig.B.now < t:
            rig.tick()
        if rig.cell.visit:
            continue
        how = ('stop', 'hatch', 'mains', 'new start', 'all out')[i % 5]
        kind[how] += 1
        n0 = len(rig.seen)
        if how == 'stop':
            for m in rig.cell.m.values():
                m.stop = True
        elif how == 'hatch':
            rig.w.shut = False
        elif how == 'all out':
            rig.out()
            rig.anew()
        else:
            rig.w.mains = False
        for _ in range(int(rng.uniform(1.0, 4.0) / DT)):
            rig.tick()
        on = [k for k, q in rig.w.out.items() if q and rig.cell.q['signals'][k].get('stop') == 'off']
        if on:
            bad.append(f'{film.cell}, {how} at {t:.1f} s: still on: {on}')
        if how == 'new start':
            rig.anew()
        lost = [m for m in rig.cell.m.values() if m.hold and 'nobody knows' in m.hold]
        went = rig.go_on()
        if went == 'stray':
            why = by_hand(film, rig)
            bad += [f'{film.cell}, {how} at {t:.1f} s, way home: {why}'] if why else []
            kind['home by hand'] += 1
            continue
        if not went:
            bad.append(f'{film.cell}, {how} at {t:.1f} s: does not go on: ' + '; '.join(f'{m.name} {m.words()}' for m in rig.cell.m.values() if m.state != 'READY'))  # fmt: skip
            continue
        if lost:
            continue
        goal = n0 + 6
        why = rig.run(900.0, lambda: len(rig.seen) >= goal)
        if given(rig) or 'The cell was stopped' in why:
            kind['for a person'] += 1
            rig.run(3000.0)
            q = rig.S.L[0]
            if q['state'] != 'look' or 'stopped' not in q['why'] or rig.bad():
                bad.append(f"{film.cell}, {how} at {t:.1f} s: a piece of work was cut off, and the axis counts as {q['state']} {rig.bad()}")  # fmt: skip
            continue
        if why:
            bad.append(f'{film.cell}, {how} at {t:.1f} s: {why}')
            continue
        far = strayed(film, rig)
        bad += [f'{film.cell}, {how} at {t:.1f} s: {far}'] if far else []
    film.kinds = kind
    return sum(kind.values()) - kind['home by hand'] - kind['for a person'], bad


def edges(film, each=1):
    """The program ends exactly when a piece of work begins or ends: before the list has written it down, and after it. A unit writes first, then the list. Nothing may be left out and nothing done twice."""
    bad, n = [], 0
    for t in film.turns[::each]:
        for how in ('only the unit has written', 'both have written'):
            rig = film.before(t + 1e-6)
            while rig.B.now < t - 1e-6:
                rig.tick()
            if rig.cell.visit:
                continue
            n += 1
            n0, L = len(rig.seen), json.loads(json.dumps(rig.S.L))
            rig.tick()
            rig.out()
            rig.anew(L if how.startswith('only') else None)
            for _ in range(20):
                rig.tick()
            went = rig.go_on()
            if went == 'stray':
                why = by_hand(film, rig)
                bad += [f'{film.cell}, new start at {t:.2f} s, {how}, way home: {why}'] if why else []
                continue
            why = '' if went else 'does not go on'
            why = why or rig.run(1500.0, lambda: len(rig.seen) >= n0 + 6)
            for r in rig.S.L:
                if r['state'] in ('look', 'scrap', 'refused'):
                    why = why or f"{r['state']}: {r['why']}"
                why = why or next((q['why'] for q in r['results'] if not q['ok']), '')
            why = why or strayed(film, rig)
            if why:
                bad.append(f'{film.cell}, new start at {t:.2f} s, {how}: {why}')
    return n, bad


def alone(film):
    """While the axis cell takes a tray or brings one, the lift goes on by itself. It must not do so when something else has stopped it as well: not before a person has pressed Reset, Start and Go on."""
    bad, n = [], 0
    if film.cell != 'Lift':
        return n, bad
    for t0 in {round(t, 1) for t, _, do, *_ in film.used if do == 'pass'}:
        for how in ('stop', 'door', 'mains', 'emergency stop'):
            for after in (0.5, 2.0, 5.0, 9.0, 11.2, 12.0):
                rig = film.before(t0)
                while rig.B.now < t0 + after and rig.cell.handing or rig.B.now < t0:
                    rig.tick()
                if not rig.cell.handing:
                    continue
                n += 1
                at, m = rig.w.z('Lift/Axis lift'), rig.cell.m['Lift']
                rig.w.shut, rig.w.mains, m.stop = how not in ('door', 'emergency stop'), how != 'mains', how == 'stop'
                k = 0
                while k < 60 / DT and not (m.state == 'READY' and m.hold):
                    k += 1
                    rig.tick()
                    if k == int(
                        20 / DT
                    ):  # power again, but nobody has touched the page. The axis cell has long finished
                        rig.w.shut = rig.w.mains = rig.w.ok = True
                if abs(rig.w.z('Lift/Axis lift') - at) > 0.2:
                    bad.append(
                        f'Lift, {how} {after} s after it came to the axis cell: it goes on although nobody has said so'
                    )
    return n, bad


def pressed(film):
    """After a stop a force comes back only where the list still holds it. What has been released since is not pressed again: another tool may hang on that axis by now."""
    bad, n = [], 0
    for t, rig in film.at:
        for m in rig.cell.m.values():
            for r in (m.again_() or []) if m.job and m.cfg['moves'].get(m.job) else []:
                if r['do'] != 'press':
                    continue
                n += 1
                at = next(int(k) for k, L in m.cfg['recipe'][m.job].items() if any(q['do'] == 'press' and q['what'] == r['what'] for q in L))  # fmt: skip
                a, b = (m.planned(m.job, k).get(r['axis'], 0.0) for k in (at, m.k))
                if abs(a - b) > 0.01:
                    bad.append(
                        f'{film.cell} at {t:.0f} s: after a stop {m.name} would press on {r["what"]} at {b:.1f} mm, the list pressed at {a:.1f} mm'
                    )
    if (
        film.cell == 'Motors' and not n and not film.spec['list'].startswith(('force ', 'test '))
    ):  # there the press only touches and goes up again
        bad.append('Motors: the hot plate does not get its force back after a stop')
    return n, bad[:3]


def over(film):
    """Somebody stops the cell and takes a unit over in hand mode. The step that it was doing must never count as done."""
    bad = []
    for part in (0.3, 0.5, 0.7):
        rig = film.before(film.end * part)
        while rig.cell.visit or not any(m.job and m.k and m.unit != 'hall' for m in rig.cell.m.values()):
            rig.tick()
        for m in rig.cell.m.values():
            m.stop = True
        for _ in range(80):
            rig.tick()
        m = next(m for m in rig.cell.m.values() if m.job and m.unit != 'hall')
        r = rig.S.run()[0]
        had = dict(r.get('chunks', {}))
        why = m.by_hand(True)
        for _ in range(20):
            rig.tick()
        if why or r['state'] != 'scrap' or r.get('chunks', {}) != had:
            bad.append(
                f"{film.cell}, {m.unit} taken over by hand at {film.end * part:.0f} s: the job counts as {r['state']} {why}"
            )
    return bad


def full(kind):
    """A motor of the first line in its real size: all sheets, all turns, the whole time of grinding. The other tests use small ones."""
    rig = Rig('Motors')
    rig.add('full size', next(spec for _, spec, _ in shop.first_line(rig.cell.q) if spec['list'] == kind))
    rig.S.going = True
    why = rig.run(40000.0) or ('' if rig.S.count()['done'] == 1 else str(rig.S.count()))
    return [f'{kind} in its real size: {why}'] if why else []


def homing(cell, n, seed=3):
    """A stop, an open hatch or a power cut while the axes go over their home switches, one after the other. Afterwards each axis stands where the program believes it to be, and the machine goes on."""
    spec = FILM[cell][0][1]
    spec = spec() if callable(spec) else spec

    def fresh(t=None):
        rig = Rig(cell)
        rig.S.going = True
        rig.add('x', spec)
        if t:
            rig.run(900.0, until=lambda: rig.B.now >= t)
        return rig

    rig = fresh()
    busy = lambda: any(m.refs for m in rig.cell.m.values())  # noqa: E731
    rig.run(300.0, until=busy)
    a = rig.B.now
    rig.run(300.0, until=lambda: not busy())
    b, rng, bad = rig.B.now, random.Random(seed), []
    for i in range(n):
        t, how = rng.uniform(a, b), ('hatch', 'stop', 'mains')[i % 3]
        rig = fresh(t)
        if how == 'hatch':
            rig.w.shut = False
        elif how == 'mains':
            rig.w.mains = False
        else:
            for m in rig.cell.m.values():
                m.stop = True
        for _ in range(int(2.0 / DT)):
            rig.tick()
        went = rig.go_on()
        far = [f'{x} {rig.off(m, x):.2f}' for m in rig.cell.m.values() for x in m.cfg['axes'] if abs(rig.off(m, x)) > 0.05]  # fmt: skip
        if not went or far:
            bad.append(f'{cell}, {how} at {t:.2f} s, while an axis looks for its home switch: ' + ('does not go on: ' + '; '.join(m.name + ' ' + ' '.join(m.words()) for m in rig.cell.m.values()) if not went else 'beside its record: ' + ', '.join(far)))  # fmt: skip
    return n, bad


def drops(film, n, seed):
    """The job is dropped on the way: a person takes the pieces out, and the unit finds the way home over played places."""
    rng, bad, home = random.Random(seed), [], 0
    for i in range(n):
        t = rng.uniform(5.0, film.end - 5.0)
        rig = film.before(t)
        while rig.B.now < t:
            rig.tick()
        if rig.cell.visit or not rig.S.run():  # before the tank is full no job has begun, so there is nothing to drop
            continue
        for m in rig.cell.m.values():
            m.stop = True
        for _ in range(60):
            rig.tick()
        started = len(rig.S.run())
        why = rig.S.drop()
        rig.S.going = False
        for m in rig.cell.m.values():
            m.hold = ''
        why = why or ('' if rig.go_on() else 'does not get ready') or rig.run(900.0 if film.n == 1 else 12000.0)
        n_ = rig.S.count()
        if not why and (n_['scrap'] != 1 or n_['done'] < started - 1):
            why = f'one motor was dropped, {started} were on the way, counted {n_}'
        far = [n_ for m in rig.cell.m.values() for n_, z in m.goal.items() if abs(z) > 0.1 and not m.cfg['axes'][n_].get('turns') and not m.cfg['axes'][n_].get('feed')]  # fmt: skip
        far = (
            far if film.n == 1 else []
        )  # the other motors were finished, and after work a station may stand anywhere on its list
        if why and 'hand mode' in why:
            continue  # it says so and waits for a person
        home += 1
        if why or far:
            bad.append(f'{film.cell}, dropped at {t:.1f} s: {why or far}')
    return home, bad


# --- planted faults ---
# Faults that no sensor of the cells shows, and what shows them instead. Everything else has to be noticed. (cell or *, words of the name, why)
BLIND = [
    (
        'Lift',
        'Axis lift gap switch stuck at 1',
        'the steel nut still holds the slide, and once a year a person measures the gap, cells/care.csv',
    ),
    ('*', 'Work light has no effect', 'a person sees that it is dark'),
    ('*', 'Stack light .* has no effect', 'a person sees it, the page says the same'),
    ('Gauge', '(Puff|Cutter air) valve has no effect', 'the job master rings proves both at its start, every day'),
    ('Lathe', 'Coolant level stuck at 1', 'the flow switch stops the wheel, and once a month a person pushes it down'),
    ('.*Mill', 'Oil mist unit has no effect', 'a person looks once a week, cells/care.csv'),
    ('.*Mill', 'Filter thermostat stuck at 1', 'the thermometer beside it sees the same fire'),
    ('.*Mill', 'Air pressure stuck at 1', 'the switch behind the shuttle valve misses the air, or Tool released does'),
    ('Motors', 'a stator cools three times as slowly', 'a person holds a hand on it before the plug goes into its bore, cells/steps.csv'),  # fmt: skip
    ('Motors', 'Laser source ready stuck at 1', 'no beam cuts no sheet, and the lift of the stack finds none'),
    ('Motors', 'Laser source fault stuck at 0', 'no beam cuts no sheet, and the lift of the stack finds none'),
    ('Motors', 'Laser has mains stuck at 1', 'only the signal lies: the contactors open without the program'),
    ('Motors', 'Strip sensor stuck at 1', 'no strip gives no sheet, and the lift of the stack finds none'),
    (
        'Motors',
        '(Press|Oven) thermostat stuck at 1',
        'only the signal lies: the thermostat cuts the heat without the program',
    ),
    (
        'Motors',
        'Load cell shows 0 all the time',
        'a person pushes the arm once a month, cells/care.csv, and turns each motor by hand before its test',
    ),
    (
        'Motors',
        'Heaters are cut stuck at 0',
        'only the signal lies: the plates get cold, and their thermocouples show it',
    ),
]


TURNS = 'seat', 'screw', 'tighten', 'runin', 'play'  # orders of the axis cell that look at a signal all the time
ALSO = {  # another signal shows it, or the axis itself is named
    'Turret lock': ['Turret pin sensor'],
    'Tray motor 1 load': ['next to no torque', 'blocked'],
    'Tray motor 2 load': ['next to no torque', 'blocked'],
    'Laser source power': ['Stacker lift'],
    'Laser source beam': ['Stacker lift'],
    'Air dryer and valves cutting air': ['Stacker lift'],
    'Stacker magnet': ['Stacker lift'],
    'Stacker lift lag': ['Stacker lift'],
    'Hand drive lag': ['Runner finger'],
    'Contact drive lag': ['Test contacts'],
    'Cutter drive place out': ['Cutter drive place'],
    'Leak test puts': ['Leak test volts'],
    'Wire brake': ['Wire load cell'],
    'Puff valve': ['Air pressure'],
    'Cutter air valve': ['Air pressure'],
    'Air valves cone air': ['Blow air switch'],
}
ONLY = {  # jobs that show only what no other job shows: the names of the faults that are planted there
    ('Motors', 'force block'): '.*force block.*|the springs under .*|(Press|Join) spring switch.*',
    (
        'Motors',
        'test M20',
    ): 'the motor gives .*|the magnets are .*|a winding of another motor|the shaft of the motor .*|the rotor rubs',
    ('Gauge', 'plate with the master rings'): '(Puff|Cutter air) valve.*|Air pressure stuck at 1',
    ('LongMill', 'turntable'): 'Turntable (go|ready) .*',
}


def few(film):
    """The names of the faults that this job is there for, or None when it gets all of them."""
    turns = 'ring.txt' in str(film.spec['par'].get('programs'))  # its list is that of other loads
    return ONLY.get((film.cell, 'turntable' if turns else film.spec['list']))


LEFT = {(r['cell'], r['channel']) for r in rd(H / 'cells/left.csv')}


def plan(film):
    """Every fault that this cell can have: (name, how to plant it, when it has to be there, words of which one must be in the sentence)."""
    q, out = film.at[0][1].cell.q, []
    sig, w0 = q['signals'], film.at[0][1].w

    def first(n, wrong):
        """The first order that sees a value that does not fit. A guard counts from its beginning."""
        return next((t for t, _, do, what, r in film.used if (what == n or r.get('hard') == n) and do in ('prove', 'guard', 'within', 'squeeze', 'press', 'touch', 'length', 'meet', 'verdict', 'angle', 'least', *TURNS) and wrong(do, r)), None)  # fmt: skip

    def add(name, plant, t, *words):
        out.append((name, plant, t, words))

    stick = lambda n, v: lambda rig: rig.w.stuck.update({n: v})
    for n, s in sig.items():
        k = s['kind']
        if (film.cell, n) in LEFT:
            continue  # cells/left.csv says why no step uses it
        if n in ('Cell may run', 'Power is on', 'Cabinet thermometer'):
            continue
        if k in ('di', 'turns'):
            for v in (0, 1):
                t = first(
                    n,
                    lambda do, r: do in ('prove', 'guard')
                    and bool(r['want']) != bool(v)
                    or do in ('touch', 'press', 'length', 'meet')
                    and not v,
                )
                if (
                    t is None
                    and v == 0
                    and any(do == 'keep' and n in sig[what].get('proof', ()) for _, _, do, what, _ in film.used)
                ):
                    t = 0.0
                if t is None and ' code ' in n:
                    continue  # shows only with the other tray: tray() plants it
                add(f'{n} stuck at {v}', stick(n, ('pulses' if v else False) if k == 'turns' else bool(v)), t, n)
        elif k in ('ai', 'ib', 'current', 'lag', 'spindle'):
            band = lambda v: lambda do, r: do in ('within', 'guard') and not r.get('low', -9e9) <= v <= r.get('high', 9e9) or do in ('squeeze', 'touch') and v < r['low'] or do == 'squeeze' and r.get('high') is not None and v > r['high'] or do == 'verdict' and not r.get('low', -9e9) <= v <= r.get('high', r.get('value')) or do == 'least' and r['begin'] and v < r['low'] or do == 'angle' or do in TURNS  # fmt: skip
            for v in (0.0, s['full']):
                t = first(n, band(v))
                if t is None and not v and any(do == 'keep' and what == n for _, _, do, what, _ in film.used):
                    t = 0.0
                if t is None and k in ('spindle', 'lag') and v:
                    continue  # nobody turns it on in this job
                add(f'{n} shows {v:g} all the time', stick(n, v), t, n, *ALSO.get(n, ()))
            if k in ('ai', 'ib'):
                t = first(n, lambda do, r: True)
                add(f'{n}: wire broken', lambda rig, n=n: rig.w.wire.update({n: 0}), t, n)
        elif k == 'scale':
            t = next((t for t, _, do, what, r in film.used if do == 'touch' and r['axis'] == s['axis']), None)
            add(f'{n} gives no answer', stick(n, None), t, n)
            add(f'{n} stands still', stick(n, 41.7), t, n)
            add(f'{n}: its axis has slipped by 0.2 mm', lambda rig, a=s['axis']: rig.w.slid.update({a: 0.2}), t, n)
        elif k == 'camera':
            t = next((t for t, _, do, what, _ in film.used if what == n), None)
            add(f'{n} gives no picture', lambda rig, n=n: rig.w.dead.add(n), t, 'No picture')
        elif k == 'heat':
            add(
                f'{n}: wire broken',
                lambda rig, n=n: rig.w.wire.update({n.split()[0] + ' heater': 1}),
                5.0,
                n.split()[0] + ' heater',
            )
        elif k in ('do', 'dial'):
            t = 0.0 if any(do == 'keep' and what == n for _, _, do, what, _ in film.used) else next((t for t, _, do, what, r in film.used if what == n and do in ('put', 'dial') and r.get('v') != 'off' and r.get('value', 1)), None)  # fmt: skip
            see = [
                n,
                *ALSO.get(n, ()),
                *s.get('proof', ()),
                *(p for e, x in sig.items() if x.get('enable') == n for p in x.get('proof', ())),
            ]
            add(f'{n} has no effect', lambda rig, n=n: rig.w.dead.add(n), t, *see)
    # drives
    born = {}  # a unit goes over its home switches when it gets its first job
    for t, u, *_ in film.used:
        born.setdefault(u, max(0.0, t - 4.0 - 4.0 * len(q['units'][u])))
    axes = {n: a for u in q['units'].values() for n, a in u.items()}
    for n, a in axes.items():
        T = [t for t, x in film.moves if x == n]
        short = n.split('/')[1]
        if T:
            block = lambda rig, a=a: [rig.B.d[d].update(stuck=True) for d in a['drives']]
            add(f'{short} is blocked', block, T[0], short)
            fail = lambda rig, a=a: rig.B.d[a['drives'][0]].update(err='overload')
            add(f'the drive of {short} reports a fault', fail, T[-1], short, 'drive')
        if a.get('edge') is not None:
            add(
                f'the home switch of {short} is dead',
                lambda rig, n=n: rig.w.dead.add(f'{n} home'),
                born.get(n.split('/')[0], 0.0),
                short,
            )
        if len(a['drives']) > 1 and T:
            add(
                f'one of two drives of {short} is blocked',
                lambda rig, a=a: rig.B.d[a['drives'][1]].update(stuck=True),
                T[0],
                short,
            )
            much = a.get('apart', R.SIDES) + 0.05
            back = lambda rig, a=a, much=much: rig.B.d[a['drives'][1]].update(back=much * a['per_mm'])
            add(f'one of two motors of {short} stays {much:.2f} mm behind', back, T[0], 'sides are')
    # what is missing, broken or open
    at = lambda what: next((t for t, _, d, x, r in film.used if x == what and (d in ('prove', 'guard') and r.get('want') or d in ('squeeze', 'touch', 'length', 'meet', 'verdict') or d == 'within' and sig[what]['kind'] == 'ai')), None)  # fmt: skip
    gone = lambda *g: lambda rig: rig.w.gone.update(g)
    mean = dict(  # moments of the axis cell that no signal names
        probe=lambda do, r: do in ('trace', 'play'),
        presses=lambda do, r: do == 'least' and 'without a force' in r['say'],
        must=lambda do, r: do == 'seat' and r['must'],
        straight=lambda do, r: do == 'trace',
        runin=lambda do, r: do == 'runin',
    )
    soon = lambda k: next((t - 12.0 for t, _, do, _, r in film.used if mean[k](do, r)), None)
    for name, g, t, words in GONE[film.cell]:
        if name.endswith('for the other metal stays in') and film.spec['par'].get('metal') == 'alu':
            continue  # the bed begins with the set for aluminium, so nothing stays in
        add(
            name,
            gone(g),
            soon(t) if t in mean else at(t) if t in sig else film.end - 100.0 if t == 'last' else t,
            *words,
        )
    for n, s in sig.items():
        if s['kind'] in ('spindle', 'dial') and any(
            what == n and do == 'dial' and r['value'] for _, _, do, what, r in film.used
        ):
            t = next(t for t, _, do, what, r in film.used if what == n and do == 'dial' and r['value'])
            if s['kind'] == 'spindle':
                add(f'{n} is too slow', lambda rig, n=n: rig.w.slip.update({n: 0.6}), t, n)
                add(f'{n} runs too fast', lambda rig, n=n: rig.w.slip.update({n: 1.4}), t, n)
                add(f'{n} falls back while it works', lambda rig, n=n: rig.w.slip.update({n: 0.5}), t + 30.0, n)
    for i, f in enumerate((0.2, 0.5, 0.8)):
        add(
            f'a hatch opens, {i + 1}',
            lambda rig: setattr(rig.w, 'shut', False),
            film.end * f,
            'door' if film.cell == 'Lift' else 'hatch',
        )
        add(
            f'the mains fail, {i + 1}',
            lambda rig: setattr(rig.w, 'mains', False),
            film.end * f,
            'contactor',
            'safety controller',
        )
    for name, plant, t, words in MORE.get(film.cell, lambda f: [])(film):
        add(name, plant, t, *words)
    return out


GONE = dict(
    Axis=[
        ('no tray comes', 'tray', 0.0, ['did not catch the bar']),
        ('the hook does not go under the bar', 'hook', 0.0, ['did not catch the bar']),
        ('the tray stops before its place', 'crooked', 0.0, ['Tray sensor']),
        ('the tray slides too hard', 'hard', 0.0, ['Pull load']),
        ('the wheel of the shutter slips', 'shutter', 0.0, ['shutter is not wide open']),
        ('a part is not in its nest', 'part', 'Grip load', ['Grip load']),
        ('a part falls out of the jaws', 'lost', 'Grip load', ['Grip load']),
        ('a part sticks on its way', 'stick', 'Grip load', ['Y load']),
        ('the ball of the probe broke off', 'ball', 'probe', ['ball does not touch', 'does not come to the probe']),
        ('the bearings are too large for their hole', 'tight fit', 'presses', ['go in too hard']),
        ('the bearings are loose in their hole', 'loose fit', 'presses', ['without a force']),
        ('no bit stands in the rack', 'bit', 'must', ['No bit stands in the rack', 'socket for the lock nut']),
        ('the rail is not there', 'rail', 'straight', ['ball does not touch']),
        ('the motor in the tray is not plugged in', 'plug', 'runin', ['whether it is plugged in']),
        ('the home switch of the axis never comes', 'mark', 'runin', ['never came']),
    ],
    Lift=[
        ('no tray on the strips', 'tray', 0.0, ['tray']),
        ('the tray lies crooked', 'crooked', 'Axis lift tray sensor', ['tray']),
        ('a person leaves the tray on the strips', 'take', 'last', ['tray']),
        ('the bronze nut is worn', 'nut', 'Axis lift gap switch', ['bronze nut']),
        ('the axis cell shuts its shutter without the tray', 'pull', 0.0, ['why it was not taken']),
    ],
    Gauge=[
        ('the part is missing', 'part', 'Grip motor current', ['Grip', 'part']),
        ('the hose of the suction is off', 'hose', 'Suction switch', ['Suction switch']),
    ],
    Lathe=[
        ('the work is missing', 'part', 'Tail motor current', ['work', 'Tail']),
        ('the hose of the coolant is off', 'hose', 'Coolant flow', ['Coolant']),
        ('the hose of the second pump is off', 'hose', 'Coolant flow 2', ['Coolant']),
        ('the hose of the coolant of the tools is off', 'hose', 'Tool coolant flow', ['Tool coolant']),
        ('no coolant in the tank', 'coolant', 0.0, ['Coolant']),
    ],
    Mill=[
        ('the pallet is missing', 'pallet', 'Pallet sensor', ['Pallet', 'pallet']),
        ('the pallet lies crooked', 'crooked', 'Pallet seated', ['Pallet', 'pallet']),
        ('a cutter is not in its clip', 'tool', 'Tool held', ['Tool held']),
        ('a cutter broke', 'broken', 'Tool setter', ['setter']),
        ('fire in the filter', 'fire', 0.0, ['Filter thermostat', 'Filter thermometer']),
        ('no water for the spindle', 'water', 'Spindle water', ['Spindle water']),
        ('the hose of the suction is off', 'hose', 'Suction switch', ['Suction switch']),
    ],
    LongMill=[
        ('a cutter is not in its place', 'tool', 'Tool held', ['Tool held']),
        ('a cutter broke', 'broken', 'Tool setter', ['setter']),
        ('fire in the filter', 'fire', 0.0, ['Filter thermostat', 'Filter thermometer']),
        ('no water for the spindle', 'water', 'Spindle water', ['Spindle water']),
        ('the hose of the suction is off', 'hose', 'Suction switch', ['Suction switch']),
        *((f'chip tray {k} for the other metal stays in', f'tray {k}', 0.0, [f'Tray {k} code']) for k in (1, 2, 3, 4)),
        ('the chip bin for the other metal stays in', 'bin', 0.0, ['Bin code']),
    ],
    Motors=[
        ('no sheet under the magnet', 'sheet', 'Stacker lift lag', ['Stacker', 'sheet']),
        ('the strip is at its end', 'strip', 'Strip sensor', ['Strip sensor']),
        ('the laser has a fault', 'laser', 'Laser source ready', ['Laser source']),
        ('the leaf of the laser box stands open', 'leaf', 'Laser has mains', ['Laser has mains']),
        ('the laser head stands too high', 'flat', 'Laser head', ['Laser head']),
        ('the hand grips nothing', 'part', 'Hand drive lag', ['Hand drive lag']),
        ('the wire is torn', 'wire', 'Wire sensor', ['Wire sensor']),
        ('a screw is missing', 'screw', 'Driver motor current', ['Driver']),
    ],
)


def more_motors(film):
    used = lambda n, do: next(t for t, _, d, x, r in film.used if x == n and d in do)
    if film.spec['list'] == 'force block':
        out = []
        for k, where in (('Press', 'press'), ('Join', 'joining table')):
            t, n = used(f'{k} spring switch', ('press',)) - 6.0, [f'{k} spring switch']
            weak = lambda k, v: lambda rig: rig.w.soft.update({k: v})
            out += [
                (f'the springs under the {where} carry only half', weak(k, 0.5), t, n),
                (f'the springs under the {where} carry a third less', weak(k, 0.67), t, n),
                (f'the springs under the {where} have lost their load', weak(k, 0.0), t, n),
                (f'the force block carries only half under the {where}', weak('block', 0.5), t, n),
                (f'the force block is not under the {where}', lambda rig: rig.w.gone.add('stack'), t, n),
            ]
        return out
    leak = used('Leak test puts', ('put',))
    set_ = lambda k, v: lambda rig: setattr(rig.w, k, v)
    other_ = ['another voltage than a good one']
    weak = [
        ('the motor gives a fifth less torque', set_('strong', torque.LESS), leak, other_),
        ('the magnets are 15 % too weak', set_('strong', torque.WEAK), leak, other_),
        ('a winding of another motor', set_('strong', 1.2), leak, other_),
        ('the shaft of the motor is not coupled', lambda rig: rig.w.gone.add('torque'), leak, other_),
        ('the rotor rubs', set_('rubs', torque.RUB), leak, ['The motor is hard to turn']),
    ]
    if film.spec['list'].startswith('test '):
        return weak
    beam = used('Laser source beam', ('put',))

    def power(rig):
        """Somebody asks for 500 W in place of 300 W, although the tables of the cell do not allow it."""
        for m in rig.cell.m.values():
            for L in m.cfg['recipe'].values():
                for r in (r for q in L.values() for r in q if r['what'] == 'Laser source power' and r.get('value')):
                    r['value'] = 5.0

    def empty(rig):
        rig.w.stuck['Air pressure'] = 6.5

    def springs(k, where):
        # before the plate or the pin comes down, and the thickness while it is on its way
        t, n = used(f'{k} spring switch', ('press',)) - 6.0, [f'{k} spring switch']
        high = lambda mm: lambda rig: setattr(rig.w, 'thick', mm)
        soft = lambda v: lambda rig: rig.w.soft.update({k: v})
        out = [
            (f'something 2 mm high lies on the {where}', high(2.0), t, n),
            (f'the work on the {where} is 0.6 mm too low', high(-0.6), t, n),
            (f'nothing lies on the {where}', lambda rig: rig.w.gone.add('stack'), t, n),
            (f'the springs under the {where} have lost their load', soft(0.0), t, n),
        ]
        return out

    def typed(rig):
        """A stack in its real height: 27.2 mm. 71 sheets of 0.352 mm lie there, because somebody has typed 0.372."""
        r = rig.S.L[0]
        r['spec']['par']['high'], r['results'][0]['high'] = 27.2, round(71 * (0.372 + 0.0146), 3)
        rig.w.laid[0] = {i: 0.352 for i in range(71)}

    def freeze(rig):
        """The drives of the head get no new places any more and do not say so: no lag, no fault."""
        D, old = [rig.w.axis[a]['drives'][0] for a in ('cut/Cut X', 'cut/Cut Y')], rig.B.move

        def move(k, z, *a):
            old(k, z, *a)
            if k in D and rig.w.on('Laser source beam'):
                rig.B.d[k]['plan'] = ('go', rig.B.d[k]['dem'], rig.B.d[k]['dem'], rig.B.now, 500.0, None)

        rig.B.move = move

    # the last moment before the block gets its job, which has only waits
    cool = next(t for t, rig in film.at if rig.cell.m['cool'].job)

    def minute(rig):
        rig.S.L[0]['spec']['par']['cool_s'] = 60.0

    def at_once(rig):
        m = next(m for m in rig.cell.m.values() if m.unit == 'cool')
        m.q = m.q | dict(rules=[r for r in m.q['rules'] if r.get('name') not in (jobs.HOT, jobs.COOLS)])

    def soon(rig):
        rig.S.L[0]['spec']['par']['hot_s'] = 60.0

    return [
        (
            'the brake of the wire pulls twice as hard',
            lambda rig: rig.w.slip.update({'Wire brake': 2.0}),
            used('Wire brake', ('dial',)),
            ['Wire brake', 'Wire load cell'],
        ),
        (
            'the control wire of the brake is broken, it pulls with all it has',
            lambda rig: rig.w.slip.update({'Wire brake': 99.0}),
            used('Wire brake', ('dial',)),
            ['Wire brake', 'Wire load cell'],
        ),
        (
            'the brake of the wire pulls half as hard',
            lambda rig: rig.w.slip.update({'Wire brake': 0.5}),
            used('Wire brake', ('dial',)),
            ['Wire brake', 'Wire load cell'],
        ),
        (
            'the arm of the load cell sticks and passes on half',
            lambda rig: rig.w.gone.add('arm'),
            used('Wire brake', ('dial',)),
            ['Wire brake', 'Wire load cell'],
        ),
        ('a winding touches the stack a little', set_('leaky', 700.0), leak, ['The winding touches the stack']),
        ('a winding lies on the stack', set_('leaky', 0.001), leak, ['Leak test volts']),
        ('a pin of the leak test does not touch', set_('loose', True), leak, ['Leak test volts']),
        (
            'two wires of the leak test touch',
            lambda rig: rig.w.stuck.update({'Leak test volts': 27.7}),
            leak - 1,
            ['two of its wires'],
        ),
        *weak,
        ('only 6.5 bar before a cut', empty, used('Laser head', ('within',)), ['Less than 7 bar']),
        ('the air goes away during the cut', lambda rig: setattr(rig.w, 'leak', 2.0), beam, ['Air pressure']),
        ('the head stands still with the beam on', freeze, beam - 0.2, ['The laser is on but its head stands still']),
        ('the power of the laser is set too high', power, beam - 0.2, ['300 W']),
        ('the heater of the press is open', lambda rig: rig.w.dead.add('Press heater relay'), 45.0, ['Press heater']),
        (
            'the relay of the press heater sticks',
            lambda rig: rig.w.stuck.update({'Press heater relay': True}),
            film.end * 0.5,
            ['Press'],
        ),
        (
            'the relay of the oven heater sticks',
            lambda rig: rig.w.stuck.update({'Oven heater relay': True}),
            film.end * 0.5,
            ['Oven'],
        ),
        (
            'the sheet was typed 0.02 mm too thick',
            typed,
            used('Press spring switch', ('press',)) - 20.0,
            ['Press spring switch'],
        ),
        *springs('Press', 'press'),
        *springs('Join', 'joining table'),
        ('a job gives the hot stator one minute to cool', minute, cool, ['the stator comes from the oven']),
        ('the wait for the hot stator is not in the tables', at_once, cool, ['the wheel would touch a hot stator']),
        (
            'a job lets a person in after one minute beside the hot stator',
            soon,
            cool,
            ['a stator on the cooling block'],
        ),
        ('a stator cools three times as slowly', set_('lag', 3.0), cool, ['']),
    ]


def more_mill(film):
    n = [t for t, _, d, x, r in film.used if x == 'Air pressure' and d == 'prove']
    water = [t for t, _, d, x, r in film.used if x == 'Spindle water' and d == 'guard']
    low = lambda v: lambda rig: setattr(rig.w, 'air', lambda: v)

    def dry(rig):  # the pump stands during every change of cutter, and then the switch has to say so
        rig.w.stuck['Spindle water'] = True
        rig.w.gone.add('water')

    def blind(rig):
        rig.w.stuck['Air pressure'] = True
        rig.w.air = lambda: 0.0

    def fire(rig):
        rig.w.stuck['Filter thermostat'] = True
        rig.w.gone.add('fire')

    return [
        ('no air, and its switch stuck at 1', blind, n[1], ['Tool released', 'Tool held', 'Blow air switch']),
        ('a fire, and the thermostat stuck at 1', fire, n[1], ['Filter thermometer']),
        ('no water behind the first cutter, and its switch stuck at 1', dry, water[1] + 1.0, ['Spindle water']),
        ('the motor cell is switched off, no air at the start', low(0.0), 0.0, ['Air pressure']),
        ('too little air before a tool change', low(5.8), n[1], ['Air pressure']),
        *(tray('Bin code')(film) if film.cell == 'Mill' else pulled(film)),
    ]


def pulled(film):
    """Somebody pulls a chip tray or the bin of the long mill out while it works, or pushes one for the other metal in."""
    t = next(t for t, _, do, what, r in film.used if do == 'dial' and what == 'Spindle motor' and r['value']) + 3.0
    put = lambda k, v: lambda rig: rig.w.trays.__setitem__(k, v)
    mine = 1 if film.spec['par']['metal'] == 'alu' else 2
    return [
        ('chip tray 2 is pulled out while the mill works', put(1, 0), t, ['Tray 2 code']),
        ('chip tray 4 for the other metal comes in while the mill works', put(3, 3 - mine), t, ['Tray 4 code']),
        ('the chip bin is pulled out while the mill works', lambda rig: setattr(rig.w, 'tray', 0), t, ['Bin code']),
    ]


def other(rig):
    rig.w.tray = 2 if rig.w.tray == 1 else 1


def tray(n):
    """A code that always shows its tray is noticed as soon as the other tray stands in."""

    def both(film):
        nr = film.at[0][1].w.tray

        def lies(rig):
            rig.w.stuck[f'{n} {nr}'] = True
            other(rig)

        def dumb(rig):
            rig.w.stuck[f'{n} {3 - nr}'] = False
            other(rig)

        return [
            ('the wrong tray', other, 0.0, [n]),
            (f'the wrong tray, and {n} {nr} stuck at 1', lies, 0.0, [n]),
            (f'the wrong tray, and {n} {3 - nr} stuck at 0', dumb, 0.0, [n]),
        ]

    return both


def more_gauge(film):
    q, out = film.at[0][1].cell.q, tray('Cassette code')(film)
    on = [(t, r) for t, _, do, _, r in film.used if do == 'feel']
    down, side = (next(t for t, r in on if r['rest'] == v and t > 60) for v in (0.0, 0.4))
    late = [t for t, r in on if r['held']][0]  # from one side of a hole to the other
    turn = [t for t, _, do, *_ in film.used if do == 'angle']

    def fine(
        f,
    ):  # the board, the line and the program need some hundredths of a second, so a round of the test has to be shorter
        return lambda rig: (setattr(rig, 'dt', 0.01), f(rig))

    set_ = lambda k, v: fine(lambda rig: setattr(rig.w, k, v))

    def hangs(rig):
        """The board stops just when the axis has begun to move."""
        old, m = rig.w._probe, rig.cell.m['Gauge']

        def probe():
            old()
            if rig.w.frozen is None and m.moving and any(g['do'] == 'feel' for g in m.guards.values()):
                rig.w.freeze()

        rig.w._probe = probe

    closer = ['stands closer', 'comes down on the ball']
    return out + [
        ('a part stands 1 mm too close', set_('size', -1.0), side - 1, closer),
        ('a part stands 2.5 mm too close', set_('size', -2.5), side - 1, closer),
        ('a hole is 1 mm too small', set_('size', -1.0), late - 1, closer),
        ('a part hangs 1 mm too low over the ball', set_('hang', 1.0), down - 1, closer),
        ('a part comes down on the ball in the middle of the way', set_('hang', 10.0), down - 1, closer),
        ('the board of the probe hangs before a part comes', fine(lambda rig: rig.w.freeze()), down - 1, ['no new reading']),
        ('the board of the probe hangs while a part comes down', fine(hangs), down - 1, ['no new reading']),
        ('the board of the probe hangs while a part comes from the side', fine(hangs), side - 0.2, ['no new reading']),
        ('the wire of the probe breaks on the way', fine(lambda rig: rig.w.wire.update({'Probe body': 0})), side + 0.2, ['Probe body']),
        ('the wrist has slipped by 5 degrees before the first grip', set_('wrist', 5.0), turn[0] - 2, ['The wrist']),
        ('the wrist slips by 5 degrees before the pads', set_('wrist', -5.0), turn[-3], ['The wrist']),
        ('the coupling of Y slips by 0.3 mm', fine(lambda rig: rig.w.slid.update({'Gauge/Y': 0.3})), late - 1, ['Y scale']),
        ('the shelf shakes on and the ball does not come to rest', fine(shaken), side, ['come to rest']),
    ]  # fmt: skip


def shaken(rig):
    old = rig.w._probe

    def probe():
        old()
        rig.w.calm = rig.B.now

    rig.w._probe = probe


def more_lathe(film):
    out = tray('Tray code')(film)
    t, x = next(
        (
            (t, x)
            for t, _, do, x, r in film.used
            if x in ('Coolant flow', 'Tool coolant flow') and do == 'prove' and r['want']
        ),
        (None, None),
    )
    if t is not None:

        def dry(rig):
            rig.w.stuck['Coolant level'] = True
            rig.w.gone.add('coolant')

        out.append(('no coolant, and its level switch stuck at 1', dry, t, [x]))
    t = [t for t, _, do, x, r in film.used if do == 'typed' and not r['judge']]
    if not t:
        return out

    def recipe(change):
        def f(rig):
            m = rig.cell.m['Lathe']
            old = m.fit

            def fit(*a):
                old(*a)
                m.cfg['recipe'] = {j: {k: list(filter(change, L)) for k, L in q.items()} for j, q in m.cfg['recipe'].items()}  # fmt: skip

            m.fit = fit

        return f

    def misread(rig):
        old = rig.w.typed
        rig.w.typed = lambda m: old(m) + (0.05 if not m.number['judge'] else 0.0)

    def other_way(rig):
        m, old = rig.cell.m['Lathe'], cells.Unit.way
        m.way = lambda w: old(m, w) if not m.marks or not w['way'].get('zero') else cells.way_of(w['way'], m.marks[-1])

    def still(rig):
        old, D = rig.B.follow, rig.w.axis['Lathe/C']['drives']
        rig.B.follow = lambda k, *a: None if k in D else old(k, *a)

    return out + [
        ('the person reads 0.05 mm too much', misread, 0.0, ['good is']),
        ('the last cut is corrected the wrong way', other_way, 0.0, ['good is']),
        ('the list forgets the pump', recipe(lambda r: r['what'] not in ('Tool coolant pump', 'Tool coolant flow')), 0.0, ['cuts without coolant']),  # fmt: skip
        ('the list takes the measured size for nothing', recipe(lambda r: r['do'] != 'typed' or r['judge']), 0.0, ['good is']),  # fmt: skip
        ('the program forgets to turn the bar', still, 0.0, ['the bar does not turn']),
    ]


def more_lift(film):
    turn = [
        next(t for t, _, do, _, r in film.used if do == 'pass' and r['want'] == v) for v in (0, 1)
    ]  # it stands at the cell and offers its tray

    def early(rig):
        old = rig.w._axis_cell

        def step(dt):
            if rig.w.pull is not None:  # it is still at the tray before this one
                old(dt)
            elif rig.cell.offers():
                rig.w.strips = bool(rig.cell.offers()[1])

        rig.w._axis_cell = step

    def stays(rig):
        rig.w.gone.add('shutter')

    return [
        ('the tray falls off the strips on the way up', lambda rig: setattr(rig.w, 'strips', False), turn[0] - 60, ['tray']),
        ('the tray falls off the strips on the way down', lambda rig: setattr(rig.w, 'strips', False), film.end - 100, ['tray']),
        ('the tray goes although the shutter is shut', early, turn[0] - 3, ['never open']),
        ('a tray comes although the shutter is shut', early, turn[1] - 3, ['never open']),
        ('the axis cell brings no tray', lambda rig: rig.w.gone.add('pull'), turn[1] - 5, ['no tray is seen']),
        ('the shutter of the axis cell stays open', stays, turn[0] + 3.0, ['shutter of the axis cell is open']),
    ]  # fmt: skip


def more_axis(film):
    at = lambda do, n=0: ([t for t, _, d, *_ in film.used if d == do] or [None])[n]
    nr = lambda k: next((r['nr'] for t, _, d, _, r in film.used if d == 'screw' and r['nr'] >= k), None)
    when = lambda k: next((t for t, _, d, _, r in film.used if d == 'screw' and r['nr'] == nr(k)), None)
    own = lambda **k: lambda rig: [setattr(rig.w.own, n, v) for n, v in k.items()]
    bad = lambda what, *k: lambda rig: rig.w.own.fault.update({n: what for n in map(nr, k)})
    out = []
    if at('screw') is not None:
        out += [
            ('one screw is missing in the plate', bad('missing', 2), at('seat') - 1, ['No screw stood in its place', 'does not stand in its place']),
            ('one screw goes in crossed', bad('crossed', 2), when(2) - 20, ['crossed', 'thread']),
            ('one thread is stripped', bad('stripped', 2), when(2) - 20, ['gives way']),
            ('one screw is too long', bad('long', 2), when(2) - 20, ['too high']),
            ('a hole lies 3 mm beside', bad('nowhere', 2), when(2) - 20, ['does not find its hole', 'does not go into its thread']),
            ('three threads after each other are stripped', bad('stripped', 1, 2, 3), when(1) - 20, ['3 screws after each other']),
        ]  # fmt: skip
    if at('camera') is not None:
        n = next(r for t, _, d, _, r in film.used if d == 'camera')['see'][0][0]
        see = lambda **k: lambda rig: rig.w.own.camera.update(k)
        out += [
            ('a chip lies over a hole', see(full=(n,)), at('camera') - 1, [f'does not find hole {n}']),
            ('a hole was not drilled', see(gone=(n,)), at('camera') - 1, [f'does not find hole {n}']),
            ('the ring light is out', see(light=40), at('camera') - 1, ['does not find hole']),
            ('the parts lie 1 mm beside', own(lies=(1.0, 0.2)), at('camera') - 1, ['beside its place']),
        ]
    if at('tighten') is not None:
        out.append(('a clamp screw is stripped', lambda rig: rig.w.own.fault.update({r['nr']: 'stripped' for _, _, d, _, r in film.used if d == 'tighten'}), at('tighten') - 5, ['gives way']))  # fmt: skip
    if at('straight') is not None:
        out.append(('the rail is bent by 0.2 mm', own(bow=0.2), at('trace') - 5, ['beside a straight line']))
    if at('runin') is not None:
        t = at('runin') - 5
        out += [
            ('the axis runs too stiff', own(drag=0.12), t, ['are allowed: a bearing']),
            ('the axis is blocked', own(drag=0.45), t, ['blocked']),
            ('the axis jams while it runs', own(drag=0.45), t + 40, ['blocked or far too stiff']),
            ('the coupling of the axis is loose', own(drag=0.0), t, ['next to no torque']),
            ('the nut of the axis has play', own(play=0.06), t, ['of play']),
            (
                'the home mark of a new kind sits 5 mm beside',
                lambda rig: (rig.S.unit().homes.clear(), rig.w.own.axis.update(mark=rig.w.own.axis['mark'] + 5.0)),
                t,
                ['look where its home switch sits'],
            ),
            (
                'the ball does not move when the axis comes',
                lambda rig: rig.w.gone.add('ball'),
                t,
                ['does not come to the probe'],
            ),
            (
                'the tray has less room than its run-in needs',
                lambda rig: [
                    o.update(room=[o['room'][0], 5.0])
                    for L in rig.S.unit().cfg['recipe'][rig.S.unit().job].values()
                    for o in L
                    if 'room' in o
                ],
                t,
                ['room of the run-in', 'the tray leaves'],
            ),
            (
                'the home switch of the axis sits 1 mm beside',
                lambda rig: rig.w.own.axis.update(mark=rig.w.own.axis['mark'] + 1.0),
                t,
                ['home mark'],
            ),
        ]
    if at('neighbour') is not None:
        out.append(('the program of the lift is not there', lambda rig: setattr(rig.cell, 'lift', None), at('neighbour') - 0.2, ['The program of the tray lift']))  # fmt: skip
    return out


MORE = dict(
    Motors=more_motors,
    Mill=more_mill,
    LongMill=more_mill,
    Lathe=more_lathe,
    Gauge=more_gauge,
    Lift=more_lift,
    Axis=more_axis,
)


def plant(film, fault, wait=700.0):
    """'' when the cell stopped safely and said something true, or what went wrong."""
    name, put, t, words = fault
    wait = 2500.0 if film.cell == 'Axis' else wait  # a bad screw is written down, and the tray is finished first
    rig = film.before(t)
    put(rig)
    while rig.B.now < t + wait:
        rig.tick()
        h = rig.cell.handing
        planned = rig.cell.visit or h and h['open'] is not None and not h['late'] and rig.w.mains and rig.w.shut
        opened = not rig.w.power() and not planned  # what was planned tells nothing
        lost = next((r for r in rig.S.L if r['state'] in ('scrap', 'look')), None)
        if rig.bad() or opened or rig.S.said or lost:
            break
        if not (rig.S.run() or rig.S.next()):
            return 'the job was finished and nobody noticed'
    else:
        return f'nothing happened for {wait:.0f} s'
    said = rig.bad() or rig.S.said or lost and lost['why']
    for _ in range(int((20.0 if rig.cell.handing else 3.0) / DT)):  # the neighbour finishes first
        rig.tick()
    said = said or '; '.join(' '.join(m.words()) for m in rig.cell.m.values())
    if not any(x in said for x in words):
        return f'the sentence does not name it: {said}'
    bad = [m for m in rig.cell.m.values() if m.latch or m.fault or opened]
    for m in bad:
        if m.state in ('RUN', 'READY') or any(rig.B.enabled(d) for a in m.cfg['axes'].values() for d in a['drives']):
            return f'{m.name} still has power: {m.state}'
        for k in m.lit:
            if rig.cell.q['signals'][k].get('stop') == 'off':
                return f'{k} is still on'
    film.said[name] = said
    return ''


def faults(film, share=1):
    film.said = {}
    out, F = [], []
    film.blind, film.none = [], []
    only = few(film)
    for f in plan(film):
        if only:
            if re.fullmatch(only, f[0]):
                (F if f[2] is not None else film.none).append(f)
            continue
        why = next((w for c, n, w in BLIND if (c == '*' or re.fullmatch(c, film.cell)) and re.fullmatch(n, f[0])), None)
        film.blind.append((f[0], why)) if why else film.none.append(f[0]) if f[2] is None else F.append(f)
    F = F[:: 1 if only else share]
    if only:
        out += [f'{film.cell}, {f[0]}: this job does not look at it' for f in film.none]
    film.plan = F
    for f in F:
        why = plant(film, f)
        if why:
            out.append(f'{film.cell}, {f[0]}: {why}')
    return len(F), out


def coils(long):
    """The coil ends in the middle of a stack, a person threads another one, which is thicker or thinner, and types what the micrometer shows. The stack has to get its height all the same, and the press has to meet it there."""
    bad, n = [], 0
    par = next(w[2] for w in cells.load('Motors')['work'] if w[1] == 'M42B') | SMALL | dict(sheets=6, high=2.19)
    for after, mm in ((0, 0.33), (1, 0.375), (4, 0.325), (6, 0.37)) if long else ((1, 0.375), (4, 0.325)):
        n += 1
        rig = Rig('Motors')
        cut, w = rig.cell.m['cut'], rig.w
        rig.add('job', dict(list='M42B', par=par))
        rig.S.going = True
        got = lambda: {q['what']: q for q in rig.S.L[0]['results'] if 'high' in q}  # noqa: B023
        why = rig.run(until=lambda: cut.job and len(w.laid.get(0, ())) >= after and cut.moving)  # noqa: B023
        w.gone.add('strip')
        said = why or rig.run()
        if 'the coil is empty' not in said or rig.cell.coil is not None:
            bad.append(f'the coil ends after {after} sheets: {said}, sheet {rig.cell.coil}')
            continue
        w.gone.discard('strip')
        w.coil = mm
        why = ('' if rig.go_on() is True else 'does not go on') or rig.run(until=lambda: 'stator stack' in got())
        real = sum(w.laid[0].values()) + len(w.laid[0]) * 0.35 * (1 / 0.96 - 1)
        high = got().get('stator stack', {}).get('high', 0.0)
        if why or abs(high - real) > 0.05 or abs(real - par['high']) > 0.25 or abs(rig.cell.coil - mm) > 0.003:
            bad.append(f'the coil ends after {after} sheets, the next one has {mm} mm: {why}, sheets {w.laid[0]}, {real:.2f} mm high, measured {high}')  # fmt: skip
    rig = Rig('Motors')  # the page: nothing goes on without the thickness, and a slip of the finger is not taken
    p, M = panel.Panel(rig.cell, rig.S), rig.cell.m.values()
    rig.add('job', dict(list='M42B', par=par))
    rig.S.going, old, rig.w.typed = True, rig.w.typed, lambda m: 0.5
    rig.run(until=lambda: any(m.number for m in M))
    for _ in range(100):
        rig.tick()
    asks = [m for m in M if m.number]
    if not asks or rig.cell.m['cut'].job or 'micrometer' not in ' '.join(p.view()['say']) or 'cannot be right' not in p.do('cell done', 0.5) or p.do('cell done', 0.36):  # fmt: skip
        bad.append('the page does not ask for the sheet of the coil, or takes any number')
    rig.run(until=lambda: rig.cell.m['cut'].job)
    if p.view()['strip'] != dict(mm=0.36) or p.do('cell strip') or rig.cell.coil is not None:
        bad.append(f"the page does not know the coil: {p.view()['strip']}")
    rig.w.typed = old
    if rig.run(until=lambda: len(rig.w.laid.get(0, ())) > 1) or not rig.cell.coil or abs(rig.cell.coil - 0.352) > 0.003:
        bad.append(f'after the button for a new coil nobody is asked for its sheet: {rig.cell.coil}')
    q = cells.load('Motors')  # and by counting: every motor with every coil that the page takes
    for key, p in {w[1]: w[2] for w in q['work'] if 'high' in w[2]}.items():  # the tests of small motors cut nothing
        for i in range(320, 381):
            off = sum(jobs.sheets(q, p | dict(sheet=[[0, i / 1000]]))) - p['high']
            if abs(off) > 0.2:
                bad.append(f'{key} with sheets of {i / 1000} mm: {off:+.2f} mm')
    return n, bad


def crowd(long):
    """Two motors on the way, and one block on which a stator from the oven gets cold: nobody is asked in beside a hot one, and the hand never brings a second one."""
    par, bad = next(w[2] for w in cells.load('Motors')['work'] if w[1] == 'M42B') | SMALL, []

    def forgets(rig):
        """The list believes that the block is free although the first stator still lies there, because the grinding table is not ready for it."""
        S, L = rig.S, jobs.phases(rig.cell.q, 'M42B')
        k = [i for i, c in enumerate(L) if c['unit'] == 'hand' and 'cool' in c['at']][1]
        claims, ready = S.claims, S.ready
        S.claims = lambda *a, **b: {q: n for q, n in claims(*a, **b).items() if q != 'cool'}
        S.ready = lambda r, i, *a: (r['nr'], i) != (0, k) and ready(r, i, *a)

    def knows(rig):
        rig.cell.hot = lambda: False

    cases = [('', lambda rig: None, ''), ('nobody knows that the stator is hot', knows, 'beside a stator of'), ('two stators for one place', forgets, 'two stators for one place')]  # fmt: skip
    for name, plant, word in cases:
        rig = Rig('Motors')
        rig.w.short = rig.cell.m['cool'].short = 0.1
        for _ in range(2):
            rig.add('job', dict(list='M42B', par=par))
        plant(rig)
        rig.S.going = True
        said = rig.run()
        if word not in said or not word and (said or rig.S.count()['done'] != 2):
            bad.append(f'two motors and one block, {name or "nothing wrong"}: {said!r}')
    return len(cases) - 1, bad


def wire(long):
    """The pull of the wire while a stator is wound, thick and thin wire: with a brake that has aged it has to come right by itself, and with one that is broken the winder has to stop."""
    bad, n = [], 0
    par = next(w[2] for w in cells.load('Motors')['work'] if w[1] == 'M42B') | SMALL | dict(turns=10)
    least, most = 0.99, 11.57  # M20 and M60S, cells/pull.csv
    old = [(v, least) for v in (0.8, 1.5, 2.0)] + [
        (0.85, most),
        (1.15, most),
    ]  # twice too much is not much for the thin wire
    off = [(v, p) for v in ('arm', 'wire', 0, 610) for p in (least, most)] + [('dead', most), (2.0, most)]
    off += [('all', p) for p in (least, most)]  # its control wire is broken: it pulls with all that its resistor allows
    off += [
        ('dead', 2.98)
    ]  # without current M20 gets 0.8 N in place of 1.0, which harms nothing. M42P is the thinnest where it matters
    for what, pull_N in old + off if long else old[1:4] + off[:1] + off[-6:]:
        n += 1
        rig = Rig('Motors')
        w, wind = rig.w, rig.cell.m['wind']
        rig.add('job', dict(list='M42B', par=par | dict(pull_N=pull_N)))
        rig.S.going = True
        why = rig.run(until=lambda: 'Wire brake' in wind.lit)  # noqa: B023
        sound, t, seen = (what, pull_N) in old, rig.B.now, []
        if what in ('arm', 'wire'):
            w.gone.add(what)
        elif what == 'dead':
            w.dead.add('Wire brake')
        elif what == 'all':
            w.slip['Wire brake'] = 99.0
        elif what in (0, 610):  # the load cell shows always the same: its cable is broken, or it is dead
            w.wire['Wire load cell'] = what
        else:
            w.slip['Wire brake'] = what

        def over():
            w.rpm['Wire brake'] and seen.append(w.shown('Wire load cell'))  # noqa: B023
            return 'Wire brake' not in wind.lit and wind.state == 'RUN'  # noqa: B023

        said, t = why or rig.run(until=over), rig.B.now - t
        for _ in range(50):
            rig.tick()
        if sound and (said or abs(seen[-9] - pull_N) > 0.05 * pull_N + 0.4):
            bad.append(f'a brake with {what} of its pull at {pull_N} N: {said or seen[-9]}')
        if not sound and ('Wire' not in said or t > 30.0 or 'Wire brake' in wind.lit):
            bad.append(f'{what}, wire of {pull_N} N: {said!r} after {t:.0f} s')
    for what in ('one wire for two stators', 'torn', 'opened'):
        n += 1
        why = ends(what, par)
        bad += [f'the end of the wire, {what}: {why}'] if why else []
    return n, bad


def ends(what, par):
    """The cutter holds the end of the wire from one stator to the next, also without power. When the wire is torn, or somebody has opened the cutter, a person is asked to thread it again, and the next stator gets its coils."""
    rig = Rig('Motors')
    wind = rig.cell.m['wind']
    asked = lambda: sum('its end into the open cutter' in t for t in rig.man.said)
    for _ in range(2):
        rig.add('job', dict(list='M42B', par=par | dict(pull_N=6.17)))
    rig.S.going = True
    if what == 'torn':
        why = rig.run(until=lambda: wind.job and wind.k == 20)
        rig.w.gone.add('wire')
        said = why or rig.run()
        if '(Wire' not in said:
            return f'nobody noticed it: {said!r}'
        for m in rig.cell.m.values():
            m.stop = True
        for _ in range(60):
            rig.tick()
        why = rig.S.drop()
        for m in rig.cell.m.values():
            m.hold = ''
        if why or not rig.go_on():
            return f'does not go on: {why}'
        rig.S.going = True
    else:
        why = rig.run(until=lambda: rig.cell.wire and not wind.job and wind.ended)
        if why or asked() != 1 or rig.w.rpm['Cutter drive place out'] < 23:
            return f"after the first stator the cutter stands at {rig.w.rpm['Cutter drive place out']:.0f} mm, asked {asked()} times {why}"
        rig.w.mains = False
        for _ in range(60):
            rig.tick()
        if what == 'opened':
            rig.w.rpm['Cutter drive place out'] = 0.0
            rig.w.set.pop('Cutter drive place out', None)
        if not rig.go_on():
            return 'does not go on after the power cut'
    why, c = rig.run(20000.0), rig.S.count()
    good = (2, 0, 1) if what.startswith('one') else (1, 1, 2) if what == 'torn' else (2, 0, 2)
    return why or (
        ''
        if (c['done'], c['scrap'], asked()) == good
        else f"{c['done']} done, {c['scrap']} scrap, asked {asked()} times"
    )


# --- how the part lies in the hand of the gauge cell ---
LIE = dict(across=0.0, along=0.0, askew=0.0, wide=0.0, long=0.0, hole=0.0, pad=0.0, low=0.0, tilt=0.0)


def piece(lies, name='bearing block', rig=None, metal='alu'):
    """(rig, '' or why it stopped, least and most mm that the cone ran farther from an edge than it should)."""
    rig = rig or Rig('Gauge')
    rig.w.lies.update(LIE | lies)
    rig.w.offs, rig.w.sides, rig.S.going = {}, {}, True
    rig.add('job', dict(list=name, par=dict(metal=metal)))
    why = rig.run()
    O = [v for q in rig.w.offs.values() for v in q] or [9.0]
    return rig, why, (min(O), max(O))


def lying(part):
    """The cutter follows the real edge: parts that lie beside their place, both ways round, and programs that count wrongly, which have to spoil the chamfer here."""
    bad, n = [], 0
    aside, touched = lie.aside, cells.Maker.touched
    P = cells.load('Gauge')['stand']
    out = P['wide'] - P['aim']  # so much farther from a touched edge than drawn, on purpose

    def swapped(m, r, row):
        f = touched(m, r, row)
        return f and f | dict(h=[-f['h'][0], f['h'][1]], n=[-f['n'][0], f['n'][1]])

    if part == 'sound':
        for lies in (
            dict(across=0.2, long=0.2), dict(across=-0.2, wide=-0.1), dict(along=0.25, askew=0.001), dict(along=-0.25, askew=-0.001),
            dict(wide=0.3, hole=-0.1), dict(long=-0.3, hole=0.1),
        ):  # fmt: skip
            n += 1
            rig, why, (lo, hi) = piece(lies)
            if why or not out - 0.03 < lo <= hi < out + 0.03:
                bad.append(f'Gauge, a part with {lies}: {why}, the cone ran {lo:+.3f} to {hi:+.3f} mm beside its place')
        return n, bad
    if part == 'first':
        # nobody knows yet where cutter and ball stand. The cell stops before the first cut, a person lets it go on, measures the piece, and the next one is right
        n += 3
        rig, has = Rig('Gauge'), {}
        rig.B.cal = rig.B.cal | dict(place=None)
        _, why, _ = piece({}, 'largest part', rig)
        if 'first piece' not in why:
            bad.append(f'Gauge, without a first piece: {why or "it cuts"}')
        rig.go_on()
        why = rig.run()
        got = {q['what']: q['off'] for q in rig.S.L[-1]['results']}
        name, off = {
            ((1, 0), 0): 'side near',
            ((1, 0), 180): 'side far',
            ((0, -1), 0): 'end near',
            ((0, 1), 180): 'end far',
        }, {}
        for k, (n_, c) in sorted(
            rig.w.sides.items()
        ):  # the first four of them run round the side that lay below at the start
            if (n_, round(c)) in name:
                off.setdefault(name[n_, round(c)], sum(rig.w.offs[k]) / 2)
        told = dict(high=3.0 + simcell.HIGH, ball=got.get('ball beside its place'), shown=got.get('length'), length=0.0) | {k: round((0.3 - v) / 0.05) * 0.05 for k, v in off.items()}  # fmt: skip
        told_ = cellbench.first(has, lambda kind, text, *more: told.get(more[0]) if more else None, P)
        want = dict(ball=simcell.STAR, cone=simcell.CONE)
        if why or told_ or any(abs(a - b) > 0.03 for k in want for a, b in zip(has['place'][k], want[k])):
            bad.append(f'Gauge, first piece: {why} {told_} found {has.get("place")}, it is {want}, told {told}')
        fair = dict(high=3.3, ball=0.0, shown=0.0, length=0.0) | dict.fromkeys(
            ('side near', 'side far', 'end near', 'end far'), 0.3
        )
        for what, more in (
            ('a chamfer is missing', {'side far': 0.0}),
            ('a chamfer is twice as wide', {'end near': 0.65}),
            ('all chamfers are too wide', dict.fromkeys(('side near', 'side far', 'end near', 'end far'), 0.5)),
            ('one end was measured at the wrong edge', {'end far': 0.55}),
            ('the length was read 1 mm wrong', {'length': 1.0}),
            ('the ball stands half a millimetre off', {'ball': 0.5}),
            ('a number was left out', {'ball': None}),
            ('the ring stands as low as it is drawn', {'high': 3.0}),
            ('the ring stands far too high', {'high': 3.8}),
        ):  # fmt: skip
            n += 1
            old = {}
            if not cellbench.first(old, lambda kind, text, *more_: (fair | more).get(more_[0]) if more_ else None, P) or old:  # fmt: skip # noqa: B023
                bad.append(f'Gauge, first piece, not noticed: {what}')
        rig.B.cal = rig.B.cal | has
        _, why, (lo, hi) = piece({}, rig=rig)
        if why or max(out - lo, hi - out) > 0.06:  # the loupe reads to 0.05 mm
            bad.append(f'Gauge, after the first piece: {why}, the cone ran {lo:+.3f} to {hi:+.3f} mm beside its place')
        return n, bad
    try:
        for what, plant in (
            ('the correction has the wrong sign', lambda: setattr(lie, 'aside', lambda *a, **k: tuple(-v for v in aside(*a, **k)))),
            ('nobody corrects anything', lambda: setattr(lie, 'aside', lambda *a, **k: (0.0, 0.0))),
            ('left and right are swapped', lambda: setattr(cells.Maker, 'touched', swapped)),
        ):  # fmt: skip
            for k in (1, -1):
                n += 1
                plant()
                _, why, _ = piece(dict(across=0.17 * k, wide=0.16))
                lie.aside, cells.Maker.touched = aside, touched
                if 'chamfer' not in why:
                    bad.append(
                        f'Gauge, planted: {what}, the part lies {0.17 * k:+} mm across: {why or "nobody notices"}'
                    )
        for lies, word in (
            (dict(across=0.6), 'Probe body'), (dict(across=-0.6), 'Probe body'), (dict(along=0.6), 'Probe body'), (dict(along=-0.6), 'closer'),
            (dict(askew=0.0075), 'askew'), (dict(askew=-0.0075), 'askew'),
        ):  # fmt: skip
            n += 1
            _, why, _ = piece(lies)
            if word not in why:
                bad.append(f'Gauge, a part with {lies}: {why or "nobody notices"}')
        n += 2
        for k in (1, -1):  # somebody has knocked against the probe since the first piece
            rig = Rig('Gauge')
            rig.w.star['X'] += 0.08 * k
            _, why, _ = piece({}, rig=rig)
            if 'ball no longer' not in why:
                bad.append(f'Gauge, the ball stands {0.08 * k:+} mm farther along X: {why or "nobody notices"}')
    finally:
        lie.aside, cells.Maker.touched = aside, touched
    return n, bad


def ball():
    """What the probe measures in the gauge cell against where the faces really are, with a screw that is 0.012 mm wrong. Then each thing that makes it exact is left out once, and the error has to show."""
    bad, n = [], 0
    touch, true = cells.Unit._touch, cells.Unit.true
    worst = [0.0]

    def looked(s, r, new):
        had = len(s.marks)
        out = touch(s, r, new)
        w = s.bus.w['Gauge']
        if len(s.marks) > had and s.sig[r['what']]['kind'] == 'ib' and r['axis'][-1] in w.star:
            # how high the arm runs is no question of the probe, and the slot in the master plate is touched from below
            worst[0] = max(worst[0], abs(s.marks[-1] - w.star[r['axis'][-1]] * r['way'] - w.size))
        return out

    def run(name, metal='alu', size=0.0, rig=None):
        rig = rig or Rig('Gauge', 1 if metal == 'alu' else 2)
        rig.w.lies.clear()  # here only the probe counts
        rig.w.size, worst[0] = size, 0.0
        rig.add('job', dict(list=name, par=dict(metal=metal)))
        rig.S.going = True
        return rig, rig.run(), worst[0]

    part, plate = 'bearing block', 'plate with the master rings'
    rest, still = cells.RESTS, simcell.CellBus.still
    left_out = [
        ('the program does not wait for the mean', lambda: (setattr(cells, 'RESTS', 0.0), setattr(simcell.CellBus, 'still', lambda s, a: True))),
        ('the program believes the screw and not the glass scale', lambda: setattr(cells.Unit, 'true', lambda s, n: s.goal[n])),
    ]  # fmt: skip
    try:
        cells.Unit._touch = looked
        for metal in ('alu', 'steel'):
            n += 1
            _, why, off = run(part, metal)
            if why or not 0 < off < 0.0003:
                bad.append(f'Gauge, {part} of {metal}: {why}, a face {1000 * off:.2f} um beside its place')
        for name, how in left_out:
            n += 1
            how()
            _, why, off = run(part)
            if why or off < 0.001:
                bad.append(f'Gauge, planted: {name}: {why}, seen as {1000 * off:.2f} um')
            cells.RESTS, simcell.CellBus.still, cells.Unit.true = rest, still, true
        # the ball is 0.004 mm smaller than anybody thinks: without the ring the hole looks too large, with it nothing is left
        n += 2
        rig, why, _ = run(part, size=0.004)
        seen = [q['off'] for q in rig.S.L[-1]['results'] if q['what'] == 'bore']
        if why or not seen or any(abs(v - 0.008) > 0.0004 for v in seen):
            bad.append(f'Gauge, without the ring: {why} {seen}')
        rig, why, _ = run(plate, size=0.004)
        rig, more, _ = run(part, size=0.004, rig=rig)
        seen = [q['off'] for q in rig.S.L[-1]['results']]
        if why or more or not seen or any(abs(v) > 0.0004 for v in seen) or 'ring' not in rig.S.L[-1]['results'][0]:
            bad.append(f'Gauge, after the ring: {why or more} {seen}')
        rig.w.mains = False
        for _ in range(20):
            rig.tick()
        rig.anew()
        if not rig.cell.m['Gauge'].ring:
            bad.append('Gauge: after a new start of the program the ring is forgotten')
    finally:
        cells.Unit._touch, cells.Unit.true, cells.RESTS, simcell.CellBus.still = touch, true, rest, still
    # straight down the ball dents more: no played list does it, the rule is there for the first one that does
    q = cells.load('Gauge')
    for metal, axis, want in (('alu', 'Z', 0.45), ('alu', 'X', 0.05), ('steel', 'Z', 0.0)):
        n += 1
        m = cells.Maker(q, 'Gauge', 'made up', jobs.params(q, dict(list=part, par=dict(metal=metal))))
        m.row([1, 'probe', 'touches a side', {f'Gauge/{axis}': -20.0}, ''])
        got = next(r for L in m.orders.values() for r in L if r['do'] == 'touch').get('dent', 0.0)
        if abs(1000 * got - want) > 0.01:
            bad.append(
                f'Gauge, {metal}, touched along {axis}: the dent counts as {1000 * got:.3f} um and not as {want}'
            )
    # the part stands too close, the cell has stopped, and somebody presses Go on without having looked: no further push
    for size, hang in ((-1.0, None), (0.0, 1.0)):
        n += 1
        rig = Rig('Gauge')
        rig.dt, rig.w.size, rig.w.hang = 0.01, size, hang
        rig.add('job', dict(list=part, par=dict(metal='alu')))
        rig.S.going = True
        first, m = rig.run(), rig.cell.m['Gauge']
        k = m.k
        for _ in range(3):
            for _ in range(200):
                rig.tick()
            rig.go_on(20.0)
            for _ in range(800):
                rig.tick()
        why = '' if 'ball' in first or 'closer' in first else 'nobody noticed'
        why = why or rig.w.harm or ('' if m.k == k else 'the list went on')
        # then the job is dropped, and the part goes home without another push
        why = why or rig.S.drop()
        rig.S.going, m.hold = False, ''
        why = why or ('' if rig.go_on() else 'does not get ready') or rig.run(900.0) or rig.w.harm
        if why or any(abs(z) > 0.1 for z in m.goal.values()):
            bad.append(f'Gauge, part too close, Go on and Drop: {first} {why}')
    return n, bad


# --- the queue ---
class Both(Rig):
    """The axis cell and its lift in one program, as they stand beside each other."""

    def __init__(s, seed=1):
        super().__init__(['Axis', 'Lift'], seed=seed)
        s.other = shop.shop(s.K['Lift'])
        s.other.care.rest()
        shop.pair(dict(Axis=s.S, Lift=s.other))
        s.S.going = s.other.going = True
        s.harm, s.old = '', 0.0

    def tick(s, dt=None):
        super().tick(dt)
        s.other.tick(dt or s.dt)
        s.man.tick(s.K['Lift'])
        z, own = s.B.w['Lift'].z('Lift/Axis lift'), s.B.w['Axis'].own
        if abs(z - s.old) > 0.02 and own.z('Shutter') > 3.0:
            s.harm = s.harm or 'the lift moved while the shutter was open'
        if abs(z - s.old) > 0.02 and own.z('Pull') < -5:
            s.harm = s.harm or 'the lift moved while the hook reached into it'
        s.old = z

    def bad(s):
        m = next(iter(s.K['Lift'].m.values()))
        return (
            s.harm
            or super().bad()
            or (f'{m.name}: {m.words()[1]}' if m.latch or m.state in ('FAULT', 'NEED_PERSON') else '')
        )

    def every(s, cell):
        """go_on() for one of the two."""
        old, s.cell, s.w = (s.cell, s.w), s.K[cell], s.B.w[cell]
        out = s.go_on()
        s.cell, s.w = old
        return out


def both(n, seed=5):
    """Four trays through both cells: first without a trouble, then a stop, an open door, a power cut or an open hatch in one of them at a random moment, and the way on."""
    want = RACK, RAILS, UNIT, INLINE
    rng, bad, end = random.Random(seed), [], None
    for i in range(n + 1):
        rig = Both(seed)
        for w in want:
            rig.add(w[0], dict(list=w[1], par=w[2]))
        cell, how = rng.choice(('Axis', 'Lift')), ('stop', 'hatch', 'mains', 'hang', 'both')[i % 5]
        t = rng.uniform(10.0, end - 20.0) if i else 9e9
        up, m = rig.K['Lift'], next(iter(rig.K['Lift'].m.values()))
        # a hang is the worst in the second in which the lift has its power back and still waits for its neighbour
        ripe = lambda: (up.handing or {}).get('back') is not None and m.state in ('READY', 'RUN')  # noqa: B023
        # a stop in the middle of a screw or a measurement gives that axis to a person. The jobs that are played alone look at that
        own = rig.B.w['Axis'].own
        busy = lambda: (own.order() or {}).get('do') in (
            'seat',
            'screw',
            'tighten',
            'trace',
            'straight',
            'runin',
            'play',
        ) or own.row()[1].startswith(
            ('probe', 'touches', 'along', 'back')
        )  # noqa: B023, E731
        done = lambda: ripe() if i == 3 else rig.B.now >= t and (ripe() if how == 'hang' else not busy())  # noqa: B023
        why = rig.run(9000.0, done)
        name = f'{how} in {cell} at {t:.0f} s' if i else 'without a trouble'
        if i and not why:
            went = True
            for c in ('Axis', 'Lift') if how in ('both', 'hang') else (cell,):
                w = rig.B.w[c]
                if rig.K[c].visit and how != 'hang':
                    continue
                if how == 'stop':
                    [setattr(m, 'stop', True) for m in rig.K[c].m.values()]
                elif how == 'hatch':
                    w.shut = False
                elif how == 'hang':  # what run.py says to every machine that works after the program stood still
                    [setattr(m, 'latch', 'the program stood still for a moment: axes were braked') for m in rig.K[c].m.values() if m.state == 'RUN' or rig.K[c].handing]  # fmt: skip
                else:
                    w.mains = False
            for _ in range(int(rng.uniform(1.0, 6.0) / DT)):
                rig.tick()
            for _ in range(2):  # the first one may need the other one
                went = [rig.every(c) for c in ('Lift', 'Axis')]
            why = '' if all(went) else f'does not go on: {went}'
            why = why or rig.run(9000.0)
        t0 = rig.B.now
        while not why and rig.B.now - t0 < 3000 and (rig.S.unit().lying or rig.S.run() or rig.other.run() or rig.other.next()):  # fmt: skip
            rig.tick()
            why = rig.bad()
        end = end or rig.B.now
        a, b = rig.S.count(), rig.other.count()
        states = [r['state'] for r in rig.S.L], [r['state'] for r in rig.other.L]
        if not why and (a['done'] != len(want) or a['left'] or rig.S.unit().lying or len(states[0]) != 5 or {*states[1]} != {'done'} or len(states[1]) != 5):  # fmt: skip
            why = f'counted {a}, {b}, {states}'
        why = why or rig.B.w['Axis'].harm
        bad += [f'Axis and Lift, {name}: {why}'] if why else []
    return n + 1, bad


def finds(n=12):
    """A hole that lies a little beside is found, on every side, and none of its screws counts as bad."""
    bad = []
    name, spec = RACK[1], RACK
    for i in range(n):
        c = 2 * math.pi * i / n
        rig = Rig('Axis')
        rig.w.own.aside = 0.55 * math.cos(c), 0.55 * math.sin(c)
        rig.w.own.lies = 0.45 * math.sin(c), 0.45 * math.cos(c)
        rig.add(name, dict(list=name, par=spec[2]))
        rig.S.going = True
        why = rig.run() or ('' if rig.S.count()['done'] == 1 else str(rig.S.L[0]['why']))
        bad += [f'Axis, holes {rig.w.own.aside} beside: {why}'] if why else []
    return n, bad


def swaps():
    """Rails of several axes lie on one tray, each in its own lane. When two of them lie in each other's lane the camera has to see it before a screw is turned.
    All rails begin at the same end of their lanes, so only the places of their holes and their number tell them apart.
    """
    q, bad, n, hard = cells.load('Axis'), [], 0, []
    for name, rows in q['lists'].items():
        if not name.startswith('rails') or name.endswith(', place 2'):
            continue
        longs = [float(v) for v in re.findall(r'(?<= )[\d.]+(?= [+m])', name)]
        at, lanes = {}, {}
        for r in rows:
            at |= {k[-1]: v for k, v in r[3].items() if k in ('Axis/X', 'Axis/Y')}
            if len(r) > 9 and r[9] and 'hole' in r[9]:
                lanes.setdefault(at['X'], {})[r[9]['hole']] = at['Y']
        lanes = [lanes[x] for x in sorted(lanes, reverse=True) if len(lanes[x]) != 2 or max(lanes[x].values()) - min(lanes[x].values()) > 15]  # fmt: skip
        ends = {round(min(v.values()) - (long - max(v.values()) + min(v.values())) / 2, 2) for v, long in zip(lanes, longs)}  # fmt: skip
        n += 1
        if len(lanes) != len(longs) or len(ends) != 1:
            bad.append(f'Axis, {name}: {len(lanes)} lanes, their rails begin at {sorted(ends)}')
            continue
        for a, b in ((0, 1), (0, 2), (1, 2)):
            if b >= len(longs) or longs[a] == longs[b]:
                continue
            n, moved = n + 1, {}
            for here, there in ((a, b), (b, a)):
                for h, y in lanes[here].items():
                    by = min((v - y for v in lanes[there].values()), key=abs)
                    moved[h] = by if abs(by) < 3 else None
            if not any(v is None or abs(v) > 2 * trays.FAR for v in moved.values()):
                bad.append(f'Axis, {name}: nobody sees that rail {a + 1} and rail {b + 1} lie in each other\'s lane')
            hard.append((all(v is None or abs(v) < 0.1 for v in moved.values()), -len(rows), name, a, b, moved))
    if not hard:
        return n, [*bad, 'Axis: no tray carries rails of different length']
    for *_, name, a, b, moved in {k[0]: k for k in sorted(hard, key=lambda k: k[:2])}.values():  # one whose holes would all fit, and one whose holes lie beside  # fmt: skip
        n += 1
        rig = Rig('Axis')
        rig.w.own.moved = moved
        rig.S.going = True
        turned = lambda: any(do == 'screw' for _, _, do, _, _ in rig.used)  # noqa: B023, E731
        why = rig.add('x', dict(list=name, par={})) or rig.run(9000.0, until=turned)
        if 'hole' not in why.lower() or turned():
            bad.append(f"Axis, {name}, rails {a + 1} and {b + 1} in each other's lane: {why or 'a screw turned'}")
    return n, bad


def metals():
    """Between aluminium and steel a person cleans the bed of the long mill and changes trays and bin (finding F154). Nothing may lead round this step: no drop, no power cut, no lost record. And nobody is asked for it without need."""
    bad, n = [], 0

    def load(rig, metal, cutters=('E10',)):
        why = rig.add(metal, dict(list='bed at 60 mm', par=dict(metal=metal, rpm=6000, dry=True, cutters=list(cutters), programs=[])))  # fmt: skip
        rig.S.going = True
        return why

    swept = lambda rig: [r['what'] for _, _, do, _, r in rig.used if do == 'swept']
    m = lambda rig: rig.cell.m['LongMill']
    waits = lambda rig: lambda: m(rig).at_wait and 'free of chips' in m(rig).at_wait

    def case(name, f, want=''):
        nonlocal n
        n += 1
        rig = Rig('LongMill')
        why = f(rig)
        if (want not in why) if want else why:
            bad.append(f'LongMill, {name}: {why or "nobody noticed it"}')

    def three(rig):
        why = load(rig, 'alu') or load(rig, 'steel') or load(rig, 'steel') or rig.run()
        return why or ('' if swept(rig) == ['alu', 'steel'] and rig.S.count()['done'] == 3 else f'cleaned for {swept(rig)}, {rig.S.count()}')  # fmt: skip

    def left(what):
        def f(rig):
            why = load(rig, 'alu') or rig.run()
            rig.w.gone.add(what)
            why = why or load(rig, 'steel') or rig.run()
            return why if m(rig).lay == 'alu' else f'the bed counts as clean for {m(rig).lay}'

        return f

    def swap(rig):  # the same metal again, and somebody has put another tray in between
        why = load(rig, 'alu') or rig.run()
        rig.w.trays[1] = 2
        return why or load(rig, 'alu') or rig.run()

    def drop(rig):
        why = load(rig, 'alu') or rig.run() or load(rig, 'steel') or rig.run(until=waits(rig))
        if why or not waits(rig)():
            return why or 'nobody asks'
        m(rig).stop = True
        for _ in range(60):
            rig.tick()
        why = rig.S.drop()
        rig.S.going = False
        m(rig).hold = ''
        why = why or ('' if rig.go_on() is True else 'does not get ready') or rig.run()
        if why or m(rig).lay != 'alu':
            return why or f'after the drop the bed counts as {m(rig).lay}'
        k = len(swept(rig))
        why = load(rig, 'steel') or rig.run()
        return why or ('' if len(swept(rig)) == k + 1 else 'the second time nobody has to clean')

    def cut(when, lost=False):
        def f(rig):
            why = load(rig, 'alu') or rig.run() or load(rig, 'steel') or rig.run(until=when(rig))
            if why:
                return why
            before = m(rig).lay
            rig.out()
            if lost:
                rig.P.j.mem.clear()
            rig.anew()
            if m(rig).lay != (None if lost else before):
                return f'after the new start the bed counts as {m(rig).lay}, before as {before}'
            if lost:
                return ''
            for _ in range(20):
                rig.tick()
            went = rig.go_on()
            if went == 'stray':  # the bridge moved already: a person brings it home, and the load comes a second time
                k = len(swept(rig))
                why = rig.rescue() or load(rig, 'steel') or rig.run()
                return why or ('' if len(swept(rig)) == k and m(rig).lay == 'steel' else 'the clean bed has to be cleaned once more')  # fmt: skip
            why = ('' if went else 'does not go on') or rig.run()
            return why or ('' if m(rig).lay == 'steel' and 'steel' in swept(rig) else f'cleaned for {swept(rig)}')

        return f

    case('three loads, one change', three)
    for k in (1, 2, 3, 4):
        case(f'the person confirms, but tray {k} for aluminium is still in', left(f'tray {k}'), f'Tray {k} code')
    case('the person confirms, but the bin for aluminium is still in', left('bin'), 'Bin code')
    case('tray 2 for steel comes between two loads of aluminium', swap, 'Tray 2 code')
    case('the job is dropped while the person is asked', drop)
    case('a new start while the person is asked', cut(waits))
    case('a new start just after the step', cut(lambda rig: lambda: m(rig).lay == 'steel'))
    case('the records are lost', cut(waits, True))
    return n, bad


def cutters(cell):
    """Which cutter stands where in the tool disc of a mill (findings F208, F209). A person brings a whole filling at once, a worn cutter is asked for in time,
    and one that sits too long or too short stops the mill before it comes over a part."""
    bad, n, d = [], 0, str(folder())
    names = lambda *C_, **more: dict(name='pallet', dry=True, cutters=list(C_)) | more

    def load(rig, *pallets):
        if cell == 'LongMill':  # one load is one job
            more = dict(metal='alu', rpm=6000, dry=True, programs=[], nc=d)
            return next(filter(None, [rig.add('x', dict(list='bed at 60 mm', par=more | {k: v for k, v in one.items() if k != 'name'})) for one in pallets]), '')  # fmt: skip
        return rig.add('x', dict(list='mill', pieces=len(pallets), par=dict(metal='alu', rpm=6000, nc=d, pallets=list(pallets))))  # fmt: skip

    def case(name, first, then, second, want, asked=None, look=lambda rig: ''):
        nonlocal n
        n += 1
        rig = Rig(cell)
        rig.S.going = True
        why = load(rig, *first) or rig.run() if first else ''
        then(rig)
        k = len(rig.man.said)
        why = why or load(rig, *second) or rig.run()
        said, m = rig.man.said[k:], rig.cell.m[cell]
        if (want not in why) if want else why:
            bad.append(f'{cell}, {name}: {why or "nobody noticed it"}')
        have = tuple(len({t for t in said if words in t}) for words in ('another length', 'change these cutters'))
        if asked and have != asked:
            bad.append(f'{cell}, {name}: the person was asked {have} and not {asked}')
        if not want and m.disc != rig.w.disc:
            bad.append(f'{cell}, {name}: the program believes {m.disc}, there stands {rig.w.disc}')
        more = look(rig)
        more and bad.append(f'{cell}, {name}: {more}')

    def other(rig):
        d = rig.w.disc
        a, b = d.index('E10'), d.index('D8')
        d[a], d[b] = d[b], d[a]

    def over(rig):
        m = rig.cell.m[cell]
        L = m.cfg['moves'].get(m.job or '', ())[: m.k + 1]
        if cell == 'LongMill':  # measures a new cutter at its first use, so those before it have worked
            L = L[max((i for i, q in enumerate(L) if q['what'] == 'change: over the tool'), default=0) :]
        return '' if L and not any(q['what'].startswith('mill') for q in L) else 'it stopped after the cutter was over the part'  # fmt: skip

    def sharp(rig):
        w = rig.cell.m[cell].worn.get('E10')
        return '' if (w or 0.0) < 0.5 and rig.w.fresh == ['E10'] else f'E10 counts as worn by {w}, new came {rig.w.fresh}'  # fmt: skip

    def works(rig):
        m, q = rig.cell.m[cell], rig.cell.q
        long = ('LongMill', longbed.blocks(q, 'bed at 60 mm')['span']) if cell == 'LongMill' else ()
        f = {c: cells.jobs.cutting(q, real, c, played(c), *long)[0] for c in real['cutters'] if c != 'P'}
        want = {c: cells.way_of(w).seconds / 3600 / q['values']['wear_h_soft'] for c, w in f.items()}
        return '' if all(abs(m.worn.get(c, 0) - v) < 0.02 * v + 1e-5 for c, v in want.items()) else f'worn {m.worn}, the programs take {want}'  # fmt: skip

    def played(c):
        q = cells.load(cell)
        T = (longbed.blocks(q, 'bed at 60 mm') if cell == 'LongMill' else jobs.blocks(q))['tool'][c]
        at = [i for i, r in enumerate(T) if r[1] == 'mill']
        return T[at[0] : at[-1] + 1]

    new = lambda mm: lambda rig: rig.w.longer.update(D8=mm)
    gone = lambda v: lambda rig: setattr(rig.cell.m[cell], 'worn', dict(E10=v))
    none = lambda rig: None  # noqa: E731
    two, eight = names('E10', 'D8'), names('D8')
    at = 'plate.txt@20,20' if cell == 'Mill' else 'block.txt@100,20,100,60'
    real = dict(name='pallet', cutters=['E10', 'D3.3'], programs=[at], nc=d, dry=False, thicker=[0.0])
    if cell == 'Mill':
        real |= plates(d, name='pallet', programs=[at], thicker=[0.0], touch=plates(d)['touch'][:1])
    else:
        real |= blanks(d, programs=[at], thicker=[0.0], touch=blanks(d)['touch'][:1], stops=0)
    group = dict(filling=['E10', 'D8', 'T4', 'D3.3'])
    hour = lambda h: dict(secs=dict(E10=3600 * h))

    def keeps(rig):
        gone(0.97)(rig)
        rig.w.gone.add('E10')

    if cell == 'Mill':
        case('high blanks under another pallet', [], none, [two, names('E10', tall=1)], 'nothing may lie on the shelf above')  # fmt: skip
        case('high blanks on the top shelf', [], none, [names('E10', 'D8', tall=1), two], '', (0, 1))
    case('the same cutters again', [two], none, [names('D8', 'E10')], '', (0, 0))
    case('one more cutter', [two], none, [names('D8', 'T4')], '', (0, 1))
    case('the whole filling comes at once', [names('E10', **group)], none, [names('T4', **group), names('D3.3', **group)], '', (0, 0))  # fmt: skip
    case(
        'three pallets with three sets of cutters',
        [],
        none,
        [two, names('T4'), names('E6', 'H10L')],
        '',
        (0, 1 if cell == 'Mill' else 3),
    )
    case('a new cutter in its holder', [two], new(-0.8), [eight], '', (1, 0))
    case('a longer new cutter in its holder', [two], new(0.8), [eight], '', (1, 0))
    case('a holder that is far too long', [two], new(3.0), [eight], 'longer than the table says', look=over)
    case('a holder that is far too short', [two], new(-3.0), [eight], 'does not touch the setter', look=over)
    case('too long from the beginning', [], new(3.0), [two], 'longer than the table says', look=over)
    case('too short from the beginning', [], new(-3.0), [two], 'does not touch the setter', look=over)
    case("two cutters in each other's place", [two], other, [names('D8', 'E10')], 'setter')
    case('a cutter that would wear out on this pallet', [two], gone(0.97), [names('E10', **hour(1))], '', (0, 1), sharp)
    case('one that lasts', [two], gone(0.9), [names('E10', **hour(1))], '', (0, 0))
    if cell == 'Mill':  # a load of the long mill is a job of its own
        case('one that would wear out on the last pallet of three', [two], gone(0.9), [names('E10', **hour(1))] * 3, '', (0, 1), sharp)  # fmt: skip
    case('the person leaves the worn one in', [two], keeps, [names('E10', **hour(1))], '', None, lambda rig: '' if any('as long as the old one' in t for t in rig.man.said) else 'nobody noticed it')  # fmt: skip
    if cell == 'Mill':
        two_sizes = names('B28', 'E10') | dict(cutters=['B28', 'E10', 'B30'], order=['B28', 'E10', 'B30', 'E10'])
        case('a boring head that a person sets in the middle of a pallet', [two], none, [two_sizes], '', (0, 2), lambda rig: '' if 'B30' in rig.w.disc and 'B28' not in rig.w.disc else f'{rig.w.disc}')  # fmt: skip
    case('the program counts how long a cutter works', [], none, [real], '', (0, 1), works)
    return n, bad


def clips(cell):
    """X pulls a holder out of its clip while the disc turns with it, and brings it back in the same way. One of the two hangs: the unit has to stop before the holder bends an arm of the clip.
    The step says where both should be together, the drives of the simulation say where they are."""
    bad, n, far = [], 0, 0.0
    A = {a: f'{cell}/{a}' for a in ('X', 'Disc')}
    spec, tray = next(
        (s, t) for _, s, t in kinds(cell, False) if any(p.get('dry') for p in s['par'].get('pallets', [s['par']]))
    )
    for word in ('out of the clip', 'into the clip'):
        for nr in (0, 1):
            for hangs in (None, 'Disc', 'X'):
                n += 1
                rig = Rig(cell, tray)
                rig.S.going = True
                rig.add('x', copy.deepcopy(spec))
                m, beside, met = rig.cell.m[cell], [0.0], [0]
                where = lambda: {
                    a: rig.B.d[m.cfg['axes'][k]['drives'][0]]['p'] / m.cfg['axes'][k]['per_mm'] for a, k in A.items()
                }  # noqa: B023, E731

                def look():
                    L = m.cfg['moves'].get(m.job or '') or ()  # noqa: B023
                    q = L[m.k] if m.k < len(L) else {}  # noqa: B023
                    if not q.get('what', '').endswith(word) or not all(k in m.moving for k in A.values()):  # noqa: B023
                        return bool(met[0]) and not hangs and not m.moving  # noqa: B023
                    nth = sum(p['what'].endswith(word) for p in L[max(0, m.k - 1) : m.k])  # noqa: B023
                    if nth != nr:  # noqa: B023
                        return False
                    if not met[0]:  # noqa: B023
                        met[0], old = 1, m.planned(m.job, m.k)  # noqa: B023
                        met.append([(old[k], q['to'][k]) for k in A.values()])
                        if hangs:  # noqa: B023
                            rig.B.d[m.cfg['axes'][A[hangs]]['drives'][0]]['stuck'] = True  # noqa: B023
                    return False

                def aside():
                    """mm between holder and clip, along the edge of the disc."""
                    (x0, x1), (d0, d1) = met[1]  # noqa: B023
                    at = where()  # noqa: B023
                    return abs(at['Disc'] - d0 - (at['X'] - x0) / (x1 - x0) * (d1 - d0)) * math.pi / 180 * CLIP_R

                def until():
                    over = look()  # noqa: B023
                    if met[0]:  # noqa: B023
                        beside[0] = max(beside[0], aside())  # noqa: B023
                    return over

                why = rig.run(until=until)
                for _ in range(100):  # until everything stands
                    rig.tick()
                    if met[0] and hangs:
                        beside[0] = max(beside[0], aside())
                name = f"{cell}, {word}, step {nr + 1}, {f'{hangs} hangs' if hangs else 'both move'}"
                if not met[0]:
                    bad.append(f'{name}: no step of the list moves X and the disc together')
                elif hangs and A[hangs] not in why and hangs not in why:
                    bad.append(f'{name}: {why or "nobody noticed it"}')
                elif not hangs and why:
                    bad.append(f'{name}: {why}')
                elif hangs and f'clip of place {1 + stands(rig, m)} in' not in m.words()[1]:
                    bad.append(f'{name}: nobody says which clip to look at, only: {m.words()[1]}')
                elif beside[0] > CLIP_BENDS:
                    bad.append(
                        f'{name}: the holder stood {beside[0]:.2f} mm beside its clip, and an arm bends by {CLIP_BENDS:g}'
                    )
                far = max(far, beside[0])
    return n, bad, f'at most {far:.2f} mm beside the clip'


def stands(rig, m):
    """Which place of the disc the tool belongs to that the unit works with, from the list of the job and not from the angle."""
    c = next(
        r[9]['cutter'] for r in jobs.rows(rig.cell.q, m.unit, m.spec)[m.k :] if len(r) > 9 and r[9] and 'cutter' in r[9]
    )
    return next(k for k, v in enumerate(rig.w.disc or m.disc) if v == c)


CLIP_R = 138.0  # mm from the middle of the disc to a holder
CLIP_BENDS = 0.8  # mm that a holder may stand beside its clip. The lips give way by 0.55 mm, the arms break somewhere above 1 mm, see design/Mill/src/clip.py


def finding(cell='Mill'):
    """The probe looks where each blank really lies before anything turns (finding F216). Planted: a probe that says nothing, one that always says something, blanks that lie wrong or are the wrong ones."""
    d, bad, n, long = str(folder()), [], 0, cell == 'LongMill'
    lies, name_, some, of = (blanks, 'load 1', 3, 'block.txt') if long else (plates, 'pallet 1', 2, 'plate.txt')
    job = lambda one: dict(list='bed at 60 mm', par=one) if long else dict(list='mill', pieces=1, par=dict(metal='alu', pallets=[one]))  # fmt: skip

    def case(name, then=lambda rig: None, want='', look=lambda rig: '', one=None, until=None):
        nonlocal n
        n += 1
        rig = Rig(cell)
        rig.S.going = True
        then(rig)
        turned, lying = [], []

        def watch():
            m = rig.cell.m[cell]
            if rig.w.stands() == 'P' and rig.w.rpm['Spindle motor'] > 5:
                turned.append(m.k)
            if m.seats.get('on') and len(m.seats['on']) == some and not lying:
                lying.append(dict(m.seats['on']))
            return until and until(rig)

        why = rig.add('x', job(one or lies(d))) or rig.run(until=watch)
        if (want not in why) if want else why:
            bad.append(f'{cell}, probe, {name}: {why or "nobody noticed it"}')
        cut = [r for *_, r in rig.used if r['do'] == 'spin' and r.get('what') == 'Spindle motor' and r['value']]
        if want and cut:
            bad.append(f'{cell}, probe, {name}: the spindle had turned before')
        if turned:
            bad.append(f'{cell}, probe, {name}: the spindle turned with the probe')
        more = look(rig, *lying) if not want else ''
        more and bad.append(f'{cell}, probe, {name}: {more}')
        return rig

    def right(rig, got=None):
        """It found both blanks where they really are, and the ways go along with them."""
        real = {i: rig.w.beside.get((name_, i)) or simcell.aside(name_, i) for i in range(some)}
        for i, (u, v, up, longer) in real.items():
            lie_ = (
                (v, u + longer / 2, up) if long else (u + longer / 2, -v, up)
            )  # on the long bed they are laid in from the other side
            if got is None or any(abs(a - b) > 0.06 for a, b in zip(got[str(i)], lie_)):
                return f'blank {i + 1} lies {lie_[0]:.2f}, {lie_[1]:.2f}, {lie_[2]:.2f} beside its place, and it found {got}'
        m = rig.cell.m[cell]
        w = next(q['way'] for q in m.cfg['moves'][next(iter(m.cfg['moves']))] if q['what'] == 'mill: cuts')
        m.seats = dict(of=name_, on=got)
        P, by = m.way(dict(way=w)).points, m.beside_(w)
        off = [max(abs(a[k] + by[i[0]][k] - b[k]) for k in (0, 1)) for a, b, i in zip(w['points'], P, w['whose']) if i]
        for lost in ({}, dict(of='pallet 2', on=got), dict(of=name_, on={'0': got['0']})):
            m.seats = lost
            if m.beside_(w) is not None:
                return f'it would cut with {lost}'
        return (
            ''
            if max(off) < 0.001 and {i[0] for i in w['whose'] if i} == set(range(some))
            else f'its way does not go along with the blanks: {max(off):.3f} mm'
        )

    lay = lambda *q, i=1: lambda rig: rig.w.beside.update({(name_, i): q})
    only = lambda what: [what if i == 1 else q for i, q in enumerate(lies(d)['touch'])]
    gone = lambda what: lambda rig: rig.w.gone.add(what)
    grown = lambda v: lambda rig: rig.w.longer.update(P=v)

    def after(words, do):
        """Something happens as soon as the program has come to this step."""

        def look(rig):
            m = rig.cell.m[cell]
            L = m.cfg['moves'].get(m.job or '') or ()
            if not getattr(rig, 'done', False) and L and m.k < len(L) and L[m.k]['what'] == words:
                rig.done = True
                do(rig)
            return False

        return look

    case('blanks as a person lays them in', look=right)
    case('blanks as far beside as they may lie', lay(0.6, 0.8, 0.3, 0.3), look=right)
    case('a blank too low', lay(-0.8, 0.0, -0.35, 0.0), look=right)
    case(
        'a blank whose top is a step', look=right, one=lies(d, touch=['30:6:0;30:6:0;50:6:0;50:6:0;50:30:2.5;0'] * some)
    )
    case('the battery is empty', gone('battery'), 'The setter is not where it should be, or the probe says nothing')
    case('the battery is empty after the setter', want='or the probe says nothing', until=after('probe: to the corner', gone('battery')))  # fmt: skip
    case('its contact hangs', lambda rig: rig.w.stuck.update(Probe=True), 'Probe')
    case(
        'its contact hangs after the setter',
        want='Probe',
        until=after('probe: to the corner', lambda rig: rig.w.stuck.update(Probe=True)),
    )
    case(
        'a blank is not there',
        lambda rig: rig.w.empty.add((name_, 1)),
        f'Blank 2 ({of}) is not where it should be',
    )
    case(
        'a blank lies too far along', lay(1.3, 0.0, 0.0, 0.0), 'mm too far to the back' if long else 'mm too far right'
    )
    case('a blank lies 5 mm beside', lay(-5.0, 0.0, 0.0, 0.0), 'robe')
    case('chips behind a blank', lay(0.0, 1.2, 0.0, 0.0), f'away from its {"stop" if long else "bar"}')
    case('a blank that is 1 mm too high', lay(0.0, 0.0, 1.0, 0.0), 'mm higher than the list says')
    case(
        'a blank with 8 mm of metal that nobody told', lay(0.0, 0.0, 8.0, 0.0), 'The probe touches something on its way'
    )
    case('a blank that is 1 mm too low', lay(0.0, 0.0, -1.0, 0.0), 'mm lower than the list says')
    case('a blank that is too long', lay(0.0, 0.0, 0.0, 1.4), 'mm longer than the list says')
    case('a blank that is too short', lay(0.0, 0.0, 0.0, -1.2), 'mm shorter than the list says')
    case('a probe that sits 0.9 mm too long', grown(0.9), 'longer than its table says')
    case('a probe that sits 0.9 mm too short', grown(-0.9), 'shorter than its table says')
    case('a stylus that hangs loose', lambda rig: setattr(rig.w, 'give', -0.5), 'do not agree about its length')
    case('nobody says where the probe can touch', want='nobody says where the probe can touch', one=lies(d, touch=[]))
    case('a blank without a flat spot on top', want='no flat spot on top', one=lies(d, touch=only('30:6:0;30:6:0;50:6:0;50:6:0;;0')))  # fmt: skip
    case('a blank without a flat end', want='no flat face at its ends', one=lies(d, touch=only(';;50:6:0;50:6:0;50:30;0' if long else '30:6:0;30:6:0;;;50:30;0')))  # fmt: skip
    case('a pallet that forgets its probe', want=f'the probe has to find {"the" if long else "its"} blanks', one=lies(d, cutters=['E10', 'D3.3'], order=['E10', 'D3.3']))  # fmt: skip
    return n, bad


def tipped(q, w, at):
    """[(head, bar, end, mm across the bed, mm over the strips, mm in the metal)] where the drill of an angle head really is now, as this bar sees it. at: the bars as (x0, y0, x1, y1)."""
    if not isinstance(w.tool, tuple):
        return []
    v, c = q['values'], w.stands()
    x, y, h = (w.z(f'LongMill/{n}') - z for n, z in (('X', v['corner_x']), ('Y', v['corner_y']), ('Z', v['angle_Z'])))
    long, out = v['angle_nut'] + v['angle'][c][0], []
    for i, (x0, y0, x1, y1) in enumerate(at):
        back, side, up, longer = w.beside.get(('load 1', i)) or simcell.aside('load 1', i)
        for deep, end in ((y1 + back + longer - (y - long), 'behind'), (y + long - y0 - back, 'front')):
            if x0 < x < x1 and 0 < deep < 60 and h < w.raised + 45:
                out.append((c, i, end, x - side, h - up, deep))
    return out


def rods():
    """Holes in the ends of bars (finding F155), bars that come twice, and the second strips below them (finding F211). Where each hole comes to was worked out by hand here."""
    d, bad, n = str(folder()), [], 0
    at = [(100, 300, 180, 700), (400, 300, 480, 700)]
    want = {(0, 'front', 120, 100), (0, 'front', 160, 120), (0, 'behind', 140, 110), (1, 'behind', 460, 100), (1, 'behind', 420, 120)}  # fmt: skip

    def case(name, par, want_='', then=lambda rig: None, until=None, cut=None, look=lambda rig, got: ''):
        nonlocal n
        n += 1
        rig, got, since, far = Rig('LongMill'), {}, [-99.0], [0.0]
        rig.S.going = True
        then(rig)

        def watch():
            since[0] = rig.B.now if rig.cell.m['LongMill'].hold else since[0]
            for c, i, end, x, h, deep in tipped(rig.cell.q, rig.w, at):
                k = c, i, end, round(x), round(h)
                far[0] = max(far[0], abs(x - round(x)), abs(h - round(h))) if deep > 0.3 else far[0]
                rpm = rig.w.rpm['Spindle motor']
                rpm = rpm if end == 'behind' else -rpm  # the drill at the back of a head needs the other direction
                right = rpm > (
                    -1 if cut and rig.B.now - since[0] < 20 else 1000
                )  # after a stop it comes out while the spindle runs down
                got[k] = max(got.get(k, (0.0, True))[0], deep), got.get(k, (0.0, True))[1] and right
            return until and until(rig)

        why = rig.add('x', dict(list='ends at 130 mm', par=par)) or rig.run(until=watch)
        if cut and not why:
            why = cut(rig, watch)
        why = why or rig.w.harm or look(rig, got) or (f'a drill goes {far[0]:.2f} mm beside its hole' if far[0] > 0.08 else '')  # fmt: skip
        if (want_ not in why) if want_ else why:
            bad.append(f'LongMill, ends of bars, {name}: {why or "nobody noticed it"}')

    def drilled(rig, got, core='H4.2', deep=20.0):
        for c, z in (('HC', 1.0), (core, deep)):
            mine = {k[1:]: v for k, v in got.items() if k[0] == c}
            if set(mine) != want:
                return f'{c} drills at {sorted(mine)}'
            if off := [
                k for k, (v, _) in mine.items() if abs(v - z) > 0.5
            ]:  # its tip was looked at each 0.05 s, and a bar may be 0.5 mm too long
                return f'{c} comes {mine[off[0]][0]:.1f} mm deep in {off[0]}'
            if wrong := [k for k, (_, right) in mine.items() if not right]:
                return f'{c} turns the wrong way round in {wrong[0]}'
        usual = [*longbed.racks(rig.cell.q)]
        change = [usual[k - 1] for k, h in rig.w.rack.items() if h != usual[k - 1]]
        if '' in rig.w.rack.values() or len(change) != (core not in usual):
            return f'the rack holds {rig.w.rack}'
        return '' if rig.w.raised == 90 else f'second strips of {rig.w.raised} mm lie on the bed'

    def halt(words, wait=6.0):
        """Somebody stops the bridge in the middle of a hole, and it goes on later."""

        def cut(rig, watch):
            m = rig.cell.m['LongMill']
            m.stop = True
            t = rig.B.now
            while rig.B.now < t + wait:
                rig.tick()
                watch()
            m.hold = ''
            return rig.run(until=lambda: watch() and False) if rig.go_on() is True else f'it does not go on after a stop {words}'  # fmt: skip

        return cut

    inside = lambda c, end, deep: lambda rig: any(
        q[0] == c and q[2] == end and q[5] > deep for q in tipped(rig.cell.q, rig.w, at)
    )  # noqa: E731
    gone = lambda what: lambda rig: rig.w.gone.add(what)  # noqa: E731
    case('both ends and one', tips(d), look=drilled)
    case('somebody empties the chip trays between two heads', tips(d, stops=2), look=drilled)
    case('a stop in a hole behind', tips(d), look=drilled, until=inside('H4.2', 'behind', 10), cut=halt('behind'))
    case('a stop in a hole in front', tips(d), look=drilled, until=inside('H4.2', 'front', 10), cut=halt('in front'))
    other = tips(d, programs=['other_xn.txt+other_xp.txt@100,300,80,400', 'other_xn.txt@400,300,80,400'])
    case('a head that has no fork of its own', other, look=lambda rig, got: drilled(rig, got, 'H2.5', 15.0))

    def setter(rig):
        """What the setter told about the last cutter counts for the angle heads too, which were never on it."""
        for m in rig.cell.m['LongMill'].cfg['moves'].get(rig.cell.m['LongMill'].job or '') or ():
            if 'whole' in m.get('way', ()):
                m['way']['zero'] = 'LongMill/Z'

    case('the length of the probe counts for the angle heads', tips(d), 'beside its hole', until=setter)
    case('nobody hung the head up', other, 'holds no angle head', then=lambda rig: (gone('heads')(rig), rig.w.rack.update({8: ''})))  # fmt: skip
    case('a fork is empty', tips(d), 'holds no angle head', then=lambda rig: rig.w.rack.update({3: ''}))
    case('the second strips are not there', tips(d), 'is not where it should be', then=gone('strips'))
    case(
        'a bar is not there',
        tips(d),
        'Blank 2 (bar_xn.txt) is not where it should be',
        then=lambda rig: rig.w.empty.add(('load 1', 1)),
    )
    one = lambda at_, **more: tips(
        d, **dict(programs=[at_], thicker=[0.0], touch=tips(d)['touch'][1:]) | more
    )  # noqa: E731
    case('without second strips', one('bar_xn.txt@400,300,80,400', up=0.0), 'needs second strips')
    case('a hole deeper than the head reaches', one('deep_xn.txt@400,300,80,400'), 'mm deep and reaches')
    both = lambda y: one(f'bar_xn.txt+bar_xp.txt@400,{y},80,400', touch=tips(d)['touch'][:1])  # noqa: E731
    case('one of its ends lies too far to the back', both(2000), 'and this axis ends at')
    case('a single end too far to the back lies in front', one('bar_xn.txt@400,2000,80,400'))
    case(
        'its end lies where the probe does not come to',
        both(2050),
        'outside of the room that was played',
    )
    case('another bar stands before its end', tips(d, programs=['bar_xn.txt@100,300,80,400', 'bar_xn.txt@100,760,80,400'], touch=tips(d)['touch'][1:] * 2), 'too low beside')  # fmt: skip
    case('a jaw stands before its end', one('bar_xn.txt@400,300,80,400', bars=[['the jaw', 400.0, 702.0, 480.0, 740.0, 105.0]]), 'too low beside the jaw')  # fmt: skip
    case('it lies on its narrow side', one('bar_xn.txt@400,300,40,400'), 'the end of this bar is')
    case('twice the same end', tips(d, programs=['bar_xn.txt+bar_xn.txt@100,300,80,400', 'bar_xn.txt@400,300,80,400']), 'twice the same end')  # fmt: skip
    case('nobody says where the probe can touch', tips(d, touch=[]), 'nobody says where the probe can touch')
    case('nothing to touch at an end', one('bar_xn.txt@400,300,80,400') | dict(touch=['5:5:0;5:5:0;40:5:0;;|35:5:0;35:5:0;;40:5:0;']), 'no flat face at its ends')  # fmt: skip
    case('the probe does not come first', tips(d, order=[], cutters=[]), 'the load names no cutter')

    q = cells.load('LongMill')
    n += 1
    if (
        why := longbed.refused(q, dict(list='bed at 130 mm', par=tips(d)))
    ) is None or 'not the list for this load' not in why:
        bad.append('LongMill: ends of bars on a list for blanks')

    def halves(which, name='long.txt'):
        """Along the bar: the holes that this half gets. Its front end lies at 40 mm."""
        par = blanks(d, cutters=['P', 'D3.3'], order=['P', 'D3.3'], stops=0, programs=[f'{name}@100,40,32,2760,{which}'], thicker=[0.0], touch=[f'16:6:0;16:6:0;1380:6:0;1380:6:0;{5 if which == 1 else 2755}:16;0'])  # fmt: skip
        L = [
            r[8]
            for r in jobs.rows(q, 'LongMill', dict(list='bed at 60 mm', par=par))
            if len(r) > 8 and r[8] and r[2] == 'cuts'
        ]
        low = {(round(x - q['values']['corner_x'] - 100, 1), round(y - q['values']['corner_y'] - 40, 1)) for w in L for x, y, z in w['points'] if z < min(p[2] for p in w['points']) + 0.01}  # fmt: skip
        return {y if which == 1 else 2760 - y for x, y in low if x == 16.0}

    n += 1
    try:
        got = halves(1), halves(2)
        if got[0] | got[1] != set(LONG) or got[0] & got[1] or max(got[0]) > 1400:
            bad.append(f'LongMill: a bar that comes twice gets the holes {got}')
    except ValueError as e:
        bad.append(f'LongMill: a bar that comes twice: {e}')
    return n, bad


def table():
    """A turntable in the pit turns a part between the cuts (finding F237). The two controls only have two signals, and every stop may come between them."""
    d, bad, n = str(folder()), [], 0
    turns = 7

    def case(name, par, want='', then=lambda rig: None, until=None, cut=None, count=turns):
        nonlocal n
        n += 1
        rig, high = Rig('LongMill'), []
        rig.S.going = True
        then(rig)

        def watch():
            if rig.w.turns[0] == 'moves':  # the cutter has to be all the way up
                m = rig.cell.m['LongMill']
                w = next((q['way'] for q in m.cfg['moves'].get(m.job, ())[m.k :] if 'way' in q), None)
                high.append(w is None or abs(rig.w.z('LongMill/Z') - w['points'][0][2]) < 0.01)
            return until and until(rig)

        why = rig.add('x', dict(list='bed at 60 mm', par=par)) or rig.run(until=watch)
        if cut and not why:
            why = cut(rig) or rig.run(until=lambda: watch() and False)
        why = why or rig.w.harm or ('' if all(high) and high else 'the table turns while the cutter is not up')
        why = why or ('' if count is None or rig.w.turned == count else f'the table has turned {rig.w.turned} times')
        if (want not in why) if want else why:
            bad.append(f'LongMill, turntable, {name}: {why or "nobody noticed it"}')

    def halt(rig):
        """Somebody presses Stop, waits and goes on."""
        m = rig.cell.m['LongMill']
        m.stop = True
        t = rig.B.now
        while rig.B.now < t + 6.0:
            rig.tick()
        m.hold = ''
        return '' if rig.go_on() is True else 'it does not go on after a stop'

    gone = lambda rig: rig.w.gone.add('table')  # noqa: E731
    waits = lambda rig: rig.w.turns[0] == 'moves' and rig.w.turned == 2  # noqa: E731
    case('from start to end', ring(d))
    case('its blank lies a little beside its place', ring(d), then=lambda rig: rig.w.beside.update({('load 1', 0): (0.6, -0.5, 0.3, 0.2)}))  # fmt: skip
    case('a stop while it turns', ring(d), until=waits, cut=halt, count=None)
    case('there is no table', ring(d), 'The turntable is not ready', then=gone)
    case('its wire says ready all the time', ring(d), 'does not say that it moves', then=lambda rig: rig.w.stuck.update({'Turntable ready': True}))  # fmt: skip
    case('nobody hears go', ring(d), 'does not say that it moves', then=lambda rig: rig.w.dead.add('Turntable go'))
    case('it slips while the cutter is in the part', ring(d), 'has stopped or slipped', until=lambda rig: rig.w.turned == 2 and rig.w.turns[0] == 'there' and (gone(rig) or False))  # fmt: skip
    case('a program cuts before the table is ready', ring(d, 'early.txt'), 'cuts before the turntable')
    case('a program lets it turn too low', ring(d, 'low.txt'), 'may only turn while a cutter stands')
    n += 1
    if 'only the long mill has a socket' not in (why := Rig('Mill').add('x', dict(list='mill', pieces=1, par=dict(metal='alu', pallets=[plates(d, programs=['ring.txt@20,20', 'plate.txt@200,30,90'])]))) or ''):  # fmt: skip
        bad.append(f'Mill, a program for a turntable: {why or "nobody noticed it"}')
    return n, bad


def programs():
    """What the control program of the mill cell makes of milling programs as the planner writes them (finding F214): cycles for holes, a thicker block, a high neighbour,
    the order of the cutters. Small programs in the real way of writing. The real ones are not in the repository, pallets.py runs those.
    """
    d, q, bad, n = folder(), cells.load('Mill'), [], 0
    v = q['values']
    HEAD = '(PART)\n({kind}, BLOCK {x} X {y} X {z})\nG17 G21 G40 G49 G80 G90 G94\n'
    TOOL = '(T{n} {kind} {size} {c})\nT{n} M6\nS9000 M3\nG0 G54 X10. Y10.\nG43 H{n} Z10. M8\n'
    END = 'G80\nM9\nG0 Z50. M5\nG91 G28 Z0\nM30\n'
    made = lambda x, y, z, *P, kind='HOLES': HEAD.format(kind=kind, x=x, y=y, z=z) + ''.join(TOOL.format(n=i + 1, kind='X', size=s, c=c) + body for i, (c, s, body) in enumerate(P)) + END  # fmt: skip
    hole = lambda x, y, z, c=81, more='': f'G98 G{c} X{x}. Y{y}. Z{z} R2.{more} F600\n'
    slot = lambda z, x0=-7, x1=67, y=20: f'G0 X{x0}. Y{y}.\nG0 Z{0.5 if z < 0 else z}\nG1 Z{z} F500\nG1 X{x1}. F2000\nG0 Z5.\n'  # fmt: skip
    files = dict(
        holes=made(60, 40, 20, ('D3.3', '3.3', hole(20, 10, -12.5) + hole(40, 30, -15, 83, ' Q6.6') + hole(50, 30, -4, 82, ' P200'))),
        seat=made(60, 40, 20, ('E10', '10', slot(-3)), ('B', '28', hole(20, 20, -20, 85)), ('B', '30', hole(20, 20, -10, 85)), ('C10', '10', hole(50, 10, -1, 82, ' P200'))),
        tap=made(60, 40, 20, ('D3.3', '3.3', hole(20, 10, -12.5, 84))),
        left=made(60, 40, 20, ('D3.3', '3.3', 'G18\n' + hole(20, 10, -12.5))),
        side=made(60, 40, 20, ('E10', '10', slot(-14)), kind='OUTLINE'),
        deep=made(60, 40, 40, ('E10', '10', slot(-22)), ('E10L', '10', slot(-32)), kind='OUTLINE'),
        flat=made(60, 40, 10, ('C10', '10', hole(6, 30, -1, 82, ' P200')), ('E10', '10', slot(-2)), kind='OUTLINE'),
        flat2=made(60, 40, 10, ('E10', '10', slot(-2)), ('C10', '10', hole(6, 30, -1, 82, ' P200')), kind='OUTLINE'),
        high=made(60, 40, 90, ('E10X', '10', slot(-2)), kind='OUTLINE'),
        mid=made(60, 40, 60, ('E10', '10', slot(-2)), kind='OUTLINE'),
        bare='(PART)\nG0 X0. Y0.\nM30\n',
    )  # fmt: skip
    for k, text in files.items():
        (d / f'{k}.nc').write_text(text)

    def pallet(*P, thicker=None, bars=(), order=None):
        one = dict(name='pallet', programs=[f'{p}' for p in P], nc=str(d), thicker=thicker if thicker is not None else [0.0] * len(P), bars=bars, cutters=[], order=order)  # fmt: skip
        got = jobs.disc.visits([[(b['name'], b['after']) for b in jobs.stands(q, one, i)[2]] for i in range(len(P))]) if order is None else None  # fmt: skip
        one['order'] = order or [c for c, _ in got]
        one['cutters'] = list(dict.fromkeys(one['order']))
        return one

    def ways(one):
        """All ways of a pallet: {(cutter, how often it came before): points as (x, y, height over the board)}."""
        out = {}
        for c, own in jobs.turns(q, one):
            T = jobs.blocks(q)['tool'][jobs.disc.kind(c)]
            at = [i for i, r in enumerate(T) if r[1] == 'mill']
            w, _ = jobs.cutting(q, one, c, T[at[0] : at[-1] + 1], blocks=own)
            k = (c, sum(a == c for a, _ in out))
            out[k] = [(x - v['corner_x'], v['corner_y'] - y, z - v['setter_Z'][jobs.disc.kind(c)] - v['deck']) for x, y, z in w['points']]  # fmt: skip
        return out

    def case(name, f, want=''):
        nonlocal n
        n += 1
        try:
            why = f() or ''
        except (ValueError, KeyError) as e:
            why = f'{type(e).__name__}: {e}'
        if (want not in why) if want else why:
            bad.append(f'Mill, {name}: {why or "nobody noticed it"}')

    def bottoms(P, x, y):
        return round(min((z for a, b, z in P if math.dist((a, b), (x, y)) < 0.01), default=math.inf), 2)

    def cycles():
        (P,) = ways(pallet('holes.nc@100,50')).values()
        got = [bottoms(P, 120, 60), bottoms(P, 140, 80), bottoms(P, 150, 80)]
        steps = [z for a, b, z in P if math.dist((a, b), (140, 80)) < 0.01]
        up = sum(b > a + 1 for a, b in zip(steps, steps[1:]))
        return '' if got == [7.5, 5.0, 16.0] and up == 4 else f'the holes end at {got}, {up} times up for the chips'

    def turned():
        (P,) = ways(pallet('holes.nc@100,50,90')).values()
        return '' if bottoms(P, 100 + 40 - 10, 50 + 20) == 7.5 else f'the first hole is not at 130, 70: {P[1:4]}'

    def thick():
        (P,) = ways(pallet('holes.nc@100,50', thicker=[6.0])).values()
        return '' if bottoms(P, 120, 60) == 13.5 else f'the hole ends at {bottoms(P, 120, 60)} and not at 13.5'

    def between():
        got = ways(pallet('side.nc@20,50', 'side.nc@400,50'))
        low = [z for P in got.values() for (a, _, z), (b, _, _) in zip(P, P[1:]) if abs(a - b) > 300]
        return '' if low and min(low) > 60 else f'it goes from blank to blank {low} mm over the board'

    def order():
        got = [c for c, _ in jobs.turns(q, pallet('flat.nc@20,50', 'flat2.nc@200,50'))]
        want = ['C10', 'E10', 'C10'], ['E10', 'C10', 'E10']
        return '' if got in want else f'{got}'

    def sizes():
        one = pallet('seat.nc@100,50')
        parts = [p['order'] for p in jobs.disc.stages(one)]
        ok = (
            len(parts) == 2
            and 'B28' in parts[0]
            and 'B30' in parts[1]
            and parts[0].index('E10') < parts[0].index('B28')
        )
        one |= dict(
            order=['P', *one['order']], cutters=['P', *one['cutters']], touch=['20:6:0;20:6:0;30:6:0;30:6:0;50:36;0']
        )
        L = jobs.mill(q, 'Mill', dict(list='mill', par=dict(metal='alu', pallets=[one | dict(thicker=[0.0])])))
        asks = [r[9]['do'] for r in L if r[2] == 'cutters changed' and len(r) > 9]
        return '' if ok and len(asks) == 2 and 'B30' in asks[1] and 'B28' in asks[1] else f'{parts}, asked {asks}'

    case('cycles for holes', cycles)
    case('a blank that stands turned', turned)
    case('a block with 6 mm more below', thick)
    case('from blank to blank', between)
    case('two programs that want their cutters the other way round', order)
    case('a boring head for two sizes in one clamping', sizes)
    case('a cycle that nobody knows', lambda: ways(pallet('tap.nc@100,50')) and '', 'G84')
    case('another plane', lambda: ways(pallet('left.nc@100,50')) and '', 'G18')
    case('a program that is not there', lambda: ways(pallet('other.nc@100,50')) and '', 'not in the folder')
    case(
        'a program that does not say its blank', lambda: ways(pallet('bare.nc@100,50')) and '', 'how large the blank is'
    )
    case(
        'nobody says how thick the blank is', lambda: ways(dict(pallet('holes.nc@100,50'), thicker=[])) and '', 'thick'
    )
    case('another order of the cutters on the list', lambda: ways(pallet('seat.nc@100,50', order=['B28', 'E10', 'B30', 'C10'])) and '', 'want the cutters')  # fmt: skip
    case('a cutter on the list that no program wants', lambda: ways(pallet('holes.nc@100,50', order=['D3.3', 'E10'])) and '', 'want the cutters')  # fmt: skip
    case('a hole beyond the end of the X axis', lambda: ways(pallet('holes.nc@450,50')) and '', 'outside of the room')
    case(
        'a low blank beside a higher one',
        lambda: ways(pallet('side.nc@100,50', 'mid.nc@180,50')) and '',
        'too low beside',
    )
    case('the same two far apart', lambda: ways(pallet('side.nc@20,50', 'mid.nc@300,50')) and '')
    case('two blanks of one height side by side', lambda: ways(pallet('side.nc@100,50', 'side.nc@180,50')) and '')
    case('a cut that comes down to a bar', lambda: ways(pallet('side.nc@100,50', bars=[('the bar at 60', 20.0, 72.0, 480.0, 86.0, 7.0)])) and '', 'too low beside the bar')  # fmt: skip
    case('a blank higher than a long cutter can pass', lambda: ways(pallet('high.nc@100,50', 'mid.nc@300,50', thicker=[16.0, 0.0])) and '', 'mm high')  # fmt: skip
    case('deeper than the edges of the cutter reach', lambda: ways(dict(pallet('deep.nc@100,50'))) and '')
    return n, bad


REFUSED = dict(  # why a job of the first line may wait, in a repository without the milling programs and without the lists for real parts. Any other reason is a fault, and so is a cell without a word here that refuses a job
    Mill=['the milling programs are not here'],
    LongMill=['the milling programs are not here', '(finding F155)', '(finding F211)', 'is too long for blanks of'],
    Gauge=['the control program has not looked at its list yet'],
)


def queue(cell):
    """Counts, refuses what was never played, and keeps its list over a new start. A job that is refused for a reason that nobody knows is a fault (finding F214)."""
    out = []
    d = folder() / 'list'
    rig = Rig(cell)
    rig.S = shop.shop(rig.cell, d)
    rig.S.care.rest()
    n = rig.S.first_line()
    q = rig.cell.q
    alone = {r['spec']['par']['motor'] for r in rig.S.L if r['spec'].get('par', {}).get('only') == 'rotor'}
    joins = {
        name.split(',')[0].removesuffix('B')
        for name, L in q['lists'].items()
        if any(r[2] == 'driver over a screw' for r in L)
    }
    if n['can'] + n['cannot'] != len(q['work']) + len(alone) or cell == 'Motors' and {m.removesuffix('B') for m in alone} != {m for m in joins if any(w[1].split(',')[0].removesuffix('B') == m for w in q['work'])}:  # fmt: skip
        out.append(f'{cell}: {n} of {len(q["work"])} jobs, and {len(alone)} rotors that are made first')
    odd = {r['why'] for r in rig.S.L if r['why'] and not any(w in r['why'] for w in REFUSED.get(cell, ()))}
    out += [f'{cell}: a job of the first line cannot run: {w}' for w in sorted(odd)[:3]]
    if not rig.S.add('x', dict(list='never played', par={})):
        out.append(f'{cell}: takes a job that was never played')
    again = shop.shop(rig.cell, d)
    if [r['state'] for r in again.L] != [r['state'] for r in rig.S.L]:
        out.append(f'{cell}: the list on the disk is another one')
    return n, out


def asked(q, L):
    """(different jobs, their moves, what the machine would refuse on the way) of these jobs of a list."""
    seen, n, bad = set(), 0, []
    for r in L:
        k = json.dumps({a: b for a, b in r['spec'].items() if a != 'nr'}, sort_keys=True)
        if k in seen:
            continue
        seen.add(k)
        one = [(next(iter(q['units'])), r['spec'])]
        if q['cell'] == 'Motors':
            one = [(c['unit'], shop.part(q, r['spec'], c)) for c in jobs.phases(q, r['spec']['list'])]
        for unit, spec in one:
            moves, why = cells.unplayed(q, unit, spec)
            n += len(moves)
            bad += [f"{r['name']}: {why}"] * bool(why)
    return len(seen), n, bad


def road(cell):
    """The way of a job from the plan to the machine: run.py --list writes it on the disk, and the program of the cell reads it there. A test that fills in by hand what the plan forgets sees nothing (finding F214).
    Every move of every job that may run is asked, the shortest job is played to its end, and a move that nobody has played has to be noticed.
    """
    import run

    rig, f = Rig(cell), ''
    if cell in (
        'Mill',
        'LongMill',
    ):  # the programs of the line are held back (finding F04), so small ones go the same way
        f, long = str(folder()), cell == 'LongMill'
        par = {k: v for k, v in (blanks(f) if long else plates(f)).items() if k not in ('nc', 'name')} | dict(metal='alu', job=1)  # fmt: skip
        rig.cell.q = rig.cell.q | dict(work=[['load 1' if long else 'pallet 1', 'bed at 60 mm' if long else 'mill', par, 5.0, 5.0]])  # fmt: skip
    bad, path = [], folder() / f'{cell}.list'
    fill = lambda: run.fill(rig.cell, path, f, some=cell == 'Gauge')[
        0
    ]  # noqa: E731  # most lists of that cell are not in the repository
    why = fill()
    if cell == 'Lift':
        bad += [] if why else ['Lift: its trips stand on the list, and the axis cell orders them once more']
        rig.S.first_line()
    elif why:
        return 0, 0, [f'{cell}: the list is not written: {why}']
    else:
        rig.S = shop.shop(rig.cell, path)
        rig.S.care.rest()
        if 'still stand' not in fill():
            bad.append(f'{cell}: the work of a second line comes on a list that is not finished')
    q, L = rig.cell.q, [r for r in rig.S.L if not r['why']]
    if not L:
        return 0, 0, [f'{cell}: no job of the plan may run']
    n, moves, why = asked(q, L)
    bad += [f'{cell}, from the plan: {w}' for w in why[:3]]
    if cell != 'Motors':  # a motor in its real size takes long: full() plays them with --long
        one = min(L, key=lambda r: (r['minutes'], r['nr']))
        for r in rig.S.L:
            rig.S.skip(r['nr']) if r is not one else None
        rig.w.tray = jobs.params(q, one['spec']).get('code', 1)  # a person puts in the tray that the page asks for
        rig.w.trays = [rig.w.tray] * 4
        rig.S.going = True
        why = rig.run(2e4)
        if why or one['state'] != 'done':
            bad.append(f"{cell}, {one['name']} from the plan: {why or one['state']}")
    real = jobs.rows

    def rows(*a):
        out = copy.deepcopy(real(*a))
        for r in [r for r in out if r[3]][1:2]:
            r[3] = {n: z + math.copysign(1000.0, z) for n, z in r[3].items()}
        return out

    jobs.rows = rows
    try:
        if not asked(q, L[:1])[2]:
            bad.append(f'{cell}: a move that nobody has played is not noticed')
    finally:
        jobs.rows = real
    return n, moves, bad


# --- all together ---
LATHE = cells.load('Lathe')


def smallest(kind):
    """The job of the axis cell with the shortest list of this kind of tray."""
    q = cells.load('Axis')
    return min((w for w in q['work'] if w[1].startswith(kind)), key=lambda w: (len(q['lists'][w[1]]), w[1]))


SCREW, INLINE, UNIT, RACK, RAILS = map(smallest, ('screw drive', 'drive in line', 'linear unit', 'rack', 'rails'))
ONLY['Axis', UNIT[1]] = '.*Tray motor 1.*'
FILM = dict(
    Axis=[
        ('three rails', dict(list=RAILS[1], par=RAILS[2]), 1, 4.0),
        ('screw drive, a finished tray goes out', dict(list=SCREW[1], par=SCREW[2]), 2, 4.0),
        ('drive with its motor in line', dict(list=INLINE[1], par=INLINE[2]), 1, 4.0),
        ('rack', dict(list=RACK[1], par=RACK[2]), 1, 4.0),
        ('linear unit', dict(list=UNIT[1], par=UNIT[2]), 1, 4.0),
    ],
    Lift=[('both ways', dict(list='Axis lift', par=dict(trip='both')), 1, 2.0)],
    Gauge=[
        ('bearing block', dict(list='bearing block', par=dict(metal='alu')), 1, 2.0),
        ('master rings', dict(list='plate with the master rings', par=dict(metal='alu')), 1, 2.0),
    ],
    Lathe=[
        ('longest screw', dict(list='longest screw', par=dict(metal='steel')), 1, 2.0),
        ('short part, thick', dict(list='short part, thick', par=dict(metal='alu')), 2, 2.0),
        (*bar(LATHE, hardest(LATHE)[0]), 2.0),
    ],
    Mill=[
        ('one pallet', dict(list='mill', par=dict(metal='steel', rpm=6000, pallets=[dict(name='pallet 1', dry=True, cutters=['E10', 'D3.3'])])), 2, 2.0),  # fmt: skip
        ('two plates that the probe finds', lambda: dict(list='mill', pieces=1, par=dict(metal='alu', pallets=[plates(str(folder()))])), 1, 2.0),  # fmt: skip
    ],
    LongMill=[
        ('one load of steel', dict(list='bed at 60 mm', par=dict(metal='steel', rpm=6000, dry=True, cutters=['E10', 'D3.3'], programs=[])), 1, 2.0),  # fmt: skip
        ('blanks that the probe finds', lambda: dict(list='bed at 60 mm', par=blanks(str(folder()))), 2, 3.0),
        ('holes in the ends of bars', lambda: dict(list='ends at 130 mm', par=tips(str(folder()))), 2, 3.0),
        ('a part on a turntable', lambda: dict(list='bed at 60 mm', par=ring(str(folder()))), 1, 3.0),
    ],
    Motors=[
        (
            'M42B',
            dict(
                list='M42B',
                par=dict(motor='M42B', metal='steel', slots=8, bond_s=545, pull_N=6.17) | SMALL | torque.par('M42B'),
            ),
            1,
            12.0,
        ),
        ('force block', dict(list='force block', par={}), 1, 4.0),
        (
            'test of a small motor',
            dict(list='test M20', par=dict(motor='M20', metal='steel') | torque.par('M20')),
            1,
            2.0,
        ),
    ],
)


def work(job):
    cell, what, long, show = job
    t = time.time()
    out = dict(cell=cell, what=what, n=0, bad=[], text='')
    if what.startswith('runs'):
        out['n'], out['bad'] = runs(cell, long, what[5:] or None)
    elif what.startswith('full'):
        out['n'], out['bad'] = 1, full(what[5:])
    elif what.startswith('several'):
        kind = what[8:]
        name, spec, tray, each = FILM[cell][0]
        film = Film(cell, spec, tray, each, 3)
        out['bad'] = [film.why] if film.why else []
        n, bad = stops(film, 60, 72) if kind == 'stops' else drops(film, 20, 71) if kind == 'drops' else edges(film, 2)
        if kind == 'stops':
            n += film.kinds['home by hand']
        out['n'], out['text'] = n, dict(stops='stops', drops='dropped jobs').get(kind, 'new starts between two records')
        out['bad'] += bad
    elif what == 'coils':
        out['n'], out['bad'] = coils(long)
    elif what == 'wire':
        out['n'], out['bad'] = wire(long)
    elif what == 'crowd':
        out['n'], out['bad'] = crowd(long)
    elif what == 'ball':
        out['n'], out['bad'] = ball()
    elif what.startswith('lying'):
        out['n'], out['bad'] = lying(what[6:])
    elif what == 'both':
        out['n'], out['bad'] = both(60 if long else 10)
    elif what == 'swaps':
        out['n'], out['bad'] = swaps()
    elif what == 'finds':
        out['n'], out['bad'] = finds(24 if long else 8)
    elif what == 'metals':
        out['n'], out['bad'] = metals()
    elif what == 'cutters':
        out['n'], out['bad'] = cutters(cell)
    elif what == 'programs':
        out['n'], out['bad'] = programs()
    elif what == 'rods':
        out['n'], out['bad'] = rods()
    elif what == 'table':
        out['n'], out['bad'] = table()
    elif what == 'finding':
        out['n'], out['bad'] = finding(cell)
    elif what == 'clips':
        out['n'], out['bad'], out['text'] = clips(cell)
    elif what == 'homing':
        out['n'], out['bad'] = homing(cell, 60 if long else 18)
    elif what == 'queue':
        n, out['bad'] = queue(cell)
        out['n'], out['text'] = 1, str(n)
    elif what == 'road':
        out['n'], out['text'], out['bad'] = road(cell)
    else:
        i = int(what)
        spec = FILM[cell][i][1]
        film = Film(cell, spec() if callable(spec) else spec, FILM[cell][i][2], FILM[cell][i][3])
        slow = cell == 'Motors'  # the short test plants every fourth of its faults, --long all
        a, bad = stops(film, 60 if long else 8 if slow else 16, 7 + i)
        pulls = [
            (t + 1.0, t + 6.0) for t, _, d, *_ in film.used if d == 'tighten'
        ]  # a stop while the bit pulls leaves it wedged in the head
        if pulls:
            a, more = a + 5, stops(film, 5, 70 + i, pulls)[1]
            bad += more
        b, bad2 = drops(film, 20 if long else 3 if slow else 5, 11 + i)
        e, bad4 = edges(film, 1 if long or not slow else 9)
        w, bad5 = alone(film)
        bad += bad4 + over(film) + pressed(film)[1] + bad5
        n, bad3 = faults(film) if long or not slow else faults(film, 4)
        bad += [f'{cell}, {FILM[cell][i][0]}: {film.why}'] if film.why else []
        out.update(
            n=n,
            plan=[f[0] for f in film.plan],
            none=None if few(film) else film.none,
            blind=[n for n, _ in film.blind],
            stops=a,
            edges=e,
            drops=b,
            waits=w,
            bad=bad + bad2 + bad3,
            name=FILM[cell][i][0],
        )
        if show:
            out['text'] = '\n'.join(f'  {k}: {v}' for k, v in [*film.said.items(), *((n, f'NOT SEEN, {w}') for n, w in film.blind)])  # fmt: skip
    out['s'] = time.time() - t
    return out


def whole(job):
    """A StopIteration in a worker would end the list of results here, and the rest would look fine."""
    try:
        return work(job)
    except StopIteration as e:
        raise RuntimeError(f'{job[0]} {job[1]}: nothing found where the test looks for something') from e


def main():
    long, show = '--long' in sys.argv, [c for c in cells.CELLS if c in sys.argv]
    names = show or cells.CELLS
    J = [(c, str(i), long, bool(show)) for c in reversed(names) for i in range(len(FILM[c]))]
    J.sort(key=lambda j: j[0] != 'Motors')  # the slowest first
    J += [(c, 'runs', long, bool(show)) for c in names if c != 'Motors']
    if 'Motors' in names and long:  # the short test has its one motor in FILM
        J += [('Motors', f'runs {l}', long, bool(show)) for l in cells.load('Motors')['played']]
        J += [('Motors', f'full {l}', long, bool(show)) for l in dict.fromkeys(w[1] for w in cells.load('Motors')['work']) if l in cells.load('Motors')['played']]  # fmt: skip
        J += [('Motors', f'several {k}', long, bool(show)) for k in ('stops', 'drops', 'edges')]
    J += [('Mill', 'programs', long, bool(show))] * ('Mill' in names)
    J += [(c, k, long, bool(show)) for k in ('finding', 'clips') for c in ('Mill', 'LongMill') if c in names]
    J += [('LongMill', k, long, bool(show)) for k in ('metals', 'rods', 'table')] * ('LongMill' in names) + [(c, 'cutters', long, bool(show)) for c in ('Mill', 'LongMill') if c in names]  # fmt: skip
    J += [(c, k, long, bool(show)) for c in names for k in ('queue', 'road', 'homing')] + [('Motors', k, long, bool(show)) for k in ('coils', 'wire', 'crowd')] * ('Motors' in names) + [('Axis', k, long, bool(show)) for k in ('both', 'finds', 'swaps')] * ('Axis' in names) + [('Gauge', k, long, bool(show)) for k in ('ball', 'lying sound', 'lying first', 'lying wrong') if 'Gauge' in names]  # fmt: skip
    bad, none, seen = [], C.defaultdict(list), C.defaultdict(set)
    total, blind = 0, set()
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        for r in workers.results(pool, whole, J):
            bad += r['bad']
            if r['what'].startswith('runs'):
                print(
                    f"{r['cell']}{r['what'][4:]}: {r['n']} kinds of jobs from start to end, {len(r['bad'])} wrong ({r['s']:.0f} s)"
                )
            elif r['what'].startswith('full'):
                print(f"Motors{r['what'][4:]} in its real size, {len(r['bad'])} wrong ({r['s']:.0f} s)")
            elif r['what'].startswith('several'):
                print(f"Motors, three motors in the list: {r['n']} {r['text']}, {len(r['bad'])} wrong ({r['s']:.0f} s)")
            elif r['what'] == 'coils':
                print(f"Motors: {r['n']} coils that end in a stack, {len(r['bad'])} wrong ({r['s']:.0f} s)")
            elif r['what'] == 'wire':
                print(f"Motors: {r['n']} brakes and load cells of the wire that are old or broken, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'crowd':
                print(f"Motors: two motors and one block for hot stators, {r['n']} faults planted, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'metals':
                print(f"LongMill: {r['n']} ways through the change between aluminium and steel, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'programs':
                print(f"Mill: {r['n']} looks at how milling programs are read, {len(r['bad'])} wrong ({r['s']:.0f} s)")
            elif r['what'] == 'table':
                print(f"LongMill: {r['n']} looks at a part that a turntable turns, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'rods':
                print(f"LongMill: {r['n']} looks at the ends of bars, second strips and bars that come twice, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'finding':
                print(
                    f"{r['cell']}: {r['n']} ways in which blanks and the probe lie, {len(r['bad'])} wrong ({r['s']:.0f} s)"
                )
            elif r['what'] == 'clips':
                print(f"{r['cell']}: {r['n']} times X and the disc bring a holder out of its clip or into it, or one of them hangs: {r['text']}, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'cutters':
                print(f"{r['cell']}: {r['n']} ways in which cutters stand in the disc, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'both':
                print(f"Axis and Lift together: four trays {r['n']} times, {r['n'] - 1} times with a stop on the way, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'swaps':
                print(
                    f"Axis: {r['n']} looks at rails that lie in each other's lane, {len(r['bad'])} wrong ({r['s']:.0f} s)"
                )
            elif r['what'] == 'finds':
                print(
                    f"Axis: {r['n']} directions in which the holes lie beside, {len(r['bad'])} wrong ({r['s']:.0f} s)"
                )
            elif r['what'] == 'ball':
                print(
                    f"Gauge: {r['n']} looks at how exactly the probe measures, {len(r['bad'])} wrong ({r['s']:.0f} s)"
                )
            elif r['what'].startswith('lying'):
                print(f"Gauge, parts beside their place, {r['what'][6:]}: {r['n']} looks at the chamfers, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'homing':
                print(f"{r['cell']}: {r['n']} stops while the axes look for their home switches, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            elif r['what'] == 'queue':
                print(f"{r['cell']}: the list of work {r['text']}")
            elif r['what'] == 'road':
                print(f"{r['cell']}: {r['n']} different jobs come from the plan with all that they need, {r['text']} moves, {len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
            else:
                if r['none'] is not None:
                    none[r['cell']].append(set(r['none']))
                seen[r['cell']] |= set(r['plan'])
                total += r['n']
                blind |= {(r['cell'], b) for b in r['blind']}
                print(f"{r['cell']}, {r['name']}: {r['n']} planted faults, {len(r['blind'])} more that no sensor shows, {r['stops']} stops, {r['edges']} new starts between two records, {r['drops']} dropped jobs, {str(r['waits']) + ' stops beside the axis cell, ' if r['waits'] else ''}{len(r['bad'])} wrong ({r['s']:.0f} s)")  # fmt: skip
                r['text'] and print(r['text'])
    blind -= {(c, n) for c, L in seen.items() for n in L}
    for c, L in none.items():  # a signal that one kind of job does not use must be used by another one
        bad += [f'{c}, {n}: no order of any job looks at it' for n in sorted(set.intersection(*L) - seen[c])]
    print(*bad, sep='\n')
    print(
        f'planted faults: {total}. Not planted, because no sensor would show them at once: {len(blind)}, with their reasons in BLIND'
    )
    print('test_cells.py:', 'all fine' if not bad else f'{len(bad)} wrong')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
