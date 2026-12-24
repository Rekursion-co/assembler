"""Stress test: 4.7 serial days added after R62 (extra cutting passes, exchanges, deck moves) are not in ops.csv.
Charge all of them to the transfer lanes, the tightest resource, and repeat the risk case."""

import sys

sys.dont_write_bytecode = True
from schedule import *

if __name__ == '__main__':
    D = data()
    extra = (151.3 - 108.41 - 37.95 - 0.23) * DAY
    tr = sum(d for b in D[0].values() for k, d in b if k == 'TRANSFER')
    f = 1 + extra / tr
    D = ({j: [(k, d * (f if k == 'TRANSFER' else 1)) for k, d in b] for j, b in D[0].items()}, *D[1:])
    print(
        'added days',
        round(extra / DAY, 2),
        'transfer times x',
        round(f, 3),
        '| no faults',
        round(run(D, alt(mtbf=0))['days'], 1),
        flush=True,
    )
    for n, c in (('three lanes, the plan', alt(**RISK)), ('two lanes', alt(**RISK, cap=dict(TRANSFER=2)))):
        with cf.ProcessPoolExecutor(6) as ex:
            v = sorted(
                x['days'] for r in ex.map(pack, [(D, c, range(i, i + 10)) for i in range(0, 120, 10)]) for x in r
            )
        print(
            n,
            'runs',
            len(v),
            'median',
            round(v[60], 1),
            '95%',
            round(v[114], 1),
            'worst',
            round(v[-1], 1),
            'under 30',
            f'{sum(x < 30 for x in v) / len(v):.0%}',
            flush=True,
        )
