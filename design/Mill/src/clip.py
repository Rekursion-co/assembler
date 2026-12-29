"""Our own clip of POM that holds a tool in the disc of both mills: its drawing, and what it holds and pushes. The clips in the shops say neither their thickness nor their force.

python design/Mill/src/clip.py [--check | --test | --search]. Writes clip/data for design/src/cellsheets.py Mill/clip, and clip/data/forces.csv. Sizes: inputs/clip.csv.
x points out of the disc, y along its edge, z up, all from the axis of the holder and the middle of the clip. in_cell() gives the same clip to cell.py in any direction.
Two arms carry one lip each. A lip lies in the groove of the holder and springs out by half a millimetre when the holder passes. A back rib beside it takes the holder at rest.
The disc turns while the spindle leaves, so the holder goes straight out between the arms: program.py. --test plants faults. --search shows other sizes. Nothing has been built.
"""

import csv
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod  # noqa: E402

with open(HOME / 'inputs/clip.csv', encoding='utf8', newline='') as f:
    V = {r['name']: float(r['value']) for r in csv.DictReader(f)}
POCKETS, RING, DISC = 16, 138.0, 124.0  # as in cell.py: places, their radius, radius of the disc
HIGH = 480.0 - 490.0  # middle of a clip, from the nose of the spindle that takes the tool
SCREW, HEAD, HOLE, AT = (
    1.6,
    2.85,
    1.7,
    5.0,
)  # height and radius of a head ISO 7380 M3, radius of its hole, from the middle to a screw
EMPTY = {
    'data/screws.csv': 'size,long,x,y,z,way,sink,parts',
    'data/axes.csv': 'axis,group,on,kind,way,at,low,high,home,motor,per_turn,speed,accel,gear,brake,eff,note,moved_kg',
}
HEADS = 'what,value,unit,limit,rule,ok'


def drawing():
    c, v, g = Cell(), V, 'base'
    h, r, y0, y1 = v['high'] / 2, v['rib'] / 2, v['free'], v['free'] + v['arm']
    out, slot = v['tip'] + 1, v['free'] - 3.0  # a cutter of 3 mm makes the slots, so their corners have a radius of 1.5
    both = lambda a, b, y, z: [box(a, b, s * y[0], s * y[1], *z) for s in (-1, 1)]  # noqa: E731
    cut = [
        box(-21, v['back'], -21, -14.2, -h - 1, h + 1),  # beside the round back stands the edge of the disc
        box(-21, v['back'], 14.2, 21, -h - 1, h + 1),
        *(rod('z', 0, 0, v['free'], *z) for z in ((r, h + 1), (-h - 1, -r))),
        *(box(0, out, -y0, y0, *z) for z in ((r, h + 1), (-h - 1, -r))),
        rod('z', 0, 0, v['bore'], -r - 1, r + 1),
        box(0, out, -v['gap'], v['gap'], -r - 1, r + 1),
        *both(v['root'], v['lip_from'], (slot, y0), (-h - 1, h + 1)),
        *both(-5, v['lip_from'], (8, y0), (-r - 1, r + 1)),
        box(v['seat_to'] - 6, 0, -8, 8, -r - 1, r + 1),  # room for the heads of the screws and their key
    ]
    for y in (-AT, AT):
        cut += [
            rod('x', y, 0, HOLE, -21, 0),
            rod('x', y, 0, HEAD + 0.05, -v['head_seat'], 0),
        ]
    shapes = [
        rod('z', 0, 0, v['seat_r'], -h, h),
        box(v['back'], v['tip'], -y1, y1, -h, h),
    ]
    cut += [box(v['tip'], 21, -21, 21, -h - 1, h + 1), *both(v['back'], 21, (y1, 21), (-h - 1, h + 1))]
    clip = c.add('Tool clip', g, shapes, 'mill', 'POM-C', cut=cut, kg=0.0036, note='outer edges of both lips 1 x 45°, all others broken by 0.3')  # fmt: skip
    c.hold(clip, 'floor', 'two screws ISO 7380 M3 x 16 in the edge of the tool disc')
    return c


