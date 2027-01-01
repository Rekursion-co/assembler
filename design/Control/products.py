"""Job lists for a real product, made from the good run of the study and the files in Product/. The study places one part and prints three sample layers. Here every part and every layer comes in.
build_plant.py calls main() at its end. The new lists stand in products.json, and join() puts them beside those of plant.json. "products" names them: the real machine may run them.
rule: a list is a chain of moves. Orders, pictures and heating stay with the move of the study that they belong to.
"""

import csv, json, math, pathlib, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
NAME = 'SB8'
P0, PULL = 150.75, 4.0  # mm: X of the pockets of tape 1 for the tip of N08, one pitch of the round holes
LANE, SIDE = (
    24.0,
    3.5,
)  # mm: from tape to tape (src/feeds.py, chip_feeder), from the pocket to the line of round holes (EIA-481)
PICK, HOLE = -98.0, -96.0  # mm: Y of the pocket after the pull, Y of the round hole before it
GAP = 0.5  # mm: one turn of M3, left for the person with the torque screwdriver
MID = 25.0  # mm: the tip stands over y 25 of the board when Y3 is at home
AISLE = NAME + ' aisle'  # the board on its carrier comes from the aisle and goes back there
DEEP = 4.3  # mm that the draw of N08 comes back to meet the carrier. Without it the carrier would have to be set down against the magnets
LINE_, LAYER, WALLS, SKIN, FILL, SPEED = 0.45, 0.2, 2, 3, 0.15, 60.0  # mm, mm, lines, layers, share, mm/s


def make(c, name, L):
    """Puts a new list into machine c. L: (move, number of the move of the study it stands for, or None)."""
    old = c['moves']['nominal']
    c['moves'][name] = [m for m, _ in L]
    c['moves'][name + ' (way back)'] = c['moves']['nominal (way back)']
    c['products'] = sorted({*c.get('products', []), name})
    src = [i for _, i in L] + [len(old)]
    for part, by in (
        ('acts', 0),
        ('recipe', 0),
        ('serve', 0),
        ('looks', 1),
    ):  # a picture belongs to the move before it, all else to the move after it
        T = c.get(part, {}).get('nominal')
        if not T:
            continue
        new = {}
        if by and '0' in T:
            new['0'] = T['0']
        for j, i in enumerate(src[: len(src) - by]):
            if i is not None and str(i + by) in T:
                new[str(j + by)] = T[str(i + by)]
        c[part][name] = new
    corrected(c, name, src)
    return len(L)


def corrected(c, name, src):
    """The camera corrects moves by their number. In the new list the same moves have other numbers, and there are more of them: every part has its own look and its own moves."""
    T = c.get('looks', {}).get(name, {})
    T.update({k: [dict(o) for o in v] for k, v in T.items()})
    for k, v in T.items():
        for o in v:
            if 'use' in o:
                later = [int(q) for q, w in T.items() if int(q) > int(k) and any(x['check'] == o['check'] for x in w)]
                end = len(src) - 1 if o['aim']['how'] in ('fit', 'both') else min([*later, len(src) - 1])
                o['use'] = [n for n in range(int(k), end) if src[n] in o['use']]


def strokes():
    """How far the lift of N08 goes down: through a round hole, onto a part in its tape and onto the board. Heights: inputs/tip_heights.csv."""
    h = {r['what']: float(r['mm']) for r in rd(B / 'inputs/tip_heights.csv')}
    to = lambda z: round(max(-36.0, z - h['tip']), 2)  # 36 mm is all the lift goes down in the study
    pull = to(h['ledge'] - h['yield'])
    return pull, {
        k: (to(h['ledge'] + h[f'{k} in tape'] - h['yield']), to(h['board'] + h[k] - h['yield'])) for k in 'DR'
    }


