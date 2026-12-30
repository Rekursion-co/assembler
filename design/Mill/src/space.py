"""How low does each milling program bring the spindle, and where? Writes data/room.csv, for the mill cell and for the long mill.

python design/Mill/src/space.py [LongMill] [DESIGN | --check | --test]. DESIGN is a design folder that holds the milling programs. They are held back (finding F04), so they may
lie elsewhere. They are read by the reader of the control program (design/Control/jobs.py), with the drilling cycles, so the planner and the machine see the same moves.
The table keeps no moves. For each cutter of a program it says how low its tip comes over the underside of the blank, and within which rectangle:
low,x0,y0,x1,y1 in mm from the corner of the program. It leaves out what lies within the rectangle of a lower level.
seconds: how long the machine needs for each cutter, with the speed and acceleration of its axes.
blocks: its cutters one after the other, with the size of reamer and boring head, and behind < the blocks that have to be done before, counted from 0.
thicker: the blank reaches so much further down than the program knows, see flanks.py. crc: of the program that was read.

--check: is there a row for every program of data/work.csv, with all its cutters? The computer of the office has the programs: call it with their folder and --check, and each one is read again.
plan.py asks here how far a blank has to stay away from a higher one, and what the axes reach.
Bars that are longer than the bed of the long mill come twice, the second time turned end for end. For each half LongMill/data/halves.csv says which holes it has: their number, the
blocks of its cutters, and from where to where along the bar they reach, counted from the end that lies in front. A half without holes is not loaded.
"""

import collections
import csv
import functools
import importlib.util
import io
import math
import os
import pathlib
import re
import sys
import zlib

sys.dont_write_bytecode = True
MILL = pathlib.Path(__file__).resolve().parents[1]
DESIGN = MILL.parent
sys.path[:0] = [str(DESIGN / 'Control')]
import neighbours as nb  # noqa: E402
import probing  # noqa: E402

HIGHEST = 130.0  # mm over the board. No blank stands higher, so what hangs further up needs no look


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


@functools.cache
def holder():
    """[(name, radius, mm of its lower end below the nose)] of the bodies of a tool holder. The table may also have what its maker draws, and only the rows for the plan count here."""
    return tuple(
        (r['body'], float(r['radius_mm']), float(r['to_mm']))
        for r in table(MILL / 'inputs/holder.csv')
        if r.get('what_for', 'plan') == 'plan'
    )


@functools.cache
def process(cell='Mill'):
    out = {r['name']: float(r['value']) for r in table(MILL / 'inputs/process.csv')}
    return (
        out
        if cell == 'Mill'
        else out | {r['name']: float(r['value']) for r in table(DESIGN / cell / 'inputs/process.csv')}
    )


@functools.cache
def heads(cell='Mill'):
    """(what hangs beside the nose of the spindle and moves with it, height over the board of the lowest part that only moves sideways). Drawn are the bodies and the loops of the hoses."""
    data = DESIGN / cell / 'data'
    group = {r['name']: r['group'] for r in table(data / 'parts.csv')}
    S = [r for r in table(data / 'shapes.csv') if r['what'] == 'add' and group.get(r['name']) in ('X', 'Z')]
    f = lambda r, *k: [float(r[n]) for n in k]  # noqa: E731
    spindle = next(r for r in S if r['name'] == 'Spindle')
    x, y, nose = float(spindle['x0']), float(spindle['y0']), min(f(spindle, 'z0', 'z1'))
    out, carriage = [], 9e9
    for r in S:
        (x0, x1), (y0, y1), (z0, z1) = (sorted(f(r, a + '0', a + '1')) for a in 'xyz')
        rod, r_ = r['shape'] == 'rod', float(r['r'])
        flat = rod and z1 - z0 < 1e-6  # it lies
        low = z0 - nose - (r_ if flat else 0.0)
        if group[r['name']] == 'X':
            carriage = min(carriage, low)
        elif low < HIGHEST - 40:
            if rod and not flat and abs(x0 - x) + abs(y0 - y) < 0.01:
                out.append((r['name'], 'round', 0.0, 0.0, r_, r_, round(low, 2)))
            else:
                out.append((r['name'], 'box', *(round(v, 2) for v in (x0 - x - r_ * rod, y0 - y - r_ * rod, x1 - x + r_ * rod, y1 - y + r_ * rod, low))))  # fmt: skip
    for r in table(data / 'loops.csv'):
        if r['group'] == 'Z' and r['clamp_moving']:
            a = [float(v) for v in r['clamp_moving'].split()]
            out.append((f"loop with {r['what'].split(',')[0]}", 'box', *(round(v, 2) for v in (a[0] - x, a[1] - y, a[3] - x, a[4] - y, a[2] - nose))))  # fmt: skip
    keep = []
    for b in sorted(out, key=lambda b: b[6]):  # what hangs above a larger one of the same shape says nothing new
        if not any(k[1] == b[1] and k[2] <= b[2] and k[3] <= b[3] and k[4] >= b[4] and k[5] >= b[5] for k in keep):
            keep.append(b)
    m = moves(cell)
    return tuple(keep), round(carriage + m.nose - m.board, 2)


