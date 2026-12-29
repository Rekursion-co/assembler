"""Finds a place on the bed of the long mill for every clamp of every blank (finding F172).

The bed has fixed strips across it, every 120 mm. A strip is a slice of a pallet of the mill cell: grooves and threads M5 every 8 mm. Two kinds of clamps
are screwed on it:
block: two jaws press the blank sideways against the back of the next block. Its top is 7 mm over the underside of the blank.
finger: presses down on the edge of a plate that would buckle between two blocks. Only for plates that get holes.
Every blank lies with its long side along the bed. plan.py asks seat() for each of them. Where a tool comes past a long side is read from the milling
programs, which are held back (finding F04), so data/near_sides.csv keeps only those stretches. python design/LongMill/src/bed.py DESIGN reads them again.
"""

import csv
import importlib.util
import json
import math
import pathlib
import re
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


def holes_of(name, size):
    """[(x, y, radius, height of its lowest point over the underside, is it a point)] of a drilling program or of a tube of the frame."""
    out = []
    if name.endswith('.holes'):
        no, axis = re.match(r'Programs/Frame/(\d+)_(\w)', name).groups()
        part = next(r for r in FRAME if r['no'] == no)
        low = SOURCE[int(part['ids'].split()[0])][1:4]
        k = 'xyz'.index(axis)
        into = -1 if name.split('_')[-1][1] == 'n' else 1
        for h in HOLES:
            if (h['item'], h['axis'], int(float(h['into']))) == (no, axis, into):
                at = [float(h[c]) - low[i] for i, c in enumerate('xyz') if i != k]
                out.append((*at, float(h['dia']) / 2, size[2] - float(h['depth']), False))
                out.append((*at, 2.5, size[2] - 2.5, True))
                if float(h['cbore'] or 0):
                    out.append((*at, float(h['cbore']) / 2, size[2] - float(h['cbore_depth'] or 1), False))
        return out
    file = PROGRAMS / name
    if not file.exists():
        return None
    block, tools = mill.read(file.read_text(encoding='ascii', errors='replace'))
    if any(abs(a - b) > 0.1 for a, b in zip(block, size)):
        return None
    for (kind, dia), _, moves, holes in tools:
        point = kind in ('spot', 'countersink')
        spots = [(h[0], h[1], h[3], h[4] if len(h) == 5 else 0.0) for h in holes]
        spots += [(m[1], m[2], m[3], 0.0) for m in moves if m[3] < 0]
        out += [(x, y, orbit + (flanks.POINT if point else dia) / 2, size[2] + z, point) for x, y, z, orbit in spots]
    return out


def stretches(r, more):
    """[(side, kind, from, to)] along the blank. side 0 and 1: the two long sides. below: a tool comes past this side lower than a block may stand.
    top: a tool is so near to this side that a finger would be in its way."""
    size = [float(r[k]) for k in 'xyz']
    along = int(size[1] > size[0])  # which of x and y is the long one
    wide = size[1 - along]
    out = []
    if r['kind'] == 'outline':
        file = PROGRAMS / 'LongMill/proof' / r['program'].split('/')[-1]
        low = (
            flanks.of_outline(file.read_text(encoding='ascii', errors='replace'), size) if file.exists() else [8.0, 8.0]
        )
        if low[1 - along] + more < LOW:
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
            if past > 0 and up + more < LOW:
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


def read_programs(design):
    """Writes data/near_sides.csv: one row for each blank that comes on the bed, with the stretches of its long sides."""
    global PROGRAMS, FRAME, HOLES, SOURCE
    PROGRAMS = design
    FRAME, HOLES = table(DESIGN / 'Frame/parts.csv'), table(DESIGN / 'Frame/holes.csv')
    SOURCE = json.loads((DESIGN / 'data/frame_source.json').read_text())
    notes = {r['key']: r['note'] for r in table(DESIGN / 'Outlines/index.csv')}
    rows, unread = [], []
    for r in table(HOME / 'data/work.csv'):
        if r['stands'] not in ('bed', 'end') or float(r['seconds']) == 0:
            continue
        outline = r['kind'] == 'outline'
        more = flanks.thicker(r['program'], notes.get(r['part'], '')) if outline else 0
        size = [float(r[k]) for k in 'xyz']
        q = [] if r['stands'] == 'end' else stretches(r, more)
        low = [FAR, FAR]
        if q is None:
            unread.append(r['program'])
        elif outline:
            file = design / 'LongMill/proof' / r['program'].split('/')[-1]
            low = (
                flanks.of_outline(file.read_text(encoding='ascii', errors='replace'), size)
                if file.exists()
                else [8.0, 8.0]
            )
        elif not r['program'].endswith('.holes'):
            low = flanks.of_holes((design / r['program']).read_text(encoding='ascii', errors='replace'), size) or low
        w = size[0] >= size[1]
        text = lambda side, kind: ' '.join(
            f'{a:g}:{b:g}' for k, n, a, b in joined(q or []) if (k, n) == (side, kind)
        )  # noqa: E731, B023
        rows.append(dict(program=r['program'], thicker=more, long=f'{math.floor(min(FAR, low[w] + more) * 10) / 10:g}', short=f'{math.floor(min(FAR, low[not w] + more) * 10) / 10:g}',
                         read=int(q is not None), below_left=text(0, 'below'), below_right=text(1, 'below'), top_left=text(0, 'top'), top_right=text(1, 'top')))  # fmt: skip
    with open(HOME / 'data/near_sides.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(len(rows), 'programs,', len(unread), 'not at hand or of another issue:', ' '.join(unread[:4]))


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
    high = float(r['z']) + float(near['thicker'])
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
    """Middles of the strips on which this blank can be held on both sides when it begins at `at`."""
    out, press = [], reach(kind)
    half = (S['block_wide'] if kind == 'block' else S['finger_wide']) / 2 + 0.5
    for c in strips(first):
        u = c - at
        # at an end where a tool comes lower than the blocks they may not stand out past it
        press_ = half if kind == 'block' and float(near.get('short', FAR)) < LOW else press
        if u - press_ < 1 or u + press_ > long - 1:
            continue
        if any(a < u + half and b > u - half for side in near['below' if kind == 'block' else 'top'] for a, b in side):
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
