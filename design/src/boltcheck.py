"""Are bought guides, gearboxes and cups really held the way their maker says? Three looks at the finished lists:
1. no rail, carriage, roller table or linear unit sits in a printed or closed holder: it could not guide anything there;
2. no generic screw hole of the study goes into a bought part that is screwed on directly: its holes are where the maker put them (feeds.bolted, units) or are marked from the delivered part;
3. the holes of feeds.py and units.py keep a wall of 0.4 mm to every other hole of the same part (heads of screws: 0.1 mm).
Exit code 1 if anything is left. python boltcheck.py [-v]"""

import csv, itertools, json, math, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8'))) if (H / p).exists() else []
import bodies, slidein

GUIDE = re.compile(r'\b(MGN|HG[HRW]|VRU|SRFD|KK\d|SFU|SBR|LM\d)')
FINE = {
    r'N01-LA(40-A41|52-A53)': 'set screws in the hub of the pulley, the maker has the threads there'
}  # joints of bought parts looked at one by one: key pattern -> reason


def segs(h):
    """Axis and radius of a hole, head recess apart: [(point, point, radius)]."""
    k = 'xyz'.index(h['axis'])
    s = float(h['into'])
    p = [float(h[c]) for c in 'xyz']
    e = lambda d: [v + (s * d if i == k else 0) for i, v in enumerate(p)]
    o = [(p, e(float(h['depth'])), float(h['dia']) / 2)]
    if float(h.get('cbore') or 0) > float(h['dia']):
        o.append((p, e(max(0.1, float(h.get('cbore_depth') or 0))), float(h['cbore']) / 2))
    return o


def near(a, b):
    """Shortest distance between two segments that lie along the machine axes."""
    ka, kb = (next((i for i in range(3) if abs(s[0][i] - s[1][i]) > 1e-6), 0) for s in (a, b))
    d = 0.0
    for i in range(3):
        l1, h1 = sorted((a[0][i], a[1][i]))
        l2, h2 = sorted((b[0][i], b[1][i]))
        d += max(l1 - h2, l2 - h1, 0.0) ** 2
    return math.sqrt(d), ka == kb


def main(v=False):
    bad = []
    n = [0, 0, 0]
    CH = {(r['machine'], r['item']): r for r in rd('Parts/choice.csv')}
    S = json.loads((H / 'data/source.json').read_text())
    G = bodies.replaced()
    for r in rd('Holders/holders.csv'):
        n[0] += 1
        if GUIDE.search(r.get('part_number', '')):
            bad.append(('guide in a holder', r['machine'], r['item'], r['part_number'], r['holder'], ''))
    HO = {(r['machine'], r['item']) for r in rd('Holders/holders.csv')}
    PL = json.loads((H / 'Slides/plan.json').read_text())
    OW = json.loads((H / 'Slides/own.json').read_text())
    for m, q in S.items():
        P = {p['id']: p for p in q['parts']}
        away = {e['item'] for e in PL if e['machine'] == m} | {
            r for e in OW if e['machine'] == m for r in e['replaces']
        }
        gone = set(G.get(m, ())) | {p['id'] for p in q['parts'] if p['name'] in away or slidein.bare(p['name']) in away}
        for j in rd(f'Machines/{m}/joints.csv'):
            if j['type'] not in ('screw', 'threaded stud', 'threaded body') or j['n'] == '0':
                continue
            for a, b in ((j['part_a'], j['part_b']), (j['part_b'], j['part_a'])):
                p = P.get(a)
                if not p or p['material'] != 'bought' or a in gone or b in gone or (m, p['name']) in HO:
                    continue
                c = CH.get((m, p['name'])) or CH.get((m, slidein.bare(p['name'])), {})
                n[1] += 1
                if c.get('how') in (
                    'in',
                    'beside',
                    'made',
                    'none',
                    'stage',
                    'remote',
                    'board',
                    'custom',
                    'test',
                    'same',
                    'make',
                    'added',
                ):
                    continue  # in a holder, made here, ordered to our drawing, or the work piece: the holes are ours
                if not any(re.fullmatch(k, j['key']) for k in FINE):
                    bad.append(
                        (
                            'generic holes in a bought part',
                            m,
                            p['name'],
                            c.get('part_number', ''),
                            c.get('how', ''),
                            f"{j['key']} {j['screw']} x {j['n']} to {P[b]['name'] if b in P else b}",
                        )
                    )
        L = C.defaultdict(list)
        [L[h['part'] if 'part' in h else h['name']].append(h) for h in rd(f'Machines/{m}/holes.csv')]
        for part, hs in L.items():
            for a, b in itertools.combinations(hs, 2):
                if '-SL' not in a['joint'] + b['joint']:
                    continue
                n[2] += 1
                pa, pb = [float(a[c]) for c in 'xyz'], [float(b[c]) for c in 'xyz']
                k = 'xyz'.index(a['axis'])
                if (
                    a['axis'] == b['axis']
                    and math.dist([x for i, x in enumerate(pa) if i != k], [x for i, x in enumerate(pb) if i != k])
                    < 0.3
                ):
                    continue  # recess round the same hole
                w = min(near(x, y)[0] - x[2] - y[2] for x in segs(a) for y in segs(b))
                if w < (0.4 if 'counter' not in a['style'] + b['style'] else 0.1):
                    bad.append(
                        (
                            'two holes meet',
                            m,
                            a['name'],
                            f'{w:.2f} mm',
                            f"{a['joint']} {a['axis']} {pa}",
                            f"{b['joint']} {b['axis']} {pb}",
                        )
                    )
    print(
        f'{n[0]} holders, {n[1]} screw joints of bought parts and {n[2]} pairs of holes looked at | wrong {len(bad)}',
        dict(C.Counter(b[0] for b in bad)),
    )
    [print('  ', *b, sep=' | ') for b in (bad if v else bad[:40])]
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if main('-v' in sys.argv) else 0)
