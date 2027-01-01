"""Do pump head, worm gear, fans, gripper and feed roller fit their motor and each other? Read from their sheets, as a workshop would.

ownmotorcheck.py asks it. Sizes come from the text of the PDF and from the shop list, the motor from Motors/made/front.csv. Only the throw of the pump and the
numbers of the worm come from ownheads.py, because duty.csv is counted with them: there the sheet has to say the same.
Not seen here: whether a diaphragm lasts, whether the air of a fan is what ownduty.py says, and anything that only a first piece can show.
"""

import collections as C, csv, itertools, math, pathlib, re

import ownheads

H = pathlib.Path(__file__).resolve().parents[1]
f = lambda v: float(v or 0)
BASE = {k: b for k, (_, b) in ownheads.HEADS.items() if b}  # the finished motor below each head
SAME = {'A15G': 'M15', 'M20A': 'M20'}  # these are motors with another body or shaft
PLAIN = ('V120',)  # the exhaust filter: it has no motor at all
CABINETS = {
    'fan': ('power', 'D1', 'D2'),
    'cells cabinet': ('cells cabinet', 'Motors: Cell cabinet'),
    'mill cell': ('Mill: Cabinet',),
    'lathe cell': ('Lathe: Cabinet',),
    'gauge cell': ('Gauge: Control box',),
}  # kinds of replaces.csv, and the rows of cabinet_air.csv behind them
# what lies between the heads of the screws and the face of the motor, first the part under the heads
SEAT = {'M36P': ('clamp_ring', 'case'), 'M36A': ('clamp_ring', 'case'), 'M36C': ('frame',), 'M36D': ('frame',), 'M36B': ('frame',), 'M36H': ('stand',), 'M20G': ('case',), 'M20F': ('cheek',)}  # fmt: skip
ONSHAFT = {
    'M36P': 'eccentric',
    'M36A': 'eccentric',
    'M36F': 'wheel',
    'M36C': 'wheel',
    'M36D': 'wheel',
    'M36B': 'wheel',
    'M36H': 'sleeve',
    'M20F': 'roller',
}
WORD = dict(motor='motor', clamp_ring='ring', case='case', inserts='insert', motor_screws='screws', eccentric='eccentric', set_screws='set screw', rod_bearing='bearing', rod='rod', lower_disc='lower disc', upper_disc='upper disc', diaphragm='diaphragm', valve_plate='valve plate', valve_sheet='valve sheet', cover='cover', head_washers='washer', head_screws='long screws', nuts='nut', lid='lid', seals='seal', hose_fitting='fitting', silencer='fitting|silencer', foot='foot', foot_screws='foot', claw='small plate', claw_screw='screw', feet='washer', clips='clip', soft_hose='soft hose', worm='worm', worm_bearing='bearing', wheel='wheel', out_shaft='shaft', bushes='bush', lid_screws='lid', cheek='cheek', block_screws='block', roller='roller', tyre='rubber|roller', frame='frame|housing', grille='grille', mat='mat', door_screws='screw', door_nuts='nut|screw', wheel_nut='nut', wheel_screw='set screw', stand='stand', sleeve='sleeve', sleeve_screws='set screw', hot_shaft='shaft', plate='plate', wheel_nuts='nut', roof_screws='roof|screws', outlet='outlet', foam='foam', box_screws='eight screws', box_nuts='nut into each slot', tray='frame of the drive board', arm='arm', leads='cable', resistor='resistor of 10 ohm')  # fmt: skip


def read():
    rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
    heat = {r['cabinet']: r for p in ('Cabinets', 'Cells') for r in rd(f'Electrical/{p}/heat.csv')}
    bodies = {
        c: [
            (r['name'], [f(r[k]) for k in ('x0', 'x1', 'y0', 'y1', 'z0', 'z1')])
            for r in rd(f'{c}/data/shapes.csv')
            if r['what'] == 'add'
        ]
        for c in ('Motors', 'Mill', 'Lathe')
    }
    for c in bodies:  # a round bar stands in the table with its axis: as thick as it is
        R = [r for r in rd(f'{c}/data/shapes.csv') if r['what'] == 'add']
        for (_, b), r in zip(bodies[c], R):
            for i, a in enumerate('xyz'):
                if f(r['r']) and b[2 * i] == b[2 * i + 1]:
                    b[2 * i], b[2 * i + 1] = b[2 * i] - f(r['r']), b[2 * i + 1] + f(r['r'])
    shapes = {c: rd(f'{c}/data/shapes.csv') for c in ('Mill', 'Lathe')}
    layout = {c: rd(f'{c}/electrical/layout.csv') for c in ('Motors', 'Lathe')}
    boards = next(f(r['value']) for r in rd('../electronics/M36/savings.csv') if r['name'] == 'boards.all')
    return dict(
        settings=rd('../electronics/drive/settings.csv'),
        boards=boards,
        bodies=bodies,
        shapes=shapes,
        layout=layout,
        duty=rd('Motors/made/duty.csv'),
        air=rd('Motors/inputs/cabinet_air.csv'),
        heat=heat,
        roofs={k: [o[1] for s, o in ownheads.maker(k)(k)['grille']['ops'] if o[0] == 'polyx'] for k in ownheads.GRILLE},
    )


def rows(s, what, along=None):
    return [r for r in s['rows'] if re.search(what, r['what']) and (not along or r['axis'] == along)]


def longest(part):
    """d and length of a screw from its number, M3x10."""
    m = re.search(r'M([\d.]+)x([\d.]+)', part['part_number'])
    return f(m[1]), f(m[2])


