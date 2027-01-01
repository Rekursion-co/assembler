"""The closed guard round the line, built here: welded frames of 25 x 25 x 2.5 steel tube, 17 mm form plywood below, 3 mm polycarbonate above, three doors with the locks of safety.py.
Also what stands close to it: the access steps to the floor of the aisle and the stands of the four cabinets.
Writes Frame/guard.csv (panels), Frame/guard_extra.csv (hoods, mouth, steps, stands) and Frame/guard_buy.csv. Checks: opening sizes against reach-through distances (ISO 13857 table 4),
room for the hatches of the mill cell, deflection when a person leans on a panel, strength of the steps, and the price in inputs/prices.csv. neighbours.py plays every recorded move against bodies().
Exit code 1 if a check fails.
"""

import csv, json, math, pathlib, sys, collections as C

sys.dont_write_bytecode = True
from money import AUD
from rewrite import changed

H = pathlib.Path(__file__).resolve().parents[1]
GAP = 60  # mm from the line to the inner face of the guard
HIGH, LOW, FOOT = 2200, 1000, 30  # top edge, plywood up to here, gap under a panel for sweeping
WIDE = 1200  # widest panel, from the width of a sheet. The mouth lies the long way in its sheets
FLOOR = 923  # floor of the aisle above the slab, inputs/equipment.csv
T = 25.0  # tube
TUBE = dict(kg=1.74, W=1.47e3, I=1.84e4, bar=6.5, price=19.5)  # 25 x 25 x 2.5 mm, kg/m, mm3, mm4, m, AUD a bar
POST = dict(kg=3.45, W=4.66e3, I=9.32e4, bar=8.0, usd_m=6.65)  # SHS 40 x 40 x 3, price as in lightframe.py
SHEET = 1.5  # steel sheet of hoods and mouth, mm
DOOR = 1014.0
MOUTH = 4755.0  # the last panel at the back stands before the mill cell


