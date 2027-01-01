"""Do the sheets say what is ordered? Reads the finished drawings and lists back and compares them: finish, material, welds, folds, hardness and the general notes.

    python finishcheck.py          all sets
    python finishcheck.py --test   plants faults of the kinds that a review found by hand, each must be noticed

A part is anodised on its sheet exactly if the list for the anodiser has it, and painted exactly if the paint list has it. Aluminium that slides or touches the product has to be
anodised. No sheet asks for a finish that nobody ordered. Every set ends with the general notes. A folded part has a flat size that fits its volume, a hardened one a hardness,
a welded one a size that carries its load, a rolled one no lathe steps. A turned end can be made from the bar that is ordered, and a hexagon key goes into its bore. Every part that the first line makes stands on a sheet of the drawing that its list names.
Not covered: whether a finish is the best one for a part, and the made parts of the cells, which cellsheetcheck.py reads.
"""

import collections as C, copy, csv, glob, math, pathlib, re, sys

sys.dont_write_bytecode = True
import bodies, fits

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
SETS = ('Stages/brackets.pdf', 'Stages/drives.pdf', 'Holders/holders.pdf', 'Units/units.pdf', 'Units/feeds.pdf', 'Slides/drawings.pdf')  # fmt: skip
OTHER = ('Parts/weldments.pdf', 'Programs/jigs.pdf', 'Linear/build/lengths.pdf', '../electronics/T1/holders/holders.pdf', '../electronics/G1/holders/holders.pdf', '../electronics/I1/holders/holders.pdf')  # fmt: skip
UNSEEN = {
    'Stages/drives.pdf',
    'Units/units.pdf',
    'Units/feeds.pdf',
    'Slides/drawings.pdf',
}  # corners.py has no boxes for these
MOVES = {'plain slide', 'moving contact', 'work rests here', 'contact land'}
SEAM = 360 / (math.sqrt(3) * 0.8 * 1.25)  # N/mm2 that a seam on S235 may carry, EN 1993-1-8
FORBID = [
    (r'phosphat', 'zinc phosphate, which nobody ordered'),
    (r'assembly\.step governs', 'the assembly model instead of the sheet'),
    (r'6082-T651', 'a second word for 6082-T6'),
    (r'PA12|nylon', 'nylon, but the order has PETG and ASA'),
    (r'6082[^.\n]{0,30}folded', '6082 in a fold, where it cracks'),
]


def texts(pdf):
    import fitz

    return [p.get_text() for p in fitz.open(pdf)] if pathlib.Path(pdf).exists() else []