def apart(R):
    """Distances between holes, each once."""
    P = sorted({tuple(round(v, 2) for v in r['at'].values()) for r in R})
    return len(P), [math.dist(a, b) for a, b in itertools.combinations(P, 2)]


def heads(X, P, say):
    F = {r['motor']: r for r in X['front']}
    for k in [k for k in P if k in BASE or k in PLAIN]:
        try:
            one(k, X, P[k], X['pdf'][k], F.get(BASE.get(k)), say)
        except (KeyError, IndexError, StopIteration, TypeError) as e:
            say(k, f'a line is missing on its sheets, nothing to measure: {e!r}')
        steps(k, X, P[k], say)
    if 'A15G' in P:
        try:
            gripper(P['A15G'], X['pdf']['A15G'], say)
        except (KeyError, IndexError, StopIteration, TypeError) as e:
            say('A15G', f'a line is missing on its sheets, nothing to measure: {e!r}')
    duty(X, P, say)
    air(X, P, say)
    drive(X, say)


def sees_through(S):
    """mm of the widest straight way through the slats of a grille, looked at from the side. S: their outlines. A slat reaches over the whole width, so the third direction does not help."""
    ins = [min(z for _, z in s) for s in S]
    a, b = min(ins), max(z for s in S for _, z in s)
    lo, hi = min(y for s in S for y, _ in s), max(y for s in S for y, _ in s)
    best = 0.0
    for i in range(-60, 61):  # up to 72 degrees to both sides
        t = i / 60 * 3.0
        shadow = sorted((min(y - t * (z - a) for y, z in s), max(y - t * (z - a) for y, z in s)) for s in S)
        end = shadow[0][1]
        for u, v in shadow[1:]:
            way = (u - end) * math.cos(math.atan(t))
            if way > best and lo < end + t * (b - a) < hi:  # it comes out behind the grille, not in its walls
                best = way
            end = max(end, v)
    return best


def screws(k, L, S, say):
    """Grille, its opening and its screws."""
    q = ownheads.GRILLE[k]
    x, y = q['holes']
    want = sorted([2 * x, 2 * x, 2 * y, 2 * y, 2 * math.hypot(x, y), 2 * math.hypot(x, y)])
    n, D = apart(rows(S['grille'], r'^Ø4\.5'))
    if n != 4 or any(abs(a - b) > 0.1 for a, b in zip(sorted(D), want)):
        say(k, f'the four holes of the grille do not stand at {x:g} and {y:g} from its middle, where the door has them')
    w, h = S['grille']['size'][:2]
    if any(a - b < 6 for a, b in zip(sorted((w, h)), sorted(q['sheet']))):
        say(k, 'the grille does not cover its opening by 3 mm all round')
    M = [f(v) for v in re.findall(r'[\d.]+', L['mat']['name'])]
    if (
        abs(M[0] - q['mat'][0]) > 0.01
        or abs(M[1] - q['mat'][1]) > 0.01
        or f'{M[0]:g} x {M[1]:g}' not in S['grille']['text']
    ):
        say(k, 'the mat has another size than its seat in the grille')


def air(X, P, say):
    """One table says which cabinet has which fan and filter. The motors to make, the heat of the cabinets and the papers have to say the same."""
    A = {r['cabinet']: r for r in X['air']}
    for c in A.keys() ^ X['heat'].keys():
        say('cabinet_air.csv', f'{c} stands only in one of cabinet_air.csv and heat.csv')
    for c in A.keys() & X['heat'].keys():
        n, h = int(f(A[c]['fans'])), X['heat'][c]
        said = h.get('inside_C') or h.get('inside_C_with_fans')
        t = f(said)
        if n != int(f(h['fans'])):
            say('cabinet_air.csv', f"{c} has {n} fans there and {h['fans']} in heat.csv")
        if t > f(h['limit_C']):
            say('heat.csv', f'{c} gets {t:g} °C warm')
        if f'{said} °C' not in A[c]['why'] or not A[c]['why'].startswith(f"{h['loss_W']} W"):
            say(
                'cabinet_air.csv',
                f"{c}: the reason has another temperature than heat.csv, {h['loss_W']} W and {said} °C",
            )
        out = int(f(A[c]['filters'])) + n * (A[c]['fan'] == 'M36D')
        if out < n:
            say('cabinet_air.csv', f'{c}: the air of {n} fans has {out} ways out')
    for kind, C_ in CABINETS.items():
        want, have = C.Counter(), C.Counter()
        for c in C_:
            if c in A and A[c]['fan']:
                want[A[c]['fan']] += int(f(A[c]['fans']))
        for r in X['replaces']:
            if r['kind'] == kind and r['made'] in ownheads.GRILLE:
                have[r['made']] += int(f(r['pieces']))
        if want != have:
            say('replaces.csv', f'{kind}: {dict(have)} fans for cabinets, cabinet_air.csv has {dict(want)}')
    for a, b in (('fan', 'fans'), ('filter', 'filters')):
        for k in sorted({r[a] for r in X['air']} - {''}):
            n = sum(int(f(r[b])) for r in X['air'] if r[a] == k)
            if k not in P:
                say('cabinet_air.csv', f'{k} has no papers')
            if X['count'].get(k, 0) != n:
                say('own_motors.csv', f"{X['count'].get(k, 0)} x {k} are to be made, the cabinets take {n}")
    openings(X, A, say)
    for k, S in X['roofs'].items():
        if (w := sees_through(S)) > 0.01:
            say(k, f'a straight wire of {w:.1f} mm gets through the grille')


