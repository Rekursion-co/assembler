"""Frame and guard of the first line. Called by firstline.py. World in mm: x along the aisle, y from the aisle door to the back, z up.

A place stays empty when its machine waits. This says who stands where, that the four cells touch nobody, what closes the line towards the hall,
which hatches of the cells need a way through the guard, and which parts of the frame carry nobody. guard.py draws the guard itself.
"""

import collections as C
import functools
import json
import math
import re

import first_order
import framemodes
import guard
import neighbours
import numpy as np
import openings as openings_
import rails
from first_places import CELLS, H, f, say, table

FLOOR, FLOOR_END = openings_.FLOOR, openings_.LAST_X  # the grating of the aisle
REACH = 600.0  # mm that a person reaches sideways past the end of the floor with a tray in the hand, as in openings.py
STAND = 440.0  # mm of free floor that a person needs between a cell and the lift: a chest with thick clothes is 340 mm deep. Assumed
SOLE = 60.0  # top of the sole plate of the lift


@functools.lru_cache(maxsize=None)
def bay():
    """y of the lift N01 at its two ends, over all its parts that stand higher than its rails: (nearest to the front when pushed back, nearest to the back when pushed to the front)."""
    B = neighbours.full('N01')
    lift = (B[:, :, 1, 2] > SOLE + 100) & (B[:, :, 0, 0] > 4796)
    a = np.where(lift, B[:, :, 0, 1], np.inf).min(1)
    b = np.where(lift, B[:, :, 1, 1], -np.inf).max(1)
    return float(a.max()), float(b.min())


@functools.lru_cache(maxsize=None)
def frame():
    """[(name, id, low corner, high corner)]"""
    B = json.loads((H / 'data/frame_source.json').read_text())
    return [(b[0], str(b[-1]), np.array(b[1:4], float), np.array(b[1:4], float) + np.array(b[4:7], float)) for b in B]


@functools.lru_cache(maxsize=None)
def machines():
    """{station: (place, boxes of its parts over all its poses)}"""
    wait = {u for r in table('Electrical/rails.csv') if r['rail'] == 'N02-D' for u in r['serves'].split()}
    W = rails.world()
    return {n: ('N02-D' if n in wait else 'N02' if n.startswith('N02') else n, b) for n, (b, _) in W.items()}


@functools.lru_cache(maxsize=None)
def cell_boxes(c):
    out = []
    for r in table(f'{c}/data/shapes.csv'):
        if r['what'] != 'add':
            continue
        a, b = (np.array([f(r[k]) for k in v]) for v in (('x0', 'y0', 'z0'), ('x1', 'y1', 'z1')))
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        if r['shape'] != 'box':  # round: thick across its longest direction
            m = np.full(3, f(r['r']))
            m[int(np.argmax(hi - lo))] = 0
            lo, hi = lo - m, hi + m
        out.append((r['name'], lo, hi))
    return out


def gap(a0, a1, b0, b1):
    """mm between two boxes, less than 0 when one stands in the other."""
    d = np.maximum(b0 - a1, a0 - b1)
    return float(d.max()) if d.max() < 0 else float(np.linalg.norm(np.maximum(d, 0)))


def control_rails():
    out = []
    for r in table('Electrical/rails.csv'):
        if r['x']:
            lo = np.array([f(r[k]) for k in 'xyz'])
            out.append((r['rail'], lo, lo + np.array([f(v) for v in r['box'].split('x')])))
    return out


def cells(P):
    """Each cell with its box, its next neighbour and everybody who would stand in it. Waiting machines count as well, so an option finds its place free."""
    out = []
    around = [(f'{p} ({n})' if p != n else p, b[0], b[1]) for n, (p, B) in machines().items() for b in B]
    around += [(f'frame, {n}', a, b) for n, _, a, b in frame()] + [(f'rail {n}', a, b) for n, a, b in control_rails()]
    for c in CELLS:
        L = cell_boxes(c)
        lo, hi = np.min([a for _, a, _ in L], 0), np.max([b for _, _, b in L], 0)
        near = [q for q in around if gap(lo, hi, q[1], q[2]) < 60]
        inside, best = set(), (1e9, '')
        for n, a, b in L:
            for m, p, q in near:
                g = gap(a, b, p, q)
                if g < -0.5:
                    inside.add(m)
                if g < best[0]:
                    best = (g, m)
        box = {f'{k}{i}': round(v) for i, w in enumerate((lo, hi)) for k, v in zip('xyz', w)}
        other = [gap(lo, hi, *(np.array(v) for v in zip(*[(min(a[i]), max(b[i])) for i in range(3)]))) for d in CELLS if d != c for a, b in [(np.array([x[1] for x in cell_boxes(d)]).T, np.array([x[2] for x in cell_boxes(d)]).T)]]  # fmt: skip
        out.append(dict(cell=c, **box, parts=len(L), stands_in_the_way=', '.join(sorted(inside)), nearest=best[1], distance_mm=say(max(best[0], 0)) if best[0] < 60 else 'over 60', to_the_next_cell_mm=round(min(other), 1)))  # fmt: skip
    return out


