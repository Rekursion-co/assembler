"""Writes the moves of the axis cell: data/moves.csv, data/pieces.csv and data/around.csv.

python design/Axis/src/program.py [--check]. The checks in verify/ play these moves and look for collisions and for moves beyond the end
of an axis. Played: a tray as full as it may be on its way from the lift and back, a rail of 472 mm on its bar, a screw drive with
its motor beside it, a bought linear unit with its motor beside it, a rack with a gear motor, and the ways of our own linear unit.
Each of these takes the length of an axis, so lists.py makes the trays of a whole line with them, for the control program.
"""

import sys

import cell
import numpy as np
from cell import (
    BAR,
    BIT,
    BIT_LOW,
    BIT_OUT,
    BITS,
    C0,
    CY,
    GRIP,
    HOME,
    OPEN,
    OUT,
    PALLET,
    PLACE,
    PROBE,
    SHAFT,
    SHUT,
    SIDE,
    STRIP,
    TIP,
    UP,
    XL,
    XT,
    YN,
    YS,
)
from kit import write

P = PALLET
OFF = {'Gripper': GRIP, 'Upright': UP, 'Side': SIDE, 'Probe': PROBE}
FREE = 2461.0  # the gripper goes no lower: its motor passes over the motors of the neighbour axis
AT_RACK = (
    'over the rack of bits',
    'bit into its latch',
    'over the next bit',
    'bit out of its latch',
)  # these places stand on the table and not on a tray
LEAST, MOST = 134.0, 748.0  # ends of the way of the carriage


def box(x0, x1, y0, y1, z0, z1):
    return f'box {min(x0, x1):g} {min(y0, y1):g} {min(z0, z1):g} {max(x0, x1):g} {max(y0, y1):g} {max(z0, z1):g}'


def rod(way, a, b, r, start, end):
    p = {'x': (start, a, b, end, a, b), 'y': (a, start, b, a, end, b), 'z': (a, b, start, a, b, end)}[way]
    return 'rod ' + ' '.join(f'{v:g}' for v in p) + f' {r:g}'


def plate(x0, x1, y0, y1, z0, z1, holes=()):
    """A plate across y with square holes (x, z, half width), cut into boxes."""
    xs = sorted({x0, x1, *(x + s * h for x, _, h in holes for s in (-1, 1))})
    zs = sorted({z0, z1, *(z + s * h for _, z, h in holes for s in (-1, 1))})
    return [
        box(a, b, y0, y1, u, v)
        for a, b in zip(xs, xs[1:])
        for u, v in zip(zs, zs[1:])
        if not any(abs((a + b) / 2 - x) < h and abs((u + v) / 2 - z) < h for x, z, h in holes)
    ]


