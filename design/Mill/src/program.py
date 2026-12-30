"""Writes the moves of the mill cell: data/moves.csv and data/pieces.csv.

python design/Mill/src/program.py [--check]. The checks in verify/ play these moves and look for collisions and for moves
beyond the end of an axis. Played: a pallet from the store to the table, every cutter fetched, measured, brought round
the largest blanks at each height and put back, the pallet back into the store, and a person who changes it at the hatch.
"""

import math
import sys

from cell import CHANGE, DISC, HOME, LEAVE, NOSE, PALLET, PICK, PITCH, POCKETS, RING, SETTER, STORE, SWAP, TAKE, TOP, XP, XS, YS, YT, follow  # fmt: skip
from kit import table, write

ZUP = 537.0  # nose at the top
HOLDER = 30.0  # from the nose to the end of the nut, such as Tormach 32678
SPOIL = 5.0  # board under the blanks, so that no cutter meets the pallet
WORK = (468.0, 236.0, 100.0)  # room for blanks on a pallet, with the board
STRIP, LOW = 32.0, 72.0  # the front strip of a pallet, and how high blanks may be there: the arm of the next one passes
GROOVE = -108.0  # line of the groove for the pin of the arm, from the middle of the pallet
SHELVES = 3
PALLET_X, PALLET_Y, FREE = 500.0, 240.0, 4.2  # the probe begins 3 mm before a face that may lie 1.2 mm beside its place
DECK = TOP + PALLET + SPOIL


def cutters():
    """What stands in the disc: every cutter, the reamer and boring head by turns, and the probe. (id, long, reach, radius, radius of the shank, goes round a blank)"""
    out = []
    for r in table('inputs/cutters.csv'):
        out.append(
            (
                r['id'],
                HOLDER + float(r['out']),
                float(r['reach']),
                float(r['dia']) / 2,
                float(r['shank']) / 2,
                r['kind'] in ('mill', 'feed', 'chamfer', 'probe'),
            )
        )
    return out


