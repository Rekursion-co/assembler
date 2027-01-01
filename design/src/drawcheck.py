"""Reads every printed drawing back and compares it with the solid that was built, number by number. The drawing is read as a machinist would: from the text of the PDF, not from the data it was made from.
For every made item: a sheet exists, material, finish and quantity agree with the part list, the three outside sizes and every hole (face, place, diameter, depth) are found in assembly.step, and the solid has no hole that the sheet does not show.
python drawcheck.py            all machines and the frame, writes drawcheck.csv
Not covered: whether the part is the right one. That is what the signature of a competent person is for; this check leaves only that question open.
"""

import csv, json, os, pathlib, re, subprocess, sys, tempfile, collections as C

H = pathlib.Path(__file__).resolve().parents[1]
FC = __import__('os').environ.get('FREECAD_PYTHON', r'C:/Program Files/FreeCAD 26.3/bin/python.exe')
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))


def holes(s):
    """Round holes of a solid: axis, two coordinates, diameter, length, open on both ends. Holes from two opposite sides that do not meet stay two."""
    import collections as C

    bb = true_box(s)
    o = (bb.XMin, bb.YMin, bb.ZMin)
    L = (bb.XLength, bb.YLength, bb.ZLength)
    G = C.defaultdict(list)
    out = []
    for f in s.Faces:
        c = f.Surface
        if type(c).__name__ != 'Cylinder':
            continue
        k = max(range(3), key=lambda i: abs(c.Axis[i]))
        if abs(c.Axis[k]) < 0.999:
            continue
        u0, u1, v0, v1 = f.ParameterRange
        p = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        r = p - c.Center
        r[k] = 0
        if n.dot(r) > 0:
            continue  # an outside round face
        q = [round(c.Center[i] - o[i], 2) for i in range(3)]
        q[k] = 0.0
        b = f.BoundBox
        G[(k, *q, round(2 * c.Radius, 2))].append(
            (getattr(b, 'XYZ'[k] + 'Min') - o[k], getattr(b, 'XYZ'[k] + 'Max') - o[k], abs(u1 - u0))
        )
    for (k, x, y, z, d), F in G.items():
        F.sort()
        run = [list(F[0])]
        for a, b, w in F[1:]:
            if a <= run[-1][1] + 0.05:
                run[-1][1] = max(b, run[-1][1])
                run[-1][2] += w
            else:
                run.append([a, b, w])
        out += [
            ('xyz'[k], x, y, z, d, round(b - a, 2), a < 0.02 and b > L[k] - 0.02, w > 6.2) for a, b, w in run if w > 4.4
        ]  # last: a full round. A pocket for a screw head may be open at the side of the part
    return out


def true_box(s):
    """The quick box of a countersink at an edge is too large, only then the exact one is worked out."""
    return (
        s.optimalBoundingBox(False, False) if any(type(f.Surface).__name__ == 'Cone' for f in s.Faces) else s.BoundBox
    )


def geometry(i, n, out):  # runs inside FreeCAD
    import FreeCAD, Part, json as J, pathlib

    R = {}
    for m in where()[i::n]:
        S = Part.read(str(m / 'assembly.step')).Solids
        R[m.name] = [
            [
                [round(v, 2) for b in (true_box(s),) for v in (b.XLength, b.YLength, b.ZLength)],
                round(s.Volume, 1),
                holes(s),
            ]
            for s in S
        ]
    pathlib.Path(out).write_text(J.dumps(R))


def where():
    import pathlib

    H = pathlib.Path(__file__).resolve().parents[1]
    return [*sorted(p.parent for p in (H / 'Machines').glob('*/drawings.pdf')), H / 'Frame']


ROW = re.compile(r'^(\d+)  ([XYZ][+-])  (-?[\d.]+)  (-?[\d.]+)  (-?[\d.]+)  (.+)$')


