"""Mechanisms of the small actuators that slides.py cannot make by rule: N07/Y3, N16/Z5, N16/R7, N17/Z4, H-Polymer/Z6.
Each one is written out by hand below. Checked at 9 places of the travel: the pieces against each other and against everything
that passes there in any recorded pose. Writes Slides/own_*.step, own.csv, own_holes.csv (new holes in parts that exist already).
"""

import FreeCAD, Part
import sys, json, csv, math, pathlib, collections as C  # after FreeCAD: its start wipes earlier names

H = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / 'src'))
sys.dont_write_bytecode = True
OUT = H / 'Slides'
V = FreeCAD.Vector
AX = dict(x=V(1, 0, 0), y=V(0, 1, 0), z=V(0, 0, 1))
TAP = {2.5: 2.05, 3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0}
CLR = {2.5: 2.9, 3: 3.4, 4: 4.5, 5: 5.5}
HEAD = {2.5: 5.0, 3: 6.5, 4: 8.0, 5: 9.5}


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(ax, d, p, l):
    return Part.makeCylinder(d / 2, abs(l), V(*p), AX[ax] * (1 if l > 0 else -1))


def cut(s, *L):
    for t in L:
        s = s.cut(t)
    return s


def fuse(s, *L):
    return s.fuse(list(L)).removeSplitter() if L else s


class M:
    def __init__(o, name, machine, axis, item, group, motor, stroke, ratio, why):
        o.__dict__.update(
            name=name,
            machine=machine,
            axis=axis,
            item=item,
            group=group,
            motor=motor,
            stroke=stroke,
            ratio=ratio,
            why=why,
        )
        o.parts = []
        o.screws = C.Counter()
        o.holes = []
        o.replaces = []
        o.may = set()
        o.notes = []

    def add(o, name, s, mat, note, move=None, group=None, n=1, buy=False):
        o.parts.append(
            dict(
                name=name,
                s=s,
                mat=mat,
                note=note,
                move=move or (lambda t: FreeCAD.Placement()),
                group=group or o.group,
                n=n,
                buy=buy,
            )
        )

    def hole(o, part, ax, p, d, deep, what):
        o.holes.append(
            dict(
                machine=o.machine,
                part=part,
                axis=ax,
                x=round(p[0], 2),
                y=round(p[1], 2),
                z=round(p[2], 2),
                diameter=d,
                depth=deep,
                what=what,
            )
        )


def go(x=0.0, y=0.0, z=0.0):
    return FreeCAD.Placement(V(x, y, z), FreeCAD.Rotation())


def turn(ax, p, a, d=(0, 0, 0)):
    return FreeCAD.Placement(V(*d), FreeCAD.Rotation()).multiply(
        FreeCAD.Placement(V(), FreeCAD.Rotation(AX[ax], a), V(*p))
    )


def mirror(s, x):
    return s.mirror(V(x, 0, 0), V(1, 0, 0))


