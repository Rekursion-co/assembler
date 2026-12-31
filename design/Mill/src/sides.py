"""In which order the sides of a part are cut, and how much thicker its block has to be. Writes data/sides.csv.

python design/Mill/src/sides.py [LongMill] DESIGN [--check]   DESIGN: a design folder with the milling programs of the line (finding F04)
python design/Mill/src/sides.py [LongMill] --check | --test   without them: does the table fit work.csv? | small shapes with known answers

LongMill: the same for the long mill. The blocks on its strips are as high beside a blank as the bars of a pallet.

One piece of metal has up to six sides to cut, and each needs a clamping of its own. The order matters:
1. Outlines come before holes, because many holes begin on the floor of a pocket.
2. Two opposite outlines: what the first one has cut through is gone when the second one comes. So the second one leaves it out. That saves time, and it is the only way:
   the bars of a pallet hold the lowest 7 mm of a blank, and a second side has nothing below that could be cut off later.
3. The first side may need metal below the part, or its cutter would meet the bars. The block is that much thicker, and the next side takes it off first.
   outlines.py asks for 8 mm in a vice. The bars need only what this table says, often nothing.
4. A plate has only some thicknesses. A part of 18 mm comes from a plate of 20 mm, and its first clamping takes the other 2 mm off, before anything is cut from another side.
   Where the first side leaves metal below the part, it leaves these 2 mm there too. design/src/cutlist.py knows the plates, and orders the blank as thick as this table says.
What cannot be done so goes to one of the used mills: a part thinner than the bars that has to be turned over with metal on top, and a part that needs more metal along two axes.

stage: 0 a side that takes off what the plate is thicker, 1 the side with metal below it, 2 the one that takes this metal off, 3 the other outlines, 4 holes. All sides of a stage come before those of the next one, and within a stage
   any order is right, so that the planner is free. One piece lies in one place only, and a person turns it over between two sides.
after: the program that has to be done before this one. leaves: 1 if this one leaves out what the other has cut. face: mm that this program takes off first. extra: mm of metal below the part.
block: of a side that has no program of the line (_f_ in its name): x:y:z of the blank without the metal that it takes off, and t if the line would turn it.
low_long, low_short: how deep the cut goes at the sides across the short and across the long direction, in mm below the top of the part, 0 if it does not reach them.
"""

import collections
import concurrent.futures as cf
import csv
import io
import math
import pathlib
import re
import sys

import work

DESIGN = work.DESIGN
CELL = 'LongMill' if 'LongMill' in sys.argv else 'Mill'
HOME = DESIGN / CELL
sys.path[:0] = [str(DESIGN / 'src')]
import cutlist  # noqa: E402

B = {r['name']: float(r['value']) for r in work.table(work.HOME / 'inputs/pallet.csv')}
OVER = (
    B['bar_high'] + B['clear'] - B['board']
)  # so high over the underside of a blank a cutter has to stay beside a bar
HIGH = work.ROOM[2] if CELL == 'Mill' else next(float(r['value']) for r in work.table(HOME / 'inputs/process.csv') if r['name'] == 'high')  # fmt: skip
# an angle head drills the end of a long bar, and a tall base stands in a pit: no cutter faces anything off there
DRILLS = {r['program'] for r in work.table(HOME / 'data/work.csv') if r.get('stands', 'bed') != 'bed'}
SAME = 0.1  # mm by which two outlines may differ and still be the same edge
# the axes along x and along y of a program before it is turned, and their direction, as VIEW in design/src/programs.py
VIEW = {('z', 'n'): ((0, 1), (1, 1)), ('z', 'p'): ((0, 1), (1, -1)), ('y', 'n'): ((0, 1), (2, -1)), ('y', 'p'): ((0, 1), (2, 1)), ('x', 'n'): ((1, 1), (2, 1)), ('x', 'p'): ((1, 1), (2, -1))}  # fmt: skip


def shape(text):
    """(block, what is cut in each layer, depths of the layers, has the line turned the block?) of an outline program of the line."""
    import shapely.geometry as G

    block, tools = work.read(text)
    keep, ends, stock = work.layers(tools, block)
    return (
        block,
        [stock.difference(k) for k in keep] or [G.Polygon()],
        ends or [0.0],
        work.is_turned(text),
    )


