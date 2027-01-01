"""Cut list: every piece of metal and plastic to order, with its stock size. Writes Parts/cut_list.csv.

    python -B src/cutlist.py [--check | --test]   --check: is the saved list still the one that comes out, and does it fit the parts? --test: does that look notice planted mistakes?

The milling programs start from a block with the finished outside size, or some millimetres thicker where the vice needs them. So a piece is ordered sawn to size
(0 to +0.5 mm) in the next stock thickness, and faced when that is more than the finished size. Welded parts are listed piece by piece. The light frame has its own list, Frame/light_cuts.csv.
A round part comes from the bar and in the length that the first step on its sheet names (Parts/lathe.csv), sheet metal as a flat blank (inputs/flat_blanks.csv), thin strip in its finished thickness.
A material that no rule knows stops the script: nothing is steel only because nobody knew better. Stock sizes are common metric sizes, not yet confirmed by a supplier.
"""

import csv, io, re, copy, json, math, sys, functools, pathlib, collections as C

import turnedends

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
num = lambda s: [float(v) for v in re.findall(r'\d+(?:\.\d+)?', s)]
PLATE = {
    'aluminium': (
        1,
        1.5,
        2,
        2.5,
        3,
        4,
        5,
        6,
        8,
        10,
        12,
        15,
        16,
        20,
        25,
        30,
        35,
        40,
        45,
        50,
        60,
        70,
        80,
        90,
        100,
        120,
        150,
    ),
    'steel': (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 16, 20, 25, 30, 35, 40, 50, 60, 70, 80, 100, 120),
    'plastic': (0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10, 12, 15, 16, 20, 25, 30, 40, 50, 60, 80, 100, 120, 150, 160),
    'wood': (4, 6, 9, 12, 15, 17, 18, 21),
}
ROUND = [
    int(v)
    for v in '3 4 5 6 8 10 12 14 15 16 18 20 22 24 25 28 30 32 35 36 40 45 50 55 60 65 70 75 80 90 100 110 120 130 140 150'.split()
]
THIN = (
    0.05,
    0.1,
    0.12,
    0.15,
    0.2,
    0.25,
    0.3,
    0.4,
    0.5,
    0.6,
    0.7,
    0.8,
    0.9,
)  # strip, foil and shim: bought as thick as the part, nobody faces it
GROUND = tuple(
    d for d in ROUND if d <= 80
)  # ground h6 rod in stock. Any other diameter is turned from bright bar and ground where the fit is
RHO = {'aluminium': 2.7e-6, 'steel': 7.85e-6, 'plastic': 1.41e-6, 'copper': 8.9e-6, 'rubber': 1.2e-6, 'glass': 2.3e-6}
LIGHT = {
    'polycarbonate': 1.2e-6,
    'acrylic': 1.19e-6,
    'G10': 1.9e-6,
    'EPDM': 0.15e-6,
}  # kg/mm3 where the family says something else
GRADES = (  # what the material text says, family, what is ordered. The first line that fits counts, so the special ones stand above the common ones
    ('acrylic', 'plastic', 'acrylic, clear, cast'),
    ('polycarb', 'plastic', 'polycarbonate, clear'),
    ('epdm', 'rubber', 'EPDM sponge, closed cells'),
    ('polyureth', 'rubber', 'polyurethane'),
    (r'^steel.* rubber', 'steel', 'C45 bright'),  # the core. Its rubber is a piece of its own
    ('nbr|rubber', 'rubber', 'NBR 70 Shore A'),
    (r'\bpom\b|acetal', 'plastic', 'POM-C natural'),
    ('g10', 'plastic', 'G10/FR-4 glass laminate'),
    ('boros', 'glass', 'borosilicate, ground edge'),
    ('bronze', 'copper', 'bronze'),
    ('cw0|copper', 'copper', 'CW004A half hard'),
    ('(en aw-|aluminium )7075', 'aluminium', 'EN AW-7075-T6'),
    ('en aw-5083', 'aluminium', 'EN AW-5083 milled plate'),
    ('en aw-5754', 'aluminium', 'EN AW-5754-H22'),  # it can be folded, 6082-T6 breaks
    ('en aw-6060', 'aluminium', 'EN AW-6060-T66'),
    ('en aw-6082|^alumin', 'aluminium', 'EN AW-6082-T6'),
    ('dowel pin', 'steel', 'dowel pin ISO 8734'),
    (r'\brack\b', 'steel', 'module 1 rack, C45'),
    ('stainless', 'steel', 'EN 1.4301 stainless'),
    (r'1\.4310|shim|spring steel', 'steel', 'EN 1.4310 spring strip'),
    ('silver steel', 'steel', 'silver steel 1.2210, ground'),
    (r'tool steel|steel [\d.]+ mm, hardened', 'steel', 'tool steel strip 1.2842'),
    ('hardened', 'steel', 'hardened rod, h6'),
    (r'h[69]\b|^ground steel', 'steel', 'C45 ground, h6'),
    (r'c45|turned|\brod\b', 'steel', 'C45 bright'),
    ('bright|drawn', 'steel', 'S235 bright flat'),
    (
        's2[37]5|^steel',
        'steel',
        'S275JR',
    ),  # also for S235: the same kind of steel and a little stronger, so that one grade is ordered
)
SKIP = ('printed', 'key', 'scoring', 'bought')  # not from bar or plate, or on another list
READY = ('tube', 'bush')  # bought in the finished section and cut to length
TURNED = ('bearing sleeve', 'centring ring', 'pulley shaft', 'reducing bush', 'line shaft', 'output hub')
FOLDED = 'fold', 'bent', 'rolled', 'weld', 'glued'  # sheet metal that is no longer flat when it is finished
STEP = r'(Saw round bar|Ground rod) Ø([\d.]+)(?:\. Cut|,) ([\d.]+) long|(Take) .+?, cut ()([\d.]+) long'  # how a part begins at the lathe
rows, out_of, EXTRA = [], [], {}
FAMILY, BLOCKS = {}, {}  # which plates a part comes from, and how large its block is in the milling programs
NO_BLOCK = {}  # part -> why its blank has no four flat sides that bars and clamps could hold


