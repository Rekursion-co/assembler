"""The first product of the line, chosen for finding F44: the sensor board SB8 with five leads. It joins up to eight 24 V sensors to one DIO8 module and shows each of them with a lamp.
Every machine rail of the next Assembler can use one. Writes Product/SB8: Gerber and drill files, stencil openings, places of the parts, list of parts, leads and a drawing.

python src/product.py            writes the files and checks them. Exit code 1 if a check fails
python src/product.py --faults   puts mistakes into the board. Every one has to be found

Checks: distance between nets, every net in one piece, every pin on its net, paste on its pads, parts inside the reach of N08, marks where the cameras of N08 look, a test pad under each contact of C-Passive-scanner, pads for the paste in the picture of N16.
Writes Control/references.json: which contacts have to be joined on a good board, and where the paste camera finds its pads.
"""

import copy, csv, json, math, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
import shapely, shapely.affinity
import shapely.geometry as G
from shapely.ops import unary_union as join

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Product/SB8'
W, D, THICK = 160.0, 120.0, 2.0  # mm, the board that the carrier of N16, N18, N08 and N09 is drawn for
GAP, RING, EDGE = 0.3, 0.3, 1.0  # mm: smallest gap between nets, ring round a hole, copper to the edge
MARKS = ((-70.0, -50.0), (70.0, -50.0), (70.0, 50.0))  # where the list of N08 reads them
TEST = (
    'S1',
    '24V',
    '0V',
    'S4',
    'S8',
)  # nets under the five contacts on each side of C-Passive-scanner, from y 16 down to -16. The same on both sides, so a turned board gives the same map
PAD = 3.0  # mm: test pad
PRINTS = [
    (x, y) for y in (-6.0, 6.0) for x in (30.5, 34.0, 37.5)
]  # six pads as large as those of a lamp, in the picture of the paste camera of N16, beside the rams of the scanner. Once more after half a turn
VIEW = (40.0, 22.5)  # mm: what that camera sees, Control/sight.csv
LINE, POWER = 0.5, 1.2  # mm: width of a signal and of the 24 V line
BARE = (2.54, 2.92)  # mm: sheet ATS-639004500 for terminal 43030-0001
SMD = (1.0, 1.3, 2.0)  # mm: pad 0805 along and across, distance of the two pads
PARTS = {  # letter: what, maker, order code, how many mm from pin to pin, price source stands in inputs/prices.csv
    'D': (
        'LED 0805 green, 2 V, visible at 2 mA. In its tape the cathode lies on the side of the round holes',
        'any',
        'LED 0805 green',
    ),
    'R': ('resistor 10 kOhm 0805 5 %, 48 mW of 125 mW used', 'any', '10k 0805'),
    'J': ('header 3 pins, 3 mm, one row, through the board', 'Molex', '43650-0300'),
    'J9': ('header 10 pins, 3 mm, one row, through the board', 'Molex', '43650-1000'),
}
FEED = {'D': 1, 'R': 2}  # feeder of N08
LOAD = -435.0  # mm: the slide of C-Passive-scanner takes the contacts so far over the board, in its own directions


