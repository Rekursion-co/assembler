"""Draws the tray lift: parts, screws and axes. Writes data/parts.csv, shapes.csv, screws.csv, held.csv and axes.csv.

python design/Lift/src/cell.py [--check]. World of the factory in mm, z up. The lift stands outside the guard and brings
a tray from the height of the hands up to a cell high in the line, so nobody opens the line or climbs with a load.
inputs/places.csv says where it stands and how long and heavy its tray is. Another row there draws another lift, in front or at the right end. In the drawing of a lift u runs from the inner end of the
tray away from the line, v across, w up.
"""

import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, Place, table, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'plywood': 0.65, 'bronze': 8.8})
AL, ST, POM, PLY = 'EN AW-6082', 'S275', 'POM-C', 'plywood'

GUARD = {'front': -92.0, 'right end': 6092.0}  # where the inner end of a tray stands: 11 mm outside the guard
LOW = 900.0  # underside of the tray at the bottom
STRIP = 130.0  # middle of the strips on which a tray slides
MAST = (215.0, 295.0)  # v of the mast
WALL = 9.0  # thickness of the plywood


def place(r):
    """Drawing of one lift in the world."""
    at, mid = GUARD[r['side']], float(r['middle_mm'])
    return Place((mid, at, 0), '-y', '+x', '+z') if r['side'] == 'front' else Place((at, mid, 0), '+x', '+y', '+z')


