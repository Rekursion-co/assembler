"""What holds a part when no list of screws says it, the sizes that the shapes of a cell cannot show, and the welds. Read by cellsheets.py and cellpoints.py.

inputs/cell_fixings.csv sorts every fixing that stands in the cell in words only into one of three ways. A real screw or pin of the cell needs no row.
  holes    the holes are drawn in the shape of the part, the other half of the joint belongs to the line (a shelf panel, the floor)
  marked   a bought part whose holes nobody has published: put it in its place, mark, drill. The room for the hole is measured here over the whole face where the two
           touch, so it is safe wherever the maker has put the holes
  none     no screw at all: a fit, a pin, glue, a magnet, a hook, a belt. The words of the cell say which, with their sizes, and they go on the sheets of both parts
inputs/cell_sizes.csv has the sizes behind words such as "groove" or "blades", inputs/cell_welds.csv the seams. A row may name several parts with * and ?.
"""

import collections as C, fnmatch, math, re, sys

sys.dont_write_bytecode = True
import numpy as np

import cellparts as cp

N = cp.N
RIVET_NUT = {
    4: (6.0, 11.0),
    5: (7.0, 13.5),
    6: (9.0, 15.5),
    8: (11.0, 18.0),
}  # hole, length behind the sheet: common flat head steel type (assumption)
SEAM = {'EN': 88.0, 'S2': 233.0, 'C4': 233.0}  # MPa beside a seam, from welds.py
FILLER = {'EN': '5356', 'S2': 'G3Si1', 'C4': 'G3Si1'}
HOLE = {
    'thread': 'thread in the made part',
    'clear': 'through hole in the made part, the thread is in the bought part',
    'nut': 'through hole with washer and lock nut',
    'rivet nut': 'rivet nut',
}


HOLDS = {  # what has to stand in the words of a fixing without a screw
    'thread': r'thread (M\d|G\d|NPT)',
    'glue': r'glue|epoxy|retaining compound|silicone',
    'pin': r'pins? Ø?\d|Ø\d.*pin',
    'key': r'key \d+ x \d',
    'fit': r'[HNG]\d/h\d|Ø\d[\d.]* in|play',
    'clip': r'(clip|ring|wire|washer).*\d|\d.*(clip|ring|wire|washer)',
    'weight': r'weight|\bN\b',
    'magnet': r'magnets? .*\d|\d.*magnet',
    'hook': r'hook|hang|tongue|slot',
    'snap': r'snap',
    'cast': r'epoxy|resin|mm',
}


def rows(file, cell):
    return [r for r in cp.rd(f'inputs/{file}.csv') if fnmatch.fnmatchcase(cell, r['cell'])]


def only(L, a, b, what):
    M = [r for r in L if fnmatch.fnmatchcase(a, r['part']) and fnmatch.fnmatchcase(b, r['by'])]
    if len(M) > 1:
        sys.exit(f'{what}: {len(M)} rows for {a} + {b}: ' + ', '.join(f"{r['part']} + {r['by']}" for r in M))
    return M[0] if M else None


def face(a, b, most=1.0):
    """The largest flat place where two parts lie on each other: axis, which way it is from the face into b, height, from and to."""
    best = None
    for e in a.add:
        for f in b.add:
            for k in range(3):
                i, j = [v for v in range(3) if v != k]
                lo, hi = np.maximum(e.min, f.min), np.minimum(e.max, f.max)
                area = max(0, hi[i] - lo[i]) * max(0, hi[j] - lo[j])
                for w, gap, x in ((1, f.min[k] - e.max[k], f.min[k]), (-1, e.min[k] - f.max[k], f.max[k])):
                    if abs(gap) <= most and area > 1 and (best is None or area > best[0]):
                        best = area, k, w, float(x), lo.copy(), hi.copy()
    return best and best[1:]