def mirrored(g, block, turned):
    """An area of the opposite side as this side sees it: both programs run along the same edges, and one of them backwards."""
    from shapely import affinity

    return affinity.affine_transform(g, [-1, 0, 0, 1, block[0], 0] if turned else [1, 0, 0, -1, 0, block[1]])


def left_over(first, second):
    """What the second side still has to cut in each of its layers. An area that the first side has cut through as a whole is left out, any other one stays as it is."""
    import shapely
    import shapely.geometry as G

    block, cuts, ends, turned = second
    done = [mirrored(c, block, turned) for c in first[1]]
    out = []
    for i, (c, d) in enumerate(zip(cuts, ends)):
        need = (
            block[2] - (ends[i - 1] if i else 0.0) - 0.05
        )  # so deep the first side must have come to have cut all of this layer
        gone = next((g for g, e in zip(done, first[2]) if e >= need), G.Polygon()).buffer(SAME)
        parts = [g for g in getattr(c, 'geoms', [c]) if g.geom_type == 'Polygon']
        parts = [g for g in parts if not g.difference(gone).buffer(-SAME).is_empty]
        out.append(shapely.union_all(parts) if parts else G.Polygon())
    return out


def rest(first, block, second, text):
    """The layers of a second side without what the first one has cut through, in the form of work.layers(). first: what work.read() gives for the program of the first side."""
    keep, ends, stock = work.layers(first[1], first[0])
    a = first[0], [stock.difference(k) for k in keep], ends
    keep, ends, stock = second
    cuts = left_over(a, (block, [stock.difference(k) for k in keep], ends, work.is_turned(text)))
    return [stock.difference(c) if not c.is_empty else stock for c in cuts], ends, stock


def mirrored_map(deep, text):
    """The map of depths of the first side as the second one sees it."""
    return deep[::-1] if work.is_turned(text) else deep[:, ::-1]


def lows(cuts, ends, block):
    """How deep the cut goes where it reaches the sides along x, and those along y."""
    out = [0.0, 0.0]
    for c, d in zip(cuts, ends):
        if not c.is_empty:
            x0, y0, x1, y1 = c.bounds
            out[0] = max(out[0], d * (y0 < 0.05 or y1 > block[1] - 0.05))
            out[1] = max(out[1], d * (x0 < 0.05 or x1 > block[0] - 0.05))
    return out


def extra(low, high):
    """mm of metal below the part, so that the cutter stays above the bars: they stand along the long sides, or along the short ones where the blank is small enough to turn."""
    return [max(0, math.ceil(OVER - (high - d) - 1e-6)) if d else 0 for d in low]


def volume(cuts, ends):
    return sum(c.area * (d - (ends[i - 1] if i else 0.0)) for i, (c, d) in enumerate(zip(cuts, ends)))


def more(low, block):
    """The extra metal with the better way to lie. Turned, the short side has to be long enough for a jaw."""
    e = extra(low, block[2])
    can_turn = max(block[:2]) <= 200 and min(block[:2]) >= 14
    return min(e) if can_turn else e[0]


def pair(a, b):
    """Which of two opposite outlines comes first: (first, second, extra of the first, what the second leaves)."""
    best = None
    for first, second in ((a, b), (b, a)):
        rest = left_over(first, second)
        e2 = more(lows(rest, second[2], second[0]), second[0])
        e1 = more(lows(first[1], first[2], first[0]), first[0])
        key = e2 > 0, e1, volume(rest, second[2])
        if best is None or key < best[0]:
            best = key, first is a, e1, e2, volume(rest, second[2])
    return best[1:]


def on_top(text):
    """Does every hole of this program begin on the raw face, and not on the floor of a step?"""
    block, tools = work.read(text)
    steps, *_ = work.drilling(tools, 'steel' if work.steel(tools) else 'soft', block)
    return bool(steps) and all(q['start'] < 0.3 for q in steps)