class Board:
    def __init__(s):
        s.top, s.low = C.defaultdict(list), C.defaultdict(list)  # net -> copper
        s.pins, s.holes, s.mask, s.paste, s.place = {}, [], [], [], []
        s.tests = []  # test pads: net, x, y
        s.prints = []  # pads that only show how well the paste was printed
        s.keep = []  # no copper of the lower side here

    def line(s, net, *pts, w=LINE, low=False):
        (s.low if low else s.top)[net].append(G.LineString(pts).buffer(w / 2, cap_style=1, join_style=1))

    def pin(s, ref, n, net, x, y, hole=1.02, pad=1.9):
        """A pin through the board. Hole 1.02 mm as the maker asks for these headers."""
        p = G.Point(x, y).buffer(pad / 2)
        s.top[net].append(p)
        s.low[net].append(p)
        s.holes.append((hole, x, y, net))
        s.pins[f'{ref}.{n}'] = (net, x, y)
        s.mask.append(('both', p.buffer(0.05)))

    def via(s, net, x, y):
        for L in (s.top, s.low):
            L[net].append(G.Point(x, y).buffer(0.6))
        s.holes.append((0.5, x, y, net))

    def test(s, net, x, y):
        """A round pad for a contact of the scanner, without paste."""
        p = G.Point(x, y).buffer(PAD / 2)
        s.top[net].append(p)
        s.tests.append((net, x, y))
        s.mask.append(('top', p.buffer(0.05)))

    def chip(s, ref, a, b, x, y):
        """Two pads side by side. Pin 1 stands left, for a lamp it is the anode."""
        p, q, d = SMD
        for n, net, u in ((1, a, x - d / 2), (2, b, x + d / 2)):
            pad = G.box(u - p / 2, y - q / 2, u + p / 2, y + q / 2)
            s.top[net].append(pad)
            s.pins[f'{ref}.{n}'] = (net, u, y)
            s.mask.append(('top', pad.buffer(0.05)))
            s.paste.append(pad.buffer(-0.05, join_style=2))
        s.place.append((ref, x, y, 0.0))

    def lamp(s, i, net, x, y):
        """Lamp and resistor from a net to 0 V, to the right of the line."""
        s.chip(f'D{i}', net, f'L{i}', x + SMD[2] / 2, y)
        s.chip(f'R{i}', f'L{i}', '0V', x + SMD[2] * 1.5 + 1.4, y)
        s.line(f'L{i}', (x + SMD[2], y), (x + SMD[2] + 1.4, y))
        s.line('0V', (x + SMD[2] * 2 + 1.4, y), (x + SMD[2] * 2 + 3.2, y))
        s.via('0V', x + SMD[2] * 2 + 3.2, y)


def design():
    b = Board()
    top, low, bus = 46.0, -46.0, 52.0
    X = [17.0 * (i - 3.5) for i in range(8)]
    b.line('24V', (X[7] - 3, bus), (-68, bus), (-68, -28), (-13.5, -28), (-13.5, low), w=POWER)
    for i, x in enumerate(X, 1):
        net = f'S{i}'
        for n, (e, u) in enumerate((('24V', x - 3), (net, x), ('0V', x + 3)), 1):
            b.pin(f'J{i}', n, e, u, top)
        b.line('24V', (x - 3, top), (x - 3, bus), w=POWER)
        k = min(i, 9 - i)  # the outer lines run below the inner ones, so none crosses another
        level, to = -26 + 4.0 * k, -13.5 + 3.0 * i
        go = {1: (19.5, 17, -55), 8: (19.5, 15, 64)}.get(i)  # S1 and S8 make room for the test pads
        b.line(net, (x, top), *([(x, go[0]), (go[2], go[1]), (go[2], level)] if go else [(x, level)]), (to, level), (to, low))  # fmt: skip
        b.lamp(i, net, x, 22)
    for n, e in enumerate(['24V', *(f'S{i}' for i in range(1, 9)), '0V'], 1):
        b.pin('J9', n, e, -16.5 + 3.0 * n, low)
    b.lamp(9, '24V', -68, 0)
    for n, net in enumerate(TEST):
        y = 16.0 - 8 * n
        b.test(net, 58.0, y)
        b.test(net, -58.0, y)
        # from pad to pad along the lower side, up at both ends and at the line of the net
        a, c = {'S1': (-55, 61), '0V': (-60.8, 61)}.get(net, (-61, 61))
        b.line(net, (-58, y), (a, y))
        b.line(net, (58, y), (c, y))
        if net != '0V':
            b.line(net, (a, y), (c, y), low=True)
        [b.via(net, u, y) for u in (a, c) if (net, u) != ('0V', -60.8)]
    for x, y in [*PRINTS, *((-x, -y) for x, y in PRINTS)]:
        p = G.box(x - SMD[0] / 2, y - SMD[1] / 2, x + SMD[0] / 2, y + SMD[1] / 2)
        b.top[f'print {x:g} {y:g}'].append(p)
        b.mask.append(('top', p.buffer(0.05)))
        b.paste.append(p.buffer(-0.05, join_style=2))
        b.prints.append((x, y))
    b.line('24V', (-68, 8), (-61, 8))
    b.via('S4', -8.5, -8)
    b.line('S8', (61, -16), (64, -16))
    b.bolts = [(x, y) for x in (-74.0, 74.0) for y in (-36.0, 36.0)]
    b.keep = [G.Point(p).buffer(4.5) for p in b.bolts] + [G.Point(p).buffer(1.6) for p in MARKS]
    for p in b.bolts:
        b.holes.append((3.2, *p, ''))
    for p in MARKS:
        b.top['mark'].append(G.Point(p).buffer(0.5))
        b.mask.append(('top', G.Point(p).buffer(1.5)))
    return b