def head():  # N17/Z4: two actuators on the flanks of the boom, each pulls a toothed belt over a roller, two pins guide
    m = M(
        'N17_Z4',
        'N17',
        'N17/Z4',
        'Guided lift',
        'arm',
        'Actuonix L12-30-210-12-I',
        28.0,
        0.5,
        'the head with the box (11.8 kg) hangs on two moving rollers: each actuator pulls 29 N over 28 mm for 14 mm of lift, can do 80 N and holds 45 N without current',
    )
    up = lambda t: go(z=14 * t)
    BOOM = {1: 'Synchronous extension body 4', -1: 'Synchronous extension body 3'}
    YC = 2240.0
    m.add(
        'spacer',
        cut(
            box(719, 755, 2195, 2285, 732, 745),
            cyl('z', 4.5, (724, 2200, 731), 20),
            cyl('z', 4.5, (750, 2280, 731), 20),
            cyl('x', 2.9, (718, 2222.45, 735), 40),
            cyl('x', 2.9, (718, 2257.55, 735), 40),
            cyl('x', 5.5, (718, 2222.45, 735), 33),
            cyl('x', 5.5, (718, 2257.55, 735), 33),
        ),
        'EN AW-6060',
        'Plain block in the place of the drawn lift. Carries the shoe, which now stands still and guides the ram from the side.',
    )
    for s in (1, -1):
        n = 'L' if s < 0 else 'R'
        Y = lambda d: YC + s * d
        bx = lambda x0, x1, a, b, z0, z1: box(x0, x1, min(Y(a), Y(b)), max(Y(a), Y(b)), z0, z1)
        f = Y(60)  # d = 60 is the flank of the boom
        body = bx(626, 708, 60.2, 75.2, 754, 772)
        m.add('actuator_' + n, body, 'bought', '', buy=True)
        yr = Y(67.7)
        rod = lambda t: go(x=-28 * t)
        m.add(
            'rod_' + n,
            fuse(cyl('x', 9, (708, yr, 763), 28), cyl('x', 4, (736, yr, 763), 10)),
            'bought',
            '',
            rod,
            buy=True,
        )
        sd = fuse(bx(652, 680, 60, 78.2, 745.5, 775))
        sd = cut(
            sd,
            bx(640, 690, 60, 75.4, 753.8, 772.2),
            *(cyl('y', 3.4, (x, Y(59), 748.8), s * 30) for x in (657, 675)),
            *(cyl('y', 6.0, (x, Y(64), 748.8), s * 30) for x in (657, 675)),
            cyl('y', 2.5, (666, Y(75), 763), s * 5),
        )
        m.screws['grub screw M3x4'] += 1
        m.add(
            'saddle_' + n,
            sd,
            'PETG, printed',
            'Carries the actuator, sits on the flank of the boom. Clamp the actuator with one M3 grub screw and a rubber pad.',
        )
        m.screws['M3x10'] += 2
        [
            m.hole(
                'Synchronous extension body 1', 'y', (x, f, 748.8), 2.5, 7, 'M3 thread, 6 deep, for the actuator saddle'
            )
            for x in (657, 675)
        ]
        m.add(
            'roller_' + n,
            cut(cyl('y', 10, (770, Y(63), 758), s * 7), cyl('y', 4.05, (770, Y(60), 758), s * 20)),
            'bought',
            'two ball bearings 4x10x4 with a washer between',
            buy=True,
        )
        m.screws['bearing 4x10x4 (MR104)'] += 4
        m.add(
            'axle_' + n,
            fuse(cyl('y', 4, (770, Y(50), 758), s * 20.3), cyl('y', 7, (770, Y(70.3), 758), s * 2.5)),
            'bought',
            '',
            buy=True,
        )
        m.screws['shoulder screw 4x10 M3, or M4 stud with nut'] += 2
        m.hole(BOOM[s], 'y', (770, f, 758), 3.3, 10, 'M4 thread, 9 deep, for the roller axle')
        m.add(
            'belt_end_' + n,
            cut(
                bx(737.8, 757.8, 62, 73.4, 757, 769),
                cyl('x', 3.3, (730, yr, 763), 17),
                bx(748.6, 760, 60, 75, 760.5, 765.5),
                cyl('y', 3, (753.6, Y(55), 763), s * 30),
            ),
            'steel, bright flat',
            'Screwed on the M4 rod end with a lock nut. The belt goes round the 3 mm pin and back into its own teeth.',
            rod,
        )
        ho = fuse(bx(756, 804, 62, 78, 718, 721), bx(776.5, 790, 70.6, 78, 718, 733.5))
        m.add(
            'hanger_' + n,
            cut(
                ho,
                cyl('y', 3.3, (780, Y(65), 728.5), s * 20),
                *(cyl('z', 4.5, (x, Y(68), 710), 20) for x in (761, 799)),
            ),
            'steel, bright flat',
            'Carries the moving roller. M4 thread for its axle.',
            up,
        )
        m.screws['M4x10'] += 2
        [
            m.hole(
                'Vacuum manifold',
                'z',
                (x, Y(68), 718),
                3.3,
                7,
                'M4 thread, 6.5 deep: check beforehand that no vacuum channel lies there',
            )
            for x in (761, 799)
        ]
        m.add(
            'moving_roller_' + n,
            cut(cyl('y', 10, (780, Y(63), 728.5), s * 7), cyl('y', 4.05, (780, Y(60), 728.5), s * 20)),
            'bought',
            'two ball bearings 4x10x4',
            up,
            buy=True,
        )
        m.add(
            'moving_axle_' + n,
            fuse(cyl('y', 4, (780, Y(63), 728.5), s * 15), cyl('y', 7, (780, Y(63), 728.5), -s * 2.0)),
            'bought',
            '',
            up,
            buy=True,
        )
        m.add(
            'anchor_' + n,
            cut(
                bx(779, 797, 60, 74, 750, 768),
                bx(783.2, 788.2, 55, 80, 740, 764),
                cyl('y', 3, (785.7, Y(55), 759), s * 30),
                *(cyl('y', 4.5, (793, Y(55), z), s * 30) for z in (754.5, 763.5)),
            ),
            'EN AW-6060',
            'Holds the fixed end of the belt, round a 3 mm pin and back into its own teeth.',
        )
        m.screws['M4x25'] += 2
        m.screws['dowel pin 3x12'] += 2
        [m.hole(BOOM[s], 'y', (793, f, z), 3.3, 10, 'M4 thread, 9 deep, for the belt anchor') for z in (754.5, 763.5)]
        px = (810, Y(51.5))
        m.add(
            'pin_' + n,
            cut(cyl('z', 8, (*px, 718), 44), cyl('z', 3.3, (*px, 717), 11)),
            'steel, h6 pin',
            'Guide pin 8h6x44 with M4 thread in its lower end, screwed on from below.',
            up,
        )
        m.add(
            'bush_' + n,
            cut(cyl('z', 11, (*px, 745), 26), cyl('z', 8.02, (*px, 744), 30)),
            'bronze bush 8x11x26',
            'Pressed or glued into the flank of the boom.',
        )
        m.hole(BOOM[s], 'z', (*px, 745), 11, 26, 'through, H7, for the bush')
        m.hole('Vacuum manifold', 'z', (*px, 710), 4.5, 8, 'through, counterbore 8 x 4 from below: guide pin')
        m.screws['M4x10'] += 1
        m.screws['belt GT2 6 mm, 0.2 m'] += 1
        m.screws['grub screw M3x4'] += 1
    m.driven = {'head': up}
    m.replaces = ['Guided lift']
    return [m]


