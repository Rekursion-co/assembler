"""Writes the moves that make one motor: data/moves.csv, data/pieces.csv, data/busy.csv and data/cooling.csv.

python design/Motors/src/program.py. The checks play these moves and look for collisions, empty grips and moves
beyond the end of an axis. The order is the order of one motor. In the shop the stations work side by side.
"""

import math
import sys

from cell import (
    ARBOR,
    ARM,
    AT,
    BLOCK,
    BLOCK_HALF,
    BLOCK_HIGH,
    CARRIERS,
    COOLER,
    EDGE,
    HEAD_Y,
    HUB,
    HUB_HIGH,
    JOINED,
    LEVER,
    NEST,
    PADS,
    PIVOT,
    RACK_Y,
    RISER,
    SEATS,
    STRIP,
    STUB,
    TESTS,
    WALL,
    CUT_AT,
    WIND,
    Y,
    frame,
    lever_turn,
)
import cooling
from kit import table, write
import ownparts

AISLE = 700.0  # the hand travels on this line
MOST_OPEN = 31.8  # mm from the middle to an open finger: the small actuator has 30 mm of stroke, and shut they stand at 2
HAND = 95.0  # from the lower side of the arm to the finger tips
HIGH = 1211.0  # lower side of the arm at the top
PLUG = 171.0  # from the lower side of the arm to the end of the plug, when the fingers hold its handle
SWAP = 5090.0  # here the arm turns over from west to east, between oven and grinder
WEB = 2.0  # mm of steel between two sheets in the strip
ROLL = 19.0  # mm, diameter of the feed roll in cell.py
FOIL = 0.1  # mm, ring of PTFE between two cups of a rotor, so that they come apart after the press
BESIDE = 0.92  # degrees of the stacker, 2.5 mm: every second cup lies so far beside the one below, and a person sees where to part them
DRIVER = 21.0  # mm from the middle to the driver when the head stands at home. It reaches no screw that lies closer
PORT = 4522.0, 690.0, 966.0  # rest at the port


def ring(x, y, z0, z1, inner, outer=44.0, n=24):
    """A ring as the checks can read it when a tool is changed: round bars side by side."""
    r, at = (outer - inner) / 2, (outer + inner) / 2
    return [f'rod {x + at * math.cos(a):.3f} {y + at * math.sin(a):.3f} {z0:g} {x + at * math.cos(a):.3f} {y + at * math.sin(a):.3f} {z1:g} {r:.3f}' for a in (2 * math.pi * i / n for i in range(n))]  # fmt: skip


def driven(kind):
    """Where the driver finds the four screws of a motor: (place of Join X, turns of Join C), or None when a person turns them. From the table of the motor itself, design/src/ownparts.py."""
    if kind.removesuffix('P') not in JOINED:
        return None
    P = ownparts.body_places(kind)
    r = math.hypot(*P[0])
    if r < DRIVER:
        return None
    return round(r - DRIVER, 3), sorted(round(-math.degrees(math.atan2(y, x)) % 360, 1) for x, y in P)


def lift(down):
    """The magnet of the stacker so many mm down. A lever joins it to the rod of its small actuator."""
    return {'Stacker lift': down, 'Stacker lever': lever_turn(down), 'Stacker pull': down * LEVER[1] / LEVER[0]}


def feeds(half, rotor):
    """Degrees that the feed roll turns from one sheet of the stator to the next, and between a sheet of the stator and one of the rotor. 2 mm of steel stay between two sheets.
    With one turn for all motors the sheets of the M57 and the M60 would lie over the holes of the sheets before."""
    turn = lambda mm: round(mm / (math.pi * ROLL) * 360, 1)
    return turn(2 * half + WEB), turn(half + rotor + WEB)


def rotor(kind):
    """(cups, height of one, height of all as they go into the press). A motor with magnets outside has one core."""
    if kind not in ownparts.STEP:
        return 1, ownparts.MOTORS[kind]['stack'], ownparts.MOTORS[kind]['stack']
    m = ownparts.MOTORS[kind]
    n = int(2 * m['units'])
    return n, m['cap'], round(n * m['cap'] + (n - 1) * FOIL, 3)