def close(b):
    """The lower side is one area of 0 V round everything else."""
    other = [p.buffer(GAP + 0.1) for n, L in b.low.items() if n != '0V' for p in L]
    area = G.box(-W / 2 + EDGE, -D / 2 + EDGE, W / 2 - EDGE, D / 2 - EDGE)
    b.low['0V'].append(area.difference(join([*other, *b.keep])))
    return b


def check(b):
    bad = []
    for side, L in (('top', b.top), ('low', b.low)):
        N = {n: join(v) for n, v in L.items()}
        K = sorted(N)
        for i, a in enumerate(K):
            if N[a].distance(G.box(-W / 2, -D / 2, W / 2, D / 2).exterior) < EDGE - 1e-6:
                bad.append(f'{side}: {a} too near to the edge')
            for c in K[i + 1 :]:
                d = N[a].distance(N[c])
                if d < GAP - 1e-6:
                    bad.append(f'{side}: {a} and {c} only {d:.2f} mm apart')
        if any(N[n].intersection(k).area > 1e-6 for n in N if n != 'mark' for k in b.keep):
            bad.append(f'{side}: copper round a screw or a mark')
    for net in sorted(
        {n for L in (b.top, b.low) for n in L if not n.startswith('print')} - {'mark'}
    ):  # one piece over both sides
        P = [
            (k, p)
            for k, L in enumerate((b.top, b.low))
            for p in getattr(join(L.get(net, [])), 'geoms', [join(L.get(net, []))])
            if not p.is_empty
        ]
        near = {0}
        grow = True
        while grow:
            grow = False
            for j in set(range(len(P))) - near:
                if any(
                    P[i][0] != P[j][0]
                    and any(
                        P[i][1].contains(q) and P[j][1].contains(q)
                        for q in (G.Point(x, y) for _, x, y, n in b.holes if n == net)
                    )
                    for i in near
                ):
                    near.add(j)
                    grow = True
        if len(near) < len(P):
            bad.append(f'net {net} is in {len(P) - len(near) + 1} pieces')
    want = nets()
    for pin, (net, x, y) in b.pins.items():
        if want.get(pin) != net:
            bad.append(f'{pin} is on {net}, the circuit says {want.get(pin)}')
        if not join(b.top[net]).contains(G.Point(x, y)):
            bad.append(f'{pin} has no copper')
    bad += [f'{p} is missing' for p in want if p not in b.pins]
    for h, x, y, net in b.holes:
        if net and not join(b.top[net]).buffer(1e-6).contains(G.Point(x, y).buffer(h / 2 + RING)):
            bad.append(f'hole at {x:g}, {y:g}: copper ring too thin')
    pads = join([p for n, L in b.top.items() for p in L])
    if any(not pads.contains(p) for p in b.paste) or len(b.paste) != 2 * len(b.place) + len(b.prints):
        bad.append('paste beside a pad')
    reach = json.loads((H / 'Control/plant.json').read_text(encoding='utf-8'))['machines']['N08']['axes']
    (x0, x1), (y0, y1) = reach['N08/X1']['limits'], reach['N08/Y3']['limits']
    for ref, x, y, _ in b.place:
        if not (x0 <= x <= x1 and y0 + 25 <= y <= y1 + 25):  # the tip stands at y 25 of the board when Y3 is at home
            bad.append(f'{ref} is out of reach for N08')
    for turned in (False, True):
        bad += [f'contact {n + 1} {side} of C-Passive-scanner stands on no pad' for (side, n), net in under(b, turned).items() if not net]  # fmt: skip
    if joined(b) != [(i, i) for i in range(5)] or joined(b) != joined(b, True):
        bad.append('the test pads do not show every contact, or a turned board gives another map')
    u, v = spot()
    for w in (1, -1):  # 2 mm for a camera that hangs beside its place
        n = sum(abs(x - w * u) < VIEW[0] / 2 - 2.5 and abs(y - w * v) < VIEW[1] / 2 - 2.5 for x, y in b.prints)
        if n < len(PRINTS):
            bad.append(f'the paste camera of N16 sees {n} pads, {len(PRINTS)} are needed')
    have = sorted((round(p.centroid.x, 2), round(p.centroid.y, 2)) for p in b.top['mark'])
    if have != sorted(MARKS):
        bad.append('a mark is not where N08 looks')
    return bad


