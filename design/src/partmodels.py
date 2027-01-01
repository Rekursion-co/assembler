"""One STEP file for each made part of the first line and of its cells, for a workshop that programs its own machines. The files do not belong in git.

    python design/src/partmodels.py FOLDER            builds every solid and writes FOLDER/index.csv. Needs FreeCAD
    python design/src/partmodels.py FOLDER --keep     the same with the solids of brackets, drives, holders, slides and units that are there already. Only to try this script
    python design/src/partmodels.py FOLDER --index    measures the solids of the folder again and writes its index
    python design/src/partmodels.py FOLDER --check    looks at a finished folder only: is every part there, once, with the size and the weight of the lists?
    python design/src/partmodels.py FOLDER --test     plants faults in a copy of the index, and each has to be noticed

The solids come from the same scripts that make the drawings, so model and sheet cannot differ in shape. Threads are drawn as the hole of their tap drill:
size, depth, fit and finish of every hole stand on the sheet, and the sheet counts. MODEL_WORKERS says how many FreeCAD processes run at a time, 3 without it.
"""

import collections as C, csv, json, math, os, pathlib, re, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / 'src'))
import hoods, ownmotors, ownparts, vacuum  # noqa: E402

FC = os.environ.get('FREECAD_PYTHON', 'C:/Program Files/FreeCAD 26.3/bin/python.exe')
N = int(os.environ.get('MODEL_WORKERS', '3'))
CELLS = {'Motors': 'motor cell', 'Mill': 'mill cell', 'Lathe': 'lathe cell', 'Gauge': 'gauge cell', 'Linear': 'own linear unit', 'Mill/pallet': 'pallets of the mill cell', 'Mill/clip': 'tool clip of the mill cell'}  # fmt: skip
OWN = {'T1': '../electronics/T1/holders', 'G1': '../electronics/G1/holders', 'I1': '../electronics/I1/holders'}
# g/cm3 by the first word of the material that fits, in this order
DENSITY = [('M270', 7.65), ('plastic with PTFE', 1.6), ('bronze', 8.8), ('glass fibre', 1.85), ('epoxy', 1.6), ('polyurethane', 1.2), ('S\\d{3}|steel|C45|Cf53|ISO 8734|hexagon key|1\\.\\d{4}|spring|HSS|42CrMo|100Cr6', 7.85), ('EN AW|alumin', 2.7), ('polycarb|\\bPC\\b', 1.2), ('brass|CW\\d', 8.5), ('copper|Cu-', 8.96), ('PETG', 1.27), ('ASA', 1.07), ('PA12|nylon|PA6', 1.03), ('POM', 1.41), ('PTFE', 2.2), ('PEEK', 1.31), ('acryl|PMMA', 1.19), ('GPO|G10|FR4', 1.85), ('mineral', 2.3), ('borosilicate', 2.23), ('EPDM sponge', 0.14), ('plywood', 0.68), ('NBR|silicone|rubber|PU ', 1.2), ('ferrite', 5.0)]  # fmt: skip
# a flat of these parts runs on into the round beside it, on the sheet and in the model, so they weigh up to 4 g or 4 % more than their two pieces
RUN_ON = ('H-Form-press_012', 'N11_012')
INDEX = [
    'part',
    'place',
    'pieces',
    'material',
    'drawing',
    'page',
    'model',
    'size_mm',
    'cm3',
    'kg',
    'solids',
    'valid',
    'note',
]