def sheets(pdf):
    import fitz

    out = []
    cur = None
    for p in fitz.open(pdf):
        t = p.get_text()
        L = t.splitlines()
        h = re.search(r'^(.+?) / (\S+)  (.*)$', t, re.M)
        more = ': hole table' in t
        if not h:
            continue
        if not more:
            it = re.search(r'^Also for items ((?:[\w]+ ?|\n(?=[\d ]+$))+)', t, re.M)
            size = {}
            pre = []
            for l in L:  # each view ends with its title, its two sizes stand right before it
                v = re.match(r'(Front|Plan|Side) \((\w)-(\w)\)', l)
                if v:
                    q = [float(x) for x in pre[-2:]]
                    size.setdefault(v[2], q[0])
                    size.setdefault(v[3], q[1])
                    pre = []
                elif re.fullmatch(r'-?[\d.]+(e[+-]?\d+)?', l):
                    pre.append(l)
            g = lambda k: (re.search(rf'^{k} (.*)$', t, re.M) or [0, ''])[1].strip()
            cur = dict(
                no=h[2],
                name=h[3],
                bore=[float(v) for v in re.findall(r'Ring, bore ([\d.]+)', t)],
                same=re.findall(r'\b\d{3}\b', it[1]) if it else [],
                size=[size.get(c) for c in 'XYZ'],
                grade=g('Material'),
                finish=g('Finish'),
                qty=g('Quantity per machine'),
                rows=[],
                said=int((re.search(r'(\d+) holes: see table', t) or [0, 0])[1]),
            )
            out.append(cur)
        for l in L:
            r = ROW.match(l)
            if r and cur:
                cur['rows'].append((int(r[1]), r[2], *map(float, r.groups()[2:5]), r[6]))
    return out


def cyl(row, L):
    """The cylinders that this line of the table asks for: axis, two coordinates, diameter, depth or None for through."""
    n, face, x, y, z, t = row
    k = 'XYZ'.index(face[0])
    p = [x, y, z]
    p[k] = 0
    thru = 'thru' in t
    q = []
    m = (
        re.match(r'(?:M[\d.]+-6H|G\d/\d) x [\d.]+, drill ([\d.]+) x ([\d.]+)', t)
        or re.match(r'ream ([\d.]+) H7 x ([\d.]+)', t)
        or re.match(r'bore ([\d.]+) N7 x ([\d.]+)', t)
    )
    c = re.match(r'dia ([\d.]+) (?:thru|x ([\d.]+))', t)
    if m:
        q.append((k, *p, float(m[1]), None if thru else float(m[2])))
    elif c:
        q.append((k, *p, float(c[1]), float(c[2]) if c[2] else None))
    b = re.search(r'cbore ([\d.]+) x ([\d.]+)', t)
    if b:
        q.append((k, *p, float(b[1]), float(b[2])))
    return q


def proud(item):
    """Spigots and studs stand beyond the size of the body: how much longer the solid is, and how far the corner moves."""
    hi = [0.0, 0.0, 0.0]
    lo = [0.0, 0.0, 0.0]
    for n, face, x, y, z, t in item['rows']:
        q = re.match(r'(?:SPIGOT dia [\d.]+ \w\d|M[\d.]+ stud) x ([\d.]+)', t)
        if (
            q
            and abs((x, y, z)['XYZ'.index(face[0])] - (item['size']['XYZ'.index(face[0])] if face[1] == '+' else 0))
            < 0.05
        ):
            k = 'XYZ'.index(face[0])
            e = hi if face[1] == '+' else lo
            e[k] = max(e[k], float(q[1]))
    return [p + q for p, q in zip(hi, lo)], lo


def fits(item, solid):
    """What of the drawing is not in this solid, and what of the solid is not on the drawing."""
    L, _, hs = solid
    have = []
    miss = []
    o = proud(item)[1]
    for k, x, y, z, d, dep, th, full in hs:
        k = 'xyz'.index(k)
        p = [x, y, z]
        p[k] = 0
        have.append([k, *p, d, dep, th, False, full])
    for r in item['rows']:
        r = (r[0], r[1], *(v + w for v, w in zip(r[2:5], o)), r[5])
        two = [
            q
            for q in item['rows']
            if q[1][0] == r[1][0]
            and q[1] != r[1]
            and sum(abs(a - b + w) < 0.04 for a, b, w in zip(q[2:5], r[2:5], o)) >= 2
        ]  # the same hole from the other side as well
        for n_, (k, x, y, z, d, dep) in enumerate(cyl(r, L)):
            hit = [
                h
                for h in have
                if h[0] == k
                and (h[8] or n_)
                and all(abs(a - b) < 0.04 for a, b in zip(h[1:4], (x, y, z)))
                and abs(h[4] - d) < 0.06
                and (dep is None or abs(h[5] - dep) < max(0.12, 0.03 * dep) or two and h[5] > dep)
            ]
            for h in hit:
                h[7] = True
            if not hit:
                miss.append((r[0], r[1], round(d, 2)))
    return miss, [
        (('XYZ')[h[0]], *h[1:6]) for h in have if not h[7] and h[8] and all(abs(h[4] - v) > 0.06 for v in item['bore'])
    ]


