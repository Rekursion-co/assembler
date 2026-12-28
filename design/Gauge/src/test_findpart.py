"""Tries findpart.py on drawn pictures. python design/Gauge/src/test_findpart.py [49 [--share 1/2]] | --test. 49: every 49th kind of real part

The camera that draws has its own numbers: tilted by one degree as in Control/test_aims.py, beside its place, zoom 2 % off, lens error of 12 % in the
corner. The finder learns them from a drawn plate of dots and from one part that the jaws have put down. The metal is uneven and has a glare from the
ring of light, the light falls off to the corners, the picture is blurred and noisy as in Control/test_vision.py. Real parts look different.
"""

import math
import pathlib
import random
import sys

sys.dont_write_bytecode = True
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from shapely import affinity  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import findpart as F  # noqa: E402
import plan  # noqa: E402
import posed  # noqa: E402
import shapes  # noqa: E402

TRUE = np.array(
    [1.02 * F.LENS / F.PIXEL, F.UP + 0.8, math.radians(1.0), math.radians(-0.7), math.radians(1.5), 0.6, -0.4, -0.18, 0]
)
MAT, METAL = 35, 150


def camera(at, P):
    """Points in space as pixels. Written on its own, with matrices, so that a mistake in project() shows."""
    f, h, a, b, c, x, y, k, _ = TRUE
    P = np.asarray(P, float)
    v = np.stack([P[:, 1] - at[1] - y, P[:, 0] - at[0] - x, h - at[2] - P[:, 2]])
    for M in ([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]], [[1, 0, a], [0, 1, 0], [-a, 0, 1]], [[1, 0, 0], [0, 1, b], [0, -b, 1]]):  # fmt: skip
        v = np.array(M) @ v
    u = v[:2] / v[2]
    return (F.W / 2, F.H / 2) + (f * u * (1 + k * (u**2).sum(0))).T


def fill(im, rings, at, grey):
    """The picture is drawn twice as fine. What fillPoly paints is half a point larger than the outline, draw() makes the outlines smaller by that."""
    q = [np.round((camera(at, r) * 2 + 0.5) * 16).astype(np.int32) for r in rings]
    cv2.fillPoly(im, q, int(grey), cv2.LINE_8, 4)


