"""Plays the finished pallets and loads of the two mills with every blank at its own height. cellclash.py only plays one block that is as high everywhere.

python design/src/cellpallets.py [Mill] [LongMill] [--every N] [--share 1/3] [--procs 2] [--aside] [--programs DESIGN | --read DESIGN] [--test]
On each pallet stand its bars, clamps and blanks, with the places and heights of the tables. The spindle goes over all of them from blank to blank, and round each blank as low as
each cutter comes there. The bodies are those of the drawing, and the look at them is that of cellclash.py. What packs the pallets has a rule of its own for this (neighbours.py): this
program does not use it, so that a mistake in it shows here.

How low each cutter comes stands in data/room.csv, as rectangles, a little larger than the true way. The milling programs themselves are held back (finding F04). On a computer that has
them, --programs plays their own places, and --read asks whether each place lies within the row of its program. DESIGN is a design folder that holds them. Both use a reader of their
own, not that of design/Control/jobs.py. The last line says where the ways came from.

In the mill cell the probe comes first. It touches each blank from above, at both ends and once across, at the places of data/touch.csv, and goes from touch to touch above the highest
blank of the pallet. Its places are worked out here from the words over that table, and not by design/Control/probing.py. A person may lay a blank SHIFT mm beside its place, and then the
cutters go along with it: --aside plays that, each blank moved towards its neighbours and the neighbours towards it, and a chip between a blank and the bar on which it leans.
The holder is as wide as both tables together, the room that the plan keeps free and the holder as it is sold.
In the long mill the control program leaves out a face where the probe would meet something. So the touches that it picks are played there (design/Control/bedfits.py), each of them has
to be a face that the blank really has, and the clamps that it knows from data/bed_clamps.csv have to stand where this program stands them. Loads of bar ends are not played here.
Without the milling programs a cutter is not played against the clamps of its own blank there, because the rectangles know nothing of the space between two holes. data/near_sides.csv
has the stretches of both rims where a cutter passes, and the clamps are held against these.

Every blank has to lean on the bar in front of it or on the stop, opposite each jaw that presses on it, and the jaw behind it has to reach it.
The cutter may touch the blank that it cuts, and nothing else. A pallet with a place that an axis does not reach is named too. Angle heads are played in design/LongMill/src/angle.py.
--every 10 plays each tenth pallet, --share 1/3 the first of three shares. --test plants faults, among them a high blank and a low one that change places.
"""

import collections
import importlib.util
import math
import pathlib
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import cellclash as cc
import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[1]
STEP, TRAVEL = 5.0, 10.0  # mm between two looks: round a blank, and on the way to the next one
READER = 0.06  # mm that the two readers may differ
LEAN = 0.05  # mm between a blank and the bar in front of it
SHIFT = 0.9  # mm beside its place, along or across the pallet. The probe finds that. More, and it stops
BEFORE, BEHIND = 3.0, 1.5  # mm: the probe begins its slow way so far before a face, and gives up so far behind it
OVER_BOARD, OVER_BARS = (
    0.9,
    8.2,
)  # mm from the board to the lower end of its ball: on its way along the pallet, and across it, where bars stand


def number(text):
    return [float(v) for v in text.split(',')]


def sizes(cell, name):
    return {r['name']: float(r['value']) for r in cc.rows(cell, f'inputs/{name}.csv')}


def constants(cell, name):
    """The places of a cell stand at the head of its script, as plain numbers."""
    out = {}
    text = (HOME / cell / f'src/{name}.py').read_text(encoding='utf-8')
    for k, v in re.findall(r'^([A-Z]+) = (-?[\d.]+|[A-Z]+|\([-\d., ]+\)) *(?:#.*)?$', text, re.M):
        out[k] = out[v] if v in out else number(v.strip('()')) if v[0] == '(' else float(v) if v[0] in '-.0123456789' else None  # fmt: skip
    return out


def spindle(cell):
    """Where the drawing has the middle of its nose, with all axes at 0."""
    r = next(r for r in cc.rows(cell, 'data/shapes.csv') if r['name'] == 'Spindle' and r['what'] == 'add')
    return float(r['x0']), float(r['y0']), min(float(r['z0']), float(r['z1']))


class Mill:
    """x to the right, y away from the hatch, both from the corner of the pallet in front on the left. Heights from the upper side of the pallet."""

    name, on = 'Mill', 'Table'
    held_along, first = 1, 1  # the bars stand in front and behind. The probe rather comes from behind

    def __init__(s):
        k, B = constants('Mill', 'cell'), sizes('Mill', 'pallet')
        s.k, s.B = k, B
        s.left, s.front = k['XP'] - B['long'] / 2, k['YT'] - B['wide'] / 2
        s.up, s.at = k['TOP'] + k['PALLET'], spindle('Mill')
        s.nose = s.at[2]
        s.board = B['board']
        s.work = {r['program']: r for r in cc.rows('Mill', 'data/work.csv')}
        s.top = max(a.high for a in cc.Cell('Mill').axes if a.name == 'Z')
        s.bars = collections.defaultdict(list)
        for r in cc.rows('Mill', 'data/clamps.csv'):
            s.bars[r['pallet']].append(r)
        s.halves = {}  # only the bed of the long mill has blanks that its axis does not cover in one go
        sheet = HOME / 'Mill/data/sheet.csv'
        s.off = {(r['pallet'], r['place']): float(r['takes_off'] or 0) for r in cc.rows('Mill', 'data/sheet.csv')} if sheet.exists() else {}  # fmt: skip

    def faced(s, load, name, program):
        """mm that the first cutter takes off the whole upper side of this blank."""
        return s.off.get((load['no'], name.split()[-1]), 0.0)

    def loads(s):
        return [dict(name=f"pallet {r['pallet']}", no=r['pallet'], programs=r['programs']) for r in cc.rows('Mill', 'data/pallets.csv')]  # fmt: skip

    def axes(s, x, y, nose):
        """Values of the axes that bring the spindle over this place."""
        return dict(X=s.left + x - s.at[0], Y=s.at[1] - (s.front + y), Z=nose - s.nose)

    def box(s, x0, y0, z0, x1, y1, z1):
        """As the drawing has it while the table stands at 0. Heights over the pallet."""
        return s.left + x0, s.front + y0, s.up + z0, s.left + x1, s.front + y1, s.up + z1

    def stand(s, load, rooms):
        """(bodies that stay, blanks): lists of (name, boxes) and of (name, program, box, way of its points, underside over the board)."""
        k, B = s.k, s.B
        around = [('pallet 1', [(*s.box(0, 0, -B['high'], B['long'], B['wide'], -8), 0), (*s.box(14.5, 0, -8, B['long'] - 14.5, B['wide'], 0), 0)])]  # fmt: skip
        d = (B['long'] - B['bar_long']) / 2
        around.append(('stop', [(*s.box(d, 0, 0, B['long'] - d, B['stop_deep'], B['bar_high']), 0)]))
        for i, r in enumerate(s.bars[load['no']], 1):
            at = float(r['bar'])
            around.append((f'bar {i}', [(*s.box(d, at - B['bar_deep'], 0, B['long'] - d, at, B['bar_high']), 0)]))
        blanks = []
        for i, q in enumerate(load['programs'].split('|'), 1):
            program, _, at = q.partition('@')
            x, y, *turn = number(at)
            r = s.work[program]
            a, b, thick = float(r['x']), float(r['y']), rooms[program][0]
            wide, deep = (b, a) if turn else (a, b)
            to = (lambda u, v, x=x, y=y, b=b: (x + b - v, y + u)) if turn else (lambda u, v, x=x, y=y: (x + u, y + v))
            blanks.append((f'blank {i}', program, (x, y, B['board'], x + wide, y + deep, B['board'] + float(r['z']) + thick), to, 0.0))  # fmt: skip
        return around, blanks


