"""Builds every holder of Holders/shapes.json as one solid in FreeCAD: STEP for each, STL for the printed ones. Checks: one valid solid, the real part
does not touch it, the screw holes are really open. Run with FreeCAD's Python: holdersolid.py part of parts [folder].
With folder Stages it does the same for the brackets of the driven stages, with the holes of Stages/fixings.csv."""

import sys

sys.dont_write_bytecode = True
import FreeCAD, Part

V = FreeCAD.Vector
import csv, json, pathlib, re  # after FreeCAD, whose start-up clears these names

F = sys.argv[3] if len(sys.argv) > 3 else 'Holders'
H = pathlib.Path(__file__).resolve().parents[1] / F
i, n = int(sys.argv[1]), int(sys.argv[2])
S = json.loads((H / 'shapes.json').read_text())
R = {
    r['no']: r for r in csv.DictReader(open(H / ('adapters.csv' if F == 'Stages' else 'holders.csv'), encoding='utf-8'))
}
out = []
ONE = {}  # brackets that are one part: the part takes the bodies and holes of all, the others get no solid
if F == 'Stages' and (H / 'one_piece.json').exists():
    TO = {a: b for a, b, *_ in json.loads((H / 'one_piece.json').read_text())}
    for a in TO:
        b = a
        while b in TO:
            b = TO[b]
        ONE.setdefault(b, []).append(a)
    for b, L in ONE.items():
        S[b]['bodies'] = [S[q]['body'] for q in (b, *L) if 'body' in S[q]]
        S[b]['cut'] = [c for q in (b, *L) for c in S[q]['cut']]
        S[b]['holes'] = [h for q in (b, *L) for h in S[q]['holes']]
        S[b]['add'] = S[b]['add'] + [x for q in L for x in S[q]['add']]
        for a in L:
            del S[a]


def bx(b):
    return Part.makeBox(b[3] - b[0], b[4] - b[1], b[5] - b[2], V(*b[:3]))


def cyl(p, k, d, r, a, L):
    u = [0, 0, 0]
    u[k] = d
    return Part.makeCylinder(r, L, V(*[c + e * a for c, e in zip(p, u)]), V(*u))


CLEAR = {2.0: 2.4, 2.5: 2.9, 3.0: 3.4, 4.0: 4.5, 5.0: 5.5, 6.0: 6.6, 8.0: 9.0}
TAP = {2.0: 1.6, 2.5: 2.05, 3.0: 2.5, 4.0: 3.3, 5.0: 4.2, 6.0: 5.0, 8.0: 6.8}
HEAD = {2.0: 4.4, 2.5: 5.0, 3.0: 6.5, 4.0: 8.0, 5.0: 10.0, 6.0: 11.0, 8.0: 15.0}
SCREW = {}
SHEETS = []  # the heads of our own sensors get a sheet each, holders.pdf in their folder
if (
    F == 'Stages'
):  # the screws that hold the bracket, Stages/fixings.csv: every piece named on that side of the joint gets its share of the hole
    for r in csv.DictReader(open(H / 'fixings.csv', encoding='utf-8')):
        k, d, M, p = 'xyz'.index(r['along']), int(r['into']), float(r['M']), [float(r[c]) for c in 'xyz']
        t, sk, th = float(r['clear_mm']), float(r['sunk_mm']), float(r['thread_mm'])
        for side in ('clear_part', 'thread_part'):
            lab = r[side]
            js = (
                [w for w in lab.split(' with ')[-1].split('+') if w[:1] == 'J' and w[1:].isdigit()]
                if ' of ' not in lab
                else []
            )
            for w in js:
                # a spacer plate, 'bed with J047', lets the screw pass: its thread is in the part behind
                SCREW.setdefault(w, []).append(
                    (side == 'thread_part' and ' with ' not in lab, k, d, M, p, t, sk, th, lab == w)
                )
