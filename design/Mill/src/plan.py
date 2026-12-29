"""Packs every side of every part that the cell can mill on pallets. Writes data/pallets.csv, data/clamps.csv, data/parts_in_reach.csv and data/reach.csv.

python design/Mill/src/plan.py. Needs data/work.csv of work.py, data/flanks.csv of flanks.py, data/room.csv of space.py, data/proof.csv of `verify mill proof` and data/drilled.csv of drillproof.py.
A part belongs to the cell only if all its sides do. Each pallet holds one metal, because chips of steel and aluminium must not mix.
The work needs more kinds of cutters than the disc holds, and a person changes them. So the kinds are sorted into a few fillings of the disc, as few as possible,
and each pallet needs only the cutters of one of them. Pallets with the same filling follow each other. design/Control/disc.py counts what a person changes.
Places are counted from the left front corner of the pallet: u along its long side, v away from the aisle, in mm.
Blanks of very different heights do not go together everywhere: the spindle is wider than the gap between two blanks, see space.py and finding F214. So the rows stand by height, the lowest in front.
Blanks stand in rows. Each row leans on a bar in front of it. The bar behind it carries the clamps, one or more for each blank.
"""

import collections
import csv
import itertools
import json
import math
import pathlib
import random

import space
from work import need

HOME = pathlib.Path(__file__).resolve().parents[1]
ROOM = {'outline': (468.0, 236.0), 'holes': (500.0, 240.0)}
SIDE = 16.0  # beside blanks that are milled all round, for the cutter. Blanks that only get holes may reach the ends
TALL = 192.0  # height of the blank and length of the cutter below its holder: the spindle has no more travel
METALS = 'steel', 'soft'  # in this order
SHELVES = 3  # in the store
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


