"""Limits of the fits that are named in the drawings, in thousandths of a millimetre, after ISO 286-1 and 286-2 for sizes up to 180 mm.
limits(22, 'H6') -> (13, 0): the bore may measure 22.000 to 22.013 mm. general(22) gives the limit of a size without a fit after ISO 2768-m.
"""

import bisect

TOP = (3, 6, 10, 18, 30, 50, 80, 120, 180)  # each range goes up to and includes this size
IT = {
    5: (4, 5, 6, 8, 9, 11, 13, 15, 18),
    6: (6, 8, 9, 11, 13, 16, 19, 22, 25),
    7: (10, 12, 15, 18, 21, 25, 30, 35, 40),
    8: (14, 18, 22, 27, 33, 39, 46, 54, 63),
    9: (25, 30, 36, 43, 52, 62, 74, 87, 100),
    11: (60, 75, 90, 110, 130, 160, 190, 220, 250),
}
LOW = dict(  # shaft letters: distance of the upper limit below the size, or with + of the lower limit above it
    g=(-2, -4, -5, -6, -7, -9, -10, -12, -14),
    f=(-6, -10, -13, -16, -20, -25, -30, -36, -43),
    m=(2, 4, 6, 7, 8, 9, 11, 13, 15),
    n=(4, 8, 10, 12, 15, 17, 20, 23, 27),
    p=(6, 12, 15, 18, 22, 26, 32, 37, 43),
)
N7 = ((-4, -14), (-4, -16), (-4, -19), (-5, -23), (-7, -28), (-8, -33), (-9, -39), (-10, -45), (-12, -52))


def limits(d, code):
    """Upper and lower limit in thousandths of a millimetre."""
    i = bisect.bisect_left(TOP, d)
    if i >= len(TOP):
        raise ValueError(f'{d} mm is over the table')
    a, g = code[0], int(code[1:])
    if code == 'N7':
        return N7[i]
    t = IT[g][i]
    if a == 'H':
        return t, 0
    if a == 'h':
        return 0, -t
    if a in 'gf':
        return LOW[a][i], LOW[a][i] - t
    if a in 'mnp':
        return LOW[a][i] + t, LOW[a][i]
    if a in 'GF':
        return -LOW[a.lower()][i] + t, -LOW[a.lower()][i]
    raise ValueError('no table for ' + code)


def text(d, code):
    u, l = limits(d, code)
    s = lambda v: f'{v / 1000:+.3f}' if v else '0'
    return f'{s(u)}/{s(l)}'


def general(v):
    """ISO 2768-1, class m, in mm."""
    for top, t in ((0.5, 0.1), (6, 0.1), (30, 0.2), (120, 0.3), (400, 0.5), (1000, 0.8), (2000, 1.2), (4000, 2.0)):
        if v <= top:
            return t
    return 2.0
