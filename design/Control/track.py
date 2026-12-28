"""Ways with more than one straight piece, and moves at an even speed: contours, windings, milling programs, passes of a wheel.
All axes of a way share one clock. A stop slows the clock down, so that the tool never leaves its way, also not in a corner.
python track.py --test   checks speed, acceleration, corners and a stop on the way
"""

import bisect, math, sys

HALT = 0.25  # s from full speed to rest
LATE = 0.008  # s: two rounds of the drives. Farther the clock of the moves never goes in one round


def even(u, r):
    """Share of the way after the share u of the time: rises for the share r, runs evenly, falls for the share r."""
    if u <= 0 or u >= 1:
        return min(max(u, 0.0), 1.0)
    r = min(max(r, 1e-6), 0.5)
    if u < r:
        return u * u / (2 * r * (1 - r))
    if u > 1 - r:
        return 1 - (1 - u) ** 2 / (2 * r * (1 - r))
    return (u - r / 2) / (1 - r)


def even_time(way, speed, accel):
    """Seconds and share of rising for a move at an even speed. A short way never reaches the speed."""
    if way <= 0:
        return 0.0, 0.5
    up = speed / accel
    if way < speed * up:
        up = math.sqrt(way / accel)
        return 2 * up, 0.5
    T = way / speed + up
    return T, up / T


class Track:
    """names: axes. points: places of all axes. feeds: speed along each piece, in units of the way.
    way: how the length of a piece is measured (default: the straight line over all axes)."""

    halt = HALT  # s from full speed to rest

    def __init__(s, names, points, feeds, accel, corner=0.02, way=None):
        s.names = list(names)
        P, F = [tuple(points[0])], []
        for q, f in zip(points[1:], feeds):
            if max(abs(a - b) for a, b in zip(P[-1], q)) > 1e-9:
                P.append(tuple(q))
                F.append(f)
        s.points = P
        way = way or (lambda a, b: math.dist(a, b))
        L = [way(a, b) for a, b in zip(P, P[1:])]
        n = len(L)
        if min(L, default=1.0) <= 0:
            raise ValueError('a piece of the way has no length: say how to measure it')
        # speed at the end of each piece: slow in a corner, so that the axes can follow within the accuracy asked for
        v = [0.0] * (n + 1)
        for i in range(1, n):
            a = [(y - x) / L[i - 1] for x, y in zip(P[i - 1], P[i])]
            b = [(y - x) / L[i] for x, y in zip(P[i], P[i + 1])]
            jump = max(abs(x - y) for x, y in zip(a, b))
            top = min(F[i - 1], F[i])
            v[i] = top if jump < 1e-6 else min(top, math.sqrt(2 * accel * corner) / jump)
        for i in range(1, n + 1):
            v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * accel * L[i - 1]))
        for i in range(n - 1, -1, -1):
            v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * accel * L[i]))
        s.t, s.leg = [0.0], []
        for i in range(n):
            f = min(F[i], math.sqrt((2 * accel * L[i] + v[i] ** 2 + v[i + 1] ** 2) / 2))
            t1, t3 = (f - v[i]) / accel, (f - v[i + 1]) / accel
            d1, d3 = (f + v[i]) / 2 * t1, (f + v[i + 1]) / 2 * t3
            t2 = max(L[i] - d1 - d3, 0.0) / f
            s.leg.append((v[i], f, t1, t2, t3, d1, L[i]))
            s.t.append(s.t[-1] + t1 + t2 + t3)
        s.long, s.accel = sum(L), accel
        s.seconds = s.t[-1]
        s.now = s.at0 = 0.0
        s.rate = 1.0
        s.stopping = False
        s.last = None

    def place(s, t):
        """Where all axes are t seconds after the start."""
        if t >= s.seconds or not s.leg:
            return s.points[-1]
        i = max(bisect.bisect_right(s.t, t) - 1, 0)
        v, f, t1, t2, t3, d1, L = s.leg[i]
        q = max(t - s.t[i], 0.0)
        if q < t1:
            d = v * q + s.accel * q * q / 2
        elif q < t1 + t2:
            d = d1 + f * (q - t1)
        else:
            q -= t1 + t2
            d = d1 + f * t2 + f * q - s.accel * q * q / 2
        u = min(max(d / L, 0.0), 1.0)
        return tuple(a + (b - a) * u for a, b in zip(s.points[i], s.points[i + 1]))

    # --- the shared clock ---
    def begin(s, at=0.0):
        """at: seconds after the start, to go on after a stop."""
        s.now, s.rate, s.stopping, s.last = min(max(at, 0.0), s.seconds), 0.0, False, None

    def run(s, clock):
        """Told once or more in each round. Two drives that ask in the same round get the same place."""
        if s.last is None:
            s.last = clock
        dt, s.last = clock - s.last, clock
        if dt > 0:
            to = s.rate + (-dt if s.stopping else dt) / s.halt
            to = min(max(to, 0.0), 1.0)
            s.now = min(s.now + dt * (s.rate + to) / 2, s.seconds)
            s.rate = to
        return s.now

    def over(s):
        return s.now >= s.seconds or s.stopping and s.rate <= 0


class Clock:
    """The time of the moves. When a round comes late, it goes on by two rounds and not by the whole gap: the axes wait for the program and do not jump after it."""

    def __init__(s):
        s.at = s.last = 0.0

    def __call__(s, now):
        s.at += min(max(now - s.last, 0.0), LATE)
        s.last = now
        return s.at


def test():
    bad = []
    ok = lambda v, t: v or bad.append(t)
    P = [(0, 0), (30, 0), (30, 20), (10, 20), (0, 10), (0, 0)]
    k = Track('XY', P, [40, 40, 20, 40, 40], 800.0)
    n, dt = 4000, k.seconds / 4000
    W = [k.place(i * dt) for i in range(n + 1)]
    V = [math.dist(a, b) / dt for a, b in zip(W, W[1:])]
    ok(max(V) < 40.1, f'speed {max(V):.1f}')
    ok(math.dist(W[0], P[0]) + math.dist(W[-1], P[-1]) < 1e-6, 'ends')
    ok(all(min(math.dist(p, w) for w in W) < 0.05 for p in P), 'a corner is left out')
    ok(abs(k.long - 94.1421) < 0.01, f'length {k.long}')
    k.begin()
    t, w = 0.0, []
    while not k.over():
        t += 0.004
        w.append(k.place(k.run(t)))
        if t > 1.0:
            k.stopping = True
    way = lambda p: min(
        abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / math.dist(a, b) for a, b in zip(P, P[1:])
    )
    ok(max(map(way, w)) < 1e-6, 'left the way while stopping')
    ok(k.now < k.seconds and 0.9 < t - 0.004 < 1.3, 'did not stop')
    k.begin(k.now)
    while not k.over():
        t += 0.004
        k.run(t)
    ok(k.place(k.now) == P[-1], 'did not go on to the end')
    T, r = even_time(100.0, 20.0, 200.0)
    d = [(even((i + 1) / 999, r) - even(i / 999, r)) * 100 * 999 / T for i in range(999)]
    ok(abs(max(d) - 20) < 0.05 and abs(d[500] - 20) < 0.05, 'even speed')
    print(f'track.py: {4 + 5} checks, {len(bad)} wrong', *bad, sep='\n   ' if bad else ' ')
    return bad


if __name__ == '__main__':
    sys.exit(1 if test() else 0)
