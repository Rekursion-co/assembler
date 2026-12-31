"""Reads every sheet of the brackets, drive parts, holders, slides, units and feeds back and compares it with the solid, number by number. The sheet is read as a machinist
would, from the text of the PDF. This file shares no code with sheets.py, which draws them.

    python sheetcheck.py          all sheets, writes data/sheetcheck.csv
    python sheetcheck.py --test   plants faults of the kinds that were found by hand, each must be noticed

For every part: there is a sheet, its three sizes are right, every round face of the solid stands in the table with its diameter, place and both ends, every line of the
table is in the solid over its whole length (two seats must not become one bore), every corner of the part can be measured from a number on the sheet, every fit and
thread named in the part tables is printed, a turned part has lathe steps for every diameter, and no text runs off the page.
Not covered: whether the part is the right one, and whether a tolerance is needed where none is named."""

import collections as C, copy, csv, hashlib, json, math, os, pathlib, re, subprocess, sys, tempfile
import bodies

H = pathlib.Path(__file__).resolve().parents[1]
FC = os.environ.get('FREECAD_PYTHON', r'C:/Program Files/FreeCAD 26.3/bin/python.exe')
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
NUM = r'-?\d+(?:\.\d+)?'


def solids(i, n, src, out):  # runs inside FreeCAD
    import FreeCAD, Part  # noqa: E401
    import json as J, math, pathlib  # noqa: E401  FreeCAD clears the names that were imported before it

    R = {}
    for path in J.load(open(src, encoding='utf-8'))[int(i) :: int(n)]:
        s = max(Part.read(path).Solids, key=lambda q: q.Volume)
        try:
            u = s.removeSplitter().Solids  # lines without a step are not corners
        except Exception:
            u = []
        if len(u) == 1 and u[0].isValid() and abs(u[0].Volume - s.Volume) < 1e-3 * max(1, s.Volume**0.5):
            s = u[0]
        b = s.optimalBoundingBox(False, False)
        o = FreeCAD.Vector(b.XMin, b.YMin, b.ZMin)
        rounds, odd = [], []
        meet = {}  # which surfaces meet at each point: a corner needs three
        for f in s.Faces:
            g = f.Surface
            t = type(g).__name__
            P = [[round(q, 3) for q in v.Point - o] for v in f.Vertexes]
            if t == 'Plane':
                n = f.normalAt(0, 0)
                sign = (t, *(round(q, 3) + 0.0 for q in n), round(n.dot(f.Vertexes[0].Point - o), 1))
            else:
                sign = (
                    t,
                    *(round(abs(q), 2) for q in getattr(g, 'Axis', (0, 0, 0))),
                    round(getattr(g, 'Radius', 0), 1),
                    *(round(q, 1) for q in getattr(g, 'Center', o) - o),
                )
            for p in P:
                meet.setdefault(tuple(round(q, 1) for q in p), set()).add(sign)
            if t == 'Plane':
                continue
            if t in ('Cylinder', 'Cone') and max(map(abs, g.Axis)) > 0.99999:
                k = [abs(q) > 0.5 for q in g.Axis].index(True)
                c = g.Center - o
                q = f.BoundBox
                lo, hi = [(q.XMin, q.XMax), (q.YMin, q.YMax), (q.ZMin, q.ZMax)][k]
                lo, hi = lo - o[k], hi - o[k]
                a, z = sorted((f.ParameterRange[0], f.ParameterRange[1]))
                m = f.valueAt((a + z) / 2, (f.ParameterRange[2] + f.ParameterRange[3]) / 2) - o - c
                w = f.normalAt((a + z) / 2, (f.ParameterRange[2] + f.ParameterRange[3]) / 2)
                m[k] = 0
                d = 2 * g.Radius if t == 'Cylinder' else None
                e = dict(
                    k=k,
                    c=[round(v, 3) for v in c],
                    lo=round(lo, 3),
                    hi=round(hi, 3),
                    d=d,
                    hollow=w.dot(m) < 0,
                    turn=z - a,
                )
                if t == 'Cone':
                    e['ends'] = sorted(
                        round(2 * math.hypot(*[(p[j] - c[j]) for j in range(3) if j != k]), 2) for p in P
                    )
                rounds.append(e)
            else:
                e = {}
                if t == 'Cylinder':
                    w = [(v.Point - g.Center).dot(g.Axis) for v in f.Vertexes]
                    e = dict(
                        d=round(2 * g.Radius, 3),
                        ends=[[round(q, 3) for q in g.Center + g.Axis * v - o] for v in (min(w), max(w))],
                    )
                odd.append(
                    dict(
                        e,
                        t=t,
                        P=P,
                        box=[
                            round(v, 2)
                            for v in (
                                f.BoundBox.XMin - o[0],
                                f.BoundBox.YMin - o[1],
                                f.BoundBox.ZMin - o[2],
                                f.BoundBox.XMax - o[0],
                                f.BoundBox.YMax - o[1],
                                f.BoundBox.ZMax - o[2],
                            )
                        ],
                    )
                )
        R[path] = dict(
            size=[round(v, 3) for v in (b.XLength, b.YLength, b.ZLength)],
            corners=sorted(
                {
                    tuple(round(q, 2) for q in v.Point - o)
                    for v in s.Vertexes
                    if len(meet.get(tuple(round(round(q, 3), 1) for q in v.Point - o), 'all')) > 2
                }
            ),
            rounds=rounds,
            odd=odd,
        )
    pathlib.Path(out).write_text(J.dumps(R))