class Program:
    def __init__(self, motor, half, round_, stator, rotor_r, rotor, height):
        self.motor, self.half, self.round, self.stator, self.rotor_r, self.rotor, self.height = (
            motor,
            half,
            round_,
            stator,
            rotor_r,
            rotor,
            height,
        )
        self.rows, self.side, self.x, self.y, self.level, self.across, self.now = (
            [],
            -1,
            SWAP,
            AISLE,
            HIGH,
            False,
            'port',
        )

    def do(self, what, to=None, piece='', act='', by='', station=''):
        text = ';'.join(f'{k}={round(v, 3):g}' for k, v in (to or {}).items())
        self.rows.append(
            dict(
                motor=self.motor,
                step=len(self.rows) + 1,
                station=station or self.now,
                what=what,
                to=text,
                act=act,
                piece=piece,
                by=by,
            )
        )

    # --- the runner
    def tip(self, x, y, low, across=None):
        """Axis values that bring the hand to x, y with the lower side of the arm at `low`."""
        turn = math.degrees(math.asin((PIVOT - y) / ARM))
        reach = ARM * math.cos(math.radians(turn))
        west = self.side < 0
        self.x, self.y, self.level = x, y, low
        self.across = self.across if across is None else across
        return {
            'Runner X': x - self.side * reach - 4720,
            'Runner Z': HIGH - low,
            'Runner arm': -(180 - turn) if west else -turn,
            # the hand keeps its direction in the shop when the arm turns over
            'Runner wrist': (-turn if west else turn - 180) + (90 if self.across else 0),
        }

    def travel(self, x, low, across=None):
        """Along the aisle to a station. East of the coating the arm must point east, west of it west."""
        side = -1 if x < 5150 else 1
        across = self.across if across is None else across
        high = HIGH if side != self.side else max(low, self.level)
        self.do('lift', self.tip(self.x, AISLE, high))
        if side != self.side:
            self.do('to the turning place', self.tip(SWAP, AISLE, HIGH, False))
            self.straight(390.0, HIGH, 'arm over')
            self.side = side
            self.straight(AISLE, HIGH, 'arm back')
        self.do('along the aisle', self.tip(x, AISLE, high, across))
        self.do('to its height', self.tip(x, AISLE, low))

    def straight(self, y, low, what):
        y0 = self.y
        n = max(1, math.ceil(abs(y - y0) / 30))
        for k in range(1, n + 1):
            self.do(what, self.tip(self.x, y0 + (y - y0) * k / n, low))

    def fingers(self, open_, what, **more):
        v = min(open_, MOST_OPEN) - 24.0
        self.do(what, {'Runner finger 1': v, 'Runner finger 2': v}, **more)

    def visit(self, station, x, y, low, half, piece, act, up=16.0, by='', across=False, beside=0.0):
        """Goes in, takes or puts, comes out. low: lower side of the arm when the piece stands.
        beside: goes in so far beside the piece, so that no finger runs into it."""
        self.now = station
        above = min(low + up, HIGH)
        self.travel(x + beside, above, across)
        if act == 'take':
            self.fingers(min(half + 6, 36), 'open')
        self.straight(y, above, 'in')
        if beside:
            self.do('over the piece', self.tip(x, y, above))
        self.do('down', self.tip(x, y, low))
        if act == 'take':
            self.fingers(half, 'grip', act='take', piece=piece, by='hand')
        else:
            self.do('let go', act='put', piece=piece, by=by or 'base')
            self.fingers(min(half + 6, 36), 'open')
        self.do('up', self.tip(x, y, above if act == 'take' else min(max(above, low + 16), HIGH)))
        self.straight(AISLE, self.level, 'out')

    # --- the stations
    def low(self, nest, high):
        return max(nest + HAND + 2, nest + high + 39)

    def cut(self):
        """One sheet of the stator, then one of the rotor: they cannot come from the same place of the strip, because both keep some steel for the grinder."""
        s, h = 'cut', NEST + 5
        self.do('stacker aside', {'Stacker turn': 0}, station=s)
        for name, turn in (('stators', -33.18), ('rotors', 0), ('rotors of the next cup', BESIDE))[: 3 if self.cups > 1 else 2]:  # fmt: skip
            self.do('head over the strip', {'Cut Y': Y - HEAD_Y}, station=s)
            for x, y in ((30, 60), (30, 120), (-30, 120), (-30, 60), (0, 90)):
                self.do('cuts', {'Cut X': x, 'Cut Y': y}, station='contour')
            self.do('head away', {'Cut X': 0, 'Cut Y': 0}, station=s)
            self.do('stacker over the strip', {'Stacker turn': 33.18}, station=s)
            self.do('magnet down', lift(21.9), station=s)
            self.do('magnet up', lift(0), station=s)
            self.do(f'over the {name}', {'Stacker turn': turn}, station=s)
            self.do(f'sheet down on the {name}', lift(56.9), station=s)
            self.do('magnet up', lift(0), station=s)
            self.do('strip moves on', {'Cut feed': feeds(self.half, self.rotor_r)[1]}, station=s)
        self.do('stator stack is complete', act='make', piece='stator', by=f'{AT["stator"]:g} {Y:g} {h:g}', station=s)
        self.do('rotor stack is complete', act='make', piece=self.core, by=f'{AT["rotor"]:g} 455 {h:g}', station=s)
        self.do('stacker back over the strip', {'Stacker turn': 33.18}, station=s)
        self.do('doors open', {'Door': 160}, station=s)
        if self.cups > 1:
            self.do('foils go between the cups', station=s)

    def bond(self, piece, high):
        self.do('hot plate down', {'Press Z': 164 - high}, station='press')
        self.do('hot plate up', {'Press Z': 0}, station='press')

    def coat(self):
        sx, sy, sn = STRIP
        k, car = CARRIERS[0], 'carrier 1'
        self.visit('strip', sx, sy, self.low(sn, self.stator), self.half, 'stator', 'put', by='base')
        self.visit('strip', k, RACK_Y, 917 + PLUG, 14, car, 'take', up=123, across=True)
        self.now = 'strip'
        # plug into the bore, the stack comes with it
        self.travel(sx, HIGH)
        self.straight(sy, HIGH, 'in')
        self.do('plug in', self.tip(sx, sy, sn + PLUG), act='take', piece='stator', by='hand')
        self.do('up', self.tip(sx, sy, HIGH))
        self.now = 'coat'
        for x in (AT['coat'], AT['oven']):
            self.straight(520.0, HIGH, 'back')
            self.do('across', self.tip(x, 520.0, HIGH))
            self.straight(Y, HIGH, 'in')
            self.do('down', self.tip(x, Y, 950 + PLUG))
            if x == AT['coat']:
                self.do('up', self.tip(x, Y, HIGH))
        self.do('let go', act='put', piece='stator', by='base')
        self.do('let go', act='put', piece=car, by='base')
        self.fingers(20, 'open')
        self.do('up', self.tip(x, Y, HIGH))
        self.do('cures')
        self.do('down', self.tip(x, Y, 950 + PLUG))
        self.fingers(14, 'grip', act='take', piece=car, by='hand')
        self.do('stack hangs on its plug', act='take', piece='stator', by='hand')
        self.do('up', self.tip(x, Y, HIGH))
        self.now = 'strip'
        self.straight(sy, HIGH, 'out')
        self.do('across', self.tip(sx, sy, HIGH))
        self.do('down', self.tip(sx, sy, sn + PLUG))
        self.do('magnets hold the stack', act='put', piece='stator', by='base')
        self.do('plug out', self.tip(sx, sy, HIGH))
        self.straight(AISLE, HIGH, 'out')
        self.visit('strip', k, RACK_Y, 917 + PLUG, 14, car, 'put', up=123, across=True)
        self.visit('strip', sx, sy, self.low(sn, self.stator), self.half, 'stator', 'take')

    def grind(self, piece, high, offset):
        """The stator stands on a ring, and the wheel runs out below it. A rotor stands on its arbor 3 mm over that ring."""
        s = 'grind'
        low, foot = (175.0, STUB) if piece == 'stator' else (177.0 - ARBOR + 2.0, ARBOR)
        self.do('table turns', {'Grind C': 0}, station=s)
        if piece == 'stator':
            self.do('wheel in', {'Grind Z': low}, station=s)
            self.do('wheel to the bore', {'Grind X': offset}, station=s)
        else:
            self.do('wheel beside the rotor', {'Grind X': offset}, station=s)
            self.do('wheel down', {'Grind Z': low}, station=s)
        self.do('along the bore', {'Grind Z': 177 - foot - high}, station=s)
        self.do('back', {'Grind Z': low}, station=s)
        self.do('wheel away', {'Grind X': 0 if piece == 'stator' else offset + 3}, station=s)
        self.do('wheel out', {'Grind Z': 0}, station=s)
        self.do('wheel home', {'Grind X': 0}, station=s)

    def wind(self):
        """One turn round one tooth, with the coils already as thick as they get."""
        s, half = 'wind', 180 / self.slots
        # the blade over the needle must pass below the coils too
        low, high = 1182 - (WIND - self.head - 2 - self.blade), 1182 - (WIND + self.stator + self.head + 2)
        self.do('stator with full coils', act='make', piece='wound', by=f'{AT["wind"]:g} {Y:g} {WIND:g}', station=s)
        self.do('stands on the table', act='put', piece='wound', by='Wind table', station=s)
        self.do('needle over the bore', {'Wind Z': high}, station=s)
        self.do('slot to the needle', {'Wind C': -half}, station=s)
        self.do('needle over the slot', {'Wind X': self.reach}, station=s)
        self.do('down through the slot', {'Wind Z': low}, station=s)
        self.do('round the tooth below', {'Wind C': half}, station=s)
        self.do('up through the next slot', {'Wind Z': high}, station=s)
        self.do('round the tooth above', {'Wind C': -half}, station=s)
        self.do('cutter lets the end go', station=s)  # after the first tooth, jobs.py
        self.do('needle back over the bore', {'Wind X': 0}, station=s)
        # the wire goes from the last coil over the edge of the stator up to the needle, through the open jaw of the cutter
        self.do('needle over the cutter', {'Wind Z': 42, 'Wind C': 0}, station=s)
        self.do('wire into the cutter', {'Wind X': 40}, station=s)
        self.do('down to the blade', {'Wind Z': 1182 - CUT_AT - 5.5}, station=s)
        self.do('needle up', {'Wind Z': 0}, station=s)
        self.do('needle home', {'Wind X': 0}, station=s)

    def join(self):
        s, floor = 'join', NEST + RISER + 9
        # tools: pin at -24, driver at +21, glue at -64 beside the middle, axis Join X moves them to the east
        for name, x in (('glue', 64 - 20), ('pin', 24)):
            z = 1205 - floor - self.stator - self.head - 3
            self.do(f'{name} over the middle', {'Join X': min(x, 64) if name == 'pin' else 64}, station=s)
            self.do(f'{name} down', {'Join Z': min(z, 190)}, station=s)
            self.do(f'{name} up', {'Join Z': 0}, station=s)
        beside, turns = driven(self.kind)
        self.do('driver over a screw', {'Join X': beside}, station=s)
        for i, turn in enumerate(turns):
            self.do('next screw', {'Join C': turn}, station=s)
            self.do('driver down', {'Join Z': 1205 - floor - self.stator - 12}, station=s)
            self.do('screws', {'Join driver': 1440 * (1 + i)}, station=s)
            self.do('driver up', {'Join Z': 0}, station=s)
        self.do('head home', {'Join X': 0, 'Join C': 0}, station=s)

    def rings(self, bore):
        """The rings of this motor on the tables of grinder and joiner. A person changes them together with wheel and needle."""
        fit = lambda part, shapes: self.do('ring of this motor', act='fit', piece=part, by='|'.join(shapes))
        k = self.kind.removesuffix('P')
        if k != 'M42':  # that one is drawn
            m = ownparts.MOTORS[k]
            fit('Grind stub M42', ring(AT['grind'], Y, NEST, NEST + STUB, m['half'] - m['yoke'] + 0.6))
            fit('Wind riser', ring(AT['wind'], Y, NEST, WIND, m['half'] - m['yoke'] + 0.6))
        if k != 'M42' and k in JOINED:
            f, x, top = frame(k), AT['join'], NEST + RISER
            r, deep = f['pilot'][0] / 2 + 0.05, f['pilot'][1] + 0.7
            fit('Join riser M42', ring(x, Y, NEST, top - deep, r - 3) + ring(x, Y, top - deep, top, r))
            for name, s in (('Riser stop M42', -1), ('Riser stop M42 2', 1)):
                a, b = x + s * 10, Y + s * (f['half'] + 2.1)
                fit(name, [f'rod {a:g} {b:g} {top - 6:g} {a:g} {b:g} {top + 6:g} 2'])
        if k != 'M42' and k in JOINED:
            self.plate(k)

    def plate(self, k):
        """The plate below this motor on the test nest: a floor round its shaft and an edge round its sides."""
        f, seat, x = frame(k), SEATS[k], AT['test']
        a, top, out = f['half'] + 0.1, TESTS + max(SEATS[k], 2.0) + WALL, EDGE
        hole = f['pilot'][0] / 2 + 0.15 if f['pilot'] else 12.0 if seat > 0 else 4.5
        side = lambda x0, x1, y0, y1, z0, z1: f'box {x + x0:g} {Y + y0:g} {z0:g} {x + x1:g} {Y + y1:g} {z1:g} 0'
        rim = lambda a, b, z0, z1: [side(-b, -a, -b, b, z0, z1), side(a, b, -b, b, z0, z1), side(-a, a, -b, -a, z0, z1), side(-a, a, a, b, z0, z1)]  # fmt: skip
        shapes = rim(a, out, TESTS, top)
        if hole < a:
            shapes += rim(hole, a, TESTS if seat > 0 else TESTS - 5, TESTS + seat)
        self.do('plate of this motor', act='fit', piece='Test plate M42', by='|'.join(shapes))
        r, top = ownparts.MOTORS[k]['shaft'] / 2, HUB + HUB_HIGH
        if r != 2.5:  # those of 5 mm take the one that is drawn
            self.do('hub of this motor', act='fit', piece='Test hub M42', by='|'.join(ring(x, Y, HUB, top, r, 15.0)))

    def tools(self, bore, bottom, wheel, needle):
        """Wheel, quill and needle of this motor. A person changes them together with the wire.
        needle: its row in inputs/needles.csv. It has to pass between two full coils, and its bore has to pass the wire.
        """
        g, w = AT['grind'], AT['wind']
        fit = lambda part, *shapes: self.do('tool of this motor', act='fit', piece=part, by='|'.join(shapes))
        n = {k: float(v) for k, v in needle.items() if k not in ('motor', 'why')}
        r, thick, wide, thin, self.blade = (
            n['outside'] / 2,
            n['bar_thick'],
            n['bar_wide'] / 2,
            n['bar_long'],
            n['blade'],
        )
        small = bore < 9
        tip = bore - 1.2 if small else 8.0  # its end beside the middle
        root = tip - (bottom - bore) - 1.0 if small else -3.0
        self.reach = bottom - 0.6 - tip
        shapes = [f'rod {w + root:g} {Y:g} 1182 {w + tip:g} {Y:g} 1182 {r:g}']
        if self.blade:
            shapes.append(f'box {w + root:g} {Y - r:g} 1182 {w + tip - 1:g} {Y + r:g} {1182 + self.blade:g} 0')
        fit('Needle', *shapes)
        bar = [f'box {w + root - thick:g} {Y - wide:g} 1180 {w + root:g} {Y + wide:g} {1180 + thin:g} 0']
        if thin < 72:
            bar.append(f'box {w - 8:g} {Y - 3:g} {1180 + thin:g} {w - 1:g} {Y + 3:g} 1252 0')
        fit('Needle bar', *bar)
        if small:
            thin = 1190 + self.stator + 15
            fit('Grinding wheel', f'rod {g:g} {Y:g} 1177 {g:g} {Y:g} 1190 {wheel:g}')
            fit(
                'Quill',
                f'rod {g:g} {Y:g} 1190 {g:g} {Y:g} {thin:g} {wheel - 0.6:g}',
                f'rod {g:g} {Y:g} {thin:g} {g:g} {Y:g} 1312 4',
            )

    def run(self, bore, bottom, wheel, needle, slots, head):
        cut_n, seat, top = NEST + 5, NEST + STUB, NEST + RISER
        self.slots, self.head = slots, head
        x, y, z = PORT
        self.tools(bore, bottom, wheel, needle)
        self.rings(bore)
        self.do('hand waits', self.tip(SWAP, AISLE, HIGH), station='port')
        self.cut()
        # rotor first, it is needed last but bonds while the stator is coated
        q, core_low = self.core, self.low(cut_n, self.core_high)
        self.visit('cut', AT['stator'], Y, self.low(cut_n, self.stator), self.half, 'stator', 'take')
        self.visit('press', AT['press'], Y, self.low(NEST, self.stator), self.half, 'stator', 'put')
        self.bond('stator', self.stator)
        self.visit('press', AT['press'], Y, self.low(NEST, self.stator), self.half, 'stator', 'take')
        self.coat()
        a, b, c = COOLER
        self.visit('cool', a, b, self.low(c, self.stator), self.half, 'stator', 'put', by='base')
        self.do('stator cools', station='cool')  # it comes from the oven with 200 °C, cooling.py
        self.visit('cool', a, b, self.low(c, self.stator), self.half, 'stator', 'take')
        self.visit('grind', AT['grind'], Y, self.low(seat, self.stator), self.half, 'stator', 'put', by='Grind table')
        self.do('stator stands true', station='grind')
        self.grind('stator', self.stator, bore - wheel)
        self.do('stator goes to the winding table', act='gone', piece='stator', station='grind')
        if self.cups > 1:
            self.do('rotor stands on its arbor', act='make', piece='rotor', by=f'{AT["grind"]:g} {Y:g} {NEST + ARBOR:g}', station='grind')  # fmt: skip
        self.wind()
        if self.cups > 1:
            self.grind('rotor', self.stator, self.rotor_r + wheel)
        self.visit('cut', AT['rotor'], 455.0, core_low, self.rotor_r, q, 'take', across=True, beside=self.rotor_r + 13)
        self.do('doors shut', {'Door': 0}, station='cut')
        self.visit('press', AT['press'], Y, self.low(NEST, self.core_high), self.rotor_r, q, 'put')
        self.bond(q, self.core_high)
        self.visit('press', AT['press'], Y, self.low(NEST, self.core_high), self.rotor_r, q, 'take')
        self.visit('port', x, y, self.low(z, self.core_high), self.rotor_r, q, 'put', up=40)
        if driven(self.kind):
            self.do('caps come from the port', act='make', piece='cap', by=f'{x:g} {y:g} {z:g}', station='port')
            self.do('pressed rotor is out of the port', act='gone', piece=q, station='port')
            self.visit('port', x, y, self.low(z, 9), self.half, 'cap', 'take', up=40)
            self.visit('join', AT['join'], Y, self.low(top, 9), self.half, 'cap', 'put', by='Join table')
            self.visit('wind', AT['wind'], Y, self.low(WIND, self.stator), self.half, 'wound', 'take')
            self.visit('join', AT['join'], Y, self.low(top + 9, self.stator), self.half, 'wound', 'put', by='Join table')  # fmt: skip
            self.finish()
        else:  # no driver reaches its screws, or it has none: a person puts it together
            self.do('port is empty for the stator', act='gone', piece=q, station='port')
            self.visit('wind', AT['wind'], Y, self.low(WIND, self.stator), self.half, 'wound', 'take')
            # it stands on its coils until a person takes it
            self.visit('port', x, y, self.low(z + self.head, self.stator), self.half, 'wound', 'put', up=40)
        return self.rows

    def finish(self):
        """Rotor, second cap, glue, screws and the test. A person stands at the joining table twice and carries the motor to the test: no arm lifts it out with its shaft down."""
        out, r = float(ownparts.FRONT[self.kind]['shaft']), ownparts.MOTORS[self.kind]['shaft'] / 2
        s, x, xt = 'join', AT['join'], AT['test']
        if self.cups > 1:
            self.do('rotor leaves the grinding table', act='gone', piece='rotor', station='grind')
        self.do('rotor stands in the stator', act='make', piece='shaft', by=f'{x:g} {Y:g} {NEST + RISER - out:g}', station=s)  # fmt: skip
        self.join()
        for piece in ('wound', 'cap'):
            self.do('motor is complete', act='gone', piece=piece, station=s)
        self.do('motor is complete', act='make', piece='motor', by=f'{x:g} {Y:g} {NEST + RISER:g}', station=s)
        self.do('motor goes to the test nest', act='gone', piece='motor', station='join')
        self.do('its shaft too', act='gone', piece='shaft', station='join')
        self.trial()

    def trial(self):
        """The motor stands on its plate. The load turns it at two speeds, and the cell reads the voltage that it gives. It turns against the clock, seen from above: only so the button feels the drag."""
        k, s, xt = self.kind, 'test', AT['test']
        nest = TESTS + SEATS[k.removesuffix('P')]
        self.do('motor stands on the test nest', act='make', piece='motor', by=f'{xt:g} {Y:g} {nest:g}', station=s)
        self.do('shaft in the coupling', act='make', piece='shaft', by=f'{xt:g} {Y:g} {nest - ownparts.FRONT[k]["shaft"]:g}', station=s)  # fmt: skip
        self.do('contacts', {'Test contacts': PADS - 366}, station=s)
        self.do('turns slowly', {'Test load': 7200}, station=s)
        self.do('turns fast', {'Test load': 21600}, station=s)
        self.do('contacts back', {'Test contacts': 0}, station=s)
        self.do('motor leaves the test nest', act='gone', piece='motor', station=s)
        self.do('its shaft too', act='gone', piece='shaft', station=s)

    def bench(self):
        """Only the test, for a motor that a person has put together on the bench."""
        self.plate(self.kind)
        self.do('motor comes from the bench', station='test')
        self.trial()
        return self.rows

    def force(self):
        """The hand puts the force block under the press and under the pin, and back on its post. Nobody has to be there."""
        x, y, z = BLOCK
        q, high = 'carrier block', self.height
        self.do('hand waits', self.tip(SWAP, AISLE, HIGH), station='block')
        self.do('stands on its post', act='make', piece=q, by=f'{x:g} {y:g} {z:g}', station='block')
        self.visit('block', x, y, self.low(z, high), self.half, q, 'take')
        self.visit('press', AT['press'], Y, self.low(NEST, high), self.half, q, 'put')
        self.do('plate on the block', {'Press Z': 164 - high}, station='press')
        self.do('plate off the block', {'Press Z': 0}, station='press')
        self.visit('press', AT['press'], Y, self.low(NEST, high), self.half, q, 'take')
        self.visit('join', AT['join'], Y, self.low(NEST + RISER, high), self.half, q, 'put', by='Join table')
        self.do('pin over the block', {'Join X': 24}, station='join')
        self.do('pin on the block', {'Join Z': 1205 - NEST - RISER - high}, station='join')
        self.do('pin off the block', {'Join Z': 0}, station='join')
        self.do('head back', {'Join X': 0}, station='join')
        self.visit('join', AT['join'], Y, self.low(NEST + RISER, high), self.half, q, 'take')
        self.visit('block', x, y, self.low(z, high), self.half, q, 'put')
        self.do('rests on its post', act='gone', piece=q, station='block')
        return self.rows