ROOM = {
    'Motors: Cell cabinet': 190.0,
    'Lathe: Cabinet': 101.0,
}  # mm between the plate and the door or lid, as src/cellcabinet.py counts


def openings(X, A, say):
    """Do the sheets of the cells have the openings and holes where cabinet_air.csv puts fan and filter, and is there room before and behind them?"""
    c, wide = ownheads.CHANNEL, {}

    def cut(cell, part, axis, mid, size, holes, d, slots=()):
        """One opening and its four holes in the shapes of a part. mid: the two other directions. slots: from where to where, if bars of the sheet stay across it."""
        Q = [
            [f(r[k]) for k in ('x0', 'x1', 'y0', 'y1', 'z0', 'z1', 'r')]
            for r in X['shapes'][cell]
            if r['name'] == part and r['what'] == 'cut'
        ]
        i, j = [v for v in range(3) if v != axis]
        box = lambda q: (q[2 * i], q[2 * i + 1], q[2 * j], q[2 * j + 1])
        for low, high in slots or [(-size[1] / 2, size[1] / 2)]:
            want = (mid[0] - size[0] / 2, mid[0] + size[0] / 2, mid[1] + low, mid[1] + high)
            if not any(not q[6] and max(abs(a - b) for a, b in zip(box(q), want)) < 0.05 for q in Q):
                say(
                    f'{cell} cell',
                    f'{part} has no opening of {size[0]:g} x {high - low:.4g} at {mid[0]:g}, {mid[1] + (low + high) / 2:.5g}',
                )
        for u in (-holes[0], holes[0]):
            for w in (-holes[1], holes[1]):
                if not any(
                    abs(q[6] - d / 2) < 0.01 and math.dist((q[2 * i], q[2 * j]), (mid[0] + u, mid[1] + w)) < 0.05
                    for q in Q
                ):
                    say(
                        f'{cell} cell',
                        f'{part} has no hole of {d:g} at {mid[0] + u:g}, {mid[1] + w:g} for our own fan or filter',
                    )

    def free(name, cell, lo, hi, own):
        for n, b in X['bodies'][cell]:
            if (
                n not in own
                and not n.startswith(('Cabinet fan', 'Cabinet outlet'))
                and all(b[2 * i] < hi[i] - 0.01 and b[2 * i + 1] > lo[i] + 0.01 for i in range(3))
            ):
                say(f'{cell} cell', f'{n} stands where the {name} of the cabinet goes')

    def drawn(cell, name, lo, hi, axis):
        """Is it a part of the cell, as large and at the place that the table says? Without it nobody sees the open hole or the hit. lo and hi without the motor behind it."""
        B = [b for n, b in X['bodies'][cell] if n == name]
        have = [(min(b[2 * i] for b in B), max(b[2 * i + 1] for b in B)) for i in range(3)] if B else None
        if not B or any(abs(have[i][0] - lo[i]) > 0.1 or abs(have[i][1] - hi[i]) > 0.1 for i in range(3) if i != axis):
            say(f'{cell} cell', f'{name} is not drawn where cabinet_air.csv puts it')

    for name, r in A.items():
        cell = name.split(':')[0]
        P = [
            (r[k] or r['fan'], f(r[f'{k}_x']), f(r[f'{k}_y']))
            for k in ('fan', 'filter')
            if r[f'{k}_x'] and ' ' not in r[f'{k}_x']
        ]
        body = [b for n, b in X['bodies'].get(cell, ()) if n in ('Cabinet', 'Cell cabinet', 'Cabinet lid')]
        if not P or not body:
            continue
        lo, hi = [min(b[2 * i] for b in body) for i in range(3)], [max(b[2 * i + 1] for b in body) for i in range(3)]
        for n, (k, x, y) in enumerate(P):
            q, z, what = ownheads.GRILLE[k], lo[2] + y, 'grille of the fan' if not n else 'grille of the exhaust filter'
            u, w = q['flange']
            t = q['mat'][2] + ownheads.SLAT['deep']
            part = 'Cabinet outlet' if n else 'Cabinet fan'
            if cell == 'Lathe':  # its lid looks to -x
                mid = hi[1] - x, z
                cut(cell, 'Cabinet lid', 0, mid, q['sheet'], q['holes'], 4.5)
                free(what, cell, (lo[0] - t, mid[0] - u, z - w), (lo[0], mid[0] + u, z + w), ())
                drawn(cell, f'{part} grille', (lo[0] - t, mid[0] - u, z - w), (lo[0], mid[0] + u, z + w), 0)
            elif (
                cell == 'Motors'
            ):  # bought, its door looks to +y: nothing to compare, the text for the workshop comes from the same table
                mid = hi[0] - x, z
                free(what, cell, (mid[0] - u, hi[1], z - w), (mid[0] + u, hi[1] + t, z + w), ())
                drawn(cell, f'{part} grille', (mid[0] - u, hi[1], z - w), (mid[0] + u, hi[1] + t, z + w), 1)
            else:
                mid = hi[0] - x, z
                cut(cell, 'Cabinet', 1, mid, c['outlet' if n else 'fan'], c['screws'], 4.5)
                cut(cell, 'Cabinet door', 1, mid, q['sheet'], q['holes'], 6.0, ownheads.slots(k))
                if (
                    max(b - a for a, b in ownheads.slots(k)) > 20
                ):  # ISO 13857, table 4: over 20 mm an arm goes 850 mm deep, up to 20 a hand 120
                    say(
                        'Mill cell',
                        'the bars in its door leave more than 20 mm: an arm gets through when the printed grille breaks',
                    )
                free(
                    'box of the ' + ('outlet' if n else 'fan'),
                    cell,
                    (mid[0] - c['wide'], hi[1], z - c['high']),
                    (mid[0] + c['wide'], hi[1] + c['long'], z + c['high']),
                    ('Housing back left',),
                )
                door = max(b[3] for m, b in X['bodies'][cell] if m == 'Cabinet door')
                gap = door - q['thick'] - hi[1] - c['long']
                if abs(gap - c['soft']) > 0.05:
                    say(
                        'Mill cell', f'{gap:.1f} mm are left between box and door, the foam of 3 mm wants {c["soft"]:g}'
                    )
                free(what, cell, (mid[0] - u, door, z - w), (mid[0] + u, door + t, z + w), ())
                drawn(cell, f'{part} grille', (mid[0] - u, door, z - w), (mid[0] + u, door + t, z + w), 1)
                drawn(cell, part, (mid[0] - c['wide'], 0, z - c['high']), (mid[0] + c['wide'], 0, z + c['high']), 1)
        if (
            name in ROOM
        ):  # what stands on the plate behind fan and filter. Places in layout.csv count from the plate, 15 mm inside of the door
            for (k, x, y), deep, half in zip(P, (57.5, 13.0), (74.0, 70.0)):
                for d in X['layout'][cell]:
                    a, b = f(d['x']) + 15, f(d['y']) + 15
                    if (
                        d['cabinet'] == name
                        and a < x + half
                        and a + f(d['width']) > x - half
                        and b < y + half
                        and b + f(d['height']) > y - half
                        and f(d['depth']) + deep + 10 > ROOM[name]
                    ):
                        say(f'{cell} cell', f"{d['device']} stands less than 10 mm behind the {k} in the door")


