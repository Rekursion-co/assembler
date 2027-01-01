"""The picture programs of all cameras. One small set of measuring tools, one line in vision.csv for each camera (what it looks at, how wide it sees, what is allowed).
Every tool answers dict(ok, value, why): ok True or False when it is sure, None when the picture itself is not good enough (dark, burnt out, blurred, part missing). None and False both stop the job.
Tested on drawn pictures with wrong light, blur, noise, tilt and dirt (python Control/vision.py --test). Real parts look different: the limits marked 'learn' are taken from ten good parts on the bench.
"""

import csv, json, math, pathlib, sys, time, collections as C

sys.dont_write_bytecode = True
import numpy as np, cv2
import modules

H = pathlib.Path(__file__).resolve().parent
SCALE = H / 'learned/scale.json'
W_, H_ = 2592, 1944  # pixels of the 5 megapixel camera
gray = lambda im: im if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


def usable(im, soft=0.35):
    """Reason why this picture must not be judged, or ''. Sharpness: share of the edge height that falls within three pixels."""
    g = gray(im)
    lo, hi = np.percentile(g[::2, ::2], (0.05, 99.95))  # a mark may cover a thousandth of the picture only
    if hi < 60:
        return 'too dark'
    if np.mean(g > 252) > 0.02:
        return 'burnt out'
    if hi - lo < 45:
        return 'no contrast'
    gx = np.abs(g[:, 3:].astype(np.int16) - g[:, :-3])
    gy = np.abs(g[3:].astype(np.int16) - g[:-3])
    t = max(np.percentile(gx, 99.98), np.percentile(gy, 99.98)) / (hi - lo)
    return 'blurred' if t < soft else ''


def cross(line, up=None):
    """Places where a grey profile crosses half height, to a tenth of a pixel: [(place, +1 dark to light / -1)]."""
    l = cv2.GaussianBlur(line.reshape(1, -1).astype(np.float32), (0, 0), 1.2).ravel()
    lo, hi = np.percentile(l, (5, 95))
    m = (lo + hi) / 2
    s = l > m
    i = np.flatnonzero(s[1:] != s[:-1])
    out = []
    for (
        k
    ) in (
        i
    ):  # half height once more, from what lies 6 to 16 pixels on either side: uneven light moves the edge otherwise
        a, b = l[max(k - 15, 0) : max(k - 5, 1)], l[k + 6 : k + 17]
        u = (float(np.median(a)) + float(np.median(b))) / 2 if len(b) and len(a) else m
        j = l[max(k - 5, 0) : k + 7] > u
        q = np.flatnonzero(j[1:] != j[:-1])
        n = max(k - 5, 0) + min(q, key=lambda v: abs(v + max(k - 5, 0) - k)) if len(q) else k
        u = u if len(q) else m
        out.append((float(n + (u - l[n]) / (l[n + 1] - l[n])), 1 if s[k + 1] else -1))
    return out


def lines(g, box, across, n=41):
    """Edges found on n parallel cuts through a box (x0, y0, x1, y1): list of lists."""
    x0, y0, x1, y1 = map(int, box)
    out = []
    for t in np.linspace(0.04, 0.96, n):
        if across == 'x':
            y = int(y0 + t * (y1 - y0))
            p = g[max(y - 2, 0) : y + 3, x0:x1].mean(0)
            out.append([(x0 + a, y, d) for a, d in cross(p)])
        else:
            x = int(x0 + t * (x1 - x0))
            p = g[y0:y1, max(x - 2, 0) : x + 3].mean(1)
            out.append([(x, y0 + a, d) for a, d in cross(p)])
    return out