def main():
    sizes = {r['motor']: r for r in table('data/motors.csv')}
    steps = {r['motor']: r for r in table('inputs/step_motors.csv')}
    magnets = {r['motor']: r for r in table('inputs/magnet_motors.csv')}
    needles = {r['motor']: r for r in table('inputs/needles.csv')}
    moves, pieces, busy = [], [], []
    for name in ('M42B', 'M42', 'M42P', 'M57B', 'M57', 'M60B', 'M60', 'M60F', 'M60S', 'M36', 'M20', 'M15', 'M15L'):
        base = name.rstrip('B')
        f = lambda t, k: float(t[base][k])
        long = float(sizes[base]['length_mm'])
        if base in steps:
            half, stator = f(steps, 'half'), f(steps, 'units') * (2 * f(steps, 'cap') + f(steps, 'apart'))
            r, bore = f(steps, 'rotor'), f(steps, 'rotor') + f(steps, 'gap')
            bottom, brake, round_, slots = half - f(steps, 'yoke'), f(steps, 'brake_long'), False, 8
            gap, mouth = f(steps, 'side_gap'), 2 * math.pi * bore / 8 - (
                f(steps, 'per_pole') - 1
            ) * 2 * math.pi * r / f(steps, 'pairs') - f(steps, 'tooth_stator')
            tooth, lip = f(steps, 'pole'), f(steps, 'deep') + f(steps, 'shoe')
        else:
            half, stator, r, bore = f(magnets, 'half'), f(magnets, 'stack'), f(magnets, 'flat'), f(magnets, 'bore')
            bottom, brake, round_, slots = (
                half - f(magnets, 'yoke'),
                f(magnets, 'brake_long'),
                True,
                int(f(magnets, 'slots')),
            )
            gap, mouth, tooth, lip = f(magnets, 'side_gap'), f(magnets, 'mouth'), f(magnets, 'tooth'), f(magnets, 'tip')
        high = long + (brake if name.endswith('B') else 0)
        # a coil is as high over the stack as it is wide in the slot, at the bottom where the slot is widest
        head = round(max(1.0, (2 * math.pi * (bottom - 0.5) / slots - tooth - gap) / 2), 2)
        ring = dict(slots=slots, lane=round(min(gap, mouth) / 2, 3), deep=round(bottom, 2), lip=round(bore + lip, 2))
        p = Program(name, half, round_, stator, r, stator, high)
        p.kind, (p.cups, _, p.core_high) = base, rotor(base)
        p.core = 'cups' if p.cups > 1 else 'rotor'
        moves += p.run(bore, bottom, min(8.0, bore - 1.2), needles[base], slots, head)
        kind = 'round' if round_ else 'square'
        # what the tools of the other stations may do while the hand passes
        for station, to in dict(
            cut='Cut Y=90;Stacker turn=0',
            press='Press Z=150',
            grind='Grind Z=158;Grind X=30',
            wind=f'Wind Z={1182 - (WIND - head - 2 - p.blade):g};Wind X={p.reach:g};Wind C={180 / slots:g}',
            join=f'Join Z={170 - RISER:g};Join X=64',
            test=f'Test contacts={PADS - 366:g}',
        ).items():
            busy.append(dict(motor=name, station=station, to=to))
        pieces += [
            dict(
                motor=name,
                piece='stator',
                shape=kind,
                half=half,
                high=stator,
                inner=bore,
                kg=round(float(sizes[base]['kg']) * 0.6, 3),
                head=0,
                **ring,
            ),
            dict(
                motor=name,
                piece='wound',
                shape=kind,
                half=half,
                high=stator,
                inner=bore,
                kg=round(float(sizes[base]['kg']) * 0.7, 3),
                head=head,
                **ring,
            ),
            dict(
                motor=name,
                piece='rotor',
                shape='round',
                half=r,
                high=stator,
                inner=0,
                kg=round(float(sizes[base]['kg']) * 0.3, 3),
            ),
            *(
                [
                    dict(
                        motor=name,
                        piece='cups',
                        shape='round',
                        half=r,
                        high=p.core_high,
                        inner=0,
                        kg=round(float(sizes[base]['kg']) * 0.3, 3),
                    )
                ]
                if p.cups > 1
                else []
            ),
            *(
                [
                    dict(
                        motor=name,
                        piece='shaft',
                        shape='round',
                        half=ownparts.MOTORS[base]['shaft'] / 2,
                        high=ownparts.FRONT[base]['shaft'],
                        inner=0,
                        kg=0.02,
                    )
                ]
                if driven(base)
                else []
            ),
            dict(motor=name, piece='cap', shape=kind, half=half, high=9, inner=round(bottom + 0.6, 2), kg=0.05),
            dict(
                motor=name,
                piece='motor',
                shape=kind,
                half=half,
                high=long,
                inner=0,
                kg=round(float(sizes[base]['kg']) + 0.006 * (high - long), 3),
            ),
        ]
        if base in SEATS and not driven(base):
            t = Program(f'test {name}', half, round_, stator, r, stator, high)
            t.kind = base
            moves += t.bench()
            pieces += [dict(motor=t.motor, piece='motor', shape=kind, half=half, high=long, inner=0, kg=round(float(sizes[base]['kg']), 3)), dict(motor=t.motor, piece='shaft', shape='round', half=ownparts.MOTORS[base]['shaft'] / 2, high=ownparts.FRONT[base]['shaft'], inner=0, kg=0.02)]  # fmt: skip
    p = Program('force block', BLOCK_HALF, False, BLOCK_HIGH, 0, 0, BLOCK_HIGH)
    moves += p.force()
    kg = sum(float(r['kg']) for r in table('data/parts.csv') if r['group'] == 'carrier block')
    pieces.append(dict(motor=p.motor, piece='carrier block', shape='square', half=BLOCK_HALF, high=BLOCK_HIGH, inner=0, kg=round(kg, 3)))  # fmt: skip
    write('data/moves.csv', moves)
    keys = list(pieces[0])
    write('data/pieces.csv', [{k: q.get(k, 0) for k in keys} for q in pieces])
    write('data/busy.csv', busy)
    write('data/cooling.csv', cooling.rows())
    print(len(moves), 'moves')


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    import around, cell, kit

    folder = kit.HOME / 'data'
    names = [n for n in sorted(folder.glob('*.csv')) if n.name not in ('made.csv', 'motors.csv')]
    before = {n.name: n.read_bytes() for n in names}
    cell.build().save()
    around.main()
    main()
    old = [n.name for n in names if n.read_bytes().replace(b'\r', b'') != before[n.name].replace(b'\r', b'')]
    print('files of the motor cell that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