@functools.cache
def module(cell, name):
    """A program of another cell. Its folder comes first while it loads, because the cells have files of the same names."""
    path = DESIGN / cell / 'src' / f'{name}.py'
    names = 'program', 'cell', 'kit', 'machine'
    kept = {n: sys.modules.pop(n) for n in names if n in sys.modules}
    sys.path[:0] = [str(path.parent), str(DESIGN / 'Motors/src')]
    try:
        s = importlib.util.spec_from_file_location(f'{cell}_{name}', path)
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
    finally:
        del sys.path[:2]
        for n in names:
            sys.modules.pop(n, None)
        sys.modules.update(kept)
    return m


@functools.cache
class moves:
    """What the played moves of a cell say: its cutters, and how far the spindle was brought with each of them."""

    def __init__(self, cell='Mill'):
        g = module(cell, 'program')
        self.cell, self.nose = cell, g.NOSE  # height of the nose while Z stands at 0
        self.board = g.PLANE if cell == 'LongMill' else g.DECK
        self.long = {q[0]: q[1] for q in g.cutters()}  # from the nose to the tip
        self.cutters = {q[0]: q for q in g.cutters()}
        self.holder = holder()
        if max(low for *_, low in self.holder) != g.HOLDER:
            raise ValueError('inputs/holder.csv ends at another height than HOLDER in program.py')
        self.points = {r['id'] for home in ('Mill', cell) for r in table(DESIGN / home / 'inputs/cutters.csv') if r['kind'] == 'chamfer'}  # fmt: skip
        if cell == 'Mill':
            B = {r['name']: float(r['value']) for r in table(MILL / 'inputs/pallet.csv')}
            left, front = (
                g.XP - B['long'] / 2 - g.XS,
                g.YS + B['wide'] / 2 - g.YT,
            )  # X and Y with the corner of the pallet below the spindle
            self.place = lambda X, Y: (X - left, front - Y)
        else:
            self.place = lambda X, Y: (X, Y + g.YS)
        at, now, self.rooms = {}, None, {}
        for r in table(DESIGN / cell / 'data/moves.csv'):
            at |= {k: float(v) for k, v in (q.split('=') for q in r['to'].split(';') if q)}
            if r['piece'].startswith('tool in the spindle ') and r['act'] == 'make':
                now = r['piece'].removeprefix('tool in the spindle ')
            if r['station'] == 'mill' and now and {'X', 'Y', 'Z'} <= set(at):
                x, y = self.place(at['X'], at['Y'])
                z = at['Z'] + self.nose - self.board - self.long[now]
                q = self.rooms.setdefault(now, [x, y, z, x, y, z])
                for i, v in enumerate((x, y, z)):
                    q[i], q[i + 3] = min(q[i], v), max(q[i + 3], v)
        if (
            cell == 'LongMill'
        ):  # its bed looks the same from the front to the back, so only some cutters were played along all of it. See blocks() in design/Control/longbed.py
            y = min(q[1] for q in self.rooms.values()), max(q[4] for q in self.rooms.values())
            for q in self.rooms.values():
                q[1], q[4] = y


