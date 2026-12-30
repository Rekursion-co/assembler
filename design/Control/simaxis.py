"""What happens in the axis cell without hardware: trays, screws with their threads, holes under the camera, bearings that go in hard, and the finished axis with its motor. For simcell.py.

The model knows what the program tries (its order of now) and answers with what the real thing would show: force, torque, a picture, a switch. It never tells the program what is wrong.
Stiffness and friction are chosen near what design/Axis/inputs/process.csv says. Not exact physics.
"""

import math

import holes

SPRING = 200.0  # N for each mm that a bit goes on after it has met a head
NOBODY = 'no motor answers'
GIVES = 1.5  # mm that the motor of an axis may turn on after its carriage has met its end, before something bends. Assumption
BITE = 40.0  # degrees from the first torque until the wanted one: a short screw in metal
WORDS = ('onto the shaft', 'onto both shafts', 'pushes it onto the rail', 'against block and motor', 'over the pulleys')


# where the camera really stands, and what the bench test has found of it
EYE = holes.CAL | dict(x=0.5, y=-0.5, high=holes.HIGH + 2.0, px=18.2, turn=0.7, ax=0.3, ay=-0.1)
FOUND = holes.learn(holes.draw(EYE, holes.card(), noise=2.0, each={0: (0.02, -0.01), 5: (-0.02, 0.02)}))
assert not isinstance(FOUND, str), FOUND
CAL = FOUND[0]


class Neighbour:
    """The tray lift, when the axis cell is played alone. It is always ready after some seconds."""

    def __init__(s, bench):
        s.bench, s.since, s.open, s.dead = bench, None, False, False

    def offers(s):
        r = s.bench.order()
        if s.dead or s.open or not r or r['do'] != 'neighbour' or r['want'] < 0:
            s.since = None
            return None
        s.since = s.since if s.since is not None else s.bench.w.bus.now
        return ('the lift stands ready', r['want']) if s.bench.w.bus.now - s.since > 2.0 else None

    def swings(s, by):
        return True

    def shutter(s, opens):
        if opens and not s.offers():
            return False
        s.open = opens
        return True


