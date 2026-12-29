"""Who makes a part of a cell in the first line: the workshop with its own machines, a dealer, or a shop outside. Limits of the machines: inputs/cell_makers.csv.

Parts for the later lines are another question: cellsheets.py asks the tables of the plan what a cell of the line can take.
"""

import math, re

import numpy as np

import cellfold, cellparts as cp

SHOP = {}
for r in cp.rd('inputs/cell_makers.csv'):
    SHOP.setdefault(r['machine'], {})[r['key']] = float(r['value'])
MILL, LATHE, PRINTER, FOLDER = ('used mill of the workshop', 'bench lathe of the workshop', 'printer of the workshop', 'hand folder of the workshop')  # fmt: skip
WELDER = 'welder of the workshop'
SHEET_SHOP = 'sheet metal shop: cut and folded'
TURN = 'workshop outside: turning, larger than the bench lathe'
GRIND = 'workshop outside: grinding'
LEFT = 0.3  # mm of metal that the lathe leaves on a surface that is ground
PRINT = 'workshop outside: 3D printing, larger than the printer of the workshop'
SEAM = 20  # mm, a shorter corner may stay open
LAP = 10  # mm, one wall goes this far over the other where a corner is riveted

inside = lambda size, limits: all(a <= b for a, b in zip(sorted(size), sorted(limits)))


def mill(size):
    """size: the blank. A larger one is moved on the table."""
    wide, long_ = sorted(size)[-2:]
    n = math.ceil(long_ / SHOP[MILL]['along']) * math.ceil(wide / SHOP[MILL]['across'])
    return MILL + (f', in {n} clampings' if n > 1 else '')


def printer(size):
    return PRINTER if inside(size, SHOP[PRINTER].values()) else PRINT


def seats(cell, p):
    """Surfaces of this part under the bought bearings that sit on it or in it: [(bearing, kind, axis, from, to, diameter)]. A face has one place."""
    out = []
    for b in cell.parts:
        if not (b.bought and b.material.startswith('bearing ')):
            continue
        q = next(q for q in b.add if q.rod)
        o = [v for v in range(3) if v != q.k]
        at = lambda r, along: np.array([q.c + r * (np.cos(a) * np.eye(3)[o[0]] + np.sin(a) * np.eye(3)[o[1]]) + along * np.eye(3)[q.k] for a in np.arange(0.2, 6.4, 0.5)])  # fmt: skip
        metal = lambda r, along: p.has(at(r, along)).mean() > 0.6
        mid, half, gap = q.c[q.k] - p.org[q.k], q.long / 2, 0.15
        if metal(q.r + gap, 0):  # its own radius: the bearing is drawn a little smaller
            r = [c.r for c in p.cut if c.rod] + [c.inner for c in p.add if c.rod]
            out.append((b, 'bore', q.k, mid - half, mid + half, 2 * min(r + [q.r], key=lambda v: (abs(v - q.r) or 1))))
        if metal(max(q.inner - gap, 0.1), 0):
            out.append((b, 'outside', q.k, mid - half, mid + half, 2 * q.inner))
        for w in (-1, 1):
            for far in np.arange(0, 1.2, 0.05):  # a shoulder may stand up to 1 mm away, a thin ring lies between
                if any(metal((q.r + q.inner) / 2 + v * (q.r - q.inner) * 0.42, w * (half + far + 0.05)) for v in (-1, 1)):  # fmt: skip
                    out.append((b, 'face', q.k, *[mid + w * (half + far)] * 2, 0))
                    break
    return out