def polymer():  # H-Polymer/Z6: actuator lies across on top, belt over a roller lifts the stem, spring and weight press it down
    out = []
    for sg, it, X in ((1, 'braked lift1', lambda v: v), (-1, 'braked lift-1', lambda v: 2000.0 - v)):
        m = M(
            'H-Polymer_Z6_' + it.split('lift')[1],
            'H-Polymer',
            'H-Polymer/Z6',
            it,
            'sled',
            'Actuonix L12-30-50-12-I',
            20.0,
            1.0,
            'belt over a roller, 1 to 1. A spring of 1 to 3 N and the weight of 6.5 N press down, the actuator lifts and holds (12 N without current)',
        )
        mi = (lambda s: s) if sg > 0 else (lambda s: mirror(s, 1000.0))
        dn = lambda t: go(z=-20 * t)
        rod = lambda t: go(y=20 * (1 - t))
        hs = cut(box(1093, 1123, 2350, 2440, 629, 660), box(1090, 1103.25, 2364.8, 2425.2, 620, 670))
        post = box(1101.8, 1106.4, 2415.5, 2440, 659, 674)
        hs = fuse(hs, post)
        kp = [(2350.5, 2367.6), (2422.4, 2439.5)]
        hs = cut(
            hs,
            *(box(1090, 1095.6, a, b, 620, 654.5) for a, b in kp),
            *(cyl('x', 2.5, (1095, y, z), 7.5) for y in (2357, 2433) for z in (633.5, 649.5)),
            cyl('x', 3.3, (1101, 2417.8, 668), 9),
            *(cyl('z', 2.5, (x, y, 660), -8) for x, y in ((1098, 2357), (1098, 2433), (1113.5, 2434.5))),
        )
        if sg < 0:
            hs = cut(hs, *(cyl('y', 2.5, (2000 - x, 2350, z), 8) for x, z in ((888.9, 632.9), (890.9, 640.9))))
        m.add(
            'housing',
            mi(hs),
            'EN AW-6060, sawn block',
            'Housing with the channel for the stem, 10.25 x 60.4.'
            + (
                ' Two M3 threads in the end face for the belt clamp of the stage.'
                if sg < 0
                else ' The end face towards the belt clamp stays bare: glued there with two 3 mm dowel pins.'
            ),
        )
        st = cut(
            box(1093, 1103, 2365, 2425, 598, 653),
            *(box(1090, 1095.8, a, b, 590, 660) for a, b in ((2360, 2368), (2422, 2430))),
            *(cyl('z', 3.3, (1098, y, 598), 10) for y in (2370, 2420)),
            box(1090, 1100.6, 2410.3, 2415.3, 634, 660),
            cyl('x', 3, (1090, 2412.8, 638.5), 15),
            cyl('z', 6.2, (1098, 2385, 653), -17),
        )
        m.add(
            'stem',
            mi(st),
            'steel, bright flat 60x10',
            'Stem. Rebates for the keepers, slot for the belt, bore for the spring.',
            dn,
        )
        m.add(
            'belt_pin',
            mi(cyl('x', 3, (1093.4, 2412.8, 638.5), 9)),
            'dowel pin 3x9',
            'The belt goes round it and back into its own teeth.',
            dn,
            buy=True,
        )
        for i, (a, b) in enumerate(kp):
            m.add(
                f'keeper_{i + 1}',
                mi(
                    cut(
                        box(1093.2, 1095.6, a, b + 0.0, 629, 654),
                        *(cyl('x', 3.4, (1090, 2357 if not i else 2433, z), 9) for z in (633.5, 649.5)),
                    )
                ),
                'steel 2.5 mm',
                'Keeper. Countersunk screws.',
            )
            m.screws['M3x8 countersunk'] += 2
        body = box(1104, 1119, 2332, 2414, 663.2, 681.2)
        m.add('actuator', mi(body), 'bought', '', buy=True)
        m.add(
            'rod',
            mi(fuse(cyl('y', 9, (1111.5, 2414, 672.2), 2), cyl('y', 4, (1111.5, 2416, 672.2), 10))),
            'bought',
            '',
            rod,
            buy=True,
        )
        sd = fuse(
            box(1093.4, 1101, 2350.5, 2362, 660, 663),
            box(1099, 1122.6, 2350.5, 2415.2, 660, 663),
            box(1101, 1122.6, 2364, 2394, 660, 684),
        )
        sd = fuse(sd, box(1107.6, 1122.6, 2414, 2439.5, 660, 663))
        sd = cut(
            sd,
            box(1103.8, 1119.2, 2330, 2414.2, 663, 681.4),
            cyl('z', 3.4, (1098, 2357, 650), 20),
            cyl('z', 3.4, (1113.5, 2434.5, 650), 20),
            cyl('z', 2.5, (1111.5, 2379, 681), 5),
        )
        m.screws['grub screw M3x4'] += 1
        m.add(
            'saddle',
            mi(sd),
            'PETG, printed',
            'Carries the actuator on top of the housing. One M3 grub screw with a rubber pad.',
        )
        m.screws['M3x10'] += 2
        lid = cut(box(1093.4, 1103.4, 2378, 2392, 657, 659.9), cyl('z', 3, (1098, 2385, 657), 1))
        lid = cut(
            fuse(box(1093.4, 1115, 2378, 2392, 657, 660)),
        )
        hs2 = m.parts[0]
        hs2['s'] = (
            hs2['s']
            .cut(mi(box(1100, 1115.2, 2377.8, 2392.2, 657, 661)))
            .cut(mi(cyl('z', 2.5, (1109.5, 2385, 657), -8)))
        )
        m.add(
            'spring_plate',
            mi(cut(lid, cyl('z', 3.4, (1109.5, 2385, 650), 20))),
            'steel 3 mm',
            'Upper stop of the spring, sunk flush into the housing. Countersunk screw.',
        )
        m.screws['M3x8 countersunk'] += 1
        m.screws['compression spring 5.5x0.45x50, about 0.1 N/mm'] += 1
        m.add(
            'roller',
            mi(cut(cyl('x', 10, (1093.6, 2417.8, 668), 7), cyl('x', 4.05, (1090, 2417.8, 668), 20))),
            'bought',
            'two ball bearings 4x10x4',
            buy=True,
        )
        m.screws['bearing 4x10x4 (MR104)'] += 2
        m.screws['shoulder screw 4x8 M3, or M4 stud with nut'] += 1
        ar = fuse(box(1107, 1117, 2417.6, 2425.6, 667.7, 679.5), box(1093.4, 1117, 2417.6, 2425.6, 675.2, 679.5))
        ar = fuse(ar, box(1093.4, 1101.4, 2417.6, 2425.6, 670.4, 679.5))
        ar = cut(
            ar,
            box(1090, 1099.9, 2417, 2426, 672.6, 674.2),
            cyl('y', 4.3, (1111.5, 2410, 672.2), 20),
            cyl('z', 2.5, (1097, 2421.6, 674), 9),
        )
        ar.translate(V(0, 6, 0))
        m.add(
            'arm',
            mi(ar),
            'steel, bright flat',
            'Arm on the M4 rod end, reaches over the post. The belt lies in the slot, one M3 grub screw from above.',
            rod,
        )
        m.screws['grub screw M3x4'] += 2
        m.screws['belt GT2 6 mm, 0.12 m'] += 1
        m.screws['dowel pin 3x9'] += 1
        m.replaces = [it, 'stem' + it.split('lift')[1]]
        m.driven = {'lift': dn}
        out.append(m)
    return out