def leaning(mill, no, around, blanks):
    """What is wrong with the hold of the blanks on one pallet. A blank leans on the bar in front of it, or on the stop, and every jaw needs that face opposite. Bodies that meet do not show a bar that is missing."""
    out, B = [], mill.B
    fronts = [(name, b) for name, L in around if name == 'stop' or name.startswith('bar ') for b in L]
    jaws = [(int(n), float(x), float(r['bar']) - B['bar_deep']) for r in mill.bars[no] for q in r['clamps'].split() for n, x in [q.split(':')]]  # fmt: skip
    for i, (name, _, box, _, _) in enumerate(blanks, 1):
        x0, y0, z0, x1, y1, _ = box
        face = [
            (b[0] - mill.left, b[3] - mill.left)
            for _, b in fronts
            if abs(b[4] - mill.front - y0) <= LEAN and b[5] - mill.up > z0 + 1
        ]
        mine = [(x, bar) for n, x, bar in jaws if n == i]
        if not mine:
            out.append(f'{name} has no clamp')
        for x, bar in mine:
            a, b = max(x0, x - B['jaw_wide'] / 2), min(
                x1, x + B['jaw_wide'] / 2
            )  # a small blank is narrower than the jaw
            if b <= a or not any(u <= a + LEAN and b - LEAN <= v for u, v in face):
                out.append(f'{name} has nothing in front of it at {x:g}, where a jaw presses')
            if not -LEAN <= bar - y1 <= B['stroke'] + LEAN:
                out.append(f'{name} ends {bar - y1:.1f} mm before the bar with its jaw at {x:g}')
    return out


