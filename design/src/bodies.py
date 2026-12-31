"""The real bodies of all driven stages and the made pieces that hold them, for every script that needs to keep clear of them."""

import csv, json, pathlib, re, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
_U = {}


def own():
    """Rotary drives, presses, feeders and conveyors with their own drawings: Units/units.json and Units/feeds.json."""
    if not _U:
        _U['L'] = [
            e
            for f in ('units', 'feeds')
            if (H / f'Units/{f}.json').exists()
            for e in json.loads((H / f'Units/{f}.json').read_text())
        ]
    for e in _U['L']:
        [b.setdefault('cells', [b['box']]) for b in e['boxes']]
    return [e for e in _U['L'] if not e.get('free')]


def is_motor(n):
    return n.startswith(('motor', 'worm_motor', 'small_motor', 'fan_motor')) and not any(
        w in n for w in ('shaft', 'pilot', 'plate', 'bracket')
    )


def _pin(b):
    """A round part of less than 20 mm across."""
    k = 'xyz'.find(b.get('round') or '-')
    return k >= 0 and min(v - u for i, (u, v) in enumerate(zip(*b['box'])) if i != k) < 20


WEAK = {'bought', 'pcb', 'wire', 'rubber', 'pc', 'glass', 'acetal', 'g10', 'copper'}
bare = lambda s: re.sub(r' (wall|body|web) ?\d+.*', '', s)


def real(src):
    """The machines with the real housings of those drives in the place of the drawn boxes. Links that ended at a drawn box end at a made piece of the unit."""
    import copy

    out = dict(src)
    for e in own():
        m = e['machine']
        if m not in out:
            continue
        if out[m] is src[m]:
            out[m] = copy.deepcopy(src[m])
        q = out[m]
        gone = {
            p['id']: p['group'] for p in q['parts'] if p['name'] in e['replaces'] or bare(p['name']) in e['replaces']
        }
        q['parts'] = [p for p in q['parts'] if p['id'] not in gone]
        new = []
        ln = []
        for b in e['boxes']:
            L = []
            for lo, hi in b['cells']:
                i = f"U{sum(p['id'].startswith('U') for p in q['parts'])}"
                mt = (
                    'bought'
                    if b['buy'] or b.get('turns') or _pin(b)  # nothing is screwed to a part that turns, or to a pin
                    else (
                        'steel'
                        if b['mat'].startswith(('steel', 'tool', 'stainless', 'spring'))
                        else 'aluminium' if b['mat'].startswith('EN AW') else 'acetal'
                    )
                )
                q['parts'].append(
                    dict(
                        id=i,
                        name=f"{e['name']} {b['name']}",
                        shape=b.get('round') or 'box',
                        size=[round(v - u, 3) for u, v in zip(lo, hi)],
                        centre=[(u + v) / 2 for u, v in zip(lo, hi)],
                        material=mt,
                        group=b['group'],
                        payload=False,
                        product_g=0.0,
                        family='',
                    )
                )
                L.append(i)
            ln += [dict(parts=[u, v], kind='same unit', key=f'{u}-{v}', axis=None) for u, v in zip(L, L[1:])]
            new += [(L[0], b['group'], mt, b['name'])] if L else []
        by = {}
        [by.setdefault(g, []).append((mt == 'bought', i)) for i, g, mt, n in new]
        [v.sort() for v in by.values()]
        for v in by.values():
            ln += [dict(parts=[v[0][1], i], kind='rebated flange', key=f'{v[0][1]}-{i}', axis=None) for _, i in v[1:]]
        for l in q['links']:
            if not set(l['parts']) & set(gone):
                ln.append(l)
                continue
            pr = [by.get(gone[i], [(0, None)])[0][1] if i in gone else i for i in l['parts']]
            if None not in pr and len(set(pr)) > 1:
                ln.append(dict(l, parts=pr))
        q['links'] = ln
    return out


def load(motors=True, pieces=True, units=True):
    """{machine: [dict(centre, size, group, id, name, role, of)]} from stages.json and Stages/shapes.json. Empty before stages.py has run."""
    out = {}
    if not (H / 'data/stages.json').exists():
        return out
    box = lambda lo, hi, **k: dict(
        centre=[(a + b) / 2 for a, b in zip(lo, hi)], size=[b - a for a, b in zip(lo, hi)], id='', **k
    )
    for r in json.loads((H / 'data/stages.json').read_text()):
        for s in r['_solids']:
            if s['role'] == 'motor' and not motors:
                continue
            out.setdefault(r['machine'], []).append(
                box(
                    s['lo'],
                    s['hi'],
                    group=s['group'],
                    name=f"{r['item']} {s['role']}",
                    role=s['role'],
                    of=(r['axis'], r['item']),
                )
            )
    for e in own() if units else []:
        for b in e['boxes']:
            if is_motor(b['name']) and not motors:
                continue
            for lo, hi in b['cells']:
                out.setdefault(e['machine'], []).append(
                    box(
                        lo,
                        hi,
                        shape=b.get('round') or 'box',
                        group=b['group'],
                        name=f"{e['name']} {b['name']}",
                        role='unit piece',
                        of=(e['axis'] or e['name'], e['item']),
                    )
                )
    if pieces and (H / 'Stages/bands.json').exists():
        for d in json.loads((H / 'Stages/bands.json').read_text()):
            for b in d['boxes']:
                out.setdefault(d['machine'], []).append(
                    box(
                        b[:3],
                        b[3:],
                        group=d['group'],
                        name=f"band of {d['item']}",
                        role='band',
                        of=(d['axis'], d['item']),
                    )
                )
    p = H / 'Stages/shapes.json'
    if pieces and p.exists():
        import csv

        R = {r['no']: r for r in csv.DictReader(open(H / 'Stages/adapters.csv', encoding='utf-8'))}
        for n, s in json.loads(p.read_text()).items():
            r = R[n]
            for b in s['add']:
                out.setdefault(r['machine'], []).append(
                    box(
                        b[:3],
                        b[3:],
                        group=r['group'],
                        name=f"{n} {r['item']} {r['role']}",
                        role='piece',
                        of=(r['axis'], r['item']),
                    )
                )
    return out