def jaws():  # N07/Y3: two bars with two fingers each, two levers turn one against the other, one actuator pushes the link between the levers
    m = M(
        'N07_Y3',
        'N07',
        'N07/Y3',
        'grip beam',
        'lift',
        'Actuonix L12-10-210-12-P',
        9.27,
        6 / 9.27,
        'two levers with a link: both bars move by the same amount in opposite directions, and neither can stand askew',
    )
    YM = 2431.5
    r, R = 12.0, 18.5
    a0 = math.degrees(math.asin(3 / r))
    ang = lambda t: a0 * (2 * t - 1)
    LX = (970.0, 1080.0)
    F = lambda t: go(y=-6 * t)
    B = lambda t: go(y=6 * t)
    bm = box(931, 1119, 2413.5, 2449.5, 602, 617)
    bm = cut(bm, box(933.5, 1116.5, 2416.2, 2428.9, 601, 613.8), box(933.5, 1116.5, 2434.1, 2446.8, 601, 613.8))
    bm = fuse(bm, box(1012, 1038, 2426.4, 2436.6, 602, 614))
    RX = (945.0, 1105.0)
    for x in RX:
        bm = cut(bm, cyl('y', 5, (x, 2410, 608), 45))
    for x in LX:
        bm = cut(
            bm,
            box(x - 16, x + 16, 2426, 2437, 601, 613.8),
            *(box(x + u * r - 2.4, x + u * r + 2.4, YM - 5.4, YM + 5.4, 610, 620) for u in (-1, 1)),
            cyl('z', 3.3, (x, YM, 610), 10),
        )
    bm = cut(
        bm,
        cyl('z', 3.3, (1023, YM, 603), 20),
        *(cyl('z', 2.5, (x, y, 611), 8) for x, y in ((990, 2425.5), (1006, 2425.5))),
    )
    m.add(
        'beam',
        bm,
        'EN AW-6060, sawn block',
        'Beam, open below. M4 thread for the long screw through the quill, bores 5H7 for the two rods right through both walls.',
    )
    for nm, s, mv in (('bar_front', -1, F), ('bar_back', 1, B)):
        y = lambda a, b: (min(YM + s * a, YM + s * b), max(YM + s * a, YM + s * b))
        b = box(936, 1114, *y(3, 9), 602.6, 613.4)
        b = fuse(b, *(box(x - 6, x + 6, *y(3, 6.5), 580.5, 604) for x in (945, 1105)))
        b = cut(b, box(1011.4, 1038.6, *y(2, 5.6), 600, 620))
        for x in LX:
            u = -s
            b = fuse(b, box(x + u * r - 3.4, x + u * r + 3.4, *y(-5.6, 4), 602.6, 613.4))
            b = cut(
                b,
                box(x - u * r - 4.0, x - u * r + 4.0, *y(2, 5.9), 600, 620),
                cyl('z', 4, (x + u * r, YM - s * 3, 603), 20),
            )
        for x in RX:
            b = cut(b, cyl('y', 5.05, (x, 2400, 608), 60))
        m.add(
            nm,
            b,
            'EN AW-6060',
            'Bar with two tabs. Glue a rubber pad 12x23x2 to the inside of each tab. Polish the two 5 mm bores, they run dry on the rods.',
            mv,
        )
        for x in LX:
            m.add(
                f'{nm}_pin{int(x)}',
                cyl('z', 4, (x - s * r, YM - s * 3, 604), 16.2),
                'dowel pin 4x16',
                'pressed into the bar',
                mv,
                buy=True,
            )
            m.screws['dowel pin 4x16'] += 1
    for x in RX:
        m.add(
            f'rod_{int(x)}', cyl('y', 5, (x, 2413.5, 608), 36), 'steel 5h6', 'Rod, 36 long. Held with a drop of glue.'
        )
    lx = lambda t: -R * math.sin(math.radians(ang(t))) * -1
    for x in LX:
        L = fuse(
            box(x - r - 5.5, x + r + 5.5, YM - 5, YM + 5, 617.3, 620.2),
            box(x - 5, x + 5, YM - R - 4.5, YM, 617.3, 620.2),
        )
        L = cut(
            L,
            cyl('z', 5.03, (x, YM, 610), 20),
            cyl('z', 3.05, (x, YM - R, 610), 20),
            *(box(x + u * r - 2.05 - 0.45, x + u * r + 2.05 + 0.45, YM - 2.03, YM + 2.03, 610, 630) for u in (-1, 1)),
        )
        m.add(
            f'lever_{int(x)}',
            L,
            'steel 3 mm',
            f'Lever on a shoulder screw 5 mm, turns {2 * a0:.0f} degrees. Drawn straight.',
            lambda t, x=x: turn('z', (x, YM, 0), -ang(t)),
        )
        m.screws['shoulder screw 5x4 M4'] += 1
    lk = lambda t: go(-R * math.sin(math.radians(ang(t))), R * (1 - math.cos(math.radians(ang(t)))))
    st = R * math.sin(math.radians(a0))
    ya, za, xl = 2397.5, 626.2, 1030.0
    K = cut(
        fuse(
            box(LX[0] - 4.5, LX[1] + 4.5, YM - R - 4, YM - R + 4, 620.4, 623.3),
            box(xl, xl + 8, ya - 5, YM - R + 4, 620.4, 623.3),
            box(xl, xl + 8, ya - 5, 2408, 620.4, 632),
        ),
        box(xl - 5, xl + 20, ya - 2.8, ya + 2.8, za - 2.2, za + 2.2),
        *(cyl('z', 3.02, (x, YM - R, 610), 30) for x in LX),
    )
    m.add(
        'link',
        K,
        'steel 3 mm, lug welded on',
        'Link between the two levers. The lug goes on the M4 rod end between two lock nuts with 0.05 mm of play, it slides 0.6 mm sideways there.',
        lk,
    )
    m.screws['dowel pin 3x8 with clip'] += 2
    m.screws['nut M4'] += 2
    xe = xl - st - 1.5
    m.add('actuator', box(xe - 62, xe, ya - 7.5, ya + 7.5, 617.2, 635.2), 'bought', '', buy=True)
    m.stroke = 2 * st
    m.add(
        'rod',
        fuse(cyl('x', 9, (xe, ya, za), 1.4), cyl('x', 4, (xe + 1.4, ya, za), 11.5)),
        'bought',
        '',
        lambda t: go(2 * st * (1 - t)),
        buy=True,
    )
    lg = m.parts[0]
    lg['s'] = cut(
        fuse(lg['s'], box(972, 1002, ya - 10.5, 2414, 605, 614)), *(cyl('z', 2.5, (x, ya, 614), -8) for x in (979, 995))
    )
    sd = cut(
        fuse(box(975, 999, ya - 10.5, ya + 10.5, 614, 638.2)),
        box(960, 1020, ya - 7.7, ya + 7.7, 617, 635.4),
        *(cyl('z', 3.4, (x, ya, 610), 10) for x in (979, 995)),
        *(Part.makeCone(1.7, 3.2, 1.6, V(x, ya, 615.5), AX['z']) for x in (979, 995)),
        cyl('z', 2.5, (987, ya, 635), 5),
    )
    m.screws['grub screw M3x4'] += 1
    m.add(
        'saddle',
        sd,
        'PETG, printed',
        'Carries the actuator beside the beam. Screw it on first, then slide the actuator in. One M3 grub screw with a rubber pad.',
    )
    m.screws['M3x10 countersunk'] += 2
    m.notes = [
        'rods and pins: grease lightly once. Set the links so that both fingers touch a 2 mm gauge at the same moment'
    ]
    m.replaces = ['grip beam']
    m.driven = {'jaw-1': F, 'jaw1': B}
    return [m]


