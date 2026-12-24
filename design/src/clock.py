"""Turn the pinned serial R62 timeline into per-job station blocks (ops.csv). Nothing is shortened: every second of the
serial run is kept and given to a station, except the waste tickets, which are listed separately."""

import csv, gzip, json, re, sys, collections as C, pathlib

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
F = H / 'study'
rd = lambda p: csv.DictReader(
    (gzip.open if str(p).endswith('.gz') else open)(p, 'rt', encoding='utf-8-sig', newline='')
)
G = {
    'Feed shuttle': 'TRANSFER',
    'transfer': 'TRANSFER',
    'L-Lot-gate': 'GATE',
    'L-Dispatch-station': 'GATE',
    'H-Stock-saw': 'SAW',
    'H-Mill-drill': 'MILL',
    'H-Turning': 'TURN',
    'H-Finishing': 'FINISH',
    'H-Polymer': 'POLYMER',
    'A-Regrip-cradle': 'REGRIP',
    'End indexer': 'FINISH',
    'S-Reference-witness': 'INSPECT',
    'N13': 'BEAMFIT',
    'East': 'BEAMFIT',
}


def main():
    J = {x['i']: x for x in rd(F / 'R51/parts/jobs.csv')}
    R = [
        (x['display_job'], x['owner'], x['action'], float(x['start']), float(x['end']))
        for x in rd(F / 'R62/route/native.csv.gz')
    ]
    ticket = C.Counter()
    for x in rd(F / 'R80/duty.csv'):
        ticket[str(int(float(x['job'])))] += float(x['source_s'])
    left = dict(ticket)
    nxt = [None] * len(R)
    g = None
    for i in range(len(R) - 1, -1, -1):
        if R[i][1] != 'Bridge':
            g = (R[i][0], G.get(R[i][1], 'TRANSFER'))
        nxt[i] = g
    blocks = C.defaultdict(list)
    end = 0
    last = None
    waste = 0
    total = 0
    for i, (j, o, a, s, e) in enumerate(R):
        k = G.get(o)
        if o == 'Bridge':
            k = (
                nxt[i][1] if nxt[i] and nxt[i][0] == j else last or 'GATE'
            )  # the bridge holds the part for the station it feeds
        k = k or 'TRANSFER'
        gap = max(0, s - end)
        if gap and k == 'TRANSFER':
            for q in dict.fromkeys((j, R[i - 1][0] if i else j)):
                t = min(gap, left.get(q, 0))
                left[q] = left.get(q, 0) - t
                gap -= t
                waste += t
        d = gap + max(0, e - max(s, end))
        end = max(end, e)
        total += d
        b = blocks[j]
        if b and b[-1][0] == k:
            b[-1][1] += d
        else:
            b.append([k, d])
        last = k
    assert abs(total + waste - end) < 1, (total, waste, end)
    with open(H / 'data/ops.csv', 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('job module instance part route material kg seq station seconds'.split())
        for j, b in blocks.items():
            x = J.get(j)
            if not x:
                continue
            for n, (k, d) in enumerate(b):
                w.writerow(
                    [
                        j,
                        x['module'],
                        x['instance'],
                        x['part'],
                        x['route'],
                        x['material'],
                        round(float(x['piece_kg'] or 0), 4),
                        n,
                        k,
                        round(d, 2),
                    ]
                )
    print(
        'serial',
        round(end / 86400, 2),
        'd = station work',
        round(total / 86400, 2),
        '+ waste tickets',
        round(waste / 86400, 2),
        '| jobs',
        len(blocks),
    )


if __name__ == '__main__':
    main()
