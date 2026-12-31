"""How far each axis of a cell may go alone, while all others stand at home: for the first moves on the bench, before anybody knows that the axes go where they should.

python alone.py [Cell ...]   prints the ranges. build_cells.py writes them into cells/<Cell>.json.
It asks design/src/cellclash.py about the parts and loops.py about the cables, every 2 mm or degrees from home until something meets or the axis ends. Tools and pieces that a person lays in are not there.
"""

import pathlib, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(H), str(H.parent / 'src')]
import cells, loops

FAR, STEP = 26.0, 2.0  # mm or degrees: more than this no bench test needs
PUSH = {
    'Press Z': 'Upper hot plate',
    'Join Z': 'Press pin',
}  # axes with springs and what they press with. They need their whole way on the bench

ALL = {
    'Gauge': ['C'],
}  # the wrist: its sensor is read at each of its places


def block(cell):
    """Axis with springs -> how high a block would have to be that it touches at home. It stands where the work stands."""
    import build_cells, cellclash

    if cell != 'Motors':
        return {}
    c, m = cellclash.Cell(cell), build_cells.own(cell, 'cell')
    floor = {'Join Z': m.NEST + m.RISER}  # there it stands on the riser
    return {n: round(float(c.by[p].lo[2]) - floor.get(n, m.NEST), 3) for n, p in PUSH.items()}


def ranges(cell):
    """Axis -> (lowest, highest place, what stops it on each side), counted from home."""
    import cellclash

    class Still(cellclash.Play):
        def run(s, busy):
            pass

    c, see = cellclash.Cell(cell), loops.Look(cell)
    p, home, out = Still(c, '', False), list(c.home), {}

    def meets(k, z):
        at = [*home]
        at[k] += z
        p.hits = {}
        p.look(at, '')
        return sorted(p.hits) + [' touches '.join(q) for q in see.hits({a.name: v for a, v in zip(c.axes, at)})]

    for k, a in enumerate(c.axes):
        end, why = [], []
        step = 2 * STEP if a.name in ALL.get(cell, ()) else STEP
        base = set(meets(k, 0.0))  # nothing, or what stands in each other all the time and is told by another check
        for way in (-1, 1):
            top = min(
                9e9 if a.name in PUSH or a.name in ALL.get(cell, ()) else FAR,
                a.high - home[k] if way > 0 else home[k] - a.low,
            )
            z, stop = 0.0, ''
            while z < top - 1e-6:
                new = min(z + step, top)
                hit = [h for h in meets(k, way * new) if h not in base]
                if hit:
                    stop = hit[0]
                    break
                z = new
            end.append(round(way * z, 2) + 0.0)
            why.append(stop)
        out[a.name] = (*end, *why)
    return out


if __name__ == '__main__':
    for cell in sys.argv[1:] or cells.CELLS:
        for n, (lo, hi, a, b) in ranges(cell).items():
            print(f'{cell:7}{n:18}{lo:8g}{hi:8g}  {a}{" | " if a and b else ""}{b}')