def load():
    """Everything as it lies on the disk."""
    X = dict(parts={}, sheet={}, last={}, words={}, joint={}, light=set(), lathe=C.Counter(), page={}, ends=[])
    for d in [*sorted(p.parent for p in (H / 'Machines').glob('*/parts.csv')), H / 'Frame']:
        m = d.name
        for r in rd(d / 'parts.csv'):
            X['parts'][m, r['no']] = r
        X['joint'][m] = rd(d / 'joints.csv') if m != 'Frame' else []
        T = texts(d / 'drawings.pdf')
        X['last'][f'{m}/drawings.pdf'] = T[-1] if T else ''
        X['words'][f'{m}/drawings.pdf'] = '\n'.join(T[:-1])
        for t in T[:-1]:
            h, f = re.search(r'^\S+ / (S?\d+)  ', t, re.M), re.search(r'^Finish (.*)$', t, re.M)
            if h and f:
                same = re.search(r'^Also for items ((?:\w+ ?|\n(?=[\d ]+$))+)', t, re.M)
                for no in [h[1], *re.findall(r'\b\d{3}\b', same[1] if same else '')]:
                    X['sheet'][m, no] = f[1].strip()
                    X['ends'] += [
                        (m, no, float(d), code, 'as it comes' in w)
                        for d, code, w in re.findall(r'SPIGOT dia ([\d.]+) (\w\d) (.*)', t)
                    ]
    T = texts(H / 'Frame/light_drawings.pdf')
    X['last']['Frame/light_drawings.pdf'] = T[-1] if T else ''
    X['words']['Frame/light_drawings.pdf'] = '\n'.join(T[:-1])
    for t in T[:-1]:
        f = re.search(r'Finish: ([^.]*)\.', t.replace('\n', ' '))
        for no in re.findall(r'\b\d{3}\b', t.split('Part numbers:')[-1].split('Build32')[0]):
            X['light'].add(no)
            X['sheet']['Frame', no] = f[1].strip() if f else ''
    for s in SETS:
        T, cur = texts(H / s), ''
        X['last'][s] = T[-1] if T else ''
        X['words'][s] = '\n'.join(T[:-1])
        for t in T[:-1]:
            f = re.search(r'^Finish: (.*)$', t, re.M)
            if f:
                cur = next((l for l in t.split('\n') if ' ' in l and l in X_KEYS(s)), None)
                if cur is None:  # the part is gone and its sheet is still there
                    sys.exit(
                        f"{s} is old: a sheet belongs to no part, {re.sub(chr(10), ' ', t)[-160:]!r}. Make it again: python src/sheets.py"
                    )
                X['sheet'][s, cur] = f[1].strip()
            X['page'][s, cur] = X['page'].get((s, cur), '') + t
    for s in OTHER:
        T = texts(H / s)
        X['last'][s] = T[-1] if T else ''
        X['words'][s] = '\n'.join(T[:-1])
    s = '../electronics/I1/holder.pdf'  # one tray for all places, without a page of general notes
    X['words'][s] = '\n'.join(texts(H / s))
    for p in sorted(H.glob('**/build/drawings.pdf')):  # the cells: only their notes, cellsheetcheck.py reads the rest
        X['last'][p.relative_to(H).as_posix()] = (texts(p) or [''])[-1]
    for name in ('anodise', 'paint', 'lathe'):
        X[name] = rd(f'Parts/{name}.csv')
    X['small'] = {k.replace('_', ' '): v for s in SETS for k, v in KEYS()[s].items()}
    X['notes'] = rd('inputs/sheet_notes.csv')
    X['index'] = {r['part']: r for r in rd('data/sheets.csv')}
    X['volume'] = {r['name']: float(r['volume_cm3']) for f in ('Units/units', 'Units/feeds', 'Slides/own') for r in rd(f + '.csv')}  # fmt: skip
    X['holders'] = rd('Holders/holders.csv')
    X['blank'] = {w: r for r in rd('Parts/cut_list.csv') for w in r['for'].split('; ')}
    X['spindles'] = {r['name']: r['note'] for r in rd('Units/units.csv') if 'hexagon key' in r['note']}
    X['made'] = rd('FirstLine/Making/parts.csv')
    X['units'], X['motors'] = rd('FirstLine/Making/own_units.csv'), rd('FirstLine/Making/own_motors.csv')
    X['lengths'] = rd('Linear/build/lengths.csv')
    X['jigs'] = {r['jig'] for r in rd('Programs/jigs.csv')}
    return X


_K = {}


def KEYS():
    """The parts of each set, from the tables and not from the list of sheets: {set: {name: material}}"""
    if not _K:
        g = lambda f: {r['name']: r['material'] for r in rd(f)}
        with_ = {
            n for L in bodies.blocks().values() for n in L[1:]
        }  # milled in one piece with another bracket, whose sheet shows them
        _K['Stages/brackets.pdf'] = {p.stem: '' for r in rd('Stages/adapters.csv') if r['no'] and r['no'] not in with_ for p in [pathlib.Path(name(r['no'], r['machine'], r['item']))]}  # fmt: skip
        _K['Stages/drives.pdf'] = {r['name']: r['note'].split(',')[0] for r in rd('Stages/stageparts.csv')}
        _K['Holders/holders.pdf'] = {name(r['no'], r['machine'], r['item']): r['material'] for r in rd('Holders/holders.csv') if not r['solid'].startswith('no file')}  # fmt: skip
        _K['Units/units.pdf'], _K['Units/feeds.pdf'] = g('Units/units.csv'), g('Units/feeds.csv')
        _K['Slides/drawings.pdf'] = g('Slides/slides.csv') | g('Slides/own.csv')
    return _K


