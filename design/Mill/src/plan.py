"""Packs every side of every part that the cell can mill on pallets. Writes data/pallets.csv, data/parts_in_reach.csv and data/reach.csv.

python design/Mill/src/plan.py. Needs data/work.csv of work.py and data/proof.csv of `verify mill proof`. A part belongs to the cell only if all its sides do.
Each pallet holds one metal, because chips of steel and aluminium must not mix, and needs no more cutters than the disc holds.
"""

import collections
import csv
import pathlib

from work import holds

HOME = pathlib.Path(__file__).resolve().parents[1]
ROOM = (468.0, 236.0)  # for blanks that are milled all round: the cutter must pass beside them
LONG = (500.0, 240.0)  # for blanks that only get holes
TALL = 192.0  # height of the blank and length of the cutter below its holder: the spindle has no more travel
POCKETS = 15  # and one for the probe


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


PROOF = {r['program']: r for r in table(HOME / 'data/proof.csv')}


def why_not(r, out):
    """The reason why the cell cannot take this side, or nothing."""
    x, y, z = float(r['x']), float(r['y']), float(r['z'])
    if r['hand'] == 'too big':
        return 'too big'
    room = ROOM if r['kind'] == 'outline' else LONG
    if not (x <= room[0] and y <= room[1] or y <= room[0] and x <= room[1]):
        return 'too big'
    if float(r['seconds']) == 0:
        return 'nothing to cut' if r['holes'] == '0' and not r['hand'] else 'no cutter reaches it'
    if any(z + out[q.split(':')[0]] > TALL for q in r['cutters'].split()):
        return 'cutter too long over so high a blank'
    if r['kind'] == 'outline':  # what the second reader saw, on a finer grid than work.py
        saw = PROOF[r['program']]
        if saw['faults'] or float(saw['over_mm3']) > 5:
            return 'its program failed the test'
        if float(saw['left_mm3']) > max(20, 0.03 * float(saw['cut_mm3'])):
            return 'metal stays behind'
    if r['kind'] == 'outline' and not holds(r):
        return 'too slim for the clamps'
    return ''


def pack(sides, P):
    """Rows of blanks on pallets, the deepest first. [(blanks, cutters)]"""
    pallets = []
    for s in sorted(sides, key=lambda s: (-s['b'], -s['a'], s['program'])):
        room = ROOM if s['kind'] == 'outline' else LONG
        best = None
        for p in pallets:
            if p['metal'] != s['metal'] or len(p['cutters'] | s['cut']) > POCKETS:
                continue
            if p['area'] + s['a'] * s['b'] > P['fill'] * ROOM[0] * ROOM[1]:
                continue  # the clamps need room too
            for row in p['rows']:
                if (
                    s['b'] <= row['deep']
                    and row['y'] + s['b'] <= room[1]
                    and row['used'] + P['gap'] + s['a'] <= room[0]
                ):
                    new = len(s['cut'] - p['cutters'])
                    if best is None or new < best[0]:
                        best = (new, p, row)
            if p['deep'] + P['gap'] + s['b'] <= room[1] and (best is None or len(s['cut'] - p['cutters']) < best[0]):
                best = (len(s['cut'] - p['cutters']), p, None)
            if best and best[0] == 0:
                break
        if best is None:
            p, row = dict(metal=s['metal'], cutters=set(), rows=[], deep=-P['gap'], area=0.0, sides=[]), None
            pallets.append(p)
        else:
            _, p, row = best
        if row is None:
            p['deep'] += P['gap'] + s['b']
            row = dict(deep=s['b'], used=-P['gap'], y=p['deep'] - s['b'])
            p['rows'].append(row)
        s = dict(s, at=(row['used'] + P['gap'], row['y']))
        row['used'] += P['gap'] + s['a']
        p['cutters'] |= s['cut']
        p['area'] += s['a'] * s['b']
        p['sides'].append(s)
    return pallets


def main():
    P = {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
    out = {r['id']: float(r['out']) for r in table(HOME / 'inputs/cutters.csv')}
    work = table(HOME / 'data/work.csv')
    of = collections.defaultdict(list)
    for r in work:
        r['why'] = why_not(r, out)
        of[r['program'].split('/')[0], r['part']].append(r)
    good, count = [], collections.Counter()
    hours = collections.Counter()
    for key, rows in sorted(of.items()):
        bad = [r['why'] for r in rows if r['why'] not in ('', 'nothing to cut')]
        n = int(rows[0]['pieces'])
        why = max(set(bad), key=lambda w: (w == 'too big', bad.count(w), w)) if bad else 'made in the cell'
        count[key[0], why] += n
        if bad:
            continue
        for r in rows:
            if r['why']:
                continue
            a, b = sorted((float(r['x']), float(r['y'])), reverse=True)
            cut = {q.split(':')[0]: float(q.split(':')[1]) for q in r['cutters'].split()}
            good += [dict(program=r['program'], part=r['part'], kind=r['kind'], metal=r['metal'], a=a, b=b, z=float(r['z']), seconds=float(r['seconds']), cut=set(cut), times=cut, hand=r['hand'].split(' ')[0] or '0') for _ in range(n)]  # fmt: skip
            hours[r['metal']] += float(r['seconds']) * n / 3600
    pallets = pack(good, P)
    rows, each = [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    for i, p in enumerate(pallets, 1):
        cut = sum(s['seconds'] for s in p['sides'])
        fixed = P['swap_s'] + (len(p['cutters']) + 1) * P['change_s'] + len(p['sides']) * P['probe_s']
        rows.append(dict(pallet=i, metal=p['metal'], blanks=len(p['sides']), cutters=' '.join(sorted(p['cutters'])), high=max(s['z'] for s in p['sides']),
                         covered=round(sum(s['a'] * s['b'] for s in p['sides']) / (ROOM[0] * ROOM[1]), 3), cut_s=round(cut), other_s=round(fixed),
                         people_s=round(60 * (P['load_min'] + P['people_min'] * len(p['sides']))),
                         programs='|'.join(f'{s["program"]}@{s["at"][0]:.0f},{s["at"][1]:.0f}' for s in p['sides'])))  # fmt: skip
        for s in p['sides']:
            e = each[s['program'].split('/')[0], s['part']]
            e[0] += s['seconds'] + fixed / len(p['sides'])
            e[1] += P['people_min'] * 60 + P['load_min'] * 60 / len(p['sides'])
            e[2] += 1
            e[3] += int(s['hand'])
    write('pallets.csv', rows)
    write('parts_in_reach.csv', [dict(source=k[0], part=k[1], pieces=int(of[k][0]['pieces']), sides=v[2], cell_s=round(v[0]), people_s=round(v[1]), holes_by_hand=v[3]) for k, v in sorted(each.items())])  # fmt: skip
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] for r in rows) / 3600
    print(len(good), 'blanks on', len(rows), 'pallets |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h | {sum(r["covered"] for r in rows) / len(rows):.0%} covered')  # fmt: skip
    for k, v in sorted(count.items()):
        print(k, v)


if __name__ == '__main__':
    main()