class LongMill:
    """x across the bed from the left side of the first blank, y along it from where blanks may begin. Heights from the upper side of the strips."""

    name, on = 'LongMill', 'base'
    held_along, first = (
        0,
        -1,
    )  # clamps, and the bars of a turned pallet, stand on the left and on the right. The probe rather comes from the left

    def __init__(s):
        k, S, B = constants('LongMill', 'machine'), sizes('LongMill', 'bed'), sizes('Mill', 'pallet')
        s.k, s.S, s.B = k, S, B
        s.left, s.front = S['left'] + S['start'], k['WORK'][2] - k['FRONT']
        s.board, s.up = S['board'], k['PLANE'] - S['board'] + k['DOWN']
        _, s.ys, s.nose = spindle('LongMill')
        s.work = {r['program']: r for r in cc.rows('LongMill', 'data/work.csv')}
        s.top = max(a.high for a in cc.Cell('LongMill').axes if a.name == 'Z')
        s.held = collections.defaultdict(list)
        for r in cc.rows('LongMill', 'data/bed_clamps.csv'):
            s.held[r['load']].append(r)
        s.mill = Mill()
        s.mill.work = s.work  # its pallets carry blanks of this mill
        s.pallets = {f"pallet {r['pallet']}": r for r in cc.rows('LongMill', 'data/pallets.csv')}
        s.mill.bars = collections.defaultdict(list)
        for r in cc.rows('LongMill', 'data/clamps.csv'):
            s.mill.bars[r['pallet']].append(r)
        s.halves = {}  # {name of a blank that is turned end for end: how far along the bed it gets its holes now}
        s.upto = {(r['program'], r['half']): float(r['to'] or 0) for r in cc.rows('LongMill', 'data/halves.csv')}
        s.plan = None  # the tables of the bed as the control program reads them
        s.second = set()  # programs that this load runs on the second half of a bar
        s.off = {r['program']: float(r['face'] or 0) for r in cc.rows('LongMill', 'data/sides.csv')}
        s.near = {r['program']: r for r in cc.rows('LongMill', 'data/near_sides.csv')}

    def faced(s, load, name, program):
        return s.off.get(program, 0.0)

    def loads(s):
        L = cc.rows('LongMill', 'data/loads_of_the_bed.csv')
        return [dict(name=f"load {r['load']}", no=r['load'], programs=r['programs']) for r in L if r['stands'] == 'bed']

    def axes(s, x, y, nose):
        return dict(X=s.left + x, Y=s.front + y - s.ys, Z=nose - s.nose)

    def picked(s, load):
        """{(program, x, y): the touches that the control program makes for the blank there}. It leaves out a face where the probe would meet something, and only it knows which."""
        if str(HOME / 'Control') not in sys.path:
            sys.path.append(str(HOME / 'Control'))
        import bedfits

        if s.plan is None:
            s.plan = bedfits.plan()
        r = next(r for r in s.plan['loads_of_the_bed'] if r['load'] == load['no'])
        bed = bedfits.Bed('bed', float(r['up'] or 0))
        bed.blanks = bedfits.blanks(s.plan, r, {k: tuple(float(q[n]) for n in 'xyz') for k, q in s.work.items()})
        return {(b['program'], round(b['x'], 1), round(b['y'], 1)): bed.touches(b, bed.near(b, bed.blanks)) for b in bed.blanks}  # fmt: skip

    def box(s, x0, y0, z0, x1, y1, z1):
        return s.left + x0, s.front + y0, s.up + z0, s.left + x1, s.front + y1, s.up + z1

    def beside(s, load, rooms):
        """{blank: (its blocks or fingers, what is wrong with them)}. The rectangles of data/room.csv go over the whole rim of a blank and know nothing of the space between two of its
        holes, so without the milling programs a cutter is not played against the clamps of its own blank. data/near_sides.csv has the stretches of both rims where it passes, to the
        millimetre, and these are looked at here."""
        S, out = s.S, {}
        for n, r in enumerate(s.held[load['no']], 1):
            if r['held'] not in ('finger', 'block') or r['what'].startswith('pallet '):
                continue
            q, near, wrong = s.work[r['what']], s.near[r['what']], []
            q_ = float(q['x']), float(q['y'])
            x, y, long = (float(r[k]) for k in ('x', 'y', 'long'))
            for c in map(float, r['strips'].split()):
                # its two corners beside the plate are cut back. That helps where no cutter comes further out than that
                past = max((-min(w[1], w[2], q_[0] - w[3], q_[1] - w[4]) for L in rooms[r['what']][1].values() for w in L), default=0.0)  # fmt: skip
                body = S['strip_wide'] / 2 + S['finger_free'] - (S['finger_step'] if past <= 1.01 + S['finger_step'] - S['finger_free'] else 0)  # fmt: skip
                looks = (('below', body), ('top', S['finger_wide'] / 2)) if r['held'] == 'finger' else (('below', S['block_wide'] / 2),)  # fmt: skip
                for kind, half in looks:
                    a, b = c - half - y, c + half - y
                    if r['half'] == '2':  # turned end for end, and left is right
                        a, b = long - b, long - a
                    for u, v in (map(float, w.split(':')) for side in ('left', 'right') for w in near[f'{kind}_{side}'].split()):  # fmt: skip
                        if a < v - 0.01 and b > u + 0.01:
                            wrong.append(f'a {r["held"]} at {c:g} stands where a cutter passes from {u:g} to {v:g} of {r["what"]}')  # fmt: skip
            if near['read'] != '1' or max(float(q['x']), float(q['y'])) != long:
                wrong.append(f'nobody knows where a cutter passes at the rims of {r["what"]}')
            out[f'blank {n}'] = [f'{r["held"]} at {x:g} {c:g}' for c in map(float, r['strips'].split())], wrong
        return out

    def stray(s, load, around):
        """Clamps that data/bed_clamps.csv has at another place or height than this model. The control program knows them only from there."""
        have, out = [b for _, L in around for b in L], []
        for r in s.held[load['no']]:
            for q in (r['boxes'] or '').split():
                x0, y0, x1, y1, top = (float(v) for v in q.split(':'))
                w = s.box(x0, y0, 0.0, x1, y1, top + s.board)
                if not any(all(abs(b[k] - w[k]) < 0.1 for k in (0, 1, 3, 4, 5)) for b in have):
                    out.append(f'nothing stands where the table has a clamp of {r["what"]}: {q}')
        return out

    def stand(s, load, rooms):
        S, B, around, blanks = s.S, s.B, [], []
        s.halves, s.second = {}, {r['what'] for r in s.held[load['no']] if r['half'] == '2'}
        for n, r in enumerate(s.held[load['no']], 1):
            x, y, wide, long, up = (float(r[k]) for k in ('x', 'y', 'wide', 'long', 'up'))
            at = [float(v) for v in r['strips'].split()]
            if r['what'].startswith('pallet '):
                q = s.pallets[r['what']]
                # it lies with its long side along the bed, and its corner in front on the left is the one on the right
                lift = B['high'] + up
                turn = lambda b, x=x, y=y, wide=wide, lift=lift: (x + wide - b[4], y + b[0], b[2] + lift, x + wide - b[1], y + b[3], b[5] + lift)  # fmt: skip
                m = s.mill
                flat = lambda b: (b[0] - m.left, b[1] - m.front, b[2] - m.up, b[3] - m.left, b[4] - m.front, b[5] - m.up)  # fmt: skip
                a, b = m.stand(dict(no=q['pallet'], programs=q['programs']), rooms)
                around += [(f'{t} on {r["what"]}', [(*s.box(*turn(flat(w[:6]))), 0) for w in L]) for t, L in a]
                for t, program, w, to, _ in b:
                    own = lambda u, v, to=to, x=x, y=y, wide=wide: (lambda p: (x + wide - p[1], y + p[0]))(to(u, v))
                    blanks.append((f'{t} on {r["what"]}', program, turn(w), own, lift))
            else:
                q = s.work[r['what']]
                thick = rooms[r['what']][0] if r['what'] in rooms else 0.0
                a, b = float(q['x']), float(q['y'])
                turned = a >= b  # plan.py lays the long side along the bed, and a square blank with its x along it
                to = (
                    (lambda u, v, x=x, y=y, b=b: (x + b - v, y + u))
                    if turned
                    else (lambda u, v, x=x, y=y: (x + u, y + v))
                )
                if r['half']:
                    s.halves[f'blank {n}'] = y + max(s.upto.get((r['what'], r['half']), 0.0), long / 2)
                if r['half'] == '2':  # turned end for end
                    to = lambda u, v, to=to, x=x, y=y, wide=wide, long=long: (2 * x + wide - to(u, v)[0], 2 * y + long - to(u, v)[1])  # fmt: skip
                top = up + S['board'] + float(q['z']) + thick
                blanks.append((f'blank {n}', r['what'], (x, y, up + S['board'], x + wide, y + long, top), to, up))
            for c in at:
                if up:
                    around.append((f'second strip at {c:g}', [(*s.box(-S['start'], c - S['strip_wide'] / 2, 0, 2 * S['strip_long'] - S['start'], c + S['strip_wide'] / 2, up), 0)]))  # fmt: skip
                if r['held'] == 'block':
                    w, h = S['block_wide'] / 2, up + S['block_high']
                    own = [(x - S['block_deep'], x), (x + wide + S['play'], x + wide + S['play'] + S['block_deep'])]
                    around.append((f'block at {x:g} {c:g}', [(*s.box(a_, c - w, up, b_, c + w, h), 0) for a_, b_ in own]))  # fmt: skip
                elif r['held'] == 'finger':
                    w = S['strip_wide'] / 2
                    lip, out = S['finger_wide'] / 2, S['finger_out']
                    G = [(x - out, c - w, up, x - 1, c + w, top + S['finger_high']), (x + wide + 1, c - w, up, x + wide + out, c + w, top + S['finger_high']),
                         (x - 1, c - lip, top, x + S['finger_lip'], c + lip, top + S['finger_high']), (x + wide - S['finger_lip'], c - lip, top, x + wide + 1, c + lip, top + S['finger_high'])]  # fmt: skip
                    around.append((f'finger at {x:g} {c:g}', [(*s.box(*g), 0) for g in G]))
        return around, blanks