def kind(mat):
    """Family and grade to order for the material text of a part. Nobody guesses: a text without a rule is a fault."""
    for words, family, grade in GRADES:
        if re.search(words, mat.lower()):
            return family, grade
    raise ValueError(f'no rule for the material "{mat}": add it to GRADES in design/src/cutlist.py')


def dense(family, grade):
    """kg per mm3."""
    return next((v for k, v in LIGHT.items() if k in grade), RHO[family])


def allowance():
    """{part: [x, y, z]} what the block needs on top, so that something holds it while it is cut. It is faced off later.
    outlines.py says it for a vice. The mill cell holds its blanks with bars and needs less, often nothing: design/Mill/data/sides.csv. That table counts from the plates that one can buy,
    so a blank for the cell is as thick as its first program thinks, and nobody has to face it before.
    """
    out = {}
    for r in rd('Outlines/index.csv'):
        for s, mm in set(re.findall(r'side ([xyz])[+-]: take the block ([\d.]+) mm thicker', r['note'])):
            e = out.setdefault(r['key'], [0.0, 0.0, 0.0])
            e['xyz'.index(s)] = max(
                e['xyz'.index(s)], float(mm)
            )  # held on each side in turn, so the larger one is enough
    cell = {r['part'] for r in rd('Mill/data/parts_in_reach.csv')}
    out = {k: v for k, v in out.items() if k not in cell}
    for r in rd('Mill/data/sides.csv'):
        mm = float(r['extra']) or float(r['face']) * (r['stage'] == '0')  # stage 0 faces what the plate is thicker
        if r['part'] in cell and mm:
            axis = re.search(r'_([xyz])[pn]\.nc$', r['program'])[1]
            out.setdefault(r['part'], [0.0, 0.0, 0.0])['xyz'.index(axis)] = mm
    out.update(
        {k.split('_')[0]: v for k, v in out.items() if re.match(r'[HJ]\d+_', k)}
    )  # brackets and holders by number
    return out


def up(v, L):
    return next((s for s in L if s >= v - 0.011), None)


def sheet_mm(mat):
    """Thickness of the sheet, plate or strip that the text names, None if it names none."""
    m = re.search(
        r'(?:steel|sheet|plate|strip|pom|acrylic|g10,|epdm,|nbr|angle) (\d+(?:\.\d+)?) mm(?! rod)', mat.lower()
    )
    return float(m[1]) if m else None


@functools.lru_cache(maxsize=None)
def table(path, name):
    """{part: its rows} of a table."""
    out = {}
    for r in rd(path):
        out.setdefault(r[name], []).append(r)
    return out


def begins(key):
    """(word, diameter, sawn length) of the first step at the lathe, None if the part is not turned."""
    for r in table('Parts/lathe.csv', 'part').get(key, [])[:1]:
        if m := re.match(STEP, r['what']):
            return (m[1], float(m[2]), float(m[3])) if m[1] else (m[4], None, float(m[6]))
    return None


def axis_of(size, step=None, axis=None):
    """Along which side a round part lies, and its diameter. The lathe knows it, else the shape. The last way: two sides are equal."""
    if step:
        more = 3 if step[0].startswith('Saw') else 1
        near = min(range(3), key=lambda k: abs(size[k] + more - step[2]))
        axis = near if abs(size[near] + more - step[2]) < 0.06 else axis
    if axis is None:
        axis = min(range(3), key=lambda k: abs(size[(k + 1) % 3] - size[(k + 2) % 3]))
    side = [size[k] for k in range(3) if k != axis]
    return axis, max(side), abs(side[0] - side[1])


def line(grade, form, size, n, rho, work, who, share=1.0):
    """One line for n equal pieces. size: thickness, width, length, or diameter and length."""
    a, w, ln = size if len(size) == 3 else (size[0], '', size[1])
    volume = a * w * ln if w else math.pi / 4 * a * a * ln
    rows.append([grade, form, a, w and round(w, 1), round(ln, 1), n, volume * share * rho * n, work, who])


