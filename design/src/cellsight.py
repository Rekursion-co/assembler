"""Does the receiver of the touch probe see the probe wherever it works? The probe sends infrared light, and light does not go round a beam.

python design/src/cellsight.py [Mill] [LongMill] [--check]  every touch of the probe in all loads of the plan, and in the long mill all places of the axes too
python design/src/cellsight.py LongMill --find             places on the walls that would see it from everywhere
python design/src/cellsight.py [Mill] [LongMill] --test     planted faults

The light comes out of a ring round the body of the probe. The receiver counts as seeing it if enough of the eight points of that ring that face it have a free way to its window.
Where the ring is, how many points are enough and how far to the side the window sees are assumptions, rows sight_ of Mill/inputs/process.csv: the maker names none of them.
"""

import csv
import itertools
import pathlib
import sys

import numpy as np

sys.dont_write_bytecode = True
DESIGN = pathlib.Path(__file__).resolve().parents[1]
TIP = 115.0  # mm from the nose to the lower end of the ball
# at how many places along each axis to look
CELLS = {'Mill': dict(X=6, Y=5, Z=3), 'LongMill': dict(X=6, Y=14, Z=3)}
CLEAR = ('Probe',)  # the receiver itself


def rows(path):
    with open(DESIGN / path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: float(r['value']) for r in rows('Mill/inputs/process.csv') if r['name'].startswith('sight_')}
RING = dict(below=P['sight_below_mm'], r=P['sight_r_mm'])  # mm under the nose of the spindle, and radius
NEED, WIDE = P['sight_points'], P['sight_degrees']