class Program:
    def __init__(self, name):
        self.name, self.rows = name, []

    def do(self, what, station, to=None, piece='', act='', by=''):
        text = ';'.join(f'{k}={round(v, 3) + 0.0:g}' for k, v in (to or {}).items())
        self.rows.append(dict(motor=self.name, step=len(self.rows) + 1, station=station, what=what, to=text, act=act, piece=piece, by=by))  # fmt: skip

    # places in the world to values of the axes
    x = staticmethod(lambda at: {'X': at - XS})
    y = staticmethod(lambda at: {'Y': at - YT})
    z = staticmethod(lambda nose: {'Z': nose - NOSE})

    def shelf(self, k, up):
        """Shelf k at the height of the table, or 8 mm higher."""
        return {'Lift': PITCH * k + up}

    def pull(self, there):
        """The arm turns by half a turn. Its pin takes the pallet along, which can only move in y."""
        n = 36
        for i in range(1, n + 1):
            a = 180 * (i / n if there else 1 - i / n)
            self.do('arm pulls the pallet', 'swap', {'Arm': a, 'Pallet': 125 * (1 - math.cos(math.radians(a)))})

    def fetch(self, k):
        """Pallet k from the store to the table."""
        s = 'swap'
        self.do('table to the store', s, self.z(ZUP) | self.y(SWAP))
        self.do('shelf above the pin', s, self.shelf(k, 8))
        self.do('arm to the store', s, {'Arm': 180, 'Pallet': 250})
        self.do('pallet down on the pin', s, self.shelf(k, 0))
        for q in ('pallet', 'work'):
            self.do('hangs on the arm', s, piece=f'{q} {k + 1}', act='put', by='Pallet')
        self.pull(False)
        self.do('clamped', s, {'Clamp': 0.8})

    def store(self, k):
        s = 'swap'
        self.do('table to the store', s, self.z(ZUP) | self.y(SWAP))
        self.do('shelf at the height of the table', s, self.shelf(k, 0))
        self.do('clamp opens', s, {'Clamp': -2.2})
        self.pull(True)
        for q in ('pallet', 'work'):
            self.do('lies on the shelf', s, piece=f'{q} {k + 1}', act='put', by='Lift')
        self.do('shelf lifts it off the pin', s, self.shelf(k, 8))
        self.do('arm back', s, {'Arm': 0, 'Pallet': 0})

    def tool(self, i, name, back=False):
        """Pocket i comes to the spindle at the side of the beam. The spindle goes down over it, and leaves sideways.
        The disc turns with it, so that the holder goes straight out between the arms of its clip."""
        s = 'change'
        out = TAKE + 80
        turn = {'Disc': (PICK - 360.0 * i / POCKETS) % 360}
        leave = [self.x(TAKE + d) | {'Disc': (follow(d) - 360.0 * i / POCKETS) % 360} for d in LEAVE]
        place = f'{TAKE:.3f} {YS:g} {CHANGE:g}'
        if not back:
            self.do('table away, spindle to the disc', s, self.z(ZUP) | self.y(SWAP) | turn | self.x(TAKE))
            self.do('down over the tool', s, self.z(CHANGE))
            self.do('spindle clamps', s, piece=f'tool {name}', act='gone')
            self.do('spindle clamps', s, piece=f'tool in the spindle {name}', act='make', by=place)
            self.do('spindle clamps', s, piece=f'tool in the spindle {name}', act='put', by='Z')
            for to in leave:
                self.do('out of the clip', s, to)
            self.do('away from the disc', s, self.x(out))
            self.do('up', s, self.z(ZUP))
        else:
            self.do('table away, spindle up', s, self.z(ZUP) | self.y(SWAP))
            self.do('beside the disc', s, leave[-1] | self.x(out))
            self.do('down', s, self.z(CHANGE))
            self.do('to the clip', s, leave[-1])
            self.do('into the clip', s, leave[0])
            self.do('into the clip', s, self.x(TAKE) | turn)
            self.do('spindle lets go', s, piece=f'tool in the spindle {name}', act='gone')
            self.do('spindle lets go', s, piece=f'tool {name}', act='make', by=place)
            self.do('spindle lets go', s, piece=f'tool {name}', act='put', by='Disc')
            self.do('up', s, self.z(ZUP))

    def measure(self, long):
        """The disc stays as the tool has left it. So the head stands between two clips, and beside the thick probe if that is the next tool."""
        s = 'measure'
        self.do('over the setter', s, self.x(XP + SETTER))
        self.do('touches it', s, self.z(310 + long))
        self.do('up', s, self.z(ZUP))

    def mill(self, name, long, reach, r, side, high):
        """Round the blanks and across them. The tip goes as deep as the cutter reaches, or down to the board."""
        s = 'mill'
        top = DECK - SPOIL + high
        over = min(top + 2 + long, ZUP)
        low = max(DECK - SPOIL + 1 + long, top - reach + long, 361)
        x, y = WORK[0] / 2, WORK[1] / 2
        if side:
            x, y = x + r + 0.6, y + r + 0.6
        left = -x
        if (
            name == 'P'
        ):  # it begins FREE mm beside a blank, which may stand at the very edge of the pallet. To the right the X axis ends
            left, y = -PALLET_X / 2 - r - FREE, PALLET_Y / 2 + r + FREE
            x += 3.9
        spots = [(left, -y), (x, -y), (x, y), (left, y), (left, -y)]
        self.do('to the corner', s, self.x(XP + spots[0][0]) | self.y(YS - spots[0][1]))
        self.do('down', s, self.z(over))
        if side:
            self.do('down beside the blanks', s, self.z(low))
            for px, py in spots[1:]:
                self.do('round the blanks', s, self.x(XP + px) | self.y(YS - py))
        self.do('up', s, self.z(over))
        for px, py in ((x, y), (0, 0), (x, -y), (left, y)):
            self.do('across the blanks', s, self.x(XP + px) | self.y(YS - py))
        self.do('up', s, self.z(ZUP))