def contacts():
    """Where the tips of C-Passive-scanner stand on the board when they are down: (side, number) -> x, y."""
    parts = {p['name']: p for p in json.loads((H / 'data/source.json').read_text(encoding='utf-8'))['C-Passive-scanner']['parts']}  # fmt: skip
    mid = parts['PCB']['centre']
    at = lambda q: (q[0] - mid[0], q[1] - mid[1] + LOAD)  # noqa: E731
    return {(s, n): at(parts[f'Contact{n}{s}']['centre']) for s in 'LR' for n in range(5)}


def spot():
    """Middle of the picture of the paste camera on the board, in the directions of N16."""
    m = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))['N16']
    at = {p['name']: p['centre'] for p in m['parts']}
    go = [p['load'] for p in m['poses'] if p.get('x', [0])[0] > 0]  # the table stands under the camera
    return tuple(at['SPI camera'][i] - at['Board'][i] - go[0][i] for i in (0, 1))


def references(b):
    """What the control program compares with and nobody has to teach. prints: middle and size in mm from the middle of the picture."""
    u, v = spot()
    w = next(w for w in (1, -1) if abs(PRINTS[0][0] - w * u) < VIEW[0] / 2)
    return {'contact map': {'C-Passive-scanner': joined(b)}, 'paste': {'N16': [[round(x - w * u, 3), round(y - w * v, 3), SMD[0], SMD[1]] for x, y in PRINTS]}}  # fmt: skip


def under(b, turned=False):
    """The net under each tip, '' if it stands on no pad. The tip is 1 mm across and may stand 0.5 mm beside its place. turned: the board lies there after half a turn."""
    out = {}
    for k, (x, y) in contacts().items():
        x, y = (-x, -y) if turned else (x, y)
        tip = G.Point(x, y)
        out[k] = next((n for n, u, v in b.tests if math.dist((x, y), (u, v)) < PAD / 2 - 1.0 and join(b.top[n]).contains(tip.buffer(0.9))), '')  # fmt: skip
    return out


def joined(b, turned=False):
    """Pairs of contacts, left and right, that a good board joins. This is the map that the scanner has to find."""
    N = under(b, turned)
    return sorted((i, k) for i in range(5) for k in range(5) if N['L', i] and N['L', i] == N['R', k])


