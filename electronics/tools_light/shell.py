"""Draws the printed parts of T1 and G1 and checks them against the light, the boards and each other.

Run with the Python of FreeCAD: "C:/Program Files/FreeCAD 26.3/bin/python.exe" shell.py
Writes electronics/T1/parts/*.step, electronics/G1/parts/cap.step and shell.csv in both folders. Frame of the boards: mm from the
rear left corner, z from the bottom of the board. Everything is printed in black PETG with layers of 0.1 mm.
"""

import FreeCAD  # isort: skip  comes first: its start removes names such as pathlib from here
import csv
import math
import pathlib
import sys

import numpy as np
import Part
import TechDraw

V = FreeCAD.Vector

ELEC = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ELEC / 'T1'))
import optics as o  # noqa: E402

BOARD = 2.0  # mm: top of the board
FLOOR = 4.3  # the highest part under the optics is the coil with 2.0 mm
Z = V(0, 0, 1)
SCREWS = [(3.5, 3.5), (40.5, 21.5)]
PINS = {'P': [(13.0, 11.5), (13.0, 23.6)], 'L': [(25.3, 23.2), (34.5, 16.6)], 'M': [(31.2, 5.6), (42.6, 14.9)]}
MIRROR = {'T30': -5.9, 'T25': -5.9, 'T60': -4.8, 'T100': -4.0}  # mm along the pixels: where the second mirror has its middle
E = V(math.cos(math.radians(-22)), math.sin(math.radians(-22)), 0)  # along the pixels
P = V(-E.y, E.x, 0)  # across them, towards the lens
CHIP = V(o.CHIP[0], o.CHIP[1], 0)


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def slab(origin, a, b, c, la, lb, lc):
    """Box along three directions: from origin + la[0] a to origin + la[1] a and so on."""
    pts = [origin + a * la[i] + b * lb[k] + c * lc[0] for i, k in ((0, 0), (1, 0), (1, 1), (0, 1))]
    return Part.Face(Part.makePolygon([*pts, pts[0]])).extrude(c * (lc[1] - lc[0]))


def plate(pts, z0, z1):
    pts = [V(x, y, z0) for x, y in pts]
    return Part.Face(Part.makePolygon([*pts, pts[0]])).extrude(V(0, 0, z1 - z0))


def hull(pts):
    """Corners of the smallest round-about line around points, anticlockwise."""
    pts = sorted(set((round(x, 4), round(y, 4)) for x, y in pts))

    def half(ps):
        out = []
        for p in ps:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]):  # fmt: skip
                out.pop()
            out.append(p)
        return out[:-1]

    return half(pts) + half(pts[::-1])


def ring(x, y, r, n=16):
    return [(x + r * math.cos(k * math.tau / n), y + r * math.sin(k * math.tau / n)) for k in range(n)]


def feet(names):
    """Posts of 2.1 mm down to the board, and pins that press into its holes of 1.5 mm."""
    out = []
    for x, y in names:
        out.append(Part.makeCylinder(1.05, FLOOR - BOARD + 0.6, V(x, y, BOARD)))
        out.append(Part.makeCylinder(0.77, 2.0, V(x, y, 0.2)))
    return out


def tube(r, a, b, axis):
    return Part.makeCylinder(r, (b - a).Length, a, axis)


def crush(centre, axis, side, r=3.05, long=1.6):
    """Three ribs of 0.12 mm in the seat of a lens."""
    out = []
    for k in range(3):
        a = math.radians(90 + 120 * k)
        d = side * math.cos(a) + Z * math.sin(a)
        out.append(tube(0.35, centre + d * (r + 0.23) - axis * long / 2, centre + d * (r + 0.23) + axis * long / 2, axis))
    return out