def in_cell(px, py, w, z):
    """The clip on the axis px, py of a holder, opening in the direction w. Drawn with round bars only, because a box has no direction: arms, lips and ribs have their true places."""
    v, ex, ey = V, math.cos(w), math.sin(w)
    at = lambda x, y, u=0.0: (px + x * ex - y * ey, py + x * ey + y * ex, z + u)  # noqa: E731
    bar = lambda a, b, r: ('rod', *at(*a), *at(*b), r, 0)  # noqa: E731
    h, a = v['high'] / 2, v['arm'] / 2
    wall = (v['seat_r'] - v['free']) / 2
    out = []
    for q in range(-45, 46, 15):
        x, y = -(v['free'] + wall) * math.cos(math.radians(q)), (v['free'] + wall) * math.sin(math.radians(q))
        out.append(bar((x, y, -h), (x, y, h), wall))
    r = v['rib'] / 2
    for s in (-1, 1):
        for u in (a - h, 0, h - a):
            out.append(bar((v['root'], s * (v['free'] + a), u), (v['tip'], s * (v['free'] + a), u), a))
        x = math.sqrt(v['bore'] ** 2 - v['gap'] ** 2)  # from here on the lip is flat
        q = (v['tip'] - x) / 2
        for m, t in ((x + q, q), (x - 1.0, 1.0)):
            y = max(v['gap'], math.sqrt(v['bore'] ** 2 - (m - t) ** 2))
            out.append(bar((m, s * y), (m, s * (v['free'] + a)), t))
        for m in (-5 - r / 2, -8 + r / 2):  # the back rib, up to its slot
            y = math.sqrt(v['bore'] ** 2 - (m + r / 2) ** 2)
            out.append(bar((m, s * y), (m, s * (v['free'] - 3)), r / 2))
    return out


def gives(E, arm, root, tip, high):
    """How far the end of an arm moves for each newton, mm/N. Up to lip_from it bends, the lip itself is stiff. tip: where the holder presses."""
    a, b = root, V['lip_from']
    bend = ((tip - a) ** 3 - (tip - b) ** 3) / 3 / (E * high * arm**3 / 12)
    return bend + 1.2 * (b - a) / (E / 2.8 * high * arm)


def gives_again(E, arm, root, tip, high, n=4000):
    """The same added up in small pieces: the moment of each piece, times its turn."""
    d, out = (V['lip_from'] - root) / n, 0.0
    for i in range(n):
        out += (tip - root - (i + 0.5) * d) ** 2 * d / (E * high * arm**3 / 12) + 1.2 * d / (E / 2.8 * high * arm)
    return out


def ride(neck, gap, push, rub, n=2000):
    """(force along x to pull the holder out in N, how far a lip springs out in mm). push: N for each mm of one arm. The neck slides over the inner corner of both lips."""
    far = math.sqrt(V['bore'] ** 2 - gap**2)
    most = way = 0.0
    for i in range(n + 1):
        x = far * (1 - i / n)
        d = max(math.sqrt(neck**2 - x * x) - gap, 0.0)
        slope = x / (gap + d)
        most, way = max(most, 2 * push * d * (slope + rub) / (1 - rub * slope)), max(way, d)
    return most, way


def case(v, E, sign, rub):
    """One corner of all tolerances. sign 1: the clip that holds most."""
    p = v['play']
    arm, gap, neck = v['arm'] + sign * p, v['gap'] - sign * p, v['neck_r'] - (0 if sign > 0 else p)
    root = v['root'] - (
        0 if sign > 0 else arm / 2
    )  # the corner behind an arm gives way a little too: that only makes it weaker
    far = math.sqrt(V['bore'] ** 2 - gap**2)
    k = 1 / gives(E, arm, root, far, v['high'])
    force, way = ride(neck, gap, k, rub)
    return force, way, k * way * (far - root) / (v['high'] * arm**2 / 6), k


