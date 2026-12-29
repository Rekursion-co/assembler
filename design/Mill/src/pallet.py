"""Draws a pallet of the mill cell with three of its bars. Writes the tables in pallet/data and weights.json for plan.py.
patterns.csv and details.csv are for the sheets that a workshop gets (design/src/cellsheets.py Mill/pallet).

python design/Mill/src/pallet.py. Sizes: inputs/pallet.csv. x along the pallet, y across it, both from its left front corner,
z from its top. A bar stands in the grooves of the pallet and is the stop for the row behind it. Its flat screws push
the row in front of it against the next bar, or against the fixed stop. The blanks are an example.
"""

import csv
import json
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod  # noqa: E402

kit.HOME = HOME / 'pallet'
AL, ST = 'EN AW-6082', 'C45'
with open(HOME / 'inputs/pallet.csv', encoding='utf8', newline='') as f:
    B = {r['name']: float(r['value']) for r in csv.DictReader(f)}
# an example: depth of each row, and its blanks as (left end, length, height, [clamps])
ROWS = (
    (60.0, ((20.0, 150.0, 25.0, [70, 130]), (190.0, 100.0, 12.0, [230]), (310.0, 172.0, 40.0, [350, 430]))),
    (45.0, ((20.0, 60.0, 45.0, [50]), (100.0, 60.0, 45.0, [130]), (180.0, 40.0, 30.0, [190]), (240.0, 240.0, 8.0, [270, 350, 450]))),
    (72.0, ((16.0, 300.0, 15.0, [70, 170, 250]), (335.0, 145.0, 50.0, [370, 450]))),
)  # fmt: skip
EDGE = (14.0, 7.8)  # the lips of the table lie on this lower edge
SINK, HEAD = 5.3, 9.0  # pocket for the head of an M5. A wider one would break into the pockets of the jaws
FREE, CORE = 5.5, 4.2  # holes for M5
EXTRA = 2.5  # a hole is this much deeper than its thread
LEFT = (B['long'] - B['bar_long']) / 2
M5_KG = 0.0039


def ribs(front, deep):
    """Middle of each rib under a bar: a groove stands 3 mm behind the front of every place, and every 4 mm from there."""
    return [v for v in grooves() if front - deep + 1 < v < front - 1]