def lift(c, r):
    p, n = place(r), r['place']
    long, up = float(r['tray_long_mm']), float(r['tray_up_mm'])
    g, m = 'base', n
    mid = long / 2  # the mast stands beside the middle of the tray
    v0, v1 = MAST
    name = lambda s: f'{n} {s}'
    add = lambda s, group, shapes, make, mat, **k: c.add(name(s), group, shapes, make, mat, **k)
    buy = lambda s, group, shapes, item, **k: c.buy(name(s), group, shapes, item, **k)
    top = up + 40.0  # of the mast
    # mast with foot and head
    foot = add(
        'foot',
        g,
        p.box(mid - 150, mid + 150, v0 - 110, v1 + 110, 0, 10),
        'laser',
        ST,
        cut=[p.rod('w', mid + a, b, 5.5, -1, 11) for a in (-125, 125) for b in (v0 - 85, v1 + 85)],
    )
    mast = add('mast', g, p.box(mid - 40, mid + 40, v0, v1, 10, top), 'bar', ST, cut=[p.box(mid - 37, mid + 37, v0 + 3, v1 - 3, 9, top + 1)], note='tube 80 x 80 x 3')  # fmt: skip
    c.hold(mast, foot, 'welded all round')
    for a in (-125, 125):
        for b in (v0 - 85, v1 + 85):
            k = buy('anchor', g, p.rod('w', mid + a, b, 5, 0, 26), 'stud anchor')
            c.hold(k, 'floor', 'set in the slab')
    c.hold(foot, k, 'nuts of the anchors')
    # slide: four plates round the mast, POM shoes between
    z0, z1 = LOW - 350.0, LOW - 10.0
    front = add('slide front', m, p.box(mid - 60, mid + 60, v0 - 14, v0 - 4, z0, z1), 'mill', AL)
    back = add('slide back', m, p.box(mid - 60, mid + 60, v1 + 4, v1 + 14, z0, z1), 'mill', AL)
    for s, t in ((-1, 'left'), (1, 'right')):
        a, b = sorted((mid + s * 44, mid + s * 60))
        q = add(f'slide {t}', m, p.box(a, b, v0 - 4, v1 + 4, z0, z1), 'mill', AL)
        for w in (z0 + 25, (z0 + z1) / 2, z1 - 25):
            for plate, side, way in ((front, v0 - 14, 1), (back, v1 + 14, -1)):
                c.screw('M5', 25, p.point(mid + s * 52, side, w), [way * x for x in p.way('v')], [plate, q], sink=5)
        for w in (z0 + 35, z1 - 35):  # shoes at the sides
            a, b = sorted((mid + s * 40.1, mid + s * 44))
            k = add('shoe', m, p.box(a, b, (v0 + v1) / 2 - 25, (v0 + v1) / 2 + 25, w - 25, w + 25), 'mill', POM)
            c.hold(k, q, 'sunk pins and glue')
            c.hold(k, mast, 'slides on it')
    for w in (z0 + 35, z1 - 35):  # shoes that take the load of the arm
        for plate, a, b in ((front, v0 - 4, v0 - 0.1), (back, v1 + 0.1, v1 + 4)):
            k = add('shoe', m, p.box(mid - 25, mid + 25, a, b, w - 25, w + 25), 'mill', POM)
            c.hold(k, plate, 'sunk pins and glue')
    # platform: a bar along the tray, arms under it, two strips
    x0, x1 = 6.0, long - 6.0
    beam = add('beam', m, p.box(x0, x1, v0 - 54, v0 - 14, LOW - 60, LOW - 20), 'bar', AL, cut=[p.box(x0 - 1, x1 + 1, v0 - 51, v0 - 17, LOW - 57, LOW - 23)], note='tube 40 x 40 x 3')  # fmt: skip
    c.hold(beam, front, 'welded, then the strips are milled level')
    n_arms = 4 if long > 500 else 2
    for i in range(n_arms):
        u = x0 + 30 + (x1 - x0 - 60) * i / (n_arms - 1)
        a = add('arm', m, p.box(u - 20, u + 20, -150, v0 - 54, LOW - 40, LOW - 10), 'bar', AL, cut=[p.box(u - 17, u + 17, -151, v0 - 53, LOW - 37, LOW - 13)], note='tube 40 x 30 x 3')  # fmt: skip
        c.hold(a, beam, 'welded')
        for s in (-1, 1):
            if i == 0:
                k = add('strip', m, p.box(-1.0 + 0.0, x1, s * STRIP - 5, s * STRIP + 5, LOW - 10, LOW), 'mill', POM)
                c.hold(k, a, 'screws from below')
    # stops: the tray cannot slide off by itself, the puller of the cell lifts it over a ball
    for s in (-1, 1):
        k = add('side guide', m, p.box(x0, x1, s * 152, s * 156, LOW - 10, LOW + 22), 'sheet', ST)
        c.hold(k, a, 'welded to the ends of the arms' if s < 0 else 'screwed on the arms')
    k = add('ball stop', m, p.box(long - 40, long - 20, -10, 10, LOW - 10, LOW - 1), 'mill', POM, note='sprung ball, holds the tray with 15 N')  # fmt: skip
    c.hold(k, a, 'two screws from below')
    # screw behind the mast. It hangs in the upper bearing, so the load pulls it straight
    vs = v1 + 44.0
    lo, hi = 330.0, top - 26.0
    rod = buy('screw', g, p.rod('w', mid, vs, 8, lo - 22, hi + 20), 'threaded rod M16', kg=round((hi - lo + 42) * 0.00128, 2))  # fmt: skip
    head = add('head', g, p.box(mid - 40, mid + 40, v0, vs + 26, top, top + 12), 'mill', ST)
    c.hold(head, mast, 'welded')
    block = add('head block', g, p.box(mid - 26, mid + 26, vs - 24, vs + 26, top - 26, top), 'mill', AL, cut=[p.rod('w', mid, vs, 14, top - 27, top + 1)])  # fmt: skip
    for a in (-19, 19):
        for b in (-17, 19):
            c.screw('M5', 25, p.point(mid + a, vs + b, top + 12), [-x for x in p.way('w')], [head, block], sink=5)
    for i in range(2):
        b = buy('head bearing', g, p.rod('w', mid, vs, 14, top - 24 + 8.5 * i, top - 16 + 8.5 * i, 8), 'bearing 7001 pair')  # fmt: skip
        c.hold(b, block, 'pressed in')
    c.hold(rod, b, 'nut on the turned end')
    shelf = add('motor bracket', g, [p.box(mid - 32, mid + 32, v1, vs + 30, 268, 276)], 'mill', ST, cut=[p.rod('w', mid, vs, 19.2, 267, 277)])  # fmt: skip
    c.hold(shelf, mast, 'welded')
    motor = buy('motor', g, [p.box(mid - 28.2, mid + 28.2, vs - 28.2, vs + 28.2, 157, 268), p.rod('w', mid, vs, 4, 268, 290)], 'M57B')  # fmt: skip
    c.hold(motor, shelf, 'four M5')
    q = buy('coupling', g, p.rod('w', mid, vs, 12.5, 280, 306, 6.05), 'coupling')
    c.hold(q, motor, 'clamped on the shaft, turned end 12 mm of the screw in the other half')
    # nut and catch nut in a housing on the slide
    zn = (z0 + z1) / 2
    house = add('nut housing', m, p.box(mid - 28, mid + 28, v1 + 14, vs + 24, zn - 40, zn + 40), 'mill', AL, cut=[p.rod('w', mid, vs, 14.05, zn - 41, zn + 41)])  # fmt: skip
    for a in (-20, 20):
        for b in (-28, 28):
            c.screw('M5', 25, p.point(mid + a, v1 + 4, zn + b), p.way('v'), [back, house], sink=2)
    nut = buy('nut', m, p.rod('w', mid, vs, 14, zn + 14, zn + 38, 8.0), 'bronze nut M16')
    c.hold(nut, house, 'rests on a shoulder ring, a pin keeps it from turning')
    catch = buy('catch nut', m, p.rod('w', mid, vs, 14, zn - 6, zn + 10, 8.0), 'catch nut M16', note='4 mm under the bronze nut. A metal switch sees when the gap gets smaller than 2.5 mm')  # fmt: skip
    c.hold(catch, house, 'pin in a slot')
    k = buy('gap switch', m, p.box(mid + 28, mid + 46, vs - 9, vs + 9, zn + 4, zn + 24), 'metal switch I1')
    c.hold(k, house, 'two M3')
    k = buy('low switch', g, p.box(mid + 60, mid + 78, v1 + 22, v1 + 40, z0 - 40, z0 - 20), 'metal switch I1')
    c.hold(k, mast, 'bracket')
    # shaft: four posts, plywood all round, door for the tray at the outer end
    a0, a1, b0, b1, zt = -10.0, long + 40.0, -200.0, vs + 60.0, up + 130.0
    posts = []
    for u in (a0 + 1.5, a1 - WALL - 25):
        for v in (b0 + WALL, b1 - WALL - 25):
            k = add('post', g, p.box(u, u + 25, v, v + 25, 0, zt), 'bar', ST, cut=[p.box(u + 2.5, u + 22.5, v + 2.5, v + 22.5, -1, zt + 1)], note='tube 25 x 25 x 2.5')  # fmt: skip
            c.hold(k, 'floor', 'foot plate with one anchor')
            posts.append(k)
    high = float(r['tray_high_mm'])
    gate = p.box(a1 - WALL - 1, a1 + 1, -165, 165, LOW - 40, LOW + high + 90)
    for s, b, cut in (
        ('wall out', p.box(a1 - WALL, a1, b0, b1, 30, zt), [gate]),
        ('wall left', p.box(a0, a1 - WALL, b0, b0 + WALL, 30, zt), []),
        ('wall right', p.box(a0, a1 - WALL, b1 - WALL, b1, 30, zt), []),
        ('roof', p.box(a0, a1, b0, b1, zt, zt + WALL), []),
    ):  # fmt: skip
        k = add(s, g, b, 'sheet', PLY, cut=cut)
        c.hold(k, posts[0] if s != 'wall out' else posts[2], 'M6 rivet nuts every 250 mm')
    if zt > 2200:  # the guard is the inner wall. Above it a sheet closes the shaft
        k = add('wall in', g, p.box(a0, a0 + 1.5, b0 + WALL, b1 - WALL, 2170, zt), 'sheet', ST, cut=[p.box(a0 - 1, a0 + 2, -160, 160, up - 32, up + high + 12)])  # fmt: skip
        c.hold(k, posts[0], 'rivets')
    door = add('door', g, p.box(a1 - WALL, a1, -164, 164, LOW - 39, LOW + high + 89), 'sheet', 'polycarbonate')
    c.hold(door, posts[2], 'hinge below, opens down to a table for the tray')
    k = buy('door lock', g, p.box(a1 - WALL - 34, a1 - WALL, 166, 200, LOW + 40, LOW + high + 40), 'door lock')
    c.hold(k, posts[3], 'two M5')
    k = buy('control box', g, p.box(a1 - 160, a1 - 60, b1 - WALL - 95, b1 - WALL - 5, 60, 160) if long > 500 else p.box(a1 - 130, a1 - 40, b1 - WALL - 95, b1 - WALL - 5, 60, 160), 'control box small')  # fmt: skip
    c.hold(k, posts[3], 'two M5')
    c.axis(n, m, g, 'slide', (0, 0, 1), (0, 0, 0), 0, up - LOW, 0, 'M57B', 2, 'brings the tray up, catch nut under the nut', speed=10, accel=50, brake=True, eff=0.19)  # fmt: skip
    return p


def build():
    c = Cell()
    for r in table('inputs/places.csv'):
        lift(c, r)
    return c


def main():
    c = build()
    rows = c.save()
    (HOME / 'data/on_shelf.csv').unlink(missing_ok=True)  # they stand on the floor
    for r in table('inputs/places.csv'):
        own = [q for q in rows if q['name'].startswith(r['place'])]
        print(f"{r['place']}: {len(own)} parts, {sum(q['kg'] for q in own):.0f} kg, US${sum(float(q['usd'] or 0) for q in own):.0f} bought or own motors")  # fmt: skip
    print(f'{len(rows)} parts, {len(c.screws)} screws, {len(c.axes)} axes')


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the lift that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