def sides(job):
    """Rows of one part. programs: {(axis, + or -, kind): (program, text or None)}, plates: thicknesses that one can buy, or nothing for a round bar. why: words if the cell cannot hold such a blank."""
    part, P, plates, why = job
    out, dims, first_of = {}, {}, {}
    for (k, s, _), (name, text) in P.items():
        b = work.read(text)[0]
        a, d = b[1::-1] if work.is_turned(text) else b[:2]
        for i, v in ((VIEW[k, s][0][0], a), (VIEW[k, s][1][0], d), ('xyz'.index(k), b[2])):
            dims.setdefault('xyz'[i], v)
    for (k, s, kind), (name, _) in P.items():
        out[name] = dict(program=name, part=part, stage=4 if kind == 'h' else 3, after='', leaves=0, face=0, extra=0, block='', low_long='', low_short='', where='')  # fmt: skip
    thick = []
    for k in 'xyz':
        side = {s: P.get((k, s, 'o')) for s in 'pn'}
        cut = {s: shape(q[1]) for s, q in side.items() if q}
        if not cut:
            continue
        if len(cut) == 2:
            a_first, e, e2, _ = pair(cut['p'], cut['n'])
            first, second = ('p', 'n') if a_first else ('n', 'p')
            if e2:
                why = why or 'both sides reach below the bars'
            q = out[side[second][0]]
            q.update(after=side[first][0], leaves=1)
        else:
            first = next(iter(cut))
            second = 'n' if first == 'p' else 'p'
            e = more(lows(*cut[first][1:3], cut[first][0]), cut[first][0])
        first_of[k] = side[first][0]
        for s in cut:
            c = cut[s]
            rest = left_over(cut[first], c) if s == second else c[1]
            low = lows(rest, c[2], c[0])
            out[side[s][0]].update(low_long=f'{low[0]:g}', low_short=f'{low[1]:g}')
        if not e:
            continue
        high = cut[first][0][2]
        out[side[first][0]]['extra'] = e
        thick.append(k)
        if high + e > HIGH:
            why = why or 'too high with the metal that the bars need'
        if high < OVER:
            why = why or 'too thin to be turned over'
        face = side.get(second) if second in cut else P.get((k, second, 'h'))
        if face and face[0] in DRILLS:
            face = None
        # holes come after all outlines. So a side with holes can only do it if no other outline waits, or if all its holes begin on the face
        if face and second not in cut and any(kind == 'o' and k_ != k for k_, _, kind in P) and not on_top(face[1]):
            face = None
        if face:
            out[face[0]].update(face=e, after=side[first][0])
        else:  # a clamping of its own
            q = own(part, side[first][0], k, second, dims, e, side[first][0])
            out[q['program']] = q
    if len(thick) > 1:
        why = why or 'needs more metal along two axes'
    for r in out.values():
        r['stage'] = 1 if r['extra'] else 2 if r['face'] else r['stage']
    if plates and not why:
        why = plate(part, P, out, dims, first_of, plates)
    for r in out.values():
        r['where'] = why
    return list(out.values())


def own(part, name, k, s, dims, face, after=''):
    """A side that no program of the line has: it only takes metal off. name: of another program of this part. dims: mm along each axis of what is left then."""
    (a, _), (b, _) = VIEW[k, s]
    x, y = dims['xyz'[a]], dims['xyz'[b]]
    m = (
        re.sub(r'(_[oh])?_[xyz][pn]\.nc$', '', name)
        if '_h_' in name or '_o_' in name
        else f"{name.rsplit('/', 1)[0]}/{part}"
    )
    return dict(program=f'{m}_f_{k}{s}.nc', part=part, stage=2, after=after, leaves=0, face=face, extra=0, block=f'{max(x, y):g}:{min(x, y):g}:{dims[k]:g}' + ':t' * (y > x), low_long='', low_short='', where='')  # fmt: skip