@functools.lru_cache(maxsize=None)
def thin_ends():
    """Made parts of the machines with turned steps, or with a stud or a thinner seat on one end. Their hole tables name the end."""
    studs = {(f.parent, r['item']) for f in (H / 'Machines').glob('*/holes.csv') for r in rd(f) if r['kind'] == 'stud'}
    made = {(m, r['no']) for m in {m for m, _ in studs} for r in rd(m / 'parts.csv') if r['make'] == 'MAKE'}
    turned = {f'{m}_{no}' for (m, no, _), (_, _, rod, _) in turnedends.table().items() if not rod}
    return turned | {f'{m.name}_{no}' for m, no in studs & made} | {f'{m}_{no}' for m, no in turnedends.rows_of_steps()}


def round_part(mat, size, n, who, key, step, axis):
    """A piece of round bar, or of a tube."""
    fam, grade = kind(mat)
    k, D, _ = axis_of(size, step, axis)
    ready = any(w in mat for w in READY)
    room = 0
    skin = re.search(r'with ([\d.]+) mm rubber', mat)
    NO_BLOCK[key] = 'its blank is round'
    if ready:  # the sizes in the text are bore, outside and sometimes the length
        D = max([math.ceil(D - 0.011), *num(mat)[:2]])
        line(
            mat,
            'tube or bush',
            (D, step[2] if step else size[k] + 1),
            n,
            RHO[fam],
            f'cut 1 mm longer, face both ends to {size[k]:g}',
            who,
            0.4,
        )
        return
    if skin:
        t = float(skin[1])
        line('NBR 70 Shore A', 'sheet', (t, size[k], math.pi * (D - t)), n, RHO['rubber'], 'cut to size, glue it round the core', who + '/rubber')  # fmt: skip
        D -= 2 * t
    seat = re.search(r'(?<![\w.])(\d+(?:\.\d+)?)h[69]\b', mat)
    thick = any(f'{m}_{no}' == key and e[0] == 'p6' and e[3] > D - 0.02 for (m, no, _), e in turnedends.table().items())
    if thick:
        grade, room = 'C45 bright', 0.5
        work = 'sawn, 3 mm longer, turn it: the outside h6, the end that is pressed in p6'
    elif 'h6' in grade and (D not in GROUND or seat and float(seat[1]) != D):
        grade = 'C45 bright'  # the ground seat is smaller than the part, or nobody stocks the rod
        work = f'sawn, 3 mm longer, turn it and grind {"the outside to h6" if not seat else "the seat " + seat[0]}'
        room = 0 if seat else 0.5  # the whole outside is ground, so the bar has to be thicker
    elif 'h6' in grade:
        work = (
            f'cut {step[2] - size[k] if step else 1:.2g} mm longer, face both ends'
            + ', turn the thinner end or the steps as drawn' * (key in thin_ends())
        )
    else:
        work = 'sawn, 3 mm longer to turn'
    s = max(up(D + room, ROUND) or 0, step[1] if step and step[0].startswith('Saw') else 0)
    if not s:
        out_of.append((who, mat, size))
        return
    more = 1 if 'h6' in grade else 3
    said = step and (
        more == 1 or step[0].startswith('Saw')
    )  # a rod that is now turned from bright bar needs more than its sheet says
    line(grade, 'round', (s, step[2] if said else size[k] + more), n, dense(fam, grade), work, who)


def flat_parts(mat, size, n, who, key, cm3):
    """Sheet metal: its flat blanks, True if this is one. A sheet that is no longer flat needs a line in inputs/flat_blanks.csv, because only its drawing knows how it unfolds."""
    fam, grade = kind(mat)
    t, rho = sheet_mm(mat), dense(fam, grade)
    B = table('inputs/flat_blanks.csv', 'part').get(key, [])
    for r in B:
        if any(abs(a - b) > 0.11 for a, b in zip(sorted(num(r['size'])), sorted(size))):
            raise ValueError(f"{who} is {size} now, and inputs/flat_blanks.csv has the blank for {r['size']}")
        a, w, ln = (float(r[k]) for k in ('thickness_mm', 'width_mm', 'length_mm'))
        w, ln = sorted((w, ln))
        line(
            grade, 'sheet' if a <= 6 else 'flat', (a, w, ln), n, rho, r['work'], who + (r['piece'] and '/' + r['piece'])
        )
    if B:
        return True
    if m := re.search(r'angle (\d+)x(\d+)x(\d+)', mat):
        A, B_, t = sorted((float(m[1]), float(m[2])), reverse=True) + [float(m[3])]
        k = min(
            (k for k in range(3) if fits_in([size[j] for j in range(3) if j != k], (A, B_))), key=lambda k: -size[k]
        )
        line(
            f'{grade} angle {m[1]}x{m[2]}x{m[3]}',
            'angle',
            (t, A, size[k]),
            n,
            rho,
            'cut to length, 0/+0.5',
            who,
            (A + B_ - t) / A,
        )
        return True
    if t is None or min(size) <= t + 0.11 and not any(w in mat for w in FOLDED):
        return False
    if m := re.search(r' [\d.]+ mm, rolled', mat):
        k, D, _ = axis_of(size)
        w, ln = sorted((size[k], math.pi * (D - t)))
        line(grade, 'sheet', (t, w, ln), n, rho, 'cut to size, bend it round', who)
        return True
    if 'glued' in mat:
        glued(size, t, cm3, grade, rho, n, who)
        return True
    raise ValueError(
        f'{who}: {size} is not flat, and "{mat}" says sheet. Its flat blank is missing in inputs/flat_blanks.csv'
    )