MILLS = {'Mill': Mill, 'LongMill': LongMill}


def table(cell):
    """{program: (how much thicker its blank is, {cutter: [(low, x0, y0, x1, y1)]})}, mm over the underside of the blank."""
    out = {}
    for r in cc.rows(cell, 'data/room.csv'):
        out[r['program']] = float(r['thicker']), {q.partition(':')[0]: [number(v) for v in q.partition(':')[2].split(';')] for q in r['levels'].split()}  # fmt: skip
    return out


def cutters(cell):
    """The bodies that turn, from the played pieces of the cell. Those that cut with a point have a cone."""
    points = {r['id'] for home in ('Mill', cell) for r in cc.rows(home, 'inputs/cutters.csv') if r['kind'] == 'chamfer'}
    out = {}
    for r in cc.rows(cell, 'data/pieces.csv'):
        if r['piece'].startswith('tool in the spindle ') and r['shape'] == 'tool':
            name = r['piece'].rpartition(' ')[2]
            out[name] = {k: float(r[k]) for k in ('holder', 'long', 'reach', 'r', 'shank')} | dict(cone=name in points)
    return out


class Look:
    """One mill with the bodies of its drawing. Only what stands on the table and what hangs on the spindle can meet here, the rest is in cellclash.py."""

    def __init__(s, cell, folder=None, aside=False):
        """folder: of the milling programs. Then their own places are played, and not the rectangles of data/room.csv. aside: no blank lies quite where it should."""
        s.step, s.travel = STEP, TRAVEL
        s.shift = SHIFT if aside and cell == 'Mill' else 0.0  # nothing finds the blanks on the bed of the long mill
        s.m, s.rooms, s.tools, s.folder = MILLS[cell](), table(cell), cutters(cell), folder
        c = cc.Cell(cell)
        goes = {'Mill': ('X', 'Z', 'Table'), 'LongMill': ('X', 'Z', 'Bridge')}[cell]
        c.parts = [b for b in c.parts if b.group in goes]
        c.T['around'] = []
        s.play = cc.Play(c, 'pallets', False, [], [])
        s.axes = {a.name: a for a in c.axes}
        # as the maker draws the flange, and as wide as the plan takes it: 17.5 mm where the drawing has 15
        s.held = [(float(r['radius_mm']), float(r['from_mm']), float(r['to_mm'] or 0)) for r in [*cc.rows('Mill', '../inputs/tool_holder.csv'), *cc.rows('Mill', 'inputs/holder.csv')]]  # fmt: skip
        read = lambda n: {r['program']: r for r in cc.rows(cell, f'data/{n}.csv')} if (cc.HOME / cell / f'data/{n}.csv').exists() else {}  # fmt: skip  # noqa: E731
        s.touch, s.again = read('touch'), read('touch_halves')  # again: when the other end of a long bar lies in front

    def go(s, at, to, when, step=STEP):
        """A straight way, with a look every few mm. Down and up needs one look at the lower end: all that stands here reaches down to the table."""
        p, order = s.play, [a.name for a in s.play.c.axes]
        n = max(1, math.ceil(max(abs(to[k] - at.get(k, to[k])) for k in 'XY') / step))
        for q in range(1, n + 1):
            now = list(p.c.home)
            for k, v in to.items():
                a = at.get(k, v)
                now[order.index(k)] = a + (v - a) * q / n
            p.look(now, when)
        at.update(to)

    def ways(s, program):
        """{cutter: rectangles or places}, nothing if nobody knows them."""
        if program not in s.rooms:
            return {}
        if not s.folder:
            return s.rooms[program][1]
        path = where(s.folder, program)
        return (
            spots(path.read_text(encoding='utf-8'), float(s.m.work[program]['z']) + s.rooms[program][0]) if path else {}
        )

    def touches(s, program, to, high, every=False):
        """Ways of the probe round one blank: [(lower end over the underside of the blank, first place, last place)]. high: of the blank as it stands there.
        every: both sides between the clamps, although one is enough."""
        q, k = (s.again if program in getattr(s.m, 'second', ()) else s.touch).get(program), s.tools.get('P')
        if not q or not k:
            return []
        x, y = (float(s.m.work[program][n]) for n in 'xy')
        out = []
        if q['top']:
            x_, y_, *step = number(q['top'].replace(':', ','))
            out.append((high - sum(step) - BEHIND, to(x_, y_), to(x_, y_)))
        middle, ball = to(x / 2, y / 2), k['r']
        across = []
        for face in ('x0', 'x1', 'y0', 'y1'):
            if not q[face]:
                continue
            along, below, within = number(q[face].replace(':', ','))
            deep = within if face[1] == '0' else (x if face[0] == 'x' else y) - within
            p = to(deep, along) if face[0] == 'x' else to(along, deep)
            # where it lies the face looks to the left, to the right, to the front or to the back
            i = 0 if (abs(to(1, 0)[0] - to(0, 0)[0]) > 0.5) == (face[0] == 'x') else 1
            away = 1 if p[i] > middle[i] else -1
            low = high - below - ball
            held = i == s.m.held_along  # the clamps stand on these two sides, and one touch there is enough
            if low < (OVER_BARS if held else OVER_BOARD) - 0.01:
                continue
            a, b = list(p), list(p)
            a[i], b[i] = p[i] + away * (ball + BEFORE), p[i] + away * (ball - BEHIND)
            if held:
                across.append((away * s.m.first, (low, a, b)))
            else:
                out.append((low, a, b))
        return out + [
            w for _, w in sorted(across, key=lambda w: -w[0])[: None if every else 1]
        ]  # behind the blank or on its left if it goes there

    def chosen(s, picked, program, to, box):
        """(which of its touches() the control program makes at this blank, what is wrong with them). They have to be faces that the blank really has."""
        got = picked.get((program, round(box[0], 1), round(box[1], 1)))
        if got is None:
            return [], ['the control program does not know that it lies here']
        ball, out, wrong = s.tools['P']['r'], [], []
        own = s.touches(program, to, box[5] - box[2], every=True)
        for name, (u, v, a, b, low) in got.items():
            if name == 'top':
                w = low - BEHIND, (u, v), (u, v)
            else:
                w = low, *((u + a * (ball + d), v + b * (ball + d)) for d in (BEFORE, -BEHIND))
            same = [i for i, q in enumerate(own) if abs(w[0] - q[0]) < 0.1 and math.dist(w[1], q[1]) < 0.1 and math.dist(w[2], q[2]) < 0.1]  # fmt: skip
            out += same[:1]
            if not same:
                wrong.append(f'the control program touches it {name}, where it has no such face')
        return sorted(out), wrong

    def body(s, name, boxes, group):
        s.play.pieces[name] = [cc.Body(name, '', [cc.Shape('box', b[:3], b[3:6]) for b in boxes], []), group, (cc.I3, np.zeros(3))]  # fmt: skip

    def pallet(s, load, change=None):
        """(what meets, what an axis does not reach, positions, cutters without a row)"""
        m, p = s.m, s.play
        p.hits, p.poses, p.pieces = {}, 0, {}
        p.may.clear()
        around, blanks = m.stand(load, s.rooms)
        beyond, skipped, faces = [], set(), {}
        if hasattr(m, 'picked') and s.touch:
            picked = m.picked(load)
            for name, program, b, to, _ in blanks:
                faces[name], wrong = s.chosen(picked, program, to, b)
                beyond += [f'{load["name"]}, {name} {program}: {w}' for w in wrong]
            beyond += [f'{load["name"]}: {w}' for w in m.stray(load, around)]
        own = m.beside(load, s.rooms) if m.name == 'LongMill' and not s.folder else {}
        beyond += [f'{load["name"]}, {name}: {w}' for name, (_, wrong) in own.items() for w in wrong]
        if change:
            change(around, blanks)
        if m.name == 'Mill':
            p.hits |= {w: load['name'] for w in leaning(m, load['no'], around, blanks)}
        else:
            for n in (r['what'] for r in m.held[load['no']] if r['what'] in m.pallets):
                q = m.pallets[n]
                there = m.mill.stand(dict(no=q['pallet'], programs=q['programs']), s.rooms)
                p.hits |= {w: f'{n}, {load["name"]}' for w in leaning(m.mill, q['pallet'], *there)}
        for name, boxes in around:
            if name.startswith(
                'bar '
            ):  # a blank leans on the bar in front of it. A chip between them, and it stands so much nearer to the bar behind
                boxes = [(b[0], b[1] - s.shift, *b[2:]) for b in boxes]
            s.body(name, boxes, m.on)
        # two neighbours may both be moved towards each other
        near = {n: (b[0] - 2 * s.shift, b[1] - 2 * s.shift, b[2], b[3] + 2 * s.shift, b[4] + 2 * s.shift, b[5]) for n, _, b, _, _ in blanks}  # fmt: skip
        for i, (name, _, b, _, _) in enumerate(blanks):
            s.body(name, [m.box(*near[name])], m.on)
            for other, _, d, _, _ in blanks[:i]:
                if all(b[k] < d[k + 3] - cc.TIGHT and d[k] < b[k + 3] - cc.TIGHT for k in range(3)):
                    p.hits[f'{name} stands in {other}'] = load['name']
        p.stand()
        use = collections.defaultdict(list)
        for name, program, b, to, up in blanks:
            ways = s.touches(program, to, b[5] - b[2], every=name in faces)
            if name in faces:
                ways = [ways[i] for i in faces[name] if i < len(ways)]
            if ways:
                use['P'].append((name, program, to, up + m.board, ways))
        for name, program, b, to, up in blanks:
            ways = s.ways(program)
            if not ways:
                skipped.add(program)
            for t, levels in ways.items():
                use[t].append((name, program, to, up + m.board, levels))
        rules = list(p.c.may)
        for t, L in use.items():
            k, at = s.tools[t], {}
            tip = np.array(spindle(m.name))
            rod = lambda a, b, r: cc.Shape('rod', tip + (0, 0, a), tip + (0, 0, b), r)  # noqa: B023, E731
            # what hangs in the spindle may be longer than its table says, and the program goes by the table
            real = k['long'] + k.get('more', 0.0)
            neck = k['reach'] - real
            edge, more = [rod(-real, neck, k['r'])], []
            if t == 'P':  # only its ball and its thin pin may touch a blank
                more = [rod(neck, -k['holder'], k['shank'])]
            if k['cone']:  # a cone of 90 degrees, in steps of 1 mm
                edge = [rod(i - real, neck, i + 1.0) for i in range(math.ceil(k['r']))]
            edge += ([rod(neck, -k['holder'], k['shank'])] if neck < -k['holder'] and not more else [])  # fmt: skip
            for n, shapes in (
                ('cutter', edge),
                ('holder', [*(rod(-(low or k['holder']), -up, r) for r, up, low in s.held), *more]),
            ):
                p.pieces[n] = [cc.Body(n, '', shapes, []), 'Z', (cc.I3, np.zeros(3))]
            p.stand()
            for name, program, to, up, levels in L:
                p.c.may = rules + [('cutter', '=' + n) for n in (name, *own.get(name, [()])[0])]
                p.may.clear()
                when = f'{load["name"]}, {t} over {name} {program}'
                raw = next(b for n, _, b, _, _ in blanks if n == name)
                off = 0.0 if t == 'P' else m.faced(load, name, program)
                # the first cutter faces its blank, and from then on the holder has that much more room over it
                s.body(name, [m.box(*raw[:5], raw[5] - off)], m.on)
                p.stand()
                free = min(m.top, m.up + max(b[5] for n, _, b, _, _ in blanks if n == name) + 10 + k['long'] - m.nose)
                if t == 'P':  # from touch to touch above the highest blank of the pallet, 5 mm in the control program
                    free = min(m.top, m.up + max(b[5] for _, _, b, _, _ in blanks) + 3 + k['long'] - m.nose)
                found, began = 0, False
                for low, *q in levels:
                    nose = m.up + up + low + k['long']
                    if t == 'P':  # down beside the face, slowly against it, back, up
                        P = [m.axes(*w, nose) for w in q]
                        if all(s.axes[n].low - 0.01 <= v <= s.axes[n].high + 0.01 for w in P for n, v in w.items()):
                            found += 1
                            s.go(at, P[0] | dict(Z=free), when, s.travel)
                            for w in (P[0], P[1], P[0], P[0] | dict(Z=free)):
                                s.go(at, w, when, 1.0)
                        continue
                    if len(q) == 2:  # a place of the program itself
                        P = [m.axes(*to(*q), nose)]
                        if to(*q)[1] > m.halves.get(name, 9e9):  # this one comes when the blank is turned
                            continue
                    else:
                        (xa, ya), (xb, yb) = to(q[0], q[1]), to(q[2], q[3])
                        xa, xb, ya, yb = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
                        if ya > m.halves.get(name, 9e9):
                            continue
                        yb = min(yb, m.halves.get(name, 9e9))
                        P = [m.axes(x, y, nose) for x, y in ((xa, ya), (xb, ya), (xb, yb), (xa, yb), (xa, ya))]
                    for w in P:
                        for n, v in w.items():
                            a = s.axes[n]
                            if not a.low - 0.01 <= v <= a.high + 0.01:
                                beyond.append(f'{when}: {n} to {v:.1f}, but it ends at {a.low:.1f} and {a.high:.1f}')
                    # from blank to blank above all others, and within one 10 mm over it, as the programs do
                    if not began or len(q) > 2:
                        s.go(at, P[0] | dict(Z=free if began else m.top), when, s.travel)
                    began = True
                    for w in P:
                        s.go(at, w, when, s.step if len(q) > 2 else 1e9)
                    if len(q) > 2:
                        s.go(at, dict(at, Z=free), when)
                if t == 'P' and found < 2:
                    beyond.append(f'{when}: the probe touches only {found} of its faces')
                if at:
                    s.go(at, dict(at, Z=m.top), when)
                s.body(name, [m.box(*near[name])], m.on)
                p.stand()
        p.c.may = rules
        return dict(p.hits), list(dict.fromkeys(beyond)), p.poses, skipped


