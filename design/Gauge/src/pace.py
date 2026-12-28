"""How fast the arm goes while a tool cuts, and how long a list of moves lasts. Used by plan.py and jobs.py.

Kept apart from plan.py, because times change no move: a new time in inputs/process.csv must not make a proved list worthless.
The control program decides how long a move takes (design/Control/cells.py and track.py), so its rules are written down here once more.
"""

import csv
import math
import pathlib
import re

HOME = pathlib.Path(__file__).resolve().parents[1]


def table(path):
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: r['value'] for r in table('inputs/process.csv')}
AXES = {r['axis']: (float(r['speed']), float(r['accel'])) for r in table('data/axes.csv')}
ON_THE_EDGE = 'along the edge', 'down on the ring', 'down beside the edge'  # it comes down with the cone in the edge


SHARE = 0.9  # of speed and start in axes.csv that the control program uses
CUT = 400.0  # mm/s2, start and stop of a single move with a tool in the metal
FEEL = 8.0  # mm/s, down beside the ball and towards it
# Seconds that the control program waits after a step, besides next_s: until the arm is calm, the probe is read, or a current shows that something
# is held. Means over 16 lists, every 95th of all, in its simulated cell
WAITS = {
    ('turner', 'pads open'): 2.03,
    ('turner', 'lets go'): 1.75,
    ('load', 'up'): 1.65,
    ('probe', 'back'): 1.09,
    ('probe', 'to the middle'): 0.89,
    ('probe', 'touches the hole'): 0.68,
    ('brush', 'behind the brush'): 0.42,
    ('cutter', 'hole over the cone'): 0.39,
    ('probe', 'clear of walls and pads'): 0.26,
    ('cutter', 'over the cone'): 0.2,
    ('cutter', 'along the edge'): 0.15,
}
CORNER = 0.02  # mm that the tool may be beside its way in a corner. It slows down for that


def soft(way):
    """Seconds of a move that starts and stops softly. way: how far each axis goes."""
    t = [float(P['row_s'])]
    for k, d in way.items():
        v, a = AXES[k]
        t += [1.875 * d / (SHARE * v), math.sqrt(5.7735 * d / (SHARE * a))]
    return max(t)


def even(way, speed, start):
    """Seconds of a move at an even speed. A short one never reaches it."""
    return 2 * math.sqrt(way / start) if way < speed * speed / start else way / speed + speed / start


def joined(points, speed):
    """Seconds of a way with corners that is cut without a stop."""
    P_ = [points[0]] + [q for p, q in zip(points, points[1:]) if math.dist(p, q) > 1e-9]
    L = [math.dist(p, q) for p, q in zip(P_, P_[1:])]
    if not L:
        return 0.0
    start = SHARE * min(AXES['X'][1], AXES['Y'][1])
    D = [[(b - a) / l for a, b in zip(p, q)] for p, q, l in zip(P_, P_[1:], L)]
    turns = [max(abs(a - b) for a, b in zip(p, q)) for p, q in zip(D, D[1:])]
    v = [0.0] + [min(speed, math.sqrt(2 * start * CORNER) / t) if t > 1e-6 else speed for t in turns] + [0.0]
    for i, l in enumerate(L):
        v[i + 1] = min(v[i + 1], math.sqrt(v[i] ** 2 + 2 * start * l))
    for i in range(len(L) - 1, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * start * L[i]))
    t = 0.0
    for a, b, l in zip(v, v[1:], L):
        top = min(speed, math.sqrt((2 * start * l + a * a + b * b) / 2))
        up, down = (top - a) / start, (top - b) / start
        t += up + down + max(l - (top + a) / 2 * up - (top + b) / 2 * down, 0.0) / top
    return t


def ways(rows):
    """How far each row moves each axis."""
    at, out = {}, []
    for r in rows:
        to = {k: float(v) for k, v in (q.split('=') for q in r['to'].split(';') if q)}
        out.append({k: abs(v - at.get(k, v)) for k, v in to.items()})
        at |= to
    return out


def feeds(rows, metal):
    """mm/s for each row on whose way the cone or the brush cuts, '' for the others, where every axis goes as fast as it can."""
    steel = metal == 'steel'
    edge, hole = float(P['feed_steel' if steel else 'feed_alu']), float(P['feed_hole'])
    corner = float(P['brush_s']) * (float(P['brush_steel_x']) if steel else 1)
    far, out = [math.hypot(q.get('X', 0), q.get('Y', 0), q.get('Z', 0)) for q in ways(rows)], []
    for i, r in enumerate(rows):
        v = ''
        if r['what'] in ON_THE_EDGE:
            v = edge
        elif r['what'] == 'into the hole':
            v = hole
        elif r['what'] == 'down along the corner' and far[i] >= 1:
            v = round(far[i] / corner, 2)
        elif r['what'] == 'into the bristles' and far[i + 1] < 1:
            v = round(
                far[i] / corner, 2
            )  # the bristles are as wide as this corner is high, so only the way in can be slow
        out.append(v)
    return out


def steps(rows, metal):
    """[(row, seconds of its way)] as the control program drives the list: rows along one edge that follow each other are one way."""
    out, at, W, F = [], {}, ways(rows), feeds(rows, metal)
    i = 0
    while i < len(rows):
        r, j = rows[i], i + 1
        points = [(at.get('X', 0.0), at.get('Y', 0.0))]
        if r['what'] == 'along the edge':
            while j < len(rows) and rows[j]['what'] == r['what']:
                j += 1
        for q in rows[i:j]:
            at |= {k: float(v) for k, v in (x.split('=') for x in q['to'].split(';') if x)}
            points.append((at.get('X', 0.0), at.get('Y', 0.0)))
        if not W[i] and j == i + 1:
            t = 0.0  # nothing moves, the list only says who holds the part
        elif r['what'] == 'along the edge':
            t = joined(points, F[i])
        else:
            t, far = soft(W[i]), math.hypot(*(W[i].get(k, 0.0) for k in 'XYZ'))
            slow = FEEL if r['station'] == 'probe' and re.match('down|touches', r['what']) else F[i]
            if slow:
                t = max(t, even(far, slow, CUT))
        out.append((r, t))
        i = j
    return out


def home(rows):
    """Seconds from home to the first place of the list, and after the list over that place back home. The control program does it for each part."""
    first, at = {}, {}
    for r in rows:
        at |= {k: float(v) for k, v in (q.split('=') for q in r['to'].split(';') if q)}
        first = first or dict(at)
    x, y = first['X'], first['Y']
    out = {'X': abs(x), 'Y': abs(y)}
    back = [{'X': abs(at['X'] - x), 'Y': abs(at['Y'] - y)}, {'Grip': at['Grip']}, out]
    return sum(soft(q) + float(P['next_s']) for q in (out, *back))


def lasts(rows, metal):
    """Seconds for the whole list, with all that the program waits for. Pictures, air and the person at the hatch come on top."""
    wait = lambda r: float(P['next_s']) + WAITS.get((r['station'], r['what']), 0.0)  # noqa: E731
    return home(rows) + sum(t + wait(r) for r, t in steps(rows, metal) if t)