def one(k, X, L, S, front, say):
    if k in SEAT:
        d, long = longest(L['motor_screws'])
        flat = 'DIN 965' in L['motor_screws']['part_number']
        thick = 0.0
        for n in SEAT[k]:
            R = rows(S[n], rf'^Ø[\d.]+ for M{d:g}\b' + ('|^countersink' if flat else ''), 'z')
            n_of, D = apart(rows(S[n], rf'^Ø[\d.]+ for M{d:g}\b', 'z'))
            at = {tuple(r['at'].values()) for r in rows(S[n], rf'^Ø[\d.]+ for M{d:g}\b', 'z')}
            R = [r for r in R if tuple(r['at'].values()) in at]
            thick += max(r['b'] for r in R) - min(r['a'] for r in R)
            half = f(front['half_pitch'])
            good = (2 * half, 2 * half * (1 / math.sqrt(2) if 'axes' in front['holes'] else math.sqrt(2)))
            if n_of != int(L['motor_screws']['pieces']) or any(min(abs(v - g) for g in good) > 0.06 for v in D):
                say(k, f'the holes in the {n.replace("_", " ")} do not stand over the threads of the motor')
        deep = long - thick
        if deep > f(front['screw_in']) + 0.02:
            say(k, f'the screws go {deep:.1f} into the motor, {front["screw_in"]} are allowed')
        if deep < 0.9 * d:
            say(k, f'the screws hold in {deep:.1f} mm of thread only')
    if k in ONSHAFT:
        s = S[ONSHAFT[k]]
        bore = rows(s, rf"^Ø{f(front['shaft']):g} H7", 'z')
        if not bore:
            say(k, f'the {ONSHAFT[k]} has no bore Ø{front["shaft"]} H7 for the shaft of the motor')
        elif max(r['b'] - r['a'] for r in bore) < 1.5 * f(front['shaft']):
            say(k, f'the {ONSHAFT[k]} sits on too little of the shaft')
    if k in ownheads.PUMP:
        pump(k, L, S, say)
    if k == 'M20G':
        worm(L, S, say)
    if k in ('M36C', 'M36D', 'M36B'):
        gap = (max(f(re.match(r'Ø([\d.]+)', r['what'])[1]) for r in rows(S['frame'], r'^Ø', 'z')) - max(S['wheel']['size'][:2])) / 2  # fmt: skip
        if not 0.5 <= gap <= 2.2:
            say(k, f'{gap:.2f} of air between wheel and ring')
    if k in ownheads.GRILLE:
        screws(k, L, S, say)
    if k == 'M36D':
        a, b = (apart(rows(S[n], r'^Ø4\.5')) for n in ('frame', 'outlet'))
        if a[0] != 4 or b[0] != 4 or any(abs(u - v) > 0.1 for u, v in zip(sorted(a[1]), sorted(b[1]))):
            say(k, 'the two boxes have different holes for their screws')
        if any(abs(u - v) > 0.05 for u, v in zip(S['frame']['size'], S['outlet']['size'])):
            say(k, 'the two boxes have different sizes: one of them does not touch the door')
    if k == 'M36C':
        a, b = (apart(rows(S[n], r'^Ø4\.5')) for n in ('frame', 'grille'))
        if a[0] != 4 or b[0] != 4 or any(abs(u - v) > 0.1 for u, v in zip(sorted(a[1]), sorted(b[1]))):
            say(k, 'the four screws through the door do not meet the holes of frame and grille')
    if k == 'M36H':
        a, b = (apart(rows(S[n], r'^Ø4\.5')) for n in ('stand', 'plate'))
        if a[0] != 4 or b[0] != 4 or any(abs(u - v) > 0.1 for u, v in zip(sorted(a[1]), sorted(b[1]))):
            say(k, 'the four screws through the roof do not meet the holes of stand and plate')
        if any(r['b'] - r['a'] > 6 for r in rows(S['sleeve'], r'^M3-6H')):
            say(k, 'a set screw of the sleeve stands in a fin')
        if not rows(S['sleeve'], r'^Ø6 H7') or not rows(S['hot_shaft'], r'^outside Ø6(?![\d.])'):
            say(k, 'sleeve and hot shaft have different sizes')


