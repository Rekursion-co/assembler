"""May this blank lie here on the bed of the long mill? The planner (design/LongMill/src/plan.py) asks it for each blank before it takes a place, with the same functions that the machine uses:
does the probe find the blank and each of its neighbours, and do the angle heads pass what stands beside a bar? Whether the cutters of the disc pass is asked by the planner itself.

python bedfits.py --table FOLDER   writes design/LongMill/data/end_holes.csv from the drilling programs: what the heads do at the ends of bars. FOLDER: with drilling/ in it
python bedfits.py --check          asks for every blank of the finished plan, and whether end_holes.csv knows every end
python bedfits.py --test           plants mistakes in the plan, and each has to be noticed

    bed = bedfits.Bed('end', up=30)
    why = bed.refuses(blank)     '' or a reason that begins with one of WHY. blank: dict(program, x, y, wide, long, high, clamps, turn, under, half)
    bed.add(blank)
    bedfits.alone(blank)         the same with nothing beside it: then this side can never be made here

program: as in loads_of_the_bed.csv, for both ends of a bar with a +. x, y, wide, long: its place in mm on the bed. high: of the blank.
clamps: [(x0, y0, x1, y1, top over the board, with the second strips)] of its blocks, fingers, bars and stops.
turn: 0, 90, 180 or 270 as in sheet.csv, not used for ends. under: mm by which its underside lies over the board of the strips, with a pallet and without second strips.
half: 2 for the second half of a bar that comes twice.
"""

import collections as C, copy, csv, functools, pathlib, sys

import build_cells as B, cells, disc, ends, jobs, longbed, neighbours as nb, probing

D = B.D / 'LongMill/data'
WHY = 'no flat spot on top', 'no flat face at its ends', 'an angle head', 'too high'
FAR = dict(
    bed=170.0, end=260.0
)  # mm, nothing on the spindle reaches further to the side. Beside the end of a bar it stands in front of it by the length of an angle head
FACES = 'x0', 'x1', 'y0', 'y1', 'top'
# the control program picks its touches as far as the axes go, and then refuses one outside of the room that was played. So such a place is no place
UNPLAYED = 'the probe would touch it outside of the room that was played'


@functools.cache
def known():
    f = D / 'end_holes.csv'
    size = {r['program']: tuple(float(r[k]) for k in 'xyz') for r in B.rd(D / 'work.csv')}
    return cells.load('LongMill'), B.touches('LongMill'), size, ends.reader(B.rd(f) if f.exists() else [])


