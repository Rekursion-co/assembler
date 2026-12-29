"""Puts the work of the long mill on its bed, load by load. Writes data/loads_of_the_bed.csv, data/parts_in_reach.csv and data/reach.csv.

python design/LongMill/src/plan.py. Needs data/work.csv of work.py, data/near_sides.csv of bed.py and data/proof.csv of `verify mill proof long`.
A part belongs to the long mill only if it can make all its sides. A load holds one metal and needs no more cutters than the disc holds.
Every clamp gets its place: data/bed_clamps.csv for the strips of the bed, data/pallets.csv and data/clamps.csv for the pallets, as in the mill cell.
Four kinds of load:
bed: blanks beside each other on the strips, their long sides along the bed. Small ones stand on pallets of the mill cell.
vice: like bed, but in two vices. Three strips come off for them.
end: bars side by side. Their ends stand free, so that an angle head comes at them from the front and from the back.
pit: one tall base, the last plate of the table is out.
"""

import collections
import csv
import math
import pathlib
import sys

import bed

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
S = bed.S
cell = bed.load(
    'mill_plan', MILL / 'src/plan.py'
)  # the planner of the pallets, with the programs and cutters of this mill
cell.FLANKS = {k: dict(r, long=r['long'] if r['read'] == '1' else '', short=r['short'] if r['read'] == '1' else '') for k, r in bed.NEAR.items()}  # fmt: skip
cell.TALL_ROOM = cell.LOW = 1e9  # no store and no arm here
cell.P['clamp_N'] = P['clamp_N']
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


def pallets(small):
    """Small blanks on pallets of the mill cell, by its own planner. Each pallet comes on the bed like one blank."""
    out = []
    discs = {m: cell.fillings([s['cut'] for s in small if s['metal'] == m]) for m in {s['metal'] for s in small}}
    for i, p in enumerate(cell.pack(small, discs), 1):
        sides = []
        for row in p['rows']:
            for q in row['sides']:
                long, deep = next(w[:2] for w in q['ways'] if w[3] == q['marks'])
                sides.append(
                    q | dict(a=deep, b=long, at=(row['v'], q['u']))
                )  # the long side of the pallet lies along the bed
        out.append(dict(program=f'pallet {i}', metal=p['metal'], stands='bed', held='clamps', a=cell.B['wide'], b=cell.B['long'], high=25 + max(q['high'] for q in sides), room=P['width'], along=P['length_holes'],
                        cut=p['cutters'], heads=set(), kg=p['kg'], how=('block', 2), near=dict(below=[[], []], top=[[], []]), first=S['first'], gap=P['gap'], sides=sides, rows=p['rows'], no=i))  # fmt: skip
    return out


def pack(sides):
    """[{metal, stands, sides with their places, cutters}], the longest first. A shelf holds blanks beside each other."""
    loads = []
    for s in sorted(sides, key=lambda s: (s['stands'], s['held'], -s['b'], -s['a'], s['program'])):
        best, side = None, P['vice_in'] if s['held'] == 'vice' else 0.0
        for q in loads if s['stands'] != 'pit' else ():
            if (q['metal'], q['stands'], q['held']) != (s['metal'], s['stands'], s['held']):
                continue
            if len(q['cutters'] | s['cut']) > POCKETS or q['kg'] + s['kg'] > P['kg_most']:
                continue
            if s['held'] == 'vice' and q['vices'] >= P['vices']:
                continue
            if 'no' in s and q['pallets'] >= S['pallets']:
                continue
            new = len(s['cut'] - q['cutters'])
            if best and best[0] <= new:
                continue
            for row in q['rows']:
                x = row['x'] + bed.beside(max(row['how'], s['how'][0]), row['a'])
                if x + s['a'] <= s['room'] and (at := place(s, row['y'], row['y'] + row['deep'])):
                    best = (new, q, row, x, at)
                    break
            else:
                if q['deep'] + s['gap'] <= s['along'] and (at := place(s, q['deep'] + s['gap'], s['along'])):
                    best = (new, q, None, side, at)
            if best and best[1] is q and s['stands'] == 'end' and len(q['under'] | set(best[4][1])) > S['riser_strips']:
                best = None  # no second strips left
            if best and best[0] == 0:
                break
        if best is None:
            q = dict(metal=s['metal'], stands=s['stands'], held=s['held'], cutters=set(), rows=[], deep=-s['gap'], vices=0, pallets=0, kg=0.0, sides=[], under=set())  # fmt: skip
            loads.append(q)
            best = (0, q, None, side, place(s, 0.0, s['along']))
        _, q, row, x, (y, on) = best
        if row is None:
            row = dict(y=max(0.0, q['deep'] + s['gap']), deep=0.0)
            row['deep'] = y + s['b'] - row['y']
            q['rows'].append(row)
            q['deep'] = y + s['b']
        row |= dict(x=x, a=s['a'], how=s['how'][0])
        q['under'] |= set(on)
        q['cutters'] |= s['cut']
        q['kg'] += s['kg']
        q['vices'] += s['held'] == 'vice'
        q['pallets'] += 'no' in s
        q['sides'].append(s | dict(at=(x, y), strips=on))
    return loads


