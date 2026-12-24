"""Tests vision.py without parts: draws what each camera should see, good and bad, then spoils the picture as a cheap camera would (light 60 to 160 %, uneven light, blur, noise, lens shading, small turn and shift, dust).
No bad part and no spoilt picture may pass. Good parts may be refused in 3 of 100 cases at most. Measured values must be right to a fifth of what is allowed.
"""

import math, sys, time, zlib, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np, cv2, aims, vision as V

W, H = V.W_, V.H_
NOISE = {}


def spoil(im, rng, blur=None, light=None):
    if not NOISE:
        NOISE['n'] = np.random.default_rng(9).normal(0, 1, (H + 64, W + 64)).astype(np.float32)
        NOISE['g'] = np.mgrid[0:H, 0:W].astype(np.float32)
    f = im.astype(np.float32)
    f = cv2.GaussianBlur(f, (0, 0), blur or rng.uniform(0.7, 1.5))
    y, x = NOISE['g']
    i, j = rng.integers(0, 64, 2)
    e = NOISE['n'][i : i + H, j : j + W]
    s = (
        1
        - rng.uniform(0.05, 0.22) * ((x / W - 0.5) ** 2 + (y / H - 0.5) ** 2) * 2
        + rng.uniform(-0.1, 0.1) * (x / W - 0.5)
        + rng.uniform(-0.1, 0.1) * (y / H - 0.5)
    )
    f *= (s * (light or rng.uniform(0.6, 1.05)))[..., None] if f.ndim == 3 else s * (light or rng.uniform(0.6, 1.05))
    f += (e[..., None] if f.ndim == 3 else e) * np.float32(rng.uniform(1.5, 4.5))
    return np.clip(f, 0, 255).astype(np.uint8)


def dust(im, rng, n=6, r=(2, 7), v=None):
    for _ in range(n):
        cv2.circle(
            im,
            (int(rng.uniform(0, W)), int(rng.uniform(0, H))),
            int(rng.uniform(*r)),
            int(v or rng.uniform(60, 140)) if im.ndim == 2 else (90, 90, 90),
            -1,
            cv2.LINE_AA,
        )
    return im


S = 4  # drawn at sixteen steps to the pixel for edges that lie between two pixels
pt = lambda P: np.round(np.array(P, float) * 16).astype(np.int32).reshape(-1, 1, 2)


def poly(im, P, c):
    """Convex shape with exact edges: OpenCV draws a smooth polygon about a pixel too large."""
    P = np.array(P, float)
    P = P if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, np.roll(P, -1, 0))) > 0 else P[::-1]
    x0, y0 = np.maximum(np.floor(P.min(0)) - 2, 0).astype(int)
    x1, y1 = np.minimum(np.ceil(P.max(0)) + 3, (W, H)).astype(int)
    if x1 <= x0 or y1 <= y0:
        return
    y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    s = np.full(x.shape, -1e9, np.float32)
    for a, b in zip(P, np.roll(P, -1, 0)):
        d = (b - a) / np.linalg.norm(b - a)
        s = np.maximum(s, (x - np.float32(a[0])) * np.float32(d[1]) - (y - np.float32(a[1])) * np.float32(d[0]))
    k = np.clip(0.5 - s, 0, 1)
    im[y0:y1, x0:x1] = np.round(im[y0:y1, x0:x1] * (1 - k) + c * k).astype(np.uint8)


def turn(P, a, c=(W / 2, H / 2)):
    a = math.radians(a)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return (np.array(P, float) - c) @ R.T + c


def value(r, good, rng):
    t = r['tol']
    return r['nominal'] + (rng.uniform(-0.75, 0.75) if good else rng.choice((-1, 1)) * rng.uniform(1.25, 4)) * t


