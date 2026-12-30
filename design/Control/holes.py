"""Finds the screw holes of a part in a picture of the axis cell, and says how far each one lies beside its drawn place. And learns where the camera stands.

python holes.py --test   simulated pictures with noise, dirt, chips and wrong parts, of cameras that hang a little askew: each place has to be right within the error that the plan of the cell counts with, and each fault noticed

What a picture shows of a hole: a dark round spot, brighter metal round it. A spot counts only when it is round, as wide as on the drawing, and near its place.
All holes of a picture belong to parts that lie in one nest, so they are shifted alike. A spot that says something else than the others is not believed.
The holes lie at different heights, up to 26 mm. A camera 16 cm over them shows the higher ones larger and further from the middle, so the height of each hole is a part of the sum.
The camera learns its place from dots that the upright driver makes itself with a felt pen, on a white card with two steps. So camera and driver are measured against each other, and no drawing comes in between.
Never yet used with a real picture.
"""

import sys

import cv2
import numpy as np

SIZE = 1296, 972  # px of a picture: half of the chip of the camera each way, that is enough and four times as fast
LEVEL = 2467.0  # height in the cell from which the heights of holes and dots are counted: the top of a rail MGN9
HIGH = 161.0  # mm that the lens stands over this level, as design/Axis/src/cell.py draws it
VIEW = 72.0, 54.0  # mm that a picture shows at this level. Assumption: it says which lens has to be bought
FAR = 1.5  # mm beside its place that a hole is looked for
WIDE = 0.12  # share that a spot may be wider or narrower than its hole
ROUND = 0.70, 0.86  # area of the spot over that of the box round it: a circle has 0.785
CLEAR = 35.0  # steps of grey between hole and metal
ALIKE = 0.2  # mm that the shift of one hole may differ from the middle of all others in the picture
DOTS = [[x, y, 0.0] for x in (-26.0, 26.0) for y in (-18.0, 18.0)] + [[x, y, 23.0] for x in (-12.0, 12.0) for y in (-7.0, 7.0)]  # x and y in mm from the drawn place of the lens, and the height of the step of the card  # fmt: skip
DOT = 1.2, 6.0  # mm that a dot of the pen may be wide
STANDS = dict(turn=4.0, ax=4.0, ay=4.0, high=20.0)  # degrees and mm that the camera may stand beside its drawn place
AIMS = 2.0  # mm that the lists of design/Axis/src/lists.py leave free at the rim of a picture for a camera that is not quite right
MOST = 3.5  # mm: the widest hole
RIM = FAR + MOST + AIMS  # mm that stay free round the middle of a hole in a picture
WOBBLE = 0.15  # mm that a dot may lie beside the place where the others say that it is
CAL = dict(x=0.0, y=0.0, high=HIGH, px=SIZE[0] / VIEW[0], turn=0.0, ax=0.0, ay=0.0)  # as drawn


def looks(cal):
    """Turns the cell into the sight of the camera. ax, ay: degrees that it hangs askew."""
    (a, b, c), z, o = np.radians([cal['turn'], cal['ax'], cal['ay']]), 0.0, 1.0
    turn = np.array([[np.cos(a), np.sin(a), z], [-np.sin(a), np.cos(a), z], [z, z, o]])
    one = np.array([[o, z, z], [z, np.cos(b), np.sin(b)], [z, -np.sin(b), np.cos(b)]])
    two = np.array([[np.cos(c), z, -np.sin(c)], [z, o, z], [np.sin(c), z, np.cos(c)]])
    return turn @ one @ two


def place(cal, x, y, up=0.0):
    """Pixel of a point, and how many pixels one mm has there. x, y: mm beside the drawn place of the lens. up: mm over the level.
    cal: where the lens really stands (x, y, high), px (pixels of one mm at the level, straight under it) and how it is turned.
    """
    q = looks(cal) @ (np.array([x - cal['x'], y - cal['y'], up - cal['high']]))
    f = cal['px'] * cal['high'] / -q[2]
    return np.array([SIZE[0] / 2 + f * q[0], SIZE[1] / 2 - f * q[1]]), f


def ground(cal, u, v, up=0.0):
    """The way back: x and y of what this pixel shows, when it lies at this height."""
    f = cal['px'] * cal['high']
    d = looks(cal).T @ np.array([(u - SIZE[0] / 2) / f, (SIZE[1] / 2 - v) / f, -1.0])
    return np.array([cal['x'], cal['y']]) + d[:2] * (up - cal['high']) / d[2]