def room(cell, a, b):
    """Metal of b behind the face that a lies on, over the whole face, and what stands behind that metal."""
    F = face(a, b)
    if F is None:
        return None
    k, w, x, lo, hi = F
    i, j = [v for v in range(3) if v != k]
    step = max(1.0, math.sqrt((hi[i] - lo[i]) * (hi[j] - lo[j]) / 900))
    deep, ends = [], []
    for u in np.arange(lo[i] + 0.5, hi[i], step):
        for v in np.arange(lo[j] + 0.5, hi[j], step):
            p = np.zeros(3)
            p[i], p[j], p[k] = u, v, x - w * 0.3
            if not a.has(p)[0]:
                p[k] = x - w * 1.3
                if not a.has(p)[0]:
                    continue
            run = next((s for s in b.spans(p, k) if (abs(s[0] - x) if w > 0 else abs(s[1] - x)) < 0.6), None)
            if run is None:
                continue
            deep.append(run[1] - run[0])
            p[k] = run[1] if w > 0 else run[0]
            ends.append(p)
    if not deep:
        return None
    P = np.concatenate([np.array(ends) + np.eye(3)[k] * w * t for t in (0.5, 2.0, 4.0)])
    behind = [
        m.name for m in cell.parts if m is not b and np.all((m.lo < P.max(0)) & (m.hi > P.min(0))) and m.has(P).any()
    ]
    # other holes of this part that the workshop has to keep away from
    inside = [
        h
        for h in b.holes
        if h.kind != 'head' and h.k == k and lo[i] - 3 < h.c[i] < hi[i] + 3 and lo[j] - 3 < h.c[j] < hi[j] + 3
    ]
    return dict(k=k, w=w, x=x, lo=lo, hi=hi, least=float(min(deep)), most=float(max(deep)), behind=behind, holes=inside)