def rd(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def density(material):
    return next((d for w, d in DENSITY if re.search(w, material, re.I)), None)


def run(jobs):
    """Runs the commands, N at a time. A process that fails stops everything: half a set of models is worse than none."""
    jobs, busy = list(jobs), []
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    while jobs or busy:
        while jobs and len(busy) < N:
            q = [str(x) for x in jobs.pop(0)]
            log = tempfile.TemporaryFile()
            busy.append((q, subprocess.Popen([FC, '-B', '-W', 'ignore', *q], stdout=log, stderr=log, env=env), log))
        q, p, log = busy.pop(0)
        if p.wait():
            log.seek(0)
            sys.exit(f'{" ".join(q)}\n{log.read().decode("utf-8", "replace")[-1500:]}')


def own(place, no):
    return f"{re.sub(r'[^A-Za-z0-9_]+', '_', place).strip('_')}__{no}"


def rows_of(p):
    """The rows of equal holes, pockets and grooves of a part, as shapes to cut. Its sheet has one line for each row, so its solid for the sheet leaves them out."""
    out = []
    for q in p.patterns:
        for a in q.at - p.lo:  # the solid counts from the corner of the part
            if q.box:
                out.append(['box', [float(v) for v in a], [float(v) for v in a + q.size], 0, 0])
                continue
            way = q.way / abs(q.way).max()
            for d, deep in ((q.dia, q.deep), (q.head, q.sunk)):
                if d:  # begins 0.5 mm over the face, so that no skin is left
                    out.append(['rod', [float(v) for v in a - 0.5 * way], [float(v) for v in a + deep * way], d / 2, 0])
    return out


def cells():
    """The sheets of the cells: number and page of each group of equal parts, and its solid as boxes, rounds and holes."""
    import cellfix, cellparts as cp, cellsheets as cs

    todo, rows = {}, []
    for name in CELLS:
        by = {r['parts'].split(' + ')[0]: r for r in rd(f'{name}/build/cut_list.csv')}
        cell = cp.Cell(name)
        for Q in cs.family(cell, cellfix.Fixings(cell)):
            r = by.pop(Q[0].name, None)
            if r is None and Q[0].make == 'buy':
                continue  # a bought screw whose ends a shop turns after our sheet
            if r is None:
                sys.exit(
                    f'{name}: {Q[0].name} is not in its cut list. Make the sheets again: python design/src/cellsheets.py {name}'
                )
            # two sets of sheets may use the same number
            todo[own(CELLS[name], r['no'])] = Q[0].solid | dict(cut=Q[0].solid['cut'] + rows_of(Q[0]))
            rows.append(dict(part=r['no'], place=CELLS[name], pieces=r['pieces'], material=r['material'], drawing=f'{name}/build/drawings.pdf', page=r['page'], note=r['parts'], listed=r['finished_kg']))  # fmt: skip
        if by:
            sys.exit(f'{name}: no shape for {", ".join(by)}')
    return todo, [dict(r, model=model(r)) for r in rows]


def supply():
    """Tank and foot of the vacuum supply, collar, branch piece and bench hood of the extraction."""
    return [dict(r, model=model(r)) for r in vacuum.made() + hoods.made()]


def motors():
    """The made parts of our own motors. Wire, winding and what is poured by hand have no model: the steps of the motor tell about them."""
    want = {r['motor']: int(float(r['pieces'])) for r in rd('FirstLine/Making/own_motors.csv')}
    kinds = ownparts.all_kinds()
    made = {(k, p['key']) for k in want for p in kinds[k].parts if p['how'] == 'make' and p['ops']}
    rows = [
        dict(part=f"{r['motor']}_{r['part']}", place='own motors', pieces=str(int(float(r['pieces'])) * want[r['motor']]), material=r['material'], drawing=r['sheet'], page=r['page'], note=r['name'])
        for r in rd('Motors/made/parts.csv')
        if (r['motor'], r['part']) in made and r['page'] and not re.search('wire|epoxy, filled', r['material'])
    ]  # fmt: skip
    return [dict(r, model=model(r)) for r in rows]


def jigs():
    """Drill jigs: a plate with the holes of Programs/jigs.csv."""
    G = C.defaultdict(list)
    for r in rd('Programs/jigs.csv'):
        G[r['jig']].append(r)
    out = {}
    for j, R in G.items():
        x, y, z = (float(v) for v in R[0]['block'].split('x'))
        holes = [
            [
                'cyl',
                [float(r['x_mm']), float(r['y_mm']), -1.0],
                [float(r['x_mm']), float(r['y_mm']), z + 1.0],
                float(r['drill_mm']) / 2,
                0,
            ]
            for r in R
        ]
        out[f'Jigs_{j}'] = dict(add=[['box', [0, 0, 0], [x, y, z], 0, 0]], cut=holes)
    return out


def pages():
    """{part: page of its drawing}. data/sheets.csv has the parts between the machines. The sheets of machines, frame and welded parts say themselves for which numbers they are."""
    import fitz

    out = {}
    for r in rd('data/sheets.csv'):
        out[r['part']] = out[r['part'].split('_')[0]] = r['page']
    three = lambda s: re.findall(r'\d{3}', s)
    for f in [
        *(H / 'Machines').glob('*/drawings.pdf'),
        *(H / 'Frame').glob('*drawings.pdf'),
        H / 'Parts/weldments.pdf',
    ]:
        with fitz.open(f) as d:
            for i, q in enumerate(d, 1):
                t = q.get_text()
                name = 'Frame' if f.parent.name == 'Frame' else f.parent.name
                if f.name == 'weldments.pdf':
                    found = re.search(r'Machines/([\w-]+)/drawings', t), re.search(r'/(\d{3})_', t)
                    name, no = (found[0][1], [found[1][1]]) if all(found) else ('', [])
                    name += '/weld'
                elif f.name == 'light_drawings.pdf':
                    no = three(t.split('Part numbers:')[1].split('Build32')[0]) if 'Part numbers:' in t else []
                else:
                    head = re.search(r'^\S+ / (\d{3}|S\d\d)  ', t, re.M)
                    also = re.search(r'^Also for items ([\d\s]+)$', t, re.M)
                    no = [head[1], *three(also[1] if also else '')] if head else []
                for k in no:
                    out.setdefault(f'{name}_{k}', i)
    # sheets of the holders. The printed ones have none: their solid is the drawing, FirstLine/Papers/Printing.md
    for f, find in (
        (H / 'Holders/holders.pdf', r'\b(H\d{3})\b'),
        (H / 'Programs/jigs.pdf', r'^(J\d+) drill jig'),
        (H.parent / 'electronics/T1/holders/holders.pdf', r'^(T\d), '),
        (H.parent / 'electronics/G1/holders/holders.pdf', r'^(G\d), '),
        (H.parent / 'electronics/I1/holders/holders.pdf', r'^(I\d+), '),
    ):
        with fitz.open(f) as d:
            for i, q in enumerate(d, 1):
                for k in re.findall(find, q.get_text(), re.M):
                    out.setdefault(k if k[0] == 'H' else f'Jigs_{k}' if k[0] == 'J' else f'{k[0]}1-{k}', i)
    return out


def drilled(size, joint):
    """The hole through a spacer: through the middle, along its long way, wide enough for the screw of its joint."""
    M = float(re.match(r'M([\d.]+)', joint['screw'])[1])
    k = size.index(max(size))
    a, b = [v / 2 for v in size], [v / 2 for v in size]
    a[k], b[k] = -1.0, size[k] + 1.0
    return ['cyl', a, b, {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6}[M] / 2, 0]


def spacers():
    """Blocks between two parts, with the hole for the screw that goes through both."""
    out = {}
    for f in (H / 'Machines').glob('*/parts.csv'):
        for r in rd(f):
            if re.fullmatch(r'S\d\d', r['no']):
                size = [float(v) for v in r['size'].split('x')]
                rows = [q for q in rd(f.parent / 'joints.csv') if 'Spacer ' + q['key'] == r['name']]
                out[f"{f.parent.name}_{r['no']}"] = dict(
                    add=[['box', [0, 0, 0], size, 0, 0]], cut=[drilled(size, rows[0])]
                )
    return out


def listed():
    """What the lists say about each made part of the first line: sheet, page and weight."""
    page = pages()
    kg = {}
    for m in [p.parent.name for p in (H / 'Machines').glob('*/parts.csv')]:
        kg |= {f"{m}_{r['no']}": r['kg'] for r in rd(f'Machines/{m}/parts.csv')}
    kg |= {f"Frame_{r['no']}": r['kg'] for r in rd('Frame/parts.csv')}
    return page, kg


def hole_volumes():
    """part -> cm3 of its holes, and of its spigots. The lists of machines and frame weigh a part before it is drilled."""
    holes, spigots = C.Counter(), C.Counter()
    for f in [*(H / 'Machines').glob('*/holes.csv'), H / 'Frame/holes.csv']:
        for h in rd(f.relative_to(H)):
            d, deep, c, sunk = (float(h[k] or 0) for k in ('dia', 'depth', 'cbore', 'cbore_depth'))
            sunk = min(sunk, deep)
            v = d * d * deep
            if c > d:
                v += sunk * ((c * c + c * d + d * d) / 3 - d * d if h['style'] == 'countersunk' else c * c - d * d)
            to = spigots if h['kind'] in ('spigot', 'stud') else holes
            to[f"{f.parent.name}_{h['item']}"] += math.pi / 4 * v / 1000
    return holes, spigots


def weighs(r, said, holes, spigots, tubes):
    """What the model of this line of the index should weigh, kg, by the weight in its list, and how far it may be off."""
    p, rho = r['part'], density(r['material']) / 1000
    if 'borosilicate' in r['material']:
        said *= 2.23 / 2.5  # the lists take every glass for window glass
    if p in RUN_ON:
        return [said], 0.25 * said
    if (
        p in tubes
    ):  # the model of a light part has square edges where the tube is round; its list rounds ribs, pads and levelling screws
        q = re.search(r'[SR]HS [\dx]+x([\d.]+), (\d+) long', tubes[p])
        t, long = (float(q[1]), float(q[2])) if q else (0, 0)
        # corners of AS/NZS 1163: 2 t outside up to 3 mm, 2.5 t over it, one t less inside
        return [said + (4 - math.pi) * (3 if t <= 3 else 4) * t * t * long * 7.85e-6], 0.09 * said
    want = said - holes[p] * rho
    # a spigot is a hole in one part and stands on the other
    return [want, want - spigots[p] * rho], max(0.03 * want, 0.002)


def name_in(r):
    """The name of a part in pages(): a welded one has the sheet for its blanks and seams, the others the sheet of the machine."""
    m, _, no = r['part'].rpartition('_')
    return f'{m}/weld_{no}' if r['drawing'] == 'Parts/weldments.pdf' else r['part']


def build(to):
    to.mkdir(parents=True, exist_ok=True)
    if any(to.iterdir()):
        sys.exit(f'{to} is not empty. Name a new folder')
    todo, more = cells()
    todo |= jigs() | spacers()
    more += supply() + motors()
    with tempfile.TemporaryDirectory(dir=to) as t:
        T = pathlib.Path(t)
        (T / 'list.json').write_text(json.dumps(todo), encoding='utf-8')
        (H / 'Stages/made').mkdir(exist_ok=True)
        src = H / 'src'
        n = 3 * N
        jobs = [(src / 'solidcheck.py', 'frame', 0, T), *((src / 'solidcheck.py', i, n, T) for i in range(n))]
        jobs += [(src / 'cellsolid.py', i, N, T / 'list.json', T / f'cells{i}.json', T) for i in range(N)]
        jobs += [(src / 'holdersolid.py', i, n, 'Stages') for i in range(n)] + [
            (src / 'stageparts.py', i, n) for i in range(n)
        ]
        jobs += [(src / 'holdersolid.py', i, N, 'Holders') for i in range(N)] + [
            (src / 'slides.py', '--build', i, n) for i in range(n)
        ]
        jobs += [(src / 'holdersolid.py', 0, 1, f) for f in OWN.values()] + [
            (src / 'units.py',),
            (src / 'feeds.py',),
            (src / 'slideown.py',),
            (H.parent / 'electronics/tools_coil/parts.py',),
            (src / 'vacuum.py', '--solids', T),
            (src / 'hoods.py', '--solids', T),
        ]
        if '--keep' in sys.argv:
            jobs = [q for q in jobs if len(q) > 3 and q[3] == T or q[0].name == 'cellsolid.py']
        run(jobs)
        want = {r['motor'] for r in rd('FirstLine/Making/own_motors.csv')}
        ownmotors.solids({k: M for k, M in ownparts.all_kinds().items() if k in want}, T)
        rows, more_rows = lines(), more
        lost = []
        for r in rows + more_rows:
            f = (
                T / f"{own(r['place'], r['part'])}.step"
                if r in more_rows and r['place'] not in ('vacuum supply', 'extraction', 'own motors')
                else find(r['part'], T)
            )
            if not f or not f.exists():
                lost.append(r['part'])
                continue
            (to / r['model']).parent.mkdir(exist_ok=True)
            shutil.copyfile(f, to / r['model'])
        if lost:
            print(f'{len(lost)} parts have no solid: {", ".join(lost[:30])}')
            if '--keep' not in sys.argv:
                sys.exit(1)
    index(to, rows + more_rows)


def model(r):
    return f"{re.sub(r'[^A-Za-z0-9_]+', '_', r['place']).strip('_')}/{r['part']}.step"


def lines():
    """The rows of the index for the parts of the line, still without the measured columns."""
    page = pages()
    rows = [
        dict(
            part=r['part'],
            place=r['place'],
            pieces=r['pieces'],
            material=r['material'],
            drawing=r['drawing'],
            page=page.get(name_in(r), ''),
            note='',
        )
        for r in rd('FirstLine/Making/parts.csv')
    ]
    for r in rows:
        if not r['page'] and 'printed' in r['material']:
            r.update(drawing='', note='printed: this solid is the drawing, FirstLine/Papers/Printing.md')
    return [dict(r, model=model(r)) for r in rows]


def index(to, rows):
    """Opens every file of the folder again, measures it and writes index.csv."""
    rows = [r for r in rows if (to / r['model']).exists()]
    with tempfile.TemporaryDirectory() as t:
        T = pathlib.Path(t)
        (T / 'read.json').write_text(json.dumps([r['model'] for r in rows]), encoding='utf-8')
        run([(pathlib.Path(__file__), '--read', to, T / 'read.json', i, N) for i in range(N)])
        got = {}
        for i in range(N):
            got |= json.loads((T / f'read{i}.json').read_text(encoding='utf-8'))
    with open(to / 'index.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, INDEX, lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for r in rows:
            size, cm3, solids, valid = got[r['model']]
            d = density(r['material'])
            w.writerow(
                dict(
                    r,
                    size_mm='x'.join(f'{v:g}' for v in size),
                    cm3=round(cm3, 3),
                    kg=round(cm3 * d / 1000, 4) if d else '',
                    solids=solids,
                    valid='yes' if valid else 'no',
                )
            )


def find(part, T):
    """The file that a script has just made for this part."""
    if (T / f'{part}.step').exists():
        return T / f'{part}.step'
    if re.fullmatch(r'J\d{3}', part):
        return next((H / 'Stages').glob(f'{part}_*.step'), None)
    if re.fullmatch(r'H\d{3}', part):
        return next((H / 'Holders').glob(f'{part}_*.step'), None)
    if part.startswith('I1-tray-'):
        return H.parent / 'electronics/I1/tray.step'
    m = re.fullmatch(r'(T1|G1|I1)-(\w+)', part)
    if m:
        return next((H / OWN[m[1]]).glob(f'{m[2]}_*.step'), None)
    return next((f for f in (H / d / f'{part}.step' for d in ('Stages/made', 'Slides', 'Units')) if f.exists()), None)


def read(to, names, i, n):
    """Inside FreeCAD: opens the finished files again and measures them. What counts is the file that the workshop gets."""
    import FreeCAD, Part  # noqa: F401

    import json, pathlib  # FreeCAD clears names of the main module when it starts

    out = {}
    for name in json.loads(pathlib.Path(names).read_text(encoding='utf-8'))[int(i) :: int(n)]:
        s = Part.read(str(pathlib.Path(to) / name))
        b = s.optimalBoundingBox(False, False)
        out[name] = [
            [round(v, 2) for v in (b.XLength, b.YLength, b.ZLength)],
            sum(q.Volume for q in s.Solids) / 1000,
            len(s.Solids),
            s.isValid(),
        ]
    (pathlib.Path(names).parent / f'read{i}.json').write_text(json.dumps(out), encoding='utf-8')


def stock():
    """part -> its line in the cut list of the first line."""
    return {
        re.sub(r'^(\S+) (\d+)$', r'\1_\2', n.strip()): r
        for r in rd('FirstLine/Making/cut_list.csv')
        for n in r['for'].split('; ')
    }


def comes_out(size, r):
    """The finished part, mm, fits into the piece that the saw gives. Folded sheet, angles and bought pins have other sizes when they are finished."""
    t, w, long = (float(r[k] or 0) for k in ('thickness_or_diameter_mm', 'width_mm', 'length_mm'))
    if r['form'] in ('ready', 'angle') or re.search('fold|bend', r['cut']):
        return True
    if r['form'] == 'rack':
        return max(size) <= long + 0.6
    if r['form'] in ('round', 'tube or bush') or not t:
        d = max(t, w) + 0.12  # a bush is a little larger than its tube says until it is pressed in
        return any(size[i] <= long + 0.12 and max(size[:i] + size[i + 1 :]) <= d for i in range(3))
    return all(a <= b + 0.12 for a, b in zip(sorted(size), sorted((t, w, long))))


def faults(rows, want, there, cut=None):
    """rows: the index. want: part -> (pieces, material) of the lists. there: the files in the folder."""
    bad = []
    seen = C.Counter(r['part'] for r in rows)
    bad += [f'{p} has no model' for p in want if p not in seen]
    bad += [f'{p} is in no list of the first line' for p in seen if p not in want]
    bad += [f'{p} stands {k} times in the index' for p, k in seen.items() if k > 1]
    files = C.Counter(r['model'] for r in rows)
    bad += [f'{m}: the file is missing' for m in files if m not in there]
    bad += [f'{m}: the index does not know this file' for m in there if m not in files]
    _, kg = listed()
    holes, spigots = hole_volumes()
    tubes = {f"Frame_{r['no']}": r['now'] for r in rd('Frame/light.csv')}
    cut = stock() if cut is None else cut
    for r in rows:
        p = r['part']
        if p not in want:
            continue
        if (r['pieces'], r['material']) != want[p][:2]:
            bad.append(f'{p}: pieces or material differ from the list')
        if p in cut and f'{p}/rubber' not in cut and not comes_out([float(v) for v in r['size_mm'].split('x')], cut[p]):
            q = cut[p]
            bad.append(
                f"{p}: {r['size_mm']} does not come out of {q['form']} {q['thickness_or_diameter_mm']} x {q['width_mm']} x {q['length_mm']}"
            )
        if r['solids'] != '1':
            bad.append(f"{p}: {r['solids']} bodies in place of one")
        if r['valid'] != 'yes':
            bad.append(f'{p}: the solid is not closed')
        if r['drawing'].endswith('.pdf') and not r['page'].isdigit():
            bad.append(f"{p}: no page in {r['drawing']}")
        if not r['kg']:
            bad.append(f"{p}: nobody knows the density of {r['material']}")
            continue
        said = float(kg.get(p) or want[p][2] or 0)
        if not said:
            continue
        ok, off = weighs(r, said, holes, spigots, tubes)
        if min(abs(float(r['kg']) - k) for k in ok) > off:
            bad.append(f"{p}: {r['kg']} kg by its model, {ok[0]:.4g} kg by its list, {r['material']}")
    return bad


def wanted():
    want = {
        r['part']: (r['pieces'], r['material'], '')
        for r in rd('FirstLine/Making/parts.csv') + vacuum.made() + hoods.made() + motors()
    }
    for name in CELLS:
        want |= {r['no']: (r['pieces'], r['material'], r['finished_kg']) for r in rd(f'{name}/build/cut_list.csv')}
    return want


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1] == '--read':
        return read(*sys.argv[2:6])
    to = pathlib.Path(sys.argv[1]).resolve()
    if H.parent in to.parents:
        sys.exit('Name a folder outside the repository: solids do not belong in git')
    if '--index' in sys.argv:
        index(to, lines() + cells()[1] + supply() + motors())
    elif not {'--check', '--test'} & {*sys.argv}:
        build(to)
    with open(to / 'index.csv', encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    there = {p.relative_to(to).as_posix() for p in to.rglob('*.step')}
    want = wanted()
    bad = faults(rows, want, there)
    if '--test' in sys.argv:
        base, k = C.Counter(bad), len(rows) // 2
        kg = listed()[1]
        plant = dict(
            missing=(rows[:k] + rows[k + 1 :], there),
            twice=(rows + [rows[k]], there),
            steel=([dict(r, material='S275JR') if i == k else r for i, r in enumerate(rows)], there),
            heavy=(
                [dict(r, kg=str(float(r['kg'] or 1) * 1.2 + 0.01)) if r['part'] == 'Frame_001' else r for r in rows],
                there,
            ),
            undrilled=([dict(r, kg='0.6272') if r['part'] == 'PA004' else r for r in rows], there),
            no_holes=([dict(r, kg=kg['N08_060']) if r['part'] == 'N08_060' else r for r in rows], there),
            pieces=([dict(r, solids='2') if i == k else r for i, r in enumerate(rows)], there),
            file=(rows, there - {rows[k]['model']}),
            no_page=([dict(r, page='') if r['part'] == 'Frame_001' else r for r in rows], there),
            stranger=(rows, there | {'old/part.step'}),
            short=(rows, there, stock() | {'Frame_001': dict(stock()['Frame_001'], length_mm='20')}),
        )
        blind = [n for n, (R, F, *Q) in plant.items() if not C.Counter(faults(R, want, F, *Q)) - base]
        print(
            f'{len(plant) - len(blind)} of {len(plant)} planted faults noticed'
            + (', not: ' + ', '.join(blind) if blind else '')
        )
        return bool(blind)
    print(
        f'{len(rows)} kinds of parts, {sum(int(r["pieces"]) for r in rows)} pieces, {len(there)} models, {len(bad)} faults'
    )
    [print('  ', b) for b in bad[:60]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