def forces(v=V):
    """[(what, value, unit, limit, rule, ok)]"""
    disc = next(r for r in kit_rows('data/axes.csv') if r['axis'] == 'Disc')
    x = next(r for r in kit_rows('data/axes.csv') if r['axis'] == 'X')
    out = []

    def say(what, value, unit, limit, rule):
        ok = value >= limit if rule == 'at least' else value <= limit
        out.append(dict(what=what, value=f'{value:.2f}', unit=unit, limit=f'{limit:.2f}', rule=rule, ok='yes' if ok else 'NO'))  # fmt: skip

    low, high = case(v, v['E_low'], -1, v['rub_low']), case(v, v['E_high'], 1, v['rub_high'])
    out.append(dict(what='push out or in, as drawn', value=f'{ride(v["neck_r"], v["gap"], 1 / gives(v["E_mid"], v["arm"], v["root"], math.sqrt(v["bore"] ** 2 - v["gap"] ** 2), v["high"]), 0.2)[0]:.2f}', unit='N', limit='', rule='', ok=''))  # fmt: skip
    say('stress at the root of an arm', high[2] * v['notch'], 'N/mm2', v['stress_limit'], 'at most')
    say(
        'a lip springs out by', high[1], 'mm', 1.5, 'at most'
    )  # then its arm would meet the clip beside it or lose its shape
    more = high[2] * v['notch'] * (high[1] + v['hang']) / high[1]  # once, and then a person looks at the clip
    say('stress when a drive hangs and the unit stops', more, 'N/mm2', v['yield_stress'], 'at most')
    turn, start = math.radians(float(disc['speed'])), math.radians(float(disc['accel']))
    m, r = v['holder_kg'], RING / 1000
    pull = m * (turn**2 * r + v['stop_ms2'])
    out.append(dict(what='hardest pull outwards: the disc turns while the bridge stops', value=f'{pull:.2f}', unit='N', limit='', rule='', ok=''))  # fmt: skip
    say('the weakest clip holds', low[0], 'N', v['wanted'] * pull, 'at least')
    # a stop with all that the motor has goes along the edge of the disc: a lip and the back rib of one side share it
    kg = math.pi * (DISC / 1000) ** 2 * 0.012 * 2700
    peak = v['disc_nm'] * v['peak'] * 360 / float(disc['per_turn'])
    side = m * r * peak / (kg * (DISC / 1000) ** 2 / 2 + m * r**2)
    say('a hard stop of the disc with one tool springs a lip by', side / 2 / low[3], 'mm', low[1], 'at most')
    out.append(dict(what='and in the program the start of the disc pushes along its edge with', value=f'{m * r * start:.2f}', unit='N', limit='', rule='', ok=''))  # fmt: skip
    screw = 2 * math.pi * v['x_nm'] * float(x['eff']) / float(x['per_turn']) * 1000
    say('push of the stiffest clip', high[0], 'N', screw, 'at most')
    out[-1]['what'] += ', against the axis X with its lasting torque'
    arm = 615 - (490 + HIGH)
    say('the same push bends the shaft of the gearbox of the disc', high[0] * arm / 1000, 'Nm', v['gear_nm'], 'at most')
    # the rib carries the weight and the push of the drawbar, on two lips and two back ribs
    x0 = math.sqrt(v['bore'] ** 2 - v['gap'] ** 2)
    load = (v['knock_N'] + m * 9.81) / 4
    say('stress in a lip when the drawbar lets go', load * (v['free'] - v['gap']) / ((v['tip'] - x0) * v['rib'] ** 2 / 6), 'N/mm2', v['stress_limit'], 'at most')  # fmt: skip
    top, foot = -v['groove_top'] - (HIGH + v['rib'] / 2), HIGH - v['rib'] / 2 + v['groove_low']
    say('air over the rib when the holder comes', top, 'mm', 0.2, 'at least')
    say('air under the rib', foot, 'mm', 0.2, 'at least')
    say('air beside the flange between the arms', v['free'] - v['land_r'], 'mm', 0.2, 'at least')
    say('air between a screw and the flange', math.hypot(v['head_seat'] - SCREW, AT - HEAD) - v['land_r'], 'mm', 0.3, 'at least')  # fmt: skip
    y1 = v['free'] + v['arm']
    say('air between a shoulder and the disc', math.hypot(RING + v['back'], y1) - DISC, 'mm', 0.3, 'at least')
    half = math.pi / POCKETS
    say('air between two clips', 2 * ((RING + v['back']) * math.sin(half) - y1 * math.cos(half)), 'mm', 3.0, 'at least')  # fmt: skip
    a, b = (g(v['E_mid'], v['arm'], v['root'], x0, v['high']) for g in (gives, gives_again))
    say('two ways to work out an arm differ by', abs(a / b - 1) * 100, '%', 0.5, 'at most')
    return out