_LOOK = {}


def one(job):
    cell, folder, aside, load = job
    look = _LOOK.get(cell) or _LOOK.setdefault(cell, Look(cell, folder, aside))
    return load['name'], *look.pallet(load)


def check(cell, every, share, procs, design, aside):
    L = MILLS[cell]().loads()
    todo = L[::every][share[0] - 1 :: share[1]]
    bad, out, n, none = {}, {}, 0, set()
    if not todo or not table(cell):
        print(f'{cell}: NOTHING PLAYED, because {"there is no pallet" if not todo else "data/room.csv has no rows"}')
        return 1
    with ProcessPoolExecutor(procs) as ex:
        for name, hits, beyond, poses, skipped in ex.map(one, [(cell, design and design / cell, aside, q) for q in todo], chunksize=2):  # fmt: skip
            n += poses
            none |= skipped
            if hits:
                bad[name] = hits
            if beyond:
                out[name] = beyond
    for title, D in (('meets', bad), ('beyond', out)):
        for name, q in list(D.items())[:20]:
            first = next(iter(q.items())) if isinstance(q, dict) else q[0]
            print(f'    {title}: ' + (f'{first[0]} ({first[1]})' if isinstance(first, tuple) else first))
    for name in sorted(none)[:10]:
        print(f'    nobody knows its way: {name}')
    said = f'{len(todo)} of {len(L)} played, {n} positions. {len(bad)} where bodies meet, {len(out)} with a place that no axis reaches, {len(none)} programs without a way'
    source = 'the milling programs themselves' if design else 'data/room.csv alone, the milling programs were not read'
    lie = f'up to {SHIFT:g} mm beside their places' if aside and cell == 'Mill' else 'where they should'
    probe = ', and the probe finds each one first' if (cc.HOME / cell / 'data/touch.csv').exists() else ''
    print(f'{cell}: {said}. The blanks lie {lie}{probe}. The ways came from {source}', flush=True)
    return len(bad) + len(out) + len(none) + (not n)


