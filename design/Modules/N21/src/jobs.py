"""Job lists of N21 for every board that has a table electronics/<board>/big.csv (variants: big_N.csv makes the job R1_N) or tests.csv (tests_N.csv makes R1_N test), and the longer way of N18 that carries the board to N21.
python jobs.py writes ../plan.json. Control/modules.py puts it beside the plan of the line when site.json names the module N21.

big.csv: ref, part, x_mm, y_mm, turn_deg, long_mm, wide_mm, high_mm, gram, nozzle, load, feeder, pitch_mm. Places from the middle of the board, seen from the side with the parts.
long_mm, wide_mm: sides of the part along x and y at a turn of 0, as it lies in its tape or pocket. pitch_mm: from part to part in the tape or channel.
feeder: L1 to L6 is a lane, P1 to P4 a channel of the pocket plate. load: which filling of lanes and pockets.

All axes stand at 0 in the parking place. N21/X1 and N21/Y2 are the place of the nozzle, N21/Z3 its height, N21/R4 its turn.
"""

import csv
import json
import math
import pathlib

HERE = pathlib.Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
X, Y, Z, R = 'N21/X1', 'N21/Y2', 'N21/Z3', 'N21/R4'
BOARD = 145.0  # upper side of the lowered board, as in build.py
PRESS = 0.2  # mm that a part is pressed into the paste. The holder of the nozzle has a spring
DOWN = (0.0, -32.0)  # camera that looks down, seen from the nozzle
MARKS = ((-70, -50), (70, -50), (70, 50))  # of every board, electronics/rules.csv
GLASS = (300.0, 128.0)
PITCH = {12: 4.0, 16: 8.0, 24: 12.0, 32: 16.0, 44: 24.0}  # smallest way from pocket to pocket that fits a part of that tape
OUT = dict(pin=('2', 1), film=('2', 2), light_down=('2', 3), light_up=('2', 4), pump=('2', 5), vacuum=('2', 6), logic=('2', 7), motor=('2', 8))
LEVEL = ['4', 8]  # vacuum, from the sensor on the rail board itself. Inputs 1 to 7 belong to the test of the boards
# as in Control/aims.py. The three marks give the place and the turn of the board, the look from below gives those of each part
AIM = {
    'board mark': dict(most=0.3, axes=[X, Y], turn=R, sense=1, how='fit', reach=1.5, rest=0.06, jog=0.9, arm=[-DOWN[0], -DOWN[1]]),
    'part turn': dict(most=8.0, axes=[X, Y], turn=R, sense=1, how='part', reach=1.0, rest=0.06, jog=0.5),
}
# as in Control/vision.csv. A picture of 2592 points: 10 um a point at the board, 13 um at the part
CAMERAS = [
    dict(machine='N21', camera='camera down', check='board mark', tool='mark', sees_mm=25.9, nominal=1.0, tol=0.04, what='copper mark in the corner of the board', basis='electronics/rules.csv'),
    dict(machine='N21', camera='camera down', check='glass mark', tool='mark', sees_mm=25.9, nominal=1.0, tol=0.03, what='round mark on the glass disc: has the camera moved since it was taught?', basis='set here'),
    dict(machine='N21', camera='camera up', check='part turn', tool='part', sees_mm=33.7, nominal=12.0, tol=0.4, what='part on the nozzle: middle, turn and length before it is placed', basis='big.csv of the board'),
]


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


PLACES = {r['place']: tuple(float(r[k]) for k in 'xyz') for r in read(HERE / 'places.csv')}
LANES = {r['lane']: r for r in read(HERE / 'lanes.csv')}
PARK = PLACES['park']


def on_board(x, y):
    """The long side of the board lies along y of the module, its test field to the south."""
    return -y, x


class List:
    """Builds one job. go() adds a move and gives it the time that the slowest axis needs."""

    FAST = {X: (250.0, 3000.0), Y: (250.0, 2000.0), Z: (100.0, 2000.0), R: (720.0, 20000.0)}  # mm/s, mm/s2 and degrees

    def __init__(s, name):
        s.name = name
        s.at = {X: 0.0, Y: 0.0, Z: 0.0, R: 0.0}
        s.moves, s.names, s.acts, s.looks = [], [], {}, {}

    def go(s, name, **to):
        goal = {}
        for k, a, zero in (('x', X, PARK[0]), ('y', Y, PARK[1]), ('z', Z, PARK[2]), ('turn', R, 0.0)):
            if k in to:
                goal[a] = round(to[k] - zero, 3) + 0.0
        # a smooth move has 1.875 times its mean speed in the middle and pulls 5.78 times s/t2 at most
        t = max(max(1.875 * d / s.FAST[a][0], math.sqrt(5.78 * d / s.FAST[a][1])) for a, d in ((a, abs(z - s.at[a])) for a, z in goal.items()))
        s.moves.append(dict(to=goal, seconds=round(max(t, 0.1), 3)))
        s.names.append(name)
        s.at.update(goal)

    def act(s, *what):
        """Switched before the next move."""
        s.acts.setdefault(str(len(s.moves)), []).extend(what)

    def look(s, camera, check, nr, **more):
        s.looks.setdefault(str(len(s.moves)), []).append(dict(by='camera' if camera else 'meter', camera=camera, check=check, nr=nr, **more))

    def up(s, name='Lift'):
        s.go(name, z=PARK[2])

    def seconds(s):
        """Moves, and 0.8 s for every time that something is switched, and 1.5 s for a picture."""
        return sum(m['seconds'] for m in s.moves) + 0.8 * len(s.acts) + 1.5 * sum(map(len, s.looks.values()))