def fit(P):
    """Straight line through points that may contain a few wrong ones: (point, direction, rest in pixels)."""
    P = np.array(P, np.float32)
    for _ in range(4):
        v = cv2.fitLine(P, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        d = np.abs((P[:, 0] - v[2]) * v[1] - (P[:, 1] - v[3]) * v[0])
        k = d < max(3 * np.median(d), 0.6)
        if k.all() or k.sum() < 8:
            break
        P = P[k]
    return v[2:], v[:2], float(np.sqrt(np.mean(d[k] ** 2)))


def width(im, r, want=None):
    """Width of a dark or light body between its two outer edges, in mm, measured square to the edges."""
    g = gray(im)
    L = [l for l in lines(g, (40, 40, W_ - 40, H_ - 40), 'x') if len(l) >= 2]
    if len(L) < 25:
        return dict(ok=None, value=None, why='edges not found')
    a, b = fit([l[0][:2] for l in L]), fit([l[-1][:2] for l in L])
    n = np.array([-a[1][1], a[1][0]])
    c = abs(float(np.dot(a[1], b[1])))
    if max(a[2], b[2]) > 2.5 or c < math.cos(math.radians(1.5)):
        return dict(ok=None, value=None, why='edges not straight or not parallel')
    v = abs(float(np.dot(b[0] - a[0], n))) * r['mm_px']
    return dict(ok=abs(v - r['nominal']) <= r['tol'], value=round(v, 4), why='')


def gauge(im, r, want=None):
    """Length of a shadow from the edge of the picture to its tip, along x."""
    g = gray(im)
    m = g < (int(g.min()) + int(g.max())) / 2
    k = np.flatnonzero(m.sum(1) > 60)
    if len(k) < 40:
        return dict(ok=None, value=None, why='no shadow')
    q_ = np.ones((25, 25), np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, q_), cv2.MORPH_CLOSE, q_)
    k = np.flatnonzero(m.sum(1) > 60)  # dust is smaller than 25 pixels
    if len(k) < 40:
        return dict(ok=None, value=None, why='no shadow')
    tip = []
    mid = np.linspace(k[0] + 0.1 * len(k), k[-1] - 0.1 * len(k), 41).astype(int)
    for y in mid:
        c = cross(g[y - 1 : y + 2].mean(0))
        c = [q for q in c if q[1] > 0]
        e = np.flatnonzero(m[y])
        if c and len(e):
            n = min(c, key=lambda q: abs(q[0] - e[-1]))[0]
            abs(n - e[-1]) < 8 and tip.append(n)
    if len(tip) < 25:
        return dict(ok=None, value=None, why='tip not found')
    v = float(np.percentile(np.convolve(tip, np.ones(3) / 3, 'valid'), 90)) * r['mm_px']
    return dict(ok=abs(v - r['nominal']) <= r['tol'], value=round(v, 4), why='')


def mark(im, r, want=None):
    """Centre of a round mark or hole against the middle of the picture: (x, y) in mm. Diameter and roundness must fit, so dirt is not taken for a mark."""
    g = cv2.GaussianBlur(gray(im), (0, 0), 1.5)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    best = None
    for inv in (b, 255 - b):
        for c in cv2.findContours(inv, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]:
            if len(c) < min(60, 2 * r['nominal'] / r['mm_px']):
                continue
            (x, y), (p, q), _ = cv2.fitEllipse(c)
            d = (p + q) / 2 * r['mm_px']
            round_ = 4 * math.pi * cv2.contourArea(c) / max(cv2.arcLength(c, True) ** 2, 1)
            if abs(d - r['nominal']) > 0.12 * r['nominal'] or p / max(q, 1e-6) < 0.93 or round_ < 0.72:
                continue
            e = abs(d - r['nominal']) + (1 - round_)
            if best is None or e < best[0]:
                best = e, c, x, y
    if not best:
        return dict(ok=None, value=None, why='mark not found')
    _, c, x, y = best
    P = []  # edge again on 60 rays in the grey picture
    for t in np.linspace(0, 2 * math.pi, 60, False):
        R = r['nominal'] / 2 / r['mm_px']
        s = np.linspace(0.75 * R, 1.25 * R, 80, dtype=np.float32)
        l = cv2.remap(
            g,
            (x + s * math.cos(t)).astype(np.float32).reshape(1, -1),
            (y + s * math.sin(t)).astype(np.float32).reshape(1, -1),
            cv2.INTER_LINEAR,
        ).ravel()
        k = cross(l)
        if k:
            a = min(k, key=lambda q: abs(q[0] - 39.5))[0]
            P.append(
                (
                    x + s[0] * math.cos(t) + a * (s[1] - s[0]) * math.cos(t),
                    y + s[0] * math.sin(t) + a * (s[1] - s[0]) * math.sin(t),
                )
            )
    if len(P) < 40:
        return dict(ok=None, value=None, why='edge of the mark not clear')
    P = np.array(P)
    A = np.c_[2 * P, np.ones(len(P))]
    k = np.ones(len(P), bool)
    for _ in range(3):
        s = np.linalg.lstsq(A[k], (P[k] ** 2).sum(1), rcond=None)[0]
        e = np.abs(np.hypot(*(P - s[:2]).T) - math.sqrt(s[2] + s[0] ** 2 + s[1] ** 2))
        k = e < max(3 * np.median(e), 0.5)
    v = (round(float(s[0] - W_ / 2) * r['mm_px'], 4), round(float(s[1] - H_ / 2) * r['mm_px'], 4))
    return dict(ok=math.hypot(*v) <= r['tol'], value=v, why='')


