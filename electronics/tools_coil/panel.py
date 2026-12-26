"""Makes everything that the board house and the machines need for I1, F1 or C1, and checks it.

python panel.py I1          pours the copper, checks the panel, writes I1/made, I1/field.csv and I1/board.png
python panel.py I1 route    searches the tracks first and keeps them in I1/tracks.json. Needs node

One piece is drawn and routed once and then set on the panel many times. Router: tools_r1/route.mjs. Pouring, checks and
Gerber files: the functions of tools_d4.
"""

import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import shapely
import shapely.geometry as G
from shapely.strtree import STRtree

HERE = Path(__file__).parent
HOME = (HERE.parent / sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent / 'I1'
sys.path.insert(0, str(HOME))
import circuit as C  # noqa: E402

sys.path.insert(1, str(HERE.parent / 'tools_d4'))
import board as B  # noqa: E402
import make as M  # noqa: E402

M.HOME, M.OUT, M.LOADS, M.LANES = HOME, HOME / 'made', C.LOADS, C.LANES
import output as O  # noqa: E402

RULE, W, D = C.RULE, C.W, C.D
TOP, GROUND, INNER, BOTTOM, ALL = B.TOP, B.GROUND, B.INNER, B.BOTTOM, B.ALL
RING = C.VIA[1]
EDGE = RULE['edge.copper']
LOOK = {TOP: 0, BOTTOM: 1, INNER: 2}  # numbers of the layers in the router
BACK = {'top': (TOP,), 'bottom': (BOTTOM,), 'supply': (INNER,), 'via': ALL}
PANEL = hasattr(C, 'places')  # C1 is a whole board
TAB = 3.3  # mm: half the width of a tab with six holes of 0.6 mm, 1.2 mm apart


# --- shape of the panel ------------------------------------------------------------------------------------------


def moved(g, x, y, turn):
    return shapely.affinity.translate(shapely.affinity.rotate(g, turn, origin=(0, 0)), x, y)


def shape():
    """Board with its slots, outline of every piece, holes along the tabs, the part that stays as frame."""
    whole = G.box(-W / 2, -D / 2, W / 2, D / 2)
    if not PANEL:
        return whole, [G.Polygon(C.OUTLINE)], [], G.Polygon()
    one = G.Polygon(C.OUTLINE)
    pieces = [moved(one, *p) for p in C.places()]
    tabs, holes = [], []
    for x, y, turn in C.places():
        for tx, ty, along, n in C.TABS:  # middle of the tab on the edge of the piece, direction, number of holes
            wide = 0.6 * (n - 1) + 0.3
            box = G.box(-wide, -0.2, wide, 2.05) if along == 0 else G.box(-0.2, -wide, 2.05, wide)
            sign = -1 if (along == 0 and ty < 0) or (along == 90 and tx < 0) else 1
            box = shapely.affinity.scale(box, 1, sign, origin=(0, 0)) if along == 0 else shapely.affinity.scale(
                box, sign, 1, origin=(0, 0)
            )
            tabs.append(moved(shapely.affinity.translate(box, tx, ty), x, y, turn))
            for i in range(n):
                k = 1.2 * i - 0.6 * (n - 1)
                u, v = C.turned(*((tx + k, ty) if along == 0 else (tx, ty + k)), turn)
                holes.append((round(x + u, 4), round(y + v, 4)))
    window = shapely.union_all([G.box(*w) for w in C.WINDOWS])
    solid = shapely.union_all([*pieces, *tabs])
    cut = window.difference(solid).buffer(-0.7, 8).buffer(0.7, 8)  # what a cutter of 1.4 mm reaches
    board = whole.difference(cut)
    frame = whole.difference(window)
    return board, pieces, holes, frame


# --- search ---------------------------------------------------------------------------------------------------------


def outside(area, box, step):
    """Everything in the box that is not in the area, as flat boxes. The router keeps 0.25 mm to them."""
    x0, y0, x1, y1 = box
    out = []
    y = y0
    while y < y1 - 1e-9:
        band = G.box(x0, y, x1, min(y + step, y1))
        for p in M.pieces(band.difference(area)):
            a, b, c, d = p.bounds
            if c - a > 1e-6 and d - b > 1e-6:
                out.append(['r', (a + c) / 2, (b + d) / 2, (c - a) / 2, (d - b) / 2])
        y += step
    return out


def search(wide, deep, step, pads, fixed, area, trees, drops, seconds=240, gap=0.16):
    """Hands the task to tools_r1/route.mjs. Everything in millimetres from the middle of the box wide x deep."""
    rim = [list(p) for p in area.exterior.coords[:-1]]
    big = [(-wide / 2 + 0.6, -deep / 2 + 0.6), (wide / 2 - 0.6, -deep / 2 + 0.6)]
    big += [(wide / 2 - 0.6, deep / 2 - 0.6), (-wide / 2 + 0.6, deep / 2 - 0.6)]
    items = []
    size = {p['id']: 2 * min(p['shape'][3:5]) if p['shape'][0] == 'r' else 2 * p['shape'][5] for p in pads}
    by = {}
    for p in pads:
        if p['net']:
            by.setdefault(p['net'], []).append(p)
    for net, some in by.items():
        w = trees(net)
        ladder = sorted({w, max(0.15, 0.75 * w), max(0.15, 0.5 * w), min(w, 0.2), 0.15}, reverse=True)
        if net in drops:
            for p in some:
                wmax = min(0.4 if p['heavy'] else 0.3, size[p['id']])
                for i in range(p.get('many', 1)):
                    widths = sorted({wmax, 0.2, 0.15}, reverse=True)
                    items.append(dict(id=f'{net}#{p["id"]}#{i}', net=net, kind='drop', pad=p['id'], widths=widths))
        elif len(some) > 1:
            some = sorted(some, key=lambda p: not p['heavy'])
            items.append(
                dict(id=net, net=net, kind='tree', pads=[p['id'] for p in some], widths=ladder, thin=ladder, flat=False)
            )
    items.sort(key=lambda i: (-max(i['widths']) if i['kind'] == 'tree' else 0, i['kind'] != 'drop'))
    task = dict(
        W=wide, D=deep, STEP=step, GAP=gap, EDGE=EDGE + 0.02, VIA=RING, pads=pads, fixed=fixed,
        zones={n: big for n in drops}, inner=big, items=items,
    )  # fmt: skip
    assert rim
    folder = Path(tempfile.gettempdir()) / 'coil_work'
    folder.mkdir(exist_ok=True)
    a, b = folder / f'{C.NAME}_{wide}.json', folder / f'{C.NAME}_{wide}_out.json'
    a.write_text(json.dumps(task), encoding='utf-8')
    r = subprocess.run(
        ['node', str(HERE.parent / 'tools_r1/route.mjs'), str(a), str(b), str(seconds)], capture_output=True, text=True
    )
    print('\n'.join(l for l in r.stdout.splitlines() if 'no way' in l or 'items' in l or 'narrower' in l), r.stderr[-800:])
    found = json.loads(b.read_text(encoding='utf-8'))
    os.unlink(a)
    os.unlink(b)
    return {n: [(BACK[t[0]], ('s', *t[1:])) for t in ts] for n, ts in found.items()}


def to_router(sheet, ox, oy):
    """Pads and laid copper of a piece, moved so that the box of the piece has its middle at 0."""
    kinds = {p[0]: p[1] for p in sheet.parts}
    heavy = getattr(C, 'HEAVY', {'WIRE', 'LDO', 'DSS', 'TVS'})
    pads, fixed = [], []

    def at(sh):
        return list(B.shift(sh, -ox, -oy, 0))

    for ref, pin, net, ls, sh in sheet.pads():
        if sh[0] == 'p':  # laid by hand, with its own hole. The router only has to stay away
            continue
        ident = f'{ref}.{pin}' + ('' if f'{ref}.{pin}' not in {p['id'] for p in pads} else 'b')
        many = getattr(C, 'MANY', {}).get((kinds.get(ref), pin), 1)
        pads.append(
            dict(id=ident, net=net, layers=[LOOK[q] for q in ls], shape=at(sh), heavy=kinds.get(ref) in heavy, many=many)
        )
    n = 0
    for net, ls, sh in sheet.fixed:
        ls = [LOOK[q] for q in ls if q in LOOK]
        if not ls:
            continue
        if net[0] == '~':
            fixed.append(dict(net='#', layers=ls, shape=at(sh)))
        elif len(ls) == 3 and sh[1:3] == sh[3:5]:  # a hole laid by hand: tracks start here
            n += 1
            pads.append(dict(id=f'hole{n}', net=net, layers=ls, shape=at(sh), heavy=False))
        else:
            fixed.append(dict(net=net, layers=ls, shape=at(sh)))
    return pads, fixed


def route():
    kept = {}
    one = G.Polygon(C.OUTLINE)
    x0, y0, x1, y1 = one.bounds
    ox, oy = (x0 + x1) / 2, (y0 + y1) / 2
    sheet = C.piece()
    pads, fixed = to_router(sheet, ox, oy)
    if PANEL:
        for net, x in zip(C.STUBS, C.STUB_X):  # inner end of the track through the tab
            u, v = C.stub(x)
            pads.append(dict(id=f'stub.{net}', net=net, layers=[1], shape=['s', u - ox, v - oy, u - ox, v - oy, 0.1], heavy=False))
    area = one.buffer(-EDGE + 0.25)
    box = (x0, y0, x1, y1)
    if len(C.OUTLINE) > 4:
        fixed += [dict(net='#', layers=[0, 1, 2], shape=['r', s[1] - ox, s[2] - oy, *s[3:]]) for s in outside(area, box, 0.2)]
    for ls, x, y, r in C.BARE:
        ls = [LOOK[q] for q in ls if q in LOOK]
        fixed.append(dict(net='#', layers=ls, shape=['s', x - ox, y - oy, x - ox, y - oy, r - 0.35]))
    for x, y in C.HOLES:
        fixed.append(dict(net='#', layers=[0, 1, 2], shape=['s', x - ox, y - oy, x - ox, y - oy, C.HOLE[1] / 2]))
    if not PANEL:
        for x, y in C.MARKS:
            fixed.append(dict(net='#', layers=[0], shape=['s', x, y, x, y, 1.5]))
    for _, _, x, y, wide in sheet.under:  # no hole in or at a contact pad. Without a layer it stops holes only
        fixed.append(dict(net='#', layers=[], shape=['s', x - ox, y - oy, x - ox, y - oy, wide / 2 - 0.08]))
    found = search(
        round(x1 - x0, 3), round(y1 - y0, 3), getattr(C, 'STEP', 0.1), pads, fixed, area,
        lambda n: C.POWER.get(n, 0.2), {'GND'}, getattr(C, 'SECONDS', 240), getattr(C, 'GAP', 0.16),
    )  # fmt: skip
    kept['piece'] = {n: [(ls, B.shift(sh, ox, oy, 0)) for ls, sh in ts] for n, ts in found.items()}
    past = json.loads((HOME / 'tracks.json').read_text(encoding='utf-8')) if (HOME / 'tracks.json').exists() else {}
    if PANEL and past.get('frame_key') == frame_key():
        kept['frame'] = {n: [(ls, tuple(sh)) for ls, sh in ts] for n, ts in past['frame'].items()}
    elif PANEL:
        board, pieces, _, frame = shape()
        pads, fixed = [], []
        for n in used():
            x, y = C.pad_place(n)
            shape_ = ['s', x, y, x, y, RULE['field.pad'] / 2]
            pads.append(dict(id=f'TP{n}', net=C.field()[n], layers=[0], shape=shape_, heavy=False))
        for i, (px, py, turn) in enumerate(C.places()):
            for net, x in zip(C.STUBS, C.STUB_X):
                u, v = C.turned(*C.stub(x, True), turn)
                shape_ = ['s', px + u, py + v, px + u, py + v, 0.1]
                pads.append(dict(id=f'S{i + 1}.{net}', net=name(net, i + 1), layers=[1], shape=shape_, heavy=False))
        inner = frame.buffer(-EDGE + 0.17, join_style=2)  # a slanted track cuts corners
        fixed += [dict(net='#', layers=[0, 1, 2], shape=s) for s in outside(inner, (-W / 2, -D / 2, W / 2, D / 2), 1.0)]
        fixed += [dict(net='#', layers=[0], shape=['s', x, y, x, y, 1.5]) for x, y in C.MARKS]
        wide = {'24V': 0.8, '5V': 0.8}
        kept['frame'] = search(W, D, 0.2, pads, fixed, G.box(-1, -1, 1, 1), lambda n: wide.get(n, 0.2), {'GND'}, 240, 0.2)
    rows = []
    for part, nets in kept.items():
        lines = [
            f'  {json.dumps(n)}: '
            + json.dumps([[list(ls), [round(v, 4) if k else v for k, v in enumerate(sh)]] for ls, sh in ts], separators=(',', ':'))
            for n, ts in sorted(nets.items())
        ]
        rows.append(f'"{part}": {{\n' + ',\n'.join(lines) + '\n}')
    (HOME / 'tracks.json').write_text(f'{{"key": "{key()}", "frame_key": "{frame_key()}",\n' + ',\n'.join(rows) + '\n}\n', encoding='utf-8', newline='\n')


def used():
    return sorted(C.field())


def name(net, i):
    """Name of a net of a piece on the panel."""
    if not PANEL or not net:
        return net
    return C.SHARED.get(net) or f'{net}_{i}'


def frame_key():
    if not PANEL:
        return ''
    text = repr((C.places(), C.STUBS, C.STUB_X, [C.stub(x, True) for x in C.STUB_X], C.WINDOWS, sorted(C.field().items())))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def key():
    s = C.piece()
    text = repr((s.parts, s.fixed, s.under, s.extra, C.OUTLINE, C.BARE, C.POWER, sorted(C.field().items()), C.LAND))
    text += repr((C.places(), C.STUBS, C.TABS, C.WINDOWS) if PANEL else C.HOLES)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


# --- copper of the whole panel ----------------------------------------------------------------------------------------


class Whole(M.Copper):
    def __init__(s, tracks):
        s.cut, s.grown = {}, {}
        s.shape = board, pieces, s.tabholes, frame = shape()
        one = C.piece()
        s.one = one
        s.pads, s.draw, s.fill, s.ties, parts = [], [], [], [], []
        fill, ties = pour(G.Polygon(C.OUTLINE), one.pads(), one.fixed + laid(tracks['piece']), C.BARE, C.HOLES)
        for i, (x, y, turn) in enumerate(C.places() if PANEL else [(0.0, 0.0, 0)], 1):
            tag = f'_{i}' if PANEL else ''
            for ref, pin, net, ls, sh in one.pads():
                s.pads.append((ref + tag, pin, name(net, i), ls, B.shift(sh, x, y, turn)))
            for net, ls, sh in one.fixed + laid(tracks['piece']):
                s.draw.append((name(net, i), tuple(ls), B.shift(sh, x, y, turn)))
            for q, g in fill:
                s.fill.append(('GND', q, moved(g, x, y, turn)))
            s.ties += [tuple(round(a + b, 4) for a, b in zip((x, y), C.turned(*t, turn))) for t in ties]
            for ref, kind, u, v, t, nets in one.parts:
                a, b = C.turned(u, v, turn)
                named = {k: name(n, i) for k, n in nets.items()}
                parts.append((ref + tag, kind, round(x + a, 4), round(y + b, 4), (t + turn) % 360, named))
            if PANEL:
                for net, u in zip(C.STUBS, C.STUB_X):
                    a, b = C.stub(u), C.stub(u, True)
                    s.draw.append((name(net, i), (BOTTOM,), B.shift(('s', *a, *b, 0.1), x, y, turn)))
        if PANEL:
            field, laid_ = [], laid(tracks['frame'])
            for n in used():
                x, y = C.pad_place(n)
                field.append((f'TP{n}', '1', C.field()[n], (TOP,), ('s', x, y, x, y, RULE['field.pad'] / 2)))
            stubs = [d for d in s.draw if d[1] == (BOTTOM,) and d[2][0] == 's' and d[2][5] == 0.1]
            around = [(n, ls, sh) for n, ls, sh in stubs]
            f, t = pour(frame, field, laid_ + around, [((TOP,), *m, 1.52) for m in C.MARKS], [])
            s.pads += field
            s.draw += laid_
            s.fill += [('GND', q, g) for q, g in f]
            s.ties += t
        s.board = B.Sheet(C.KIND)
        s.board.parts, s.board.field = parts, C.field()
        s.items = [
            (p[2] or f'{p[0]}.{p[1]}', p[3], g, f'{p[0]}.{p[1]}') for p, g in zip(s.pads, M.polys([p[4] for p in s.pads]))
        ]
        s.items += [(n, ls, g, '') for (n, ls, _), g in zip(s.draw, M.polys([d[2] for d in s.draw]))]
        s.vias = [(sh[1], sh[2], n) for n, ls, sh in s.draw if len(ls) > 1]
        s.graph()
        s.fill = [f for i, f in enumerate(s.fill) if s.tree.top(i) == s.main['GND']]  # islands go
        s.graph()


def laid(tracks):
    return [(n, tuple(ls), tuple(sh)) for n, ts in tracks.items() for ls, sh in ts]


def pour(region, pads, draw, bare, holes):
    """0 V on all four layers of one region: areas, and the holes that tie them together."""
    items = [(p[2] or '#', p[3], M.poly(p[4]), True) for p in pads] + [(n, ls, M.poly(sh), False) for n, ls, sh in draw]
    rim = region.buffer(-EDGE - 0.01, join_style=2)
    rim = rim.difference(shapely.union_all([G.Point(h).buffer(C.HOLE[1] / 2 + 0.05, 32) for h in holes]))
    fill = []
    for q in ALL:
        gap = 0.2 if q in (TOP, BOTTOM) else 0.18
        away = [shapely.buffer(g, gap, quad_segs=6) for n, ls, g, _ in items if q in ls and n != 'GND']
        if q in (TOP, BOTTOM):  # a pad of 0 V hangs on its own track, so that both ends of a part melt at the same time
            away += [shapely.buffer(g, 0.2, quad_segs=6) for n, ls, g, pad in items if q in ls and n == 'GND' and pad]
        away += [G.Point(x, y).buffer(r, 32) for ls, x, y, r in bare if q in ls]
        g = rim.difference(shapely.union_all(away)).buffer(-0.11, 3).buffer(0.11, 3).simplify(0.01)
        fill += [(q, p) for p in M.pieces(g) if p.area > 0.8]
    vias = np.array([sh[1:3] for n, ls, sh in draw if len(ls) > 1]).reshape(-1, 2)
    block = [shapely.buffer(g, RING / 2 + 0.16, quad_segs=6) for n, ls, g, pad in items if n != 'GND']
    block += [shapely.buffer(g, RING / 2 + 0.05, quad_segs=6) for n, ls, g, pad in items if n == 'GND' and pad]
    block += [G.Point(v).buffer(0.62, 16) for v in vias] + [G.Point(x, y).buffer(r + RING / 2, 32) for ls, x, y, r in bare]
    free = rim.buffer(-RING / 2 - 0.02).difference(shapely.union_all(block))
    x0, y0, x1, y1 = region.bounds
    xs, ys = np.meshgrid(np.arange(math.ceil(x0 * 4) / 4, x1, 0.25), np.arange(math.ceil(y0 * 4) / 4, y1, 0.25), indexing='ij')
    spots = np.column_stack([xs.ravel(), ys.ravel()])
    spots = spots[shapely.contains_xy(free, spots)] if len(spots) else spots
    ties = []

    def far(p, d):
        return all(math.dist(p, t) > d for t in ties)

    for q, g in sorted(fill, key=lambda f: f[1].area):  # every area gets at least one, near its middle
        inside = [tuple(p) for p in spots[shapely.contains_xy(g.buffer(-RING / 2), spots)]] if len(spots) else []
        if inside and not any(g.contains(G.Point(t)) for t in ties):
            c = g.centroid
            inside = [p for p in sorted(inside, key=lambda p: math.dist(p, (c.x, c.y))) if far(p, 0.8)]
            ties += inside[:1]
    for p in map(tuple, spots):
        if far(p, 4.0) and any(q != GROUND and g.contains(G.Point(p)) for q, g in fill):
            ties.append(p)
    # areas without any hole or track of 0 V go
    own = [G.Point(t) for t in ties] + [g for n, ls, g, _ in items if n == 'GND']
    fill = [(q, g) for q, g in fill if q == GROUND or any(g.intersects(o) for o in own)]
    return fill, [(float(x), float(y)) for x, y in ties]


# --- checks ---------------------------------------------------------------------------------------------------------

CHECKS = {
    'pieces': 'every net is one connected piece, on copper drawn from the same shapes as the files',
    'gaps': f'{RULE["gap.copper"]} mm between nets',
    'edge': f'copper stays {EDGE} mm from every edge. Only the tracks through the tabs cross one',
    'marks': 'circle of 3 mm round each mark is free',
    'holes': '0.2 mm between two holes, no hole in a contact pad',
    'tabs': 'copper stays 0.2 mm from the holes along the tabs',
    'screws': 'circle of 6.4 mm round the four screws M3 is free of copper and parts',
    'spots': 'the places for the lever and the nozzle of N22 are free of parts',
    'parts': 'no part stands on another, over the edge, on a mark or in the test field',
    'machines': 'N08 or N21 can place every part: size, height, tape width, number of lanes and loads',
}


def check(cu):
    bad = {k: [] for k in CHECKS}
    board, pieces, tabholes, frame = cu.shape
    bad['pieces'] += [f'{n}: {what} hangs on nothing' for n, what in cu.lost]
    least = 9.0
    ground = board.buffer(-EDGE + 1e-3, join_style=2) if not PANEL else shapely.union_all(
        [p.buffer(-EDGE + 1e-3, join_style=2) for p in [*pieces, frame]]
    )
    shapely.prepare(ground)
    for q in ALL:
        things = [(n, sh, ref) for n, ls, sh, ref in cu.items if q in ls]
        things += [(n, t, 'fill') for n, l, p in cu.fill if l == q for t in cu.tiles(p)]
        things += [('GND', t, 'tie') for t in M.polys([('s', *t, *t, RING / 2) for t in cu.ties])]
        shapes = np.array([t[1] for t in things], object)
        names = {n: k for k, n in enumerate({t[0] for t in things})}
        net = np.array([names[t[0]] for t in things])
        i, j = M.close(shapes, 0.2, lambda a, b: net[a] != net[b])
        need = np.array([M.distance(things[a][0], things[b][0]) for a, b in zip(i, j)])
        d = shapely.distance(shapes[i], shapes[j])
        least = min([least, *d[need > 0]])
        for k in np.flatnonzero(d < need - 2e-3):
            (n, sh, ref), (m, g, at) = things[i[k]], things[j[k]]
            c = sh.intersection(g.buffer(need[k])).centroid
            bad['gaps'].append(f'layer {q + 1}: {n} {ref} to {m} {at} {d[k]:.3f} mm at {c.x:.2f} {c.y:.2f}')
        for k in np.flatnonzero(~shapely.contains(ground, shapes)):
            n, sh, ref = things[k]
            stub = PANEL and q == BOTTOM and not ref and any(sh.intersects(G.Point(h).buffer(1.3)) for h in tabholes)
            if not stub:
                bad['edge'].append(f'layer {q + 1}: {n} {ref} too close to the edge at {sh.centroid.x:.1f} {sh.centroid.y:.1f}')
        for m in C.MARKS if q == TOP else ():
            for k in np.flatnonzero(shapely.distance(shapes, G.Point(m)) < 1.5 - 1e-3):
                bad['marks'].append(f'{things[k][0]} {things[k][2]} in the free circle of the mark at {m}')
        for h in C.HOLES:
            for k in np.flatnonzero(shapely.distance(shapes, G.Point(h)) < C.HOLE[1] / 2):
                bad['screws'].append(f'layer {q + 1}: {things[k][0]} under the screw at {h}')
        for h in tabholes:
            for k in np.flatnonzero(shapely.distance(shapes, G.Point(h)) < 0.3 + 0.2 - 2e-3):
                bad['tabs'].append(f'layer {q + 1}: {things[k][0]} near the hole at {h}')
    holes = sorted({(round(x, 4), round(y, 4)) for x, y, _ in cu.vias} | set(cu.ties))
    tree = STRtree([G.Point(h) for h in holes])
    for i, h in enumerate(holes):
        for j in tree.query(G.Point(h).buffer(0.5)):
            if j < i and math.dist(h, holes[j]) < C.VIA[0] + 0.2 - 1e-6:
                bad['holes'].append(f'holes at {h} and {holes[j]} are too close')
    for ref, pin, net, ls, sh in cu.pads:
        if ls == (BOTTOM,):
            for j in tree.query(G.Point(sh[1:3]).buffer(sh[5] + 0.16)):
                if math.dist(holes[j], sh[1:3]) < sh[5] + 0.15:
                    bad['holes'].append(f'hole at {holes[j]} in the contact pad {ref}')
    bodies = [(p[0], p[1], M.body(p)) for p in cu.board.parts]
    tree = STRtree([s[2] for s in bodies])
    strip = G.box(-W / 2, -41.4, -69.0, 41.4)
    allowed = shapely.union_all([p.buffer(0.02) for p in pieces]) if PANEL else board.buffer(-RULE['edge.part'], join_style=2)
    for i, (ref, kind, g) in enumerate(bodies):
        for j in tree.query(g):
            if j < i and g.intersection(bodies[j][2]).area > 1e-6:
                bad['parts'].append(f'{ref} stands on {bodies[j][0]}')
        if kind in getattr(C, 'CAPS', ()):
            continue
        flush = kind in getattr(C, 'FLUSH', ())
        if not (board.buffer(0.02) if flush else allowed).contains(g):
            bad['parts'].append(f'{ref} is too close to the edge')
        if g.intersects(strip) or any(g.distance(G.Point(m)) < 1.5 - 1e-6 for m in C.MARKS):
            bad['parts'].append(f'{ref} stands in the test field or on a mark')
        if any(g.distance(G.Point(h)) < C.HOLE[1] / 2 for h in C.HOLES):
            bad['screws'].append(f'{ref} under a screw')
    for part in cu.one.parts:
        for what, spot in getattr(C, 'SPOTS', {}).items():
            if M.body(part).intersects(G.box(*spot)) and part[1] not in getattr(C, 'CAPS', ()):
                bad['spots'].append(f'{part[0]} stands on the place for the {what}')
    bad['machines'] += M.placing(cu.board)
    return bad, least


def main():
    kept = json.loads((HOME / 'tracks.json').read_text(encoding='utf-8'))
    kept.pop('frame_key')
    if kept.pop('key') != key():
        print('THE TRACKS ARE OLDER THAN THE CIRCUIT. Run: python panel.py', C.NAME, 'route')
    cu = Whole(kept)
    bad, least = check(cu)
    import files

    files.write(cu)
    found = {
        'pieces': f'{len([n for n in cu.main if "." not in n])} nets',
        'gaps': f'{least:.3f} mm',
        'holes': f'{len(cu.vias) + len(cu.ties)} holes',
        'parts': f'{len(cu.board.parts)} parts',
    }
    rows = [(k, what, found.get(k, ''), len(bad[k])) for k, what in CHECKS.items()]
    O.table(M.OUT / 'checks.csv', ('check', 'wanted', 'found', 'failures'), rows)
    bad = sum(bad.values(), [])
    print(f'{len(cu.board.parts)} parts, {len(cu.main)} nets, {len(cu.vias)} + {len(cu.ties)} holes, smallest gap {least:.3f} mm')
    print('\n'.join(bad[:60]) + f'\n{len(bad)} faults' if bad else 'all checks passed')
    return 1 if bad else 0


if __name__ == '__main__':
    if 'route' in sys.argv:
        route()
    sys.exit(main())
