"""Which places of the line work. The study has 56 machines, planning/first_line.csv says which of them the first line builds. Read by firstline.py and its parts.

A place with 32 stations counts in two halves: N02 stands for the 24 stations that work and N02-D for the eight that wait.
"""

import csv
import functools
import json
import pathlib
import re

H = pathlib.Path(__file__).resolve().parents[1]
CELLS = ('Motors', 'Mill', 'Lathe', 'Gauge')  # stand on the frame in the places of machines that wait
STATIONS, GROUP = 32, 8  # N02, and how many of its stations wait


@functools.lru_cache(maxsize=None)
def table(p):
    return list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))


def rd(p):
    """Rows that the caller may change."""
    return [dict(r) for r in table(p)]


there = lambda p: (H / p).exists()


def f(x):
    return float(x) if x not in ('', None) else 0.0


def say(n):
    """A quantity without a tail of digits."""
    return f'{round(n, 3):g}' if n < 1000 else f'{round(n, 1):.10g}'


def rust(name, file='first_line'):
    """A constant of the price rules. They stand once, in verify/src/models."""
    t = (H.parent / f'verify/src/models/{file}.rs').read_text(encoding='utf-8')
    return float(re.search(rf'const {name}: f64 = ([\d_.]+);', t)[1].replace('_', ''))


class Places:
    """The first line, with the options that somebody adds to it."""

    def __init__(s, extra=()):
        T = table('../planning/first_line.csv')
        s.state = {r['place']: r['state'] for r in T}
        s.name = {r['id']: r['name'] for r in table('../planning/machines.csv')}
        s.options = [p for p, v in s.state.items() if v == 'option']
        no = [e for e in extra if e not in s.options]
        if no:
            raise SystemExit(f"{', '.join(no)}: no option of docs/options.md. There are {', '.join(s.options)}")
        s.extra = sorted(extra)
        s.wait = {p for p, v in s.state.items() if v != 'works'} - set(extra)
        s.work = sorted(p for p, v in s.state.items() if v == 'works' or p in extra)

    def waits(s, who):
        """who: one place, or several with spaces between them that share a part. Shared parts stay while one of them works."""
        return all(p in s.wait for p in who.split())

    def nobody(s, who):
        """Does nobody of these stand in the first line? who: places and cells. A cell that is not in CELLS belongs to a later line."""
        return all(p in s.wait if p in s.state else p not in CELLS for p in who.split())

    def frame_out(s):
        """Kinds of frame parts that stand there only for somebody who waits: inputs/frame_users.csv."""
        return tuple(r['part'] for r in table('inputs/frame_users.csv') if s.nobody(r['stands_for']))

    def rail(s, name):
        """Does the mounting rail of this name work? N02 has four, A to D."""
        return name not in s.wait

    def stations(s):
        return STATIONS - GROUP * ('N02-D' in s.wait)


@functools.lru_cache(maxsize=None)
def cost_lines():
    return table('data/cost_lines.csv')


def split(name):
    """32 stations: 24 for N02 and 8 for N02-D."""
    return [('N02', STATIONS - GROUP), ('N02-D', GROUP)] if name == 'N02' else [(name, 1)]


def rail_of(path):
    """Name of the rail that a list Machines/<name>/<list>_A.csv belongs to."""
    p = pathlib.Path(path)
    m = re.search(r'_([A-D])$', p.stem)
    return f'{p.parent.name}-{m[1]}' if m else p.parent.name


def owner(rail):
    """The place that a rail serves: the rails A to C of N02 belong to its 24 stations."""
    return 'N02' if re.fullmatch('N02-[ABC]', rail) else rail


@functools.lru_cache(maxsize=None)
def source():
    return json.loads((H / 'data/source.json').read_text())