def ground(cell, p):
    """Words for the surfaces that are ground. Where a bearing of a fast spindle sits, hybrid or of a class such as P5, all seats of the part are ground
    in one clamping, or they do not run true to each other."""
    rods = [q for q in p.add if q.rod]
    if (
        p.bought
        or p.make == 'sheet'
        or not p.material.startswith(('C45', 'S275'))
        or len(rods) < len(p.add)
        or len({q.k for q in rods}) > 1
    ):
        return []  # only steel that the lathe turns
    L = seats(cell, p)
    if not any(re.match(r'bearing \d+ (hybrid|P\d)', b.material) for b, *_ in L):
        return []
    rows = {}
    for _, kind, k, a, b, d in L:
        rows.setdefault((kind, k, round(d, 2)), []).append((a, b))
    out = []
    for (kind, k, d), R in sorted(rows.items()):
        R = [min(R)[0], max(b for _, b in R)] if kind != 'face' else sorted({round(a, 1) for a, _ in R})
        size = [cp.N(round(v, 1)) for v in R]
        if kind == 'face':
            out.append(f'the face{"s" * (len(size) > 1)} under a bearing at {"xyz"[k]} ' + ' and '.join(size))
        else:
            out.append(f'the {kind} Ø{cp.N(round(d, 1))} from {"xyz"[k]} {size[0]} to {size[1]}')
    return out


def lathe(cell, p, dia, long_):
    s = SHOP[LATHE]
    if dia > s['over_bed'] or long_ > s['between'] and dia > s['bore']:
        return TURN
    fine = [h.fit for h in p.bores + p.pins if (m := re.match(r'[A-Za-z]+(\d+)$', h.fit or '')) and int(m[1]) < s['grade']]  # fmt: skip
    return f'{LATHE}, {GRIND}' if fine or ground(cell, p) else LATHE


def heavy(sheet, material):
    """Folds that are too much for the hand folder: [(length, times what it can do)]."""
    s = SHOP[FOLDER]
    f = next(v for k, v in SHOP['yield strength'].items() if material.startswith(k))
    most = s['sheet'] ** 2 * s['wide'] * s['steel']
    return [(L, sheet.t**2 * L * f / most) for L in sheet.folds if L > s['wide'] or sheet.t**2 * L * f > most]


def closed(sheet, material):
    """How the corners are closed that no fold closes: (words, length to weld, length to rivet)."""
    L = [v for v in sheet.seams if v > SEAM or len(sheet.pieces) > 1]
    if not L:
        return '', 0.0, 0.0
    long_ = sum(L)
    if material.startswith('EN') and sheet.t < 1.2:  # too thin to weld by hand
        return f'corners of {cp.N(round(long_))} mm in all: lap of {LAP} mm, blind rivets 3.2 every 60 mm, aluminium tape inside', 0.0, long_  # fmt: skip
    return f'corners of {cp.N(round(long_))} mm in all: closed by a weld, TIG, {cp.N(min(sheet.t, 3))} mm', long_, 0.0


def sheet(p, sheet_, openings, tied):
    """tied: the part is welded to another one as well."""
    folds = sheet_.folds and not sheet_.round
    if folds and heavy(sheet_, p.material):
        first = SHEET_SHOP + ', openings too' * openings
    else:
        first = 'dealer cuts it to size'
        if openings:
            first += ', openings on a ' + mill(sheet_.pieces[0])
        if folds:
            first += ', ' + FOLDER
        if sheet_.round:
            first += ', bent round a form by hand'
    if tied or closed(sheet_, p.material)[1]:
        first += ', ' + WELDER
    return first


def folded(p, s):
    """Words for the cut list and for the sheet of the part: flat pieces, folds, corners."""
    size = lambda q: ' x '.join(cp.N(round(v)) for v in q)
    if s.flat:
        return ''
    out = [('1 piece of ' if len(s.pieces) == 1 else f'{len(s.pieces)} pieces: ') + ', '.join(size(q) for q in s.pieces) + ' mm']  # fmt: skip
    if s.round:
        out.append('bent round a form')
    if s.folds:
        L = sorted({round(v) for v in s.folds}, reverse=True)
        out.append(f'{len(s.folds)} fold{"s" * (len(s.folds) > 1)} of ' + ', '.join(str(v) for v in L[:4]) + ' mm' + ' and shorter' * (len(L) > 4))  # fmt: skip
    return ', '.join([*out, *filter(None, [closed(s, p.material)[0]])])