def ring(spec):
    return [f(v) for v in re.search(r'bearing ([\d.]+) x ([\d.]+) x ([\d.]+)', spec).groups()]


def pump(k, L, S, say):
    d, D, w = ring(L['rod_bearing']['specification'])
    seat = rows(S['rod'], rf'^Ø{D:g} N7', 'z')
    if not seat or not w <= seat[0]['b'] - seat[0]['a'] <= w + 1:
        say(k, 'the rod has no seat with a fit for its bearing')
    pin = rows(S['eccentric'], rf'^outside Ø{d:g}(?![\d.])', 'z')
    bore = rows(S['eccentric'], r'^Ø5 H7', 'z')
    if not pin or not w <= pin[0]['b'] - pin[0]['a'] <= w + 1.5 or f'Ø{d:g} k6' not in S['eccentric']['text']:
        say(k, 'the pin of the eccentric does not carry the bearing')
    throw = math.dist(tuple(pin[0]['at'].values()), tuple(bore[0]['at'].values()))
    if abs(throw - ownheads.PUMP[k]['throw']) > 0.02:
        say(k, f'the pin stands {throw:.2f} beside the shaft, duty.csv counts with {ownheads.PUMP[k]["throw"]:g}')
    # the long screws: under the head a washer, then cover, sheet, plate, diaphragm, case, and the nut in its slot
    size, long = longest(L['head_screws'])
    between = f(re.search(r'([\d.]+) thick', L['head_washers']['specification'])[1]) + sum(S[n]['size'][0] for n in ('cover', 'valve_sheet', 'valve_plate', 'diaphragm'))  # fmt: skip
    case = S['case']
    R = sorted(
        (r for r in rows(case, rf'^Ø[\d.]+ for M{size:g}\b', 'x') if r['b'] > 0.99 * case['size'][0]),
        key=lambda r: r['a'],
    )
    low = [r for r in rows(case, rf'^Ø[\d.]+ for M{size:g}\b', 'x') if r['b'] < R[0]['a']]
    roof, end = R[0]['b'] - R[0]['a'], R[0]['b'] - min(r['a'] for r in low)
    nut = f(re.search(r'([\d.]+) high', L['nuts']['specification'])[1])
    reach = long - between
    if reach < roof + nut - 0.05:
        say(k, f'the long screws end {roof + nut - reach:.1f} before the end of their nuts')
    if reach > end - 0.2:
        say(k, 'the long screws touch the bottom of their holes')
    sets = [
        apart(rows(S[n], rf'^Ø[\d.]+ for M{size:g}\b', 'x'))
        for n in ('case', 'diaphragm', 'valve_plate', 'valve_sheet', 'cover')
    ]
    if any(a[0] != 4 or any(abs(u - v) > 0.1 for u, v in zip(sorted(a[1]), sorted(sets[0][1]))) for a in sets):
        say(k, 'the four holes of case, diaphragm, plate, sheet and cover do not lie over each other')
    # the rubber between the discs
    thread = f(re.search(r'([\d.]+) long', rows(S['upper_disc'], r'thread outside')[0]['what'])[1])
    into = thread - S['diaphragm']['size'][0] - S['lower_disc']['size'][0]
    have = f(re.search(r'([\d.]+) long', rows(S['rod'], r'^M4-6H')[0]['what'])[1])
    if not 6 <= into <= have:
        say(k, f'the upper disc goes {into:.1f} into the rod, its thread is {have:g} deep')
    if len(rows(S['cover'], r'^Ø8\.8', 'z')) != 2 or 'G1/8' not in S['cover']['text']:
        say(k, 'the cover has not two ports G1/8')
    if not 0.1 <= S['case']['size'][1] - 7 - S['lid']['size'][0] <= 0.5:
        say(k, 'the lid does not go into the case')
    drain = rows(case, r'^Ø5(?![\d.])', 'x') + rows(case, r'^Ø4(?![\d.])', 'y')
    if len(drain) < 3:
        say(k, 'the case has no holes that let water out below and at both sides')


def worm(L, S, say):
    k, q = 'M20G', ownheads.WORM
    d, D, w = ring(L['worm_bearing']['specification'])
    c, l = S['case'], S['lid']
    seat, bush = rows(c, rf'^Ø{D:g} H7', 'z'), rows(c, r'^Ø10 H7', 'x')
    if not seat or seat[0]['b'] - seat[0]['a'] < w:
        return say(k, 'the case has no seat with a fit for the bearing of the worm')
    if not bush or not rows(l, r'^Ø10 H7', 'x'):
        return say(k, 'case or lid has no bore for its bush')
    far = abs(bush[0]['at']['y'] - seat[0]['at']['y'])
    want = q['teeth'] * q['pitch'] / (2 * math.pi) + q['mid'] / 2
    if abs(far - want) > 0.04:
        say(k, f'the axes stand {far:.2f} apart, worm and wheel need {want:.2f}')
    if f"{q['teeth']} teeth" not in S['wheel']['text'] or f"distance of both axes {far:.4g}" not in c['text']:
        say(k, 'the sheets of wheel and case say something else than the ratio of duty.csv')
    if not rows(S['worm'], r'^outside M8-6g') or not rows(S['worm'], rf'^outside Ø{d:g}(?![\d.])'):
        say(k, 'the worm has no thread M8 or no seat for its bearing')
    if not rows(S['worm'], r'^outside Ø2\.58'):
        say(k, 'the spigot of the worm does not go into the hollow shaft of 2.6')
    if not rows(S['wheel'], r'^Ø6 H7') and 'Ø6 H7' not in S['wheel']['text']:
        say(k, 'the wheel has no bore Ø6 H7')
    # both bores of the bushes in one line, seen from the holes of the lid
    n = lambda s, what: [tuple(r['at'].values()) for r in rows(s, what, 'x')]
    a, b = n(c, r'^M3-6H'), n(l, r'^Ø3\.4 for M3')
    A, B = tuple(bush[0]['at'].values()), n(l, r'^Ø10 H7')[0]
    near = sorted(math.dist(p, A) for p in a)
    if any(min(abs(math.dist(p, B) - v) for v in near) > 0.06 for p in b):
        say(k, 'the lid does not bring its bush into line with the one of the case')