def hall():
    """Extent of the frame, and the plane of the guard round it."""
    lo, hi = np.min([a for *_, a, _ in frame()], 0), np.max([b for *_, b in frame()], 0)
    return lo, hi, lo - guard.GAP, hi + guard.GAP


def panel(side, x):
    """Number of the guard panel in front of this place along the side."""
    L = [r for r in table('Frame/guard.csv') if r['side'] == side]
    lo, _, g0, _ = hall()
    k = 0 if side in ('front', 'back') else 1
    return next((int(r['no']) for r in L if f(r['stands_at']) + g0[k] <= x <= f(r['stands_at']) + g0[k] + f(r['width']) + 4), int(L[-1]['no']))  # fmt: skip


def places(P):
    """Every place of the line: who stands there now, and what is between an empty place and the hall."""
    out, lo_, hi_ = [], *hall()[:2]
    G = C.OrderedDict()
    for n, (p, B) in machines().items():
        G.setdefault(p, []).append((n, B[:, 0].min(0), B[:, 1].max(0)))
    for p, L in sorted(G.items()):
        a, b = np.min([q[1] for q in L], 0), np.max([q[2] for q in L], 0)
        side = 'front' if (a[1] + b[1]) / 2 < (lo_[1] + hi_[1]) / 2 else 'back'
        no = sorted({panel(side, x) for x in (a[0], b[0])})
        no = '-'.join(str(v) for v in dict.fromkeys((no[0], no[-1])))
        empty = p in P.wait
        out.append(dict(place=p, name=P.name.get(p.replace('N02-D', 'N02'), p), now='empty' if empty else 'in place', state=P.state.get(p, 'works'), stands=side if p != 'N01' else 'aisle', x0=round(a[0]), y0=round(a[1]), z0=round(a[2]), x1=round(b[0]), y1=round(b[1]), z1=round(b[2]), stations=len(L), closed_to_the_hall_by=f'guard panel {side} {no}' if p != 'N01' else 'guard', what_to_close=(('cap the hose end of its duct, ' if any(r['machine'] == p and r['by'] == 'duct' for r in table('Electrical/process_watch.csv')) else '') + 'nothing towards the hall') if empty else ''))  # fmt: skip
    seen = {r['place'] for r in out}
    for p, s in P.state.items():
        if p not in seen:
            out.append(dict(dict.fromkeys(out[0], ''), place=p, name=P.name.get(p, p), now='empty' if p in P.wait else 'in place', state=s, stands='outside the frame'))  # fmt: skip
    return out