def grooves():
    """Middle of each groove. The next one would cut the rear edge of the pallet open, and no bar can stand there."""
    n = int((B['wide'] - B['groove_first'] - 1.5) // B['raster']) + 1
    return [B['groove_first'] + B['raster'] * i for i in range(n)]


def last_row():
    """v of the hindmost place of a bar."""
    n = int((B['wide'] - B['bar_deep'] / 2 - B['hole_first_v'] + 1e-9) // B['raster'])
    return B['hole_first_v'] + B['raster'] * n


def threads():
    """Places of all threads for the bars. A column has one every `families` places, and the next column begins one place further back."""
    first, each, fam = B['hole_first_v'], B['raster'], int(B['families'])
    return [
        (B['hole_first_u'] + B['hole_each'] * i, first + each * k)
        for i in range(int(B['holes']))
        for k in range(i % fam, round((last_row() - first) / each) + 1, fam)
    ]


def patterns(front):
    """The rules behind the many equal pieces, for the sheets. front: stop face of the bar that is on them."""
    half, long, high, back = B['groove_wide'] / 2, B['long'], B['bar_high'], front - B['bar_deep']
    n, fam, each = int(B['holes']), int(B['families']), B['raster']
    down, thread = '0 0 -1', B['thread_mm']
    m5 = dict(screw='M5', dia=CORE, deep=thread + EXTRA, thread_mm=thread, way=down, z=0, nm=B['bar_Nm'])
    free = dict(screw='M5', dia=FREE, deep=high + B['rib_high'], head_dia=HEAD, head_deep=SINK, way=down, z=high)
    tap = f'threads M5-6H, {thread:g} long, drill {CORE:g}, {thread + EXTRA:g} deep, down from the top'
    hole = f'holes Ø{FREE:g} for screws M5, right through from the top, with a flat pocket Ø{HEAD:g} +0.2/0 for the head, {SINK:g} deep'
    rows = [
        dict(part='Pallet', id='P1', kind='groove', what='grooves for the ribs of the bars, from one lower edge to the other', x=EDGE[0], y=grooves()[0] - half, z=-B['groove_deep'],
             size=f"{long - 2 * EDGE[0]:g} {B['groove_wide']:g} {B['groove_deep']:g}", way=down, n=len(grooves()), step=f'0 {each:g} 0'),
        dict(part='Pallet', id='P2', kind='thread', what=f"{tap}, for the bars with screws M5x20 of class 12.9 and {B['bar_Nm']:g} Nm", x=B['hole_first_u'], y=B['hole_first_v'], **m5, n=n, step=f"{B['hole_each']:g} 0 0", m=n, step2=f'0 {fam * each:g} 0',
             families=fam, shift=f'0 {each:g} 0', until=f'y{last_row():g}'),
        dict(part='Pallet', id='P3', kind='thread', what=f"{tap}, for the front stop with the same screws", x=B['hole_first_u'], y=B['stop_deep'] / 2, **m5, n=int(B['stop_screws']), step=f"{2 * B['hole_each']:g} 0 0"),
        dict(part='Front stop', id='P1', kind='hole', what=hole, x=B['hole_first_u'], y=B['stop_deep'] / 2, **free, n=int(B['stop_screws']), step=f"{2 * B['hole_each']:g} 0 0"),
        dict(part='Bar', id='P1', kind='hole', what=hole, x=B['hole_first_u'], y=front - B['bar_deep'] / 2, **free, n=n, step=f"{B['hole_each']:g} 0 0"),
        dict(part='Bar', id='P2', kind='pocket', what='pockets for the jaws, from the back face, open above and below', x=B['clamp_first'] - B['pocket_wide'] / 2, y=back, z=-B['rib_high'],
             size=f"{B['pocket_wide']:g} {B['pocket_deep']:g} {high + B['rib_high']:g}", way='0 1 0', n=int(B['clamps']), step=f"{B['clamp_each']:g} 0 0"),
        dict(part='Bar', id='P3', kind='thread', what='threads M6-6H from the floor of each pocket right through to the stop face, drill 5', x=B['clamp_first'], y=back + B['pocket_deep'], z=B['screw_axis'],
             screw='M6', dia=5, deep=B['bar_deep'] - B['pocket_deep'], thread_mm=B['bar_deep'] - B['pocket_deep'], way='0 1 0', n=int(B['clamps']), step=f"{B['clamp_each']:g} 0 0"),
    ]  # fmt: skip
    head = 'part,id,kind,what,x,y,z,size,screw,dia,deep,thread_mm,head_dia,head_deep,nm,way,n,step,m,step2,families,shift,until'.split(',')  # fmt: skip
    text = lambda v: f'{v:g}' if isinstance(v, float) else v
    return [{k: text(r.get(k, '')) for k in head} for r in rows]


def details(front):
    """Sections at a larger scale: where they cut, and the window in the two other directions."""
    back = front - B['bar_deep']
    ends = f"{back - 2:g} {front + 2:g} {-B['rib_high'] - 1:g} {B['bar_high'] + 1:g}"
    rows = (
        ('Pallet', 'D1 grooves and threads of the first column', 'x40', '0 45 -25 2', 2),
        ('Pallet', 'D2 edge for the lips, between two grooves', 'y125', '0 34 -25 2', 2),
        ('Pallet', 'D3 the first columns from above', 'z-0.6', '0 125 0 45', 1.5),
        ('Front stop', 'D1 from above', f"z{B['bar_high'] - 1:g}", '20 110 -1 11', 2),
        ('Front stop', 'D2 through a screw', 'x40', f"-1 11 {-B['rib_high'] - 1:g} {B['bar_high'] + 1:g}", 6),
        ('Bar', 'D1 from above', f"z{B['bar_high'] - 1:g}", f'18 90 {back - 2:g} {front + 2:g}', 3),
        ('Bar', 'D2 through a clamp', f"x{B['clamp_first']:g}", ends, 6),
        ('Bar', 'D3 through a screw', f"x{B['hole_first_u']:g}", ends, 6),
    )
    return [dict(zip(('part', 'title', 'cut', 'window', 'scale'), r)) for r in rows]


def write(name, rows):
    with open(HOME / f'pallet/data/{name}.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def pallet(c):
    long, wide, high = B['long'], B['wide'], B['high']
    half = B['groove_wide'] / 2
    cut = [box(-1, EDGE[0], -1, wide + 1, -EDGE[1], 1), box(long - EDGE[0], long + 1, -1, wide + 1, -EDGE[1], 1), box(long / 2 - 131, long / 2 + 131, 6.7, 17.3, -high - 1, -high + 6)]  # fmt: skip
    cut += [box(EDGE[0], long - EDGE[0], v - half, v + half, -B['groove_deep'], 1) for v in grooves()]
    holes = len(threads()) + B['stop_screws']
    body = box(0, long, 0, wide, -high, 0)
    lo, hi = [0, 0, -high], [long, wide, 0]
    kg = (kit.volume(body) - sum(kit.volume(s, lo, hi) for s in cut) - holes * math.pi / 4 * CORE**2 * (B['thread_mm'] + EXTRA)) * 2.7e-6  # fmt: skip
    p = c.add(
        'Pallet',
        'base',
        body,
        'mill',
        AL,
        cut,
        kg=round(kg, 3),
        note=f'plate EN AW-6082-T651, stretched, so that it stays flat. The {holes:.0f} threads M5 stand in patterns.csv, not in the shapes',
    )
    c.hold(p, 'floor', 'lies on the table, its clamps hold it up against the lips')
    return p


def bar(c, name, deep, front, p):
    """The body of a stop or a bar whose stop face stands at y = front."""
    half = B['rib_wide'] / 2
    body = [box(LEFT, LEFT + B['bar_long'], front - deep, front, 0, B['bar_high'])]
    body += [box(LEFT, LEFT + B['bar_long'], v - half, v + half, -B['rib_high'], 0) for v in ribs(front, deep)]
    return body


def build():
    c = Cell()
    p = pallet(c)
    stop = c.add('Front stop', 'base', bar(c, 'stop', B['stop_deep'], B['stop_deep'], p), 'mill', ST, note='stays on the pallet')  # fmt: skip
    for i in range(int(B['stop_screws'])):
        x = B['hole_first_u'] + 2 * B['hole_each'] * i
        c.screw('M5', 20, (x, B['stop_deep'] / 2, B['bar_high']), (0, 0, -1), [stop, p], sink=SINK)
    at = B['stop_deep']
    for deep, blanks in ROWS:
        end = at + deep
        front = at + math.ceil((deep + B['bar_deep'] + B['play']) / B['raster']) * B['raster']
        back = front - B['bar_deep']
        out = back - end  # how far the jaws stand out
        for u, long, high, tight in blanks:
            board = c.add('Board', 'base', box(u + 2, u + long - 2, at, end - 5, 0, B['board']), 'sheet', 'POM-C')
            work = c.add('Blank', 'base', box(u, u + long, at, end, B['board'], B['board'] + high), 'mill', AL)
            c.hold(board, 'Pallet', 'lies on it')
            c.hold(work, board, 'pressed by the clamps against the bar in front of it')
        used = {t for q in blanks for t in q[3]}
        cut = []
        clamps = [B['clamp_first'] + B['clamp_each'] * i for i in range(int(B['clamps']))]
        for x in clamps:
            w = B['pocket_wide'] / 2
            cut.append(box(x - w, x + w, back - 1, back + B['pocket_deep'], -2, B['bar_high'] + 1))
            cut.append(rod('y', x, B['screw_axis'], 3.02, back, front + 1))
        b = c.add('Bar', 'base', bar(c, 'bar', B['bar_deep'], front, p), 'mill', ST, cut=cut)
        group = f'Jaws at {front:g}'
        for x in clamps:
            face = end if x in used else back
            w, z, tip = B['jaw_wide'] / 2, B['screw_axis'], face + B['jaw_deep'] - B['dog_mm']
            jaw = c.add('Jaw', group, box(x - w, x + w, face, face + B['jaw_deep'], 0.3, B['jaw_top']), 'mill', ST, cut=rod('y', x, z, 2.1, tip, face + 5))  # fmt: skip
            s = c.buy('Clamp screw', group, [rod('y', x, z, 2, tip, tip + 3), rod('y', x, z, 3, tip + 3, tip + B['screw_long'])], 'screw M6x12 with pin')  # fmt: skip
            c.hold(s, b, 'thread M6')
            c.hold(jaw, s, 'its pin turns in the jaw, a drop of silicone keeps it from falling off')
        # one turn of the key moves a jaw by the lead of M6
        c.axis(group, group, 'base', 'slide', (0, -1, 0), (0, 0, 0), 0, B['stroke'] - out, 0, 'none', 1.0, 'each jaw by itself, by hand', speed=2, accel=20)  # fmt: skip
        step = round((front - B['bar_deep'] / 2 - B['hole_first_v']) / B['raster']) % int(B['families'])
        for i in range(step, int(B['holes']), int(B['families'])):
            x = B['hole_first_u'] + B['hole_each'] * i
            c.screw('M5', 20, (x, front - B['bar_deep'] / 2, B['bar_high']), (0, 0, -1), [b, p], sink=SINK)
        print(f'{b}: stop face at {front:g}, jaws {out:g} mm out')
        at = front
    return c


if __name__ == '__main__':
    cell = build()
    cell.save()
    first = B['stop_deep'] + math.ceil((ROWS[0][0] + B['bar_deep'] + B['play']) / B['raster']) * B['raster']
    write('patterns', patterns(first))
    write('details', details(first))
    kg = {n: sum(p['kg'] for p in cell.parts if p['base'] in n) for n in (('Pallet', 'Front stop'), ('Bar', 'Jaw', 'Clamp screw'))}  # fmt: skip
    whole, bars = kg.values()
    # less what the holes for the screws M5 with their heads take out of a bar, 22 in each. The screws themselves count too
    holes = B['holes'] * math.pi / 4 * (FREE**2 * (B['bar_high'] - SINK) + HEAD**2 * SINK) * 7.85e-6
    out = dict(pallet=round(whole + B['stop_screws'] * M5_KG, 2), bar=round(bars / len(ROWS) - holes + 6 * M5_KG, 2))
    # another weight means another plan of all pallets and all times. The old one stays while it is on the safe side by a few grams
    f = HOME / 'pallet/data/weights.json'
    was = json.loads(f.read_text())
    out = {k: was[k] if 0 <= was[k] - v < 0.05 else v for k, v in out.items()}
    f.write_text(json.dumps(out) + '\n', encoding='utf8', newline='\n')
    print(len(cell.parts), 'parts |', out)
