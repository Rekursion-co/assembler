"""Frame and guard of the first line. Called by firstline.py. World in mm: x along the aisle, y from the aisle door to the back, z up.

A place stays empty when its machine waits. This says who stands where, that the four cells touch nobody, what closes the line towards the hall,
which openings the guard needs for the hatches of the mill cell, and which parts of the frame carry nobody."""

import collections as C
import functools
import json
import math
import re

import framemodes
import guard
import numpy as np
import openings as openings_
import rails
from first_places import CELLS, H, f, rd, say, table

FLOOR, FLOOR_END = openings_.FLOOR, openings_.LAST_X  # the grating of the aisle
REACH = 700.0  # mm that a person reaches sideways past the end of the floor with a tray in the hand (assumption)
MARGIN = 20.0  # mm of air round a hatch that swings out through the guard
SHEET = 2.0  # collar between cell and guard
AIR = 4.0  # the collar must not touch the cell: the cell shakes while it cuts
PITCH = 150.0  # screws of the collar
PLATE = 1.94  # US$ for a kg of sheet cut to size, as in Frame/light_cuts.csv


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
    """Parts of the frame that stiffen nothing (framemodes.py leaves them out) and carry only places that wait, or nobody."""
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
    return out


def stock_price():
    """US$ for a kg of each kind of frame part, from the lists that the price uses."""
    cuts = {r['stock']: f(r['total_USD']) / f(r['kg']) for r in table('Frame/light_cuts.csv')}
    bar = next(f(r['each_USD']) for r in table('data/cost_lines.csv') if r['name'] == 'aluminium bar')
    return {'Nest plate': cuts['sheet 5'], 'Bed sill': cuts['RHS 75x50x3']}, bar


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
    light, bar = stock_price()
    for k in dict.fromkeys(r['name'] for r in L):
        Q = [r for r in L if r['name'] == k]
        away = [r for r in Q if r['first_line'] == 'can be left out']
        who = sorted({r['carries'] for r in away})
        out.append(dict(name=k, pieces=len(Q), kg=round(sum(r['kg'] for r in Q), 1), stays=len(Q) - len(away), can_be_left_out=len(away), USD=round(sum(r['kg'] for r in away) * light.get(k, bar * 1.25)), why=(f"those carry {' or '.join(who)}" if away else 'carries machines that work')))  # fmt: skip
    return out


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
            back = abs(q[1] - b[1]) < 12 and (a[1] + b[1]) / 2 > (lo[1] + hi[1]) / 2
            H_.append((c, n, p, q, back))
    out, T = [], []
    post = [(a, b) for n, _, a, b in frame() if b[1] > hi[1] - 80 and a[1] > hi[1] - 80]
    for c, n, p, q, back in H_:
        if not back:
            p, q = p.tolist(), q.tolist()
            far = max((p[0] + q[0]) / 2 - FLOOR_END, 0)
            out.append(dict(cell=c, hatch=n, opens_to='aisle, inside the guard', x0=round(p[0], 1), x1=round(q[0], 1), z0=round(p[2], 1), z1=round(q[2], 1), width=round(q[0] - p[0], 1), height=round(q[2] - p[2], 1), panels='', left=0, right=0, past_the_floor_mm=round(far), needs=f"{'a way to reach it' if far > REACH else 'care'}: the floor of the aisle ends {far:.0f} mm before its middle, and the lift N01 moves there. A guard door is open while somebody stands in the aisle"))  # fmt: skip
            continue
        T.append((c, n, p, q))
    T.sort(key=lambda t: t[2][0])
    G = []  # hatches side by side get one opening
    for c, n, p, q in T:
        if G and G[-1][0] == c and p[0] - G[-1][3][0] < 2 * MARGIN:
            _, m, p0, q0 = G[-1]
            G[-1] = (c, f'{m} and {n[0].lower() + n[1:]}', np.minimum(p, p0), np.maximum(q, q0))
        else:
            G.append((c, n, p, q))
    for c, n, p, q in G:
        left = min([MARGIN] + [p[0] - b[0] - 1 for a, b in post if b[0] <= p[0] and a[2] < q[2] and b[2] > p[2]])
        right = min([MARGIN] + [a[0] - q[0] - 1 for a, b in post if a[0] >= q[0] and a[2] < q[2] and b[2] > p[2]])
        p, q, left, right = p.tolist(), q.tolist(), float(left), float(right)
        z0, z1 = max(p[2] - MARGIN, 0), q[2] + MARGIN
        no = sorted({panel('back', x) for x in (p[0], q[0])})
        out.append(dict(cell=c, hatch=n, opens_to='hall, through the guard', x0=round(p[0], 1), x1=round(q[0], 1), z0=round(z0, 1), z1=round(z1, 1), width=round(q[0] - p[0] + left + right, 1), height=round(z1 - z0, 1), panels=' '.join(f'back {i}' for i in no), left=round(left, 1), right=round(right, 1), past_the_floor_mm=0, needs='an opening with a collar'))  # fmt: skip
    return out