class Bench:
    def __init__(s, w):
        s.w = w
        s.lift = Neighbour(s)
        s.lies = 0.17, -0.12  # mm that the parts lie beside their place, in the nest
        s.aside = 0.12, -0.1  # the same for the lying driver, which no camera helps
        s.fault = {}  # number of a screw -> what is wrong with it
        s.trays = {1: False, 2: False}
        s.eye = EYE
        s.camera = {}  # what the picture shows besides: see holes.draw
        s.moved = (
            {}
        )  # number of a hole -> mm by which it lies elsewhere along the rail, because another rail lies there. None: it has no hole near
        s.screw = s.key = None
        s.grip = None  # mm at which the jaws have met something
        s.hooked, s.held = False, None  # held: where the table stood when the hook went out
        s.drag, s.play, s.off, s.bow = (
            0.055,
            0.006,
            0.4,
            0.02,
        )  # Nm, mm, mm by which the home mark stands beside its drawn place, mm
        s.axis = None  # the axis in the tray: angle of its motor at the home mark, place of its carriage
        s.old, s.v, s.t = {}, {}, 0.0
        s.pics = {}

    # --- what the program does now ---
    def unit(s):
        p = s.w.plant
        return p and next((m for m in p.m.values() if m.cfg.get('cell') == 'Axis'), None)

    def order(s):
        m = s.unit()
        if not m or not m.job or m.job not in m.cfg['recipe']:
            return None
        L = m.cfg['recipe'][m.job].get(str(m.k), ())
        i = m.cooked[1] if m.cooked[0] == m.k else 0
        return L[i] if i < len(L) else None

    def row(s, by=0):
        """Station and words of the row that comes now, or of the one before it."""
        m = s.unit()
        L = m.cfg['moves'].get(m.job) or () if m else ()
        k = m.k + by if m else 0
        return tuple(L[k]['what'].split(': ', 1)) if 0 <= k < len(L) else ('', '')

    def z(s, n):
        return s.w.z(f'Axis/{n}')

    def coming(s):
        """Number of the screw that is taken from the plate now."""
        m = s.unit()
        Q = m.cfg['recipe'][m.job]
        return next((r['nr'] for k in range(m.k, len(m.cfg['moves'][m.job])) for r in Q.get(str(k), ()) if r['do'] == 'screw'), 0)  # fmt: skip

    # --- each round ---
    def step(s, dt):
        w, m = s.w, s.unit()
        if m is None:
            return
        s.t += dt
        for n in ('X', 'Y', 'Upright', 'Side', 'Pull', 'Hook', 'Shutter', 'Grip', 'Upright turn', 'Side turn'):
            z = s.z(n)
            s.v[n], s.old[n] = (z - s.old.get(n, z)) / dt, z
        st, now = s.row()
        out = 'finished' in now or now in ('pushes it out', 'hook comes in', 'shutter closes behind it') or s.row(-1)[1] in ('pushes it out',)  # fmt: skip
        par = (m.spec or {}).get('par', {})
        place = (par.get('out') or int((m.spec or {}).get('list', '1')[-1:].replace(' ', '1') if (m.spec or {}).get('list', '').startswith('tray of') else 0) or 1) if out else par.get('place', 1)  # fmt: skip
        L = w.bus.w.get('Lift')
        # the hook and the tray
        down = s.z('Hook') < -10
        if not down:
            s.hooked = False
        elif 'hook' not in w.gone and not s.hooked:
            s.hooked = (L.strips if L and L.plant else 'tray' not in w.gone) if s.z('Pull') < -855 else s.trays[place] if s.z('Pull') > -2 else False  # fmt: skip
        if (
            s.hooked
            and s.v['Pull']
            and s.z('Pull') > -2
            and st == 'load'
            and now != 'pushes it out'
            and not s.trays[place]
        ):
            s.trays[place] = 'crooked' not in w.gone
            s.new_axis(m, place)
            if L and L.plant:
                L.strips = False
        if s.hooked and s.z('Pull') < -20 and s.v['Pull'] < 0:
            s.trays[place] = False
            if L and L.plant and s.z('Pull') < -855:
                L.strips = True
        out = abs(s.z('Pull')) > 5 or s.z('Hook') < -5
        s.held = (s.z('X') if s.held is None else s.held) if out else None
        if out and abs(s.z('X') - s.held) > 0.3:  # power that comes back moves it by some hundredths
            w.harm = w.harm or 'the table moved while the hook held its tray'
        if s.z('Pull') < -5 and s.v['Shutter'] < -1:
            w.harm = w.harm or 'the shutter closed on the hook'
        if L and L.plant:
            L.open = s.z('Shutter') > 1.0
            w.open = L.open and not L.shut
        # screws
        r = s.order()
        key = (m.job, m.k, r['do']) if r and r['do'] in ('screw', 'tighten', 'seat') else None
        if key != s.key:
            s.key, s.screw = key, None
            if key:
                kind = s.fault.get(r['nr'] if 'nr' in r else s.coming(), '')
                s.screw = dict(kind=kind, n=0.0, at=None, top=0.0, z0=m.planned(m.job, m.k)[r['axis']])
        if s.screw and r:
            s.turning(m, r)
        # the jaws
        if r and r['do'] == 'squeeze' and r['what'] == 'Grip load' and s.grip is None and 'part' not in w.gone:
            s.grip = m.planned(m.job, m.k)['Axis/Grip'] + 0.15
        if 'open' in now or 'leaves' in now and m.moving or 'lost' in w.gone and s.row(-1)[1] == 'up':
            s.grip = None
        s.run(dt)

    def turning(s, m, r):
        q, w = s.screw, s.w
        n = r['turn'].split('/')[1]
        a = s.z(n)
        q['depth'] = d = r['way'] * (s.z(r['axis'].split('/')[1]) - q['z0'])
        if r['do'] == 'seat':
            q['push'] = (
                0.0 if q['kind'] == 'missing' or 'bit' in w.gone and r.get('must') else SPRING * max(d - 1.4, 0.0)
            )
            return
        want = r['value']
        if r['do'] == 'tighten':
            q['push'] = SPRING * max(d - 1.6, 0.0) if q['kind'] != 'missing' else 0.0
            if q['at'] is None and q['push'] > 5:
                q['at'] = a
            if d < 0.5 or q['at'] is not None and a < q['most'] - 45:  # the bit turned back: the screw is loose again
                q['at'], q['n'] = None if d < 0.5 else a, 0.0
            q['most'] = a if q['at'] is None else max(q.get('most', a), a) if q['n'] else a
            q['n'] = max(q['n'], (a - q['at']) / 360) if q['at'] is not None else 0.0
            end = 0.25
        else:
            plan = m.planned(m.job, m.k)
            side = 'Y' if r['axis'] == 'Axis/Upright' else 'Side'
            e = s.lies if side == 'Y' else s.aside
            more = 0.5 if q['kind'] == 'beside' else 3.0 if q['kind'] == 'nowhere' else 0.0
            miss = math.hypot(plan['Axis/X'] - s.z('X') - e[0] + more, s.z(side) - plan[f'Axis/{side}'] - e[1])
            q['miss'] = miss
            free = r['free']
            if d < free - 1.2:
                q['at'], q['n'] = None, 0.0
            if miss >= 0.5 or q['kind'] == 'missing':
                q['push'] = SPRING * max(d - free + 0.8, 0.0) if q['kind'] != 'missing' else 0.0
                q['torque'] = 0.0
                return
            if q['at'] is None and d > free - 0.5:
                q['at'] = a
            q['n'] = max(q['n'], (a - q['at']) / 360) if q['at'] is not None else 0.0
            end = r['turns'] - (3.0 if q['kind'] == 'long' else 0.0)
            head = free + r['low'] * (min(q['n'], end) if q['kind'] != 'crossed' else 0.2)
            q['push'] = SPRING * max(d - head, 0.0)
        got = 0.03
        if q['kind'] == 'crossed' and r['do'] == 'screw':
            got = 0.7 * want * min(q['n'], 1.0)
        elif q['n'] > end:
            got += want * (q['n'] - end) * 360 / BITE
            got = min(got, 0.4 * want) if q['kind'] == 'stripped' else got
        q['torque'] = got
        q['top'] = max(q['top'], got)
        if q['top'] > max(1.5 * want, want + 0.35):
            w.harm = w.harm or f"screw {r['nr']} got {q['top']:.1f} Nm instead of {want:g}"

    # --- the axis in the tray ---
    def drawn(s, name):
        """What the drawing of this tray says about its axis: stroke, place of the ball, and the ends of its way. Trays without a run-in have none."""
        L = s.w.q['lists'].get((name or '').split(', place')[0], ())
        return next((r[9]['run'] for r in L if len(r) > 9 and r[9] and 'run' in r[9]), dict(at=s.w.q['values']['home_at_mm'], stroke=100.0, room=[-6.0, 100.0]))  # fmt: skip

    def mark(s, name):
        """mm from the home mark of this axis to the place at which it meets the probe. name: of its list."""
        return s.drawn(name)['at'] + s.off

    def homes(s, work):
        """What the cell knows when a person has looked at the first axis of each kind."""
        return {w[1]: s.mark(w[1]) for w in work}

    def new_axis(s, m, place):
        lead = (m.spec or {}).get('par', {}).get('lead', 5.0)
        a = s.w.z(f'Axis/Tray motor {place}')
        run = s.drawn((m.spec or {}).get('list'))
        c = min(60.0, 0.6 * run['stroke'])  # where its carriage stands when a person lays it in
        s.axis = dict(place=place, lead=lead, zero=a - 360.0 * c / lead, c=c, room=run['room'], v=0.0, mark=run['at'] + s.off)  # fmt: skip

    def run(s, dt):
        q, w = s.axis, s.w
        for i in (1, 2):
            d = w.bus.d[w.axis[f'Axis/Tray motor {i}']['drives'][0]]
            if d['err'] in ('', NOBODY):
                d['err'] = NOBODY if 'plug' in w.gone or not s.trays[i] else ''
        if not q:
            return
        n = f"Axis/Tray motor {q['place']}"
        x = (w.z(n) - q['zero']) * q['lead'] / 360.0
        old, was = q['c'], q.get('x', x)
        q['c'] = min(max(q['c'], x - s.play), x) if s.play < 90 else q['c']
        q['x'], q['v'] = x, (x - was) / dt
        d = w.bus.d[w.axis[n]['drives'][0]]
        if (old > 0) != (q['c'] > 0) and 'mark' not in w.gone:
            d['met'] = (q['zero'] + 360.0 * (x - q['c']) / q['lead']) * d['per'] + d['e']
        if d['on'] and x < q['room'][0] - GIVES:
            w.harm = w.harm or 'the motor of the axis pushed its carriage hard against its end'
        if d['on'] and q['c'] > q['room'][1] + 0.05:
            w.harm = w.harm or 'the axis ran further than its tray has room for'

    def at_mark(s, place, angle):
        """The home switch of the axis in this place, at this very moment: a real drive asks it far more often than the cell takes a step."""
        q = s.axis
        if not q or q['place'] != place or 'mark' in s.w.gone or s.play > 90:
            return False
        x = (angle - q['zero']) * q['lead'] / 360.0
        return min(max(q['c'], x - s.play), x) <= 0

    # --- what the sensors say ---
    def shown(s, n):
        w = s.w
        noise = w.bus.rng.uniform
        if n.endswith('torque ring'):
            r = s.order()
            mine = r and s.screw and r.get('turn', '').split(' turn')[0].endswith(n.split()[0])
            return 0.02 + noise(-0.004, 0.004) + (s.screw.get('torque', 0.0) if mine else 0.0)
        if n.endswith('turn load'):  # the motor feels the torque too, whatever the ring says
            r = s.order()
            mine = r and s.screw and r.get('turn', '').endswith(n[:-5])
            return (
                0.15 * (abs(s.v.get(n[:-5], 0.0)) > 1.0)
                + noise(-0.05, 0.05)
                + (s.screw.get('torque', 0.0) if mine else 0.0)
            )
        way = lambda a, e: 0.0 if abs(s.v.get(a, 0.0)) < 0.05 else math.copysign(e, s.v[a])  # noqa: E731
        r = s.order()
        push = s.screw.get('push', 0.0) if s.screw and r else 0.0
        if n == 'Upright load':
            return 8.0 + way('Upright', 4.0) + noise(-1, 1) - (push if r and r.get('axis') == 'Axis/Upright' else 0.0)
        if n == 'Y load':
            f = way('Y', 9.0) + noise(-2, 2) + (push if r and r.get('axis') == 'Axis/Y' else 0.0)
            now = s.row()[1]
            if s.v.get('Y', 0.0) > 0.05 and (r is None or s.unit().moving):
                if now in WORDS:
                    f += 0.0 if 'numb' in w.gone else 120.0 if 'stick' in w.gone else 7.0
                if now == 'presses them into the block':
                    f += 0.0 if 'loose fit' in w.gone else 260.0 if 'tight fit' in w.gone else 55.0
            return 0.0 if 'numb' in w.gone else f
        if n == 'Grip load':
            return noise(-1, 1) + (0.0 if s.grip is None else min(max(s.z('Grip') - s.grip, 0.0) * 80.0, 150.0))
        if n == 'Pull load':
            return way('Pull', 28.0 if s.hooked else 1.5) * (2.2 if 'hard' in w.gone else 1.0)
        if n.startswith('Tray sensor'):
            return s.trays[int(n[-1])]
        slip = 0.9 if 'shutter' in w.gone else 1.0
        if n == 'Shutter shut switch':
            return s.z('Shutter') < 1.0
        if n == 'Shutter open switch':
            return s.z('Shutter') * slip > 318.0
        if n.startswith('Tray motor'):
            q = s.axis
            if not q or int(n.split()[2]) != q['place'] or abs(q['v']) < 0.05:
                return 0.0
            return 0.42 if q['x'] < q['room'][0] else s.drag + noise(-0.003, 0.003)
        if n == 'Probe body':
            return max(s.ball(), 0.0) + noise(-0.0005, 0.0005)
        raise KeyError(n)

    def ball(s):
        """mm that something pushes the ball."""
        m, now, was = s.unit(), s.row()[1], s.row(-1)[1]
        if s.z('Probe') > -5 or 'ball' in s.w.gone:
            return 0.0
        if 'touches the rail' in (now, was) or now in ('along the rail', 'back') and s.row()[0] == 'rail':
            L = m.cfg['moves'][m.job]
            k = next(k for k in range(m.k, -1, -1) if L[k]['what'] == 'rail: touches the rail')
            x = L[k]['to']['Axis/X'] + 0.3 + 0.08  # the row stops 0.3 mm before the drawn place
            y = s.z('Y')
            a, b = m.planned(m.job, k)['Axis/Y'], next(q['to']['Axis/Y'] for q in L[k + 1 :] if 'Axis/Y' in q['to'])
            return 0.0 if 'rail' in s.w.gone else s.z('X') - x + s.bow * math.sin(math.pi * (y - a) / (b - a))
        if was in ('touches the nut', 'touches the carriage') and s.axis:
            return min(s.axis['c'] - s.axis['mark'], 1.5)
        return 0.0

    def picture(s):
        m, r = s.unit(), s.order()
        if 'Camera' in s.w.dead or not r or r['do'] != 'camera':
            return None
        k = m.job, m.k, repr(s.camera), s.lies
        if k not in s.pics:
            see = [[h, x, y + (s.moved.get(h) or 0.0), *more] for h, x, y, *more in r['see'] if s.moved.get(h, 0.0) is not None]  # fmt: skip
            s.pics = {k: holes.draw(s.eye, see, s.lies, **s.camera)}
        return s.pics[k]