def heights(raise_by=0.0):
    """Does the tip of N08 reach the tape and the board, with the error of its lift and inside the travel of its spring? Places come from the source and from the feeder that was drawn, strokes from the job list."""
    rows = csv.DictReader(open(H / 'inputs/tip_heights.csv', encoding='utf-8-sig', newline=''))
    h = {r['what']: float(r['mm']) for r in rows}
    parts = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))['N08']['parts']
    edge = lambda name, s: next(p['centre'][2] + s * p['size'][2] / 2 for p in parts if p['name'] == name)
    tip, board = edge('vacuum tip', -1), edge('pasted PCB', 1)
    units = {u['name']: u for u in json.loads((H / 'Units/feeds.json').read_text(encoding='utf-8'))}
    plate = next(b for b in units['N08_F6']['boxes'] if b['name'] == 'grooved_plate')
    ledge = plate['box'][1][2] - 1.2 + raise_by  # the groove for the tape is 1.2 mm deep
    bad = (
        [] if abs(ledge - h['ledge']) < 0.01 else [f'the tape lies at {ledge:.1f} mm, the job list thinks {h["ledge"]}']
    )
    C = json.loads((H / 'Control/products.json').read_text(encoding='utf-8'))['N08']['moves']['SB8']
    low = [round(tip + m['to']['N08/Z4'], 2) for m in C if m['to'].get('N08/Z4', 0) < 0]
    place = list(csv.DictReader(open(OUT / 'place.csv', encoding='utf-8-sig', newline='')))
    if len(low) != 3 * len(place):
        return bad + [f'{len(low)} strokes for {len(place)} parts']
    for p, pull, pick, put in zip(place, low[::3], low[1::3], low[2::3]):
        k = p['part'][0]
        if pull + h['error'] > ledge + h['flange'] - 0.2:
            bad.append(f'{p["part"]}: the tip does not go through the round hole')
        for what, z, top in (('takes', pick, ledge + h[f'{k} in tape']), ('puts down', put, board + h[k])):
            if not h['error'] <= round(top - z, 2) <= h['travel'] - h['error']:
                bad.append(f'{p["part"]}: {what} with the spring pressed by {top - z:.2f} mm')
    return bad


def lead():
    """Does the lead maker N07 bare the wire as the maker of the terminal asks for?"""
    s = float(re.search(r'^STRIP = ([\d.]+)', (H / 'src/feeds.py').read_text(encoding='utf-8'), re.M)[1])
    bad = [] if BARE[0] <= s <= BARE[1] else [f'N07 bares {s} mm, the terminal asks for {BARE[0]} to {BARE[1]}']
    return bad + [f'{n}: the list says {b} mm, N07 bares {s}' for n, _, _, b, *_ in LEADS if b != s]


def nets():
    """The circuit: pin -> net."""
    N = {}
    for i in range(1, 9):
        N |= {f'J{i}.1': '24V', f'J{i}.2': f'S{i}', f'J{i}.3': '0V', f'J9.{i + 1}': f'S{i}'}
        N |= {f'D{i}.1': f'S{i}', f'D{i}.2': f'L{i}', f'R{i}.1': f'L{i}', f'R{i}.2': '0V'}
    return N | {'J9.1': '24V', 'J9.10': '0V', 'D9.1': '24V', 'D9.2': 'L9', 'R9.1': 'L9', 'R9.2': '0V'}


def polys(g):
    return [p for p in getattr(g, 'geoms', [g]) if not p.is_empty]


def gerber(shapes, what):
    """RS-274X, millimetres, 4.6 digits. Every shape is a region, holes in it are drawn clear."""
    n = lambda v: str(round(v * 1e6))
    ring = (
        lambda r: ['G36*'] + [f"X{n(x)}Y{n(y)}D0{2 if i == 0 else 1}*" for i, (x, y) in enumerate(r.coords)] + ['G37*']
    )
    L = [
        '%TF.GenerationSoftware,rekursion,product.py,1*%',
        f'%TF.FileFunction,{what}*%',
        '%FSLAX46Y46*%',
        '%MOMM*%',
        '%LPD*%',
        'G01*',
    ]
    S = polys(join(shapes))
    for p in S:
        L += ring(p.exterior)
    I = [i for p in S for i in p.interiors]
    if I:
        L += ['%LPC*%', *(q for i in I for q in ring(i)), '%LPD*%']
        L += [q for i in I for p in S if G.Polygon(i).contains(p.representative_point()) for q in ring(p.exterior)]
    return '\n'.join(L + ['M02*', ''])


def drills(b):
    T = sorted({h for h, *_ in b.holes})
    L = ['M48', 'METRIC,TZ', *(f'T{i:02d}C{t:.3f}' for i, t in enumerate(T, 1)), '%', 'G90', 'G05']
    for i, t in enumerate(T, 1):
        L += [f'T{i:02d}', *(f'X{x:.3f}Y{y:.3f}' for h, x, y, _ in b.holes if h == t)]
    return '\n'.join(L + ['M30', ''])