def gripper(L, S, say):
    k = 'A15G'
    pin = f(re.search(r'x([\d.]+)$', next(r['stock'] for r in L.values() if r['part'] == 'guide_pins'))[1])
    if not pin - 0.1 <= S['body']['size'][1] <= pin + 1:
        say(k, 'the guide pins are not as long as the body is wide')
    if apart(rows(S['body'], r'^Ø3 H7', 'y'))[1][:1] != apart(rows(S['jaw_a'], r'^Ø3\.02|^Ø3 F7|^Ø3\b', 'y'))[1][:1]:
        say(k, 'the pins of body and jaw do not stand equally far apart')
    if any(abs(a - b) > 0.01 for a, b in zip(S['jaw_a']['size'], S['jaw_b']['size'])):
        say(k, 'the jaws have different sizes')
    a, b = ([(r['at']['x'], r['at']['z']) for r in rows(S[n], r'^M3-6H', 'y')] for n in ('jaw_a', 'jaw_b'))
    if len(a) != 2 or sorted(a) != sorted(b) or abs(abs(a[0][1] - a[1][1]) - 6) > 0.02:
        say(k, 'the threads of the fingers are not the same two in both jaws')
    if any(len(rows(S[n], r'^Ø2\.5 H7', 'x')) != 2 or rows(S[n], r'^M', 'x') for n in ('jaw_a', 'jaw_b')):
        say(k, 'a jaw has no reamed bore for the pin of the wedge')
    if S['body']['size'][0] > 24.01 or S['body']['size'][1] > 32.01:
        say(k, 'the body is larger than the place of the bought gripper')
    if not rows(S['wedge'], r'^M3-6H') or 'M3-6g' not in S['shaft']['text'] or not rows(S['shaft'], r'^outside Ø2\.93'):
        say(k, 'screw and nut have no thread M3')
    side = [r for r in rows(S['body'], r'^M3-6H', 'x')]
    if len(side) != 4 or abs(apart(side)[1][0] - 16) > 0.02:
        say(k, 'the threads for the holder of the machine are not 16 apart on both sides')


def drive(X, say):
    """The drive board on the motor has to give the speed that the air and the water are calculated with, and there have to be boards enough."""
    S = {}
    for r in X['settings']:
        for k in re.findall(r'\b(M36[A-Z])\b', r['note']):
            S.setdefault(k, set()).add(round(f(r['speed']) * 60 / 1000))
    for k, q in (ownheads.FAN | ownheads.PUMP).items():
        want = {q['rpm']} | ({q['water']} if 'water' in q else set())
        if k in X['count'] and S.get(k, set()) != want:
            say(
                'settings.csv',
                f'{k} is calculated with {sorted(want)} rpm, the program of its board gives {sorted(S.get(k, ()))}',
            )
    codes = [int(r['bridges']) for r in X['settings'] if r['motor'] == 'M36']
    if len(set(codes)) != len(codes):
        say('settings.csv', 'two uses of the board M36 have the same solder bridges')
    n = sum(v for k, v in X['count'].items() if k.startswith('M36'))
    if n > X['boards']:
        say('electronics/M36', f'{n} motors M36 take a board each, the panels give {X["boards"]:g}')


def steps(k, X, L, say):
    R = [r for r in X['steps'] if r['motor'] == k]
    if not R:
        return say(k, 'nobody says in which order it is put together')
    if [int(r['no']) for r in R] != sorted({int(r['no']) for r in R}):
        say(k, 'its steps are out of order')
    if re.search(r'[{?]', ' '.join(' '.join(r.values()) for r in R)):
        say(k, 'a step has an empty place')
    low = ' '.join(r['work'] for r in R).lower()
    for n in L:
        if n not in WORD:
            say(k, f'the check does not know the part {n}')
        elif not re.search(WORD[n], low):
            say(k, f'no step puts in the {n.replace("_", " ")}')
    if k in ownheads.PUMP:
        rod, pin = (next((int(r['no']) for r in R if re.search(t, r['work'].lower())), 0) for t in ('rod into the case', 'eccentric from the open side|the eccentric from'))  # fmt: skip
        if not rod or pin < rod:
            say(k, 'the eccentric goes in before the rod: it does not pass')


