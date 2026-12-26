"""Shop drawings and pictures of a module from its src/look.json, which build.py --write leaves behind. Used by <module>/src/draw.py."""

import json
import textwrap

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

matplotlib.rcParams.update({'pdf.fonttype': 42, 'font.size': 8})
WAYS = ('from above, x right, y up', 'from the south, x right, z up', 'from the east, y right, z up')
SCALES = (5, 2, 1, 0.5, 0.2, 0.1)


def sheet(pdf, module, no, name, d):
    f = plt.figure(figsize=(11.69, 8.27))
    sizes = [np.ptp(np.array([p for l in v for p in l]), axis=0) for v in d['views']]
    wide, high = sizes[0][0] + sizes[2][0], sizes[0][1] + sizes[1][1]
    scale = next((s for s in SCALES if max(wide * s, 45 + sizes[2][0] * s) < 145 and high * s < 140), SCALES[-1])
    mm = scale / 25.4
    left, low = 0.7, 0.9
    spots = [(left, low + sizes[1][1] * mm + 0.75), (left, low), (left + max(sizes[0][0] * mm + 0.6, 2.3), low)]
    for v, (x, y), size, what in zip(d['views'], spots, sizes, WAYS):
        pts = np.array([p for l in v for p in l])
        a, b = pts.min(axis=0), pts.max(axis=0)
        ax = f.add_axes([x / 11.69, y / 8.27, max(size[0] * mm, 0.05) / 11.69, max(size[1] * mm, 0.05) / 8.27])
        for l in v:
            ax.plot(*zip(*l), color='k', lw=0.6, clip_on=False)
        ax.set_xlim(a[0], max(b[0], a[0] + 0.01)), ax.set_ylim(a[1], max(b[1], a[1] + 0.01)), ax.axis('off')
        f.text(x / 11.69, (y - 0.3) / 8.27, f'{what}: {size[0]:g} x {size[1]:g}', color='#1f4e79', fontsize=6.5)
    x = 7.35 / 11.69
    f.text(x, 0.94, f'{module}-{no:02d}  {name.replace("_", " ")}', fontsize=13, weight='bold')
    text = [f'{d["count"]} piece{"s" if d["count"] > 1 else ""}. {d["stuff"]}. {d["kg"]:g} kg each', f'Scale {scale:g}:1 on A4. Millimetres, general tolerance ISO 2768-m, printed parts +-0.2']
    text += textwrap.wrap(d['note'], 78) + ['']
    y = 0.915
    for line in text:
        f.text(x, y, line, fontsize=6.6, va='top')
        y -= 0.017
    H = d['holes']
    if H:
        f.text(x, y, 'Holes, from the lower south-west corner of the part. "way" is the way of the drill', fontsize=6.6, va='top', color='#1f4e79')
        y -= 0.02
        each = min(0.0145, (y - 0.05) / (len(H) + 1))
        f.text(x, y, f'{"way":<4}{"x":>8}{"y":>8}{"z":>8}{"dia":>6}{"deep":>7}  what', fontsize=min(5.8, each * 400), family='monospace', va='top', weight='bold')
        for h in H:
            y -= each
            f.text(x, y, f'{h[0]:<4}{h[1]:8.2f}{h[2]:8.2f}{h[3]:8.2f}{h[4]:6.2f}{h[5]:7.2f}  {h[6]}', fontsize=min(5.8, each * 400), family='monospace', va='top')
            last = y
        y = last - 0.025
    for what, c in zip(WAYS, d['corners']):
        if c and len(c) <= 40:
            f.text(x, y, f'Corners seen {what}, from the lower left corner of the view', fontsize=6.6, va='top', color='#1f4e79')
            y -= 0.018
            for i in range(0, len(c), 5):
                f.text(x, y, '  '.join(f'{f"{a:g}, {b:g}":<13}' for a, b in c[i : i + 5]), fontsize=5.4, family='monospace', va='top')
                y -= 0.0125
            y -= 0.008
    f.text(0.7 / 11.69, 0.022, 'CERN-OHL-S-2.0. Not built or tested yet. The STEP file of the same name holds the exact shape. Break all edges 0.3 mm.', fontsize=6, color='#666')
    pdf.savefig(f), plt.close(f)