ASIDE = -20.0, -20.0


def places(text):
    """(cutter, x, y, z) of all places to which a milling program brings a tip, from its upper side. Another reader than design/Control/jobs.py: it knows only what these programs use."""
    at, tool, on = dict(X=0.0, Y=0.0, Z=50.0), None, False
    for line in text.splitlines():
        line = re.sub(r'\(.*?\)', '', line)
        w = {a: float(b) for a, b in re.findall(r'([XYZIJRT])(-?[\d.]+)', line)}
        g = {int(v) for v in re.findall(r'G(\d+)(?![\d.])', line)}
        if 91 in g:
            return
        if 'M6' in line.split() or re.search(r'M6(?!\d)', line):
            tool, on = int(w['T']), False
        to = {k: w.get(k, v) for k, v in at.items()}
        if g & {81, 82, 83, 84, 85}:
            for z in (to['Z'], w['R']):
                yield tool, to['X'], to['Y'], z
            to['Z'] = max(at['Z'], w['R'])
        elif g & {2, 3}:
            x, y = at['X'] + w.get('I', 0.0), at['Y'] + w.get('J', 0.0)
            r = math.hypot(w.get('I', 0.0), w.get('J', 0.0))
            for a in range(24):
                yield tool, x + r * math.cos(a * math.pi / 12), y + r * math.sin(a * math.pi / 12), to['Z']
        elif on and w.keys() & {'X', 'Y', 'Z'} and (to['X'], to['Y']) != ASIDE:
            # the start beside the blank is only for another mill: here the way comes from above, see jobs.py
            n = (
                1
                if (at['X'], at['Y']) == ASIDE
                else max(1, math.ceil(math.dist(list(at.values()), list(to.values())) / STEP))
            )
            for q in range(1, n + 1):
                yield tool, *(at[k] + (to[k] - at[k]) * q / n for k in 'XYZ')
        on = on or 43 in g
        at = to


def where(folder, program):
    """The file of a program: a cell keeps them flat in two folders. The first cuts of a face bear the name of their part twice."""
    program = program.replace('.holes', '.nc')  # the light frame has no program of the line, only a list of its holes
    flat, last = program.partition('/')[2].replace('/', '_'), program.rpartition('/')[2]
    return next((q for q in (folder / 'proof' / flat, folder / 'proof' / last, folder / 'drilling' / flat) if q.exists()), None)  # fmt: skip