def fits_in(part, stock):
    return all(a <= b + 0.011 for a, b in zip(sorted(part), sorted(stock)))


def glued(size, t, cm3, grade, rho, n, who):
    """A box of five panels, open on one side: one panel as large as the box, and four walls on it. Another box is listed as one sheet with 15 % for the cuts, its drawing has the panels."""
    for k in sorted(range(3), key=lambda k: size[k]):
        a, b = sorted((size[j] for j in range(3) if j != k), reverse=True)
        deep = size[k] - t
        P = [
            ('back', b, a),
            ('wall1', deep, a),
            ('wall2', deep, a),
            ('wall3', deep, b - 2 * t),
            ('wall4', deep, b - 2 * t),
        ]
        if abs(sum(w * ln for _, w, ln in P) * t / 1000 / cm3 - 1) < 0.03:
            for name, w, ln in P:
                line(grade, 'sheet', (t, *sorted((w, ln))), n, rho, 'cut to size, glue', f'{who}/{name}')
            return
    long = max(size)
    line(
        grade,
        'sheet',
        (t, long, max(long, 1.15 * cm3 * 1000 / t / long)),
        n,
        rho,
        'cut the panels of its drawing, glue',
        who,
    )


def add(mat, size, n, who, bar=False, key='', axis=None, cm3=0.0):
    """One piece: material, size x y z, how many, for what, turned from round bar, its name in the milling programs, the side along which it was turned, its volume."""
    fam, grade = kind(mat)
    if len(size) < 3 or min(size) <= 0:
        out_of.append((who, mat, size))
        return
    d = sorted(size)
    if 'dowel pin' in mat:
        line(
            grade, 'ready', tuple(num(mat)[:2]), n, RHO['steel'], 'bought ready with the small parts of the order', who
        )
        NO_BLOCK[key] = 'its blank is round'
        return
    if 'rack' in grade:
        FAMILY[key] = fam
        line(
            grade,
            'rack',
            tuple(d),
            n,
            RHO['steel'],
            'cut to length from the rack bars of the order, not bought again',
            who,
        )
        return
    step, t = begins(key), sheet_mm(mat)
    flat = t is not None and 'rubber' not in mat  # a washer has steps for the lathe, and it still comes out of a sheet
    if (
        any(k in mat for k in READY)
        or not flat
        and 'shim' not in mat
        and (step or bar and axis_of(size, step, axis)[2] < 0.02)
    ):
        round_part(mat, size, n, who, key, step, axis)
        return
    if 'h6' in grade:
        grade = 'C45 bright'  # ground rod is round
    more = EXTRA.get(key, (0, 0, 0))
    if key:
        FAMILY[key] = fam  # also of folded parts: the tables of the mills still cut those from a block
    if flat_parts(mat, size, n, who, key, cm3):
        return
    if key:
        size = as_block(size, key)
    a, w, ln = sorted(p + q for p, q in zip(size, more))
    s = up(a, THIN) or up(a, PLATE.get(fam, PLATE['steel']))
    if t and key not in BLOCKS and abs(a - t) <= 0.11:
        s = t  # the text names the sheet, and no milling program counts on another one
    if not s:
        out_of.append((who, mat, size))
        return
    work = 'sawn to size, 0/+0.5'
    if s - a > 0.02 or any(more):
        work += f', finished size {"x".join(f"{v:g}" for v in d)}'
    if any(more):
        work += ', more to hold it, faced off last'
    thin = s < 1 or s <= 3 and 'bright' not in grade or 'strip' in grade
    form = 'sheet' if thin else 'flat' if w <= 60 and ln > 1.5 * w else 'plate'
    line(grade, form, (s, w, ln), n, dense(fam, grade), work, who)


