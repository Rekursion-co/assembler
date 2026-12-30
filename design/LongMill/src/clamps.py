"""Draws what holds a blank on the bed of the long mill: strips, second strip, blocks with two jaws and fingers. Writes the tables in bed/data.

python design/LongMill/src/clamps.py [--check | --test]. Sizes: inputs/bed.csv. patterns.csv and details.csv are for the sheets that a workshop gets (design/src/cellsheets.py LongMill/bed).
x across the bed from the left end of the strips, y along the bed from the middle of a strip, z from the top of a strip. The blanks are an example.
A groove stands every 8 mm and a thread halfway between two of them, 4 mm from both ends of a strip. So the row goes on over the joint of two strips, and every place has its thread.
--check also asks for each clamp of data/bed_clamps.csv whether both of its screws find a thread.
"""

import csv
import importlib.util
import json
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent / 'Motors/src'))
import kit  # noqa: E402
from kit import Cell, box, rod  # noqa: E402

kit.HOME = HOME / 'bed'
AL, ST = 'EN AW-6082', 'C45'


def sizes(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return {r['name']: float(r['value']) for r in csv.DictReader(f)}


S = sizes(HOME / 'inputs/bed.csv')
B = sizes(HOME.parent / 'Mill/inputs/pallet.csv')  # jaws, pockets, threads and ribs are those of the bars of a pallet
LONG, WIDE, HIGH, EACH = S['strip_long'], S['strip_wide'], S['strip_high'], S['raster']
FREE, CORE, SINK, HEAD, EXTRA = 5.5, 4.2, 5.3, 9.0, 2.5  # as in Mill/src/pallet.py
THREAD, ROW = B['thread_mm'], S['screw_at']
HALF = S['groove_wide'] / 2
BOLTS = {'left': (80.0, 200.0, 320.0), 'right': (40.0, 160.0, 280.0)}  # screws M8 of the strips, src/machine.py
PINS = (20.0, 340.0)
THROUGH = tuple(
    v for a in (S['riser_in'], S['riser_next']) for v in (a, LONG - a)
)  # screws that hold a second strip on the first, on its middle line
START = S['start']  # the left side of the first blank
SCREW = EACH * 1.5  # from the stop face of a block back to its two screws
RIBS = (EACH, 2 * EACH)  # and to its two ribs
NEAR, OUT = 4.0, 12.0  # from the edge of a plate to the screws of a finger, wherever the threads stand
HEEL = 25.0
EDGE, THIN = 296.0, 3.0  # the plate under the two fingers of the example
LIP, REAR = S['finger_lip'], S['finger_out']


def strip(c, name, x0, y, z, bolts, riser=False):
    """One half of a strip. z: its top."""
    a, b, high = x0 + 0.1, x0 + LONG - 0.1, S['riser_high'] if riser else HIGH
    body = [box(a, b, y - WIDE / 2, y + WIDE / 2, z - high, z)]
    cut = [box(x0 + EACH * i - HALF, x0 + EACH * i + HALF, y - WIDE / 2 - 1, y + WIDE / 2 + 1, z - S['groove_deep'], z + 1) for i in range(int(LONG / EACH) + 1)]  # fmt: skip
    cut += [rod('z', x0 + x, y, 2.5, z - high - 1, z + 1) for x in (PINS if not riser else ())]
    if riser:
        w = S['rib_wide'] / 2
        body += [box(x0 + x - w, x0 + x + w, y - WIDE / 2, y + WIDE / 2, z - high - S['rib_high'], z - high) for x in (32.0, 328.0)]  # fmt: skip
        note = 'its two ribs stand in grooves of the first strip'
    else:
        note = 'plate EN AW-6082-T651. Two pins of 5 mm bring it back to its place'
    holes = 2 * int(LONG / EACH) * math.pi / 4 * CORE**2 * (THREAD + EXTRA)
    kg = (sum(kit.volume(s) for s in body) - sum(kit.volume(s, [a, y - WIDE / 2, z - high], [b, y + WIDE / 2, z]) for s in cut) - holes) * 2.7e-6  # fmt: skip
    q = c.add(name, 'base', body, 'mill', AL, cut, kg=round(kg, 3), note=note + '. The threads M5 stand in patterns.csv, not in the shapes')  # fmt: skip
    if riser:
        for x in THROUGH:
            c.screw('M5', 25, (x0 + x, y, z), (0, 0, -1), [q, riser], sink=high - 11.7)
    else:
        c.hold(q, 'floor', 'lies on the table of the long mill, its screws and pins stand on the list of the mill')
    return q


def block(c, name, face, y, z, strips, out, used):
    """A block whose stop face stands at x = face. out: how far its jaws stand out behind it."""
    back = face - S['block_deep']
    w, high = S['rib_wide'] / 2, S['block_high']
    body = [box(back, face, y - S['block_wide'] / 2, y + S['block_wide'] / 2, z, z + high)]
    body += [box(face - r - w, face - r + w, y - S['block_wide'] / 2, y + S['block_wide'] / 2, z - S['rib_high'], z) for r in RIBS]  # fmt: skip
    cut = []
    for v in (-S['jaw_at'], S['jaw_at']):
        cut.append(box(back - 1, back + B['pocket_deep'], y + v - B['pocket_wide'] / 2, y + v + B['pocket_wide'] / 2, z - 2, z + high + 1))  # fmt: skip
        cut.append(rod('x', y + v, z + B['screw_axis'], 3.02, back, face + 1))
    b = c.add(name, 'base', body, 'mill', ST, cut=cut)
    on = next(q for x0, q in reversed(strips) if face - SCREW > x0)
    for v in (-ROW, ROW):
        c.screw('M5', 20, (face - SCREW, y + v, z + high), (0, 0, -1), [b, on], sink=SINK)
    group = f'Jaws of {name}'
    for v in (-S['jaw_at'], S['jaw_at']):
        front = back - (out if used else 0)
        w, t, tip = S['jaw_wide'] / 2, z + B['screw_axis'], front + B['jaw_deep'] - B['dog_mm']
        jaw = c.add('Jaw', group, box(front, front + B['jaw_deep'], y + v - w, y + v + w, z + 0.3, z + B['jaw_top']), 'mill', ST, cut=rod('x', y + v, t, 2.1, tip, front + 5))  # fmt: skip
        s = c.buy('Clamp screw', group, [rod('x', y + v, t, 2, tip, tip + 3), rod('x', y + v, t, 3, tip + 3, tip + S['flat_screw'])], 'screw M6x16 with pin')  # fmt: skip
        c.hold(s, b, 'thread M6')
        c.hold(jaw, s, 'its pin turns in the jaw, a drop of silicone keeps it from falling off')
    c.axis(group, group, 'base', 'slide', (-1, 0, 0), (0, 0, 0), 0, S['stroke'] - (out if used else 0), 0, 'none', 1.0, 'each jaw by itself, by hand', speed=2, accel=20)  # fmt: skip
    return b


def finger(c, name, edge, side, y, z, thick, strips):
    """Presses on the edge of a thin plate. side: -1 when it stands left of the plate. Two screws press it down between the plate and its heel."""
    low = z + S['board'] + thick
    at = lambda a, b, u, v, lo, hi: box(*sorted((edge + side * a, edge + side * b)), y + u, y + v, lo, hi)
    step = 1 + S['finger_step']
    body = [at(step, REAR, -WIDE / 2, WIDE / 2, low, low + S['finger_high']), at(1, step, S['finger_step'] - WIDE / 2, WIDE / 2 - S['finger_step'], low, low + S['finger_high']), at(-LIP, 1, -S['finger_wide'] / 2, S['finger_wide'] / 2, low, low + S['finger_high'])]  # fmt: skip
    cut = []
    for v in (-ROW, ROW):
        cut.append(at(NEAR - FREE / 2, OUT + FREE / 2, v - FREE / 2, v + FREE / 2, low - 1, low + 11))
        cut.append(at(NEAR - 4.7, OUT + 4.7, v - 4.7, v + 4.7, low + S['finger_high'] - SINK, low + 11))
    cut.append(rod('z', edge + side * HEEL, y, 4.02, low - 1, low + 11))
    q = c.add(name, 'base', body, 'mill', ST, cut=cut, note='the ends of both slots are round, 2 mm of radius in the two cut corners')
    h = c.buy('Heel screw', 'base', rod('z', edge + side * HEEL, y, 4, z, z + 16), 'screw M8x16 flat')
    c.hold(h, q, 'thread M8. Turn it until the finger lies level on the plate')
    c.hold(q, next(n for x0, n in reversed(strips) if edge + side * 8 > x0), 'two screws M5 x 25 of 12.9 through its slots, thread M5 of the strip, 4 Nm. M5 x 30 for plates of more than 5 mm')  # fmt: skip
    return q


def patterns(block_at, finger_at):
    """The rules behind the many equal pieces, for the sheets."""
    each, n = EACH, int(LONG / EACH)
    down = '0 0 -1'
    m5 = dict(kind='thread', screw='M5', dia=CORE, deep=THREAD + EXTRA, thread_mm=THREAD, way=down, z=0, nm=B['bar_Nm'])
    tap = f'threads M5-6H, {THREAD:g} long, drill {CORE:g}, {THREAD + EXTRA:g} deep, down from the top, for screws M5x20 of class 12.9 and {B["bar_Nm"]:g} Nm'  # fmt: skip
    rows = []
    for name, x0 in (('Strip left', 0.0), ('Strip right', LONG)):
        rows += [
            dict(part=name, id='P1', kind='groove', what='grooves across the strip, for the ribs of blocks and second strips. Both ends of the strip have half a groove', x=x0 + each - HALF, y=-WIDE / 2, z=-S['groove_deep'],
                 size=f"{S['groove_wide']:g} {WIDE:g} {S['groove_deep']:g}", way=down, n=n - 1, step=f'{each:g} 0 0'),
            dict(part=name, id='P2', what=tap, x=x0 + each / 2, y=-ROW, **m5, n=n, step=f'{each:g} 0 0', m=2, step2=f'0 {2 * ROW:g} 0'),
            dict(part=name, id='P3', kind='hole', what='holes Ø9 for screws M8, right through from the top, with a flat pocket Ø15 for the head, 8.5 deep', x=x0 + BOLTS[name[6:]][0], y=0, z=0,
                 screw='M8', dia=9, deep=HIGH, head_dia=15, head_deep=8.5, way=down, n=3, step='120 0 0'),
            dict(part=name, id='P4', what=tap.replace('M5x20', 'M5x25') + '. They hold a second strip', x=x0 + THROUGH[0], y=0, **m5, n=2, step=f'{THROUGH[2] - THROUGH[0]:g} 0 0'),
            dict(part=name, id='P5', what=tap.replace('M5x20', 'M5x25') + '. The same two from the other end', x=x0 + THROUGH[3], y=0, **m5, n=2, step=f'{THROUGH[1] - THROUGH[3]:g} 0 0'),
        ]  # fmt: skip
    z = S['riser_high']
    m5['z'] = z
    rows += [
        dict(part='Second strip', id='P1', kind='groove', what='grooves across the strip, as in the first strips. Both ends have half a groove', x=LONG + each - HALF, y=-WIDE / 2, z=z - S['groove_deep'],
             size=f"{S['groove_wide']:g} {WIDE:g} {S['groove_deep']:g}", way=down, n=n - 1, step=f'{each:g} 0 0'),
        dict(part='Second strip', id='P2', what=tap, x=LONG + each / 2, y=-ROW, **m5, n=n, step=f'{each:g} 0 0', m=2, step2=f'0 {2 * ROW:g} 0'),
        dict(part='Block', id='P1', kind='hole', what=f'holes Ø{FREE:g} for screws M5, right through from the top, with a flat pocket Ø{HEAD:g} +0.2/0 for the head, {SINK:g} deep', x=block_at - SCREW, y=-ROW, z=S['block_high'],
             screw='M5', dia=FREE, deep=S['block_high'] + S['rib_high'], head_dia=HEAD, head_deep=SINK, way=down, n=2, step=f'0 {2 * ROW:g} 0'),
        dict(part='Block', id='P2', kind='pocket', what='pockets for the jaws, from the back face, open above and below', x=block_at - S['block_deep'], y=-S['jaw_at'] - B['pocket_wide'] / 2, z=-S['rib_high'],
             size=f"{B['pocket_deep']:g} {B['pocket_wide']:g} {S['block_high'] + S['rib_high']:g}", way='1 0 0', n=2, step=f"0 {2 * S['jaw_at']:g} 0"),
        dict(part='Block', id='P3', kind='thread', what='threads M6-6H from the floor of each pocket right through to the stop face, drill 5', x=block_at - S['block_deep'] + B['pocket_deep'], y=-S['jaw_at'], z=B['screw_axis'],
             screw='M6', dia=5, deep=S['block_deep'] - B['pocket_deep'], thread_mm=S['block_deep'] - B['pocket_deep'], way='1 0 0', n=2, step=f"0 {2 * S['jaw_at']:g} 0"),
        dict(part='Finger', id='P1', kind='thread', what='thread M8-6H right through, drill 6.8, for the screw at the heel', x=finger_at - HEEL, y=0, z=S['board'] + THIN + S['finger_high'],
             screw='M8', dia=6.8, deep=S['finger_high'], thread_mm=S['finger_high'], way=down, n=1, step='0 0 0'),
    ]  # fmt: skip
    head = 'part,id,kind,what,x,y,z,size,screw,dia,deep,thread_mm,head_dia,head_deep,nm,way,n,step,m,step2,families,shift,until'.split(',')  # fmt: skip
    text = lambda v: f'{v:g}' if isinstance(v, float) else v
    return [{k: text(r.get(k, '')) for k in head} for r in rows]


def details(face):
    """Sections at a larger scale: where they cut, and the window in the two other directions."""
    back, top = face - S['block_deep'], S['block_high']
    rows = (
        ('Strip left', 'D1 grooves and threads, cut through a row of threads', f'y{-ROW:g}', '0 45 -21 2', 2),
        ('Strip left', 'D2 the first places from above', 'z-0.6', '0 90 -28 28', 1.5),
        ('Block', 'D1 from above', f'z{top - 1:g}', f'{back - 2:g} {face + 2:g} -28 28', 1),
        ('Block', 'D2 through a clamp', f"y{S['jaw_at']:g}", f'{back - 2:g} {face + 2:g} -2 13', 3),
        ('Block', 'D3 through a screw', f'y{ROW:g}', f'{back - 2:g} {face + 2:g} -2 13', 3),
    )
    return [dict(zip(('part', 'title', 'cut', 'window', 'scale'), r)) for r in rows]


def build():
    """The strips with an example on them: two blanks between three blocks, a thin plate below two fingers, and a second strip."""
    c = Cell()
    pair = [(0.0, strip(c, 'Strip left', 0.0, 0.0, 0.0, BOLTS['left'])), (LONG, strip(c, 'Strip right', LONG, 0.0, 0.0, BOLTS['right']))]  # fmt: skip
    face = 40.0  # further left than on the bed, so that one strip shows it all
    first = block(c, 'Block', face, 0.0, 0.0, pair, 0.0, False)
    for wide, high in ((100.0, 25.0), (80.0, 12.0)):
        after = face + math.ceil((wide + S['play'] + S['block_deep']) / EACH - 1e-9) * EACH
        out = after - S['block_deep'] - (face + wide)
        board = c.add('Board', 'base', box(face + 2, face + wide - 5, -WIDE / 2, WIDE / 2, 0, S['board']), 'sheet', 'POM-C')  # fmt: skip
        work = c.add('Blank', 'base', box(face, face + wide, -90, 90, S['board'], S['board'] + high), 'mill', AL)
        c.hold(board, 'Strip left', 'lies on it')
        c.hold(work, board, 'pressed by the jaws against the block beside it')
        block(c, 'Block', after, 0.0, 0.0, pair, out, True)
        face = after
    edge, wide, thick = EDGE, 32.0, THIN
    board = c.add('Board', 'base', box(edge + 2, edge + wide - 2, -WIDE / 2, WIDE / 2, 0, S['board']), 'sheet', 'POM-C')
    work = c.add('Blank', 'base', box(edge, edge + wide, -90, 90, S['board'], S['board'] + thick), 'mill', AL)
    c.hold(board, 'Strip left', 'lies on it')
    c.hold(work, board, 'pressed on it by the fingers')
    finger(c, 'Finger', edge, -1, 0.0, 0.0, thick, pair)
    finger(c, 'Finger', edge + wide, 1, 0.0, 0.0, thick, pair)
    strip(c, 'Second strip', LONG, 0.0, S['riser_high'], (), riser='Strip right')
    return c, first


def read():
    """The clamps of the plan, which loads stand on second strips, and the threads along x, the same on both."""
    with open(HOME / 'data/bed_clamps.csv', encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    with open(HOME / 'data/loads_of_the_bed.csv', encoding='utf-8-sig', newline='') as f:
        stands = {r['load']: 'second' if float(r['up']) else 'first' for r in csv.DictReader(f)}
    have = {round(k * LONG + EACH / 2 + EACH * i, 3) for k in (0, 1) for i in range(int(LONG / EACH))}
    return rows, stands, have


def clamps_without_thread(rows, stands, have):
    """Every clamp of the plan asks for its threads: 12 mm behind the stop face of a block, or 4 to 12 mm beside a plate."""
    bad, seen = [], 0
    for r in (
        r for r in rows if r['held'] != 'vice'
    ):  # a vice stands on the table, its threads are VICES in machine.py
        left = START + float(r['x'])
        wide = float(r['wide'])
        if r['held'] == 'finger':
            sides = ((left - OUT, left - NEAR), (left + wide + NEAR, left + wide + OUT))
            if left + wide + HEEL + 4 > 2 * LONG:
                bad.append(f'load {r["load"]}: {r["what"]}: the heel of a finger stands beside the strip')
        else:
            after = left + math.ceil((wide + S['play'] + S['block_deep']) / EACH - 1e-9) * EACH
            sides = ((left - SCREW, left - SCREW), (after - SCREW, after - SCREW))
        for a, b in sides:
            seen += 1
            if not any(a - 1e-6 <= v <= b + 1e-6 for v in have):
                bad.append(f'load {r["load"]}: {r["what"]}, {r["held"]} at {a:g}: no thread')
    return seen, bad


def test():
    """Planted faults: each has to be noticed."""

    def first(X, held, stands):
        return next(r for r in X[0] if r['held'] == held and X[1][r['load']] == stands)

    def move(X, held, stands, by):
        r = first(X, held, stands)
        r['x'] = float(r['x']) + by

    plant = (
        ('a blank 4 mm beside its groove', lambda X: move(X, 'block', 'first', 4)),
        ('the same on a second strip', lambda X: move(X, 'block', 'second', 4)),
        (
            'a plate whose fingers stand half beside the strips',
            lambda X: first(X, 'finger', 'second').update(x=0, wide=616),
        ),
        ('strips with a thread every 16 mm', lambda X: [X[2].discard(v) for v in sorted(X[2])[::2]]),
        ('a plate at the end of the bed', lambda X: first(X, 'finger', 'second').update(x=2 * LONG)),
    )
    seen = 0
    for name, do in plant:
        X = read()
        assert not clamps_without_thread(*X)[1], 'faults before anything was planted'
        do(X)
        bad = clamps_without_thread(*X)[1]
        seen += bool(bad)
        print('noticed' if bad else 'MISSED ', name, bad[:1])
    print(f'planted faults noticed: {seen} of {len(plant)}')
    return seen < len(plant)


def write(name, rows):
    with open(HOME / f'bed/data/{name}.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    if '--test' in sys.argv:
        return test()
    files = sorted((HOME / 'bed/data').glob('*.csv'))
    was = {f.name: f.read_bytes() for f in files}
    cell, _ = build()
    cell.save()
    write('patterns', patterns(40.0, EDGE))
    write('details', details(40.0))
    now = {f.name: f.read_bytes() for f in sorted((HOME / 'bed/data').glob('*.csv'))}
    old = [n for n in now if now[n] != was.get(n)] if '--check' in sys.argv else []
    for n in old:
        if n in was:
            (HOME / 'bed/data' / n).write_bytes(was[n])
    seen, bad = clamps_without_thread(*read())
    for b in bad[:20] + [f'bed/data/{n} is old' for n in old]:
        print('   ', b)
    kg = {n: next(p['kg'] for p in cell.parts if p['name'] == n) for n in ('Strip left', 'Second strip', 'Block', 'Finger')}  # fmt: skip
    print(
        f'{len(cell.parts)} parts, {len(cell.screws)} screws. {seen} sides of blanks in the plan, {len(bad)} without a thread. kg: {kg}'
    )
    return bool(bad or old)


if __name__ == '__main__':
    sys.exit(main())
