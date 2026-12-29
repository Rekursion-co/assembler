"""Draws the angle head of the long mill: it hangs in the spindle by a cone ISO 20 and drills into the ends of bars, to the front and to the back. Writes the tables in head/data.

python design/LongMill/src/angle.py [--check]. Eight heads are alike, only the drills differ (inputs/heads.csv). x across the bed, y along the drills, z up from the nose of the spindle.
Its outside is what src/program.py plays in the rack and at the bars. Its forces: inputs/angle_head.csv and verify models long_milling.
Both ends turn with one shaft. So a drill at the back needs the spindle to turn the other way round, or it would run backwards.
"""

import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod  # noqa: E402

AL, ST = 'EN AW-6082', 'C45'
V = {r['name']: float(r['value']) for r in kit.table(HOME / 'inputs/angle_head.csv')}
kit.HOME = HOME / 'head'
AXIS = -V['off_axis']  # of the drills, below the nose
PIN = (25.0, 49.0)
RING, BEARING = 1.2, 5.0
GEAR = V['module'] * V['teeth'] / 2  # pitch radius, and the distance of the teeth from the crossing of both axes
BACK = 19.5  # from there to the back of a wheel (assumption: no data sheet read)
SHORT = 16.0  # the same for the upper wheel, whose hub is cut
GLUE = 'glued, retaining compound 638 on Ø8 H7/h6'


EMPTY = {  # a head has neither screws nor axes, but the checks want both tables
    'data/screws.csv': 'size,long,x,y,z,way,sink,parts',
    'data/axes.csv': 'axis,group,on,kind,way,at,low,high,home,motor,per_turn,speed,accel,gear,brake,eff,note,moved_kg',
}
plain = kit.write
kit.write = lambda path, rows, head=None: plain(path, rows, head or (None if rows else EMPTY[path].split(',')))


def wheel(c, name, axis, a, b, way, back):
    """A bevel wheel 1:1. Its teeth are drawn as steps."""
    at = lambda d: (AXIS if axis == 'z' else 0.0) + way * d
    r = [rod(axis, a, b, r, at(d0), at(d1), 4) for r, d0, d1 in ((7.5, 5.8, 8), (GEAR, 8, 11), (6.5, 11, back))]
    return c.buy(name, 'base', r, 'bevel wheel module 1, 20 teeth, bore 8', note='1:1, teeth hardened' + (', its hub cut to our drawing' if back != BACK else ''))  # fmt: skip


def quill(c, name, way, body):
    """One end of the shaft of the drills. The front one has a journal that goes into the back one."""
    at = lambda *d: [way * v for v in d]
    y = lambda r, a, b, inner=0: rod('y', 0, AXIS, r, *at(a, b), inner)
    front = way < 0
    steps = [y(8.5, 19.5, 27), y(12.5, 27, 31), y(9.0, 31, 36), y(9.5, 36, 49.5)]
    cone = [
        (8.0 - 0.14 * d, 49.6 - d - 3.5, 49.6 - d) for d in (0.0, 3.5, 7.0, 10.5, 14.0, 17.5, 21.0)
    ]  # of the collet, in steps
    cut = [y(r, a, b + 0.1) for r, a, b in cone]
    if front:
        steps.append(y(4.0, 19.5, -23.5))
    else:
        steps += [y(6.5, 11.5, 19.5)]
        cut.append(y(4.0, 11, 25.2))
    q = c.add(
        name,
        'base',
        steps,
        'turn',
        ST,
        cut=cut,
        note='seat of the bearing and cone of the collet ground in one clamping',
    )
    b = c.buy('Drill bearing', 'base', y(13, 22, 27, 8.5), 'bearing 71803')
    c.hold(b, body, 'Ø26 H6/h6, against the step of its bore')
    c.hold(q, b, 'without play on its seat Ø17 h6, against its collar')
    k = c.buy(
        'Collet',
        'base',
        [*(y(r - 0.03, a, b, 2.5) for r, a, b in cone), y(7.9, 49.6, 52, 2.5)],
        'collet ER16',
        note='the size of its drill, inputs/heads.csv',
    )
    c.hold(k, q, 'its cone, drawn in by the nut')
    n = c.buy(
        'Collet nut', 'base', [y(11, 36.5, 49.6, 9.5), y(11, 49.6, 52, 8), y(11, 52, 54, 6)], 'collet nut ER16 mini'
    )
    c.hold(n, q, 'its thread M19 x 1, 25 Nm')
    return q