# ---------------------------------------------------------------- what the sheet says

LINE = re.compile(rf'^\s*(\d+) ([xyz])\s+([xyz]) ({NUM})\s+([xyz]) ({NUM})\s+({NUM})\s+({NUM})\s\s(.*)$')
ODD = re.compile(r'^\s*(\d+) -\s+(.*)$')


def read(pdf):
    """{part name with blanks: sheet}"""
    import fitz

    out, cur = {}, None
    doc = fitz.open(pdf)
    for page in doc:
        W = page.rect
        T = []
        for b in page.get_text('dict')['blocks']:
            for l in b.get('lines', ()):
                s = ''.join(q['text'] for q in l['spans'])
                if s.strip():
                    T.append(
                        (
                            round(l['bbox'][0]),
                            round(l['bbox'][1], 1),
                            s,
                            l['spans'][0]['size'],
                            l['spans'][0]['font'],
                            l['bbox'],
                            abs(l['dir'][0]) > 0.5,
                        )
                    )
        off = [t[2] for t in T if t[5][0] < W.x0 or t[5][2] > W.x1 or t[5][1] < W.y0 or t[5][3] > W.y1]
        heads = [t for t in T if 'Bold' in t[4] and t[1] < 40 and t[3] > 6]
        more = [t for t in heads if t[2].endswith(', continued')]
        if any(t[2] == 'General notes' for t in heads):  # finishcheck.py reads this page
            continue
        if not more:
            h = max((t for t in heads if t[0] > 700), key=lambda t: t[3])
            cur = out[h[2].strip()] = dict(
                page=page.number + 1, size=None, faces=[[], [], []], rows={}, lathe=[], text=[], off=[]
            )
        cur['off'] += off
        if any(t[2].startswith('mm, from the lowest corner') for t in T):
            cur['foot'] = True
        text = sorted(
            (t for t in T if t[6] and (more or t[0] > 700)), key=lambda t: (t[0] > 560 if more else 0, t[1], t[0])
        )
        lathe = cur.get('in', False)
        for t in text:
            s = t[2].rstrip()
            q = re.match(rf'Size ({NUM}) x ({NUM}) x ({NUM})$', s)
            f = re.match(r'Faces across ([xyz]) at (.*)$', s)
            m, o = LINE.match(s), ODD.match(s)
            if q:
                cur['size'] = [float(v) for v in q.groups()]
            elif f:
                cur['faces']['xyz'.index(f[1])] += [float(v) for v in f[2].split()]
            elif 'Courier' in t[4] and m:
                k = 'xyz'.index(m[2])
                at = [None] * 3
                at['xyz'.index(m[3])], at['xyz'.index(m[5])] = float(m[4]), float(m[6])
                cur['rows'][int(m[1])] = dict(k=k, at=at, a=float(m[7]), b=float(m[8]), what=m[9].strip())
                cur['last'] = int(m[1])
            elif 'Courier' in t[4] and o:
                cur['rows'][int(o[1])] = dict(k=None, what=o[2].strip())
                cur['last'] = int(o[1])
            elif 'Courier' in t[4] and re.match(r'\s*[|\u2502] ', s):
                cur['rows'][cur['last']]['what'] += ' ' + s.strip()[2:]
            elif s == 'Lathe':
                lathe = True
            elif lathe:
                (
                    cur['lathe'].append(s)
                    if re.match(r'\d+\. ', s)
                    else cur['lathe'].__setitem__(-1, cur['lathe'][-1] + ' ' + s.strip())
                )
            elif 'Courier' not in t[4] and t[3] < 7.5:
                cur['text'].append(s)
        cur['in'] = lathe
    return out