def loose(P):
    """Parts of the frame that carry only places that wait, or nobody. Most of them stiffen nothing (framemodes.py leaves them out).
    The others stand in inputs/frame_users.csv, and framemodes.py calculates the frame of the first line without them.
    """
    parts = {r['ids']: r for r in table('Frame/parts.csv')}
    box = {n: (p, B[:, 0].min(0), B[:, 1].max(0)) for n, (p, B) in machines().items()}
    cell = [(c, np.min([q[1] for q in cell_boxes(c)], 0), np.max([q[2] for q in cell_boxes(c)], 0)) for c in CELLS]
    B = [q for q in frame() if q[0].startswith(framemodes.OUT)]
    over = lambda a, b, p, q: min(q[0], b[0]) - max(p[0], a[0]) > 1 and min(q[1], b[1]) - max(p[1], a[1]) > 1
    who = {}
    for n, i, a, b in B:
        if n.startswith('Drawer post '):
            who[i] = {box[n.split()[-1]][0]} if n.split()[-1] in box else set()
            continue
        T = [(p, q0, q1) for p, q0, q1 in box.values()] + cell
        who[i] = {p for p, q0, q1 in T if over(a, b, q0, q1) and b[2] - 130 < q0[2] < b[2] + 130}
    for n, i, a, b in B:  # a sill carries what stands on its plate, and the mast dock stands on six of them
        if n == 'Bed sill':
            for m, j, p, q in B:
                if m == 'Nest plate' and over(a, b, p, q) and abs(p[2] - b[2]) < 1:
                    who[i] |= who[j]
    out = []
    for n, i, a, b in B:
        r, w = parts[i], who[i]
        n = 'Lock plate under a nest' if n.startswith('Interface') else n.split(' N02')[0]
        # a nest with its lock plate also carries the station that hangs above and below it
        ok = not w or all(p in P.wait for p in w)
        out.append(dict(no=r['no'], name=n, size=r['size'], grade=r['grade'], kg=f(r['kg']), x=round(a[0]), y=round(a[1]), z=round(a[2]), carries=', '.join(sorted(w)) or 'nobody', first_line='can be left out' if ok else 'stays'))  # fmt: skip
    for u in table('inputs/frame_users.csv'):
        for n, i, a, b in frame():
            if n == u['part']:
                r = parts[i]
                out.append(dict(no=r['no'], name=n, size=r['size'], grade=r['grade'], kg=f(r['kg']), x=round(a[0]), y=round(a[1]), z=round(a[2]), carries=', '.join(u['stands_for'].split()), first_line='can be left out' if P.nobody(u['stands_for']) else 'stays'))  # fmt: skip
    return out


def price(r):
    """US$ for the metal of a row of loose(), from the lists that the price uses."""
    cuts = {q['stock']: f(q['total_USD']) / f(q['kg']) for q in table('Frame/light_stock.csv')}
    stock = {'Nest plate': 'sheet 5', 'Bed sill': 'RHS 75x50x3'}.get(r['name'])
    if stock:
        return r['kg'] * cuts[stock]
    line, share = first_order.metal(r['grade'], first_order.nums(r['size']))
    return r['kg'] * share * next(f(q['each_USD']) for q in table('data/cost_lines.csv') if q['name'] == line)


def frame_parts(P):
    """All kinds of frame parts: how many stay, how many can be left out, and why."""
    L = loose(P)
    n = C.Counter()
    kg = C.Counter()
    loose_no = {r['no'] for r in L}
    for r in table('Frame/parts.csv'):
        if r['no'] in loose_no:
            continue
        k = re.sub(r'\s+[\d.]+$', '', r['name']).strip()
        n[k] += 1
        kg[k] += f(r['kg'])
    out = [dict(name=k, pieces=v, kg=round(kg[k], 1), stays=v, can_be_left_out=0, USD=0, why='stiffens or closes the frame: data/frame_modes.csv counts it. Without it that calculation does not hold') for k, v in n.items() if k != 'Floor slab']  # fmt: skip
    alone = 'The frame holds without it: data/frame_strength.csv and data/frame_modes_first.csv'
    why = {r['part']: f"stands there only for {' and '.join(r['stands_for'].replace('Axis', 'the axis cell').split(' ', 1))}. {alone}" for r in table('inputs/frame_users.csv')}  # fmt: skip
    for k in dict.fromkeys(r['name'] for r in L):
        Q = [r for r in L if r['name'] == k]
        away = [r for r in Q if r['first_line'] == 'can be left out']
        who = sorted({r['carries'] for r in away})
        out.append(dict(name=k, pieces=len(Q), kg=round(sum(r['kg'] for r in Q), 1), stays=len(Q) - len(away), can_be_left_out=len(away), USD=round(sum(map(price, away))), why=why[k] if k in why and away else f"those carry {' or '.join(who)}" if away else 'carries machines that work'))  # fmt: skip
    return out