def name(no, machine, item):
    return f"{no}_{machine}_{''.join(c if c.isalnum() or c == '-' else '_' for c in item)}"


def X_KEYS(s):
    return {k.replace('_', ' ') for k in KEYS()[s]}


def check(X):
    """Every fault as a sentence."""
    bad = []
    say = lambda *w: bad.append(': '.join(map(str, w)))
    # one finish in the list of the machine, on its sheet and in the orders
    anod = {(r['machine'], r['no']) for r in X['anodise']}
    paint = {(r['machine'], r['no']) for r in X['paint']}
    for k, r in X['parts'].items():
        if r['make'] != 'MAKE' or r['name'] == 'Floor slab':
            continue
        f, sheet = r['finish'], X['sheet'].get(k)
        if sheet is None and k not in {(p['machine'], p['no']) for p in X.get('loose', [])}:
            say(*k, r['name'], 'no sheet names its finish')
        elif sheet != f:
            say(*k, f'the sheet says {sheet!r}, the list {f!r}')
        if ('anodise' in f) != (k in anod):
            say(*k, 'anodised on the sheet and not in the list for the anodiser' if 'anodise' in f else 'in the list for the anodiser and not on the sheet')  # fmt: skip
        if ('primer' in f) != (k in paint):
            say(*k, 'painted on the sheet and not in the paint list' if 'primer' in f else 'in the paint list and not on the sheet')  # fmt: skip
        if re.match(r'S[23]\d\d|C45', r['grade']) and f in ('none', ''):
            say(*k, 'plain steel without a finish rusts')
    for m, J in X['joint'].items():
        for no in {j[c] for j in J if j['type'] in MOVES for c in 'ab'}:
            r = X['parts'].get((m, no))
            if r and r['make'] == 'MAKE' and r['grade'].startswith('EN AW') and 'anodise' not in r['finish']:
                say(m, no, 'slides or touches the product and is not anodised')
    small = {r['no'] for r in X['anodise'] if not r['no'].isdigit()}, {r['no'] for r in X['paint'] if not r['no'].isdigit()}  # fmt: skip
    for s in SETS:
        for k in KEYS()[s]:
            f = X['sheet'].get((s, k.replace('_', ' ')))
            if f is None:
                say(s, k, 'no sheet')
                continue
            for word, L in zip(('anodise', 'primer'), small):
                if (word in f) != (k in L):
                    say(s, k, f'{f!r} on the sheet, and the list of the order says something else')
            mat = X['index'].get(k, {}).get('material', '')
            if re.search(r'stainless|1\.4\d{3}|printed|rubber', mat) and 'primer' in f:
                say(s, k, f'paint on {mat}')
    # words that no sheet may use
    for s, t in X['words'].items():
        for pat, why in FORBID:
            if q := re.search(pat, t):
                say(s, f'names {why}', repr(q[0][:40]))
    for r in X['holders']:
        if re.search('nylon|PA12', r['material']):
            say('Holders/holders.csv', r['no'], r['material'])
    # the general notes, once at the end of each set
    for s, t in X['last'].items():
        for w in ('General notes', 'S235JR or S275JR', 'T651 or T6', 'radius up to 3 mm', '0.2 to 0.5', 'ISO 5817-C', 'ISO 10042-C', 'EN AW-5754-H22', 'governs for'):  # fmt: skip
            if w not in re.sub(r'\s+', ' ', t):
                say(s, f'its last page does not say {w!r}')
                break
        if (s in UNSEEN or '/build/drawings' in s) != (
            'look whether a neighbour sits in the corner' in re.sub(r'\s+', ' ', t)
        ):
            say(s, 'its notes and corners.py do not agree which corners were looked at')
    # folds, welds, hardness, lathe
    note = C.defaultdict(list)
    [note[r['part']].append(r) for r in X['notes']]
    turned = {r['part'] for r in X['lathe']}
    for k, r in X['index'].items():
        m, page = r['material'], X['page'].get((r['file'], k.replace('_', ' ')), '')
        page = re.sub(r'\s+', ' ', page)
        if re.search('fold|bent|rolled', m):
            if 'Flat size' not in page or 'radius' not in page and 'rolled' not in m:
                say(k, 'folded, without a flat size or a radius')
            if k in turned:
                say(k, 'sheet metal with steps for the lathe')
        if re.search('harden', m) and not re.search(r'\d HRC|\d HV', page):
            say(k, 'hardened, without a hardness')
        if re.search('harden', m) and not re.search(r'1\.\d{4}|Cf53', m):
            say(k, 'hardened, without a grade')
        if re.search('weld', m) and not re.search(r'a\d(\.\d)?\b|V seam', page):
            say(k, 'welded, without the size of a seam')
    for k, L in note.items():
        if k not in X['index']:
            say('inputs/sheet_notes.csv', k, 'no such part')
        for r in L:
            if r['middle_mm']:
                # with sharp corners the sheet has the volume of its middle line. Holes and cut-outs only take away
                v = float(r['sheet_mm']) * float(r['middle_mm']) * float(r['long_mm']) / 1000
                if not 0.55 * v < X['volume'].get(k, 0) < 1.08 * v:
                    say(k, f"flat size gives {v:.1f} cm3, the solid has {X['volume'].get(k, 0):.1f}")
            if r['throat_mm']:
                a, L_, F, e = (float(r[c]) for c in ('throat_mm', 'weld_mm', 'load_N', 'arm_mm'))
                stress = F * e / (L_ * a * a / 6) + F / (L_ * a)  # the whole load bends one seam over its throat
                if stress > SEAM / 2:
                    say(k, f'seam a{a:g}: {stress:.0f} N/mm2, only {SEAM:.0f} are allowed')
    # every made part of a machine and of the frame on a sheet, with its whole number. The slab is the floor of the hall
    for (m, no), r in X['parts'].items():
        if r['make'] == 'MAKE' and r['name'] != 'Floor slab' and (m, no) not in X['sheet']:
            say(f'{m} {no}', r['name'], 'is on no sheet')
    # the first line: every made part on the drawing that its list names
    listed = {
        (s, v) for s in SETS for n in KEYS()[s] for v in (n, n.split('_')[0])
    }  # brackets and holders stand there with their number only
    drawn = {(q[0], v) for q in X['sheet'] if q[0] in SETS for v in (q[1], q[1].split(' ')[0])}
    for r in X['made']:
        d, k = r['drawing'], r['part']
        if d in SETS:
            ok = (d, k) in listed and (d, k.replace('_', ' ')) in drawn
        elif d.startswith(('Machines/', 'Frame/')):
            m = d.split('/')[1] if d.startswith('M') else 'Frame'
            no = k.rsplit('_', 1)[1]
            ok = (m, no) in X['sheet'] or X['parts'].get((m, no), {}).get('name') == 'Floor slab'
        elif d == 'Programs/jigs.pdf':
            ok = f"{k.split('_')[-1]} drill jig" in X['words'][d] and k.split('_')[-1] in X['jigs']
        elif d == 'Parts/weldments.pdf':
            ok = k.replace('_', ' ') + ' ' in X['words'][d]
        else:
            ok = d in X['words'] and re.search(
                '^I1, tray' if '-tray-' in k else rf"^{re.escape(k.split('-')[-1])},", X['words'][d], re.M
            )
        if not ok:
            say('FirstLine/Making/parts.csv', k, f'is on no sheet of {d or "any drawing"}')
    have = {(r['long_mm'], r['lead_mm']): r for r in X['lengths']}
    for m, no, d, code, rod in X['ends']:
        b = X['blank'].get(f'{m} {no}')
        up = fits.limits(d, code)[0] / 1000
        if not b:
            say(f'{m}/drawings.pdf', no, 'a part with a turned end has no blank in the cut list')
            continue
        stock = float(b['thickness_or_diameter_mm'])
        if rod and (code != 'h6' or 'h6' not in b['material'] or abs(stock - d) > 0.01):
            say(
                f'{m}/drawings.pdf',
                no,
                f'the end is to be the rod itself, Ø{d:g} {code}, and the blank is {b["material"]} {stock:g}',
            )
        if not rod and stock < d + max(up, 0) + 0.01:
            say(f'{m}/drawings.pdf', no, f'nobody can turn Ø{d:g} {code} from a bar of {stock:g} mm')
    for k, t in X['spindles'].items():
        b, s = re.search(r'Bore ([\d.]+)', t), re.search(r'([\d.]+) mm hexagon key', t) or re.search(
            r'hexagon key ([\d.]+)', t
        )
        if b and s and not 0 <= float(b[1]) - 2 * float(s[1]) / math.sqrt(3) <= 0.3:
            say(
                'Units/units.csv',
                k,
                f'a hexagon key of {s[1]} mm is {2 * float(s[1]) / math.sqrt(3):.2f} wide across its corners and does not fit a bore of {b[1]}',
            )
    for r in X['units']:
        if r['kind'] == 'linear unit' and (r['long_mm'], r['size'].split('x')[1].strip()) not in have:
            say('own_units.csv', r['axis'], f"nobody says how to make {r['size']} with {r['long_mm']} mm")
        if not all((H / f).exists() for f in r['drawing'].split()) or not r['drawing']:
            say('own_units.csv', r['axis'], 'its drawing is missing')
    for r in X['motors']:
        if not r['kind'] or not r.get('drawing') or not (H / r['drawing']).exists():
            say('own_motors.csv', r['motor'], 'no kind or no table of its sizes')
    return bad