def place(c, aisle=False):
    """N08: every part of place.csv in the order of the file. The tip pulls the tape on, takes the part, shows it to the camera and puts it down."""
    M = c['moves']['nominal']
    y = 'N08/Y2'
    out = M[1]['to'][y]
    back = (dict(to={y: out - DEEP}, seconds=0.5), None)  # to the carrier, the magnets change there
    corner = (
        dict(to={'N08/X1': M[2]['to']['N08/X1'], 'N08/Y3': M[5]['to']['N08/Y3']}, seconds=M[2]['seconds'] + 0.2),
        None,
    )  # nothing hangs over the carrier while it is lifted, see src/handover.py
    z = 'N08/Z4'
    up = lambda i=None: (dict(to={z: 0.0}, seconds=M[11]['seconds']), i)
    down = lambda to, i=None: (dict(to={z: to}, seconds=M[10]['seconds']), i)
    pull, stroke = strokes()
    go = lambda x, y, i=None, r=0.0, s=1.3: (
        dict(to={'N08/X1': round(x, 3), 'N08/Y3': round(y, 3), 'N08/R5': r}, seconds=s),
        i,
    )
    L = [(M[1], 0), corner, back, (dict(to={y: out}, seconds=0.5), 1)] if aisle else [(M[i], i) for i in range(2)]
    L += [(M[i], i) for i in range(2, 5)]
    parts = rd(B / f'Product/{NAME}/place.csv')
    for p in parts:
        x = P0 + LANE * (int(p['feeder']) - 1)
        pick, put = stroke[p['part'][0]]
        L += [go(x + SIDE, HOLE), down(pull), (dict(to={'N08/Y3': HOLE - PULL}, seconds=0.8), None), up()]
        L += [go(x, PICK, 9, s=0.7), down(pick, 10), up(11), (M[12], 12)]
        L += [go(float(p['x_mm']), float(p['y_mm']) - MID, 13, float(p['turn_deg'])), down(put, 14), up(15)]
    if not aisle:
        L += [(M[i], i) for i in range(17, len(M))]
        return make(c, NAME, L), len(parts)
    L += [corner, back, (dict(to={y: out}, seconds=0.5), 19)]
    asks(c, {2: LAY['N08'], len(L): TAKE})
    L += [(M[17], None), (dict(to={y: 0.0}, seconds=M[1]['seconds']), None)]
    return make(c, AISLE, L), len(parts)


LAY = {
    'N16': 'Take the carrier with the bare board by its handle and set it from above onto the two arms of the fork. The handle points to the aisle',
    'N08': f'Set the carrier with the pasted board from above onto the draw, with a gap of about {DEEP:.0f} mm between its steel plate and the magnets: the draw closes it. The handle points to the aisle',
    'N09': 'Set the carrier with the placed parts from above onto the two arms of the fork. Keep it level. The handle points to the aisle',
}
TAKE = 'Lift the carrier straight up by its handle and take it out to the aisle'


def asks(c, texts):
    c['asks'] = {**c.get('asks', {}), AISLE: {str(k): v for k, v in texts.items()}}


def fork(c, m):
    """N16 and N09: the fork waits where it also takes boards from the board loader, stands still until the carrier lies on it, works as in the study, and waits again until the carrier is gone."""
    M = c['moves']['nominal']
    if m == 'N16':
        x, z = 'N16/X1', 'N16/Z6'
        L = [(dict(to={z: 17.0}, seconds=0.6), 0), (dict(to={x: 175.0}, seconds=M[5]['seconds']), None)]
        L += [(dict(M[5], seconds=2 * M[5]['seconds']), 5), *((M[i], i) for i in range(6, 16))]
        first, end = 2, [(M[16], 16), (dict(to={z: 0.0}, seconds=0.6), None)]
    else:
        z = 'N09/Z3'
        L = [(M[0], 0), (dict(to={z: 17.0}, seconds=0.6), None), *((M[i], i) for i in range(3, 8))]
        first, end = 2, [(dict(to={z: 0.0}, seconds=0.6), None), (M[10], 10)]
    asks(c, {first: LAY[m], len(L): TAKE})
    return make(c, AISLE, L + end)


def path(shapes):
    """Lines of one layer: walls round every edge, then parallel lines inside."""
    import shapely.geometry as G, shapely.affinity as A

    out = []
    for g, solid, turn in shapes:
        rings = lambda q: [r for p in getattr(q, 'geoms', [q]) if not p.is_empty for r in (p.exterior, *p.interiors)]
        for w in range(WALLS):
            out += [
                [(round(x, 3), round(y, 3)) for x, y in r.coords]
                for r in rings(g.buffer(-LINE_ * (w + 0.5), join_style=2))
            ]
        inner = g.buffer(-LINE_ * (WALLS + 0.4), join_style=2)
        q = A.rotate(inner, -turn, origin=(0, 0))
        x0, y0, x1, y1 = q.bounds
        step = LINE_ if solid else LINE_ / FILL
        n = int((y1 - y0) / step)
        for i in range(n + 1):
            y = y0 + (y1 - y0 - n * step) / 2 + i * step
            s = q.intersection(G.LineString([(x0 - 1, y), (x1 + 1, y)]))
            S = [k for k in getattr(s, 'geoms', [s]) if k.length > 0.5]
            for k in S[:: 1 if i % 2 else -1]:
                a = A.rotate(k, turn, origin=(0, 0)).coords
                out.append([(round(x, 3), round(y_, 3)) for x, y_ in (a if i % 2 else a[::-1])])
    return out