class Bed:
    def __init__(s, stands='bed', up=0.0):
        s.ends, s.up, s.blanks = stands == 'end', up, []
        s.q, s.touch, s.size, s.read = known()
        s.v = s.q['values']
        s.probe = nb.cutter(*s.v['cutters'][disc.PROBE], s.v['holder'], s.v['heads'])
        s.limits = [s.q['units']['LongMill'][f'LongMill/{a}']['limits'] for a in 'XY']
        list_ = longbed.blocks(s.q, longbed.named(longbed.heights(s.q), up, stands))
        way = [r for r in list_['tool'][disc.PROBE] if r[1] == 'mill']
        lo, hi = (box['LongMill/X'] for box in jobs.room(way))
        s.room = (lo, hi), list_['span']  # where the probe went when the list was played
        s.corner = s.v['corner_x'], s.v['corner_y']

    def body(s, b):
        return b['program'], b['x'], b['y'], b['x'] + b['wide'], b['y'] + b['long'], s.up + b.get('under', 0.0) + b['high']  # fmt: skip

    def near(s, b, others):
        far = FAR['end' if s.ends else 'bed']
        x0, y0, x1, y1 = b['x'] - far, b['y'] - far, b['x'] + b['wide'] + far, b['y'] + b['long'] + far
        return [o for o in others if o is not b and o['x'] < x1 and o['x'] + o['wide'] > x0 and o['y'] < y1 and o['y'] + o['long'] > y0]  # fmt: skip

    def comes(s, places, room, spare=0.0):
        """Do both axes reach these places, and may they?"""
        return all(lo + spare - 0.01 <= c + p <= hi - spare + 0.01 for q in places for p, c, (lo, hi) in zip(q, s.corner, room))  # fmt: skip

    def high(s, b):
        """'' or why no list was played with a blank of this height at this place."""
        body = s.body(b)
        top = max(body[5], *(c[4] for c in b['clamps'])) if b['clamps'] else body[5]
        name = longbed.named(longbed.heights(s.q), top, 'end' if s.ends else 'bed')
        if not name:
            return f'too high: {top:g} mm, and the highest list was played with {max(longbed.heights(s.q))} mm'
        why = longbed.too_near(s.q, name, [body, *((f"the clamps of {b['program']}", *c) for c in b['clamps'])])
        return why and f'too high for the front: {why}'

    def reason(s, b, others):
        """'' or what is wrong with this blank beside these others."""
        if why := s.high(b):
            return why
        if s.ends:
            return s.bar(b, *s.way(b, others), s.way(b, others, s.limits)[2])
        got = s.touches(b, others)
        return probing.enough(got, 'v') or (UNPLAYED if s.touches(b, others, s.limits) != got else '')

    def way(s, b, others, room=None):
        """What stands round this blank, and whether the probe comes to a touch between all that. room: where it may go, else where it went when the list was played."""
        v, boxes = s.v, [s.body(o) for o in others]
        clamps = [(f"the clamps of {o['program']}", *c) for o in (b, *others) for c in o['clamps']]

        def may(name, touch):
            p = probing.ends(name, touch, v['probe']['ball'])
            L = nb.levels([p[0], p[2]])
            return s.comes(p, room or s.room) and not nb.meets(L, 0.0, s.probe, boxes, v['free_side'], v['free_up']) and not nb.meets(L, 0.0, s.probe, clamps, v['bar_side'], v['bar_up'])  # fmt: skip

        return boxes, clamps, may

    def touches(s, b, others, room=None):
        """The touches of a blank on the bed that the probe makes between these others, as probing.spots() gives them. design/src/cellpallets.py plays them."""
        v, may = s.v, s.way(b, others, room)[2]
        f, up = b['program'], b.get('under', 0.0) + s.up
        row = dict(zip(FACES, s.touch[(f, 2) if b.get('half') == 2 else f].split(';')))
        X, Y, Z = s.size[f]
        at = {0: lambda x, y: (x, y), 90: lambda x, y: (Y - y, x), 180: lambda x, y: (X - x, Y - y), 270: lambda x, y: (y, X - x)}[b['turn']]  # fmt: skip
        to = lambda x, y: tuple(p + q for p, q in zip(at(x, y), (b['x'], b['y'])))  # noqa: E731
        lift = lambda n, t: may(n, (*t[:4], t[4] + up))  # noqa: E731
        got = probing.spots(row, (X, Y, Z), to, v['probe']['ball'], v['probe']['bar'], 'v', lift)
        return {n: t for n, t in got.items() if n != 'top' or lift(n, t)}

    def bar(s, b, boxes, clamps, may, wide):
        v = s.v
        one = dict(name='', programs=[f"{b['program']}@{b['x']},{b['y']},{b['wide']},{b['long']}"], up=s.up)
        try:
            (bar,) = ends.bars(s.q, one, None, None, s.read)
        except ValueError as e:
            return f'an angle head: {e}'
        rows = {n: {side: dict(zip(FACES, t.split(';'))) for side, t in zip(('y0', 'y1'), s.touch[n].split('|'))} for n in b['program'].split('+')}  # fmt: skip
        got = ends.spots(bar, rows, v['probe']['ball'], v['probe']['bar'], may)
        if why := probing.enough({n: t for n, t in got.items() if n != 'top' or may(n, t)}, 'v'):
            return why
        if ends.spots(bar, rows, v['probe']['ball'], v['probe']['bar'], wide) != got:
            return UNPLAYED
        stood = [bar, *(dict(box=o) for o in boxes)]
        for f, side, to, tools, _ in bar['ends']:
            for t in tools:
                P = [ends.place(v, bar, side, to, p, v['angle_nut'] + v['angle'][t['tool']][0]) for p in t['way']]
                if why := ends.strikes(v, clamps, stood, 0, t['tool'], P):
                    return f'an angle head: {f}, {why}'
                if not s.comes(P, s.limits, v['probe']['shift']):
                    return f"an angle head: {f}, {t['tool']} would go beyond the end of an axis"
        return ''

    def refuses(s, b):
        beside = s.near(b, s.blanks)
        if why := s.reason(b, beside):
            return why
        for o in beside:
            if why := s.reason(o, [b, *s.near(o, s.blanks)]):
                return f"{why}, at {o['program']} beside it"
        return ''

    def add(s, b):
        s.blanks.append(b)


