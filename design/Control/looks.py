"""When every camera looks and every meter measures: after which move of which list the machine waits for a verdict before it goes on. Reads inputs/sights.csv, the same table with which src/sight.py proves
that the target is in the picture at that step, and the names of the study steps. Writes looks.csv and puts the orders into plant.json. An order with "at" sends the machine to that place for the look and back again.
Rows with nth = teach are looks of the teaching list only. Fails if a camera check or a measuring device is never asked.
"""

import csv, json, pathlib, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
sys.path.insert(0, str(B / 'src'))
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
# step of the study after which a meter is asked. * = at every such step, otherwise at the first one
METER = {
    'C-Passive-scanner|reference': '*Switch independent resistance',
    'C-Passive-scanner|contact map': '*Exercise',
    'E-Distribution|contact map': 'Scan 120 pairs',
    'E-Harness|loop': 'Optical slack',
}


def main():
    import sight, trace

    P = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    rows, asked, want = [], set(), {}
    for r in sight.table(True):
        want.setdefault(r['machine'], []).append(('camera', r['camera'], r['check'], r))
    for k, a in METER.items():
        m, c = k.split('|')
        want.setdefault(m, []).append(
            ('meter', '', c, dict(step=a.lstrip('*'), nth='*' if a[0] == '*' else '1', at=''))
        )
    for m, W in want.items():
        c = P['machines'][m]
        tr = trace.run(m)['traces']
        c['looks'], c['teach'] = {}, {}
        mv = rd(B / 'Machines' / m / 'moves.csv')
        for name in c['moves']:
            if '(way back)' in name:
                continue
            ev = [s.get('event', '') for s in tr[name] if 'move' in s]
            steps = sorted({int(r['step']) for r in mv if r['sequence'] == name})
            c.setdefault('names', {})[name] = [ev[n - 1] for n in steps]
            for t, put in ((False, c['looks']), (True, c['teach'])):
                A, count = C.defaultdict(list), C.Counter()
                hits = []
                for by, cam, chk, r in W:
                    if (r['nth'] == 'teach') == t:
                        ks = {sum(s <= i for s in steps): i for i in reversed(sight.when(ev, r))}
                        hits += [(k, by, cam, chk, i, at) for k, i in ks.items() for at in sight.places(r)]
                for k, by, cam, chk, i, at in sorted(hits, key=lambda v: v[0]):  # so many moves are done at this step
                    count[cam, chk] += 1
                    n = count[cam, chk]
                    A[k].append(
                        dict(by=by, camera=cam, check=chk, nr=n, **(dict(at=[list(p) for p in at]) if at else {}))
                    )
                    if not t:
                        asked.add((m, cam, chk))
                        rows.append(
                            dict(
                                machine=m,
                                sequence=name,
                                after_move=k,
                                study_step=ev[i - 1],
                                by=by,
                                camera=cam,
                                check=chk,
                                nr=n,
                                at=' '.join(f'{a}={z:g}' for a, z in at),
                            )
                        )
                if A or not t:
                    put[name] = {str(k): v for k, v in sorted(A.items())}
        if not c['teach']:
            del c['teach']
    (H / 'plant.json').write_text(json.dumps(P, indent=0), encoding='utf-8')
    with open(H / 'looks.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    every = {(m, cam, chk) for m, W in want.items() for _, cam, chk, _ in W} | set(sight.checks())
    never = sorted(every - asked)
    nom = [r for r in rows if r['sequence'] == 'nominal']
    print(
        f"verdicts asked in {len({r['machine'] for r in rows})} machines, {len(rows)} orders, {len(nom)} in the good runs, {sum(r['by'] == 'meter' for r in nom)} of them by meters, "
        f"{sum(bool(r['at']) for r in nom)} at a place of their own | never asked: {never}"
    )
    return never


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
