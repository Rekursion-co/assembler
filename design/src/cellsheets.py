"""Everything a workshop needs to make and put together the cells Motors, Mill, Lathe and Gauge. Made from their tables, written into design/<cell>/build.

    python cellsheets.py            all cells, our own linear unit and the pallets of the mill
    python cellsheets.py Lathe      one cell
    python cellsheets.py --check    says which saved files are old. Needs no FreeCAD: the drawings carry a fingerprint of what they were made from

drawings.pdf    one sheet for each made part, equal parts share one. Drawn like the sheets of the brackets, with the same code (sheets.py)
holes.csv       every hole, thread and bore          cut_list.csv    raw stock, who makes it, mass to buy
sequence.csv    order of assembly                     inspection.csv  sizes that matter, limits and tool
marked.csv      holes that are marked from a bought part, with the room for the drill          welds.csv       every seam
patterns.csv    every place of the rows of equal holes, pockets and grooves that share one line on a sheet (cellpattern.py)
open_points.csv what cannot be made or fastened as drawn, with a proposal
README.md       what is there and in which order to use it

cellparts.py finds holes and fits, cellorder.py the order, cellpoints.py the open points, cellsolid.py builds the solids in FreeCAD. cellsheetcheck.py reads the finished files
back and compares them with the tables. It shares no code with these. Nothing here depends on the name or number of a part: run it again when a cell has changed.
"""

import collections as C, concurrent.futures as cf, csv, fnmatch, hashlib, io, json, math, os, pathlib, re, subprocess, sys, tempfile

sys.dont_write_bytecode = True
import numpy as np

import cellfix, cellfold, cellmakers as mk, cellorder as co, cellparts as cp, cellpattern, cellpoints as pt, cutlist as cl, fits, inspection as ins, sheets

H = cp.H
N = cp.N
WORKERS = int(os.environ.get('SHEET_WORKERS', '3'))
GRADE = {'EN AW-6082': 'EN AW-6082-T6', 'EN AW-5754': 'EN AW-5754-H22', 'S275': 'S275JR', 'C45': 'C45 bright', 'brass': 'brass CW614N', 'PETG': 'PETG', 'mineral': 'mineral casting', 'GPO-3': 'GPO-3 glass laminate', 'plywood': 'plywood, film faced'}  # fmt: skip
# brass comes in the thicknesses of steel
FAMILY = {'EN': 'aluminium', 'S2': 'steel', 'C4': 'steel', 'br': 'steel', 'plyw': 'wood'}
WAY = {(0, 1): '+x', (0, -1): '-x', (1, 1): '+y', (1, -1): '-y', (2, 1): '+z', (2, -1): '-z'}
KIND = {'head': 'counterbore', 'clear': 'clearance', 'thread': 'thread', 'bore': 'bore'}


def limit(text, file, words):
    """Sizes that a machine of the line can take, out of the tables of the plan."""
    for r in csv.DictReader(open(H.parent / 'planning' / file, encoding='utf-8-sig', newline='')):
        m = re.search(words, ' '.join(v or '' for v in r.values()))
        if m:
            return [float(v) for v in m.groups()]
    sys.exit(f'planning/{file} does not say any more what the {text} takes: /{words}/')


LIMIT = dict(
    mill=limit('mill cell', 'first_line.csv', r'blanks up to (\d+) x (\d+) x (\d+) mm'),
    lathe=limit('lathe cell', 'first_line.csv', r'turned parts up to (\d+) mm thick and (\d+) mm long'),
    printer=limit('printer', 'self_build.csv', r'prints up to (\d+) x (\d+) x (\d+) mm'),
    folder=limit('sheet press', 'self_build.csv', r'folds sheets of (\d+) x (\d+) mm'),
)

# ---------------------------------------------------------------- one sheet for equal parts


def local(p):
    """The part in its own corner, with its holes: what the solid is built from."""
    L = lambda v: [round(float(x), 3) + 0.0 for x in v]
    named = {
        (h.k, *L(h.c[[v for v in range(3) if v != h.k]]), round(h.d, 3)): h.name
        for h in p.bores + p.pins
        if re.match(r'[A-Zh]\d', h.fit)
    }

    def body(q, grow):
        r, inner = q.r, q.inner
        if q.lean:
            r = next((e['name'] / 2 for e in p.leans if e['q'] is q), r)
        elif q.rod:
            o = [v for v in range(3) if v != q.k]
            r = named.get((q.k, *L(q.c[o]), round(2 * q.r, 3)), 2 * q.r) / 2
            inner = named.get((q.k, *L(q.c[o]), round(2 * q.inner, 3)), 2 * q.inner) / 2 if q.inner else 0
        return ['rod' if q.rod else 'box', L(q.lo - p.lo), L(q.hi - p.lo), round(r, 3), round(inner, 3)]

    add, cut = [body(q, 0) for q in p.add], [body(q, 1) for q in p.cut if not q.row]
    for h in p.holes:
        lo = h.c - p.lo
        hi = lo.copy()
        lo[h.k], hi[h.k] = h.a - p.lo[h.k], h.b - p.lo[h.k]
        cut.append(['rod', L(lo), L(hi), round(h.d / 2, 3), 0])
    return dict(add=add, cut=cut)


def said(fix, p):
    """What the sheet says in words, without the numbers of the other parts: two equal parts may carry two equal pumps."""
    return sorted(re.sub(r'(?<=[a-z]) \d+(?=[ :,)]|$)| line \d+', '', t) for t in fix.text(p))


def family(cell, fix):
    """Made parts in groups of equal ones: same shape, same holes, same fits, standing the same way."""
    G = C.OrderedDict()
    for p in cell.parts:
        if (
            p.bought and not p.pieces and not p.drawn
        ):  # a bought part gets a sheet only where the workshop buys it as well, or a maker works to it
            continue
        p.solid = local(p)
        fit = sorted((h.kind, h.k, h.fit, *(round(float(v), 2) for v in h.c - p.lo)) for h in p.bores + p.pins)
        fit += [(e['fit'], e['name']) for e in p.leans] + [(k, w, up) for q in p.pockets for k, w, up, *_ in q['play']]
        seat = sorted((str(m.material), k, round(float(x - p.lo[k]), 2), w) for m, k, x, w, _ in p.seats)
        key = json.dumps(
            [
                p.make,
                p.material,
                p.note,
                sorted(map(str, p.solid['add'])),
                sorted(map(str, p.solid['cut'])),
                fit,
                seat,
                said(fix, p),
                [q.rule(p.lo) for q in p.patterns],
            ]
        )
        G.setdefault(key, []).append(p)
    return list(G.values())