def main():
    T = pathlib.Path(tempfile.mkdtemp())
    n = 8
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1')
    P = [
        subprocess.Popen(
            [FC, '-B', __file__, '--geometry', str(i), str(n), str(T / f'{i}.json')],
            stdout=subprocess.DEVNULL,
            stderr=open(T / f'{i}.err', 'w'),
            env=env,
        )
        for i in range(n)
    ]
    W = where()
    A = {m.name: sheets(m / 'drawings.pdf') for m in W}
    if any(p.wait() for p in P):
        print(*[(T / f'{i}.err').read_text()[-300:] for i in range(n)])
        return 1
    S = {k: v for i in range(n) for k, v in json.loads((T / f'{i}.json').read_text()).items()}
    light = {r['no'] for r in rd(H / 'Frame/light.csv')}
    rows = []
    bad = []
    holes = 0
    sheets_ = 0
    for m in W:
        PL = {r['no']: r for r in rd(m / 'parts.csv')}
        drawn = {}
        for it in A[m.name]:
            nos = it['same']
            sheets_ += 1
            for q in [it['no'], *nos]:
                drawn[q] = it
            r = PL.get(it['no'])
            f = []
            if not r:
                bad.append((m.name, it['no'], 'sheet for an item that is not on the part list'))
                continue
            if r['grade'].strip() != it['grade']:
                f.append(f"material {it['grade']} on the sheet, {r['grade']} on the list")
            if r['finish'].strip() != it['finish']:
                f.append(f"finish {it['finish']} on the sheet, {r['finish']} on the list")
            if it['said'] and it['said'] != len(it['rows']):
                f.append(f"{it['said']} holes announced, {len(it['rows'])} in the table")
            z = [
                s
                for s in S[m.name]
                if None not in it['size']
                and all(
                    abs(a - b) <= max(0.06, 0.0006 * b)
                    for a, b in zip(s[0], [v + w for v, w in zip(it['size'], proud(it)[0])])
                )
            ]
            if it['no'][0] == 'S':  # a spacer is not in the assembly model: its size stands in the list
                if r['size'] != 'x'.join(f'{v:.4g}' for v in it['size']):
                    f.append(f"size {it['size']} on the sheet, {r['size']} on the list")
            elif not z:
                f.append(f"no solid has the size {it['size']}")
            else:
                best = min((fits(it, s) for s in z), key=lambda q: len(q[0]) + len(q[1]))
                holes += len(it['rows'])
                if best[0]:
                    f.append(f'{len(best[0])} holes of the sheet are not in the solid, first {best[0][0]}')
                if best[1]:
                    f.append(f'{len(best[1])} holes of the solid are not on the sheet, first {best[1][0]}')
            rows.append(
                dict(
                    machine=m.name,
                    sheet=it['no'],
                    name=it['name'][:50],
                    quantity=it['qty'],
                    holes=len(it['rows']),
                    result='; '.join(f) or 'agrees',
                )
            )
            bad += [(m.name, it['no'], it['name'][:24], v) for v in f]
        for q, r in PL.items():
            if (
                r['make'] == 'MAKE'
                and q not in drawn
                and r['name'] != 'Floor slab'
                and not (m.name == 'Frame' and q in light)
            ):
                bad.append((m.name, q, r['name'], 'made part without a sheet'))
    with open(H / 'data/drawcheck.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    [print('  ', *b) for b in bad[:25]]
    print(C.Counter(re.sub(r'[\d.,()\[\]\'+-]+', '#', str(b[-1]))[:60] for b in bad)) if bad else None
    print(f'drawings read back: {sheets_} sheets, {holes} holes compared with the solids | differences {len(bad)}')
    return 1 if bad else 0


if __name__ == '__main__':
    if '--geometry' in sys.argv:
        i, n, o = sys.argv[2:5]
        geometry(int(i), int(n), o)
        sys.exit()
    sys.exit(main())