class Room:
    """Every part of a cell as boxes and rods, with the axis that moves it."""

    def __init__(s, cell):
        s.cell = cell
        part = {r['no']: r for r in rows(f'{cell}/data/parts.csv')}
        s.axes = {r['axis']: r for r in rows(f'{cell}/data/axes.csv')}
        on = {r['group']: (n, r['on']) for n, r in s.axes.items()}
        s.solid, s.cuts, names = [], {}, {}
        for r in rows(f'{cell}/data/shapes.csv'):
            v = [float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r', 'inner')]
            p = part[r['no']]
            names.setdefault(p['name'], []).append((r['what'], r['shape'], v))
            if r['what'] == 'cut':
                s.cuts.setdefault(r['no'], []).append((r['shape'], v))
            else:
                s.solid.append((r['no'], p['name'], s.chain(p['group'], on), r['shape'], v))
        s.names = names
        s.solid = [q for q in s.solid if q[1] not in CLEAR and not q[1].startswith('Probe ')]
        s.lo, s.hi = (np.array([span(q[3], q[4])[k] for q in s.solid]) for k in (0, 1))
        s.moves = {c: [i for i, q in enumerate(s.solid) if q[2] == c] for c in {q[2] for q in s.solid}}
        s.nose = s.bounds('Spindle nut')
        s.nose = np.array([(s.nose[0][0] + s.nose[1][0]) / 2, (s.nose[0][1] + s.nose[1][1]) / 2, s.nose[0][2]])
        s.carry = s.chain('Z', on)
        s.table = s.chain('Table', on)
        s.window = None
        if 'Probe' in names:
            lo, hi = s.bounds('Probe')
            s.window = lo, hi

    @staticmethod
    def chain(group, on):
        out = []
        while group in on:
            axis, group = on[group]
            out.append(axis)
        return tuple(out)

    def bounds(s, name):
        B = [span(k, v) for what, k, v in s.names[name] if what == 'add']
        return np.min([b[0] for b in B], 0), np.max([b[1] for b in B], 0)

    def shift(s, chain, at):
        """How far the axes have moved what hangs on them. Turning axes stay as drawn."""
        out = np.zeros(3)
        for a in chain:
            r = s.axes[a]
            if r['kind'] == 'slide':
                out += np.array([float(q) for q in r['way'].split()]) * at.get(a, 0.0)
        return out


def span(shape, v):
    """Lower and upper corner of a box or of the box round a rod."""
    a, b = np.array(v[:3]), np.array(v[3:6])
    r = np.where(np.abs(a - b) > 1e-6, 0.0, v[6]) if shape != 'box' else 0.0
    return np.minimum(a, b) - r, np.maximum(a, b) + r


def pierced(lo, hi, A, B):
    """For each ray from A to B the part of it inside a box: (from, to) between 0 and 1, from > to if it goes past."""
    d = B - A
    with np.errstate(divide='ignore', invalid='ignore'):
        t = np.stack([(lo - A) / d, (hi - A) / d])
    near, far = np.nanmin(t, 0), np.nanmax(t, 0)
    flat = np.abs(d) < 1e-9
    past = flat & ((A <= lo) | (A >= hi))
    near, far = np.where(flat, -1.0, near), np.where(flat, 2.0, far)
    return np.where(past.any(-1), 2.0, np.maximum(near.max(-1), 0.0)), np.where(past.any(-1), 0.0, np.minimum(far.min(-1), 1.0))  # fmt: skip


def inside(shape, v, P):
    """Which of these points lie in a box, a rod or a tube."""
    if shape == 'box':
        lo, hi = span(shape, v)
        return ((P > lo) & (P < hi)).all(-1)
    k = int(np.argmax(np.abs(np.array(v[3:6]) - np.array(v[:3]))))
    a, b = sorted((v[k], v[k + 3]))
    d = np.hypot(*(P[..., j] - v[j] for j in range(3) if j != k))
    return (P[..., k] > a) & (P[..., k] < b) & (d < v[6]) & (d > v[7])


def blocked(room, at, A, B, more=()):
    """For each ray the first thing that stands in its way, or nothing."""
    out = np.full(len(A), '', object)
    D = np.zeros_like(room.lo)
    for c, of in room.moves.items():
        D[of] = room.shift(c, at)
    lo, hi = np.minimum(A.min(0), B.min(0)), np.maximum(A.max(0), B.max(0))
    near = np.flatnonzero(
        ((room.lo + D < hi) & (room.hi + D > lo)).all(1)
    )  # what lies beside all rays needs no closer look
    a, b = pierced((room.lo + D)[near], (room.hi + D)[near], A[:, None], B[:, None])
    for i, j in np.argwhere(b - a > 1e-6):
        if out[i]:
            continue
        k = near[j]
        no, name, _, shape, v = room.solid[k]
        cuts = room.cuts.get(no, ())
        if shape == 'box' and not cuts:
            out[i] = name
            continue
        n = int(
            np.linalg.norm(B[i] - A[i]) * (b[i, j] - a[i, j]) / 0.5
        )  # along the ray within this box, half a millimetre apart
        P = A[i] + (B[i] - A[i]) * np.linspace(a[i, j], b[i, j], min(max(n, 3), 4000))[:, None] - D[k]
        full = inside(shape, v, P)
        for c, w in cuts:
            if full.any():
                full &= ~inside(c, w, P)
        if full.any():
            out[i] = name
    if len(more) and '' in out:
        a, b = pierced(np.array([q[1] for q in more]), np.array([q[2] for q in more]), A[:, None], B[:, None])
        for i, j in np.argwhere(b - a > 1e-6):
            out[i] = out[i] or more[j][0]
    return out


def seen(room, at, window, more=()):
    """(points of the ring that the window sees, the first thing in the way, angle to its axis). window: (middle, direction in which it looks)."""
    on = room.shift(room.table, at)
    more = [(n, np.array(a) + on, np.array(b) + on) for n, a, b in more]
    eye, look = window
    c = room.nose + room.shift(room.carry, at) - np.array([0, 0, RING['below']])
    turn = np.arctan2(eye[1] - c[1], eye[0] - c[0]) + np.radians(np.arange(-78.75, 80, 22.5))
    A = c + RING['r'] * np.stack([np.cos(turn), np.sin(turn), np.zeros(8)], -1)
    way = blocked(room, at, A, np.broadcast_to(eye, A.shape), more)
    to = (c - eye) / np.linalg.norm(c - eye)
    angle = float(np.degrees(np.arccos(np.clip(to @ look, -1, 1))))
    names = [n for n in way if n]
    return int((way == '').sum()), max(set(names), key=names.count) if names else '', angle, float(np.linalg.norm(c - eye))  # fmt: skip


def eye(room):
    """Middle and direction of the window: the wide side of the receiver that looks away from the wall it is glued to."""
    lo, hi = room.window
    k = int(np.argmin(hi - lo))
    mid = (lo + hi) / 2
    L = [span(q[3], q[4]) for q in room.solid if not q[2]]
    inner = (np.min([b[0] for b in L], 0) + np.max([b[1] for b in L], 0)) / 2
    d = 1.0 if inner[k] > mid[k] else -1.0
    look = np.zeros(3)
    look[k] = d
    mid[k] = hi[k] if d > 0 else lo[k]
    return mid + look * 0.5, look


def grid(room):
    """Places of the axes that the probe can stand at. In the long mill it has no work in front of the bed, there stand the setter and the rack."""
    A = {}
    for a, n in CELLS[room.cell].items():
        low, high = float(room.axes[a]['low']), float(room.axes[a]['high'])
        if room.cell == 'LongMill' and a == 'Y':
            low += 220.0
        A[a] = np.linspace(low, high, n)
    return [dict(zip(A, v)) for v in itertools.product(*A.values())]


def loads(room, some=None):
    """The mill with the blanks of its plan: (load or pallet, places of the axes at every touch of the probe, all blanks as boxes on their table). some: only these."""
    import cellpallets

    play = cellpallets.Look(room.cell)
    m = play.m
    for load in m.loads():
        if some and load['name'] not in some:
            continue
        _, blanks = m.stand(load, play.rooms)
        bodies = [(f'{n} {program}', b[:3], b[3:]) for n, program, box, *_ in blanks for b in [m.box(*box)]]
        places = []
        for _, program, box, to, up in blanks:
            for low, _, (x, y) in play.touches(program, to, box[5] - box[2]):
                places.append(m.axes(x, y, m.up + up + m.board + low + TIP))
        yield load['name'], places, bodies


def look(room, window, places, more=(), name=''):
    """(what is wrong, fewest points of the ring, widest angle, longest way) over all these places."""
    bad, least, wide, far = [], 8, 0.0, 0.0
    for at in places:
        n, what, angle, mm = seen(room, at, window, more)
        least, wide, far = min(least, n), max(wide, angle), max(far, mm)
        if n < NEED or angle > WIDE:
            where = ', '.join(f'{a} {v:.0f}' for a, v in at.items())
            bad.append(f'{room.cell}{name}: at {where} the receiver sees {n} of 8 points' + (f', {what} stands in the way' if what else '') + (f', {angle:.0f} degrees beside its middle' if angle > WIDE else ''))  # fmt: skip
    return bad, least, wide, far


def check(cell, window=None, short=False):
    room = Room(cell)
    if window is None:
        if room.window is None:
            return [f'{cell}: no receiver is drawn'], ''
        window = eye(room)
    Q = (
        grid(room) if cell == 'LongMill' else []
    )  # the mill cell has walls round its table, higher than the lowest place of its probe. There only the real places count
    got = [look(room, window, Q)]
    count = len(Q)
    for name, places, bodies in () if short else loads(room):
        got.append(look(room, window, places, bodies, f', {name}'))
        count += len(places)
    bad = [b for g in got for b in g[0]]
    return bad, f'{cell}: {count} places of the probe, {len(bad)} that the receiver does not see. It sees {min(g[1] for g in got)} of 8 points or more, up to {max(g[2] for g in got):.0f} degrees beside its middle and {max(g[3] for g in got) / 1000:.1f} m away'  # fmt: skip


def find(cell):
    """Places 14 mm before the walls and below the roof from which the whole room is seen."""
    room = Room(cell)
    L = [(q[1], *span(q[3], q[4])) for q in room.solid if not q[2] and q[1].startswith('Housing') and q[3] == 'box']
    lo, hi = np.min([b[1] for b in L], 0), np.max([b[2] for b in L], 0)
    Q = grid(room)[::5]
    for k, d in itertools.product(range(3), (1, -1)):
        if (k, d) == (2, 1):
            continue
        a, b = (j for j in range(3) if j != k)
        good = []
        for u, v in itertools.product(np.linspace(lo[a] + 100, hi[a] - 100, 7), np.linspace(lo[b] + 100, hi[b] - 100, 7)):  # fmt: skip
            e, way = np.zeros(3), np.zeros(3)
            e[a], e[b], e[k], way[k] = u, v, (lo[k] + 60 if d > 0 else hi[k] - 60), d
            n = len(look(room, (e, way), Q)[0])
            good.append((n, *(round(float(q)) for q in e)))
        print(f"{cell}, looking {'-' if d < 0 else '+'}{'xyz'[k]}: places not seen, x, y, z:", *sorted(good)[:4])


def test(cells):
    """Each of these receivers would be blind somewhere."""
    return any([{'Mill': test_mill, 'LongMill': test_long}[c]() for c in cells])


def test_mill():
    """On pallets with high blanks, as the plan of 2026-12-30 has them: which ones hide a touch from the right wall changes with a new plan, so all of them are asked if these show nothing."""
    room, cases = Room('Mill'), []
    e, way = eye(room)
    for name, window, word in (
        ('the receiver on the right wall, at the end of the line of the spindle', (np.array([5957.5, 2392.0, 415.0]), np.array([-1.0, 0, 0])), 'stands in the way'),
        ('the receiver 230 mm lower on its wall, behind the blanks', (e - (0, 0, 230.0), way), 'stands in the way'),
        ('the receiver 330 mm further left', (e - (330.0, 0, 0), way), 'beside its middle'),
    ):  # fmt: skip
        bad = []
        for some in (('pallet 80', 'pallet 146', 'pallet 153'), None):
            for load, places, bodies in () if any(word in b for b in bad) else loads(room, some):
                bad += look(room, window, places, bodies, f', {load}')[0]
                if any(word in b for b in bad):
                    break
        cases.append((name, bad, word))
    return told(cases)


def told(cases):
    """Says which of the planted faults (name, what was found, the words that have to be in it) were noticed."""
    seen_ = 0
    for name, bad, word in cases:
        got = [b for b in bad if word in b]
        seen_ += bool(got)
        print('noticed' if got else 'NOT NOTICED', name, '|', got[0] if got else '')
    print(f'planted faults noticed: {seen_} of {len(cases)}')
    return seen_ < len(cases)


def test_long():
    cases = []
    room = Room('LongMill')
    if room.window is None:
        print('LongMill: no receiver is drawn yet, so nothing can be planted')
        return False
    e, way = eye(room)
    for name, window, word in (
        ('the receiver behind the bridge', (np.array([e[0], 3425.0, e[2]]), -way), 'stands in the way'),
        ('the receiver lower than the rack of the angle heads', (np.array([e[0], e[1], 850.0]), way), 'stands in the way'),
        ('the receiver on the side of the disc', (np.array([-690.0, 1712.0, 950.0]), np.array([1.0, 0, 0])), 'stands in the way'),
        ('the receiver in the corner', (np.array([590.0, e[1], 1390.0]), way), 'beside its middle'),
        ('a receiver that looks at the wall', (e, -way), 'beside its middle'),
    ):  # fmt: skip
        cases.append((name, check('LongMill', window, True)[0], word))
    name, places, bodies = next(loads(room))
    x0, y0, z0 = np.min([b[1] for b in bodies], 0)
    x1 = max(b[2][0] for b in bodies)
    high = [('a blank as high as the nose', (x0, y0 - 60, z0), (x1, y0 - 20, z0 + 400))]
    cases.append(
        ('a high blank in front of a low one', look(room, (e, way), places, bodies + high)[0], 'a blank as high')
    )
    bad, words = check('LongMill', None, True)
    print(words, *bad[:3], sep='\n')
    return told(cases) or bool(bad)


def main():
    cells = [a for a in sys.argv[1:] if a in CELLS] or [*CELLS]
    if '--test' in sys.argv:
        return test(cells)
    if '--find' in sys.argv:
        return [find(c) for c in cells] and 0
    wrong = 0
    for c in cells:
        bad, words = check(c)
        wrong += len(bad)
        print(*bad[:10], words, sep='\n')
    return wrong > 0


if __name__ == '__main__':
    sys.exit(main())