def angle(im, r, want=None):
    """Angle between the two longest straight edges, in degrees."""
    g = cv2.GaussianBlur(gray(im), (0, 0), 2)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    c = max(cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea, default=None)
    if c is None or cv2.contourArea(c) < 2e4:
        return dict(ok=None, value=None, why='part not found')
    P = c[:, 0].astype(np.float32)
    P = P[(P[:, 0] > 12) & (P[:, 0] < W_ - 12) & (P[:, 1] > 12) & (P[:, 1] < H_ - 12)]
    q = P.copy()
    L = []
    rng = np.random.default_rng(1)
    for _ in range(2):
        best = None
        for _ in range(250):
            i, j = rng.integers(0, len(q), 2)
            d = q[j] - q[i]
            n = np.hypot(*d)
            if n < 250:
                continue
            e = np.abs((q[:, 0] - q[i, 0]) * d[1] - (q[:, 1] - q[i, 1]) * d[0]) / n
            k = e < 1.6
            if best is None or k.sum() > best.sum():
                best = k
        if best is None or best.sum() < 300:
            return dict(ok=None, value=None, why='edge too short')
        o, u, _ = fit(q[best])
        L.append((o, u, q[best].mean(0)))
        e = np.abs((q[:, 0] - L[-1][0][0]) * L[-1][1][1] - (q[:, 1] - L[-1][0][1]) * L[-1][1][0])
        q = q[e > 12]
        if len(L) < 2 and len(q) < 300:
            return dict(ok=None, value=None, why='second edge not found')
    (o1, u1, m1), (o2, u2, m2) = L
    D = np.array([u1, -u2]).T
    if abs(np.linalg.det(D)) < 0.05:
        return dict(ok=None, value=None, why='edges parallel')
    c0 = o1 + u1 * np.linalg.solve(D, o2 - o1)[0]
    v1, v2 = m1 - c0, m2 - c0
    a = math.degrees(
        math.acos(max(-1.0, min(1.0, float(np.dot(u1 * np.sign(np.dot(u1, v1)), u2 * np.sign(np.dot(u2, v2)))))))
    )
    return dict(ok=abs(a - r['nominal']) <= r['tol'], value=round(a, 3), why='')


def part(im, r, want=None):
    """Middle against the middle of the picture (mm) and direction of the long side (0 to 180 degrees) of a small part on the nozzle: (x, y, angle). nominal: length of the long side."""
    g = cv2.GaussianBlur(gray(im), (0, 0), 2)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    edge = np.concatenate([b[0], b[-1], b[:, 0], b[:, -1]])
    b = 255 - b if np.mean(edge) > 128 else b  # the part is what does not touch the edge of the picture
    c = max(cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea, default=None)
    if c is None or cv2.contourArea(c) < 2e4:
        return dict(ok=None, value=None, why='part not found')
    if c.min() < 3 or c[:, 0, 0].max() > W_ - 4 or c[:, 0, 1].max() > H_ - 4:
        return dict(ok=None, value=None, why='part not wholly in the picture')
    P = c[:, 0].astype(np.float32)
    (x, y), (w, h), a = cv2.minAreaRect(P)
    if cv2.contourArea(c) < 0.93 * w * h:
        return dict(ok=None, value=None, why='no rectangle: dirt or a broken part')
    a = math.radians(a if w >= h else a + 90)
    u, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    q = P - (x, y)
    s, t = q @ u, q @ n
    L, K = max(w, h) / 2, min(w, h) / 2
    m, side = [], []
    for v, z, o, l, k in (
        (n, t, s, K, L),
        (u, s, t, L, K),
    ):  # straight lines through opposite sides, without the corners
        for f in (-1, 1):
            i = (np.abs(z - f * l) < 6) & (np.abs(o) < 0.85 * k)
            if i.sum() < 40:
                return dict(ok=None, value=None, why='edge too short')
            side.append(np.polyfit(o[i], z[i], 1))
        m.append((side[-1][1] + side[-2][1]) / 2)
    slope = (side[0][0] + side[1][0]) / 2
    c0 = np.array([x, y]) + n * m[0] + u * m[1]
    long = (side[3][1] - side[2][1] + 1) * r['mm_px']  # a contour runs through the middles of the pixels
    v = (
        round(float(c0[0] + 0.5 - W_ / 2) * r['mm_px'], 4),
        round(float(c0[1] + 0.5 - H_ / 2) * r['mm_px'], 4),
        round(math.degrees(a + math.atan(slope)) % 180, 3),
    )
    good = abs(long - r['nominal']) <= r['tol']
    return dict(ok=good, value=v, why='' if good else f'part is {long:.2f} mm long')