@functools.cache
def bodies(cell, c):
    """What moves with this cutter, over its tip."""
    _, long, reach, r, shank, _ = moves(cell).cutters[c]
    m = moves(cell)
    return tuple(nb.cutter(long, reach, r, shank, c in m.points, m.holder, heads(cell)[0]))


@functools.cache
def over_pallet(cell, c):
    """The same as a pallet sees them. In the long mill a pallet lies with its long side along the bed, a quarter turn from its place in the mill cell: its front is on the right."""
    turn = lambda n, form, x0, y0, x1, y1, low: (n, form, y0, -x1, y1, -x0, low) if form == 'box' else (n, form, x0, y0, x1, y1, low)  # fmt: skip  # noqa: E731
    return bodies(cell, c) if cell == 'Mill' else tuple(turn(*b) for b in bodies(cell, c))


@functools.cache
def room(cell='Mill'):
    """data/room.csv: {program: (thicker, {cutter: levels})}. A program that is not in it is a mistake, and nobody may take it for one without moves."""
    return {r['program']: (float(r['thicker']), ways(r)) for r in table(DESIGN / cell / 'data/room.csv')}


def ways(r):
    return {c: [[float(v) for v in k.split(',')] for k in L.split(';')] for c, L in (q.split(':') for q in r['levels'].split())}  # fmt: skip


def seconds(cell='Mill'):
    """{program: seconds that the control program needs for it}"""
    return {r['program']: sum(float(q.split(':')[1]) for q in r['seconds'].split()) for r in table(DESIGN / cell / 'data/room.csv')}  # fmt: skip


def blocks(r):
    """The blocks of a program for visits() in design/Control/jobs.py: [(name of the cutter, numbers of those that come before)]."""
    return [(n, {int(j) for j in after.split(',') if j}) for n, _, after in (q.partition('<') for q in r['blocks'].split())]  # fmt: skip


@functools.cache
def spots():
    """What the probe needs of each blank: {program: (row of data/touch.csv, size of the blank)}. Only the mill cell has one so far."""
    path = MILL / 'data/touch.csv'
    size = {r['program']: tuple(float(r[k]) for k in 'xyz') for r in table(MILL / 'data/work.csv')}
    return {r['program']: (r, size[r['program']]) for r in table(path) if r['program'] in size} if path.exists() else {}


def touches(cell, program, to):
    """{name of the touch: (level of the tip, ...)} of the probe, as it goes on the pallet. Which faces it takes depends on how the blank stands, see probing.py."""
    if cell != 'Mill' or program not in spots():
        return {}
    r, size = spots()[program]
    ball = moves(cell).cutters['P'][3]
    out = {}
    for n, q in probing.spots(r, size, to, ball, process()['probe_bar']).items():
        a, _, e = probing.ends(n, q, ball)
        out[n] = [min(a[2], e[2]), min(a[0], e[0]), min(a[1], e[1]), max(a[0], e[0]), max(a[1], e[1])]
    return out


def laid(cell, program, to):
    """[(cutter, its levels at their places)] of one program, and of the probe that finds its blank before."""
    out = [(c, [nb.laid(q, to) for q in L]) for c, L in room(cell)[program][1].items()]
    if T := touches(cell, program, to):
        out.append(('P', list(T.values())))
    return out


def on_pallet(short, turned):
    """As jobs.on_pallet, with the corner of the blank at 0."""
    return (lambda x, y: (short - y, x)) if turned else (lambda x, y: (x, y))


