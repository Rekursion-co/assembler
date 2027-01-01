"""Packs every side of every part that the cell can mill on pallets. Writes data/pallets.csv, clamps.csv, sheet.csv, fillings.csv, parts_in_reach.csv, reach.csv and leaves.csv, the parts that the cell does not make, each with the reason. shop.py says who makes them.

python design/Mill/src/plan.py [--keep] [--better SECONDS] [--leaves]. --better looks for better weights than LIKE and writes nothing. --leaves only writes leaves.csv.
--keep: only a few parts have come or gone. All pallets stay as they are, but for those that lose a blank or get a new one, and those where the probe needs more room.
Needs in data/: work.csv of work.py, sides.csv of sides.py, flanks.csv of flanks.py, room.csv of space.py, proof.csv of outlineproof.py or of `verify mill proof`, and drilled.csv of drillproof.py.
A part belongs to the cell only if all its sides do. Each pallet holds one metal, because chips of steel and aluminium must not mix.
The work needs more kinds of cutters than the disc holds, and a person changes them. So the kinds are sorted into a few fillings of the disc, as few as possible,
and each pallet needs only the cutters of one of them. Pallets with the same filling follow each other. design/Control/disc.py counts what a person changes.
Places are counted from the left front corner of the pallet: u along its long side, v away from the aisle, in mm.
Blanks of very different heights do not go together everywhere: the spindle is wider than the gap between two blanks, see space.py and finding F214. So the rows stand by height, the lowest in front.
Blanks stand in rows. Each row leans on a bar in front of it. The bar behind it carries the clamps, one or more for each blank.
A part has several sides, and each piece of metal is in one place only. sides.csv says which side comes before which one, and a person turns the piece over between two loads of the cell:
while three pallets are in the cell the other three are filled, so the next side comes two loads later at the soonest. sheet.csv is the list for that person: which piece goes where,
which side is up, and on which pallet it comes back. Each piece has a number that is written on its blank.
"""

import bisect
import collections
import copy
import csv
import functools
import itertools
import json
import math
import pathlib
import random
import re
import sys
import time

import space
from work import DONE, need

HOME = pathlib.Path(__file__).resolve().parents[1]
ROOM = {'outline': (468.0, 236.0), 'holes': (500.0, 240.0)}
SIDE = 16.0  # beside blanks that are milled all round, for the cutter. Blanks that only get holes may reach the ends
TALL = 192.0  # height of the blank and length of the cutter below its holder: the spindle has no more travel
METALS = 'steel', 'soft'  # in this order
SHELVES = 3  # in the store
APART = 2  # jobs from one side of a piece to the next one: three pallets are in the cell while a person fills the other three
ROW = 440.0  # mm of a row that blanks and the gaps between them can use, more or less
POCKETS = 15  # and one for the probe
SHORT = 20_000  # moves with which fillings() looks whether so many fillings could be enough
LONG = 200_000  # and with which it looks again when that came near
HIGH = 100.0  # the carriage of the spindle passes 107 mm over the board, and the shelves have no more room
HALF = 46.0  # with a short cutter the nose of the spindle comes down to 48 mm over the board. Blanks up to here never meet it
TALL_ROOM = 95.0  # a higher blank fills the shelf up to the next pallet: the place above it stays empty
STRIP, LOW = (
    32.0,
    67.0,
)  # in the front strip the arm passes over the blanks when it fetches the pallet above, if they are not higher


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


