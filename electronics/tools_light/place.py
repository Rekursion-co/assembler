"""Finds a place for every part of a sensor that has none yet: cooling of a random order, shortest wires win.

The result is kept as places.csv beside the circuit. Same seed, same places.
"""

import csv
import math
import random

import kit


def boxes(shape, turn):
    p = dict(shape=shape, x=0.0, y=0.0, turn=turn, nets={})
    return kit.frame_of(p, 0.13).bounds


def pins(shape, turn):
    p = dict(shape=shape, x=0.0, y=0.0, turn=turn, nets={})
    seen = {}
    for pin, sh in kit.pads_of(p):
        seen.setdefault(pin, []).append((sh[1], sh[2]))
    return {k: (sum(a for a, _ in v) / len(v), sum(b for _, b in v) / len(v)) for k, v in seen.items()}


def run(u, near=(), steps=400_000, seed=1, grid=0.125, weight=None):
    """near: (ref, pin, ref, pin, weight) for parts that have to stand close to a pin."""
    rng = random.Random(seed)
    weight = weight or {}
    P = [dict(p) for p in u.parts]
    at = {p['ref']: i for i, p in enumerate(P)}
    free = [i for i, p in enumerate(P) if p['x'] is None]
    for i in free:
        P[i].update(x=rng.uniform(2, u.w - 2), y=rng.uniform(2, u.d - 2), turn=rng.choice((0, 90, 180, 270)))
    box = {(p['shape'], t): boxes(p['shape'], t) for p in P for t in {p['turn'], 0, 90, 180, 270}}
    pin = {(p['shape'], t): pins(p['shape'], t) for p in P for t in {p['turn'], 0, 90, 180, 270}}
    nets = {}
    for i, p in enumerate(P):
        for k, n in p['nets'].items():
            if n and n not in u.planes:
                nets.setdefault(n, []).append((i, k))
    fixed = {}
    for k, (x, y, n) in enumerate(u.nest):
        fixed.setdefault(n, []).append((x, y))
    for n, _, sh in u.bare:
        fixed.setdefault(n, []).append((sh[1], sh[2]))
    for v, n in zip(kit.SLOTS, u.ports):
        fixed.setdefault(n, []).append((0.0, u.tab + v))
    nets = {n: v for n, v in nets.items() if len(v) + len(fixed.get(n, [])) > 1}
    of = {i: [n for n, v in nets.items() if any(j == i for j, _ in v)] for i in range(len(P))}
    pull = [(at[a], b, at[c], d, w) for a, b, c, d, w in near]
    pulls = {i: [q for q in pull if i in (q[0], q[2])] for i in range(len(P))}
    keep = [k.bounds for k in u.keep] + [
        (x - d / 2 - 0.3, y - d / 2 - 0.3, x + d / 2 + 0.3, y + d / 2 + 0.3) for x, y, d in u.holes
    ]
    tall = {at[r]: [b.bounds for b in boxes_] for r, boxes_ in u.tall.items()}
    e = kit.EDGE - 0.1

    def spot(i, k):
        p = P[i]
        a, b = pin[p['shape'], p['turn']][k]
        return p['x'] + a, p['y'] + b

    def rect(i):
        p = P[i]
        a, b, c, d = box[p['shape'], p['turn']]
        m = u.air.get(p['ref'], 0)
        return p['x'] + a - m, p['y'] + b - m, p['x'] + c + m, p['y'] + d + m

    R = [rect(i) for i in range(len(P))]

    def length(n):
        pts = [spot(i, k) for i, k in nets[n]] + fixed.get(n, [])
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        return (max(xs) - min(xs) + max(ys) - min(ys)) * weight.get(n, 1.0)

    def over(i):
        a, b, c, d = R[i]
        s = max(0, e - a) * 9 + max(0, e - b) * 9 + max(0, c - u.w + e) * 9 + max(0, d - u.d + e) * 9
        for j, q in enumerate(R):
            if j != i:
                w, h = min(c, q[2]) - max(a, q[0]), min(d, q[3]) - max(b, q[1])
                if w > 1e-9 and h > 1e-9:
                    s += w * h + 0.3 * min(w, h)
        for q in keep + tall.get(i, []):
            w, h = min(c, q[2]) - max(a, q[0]), min(d, q[3]) - max(b, q[1])
            if w > 1e-9 and h > 1e-9:
                s += w * h + 0.3 * min(w, h)
        return s

    def cost(i, hard):
        c = sum(length(n) for n in of[i]) + hard * over(i)
        for a, b, x, d, w in pulls[i]:
            p, q = spot(a, b), spot(x, d)
            c += w * (abs(p[0] - q[0]) + abs(p[1] - q[1]))
        return c

    snap = lambda v: round(v / grid) * grid  # noqa: E731
    for i in free:
        P[i]['x'], P[i]['y'] = snap(P[i]['x']), snap(P[i]['y'])
        R[i] = rect(i)
    for s in range(steps):
        f = s / steps
        heat = 6.0 * (0.004 ** min(1, f * 1.15))
        hard = 2.0 + 60.0 * f * f
        i = rng.choice(free)
        p = P[i]
        kept = p['x'], p['y'], p['turn']
        kind = rng.random()
        if kind < 0.12 and len(free) > 1:  # two change their places
            j = rng.choice(free)
            if i == j:
                continue
            q = P[j]
            other = q['x'], q['y'], q['turn']
            before = cost(i, hard) + cost(j, hard)
            p['x'], p['y'], q['x'], q['y'] = q['x'], q['y'], p['x'], p['y']
            R[i], R[j] = rect(i), rect(j)
            if cost(i, hard) + cost(j, hard) - before > -heat * math.log(rng.random() + 1e-12):
                p['x'], p['y'], p['turn'] = kept
                q['x'], q['y'], q['turn'] = other
                R[i], R[j] = rect(i), rect(j)
            continue
        before = cost(i, hard)
        if kind < 0.3:
            p['turn'] = (p['turn'] + rng.choice((90, 180, 270))) % 360
        else:
            far = max(0.25, (1 - f) ** 2 * u.w * 0.5)
            p['x'] = min(u.w, max(0, snap(p['x'] + rng.gauss(0, far))))
            p['y'] = min(u.d, max(0, snap(p['y'] + rng.gauss(0, min(far, u.d / 2)))))
        R[i] = rect(i)
        if cost(i, hard) - before > -heat * math.log(rng.random() + 1e-12):
            p['x'], p['y'], p['turn'] = kept
            R[i] = rect(i)
    clash = sum(over(i) for i in free)
    wires = sum(length(n) for n in nets)
    return P, clash, wires


def write(path, P):
    kit.table(path, ['ref', 'x_mm', 'y_mm', 'turn_deg'], [[p['ref'], f'{p["x"]:g}', f'{p["y"]:g}', p['turn']] for p in P])


def read(path, u):
    got = {r['ref']: r for r in csv.DictReader(open(path, encoding='utf-8'))}
    for p in u.parts:
        if p['x'] is None:
            r = got[p['ref']]
            p.update(x=float(r['x_mm']), y=float(r['y_mm']), turn=int(r['turn_deg']))