def dia(what):
    """All diameters that a line gives."""
    if re.match(r'(bore )?M[\d.]+-6H', what):
        return [float(re.search(rf'drill ({NUM})', what)[1])]
    m = re.match(r'(?:outside|round) M([\d.]+)(?:x[\d.]+)?-6g', what)
    if m:
        return [float(m[1])]
    if what.startswith('slot'):
        return [float(re.match(rf'slot ({NUM})', what)[1])]
    r = re.search(rf'round R({NUM})', what)
    return [2 * float(r[1])] if r else [float(v) for v in re.findall(rf'Ø({NUM})', what)]


def ends(what):
    """Corners or middles that a slot or a slanted face names, as {axis: value}."""
    return [
        {a: float(v) for a, v in ((m[1], m[2]), (m[3], m[4]))}
        for m in re.finditer(rf'([xyz]) ({NUM}) ([xyz]) ({NUM})(?= and|,|$)', what)
    ]


# ---------------------------------------------------------------- comparison


def compare(sheet, solid, says):
    """What is wrong with this sheet. says: note and other text of the tables."""
    bad = []
    if not sheet['size'] or any(abs(a - b) > 0.02 + 0.0002 * b for a, b in zip(sheet['size'], solid['size'])):
        bad.append(f"size {sheet['size']} on the sheet, {solid['size']} in the solid")
    rows = sheet['rows']
    if sorted(rows) != list(range(1, len(rows) + 1)):
        bad.append('a line of the table is missing')
    used = C.defaultdict(list)
    for f in solid['rounds']:
        i, j = [v for v in range(3) if v != f['k']]
        hit = None
        for n, r in rows.items():
            if r['k'] != f['k']:
                continue
            D = dia(r['what'])
            if f['d'] is None:  # a cone
                if 'to Ø' not in r['what'] or any(
                    min(abs(v - d) for d in D) > 0.03 for v in f['ends'][:1] + f['ends'][-1:]
                ):
                    continue
            elif not D or min(abs(d - f['d']) for d in D) > 0.081 or 'to Ø' in r['what']:
                continue
            if abs(r['at'][i] - f['c'][i]) > 0.035 or abs(r['at'][j] - f['c'][j]) > 0.035:
                E = ends(r['what']) if r['what'].startswith('slot') else []
                if len(E) != 2:
                    continue
                p, q = [(e['xyz'[i]], e['xyz'[j]]) for e in E]
                c = (f['c'][i], f['c'][j])
                if abs(math.dist(p, c) + math.dist(c, q) - math.dist(p, q)) > 0.05:
                    continue
            if f['lo'] < r['a'] - 0.03 or f['hi'] > r['b'] + 0.03:
                continue
            if (
                f['d'] is not None
                and not r['what'].startswith('slot')
                and f['turn'] > 6.2
                and f['hollow'] == (r['what'].startswith('outside'))
            ):
                continue
            hit = n
            used[n].append(f)
            break
        if hit is None:
            bad.append(
                f"{'bore' if f['hollow'] else 'round'} {f['d'] and round(f['d'], 2) or f.get('ends')} along {'xyz'[f['k']]} at {f['c']} from {f['lo']} to {f['hi']} is not on the sheet"
            )
    for n, F in used.items():  # a bore that is drawn 0.02 mm over a round size is a seat, whatever the tables say
        r = rows[n]['what']
        if (
            any(f['hollow'] and f['d'] and 0.015 < f['d'] - round(f['d'], 1) < 0.035 for f in F)
            and not re.search(r'Ø[\d.]+ [A-Z]\d+ \(\S+/\S+\)', r)
            and not r.startswith('M')
        ):
            bad.append(f'line {n}, {r[:30]}, is a seat in the solid and has no fit')
    for n, r in rows.items():
        if r['k'] is None:
            continue
        if (
            r['what'].startswith('slanted') or 'round R' in r['what'] and n not in used
        ):  # no round face in the solid, so its corners must lie on it
            if sum(near(p, r, r['k']) for p in solid['corners']) < 3:
                bad.append(f"line {n}, {r['what'][:30]}, is not in the solid")
            continue
        F = sorted((f['lo'], f['hi']) for f in used[n])
        if not F and r['what'].startswith('slot') and sum(near(p, r, r['k']) for p in solid['corners']) >= 12:
            continue  # a slot whose ends are chains of short flats: their corners lie on it
        if not F:
            bad.append(f"line {n}, {r['what'][:30]}, is not in the solid")
            continue
        at = F[0][0]
        if abs(at - r['a']) > 0.03:
            bad.append(f"line {n} starts at {r['a']} and the solid at {at}")
        for a, b in F:
            if a > at + 0.03:
                bad.append(f"line {n} runs through, but between {at} and {a} the solid has no such face")
            at = max(at, b)
        if abs(at - r['b']) > 0.03:
            bad.append(f"line {n} ends at {r['b']} and the solid at {at}")
    for f in solid['odd']:
        if 'd' in f:
            for r in rows.values():
                E = [[float(v) for v in q] for q in re.findall(rf'\(({NUM}), ({NUM}), ({NUM})\)', r['what'])]
                if (
                    r['k'] is None
                    and len(E) == 2
                    and 'leans' in r['what']
                    and dia(r['what'])[:1]
                    and min(abs(v - f['d']) for v in dia(r['what'])[:1]) < 0.081
                ):
                    if (
                        max(math.dist(a, b) for a, b in zip(E, f['ends'])) < 0.04
                        or max(math.dist(a, b) for a, b in zip(E, f['ends'][::-1])) < 0.04
                    ):
                        break
            else:
                bad.append(f"leaning bore {f['d']} from {f['ends'][0]} to {f['ends'][1]} is not on the sheet")
        elif not any(r['k'] is None and 'lies in' in r['what'] and _box(r['what'], f['box']) for r in rows.values()):
            bad.append(f"curved face {f['t']} in {f['box']} is not on the sheet")
    # every corner can be measured from numbers on the sheet
    lone = []
    level = lambda p, k: min((abs(p[k] - v) for v in sheet['faces'][k]), default=9) < 0.021
    for p in solid['corners']:
        for k in range(3):
            if level(p, k):
                continue
            ok = False
            for r in rows.values():
                if r['k'] is None:
                    B = [float(v) for m in re.finditer(rf'[xyz] ({NUM}) to ({NUM})', r['what']) for v in m.groups()]
                    ok = (
                        len(B) == 6
                        and all(B[2 * i] - 0.03 <= p[i] <= B[2 * i + 1] + 0.03 for i in range(3))
                        or any(
                            math.dist(p, [float(v) for v in m]) < 0.03
                            for m in re.findall(rf'\(({NUM}), ({NUM}), ({NUM})\)', r['what'])
                        )
                    )
                elif r['k'] == k:
                    ok = min(abs(p[k] - r['a']), abs(p[k] - r['b'])) < 0.021 and near(p, r, k)
                else:
                    ok = near(p, r, r['k'])
                if ok:
                    break
            # where two round or slanted faces meet, the corner follows from both, and so it does where a slanted face ends at a flat one
            slant = [r for r in rows.values() if r['k'] not in (None, k) and r['what'].startswith('slanted')]
            if (
                not ok
                and sum(touches(p, r) for r in rows.values()) < 2
                and not any(touches(p, r) and level(p, 3 - k - r['k']) for r in slant)
            ):
                lone.append((p, 'xyz'[k]))
    if lone:
        bad.append(f'{len(lone)} corners cannot be measured from the sheet, first {lone[0][1]} of {lone[0][0]}')
    said = ' '.join(r['what'] for r in rows.values())
    for v, c in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?) ?([HNGF][5-9]|[hgfmnp][5-9])\b', says):
        m = re.search(rf'Ø{float(v):g} {c} \((\S+)/(\S+)\)', said)
        if not m:
            bad.append(f'fit {v} {c} is named in the tables and not on the sheet')
        elif not 0.003 < float(m[1]) - float(m[2]) < 0.2:
            bad.append(f'fit {v} {c} without limits')
    M = C.Counter(float(v) for v in re.findall(r'\bM([\d.]+)(?:x[\d.]+)?-6[Hg]', said))
    for n, v in re.findall(r'(\d+) x M([\d.]+) thread', says):
        if M[float(v)] < int(n):
            bad.append(f'{n} threads M{v} are planned and {M[float(v)]} on the sheet')
    for v in re.findall(
        r'\bM(\d+(?:\.\d+)?)(?:x[\d.]+)? threads?\b', re.sub(r'\d+ x M[\d.]+ thread', '', says)
    ) + re.findall(r'threads? M(\d+(?:\.\d+)?)', says):
        if not M[float(v)]:
            bad.append(f'a thread M{v} is named in the tables and not on the sheet')
    for n, v in re.findall(r'(two|three|four)? ?\bM(\d+(?:\.\d+)?) (?:grub|set) screws?\b', says):
        n = dict(two=2, three=3, four=4).get(n, 1)
        if M[float(v)] < n:
            bad.append(f'{n} threads for the M{v} set screw are named in the tables and {M[float(v)]} on the sheet')
    # turned parts
    S = solid['size']
    for k in range(3):
        i, j = [v for v in range(3) if v != k]
        O = [
            f
            for f in solid['rounds']
            if f['k'] == k
            and f['d']
            and not f['hollow']
            and f['turn'] > 3
            and abs(f['c'][i] - S[i] / 2) < 0.05
            and abs(f['c'][j] - S[j] / 2) < 0.05
        ]
        like = abs(S[i] - S[j]) < 0.3 and O and abs(max(f['d'] for f in O) - max(S[i], S[j])) < 0.3
        if (
            O
            and (like or 'turned' in says)
            and not re.search('printed|sheet|, rolled|, folded|, bent' + ('' if 'turned' in says else '|rubber'), says)
        ):
            if not sheet['lathe']:
                bad.append('turned part without steps for the lathe')
                break
            t = ' '.join(sheet['lathe'])
            named = {int(v) for q in re.findall(r'[Ll]ine (\d+(?:, \d+)*)', t) for v in q.split(', ')}
            for n, r in rows.items():
                if n not in named:
                    bad.append(f"line {n}, {r['what'][:30]}, is in no work step")
            break
    if sheet['off']:
        bad.append(f"text runs off the page: {sheet['off'][0][:40]}")
    if not sheet.get('foot'):
        bad.append('no general tolerance')
    return bad