def test(X):
    base = check(X)
    if base:
        print(f'finishcheck: {len(base)} faults in the files themselves')
        return True
    missed, tried = [], 0

    def plant(what, change):
        nonlocal tried
        Y = {k: copy.deepcopy(v) for k, v in X.items()}
        change(Y)
        tried += 1
        if not check(Y):
            missed.append(what)

    def words(s, a, b):
        def go(Y):
            assert re.search(a, Y['words'][s]), (s, a)
            Y['words'][s] = re.sub(a, b, Y['words'][s], count=1)

        return go

    def page(k, a, b):
        def go(Y):
            q = X['index'][k]['file'], k.replace('_', ' ')
            assert re.search(a, Y['page'][q]), (k, a)
            Y['page'][q] = re.sub(a, b, Y['page'][q])

        return go

    al = next(k for k, r in X['parts'].items() if r['finish'] == 'as machined, bare' and k[0] != 'Frame')
    slide = next(k for k, r in X['parts'].items() if 'anodise' in r['finish'])
    steel = next(k for k, r in X['parts'].items() if 'primer' in r['finish'] and k[0] != 'Frame')
    both = lambda Y, k, f: (Y['parts'][k].update(finish=f), Y['sheet'].__setitem__(k, f))
    plant('anodise on every aluminium part, as before', lambda Y: both(Y, al, X['parts'][slide]['finish']))
    plant('a sliding part left bare', lambda Y: (both(Y, slide, 'as machined, bare'), Y.update(anodise=[r for r in Y['anodise'] if (r['machine'], r['no']) != slide])))  # fmt: skip
    plant('a housing of a slide missing at the anodiser', lambda Y: Y.update(anodise=[r for r in Y['anodise'] if not r['no'].endswith('_housing')]))  # fmt: skip
    plant(
        'zinc phosphate on a sheet',
        words('N16/drawings.pdf', r'Finish primer', 'Finish zinc phosphate and oil, primer'),
    )
    plant('steel without any finish', lambda Y: (both(Y, steel, 'none'), Y.update(paint=[r for r in Y['paint'] if (r['machine'], r['no']) != steel])))  # fmt: skip
    plant('sheet and list differ', lambda Y: Y['sheet'].__setitem__(steel, 'light oil, no paint'))
    plant('paint on a stainless sheet', lambda Y: (Y['sheet'].__setitem__(('Units/feeds.pdf', 'feeds N09 F4 coil frame'), X['parts'][steel]['finish']), Y['paint'].append(dict(machine='N09', no='feeds_N09_F4_coil_frame'))))  # fmt: skip
    plant('the assembly model governs', words('N16/drawings.pdf', 'This sheet governs', 'assembly.step governs'))
    plant('T651 on a sheet', words('N16/drawings.pdf', 'EN AW-6082-T6', 'EN AW-6082-T651'))
    plant('a holder in nylon', lambda Y: Y['holders'][0].update(material='nylon PA12, printed'))
    plant('a set without general notes', lambda Y: Y['last'].__setitem__('Units/feeds.pdf', X['words']['Units/feeds.pdf'][-900:]))  # fmt: skip
    plant('R3 in corners that nobody looked at', lambda Y: Y['last'].__setitem__('Slides/drawings.pdf', X['last']['Stages/brackets.pdf']))  # fmt: skip
    plant('notes without a class for the welds', lambda Y: Y['last'].__setitem__('Parts/weldments.pdf', X['last']['Parts/weldments.pdf'].replace('5817-C', '5817')))  # fmt: skip
    plant('a folded part without its flat size', page('feeds_N17_leaf_leaf', 'Flat size', 'Size'))
    plant('a wrong flat size', lambda Y: next(r for r in Y['notes'] if r['part'] == 'feeds_N17_leaf_leaf').update(middle_mm='174.6'))  # fmt: skip
    plant('lathe steps for a rolled sheet', lambda Y: Y['lathe'].append(dict(part='feeds_N09_F4_well', step='1', what='Turn')))  # fmt: skip
    plant('a hardened blade without a hardness', page('feeds_N07_scorer_a_blade_left', 'HRC', ''))
    plant('hardened steel without a grade', lambda Y: Y['index']['feeds_N07_scorer_a_blade_left'].update(material='tool steel 1 mm, hardened'))  # fmt: skip
    plant('a welded part without a seam', page('units_N11_R4_angle', 'V seam', 'Seam'))
    plant('a seam that is too thin', lambda Y: next(r for r in Y['notes'] if r['part'] == 'units_N11_R4_angle').update(throat_mm='1.5'))  # fmt: skip
    plant('a number of the frame cut off', lambda Y: Y['sheet'].pop(('Frame', max(Y['light']))))
    plant('a part of a machine without a sheet', lambda Y: Y['sheet'].pop(steel))
    plant('a printed holder without a sheet', lambda Y: Y['sheet'].pop(next(k for k in Y['sheet'] if k[0] == 'Holders/holders.pdf' and X['index'][next(p for p in X['index'] if p.replace('_', ' ') == k[1])]['material'] == 'PETG, printed')))  # fmt: skip
    plant('a drill jig without a sheet', words('Programs/jigs.pdf', r'J\d+ drill jig', 'jig'))
    plant('a linear unit of a length that nobody describes', lambda Y: next(r for r in Y['units'] if r['kind'] == 'linear unit').update(long_mm='350'))  # fmt: skip
    at = next(i for i, e in enumerate(X['ends']) if e[4])
    plant(
        'an end thicker than its rod, as before', lambda Y: Y['ends'].__setitem__(at, (*X['ends'][at][:3], 'p6', False))
    )
    plant('a key that does not go into its bore, as before', lambda Y: Y['spindles'].update({k: t.replace('Bore 2.9', 'Bore 2.6') for k, t in X['spindles'].items()}))  # fmt: skip
    plant('a motor without a kind', lambda Y: Y['motors'][0].update(kind=''))
    print(f'finishcheck: faults planted {tried}, not noticed {len(missed)}', missed or '')
    return bool(missed)


def main():
    X = load()
    if '--test' in sys.argv:
        return test(X)
    bad = check(X)
    n = C.Counter(re.sub(r'\d+', '#', b.split(': ')[-1])[:70] for b in bad)
    for b in bad[:40] if '--all' not in sys.argv else bad:
        print('  ', b)
    [print(f'  {v:5} {k}') for k, v in n.most_common(12)] if len(bad) > 40 else None
    print(f"finishes and notes: {len(X['sheet'])} sheets and parts, {len(X['anodise'])} rows for the anodiser, {len(X['paint'])} painted, {len(X['last'])} sets with notes | faults {len(bad)}")  # fmt: skip
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