def on(what, **more):
    return dict(out=list(OUT[what]), do='on', **more)


def off(what):
    return dict(out=list(OUT[what]), do='off')


def nozzle(L, want, have):
    """Puts the old nozzle back and takes the new one. The rack holds the nozzle by its groove, the head slides in from the south."""
    slots = {'505': 'nozzle 1', '506': 'nozzle 2', '508': 'nozzle 3'}
    if have == want:
        return want
    if have:
        a, b = PLACES[slots[have] + ' before'], PLACES[slots[have]]
        L.go('Bring nozzle back', x=a[0], y=a[1], turn=0.0)
        L.go('Bring nozzle back', z=a[2])
        L.go('Into the rack', y=b[1])
        L.up('Pull off')
    if want:
        a, b = PLACES[slots[want] + ' before'], PLACES[slots[want]]
        L.go('Take nozzle', x=b[0], y=b[1], turn=0.0)
        L.go('Press on', z=b[2])
        L.go('Out of the rack', y=a[1])
        L.up('Lift nozzle')
    return want


def marks(L, use):
    """The glass mark tells whether the camera has moved since it was taught, the three marks where the board lies."""
    L.go('Read glass mark', x=GLASS[0] - DOWN[0], y=GLASS[1] - DOWN[1])
    L.look('camera down', 'glass mark', 1)
    for i, p in enumerate(MARKS):
        x, y = on_board(*p)
        L.go('Read board mark', x=x - DOWN[0], y=y - DOWN[1])
        L.look('camera down', 'board mark', i + 1, aim=AIM['board mark'], use=use, first=1, last=3)


def place(board, load, parts):
    """One filling: every part from its tape or its pocket, past the camera, onto the board."""
    L = List(f'{board} {load}')
    use = []  # moves for which the place of the board counts. Filled below, the looks hold the same list
    L.act(on('light_down'), on('light_up'), on('pump'))
    marks(L, use)
    have, taken = '', {}
    for n, p in enumerate(sorted(parts, key=lambda p: p['nozzle'])):
        have = nozzle(L, p['nozzle'], have)
        f, high = p['feeder'], float(p['high_mm'])
        if f[0] == 'L':
            lane = LANES[f[1:]]
            a, b, c = (PLACES[f'{w}'] for w in (f'pull {f[1:]} from', f'pull {f[1:]} to', f'pick {f[1:]}'))
            step = float(p.get('pitch_mm') or PITCH[int(lane['tape_mm'])])
            L.go('Over the round holes', x=a[0], y=b[1] - step, turn=0.0)
            L.go('Pin over the tape', z=a[2])
            L.act(on('pin'), on('film'))
            L.go('Pull the tape', y=b[1])
            L.act(off('pin'), off('film'))
            L.up()
            pick = (c[0], c[1], c[2])
        else:
            c = PLACES[f'pocket {f[1:]}']
            k = taken[f] = taken.get(f, -1) + 1
            pick = (c[0], c[1] - k * float(p.get('pitch_mm') or 1.0), c[2] + 0.0)
        L.go('Over the part', x=pick[0], y=pick[1], turn=0.0)
        L.go('Touch the part', z=pick[2])
        L.act(on('vacuum', level=LEVEL))
        L.up('Lift the part')
        up = PLACES['camera up']
        L.go('Over the camera', x=up[0], y=up[1])
        L.go('Show the part', z=up[2] + high)
        x, y = on_board(float(p['x_mm']), float(p['y_mm']))
        after = len(L.moves)
        a, b = float(p['long_mm']), float(p['wide_mm'])
        aim = dict(AIM['part turn'], long=0.0 if a >= b else 90.0, square=abs(a - b) < 0.6)
        L.look('camera up', 'part turn', n + 1, aim=aim, size=dict(nominal=max(a, b), tol=0.4), use=[after + 1, after + 2, after + 3], first=1, last=len(parts))
        L.up()
        L.go('Over the board', x=x, y=y, turn=(float(p['turn_deg']) + 90.0 + 180.0) % 360.0 - 180.0)
        L.go('Set down', z=BOARD + high - PRESS)
        L.act(off('vacuum'))
        L.up()
        use += [after + 1, after + 2, after + 3]
    nozzle(L, '', have)
    L.act(off('light_down'), off('light_up'), off('pump'))
    L.go('Home', x=PARK[0], y=PARK[1], turn=0.0)
    return L