def short(cal):
    """mm by which the worst place of a hole falls out of the picture of this camera. 0 or less: all of them are in it."""
    worst = -9.0
    for up in sorted({q[2] for q in DOTS}):
        share = 1.0 - up / HIGH
        for i in (-1, 1):
            for k in (-1, 1):
                (u, v), px = place(cal, i * (VIEW[0] / 2 * share - RIM), k * (VIEW[1] / 2 * share - RIM), up)
                e = (FAR + MOST) * px + 1.0
                worst = max(worst, (e - u) / px, (e - v) / px, (u + e - SIZE[0]) / px, (v + e - SIZE[1]) / px)
    return worst


def spot(img, cal, x, y, mm, up=0.0):
    """(dx, dy) of one hole, or why there is none."""
    (u, v), px = place(cal, x, y, up)
    e = int((FAR + mm) * px)
    a, b = int(round(u)) - e, int(round(v)) - e
    if a < 0 or b < 0 or a + 2 * e > img.shape[1] or b + 2 * e > img.shape[0]:
        return 'its place is not in the picture'
    w = cv2.GaussianBlur(img[b : b + 2 * e, a : a + 2 * e], (5, 5), 0).astype(np.float32)
    dark, bright = np.percentile(w, 3), np.percentile(w, 70)
    if bright - dark < CLEAR:
        return 'no dark spot'
    half = (dark + bright) / 2
    n, lab, st, _ = cv2.connectedComponentsWithStats((w < half).astype(np.uint8), connectivity=4)
    best, why = None, 'no dark spot'
    gy, gx = np.mgrid[0 : 2 * e, 0 : 2 * e]
    for i in range(1, n):
        area = st[i, cv2.CC_STAT_AREA]
        d = 2 * np.sqrt(area / np.pi) / px
        if d < 0.3 * mm:
            continue
        fill = area / (st[i, cv2.CC_STAT_WIDTH] * st[i, cv2.CC_STAT_HEIGHT])
        if abs(d / mm - 1) > WIDE or not ROUND[0] <= fill <= ROUND[1]:
            why = 'the spot is not round or has another size'
            continue
        m = cv2.dilate((lab == i).astype(np.uint8), np.ones((5, 5), np.uint8)) * np.clip(half + 20 - w, 0, None)  # weighed by darkness: finer than whole pixels  # fmt: skip
        q = ground(cal, a + (gx * m).sum() / m.sum(), b + (gy * m).sum() / m.sum(), up) - (x, y)
        if best is None or np.hypot(*q) < np.hypot(*best):
            best = q
    if best is None:
        return why
    return best if np.hypot(*best) <= FAR else 'it lies too far beside its place'


def find(img, cal, see):
    """see: [number, x, y, mm wide, mm over the level], x and y from the lens. Gives number -> (dx, dy) or why it was not found."""
    out = {n: spot(img, cal, *q) for n, *q in see}
    good = {n: q for n, q in out.items() if not isinstance(q, str)}
    for n, q in good.items():
        rest = np.array([p for k, p in good.items() if k != n])
        if len(rest) >= 2 and np.hypot(*(np.median(rest, axis=0) - q)) > ALIKE:
            out[n] = 'it lies elsewhere than the others'
    return {n: q if isinstance(q, str) else (round(float(q[0]), 4), round(float(q[1]), 4)) for n, q in out.items()}


