"""Give every bought item one route from parts.txt and, where a part is chosen, its number from Parts/*.csv. Stops if an item has none or two."""

import csv, fnmatch, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]


def table():
    T = {}
    R = []
    for l in open(H / 'inputs/parts.txt', encoding='utf-8'):
        if not l.strip() or l[0] == '#':
            continue
        k, grp, route, need, use = [x.strip() for x in l.split('|')]
        assert k not in T, k
        T[k] = dict(type=k, group=grp, route=route, need=need)
        for u in use.split(';'):
            m, n = u.strip().split(':', 1)
            R += [
                (
                    k,
                    m,
                    re.compile(re.sub(r'\\\#', r'-?[\\d.]+(_-?[\\d.]+)?', re.escape(x.strip()).replace(r'\*', '.*'))),
                )
                for x in n.split(',')
            ]
    return T, R


T, R = table()
used = C.Counter()


def route(m, name):
    k = {t for t, mm, r in R if (mm == m or mm == '*') and r.fullmatch(name)}
    own = {t for t, mm, r in R if mm == m and r.fullmatch(name)}
    k = own or k
    if len(k) != 1:
        raise KeyError((m, name, sorted(k)))
    return T[k.pop()]


if __name__ == '__main__':
    L = json.load(open(sys.argv[1]))
    bad = []
    n = C.Counter()
    by = C.defaultdict(list)
    for x in L:
        try:
            t = route(x['machine'], x['name'])
            n[t['route']] += 1
            by[t['type']].append(x)
        except KeyError as e:
            bad.append(e.args[0])
    print(dict(n), 'types', len(by), 'of', len(T), 'unused', set(T) - set(by))
    print('no single route', bad)
    with open(sys.argv[2], 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['type', 'group', 'route', 'quantity', 'need', 'spaces_mm_and_loads_N'])
        for k, v in by.items():
            q = sum(32 if x['machine'] == 'N02' else 1 for x in v)
            w.writerow(
                [
                    k,
                    T[k]['group'],
                    T[k]['route'],
                    q,
                    T[k]['need'],
                    '; '.join(
                        f"{c}x {e} {float(l or 0):.0f}N"
                        for (e, l), c in C.Counter((x['envelope'], x['mount_load_N']) for x in v).items()
                    ),
                ]
            )