for no in list(S)[i::n]:
    s = S[no]
    b = bx(s['add'][0])
    for a in s['add'][1:]:
        b = b.fuse(bx(a))
    b = b.removeSplitter()
    for c in s['cut']:
        b = b.cut(bx(c))
    if 'slant' in s:  # the seat of a mirror at 45 degrees: 12.5 x 12.5 x 2 mm, its face goes through M
        M, E, D = (V(*v) for v in s['slant'])
        n, u = (E + D).normalize(), (E - D).normalize()
        w = E.cross(D)
        base = [M + u * i * 6.45 + w * j * 6.7 - n * 2.0 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        b = b.cut(Part.Face(Part.makePolygon(base)).extrude(n * 10.5))
    top = max(max(a[3:]) - min(a[:3]) for a in s['add']) + 400
    for v, x, y, z, k, d, M, pen, hd, t in s['holes']:
        if v == 'bond':
            continue
        if v in ('pin', 'tube'):
            b = b.cut(cyl((x, y, z), int(k), int(d), M / 2 + 0.01, -1, pen))
            continue
        b = b.cut(
            cyl(
                (x, y, z),
                int(k),
                int(d),
                (
                    {2.5: 1.05, 3.0: 1.25, 4.0: 1.65, 5.0: 2.1, 6.0: 2.5}.get(M, M * 0.42)
                    if v == 'thread'
                    else M / 2 + 0.25
                ),
                -1,
                (pen + 1.5) if v == 'thread' else top,
            )
        )
        if v != 'thread':
            b = b.cut(cyl((x, y, z), int(k), int(d), hd / 2 + 0.3, t - (0.6 * M if v == 'sunk' else 0), top))
    weak = []
    for tapped, k, d, M, p, t, sk, th, alone in [w for q in (no, *ONE.get(no, [])) for w in SCREW.get(q, [])]:
        if tapped:
            core = cyl(p, k, d, M / 2 + 0.6, 0, th)
            if alone and b.common(core).Volume < 0.75 * core.Volume:
                weak.append(f'M{M:g} at {p}: only {b.common(core).Volume / core.Volume:.0%} material round the thread')
            b = b.cut(cyl(p, k, d, TAP[M] / 2, -0.1, th + 0.1))
        else:
            b = b.cut(cyl(p, k, -d, CLEAR[M] / 2, -0.1, t + sk + 0.2))
            if sk > 0.3:
                b = b.cut(cyl(p, k, -d, HEAD[M] / 2, t, sk + 0.2))
    so = sorted(b.Solids, key=lambda q: -q.Volume)
    crumbs = sum(q.Volume for q in so[1:])
    bad = []
    bad += weak
    if not so:
        bad.append('nothing left')
    else:
        if crumbs > 0.03 * so[0].Volume:
            bad.append(f'{len(so)} pieces')
        b = so[0]
        if not b.isValid():
            bad.append('invalid')
        if any(b.common(bx(q)).Volume > 0.5 for q in s.get('bodies') or ([s['body']] if 'body' in s else [])):
            bad.append('real part does not go in')
        bb = b.BoundBox
        m = b.copy()
        m.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
        name = f"{no}_{R[no]['machine']}_{''.join(c if c.isalnum() or c == '-' else '_' for c in R[no]['item'])}"
        m.exportStep(str(H / f'{name}.step'))
        if 'electronics' in F:
            SHEETS.append((f"{no}, {R[no]['machine']} {R[no]['item']}: {R[no]['result']}", m, R[no]))
        if 'printed' in R[no].get('material', ''):
            m.exportStl(str(H / f'{name}.stl'))
        out.append(
            dict(
                no=no,
                volume_cm3=round(b.Volume / 1000, 2),
                size='x'.join(f'{q:.0f}' for q in (bb.XLength, bb.YLength, bb.ZLength)),
                bad='; '.join(bad),
            )
        )
    if not so:
        out.append(dict(no=no, volume_cm3=0, size='', bad='; '.join(bad)))
if SHEETS:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import matplotlib

    matplotlib.use('Agg')
    from matplotlib.backends.backend_pdf import PdfPages

    import drawsolid, finish

    with PdfPages(H / 'holders.pdf', metadata={'CreationDate': None, 'Title': 'Heads of our own sensors'}) as pdf:
        for title, m, r in SHEETS:
            lines = [
                r['material'],
                'Finish: ' + finish.of(r['material']),
                f"Pieces in a line: {r['quantity']}",
                'Fixing: ' + r['fixing'],
                *re.findall(r'.{1,70}(?:\s|$)', 'Holds: ' + r['hold']),
            ]
            if 'slant' in S[r['no']]:
                lines.append('Slope for a mirror of 12.5 x 12.5 x 2 mm, glued')
            drawsolid.sheet(pdf, m, title, lines)
        finish.figure(pdf)
(H / f'part_{i}.json').write_text(json.dumps(out))