@functools.cache
def shadows(cell, program, short, turned, under, top):
    """Rectangles beside the corner of this blank into which no other one with this top may reach. short: its size across. under: its underside over the board."""
    p, to, out = process(cell), on_pallet(short, turned), []
    for c, L in laid(cell, program, to):
        out += nb.shadow(L, under, over_pallet(cell, c), top, p['free_side'], p['free_up'])
    return [r for i, r in enumerate(out) if not any(k is not r and k[0] <= r[0] and k[1] <= r[1] and k[2] >= r[2] and k[3] >= r[3] and (k != r or j < i) for j, k in enumerate(out))]  # fmt: skip


def gaps(cell, program, short, turned, under, top, size):
    """mm that a neighbour with this top needs to the left, to the right, in front and behind. size: of the blank as it lies. Not 0 only if something would meet it."""
    S = shadows(cell, program, short, turned, under, top)
    side = lambda v: max([0.0, *v])  # noqa: E731
    return (
        side(-r[0] for r in S),
        side(r[2] - size[0] for r in S),
        side(-r[1] for r in S),
        side(r[3] - size[1] for r in S),
    )


def meets(cell, a, others):
    """What the spindle would hit while it cuts one blank: words, empty if nothing. a: (program, to, underside over the board), where to(x, y) gives for a point of the program its place.
    others: (name, x0, y0, x1, y1, top over the board) of all that stands beside it, blanks, bars and clamps."""
    p, out = process(cell), []
    program, to, under = a
    for c, L in laid(cell, program, to):
        out += [f'{c} on {program}: {b} {d:g} mm too low beside {n}' for b, n, d in nb.meets(L, under, bodies(cell, c), others, p['free_side'], p['free_up'])]  # fmt: skip
    return out


@functools.cache
def bars_meet(cell, program, short, turned, across):
    """What would meet the bars in front of this blank and behind it: words, or nothing. The same question as in design/Control/jobs.py before a spindle turns. across: size of the blank between them."""
    b = {r['name']: float(r['value']) for r in table(MILL / 'inputs/pallet.csv')}
    top = b['bar_high'] - b['board']
    S = [('the bar in front', -999.0, -50.0, 999.0, 0.0, top), ('the bar behind', -999.0, across, 999.0, across + 50.0, top)]  # fmt: skip
    for c, L in laid(cell, program, on_pallet(short, turned)):
        if hit := nb.meets(L, 0.0, over_pallet(cell, c), S, probing.SIDE, b['clear']):
            part, other, low = max(hit, key=lambda q: q[2])
            return f'{c}: the {part.lower()} comes {low:g} mm too low beside {other}'
    return ''


@functools.cache
def flies(cell, c):
    """Height over the board of the tip of this cutter while the spindle travels, less the air that has to stay. No more than the highest blank over which it was played."""
    return min(moves(cell).rooms[c][5] - process(cell)['free_up'], played(cell).get(c, 9e9))


@functools.cache
def played(cell):
    """{cutter: the highest blank over which it goes in data/moves.csv}, from names like `tools 1 at 107 mm`. The control program takes its ways from there. Empty if the lists name no height."""
    out = {}
    for r in table(DESIGN / cell / 'data/moves.csv'):
        if r['act'] == 'gone' and r['piece'].startswith('tool ') and (k := re.fullmatch(r'tools \d+ at ([\d.]+) mm', r['motor'])):  # fmt: skip
            c = r['piece'][5:]
            out[c] = max(out.get(c, 0.0), float(k[1]))
    return out


def fits(cell, program, short, turned, under=0.0):
    """Within which rectangle the corner of this blank may stand so that the axes bring every cutter to its places: (x0, y0, x1, y1), or words why there is none."""
    to, out = on_pallet(short, turned), [-9e9, -9e9, 9e9, 9e9]
    T = touches(cell, program, to)
    if cell == 'Mill' and (why := probing.enough(T)):
        return why
    for c, levels_ in laid(cell, program, to):
        R = moves(cell).rooms[c]
        if c == 'P' and 'left' in T:  # one end is enough, and the X axis does not come to the right end of every blank
            levels_ = [q for n, q in T.items() if n != 'right']
        low = min(q[0] for q in levels_) + under
        if low < 1.0 - 5.0 - 0.01:  # it may cut into the board, never into the pallet
            return f'{c} comes {-low:.1f} mm below the blank'
        if low < nose_low(cell) - moves(cell).long[c]:
            return f'{c} is too short for so thin a blank'
        for q in levels_:
            out = [
                max(out[0], R[0] - q[1]),
                max(out[1], R[1] - q[2]),
                min(out[2], R[3] - q[3]),
                min(out[3], R[4] - q[4]),
            ]
    return out if out[0] <= out[2] + 1e-6 and out[1] <= out[3] + 1e-6 else 'an axis ends before the hole or the edge'


