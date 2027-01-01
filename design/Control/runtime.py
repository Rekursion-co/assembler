"""Runs the machines from tables: Control/plant.json (drives, inputs, outputs and moves of every machine, written by build_plant.py).
The same code runs on the simulated bus (test_runtime.py) and on the real one (ethercat.py, modbus.py, never yet tried on hardware).

Order of authority: the safety controller cuts the power by hardware. This program only asks for orderly stops, keeps the records and refuses to start from a wrong state.
"""

import json, os, pathlib, queue, sys, threading, time, traceback, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent / 'src'))
sys.path.insert(0, str(H))
import aims
from ethercat import swing
from control import STEP, OUT, py, nxt  # the station table that control.py has checked in every reachable state

TABLE = [(f, py(c), t) for f, c, t, *_ in STEP]
TICK = 0.01  # s, one round of the program
VACUUM = 3300  # mV of the 1 to 5 V sensor: 58 kPa below the air outside
HOT = 60.0  # s: a small actuator that has moved this long without rest waits until it has cooled
JOB = 'nominal'  # the one list with work for the real machine
BY_HAND = '(by hand)'  # the job of small moves that a person asks for on the page
APART, OVER, NEAR = (
    25.0,
    15.0,
    3.0,
)  # K: two sensors of one heater may differ, a heater may run above its set value, near enough
GAIN, SETTLE, LEAD, PERIOD, NO_HEAT = (
    0.08,
    120.0,
    15.0,
    2.0,
    60.0,
)  # share of power for each K, s, K the set value runs ahead, s, s
FOLLOW, INPOS = 1.5, 0.05  # mm or degrees: largest lag while moving, window at the end of a move
SIDES = 0.3  # mm that the encoders of two motors on one axis may differ. An axis may ask for less (apart)


class Journal:
    """Where every axis stands, on disk. A move is written down before it starts and again when it has ended. If the second line is missing, nobody knows where the axis stopped.
    live: a thread of its own forces the lines to the disk, and a move waits for that. Without it (tests) the lines are only written.
    """

    def __init__(s, path, live=False):
        s.path = pathlib.Path(path) if path else None
        s.mem = {}
        s.lines = []
        s.asked = s.kept = 0
        s.q = queue.Queue()
        s.err = ''
        s._load()
        s.live = live and s.path is not None
        if s.live:
            threading.Thread(target=s._keep, daemon=True).start()

    def _load(s):
        """A power cut can leave a line cut short. It is set aside and the file written anew, so that later lines never hang on to it."""
        if not (s.path and s.path.exists()):
            return
        good, bad = [], []
        for l in s.path.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                r = json.loads(l)
                s.mem[r['machine']] = r
                good.append(l)
            except (ValueError, KeyError, TypeError):
                bad.append(l)
        if bad or s.path.read_bytes()[-1:] not in (b'\n', b''):
            with open(s.path.with_suffix('.broken'), 'a', encoding='utf-8') as f:
                f.write('\n'.join(bad) + '\n')
            n = s.path.with_suffix('.new')
            with open(n, 'w', encoding='utf-8', newline='\n') as f:
                f.write(''.join(l + '\n' for l in good))
                f.flush()
                os.fsync(f.fileno())
            os.replace(n, s.path)

    def _keep(s):
        L = []
        while True:
            L = L or [s.q.get()]
            while not s.q.empty():
                L.append(s.q.get())  # all that has come together goes to the disk at once
            try:
                with open(s.path, 'a', encoding='utf-8', newline='\n') as f:
                    f.write(''.join(l for _, l in L))
                    f.flush()
                    os.fsync(f.fileno())
                s.kept = L[-1][0]
                s.err = ''
                L = []
            except OSError as e:
                s.err = f'records cannot be written: {e}'
                time.sleep(0.5)  # the same lines again, so that their order stays

    def safe(s, n):
        """Is line n on the disk?"""
        return not s.live or s.kept >= n

    def note(s, **r):
        """A measured result: kept with the part, never used to find a position."""
        s.lines.append(r)
        if s.path:
            with open(s.path.with_suffix('.results'), 'a', encoding='utf-8') as f:
                f.write(json.dumps(r, default=str) + '\n')
                f.flush()

    def put(s, **r):
        """Gives the number of the line, for safe()."""
        s.mem[r['machine']] = r
        s.lines.append(r)
        s.asked += 1
        l = json.dumps(r) + '\n'
        if s.live:
            s.q.put((s.asked, l))
        elif s.path:
            with open(s.path, 'a', encoding='utf-8', newline='\n') as f:
                f.write(l)
        return s.asked


