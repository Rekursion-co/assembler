"""What T1 and G1 share: shapes of the parts, one sensor as a small board, its tracks, the panel with many of them and its files.

The router and the writer of the Gerber files are those of R1. Frame of a sensor: mm from its rear left corner, x along its long side, y towards the front.
"""

import csv
import hashlib
import importlib.util
import json
import math
import pathlib
import subprocess
import sys
import tempfile

import shapely
import shapely.affinity as A
import shapely.geometry as G
from shapely.ops import unary_union as join
from shapely.strtree import STRtree

HERE = pathlib.Path(__file__).resolve().parent
ELEC = HERE.parent
sys.path[:0] = [str(ELEC / 'tools_r1'), str(ELEC / 'R1')]
import make as r1  # noqa: E402  the tools of R1: Gerber, simple, write_text, poly

RULE = r1.RULE
STEP, GAP, ROOM = 0.125, 0.18, 0.25  # mm: grid, copper to copper, what the router keeps from a forbidden area
RING, DRILL, EDGE = RULE['via.ring'], RULE['via.hole'], RULE['edge.copper']
LAYERS = ('top', 'plane', 'supply', 'bottom')
OUTSIDE = 3.5  # mm: the gap of 2 mm and a piece of the rail belong to the drawing of a sensor
BITE, PITCH = 0.5, 1.25  # mm: holes at which the tab breaks
SLOTS = (-1.875, -0.625, 0.625, 1.875)  # tracks pass between the holes
TAB = 6.2


def rows(n, pitch, x, w, h):
    return r1.c.rows(n, pitch, x, w, h)


def qfn28():
    out = []
    for i in range(28):
        side, k = divmod(i, 7)
        s = -1.5 + 0.5 * k
        x, y, w, h = ((-2.03, -s, 0.5, 0.28), (s, -2.03, 0.28, 0.5), (2.03, s, 0.5, 0.28), (-s, 2.03, 0.28, 0.5))[side]
        out.append((str(i + 1), x, y, w, h))
    return out


def chip():
    """Tonyu S13131-1536: middle of the line of pixels is the zero point, the pixels run along x. Round pads of 0.7 mm."""
    line = 0.63  # the line lies this far from the middle of the package, towards the pins 1 to 4
    xs = (-3.6, -1.7, 1.7, 3.6)
    out = [(str(i + 1), x, line - 0.72, 0.7, 0.7, 'o') for i, x in enumerate(xs)]
    return out + [(str(8 - i), x, line + 0.72, 0.7, 0.7, 'o') for i, x in enumerate(xs)]


LAND = r1.c.LAND | {
    '0402': (r1.c.pair(0.96, 0.56, 0.62), (1.0, 0.5)),
    'SOD-323': (r1.c.pair(2.3, 0.7, 0.7), (1.8, 1.35)),
    'SOD-123FL': (r1.c.pair(3.1, 1.2, 1.2), (2.8, 1.8)),
    'SOT-363': (rows(6, 0.65, 0.95, 0.7, 0.4), (1.35, 2.1)),
    'SOT-23-6': (rows(6, 0.95, 1.3, 1.1, 0.6), (1.6, 2.9)),
    'MSOP-8': (rows(8, 0.65, 2.15, 1.3, 0.4), (3.0, 3.0)),
    'SOT-89': (
        [('1', -1.5, -1.9, 0.9, 1.3), ('3', 1.5, -1.9, 0.9, 1.3), ('2', 0, -1.6, 0.9, 1.9), ('2', 0, 0.9, 1.9, 3.1)],
        (4.5, 2.5),
    ),
    'QFN-28': (qfn28(), (4.0, 4.0)),
    'IND-4': (r1.c.pair(3.0, 1.4, 3.8), (4.0, 4.0)),
    'POKE': ([('1', -3.05, 0, 1.1, 1.8), ('1', 2.5, 0, 2.2, 1.8)], (7.0, 2.0)),
    'EYE': ([('1', -1.9025, 0, 1.345, 0.75), ('2', 1.9025, 0, 1.345, 0.75)], (4.2, 2.3)),
    '2835': ([('1', -1.3, 0, 1.4, 2.1), ('2', 1.0, 0, 2.0, 2.1)], (3.5, 2.8)),
    'S13131': (chip(), (9.1, 2.4)),
}