def build():
    c = Cell()
    g = 'base'
    add = [box(-25, 25, -32, 32, -64, -36.5), box(-22, 22, -32, 32, -36.5, -27.5), box(-25, 25, -32, 32, -27.5, -4), box(12, 38, 25, 58, -12, -4)]  # fmt: skip
    top = -4 - 2.5  # upper face of the first bearing
    seat = AXIS + SHORT  # lower face of the second one, on a step of the bore
    cut = [
        rod('y', 0, AXIS, 12, -33, 33),
        rod('y', 0, AXIS, 13, -33, -22),
        rod('y', 0, AXIS, 13, 22, 33),
        rod('z', 0, 0, 12, AXIS, -20),
        rod('z', 0, 0, 13, seat, -3),
        rod('z', 0, 0, 13.6, top, top + RING + 0.1),
        rod('z', *PIN, 4, -13, -3),
    ]
    body = c.add('Head body', g, add, 'mill', AL, cut=cut, note='the waist of 44 mm hangs in the rack')
    shaft = c.add('Head shaft', g, [rod('z', 0, 0, 10, -1, 32), rod('z', 0, 0, 17.5, -4, -1), rod('z', 0, 0, 9.3, top, -4), rod('z', 0, 0, 8.5, seat, top), rod('z', 0, 0, 4, AXIS + 6, seat)], 'turn', ST,
                  cut=[rod('z', 0, 0, 3.4, 8, 33)], note='cone 7:24 ISO 20 for the spindle, drawn as a round bar, its flange 1.0 clear of the nose. Cone and seat of the bearings ground in one clamping')  # fmt: skip
    b = [
        c.buy('Shaft bearing', g, rod('z', 0, 0, 13, z, z + BEARING, 8.5), 'bearing 71803')
        for z in (top - BEARING, seat)
    ]
    inner = c.add('Inner spacer', g, rod('z', 0, 0, 10, seat + BEARING, top - BEARING, 8.5), 'turn', ST)
    outer = c.add('Outer spacer', g, rod('z', 0, 0, 13, seat + BEARING, top - BEARING, 11.5), 'turn', ST)
    c.hold(b[1], body, 'Ø26 H6/h6, against the step of its bore')
    c.hold(outer, b[1], 'lies between the two bearings')
    c.hold(b[0], body, 'Ø26 H6/h6, below its ring')
    c.hold(inner, shaft, 'Ø17 H7/h6, slips on, between the two bearings')
    c.hold(shaft, b[0], 'without play on its seat Ø17 h6, against its shoulder')
    q = c.buy('Bore ring', g, rod('z', 0, 0, 13.6, top, top + RING, 11), 'retaining ring 26 for a bore')
    c.hold(q, body, 'snaps into its groove')
    s = c.buy('Pull stud', g, [rod('z', 0, 0, 3.35, 12, 32), rod('z', 0, 0, 5.5, 32, 45)], 'pull stud ISO 20')
    c.hold(s, shaft, 'its thread M8, 15 Nm, thread lock of low strength')
    front, back = quill(c, 'Front quill', -1, body), quill(c, 'Back quill', 1, body)
    c.hold(front, back, GLUE + ', pushed together until the bearings have no play')
    w = wheel(c, 'Upper wheel', 'z', 0, 0, 1, SHORT)
    c.hold(w, shaft, GLUE)
    w = wheel(c, 'Lower wheel', 'y', 0, AXIS, -1, BACK)
    c.hold(w, front, GLUE)
    p = c.buy('Stop pin', g, rod('z', *PIN, 4, -12, 16), 'dowel pin 8x28')
    c.hold(p, body, 'pressed in, its Ø8 in a bore N7')
    c.hold(body, 'floor', 'hangs in the rack, and by its bearings on the cone in the spindle')
    return c


def main():
    kit.HOME.joinpath('data').mkdir(parents=True, exist_ok=True)
    folder = kit.HOME / 'data'
    was = {f.name: f.read_bytes() for f in folder.glob('*.csv')}
    c = build()
    rows = c.save()
    now = {f.name: f.read_bytes() for f in folder.glob('*.csv')}
    old = [n for n in now if now[n] != was.get(n)] if '--check' in sys.argv else []
    # the pin takes the turning of the drills, the two upper bearings the push that tips the body
    push = next(float(r['value']) for r in kit.table(HOME / 'inputs/process.csv') if r['name'] == 'head_N')
    a, b = -4 - 2.5 - BEARING / 2, AXIS + SHORT + BEARING / 2
    side = push * ((a + b) / 2 - AXIS) / (a - b) + push / 2
    print(f'angle head: {len(rows)} parts, {sum(float(r["kg"]) for r in rows):.2f} kg, bought US${sum(float(r["usd"] or 0) for r in rows):.0f}. A push of {push:g} N gives {side:.0f} N on the lower bearing of the shaft')  # fmt: skip
    if '--check' in sys.argv:
        print('files of the angle head that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(main())