def window(im, r, want=None):
    """A mark on the board seen through the round window of the stencil, four times as wide: (x, y) of the mark against the middle of the window, in mm. Camera and arm may stand anywhere."""
    a = mark(im, dict(r, nominal=4 * r['nominal']))
    b = mark(im, r)
    if a['value'] is None or b['value'] is None:
        return dict(
            ok=None, value=None, why='window not found' if a['value'] is None else 'mark not found in the window'
        )
    v = tuple(round(p - q, 4) for p, q in zip(b['value'], a['value']))
    return dict(ok=math.hypot(*v) <= r['tol'], value=v, why='')


def code(im, r, want=None):
    """Printed QR code. The text must be the one the job expects: a readable but wrong label is a fault, not a pass."""
    g = gray(im)
    D = cv2.QRCodeDetector()
    t = ''
    for f, e in ((0.5, 0), (0.25, 0), (1.0, 0), (0.5, 1)):
        k = cv2.resize(g, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        k = cv2.createCLAHE(3.0, (8, 8)).apply(k) if e else k
        try:
            t, p, _ = D.detectAndDecode(k)
        except cv2.error:
            t = ''  # the reader of OpenCV trips over a few pictures: that is a picture it cannot read, not a crash
        if t:
            break
    if not t:
        return dict(ok=None, value=None, why='code not readable')
    return dict(
        ok=want is None or t == want, value=t, why='' if want is None or t == want else 'another part than expected'
    )


def ring(im, r, want=None):
    """Tool number turned into the neck of the holder: ten steps of 1 mm between two full collars, each step full width (0) or 0.4 mm deeper (1). Reads at any angle. The number of ones must be even."""
    g = gray(im)
    m = (g < (int(np.percentile(g, 2)) + int(np.percentile(g, 98))) / 2).astype(np.uint8)
    w = m.sum(1).astype(float) * r['mm_px']
    k = np.flatnonzero(w > 0.5 * r['nominal'])
    if len(k) < 100:
        return dict(ok=None, value=None, why='holder not found')
    top = float(np.median(w[k][w[k] >= np.percentile(w[k], 80)]))
    s = w > top - 0.4
    y0 = k[0]
    px = 1 / r['mm_px']
    b = []
    for i in range(12):
        a = w[int(y0 + (i + 0.25) * px) : int(y0 + (i + 0.75) * px)]
        b.append(float(np.median(a)) if len(a) else 0.0)
    d = [top - v for v in b]
    if not all(map(math.isfinite, d)) or d[0] > 0.25 or d[11] > 0.25 or any(0.25 < v < 0.55 or v > 1.1 for v in d):
        return dict(ok=None, value=None, why='steps not clear')
    v = [int(x > 0.4) for x in d[1:11]]
    if sum(v) % 2:
        return dict(ok=None, value=None, why='check step wrong')
    n = int(''.join(map(str, v[:9])), 2)
    return dict(
        ok=want is None or n == want, value=n, why='' if want is None or n == want else 'another tool than expected'
    )


COLOUR = dict(
    red=(0, 1),
    orange=(12, 1),
    yellow=(28, 1),
    green=(62, 1),
    blue=(112, 1),
    violet=(145, 1),
    white=(0, 0),
    black=(0, -1),
)


def wires(im, r, want=None):
    """Colours of the wires in a comb from left to right. A missing, doubled or swapped wire is a fault."""
    v = cv2.cvtColor(im[H_ // 2 - 60 : H_ // 2 + 60], cv2.COLOR_BGR2HSV).reshape(120, W_, 3)
    m = np.median(v, 0)
    n = int(r['nominal'])
    p = (W_ - 240) / n
    out = []
    for i in range(n):
        c = np.median(m[int(120 + (i + 0.36) * p) : int(120 + (i + 0.64) * p)], 0)
        h, s, l = c
        if s < 70:
            out.append('white' if l > 135 else 'black' if l < 62 else '?')
        elif l < 45:
            out.append('black')
        else:
            out.append(
                min(
                    (k for k, q in COLOUR.items() if q[1] == 1),
                    key=lambda k: min(abs(h - COLOUR[k][0]), 180 - abs(h - COLOUR[k][0])),
                )
            )
    if '?' in out:
        return dict(ok=False, value=out, why=f'wire {out.index("?") + 1} missing')
    bad = [i + 1 for i, (a, b) in enumerate(zip(out, want or out)) if a != b]
    return dict(ok=not bad, value=out, why=f'wrong at {bad}' if bad else '')


def learn(pics):
    """Good picture and its usual spread, from about ten good parts."""
    P = [
        cv2.resize(cv2.GaussianBlur(gray(p), (0, 0), 2), None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA).astype(
            np.float32
        )
        for p in pics
    ]
    a = [P[0]] + [_onto(p, P[0]) for p in P[1:]]
    a = [p / max(np.median(p), 1) * 100 for p in a]
    return np.mean(a, 0), np.maximum(np.std(a, 0), 2.0)


def _onto(p, ref):
    w = cv2.createHanningWindow(ref.shape[::-1], cv2.CV_32F)
    (dx, dy), _ = cv2.phaseCorrelate(ref.copy(), p.copy(), w)
    return cv2.warpAffine(p, np.float32([[1, 0, -dx], [0, 1, -dy]]), ref.shape[::-1], borderMode=cv2.BORDER_REPLICATE)


def surface(im, r, want=None):
    """Compares with the good picture. A spot that differs by more than six times the usual spread and is larger than allowed is a fault. Size in mm."""
    mean, sd = want
    p = cv2.resize(cv2.GaussianBlur(gray(im), (0, 0), 2), None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA).astype(
        np.float32
    )
    p = _onto(p, mean / 100 * np.median(p))
    p = p / max(np.median(p), 1) * 100
    d = p - mean
    d -= cv2.blur(d, (201, 201))
    z = np.abs(d) / np.sqrt(sd**2 + 4)
    z[:12] = z[-12:] = 0
    z[:, :12] = z[:, -12:] = 0
    e = cv2.dilate(cv2.morphologyEx(mean, cv2.MORPH_GRADIENT, np.ones((5, 5))), np.ones((3, 3)))
    lim = 6 + 0.12 * e
    n, _, st, _ = cv2.connectedComponentsWithStats(
        cv2.morphologyEx((z > lim).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    )
    s = max((math.hypot(q[2], q[3]) for q in st[1:]), default=0) * 4 * r['mm_px']  # pieces of one spot are joined
    return dict(ok=bool(s <= r['tol']), value=round(float(s), 3), why='' if s <= r['tol'] else 'spot or missing piece')


def bead(im, r, want=None):
    """Seal or glue line round a frame: longest break and narrowest place. tol is the longest break allowed in mm, nominal the least width."""
    g = gray(im)
    m = (cv2.GaussianBlur(g, (0, 0), 1.5) < (int(np.percentile(g, 1)) + int(np.percentile(g, 90))) / 2).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))
    d = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    f = r['at']
    P = [
        (x, y)
        for a, b in zip(f, f[1:] + f[:1])
        for x, y in zip(np.linspace(a[0], b[0], 700), np.linspace(a[1], b[1], 700))
    ]
    q = int(0.7 / r['mm_px'])
    w = (
        np.array([2 * d[max(int(y) - q, 0) : int(y) + q + 1, max(int(x) - q, 0) : int(x) + q + 1].max() for x, y in P])
        * r['mm_px']
    )
    step = sum(math.dist(a, b) for a, b in zip(f, f[1:] + f[:1])) / len(P) * r['mm_px']
    bad = np.r_[w, w] < r['nominal'] * 0.75
    run = best = 0
    for b in bad:
        run = run + 1 if b else 0
        best = max(best, run)
    L = min(best, len(w)) * step + (2 * q * r['mm_px'] if best else 0) * 0.5
    return dict(
        ok=bool(L <= r['tol']), value=round(float(L), 2), why='' if L <= r['tol'] else 'break or thin place in the line'
    )


def paste(ims, r, want=None):
    """Height of solder paste from four pictures of a stripe pattern shifted by a quarter each. Volume of every pad against the wish, in percent."""
    I = [gray(i).astype(np.float32) for i in ims]
    amp = np.hypot(I[3] - I[1], I[0] - I[2]) / 2
    if np.median(amp) < 8:
        return dict(ok=None, value=None, why='stripes too weak')
    ph = np.arctan2(I[3] - I[1], I[0] - I[2])
    ref = want['ref']
    h = np.angle(np.exp(1j * (ph - ref))) / (2 * math.pi) * want['mm_2pi']
    pads = want['pads']
    mask = np.ones(h.shape, bool)
    for x, y, a, b in pads:
        mask[y - 12 : y + b + 12, x - 12 : x + a + 12] = False
    yy, xx = np.nonzero(mask[::16, ::16])
    A = np.c_[xx * 16, yy * 16, np.ones(len(xx))]
    c = np.linalg.lstsq(A, h[::16, ::16][mask[::16, ::16]], rcond=None)[0]
    Y, X = np.mgrid[: h.shape[0], : h.shape[1]]
    h = h - (c[0] * X + c[1] * Y + c[2])
    v = [float(h[y : y + b, x : x + a].mean() / want['height'] * 100) for x, y, a, b in pads]
    bad = [i for i, q in enumerate(v) if not 100 - r['tol'] <= q <= 100 + r['tol']]
    return dict(ok=not bad, value=[round(q) for q in v], why=f'pads {bad}' if bad else '')


TOOL = dict(
    width=width,
    gauge=gauge,
    mark=mark,
    angle=angle,
    part=part,
    window=window,
    code=code,
    ring=ring,
    wires=wires,
    surface=surface,
    bead=bead,
    paste=paste,
)


def fitted(im):
    """Every camera gives pictures of the same size: a wider sensor is made smaller and gets grey bars above and below."""
    if im.shape[:2] == (H_, W_):
        return im
    k = W_ / im.shape[1]
    im = cv2.resize(im, (W_, round(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
    d = H_ - im.shape[0]
    if d < 0:
        return im[-d // 2 : -d // 2 + H_]
    m = tuple(float(v) for v in np.atleast_1d(np.median(im.reshape(-1, *im.shape[2:]), axis=0)))
    return cv2.copyMakeBorder(im, d // 2, d - d // 2, 0, 0, cv2.BORDER_CONSTANT, value=m if im.ndim == 3 else m[0])


def judge(im, r, want=None):
    if r['tool'] == 'mark' and want is not None:
        return beside(im, r, want)
    w = '' if r['tool'] == 'paste' else usable(im, 0.3)
    return dict(ok=None, value=None, why=w) if w else TOOL[r['tool']](im, r, want)


def beside(im, r, zero):
    """A mark against the place where the camera saw it on parts that a person had measured. Only the 8 mm around that place count; a mark of a few pixels is made larger first."""
    px = 1 / r['mm_px']
    c = np.array([W_ / 2, H_ / 2]) + np.array(zero) * px
    h = np.array([4.0, 3.0]) * px + r['nominal'] * px / 2
    if min(*c, *(np.array([W_, H_]) - c)) < 0.65 * r['nominal'] * px:
        return dict(ok=None, value=None, why='the taught place lies at the edge of the picture')
    a, b = np.maximum(np.round(c - h), 0).astype(int), np.minimum(np.round(c + h), (W_, H_)).astype(int)
    k = max(1.0, 60 / (r['nominal'] * px))
    part_ = im[a[1] : b[1], a[0] : b[0]]
    big = cv2.resize(part_, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    w = usable(part_, 0.3)
    if w:
        return dict(ok=None, value=None, why=w)
    q = mark(big, dict(r, mm_px=r['mm_px'] / k))
    if q['value'] is None:
        return q
    p = (
        (np.array(q['value']) / (r['mm_px'] / k) + (W_ / 2, H_ / 2) + 0.5) / k - 0.5 + a
    )  # the same point in the whole picture
    v = tuple(round(float(x), 4) for x in (p - (W_ / 2, H_ / 2)) * r['mm_px'] - zero)
    return dict(ok=math.hypot(*v) <= r['tol'], value=v, why='')


def scale(im, pitch):
    """mm for each pixel from a picture of a printed dot grid, and how much it changes from corner to corner (tilt of the camera)."""
    p = cv2.SimpleBlobDetector_Params()
    p.filterByColor = True
    p.blobColor = 0
    p.minArea, p.maxArea = 200, 60000
    k = np.array([q.pt for q in cv2.SimpleBlobDetector_create(p).detect(gray(im))])
    if len(k) < 30:
        return None
    d = np.linalg.norm(k[:, None] - k[None], axis=2)
    np.fill_diagonal(d, 1e9)
    n = d.min(1)
    A = np.c_[k - k.mean(0), np.ones(len(k))]
    c = np.linalg.lstsq(A, n, rcond=None)[0]
    return pitch / float(np.median(n)), float(np.hypot(c[0] * W_, c[1] * H_) / np.median(n))


def table():
    """One row for each check. The width of the picture is the real one of the chosen lens (sight.csv, by src/sight.py), not the wish in vision.csv."""
    R = {}
    real = json.loads(SCALE.read_text()) if SCALE.exists() else {}  # measured on the machine with the printed grid
    see = {
        (r['machine'], r['camera'], r['check']): float(r['sees_mm'])
        for r in csv.DictReader(open(H / 'sight.csv', encoding='utf-8'))
    }
    for r in csv.DictReader(open(H / 'vision.csv', encoding='utf-8')):
        r.update({k: float(r[k]) for k in ('sees_mm', 'nominal', 'tol')})
        k = r['machine'], r['camera'], r['check']
        r['sees_mm'] = real.get('|'.join(k[:2]), see[k])
        r['mm_px'] = r['sees_mm'] / W_
        R[k] = r
    for q in modules.rows(modules.JOINED, 'cameras'):
        k = q['machine'], q['camera'], q['check']
        sees = real.get('|'.join(k[:2]), q['sees_mm'])
        R[k] = dict(q, sees_mm=sees, mm_px=sees / W_)
    return R


if __name__ == '__main__':
    if '--test' in sys.argv:
        import test_vision

        sys.exit(test_vision.main())
    if (
        '--grid' in sys.argv
    ):  # python vision.py --grid MACHINE CAMERA picture.png 2.0: a printed grid of dots, so many mm apart, lay where the target lies
        m, c, f, pitch = sys.argv[sys.argv.index('--grid') + 1 :][:4]
        q = scale(fitted(cv2.imread(f)), float(pitch))
        want = next(r['sees_mm'] for k, r in table().items() if k[:2] == (m, c))
        if not q or q[1] > 0.02 or not 0.85 < q[0] * W_ / want < 1.15:
            sys.exit(
                f'grid not found, camera tilted or lens at the wrong distance: {q}, wanted {want / W_:.5f} mm for each pixel'
            )
        D = json.loads(SCALE.read_text()) if SCALE.exists() else {}
        D[f'{m}|{c}'] = round(q[0] * W_, 3)
        SCALE.parent.mkdir(exist_ok=True)
        SCALE.write_text(json.dumps(D, indent=1))
        sys.exit(print(f'{m} {c}: the picture is {q[0] * W_:.2f} mm wide'))
    for k, r in table().items():
        print(*k, r['tool'], r['nominal'], r['tol'], f"{r['mm_px'] * 1000:.1f} um per pixel", sep=' | ')