def projector(ly):
    """Block P: slit above the lamp, first mirror, opening, first lens."""
    x, y = o.BEAM_X, o.LED_Y
    body = box(7.5, 18.5, 1.2, 10.5, FLOOR, 12.8).fuse([box(8.6, 17.4, 1.2, 23.9, FLOOR, 12.6), box(9.6, 16.4, 2.2, 8.8, BOARD, FLOOR), *feet(PINS['P'])])  # fmt: skip
    m = V(x, y, o.BEAM_Z)
    up, back, ex = V(0, 1, 1) / 2**0.5, V(0, -1, 1) / 2**0.5, V(1, 0, 0)
    wall = ly - o.LENS['thick'] / 2 + 0.02
    cut = [
        box(x - 2.3, x + 2.3, y - 1.8, y + 1.8, BOARD - 1, 3.2),  # room of the lamp
        box(x - 3.05, x + 3.05, 1.0, 8.0, 3.22, 3.38),  # the foil slides in from behind
        box(x - 1.4, x + 1.4, y - 1.4, y + 1.4, 3.0, o.BEAM_Z),
        slab(m, ex, up, back, (-4.55, 4.55), (-4.55, 14), (0, 1.06)),  # the mirror slides in from above
        box(x - 1.7, x + 1.7, y - 2.4, wall - 0.9, o.BEAM_Z - 2.7, o.BEAM_Z + 2.7),
        box(x - o.STOP1[0] / 2, x + o.STOP1[0] / 2, wall - 1.0, wall + 0.1, o.BEAM_Z - o.STOP1[1] / 2, o.BEAM_Z + o.STOP1[1] / 2),
        tube(3.17, V(x, wall, o.BEAM_Z), V(x, 26, o.BEAM_Z), V(0, 1, 0)),
    ]
    body = body.cut(cut).fuse(crush(V(x, ly, o.BEAM_Z), V(0, 1, 0), V(1, 0, 0), 3.05)).common(box(0, 44, 0, 23.9, 0, 20).fuse(box(0, 44, 0, 25, 0, 2)))
    return body.removeSplitter()


def foot(c, axis, more):
    """Floor of block L between its two pins."""
    side = V(-axis.y, axis.x, 0)
    ends = [c + axis * a + side * s for a in (-2.1 - more, 1.0 + more) for s in (-3.0 - more, 3.0 + more)]
    return plate(hull([*[(p.x, p.y) for p in ends], *[q for p in PINS['L'] for q in ring(*p, 1.5 + more)]]), FLOOR - more, 5.4 + more)


def receiver(x, y, turn):
    """Block L: opening and second lens."""
    a = math.radians(turn)
    axis, side = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
    c = V(x, y, o.BEAM_Z)
    wall = c - axis * (o.LENS['thick'] / 2 - 0.02)
    barrel = tube(4.1, wall - axis * 0.9, c + axis * 1.0, axis).common(box(0, 44, 0, 25, FLOOR, 13))
    body = barrel.fuse([foot(c, axis, 0.0), *feet(PINS['L'])])
    body = body.cut([tube(3.17, wall, c + axis * 3, axis).common(box(0, 60, -20, 60, 0, 30)), Part.makeCone(o.STOP2 / 2 + 1.0, o.STOP2 / 2, 1.0, wall - axis, axis), tube(o.STOP2 / 2, wall - axis, wall + axis, axis)])
    body = body.fuse([r.common(barrel) for r in crush(c, axis, side)])
    return body.common(box(0, 44, 0, 23.9, 0, 20).fuse(box(0, 44, 0, 25, 0, 2))).removeSplitter()


def catcher(name, lens):
    """Block M: second mirror and the shaft down to the image chip."""
    e0 = MIRROR[name]
    m = CHIP + E * e0 + Z * o.BEAM_Z
    up, back = (P + Z) / 2**0.5, (Z - P) / 2**0.5
    at = lambda e, p: ((CHIP + E * e + P * p).x, (CHIP + E * e + P * p).y)  # noqa: E731
    body = slab(CHIP, E, P, Z, (e0 - 5.6, e0 + 5.6), (-4.4, 3.3), (FLOOR, 12.4))
    body = body.fuse([
        slab(CHIP, E, P, Z, (e0 + 4, 5.6), (-2.9, 2.95), (FLOOR, 7.6)),
        slab(CHIP, E, P, Z, (-5.6, 5.6), (-1.7, 2.95), (BOARD, FLOOR + 0.2)).common(box(32.4, 43.4, 6.2, 13.8, 0, 9)),
        *[plate(hull([*ring(*p, 1.5), at(*q), at(*r)]), FLOOR, 6.6) for p, q, r in ((PINS['M'][0], (e0 - 1, -4), (e0 + 4, -4)), (PINS['M'][1], (1, 2.5), (5, 2.5)))],
        *feet(PINS['M']),
    ])  # fmt: skip
    way = [(e0 - 4.4, 6.2), (e0 + 4.4, 6.2), (4.6, 3.0), (4.6, 1.9), (-4.6, 1.9), (-4.6, 3.0), (e0 - 4.4, 9.8), (e0 + 4.4, 9.8)]
    face = [CHIP + E * e + Z * z - P * 1.9 for e, z in hull(way)]
    body = body.cut([
        Part.Face(Part.makePolygon([*face, face[0]])).extrude(P * 3.8),
        slab(CHIP, E, P, Z, (-4.75, 4.75), (-0.8, 2.05), (BOARD - 1, 3.0)),
        slab(CHIP, E, P, Z, (e0 - 4.4, e0 + 4.4), (0, 12), (5.6, 10.4)),
        slab(CHIP, E, P, Z, (e0 - 9, e0 + 4.4), (0.9, 12), (5.6, 10.4)),
        slab(m, E, up, back, (-4.55, 4.55), (-4.55, 14), (0, 1.06)),
        foot(*lens, 0.3),
        tube(4.6, lens[0] - lens[1] * 3.4, lens[0] + lens[1] * 1.4, lens[1]),
    ])  # fmt: skip
    body = body.common(box(0, 42.8, 1.2, 23.9, 0, 20))
    return max(body.Solids, key=lambda s: s.Volume).removeSplitter()