def jack():  # N16/Z5: two shafts with arms that stand upright at the top, so the blade force does not reach the actuator
    XC, YC = 1000.0, 2346.2
    m = M(
        'N16_Z5',
        'N16',
        'N16/Z5',
        'Backup jack',
        'lift',
        'Actuonix L12-10-210-12-P',
        9.5,
        24 / 9.5,
        'arms 28 mm long that stand upright at the top: the blade force of 90 N goes through them into the housing, not into the actuator',
    )
    box_ = lambda x0, x1, y0, y1, z0, z1: box(XC + x0, XC + x1, YC + y0, YC + y1, z0, z1)
    c_ = lambda ax, d, x, y, z, l: cyl(ax, d, (XC + x, YC + y, z), l)
    L = 28.0
    zs = 541.0
    a0 = math.degrees(math.asin(4 / L))
    sw = 90 - a0
    A, Bx = -26.0, 52.0
    rd = 9.5 / 2 / math.sin(math.radians(sw / 2))
    lift = lambda t: go(z=L * math.sin(math.radians(a0 + sw * t)) - 4)
    rot = lambda x: (lambda t: turn('y', (XC + x, YC, zs), sw * t))
    hs = fuse(box_(-60, 60, -52, 52, 525, 549), box_(-49, 49, -41, 41, 512, 525))
    hs = cut(hs, box_(-55, 57, -46, 46, 528, 560), box_(-58.3, 57, -46, 46, 536, 560), box_(-46, 46, -37, 37, 515, 540))
    PO = ((-6.0, 24.0), (32.0, -24.0))
    hs = fuse(hs, *(c_('z', 15, x, y, 512, 36.3) for x, y in PO))
    hs = cut(
        hs,
        *(c_('z', 10, x, y, 505, 60) for x, y in PO),
        *(c_('y', 8, x, y, zs, d) for x in (A, Bx) for y, d in ((-53, 9), (53, -9))),
    )
    LUG = 0.0
    rear = A + rd * math.sin(math.radians(sw / 2)) + 62
    hs = fuse(hs, *(box_(rear - 6, rear + 5.5, s * 11 - 2, s * 11 + 2, 513, 541) for s in (-1, 1)))
    hs = cut(hs, c_('y', 4, rear, -30, 535.2, 60))
    hs = cut(
        hs,
        *(c_('z', 4.5, -54.5, y, 520, 40) for y in (-46.95, 0.05, 47.05)),
        *(c_('z', 8, -54.5, y, 529, 40) for y in (-46.95, 0.05, 47.05)),
    )
    m.add(
        'housing',
        hs,
        'EN AW-6060, sawn block 125x110x40',
        'Housing, in one piece with the drawn well. Milled from above and below in two clampings.',
    )
    for x, y in PO:
        m.add(
            f'bush_{int(x)}',
            cut(c_('z', 10, x, y, 512, 36.3), c_('z', 8.02, x, y, 500, 60)),
            'bronze bush 8x10x36',
            'Two of 18 mm, one above the other, glued in.',
        )
        m.add(
            f'post_{int(x)}',
            cut(c_('z', 8, x, y, 510, 39), c_('z', 4.2, x, y, 537, 13)),
            'steel, h6 pin',
            'Guide post 8h6x39, M5 thread in its upper end.',
            lift,
        )
        m.screws['M5x16 countersunk'] += 1
        m.hole(
            'Pin plate', 'z', (XC + x, YC + y, 559), 5.5, 10, 'through, countersunk 90 degrees from above: guide post'
        )
    for nm, x in (('a', A), ('b', Bx)):
        m.add(
            'shaft_' + nm,
            c_('y', 6, x, -51.5, zs, 103),
            'steel 6h6',
            'Shaft. Arms fixed with 2 mm spring pins, drilled through together.',
            rot(x),
        )
        [
            m.add(
                f'bearing_{nm}{i}',
                cut(c_('y', 8, x, y, zs, d), c_('y', 6.02, x, -60, zs, 120)),
                'bronze bush 6x8x5.5',
                'pressed in',
            )
            for i, (y, d) in enumerate(((-51.8, 5.8), (51.8, -5.8)))
        ]
        for s in (-1, 1):
            tip = (x - L * math.cos(math.radians(a0)), zs + L * math.sin(math.radians(a0)))
            ar = Part.makeBox(L, 4, 6, V(0, -2, -3))
            ar = fuse(ar, cyl('y', 10, (0, -2, 0), 4), cyl('y', 6.4, (L, -2, 0), 4))
            ar = cut(ar, cyl('y', 6, (0, -9, 0), 20), cyl('y', 3, (L, -9, 0), 20))
            ar.Placement = FreeCAD.Placement(V(XC + x, YC + s * 41, zs), FreeCAD.Rotation(AX['y'], 180 + a0))
            m.add(f"arm_{nm}{'LR'[s > 0]}", ar, 'steel 4 mm', 'Arm, 28 mm from hole to hole.', rot(x))
            m.add(
                f"roller_{nm}{'LR'[s > 0]}",
                cut(
                    cyl('y', 8, (XC + tip[0], YC + s * 34 - 3, tip[1]), 6),
                    cyl('y', 3.05, (XC + tip[0], YC + s * 34 - 9, tip[1]), 20),
                ),
                'bought',
                'ball bearing 3x8x3, two',
                lambda t, x=x: rot(x)(t),
                buy=True,
            )
            m.screws['bearing 3x8x3 (MR83)'] += 2
            m.add(
                f"pin_{nm}{'LR'[s > 0]}",
                cyl('y', 3, (XC + tip[0], YC + s * 37.6 - 7.3, tip[1]), 14.6),
                'dowel pin 3x14',
                '',
                rot(x),
                buy=True,
            )
            m.screws['dowel pin 3x14'] += 1
    for s in (-1, 1):
        d = Bx - A
        tip = (A - L * math.cos(math.radians(a0)), zs + L * math.sin(math.radians(a0)))
        y0 = YC + s * 44.4 - 0.7
        q = cut(
            fuse(
                box(XC + tip[0], XC + tip[0] + d, y0, y0 + 1.4, tip[1] - 0.6, tip[1] + 3.2),
                cyl('y', 6, (XC + tip[0], y0, tip[1]), 1.4),
                cyl('y', 6, (XC + tip[0] + d, y0, tip[1]), 1.4),
            ),
            *(cyl('y', 3.03, (XC + tip[0] + e, y0 - 5, tip[1]), 12) for e in (0, d)),
        )
        m.add(
            f"coupling_{'LR'[s > 0]}",
            q,
            'steel 1.5 mm',
            'Couples the two shafts.',
            lambda t, p=tip: go(
                x=-L * math.cos(math.radians(a0 + sw * t)) + L * math.cos(math.radians(a0)),
                z=L * math.sin(math.radians(a0 + sw * t)) - 4,
            ),
        )
    dz = lambda t: (A + rd * math.sin(math.radians(sw / 2 - sw * t)), zs - rd * math.cos(math.radians(sw / 2 - sw * t)))
    p0 = dz(0)
    for s in (-1, 1):
        ar = Part.makeBox(rd, 3, 6, V(0, -1.5, -3))
        ar = fuse(ar, cyl('y', 9.4, (0, -1.5, 0), 3), cyl('y', 7.4, (rd, -1.5, 0), 3))
        ar = cut(ar, cyl('y', 6, (0, -9, 0), 20), cyl('y', 4, (rd, -9, 0), 20))
        ar.Placement = FreeCAD.Placement(V(XC + A, YC + s * 6.2, zs), FreeCAD.Rotation(AX['y'], 90 - sw / 2))
        m.add(
            f"crank_{'LR'[s > 0]}", ar, 'steel 3 mm', f'Crank for the actuator, {rd:.2f} mm from hole to hole.', rot(A)
        )
    m.add(
        'crank_pin',
        c_('y', 4, p0[0], -7.8, p0[1], 15.6),
        'dowel pin 4x16',
        '',
        lambda t: go(dz(t)[0] - p0[0], 0, dz(t)[1] - p0[1]),
        buy=True,
    )
    m.screws['dowel pin 4x16'] += 2

    def ac(t):
        p = dz(t)
        a = math.degrees(math.atan2(p[1] - 535.2, rear - p[0]))
        return turn('y', (XC + rear, YC, 535.2), a)

    m.add('actuator', box_(rear - 46, rear + 4.5, -7.5, 7.5, 526.2, 544.2), 'bought', '', ac, buy=True)
    m.stroke = 9.5
    m.screws['extension spring 4x0.4x20'] += 2
    m.replaces = ['Backup jack', 'Backup jack well']
    m.driven = {'pins': lift}
    m.screws['spring pin 2x10'] += 6
    m.notes = [
        'two light extension springs between the pin plate and the housing floor pull the plate down',
        'the nine drawn M4 screws between pin plate and jack are left out: the plate now moves',
    ]
    return [m]


