"""Do our own drive boards fit the motors that carry them, and does the plug of a motor fit the drive D4?

ownmotorcheck.py asks it. The boards come from electronics/, as their own program wrote them: every part is a block in shape.csv. The motors come from ownparts.py and
ownheads.py. FreeCAD looks for clashes when ownmotors.py draws the sheets. Here the same is asked again without it, and with a little air: points in every block of a board,
none of them may lie in metal. Not seen here: solder, wires, and how warm a board gets in its pocket."""

import csv, json, pathlib, re

import numpy as np

import ownheads, ownparts

E = pathlib.Path(__file__).resolve().parents[2] / 'electronics'
D = E.parent / 'design'
STRIPS = ('A15', 'A15L', 'A15G', 'M20G', 'M20F')
AIR = 0.08  # mm between a part of a board and what lies below it
OVER = {
    'M20': 13.4,
    'M15': 8.4,
}  # mm from the axis to the side of the strip with the parts: electronics/drive/motor.py counts its fields with it


def rooms():
    """The places where our own motors stand with their boards in the machines, as the units there are drawn (feeds.py), and the back of the M36 as the cells draw it."""
    U = json.loads((D / 'Units/feeds.json').read_text(encoding='utf-8'))
    size = lambda b: sorted(round(b['box'][1][i] - b['box'][0][i], 2) for i in range(3))
    drawn = {u['axis']: {b['name']: size(b) for b in u['boxes']} for u in U if u['axis']}
    with open(D / 'data/axes.csv', encoding='utf-8-sig', newline='') as f:
        gears = sorted(
            {
                v
                for r in csv.DictReader(f)
                if 'worm gearmotor' in ' '.join(map(str, r.values()))
                for v in r.values()
                if re.fullmatch(r'[\w-]+/[A-Z]\d+', v or '')
            }
        )
    with open(D / 'Holders/holders.csv', encoding='utf-8', newline='') as f:
        old = [
            f"{r['machine']} {r['item']}"
            for r in csv.DictReader(f)
            if r['part_number'] == 'RM-ASMO-05Y' and r['result'] != 'unit of its own'
        ]
    kit = re.search(r'^BOARD = ([\d.]+), ([\d.]+)', (D / 'Motors/src/kit.py').read_text(encoding='utf-8'), re.M)
    return dict(drawn=drawn, gears=gears, holders=old, back=float(kit[2]))


def read():
    """What the check looks at, so that a test can spoil it."""
    text = (E / 'A15/circuit.py').read_text(encoding='utf-8')
    num = lambda what: [
        float(v) for v in re.findall(r'-?[\d.]+', re.search(rf'^{re.escape(what)} = ([^#\n]*)', text, re.M)[1])
    ]
    B = {k: ownparts.build(k) for k in (*STRIPS, 'M20', 'M36')}
    ops = {
        k: {p['key']: p['ops'] for p in M.parts if p['ops']} | ({'board': M.strip} if M.strip else {})
        for k, M in B.items()
    }
    for k in ('M20G', 'M20F'):
        ops[k] |= {f'motor {n}': o for n, o in ops['M20'].items()}
    plug = {
        r[0]: [c.strip() for c in r[1:9]]
        for r in (
            l.strip('| \n').split('|')
            for l in (E / 'D4/README.md').read_text(encoding='utf-8').splitlines()
            if re.match(r'\| (ENC|MOTOR) 1 to 4', l)
        )
    }
    return dict(rooms=rooms(), strip=dict(numbers=num('FACE, FLOOR, SEAT, BESIDE'), rods=num('RODS_AT'), axis=num('AXIS, SPREAD')[0], cut=num('CUT')[0], long=num('W, D')[0], halls=num('RODS')), ops=ops, plug={k.split()[0]: v for k, v in plug.items()}, own=dict(ownparts.STRIP), cut15=ownheads.CUT15, axis15=ownheads.AXIS15)  # fmt: skip


def inside(ops, x, y, z):
    """Which of these points lie in the part? The kinds of blocks that stand beside a board."""
    hit = np.zeros(x.shape, bool)
    for sign, (kind, *v) in ops:
        if kind == 'box':
            now = (v[0] < x) & (x < v[1]) & (v[2] < y) & (y < v[3]) & (v[4] < z) & (z < v[5])
        elif kind == 'cyl':
            now = (v[1] < z) & (z < v[2]) & ((x - v[3]) ** 2 + (y - v[4]) ** 2 < v[0] ** 2)
        elif kind == 'ring':
            now = (v[2] < z) & (z < v[3]) & (v[0] ** 2 < x * x + y * y) & (x * x + y * y < v[1] ** 2)
        elif kind == 'cylx':
            now = (v[1] < x) & (x < v[2]) & ((y - v[3]) ** 2 + (z - v[4]) ** 2 < v[0] ** 2)
        elif kind == 'cyly':
            now = (v[1] < y) & (y < v[2]) & ((x - v[3]) ** 2 + (z - v[4]) ** 2 < v[0] ** 2)
        elif kind == 'poly':
            P, a, b = v
            now = np.zeros(x.shape, bool)
            for p, q in zip(P, [*P[1:], P[0]]):
                if p[1] != q[1]:
                    now ^= ((p[1] > y) != (q[1] > y)) & (x < (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]) + p[0])
            now &= (a < z) & (z < b)
        else:
            continue  # wheels, slanting slots and countersinks stand far from a board
        hit = hit | now if sign > 0 else hit & ~now
    return hit


