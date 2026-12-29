"""Writes the moves of the gauge cell: data/moves.csv, data/pieces.csv and data/around.csv.

python design/Gauge/src/program.py [--check]. The checks in verify/ play these moves and look for collisions and for moves beyond
the end of an axis. Played: the largest part, the longest part, a long and a wide thin plate that are gripped twice, a bearing block with a fit, the smallest
part, the plate with the master rings and a step for depths, and a ground bar that shows how straight the arm runs.
"""

import sys

import numpy as np
import cell
from cell import BALL, FLOOR, HOME, JAW, JW, LONG, LONG2, OPEN, PAD, RB, RING, THICK, THICK2, TIP, TRAY_IN, TRAY_OUT, WAY, WIDE, WIDE2, XB, XC, XE, XM, XP, XT, YB, YC, YM, YP, ZB, ZM, ZT  # fmt: skip
from kit import write

OUT = 2.7  # the middle of the cone runs this far beside an edge: 3 mm of cone above the ring leave a chamfer of 0.3 mm
HOP = 1509.0  # lower side of a part that passes over probe, cutter and brush
FRONT = 2156.0  # no part comes nearer to the front wall
NEAR = 3.0  # mm before the ball touches
SPIN = 2448.0  # the longest part has room here to turn
STEP, NOTCH = 13.0, (
    35.0,
    24.0,
    12.0,
)  # mm deep, and u, v, width: a slot in the side of the master plate, clear of its rings and of the jaws
BESIDE = 12.0  # mm from the middle of this slot to the two places beside it. Both sides, so a plate that hangs askew shows the same step
BAR = 320.0, 10.0, 50.0  # ground bar, it stands on its narrow side
PAST = 84.0  # degrees of the wrist while it lies along the cell: 6 less than square, so that it passes 4 mm beside ring and cone


def solid(long, wide, thick, holes=()):
    """Boxes of a plate with square holes, middle at 0 0, lower side at 0. holes: (u, v, width)."""
    us = sorted({-long / 2, long / 2, *(u + s * d / 2 for u, _, d in holes for s in (-1, 1))})
    vs = sorted({-wide / 2, wide / 2, *(v + s * d / 2 for _, v, d in holes for s in (-1, 1))})
    out = []
    for a, b in zip(us, us[1:]):
        run = None
        for c, d in zip(vs, vs[1:]):
            m, n = (a + b) / 2, (c + d) / 2
            if any(abs(m - u) < w / 2 and abs(n - v) < w / 2 for u, v, w in holes):
                run = None
            elif run:
                run[3] = d
            else:
                run = [a, b, c, d]
                out.append(run)
    return [(c, a, 0.0, d, b, thick) for a, b, c, d in out]