PROOF = {r['program']: r for r in table(HOME / 'data/proof.csv')}
DRILLED = {r['program']: r for r in table(HOME / 'data/drilled.csv')}  # of drillproof.py
FLANKS = {r['program']: r for r in table(HOME / 'data/flanks.csv')}
P = {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
B = {r['name']: float(r['value']) for r in table(HOME / 'inputs/pallet.csv')}
SPRING = {'steel': 210000.0, 'soft': 69000.0}  # N/mm2
HEAVY = {'steel': 7.85e-6, 'soft': 2.7e-6}  # kg/mm3
OWN = json.loads((HOME / 'pallet/data/weights.json').read_text())  # kg of a pallet with its front stop and of a bar
SCREWS = [B['clamp_first'] + B['clamp_each'] * i for i in range(int(B['clamps']))]


def behind(deep):
    """From the front of a row to the front of the next one: the bar with its jaws all the way back, on the next groove."""
    return math.ceil((deep + B['bar_deep'] + B['play']) / B['raster'] - 1e-9) * B['raster']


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
        n = max(math.ceil(need(r, b, high, min(high, P['clamp_mm'])) / P['clamp_N']), 1 + int(a // B['turn_mm']))
        touch = min(a, B['jaw_wide']) * (min(B['board'] + high, B['jaw_top']) - B['board'] - 0.2)  # mm2 below a jaw
        bears = (
            math.pi**2 * SPRING[r['metal']] * a * high**3 / (12 * 0.9 * b * b)
        )  # a thin sheet that is pressed from the side
        if touch * B['crush'] < P['clamp_N'] or bears < 1.5 * n * P['clamp_N']:
            continue
        if n <= B['row_clamps']:
            box = space.fits('Mill', r['program'], short, bool(marks))
            if not isinstance(box, str) and box[1] <= B['wide'] - behind(b) and box[3] >= B['stop_deep']:
                if seat(r['kind'], 0.0, a, n, box):
                    out.append((a, b, n, marks, box))
    return out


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
    if r['program'] not in space.room():
        return 'nobody knows how low the spindle comes'
    if not places(r):
        ends = [space.fits('Mill', r['program'], min(x, y), turned) for turned in (False, True)]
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


def clash(p, q):
    """Would the spindle hit blank q while it cuts blank p? Both lie on the same pallet."""
    for x0, y0, x1, y1 in space.shadows('Mill', p['program'], p['short'], p['turned'], 0.0, q['high']):
        if x0 < q['u'] + q['a'] - p['u'] and x1 > q['u'] - p['u'] and y0 < q['v'] + q['b'] - p['v'] and y1 > q['v'] - p['v']:  # fmt: skip
            return True
    return False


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


def tried(p, s):
    """Where this blank finds a place on this pallet: the new rows, or nothing. First beside others, then in a row of its own."""
    cut = p['cutters'] | s['cut']
    if max(p['high'], s['high']) > min(space.flies('Mill', c) for c in cut):
        return None
    for a, b, n, marks, box in s['ways']:
        one = dict(s, a=a, b=b, marks=marks, turned=bool(marks), box=box)
        for i, row in enumerate(p['rows']):
            if not (row['deep'] - B['row_mm'] <= b <= row['deep'] and row['clamps'] + n <= B['row_clamps']):
                continue
            start = row['used'] + P['gap']
            for _ in range(8):  # further and further from its neighbour
                at = seat(s['kind'], start, a, n, box)
                if not at:
                    break
                new = dict(one, u=at[0], on=at[1])
                rows = laid([*p['rows'][:i], dict(row, used=at[0] + a, clamps=row['clamps'] + n, sides=[*row['sides'], new]), *p['rows'][i + 1 :]])  # fmt: skip
                if rows and alone(rows):
                    return rows, 0.0
                start = at[0] + 6
        if p['kg'] + s['kg'] + OWN['bar'] <= B['full_kg'] and p['next'] + behind(b) <= B['wide']:
            start = 0.0
            for _ in range(8):
                at = seat(s['kind'], start, a, n, box)
                if not at:
                    break
                new = dict(one, u=at[0], on=at[1])
                rows = laid([*p['rows'], dict(deep=b, used=at[0] + a, clamps=n, sides=[new])])
                if rows and alone(rows):
                    return rows, OWN['bar']
                start = at[0] + 12
    return None


_CLEAR = {}


def alone(rows):
    """Does the spindle reach every blank of these rows without hitting another one? Pairs that were looked at before are not looked at again."""
    L = [s for row in rows for s in row['sides']]
    for i, p in enumerate(L):
        for q in L[i + 1 :]:
            key = (p['program'], p['turned'], q['program'], q['turned'], round(q['u'] - p['u'], 2), round(q['v'] - p['v'], 2))  # fmt: skip
            if key not in _CLEAR:
                _CLEAR[key] = not clash(p, q) and not clash(q, p)
            if not _CLEAR[key]:
                return False
    return True


# in which order the blanks look for a place. The one with the fewest pallets wins
ORDERS = {
    'the deepest first': lambda s: (-s['ways'][0][1], -s['ways'][0][0]),
    'high ones and low ones apart': lambda s: (s['high'] <= HALF, -s['ways'][0][1], -s['ways'][0][0]),
    'in three heights': lambda s: ((s['high'] <= HALF) + (s['high'] <= HALF / 2), -s['ways'][0][1], -s['ways'][0][0]),
    'the highest first in steps of 10 mm': lambda s: (-(s['high'] // 10), -s['ways'][0][1], -s['ways'][0][0]),
}


def pack(sides, discs):
    """Rows of blanks on pallets, in the best of several orders. discs: metal -> fillings of the disc. A pallet belongs to one of them."""
    fits = {}  # which fillings hold these cutters
    for s in sides:
        key = s['metal'], tuple(sorted(s['cut']))
        if key not in fits:
            fits[key] = [k for k, d in enumerate(discs[s['metal']]) if s['cut'] <= d]
        s['discs'] = fits[key]
    found = {name: packed(sides, order) for name, order in ORDERS.items()}
    for name, L in found.items():
        print(f'  {name}: {len(L)} pallets')
    pallets = min(found.values(), key=len)
    for p in pallets:
        front = [s['high'] for row in p['rows'] if row['v'] < STRIP for s in row['sides']]
        p['empty_above'] = p['tall'] or max(front) > LOW
    return pallets


def packed(sides, order):
    pallets = []
    need = collections.Counter()  # blanks that have no other choice
    for s in sides:
        if len(s['discs']) == 1:
            need[s['metal'], s['discs'][0]] += s['ways'][0][0] * s['ways'][0][1]
    for s in sorted(sides, key=lambda s: (s['high'] <= TALL_ROOM, order(s), s['program'])):
        best, tall = None, s['high'] > TALL_ROOM
        for p in pallets:
            new = len(s['cut'] - p['cutters'])
            if p['metal'] != s['metal'] or p['disc'] not in s['discs'] or tall and not p['tall']:
                continue
            if p['kg'] + s['kg'] > B['full_kg'] or best and best[0] <= new:
                continue
            if at := tried(p, s):
                best = (new, p, *at)
                if not new:
                    break
        if best is None:
            disc = max(s['discs'], key=lambda k: need[s['metal'], k])
            p = dict(metal=s['metal'], disc=disc, cutters=set(), rows=[], next=B['stop_deep'], kg=OWN['pallet'], tall=tall, high=0.0)  # fmt: skip
            at = tried(p, s)
            if not at:
                raise ValueError(f"{s['program']} finds no place on an empty pallet, and why_not() should have said so")
            pallets.append(p)
            best = (0, p, *at)
        _, p, rows, bar = best
        p.update(rows=rows, next=rows[-1]['v'] + behind(rows[-1]['deep']), high=max(p['high'], s['high']))
        p['cutters'] |= s['cut']
        p['kg'] += s['kg'] + bar
    return pallets


def in_turn(pallets):
    """Steel first, then aluminium, and one filling of the disc after the other. Pallets with many bars take turns with those that need few, so six pallets share a few bars.
    A person brings three pallets at once. One with high blanks comes first of them: it lies on the top shelf, and no other one above it.
    """
    out = []
    for metal, disc in sorted({(p['metal'], p['disc']) for p in pallets}, key=lambda k: (METALS.index(k[0]), k[1])):
        rest = sorted(
            (p for p in pallets if (p['metal'], p['disc']) == (metal, disc)),
            key=lambda p: (len(p['rows']), sum(r['clamps'] for r in p['rows'])),
        )
        line = []
        while rest:
            line.append(rest.pop(0 if len(line) % 2 else -1))
        first = [i for i in range(0, len(line), SHELVES) if not line[i]['empty_above']]
        for i in [i for i, p in enumerate(line) if p['empty_above'] and i % SHELVES]:
            j = min(first, key=lambda j: (abs(len(line[j]['rows']) - len(line[i]['rows'])), abs(j - i)))
            line[i], line[j] = line[j], line[i]
            first.remove(j)
        out += line
    return out


def threads(front):
    """The screws M5 that hold a bar whose stop face stands at v = front: u of the columns with a thread in the right place."""
    step = round((front - B['bar_deep'] / 2 - B['hole_first_v']) / B['raster']) % int(B['families'])
    return [B['hole_first_u'] + B['hole_each'] * i for i in range(step, int(B['holes']), int(B['families']))]


def main():
    out = {r['id']: float(r['out']) for r in table(HOME / 'inputs/cutters.csv')}
    work = table(HOME / 'data/work.csv')
    of = collections.defaultdict(list)
    for r in work:
        r['why'] = why_not(r, out)
        of[r['program'].split('/')[0], r['part']].append(r)
    good, count = [], collections.Counter()
    hours, alone = (
        collections.Counter(),
        collections.Counter(),
    )  # alone: holes by hand on sides that the cell never sees
    for key, rows in sorted(of.items()):
        bad = [r['why'] for r in rows if r['why'] not in ('', 'nothing to cut')]
        n = int(rows[0]['pieces'])
        why = max(set(bad), key=lambda w: (w == 'too big', bad.count(w), w)) if bad else 'made in the cell'
        count[key[0], why] += n
        if bad:
            continue
        for r in rows:
            if r['why']:
                alone[key] += int(r['hand'].split(' ')[0]) if r['hand'] else 0
                continue
            high = float(r['z']) + float(FLANKS[r['program']]['thicker'])
            kg = float(r['x']) * float(r['y']) * high * HEAVY[r['metal']]
            cut = {q.split(':')[0]: float(q.split(':')[1]) for q in r['cutters'].split()}
            good += [dict(program=r['program'], part=r['part'], kind=r['kind'], metal=r['metal'], ways=places(r), short=min(float(r['x']), float(r['y'])), high=high, kg=kg, seconds=float(r['seconds']), cut=set(cut), times=cut, hand=r['hand'].split(' ')[0] or '0') for _ in range(n)]  # fmt: skip
            hours[r['metal']] += float(r['seconds']) * n / 3600
    discs = in_line({m: fillings([s['cut'] for s in good if s['metal'] == m]) for m in {s['metal'] for s in good}})
    pallets = in_turn(pack(good, discs))
    first = {k: i for i, k in enumerate(dict.fromkeys((p['metal'], p['disc']) for p in pallets), 1)}
    rows, bars, each = [], [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    for i, p in enumerate(pallets, 1):
        sides = [s for row in p['rows'] for s in row['sides']]
        cut = sum(s['seconds'] for s in sides)
        fixed = P['swap_s'] + (len(p['cutters']) + 1) * P['change_s'] + len(sides) * P['probe_s']
        area = sum(s['ways'][0][0] * s['ways'][0][1] for s in sides) / (B['long'] * B['wide'])
        rows.append(dict(pallet=i, metal=p['metal'], blanks=len(sides), bars=len(p['rows']), clamps=sum(r['clamps'] for r in p['rows']), disc=first[p['metal'], p['disc']], cutters=' '.join(sorted(p['cutters'])),
                         high=max(s['high'] for s in sides), kg=round(p['kg'], 1), empty_above=int(p['empty_above']), covered=round(area, 3), cut_s=round(cut), other_s=round(fixed),
                         people_s=round(60 * (P['load_min'] + P['people_min'] * len(sides))),
                         programs='|'.join(f'{s["program"]}@{s["u"]:g},{row["v"]:g}{s["marks"]}' for row in p['rows'] for s in row['sides'])))  # fmt: skip
        k = 0
        for row in p['rows']:
            front = row['v'] + behind(row['deep'])
            tight = ' '.join(f'{k + j}:{u:g}' for j, s in enumerate(row['sides'], 1) for u in s['on'])
            k += len(row['sides'])
            bars.append(
                dict(pallet=i, row=row['v'], bar=front, screws=' '.join(f'{u:g}' for u in threads(front)), clamps=tight)
            )
        for s in sides:
            e = each[s['program'].split('/')[0], s['part']]
            e[0] += s['seconds'] + fixed / len(sides)
            e[1] += P['people_min'] * 60 + P['load_min'] * 60 / len(sides)
            e[2] += 1
            e[3] += int(s['hand'])
    write('clamps.csv', bars)
    write('pallets.csv', rows)
    write('parts_in_reach.csv', [dict(source=k[0], part=k[1], pieces=int(of[k][0]['pieces']), sides=v[2], cell_s=round(v[0]), people_s=round(v[1]), holes_by_hand=v[3] + alone[k] * int(of[k][0]['pieces'])) for k, v in sorted(each.items())])  # fmt: skip
    write('fillings.csv', [dict(disc=first[k], metal=k[0], pallets=sum((p['metal'], p['disc']) == k for p in pallets), cutters=' '.join(sorted(set().union(*(p['cutters'] for p in pallets if (p['metal'], p['disc']) == k))))) for k in first])  # fmt: skip
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] for r in rows) / 3600
    print(len(good), 'blanks on', len(rows), 'pallets |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h | {sum(r["covered"] for r in rows) / len(rows):.0%} covered |',
          len(bars), 'bars,', sum(r['clamps'] for r in rows), 'clamps, at most', max(r['kg'] for r in rows), 'kg')  # fmt: skip
    for k, v in sorted(count.items()):
        print(k, v)


if __name__ == '__main__':
    main()