def duty(X, P, say):
    still = {r['made'] for r in X['replaces'] if r['first_line'] == 'buy'}
    made = {r['made'] for r in X['replaces']} - still
    seen = C.Counter()
    for r in X['duty']:
        seen[r['kind']] += 1
        has, need = f(r['gives']), f(r['need'])
        ok = has >= need * 0.995 if r['rule'] == 'least' else has <= need * 1.005
        if ok != (r['met'] == 'yes'):
            say('duty.csv', f"{r['kind']}: {r['what']}: the word {r['met']} does not agree with the numbers")
        if not ok and r['kind'] not in still:
            say(
                'duty.csv',
                f"{r['kind']}: {r['what']}: {r['gives']} of {r['need']} {r['unit']}, and the first line makes it all the same",
            )
        if not r['source'] or not r['need_is']:
            say('duty.csv', f"{r['kind']}: {r['what']}: nobody says where the need comes from")
    for k in [*BASE, *SAME, *PLAIN]:
        if (k in made or k in PLAIN) and not seen[k] and k != 'M36F':
            say('duty.csv', f'{k} takes the place of a bought thing, and nobody says what the place needs')
        if k in made and k not in P:
            say('duty.csv', f'{k} takes the place of a bought thing and has no papers')


def plants(plant, X, tools):
    """Faults for ownmotorcheck.py --test."""
    put, word, move, size = tools
    plant(
        'screws of the pump that run into the winding',
        put('M36P', 'motor_screws', part_number='DIN 965 M3x12'),
        'into the motor',
    )
    plant(
        'screws of the pump that hold in two turns',
        put('M36A', 'motor_screws', part_number='DIN 965 M3x8'),
        'of thread only',
    )
    plant(
        'holes of a clamp ring on a circle of 25', move('M36P', 'clamp_ring', r'Ø3.4 for M3', x=0.5), 'over the threads'
    )
    plant(
        'three holes in the cheek of the labels, one 0.5 away',
        move('M20F', 'cheek', r'Ø2.4 for M2', y=0.5),
        'over the threads',
    )
    plant('an eccentric for a shaft of 6', word('M36P', 'eccentric', r'^Ø5 H7', 'Ø6 H7'), 'shaft of the motor')
    plant('a roller without a fit', word('M20F', 'roller', r'^Ø5 H7.*', 'Ø5'), 'shaft of the motor')
    plant('a fan wheel that sits on 5 mm', move('M36F', 'wheel', r'^Ø5 H7', a=8.0), 'too little of the shaft')
    plant('the throw of the pump 0.2 larger', move('M36P', 'eccentric', r'^outside Ø12', x=0.2), 'beside the shaft')
    plant('a seat of the rod without its fit', word('M36A', 'rod', r'^Ø21 N7.*', 'Ø21'), 'seat with a fit')
    plant('long screws of 25', put('M36P', 'head_screws', part_number='DIN 912 M3x25'), 'their nuts')
    plant('long screws of 35', put('M36A', 'head_screws', part_number='DIN 912 M3x35'), 'touch the bottom')
    plant(
        'a hole of the valve plate 0.6 beside the others',
        move('M36A', 'valve_plate', r'Ø3.4 for M3', y=0.6),
        'over each other',
    )
    plant('a cover with one port', word('M36P', 'cover', r'^Ø8\.8', 'Ø6'), 'two ports')
    plant('a lid as large as its hole', size('M36P', 'lid', 0, 0.3), 'lid does not')
    plant('a case that keeps the water', word('M36A', 'case', r'^Ø5$', 'Ø3'), 'water out')
    plant('worm and wheel 0.2 too far apart', move('M20G', 'case', r'^Ø10 H7', y=0.2), 'apart')
    plant('a bush of the lid 0.3 out of line', move('M20G', 'lid', r'^Ø10 H7', y=0.3), 'into line')
    plant(
        'a worm that does not go into the hollow shaft',
        word('M20G', 'worm', r'^outside Ø2\.58', 'outside Ø2.8'),
        'hollow shaft',
    )
    plant('a fan wheel that touches its ring', size('M36C', 'wheel', 1, 2.6), 'of air')
    plant('a grille with a hole beside its screw', move('M36C', 'grille', r'^Ø4\.5', x=1.0), 'through the door')
    plant(
        'an exhaust filter with a hole beside its screw',
        move('V120', 'grille', r'^Ø4\.5', x=1.0),
        'where the door has them',
    )
    plant('a grille 2 mm too narrow for its opening', size('M36D', 'grille', 0, -18.0), 'does not cover')
    plant('a mat of 110 for the seat of 116', put('V120', 'mat', name='Filter mat 110 x 116'), 'another size')
    plant('a box of the outlet 2 mm shorter', size('M36D', 'outlet', 2, -2.0), 'does not touch the door')
    plant('an outlet with other holes', move('M36D', 'outlet', r'^Ø4\.5', x=1.0), 'different holes')
    plant('every second slat is missing', lambda Y: Y['roofs'].update(V120=Y['roofs']['V120'][::2]), 'gets through')
    plant(
        'flat slats 8 mm apart, as they were',
        lambda Y: Y['roofs'].update(M36C=[[(y, 0), (y + 2, 0), (y + 2, 6), (y, 6)] for y in range(-55, 56, 10)]),
        'gets through',
    )
    plant(
        'three fans in a cabinet of the table, two in heat.csv',
        lambda Y: next(r for r in Y['air'] if r['cabinet'] == 'D1').update(fans='3'),
        'in heat.csv',
    )
    plant(
        'a cabinet with a way in and no way out',
        lambda Y: next(r for r in Y['air'] if r['cabinet'] == 'cells cabinet').update(filters='0'),
        'ways out',
    )
    plant(
        'the fan of the lathe cell is not on the list of motors',
        lambda Y: Y.update(replaces=[r for r in Y['replaces'] if (r['kind'], r['made']) != ('lathe cell', 'M36C')]),
        'fans for cabinets',
    )
    plant(
        'one fan fewer to make than the cabinets take',
        lambda Y: Y['count'].update(M36C=Y['count'].get('M36C', 0) - 1),
        'the cabinets take',
    )
    plant(
        'the board of the cabinet fan turns it with 5,000 rpm, as it was',
        lambda Y: next(r for r in Y['settings'] if 'M36C' in r['note']).update(speed='83333'),
        'the program of its board gives',
    )
    plant(
        'two fans with the same solder bridges',
        lambda Y: next(r for r in Y['settings'] if 'M36D' in r['note']).update(bridges='6'),
        'the same solder bridges',
    )
    plant('three panels of drive boards, as it was', lambda Y: Y.update(boards=30), 'take a board each')
    plant('a cabinet without its fan', lambda Y: Y['heat']['Mill: Cabinet'].update(fans='0', inside_C='85.5'), 'warm')
    plant(
        'an old temperature in the reason',
        lambda Y: Y['heat']['D2'].update(inside_C_with_fans='43.1'),
        'another temperature',
    )
    shape = lambda Y, cell, part, i: [
        r for r in Y['shapes'][cell] if r['name'] == part and r['what'] == 'cut' and (f(r['r']) == 0) == (i < 2)
    ]
    plant(
        'an opening in the lid of the lathe cell 5 mm too low',
        lambda Y: shape(Y, 'Lathe', 'Cabinet lid', 0)[0].update(z0='1460', z1='1584'),
        'has no opening',
    )
    plant(
        'the holes of the outlet are missing in the end of the cabinet of the mill cell',
        lambda Y: Y['shapes'].update(
            Mill=[r for r in Y['shapes']['Mill'] if not (r['name'] == 'Cabinet' and f(r['z0']) > 500 and f(r['r']))]
        ),
        'has no hole',
    )
    plant(
        'holes of 4.5 in the door, where rivet nuts go',
        lambda Y: [r.update(r='2.25') for r in Y['shapes']['Mill'] if r['name'] == 'Cabinet door' and r['r'] == '3'],
        'has no hole',
    )
    plant(
        'a chip rack before the fan of the mill cell',
        lambda Y: Y['bodies']['Mill'].append(('Chip rack', [4850, 4950, 2960, 3000, 100, 200])),
        'stands where',
    )
    plant(
        'a door of the mill cell without one of its bars',
        lambda Y: (lambda q: Y['shapes']['Mill'].remove(q[1]) or q[0].update(z1=q[1]['z1']))(
            shape(Y, 'Mill', 'Cabinet door', 0)[:2]
        ),
        'has no opening',
    )
    plant(
        'no grille before the outlet of the mill cell',
        lambda Y: Y['bodies'].update(Mill=[b for b in Y['bodies']['Mill'] if b[0] != 'Cabinet outlet grille']),
        'is not drawn',
    )
    plant(
        'the box of the fan of the mill cell stands 5 mm too high',
        lambda Y: Y['bodies'].update(
            Mill=[(n, [*b[:4], b[4] + 5, b[5] + 5] if n == 'Cabinet fan' else b) for n, b in Y['bodies']['Mill']]
        ),
        'is not drawn',
    )
    plant(
        'a door 3 mm further away',
        lambda Y: [b.__setitem__(slice(2, 4), [2956.0, 2958.0]) for n, b in Y['bodies']['Mill'] if n == 'Cabinet door'],
        'the foam',
    )
    plant(
        'a fan before the drives of the motor cell',
        lambda Y: next(r for r in Y['air'] if r['cabinet'] == 'Motors: Cell cabinet').update(fan_x='180', fan_y='285'),
        'stands less than',
    )
    plant('a plate for another roof', move('M36H', 'plate', r'^Ø4\.5', y=2.0), 'through the roof')
    plant('a finger thread 1 mm beside', move('A15G', 'jaw_b', r'^M3-6H', z=1.0), 'fingers')
    plant(
        'a finger thread that is called a reamed hole',
        word('A15G', 'jaw_a', r'^M3-6H.*', 'Ø2.5 H7 (+0.010/0)'),
        'fingers',
    )
    plant(
        'a thread in place of the reamed bore for the pin',
        word('A15G', 'jaw_b', r'^Ø2\.5 H7.*', 'M3-6H, thread 5.25 long, drill 2.5'),
        'reamed bore',
    )
    plant('a set screw through a fin', move('M36H', 'sleeve', r'^M3-6H', b=9.0), 'fin')
    plant('a gripper wider than its place', size('A15G', 'body', 1, 2.0), 'body')
    plant('nobody puts the diaphragm in', lambda Y: [r.update(work=r['work'].replace('diaphragm', 'part')) for r in Y['steps'] if r['motor'] == 'M36P'], 'diaphragm')  # fmt: skip
    plant('the eccentric before the rod', lambda Y: [r.update(work=r['work'].replace('Rod into the case from above', 'Rod')) for r in Y['steps'] if r['motor'] == 'M36A'], 'does not pass')  # fmt: skip
    plant('a pump that is too weak and is made all the same', lambda Y: next(r for r in Y['duty'] if r['key'] == 'vacuum_flow').update(gives='1.6', met='NO'), 'all the same')  # fmt: skip
    plant('a miss that is called met', lambda Y: next(r for r in Y['duty'] if r['key'] == 'grip_force').update(gives='4'), 'does not agree')  # fmt: skip
    plant('the weak fan of the oven is made', lambda Y: next(r for r in Y['replaces'] if r['made'] == 'M36B').update(first_line=''), 'all the same')  # fmt: skip
    plant('nobody knows what the winch needs', lambda Y: Y.update(duty=[r for r in Y['duty'] if r['kind'] != 'M20G']), 'what the place needs')  # fmt: skip