def read(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def outline():
    B = json.loads((H / 'data/frame_source.json').read_text())
    return (
        min(b[1] for b in B) - GAP,
        max(b[1] + b[4] for b in B) + GAP,
        min(b[2] for b in B) - GAP,
        max(b[2] + b[5] for b in B) + GAP,
    )


def panels():
    """Side, number, kind, first and last coordinate along the side, lower and upper edge. Doors: one in the front, one at the back beside the cabinets, one at the steps."""
    x0, x1, y0, y1 = outline()
    even = lambda a, b: [a + (b - a) * i / math.ceil((b - a) / WIDE) for i in range(math.ceil((b - a) / WIDE) + 1)]
    out = []

    def side(name, at, doors=(), mouth=None):
        for i, (a, b) in enumerate(zip(at, at[1:])):
            kind = 'door' if i in doors else 'mouth' if i == mouth else 'panel'
            out.append(dict(side=name, kind=kind, a=a, b=b, z0=0.0 if kind == 'mouth' else FOOT, z1=HIGH))

    side('front', even(x0, x1), [len(even(x0, x1)) // 2])
    back = [x0, *even(x0 + DOOR, MOUTH), x1]
    side('back', back, [0], len(back) - 2)
    side('right end', even(y0, y1))
    # A person stands on the steps at the left end, FLOOR above the slab. There the guard is higher by as much
    at, up = even(y0, y1), FLOOR + 31.0
    for i, (a, b) in enumerate(zip(at, at[1:])):
        if i == 1:
            out.append(dict(side='left end', kind='sill', a=a, b=b, z0=FOOT, z1=up - 4))
            out.append(dict(side='left end', kind='door', a=a, b=b, z0=up, z1=up + HIGH - FOOT))
        else:
            out.append(dict(side='left end', kind='panel', a=a, b=b, z0=FOOT, z1=HIGH))
            out.append(dict(side='left end', kind='top', a=a, b=b, z0=HIGH + 4, z1=up + HIGH - FOOT))
    n = C.Counter()
    for p in out:
        n[p['side']] += 1
        p['no'] = n[p['side']]
    return out


def openings():
    return [
        dict(r, **{k: float(r[k]) for k in ('from', 'to', 'z0', 'z1', 'depth')})
        for r in read('inputs/guard_openings.csv')
    ]


def bodies():
    """Boxes of the guard in the coordinates of the line: name, low corner, high corner."""
    x0, x1, y0, y1 = outline()
    out = []

    def add(name, side, a, b, near, far, z0, z1):
        """near and far: distance from the inner face, outward."""
        if b - a <= 0 or z1 - z0 <= 0:
            return
        lo, hi = {
            'front': ((a, y0 - far, z0), (b, y0 - near, z1)),
            'back': ((a, y1 + near, z0), (b, y1 + far, z1)),
            'left end': ((x0 - far, a, z0), (x0 - near, b, z1)),
            'right end': ((x1 + near, a, z0), (x1 + far, b, z1)),
        }[side]
        out.append((name, lo, hi))

    holes = C.defaultdict(list)
    for o in openings():
        if o['kind'] == 'cover':  # it is shut whenever something moves, and lies on the window of its panel
            continue
        holes[o['side']].append(o)
        a, b, z0, z1, d, t = o['from'], o['to'], o['z0'], o['z1'], o['depth'], SHEET
        n = f"{o['kind']} {o['id']}"
        if o['kind'] == 'hood':
            add(n + ' end', o['side'], a, b, T + d, T + d + t, z0, z1)
            for p, q, r, s in ((a - t, a, z0, z1), (b, b + t, z0, z1), (a, b, z0 - t, z0), (a, b, z1, z1 + t)):
                add(n + ' wall', o['side'], p, q, 0, T + d + t, r, s)
        else:  # three strips go inward to the frame of the line
            for p, q, r, s in ((a - t, a, z0 + 5, z1), (b, b + t, z0 + 5, z1), (a - t, b + t, z1, z1 + t)):
                add(n + ' strip', o['side'], p, q, -d, 0, r, s)
    for p in panels():
        L = [(p['a'], p['b'], p['z0'], p['z1'])]
        for o in holes[p['side']]:
            left = []
            for a, b, z0, z1 in L:
                u, v, w, z = max(a, o['from']), min(b, o['to']), max(z0, o['z0']), min(z1, o['z1'])
                if u >= v or w >= z:
                    left.append((a, b, z0, z1))
                    continue
                left += [(a, u, z0, z1), (v, b, z0, z1), (u, v, z0, w), (u, v, z, z1)]
            L = left
        for a, b, z0, z1 in L:
            add(f"{p['kind']} {p['side']} {p['no']}", p['side'], a, b, 0, T, z0, z1)
    return out


STEP = 'loose step for the bay of the lift'


def steps():
    """Platform before the door at the left end and four steps, all of it made here."""
    n = 5  # rises
    rise, go, deep, wide = FLOOR / n, 250.0, 1400.0, 1100.0
    run = (n - 1) * go
    slope = math.hypot(run, FLOOR)
    rows = [
        (
            'steps',
            'platform beam, long',
            2,
            'SHS 40x40x3',
            deep,
            'welded frame, top 17 mm below the floor of the aisle',
        ),
        ('steps', 'platform beam, cross', 4, 'SHS 40x40x3', wide - 80, 'welded between the long ones, 453 mm apart'),
        ('steps', 'leg', 4, 'SHS 40x40x3', FLOOR - 17 - 40 - 8, 'foot plate 120x120x8, two anchors M10x90'),
        (
            'steps',
            'stringer',
            2,
            'SHS 40x40x3',
            slope,
            f'{math.degrees(math.atan2(FLOOR, run)):.0f} degrees, bolted to the platform with two M10x70 each',
        ),
        ('steps', 'railing post', 6, 'tube 25x25x2.5', 1100, 'four on the platform, two on the stringers'),
        (
            'steps',
            'handrail and knee rail of the platform',
            4,
            'tube 25x25x2.5',
            deep,
            'at 1,100 and 550 mm on both long sides',
        ),
        ('steps', 'handrail of the steps', 4, 'tube 25x25x2.5', slope, 'two on each side'),
        ('steps', 'toe board', 2, 'sheet 1.5', deep, '100 mm high on both long sides'),
        ('steps', 'deck', 1, 'form plywood 17', deep, f'{deep:.0f} x {wide:.0f}, rough side up, 12 M6x40'),
        (
            'steps',
            'tread',
            n - 1,
            'sheet 3',
            wide - 100,
            'blank 360 wide, folded down 40 mm at both edges, strip that does not slip, four M8x20',
        ),
        (
            'gate at the east end of the aisle',
            'post',
            2,
            'tube 25x25x2.5',
            1100,
            'on the deck beam at x 4745, where the floor drops by 863 mm to the sole plate of the lift. Two M8 each',
        ),
        (
            'gate at the east end of the aisle',
            'rail',
            3,
            'tube 25x25x2.5',
            1190,
            'welded, hangs on two hinges with a spring and falls shut',
        ),
        (STEP, 'leg', 4, 'tube 25x25x2.5', 580, 'two frames, welded. The upper tread lies 575 mm above the sole plate'),
        (STEP, 'tie', 6, 'tube 25x25x2.5', 370, 'welded between the frames, two of them under each tread'),
        (STEP, 'tread', 2, 'form plywood 17', 420, '420 x 280, rough side up, at 288 and 575 mm, four M6x40 each'),
        (
            STEP,
            'hook',
            2,
            'sheet 1.5',
            120,
            'the step hangs on the gate. The gate shuts only when the step is out of the bay of the lift',
        ),
    ]
    # one person with a load stands on one spot: 1.5 kN, ISO 14122-3
    F = 1500.0
    beam = F * (wide - 80) / 4 / POST['W']
    b, t, h, L = 280.0, 3.0, 37.0, wide - 100
    A = b * t + 2 * h * t
    y = (b * t * t / 2 + 2 * h * t * (t + h / 2)) / A
    I = b * t**3 / 12 + b * t * (y - t / 2) ** 2 + 2 * (t * h**3 / 12 + t * h * (t + h / 2 - y) ** 2)
    tread = F * L / 4 / (I / (t + h - y))
    string = F * slope / 4 * (run / slope) / POST['W']
    rail = 300.0 * 1100 / TUBE['W']  # 300 N at the top of one post
    sag = F * L**3 / 48 / 2.05e5 / I
    ply = F * 370 / 4 / (280 * 17**2 / 6)  # tread of the loose step, form plywood F17
    return rows, [
        ('steps: angle, degrees', math.degrees(math.atan2(FLOOR, run)), 45.0),
        ('steps: rise mm', rise, 225.0),
        ('steps: 2 rises and one going, off 600 to 660 mm', max(600 - 2 * rise - go, 2 * rise + go - 660, 0), 0.0),
        ('steps: stress of a cross beam, MPa', beam, 235 / 1.5),
        ('steps: stress of a tread, MPa', tread, 235 / 1.5),
        ('steps: stress of a stringer, MPa', string, 235 / 1.5),
        ('steps: stress of a railing post, MPa', rail, 235.0 / 1.0),
        ('steps: a tread bends by, mm', sag, 6.0),
        ('loose step: stress of a tread of plywood, MPa', ply, 17 / 1.5),
        ('loose step: the largest rise, mm', max(FLOOR - 60 - 575, 575 - 288, 288), 300.0),
    ]


def stands():
    """Two posts carry each cabinet, 800 wide, 1200 high, 300 deep, middle 1350 mm above the floor."""
    kg, off, foot = 120.0, 190.0, 500.0  # with its devices, assumed. The weight hangs in front of the posts
    rows = [
        ('cabinet stand', 'post', 8, 'SHS 40x40x3', 1910, 'two for each of four cabinets, cap on top'),
        (
            'cabinet stand',
            'foot',
            8,
            'SHS 40x40x3',
            foot,
            'welded under the post, lies under the cabinet, two anchors M10x90',
        ),
        (
            'cabinet stand',
            'cross bar',
            8,
            'SHS 40x40x3',
            660,
            'at the four holes of the cabinet, two M8 rivet nuts each',
        ),
    ]
    bend = kg * 9.81 * off / 2 / POST['W']
    push = 300.0 * 1910 / 2 / POST['W']
    return rows, [
        ('cabinet stand: stress of a post with a person who leans on it, MPa', bend + push, 235 / 1.5),
        ('cabinet stand: weight outside the foot, mm', off - foot, 0.0),
    ]


def hoods():
    rows, bad = [], []
    for o in openings():
        w, h, d = o['to'] - o['from'], o['z1'] - o['z0'], o['depth'] + T
        n = f"{o['kind']} {o['id']} for {o['for']}"
        if o['kind'] == 'cover':
            rows += [
                (n, 'upright', 2, 'tube 25x25x2.5', HIGH - LOW - 1.5 * T, 'welded between the middle and the top tube of the panel, one on each side of the hole'),  # fmt: skip
                (n, 'cross tube', 2, 'tube 25x25x2.5', w, f"welded between the uprights: one on the middle tube, one {o['z1']:.0f} mm above the floor"),  # fmt: skip
                (n, 'cover', 1, 'sheet 1.5', h + 50, f'blank {w + 90:.0f} x {h + 90:.0f}, all edges folded outwards by 20, over the hole from outside'),
                (n, 'screw', 8, 'M6x20 with a retaining washer', 20, 'hexagon socket, into rivet nuts of the four tubes. They stay in the cover when it is off'),  # fmt: skip
            ]
            bad.append((f'{n}: height of its middle above the floor, mm', (o['z0'] + o['z1']) / 2, 1400.0))
        elif o['kind'] == 'hood':
            rows.append(
                (
                    n,
                    'hood',
                    1,
                    'sheet 1.5',
                    w,
                    f'{w:.0f} x {h:.0f} inside, {d:.0f} deep, flange of 20 mm all round, corners welded, 16 M5 rivets into the window',
                )
            )
        else:
            b = next(p for p in panels() if p['kind'] == 'mouth')
            for side, f in (('left', o['from'] - b['a']), ('right', b['b'] - o['to'])):
                rows.append(
                    (
                        n,
                        f'{side} side',
                        1,
                        'sheet 1.5',
                        LOW,
                        f"blank {f + o['depth']:.0f} wide, folded {f:.0f} and {o['depth']:.0f}, rubber edge towards the frame of the line, 8 M5 rivets",
                    )
                )
            rows.append(
                (
                    n,
                    'top',
                    1,
                    'sheet 1.5',
                    w,
                    f"blank {LOW - o['z1'] + o['depth']:.0f} wide, folded {LOW - o['z1']:.0f} and {o['depth']:.0f}, the same",
                )
            )
            rows.append(
                (
                    n,
                    'foot plate',
                    2,
                    'plate 6',
                    100,
                    '100 x 60, welded under each post, one anchor M10x90. This panel has no tube at the floor',
                )
            )
            rows.append((n, 'cover while the cell is missing', 1, 'form plywood 17', w + 40, f"{w + 40:.0f} x {o['z1'] + 20:.0f}, stands on the floor outside before the whole mouth, ten M6x35 with washers into rivet nuts M6 in the sheets at both sides and on top, edges painted. It stays on from the day the guard is closed until the back wall of the {o['for'].lower()} cell stands in the mouth, and goes back whenever that cell is pulled out. Keep it beside the cabinets"))  # fmt: skip
            rows.append((n, 'rubber edge', 1, 'rubber edge 1 to 2 mm', w + 2 * o['z1'], 'on the three edges'))
            # every hatch of the cell must open inside the mouth
            for q in read('Mill/data/shapes.csv'):
                if q['what'] == 'add' and q['name'] in ('Pallet hatch', 'Chip hatch', 'Cabinet door'):
                    room = min(float(q['x0']) - o['from'], o['to'] - float(q['x1']), o['z1'] - float(q['z1']))
                    bad.append((f"mouth: room beside {q['name']}, mm less than 8", 8 - room, 0.0))
    return rows, bad


def main():
    x0, x1, y0, y1 = outline()
    P, bad, cuts, rows = panels(), [], [], []
    ply = pc = 0.0
    corner = dict(front=x0, back=x0)
    for p in P:
        w, h = round(p['b'] - p['a'] - 4), round(p['z1'] - p['z0'])
        kind = p['kind']
        c = [h, h, w - 50, w - 50, w - 50]
        c = {'panel': c, 'door': c + [w - 50], 'mouth': c[:4], 'sill': c[:4], 'top': c[:4]}[kind]
        cuts += c
        low = LOW - FOOT
        wood = 0 if kind in ('mouth', 'top') else h if kind == 'sill' else low
        pane = 0 if kind == 'sill' else h if kind == 'top' else p['z1'] - LOW + 6 if kind == 'mouth' else h - low + 6
        ply += (w - 6) * wood / 1e6
        pc += (w - 6) * pane / 1e6
        fixing = {
            'door': ', two weld-on hinges, guard lock on the free side, closes on a rubber strip',
            'mouth': ', no plywood and no tube at the floor: the sheets of Frame/guard_extra.csv lead to the back wall of the mill cell',
            'sill': ', stands below the door at the steps',
            'top': ', four M8 into the panel below, one angle to the frame of the line at 2,700 mm',
        }.get(kind, ', two M8 into the next panel, one angle to the frame of the line at 2,000 mm')
        cut = [
            o
            for o in openings()
            if o['kind'] in ('hood', 'cover')
            and o['side'] == p['side']
            and p['a'] < o['from']
            and o['to'] < p['b']
            and p['z0'] < o['z0']
            and o['z1'] < p['z1']
        ]
        fixing += ''.join(
            f". Window cut out {o['to'] - o['from']:.0f} x {o['z1'] - o['z0']:.0f} for {o['kind']} {o['id']}, {o['from'] - p['a']:.0f} from the left edge as the line sees it, {o['z0']:.0f} above the floor"
            for o in cut
        )
        rows.append(
            dict(
                side=p['side'],
                no=p['no'],
                kind=kind,
                width=w,
                height=h,
                stands_at=round(p['a'] - corner.get(p['side'], y0)),
                above_floor=round(p['z0']),
                tubes=' + '.join(f'{v:.0f}' for v in c),
                plywood=f'{w - 6} x {wood} x 17' if wood else '',
                window=f'{w - 6} x {pane:.0f} x 3' if pane else '',
                fixing='M6 rivet nuts and washers every 250 mm, 12 M6 x 30' + fixing,
            )
        )
        if w + 4 > (WIDE if kind != 'mouth' else 2400) + 0.5 or max(pane, low) > 1220:
            bad.append((f"{p['side']} {p['no']}: larger than its sheets", w, WIDE))
    if sum(any(o['id'] in r['fixing'] for r in rows) for o in openings() if o['kind'] != 'mouth') != sum(
        o['kind'] != 'mouth' for o in openings()
    ):
        bad.append(('a hood or a cover that lies in no window', 1, 0))
    extra, checks = [], []
    for f in (hoods, steps, stands):
        r, c = f()
        extra += r
        checks += c
    extra = [
        dict(zip(('for', 'piece', 'number', 'from', 'length', 'note'), (*r[:4], round(r[4]), r[5]))) for r in extra
    ]
    metres = lambda what: [e['length'] for e in extra if e['from'] == what for _ in range(e['number'])]

    def bars(L, bar):
        left = []
        for v in sorted(L, reverse=True):
            j = min((j for j, r in enumerate(left) if r >= v + 3), key=lambda j: left[j], default=None)
            if j is None:
                left.append(bar * 1000 - v - 3)
            else:
                left[j] -= v + 3
        return len(left)

    kg = (4 * 1.0 * 0.36 * 3 + 2 * 1.4 * 0.1 * SHEET) * 7.85  # treads and toe boards
    for o in openings():
        w, h, d = o['to'] - o['from'], o['z1'] - o['z0'], o['depth'] + T
        hood, mouth = w * h + 2 * (w + h) * (d + 20), 2 * LOW * (120 + d) + w * (LOW - h + d)
        m2 = dict(hood=hood, mouth=mouth, cover=(w + 90) * (h + 90))[o['kind']]
        kg += m2 / 1e6 * SHEET * 7.85
    thin, thick = cuts + metres('tube 25x25x2.5'), metres('SHS 40x40x3')
    ply += 1.4 * 1.1 + sum((o['to'] - o['from'] + 40) * (o['z1'] + 20) / 1e6 for o in openings() if o['kind'] == 'mouth')  # fmt: skip

    def waste(area, sheet):
        return math.ceil(area * 1.12 / sheet)

    buy = [
        dict(
            what='steel tube 25 x 25 x 2.5, 6.5 m',
            number=bars(thin, TUBE['bar']),
            each_USD=round(TUBE['price'] * AUD, 2),
        ),
        dict(
            what='steel tube 40 x 40 x 3, 8 m, for steps and cabinet stands',
            number=bars(thick, POST['bar']),
            each_USD=round(POST['bar'] * POST['usd_m'], 2),
        ),
        dict(what='form plywood 2400 x 1200 x 17', number=waste(ply, 2.88), each_USD=round(85 * AUD, 2)),
        dict(what='polycarbonate 3 mm, 2440 x 1220', number=waste(pc, 2.977), each_USD=round(160 * AUD, 2)),
        dict(what='steel sheet 1.5 and 3 mm for hoods, mouth and treads, kg', number=math.ceil(kg * 1.2), each_USD=2.6),
        dict(what='rivet nuts M6, screws, washers, angles', number=1, each_USD=round(230 * AUD, 2)),
        dict(what='anchors M10x90 for steps and stands', number=26, each_USD=1.0),
        dict(
            what='weld-on hinges, handles, rubber strip for a door and the gate in the aisle',
            number=sum(p['kind'] == 'door' for p in P) + 1,
            each_USD=round(65 * AUD, 2),
        ),
        dict(what='primer and yellow paint, 4 L', number=3, each_USD=round(70 * AUD, 2)),
    ]
    F = 300.0
    span = HIGH - FOOT
    s = F * span**3 / 48 / 2.05e5 / (2 * TUBE['I'])
    st = F * span / 4 / (2 * TUBE['W'])
    usd = sum(b['number'] * b['each_USD'] for b in buy)
    listed = next(r for r in read('inputs/prices.csv') if r['match'] == 'Closed guard round the line')
    checks += [
        ('leaning person, 300 N at half height: sag mm', s, 60.0 - 25),
        ('stress MPa', st, 250 / 1.5),
        ('gap under the panel mm, with the dangerous parts more than 850 mm away', FOOT, 40),
        ('gap between two panels mm', 4, 6),
        ('top edge above the floor mm, danger zone below 2,100 mm and more than 100 mm behind it', -HIGH, -2200),
        (
            'top edge above the platform of the steps mm, the same',
            -min(p['z1'] - FLOOR for p in P if p['side'] == 'left end' and p['kind'] in ('door', 'top')),
            -2200,
        ),
        ('price in inputs/prices.csv is off by, %', abs(float(listed['price']) * AUD / usd - 1) * 100, 1.0),
    ]
    bad += [c for c in checks if c[1] > c[2]]
    for n, R in (('guard.csv', rows), ('guard_extra.csv', extra), ('guard_buy.csv', buy)):
        with changed(H / 'Frame' / n) as f:
            w_ = csv.DictWriter(f, R[0], lineterminator='\n')
            w_.writeheader()
            w_.writerows(R)
    print(
        f"guard {(x1 - x0) / 1000:.2f} x {(y1 - y0) / 1000:.2f} m, {len(P)} pieces, {sum(p['kind'] == 'door' for p in P)} doors | tube {sum(thin) / 1000:.0f} m in {buy[0]['number']} bars, 40 mm tube {sum(thick) / 1000:.0f} m | plywood {ply:.1f} m2, windows {pc:.1f} m2 | US${usd:,.0f} = {usd / AUD:,.0f} AUD | sag {s:.0f} mm, stress {st:.0f} MPa | faults {len(bad)}",
        *bad,
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