class Fixings:
    def __init__(s, cell):
        s.cell, s.of, s.marked, s.bad = cell, {}, [], []
        s.sizes = rows('cell_sizes', cell.name)
        L = rows('cell_fixings', cell.name)
        used = set()
        for h in cell.held:
            r = only(L, h['part'], h['by'], 'inputs/cell_fixings.csv')
            if r is None:
                continue
            used.add(id(r))
            s.of[h['part'], h['by']] = r
            if r['way'] == 'marked':
                s.mark(h, r)
            elif r['way'] == 'holes':
                s.drawn(h, r)
            elif r['way'] == 'none':
                if not re.search(HOLDS[r['hole']], h['how']):
                    s.bad.append(dict(kind='fixing only in words', parts=[h['part'], h['by']], what=f'"{h["how"]}" does not say with which {r["hole"]} it holds', do='Name the size, the fit or the glue in the cell', weight=2, count=1, place=''))  # fmt: skip
            else:
                sys.exit(f"inputs/cell_fixings.csv: way {r['way']} is unknown")
        lost = [f"{r['part']} + {r['by']}" for r in L if id(r) not in used and r['cell'] == cell.name]
        if lost:
            sys.exit('inputs/cell_fixings.csv, rows that fit no fixing any more: ' + ', '.join(lost))
        s.welds = welds(cell)

    def fail(s, a, b, what, do):
        s.bad.append(dict(kind='marked hole has no room', parts=[a, b], what=what, do=do, weight=1, count=1, place=''))

    def drawn(s, h, r):
        """The part must have so many holes of this width as the row says."""
        p, M = s.cell.by[h['part']], int(r['screw'][1:])
        n = sum(1 for q in p.bores if abs(q.d - cp.CLEAR[M]) < 0.02)
        if n < int(r['count']):
            s.bad.append(dict(kind='fixing only in words', parts=[p.name, h['by']], what=f"{n} holes Ø{N(cp.CLEAR[M])} are drawn, {r['count']} are needed", do='Draw them in the cell', weight=2, count=1, place=''))  # fmt: skip
        if r['hole'] == 'rivet nut':
            d, behind = RIVET_NUT[M]
            s.marked.append(dict(part=p.name, holes_in=r['into'], marked_from=p.name, count=int(r['count']), screw=r['screw'], hole='rivet nut', drill=d, thread='', deep='through', free=r['free'], behind=r['behind'], nm=cp.torque(M, 'EN'), measure=r['measure'], after=p.name))  # fmt: skip
            if float(r['free']) < behind:
                s.fail(p.name, h['by'], f"a rivet nut {r['screw']} needs {N(behind)} mm behind the sheet, {r['free']} are free", 'Take a smaller one')  # fmt: skip
        elif r['hole'] == 'anchor':
            s.marked.append(dict(part=p.name, holes_in=r['into'], marked_from=p.name, count=int(r['count']), screw=r['screw'], hole='anchor', drill=float(M), thread='', deep=r['free'], free=r['free'], behind=r['behind'], nm='', measure=r['measure'], after=p.name))  # fmt: skip

    def mark(s, h, r):
        a, b = s.cell.by[h['part']], s.cell.by.get(h['by'])
        if a.bought == b.bought and not r['holes_in']:
            sys.exit(f"inputs/cell_fixings.csv: {a.name} + {b.name}: one part has to be bought and the other made")
        bought, made = (a, b) if a.bought else (b, a)
        if r['holes_in']:  # a bought box can be drilled as well
            made = s.cell.by[a.name if fnmatch.fnmatchcase(a.name, r['holes_in']) else b.name]
            bought = b if made is a else a
        M = int(r['screw'][1:])
        q = room(s.cell, bought, made)
        if q is None:
            s.fail(a.name, b.name, 'the two do not lie on each other, so no hole can be marked', 'Move them together')
            return
        least = (1.0 if re.match(r'[SC]\d', made.material) else 1.35) * M
        need = math.ceil(2 * least) / 2
        wall, stop = q['least'], [n for n in q['behind'] if n != bought.name]
        out = dict(part=bought.name, holes_in=made.name, marked_from=bought.name, count=int(r['count']), screw=r['screw'], hole=r['hole'], free=N(wall), nm=cp.torque(M, made.material), measure=r['measure'], after=a.name, room=q)  # fmt: skip
        hit = [n for n in stop if re.search(r'bearing|rail |block |ball screw|spindle', s.cell.by[n].material)]
        if r['hole'] == 'thread':
            deep = need + 1 + cp.LEAD[M]  # the thread is one mm longer than the screw needs it
            if wall >= deep + 1:
                out.update(drill=cp.DRILL[M], thread=N(need + 1), deep=N(deep), behind='metal')
            elif wall >= least - 0.01:
                out.update(drill=cp.DRILL[M], thread='through', deep='through', behind=r['behind'])
            else:
                s.fail(a.name, b.name, f"{r['screw']} needs {N(least)} mm of thread, the wall behind has {N(wall)} mm at its thinnest place", 'Take a nut or a rivet nut, or make the wall thicker')  # fmt: skip
                return
        else:
            out.update(drill=RIVET_NUT[M][0] if r['hole'] == 'rivet nut' else cp.CLEAR[M], thread='', deep='through', behind=r['behind'])  # fmt: skip
        if out['deep'] == 'through' and not r['behind']:
            s.fail(a.name, b.name, f"the hole comes out behind a wall of {N(wall)} mm" + (f", at {' and '.join(stop[:3])}" if stop else ''), 'Say in inputs/cell_fixings.csv what is behind it and why that does no harm')  # fmt: skip
        if out['deep'] == 'through' and hit:
            s.fail(a.name, b.name, f"the hole comes out at {' and '.join(hit[:3])}", 'Take a blind hole')
        s.marked.append(out)

    def text(s, p):
        """Lines for the sheet of a part."""
        out = []
        for i, r in enumerate(s.marked, 1):
            if r['holes_in'] == p.name:
                t = f"{r['count']} holes {r['screw']} marked from {r['part']}: "
                t += {'thread': f"drill {N(r['drill'])}, " + ('through' if r['deep'] == 'through' else f"{r['deep']} deep, thread {r['thread']}"), 'clear': f"Ø{N(r['drill'])} through", 'nut': f"Ø{N(r['drill'])} through, lock nut", 'rivet nut': f"Ø{N(r['drill'])} through, rivet nut"}[r['hole']]  # fmt: skip
                out.append(t + f' (marked.csv, line {i})')
        for r in s.sizes:
            if fnmatch.fnmatchcase(p.name, r['part']):
                out.append(r['sizes'])
        for i, r in enumerate(s.welds, 1):
            if p.name in (r['part_a'], r['part_b']):
                o = r['part_b'] if r['part_a'] == p.name else r['part_a']
                out.append(f"Weld to {o}: {r['seam']} a{r['throat_mm']}, {r['where']} (welds.csv, line {i})" + (f". Leave 2 mm on: {r['mill_after']}" if r['mill_after'] and r['mill_part'] == p.name else ''))  # fmt: skip
        return out

    def said(s, p, words):
        """Does a row give the sizes behind these words?"""
        return any(fnmatch.fnmatchcase(p.name, r['part']) and r['words'] in words for r in s.sizes)

    def table(s, steps, R):
        """marked.csv. The step is the one that puts the bought part in its place."""
        at = {R.P[q].name: i for i, t in enumerate(steps, 1) for q in t['parts']}
        out = []
        for i, r in enumerate(s.marked, 1):
            o, q = s.cell.by.get(r['holes_in']), r.get('room')
            near = ''
            if q:
                O = o.org
                near = '; '.join(f"{'xyz'[v]} {N(q['lo'][v] - O[v])} to {N(q['hi'][v] - O[v])}" for v in range(3) if v != q['k'])  # fmt: skip
            out.append(
                dict(
                    no=i, step=at.get(r['after'], ''), marked_from=r['marked_from'], bought='yes' if r['marked_from'] in s.cell.by and s.cell.by[r['marked_from']].bought else 'no', holes_in=r['holes_in'], how_many=r['count'],
                    screw=r['screw'], hole=r['hole'], drill_mm=N(float(r['drill'])), hole_deep_mm=r['deep'], thread_mm=r['thread'], free_behind_mm=r['free'], behind=r['behind'], torque_Nm='ask' if r['nm'] is None else r['nm'],
                    face=f"across {'xyz'[q['k']]} at {N(q['x'] - o.org[q['k']])}" if q else '', area=near, holes_already_there=len(q['holes']) if q else '', measure_after=r['measure'],
                )
            )  # fmt: skip
        return out