def draw(things, at, rng, dots=False, light=1.0, blur=1.0):
    """things: (body of posed.py, (x, y, turn), lean about x and y in radians, how high it lies) or a chip (outline, height)."""
    im = np.full((2 * F.H, 2 * F.W), MAT, np.uint8)
    half = TRUE[1] / TRUE[0] / 4
    if dots:
        im[:] = 170
        for i in range(-7, 8):
            for j in range(-20, 21):
                c = np.linspace(0, 2 * math.pi, 40)
                P = np.c_[1.5 * np.cos(c) + 10 * i, 1.5 * np.sin(c) + 10 * j]
                fill(im, [np.c_[F.place(P, (F.TRAY_IN + 1.4, F.LOOKS[0] - 1.1, 0.012)), 0 * c]], at, 30)
    for t in things:
        if len(t) == 2:
            fill(im, [np.c_[shapely.get_coordinates(t[0]), np.full(len(shapely.get_coordinates(t[0])), t[1])]], at, 130)
            continue
        body, where, lean, high = t
        x0 = max(body.w * abs(lean[1]), body.l * abs(lean[0])) / 2 + high

        def up(P, z):
            return np.c_[F.place(P, where), z + x0 + P[:, 0] * lean[1] + P[:, 1] * lean[0]]  # noqa: B023

        for a, b, A in body.slabs:
            for g in shapely.get_parts(shapely.segmentize(A.buffer(-half), 4.0)):  # the lens bends straight edges
                rings = [shapely.get_coordinates(r) for r in (g.exterior, *g.interiors)]
                for r in rings:
                    lo, hi = up(r, a), up(r, b)
                    for i in range(len(r) - 1):
                        d = r[i + 1] - r[i]
                        fill(
                            im,
                            [np.array([lo[i], lo[i + 1], hi[i + 1], hi[i]])],
                            at,
                            62 + 14 * abs(d[0]) / (math.hypot(*d) + 1e-9),
                        )
                fill(im, [up(r, b) for r in rings], at, METAL)
        c = np.linspace(0, 2 * math.pi, 60)
        for x, y, z, way, big, d in body.sinks:  # the slope of a countersink throws the light aside
            if way < 0 and z > body.t - 0.05:
                fill(im, [up(np.c_[x + q / 2 * np.cos(c), y + q / 2 * np.sin(c)], z) for q in (big, d)], at, 70)
        for x, y, a, b, d in body.holes:  # little light comes to the bottom of a deep hole
            if a > 0.05 and b > body.t - 0.05 and b - a > d / 2:
                fill(im, [up(np.c_[x + d / 2 * np.cos(c), y + d / 2 * np.sin(c)], b)], at, 50)
    face, im = (
        cv2.resize(q, (F.W, F.H), interpolation=cv2.INTER_AREA).astype(np.float32)
        for q in ((im > 100) * np.uint8(200), im)
    )
    yy, xx = np.mgrid[0 : F.H, 0 : F.W].astype(np.float32)
    rough = cv2.resize(
        rng.normal(0, 1, (F.H // 6, F.W // 40)).astype(np.float32), (F.W, F.H)
    )  # marks of the saw and the cutter
    r2 = ((xx - F.W / 2) ** 2 + (yy - F.H / 2) ** 2) / (F.W / 2) ** 2
    im += (
        face / 200 * (0.1 * METAL * rough + 70 * np.exp(-((np.sqrt(r2) - 0.12) ** 2) / 0.002))
    )  # and the ring of light in the metal
    im = cv2.GaussianBlur(im * light * (1.1 - 0.35 * r2) * (1 + 0.1 * xx / F.W), (0, 0), blur)
    return np.clip(im + rng.normal(0, 3, im.shape), 0, 255).astype(np.uint8)


def taught(rng):
    """The camera as it is learned on the machine. The jaws put the test part down with 0.02 mm."""
    cam = F.learn(
        [(draw([], a, rng, dots=True), a) for a in ((F.TRAY_IN, F.LOOKS[0], 0.0), (F.TRAY_IN, F.LOOKS[0], 60.0))]
    )
    n, at = 'N08_061', (F.TRAY_IN, F.LOOKS[0], 0.0)
    w, down = F.ways(n)[0], (F.TRAY_IN + 0.014, F.LOOKS[0] - 0.014, 0.0)
    for _ in range(3):
        s = F.Tray([(draw([(w.body, down, (0, 0), 0)], at, rng), at)], cam)
        fit = s.fit(w, (at[0], at[1], 0.0))
        cam[8] += s.grown
        cam[4] -= fit[0][2]
        cam[5:7] -= fit[0][:2] - at[:2]
    return cam


def anywhere(body, dice):
    """A place in the tray for a part, at any angle that leaves it inside. A part as wide as the tray lies in its middle."""
    for i in range(400):
        turn = dice.uniform(-180, 180) if i < 300 else dice.choice((0, 180)) + dice.uniform(-2, 2)
        at = F.TRAY_IN + dice.uniform(-30, 30), dice.uniform(2230, 2560), math.radians(turn)
        x0, y0, x1, y1 = F.put(shapely.box(-body.w / 2, -body.l / 2, body.w / 2, body.l / 2), at).bounds
        if x0 > F.TRAY_IN - 70 and x1 < F.TRAY_IN + 70 and y0 > F.Y0 + 4 and y1 < F.Y1 - 4:
            return at
    return F.TRAY_IN, max(F.Y0 + 4 + body.l / 2, 2300.0), math.radians(dice.choice((0, 180)))


def mirrored(p):
    flip = lambda A: affinity.scale(A, -1, 1, origin=(0, 0))  # noqa: E731
    return posed.Posed(
        p.size,
        [(a, b, flip(A)) for a, b, A in p.raw],
        [(-x, *q) for x, *q in p.holes],
        [],
        [(-x, *q) for x, *q in p.sinks],
        p.metal,
    )


def changed(p, holes=None, t=None):
    """Another part that looks nearly the same."""
    raw = p.raw if t is None else [(a, b if b < p.t - 0.05 else t, A) for a, b, A in p.raw]
    holes = p.holes if holes is None else holes
    holes = holes if t is None else [(x, y, a, t if b > p.t - 0.05 else b, d) for x, y, a, b, d in holes]
    return posed.Posed((p.w, p.l, t or p.t), raw, holes, p.cross, p.sinks, p.metal)


def off(r, at):
    return math.hypot(r['x'] - at[0], r['y'] - at[1]), abs((r['turn'] - math.degrees(at[2]) + 180) % 360 - 180)


def real(names, cam, seed):
    """Real parts anywhere in the tray. Gives how far off the answers are, and what was refused."""
    rng, dice, far, no = np.random.default_rng(seed), random.Random(seed), [], []
    for n in names:
        w = F.ways(n)[0]
        at = anywhere(w.body, dice)
        look = dict(light=dice.uniform(0.6, 1.4), blur=dice.uniform(0.7, 1.5))
        for r in F.search(lambda a: draw([(w.body, at, (0, 0), 0)], a, rng, **look), [n], cam):  # noqa: B023
            if r['ok']:
                d, a = off(r, at)
                v = next(v for v in F.ways(n) if v.face == r['face'])
                if a > 45 and F.same(w, np.array(at), v, np.array([r['x'], r['y'], math.radians(r['turn'])])):
                    a = abs((a + 45) % 90 - 45)  # a body that looks the same after a quarter or a half turn
                far.append((d, a, n, r['rest'], r['lift']))
            else:
                no.append((n, r['why']))
            print(
                n,
                'x'.join(f'{v:g}' for v in w.body.size),
                f'{d:.3f} mm {a:.3f} degrees' if r['ok'] else r['why'],
                flush=True,
            )
    return far, no


def cases(cam):
    """What must be refused, each with a word that the reason has to hold, and what must be found all the same."""
    rng = np.random.default_rng(5)
    head, plate, long, small = 'feeds_N07_press_b_head', 'N08_061', 'N07_040', 'H-Form-press_010'
    H, B, L, S = (F.ways(n)[0].body for n in (head, plate, long, small))
    mid, flat = (F.TRAY_IN + 6, 2330.0, 0.5), (0, 0)
    chip = lambda x, y, z=0.4: (
        F.put(shapely.Polygon([(-3, -1), (2, -1.4), (3.4, 0.6), (-1, 1.8)]), (x, y, 0.3)),
        z,
    )  # noqa: E731
    beside = F.place((H.w / 2 + 13, 0), mid)
    row = F.place((B.w, 0), mid)
    H2 = [q if i != 5 else (q[0] + 2, *q[1:]) for i, q in enumerate(H.holes)]
    small_hole = [q if i != 5 else (*q[:4], q[4] - 2) for i, q in enumerate(H.holes)]
    todo = [
        ('it lies as it should', [(H, mid, flat, 0)], [head], {}, ''),
        ('a chip far from it on the mat', [(H, mid, flat, 0), chip(F.TRAY_IN - 50, 2230)], [head], {}, ''),
        ('two different parts, each in its place', [(H, mid, flat, 0), (S, (F.TRAY_IN - 20, 2480, 2.0), flat, 0)], [head, small], {}, ''),
        ('it lies turned over', [(H.turned(), mid, flat, 0)], [head], {}, 'wrong face'),
        ('the mirrored part', [(mirrored(S), mid, flat, 0)], [small], {}, ' '),
        ('the same part with one hole left out', [(changed(H, holes=H.holes[:5] + H.holes[6:]), mid, flat, 0)], [head], {}, 'missing'),
        ('one hole 2 mm beside its place', [(changed(H, holes=H2), mid, flat, 0)], [head], {}, ' '),
        ('one hole 2 mm too small', [(changed(H, holes=small_hole), mid, flat, 0)], [head], {}, 'missing'),
        ('one hole more', [(changed(H, holes=[*H.holes, (5.0, 40.0, 0.0, H.t, 5.0)]), mid, flat, 0)], [head], {}, 'dark spots'),
        ('the same outline, 2 mm thicker', [(changed(B, t=B.t + 2), mid, flat, 0)], [plate], {}, ' '),
        ('a part that nobody asked for', [(S, mid, flat, 0)], [head], {}, 'fits'),
        ('two parts that touch', [(B, mid, flat, 0), (B, (*row, mid[2]), flat, 0)], [plate], {}, ' '),
        ('two parts that touch at a corner', [(B, mid, flat, 0), (B, (*F.place((B.w - 1, B.l - 1), mid), mid[2]), flat, 0)], [plate], {}, ' '),
        ('a chip of 1.5 mm under one end', [(B, mid, (1.5 / B.l, 0), 0)], [plate], {}, ' '),
        ('a chip of 1.5 mm under one side', [(B, mid, (0, 1.5 / B.w), 0)], [plate], {}, ' '),
        ('a chip on the mat where a jaw comes down', [(H, mid, flat, 0), chip(*beside)], [head], {}, 'jaws'),
        ('a chip that lies on the edge of the part', [(B, mid, flat, 0), chip(*F.place((B.w / 2, 10), mid), B.t + 0.3)], [plate], {}, ' '),
        ('hardly any light', [(H, mid, flat, 0)], [head], dict(light=0.15), ' '),
        ('far out of focus', [(H, mid, flat, 0)], [head], dict(blur=14.0), ' '),
        ('an empty tray', [], [head], {}, 'no part'),
    ]  # fmt: skip
    ok = 0
    for what, things, names, how, word in todo:
        got = F.search(lambda a: draw(things, a, rng, **how), names, cam)  # noqa: B023
        if word:
            good = bool(got) and not any(r['ok'] for r in got) and any(word in r['why'] for r in got)
        else:
            parts = [t for t in things if len(t) == 4]
            good = len(got) == len(parts) and all(r['ok'] and min(off(r, t[1]) for t in parts)[0] < 0.2 for r in got)
        ok += good
        print(
            '  ' + ('yes' if good else 'NO ') + f' {what}: ' + '; '.join(r['why'] or 'found' for r in got), flush=True
        )
    one = F.find(
        [(draw([(L, (F.TRAY_IN, 2400, 0.0), flat, 0)], at, rng), at) for at in [(F.TRAY_IN, 2200.0, 0.0)]], [long], cam
    )
    good = not any(r['ok'] for r in one)
    print(
        '  '
        + ('yes' if good else 'NO ')
        + ' a long part of which one picture shows only an end: '
        + '; '.join(r['why'] for r in one)
    )
    print(
        f'cases answered as they should be: {ok + good} of {len(todo) + 1}, {sum(bool(q[4]) for q in todo) + 1} of them planted faults'
    )
    return ok + good < len(todo) + 1


def main():
    cam = taught(np.random.default_rng(4))
    print(
        'zoom, height, tilt, tilt, turn, x, y, lens, growth as learned, less the true ones:',
        *(f'{v:.4f}' for v in cam - TRUE),
    )
    if '--test' in sys.argv:
        return cases(cam)
    every = int(sys.argv[1]) if len(sys.argv) > 1 else 97
    share, of = map(int, sys.argv[sys.argv.index('--share') + 1].split('/')) if '--share' in sys.argv else (1, 1)
    takes = {r['part'] for r in shapes.rd('Gauge/data/jobs.csv') if r['takes'] != 'no'}
    names = [v[0] for v in plan.equal_parts().values() if v[0] in takes][5::every][share - 1 :: of]
    far, no = real(names, cam, 7)
    wrong = [q for q in far if q[0] > 1 or q[1] > 1]
    print(f'{len(names)} real parts: {len(far)} found, {len(no)} refused, {len(wrong)} answered wrongly {wrong}')
    if not names:
        raise SystemExit('no part in this share')
    if far:
        print(
            f'farthest off: {max(q[0] for q in far if q not in wrong):.3f} mm, {max(q[1] for q in far if q not in wrong):.3f} degrees'
        )
    return bool(wrong)


if __name__ == '__main__':
    sys.exit(main())