class Program:
    """All pieces are laid down while the table stands at the lift, x is counted from the middle of the tray."""

    def __init__(self, name):
        self.name, self.rows, self.sizes = name, [], []
        self.z = dict.fromkeys(OFF, 0.0)

    def do(self, what, station, to=None, piece='', act='', by=''):
        text = ';'.join(f'{k}={round(v, 3) + 0.0:g}' for k, v in (to or {}).items())
        self.rows.append(dict(motor=self.name, step=len(self.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip

    def lay(self, piece, bodies, kg, on='X'):
        self.sizes.append(dict(motor=self.name, piece=piece, shape='bodies', bodies='|'.join(bodies), kg=round(kg, 3)))
        self.do('lies ready', 'load', piece=piece, act='make', by='0 0 0')
        self.do('lies ready', 'load', piece=piece, act='put', by=on)

    def tray(self, far=0.0):
        s = [
            box(XL - 150, XL + 150, YS + far, YN + far, STRIP, P),
            rod('x', BAR + far, STRIP + 20, 3, XL - 38, XL + 38),
        ]
        return s + [box(XL + d * 32, XL + d * 38, 756 + far, YN + far, P, 2450) for d in (-1, 1)]

    # --- the tools

    def look(self, station, holes):
        """The camera looks at these holes (x, y, z, mm wide) before the driver goes there. Only lists.py makes moves of it."""

    def bit_back(self, tool, station):
        """Puts the second bit back and takes the first one again. Without it the next change finds no empty hole. Only lists.py makes moves of it."""

    def up(self, tool, station):
        if self.z[tool]:
            self.do('up', station, {tool: 0.0})
        self.z[tool] = 0.0

    def go(self, what, station, tool, x, y, **more):
        """Tool over the point x of the tray, y. All tools are up."""
        self.do(what, station, {'X': XT - XL - x, 'Y': y - OFF[tool] - CY} | more)

    def down(self, what, station, tool, z):
        """The lowest point of the tool to the height z. Of the lying driver it is the line of its bit."""
        self.z[tool] = z - TIP - (15 if tool == 'Side' else 0)
        self.do(what, station, {tool: self.z[tool]})

    def jaws(self, what, station, half):
        self.do(what, station, {'Grip': OPEN - half, 'Grip B': OPEN - half})

    def take(self, piece, x, y, half, station, z=FREE, wide=4.0):
        self.go(f'over the {piece}', station, 'Gripper', x, y, **{'Grip': max(OPEN - half - wide, 0), 'Grip B': max(OPEN - half - wide, 0)})  # fmt: skip
        self.down('down', station, 'Gripper', z)
        self.jaws('jaws close', station, half)
        self.do(f'takes the {piece}', station, piece=piece, act='put', by='Gripper')
        self.half = half

    def leave(self, piece, station, wide=4.0):
        self.do(f'leaves the {piece}', station, piece=piece, act='put', by='X')
        self.jaws('jaws open', station, min(self.half + wide, OPEN))
        self.up('Gripper', station)

    def along(self, what, station, tool, y):
        self.do(what, station, {'Y': y - OFF[tool] - CY})

    def pick(self, n, station, upright=True, magazine=(0.0, 0.0)):
        """A screw out of the plate in the tray. Upright ones stand 9 mm apart, lying ones in a comb whose face looks outwards."""
        x, y = magazine
        if upright:
            self.go('over the next screw', station, 'Upright', x + 9 * (n % 5), y + 9 * (n // 5))
            self.down('bit into the screw', station, 'Upright', 2457)
            self.up('Upright', station)
        else:
            self.go('before the next screw', station, 'Side', x + 11 * (n % 6), y - BIT - 14)
            self.down('down', station, 'Side', 2473 - 11 * (n // 6))
            self.along('bit into the screw', station, 'Side', y - BIT + 1)
            self.along('back', station, 'Side', y - BIT - 14)
            self.up('Side', station)

    def turn(self, tool, station, turns, start=[0]):  # noqa: B006
        start[0] = 0 if len(self.rows) < 5 else start[0]
        self.do('turns the screw until its torque is right', station, {f'{tool} turn': 360.0 * turns * (1 if start[0] % 2 == 0 else 0)})  # fmt: skip
        start[0] += 1

    def screw_down(self, x, y, z, station, turns=12):
        """The bit carries the screw down. z: where the point of the bit ends."""
        self.go('over the hole', station, 'Upright', x, y)
        self.down('screw to its hole', station, 'Upright', z + 8)
        self.down('follows the screw', station, 'Upright', z)
        self.turn('Upright', station, turns)
        self.up('Upright', station)

    def screw_in(self, x, y, z, station, turns=14):
        """The lying driver: y is where the point of its bit ends."""
        self.go('before the hole', station, 'Side', x, y - BIT - 26)
        self.down('down', station, 'Side', z)
        self.along('screw to its hole', station, 'Side', y - BIT - 10)
        self.along('follows the screw', station, 'Side', y - BIT)
        self.turn('Side', station, turns)
        self.along('back', station, 'Side', y - BIT - 26)
        self.up('Side', station)

    def bit(self, tool, station, leave=0, take=2):
        """Changes the bit at the rack on the left edge of the table. The collar of a bit goes along the tray below the latch, so the magnet of the driver lets it go."""
        x, y = BITS[0] - XL, [BITS[1] + n * BITS[2] for n in (leave, take)]
        self.go(AT_RACK[0], station, tool, x, y[0] - BIT_OUT)
        self.down('bit down beside its latch', station, tool, BIT_LOW)
        self.go(AT_RACK[1], station, tool, x, y[0])
        self.up(tool, station)
        self.go(AT_RACK[2], station, tool, x, y[1])
        self.down('takes the bit', station, tool, BIT_LOW)
        self.go(AT_RACK[3], station, tool, x, y[1] - BIT_OUT)
        self.up(tool, station)


MADE = [Program]  # lists.py puts its own kind of program here


def start(name, contents=True):
    p = MADE[0](name)
    p.do('home', 'load', {'X': 0.0, 'Y': 0.0, 'Pull': 0.0, 'Shutter': 0.0})
    if contents:
        p.lay('tray', p.tray(), 5.0)
    return p


def full_tray():
    """A tray that is as full as it may be: up to 80 mm over its lower side, over all of its length but the end with the bar."""
    p = start('full tray', False)
    far = OUT
    p.do('shutter opens', 'load', {'Shutter': SHUT})
    p.do('hook goes out', 'load', {'Pull': OUT})
    p.lay('tray', [*p.tray(far), box(XL - 146, XL + 146, YS + far, 742 + far, P, TIP - 0.2)], 11.5, 'base')
    p.do('hook down over the bar', 'load', {'Hook': -13.0})
    p.do('holds the tray', 'load', piece='tray', act='put', by='Hook')
    p.do('pulls it in', 'load', {'Pull': 0.0})
    p.do('tray lies on the table', 'load', piece='tray', act='put', by='X')
    p.do('hook up', 'load', {'Hook': 0.0})
    p.do('shutter closes', 'load', {'Shutter': 0.0})
    for y in (LEAST - CY, MOST - CY):
        p.do('carriage to the end', 'load', {'Y': y})
        p.do('table to its left end', 'load', {'X': -599.0})
        p.do('table to its right end', 'load', {'X': 28.0})
    p.do('table to the lift', 'load', {'X': 0.0})
    p.do('hook down over the bar', 'load', {'Hook': -13.0})
    p.do('shutter opens', 'load', {'Shutter': SHUT})
    p.do('holds the tray', 'load', piece='tray', act='put', by='Hook')
    p.do('pushes it out', 'load', {'Pull': OUT})
    p.do('tray lies on the lift', 'load', piece='tray', act='put', by='base')
    p.do('hook up', 'load', {'Hook': 0.0})
    p.do('hook comes in', 'load', {'Pull': 0.0})
    p.do('shutter closes', 'load', {'Shutter': 0.0})
    return p


def neighbour(p, x, y0=330.0, y1=700.0):
    """Another axis lies beside it, with a motor of 40 mm."""
    p.lay('other axis in the tray', [box(XL + x - 20, XL + x + 20, y0, y1, P, SHAFT + 20)], 2.0)


def rail_unit(name='rail 472 mm', long=472.0, y0=200.0, wide=9.0, high=6.5, step=20.0, first=5.0, block=True):
    """A rail on its bar. Beside each screw the jaws press the rail against a ground edge. Then block and bracket.
    wide, high, step, first: of the rail, and where its holes are. Without block a person has to push the carriage on.
    """
    p, x, h, w = start(name), XL - 70, 'rail', wide / 2
    bar, top = 2460.5, 2460.5 + high
    y1 = y0 + long
    feet = [y0 + 22, y0 + round((long - 28) / 2), y1 - 40] if long > 120 else [y0 + 8, y1 - 28] if long > 56 else [y0 + long / 2 - 10]  # fmt: skip
    p.lay('nest', [box(x - 14, x + 14, a, a + 20, P, bar - 8) for a in feet] + [box(x - 14, x + 14, y0 - 62, y0 - 2, P, bar), box(x - w, x + w, y0 - 60, y0 - 0.6, bar, top)][: 2 * block], 0.3)  # fmt: skip
    p.lay(
        'straight edge',
        [box(x - 26, x - 14.2, y0, y1, P, bar), box(x - 26, x - w, y0, y1, bar + 0.05, bar + 1.55)],
        0.35,
    )
    p.lay('spring clips', [box(x + w, x + 26, a, a + 8, bar + 0.05, bar + 1.6) for a in (y0, y1 - 8)], 0.02)
    p.lay('bar', [box(x - 10, x + 10, y0, y1, bar - 8, bar)], 0.57 * long / 472)
    p.lay('rail', [box(x - w, x + w, y0, y1, bar, top)], 0.18 * long / 472)
    roof, a, b = top + 3.5, y0 - 54, y0 - 24
    if block:
        p.lay('block', [box(x - 10, x - w - 0.3, a, b, bar + 2.2, roof), box(x + w + 0.3, x + 10, a, b, bar + 2.2, roof), box(x - 10, x + 10, a, b, top + 0.3, roof)], 0.02)  # fmt: skip
    xb, yb = XL + 10, 170.0
    if block:
        p.lay('nest of the bracket', [box(xb - 20, xb + 20, yb - 25, yb + 25, P, 2458)], 0.05)
        p.lay('bracket', [box(xb - 22, xb + 22, yb - 32, yb + 32, 2458, 2476)], 0.14)
    m = (90.0, 150.0)
    ys = [y0 + first + step * i for i in range(int((long - 2 * first + 0.01) // step) + 1)]
    rows = -(-(len(ys) + 4 * block) // 5)
    p.lay('screw plate', [box(XL + 80, XL + 136, 140, max(200, 146 + 9 * rows), P, 2456)], 0.15)
    neighbour(p, 95)
    p.look(h, [(-70, y, top, 3.5) for y in ys])
    # from the far end to the near one: the jaws always hold the side that is still free
    order = [y for y in ys if y - 48 >= y0 + 9]
    for n, y in enumerate(reversed(ys)):
        p.pick(n, h, magazine=m)
        p.go('over the hole', h, 'Upright', -70, y, **{'Grip': OPEN - w - 4, 'Grip B': OPEN - w - 4})
        if y in order:
            p.down('jaws beside the rail', h, 'Gripper', bar + 1.8)
            p.jaws('press the rail against its edge', h, w)
        p.down('screw to its hole', h, 'Upright', top + 8)
        p.down('follows the screw', h, 'Upright', top - 3)
        p.turn('Upright', h, 10)
        p.up('Upright', h)
        if y in order:
            p.jaws('jaws open', h, w + 4)
            p.up('Gripper', h)
    # the probe runs along the side of the rail
    p.go('probe beside the rail', h, 'Probe', -70 + w + 3.5, y0 + 6)
    p.down('probe down', h, 'Probe', 2464)
    p.do('touches the rail', h, {'X': XT - XL + 70 - w - 1})
    p.along('along the rail', h, 'Probe', min(y1 - 6, 748 + PROBE - 0.5))
    p.do('back', h, {'X': XT - XL + 70 - w - 3.5})
    p.up('Probe', h)
    if block:
        on = y0 + min(100, round(long / 2))
        p.take('block', -70, y0 - 39, 10, h, bar + 2.5)
        p.along('pushes it onto the rail', h, 'Gripper', on)
        p.leave('block', h)
        p.take('bracket', 10, yb, 22, h, 2464)
        p.up('Gripper', h)
        p.go('over the block', h, 'Gripper', -70, on)
        p.down('down', h, 'Gripper', 2464 + roof - 2458)
        p.leave('bracket', h)
        four = [(-70 + a, on + b) for a, b in ((-7.5, -5), (7.5, -5), (7.5, 5), (-7.5, 5))]
        p.look(h, [(*q, roof + 18, 3.4) for q in four])
        for n, q in enumerate(four):
            p.pick(n + len(ys), h, magazine=m)
            p.screw_down(*q, roof + 11.5, h, 8)
    p.go('home', h, 'Upright', -70, 450)
    return p


def screw_drive(name='screw drive 368 mm', long=368.0, b=20.0, apart=45.0):
    """Drive with a ball screw 8 x 5. Its motor stands beside it. Everything is pushed in one direction, away from the lift side.
    b: half of its block. apart: between screw and motor.
    The lying driver keeps its bit for screws. The lock nut waits in a socket with a hexagon hole, which the bit takes up like a screw and brings back.
    """
    p, h, xs, xm = start(name), 'drive', 35.0, 35.0 - apart
    s, m, z, f = XL + xs, XL + xm, SHAFT, 326.0  # f: face of the block
    end = f - 22 + long  # of the screw
    p.lay('nest', [box(s - b, s + b, f, f + 20, P, z - b), box(m - 20, m + 20, f + 6, f + 120, P, z - 20), box(s - b, s + b, f + 30, end - 26, P, z - b), box(s - 8, s + 8, end - 24, end - 14, P, z - 5),
                   box(s - 6, s + 6, 170, 182, P, z - 11), box(XL + 0, XL + 25, 134, 142, P, z - 20), box(XL + 0, XL + 25, 114, 126, P, z - 10.6), box(XL + 0, XL + 25, 84, 108, P, z - 20)], 0.5)  # fmt: skip
    p.lay('fixed block', plate(s - b, s + b, f, f + 20, z - b, z + b, [(s, z, 11.2)]), 0.07)
    p.lay('screw', [rod('y', s, z, 4.8, f + 14, end), rod('y', s, z, 4, f - 22, f + 14)], 0.3 * long / 368)
    p.lay('nut holder', plate(s - b, s + b, f + 40, f + 56, z - b, z + b, [(s, z, 5.3)]), 0.1)
    p.lay('motor', [box(m - 20, m + 20, f, f + 129, z - 20, z + 20), rod('y', m, z, 2.5, f - 30, f)], 0.7)
    p.lay('bearing pair', plate(s - 7.7, s + 7.7, 169, 183, z - 7.7, z + 7.7, [(s, z, 4.1)]), 0.02)
    x0, x1, mid, half = m - 20, s + b, (xm - 20 + xs + b) / 2, (apart + 20 + b) / 2
    p.lay('motor plate', plate(x0, x1, 134, 142, z - 20, z + 20, [(m, z, 11), (s, z, 9.2)]), 0.05)
    p.lay('pulleys with belt', [box(m - 10.5, m - 2.6, 114, 126, z - 10.5, z + 10.5), box(m + 2.6, s - 4.1, 114, 126, z - 10.5, z + 10.5), box(s + 4.1, s + 10.5, 114, 126, z - 10.5, z + 10.5)], 0.06)  # fmt: skip
    p.lay('cover', [box(x0, x1, 82, 84, z - 20, z + 20), box(x0, x0 + 2, 84, 110, z - 20, z + 20), box(x1 - 2, x1, 84, 110, z - 20, z + 20), box(x0 + 2, x1 - 2, 84, 110, z + 18, z + 20)], 0.02)  # fmt: skip
    comb = (-129.0, 262.0)
    y0 = 282.0  # here the lock nut waits, so far back that the carriage gets before its socket
    p.lay('screw comb', [box(XL - 139, XL - 64, 262, 280, P, 2481)], 0.1)
    p.lay('lock nut', [rod('y', XL - 52, z, 6.5, y0, y0 + 6)], 0.01)
    p.lay('stand of the lock nut', [box(XL - 58, XL - 46, y0 + 6.2, y0 + 24, P, 2481)], 0.02)
    # the socket as bench.py draws it, its length counted from the bit: a hole that leads the bit, the hexagon of the set screw, room for the end of the shaft, the nut
    a = XL - 52
    ring = lambda y1, y2, r: plate(a - 10, a + 10, y0 + y1, y0 + y2, z - 10, z + 10, [(a, z, r)])  # noqa: E731
    p.lay('socket', [*ring(-22, -18.8, 2.1), *ring(-18.8, -15.8, 1.3), rod('y', a, z, 10, y0 - 15.8, y0 - 12.7), *ring(-12.7, 0, 4.25), *ring(0, 6, 7.6)], 0.02)  # fmt: skip
    # bearing pair: onto the shaft, then the closed jaws push it into the block
    p.take('bearing pair', xs, 176, 7.7, h)
    p.up('Gripper', h)
    p.go('before the shaft', h, 'Gripper', xs, f - 34)
    p.down('down', h, 'Gripper', FREE)
    p.along('onto the shaft', h, 'Gripper', f - 8.5)
    p.leave('bearing pair', h)
    p.go('behind the bearings', h, 'Gripper', xs, f - 26, **{'Grip': OPEN - 5.5, 'Grip B': OPEN - 5.5})
    p.down('down', h, 'Gripper', FREE)
    p.do('pushes with the closed jaws', h, piece='bearing pair', act='put', by='Gripper')
    p.along('presses them into the block', h, 'Gripper', f - 10.5)
    p.do('bearings sit in the block', h, piece='bearing pair', act='put', by='X')
    p.along('back', h, 'Gripper', f - 26)
    p.up('Gripper', h)
    # lock nut
    p.bit('Upright', h)
    n = 16.0  # so far the nut sits before the point of the bit
    p.go('before the lock nut', h, 'Side', -52, y0 - BIT - 18 - n)
    p.down('down', h, 'Side', z)
    p.along('bit into the socket', h, 'Side', y0 - BIT - n)
    p.do('nut sticks to the magnet', h, piece='lock nut', act='put', by='Side')
    p.do('socket sticks to the magnet', h, piece='socket', act='put', by='Side')
    p.along('back', h, 'Side', y0 - BIT - 14 - n)
    p.up('Side', h)
    p.go('before the shaft', h, 'Side', xs, f - 50 - BIT + n / 4 - n)
    p.down('down', h, 'Side', z)
    p.along('nut onto the thread', h, 'Side', f - 20 - BIT - n)
    p.turn('Side', h, 14)
    p.along('follows the nut', h, 'Side', f - 10 - BIT - n)
    p.do('nut is tight', h, piece='lock nut', act='gone')
    p.along('back', h, 'Side', f - 50 - BIT + n / 4 - n)
    p.up('Side', h)
    p.go('before the stand of the socket', h, 'Side', -52, y0 - BIT - 14 - n)
    p.down('down', h, 'Side', z)
    p.along('socket back into its stand', h, 'Side', y0 - BIT - n)
    p.do('leaves the socket', h, piece='socket', act='put', by='X')
    p.along('back', h, 'Side', y0 - BIT - 18 - n)
    p.up('Side', h)
    # motor plate, eight screws
    p.take('motor plate', mid, 138, half, h, wide=3)
    p.up('Gripper', h)
    p.go('before the shafts', h, 'Gripper', mid, f - 41)
    p.down('down', h, 'Gripper', FREE)
    p.along('against block and motor', h, 'Gripper', f - 4)
    p.leave('motor plate', h, 3)
    for n, (x, q) in enumerate([(xs + a * 9.7, z + b * 9.7) for a in (-1, 1) for b in (1, -1)] + [(xm + a * 16.3, z + b * 16.3) for a in (-1, 1) for b in (1, -1)]):  # fmt: skip
        p.pick(n, h, False, comb)
        p.screw_in(x, f - 8, q, h)
    # both pulleys with their belt, two clamp screws from above
    belt = (xs + xm) / 2
    p.take('pulleys with belt', belt, 120, (apart + 21) / 2, h)
    p.up('Gripper', h)
    p.go('before the shafts', h, 'Gripper', belt, f - 38 - 8)
    p.down('down', h, 'Gripper', FREE)
    p.along('onto both shafts', h, 'Gripper', f - 8 - 8)
    p.leave('pulleys with belt', h)
    p.look(h, [(x, f - 15, z + 10.5, 3.4) for x in (xm, xs)])
    for x in (xm, xs):
        p.go('over the clamp screw', h, 'Upright', x, f - 15)
        p.down('bit into the clamp screw', h, 'Upright', z + 8.5)
        p.turn('Upright', h, 1)
        p.up('Upright', h)
    # cover with one long screw
    p.take('cover', mid, 98, half, h, wide=3)
    p.up('Gripper', h)
    p.go('before the pulleys', h, 'Gripper', mid, f - 8 - 14 - 42)
    p.down('down', h, 'Gripper', FREE)
    p.along('over the pulleys', h, 'Gripper', f - 8 - 12)
    p.leave('cover', h, 3)
    p.pick(8, h, False, comb)
    p.screw_in(belt, f - 36, z, h, 20)
    # run-in with its own motor: the probe feels the nut before and after a turn back
    p.go('probe before the nut', h, 'Probe', xs, f + 26)
    p.down('probe down', h, 'Probe', z + 6)
    p.along('touches the nut', h, 'Probe', f + 39)
    p.along('back', h, 'Probe', f + 26)
    p.up('Probe', h)
    p.bit_back('Upright', h)
    p.go('home', h, 'Upright', 0, 450)
    return p


def bought_unit(name='linear unit 300 mm', long=300.0):
    """Bought unit, long: of its rail. Its motor plate with the glued sleeve is wider than the jaws and is laid in its place by hand."""
    p, h, xs, xm = start(name), 'unit', 55.0, 1.0
    s, m, z, f = XL + xs, XL + xm, SHAFT, 300.0
    e = f + long + 40
    p.lay('nest', [box(s - 28, s + 28, f + 20, f + 40, P, z - 18), box(s - 28, s + 28, e - 80, e - 60, P, z - 18), box(m - 18, m + 18, f + 6, f + 120, P, z - 20), box(XL + 12, XL + 32, 118, 130, P, z - 10.6)], 0.4)  # fmt: skip
    p.lay('unit', [box(s - 30, s - 9, f, e, z - 18, z + 15), box(s + 9, s + 30, f, e, z - 18, z + 15), box(s - 9, s + 9, f + 40, e, z - 18, z + 15), box(s - 9, s + 9, f, f + 40, z - 18, z - 11)], round(0.4 + long / 200, 2))  # fmt: skip
    on = 80 if long > 170 else 45  # where its carriage stands before the coupling
    p.lay('carriage of the unit', [box(s - 25, s + 25, f + on, f + on + 80, z + 15.5, z + 19)], 0.3)
    p.lay('coupling', [rod('y', s, z, 9.4, f + 6, f + 34)], 0.03)
    p.lay('motor', [box(m - 20, m + 20, f, f + 129, z - 20, z + 20), rod('y', m, z, 2.5, f - 30, f)], 0.7)
    p.lay('motor plate', [box(m - 21, m - 11, f - 8, f, z - 22, z + 22), box(m + 11, s + 29, f - 8, f, z - 22, z + 22), box(m - 11, m + 11, f - 8, f, z + 11, z + 22), box(m - 11, m + 11, f - 8, f, z - 22, z - 11),
                          rod('y', s, z, 4, f - 32, f - 8)], 0.13)  # fmt: skip
    p.lay('pulleys with belt', [box(m - 10.5, m - 2.6, 118, 130, z - 10.5, z + 10.5), box(m + 2.6, s - 4.1, 118, 130, z - 10.5, z + 10.5), box(s + 4.1, s + 10.5, 118, 130, z - 10.5, z + 10.5)], 0.06)  # fmt: skip
    comb = (-125.0, 262.0)
    p.lay('screw comb', [box(XL - 135, XL - 60, 262, 280, P, 2481)], 0.1)
    p.look(h, [(xs, y, z + 9.4, 3.4) for y in (f + 11, f + 29)])
    for y in (f + 11, f + 29):
        p.go('over the clamp screw of the coupling', h, 'Upright', xs, y)
        p.down('bit through the window', h, 'Upright', z + 7.5)
        p.turn('Upright', h, 1)
        p.up('Upright', h)
    for n, (x, q) in enumerate([(xs + a * 15, z + b * 14) for a in (-1, 1) for b in (1, -1)] + [(xm + a * 16.3, z + b * 16.3) for a in (-1, 1) for b in (1, -1)]):  # fmt: skip
        p.pick(n, h, False, comb)
        p.screw_in(x, f - 8, q, h)
    p.take('pulleys with belt', (xs + xm) / 2, 124, 37.5, h)
    p.up('Gripper', h)
    p.go('before the shafts', h, 'Gripper', (xs + xm) / 2, f - 46)
    p.down('down', h, 'Gripper', FREE)
    p.along('onto both shafts', h, 'Gripper', f - 16)
    p.leave('pulleys with belt', h)
    p.look(h, [(x, f - 15, z + 10.5, 3.4) for x in (xm, xs)])
    for x in (xm, xs):
        p.go('over the clamp screw', h, 'Upright', x, f - 15)
        p.down('bit into the clamp screw', h, 'Upright', z + 8.5)
        p.turn('Upright', h, 1)
        p.up('Upright', h)
    # run-in: the unit moves its carriage, the probe feels it
    p.go('probe before the carriage', h, 'Probe', xs, f + on - 14)
    p.down('probe down', h, 'Probe', z + 17)
    p.along('touches the carriage', h, 'Probe', f + on - 1)
    p.along('back', h, 'Probe', f + on - 14)
    p.up('Probe', h)
    p.go('home', h, 'Upright', 0, 450)
    return p


def inline_unit(name, long):
    """A unit whose motor sits on its end. A person has put them together. The cell turns the two screws of the coupling through its window and runs it in."""
    p, h, xs = start(name), 'unit', 55.0
    s, z = XL + xs, SHAFT
    f = min(300.0, 742 - long - 40)  # end of the unit at its motor
    e = f + long + 40
    p.lay('nest', [box(s - 28, s + 28, f + 40, f + 60, P, z - 18), box(s - 28, s + 28, e - 50, e - 30, P, z - 18), box(s - 18, s + 18, f - 130, f - 30, P, z - 20)], 0.4)  # fmt: skip
    p.lay('unit', [box(s - 30, s - 9, f, e, z - 18, z + 15), box(s + 9, s + 30, f, e, z - 18, z + 15), box(s - 9, s + 9, f + 40, e, z - 18, z + 15), box(s - 9, s + 9, f, f + 40, z - 18, z - 11)], round(0.4 + long / 200, 2))  # fmt: skip
    on = 80 if long > 170 else 45
    p.lay('carriage of the unit', [box(s - 25, s + 25, f + on, f + on + 80, z + 15.5, z + 19)], 0.3)
    p.lay('coupling', [rod('y', s, z, 9.4, f + 6, f + 34)], 0.03)
    p.lay('motor', [box(s - 21.2, s + 21.2, f - 20, f, z - 21.2, z + 21.2), box(s - 20, s + 20, f - 149, f - 20, z - 20, z + 20)], 0.75)  # fmt: skip
    p.look(h, [(xs, y, z + 9.4, 3.4) for y in (f + 11, f + 29)])
    for y in (f + 11, f + 29):
        p.go('over the clamp screw of the coupling', h, 'Upright', xs, y)
        p.down('bit through the window', h, 'Upright', z + 7.5)
        p.turn('Upright', h, 1)
        p.up('Upright', h)
    p.go('probe before the carriage', h, 'Probe', xs, f + on - 14)
    p.down('probe down', h, 'Probe', z + 17)
    p.along('touches the carriage', h, 'Probe', f + on - 1)
    p.along('back', h, 'Probe', f + on - 14)
    p.up('Probe', h)
    p.go('home', h, 'Upright', 0, 450)
    return p


def rack_unit(name='rack 459 mm', long=459.0, step=72.5, first=12.0, y0=190.0, xr=-90.0):
    """A rack on its bar, and a gear motor on its plate with the pinion."""
    p, h, x = start(name), 'rack', XL + xr
    low = 2456.0
    p.lay('nest', [box(x - 9, x + 9, a, a + 20, P, low - 8) for a in ((y0 + 20, y0 + round((long - 19) / 2), y0 + long - 49) if long > 130 else (y0 + 4, y0 + long - 24))], 0.2)  # fmt: skip
    p.lay('bar', [box(x - 10, x + 10, y0, y0 + long, low - 8, low)], round(0.5 * long / 459, 3))
    p.lay('rack', [box(x - 5, x + 5, y0, y0 + long, low, low + 12)], round(0.42 * long / 459, 3))
    m = (100.0, 150.0)
    p.lay('screw plate', [box(XL + 90, XL + 146, 140, 200, P, 2456)], 0.15)
    ys = [y0 + first + step * i for i in range(int((long - 2 * first + 0.01) // step) + 1)]
    p.look(h, [(xr, y, low + 12, 3.5) for y in ys])
    order = [y for y in ys if y - 48 >= y0 + 9]
    for n, y in enumerate(reversed(ys)):
        p.pick(n, h, magazine=m)
        p.go('over the hole', h, 'Upright', xr, y, **{'Grip': OPEN - 9, 'Grip B': OPEN - 9})
        if y in order:
            p.down('jaws beside the rack', h, 'Gripper', FREE)
            p.jaws('press the rack against its edge', h, 5)
        p.down('screw to its hole', h, 'Upright', low + 20)
        p.down('follows the screw', h, 'Upright', low + 8)
        p.turn('Upright', h, 10)
        p.up('Upright', h)
        if y in order:
            p.jaws('jaws open', h, 9)
            p.up('Gripper', h)
    # gear motor: its shaft looks to the lift side, the pinion is pushed on
    s, z, f = XL + 20, SHAFT, 300.0
    p.lay(
        'gear motor', [box(s - 21, s + 21, f + 8, f + 220, z - 20.6, z + 20.6), rod('y', s, z, 4, f - 20, f + 8)], 1.2
    )
    p.lay('nest of the motor', [box(s - 21, s + 21, f + 20, f + 200, P, z - 20.7), box(s - 6, s + 6, 150, 162, P, z - 11.1)], 0.2)  # fmt: skip
    p.lay('plate of the motor', plate(s - 30, s + 30, f, f + 8, z - 25, z + 21, [(s, z, 11.2)]), 0.06)
    p.lay('pinion', plate(s - 11, s + 11, 150, 162, z - 11, z + 11, [(s, z, 4.1)]), 0.03)
    comb = 68.0
    p.lay('screw comb', [box(XL + 60, XL + 110, 262, 280, P, 2481)], 0.1)
    for n, (a, b) in enumerate(((-1, 1), (-1, -1), (1, 1), (1, -1))):
        p.go('before the next screw', h, 'Side', comb + 11 * n, 262 - BIT - 14)
        p.down('down', h, 'Side', 2473)
        p.along('bit into the screw', h, 'Side', 262 - BIT + 1)
        p.along('back', h, 'Side', 262 - BIT - 14)
        p.up('Side', h)
        p.screw_in(20 + a * 15.5, f, z + b * 15.5, h)
    p.take('pinion', 20, 156, 11, h)
    p.up('Gripper', h)
    p.go('before the shaft', h, 'Gripper', 20, f - 35)
    p.down('down', h, 'Gripper', FREE)
    p.along('onto the shaft', h, 'Gripper', f - 10)
    p.leave('pinion', h)
    p.look(h, [(20, f - 10, z + 11, 3.4)])
    p.go('over the clamp screw', h, 'Upright', 20, f - 10)
    p.down('bit into the clamp screw', h, 'Upright', z + 9)
    p.turn('Upright', h, 1)
    p.up('Upright', h)
    p.go('home', h, 'Upright', 0, 450)
    return p


def own_unit():
    """Base of our own unit upside down on its two ways, twelve screws from above. The lathe cell grinds the ways after that."""
    p, h, x, y0, low = start('own unit 370 mm'), 'own unit', XL - 60, 200.0, 2456.0
    p.lay('nest', [box(x + d * 27.6 - 5, x + d * 27.6 + 5, y0 + 43, y0 + 327, P, low - 10) for d in (-1, 1)], 0.3)
    p.lay(
        'ways', [box(x + d * 27.6 - 3.7, x + d * 27.6 + 3.7, y0 + 43, y0 + 327, low - 10, low) for d in (-1, 1)], 0.27
    )
    p.lay('base', [box(x - 30, x + 30, y0, y0 + 370, low, low + 8)], 1.37)
    m = (90.0, 150.0)
    p.lay('screw plate', [box(XL + 80, XL + 136, 140, 200, P, 2456)], 0.15)
    neighbour(p, 95)
    all_ = [(d, y0 + 55 + 53.6 * i) for d in (-1, 1) for i in range(6)]
    p.look(h, [(-60 + d * 27.6, y, low + 8, 4.5) for d, y in all_])
    for n, (d, y) in enumerate(all_):
        p.pick(n, h, magazine=m)
        p.go('over the hole', h, 'Upright', -60 + d * 27.6, y)
        p.down('screw to its hole', h, 'Upright', low + 14)
        p.down('follows the screw', h, 'Upright', low + 5)
        p.turn('Upright', h, 16)
        p.up('Upright', h)
    p.go('home', h, 'Upright', 0, 450)
    return p


def surroundings():
    """The bodies of the factory round the place."""
    sys.path.insert(0, str(HOME.parent / 'Motors/src'))
    import around

    around.NEAR = np.array([[340, -130, 1900], [1900, 940, 2900]], float)
    around.main()


def main():
    all_ = [full_tray(), rail_unit(), screw_drive(), bought_unit(), rack_unit(), own_unit()]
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
    print('files of the axis program that were old:', ', '.join(old) or 'none')
    return cell.check() or bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