def seam(a, b, sides):
    """Length of a fillet between two parts that touch: all round the face, along its two long sides, or along one of them."""
    F = face(a, b, 0.6)
    if F is None:
        return None
    k, w, x, lo, hi = F
    s = sorted(float(hi[v] - lo[v]) for v in range(3) if v != k)
    return {'all round': 2 * sum(s), 'both long sides': 2 * s[1], 'one long side': s[1]}[sides]


def welds(cell):
    """One line for each seam of the cell. The pairs come from the cell itself, how they are welded from inputs/cell_welds.csv."""
    L, out = rows('cell_welds', cell.name), []
    for h in cell.held:
        if not re.search('weld(?!ed nut)', h['how']) or h['by'] not in cell.by:
            continue
        r = only(L, h['part'], h['by'], 'inputs/cell_welds.csv')
        if r is None:
            continue
        a, b = cell.by[h['part']], cell.by[h['by']]
        long = seam(a, b, r['sides'])
        if long is None:
            sys.exit(f'{a.name} is welded to {b.name}, but the two do not touch')
        share = float(r['share'] or 1)  # broken seams: this part of the length
        wall = min(float(min(q.size)) for p in (a, b) for q in p.add if not q.rod)
        throat = float(r['throat_mm'])
        g = a.material[:2]
        out.append(
            dict(
                part_a=a.name, part_b=b.name, seam=r['seam'], throat_mm=N(throat), wall_mm=N(wall), length_mm=round(long * share), where=r['where'], filler=FILLER[g],
                holds_kN=N(round(long * share * throat * SEAM[g] / math.sqrt(3) / 2 / 1000, 1)), turn=r['turn'], against_warping=r['against_warping'], mill_part=fnmatch_one(r['mill_part'], a, b), mill_after=r['mill_after'], check=r['check'],
            )
        )  # fmt: skip
    return out


def fnmatch_one(want, a, b):
    return next((p.name for p in (a, b) if want and fnmatch.fnmatchcase(p.name, want)), '')