def grid(a, b, step=0.5):
    return np.linspace(a, b, max(2, int((b - a) / step) + 2))


def span(ops):
    """The box around a part, large enough."""
    out = []
    for sign, (kind, *v) in ops:
        if sign > 0 and kind in ('box', 'cyl', 'ring', 'cylx', 'cyly', 'poly'):
            r = v[0] if kind[:3] == 'cyl' else v[1] if kind == 'ring' else 0
            if kind == 'poly':
                xs, ys = [p[0] for p in v[0]], [p[1] for p in v[0]]
                out.append((min(xs), max(xs), min(ys), max(ys), v[1], v[2]))
            else:
                out.append(tuple(v) if kind == 'box' else (v[3] - r, v[3] + r, v[4] - r, v[4] + r, v[1], v[2]) if kind == 'cyl' else (-r, r, -r, r, v[2], v[3]) if kind == 'ring' else (v[1], v[2], v[3] - r, v[3] + r, v[4] - r, v[4] + r) if kind == 'cylx' else (v[3] - r, v[3] + r, v[1], v[2], v[4] - r, v[4] + r))  # fmt: skip
    return [min(o[i] for o in out) if i % 2 == 0 else max(o[i] for o in out) for i in range(6)] if out else None


def clash(P, say, k):
    """The parts of the board are looked at with some air towards the motor and away from it, the bare plate lies on its floor and gets none."""
    board = [o for _, o in P['board']]
    boxes = {n: span(o) for n, o in P.items() if n != 'board'}
    for i, (_, x0, x1, y0, y1, z0, z1) in enumerate(board):
        d = -0.01 if x1 - x0 > 13.9 else AIR
        a = (x0, x1, y0 - d, y1 + d, z0, z1) if d < 0 else (x0 + 0.01, x1 - 0.01, y0 - d, y1 + d, z0 + 0.01, z1 - 0.01)
        a = (x0 + 0.01, x1 - 0.01, y0 + 0.01, y1 - 0.01, z0 + 0.01, z1 - 0.01) if d < 0 else a
        near = [n for n, s in boxes.items() if s and all(a[j] < s[j + 1] and a[j + 1] > s[j] for j in (0, 2, 4))]
        G = [g.ravel() for g in np.meshgrid(*(grid(a[j], a[j + 1]) for j in (0, 2, 4)))] if near else ()
        for n in near:
            if inside(P[n], *G).any():
                say(k, f'the drive board has no room at the {n.replace("_", " ")}, block {i}')
                break