class Machine:
    """One station: the checked state table, its drives and its list of moves."""

    def __init__(s, name, cfg, bus, journal, learned=None):
        s.name, s.cfg, s.bus, s.j = name, cfg, bus, journal
        s.state = 'SAFE_OFF'
        s.job = None
        s.k = 0
        s.t = 0.0
        s.reset = s.start = s.stop = False
        s.log = []
        s.plan = {}
        s.aim = aims.Aim(cfg)
        s.heat = {}
        s.share = {}
        s.cool = False
        s.fault = ''
        s.learned = learned if learned is not None else {}
        s.teach = None
        s.eyes = None
        s.expect = {}
        s.looked = -1
        s.nr = s.tries = 0
        s.out = []  # places the machine has gone to for a look, away from the step it stands at
        s.teaching = False  # this run teaches the cameras with a test piece
        s.saying = ''  # what a person has to do before the next picture
        s.asking = None
        s.waited = 0.0
        s.serving = None
        s.served = -1
        s.release = False
        s.waits = {}  # places where it stands still for its neighbour. line.py fills it in
        s.asks = cfg.get('asks', {})  # places where a person does something, with the text for the page
        s.at_wait = ''
        s.passed = -1
        s.shut = 0.0
        s.moving = {}
        s.acted = -1
        s.todo = []
        s.pause = 0.0
        s.need = []
        s.held = []  # vacuum that carries a piece just now
        s.locked = []  # contacts that let go of the magnets that are locked just now
        s.was = {}
        s.hot = {}  # heaters at work: name -> what is asked and what was measured
        s.again = {}  # heaters that were hot when the job was stopped
        s.cooked = [-1, 0, None]  # step, order of its recipe, start of that order
        s.reached = None
        s.warming = 0.0
        s.doing = ''  # for the page
        s.left = {}  # what a belt or reel still has to bring after a stop
        s.dt = TICK
        s.wish = 0.0
        s.latch = ''
        s.since = 0.0
        s.done = []
        s.goal = {a: 0.0 for a in cfg['axes']}
        s.check = {}  # axes whose place a person has to look at, with the reason. Until then no job runs
        s.homed = set()  # axes a person has put home since hand mode began: the way back leaves them alone
        s.looked_at = set()  # axes a person has confirmed since their drive last had power
        s.hold = ''  # why a job does not go on by itself
        s.cut = False  # the power was away since the machine was last ready
        s.hand = False  # hand mode: small moves only, sensors and records are not compared
        s.steps = []
        s.side = None
        s.ticket = None
        s.trail = None  # job and step to go back from
        r = journal.mem.get(name)
        if r:
            s.goal.update({n: v for n, v in r['at'].items() if n in s.goal})
            for n in r.get('to') or ():
                if n in s.goal:
                    s.check[n] = 'the program ended in the middle of a move'
            if r.get('job') in cfg['moves'] and (
                r.get('to') or r.get('broken') or 0 < r.get('step', 0) < len(cfg['moves'][r['job']])
            ):
                s.trail = [r['job'], r['step']]
                s.out = [list(p) for p in r.get('out') or ()]
        s.refs = None
        s.phase = 0
        at = s.goal
        [bus.here(d, at[n] * a['per_mm']) for n, a in cfg['axes'].items() for d in a['drives'] if hasattr(bus, 'here')]

    # --- what the table looks at ---
    def standing(s):
        return all(s.bus.standstill(d) for a in s.cfg['axes'].values() for d in a['drives'])

    def pos_ok(s):
        return s.hand or all(
            abs(s.bus.position(d) / a['per_mm'] - s.goal[n]) < 4 * INPOS + a.get('slack', 0) + a.get('inpos', 0)
            for n, a in s.cfg['axes'].items()
            if not (
                s.asking is not None and a.get('led')
            )  # moved by the measuring program that runs now, calibrator.py
            for d in a['drives']
        )

    def image(s):
        """All inputs, and every watched level as on or off: on means that it lies between its limits, inputs/watches.csv."""
        now = {n: s.bus.read(n_) for n, n_ in ((c['use'], (s.name, c['slot'], c['channel'])) for c in s.cfg['inputs'])}
        for w in s.cfg.get('watches', ()):
            v = [s.bus.level((s.name, *a)) for a in w['at']]
            v = [sum(v) / len(v)] if w['mean'] else v
            now[w['use']] = all((w['low'] <= x <= w['high']) != w['outside'] for x in v)
        return now

    def hold_ok(s):
        """The sensors must show what they showed at this step when the machine was taught."""
        want = s.learned.get(f"{s.name}|{s.job}|{s.k}" if s.job else f'{s.name}|home')
        now = s.image()
        return (
            s.hand or want is None or s.teach is not None or all(now[n] == v for n, v in want.items() if v is not None)
        )

    def why(s):
        """What does not fit, in words for the page."""
        out = []
        for n, a in s.cfg['axes'].items():
            z = s.bus.position(a['drives'][0]) / a['per_mm']
            if abs(z - s.goal[n]) >= 4 * INPOS + a.get('slack', 0) + a.get('inpos', 0):
                out.append(f'{n} stands at {z:.2f}, the record says {s.goal[n]:.2f} {a["unit"]}')
        want = s.learned.get(f"{s.name}|{s.job}|{s.k}" if s.job else f'{s.name}|home') or {}
        now = s.image()
        out += [
            f'sensor {n} shows {"on" if now[n] else "off"}, it was {"on" if v else "off"} when the machine was taught'
            for n, v in want.items()
            if v is not None and now[n] != v
        ]
        return '; '.join(out) or 'a side of an axis does not stand where it should'

    # --- what a person can do on the page ---
    def by_hand(s, on):
        """Hand mode on or off. Gives '' or why not."""
        if on:
            if s.moving or s.state in ('RUN', 'STOPPING', 'CLAMP', 'ENERGISE'):
                return 'stop the machine first'
            s.drop()
            s.hand = True
            s.homed = {n for n in s.homed if abs(s.goal[n]) < 0.01}
            for n, a in s.cfg['axes'].items():  # where they stand now counts, the places to be looked at stay marked
                s.goal[n] = round(s.bus.position(a['drives'][0]) / a['per_mm'], 3)
            return ''
        if s.job:
            return 'still moving'
        if s.check:
            return 'somebody has to look at ' + ', '.join(s.check)
        for n in (
            n for n, a in s.cfg['axes'].items() if a.get('feed') or a.get('turns') == 'free'
        ):  # what lies on a belt or reel is new now
            [s.bus.correct(d, s.bus.position(d)) for d in s.cfg['axes'][n]['drives']]
            s.goal[n] = 0.0
        s._turned()
        away = [n for n, z in s.goal.items() if abs(z) > 0.1 + s.cfg['axes'][n].get('inpos', 0)]
        if away:
            return 'not at home: ' + ', '.join(away)
        s.hand = False
        s.trail = None
        if not (s.pos_ok() and s.hold_ok()):
            s.hand = True
            return s.why()
        s.refs = None
        return ''

    def drop(s):
        if s.moving or s.state in ('RUN', 'STOPPING'):
            return 'stop the machine first'
        if s.job and s.job != BY_HAND:
            s.trail = [s.job, s.k]
        s.job, s.k, s.hold, s.ticket = None, 0, '', None
        s.refs = None
        s.at_wait = ''
        s.steps = []
        return ''

    def go_on(s):
        if not s.hold:
            return 'nothing to go on with'
        if s.check:
            return 'somebody has to look at ' + ', '.join(s.check)
        s.hold = ''
        s.refs = [] if s.k else None  # in the middle of a job no axis swings over its switch: the person has looked
        return ''

    def seen(s, n):
        """A person has looked: this axis stands where the page says."""
        s.check.pop(n, None)
        s.looked_at.add(n)
        return ''

    def jog(s, n, by, side=None):
        """A small slow move in hand mode. side: only one drive of an axis with two, to set it straight."""
        a = s.cfg['axes'][n]
        if not s.hand or s.state != 'READY' or s.job or s.moving:
            return 'only in hand mode, when the machine is ready and stands'
        if a['kind'] == 'hand' or not 0 < abs(by) <= 10 or side is not None and side not in range(len(a['drives'])):
            return 'no such move'
        z = round((s.goal[n] if side is None else s.bus.position(a['drives'][side]) / a['per_mm']) + by, 3)
        lo, hi = a['limits']
        if n not in s.check and side is None and not lo - 0.01 <= z <= hi + 0.01 and abs(z) > abs(s.goal[n]):
            return f'the end is at {lo if by < 0 else hi}'
        s.side = side
        s.steps = [dict(to={n: z}, seconds=max(abs(by) / 10.0, 0.4))]
        s.job, s.k = BY_HAND, 0
        s.acted = s.served = s.looked = -1
        return ''

    def let_go(s):
        """Valves of held pieces off and locked magnets free, in hand mode. The person has the piece in hand or has put something under it."""
        if not s.hand:
            return 'only in hand mode'
        for A in s.cfg.get('acts', {}).values():
            for a in (a for L in A.values() for a in L if a.get('level') in s.held):
                s.bus.write((s.name, *a['out']), 'off')
        [s.bus.write((s.name, *o), 'pulse') for o in s.locked]
        s.held, s.locked = [], []
        return ''

    def taken(s, job=''):
        """Tests on the computer: a person takes the piece out of a machine that stands, before the next list."""
        if not s.job and not job.endswith('(way back)'):
            was, s.hand = s.hand, True
            s.let_go()
            s.hand = was
        return True

    def back(s):
        """One step back along the way the job came, in hand mode. Valves and grips stay as they are."""
        if not s.hand or s.state != 'READY' or s.job or s.moving:
            return 'only in hand mode, when the machine is ready and stands'
        if not s.trail:
            return 'no way back known'
        if s.check:
            return 'somebody has to look at ' + ', '.join(s.check)
        job, k = s.trail
        seq = s.cfg['moves'][job]
        at = s.planned(job, k)
        while s.out and not job.endswith(
            '(way back)'
        ):  # it went somewhere for a look: back from there first, the same way
            n = s.out[-1][0]
            z = dict(s.out[:-1]).get(n, at[n])
            if abs(z - s.goal[n]) > 0.004:
                s.side = None
                s.steps = [dict(to={n: z}, seconds=max(s._time({n: z}), 1.0))]
                s.job, s.k = BY_HAND, 0
                s.acted = s.served = s.looked = -1
                return ''
            s.out.pop()
        at = dict.fromkeys(s.goal, 0.0)
        fed = {
            n for n, a in s.cfg['axes'].items() if a.get('feed') or a.get('turns') == 'free'
        } | s.homed  # what was fed in stays
        home = job.endswith('(way back)')  # already on the way home: go on, step by step
        at = dict(seq[k]['to']) if home else at
        home or [at.update(q['to']) for q in seq[:k]]
        to = {n: z for n, z in at.items() if abs(z - s.goal[n]) > 0.004 and n not in fed}
        if home:
            k = (k + 1) % len(seq)
        elif not to and k:
            k -= 1
            at = dict.fromkeys(s.goal, 0.0)
            [at.update(q['to']) for q in seq[:k]]
            to = {n: z for n, z in at.items() if abs(z - s.goal[n]) > 0.004 and n not in fed}
        s.trail = [job, k] if k else None
        if not to:
            return '' if s.trail is None or s.back() == '' else 'no way back known'
        s.side = None
        s.steps = [dict(to=to, seconds=max(2.0 * seq[min(k, len(seq) - 1)]['seconds'], 1.0))]
        s.job, s.k = BY_HAND, 0
        s.acted = s.served = s.looked = -1
        return ''

    def planned(s, job, k):
        """Where the drawing has all axes after so many moves of this list."""
        at = dict.fromkeys(s.goal, 0.0)
        [at.update(q['to']) for q in s.cfg['moves'][job][:k]]
        return at

    def here(s):
        """The person has brought the tool by hand to where it really belongs at this step. Every job that comes to the same place goes there from now on."""
        if not s.hand or s.state != 'READY' or s.job or s.moving:
            return 'only in hand mode, when the machine is ready and stands'
        if not s.trail or s.out or s.trail[0].endswith('(way back)'):
            return 'only at a step of a job that was stopped on the way'
        return s.aim.place(
            s.planned(*s.trail), s.goal, s.cfg['names'][s.trail[0]][s.trail[1] - 1] if s.trail[1] else ''
        )

    def broke(s, e):
        """An error in this program while it worked on this machine: only this machine stops. What it holds stays held."""
        t = f'error in the program: {type(e).__name__} {e}'
        if t not in s.latch:
            s.j.note(machine=s.name, job=s.job, step=s.k, error=traceback.format_exc()[-1500:])
        s.latch = s.fault = t
        s._cold()
        for a in s.cfg['axes'].values():
            for d in a['drives']:
                s.bus.halt(d)
                s.bus.torque(d, False)
                s.bus.brake(d, False)
        s.state = 'FAULT'
        s.since = 0.0

    def _speed(s, d, z):
        """Speed of the wanted place, over a whole round at least. After a late round the next one follows at once, the place is still the old one, and the axis would seem to stand."""
        t, last, v = s.was.get(d, (0.0, z, 0.0))
        t += s.dt
        if t > 0.9 * TICK:
            t, last, v = 0.0, z, abs(z - last) / t
        s.was[d] = t, last, v
        return v

    def fault_now(s):
        for n, a in s.cfg['axes'].items():
            for d in a['drives']:
                e = s.bus.error(d)
                if e:
                    s.looked_at.discard(n)
                    return f'{n}: drive {d} reports {e}'
                z = s.bus.demand(d)
                v = s._speed(d, z)  # a drive runs behind by about 15 ms of travel at speed
                if (
                    n in s.moving
                    and abs(z - s.bus.position(d)) / a['per_mm'] > a.get('follow', FOLLOW) + 0.015 * v / a['per_mm']
                ):
                    return f'{n}: drive {d} lags behind'
            p = [s.bus.position(d) / a['per_mm'] for d in a['drives']]
            if (
                len(p) > 1
                and not s.hand
                and max(p) - min(p) > (1.4 if s.refs else a.get('apart', SIDES)) + 3 * a.get('inpos', 0)
            ):  # while the home switches are read, each side learns its own place
                return f'{n}: the two sides are {max(p) - min(p):.2f} mm apart'
        if s.held and any(s.bus.level((s.name, *l)) < VACUUM for l in s.held):
            return 'vacuum lost: the piece may fall'
        return ''

    def _share(s, to, sec):
        s.share = {
            n: min(1.0, abs(z - s.goal[n]) / max(sec * s.cfg['axes'][n]['speed'], 1e-6))
            for n, z in to.items()
            if 'speed' in s.cfg['axes'][n]
        }

    def tick(s, safe, dt=TICK):
        s.t += dt
        s.since += dt
        s.dt = dt
        now = s.fault_now()
        for n, a in s.cfg[
            'axes'
        ].items():  # small actuators may move a fifth of the time: seconds of moving that have not been cooled off yet
            if 'speed' in a:
                on = s.share.get(n, 1.0) if n in s.moving else 0.0
                s.heat[n] = max(
                    0.0, s.heat.get(n, 0.0) + dt * on - dt * (1 - on) / 4
                )  # a slow move is made of short pushes: only their share of the time heats the motor
        if s.reset:
            [s.bus.clear(d) for a in s.cfg['axes'].values() for d in a['drives']]
            s.wish = 8.0  # the drives are told to drop their fault and get eight seconds for it: after a stop they start from cold
        s.reset = s.wish > 0 and not now
        s.wish = 0.0 if s.reset else s.wish - dt
        if s.reset and s.state in ('FAULT', 'SAFE_OFF'):
            s.latch = ''  # a fault stays on record until a person resets it, also when its cause is gone once the machine stands
        late = s.state in ('ENERGISE', 'RUN') and s.since > (
            5.0 if s.state == 'ENERGISE' else s.limit if s.moving else 5.0
        )
        if late:
            now = (
                now or (', '.join(s.moving) or s.state.lower()) + ': not finished in the time allowed'
            )  # catches a jam on a move too short for the lag limit
        s.latch = now or s.latch
        f = s.latch if s.state != 'SAFE_OFF' else ''
        s.fault = f or s.fault
        seq = s.steps if s.job == BY_HAND else s.cfg['moves'].get(s.job, []) if s.job else []
        drives = [d for a in s.cfg['axes'].values() for d in a['drives']]
        if s.hot and (s.state != 'RUN' or f):
            s.again = {n: q['ask'] for n, q in s.hot.items()} if s.job else {}
            s._cold()  # any stop ends the heating
        elif s.state != 'RUN':  # waiting and cooling go on where they were, with a new clock
            s.cooked[2] = None
            s.doing = ''
        if s.state == 'RUN' and not f:
            s._warm()
            s._run(seq)
        elif s.serving:
            s.bus.write((s.name, *s.serving['first']), 'off')
            s.bus.write((s.name, *s.serving['last']), 'off')
            s.serving = None  # any stop closes both valves
        elif s.asking is not None:
            s.eyes.cancel(s.asking)
            s.asking = None
            s.nr = 0
            s.waited = 0.0  # a stop ends a measurement too
        v = dict(
            SafetyOk=safe,
            ResetEdge=s.reset,
            StartEdge=s.start,
            StopReq=s.stop,
            JobReq=bool(s.job) and (s.job == BY_HAND or not s.hold and not s.check and not s.hand),
            JobDone=s.state == 'RUN'
            and bool(s.job)
            and s.k >= len(seq)
            and not s.moving
            and s.acted == s.k
            and s._cooked()
            and not s.todo
            and not s.need
            and s.t >= s.pause,
            Timeout=late,
            DriveFault=bool(f),
            PosOk=bool(s.moving) or s.pos_ok(),
            HoldOk=bool(s.moving) or s.hold_ok(),
            TorqueReady=all(s.bus.enabled(d) for d in drives),
            Standstill=s.standing(),
            BrakeSet=all(s.bus.brake_set(d) for d in drives),
        )
        s.reset = s.start = False
        old = s.state
        s.state = nxt(s.state, v, TABLE)
        if s.state in ('SAFE_OFF', 'STANDBY', 'FAULT', 'NEED_PERSON'):
            s.stop = False  # the button has done its work
        if s.state != old:
            s.since = 0.0
            if s.state == 'SAFE_OFF':
                s.cut = True
                s.looked_at.clear()
                s.refs = None
                s.ticket = None
            if s.state in ('STOPPING', 'NEED_PERSON') and not v['HoldOk'] or s.state == 'NEED_PERSON':
                s.fault = s.fault or s.why()
            if old == 'ENERGISE' and s.state == 'READY':
                s._after_cut()
            if old == 'RUN' and s.state != 'READY':
                if s.job == BY_HAND:
                    s.job, s.k, s.steps = None, 0, []
                elif s.job:
                    s.hold = 'this job was stopped on the way'  # Start alone does not set it going again
        if old == 'RUN' and s.state == 'READY':
            if s.job != BY_HAND:
                s.done.append(s.job)
            s.job = None
            s.k = 0
            s.again = {}
        if s.state == 'STANDBY' and old in ('FAULT', 'NEED_PERSON', 'SAFE_OFF'):
            s.fault = ''
        if s.state == 'FAULT' and not s.fault:
            s.fault = s.why()
        for b in s.cfg.get('brakes', ()):
            s.bus.write((s.name, *b), 'on' if s.state in OUT['BrakeOpen'] else 'off')
        for d in drives:
            s.bus.torque(d, s.state in OUT['Torque'])
            s.bus.brake(d, s.state in OUT['BrakeOpen'])
        if s.state not in OUT['Motion'] and s.moving:  # stop on the way: the record says where each axis really stands
            for n in s.moving:
                [s.bus.halt(d) for d in s.cfg['axes'][n]['drives']]
            if s.standing():
                s.goal.update(
                    {
                        n: round(s.bus.position(s.cfg['axes'][n]['drives'][0]) / s.cfg['axes'][n]['per_mm'], 3)
                        for n in s.moving
                    }
                )
                for n, z in s.moving.items():
                    if s.cfg['axes'][n].get('feed'):
                        s.left[n] = z - s.goal[n]
                        s._fed(n)
                s.moving = {}
                s.phase = 0  # an axis that was on its way over its home switch begins there again, or it would count as home where it was stopped
                s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), broken=True)

    def _after_cut(s):
        """The drives have power again. A step motor only counts: at home its switch corrects it, anywhere else a person has to look."""
        if s.job == BY_HAND:
            s.drop()
        for n, a in s.cfg['axes'].items():
            if 'edge' in a and hasattr(s.bus, 'unsure') and any(s.bus.unsure(d) for d in a['drives']):
                s.refs = None
                if n not in s.looked_at and (abs(s.goal[n]) >= 0.1 or s.job and s.k):
                    s.check.setdefault(n, 'the power was away in the middle of a job or away from home')
        if s.cut and s.job:
            s.hold = 'the power was cut in the middle of this job'
        s.cut = False

    limit = 10.0
    heat = {}
    seek = False

    # --- steps in which no axis moves ---
    def _cooked(s):
        L = s.cfg.get('recipe', {}).get(s.job, {}).get(str(s.k), ())
        return not L or s.cooked[0] == s.k and s.cooked[1] >= len(L)

    def _cold(s):
        """All heaters off, and their contactors open."""
        for n in s.hot:
            h = s.cfg['heaters'][n]
            [s.bus.write((s.name, *h[k]), 'off') for k in ('power', 'main')]
        s.hot = {}
        s.cooked = [-1, 0, None]
        s.doing = ''

    def _light(s, n, value, rate):
        """Switches a heater on, or gives a hot one its next value."""
        h = s.cfg['heaters'][n]
        q = s.hot.get(n)
        if not q:
            T = sum(s.bus.temp((s.name, *a)) for a in h['sensors']) / 2
            q = s.hot[n] = dict(ramp=T, T=T, sum=0.0, on=None, slow=0.0, low=T)
            s.bus.write((s.name, *h['main']), 'on')
        q['ask'] = dict(value=value, rate=rate)

    def _warm(s):
        """Each heater follows its rising set value. The electronic relay is on for a part of every two seconds."""
        for n, q in s.hot.items():
            h = s.cfg['heaters'][n]
            a, b = (s.bus.temp((s.name, *x)) for x in h['sensors'])
            T = q['T'] = (a + b) / 2
            z, rate = q['ask']['value'], q['ask']['rate']
            if not -20 < min(a, b) <= max(a, b) < h['limit'] - 5:
                s.latch = s.latch or f'{n}: sensors show {a:.0f} and {b:.0f} °C, broken or too hot'
            elif abs(a - b) > APART:
                s.latch = s.latch or f'{n}: the two sensors differ, {a:.0f} and {b:.0f} °C'
            elif T > max(q['ramp'], z) + OVER:
                s.latch = s.latch or f'{n}: {T:.0f} °C, hotter than asked. Is its relay stuck?'
            if s.latch:
                return
            if q['ramp'] < z:
                q['ramp'] = min(z, q['ramp'] + rate * s.dt, T + LEAD)
            e = q['ramp'] - T
            u = GAIN * e + q['sum']
            if 0 < u < 1:
                q['sum'] += GAIN / SETTLE * e * s.dt
            q['sum'] = min(max(q['sum'], 0.0), 1.0)
            if u < 0.95 or T > q['low'] + 3:
                q['slow'], q['low'] = s.t, T
            elif s.t - q['slow'] > NO_HEAT:
                s.latch = f'{n}: full power for {NO_HEAT:.0f} s and it does not get warmer'
                return
            on = s.t % PERIOD < u * PERIOD
            if on != q['on']:
                q['on'] = on
                s.bus.write((s.name, *h['power']), 'on' if on else 'off')

    def _cook(s):
        """The orders that stand before the next move, one after the other. True while busy."""
        L = s.cfg.get('recipe', {}).get(s.job, {}).get(str(s.k), ())
        if s.again:  # the job goes on after a stop: first as warm as it was, unless this step heats anew
            if L:
                s.again = {}
            for n, q in s.again.items():
                if n not in s.hot:
                    s._light(n, **q)
                    s.warming = s.t
            if any(s.hot[n]['T'] < q['value'] - NEAR for n, q in s.again.items()):
                s.since = 0.0
                s.doing = 'warms up again'
                if s.t - s.warming > 1800:
                    s.latch = 'does not get as warm as before the stop'
                return True
            s.again = {}
        if s.cooked[0] != s.k:
            s.cooked = [s.k, 0, None]
        while s.cooked[1] < len(L):
            r = L[s.cooked[1]]
            n, z = r['what'], r.get('value', 0.0)
            new = s.cooked[2] is None
            if new:
                s.cooked[2] = s.t
                s.reached = None
            s.since = 0.0
            if r['do'] in ('on', 'off'):
                s.bus.write((s.name, *r['out']), r['do'])
                s.pause = s.t + 0.4
                done = True
            elif r['do'] == 'wait':
                done = s.t - s.cooked[2] >= z
                s.doing = f"waits {z:.0f} s: {n}"
            elif r['do'] == 'heat':
                if new:
                    s._light(n, z, r['rate'])
                T = s.hot[n]['T']
                if s.reached is None and T >= z - NEAR:
                    s.reached = s.t
                done = s.reached is not None and s.t - s.reached >= r.get('hold', 0.0)
                s.doing = f'{n}: {T:.0f} of {z:.0f} °C'
            elif r['do'] != 'cool':
                done = s.order(r, new)
            else:
                if new and n in s.hot:
                    h = s.cfg['heaters'][n]
                    [s.bus.write((s.name, *h[k]), 'off') for k in ('power', 'main')]
                    del s.hot[n]
                a, b = (s.bus.temp((s.name, *x)) for x in s.cfg['heaters'][n]['sensors'])
                done = -20 < min(a, b) and max(a, b) <= z
                s.doing = f'{n} cools: {max(a, b):.0f}, goes on at {z:.0f} °C'
            if not done:
                if s.t - s.cooked[2] > r.get('most', z + 60.0):
                    s.latch = s.latch or f'takes too long. {s.doing}'
                return True
            s.cooked = [s.k, s.cooked[1] + 1, None]
        s.doing = ''
        return bool(L) and s.t < s.pause

    # --- what the units of the cells do in their own way, see cells.py ---
    def order(s, r, new):
        """An order of a recipe that only a cell knows. True when it is done."""
        raise ValueError(f"unknown order {r['do']}")

    def veto(s, to):
        """Why this move must not start now, or ''."""
        return ''

    def send(s, to, m):
        """Gives the drives their order. Both sides of a gantry get it in the same round."""
        for n, z in to.items():
            a = s.cfg['axes'][n]
            D = a['drives'] if s.side is None or s.job != BY_HAND else [a['drives'][s.side]]
            [s.bus.move(d, z * a['per_mm'], m['seconds'], abs(z - s.goal[n]) * a['per_mm']) for d in D]

    def _go(s, to, sec):
        """A small move outside the list."""
        sec = max(
            [
                sec,
                *(
                    abs(z - s.goal[n]) / s.cfg['axes'][n]['speed'] + 0.4
                    for n, z in to.items()
                    if 'speed' in s.cfg['axes'][n]
                ),
            ]
        )
        s.moving = dict(to)
        s._share(to, sec)
        s.limit = 3 * sec + 3
        s.since = 0.0
        for n, z in to.items():
            a = s.cfg['axes'][n]
            [s.bus.move(d, z * a['per_mm'], sec, abs(z - s.goal[n]) * a['per_mm']) for d in a['drives']]

    def at_home(s, n):
        """A person has put this axis on its home mark and says so. The next job checks it with the home switch."""
        s.goal[n] = 0.0
        s.refs = None
        s.check.pop(n, None)
        s.homed.add(n)
        [s.bus.here(d, 0.0) for d in s.cfg['axes'][n]['drives'] if hasattr(s.bus, 'here')]
        s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), broken=bool(s.trail))

    def _reference(s):
        """After a power cut: every step motor axis that stands at home goes slowly over its home switch and takes its exact place from it, one axis after the other."""
        n = s.refs[0]
        a = s.cfg['axes'][n]
        D = [d for d in a['drives'] if s.bus.unsure(d)] or a['drives']
        e = a['edge']
        way = 1 if e > 0 else -1
        q = way * min(1.0, abs(e) / 1.5)
        # out past the place where the switch goes off, then slowly back to where it comes on: that is the place
        out, pace = swing(a), 8.0 if a['unit'] == 'degree' else 1.4
        go = lambda z, t: (
            [s.bus.move(d, z * a['per_mm'], t, 0.0) for d in a['drives']],
            s.moving.update({n: z}),
            setattr(s, 'since', 0.0),
            setattr(s, 'limit', t + 4.0),
        )
        # the switch is off: it turns round here. So an axis that somebody has pushed outwards does not run against its end
        over = (
            s.phase == 1
            and hasattr(s.bus, 'passed')
            and all(s.bus.passed(d) and not s.bus.standstill(d) for d in a['drives'])
        )
        if s.phase and not over and not all(s.bus.standstill(d) and abs(s.bus.position(d) / a['per_mm'] - s.moving[n]) < a.get('inpos', INPOS) for d in a['drives']):  # fmt: skip
            return  # a drive that has just lost its power stands still as well, but not where it should
        if s.phase == 0:
            go(e + way * out, max(1.0, out / pace))
        elif s.phase == 1:
            [s.bus.met(d, True) for d in D]
            go(e - 0.7 * q, max(1.0, (out + 0.7 * abs(q)) / pace))
        elif s.phase == 2:
            for d in D:
                m = s.bus.met(d)
                off = None if m is None else (m - s.bus.ref[d]) / a['per_mm']
                if off is None or abs(off) > 0.86 * 0.7 * abs(q):
                    s.latch = (
                        f'{n}: '
                        + (
                            'no signal from the home switch'
                            if off is None
                            else f'stands {off:.2f} away from where it should'
                        )
                        + f' at drive {d}. A person has to look'
                    )
                    s.moving = {}
                    s.phase = 0
                    return
                s.bus.correct(d, off * a['per_mm'])
                s.log.append((d, round(off, 3)))
            go(0.0, 1.0)
        else:
            s.moving = {}
            s.goal[n] = 0.0
            s.refs.pop(0)
            s.phase = -1
            s.since = 0.0
        s.phase += 1

    def _time(s, to):
        """Seconds for a move outside the list: no axis goes faster than in its own lists."""
        s.pace = s.pace or {}
        for n in (n for n in to if n not in s.pace):
            at, L = 0.0, [30.0 if s.cfg['axes'][n]['unit'] == 'mm' else 15.0]
            for q in s.cfg['moves'].get(JOB, ()):
                if n in q['to']:
                    L.append(abs(q['to'][n] - at) / q['seconds'])
                    at = q['to'][n]
            s.pace[n] = max(L)
        return max(0.5, *(abs(z - s.goal[n]) / s.pace[n] + 0.3 for n, z in to.items()))

    pace = None

    def _walk(s, to):
        """A move between two steps of the list, written down like the others. True: it is on its way."""
        if s.ticket is None:
            s.ticket = s.j.put(
                machine=s.name, job=s.job, step=s.k, at=dict(s.goal), to=to, out=[list(p) for p in s.out]
            )
        if s.j.safe(s.ticket):
            s.ticket = None
            s._go(to, s._time(to))
            s.seek = True
        elif s.since > 2.0:
            s.latch = s.j.err or 'records are not written'
        return True

    def _settle(s):
        """Into the measured place before anything comes down. True while it moves."""
        to = {n: s.aim.target(n, s.plan, s.k) for n in s.aim.axes()}
        to = {n: z for n, z in to.items() if abs(z - s.goal[n]) > s._near(n)}
        return bool(to) and s._walk(to)

    def _near(s, n):
        return 0.004 * (0.1 if s.cfg['axes'][n].get('stroke', 9.0) < 2 else 1.0)

    def _visit(s, want):
        """To the place of a look, axis after axis, and back the same way. src/sight.py has tried this way. True while it moves."""
        want = [list(p) for p in want]
        while True:
            plan = {**s.plan, **dict(s.out)}
            for n, _ in s.out:  # also after a stop on the way
                z = s.aim.target(n, plan, s.k)
                if abs(z - s.goal[n]) > s._near(n):
                    return s._walk({n: z})
            if s.out == want:
                return False
            if s.out != want[: len(s.out)]:
                n = s.out[-1][0]
                plan = {**s.plan, **dict(s.out[:-1])}
                z = s.aim.target(n, plan, s.k)
                if abs(z - s.goal[n]) > s._near(n):
                    s.out[-1][1] = plan[n]  # from now on its place is the one it came from
                    continue
                s.out.pop()
                continue
            if not s.out and s._settle():
                return True
            s.out.append(want[len(s.out)])

    def _look(s):
        """Verdicts asked for at this place of the list. Nothing moves until all are in. True while waiting."""
        L = s.cfg.get('looks', {}).get(s.job, {}).get(str(s.k), ())
        if s.teaching:
            L = [*L, *s.cfg.get('teach', {}).get(s.job, {}).get(str(s.k), ())]
        if s.eyes is None or s.looked == s.k or not L:
            return False
        if s.nr >= len(L):  # all are in: back to the step, and there into the measured place
            if s._visit(()) or s._settle():
                return True
            s.nr = 0
            s.looked = s.k
            return False
        q = L[s.nr]
        if s.asking is None:
            if s.aim.jog is None and s._visit(q.get('at', ())):
                return True
            if (
                q.get('say') and s.saying is not None
            ):  # teaching: a person first lays the test piece where it has to lie
                s.release, s.saying = s.release and bool(s.saying), None if s.release and s.saying else q['say']
                s.since = 0.0
                return True
            s.asking = s.eyes.ask(s.name, q, s.expect.get(q['check']))
            return True
        v = s.eyes.answer(s.asking)
        if v is None:
            s.since = 0.0
            s.waited += s.dt  # this wait has its own limit
            if s.waited > q.get('most_s', 60.0):
                s.eyes.cancel(s.asking)
                s.asking = None
                s.latch = f"{q['check']}: no answer in {q.get('most_s', 60.0):.0f} s"
            return True
        s.asking = None
        s.since = s.waited = 0.0
        if v['ok'] is None and s.tries < 2:
            s.tries += 1
            return True  # picture or reading not usable: once more, at most three times
        again = False
        if q.get('aim') and v['value'] is not None:  # measured: later moves go where the board really lies
            plan = {**s.plan, **dict(s.out)}
            r, to, why = s.aim.take(f"{s.name}|{q['check']}", q, v, plan, s.goal, s.k, s.teaching)
            if r == 'move':
                s._go(to, 0.6)
                s.seek = True
                return True
            again = r == 'again'
            v = dict(v, ok=r != 'bad', why=why)
        s.j.note(
            machine=s.name,
            job=s.job,
            step=s.k,
            check=q['check'],
            camera=q['camera'],
            nr=q['nr'],
            ok=v['ok'],
            value=v['value'],
            why=v['why'],
        )
        s.tries = 0
        if v['ok'] is not True:
            s.latch = f"{q['check']}: {v['why'] or 'refused'}" + (
                '' if v['ok'] is False else ' (no clear answer after three tries)'
            )
            s.nr = 0
            return True  # only a clear yes lets the part go on
        s.nr = 0 if again else s.nr + 1  # corrected: all marks of this step once more
        return True

    def _serve(s):
        """Stands still with open valves until it is released, then feed off, pressure gone, return off. True while busy."""
        q = s.cfg.get('serve', {}).get(s.job, {}).get(str(s.k))
        if not q or s.served == s.k:
            return False
        s.since = 0.0
        if s.serving is None:
            s.serving = q
            s.release = False
            s.shut = 0.0
            s.bus.write((s.name, *q['last']), 'on')
            s.bus.write((s.name, *q['first']), 'on')
            return True
        if not s.shut:
            if s.release:
                s.bus.write((s.name, *q['first']), 'off')
                s.shut = s.t
            return True
        P = [s.bus.level((s.name, *p)) for p in q['pressure']]
        if min(P) < q['broken_uA']:
            s.latch = 'pressure sensor gives no signal: do not part the sockets'
            return True
        if s.t - s.shut < 1.0:
            return True
        if max(P) > q['empty_uA']:
            if s.t - s.shut > q['most_s']:
                s.latch = 'pressure does not go down: return line blocked, do not part the sockets'
            return True
        s.bus.write((s.name, *q['last']), 'off')
        s.serving = None
        s.served = s.k
        s.pause = s.t + 0.4
        return True

    def _wait(s):
        """Stands still until its neighbour has finished (line.py) or a person has done what the page asks for. True while waiting."""
        k = str(s.k)
        q = s.waits.get(s.job, {}).get(k) or s.asks.get(s.job, {}).get(k)
        if not q or s.passed == s.k:
            return False
        s.since = 0.0
        if s.at_wait != q:
            s.at_wait = q
            s.release = False
            return True
        if s.release:
            s.release = False
            s.at_wait = ''
            s.passed = s.k
            return False
        return True

    def _fed(s, n):
        """A belt or a reel has brought its piece: it counts from zero again."""
        a = s.cfg['axes'][n]
        if a.get('feed'):
            [s.bus.correct(d, s.goal[n] * a['per_mm']) for d in a['drives']]
            s.goal[n] = 0.0

    def _turned(s):
        """A spindle or a winder does not turn back. With the other axes home it counts from zero again, by whole turns when its angle matters."""
        T = {n: a for n, a in s.cfg['axes'].items() if a.get('turns')}
        if any(abs(z) > 0.1 + s.cfg['axes'][n].get('inpos', 0) for n, z in s.goal.items() if n not in T):
            return
        for n, a in T.items():
            by = s.goal[n] if a['turns'] == 'free' else 360.0 * round(s.goal[n] / 360)
            if abs(by) > 0.004:
                [s.bus.correct(d, by * a['per_mm']) for d in a['drives']]
                s.goal[n] = round(s.goal[n] - by, 3)

    def over(s, n, a, m, pair):
        """How far past the end of its played way an axis may go when a camera or a touch has corrected its place. The hard ends lie 3 mm outside, a turning servo has none."""
        return 0.0 if n not in pair else 9.0 if a['kind'] == 'servo' and a['unit'] == 'degree' else 1.5

    def found(s, to, m):
        """A cell that has touched its part goes to where the part really is."""
        return to

    def _run(s, seq):
        if s.refs is None and s.job != BY_HAND:
            s.phase = 0
            s.refs = (
                [
                    n
                    for n, a in s.cfg['axes'].items()
                    if 'edge' in a and abs(s.goal[n]) < 0.1 and any(s.bus.unsure(d) for d in a['drives'])
                ]
                if hasattr(s.bus, 'unsure')
                else []
            )
        if s.refs:
            s._reference()
            return
        if s.moving:
            if all(
                s.bus.standstill(d)
                and abs(s.bus.position(d) / s.cfg['axes'][n]['per_mm'] - z) < s.cfg['axes'][n].get('inpos', INPOS)
                for n, z in s.moving.items()
                for i, d in enumerate(s.cfg['axes'][n]['drives'])
                if s.job != BY_HAND or s.side in (None, i)
            ):
                if s.job != BY_HAND or not s.side:
                    s.goal.update(s.moving)
                    [s._fed(n) for n in s.moving]
                    if s.job != BY_HAND and s.k + 1 >= len(seq):
                        s._turned()
                    s.left = {}
                s.moving = {}
                if s.seek:
                    s.seek = False
                    s.since = 0.0
                    s.j.put(
                        machine=s.name,
                        job=s.job,
                        step=s.k,
                        at=dict(s.goal),
                        out=[list(p) for p in s.out],
                        broken=bool(s.out),
                    )
                    return  # a small correcting move between two looks is no step of the list
                s.k += 1
                s.since = 0.0
                s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), broken=False)
                if s.teach is not None:
                    s.teach.setdefault(f'{s.name}|{s.job}|{s.k}', []).append(s.image())
            return
        if s._cook():
            return
        if s.k and s._look():
            return  # before anything is let go
        if s._serve() or s._wait():
            return
        if s.acted != s.k:  # what has to be switched before this move: first everything off, then on
            A = s.cfg.get('acts', {}).get(s.job, {}).get(str(s.k), ())
            s.acted = s.k
            s.todo = [q for q in ([a for a in A if a['do'] == 'off'], [a for a in A if a['do'] != 'off']) if q]
        if s.t < s.pause:
            return
        if s.need:
            if all(s.bus.level((s.name, *l)) >= VACUUM for l in s.need):
                s.held += s.need
                s.need = []
            elif s.t > s.pause + 4.0:
                s.need = []
                s.latch = 'no vacuum: the piece is not held'
            return
        if s.todo:
            for a in s.todo.pop(0):
                s.bus.write((s.name, *a['out']), a['do'])
                s.locked = [o for o in s.locked if o != a['out']]
                if a.get('frees') and a['frees'] not in s.locked:
                    s.locked.append(a['frees'])
                if a.get('level'):
                    s.need.append(a['level'])
                elif a['do'] == 'off' and any(
                    'level' in b and b['out'] == a['out'] for q in s.cfg['acts'][s.job].values() for b in q
                ):
                    s.held = []
            s.pause = s.t + 0.4
            return
        if not s.k and s._look():
            return  # at the start the lamps must be on first
        if s.k < len(seq):
            m = seq[s.k]
            plan = {**s.plan, **m['to'], **{n: z for n, z in s.left.items() if n in m['to']}}
            pair = s.aim.axes()  # axes that go to a measured or taught place, or come back from one
            to = {n: s.aim.target(n, plan, s.k) for n in [*m['to'], *(n for n in pair if n not in m['to'])]}
            to = {n: z for n, z in to.items() if n in m['to'] or abs(z - s.goal[n]) > s._near(n)}
            to = s.found(to, m)
            if s.latch:
                return
            for n, z in to.items():
                a = s.cfg['axes'][n]
                lo, hi = a['limits']
                more = s.over(n, a, m, pair)
                if s.job == BY_HAND and n in s.check:
                    more = 1e9  # nobody knows its place, so its count says nothing about its ends. jog() lets it through too
                if not lo - 0.01 - more <= z <= hi + 0.01 + more:
                    s.latch = f'{n}: target {z} outside {lo} to {hi}'
                    return
            no = s.veto(to)
            if no:
                s.latch = no
                return
            if any(s.heat.get(n, 0.0) > HOT for n in m['to']):
                s.cool = True
            if s.ticket is None:  # on the disk first, then the move
                s.ticket = s.j.put(
                    machine=s.name, job=s.trail[0] if s.hand and s.trail else s.job, step=s.k, at=dict(s.goal), to=to
                )
            if not s.j.safe(s.ticket):
                if s.since > 2.0:
                    s.latch = s.j.err or 'records are not written'
                return
            if s.cool:
                if any(s.heat.get(n, 0.0) > 0.7 * HOT for n in m['to']):
                    s.since = 0.0
                    return  # let it cool down
                s.cool = False
            s.plan = plan
            s.ticket = None
            s.moving = dict(to)
            s._share(to, m['seconds'])
            s.limit = 3 * m['seconds'] + 3 if all(s.cfg['axes'][n]['kind'] != 'hand' for n in m['to']) else 900.0
            s.since = 0.0  # a person gets a quarter of an hour
            s.send(to, m)


