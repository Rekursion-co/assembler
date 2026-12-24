"""Stencils for the paste printer N16 and the frame that holds and tensions them. Writes the folder Stencils/.
python src/stencil.py                                   trial stencil with its trial board, frame drawing, parts list, and all checks
python src/stencil.py NAME paste.gbr X Y [turn]         stencil for a product: its paste layer (Gerber), set at X, Y on the 160 x 120 mm carrier. turn: 0 or 90 degrees
The foil is steel 0.12 mm, 240 mm wide. Both ends are folded up. The left end is screwed flat on the left hanger. The right end hangs on a bar that four springs push outwards, so the tension comes from the springs and not from
the hand of the fitter. Two struts between the hangers take the pull. A round window beside the printing area lets the camera see each mark of the board and the edge of the window in one picture: window and openings
come from the same laser cut, so mark in the middle of the window means pads under their openings.
Fails if an opening is too narrow to let go of the paste, lies outside the stroke of the print bar, if the window is not where inputs/sights.csv sends the marks, or if a part of the frame meets a part of the machine.
"""

import csv, math, pathlib, re, sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Stencils'
T = 0.12  # foil, mm
CARRIER = (160.0, 120.0)
MARKS = ((70.0, 50.0), (70.0, -50.0), (-70.0, -50.0))  # copper, 1 mm: the same three that N08 reads
ZERO = (1000.0, 1911.25)  # middle of the carrier on N16 with all axes at home, machine drawing
PRINT = dict(x=-175.0, y=435.0)  # X1 and the way of Y3 from its far end when it prints
MID = (ZERO[0] + PRINT['x'], ZERO[1] + PRINT['y'])  # middle of the carrier while it prints
WINDOW = 4.0  # mm, Control/vision.py: four times the mark
Y0, Y1 = 2226.25, 2466.25  # the foil, along the hangers
B0, B1 = Y0 + 1, Y1 - 1  # the bars
FOLD = (688.0, 978.5)  # where the foil is folded up, x
UP = 20.0  # height of the folded ends
PULL = 4  # springs
SPRING = dict(wire=2.0, mean=10.0, turns=4.0, free=18.0, work=13.6, G=81500.0)  # music wire, mm and N/mm2
HOLES_L = [2256.25, 2316.25, 2376.25, 2436.25]
HOLES_R = [2241.25, 2301.25, 2391.25, 2451.25]  # strip on the bar, between the springs
SPRINGS = [2256.25, 2321.25, 2371.25, 2436.25]
STRUTS = [2233.75, 2458.75]
Z = 640.2
# name, material, box x0 y0 z0 x1 y1 z1 in the machine drawing, what is made
FRAME = [
    ('Clamp bar left', 'EN AW-6082 flat 20 x 8', (679.9, B0, 630.2, 687.9, B1, 650.2), '4 holes 5.5 through along x. Lower inner edge broken 0.3.'),
    ('Tension bar right', 'EN AW-6082 flat 20 x 12', (966.5, B0, 630.2, 978.4, B1, 650.2), '4 holes 5.5 through along x, each with a pocket 13 x 9 deep from the side of the hanger. 4 threads M4 through. Lower outer edge rounded 0.5.'),
    ('Clamp strip right', 'EN AW-6082 flat 20 x 4', (978.6, B0, 630.2, 982.6, B1, 650.2), '4 holes 4.5 and 4 holes 11 through along x.'),
    ('Strut front', 'EN AW-6082 flat 15 x 12', (708, STRUTS[0] - 6, 632.7, 942, STRUTS[0] + 6, 647.7), 'Length 234.0 +0/-0.1, ends square. Thread M5, 12 deep, in the middle of each end.'),
    ('Strut rear', 'EN AW-6082 flat 15 x 12', (708, STRUTS[1] - 6, 632.7, 942, STRUTS[1] + 6, 647.7), 'Like the front strut.'),
]  # fmt: skip
SCREWS = [
    ('M5x16 ISO 4762', 4, 'clamp bar left into the hanger'),
    (
        'M5x30 ISO 4762',
        4,
        'tension bar right into the hanger, through the springs. Tightened by 2 mm they pull the bar back and the foil comes free. At work they are 1 mm loose: only the springs pull',
    ),
    ('M4x10 ISO 7380', 4, 'clamp strip right into the tension bar'),
    ('M5x30 countersunk ISO 10642', 4, 'hangers to the ends of the struts, from outside, heads flush'),
    ('compression spring 2.0 x 12 x 18, 4 coils at work, 40 N/mm', 4, 'any maker, rate within 10 %'),
]
HANGER = [  # hanger, y, z, what
    *[('L', y, Z, 'M5, 12 deep, from outside') for y in HOLES_L],
    *[('R', y, Z, 'M5, 17 deep, from outside') for y in SPRINGS],
    *[(s, y, Z, 'through 5.5, countersunk 90 degrees to 10.4 from outside') for s in 'LR' for y in STRUTS],
]


