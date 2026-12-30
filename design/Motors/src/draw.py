"""Draws the motor cell from data/shapes.csv, without its roof and front walls: docs/media/motor-cell.jpg."""

import collections
import colorsys
import csv
import pathlib

import cv2
import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[1]
WIDE, HIGH, FINE = 1800, 1050, 2
HIDE = ('wall', 'roof', 'door frame', 'cover', 'light hood')
STATIONS = {
    'rotor': 'laser and stacks', 'press': 'press', 'coat': 'powder', 'oven': 'oven', 'grind': 'grind', 'wind': 'wind',
    'join': 'join', 'test': 'test',
}  # fmt: skip


def rows(name, home=HOME):
    with open(home / 'data' / name, encoding='utf8') as f:
        return list(csv.DictReader(f))


def solid(r):
    """Corners and triangles of a box or a round bar."""
    a, b = (np.array([float(r[k + e]) for k in 'xyz']) for e in '01')
    if r['shape'] == 'box':
        p = np.array([[(a, b)[i >> k & 1][k] for k in range(3)] for i in range(8)])
        sides = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
        return p, [t for q in sides for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
    n, way = 28, (b - a) / max(np.linalg.norm(b - a), 1e-9)
    side = np.cross(way, [1, 0, 0] if abs(way[0]) < 0.9 else [0, 1, 0])
    side /= np.linalg.norm(side)
    up, turn = np.cross(way, side), np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = float(r['r']) * (np.outer(np.cos(turn), side) + np.outer(np.sin(turn), up))
    p = np.concatenate([a + ring, b + ring, [a], [b]])
    out = []
    for i in range(n):
        j = (i + 1) % n
        out += [(i, j, n + i), (j, n + j, n + i), (i, j, 2 * n), (n + i, n + j, 2 * n + 1)]
    return p, out


def left_out(names, hide, home):
    """Parts that are not drawn: those that `hide` names, and what hangs on nothing else, or its screws would float in the air."""
    gone = {n for n in names if any(h in n.lower() for h in hide)}
    beside = collections.defaultdict(set)
    for file, two in (('held', lambda r: (r['part'], r['by'])), ('screws', lambda r: r['parts'].split(' + '))):
        f = home / f'data/{file}.csv'
        for r in csv.DictReader(open(f, encoding='utf-8', newline='')) if f.exists() else ():
            L = [n for n in two(r) if n in names]
            for n in L:
                beside[n] |= set(L) - {n}
    more = True
    while more:
        more = {n for n in names if n not in gone and beside[n] and beside[n] <= gone}
        gone |= more
    return gone


def draw(out, hide, texts, home=HOME, seen=(-22, 32), more=(), halo=False):
    """texts: (point, text). seen: turn and tilt of the view in degrees. more: (shape, colour) besides the parts."""
    parts = {p['no']: p for p in rows('parts.csv', home)}
    gone = left_out({p['name'] for p in parts.values()}, hide, home)
    groups = sorted({p['group'] for p in parts.values()} - {'base'})
    tint = {g: colorsys.hls_to_rgb(i * 0.618 % 1, 0.58, 0.5) for i, g in enumerate(groups)}
    turn, tilt = np.radians(seen)
    right = np.array([-np.cos(turn), np.sin(turn), 0])
    into = np.array([-np.sin(turn) * np.cos(tilt), -np.cos(turn) * np.cos(tilt), -np.sin(tilt)])
    up = np.cross(right, into)
    up *= np.sign(up[2])
    shown = []
    for r in rows('shapes.csv', home):
        p = parts[r['no']]
        if r['what'] == 'cut' or p['name'] in gone:
            continue
        base = {'buy': (0.45, 0.47, 0.52), 'print': (0.93, 0.6, 0.25)}.get(p['make'], (0.8, 0.82, 0.85))
        shown.append((*solid(r), tint.get(p['group'], base)))
    shown += [(*solid(r), colour) for r, colour in more]
    flat = np.concatenate([s[0] for s in shown])
    u, v = flat @ right, flat @ up
    scale = min(WIDE / (np.ptp(u) + 60), HIGH / (np.ptp(v) + 130)) * FINE
    mid = ((u.min() + u.max()) / 2, (v.min() + v.max()) / 2 + 30)
    place = lambda p: (  # noqa: E731
        (p @ right - mid[0]) * scale + WIDE * FINE / 2,
        HIGH * FINE / 2 - (p @ up - mid[1]) * scale,
    )
    picture = np.full((HIGH * FINE, WIDE * FINE, 3), 0.97)
    depth = np.full(picture.shape[:2], np.inf)
    light = np.array([0.35, 0.55, 0.76])
    for p, faces, colour in shown:
        x, y = place(p)
        z = p @ into
        for f in faces:
            f = list(f)
            n = np.cross(p[f[1]] - p[f[0]], p[f[2]] - p[f[0]])
            size = np.linalg.norm(n)
            area = (x[f[1]] - x[f[0]]) * (y[f[2]] - y[f[0]]) - (x[f[2]] - x[f[0]]) * (y[f[1]] - y[f[0]])
            if size < 1e-9 or abs(area) < 1e-6:
                continue
            n = n / size * -np.sign(n @ into)
            x0, x1 = max(int(x[f].min()), 0), min(int(x[f].max()) + 2, WIDE * FINE)
            y0, y1 = max(int(y[f].min()), 0), min(int(y[f].max()) + 2, HIGH * FINE)
            if x0 >= x1 or y0 >= y1:
                continue
            # only the pixels at and round the triangle: the same picture, much sooner
            if (x1 - x0) * (y1 - y0) > 20000:
                mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
                corners = np.round(np.stack([x[f] - x0, y[f] - y0], 1)).astype(np.int32)
                cv2.fillConvexPoly(mask, corners, 1)
                cv2.polylines(mask, [corners], True, 1, 5)
                gy, gx = np.nonzero(mask)
                spot = (gy + y0, gx + x0)
                gy, gx = gy + y0 + 0.5, gx + x0 + 0.5
            else:
                spot = None
                gy, gx = np.mgrid[y0:y1, x0:x1] + 0.5
            a = ((x[f[1]] - gx) * (y[f[2]] - gy) - (x[f[2]] - gx) * (y[f[1]] - gy)) / area
            b = ((x[f[2]] - gx) * (y[f[0]] - gy) - (x[f[0]] - gx) * (y[f[2]] - gy)) / area
            far = a * z[f[0]] + b * z[f[1]] + (1 - a - b) * z[f[2]]
            if spot:
                hit = (a >= 0) & (b >= 0) & (a + b <= 1) & (far < depth[spot])
                spot = (spot[0][hit], spot[1][hit])
                depth[spot] = far[hit]
                picture[spot] = np.array(colour) * (0.45 + 0.55 * max(n @ light, 0))
                continue
            near = depth[y0:y1, x0:x1]
            hit = (a >= 0) & (b >= 0) & (a + b <= 1) & (far < near)
            near[hit] = far[hit]
            picture[y0:y1, x0:x1][hit] = np.array(colour) * (0.45 + 0.55 * max(n @ light, 0))
    # dark lines where the depth jumps
    known = np.where(np.isinf(depth), depth[~np.isinf(depth)].max() + 200, depth)
    edge = np.maximum(abs(np.diff(known, axis=0, prepend=known[:1])), abs(np.diff(known, axis=1, prepend=known[:, :1])))
    picture[edge > 6] *= 0.45
    picture = cv2.resize((picture[:, :, ::-1] * 255).astype(np.uint8), (WIDE, HIGH), interpolation=cv2.INTER_AREA)
    for at, text in texts:
        x, y = (float(q) / FINE for q in place(np.array(at, float)))
        (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 1)
        cv2.line(picture, (int(x), int(y)), (int(x), int(y) - 22), (60, 60, 60), 1, cv2.LINE_AA)
        if halo:
            cv2.rectangle(
                picture,
                (int(x - w / 2) - 5, int(y) - 30 - h - 5),
                (int(x + w / 2) + 5, int(y) - 23),
                (248, 248, 248),
                -1,
            )
        cv2.putText(
            picture, text, (int(x - w / 2), int(y) - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (30, 30, 30), 1, cv2.LINE_AA
        )
    cv2.imwrite(str(out), picture, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f'{out.name}, {out.stat().st_size / 1000:.0f} kB')


def main():
    from cell import AT, Y

    # seen from the aisle, from above and from the left
    draw(
        HOME.parents[1] / 'docs/media/motor-cell.jpg',
        HIDE,
        [((AT[n], Y, 1420.0), text) for n, text in STATIONS.items()],
    )


if __name__ == '__main__':
    main()
