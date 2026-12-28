"""How fast the arm goes while a tool cuts, and how long a list of moves lasts. Used by plan.py and jobs.py.

Kept apart from plan.py, because times change no move: a new time in inputs/process.csv must not make a proved list worthless.
"""

import csv
import math
import pathlib

HOME = pathlib.Path(__file__).resolve().parents[1]


def table(path):
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


P = {r['name']: r['value'] for r in table('inputs/process.csv')}
AXES = {r['axis']: (float(r['speed']), float(r['accel'])) for r in table('data/axes.csv')}
ON_THE_EDGE = 'along the edge', 'down on the ring', 'down beside the edge'  # it comes down with the cone in the edge


def seconds(way, speed, accel):
    return 2 * math.sqrt(way / accel) if way < speed * speed / accel else way / speed + speed / accel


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


def lasts(rows, metal):
    """Seconds for the whole list, with a rest before each touch and the time to read the probe. The control program joins the rows along one
    edge to a single way without a stop. Every other row takes it at least `row_s`, also a very short one, and it needs `next_s` to begin the next.
    """
    out, rest, before = 0.0, float(P['settle_s']) + float(P['read_s']), ''
    for r, q, v in zip(rows, ways(rows), feeds(rows, metal)):
        goes_on = r['what'] == before == 'along the edge'
        before = r['what']
        if v:
            way = math.hypot(q.get('X', 0), q.get('Y', 0), q.get('Z', 0))
            t = way / v + (0 if goes_on else v / AXES['X'][1])
        else:
            t = max((seconds(d, *AXES[k]) for k, d in q.items()), default=0.0)
        out += t if goes_on or not q else max(t, float(P['row_s'])) + float(P['next_s'])
        out += rest * r['what'].startswith('touches')
    return out