def window():
    """Middle of the window in the machine, from the places to which the marks are brought for the camera."""
    r = next(
        r
        for r in csv.DictReader(open(H / 'inputs/sights.csv', encoding='utf-8'))
        if (r['machine'], r['check']) == ('N16', 'board mark')
    )
    W = []
    for p, at in zip(r['point'].split(';'), r['at'].split(';')):
        x, y, _ = map(float, p.split())
        a = dict(q.split('=') for q in at.split())
        W.append((ZERO[0] + float(a['N16/X1']) + x, MID[1] + y))
    return W


def pads(b, x0, y0, turn=False):
    """Paste openings of one of our own boards: its pads without holes, 0.05 smaller on each side."""
    out = []
    for _, layer, k, g, mask in b.items:
        if layer == 'F' and k == 'rect' and mask:
            x, y, w, h = g
            x, y, w, h = (-y, x, h, w) if turn else (x, y, w, h)
            out.append((x0 + x, y0 + y, w - 0.1, h - 0.1))
    return out


def trial():
    """Boards that this plant needs itself: lamps for its cameras and angle sensors. On one carrier for trial P03."""
    import boards

    B = {b.name: b for b in boards.all_boards()}
    P, place = [], []
    for name, x, y in (
        ('LED-bar-28', -45, 25),
        ('LED-bar-28', -45, 0),
        ('LED-bar-45', 15, 20),
        ('AS5600-14', -50, -30),
        ('AS5600-14', -20, -30),
        ('AS5600-14', 10, -30),
        ('AS5600-14', 40, -30),
    ):
        place.append((name, x, y, *B[name].size))
        P += pads(B[name], x, y)
    P += [(20 + s * 0.95, 35, 0.9, 1.35) for s in (-1, 1)]  # R1 of the study, 0805
    return P, place


def gerber(function, flashes, lines=(), polarity='Positive'):
    """Flashes: (x, y, w, h) a rectangle, (x, y, d) a circle. Lines: closed outlines."""
    A = {}
    for f in flashes:
        A.setdefault(f[2:], []).append(f[:2])
    f6 = lambda v: f'{round(v * 1e6)}'
    L = [
        '%TF.GenerationSoftware,Assemble,stencil.py*%',
        f'%TF.FileFunction,{function}*%',
        f'%TF.FilePolarity,{polarity}*%',
        '%FSLAX46Y46*%',
        '%MOMM*%',
        '%LPD*%',
    ]
    L += [
        f'%ADD{10 + i}{"C," + format(a[0], "g") if len(a) == 1 else "R," + "X".join(format(v, "g") for v in a)}*%'
        for i, a in enumerate(A)
    ]
    L += [f'%ADD{10 + len(A)}C,0.1*%'] * bool(lines) + ['G01*']
    for i, P in enumerate(A.values()):
        L += [f'D{10 + i}*'] + [f'X{f6(x)}Y{f6(y)}D03*' for x, y in P]
    if lines:
        L.append(f'D{10 + len(A)}*')
        for P in lines:
            L += [f'X{f6(x)}Y{f6(y)}D0{2 if j == 0 else 1}*' for j, (x, y) in enumerate([*P, P[0]])]
    return '\n'.join([*L, 'M02*', ''])


