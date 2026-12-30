"""What only the axis cell does: it exchanges trays with the lift, looks for holes, turns screws by their torque, and runs an axis in with its own motor.

cells.Unit takes these orders from here. They follow the rows of design/Axis/src/lists.py, and cells/steps.csv says which row gets which order.
A row of the played list only shows where the tools go. The way of a screw into its hole, with its torque, its force and its height, is done here:
  near    down to the mouth of the hole. Too much force: the screw stands on the metal, so it tries again a little beside
  bite    the first turn, slowly. Torque or force now: the thread is crossed. Back, and again
  run     down to two turns before the end, fast
  last    slowly, until the torque begins to rise
  tight   at a crawl, until the wanted torque
  height  the bit presses on the head: does it stand where it has to?
A screw that waits in its part, like those in the housing round a coupling, is met there: the key comes slowly until it stands in the head, goes back a little, and the first turn begins.
A bad screw does not stop the cell. The axis goes on and comes back to a person, with a record of each screw. Three bad ones after each other stop it.
Never yet run on hardware.
"""

import math

import runtime as R
import track

QUICK = 0.04  # s to stop a driver whose torque is right
FAR = 0.6  # mm that a hole may lie beside its place. More: the part lies wrong in its nest, or somebody has moved the camera
EASE = 0.15  # mm that a key goes back from the head of a waiting screw, so that it does not press on it while the thread takes hold
START, SNUG = (
    0.3,
    0.25,
)  # shares of the wanted torque: more than the first during the first turn means a crossed thread. From the second one on the head sits
TURN = dict(
    bite=240.0, run=600.0, last=240.0, tight=25.0
)  # degrees a second. The last one is slow because the ring is asked only some 15 times a second
SMALL = (
    1.3,
    0.5,
)  # a screw that wants less Nm than the first gets this much less speed, but never less than the share behind it: one that meets metal early gets its torque between two looks at the ring
UPTURN = 4000.0  # degrees/s2
BAD = 3  # screws after each other that are not right
SPARE = 1.5  # turns that a screw may need more than drawn
HARD, EASY = (
    1.15,
    0.4,
)  # shares of the wanted torque that the motor of a bit may show at most, and has to show at the end. Its current is a rough second look at the torque ring
RISE = 6  # looks until a bit turns evenly
SOUND = 0.85, 1.25  # shares of the wanted torque between which a screw is right
OFF = 0.12  # Nm that a torque ring may show without a load
NEARBY = 3.0  # mm before the probe at which the carriage of the axis slows down
SEARCH = 2.0  # turns of its motor a second while an axis looks for its home mark. From there it stops within QUICK, and a bought unit has only 2.5 mm left behind its mark
NEAR, FEEL = (
    5.0,
    1.0,
)  # mm/s of a bit before it meets metal, and when it looks for the height of a head. The program needs about 0.06 s to stop
STEP = 0.005  # mm: so fine does the motor of the axis turn back to find its play


def reach(run, home=None):
    """So far from its home mark the run-in brings an axis at the most: over its stroke, or on to the ball of the probe when that is not there. home: where the first axis of this kind has met it."""
    return max(run['stroke'] - 1.0, max((home or run['at']) - NEARBY, 0.5) + 4 * NEARBY)


def no_room(run):
    """'' when the run-in stays between the ends that its tray leaves free."""
    low, high = run['room']
    if low > -1.0:
        return f'its axis stands at its end {-low:.1f} mm behind its home mark: the look for the mark would run against it'  # fmt: skip
    if reach(run) > high + 0.01:
        return f'the run-in goes {reach(run):.1f} mm from the home mark, and the tray leaves {high:.1f} mm free'
    return ''


def second(rows, by, fixed):
    """The rows of a tray in the second place: the table goes so much further. fixed: moves to places that stand on the table itself, from AT_RACK in design/Axis/src/program.py."""
    out = []
    for r in rows:
        q = list(r)
        if 'Axis/X' in r[3] and r[2] not in fixed:
            q[3] = r[3] | {'Axis/X': round(r[3]['Axis/X'] - by, 4)}
        out.append(q)
    return out


def meet(cells):
    """The axis cell and its lift run in the same program and talk to each other."""
    if 'Axis' in cells and 'Lift' in cells:
        cells['Axis'].lift = cells['Lift']


