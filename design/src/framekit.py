"""What holds the frame together besides its steel: plates over the joints of the shelves, floor of the aisle, anchors, levelling screws, rivet nuts and plugs.
Writes Frame/splices.csv (each plate with its place), Frame/fixings.csv (what to buy, for the frame of the first line) and Frame/fixings.pdf.
Checks: every plate free of the frame, of every machine in every recorded move and of the rails, two screws on each side of each joint, and the numbers on the buying list.
--check compares the written files as well, --test plants faults. Exit code 1 if a check fails.
"""

import collections as C
import csv
import io
import json
import math
import pathlib
import re
import sys

sys.dont_write_bytecode = True

H = pathlib.Path(__file__).resolve().parents[1]
SPLICES, LIST, SHEET = H / 'Frame/splices.csv', H / 'Frame/fixings.csv', H / 'Frame/fixings.pdf'
KIT = 'Floor of the aisle and fixings of the frame'  # in inputs/prices.csv and inputs/kits_to_buy.csv
THICK, REACH = 4.0, 29.0  # mm: plate, how far it goes over a strap
NARROW = 34.0  # mm: a plate with two screws side by side
FLOOR = dict(
    long=5800.0, wide=995.0, cut=4.0
)  # a sheet of grating as the shops in Australia sell it, and the loss of a cut
WEB = 'through the web into the edge bar of the panel, no plate: the web lies on its face'
WAY = {
    'strap': 'behind the strap and the edge bar of the panel, flush with both',
    'panels': 'under the end bars of both panels',
    'tunnel': 'under the edges of both dividers',
    'web': WEB,
    'upright': 'through the strap into the wall of the upright behind it, no plate. The upright holds the panel',
    'sill': 'no plate: both panels are screwed to the sill below them',
}


