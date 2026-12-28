"""Spring and stop of the cutter slide: force of the ring over its way, and whether the parts have the room for it.

    python design/Gauge/src/cutterspring.py            writes data/cutter_spring.csv and says what does not fit
    python design/Gauge/src/cutterspring.py --check    the same, and says whether the saved file was old
    python design/Gauge/src/cutterspring.py --test     plants faults, and each has to be noticed

The slide is drawn where the ring touches a part. Heights in the table count from there, up is plus. It reads the shapes of the cell, so a part
that is drawn in another place changes the sums. Not counted: friction of the block, which its maker does not name for our load, and the
pull of the motor cable. Both add to the force or take from it, so the ring has to be weighed on the finished cell. Two shims lie under the
spring: a person takes them out if the ring presses too hard.
"""

import copy
import csv
import math
import pathlib
import sys

HOME = pathlib.Path(__file__).resolve().parents[1]
SLIDE = [
    'Cutter block',
    'Cutter holder',
    'Cutter motor',
    'Cutter collet',
    'Cutter',
    'Ring holder',
    'Ring',
    'Stop cover',
]
NEW = [
    'Stop foot',
    'Stop nut',
    'Spring shim',
    'Spring shim 2',
    'Spring seat',
    'Lift spring',
    'Stop screw',
    'Stop cover',
]
ROOF = ['Cutter stand', 'Cutter holder', 'Cutter block']  # the new parts lie under these or inside them
SCREWS = [(8, 4), (10, 2)]  # M3, length and pieces, that move with the slide
STEEL = 7.85e-6  # kg/mm3