def solids(cells, holes=True):
    """Features and views of every solid, from FreeCAD. Kept by content, only what has changed is built again."""
    keep = pathlib.Path(tempfile.gettempdir()) / 'assembler_cell_solids'
    keep.mkdir(exist_ok=True)
    code = b''.join((H / 'src' / f).read_bytes() for f in ('cellsolid.py', 'partgeo.py'))
    out, todo = {}, {}
    for key, s in cells.items():
        f = keep / (hashlib.sha256(json.dumps(s, sort_keys=True).encode() + code).hexdigest()[:32] + '.json')
        out[key] = f
        if not f.exists():
            todo[f.stem] = s
    if todo:
        with tempfile.TemporaryDirectory() as t:
            T = pathlib.Path(t)
            (T / 'list.json').write_text(json.dumps(todo), encoding='utf-8')
            n = min(WORKERS, len(todo))
            Q = [
                subprocess.Popen(
                    [
                        sheets.FC,
                        '-B',
                        '-W',
                        'ignore',
                        str(H / 'src/cellsolid.py'),
                        str(i),
                        str(n),
                        str(T / 'list.json'),
                        str(T / f'{i}.json'),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=open(T / f'{i}.err', 'w'),
                )
                for i in range(n)
            ]
            bad = [q.wait() for q in Q]
            if any(bad):
                sys.exit('FreeCAD: ' + ' '.join((T / f'{i}.err').read_text()[-400:] for i in range(n)))
            for i in range(n):
                for k, F in json.loads((T / f'{i}.json').read_text()).items():
                    if 'error' in F:
                        sys.exit(f"a solid cannot be built: {F['error']}, {str(todo[k])[:300]}")
                    (keep / f'{k}.json').write_text(json.dumps(F))
    return {k: json.loads(f.read_text()) for k, f in out.items()}


# ---------------------------------------------------------------- the lines of the table on a sheet


MANY = 60  # lines about a printed part. With more of them its shape is one that only a file can say


def size(h):
    if h.kind == 'head':
        return f'Ø{N(h.d)} for the head of {h.screw.size}, {N(h.b - h.a)} deep'
    if h.kind == 'clear':
        return f'Ø{N(h.d)} for {h.screw.size}'
    if h.kind == 'thread':
        return f'{h.screw.size}-6H, thread {N(h.thread)} long, drill {N(h.d)}'
    near = f', {h.near}' if h.near else ''
    if h.fit.startswith(cp.IN_WORDS):  # a thread of its own: the round is drawn as wide as its name
        name = h.fit[len(cp.IN_WORDS) :]
        core = f', core hole {N(cp.core(name))}' if h.kind == 'bore' else ''
        return f"Ø{N(h.d)} {cp.IN_WORDS.strip()} {name}-{'6H' if h.kind == 'bore' else '6g'}{core}{near}"
    if re.match(r'[A-Zh]\d', h.fit):
        return f'Ø{N(h.name)} {h.fit} ({fits.text(h.name, h.fit)}){near}'
    return f'Ø{N(h.d)}{h.fit}{near}'


def lines(p, F):
    """The table of the sheet: rounds as the solid has them, named after what the cell uses them for. Then pockets, then faces under rails."""
    R = sheets.rows(F, '')
    known = p.holes + p.bores + p.pins
    found = set()
    for r in R:
        if 'axis' not in r:
            continue
        k = 'xyz'.index(r['axis'])
        o = [v for v in range(3) if v != k]
        for h in known:
            c = h.c - p.org
            a, b = h.a - p.org[k], h.b - p.org[k]
            if h.k != k or min(b, r['b']) - max(a, r['a']) < min(0.15, 0.5 * (b - a)):
                continue
            d = h.name if h.kind in ('bore', 'pin') and re.match(r'[A-Zh]\d', h.fit) else h.d
            if r['kind'] == 'slot':
                if abs(d - r['d']) < 0.03 and any(math.dist(c[o], r[e]) < 0.05 for e in 'pq'):
                    found.add(id(h))
                continue
            if (
                abs(d - r.get('d', -9)) > 0.03
                or max(abs(c[v] - r['at'][v]) for v in o) > 0.03
                or (h.kind == 'pin') != r['what'].startswith('outside')
            ):
                continue
            found.add(id(h))
            if 'by' in r:
                continue
            thru = r['a'] < 0.02 and r['b'] > F['size'][k] - 0.02
            r['by'], r['what'] = h, ('outside ' if h.kind == 'pin' else '') + size(h) + (
                ', through' if thru and h.kind != 'pin' else ''
            )
            if r['kind'] in ('open hole', 'round') and h.kind != 'pin':
                r['what'] += ', open at the side'
        if 'by' not in r and r['kind'] in ('hole', 'open hole', 'outside'):
            r['what'] = (
                ('outside ' if r['kind'] == 'outside' else '')
                + f"Ø{N(r['d'])}"
                + (', open at the side' if r['kind'] == 'open hole' else '')
            )
    p.lost = [size(h) for h in known if id(h) not in found]
    bars = sum(0 < q.r < 2.5 for q in p.add)
    if p.make == 'print' and len(R) > MANY < bars:  # the blades of a fan wheel: nobody sets a printer by such lines
        keep = [r for r in R if 'by' in r and (r['by'].kind != 'pin' or r['by'].d >= 5)]
        R = keep
        for i, r in enumerate(R, 1):
            r['n'] = i
        R.append(
            dict(
                n=len(R) + 1,
                kind='free',
                what=f'{bars} small bars make its free shape: print it from its STEP file, `python design/src/partmodels.py`',
            )
        )
    for e in p.leans:
        q = next(
            (
                r
                for r in R
                if r['kind'] == 'other'
                and 'lean' not in r  # two bores may lie on one line
                and r['what'].startswith(f"bore Ø{N(e['name'])}")
                and 'leans' in r['what']
                and beside(r['what'], e['q'], p)
            ),
            None,
        )
        if q is None:
            p.lost.append(f"leaning bore Ø{N(e['name'])}")
        else:
            e['line'], q['lean'] = q['n'], e
            q['what'] = q['what'].replace(f"bore Ø{N(e['name'])}", 'bore ' + lean(e), 1)
    n = len(R)
    for q in p.pockets:
        n += 1
        a, b = q['lo'] - p.org, q['hi'] - p.org
        open_ = q['from']
        thru = [w[1] for w in open_ if w[0] == '+' and '-' + w[1] in open_]
        name = 'hollow, right through along ' + thru[0] if q.get('tube') else 'opening, right through along ' + ' and '.join(thru) if thru else 'pocket, open to ' + ' '.join(open_) if open_ else 'hollow inside'  # fmt: skip
        r = q['radius']
        corner = (
            f', corners R{N(r)} or less' if r else ', corners drilled free, a square part sits there' if r == 0 else ''
        )
        R.append(
            dict(
                n=n,
                pocket=q,
                kind='pocket',
                what=name
                + ': '
                + ', '.join(f"{'xyz'[v]} {N(a[v])} to {N(b[v])}" for v in range(3))
                + corner
                + ''.join(
                    f". {N(w)}{up} along {'xyz'[k]}, {near}" + (f' has {N(g)} play' if g > 0.06 else ' sits in it')
                    for k, w, up, near, g, *_ in q['play']
                ),
            )
        )
    S = C.defaultdict(list)
    for m, k, x, w, along in p.seats:
        S[k, round(float(x - p.org[k]), 2), along, 'rail' if m.material.startswith('rail') else 'block'].append(m)
    for (k, x, along, what), M in sorted(S.items(), key=str):
        n += 1
        tol = parallel(M[0])
        two = f', all of them level within {N3(tol)}' if len(M) > 1 and tol else ''
        R.append(
            dict(
                n=n,
                kind='seat',
                what=f"face across {'xyz'[k]} at {N(x)} under {len(M)} {M[0].material}: flat within {0.02 if what == 'rail' else 0.03}, Ra 1.6{two}",
            )
        )
    for q in p.patterns:
        n += 1
        R.append(dict(n=n, kind='pattern', what=q.rule(p.org)))
    return R


def hard_bar(p):
    """mm of the hardened bar that a part is ground from, as its note says. 0 for all others."""
    m = re.match(r'hardened bar (\d+) h6', p.note) if p.make == 'grind' else None
    return int(m[1]) if m else 0


def grade(p):
    return p.grade or ('Cf53 induction hardened, ground h6' if hard_bar(p) else GRADE.get(p.material, p.material))


def limited(cell, p, R):
    """The lines about limits that no fit gives. Each says why, so that the workshop knows which ones it must not give up."""
    for i, r in enumerate((r for r in cell.limits if r['part'] == p.name), 1):
        size = f"{r['size']} {r['upper']}/{r['lower']}" if r['size'] else f"within {r['upper']}" if r['lower'] == '0' else f"{r['upper']}/{r['lower']}"  # fmt: skip
        R.append(dict(n=len(R) + 1, kind='limit', row=r, what=f"T{i} {r['what']}: {size}. {r['why']}"))
    return R


N3 = lambda v: f'{v:.3f}'.rstrip('0').rstrip('.')
FACTS = cp.rd('inputs/cell_bought.csv')


def parallel(m):
    return next((float(f['parallel_mm']) for f in FACTS if m.material.startswith(f['item']) and f['parallel_mm']), None)


def lean(e):
    return (
        f"Ø{N(e['name'])}"
        + (f" {e['fit']} ({fits.text(e['name'], e['fit'])})" if e['fit'] else '')
        + (f", {e['near']}" if e['near'] else '')
    )


def beside(what, q, p):
    """Is this the bore of the line? Its middle has to lie on the axis of the shape."""
    a, b = (np.array([float(v) for v in t.split(',')]) for t in re.findall(r'\(([-\d., ]+)\)', what)[-2:])
    m = (a + b) / 2 - (q.lo - p.org)
    return np.linalg.norm(np.cross(m, q.d)) < 0.05 and 0 < m @ q.d < q.long


def describe(cell, Q, F, fix):
    p = Q[0]
    ties = C.OrderedDict()
    for by, how, down in cell.ties[p.name]:
        ties.setdefault((down, how), []).append(by)
    ties = [
        ('on ' if down else 'carries ')
        + ', '.join(L[:6])
        + (f' and {len(L) - 6} more' if len(L) > 6 else '')
        + f': {how}'
        for (down, how), L in ties.items()
    ]
    kg = (
        p.listed_kg if p.bought else (F['volume'] - sum(q.volume() for q in p.patterns)) * cp.DENSITY[p.material] * 1e-6
    )
    text = [f"Mass {kg:.3g} kg.", p.note[:1].upper() + p.note[1:].rstrip('.') + '.' if p.note else '']
    if ties:
        text.append('Without screws: ' + '; '.join(ties) + '.')
    if p.make == 'sheet' and not p.bought and (how := mk.folded(p, u := unfold(p))):
        text.append(f"Cut from sheet of {N(u.t)} mm, {how}. The flat sizes still have to be corrected for the bend radius. All other sizes here are outside sizes, inner radius {N(u.t)} to {N(2 * u.t)}. Holes nearer than {N(4 * u.t)} to a fold are drilled after folding.")  # fmt: skip
    if how := mk.ground(cell, p):
        text.append(f"Ground outside, all in one clamping where the shape allows it: {', '.join(how)}. The lathe leaves {mk.LEFT} mm there, on the diameter and on each face. Places as in the table of this sheet.")  # fmt: skip
    own = fix.text(p)
    text += [t[:1].upper() + t[1:].rstrip('.') + '.' for t in own]
    for q in Q[1:]:
        L = [m[0] for t in fix.text(q) if t not in own for m in [re.search(r'(marked|welds)\.csv, line \d+', t)] if m]
        if L:
            text.append(f"For {q.name}: {'; '.join(L)}.")
    if any(re.match(r'[A-Z]\d', h.fit) for h in p.bores) or p.seats:
        text.append('Bores with a fit and faces under rails in one clamping, 0.02 to each other.')
    word = {
        'print': ', printed',
        'turn': ', turned',
        'sheet': f', sheet {N(unfold(p).t)} mm' if p.make == 'sheet' else '',
        'cast': ', cast',
        'buy': (
            ', bought: this sheet goes with the order'
            if p.drawn
            else ', bought: this sheet says what to look for when it comes'
        ),
    }.get(p.make, '')
    return dict(
        key=f'{cell.name} {p.no:03d} {p.name}',
        mat=grade(p) + word,
        qty=p.pieces or len(Q),
        use='Parts: ' + ', '.join(f'{q.no} {q.name}' for q in Q) + '.',
        text=' '.join(t for t in text if t),
        file='cells',
        kind='cell',
        kg=kg,
    )


def turning(p, F, R, d):
    if (
        p.make in cp.CUT
        and sheets.turned(F, d['mat']) is not None
        and not any(q['kind'] == 'pocket' and q['pocket'].get('tube') for q in R)
    ):
        try:
            return sheets.lathe(F, R, d)
        except (ValueError, StopIteration, KeyError):  # a shape that no list of steps fits, the table says it all
            return []
    return []


# ---------------------------------------------------------------- the tables


def holes_table(cell, page):
    out = []
    for p in cell.parts:
        L = [(h, h.kind) for h in p.holes] + [(h, 'bore') for h in p.bores]
        for h, kind in sorted(L, key=lambda q: (q[0].k, tuple(np_round(q[0].c - p.org)), q[0].a)):
            c = h.c - p.org
            first = h.a if h.w > 0 else h.b
            c[h.k] = first - p.org[h.k]
            fit = h.fit if re.match(r'[A-Zh]\d', h.fit) else ''
            own = h.fit[len(cp.IN_WORDS) :] if h.fit.startswith(cp.IN_WORDS) else ''
            out.append(
                dict(
                    part_no=p.no, part=p.name, page=page.get(p.name, ''), who='bought, must have it' if p.bought else 'make',
                    x=N(c[0]), y=N(c[1]), z=N(c[2]), way=WAY[h.k, h.w], dia=N(h.name if fit else h.d), depth=N(h.b - h.a),
                    through='yes' if h.through else 'no', kind=KIND[kind], thread=h.screw.size if kind == 'thread' else own,
                    thread_mm=N(h.thread) if kind == 'thread' else N(h.b - h.a) if own else '', fit=fit, screw_row=h.screw.i if h.screw else '', use=h.other or h.near,
                )
            )  # fmt: skip
        for e in p.leans:
            q = e['q']
            a, b = q.lo - p.org, q.hi - p.org
            inside = p.has(
                np.linspace(q.lo, q.hi, 200)
                + 1.01
                * q.r
                * np.cross(q.d, np.eye(3)[int(np.argmin(np.abs(q.d)))])
                / np.linalg.norm(np.cross(q.d, np.eye(3)[int(np.argmin(np.abs(q.d)))]))
            )
            out.append(
                dict(
                    part_no=p.no, part=p.name, page=page.get(p.name, ''), who='make', x=N(a[0]), y=N(a[1]), z=N(a[2]), way=' '.join(f'{v + 0.0:.4g}' for v in q.d), dia=N(e['name']),
                    depth=N(q.long), through='no' if inside[0] or inside[-1] else 'yes', kind='bore', thread='', thread_mm='', fit=e['fit'], screw_row='', use=e['near'],
                )
            )  # fmt: skip
    for i, r in enumerate(out, 1):
        r['no'] = i
    return [dict(no=r.pop('no'), **r) for r in out]


np_round = lambda v: [round(float(x), 2) for x in v]


def unfold(p):
    """How the sheet is cut and folded, kept with the part, with the thickness that a dealer has."""
    if not hasattr(p, 'laid'):
        s = p.laid = cellfold.unfold(p)
        fam = next((f for k, f in FAMILY.items() if p.material.startswith(k)), 'plastic')
        if fam == 'plastic' and re.match('spring steel', p.material):
            fam = 'steel'
        thin = next(
            (v for v in cl.THIN if abs(v - s.t) < 0.011), None
        )  # strip, foil and shim are bought as thick as the part
        s.t = thin or (cellfold.stock(s.t, fam) if fam in ('aluminium', 'steel') and s.t <= 10 else cl.up(s.t, cl.PLATE[fam])) or s.t  # fmt: skip
    return p.laid


def hollow(p):
    """The pocket that makes a part a tube, and its axis: a bar with walls of up to 12 mm on four sides, open at one end or both."""
    for q in p.pockets if p.make == 'bar' else ():
        for k in range(3):
            o = [v for v in range(3) if v != k]
            walls = [float(q['lo'][v] - p.lo[v]) for v in o] + [float(p.hi[v] - q['hi'][v]) for v in o]
            if (
                min(q['wall'][k, -1], q['wall'][k, 1]) < 0.02
                and 0.5 < min(walls)
                and max(walls) <= 12
                and max(walls) - min(walls) < 0.1
            ):
                return q, k
    return None, None


LETTERS = {  # begin the part numbers of a set. The number stands on the piece, so no two sets have the same ones
    'Motors': 'MO',
    'Mill': 'MI',
    'Mill/pallet': 'PA',
    'Mill/clip': 'CL',
    'Lathe': 'LA',
    'Gauge': 'GA',
    'Lift': 'TL',
    'Linear': 'LI',
    'Axis': 'AX',
    'Axis/bench': 'AB',
    'LongMill': 'LO',
    'LongMill/bed': 'LB',
    'LongMill/head': 'LH',
}


def letters(name):
    """The letters of one set. A set without letters, or with those of another one, stops here."""
    if name not in LETTERS:
        raise SystemExit(f'cellsheets: {name} has no letters for its part numbers, give it two of its own in LETTERS')
    same = [n for n, v in LETTERS.items() if v == LETTERS[name] and n != name]
    if same:
        raise SystemExit(
            f"cellsheets: {name} and {' and '.join(same)} both number their parts {LETTERS[name]}001 and on"
        )
    return LETTERS[name]


def cut_list(cell, G, page, kg):
    out = []
    for Q in G:
        p = Q[0]
        if p.bought:
            continue
        n = p.pieces or len(Q)
        s = sorted(float(v) for v in p.size)
        dens = cp.DENSITY[p.material] * 1e-6
        fam = next((f for k, f in FAMILY.items() if p.material.startswith(k)), 'plastic')
        rods = [q for q in p.add if q.rod and not q.lean]
        k = rods[0].k if rods else 0
        o = [v for v in range(3) if v != k]
        big = max((q.r for q in rods), default=0)
        round_ = rods and all(q.rod and q.k == k and math.dist(q.c[o], rods[0].c[o]) < 0.05 for q in p.add)
        tube, along = hollow(p)
        t = w = ln = ''
        if p.make == 'cast' and p.material == 'mineral':
            form, work, buy = 'poured', 'poured in place or in a mould, 5 % for waste', kg[p.name] * 1.05
            first = later = 'on site, by hand'
        elif p.make == 'print':
            form, work, buy = 'filament', '15 % for supports and waste (assumption)', kg[p.name] * 1.15
            first = mk.printer(s)
            later = 'H-Polymer' if all(a <= b for a, b in zip(s, sorted(LIMIT['printer']))) else first
        elif p.make == 'sheet':
            u = unfold(p)
            t, (w, ln) = u.t, u.pieces[0]
            form, work = 'sheet', 'cut to size' if u.flat else 'flat size, to be corrected for the bend radius. ' + mk.folded(p, u)  # fmt: skip
            buy = t * (u.area() + t * sum(u.seams) + mk.LAP * mk.closed(u, p.material)[2]) * dens
            tied = any(re.search('weld(?!ed nut)', how) for by, how, _ in cell.ties[p.name])
            first = 'timber dealer, sawn to size' if fam == 'wood' else mk.sheet(p, u, bool(p.holes or p.bores or p.pockets or p.cut or u.flat and len(p.add) > 1), tied)  # fmt: skip
            later = (
                'H-Form-press folds it, cut outside'
                if w <= min(LIMIT['folder']) and ln <= max(LIMIT['folder']) and t <= 1.01
                else first
            )
        elif tube is not None:
            o = [v for v in range(3) if v != along]
            wall = min(min(float(tube['lo'][v] - p.lo[v]), float(p.hi[v] - tube['hi'][v])) for v in o)
            a, b = sorted((float(p.size[v]) for v in o), reverse=True)
            form, t, w, ln = f'tube {N(a)} x {N(b)} x {N(wall)}', wall, b, float(p.size[along]) + 2
            shut = float(p.size[along] - (tube['hi'] - tube['lo'])[along])  # a plate at one end
            work, buy = 'sawn 2 mm longer, both ends milled', 2 * wall * (a + b - 2 * wall) * ln * dens
            if shut > 0.1:
                ln -= shut
                work += f', and a plate {N(shut)} x {N(b)} x {N(a)} welded on one end'
                buy = (2 * wall * (a + b - 2 * wall) * ln + shut * a * b) * dens
            first = later = 'metal dealer cuts it to length, then ' + mk.mill((b, a, ln))
        elif bar := hard_bar(p):
            t, ln = bar, float(p.size[k]) + 2
            form, work, buy = 'round', 'cut 2 mm longer with a grinding disc, a saw does not take it. Then ground, not turned', math.pi / 4 * t * t * ln * dens  # fmt: skip
            first = later = 'lathe cell. For trial P21, before the cell exists, a shop that grinds threads'
        elif round_ and cl.up(2 * big, cl.ROUND):
            fine = any(h.fit == 'h6' and abs(h.d - 2 * big) < 0.12 for h in p.pins)  # a fit needs metal to turn off
            t, ln = cl.up(2 * big + (0.5 if fine else 0), cl.ROUND) or cl.up(2 * big, cl.ROUND), float(p.size[k]) + 2
            form, work, buy = 'round', 'sawn, 2 mm longer to turn', math.pi / 4 * t * t * ln * dens
            first = mk.lathe(cell, p, 2 * big, float(p.size[k]))
            later = (
                'lathe cell'
                if t <= LIMIT['lathe'][0] and ln <= LIMIT['lathe'][1] and p.material in ('C45', 'S275')
                else first
            )
        else:
            t, w, ln = s
            u = cl.up(t, cl.PLATE[fam])
            form = 'flat' if w <= 60 and ln > 1.5 * w else 'plate'
            work = 'sawn to size, 0/+0.5'
            if u is None:
                u, work = t, 'no plate so thick, saw it from a block'
            if u - t > 0.02:
                work += f', finished size {" x ".join(N(v) for v in s)}'
            t, buy = u, u * w * ln * dens
            plain = not (p.holes or p.bores or p.pockets or len(p.add) > 1)
            first = 'metal dealer, cut to length' if p.make == 'bar' and plain else mk.mill((t, w, ln))
            fit_ = all(a <= b for a, b in zip(sorted((t, w, ln)), sorted(LIMIT['mill']))) and fam != 'plastic'
            later = 'mill cell' if fit_ and not (plain and p.make == 'bar') else first
            if round_:
                over = 2 * big > mk.SHOP[mk.LATHE]['over_bed']  # a disc too wide for the lathe is milled round
                work += ', then milled round' if over else ', then turned'
                first = later = mk.mill((t, w, ln)) if over else mk.lathe(cell, p, 2 * big, t)
        more = p.stock
        if mk.GRIND in first:
            work = (
                f'the dealer delivers a round bar Ø{N(t)} x {N(ln)}. Turned, with {mk.LEFT} mm left on what is ground'
            )
        if any(re.search('weld(?!ed nut)', how) for by, how, _ in cell.ties[p.name]):
            more = '; '.join(
                dict.fromkeys(f'{by}: {how}' for by, how, down in cell.ties[p.name] if re.search('weld(?!ed nut)', how))
            )
            first += f', {mk.WELDER}' * (mk.WELDER not in first)
            later = first if 'mill cell' not in later else 'mill cell, welding outside'
        out.append(
            dict(
                page=page[p.name], parts=' + '.join(q.name for q in Q), pieces=n, material=grade(p), form=form,
                thickness_or_diameter_mm=t and N(t), width_mm=w and N(w), length_mm=ln and N(ln), cut=work,
                finished_kg=f'{kg[p.name]:.4g}', buy_kg=f'{buy * n:.4g}', first_line=first, later_lines=later, note=more,
            )
        )  # fmt: skip
    return [dict(no=f'{letters(cell.name)}{i:03d}', **r) for i, r in enumerate(out, 1)]


DO = (
    ('weld(?!ed nut)', 'weld on'),
    ('cast in|poured', 'pour in'),
    ('pressed on by', 'set on'),
    ('glue', 'glue in'),
    ('press', 'press in'),
    ('solder', 'solder on'),
    ('rivet', 'rivet on'),
)


def sequence(cell, R, steps, page, fix):
    out = []
    marks, seams = C.defaultdict(list), C.defaultdict(list)
    for i, r in enumerate(fix.marked, 1):
        marks[r['after']].append(i)
    for i, s in enumerate(steps, 1):
        p = R.P[s['head']]
        G = C.OrderedDict()
        for j in s['joints']:
            if j.screw:
                last = cell.by[j.screw.names[-1]]
                nm = j.screw.nm or cp.torque(
                    j.screw.M,
                    (
                        last.material
                        if not last.bought
                        else 'S275' if re.match(r'rail|block|[SC]\d', last.material) else 'bought'
                    ),
                )
                G.setdefault((j.screw.text, nm, co.KEY[j.screw.M][0]), []).append(j.screw)
        on = C.OrderedDict()
        for j in s['joints']:
            for q in j.parts:
                if q not in s['parts']:
                    on[R.P[q].name if not j.by or q != co.GROUND else j.by] = 1
        loose = ''
        if not on and 'first' not in s:  # its screws come with a part that is mounted later
            for q in cell.screws:
                if any(R.no[n] in s['parts'] for n in q.names):
                    on.update((n, 1) for n in q.names if s['there'] >> R.no[n] & 1)
                    later = [n for n in q.names if R.no[n] not in s['parts'] and not s['there'] >> R.no[n] & 1]
                    loose = loose or (
                        f"only put in place, {q.text} hold it as soon as {' and '.join(later)} is there"
                        if later
                        else ''
                    )
        rows = [q for L in G.values() for q in L]
        no = [q for q in rows if s['reach'][q.i] is None]
        how = dict.fromkeys(s['reach'][q.i] for q in rows if s['reach'][q.i])
        wall = dict.fromkeys(n for q in no for n in co.names(R, s['wall'][q.i]))
        early = dict.fromkeys(n for q in rows for n in co.names(R, s['early'][q.i]) if s['reach'][q.i])
        held = '; '.join(
            dict.fromkeys(
                f'{j.by}: {j.how}' if j.how else 'nothing holds it, see open_points.csv'
                for j in s['joints']
                if not j.screw
            )
        )
        note = []
        if loose:
            note.append(loose)
        if early:
            note.append(f"put these screws into their holes before {' and '.join(early)} is in place")
        if 'mould' in s:
            note.append('measure its place before anything is poured')
        if 'poured' in s:
            note.append('round the inserts of the steps before, all in one go. Then let it cure')
        elif 'first' not in s and any(j.cast for j in s['joints']):
            note.append('stand the open end up, fill it flush, and let it cure before the next step')
        if 'first' not in s and 'poured' not in s and s['way'] is None:
            note.append(
                'no straight way in along x, y or z: '
                + ' and '.join(co.names(R, s['blocks'])[:4])
                + ' in the way, turn or tilt it'
            )
        if p.listed_kg >= 16 or sum(R.P[q].listed_kg for q in s['parts']) >= 16:
            note.append('heavy, two people or a hoist')
        others = [R.P[q].name for q in s['parts'] if q != s['head']]
        for n in (R.P[q].name for q in s['parts']):
            if marks[n]:
                note.append(f"mark the holes of {n} from the part itself, take it off again, drill: marked.csv, line {' and '.join(map(str, marks[n]))}")  # fmt: skip
        here = {R.P[q].name for q in s['parts']}
        seams_ = [
            i
            for i, r in enumerate(fix.welds, 1)
            if {r['part_a'], r['part_b']} & {p.name}
            and any(
                j.by
                and 'weld' in j.how
                and {r['part_a'], r['part_b']} <= {p.name, j.by, *(R.P[q].name for q in j.parts)}
                for j in s['joints']
            )
        ]
        if seams_:
            note.append(f"welds.csv, line {' and '.join(map(str, seams_))}")
        out.append(
            dict(
                step=i,
                where='bench' if s['bench'] else 'cell',
                do=(
                    'set in the mould'
                    if 'mould' in s
                    else (
                        'lay down'
                        if 'first' in s
                        else (
                            'pour'
                            if 'poured' in s
                            else (
                                'mount the group'
                                if others
                                else next((d for t, d in DO if not rows and re.search(t, held)), 'mount')
                            )
                        )
                    )
                ),
                part=p.name,
                item=p.material if p.bought else f'drawings.pdf, page {page[p.name]}',
                with_parts=' + '.join(others),
                fastened_to=' + '.join(on),
                screws=', '.join(f'{len(L)} x {t}' for (t, _, _), L in G.items()),
                screw_rows=' '.join(str(q.i) for q in sorted(rows, key=lambda q: q.i)),
                torque_Nm=' / '.join('ask' if v is None else f'{v:g}' for v in dict.fromkeys(nm for _, nm, _ in G)),
                tool=', '.join(dict.fromkeys(f'hex key {k:g}' for _, _, k in G)),
                key_reaches=(
                    ''
                    if not rows
                    else 'yes' if not no else 'no' if len(no) == len(rows) else f'{len(rows) - len(no)} of {len(rows)}'
                ),
                key_way=', '.join(how),
                in_the_way=' + '.join(wall),
                held_by=held,
                comes_from='' if 'first' in s or s['way'] is None else co.FROM[s['way']],
                kg=f"{sum(R.P[q].listed_kg for q in s['parts']):.3g}",
                note='. '.join(note),
            )
        )
    return out


WRONG = {
    **ins.WRONG,
    'slot': 'Too narrow: mill or file it again. Too wide: make the part again if the other part rattles in it',
    'equal': 'Grind the thicker ones down to the thinnest, as a set',
    'slide': 'Look for the part that is off its size, set the parts again, then let it go from end to end by hand ten times',
}


def under(Q, seat):
    """What lies on the same face of all the equal parts."""
    p, (_, k, x, w, _) = Q[0], seat
    return list(
        dict.fromkeys(
            m.name
            for o in Q
            for m, k2, x2, w2, _ in o.seats
            if (k, w) == (k2, w2) and abs((x2 - o.lo[k]) - (x - p.lo[k])) < 0.05
        )
    )


def inspect(cell, G, page, table):
    out = []

    def add(group, where, part, n, what, size_, up, low, tool, many, wrong, place=''):
        f = ins.f
        out.append(
            dict(
                group=group, sheet=where, part=part, pieces=n, what=what, size=f(size_) if size_ != '' else '', upper_mm=f(up), lower_mm=f(low), tool=tool or 'NO TOOL',
                how_many=many, if_wrong=WRONG[wrong], place=place, minutes=round(ins.MINUTES[group] * n, 1),
            )
        )  # fmt: skip

    line = {}
    for Q in G:
        for r in table[Q[0].name]:
            if 'by' in r:
                line[id(r['by'])] = r['n']
            if r['kind'] == 'limit':
                q = r['row']
                out.append(
                    dict(
                        group=4, sheet=f"drawings.pdf, page {page[Q[0].name]}, line {r['n']}", part=Q[0].name, pieces=Q[0].pieces or len(Q), what=q['what'], size=q['size'],
                        upper_mm=q['upper'].strip('+'), lower_mm=q['lower'].strip('+'), tool=q['tool'], how_many=q['how_many'], if_wrong=q['if_wrong'], place='',
                        minutes=round(float(q['minutes']) * (Q[0].pieces or len(Q) if q['how_many'].startswith('all') else 2), 1),
                    )
                )  # fmt: skip
    for q in cell.limits:
        if ' + ' in q['part']:  # a trial with the finished pieces
            out.append(dict(group=5, sheet='after assembly', part=q['part'], pieces=1, what=q['what'], size=q['size'], upper_mm=q['upper'].strip('+'), lower_mm=q['lower'].strip('+'), tool=q['tool'], how_many=q['how_many'], if_wrong=q['if_wrong'], place='', minutes=float(q['minutes'])))  # fmt: skip
    for Q in G:
        p = Q[0]
        done = set()
        for h in p.bores + p.pins:
            if not re.match(r'[A-Zh]\d', h.fit):
                continue
            inside = h.kind == 'bore'
            up, low = (v / 1000 for v in fits.limits(h.name, h.fit))
            near = cell.by.get(h.near)
            seat = inside and near is not None and 'bearing' in near.material
            at = f"{N(h.a - p.org[h.k])} to {N(h.b - p.org[h.k])} along {'xyz'[h.k]}"
            key = h.kind, round(h.name, 2), h.fit, at, line.get(id(h))
            if key in done:
                continue
            done.add(key)
            where = f"drawings.pdf, page {page[p.name]}" + (f', line {line[id(h)]}' if id(h) in line else '')
            tool = (
                ins.tool(h.name, up, low, inside)
                or ('inner micrometer with three points' if inside else 'outside micrometer') + ', 100 to 180 mm'
            )
            add(1 if seat else 3 if inside else 4, where, p.name, len(Q), f"{'bore' if inside else 'outside'} Ø{N(h.name)} {h.fit}, {h.near}", h.name, up, low, tool, 'all' if seat or not inside else 'the first and last of each part', 'seat' if seat and h.fit[0] == 'H' else 'loose' if seat else 'dowel' if inside else 'shaft', at)  # fmt: skip
            # height of a bearing over the face that its block stands on
            foot = next((q for q in p.holes if q.kind == 'thread' and q.k != h.k), None) if seat else None
            if foot is not None:
                x = p.lo[foot.k] if foot.w > 0 else p.hi[foot.k]
                add(5, where, p.name, len(Q), f"middle of the bore Ø{N(h.name)} over the foot, along {'xyz'[foot.k]}", abs(float(h.c[foot.k] - x)), 0.02, -0.02, 'dial indicator on the surface plate', 'all', 'depth', at)  # fmt: skip
        for e in p.leans:
            if e['fit']:
                up, low = (v / 1000 for v in fits.limits(e['name'], e['fit']))
                add(3, f"drawings.pdf, page {page[p.name]}" + (f", line {e['line']}" if 'line' in e else ''), p.name, len(Q), f"bore Ø{N(e['name'])} {e['fit']}, {e['near']}, leaning", e['name'], up, low, ins.tool(e['name'], up, low, True), 'the first and last of each part', 'dowel')  # fmt: skip
        for q in p.seats:
            if q[0].material.startswith('rail'):
                add(2, f'drawings.pdf, page {page[p.name]}', p.name, len(Q), f"face under {', '.join(under(Q, q))}, across {'xyz'[q[1]]} at {N(q[2] - p.org[q[1]])}: flat over its whole length", '', 0.02, 0, 'dial indicator on the surface plate', 'all', 'rail')  # fmt: skip
        for i, q in enumerate(q for q in p.pockets if q['play']):
            for k, w, up, near, g, *_ in q['play']:
                n = next(r['n'] for r in table[p.name] if r.get('pocket') is q)
                a, b = (float(v) for v in up.split('/'))
                add(3, f'drawings.pdf, page {page[p.name]}, line {n}', p.name, len(Q), f"width along {'xyz'[k]} for {near}, {N(g)} play", w, a, b, 'caliper', 'the first and last of each part', 'slot')  # fmt: skip
    for m in cp.slides(cell):
        p, x = m['part'], 'xyz'[m['along']]
        go = max(m['up'], m['down'])
        add(5, 'after assembly', p.name, 1, f"way of the slide along {x}, from stop to stop on {len(m['pins'])} pins", m['up'] + m['down'], 0.3, -0.3, 'caliper', 'all', 'slide', f"drawn {N(m['down'])} mm from one end and {N(m['up'])} mm from the other")  # fmt: skip
        near = C.OrderedDict()
        for o in m['near']:
            near.setdefault((o['end'], round(o['free'], 2), round(o['apart'], 2), round(o['laps'], 2)), []).append(
                o['part']
            )
        for (end, free, apart, laps), N_ in near.items():
            where = end if end == 'as drawn' else f'moved by {N(go)} mm to the other end'
            who = f'{p.name} + ' + ' + '.join(N_)
            if free < -0.5:
                add(5, 'after assembly', who, len(N_), f"gap between them along {'xyz'[m['through']]}, {where}", apart, 0.5, -min(0.5, apart), 'feeler gauge', 'all', 'slide')  # fmt: skip
                add(5, 'after assembly', who, len(N_), f"how far one stands behind the other along {'xyz'[m['across']]}, {where}", laps, 1.0, -1.0, 'caliper', 'all', 'slide')  # fmt: skip
            else:
                add(5, 'after assembly', who, len(N_), f"least room beside it along {x}, {where}: the two must pass each other", free, 1.0, -min(1.0, free / 2), 'caliper', 'all', 'slide')  # fmt: skip
    for p, m, K in cp.mouths(cell):
        for k, a, b in K:
            add(5, 'after assembly', f'{p.name} + {m.name}', 1, f"play of {p.name} in {m.name} along {'xyz'[k]}, on each side. Set it before the screws are tight", min(a, b), 0.1 + max(a, b) - min(a, b), -min(a, b) / 2, 'feeler gauge', 'all', 'slide')  # fmt: skip
    twin = {q.name: Q for Q in G for q in Q}
    seen = set()
    for q in cell.screws:  # equal pieces between the same two parts
        for n in q.names[1:-1]:
            Q = twin.get(n, [])
            same = [
                o.name
                for o in Q
                if any(
                    o.name in w.names[1:-1] and (w.names[0], w.names[-1], w.k) == (q.names[0], q.names[-1], q.k)
                    for w in cell.screws
                )
            ]
            if len(same) > 1 and (tuple(same), q.k) not in seen:
                seen.add((tuple(same), q.k))
                add(3, f'drawings.pdf, page {page[n]}', ' + '.join(same), len(same), f"thickness along {'xyz'[q.k]}, all of them equal: {q.names[-1]} rests on them", float(cell.by[n].size[q.k]), 0.05, -0.05, 'outside micrometer', 'all', 'equal')  # fmt: skip
    # sizes that show only when the parts are together
    rails = [(m, k, x, w, a) for p in cell.parts for m, k, x, w, a in p.seats if m.material.startswith('rail')]
    for i, (m, k, x, w, a) in enumerate(rails):
        for n, k2, x2, w2, a2 in rails[i + 1 :]:
            if m is n or (m.group, k, w, a, m.material) != (n.group, k2, w2, a2, n.material) or abs(x - x2) > 0.6:
                continue
            o = 3 - k - a
            if min(m.hi[a], n.hi[a]) - max(m.lo[a], n.lo[a]) < 0.8 * m.size[a] or abs(m.c_(o) - n.c_(o)) > 600:
                continue
            tol = parallel(m)
            add(2, 'after assembly', f'{m.name} + {n.name}', 1, f"distance of the two rails along {'xyz'[o]}, the same over the whole length", abs(m.c_(o) - n.c_(o)), tol, -tol, 'dial indicator on the surface plate', 'all', 'rail', 'indicator on a carriage of the first rail')  # fmt: skip
    S = []
    for p in cell.parts:
        for h in p.bores:
            b = cell.by.get(h.near)
            if b is not None and 'bearing' in b.material and re.match(r'[A-Z]\d', h.fit):
                S.append((p, h, b))
    L = C.defaultdict(list)
    for p, h, b in S:
        o = [v for v in range(3) if v != h.k]
        L[h.k, *np_round(h.c[o])].append((p, h, b))
    for (k, *_), M in sorted(L.items()):
        M.sort(key=lambda q: q[1].a)
        if len(M) > 1 and M[-1][1].b - M[0][1].a < 2000:
            a, b = M[0], M[-1]
            add(1, 'after assembly', ' + '.join(dict.fromkeys(q[0].name for q in M)), 1, f"bearing seats of one shaft along {'xyz'[k]} in line", '', 0.02, 0, 'ground rod through both bores', 'all', 'loose', f'first and last seat, {N(b[1].a - a[1].b)} mm apart')  # fmt: skip
            mid = lambda q: float(q[2].lo[k] + q[2].hi[k]) / 2
            add(5, 'after assembly', f'{a[2].name} + {b[2].name}', 1, f"distance between the bearings, middle to middle, along {'xyz'[k]}", mid(b) - mid(a), 0.1, -0.1, 'height gauge on the surface plate', 'all', 'depth')  # fmt: skip
    W = [p for p in cell.parts if p.bought and p.material.startswith('worm')]
    for wheel in (p for p in W if 'set' in p.material.split(' of ')[0]):
        r = next((q for q in wheel.add if q.rod), None)
        for worm in (p for p in W if ' of ' in p.material):
            q = next((q for q in worm.add if q.rod), None)
            if r and q and r.k != q.k:
                o = 3 - r.k - q.k
                d = abs(float(r.c[o] - q.c[o]))
                if (
                    abs(d - r.r - q.r) < 0.5 * q.r + 1.5
                    and abs(r.c[q.k] - q.c[q.k]) < worm.size[q.k] / 2
                    and abs(r.c[r.k] - q.c[r.k]) < r.r / 2
                    and wheel.group != 'x'
                ):
                    add(5, 'after assembly', f'{wheel.name} + {worm.name}', 1, f"distance of the two axes along {'xyz'[o]}. The limits are an assumption, the sheet of the set decides", d, 0.05, 0, 'height gauge on the surface plate', 'all', 'depth')  # fmt: skip
    out.sort(key=lambda r: r['group'])
    return [dict(no=f'{cell.name[0]}{i:03d}', **r) for i, r in enumerate(out, 1)]


cp.Part.c_ = lambda s, k: float(s.lo[k] + s.hi[k]) / 2


def order_text(cell, page):
    """What a workshop is asked to make, where a table of the cell says so."""
    if not cell.order:
        return []
    P = [next(p for p in cell.parts if fnmatch.fnmatchcase(p.name, r['part'])) for r in cell.order]
    T = ['## What to make', '', '| Part | Pieces | Sheet | Made from | |', '|---|---:|---:|---|---|']
    T += [f"| {p.name} | {p.pieces} | {page[p.name]} | {grade(p)} | {r['note']} |" for p, r in zip(P, cell.order)]  # fmt: skip
    jaws = sum(p.group != 'base' for p in cell.parts) // 2
    return [*T, '', 'The steps in sequence.csv put one of each together' + f', with the {jaws} jaws of one bar' * bool(jaws) + '.', '']  # fmt: skip


def readme(cell, G, T, pages, page):
    W = C.Counter()
    for r in T['open_points.csv']:
        W[str(r['weight'])] += 1
    made = sum(q['pieces'] for q in T['cut_list.csv'])
    drawn = sum(len(Q) for Q in G)
    buy = sum(float(r['buy_kg']) for r in T['cut_list.csv'])
    ends = sum(p.drawn for Q in G for p in Q)
    no = [r for r in T['sequence.csv'] if r['key_reaches'] not in ('', 'yes')]
    kinds = C.Counter(r['kind'] for r in T['open_points.csv'] if str(r['weight']) == '1')
    words = [r for r in T['open_points.csv'] if r['kind'] == 'fixing only in words']
    bench = next(
        (r['why'] for r in cp.rd('inputs/cell_order.csv') if r['cell'] == cell.name and r['rule'] == 'bench'), ''
    )
    asked = sum(r['kind'].startswith('question for a') for r in T['open_points.csv'])
    L = [
        '# Building ' + cp.UNITS.get(cell.name, f'the {re.sub("(?<=or)s$", "", cell.name.lower())} cell'),
        '',
        'Drawings and tables for a workshop, calculated from the tables in [../data](../data). **Nothing has been built, and no competent person has signed a sheet.** '
        'Do not order parts before the open points of weight 1 are closed.',
        '',
        'All files here are written by `python design/src/cellsheets.py` and read back by `python design/src/cellsheetcheck.py`. Change the cell, not these files.',
        '',
        '## In this order',
        '',
        '| | File | What it is for |',
        '|---:|---|---|',
        f'| 1 | [open_points.csv](open_points.csv) | {len(T["open_points.csv"])} places that do not work yet or need a decision, each with a proposal |',
        f'| 2 | [cut_list.csv](cut_list.csv) | Raw stock for {made} made parts, {buy:,.0f} kg to buy, and who makes them |',
        f'| 3 | [drawings.pdf](drawings.pdf) | {len(G)} sheets for {drawn} parts, equal parts share one ({pages} pages){f". {ends} of them are bought screws with ends of our own: send the page with the order" if ends else ""} |',
        f'| 4 | [holes.csv](holes.csv) | The {sum(r["who"] == "make" for r in T["holes.csv"]):,} holes and bores to make, and {sum(r["who"] != "make" for r in T["holes.csv"]):,} that the bought parts must have |',
        *(
            [
                f'| 4 | [marked.csv](marked.csv) | {len(T["marked.csv"])} {"line" if len(T["marked.csv"]) == 1 else "lines"} of holes that nobody can draw before the bought part is there: put it in its place, mark, drill. With the room behind each |'
            ]
            if T['marked.csv']
            else []
        ),
        *(
            [
                f'| 4 | [welds.csv](welds.csv) | {len(T["welds.csv"])} seams with size, length, filler, order, and what is milled afterwards |'
            ]
            if T['welds.csv']
            else []
        ),
        *(
            [
                f'| 4 | [patterns.csv](patterns.csv) | {len(T["patterns.csv"]):,} places of holes, pockets and grooves that stand in rows. A sheet has one line for a whole row, a program for a machine can read the places from here |'
            ]
            if T['patterns.csv']
            else []
        ),
        f'| 5 | [inspection.csv](inspection.csv) | {len(T["inspection.csv"])} sizes to measure, with limits and tool |',
        f'| 6 | [sequence.csv](sequence.csv) | {len(T["sequence.csv"])} steps to put {len(cell.parts)} parts together, with screws, torque and key |',
        '',
        *([f'**On the bench.** {bench}.', ''] if bench else []),
        *order_text(cell, page),
        (
            'All places are measured in mm from the lowest corner of the part, as it stands in the cell: x along the aisle, y across it, z up.'
            if not cell.order
            else 'All places are measured in mm from the lowest corner of the part, as it is drawn: x along its long side, y across it, z up.'
        ),
        '',
        '`python design/src/cellsheets.py --check` says whether the files are older than the cell, by the fingerprints in [made_from.csv](made_from.csv).',
        '',
        '## How the sizes were chosen',
        '',
        *(
            [
                '- Limits that matter stand on the sheets in the lines T1, T2 and so on, each with its reason. All other sizes follow the general tolerance at the foot of the sheet.',
                '- The lines P1, P2 and so on are rows of equal pieces. The sections show the first of them.',
            ]
            if cell.order
            else [
                '- Clearance holes, core holes and head pockets are the ones that the brackets of the line have.',
                '- Shafts are h6. Seats are H6 for bearings of a screw or spindle, N7 where a bearing is pressed in, G7 where it slides, and H7 for the rest.',
                '- Slots and holes with less than 0.6 mm of play get +0.1/0, and pins that run in them 0/-0.1. This is an assumption.',
                '- The torque is the one for steel or aluminium in the lists of the brackets.',
            ]
        ),
        f"- Who makes a part in the first line follows from its size, its folds and its fits, and from the limits of the machines in [cell_makers.csv]({'../' * (cell.name.count('/') + 2)}inputs/cell_makers.csv).",
        '- A hex key of ISO 2936 was tried on every screw with the parts that are already there, long arm, short arm or straight driver, with 60 degrees to turn.',
        '',
        '## Still open',
        '',
        f'- **{W["1"]} points stop the making or the assembly** (weight 1)'
        + (': ' + ', '.join(f'{k} ({n})' for k, n in kinds.most_common()) if kinds else '')
        + '.',
        f'- {W["2"]} points have a gate (weight 2): the order, the part, the step or the task in the column `gate` waits for the answer, all the rest goes on. Each names who settles it and what is done if the answer is bad. {W["3"]} are worth a look (weight 3).'
        + (
            f' {asked} of weight 2 are questions that only a maker, a trial or a signature can answer, each with whom to ask.'
            if asked
            else ''
        ),
        (
            f'- In {len(no)} steps of the sequence a key does not reach all screws.'
            if no
            else '- A key reaches every screw in the order of the sequence.'
        ),
        (
            f'- {len(words)} fixings exist in words only, such as "two M4". Their holes are on no sheet.'
            if words
            else '- Every fixing has its holes on a sheet, a line in marked.csv, or a text on the sheet that says what holds it without a screw.'
        ),
        '- Threads in bought parts are taken from the screws. Compare them with the maker\'s sheet before ordering.',
        '- Not covered: cables, hoses, wiring, paint, the correction of flat sheets for their bend radius, '
        + (
            'and whether a screw is strong enough. The bed has a casting sheet of its own: [../bed](../bed/README.md).'
            if (H / cell.name / 'bed/casting.pdf').exists()
            else 'the shape of moulds, and whether a screw is strong enough.'
        ),
        '- A competent person has to check and sign the sheets, the fits and the torque values.',
        '',
    ]
    return '\n'.join(L)


# ---------------------------------------------------------------- one cell


def text_of(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


FILES = (
    'open_points.csv',
    'cut_list.csv',
    'drawings.pdf',
    'holes.csv',
    'marked.csv',
    'welds.csv',
    'patterns.csv',
    'inspection.csv',
    'sequence.csv',
    'README.md',
)
OURS = (
    'cell_fixings',
    'cell_sizes',
    'cell_welds',
    'cell_questions',
    'cell_order',
    'cell_limits',
    'cell_gates',
)  # tables for all cells: only the rows of this cell count
FROM = ('parts', 'shapes', 'screws', 'held', 'around')
CODE = (
    'cellsheets',
    'cellparts',
    'cellfix',
    'cellfold',
    'finish',
    'cellmakers',
    'cellorder',
    'cellpattern',
    'cellpoints',
    'cellsolid',
    'partgeo',
    'sheets',
    'fits',
    'cutlist',
    'inspection',
    'fixings',
    'release',
)
sha = lambda b: hashlib.sha256(b.replace(b'\r\n', b'\n')).hexdigest()[:32]


def made_from(name):
    """Fingerprints of the tables and scripts behind the files of one cell, and of the files themselves."""
    out = [dict(what='table', file=f'{name}/data/{f}.csv') for f in FROM]
    out += [dict(what='table', file=f) for f in (f'{name}/data/patterns.csv', f'{name}/data/details.csv', f'{name}/inputs/make.csv') if (H / f).exists()]  # fmt: skip
    out += [dict(what='table', file=f'inputs/{f}.csv') for f in ('cell_bought', 'cell_makers')]
    out += [dict(what='script', file=f'src/{f}.py') for f in CODE]
    out += [dict(what='made', file=f'{name}/build/{f}') for f in FILES]
    for r in out:
        p = H / r['file']
        r['sha256'] = sha(p.read_bytes()) if p.exists() else 'missing'
    return out + [
        dict(what='table', file=f'inputs/{f}.csv', sha256=sha(json.dumps(cellfix.rows(f, name)).encode())) for f in OURS
    ]


def one(name):
    """Writes all files of one cell and returns a line about them."""
    import fitz

    to = H / name / 'build'
    sheets.ISSUE = sheets.ISSUE.replace('Issue B', 'Issue A')  # the first issue of these sheets
    to.mkdir(exist_ok=True)
    cell = cp.Cell(name)
    fix = cellfix.Fixings(cell)
    G = family(cell, fix)
    made = {q.name: Q[0].name for Q in G for q in Q}
    F = solids({Q[0].name: Q[0].solid for Q in G})
    for Q in G:
        for q in Q:
            q.org = q.lo + F[Q[0].name]['corner']
    R, steps, free, why = co.order(cell)
    # the list has the mass without holes
    solid = {}
    for n, m in made.items():
        p = cell.by[n]
        drilled = sum(math.pi / 4 * h.d**2 * (h.b - h.a) for h in p.holes)
        rows_ = sum(q.volume() for q in p.patterns if q.kind != 'hole')
        solid[n] = dict(pieces=F[m]['pieces'], volume=F[m]['volume'] + drilled - rows_)
    points = pt.look(cell, R, free, why, solid, fix) + fix.reach(steps, R) + cellfix.questions(cell)
    doc, page, table, kg = fitz.open(), {}, {}, {}
    for Q in G:
        p, f = Q[0], F[Q[0].name]
        d = describe(cell, Q, f, fix)
        rows = table[p.name] = limited(cell, p, lines(p, f))
        n = sheets.sheet(doc, d, f, rows, turning(p, f, rows, d))
        if p.patterns:
            cellpattern.draw(doc, n, p, f, sheets)
        for q in Q:
            page[q.name], kg[q.name] = n, d['kg']
        for t in p.lost:
            points.append(dict(kind='hole lost', parts=[p.name], what=f'{t} lies where the part has no metal', do='Look at the shape or at the screw', weight=1, count=1, place=''))  # fmt: skip
    sheets.finish.page(doc, seen=False)
    doc.set_metadata(dict(title=f'{cp.UNITS.get(name, name + " cell")}, made parts', creationDate='', modDate=''))
    pages = len(doc)
    doc.save(to / 'drawings.pdf', garbage=3, deflate=True, no_new_id=True)
    for s in steps:
        if 'first' not in s and 'poured' not in s and s['way'] is None:
            points.append(dict(kind='no straight way in', parts=[R.P[s['head']].name], what='cannot move in along x, y or z: ' + ' and '.join(co.names(R, s['blocks'])[:4]) + ' in the way', do='Try it with the solids, tilted or turned. If it does not go, split one of the parts', weight=3, count=1, place=''))  # fmt: skip
    for m in cp.slides(cell):
        for o in m['near']:
            if -0.5 <= o['free'] < 1.0:
                points.append(dict(kind='little room beside a slide', parts=[m['part'].name, o['part']], what=f"{'as drawn' if o['end'] == 'as drawn' else 'moved to the other stop'}, only {N(max(0, o['free']))} mm along {'xyz'[m['along']]} stay between the two, and they have to pass each other", do='Give it 2 mm: shorten the slot, or cut back one of the two', weight=2, count=1, place=''))  # fmt: skip
    points.sort(key=lambda q: (q['weight'], q['kind'], q['parts']))
    cellfix.gates(cell, points, steps, R)
    T = {
        'open_points.csv': [
            dict(no=f'{name[0]}{i:03d}', weight=q['weight'], kind=q['kind'], parts=' + '.join(q['parts']), count=q['count'], what=q['what'], proposal=q['do'], place=q.get('place', ''), gate=q['gate'], person=q['person'], fallback=q['fallback'])
            for i, q in enumerate(points, 1)
        ],
        'cut_list.csv': cut_list(cell, G, page, kg),
        'holes.csv': holes_table(cell, page),
        'inspection.csv': inspect(cell, G, page, table),
        'sequence.csv': sequence(cell, R, steps, page, fix),
        'patterns.csv': cellpattern.places(cell, page),
        'marked.csv': fix.table(steps, R),
        'welds.csv': [dict(no=i, pages=' and '.join(str(page[r[k]]) for k in ('part_a', 'part_b')), **r) for i, r in enumerate(fix.welds, 1)],
    }  # fmt: skip
    for f, rows in T.items():
        if rows:
            (to / f).write_text(text_of(rows), encoding='utf-8', newline='\n')
        elif f == 'open_points.csv':  # its page points at it: an empty list says more than no list
            (to / f).write_text(
                'no,weight,kind,parts,count,what,proposal,place,gate,person,fallback\n', encoding='utf-8', newline='\n'
            )
        elif (to / f).exists():  # this cell has no weld, or no hole to mark
            (to / f).unlink()
    (to / 'README.md').write_text(readme(cell, G, T, pages, page), encoding='utf-8', newline='\n')
    (to / 'made_from.csv').write_text(text_of(made_from(name)), encoding='utf-8', newline='\n')
    W = C.Counter(q['weight'] for q in points)
    return (
        f"{name}: {sum(not cell.by[n].bought for n in made)} made parts on {len(G)} sheets, {pages} pages, {(to / 'drawings.pdf').stat().st_size / 1e6:.1f} MB | holes {len(T['holes.csv'])} | steps {len(steps)}"
        f" | sizes to measure {len(T['inspection.csv'])} | open points {W[1]} stop it, {W[2]} to settle, {W[3]} to look at"
    )


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    todo = [a for a in sys.argv[1:] if not a.startswith('--')] or [*cp.CELLS, *cp.UNITS]
    if '--check' in sys.argv:
        old = []
        for name in todo:
            f = H / name / 'build/made_from.csv'
            was = (
                {r['file']: r['sha256'] for r in csv.DictReader(open(f, encoding='utf-8', newline=''))}
                if f.exists()
                else {}
            )
            bad = [r['file'] for r in made_from(name) if was.get(r['file']) != r['sha256']]
            old += bad
            print(f'{name}: ' + ('up to date' if not bad else 'changed since it was made: ' + ', '.join(bad)))
        return bool(old)
    [letters(name) for name in todo]
    with cf.ProcessPoolExecutor(min(WORKERS, len(todo))) as ex:
        [print(t, flush=True) for t in ex.map(one, todo)]
    return 0


if __name__ == '__main__':
    sys.exit(main())