def rd(path):
    with open(H / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def facts():
    import numpy as np
    import hoods

    F = hoods.facts()
    keep = [i for i, n in enumerate(F['names']) if n != 'frame' and not n.startswith('guard')]
    names = [F['names'][i] for i in keep]
    src = {str(r[9]): r for r in json.loads((H / 'data/frame_source.json').read_text())}
    box = {k: np.array([[r[1], r[2], r[3]], [r[1] + r[4], r[2] + r[5], r[3] + r[6]]], float) for k, r in src.items()}
    loose = {r['no'] for r in rd('FirstLine/Frame/loose.csv') if r['first_line'] != 'stays'}
    return dict(
        joints=[j for j in rd('Frame/joints.csv') if not loose & {j['a'], j['b']}],
        holes=[h for h in rd('Frame/light_holes.csv') if h['no'] not in loose],
        box=box,
        no={
            i: r['no'] for r in rd('Frame/parts.csv') for i in r['ids'].split()
        },  # part of data/frame_source.json -> its number
        name={k: r[0] for k, r in src.items()},
        others=(names, np.array([F['boxes'][i] for i in keep])),
        kit=[r for r in rd('inputs/kits_to_buy.csv') if r['kit'] == KIT],
        price=next((r for r in rd('inputs/prices.csv') if r['match'] == KIT), None),
    )


def plates(F):
    """One row for each plate. A strap above and a strap below the same panel share one plate."""
    import numpy as np

    at, out = {}, []
    tied = {frozenset((j['part_a'], j['part_b'])) for j in F['joints'] if j['type'] == 'screw'}
    for j in F['joints']:
        if j['type'] != 'splice plate':
            continue
        a, b = sorted(
            (j['part_a'], j['part_b']), key=lambda k: not F['name'][k].startswith(('Shelf panel', 'Tunnel d'))
        )
        A, B, n = F['box'][a], F['box'][b], F['name'][b]
        lo, hi = np.maximum(A[0], B[0]), np.minimum(A[1], B[1])
        if n.startswith('Nose web'):
            out.append(dict(kind='web', joints=[j['key']], of=[a, b], box=None, screws={'M5x16': 2}))
        elif n.startswith(('Shelf tie', 'Tunnel riser')):
            back = -1 if A[0][1] == B[0][1] else 1 if A[1][1] == B[1][1] else 0
            y = A[0][1] - THICK if back < 0 else A[1][1]
            want = np.array([[lo[0], y, A[0][2] - REACH], [hi[0], y + THICK, A[1][2] + REACH]])
            behind = [q for q in F['box'] if F['name'][q].startswith('Edge') and crosses(F['box'][q], want)]
            if behind:
                q, e = F['box'][behind[0]], behind[0]
                left, right = (lo[0], q[0][0] - 1), (q[1][0] + 1, hi[0])
                x = max(left, right, key=lambda v: v[1] - v[0])
                if x[1] - x[0] < NARROW:
                    out.append(dict(kind='upright', joints=[j['key']], of=[a, b, e], box=None, screws={'M5x12': 2}, holds=frozenset((a, e)) in tied, over=min(hi[0], q[1][0]) - max(lo[0], q[0][0])))  # fmt: skip
                    continue
                lo[0], hi[0] = x
            p = at.get((a, lo[0], hi[0], back))
            if p is None:
                p = dict(kind='strap', joints=[], of=[a], back=back, screws={'M5x12': 4}, box=np.array([[lo[0], y, A[0][2]], [hi[0], y + THICK, A[1][2]]]))  # fmt: skip
                at[a, lo[0], hi[0], back] = p
                out.append(p)
            k = 1 if B[0][2] >= A[1][2] else 0
            p['box'][k][2] += REACH if k else -REACH
            p['joints'].append(j['key'])
            p['of'].append(b)
            p['screws']['M5x8'] = p['screws'].get('M5x8', 0) + 2
        else:
            kind = 'panels' if n.startswith('Shelf') else 'tunnel'
            x, z = lo[0], A[0][2]
            wide, deep, screw = (80.0, 40.0, {'M5x12': 4}) if kind == 'panels' else (80.0, 440.0, {'M6x12': 22})
            ends = [lo[1], hi[1] - deep] if kind == 'panels' else np.arange(lo[1] + 20, hi[1] - deep, 20.0)
            tries = [np.array([[x - wide / 2, y, z - THICK], [x + wide / 2, y + deep, z]]) for y in ends]
            good = [q for q in tries if not blocked(F, q, (a, b))]
            sills = [q for q in F['box'] if F['name'][q] == 'Sill' and {frozenset((a, q)), frozenset((b, q))} <= tied]
            if not good and sills:
                out.append(dict(kind='sill', joints=[j['key']], of=[a, b, sills[0]], box=None, screws={}))
                continue
            out.append(dict(kind=kind, joints=[j['key']], of=[a, b], box=(good or tries)[0], screws=screw))
    return out


def crosses(b, q):
    return ((b[1] - q[0] > 0.05) & (q[1] - b[0] > 0.05)).all()


def blocked(F, q, own):
    """Who stands in the place of a plate. Its screw heads are flush."""
    import numpy as np

    bad = [F['name'][k] + ' ' + F['no'][k] for k, b in F['box'].items() if k not in own and crosses(b, q)]
    N, B = F['others']
    hit = ((B[:, 1] - q[0] > 0.05) & (q[1] - B[:, 0] > 0.05)).all(1)
    return bad + sorted({N[i] for i in np.nonzero(hit)[0]})


def size(p):
    d = sorted((p['box'][1] - p['box'][0]).tolist(), reverse=True)
    return 'x'.join(f'{v:g}' for v in d)


def panels(F):
    """Panels of the floor of the aisle, laid out on the sheets that a shop sells: [(sheet, start, length, width, name)]."""
    P = sorted(((b[1][0] - b[0][0], b[1][1] - b[0][1], F['name'][k]) for k, b in F['box'].items() if F['name'][k].startswith('Walkway')), reverse=True)  # fmt: skip
    used, out = [], []
    for long, wide, n in P:
        i = next((i for i, u in enumerate(used) if u + long <= FLOOR['long']), None)
        if i is None:
            i = len(used)
            used.append(0.0)
        out.append((i + 1, used[i], long, wide, n))
        used[i] += long + FLOOR['cut']
    return out


def count(F):
    """{what: pieces} that the frame needs, counted from its joints and holes."""
    N = C.Counter()
    for p in plates(F):
        for s, n in p['screws'].items():
            N[f'screw {s}'] += n
        if p['box'] is not None:
            N['plate ' + size(p)] += 1
    for j in F['joints']:
        if j['type'] == 'grating clip':
            N['grating clip'] += 2
        elif j['type'] == 'floor anchor':
            n = int(re.match(r'(\d+)\s?x', j['fit'])[1]) if re.match(r'(\d+)\s?x', j['fit']) else 2
            N['anchor M8' if 'Bed sill' in j['name_a'] + j['name_b'] else 'anchor M10'] += n
    for h in F['holes']:
        d = float(h['drill_mm'])
        if h['how'].startswith('rivet nut'):
            N[h['how']] += 1
        elif 'plastic plug' in h['how']:
            N[f'plug {d:g}'] += 1
    N['levelling screw M10'] = N['rivet nut M10']
    N['grating sheet'] = max((s for s, *_ in panels(F)), default=0)
    return N


def spare(what, n):
    """Pieces to buy: some get lost or are drilled wrong."""
    if what.startswith(('plate', 'grating')):
        return n
    m = n * 1.05 if n > 40 else n + 2
    step = 50 if m > 100 else 10 if m > 20 else 2
    return int(math.ceil(m / step) * step)


TEXT = {
    'plate': 'steel plate 4 mm grade 250, cut to size, the small ones from flat bar 80x4. Edges broken, primer and one coat',
    'screw M5': 'ISO 10642, class 10.9 zinc plated, head flush with the plate',
    'screw M5x16': 'ISO 4762, class 8.8 zinc plated',
    'screw M6': 'ISO 10642, class 10.9 zinc plated, head flush with the plate',
    'grating sheet': 'galvanised steel floor grating with load bars of 32 x 5 mm along the long side, 30 mm from bar to bar, 5800 x 995 mm a sheet, made for AS 1657. Bars of 30 x 5 mm do as well. The floor then lies 2 mm lower',
    'grating clip': 'saddle clip for bars 30 to 41 mm apart, galvanised, with a screw M8x45 class 8.8',
    'anchor M10': 'wedge anchor M10x90 with an approval for cracked concrete C20/25, zinc plated, with nut and washer',
    'anchor M8': 'wedge anchor M8x100 or up to 115, for a part that ends 25 mm above the slab, approval for cracked concrete C20/25, with nut and washer',
    'levelling screw M10': 'ISO 4017 M10x30 class 8.8 with a thin nut ISO 4035. The head stands on the slab, a spanner 16 or 17 turns it in the gap of 20 mm',
    'rivet nut': 'steel, for walls of 2 to 4 mm',
    'plug': 'flat plug of black polyethylene for a round hole in a tube',
}


def rows(F):
    N = count(F)
    kg = lambda s: math.prod(float(v) for v in s.split('x')) * 7.85e-6  # noqa: E731
    out = []
    for k in sorted(N):
        t = next(v for q, v in sorted(TEXT.items(), key=lambda v: -len(v[0])) if k.startswith(q))
        out.append(
            dict(
                what=k,
                needed=N[k],
                buy=spare(k, N[k]),
                kg=round(N[k] * kg(k[6:]), 2) if k.startswith('plate') else '',
                specification=t,
            )
        )
    return out


def side(F, p):
    """Axis and way of the screws."""
    if p['kind'] == 'sill':
        return ''
    if p['kind'] in ('panels', 'tunnel'):
        return '+z'
    a, b = (F['box'][k] for k in p['of'][:2])
    return '+y' if b[0][1] + b[1][1] < a[0][1] + a[1][1] else '-y'


def places(F):
    out = []
    for i, p in enumerate(plates(F)):
        b = p['box']
        out.append(
            dict(
                no=f'SP{i + 1:03d}',
                kind=p['kind'],
                size='' if b is None else size(p),
                x='' if b is None else f'{b[0][0]:g}',
                y='' if b is None else f'{b[0][1]:g}',
                z='' if b is None else f'{b[0][2]:g}',
                parts=' '.join(F['no'][k] for k in p['of']),
                joints=' '.join(p['joints']),
                screws=', '.join(f'{n} x {s}' for s, n in p['screws'].items()),
                side=side(F, p),
                where=WAY[p['kind']],
            )
        )
    return out


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def errors(F):
    bad = []
    P = plates(F)
    have = {k for p in P for k in p['joints']}
    want = {j['key'] for j in F['joints'] if j['type'] == 'splice plate'}
    if have != want:
        bad.append(f'joints without a plate: {sorted(want - have)[:5]}')
    drawn = {j['key']: {j['a'], j['b']} for j in F['joints']}
    for p in P:
        if lost := {n for k in p['joints'] for n in drawn[k]} - {F['no'][k] for k in p['of']}:
            bad.append(f"{p['joints'][0]}: the plate does not name part {', '.join(sorted(lost))} of its joint")
        if p['kind'] == 'upright' and not (p['holds'] and p['over'] >= 14):
            bad.append(f"{p['joints'][0]}: no upright holds the strap")
        if p['box'] is None:
            continue
        if p.get('back') == 0:
            bad.append(f"{p['joints'][0]}: the strap is flush with neither face of the panel")
        if who := blocked(F, p['box'], p['of']):
            bad.append(f"{p['joints'][0]}: the plate {size(p)} stands in {', '.join(who[:3])}")
        if min((p['box'][1] - p['box'][0])[[0, 2] if p['kind'] == 'strap' else [0, 1]]) < NARROW:
            bad.append(f"{p['joints'][0]}: plate {size(p)} too narrow for two screws")
    need = {r['what']: r for r in rows(F)}
    kit = {r['item']: float(r['quantity']) for r in F['kit']}
    group = lambda k: 'splice plates' if k.startswith('plate') else k  # noqa: E731
    N = C.Counter()
    for k, r in need.items():
        N[group(k)] += r['kg'] if k.startswith('plate') else r['buy']
    for k, n in N.items():
        if kit.get(k, 0) < n - 0.01:
            bad.append(f"buying list: {k}: {kit.get(k, 0):g} there, {n:g} needed")
    if F['price'] is None:
        bad.append(f'inputs/prices.csv has no price for: {KIT}')
    else:
        want = sum(float(r['quantity']) * float(re.search(r'US\$([\d.]+) each', r['note'])[1]) for r in F['kit'] if 'US$' in r['note'])  # fmt: skip
        if abs(float(F['price']['price']) - want) > 1:
            bad.append(
                f"inputs/prices.csv: {float(F['price']['price']):.2f} does not cover the lines of the kit, {want:.2f}"
            )
    for n, at, long, wide, name in panels(F):
        if long > FLOOR['long'] or wide > FLOOR['wide']:
            bad.append(f'{name}: {long:g} x {wide:g} does not come out of one sheet of grating')
    return bad


def draw(F):
    """Three pages: plates over the joints, floor of the aisle, feet and level."""
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle, Rectangle

    plt.rcParams.update({'font.size': 8, 'font.family': 'DejaVu Sans', 'pdf.fonttype': 42})
    P, N = plates(F), count(F)

    def page(title, no):
        f = plt.figure(figsize=(11.69, 8.27))
        f.text(0.04, 0.955, title, size=14, weight='bold')
        f.text(
            0.04,
            0.02,
            f'Frame/fixings.pdf, page {no} of 3. mm. Written by design/src/framekit.py. Nothing has been built.',
            size=7,
        )
        return f

    def ax(f, at, title, x, y):
        a = f.add_axes(at)
        a.set_title(title, size=9, loc='left')
        a.set_aspect('equal')
        a.set_xlim(*x)
        a.set_ylim(*y)
        a.axis('off')
        return a

    def box(a, x, y, w, h, **k):
        a.add_patch(Rectangle((x, y), w, h, **{'fc': 'none', 'ec': 'k', 'lw': 0.8} | k))

    def dim(a, p, q, s, off=(0, 0)):
        a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', lw=0.6, shrinkA=0, shrinkB=0))
        a.text(
            (p[0] + q[0]) / 2 + off[0],
            (p[1] + q[1]) / 2 + off[1],
            s,
            size=7,
            ha='center',
            va='center',
            bbox=dict(fc='w', ec='none', pad=0.5),
        )

    with PdfPages(SHEET, metadata={'CreationDate': None, 'Title': 'Fixings of the frame'}) as pdf:
        f = page('Plates over the joints of the shelves', 1)
        a = ax(f, [0.04, 0.55, 0.28, 0.34], 'A  Strap above and below a panel, seen from behind', (-20, 110), (-45, 75))
        box(a, 0, 22, 72, 50, fc='#dddddd')
        box(a, 0, -42, 72, 42, fc='#dddddd')
        box(a, -18, 0, 126, 22, fc='#f2f2f2')
        box(a, 0, -29, 72, 80, lw=1.4)
        for x in (18, 54):
            [a.add_patch(Circle((x, z), 2.75, fc='w', ec='k', lw=0.7)) for z in (-15, 37)]
        [a.add_patch(Circle((x, 11), 2.75, fc='w', ec='k', lw=0.7)) for x in (9, 27, 45, 63)]
        dim(a, (100, -29), (100, 51), '80')
        dim(a, (82, 0), (82, 22), '22')
        a.text(0, 58, 'strap', size=7)
        a.text(-16, 3, 'panel', size=7)
        a = ax(f, [0.34, 0.55, 0.16, 0.34], 'Side view', (-22, 50), (-45, 75))
        box(a, 0, 22, 4, 50, fc='#dddddd')
        box(a, 0, -42, 4, 42, fc='#dddddd')
        box(a, 0, 0, 44, 22, fc='#f2f2f2')
        box(a, -4, -29, 4, 80, lw=1.4)
        [a.plot([-4, 8 if z == 11 else 4], [z, z], 'k-.', lw=0.6) for z in (-15, 11, 37)]
        a.annotate('M5x8', (4, 37), (20, 45), size=7, arrowprops=dict(arrowstyle='-', lw=0.5))
        a.annotate('M5x12', (8, 11), (20, 30), size=7, arrowprops=dict(arrowstyle='-', lw=0.5))
        a = ax(f, [0.54, 0.55, 0.2, 0.34], 'B  Two panels, from below', (-60, 60), (-30, 90))
        box(a, -58, 0, 58, 88, fc='#f2f2f2')
        box(a, 0, 0, 58, 88, fc='#f2f2f2')
        a.plot([-58, 58], [40, 40], 'k--', lw=0.5)
        box(a, -40, 0, 80, 40, lw=1.4)
        [a.add_patch(Circle((x, y), 2.75, fc='w', ec='k', lw=0.7)) for x in (-22, 22) for y in (11, 29)]
        dim(a, (-40, -8), (40, -8), '80', (0, -6))
        dim(a, (48, 0), (48, 40), '40', (6, 0))
        a.text(-56, 78, 'end bars 40 x 20 up to the broken line', size=6.5)
        K = C.Counter((p['kind'], size(p)) for p in P if p['box'] is not None)
        k = C.Counter(p['kind'] for p in P)
        if k['tunnel']:
            a = ax(f, [0.77, 0.55, 0.2, 0.34], 'C  Tunnel, from below', (-75, 95), (-40, 470))
            box(a, -70, -30, 70, 490, fc='#f2f2f2')
            box(a, 0, -30, 70, 490, fc='#f2f2f2')
            box(a, -40, 0, 80, 440, lw=1.4)
            [a.add_patch(Circle((x, 20 + 40 * i), 3.3, fc='w', ec='k', lw=0.6)) for x in (-20, 20) for i in range(11)]
            dim(a, (80, 0), (80, 440), '440', (18, 0))
        t = [
            'Steel 4 mm, grade 250, from flat bar 80 x 4. Edges broken. Countersunk so that the heads lie flush. Hold the plate on both parts with a clamp, drill through all of it, then tap the part behind it. Thread-locking compound, medium.',
            'Small screws: drill 4.2, tap M5, plate drilled to 5.5, torque 3.8 Nm.' + ' Tunnel: drill 5, tap M6, plate 6.6, 6.5 Nm.' * bool(k['tunnel']),  # fmt: skip
            f"A: {k['strap']} plates. Two screws M5x8 in each strap, four M5x12 in the edge bar of the panel. They share one plate where a strap stands above and another below. Sizes: "
            + ', '.join(f'{n} of {s}' for (q, s), n in sorted(K.items()) if q == 'strap')
            + '.',
            f"   Where an upright stands behind a strap, the plate is as wide as the free part beside it. {k['upright']} straps have no room for two screws there: they get two M5x12 through the strap into the wall of the upright, which holds the panel.",
            f"B: {k['panels']} plates 80 x 40 x 4, four M5x12 each, at the end of the panels where nothing lies below. {k['sill']} more joints need none: both panels are screwed to the same sill.",
            f"C: {k['tunnel']} plates 440 x 80 x 4, 22 screws M6x12 each." if k['tunnel'] else 'C: none. The first line has no tunnel over the aisle, FirstLine/Frame/loose.csv.',  # fmt: skip
            f"D: {k['web']} webs at the front lie on the edge of the panel: two M5x16 through the web into the edge bar, no plate.",
            'Where each one sits: Frame/splices.csv, with the numbers of its parts and joints. The plates are free of the frame, of every machine in every recorded move and of the rails for cables (calculated).',
        ]
        import textwrap

        f.text(
            0.04,
            0.5,
            '\n'.join('\n'.join(textwrap.wrap(q, 170, subsequent_indent='   ')) for q in t),
            size=8,
            va='top',
            linespacing=1.45,
        )
        pdf.savefig(f)
        plt.close(f)

        f = page('Floor of the aisle', 2)
        W = [(F['name'][q], b) for q, b in F['box'].items() if F['name'][q].startswith('Walkway')]
        beams = [b for q, b in F['box'].items() if F['name'][q] == 'Deck beam']
        a = ax(
            f, [0.04, 0.56, 0.92, 0.34], 'From above: x to the right, y up. Grey: deck beams', (-50, 4900), (820, 2200)
        )
        for b in beams:
            box(a, b[0][0], 840, b[1][0] - b[0][0], 1330, fc='#dddddd', ec='none')
        for n, b in W:
            d = b[1] - b[0]
            box(a, b[0][0], b[0][1], d[0], d[1])
            a.text(
                b[0][0] + d[0] / 2,
                b[0][1] + d[1] / 2,
                f"{n.split()[-1]}\n{d[0]:g} x {d[1]:g}",
                size=7,
                ha='center',
                va='center',
            )
        L = panels(F)
        for s in range(1, N['grating sheet'] + 1):
            a = ax(
                f,
                [0.04, 0.53 - 0.17 * s, 0.55, 0.15],
                f"Sheet {s} of {N['grating sheet']}: load bars along the long side",
                (-20, 5850),
                (-20, 1020),
            )
            box(a, 0, 0, FLOOR['long'], FLOOR['wide'])
            for q, at, long, wide, n in L:
                if q == s:
                    box(a, at, 0, long, wide, fc='#f2f2f2')
                    a.text(at + long / 2, wide / 2, f'{n.split()[-1]}\n{long:g}', size=7, ha='center', va='center')
        t = [
            TEXT['grating sheet'][0].upper() + TEXT['grating sheet'][1:] + '.',
            f"Cut {len(W)} panels: length along the load bars, 626 mm wide for all. Weld a bar 30 x 5 over the cut ends of the load bars (banding), paint the cuts with zinc paint.",
            'The ends rest on the deck beams. The gap to the next panel is 4 mm. No panel ends in the air.',
            f"Each panel gets four clips, {N['grating clip']} in all, near its corners. Drill 6.8 through the top wall of the beam between two bars and tap M8 once the panel lies in place. Screw M8x45, 20 Nm.",
            'The floor is the guard against a fall of 0.9 m. Do not walk in the aisle before all clips are tight.',
            'Trial load before the first use: two people on the middle of the longest panel. It must not rock or rattle.',
        ]
        f.text(0.62, 0.5, '\n'.join('\n'.join(textwrap.wrap(q, 68)) for q in t), size=8, va='top', linespacing=1.45)
        pdf.savefig(f)
        plt.close(f)

        f = page('Feet, anchors and level', 3)
        a = ax(
            f,
            [0.04, 0.5, 0.42, 0.4],
            'Sill under the plates on the floor, cut along its length',
            (-20, 450),
            (-90, 130),
        )
        box(a, 0, 20, 430, 75, fc='#f2f2f2')
        box(a, 3, 23, 424, 69, fc='w')
        box(a, -20, -90, 470, 90, fc='#dddddd', ec='none')
        for x in (107.5, 322.5):
            box(a, x - 4, -65, 8, 103, fc='w')
            box(a, x - 7, 23, 14, 8, fc='#bbbbbb')
            box(a, x - 9, 92, 18, 3, fc='w', ec='w')
        for x in (60, 370):
            box(a, x - 5, 6, 10, 34, fc='w')
            box(a, x - 9, 0, 18, 6.4, fc='#bbbbbb')
            box(a, x - 9, 12, 18, 5, fc='#bbbbbb')
        dim(a, (440, 0), (440, 95), '95', (8, 0))
        dim(a, (15, 0), (15, 20), '20', (-10, 0))
        a.text(107.5, 104, 'hole 18 for the spanner, then a plug', size=7, ha='center')
        a.text(60, -14, 'levelling screw M10', size=7, ha='center')
        a.text(215, -50, 'wedge anchor M8', size=7, ha='center')
        t = [
            f"Anchors: {N['anchor M10']} of M10x90 in the feet of the deck, the two uprights at the ends and the docks of the lift, {N['anchor M8']} of M8 in the sills. Slab of concrete C20/25 or better, 140 mm thick, no crack wider than 0.3 mm. Drill with a hammer drill, blow the hole out twice, set the anchor, then torque as its maker says: about 20 Nm for M8 and 45 Nm for M10.",
            'No anchor nearer than 60 mm to a joint or an edge of the slab. Ask the owner of the building for pipes and cables in the slab before the first hole.',
            '',
            'Order of work',
            '1  Chalk the outline of Plan/floor.pdf on the slab. Measure the height of the slab at all feet with a line laser. The highest foot is zero.',
            '2  Stand the feet and beams of the deck. Steel packers of 0.5, 1, 2 and 5 mm under each foot plate, as large as the plate.',
            '3  Screw the sills between the beams, then the uprights. Measure both diagonals of the deck.',
            '4  Limits: tops of all deck beams within 2 mm of one height, 1 mm between neighbours. Diagonals within 3 mm. Uprights within 2 mm over their height.',
            '5  Set the anchors of the feet, torque them, measure again.',
            '6  Shelves from below upwards, ties, webs and plates of page 1. Each shelf level within 1 mm per m along and across.',
            '7  Sills on the floor: top at 95 mm, set with their two levelling screws to 0.5 mm per m. Thin nut against the rivet nut, then the anchors. Measure again, because an anchor can pull the sill down.',
            '8  Floor of the aisle, page 2. Then close every hole for a spanner with its plug.',
            '9  Write the values on the test sheet Frame. After the machines stand in the line, and again after four weeks, repeat step 4 and the torque of ten anchors.',
            '',
            'The limits are chosen, no calculation gives them: each machine is levelled by itself and the lift learns every place after all machines stand (Control/START.md).',
        ]
        f.text(
            0.49,
            0.9,
            '\n'.join('\n'.join(textwrap.wrap(q, 98, subsequent_indent='    ' if q[:1].isdigit() else '')) for q in t),
            size=8,
            va='top',
            linespacing=1.4,
        )
        R = [(r['what'], str(r['needed']), str(r['buy'])) for r in rows(F) if not r['what'].startswith('plate')]
        f.text(0.04, 0.44, 'What            needed   buy', size=8, weight='bold', family='monospace')
        f.text(
            0.04,
            0.42,
            '\n'.join(f'{a:<20}{b:>5}{c_:>7}' for a, b, c_ in R),
            size=8,
            va='top',
            family='monospace',
            linespacing=1.35,
        )
        pdf.savefig(f)
        plt.close(f)


def test(F):
    """Plants faults. Each must be found by its own message."""
    import copy

    import numpy as np

    keep = {k: F[k] for k in F}

    def kit(item, n):
        def go(G):
            next(r for r in G['kit'] if r['item'] == item)['quantity'] = n

        return go

    def strap(G):
        j = next(j for p in plates(G) if p['kind'] == 'strap' for j in G['joints'] if j['key'] == p['joints'][0])
        b = next(k for k in (j['part_a'], j['part_b']) if not G['name'][k].startswith('Shelf panel'))
        G['box'][b] = G['box'][b] + np.array([0, 3.0, 0])

    def wall(G):
        p = next(p for p in plates(G) if p['kind'] == 'strap')
        G['others'] = (G['others'][0] + ['planted machine'], np.concatenate([G['others'][1], [p['box']]]))

    def below(G):
        p = next(p for p in plates(G) if p['kind'] in ('tunnel', 'panels'))
        b = p['box'] + np.array([[0, -2000.0, 0], [0, 2000.0, 0]])
        G['others'] = (G['others'][0] + ['planted machine'], np.concatenate([G['others'][1], [b]]))

    def long(G):
        k = next(k for k, n in G['name'].items() if n == 'Walkway panel 7')
        G['box'][k] = G['box'][k] + np.array([[0, 0, 0], [5000.0, 0, 0]])

    def more(G):
        G['joints'] += [copy.copy(j) for j in G['joints'] if j['type'] == 'floor anchor' and 'foot' in j['name_a']][:8]

    def price(G):
        G['price'] = None

    def cost(G):
        G['price']['price'] = '100'

    def upright(G):
        p = next(p for p in plates(G) if p['kind'] == 'upright')
        G['joints'] = [j for j in G['joints'] if {j['part_a'], j['part_b']} != {p['of'][0], p['of'][2]}]

    def count_up(G):
        G['no'] = {k: f'{int(k) + 1:03d}' if k.isdigit() else k for k in G['no']}

    T = [
        ('the number of a part is its place in the list plus one', count_up, 'does not name part'),
        ('strap not flush with the panel', strap, 'flush with neither'),
        ('a machine in the place of a plate', wall, 'stands in planted'),
        ('a machine under the whole joint of two panels', below, 'stands in planted'),
        ('panel longer than a sheet', long, 'one sheet of grating'),
        ('eight more feet than anchors', more, 'anchor M10'),
        ('one sheet of grating', kit('grating sheet', '1'), 'grating sheet'),
        ('too few screws', kit('screw M5x8', '100'), 'screw M5x8'),
        ('no plugs', kit('plug 12', '0'), 'plug 12'),
        ('no price', price, 'no price'),
        ('price too low', cost, 'does not cover'),
        ('upright that holds no panel', upright, 'no upright holds'),
    ]
    wrong = 0
    for name, plant, word in T:
        G = {k: copy.deepcopy(v) if k not in ('others', 'holes') else v for k, v in keep.items()}
        plant(G)
        found = [b for b in errors(G) if word in b]
        wrong += not found
        print('ok  ' if found else 'MISSED', name, '|', found[0] if found else '')
    print(f'{len(T)} planted faults, {wrong} missed')
    return wrong


def main(a):
    F = facts()
    if '--test' in a:
        return test(F)
    bad = errors(F)
    want = {SPLICES: text(places(F)), LIST: text(rows(F))}
    if '--check' in a:
        for p, t in want.items():
            if not p.exists() or p.read_text(encoding='utf-8') != t:
                bad.append(f'{p.name} is not what the frame needs now: run src/framekit.py')
        if not SHEET.exists():
            bad.append('Frame/fixings.pdf is missing')
    else:
        for p, t in want.items():
            p.write_text(t, encoding='utf-8', newline='\n')
        draw(F)
    for b in bad:
        print(b)
    N = count(F)
    print(
        f"{sum(v for k, v in N.items() if k.startswith('plate'))} plates, {N['anchor M10'] + N['anchor M8']} anchors, {N['grating sheet']} sheets of grating | faults {len(bad)}"
    )
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1:]) else 0)