def picture(b):
    path = lambda g, c, o=1.0: ''.join(
        f'<path fill="{c}" fill-opacity="{o}" fill-rule="evenodd" d="'
        + ''.join('M' + 'L'.join(f'{x:.2f} {-y:.2f}' for x, y in r.coords) + 'Z' for r in (p.exterior, *p.interiors))
        + '"/>'
        for p in polys(g)
    )
    top = join([p for L in b.top.values() for p in L])
    T = ''.join(f'<text x="{x:.1f}" y="{-y - 1.6:.1f}">{r}</text>' for r, x, y, _ in b.place)
    T += ''.join(
        f'<text x="{x - 3:.1f}" y="{-y + 5:.1f}">J{p[1:-2]}</text>'
        for p, (_, x, y) in b.pins.items()
        if p[0] == 'J' and p.endswith('.1')
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-W / 2 - 4} {-D / 2 - 4} {W + 8} {D + 8}" font-family="sans-serif" font-size="2.6" fill="#fff" text-anchor="middle">'
        f'<rect x="{-W / 2}" y="{-D / 2}" width="{W}" height="{D}" rx="2" fill="#14532d"/>'
        + path(top, '#d9a441')
        + path(join(b.paste), '#e8e8e8')
        + ''.join(f'<circle cx="{x}" cy="{-y}" r="{h / 2}" fill="#fff"/>' for h, x, y, _ in b.holes)
        + T
        + '</svg>\n'
    )


