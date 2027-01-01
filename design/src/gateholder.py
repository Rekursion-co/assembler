"""Heads for our own light gate G1 at the storage N02, in place of the two drawn for the bought gate. Writes electronics/G1/holders.

A hood of 15 mm goes over the light end of the receiver, so that no lamp under the ceiling shines into the eye.
The head stands on the same screw. Its pocket is open towards the beam: 32 x 10 x 4.8 mm with the wires, two side walls, light at the top.
Two grooves take a cable tie each, and the board lies on tape. Checked against every pose of the machine. --check writes nothing.
Then, for the solids: "$FREECAD_PYTHON" -B src/holdersolid.py 0 1 ../electronics/G1/holders
"""

import csv, io, json, pathlib, sys

import numpy as np

from brackets import swept

D = pathlib.Path(__file__).resolve().parents[1]
OUT = D.parent / 'electronics/G1/holders'
CLEAR, SIDE, TIE = (
    0.2,
    1.8,
    (3.0, 1.2),
)  # mm: air round the board, side walls, width and depth of the groove for a cable tie
WIRES = 2.5  # mm behind the board, as in light_gate.rs
HOOD, BORE, WALL, FIT = (
    15.0,
    5.0,
    1.2,
    0.15,
)  # mm: length of the hood, its square opening, its walls, room round the head
MACHINE, HEADS = 'N02', (('Beam sender', 1, 'S'), ('Beam receiver', -1, 'R'))


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main(check):
    q = json.loads((D / 'data/source.json').read_text(encoding='utf-8'))[MACHINE]
    old = {
        (r['machine'], r['item']): r for r in rd(D / 'Holders/holders.csv')
    }  # by name: the numbers move when a holder before them goes
    shapes_old = json.loads((D / 'Holders/shapes.json').read_text(encoding='utf-8'))
    nest = {(r['variant'], r['what']): r for r in rd(D.parent / 'electronics/G1/nest.csv')}
    size = [float(nest['S', 'corner_high'][k]) - float(nest['S', 'corner_low'][k]) for k in ('x_mm', 'y_mm', 'z_mm')]
    names = {n for n, *_ in HEADS}
    others = [p for p in q['parts'] if p['name'] not in names]
    bad, rows, shapes, light = [], [], {}, {}
    for i, (name, way, kind) in enumerate(HEADS, 1):
        r = old.get((MACHINE, name))
        if not r:
            bad.append(f'no holder for {name}')
            continue
        was = r['no']
        s = shapes_old[was]
        lo, hi = np.array(s['add'][0][:3]), np.array(s['add'][0][3:])
        mid = (lo + hi) / 2
        half = size[1] / 2 + CLEAR + SIDE
        lo[1], hi[1] = mid[1] - half, mid[1] + half
        # pocket: thickness of the board along x, open to the beam. A stop of 1 mm above the light end
        p0, p1 = lo - 1, hi + 1
        p1[2], p0[2] = hi[2] - 1.0, hi[2] - 1.0 - 2 * CLEAR - size[0] - WIRES
        p0[1], p1[1] = mid[1] - size[1] / 2 - CLEAR, mid[1] + size[1] / 2 + CLEAR
        if way > 0:
            p0[0] = hi[0] - size[2] - CLEAR
        else:
            p1[0] = lo[0] + size[2] + CLEAR
        cut = [[*p0, *p1]]
        board = p0.copy(), p1.copy()
        board[0][0], board[1][0] = (hi[0] - size[2], hi[0]) if way > 0 else (lo[0], lo[0] + size[2])
        board[0][1], board[1][1] = mid[1] - size[1] / 2, mid[1] + size[1] / 2
        board[1][2] = p1[2] - CLEAR
        board[0][2] = board[1][2] - size[0]
        for z in (
            board[0][2] + 5.0,
            board[1][2] - 12.0,
        ):  # a tie goes round the head: grooves in the back and the two sides
            back = (lo[0] - 1, lo[0] + TIE[1]) if way > 0 else (hi[0] - TIE[1], hi[0] + 1)
            cut.append([back[0], lo[1] - 1, z, back[1], hi[1] + 1, z + TIE[0]])
        beam = nest[kind, 'beam']
        z = board[1][2] - (float(beam['x_mm']) - float(nest[kind, 'corner_low']['x_mm']))
        # both boards stand with the light end up and look at each other, so one is turned round
        y = mid[1] + way * float(beam['y_mm'])
        light[kind] = (y, z)
        for p in others:
            for a, b in swept(q, p, 'fixed'):
                foot = b[2] <= lo[2] + 0.01
                if not foot and np.all(lo + 0.5 < b) and np.all(a < hi - 0.5):
                    bad.append(f"{name} meets {p['name']}")
        no = f'G{i}'
        shapes[no] = dict(
            add=[[*map(float, lo), *map(float, hi)]],
            cut=[[round(float(v), 3) for v in c] for c in cut],
            holes=s['holes'],
            body=[round(float(v), 3) for v in (*board[0], *board[1])],
        )
        rows.append(dict(no=no, instead_of=was, machine=MACHINE, item=name, variant=kind, result='head with an open pocket', size='x'.join(f'{v:g}' for v in np.round(hi - lo, 1)), fixing=f"{r['fixing']}, as {was}", hold='tape under the board and two cable ties 2.5 mm', material='nylon PA12 black, printed', quantity=r['quantity'], light_y=round(y, 2), light_z=round(z, 2)))  # fmt: skip
    if len(light) == 2:
        (y0, z0), (y1, z1) = light.values()
        if abs(y0 - y1) > 0.05 or abs(z0 - z1) > 0.05:
            bad.append(f'the light of the sender passes the eye by {y0 - y1:.2f} and {z0 - z1:.2f} mm')
    if (
        'G2' in shapes
    ):  # the hood is a cap over the receiver's head, above the groove of the upper cable tie. It goes on last
        a = shapes['G2']['add'][0]
        lo, hi = np.array(a[:3]), np.array(a[3:])
        y, z = light['R']
        low = max(c[5] for c in shapes['G2']['cut'] if c[5] - c[2] == TIE[0]) + 0.4
        cap = [lo[0] - FIT - WALL, lo[1] - FIT - WALL, low, hi[0] + FIT + WALL, hi[1] + FIT + WALL, hi[2] + FIT + WALL]
        tube = [
            lo[0] - HOOD,
            y - BORE / 2 - WALL,
            z - BORE / 2 - WALL,
            cap[0] + 0.5,
            y + BORE / 2 + WALL,
            z + BORE / 2 + WALL,
        ]
        inside = [lo[0] - FIT, lo[1] - FIT, low - 1, hi[0] + FIT, hi[1] + FIT, hi[2] + FIT]
        eye = [lo[0] - HOOD - 1, y - BORE / 2, z - BORE / 2, lo[0], y + BORE / 2, z + BORE / 2]
        for box in (cap, tube):
            b0, b1 = np.array(box[:3]), np.array(box[3:])
            for p in others:
                for u, v in swept(q, p, 'fixed'):
                    if np.all(b0 + 0.2 < v) and np.all(u < b1 - 0.2):
                        bad.append(f"the hood meets {p['name']}")
        flat = lambda b: [round(float(v), 3) for v in b]
        shapes['G3'] = dict(
            add=[flat(cap), flat(tube)], cut=[flat(inside), flat(eye)], holes=[], body=shapes['G2']['add'][0]
        )
        rows.append(
            dict(
                rows[-1],
                no='G3',
                instead_of='',
                result='hood over the light end of G2',
                size='x'.join(f'{v:g}' for v in np.round(np.array(cap[3:]) - np.array([tube[0], cap[1], cap[2]]), 1)),
                fixing='pushed over the head from above',
                hold=f'{FIT:g} mm of room, one drop of glue',
            )
        )
    f = io.StringIO()
    w = csv.DictWriter(f, rows[0], lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    for file, text in (('holders.csv', f.getvalue()), ('shapes.json', json.dumps(shapes, indent=1) + '\n')):
        if check:
            if not (OUT / file).exists() or (OUT / file).read_text(encoding='utf-8') != text:
                bad.append(f'{file} is old, run src/gateholder.py')
        else:
            (OUT / file).write_text(text, encoding='utf-8', newline='\n')
    print(
        f"{len(rows)} heads for G1 at {MACHINE}, {sum(int(r['quantity']) for r in rows)} pieces with the hoods | faults {len(bad)}",
        *bad,
        sep='\n' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main('--check' in sys.argv) else 0)