def kind(cfg):
    """A unit of a cell has its own class, all other machines share one."""
    if 'cell' not in cfg:
        return Machine
    import cells

    return cells.Unit


class Plant:
    """All machines, the safety input and the pairs that must not move at the same time."""

    def __init__(s, cfg, bus, journal=None, learned=None, eyes=None, live=False):
        s.bus = bus
        s.eyes = eyes
        s.live = live
        s.j = Journal(journal, live)
        s.m = {n: kind(c)(n, c, bus, s.j, learned) for n, c in cfg['machines'].items()}
        s.pairs = [tuple(p) for p in cfg['interlocks']]
        [setattr(m, 'eyes', eyes) for m in s.m.values()]

    def busy(s, n):
        return (
            bool(s.m[n].job) or s.m[n].state in ('RUN', 'STOPPING') or any(abs(v) > 0.5 for v in s.m[n].goal.values())
        )

    def ask(s, n, job, expect=None, teach=False):
        """Gives a machine its next job. Refused while its partner of an interlocked pair is away from home. teach: with a test piece, to teach its cameras."""
        m = s.m[n]
        if (
            any(n in p and s.busy(p[1 - p.index(n)]) for p in s.pairs)
            or m.job
            or m.state != 'READY'
            or m.hand
            or m.check
        ):
            return False
        if m.trail and any(abs(z) > 0.1 + m.cfg['axes'][a].get('inpos', 0) for a, z in m.goal.items()):
            return False  # a job was dropped on the way: home first, in hand mode
        if (m.held or m.locked) and not job.endswith('(way back)'):
            return False  # it still holds a piece: a person takes it, in hand mode
        if s.live and job.removesuffix(' (way back)') not in (JOB, *m.cfg.get('products', ())):
            return False  # the other lists are faults that the study plays through, for the computer only
        m.trail = None
        m.hold = ''
        m.homed = set()
        s.m[n].job = job
        s.m[n].k = 0
        s.m[n].refs = None
        s.m[n].acted = -1
        s.m[n].todo = []
        s.m[n].need = []
        s.m[n].expect = expect or {}
        s.m[n].looked = -1
        s.m[n].nr = s.m[n].tries = 0
        s.m[n].out = []
        s.m[n].teaching = teach
        s.m[n].saying = ''
        s.m[n].asking = None
        s.m[n].waited = 0.0
        s.m[n].serving = None
        s.m[n].served = -1
        s.m[n].at_wait = ''
        s.m[n].passed = -1
        s.m[n].again = {}
        s.m[n].left = {}
        s.m[n].cooked = [-1, 0, None]
        s.m[n].aim.clear()
        s.m[n].plan = dict.fromkeys(s.m[n].goal, 0.0) | s.m[n].goal
        return True

    def tick(s, dt=TICK):
        if s.eyes:
            s.eyes.tick()
        s.bus.step(dt)
        safe = s.bus.safety()
        for m in s.m.values():
            try:
                m.tick(safe, dt)
            except Exception as e:
                m.broke(e)

    def jog(s, n, axis, by, side=None):
        if any(n in p and s.busy(p[1 - p.index(n)]) for p in s.pairs):
            return 'its neighbour is moving or away from home'
        return s.m[n].jog(axis, by, side)

    def holding(s):
        """Machines that hold a piece by vacuum just now."""
        return [n for n, m in s.m.items() if m.held]


def settle(runs):
    """What every taught run showed alike becomes the condition; a sensor that differed between runs is not used at that step."""
    return {k: {n: v[0][n] if all(r[n] == v[0][n] for r in v) else None for n in v[0]} for k, v in runs.items()}