def table():  # N16/R7: plate that turns on a pin, wedge 1 to 10 at 200 mm from it
    XC, YC = 1000.0, 2346.2
    m = M(
        'N16_R7',
        'N16',
        'N16/R7',
        'Theta table',
        'x',
        'Actuonix L12-30-210-12-I',
        28.0,
        0.805 / 28,
        'wedge 1 to 10 at 199 mm from the pin: 28 mm of the actuator turn the plate by 0.8 degrees, 0.3 mm of play become 0.009 degrees',
    )
    th = lambda t: math.degrees(math.asin(2.8 * (t - 0.5) / 199.2))
    tu = lambda t: turn('z', (XC, YC, 0), th(t))
    T = 'Turn plate'
    m.driven = {'turn': tu}
    RL = (907.76, 2147.0)
    CO = [(XC + a * 88, YC + b * 252) for a in (-1, 1) for b in (-1, 1)]
    p = box(885, 1115, 2077.2, 2617.2, 487, 500)
    p = cut(
        p,
        box(888.8, 907.2, 2185.8, 2268.2, 480, 501),
        box(891, 909, 2106.8, 2151, 489.6, 501),
        box(891, 909, 2150.5, 2186, 480, 501),
        cyl('z', 17, (*RL, 489.6), 20),
        cyl('z', 8, (XC, YC, 480), 30),
        box(927, 969, 2160.8, 2169.2, 489.6, 501),
    )
    p = cut(
        p,
        *(cyl('z', 10.8, (*c, 480), 30) for c in CO),
        *(cyl('z', 20.4, (*c, 486), 8.5) for c in CO),
        *(
            cyl('z', d, (x, y, z), 20)
            for x in (995, 1005)
            for y in (2126.75, 2141.75, 2506.75, 2521.75)
            for d, z in ((3.4, 480), (6.5, 495))
        ),
        *(
            cyl('z', 4.2, (x, y, 487), 11)
            for x, y in (
                (930.5, 2091.75),
                (969.5, 2095.75),
                (964.5, 2081.75),
                (930.5, 2596.75),
                (969.5, 2600.75),
                (935.5, 2612.75),
            )
        ),
    )
    ST = [(912.5, y) for y in (2196, 2208, 2246, 2258)]
    p = cut(p, *(cyl('z', 2.5, (*c, 487), 8) for c in ST))
    m.add(
        'plate',
        p,
        'EN AW-5083, milled plate 13 mm',
        'Table. Upper face flat within 0.05, covered with self-adhesive PTFE film 0.13 mm. Pivot bore 8H7 in the middle.',
    )
    F = Part.Face(
        Part.makePolygon(
            [
                V(891.3, 2137, 490.2),
                V(891.3, 2183, 490.2),
                V(903.4, 2183, 490.2),
                V(898.8, 2137, 490.2),
                V(891.3, 2137, 490.2),
            ]
        )
    )
    m.add(
        'wedge',
        cut(F.extrude(V(0, 0, 7)), cyl('y', 3.3, (898, 2183, 492.6), -12)),
        'steel, bright flat',
        'Wedge 1 to 10. Both long faces drawn smooth, greased. M4 thread for the rod end, with lock nut.',
        lambda t: go(y=-28 * t),
    )
    m.screws['nut M4'] += 1
    m.add('actuator', box(889, 907, 2186, 2268, 484.8, 499.8), 'bought', '', buy=True)
    m.add(
        'rod',
        fuse(cyl('y', 9, (898, 2186, 492.3), -1.5), cyl('y', 4, (898, 2184.5, 492.3), -1.4)),
        'bought',
        '',
        lambda t: go(y=-28 * t),
        buy=True,
    )
    for i, (a, b) in enumerate(((2191, 2213), (2241, 2263))):
        m.add(
            f'strap_{i + 1}',
            cut(
                fuse(box(886, 917, a, b, 482.8, 484.8), box(909, 917, a, b, 484.8, 487)),
                *(cyl('z', 3.4, (*c, 470), 30) for c in ST),
            ),
            'steel 2 mm with a 2.2 mm packer',
            'Carries the actuator from below, foam tape between.',
        )
        m.screws['M3x10'] += 2
    m.add(
        'roller',
        cut(cyl('z', 13, (*RL, 491.2), 5), cyl('z', 4, (*RL, 480), 30)),
        'bought',
        'ball bearing 4x13x5',
        tu,
        buy=True,
    )
    m.screws['bearing 4x13x5 (624)'] += 1
    m.add('roller_pin', cyl('z', 4, (*RL, 491), 16), 'dowel pin 4x16', 'glued into the turn plate', tu, buy=True)
    m.screws['dowel pin 4x16'] += 1
    m.hole(T, 'z', (*RL, 500), 4, 7.5, 'H7 from below, 7.5 deep: roller pin')
    m.add(
        'spring_pin', cyl('z', 5, (932.5, 2165, 491), 16), 'dowel pin 5x16', 'glued into the turn plate', tu, buy=True
    )
    m.screws['dowel pin 5x16'] += 1
    m.hole(T, 'z', (932.5, 2165, 500), 5, 7.5, 'H7 from below, 7.5 deep: spring pin')
    m.screws['compression spring 7x0.9x45, about 2 N/mm'] += 1
    m.add('pivot', cyl('z', 8, (XC, YC, 487), 20.8), 'steel, h6 pin', 'Pivot pin 8h6x21, pressed into the table.')
    m.add(
        'pivot_bush',
        cut(cyl('z', 10, (XC, YC, 500.2), 7.8), cyl('z', 8.01, (XC, YC, 480), 40)),
        'bronze bush 8x10x8',
        'pressed into the turn plate',
        tu,
    )
    m.hole(T, 'z', (XC, YC, 500), 10, 8, 'through, H7: bush of the pivot')
    for i, c in enumerate(CO):
        m.add(
            f'shoulder_{i + 1}',
            fuse(cyl('z', 6, (*c, 491.2), 8.8), cyl('z', 10, (*c, 487.4), 3.8), cyl('z', 5, (*c, 500), 7)),
            'bought',
            '',
            tu,
            buy=True,
        )
        m.add(
            f'washer_{i + 1}',
            cut(cyl('z', 16, (*c, 493.3), 1.0), cyl('z', 6.3, (*c, 480), 30)),
            'bought',
            'washer 6x16x1 and a wave washer under the head',
            tu,
            buy=True,
        )
        m.hole(T, 'z', (*c, 500), 4.2, 7.5, 'M5 thread from below, 7 deep: shoulder screw')
        m.screws['shoulder screw 6x10 M5, low head, with wave washer'] += 1
    m.notes = [
        'the eight M4 screws drawn between turn plate and table are left out: the plate now turns. Leave their holes undrilled'
    ]
    m.replaces = ['Theta table']
    return [m]


