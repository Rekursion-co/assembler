"""Writes the files of the board: Gerber X2, holes, paste, places of the parts, nets, test field, picture."""

import csv
import math

import circuit as C
import make as M
import shapely.geometry as G
from PIL import Image, ImageDraw
from shapely.ops import unary_union as join

W, D = C.W, C.D
NAMES = ('copper_1_top', 'copper_2_ground', 'copper_3_supply', 'copper_4_bottom')
GERBER_KIND = ('Copper,L1,Top', 'Copper,L2,Inr', 'Copper,L3,Inr', 'Copper,L4,Bot')
LABELS = {
    'X1': 'NET',
    'X2': 'ENC 1',
    'X3': 'ENC 2',
    'X4': 'ENC 3',
    'X5': 'ENC 4',
    'X6': 'SUPPLY',
    'X7': 'MOTOR 1',
    'X8': 'MOTOR 2',
    'X9': 'MOTOR 3',
    'X10': 'MOTOR 4',
}


def num(v):
    return str(int(round(v * 1e6)))


class Gerber:
    def __init__(s, what, dark=True):
        s.head = [
            '%TF.GenerationSoftware,Assembler,tools_d4,1*%',
            f'%TF.FileFunction,{what}*%',
            f'%TF.FilePolarity,{"Positive" if dark else "Negative"}*%',
            '%TF.SameCoordinates,D4*%',
            '%FSLAX46Y46*%',
            '%MOMM*%',
            '%LPD*%',
            'G01*',
        ]
        s.tools, s.body, s.now = {}, [], None

    def tool(s, shape):
        if shape not in s.tools:
            s.tools[shape] = 10 + len(s.tools)
        if s.now != shape:
            s.body.append(f'D{s.tools[shape]}*')
            s.now = shape

    def flash(s, shape, x, y):
        s.tool(shape)
        s.body.append(f'X{num(x)}Y{num(y)}D03*')

    def line(s, x0, y0, x1, y1, w):
        s.tool(('C', round(w, 4)))
        s.body += [f'X{num(x0)}Y{num(y0)}D02*', f'X{num(x1)}Y{num(y1)}D01*']

    def area(s, g):
        """An area with holes becomes simple pieces without holes, so that nothing depends on the order."""
        for piece in simple(g):
            pts = list(piece.exterior.coords)
            s.body += ['G36*', f'X{num(pts[0][0])}Y{num(pts[0][1])}D02*'] + [
                f'X{num(x)}Y{num(y)}D01*' for x, y in pts[1:]
            ] + ['G37*']

    def text(s):
        ad = [f'%ADD{n}{k[0]},{"X".join(f"{v:.4f}" for v in k[1:])}*%' for k, n in s.tools.items()]
        return '\n'.join(s.head[:6] + ad + s.head[6:] + s.body + ['M02*']) + '\n'


