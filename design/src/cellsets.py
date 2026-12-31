"""Which cells hang together electrically. A set has one cabinet, one safety controller, one feed and one folder for the tables that its cells share.

The four cells of the line are the first set. The machines of the second line have sets of their own, because the controller and the cabinet of the first one are full,
and because nobody should have to open its checked program for a machine that comes later.
A cell keeps its number for good: it stands in the names of its contactors, breakers and residual current device, and says which line of the RS485 port it has.
Each cell has a network port of the computer for itself: its program runs alone, and a cell without power stops no other one. The four ports of PC4 are taken, so the second line has a computer of its own.
"""

import csv
import dataclasses
import functools
import pathlib

FLOOR = pathlib.Path(__file__).resolve().parents[1] / 'inputs/floor.csv'


@functools.cache
def zero(name):
    """Where the zero point of a machine stands on the floor."""
    with open(FLOOR, encoding='utf-8-sig', newline='') as f:
        r = next(r for r in csv.DictReader(f) if r['name'] == name)
    return float(r['x']), float(r['y'])


@dataclasses.dataclass(frozen=True)
class Set:
    cabinet: str  # its name, also as a place in the tables
    folder: str
    cells: tuple
    numbers: tuple
    letters: str  # begin the names of the logic of each cell
    modules: tuple  # of the safety controller, from left to right
    fans: int  # in its door, as in Motors/inputs/cabinet_air.csv
    supply: str = 'supply 24 V 240 W'  # for the safety circuit and the fans
    line: bool = True  # hangs on the feed and on the stop of the line
    computer: str = 'PC4'
    host: str = 'cells cabinet'  # the cabinet in which the computer and its RS485 port stand
    ports: int = 1  # network port of the first cell, the others follow
    floor: str = (
        ''  # a machine with a zero point of its own: its name in inputs/floor.csv. It stands there turned half round, see floor.py
    )

    def here(s, p):
        """A point of the floor plan in the lengths that the drawings of these cells count."""
        if not s.floor:
            return tuple(p)
        x, y = zero(s.floor)
        return x - p[0], y - p[1], p[2]

    def number(s, cell):
        return s.numbers[s.cells.index(cell)]

    def lan(s, cell):
        return s.ports + s.cells.index(cell)

    @property
    def together(s):
        """The name of the whole set in the lists of what is shared."""
        return 'all four' if s.line else 'all'

    @property
    def key(s):
        """The name of the set in the column cell of inputs/cell_electric.csv."""
        return '*' if s.line else s.cabinet


CELLS = Set(
    'cells cabinet',
    'Electrical/Cells',
    ('Motors', 'Mill', 'Lathe', 'Gauge'),
    (1, 2, 3, 4),
    'MFLG',
    (('A10', 'MOSAIC M1S'), ('A11', 'MI8O2'), ('A12', 'MI8O2'), ('A13', 'MI8O2'), ('A14', 'MV0'), ('A15', 'MI8')),
    fans=3,
)
SETS = (
    CELLS,
    Set(
        'axis cabinet',
        'Electrical/AxisCabinet',
        ('Lift', 'Axis'),
        (6, 7),
        'TA',
        (('A10', 'MOSAIC M1S'), ('A11', 'MI8O2')),
        fans=1,
        supply='supply 24 V 120 W',
        line=False,
        computer='PC5',
        host='axis cabinet',
    ),
    Set(
        'long mill cabinet',
        'Electrical/LongMillCabinet',
        ('LongMill',),
        (8,),
        'B',
        (('A10', 'MOSAIC M1S'), ('A11', 'MI8')),
        fans=1,
        supply='supply 24 V 120 W',
        line=False,
        computer='PC5',
        host='axis cabinet',
        ports=3,
        floor='Long mill',
    ),
)
ALL = tuple(c for s in SETS for c in s.cells)
DRAWN = ALL  # these have sheets, lists of holes and an order of assembly
