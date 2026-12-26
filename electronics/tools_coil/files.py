"""Writes the files of a panel: Gerber X2, holes, paste, places of the parts, nets, test field, picture."""

import math

import board as B
import circuit as C
import make as M
import output as O
import shapely
import shapely.geometry as G
from PIL import Image, ImageDraw

W, D = C.W, C.D
PANEL = hasattr(C, 'places')
DOTTED = 'MCU OSC MUX LDO PFET PNP NPN DSS TVS LED AMP NFET ZEN PREV BUCK RS485 ADC REF SCH TVSB BAV'.split()


class Gerber(O.Gerber):
    def __init__(s, what, dark=True):
        super().__init__(what, dark)
        s.head[0] = '%TF.GenerationSoftware,Assembler,tools_coil,1*%'
        s.head[3] = f'%TF.SameCoordinates,{C.NAME}*%'


def silk(cu):
    """A dot at pin 1 or at the cathode, names of the wires. Nothing on bare copper."""
    out = []
    pads = shapely.union_all([M.poly(p[4]).buffer(0.15) for p in cu.pads if p[3] == (0,)])
    for ref, kind, x, y, turn, _ in cu.board.parts:
        if kind in DOTTED:
            land = C.LAND[C.KIND[kind][0]][0]
            pin, u, v, w, h = land[0]
            side = -1 if u < 0 else 1
            u, v = C.turned(u, v + math.copysign(h / 2 + 0.3, v), turn) if abs(v) > 0.1 else C.turned(
                u + side * (w / 2 + 0.3), v, turn
            )
            out.append(G.Point(x + u, y + v).buffer(0.15))
    for text, x, y, size, turn in C.words():
        out.append(O.words(text, x, y, size, turn))
    marks = [G.Point(m).buffer(1.6) for m in C.MARKS]
    ink = shapely.union_all(out).difference(shapely.union_all([pads, *marks]))
    return ink.intersection(cu.shape[0].buffer(-0.15))


def rings(g):
    """Outline and slots as closed lines."""
    return [list(r.coords) for p in M.pieces(g) for r in (p.exterior, *p.interiors)]


