"""Every screw of a bracket that goes into a machine part or into a piece of a unit needs its hole on that drawing, and no two holes of one part may cross.
Some brackets take over the screws that were planned for a drawn drive. There every hole of the bracket needs its screw and its hole in the other part, and a joint
that counts as gone may not have a hole in any bracket. Exit code 1 if a hole or a screw is missing, or if two holes come nearer than 0.4 mm.
python bracketholes.py [-v]          python bracketholes.py --test   does it find planted mistakes?"""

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


def taken(m, brackets, shapes, holes, screws, joints, drawn):
    """Brackets with the holes of a drawn part, both ways. Returns what is wrong, and the number of screws that hold such brackets."""
    bad = []
    used = C.Counter()
    pat = [(no, *h) for no in brackets for h in shapes[no]['holes'] if h[0] in ('head', 'thread')]
    same = lambda a, b, k: all(abs(a[i] - b[i]) < 0.3 for i in range(3) if i != k)
    at = lambda r: [float(r[c]) for c in 'xyz']
    end = lambda h: float(h['xyz'[h['k']]]) + (float(h['into']) * float(h['depth']) if h['kind'] == 'clearance' else 0)
    holes, drawn = (
        [dict(h, k='xyz'.index(h['axis'])) for h in L if h['kind'] in ('tapped', 'clearance')] for L in (holes, drawn)
    )
    J = {j['key']: j for j in joints}
    for no, kind, x, y, z, k, into, M, deep, _, under in pat:
        p = (x, y, z)
        S = [s for s in screws if s['replaced'] == no and s['axis'] == 'xyz'[k] and same(at(s), p, k)]
        if len(S) != 1:
            bad.append((m, no, f'{len(S)} screws in the hole at {p}'))
            continue
        s = S[0]
        used[s['joint']] += 1
        want = 'tapped' if kind == 'head' else 'clearance'
        h = next(
            (
                h
                for h in holes
                if h['joint'] == s['joint']
                and h['kind'] == want
                and h['k'] == k
                and same(at(h), p, k)
                and abs(end(h) - p[k]) < 0.3
            ),
            None,
        )
        if not h:
            bad.append((m, no, f"{s['joint']}: no hole in the machine part at {p}"))
        else:  # what is left of the screw for the thread
            bite = float(s['L']) - (under if kind == 'head' else float(h['depth']) - float(h['cbore_depth'] or 0))
            if not 0.7 * M <= bite <= (float(h['depth']) + 0.6 if kind == 'head' else deep + 2.1):
                bad.append((m, no, f"{s['joint']}: {bite:.1f} mm of the screw in the thread at {p}"))
        if float(s['M']) != M or float(s['driver_side']) != (into if kind == 'head' else -into):
            bad.append((m, no, f"{s['joint']}: wrong size or wrong side at {p}"))
    for key, j in J.items():
        if j['replaced'] not in ('', 'yes') and used[key] != int(j['n']):
            bad.append((m, j['replaced'], f"{key}: {j['n']} screws in the list, {used[key]} holes in the bracket"))
    for h in drawn:
        for no, kind, x, y, z, k, *_ in pat:
            if (
                h['k'] == k
                and same(at(h), (x, y, z), k)
                and abs(end(h) - (x, y, z)[k]) < 0.3
                and (h['kind'] == 'tapped') == (kind == 'head')
            ):
                bad.append((m, no, f"{h['joint']} counts as gone, but the bracket has a hole for it"))
    return bad, sum(used.values())


def lists(m):
    """What taken() reads for one machine, or nothing if no bracket there has planned holes."""
    no = [r['no'] for r in rd('Stages/adapters.csv') if r['machine'] == m and r['joint'] == 'planned holes']
    shapes = json.loads((H / 'Stages/shapes.json').read_text())
    return (
        m,
        no,
        shapes,
        *(
            rd(f'{a}{m}{b}')
            for a, b in (
                ('Machines/', '/holes.csv'),
                ('Machines/', '/screws.csv'),
                ('Machines/', '/joints.csv'),
                ('data/drawn_holes/', '.csv'),
            )
        ),
    )


def test():
    """Six planted mistakes in one machine. Each has to be found."""
    m, no, shapes, holes, screws, joints, drawn = lists('N14')
    j = next(j for j in joints if j['replaced'] not in ('', 'yes'))
    key = j['key']
    mine = [h for h in holes if h['joint'] == key]
    but = lambda L, x: [v for v in L if v is not x]
    s = next(s for s in screws if s['joint'] == key)
    gone = [dict(v, replaced='yes') if v.get('key', v.get('joint')) == key else v for v in (*screws, *joints)]
    turned = [dict(v, driver_side=-float(v['driver_side'])) if v is s else v for v in screws]
    P = {
        'nothing changed': (holes, screws, joints, drawn),
        'a hole of the machine part left out': (but(holes, mine[0]), screws, joints, drawn),
        'a screw left out': (holes, but(screws, s), joints, drawn),
        'a joint in use counted as gone': (
            [h for h in holes if h not in mine],
            gone[: len(screws)],
            gone[len(screws) :],
            drawn + mine,
        ),
        'a bracket with a screw that has no hole there': (
            holes,
            screws,
            [dict(v, n=int(v['n']) + 1) if v is j else v for v in joints],
            drawn,
        ),
        'a screw from the wrong side': (holes, turned, joints, drawn),
        'a screw too short': (holes, [dict(v, L=4) if v is s else v for v in screws], joints, drawn),
    }
    ok = True
    for name, v in P.items():
        bad, _ = taken(m, no, shapes, *v)
        good = bool(bad) == (name != 'nothing changed')
        ok &= good
        print('ok   ' if good else 'WRONG', name, '|', bad[0] if bad else '')
    return 0 if ok else 1


def main():
    S = json.loads((H / 'data/source.json').read_text())
    U = {f"{e['name']} {b['name']}": b for e in slidein.units() for b in e['boxes']}
    n = 0
    miss = []
    near = []
    other = C.Counter()
    wrong = []
    held = C.Counter()
    for m in dict.fromkeys(r['machine'] for r in rd('Stages/adapters.csv') if r['joint'] == 'planned holes'):
        bad, held[m] = taken(*lists(m))
        wrong += bad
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
                    if a['style'].startswith('G') and b['style'].startswith('G') and x[1] != y[1]:
                        continue  # two pipe threads that lead the same air: one is drilled on into the other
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
        *[f'  drawn joint {v}' for v in wrong[: 200 if '-v' in sys.argv else 15]],
        sep='\n',
    )
    print(
        f'{n} bracket holes in machine parts | missing {len(miss)} | holes that cross {len(near)} | parts without a drawing {len(other)}'
        f' | {sum(held.values())} screws of drawn joints hold brackets in {len(held)} machines, wrong {len(wrong)}'
    )
    return len(miss) + len(near) + len(other) + len(wrong)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else 1 if main() else 0)
