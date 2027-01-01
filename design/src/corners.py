"""Which inside corners have to stay sharp. All others may keep a radius of 3 mm from the mill, as the general notes say.

    python corners.py            writes data/corners.csv
    python corners.py --check    is the saved list still the one that comes out?
    python corners.py --test     plants faults, each must be noticed

A corner has to stay sharp where a neighbour sits so far in it that a radius of 3 mm would push it out. Looked at: the machined parts of the machines, the brackets and the milled
holders, each as the boxes that it is drawn from, against every real body beside it in the start position. Not looked at: small actuators, units and feeds, whose solids have no
boxes, parts that only come near while the machine moves, and round neighbours."""

import collections as C, csv, io, json, math, pathlib, sys

sys.dont_write_bytecode = True
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
FREE = 3.0  # mm, the radius that every inside corner may have
SHARP = 0.5  # mm, what "keep sharp" allows
OTHER = [(1, 2), (0, 2), (0, 1)]
FIELDS = ['part', 'along', 'x', 'y', 'z', 'from', 'to', 'radius', 'beside']


def concave(add, cut):
    """Inside edges of a solid of boxes: (axis, place in the plane, from, to, signs towards the air)."""
    import cellfold

    X, full = cellfold.cubes(add, cut)
    out = []
    for k in range(3):
        i, j = OTHER[k]
        F = np.pad(np.moveaxis(full, k, 2), ((0, 0), (0, 0), (0, 1)))  # one empty layer ends every edge
        for a in range(1, F.shape[0]):
            for b in range(1, F.shape[1]):
                q = {(s, t): F[a - (s < 0), b - (t < 0)] for s in (-1, 1) for t in (-1, 1)}
                three = sum(v.astype(int) for v in q.values()) == 3
                for (s, t), v in q.items():
                    start = None
                    for n, on in enumerate(three & ~v):
                        if on and start is None:
                            start = n
                        if not on and start is not None:
                            out.append((k, (X[i][a], X[j][b]), X[k][start], X[k][n], (s, t)))
                            start = None
    return out


def room(at, way, lo, hi):
    """Largest radius in this corner that does not touch a box."""
    d = [(l - p) if s > 0 else (p - h) for p, s, l, h in zip(at, way, lo, hi)]
    far = [(h - p) if s > 0 else (p - l) for p, s, l, h in zip(at, way, lo, hi)]
    if min(d) < -0.3 or max(d) > FREE or min(far) < 0.3:
        return None  # it does not sit in this corner
    d = [max(v, 0.0) for v in d]
    return d[0] + d[1] + math.sqrt(2 * d[0] * d[1])


def look(add, cut, others, org=None):
    """Corners of one part that must be smaller than FREE. others: [(name, lo, hi, axis of a round body or None)]. org: its lowest corner, if it has more than these boxes."""
    if not add:
        return []
    org = np.min([a[0] for a in add], axis=0) if org is None else org
    out = {}
    for k, at, a, b, way in concave(add, cut):
        i, j = OTHER[k]
        for name, lo, hi, round_ in others:
            if round_ == k or min(hi[k], b) - max(lo[k], a) < 0.5:
                continue
            r = room(at, way, (lo[i], lo[j]), (hi[i], hi[j]))
            if r is None or r >= FREE - 0.01:
                continue
            key = k, at, a, b
            if key not in out or r < out[key][0]:
                out[key] = r, name
    rows = []
    for (k, at, a, b), (r, name) in sorted(out.items(), key=lambda q: str(q[0])):
        i, j = OTHER[k]
        p = {'xyz'[i]: at[0] - org[i], 'xyz'[j]: at[1] - org[j]}
        rows.append(
            {'along': 'xyz'[k]}
            | {c: f'{p[c]:.2f}'.rstrip('0').rstrip('.') if c in p else '' for c in 'xyz'}
            | {'from': f'{a - org[k]:.4g}', 'to': f'{b - org[k]:.4g}'}
            | {'radius': f'{max(SHARP, math.floor(2 * r) / 2):g}', 'beside': name}
        )
    return rows


def boxes(L):
    return [(np.array(v[:3], float), np.array(v[3:6], float)) for v in L]