def write(cu):
    out = M.OUT
    out.mkdir(parents=True, exist_ok=True)
    save = lambda name, text: (out / name).write_text(text, encoding='utf-8', newline='\n')  # noqa: E731
    layers = [Gerber(k) for k in O.GERBER_KIND]
    mask, under, paste = Gerber('Soldermask,Top', False), Gerber('Soldermask,Bot', False), Gerber('Paste,Top')
    for n, q, g in cu.fill:
        layers[q].area(g)
    for n, ls, sh in cu.draw:
        for q in ls:
            if sh[0] == 'p':
                layers[q].area(G.Polygon(sh[1]))
            elif tuple(sh[1:3]) == tuple(sh[3:5]):
                layers[q].flash(('C', round(2 * sh[5], 4)), sh[1], sh[2])
            else:
                layers[q].line(*sh[1:5], 2 * sh[5])
    for x, y in cu.ties:
        for g in layers:
            g.flash(('C', C.VIA[1]), x, y)
    for ref, pin, net, ls, sh in cu.pads:
        if sh[0] == 'p':
            layers[0].area(G.Polygon(sh[1]))
            mask.area(G.Polygon(sh[1]).buffer(0.05))
            paste.area(G.Polygon(sh[1]).buffer(-0.02))
            continue
        shape = ('R', round(2 * sh[3], 4), round(2 * sh[4], 4)) if sh[0] == 'r' else ('C', 2 * sh[5])
        larger = (shape[0], *(round(v + 0.1, 4) for v in shape[1:]))
        layers[ls[0]].flash(shape, sh[1], sh[2])
        (mask if ls[0] == 0 else under).flash(larger, sh[1], sh[2])
        if ref.startswith('TP') or ls[0] != 0:
            continue
        w, h = shape[1:]
        nx, ny = (max(1, round(v / 1.6)) if w * h > 5 else 1 for v in (w, h))
        k = 0.8 if nx * ny > 1 else 1.0  # windows of paste cover about two thirds of a large pad
        for i in range(nx):
            for j in range(ny):
                a, b = (round(v / n * k - (0.0 if k < 1 else 0.04), 4) for v, n in ((w, nx), (h, ny)))
                paste.flash(('R', a, b), sh[1] + w * ((i + 0.5) / nx - 0.5), sh[2] + h * ((j + 0.5) / ny - 0.5))
    for m in C.MARKS:
        layers[0].flash(('C', 1.0), *m)
        mask.flash(('C', 3.0), *m)
    legend, edge = Gerber('Legend,Top'), Gerber('Profile,NP')
    ink = silk(cu)
    legend.area(ink)
    for ring in rings(cu.shape[0]):
        for a, b in zip(ring, ring[1:]):
            edge.line(*a, *b, 0.1)
    for name, g in zip(O.NAMES, layers):
        save(f'{name}.gbr', g.text())
    for name, g in (
        ('mask_top', mask), ('mask_bottom', under), ('paste_top', paste), ('legend_top', legend), ('edge', edge)
    ):  # fmt: skip
        save(f'{name}.gbr', g.text())
    holes = sorted({(round(x, 4), round(y, 4)) for x, y, _ in cu.vias} | set(cu.ties))
    plain = [(C.HOLE[0], C.HOLES)] if C.HOLES else []
    plain += [(0.6, cu.shape[2])] if PANEL else []
    for name, plated, tools in (('holes', True, [(C.VIA[0], holes)]), ('holes_plain', False, plain)):
        text = ['M48', f'; #@! TF.FileFunction,{"Plated,1,4,PTH" if plated else "NonPlated,1,4,NPTH"}']
        text += ['; all holes are plated and covered by the mask'] if plated else []
        text += ['METRIC,TZ'] + [f'T{i + 1}C{d:.3f}' for i, (d, _) in enumerate(tools)] + ['%', 'G05', 'G90']
        for i, (_, hs) in enumerate(tools):
            text += [f'T{i + 1}', *[f'X{x:.3f}Y{y:.3f}' for x, y in hs]]
        save(f'{name}.drl', '\n'.join([*text, 'M30']) + '\n')
    seat = {
        k: (m, load, M.LANES[k] if m == 'N21' else lane + 1)
        for (m, load), (a, b) in M.LOADS.items()
        for lane, k in enumerate(a + b)
    }
    rows = [
        (*seat[kind], ref, kind, C.KIND[kind][1], round(x, 3), round(y, 3), turn % 360, C.LAND[C.KIND[kind][0]][3])
        for ref, kind, x, y, turn, _ in cu.board.parts
        if kind in seat
    ]
    head = ('machine', 'load', 'lane', 'part', 'kind', 'value', 'x_mm', 'y_mm', 'turn_deg', 'high_mm')
    order = lambda r: (r[0], r[1], r[9], str(r[2]), int(r[3].split('_')[-1]) if PANEL else 0, r[3])  # noqa: E731
    O.table(out / 'place.csv', head, sorted(rows, key=order))

    def middle(sh):
        return sh[1:3] if sh[0] != 'p' else G.Polygon(sh[1]).centroid.coords[0]

    nets = [(net, ref, pin, *(round(v, 3) for v in middle(sh))) for ref, pin, net, ls, sh in cu.pads if net]
    O.table(out / 'netlist.csv', ('net', 'part', 'pin', 'x_mm', 'y_mm'), sorted(nets))
    fields = C.field()
    O.table(
        M.HOME / 'field.csv',
        ('pad', 'net', 'what', 'x_mm', 'y_mm'),
        [(n, fields.get(n, ''), C.meaning(fields.get(n, '')), *(round(v, 3) for v in C.pad_place(n))) for n in range(1, 65)],
    )
    if PANEL:
        head = ('piece', 'x_mm', 'y_mm', 'turn_deg')
        O.table(M.HOME / 'places.csv', head, [(i, *p) for i, p in enumerate(C.places(), 1)])
    picture(cu, ink)


