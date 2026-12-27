"""Hours of welding for the machine parts, the light frame and the guard. Writes weld_time.csv, which schedule.py and cost.py read.
Machine parts are milled after the welding: rough, a night of rest, then to size. Those minutes come from Parts/weld_route.csv, made by weldments.py.
Assumed: 12 minutes for a metre of seam by hand, 3 minutes to fit and tack a piece, 6 minutes for a part to clamp, straighten and clean it. Not measured.
"""

import csv, math, re, collections as C, pathlib

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
METRE, PIECE, PART = 12.0, 3.0, 6.0


def main():
    out = []
    after = C.defaultdict(lambda: [0.0, 0.0, 0.0])  # minutes at the mill before and after the rest, minutes by hand
    rested = set()
    for r in rd('Parts/weld_route.csv'):
        k = r['machine'], r['part']
        rested |= {k} if r['station'] == 'REST' else set()
        if r['station'] in ('MILL', 'BENCH'):
            after[k][2 if r['station'] == 'BENCH' else k in rested] += float(r['minutes'])
    G = C.defaultdict(list)
    [G[r['machine'], r['part'], r['name']].append(r) for r in rd('data/welds.csv')]

    def add(w, part, name, seam, pieces):
        a = after.get((w, part), (0, 0, 0))
        out.append(
            dict(
                where=w,
                part=part,
                name=name,
                seam_m=round(seam, 2),
                pieces=pieces,
                minutes=round(seam * METRE + pieces * PIECE + PART, 1),
                rough_mill_min=round(a[0], 1),
                mill_min=round(a[1], 1),
                bench_min=round(a[2], 1),
            )
        )

    for (m, no, n), L in G.items():
        add(
            m,
            no,
            n,
            sum(float(r['seam_mm']) for r in L) / 1000,
            len({p for r in L for p in (r['piece_a'], r['piece_b'])}),
        )
    for r in rd('Frame/light.csv'):
        t = r['now']
        v = [float(x) for x in re.findall(r'[\d.]+', t)]
        if 'ribs' in t:
            a, b, m = v[1], v[2], int(v[3])
            add(
                'FRAME', r['no'], r['name'], (m * (b - 80) * 0.6 + 2 * a) / 1000, m + 3
            )  # ribs: 30 mm in every 100 on both sides, end bars along one side
        elif 'both ends' in t:
            add(
                'FRAME', r['no'], r['name'], 2 * 2 * (v[0] + v[1]) / 1000, 3
            )  # angle, plate or cap round the tube at both ends
    for r in rd('Frame/guard.csv'):
        n = len(r['tubes'].split('+'))
        add(
            'GUARD', r['no'], f"{r['kind']} {r['side']}", (n * 2 - 4) * 2 * 0.05 + 4 * 0.1, n
        )  # tubes 25 x 25, all round at every joint
    L = [r for r in rd('Frame/guard_extra.csv') if r['from'].startswith(('SHS', 'tube', 'sheet 1.5'))]
    round_ = {'S': 0.16, 't': 0.1, 's': 0.2}  # m of seam at one end of a tube, or in all corners of a hood
    n = sum(int(r['number']) for r in L)
    add(
        'GUARD',
        'extra',
        'steps, gate, cabinet stands, hoods',
        sum(2 * int(r['number']) * round_[r['from'][0]] for r in L),
        n,
    )
    with open(H / 'data/weld_time.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, out[0], lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    return out


if __name__ == '__main__':
    o = main()
    c = C.defaultdict(lambda: [0, 0.0, 0.0])
    [
        c.__setitem__(k, [c[k][0] + 1, c[k][1] + r['seam_m'], c[k][2] + r['minutes'] / 60])
        for r in o
        for k in (r['where'] if r['where'] in ('FRAME', 'GUARD') else 'machines',)
    ]
    print('welding:', ' | '.join(f'{k} {v[0]} parts, {v[1]:.0f} m, {v[2]:.0f} h' for k, v in c.items()))