@functools.cache
def nose_low(cell):
    """The lowest place of the nose over the board. 2 mm stay for a cutter that is longer than the table says, see ZERO in design/Control/jobs.py."""
    z = next(r for r in table(DESIGN / cell / 'data/axes.csv') if r['axis'] == 'Z')
    return moves(cell).nose + float(z['low']) + 2.0 - moves(cell).board


# --- the table ---
def files(cell):
    """The programs that need a row: every one of the plan that cuts something. An angle head at the end of a bar has no cutter below the nose."""
    out = {}
    thick = {r['program']: r['thicker'] for r in table(DESIGN / cell / 'data/flanks.csv')} if cell == 'Mill' else {}
    for r in table(DESIGN / cell / 'data/work.csv'):
        if float(r['seconds']) > 0 and r['hand'] != 'too big' and r.get('stands', 'bed') in ('bed', 'pit'):
            out[r['program']] = dict(r, thicker=float(thick.get(r['program']) or 0))
    return out


def chain(tools):
    """The cutters of a program one after the other, behind < those that have to be done before."""
    return ' '.join(b['name'] + ('<' + ','.join(map(str, sorted(b['after']))) if b['after'] else '') for b in tools)


def halves(cell, name, block, tools):
    """Rows of halves.csv for a bar that is longer than the bed."""
    if cell != 'LongMill' or max(block[:2]) <= process(cell)['length_holes']:
        return []
    import longbed

    out = []
    for k in (1, 2):
        L = longbed.halved(name, block, tools, k)
        S = [(x - r, x + r) if k == 1 else (block[0] - x - r, block[0] - x + r) for b in L for x, _, r in b['spots']]
        ends = [f'{v:.1f}' for v in (min(q[0] for q in S), max(q[1] for q in S))] if S else ['', '']
        out.append(
            dict(
                zip(
                    HALF,
                    (name, k, len({(round(s[0], 1), round(s[1], 1)) for b in L for s in b['spots']}), chain(L), *ends),
                )
            )
        )
    return out


def read(job):
    """A row of the table from one program, or words why there is none."""
    import jobs

    cell, folder, r = job
    size = [float(r[k]) for k in 'xyz']
    try:
        path = jobs.found(folder, r['program'])
        block, tools = jobs.gcode(path, moves(cell).cutters)
    except (ValueError, KeyError) as e:
        return r['program'], str(e)
    if any(abs(a - b) > 0.06 for a, b in zip(block, size)):
        return r['program'], f'its blank is {block}, and data/work.csv has {size}'
    want, have = {q.split(':')[0] for q in r['cutters'].split()}, {b['tool'] for b in tools if b['way']}
    if want != have:
        return r['program'], f'it uses {sorted(have)}, and data/work.csv has {sorted(want)}'
    by, sec = collections.defaultdict(list), collections.Counter()
    for b in tools:
        if b['way']:
            sec[b['tool']] += lasts(cell, b['way'])
        by[b['tool']] += nb.levels([(x, y, z + block[2] + r['thicker']) for x, y, z, _ in b['way']])
    text = ' '.join(c + ':' + ';'.join(','.join(f'{v:g}' for v in (rounded(q))) for q in L) for c, L in by.items())
    return r['program'], dict(halves=halves(cell, r['program'], block, tools), program=r['program'], thicker=f'{r["thicker"]:g}', crc=f'{zlib.crc32(path.read_bytes().replace(b"\r", b"")):08x}', blocks=chain(tools), levels=text, seconds=' '.join(f'{c}:{s:.1f}' for c, s in sec.items()))  # fmt: skip