def _box(what, b):
    B = [float(v) for m in re.finditer(rf'[xyz] ({NUM}) to ({NUM})', what) for v in m.groups()]
    return len(B) == 6 and all(abs(B[2 * i] - b[i]) < 0.06 and abs(B[2 * i + 1] - b[i + 3]) < 0.06 for i in range(3))


def touches(p, r):
    """The corner lies on the round or slanted face of this line, anywhere."""
    if r['k'] is None:
        E = [[float(v) for v in q] for q in re.findall(rf'\(({NUM}), ({NUM}), ({NUM})\)', r['what'])]
        if len(E) != 2 or 'leans' not in r['what']:
            return False
        a, b = E
        L = math.dist(a, b) or 1e-9
        t = sum((p[i] - a[i]) * (b[i] - a[i]) for i in range(3)) / L**2
        return abs(math.dist(p, [a[i] + t * (b[i] - a[i]) for i in range(3)]) - dia(r['what'])[0] / 2) < 0.05
    if r['what'].startswith('slanted'):
        i, j = [v for v in range(3) if v != r['k']]
        E = [(e['xyz'[i]], e['xyz'[j]]) for e in ends(r['what'])]
        return r['a'] - 0.03 <= p[r['k']] <= r['b'] + 0.03 and len(E) == 2 and _line((p[i], p[j]), *E) < 0.03
    return near(p, r, r['k'])