def collect():
    """Fills rows, out_of and FAMILY."""
    S = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))
    welded = {(r['machine'], r['part']) for r in rd('data/welds.csv')}
    blank = {
        (r['machine'], r['part'], r['piece']): num(r['blank']) for r in rd('Parts/weld_pieces.csv')
    }  # with metal to spare for the milling after the welding
    light = {r['no'] for r in rd('Frame/light.csv')}
    for p in sorted((H / 'Machines').glob('*/parts.csv')) + [H / 'Frame/parts.csv']:
        m = p.parent.name
        P = {q['id']: q for q in S[m]['parts']} if m in S else {}
        for r in rd(p.relative_to(H)):
            if r['make'] != 'MAKE' or m == 'Frame' and r['no'] in light or not float(r['kg'] or 0):
                continue  # the slab stands there already
            if any(k in r['grade'] for k in SKIP):
                out_of.append((f"{m} {r['no']}", r['grade'], r['size']))
                continue
            n, ids = 32 if m == 'N02' else 1, r['ids'].split()
            if (m, r['no']) in welded:
                NO_BLOCK[f"{m}_{r['no']}"] = 'it is welded, not a block'
                for i in ids:
                    k = 'xyz'.find(P[i]['shape'][0])
                    add(r['grade'], blank[m, r['no'], i], n, f"{m} {r['no']}/{i}", k >= 0, axis=k if k >= 0 else None)
            else:
                k = (
                    'xyz'.find(P[ids[0]]['shape'][0])
                    if len(ids) == 1 and ids[0] in P
                    else turnedends.rows_of_steps().get((m, r['no']), (-1,))[0]
                )
                add(
                    r['grade'], num(r['size'])[:3], n, f"{m} {r['no']}", k >= 0, f"{m}_{r['no']}", k if k >= 0 else None
                )
    for f, who in (
        ('Slides/slides.csv', 'name'),
        ('Slides/own.csv', 'name'),
        ('Units/units.csv', 'name'),
        ('Units/feeds.csv', 'name'),
    ):
        for r in rd(f):
            if any(k in r['material'] for k in SKIP):
                out_of.append((r[who], r['material'], r['size']))
                continue
            bar = bool(re.search(r'turned|pin|rod|h[69]\b|^steel.* rubber', r['material']))
            add(r['material'], num(r['size'])[:3], int(float(r.get('number') or 1)), r[who], bar, r[who], cm3=float(r['volume_cm3']))  # fmt: skip
    for r in rd('Stages/stageparts.csv'):
        if 'PETG' in r['note']:
            continue
        mat = 'steel C45 h6' if r['role'] == 'pulley shaft' else r['note'].split(',')[0]
        add(mat, num(r['size'])[:3], 1, r['name'], r['role'] in TURNED, r['name'])
    for r in rd('Stages/adapters.csv'):
        if r['size']:
            add(r['material'], num(r['size'])[:3], 1, f"bracket {r['no']}", key=r['no'])
    for r in rd('Holders/holders.csv'):
        if r['material'].startswith('alum'):
            add(r['material'], num(r['size'])[:3], int(r['quantity']), f"holder {r['no']}", key=r['no'])
    for r in rd('Programs/index.csv'):
        if (
            r['machine'] == 'Jigs'
        ):  # the grade that Mill/src/work.py cuts them in, and always a plate of this thickness, however narrow the end is
            b, a, t = num(r['block'])[:3]
            rows.append(['EN AW-6082-T6', 'flat' if min(a, b) <= 60 and max(a, b) > 1.5 * min(a, b) else 'plate', t, min(a, b), max(a, b), 1, a * b * t * RHO['aluminium'], 'sawn to size, 0/+0.5', f"Jigs {r['part']}"])  # fmt: skip
    NO_BLOCK.pop('', None)  # a round piece of a welded part, which is in the list as a whole


def as_block(size, key):
    """The size that the milling programs think of. Some tables of parts only have whole millimetres."""
    if not BLOCKS:
        for r in rd('Mill/data/work.csv'):
            b = float(r['x']), float(r['y']), float(r['z']) - float(r['face'] or 0) - float(r['extra'] or 0)
            if '_f_' not in r['program']:
                BLOCKS.setdefault(r['part'], sorted(b))
                BLOCKS.setdefault(r['part'].split('_')[0], sorted(b)) if re.match(r'[HJ]\d+_', r['part']) else None
    if key not in BLOCKS or any(abs(a - b) > 1 for a, b in zip(sorted(size), BLOCKS[key])):
        return size
    new = dict(zip(sorted(range(3), key=lambda i: size[i]), BLOCKS[key]))
    return [new[i] for i in range(3)]


def plates():
    """{part: thicknesses that one can buy} for all parts with milling programs."""
    if not FAMILY:
        collect()
    return {k: PLATE.get(f, PLATE['steel']) for k, f in FAMILY.items()}


def no_blocks():
    """{part: why} of blanks without four flat sides. A flat clamp touches a round one along a line and pushes it out, and the probe would find its middle wrong."""
    if not FAMILY:
        collect()
    return NO_BLOCK