def simple(g):
    if g.is_empty:
        return []
    if g.geom_type != 'Polygon':
        return [p for h in g.geoms if h.geom_type in ('Polygon', 'MultiPolygon') for p in simple(h)]
    if not g.interiors:
        return [g]
    x = g.interiors[len(g.interiors) // 2].centroid.x  # cut through the middle of a hole. The halves overlap by a hair
    a, b, c, d = g.bounds
    return simple(g.intersection(G.box(a - 1, b - 1, x + 0.002, d + 1))) + simple(
        g.intersection(G.box(x - 0.002, b - 1, c + 1, d + 1))
    )


def words(text, x, y, size, turn=0):
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    t = TextPath((0, 0), text, size=size, prop=FontProperties(family='DejaVu Sans', weight='bold'))
    shapes = [G.Polygon(p) for p in t.to_polygons() if len(p) > 3]
    out = G.Polygon()
    for p in sorted(shapes, key=lambda p: -p.area):
        out = out.symmetric_difference(p.buffer(0))
    a, b, c, d = out.bounds
    from shapely.affinity import rotate, translate

    return translate(rotate(translate(out, -(a + c) / 2, -(b + d) / 2), turn, origin=(0, 0)), x, y)


DOTTED = 'MCU ESC DRV AMP RX BUCK ROM LDO LAN FET SS TVS58 TVS28 DS LED CAN XTAL NMOS PNP NPN'.split()


def silk(cu):
    """A dot at pin 1 or at the cathode, names at the plugs. Nothing on bare copper."""
    out, pads = [], join([M.poly(p[4]).buffer(0.15) for p in cu.pads])
    for ref, kind, x, y, turn, _ in cu.board.parts:
        land = C.LAND[C.KIND[kind][0]]
        if kind in DOTTED:
            pin, u, v, w, h = land[0][0] if kind != 'CAN' else land[0][1]  # the dot of a capacitor stands at plus
            side = -1 if u < 0 else 1
            u, v = C.turned(u + side * (w / 2 + 0.45), v, turn)
            out.append(G.Point(x + u, y + v).buffer(0.22))
        elif kind == 'PLUG':
            a, b = C.turned(-5.75, 5.55, turn)  # beside pin 1, outside the socket
            out.append(G.Point(x + a, y + b).buffer(0.3))
            # the name stands where the finished board shows it
            a, b = (1.9, -11.3) if turn else (-1.3, 7.1) if y < 0 else (0.0, -7.5)
            out.append(words(LABELS[ref], x + a, y + b, 1.3 if turn else 1.7))
    out.append(words('STEP DRIVE D4', -8.0, -14.0, 3.0))
    out.append(words('48 V  4 AXES  NOT TESTED', -8.0, -17.5, 1.8))
    marks = [G.Point(m).buffer(1.6) for m in C.MARKS]
    return join(out).difference(join([pads, *marks]))


def table(path, head, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def write(cu, loads):
    out = M.OUT
    out.mkdir(parents=True, exist_ok=True)
    save = lambda name, text: (out / name).write_text(text, encoding='utf-8', newline='\n')  # noqa: E731
    layers = [Gerber(k) for k in GERBER_KIND]
    mask, under, paste = Gerber('Soldermask,Top', False), Gerber('Soldermask,Bot', False), Gerber('Paste,Top')
    for n, q, g in cu.fill:
        layers[q].area(g)
    for n, ls, sh in cu.draw:
        for q in ls:
            if sh[0] == 'p':
                layers[q].area(G.Polygon(sh[1]))
            elif tuple(sh[1:3]) == tuple(sh[3:5]):
                layers[q].flash(('C', 2 * sh[5]), sh[1], sh[2])
            else:
                layers[q].line(*sh[1:5], 2 * sh[5])
    for x, y in cu.ties:
        for g in layers:
            g.flash(('C', C.VIA[1]), x, y)
    for ref, pin, net, ls, sh in cu.pads:
        shape = ('R', round(2 * sh[3], 4), round(2 * sh[4], 4)) if sh[0] == 'r' else ('C', 2 * sh[5])
        layers[0].flash(shape, sh[1], sh[2])
        mask.flash((shape[0], *(round(v + 0.1, 4) for v in shape[1:])), sh[1], sh[2])
        if ref.startswith('TP'):
            continue
        w, h = shape[1:]
        nx, ny = max(1, round(w / 1.6)) if w * h > 9 else 1, max(1, round(h / 1.6)) if w * h > 9 else 1
        k = 0.72 if nx * ny > 1 else 1.0  # windows of paste cover about half of a large pad
        for i in range(nx):
            for j in range(ny):
                paste.flash(
                    (
                        'R',
                        round(w / nx * k - (0.0 if k < 1 else 0.04), 4),
                        round(h / ny * k - (0.0 if k < 1 else 0.04), 4),
                    ),
                    sh[1] + w * ((i + 0.5) / nx - 0.5),
                    sh[2] + h * ((j + 0.5) / ny - 0.5),
                )
    for m in C.MARKS:
        layers[0].flash(('C', 1.0), *m)
        mask.flash(('C', 3.0), *m)
    legend, edge = Gerber('Legend,Top'), Gerber('Profile,NP')
    ink = silk(cu)
    legend.area(ink)
    corners = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2), (-W / 2, -D / 2)]
    for a, b in zip(corners, corners[1:]):
        edge.line(*a, *b, 0.1)
    for name, g in zip(NAMES, layers):
        save(f'{name}.gbr', g.text())
    for name, g in (
        ('mask_top', mask), ('mask_bottom', under), ('paste_top', paste), ('legend_top', legend), ('edge', edge)
    ):
        save(f'{name}.gbr', g.text())
    holes = sorted({(round(x, 4), round(y, 4)) for x, y, _ in cu.vias} | set(cu.ties))
    save(
        'holes.drl',
        '\n'.join(
            [
                'M48',
                '; #@! TF.FileFunction,Plated,1,4,PTH',
                '; all holes are plated and covered by the mask',
                'METRIC,TZ',
                f'T1C{C.VIA[0]:.3f}',
                '%',
                'G05',
                'G90',
                'T1',
                *[f'X{x:.3f}Y{y:.3f}' for x, y in holes],
                'M30',
            ]
        ) + '\n',
    )
    save(
        'holes_plain.drl',
        '\n'.join(
            [
                'M48',
                '; #@! TF.FileFunction,NonPlated,1,4,NPTH',
                'METRIC,TZ',
                f'T1C{C.HOLE[0]:.3f}',
                '%',
                'G05',
                'G90',
                'T1',
                *[f'X{x:.3f}Y{y:.3f}' for x, y in C.HOLES],
                'M30',
            ]
        ) + '\n',
    )
    seat = {
        k: (m, load, M.LANES[k] if m == 'N21' else lane + 1)
        for (m, load), (a, b) in loads.items()
        for lane, k in enumerate(a + b)
    }
    rows = [
        (*seat[kind], ref, kind, C.KIND[kind][1], round(x, 3), round(y, 3), turn % 360, C.LAND[C.KIND[kind][0]][3])
        for ref, kind, x, y, turn, _ in cu.board.parts
    ]
    table(
        out / 'place.csv',
        ('machine', 'load', 'lane', 'part', 'kind', 'value', 'x_mm', 'y_mm', 'turn_deg', 'high_mm'),
        sorted(rows, key=lambda r: (r[0], r[1], r[9], str(r[2]), r[3])),
    )
    nets = [(net, ref, pin, round(sh[1], 3), round(sh[2], 3)) for ref, pin, net, ls, sh in cu.pads if net]
    table(out / 'netlist.csv', ('net', 'part', 'pin', 'x_mm', 'y_mm'), sorted(nets))
    table(
        M.HOME / 'field.csv',
        ('pad', 'net', 'what', 'x_mm', 'y_mm'),
        [
            (n, cu.board.field.get(n, ''), meaning(cu.board.field.get(n, '')), *(round(v, 3) for v in C.pad_place(n)))
            for n in range(1, 65)
        ],
    )
    picture(cu, ink)


