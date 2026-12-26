"""Places of the optical parts of T1 for all four variants. Traces rays through the real lens shapes and writes optics.csv.

Frame: millimetres from the rear left corner of the board, seen from the side with the parts. x along the long side, y towards the
target, z up from the bottom of the board. All light runs in the plane z = BEAM_Z, two mirrors at 45 degrees fold it to the board.

    python optics.py          write optics.csv
    python optics.py --show   print the size of the picture as well
"""

import csv, pathlib, sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent

FRONT = 25.0  # front of the housing: distances are counted from here
BEAM_X, BEAM_Z = 13.0, 8.0
LED_Y, SLIT_Z = 5.5, 3.3
SLIT = (0.10, 1.2)  # wide, long
CHIP = (37.7, 9.7, -22.0, 2.5)  # x, y, turn, height of the light sensitive line: 0.5 mm above the board, S13131 data sheet
STOP1 = (0.9, 4.0)  # opening in front of the first lens: wide, high. Narrow, so that the line stays thin at both ends of the range
STOP2 = 4.5  # opening in front of the second lens
LENS = dict(radius=11.98, thick=2.40, dia=6.0, glass='N-BK7')  # Edmund 32-964, f = 12 mm
WAVE = 0.625
RANGE = {'T30': (25.0, 30.0, 35.0), 'T25': (20.0, 25.0, 30.0), 'T60': (35.0, 60.0, 85.0), 'T100': (65.0, 100.0, 135.0)}


def n_bk7(um):
    """Sellmeier formula with the constants of the Schott data sheet."""
    s = um * um
    b, c = (1.03961212, 0.231792344, 1.01046945), (0.00600069867, 0.0200179144, 103.560653)
    return (1 + sum(bi * s / (s - ci) for bi, ci in zip(b, c))) ** 0.5


def bend(d, n, eta):
    """Snell's law for unit vectors d, unit normal n against d, eta = index before by index after."""
    c = -(d * n).sum(-1, keepdims=True)
    return eta * d + (eta * c - np.sqrt(1 - eta**2 * (1 - c**2))) * n


def lens(p, d, centre, axis, glass):
    """Rays p, d through a lens with two equal round faces. axis is the direction in which the light goes."""
    for side in (-1, 1):
        ball = centre + axis * side * (LENS['thick'] / 2 - LENS['radius'])  # middle of the round face
        q = p - ball
        b = (q * d).sum(-1)
        root = np.sqrt(b * b - (q * q).sum(-1) + LENS['radius'] ** 2)
        p = p + d * (-b + side * root)[:, None]
        normal = (p - ball) / LENS['radius'] * -side
        d = bend(d, normal, 1 / glass if side < 0 else glass)
    return p, d


def turned(deg):
    a = np.radians(deg)
    return np.array([np.cos(a), np.sin(a), 0.0])


def grid(n=9):
    u = (np.arange(n) + 0.5) / n * 2 - 1
    x, y = np.meshgrid(u, u)
    return x.ravel(), y.ravel()