# --- how long a tray takes ---
def takes(name):
    """Minutes of the cell for one kind of tray, alone and without a fault: it fetches the tray, does the work and brings the tray out with the next one."""
    import shop, simcell

    P, B, K, man = simcell.world(['Axis'], 0.02)
    q = K['Axis'].q
    S = shop.shop(K['Axis'])
    S.care.rest()
    S.unit().homes = B.w['Axis'].own.homes(q['work'])
    w = next(w for w in q['work'] if w[1] == name)
    for i in range(2):  # the second one also takes the first one out
        S.add(f'{i} {name}', dict(list=name, par=w[2]))
    simcell.up(P, B, 0.02)
    S.going = True
    while any(r['state'] in ('waits', 'runs') for r in S.L[:2]) and not S.unit().latch and B.now < 4e4:
        P.tick(0.02)
        S.tick(0.02)
        man.tick(K['Axis'])
    bad = [S.unit().latch] if S.unit().latch else [q['why'] for r in S.L[:2] for q in r['results'] if not q['ok']]
    return name, round(S.L[1]['seconds'] / 60, 1), bad


def main():
    """python simaxis.py --minutes: plays each kind of tray in the simulated cell and writes cells/minutes.csv for the list of work. A quarter of an hour with three processes"""
    import csv, multiprocessing, pathlib, sys
    import cells

    if '--minutes' not in sys.argv:
        print(main.__doc__)
        return 1
    here = pathlib.Path(__file__).resolve().parent
    with open(here.parent / 'Axis/data/trays.csv', encoding='utf-8') as f:
        signs = {r['name']: r['sign'] for r in csv.DictReader(f)}
    names = sorted({w[1] for w in cells.load('Axis')['work']})
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        R = sorted(pool.imap_unordered(takes, names))
    bad = [f'{n}: {b[0]}' for n, _, b in R if b]
    if not bad:
        with open(here / 'cells/minutes.csv', 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['cell', 'list', 'minutes', 'sign'])
            w.writerows(['Axis', n, m, signs[n]] for n, m, _ in R)
    print(*bad, f'simaxis.py: {len(R)} kinds of trays simulated, {sum(m for _, m, _ in R) / len(R):.1f} minutes in the middle, wrong {len(bad)}', sep='\n')  # fmt: skip
    return 1 if bad else 0


if __name__ == '__main__':
    import sys

    sys.exit(main())