def rows(path):
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def load():
    """(process values, weight of each part, shapes of each part)."""
    shapes = {}
    for r in rows('data/shapes.csv'):
        q = {k: float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r', 'inner')}
        shapes.setdefault(r['name'], []).append({'what': r['what'], 'shape': r['shape'], **q})
    kg = {r['name']: float(r['kg']) for r in rows('data/parts.csv')}
    return {r['name']: float(r['value']) for r in rows('inputs/process.csv')}, kg, shapes


def inside(body, x, y):
    """Highest place of the metal of a body at x, y, without its holes. None beside it."""
    tops = []
    for s in body:
        if s['what'] == 'add':
            box = s['shape'] == 'box'
            hit = (
                s['x0'] - 1e-6 <= x <= s['x1'] + 1e-6 and s['y0'] - 1e-6 <= y <= s['y1'] + 1e-6
                if box
                else math.hypot(x - s['x0'], y - s['y0']) <= s['r'] + 1e-6
            )
            if hit:
                tops.append(s['z1'])
    return max(tops, default=None)


def outline(s):
    """Points on the rim and inside of one shape, seen from above, 0.4 mm apart or closer."""
    if s['shape'] == 'box':
        n, m = (math.ceil((s[b] - s[a]) / 0.4) for a, b in (('x0', 'x1'), ('y0', 'y1')))
        at = lambda a, b, i, n: s[a] + (s[b] - s[a]) * i / n  # noqa: E731
        return [(at('x0', 'x1', i, n), at('y0', 'y1', j, m)) for i in range(n + 1) for j in range(m + 1)]
    ring = [(s['r'] * k / 8, math.radians(a)) for k in range(9) for a in range(0, 360, 6)]
    return [(s['x0'] + r * math.cos(a), s['y0'] + r * math.sin(a)) for r, a in ring]


def look(p, kg, shapes):
    """(table, what is wrong)."""
    part = lambda n, what='add': [s for s in shapes[n] if s['what'] == what]  # noqa: E731
    at = lambda n: (part(n)[0]['x0'], part(n)[0]['y0'])  # noqa: E731
    low = lambda n: min(s['z0'] for s in part(n))  # noqa: E731
    top = lambda n: max(s['z1'] for s in part(n))  # noqa: E731
    bad = []

    def ask(ok, text):
        if not ok:
            bad.append(text)

    spring, screw = part('Lift spring')[0], part('Stop screw')
    head, stem = sorted(screw, key=lambda s: -s['r'])
    bores = [s for s in part('Cutter holder', 'cut') if (s['x0'], s['y0']) == at('Lift spring')]
    ask(len(bores) == 3, 'the holder has not three bores in line with the spring')
    chamber, neck, mouth = sorted(bores, key=lambda s: s['z0'])
    lid, rim = chamber['z1'], mouth['z0']
    bottom = min(s['z0'] for s in part('Cutter holder') if s['y1'] > spring['y0'])
    collar, shims = part('Spring seat')[0], part('Spring shim') + part('Spring shim 2')
    thick = sum(s['z1'] - s['z0'] for s in shims)
    foot, plate = top('Stop foot'), low('Stop foot')

    weight = 9.81 * sum(kg[n] for n in SLIDE)
    weight += 9.81 * STEEL * sum(n * math.pi * (2.75**2 * 3 + 1.5**2 * long) for long, n in SCREWS)
    drawn = lid - collar['z1']  # length of the spring as drawn
    ask(abs(drawn - (spring['z1'] - spring['z0'])) < 0.01, 'the spring is drawn longer or shorter than its room')
    ask(abs(head['z0'] - rim - p['ring_up_mm']) < 0.01, f'the stop is drawn at {head["z0"] - rim:.2f} mm')
    down = bottom - max(s['z1'] for s in shims)  # the holder meets the shims

    table = []
    places = [
        ('stop at its highest place', p['ring_up_most_mm']),
        ('stop as set', p['ring_up_mm']),
        ('stop at its lowest place', p['ring_up_least_mm']),
        ('as drawn, the ring touches a part', 0.0),
        ('end of the way that is asked for', p['ring_up_mm'] - p['ring_way_mm']),
        ('holder on the shims', -down),
        ('ring touches a part, both shims out', 0.0),
    ]
    for what, h in places:
        long = drawn + h + thick * ('shims out' in what)
        force = p['lift_rate'] * (p['lift_free_mm'] - long)
        least, most = (force * (1 + s * p['lift_spread']) - weight for s in (-1, 1))
        table.append(
            dict(
                place=what,
                ring_mm=round(h, 2) + 0.0,
                spring_long_mm=round(long, 2),
                spring_N=round(force, 2),
                slide_N=round(weight, 2),
                ring_N=round(force - weight, 2),
                ring_least_N=round(least, 2),
                ring_most_N=round(most, 2),
                above_flat_mm=round(long - p['lift_solid_mm'], 1),
                share_of_flat=round(force / p['lift_solid_N'], 2),
            )
        )
        if 'shims out' in what:
            ask(most <= p['ring_most_N'], f'{what}: a strong spring still presses the ring with {most:.2f} N')
        elif h >= p['ring_up_mm'] - p['ring_way_mm'] - 1e-6:
            ask(least >= p['ring_least_N'], f'{what}: a weak spring presses the ring with {least:.2f} N')
        ask(long - p['lift_solid_mm'] > 3, f'{what}: the spring is {long:.1f} mm long and flat at {p["lift_solid_mm"]}')
        ask(force < 0.8 * p['lift_solid_N'], f'{what}: {force:.1f} N, flat it takes {p["lift_solid_N"]} N')
    asked = [r['ring_N'] for r in table[:-1] if r['ring_mm'] >= p['ring_up_mm'] - p['ring_way_mm'] - 1e-6]
    here = next(r['ring_N'] for r in table if r['ring_mm'] == 0)
    ask(abs(here - p['ring_N']) < 0.1, f'the ring presses with {here:.2f} N and not with {p["ring_N"]:g} N')
    ask(
        max(asked) - min(asked) < 0.25 * p['ring_N'], f'the force changes by {max(asked) - min(asked):.2f} N on its way'
    )
    ask(down > p['ring_way_mm'] - p['ring_up_mm'] + 0.2, f'the slide can go down by {down:.2f} mm only')

    ask(
        2 * chamber['r'] >= p['lift_bore_mm'],
        f'bore {2 * chamber["r"]:.2f} for a spring that needs {p["lift_bore_mm"]}',
    )
    ask(spring['inner'] - stem['r'] >= 0.25, 'the screw rubs in the spring')
    ask(neck['r'] < spring['r'] - 0.3, 'the spring slips through the neck of the bore')
    ask(head['r'] > neck['r'] + 0.5, 'the head of the screw slips through the neck of the bore')
    ask(chamber['r'] - collar['r'] < 0.15, 'chips fall between seat and bore')
    deep = collar['z1'] - thick - bottom - p['ring_up_most_mm']
    ask(deep >= 1 - 1e-6, 'without shims the seat leaves the bore, chips come to the spring')
    ask(bottom - foot >= 3.8, f'{bottom - foot:.1f} mm of room for a spanner of 3.5 mm')
    for h in (p['ring_up_least_mm'], p['ring_up_most_mm']):
        tip = stem['z0'] + h - p['ring_up_mm']
        ask(tip - plate > 0.3, f'stop at {h}: the screw stands on the tool plate')
        ask(foot - tip >= 2.5, f'stop at {h}: only {foot - tip:.1f} mm of thread in the foot')
    gap = low('Stop cover') - (head['z1'] + p['ring_up_most_mm'] - p['ring_up_mm']) - down
    ask(gap >= 0.3, f'the head of the screw comes within {gap:.1f} mm of the cover')

    for n in NEW:
        room = 1e9
        for s in part(n):
            for x, y in outline(s):
                over = max((t for t in (inside(part(b), x, y) for b in ROOF) if t is not None), default=-1e9)
                room = min(room, over - s['z1'])
        ask(room > 0, f'{n} looks out from under stand, holder and block')
    return table, bad


def faults():
    """(what is wrong, how to make it)."""

    def shape(name, i, **to):
        return lambda p, kg, sh: sh[name][i].update({k: sh[name][i][k] + v for k, v in to.items()})

    yield 'a spring that is 3 mm shorter', lambda p, kg, sh: p.update(lift_free_mm=35.1)
    yield 'a spring three times as stiff', lambda p, kg, sh: p.update(lift_rate=0.9)
    yield 'a spring with more coils', lambda p, kg, sh: p.update(lift_solid_mm=20.0)
    yield 'a heavier motor', lambda p, kg, sh: kg.update({'Cutter motor': 0.16})
    yield 'the stop drawn 0.3 mm too high', shape('Stop screw', 1, z0=0.3, z1=0.3)
    yield 'a screw that is 5 mm longer', shape('Stop screw', 0, z0=-5)
    yield 'one shim only', lambda p, kg, sh: sh['Spring shim 2'].pop()
    yield 'a cover that is pressed in too deep', shape('Stop cover', 0, z0=-1.5)
    yield 'a seat that ends below the bore', shape('Spring seat', 0, z1=-1.2)
    yield 'a foot that is 6 mm wider', shape('Stop foot', 0, x1=16)
    yield 'a screw that stands out of the holder', shape('Stop screw', 1, z1=6)
    yield 'a foot that is 1 mm thicker', shape('Stop foot', 0, z1=1)


def main():
    p, kg, shapes = load()
    table, bad = look(p, kg, shapes)
    if '--test' in sys.argv:
        seen = []
        for what, make in faults():
            q = copy.deepcopy((p, kg, shapes))
            make(*q)
            new = [b for b in look(*q)[1] if b not in bad]
            seen.append(bool(new))
            print(f"    {'yes' if new else 'NO '} {what}" + (f'  ->  {new[0]}' if new else ''))
        print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
        return not all(seen)
    file = HOME / 'data/cutter_spring.csv'
    before = file.read_bytes().replace(b'\r', b'') if file.exists() else b''
    with open(file, 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, list(table[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(table)
    old = file.read_bytes() != before
    for r in table:
        print(
            f"{r['place']:36}{r['ring_mm']:+6.2f} mm: spring {r['spring_long_mm']:.2f} mm long, {r['spring_N']:.2f} N, ring {r['ring_N']:.2f} N ({r['ring_least_N']:.2f} to {r['ring_most_N']:.2f}), {r['above_flat_mm']:.1f} mm above flat"
        )
    print('cutter spring:', '; '.join(bad) or 'everything fits', '| saved file was', 'old' if old else 'up to date')
    return bool(bad) or ('--check' in sys.argv and old)


if __name__ == '__main__':
    sys.exit(main())