OWN = (  # the look at the finished list has its own words: what the text of a part says, what its stock has to say, kg/dm3
    ('stainless', r'1\.4301', 7.85),
    ('4310|shim|spring steel', r'1\.4310', 7.85),
    ('dowel pin', 'dowel pin', 7.85),
    (r'\brack\b', r'\brack\b', 7.85),
    ('silver steel', r'1\.2210', 7.85),
    ('hardened', r'hardened|1\.2842', 7.85),
    ('acrylic', 'acrylic', 1.19),
    ('polycarbonate', 'polycarbonate', 1.2),
    ('sponge', 'sponge', 0.15),
    ('polyurethane', 'polyurethane', 0),
    ('^(rubber|nbr)', 'NBR', 1.2),
    ('bronze', 'bronze', 0),
    ('copper|cw004', 'CW004A', 8.9),
    (r'\bpom\b|acetal', 'POM', 1.41),
    ('g10', 'G10', 1.9),
    ('borosilicate', 'borosilicate', 2.3),
    ('7075', '7075', 2.7),
    ('5083', '5083', 2.7),
    ('5754', '5754', 2.7),
    ('6060', '6060', 2.7),
    ('^alu.* tube', 'tube', 0),
    ('^en aw|^alu', '6082', 2.7),
    ('^steel tube', 'tube', 0),
    ('bright(?!.*c45)|drawn', 'bright', 7.85),
    ('c45', 'C45', 7.85),
    ('^steel|^s2[37]5', 'S275|C45', 7.85),
)


@functools.lru_cache(maxsize=None)
def drawn():
    """{name: (material, size, pieces, volume in cm3 or 0, slack)} of every part that comes from stock, straight from the tables of the parts, not from collect().
    slack: mm that a size may be too large. The tables of the stages have whole millimetres, the milling programs do not.
    """
    out, light = {}, {r['no'] for r in rd('Frame/light.csv')}
    weld = C.defaultdict(list)
    for r in rd('Parts/weld_pieces.csv'):
        weld[r['machine'], r['part']].append(r)
    for p in [*sorted((H / 'Machines').glob('*/parts.csv')), H / 'Frame/parts.csv']:
        m = p.parent.name
        for r in rd(p.relative_to(H)):
            if r['make'] == 'MAKE' and float(r['kg'] or 0) and not (m == 'Frame' and r['no'] in light):
                for w in weld.get((m, r['no']), [None]):
                    name = f"{m} {r['no']}" + (f"/{w['piece']}" if w else '')
                    out[name] = r['grade'], num(w['finished'] if w else r['size'])[:3], 32 if m == 'N02' else 1, 0
    for f in ('Slides/slides', 'Slides/own', 'Units/units', 'Units/feeds'):
        for r in rd(f + '.csv'):
            out[r['name']] = r['material'], num(r['size'])[:3], int(float(r.get('number') or 1)), float(r['volume_cm3'])
    for r in rd('Stages/stageparts.csv'):
        out[r['name']] = r['note'].split(',')[0] + ' printed' * ('PETG' in r['note']), num(r['size'])[:3], 1, 0
    for r in rd('Stages/adapters.csv'):
        if r['size']:
            out[f"bracket {r['no']}"] = r['material'], num(r['size'])[:3], 1, 0
    for r in rd('Holders/holders.csv'):
        if r['material'].startswith('alum'):
            out[f"holder {r['no']}"] = r['material'], num(r['size'])[:3], int(r['quantity']), 0
    for r in rd('Programs/index.csv'):
        if r['machine'] == 'Jigs':
            out[f"Jigs {r['part']}"] = 'EN AW-6082-T6', num(r['block'])[:3], 1, 0
    whole = {r['name'] for r in rd('Stages/stageparts.csv')} | {f"bracket {r['no']}" for r in rd('Stages/adapters.csv')}
    return {k: (*v, 0.51 if k in whole else 0.11) for k, v in out.items() if not any(w in v[0] for w in SKIP)}


@functools.lru_cache(maxsize=None)
def asked(name):
    """(length, largest turned diameter) in mm that the steps at the lathe ask for, 0 where they ask for none."""
    steps = [r['what'] for r in table('Parts/lathe.csv', 'part').get(name, [])]
    m = re.search(r'([\d.]+) long', steps[0]) if steps else None
    return float(m[1]) if m else 0.0, max((float(d) for s in steps for d in re.findall(r'Turn line \d+: Ø(\d+(?:\.\d+)?)', s)), default=0.0)  # fmt: skip


