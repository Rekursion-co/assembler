"""Many sensors on one board of 160 x 120 mm: rails, tabs, the tracks in the rails, the checks and the files for the board maker."""

import csv
import json
import pathlib
import sys

import shapely.affinity as A
import shapely.geometry as G
from kit import BITE, DRILL, EDGE, ELEC, PITCH, RING, RULE, STEP, TAB, check, frame_of, keep, pads_of, r1, solve, table
from shapely.ops import unary_union as join

W, D = RULE['board.x'], RULE['board.y']
MARKS = r1.MARKS
TAIL = 4.0  # mm: the second tab, without tracks
MASK, PASTE = 0.05, 0.03


def field(n):
    return r1.c.field(n)


class Panel:
    """places: (x, y, turn, variant) of the rear left corner of each sensor. rails: boxes that stay when the sensors are out."""

    def __init__(s, unit, places, rails, wired, tail, stuff, kind, spot, title, shared=('P24', 'GND', 'SWCLK'), own='SWDIO'):
        s.u, s.places, s.rails, s.tail, s.stuff, s.shared = unit, places, rails, tail, stuff, shared
        s.wired, s.title = wired, title  # the first rails carry copper
        s.own = own  # the wire that each small board has for itself, with a pad of the test field
        shape = next(p['shape'] for p in unit.parts if p['kind'] == kind)
        s.type = dict(ref='R0', kind=kind, shape=shape, x=spot[0], y=spot[1], turn=0)

    def move(s, k, g):
        x, y, turn, _ = s.places[k]
        return A.translate(A.rotate(g, turn, origin=(0, 0)), x, y)

    def spot(s, k, x, y):
        a, b = r1.c.turned(x, y, s.places[k][2])
        return round(a + s.places[k][0], 4), round(b + s.places[k][1], 4)

    def shape(s, k, sh):
        if sh[0] == 'r':
            x, y = s.spot(k, *sh[1:3])
            return ('r', x, y, *(sh[3:] if s.places[k][2] % 180 == 0 else sh[:2:-1]))
        return ('s', *s.spot(k, *sh[1:3]), *s.spot(k, *sh[3:5]), sh[5])

    def net(s, k, n):
        if n in s.shared and not s.places[k][3]:
            return f'{s.u.name}{k + 1:02d}.{n}'
        return n if n in s.shared or not n else f'{n}{k + 1}' if n == s.own else f'{s.u.name}{k + 1:02d}.{n}'

    def solid(s):
        u = s.u
        tabs = [G.box(-2.1, u.tab - TAB / 2, 0.1, u.tab + TAB / 2), G.box(u.w - 0.1, s.tail - TAIL / 2, u.w + 2.1, s.tail + TAIL / 2)]
        whole = join([u.outline(), *tabs])
        short = whole.difference(join(u.slots())) if u.cut else whole
        return join([*s.rails, *[s.move(k, short if q[3] in u.short else whole) for k, q in enumerate(s.places)]])

    def wire_rails(s):
        """The rails that carry copper: the first ones of the list, one area without a hole."""
        a = join(s.rails[: s.wired]).buffer(-EDGE - 0.1, join_style=2)
        return a if a.geom_type == 'Polygon' else max(a.geoms, key=lambda g: g.area)

    def pads(s):
        out = [(f'P{n}', s.field.get(n, ''), ('s', *field(n), *field(n), RULE['field.pad'] / 2)) for n in range(1, 65)]
        return out + [(f'R0.{pin}', n, sh) for (pin, sh), n in zip(pads_of(s.type), ('TYPE', 'GND'))]

    def problem(s):
        pads = [dict(id=n, net=net, layers=[0], shape=list(sh), heavy=False) for n, net, sh in s.pads()]
        for k, place in enumerate(s.places):
            for name, net, q, sh in s.u.pads():
                if name[0] == 'X':  # an empty place gets no wires
                    pads.append(dict(id=f'{k + 1}.{name}', net=s.net(k, net) if place[3] else '', layers=[q // 3], shape=list(s.shape(k, sh)), heavy=False))
        # what is not a rail is forbidden, as boxes
        fixed = [dict(net='#', layers=[0], shape=['s', *m, *m, 1.5]) for m in MARKS]
        rest = G.box(-W / 2, -D / 2, W / 2, D / 2).difference(join(s.rails)).buffer(EDGE - 0.25, join_style=2)
        for g in r1.pieces(rest):
            for t in r1.tiles(g, 400):
                a, b, c, d = t.bounds
                fixed.append(dict(net='#', layers=[0, 1, 2], shape=['r', (a + c) / 2, (b + d) / 2, (c - a) / 2, (d - b) / 2]))
        area = [list(p) for p in s.wire_rails().exterior.coords[:-1]]
        items, nets = [], {}
        for p in pads:
            if p['net']:
                nets.setdefault(p['net'], []).append(p)
        for net, ps in nets.items():
            if net in s.shared[:2]:
                items += [dict(id=f'{net}#{p["id"]}', net=net, kind='drop', pad=p['id'], widths=[0.4, 0.2]) for p in ps]
            else:
                items.append(dict(id=net, net=net, kind='tree', pads=[p['id'] for p in ps], widths=[0.2], thin=[0.2], flat=False))
        far = [(70, -59), (71, -59), (71, -58)]  # no tracks inside
        return dict(W=W, D=D, STEP=0.25, GAP=0.21, EDGE=EDGE + 0.02, VIA=RING, pads=pads, fixed=fixed, zones={n: area for n in s.shared[1::-1]}, inner=far, items=items)  # fmt: skip

    def key(s):
        return s.u.key() + str(abs(hash_of((s.places, [r.bounds for r in s.rails], sorted(s.field.items()), s.type['x'], s.type['y'], s.type['shape']))))

    def route(s, file):
        keep(file, s.key(), solve(s.problem(), 300, f'{s.u.name}_panel.json'))

    def load(s, file):
        kept = json.loads(pathlib.Path(file).read_text(encoding='utf-8'))
        if kept['key'] != s.key():
            sys.exit(f'{file} is older than the panel. Run: python make.py {s.u.name} route')
        name = {'top': 0, 'bottom': 3, 'supply': 2}
        s.lines = [(n, name[t[0]], ('s', *t[1:])) for n, ts in kept['tracks'].items() for t in ts if t[0] != 'via']
        s.vias = [(n, t[1], t[2]) for n, ts in kept['tracks'].items() for t in ts if t[0] == 'via']
        s.fill = []
        for q, net in ((1, 'GND'), (2, s.shared[0])):
            away = [G.Point(x, y).buffer(RING / 2 + 0.2, 4) for n, x, y in s.vias if n != net]
            a = s.wire_rails().difference(join(away)).buffer(-0.1, 2).buffer(0.1, 2)
            s.fill += [(net, q, g) for g in r1.pieces(a) if g.area > 2]

    def shapes(s):
        out = [(net or f'pad {n}', 0, r1.poly(sh), n) for n, net, sh in s.pads()]
        out += [(n, q, r1.poly(sh), 'track') for n, q, sh in s.lines]
        out += [(n, q, G.Point(x, y).buffer(RING / 2, 16), 'via') for n, x, y in s.vias for q in range(4)]
        out += [(n, q, g, f'area {i}') for i, (n, q, g) in enumerate(s.fill)]
        mine = [(s.u.shapes(), k) for k in range(len(s.places))]
        for shapes, k in mine:
            for net, q, g, what in shapes:
                named = net in {n for p in s.u.parts for n in p['nets'].values()} | {n for *_, n in s.u.nest} | set(s.u.ports)
                out.append((s.net(k, net) if named else f'{k + 1}:{net}', q, s.move(k, g), what if what in ('track', 'via') else f'{k + 1}:{what}'))
        return out

    def bites(s):
        out = []
        for k in range(len(s.places)):
            out += [s.spot(k, *p) for p in s.u.bites()]
            out += [s.spot(k, *p) for p in s.u.bites(s.u.cut)] if s.places[k][3] in s.u.short else []
            out += [s.spot(k, s.u.w, s.tail + PITCH * i) for i in (-1, 0, 1)]
        return out

    def holes(s):
        out = {}
        for k in range(len(s.places)):
            for x, y, d in s.u.holes:
                out.setdefault(d, []).append(s.spot(k, x, y))
        out.setdefault(BITE, []).extend(s.bites())
        return out

    def check(s):
        solid = s.solid()
        bad, least = check(s.u.name, s.shapes(), solid.buffer(-EDGE + 0.12, join_style=2), [])
        if solid.geom_type != 'Polygon':
            bad.append('the panel falls apart')
        boxes = []
        for k in range(len(s.places)):
            boxes += [(f'{k + 1}:{p["ref"]}', s.move(k, frame_of(p))) for p in s.u.parts if p['ref'] not in s.stuff.get(s.places[k][3], ())]
        for name, g in boxes:
            a, b, c, d = g.bounds
            if min(a + W / 2, W / 2 - c, b + D / 2, D / 2 - d) < RULE['edge.part'] - 1e-6:
                bad.append(f'{name} is too near to the edge of the panel')
        one = [(p['ref'], frame_of(p, 0.1)) for p in s.u.parts]
        for i, (n, g) in enumerate(one):
            for m, h in one[i + 1 :]:
                if g.intersection(h).area > 1e-6 and {n, m} != {'x'}:
                    bad.append(f'{n} and {m} stand in each other')
        return bad, least

    def parts(s):
        """(name, part, x, y, turn, variant) of all parts that are placed on one panel."""
        yield 'R0', s.type, s.type['x'], s.type['y'], 0, ''
        for k, (_, _, turn, variant) in enumerate(s.places):
            if variant:
                for p in s.u.parts:
                    if p['ref'] not in s.stuff.get(variant, ()):
                        x, y = s.spot(k, p['x'], p['y'])
                        yield f'{p["ref"]}-{k + 1}', p, x, y, (p['turn'] + turn) % 360, variant

    def files(s, out):
        out.mkdir(exist_ok=True)
        r1.OUT = out
        cu = [r1.Gerber(f'Copper,L{i + 1},{n}') for i, n in enumerate(('Top', 'Inr', 'Inr', 'Bot'))]
        mask, back, paste, silk, edge = r1.Gerber('Soldermask,Top', False), r1.Gerber('Soldermask,Bot', False), r1.Gerber('Paste,Top'), r1.Gerber('Legend,Top'), r1.Gerber('Profile,NP')  # fmt: skip

        def pad(sh, q=0, solder=True):
            shape = ('C', 2 * sh[5]) if sh[0] == 's' else ('R', 2 * sh[3], 2 * sh[4])
            cu[q].flash(shape, *sh[1:3])
            (mask if q == 0 else back).flash((shape[0], *(v + 2 * MASK for v in shape[1:])), *sh[1:3])
            if solder:
                paste.flash((shape[0], *(v - 2 * PASTE for v in shape[1:])), *sh[1:3])

        for name, _, sh in s.pads():
            pad(sh, 0, name[0] != 'P')
        drill = {DRILL: [(x, y) for _, x, y in s.vias]}
        for n, q, g in s.fill:
            cu[q].area(g)
        for _, q, sh in s.lines:
            cu[q].line(*sh[1:5], 2 * sh[5])
        for k, (x, y, turn, variant) in enumerate(s.places):
            for name, net, q, sh in s.u.pads():
                sh = s.shape(k, sh)
                if name[0] in 'XZ':  # only copper
                    cu[q].flash(('R', 2 * sh[3], 2 * sh[4]), *sh[1:3])
                else:
                    pad(sh, q, q == 0 and name[0] != 'W')
            for net, q, sh in s.u.lines:
                sh = s.shape(k, sh)
                cu[q].line(*sh[1:5], 2 * sh[5])
            drill[DRILL] += [s.spot(k, a, b) for _, a, b in s.u.vias]
            for q in (1, 2):
                for _, g in s.u.fill[q]:
                    cu[q].area(s.move(k, g))
        for x, y in drill[DRILL]:
            for g in cu:
                g.flash(('C', RING), x, y)
        for m in MARKS:
            cu[0].flash(('C', 1.0), *m)
            mask.flash(('C', 3.0), *m)
        for d, at in s.holes().items():
            drill[d] = at
            for p in at:
                mask.flash(('C', d), *p)
                back.flash(('C', d), *p)
        box = G.box(-W / 2, -D / 2, W / 2, D / 2)
        for ring in [box.exterior, *[g.exterior for g in r1.pieces(box.difference(s.solid()))]]:
            pts = list(ring.coords)
            for a, b in zip(pts, pts[1:]):
                edge.line(*a, *b, 0.1)
        clear = join([r1.poly(sh).buffer(0.25) for *_, sh in s.u.pads()])
        for k in range(len(s.places)):
            for p in s.u.parts:
                if p['ref'][0] in 'UTDH' and p['shape'] != 'S13131':
                    pin = next(iter(r1.c.LAND[p['shape']][0] if p['shape'] in r1.c.LAND else __import__('kit').LAND[p['shape']][0]))
                    x, y, w, h = pin[1:5]
                    for a, b in ((x - w / 2 - 0.35, y), (x, y + h / 2 + 0.35), (x, y - h / 2 - 0.35), (x + w / 2 + 0.35, y)):
                        a, b = r1.c.turned(a, b, p['turn'])
                        a, b = a + p['x'], b + p['y']
                        if 0.4 < a < s.u.w - 0.4 and 0.4 < b < s.u.d - 0.4 and not clear.intersects(G.Point(a, b).buffer(0.15)):
                            silk.flash(('C', 0.3), *s.spot(k, a, b))
                            break
        r1.write_text(silk, f'{s.u.name} PANEL', *s.title, 1.6, 0, 0.2)
        names = {'copper_1_top': cu[0], 'copper_2_ground': cu[1], 'copper_3_supply': cu[2], 'copper_4_bottom': cu[3], 'mask_top': mask, 'mask_bottom': back, 'paste_top': paste, 'legend_top': silk, 'edge': edge}  # fmt: skip
        for n, g in names.items():
            r1.write(f'{n}.gbr', g.text())
        sizes = sorted(drill, key=lambda d: (d != DRILL, d))
        rows = [row for i, d in enumerate(sizes) for row in [f'T{i + 1}', *[f'X{x:.3f}Y{y:.3f}' for x, y in sorted(drill[d])]]]
        note = f'; T1 is plated and covered by the mask, the others are not plated. {BITE} mm: rows of holes where a tab breaks'
        r1.write('holes.drl', '\n'.join(['M48', '; #@! TF.FileFunction,MixedPlating,1,4', note, 'METRIC,TZ', *[f'T{i + 1}C{d:.3f}' for i, d in enumerate(sizes)], '%', 'G05', 'G90', *rows, 'M30']) + '\n')  # fmt: skip
        nets = [(net, n, '1' if n[0] == 'P' else n[-1], *sh[1:3], 'top') for n, net, sh in s.pads() if net]
        for k in range(len(s.places)):
            for name, net, q, sh in s.u.pads():
                if net and name[0] not in 'XZ':
                    ref, pin = name.split('.')
                    nets.append((s.net(k, net), f'{ref}-{k + 1}', pin, *s.shape(k, sh)[1:3], 'top' if q == 0 else 'bottom'))
        table(out / 'netlist.csv', ['net', 'part', 'pin', 'x_mm', 'y_mm', 'side'], sorted([a, b.split('.')[0], c, f'{x:g}', f'{y:g}', z] for a, b, c, x, y, z in nets))  # fmt: skip
        return {d: len(v) for d, v in drill.items()}, sum(len(a.body) for a in cu)

    def picture(s, file):
        """The panel from above, drawn from the same shapes as the Gerber files."""
        from PIL import Image, ImageDraw

        k = 14
        im = Image.new('RGB', (int(W * k), int(D * k)), (246, 246, 244))
        d = ImageDraw.Draw(im)
        P = lambda x, y: ((x + W / 2) * k, (D / 2 - y) * k)  # noqa: E731

        def area(g, col):
            for p in r1.pieces(g):
                for q in r1.simple(p):
                    d.polygon([P(*c) for c in q.exterior.coords], fill=col)

        area(s.solid(), (22, 84, 54))
        for i in range(len(s.places)):
            for _, q, sh in s.u.lines:
                if q == 0:
                    area(r1.poly(s.shape(i, sh)), (44, 128, 82))
            for _, x, y in s.u.vias:
                x, y = s.spot(i, x, y)
                d.ellipse([*P(x - 0.3, y + 0.3), *P(x + 0.3, y - 0.3)], fill=(44, 128, 82))
        for _, q, sh in s.lines:
            if q == 0:
                area(r1.poly(sh), (44, 128, 82))
        for i in range(len(s.places)):
            for name, _, q, sh in s.u.pads():
                if q == 0:
                    area(r1.poly(s.shape(i, sh)), (196, 200, 204))
        for _, _, sh in s.pads():
            area(r1.poly(sh), (196, 200, 204))
        for m in MARKS:
            d.ellipse([*P(m[0] - 0.5, m[1] + 0.5), *P(m[0] + 0.5, m[1] - 0.5)], fill=(236, 226, 190))
        for r, at in s.holes().items():
            for x, y in at:
                d.ellipse([*P(x - r / 2, y + r / 2), *P(x + r / 2, y - r / 2)], fill=(246, 246, 244))
        tone = {'R': (28, 28, 30), 'C': (176, 142, 100), 'H': (220, 90, 80), 'U': (36, 36, 40), 'T': (40, 40, 44), 'Q': (40, 40, 44), 'F': (214, 216, 220), 'D': (44, 44, 48), 'L': (70, 70, 74), 'J': (214, 216, 220)}  # fmt: skip
        kit = __import__('kit')
        for _, p, x, y, turn, _ in s.parts():
            bx, by = kit.LAND[p['shape']][1]
            low = 0.63 if p['shape'] == 'S13131' else 0
            g = A.translate(A.rotate(G.box(-bx / 2, low - by / 2, bx / 2, low + by / 2), turn, origin=(0, 0)), x, y)
            area(g, tone[p['ref'][0]])
            if p['shape'] in ('EYE', '2835'):
                r = 0.9 if p['shape'] == 'EYE' else 1.0
                d.ellipse([*P(x - r, y + r), *P(x + r, y - r)], fill=(120, 150, 190) if p['kind'] != 'LAMP' else (230, 120, 100))
        im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        im.save(file, optimize=True)


def hash_of(x):
    import hashlib

    return int(hashlib.sha256(repr(x).encode()).hexdigest()[:10], 16)


def read(path):
    return list(csv.DictReader(open(path, encoding='utf-8')))


__all__ = ['Panel', 'ELEC', 'STEP', 'read', 'field']
