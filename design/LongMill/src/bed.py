"""Finds a place on the bed of the long mill for every clamp of every blank (finding F172).

The bed has fixed strips across it, every 120 mm. A strip is a slice of a pallet of the mill cell: grooves and threads M5 every 8 mm. Two kinds of clamps
are screwed on it:
block: two jaws press the blank sideways against the back of the next block. Its top is 7 mm over the underside of the blank.
finger: presses down on the edge of a plate that would buckle between two blocks. Only for plates that get holes.
Every blank lies with its long side along the bed. plan.py asks seat() for each of them. Where a tool comes past a long side is read from the milling
programs, which are held back (finding F04), so data/near_sides.csv keeps only those stretches. python design/LongMill/src/bed.py DESIGN reads them again.
"""

import concurrent.futures as cf
import csv
import importlib.util
import math
import os
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
DESIGN = HOME.parent
MILL = DESIGN / 'Mill'
FAR = 99.0


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


own = load('long_work', HOME / 'src/work.py')
mill = own.mill
sys.modules['work'] = mill  # the programs of the mill cell shall count with the cutters of this mill
flanks = load('mill_flanks', MILL / 'src/flanks.py')
S = {r['name']: float(r['value']) for r in table(HOME / 'inputs/bed.csv')}
P = {r['name']: float(r['value']) for r in table(MILL / 'inputs/process.csv')}
P |= {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
E_MOD = {'steel': 210000.0, 'soft': 69000.0}  # N/mm2
LOW = (
    S['block_high'] + S['clear'] - S['board']
)  # no tool may come lower beside a block, over the underside of the blank


# --- where the tools are


def text_of(name):
    """A milling program of this mill, or nothing. work.py keeps them flat in two folders, and the first cuts of a face bear the name of their part twice."""
    name = name.replace('.holes', '.nc')  # the light frame has no program of the line, only a list of its holes
    flat, last = name.partition('/')[2].replace('/', '_'), name.rpartition('/')[2]
    for at in (f'proof/{last}', f'proof/{flat}', f'drilling/{flat}'):
        if (PROGRAMS / 'LongMill' / at).exists():
            return (PROGRAMS / 'LongMill' / at).read_text(encoding='ascii', errors='replace')


def along_the_way(moves):
    """Points at most 2 mm apart where a cutter goes below the top of the blank. A face or a groove passes a long side on its whole way, not only at its two ends."""
    out, last = [], None
    for m in moves:
        now = m[1:4]
        if last and min(now[2], last[2]) < 0:
            n = max(1, math.ceil(math.dist(now, last) / 2))
            out += [tuple(a + (b - a) * i / n for a, b in zip(last, now)) for i in range(n + 1)]
        elif now[2] < 0:
            out.append(now)
        last = now
    return [p for p in out if p[2] < 0]


def holes_of(name, size):
    """[(x, y, radius, height of its lowest point over the underside, is it a point)] of a drilling program."""
    out, text = [], text_of(name)
    if not text:
        return None
    block, tools = mill.read(text)
    if any(abs(a - b) > 0.1 for a, b in zip(block, size)):
        return None
    for (kind, dia), _, moves, holes in tools:
        point = kind in ('spot', 'countersink')
        spots = [(h[0], h[1], h[3], h[4] if len(h) == 5 else 0.0) for h in holes]
        spots += [(*p, 0.0) for p in along_the_way(moves)]
        out += [(x, y, orbit + (flanks.POINT if point else dia) / 2, size[2] + z, point) for x, y, z, orbit in spots]
    return out


def stretches(r):
    """[(side, kind, from, to)] along the blank. side 0 and 1: the two long sides. below: a tool comes past this side lower than a block may stand.
    top: a tool is so near to this side that a finger would be in its way."""
    size = [float(r[k]) for k in 'xyz']
    along = int(size[1] > size[0])  # which of x and y is the long one
    wide = size[1 - along]
    out = []
    if r['kind'] == 'outline':
        text = text_of(r['program'])
        if not text:
            return None
        if flanks.of_outline(text, size)[1 - along] < LOW:
            out += [(k, 'below', 0.0, size[along]) for k in (0, 1)]
        return out + [(k, 'top', 0.0, size[along]) for k in (0, 1)]
    spots = holes_of(r['program'], size)
    if spots is None:
        return None
    for x, y, radius, z, point in spots:
        u, v = (y, x) if along else (x, y)
        for side, free in ((0, v), (1, wide - v)):
            past = radius - free + flanks.OVER  # how far the tool reaches past the side
            up = z + (max(0.0, free - flanks.OVER) if point else 0.0)
            if past > 0 and up < LOW:
                out.append((side, 'below', u - radius, u + radius))
            if free - radius < S['finger_lip'] + S['finger_free']:
                out.append((side, 'top', u - radius - S['finger_free'], u + radius + S['finger_free']))
    return out


def joined(q):
    """Stretches of one side and kind that touch become one."""
    out = []
    for s in sorted((side, kind, round(a, 1), round(b, 1)) for side, kind, a, b in q):
        if out and out[-1][:2] == s[:2] and s[2] <= out[-1][3] + 1:
            out[-1] = (*out[-1][:3], max(out[-1][3], s[3]))
        else:
            out.append(s)
    return out


def at_home(design):
    global PROGRAMS
    PROGRAMS = design


def near_of(r):
    """One row of data/near_sides.csv."""
    size = [float(r[k]) for k in 'xyz']
    q, low = [] if r['stands'] == 'end' else stretches(r), [FAR, FAR]
    if q is not None and r['stands'] != 'end':
        low = (flanks.of_outline if r['kind'] == 'outline' else flanks.of_holes)(text_of(r['program']), size) or low
    w = size[0] >= size[1]
    text = lambda side, kind: ' '.join(f'{a:g}:{b:g}' for k, n, a, b in joined(q or []) if (k, n) == (side, kind))  # fmt: skip  # noqa: E731
    return dict(program=r['program'], long=f'{math.floor(min(FAR, low[w]) * 10) / 10:g}', short=f'{math.floor(min(FAR, low[not w]) * 10) / 10:g}',
                read=int(q is not None), below_left=text(0, 'below'), below_right=text(1, 'below'), top_left=text(0, 'top'), top_right=text(1, 'top'))  # fmt: skip


def read_programs(design):
    """Writes data/near_sides.csv: one row for each blank that comes on the bed, with the stretches of its long sides."""
    todo = [r for r in table(HOME / 'data/work.csv') if r['stands'] in ('bed', 'end') and float(r['seconds'])]
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 4)), initializer=at_home, initargs=(design,)) as ex:
        rows = list(ex.map(near_of, todo, chunksize=16))
    unread = [r['program'] for r in rows if not r['read']]
    with open(HOME / 'data/near_sides.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(len(rows), 'programs,', len(unread), 'not at hand or of another issue:', ' '.join(unread[:4]))
    if unread:  # nobody knows where a tool passes low beside these, so no clamp has a place there
        sys.exit(1)


# --- where the clamps are


def spans(text):
    return [tuple(float(v) for v in q.split(':')) for q in text.split()]


NEAR = {}
if (HOME / 'data/near_sides.csv').exists():
    for _r in table(HOME / 'data/near_sides.csv'):
        NEAR[_r['program']] = dict(_r, below=[spans(_r['below_left']), spans(_r['below_right'])], top=[spans(_r['top_left']), spans(_r['top_right'])])  # fmt: skip


def turned(q, long):
    """The stretches of a blank that lies the other way round."""
    return [[(long - b, long - a) for a, b in side] for side in reversed(q)]


def wants(r, end=False):
    """How a blank has to be held: (block or finger, number of strips with clamps), or the reason why it cannot be."""
    near = NEAR[r['program']]
    size = sorted((float(r['x']), float(r['y'])), reverse=True)
    high = float(r['z'])
    if end:  # a bar on its wider side
        size, high = (float(r['z']), max(float(r['x']), float(r['y']))), min(float(r['x']), float(r['y']))
    long, wide = size
    n = 1 if long < S['strip_each'] + 2 * reach('block') + 2 else 2
    n = max(n, 1 + int(long // S['span']))
    force = mill.need(r, wide, high, min(high, P['clamp_mm'])) if not end else 0.0
    blocks = max(n, math.ceil(force / (2 * P['clamp_N'])))
    press = 2 * P['clamp_N'] * blocks
    bears = math.pi**2 * E_MOD[r['metal']] * long * high**3 / (12 * 0.9 * wide * wide)
    if high >= 2 and bears >= 1.5 * press:
        return 'block', blocks
    if r['kind'] == 'holes' and not end:
        return 'finger', max(n, math.ceil(force / (2 * S['finger_N'])))
    return 'it would buckle', 0


def reach(kind):
    """How far the clamps of a strip press to both sides of its middle."""
    return S['jaw_at'] + S['jaw_wide'] / 2 if kind == 'block' else S['finger_wide'] / 2


def strips(first):
    return [first + S['strip_each'] * i for i in range(int(S['strips']))]


def usable(kind, near, at, long, first):
    """Middles of the strips on which this blank can be held on both sides when it begins at `at`. near['free']: mm that stay free of clamps in front and behind."""
    out, press = [], reach(kind)
    half = (S['block_wide'] if kind == 'block' else S['finger_wide']) / 2 + 0.5
    for c in strips(first):
        u = c - at
        # at an end where a tool comes lower than the blocks they may not stand out past it
        press_ = half if kind == 'block' and float(near.get('short', FAR)) < LOW else press
        front, behind = near.get('free', (0, 0))
        if u - press_ < 1 or u + press_ > long - 1 or u - half < front or u + half > long - behind:
            continue
        if any(a < u + half and b > u - half for side in near['below' if kind == 'block' else 'top'] for a, b in side):
            continue
        # and nothing may come past the side of the plate where the body of the finger stands
        body = S['strip_wide'] / 2 - S['finger_step'] + S['finger_free'] - 0.01
        if kind == 'finger' and any(a < u + body and b > u - body for side in near['below'] for a, b in side):
            continue
        out.append(c)
    return out


def seat(kind, n, near, start, long, first, last):
    """The first place from `start` on where n strips can hold a blank. (at, [middle of each strip]) or nothing."""
    at = start
    while at + long <= last + 1e-6 and at < start + S['strip_each']:
        on = usable(kind, near, at, long, first)
        if len(on) >= n:
            return at, [on[0]] if n == 1 else [on[round(i * (len(on) - 1) / (n - 1))] for i in range(n)]
        at += 1
    return None


def beside(kind, wide):
    """From the left side of a blank to the left side of the next one."""
    if kind == 'block':
        return math.ceil((wide + S['play'] + S['block_deep']) / S['raster'] - 1e-9) * S['raster']
    return math.ceil((wide + 2 * S['finger_out'] + 2) / S['raster'] - 1e-9) * S['raster']


if __name__ == '__main__':
    read_programs(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DESIGN)