def look(X, L, say):
    """L: the parts of each kind from the lists of ownmotors.py."""
    S, own = X['strip'], X['own']
    if (
        [own['face'], own['floor'], own['seat'], own['over']] != S['numbers']
        or own['rods'] != S['rods'][1]
        or own['long'] != S['long']
    ):
        say('A15', 'electronics/A15/circuit.py looks for room in another pocket than the one of the drawing')
    if X['cut15'] != S['cut'] or X['axis15'] != S['axis']:
        say('A15G', 'the strip breaks at another place than in the drawing of the gripper')
    for k, P in X['ops'].items():
        if k == 'M20':
            continue
        if 'board' not in P:
            say(k, 'its drive board is in no drawing')
            continue
        clash(P, say, k)
        if k == 'M36':
            top = P['sensor_magnet'][0][1][3]
            low = min(o[5] for _, o in P['board'])
            if not 0.3 <= low - top <= 0.6:
                say(k, f'{low - top:.2f} of air between magnet and board, the simulation counts with 0.45')
            continue
        # the two Hall sensors of the shaft stand over the middle of its magnet
        core = 'M20' if k[:3] == 'M20' else 'M15'
        o = P['motor sensor_magnet' if core == 'M20' else 'sensor_magnet'][0][1]
        a, b = o[-2:] if o[0] == 'ring' else o[2:4]
        ends = [v for _, q in P['board'] if q[2] - q[1] > 13.9 for v in q[5:7]]
        far = max(ends) - (S['long'] - S['axis']) if k != 'M20F' else min(ends) + (S['long'] - S['axis'])
        if abs(far - (a + b) / 2) > 0.5:
            say(k, f'the Hall sensors of the shaft stand {abs(far - (a + b) / 2):.1f} beside their magnet')
        side = [v for _, q in P['board'] if q[2] - q[1] > 13.9 and q[6] - q[5] > S['cut'] + 0.5 for v in q[3:5]]
        if abs(min(abs(v) for v in side) - OVER[core]) > 0.05:
            say(
                k,
                f'the board stands {min(abs(v) for v in side):.1f} from the axis, the simulation counts with {OVER[core]}',
            )
        if k in ('A15', 'A15L'):
            if max(q[4] for _, q in P['board']) > 10.5 or max(q[6] for _, q in P['board']) > max(
                q[6] for g, q in P['cover'] if g > 0 and q[0] == 'box'
            ):
                say(k, 'the board stands out of the actuator')
            M = [q for _, q in P.get('nut_magnets', ())]
            nut = next(q for g, q in P['nut'] if g > 0)
            if len(M) != 2 or abs((M[1][5] - M[0][5]) - 4.8) > 0.05 or M[0][5] < nut[5] or M[1][6] > nut[6]:
                say(k, 'the two magnets do not stand 4.8 apart on the nut')
            elif abs(own['face'] - M[0][4] - 2.81) > 0.05:
                say(k, 'the magnets of the nut stand at another height than in the simulation')
            # from one end of the way to the other a sensor stands within 8 of the magnets
            z0 = min(q[5] for _, q in P['board'])
            seen = [z0 + h for h in S['halls']]
            mid, way = (nut[5] + nut[6]) / 2, 30.0 if k == 'A15' else 10.0
            if any(min(abs(mid - w - s) for s in seen) > 8.0 for w in (0, way / 2, way)):
                say(k, 'no Hall sensor sees the magnets of the nut at one end of the way')
    # the places in the machines are drawn as large as the motors are with their boards
    R, P = X['rooms'], X['ops']
    size = lambda k, which: sorted(b - a for a, b in zip(*[iter(span([o for n in which for o in P[k][n]]))] * 2))
    same = lambda a, b: a is not None and all(abs(x - y) <= 0.3 for x, y in zip(a, b))
    text = lambda a: ' x '.join(f'{v:.1f}' for v in a) if a else 'nothing'
    back = [(g, o) for g, o in P['M20G']['board'] if o[4] < 0]  # the front piece of the strip lies on the other side
    P['M20G']['longer piece'] = back
    gear = size(
        'M20G',
        (
            'case',
            'lid',
            'lid_screws',
            'tray',
            'longer piece',
            *(n for n in P['M20G'] if n in ('motor front_cap', 'motor rear_cap', 'motor stator')),
        ),
    )
    del P['M20G']['longer piece']
    if len(R['gears']) < 4:
        say('M20G', f"only {len(R['gears'])} places with a worm gear motor in data/axes.csv")
    for axis in R['gears']:
        got = R['drawn'].get(axis, {}).get('worm_motor')
        if not same(got, gear):
            say('M20G', f'{axis}: Units/feeds.json draws {text(got)}, the gear with its drive board is {text(gear)}')
    for w in R['holders']:
        say('M20G', f'{w}: there is still a holder for the bought gear motor')
    label = R['drawn'].get('N19/F8', {})
    if not same(label.get('board_arm'), size('M20F', ('arm',))) or 'drive_board' not in label:
        say('M20F', 'the label head N19/F8 is drawn without arm and drive board')
    real = span(P['M36']['board'])[5] - span(P['M36']['rear_cap'])[5]
    if abs(real - R['back']) > 0.02:
        say('M36', f"Motors/src/kit.py draws {R['back']:g} of drive board behind the motor, it is {real:.2f}")
    # the plugs: one number for one wire at both ends of the cable
    want = {n: re.sub(r'\s+', ' ', v) for n, v in enumerate(X['plug'].get('ENC', ()), 1)}
    motor = {n: v for n, v in enumerate(X['plug'].get('MOTOR', ()), 1)}
    for r in X['steps']:
        m = re.search(r'ENC: ([^.]*)', r['value'])
        if not m or r['motor'] not in L or 'pins' not in L[r['motor']]:
            continue
        k = r['motor']
        got = {int(n): v.strip() for n, v in re.findall(r'(\d) ([^,]+)', m[1])}
        if len(got) != 6 or any(want.get(n) != v for n, v in got.items()):
            say(k, f'its encoder plug does not have the six wires of the plug ENC of the drive D4: {got}')
        # the motor plug has a step of its own, before the coils are inside
        ph = ' '.join(t for q in X['steps'] if q['motor'] == k for t in re.findall(r'MOTOR: ([^.]*)', q['value']))
        phases = {int(n): v.strip() for n, v in re.findall(r'(\d) ([AB][+-])', ph)}
        if any(motor.get(n) != v for n, v in phases.items()):
            say(k, 'its motor plug has other numbers than the plug MOTOR of the drive D4')
        n = (len(phases) or 3) + len(got) + (2 if k.endswith('B') else 0)
        if int(L[k]['pins']['pieces']) != n:
            say(k, f"{L[k]['pins']['pieces']} pins for {n} wires")
    s = next((r['specification'] for r in X['own_bought'] if r['key'] == 'lead set'), '')
    if '6 wires 0.14' not in s:
        say('own_bought.csv', 'the lead set has no six wires for the encoder')