def turned(x, y, turn):
    if turn % 90 == 0:
        return r1.c.turned(x, y, int(turn))
    a = math.radians(turn)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def pads_of(p):
    """(pin, shape) of one part in the frame of the sensor."""
    for q in LAND[p['shape']][0]:
        pin, u, v, w, h = q[:5]
        x, y = turned(u, v, p['turn'])
        x, y = round(p['x'] + x, 4), round(p['y'] + y, 4)
        if len(q) > 5:
            yield pin, ('s', x, y, x, y, w / 2)
        else:
            yield pin, ('r', x, y, *((h / 2, w / 2) if p['turn'] % 180 else (w / 2, h / 2)))


def frame_of(p, more=0.0):
    """The box around body and pads."""
    bx, by = LAND[p['shape']][1]
    if p['shape'] == 'S13131':  # the package, as a turned box
        return A.translate(A.rotate(G.box(-4.55, -0.57, 4.55, 1.83), p['turn'], origin=(0, 0)), p['x'], p['y']).buffer(
            more, join_style=2
        )
    bx, by = (by, bx) if p['turn'] % 180 else (bx, by)
    if p['shape'] == 'SOT-89':
        body = G.box(p['x'] - bx / 2, p['y'] - by / 2, p['x'] + bx / 2, p['y'] + by / 2)
    else:
        body = G.box(p['x'] - bx / 2, p['y'] - by / 2, p['x'] + bx / 2, p['y'] + by / 2)
    a, b, c, d = join([body] + [r1.poly(s) for _, s in pads_of(p)]).bounds
    return G.box(a - more, b - more, c + more, d + more)


