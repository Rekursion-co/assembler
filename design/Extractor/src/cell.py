"""Draws the extractor: parts, screws and the wheel that turns. Writes the tables in data/.

python design/Extractor/src/cell.py [--check]. In mm: z up, the middle of the drum is x 0, y 0, the floor is z 0. The line needs two of
them. The one for chips stands as drawn. The one for fumes has the same fan on the same drum, but no filter, and
its outlet pipe goes outside.
"""

import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod, table, write  # noqa: E402

kit.HOME = HOME
kit.DENSITY.update({'EPDM': 1.2})
AL, ST = 'EN AW-6082', 'S275'
WHEEL = next(float(r['wheel_mm']) for r in kit.csv.DictReader(open(HOME.parent / 'Motors/inputs/fans.csv', encoding='utf8')) if r['duty'] == 'chips')  # fmt: skip
R = WHEEL / 2
WIDE = 0.21 * WHEEL  # of the wheel at its rim, see Motors/inputs/fast.csv
IN = R * 132.4 / 190  # inlet of the wheel, proportions of the measured fan
LID = 518.0  # upper side of the lid
TOP = 598.0  # lower side of the motor plate
D = 150.0  # half the width of the fan box


def drum(c):
    """Steel drum on three feet, inlet at the side, chips fall to the ground."""
    g = 'base'
    d = c.add('Drum', g, [rod('z', 0, 0, 190, 12, 508), box(-240, -186, -52, 52, 350, 454)], 'sheet', ST,
              cut=[rod('z', 0, 0, 188.5, 13.5, 509), rod('x', 0, 402, 50, -241, -180)],
              kg=9.6, note='steel drum of 60 litres with a pipe for a hose of 100 mm. The inlet meets the wall at a slant, so that the air turns round')  # fmt: skip
    for x, y in ((150, 0), (-75, 130), (-75, -130)):
        f = c.buy('Foot', g, rod('z', x, y, 20, 0, 12), 'rubber foot')
        c.hold(f, 'floor', 'stands on it')
        c.hold(d, f, 'M8 from inside')
    lid = c.add('Lid', g, rod('z', 0, 0, 196, 510, LID), 'mill', AL, cut=rod('z', 0, 0, 62, 509, LID + 1),
                note='carries fan and filter')  # fmt: skip
    seal = c.add('Lid seal', g, rod('z', 0, 0, 196, 508, 510, 180), 'buy', 'EPDM', item='seal')
    c.hold(seal, d, 'lies on the rim')
    c.hold(lid, d, 'clamping ring of the drum')
    return d, lid


def filter_(c, lid):
    g = 'base'
    f = c.buy('Filter cartridge', g, rod('z', 0, 0, 100, 190, 506, 66), 'filter cartridge')
    s = c.add('Filter seal', g, rod('z', 0, 0, 100, 506, 510, 66), 'buy', 'EPDM', item='seal')
    b = c.add('Filter plate', g, rod('z', 0, 0, 100, 187, 190), 'sheet', ST, note='closes the cartridge below')
    c.hold(f, b, 'pulled up by two rods M6')
    c.hold(s, f, 'glued')
    for x in (-118, 118):
        arm = c.add('Filter arm', g, box(min(x, x * 0.66), max(x, x * 0.66), -10, 10, 181, 187), 'bar', ST,
                    cut=rod('z', x, 0, 3.3, 180, 188))  # fmt: skip
        c.hold(b, arm, 'welded')
        r = c.add('Filter rod', g, rod('z', x, 0, 3, 170, 510), 'bar', ST, note='threaded rod M6 with a nut below')
        c.hold(r, lid, 'thread in the lid, 8 mm deep')
        c.hold(arm, r, 'nut under the arm')