def plate(part, P, out, dims, first_of, plates):
    """Finds who takes off what the plate is thicker than the block, and writes it into the rows of this part. Words if nobody can."""
    at = lambda n: re.search(r'_([xyz])[pn]\.nc$', n)[1]  # noqa: E731
    more = {at(n): r['extra'] for n, r in out.items() if r['extra']}
    size = {k: v + more.get(k, 0) for k, v in dims.items()}
    k = min(size, key=lambda k: (round(size[k], 1), k not in more, k not in first_of, all(q[0] != k for q in P)))
    have = cutlist.up(size[k], plates)
    rest = round((have or size[k]) - size[k], 2)
    if rest <= 0.02:
        return ''
    if size[k] + rest > HIGH:
        return 'too high with the metal that the bars need'
    if k in more:  # so much more stays below, and the next side finds it there
        for n, r in out.items():
            if at(n) == k and r['extra']:
                r['extra'] = round(r['extra'] + rest, 2)
            elif at(n) == k and r['face']:
                r['face'] = round(r['face'] + rest, 2)
        return ''
    side = None
    if not more:  # else the blank is larger than this side thinks
        side = first_of.get(k)
        if not side:
            holes = [q for (a, _, kind), q in P.items() if a == k and kind == 'h' and q[0] not in DRILLS]
            side = next((n for n, text in holes if on_top(text) or not first_of), None)
    if side:
        out[side].update(face=rest, stage=0)
        return ''
    s = 'n' if (k, 'p', 'h') in P else 'p'
    q = own(part, next(iter(P.values()))[0], k, s, size | {k: dims[k]}, rest)
    out[q['program']] = q | dict(stage=0)
    return ''


def parts(folder=None):
    """{part: {(axis, side, kind): (program, text)}} of what the cell cuts. The outline of a machine part comes from Outlines and its holes from Programs, and it is one piece of metal."""
    out = collections.defaultdict(dict)
    for r in work.table(HOME / 'data/work.csv'):
        if m := re.search(r'_o_([xyz])([pn])\.nc$', r['program']):
            kind = 'o'
        elif m := re.search(r'_(?:h_)?([xyz])([pn])\.nc$', r['program']):
            kind = 'h'
        else:
            continue  # a jig that is drilled on a table of its own
        # a side that has nothing left to cut has this from the table of the last run, and it may be another one now
        if float(r['seconds']) == 0 and r['hand'] != work.DONE or r['hand'] == 'too big' or '_f_' in r['program']:
            continue
        text = (folder / r['program']).read_text(encoding='ascii', errors='replace') if folder else None
        out[r['part']][m[1], m[2], kind] = r['program'], text
    return out