class Unit:
    """One sensor: parts on top, five round pads for the nest below, one tab that carries the wires of the panel."""

    def __init__(s, name, w, d, tab, ports, planes=('GND', 'V33'), wide=None):
        s.name, s.w, s.d, s.tab, s.ports, s.planes, s.wide = name, w, d, tab, ports, planes, wide or {}
        s.parts, s.holes, s.nest, s.keep, s.joined = [], [], [], [], []  # joined: pads of a plane that share one hole
        # for boards that carry the current of a motor: bare pads for wires (net, layer, shape), copper areas (net, layer, shape) and fixed holes (net, x, y)
        s.bare, s.pours, s.stitch = [], [], []
        s.tall = {}  # part: boxes where it finds no room below the board
        s.air = {}  # part: mm of free room around it, for the tracks that leave it
        s.gap = GAP  # mm: copper to copper. A crowded board takes the 0.15 of rules.csv, then three steps of the grid lie between two tracks and not four
        s.lanes = []  # boxes on the layer of the supply where no track may cut its plane, holes may
        s.main = {}  # net: groups of pads whose tracks carry its current. They stay 0.4 wide, and so on the outer layers
        s.fair = False  # True: the router makes only the cells dear that nets fought over, not their whole ways. It finds ways on a crowded board where it did not before
        s.cut, s.short = None, ()  # x where a shorter board breaks off, and the variants that are shorter

    def add(s, ref, kind, shape, x=None, y=None, turn=0, **nets):
        s.parts.append(
            dict(
                ref=ref,
                kind=kind,
                shape=shape,
                x=x,
                y=y,
                turn=turn,
                nets={k[1:]: v for k, v in nets.items()},
                fixed=x is not None,
            )
        )

    def key(s):
        text = repr((s.w, s.d, s.tab, s.ports, s.planes, s.wide, s.holes, s.nest, STEP, s.gap))
        text += repr([(p['ref'], p['shape'], p['x'], p['y'], p['turn'], p['nets']) for p in s.parts])
        text += repr([LAND[p['shape']] for p in s.parts])
        if s.bare or s.pours or s.stitch:
            text += repr((s.bare, s.pours, s.stitch))
        if s.cut:
            text += repr(s.cut)
        if s.lanes:
            text += repr([b.bounds for b in s.lanes])
        if s.main:
            text += repr(s.main)
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def pads(s):
        """(name, net, layer, shape), nest and tab included. In the tab the tracks end on small pads of the rail."""
        out = []
        for p in s.parts:
            out += [(f'{p["ref"]}.{pin}', p['nets'].get(pin, ''), 0, sh) for pin, sh in pads_of(p)]
        r = 0.8
        out += [(f'N{i + 1}.1', net, 3, ('s', x, y, x, y, r)) for i, (x, y, net) in enumerate(s.nest)]
        out += [(f'W{i + 1}.1', net, q, sh) for i, (net, q, sh) in enumerate(s.bare)]
        out += [(f'Z{i + 1}.1', net, q, sh) for i, (net, q, sh) in enumerate(s.pours)]
        out += [(f'X{i + 1}.1', net, 3 * (i // 4), ('r', -2.75, s.tab + SLOTS[i % 4], 0.4, 0.2)) for i, net in enumerate(s.ports)]  # more than four go on below
        return out

    def held(s, pads):
        """Pads of one net and side that already touch each other through a copper area or a fixed hole: the router needs one of each group."""
        group = {}
        if not s.pours and not s.stitch:
            return {p['id']: p['id'] for p in pads}, set()
        geo = [(p['id'], p['layers'][0], r1.poly(p['shape'])) for p in pads]
        W, my = s.w + OUTSIDE, s.d / 2
        holes = [(i, G.Point(x - W / 2 + OUTSIDE, y - my).buffer(RING / 2)) for i, (n, x, y) in enumerate(s.stitch) if n == pads[0]['net']]
        root = {i: i for i, *_ in geo} | {('hole', i): ('hole', i) for i, _ in holes}

        def top(a):
            while root[a] != a:
                a = root[a]
            return a

        for i, (a, q, g) in enumerate(geo):
            for b, z, h in geo[i + 1 :]:
                if q == z and g.intersects(h):
                    root[top(b)] = top(a)
            for k, h in holes:
                if g.intersection(h).area > 0.05:
                    root[top(('hole', k))] = top(a)
        for a, *_ in geo:
            group[a] = top(a)
        return group, {top(('hole', k)) for k, _ in holes}

    def bites(s, x=0.0):
        return [(x, s.tab + PITCH * k) for k in (-2, -1, 0, 1, 2)]

    def slots(s, more=0.0):
        """The two gaps beside the second row of holes, where a shorter board breaks off."""
        a, b = s.cut - 1.7 - more, s.cut + more
        return [G.box(a, -0.1, b, s.tab - TAB / 2 + more), G.box(a, s.tab + TAB / 2 - more, b, s.d + 0.1)]

    def outline(s):
        return G.box(0, 0, s.w, s.d)

    def region(s):
        """Where copper of this sensor may be: the board and its tab."""
        tab = G.box(-OUTSIDE, s.tab - TAB / 2, 0.01, s.tab + TAB / 2)
        return s.outline().union(tab)

    def problem(s):
        W = s.w + OUTSIDE
        mx, my = W / 2 - OUTSIDE, s.d / 2

        def move(sh):
            if sh[0] == 'r':
                return ['r', sh[1] - mx, sh[2] - my, *sh[3:]]
            return ['s', sh[1] - mx, sh[2] - my, sh[3] - mx, sh[4] - my, sh[5]]

        side = {0: 0, 3: 1}
        seen = {}
        pads = []
        for name, net, q, sh in s.pads():
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                name += f'_{seen[name]}'
            pads.append(dict(id=name, net=net, layers=[side[q]], shape=move(sh), heavy=net in s.wide))
        fixed = [dict(net='#', layers=[0, 1, 2], shape=move(['s', x, y, x, y, d / 2 + 0.05])) for x, y, d in s.holes]
        fixed += [dict(net='#', layers=[0, 1, 2], shape=move(['s', x, y, x, y, BITE / 2 - 0.05])) for x, y in s.bites()]
        fixed += [dict(net='#', layers=[], shape=move(['s', x, y, x, y, 0.8])) for x, y, _ in s.nest]  # no hole there
        fixed += [dict(net='#', layers=[], shape=move(['s', -3.4, s.tab, 0.3, s.tab, 2.6]))]
        if s.cut:
            fixed += [dict(net='#', layers=[0, 1, 2], shape=move(['s', x, y, x, y, BITE / 2 - 0.05])) for x, y in s.bites(s.cut)]
            fixed += [dict(net='#', layers=[], shape=move(['s', s.cut - 3.4, s.tab, s.cut + 0.3, s.tab, 2.6]))]
            for a, b, c, d in (g.bounds for g in s.slots(EDGE - ROOM)):
                fixed.append(dict(net='#', layers=[0, 1, 2], shape=move(['r', (a + c) / 2, (b + d) / 2, (c - a) / 2, (d - b) / 2])))
        for net, x, y in s.stitch:
            fixed += [dict(net=net, layers=[0, 1, 2], shape=move(['s', x, y, x, y, RING / 2])), dict(net='#', layers=[], shape=move(['s', x, y, x, y, 0.3]))]
        for x0, y0, x1, y1 in (b.bounds for b in s.lanes):
            fixed.append(dict(net='#', layers=[2], shape=move(['r', (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2]), lane=True))
        a = EDGE - ROOM
        for lo, hi in ((-1, s.tab - TAB / 2 + a), (s.tab + TAB / 2 - a, s.d + 1)):
            fixed.append(
                dict(
                    net='#',
                    layers=[0, 1, 2],
                    shape=move(['r', (-OUTSIDE - 1 + a) / 2, (lo + hi) / 2, (a + OUTSIDE + 1) / 2, (hi - lo) / 2]),
                )
            )
        e = EDGE + 0.02
        zone = [(e - mx, e - my), (s.w - e - mx, e - my), (s.w - e - mx, s.d - e - my), (e - mx, s.d - e - my)]
        items, nets = [], {}
        for p in pads:
            if p['net']:
                nets.setdefault(p['net'], []).append(p)
        for net, ps in nets.items():
            group, whole = s.held(ps)
            if s.pours or s.stitch:  # one pad for each group, and none of a plane that has its hole
                size = lambda p: p['shape'][3] * p['shape'][4] if p['shape'][0] == 'r' else 0.0  # noqa: E731
                best = {}
                for p in ps:
                    g = group[p['id']]
                    if p['id'][0] != 'Z' and (g not in best or size(p) > size(best[g])):
                        best[g] = p
                ps = [p for g, p in best.items() if net not in s.planes or g not in whole]
            if net in s.planes:
                for a, b in s.joined:
                    if {a, b} <= {p['id'] for p in ps}:
                        items.append(dict(id=f'{a}+{b}', net=net, kind='tree', pads=[a, b], widths=[0.2], thin=[0.2], flat=True))
                for p in ps:
                    if p['id'] in {a for a, _ in s.joined}:
                        continue
                    least = 2 * min(p['shape'][3:5]) if p['shape'][0] == 'r' else 0.6
                    w = min(0.4, least)
                    items.append(dict(id=f'{net}#{p["id"]}', net=net, kind='drop', pad=p['id'], widths=sorted({w, 0.2}, reverse=True)))
            elif len(ps) > 1:
                w = s.wide.get(net, 0.2)
                for group in s.main.get(net, []):
                    items.append(dict(id=' '.join(group), net=net, kind='tree', pads=list(group), widths=sorted({w, 0.4}, reverse=True), thin=[0.4], flat=False))
                    ps = [p for p in ps if p['id'] not in group[1:]]
                if net in s.main:
                    w = 0.2
                items.append(
                    dict(
                        id=net,
                        net=net,
                        kind='tree',
                        pads=[p['id'] for p in ps],
                        widths=sorted({w, max(0.2, w / 2), 0.2}, reverse=True),
                        thin=[0.2],
                        flat=False,
                    )
                )
        items.sort(key=lambda i: (i['kind'] != 'drop', -max(i['widths']), len(i.get('pads', []))))
        return dict(
            W=W, D=s.d, STEP=STEP, GAP=s.gap, EDGE=e, VIA=RING, pads=pads, fixed=fixed, zones={n: zone for n in s.planes}, inner=zone, items=items, **({'fair': True} if s.fair else {})
        ), (mx, my)  # fmt: skip

    def route(s, file, seconds=240):
        """Lays the tracks and keeps them beside the circuit. The key says for which circuit they are."""
        p, (mx, my) = s.problem()
        more = []
        for _ in range(8):
            got = solve(p | dict(items=p['items'] + more), seconds, f'{s.name}_ways.json')
            text = {n: [[t[0], *(round(v + (mx, my)[i % 2], 4) if i < (2 if t[0] == 'via' else 4) else v for i, v in enumerate(t[1:]))] for t in ts] for n, ts in got.items()}  # fmt: skip
            keep(file, s.key(), text)
            s.load(file)
            extra = [b for b in s.bridges(p['pads'], (mx, my)) if b['id'] not in {m['id'] for m in more}]
            if not extra:
                return
            more += extra
        sys.exit('the areas of the supplies stay in pieces')

    def bridges(s, pads, off):
        """Tracks through an area can cut a piece off. Each such piece gets a track to the largest one."""
        out = []
        for q, net in zip((1, 2), s.planes):
            found = sorted(s.fill[q], key=lambda g: -g[1].area)
            holes = [G.Point(x, y) for n, x, y in s.vias if n == net]
            spots = [(p['id'], G.Point(p['shape'][1] + off[0], p['shape'][2] + off[1])) for p in pads if p['net'] == net]
            near = lambda h: min(spots, key=lambda z: z[1].distance(h))[0]  # noqa: E731
            whole = [h for h in holes if found[0][1].intersects(h)]
            for _, g in found[1:]:
                a, b = min(((a, b) for a in holes if g.intersects(a) for b in whole), key=lambda z: z[0].distance(z[1]))
                w = sorted({s.wide.get(net, 0.2), 0.2}, reverse=True)
                if near(a) != near(b):
                    out.append(dict(id=f'{net}+{near(a)}-{near(b)}', net=net, kind='tree', pads=[near(b), near(a)], widths=w, thin=[0.2], flat=False))
        return out

    def load(s, file):
        kept = json.loads(pathlib.Path(file).read_text(encoding='utf-8'))
        if kept['key'] != s.key():
            sys.exit(f'The tracks in {file} are older than the circuit. Run: python make.py {s.name[0:2]} route')
        name = {'top': 0, 'bottom': 3, 'supply': 2}
        s.lines = [(net, name[t[0]], ('s', *t[1:])) for net, ts in kept['tracks'].items() for t in ts if t[0] != 'via']
        s.vias = [(net, t[1], t[2]) for net, ts in kept['tracks'].items() for t in ts if t[0] == 'via'] + list(s.stitch)
        s.fill = {q: s.plane(net, q) for q, net in zip((1, 2), s.planes)}

    def plane(s, net, q):
        away = [G.Point(x, y).buffer(d / 2 + 0.3, 16) for x, y, d in s.holes]
        away += [G.Point(x, y).buffer(BITE / 2 + 0.3, 8) for x, y in s.bites()]
        away += [G.box(s.cut - 1.7 - EDGE, 0, s.cut + EDGE, s.d)] if s.cut else []
        away += [G.Point(x, y).buffer(RING / 2 + 0.2, 4) for n, x, y in s.vias if n != net]
        away += [r1.poly(sh).buffer(0.2, 4) for n, k, sh in s.lines if k == q and n != net]
        a = s.outline().buffer(-EDGE - 0.02, join_style=2).difference(join(away)).buffer(-0.08, 2).buffer(0.08, 2)
        mine = [G.Point(x, y) for n, x, y in s.vias if n == net]
        return [(net, g) for g in r1.pieces(a) if any(g.intersects(m) for m in mine)]

    def shapes(s):
        out = [(net or name, q, r1.poly(sh), name) for name, net, q, sh in s.pads()]
        out += [(net, q, r1.poly(sh), 'track') for net, q, sh in s.lines]
        out += [(net, q, G.Point(x, y).buffer(RING / 2, 16), 'via') for net, x, y in s.vias for q in range(4)]
        return out + [(net, q, g, f'area {i}') for q in (1, 2) for i, (net, g) in enumerate(s.fill[q])]


def solve(problem, seconds, ways):
    tmp = pathlib.Path(tempfile.gettempdir()) / 'light_work'
    tmp.mkdir(exist_ok=True)
    a, b = tmp / f'board_{ways}', tmp / f'tracks_{ways}'
    a.write_text(json.dumps(problem), encoding='utf-8')
    for tidy in ([], ['tidy']):
        r = subprocess.run(
            ['node', str(ELEC / 'tools_r1/route.mjs'), str(a), str(b), str(seconds), str(tmp / ways), *tidy],
            capture_output=True,
            text=True,
        )
        print('\n'.join(x for x in r.stdout.splitlines() if 'tries,' in x and 'left' not in x or 'no way' in x or 'narrower' in x), r.stderr[-500:], flush=True)  # fmt: skip
        if r.returncode:
            sys.exit('not every track has a way')
    return json.loads(b.read_text(encoding='utf-8'))


def keep(file, key, tracks):
    text = json.dumps({'key': key, 'tracks': tracks}, separators=(',', ':')).replace('"tracks":{', '"tracks":{\n')
    pathlib.Path(file).write_text(text.replace(']],', ']],\n') + '\n', encoding='utf-8', newline='\n')


def check(name, shapes, region, holes, gap=None):
    """Gaps, whole nets, distance to the edge and to holes. Gives a list of faults and the least gap."""
    gap = RULE['gap.copper'] if gap is None else gap
    bad, least = [], 9.0
    root = list(range(len(shapes)))

    def top(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for q in range(4):
        at = [i for i, it in enumerate(shapes) if it[1] == q]
        if not at:
            continue
        geo = [shapes[i][2] for i in at]
        tree = STRtree(geo)
        for i, j in zip(*tree.query(geo, predicate='dwithin', distance=gap + 0.1)):
            if i < j:
                m, n = shapes[at[i]], shapes[at[j]]
                if m[0] == n[0]:
                    if m[2].intersects(n[2]):
                        root[top(at[i])] = top(at[j])
                else:
                    d = m[2].distance(n[2])
                    least = min(least, d)
                    if d < gap - 1e-4:
                        bad.append(f'{name}: gap {d:.3f} mm on {LAYERS[q]} between {m[0]} ({m[3]}) and {n[0]} ({n[3]}) at {m[2].centroid.x:.1f}, {m[2].centroid.y:.1f}')  # fmt: skip
        for g, i in zip(geo, at):
            if region is not None and not region.contains(g):
                bad.append(f'{name}: {shapes[i][0]} {shapes[i][3]} on {LAYERS[q]} is too near to the edge')
            for x, y, d in holes:
                if g.distance(G.Point(x, y)) < d / 2 + 0.2 - 1e-6:
                    bad.append(f'{name}: {shapes[i][0]} {shapes[i][3]} on {LAYERS[q]} is too near to the hole at {x}, {y}')
    vias = {}
    for i, it in enumerate(shapes):
        if it[3] == 'via':
            k = it[0], round(it[2].centroid.x, 3), round(it[2].centroid.y, 3)
            root[top(i)] = top(vias.setdefault(k, i))
    nets = {}
    for i, it in enumerate(shapes):
        if it[3] not in ('track', 'via'):
            nets.setdefault(it[0], {}).setdefault(top(i), []).append(it[3])
    bad += [f'{name}: net {n} is in {len(v)} pieces: {[x[:3] for x in v.values()]}' for n, v in nets.items() if len(v) > 1]
    at = shapely.points([(x, y) for _, x, y in vias])
    d = shapely.distance(at[:, None], at[None, :])
    d[range(len(at)), range(len(at))] = 9
    if d.min() - DRILL < 0.25 - 1e-6:
        bad.append(f'{name}: holes only {d.min() - DRILL:.2f} mm apart')
    return bad, least


def table(path, head, rows_):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([head, *rows_])


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m
