"""Manufacturing data for the passive circuit boards: Gerber X2 copper, mask and outline, Excellon drill, parts list and net list in Boards/<name>/.
Every board is checked here: one connected copper island per net, at least 0.2 mm between nets, 0.5 mm to the edge, 1 mm around screw heads.
"""

import csv, pathlib, sys

sys.dont_write_bytecode = True
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Boards'


class Board:
    """Coordinates in mm from the board centre, x and y as in the machine drawing."""

    def __init__(s, name, size, t, note, qty=1, screws=(), head=8.0):
        s.name, s.size, s.t, s.note, s.qty, s.screws, s.head = name, size, t, note, qty, screws, head
        s.items = []
        s.holes = [(x, y, d, 0) for x, y, d in screws]
        s.parts = []
        s.marks = []

    def pad(s, net, x, y, w, h, layer='F', mask=True):
        s.items.append((net, layer, 'rect', (x, y, w, h), mask))

    def track(s, net, pts, w=0.4, layer='F'):
        s.items.append((net, layer, 'line', (pts, w), False))

    def hole(s, net, x, y, d=1.2, ring=2.4, mask=True):
        s.holes.append((x, y, d, 1))
        [s.items.append((net, l, 'disc', (x, y, ring), mask)) for l in 'FB']

    def via(s, net, x, y):
        s.hole(net, x, y, 0.4, 0.9, False)

    def res(s, ref, value, a, b, x, y, vertical=False, L=1.6, W=0.8):
        """Chip resistor: pads 0.7 of the body length apart."""
        g = L / 2
        p = (W, 0.8) if vertical else (0.8, W)
        q = vertical or -1  # vertical is 1 or -1: the side where the first end lies
        for net, k in ((a, q), (b, -q)):
            s.pad(net, x + (0 if vertical else k * g), y + (k * g if vertical else 0), *p)
        s.parts.append((ref, value, '0603' if L == 1.6 else '1206', x, y, 90 if vertical else 0))

    def shape(s, i):
        _, _, k, g, _ = i
        return (
            box(g[0] - g[2] / 2, g[1] - g[3] / 2, g[0] + g[2] / 2, g[1] + g[3] / 2)
            if k == 'rect'
            else LineString(g[0]).buffer(g[1] / 2) if k == 'line' else Point(g[0], g[1]).buffer(g[2] / 2)
        )

    def check(s):
        err = []
        W, L = s.size
        lay = {l: {} for l in 'FB'}
        edge = box(-W / 2 + 0.5, -L / 2 + 0.5, W / 2 - 0.5, L / 2 - 0.5)
        keep = (
            unary_union([Point(x, y).buffer(s.head / 2 + 1) for x, y, _ in s.screws]) if s.screws else Point(1e6, 1e6)
        )
        for i in s.items:
            lay[i[1]].setdefault(i[0], []).append(s.shape(i))
        for l, nets in lay.items():
            u = {n: unary_union(v) for n, v in nets.items()}
            k = list(u)
            for a in range(len(k)):
                if not edge.contains(u[k[a]]):
                    err.append(f'{k[a]} too near the edge on {l}')
                if u[k[a]].intersects(keep):
                    err.append(f'{k[a]} under a screw head on {l}')
                for b in range(a):
                    d = u[k[a]].distance(u[k[b]])
                    d < 0.2 - 1e-6 and err.append(f'{k[a]} and {k[b]} {d:.2f} mm apart on {l}')
            lay[l] = u
        vias = [Point(x, y).buffer(d / 2) for x, y, d, p in s.holes if p]
        for n in {i[0] for i in s.items}:  # islands of one net, joined through plated holes
            P = [
                (l, g)
                for l in 'FB'
                if n in lay[l]
                for g in (lay[l][n].geoms if lay[l][n].geom_type == 'MultiPolygon' else [lay[l][n]])
            ]
            par = list(range(len(P)))

            def f(i):
                while par[i] != i:
                    i = par[i]
                return i

            for v in vias:
                t = [i for i, (_, g) in enumerate(P) if g.intersects(v)]
                for i in t[1:]:
                    par[f(i)] = f(t[0])
            if len({f(i) for i in range(len(P))}) > 1:
                err.append(f'{n} is in {len({f(i) for i in range(len(P))})} pieces')
        return err

    def write(s):
        D = OUT / s.name
        D.mkdir(parents=True, exist_ok=True)
        W, L = s.size
        c = lambda v: f'{round(v * 1e6):d}'

        def ger(fn, func, items, pol='Positive', grow=0.0):
            ap = {}
            body = []

            def sel(k):
                return ap.setdefault(k, len(ap) + 10)

            for _, _, k, g, _ in items:
                if k == 'line':
                    d = sel(('C', round(g[1], 4)))
                    body.append(f'D{d}*')
                    body += [f'X{c(x)}Y{c(y)}D0{2 if n == 0 else 1}*' for n, (x, y) in enumerate(g[0])]
                else:
                    d = sel(
                        ('C', round(g[2] + grow, 4))
                        if k == 'disc'
                        else ('R', round(g[2] + grow, 4), round(g[3] + grow, 4))
                    )
                    body += [f'D{d}*', f'X{c(g[0])}Y{c(g[1])}D03*']
            ad = [f'%ADD{n}{k[0]},{"X".join(f"{v:g}" for v in k[1:])}*%' for k, n in ap.items()]
            (D / fn).write_text(
                '\n'.join(
                    [
                        '%TF.GenerationSoftware,Build32,boards.py*%',
                        f'%TF.FileFunction,{func}*%',
                        f'%TF.FilePolarity,{pol}*%',
                        '%FSLAX46Y46*%',
                        '%MOMM*%',
                        '%LPD*%',
                        *ad,
                        'G01*',
                        *body,
                        'M02*',
                        '',
                    ]
                ),
                newline='\n',
            )

        for l, n, side in (('F', 1, 'Top'), ('B', 2, 'Bot')):
            ger(f'{s.name}-{l}_Cu.gbr', f'Copper,L{n},{side}', [i for i in s.items if i[1] == l])
            ger(
                f'{s.name}-{l}_Mask.gbr',
                f'Soldermask,{side}',
                [i for i in s.items if i[1] == l and i[4]],
                'Negative',
                0.1,
            )
        r = [(-W / 2, -L / 2), (W / 2, -L / 2), (W / 2, L / 2), (-W / 2, L / 2), (-W / 2, -L / 2)]
        ger(f'{s.name}-Edge.gbr', 'Profile,NP', [('', '', 'line', (r, 0.1), False)])
        for plated, fn in ((1, 'PTH'), (0, 'NPTH')):
            hs = [h for h in s.holes if h[3] == plated]
            ds = sorted({h[2] for h in hs})
            (D / f'{s.name}-{fn}.drl').write_text(
                '\n'.join(
                    [
                        'M48',
                        'METRIC,TZ',
                        *[f'T{n}C{d:.3f}' for n, d in enumerate(ds, 1)],
                        '%',
                        'G90',
                        'G05',
                        *[
                            v
                            for n, d in enumerate(ds, 1)
                            for v in [f'T{n}'] + [f'X{h[0]:.3f}Y{h[1]:.3f}' for h in hs if h[2] == d]
                        ],
                        'M30',
                        '',
                    ]
                ),
                newline='\n',
            )

        def tab(fn, head, rows):
            with open(D / fn, 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f, lineterminator='\n')
                w.writerow(head)
                w.writerows(rows)

        tab(
            'parts.csv',
            ['ref', 'value', 'body', 'x', 'y', 'turn'],
            [(a, b, k, round(x, 3), round(y, 3), t) for a, b, k, x, y, t in s.parts],
        )
        tab(
            'nets.csv',
            ['net', 'layer', 'shape', 'x', 'y'],
            [(n, l, k, *(map(lambda v: round(v, 3), g[:2] if k != 'line' else g[0][0]))) for n, l, k, g, _ in s.items],
        )
        (D / 'order.txt').write_text(
            f'{s.name}: {W:g} x {L:g} x {s.t:g} mm FR-4, 2 layers, 35 um copper, gold finish, {s.qty} fitted, order 5.\n{s.note}\n',
            encoding='utf-8',
            newline='\n',
        )