def inside(c, n, p, q):
    """A hatch towards the aisle: does a person reach it from the floor, or from the bay of the lift?"""
    far = max(float(p[0] + q[0]) / 2 - FLOOR_END, 0)
    front = float(p[1]) < 1500
    ends = [b[2 if front else 1][1] for b in cell_boxes(c)]
    room = bay()[0] - max(ends) if front else min(ends) - bay()[1]
    if far <= REACH:
        how = f'from the floor of the aisle{f", {far:.0f} mm sideways past its end" if far else ""}'
    else:
        how = f'from the bay of the lift: the lift is down and pushed to the {"back" if front else "front"}, the loose step hangs in the bay, the main switch is locked. {room:.0f} mm of free floor, the middle of the hatch {(p[2] + q[2]) / 2 - SOLE:.0f} mm above it'
    p, q = p.tolist(), q.tolist()
    return dict(cell=c, hatch=n, opens_to='aisle, inside the guard', x0=round(p[0], 1), x1=round(q[0], 1), z0=round(p[2], 1), z1=round(q[2], 1), width=round(q[0] - p[0], 1), height=round(q[2] - p[2], 1), through='', room_left='', room_right='', room_above='', past_the_floor_mm=round(far), room_before_mm=round(room), needs=f'{how}. A door of the guard is open while somebody stands there')  # fmt: skip


def openings(P):
    """Openings that the guard needs: every hatch of a cell on the side of the hall. The hatches towards the aisle lie inside the guard."""
    lo, hi, g0, g1 = hall()
    H_ = []
    for c in CELLS:
        a = np.min([q[1] for q in cell_boxes(c)], 0)
        b = np.max([q[2] for q in cell_boxes(c)], 0)
        for n, p, q in cell_boxes(c):
            if not re.fullmatch(r'Pallet hatch|Chip hatch|Cabinet door|Hatch( \d)?', n):
                continue
            thin = int(np.argmin(q - p))
            if thin != 1:
                continue
            # in the rear half of a cell that stands at the back. Not 'as far back as its furthest part': an arm or a handle sticks out past the wall
            back = p[1] + q[1] > a[1] + b[1] > lo[1] + hi[1]
            H_.append((c, n, p, q, back))
    out, T = [], []
    post = [(a, b) for n, _, a, b in frame() if b[1] > hi[1] - 80 and a[1] > hi[1] - 80]
    for c, n, p, q, back in H_:
        if not back:
            out.append(inside(c, n, p, q))
            continue
        T.append((c, n, p, q))
    a, b = (np.array([q[k] for q in cell_boxes('Motors')]) for k in (1, 2))
    out.insert(0, inside('Motors', 'open front', np.array([FLOOR_END + REACH, b[:, 1].max(), 915.0]), b.max(0)))  # fmt: skip
    back = [r for r in table('inputs/guard_openings.csv') if r['side'] == 'back' and r['kind'] == 'mouth']
    blind = {r['for'] for r in back if r['for'] in CELLS} - {t[0] for t in T}
    assert not blind, f'the guard has a mouth for {blind}, but no hatch of it opens to the hall'
    for c, n, p, q in sorted(T, key=lambda t: t[2][0]):
        g = next((r for r in back if r['for'] == c and f(r['from']) < q[0] and f(r['to']) > p[0]), None)
        room = [p[0] - f(g['from']), f(g['to']) - q[0], p[2] - f(g['z0']), f(g['z1']) - q[2]] if g else [0] * 4
        out.append(dict(cell=c, hatch=n, opens_to='hall, through the guard', x0=round(p[0], 1), x1=round(q[0], 1), z0=round(p[2], 1), z1=round(q[2], 1), width=round(q[0] - p[0], 1), height=round(q[2] - p[2], 1), through=g['id'] if g else '', room_left=round(room[0], 1), room_right=round(room[1], 1), room_above=round(room[3], 1), past_the_floor_mm=0, room_before_mm='', needs=f"{g['kind']} {g['id']} of Frame/guard_extra.csv" if g else 'an opening that the guard does not have'))  # fmt: skip
    return out


def guard_list(P):
    """The openings of the guard: whoever needs one works here, or that panel stays whole."""
    out = []
    for r in table('inputs/guard_openings.csv'):
        needed = r['for'] in P.work or r['for'] in CELLS
        no = panel(r['side'], (f(r['from']) + f(r['to'])) / 2)
        out.append(dict(opening=r['id'], side=r['side'], piece=no, kind=r['kind'], made_for=r['for'], in_the_first_line='make it' if needed else 'leave it out, the panel stays whole', why=r['why'], file='Frame/guard_extra.csv'))  # fmt: skip
    return out


def design(P):
    return dict(places=places(P), cells=cells(P), frame_parts=frame_parts(P), loose=loose(P), openings=openings(P), guard=guard_list(P))  # fmt: skip
