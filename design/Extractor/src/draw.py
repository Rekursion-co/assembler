"""Cuts the extractor and the own spindle of the mill open in the drawing: docs/media/extractor.jpg and spindle.jpg.

Each point of the picture asks the bodies of data/shapes.csv which part is there.
"""

import colorsys
import csv
import pathlib

import cv2
import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[1]
MEDIA = HOME.parents[1] / 'docs/media'
FIXED = {
    'M60F': (0.80, 0.45, 0.20), 'M60S': (0.80, 0.45, 0.20), 'magnet': (0.75, 0.15, 0.15), 'PETG': (0.93, 0.70, 0.35),
    'filter cartridge': (0.80, 0.86, 0.70), 'EPDM': (0.2, 0.2, 0.2), 'disc springs': (0.35, 0.55, 0.35),
    'EN AW-6082': (0.80, 0.83, 0.88), 'S275': (0.55, 0.60, 0.68), 'C45': (0.62, 0.66, 0.74), 'spindle shaft': (0.45, 0.62, 0.80),
}  # fmt: skip


def inside(r, p):
    """Which points lie in a box or in a bar along an axis."""
    lo, hi = (np.array([float(r[k + e]) for k in 'xyz']) for e in '01')
    lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
    if r['shape'] == 'box':
        return np.all((p >= lo) & (p <= hi), axis=-1)
    k = int(np.argmax(hi - lo))
    a, b = (i for i in range(3) if i != k)
    d = np.hypot(p[..., a] - lo[a], p[..., b] - lo[b])
    return (p[..., k] >= lo[k]) & (p[..., k] <= hi[k]) & (d <= float(r['r'])) & (d >= float(r['inner'] or 0))


def section(out, home, names, across, at, side, up, labels, fine=3.0):
    """across: axis that the cut goes through, at: where. side, up: range of the picture in mm. labels: part, text, place."""
    with open(home / 'data/parts.csv', encoding='utf8') as f:
        parts = [r for r in csv.DictReader(f) if names(r['name'])]
    with open(home / 'data/shapes.csv', encoding='utf8') as f:
        shapes = list(csv.DictReader(f))
    long = 'xy'[across == 'x']
    u = np.arange(*side, 1 / fine) + 0.013
    v = np.arange(up[1], up[0], -1 / fine) + 0.017
    p = np.empty((len(v), len(u), 3))
    p[..., 'xyz'.index(across)] = at
    p[..., 'xyz'.index(long)] = u[None, :]
    p[..., 2] = v[:, None]
    picture, who = np.full((*p.shape[:2], 3), 0.98), np.zeros(p.shape[:2], int)
    for n, part in enumerate(parts, 1):
        own = [s for s in shapes if s['no'] == part['no']]
        hit = np.zeros(p.shape[:2], bool)
        for s in own:
            hit = hit | inside(s, p) if s['what'] == 'add' else hit
        for s in own:
            hit = hit & ~inside(s, p) if s['what'] == 'cut' else hit
        picture[hit] = FIXED.get(part['material'], colorsys.hls_to_rgb(n * 0.618 % 1, 0.65, 0.45))
        who[hit] = n
    edge = np.abs(np.diff(who, axis=0, prepend=0)) + np.abs(np.diff(who, axis=1, prepend=0)) > 0
    picture[edge] *= 0.35
    wide = 330
    whole = np.full((picture.shape[0], picture.shape[1] + 2 * wide, 3), 0.98)
    whole[:, wide:-wide] = picture
    whole = (whole[:, :, ::-1] * 255).astype(np.uint8).copy()
    for text, a, b, left, high in labels:
        x, y = int((a - side[0]) * fine) + wide, int((up[1] - b) * fine)
        ty = int((up[1] - high) * fine)
        (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 1)
        tx = wide - 16 - w if left else whole.shape[1] - wide + 16
        cv2.line(whole, (tx + w + 4 if left else tx - 4, ty), (x, y), (50, 50, 50), 1, cv2.LINE_AA)
        cv2.circle(whole, (x, y), 3, (30, 30, 30), -1, cv2.LINE_AA)
        cv2.putText(whole, text, (tx, ty + h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (30, 30, 30), 1, cv2.LINE_AA)
    cv2.imwrite(str(MEDIA / out), whole, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f'{out}, {(MEDIA / out).stat().st_size / 1000:.0f} kB, {whole.shape[1]} x {whole.shape[0]}')


def main():
    section('extractor.jpg', HOME, lambda n: True, 'y', 0.0, (-255, 270), (-10, 705), [
        ('air and chips in', -215, 402, True, 440), ('drum for chips', -189, 120, True, 120), ('filter', -84, 330, True, 330),
        ('inlet ring', -60, 531, True, 505), ('fan wheel', -70, 560, True, 565), ('motor plate, cooled by the air', -120, 602, True, 625),
        ('own motor M60F', 22, 650, False, 670), ('air out, pipe of 150 mm', 235, 558, False, 558), ('lid', 150, 514, False, 500),
        ('drive', 60, 616, False, 625),
    ], 2.0)  # fmt: skip
    x, y, z = 5606.0, 2392.0, 450.0
    section('spindle.jpg', HOME.parent / 'Mill', lambda n: any(k in n for k in ('Spindle', 'Water sleeve', 'Drawbar', 'Disc springs', 'Cylinder', 'Piston')) and 'clamp' not in n,
            'x', x, (y - 60, y + 46), (z - 6, z + 306), [
        ('nose with cone ISO 20', y - 16, z + 3, True, z + 3), ('three bearings, ceramic balls', y - 24, z + 27, True, z + 27), ('drawbar', y - 1, z + 50, True, z + 55),
        ('plug and water', y - 47, z + 112, True, z + 112), ('two rear bearings', y - 13, z + 150, True, z + 150),
        ('disc springs hold the tool', y - 11, z + 185, True, z + 185), ('two pistons let it go', y - 25, z + 238, True, z + 238),
        ('water sleeve', y + 32, z + 90, False, z + 75), ('own motor M60S', y + 22, z + 100, False, z + 100), ('magnets', y + 12, z + 110, False, z + 125),
        ('housing', y + 37.5, z + 180, False, z + 180), ('air pushes from above', y + 20, z + 247, False, z + 262),
    ], 4.0)  # fmt: skip


if __name__ == '__main__':
    main()
