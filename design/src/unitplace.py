"""Finds a place for the motor of every rotary unit: straight behind the housing, or beside it on a closed S3M belt, clear of everything that
stands or passes there in any recorded pose. Writes Units/places.json. Used by units.py."""

import sys, json, math, pathlib, itertools, concurrent.futures as cf

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Units'
# Drives to choose from. Flange, length over motor, encoder and gearhead, reduction of the belt. Lengths from the shop pages: 17HS19-2004-ME1K 51.5 mm, EG17-G5 and G10 55 mm, EG17-G20 67 mm, EG23-G5 73.5 mm, EG23-G20 89.5 mm.
KIND = {
    'S': (42.3, 52.0, 1),
    'S2': (42.3, 52.0, 2),
    'S3': (42.3, 52.0, 3),
    'G5': (42.3, 107.0, 1),
    'G5S2': (42.3, 107.0, 2),
    'G20': (42.3, 119.0, 1),
    'P5': (57.0, 150.0, 1),
    'P20': (57.0, 166.0, 1),
    'V': (60.0, 118.0, 1),
    'V3': (60.0, 160.0, 3),
    'V5': (60.0, 213.0, 1),
}
# axis, item: turning axis, centre of the two other coordinates, side of the output, drives in order of preference
R_ = [
    ('A-Regrip-cradle/R7', 'Quarter stop rotary drive', 2, (1000.0, 2148.5), -1, 'S3'),
    ('A-Service-holder/R7', 'nutrunner-1', 2, (985.0, 2112.5), -1, 'G5'),
    ('A-Service-holder/R7', 'nutrunner1', 2, (1015.0, 2112.5), -1, 'G5'),
    ('C-Dry-pattern-bench/R4', 'servo reducer', 0, (2270.0, 560.0), -1, 'S3'),
    ('E-Drive/R2', 'M017 servo', 2, (1000.0, 2115.0), 1, 'S3'),
    ('E-Metrology/R3', 'hollow servo', 2, (1000.0, 2193.0), -1, 'S3 S2'),
    ('E-Rotary/R3', 'encoder servo', 2, (1000.0, 2173.0), -1, 'S3 S2'),
    ('E-Winder/R7', 'Servo bearing pair', 2, (870.0, 2175.0), 1, 'S3'),
    ('E-Winder/R9', 'Capstan drive', 2, (985.0, 2195.0), 1, 'S'),
    ('E-Winder/F11', 'Payoff brake', 2, (1175.0, 2205.0), 1, 'G5 S3'),
    ('H-Assembly-jig/R7', 'feed spindle-25', 2, (975.0, 2155.0), -1, 'S2'),
    ('H-Assembly-jig/R7', 'feed spindle25', 2, (1025.0, 2155.0), -1, 'S2'),
    ('H-Form-press/R4', 'Brake servo', 1, (1055.0, 579.0), -1, 'P20'),
    ('H-Mill-drill/R5', 'Spring draw spindle', 2, (1000.0, 2240.0), -1, 'V'),
    ('H-Stock-saw/R6', 'Head', 0, (2120.0, 725.0), 1, 'V5'),
    ('H-Turning/R5', 'Servo spindle', 2, (1000.0, 2240.0), -1, 'V3'),
    ('N06/R4', 'Braked rotary-1', 0, (2077.5, 710.0), 1, 'S3 G5'),
    ('N06/R4', 'Braked rotary1', 0, (2077.5, 710.0), -1, 'S3 G5'),
    ('N11/R4', 'torque spindle', 2, (1070.0, 2217.5), -1, 'G5'),
    ('N19/R5', 'cam brake servo', 0, (2290.5, 778.0), -1, 'G20'),
    ('N19/R6', 'outer brake servo', 0, (2194.5, 782.0), -1, 'G20'),
    ('N19/R7', 'inner brake servo', 0, (2386.5, 782.0), -1, 'G20'),
]
BELTS = sorted({*range(120, 700, 3)})
PUL = 14.0
PLATE = 8.0  # width of a flanged pulley, thickness of the motor plate


def across(T, n, z=20):
    """Centre distance of a closed S3M belt of length T round pulleys of z and n z teeth."""
    a, b = T - 1.5 * z * (1 + n), (3 * z * (n - 1)) ** 2 / (2 * math.pi**2)
    return (a + math.sqrt(max(a * a - 4 * b, 0))) / 4


def clear(B, O, pad=0.4):
    return not (np.all((B[:, None, 0] < O[None, :, 1] - pad) & (B[:, None, 1] > O[None, :, 0] + pad), 2)).any()


def hits(B, O, N, pad=0.4):
    return sorted(
        {
            N[j]
            for j in np.where(np.all((B[:, None, 0] < O[None, :, 1] - pad) & (B[:, None, 1] > O[None, :, 0] + pad), 2))[
                1
            ]
        }
    )


def bx(k, o, a0, a1, c, hu, hv):
    lo, hi = np.zeros(3), np.zeros(3)
    lo[k], hi[k] = min(a0, a1), max(a0, a1)
    lo[o[0]], hi[o[0]] = c[0] - hu, c[0] + hu
    lo[o[1]], hi[o[1]] = c[1] - hv, c[1] + hv
    return np.array([lo, hi])