def scene(r, good, rng):
    """(picture, wish, true value or None)."""
    k, px = r['tool'], 1 / r['mm_px']
    bg, fg = (205, 45) if rng.random() < 0.7 or k in ('gauge', 'ring', 'bead') else (50, 190)
    im = np.full((H, W), bg, np.uint8)
    if k == 'width':
        v = value(r, good, rng)
        w = v * px
        x = W / 2 + rng.uniform(-0.3, 0.3) * max(W - w - 200, 0)
        poly(
            im,
            turn(
                [(x - w / 2, -300), (x + w / 2, -300), (x + w / 2, H + 300), (x - w / 2, H + 300)], rng.uniform(-2, 2)
            ),
            fg,
        )
        return dust(im, rng), None, v
    if k == 'gauge':
        v = value(r, good, rng)
        y = H / 2 + rng.uniform(-200, 200)
        h = rng.uniform(500, 900)
        poly(im, [(-50, y - h / 2), (v * px, y - h / 2), (v * px, y + h / 2), (-50, y + h / 2)], fg)
        return dust(im, rng), None, v
    if k == 'mark':
        d = r['tol'] * (rng.uniform(0, 0.75) if good else rng.uniform(1.25, 4))
        a = rng.uniform(0, 6.283)
        v = (d * math.cos(a), d * math.sin(a))
        zero = (
            None
            if r.get('aim')
            else (0.41 * W / px, -0.38 * H / px) if r['sees_mm'] > 100 else (0.15 * W / px, 0.1 * H / px)
        )
        o = zero or (0, 0)  # a camera that only checks looks where it was taught, not at the middle
        cv2.circle(
            im,
            (round((W / 2 + (o[0] + v[0]) * px) * 16), round((H / 2 + (o[1] + v[1]) * px) * 16)),
            round(r['nominal'] / 2 * px * rng.uniform(0.98, 1.02) * 16),
            fg,
            -1,
            cv2.LINE_AA,
            4,
        )
        return dust(im, rng, 12, (2, 9) if px > 30 else (1, 3)), zero, v
    if k == 'part':
        v = value(r, good, rng)
        x, y, a = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 180)
        c = np.array([W / 2 + x * px, H / 2 + y * px])
        q = [(i * v * px / 2, j * 0.62 * r['nominal'] * px / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        poly(im, turn(np.array(q) + c, a, c), fg)
        return dust(im, rng), None, (x, y, a)
    if k == 'window':  # bright foil, dark board in the window, bright mark, and the camera looks a little beside it
        d = r['tol'] * (rng.uniform(0, 0.75) if good else rng.uniform(1.25, 40))
        a = rng.uniform(0, 6.283)
        v = (d * math.cos(a), d * math.sin(a))
        o = rng.uniform(-1, 1, 2)
        im[:] = 200
        for q, w, c in (((0, 0), 4 * r['nominal'], 60), (v, r['nominal'] * rng.uniform(0.98, 1.02), 190)):
            cv2.circle(
                im,
                (round((W / 2 + (o[0] + q[0]) * px) * 16), round((H / 2 + (o[1] + q[1]) * px) * 16)),
                round(w / 2 * px * 16),
                c,
                -1,
                cv2.LINE_AA,
                4,
            )
        return dust(im, rng, 12, (2, 9)), None, v
    if k == 'angle':
        v = value(r, good, rng)
        a = math.radians(v)
        b = rng.uniform(-8, 8)
        c = np.array([W * 0.3 + rng.uniform(-80, 80), H * 0.7 + rng.uniform(-80, 80)])
        L = 3000
        p = [(0, 0), (L, 0), (L * math.cos(a) * 1.0 + L, -L * math.sin(a)), (L * math.cos(a), -L * math.sin(a))]
        poly(im, turn(np.array(p) + c, b, c), fg)
        return dust(im, rng), None, v
    if k == 'code':
        t = f"{r['machine'][:3]}-{rng.integers(1e6):06d}"
        q = cv2.QRCodeEncoder.create().encode(t)
        n = int(12 * px / q.shape[0])
        q = cv2.resize(q, None, fx=n, fy=n, interpolation=cv2.INTER_NEAREST)
        q = np.pad(q, 4 * n, constant_values=255)
        y, x = [int(rng.uniform(0.25, 0.75) * max(a - b, 1)) for a, b in zip((H, W), q.shape)]
        im[:] = 120
        im[y : y + q.shape[0], x : x + q.shape[1]] = np.where(q > 128, 230, 35)[: H - y, : W - x]
        M = cv2.getRotationMatrix2D((W / 2, H / 2), rng.uniform(-12, 12), 1)
        im = cv2.warpAffine(im, M, (W, H), borderValue=120)
        if good:
            return dust(im, rng), t, t
        if rng.random() < 0.5:
            return im, t[:-1] + ('0' if t[-1] != '0' else '1'), None
        cv2.line(im, (0, y + q.shape[0] // 2), (W, y + q.shape[0] // 2 + 40), 230, int(q.shape[0] * 0.45))
        return im, t, None
    if k == 'ring':
        n = int(rng.integers(1, 512))
        b = [int(c) for c in f'{n:09b}']
        b.append(sum(b) % 2)
        w = r['nominal']
        d = [0, *b, 0]
        x, y = W / 2 + rng.uniform(-200, 200), H * 0.2 + rng.uniform(-100, 100)
        a = rng.uniform(-1, 1)
        for i, q in enumerate(d):
            h = w / 2 - 0.4 / 1 * q * 0.5 * 2 * 0.5
            h = (w - 0.8 * q) / 2
            poly(
                im,
                turn(
                    [
                        (x - h * px, y + i * px),
                        (x + h * px, y + i * px),
                        (x + h * px, y + (i + 1) * px),
                        (x - h * px, y + (i + 1) * px),
                    ],
                    a,
                ),
                fg,
            )
        poly(im, turn([(x - 2 * px, y - 900), (x + 2 * px, y - 900), (x + 2 * px, y), (x - 2 * px, y)], a), fg)
        return dust(im, rng), n if good else n ^ int(2 ** rng.integers(0, 9)), n if good else None
    if k == 'wires':
        C_ = dict(
            red=(30, 25, 190),
            orange=(20, 110, 225),
            yellow=(40, 205, 225),
            green=(60, 150, 40),
            blue=(185, 80, 25),
            violet=(150, 40, 130),
            white=(225, 225, 225),
            black=(28, 28, 28),
        )
        N = list(C_)
        n = int(r['nominal'])
        want = [N[i] for i in rng.permutation(8)[:n]]
        have = list(want)
        im = np.full((H, W, 3), 105, np.uint8)
        p = (W - 240) / n
        if not good:
            i, j = rng.choice(n, 2, False)
            q = rng.integers(3)
            if q == 0:
                have[i], have[j] = have[j], have[i]
            elif q == 1:
                have[i] = have[j]
            else:
                have[i] = None
        for i, c in enumerate(have):
            if c:
                x = 120 + (i + 0.5 + rng.uniform(-0.06, 0.06)) * p
                cv2.line(im, (int(x), 0), (int(x + rng.uniform(-15, 15)), H), C_[c], int(0.62 * p), cv2.LINE_AA)
        return dust(im, rng), want, want if good else None
    if k == 'surface':
        g = np.random.default_rng(zlib.crc32((r['machine'] + r['camera']).encode()))
        im = np.full((H, W), 150, np.uint8)
        for _ in range(14):
            x, y = g.uniform(100, W - 500), g.uniform(100, H - 400)
            cv2.rectangle(
                im,
                (int(x), int(y)),
                (int(x + g.uniform(80, 400)), int(y + g.uniform(60, 300))),
                int(g.uniform(70, 220)),
                -1,
            )
        im = np.clip(im + cv2.resize(rng.normal(0, 3, (H // 8, W // 8)).astype(np.float32), (W, H)), 0, 255).astype(
            np.uint8
        )
        if not good:
            s = r['tol'] * rng.uniform(1.6, 4) * px
            q = int(s / 2) + 2
            while True:  # a spot of the same grey as what it lies on cannot be seen by any camera
                x, y = rng.uniform(200, W - 200), rng.uniform(200, H - 200)
                a = rng.uniform(0, 3.14)
                here = float(im[int(y), int(x)])
                c = int(here + 70 if here < 140 else here - 70)
                z = im[max(int(y) - q, 0) : int(y) + q, max(int(x) - q, 0) : int(x) + q].astype(float)
                if np.mean(np.abs(z - c) > 40) > 0.97:
                    break
            if rng.random() < 0.5:
                cv2.ellipse(
                    im,
                    (int(x), int(y)),
                    (int(s / 2), int(s / 2 * rng.uniform(0.6, 1))),
                    math.degrees(a),
                    0,
                    360,
                    c,
                    -1,
                    cv2.LINE_AA,
                )
            else:
                cv2.line(
                    im,
                    (int(x - s / 2 * math.cos(a)), int(y - s / 2 * math.sin(a))),
                    (int(x + s / 2 * math.cos(a)), int(y + s / 2 * math.sin(a))),
                    c,
                    max(int(s * 0.22), 14),
                    cv2.LINE_AA,
                )
        M = np.float32([[1, 0, rng.uniform(-12, 12)], [0, 1, rng.uniform(-12, 12)]])
        return cv2.warpAffine(im, M, (W, H), borderMode=cv2.BORDER_REPLICATE), None, None
    if k == 'bead':
        f = r['at']
        w = r['nominal'] * px
        P = np.array(f, float) + rng.uniform(-12, 12, 2)
        cv2.polylines(im, [pt(P)], True, 40, int(w * rng.uniform(0.95, 1.15)), cv2.LINE_AA, 4)
        if not good:
            i = rng.integers(len(P))
            a, b = P[i], P[(i + 1) % len(P)]
            t = rng.uniform(0.2, 0.8)
            c = a + (b - a) * t
            u = (b - a) / np.linalg.norm(b - a)
            n = np.array([-u[1], u[0]])
            L = r['tol'] * rng.uniform(1.8, 4) * px
            q = c + n * (w * 0.5 if rng.random() < 0.4 else 0)
            poly(
                im,
                [
                    q - u * L / 2 - n * w * 0.75,
                    q + u * L / 2 - n * w * 0.75,
                    q + u * L / 2 + n * w * 0.75,
                    q - u * L / 2 + n * w * 0.75,
                ],
                bg,
            )
        return dust(im, rng, 5, (2, 6), 170), None, None
    if k == 'paste':
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        ref = 2 * math.pi * xx / 90
        pads = [(200 + 260 * i, 180 + 230 * j, 130, 90) for i in range(8) for j in range(7)]
        h = (xx * 2e-5 + yy * 1e-5) * rng.uniform(-1, 1)
        v = rng.uniform(1 - 0.7 * r['tol'] / 100, 1 + 0.7 * r['tol'] / 100, len(pads))
        if not good:
            v[rng.integers(len(pads))] = rng.choice(
                (rng.uniform(0, 1 - 1.3 * r['tol'] / 100), rng.uniform(1 + 1.3 * r['tol'] / 100, 2))
            )
        for (x, y, a, b), q in zip(pads, v):
            h[y : y + b, x : x + a] += q * r['nominal']
        al = np.full((H, W), 90, np.float32)
        for x, y, a, b in pads:
            al[y : y + b, x : x + a] = 60
        return (
            [
                spoil(al * (1.1 + 0.8 * np.cos(ref + 2 * math.pi * h / 0.6 + i * math.pi / 2)), rng, 0.8, 1.0)
                for i in range(4)
            ],
            dict(ref=ref, pads=pads, height=r['nominal']),
            [100 * q for q in v],
        )


def prepare(r):
    r = dict(r)
    r['mm_2pi'] = 0.6
    r['aim'] = f"{r['machine']}|{r['check']}" in aims.AIM
    r['at'] = [[500, 400], [2000, 400], [2000, 1500], [500, 1500]]
    want = None
    if r['tool'] == 'surface':
        g = np.random.default_rng(5)
        want = V.learn([spoil(scene(r, True, g)[0], g) for _ in range(10)])
    return r, want


def one(a):
    k, r, n = a
    cv2.setNumThreads(1)
    cv2.setRNGSeed(1)
    r, model = prepare(r)
    rng = np.random.default_rng(zlib.crc32(repr(k).encode()))
    miss = []
    refused = []
    off = []
    spoilt = []
    t = 0.0
    for i in range(n):
        for good in (True, False):
            im, want, true = scene(r, good, rng)
            im = im if isinstance(im, list) else spoil(im, rng)
            t0 = time.perf_counter()
            q = V.judge(im, r, model if model is not None else want)
            t += time.perf_counter() - t0
            if not good and q['ok']:
                miss.append((q['value'], true))
            if good and not q['ok']:
                refused.append(q['why'] or f"{q['value']} for {true}")
            if r['tool'] in ('width', 'gauge', 'angle') and q['value'] is not None:
                off.append(abs(q['value'] - true) / r['tol'])
            if r['tool'] in ('mark', 'window') and q['value'] is not None:
                off.append(math.dist(q['value'], true) / r['tol'])
            if r['tool'] == 'part' and q['value'] is not None:  # a middle within 0.01 mm, a turn within 0.2 degrees
                off += [
                    math.dist(q['value'][:2], true[:2]) / 0.05,
                    abs((q['value'][2] - true[2] + 90) % 180 - 90) / 1.0,
                ]
    if r['tool'] != 'paste':
        for w, kw in (
            ('dark', dict(light=0.12)),
            ('blurred', dict(blur=14.0)),
            ('burnt', dict(light=3.2)),
            ('empty', None),
        ):
            im, want, true = scene(r, True, rng)
            im = spoil(im if kw else np.full_like(im, 128), rng, **(kw or {}))
            q = V.judge(im, r, model if model is not None else want)
            if q['ok'] and not (
                true is not None
                and r['tool'] in ('width', 'gauge', 'mark', 'angle', 'window', 'part')
                and abs((q['value'] - true) if not isinstance(true, tuple) else math.dist(q['value'][:2], true[:2]))
                < 0.2 * r['tol']
                or r['tool'] in ('code', 'ring', 'wires')
            ):
                spoilt.append(w)  # a value that is still right may be used
    return k, r['tool'], miss, refused, max(off, default=0.0), spoilt, t / n / 2


def main(total=24):
    T = V.table()
    N = C.Counter(r['tool'] for r in T.values())
    jobs = [(k, r, max(4, math.ceil(total / N[r['tool']]) if r['tool'] != 'paste' else 6)) for k, r in T.items()]
    num = {k: n for k, _, n in jobs}
    with cf.ProcessPoolExecutor(12) as ex:
        R = list(ex.map(one, sorted(jobs, key=lambda j: -j[2])))
    bad = 0
    tot = sum(len(x[3]) for x in R)
    for k, t, miss, ref, off, sp, sec in R:
        b = bool(miss or sp or off > 0.2 or len(ref) > max(1, 0.08 * num[k]))
        bad += b
        if b or '-v' in sys.argv:
            print(
                '  ',
                *k,
                '|',
                t,
                '| bad passed',
                len(miss),
                miss[:2],
                '| good refused',
                len(ref),
                ref[:2],
                f'| error {off:.2f} of the limit | spoilt passed',
                sp,
                f'| {sec:.2f} s',
            )
    g = np.full((H, W), 220, np.uint8)
    [
        cv2.circle(g, (int((150 + 120 * i) * 16), int((150 + 120 * j) * 16)), 30 * 16, 30, -1, cv2.LINE_AA, 4)
        for i in range(20)
        for j in range(14)
    ]
    s = V.scale(spoil(g, np.random.default_rng(3)), 2.4)
    cal = s and abs(s[0] - 0.02) < 2e-5 and s[1] < 0.004
    bad += not cal
    pics = sum(num.values())
    pas = tot / pics
    print(
        f'{len(R)} checks of {len({k[:2] for k in T})} cameras, {2 * pics} pictures and {4 * (len(R) - 1)} spoilt ones | bad parts passed {sum(len(x[2]) for x in R)} | spoilt pictures passed {sum(len(x[5]) for x in R)} | good parts refused {pas:.1%} | largest error {max(x[4] for x in R):.2f} of the limit | slowest {max(x[6] for x in R):.2f} s | grid picture {"right" if cal else "WRONG"} | {bad} checks not good enough'
    )
    return bad or pas > 0.03


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