def plants(plant, put):
    """Faults that somebody could make, each has to be noticed."""

    def shift(k, part, **v):  # 0 to 6: numbers of its first block
        def go(Y):
            Y['ops'][k][part] = [(g, tuple(q + v.get(f'n{i}', 0) if isinstance(q, (int, float)) else q for i, q in enumerate(o))) for g, o in Y['ops'][k][part]]  # fmt: skip

        return go

    def fill(k, part, box):
        return lambda Y: Y['ops'][k].update({part: [*Y['ops'][k][part], (1, ('box', *box))]})

    plant('the pocket is 0.3 less deep', fill('A15', 'body', (-7.4, 7.4, 6.7, 7.0, 9.5, 49)), 'no room at the body')
    plant(
        'the upper rods stand where they stood',
        lambda Y: Y['ops']['A15'].update(body_screws=[(1, ('cyl', 0.78, 45.0, 78.3, x, 6.4)) for x in (-6.4, 6.4)]),
        'no room at the body screws',
    )
    plant(
        'the rear cap is as high as the body',
        fill('A15L', 'rear_cap', (-7.5, 7.5, 8.4, 10.5, 94, 97)),
        'no room at the rear cap',
    )
    plant('the magnets lie 1 beside the nut', shift('A15', 'nut_magnets', n5=1.0, n6=1.0), 'do not stand 4.8 apart')
    plant(
        'one magnet on the nut only',
        lambda Y: Y['ops']['A15L'].update(nut_magnets=Y['ops']['A15L']['nut_magnets'][:1]),
        'do not stand 4.8 apart',
    )
    plant('the frame of the gear is 1 higher', shift('M20G', 'board', n3=-1.0, n4=-1.0), 'from the axis')
    plant(
        'the board of the label motor 2 beside its magnet',
        shift('M20F', 'board', n5=2.0, n6=2.0),
        'beside their magnet',
    )
    plant(
        'the board of the pump lies on its magnet', shift('M36', 'board', n5=-0.4, n6=-0.4), 'between magnet and board'
    )

    def room(axis, part, size):
        return lambda Y: Y['rooms']['drawn'][axis].update({part: size})

    plant(
        'the winch of N17 drawn as wide as the bought one',
        room('N17/Z2', 'worm_motor', [25.0, 32.0, 63.0]),
        'N17/Z2: Units',
    )
    plant(
        'the hoist of H-Polymer without its unit',
        lambda Y: Y['rooms']['drawn'].pop('H-Polymer/Z4'),
        'H-Polymer/Z4: Units',
    )
    plant(
        'a holder for the bought gear motor',
        lambda Y: Y['rooms']['holders'].append('N17 Outer leaf winch'),
        'still a holder',
    )
    plant(
        'the label head without the arm of its board',
        lambda Y: Y['rooms']['drawn']['N19/F8'].pop('board_arm'),
        'without arm',
    )
    plant('the cells draw 7 of board behind the M36', lambda Y: Y['rooms'].update(back=7.0), 'behind the motor')
    plant(
        'another pocket in the program of the board',
        lambda Y: Y['strip'].update(numbers=[8.4, 6.4, 7.0, 6.9]),
        'another pocket',
    )
    plant(
        'A+ and B+ changed over in the plug',
        lambda Y: [r.update(value=r['value'].replace('2 A+, 3 B+', '2 B+, 3 A+')) for r in Y['steps']],
        'six wires of the plug',
    )
    plant(
        'only four wires at the encoder',
        lambda Y: [r.update(value=r['value'].replace(', 6 A-, 7 B-', '')) for r in Y['steps']],
        'six wires of the plug',
    )
    plant('two pins too few', put('M42', 'pins', pieces='8'), 'pins for')


if __name__ == '__main__':  # quick look without the sheets
    bad = []
    X = read() | dict(steps=[], own_bought=[dict(key='lead set', specification='6 wires 0.14')])
    look(X, {}, lambda k, t: bad.append(f'{k}: {t}'))
    print('\n'.join(bad) or 'the boards fit')