def S(m, name):
    """The screw holes the assembly drawing puts through this board, from its centre."""
    import json

    p = next(p for p in json.loads((H / 'data/source.json').read_text())[m]['parts'] if p['name'] == name)
    r = [h for h in csv.DictReader(open(H / 'Machines' / m / 'holes.csv', encoding='utf-8')) if h['name'] == name]
    assert r, name
    return [
        (round(float(h['x']) - p['centre'][0], 3), round(float(h['y']) - p['centre'][1], 3), float(h['dia'])) for h in r
    ]


def fan(b, nets, src, dst, layer='F', w=0.4, d=1.2, ring=2.4):
    """Straight then slanted tracks from contacts to a row of wire holes."""
    for n, (x, y), (X, Y) in zip(nets, src, dst):
        k = y + (Y - y) * 0.35
        b.track(n, [(x, y), (x, k), (X, Y)], w, layer)
        b.hole(n, X, Y, d, ring)


def all_boards():
    B = []
    b = Board(
        'A-Lead-comb-receiver',
        (270, 44),
        1.6,
        'Glue to a 4.4 mm glass-epoxy plate to make the 6 mm card. Each terminal lies on a force pad and a sense pad, so the test leads drop out of the reading. Solder the four leads from below.',
        screws=S('A-Lead-comb', 'receiver card'),
    )
    for s, n in ((-1, 'left'), (1, 'right')):
        for k, q in ((-1, 'force'), (1, 'sense')):
            x = s * 122 + k * 3.15
            b.pad(f'{n} {q}', x, 0, 5.7, 4)
            b.track(f'{n} {q}', [(x, 0), (x, k * 14), (s * 131, k * 14)], 1.0)
            b.hole(f'{n} {q}', s * 131, k * 14)
    B.append(b)
    b = Board(
        'C-Forge-golden-bridge',
        (160, 120),
        1.6,
        'On a 1.4 mm backing sheet to make the 3 mm height. 64 groups of eight contacts, 2 mm apart. 1 and 8 are ground, 2, 3, 4 go in and 7, 6, 5 come out through 100 ohm. Contact 5 has 1 kohm to ground. The loads on 6 and 7 stand for the row and the column, so the tester knows which group it stands on.',
        screws=S('C-Forge-verification', 'golden bridge'),
        head=6.0,
    )
    code = ['100', '150', '220', '330', '470', '680', '1k', '2k2']
    for r in range(8):
        f = -1 if r < 4 else 1
        v = (r - 3.5) * 15  # resistors point away from the screws on the middle line
        for k in range(8):
            u = (k - 3.5) * 20
            N = f'{r + 1}{k + 1}'
            X = [u - 7 + 2 * i for i in range(8)]
            for i, x in enumerate(X, 1):
                b.pad('ground' if i in (1, 8) else f'{N}.{i}', x, v, 1.2, 2.0)
            for n, (a, z, d) in enumerate(((4, 5, 4.6), (3, 6, 5.25), (2, 7, 5.9))):
                xa, xz = X[a - 1], X[z - 1]
                b.track(f'{N}.{a}', [(xa, v), (xa, v + f * 2.1)], 0.3)
                b.res(f'R{N}{n + 1}', '100 ohm 1%', f'{N}.{a}', f'{N}.{z}', xa, v + f * 2.9, -f)
                b.track(f'{N}.{z}', [(xa, v + f * 3.7), (xa, v + f * d), (xz, v + f * d), (xz, v - f * 1.6)], 0.3)
                b.res(f'L{N}{n + 1}', ('1k', code[r], code[k])[n] + ' ohm 1%', f'{N}.{z}', 'ground', xz, v - f * 2.1, f)
            b.track('ground', [(X[4], v - f * 2.9), (X[7], v - f * 2.9), (X[7], v + f * 2.6)], 0.3)
            b.track('ground', [(X[0], v), (X[0], v + f * 2.6)], 0.3)
            for x in (X[0], X[7]):
                b.via('ground', x, v + f * 2.6)
                b.track('ground', [(x, v + f * 2.6), (x, v)], 0.6, 'B')
        b.track('ground', [(-77, v), (77, v)], 0.6, 'B')
    for x in (-60, 60):
        b.track('ground', [(x, -52.5), (x, 52.5)], 0.8, 'B')
    for n, (x, y) in enumerate(((-60, -52.5), (60, 52.5)), 1):
        b.items.append((f'camera mark {n}', 'F', 'disc', (x, y, 1.0), True))
    B.append(b)
    b = Board(
        'C-Passive-reference-bank',
        (58, 80),
        1.6,
        'Two references for each decision limit of the study: 97.6 and 100 ohm around 98 ohm, 10 and 12 megohm around 11 megohm. Four wires to each. Keep it clean: finger marks upset the megohm readings.',
        screws=[(-24.5, -35, 4.5), (24.5, 35, 4.5), (-24.5, 35, 3.4), (24.5, -35, 3.4)],
        head=7.0,
    )
    for n, (v, t) in enumerate(
        (
            ('97.6 ohm 0.1%', 'below limit'),
            ('100 ohm 0.1%', 'above limit'),
            ('10 Mohm 1%', 'not open'),
            ('12 Mohm 1%', 'open'),
        )
    ):
        y = -21 + 14 * n
        b.res(f'R{n + 1}', v, f'{t} a', f'{t} b', 0, y, L=3.2, W=1.6)
        for s, e in ((-1, 'a'), (1, 'b')):
            for q in (-1, 1):
                b.track(f'{t} {e}', [(s * 1.6, y), (s * 6, y + q * 2.54), (s * 22, y + q * 2.54)], 0.5)
                b.hole(f'{t} {e}', s * 22, y + q * 2.54)
    B.append(b)
    b = Board(
        'C-Receiver-interposer',
        (112, 74),
        1.6,
        'Glue to a 2.4 mm glass-epoxy plate to make the 4 mm height. The ten probe sleeves are soldered into the inner holes, the wires to the test terminals into the outer ones. Row A is the 18 mm socket, row B the 2.54 mm socket. Check the outside diameter of the sleeve before ordering: the holes are 1.5 mm.',
    )
    for n in range(5):
        x = -36 + 18 * n
        b.hole(f'A{n + 1}', x, -20, 1.5, 2.1)
        b.track(f'A{n + 1}', [(x, -20), (x, -33)])
        b.hole(f'A{n + 1}', x, -33)
        x = -5.08 + 2.54 * n
        b.hole(f'B{n + 1}', x, 20, 1.5, 2.1)
        fan(b, [f'B{n + 1}'], [(x, 20)], [(2 * x, 33)])
    B.append(b)
    for k, (p, q) in enumerate(((18.0, 14.0), (2.54, 10.0))):
        b = Board(
            f'C-Receiver-contact-{k}',
            (84, 8),
            1.0,
            'Lies in the socket of the cassette, contact pads up. Wires go to the five holes at the ends of the tracks, soldered from below.',
            screws=S('C-Receiver-adapter', f'Contact board {k}'),
            head=5.5,
        )
        for n in range(5):
            x = (n - 2) * p
            b.pad(f'{n + 1}', x, 0.6, 1.6, 3.0)
            if k:
                X = (n - 2) * 5.08
                b.hole(f'{n + 1}', X, -2.3, 0.8, 1.5)
                b.track(f'{n + 1}', [(x, 0.6), (x, -1.0), (X, -2.3)], 0.25)
            else:
                X = x + (4 if 0 < n < 4 else -3.5 if n == 0 else -4)
                b.hole(f'{n + 1}', X, -2.3, 0.8, 1.5)
                b.track(f'{n + 1}', [(x, 0.6), (X, 0.6), (X, -2.3)], 0.4)
        B.append(b)
    b = Board(
        'C-Offline-spring-connector',
        (80, 70),
        1.6,
        'On a 4.4 mm glass-epoxy plate. Sixteen Harwin P70-1000045R spring pins touch the pads under the card case. Wires from below.',
        screws=[(-35, -30, 4.5), (35, 30, 4.5)],
    )
    for n in range(16):
        r, c = divmod(n, 8)
        x = -21 + 6 * c
        y = (-6, 6)[r]
        s = (-1, 1)[r]
        b.items.append((f'{n + 1}', 'F', 'disc', (x, y, 2.2), True))
        b.parts.append((f'P{n + 1}', 'Harwin P70-1000045R', 'spring pin', x, y, 0))
        b.track(f'{n + 1}', [(x, y), (x, s * 22)], 0.6)
        b.hole(f'{n + 1}', x, s * 22)
    B.append(b)
    b = Board(
        'S-Utility-reader',
        (130, 36),
        1.6,
        'Glued into a slot of the 19 mm glass-epoxy block. The four probe sleeves are soldered into the lower holes. The ID pin reads a resistor in the reference unit through 10 kohm from the 10 V reference.',
    )
    for x, n in ((-48, 'Return'), (-24, 'Sense'), (24, 'Data'), (48, 'ID')):
        b.hole(n, x, -8, 1.5, 2.4)
        b.track(n, [(x, -8), (x, 12)], 0.6)
        b.hole(n, x, 12)
    b.res('R1', '10 kohm 0.1%', 'ID', '10 V', 52, 4, L=3.2, W=1.6)
    b.track('ID', [(48, 4), (50.4, 4)], 0.6)
    b.track('10 V', [(53.6, 4), (58, 4), (58, 12)], 0.6)
    b.hole('10 V', 58, 12)
    B.append(b)
    for name, W, strings, pitch in (
        ('LED-bar-28', 28, (0.0,), 4.0),
        ('LED-bar-45', 45, (-10.8, 10.8), 3.4),
    ):  # lamps for the cameras: six white LEDs in a row and one resistor on 24 V, 47 mA for each row
        b = Board(
            name,
            (W, 13),
            1.6,
            'White LEDs 2835, 4000 K, 60 mA type. Runs at 47 mA: 0.9 W in the LEDs and 0.27 W in the resistor of each row. Glue to an aluminium back with thermal tape. Switched by a 0.5 A output.',
            qty=13 if W == 28 else 2,
        )
        for s, c in enumerate(strings):
            N = [f'24 V {s}', *(f'{s}.{i}' for i in range(1, 6)), f'{s} R', f'0 V {s}']
            X = [c + (i - 2.5) * pitch for i in range(6)]
            for i, x in enumerate(X):
                u = 1 if i % 2 == 0 else -1
                b.res(f'D{s}{i + 1}', 'white LED 2835, 3.05 V', N[i], N[i + 1], x, -1.0, vertical=u, L=2.8, W=1.8)
                if i < 5:
                    y = -1.0 - u * 1.4
                    b.track(N[i + 1], [(x, y), (X[i + 1], y)], 0.5)
            top = 0.4
            b.pad(N[6], X[5], 3.6, 1.2, 2.4)
            b.pad(N[7], X[5] - 3.4, 3.6, 1.2, 2.4)
            b.parts.append((f'R{s + 1}', '120 ohm 1%, 0.5 W', '1210', X[5] - 1.7, 3.6, 0))
            b.track(N[6], [(X[5], top), (X[5], 3.6)], 0.5)
            b.track(N[0], [(X[0], top), (X[0], 3.8)], 0.5)
            b.hole(N[0], X[0], 3.8, 1.0, 2.0)
            b.track(N[7], [(X[5] - 3.4, 3.6), (X[5] - 6.8, 3.8)], 0.5)
            b.hole(N[7], X[5] - 6.8, 3.8, 1.0, 2.0)
        B.append(b)
    b = Board(
        'AS5600-14',
        (14, 14),
        1.6,
        'Magnetic angle chip AS5600 (SOIC-8) in the middle, 1 to 2 mm from a 6 mm magnet on the end of the shaft. Runs on 5 V, analogue output 0 to 5 V. Capacitors 100 nF at the supply and 1 uF at the 3.3 V pin.',
        qty=2,
    )
    P = [
        ('5 V', -1.905, -2.7),
        ('3.3 V', -0.635, -2.7),
        ('OUT', 0.635, -2.7),
        ('0 V', 1.905, -2.7),
        ('PGO', 1.905, 2.7),
        ('SDA', 0.635, 2.7),
        ('SCL', -0.635, 2.7),
        ('0 V', -1.905, 2.7),
    ]  # pins 1 to 8; pin 8 to 0 V sets the direction
    for n, x, y in P:
        b.pad(n, x, y, 0.6, 1.6)
    b.parts.append(('U1', 'AS5600', 'SOIC-8', 0, 0, 0))
    b.res('C1', '100 nF', '5 V', '0 V', -4.6, -0.6, vertical=-1)
    b.res('C2', '1 uF', '3.3 V', '0 V', -2.9, -0.3, vertical=-1)
    b.track('5 V', [(-1.905, -2.7), (-1.905, -4.6), (-4.6, -4.6)], 0.4)
    b.track('5 V', [(-4.6, -1.4), (-4.6, -5.0)], 0.4)
    b.hole('5 V', -4.6, -5.0, 0.9, 1.8)
    b.track('3.3 V', [(-0.635, -2.7), (-0.635, -1.1), (-2.9, -1.1)], 0.3)
    b.track('0 V', [(-4.6, 0.2), (-4.6, 2.7), (-1.905, 2.7)], 0.4)
    b.track('0 V', [(-2.9, 0.5), (-2.9, 2.7)], 0.4)
    b.track('0 V', [(1.905, -2.7), (3.6, -2.7), (3.6, 4.9), (-1.905, 4.9), (-1.905, 2.7)], 0.4)
    b.track('0 V', [(3.6, -2.7), (3.6, -5.0)], 0.4)
    b.hole('0 V', 3.6, -5.0, 0.9, 1.8)
    b.track('OUT', [(0.635, -2.7), (0.635, -5.2)], 0.3)
    b.hole('OUT', 0.4, -5.2, 0.9, 1.8)
    B.append(b)
    return B