def cover():
    outer = box(0, 44, 0, 25, BOARD, 18.0)
    inner = box(1.0, 43.0, 1.0, 24.0, BOARD, 16.8)
    posts = [Part.makeCylinder(3.0, 16.0, V(x, y, BOARD)) for x, y in SCREWS]
    sleeves = [Part.makeCylinder(2.12, 1.5, V(x, y, 0.5)) for x, y in SCREWS]
    body = outer.cut(inner).fuse(posts + sleeves)
    cut = [Part.makeCylinder(1.65, 30, V(x, y, -5)) for x, y in SCREWS]
    cut += [box(9.7, 16.3, 23.5, 26, 4.7, 11.3), box(19.5, 34.2, 23.5, 26, 4.8, 11.2)]  # beam out, light in
    cut += [box(17.4, 29.6, -1, 1.5, 1.0, 4.6), box(-1, 1.5, 11.7, 18.3, 1.0, 3.0)]  # wires, rest of the tab
    return body.cut(cut).removeSplitter()


def base():
    b = box(0, 44, 0, 25, -2.0, 0)
    cut = [Part.makeCylinder(1.65, 9, V(x, y, -5)) for x, y in SCREWS]
    return b.cut(cut)


def adapter():
    """In place of the base where an ILD1220 stood: same beam 12.5 mm above its lower face, holes 40 mm apart and 2.7 mm behind the front."""
    b = box(0, 49, 0, 25, -4.5, 0)
    cut = []
    for x, y in SCREWS:
        cut.append(Part.makeCylinder(1.65, 9, V(x, y, -6)))
        cut.append(plate(ring(x, y, 5.7 / 3**0.5, 6), -4.6, -1.9))  # nut M3 from below
    for x in (6.0, 46.0):
        cut += [Part.makeCylinder(1.1, 9, V(x, 22.3, -6)), Part.makeCylinder(2.1, 3, V(x, 22.3, -2.0))]  # screw M2 with a flat head
    return b.cut(cut)


def cap():
    """Cap of G1: light only through two windows, a wall between them, flat top."""
    top = 4.8
    body = box(8.4, 29.5, 0, 10, BOARD, top).cut(box(8.9, 29.0, 0.5, 9.5, BOARD, 4.0))
    lids = [box(24.6, 28.2, 5 + s * 1.85 - 1.8, 5 + s * 1.85 + 1.8, 3.0, top) for s in (-1, 1)]  # tubes around lamp and eye
    pins = [Part.makeCylinder(0.565, 3.6, V(22.3, y, 0.4)) for y in (1.2, 8.8)]
    posts = [Part.makeCylinder(0.75, 2.2, V(22.3, y, BOARD)) for y in (1.2, 8.8)]
    wall = box(24.2, 28.6, 4.55, 5.45, 2.75, top)
    body = body.fuse(lids + pins + posts + [wall])
    body = body.cut(box(8.3, 9.0, 0.5, 9.5, BOARD, 3.3))  # room for a diode at the open end
    holes = [box(26.4 - 1.35, 26.4 + 1.35, 5 + s * 1.85 - 1.3, 5 + s * 1.85 + 1.3, 1, 9) for s in (-1, 1)]
    return body.cut([*holes, Part.makeCylinder(0.5, 9, V(18.25, 1.5, 3))]).removeSplitter()