class Orders:
    """Orders of the axis cell, for cells.Unit."""

    ran = None  # after the run-in: where the home mark of this axis stands
    trap = None  # what a move looks for: dict(see, hit). The axes stop as soon as it is there
    curve = None  # places and readings of the probe on its way along a rail

    def trays_new(s, r, cfg):
        """What the unit remembers between two jobs, from its record. The motors in the trays are no axes of the cell until their tray is run in."""
        s.spare = {n: a for n, a in cfg['axes'].items() if a.get('loose')}
        s.lying = dict(r.get('lying') or {})  # place -> [number of the job, name] of the tray that lies there
        s.homes = dict(r.get('homes') or {})  # kind of tray -> mm from its home mark to the probe, seen by a person
        s.holes = dict(r.get('holes') or {})
        s.empty, s.row_bad = False, r.get('row_bad', 0)
        return cfg | dict(axes={n: a for n, a in cfg['axes'].items() if n not in s.spare})

    def trays_known(s):
        return {k: v for k, v in dict(lying=s.lying, homes=s.homes, holes=s.holes, row_bad=s.row_bad).items() if v}

    def hooked(s, n):
        """While the hook holds a tray the table must not look for its home mark: its small way would pull at both."""
        return n == 'Axis/X' and max(abs(s.goal.get(k, 0.0)) for k in ('Axis/Pull', 'Axis/Hook')) > 0.5

    # --- moves that end when something is felt ---
    def creep(s, to, sec, see=None, even=None):
        """A small move of an order. see: name and numbers of a look, which is taken in every round. What it returns stops the move. even: share of the time for speeding up, for a long turn."""
        s.trap = dict(see=see, hit=None) if see else None
        s._go(to, sec)
        if even is not None:
            for n, z in to.items():
                a = s.cfg['axes'][n]
                [s.bus.move(d, z * a['per_mm'], sec, abs(z - s.goal[n]) * a['per_mm'], even) for d in a['drives']]
        s.seek = True
        return False

    def felt_stop(s):
        """Called in every round while the unit works."""
        t = s.trap
        if not t or not s.moving:
            return
        A = s.cfg['axes']
        if t['hit'] is None:
            t['hit'] = getattr(s, '_see_' + t['see'][0])(*t['see'][1:]) or None
            if t['hit']:
                for n in s.moving:
                    for d in A[n][
                        'drives'
                    ]:  # an axis on the tray slows down as fast as its motor can: stopped harder it lags, and that would count as a broken drive
                        soft = s.was.get(d, (0, 0, 0.0))[2] / A[n]['per_mm'] / A[n]['a'] if t['see'][0] in ('stiff', 'evenly') else 0.0  # fmt: skip
                        s.bus.halt(d, max(QUICK, soft))
        elif all(s.bus.standstill(d) for n in s.moving for d in A[n]['drives']):
            s.goal.update({n: round(s.stands(n), 4) for n in s.moving})
            s.moving, s.seek, s.since = {}, False, 0.0
            s.j.put(machine=s.name, job=s.job, step=s.k, at=dict(s.goal), out=[], broken=True)

    def hit(s):
        """What the last move has met, once."""
        t, s.trap = s.trap, None
        return t and t['hit']

    def judge(s, what, value, ok, why=''):
        """One line of the record. Only what is wrong goes into the result of the job."""
        s.j.note(machine=s.name, job=s.job, step=s.k, check=what, value=round(value, 4), ok=bool(ok))
        if not ok:
            s.results.append(dict(what=what, off=round(value, 4), ok=False, why=why))
        return ok

    # --- the lift ---
    def _neighbour(s, r, new):
        """want 0: the lift has a tray for us. 1: it waits for a finished one. -1: our shutter is shut again."""
        lift = s.cell.lift
        if r['want'] < 0:
            if lift:
                lift.shutter(False)
            return True
        if lift is None:
            s.latch = (
                'The program of the tray lift does not run on this computer: start run.py for Axis and Lift together'
            )
            return False
        o = lift.offers()
        s.doing = 'waits for the lift with ' + (
            'an empty place for the finished tray' if r['want'] else 'the next tray'
        )
        if o and o[1] != r['want']:
            s.doing = 'The lift stands ready for the other way: ' + ('take its tray out first' if r['want'] else 'it wants a finished tray and none is due')  # fmt: skip
        return bool(o) and o[1] == r['want'] and lift.shutter(True)

    def _lies(s, r, new):
        """Which tray lies where. Kept in the record, because no sensor can read what is on it."""
        if r['want']:
            s.lying[str(r['place'])] = [(s.spec or {}).get('nr'), s.job]
        else:
            s.lying.pop(str(r['place']), None)
        return True

    # --- the camera ---
    def _camera(s, r, new):
        import holes  # it needs cv2, and no other cell does

        q = s.nominal = s.nominal or dict(tries=0, t=s.t)
        cal = getattr(s.bus, 'cal', {}).get('camera')
        if not cal:
            s.latch = 'Nobody has measured where the camera stands: python cellbench.py Axis camera'
            return False
        s.doing = 'looks at the holes'
        if s.t - q['t'] < 0.3:  # nothing swings any more
            return False
        img = s.bus.picture(tuple(s.sig[r['what']]['at']), (s.job, s.k, q['tries'], q['t']))
        if img is None:
            if s.t - q['t'] > r['most']:
                s.latch = f"No picture comes: look at the cable of the camera and at its ring light ({r['what']})"
            return False
        got = holes.find(img, cal, r['see'])
        lost = {n: w for n, w in got.items() if isinstance(w, str)}
        if lost and q['tries'] < 2:
            q.update(tries=q['tries'] + 1, t=s.t)
            return False
        if lost:
            n, w = next(iter(lost.items()))
            s.latch = f'The camera does not find hole {n} of this tray, {w}: look whether a chip covers it, whether the parts lie right in their nests and whether the light is on ({r["what"]})'
            return False
        for n, (x, y) in got.items():
            if math.hypot(x, y) > FAR:
                s.latch = f'Hole {n} lies {math.hypot(x, y):.1f} mm beside its place: look how the part lies in its nest. If all parts look like that, somebody has moved the camera'
                return False
        s.holes = {str(n): list(q_) for n, q_ in got.items()} if r['first'] else s.holes | {str(n): list(q_) for n, q_ in got.items()}  # fmt: skip
        return True

    def aimed(s, to, m):
        """The place of a hole as the camera has seen it. A screw whose bit is still in it stays where it stands."""
        if m.get('kept'):
            return {n: s.goal[n] for n in to}
        if 'hole' not in m:
            return to
        q = s.holes.get(str(m['hole']))
        if q is None:
            s.latch = f"No picture has shown hole {m['hole']}: drop this job"
            return to
        out = dict(to)
        if 'Axis/X' in to:  # the table brings the hole under the tool, so it goes the other way
            out['Axis/X'] = round(to['Axis/X'] - q[0], 4)
        if 'Axis/Y' in to:
            out['Axis/Y'] = round(to['Axis/Y'] + q[1], 4)
        return out

    # --- screws ---
    def twist(s, r):
        v = s.sees(r['what'])
        return None if v is None else abs(v - (s.nominal or {}).get('zero', 0.0))

    def push(s, r):
        """N with which the bit presses on, without what the motor needs for its own slide."""
        v = s.sees(r['load'])
        return None if v is None else r['way'] * v - (s.nominal or {}).get('own', 0.0)

    def feel(s, r, limit, word, free=0.4):
        """Looks for a push. On the first bit of the way nothing stands before the tool: what the motor needs there is for its own slide, and only what comes on top counts."""
        return 'push', r, limit, word, free, dict(z=s.stands(r['axis']), L=[])

    # what a move looks for in each round. Names and numbers and no functions, so that a copy of the machine looks at its own signals
    def _see_push(s, r, limit, word, free, q):
        v = s.sees(r['load'])
        if v is None:
            return 'wire'
        if abs(s.stands(r['axis']) - q['z']) < free or not q['L']:
            q['L'].append(r['way'] * v)
            s.nominal['own'] = sorted(q['L'])[len(q['L']) // 2]
            return ''
        return s.push(r) >= limit and word

    def _see_over(s, r, x):
        v = s.twist(r)
        if v is None:
            return 'wire'
        return v >= x and 'torque' or s.works(r, 10) or (s.push(r) or 0) > r['press'] and 'force'

    def works(s, r, n):
        """The motor of the bit gives more than this screw may get. What it needs for itself shows at n looks, while the screw still turns freely. The very first ones do not count: it only begins to turn."""
        v, L = abs(s.sees(r['hard']) or 0.0), s.nominal.setdefault('free', [])
        if len(L) < n + RISE:
            L.append(v)
        Q = sorted(L[RISE:])
        return v >= HARD * r['value'] + (min(Q[len(Q) // 2], r['idle']) if len(Q) > 2 else r['idle']) and 'hard'

    def _see_tight(s, r):
        v = s.twist(r)
        s.nominal['top'] = max(s.nominal['top'], v or 0.0)
        return v is None and 'wire' or v >= 0.97 * r['value'] and 'torque' or s.works(r, 3)

    def _see_stiff(s, r):
        v = s.sees(r['what'])
        return 'wire' if v is None else abs(v) > 4 * r['value'] and 'stiff'

    def _see_mark(s, r, d):
        return s._see_stiff(r) or s.bus.met(d) is not None and 'mark'

    def _see_evenly(s, r, t, sec):
        """The torque counts while the axis runs evenly, and not while it speeds up."""
        if abs(s.t - t - sec / 2) < sec / 4:
            s.nominal['load'].append(abs(s.sees(r['what']) or 0.0))
        return s._see_stiff(r)

    def _see_ball(s, r):
        v = s.sees(r['what'])
        return 'wire' if v is None else v >= r['low'] and 'ball'

    def liar(s, r, met):
        """The ring and the motor do not agree: nobody knows how tight this screw is. '' or what to say."""
        v = s.sees(r['hard'])
        if v is None:
            return s.sig[r['hard']]['say'] + f" ({r['hard']})"
        if met == 'hard':
            return f"The motor of the driver works hard and {r['what']} shows only {s.twist(r):.2f} Nm: look at the ring and its wire, and tighten this screw by hand ({r['hard']})"
        if met == 'torque' and abs(v) < EASY * r['value'] - r['idle']:
            return f"{r['what']} shows the torque and the motor of the driver does not: hang the test weight on its lever, or look at the settings of the drive ({r['hard']})"
        return ''

    def zeroed(s, r, q):
        """The ring shows what it shows without a load. That is its zero for this screw."""
        v = s.sees(r['what'])
        if v is None:
            return s.fail(r)
        if s.t - q['t'] < 0.2:
            return False
        if abs(v) > OFF:
            s.latch = f"{r['what']} shows {v:.2f} Nm without a load: something touches the bit, or the ring has to be set to zero with the test weight. Look at it"
            return False
        q['zero'] = v
        if abs(s.sees(r['hard']) or 0.0) > 2 * r['idle']:
            s.latch = f"The motor of the driver works although nothing holds the bit: look at its gear ({r['hard']})"
            return False
        return True

    def spin(s, r, turns, how, feed=0.0, see=None):
        """Turns the bit, and follows the thread."""
        fast = TURN[how] * (min(max(r['value'] / SMALL[0], SMALL[1]), 1.0) if how == 'run' else 1.0)
        sec, up = track.even_time(abs(360.0 * turns), fast, UPTURN)
        to = {r['turn']: s.goal[r['turn']] + 360.0 * turns}
        if feed:
            to[r['axis']] = round(s.goal[r['axis']] + r['way'] * feed, 4)
        return s.creep(to, sec, see, up)

    def _seat(s, r, new):
        """The bit goes down into the head of the next screw while it turns slowly. No force: nothing stands there."""
        q = s.nominal = s.nominal or dict(z=s.goal[r['axis']], ph='look')
        if q['ph'] == 'look':
            q['ph'] = 'feel'
            z, sec = q['z'] + r['way'] * r['value'], max(r['value'] / 5.0, 0.3)
            return s.creep(
                {r['axis']: round(z, 4), r['turn']: s.goal[r['turn']] + 90.0}, sec, s.feel(r, r['low'], 'there')
            )
        met = s.hit()
        if met == 'wire' or s.sees(r['load']) is None:
            return s.fail(r | dict(what=r['load']))
        s.empty = not met
        if s.empty and r['must']:
            return s.fail(r | dict(what=r['load']))
        return True

    def _screw(s, r, new):
        """One screw from the mouth of its hole to its torque. See the head of this file."""
        q, z = s.nominal, s.goal[r['axis']]
        a, way, free = r['from'], r['way'], r['free']
        name = f"screw {r['nr']}"
        if q is None:
            q = s.nominal = dict(
                ph='zero', t=s.t, tries=0, turned=0.0, top=0.0, at={n: s.goal[n] for n in s.cfg['axes']}
            )
            if s.empty:
                s.empty = False
                return s.spoiled(
                    r,
                    name,
                    0.0,
                    f"No screw stood in its place in the plate, or the driver does not feel it: put one in by hand ({r['load']})",
                )
            if abs(z - a) > 0.05:  # there was a stop while this screw was on its way
                q['ph'] = 'away'
                q['why'] = 'The cell was stopped while it turned this screw: look at it and tighten it by hand'
        s.doing = f'turns {name}'
        want = r['value']
        ph, met = q['ph'], s.hit()
        if s.twist(r) is None or met == 'wire':
            return s.fail(r)
        if met == 'hard' or ph == 'tight' and met:
            s.latch = s.liar(r, met)
            if s.latch:
                return False
        if ph == 'zero':
            if not s.zeroed(r, q):
                return False
            q['ph'] = 'near'
            if r['held']:
                return s.creep({r['axis']: round(a + way * (free + 1.0), 4), r['turn']: s.goal[r['turn']] + 60.0}, (free + 1.0) / FEEL, s.feel(r, r['touch'], 'head'))  # fmt: skip
            return (
                s.creep(
                    {r['axis']: round(a + way * free, 4)},
                    max(free / NEAR, 0.3),
                    s.feel(r, r['press'], 'force', free / 3),
                )
                if free > 0.5
                else False
            )
        if ph == 'near' and r['held']:
            if not met:
                return s.spoiled(r, name, 0.0, f"Its head was not found: no screw waits there, or the key is not on the bit ({r['load']})")  # fmt: skip
            q['ph'] = 'ease'
            return s.creep({r['axis']: round(z - way * EASE, 4)}, 0.3)
        if ph in ('near', 'ease'):
            if met:
                return s.once_more(r, q, 'does not find its hole')
            q['ph'] = 'bite'
            return s.spin(r, 1.0, 'bite', r['low'], ('over', r, START * want))
        if ph == 'bite':
            if met:
                return s.once_more(r, q, 'does not go into its thread')
            q['ph'], q['turned'] = 'run', 1.0
            n = r['turns'] - 3.0
            return s.spin(r, n, 'run', n * r['low'], ('over', r, START * want)) if n > 0 else False
        if ph == 'run':
            q['ph'] = 'last'
            if not met:
                q['turned'] = max(r['turns'] - 2.0, 1.0)
                n = 2.0 + SPARE
                q['from'] = s.goal[r['turn']]
                return s.spin(r, n, 'last', n * r['low'], ('over', r, SNUG * want))
            q['from'], met = s.goal[r['turn']], met
        if ph in ('run', 'last'):
            if not met:
                return s.spoiled(r, name, 0.0, 'It turns without a torque: its thread is stripped, or it is missing', q)
            q['ph'], q['top'] = 'tight', 0.0
            return s.spin(r, 0.6, 'tight', 0.0, ('tight', r))
        if ph == 'tight':
            if met != 'torque':
                return s.spoiled(r, name, q['top'], f"It gives way at {q['top']:.2f} Nm: its thread is stripped", q)
            q.update(ph='rest', t=s.t)
        if ph in ('tight', 'rest'):
            q['top'] = max(q['top'], s.twist(r))
            if s.t - q['t'] < 0.3:
                return False
            q['ph'] = 'height'
            return s.creep({r['axis']: round(s.goal[r['axis']] - way * 0.6, 4)}, 0.3)
        if ph == 'height':
            q['ph'] = 'judge'
            return s.creep({r['axis']: round(z + way * 2.4, 4)}, 2.4 / FEEL, s.feel(r, r['touch'], 'head', 0.3))
        if ph == 'judge':
            high = way * (r['to'] - z)  # more than 0: the head stands too high
            v = q['top']
            if not met:
                return s.spoiled(r, name, v, f"Its head was not found: look at it ({r['load']})", q)
            s.j.note(machine=s.name, job=s.job, step=s.k, check=f'{name} height', value=round(high, 3), ok=abs(high) <= r['high'])  # fmt: skip
            if abs(high) > r['high']:
                return s.spoiled(r, name, v, f"Its head stands {abs(high):.2f} mm too {'high' if high > 0 else 'low'}: it is crossed, too long or the wrong one", q)  # fmt: skip
            if not SOUND[0] <= v / want <= SOUND[1]:
                return s.spoiled(r, name, v, f'It got {v:.2f} Nm and not {want:g}', q)
            s.judge(name, v, True)
            s.row_bad = 0
            return True
        if ph == 'away':  # off the screw, then on with the next one
            if abs(z - a) > 0.05:
                return s.creep({r['axis']: a}, 0.6)
            to = {n: q['at'][n] for n in r['side'] if abs(s.goal[n] - q['at'][n]) > 0.004}
            if to:
                return s.creep(to, 0.3)
            return s.spoiled(r, name, q['top'], q['why'])
        if ph == 'again':  # off the metal, a little beside, and once more
            if abs(z - a) > 0.05:
                return s.creep({r['axis']: a, r['turn']: s.goal[r['turn']] - 540.0}, 0.9)
            i, by = (q['tries'] - 1) % 2, r['beside'] * (1 if q['tries'] % 4 in (1, 2) else -1) * (not r['held'])
            q.update(ph='zero', t=s.t)
            return s.creep({n: round(q['at'][n] + by * (k == i), 4) for k, n in enumerate(r['side'])}, 0.3)
        raise ValueError(ph)

    def once_more(s, r, q, why):
        """This place was wrong. A little beside, as often as the plan allows."""
        q['tries'] += 1
        if q['tries'] <= r['retry']:
            q['ph'] = 'again'
            return False
        s.latch = f"Screw {r['nr']} {why}, also not a little beside: open the hatch, take the screw off the bit, and look at hole and part. Then press Go on, the cell leaves this screw out ({r['what']})"
        return False

    def spoiled(s, r, name, v, why, q=None):
        """This screw is not right. The axis comes back to a person, and the cell goes on."""
        s.judge(name, v, False, f'{name}: {why}')
        s.row_bad += 1
        if s.row_bad >= BAD:
            s.row_bad = 0
            s.latch = f'{BAD} screws after each other are not right, the last one: {why}. Look at the bit, at the torque ring and at the parts. After Go on the cell works on, and the axis comes back to a person ({r["what"]}, {r["load"]})'
        return True

    def _tighten(s, r, new):
        """A clamp screw that is in already: the bit finds its head and turns until the torque is right."""
        q = s.nominal
        name = f"clamp screw {r['nr']}"
        want = r['value']
        s.doing = f'turns {name}'
        if q is None:
            q = s.nominal = dict(ph='zero', t=s.t, top=0.0)
            if (
                abs(s.goal[r['axis']] - r['to']) > 0.05
            ):  # there was a stop while the bit pulled: it is wedged in the head, so it turns back before it goes off and begins again
                q['ph'] = 'loose'
                return s.creep({r['turn']: s.goal[r['turn']] - 90.0}, 0.8)
        met = s.hit()
        if s.twist(r) is None or met == 'wire':
            return s.fail(r)
        if met == 'hard' or q['ph'] == 'tight' and met:
            s.latch = s.liar(r, met)
            if s.latch:
                return False
        if q['ph'] == 'loose':
            q.update(ph='zero', t=s.t + 0.6)
            return s.creep({r['axis']: r['to']}, 0.6)
        if q['ph'] == 'zero':
            if not s.zeroed(r, q):
                return False
            q['ph'] = 'find'
            return s.creep({r['axis']: round(s.goal[r['axis']] + r['way'] * 2.5, 4), r['turn']: s.goal[r['turn']] + 60.0}, 0.6, s.feel(r, r['touch'], 'there'))  # fmt: skip
        if q['ph'] == 'find':
            if not met:
                return s.spoiled(
                    r,
                    name,
                    0.0,
                    f"Its head was not found: look whether the hub stands with its screw upwards ({r['load']})",
                )
            q['ph'] = 'tight'
            return s.spin(r, r['turns'] + SPARE, 'tight', 0.0, ('tight', r))
        if met != 'torque':
            return s.spoiled(r, name, q['top'], f"It gives way at {q['top']:.2f} Nm: its thread is stripped, or it was not in", q)  # fmt: skip
        s.judge(name, q['top'], True)
        s.row_bad = 0
        return True

    # --- the rail ---
    def _trace(s, r, new):
        """The ball lies at the rail. From now on what it shows is kept with the place."""
        s.curve = []
        return True

    def _straight(s, r, new):
        """How far the rail runs beside the straight line between its ends."""
        L, s.curve = s.curve, None
        if not L:  # there was a stop on the way
            s.judge('the rail', 0.0, False, 'The cell was stopped while it measured this rail: measure it by hand')
            return True
        if len(L) < 5 or L[-1][0] - L[0][0] < 1.0:
            return s.fail(r)
        (a, u), (b, v) = L[0], L[-1]
        off = [w - u - (v - u) * (y - a) / (b - a) for y, w in L]
        wide = 1000 * (max(off) - min(off))
        s.judge('bow of the rail, um', wide, wide <= r['value'], f'The rail runs {wide:.0f} um beside a straight line, {r["value"]:g} are allowed: press it against the edge and tighten it again')  # fmt: skip
        return True

    # --- the finished axis ---
    def plug(s, n):
        """The motor of the axis in the tray. It is there only while this tray is run in."""
        if n not in s.cfg['axes']:
            s.cfg['axes'][n] = a = s.spare[n]
            s.goal[n] = round(s.bus.position(a['drives'][0]) / a['per_mm'], 3)
            for d in a['drives']:
                s.bus.clear(d)

    def unplug(s):
        for n in s.spare.keys() & s.cfg['axes'].keys():
            for d in s.cfg['axes'][n]['drives']:
                s.bus.torque(d, False)
                s.bus.brake(d, False)
            del s.cfg['axes'][n]
            s.goal.pop(n, None)
            s.check.pop(n, None)

    def mm(s, r, z):
        """Degrees of the motor for a place of the carriage, mm from its home mark."""
        return round(s.nominal['mark'] + 360.0 * z / r['lead'], 3)

    def went(s, r, mm, speed):
        a = s.spare[r['motor']]
        return track.even_time(abs(mm) * 360.0 / r['lead'], min(speed * 360.0 / r['lead'], 0.9 * a['v']), a['a'])

    def _runin(s, r, new):
        """The axis goes to and fro with its own motor. It needs little torque when it is well built."""
        n, q = r['motor'], s.nominal
        if q is None:
            q = s.nominal = dict(ph='plug', t=s.t)
            s.plug(n)
        a = s.cfg['axes'][n]
        d = a['drives'][0]
        nm = lambda: abs(s.sees(r['what']) or 0.0)
        stiff = 'stiff', r
        met = s.hit()
        s.doing = 'runs the axis in'
        back = 'hand it back to a person'
        if met == 'stiff' and q['ph'] == 'mark':
            s.judge(
                'home mark',
                nm(),
                False,
                f'The home switch of the axis never came: the axis is blocked, or it ran against its end. Hand it back to a person',
            )
            return s.done_with(r)
        if met == 'stiff':
            s.judge('run-in, Nm', nm(), False, f'The axis is blocked or far too stiff: {back}')
            return s.done_with(r)
        if met == 'wire':
            return s.fail(r)
        if q['ph'] == 'plug' and (why := no_room(r)):
            s.judge('room of the run-in', 0.0, False, f'{why[0].upper()}{why[1:]}. Hand it back to a person')
            return s.done_with(r)
        if q['ph'] == 'plug':
            if s.bus.enabled(d):
                q['ph'] = 'mark'
                s.bus.met(d, True)
                way = r['stroke'] + 40.0
                sec, up = s.went(r, way, SEARCH * r['lead'])
                return s.creep({n: round(s.goal[n] - 360.0 * way / r['lead'], 3)}, sec, ('mark', r, d), up)  # fmt: skip
            if s.t - q['t'] > 3.0:
                s.latch = f"The motor of the axis in place {r['place']} does not answer: look whether it is plugged into the tray and whether the pins of the tray are clean ({s.bus.error(d) or n})"
            return False
        if q['ph'] == 'mark':
            if not met:
                s.judge('home mark', 0.0, False, f'The home switch of the axis never came: {back}')
                return s.done_with(r)
            q.update(ph='run', mark=s.bus.met(d) / a['per_mm'], i=0, load=[])
        if q['ph'] == 'run':
            if q['i'] < 2 * r['times']:
                z = 1.0 if q['i'] % 2 else r['stroke'] - 1.0
                here = (s.goal[n] - q['mark']) * r['lead'] / 360.0
                sec, up = s.went(r, z - here, r['speed'])
                q['i'] += 1
                return s.creep({n: s.mm(r, z)}, sec, ('evenly', r, s.t, sec), up)
            v = sum(q['load']) / max(len(q['load']), 1)
            s.judge('run-in, Nm', v, 0.02 * r['value'] < v <= r['value'], f'The axis needs {v:.3f} Nm to run, {r["value"]:.3f} are allowed: a bearing is pressed too hard or something is askew. Hand it back to a person' if v > r['value'] else f'The motor of the axis needs next to no torque: its coupling or its belt is loose. Hand it back to a person')  # fmt: skip
            q['ph'] = 'place'
            z = max(min(s.homes.get(r['kind']) or r['at'], r['at'] + NEARBY) - NEARBY, 0.5)
            here = (s.goal[n] - q['mark']) * r['lead'] / 360.0
            sec, up = s.went(r, z - here, r['speed'])
            return s.creep({n: s.mm(r, z)}, sec, stiff, up)
        s.ran = dict(mark=q['mark'])
        return True

    def done_with(s, r):
        s.ran = None
        s.unplug()
        return True

    def _play(s, r, new):
        """The carriage of the axis comes to the ball of the probe and goes back. Where it comes says whether the home mark is right, and how late it goes back is the play."""
        n, q = r['motor'], s.nominal
        if s.ran is None or n not in s.cfg['axes']:  # the run-in has said already what is wrong, or there was a stop
            if n in s.cfg['axes'] or not any(
                k['what'] in ('run-in, Nm', 'home mark', 'room of the run-in') for k in s.results
            ):
                s.judge('play', 0.0, False, 'The cell was stopped before it had measured the play of this axis: hand it back to a person')  # fmt: skip
            return s.done_with(r)
        if q is None:
            q = s.nominal = dict(ph='come', mark=s.ran['mark'], back=0.0)
        ball = lambda: s.sees(r['what'])
        if ball() is None:
            return s.fail(r)
        met = s.hit()
        z = (s.goal[n] - q['mark']) * r['lead'] / 360.0
        s.doing = 'measures the play of the axis'
        if q['ph'] == 'come':
            if ball() >= r['low']:
                return s.fail(r | dict(say='The ball is pushed before the carriage of the axis comes: look what stands before the probe'))  # fmt: skip
            q['ph'] = 'there'
            sec, up = s.went(r, 4 * NEARBY, 2.0)
            return s.creep({n: s.mm(r, min(z + 4 * NEARBY, r['room'][1]))}, sec, ('ball', r), up)  # fmt: skip
        if q['ph'] == 'there':
            if met != 'ball':
                s.judge('home mark', z, False, f"The carriage does not come to the probe: its home mark stands at another place than on the drawing, or the ball does not move ({r['what']})")  # fmt: skip
                return s.done_with(r)
            z -= ball()
            known = s.homes.get(r['kind'])
            if known is None and abs(z - r['at']) > NEARBY:  # the next ones would leave the room of their tray
                s.judge('home mark', z, False, f"The probe has met this axis {z:.1f} mm behind its home mark, and its drawing says {r['at']:g}: look where its home switch sits. Hand it back to a person")  # fmt: skip
                return s.done_with(r)
            if known is None:
                s.judge('home of a new kind', z, False, f'The first axis of this kind: look whether its home mark stands right, {z:.2f} mm before the place at which the probe has met it. Then press Done, and the cell compares the next ones with it')  # fmt: skip
                s.results[-1]['kind'] = r['kind']
            else:
                s.judge('home mark, mm', z - known, abs(z - known) <= r['home'], f'The home mark stands {z - known:+.2f} mm beside its place, {r["home"]:g} are allowed')  # fmt: skip
            q['ph'] = 'more'
            return s.creep({n: s.mm(r, (s.goal[n] - q['mark']) * r['lead'] / 360.0 + 0.15)}, 0.3)
        if q['ph'] == 'more':
            q.setdefault('t', s.t)
            if s.t - q['t'] < 0.3:
                return False
            q.update(ph='back', first=ball(), z=z)
        if ball() < q['first'] - 0.004 or q['back'] >= 0.4:
            um = 1000 * max(q['back'] - (q['first'] - ball()), 0.0)
            s.judge('play, um', um, um <= r['high'], f'The axis has {um:.0f} um of play, {r["high"]:g} are allowed: a nut or a clamp is loose')  # fmt: skip
            q['ph'] = 'home'
        if q['ph'] == 'home':
            if z > 1.5:
                sec, up = s.went(r, z - 1.0, r['speed'])
                return s.creep({n: s.mm(r, 1.0)}, sec, None, up)
            return s.done_with(r)
        q['back'] = round(q['back'] + STEP, 4)
        return s.creep({n: s.mm(r, q['z'] - q['back'])}, 0.12)