def reserved(m):
    """Places of reserve.txt in this machine, in the form of a body."""
    L = [
        [v.strip() for v in l.split('|')]
        for l in (H / 'inputs/reserve.txt').read_text(encoding='utf-8').splitlines()
        if l.strip() and l[0] != '#'
    ]
    num = lambda t: [float(v) for v in t.split()]
    return [
        dict(
            centre=num(v[2]),
            size=num(v[3]),
            group=v[1],
            id='',
            name=v[4],
            role='reserved',
            of=('reserved', v[4], 'reserved'),
            drive=v[5] if len(v) > 5 else '',
            skip=v[6].split(';') if len(v) > 6 else [],
        )
        for v in L
        if v[0] == m
    ]


# Planned screws that nobody can reach once the bracket is there: another block of the same bracket, or the carriage it holds, stands before the head. The others of the joint
# hold more than enough, so these are left out (None). Where only two hold, the screw goes to a free place on the same two plates.
HIDDEN = {
    ('C-Board-production', 879.75, 2620.0, 470.0): None,
    ('C-Receiver-adapter', 921.0, 2263.33, 470.0): None,
    ('C-Receiver-adapter', 933.0, 2263.33, 470.0): None,
    ('C-Receiver-adapter', 1067.0, 2263.33, 470.0): None,
    ('C-Receiver-adapter', 1079.0, 2263.33, 470.0): None,
    ('E-Metrology', 933.0, 2374.0, 774.0): None,
    ('E-Metrology', 933.0, 2425.0, 774.0): None,
    ('H-Stock-saw', 1035.25, 2342.5, 470.0): None,
    ('N14', 1390.0, 2575.0, 796.0): (1400.0, 2575.0, 796.0),
}


def reachable(m, holes):
    """The planned holes of a bracket, without those that HIDDEN leaves out, and with the moved ones in their new place."""
    out = []
    for h in holes:
        p = HIDDEN.get((m, *(round(float(v), 2) for v in h[1:4])), h[1:4])
        if p:
            out.append([h[0], *p, *h[4:]])
    return out


def blocks():
    """Brackets that fixings.py joins to one part, because their shared face is too small for screws: {number of the part: all numbers in it}. The part has the number of the
    bracket that holds on to the machine. The others keep their row in adapters.csv, without a size: they have no sheet, no solid and no blank of their own.
    """
    f = H / 'Stages/one_piece.json'
    to = {a: b for a, b, *_ in json.loads(f.read_text())} if f.exists() else {}
    out = {}
    for a in to:
        b = a
        while b in to:
            b = to[b]
        out.setdefault(b, [b]).append(a)
    return out


def planned():
    """{machine: holes of the brackets that take the screws of the drawn part in whose place they stand}. Each: bracket, 'head' or 'thread', the point on the face
    where the two parts meet, axis, direction into the bracket, M, length of thread in the bracket, metal under the head in the bracket.
    """
    if not (H / 'Stages/adapters.csv').exists():
        return {}
    out = {}
    S = json.loads((H / 'Stages/shapes.json').read_text())
    for r in csv.DictReader(open(H / 'Stages/adapters.csv', encoding='utf-8')):
        if r['joint'] == 'planned holes' and r['no'] in S:
            for kind, x, y, z, k, into, M, deep, _, under in S[r['no']]['holes']:
                if kind in ('head', 'thread'):
                    out.setdefault(r['machine'], []).append((r['no'], kind, (x, y, z), k, into, M, deep, under))
    return out


def replaced():
    """{machine: ids of the drawn parts whose place the real bodies take}."""
    out = {}
    if (H / 'data/stages.json').exists():
        for r in json.loads((H / 'data/stages.json').read_text()):
            out.setdefault(r['machine'], set()).update(r['_mem'] if r['_solids'] else [])
    src = json.loads((H / 'data/source.json').read_text()) if own() else {}
    for e in own():
        out.setdefault(e['machine'], set()).update(
            p['id']
            for p in src[e['machine']]['parts']
            if p['name'] in e['replaces'] or bare(p['name']) in e['replaces']
        )
    return out
