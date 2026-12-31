"""The way of the supply through the areas inside the board: how much voltage it costs and how hot its narrowest place gets.

Tracks of other nets cut the areas into necks. A net of small resistances, one for each 0.1 mm of copper on every layer and one for each hole, says where the current really goes.
"""

import kit
import numpy as np
import shapely

STEP = 0.1  # mm
RHO = 2.0e-5  # ohm mm: copper at 60 degrees
OUNCE = {0: 0.035, 1: 0.0175, 2: 0.0175, 3: 0.035}  # mm: thickness of the copper
HOLE = RHO * 1.5 / (np.pi * 0.3 * 0.018)  # ohm: a hole of 0.3 with 0.018 of copper, over 1.5 mm
DROP = 50.0  # mV: 0.4 % of 12 V
HOT = 25.0  # mW in one mm2: 10 K warmer than the board around it, as for the tracks. 380 K/W: FR4 of 2 mm with 0.6 W/mK alone takes the heat away, no copper helps


def way(u, net, start, ends, amp):
    """(mV, mW in the hottest mm2, where) for amp from the pads start to the pads ends. None if they do not hang together."""
    nx, ny = round(u.w / STEP), round(u.d / STEP)
    X, Y = np.meshgrid((np.arange(nx) + 0.5) * STEP, (np.arange(ny) + 0.5) * STEP, indexing='ij')
    mine = {q: [] for q in OUNCE}
    for n, q, g, what in u.shapes():
        if n == net and what != 'via':
            mine[q].append(g)
    on = np.stack([shapely.contains_xy(shapely.union_all(mine[q]).buffer(0.01), X, Y) if mine[q] else np.zeros_like(X, bool) for q in OUNCE])
    holes = sorted({(int(x / STEP), int(y / STEP)) for n, x, y in u.vias if n == net})
    hi, hj = np.array(holes).T
    for i, j in holes:
        on[:, max(i - 2, 0) : i + 3, max(j - 2, 0) : j + 3] = True  # the ring round the hole
    sheet = np.array([OUNCE[q] / RHO for q in OUNCE])[:, None, None]
    gx, gy = sheet * (on[:, 1:] & on[:, :-1]), sheet * (on[:, :, 1:] & on[:, :, :-1])

    def flow(v):
        out = np.zeros_like(v)
        a, b = gx * (v[:, 1:] - v[:, :-1]), gy * (v[:, :, 1:] - v[:, :, :-1])
        out[:, 1:] += a
        out[:, :-1] -= a
        out[:, :, 1:] += b
        out[:, :, :-1] -= b
        d = (v[1:, hi, hj] - v[:-1, hi, hj]) * 3 / HOLE
        out[1:, hi, hj] += d
        out[:-1, hi, hj] -= d
        return out

    pads = {n: kit.r1.poly(sh) for n, m, q, sh in u.pads() if q == 0 and m == net}
    I = np.zeros(on.shape)
    for names, sign in ((start, amp / len(start)), (ends, -amp / len(ends))):
        for n in names:
            at = shapely.contains_xy(pads[n], X, Y)
            I[0][at] += sign / at.sum()
    wet = I > 0  # does water poured in at the start reach every end?
    while True:
        more = wet.copy()
        more[:, 1:] |= wet[:, :-1]
        more[:, :-1] |= wet[:, 1:]
        more[:, :, 1:] |= wet[:, :, :-1]
        more[:, :, :-1] |= wet[:, :, 1:]
        more[:, hi, hj] |= wet[:, hi, hj].any(0)
        more &= on
        if (more == wet).all():
            break
        wet = more
    if (I < 0)[~wet].any():
        return None
    size = np.zeros(on.shape)  # sum of the resistances at each point, to make the search quick
    size[:, 1:] += gx
    size[:, :-1] += gx
    size[:, :, 1:] += gy
    size[:, :, :-1] += gy
    size[:, hi, hj] += np.array([[3], [6], [6], [3]]) / HOLE
    M = np.where(size > 0, 1 / np.maximum(size, 1e-9), 0)
    # a coarse net of 1 mm, solved at once, carries the current over long ways: a tenth of the rounds
    k = round(1 / STEP)
    q, i, j = np.indices(on.shape)
    _, block = np.unique(np.where(size > 0, (q * 1000 + i // k) * 1000 + j // k, -1), return_inverse=True)
    block = block.reshape(on.shape)
    n = block.max() + 1
    big = np.zeros(n * n)
    down = np.broadcast_to(np.array(3 / HOLE), (3, len(hi)))
    for a, b, g in ((block[:, 1:], block[:, :-1], gx), (block[:, :, 1:], block[:, :, :-1], gy), (block[1:, hi, hj], block[:-1, hi, hj], down)):
        big += np.bincount((a * n + b).ravel(), g.ravel(), n * n)
    big = big.reshape(n, n)
    big = big + big.T
    np.fill_diagonal(big, 0)
    turned = np.linalg.inv(np.diag(big.sum(0) + 1e-3) - big)
    ease = lambda r: M * r + (turned @ np.bincount(block.ravel(), r.ravel(), n))[block] * (size > 0)  # noqa: E731
    v, r = np.zeros(on.shape), I.copy()
    z = ease(r)
    p, rz = z.copy(), (r * z).sum()
    for _ in range(4000):
        Ap = -flow(p)
        a = rz / (p * Ap).sum()
        v += a * p
        r -= a * Ap
        if abs(r).sum() < 0.01 * amp:
            break
        z = ease(r)
        rz, old = (r * z).sum(), rz
        p = z + rz / old * p
    else:
        return None
    mean = lambda names: np.mean([v[0][shapely.contains_xy(pads[n], X, Y)].mean() for n in names])  # noqa: E731
    heat = np.zeros(on.shape)
    heat[:, 1:] += gx * (v[:, 1:] - v[:, :-1]) ** 2 / 2
    heat[:, :-1] += gx * (v[:, 1:] - v[:, :-1]) ** 2 / 2
    heat[:, :, 1:] += gy * (v[:, :, 1:] - v[:, :, :-1]) ** 2 / 2
    heat[:, :, :-1] += gy * (v[:, :, 1:] - v[:, :, :-1]) ** 2 / 2
    c = np.pad(heat.sum(0), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    spot = 1000 * (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k])
    i, j = np.unravel_index(spot.argmax(), spot.shape)
    return 1000 * abs(mean(start) - mean(ends)), spot.max(), (round((i + k / 2) * STEP, 1), round((j + k / 2) * STEP, 1))


def check(u, amp, begin=('D1.1',)):
    """Supply from the diode (or the transistor behind it) to the three bridges, and back from the shunts to the wire."""
    bad, table = [], []
    ground = [n for n, m, q, _ in u.pads() if n[0] == 'W' and m == 'GND' and q == 0][:1]
    for net, start, ends in (('VM', list(begin), ['Q1.3', 'Q2.3', 'Q3.3']), ('GND', ['R1.2', 'R2.2', 'Q3.1'], ground)):
        got = way(u, net, start, ends, amp)
        ok = got is not None and got[0] <= DROP and got[1] <= HOT
        text = f'{got[0]:.1f} mV, hottest mm2 {got[1]:.2f} mW at {got[2][0]:g}/{got[2][1]:g}' if got else 'the areas do not hang together'
        table.append([f'way of {net} through the areas', amp, '', text, 'yes' if ok else 'no'])
        if not ok:
            bad.append(f'{net} at {amp} A: {text}')
    return bad, table