def moved(text, dx, dy, turn=0):
    """A paste layer from any drawing program set to another place. Works on 4.6 millimetre files with absolute numbers; anything else is refused. Gives (text without its end, places)."""
    if '%MOMM*%' not in text or not re.search(r'%FSLAX[34]6Y[34]6\*%', text):
        raise SystemExit('the paste layer must be in millimetres with six decimals, as KiCad writes it')
    if turn not in (0, 90) or (turn and re.search(r'^G0[23]', text, re.M)) or '%SR' in text:
        raise SystemExit('this layer cannot be turned or repeated here: turn it in the drawing program')
    x = y = 0
    P, out = [], []
    for l in text.splitlines():
        q = re.fullmatch(r'(?:G0?[123])?(?:X(-?\d+))?(?:Y(-?\d+))?((?:I-?\d+)?(?:J-?\d+)?)(D0?[123])\*', l.strip())
        if q and (q[1] or q[2] or q[4]):
            x, y = int(q[1]) if q[1] else x, int(q[2]) if q[2] else y
            u, v = (-y, x) if turn else (x, y)
            u, v = u + round(dx * 1e6), v + round(dy * 1e6)
            head = re.match(r'G0?[123]', l.strip())
            out.append(f'{head[0] if head else ""}X{u}Y{v}{q[3]}{q[4]}*')
            P.append((u / 1e6, v / 1e6))
        elif not l.startswith('M02'):
            out.append(l)
    if turn:
        out = [re.sub(r'(%ADD\d+[RO]),([\d.]+)X([\d.]+)', r'\1,\3X\2', l) for l in out]
        if any(re.match(r'%ADD\d+(?![CRO],|\d)', l) for l in out):
            raise SystemExit('pads of special shape cannot be turned here: turn the layer in the drawing program')
    return '\n'.join(out), P


def foil():
    """Outline and round holes of the flat foil, seen from above, zero in the middle of the carrier. The folded ends lie flat outside."""
    x0, x1 = FOLD[0] - UP - MID[0], FOLD[1] + UP - MID[0]
    edge = [(x0, Y0 - MID[1]), (x1, Y0 - MID[1]), (x1, Y1 - MID[1]), (x0, Y1 - MID[1])]
    h = Z - 630.0
    holes = [(FOLD[0] - h - MID[0], y - MID[1], 6.0) for y in HOLES_L] + [
        (FOLD[1] + h - MID[0], y - MID[1], 5.0) for y in HOLES_R
    ]
    holes += [(FOLD[1] + h - MID[0], y - MID[1], 11.0) for y in SPRINGS]  # heads of the M5 screws go through
    w = window()[0]
    return edge, holes, (w[0] - MID[0], w[1] - MID[1], WINDOW)


def tension():
    s = SPRING
    rate = s['G'] * s['wire'] ** 4 / (8 * s['mean'] ** 3 * s['turns'])
    F = rate * (s['free'] - s['work'])
    c = s['mean'] / s['wire']
    shear = 8 * F * s['mean'] / (math.pi * s['wire'] ** 3) * ((4 * c - 1) / (4 * c - 4) + 0.615 / c)
    all_ = PULL * F
    return dict(rate=rate, F=F, shear=shear, all=all_, per_cm=all_ / ((Y1 - Y0) / 10), foil=all_ / ((Y1 - Y0) * T))