def test(board):
    """Reads the marks again, presses the probes on, loads the program, tests and lets go."""
    L = List(f'{board} test')
    use = []
    L.act(on('light_down'))
    marks(L, use)
    p = PLACES['probe']
    use += [len(L.moves) + i for i in range(3)]  # down, and up again without any move sideways
    L.go('Over the test field', x=p[0], y=p[1])
    L.go('Press the probes on', z=p[2])
    L.look('', 'board test', 1, board=board)
    L.act(off('logic'), off('motor'), off('light_down'))
    L.up('Let go')
    L.go('Home', x=PARK[0], y=PARK[1])
    return L


def machine(lists):
    lo = {a: min(m['to'].get(a, 0.0) for L in lists for m in L.moves) for a in (X, Y, Z, R)}
    hi = {a: max(m['to'].get(a, 0.0) for L in lists for m in L.moves) for a in (X, Y, Z, R)}
    axis = lambda a, i, per, unit, edge: dict(drives=[f'D3-01.{i}'], kind='servo', per_mm=per, limits=[round(lo[a] - 0.02, 3), round(hi[a] + 0.02, 3)], **({'edge': edge} if edge else {}), unit=unit)  # noqa: E731
    axes = {X: axis(X, 1, 400.0, 'mm', 1.5), Y: axis(Y, 2, 400.0, 'mm', 1.5), Z: axis(Z, 3, 800.0, 'mm', -1.5), R: axis(R, 4, 11.111, 'degree', None)}
    axes[R]['turns'] = 'free'  # a hollow shaft without a stop: any turn is home, the camera reads the turn of every part
    c = dict(axes=axes, moves={}, acts={}, looks={}, names={}, products=[L.name for L in lists], brakes=[], watches=[])
    for L in lists:
        c['moves'][L.name], c['moves'][L.name + ' (way back)'] = L.moves, []
        c['acts'][L.name], c['looks'][L.name], c['names'][L.name] = L.acts, L.looks, L.names
    c['outputs'] = [dict(slot=s, terminal='RL8', channel=str(k), use=n) for n, (s, k) in OUT.items()]
    c['inputs'] = []
    return c


def carrier():
    """N18 with two more visits: after N08 to N21, after the oven to N21 again. Numbers of the moves: its good run."""
    P = json.loads((ROOT / 'design/Control/plant.json').read_text(encoding='utf-8'))['machines']['N18']
    M = P['moves']['nominal']
    far = lambda a, b: math.isclose(M[a]['to'].get(b, 1e9), {'N18/X1': -970.0, 'N18/Z4': -24.0}[b])  # noqa: E731
    assert far(7, 'N18/X1') and far(8, 'N18/Z4') and far(25, 'N18/Z4') and M[24]['to'] == {'N18/Z3': 0.0} and M[26]['to'] == {'N18/Z4': 0.0}
    visit = [M[7], M[8], M[9], M[10]]
    out = M[:25] + visit + M[25:27] + visit + M[27:]
    # where N18 stands still and for whom, in finished moves
    return out, dict(print=9, small=18, big=27, oven=30, test=33)


def boards():
    out = {}
    for f in sorted((ROOT / 'electronics').glob('*/big*.csv')):
        out[f.parent.name + f.stem[3:]] = read(f)
    return out


def tests():
    """Panels with the same parts may get different programs, so they have more test plans than tables of parts."""
    return {f.parent.name + f.stem[5:]: read(f) for f in sorted((ROOT / 'electronics').glob('*/tests*.csv'))}


def main():
    lists = []
    for b, parts in boards().items():
        lists += [place(b, k, [p for p in parts if p['load'] == k]) for k in sorted({p['load'] for p in parts})]
    lists = sorted([*lists, *(test(b) for b in tests())], key=lambda L: L.name)
    if not lists:
        print('no board has a table big.csv yet')
        return 1
    way, stops = carrier()
    plan = dict(
        aim={f'N21|{k}': v for k, v in AIM.items()},
        cameras=CAMERAS,
        machines=dict(N21=machine(lists)),
        more=dict(N18=dict(moves={'finish': way, 'finish (way back)': []}, products=['finish'], stops=stops)),
        address=[dict(line='5', address=str(26 + i), rail='N21', machine='N21', slot=s, module=m, uses='8') for i, (s, m) in enumerate((('2', 'RL8'), ('4', 'AI8')))],
        drives=[dict(drive=f'D3-01.{i + 1}', machine='N21', axis=a, motor=m, brake=b) for i, (a, m, b) in enumerate(((X, 'CS-42', 'no'), (Y, 'CS-42', 'no'), (Z, 'CS-42', 'yes'), (R, 'CS-20H', 'no')))],
    )
    (HERE / 'plan.json').write_text(json.dumps(plan, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    for L in lists:
        print(f'{L.name}: {len(L.moves)} moves, {L.seconds() / 60:.1f} min')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
