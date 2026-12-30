"""Writes the moves of the lift: data/moves.csv, data/pieces.csv and data/around.csv.

python design/Lift/src/program.py [--check]. The lift brings a full tray up, the cell pulls it in and gives it back, and the tray
comes down. The checks in verify/ play these moves and look for collisions with the shaft, the guard, the frame and the
fixed parts of the axis cell.
"""

import sys

import cell
import numpy as np
from cell import GUARD, HOME, LOW, STRIP, place
from kit import table, write

WALL, RIM = 1.5, 4.0  # sheet of the tray, and the turned edge at its top


def tray(p, long, high, low):
    """Bodies of a full tray whose underside lies at the height low."""
    v = 150.0
    b = [p.box(0, long, -v, v, low, low + 12)]  # sheet with the bar for the hook under it
    b += [p.box(0, 2, -v, v, low + 12, low + high), p.box(long - 2, long, -v, v, low + 12, low + high)]
    b += [p.box(2, long - 2, s * v, s * (v - 2), low + 12, low + high) for s in (-1, 1)]
    b.append(p.box(4, long - 4, -v + 4, v - 4, low + 12, low + high + 8))  # what lies in it may stand out by 8 mm
    return '|'.join('box ' + ' '.join(f'{x:g}' for x in q[1:7]) for q in b)


def one(r):
    n, p, long, up = r['place'], place(r), float(r['tray_long_mm']), float(r['tray_up_mm'])
    rows, step = [], lambda what, to='', piece='', act='', by='', station='shaft': rows.append(dict(motor=n, step=len(rows) + 1, station=station, what=what, to=to, act=act, piece=piece, by=by))  # noqa: E731  # fmt: skip
    step('waits at the bottom', f'{n}=0')
    step('a person opens the door', f'{n} door=-110')
    step('a person puts the tray on the strips', piece='tray', act='make', by='0 0 0')
    step('a person puts the tray on the strips', piece='tray', act='put', by=n)
    step('a person shuts the door', f'{n} door=0')
    step('goes up', f'{n}={up - LOW:g}')
    step('the cell pulls the tray in', piece='tray', act='put', by='base')
    step('the cell pulls the tray in', piece='tray', act='gone')
    step('waits at the cell', f'{n}={up - LOW:g}')
    step('the cell pushes the tray out', piece='tray at the top', act='make', by='0 0 0')
    step('the cell pushes the tray out', piece='tray at the top', act='put', by=n)
    step('comes down', f'{n}=0')
    step('a person opens the door', f'{n} door=-110')
    step('a person takes the tray', piece='tray at the top', act='put', by='base')
    step('a person takes the tray', piece='tray at the top', act='gone')
    step('a person shuts the door', f'{n} door=0')
    size = [
        dict(
            motor=n, piece=q, shape='bodies', bodies=tray(p, long, float(r['tray_high_mm']), z), kg=float(r['most_kg'])
        )
        for q, z in (('tray', LOW), ('tray at the top', up))
    ]
    return rows, size


def surroundings(places):
    """Frame and machines near each lift, and the guard of the line with the opening for the tray that goes through it."""
    sys.path.insert(0, str(HOME.parent / 'Motors/src'))
    import around

    rows = []
    for r in places:
        mid = float(r['middle_mm'])
        near = [[mid - 260, -1000, 0], [mid + 420, 60, 2900]] if r['side'] == 'front' else [[5980, mid - 260, 0], [6600, mid + 420, 2900]]  # fmt: skip
        around.NEAR = np.array(near, float)
        around.main()
        rows += table('data/around.csv')
        rows += axis_cell() if r['serves'].startswith('design/Axis') else []
        rows += [dict(of='guard', x0=a, y0=b, z0=c, x1=d, y1=e, z1=f) for a, b, c, d, e, f in guard(r)]
    write('data/around.csv', rows)


def axis_cell():
    """What of the axis cell reaches out of the line: the arms and strips that take the tray over, and the car that fetches it on the last piece of its way."""
    sys.path.insert(0, str(HOME.parent / 'src'))
    from cellreach import six, solid

    path = HOME.parent / 'Axis/data'
    group = {q['no']: q['group'] for q in table(path / 'parts.csv')}
    far = -min(float(q['low']) for q in table(path / 'axes.csv') if q['axis'] == 'Pull')
    keys = ('x0', 'y0', 'z0', 'x1', 'y1', 'z1')
    rows = []
    shapes = table(path / 'shapes.csv')
    for name, of in (('Housing front', 'axis cell'), ('Shutter', 'axis cell shutter')):  # the shaft ends before them
        b = solid(*([six(q) for q in shapes if q['name'] == name and q['what'] == w] for w in ('add', 'cut')))
        rows += [dict(of=of) | dict(zip(keys, (f'{x:g}' for x in q.ravel()))) for q in b]
    for q in shapes:
        if q['shape'] == 'box' and q['what'] == 'add' and (group[q['no']] == 'base' and float(q['y0']) < 0 or group[q['no']] == 'Pull'):  # fmt: skip
            b = dict(of='axis cell') | {k: q[k] for k in keys}
            if group[q['no']] == 'Pull':  # it comes over the tray only when the lift stands still: inputs/may_touch.csv
                b |= dict(of='axis cell car', y0=float(q['y0']) - far, y1=float(q['y1']) - far)
            rows.append(b)
    return rows


def guard(r):
    """Panel of the guard behind a lift. Its top is at 2,200 mm."""
    mid = float(r['middle_mm'])
    if r['side'] == 'front':
        return [(mid - 500, -81, 30, mid + 500, -56, 2200)]
    z = float(r['tray_up_mm'])
    a, b, lo, hi = mid - 162, mid + 162, z - 14, z + float(r['tray_high_mm']) + 14
    x0, x1 = GUARD['right end'] - 36, GUARD['right end'] - 11
    return [(x0, 2020, 30, x1, 3056, lo), (x0, 2020, hi, x1, 3056, 2200), (x0, 2020, lo, x1, a, hi), (x0, b, lo, x1, 3056, hi)]  # fmt: skip


def main():
    places = table('inputs/places.csv')
    all_ = [one(r) for r in places]
    assert STRIP < 150
    write('data/moves.csv', [q for a, _ in all_ for q in a])
    write('data/pieces.csv', [q for _, b in all_ for q in b])
    print(sum(len(a) for a, _ in all_), 'moves')
    surroundings(places)


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('moves', 'pieces', 'around')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the program of the lift that were old:', ', '.join(old) or 'none')
    return cell.check() or bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