def colour(name, stuff, group):
    if name.endswith('_chain'):
        return '#c9ced4'
    if stuff == 'work':
        return '#7a8494'
    if 'motor' in name or name == 'theta_motor':
        return '#2b2f36'
    if name.endswith('_unit'):
        return '#5f6b7a'
    if stuff == 'made here':
        return '#1e7a46'
    if stuff == 'bought':
        return '#d5a63a' if name in ('probes', 'nozzle', 'nozzle_holder') else '#3f4650'
    if 'PETG' in stuff:
        return '#e07a2f'
    if 'PEEK' in stuff:
        return '#b59a66'
    if 'stainless' in stuff:
        return '#dfe4e8'
    return {'fixed': '#bcc4cc', 'y': '#8fb4d9', 'x': '#79c2a5', 'z': '#8fb4d9'}[group]


def picture(solids, path, turn, dpm, wide=2):
    """Draws triangles with a depth buffer. turn: degrees round z and up. dpm: points for each millimetre, wide of them become one."""
    a, b = np.radians(turn)
    right = np.array([np.cos(a), np.sin(a), 0])
    into = np.array([-np.sin(a) * np.cos(b), np.cos(a) * np.cos(b), -np.sin(b)])
    up = np.cross(right, into)
    light = np.array([-0.35, -0.55, 0.76]) @ np.array([right, into, up]).T * 0 + (0.55 * up - 0.75 * into - 0.35 * right)
    light /= np.linalg.norm(light)
    tris = [(np.array(p, float)[np.array(q)], c, al) for p, q, c, al in solids]
    every = np.concatenate([t.reshape(-1, 3) for t, _, _ in tris])
    lo, hi = (every @ right).min(), (every @ up).max()
    w, h = int((np.ptp(every @ right) + 10) * dpm), int((np.ptp(every @ up) + 10) * dpm)
    img, deep = np.ones((h, w, 3)), np.full((h, w), 1e9)
    for t, c, al in sorted(tris, key=lambda q: -q[2]):
        m = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        long = np.linalg.norm(m, axis=1)
        x, y, z = (t @ right - lo + 5) * dpm, (hi - t @ up + 5) * dpm, t @ into
        rgb = np.array(matplotlib.colors.to_rgb(c))
        for k in np.nonzero((long > 1e-9) & (m @ into < 0))[0]:
            (x0, x1, x2), (y0, y1, y2) = x[k], y[k]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9:
                continue
            i0, i1, j0, j1 = int(x[k].min()), int(x[k].max()) + 2, int(y[k].min()), int(y[k].max()) + 2
            u, v = np.meshgrid(np.arange(i0, i1) + 0.5, np.arange(j0, j1) + 0.5)
            p, q = ((u - x0) * (y2 - y0) - (x2 - x0) * (v - y0)) / area, ((x1 - x0) * (v - y0) - (u - x0) * (y1 - y0)) / area
            far = z[k][0] + p * (z[k][1] - z[k][0]) + q * (z[k][2] - z[k][0])
            s = np.s_[j0:j1, i0:i1]
            on = (p >= -1e-6) & (q >= -1e-6) & (p + q <= 1 + 1e-6) & (far < deep[s] - 1e-3)
            shade = 0.45 + 0.55 * max(0.0, m[k] @ light / long[k])
            img[s][on] = (1 - al) * img[s][on] + al * np.clip(rgb * shade + 0.04, 0, 1)
            if al == 1:
                deep[s][on] = far[on]
    img = img[: h // wide * wide, : w // wide * wide].reshape(h // wide, wide, w // wide, wide, 3).mean(axis=(1, 3))
    plt.imsave(path, img)


def block(r):
    x0, y0, z0, x1, y1, z1 = (float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1'))
    p = [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    q = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]
    return p, q


def sheets(out, title):
    look = json.loads((out / 'src/look.json').read_text(encoding='utf-8'))
    with PdfPages(out / 'drawings.pdf', metadata={'Title': title, 'Author': 'TheWorkshopNextDoor', 'CreationDate': None}) as pdf:
        for i, (n, d) in enumerate(look['sheets'].items()):
            sheet(pdf, out.name, i + 1, n, d)