def foot():
    """The four feet of the board on one sheet: layer by layer, the lines to print."""
    import shapely.geometry as G

    T = rd(B / f'Product/{NAME}/foot.csv')
    size = [float(v) for v in T[0]['size_mm'].split(' x ')]
    top = float(T[0]['to_z_mm'])
    n = round(top / LAYER)
    for k in range(n):
        z = (k + 0.5) * LAYER
        S = []
        for cx, cy in ((-20.0, -14.0), (20.0, -14.0), (20.0, 14.0), (-20.0, 14.0)):
            g = G.box(cx - size[0] / 2, cy - size[1] / 2, cx + size[0] / 2, cy + size[1] / 2)
            for h in T[1:]:
                if float(h['from_z_mm']) < z < float(h['to_z_mm']):
                    g = g.difference(
                        G.Point(cx + float(h['x_mm']), cy + float(h['y_mm'])).buffer(
                            float(h['size_mm']) / 2 / math.cos(math.pi / 8), 2
                        )
                    )  # eight sides, the round part fits in
            S.append((g, k < SKIN or k >= n - SKIN, 45.0 if k % 2 else -45.0))
        yield k, path(S)


def polymer(c):
    """H-Polymer: the feet. Lowest layer at the height where the study prints its first one."""
    M = c['moves']['nominal']
    x, y, z, f = 'H-Polymer/X1', 'H-Polymer/Y3', 'H-Polymer/Z5', 'H-Polymer/F7'
    share = next(float(r['factor']) for r in rd(B / 'inputs/feeds.csv') if r['axis'] == f)
    bed = min(m['to'][z] for m in M if z in m['to'])
    L = [(M[i], i) for i in range(10)]
    first = True
    at = None
    way = 0.0
    for k, lines in foot():
        if k:
            L.append((dict(to={z: round(bed + k * LAYER, 3)}, seconds=0.3), None))
        for q in lines:
            go = math.dist(q[0], at) if at else 60.0
            if go > 0.01:
                L.append(
                    (
                        dict(to={x: q[0][0], y: q[0][1]}, seconds=round(max(0.12, 1.9 * go / 120), 3)),
                        10 if first else None,
                    )
                )
            if first:
                L.append((M[11], 11))
                first = False
            for a, b in zip(q, q[1:]):
                d = math.dist(a, b)
                if d < 0.02:
                    continue
                way += d
                L.append(
                    (
                        dict(
                            to={x: b[0], y: b[1], f: round(share * d, 4)}, seconds=round(max(0.1, 1.9 * d / SPEED), 3)
                        ),
                        None,
                    )
                )
            at = q[-1]
    L += [(M[i], i) for i in range(26, len(M))]
    return make(c, NAME, L), round(way * share / 1000, 2)


def check(c, name):
    """Every target inside the limits, all belts and reels forward only, and every look of a camera corrects moves that come after it. Where a part is put onto a board, the marks of the board count too."""
    bad = []
    T = [(int(k), o) for k, v in c.get('looks', {}).get(name, {}).items() for o in v if 'use' in o]
    parts = {n for _, o in T if o['aim']['how'] == 'part' for n in o['use']}
    for k, o in T:
        if not o['use'] or min(o['use']) < k or o['aim']['how'] == 'fit' and not parts <= set(o['use']):
            bad.append((name, k, o['check'], 'corrects the wrong moves'))
    for i, m in enumerate(c['moves'][name]):
        for a, v in m['to'].items():
            lo, hi = c['axes'][a]['limits']
            if not (lo - 0.01 <= v <= hi + 0.01) or c['axes'][a].get('feed') and v < 0:
                bad.append((name, i, a, v))
    return bad


