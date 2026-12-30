"""May this blank lie here on the bed of the long mill? The planner (design/LongMill/src/plan.py) asks it for each blank before it takes a place, with the same functions that the machine uses:
does the probe find the blank and each of its neighbours, and do the angle heads pass what stands beside a bar? Whether the cutters of the disc pass is asked by the planner itself.

python bedfits.py --table FOLDER   writes design/LongMill/data/end_holes.csv from the drilling programs: what the heads do at the ends of bars. FOLDER: with drilling/ in it

    bed = bedfits.Bed('end', up=30)
    why = bed.refuses(blank)     '' or a reason that begins with one of WHY. blank: dict(program, x, y, wide, long, high, clamps, turn, under, half)
    bed.add(blank)
    bedfits.alone(blank)         the same with nothing beside it: then this side can never be made here

program: as in loads_of_the_bed.csv, for both ends of a bar with a +. x, y, wide, long: its place in mm on the bed. high: of the blank.
clamps: [(x0, y0, x1, y1, top over the board, with the second strips)] of its blocks, fingers, bars and stops.
turn: 0, 90, 180 or 270 as in sheet.csv, not used for ends. under: mm by which its underside lies over the board of the strips, with a pallet and without second strips.
half: 2 for the second half of a bar that comes twice.
"""

import csv, functools, pathlib, sys

import build_cells as B, cells, disc, ends, jobs, longbed, neighbours as nb, probing

D = B.D / 'LongMill/data'
WHY = 'no flat spot on top', 'no flat face at its ends', 'an angle head', 'too high'
FAR = 130.0  # mm, nothing that hangs on the spindle reaches further to the side
FACES = 'x0', 'x1', 'y0', 'y1', 'top'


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
        x0, y0, x1, y1 = b['x'] - FAR, b['y'] - FAR, b['x'] + b['wide'] + FAR, b['y'] + b['long'] + FAR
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
        v, boxes = s.v, [s.body(o) for o in others]
        clamps = [(f"the clamps of {o['program']}", *c) for o in (b, *others) for c in o['clamps']]

        def may(name, touch):
            p = probing.ends(name, touch, v['probe']['ball'])
            L = nb.levels([p[0], p[2]])
            return s.comes(p, s.room) and not nb.meets(L, 0.0, s.probe, boxes, v['free_side'], v['free_up']) and not nb.meets(L, 0.0, s.probe, clamps, v['bar_side'], v['bar_up'])  # fmt: skip

        if s.ends:
            return s.bar(b, boxes, clamps, may)
        f, up = b['program'], b.get('under', 0.0) + s.up
        row = dict(zip(FACES, s.touch[(f, 2) if b.get('half') == 2 else f].split(';')))
        X, Y, Z = s.size[f]
        at = {0: lambda x, y: (x, y), 90: lambda x, y: (Y - y, x), 180: lambda x, y: (X - x, Y - y), 270: lambda x, y: (y, X - x)}[b['turn']]  # fmt: skip
        to = lambda x, y: tuple(p + q for p, q in zip(at(x, y), (b['x'], b['y'])))  # noqa: E731
        lift = lambda n, t: may(n, (*t[:4], t[4] + up))  # noqa: E731
        got = probing.spots(row, (X, Y, Z), to, v['probe']['ball'], v['probe']['bar'], 'v', lift)
        return probing.enough({n: t for n, t in got.items() if n != 'top' or lift(n, t)}, 'v')

    def bar(s, b, boxes, clamps, may):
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


if __name__ == '__main__':
    table(pathlib.Path(sys.argv[sys.argv.index('--table') + 1]))