def off_the_screws(load):
    """Second strips have no thread at the places of their own screws. If a block needs one of them, all blanks on these strips move by one groove, or by more."""
    lost = {k * S['strip_long'] + S[n] for k in (0, 1) for n in ('riser_in', 'riser_out')}
    back = S['raster'] * 1.5  # from the stop of a block to its two screws
    groups = []
    for s in load['sides'] if load['stands'] == 'end' else ():
        near = [g for g in groups if any(set(q['strips']) & set(s['strips']) for q in g)]
        groups = [g for g in groups if g not in near] + [[q for g in near for q in g] + [s]]
    for g in groups:
        for move in (S['raster'] * k for k in range(6)):
            stops = {40 + move + s['at'][0] + v for s in g for v in (0.0, bed.beside('block', s['a']))}
            fits = all(s['at'][0] + move + s['a'] <= s['room'] for s in g)
            if fits and not any(abs(v - back - w) < 0.1 for v in stops for w in lost):
                break
        else:
            sys.exit(f'no place for the clamps on second strips: {g[0]["program"]}')
        for s in g:
            s['at'] = (s['at'][0] + move, s['at'][1])


def place(s, start, last):
    """Where this blank begins along the bed, and the strips that hold it. Nothing if it does not fit before `last`."""
    if s['stands'] == 'bed' and s['high'] > P['usual_high']:
        start = max(start, P['behind'])
    if s['stands'] == 'pit' or s['held'] == 'vice':
        return (start, []) if start + s['b'] <= last + 1e-6 else None
    if s['b'] > P['length_holes']:  # turned end for end, its tail stands in the hatch
        return bed.seat(*s['how'], s['near'], 0.0, s['b'], s['first'], 1e9) if start == 0 else None
    return bed.seat(*s['how'], s['near'], start, s['b'], s['first'], last)