def spots(text, high):
    """{cutter: [(low, x, y)]}: the lowest place in each field of 5 mm, and the outermost ones of each 4 mm of depth. high: from the underside of the blank to the zero of the program."""
    names = {int(a): b.split(' ')[-1] for a, b in re.findall(r'\(T(\d+) ([^)]+)\)', text)}
    field, edge = collections.defaultdict(dict), collections.defaultdict(dict)
    for tool, x, y, z in places(text):
        if z >= 9.9:
            continue
        p, t = (round(z + high, 3), x, y), names[tool]
        k = math.floor(x / STEP), math.floor(y / STEP)
        field[t][k] = min(field[t].get(k, p), p)
        for i, v in enumerate((x, -x, y, -y)):
            k = i, math.floor(z / 4)
            if k not in edge[t] or v < edge[t][k][0]:
                edge[t][k] = v, p
    return {t: list(dict.fromkeys([*field[t].values(), *(p for _, p in edge[t].values())])) for t in field}


def strange(text, high, thicker, levels):
    """(first place of this program that lies in none of its levels, how many places it has). Higher than 10 mm over the blank it moves above all others."""
    n = 0
    for tool, x, y, z in places(text):
        up = z + high + thicker
        if z < 9.9:
            n += 1
            if not any(q[0] <= up + READER and q[1] - READER <= x <= q[3] + READER and q[2] - READER <= y <= q[4] + READER for q in levels):  # fmt: skip
                return (
                    f'T{tool} goes to {x:.1f} {y:.1f}, {up:.2f} over the underside, and the row knows no such place',
                    n,
                )
    return '', n


def reread(job):
    """Does every place of this program lie within a level of its row?"""
    folder, program, high, (thicker, cut) = job
    path = where(folder, program)
    if path is None:
        return program, 'is not in this folder'
    bad, n = strange(path.read_text(encoding='utf-8'), high, thicker, [q for L in cut.values() for q in L])
    return program, bad or ('' if n else 'has no place')


def read(cell, design, workers):
    """Asks the milling programs again. Which cutter it is does not matter here, the row must know the place."""
    rooms, work = table(cell), {r['program']: r for r in cc.rows(cell, 'data/work.csv')}
    jobs = [(design / cell, n, float(work[n]['z']), q) for n, q in rooms.items()]
    with ProcessPoolExecutor(workers) as ex:
        bad = [q for q in ex.map(reread, jobs, chunksize=50) if q[1]]
    print(f'{cell}: {len(jobs)} milling programs read again, {len(bad)} do not fit data/room.csv', flush=True)
    if not jobs:
        return 1
    for n, w in bad[:20]:
        print(f'    {n}: {w}')
    return len(bad)