def alone(blank, stands='bed', up=0.0):
    return Bed(stands, up).refuses(blank)


def table(folder):
    angle = cells.load('LongMill')['values']['angle']
    rows = [dict(program=r['program'], **ends.holes(jobs.found(folder, r['program']), angle, jobs.gcode)) for r in B.rd(D / 'work.csv') if r['stands'] == 'end' and float(r['seconds'])]  # fmt: skip
    with open(D / 'end_holes.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(f'end_holes.csv: {len(rows)} ends of bars')


def plan():
    return {n: B.rd(D / f'{n}.csv') for n in ('loads_of_the_bed', 'bed_clamps', 'pallets', 'work')}


def blanks(T, load, size):
    """The blanks of one load as refuses() wants them."""
    pallets, out = {r['pallet']: r['programs'].split('|') for r in T['pallets']}, []
    for r in T['bed_clamps']:
        if r['load'] != load['load']:
            continue
        box = [tuple(float(v) for v in b.split(':')) for b in (r['boxes'] or '').split()]
        x, y, wide, long = (float(r[k]) for k in ('x', 'y', 'wide', 'long'))
        spot, f = f'{x},{y},{wide},{long}', r['what']
        if f.startswith('pallet '):
            for q in pallets[f.removeprefix('pallet ')]:
                a, _, at = q.partition('@')
                at, X = f'{at}@{spot}', size[a]
                to, up = longbed.lies('', a, at, X, B.pallet_high())
                (x0, x1), (y0, y1) = (sorted(v) for v in zip(to(0.0, 0.0), to(*X[:2])))
                out.append(dict(program=a, x=x0, y=y0, wide=x1 - x0, long=y1 - y0, turn=longbed.turned(a, at, X), high=X[2], under=up, clamps=box))  # fmt: skip
                box = []
            continue
        half = int(r['half'] or 0)
        turn = 0 if load['stands'] == 'end' else longbed.turned(f, spot + (f',{half}' if half else ''), size[f])
        out.append(dict(program=f, x=x, y=y, wide=wide, long=long, turn=turn, high=float(r['high']), half=half, clamps=box))  # fmt: skip
    return out


def look(T):
    """Every blank of the plan that the probe does not find, that a head does not reach, or that is too high for its place."""
    size, bad, n = {r['program']: tuple(float(r[k]) for k in 'xyz') for r in T['work']}, [], 0
    for r in T['loads_of_the_bed']:
        bed = Bed('end' if r['stands'] == 'end' else 'bed', float(r['up'] or 0))
        bed.blanks = blanks(T, r, size)
        n += len(bed.blanks)
        bad += [f"load {r['load']}, {b['program']}: {why}" for b in bed.blanks if (why := bed.reason(b, bed.near(b, bed.blanks)))]  # fmt: skip
    ends_, have = {r['program'] for r in T['work'] if r['stands'] == 'end' and float(r['seconds'])}, B.rd(D / 'end_holes.csv')  # fmt: skip
    if ends_ != {r['program'] for r in have}:
        bad.append('end_holes.csv knows other ends of bars than work.csv: run bedfits.py --table')
    return n, bad


def test():
    T = plan()
    n, none = look(T)
    print(f'bedfits.py: {n} blanks, {len(none)} without a place before anything is planted', *none[:4], sep='\n  ')
    kind = {r['load']: r['stands'] for r in T['loads_of_the_bed']}

    def pair(L, stands):
        """Two blanks beside each other in one load, none longer than 2 m."""
        many = C.defaultdict(list)
        for r in L['bed_clamps']:
            if kind[r['load']] == stands and not r['what'].startswith('pallet ') and not r['half'] and float(r['long']) < 2000:  # fmt: skip
                many[r['load']].append(r)
        for M in many.values():
            for a in M:
                for b in M:
                    if a is not b and 0 < float(b['x']) - float(a['x']) - float(a['wide']) < 30 and abs(float(a['y']) - float(b['y'])) < 5:  # fmt: skip
                        yield a, b

    def beside(L):  # its neighbour is much higher than in the plan
        a, b = min(
            (p for p in pair(L, 'bed') if float(p[0]['high']) + float(p[0]['up'] or 0) < 45),
            key=lambda p: float(p[1]['x']) - float(p[0]['x']),
        )
        b.update(high=str(119 - float(b['up'] or 0)))

    def end(L):  # the longer bar beside it reaches past its end, where the head comes down
        a, b = next(pair(L, 'end'))
        b.update(high='85', long=str(float(a['long']) + 100))

    def front(L):
        next(r for r in L['bed_clamps'] if float(r['high']) + float(r['up'] or 0) > 121).update(y='0')

    def right(L):  # 1 to 2 mm further than the probe went when the list was played, and no axis ends there yet
        size = {r['program']: tuple(float(r[k]) for k in 'xyz') for r in L['work']}
        for r in L['loads_of_the_bed']:
            if r['stands'] != 'bed':
                continue
            bed = Bed('bed', float(r['up'] or 0))
            bed.blanks = blanks(L, r, size)
            b = max(bed.blanks, key=lambda b: b['x'] + b['wide'])
            if (t := bed.touches(b, bed.near(b, bed.blanks)).get('right')) and not b.get('under'):
                far = max(p[0] for p in probing.ends('right', t, bed.v['probe']['ball']))
                by = round(bed.room[0][1] + 1.5 - bed.corner[0] - far, 1)
                q = next(q for q in L['bed_clamps'] if q['load'] == r['load'] and q['what'] == b['program'] and float(q['x']) == b['x'] and float(q['y']) == b['y'])  # fmt: skip
                boxes = [[float(v) for v in k.split(':')] for k in q['boxes'].split()]
                q.update(x=str(b['x'] + by), boxes=' '.join(':'.join(f'{v:g}' for v in (k[0] + by, k[1], k[2] + by, *k[3:])) for k in boxes))  # fmt: skip
                return

    seen = []
    for what, change in {
        'the probe has to leave the room that was played': right,
        'a high blank right beside a low one': beside,
        'a high bar beside the end of a low one': end,
        'more than 120 mm at the front of the bed': front,
        'an end of a bar without a row': lambda L: L['work'].append(dict(next(r for r in L['work'] if r['stands'] == 'end' and float(r['seconds'])), program='Programs/other_zn.nc')),  # fmt: skip
    }.items():
        L = copy.deepcopy(T)
        change(L)
        got = [w for w in look(L)[1] if w not in none]
        seen.append(bool(got))
        print(f"  {'yes' if got else 'NO '} {what}: {got[0] if got else ''}")
    print(f'bedfits.py: {sum(seen)} of {len(seen)} planted mistakes noticed')
    return bool(none) or not all(seen)


def main():
    if '--table' in sys.argv:
        return table(pathlib.Path(sys.argv[sys.argv.index('--table') + 1]))
    if '--test' in sys.argv:
        return test()
    if '--check' not in sys.argv:
        return print(__doc__)
    n, bad = look(plan())
    print(f'bedfits.py: {n} blanks, {len(bad)} faults', *bad[:8], sep='\n  ')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