def fan(c, lid):
    g = 'base'
    ring = c.add('Inlet ring', g, [rod('z', 0, 0, 75, LID, LID + 5), rod('z', 0, 0, IN - 1.5, LID + 5, LID + 17)], 'print', 'PETG',
                 cut=rod('z', 0, 0, IN - 4.5, LID - 1, LID + 18), note='rounded inside, reaches 5 mm into the wheel')  # fmt: skip
    for x, y in ((68, 0), (-68, 0), (0, 68), (0, -68)):
        c.screw('M4', 10, (x, y, LID + 5), (0, 0, -1), [ring, lid], sink=2.5)
    # four walls: angles below and above, the front wall is open for the outlet
    walls = [
        c.add(n, g, s, 'sheet', ST, cut=cut)
        for n, s, cut in (
            ('Box wall left', box(-D, -D + 2, -D, D, LID, TOP), []),
            ('Box wall back', box(-D + 2, D, D - 2, D, LID, TOP), []),
            ('Box wall front', box(-D + 2, D, -D, -D + 2, LID, TOP), []),
            ('Box wall outlet', box(D - 2, D, -D + 2, D - 2, LID, TOP), box(D - 3, D + 1, -122, 122, LID + 4, TOP - 4)),
        )
    ]
    for w in walls:
        c.hold(w, lid, 'four rivets on an angle, sealed')
    out = c.add('Outlet', g, [box(D, D + 60, -126, 126, LID, TOP), rod('x', 0, (LID + TOP) / 2, 75, D + 60, D + 110)], 'sheet', ST,
                cut=[box(D - 1, D + 58.5, -124.5, 124.5, LID + 1.5, TOP - 1.5), rod('x', 0, (LID + TOP) / 2, 73.5, D + 50, D + 111)],
                kg=1.1, note='from 244 x 72 mm to a pipe of 150 mm')  # fmt: skip
    c.hold(out, walls[3], 'eight rivets')
    p = c.add('Motor plate', g, box(-D, D, -D, D, TOP, TOP + 8), 'mill', AL, cut=rod('z', 0, 0, 11.02, TOP - 1, TOP + 9),
              note='bore 22 H8 for the pilot of the motor. The air of the wheel sweeps its lower side and cools motor, drive and supply')  # fmt: skip
    posts = []
    for x in (-128, 128):
        for y in (-134, 134):
            q = c.add('Post', g, rod('z', x, y, 8, LID, TOP), 'bar', AL)
            c.screw('M5', 20, (x, y, 510), (0, 0, 1), [lid, q], sink=5)
            c.screw('M5', 20, (x, y, TOP + 8), (0, 0, -1), [p, q], sink=5)
            posts.append(q)
    face = TOP + 8  # the front of the motor lies on the plate, its shaft points down
    end = face + float(kit.FRONT['M60F']['long'])
    low = face - float(kit.FRONT['M60F']['shaft_out'])
    m = c.motor('Fan motor', g, 'M60F', 'z', (0, 0), face, -1, shaft=0, hole=rod('z', 0, 0, 7.1, face - 1, end + 1))
    for x, y in kit.corners('M60F'):  # more than 6 mm in the cap would meet the winding
        c.screw('M4', 10, (x, y, TOP), (0, 0, 1), [p, m], sink=2.5)
    w0 = LID + 12  # lower rim of the wheel
    back = w0 + 14 + WIDE  # its disc
    s = c.buy(
        'Motor shaft',
        'Wheel',
        rod('z', 0, 0, 7, low, end - 2),
        'shaft of the motor',
        note='with a thread M5, 16 deep, in its end',
    )
    c.hold(s, m, 'two bearings')
    wheel = c.add(
        'Fan wheel', 'Wheel', [rod('z', 0, 0, R, back, back + 4), rod('z', 0, 0, 14, low - 1, back + 9), rod('z', 0, 0, R, w0 + 11, w0 + 14, IN), rod('z', 0, 0, IN + 3, w0, w0 + 11, IN),
        *(b for k in range(7) for b in blade(k, w0 + 14, back))], 'mill', AL, cut=rod('z', 0, 0, 7.02, w0, back + 10), kg=0.42,
        note='disc, seven blades and hub milled from one block, cover ring riveted on the blades. Balanced to G6.3')  # fmt: skip
    c.hold(wheel, s, 'clamped with a washer and a screw M5 in the end of the shaft')
    c.axis(
        'Wheel', 'Wheel', 'base', 'turn', (0, 0, 1), (0, 0, 0), 0, 360, 0, 'M60F', 360, 'fan', speed=54000, accel=9000
    )
    d = c.buy('Drive', g, box(-33, 33, 60, 110, TOP + 8, TOP + 24), 'drive 48 V 40 A')
    u = c.buy('Supply', g, box(-118.5, 118.5, -141, -41, TOP + 8, TOP + 49), 'supply 48 V 750 W')
    for q, how in ((d, 'four M3, heat paste'), (u, 'four M4, heat paste')):
        c.hold(q, p, how)
    k = c.add('Cover', g, [box(-D + 1, D - 1, -D + 1, D - 1, TOP + 8, TOP + 96)], 'sheet', ST, cut=box(-D + 2.5, D - 2.5, -D + 2.5, D - 2.5, TOP + 7, TOP + 94.5), note='earthed, with slots, against touching the motor')  # fmt: skip
    c.hold(k, p, 'four M4 at the sides')
    sw = c.buy('Pressure switch', g, box(D - 58, D - 22, 40, 90, TOP + 8, TOP + 40), 'pressure switch')
    c.hold(sw, p, 'two M3. It tells the line that the fan runs')


def blade(k, low, high):
    """One blade that leans back, as a row of small round bars for the drawing: 2.5 mm thick, 40 degrees at the rim."""
    out, n = [], 9
    r0, r1 = IN + 2, R - 1.3
    a = 2 * math.pi * k / 7
    for i in range(n + 1):
        r = r0 + (r1 - r0) * i / n
        out.append(rod('z', r * math.cos(a), r * math.sin(a), 1.25, low, high))
        a -= (r1 - r0) / n / r / math.tan(math.radians(25 + 15 * i / n))
    return out


def build():
    c = Cell()
    _, lid = drum(c)
    filter_(c, lid)
    fan(c, lid)
    return c


def main():
    cell = build()
    rows = cell.save()
    head = ['motor', 'step', 'station', 'what', 'to', 'act', 'piece', 'by']
    write('data/moves.csv', [dict(zip(head, ['fan', 1, 'fan', 'one turn of the wheel', 'Wheel=360', '', '', '']))])
    write('data/pieces.csv', [], ['motor', 'piece', 'shape', 'kg'])
    write('data/around.csv', [], ['of', 'x0', 'y0', 'z0', 'x1', 'y1', 'z1'])
    print(
        f'{len(rows)} parts, {len(cell.screws)} screws, {sum(float(r["kg"]) for r in rows):.1f} kg, US${sum(float(r["usd"] or 0) for r in rows):,.0f} bought or own motors'
    )


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [
        HOME / 'data' / f'{n}.csv' for n in ('parts', 'shapes', 'screws', 'held', 'axes', 'moves', 'pieces', 'around')
    ]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the extractor that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