def meaning(net):
    if not net:
        return 'empty: RS485 on other boards'
    motor = {'A': 'A', 'B': 'B'}
    if net[:2] == 'PH':
        return f'motor {net[2]}, phase {motor[net[3]]}{"+" if net[4] == "P" else "-"}'
    if net[0] == 'Q' and len(net) == 4:
        return f'motor {net[1]}, encoder {net[2]}{"+" if net[3] == "P" else "-"}'
    if net[:2] == 'BR':
        return f'motor {net[2]}, brake minus: 0 V when the brake is open'
    if net[:2] == 'HM':
        return f'motor {net[2]}, home switch: 24 V when it is pressed'
    fixed = {
        'CLAMP': 'braking resistor, lower end',
        'GND': '0 V',
        '48V': 'supply of the motors, behind the fuse',
        '24VE': '24 V, electronics',
        '24VS': '24 V that a stop switches off: brakes and sensors',
    }
    fixed.update(
        {
            '12V': 'gate drivers, 12.6 V',
            '5V': 'encoders',
            '3V3': 'logic',
            'NRST': 'reset, low',
            'SWDIO': 'program',
            'SWCLK': 'program',
            'TYPE': 'type of the board: 10 k to 0 V',
        }
    )
    fixed.update(
        {
            'LTB': 'network out, transmit +, through 1 k',
            'LRB': 'network out, receive +, through 1 k',
            'LRA': 'network in, receive -, through 1 k',
            'LTA': 'network in, transmit -, through 1 k',
        }
    )
    return fixed[net]


BODY = {
    'MCU': (38, 38, 42),
    'ESC': (38, 38, 42),
    'PLUG': (24, 24, 28),
    'CAN': (196, 200, 206),
    'COIL': (70, 70, 74),
    'LAN': (52, 52, 56),
    'SHUNT': (30, 32, 36),
    'FUSE': (226, 222, 206),
    'PTC': (52, 96, 64),
    'BEAD': (90, 90, 96),
    'LED': (206, 232, 196),
    'NTC': (60, 60, 60),
    'XTAL': (190, 192, 196),
    'C10U': (168, 132, 92),
    'C1U': (168, 132, 92),
    'C100N': (168, 132, 92),
    'C18P': (188, 160, 120),
    'C470P': (188, 160, 120),
}


