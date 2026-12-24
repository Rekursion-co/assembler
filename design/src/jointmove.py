"""Is anything screwed, glued or made in one piece although its two sides move against each other in the recorded motion? Lists every such joint. Exit code 1 if one is left that nobody has explained."""

import csv, json, math, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
MOVES = {
    'plain slide',
    'rests',
    'contact land',
    'workpiece',
    'probe seat',
    'ball bearing',
    'moving contact',
    'threaded stud',
    'actuator rod',
    'keyed shaft end',
    'work rests here',
    'shaft fit',
}  # these may move or turn


def main():
    S = json.loads((H / 'data/source.json').read_text())
    bad = []
    n = 0
    D = C.defaultdict(set)
    for x in rd('data/axes.csv'):
        if x['motor']:
            D[x['machine']] |= {re.sub(' (wall|body|web) ?\\d+', '', i) for i in x['items'].split(', ')}
    for m in sorted(S):
        q = S[m]
        G = {str(p['id']): p for p in q['parts']}
        P = q['poses'] or [{}]

        def rel(a, b):
            far = 0.0
            for p in P:
                A, B = p.get(a) or [0, 0, 0], p.get(b) or [0, 0, 0]
                A, B = [*A, *[0] * (3 - len(A))], [*B, *[0] * (3 - len(B))]
                far = max(far, max(abs(x - y) for x, y in zip(A, B)))
            return far

        for j in rd(f'Machines/{m}/joints.csv'):
            if j['type'] in MOVES or not j['part_a'] in G or not j['part_b'] in G:
                continue
            a, b = G[j['part_a']], G[j['part_b']]
            if a['group'] == b['group'] or a['payload'] or b['payload']:
                continue
            n += 1
            d = rel(a['group'], b['group'])
            t = (q['spin'] or {}).get(a['group']) != (q['spin'] or {}).get(b['group'])
            drv = [
                re.sub(' (wall|body|web) ?\\d+', '', p['name']) in D[m] for p in (a, b)
            ]  # a drive holds its load on the carriage, that is meant to move
            if (d > 0.3 or t) and not any(drv):
                bad.append(
                    dict(
                        machine=m,
                        joint=j['key'],
                        a=j['name_a'],
                        b=j['name_b'],
                        type=j['type'],
                        screw=j['screw'],
                        n=j['n'],
                        moves_mm=round(d, 1),
                        turns='yes' if t else '',
                        group_a=a['group'],
                        group_b=b['group'],
                        bought=(a['material'] == 'bought') + (b['material'] == 'bought'),
                    )
                )
    return n, bad


if __name__ == '__main__':
    n, bad = main()
    print('joints between groups', n, '| fixed but moving', len(bad))
    [print('  ', *(f'{v}' for v in b.values()), sep=' | ') for b in bad]
    sys.exit(bool(bad))