def held(r):
    """How a side is held: ('pallet', ways), ('block' or 'finger', strips), ('vice', 0), ('pit', 0), or a reason why it cannot be."""
    if r['stands'] == 'pit' or r['held'] == 'vice':
        return ('pit' if r['stands'] == 'pit' else 'vice'), 0
    near, slim = bed.NEAR[r['program']], ('no place for the clamps', 0)
    x, y, z = float(r['x']), float(r['y']), float(r['z']) + float(near['thicker'])
    if r['stands'] == 'end':
        how = bed.wants(r, end=True)
        return how if how[1] and bed.seat(*how, dict(below=[[], []], top=[[], []]), 0.0, z, S['first_end'], 1e9) else ('no place for the clamps', 0)  # fmt: skip
    small = max(x, y) <= 468 and min(x, y) <= 236 and x * y * z * KG[r['metal']] < 15
    if small and z <= P['high'] - 25 and all(z + OUT[q.split(':')[0]] <= cell.TALL for q in r['cutters'].split()):
        if ways := cell.places(r):
            return 'pallet', ways
    # a small or slim piece that only gets holes: a vice, on a spacer, so that every tool stays over the jaws
    grip = min(P['vice_mm'], z - 1, min(float(near['long']), float(near['short'])) - S['clear'])
    if max(x, y) <= P['vice_long'] and min(x, y) <= 125 and r['kind'] == 'holes' and grip >= P['vice_least']:
        foot = (
            P['vice_floor'] if z > P['vice_high'] - P['vice_floor'] else P['vice_high']
        )  # a high one stands on the floor of the vice
        if foot + z + max(OUT[q.split(':')[0]] for q in r['cutters'].split()) <= P['tall'] + 25:
            slim = ('vice', 0)
    if min(x, y) > (P['width'] if r['kind'] == 'outline' else P['width_holes']):
        return 'no place for the clamps', 0
    how = bed.wants(r)
    last = 1e9 if max(x, y) > P['length_holes'] else P['length_holes']
    if how[1] and bed.seat(*how, near, P['behind'] if z > P['usual_high'] else 0.0, max(x, y), S['first'], last):
        return how
    return slim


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
        near = bed.NEAR.get(r['program'], dict(below=[[], []], top=[[], []], thicker=0))
        # turned end for end, its tail stands in the hatch
        twice = r['stands'] == 'bed' and max(x, y) > P['length_holes']
        room, along, gap, first = P['width_holes'] if r['kind'] == 'holes' else P['width'], P['length_holes'], P['gap'], S['first']  # fmt: skip
        if r['stands'] == 'end':  # both ends in one clamping. The bar lies along the bed on its wider side
            a, b, high = max(x, y), z, min(x, y)
            room, along, gap, first = P['width'], BARS[1] - BARS[0], TIP, S['first_end']
            for e in ends[1:]:
                names.append(e['program'])
                for q in e['cutters'].split():
                    cut[q.split(':')[0]] = cut.get(q.split(':')[0], 0.0) + float(q.split(':')[1])
        else:
            a, b, high = min(x, y), max(x, y), z + float(near['thicker'])
            if r['held'] == 'vice':  # one vice, 125 mm wide, 330 mm long with its screw
                a, b = max(b, 125.0), 330.0
            if r['stands'] == 'pit':
                room, along = 1e9, 1e9
            if twice:
                cut = {k: v / 2 for k, v in cut.items()}
        kg = x * y * high * KG[r['metal']] if r['stands'] != 'end' else x * y * z * KG[r['metal']]
        if r['stands'] == 'pit':
            kg = 60.0  # a welded frame, not a block
        elif r['part'] in TUBES:
            kg = TUBES[r['part']]
        one = dict(program='+'.join(names), part=r['part'], kind=r['kind'], metal=r['metal'], stands=r['stands'], held=r['held'], a=a, b=b, high=high, room=room, along=along, gap=gap, first=first,
                   seconds=sum(cut.values()), cut={k for k in cut if not k.startswith('H') or k in FAST}, heads={k for k in cut if k.startswith('H') and k not in FAST},
                   kg=kg, near=near, how=r['how'], chips=float(r['cut_mm3']) / 1e6 * P[f'chips_{r["metal"]}'], hand=sum(int(e['hand'].split(' ')[0]) for e in rows if e['program'] in names and e['hand'][:1].isdigit()))  # fmt: skip
        if r['how'][0] == 'pallet':
            one |= dict(ways=r['how'][1], held='pallet')
        for k in range(2 * n if twice else n):
            other = dict(below=bed.turned(near['below'], b), top=bed.turned(near['top'], b))
            out.append(dict(one, near=other) if twice and k % 2 else dict(one))
    return out


def loose(s):
    """How many free ends of a thin blank need a loose block under them, so that a drill does not bend them down."""
    if 'no' in s or s['stands'] != 'bed':
        return 0
    under = [c for c in bed.strips(s['first']) if s['at'][1] < c < s['at'][1] + s['b']]
    out = 0
    for free in (min(under) - s['at'][1], s['at'][1] + min(s['b'], P['length_holes']) - max(under)):
        free -= S['strip_wide'] / 2
        stiff = bed.E_MOD[s['metal']] * min(s['a'], 50 + 2 * free) * s['high'] ** 3 / 12
        out += free > 0 and S['drill_N'] * free**3 / (3 * stiff) > S['sag']
    return out


