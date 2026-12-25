"""A bus that behaves like the drives and sensors, for testing without hardware. Every drive has a delay to switch on, a brake that needs time, and a smooth move."""

import math, zlib

BODY = {  # machine, heater: J/K, W/K lost by itself, W/K more when the cooling output is on. Estimates from size and material; the oven from the study
    ('N09', 'Oven heater'): (270.0, 1.0, 5.0, 'Filtered cooling inlet'),
    ('H-Polymer', 'Heated chuck strips'): (730.0, 1.0, 0.0, ''),
    ('H-Polymer', 'heater'): (20.0, 0.12, 0.0, ''),
}
BEHIND = {
    ('N09', 'Oven heater'): 79.0
}  # s, how far the board runs behind the air: 85 J/K, 384 cm2 on both sides, 28 W/m2K
ROOM = 25.0


class Oven:
    """A heated body with its two sensors, which run behind it by three seconds and differ a little. A board in it follows much later."""

    def __init__(s, m, n, on, h, c):
        s.C, s.loss, s.more, fan = BODY[m, n]
        s.on, s.h = on, h
        s.fan = next(
            (
                r['out']
                for q in c.get('recipe', {}).values()
                for L in q.values()
                for r in L
                if r['what'] == fan and 'out' in r
            ),
            None,
        )
        s.T = s.board = ROOM
        s.behind = BEHIND.get((m, n))
        s.seen = [ROOM, ROOM]
        s.off = (1.5, -1.5)
        s.fault = ''  # dead: gives no heat. stuck: the electronic relay stays closed. sensor: wire broken

    def step(s, dt, power=True):
        flow = power and s.on(s.h['main']) and (s.on(s.h['power']) or s.fault == 'stuck') and s.fault != 'dead'
        k = s.loss + (s.more if s.fan and s.on(s.fan) else 0.0)
        s.T += dt * (s.h['watts'] * flow - k * (s.T - ROOM)) / s.C
        s.board = s.board + dt * (s.T - s.board) / s.behind if s.behind else s.T
        s.seen = [v + (s.T - v) * min(1.0, dt / 3.0) for v in s.seen]

    def shows(s, c):
        return 1370.0 if s.fault == 'sensor' and c == 1 else s.seen[c - 1] + s.off[c - 1] * (s.T - ROOM) / 200


class SimBus:
    def __init__(s, cfg):
        s.d = {}
        s.safe = True
        s.err = {}
        s.stuck = {}
        s.now = 0.0
        s.sens = {}
        s.lost = set()
        s.act = {}
        s.outs = {}
        s.log = []
        s.leak = set()
        s.shows = {}  # address: what an analog input shows, for tests
        s.ovens = {}
        for m, c in cfg['machines'].items():
            for n, h in c.get('heaters', {}).items():
                s.ovens[m, str(h['sensors'][0][0])] = Oven(m, n, lambda a, m=m: s.outs.get((m, *a)) == 'on', h, c)
        for m, c in cfg['machines'].items():
            for n, a in c['axes'].items():
                for d in a['drives']:
                    s.d[d] = dict(
                        p=0.0,
                        dem=0.0,
                        a=0.0,
                        z=0.0,
                        t0=0.0,
                        T=0.0,
                        go=False,
                        on=False,
                        onat=None,
                        br=True,
                        brat=0.0,
                        want=False,
                    )
            names = sorted(c['axes'])  # each sensor watches one axis and changes at a fixed place of its travel
            for i in c['inputs']:
                h = zlib.crc32((m + i['use']).encode())
                n = names[h % len(names)] if names else None
                a = c['axes'].get(n)
                s.sens[m, i['slot'], i['channel']] = (
                    (
                        a['drives'][0],
                        a['per_mm'] * (a['limits'][0] + a['limits'][1]) * (0.2 + 0.6 * (h >> 8) % 100 / 100),
                    )
                    if a
                    else None
                )

    def step(s, dt):
        s.now += dt
        [o.step(dt, s.safe) for o in s.ovens.values()]
        for k, d in s.d.items():
            if k in s.lost:
                continue
            if d['want'] and s.safe and k not in s.err and not d['on']:
                d['onat'] = d['onat'] or s.now
                if s.now - d['onat'] > 0.15:
                    d['on'] = True
            if not d['want'] or not s.safe or k in s.err:
                d['on'] = False
                d['onat'] = None
                d['go'] = False
            if d['go']:
                u = min((s.now - d['t0']) / d['T'], 1.0)
                d['dem'] = d['a'] + (d['z'] - d['a']) * (10 * u**3 - 15 * u**4 + 6 * u**5)
                d['go'] = u < 1.0
            if k not in s.stuck:
                d['p'] = d['dem'] if d['on'] else d['p']
            if not d['on']:
                d['dem'] = d['p']

    def safety(s):
        return s.safe

    def torque(s, k, on):
        s.d[k]['want'] = on

    def enabled(s, k):
        return s.d[k]['on']

    def brake(s, k, open_):
        d = s.d[k]
        if open_ == d['br']:
            d['br'] = not open_
            d['brat'] = s.now

    def brake_set(s, k):
        return s.d[k]['br'] and s.now - s.d[k]['brat'] > 0.04

    def move(s, k, z, sec, dist):
        d = s.d[k]
        d.update(a=d['p'], z=z, t0=s.now, T=max(sec, 0.02), go=True)

    def halt(s, k):
        d = s.d[k]
        d.update(go=False, dem=d['p'])

    def standstill(s, k):
        return not s.d[k]['go']

    def position(s, k):
        return s.d[k]['p']

    def demand(s, k):
        return s.d[k]['dem']

    def clear(s, k):
        pass

    def write(s, a, v):
        s.outs[a] = v
        s.log.append((s.now, a, v))

    def correct(s, k, by):
        d = s.d[k]
        d['p'] -= by
        d['dem'] -= by
        d['a'] -= by
        d['z'] -= by

    def temp(s, a):
        return s.ovens[a[0], str(a[1])].shows(a[2])

    def level(s, a):
        return s.shows.get(a, 1000.0 if a in s.leak else 4200.0)

    def error(s, k):
        return 'lost from the bus' if k in s.lost else s.err.get(k, '')

    def read(s, a):
        if a in s.act:
            return s.act[a]
        v = s.sens.get(a)
        return bool(v) and abs(s.d[v[0]]['p']) > abs(v[1])