def fault(r, mat, size, cm3, asks, alone, slack):
    """What is wrong with one line of the list for one of its parts. alone: the part is this one piece. Words, '' if all is well."""
    f, (step, turned) = lambda k: float(r[k] or 0), asks
    a, w, ln, form = f('thickness_or_diameter_mm'), f('width_mm'), f('length_mm'), r['form']
    want = next(((g, rho) for words, g, rho in OWN if re.search(words, mat.lower())), None)
    if not want:
        return f'"{mat}" is a material that the look at the list does not know'
    if alone and not re.search(want[0], r['material']):
        return f"its sheet says {mat}, the list says {r['material']}"
    named, d = sheet_mm(mat), sorted(size)
    if re.match('(tube|ready|angle|rack)', form):
        least = num(mat)[1] if form == 'ready' else step or d[0] + 0.9 if form.startswith('tube') else d[2]
        return '' if ln >= least - 0.06 else f'{ln:g} mm is too short'
    rho, kg = (want[1] if alone else None), f('kg') / max(int(r['pieces']), 1)
    big = (math.pi / 4 * a * a if form == 'round' else a * w) * ln
    if rho and abs(kg - big * rho * 1e-6) > 0.02 * kg + 0.0006:
        return f'{kg:g} kg, and a piece of this size weighs {big * rho * 1e-6:.3g}'
    if form == 'round':
        core = re.search(r'with ([\d.]+) mm rubber', mat)
        size = [v - 2 * float(core[1]) * (v < max(size)) for v in size] if core else size
        if not any(max(size[k - 1], size[k - 2]) <= a + 0.011 and size[k] + 0.9 <= ln for k in range(3)):
            return f'Ø{a:g}, {ln:g} long is too small for {"x".join(f"{v:g}" for v in size)}'
        if ln < step - 0.06:
            return f'{ln:g} long, and its sheet asks for {step:g}'
        if a < turned - 0.011 and not core:
            return f'Ø{a:g}, and its sheet turns Ø{turned:g}'
        if 'ground' in r['material'] and '2210' not in r['material'] and a not in GROUND:
            return f'nobody stocks a ground rod Ø{a:g}'
        return ''
    bent = named is not None and d[0] > named + 0.11
    if alone and not bent and any(s < p - slack for s, p in zip(sorted((a, w, ln)), d)):
        return f'{a:g}x{w:g}x{ln:g} is smaller than the part, {"x".join(f"{v:g}" for v in d)}'
    if alone and d[0] < 0.95 and not bent and a > 1.1 * d[0] + 0.011:
        return f'{a:g} mm thick, and the part is a strip of {d[0]:g}'
    if bent and alone and cm3 and big / 1000 > 2.6 * cm3:
        return f'a block of {big / 1000:.0f} cm3 for sheet metal of {cm3:g}'
    return ''


def wrong(T):
    """What is wrong with the finished list: stock against the size, the material and the first step at the lathe of every part."""
    D, bad, seen, metal = drawn(), [], C.Counter(), C.Counter()
    for r in T:
        for who in r['for'].split('; '):
            name = who if who in D else who.split('/')[0]
            if name not in D:
                bad.append(f'{r["no"]}: nobody knows {who}')
                continue
            seen[who] += 1
            mat, size, _, cm3, slack = D[name]
            rubber = who.endswith('/rubber')
            metal[name] += (
                f_(r['thickness_or_diameter_mm']) * f_(r['width_mm']) * f_(r['length_mm']) / 1000 * (not rubber)
            )
            if not rubber and (w := fault(r, mat, size, cm3, asked(name), who == name, slack)):
                bad.append(f"{r['no']} {who}: {w}")
        if sum(D[k][2] for w in r['for'].split('; ') if (k := w if w in D else w.split('/')[0]) in D) != int(
            r['pieces']
        ):
            bad.append(f"{r['no']}: {r['pieces']} pieces, and its parts are another number")
    pieces = C.defaultdict(list)
    for w in seen:
        pieces[w if w in D else w.split('/')[0]].append(w)
    for name, (mat, _, _, cm3, _) in D.items():
        own = pieces[name]
        if not own:
            bad.append(f'{name} is on no line')
        elif any(seen[w] > 1 for w in own):
            bad.append(f'{name} is on two lines')
        elif own != [name] and cm3 and 'rubber' not in mat and metal[name] < 0.97 * cm3:
            bad.append(f'{name}: its pieces are {metal[name]:.1f} cm3 together, the part has {cm3:g}')
    return bad


def f_(v):
    return float(v or 0)