# H10 is a cutter in the disc, H4.2 a head in the rack
FAST = {r['id'] for home in (MILL, HOME) for r in table(home / 'inputs/cutters.csv')}
OUT = {r['id']: float(r['out']) for home in (HOME, MILL) for r in table(home / 'inputs/cutters.csv')}


def main():
    of = collections.defaultdict(list)
    for r in table(HOME / 'data/work.csv'):
        r['why'] = why_not(r)
        r['how'] = held(r) if not r['why'] and r['stands'] != 'hand' else ('', 0)
        if r['how'][0] == 'vice':
            r['held'] = 'vice'
        if r['how'][0] and not r['how'][1] and r['how'][0] not in ('vice', 'pit'):
            r['why'] = r['how'][0]
        of[r['program'].split('/')[0], r['part']].append(r)
    good, small, count, hours, jig = [], [], collections.Counter(), collections.Counter(), collections.Counter()
    for key, rows in sorted(of.items()):
        bad = [r['why'] for r in rows if r['why'] not in ('', 'nothing to cut')]
        n = int(rows[0]['pieces'])
        why = max(set(bad), key=lambda w: (w == 'too big', bad.count(w), w)) if bad else 'made in the long mill'
        count[key[0], why] += n
        if not bad:
            for q in sides_of(rows, n):
                (small if q['held'] == 'pallet' else good).append(q)
            jig[key] = sum(r['holes'] and int(r['holes']) for r in rows if r['stands'] == 'hand')
            jig[key] += sum(int(r['hand'].split(' ')[0]) for r in rows if r['why'] and r['hand'][:1].isdigit())
    on = pallets(small)
    loads = sorted(pack(good + on), key=lambda q: (q['stands'], q['held'], q['metal']))
    for q in loads:
        off_the_screws(q)
    rows, clamps, each = [], [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    for i, q in enumerate(loads, 1):
        blanks, still = [], 60 * P['bed_min']  # the machine stands still
        for s in q['sides']:
            if s['stands'] != 'pit':  # a vice has its own jaws and stands on no strip
                clamps.append(dict(load=i, what=s['program'], held='vice' if s['held'] == 'vice' else s['how'][0], x=f'{s["at"][0]:g}', y=f'{s["at"][1]:g}', wide=round(s['a'], 2), long=round(s['b'], 2), high=round(s['high'], 2),
                                   strips=' '.join(f'{c:g}' for c in s['strips'] if s['held'] != 'vice'), loose=0 if s['held'] == 'vice' else loose(s)))  # fmt: skip
            if (
                'no' in s
            ):  # clamped beside the machine while it still cuts the load before. Only the pallets are changed
                still += P['pallet_s']
                blanks += [
                    t | dict(at=(s['at'][0] + t['at'][0], s['at'][1] + t['at'][1]), by=60 * P['turn_min'])
                    for t in s['sides']
                ]
            else:
                by = 60 * (P['heavy_min'] if s['kg'] > 20 else P['turn_min']) + 60 * P['clamp_min'] * len(s['strips'])
                if s['stands'] == 'end' and s['b'] > s['along']:  # too long for both ends at once: turned end for end
                    by *= 2
                still += by
                blanks.append(s | dict(by=by))
        cut = sum(s['seconds'] for s in blanks)
        heads = set().union(*(s['heads'] for s in blanks))
        fixed = (len(q['cutters']) + 1) * P['change_s'] + len(heads) * P['head_s'] + len(blanks) * P['probe_s']
        litres = sum(s['chips'] for s in blanks)
        # once more between two loads, while the bed is loaded
        empty = max(0, math.ceil(litres / (P['tray_l'] * P['tray_use'])) - 1)
        still += 60 * P['tray_min'] * empty
        people = 60 * P['bed_min'] + sum(s['by'] for s in blanks) + P['pallet_s'] * q['pallets'] + 60 * P['tray_min'] * (empty + 1)  # fmt: skip
        rows.append(dict(load=i, stands=q['stands'], metal=q['metal'], blanks=len(blanks), pallets=q['pallets'], cutters=' '.join(sorted(q['cutters'])), heads=' '.join(sorted(heads)),
                         kg=round(q['kg']), cut_s=round(cut), other_s=round(fixed), people_s=round(people), still_s=round(still), chips_l=round(litres), stops_for_chips=empty,
                         programs='|'.join(f'{s["program"]}@{s["at"][0]:.1f},{s["at"][1]:.1f},{s["a"]:.1f},{s["b"]:.1f}' for s in blanks)))  # fmt: skip
        hours[q['metal']] += cut / 3600
        for s in blanks:
            e = each[s['program'].split('/')[0], s['part']]
            e[0] += s['seconds'] + (fixed + still) / len(blanks)
            e[1] += people / len(blanks)
            e[2] += 1
            e[3] += s['hand']
    bars, boards = [], []
    for p in on:
        k = 0
        boards.append(dict(pallet=p['no'], metal=p['metal'], blanks=len(p['sides']), bars=len(p['rows']), cutters=' '.join(sorted(p['cut'])), high=max(t['high'] for t in p['sides']), kg=round(p['kg'], 1), empty_above=1,
                           programs='|'.join(f'{t["program"]}@{t["u"]:g},{row["v"]:g}{t["marks"]}' for row in p['rows'] for t in row['sides'])))  # fmt: skip
        for row in p['rows']:
            front = row['v'] + cell.behind(row['deep'])
            tight = ' '.join(f'{k + j}:{u:g}' for j, t in enumerate(row['sides'], 1) for u in t['on'])
            k += len(row['sides'])
            bars.append(dict(pallet=p['no'], row=row['v'], bar=front, screws=' '.join(f'{u:g}' for u in cell.threads(front)), clamps=tight))  # fmt: skip
    for (
        k,
        v,
    ) in jig.items():  # holes that a person drills in the ends of thick bars and on sides that never see the machine
        if v:
            each[k][1] += 60 * P['hand_min'] * v
            each[k][3] += v
    write('loads_of_the_bed.csv', rows)
    write('bed_clamps.csv', clamps)
    write('clamps.csv', bars)
    write('pallets.csv', boards)
    write('parts_in_reach.csv', [dict(source=k[0], part=k[1], pieces=int(of[k][0]['pieces']), sides=v[2], cell_s=round(v[0]), people_s=round(v[1]), holes_by_hand=v[3]) for k, v in sorted(each.items())])  # fmt: skip
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] + r['still_s'] for r in rows) / 3600
    need = collections.Counter()
    for r in clamps:  # a block stands on both sides of a blank, and between two blanks one is enough
        need[r['load'], r['held']] += len(r['strips'].split()) * (1 if r['held'] == 'block' and r['x'] != '0' else 2)
    for kind in ('block', 'finger'):
        print(kind + 's in one load, at most', max((v for k, v in need.items() if k[1] == kind), default=0), end=', ')
    print('loose blocks', max(collections.Counter(r['load'] for r in clamps for _ in range(r['loose'])).values(), default=0),
          '| pallets', len(on), 'with', len(bars), 'bars, in one load at most', max(r['pallets'] for r in rows))  # fmt: skip
    print(len(good) + len(small), 'set-ups in', len(rows), 'loads |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h')  # fmt: skip
    print(collections.Counter((r['stands'], r['metal']) for r in rows))
    for k, v in sorted(count.items()):
        print(k, v)


def check():
    """Plans again and says which saved table was old. Leaves the newest tables."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('loads_of_the_bed', 'bed_clamps', 'clamps', 'pallets', 'parts_in_reach', 'reach')]  # fmt: skip
    before = {n: n.read_bytes().replace(b'\r', b'') if n.exists() else b'' for n in names}
    main()
    old = [n.name for n in names if n.read_bytes().replace(b'\r', b'') != before[n]]
    print('tables of the bed that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