def rail(c):
    """N13: a person carries two halves and the rail with the cups that hang on the frame. The machine switches the vacuum, proves it, moves its stop and asks for the clamps. "asks" stands on the page with a button."""
    x, y = 'N13/X1', 'N13/Y2'
    A = c['moves']['nominal']
    valve, pump = (
        next([t['slot'], int(t['channel'])] for t in c['outputs'] if t['use'] == u)
        for u in ('Vacuum valve', 'Vacuum pump')
    )
    level = next(
        [t['slot'], int(t['channel'])] for t in rd(B / 'Machines/N13/terminals.csv') if t['use'] == 'Vacuum level'
    )
    wait = lambda: (dict(to={x: 0.0}, seconds=0.2), None)  # the stop stays where it is
    L, acts, asks = [], {'0': [dict(out=pump, do='on')]}, {}
    on = lambda: acts.setdefault(str(len(L)), []).append(dict(out=valve, do='on', level=level))
    off = lambda: acts.setdefault(str(len(L)), []).append(dict(out=valve, do='off'))
    for what in ('left half', 'right half'):
        asks[str(len(L))] = f'Set both cups flat on the {what}'
        on()
        L.append(wait())
        asks[str(len(L))] = f'Vacuum holds. Lift the {what}, lay it on the master against both pins and lock it'
        off()
        L.append(wait())
    asks[str(len(L))] = 'Set both cups flat on the rail'
    on()
    L.append((A[0], None))
    asks[str(len(L))] = 'Vacuum holds. Lift the rail over and lay it on the two halves. Then turn both clamps'
    L.append((A[1], None))
    asks[str(len(L))] = 'Fasten both captive screws. The feeler gauge of 0.05 mm does not go in anywhere'
    off()
    acts[str(len(L))].append(dict(out=pump, do='off'))
    n = make(c, 'rail', L)
    c['acts']['rail'] = acts
    c['asks'] = {**c.get('asks', {}), 'rail': asks}
    return n


KEYS = ('moves', 'acts', 'recipe', 'serve', 'looks', 'asks')


def join(P):
    """Puts the lists of products.json beside those of plant.json."""
    f = H / 'products.json'
    for m, c in json.loads(f.read_text(encoding='utf-8')).items() if f.exists() else ():
        if m in P['machines']:
            q = P['machines'][m]
            q['products'], q['waits'] = c['products'], c['waits']
            for k in KEYS:
                if k in c:
                    q[k] = {**(q.get(k) or {}), **c[k]}
    return P


def screw(c):
    """N11: runs the screw down and stops one turn before its head touches. Its motor cannot feel 0.5 Nm: that is a tenth of what the gearhead can give, and by our estimate its cogging alone is half as much. A person tightens it with the torque screwdriver (work step TQ1)."""
    M = c['moves']['nominal']
    z, r = 'N11/Z3', 'N11/R4'
    low = min(m['to'].get(z, 0.0) for m in M)
    return make(
        c,
        NAME,
        [(m, i) for i, m in enumerate(M) if not (r in m['to'] and z in m['to'] and m['to'][z] < low + GAP - 0.001)],
    )


def main():
    import line

    C = json.loads((H / 'plant.json').read_text(encoding='utf-8'))['machines']
    n, parts = place(C['N08'])
    k, m = polymer(C['H-Polymer'])
    place(C['N08'], aisle=True)
    fork(C['N16'], 'N16')
    fork(C['N09'], 'N09')
    rail(C['N13'])
    screw(C['N11'])
    bad = [
        b
        for q, name in (
            ('N08', NAME),
            ('H-Polymer', NAME),
            ('N11', NAME),
            ('N13', 'rail'),
            ('N16', AISLE),
            ('N08', AISLE),
            ('N09', AISLE),
        )
        for b in check(C[q], name)
    ]
    waits, wrong = line.waits(C, line.table('line_loader'))
    wrong += line.waits(C)[1]
    out = {}
    for q, c in C.items():
        J = [j for j in c['moves'] if j.removesuffix(' (way back)') in c.get('products', ())]
        if J or q in waits:
            out[q] = dict(products=c.get('products', []), waits=waits.get(q, {}))
            out[q] |= {key: {j: c[key][j] for j in J if j in c[key]} for key in KEYS if c.get(key) and J}
    (H / 'products.json').write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    sec = lambda q: round(sum(v['seconds'] for v in C[q]['moves'][NAME]) / 60)
    print(
        f'product {NAME}: N08 {parts} parts in {n} moves, {sec("N08")} min; H-Polymer {k} moves, {m} m of filament, {sec("H-Polymer")} min; outside the limits {bad[:3]}; line {wrong or "complete"}'
    )
    return bad + wrong


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
