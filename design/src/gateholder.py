"""Heads for our own light gate G1 in the first line, in place of the holders with the bought gate. Writes electronics/G1/holders.
At the storage N02 it takes the place of both heads. Five other places are in MORE below: there the foot and the arm of the old holder stay, and a new pocket goes on it.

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
# place, item -> version, way of the light, where it goes through (the two sides) and how high the front of the board stands along the light, all mm of the machine.
# None: as at the bought gate. The old holder of E-Drive has a floor of 3 mm between gate and disc, and the one of Gap eye1 is open on the side away from Gap eye0
MORE = {
    ('E-Drive', 'Index head'): ('X', '-z', (1034.0, 2115.0), 642.2),
    ('N01', 'Part eye'): ('X', '-x', None, None),
    ('N09', 'Part eye'): ('X', '+z', None, None),
    ('N10', 'Part eye'): ('X', '-y', None, None),
    ('N13', 'Gap eye0'): ('S', '+x', None, None),
    ('N13', 'Gap eye1'): ('R', '-x', None, 1130.0),
}
BACK = 4.0  # mm of plastic behind the board


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def pocket(k, ref, spot, n, u):
    """Boxes of a head whose board shines along n through the spot, with its light end against u: outer, pocket, board, the grooves of the two ties."""
    v = np.cross(n, u)
    bx, by, bz = (float(ref[k, 'beam'][c]) for c in ('x_mm', 'y_mm', 'z_mm'))
    a, b = ([float(ref[k, w][c]) for c in ('x_mm', 'y_mm', 'z_mm')] for w in ('corner_low', 'corner_high'))
    o = spot - u * bx - v * by - n * bz

    def at(x0, x1, y0, y1, z0, z1):
        p, r = (o + u * x + v * y + n * z for x, y, z in ((x0, y0, z0), (x1, y1, z1)))
        return np.minimum(p, r), np.maximum(p, r)

    s, w = CLEAR, CLEAR + SIDE
    outer = at(a[0] - s - 1.0, b[0] + s + WIRES, a[1] - w, b[1] + w, -BACK, b[2])
    hole = at(a[0] - s, b[0] + s + WIRES + 20, a[1] - s, b[1] + s, 0.0, b[2] + 30)
    ties = [at(x, x + TIE[0], a[1] - w - 1, b[1] + w + 1, -BACK - 1, -BACK + TIE[1]) for x in (a[0] + 9.0, b[0] - 8.0)]
    return outer, hole, at(a[0], b[0], a[1], b[1], 0.0, b[2]), ties


def more(q, nest, old, shapes_old, first):
    """The heads of MORE: the new pocket on what is left of the old holder."""
    rows, shapes, bad = [], {}, []
    for i, ((m, item), (kind, way, spot, front)) in enumerate(MORE.items(), first):
        r = next((r for r in old.values() if (r['machine'], r['item']) == (m, item)), None)
        if not r:
            bad.append(f'{m} {item}: the holder of today is gone')
            continue
        s = shapes_old[r['no']]
        k, d = 'xyz'.index(way[1]), 1 if way[0] == '+' else -1
        n = np.zeros(3)
        n[k] = d
        body = np.array(s['body'][:3]), np.array(s['body'][3:])
        at = (body[0] + body[1]) / 2
        for j, c in zip([j for j in range(3) if j != k], spot or ()):
            at[j] = c
        at[k] = front if front is not None else (body[1] if d > 0 else body[0])[k]
        g = next(p['group'] for p in q[m]['parts'] if p['name'] == item)
        ob = [(p['name'], a, b) for p in q[m]['parts'] if p['name'] != item for a, b in swept(q[m], p, g)]
        foot = [(np.array(a[:3]), np.array(a[3:])) for a in s['add']]
        best, why = None, set()
        for j in (j for j in range(3) if j != k):
            for e in (1.0, -1.0):
                u = np.zeros(3)
                u[j] = e
                outer, hole, board, ties = pocket(kind, nest, at, n, u)
                hit = {name for name, a, b in ob if np.all(outer[0] + 0.3 < b) and np.all(a < outer[1] - 0.3)}
                joint = max(
                    float(np.prod(np.maximum(0, np.minimum(outer[1], b) - np.maximum(outer[0], a)))) for a, b in foot
                )
                if hit or joint < 100:
                    why |= hit or {'the pocket does not hang on the foot'}
                    continue
                if best is None or joint > best[0]:
                    best = joint, outer, hole, board, ties, u
        if best is None:
            bad.append(f'{m} {item}: ' + ', '.join(sorted(why)))
            continue
        _, outer, hole, board, ties, u = best
        flat = lambda b: [round(float(v), 3) for v in (*b[0], *b[1])]
        no = f'G{i}'
        lo, hi = (f(np.array([v[e] for v in (*foot, outer)]), 0) for e, f in ((0, np.min), (1, np.max)))
        shapes[no] = dict(
            add=[*map(flat, foot), flat(outer)],
            cut=[flat(hole), *map(flat, ties)],
            holes=[h for h in s['holes'] if h[6] > 2.0],
            body=flat(board),
        )
        rows.append(dict(no=no, instead_of=r['no'], machine=m, item=item, variant=kind, result='head with an open pocket', size='x'.join(f'{v:g}' for v in np.round(hi - lo, 1)), fixing=f"{r['fixing']}, as {r['no']}", hold='tape under the board and two cable ties 2.5 mm. First the screw of the foot, then the board', material=r['material'].replace('PETG,', 'PETG black,').replace('ASA,', 'ASA black,'), quantity=1, light_y=round(float(at[1]), 2), light_z=round(float(at[2]), 2)))  # fmt: skip
        left = [h[0] for h in shapes[no]['holes']]
        rows[-1]['fixing'] = (
            ' '.join(f'{v} {left.count(v)}' for v in ('bore', 'sunk', 'thread') if v in left) + f", as {r['no']}"
        )
    return rows, shapes, bad


def main(check):
    every = json.loads((D / 'data/source.json').read_text(encoding='utf-8'))
    q = every[MACHINE]
    old = {(r['machine'], r['item']): r for r in rd(D / 'Holders/holders.csv')}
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
        rows.append(dict(no=no, instead_of=was, machine=MACHINE, item=name, variant=kind, result='head with an open pocket', size='x'.join(f'{v:g}' for v in np.round(hi - lo, 1)), fixing=f"{r['fixing']}, as {was}", hold='tape under the board and two cable ties 2.5 mm', material='PETG black, printed', quantity=r['quantity'], light_y=round(y, 2), light_z=round(z, 2)))  # fmt: skip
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
    if not bad:
        R, S, why = more(every, nest, old, shapes_old, len(rows) + 1)
        rows, bad = rows + R, bad + why
        shapes.update(S)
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
        f"{len(rows)} heads for G1, {sum(int(r['quantity']) for r in rows)} pieces with the hoods | faults {len(bad)}",
        *bad,
        sep='\n' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main('--check' in sys.argv) else 0)