def rays(name, place):
    """Points along rays from the target to the pixels and from the slit to the target, all inside of the housing."""
    x, y, turn = place
    axis = np.array([math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0])
    side = np.array([-axis[1], axis[0], 0])
    c, up, out = np.array([x, y, 0.0]), np.array([0, 0, 1.0]), []
    e, p = np.array([E.x, E.y, 0]), np.array([P.x, P.y, 0])
    m = np.array([CHIP.x, CHIP.y, 0])
    for d in o.RANGE[name]:
        a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        r = o.STOP2 / 2 * 0.97
        aim = c - axis * o.LENS['thick'] / 2 + side * (r * np.cos(a))[:, None] + up * (r * np.sin(a))[:, None]
        start = np.array([o.BEAM_X, o.FRONT + d, 0.0])
        k = aim - start
        q, w = o.lens(aim, k / np.linalg.norm(k, axis=1)[:, None], c, axis, o.n_bk7(o.WAVE))
        n = (p - up) / 2**0.5
        t = ((m - q) @ n) / (w @ n)
        hit = q + w * t[:, None]
        w2 = w - 2 * (w @ n)[:, None] * n
        down = hit + w2 * ((o.CHIP[3] - o.BEAM_Z - hit[:, 2]) / w2[:, 2])[:, None]
        lift = np.array([0, 0, o.BEAM_Z])
        for i in range(len(a)):
            f = (25.5 - start[1]) / (aim[i][1] - start[1])
            for p0, p1 in ((start + (aim[i] - start) * f, aim[i]), (q[i], hit[i] - w[i] * 0.1), (hit[i] + w2[i] * 0.1, down[i])):
                out += [V(*(p0 + (p1 - p0) * s + lift)) for s in np.linspace(0.0, 1.0, 14)]
        half = abs((hit - m) @ e - MIRROR[name]).max()
        if half > 4.45:
            raise SystemExit(f'{name}: light at {half:.2f} mm from the middle of the second mirror')
    for sx in (-1, 1):
        for sz in (-1, 1):
            # what is wider ends at the opening in front of the first lens, as it should
            f = V(o.BEAM_X + sx * (o.STOP1[0] / 2 - 0.05), 0, o.BEAM_Z + sz * (o.STOP1[1] / 2 - 0.1))
            out += [V(f.x, yy, f.z) for yy in np.linspace(o.LED_Y + sz * 1.9 + 0.3, 25.5, 40)]
    return out


