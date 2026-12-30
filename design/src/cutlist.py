"""Cut list: every piece of metal and plastic to order, with its stock size. Writes Parts/cut_list.csv.

    python -B src/cutlist.py [--check]   --check: is the saved list still the one that comes out?

The milling programs start from a block with the finished outside size, or some millimetres thicker where the vice needs them. So a piece is ordered sawn to size
(0 to +0.5 mm) in the next stock thickness, and faced when that is more than the finished size. Welded parts are listed piece by piece. The light frame has its own list, Frame/light_cuts.csv.
Stock sizes are common metric sizes, not yet confirmed by a supplier.
"""

import csv, io, re, json, math, sys, pathlib, collections as C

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
RHO = {'aluminium': 2.7e-6, 'steel': 7.85e-6, 'plastic': 1.41e-6, 'copper': 8.9e-6, 'rubber': 1.2e-6, 'glass': 2.3e-6}
SKIP = ('printed', 'key', 'scoring', 'bought')  # not from bar or plate, or on another list
READY = ('tube', 'bush')  # bought in the finished section and cut to length
TURNED = ('bearing sleeve', 'centring ring', 'pulley shaft', 'reducing bush', 'line shaft', 'output hub')
rows, out_of, EXTRA = [], [], {}
FAMILY, BLOCKS = {}, {}  # which plates a part comes from, and how large its block is in the milling programs
NO_BLOCK = {}  # part -> why its blank has no four flat sides that bars and clamps could hold


def kind(mat):
    m = mat.lower()
    if 'en aw' in m or 'alumin' in m:
        return 'aluminium', (
            'EN AW-7075-T6' if '7075' in m else 'EN AW-5083 milled plate' if '5083' in m else 'EN AW-6082-T6'
        )
    if 'cw0' in m or 'copper' in m:
        return 'copper', 'CW004A half hard'
    if 'pom' in m or 'acetal' in m:
        return 'plastic', 'POM-C natural'
    if 'polycarb' in m:
        return 'plastic', 'polycarbonate, clear'
    if 'g10' in m:
        return 'plastic', 'G10/FR-4 glass laminate'
    if 'nbr' in m or 'rubber' in m or 'polyureth' in m:
        return 'rubber', 'NBR 70 Shore A'
    if 'boros' in m:
        return 'glass', 'borosilicate, ground edge'
    if '1.4310' in m or 'shim' in m:
        return 'steel', 'EN 1.4310 spring strip'
    if 'hardened' in m:
        return 'steel', 'tool steel strip 1.2842' if '1 mm' in m else 'hardened rod, h6'
    if re.search(r'\dh6|h6', m):
        return 'steel', 'C45 ground, h6'
    if 'bright' in m or 'c45' in m or 'drawn' in m or 'rack' in m or 'turned' in m:
        return 'steel', 'C45 bright' if 'bright' not in m else 'S235 bright flat'
    return 'steel', 'S275JR'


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


def add(mat, size, n, who, bar=False, key=''):
    """One piece: material, size x y z, how many, for what, turned from round bar, its name in the milling programs."""
    fam, grade = kind(mat)
    if len(size) < 3 or min(size) <= 0:
        out_of.append((who, mat, size))
        return
    d = sorted(size)
    if any(k in mat for k in READY):
        fam = next(
            (f for w, f in (('steel', 'steel'), ('alu', 'aluminium'), ('bronze', 'copper')) if w in mat), 'plastic'
        )
        ln = d[0] if abs(d[1] - d[2]) < 0.6 < abs(d[0] - d[1]) else d[2]
        rows.append([mat, 'tube or bush', '', '', ln, n, 0.3 * math.prod(d) * RHO[fam] * n, 'cut to length', who])
        NO_BLOCK[key] = 'its blank is round'
        return
    if bar:  # two equal sides are the diameter
        eq, ln = (d[0], d[2]) if abs(d[0] - d[1]) < 0.02 else (d[2], d[0])
        s, ground = up(eq, ROUND), 'h6' in grade
        if s:
            ln = round(ln + (0 if ground else 2), 1)
            work = 'cut to length' if ground else 'sawn, 2 mm longer to turn'
            rows.append([grade, 'round', s, '', ln, n, math.pi / 4 * s * s * ln * RHO[fam] * n, work, who])
            NO_BLOCK[key] = 'its blank is round'
            return
    more = EXTRA.get(key, (0, 0, 0))
    if key:
        FAMILY[key] = fam
        size = as_block(size, key)
    t, w, ln = sorted(a + b for a, b in zip(size, more))
    s = up(t, PLATE.get(fam, PLATE['steel']))
    if not s:
        out_of.append((who, mat, size))
        return
    work = 'sawn to size, 0/+0.5'
    if s - t > 0.02 or any(more):
        work += f', finished size {"x".join(f"{v:g}" for v in d)}'
    if any(more):
        work += ', more to hold it, faced off last'
    form = 'flat' if w <= 60 and ln > 1.5 * w else 'plate'
    rows.append([grade, form, s, round(w, 1), round(ln, 1), n, s * w * ln * RHO[fam] * n, work, who])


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
                    add(
                        r['grade'],
                        blank[m, r['no'], i],
                        n,
                        f"{m} {r['no']}/{i}",
                        P[i]['shape'] in ('x', 'y', 'z'),
                    )
            else:
                add(
                    r['grade'],
                    num(r['size'])[:3],
                    n,
                    f"{m} {r['no']}",
                    len(ids) == 1 and ids[0] in P and P[ids[0]]['shape'] in ('x', 'y', 'z'),
                    f"{m}_{r['no']}",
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
            add(
                r['material'],
                num(r['size'])[:3],
                int(float(r.get('number') or 1)),
                r[who],
                bool(re.search('turned|pin|rod|h6', r['material'])),
                r[who],
            )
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
        print('Parts/cut_list.csv is', 'OLD: run src/cutlist.py' if old else 'up to date')
        return [('Parts/cut_list.csv', 'is old')] if old else []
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
    o = main()
    [print('no stock size:', *q) for q in o]
    sys.exit(1 if o else 0)
