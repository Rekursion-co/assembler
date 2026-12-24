"""Does every thread have metal all round? Measured on the finished solids, for each hole of thread size: on what length is at least 330 of 360 degrees of its wall there?

A thread that is cut open along its whole length does not hold and breaks the tap. Runs with the Python of FreeCAD. Writes data/threadwall.csv. Exit code 1: a thread is open along its whole length. Holes of thread size that are closed on less than 0.8 times their diameter are listed to be looked at: most are pins, passages and thin sheets, not threads.
The parts of the machines have a list of holes, Machines/*/holes.csv. There each thread needs metal all round on the length that the list gives, less 0.6 mm. A thread that starts in the air beside its part fails here.
python src/threadwall.py [folder with the solids]
"""

import FreeCAD, Part  # first: it clears the names imported before it
import collections as C, csv, json, pathlib, subprocess, sys, tempfile

H = pathlib.Path(__file__).resolve().parents[1]
CORE = {
    2.05: 2.5,
    2.1: 2.5,
    2.5: 3,
    2.52: 3,
    3.3: 4,
    3.36: 4,
    4.2: 5,
    5.0: 6,
    5.04: 6,
    6.7: 8,
    6.72: 8,
    6.8: 8,
    8.5: 10,
}
CORE |= {1.6: 2, 1.68: 2}  # drill, mm: thread
N = 12
LOW = 0.8  # times the diameter


def part(p):
    """All threads of one solid: size, axis, place across, from, to, closed length, widest wall in degrees."""
    s = Part.read(str(p)).Solids[0]
    holes = {}
    for f in s.Faces:
        if type(f.Surface).__name__ != 'Cylinder' or f.Orientation != 'Reversed':
            continue
        d = round(2 * f.Surface.Radius, 2)
        a = f.Surface.Axis
        k = max(range(3), key=lambda j: abs(a[j]))
        if d not in CORE or abs(a[k]) < 0.999:
            continue
        c, q = f.Surface.Center, f.BoundBox
        lo, hi = (q.XMin, q.YMin, q.ZMin)[k], (q.XMax, q.YMax, q.ZMax)[k]
        turn = (f.ParameterRange[1] - f.ParameterRange[0]) * 57.2958
        holes.setdefault((k, d, *(round(c[j], 1) for j in range(3) if j != k)), []).append((lo, hi, turn))
    out = []
    for (k, d, u, v), F in holes.items():
        z = sorted({x for f in F for x in f[:2]})
        run = best = most = 0
        for a, b in zip(z, z[1:]):
            wall = min(360, sum(f[2] for f in F if f[0] < (a + b) / 2 < f[1]))
            most = max(most, wall)
            run = run + b - a if wall >= 330 else 0
            best = max(best, run)
        if most >= 100:  # less is a rounded inner corner and no hole
            out.append((CORE[d], 'xyz'[k], u, v, round(z[0], 1), round(z[-1], 1), round(best, 1), round(most)))
    return out


def ends(f, k):
    b = f.BoundBox
    return (b.XMin, b.YMin, b.ZMin)[k], (b.XMax, b.YMax, b.ZMax)[k]


def listed(m):
    """The threads of one machine: item, joint, part, size, length on the list, length with metal all round in the solid."""
    S = Part.read(str(m / 'assembly.step')).Solids
    out = []
    for r in csv.DictReader(open(m / 'holes.csv', encoding='utf-8-sig')):
        if r['kind'] != 'tapped':
            continue
        k, p, d = 'xyz'.index(r['axis']), [float(r[c]) for c in 'xyz'], float(r['dia'])
        o = [j for j in range(3) if j != k]
        long = float(r['thread'] or 0) or float(r['depth'])
        lo, hi = sorted((p[k], p[k] + int(r['into']) * long))
        best = 0.0
        for s in S:
            b = s.BoundBox
            if any(
                not b_[0] - 0.1 <= p[j] <= b_[1] + 0.1
                for j in o
                for b_ in [((b.XMin, b.XMax), (b.YMin, b.YMax), (b.ZMin, b.ZMax))[j]]
            ):
                continue
            F = [
                (*ends(f, k), (f.ParameterRange[1] - f.ParameterRange[0]) * 57.2958)
                for f in s.Faces
                if type(f.Surface).__name__ == 'Cylinder'
                and abs(2 * f.Surface.Radius - d) < 0.12
                and abs(f.Surface.Axis[k]) > 0.999
                and all(abs(f.Surface.Center[j] - p[j]) < 0.06 for j in o)
            ]
            z = sorted({x for f in F for x in f[:2]} | {lo, hi})
            best = max(
                best,
                sum(
                    v - u
                    for u, v in zip(z, z[1:])
                    if lo < (u + v) / 2 < hi and sum(f[2] for f in F if f[0] < (u + v) / 2 < f[1]) >= 330
                ),
            )
        out.append((f'{m.name} {r["item"]} {r["name"]}', r['joint'], float(r['M']), long, round(best, 2)))
    return out


def machines(root):
    return sorted(
        (p.parent for p in root.glob('Machines/*/assembly.step')), key=lambda m: -(m / 'assembly.step').stat().st_size
    )


def files(root):
    G = ('Stages/made/*.step', 'Stages/*.step', 'Slides/*.step', 'Units/*.step', 'Holders/*.step')
    return sorted((p for g in G for p in root.glob(g)), key=lambda p: (-p.stat().st_size, p.name))


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('-')]
    root = pathlib.Path(a[0]).resolve() if a else H
    share = next((int(x[2:]) for x in sys.argv if x.startswith('-p')), None)
    if share is not None:
        got = [(p.parent.name + '/' + p.stem, part(p)) for p in files(root)[share::N]]
        own = [x for m in machines(root)[share::N] for x in listed(m)]
        pathlib.Path(a[1]).write_text(json.dumps(dict(got=got, own=own)))
        return 0
    tmp = pathlib.Path(tempfile.mkdtemp())
    exe = pathlib.Path(sys.executable)
    run = [
        subprocess.Popen(
            [str(exe), '-B', '-W', 'ignore', __file__, str(root), str(tmp / f'{i}.json'), f'-p{i}'],
            stdout=subprocess.DEVNULL,
        )
        for i in range(N)
    ]
    if any([p.wait() for p in run]):
        print('threads: a worker stopped, no result')
        return 1
    J = [json.loads((tmp / f'{i}.json').read_text()) for i in range(N)]
    R = [(n, *t) for j in J for n, L in j['got'] for t in L]
    solids = sum(len(j['got']) for j in J)
    own = [x for j in J for x in j['own']]
    short = sorted(x for x in own if x[4] < x[3] - 0.6)
    bad = sorted(r for r in R if r[8] < 330 or r[7] < LOW * r[1])
    if not a:
        with open(H / 'data/threadwall.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['part', 'M', 'axis', 'u', 'v', 'from', 'to', 'closed_mm', 'wall_degrees'])
            w.writerows(bad)
    few = sum(r[7] < 1.2 * r[1] for r in R)
    open_ = sum(r[8] < 330 for r in R)
    print(
        f'threads: {solids} solids, {len(R)} threads | open along the whole length {open_} | closed on less than {LOW} d {len(bad) - open_} | on less than 1.2 d {few} | sizes {dict(sorted(C.Counter(r[1] for r in R).items()))}'
    )
    [print('  ', *r) for r in bad]
    print(f'threads of the machine parts: {len(own)}, without metal on the length of the list {len(short)}')
    [print('  ', *x) for x in short]
    return bool(open_ or short) or not (R and own)


if __name__ == '__main__':
    sys.exit(main())