def main():
    rows = list(csv.DictReader(open(ELEC / 'T1/optics.csv', encoding='utf-8')))
    at = {(r['variant'], r['name']): float(r['value']) for r in rows}
    out = ELEC / 'T1/parts'
    out.mkdir(exist_ok=True)
    (ELEC / 'G1/parts').mkdir(exist_ok=True)
    table, bad = [], []

    def note(where, name, shape, text):
        b = shape.BoundBox
        if not shape.isValid() or len(shape.Solids) != 1:
            bad.append(f'{name} is not one sound body: {len(shape.Solids)}')
        shape.exportStep(str(where / f'{name}.step'))
        table.append([name, *(round(v, 2) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)), round(shape.Volume / 1000, 3), round(shape.Volume / 1000 * 1.27, 2), text])  # fmt: skip

    lid, floor, plate_ = cover(), base(), adapter()
    note(out, 'cover', lid, 'cover with sleeves that press into the two large holes')
    note(out, 'base', floor, 'base plate, insulates the lower side')
    note(out, 'adapter', plate_, 'in place of the base at the three places of an ILD1220-10 and the one of an ILD1220-50')
    drawn = [('cover', lid, 'wall 1.0 mm'), ('base', floor, '2.0 mm'), ('adapter', plate_, '4.5 mm')]
    for name in o.RANGE:
        place = tuple(at[name, f'lens2.{k}'] for k in ('x', 'y', 'turn'))
        a = math.radians(place[2])
        lens = V(place[0], place[1], o.BEAM_Z), V(math.cos(a), math.sin(a), 0)
        blocks = {'projector': projector(at[name, 'lens1.y']), 'receiver': receiver(*place), 'catcher': catcher(name, lens)}
        for k, b in blocks.items():
            note(out, f'{k}_{name}', b, {'projector': 'slit, first mirror, first lens', 'receiver': 'second lens', 'catcher': 'second mirror and shaft to the image chip'}[k])  # fmt: skip
        if name == 'T30':
            drawn += [(k, b, 'pins press into holes of 1.5 mm') for k, b in blocks.items()]
        both = [*blocks.items(), ('cover', lid)]
        for i, (n, s) in enumerate(both):
            for m, t in both[i + 1 :]:
                v = s.common(t).Volume
                if v > 0.01:
                    bad.append(f'{name}: {n} and {m} share {v:.2f} mm3')
        glass = [Part.makeSphere(o.LENS['radius'], c + d * k * (o.LENS['radius'] - 1.2)) for c, d in [lens] for k in (1, -1)]
        lens2 = glass[0].common(glass[1]).common(tube(3.0, lens[0] - lens[1] * 2, lens[0] + lens[1] * 2, lens[1]))
        m2 = slab(CHIP + E * MIRROR[name] + Z * o.BEAM_Z, E, (P + Z) / 2**0.5, (Z - P) / 2**0.5, (-4.5, 4.5), (-4.5, 4.5), (0.01, 1.0))
        for n, s in (('second lens', lens2), ('second mirror', m2)):
            for k, b in both:
                v = s.common(b).Volume
                if v > (0.6 if n == 'second lens' and k == 'receiver' else 0.01):
                    bad.append(f'{name}: {n} and {k} share {v:.2f} mm3')
        if lens2.common(m2).Volume > 0:
            bad.append(f'{name}: second lens and mirror touch')
        pts = rays(name, place)
        for k, b in both:
            q = [q for q in pts if b.isInside(q, 0.02, False)]
            if q:
                where = '; '.join(f'{(v - CHIP).dot(E):.1f} {(v - CHIP).dot(P):.1f} {v.z:.1f}' for v in q[:: len(q) // 6 + 1])
                bad.append(f'{name}: {k} stands in the light, {len(q)} of {len(pts)} points, along and across the pixels and up: {where}')
        print(name, 'done', flush=True)
    head = ['part', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'cm3', 'gram', 'what']
    write(ELEC / 'T1/shell.csv', head, table)
    sheet(out / 'drawing.svg', 'T1, printed parts, black PETG, layers of 0.1 mm. Millimetres, scale 3:1. Blocks shown for T30', drawn)
    table.clear()
    c = cap()
    note(ELEC / 'G1/parts', 'cap', c, 'the same for sender, receiver and surface')
    write(ELEC / 'G1/shell.csv', head, table)
    sheet(ELEC / 'G1/parts/drawing.svg', 'G1, printed cap, black PETG, layers of 0.1 mm. Millimetres, scale 3:1', [('cap', c, 'walls 0.5 mm, pins press into holes of 1.1 mm')])  # fmt: skip
    print('\n'.join(bad) or 'all printed parts are sound, apart from each other and out of the light')
    sys.exit(bool(bad))


def views(shape):
    """Seen from above, from the front (+y looks at you) and from the right, as lines of SVG in millimetres."""
    out = []
    for look, right in ((V(0, 0, 1), V(1, 0, 0)), (V(0, 1, 0), V(-1, 0, 0)), (V(1, 0, 0), V(0, 1, 0))):
        s = shape.copy()
        turn = FreeCAD.Rotation(right, look.cross(right), look, 'ZXY').inverted()
        s.Placement = FreeCAD.Placement(V(0, 0, 0), turn).multiply(s.Placement)
        out.append((TechDraw.projectToSVG(s, V(0, 0, 1)), s.BoundBox))
    return out


def sheet(path, title, parts):
    """One drawing with three views of each part and its outer sizes. The STEP files hold every other size."""
    y, body, wide = 12.0, [], 170.0
    for name, shape, text in parts:
        x, high = 6.0, 0.0
        for k, (svg, b) in enumerate(views(shape)):
            svg = svg.replace('stroke-width="1.0"', 'stroke-width="0.15"').replace('stroke-width="0.5"', 'stroke-width="0.08"')
            body.append(f'<g transform="translate({x - b.XMin:.2f},{y + b.YMax:.2f})">{svg}</g>')
            body.append(f'<text x="{x + b.XLength / 2:.2f}" y="{y + b.YLength + 3.2:.2f}" class="s">{b.XLength:.1f} x {b.YLength:.1f}</text>')  # fmt: skip
            x += b.XLength + 9
            high = max(high, b.YLength)
        body.append(f'<text x="6" y="{y - 2:.2f}">{name}: {text}. From above, from the front, from the right</text>')
        y += high + 13
        wide = max(wide, x)
    head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide * 3:.0f}" height="{y * 3:.0f}" viewBox="0 0 {wide:.1f} {y:.1f}">'
    style = '<style>text{font:2.6px sans-serif;fill:#222}.s{font-size:2.1px;text-anchor:middle;fill:#555}path,circle,ellipse{vector-effect:none}</style>'
    page = f'{head}{style}<rect width="100%" height="100%" fill="#fff"/><text x="6" y="5">{title}</text>{"".join(body)}</svg>\n'
    path.write_text(page, encoding='utf-8', newline='\n')


def write(path, head, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([head, *rows])


if __name__ == '__main__':
    main()