AWAY, LIFT = (
    120.0,
    15.0,
)  # mm from the blank before, and over the upper face of this one: so a cutter comes and goes. About the mean of the pallets, whose hours design/Control/pallets.py compares with the plan


def lasts(cell, way):
    """Seconds of a block of a program as the control program runs it, with the way from the blank before. Axes that are slower than the feed, ramps and corners count."""
    import jobs
    import track

    axes = {r['axis']: dict(v=float(r['speed']), a=float(r['accel'])) for r in table(DESIGN / cell / 'data/axes.csv')}
    (x, y, _, _), (x1, y1, _, _) = way[0], way[-1]
    P = [(x - AWAY, y, LIFT), (x, y, LIFT), *(p[:3] for p in way), (x1, y1, LIFT)]
    feeds, accel = jobs.quick(axes, 'XYZ', P, [0, 0, *(p[3] for p in way[1:]), 0])
    return track.Track('XYZ', P, feeds, accel, 0.02).seconds


def rounded(q):
    """Always to the side that asks for more room."""
    return [math.floor(v * 10) / 10 for v in q[:3]] + [math.ceil(v * 10) / 10 for v in q[3:]]


HALF = 'program', 'half', 'holes', 'blocks', 'from', 'to'


def written(rows, names=('program', 'thicker', 'crc', 'blocks', 'levels', 'seconds')):
    s = io.StringIO()
    w = csv.DictWriter(s, names, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()


def wrong(cell, rows):
    """What is wrong with the table without the programs: rows that are missing, too many or do not fit the plan."""
    F, have, out = files(cell), {r['program']: r for r in rows}, []
    for n, r in F.items():
        if n not in have:
            out.append(f'{n} has no row: nobody knows how low the spindle comes there')
            continue
        L = ways(have[n])
        if set(L) != {q.split(':')[0] for q in r['cutters'].split()}:
            out.append(f'{n} has other cutters than the plan')
        elif float(have[n]['thicker']) != r['thicker']:
            out.append(f'{n} has another thickness of its blank')
        elif any(
            len(q) != 5 or q[1] > q[3] or q[2] > q[4] or not -5 <= q[0] <= float(r['z']) + r['thicker'] + 15
            for K in L.values()
            for q in K
        ):
            out.append(f'{n} has levels that cannot be')
        elif {q.split(':')[0] for q in have[n]['seconds'].split() if float(q.split(':')[1]) > 0} != set(L):
            out.append(f'{n} has no time for each of its cutters')
    return out + [f'{n} is not in the plan' for n in have if n not in F]


def main():
    cell = 'LongMill' if 'LongMill' in sys.argv else 'Mill'
    path = DESIGN / cell / 'data/room.csv'
    where = [a for a in sys.argv[1:] if not a.startswith('--') and a != 'LongMill']
    if '--test' in sys.argv:
        return test(cell, table(path))
    if where:
        import concurrent.futures as cf

        folder = pathlib.Path(where[0]) / cell
        with cf.ProcessPoolExecutor(int(os.environ.get("WORKERS", 3))) as ex:
            got = list(ex.map(read, [(cell, folder, r) for r in files(cell).values()], chunksize=40))
        lost = [f'{n}: {q}' for n, q in got if isinstance(q, str)]
        rows = sorted((q for _, q in got if not isinstance(q, str)), key=lambda r: r['program'])
        parts = [q for r in rows for q in r.pop('halves')]
        new = {path: written(rows)} | (
            {path.with_name('halves.csv'): written(parts, HALF)} if cell == 'LongMill' else {}
        )
        if '--check' not in sys.argv:
            for p, text in new.items():
                p.write_text(text, encoding='utf-8', newline='')
        old = any(not p.exists() or text != p.read_text(encoding='utf-8') for p, text in new.items())
        print(f'space.py: {len(rows)} programs read, {len(lost)} not', *lost[:8], sep='\n  ')
        if parts:
            print(f'  {len(parts) // 2} bars come twice, {sum(not q["holes"] for q in parts)} halves have no hole')
        if old:
            print('  data/room.csv is old, or halves.csv')
        return bool(lost or old)
    if '--check' not in sys.argv:
        return print(__doc__)
    bad = wrong(cell, table(path))
    print(f'space.py: {len(files(cell))} programs, {len(bad)} wrong', *bad[:8], sep='\n  ')
    return bool(bad)


def test(cell, rows):
    """Plants mistakes in the table and in what is asked of it."""
    import copy

    n = next(i for i, r in enumerate(rows) if r['levels'].count(':') > 2)
    bad = wrong(cell, rows)
    print(f'space.py: {len(bad)} mistakes without a planted one', *bad[:4], sep='\n  ')
    seen = []
    for what, change in (
        ('a program was not read', lambda L: L.pop(n)),
        ('a cutter of a program was not read', lambda L: L[n].update(levels=L[n]['levels'].split(' ', 1)[1])),
        ('a cutter that needs no time', lambda L: L[n].update(seconds='E10:0.0 ' + L[n]['seconds'].split(' ', 1)[1])),
        ('a program that nobody plans', lambda L: L.append(dict(L[n], program='Programs/other_zp.nc'))),
        ('a blank that is 8 mm thicker', lambda L: L[n].update(thicker=f"{float(L[n]['thicker']) + 8:g}")),
        ('a rectangle the wrong way round', lambda L: L[n].update(levels='E10:3,50,0,10,20 ' + L[n]['levels'].split(' ', 1)[1])),
    ):  # fmt: skip
        L = copy.deepcopy(rows)
        change(L)
        seen.append(len(wrong(cell, L)) > len(bad))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}")
    # a flat blank of 100 x 60 mm beside others: nose 60 mm over the board with an end mill that cuts it out
    L, B = [[2.0, -5.0, -5.0, 105.0, 65.0]], bodies(cell, 'E10')
    look = lambda top, x: nb.meets(L, 0.0, B, [('other', x, 0.0, x + 50.0, 60.0, top)], 2.0, 2.0)  # noqa: E731
    stop = {'Head stop'} & {b[0] for b in B}  # it holds an angle head of the long mill, and hangs beside the nose
    for what, top, x, want in (
        ('a low one stands close', 20.0, 121.0, set()),
        ('the nut of the holder', 40.0, 121.0, {'nut of the holder'}),
        ('the nose', 70.0, 135.0, {'Spindle', 'Chip nozzle', *stop}),
        ('only the nozzle', 80.0, 155.0, {'Chip nozzle'}),
        ('far enough', 90.0, 230.0, set()),
        ('the nozzle hangs on one side only', 80.0, -105.0, set()),
        ('the cutter itself', 10.0, 108.0, {'cutter'}),
    ):
        got = {b for b, _, _ in look(top, x)}
        seen.append(got == want)
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {sorted(got)}")
    # a cutter for chamfers of 10 mm, its point 3.2 mm over the board, beside a bar that is 7 mm high
    C = nb.cutter(75.0, 25.0, 5.0, 5.0, True, holder(), [])
    for what, x, want in (('its cone passes over the bar', 5.0, False), ('one mm nearer it does not', 4.0, True)):
        got = nb.meets([[3.2, 0.0, 0.0, 9.0, 0.0]], 0.0, C, [('bar', 9.0 + x, -5.0, 60.0, 5.0, 7.0)], 0.2, 0.9)
        over = nb.shadow([[3.2, 0.0, 0.0, 9.0, 0.0]], 0.0, C, 7.0, 0.2, 0.9)[0][2] > 9.0 + x
        seen.append(bool(got) == want == over)
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {got}")
    print(f'{sum(seen)} of {len(seen)} right')
    return bool(bad) or not all(seen)


if __name__ == '__main__':
    sys.exit(main())
