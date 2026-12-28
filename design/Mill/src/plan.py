"""Packs every side of every part that the cell can mill on pallets. Writes data/pallets.csv, data/clamps.csv, data/parts_in_reach.csv and data/reach.csv.

python design/Mill/src/plan.py. Needs data/work.csv of work.py, data/flanks.csv of flanks.py data/proof.csv of `verify mill proof` and data/drilled.csv of drillproof.py.
A part belongs to the cell only if all its sides do. Each pallet holds one metal, because chips of steel and aluminium must not mix,
and needs no more cutters than the disc holds.
Places are counted from the left front corner of the pallet: u along its long side, v away from the aisle, in mm.
Blanks stand in rows. Each row leans on a bar in front of it. The bar behind it carries the clamps, one or more for each blank.
"""

import collections
import csv
import json
import math
import pathlib

from work import need

HOME = pathlib.Path(__file__).resolve().parents[1]
ROOM = {'outline': (468.0, 236.0), 'holes': (500.0, 240.0)}
SIDE = 16.0  # beside blanks that are milled all round, for the cutter. Blanks that only get holes may reach the ends
TALL = 192.0  # height of the blank and length of the cutter below its holder: the spindle has no more travel
POCKETS = 15  # and one for the probe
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
        if n <= B['row_clamps'] and seat(r['kind'], 0.0, a, n):
            out.append((a, b, n, marks))
    return out


def seat(kind, start, a, n):
    """The first place from `start` on where n clamps meet a blank of length a. (u, [u of each clamp]) or nothing."""
    first, last = (SIDE, B['long'] - SIDE) if kind == 'outline' else (0.0, B['long'])
    u = max(start, first)
    half = B['jaw_wide'] / 2 + 1
    while u + a <= last + 1e-6:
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
    if not places(r):
        return 'no place for the clamps'
    return ''


def pack(sides):
    """Rows of blanks on pallets, the deepest first."""
    pallets = []
    for s in sorted(sides, key=lambda s: (s['high'] <= TALL_ROOM, -s['ways'][0][1], -s['ways'][0][0], s['program'])):
        best, tall = None, s['high'] > TALL_ROOM
        for p in pallets:
            new = len(s['cut'] - p['cutters'])
            if p['metal'] != s['metal'] or len(p['cutters']) + new > POCKETS or tall and not p['tall']:
                continue
            if p['kg'] + s['kg'] > B['full_kg']:
                continue
            for a, b, n, marks in s['ways']:
                if best and best[0] <= new:
                    break
                for row in p['rows']:
                    if row['deep'] - B['row_mm'] <= b <= row['deep'] and row['clamps'] + n <= B['row_clamps']:
                        at = seat(s['kind'], row['used'] + P['gap'], a, n)
                        if at and (best is None or new < best[0]):
                            best = (new, p, row, at, a, b, n, marks)
                room = p['next'] + behind(b) <= B['wide'] and p['kg'] + s['kg'] + OWN['bar'] <= B['full_kg']
                if room and (best is None or new < best[0]):
                    best = (new, p, None, seat(s['kind'], 0.0, a, n), a, b, n, marks)
            if best and best[0] == 0:
                break
        if best is None:
            a, b, n, marks = s['ways'][0]
            p = dict(metal=s['metal'], cutters=set(), rows=[], next=B['stop_deep'], kg=OWN['pallet'], tall=tall)
            pallets.append(p)
            best = (0, p, None, seat(s['kind'], 0.0, a, n), a, b, n, marks)
        _, p, row, (u, clamps), a, b, n, marks = best
        if row is None:
            row = dict(deep=b, used=0.0, clamps=0, sides=[])
            p['rows'].append(row)
            p['next'] += behind(b)
            p['kg'] += OWN['bar']
        row['used'] = u + a
        row['clamps'] += n
        row['sides'].append(dict(s, u=u, on=clamps, marks=marks))
        p['cutters'] |= s['cut']
        p['kg'] += s['kg']
    for p in pallets:  # a row of low blanks to the front, below the arm
        p['rows'].sort(key=lambda row: max(s['high'] for s in row['sides']) > LOW)
        at = B['stop_deep']
        for row in p['rows']:
            row['v'], at = at, at + behind(row['deep'])
        front = [s['high'] for row in p['rows'] if row['v'] < STRIP for s in row['sides']]
        p['empty_above'] = p['tall'] or max(front) > LOW
    return pallets


def in_turn(pallets):
    """Steel first, then aluminium. Pallets with many bars take turns with those that need few, so six pallets share a few bars."""
    out = []
    for metal in ('steel', 'soft'):
        rest = sorted(
            (p for p in pallets if p['metal'] == metal),
            key=lambda p: (len(p['rows']), sum(r['clamps'] for r in p['rows'])),
        )
        while rest:
            out.append(rest.pop(0 if len(out) % 2 else -1))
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
            good += [dict(program=r['program'], part=r['part'], kind=r['kind'], metal=r['metal'], ways=places(r), high=high, kg=kg, seconds=float(r['seconds']), cut=set(cut), times=cut, hand=r['hand'].split(' ')[0] or '0') for _ in range(n)]  # fmt: skip
            hours[r['metal']] += float(r['seconds']) * n / 3600
    pallets = in_turn(pack(good))
    rows, bars, each = [], [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    for i, p in enumerate(pallets, 1):
        sides = [s for row in p['rows'] for s in row['sides']]
        cut = sum(s['seconds'] for s in sides)
        fixed = P['swap_s'] + (len(p['cutters']) + 1) * P['change_s'] + len(sides) * P['probe_s']
        area = sum(s['ways'][0][0] * s['ways'][0][1] for s in sides) / (B['long'] * B['wide'])
        rows.append(dict(pallet=i, metal=p['metal'], blanks=len(sides), bars=len(p['rows']), clamps=sum(r['clamps'] for r in p['rows']), cutters=' '.join(sorted(p['cutters'])),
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
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] for r in rows) / 3600
    print(len(good), 'blanks on', len(rows), 'pallets |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h | {sum(r["covered"] for r in rows) / len(rows):.0%} covered |',
          len(bars), 'bars,', sum(r['clamps'] for r in rows), 'clamps, at most', max(r['kg'] for r in rows), 'kg')  # fmt: skip
    for k, v in sorted(count.items()):
        print(k, v)


if __name__ == '__main__':
    main()