def near(p, r, k):
    """The corner p lies on the round or slanted face of this line."""
    i, j = [v for v in range(3) if v != k]
    c = (p[i], p[j])
    if not r['a'] - 0.03 <= p[k] <= r['b'] + 0.03:
        return False
    if r['what'].startswith(('slot', 'slanted')):
        E = [(e['xyz'[i]], e['xyz'[j]]) for e in ends(r['what'])]
        if r['what'].startswith('slanted'):
            return any(math.dist(c, e) < 0.03 for e in E)
        R = dia(r['what'])[0] / 2
        return len(E) == 2 and (min(abs(math.dist(c, e) - R) for e in E) < 0.05 or _line(c, *E) < R + 0.05)
    D = dia(r['what'])
    m = (r['at'][i], r['at'][j])
    if 'to Ø' in r['what']:
        return min(D) / 2 - 0.05 <= math.dist(c, m) <= max(D) / 2 + 0.05
    return any(abs(math.dist(c, m) - d / 2) < 0.05 for d in D)


def _line(c, p, q):
    L = math.dist(p, q) or 1e-9
    t = max(0.0, min(1.0, ((c[0] - p[0]) * (q[0] - p[0]) + (c[1] - p[1]) * (q[1] - p[1])) / L**2))
    return math.dist(c, (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))