def shapes_motor(k, o, c, b0, s, d, th, f, L):
    p1 = b0 + s * (PUL + PLATE)
    return bx(k, o, p1, p1 + s * L, (c[0] + d * math.cos(th), c[1] + d * math.sin(th)), f / 2, f / 2)


def shapes(k, o, c, b0, s, d, th, f, L, n=1):
    """Boxes of a belt drive: belt plane from b0 on, motor on side s of it, centre distance d in direction th."""
    u = np.array([math.cos(th), math.sin(th)])
    m = np.array(c) + d * u
    b1 = b0 + s * PUL
    p1 = b1 + s * PLATE
    B = [bx(k, o, p1, p1 + s * L, m, f / 2, f / 2), bx(k, o, b1, p1, m, f / 2, f / 2)]
    big = 9.55 * n + 2.5
    B.append(bx(k, o, b0, b1, c, big, big))
    for t in np.arange(0, d + 0.1, 6.0):
        q = np.array(c) + min(t, d) * u
        w = max(12, big - 2 - (big - 12) * t / d)
        B.append(bx(k, o, b0, b1, q, w, w))
        B.append(bx(k, o, b1, p1, q, 12, 12))
    return np.array(B)


def thin(S, lo, hi):
    """Only what stands near, each box once, and none that lies inside a larger one."""
    S = [
        s
        for s in {
            (*np.round(a, 1), *np.round(b, 1)): (a, b, n, h) for a, b, n, h in S if np.all(a < hi) and np.all(b > lo)
        }.values()
    ]
    A = np.array([s[0] for s in S])
    B = np.array([s[1] for s in S])
    r = np.argsort(-np.prod(B - A, 1))
    A, B, S = A[r], B[r], [S[i] for i in r]
    keep = []
    for i in range(len(S)):
        if not keep or not (np.all(A[keep] <= A[i] + 0.01, 1) & np.all(B[keep] >= B[i] - 0.01, 1)).any():
            keep.append(i)
    return [S[i] for i in keep]


def one(a):
    ax, it, k, c, out, kinds = a
    import unitspace as U

    m = ax.split('/')[0]
    lo, hi, g = U.item(m, it)
    o = [i for i in range(3) if i != k]
    skip = {it}
    S = thin(U.space(m, g, skip), lo - 330, hi + 330)
    O = np.array([(p, q) for p, q, *_ in S])
    N = [f'{n}[{h}]' for *_, n, h in S]
    res = []
    face = (lo if out < 0 else hi)[k]
    back = (hi if out < 0 else lo)[k]
    F = np.array([(1, 1)])
    why = []
    for nk, kd in enumerate(kinds.split()):
        f, L, n = KIND[kd]
        best = None
        if n == 1:
            for gap in (
                0,
                5,
                10,
                15,
                20,
                25,
                30,
                40,
            ):  # straight behind: a flange of 8 mm at the output face, the motor behind it, or further back on a longer shaft
                B = np.array([bx(k, o, face - out * (8 + gap), face - out * (8 + gap + L), c, f / 2, f / 2)])
                if clear(B, O):
                    res.append((gap * 0.5, 'straight', dict(kind=kd, gap=gap)))
                    break
            else:
                why = hits(np.array([bx(k, o, face - out * 8, face - out * (8 + L), c, f / 2, f / 2)]), O, N)
        for b in np.arange(min(face, back) - 40, max(face, back) + 60.1, 3):
            for s in (-1, 1):
                b0 = float(b)
                far = max(0, (b0 - max(lo[k], hi[k])), min(lo[k], hi[k]) - b0 - PUL)
                for T in BELTS:
                    if T < 1.5 * 20 * (1 + n) + 2 * 9.55 * (n + 1):
                        continue
                    d = across(T, n)
                    if d < f / 2 + 6 + 4 * n or d > 200:
                        continue
                    sc = d + far * 2 + 20
                    if best and sc >= best[0]:
                        break
                    A = np.arange(0, 360, 10)
                    m0 = np.array([shapes_motor(k, o, c, b0, s, d, math.radians(th), f, L) for th in A])
                    free = ~np.all(
                        (m0[:, None, 0] < O[None, :, 1] - 0.4) & (m0[:, None, 1] > O[None, :, 0] + 0.4), 2
                    ).any(1)
                    for th in A[free]:
                        if clear(shapes(k, o, c, b0, s, d, math.radians(th), f, L, n), O):
                            best = (sc, 'belt', dict(kind=kd, b0=b0, s=s, belt=T, d=round(d, 2), th=int(th)))
                            break
        if best:
            res.append(best)
        if res:
            break
    return ax, it, g, [round(float(v), 2) for v in (*lo, *hi)], sorted(res, key=lambda r: r[0]), why


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    only = sys.argv[1:]
    L = [r for r in R_ if not only or any(w in r[0] for w in only)]
    with cf.ProcessPoolExecutor(12) as ex:
        R = list(ex.map(one, L))
    for (ax, it, g, bb, res, why), r in zip(R, L):
        print(
            ax,
            it,
            r[5],
            '|',
            '; '.join(f'{k} {s:.0f} {d}' for s, k, d in res) or 'NO PLACE',
            '| straight blocked by: ' + ', '.join(why) if why else '',
        )
