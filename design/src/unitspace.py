"""What stands and passes round a rotary or feed unit, seen from the group the unit rides on. Used by units.py."""

import csv, json, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np
from brackets import swept, box

H = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((H / 'data/source.json').read_text())
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
base = lambda s: re.sub(r' (wall|body|web) ?\d+.*', '', s)
_C = {}


def common():
    if not _C:
        import bodies, rails, slidein

        B = {m: list(v) for m, v in bodies.load().items()}
        W = rails.world()
        for e in slidein.mechanisms():
            B.setdefault(e['machine'], []).extend(
                dict(
                    centre=[(p + q) / 2 for p, q in zip(*b)],
                    size=[q - p for p, q in zip(*b)],
                    id='',
                    group=e['group'],
                    name='mechanism ' + e['item'],
                    of=(e['axis'], e['item']),
                    role='mechanism',
                )
                for b in [*([e['box']] if e.get('box') else []), *e['act'], *(e.get('saddle') or [])]
            )
        import slides

        slides.load_holders()
        _C.update(B=B, W=W, fr=rails.frame(), hold=slides.HOLD, gone=bodies.replaced(), rails=rails)
    return _C


def space(m, g, skip=(), extra=()):
    """[(lo, hi, name, group)] of everything in machine m as seen from group g, over all recorded poses; skip: part names that belong to the unit or that it replaces."""
    c = common()
    q = S[m]
    out = []
    gone = c['gone'].get(m, set())
    for p in q['parts']:
        if base(p['name']) in skip or p['name'] in skip or p['id'] in gone:
            continue
        out += [(np.array(a), np.array(b), p['name'], p['group']) for a, b in swept(q, p, g)]
    for t in [*c['B'].get(m, []), *extra]:
        if t.get('of', ('', ''))[1] in skip:
            continue
        out += [(np.array(a), np.array(b), t['name'], t['group']) for a, b in swept(q, t, g)]
    for b, h, n in c['hold'].get(m, []):
        if any(k in n for k in skip):
            continue
        out += [
            (np.array(a), np.array(e), n, h)
            for a, e in swept(
                q,
                dict(
                    centre=[(u + v) / 2 for u, v in zip(*b)], size=[v - u for u, v in zip(*b)], id='', group=h, name=n
                ),
                g,
            )
        ]
    tv = np.array([(P.get(g) or [0, 0, 0])[:3] for P in (q['poses'] or [{}])], float)
    es = c['rails'].outside(c['W'], c['fr'], m)
    own = np.array([v for p in q['parts'] for v in swept(q, p, None)], float)
    LO, HI = own[:, 0].min(0) - 300, own[:, 1].max(0) + 300
    for a, b in es:
        a, b = a - tv.max(0), b - tv.min(0)
        if np.all(a < HI) and np.all(b > LO):
            out.append((a, b, 'neighbour', 'outside'))
    return out


def item(m, n):
    P = [p for p in S[m]['parts'] if base(p['name']) == n or p['name'] == n]
    return np.min([box(p)[0] for p in P], 0), np.max([box(p)[1] for p in P], 0), P[0]['group']


if __name__ == '__main__':
    X = [x for x in rd('data/axes.csv') if x['motor'] and x['dir'] == sys.argv[1] and 'Actuonix' not in x['motor']]
    for x in X:
        m = x['machine']
        q = S[m]
        for it in x['items'].split(', '):
            it = it.split(' + ')[0]
            lo, hi, g = item(m, it)
            O = space(m, g, {it})
            sp = (q['spin'] or {}).get(x['group'])
            print(
                f"## {x['axis']} {it} [{g}] {x['motor']} {x['gearing']} {x['torque_Nm']}Nm {x['note'][:40]} | box {lo.round(1)} {hi.round(1)} | turns {x['group']} about {sp}"
            )
            for k in range(3):
                for s in (-1, 1):
                    o = [i for i in range(3) if i != k]
                    F = [
                        (((a[k] - hi[k]) if s > 0 else (lo[k] - b[k])), n, h)
                        for a, b, n, h in O
                        if all(a[i] < hi[i] - 0.5 and b[i] > lo[i] + 0.5 for i in o)
                        and ((a[k] > lo[k] - 0.5) if s > 0 else (b[k] < hi[k] + 0.5))
                        and ((b[k] > hi[k]) if s > 0 else (a[k] < lo[k]))
                    ]
                    F.sort(key=lambda v: v[0])
                    print('   ', '-+'[s > 0] + 'xyz'[k], '; '.join(f'{d:.1f} {n}[{h}]' for d, n, h in F[:3]))
            for r in rd(f'Machines/{m}/joints.csv'):
                if (
                    it in (base(r['name_a']), base(r['name_b']))
                    or r['name_a'].startswith(it)
                    or r['name_b'].startswith(it)
                ):
                    print('    JOINT', r['name_a'], '|', r['name_b'], r['type'], r['screw'], r['n'])