PART = {q: no for no, L in bodies.blocks().items() for q in L}  # brackets that are one part share a sheet


def names(t):
    """The brackets in the name of one side of a joint, by the number of their part."""
    return list(dict.fromkeys(PART.get(q, q) for q in re.findall(r'\bJ\d+\b', t.split(' of ')[0])))


def wanted():
    """Every part that needs a sheet: name, solid, PDF, what the tables say. From the tables and not from the list of sheets."""
    W = []
    F = C.defaultdict(C.Counter)
    for r in rd('Stages/fixings.csv'):
        w = names(r['thread_part'])
        if ' with ' in r['thread_part']:
            continue  # a spacer plate: the screw passes it, the thread is in the part behind
        if len(w) == 1:  # with two names the thread is in one of the two: shared() looks at both sheets together
            F[w[0]][f"{float(r['M']):g}"] += 1
    for r in rd('Stages/adapters.csv'):
        if r['no'] and r['size']:
            for p in (H / 'Stages').glob(r['no'] + '_*.step'):
                W.append(
                    (p.stem, p, 'Stages/brackets.pdf', ', '.join(f'{n} x M{m} thread' for m, n in F[r['no']].items()))
                )
    W += [
        (r['name'], H / f"Stages/made/{r['name']}.step", 'Stages/drives.pdf', r['note'])
        for r in rd('Stages/stageparts.csv')
    ]
    W += [
        (p.stem, p, 'Holders/holders.pdf', r['material'] if 'printed' in r['material'] else '')
        for r in rd('Holders/holders.csv')
        for p in (H / 'Holders').glob(r['no'] + '_*.step')
    ]
    for f, d in (
        ('Units/units', 'Units/units'),
        ('Units/feeds', 'Units/feeds'),
        ('Slides/slides', 'Slides/drawings'),
        ('Slides/own', 'Slides/drawings'),
    ):
        W += [
            (r['name'], H / f"{f.split('/')[0]}/{r['name']}.step", d + '.pdf', r['material'] + '. ' + r['note'])
            for r in rd(f + '.csv')
        ]
    return W