def drawings(L):
    """Solids and table. The drawings are made from them by sheets.py."""

    rows = []
    for m in L:
        for p in m.parts:
            if p['buy']:
                continue
            nm = f"own_{m.name}_{p['name']}"
            p['s'].exportStep(str(OUT / f'{nm}.step'))
            b = p['s'].BoundBox
            rows.append(
                dict(
                    name=nm,
                    machine=m.machine,
                    axis=m.axis,
                    item=m.item,
                    material=p['mat'],
                    size='x'.join(f'{v:.1f}' for v in (b.XLength, b.YLength, b.ZLength)),
                    volume_cm3=round(p['s'].Volume / 1000, 2),
                    block_cm3=round(b.XLength * b.YLength * b.ZLength / 1000, 1),
                    note=p['note'],
                )
            )
    return rows


def main():
    import stages, stagecheck, slides, numpy as np

    slides.load_holders()
    S = json.loads((H / 'data/source.json').read_text())
    L = [m for f in (head, polymer, jaws, jack, table) for m in f()]
    only = next((a[7:] for a in sys.argv if a.startswith('--only=')), '')
    L = [m for m in L if only in m.name]
    G, _ = stagecheck.build(units=True, only=sorted({m.machine for m in L}))
    bad = []
    plan_ = json.loads((OUT / 'plan.json').read_text()) if (OUT / 'plan.json').exists() else []
    for m in L:
        say = lambda *a: bad.append((m.name, *a))
        q = G.get(m.machine, S[m.machine])
        src = S[m.machine]['parts']
        ids = {
            p['id']
            for p in src
            if any(p['name'] == r or p['name'].startswith((r + ' wall', r + ' body')) for r in m.replaces)
        } | set(m.__dict__.get('skip', ()))
        drv = m.__dict__.get('driven', {})
        nm = {p['id']: p['name'] for p in q['parts']}
        gr = {p['id']: p['group'] for p in q['parts']}
        for p in m.parts:
            if len(p['s'].Solids) != 1 or not p['s'].isValid():
                say(
                    p['name'],
                    'pieces',
                    len(p['s'].Solids),
                    [round(s.Volume) for s in p['s'].Solids],
                    'valid',
                    p['s'].isValid(),
                )
        T = [i / 8 for i in range(9)]
        at = {}
        for t in T:
            for i, p in enumerate(m.parts):
                s = p['s'].copy()
                s.Placement = p['move'](t).multiply(s.Placement)
                at[t, i] = s
        hit = {}
        for t in T:
            for i in range(len(m.parts)):
                for j in range(i):
                    a, b = at[t, i], at[t, j]
                    if a.BoundBox.intersect(b.BoundBox):
                        v = a.common(b).Volume
                        if v > 0.6:
                            k = (m.parts[i]['name'], m.parts[j]['name'])
                            hit[k] = max(hit.get(k, (0, 0)), (round(v, 1), t))
        poses = S[m.machine]['poses'] or [{}]
        of = lambda p_, h: [(p_.get(h) or [0, 0, 0])[i] - (p_.get(m.group) or [0, 0, 0])[i] for i in range(3)]
        dh = next((h for h in drv if h != 'turn'), None)
        far = max((of(p_, dh) for p_ in poses), key=lambda d: sum(map(abs, d))) if dh else None
        tt = lambda p_: round(sum(map(abs, of(p_, dh))) / sum(map(abs, far)), 4) if dh else 0.5
        W = [
            ([*b_[0], *b_[1]], n, h)
            for b_, n, h in [
                (slides.bx(p), p['name'], p['group'])
                for p in q['parts']
                if p['id'] not in ids and p['group'] not in drv
            ]
            + [(b, n2, h2) for b, h2, n2 in slides.HOLD.get(m.machine, [])]
            + [
                (b, 'slide ' + e['item'], e['group'])
                for e in plan_
                if e['machine'] == m.machine and e['item'] != m.item
                for b in [e['box'], *e['act'], *e['saddle']]
            ]
        ]
        HS = [slides.bx(p) for p in src if p['id'] in ids]
        seen = {}
        old = set()
        for a, b in zip(poses, poses[1:] + poses[:1]):
            n = 1 if tt(a) == tt(b) and dh else 4
            for u in range(n + 1):
                seen[
                    (
                        tuple(
                            tuple(round(x + (y - x) * u / n, 1) for x, y in zip(of(a, h), of(b, h)))
                            for h in sorted({w_[2] for w_ in W})
                        ),
                        round(tt(a) + (tt(b) - tt(a)) * u / n, 3),
                    )
                ] = 1
        if not dh:
            seen = {(k, t): 1 for k, _ in seen for t in (0.0, 0.5, 1.0)}
        gs = sorted({w_[2] for w_ in W})
        jobs = {}
        for off, t in seen:
            d = dict(zip(gs, off))
            for b, n, h in W:
                o = tuple(round(float(b[i] + d[h][i % 3]), 1) for i in range(6))
                if any(all(B[0][k] < o[k + 3] - 0.3 and B[1][k] > o[k] + 0.3 for k in range(3)) for B in HS) and h in (
                    'fixed',
                ) + tuple(gs):
                    old.add(n) if n not in {q_['part'] for q_ in m.holes} else None
                jobs[t, o] = n
        cache = {}
        for (t, o), n in jobs.items():
            if n in old:
                continue
            for i, p in enumerate(m.parts):
                a = at.get((t, i))
                if a is None:
                    a = p['s'].copy()
                    a.Placement = p['move'](t).multiply(a.Placement)
                    at[t, i] = a
                bb = a.BoundBox
                lo, hi = (bb.XMin, bb.YMin, bb.ZMin), (bb.XMax, bb.YMax, bb.ZMax)
                if all(lo[k] < o[k + 3] - 0.05 and hi[k] > o[k] + 0.05 for k in range(3)):
                    if o not in cache:
                        s = box(o[0], o[3], o[1], o[4], o[2], o[5])
                        for h_ in m.holes:
                            if h_['part'] == n:
                                d_ = h_['diameter'] * (1.3 if 'thread' in h_['what'] else 1.0)
                                q0 = [h_['x'], h_['y'], h_['z']]
                                q0['xyz'.index(h_['axis'])] -= h_['depth'] + 0.1
                                s = s.cut(cyl(h_['axis'], d_ + 0.02, q0, 2 * h_['depth'] + 0.2))
                        cache[o] = s
                    v = a.common(cache[o]).Volume
                    if v > 0.6:
                        k = (p['name'], '# ' + n)
                        hit[k] = max(hit.get(k, (0, 0)), (round(v, 1), t))
        for p0 in src:  # what it moves
            if p0['group'] not in drv or p0['id'] in ids:
                continue
            b = slides.bx(p0)
            s0 = box(b[0][0], b[1][0], b[0][1], b[1][1], b[0][2], b[1][2])
            for h_ in m.holes:
                if h_['part'] == p0['name']:
                    d_ = h_['diameter'] * (1.3 if 'thread' in h_['what'] else 1.0)
                    q0 = [h_['x'], h_['y'], h_['z']]
                    q0['xyz'.index(h_['axis'])] -= h_['depth'] + 0.1
                    s0 = s0.cut(cyl(h_['axis'], d_ + 0.02, q0, 2 * h_['depth'] + 0.2))
            for t in T:
                s = s0.copy()
                s.Placement = drv[p0['group']](t).multiply(s.Placement)
                for i, p in enumerate(m.parts):
                    if s.BoundBox.intersect(at[t, i].BoundBox):
                        v = at[t, i].common(s).Volume
                        if v > 0.6:
                            k = (p['name'], '> ' + p0['name'])
                            hit[k] = max(hit.get(k, (0, 0)), (round(v, 1), t))
        if old:
            m.notes_check = sorted(old)
            print('   ', m.name, 'already in the drawn room:', ', '.join(sorted(old))[:150])
        for k, v in sorted(hit.items()):
            if {w_.split('_')[0] for w_ in k} in (
                {'rod', 'actuator'},
                {'rod', 'belt'},
                {'rod', 'arm'},
                {'moving', 'hanger'},
            ):
                continue  # the rod goes into the actuator, its thread into the arm
            if k not in m.may and (k[1], k[0]) not in m.may:
                say(*k, *v)
    print(
        f'hand designs {len(L)} | parts made {sum(not p["buy"] for m in L for p in m.parts)}, bought {sum(p["buy"] for m in L for p in m.parts)} | new holes in other parts {sum(len(m.holes) for m in L)} | faults {len(bad)}'
    )
    [print('  ', *b) for b in bad]
    if not only and '--check' not in sys.argv:
        [f.unlink() for f in OUT.glob('own_*.step')]
        rows = drawings(L)
        with open(OUT / 'own.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, rows[0], lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        ho = [h for m in L for h in m.holes]
        with open(OUT / 'own_holes.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, ho[0], lineterminator='\n')
            w.writeheader()
            w.writerows(ho)
        sc = C.Counter()
        [sc.update(m.screws) for m in L]
        with open(OUT / 'own_small.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['part', 'quantity'])
            w.writerows(sorted(sc.items()))
        (OUT / 'own.json').write_text(
            json.dumps(
                [
                    dict(
                        name=m.name,
                        machine=m.machine,
                        axis=m.axis,
                        item=m.item,
                        group=m.group,
                        motor=m.motor,
                        stroke=round(m.stroke, 2),
                        ratio=round(m.ratio, 4),
                        why=m.why,
                        act=[
                            [list(map(float, (b.XMin, b.YMin, b.ZMin))), list(map(float, (b.XMax, b.YMax, b.ZMax)))]
                            for p in m.parts
                            if p['name'].startswith('actuator')
                            for b in [p['s'].BoundBox]
                        ],
                        replaces=m.replaces,
                    )
                    for m in L
                ],
                indent=1,
            )
        )
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
