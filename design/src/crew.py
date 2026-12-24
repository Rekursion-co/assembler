"""Finds the cheapest crew and set of machines that still finishes in under 30 days in 95 of 100 runs, faults included. Writes crew_cases.csv. The choice is entered by hand as BASE in schedule.py."""

import csv, itertools, pathlib, sys, concurrent.futures as cf

sys.dont_write_bytecode = True
import schedule as s
from money import AUD

H = pathlib.Path(__file__).resolve().parents[1]
EXTRA = {'MILL': 17000.0 * AUD, 'bench': 1800.0 * AUD}  # US dollars for one more used mill with its share of tools
D = None


def init():
    global D
    D = s.data()


def one(a):
    c, seeds = a
    cfg = s.alt(
        **s.RISK,
        cap=dict(MILL=c['mill'], FINISH=c['finish'], TRANSFER=c['move'], INSPECT=c['inspect']),
        crew=c['crew'],
        benches=c['benches'],
        week=c['week'],
        machine_hours=c['hours'],
        shift=c['shift']
    )
    r = [s.run(D, cfg, i) for i in seeds]
    return [(x['days'], x['pay']) for x in r]


def rate(cs, n, ex):
    k_ = 4 if n < 5 else 5
    jobs = [(c, range(i, i + k_)) for c in cs for i in range(0, n, k_)]
    R = list(ex.map(one, jobs))
    out = []
    m = n // k_
    for i, c in enumerate(cs):
        v = [x for r in R[i * m : (i + 1) * m] for x in r]
        d = sorted(x[0] for x in v)
        pay = sum(x[1] for x in v) / len(v)
        out.append(
            dict(
                c,
                runs=n,
                median=round(d[len(d) // 2], 1),
                p95=round(d[min(len(d) - 1, int(0.95 * len(d)))], 1),
                worst=round(d[-1], 1),
                pay=round(pay),
                cost=round(pay + (c['mill'] - 1) * EXTRA['MILL'] + c['benches'] * EXTRA['bench']),
            )
        )
    return out


if __name__ == '__main__':
    G = [
        dict(mill=m, finish=1, move=1, inspect=1, crew=a, benches=n, week=w, hours=(0, 24), shift=(6, 22))
        for m, a, n, w in itertools.product((2, 3), (5, 6, 7, 8, 10), (4, 6), (5, 6, 7))
    ]
    with cf.ProcessPoolExecutor(12, initializer=init) as ex:
        A = rate(G, 4, ex)
        ok = sorted((x for x in A if x['worst'] < 29.5), key=lambda x: x['cost'])[:6]
        keys = list(G[0])
        B = rate([{k: x[k] for k in keys} for x in ok], 60, ex)
    B.sort(key=lambda x: (x['p95'] >= 29.5, x['cost']))
    with open(H / 'data/crew_cases.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(B[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(B + sorted(A, key=lambda x: x['cost']))
    for x in B:
        print(x)
    print('cheapest of the first look:', sorted(A, key=lambda x: x['cost'])[:3])