def new_panels(P):
    """The two guard panels at the back of the mill cell, divided so that no upright stands before a hatch, and the collar that closes the way from the opening into the line."""
    O = [r for r in openings(P) if r['opens_to'].startswith('hall')]
    if not O:
        return [], []
    lo, hi, g0, g1 = hall()
    G = [r for r in table('Frame/guard.csv') if r['side'] == 'back']
    first = min(int(r['panels'].split()[1]) for r in O)
    start = f(next(r['stands_at'] for r in G if int(r['no']) == first)) + g0[0]
    end = f(G[-1]['stands_at']) + f(G[-1]['width']) + 4 + g0[0]
    a = min(r['x0'] - r['left'] for r in O) - guard_tube() - 6
    split = math.floor((a - 4) / 10) * 10
    P2 = []
    for i, (x0, x1) in enumerate(((start, split), (split + 4, end - 4))):
        w = round(x1 - x0)
        inside = [r for r in O if x0 < r['x0'] < x1]
        P2.append(dict(side='back', no=first + i, kind='panel', width=w, height=guard.HIGH - guard.FOOT, stands_at=round(x0 - g0[0]), replaces=f'panel back {first + i} of design/Frame/guard.csv', plywood=f'{w - 6} x {guard.LOW - guard.FOOT} x 17', window=f'{w - 6} x {guard.HIGH - guard.LOW + 6} x 3', openings='; '.join(f"{r['hatch']}: {r['width']:g} x {r['height']:g} from x {r['x0'] - r['left']:g}, z {r['z0']:g}" for r in inside), note='the lower tube stops at an opening that reaches below it, an upright of the same tube on each side carries it' if inside else ''))  # fmt: skip
    back = max(q[2][1] for q in cell_boxes('Mill'))
    deep = g1[1] - back - AIR
    collar = []
    for r in O:
        floor = r['z0'] < guard.FOOT
        side = r['height'] * 2 + r['width'] * (1 if floor else 2)
        kg = float(side * (deep + 25) * SHEET * 7.85e-6)
        n = 2 * sum(math.ceil(v / PITCH) for v in (r['height'], r['width'] / (2 if floor else 1)))
        collar.append(dict(cell=r['cell'], hatch=r['hatch'], opening=f"{r['width']:g} x {r['height']:g}", collar=f"{deep:.0f} mm deep, flange 25 mm, sheet {SHEET:g} mm steel, {'three sides, open to the floor' if floor else 'four sides'}", length_mm=round(side), kg=round(kg, 2), screws=f'{n} x ISO 7380-2 M6x20 with rivet nuts M6 in the tubes', pieces=n, USD=round(kg * PLATE * 1.12 + n * 0.0778 * 2, 2)))  # fmt: skip
    return P2, collar


def guard_tube():
    return 25.0


def to_buy(P):
    """Steel and screws that the openings add to the list of design/Frame/guard_buy.csv."""
    panels, collar = new_panels(P)
    if not collar:
        return []
    O = [r for r in openings(P) if r['opens_to'].startswith('hall')]
    tube = sum(2 * (r['z1'] - 0 if r['z0'] < guard.FOOT else guard.LOW - guard.FOOT) + 2 * r['width'] for r in O) / 1000
    bars = math.ceil(tube / guard.TUBE['bar'])
    each = next(f(r['each_USD']) for r in table('Frame/guard_buy.csv') if r['what'].startswith('steel tube'))
    kg = sum(r['kg'] for r in collar) * 1.12
    n = sum(r['pieces'] for r in collar)
    return [
        dict(item='steel tube 25 x 25 x 2.5, 6.5 m', quantity=bars, unit='pieces', each=each, what=f'uprights and rails of the two openings, {tube:.1f} m'),  # fmt: skip
        dict(item='steel sheet 2 mm, cut to strips', quantity=round(kg, 1), unit='kg', each=PLATE, what='collars between the mill cell and the guard, sizes in design/FirstLine/Frame/collar.csv'),  # fmt: skip
        dict(item='ISO 7380-2 M6x20 with rivet nut M6', quantity=n, unit='pieces', each=0.16, what='collars on the tubes of the guard'),  # fmt: skip
    ]


def design(P):
    panels, collar = new_panels(P)
    return dict(places=places(P), cells=cells(P), frame_parts=frame_parts(P), loose=loose(P), openings=openings(P), panels=panels, collar=collar)  # fmt: skip