def draw(B):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(OUT / 'boards.pdf', metadata={'CreationDate': None}) as pdf:
        for b in B:
            f, a = plt.subplots(figsize=(11.69, 8.27))
            W, L = b.size
            a.set_aspect('equal')
            a.add_patch(plt.Rectangle((-W / 2, -L / 2), W, L, fill=False))
            for i in sorted(b.items, key=lambda i: i[1]):
                x, y = b.shape(i).exterior.xy
                a.fill(x, y, color='tab:red' if i[1] == 'F' else 'tab:blue', alpha=0.75 if i[1] == 'F' else 0.3, lw=0)
            for x, y, d, p in b.holes:
                a.add_patch(plt.Circle((x, y), d / 2, color='white' if p else 'grey', lw=0))
            for r in b.parts if len(b.parts) < 40 else []:
                a.text(r[3], r[4], r[0], fontsize=5, ha='center', va='center')
            a.set_xlim(-W / 2 - 3, W / 2 + 3)
            a.set_ylim(-L / 2 - 3, L / 2 + 3)
            a.set_title(
                f'{b.name}: {W:g} x {L:g} x {b.t:g} mm. Red: top copper, blue: bottom copper, grey: screw holes',
                fontsize=9,
            )
            f.text(0.05, 0.03, b.note + ' Not released until signed by a competent person.', fontsize=7, wrap=True)
            pdf.savefig(f)
            plt.close(f)


if __name__ == '__main__':
    B = all_boards()
    bad = 0
    for b in B:
        e = b.check()
        bad += len(e)
        b.write()
        print(
            f'{b.name:28} {b.size[0]:g}x{b.size[1]:g} nets {len({i[0] for i in b.items}):4} holes {len(b.holes):4} parts {len(b.parts):4}',
            'clean' if not e else e[:6],
        )
    if '--draw' in sys.argv:
        draw(B)
    sys.exit(1 if bad else 0)
