"""Draws the lathe cell at two moments of its programs, and our own linear unit cut open:
docs/media/lathe-cell.jpg, lathe-ways.jpg and linear-unit.jpg.

python design/Lathe/src/draw.py [lathe] [ways] [unit]"""

import csv
import importlib.util
import math
import sys

import numpy as np
from cell import HOME, YC

HIDE = ('housing', 'hatch', 'hinge', 'cabinet', 'tray', 'glass scale', 'pan')
STEEL, WORK, STONE = (0.55, 0.57, 0.62), (0.95, 0.72, 0.30), (0.80, 0.42, 0.36)
COLOUR = {'large wheel': STONE, 'small wheel': STONE, 'bar': WORK, 'base plate': WORK}


def tool(folder, name):
    spec = importlib.util.spec_from_file_location(f'{folder}_{name}', HOME.parent / folder / f'src/{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rows(name):
    with open(HOME / 'data' / name, encoding='utf8') as f:
        return list(csv.DictReader(f))


def poses(at):
    """Turn and shift of every group for the values of the axes."""
    axes = {a['group']: a for a in rows('axes.csv')}

    def of(g):
        if g not in axes:
            return np.eye(3), np.zeros(3)
        a = axes[g]
        m, t = of(a['on'])
        way, p, v = np.array(a['way'].split(), float), np.array(a['at'].split(), float), at.get(a['axis'], 0.0)
        if a['kind'] == 'slide':
            return m, m @ (way * v) + t
        w = math.radians(v)
        k = np.array([[0, -way[2], way[1]], [way[2], 0, -way[0]], [-way[1], way[0], 0]])
        r = np.eye(3) + math.sin(w) * k + (1 - math.cos(w)) * k @ k
        return m @ r, m @ (p - r @ p) + t

    return {g: of(g) for g in ['base', *axes]}


def carried(held, now):
    """Turn and shift of a piece since it was made. held: who has it, how that one stood then, and where the piece was then."""
    g, (m0, t0), (m, t) = held
    m1, t1 = now[g]
    k = m1 @ m0.T
    return k @ m, k @ (t - t0) + t1


def moment(name, step):
    """Plays a program up to the first step with this text. Gives the axes and where every piece hangs."""
    at, own = {}, {}
    for r in rows('moves.csv'):
        if r['motor'] != name:
            continue
        for q in filter(None, r['to'].split(';')):
            k, v = q.split('=')
            at[k] = float(v)
        if r['act'] == 'put':
            now = poses(at)
            was = carried(own[r['piece']], now) if r['piece'] in own else (np.eye(3), np.zeros(3))
            own[r['piece']] = (r['by'], now[r['by']], was)
        elif r['act'] == 'gone':
            own.pop(r['piece'], None)
        if r['what'] == step:
            return at, own
    raise SystemExit(f'no step {step}')


def scene(out, name, step, texts, seen):
    motor = tool('Motors', 'draw')
    at, own = moment(name, step)
    now = poses(at)
    group = {p['no']: p['group'] for p in rows('parts.csv')}
    plain, turn_ = motor.solid, {}
    # the drawing asks solid() for each shape: move it with its group first
    motor.solid = lambda r: (lambda q: (q[0] @ turn_[id(r)][0].T + turn_[id(r)][1], q[1]))(plain(r)) if id(r) in turn_ else plain(r)  # fmt: skip
    all_ = rows('shapes.csv')
    for r in all_:
        turn_[id(r)] = now[group[r['no']]]
    read = motor.rows
    motor.rows = lambda n, home: all_ if n == 'shapes.csv' else read(n, home)
    more = []
    for q in rows('pieces.csv'):
        if q['motor'] != name or q['piece'] not in own:
            continue
        m, t = carried(own[q['piece']], now)
        for b in q['bodies'].split('|'):
            kind, *v = b.split()
            r = dict(zip(('x0', 'y0', 'z0', 'x1', 'y1', 'z1', 'r'), v + ['0'])) | {'shape': kind}
            turn_[id(r)] = (m, t)
            more.append((r, COLOUR.get(q['piece'], STEEL)))
    motor.draw(HOME.parents[1] / 'docs/media' / out, HIDE, texts, HOME, seen, more, halo=True)


def lathe():
    scene('lathe-cell.jpg', 'longest screw', 'thread', [
        ((4570, YC, 1722), 'headstock'), ((4680, 395, 1720), 'tools'), ((4980, 440, 1790), 'motor of the wheel'), ((5200, YC, 1665), 'screw'), ((4845, 780, 1600), 'rest and gauge'),
        ((5560, YC, 1706), 'tail'), ((4530, YC, 1787), 'motor of the work'),
    ], (22, 30))  # fmt: skip


def ways():
    scene('lathe-ways.jpg', 'ways of the longest unit', 'along the way', [
        ((4810, 560, 1810), 'spindle upright'), ((5150, YC, 1665), 'base with two ways'), ((4845, 780, 1600), 'rest, drawn back'), ((5560, YC, 1706), 'tail'),
    ], (22, 38))  # fmt: skip


def unit():
    tool('Motors', 'draw').draw(HOME.parents[1] / 'docs/media/linear-unit.jpg', ('carriage', 'motor block', 'end block', 'wiper'), [
        ((108, 15, 20), 'wheels on two bearings'), ((83, 0, 31), 'cast nut'), ((250, 0, 28), 'ground screw'), ((300, -28, 18), 'ways, ground in one clamping'), ((36, 0, 31), 'bearings'),
    ], HOME.parent / 'Linear', (28, 38), halo=True)  # fmt: skip


if __name__ == '__main__':
    for f in (lathe, ways, unit):
        if f.__name__ in (sys.argv[1:] or ('lathe', 'ways', 'unit')):
            f()
