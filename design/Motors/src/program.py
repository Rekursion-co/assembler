"""Writes the moves that make one motor: data/moves.csv, data/pieces.csv and data/busy.csv.

python design/Motors/src/program.py. The checks play these moves and look for collisions, empty grips and moves
beyond the end of an axis. The order is the order of one motor. In the shop the stations work side by side.
"""

import math
import sys

from cell import ARM, AT, BLOCK, BLOCK_HALF, BLOCK_HIGH, CARRIERS, HEAD_Y, NEST, WIND, PIVOT, RACK_Y, STRIP, Y
from kit import table, write

AISLE = 700.0  # the hand travels on this line
HAND = 95.0  # from the lower side of the arm to the finger tips
HIGH = 1211.0  # lower side of the arm at the top
PLUG = 171.0  # from the lower side of the arm to the end of the plug, when the fingers hold its handle
SWAP = 5090.0  # here the arm turns over from west to east, between oven and grinder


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
        v = open_ - 24.0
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
        s, h = 'cut', NEST + 5
        self.do('stacker aside', {'Stacker turn': 0}, station=s)
        self.do('head over the strip', {'Cut Y': Y - HEAD_Y}, station=s)
        for x, y in ((30, 60), (30, 120), (-30, 120), (-30, 60), (0, 90)):
            self.do('cuts', {'Cut X': x, 'Cut Y': y}, station='contour')
        self.do('head away', {'Cut X': 0, 'Cut Y': 0}, station=s)
        for name, turn in (('stator', -33.18), ('rotor', 0)):
            self.do('stacker over the strip', {'Stacker turn': 33.18}, station=s)
            self.do('magnet down', {'Stacker lift': 21.9}, station=s)
            self.do('magnet up', {'Stacker lift': 0}, station=s)
            self.do(f'over the {name}s', {'Stacker turn': turn}, station=s)
            self.do(f'sheet down on the {name}s', {'Stacker lift': 56.9}, station=s)
            self.do('magnet up', {'Stacker lift': 0}, station=s)
            self.do('strip moves on', {'Cut feed': 260}, station=s)
        self.do('stator stack is complete', act='make', piece='stator', by=f'{AT["stator"]:g} {Y:g} {h:g}', station=s)
        self.do('rotor stack is complete', act='make', piece='rotor', by=f'{AT["rotor"]:g} 455 {h:g}', station=s)
        self.do('stacker back over the strip', {'Stacker turn': 33.18}, station=s)
        self.do('doors open', {'Door': 160}, station=s)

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
        s = 'grind'
        self.do('table turns', {'Grind C': 0}, station=s)
        if piece == 'stator':
            self.do('wheel in', {'Grind Z': 175}, station=s)
            self.do('wheel to the bore', {'Grind X': offset}, station=s)
        else:
            self.do('wheel beside the rotor', {'Grind X': offset}, station=s)
            self.do('wheel down', {'Grind Z': 175}, station=s)
        self.do('along the bore', {'Grind Z': 177 - high}, station=s)
        self.do('back', {'Grind Z': 175}, station=s)
        self.do('wheel away', {'Grind X': 0 if piece == 'stator' else offset + 3}, station=s)
        self.do('wheel out', {'Grind Z': 0}, station=s)
        self.do('wheel home', {'Grind X': 0}, station=s)

    def wind(self):
        """One turn round one tooth, with the coils already as thick as they get."""
        s, half = 'wind', 180 / self.slots
        # the blade over the needle must pass below the coils too
        low, high = 1182 - (WIND - self.head - 2 - self.blade), 1182 - (WIND + self.stator + self.head + 2)
        self.do('stator with full coils', act='gone', piece='stator', station=s)
        self.do('stator with full coils', act='make', piece='wound', by=f'{AT["wind"]:g} {Y:g} {WIND:g}', station=s)
        self.do('stands on the table', act='put', piece='wound', by='Wind table', station=s)
        self.do('needle over the bore', {'Wind Z': high}, station=s)
        self.do('slot to the needle', {'Wind C': -half}, station=s)
        self.do('needle over the slot', {'Wind X': self.reach}, station=s)
        self.do('down through the slot', {'Wind Z': low}, station=s)
        self.do('round the tooth below', {'Wind C': half}, station=s)
        self.do('up through the next slot', {'Wind Z': high}, station=s)
        self.do('round the tooth above', {'Wind C': -half}, station=s)
        self.do('needle back over the bore', {'Wind X': 0}, station=s)
        self.do('needle up', {'Wind Z': 0, 'Wind C': 0}, station=s)

    def join(self):
        s = 'join'
        # tools: pin at -24, driver at +21, glue at -64 beside the middle, axis Join X moves them to the east
        for name, x in (('glue', 64 - 20), ('pin', 24)):
            z = 1205 - NEST - 9 - self.stator - self.head - 3
            self.do(f'{name} over the middle', {'Join X': min(x, 64) if name == 'pin' else 64}, station=s)
            self.do(f'{name} down', {'Join Z': min(z, 190)}, station=s)
            self.do(f'{name} up', {'Join Z': 0}, station=s)
        self.do('driver over a screw', {'Join X': self.half * 0.73 * 1.414 - 21 if not self.round else 14}, station=s)
        for turn in (45, 135, 225, 315):
            self.do('next screw', {'Join C': turn}, station=s)
            self.do('driver down', {'Join Z': 1205 - NEST - 9 - self.stator - 12}, station=s)
            self.do('screws', {'Join driver': 1440 * (1 + turn // 90)}, station=s)
            self.do('driver up', {'Join Z': 0}, station=s)
        self.do('head home', {'Join X': 0, 'Join C': 0}, station=s)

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
        cut_n = NEST + 5
        self.slots, self.head = slots, head
        self.tools(bore, bottom, wheel, needle)
        self.do('hand waits', self.tip(SWAP, AISLE, HIGH), station='port')
        self.cut()
        # rotor first, it is needed last but bonds while the stator is coated
        rotor_low = self.low(cut_n, self.rotor)
        self.visit('cut', AT['stator'], Y, self.low(cut_n, self.stator), self.half, 'stator', 'take')
        self.visit('press', AT['press'], Y, self.low(NEST, self.stator), self.half, 'stator', 'put')
        self.bond('stator', self.stator)
        self.visit('press', AT['press'], Y, self.low(NEST, self.stator), self.half, 'stator', 'take')
        self.coat()
        self.visit('grind', AT['grind'], Y, self.low(NEST, self.stator), self.half, 'stator', 'put', by='Grind table')
        self.grind('stator', self.stator, bore - wheel)
        self.visit('grind', AT['grind'], Y, self.low(NEST, self.stator), self.half, 'stator', 'take')
        self.visit('wind', AT['wind'], Y, self.low(WIND, self.stator), self.half, 'stator', 'put', by='Wind table')
        self.wind()
        self.visit(
            'cut', AT['rotor'], 455.0, rotor_low, self.rotor_r, 'rotor', 'take', across=True, beside=self.rotor_r + 13
        )
        self.do('doors shut', {'Door': 0}, station='cut')
        self.visit('press', AT['press'], Y, self.low(NEST, self.rotor), self.rotor_r, 'rotor', 'put')
        self.bond('rotor', self.rotor)
        self.visit('press', AT['press'], Y, self.low(NEST, self.rotor), self.rotor_r, 'rotor', 'take')
        self.visit('join', AT['join'], Y, self.low(NEST, self.rotor), self.rotor_r, 'rotor', 'put', by='Join table')
        self.visit('join', AT['join'], Y, self.low(NEST, self.rotor), self.rotor_r, 'rotor', 'take')
        self.visit('grind', AT['grind'], Y, self.low(NEST, self.rotor), self.rotor_r, 'rotor', 'put', by='Grind table')
        self.grind('rotor', self.rotor, self.rotor_r + wheel)
        self.visit('grind', AT['grind'], Y, self.low(NEST, self.rotor), self.rotor_r, 'rotor', 'take')
        self.do('rotor waits in the port', act='gone', piece='rotor', by='')
        self.do('caps come from the port', act='make', piece='cap', by='4522 690 966', station='port')
        self.visit('port', 4522, 690, self.low(966, 9), self.half, 'cap', 'take', up=40)
        self.visit('join', AT['join'], Y, self.low(NEST, 9), self.half, 'cap', 'put', by='Join table')
        self.visit('wind', AT['wind'], Y, self.low(WIND, self.stator), self.half, 'wound', 'take')
        self.visit('join', AT['join'], Y, self.low(NEST + 9, self.stator), self.half, 'wound', 'put', by='Join table')
        self.join()
        self.do('motor is complete', act='gone', piece='wound', station='join')
        self.do('motor is complete', act='gone', piece='cap', station='join')
        self.do('motor is complete', act='make', piece='motor', by=f'{AT["join"]:g} {Y:g} {NEST:g}', station='join')
        self.visit('join', AT['join'], Y, self.low(NEST, self.height), self.half, 'motor', 'take')
        self.visit('test', AT['test'], Y, self.low(1050, self.height), self.half, 'motor', 'put')
        self.do('contacts', {'Test contacts': min(430 - self.half - 366, 46)}, station='test')
        self.do('runs', {'Test load': 7200}, station='test')
        self.do('contacts back', {'Test contacts': 0}, station='test')
        self.visit('test', AT['test'], Y, self.low(1050, self.height), self.half, 'motor', 'take')
        self.visit('port', 4522, 690, max(self.low(940, self.height), 1061), self.half, 'motor', 'put')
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
        self.visit('join', AT['join'], Y, self.low(NEST, high), self.half, q, 'put', by='Join table')
        self.do('pin over the block', {'Join X': 24}, station='join')
        self.do('pin on the block', {'Join Z': 1205 - NEST - high}, station='join')
        self.do('pin off the block', {'Join Z': 0}, station='join')
        self.do('head back', {'Join X': 0}, station='join')
        self.visit('join', AT['join'], Y, self.low(NEST, high), self.half, q, 'take')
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
        moves += p.run(bore, bottom, min(8.0, bore - 1.2), needles[base], slots, head)
        kind = 'round' if round_ else 'square'
        # what the tools of the other stations may do while the hand passes
        for station, to in dict(
            cut='Cut Y=90;Stacker turn=0',
            press='Press Z=150',
            grind='Grind Z=175;Grind X=30',
            wind=f'Wind Z={1182 - (WIND - head - 2 - p.blade):g};Wind X={p.reach:g};Wind C={180 / slots:g}',
            join='Join Z=170;Join X=64',
            test='Test contacts=30',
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
            dict(motor=name, piece='cap', shape=kind, half=half, high=9, inner=round(bottom + 0.6, 2), kg=0.05),
            dict(
                motor=name,
                piece='motor',
                shape=kind,
                half=half,
                high=high,
                inner=0,
                kg=round(float(sizes[base]['kg']) + 0.006 * (high - long), 3),
            ),
        ]
    p = Program('force block', BLOCK_HALF, False, BLOCK_HIGH, 0, 0, BLOCK_HIGH)
    moves += p.force()
    kg = sum(float(r['kg']) for r in table('data/parts.csv') if r['group'] == 'carrier block')
    pieces.append(dict(motor=p.motor, piece='carrier block', shape='square', half=BLOCK_HALF, high=BLOCK_HIGH, inner=0, kg=round(kg, 3)))  # fmt: skip
    write('data/moves.csv', moves)
    keys = list(pieces[0])
    write('data/pieces.csv', [{k: q.get(k, 0) for k in keys} for q in pieces])
    write('data/busy.csv', busy)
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
