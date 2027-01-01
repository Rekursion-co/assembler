"""Draws our own linear unit: parts, screws and the moving carriage. Writes the tables in data/.

python design/Linear/src/cell.py [--check]. In mm: x along the travel from the face of the motor block, y across, z up from the
lower side. It has the outside, holes, shaft and carriage face of the bought unit KK60, so that no bracket changes:
60 wide, 44.5 high, 70 longer than its nominal length, shaft at z 23, base holes 30 x 100, carriage holes 30 x 30.
The motor stands on the end, on the motor flange, or beside the unit, on the motor plate of Stages/drives.pdf. The bought unit
comes with its flange, ours needs one: src/first_make.py counts it for the units with the motor on the end.
"""

import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod, table, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'plastic with PTFE': 1.6, 'felt': 0.3})
AL, ST, HARD = 'EN AW-6082', 'S275', 'C45'
LONG = 300.0  # nominal length that is drawn
ZS = 23.0  # height of the screw
ZW, YW, XW = 13.3, 15.0, 25.0  # middle of a wheel
ROOT = 6.5  # radius at the bottom of its V, which is 3 mm deep and has 90 degrees
CAR = 70.0  # length of the carriage
FIRST = 48.0  # its lower end at the start
STEPS = [1.0, 1.5, 2.0, 2.5, 3.0]
FLANGE = 'Motor flange'  # the only part that not every unit has
PLATE = 8.0  # its thickness: the shaft of the motor, 24 long, then ends 9 mm before the screw, in the middle of the coupling
SPIGOT = 2.0  # its ring enters the block. More would touch the coupling
EAR, TAP = 25.5, (31.0, 40.0)  # its screws: beside the motor, which is 42.3 wide, and above the screws of the base
CIRCLE = 20 * 0.5**0.5  # holes of the motor plate: circle of 40 mm, 45 degrees from the base


def way(c, base, name, s, x0, x1):
    """A way: key steel 10 x 8 with a roof of 90 degrees towards the middle. Milled to 0.3 mm, screwed and glued to the base, then ground there."""
    y = YW + ROOT  # the flanks would meet here
    side = lambda a: sorted((s * a, s * 30.0))  # noqa: E731
    shapes = [box(x0, x1, *side(y + 1.0), ZW - 1, ZW + 1)]
    for a, b in zip(STEPS, STEPS[1:]):  # flanks as stairs
        for u in (-1, 1):
            shapes.append(box(x0, x1, *side(y + b), ZW + u * a, ZW + u * b))
    shapes += [box(x0, x1, *side(y + 3.6), 8, ZW - 3), box(x0, x1, *side(y + 3.6), ZW + 3, 18)]
    w = c.add(name, 'base', shapes, 'bar', ST, note='key steel 10 x 8, roof ground on the lathe cell after it is fixed to the base')  # fmt: skip
    n = max(2, round((x1 - x0) / 45))
    for k in range(n):
        x = x0 + 8 + (x1 - x0 - 16) * k / (n - 1)
        if min(abs(x - h) for h in range(85, int(LONG) + 35, 100)) < 9:
            x += 11  # beside the screw that holds the unit
        c.screw('M3', 12, (x, s * 27.5, 0), (0, 0, 1), [base, w], sink=3.4)
        c.names[base]['cut'].append(
            box(x - 3.25, x + 3.25, *sorted((s * 27.5, s * 32)), -1, 3.4)
        )  # the pocket is a slot from the side
    return w


def wheel(c, car, x, s, turned):
    """V wheel on two small bearings. The studs of one side are eccentric: turned from above, they set the preload. They have a long thin
    neck and bend like springs, so that some um of run-out or a warm day do not take the load off a wheel."""
    g, y = 'carriage', s * YW
    r = [rod('z', x, y, 9.5, ZW - 4.9, ZW - 3, 5), rod('z', x, y, 9.5, ZW + 3, ZW + 4.9, 5), rod('z', x, y, ROOT, ZW - 1, ZW + 1, 5)]  # fmt: skip
    for a, b in zip(STEPS, STEPS[1:]):
        for u in (-1, 1):
            r.append(rod('z', x, y, ROOT + a - 0.05, ZW + u * a, ZW + u * b, 5))
    top = 41.0 if turned else 31.0
    m = c.add('Eccentric stud' if turned else 'Stud', g,
              [rod('z', x, y, 3.8, ZW - 4.9, ZW - 3.9), rod('z', x, y, 3, ZW - 3.9, ZW + 4.4)] + ([rod('z', x, y, 2.5, ZW + 4.4, 31), rod('z', x, y, 3.5, 31, top)] if turned else [rod('z', x, y, 3, ZW + 4.4, ZW + 5.3), rod('z', x, y, 2.5, ZW + 5.3, top)]),
              'turn', HARD, note='neck of 5 mm, free in the carriage up to 31 mm: the spring of the preload. Offset 0.4 mm, socket in the upper end, held by a nut M6 x 0.75' if turned else 'thread M5, socket in the head')  # fmt: skip
    w = c.add('Wheel', g, r, 'turn', HARD, note='turned and ground on the lathe cell from bar 20 mm')
    for z in (ZW - 3.9, ZW + 1.3):
        b = c.buy('Wheel bearing', g, rod('z', x, y, 5, z, z + 3, 3), 'bearing MR106')
        c.hold(b, m, 'pushed on with retaining compound')  # nothing else keeps it from sliding up the stud
        c.hold(w, b, 'pressed on with retaining compound')
    t = c.add('Spacer', g, rod('z', x, y, 4, ZW - 0.9, ZW + 1.3, 3), 'turn', HARD, note='between the inner rings')
    c.hold(t, m, 'pushed on')
    if turned:
        n = c.add('Stud nut', g, rod('z', x, y, 5.5, 38, 41, 3.5), 'turn', HARD)
        c.hold(n, m, 'thread M6 x 0.75, turned until the preload is right, then a drop of thread lock of low strength')
        c.hold(m, car, 'clamped by its nut')
    else:
        c.hold(m, car, 'thread M5, 12 mm deep, 3 Nm and thread lock of medium strength')