def shared(A):
    """Threads that the screw table puts into one of two bracket pieces that lie on each other: both sheets together must show them."""
    B = {k.split(' ')[0]: s for k, s in A.get('Stages/brackets.pdf', {}).items()}
    want, own = C.defaultdict(C.Counter), C.defaultdict(C.Counter)
    for r in rd('Stages/fixings.csv'):
        w = names(r['thread_part'])
        if ' with ' in r['thread_part']:
            continue
        (want[tuple(w)] if len(w) > 1 else own[w[0]] if w else C.Counter())[float(r['M'])] += 1
    out = {}
    for L, c in want.items():
        for M, n in c.items():
            have = sum(
                sum(bool(re.match(rf'M{M:g}-6H', r['what'])) for r in B[w]['rows'].values()) for w in L if w in B
            )
            need = n + sum(own[w][M] for w in L)
            if have < need:
                out[L[0]] = f"{need} threads M{M:g} are planned in {' and '.join(L)}, {have} are on the two sheets"
    return out


def main():
    W = wanted()
    A = {f: read(H / f) if (H / f).exists() else {} for f in sorted({w[2] for w in W})}
    T = pathlib.Path(tempfile.mkdtemp())
    keep = (
        pathlib.Path(tempfile.gettempdir()) / 'a100_sheetcheck_cache'
    )  # by content, so only changed solids are measured again
    keep.mkdir(exist_ok=True)
    me = pathlib.Path(__file__).read_text(encoding='utf-8').split('# -----')[0].encode()
    name = {
        str(w[1]): keep
        / (
            hashlib.sha256(re.sub(rb"FILE_NAME\(.*?\);", b'', w[1].read_bytes(), flags=re.S) + me).hexdigest()[:32]
            + '.json'
        )
        for w in W
        if w[1].exists()
    }
    (T / 'list.json').write_text(json.dumps([p for p, f in name.items() if not f.exists()]), encoding='utf-8')
    n = int(os.environ.get('SHEET_WORKERS', '3'))
    Q = [
        subprocess.Popen(
            [
                FC,
                '-B',
                '-W',
                'ignore',
                __file__,
                '--solids',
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
    if any(q.wait() for q in Q):
        print(*[(T / f'{i}.err').read_text()[-400:] for i in range(n)])
        return 1
    for i in range(n):
        for k, v in json.loads((T / f'{i}.json').read_text()).items():
            name[k].write_text(json.dumps(v))
    S = {k: json.loads(f.read_text()) for k, f in name.items()}
    if '--test' in sys.argv:
        return test(W, A, S)
    rows, bad = [], 0
    seen = C.Counter()
    two = shared(A)
    for name, step, pdf, says in W:
        sh = A[pdf].get(name.replace('_', ' '))
        b = ['no sheet'] if not sh else ['no solid'] if str(step) not in S else compare(sh, S[str(step)], says)
        b += [two[name.split('_')[0]]] if name.split('_')[0] in two else []
        bad += bool(b)
        seen.update(re.sub(r"[\d.,()\[\]'+-]+", '#', q)[:60] for q in b)
        rows.append(
            dict(
                part=name,
                file=pdf,
                page=sh['page'] if sh else '',
                lines=len(sh['rows']) if sh else 0,
                result='; '.join(b) or 'agrees',
            )
        )
    if '--dry' not in sys.argv:
        with open(H / 'data/sheetcheck.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, rows[0], lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    for r in [r for r in rows if r['result'] != 'agrees'][:40]:
        print('  ', r['part'], '|', r['result'][:260])
    [print(f'  {v:5} {k}') for k, v in seen.most_common(20)]
    print(
        f"sheets read back: {len(rows)} parts, {sum(r['lines'] for r in rows)} lines compared with the solids | parts with differences {bad}"
    )
    return 1 if bad else 0


def test(W, A, S):
    """Faults like those that the review found by hand."""
    good = [(w, A[w[2]][w[0].replace('_', ' ')]) for w in W if w[0].replace('_', ' ') in A[w[2]] and str(w[1]) in S]
    good = [(w, s) for w, s in good if not compare(s, S[str(w[1])], w[3])]
    tried, missed = C.Counter(), []

    def plant(kind, change, most=25):
        n = 0
        for w, s in good:
            t = copy.deepcopy(s)
            if not change(t, w):
                continue
            tried[kind] += 1
            if not compare(t, S[str(w[1])], w[3]):
                missed.append((kind, w[0]))
            n += 1
            if n >= most:
                break

    def merged(t, w):
        for a in t['rows'].values():
            for b in t['rows'].values():
                if (
                    a is not b
                    and a['k'] is not None
                    and a['k'] == b['k']
                    and a['at'] == b['at']
                    and a['what'].split(',')[0] == b['what'].split(',')[0]
                    and 'Ø' in a['what']
                    and b['a'] > a['b'] + 1
                ):
                    a['b'] = b['b']
                    n = next(n for n, r in t['rows'].items() if r is b)
                    for m in sorted(t['rows']):
                        if m > n:
                            t['rows'][m - 1] = t['rows'][m]
                    t['rows'].pop(max(t['rows']))
                    return True

    def step(t, w):
        k = max(range(3), key=lambda i: len(t['faces'][i]))
        if len(t['faces'][k]) > 2:
            v = t['faces'][k].pop(1)
            if any(abs(v - q) < 0.05 for q in t['faces'][k]):
                return False  # no caliper sees this step
            return any(abs(p[k] - v) < 0.02 for p in S[str(w[1])]['corners']) and not any(
                r['k'] == k and v in (r['a'], r['b']) for r in t['rows'].values()
            )

    def swap(old, new):
        def go(t, w):
            for r in t['rows'].values():
                if re.search(old, r['what']):
                    r['what'] = re.sub(old, new, r['what'])
                    return True

        return go

    def moved(t, w):
        for r in t['rows'].values():
            if r['k'] is not None and not r['what'].startswith(('slot', 'slant')):
                i = next(i for i in range(3) if r['at'][i] is not None)
                r['at'][i] += 0.5
                return True

    def lost(t, w):
        if len(t['rows']) > 1:
            t['rows'].pop(max(t['rows']))
            return True

    def bench(t, w):
        if t['lathe']:
            t['lathe'] = []
            return True

    def bench2(t, w):
        if len(t['lathe']) > 4:
            t['lathe'] = [re.sub(r'line \d+', 'it', q) if i == 3 else q for i, q in enumerate(t['lathe'])]
            return t['lathe'] != next(s for v, s in good if v is w)['lathe'] and not re.search(
                r'finish', ' '.join(t['lathe'])
            )

    def wide(t, w):
        t['size'][0] += 1
        return True

    plant('two seats drawn as one bore', merged)
    plant('a step without a size', step)
    plant('a hole in the wrong place', moved)
    plant('a line missing', lost)
    plant('a fit missing', swap(r'(Ø[\d.]+) [Hhg]\d \(\S+\)', r'\1'))
    plant(
        'a wrong thread',
        lambda t, w: ' thread' in w[3]
        and swap(r'^M3-6H', 'M4-6H')(t, w)
        and not any(r['what'].startswith('M3') for r in t['rows'].values())
        and bool(re.search(r'M3 thread|x M3 thread|threads M3', w[3])),
    )
    plant('a wrong drill', swap(r'drill [\d.]+', 'drill 9.9'))
    plant('a wrong diameter', swap(r'Ø3\.4', 'Ø3.9'))
    plant('no lathe steps', bench)
    plant('a diameter in no lathe step', bench2)
    plant('a wrong outside size', wide)
    print(f"faults planted: {sum(tried.values())} of {len(tried)} kinds, {dict(tried)}")
    [print('   not noticed:', *m) for m in missed[:20]]
    print(f'not noticed {len(missed)}')
    return 1 if missed or len(tried) < 11 else 0


if __name__ == '__main__':
    if '--solids' in sys.argv:
        solids(*sys.argv[2:6])
        sys.exit()
    sys.exit(main())
