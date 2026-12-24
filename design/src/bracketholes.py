"""Every screw of a bracket that goes into a machine part or into a piece of a unit needs its hole on that drawing, and no two holes of one part may cross.
Exit code 1 if a hole is missing, or if two holes come nearer than 0.4 mm. python bracketholes.py [-v]"""

import csv, json, math, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
import slidein, types


def cross(a, b):
    """Metal left between two holes, each (point, axis, direction, depth, radius), from points on the walls and ends of both. Negative where they meet."""

    def far(h, g):
        (p, k, s, t, r), (q, l, u, w, v) = h, g
        o = [i for i in range(3) if i != k]
        n = [i for i in range(3) if i != l]
        best = 9.0
        lo, hi = min(q[l], q[l] + u * w), max(q[l], q[l] + u * w)
        for i in range(25):
            for c in range(24):
                for rr in (r, r / 2) if i in (0, 24) else (r,):
                    x = [0.0] * 3
                    x[k] = p[k] + s * t * i / 24
                    x[o[0]] = p[o[0]] + rr * math.cos(c * math.pi / 12)
                    x[o[1]] = p[o[1]] + rr * math.sin(c * math.pi / 12)
                    e = math.dist([x[j] for j in n], [q[j] for j in n]) - v
                    z = max(lo - x[l], x[l] - hi)
                    best = min(best, max(e, z) if e < 0 or z < 0 else math.hypot(e, z))
        return best

    (p, k, s, t, r), (q, l, u, w, v) = a, b
    box = lambda p, k, s, t, r: (
        [min(p[i], p[i] + s * t) if i == k else p[i] - r for i in range(3)],
        [max(p[i], p[i] + s * t) if i == k else p[i] + r for i in range(3)],
    )
    A, B = box(*a), box(*b)
    if any(A[0][i] > B[1][i] + 0.5 or B[0][i] > A[1][i] + 0.5 for i in range(3)):
        return 9.0
    return min(far(a, b), far(b, a))


def main():
    S = json.loads((H / 'data/source.json').read_text())
    U = {f"{e['name']} {b['name']}": b for e in slidein.units() for b in e['boxes']}
    n = 0
    miss = []
    near = []
    other = C.Counter()
    for m, q in S.items():
        gone = slidein.replaced(m)
        names = {p['name'] for p in q['parts'] if p['name'] not in gone and slidein.bare(p['name']) not in gone}
        T = rd(f'Machines/{m}/holes.csv')
        have = C.Counter(
            (h['name'], h['axis'], *(round(float(h[c]), 1) for c in 'xyz' if c != h['axis']))
            for h in T
            if '-BR' in h['joint']
        )
        made = (
            {i for p in rd(f'Machines/{m}/parts.csv') for i in [p['part']] if p['make'] == 'MAKE'}
            if 'part' in (rd(f'Machines/{m}/parts.csv') or [{}])[0]
            else None
        )
        P_ = {
            p['id']: types.SimpleNamespace(
                name=p['name'], c=p['centre'], size=p['size'], group=p['group'], payload=p['payload'], mat=p['material']
            )
            for p in q['parts']
        }
        for name, oth, p, k, d, M, t, sk, kind in slidein.bracket_screws(names, m):
            owner = slidein.owner(m, P_, name, p, k, d, t)
            reach = (p[k] + d * t - (owner.c[k] - d * owner.size[k] / 2)) * d
            if reach < 0.5 and (m, name, k, *[round(p[i], 1) for i in range(3) if i != k]) in slidein.SHARED:
                continue  # the hole ends in the bracket that is one piece with this part
            n += 1
            name = owner.name
            key = (name, 'xyz'[k], *(round(p[i], 1) for i in range(3) if i != k))
            if not any(
                (name, 'xyz'[k], *(round(v + e, 1) for v, e in zip([p[i] for i in range(3) if i != k], ee))) in have
                for ee in ((0, 0), (0.1, 0), (-0.1, 0), (0, 0.1), (0, -0.1))
            ):
                miss.append((m, name, oth, *[round(v, 1) for v in p]))
        G = C.defaultdict(list)
        for h in T:
            if h['kind'] in ('tapped', 'clearance', 'reamed') and float(h['depth'] or 0):
                G[h['part']].append(
                    (
                        h,
                        (
                            [float(h[c]) for c in 'xyz'],
                            'xyz'.index(h['axis']),
                            float(h['into']),
                            float(h['depth']),
                            float(h['dia']) / 2,
                        ),
                    )
                )
            if h['kind'] == 'clearance' and h['style'] == 'counterbore' and float(h['cbore_depth'] or 0):
                G[h['part']].append(
                    (
                        h,
                        (
                            [float(h[c]) for c in 'xyz'],
                            'xyz'.index(h['axis']),
                            float(h['into']),
                            float(h['cbore_depth']),
                            float(h['cbore']) / 2,
                        ),
                    )
                )
        for L in G.values():
            for i, (a, x) in enumerate(L):
                for b, y in L[:i]:
                    if (
                        '-BR' not in a['joint'] + b['joint']
                        and '-SL' not in a['joint'] + b['joint']
                        and '-OH' not in a['joint'] + b['joint']
                    ):
                        continue
                    if max(abs(u - v) for u, v in zip(x[0], y[0])) > 200:
                        continue
                    if (
                        a is b
                        or '-SL' in a['joint']
                        and '-SL' in b['joint']
                        and x[1] == y[1]
                        and math.dist(
                            [x[0][i] for i in range(3) if i != x[1]], [y[0][i] for i in range(3) if i != x[1]]
                        )
                        < 0.01
                    ):
                        continue  # steps of one bore
                    g = cross(x, y)
                    if g < 0.4:
                        near.append((m, a['name'], a['joint'], b['joint'], round(g, 1), a['x'], a['y'], a['z']))
        for r in rd('Stages/fixings.csv'):
            if r['machine'] != m:
                continue
            for c in ('clear_part', 'thread_part'):
                x = re.sub(r' with J\d+$', '', r[c])
                if not re.match(r'J\d+(\+J\d+)*$', x) and ' of ' not in x and x not in names and x not in U:
                    other[m, x] += 1
    print(
        *[f'  missing {v}' for v in miss[: 200 if '-v' in sys.argv else 15]],
        *[f'  too near {v}' for v in near[: 200 if '-v' in sys.argv else 25]],
        *[f'  no drawing {k} {v}' for k, v in other.items()],
        sep='\n',
    )
    print(
        f'{n} bracket holes in machine parts | missing {len(miss)} | holes that cross {len(near)} | parts without a drawing {len(other)}'
    )
    return len(miss) + len(near) + len(other)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