def planted(T):
    """(what, the list with this mistake) for the test."""

    def put(name, **new):
        Y = copy.deepcopy(T)
        for r in Y:
            if name in r['for'].split('; '):
                r.update({k: v(r) if callable(v) else v for k, v in new.items()})
                return Y
        raise KeyError(name)

    a, w, ln = 'thickness_or_diameter_mm', 'width_mm', 'length_mm'
    yield 'a tail roller with diameter and length swapped', put(
        'feeds_N18_F6_1a_tail_roller', **{a: '28', ln: '17.8', 'kg': '0.123'}
    )
    yield 'a ring from a bar that is too thin', put(
        'C-Board-production_Z3_Brake_lift_stage-1_centring_ring', **{a: '35', 'kg': '0.0623'}
    )
    yield 'a shaft without the 3 mm that its sheet asks for', put(
        'A-Lead-comb_Z3_braked_Z_servo_pulley_shaft', **{ln: '51'}
    )
    yield 'a ground rod that nobody stocks', put(
        'units_H-Assembly-jig_R7_-25_spindle', **{a: '9.6', 'material': 'C45 ground, h6', 'kg': '0.105'}
    )
    yield 'a plate thinner than the part', put(
        'A-Datum-press 001', **{a: '12', 'kg': lambda r: str(f_(r['kg']) * 12 / f_(r[a]))}
    )
    yield 'stainless steel out of S275JR', put('feeds_N08_F6_cover_plate', material='S275JR')
    yield 'a dry box of steel', put('feeds_H-Polymer_F7_lid', material='S275JR')
    yield 'a sponge out of solid rubber', put('feeds_N17_cup_pad', material='NBR 70 Shore A')
    yield 'a roller of solid rubber', put('feeds_N01_F4_a_drive_roller', material='NBR 70 Shore A')
    yield 'a dowel pin turned from S275JR', put('feeds_N13_toggle_0_pin', material='S275JR')
    yield 'a rack out of plain steel', put('N09_Y1_Linear_motor_trackL_rack', material='C45 bright')
    yield 'a slide out of another alloy', put('A-Datum-press_X1_Linear_servo-1_housing', material='EN AW-6082-T6')
    yield 'a rail out of C45', put('A-Datum-press_Y2_Linear_motor_rail', material='C45')
    yield 'foil as sheet of 1 mm', put('N16 022', **{a: '1', 'kg': lambda r: str(f_(r['kg']) / 0.12)})
    yield 'a folded cover milled from a block', put(
        'feeds_N17_X1_cover', **{a: '50', w: '70', ln: '757', 'kg': '7.154'}
    )
    yield 'polycarbonate as heavy as aluminium', put('N17 021', kg=lambda r: str(f_(r['kg']) * 2.5 / 1.2))
    yield 'a welded part without its wall', [r | {'for': r['for'].replace('hanger/2', 'hanger/9')} if 'hanger/2' in r['for'] else r for r in T if 'hanger/1' not in r['for']]  # fmt: skip
    yield 'a part is forgotten', [r for r in T if 'feeds_N12_jacks_rod' not in r['for']]
    yield 'a part is there twice', [*T, next(r for r in T if 'feeds_N12_jacks_rod' in r['for'])]
    yield 'a piece for nobody', [*T, dict(T[0], no='C9999', **{'for': 'N07 999'})]
    yield 'a piece too many', put('feeds_N12_jacks_rod', pieces='2')


def test():
    """Does the look notice planted mistakes, and does an unknown material stop the list?"""
    T = saved()
    blind = [f'the list itself: {b}' for b in wrong(T)[:20]]
    n = 0
    for what, Y in planted(T):
        n += 1
        if not wrong(Y):
            blind.append(what)
    for mat in ('titanium grade 5', 'EN AW-2017', 'cast iron', 'PEEK', ''):  # each of them was S275JR or 6082 before
        n += 1
        try:
            blind.append(f'"{mat}" becomes {kind(mat)[1]}')
        except ValueError:
            pass
    print(f'{n} planted mistakes, not noticed: {len(blind)}')
    return [(b,) for b in blind]


def saved():
    return rd('Parts/cut_list.csv')


def main():
    EXTRA.update(allowance())
    collect()
    G = C.OrderedDict()
    for g, form, t, w, l, n, kg, work, who in sorted(
        rows, key=lambda r: (r[0], r[1], r[2] or 0, r[3] or 0, r[4], r[7])
    ):
        e = G.setdefault((g, form, t, w, l, work), [0, 0.0, []])
        e[0] += n
        e[1] += kg
        e[2].append(who)
    f, path = io.StringIO(), H / 'Parts/cut_list.csv'
    w_ = csv.writer(f)
    w_.writerow('no,material,form,thickness_or_diameter_mm,width_mm,length_mm,pieces,kg,cut,for'.split(','))
    for i, ((g, form, t, w, l, work), (n, kg, who)) in enumerate(G.items(), 1):
        w_.writerow(
            [f'C{i:04d}', g, form, t and f'{t:g}', w and f'{w:g}', f'{l:g}', n, round(kg, 3), work, '; '.join(who)]
        )
    text = f.getvalue().replace('\r\n', '\n')
    if '--check' in sys.argv:
        old = path.read_text(encoding='utf-8') != text
        bad = wrong(saved())
        print(
            'Parts/cut_list.csv is',
            'OLD: run src/cutlist.py' if old else 'up to date',
            f'| stock that does not fit its part: {len(bad)}',
        )
        return [('Parts/cut_list.csv', 'is old')] * old + [(b,) for b in bad]
    path.write_text(text, encoding='utf-8', newline='')
    kg = C.Counter()
    face = C.Counter()
    for r in rows:
        kg[r[0]] += r[6]
        face['finished' in r[7]] += r[5]
    print({k: round(v) for k, v in kg.most_common()})
    print('pieces', sum(r[5] for r in rows), 'to face', face[True], 'lines', len(G), 'not listed', len(out_of))
    return [q for q in out_of if not any(k in q[1] for k in SKIP)]


if __name__ == '__main__':
    o = test() if '--test' in sys.argv else main()
    [print('wrong:' if {'--check', '--test'} & {*sys.argv} else 'no stock size:', *q) for q in o]
    sys.exit(1 if o else 0)