def test(cell):
    """Plants faults on pallets that have none, those with the largest differences in height first."""
    look = Look(cell)
    L = look.m.loads()
    tops = lambda q: [round(b[5] - b[2]) for _, _, b, _, _ in look.m.stand(q, look.rooms)[1]]  # noqa: E731
    L = [q for q in L if 2 <= len(tops(q)) <= 14]
    L.sort(key=lambda q: min(tops(q)) - max(tops(q)))
    many = 4
    if cell == 'LongMill':
        # a load of the bed takes ten times as long as a pallet, and every fault planted here is larger than these steps
        look.step, look.travel, many = 12.0, 24.0, 3
        L.sort(key=lambda q: (len(tops(q)), min(tops(q)) - max(tops(q))))
    clean = []
    for q in L[:60]:
        hits, beyond, _, none = look.pallet(q)
        if not hits and not beyond and not none:
            clean.append(q)
        if len(clean) == many:
            break
    low = lambda q: min(w[0] for p in q['programs'].split('|') for L in look.rooms.get(p.split('@')[0], (0, {}))[1].values() for w in L)  # noqa: E731, E501  # fmt: skip
    for q in sorted((q for q in L if q not in clean), key=lambda q: (low(q), q['no']))[
        :20
    ]:  # and two that are cut round down to the clamps
        if len(clean) < many + 2 * (cell == 'Mill') and not any([*look.pallet(q)[:2], look.pallet(q)[3]]):
            clean.append(q)
    if not clean:
        print(f'{cell}: no pallet without a fault, so nothing can be planted')
        return 1
    print(f'{cell}: faults planted on ' + ', '.join(f'{q["name"]} (blanks {min(tops(q))} to {max(tops(q))} mm high)' for q in clean))  # fmt: skip

    def moved(blank, dx, dy):
        name, program, w, to, up = blank
        way = lambda u, v: (to(u, v)[0] + dx, to(u, v)[1] + dy)  # noqa: E731
        return name, program, (w[0] + dx, w[1] + dy, w[2], w[3] + dx, w[4] + dy, w[5]), way, up

    def swap(around, B):
        """The highest blank and the lowest one change places, each with its middle on that of the other."""
        i, j = max(range(len(B)), key=lambda i: B[i][2][5]), min(range(len(B)), key=lambda i: B[i][2][5])
        a, b = B[i][2], B[j][2]
        dx, dy = (b[0] + b[3] - a[0] - a[3]) / 2, (b[1] + b[4] - a[1] - a[4]) / 2
        B[i], B[j] = moved(B[i], dx, dy), moved(B[j], -dx, -dy)

    def higher(around, B):
        i = min(range(len(B)), key=lambda i: B[i][2][5])
        B[i] = (*B[i][:2], (*B[i][2][:5], B[i][2][5] + 60), *B[i][3:])

    def aside(around, B):
        i = max(range(len(B)), key=lambda i: B[i][2][3])
        B[i] = moved(B[i], 250, 0)

    def gone(around, B):
        B[0] = B[0][0], 'Programs/other_zp.nc', *B[0][2:]

    def bars(around, B):
        for i, (name, boxes) in enumerate(around):
            if name.split(' ')[0] in ('bar', 'block', 'finger'):
                around[i] = name, [(*b[:5], b[5] + 12, *b[6:]) for b in boxes]

    def deeper(rooms, program):
        return {t: [(q[0] - 14, *q[1:]) for q in L] for t, L in rooms[program][1].items()}

    seen = []

    def plant(what, change=None, before=None, after=None, head=False, on=clean, word=''):
        """It counts as noticed where it shows on one of these pallets. On how many it does stands behind it.
        head: only what the head meets counts, not two blanks in one place."""
        found = []
        for q in on:
            if before:
                before(q)
            hits, beyond, _, none = look.pallet(q, change)
            if after:
                after()
            hits = {
                a: b
                for a, b in hits.items()
                if (not head or ' stands in ' not in a)
                and (word in a if word else not re.search('nothing in front|no clamp|before the bar', a))
            }
            found += [
                next(iter([*(f'{a} ({b})' for a, b in hits.items()), *(w for w in [*beyond, *none] if word in w)]), '')
            ]
        n = sum(map(bool, found))
        seen.append(n > 0)
        print(f"    {'yes' if n else 'NO '} {what}  ->  {n} of {len(on)}: {next(filter(None, found), '')[:170]}")

    plant('a high blank and a low one change places', swap, head=True)
    plant('the lowest blank is 60 mm higher than the list says', higher)
    # on the bed there may be nothing beside a short blank, so there it is planted on the loads that reach furthest right
    right = lambda q: max(b[3] for _, _, b, _, _ in look.m.stand(q, look.rooms)[1])  # noqa: E731
    wide = clean if cell == 'Mill' else sorted(L, key=lambda q: (-right(q), q['no']))[:4]
    plant('a blank stands 250 mm further right', aside, on=wide)
    plant('a program that nobody has read', gone)
    # on the bed that harms only where a cutter comes low, and which loads the test has chosen changes with every plan
    low_ = clean if cell == 'Mill' else sorted(L, key=lambda q: (low(q), q['no']))[:4]
    plant('all bars and clamps are 12 mm higher', bars, on=low_)
    bars_ = (look.m if cell == 'Mill' else look.m.mill).bars
    most = max(
        bars_, key=lambda n: len(bars_[n])
    )  # a pallet with several rows. The first bar goes, and with it what the second row leans on
    # a load of the long mill has numbers of its own, and load 87 need not carry pallet 87
    carries = [q for q in look.m.loads() if (q['no'] == most if cell == 'Mill' else any(r['what'] == f'pallet {most}' for r in look.m.held[q['no']]))][:1]  # fmt: skip
    was = bars_[most]
    plant('the bar in front of a row is missing', None, lambda q: bars_.update({most: was[1:]}), lambda: bars_.update({most: was}), on=carries, word='nothing in front')  # fmt: skip
    off, high = look.m.faced, sorted(L, key=lambda q: -max(tops(q)))[:4]
    plant('a blank is 25 mm higher than its own program thinks', None, lambda q: setattr(look.m, 'faced', lambda *a: -25.0), lambda: setattr(look.m, 'faced', off), on=high)  # fmt: skip
    rooms, tools = look.rooms, look.tools

    def lower(q):
        blanks = look.m.stand(q, rooms)[1]
        n = blanks[0][1]
        if cell == 'LongMill':  # the one that comes lowest of all, see above
            n = min((b[1] for b in blanks if rooms[b[1]][1]), key=lambda n: min(w[0] for v in rooms[n][1].values() for w in v))  # fmt: skip
        look.rooms = rooms | {n: (rooms[n][0], deeper(rooms, n))}

    def short(q):
        look.tools = {k: v | dict(long=v['long'] - 25, reach=min(v['reach'], v['long'] - 25)) for k, v in tools.items()}

    plant('a program goes 14 mm deeper than its row says', None, lower, lambda: setattr(look, 'rooms', rooms), on=low_)  # fmt: skip
    plant('every cutter is 25 mm shorter', None, short, lambda: setattr(look, 'tools', tools))
    if 'P' in tools:
        slim = lambda q: setattr(look, 'tools', tools | {'P': tools['P'] | dict(reach=6.0)})  # noqa: E731
        plant('the thick body of the probe begins 6 mm over its ball', None, slim, lambda: setattr(look, 'tools', tools))  # fmt: skip
        deep = lambda q: setattr(look, 'tools', tools | {'P': tools['P'] | dict(more=12.0)})  # noqa: E731, E501  # fmt: skip
        plant('the probe is 12 mm longer than its table says', None, deep, lambda: setattr(look, 'tools', tools))
    if cell == 'LongMill':
        held = look.m.held

        def lowered(q):
            up = lambda b: ':'.join([*b.split(':')[:4], str(float(b.split(':')[4]) - 30)])  # noqa: E731
            look.m.held = {q['no']: [r | dict(boxes=' '.join(map(up, r['boxes'].split()))) for r in held[q['no']]]}

        plant('the table says that all clamps stand 30 mm lower', None, lowered, lambda: setattr(look.m, 'held', held))

        def pushed(kind, sides):
            """The first clamp of a blank with holes at its rim goes to the first of these holes."""

            def near(r):
                return next((v for side in sides if (v := look.m.near.get(r['what'], {}).get(side))), '')

            holed = lambda r: r['held'] == kind and not r['half'] and near(r)  # noqa: E731

            def push(q):
                R = [dict(r) for r in held[q['no']]]
                r = next(filter(holed, R))
                u, v = map(float, near(r).split()[0].split(':'))
                r['strips'] = f'{float(r["y"]) + (u + v) / 2:g} ' + r['strips'].partition(' ')[2]
                look.m.held = {q['no']: R}

            some = sorted((q for q in look.m.loads() if any(map(holed, held[q['no']]))), key=lambda q: len(held[q['no']]))[:1]  # fmt: skip
            plant(f'a {kind} stands on the hole of its own blank', None, push, lambda: setattr(look.m, 'held', held), on=some, word=f'a {kind} at')  # fmt: skip

        pushed('finger', ('top_left', 'top_right'))
        pushed('block', ('below_left', 'below_right'))
    # the reader: a place outside of every level has to be noticed
    text = 'G0 G54 X-20 Y-20\nG43 H1 Z10. M8\nG0 X5 Y5\nG1 Z-3 F100\nG1 X60 Y5\nG0 Z50. M5\n'
    out = [strange(text, 10.0, 0.0, [(7.0, 0.0, 0.0, w, 50.0)])[0] for w in (50.0, 60.0)]
    seen.append(bool(out[0]) and not out[1])
    print(f"    {'yes' if seen[-1] else 'NO '} a milling program goes further right than its row says  ->  {out[0]}")
    print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
    return not all(seen)


def main():
    arg = lambda name, other: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other  # noqa: E731
    todo = [a for a in sys.argv[1:] if a in MILLS] or list(MILLS)
    procs, share = int(arg('--procs', 2)), tuple(map(int, arg('--share', '1/1').split('/')))
    if not 1 <= share[0] <= share[1]:
        raise SystemExit('--share 2/3 is the second of three shares')
    if '--test' in sys.argv:
        return any([test(c) for c in todo])
    if '--read' in sys.argv:
        return any([read(c, pathlib.Path(arg('--read', '')), procs) for c in todo])
    design = pathlib.Path(arg('--programs', '')) if '--programs' in sys.argv else None
    return any([check(c, int(arg('--every', 1)), share, procs, design, '--aside' in sys.argv) for c in todo])


if __name__ == '__main__':
    sys.exit(main())
