"""Writes the moves of the lathe cell: data/moves.csv, data/pieces.csv and data/around.csv.

python design/Lathe/src/program.py [--check]. The checks in verify/ play these moves and look for collisions and for moves beyond
the end of an axis. Played: the longest, the shortest and the steepest screw from the bar, the ways of the longest and the shortest
unit, short parts from a bar with every tool of the turret, and the dressing of both wheels.
"""

import csv
import math
import sys

import numpy as np
import cell
from cell import DRESS, DRILL, HOME, PX, PY, REACH, SHANK, SMALL, STATIONS, TOOL_X, TOOL_Y, TT, WHEEL, XN, YC, ZC
from kit import write

LINEAR = HOME.parent / 'Linear'
BACK = -100.0  # cross slide away from the work
OFF = 124.0  # fork of the rest away
FREE = 0.0  # turret with its free place to the work
STICK = 100.0  # the slim collet holder stands this far out of the collet
WORN = 65.0  # smallest radius of the large wheel


def box(x0, x1, y0, y1, z0, z1):
    """Two corners: the lower one first."""
    a, b = zip(*(sorted(q) for q in ((x0, x1), (y0, y1), (z0, z1))))
    return 'box ' + ' '.join(f'{v:g}' for v in a + b)


def bar(x0, x1, r, y=YC, z=ZC):
    return f'rod {x0:g} {y:g} {z:g} {x1:g} {y:g} {z:g} {r:g}'