CELL, UNDER = (
    'Mill',
    0.0,
)  # the long mill sets its own name and the mm by which a pallet lifts a blank there, and uses pack()
FINDS = None  # the long mill also asks its control program whether the probe finds every blank of these rows
PROOF = {r['program']: r for r in table(HOME / 'data/proof.csv')}
DRILLED = {r['program']: r for r in table(HOME / 'data/drilled.csv')}  # of drillproof.py
FLANKS = {r['program']: r for r in table(HOME / 'data/flanks.csv')}
LASTS = space.seconds(CELL)  # {program: s}, with the drives of the cell
P = {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
B = {r['name']: float(r['value']) for r in table(HOME / 'inputs/pallet.csv')}
SPRING = {'steel': 210000.0, 'soft': 69000.0}  # N/mm2
HEAVY = {'steel': 7.85e-6, 'soft': 2.7e-6}  # kg/mm3
OWN = json.loads((HOME / 'pallet/data/weights.json').read_text())  # kg of a pallet with its front stop and of a bar
BARS = int(
    next(float(r['pieces']) for r in table(HOME / 'inputs/more.csv') if r['item'] == 'bars with clamps')
)  # for six pallets: three in the cell, and three that a person fills
AT_ONCE = 6  # pallets: three in the cell and three that a person fills
RESERVE = 1.1  # so much more than twice the push of the cutter the clamps shall hold, where one more finds a place
SCREWS = [B['clamp_first'] + B['clamp_each'] * i for i in range(int(B['clamps']))]


def behind(deep):
    """From the front of a row to the front of the next one: the bar with its jaws all the way back, on the next groove."""
    return math.ceil((deep + B['bar_deep'] + B['play']) / B['raster'] - 1e-9) * B['raster']


def lone(rows):
    """[(where the bar before it ends, its stop face)] of each bar that presses on nothing. --keep may take away all blanks in front of a row, and this row still leans on the bar behind them."""
    out, at = [], B['stop_deep']
    for row in sorted(rows, key=lambda row: row['v']):
        if row['v'] > at + 1e-6:
            out.append((at, row['v']))
        at = row['v'] + behind(row['deep'])
    return out


def places(r):
    """How this blank can stand on a pallet: [(along u, along v, number of clamps, marks)], the best way first.
    Marks: ',90' if it is turned, because a tool would touch a bar beside its long side."""
    long, short = max(float(r['x']), float(r['y'])), min(float(r['x']), float(r['y']))
    row, out = FLANKS[r['program']], []
    high = float(r['z']) + float(row['thicker'])
    if high < B['thin']:
        return out
    # what no one could read counts like the outline programs: they never come lower than 8 mm
    for a, b, low, marks in ((long, short, row['long'], ''), (short, long, row['short'], ',90')):
        if float(low or 8) + B['board'] < B['bar_high'] + B['clear'] or B['stop_deep'] + behind(b) > B['wide']:
            continue
        if r['program'] in space.room(CELL) and space.bars_meet(CELL, r['program'], short, bool(marks), b):
            continue
        push = need(r, b, high, min(high, P['clamp_mm'])) / P['clamp_N']
        least = max(math.ceil(push), 1 + int(a // B['turn_mm']))
        touch = min(a, B['jaw_wide']) * (min(B['board'] + high, B['jaw_top']) - B['board'] - 0.2)  # mm2 below a jaw
        bears = (
            math.pi**2 * SPRING[r['metal']] * a * high**3 / (12 * 0.9 * b * b)
        )  # a thin sheet that is pressed from the side
        if touch * B['crush'] < P['clamp_N']:
            continue
        for n in sorted({least, max(least, math.ceil(RESERVE * push))}, reverse=True):
            if bears < 1.5 * n * P['clamp_N'] or n > B['row_clamps']:
                continue
            box = reach(r['program'], short, bool(marks))
            if not isinstance(box, str) and box[1] <= B['wide'] - behind(b) and box[3] >= B['stop_deep']:
                if seat(r['kind'], 0.0, a, n, box):
                    out.append((a, b, n, marks, box))
                    break
    return out


def reach(program, short, turned):
    """Where on the pallet the corner of this blank may stand, or words why the cutters do not come to it. On the bed of the long mill it is the pallet that has to stand right, so here only the heights count."""
    box = space.fits(CELL, program, short, turned, UNDER)
    return box if CELL == 'Mill' or isinstance(box, str) else [-9e9, -9e9, 9e9, 9e9]


def seat(kind, start, a, n, box):
    """The first place from `start` on where n clamps meet a blank of length a. (u, [u of each clamp]) or nothing.
    box: where its corner may stand, because the axes end beyond."""
    first, last = (SIDE, B['long'] - SIDE) if kind == 'outline' else (0.0, B['long'])
    u = max(start, first, box[0])
    half = B['jaw_wide'] / 2 + 1
    while u + a <= last + 1e-6 and u <= box[2] + 1e-6:
        if a >= 2 * half:
            on = [s for s in SCREWS if u + half <= s <= u + a - half]
        else:  # narrower than a jaw, which may stand over into the gaps
            on = [s for s in SCREWS if abs(s - u - a / 2) <= 1.5]
        if len(on) >= n:
            if n == 1:
                return u, [min(on, key=lambda s: abs(s - u - a / 2))]
            return u, [on[round(i * (len(on) - 1) / (n - 1))] for i in range(n)]
        u += 1
    return None


def why_not(r, out):
    """The reason why the cell cannot take this side, or nothing."""
    x, y, z = float(r['x']), float(r['y']), float(r['z']) + float(FLANKS.get(r['program'], {}).get('thicker', 0))
    if r['hand'] == 'too big':
        return 'too big'
    if r['hand'] == DONE:
        return 'nothing to cut'
    if max(x, y) > ROOM[r['kind']][0] or min(x, y) > ROOM[r['kind']][1]:
        return 'too big'
    if float(r['seconds']) == 0:
        # a side with holes by hand only never comes into the cell
        return 'nothing to cut' if r['kind'] == 'holes' else 'no cutter reaches it'
    if any(z + out[q.split(':')[0]] > TALL for q in r['cutters'].split()):
        return 'cutter too long over so high a blank'
    if r['kind'] == 'outline':  # what the second reader saw, on a finer grid than work.py
        saw = PROOF[r['program']]
        if saw['faults'] or float(saw['over_mm3']) > 5:
            return 'its program failed the test'
        if float(saw['left_mm3']) > max(20, 0.03 * float(saw['cut_mm3'])):
            return 'metal stays behind'
    elif r['program'] not in DRILLED or DRILLED[r['program']]['faults']:
        return 'its program failed the test'
    if z > HIGH:
        return 'too high'
    if r['program'] not in space.room(CELL):
        return 'nobody knows how low the spindle comes'
    if not places(r):
        ends = [reach(r['program'], min(x, y), turned) for turned in (False, True)]
        return ends[0] if all(isinstance(e, str) for e in ends) else 'no place for the clamps'
    return ''


def fillings(sets):
    """As few sets of cutters as possible, none larger than the disc, so that each of the given sets lies in one of them. Tries random moves that get rarer, always the same ones."""
    kinds = sorted({c for s in sets for c in s})
    sets = sorted({tuple(sorted(s)) for s in sets}, key=lambda s: (-len(s), s))
    sets = [s for i, s in enumerate(sets) if not any(set(s) < set(b) for b in sets[:i])]
    for many in range(math.ceil(len(kinds) / POCKETS), len(sets) + 1):
        near = 9
        for seed in range(16):
            moves = SHORT if seed < 4 else LONG
            if seed >= 4 and near > 3:
                break
            rng = random.Random(seed)
            on = [rng.randrange(many) for _ in sets]
            count = [collections.Counter() for _ in range(many)]
            for s, k in zip(sets, on):
                count[k].update(s)
            size = [len(c) for c in count]
            over = lambda n: max(0, n - POCKETS)
            left = sum(map(over, size))
            for i in range(moves):
                if not left:
                    return [set(c) for c in count if c]
                j, k = rng.randrange(len(sets)), rng.randrange(many)
                o = on[j]
                if k == o:
                    continue
                less = sum(count[o][c] == 1 for c in sets[j])
                more = sum(c not in count[k] for c in sets[j])
                gain = over(size[o] - less) - over(size[o]) + over(size[k] + more) - over(size[k])
                bad = gain + 0.05 * (more - less)
                if bad <= 0 or rng.random() < math.exp(-bad / (1.02 - i / moves)):
                    for c in sets[j]:
                        count[o][c] -= 1
                        if not count[o][c]:
                            del count[o][c]
                    count[k].update(sets[j])
                    size[o], size[k], on[j], left = size[o] - less, size[k] + more, k, left + gain
                    near = min(near, left)
    raise ValueError('a blank needs more cutters than the disc holds')


def in_line(discs):
    """The fillings of each metal in the order in which a person changes the fewest cutters, also between steel and aluminium."""
    change = lambda L: sum(len(b - a) for a, b in zip(L, L[1:]))
    ways = {m: list(itertools.permutations(L)) if len(L) < 7 else [tuple(L)] for m, L in discs.items()}
    best = min(itertools.product(*(ways[m] for m in METALS if m in ways)), key=lambda q: change(sum(q, ())))
    return dict(zip((m for m in METALS if m in ways), best))


def clash(p, q, loose=0.0):
    """Would the spindle hit blank q while it cuts blank p? Both lie on the same pallet. loose: mm that do not count, because the places in pallets.csv are rounded."""
    for x0, y0, x1, y1 in space.shadows(CELL, p['program'], p['short'], p['turned'], UNDER, UNDER + q['high']):
        if x0 < q['u'] + q['a'] - p['u'] - loose and x1 - loose > q['u'] - p['u'] and y0 < q['v'] + q['b'] - p['v'] - loose and y1 - loose > q['v'] - p['v']:  # fmt: skip
            return True
    return False


_CLEAR = {}


def alone(rows, loose=0.0):
    """Does the spindle reach every blank of these rows without hitting another one? Pairs that were looked at before are not looked at again."""
    L = [s for row in rows for s in row['sides']]
    for i, p in enumerate(L):
        for q in L[i + 1 :]:
            key = (p['program'], p['turned'], q['program'], q['turned'], round(q['u'] - p['u'], 2), round(q['v'] - p['v'], 2), loose)  # fmt: skip
            if key not in _CLEAR:
                _CLEAR[key] = not clash(p, q, loose) and not clash(q, p, loose)
            if not _CLEAR[key]:
                return False
    return True


def laid(rows):
    """The rows with their places, the lowest in front: the arm passes over them, and no low blank stands behind a high one where the spindle could not reach it.
    Nothing if they do not fit on a pallet."""
    out, at = [], B['stop_deep']
    for row in sorted(rows, key=lambda row: max(s['high'] for s in row['sides'])):
        if at + behind(row['deep']) > B['wide']:
            return None
        if any(not s['box'][1] - 1e-6 <= at <= s['box'][3] + 1e-6 for s in row['sides']):
            return None
        out.append(dict(row, v=at, sides=[dict(s, v=at) if s.get('v') != at else s for s in row['sides']]))
        at += behind(row['deep'])
    return out


@functools.cache
def apart(p, p_turned, p_high, p_size, p_short, q, q_turned, q_high, q_size, q_short):
    """Free width between two blanks of a row, p on the left."""
    right = space.gaps(CELL, p, p_short, p_turned, UNDER, UNDER + q_high, p_size)[1]
    left = space.gaps(CELL, q, q_short, q_turned, UNDER, UNDER + p_high, q_size)[0]
    return max(P['gap'], right, left)


def between(p, q):
    name = lambda s: (s['program'], s['turned'], s['high'], (s['a'], s['b']), s['short'])  # noqa: E731
    return apart(*name(p), *name(q))


class Pallet:
    """Rows of blanks on one pallet. It only takes what stands well there."""

    def __init__(self, may_be_high):
        self.rows, self.kg, self.high, self.may_be_high = [], OWN['pallet'], 0.0, may_be_high
        self.cut, self.pieces = set(), set()

    def deep_left(self):
        return B['wide'] - B['stop_deep'] - sum(behind(r['deep']) for r in self.rows)

    def empty_above(self, rows=None):
        rows = self.rows if rows is None else rows
        front = [s['high'] for row in rows if row['v'] < STRIP for s in row['sides']]
        return max(s['high'] for row in rows for s in row['sides']) > TALL_ROOM or max(front, default=0.0) > LOW

    def takes(self, s, i=None):
        """Puts a blank into row i, or into a new one. True if it stands there."""
        if self.kg + s['kg'] + (OWN['bar'] if i is None else 0) > B['full_kg']:
            return False
        if UNDER + max(self.high, s['high']) > min(
            space.flies(CELL, c) for c in self.cut | s['cut'] | ({'P'} if CELL == 'Mill' else set())
        ):  # the probe goes over every pallet first
            return False
        for a, b, n, marks, box in s['ways']:
            new = dict(s, a=a, b=b, marks=marks, turned=bool(marks), box=box, n=n)
            if i is None:
                if behind(b) > self.deep_left():
                    continue
                start, row, others = 0.0, dict(deep=b, clamps=0, sides=[]), self.rows
            else:
                row, others = self.rows[i], self.rows[:i] + self.rows[i + 1 :]
                if not row['deep'] - B['row_mm'] <= b <= row['deep'] or row['clamps'] + n > B['row_clamps']:
                    continue
                start = max(q['u'] + q['a'] + between(q, new) for q in row['sides'])
            for _ in range(4):  # further and further to the right, where the other rows leave room
                at = seat(s['kind'], start, a, n, box)
                if not at:
                    break
                one = dict(new, u=at[0], on=at[1])
                rows = laid([*others, dict(row, clamps=row['clamps'] + n, sides=[*row['sides'], one])])
                if rows is None:
                    break
                if alone(rows) and (self.may_be_high or not self.empty_above(rows)) and not (CELL == 'LongMill' and dark(rows)) and (not FINDS or FINDS(rows)):  # fmt: skip
                    self.rows = rows
                    self.kg += s['kg'] + (OWN['bar'] if i is None else 0)
                    self.high = max(self.high, s['high'])
                    self.cut |= s['cut']
                    self.pieces.add(s['piece'])
                    return True
                start = at[0] + 15
        return False


def hides(front, back):
    """Does a high blank keep the light of the probe from its receiver while it touches a lower one? The receiver of the long mill looks along the bed from the front wall. Boxes: x0, y0, x1, y1, top, y along the bed.
    The probe shines 34 mm or less over the upper face of a blank while it touches one of its sides, and the way of the light goes up by a tenth or more. design/src/cellsight.py looks at the exact ways afterwards."""
    return front[1] < back[1] and front[0] < back[2] + 27 and back[0] - 27 < front[2] and front[4] > back[4] + 22 + 0.1 * max(0.0, back[1] - front[3])  # fmt: skip


def dark(rows):
    """Does one blank of a pallet hide another one? In the long mill its long side lies along the bed."""
    B = [(row['v'], q['u'], row['v'] + q['b'], q['u'] + q['a'], q['high']) for row in rows for q in row['sides']]
    return any(hides(a, b) for a in B for b in B)


class Shop:
    """What was cut already, and what can come next. Time counts in jobs: a person brings three pallets at once."""

    def __init__(self, good):
        self.left = collections.defaultdict(dict)  # piece -> {program: side}
        for s in good:
            self.left[s['piece']][s['program']] = s
        self.done, self.last = (
            collections.defaultdict(dict),
            {},
        )  # piece -> {program: job}, piece -> job of its last side

    def next(self, metal, job):
        """All sides that a person can put on a pallet now. A piece that was cut in the job before still lies in the cell while the pallets of this one are filled."""
        out = []
        for piece, L in self.left.items():
            if not L or self.last.get(piece, -9) > job - APART:
                continue
            stage = min(s['stage'] for s in L.values())
            for n, s in L.items():
                if s['metal'] == metal and s['stage'] == stage and not (s['after'] and s['after'] in L):
                    out.append(s)
        return out

    def take(self, pallets, job):
        for p in pallets:
            for row in p.rows:
                for s in row['sides']:
                    del self.left[s['piece']][s['program']]
                    self.done[s['piece']][s['program']] = self.last[s['piece']] = job

    def count(self):
        return sum(map(len, self.left.values()))

    def begun(self):
        return sum(bool(L) and piece in self.last for piece, L in self.left.items())


def bars_left(before, new):
    """How many bars the last of these new pallets may still get. before: bars of each pallet that came earlier, new: those of this job.
    Any six pallets in a row have to get along with the bars that there are, in whatever order this job goes into the store. And the next job must find enough of them to begin.
    """
    free = BARS * 9 // 16 - sum(new)
    top = sorted(new, reverse=True)
    for k in range(1, len(new) + 1):
        free = min(free, BARS - sum(before[-(AT_ONCE - k) :]) - sum(top[:k]))
    return min(free, BARS - 4 - sum(before[-(AT_ONCE - 1 - len(new)) :]) - sum(new))


def job_of(pool, disc, many, like, before, stand=()):
    """Up to three pallets from these sides, with the cutters of one filling. many: piece -> sides that are still to come, and more for a piece that was begun. like: weights of what counts.
    before: how many bars each pallet of the jobs before has. stand: sizes of reamer and boring head that stand in the disc now.
    """
    pool = [s for s in pool if s['cut'] <= disc]
    out, used, sizes = [], set(), {}
    fits = lambda s: s['piece'] not in used and all(
        sizes.get(k) in (None, v) for k, v in s['sized'].items()
    )  # noqa: E731

    def put(s):
        used.add(s['piece'])
        for k, v in s['sized'].items():
            sizes[k] = v

    for _ in range(SHELVES):
        p = Pallet(not any(q.empty_above() for q in out))
        dead = set()
        while p.deep_left() > 20 and bars_left(before, [len(q.rows) for q in (*out, p)]) > 0:
            # how well would a row of each depth be filled?
            free = [s for s in pool if fits(s) and p.kg + s['kg'] < B['full_kg']]
            ways = sorted(((w[1], w[0] + P['gap'], s) for s in free for w in s['ways'] if behind(w[1]) <= p.deep_left()), key=lambda q: q[0])  # fmt: skip
            if not ways:
                break
            deeps = [q[0] for q in ways]
            best = None
            for d in sorted(set(deeps) - dead):
                L = ways[bisect.bisect_left(deeps, d - B['row_mm']) : bisect.bisect_right(deeps, d)]
                seen, long, chain, new, k = set(), 0.0, 0.0, 0, 0
                for _, a, s in sorted(L, key=lambda q: -many[q[2]['piece']]):
                    if s['piece'] in seen or k >= B['row_clamps']:
                        continue
                    seen.add(s['piece'])
                    long, chain, new, k = long + a, chain + many[s['piece']], new + len(s['cut'] - p.cut), k + 1
                    if long > ROW:
                        break
                if long > ROW + 40:
                    long = ROW
                rest = p.deep_left() - behind(d)
                mark = min(long, ROW) / ROW + like['deep'] * d / 100 + like['chain'] * chain / k / 10 - like['new'] * new / k + like['rest'] * (rest < 12)  # fmt: skip
                if best is None or mark > best[0]:
                    best = mark, d
            if best is None:
                break
            d = best[1]
            L = [s for s in free if any(d - B['row_mm'] <= w[1] <= d for w in s['ways'])]
            other = lambda s: any(
                sizes.get(k, stand.get(k) if stand else v) != v for k, v in s['sized'].items()
            )  # noqa: E731
            order = lambda s: (like['size'] * other(s) + len(s['cut'] - p.cut) * like['new'] * 3 - many[s['piece']] * like['chain'] / 3 - s['ways'][0][0] * like['long'] / 100 + abs(s['high'] - p.high) * like['high'] / 50 * bool(p.rows), s['program'], s['piece'])  # fmt: skip
            L.sort(key=order)
            row = None
            for s in L:
                if not fits(s):
                    continue
                if row is None:  # the first one that finds a place opens the row
                    if p.takes(dict(s, ways=[w for w in s['ways'] if d - B['row_mm'] <= w[1] <= d])):
                        row = s['program'], s['piece']
                        put(s)
                    continue
                i = next(i for i, r in enumerate(p.rows) if any((q['program'], q['piece']) == row for q in r['sides']))
                if p.rows[i]['clamps'] >= B['row_clamps'] or p.rows[i]['sides'][-1]['u'] + p.rows[i]['sides'][-1]['a'] > ROW:  # fmt: skip
                    break
                if p.takes(s, i):
                    put(s)
            if row is None:  # nobody of this depth finds a place here
                dead.add(d)
        if not p.rows:
            break
        out.append(p)
    out.sort(key=lambda p: not p.empty_above())
    return out


def worth(pallets):
    """How well a job is used: a full pallet counts 1."""
    room = B['wide'] - B['stop_deep']
    return sum(behind(r['deep']) / room * min(1.0, sum(s['a'] + P['gap'] for s in r['sides']) / ROW) for p in pallets for r in p.rows)  # fmt: skip


def sizes_of(pallets):
    """The sizes of reamer and boring head that this job asks for."""
    return {k: v for p in pallets for r in p.rows for s in r['sides'] for k, v in s['sized'].items()}


def line_of(good, discs, like):
    """All jobs one after the other: [(metal, number of the filling, pallets, pieces begun, number of the job)], and how often the cell has to wait for a person who turns pieces over: there a number is left out."""
    shop, jobs, wait, job, stand = Shop(good), [], 0, 0, {}
    for metal in [m for m in METALS if m in discs]:
        now = 0
        while any(s['metal'] == metal for L in shop.left.values() for s in L.values()):
            pool = shop.next(metal, job)
            if not pool:
                wait, job = wait + 1, job + 1
                continue
            many = {k: len(L) + like['begun'] * (k in shop.last) for k, L in shop.left.items()}
            before = [len(p.rows) for q in jobs[-AT_ONCE:] for p in q[2]]
            got = job_of(pool, discs[metal][now], many, like, before, stand)
            if worth(got) < like['stay'] * SHELVES:
                all_ = [(worth(q) + like['home'] * (k == now) if q else -1.0, -k, q) for k, d in enumerate(discs[metal]) for q in [got if k == now else job_of(pool, d, many, like, before, stand)]]  # fmt: skip
                mark, k, got = max(all_, key=lambda q: q[:2])
                now = -k
            if not got:
                raise ValueError(
                    f"{pool[0]['program']} finds no place on an empty pallet, and why_not() should have said so"
                )
            shop.take(got, job)
            stand = stand | sizes_of(got)
            job += 1
            jobs.append((metal, now, got, shop.begun(), job))
    return jobs, wait


# What counts when a row is chosen: full rows, deep blanks first, pieces with many sides first, few new cutters, no small rest, long blanks first, neighbours of one height, the sizes of reamer and boring head that stand in the disc.
# begun: a piece that was cut before counts as if it had so many sides more, so that fewer lie beside the cell.
# stay: how full a job has to be before nobody looks for another filling. home: what it counts that the disc can stay as it is. Found by better()
LIKE = dict(deep=0.196, chain=1.673, new=0.111, rest=0.014, long=0.218, high=0.264, stay=0.215, home=0.343, size=0.134, begun=1.761)  # fmt: skip
RANGE = dict(deep=(0, 0.6), chain=(0.3, 4), new=(0, 0.4), rest=(0, 0.5), long=(0, 0.6), high=(0, 0.4), stay=(0.15, 0.75), home=(0, 1.0), size=(0, 0.6), begun=(0, 8))  # fmt: skip
LIE = 250  # pieces that may wait beside the cell before they count as work


def pack(sides, discs):
    """All blanks on pallets, for the bed of the long mill: [(metal, number of the filling, Pallet)]. The sides of a piece come in the order of its stages, and no two of them on one pallet.
    How far apart its loads have to be is for the planner of the bed to say."""
    return [(metal, k, p) for metal, k, L, *_ in line_of(sides, discs, LIKE)[0] for p in L]


NO_ROOM = 'no pallet of the last plan has room for it'


def relaid(rows, high, more=(), often=30):
    """The blanks of these rows once more on one pallet, and some more. None: they do not go together.
    Each blank stays in its row and only changes its place there, because the rows were full before. The new ones take what is left.
    """
    all_ = {(s['piece'], s['program']): s['ways'] for row in rows for s in row}
    rng, more = random.Random(sum(map(len, rows))), list(more)
    rows = [[dict(s, ways=[w for w in s['ways'] if bool(w[3]) == s['turned']]) for s in row] for row in rows]

    def with_row(p, row):
        """This pallet with one more row, in the first order that has room."""
        for _ in range(80):
            q = copy.copy(p)
            q.cut, q.pieces = set(p.cut), set(p.pieces)
            for k, s in enumerate(row):
                on = next(i for i, r in enumerate(q.rows) if any(o['program'] == row[0]['program'] and o['piece'] == row[0]['piece'] for o in r['sides'])) if k else None  # fmt: skip
                if not q.takes(s, on):
                    break
            else:
                return q
            rng.shuffle(row)
        return None

    for _ in range(often):
        p = Pallet(True)  # how high it may be counts at the end, when each row lies in its place
        for row in rows:
            p = p and with_row(p, row)
        if p and all(any(p.takes(s, i) for i in (*range(len(p.rows)), None)) for s in more) and (high or not p.empty_above()):  # fmt: skip
            p.may_be_high = high
            for s in (s for row in p.rows for s in row['sides']):
                s['ways'] = all_.get((s['piece'], s['program']), s['ways'])
            return p
        for row in rows:
            rng.shuffle(row)
        rng.shuffle(rows)
        rng.shuffle(more)
    return None


def numbers():
    """{part: numbers of its pieces} in the last plan. A blank keeps the number that a person wrote on it."""
    out = collections.defaultdict(set)
    for r in table(HOME / 'data/sheet.csv'):
        out[r['part']].add(int(r['piece']))
    return {k: sorted(v) for k, v in out.items()}


def again(good):
    """The jobs of the last plan without the blanks that the cell no longer makes, and new ones where a pallet still has room for them. All other pallets stay as they are, so nobody has to play them again.
    A blank that is left out only makes room. New ones go first to pallets that have changed anyway, and no blank that lies there may move for them.
    """
    left = {(s['piece'], s['program']): s for s in good}
    rows, bars, sheet = (table(HOME / f'data/{n}.csv') for n in ('pallets', 'clamps', 'sheet'))
    sets = {int(r['disc']): set(r['cutters'].split()) for r in table(HOME / 'data/fillings.csv')}
    at, on = collections.defaultdict(list), collections.defaultdict(list)
    for r in sheet:
        at[r['pallet']].append(r)
    for r in bars:
        on[r['pallet']].append(r)
    jobs, less, more, moved, crowded = [], set(), set(), set(), []

    def weigh(p):
        L = [s for row in p.rows for s in row['sides']]
        p.kg = OWN['pallet'] + OWN['bar'] * (len(p.rows) + len(lone(p.rows))) + sum(s['kg'] for s in L)
        p.high, p.cut, p.pieces = max((s['high'] for s in L), default=0.0), set().union(*(s['cut'] for s in L)), {s['piece'] for s in L}  # fmt: skip

    for r in rows:
        p, names = Pallet(True), [q.partition('@')[0] for q in r['programs'].split('|')]
        for c in on[r['pallet']]:
            v, sides, holes = float(c['row']), [], collections.defaultdict(list)
            for q in c['clamps'].split():
                holes[int(q.split(':')[0])].append(float(q.split(':')[1]))
            for k, screws in sorted(holes.items()):
                h = at[r['pallet']][k - 1]
                key = int(h['piece']), names[k - 1]
                s = left.get(key)
                way = next((w for w in s['ways'] if bool(w[3]) == (h['turned'] == '1')), None) if s else None
                if not way or ' x '.join(s['size']) != h['blank']:
                    less.add(int(r['pallet']))
                    continue
                a, b, _, marks, box = way
                sides.append(dict(left.pop(key), a=a, b=b, marks=marks, turned=bool(marks), box=box, n=len(screws), u=float(h['u']), v=v, on=screws))  # fmt: skip
            if sides:
                p.rows.append(dict(v=v, deep=float(c['bar']) - v - B['bar_deep'] - B['play'], clamps=sum(s['n'] for s in sides), sides=sides))  # fmt: skip
        L = [s for row in p.rows for s in row['sides']]
        weigh(p)
        p.may_be_high = not L or p.empty_above()
        # the probe may ask for more room than when this pallet was planned
        if not alone(p.rows, 0.01) or laid(p.rows) is None or any(not s['box'][0] - 1e-6 <= s['u'] <= s['box'][2] + 1e-6 for s in L):  # fmt: skip
            crowded.append(p)
        if not jobs or jobs[-1][4] != int(r['job']):
            jobs.append((r['metal'], int(r['disc']) - 1, [], 0, int(r['job'])))
        jobs[-1][2].append(p)
    line = [(q, p) for q in jobs for p in q[2]]
    number_of = {id(p): i for i, (_, p) in enumerate(line, 1)}
    job_at = {id(p): q for q, p in line}
    lying = lambda p: [w['sides'] for w in p.rows]  # noqa: E731
    without = lambda L, s: [w for w in ([o for o in row if o is not s] for row in L) if w]  # noqa: E731

    def may_go(s, a, b):
        """May this side go from job a to job b? They have the same cutters, and the piece keeps the order of its sides."""
        if a[:2] != b[:2] or s['sized']:
            return False
        at = [q[4] for q, p in line for row in p.rows for o in row['sides'] if o['piece'] == s['piece'] and o is not s]
        return all(b[4] - k >= APART if a[4] > k else k - b[4] >= APART for k in at)

    def leaves(p):
        """One blank of a crowded pallet goes to another one that is not far away, or two of them change places."""
        old, mine, own_ = lying(p), job_at[id(p)], {}
        others = sorted((o for _, o in line if o is not p and all(o is not c for c in crowded) and job_at[id(o)][:2] == mine[:2]), key=lambda o: abs(number_of[id(o)] - number_of[id(p)]))  # fmt: skip
        for o in others[:40]:
            for s in sorted((s for row in old for s in row), key=lambda s: s['a'] * s['b']):
                if s['piece'] in o.pieces or not may_go(s, mine, job_at[id(o)]):
                    continue
                rest = without(old, s)
                key = s['piece'], s['program']
                if key not in own_:
                    own_[key] = relaid(rest, p.may_be_high)
                if s['high'] > TALL_ROOM and not o.may_be_high:
                    continue
                own = own_[key]
                if own and (to := relaid(lying(o), o.may_be_high, [s], 4)):
                    return own, o, to
                near = sorted((t for row in lying(o) for t in row if t['piece'] not in p.pieces and may_go(t, job_at[id(o)], mine)), key=lambda t: abs(math.log(t['a'] * t['b'] / s['a'] / s['b'])))  # fmt: skip
                for t in near[:4]:
                    if (to := relaid(without(lying(o), t), o.may_be_high, [s], 4)) and (new := relaid(rest, p.may_be_high, [t], 4)):  # fmt: skip
                        return new, o, to
        sys.exit(f'pallet {number_of[id(p)]}: the probe does not come to its blanks: plan anew without --keep')

    for p in crowded:
        new, o, to = relaid(lying(p), p.may_be_high), None, None
        if not new:
            new, o, to = leaves(p)
        for q, n in ((p, new), (o, to)):
            if q:
                q.rows = n.rows
                weigh(q)
                moved.add(number_of[id(q)])

    def enough():
        """Are there bars for this many rows?"""
        many = lambda p: len(p.rows) + len(lone(p.rows))  # noqa: E731
        n = [many(p) for _, p in line]
        return max(sum(n[i : i + AT_ONCE]) for i in range(len(n))) <= BARS and all(sum(many(p) for p in q[2]) <= BARS * 9 // 16 for q in jobs)  # fmt: skip

    def takes(p, s):
        old = p.rows, p.kg, p.high, p.cut, p.pieces
        places_ = [(q['piece'], q['u'], q['v']) for row in p.rows for q in row['sides']]
        for i in (*range(len(p.rows)), None):
            p.cut, p.pieces = set(p.cut), set(p.pieces)
            if p.takes(s, i):
                now = {(q['piece'], q['u'], q['v']) for row in p.rows for q in row['sides']}
                if now >= set(places_) and enough():
                    return True
            p.rows, p.kg, p.high, p.cut, p.pieces = old
        return False

    new = sorted(left.values(), key=lambda s: (-s['ways'][0][0] * s['ways'][0][1], s['program']))  # fmt: skip
    many = collections.Counter(s['piece'] for s in good)
    for s in new:
        if many[s['piece']] > 1:  # its sides would have to keep their order on several pallets
            if any(q['piece'] == s['piece'] and (q['piece'], q['program']) not in left for q in good):
                sys.exit(f"{s['program']} is a new side of a piece that lies on the pallets already: plan anew without --keep")  # fmt: skip
            print(s['program'], 'has more than one side and was not in the last plan: a used mill makes it as long as nobody plans anew without --keep')  # fmt: skip
            good.remove(s)
            continue
        ways = sorted((i not in less | more, len(s['cut'] - p.cut), i) for i, (q, p) in enumerate(line, 1) if q[0] == s['metal'] and s['cut'] <= sets[q[1] + 1] and all(sizes_of(q[2]).get(k) == v for k, v in s['sized'].items()))  # fmt: skip
        i = next((i for *_, i in ways if takes(line[i - 1][1], s)), None)
        if not i:
            print(s['program'], 'finds no place: it goes to a used mill as long as nobody plans anew without --keep')
            good.remove(s)
            continue
        more.add(i)
    for (
        q,
        p,
    ) in (
        line
    ):  # a pallet that lost all it had takes a blank from another one of its job: without it all later ones would get other numbers
        near = [(o, row, s) for o in sorted(q[2], key=lambda o: number_of[id(o)] not in less | more) if o is not p for row in o.rows for s in row['sides'] if sum(len(w['sides']) for w in o.rows) > 1]  # fmt: skip
        if not p.rows:
            o, row, s = next((n for n in near if takes(p, n[2])), (None, None, None))
            if not o:
                sys.exit(f'pallet {number_of[id(p)]} would be empty: plan anew without --keep')
            row['sides'].remove(s)
            row['clamps'] -= s['n']
            o.rows = [w for w in o.rows if w['sides']]
            weigh(o)
            more |= {number_of[id(o)], number_of[id(p)]}
    shop, out = Shop(good), []
    for metal, k, L, _, job in jobs:
        shop.take(L, job)
        out.append((metal, k, L, shop.begun(), job))
    print(len(less), 'pallets lose a blank,', len(more), 'get a new one, on', len(moved), 'the blanks lie in other places,', len(line) - len(less | more | moved), 'stay as they are. Changed:', *sorted(less | more | moved))  # fmt: skip
    return out, out[-1][4] - len(out)


def cost(jobs, wait):
    """Hours that the choice of the pallets decides: swaps, changes of cutters on a pallet, a person who loads, and one who changes the filling. And the search for a piece, when many lie there."""
    n = sum(len(q[2]) for q in jobs)
    calls = sum(len(p.cut) for q in jobs for p in q[2])
    turns = sum(a[:2] != b[:2] for a, b in zip(jobs, jobs[1:]))
    stand, sizes = {}, 0
    for q in jobs:
        new = {k: v for k, v in sizes_of(q[2]).items() if stand.get(k) != v}
        stand, sizes = stand | new, sizes + bool(new)
    lie = max(0, max(q[3] for q in jobs) - LIE)
    return (
        n * (P['swap_s'] / 60 + P['load_min'])
        + calls * P['change_s'] / 60
        + turns * 25
        + sizes * 6
        + wait * 60
        + lie * 1.5
    ) / 60


def better(good, discs, seconds, seed=1):
    """Looks for weights with which the line costs less, one small random step after the other, and prints them."""
    rng, like, end = random.Random(seed), dict(LIKE), time.time() + seconds
    best = cost(*line_of(good, discs, like))
    print(round(best, 1), like, flush=True)
    while time.time() < end:
        new = dict(like)
        for k, (a, b) in RANGE.items():
            if rng.random() < 0.35:
                new[k] = round(rng.uniform(a, b) if rng.random() < 0.2 else min(b, max(a, like[k] + rng.gauss(0, (b - a) / 8))), 3)  # fmt: skip
        jobs, wait = line_of(good, discs, new)
        if (c := cost(jobs, wait)) < best:
            best, like = c, new
            print(round(c, 1), like, len(jobs), 'jobs', sum(len(q[2]) for q in jobs), 'pallets', flush=True)


def threads(front):
    """The screws M5 that hold a bar whose stop face stands at v = front: u of the columns with a thread in the right place."""
    step = round((front - B['bar_deep'] / 2 - B['hole_first_v']) / B['raster']) % int(B['families'])
    return [B['hole_first_u'] + B['hole_each'] * i for i in range(step, int(B['holes']), int(B['families']))]


def main():
    out = {r['id']: float(r['out']) for r in table(HOME / 'inputs/cutters.csv')}
    work = table(HOME / 'data/work.csv')
    side = {r['program']: r for r in table(HOME / 'data/sides.csv')}
    names = {r['program']: {n for n, _ in space.blocks(r)} for r in table(HOME / 'data/room.csv')}
    of = collections.defaultdict(list)
    for r in work:
        r['why'] = side.get(r['program'], {}).get('where') or why_not(r, out)
        of[r['part']].append(r)
    good, count, number, gone = [], collections.Counter(), 0, []
    old = numbers() if '--keep' in sys.argv else {}
    top = max((v[-1] for v in old.values()), default=0)
    hours, alone_ = (
        collections.Counter(),
        collections.Counter(),
    )  # alone_: holes by hand on sides that the cell never sees
    for part, rows in sorted(
        of.items()
    ):  # the outline of a machine part comes from Outlines and its holes from Programs, and it is one piece of metal
        source = min(r['program'].split('/')[0] for r in rows)
        bad = [r['why'] for r in rows if r['why'] not in ('', 'nothing to cut')]
        n = int(rows[0]['pieces'])
        why = max(set(bad), key=lambda w: (w == 'too big', bad.count(w), w)) if bad else 'made in the cell'
        count[source, why] += n
        if bad:
            blank = sorted((float(rows[0][k]) for k in 'xyz'), reverse=True)
            gone.append(dict(source=source, part=part, pieces=n, blank=' x '.join(f'{q:g}' for q in blank), sides=len({r['program'][-6:-3] for r in rows}), why=why))  # fmt: skip
            continue
        for k in range(n):
            number += 1  # what a person writes on the blank
            if k < len(old.get(part, ())):
                piece = old[part][k]
            else:
                piece = top = top + 1
            for r in rows:
                if r['why']:
                    alone_[r['program'].split('/')[0], part] += (
                        int(r['hand'].split(' ')[0]) if r['hand'] and not k else 0
                    )
                    continue
                q = side.get(r['program'], dict(stage='4', after=''))
                cut = {c.split(':')[0]: float(c.split(':')[1]) for c in r['cutters'].split()}
                kg = float(r['x']) * float(r['y']) * float(r['z']) * HEAVY[r['metal']]
                sized = {}
                for c in sorted(names[r['program']]):
                    if c[0] in 'RB':
                        sized[c[0]] = sized.get(c[0], '') + c
                good.append(dict(program=r['program'], part=r['part'], piece=piece, stage=int(q['stage']), after=q['after'], kind=r['kind'], metal=r['metal'], ways=places(r), short=min(float(r['x']), float(r['y'])), high=float(r['z']), kg=kg, seconds=LASTS[r['program']], cut=set(cut), sized=sized, times=cut, hand=r['hand'].split(' ')[0] or '0', size=(r['x'], r['y'], r['z']), face=float(r['face'] or 0)))  # fmt: skip
                hours[r['metal']] += LASTS[r['program']] / 3600
    if '--leaves' in sys.argv:
        return write('leaves.csv', gone)
    discs = in_line({m: fillings([s['cut'] for s in good if s['metal'] == m]) for m in {s['metal'] for s in good}})
    print(len(good), 'sides of', number, 'pieces, fillings:', {m: len(d) for m, d in discs.items()}, flush=True)
    if '--better' in sys.argv:
        return better(good, discs, float(sys.argv[-1]))
    jobs, wait = again(good) if old else line_of(good, discs, LIKE)
    kept = {(s['program'].split('/')[0], s['part']) for s in good}
    for part, rows in of.items():  # what again() has taken out of the list
        source = min(r['program'].split('/')[0] for r in rows)
        if not any(r['why'] for r in rows) and not any(k[1] == part for k in kept):
            r, why = rows[0], NO_ROOM
            count[source, 'made in the cell'] -= int(r['pieces'])
            count[source, why] += int(r['pieces'])
            hours[r['metal']] -= int(r['pieces']) * sum(LASTS[q['program']] for q in rows) / 3600
            blank = sorted((float(r[k]) for k in 'xyz'), reverse=True)
            gone.append(dict(source=source, part=part, pieces=r['pieces'], blank=' x '.join(f'{q:g}' for q in blank), sides=len(rows), why=why))  # fmt: skip
    gone.sort(key=lambda r: r['part'])
    save(jobs, wait, good, of, alone_, count, hours, gone)


IDLE = 'without clamps: the blanks behind it lean on this bar, and nothing stands in front of it any more'


def save(jobs, wait, good, of, alone_, count, hours, gone):
    first = {k: i for i, k in enumerate(dict.fromkeys(q[:2] for q in jobs), 1)}
    rows, bars, sheet, each = [], [], [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    line = [(metal, k, p) for metal, k, L, *_ in jobs for p in L]
    of_job = [q[4] for q in jobs for _ in q[2]]
    where = {}  # (piece, program) -> pallet
    for i, (_, _, p) in enumerate(line, 1):
        where |= {(s['piece'], s['program']): i for row in p.rows for s in row['sides']}
    way = collections.defaultdict(list)  # piece -> its pallets one after the other
    for (piece, _), i in where.items():
        way[piece].append(i)
    for i, (metal, k, p) in enumerate(line, 1):
        sides = [s for row in p.rows for s in row['sides']]
        cut = sum(s['seconds'] for s in sides)
        fixed = P['swap_s'] + (len(p.cut) + 1) * P['change_s'] + len(sides) * P['probe_s']
        area = sum(s['a'] * s['b'] for s in sides) / (B['long'] * B['wide'])
        idle = lone(p.rows)
        rows.append(dict(pallet=i, job=of_job[i - 1], metal=metal, blanks=len(sides), bars=len(p.rows) + len(idle), clamps=sum(r['clamps'] for r in p.rows), disc=first[metal, k], cutters=' '.join(sorted(p.cut)),
                         high=max(s['high'] for s in sides), kg=round(p.kg, 1), empty_above=int(p.empty_above()), covered=round(area, 3), cut_s=round(cut), other_s=round(fixed),
                         people_s=round(60 * (P['load_min'] + P['people_min'] * len(sides) + P['bar_min'] * len(idle))),
                         programs='|'.join(f'{s["program"]}@{s["u"]:g},{row["v"]:g}{s["marks"]}' for row in p.rows for s in row['sides'])))  # fmt: skip
        k = 0
        for row in p.rows:
            tight = ' '.join(f'{k + j}:{u:g}' for j, s in enumerate(row['sides'], 1) for u in s['on'])
            for j, s in enumerate(row['sides'], 1):
                L = way[s['piece']]
                turn = re.search(r'_([xyz])([pn])\.nc$', s['program'])
                sheet.append(dict(pallet=i, place=k + j, piece=s['piece'], part=s['part'], up=turn[1] + ('+' if turn[2] == 'p' else '-') if turn else '', u=f'{s["u"]:g}', v=f'{row["v"]:g}', turned=int(s['turned']), blank=' x '.join(s['size']), takes_off=f'{s["face"]:g}', side=f'{L.index(i) + 1} of {len(L)}', next=L[L.index(i) + 1] if L[-1] != i else ''))  # fmt: skip
            k += len(row['sides'])
            front = row['v'] + behind(row['deep'])
            screws = lambda front: ' '.join(f'{u:g}' for u in threads(front))  # noqa: E731
            bars += [dict(pallet=i, row=a, bar=b, screws=screws(b), clamps='', note=IDLE) for a, b in idle if b == row['v']]  # fmt: skip
            bars.append(dict(pallet=i, row=row['v'], bar=front, screws=screws(front), clamps=tight, note=''))
        for s in sides:
            e = each[s['program'].split('/')[0], s['part']]
            e[0] += s['seconds'] + fixed / len(sides)
            e[1] += P['people_min'] * 60 + (P['load_min'] + P['bar_min'] * len(idle)) * 60 / len(sides)
            e[2] += 1
            e[3] += int(s['hand'])
    write('clamps.csv', bars)
    write('pallets.csv', rows)
    write('sheet.csv', sheet)
    write('parts_in_reach.csv', [dict(source=k[0], part=k[1], pieces=int(of[k[1]][0]['pieces']), sides=v[2], cell_s=round(v[0]), people_s=round(v[1]), holes_by_hand=v[3] + alone_[k] * int(of[k[1]][0]['pieces'])) for k, v in sorted(each.items())])  # fmt: skip
    write('fillings.csv', [dict(disc=first[k], metal=k[0], pallets=sum(q[:2] == k for q in line), cutters=' '.join(sorted(set().union(*(q[2].cut for q in line if q[:2] == k))))) for k in first])  # fmt: skip
    write('leaves.csv', gone)
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] for r in rows) / 3600
    print(len(good), 'blanks on', len(rows), 'pallets |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h | {sum(r["covered"] for r in rows) / len(rows):.0%} covered |',
          len(bars), 'bars,', sum(r['clamps'] for r in rows), 'clamps, at most', max(r['kg'] for r in rows), 'kg')  # fmt: skip
    print(len(jobs), 'jobs,', sum(a[:2] != b[:2] for a, b in zip(jobs, jobs[1:])), 'times another filling,', wait, 'times the cell waits for pieces, at most', max(q[3] for q in jobs), 'pieces begun and not finished')  # fmt: skip
    for k, v in sorted(count.items()):
        print(k, v)


if __name__ == '__main__':
    main()
