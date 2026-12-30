"""Writes the moves of the long mill: data/moves.csv and data/pieces.csv.

python design/LongMill/src/program.py [--check]. The checks in verify/ play these moves and look for collisions and for moves
beyond the end of an axis. Played: every cutter fetched, measured, brought round the largest blank and put back, every angle
head at the ends of bars, a tall blank in the pit, and a person who loads one half of the bed after the other.
"""

import math
import sys

import machine as m
from machine import DOWN, FRONT, HOME, MILL, PLANE, RACK_Y, RACK_Z, SETTER, TABLE, YS
from kit import table, write

CHANGE, PICK, POCKETS, RING, TAKE, DISC, NOSE = (m.head.CHANGE, m.head.PICK, m.head.POCKETS, m.head.RING, m.head.TAKE, m.head.DISC, m.head.NOSE)  # fmt: skip
ZUP, ZLOW = 537.0, 361.0  # nose at the top and at the bottom
HOLDER = 30.0
WORK = list(m.WORK)
# highest blank above the plane: the carriage is 132 mm above it, and so is the ball of the probe
HIGH = 130.0
# a higher one stands BEHIND further back, or the carriage would touch it while a short cutter is measured
USUAL = 120.0
BEHIND = 60.0
SHORT = 107.0  # the highest blank that D8, E10U and H10U pass. plan.py only lays a blank under a cutter that is played at its height or higher
BAR = 95.0  # highest bar whose ends are drilled, played
NUT = 54.0  # from the axis of an angle head to the front of its collet nut
AXIS = 48.0  # from the nose down to the drills of an angle head
RISE = 30.0  # a second strip below a blank whose ends are drilled: the head must come below its hole
BARS = (1370.0, 3524.0)  # where blanks may stand whose ends are drilled
OUT = 70.0  # way out of the rack: then the drills rise in front of its comb
# the thickest, longest and shortest cutters go round the whole bed
ROUND = (('E10', 'E10X', 'E2X'), ('H10X', 'D8', 'B', 'P'), ())
BESIDE = 1.1  # the programs go round a blank 1 mm beside its face
PROBE = 5.1  # the probe comes down 3 mm before a face, and its ball has a radius of 1.5


def longest():
    """Where the longest blank ends, one that only gets holes from above: the probe touches that end too."""
    import csv

    with open(HOME / 'inputs/process.csv', encoding='utf-8', newline='') as f:
        return m.WORK[2] + float(next(r['value'] for r in csv.DictReader(f) if r['name'] == 'length_holes'))


def cutters():
    out = []
    for r in cutter_table():
        out.append((r['id'], HOLDER + float(r['out']), float(r['reach']), float(r['dia']) / 2, float(r['shank']) / 2, r['kind'] in ('mill', 'feed', 'chamfer', 'probe')))  # fmt: skip
    return out


def cutter_table():
    import csv

    out = []
    for home in (MILL, HOME):  # those of the mill cell, and the longer ones of this mill
        with open(home / 'inputs/cutters.csv', encoding='utf-8-sig', newline='') as f:
            out += csv.DictReader(f)
    return out


