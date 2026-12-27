"""Draws the example of pallet.py: docs/media/mill-pallet.jpg from above, docs/media/mill-clamp.jpg cut open at one clamp."""

import importlib.util
import pathlib

from pallet import B, EDGE, HOME, LEFT, build, kit

ALU, STEEL, DARK, BLANK, BOARD = (0.74, 0.79, 0.87), (0.52, 0.55, 0.61), (0.16, 0.18, 0.22), (0.95, 0.72, 0.30), (0.93, 0.93, 0.90)  # fmt: skip


def tool(path):
    spec = importlib.util.spec_from_file_location(path.parts[-3] + '_draw', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def shape(s):
    return dict(zip(('shape', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r', 'inner'), s))


def overview(c):
    """The drawing tool shows no cuts, so grooves, threads and pockets are drawn as bodies of their own."""
    box, rod = kit.box, kit.rod
    more = [(box(EDGE[0], B['long'] - EDGE[0], 0, B['wide'], -B['high'], 0), ALU), (box(0, B['long'], 0, B['wide'], -B['high'], -EDGE[1]), ALU)]  # fmt: skip
    for i in range(round(B['wide'] / B['raster'])):
        v, half = B['groove_first'] + B['raster'] * i, B['groove_wide'] / 2
        more.append((box(EDGE[0], B['long'] - EDGE[0], v - half, v + half, -0.5, 0.05), (0.55, 0.60, 0.68)))
    for i in range(int(B['holes'])):
        v = B['hole_first_v'] + B['raster'] * (i % B['families'])
        while v < B['wide'] - 8:
            more.append((rod('z', B['hole_first_u'] + B['hole_each'] * i, v, 2.4, -0.5, 0.15), DARK))
            v += B['raster'] * B['families']
    for p in c.parts:
        if p['base'] in ('Pallet', 'Jaw', 'Clamp screw'):
            continue
        a, b = p['lo'], p['hi']
        colour = {'Blank': BLANK, 'Board': BOARD}.get(p['base'], STEEL)
        if p['base'] != 'Bar':
            more.append((box(a[0], b[0], a[1], b[1], max(a[2], 0), b[2]), colour))
            continue
        more.append((box(a[0], b[0], a[1] + B['pocket_deep'], b[1], 0, b[2]), STEEL))
        ends = [LEFT] + [B['clamp_first'] + B['clamp_each'] * (i // 2) + (i % 2 - 0.5) * B['pocket_wide'] for i in range(2 * int(B['clamps']))] + [LEFT + B['bar_long']]  # fmt: skip
        more += [(box(q, r, a[1], b[1], 0, b[2]), STEEL) for q, r in zip(ends[::2], ends[1::2]) if r > q]
    for s in c.screws:
        x, y, z = s['at']
        more.append((rod('z', x, y, 4.2, z - 5, z + 0.2), DARK))
    texts = [((250, 5, 12), 'front stop'), ((420, 139, 12), 'bar with 23 clamps'), ((60, 40, 30), 'blank'), ((485, 200, 0), 'pallet: grooves and threads')]  # fmt: skip
    hide = ('pallet', 'bar', 'stop', 'blank', 'board')
    out = HOME.parents[1] / 'docs/media/mill-pallet.jpg'
    tool(HOME.parent / 'Motors/src/draw.py').draw(out, hide, texts, HOME / 'pallet', (180 - 24, 42), [(shape(s), q) for s, q in more], halo=True)  # fmt: skip


def cut_open():
    at = 130.0  # u of a clamp that holds a blank in both rows
    cut = tool(HOME.parent / 'Extractor/src/draw.py')
    cut.FIXED |= {'POM-C': BOARD, 'C45': (0.60, 0.65, 0.74), 'screw M6x12 with pin': (0.85, 0.55, 0.30)}
    names = lambda n: n in ('Pallet', 'Front stop', 'Bar', 'Bar 2') or n.startswith(
        ('Blank', 'Board', 'Jaw', 'Clamp screw')
    )  # noqa: E731
    cut.section('mill-clamp.jpg', HOME / 'pallet', names, 'x', at, (40, 100), (-26, 38), [
        ('blank of this row', 52, 20, True, 24), ('board of 5 mm', 50, 2.5, True, 8), ('jaw, 4 mm deep', 73.6, 10, True, 14.5),
        ('pallet of 25 mm, grooves every 4 mm', 56, -14, True, -14), ('screw M6 pushes the jaw', 79, 6.6, False, 6.6),
        ('bar, stop of the next row', 83.2, 11.2, False, 14), ('blank of the next row', 93, 25, False, 25), ('ribs in the grooves', 83, -0.6, False, -4),
    ], 14.0)  # fmt: skip


if __name__ == '__main__':
    pathlib.Path(HOME.parents[1] / 'docs/media').mkdir(exist_ok=True)
    overview(build())
    cut_open()
