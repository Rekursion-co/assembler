"""Puts the work of the long mill on its bed, load by load. Writes data/loads_of_the_bed.csv, data/parts_in_reach.csv and data/reach.csv.

python design/LongMill/src/plan.py. Needs data/work.csv of work.py and data/proof.csv of `verify mill proof long`.
A part belongs to the long mill only if it can make all its sides. A load holds one metal and needs no more cutters than the disc holds.
Three kinds of load:
bed: blanks in rows across the bed, on strips or in a vice.
end: bars side by side. Their ends stand free, so that an angle head comes at them from the front and from the back.
pit: one tall base, the last plate of the table is out.
"""

import collections
import csv
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
MILL = HOME.parent / 'Mill'
POCKETS = 15
BARS = (1370.0, 3524.0)  # where bars may stand whose ends are drilled, from program.py
TIP = 192.0  # free length between two rows of bars: two angle heads with their drills, and 12 mm


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


P = {r['name']: float(r['value']) for r in table(MILL / 'inputs/process.csv')}
P |= {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
PROOF = {r['program']: r for r in table(HOME / 'data/proof.csv')}
KG = dict(steel=7.85e-6, soft=2.75e-6)
TUBES = {f'Frame_{r["no"]}': float(r['kg']) for r in table(HOME.parent / 'Frame/light.csv')}  # hollow


def why_not(r):
    """The reason why the long mill cannot take this side, or nothing."""
    if r['hand'] in ('too big', 'too slim to hold', 'cutter too long over so high a blank'):
        return r['hand']
    if r['stands'] == 'hand':
        return ''
    if float(r['seconds']) == 0:
        # a side with holes by hand only never comes on the bed
        return 'nothing to cut' if r['kind'] == 'holes' else 'no cutter reaches it'
    if r['kind'] == 'outline':  # what the second reader saw
        saw = PROOF[r['program']]
        if saw['faults'] or float(saw['over_mm3']) > 5:
            return 'its program failed the test'
        if float(saw['left_mm3']) > max(20, 0.03 * float(saw['cut_mm3'])):
            return 'metal stays behind'
    return ''


def pack(sides):
    """[{metal, stands, sides with their places, cutters}], the deepest rows first."""
    loads = []
    for s in sorted(sides, key=lambda s: (s['stands'], s['held'], -s['b'], -s['a'], s['program'])):
        best = None
        for q in loads if s['stands'] != 'pit' else ():
            if (q['metal'], q['stands']) != (s['metal'], s['stands']) or len(q['cutters'] | s['cut']) > POCKETS:
                continue
            if q['kg'] + s['kg'] > P['kg_most']:
                continue
            if s['held'] == 'vice' and q['vices'] >= P['vices']:
                continue
            new = len(s['cut'] - q['cutters'])
            for row in q['rows']:
                if s['b'] <= row['deep'] and row['used'] + P['gap'] + s['a'] <= s['room'] and row['end'] == s['stands']:
                    if best is None or new < best[0]:
                        best = (new, q, row)
            if q['deep'] + s['gap'] + s['b'] <= s['along'] and (best is None or new < best[0]):
                best = (new, q, None)
            if best and best[0] == 0:
                break
        if best is None:
            q, row = dict(metal=s['metal'], stands=s['stands'], cutters=set(), rows=[], deep=-s['gap'], vices=0, kg=0.0, sides=[]), None  # fmt: skip
            loads.append(q)
        else:
            _, q, row = best
        if row is None:
            q['deep'] += s['gap'] + s['b']
            row = dict(deep=s['b'], used=-P['gap'], y=q['deep'] - s['b'], end=s['stands'])
            q['rows'].append(row)
        at = (row['used'] + P['gap'], row['y'])
        row['used'] += P['gap'] + s['a']
        q['cutters'] |= s['cut']
        q['kg'] += s['kg']
        q['vices'] += s['held'] == 'vice'
        q['sides'].append(s | dict(at=at))
    return loads


def sides_of(rows, n):
    """What one part asks for: each side once for each piece. a lies across the bed, b along it."""
    out = []
    ends = [r for r in rows if r['stands'] == 'end']
    for r in rows:
        if r['why'] or r in ends[1:] or r['stands'] == 'hand':
            continue
        x, y, z = float(r['x']), float(r['y']), float(r['z'])
        cut = {q.split(':')[0]: float(q.split(':')[1]) for q in r['cutters'].split()}
        names = [r['program']]
        # turned end for end, its tail stands in the hatch
        twice = r['stands'] == 'bed' and max(x, y) > P['length_holes']
        if r['stands'] == 'end':  # both ends in one clamping. The bar lies along the bed on its wider side
            a, b, high = max(x, y), z, min(x, y)
            room, along, gap = P['width'], BARS[1] - BARS[0], TIP
            b = min(b, along)
            for e in ends[1:]:
                names.append(e['program'])
                for q in e['cutters'].split():
                    cut[q.split(':')[0]] = cut.get(q.split(':')[0], 0.0) + float(q.split(':')[1])
        else:
            a, b, high = min(x, y), max(x, y), z
            room, along, gap = P['width'], P['length'], P['gap']
            if r['held'] == 'vice':  # one vice, 125 mm wide, 330 mm long with its screw
                a, b = max(b, 125.0), 330.0
            elif b <= P['width'] and r['kind'] == 'outline':
                a, b = b, a
            if r['kind'] == 'holes':
                room, along = P['width_holes'], P['length_holes']
                if b <= room:
                    a, b = b, a
            if r['stands'] == 'pit':
                a, b, room, along = min(x, y), max(x, y), 1e9, 1e9
            if twice:
                a, b = min(x, y), along
                cut = {k: v / 2 for k, v in cut.items()}
        front = P['behind'] if r['stands'] == 'bed' and high > P['usual_high'] else 0.0
        kg = x * y * z * KG[r['metal']]
        if r['stands'] == 'pit':
            kg = 60.0  # a welded frame, not a block
        elif r['part'] in TUBES:
            kg = TUBES[r['part']]
        on = r['stands'] == 'bed' and r['held'] == 'clamps' and max(x, y) <= 468 and min(x, y) <= 236 and kg < 15
        out += [dict(program='+'.join(names), part=r['part'], metal=r['metal'], stands=r['stands'], held=r['held'], a=a, b=b + front, front=front, high=high, room=room, along=along, gap=gap,
                     seconds=sum(cut.values()), cut={k for k in cut if not k.startswith('H') or k in FAST}, heads={k for k in cut if k.startswith('H') and k not in FAST},
                     kg=kg, pallet=on, chips=float(r['cut_mm3']) / 1e6 * P[f'chips_{r["metal"]}'], hand=sum(int(e['hand'].split(' ')[0]) for e in rows if e['program'] in names and e['hand'][:1].isdigit())) for _ in range(2 * n if twice else n)]  # fmt: skip
    return out


# H10 is a cutter in the disc, H4.2 a head in the rack
FAST = {r['id'] for home in (MILL, HOME) for r in table(home / 'inputs/cutters.csv')}


def main():
    of = collections.defaultdict(list)
    for r in table(HOME / 'data/work.csv'):
        r['why'] = why_not(r)
        of[r['program'].split('/')[0], r['part']].append(r)
    good, count, hours, jig = [], collections.Counter(), collections.Counter(), collections.Counter()
    for key, rows in sorted(of.items()):
        bad = [r['why'] for r in rows if r['why'] not in ('', 'nothing to cut')]
        n = int(rows[0]['pieces'])
        why = max(set(bad), key=lambda w: (w == 'too big', bad.count(w), w)) if bad else 'made in the long mill'
        count[key[0], why] += n
        if not bad:
            good += sides_of(rows, n)
            jig[key] = sum(r['holes'] and int(r['holes']) for r in rows if r['stands'] == 'hand')
            jig[key] += sum(int(r['hand'].split(' ')[0]) for r in rows if r['why'] and r['hand'][:1].isdigit())
    loads = pack(good)
    rows, each = [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    for i, q in enumerate(sorted(loads, key=lambda q: (q['stands'], q['metal'])), 1):
        cut = sum(s['seconds'] for s in q['sides'])
        heads = set().union(*(s['heads'] for s in q['sides']))
        fixed = (len(q['cutters']) + 1) * P['change_s'] + len(heads) * P['head_s'] + len(q['sides']) * P['probe_s']
        people = 60 * (P['bed_min'] + sum(P['heavy_min'] if s['kg'] > 20 else P['turn_min'] for s in q['sides']))
        # blanks that fit are clamped on pallets of the mill cell while the machine still cuts the load before: only the pallets are changed
        on = [s for s in q['sides'] if s['pallet']]
        still = 60 * P['bed_min'] + P['pallet_s'] * math.ceil(sum(s['a'] * s['b'] for s in on) / (P['fill'] * 468 * 236)) + 60 * sum(P['heavy_min'] if s['kg'] > 20 else P['turn_min'] for s in q['sides'] if not s['pallet'])  # fmt: skip
        litres = sum(s['chips'] for s in q['sides'])
        # once more between two loads, while the bed is loaded
        empty = max(0, math.ceil(litres / (P['tray_l'] * P['tray_use'])) - 1)
        still += 60 * P['tray_min'] * empty
        people += 60 * P['tray_min'] * (empty + 1)
        rows.append(dict(load=i, stands=q['stands'], metal=q['metal'], blanks=len(q['sides']), cutters=' '.join(sorted(q['cutters'])), heads=' '.join(sorted(heads)),
                         kg=round(sum(s['kg'] for s in q['sides'])), cut_s=round(cut), other_s=round(fixed), people_s=round(people), still_s=round(still), chips_l=round(litres), stops_for_chips=empty,
                         programs='|'.join(f'{s["program"]}@{s["at"][0]:.1f},{s["at"][1] + s["front"]:.1f},{s["a"]:.1f},{s["b"] - s["front"]:.1f}' for s in q['sides'])))  # fmt: skip
        hours[q['metal']] += cut / 3600
        for s in q['sides']:
            e = each[s['program'].split('/')[0], s['part']]
            hand = P['bed_min'] * 60 / len(q['sides']) + 60 * (P['heavy_min'] if s['kg'] > 20 else P['turn_min'])
            e[0] += s['seconds'] + (fixed + still) / len(q['sides'])  # the machine stands still while a person loads it
            e[1] += hand
            e[2] += 1
            e[3] += s['hand']
    for (
        k,
        v,
    ) in jig.items():  # holes that a person drills in the ends of thick bars and on sides that never see the machine
        if v:
            each[k][1] += 60 * P['hand_min'] * v
            each[k][3] += v
    write('loads_of_the_bed.csv', rows)
    write('parts_in_reach.csv', [dict(source=k[0], part=k[1], pieces=int(of[k][0]['pieces']), sides=v[2], cell_s=round(v[0]), people_s=round(v[1]), holes_by_hand=v[3]) for k, v in sorted(each.items())])  # fmt: skip
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] + r['still_s'] for r in rows) / 3600
    print(len(good), 'set-ups in', len(rows), 'loads |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h')  # fmt: skip
    print(collections.Counter((r['stands'], r['metal']) for r in rows))
    for k, v in sorted(count.items()):
        print(k, v)


if __name__ == '__main__':
    main()