def kit_rows(path):
    with open(HOME / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def bad(rows):
    return [r['what'] for r in rows if r['ok'] == 'NO']


def test():
    """Planted faults: each has to be noticed, and by the right line."""
    global gives
    true, n = gives, 0
    plan = [
        ('arms of 3.4 instead of 2.6', dict(arm=3.4), 'stress at the root'),
        ('lips that reach only 0.2 over the neck', dict(gap=11.8), 'the weakest clip holds'),
        ('lips that reach 0.9 over the neck', dict(gap=11.1), 'stress at the root'),
        ('a rib of 4 mm in a groove of 4', dict(rib=4.0), 'air over the rib'),
        ('arms that begin at the axis', dict(root=-6.0), 'stress at the root'),
        ('the material that leads off charge, half as stiff', dict(E_low=1200.0), 'the weakest clip holds'),
        ('seats of the screws 1 mm further in', dict(head_seat=16.0), 'air between a screw'),
        ('shoulders 1 mm further back', dict(back=-15.4), 'air between a shoulder'),
        ('a disc that may lag by 1.5 degrees, 3.6 mm at the clip', dict(hang=3.6), 'when a drive hangs'),
        ('a tool of 1 kg', dict(holder_kg=1.0), 'the weakest clip holds'),
    ]
    for what, change, want in plan:
        found = bad(forces({**V, **change}))
        ok = any(want in f for f in found)
        n += ok
        print('noticed' if ok else 'MISSED ', what, found)
    gives = lambda E, arm, root, tip, high: true(E, arm, root, tip, high) * 12 / 10  # noqa: E731
    found = bad(forces())
    gives = true
    ok = any('two ways' in f for f in found)
    n += ok
    print('noticed' if ok else 'MISSED ', 'a wrong number in the formula of the arm', found)
    print(f'planted faults noticed: {n} of {len(plan) + 1}')
    return n != len(plan) + 1


def search():
    for arm in (2.2, 2.4, 2.6, 2.8, 3.0):
        for gap in (11.4, 11.5, 11.6, 11.7):
            v = {**V, 'arm': arm, 'gap': gap}
            low, high = case(v, v['E_low'], -1, v['rub_low']), case(v, v['E_high'], 1, v['rub_high'])
            print(f'arm {arm} mm, half opening {gap} mm: holds {low[0]:.1f} N, pushes {high[0]:.1f} N, {high[2] * v["notch"]:.0f} N/mm2', '' if bad(forces(v)) else '  fits')  # fmt: skip


def main():
    if '--test' in sys.argv:
        return test()
    if '--search' in sys.argv:
        return search()
    rows = forces()
    kit.HOME = HOME / 'clip'
    plain = kit.write
    kit.write = lambda path, rows, head=None: plain(path, rows, head or (None if rows else EMPTY[path].split(',')))
    folder = kit.HOME / 'data'
    folder.mkdir(parents=True, exist_ok=True)
    was = {f.name: f.read_bytes() for f in folder.glob('*.csv')}
    drawing().save()
    kit.write('data/forces.csv', rows, HEADS.split(','))
    now = {f.name: f.read_bytes() for f in folder.glob('*.csv')}
    for r in rows:
        print(
            f'{r["what"]}: {r["value"]} {r["unit"]}' + (f', {r["rule"]} {r["limit"]}: {r["ok"]}' if r['rule'] else '')
        )
    old = [n for n in now if now[n] != was.get(n)]
    if '--check' in sys.argv:
        print('files of the clip that were old:', ', '.join(old) or 'none')
        return bool(old or bad(rows))
    return bool(bad(rows))


if __name__ == '__main__':
    sys.exit(main())