class Program:
    def __init__(self, name):
        self.name, self.rows, self.sizes = name, [], []

    def do(self, what, station, to=None, piece='', act='', by=''):
        text = ';'.join(f'{k}={round(v, 3) + 0.0:g}' for k, v in (to or {}).items())
        self.rows.append(dict(motor=self.name, step=len(self.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip

    def put(self, what, piece, bodies, on, kg):
        """A piece appears where it is held, and hangs on that group from now on."""
        self.sizes.append(dict(motor=self.name, piece=piece, shape='bodies', bodies='|'.join(bodies), kg=round(kg, 3)))
        self.do(what, 'load', piece=piece, act='make', by='0 0 0')
        self.do(what, 'load', piece=piece, act='put', by=on)

    def gone(self, what, piece):
        self.do(what, 'load', piece=piece, act='gone')

    # places of the wheel and of a tool to values of the axes
    z = staticmethod(lambda x: {'Z': x - PX})
    x = staticmethod(lambda y: {'X': y - PY})

    def place(self, i):
        """Turret with place i to the work, the short way round from the free place."""
        a = -60.0 * i
        return {'Turret': a if a >= -180 else a + 360}


def large(r):
    """The large wheel on its flange, with the sheet over it. As the wheel hangs in the drawing."""
    return [bar(PX - 5, PX + 5, r, PY), bar(PX - 9, PX + 9, 22, PY)], [
        box(PX - 14, PX + 14, PY - 78, PY + 34, ZC + 79, ZC + 81)
    ]


def small():
    """The wheel with a groove of 90 degrees, as it stands when the spindle is upright."""
    p = lambda a, b, r: f'rod {PX:g} {PY:g} {a:g} {PX:g} {PY:g} {b:g} {r:g}'  # noqa: E731
    out = [p(ZC - 1, ZC + 1, SMALL - 3), p(ZC + 4.8, ZC + 9, 8)]
    for a, b in ((1.0, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 3.0)):
        for u in (-1, 1):
            out.append(p(ZC + min(u * a, u * b), ZC + max(u * a, u * b), SMALL - 3 + a - 0.05))
    out += [p(ZC - 4.8, ZC - 3, SMALL), p(ZC + 3, ZC + 4.8, SMALL)]
    # the back of its cover with the magnet for the switch at the spindle, which allows 16,000 turns a minute
    back = [
        box(PX - 19, PX + 17, PY - 77, PY - 24, ZC + 21, ZC + 23),
        box(PX - 19, PX + 17, PY - 77, PY - 51, ZC + 23, ZC + 39),
    ]
    return out + back


def prism(x0, x1):
    """Diamond roof of 90 degrees on the back of the beam. The small wheel gets its groove from it."""
    out = [box(x0, x1, YC - 23, YC - 14, ZC - 1, ZC + 1)]
    for a, b in ((1.0, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 3.0)):
        for u in (-1, 1):
            out.append(box(x0, x1, YC - 24 + b, YC - 14, ZC + min(u * a, u * b), ZC + max(u * a, u * b)))
    return out + [box(x0, x1, YC - 20.4, YC - 14, ZC - 5, ZC - 3), box(x0, x1, YC - 20.4, YC - 14, ZC + 3, ZC + 5)]


def shaft(name, long, d, tilt, worn=WHEEL):
    """A screw from a hard bar: ends, thread and seats in one clamping."""
    p = Program(name)
    r = d / 2
    start = XN + STICK
    tip = start + long  # end of the bar, on the centre
    wheel, hood = large(worn)
    p.do('all away', 'load', {'X': BACK, 'Rest': OFF, 'Turret': FREE})
    p.put('wheel on the spindle', 'large wheel', [shift(w, BACK) for w in wheel], 'B', 0.6)
    p.put('sheet over the wheel', 'wheel cover', [shift(w, BACK) for w in hood], 'B', 0.1)
    p.do('carriage to the left', 'load', {'Z': -200.0})
    p.do('tail to the length', 'load', {'Tail': min(tip + 12, TT) - TT})
    p.put('slim holder in the collet', 'slim holder', [bar(XN - 60, XN, 10), bar(XN, start - 28, 14), bar(start - 28, start, 17)], 'C', 0.35)  # fmt: skip
    p.put('bar through the hatch', 'bar', [bar(start - 24, tip, r)], 'C', 7.85e-6 * np.pi * r * r * (long + 24))
    p.do('centre into the bar', 'load', {'Tail': tip - TT})
    at = lambda q: p.x(YC - r - worn + q)  # q: depth. The wheel stands behind the work  # noqa: E731
    first, last = start + 8, tip - 8
    for what, angle, a, b, deep in (('thread', tilt, first + 20, last - 10, 0.8), ('seats', 0.0, first, first + 20, 1.0), ('seat at the end', 0.0, last - 10, last, 1.0)):  # fmt: skip
        p.do(f'to the {what}', 'grind', p.z(a) | {'B': angle})
        p.do(f'to the {what}', 'grind', at(-2))
        p.do('rest holds the bar', 'grind', {'Rest': 5 - r})
        for _ in range(2):
            p.do(f'{what}', 'grind', at(deep))
            p.do(f'{what}', 'grind', p.z(b) | {'C': 720.0})
            p.do('back', 'grind', at(-2))
            p.do('back', 'grind', p.z(a) | {'C': 0.0})
        p.do('rest lets go', 'grind', {'Rest': OFF})
        p.do('back', 'grind', at(-30))
        if what == 'thread':  # over the diamond and back while the bar stays in place
            y = 505.0 - (worn**2 - 53.0**2) ** 0.5
            p.do('to the diamond', 'dress', p.x(y - 30))
            p.do('to the diamond', 'dress', p.z(tip + DRESS - 8) | {'B': 0.0})
            p.do('to the diamond', 'dress', p.x(y))
            p.do('over the diamond', 'dress', p.z(tip + DRESS + 8))
            p.do('back', 'dress', p.x(y - 30))
    p.do('all away', 'load', {'X': BACK})
    p.do('tail lets go', 'load', {'Tail': min(tip + 12, TT) - TT})
    p.gone('taken out through the hatch', 'bar')
    return p


def ways(name, nominal):
    """Both ways of a unit in one clamping. The base lies on a beam between head and tail, the spindle hangs from above."""
    p = Program(name)
    first = 4812.0  # begin of the ways
    base0, base1 = first - 47, first - 47 + nominal + 70
    way1 = base0 + nominal + 31
    tip = base1 + 13
    low = ZC - 13.3
    p.do('all away', 'load', {'X': BACK, 'Rest': OFF, 'Turret': FREE, 'Z': -200.0})
    p.do('tail to the length', 'load', {'Tail': min(tip + 12, TT) - TT})
    beam = [bar(XN - 60, 4712, 10), box(4712, 4724, YC - 20, YC + 20, low - 40, ZC + 12), box(4712, tip, YC - 30, YC + 30, low - 40, low), box(base1 + 2, tip, YC - 14, YC + 14, low, ZC + 7), *prism(tip - 13, tip - 1)]  # fmt: skip
    p.put('beam in the collet', 'beam', beam, 'C', 12.0 * nominal / 600)
    p.do('centre into the beam', 'load', {'Tail': tip - TT})
    parts = [box(base0, base1, YC - 30, YC + 30, low, low + 8)]
    for s in (-1, 1):
        side = lambda a: sorted((YC + s * a, YC + s * 30.0))  # noqa: B023, E731
        parts.append(box(first, way1, *side(22.5), ZC - 1, ZC + 1))
        for a, b in ((1.0, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 3.0)):
            for u in (-1, 1):
                parts.append(box(first, way1, *side(21.5 + b), ZC + min(u * a, u * b), ZC + max(u * a, u * b)))
        parts += [box(first, way1, *side(25.1), low + 8, ZC - 3), box(first, way1, *side(25.1), ZC + 3, low + 18)]
    p.put('base with its ways on the beam', 'base plate', parts, 'C', 2.4 * nominal / 600)
    # small wheel: drawn upright, so it is put on while the spindle is upright
    p.do('spindle upright', 'load', {'B': -90.0})
    q = [w for w in small()]
    p.sizes.append(dict(motor=name, piece='small wheel', shape='bodies', bodies='|'.join(shift(shift(w, BACK), -200.0, 0) for w in q), kg=0.1))  # fmt: skip
    p.do('small wheel on', 'load', piece='small wheel', act='make', by='0 0 0')
    p.do('small wheel on', 'load', piece='small wheel', act='put', by='B')
    gap = way1 + 19.5  # behind the ways there is room for the wheel, the end block comes here later
    p.do('behind the ways', 'grind', p.z(gap))
    p.do('between the ways', 'grind', p.x(YC))
    for s in (-1, 1):
        y = YC + s * (21.5 - (SMALL - 3))
        for _ in range(2):
            p.do('to the way', 'grind', p.x(y))
            p.do('along the way', 'grind', p.z(first - 5))
            p.do('back', 'grind', p.z(gap))
        p.do('between the ways', 'grind', p.x(YC))
    p.do('out sideways', 'dress', p.x(YC - 60))
    p.do('to the prism', 'dress', p.z(tip - 7))
    p.do('into the prism', 'dress', p.x(YC - 24 - (SMALL - 3)))
    p.do('back', 'dress', p.x(YC - 60))
    p.do('away', 'load', {'X': BACK})
    p.gone('taken out', 'base plate')
    return p


def shift(text, by, way=1):
    """Moves a body along the cross slide, or along the bed with way=0."""
    kind, *v = text.split()
    v = [float(q) for q in v]
    v[way] += by
    v[way + 3] += by
    return kind + ' ' + ' '.join(f'{q:g}' for q in v)


def short(name, d, long):
    """A short part from a bar in the collet: faced, turned, drilled, bored, a thread, and measured."""
    p = Program(name)
    r = d / 2
    wheel, hood = large(WHEEL)
    p.do('all away', 'load', {'X': BACK, 'Rest': OFF, 'Turret': FREE, 'Tail': 0.0})
    p.put('wheel on the spindle', 'large wheel', wheel_at(wheel, BACK), 'B', 0.6)
    p.put('sheet over the wheel', 'wheel cover', wheel_at(hood, BACK), 'B', 0.1)
    p.put('bar in the collet', 'bar', [bar(4470, XN + 3, r), bar(XN + 3, XN + 3 + long, r)], 'C', 1.0)
    end = XN + 3 + long
    for name_ in ('turn', 'drill', 'bore', 'thread', 'probe', 'turn'):
        i = STATIONS.index(name_)
        p.do('away to turn the turret', 'turn', p.z(end + 60 - TOOL_X) | p.x(YC - 140))
        p.do(f'{name_} to the work', 'turn', p.place(i))
        # tips of the tools stand 23 mm left of the middle of the disc, the probe 9 mm, the drill 70 mm
        tip = {'drill': -70.0, 'bore': -70.0, 'probe': SHANK}.get(name_, -23.0)
        go = lambda x: p.z(x - TOOL_X - tip)  # noqa: B023, E731
        if name_ in ('drill', 'bore'):
            line = YC - TOOL_Y - DRILL
            p.do('in front of the bar', 'turn', go(end + 3))
            p.do('in front of the bar', 'turn', p.x(line))
            p.do(f'{name_}s', 'turn', go(end - 0.2))
            p.do('back', 'turn', go(end + 3))
            p.do('back', 'turn', p.x(YC - 140))
            continue
        touch = lambda q: p.x(YC - q - TOOL_Y - REACH)  # noqa: E731
        p.do('beside the bar', 'turn', go(end - 4 if name_ == 'probe' else end + 1))
        p.do('to the diameter', 'turn', touch(r + 0.3))
        if name_ != 'probe':
            p.do('along the bar', 'turn', go(XN + 7) | {'C': 720.0})
        p.do('back', 'turn', p.x(YC - 140) | {'C': 0.0})
    p.do('all away', 'load', {'X': BACK, 'Turret': FREE})
    return p


def wheel_at(bodies, dx):
    return [shift(b, dx) for b in bodies]


def surroundings():
    """The bodies of the factory round the bay."""
    import around

    around.NEAR = np.array([[4300, 0, 1300], [6000, 1000, 1900]], float)
    around.main()


def main():
    rows = [r for r in csv.DictReader(open(LINEAR / 'data/choice.csv', encoding='utf8')) if r['own'] == 'yes' and r['kind'] == 'unit']  # fmt: skip
    sizes = sorted({float(r['rail_mm']) for r in rows})
    read = lambda n: list(csv.DictReader(open(LINEAR / n, encoding='utf8')))  # noqa: E731
    deep = next(float(r['value']) for r in read('inputs/unit.csv') if r['name'] == 'thread_deep')
    tilt = lambda d, lead: -round(math.degrees(math.atan(lead / math.pi / (d - deep))), 1)  # noqa: E731
    screws = [(float(r['long_mm']), *map(float, r['size'].split(' x '))) for r in read('data/bill.csv')]
    short_ = min(screws, key=lambda s: (s[0], tilt(*s[1:])))
    steep = min(screws, key=lambda s: (tilt(*s[1:]), -s[0]))
    all_ = [
        shaft('longest screw', sizes[-1] + 22 + 16, 10, -19.2),
        shaft('longest screw, worn wheel', sizes[-1] + 22 + 16, 10, -4.0, WORN),
        shaft('shortest screw', short_[0], short_[1], tilt(*short_[1:])),  # the tail goes nowhere further left
        shaft('steepest screw', steep[0], steep[1], tilt(*steep[1:])),  # and the wheel tilts nowhere further
        ways('ways of the longest unit', sizes[-1]),
        ways('ways of the shortest unit', sizes[0]),
        short('short part, thick', 26, 90.0),
        short('short part, thin', 6, 20.0),
    ]
    write('data/moves.csv', [r for p in all_ for r in p.rows])
    write('data/pieces.csv', [r for p in all_ for r in p.sizes])
    print(sum(len(p.rows) for p in all_), 'moves')
    surroundings()


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('moves', 'pieces', 'around')]
    read = lambda n: n.read_bytes().replace(b'\r', b'') if n.exists() else b''  # noqa: E731
    before = {n: read(n) for n in names}
    main()
    old = [n.name for n in names if read(n) != before[n]]
    print('files of the lathe program that were old:', ', '.join(old) or 'none')
    return cell.check() or bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
