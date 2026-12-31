"""Metal and printed parts of the sensors: STEP files, drawings and masses. Needs FreeCAD's Python.

    "C:/Program Files/FreeCAD 26.3/bin/python.exe" electronics/tools_coil/parts.py

F1: the three caps, from metal.csv. I1: tray for the places of the E2S-W15, and carrier for the hole of the PR08-2DP.
Millimetres from the middle of pad 3 on the bottom of the board, as in nest.csv.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / 'design/src'), str(HERE), str(HERE.parent / 'I1')]

import FreeCAD  # noqa: E402
import Part  # noqa: E402

import csv  # noqa: E402  after FreeCAD, whose start-up clears these names

import drawsolid  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

V = FreeCAD.Vector
ALLOY, PLASTIC = 8.8e-3, 1.27e-3  # g/mm3: CuNi2SiCr (thyssenkrupp, CW111C) and PETG
F1_MIDDLE = 15.0


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def round_bar(d, z0, z1, x=0.0, y=0.0):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def cap(r):
    """Ring, plate, button and three tabs from one piece of rod. The slot lets the board out to its wires."""
    f = {k: float(v) for k, v in r.items() if k not in ('variant', 'tabs_deg')}
    floor, top = f['floor_z_mm'], f['top_z_mm']
    ring = round_bar(f['ring_out_mm'], f['foot_z_mm'], floor).cut(round_bar(f['bore_mm'], f['foot_z_mm'], floor))
    s = ring.cut(box(-f['slot_mm'] / 2, f['slot_mm'] / 2, -20, 0, f['foot_z_mm'], floor))
    s = s.fuse(round_bar(f['ring_out_mm'], floor, floor + f['plate_mm']))
    s = s.fuse(round_bar(f['button_mm'], floor + f['plate_mm'], top))
    low = 2.0 + f['solder_mm']
    for deg in map(float, r['tabs_deg'].split()):
        a = Part.makeCylinder(f['bore_mm'] / 2 + 0.2, floor - low, V(0, 0, low), V(0, 0, 1), f['tab_deg'])
        a = a.cut(round_bar(2 * f['tab_r_mm'], low, floor))
        a.rotate(V(0, 0, 0), V(0, 0, 1), deg - f['tab_deg'] / 2)
        s = s.fuse(a)
    s = s.removeSplitter()
    assert len(s.Solids) == 1, 'the cap is not one piece'
    s = s.Solids[0]
    s.translate(V(0, F1_MIDDLE, 0))
    return s


COVER, WALL, AIR = 0.3, 1.6, 0.2  # floor under the coil, side walls, room around the board
HALF, LOW, HIGH, MIDDLE = 7.0, -25.0, 17.5, 12.0  # outline of I1 and middle of its coil


def tray():
    """The board goes in with its coil end under two lips. Then its other end snaps down behind two noses."""
    x, end = HALF + AIR, HIGH + AIR
    s = box(-x - WALL, x + WALL, LOW - AIR, end + WALL, -COVER, 3.2)
    s = s.cut(box(-x, x, LOW - AIR, end, 0, 4))
    for side in (-1, 1):
        a, b = sorted((side * x, side * (HALF - 0.8)))
        s = s.fuse(box(a, b, 8.5, end, 2.15, 3.2))
    # spring across the end: 1.2 mm thick, held in its middle, so each arm is 5.7 mm long
    y = LOW - AIR
    spring = box(-x, x, y - 1.2, y, 0.2, 1.9)
    for side in (-1, 1):
        a, b = sorted((side * 4.8, side * x))
        spring = spring.fuse(box(a, b, y - 1.2, y, 0.2, 3.0))
        nose = Part.Face(Part.makePolygon([V(a, y, 2.15), V(a, y + 0.55, 2.15), V(a, y, 3.0), V(a, y, 2.15)]))
        spring = spring.fuse(nose.extrude(V(b - a, 0, 0)))
    s = s.fuse(spring)
    tongue = box(-x - WALL, x + WALL, y - 12, y, -COVER, 2.2).cut(box(-x, x, y - 1.9, y, 0, 3))
    s = s.fuse(tongue).fuse(box(-1.5, 1.5, y - 1.95, y - 1.15, -COVER, 1.9))
    for side in (-1, 1):
        s = s.cut(round_bar(2.7, -1, 4, side * 5.0, y - 8.5))
        s = s.cut(Part.makeCone(2.7, 1.35, 1.35, V(side * 5.0, y - 8.5, -COVER)))  # the heads are flush, so that metal can pass in front
        s = s.cut(box(side * 2.6 - 0.8, side * 2.6 + 0.8, y - 5.7, y - 2.5, -1, 4))  # cable tie of 2.5 mm
    return s.removeSplitter().Solids[0]


REAR = 12.2  # the bracket of today stands 12.5 mm behind the nose of the PR08-2DP


def carrier():
    """The same tray with a block behind the coil. In it lies the head of a nylon screw M8 x 16, which takes the hole of the bracket."""
    x, end = HALF + AIR + WALL, HIGH + AIR + WALL
    s = tray().fuse(box(-x, x, 2 * MIDDLE - end, end, 4.0, REAR))
    for side in (-1, 1):
        a, b = sorted((side * x, side * (HALF + AIR)))
        s = s.fuse(box(a, b, 2 * MIDDLE - end, end, 3.0, 4.2))
    flat = 13.3 / 2
    c = flat / 0.8660254
    corners = [V(c, 0, 0), V(c / 2, flat, 0), V(-c / 2, flat, 0), V(-c, 0, 0), V(-c / 2, -flat, 0), V(c / 2, -flat, 0)]
    head = Part.Face(Part.makePolygon(corners + corners[:1])).extrude(V(0, 0, 5.7))
    head.translate(V(0, MIDDLE, 4.0))
    return s.cut(head).cut(round_bar(8.3, 3, REAR + 1, 0, MIDDLE)).removeSplitter().Solids[0]


def board():
    """The board with a box for each part."""
    import board as B
    import circuit as C

    s = box(-HALF, HALF, LOW, HIGH, 0, 2)
    for ref, kind, x, y, turn, _ in C.piece().parts:
        if kind in C.KIND:
            wide, deep, high = B.LAND[C.KIND[kind][0]][-3:] if not isinstance(B.LAND[C.KIND[kind][0]][-1], tuple) else B.LAND[C.KIND[kind][0]][-1]
            if turn % 180:
                wide, deep = deep, wide
            s = s.fuse(box(x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2, 2, 2 + high))
    return s


def main():
    clash = board()
    with PdfPages(HERE.parent / 'I1/holder.pdf', metadata={'CreationDate': None, 'Title': 'Holders of the metal switch I1'}) as pdf:
        for name, s, lines in (
            ('tray', tray(), ['Printed from PETG or PA12, 0.3 mm floor first: one layer. No support.', 'For the places of the E2S-W15. Two countersunk screws M2.5 x 10 from below into the bridge, holders/holders.pdf. One cable tie.', 'The floor is the side that looks at the metal.']),
            ('carrier', carrier(), ['Printed from PETG or PA12, floor first, support in the six sided pocket.', 'Nylon screw M8 x 16 (ISO 4017, PA66) goes in from below, then the board.', 'For the hole of 8.2 mm in the bracket of the PR08-2DP. No metal within 12 mm behind the coil.']),
        ):  # fmt: skip
            assert s.isValid() and len(s.Solids) == 1, name
            bad = s.common(clash).Volume
            assert bad < 0.01, f'{name} cuts {bad:.2f} mm3 out of the board or its parts'
            s.exportStep(str(HERE.parent / f'I1/{name}.step'))
            b = s.BoundBox
            print(f'{name}: {b.XLength:.1f} x {b.YLength:.1f} x {b.ZLength:.1f} mm, {s.Volume * PLASTIC:.2f} g')
            drawsolid.sheet(pdf, s, f'I1, {name}', lines + [f'Mass {s.Volume * PLASTIC:.1f} g'])
    masses = {}
    with PdfPages(HERE.parent / 'F1/cap.pdf', metadata={'CreationDate': None, 'Title': 'Caps of the force button F1'}) as pdf:
        for r in csv.DictReader(open(HERE.parent / 'F1/metal.csv', encoding='utf-8')):
            s = cap(r)
            name = 'cap_' + r['variant'].split()[0]
            assert s.isValid() and len(s.Solids) == 1, name
            s.exportStep(str(HERE.parent / f'F1/{name}.step'))
            masses[r['variant']] = s.Volume * ALLOY
            print(f'{name}: {s.Volume * ALLOY:.2f} g, middle of mass y {s.CenterOfMass.y:.2f}, z {s.CenterOfMass.z:.2f}')
            lines = [
                'CuNi2SiCr, CW111C, hardened to R650 or more, from rod of 19.05 mm.',
                f'Foot ring 19.05 / {r["bore_mm"]}. Button {r["button_mm"]}. Slot {r["slot_mm"]} for the board.',
                f'Three tabs from R {r["tab_r_mm"]} to the ring, {r["tab_deg"]} degrees wide.',
                f'Plate {r["plate_mm"]} +-0.02. Lower side flat to 0.01, Ra 0.8. Foot ring flat to 0.01.',
                'Foot to lower side of the plate 2.65 +-0.02. Tabs end 0.35 +-0.02 below the plate.',
                'Inner corners at least R 0.2, at the plate R 0.3 to 0.5. No burr on the foot.',
                'Clean and free of oil for the solder at the ends of the tabs.',
                f'Mass {s.Volume * ALLOY:.2f} g. Highest force on the button: {r["range_N"]} N.',
            ]
            drawsolid.sheet(pdf, s, f'F1, cap for {r["variant"]}', lines)
    # which cap goes to which piece of the three panels
    panels = (('44', ['44 N'] * 12), ('222', ['222 N'] * 12), ('MIX', ['222 N'] * 8 + ['890 N'] * 4))
    with open(HERE.parent / 'F1/cap.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['panel', 'piece', 'variant', 'cap', 'gram', 'program'])
        for panel, caps in panels:
            for i, v in enumerate(caps, 1):
                n = v.split()[0]
                w.writerow([panel, i, v, f'cap_{n}.step', round(masses[v], 2), f'f1_{n}.bin'])


main()