# --- the camera learns where it stands ---
def spots(img):
    """Middle of every dark round spot that may be a dot of the pen."""
    w = cv2.GaussianBlur(img, (5, 5), 0).astype(np.float32)
    dark, bright = np.percentile(w, 0.2), np.median(w)
    if bright - dark < CLEAR:
        return []
    n, _, st, mid = cv2.connectedComponentsWithStats((w < (dark + bright) / 2).astype(np.uint8), connectivity=4)
    out = []
    for i in range(1, n):
        area, wide, high = (st[i, k] for k in (cv2.CC_STAT_AREA, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
        d = 2 * np.sqrt(area / np.pi) / CAL['px']
        if DOT[0] < d < DOT[1] and 0.65 < area / (wide * high) < 0.9 and 0.8 < wide / high < 1.25:
            out.append(mid[i])
    return out


def learn(img, dots=None):
    """Where the camera stands, from the dots that the driver has made at these places: (cal, mm that the worst dot lies beside it), or why it cannot be said."""
    dots, P = dots or DOTS, spots(img)
    want = np.array([place(CAL, *q)[0] for q in dots])
    best = []
    for p in P:
        for q in want:  # this spot may be that dot: how many others are then where they should be
            at = want + p - q
            near = [min(P, key=lambda s: np.hypot(*(s - o))) for o in at]  # noqa: B023
            hit = [(k, s) for k, (o, s) in enumerate(zip(at, near)) if np.hypot(*(s - o)) < 3.5 * CAL['px']]
            best = max(best, hit, key=len)
    if len(best) < len(dots):
        return f'{len(best)} of {len(dots)} dots are found: look whether the pen writes, whether the card lies right and whether the light is on'  # fmt: skip
    names = list(CAL)
    off = lambda v: np.concatenate([place(dict(zip(names, v)), *dots[k])[0] - s for k, s in best])  # noqa: E731
    v = np.array([CAL[n] for n in names])
    for _ in range(12):  # Newton's way for all numbers together
        e = off(v)
        J = np.array([(off(v + d) - e) / 1e-3 for d in np.eye(len(v)) * 1e-3]).T
        v = v - np.linalg.lstsq(J, e, rcond=1e-9)[0]
    cal = {n: round(float(q), 5) for n, q in zip(names, v)}
    worst = float(np.hypot(*off(v).reshape(-1, 2).T).max()) / cal['px']
    if worst > WOBBLE:
        return f'a dot lies {worst:.2f} mm beside the others: the pen wobbles, an axis has play, or the card moves'
    bad = [n for n, most in STANDS.items() if abs(cal[n] - CAL[n]) > most]
    x, y = ground(cal, SIZE[0] / 2, SIZE[1] / 2)
    if bad or short(cal) > 0 or abs(cal['px'] / CAL['px'] - 1) > 0.06:
        return f"set the camera right first. It looks {x:.1f} and {y:.1f} mm beside its place and stands {cal['high'] - HIGH:+.0f} mm higher, it is turned by {cal['turn']:.1f} degrees and hangs {cal['ax']:.1f} and {cal['ay']:.1f} degrees askew. The worst hole would lie {max(short(cal), 0.0):.1f} mm outside of its picture. One mm has {cal['px']:.1f} pixels, drawn are {CAL['px']:.1f}"  # fmt: skip
    return cal, round(worst, 3)


# --- simulated pictures ---
def draw(cal, see, shift=(0.0, 0.0), rng=None, light=170, noise=4.0, gone=(), full=(), dirt=(), each=None):
    """The picture that a camera which stands like cal takes. see: as for find(). shift: how all holes lie beside their places."""
    img = np.full((SIZE[1], SIZE[0]), float(light), np.float32)
    img += np.linspace(-12, 12, SIZE[0], dtype=np.float32)[None, :]
    k = 16  # cv2 draws with a sixteenth of a pixel

    def disc(x, y, mm, up, grey):
        (u, v), px = place(cal, x, y, up)
        cv2.circle(img, (int(round(u * k)), int(round(v * k))), int(round(mm / 2 * px * k)), grey, -1, cv2.LINE_AA, 4)

    for n, x, y, mm, up in see:
        dx, dy = (each or {}).get(n, (0.0, 0.0))
        x, y = x + shift[0] + dx, y + shift[1] + dy
        disc(x, y, 1.7 * mm, up, light - 25)
        if n not in gone:
            disc(x, y, mm, up, 30)
        if n in full:
            disc(x + 0.25 * mm, y, 0.8 * mm, up, light + 30)
    for x, y, mm in dirt:
        disc(x, y, mm, see[0][4] if see else 0.0, 40)
    small = cv2.randn(np.empty((SIZE[1], SIZE[0]), np.float32), 0, noise) if rng is None else rng.normal(0, noise, (SIZE[1] // 2, SIZE[0] // 2)).astype(np.float32).repeat(2, 0).repeat(2, 1)  # fmt: skip
    return np.clip(cv2.GaussianBlur(img, (3, 3), 0) + small, 0, 255).astype(np.uint8)


card = lambda mm=3.0: [[i, x, y, mm, up] for i, (x, y, up) in enumerate(DOTS)]


def test():
    rng = np.random.default_rng(4)
    bad, worst, n = [], 0.0, 0
    i = refused = 0
    while i < 60:
        true = dict(x=rng.uniform(-1, 1), y=rng.uniform(-1, 1), high=HIGH + rng.uniform(-6, 6), px=CAL['px'] * rng.uniform(0.97, 1.03), turn=rng.uniform(-1, 1), ax=rng.uniform(-0.6, 0.6), ay=rng.uniform(-0.6, 0.6))  # fmt: skip
        pen = {k: tuple(rng.uniform(-0.03, 0.03, 2)) for k in range(len(DOTS))}
        dirt = [(rng.uniform(-22, -16), rng.uniform(-8, 8), rng.uniform(0.3, 0.9))]
        q = learn(
            draw(true, card(), rng=rng, light=rng.uniform(130, 220), noise=rng.uniform(1, 8), each=pen, dirt=dirt)
        )
        if isinstance(q, str):  # a person sets it better and makes the dots again
            refused += 1
            if short(true) < -0.1 or 'set the camera' not in q:
                bad.append(f'sound camera {i}: {q}')
            continue
        i += 1
        for up in (-3.0, 0.0, 8.4, 23.0):  # every height at which lists.py has holes
            wide, deep = (v / 2 * (1.0 - max(up, 0.0) / HIGH) - RIM for v in VIEW)
            see = [[1, -wide, -deep, 3.5, up], [2, 0.0, 0.0, 3.5, up], [3, wide, deep, 3.5, up]]
            at = rng.uniform(-0.5, 0.5, 2)
            img = draw(true, see, at, rng, light=rng.uniform(110, 215), noise=rng.uniform(1, 9))
            for k, p in find(img, q[0], see).items():
                n += 1
                if isinstance(p, str):
                    bad.append(f'sound picture {i} at {up:g}: hole {k}: {p}')
                else:
                    worst = max(worst, float(np.hypot(p[0] - at[0], p[1] - at[1])))
    if worst > 0.1:
        bad.append(f'a hole is found {worst:.3f} mm beside its place, 0.1 are counted')
    see = [[1, 0.0, -20.0, 3.5, 0.0], [2, 0.0, 0.0, 3.5, 0.0], [3, 0.0, 20.0, 3.5, 0.0]]
    F = [
        ('a hole that was not drilled', dict(gone=(2,)), 2),
        ('a chip over a hole', dict(full=(3,)), 3),
        ('a stain instead of a hole', dict(gone=(1,), dirt=((0.9, -20.8, 2.0),)), 1),
        ('a hole that lies half a millimetre beside the others', dict(each={2: (0.5, 0.0)}), 2),
        ('no light', dict(light=40), 1),
        ('another part, whose holes are wider', dict(dirt=((0, -20, 5.5), (0, 0, 5.5), (0, 20, 5.5))), 1),
    ]
    miss = [name for name, more, k in F if not isinstance(find(draw(CAL, see, rng=rng, **more), CAL, see)[k], str)]
    far = find(draw(CAL, see, (2.2, 0.0), rng), CAL, see)
    miss += [] if all(isinstance(q, str) for q in far.values()) else ['a part that lies 2.2 mm beside its place']
    turned = find(draw(CAL | dict(x=0.8), see, rng=rng), CAL, see)  # somebody has knocked against the camera
    miss += [] if all(isinstance(q, str) or abs(q[0]) > 0.7 for q in turned.values()) else ['a camera that was moved']
    up = [[k, x, y + 17.0, mm, 21.5] for k, x, y, mm, _ in see[:2]]  # the holes of a block, taken for those of a rail
    low = find(draw(CAL, up, rng=rng), CAL, [[*q[:4], 0.0] for q in up])
    miss += [] if any(isinstance(q, str) for q in low.values()) else ['a hole 21 mm higher than the list says']
    G = [
        ('a dot that the pen did not make', dict(gone=(2,))),
        ('a pen that wobbles', dict(each={1: (0.6, 0.0), 3: (-0.5, 0.3)})),
        ('no light at the card', dict(light=40)),
        ('a camera that was turned by 7 degrees', dict(cal=CAL | dict(turn=7.0))),
        ('a camera that hangs 6 degrees askew', dict(cal=CAL | dict(ax=6.0))),
        ('a camera that stands 3 mm beside its place', dict(cal=CAL | dict(x=3.0))),
        ('a card without its upper step', dict(see=[[*q[:4], 0.0] for q in card()])),
    ]
    miss += [name for name, more in G if not isinstance(learn(draw(**dict(cal=CAL, see=card(), rng=rng) | more)), str)]
    all_ = len(F) + len(G) + 3
    print(*bad[:5], *(f'not noticed: {m}' for m in miss), sep='\n')
    print(f'holes.py: 60 cameras have learned their place, {refused} more hung too far beside it and said so. Then {n - len(bad)} of {n} holes found, the worst {worst:.3f} mm beside its place. {all_ - len(miss)} of {all_} planted faults noticed')  # fmt: skip
    return bool(bad or miss)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else print(__doc__))