def write(b):
    OUT.mkdir(parents=True, exist_ok=True)
    put = lambda n, t: (OUT / n).write_text(t, encoding='utf-8', newline='\n')
    allc = lambda L: [p for v in L.values() for p in v]
    put('SB8.top.gbr', gerber(allc(b.top), 'Copper,L1,Top'))
    put('SB8.bottom.gbr', gerber(allc(b.low), 'Copper,L2,Bot'))
    put('SB8.mask_top.gbr', gerber([p for _, p in b.mask], 'Soldermask,Top'))
    put('SB8.mask_bottom.gbr', gerber([p for s, p in b.mask if s == 'both'], 'Soldermask,Bot'))
    put('SB8.paste.gbr', gerber(b.paste, 'Paste,Top'))
    edge = G.box(-W / 2, -D / 2, W / 2, D / 2).exterior.buffer(0.05)
    put('SB8.outline.gbr', gerber([edge], 'Profile,NP'))
    put('SB8.drill.drl', drills(b))
    put('SB8.svg', picture(b))
    put('README.md', README)
    (H / 'Control/references.json').write_text(json.dumps(references(b)) + '\n', encoding='utf-8', newline='\n')  # fmt: skip

    def table(name, head, rows):
        with open(OUT / name, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(head.split(','))
            w.writerows(rows)

    table(
        'place.csv',
        'part,x_mm,y_mm,turn_deg,feeder,what',
        [
            (r, x, y, a, FEED[r[0]], PARTS[r[0]][2])
            for r, x, y, a in sorted(b.place, key=lambda q: (FEED[q[0][0]], q[2], q[1]))
        ],
    )
    N = C.defaultdict(list)
    [N[n].append(p) for p, n in nets().items()]
    table('netlist.csv', 'net,pins', [(n, ' '.join(sorted(p))) for n, p in sorted(N.items())])
    table('leads.csv', 'lead,number,length_mm,strip_mm,wire,terminal,both_ends', LEADS)
    table('foot.csv', 'what,x_mm,y_mm,size_mm,from_z_mm,to_z_mm', FOOT)
    table('parts.csv', 'part,number,what,maker,order_code,who_makes_it', bill())


LEADS = [('LD1', 5, 240, 2.7, 'UL1007 AWG 20 (0.5 mm2), 1.8 mm outside, stranded', 'Molex 43030-0001', 'yes')]


FOOT = [  # printed four at a time. The place of the insert is the middle
    ('block', 0.0, 0.0, '36 x 24', 0.0, 10.0),
    ('hole for the insert', 9.0, 0.0, 4.0, 1.0, 10.0),
    ('hole for the M5 screw', -9.0, 0.0, 5.5, 0.0, 10.0),
]


def bill():
    return [
        (
            'PCB',
            1,
            f'board {W:g} x {D:g} x {THICK:g} mm, two sides, FR-4, tin or gold on the pads',
            'board house or F75',
            'SB8 Gerber files',
            'bought, later the F75',
        ),
        ('D1-D9', 9, *PARTS['D'], 'N08'),
        ('R1-R9', 9, *PARTS['R'], 'N08'),
        ('J1-J8', 8, *PARTS['J'], 'a person, soldered by hand'),
        ('J9', 1, *PARTS['J9'], 'a person, soldered by hand'),
        (
            'LD1',
            5,
            'lead 240 mm with a terminal at both ends. Cut in half it gives two tails',
            '',
            'leads.csv',
            'N07, tested by E-Harness',
        ),
        ('P1', 1, 'housing 10 pins for ten tails', 'Molex', '43645-1000', 'a person'),
        ('P2', 8, 'housing 3 pins for the plug of each sensor', 'Molex', '43645-0300', 'goes with the board'),
        (
            'FT1',
            4,
            'foot 36 x 24 x 10 mm, PETG, screwed to the machine with one M5 screw beside the board',
            '',
            'foot.csv',
            'H-Polymer, taken off by N10',
        ),
        (
            'IN1',
            4,
            'brass insert M3, 5.7 mm long, 4.0 mm hole, pressed in hot, flush with the top of the foot',
            'any',
            'insert M3x5.7',
            'a person with a soldering iron',
        ),
        (
            'SC1',
            4,
            'screw M3x10, hexagon socket, steel 8.8, zinc plated: 2 mm board and 8 mm of thread as in the list of N11',
            'any',
            'ISO 4762 M3x10',
            'N11',
        ),
        ('LB1', 1, 'label with the number of the board', '', 'roll of N19', 'N19 and L-Dispatch-station'),
    ]


README = """# SB8, sensor board for eight sensors

The first product of the line. It joins up to eight 24 V sensors with three wires to one input module DIO8 and shows each of them with a green lamp.
It was chosen because every machine rail of the next Assembler can use one, because it is one board with two kinds of small parts, one kind of lead, one printed part and one kind of screw, and because it carries only 24 V.

![Board from above](SB8.svg)

| File | What |
| --- | --- |
| `SB8.*.gbr`, `SB8.drill.drl` | Copper, solder mask, paste, outline and holes for the board house |
| [place.csv](place.csv) | Where N08 puts each part |
| [netlist.csv](netlist.csv) | The circuit |
| [parts.csv](parts.csv) | Everything that goes into one product, and who does it |
| [leads.csv](leads.csv) | Leads for N07 |
| [foot.csv](foot.csv) | Shape of the printed foot |

All files come from `python src/product.py`. The jobs of the machines stand in [line.csv](../../inputs/line.csv), their move lists in `Control/products.json`.

## Pads that belong to no circuit

Six pads beside the middle, and six more for a board that lies the other way round, lie in the picture of the paste camera of N16. It measures the height of the paste on them after each print. They are as large as the pads of a lamp, and they get no part.

## Test of each board

Both tests have to pass, in this order. Condition A3 of [Finished.md](../../FirstLine/Papers/Finished.md) means these two.

1. **C-Passive-scanner, without power.** Ten contacts stand on ten test pads, five on each side: S1, 24 V, 0 V, S4 and S8. Contact 1 on the left has to be joined with contact 1 on the right, 2 with 2 and so on, below 10 ohm. All 20 other pairs have to be apart. The program knows this map from the circuit (`Control/references.json`), nobody has to teach it. So a board with a short between its supply lines never gets power.
2. **A person, with 24 V and at most 100 mA.** This one proves every joint. Put 24 V on pin 1 and 0 V on pin 10 of J9. Put a plug with a wire bridge from pin 1 to pin 2 into J1, then into J2, up to J8.

| Look at | Right |
| --- | --- |
| Lamp D9 | lights as soon as there are 24 V |
| No plug in | no other lamp lights, the board takes 1 to 4 mA |
| Plug in J1 | only D1 lights as well, pin 2 of J9 has 23 to 25 V against pin 10, all pins of the other sensors less than 1 V |
| Plug in J2 to J8 | the same with its lamp and the next pin of J9 |
| All eight bridged | nine lamps, 15 to 30 mA |

The currents follow from the circuit: 24 V less 2 V of the lamp through 10 kOhm is 2.2 mA for each lamp. Write the number of the board and the result into the journal.

## Limits of the lead

Wire UL1007 AWG 20 (0.5 mm2) in terminal Molex 43030-0001. Values of the maker, sheet ATS-639004500:

| What | Limit |
| --- | --- |
| Stripped length | 2.54 to 2.92 mm |
| Crimp height over the strands | 0.91 to 0.99 mm |
| Height over the insulation | at most 2.30 mm |
| Pull | at least 57.9 N |
| Bell mouth | 0.05 to 0.40 mm |
| Strands in front of the crimp | 0.20 to 0.80 mm |
| Bent up or down, twisted, rolled | 3, 4 and 8 degrees |

The same sheet names the tools: punch 63444-1421 and anvil 63445-1436 for the strands, punch 63446-1902 and anvil 63445-1905 for the insulation.

## Not proven yet

- No board has been made. The board house has to accept the files.
- The places of the headers J1 to J9 have holes for the pins only: 1.02 mm, 3 mm apart. Hold the drawing of the header that you really buy against them before you order boards. The types on the list lie flat (right angle) and open towards the edge. They have a plastic peg: cut it off, or add its hole.
- The lamps have to lie in the tape with the cathode on the side of the round holes. Pin 1 is the plus side. Test one before the reel goes in.
- The strip of terminals has to have the pitch of the wheel in N07, 4 mm. The sheet that was at hand does not say it. Measure it on the first strip.
"""


def faults():
    """Mistakes that the checks have to find."""
    A = {
        'two nets touch': lambda b: b.line('S1', (-59.5, 0), (-42.5, 0)),
        'a line is cut': lambda b: b.top['S3'].__delitem__(1),
        'a lamp the wrong way round': lambda b: b.pins.update({'D4.1': (b.pins['D4.2'][0], *b.pins['D4.1'][1:])}),
        'a mark in the wrong place': lambda b: b.top['mark'].__setitem__(0, G.Point(-60, -50).buffer(0.5)),
        'paste beside the pad': lambda b: b.paste.__setitem__(3, shapely.affinity.translate(b.paste[3], 0.8, 0)),
        'a test pad beside its contact': lambda b: b.tests.__setitem__(4, ('0V', 58.0, 2.5)),
        'a test pad on another net': lambda b: (
            b.tests.__setitem__(3, ('S4', -58.0, 8.0)),
            b.top['S4'].append(G.Point(-58, 8).buffer(1.5)),
        ),
        'no pads for the paste camera': lambda b: b.prints.__delitem__(slice(0, 3)),
        'a part out of reach': lambda b: b.place.__setitem__(0, ('D1', -58.5, 56.0, 0.0)),
    }
    left = []
    for n, f in A.items():
        b = design()
        f(b)
        if not check(close(b)):
            left.append(n)
    BARE_, globals()['LEADS'] = LEADS, [(*LEADS[0][:3], 2.4, *LEADS[0][4:])]
    if not lead():
        left.append('the wire bared too short')
    globals()['LEADS'] = BARE_
    if not heights(-4.3):
        left.append('the feeder 4.3 mm too low')
    print(f'board SB8: {len(A) + 2} mistakes put in, not found: {left or "none"}')
    return left


def main():
    if '--faults' in sys.argv:
        return faults()
    b = close(design())
    bad = check(b) + lead() + (heights() if '--all' in sys.argv else [])  # needs the finished feeder and job list
    if not bad:
        write(b)
    print(
        f'SB8: {len(b.place)} parts for N08, {len(b.pins)} pins, {len(b.holes)} holes, {len(nets())} pins in the circuit, faults {len(bad)}'
    )
    [print('  ', q) for q in bad]
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