def table(G=None):
    if G is None:
        import stagecheck

        G = stagecheck.build(units=True)[0]
    S = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))
    body = {}
    for m, q in {**S, **G}.items():
        L = body[m] = []
        for p in q['parts']:
            c, s = np.array(p['centre'], float), np.array(p['size'], float) / 2
            L.append((p['id'], p['name'], c - s, c + s, 'xyz'.find(p.get('shape') or '?') if (p.get('shape') or '?') in 'xyz' else None))  # fmt: skip
    rows = []

    def one(name, m, add, cut, own=(), more=(), org=None):
        others = [(n, lo, hi, r) for i, n, lo, hi, r in body[m] if i not in own] + list(more)
        rows.extend({'part': name} | r for r in look(add, cut, others, org))

    for m in sorted(S):
        whole = {i: (lo, hi, r) for i, _, lo, hi, r in body[m]}
        for r in rd(f'Machines/{m}/parts.csv'):
            ids = r['ids'].split()
            mine = [whole[i] for i in ids if i in whole]
            add = [q[:2] for q in mine if q[2] is None]
            if r['make'] == 'MAKE' and len(add) > 1:
                one(f"{m}_{r['no']}", m, add, [], ids, org=np.min([q[0] for q in mine], axis=0))
    for folder, tab in (('Stages', 'adapters'), ('Holders', 'holders')):
        shape = json.loads((H / folder / 'shapes.json').read_text(encoding='utf-8'))
        for r in rd(f'{folder}/{tab}.csv'):
            s = shape.get(r['no'])
            if not s or r['machine'] not in body or 'printed' in r['material']:
                continue
            add, cut = boxes(s['add']), boxes(s.get('cut', []))
            mine = {i for i, n, lo, hi, _ in body[r['machine']] if any(np.all(lo > a[0] - 0.02) and np.all(hi < a[1] + 0.02) for a in add)}  # the bracket itself stands in the list as boxes  # fmt: skip
            hand = [('the bought part', *boxes([s['body']])[0], None)] if s.get('body') else []
            one(r['no'], r['machine'], add, cut, mine, hand)
    return rows


def text(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, FIELDS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def marks(part=None):
    """What the sheet of a part says about its corners: {part: sentences}."""
    out = C.defaultdict(list)
    for r in rd('data/corners.csv') if (H / 'data/corners.csv').exists() else []:
        at = ', '.join(f'{c} {r[c]}' for c in 'xyz' if r[c])
        out[r['part']].append((r['radius'], f"along {r['along']} at {at}"))
    said = {}
    for k, L in out.items():
        by = C.defaultdict(list)
        [by[r].append(t) for r, t in L]
        said[k] = ' '.join(
            f"{'Keep sharp' if float(r) <= SHARP else f'Radius up to {r}'}: inside corner{'s' if len(v) > 1 else ''} {'; '.join(dict.fromkeys(v))}."
            for r, v in sorted(by.items(), key=lambda q: float(q[0]))
        )
    return said if part is None else said.get(part, '')


def test():
    """Shapes with a known answer, then the same with a fault."""
    import stagecheck

    L = boxes([(0, 0, 0, 40, 30, 10), (0, 0, 0, 10, 30, 40)])  # an angle: one inside edge along y at x 10, z 10
    box = lambda *v: ('box', np.array(v[:3], float), np.array(v[3:], float), None)
    faults = []
    want = lambda what, ok: faults.append(what) if not ok else None
    want('the angle has one inside edge', [(k, at) for k, at, *_ in concave(L, [])] == [(1, (10.0, 10.0))])
    want('a box in the corner', [r['radius'] for r in look(L, [], [box(10, 0, 10, 20, 30, 20)])] == ['0.5'])
    want('a box 1 mm away from both walls', [r['radius'] for r in look(L, [], [box(11, 0, 11, 20, 30, 20)])] == [])
    want('a box 0.5 mm away', [r['radius'] for r in look(L, [], [box(10.5, 0, 10.5, 20, 30, 20)])] == ['1.5'])
    want('a box beside the edge', look(L, [], [box(10, 31, 10, 20, 40, 20)]) == [])
    want('a round bar in the corner', look(L, [], [('bar', *box(10, 0, 10, 20, 30, 20)[1:3], 1)]) == [])
    P = boxes([(0, 0, 0, 40, 40, 20)]), boxes(
        [(5, 5, 5, 35, 35, 30)]
    )  # a pocket: four corners and four edges at its floor
    want('a pocket has eight inside edges', len(concave(*P)) == 8)
    want('a body in the pocket', len(look(*P, [box(5.2, 5.2, 5, 34.8, 34.8, 25)])) == 8)
    old = table()
    want('the list of the design is not empty', len(old) > 0)
    want('the saved list', text(old) == (H / 'data/corners.csv').read_text(encoding='utf-8'))
    G = stagecheck.build(units=True)[0]
    r = next(r for r in old if r['part'].startswith('N') and '_' in r['part'])
    m = r['part'].split('_')[0]
    [p.update(centre=[v + 40 for v in p['centre']]) for p in G[m]['parts'] if p['name'] == r['beside']]
    want('a neighbour that has moved away', r not in table(G))
    print(f'corners: {len(faults)} of 11 tests went wrong', faults or '')
    return bool(faults)


def main():
    if '--test' in sys.argv:
        return test()
    t = text(rows := table())
    f = H / 'data/corners.csv'
    old = f.read_text(encoding='utf-8') if f.exists() else ''
    if '--check' not in sys.argv:
        f.write_text(t, encoding='utf-8', newline='\n')
    n = C.Counter(r['part'] for r in rows)
    print(f"corners: {len(rows)} inside corners of {len(n)} parts must be smaller than R{FREE:g}, {sum(float(r['radius']) <= SHARP for r in rows)} of them sharp" + (', the saved list is old' if '--check' in sys.argv and t != old else ''))  # fmt: skip
    return '--check' in sys.argv and t != old


if __name__ == '__main__':
    sys.exit(main())