def slit_picture(lens_y, y):
    """Middle and spread in x of the light of one point of the slit on a target at y. Unfolded: the slit lies behind the lens."""
    path = lens_y - LED_Y + BEAM_Z - SLIT_Z
    centre, axis = np.array([0.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
    gx, gz = grid()
    aim = np.stack([gx * STOP1[0] / 2, np.full_like(gx, -LENS['thick'] / 2), gz * STOP1[1] / 2], 1)
    start = np.array([0.0, -path, 0.0])
    d = aim - start
    p, d = lens(aim, d / np.linalg.norm(d, axis=1)[:, None], centre, axis, n_bk7(WAVE))
    p = p + d * ((y - lens_y - p[:, 1]) / d[:, 1])[:, None]
    return p[:, 0].mean(), p[:, 0].std()


def line_picture(place, y):
    """Middle and spread along the chip of the light of one point of the beam at y."""
    x, ly, turn = place
    centre, axis = np.array([x, ly, 0.0]), turned(turn)
    side = np.array([-axis[1], axis[0], 0.0])
    gx, gz = grid()
    keep = gx**2 + gz**2 <= 1
    gx, gz = gx[keep] * STOP2 / 2, gz[keep] * STOP2 / 2
    aim = centre - axis * LENS['thick'] / 2 + side * gx[:, None] + np.array([0, 0, 1.0]) * gz[:, None]
    d = aim - np.array([BEAM_X, y, 0.0])
    p, d = lens(aim, d / np.linalg.norm(d, axis=1)[:, None], centre, axis, n_bk7(WAVE))
    along, normal = turned(CHIP[2]), turned(CHIP[2] + 90)
    chip = np.array([CHIP[0], CHIP[1], 0.0]) - normal * (BEAM_Z - CHIP[3])  # the picture of the chip in the mirror
    p = p + d * (((chip - p) @ normal) / (d @ normal))[:, None]
    s = (p - chip) @ along
    return s.mean(), s.std()


def lowest(f, x, step, n=400):
    """Nelder and Mead, the simple way."""
    pts = [np.array(x, float)] + [np.array(x, float) + np.eye(len(x))[i] * step[i] for i in range(len(x))]
    val = [f(p) for p in pts]
    for _ in range(n):
        o = np.argsort(val)
        pts, val = [pts[i] for i in o], [val[i] for i in o]
        mid = np.mean(pts[:-1], 0)
        a = mid + (mid - pts[-1])
        fa = f(a)
        if fa < val[0]:
            b = mid + 2 * (mid - pts[-1])
            fb = f(b)
            pts[-1], val[-1] = (b, fb) if fb < fa else (a, fa)
        elif fa < val[-2]:
            pts[-1], val[-1] = a, fa
        else:
            c = mid + 0.5 * (pts[-1] - mid)
            fc = f(c)
            if fc < val[-1]:
                pts[-1], val[-1] = c, fc
            else:
                pts = [pts[0]] + [pts[0] + 0.5 * (p - pts[0]) for p in pts[1:]]
                val = [val[0]] + [f(p) for p in pts[1:]]
    return pts[int(np.argmin(val))]


START = {'T30': (28.4, 20.7, -66.0), 'T25': (26.9, 22.2, -58.0), 'T60': (31.7, 18.6, -75.0), 'T100': (33.2, 17.9, -79.0)}


def design(name):
    near, mid, far = (FRONT + d for d in RANGE[name])
    path = mid - LED_Y + BEAM_Z - SLIT_Z
    first = LED_Y - (BEAM_Z - SLIT_Z) + (path - np.sqrt(max(path**2 - 4 * 12.1 * path, 0))) / 2
    ly = lowest(lambda p: slit_picture(p[0], mid)[1] + 10 * max(0, p[0] - 22.0), [min(first, 22.0)], [0.3])[0]

    def cost(p):
        got = [line_picture(p, y) for y in (near, mid, far)]
        spread = sum(s**2 for _, s in got)
        centre = (got[0][0] + got[2][0]) / 2
        return spread + 0.02 * centre**2 + 10 * max(0, p[1] - 22.0) ** 2

    return float(ly), lowest(cost, START[name], (0.5, 0.5, 3.0))


def main():
    rows = []
    for name in RANGE:
        ly, (x, y, turn) = design(name)
        near, mid, far = (FRONT + d for d in RANGE[name])
        for key, v, unit, what in [
            ('near', RANGE[name][0], 'mm', 'start of the range, from the front'),
            ('middle', RANGE[name][1], 'mm', 'middle of the range: value 0'),
            ('far', RANGE[name][2], 'mm', 'end of the range'),
            ('lens1.y', ly, 'mm', 'middle of the first lens, on the beam'),
            ('lens2.x', x, 'mm', 'middle of the second lens'),
            ('lens2.y', y, 'mm', 'the same'),
            ('lens2.turn', turn, 'deg', 'direction of its axis, the way the light goes, from x anticlockwise'),
        ]:
            rows.append((name, key, round(v, 3), unit, what))
        if '--show' in sys.argv:
            print(name, 'lens 1 at %.2f, lens 2 at %.2f %.2f turn %.1f' % (ly, x, y, turn))
            for t in (near, mid, far):
                m, s = line_picture((x, y, turn), t)
                w = slit_picture(ly, t)[1]
                print('   %5.1f mm: on the chip at %6.3f mm, spread %.3f; spread on the target %.3f' % (t - FRONT, m, s, w))
    for key, v, unit, what in [
        ('front', FRONT, 'mm', 'front of the housing'),
        ('beam.x', BEAM_X, 'mm', 'the beam'),
        ('beam.z', BEAM_Z, 'mm', 'the beam, above the bottom of the board'),
        ('led.y', LED_Y, 'mm', 'middle of the lamp and of the slit'),
        ('slit.z', SLIT_Z, 'mm', 'height of the slit'),
        ('slit.wide', SLIT[0], 'mm', 'slit in x'),
        ('slit.long', SLIT[1], 'mm', 'slit in y; it becomes the height of the line on the target'),
        ('stop1.wide', STOP1[0], 'mm', 'opening in front of the first lens'),
        ('stop1.high', STOP1[1], 'mm', 'the same'),
        ('stop2.dia', STOP2, 'mm', 'opening in front of the second lens'),
        ('chip.x', CHIP[0], 'mm', 'middle of the 1536 pixels'),
        ('chip.y', CHIP[1], 'mm', 'the same'),
        ('chip.turn', CHIP[2], 'deg', 'direction of the pixels from x anticlockwise'),
        ('chip.z', CHIP[3], 'mm', 'height of the pixels: board 2.0, 0.5 to the light sensitive layer (data sheet S13131)'),
        ('chip.pixel', 0.0055, 'mm', 'pitch of the pixels (data sheet)'),
        ('chip.high', 0.0635, 'mm', 'height of a pixel (data sheet)'),
        ('chip.n', 1536, '', 'pixels (data sheet)'),
        ('mirror.side', 9.0, 'mm', 'both mirrors, Edmund 31-004, 1 mm thick, their middle on the beam at 45 degrees'),
        ('lens.radius', LENS['radius'], 'mm', 'both faces, Edmund 32-964'),
        ('lens.thick', LENS['thick'], 'mm', 'the same'),
        ('lens.dia', LENS['dia'], 'mm', 'the same'),
        ('wave', WAVE * 1000, 'nm', 'XL-2835SURC-05, 620 to 630'),
    ]:
        rows.append(('all', key, v, unit, what))
    with open(HERE / 'optics.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(('variant', 'name', 'value', 'unit', 'what'))
        w.writerows(rows)


if __name__ == '__main__':
    main()