def flange(c, block):
    """Carries a motor of 42 mm on the end of the unit. Four screws hold the plate to the motor from behind, four beside the motor hold it to the block."""
    ring = rod('x', 0, ZS, 14, 0, SPIGOT, 11)
    cut = [rod('x', 0, ZS, 11, -PLATE - 1, SPIGOT + 1)]
    for y in (-15.5, 15.5):
        for z in (ZS - 15.5, ZS + 15.5):
            cut += [rod('x', y, z, 1.7, -PLATE - 1, 1), rod('x', y, z, 3.25, -3.4, 1)]
    p = c.add(FLANGE, 'base', [box(-PLATE, 0, -30, 30, 1, 44.5), ring], 'mill', AL, cut=cut,
              note='only for units with the motor on their end. Hole 22 H7 for the collar of the motor. Four M3x8 from this side into the motor, 31 x 31 apart, heads under the face. On C-Board-production/X1 and N10/Z6 a bracket stands beside the motor: there cut the plate off 20.5 mm from the middle on that side, two M4 are enough')  # fmt: skip
    for y in (-EAR, EAR):
        for z in TAP:
            c.screw('M4', 16, (-PLATE, y, z), (1, 0, 0), [p, block])
    return p


def build(nominal=LONG):
    c = Cell()
    end = nominal + 70
    g = 'base'
    holes = []
    x = 35 + (25 if nominal == 150 else 50)
    while x < nominal + 35:
        for y in (-15, 15):
            holes += [rod('z', x, y, 2.75, -1, 3), rod('z', x, y, 4.75, 2.8, 9)]
        x += 100
    base = c.add('Base', g, box(0, end, -30, 30, 0, 8), 'bar', ST, cut=holes, note='drawn flat bar 60 x 8')
    c.hold(base, 'floor', 'screws M5 x 100 of the machine')
    x1 = nominal + 31
    for s, n in ((-1, 'left'), (1, 'right')):
        way(c, base, f'Way {n}', s, 47, x1)
    b = c.add('Motor block', g, box(0, 45, -30, 30, 8, 44.5), 'mill', AL,
              cut=[rod('x', 0, ZS, 14, -1, 33), rod('x', 0, ZS, 6.5, 32, 35), rod('x', 0, ZS, 8, 34, 46),
                   *(rod('x', y, ZS + CIRCLE, 1.65, -1, 11) for y in (-CIRCLE, CIRCLE)),
                   box(3, 31, 4, 11, 28, 46)],
              note='the two holes of 3.3 get M4, 10 deep, for the motor plate of a unit with a belt: circle of 40 like the bought unit, whose two lower ones would lie on the joint with the base. Slot from above: the key reaches both screws of the coupling')  # fmt: skip
    for x in (8, 37):
        for y in (-23, 23):
            c.screw('M5', 20, (x, y, 0), (0, 0, 1), [base, b], sink=5)
    flange(c, b)
    sc = c.add('Screw', g, [rod('x', 0, ZS, 4, 25, 44), rod('x', 0, ZS, 5, 44, x1 + 6), rod('x', 0, ZS, 4, x1 + 6, x1 + 16)],
               'grind', 'Cf53', note='hardened bar 10 h6. Thread, seats and end 8 h7 ground on the lathe cell')  # fmt: skip
    for x in (34, 39):
        p = c.buy('Screw bearing', g, rod('x', 0, ZS, 8, x, x + 5, 4), 'bearing 688')
        c.hold(p, b, 'pressed in')
        c.hold(sc, p, 'between shoulder and ring')
    q = c.buy('Ring', g, rod('x', 0, ZS, 6, 33.1, 33.9, 4), 'retaining ring 8')
    c.hold(q, sc, 'snapped into its groove')
    lid = c.add('Bearing lid', g, box(45, 47, -13.8, 13.8, 9, 37), 'sheet', AL, cut=rod('x', 0, ZS, 6, 44, 48))
    shim = c.add(
        'Shim', g, rod('x', 0, ZS, 8, 44, 45, 6.6), 'turn', AL, note='ground until the bearings run without play'
    )
    c.hold(shim, lid, 'pressed on the outer ring by the lid')
    for y, z in (
        (0, ZS - 11),
        (-11, ZS + 10),
        (11, ZS + 10),
    ):  # the lower head stands between two wheels, the upper ones enter the carriage
        c.screw('M3', 8, (47, y, z), (-1, 0, 0), [lid, b], sink=0)
    e = c.add('End block', g, box(x1, x1 + 18, -30, 30, 8, 44.5), 'mill', AL,
              cut=[rod('x', 0, ZS, 8, x1 + 5, x1 + 19), rod('x', 0, ZS, 5.6, x1 - 1, x1 + 6)])  # fmt: skip
    for y in (-22, 22):
        c.screw('M5', 20, (x1 + 9, y, 0), (0, 0, 1), [base, e], sink=5)
    p = c.buy('End bearing', g, rod('x', 0, ZS, 8, x1 + 6, x1 + 11, 4), 'bearing 688')
    c.hold(p, e, 'pressed in')
    c.hold(sc, p, 'between shoulder and ring')
    q = c.buy('End ring', g, rod('x', 0, ZS, 6, x1 + 11, x1 + 11.8, 4), 'retaining ring 8')
    c.hold(q, sc, 'snapped into its groove')
    # carriage
    g, m = 'carriage', FIRST + CAR / 2
    # Bored from the end at the motor, because nothing reaches a chamber that is closed at both ends
    cut = [rod('x', 0, ZS, 5.7, m - 36, m + 36), rod('x', 0, ZS, 8, m - 36, m + 14.5)]
    cut += [
        rod('x', d, ZS + 10, 3.5, m - 36, m - 32.5) for d in (-11, 11)
    ]  # for the heads of the bearing lid at the start of the travel
    cut += [rod('z', m + a, d, 2.1, 34, 45) for a in (-15, 15) for d in (-15, 15)]
    for a in (-XW, XW):
        cut += [rod('z', m + a, -YW, 2.5, 18, 32), rod('z', m + a, YW, 3.5, 18, 45), rod('z', m + a, YW, 6.5, 38, 45)]
    car = c.add('Carriage', g, [box(m - 35, m + 35, -22, 22, 18.6, 44.5), box(m - 14, m + 14, -13, 13, 11, 18.6)], 'mill', AL, cut=cut,
                note='upper side with four M5, 10 deep, 30 x 30 apart')  # fmt: skip
    nut = c.add('Nut', g, rod('x', 0, ZS, 8, m - 14.5, m + 14.5, 5.02), 'cast', 'plastic with PTFE',
                note='cast into the carriage round the screw, which is waxed')  # fmt: skip
    c.hold(nut, car, 'cast into two grooves')
    c.hold(nut, sc, 'runs on it')
    for a in (-XW, XW):
        for s in (-1, 1):
            wheel(c, car, m + a, s, s > 0)
    for a in (-1, 1):
        for s in (-1, 1):
            w = c.add('Wiper', g, box(m + a * 35, m + a * 38, *sorted((s * 14, s * 21.9)), 18.6, 24), 'buy', 'felt', item='', note='oiled felt')  # fmt: skip
            c.hold(w, car, 'glued')
    c.axis('Travel', 'carriage', 'base', 'slide', (1, 0, 0), (0, 0, 0), 0, nominal - 90, 0, 'M42', 5, speed=200, accel=1500)  # fmt: skip
    return c


def main():
    c = build()
    rows = c.save()
    head = ['motor', 'step', 'station', 'what', 'to', 'act', 'piece', 'by']
    steps = [('to the end block', 'Travel=210'), ('back to the motor', 'Travel=0')]
    write('data/moves.csv', [dict(zip(head, ['unit', k + 1, 'unit', what, to, '', '', ''])) for k, (what, to) in enumerate(steps)])  # fmt: skip
    write('data/pieces.csv', [], ['motor', 'piece', 'shape', 'kg'])
    write('data/around.csv', [], ['of', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1'])
    print(len(rows), 'parts,', len(c.screws), 'screws,', round(sum(float(r['kg']) for r in rows), 2), 'kg')


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes', 'moves', 'pieces', 'around')]  # fmt: skip
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the linear unit that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