class Program:
    """A part lies with its length along y. u runs along its length, v along its width."""

    def __init__(self, name, long, wide, thick, grip, holes=(), kg=1.0):
        self.name, self.rows, self.sizes = name, [], []
        self.long, self.wide, self.thick, self.grip, self.holes, self.kg = long, wide, thick, grip, holes, kg
        self.turn, self.shift = 0.0, 0.0  # angle of the wrist, and where along the part the jaws hold it
        self.over = 1  # -1 after the part is turned over: v runs the other way
        self.what = 'part'

    def do(self, what, station, to=None, piece='', act='', by=''):
        text = ';'.join(f'{k}={round(v, 3) + 0.0:g}' for k, v in (to or {}).items())
        self.rows.append(dict(motor=self.name, step=len(self.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip

    def put(self, what, piece, bodies, on, kg):
        text = '|'.join('box ' + ' '.join(f'{v:g}' for v in b) for b in bodies)
        self.sizes.append(dict(motor=self.name, piece=piece, shape='bodies', bodies=text, kg=round(kg, 3)))
        self.do(what, 'load', piece=piece, act='make', by='0 0 0')
        self.do(what, 'load', piece=piece, act='put', by=on)

    def level(self, bottom):
        """Height of the arm for the lower side of the part."""
        return {'Z': bottom + self.grip - JAW}

    def at(self, x, y, u=0.0, v=0.0):
        """Arm so that the point u, v of the part stands at x, y."""
        c, s = (round(float(f(np.radians(self.turn))), 9) for f in (np.cos, np.sin))
        v, u = v * self.over, u - self.shift
        return {'X': x - (v * c - u * s) - XC, 'Y': YC - (y - (v * s + u * c))}

    def jaws(self, gap):
        q = max(81.0 - self.wide / 2 - gap, 0.0)
        return {'Grip': min(q, WAY), 'Grip B': min(q, WAY)}

    def up(self, station):
        self.do('up', station, {'Z': 0.0} if station in ('load', 'turner') else self.level(HOP))

    def spin(self, angle, station):
        if angle != self.turn:
            self.do('turns the part', station, {'C': angle})
        self.turn = angle

    def enter(self, station, angle):
        """From one station to the next high up. Turns only far enough from the walls: the longest part needs 256 mm all round."""
        new = self.rows[-1]['station'] != station
        self.up('load' if new or (self.long > LONG and angle != self.turn) else station)
        if new or angle != self.turn:
            x = max(min(self.rows_x(), 5590.0 - XC), 4890.0 - XC if self.long > LONG else -9e9)
            self.do('clear of walls and pads', station, {'Y': YC - SPIN if self.long > LONG else 120.0, 'X': x})
        self.spin(angle, station)
        if new:
            self.up(station)

    def rows_x(self):
        """Where the arm stands along x."""
        for q in reversed(self.rows):
            for w in q['to'].split(';'):
                if w.startswith('X='):
                    return float(w[2:])
        return 0.0

    def small_jaws(self):
        """The second pair of jaws, 10 mm wide at the tip."""
        for side, n in ((1, ''), (-1, ' 2')):
            for what, a, b, top in (('Jaw', 82, 94, 1646), ('Jaw pad', 81, 82, JAW + 60)):
                x0, x1 = sorted((XC + side * a, XC + side * b))
                text = '|'.join(f'box {x0:g} {YC - w:g} {lo:g} {x1:g} {YC + w:g} {hi:g}' for w, lo, hi in ((5, JAW, JAW + 34), (JW, JAW + 34, top)))  # fmt: skip
                self.do('narrow jaws on', 'load', piece=what + n, act='fit', by=text)

    def take(self, x, y, bottom, station, what):
        self.do('over the part', station, self.at(x, y) | self.jaws(5) | {'C': 0.0})
        self.do('down', station, self.level(bottom))
        self.do(what, station, self.jaws(0))
        self.do(what, station, piece=self.what, act='put', by='C')

    def leave(self, to, station, what):
        self.do(what, station, piece=self.what, act='put', by=to)
        self.do('lets go', station, self.jaws(5))

    def reach(self, u):
        """Can the point u of the part come over a tool at y YP without the part touching the front wall?"""
        s = -1 if self.turn == 180 else 1
        mid = YP - s * u
        return mid - self.long / 2 >= FRONT and mid + s * self.shift <= YC + 4

    def touch(self):
        """Probe: long sides, ends and holes."""
        h = 'probe'
        if self.long > LONG:
            return self.touch_long()
        side = TIP - min(
            8.0, self.thick * 0.7, self.grip - 1 if self.long < 48 else 9.0
        )  # the ball stays under the jaws
        near = 1.0 if self.wide > 157 else NEAR  # a wide part would reach over the holder of the ring
        for angle in (0.0, 180.0):
            self.enter(h, angle)
            for v in (-1, 1):
                for u in (-self.long * 0.45, self.long * 0.2):
                    if not self.reach(u):
                        continue
                    s = -1 if angle == 180 else 1
                    away = s * v * self.over  # side of the part on which the ball stands, along x
                    go = lambda gap: {'X': self.at(XP, YP, u, v * self.wide / 2)['X'] - away * (BALL + gap), 'Y': self.at(XP, YP, u)['Y']}  # noqa: B023, E731  # fmt: skip
                    self.do('beside the ball', h, go(near))
                    self.do('down', h, self.level(side))
                    self.do('touches a side', h, go(0))
                    self.do('back', h, go(near))
                    self.up(h)
            # the end that looks to the aisle: the part stands behind the ball
            u = -self.long / 2 if angle == 0 else self.long / 2
            go = lambda gap: self.at(XP, YP + BALL + gap, u)  # noqa: B023, E731
            self.do('before the ball', h, go(min(NEAR, 3.0) if self.long < LONG else 2.5))
            self.do('down', h, self.level(side))
            self.do('touches an end', h, go(0))
            self.do('back', h, go(2.5))
            self.up(h)
            for u, v, d in self.holes:
                if self.reach(u) != (angle == 0) and self.reach(-u):
                    continue  # this hole is measured in the other position
                if not self.reach(u):
                    continue
                go = lambda e: self.at(XP, YP + e, u, v)  # noqa: B023, E731
                self.do('over the ball', h, go(0))
                self.do('down', h, self.level(TIP - min(20.0, self.thick * 0.8)))
                for e in (-1, 1):
                    self.do('touches the hole', h, go(e * (d / 2 - BALL)))
                self.do('to the middle', h, go(0))
                self.up(h)

    def below(self, points, h='probe'):
        """The ball touches the lower side or a floor. points: (u, v, mm that this face lies higher). The arm stays low between them."""
        for i, (u, v, up) in enumerate(points):
            self.do('over the ball', h, self.at(XP, YP, u, v))
            if up or not i:
                self.do('down', h, self.level(TIP - up + NEAR))
            self.do('touches the floor' if up else 'touches the lower side', h, self.level(TIP - up))
            self.do('back', h, self.level(TIP + NEAR))
        self.up(h)

    def touch_long(self):
        """The part lies along the bed, one half after the other. Its width is measured along the arm. Its length is not measured."""
        h = 'probe'
        side = TIP - min(8.0, self.thick * 0.7)
        for angle in (90.0, -90.0):
            self.enter(h, angle)
            s = -1 if angle == 90 else 1
            for v in (-1, 1):
                away = -s * v * self.over  # side of the part that looks to the aisle or to the wall
                for u in (s * self.long * 0.45, s * self.long * 0.22):
                    go = lambda gap: self.at(XP, YP - away * (BALL + gap), u, v * self.wide / 2)  # noqa: B023, E731
                    self.do('beside the ball', h, go(NEAR))
                    self.do('down', h, self.level(side))
                    self.do('touches a side', h, go(0))
                    self.do('back', h, go(NEAR))
                    self.up(h)
            for u, v, d in self.holes:
                if s * u < self.long * 0.2:
                    continue
                go = lambda e: self.at(XP, YP + e, u, v)  # noqa: B023, E731
                self.do('over the ball', h, go(0))
                self.do('down', h, self.level(TIP - min(20.0, self.thick * 0.8)))
                for e in (-1, 1):
                    self.do('touches the hole', h, go(e * (d / 2 - BALL)))
                self.do('to the middle', h, go(0))
                self.up(h)

    def edges_long(self, skip, only):
        """The same as edges() with the part along the bed: each half of the sides, one end, and the holes of this half."""
        h = 'cutter'
        low = self.level(RING)
        for angle in (90.0,) if only else (90.0, -90.0):
            self.enter(h, angle)
            s = -1 if angle == 90 else 1
            p, q = only or (s * self.long / 2, s * (skip or -6.0))
            for v in (-1, 1):
                away = -s * v * self.over
                go = lambda u: self.at(XE, YP - away * OUT, u, v * self.wide / 2)  # noqa: B023, E731
                self.do('over the cone', h, go(p))
                self.do('down on the ring', h, low)
                self.do('along the edge', h, go(q))
                self.up(h)
            if only:
                continue
            go = lambda v: self.at(XE - OUT, YP, s * self.long / 2, v)  # noqa: B023, E731
            self.do('over the cone', h, go(-self.wide / 2))
            self.do('down on the ring', h, low)
            self.do('along the end', h, go(self.wide / 2))
            self.up(h)
            for u, v, _ in self.holes:
                if s * u >= 0:
                    self.do('hole over the cone', h, self.at(XE, YP, u, v))
                    self.do('into the hole', h, low)
                    self.up(h)

    def edges(self, skip=0.0, only=None):
        """Cutter: runs along all edges of the lower side. skip: stays this far away from the jaws. only: this stretch of the sides."""
        h = 'cutter'
        if self.long > LONG:
            return self.edges_long(skip, only)
        low = self.level(RING)
        for angle in (0.0, 180.0):
            self.enter(h, angle)
            s = -1 if angle == 180 else 1
            ends = [u for u in np.linspace(-self.long / 2, self.long / 2, 65) if self.reach(u)]
            a, b = min(ends), max(ends)
            parts = [(a, b)] if not skip else [(a, self.shift - skip), (self.shift + skip, b)]
            if only:
                parts = [only] if angle == 0 else []
            for v in (-1, 1):
                away = s * v * self.over
                for p, q in parts:
                    if q - p < 2:
                        continue
                    go = lambda u: {'X': self.at(XE, YP, u, v * self.wide / 2)['X'] - away * OUT, 'Y': self.at(XE, YP, u)['Y']}  # noqa: B023, E731  # fmt: skip
                    self.do('over the cone', h, go(p))
                    self.do('down on the ring', h, low)
                    self.do('along the edge', h, go(q))
                    self.up(h)
            if only:
                continue
            u = -self.long / 2 if angle == 0 else self.long / 2
            go = lambda v: self.at(XE, YP + OUT, u, v)  # noqa: B023, E731
            self.do('over the cone', h, go(-self.wide / 2))
            self.do('down on the ring', h, low)
            self.do('along the end', h, go(self.wide / 2))
            self.up(h)
            for u, v, _ in self.holes:
                if not self.reach(u) or (angle == 180 and self.long < 160):
                    continue
                self.do('hole over the cone', h, self.at(XE, YP, u, v))
                self.do('into the hole', h, low)
                self.up(h)

    def brush(self):
        """The upright corners. The other two follow after the part is turned over."""
        h = 'brush'
        for angle in (0.0, 180.0):
            self.enter(h, angle)
            s = -1 if angle == 180 else 1
            u, v = -s * self.long / 2, -s * self.over * self.wide / 2  # the corner in front on the left
            go = lambda gap: self.at(XB, YB + RB + gap, u, v)  # noqa: B023, E731
            self.do('behind the brush', h, go(6))
            self.do('down', h, self.level(ZB[0]))
            self.do('into the bristles', h, go(-2))
            self.do('down along the corner', h, self.level(ZB[1] - self.thick))
            self.do('back', h, go(6))
            self.up(h)

    def flip(self, over=True, shift=0.0):
        """Two pads hold the part. The jaws let go, the part turns over, the jaws take it again, maybe at another place."""
        h = 'turner'
        self.enter(h, 0.0)
        x, y, z = XT, PAD + self.long / 2, ZT - self.thick / 2
        self.do('over the pads', h, self.at(x, y))
        self.do('between the pads', h, self.level(z))
        self.do('pads close', h, {'Pad': OPEN - self.long})
        self.leave('Turn', h, 'pads hold it')
        self.up(h)
        if over:
            self.do('turns it over', h, {'Turn': 180.0})
            self.over = -self.over
        self.shift = shift
        self.do('over the part', h, self.at(x, y))
        self.do('down', h, self.level(z))
        self.do('jaws close', h, self.jaws(0))
        self.do('jaws hold it', h, piece=self.what, act='put', by='C')
        self.do('pads open', h, {'Pad': 0.0})
        self.up(h)
        if over:
            self.do('pads turn back', h, {'Turn': 0.0})


def lies(p, x, y, z):
    return [(x + a, y + b, z + c, x + d, y + e, z + f) for a, b, c, d, e, f in solid(p.long, p.wide, p.thick, p.holes)]


def part(name, long, wide, thick, grip, holes=(), kg=1.0, thin=False, small=False, beside=False):
    """beside: the part lies in the tray next to another one that is as high as parts may be when a long one is on the list."""
    p = Program(name, long, wide, thick, grip, holes, kg)
    if small:
        p.small_jaws()
    y = max(2172 + long / 2, YC - LONG)
    a = 35.0 if beside else 0.0
    skip = JW + 5.0 if thin else 0.0
    mid = (-JW - 9, JW + 9)
    p.do('home', 'load', {'X': TRAY_IN - XC, 'Y': 160.0, 'Z': 0.0, 'C': 0.0, 'Pad': 0.0, 'Turn': 0.0})
    for n, x in (('first', TRAY_IN), ('second', TRAY_OUT)) if beside else ():
        p.put(
            f'another part lies in the {n} tray',
            f'part in the {n} tray',
            [(x - 70, 2175, FLOOR, x - 30, 2660, FLOOR + THICK2)],
            'base',
            2.0,
        )
    p.put('lies in the first tray', 'part', lies(p, TRAY_IN + a, y, FLOOR), 'base', kg)
    p.take(TRAY_IN + a, y, FLOOR, 'load', 'takes it from the first tray')
    p.touch()
    p.edges(skip)
    if thin:
        p.flip(False, 60.0)
        p.edges(only=mid)
        p.flip(False, 0.0)
    p.brush()
    p.flip()
    p.edges(skip)
    if thin:
        p.flip(False, 60.0)
        p.edges(only=mid)
        p.flip(False, 0.0)
    p.brush()
    p.touch()
    p.enter('load', 0.0)
    p.do('over the second tray', 'load', p.at(TRAY_OUT + a, y))
    p.do('down', 'load', p.level(FLOOR))
    p.leave('base', 'load', 'lies in the second tray')
    p.up('load')
    return p


def masters():
    """The plate with the rings is a part like any other: gripped by the same jaws, measured at the same place.
    A slot in its side is the master for depths: as deep as the seats of the bearings, so the arm goes the same way there.
    """
    p = Program('plate with the master rings', 140, 60, 20, 10, [(-43, 0, 40), (0, 0, 25), (40, 0, 16)], 1.1)
    p.what = 'master plate'
    p.do('home', 'load', {'X': 0.0, 'Y': 100.0, 'Z': 0.0, 'C': 0.0, 'Pad': 0.0, 'Turn': 0.0})
    u, v, d = NOTCH
    p.holes.append(NOTCH)  # open below, and above it the plate is left
    plate = lies(p, XM, YM, ZM) + [
        (XM + v - d / 2, YM + u - d / 2, ZM + STEP, XM + v + d / 2, YM + u + d / 2, ZM + p.thick)
    ]
    p.holes.pop()
    p.put('lies on its stand', 'master plate', plate, 'base', 1.1)
    p.take(XM, YM, ZM, 'probe', 'takes the plate')
    for angle in (0.0, 90.0):
        p.up('probe')
        p.do('away from the wall', 'probe', {'Y': 120.0})
        p.do('turns the plate', 'probe', {'C': angle})
        for u, _, d in p.holes:
            x, y = (0.0, u) if angle == 0 else (-u, 0.0)  # at 90 degrees the length of the plate points along -x
            go = lambda e: {'X': XP - x - XC, 'Y': YC - (YP + e - y)}  # noqa: B023, E731
            p.do('over the ball', 'probe', go(0))
            p.do('down', 'probe', p.level(TIP - 14))
            for e in (-1, 1):
                p.do('touches the ring', 'probe', go(e * (d / 2 - BALL)))
            p.do('to the middle', 'probe', go(0))
            p.up('probe')
    p.do('away from the wall', 'probe', {'Y': 120.0})
    p.do('turns the plate', 'probe', {'C': 0.0})
    p.below([(u - BESIDE, v, 0.0), (u, v, STEP), (u + BESIDE, v, 0.0)] * 2)
    p.do('over its stand', 'probe', p.at(XM, YM))
    p.do('down', 'probe', p.level(ZM))
    p.leave('base', 'probe', 'lies on its stand')
    p.up('probe')
    return p


def bar():
    """A ground bar, held like a part, once along the arm and once along the cell. What the ball finds at its lower side is the arm and not the bar.
    There and back, so that a part that moves in the jaws shows."""
    p = Program('ground bar', *BAR, 25.0, (), 1.26)
    y = max(2172 + p.long / 2, YC - LONG)
    p.do('home', 'load', {'X': TRAY_IN - XC, 'Y': 160.0, 'Z': 0.0, 'C': 0.0, 'Pad': 0.0, 'Turn': 0.0})
    p.put('lies in the first tray', 'part', lies(p, TRAY_IN, y, FLOOR), 'base', 1.26)
    p.take(TRAY_IN, y, FLOOR, 'load', 'takes it from the first tray')
    end = p.long / 2 - 5
    for angle, far in ((0.0, YP - FRONT - p.long / 2), (PAST, end)):
        p.enter('probe', angle)
        go = [(u, 0.0, 0.0) for u in np.linspace(-end, far, 11).round(1).tolist()]
        p.below(go + go[-2::-1])
        if not angle:
            p.flip(False, 65.0)  # along the cell the parts reach farther to the side of the trays
    p.enter('load', 0.0)
    p.do('over the second tray', 'load', p.at(TRAY_OUT, y))
    p.do('down', 'load', p.level(FLOOR))
    p.leave('base', 'load', 'lies in the second tray')
    p.up('load')
    return p


def surroundings():
    """The bodies of the factory round the bay."""
    sys.path.insert(0, str(HOME.parent / 'Motors/src'))
    import around

    around.NEAR = np.array([[4560, 2090, 1360], [6000, 3000, 1880]], float)
    around.main()


def main():
    all_ = [
        part('largest part', LONG, WIDE, THICK, 25.0, [(-140, 60, 12), (140, -60, 12), (0, -60, 24)], 4.0),
        part('longest part', LONG2, WIDE2, THICK2, 16.0, [(-200, 50, 12), (200, -50, 12)], 4.0),
        part('long strip', 447, 72, 4, 2.0, [(-200, 20, 8), (200, 20, 8)], 0.35, thin=True, beside=True),
        part('thin plate', 280, 120, 3, 1.5, [(-120, 40, 8), (100, -40, 8)], 0.27, thin=True),
        part('bearing block', 86, 44, 44, 20.0, [(0, 0, 22)], 0.45),
        part('smallest part', 16, 12, 8, 4.4, (), 0.004, small=True),
        masters(),
        bar(),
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
    print('files of the gauge program that were old:', ', '.join(old) or 'none')
    return cell.check() or bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
