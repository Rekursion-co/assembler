"""Writes ../neighbours.csv: every box of the line that comes near N21, in the coordinates of N21. python neighbours.py

when = always: it stands there in every state. raised: N18 has stopped under N21. lowered: its belts have gone down and the board rests, only then N21 works.
moving: N18 is on its way, every place it passes.
"""

import csv
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
DESIGN = HERE.parents[2]
sys.path.insert(0, str(DESIGN / 'src'))
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
import rails  # noqa: E402

LINE = np.array([176.0, 339.0, 1980.0])
NEAR = np.array([[-150.0, -345.0, -12.0], [760.0, 700.0, 790.0]])
STATE = {8: 'raised', 9: 'lowered'}  # poses of N18 with the cart at N16

place, mount = rails.mounts()
source = json.loads((DESIGN / 'data/source.json').read_text(encoding='utf-8'))


def to_line(name, lo, hi):
    a, t = mount[name], place[name]
    p = [np.array([v * s + o for v, s, o in zip(c, a['sign'], a['offset'])]) for c in (lo, hi)]
    if t['yaw']:
        p = [np.array([-q[1], q[0], q[2]]) for q in p]
    p = [q + np.array(t['offset']) - LINE for q in p]
    return np.minimum(*p), np.maximum(*p)


rows = set()


def put(name, when, lo, hi):
    if (lo < NEAR[1]).all() and (hi > NEAR[0]).all():
        rows.add((name, when, *(round(float(v), 1) + 0.0 for v in (*lo, *hi))))


motors = list(csv.DictReader(open(DESIGN / 'data/motor_space.csv', encoding='utf-8')))
for name in place:
    study = 'N02' if name.startswith('N02') else name
    if study not in source or name not in mount:
        continue
    d = source[study]
    solid = [(p['name'], p['group'], p['centre'], p['size']) for p in d['parts']]
    solid += [('motor of ' + m['item'], m['group'], [float(v) for v in m['centre'].split()], [float(v) for v in m['size'].split('x')]) for m in motors if m['machine'] == study and m['centre'] and m['group']]
    for part, group, centre, size in solid:
        c, s = np.array(centre, float), np.array(size, float) / 2
        poses = d['poses'] or [{}]
        still = all(not p.get(group) or not any(p[group][:3]) for p in poses)
        for i, p in enumerate(poses[:1] if still else poses):
            o = np.array((p.get(group) or [0, 0, 0])[:3], float)
            lo, hi = to_line(name, c - s + o, c + s + o)
            put(f'{name} {part}', 'always' if still else STATE.get(i, 'moving') if name == 'N18' else 'moving', lo, hi)
        if name == 'N18' and group in ('cart', 'down', 'load'):  # the way of the cart, not only its ends
            for i in (7, 10):
                a = np.array((d['poses'][i].get(group) or [0, 0, 0])[:3], float)
                b = a + [-970.0, 0, 0]
                ends = [to_line(name, c - s + o, c + s + o) for o in (a, b)]
                put(f'{name} {part}', 'moving', np.minimum(ends[0][0], ends[1][0]), np.maximum(ends[0][1], ends[1][1]))
for lo, hi in rails.frame():
    put('frame', 'always', lo - LINE, hi - LINE)
for r in csv.DictReader(open(DESIGN / 'Electrical/rails.csv', encoding='utf-8')):
    lo = np.array([float(r[k]) for k in 'xyz']) - LINE
    put('rail of ' + r['rail'], 'always', lo, lo + [float(v) for v in r['box'].split('x')])
with open(HERE.parent / 'neighbours.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow('name when x0 y0 z0 x1 y1 z1'.split())
    w.writerows(sorted(rows))
print(len(rows), 'boxes')


def sole_plate():
    """The eight threads that N21 needs in the sole plate of N18, measured as in its own table of holes, and the nearest hole that is there already."""
    a, q = mount['N18'], place['N18']
    plate = next(p for p in source['N18']['parts'] if p['name'] == 'Sole plate')
    old = [r for r in csv.DictReader(open(DESIGN / 'Machines/N18/holes.csv', encoding='utf-8-sig')) if r['name'] == 'Sole plate' and r['axis'] == 'z']
    joint = next(r for r in csv.DictReader(open(HERE.parent / 'joints.csv', encoding='utf-8')) if r['into'] == 'N18 sole plate')
    out = []
    for i, text in enumerate(joint['places'].split(' | ')):
        x, y, _ = map(float, text.split())
        v = np.array([x, y, 0.0]) + LINE - np.array(q['offset'])
        if q['yaw']:
            v = np.array([v[1], -v[0], v[2]])
        v = (v - np.array(a['offset'])) / np.array(a['sign'])
        gap, near = min((float(np.hypot(float(r['x']) - v[0], float(r['y']) - v[1])) - float(r['dia']) / 2 - 2.5, r['joint']) for r in old)
        edge = min(plate['size'][k] / 2 - abs(float(v[k]) - plate['centre'][k]) for k in (0, 1))
        out.append((i + 1, round(float(v[0]), 2), round(float(v[1]), 2), 'M6', 5.0, 'through', round(edge, 1), round(gap, 1), near))
    with open(HERE.parent / 'n18_holes.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('no x y thread drill deep to_edge_mm metal_to_next_mm next'.split())
        w.writerows(out)
    print(len(out), 'threads in the sole plate, nearest to an edge', min(r[6] for r in out), 'mm, least metal to the next hole', min(r[7] for r in out), 'mm')


sole_plate()