def picture(cu, ink, z=20, big=2):
    """The finished board from above, calculated from the same shapes as the files."""
    im = Image.new('RGB', (W_PX := int(W * z), int(D * z)), (18, 74, 52))
    d = ImageDraw.Draw(im)
    at = lambda x, y: ((x + W / 2) * z, (D / 2 - y) * z)  # noqa: E731

    def draw(g, colour):
        for p in simple(g):
            d.polygon([at(*c) for c in p.exterior.coords], fill=colour)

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
        draw(G.Point(h).buffer(C.HOLE[0] / 2), (244, 244, 244))
    draw(ink, (236, 238, 236))
    for ref, pin, net, ls, sh in cu.pads:
        draw(M.poly(sh), (206, 172, 86) if ref.startswith('TP') else (204, 208, 212))
    for ref, kind, x, y, turn, _ in cu.board.parts:
        pads, w, h, high = C.LAND[C.KIND[kind][0]]
        core = {
            'SOT23': (1.3, 2.9),
            'SOP8': (3.9, 4.9),
            'ESOP8': (3.9, 4.9),
            'TSSOP14': (4.4, 5.0),
            'TSSOP16': (4.4, 5.0),
            'SOT223': (3.5, 6.5),
            'LQFP100': (14.0, 14.0),
            'SOD123': (2.7, 1.6),
            'SMA': (4.3, 2.6),
            'SMB': (4.5, 3.6),
            'PDFN33': (3.1, 3.1),
            'LAN4532': (3.2, 3.2),
        }.get(C.KIND[kind][0], (w, h))
        a, b = core if turn % 180 == 0 else core[::-1]
        if core != (w, h) and kind not in ('LAN', 'FET'):  # the leads
            for pin, u, v, pw, ph in pads:
                if pin == '9' and kind == 'BUCK':
                    continue
                reach = (abs(u) < w / 2 and w / 2 or w / 2, abs(v))
                u0, v0 = C.turned(
                    math.copysign(min(reach[0], abs(u) + 0.2), u) if abs(u) > abs(v) or kind != 'MCU' else u,
                    v if abs(u) > abs(v) or kind != 'MCU' else math.copysign(min(h / 2, abs(v) + 0.2), v),
                    turn,
                )
                u1, v1 = C.turned(
                    0 if abs(u) > abs(v) or kind != 'MCU' else u, v if abs(u) > abs(v) or kind != 'MCU' else 0, turn
                )
                lead = 0.11 if kind in ('MCU', 'RX', 'AMP') else 0.2
                draw(G.LineString([(x + u0, y + v0), (x + u1, y + v1)]).buffer(lead, cap_style=2), (168, 172, 178))
        colour = BODY.get(kind, (44, 44, 48))
        if kind == 'CAN':
            draw(G.box(x - 5.15, y - 5.15, x + 5.15, y + 5.15), (40, 40, 44))
            draw(G.Point(x, y).buffer(5.0), colour)
            u, v = C.turned(-3.6, 0, turn)
            draw(
                G.Point(x, y).buffer(5.0).intersection(
                    G.box(
                        x + u - 1.4 if turn % 180 == 0 else x - 5,
                        y + v - 1.4 if turn % 180 else y - 5,
                        x + u + 1.4 if turn % 180 == 0 else x + 5,
                        y + v + 1.4 if turn % 180 else y + 5,
                    )
                ),
                (60, 60, 66),
            )
        elif kind == 'PLUG':
            # noqa: E731
            box = lambda a, b, c, e: G.Polygon(
                [
                    (x + p[0], y + p[1])
                    for p in (C.turned(a, b, turn), C.turned(c, b, turn), C.turned(c, e, turn), C.turned(a, e, turn))
                ]
            )
            draw(box(-8.0, -5.0, 8.0, 5.0), colour)
            for i in range(4):
                for v in (-1.5, 1.5):
                    draw(box(-4.5 + 3 * i - 1.15, v - 1.15, -4.5 + 3 * i + 1.15, v + 1.15), (58, 58, 64))
                    draw(box(-4.5 + 3 * i - 0.32, v - 0.32, -4.5 + 3 * i + 0.32, v + 0.32), (214, 196, 140))
        elif core == (w, h) and len(pads) == 2 and kind not in ('COIL',):
            draw(G.box(x - a / 2, y - b / 2, x + a / 2, y + b / 2), (206, 210, 214))
            c = 0.72 if turn % 180 == 0 else 1.0
            draw(
                G.box(
                    x - a / 2 * c,
                    y - b / 2 * (0.72 if c == 1.0 else 1.0),
                    x + a / 2 * c,
                    y + b / 2 * (0.72 if c == 1.0 else 1.0),
                ),
                (28, 28, 32) if kind[0] == 'R' else colour,
            )
        else:
            draw(G.box(x - a / 2, y - b / 2, x + a / 2, y + b / 2), colour)
            if len(pads) > 2:
                u, v = C.turned(-core[0] / 2 + 0.5, core[1] / 2 - 0.5, turn)
                draw(G.Point(x + u, y + v).buffer(0.18), (120, 120, 126))
    assert W_PX
    im.resize((im.width // big, im.height // big), Image.LANCZOS).quantize(128).save(
        M.HOME / 'board.png', optimize=True
    )