def table(L):
    s = io.StringIO()
    w = csv.DictWriter(s, list(L[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(L)
    return s.getvalue()


def wrong(rows, plan):
    """What is wrong with the table, seen without the programs. plan: rows of data/work.csv."""
    out, by, plates, odd = [], collections.defaultdict(list), cutlist.plates(), cutlist.no_blocks()
    for r in rows:
        by[r['part']].append(r)
    size = {r['program']: r for r in plan if float(r['seconds']) > 0 and r['hand'] != 'too big'}
    done = {r['program'] for r in plan if r['hand'] == work.DONE}
    lost = {r['part'] for r in plan if r['hand'] == 'no cutter reaches it'}  # these parts leave the cell anyway
    side = re.compile(
        r'_(?:([ohf])_)?([xyz])([pn])\.nc$'
    )  # a program with holes for a machine part has no letter for its kind
    have = {r['program'] for r in rows}
    for n in size:
        if side.search(n) and n not in have:
            out.append(f'{n} is not in the table')
    for part, R in by.items():
        if CELL == 'Mill' and part in odd and not R[0]['where']:
            out.append(f'{part}: {odd[part]}, and no clamp of a pallet holds it')
        if R[0]['where'] or part in lost:
            continue
        at = {r['program']: r for r in R}
        below = {}  # axis -> mm that still stand there, and on which side they are
        for r in sorted(R, key=lambda r: int(r['stage'])):
            n, e, face, stage = r['program'], float(r['extra']), float(r['face']), int(r['stage'])
            m = side.search(n)
            axis = m[2] if m else ''
            if stage != (1 if e else 0 if face and not r['after'] else 2 if face else 3 if m and m[1] == 'o' else 4):
                out.append(f'{n} comes at stage {stage}')
            if n not in size:
                if n not in done:
                    out.append(f'{n} is not in work.csv')
                continue
            if r['after'] and (r['after'] not in at or int(at[r['after']]['stage']) > stage):
                out.append(f"{n} comes before {r['after']}, which it needs")
            if e:
                if below:
                    out.append(f'{n}: metal below the part along two axes')
                below[axis] = e, m[3]
            elif stage == 0:
                pass  # the plate was thicker, and the look at the blanks below says whether it fits
            elif face:
                want = below.pop(axis, (0, ''))
                if want[0] != face or want[1] == m[3]:
                    out.append(f'{n} takes {face:g} mm off, and there are {want[0]:g} on this side')
            elif below:
                out.append(f'{n} is cut while metal still stands that nobody has taken off')
            w = size[n]
            if float(w['face'] or 0) != face or float(w['extra'] or 0) != e:
                out.append(
                    f"{n}: work.csv has {w['extra']} mm below and {w['face']} to take off, not {e:g} and {face:g}"
                )
            if r['low_long'] != '' and not face:
                high = float(w['z'])
                if all(d and high - d < OVER - 0.05 for d in (float(r['low_long']), float(r['low_short']))):
                    out.append(f'{n}: the cutter comes down to the bars on all sides')
        for axis, (e, _) in below.items():
            out.append(f'{part}: {e:g} mm along {axis} stay for ever')
        have = plates.get(part) or plates.get(part.split('_')[0])
        first = next(
            (size[r['program']] for r in sorted(R, key=lambda r: int(r['stage'])) if r['program'] in size), None
        )
        if have and first:
            # the plate lies along the thinnest direction, of the part or of its blank with what the first clamping takes off or leaves below
            dims = [(float(first[k]), float(first[k])) for k in 'xy'] + [(float(first['z']) - float(first['face'] or 0) - float(first['extra'] or 0), float(first['z']))]  # fmt: skip
            thin = [v for w, v in dims if w <= min(d[0] for d in dims) + 0.05 or v == min(d[1] for d in dims)]
            if all(abs((cutlist.up(v, have) or v) - v) > 0.03 for v in thin):
                out.append(
                    f"{part}: its blank is {thin[0]:g} mm thick at the first clamping, and there is no such plate"
                )
    return out


def small():
    """Two outlines of one block with known answers. Each is written as the line writes it."""
    import shapely.geometry as G

    Z = 20.0
    step = lambda x0, x1, d: ((60.0, 40.0, Z), [G.box(x0, 0, x1, 40)], [d], False)
    out = []
    a, b = step(0, 10, Z + 0.3), step(0, 10, Z + 0.3)
    first, e, e2, vol = pair(a, b)
    out.append(('the same cut from both sides is made once', e == 9 and e2 == 0 and vol == 0))
    a, b = step(0, 10, 15.0), step(50, 60, 5.0)
    first, e, e2, vol = pair(a, b)
    out.append(('the deeper one of two steps comes first', first and e == 3 and e2 == 0 and vol == 10 * 40 * 5.0))
    a, b = step(0, 10, Z + 0.3), step(0, 60, 2.0)
    first, e, e2, vol = pair(a, b)
    out.append(('a shallow cut over the whole face stays', first and e == 9 and vol == 60 * 40 * 2.0))
    a = ((60.0, 40.0, Z), [G.Polygon([(0, 0), (10, 0), (10, 30), (0, 30)])], [Z + 0.3], False)
    b = ((60.0, 40.0, Z), [G.box(0, 10, 10, 40)], [Z + 0.3], False)
    out.append(('the other side runs backwards along y', left_over(a, b)[0].is_empty))
    b = ((60.0, 40.0, Z), [G.box(0, 0, 10, 30)], [Z + 0.3], False)
    out.append(('and what is not covered as a whole stays', left_over(a, b)[0].area == 300.0))
    return out


def test():
    import copy

    rows, plan = work.table(HOME / 'data/sides.csv'), work.table(HOME / 'data/work.csv')
    none, seen = wrong(rows, plan), []
    print(f'sides.py: {len(none)} mistakes without a planted one', *none[:4], sep='\n  ')
    for what, ok in small():
        seen.append(ok)
        print(f"  {'yes' if ok else 'NO '} {what}")
    good = [r for r in rows if not r['where']]
    thick = next(r['program'] for r in good if float(r['extra']))
    face = next(r['program'] for r in good if r['stage'] == '2')
    late = next(r['program'] for r in good if r['leaves'] == '1')
    plate_ = next(r['program'] for r in good if r['stage'] == '0' and '_o_' in r['program'])

    def at(L, n):
        return next(r for r in L if r['program'] == n)

    for what, change in {
        'nobody takes the rest off': lambda R, W: at(R, face).update(face='0'),
        'the rest is taken off from the wrong side': lambda R, W: at(R, face).update(program=at(R, face)['after']),
        'holes before the outline': lambda R, W: at(R, late).update(stage='4'),
        'a second side whose first one is another part': lambda R, W: at(R, late).update(
            after='Outlines/other_o_zp.nc'
        ),
        'the raw side comes first': lambda R, W: at(R, face).update(stage='1'),
        'a program thinks that the blank is as thick as the part': lambda R, W: at(W, thick).update(extra='0'),
        'a program does not know that it has to take metal off': lambda R, W: at(W, face).update(face='0'),
        'a new program': lambda R, W: W.append(dict(at(W, thick), program='Outlines/other_o_zp.nc')),
        'a side that is not planned': lambda R, W: W.remove(at(W, late)),
        'nobody knows that the plate is thicker': lambda R, W: (
            at(W, plate_).update(face='0', z=f"{float(at(W, plate_)['z']) - float(at(R, plate_)['face']):g}"),
            at(R, plate_).update(face='0', stage='3'),
        ),
        'a blank that is too thin for the bars': lambda R, W: at(W, thick).update(z='3'),
        **(
            {
                'a round bar between flat clamps': lambda R, W: next(r for r in R if 'round' in r['where']).update(
                    where=''
                )
            }
            if CELL == 'Mill'
            else {}
        ),
    }.items():
        L = copy.deepcopy((rows, plan))
        change(*L)
        got = wrong(*L)
        seen.append(len(got) > len(none))
        print(
            f"  {'yes' if seen[-1] else 'NO '} {what}: {next((q for q in got if q not in none), 'nobody noticed it')}"
        )
    print(f'sides.py: {sum(seen)} of {len(seen)} right')
    return bool(none) or not all(seen)


def main():
    path = HOME / 'data/sides.csv'
    where = [a for a in sys.argv[1:] if not a.startswith('--') and a != 'LongMill']
    if '--test' in sys.argv:
        return test()
    if not where:
        if '--check' not in sys.argv:
            return print(__doc__)
        bad = wrong(work.table(path), work.table(HOME / 'data/work.csv'))
        print(f'sides.py: {len(bad)} mistakes', *bad[:8], sep='\n  ')
        return bool(bad)
    if where:
        P, thick = parts(pathlib.Path(where[0])), cutlist.plates()
        odd = cutlist.no_blocks() if CELL == 'Mill' else {}  # a tall welded base stands in the pit of the long mill
        with cf.ProcessPoolExecutor(int(work.os.environ.get('WORKERS', 4))) as ex:
            rows = [
                r
                for L in ex.map(
                    sides,
                    [(k, v, thick.get(k) or thick.get(k.split('_')[0]), odd.get(k, '')) for k, v in sorted(P.items())],
                    chunksize=8,
                )
                for r in L
            ]
        rows.sort(key=lambda r: (r['part'], r['stage'], r['program']))
        old = not path.exists() or path.read_text(encoding='utf-8') != table(rows)
        if '--check' not in sys.argv:
            path.write_text(table(rows), encoding='utf-8', newline='')
        n = collections.Counter()
        for r in rows:
            n['sides that need metal below'] += r['extra'] > 0
            n['of them faced off by the next side'] += r['face'] > 0 and r['stage'] == 2 and '_f_' not in r['program']
            n['faced off in a clamping of their own'] += r['stage'] == 2 and '_f_' in r['program']
            n['sides that take off what the plate is thicker'] += r['stage'] == 0 and '_f_' not in r['program']
            n['the same in a clamping of their own'] += r['stage'] == 0 and '_f_' in r['program']
            n['second sides that leave out what is gone'] += r['leaves']
        for why, k in collections.Counter(q['where'] for q in {r['part']: r for r in rows}.values()).items():
            n[f"parts {why or 'for the cell'}"] = k
        print(f'sides.py: {len(rows)} sides of {len(P)} parts', *(f'{v} {k}' for k, v in n.items()), sep='\n  ')
        return old and '--check' in sys.argv


if __name__ == '__main__':
    sys.exit(main())