BODY = {'LED': (206, 232, 196), 'WIRE': (236, 236, 230), 'CAP': (196, 152, 96), 'IND': (70, 70, 74), 'PTC': (52, 96, 64)}


def picture(cu, ink, z=20, big=2):
    """The finished panel from above, calculated from the same shapes as the files."""
    im = Image.new('RGB', (int(W * z), int(D * z)), (250, 250, 250))
    d = ImageDraw.Draw(im)

    def draw(g, colour):
        for p in O.simple(g):
            d.polygon([((x + W / 2) * z, (D / 2 - y) * z) for x, y in p.exterior.coords], fill=colour)

    draw(cu.shape[0], (18, 74, 52))
    for n, q, g in cu.fill:
        if q == 0:
            draw(g, (24, 92, 64))
    for n, ls, sh in cu.draw:
        if 0 in ls:
            draw(M.poly(sh), (34, 116, 80))
    for x, y, *_ in [*cu.vias, *cu.ties]:
        draw(G.Point(x, y).buffer(0.3), (34, 116, 80))
        draw(G.Point(x, y).buffer(0.11), (14, 58, 40))
    for m in C.MARKS:
        draw(G.Point(m).buffer(1.5), (120, 104, 60))
        draw(G.Point(m).buffer(0.5), (212, 214, 216))
    for h in C.HOLES:
        draw(G.Point(h).buffer(C.HOLE[0] / 2), (250, 250, 250))
    for h in cu.shape[2]:
        draw(G.Point(h).buffer(0.3), (250, 250, 250))
    draw(ink, (236, 238, 236))
    for ref, pin, net, ls, sh in cu.pads:
        if ls == (0,):
            draw(M.poly(sh), (206, 172, 86) if ref.startswith('TP') else (204, 208, 212))
    for ref, kind, x, y, turn, _ in cu.board.parts:
        land = C.KIND[kind][0]
        pads, w, h, high = C.LAND[land]
        if hasattr(C, 'draw') and C.draw(kind, x, y, turn, draw):
            continue
        core = B.CORE.get(land, (w, h))
        for pin, u, v, pw, ph in pads if land in B.CORE else ():
            u1, v1 = (0, v) if abs(u) > abs(v) or land != 'LQFP48' else (u, 0)
            k = min(1.0, (w / 2) / max(abs(u), 1e-6)) if u1 == 0 else 1.0
            a, b = C.turned(u * k, v if u1 == 0 else math.copysign(min(abs(v), h / 2), v), turn)
            e, f = C.turned(u1, v1, turn)
            lead = 0.11 if land in ('TSSOP20', 'TSSOP16', 'LQFP48') else 0.2
            draw(G.LineString([(x + a, y + b), (x + e, y + f)]).buffer(lead, cap_style=2), (168, 172, 178))
        a, b = core if turn % 180 == 0 else core[::-1]
        plain = land in ('0603', '0805', '1206', '1812')
        grey = (28, 28, 32) if kind[0] == 'R' else (168, 132, 92) if kind[0] == 'C' else (44, 44, 48)
        colour = BODY.get(kind, grey)
        if plain:
            draw(G.box(x - a / 2, y - b / 2, x + a / 2, y + b / 2), (206, 210, 214))
            a, b = (a * 0.72, b) if turn % 180 == 0 else (a, b * 0.72)
        dy = 0.25 if kind == 'WIRE' else 0.0
        u, v = C.turned(0, dy, turn)
        x, y = x + u, y + v
        draw(G.box(x - a / 2, y - b / 2, x + a / 2, y + b / 2), colour)
        if kind == 'WIRE':
            for i in (-3, 0, 3):
                u, v = C.turned(i, -3.0, turn)
                draw(G.Point(x + u, y + v).buffer(0.9), (60, 60, 60))
        elif len(pads) > 2 and not plain:
            u, v = C.turned(-core[0] / 2 + 0.45, core[1] / 2 - 0.45, turn)
            draw(G.Point(x + u, y + v).buffer(0.16), (130, 130, 136))
    im = im.resize((im.width // big, im.height // big), Image.LANCZOS)
    im.quantize(128).save(M.HOME / 'board.png', optimize=True)