def check(P, W=None, frame=FRAME):
    """Everything that can be calculated about a stencil: list of what is wrong. P: openings (x, y, w, h) or only places (x, y)."""
    import sight

    bad = []
    for x, y, *a in P:
        w, h = a or (0.0, 0.0)
        if a and w * h / (2 * (w + h) * T) < 0.66:
            bad.append(
                f'opening {w:g} x {h:g} is too small for a foil of {T:g} mm'
            )  # IPC-7525: area of the opening over area of its walls
        if abs(x) + w / 2 > CARRIER[0] / 2 - 1 or abs(y) + h / 2 > CARRIER[1] / 2 - 1:
            bad.append(f'opening at {x:g} {y:g} lies outside the print')
    W = W or window()
    if math.dist(*W) > 0.01:
        bad.append('the two marks do not come to the same window')
    A = {x['axis']: x for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8'))}
    q = sight.source()['N16']['parts']
    by = {p['name']: p for p in q}
    bar = by['Enclosed print bar']
    x0, x1 = (bar['centre'][0] + f * bar['size'][0] / 2 for f in (-1, 1))
    y0 = bar['centre'][1] + bar['size'][1] / 2
    y1 = bar['centre'][1] - bar['size'][1] / 2 + float(A['N16/Y4']['stroke'])
    for x, y, *a in P:
        w, h = a or (0.0, 0.0)
        if not (
            x0 + 2 < MID[0] + x - w / 2
            and MID[0] + x + w / 2 < x1 - 2
            and y0 < MID[1] + y - h / 2
            and MID[1] + y + h / 2 < y1
        ):
            bad.append(f'opening at {x:g} {y:g} is not reached by the print bar')
    if W[0][0] - WINDOW / 2 < x1 + 2:
        bad.append('the print bar runs over the window')
    # the frame in the machine: every part at every step of every list, half a millimetre of air, corrections of 1.5 mm
    gone = {'Foil', 'Cassette hanger L', 'Cassette hanger R'} | {
        r['camera'] for r in sight.table() if r['machine'] == 'N16'
    }
    heads = [
        ('screw heads left', None, (674.9, B0, 634, 679.8, B1, 646), ''),
        ('screw heads right', None, (982.7, B0, 634, 985.5, B1, 646), ''),
    ]
    F = [(n, np.array(b[:3], float), np.array(b[3:], float)) for n, _, b, _ in [*frame, *heads]] + [
        ('foil', np.array([FOLD[0], Y0, 630.0]), np.array([FOLD[1], Y1, 630.1]))
    ]
    O = [p for p in q if p['name'] not in gone]
    bo = [
        (
            p['name'],
            p['group'],
            np.array(p['centre'], float) - np.array(p['size']) / 2,
            np.array(p['centre'], float) + np.array(p['size']) / 2,
        )
        for p in O
    ]
    for c in sight.rd(H / 'Parts/choice.csv'):
        if c['machine'] == 'N16' and c['centre'] and c['looks']:
            m, s = np.array(list(map(float, c['centre'].split()))), np.array(list(map(float, c['box'].split('x')))) / 2
            bo.append(('camera ' + c['item'], 'fixed', m - s, m + s))
    hit = set()
    for name, L in sight.moves('N16').items():
        for s in L:
            for n, g, lo, hi in bo:
                v = sight.vec(s['move'].get(g))
                more = 1.5 if g not in ('fixed', 'wipe', 'head') and np.abs(v).max() > 0 else 0.0
                for fn, a, b in F:
                    e = np.array([more, more, 0.0]) + (0.0 if fn == 'foil' else 0.4)
                    if fn == 'foil' and n in (
                        'Enclosed print bar',
                        'Board',
                        'Vacuum shuttle',
                        'Web and residue scanner',
                        'Wipe drive',
                    ):
                        continue  # they touch it: that is their work
                    if all(lo + v - e < b - 0.05) and all(hi + v + e > a + 0.05):
                        hit.add((fn, n))
    bad += [f'{a} meets {b}' for a, b in sorted(hit)]
    for i, (n, a, b) in enumerate(F[:-1]):
        for n2, a2, b2 in F[i + 1 : -1]:
            if all(a < b2 - 0.01) and all(b > a2 + 0.01):
                bad.append(f'{n} meets {n2}')
    t = tension()
    if not 25 <= t['per_cm'] <= 40:
        bad.append(f'tension {t["per_cm"]:.0f} N/cm')
    if t['foil'] > 120 or t['shear'] > 900:
        bad.append(f'foil {t["foil"]:.0f} or spring {t["shear"]:.0f} N/mm2 too high')
    old = [
        r
        for r in csv.DictReader(open(H / 'Machines/N16/holes.csv', encoding='utf-8'))
        if r['name'].startswith('Cassette hanger')
    ]
    sheet = {
        (r['part'][-1], float(r['y']), round(float(r['z']), 3), r['kind'], float(r['thread']))
        for r in csv.DictReader(open(H / 'inputs/oldholes.csv', encoding='utf-8'))
        if r['machine'] == 'N16' and r['joint'] == 'stencil frame'
    }
    want = {
        (s, y, z, *(('tapped', float(w[4:6])) if w.startswith('M5') else ('clearance', 0.0))) for s, y, z, w in HANGER
    }
    if sheet != want:  # they reach the sheets of the hangers through this table
        bad.append(f'inputs/oldholes.csv has other holes for the frame: {sorted(sheet ^ want)[:2]}')
    for side, y, z, what in HANGER:  # new threads and holes against those that the hanger has already
        x = 698.0 if side == 'L' else 952.0
        for r in old:
            if '-OH' in r['joint'] and math.hypot(float(r['y']) - y, float(r['z']) - z) < 0.05:
                continue  # the hole itself, after a rebuild
            if r['name'].endswith(side) and r['axis'] == 'x' and math.hypot(float(r['y']) - y, float(r['z']) - z) < 9:
                bad.append(f'hole in hanger {side} at {y:g} meets {r["joint"]}')
            if (
                r['name'].endswith(side)
                and r['axis'] == 'y'
                and abs(float(r['z']) - z) < 7
                and abs(float(r['y']) - y) < 14
            ):
                bad.append(f'hole in hanger {side} at {y:g} meets {r["joint"]}')
    return bad


def draw(P, place):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    edge, holes, w = foil()
    t = tension()
    with PdfPages(OUT / 'frame.pdf', metadata={'CreationDate': None}) as pdf:
        f, a = plt.subplots(figsize=(11.69, 8.27))
        a.set_aspect('equal')
        a.add_patch(plt.Polygon(edge, fill=False))
        for x in (FOLD[0] - MID[0], FOLD[1] - MID[0]):
            a.plot([x, x], [edge[0][1], edge[2][1]], 'k--', lw=0.8)
            a.text(x, edge[2][1] + 3, 'fold up 90°', ha='center', fontsize=7)
        a.add_patch(plt.Rectangle((-80, -60), 160, 120, fill=False, ls=':', lw=0.6))
        for x, y, b, h in P:
            a.add_patch(plt.Rectangle((x - b / 2, y - h / 2), b, h, color='tab:red', lw=0))
        for x, y, d in [*holes, w]:
            a.add_patch(plt.Circle((x, y), d / 2, fill=False, color='tab:blue'))
            a.text(x, y - d / 2 - 4, f'Ø{d:g}\n{x:.1f}, {y:.1f}', fontsize=5, ha='center', va='top')
        for x, y in MARKS:
            a.plot(x, y, 'k+')
        a.set_xlim(edge[0][0] - 12, edge[1][0] + 12)
        a.set_ylim(edge[0][1] - 12, edge[2][1] + 14)
        a.set_title(f'Stencil foil, seen from above, before folding: {edge[1][0] - edge[0][0]:.1f} x {Y1 - Y0:g} x {T:g} mm, stainless steel. Zero = middle of the carrier (dotted). Crosses: marks of the board, not in the foil', fontsize=8)  # fmt: skip
        pdf.savefig(f)
        plt.close(f)
        f, A = plt.subplots(3, 1, figsize=(11.69, 8.27))
        S = [
            ('Clamp bar left, 238 x 20 x 8', 20, [(y - B0, 10, 5.5, '') for y in HOLES_L], 238),
            ('Tension bar right, 238 x 20 x 12, seen from the hanger', 20, [(y - B0, 10, 13, 'pocket 9 deep,\nthen 5.5 through') for y in SPRINGS] + [(y - B0, 10, 4, 'M4') for y in HOLES_R], 238),
            ('Clamp strip right, 238 x 20 x 4', 20, [(y - B0, 10, 4.5, '') for y in HOLES_R] + [(y - B0, 10, 11, 'for the screw heads') for y in SPRINGS], 238),
        ]  # fmt: skip
        for a, (title, h, L, n) in zip(A, S):
            a.set_aspect('equal')
            a.add_patch(plt.Rectangle((0, 0), n, h, fill=False))
            for x, z, d, s in L:
                a.add_patch(plt.Circle((x, z), d / 2, fill=False, color='tab:blue'))
                a.text(
                    x,
                    -2,
                    f'{x:g}' + (f'\nØ{d:g}' if s != 'M4' else '') + (f'\n{s}' if s else ''),
                    fontsize=6,
                    ha='center',
                    va='top',
                )
            a.set_xlim(-5, 245)
            a.set_ylim(-16, 24)
            a.set_title(title + '. All holes 10 mm above the lower edge, distances from the front end', fontsize=8)
            a.axis('off')
        pdf.savefig(f)
        plt.close(f)
        f, A = plt.subplots(2, 1, figsize=(11.69, 8.27))
        for a, side in zip(A, 'LR'):  # what is drilled into the two hangers besides their own sheets
            a.set_aspect('equal')
            a.add_patch(plt.Rectangle((Y0, 630), Y1 - Y0, 60, fill=False))
            for s_, y, z, what in HANGER:
                if s_ == side:
                    d = 5.5 if what.startswith('through') else 5.0
                    a.add_patch(plt.Circle((y, z), d / 2, fill=False, color='tab:blue'))
                    a.text(y, z + 5, f'{y - Y0:g}', fontsize=7, ha='center')
                    a.text(
                        y,
                        z + 13,
                        what.split(',')[0] + ('' if d == 5.5 else f'\n{what.split(", ")[1]}'),
                        fontsize=6,
                        ha='center',
                    )
            a.set_xlim(Y0 - 8, Y1 + 8)
            a.set_ylim(622, 692)
            a.set_title(f'Cassette hanger {side}, lower part, outer face: holes for the frame, {Z - 630:.1f} mm above the lower edge, distances from the front end. Holes 5.5 countersunk 90° to 10.4 from outside', fontsize=8)  # fmt: skip
            a.axis('off')
        pdf.savefig(f)
        plt.close(f)
        f, a = plt.subplots(figsize=(11.69, 8.27))
        a.set_aspect('equal')  # cut through the frame, seen from the front
        for x0, x1, n in ((688, 708, 'hanger L'), (942, 962, 'hanger R')):
            a.add_patch(plt.Rectangle((x0, 630), x1 - x0, 60, fill=False))
            a.text((x0 + x1) / 2, 670, n, ha='center', fontsize=7)
        for n, _, b, _ in FRAME[:4]:
            a.add_patch(plt.Rectangle((b[0], b[2]), b[3] - b[0], b[5] - b[2], color='tab:orange', alpha=0.5))
        a.plot([688, 688, 978.5, 978.5], [650, 630, 630, 650], 'tab:red', lw=1.2)
        a.text(825, 624, f'foil 630.0, tension {t["per_cm"]:.0f} N/cm', ha='center', fontsize=8)
        a.text(825, 640, 'strut 234.0, one at each end', ha='center', fontsize=8)
        a.annotate(
            'clamp bar left, 4 x M5x16', (684, 652), (650, 700), arrowprops=dict(arrowstyle='-', lw=0.5), fontsize=8
        )
        a.annotate(f'tension bar, 4 springs of {t["F"]:.0f} N on M5x30,\n4.5 mm of air to the hanger when it works', (972, 652), (960, 705), arrowprops=dict(arrowstyle='-', lw=0.5), fontsize=8)  # fmt: skip
        a.annotate('strip, 4 x M4x10', (981, 640), (995, 670), arrowprops=dict(arrowstyle='-', lw=0.5), fontsize=8)
        a.set_xlim(640, 1040)
        a.set_ylim(610, 730)
        a.set_title('Frame of the stencil on N16, cut along x, machine coordinates', fontsize=9)
        pdf.savefig(f)
        plt.close(f)


def write(name, layer, places):
    """The order: one Gerber with openings, window and holes, one with the outline."""
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    edge, holes, w = foil()
    if isinstance(layer, str):  # a foreign layer: our round holes with numbers of apertures that it does not use
        n = 1 + max([9, *(int(i) for i in re.findall(r'%ADD(\d+)', layer))])
        D = sorted({h[2] for h in [*holes, w]})
        ours = [f'%ADD{n + i}C,{v:g}*%' for i, v in enumerate(D)] + [
            q for x, y, v in [*holes, w] for q in (f'D{n + D.index(v)}*', f'X{round(x * 1e6)}Y{round(y * 1e6)}D03*')
        ]
        text = '\n'.join([layer, '%LPD*%', *ours, 'M02*', ''])
    else:
        text = gerber('Paste,Top', [*layer, *holes, w])
    (d / f'{name}-stencil.gbr').write_text(text, encoding='utf-8', newline='\n')
    (d / f'{name}-stencil-edge.gbr').write_text(gerber('Profile,NP', [], [edge]), encoding='utf-8', newline='\n')
    (d / 'order.txt').write_text(
        f"""Laser cut stencil without a frame, {edge[1][0] - edge[0][0]:.1f} x {edge[2][1] - edge[0][1]:.1f} mm, stainless steel 0.12 mm, one piece.
Custom size, outline in {name}-stencil-edge.gbr. Openings as drawn, do not change or shrink them. No fiducials of the maker: the round window of {WINDOW:g} mm is ours.
Round holes at the two short ends are cut too. Electropolished if offered. Deliver flat, do not fold.
{places} openings.
""",
        encoding='utf-8',
        newline='\n',
    )


def board(P, place):
    """The trial board: a carrier with bare pads and marks. It is printed, measured, wiped clean and used again."""
    d = OUT / 'P03-trial'
    c = [(x, y, w + 0.1, h + 0.1) for x, y, w, h in P]
    m = [(x, y, 1.0) for x, y in MARKS]
    E = [(-80, -60), (80, -60), (80, 60), (-80, 60)]
    for n, t in (
        ('F_Cu', gerber('Copper,L1,Top', [*c, *m])),
        (
            'F_Mask',
            gerber(
                'Soldermask,Top',
                [*((x, y, w + 0.1, h + 0.1) for x, y, w, h in c), *((x, y, 3.0) for x, y in MARKS)],
                polarity='Negative',
            ),
        ),
        ('Edge', gerber('Profile,NP', [], [E])),
    ):
        (d / f'P03-board-{n}.gbr').write_text(t, encoding='utf-8', newline='\n')
    with open(d / 'pads.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['x_mm', 'y_mm', 'width_mm', 'height_mm', 'volume_mm3', 'height_wanted_mm'])
        w.writerows(
            (round(x, 3), round(y, 3), a, b, round(a * b * T, 4), T)
            for x, y, a, b in ((x, y, round(a, 3), round(b, 3)) for x, y, a, b in P)
        )
    (d / 'board.txt').write_text(
        'Trial board for P03: 160 x 120 x 2.0 mm, one copper layer, matt solder mask, HASL free of lead or better ENIG, no holes, 5 pieces.\n'
        'The openings of the mask at the three marks are 3 mm wide, so nothing but the mark itself is bright in the window.\n',
        encoding='utf-8',
        newline='\n',
    )


def tables():
    with open(OUT / 'frame.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['part', 'quantity', 'material_or_kind', 'size_mm', 'place_x0_y0_z0_x1_y1_z1', 'what'])
        for n, m, b, s in FRAME:
            w.writerow(
                [
                    n,
                    1,
                    m,
                    ' x '.join(f'{v:g}' for v in sorted((round(b[3 + i] - b[i], 1) for i in range(3)), reverse=True)),
                    ' '.join(f'{v:g}' for v in b),
                    s,
                ]
            )
        for n, k, s in SCREWS:
            w.writerow([n, k, 'bought', '', '', s])
        for side, y, z, s in HANGER:
            w.writerow([f'Cassette hanger {side}', 1, 'extra hole', '', f'y {y:g} z {z:g}', s])


def main():
    OUT.mkdir(exist_ok=True)
    if len(sys.argv) >= 5 and not sys.argv[1].startswith('--'):
        name, file, x, y, *t = sys.argv[1:]
        text, P = moved(pathlib.Path(file).read_text(encoding='utf-8'), float(x), float(y), int(t[0]) if t else 0)
        bad = check(P)
        if not bad:
            write(name, text, len(P))
        [print('  ', b) for b in bad[:20]]
        print(f'stencil {name}: {len(P)} places | wrong {len(bad)}')
        return bad
    P, place = trial()
    bad = check(P)
    if '--test' in sys.argv:
        W = window()
        far = [
            (n, m, tuple(v + (30 if i in (0, 3) and n.startswith('Clamp bar') else 0) for i, v in enumerate(b)), s)
            for n, m, b, s in FRAME
        ]
        low = [(n, m, tuple(v - (12 if i in (2, 5) else 0) for i, v in enumerate(b)), s) for n, m, b, s in FRAME]
        text, Q = moved(gerber('Paste,Top', [(1, 2, 0.5, 0.6), (3, -4, 1.0)]), 10, 20, 90)
        faults = dict(
            unspoilt=not bad,
            fine=check([(0, 0, 0.2, 0.25)]),
            outside=check([(0, 75, 1, 1)]),
            side=check([(79, 0, 1, 1)]),
            window=check(P, [(W[0][0], W[0][1]), (W[1][0] + 1, W[1][1])]),
            under_bar=check(P, [(900.0, W[0][1])] * 2),
            bar_in_hanger=check(P, frame=far),
            frame_too_low=check(P, frame=low),
            moved=Q == [(8.0, 21.0), (14.0, 23.0)] and 'R,0.6X0.5' in text,
        )
        lost = [k for k, v in faults.items() if not v]
        print(f'stencil: {len(faults)} trials with planted faults | not noticed: {lost or "none"}')
        return lost
    write('P03-trial', P, len(P))
    board(P, place)
    tables()
    draw(P, place)
    t = tension()
    [print('  ', b) for b in bad[:20]]
    print(
        f'stencil P03-trial: {len(P)} openings, window at {window()[0][0]:g} {window()[0][1]:g}, tension {t["per_cm"]:.0f} N/cm by {PULL} springs of {t["F"]:.0f} N '
        f'({t["shear"]:.0f} N/mm2 in the wire, {t["foil"]:.0f} N/mm2 in the foil) | wrong {len(bad)}'
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