class Program:
    def __init__(self, name):
        self.name, self.rows = name, []

    def do(self, what, station, to=None, piece='', act='', by=''):
        text = ';'.join(f'{k}={round(v, 3) + 0.0:g}' for k, v in (to or {}).items())
        self.rows.append(dict(motor=self.name, step=len(self.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip

    x = staticmethod(lambda at: {'X': at})
    y = staticmethod(lambda at: {'Y': at - YS})
    z = staticmethod(lambda nose: {'Z': nose - NOSE})

    def stand(self, piece, x, y, z, on='base'):
        """Puts a body at a place of the drawing."""
        self.do('stands ready', 'store', piece=piece, act='make', by=f'{x:g} {y - FRONT:g} {z + DOWN:g}')
        self.do('stands ready', 'store', piece=piece, act='put', by=on)

    def tool(self, i, name, back=False, aside=False):
        """As in the mill cell, but the bridge stands where it is: the disc travels with it.
        aside: a long cutter would leave its clip through a high blank. Then the bridge goes to the front first."""
        s = 'change'
        out = TAKE + 80
        turn = {'Disc': (PICK - 360.0 * i / POCKETS) % 360}
        leave = [self.x(TAKE + d) | {'Disc': (m.head.follow(d) - 360.0 * i / POCKETS) % 360} for d in m.head.LEAVE]
        if not back:
            self.do('spindle to the disc', s, self.z(ZUP))
            if aside:
                self.do('bridge to the front', s, self.y(SETTER[1]))
            self.do('over the tool', s, turn | self.x(TAKE))
            self.do('down over the tool', s, self.z(CHANGE))
            self.swap(f'tool {name}', f'tool in the spindle {name}', TAKE, CHANGE, 'Z', s)
            for to in leave:
                self.do('out of the clip', s, to)
            self.do('away from the disc', s, self.x(out))
            self.do('up', s, self.z(ZUP))
        else:
            self.do('up', s, self.z(ZUP))
            if aside:
                self.do('bridge to the front', s, self.y(SETTER[1]))
            self.do('beside the disc', s, leave[-1] | self.x(out))
            self.do('down', s, self.z(CHANGE))
            self.do('to the clip', s, leave[-1])
            self.do('into the clip', s, leave[0])
            self.do('into the clip', s, self.x(TAKE) | turn)
            self.swap(f'tool in the spindle {name}', f'tool {name}', TAKE, CHANGE, 'Disc', s)
            self.do('up', s, self.z(ZUP))

    def swap(self, old, new, x, z, on, s):
        """The same tool as another body: with its cone in the clip, without it in the spindle."""
        y = (
            float(next((r['to'].split('Y=')[1].split(';')[0] for r in reversed(self.rows) if 'Y=' in r['to']), 0.0))
            + YS
        )
        self.do('changes hands', s, piece=old, act='gone')
        self.do('changes hands', s, piece=new, act='make', by=f'{x:.3f} {y - FRONT:g} {z + DOWN:g}')
        self.do('changes hands', s, piece=new, act='put', by=on)

    def measure(self, long):
        s = 'measure'
        self.do('bridge to the setter', s, self.x(SETTER[0]) | self.y(SETTER[1]))
        self.do('touches it', s, self.z(310 + long))
        self.do('up', s, self.z(ZUP))

    def mill(self, name, long, reach, r, side, high, all_round):
        """Round the largest blank and across it. The tip goes as deep as the cutter reaches, or down to its lower side.
        all_round: along the whole bed. It looks the same everywhere between its ends, so most cutters only go to the front.
        """
        s = 'mill'
        top = PLANE + high
        over = min(top + 2 + long, ZUP)
        low = max(PLANE + 1 + long, top - reach + long, ZLOW)
        x0, x1, y0, y1 = WORK
        e = PROBE if name == 'P' else r + BESIDE if side else 0.0
        y1 = longest() if name == 'P' or not side else y1  # drills go over the longest blank as well
        # beside a blank of the full width only a cutter that reaches there: it ends at 310
        spots = [(x0 - e, y0 - e), (x1 + e, y0 - e), (x1 + e, y1 + e), (x0 - e, y1 + e), (x0 - e, y0 - e)]
        self.do('to the corner', s, self.x(spots[0][0]) | self.y(spots[0][1]))
        self.do('down', s, self.z(over))
        if side:
            self.do('down beside the blank', s, self.z(low))
            for px, py in spots[1:] if all_round else (spots[1], spots[0]):
                self.do('round the blank', s, self.x(px) | self.y(py))
        self.do('up', s, self.z(over))
        for px, py in ((x1, y1), (0, (y0 + y1) / 2), (x0, y1)) if all_round else ((x1, y0 + 100), (0, y0)):
            self.do('across the blank', s, self.x(px) | self.y(py))
        self.do('up', s, self.z(ZUP))

    def head(self, k, name, back=False):
        s = 'rack'
        x = m.HEADS[k]
        if not back:
            self.do('to the rack', s, self.z(ZUP))
            self.do('over the head', s, self.x(x) | self.y(RACK_Y))
            self.do('down over the head', s, self.z(RACK_Z))
            self.swap(f'head {name}', f'head in the spindle {name}', x, RACK_Z, 'Z', s)
            self.do('out of the fork', s, self.y(RACK_Y + OUT))
            self.do('up', s, self.z(ZUP))
        else:
            self.do('to the rack', s, self.x(x) | self.y(RACK_Y + OUT))
            self.do('down before the fork', s, self.z(RACK_Z))
            self.do('into the fork', s, self.y(RACK_Y))
            self.swap(f'head in the spindle {name}', f'head {name}', x, RACK_Z, 'base', s)
            self.do('up', s, self.z(ZUP))

    def ends(self, name, tip, reach, bars):
        """Both ends of each bar, at its lowest and highest corners."""
        s = 'ends'
        for x, y0, y1, w, high in bars:
            for way, face in ((-1, y0), (1, y1)):
                away = face + way * (tip + 2)
                for a, h in ((-w / 2 + 6, 0.0), (w / 2 - 6, high)):
                    nose = max(ZLOW, PLANE + RISE + h + AXIS)
                    self.do('to the end of a bar', s, self.x(x + a) | self.y(away))
                    self.do('down', s, self.z(nose))
                    # while it cuts, the drill itself is in the metal: played is the head without it
                    self.swap(f'head in the spindle {name}', f'head at work {name}', x + a, nose, 'Z', s)
                    self.do('drills', s, self.y(away - way * (reach + 2)))
                    self.do('out', s, self.y(away))
                    self.swap(f'head at work {name}', f'head in the spindle {name}', x + a, nose, 'Z', s)
                    self.do('up', s, self.z(ZUP))


def sizes_of(name, piece, tools, chosen, heads):
    for t, long, reach, r, shank, side in chosen:
        for title, cone in ((f'tool {t}', 32), (f'tool in the spindle {t}', 0)):
            piece(name, piece=title, shape='tool', cone=cone, holder=HOLDER, long=long, reach=reach, r=r, shank=shank, kg=0.25)  # fmt: skip
    for h in heads:
        for title, cone in ((f'head {h["id"]}', 32), (f'head in the spindle {h["id"]}', 0)):
            piece(
                name, piece=title, shape='corner', cone=cone, long=NUT + float(h['out']), r=float(h['dia']) / 2, kg=0.75
            )
        piece(
            name,
            piece=f'head at work {h["id"]}',
            shape='corner',
            cone=0,
            long=NUT + 0.1,
            r=float(h['dia']) / 2,
            kg=0.75,
        )


def ready(p, chosen, heads):
    for i, t in enumerate(chosen):
        w = 2 * math.pi * i / POCKETS
        p.stand(f'tool {t[0]}', DISC[0] + RING * math.cos(w), DISC[1] + RING * math.sin(w), CHANGE, 'Disc')
    for k, h in enumerate(heads):
        p.stand(f'head {h["id"]}', m.HEADS[k], RACK_Y, RACK_Z)


def main():
    tools, heads = cutters(), [h for h in table('inputs/heads.csv') if h['place'] != '0']
    sizes, rows = [], []
    piece = lambda p, **k: sizes.append(dict(motor=p, piece='', shape='', x=0, y=0, high=0, edge=0, groove=0, strip=0, low=0, cone=0, holder=0, long=0, reach=0, r=0, shank=0, kg=0) | k)  # fmt: skip
    # every cutter round the largest blank, and over a low one for the short cutters
    # there are more than two discs full of them, so those in between have a disc of their own
    for part, chosen in enumerate((tools[:POCKETS], tools[-POCKETS:], tools[POCKETS:-POCKETS]), 1):
        for high in (HIGH, USUAL, SHORT, 60.0):
            WORK[2] = m.WORK[2] + (BEHIND if high > USUAL else 0.0)
            middle = (WORK[2] + WORK[3]) / 2
            name = f'tools {part} at {high:g} mm'
            p = Program(name)
            sizes_of(name, piece, tools, chosen, heads)
            piece(
                name, piece='work', shape='work', x=WORK[1] - WORK[0], y=WORK[3] - WORK[2], high=high, low=high, kg=100
            )
            ready(p, chosen, heads)
            p.do('bridge to the front', 'load', p.z(ZUP) | p.y(SETTER[1]))
            p.stand('work', 0, middle, PLANE)
            for i, (t, long, reach, r, shank, side) in enumerate(chosen):
                if PLANE + high + 2 + long > ZUP + 0.1:
                    continue  # too long for so high a blank: stays in the disc
                aside = CHANGE - long < PLANE + high + 2
                p.tool(i, t, aside=aside)
                p.measure(long)
                p.mill(t, long, reach, r, side, high, t in ROUND[part - 1])
                p.tool(i, t, back=True, aside=aside)
            p.do('bridge to the front', 'load', p.y(SETTER[1]))  # from there it always goes home
            rows += p.rows
    WORK[2] = m.WORK[2]
    # ends of bars
    name = 'angle heads'
    p = Program(name)
    sizes_of(name, piece, tools, tools[:POCKETS], heads)
    ready(p, tools[:POCKETS], heads)
    tip = max(NUT + float(h['out']) for h in heads)
    gap = 2 * tip + 12
    bars, y = [], BARS[0]
    while y + 468 <= BARS[1]:
        for x in (-240.0, 240.0):
            bars.append((x, y, y + 468, 120.0, BAR))
        y += 468 + gap
    for i, (x, y0, y1, w, high) in enumerate(bars, 1):
        piece(name, piece=f'work {i}', shape='work', x=w, y=y1 - y0, high=high, low=high, kg=14)
        p.stand(f'work {i}', x, (y0 + y1) / 2, PLANE + RISE)
    for k, h in enumerate(heads):
        p.head(k, h['id'])
        p.ends(h['id'], NUT + float(h['out']), float(h['reach']), bars if k % 3 == 0 else bars[:1] + bars[-1:])
        p.head(k, h['id'], back=True)
    rows += p.rows
    # a tall blank: the last two table plates and their three tubes are out
    name = 'tall blank'
    p = Program(name)
    chosen = tools[:POCKETS]
    sizes_of(name, piece, tools, chosen, heads)
    ready(p, chosen, heads)
    away = f'box 0 0 {-90:g} 1 1 {-89:g}'
    first = len(m.TUBES) - 3
    ends = 2 * (first + 1)  # the front tube has the first two ends
    for q in (
        'Table plate 4',
        'Table plate 5',
        *(f'Table tube {i + 1}' for i in range(first, first + 3)),
        *(f'Tube end {i + 1}' for i in range(ends, ends + 6)),
        *(f'Bed strip {i}' for i in range(27, 41)),
    ):
        p.do('lifted out by a person', 'pit', piece=q, act='fit', by=away)
    piece(name, piece='work', shape='work', x=640, y=845, high=400, low=400, kg=60)
    p.stand('work', 0, 3170, 0)
    for i in (0, 1, 4, 8, 15):
        t, long, reach, r, shank, side = chosen[i]
        p.tool(i, t, aside=True)
        s = 'pit'
        top = 400.0
        for x, y in ((-320, 2748), (310, 2748), (310, 3592), (-320, 3592)):
            p.do('over the tall blank', s, p.x(x) | p.y(y))
            p.do('down to its edge', s, p.z(max(ZLOW, top + 1 + long) if top + long + 1 <= ZUP else ZUP))
            p.do('up', s, p.z(ZUP))
        p.tool(i, t, back=True, aside=True)
    rows += p.rows
    # a bar of 3 m: its tail stands in the hatch, and it is turned end for end for its other half
    name = 'long bar'
    p = Program(name)
    sizes_of(name, piece, tools, chosen, heads)
    ready(p, chosen, heads)
    for i, x in enumerate((-250.0, 0.0, 250.0), 1):
        piece(name, piece=f'work {i}', shape='work', x=120, y=3000, high=120, low=120, kg=30)
        p.stand(f'work {i}', x, WORK[2] + 1500, PLANE)
    for i in (0, 4, 8, 14):
        t, long, reach, r, shank, side = chosen[i]
        aside = CHANGE - long < PLANE + 122
        p.tool(i, t, aside=aside)
        for x in (-250.0, 250.0):
            for y in (WORK[2] + 10, WORK[2] + 1600, WORK[3]):
                p.do('over the bar', 'long bar', p.x(x) | p.y(y))
                p.do('down to it', 'long bar', p.z(min(ZUP, PLANE + 121 + long)))
                p.do('up', 'long bar', p.z(ZUP))
        p.tool(i, t, back=True, aside=aside)
    rows += p.rows
    # a person loads one half after the other
    name = 'loading'
    p = Program(name)
    sizes_of(name, piece, tools, chosen, heads)
    ready(p, chosen, heads)
    for i in range(8):  # pallets lie along the bed, on the strips, two beside each other
        piece(name, piece=f'pallet {i + 1}', shape='work', x=240, y=500, high=25, low=25, kg=8.0)
        piece(name, piece=f'work {i + 1}', shape='work', x=236, y=468, high=105, low=105, kg=12)
        x, y = -220 + 264 * (i % 2), WORK[2] + 260 + 520 * (i // 2)
        for q, z in (('pallet', TABLE + 20), ('work', TABLE + 50)):
            p.stand(f'{q} {i + 1}', x, y, z)
    p.do('bridge to the back', 'load', p.z(ZUP) | p.x(0) | p.y(YS + m.AHEAD))
    p.do('door 1 opens', 'load', {'Door 1': m.OPEN})
    p.do('door 1 closes', 'load', {'Door 1': 0})
    p.do('bridge to the front', 'load', p.y(YS + m.BACK + 2))
    p.do('door 2 opens', 'load', {'Door 2': -m.OPEN})
    p.do('door 2 closes', 'load', {'Door 2': 0})
    rows += p.rows
    write('data/moves.csv', rows)
    write('data/pieces.csv', sizes)
    print(len(rows), 'moves')


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    names = [HOME / 'data' / n for n in ('parts.csv', 'shapes.csv', 'screws.csv', 'held.csv', 'axes.csv', 'moves.csv', 'pieces.csv')]  # fmt: skip
    before = {n: n.read_bytes().replace(b'\r', b'') if n.exists() else b'' for n in names}
    m.build().save()
    main()
    old = [n.name for n in names if n.read_bytes().replace(b'\r', b'') != before[n]]
    print('files of the long mill that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