def main():
    tools = cutters()
    sizes = []
    piece = lambda p, **k: sizes.append(dict(motor=p, piece='', shape='', x=0, y=0, high=0, edge=0, groove=0, strip=0, low=0, cone=0, holder=0, long=0, reach=0, r=0, shank=0, kg=0) | k)  # fmt: skip
    rows = []
    for part, chosen in enumerate((tools[:POCKETS], tools[-POCKETS:]), 1):
        name = f'tools {part}'
        p = Program(name)
        for k in range(SHELVES):
            z = TOP - PITCH * k
            for q, up in (('pallet', 0.0), ('work', PALLET)):
                p.do('lies in the store', 'store', piece=f'{q} {k + 1}', act='make', by=f'{XP:g} {STORE:g} {z + up:g}')
                p.do('lies in the store', 'store', piece=f'{q} {k + 1}', act='put', by='Lift')
            piece(
                name,
                piece=f'pallet {k + 1}',
                shape='pallet',
                x=500,
                y=240,
                high=PALLET,
                edge=7.8,
                groove=GROOVE,
                kg=8.0,
            )
            piece(
                name,
                piece=f'work {k + 1}',
                shape='work',
                x=WORK[0],
                y=WORK[1],
                high=WORK[2] if k else 60.0,
                strip=STRIP,
                low=LOW if k else 60.0,
                kg=12,
            )
        for i, (t, long, reach, r, shank, side) in enumerate(chosen):
            w = 2 * math.pi * i / POCKETS
            p.do(
                'stands in the disc',
                'store',
                piece=f'tool {t}',
                act='make',
                by=f'{DISC[0] + RING * math.cos(w):.3f} {DISC[1] + RING * math.sin(w):.3f} {CHANGE:g}',
            )
            p.do('stands in the disc', 'store', piece=f'tool {t}', act='put', by='Disc')
            for title, cone in ((f'tool {t}', 32), (f'tool in the spindle {t}', 0)):
                piece(
                    name,
                    piece=title,
                    shape='tool',
                    cone=cone,
                    holder=HOLDER,
                    long=long,
                    reach=reach,
                    r=r,
                    shank=shank,
                    kg=0.25,
                )
        # a person at the hatch, once for each shelf
        for k in range(SHELVES):
            p.do('shelf to the hatch', 'hatch', p.shelf(k, 8))
            p.do('hatch opens', 'hatch', {'Hatch': 100})
            for q in ('pallet', 'work'):
                p.do('a person takes it', 'hatch', piece=f'{q} {k + 1}', act='put', by='Out')
            p.do('pulled out', 'hatch', {'Out': 260})
            p.do('pushed in', 'hatch', {'Out': 0})
            for q in ('pallet', 'work'):
                p.do('lies on the shelf', 'hatch', piece=f'{q} {k + 1}', act='put', by='Lift')
            p.do('hatch closes', 'hatch', {'Hatch': 0})
        # the first shelf holds low blanks for the short cutters, the second and third the highest ones
        for k in range(SHELVES):
            p.fetch(k)
            for i, (t, long, reach, r, shank, side) in enumerate(chosen):
                high = 60.0 if k == 0 else WORK[2]
                if (k == 2 and i % 4) or DECK - SPOIL + high + 2 + long > ZUP + 0.1:
                    continue  # the third pallet with every fourth cutter. A cutter that is too long for these blanks stays in the disc
                p.tool(i, t)
                p.measure(long)
                p.mill(t, long, reach, r, side, high)
                p.tool(i, t, back=True)
            p.store(k)
        rows += p.rows
    write('data/moves.csv', rows)
    write('data/pieces.csv', sizes)
    print(len(rows), 'moves')


def surroundings():
    """The bodies of the factory round the bay."""
    import around
    import numpy as np

    around.NEAR = np.array([[4500, 2000, -20], [6100, 3100, 1000]], float)
    around.main()


def check():
    """Writes everything again and says which saved file was old. Leaves the newest files."""
    import cell

    names = [HOME / 'data' / n for n in ('parts.csv', 'shapes.csv', 'screws.csv', 'held.csv', 'axes.csv', 'moves.csv', 'pieces.csv', 'around.csv')]  # fmt: skip
    before = {n: n.read_bytes().replace(b'\r', b'') if n.exists() else b'' for n in names}
    cell.build().save()
    surroundings()
    main()
    old = [n.name for n in names if n.read_bytes().replace(b'\r', b'') != before[n]]
    print('files of the mill cell that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(check() if '--check' in sys.argv else main())
