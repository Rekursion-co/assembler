"""The extraction from the machines to the two extractors: collar, hoses, branch pieces, hoods of the two benches, plate in the guard.
Writes Frame/extraction_parts.csv and Frame/extraction.pdf. The hood of the saw, the outlet of the printer and the canopy of the oven are units of feeds.py.
Checks: every hose free of every machine in every recorded move, of the frame and of the guard, bends, pressure at the switch, speed in the hose, and the numbers on the buying list.
--check compares the written files as well, --test plants faults, --solids DIR writes the pieces as STEP. Exit code 1 if a check fails.
"""

import csv
import io
import json
import math
import pathlib
import re
import sys

sys.dont_write_bytecode = True

H = pathlib.Path(__file__).resolve().parents[1]
TABLE, SHEET = H / 'Frame/extraction_parts.csv', H / 'Frame/extraction.pdf'

PIPE, BORE = 99.0, 94.6  # a hose of 100 mm goes over it
LONG = 60.0
WIDE, HIGH, FLANGE = 120.0, 106.0, 5.0
CORNERS = [(u, v) for u in (-50.0, 50.0) for v in (-43.0, 43.0)]
COLLAR = 'The same collar sits at every end of a hose. Print it standing on its flange. Thread M5 in its boss where a pressure switch listens, otherwise leave the boss closed.'
PROBE = 'Collar of 110 mm with a seat for the flow meter: push its tip to the middle of the pipe and hold it with the set screw. The hose covers only the last 45 mm.'
HOSE, BEND = 112.0, 150.0  # mm: outside of the hose, smallest radius of its middle
OPEN = 59.0  # hole in the rear wall of the printer
BRANCH = dict(long=210.0, at=85.0, arm=130.0, wall=2.2)  # the second pipe leaves the first at 45 degrees
BENCH = dict(wide=320.0, high=320.0, foot=60.0, thick=2.0, middle=160.0, reach=120.0)
PLATE = 'G5'  # in inputs/guard_openings.csv
# Middle line of each hose inside the guard, mm of the line: from the collar of the machine to the collar on the plate. N09 goes over the top of the guard
WAYS = {
    'H-Stock-saw': [(825.4, 2741.4, 1120), (914, 2830, 1120), (1188, 2830, 1120), (1188, 2996, 1120)],
    'H-Polymer': [(1466, 2694, 1225), (1455, 2996, 1225)],
    'N09': [(970, 2746, 2238), (970, 2980, 2236), (970, 3070, 2270), (970, 3170, 2290)],
}
FUME = ('N09', 'H-Polymer', 'Solder bench', 'Glue bench')  # ends of the fume extractor in the first line
CHIP = ('H-Stock-saw',)
STEP, FILE = 'fit the suction hose', 'Frame/extraction.pdf'  # in the assembly lists


def rd(path):
    with open(H / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def collar(Part, V, at, way, long=LONG, probe=False):
    """Solid of the collar. at: middle of the face that lies on the wall, way: where the hose goes, along x or y. Its boss looks up."""
    p, n = V(*at), V(*way)
    side = V(abs(n.y), abs(n.x), 0)  # across, level
    go = lambda s, u=0.0, z=0.0: p + n * s + side * u + V(0, 0, z)  # noqa: E731
    cyl = lambda d, a, b, u=0.0, z=0.0: Part.makeCylinder(d / 2, b - a, go(a, u, z), n)  # noqa: E731
    c = [go(s, u, z) for s in (0, FLANGE) for u in (-WIDE / 2, WIDE / 2) for z in (-HIGH / 2, HIGH / 2)]
    lo, hi = (V(*(f(getattr(q, k) for q in c) for k in 'xyz')) for f in (min, max))
    s = Part.makeBox(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z, lo)
    s = s.fuse(
        [cyl(PIPE, 0, long), cyl(PIPE + 2, long - 4, long - 1), Part.makeCylinder(7, 9, go(12, 0, 44), V(0, 0, 1))]
    )
    off = [cyl(BORE, -1, long + 1), *(cyl(4.5, -1, FLANGE + 1, u, z) for u, z in CORNERS)]
    off.append(Part.makeCylinder(2.1, 20, go(12, 0, 40), V(0, 0, 1)))
    if probe:
        s = s.fuse(Part.makeCylinder(12, 24, go(38, -44), side * -1))
        off += [
            Part.makeCylinder(6.2, 40, go(38, -40), side * -1),
            Part.makeCylinder(1.65, 14, go(38, -60), V(0, 0, 1)),
        ]
    return s.cut(off).removeSplitter()


def line(P, step=10.0):
    """Points along a hose, its bends and its length. All corners get the same radius: the largest one for which the straight pieces are long enough, 400 at most."""
    P = [[float(v) for v in p] for p in P]
    legs = [math.dist(a, b) for a, b in zip(P, P[1:])]
    way = [[(v - u) / n for u, v in zip(a, b)] for a, b, n in zip(P, P[1:], legs)]
    turn = [math.acos(max(-1.0, min(1.0, sum(u * v for u, v in zip(a, b))))) for a, b in zip(way, way[1:])]
    half = [0.0, *(math.tan(t / 2) for t in turn), 0.0]
    R = min([400.0, *((n - 1) / (a + b) for n, a, b in zip(legs, half, half[1:]) if a + b > 0.02)])
    go = lambda p, *d: [u + sum(v[k] * n for v, n in d) for k, u in enumerate(p)]  # noqa: E731
    out = [P[0]]
    for k, t in enumerate(turn):
        a, b = way[k], way[k + 1]
        p = go(P[k + 1], (a, -R * half[k + 1]))
        out.append(p)
        if t > 1e-6:
            side = [(v - u * math.cos(t)) / math.sin(t) for u, v in zip(a, b)]  # towards the middle of the bend
            n = max(2, math.ceil(R * t / step))
            out += [go(p, (a, R * math.sin(t * q / n)), (side, R * (1 - math.cos(t * q / n)))) for q in range(1, n + 1)]
    out.append(P[-1])
    full = [out[0]]
    for a, b in zip(out, out[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        full += [[u + (v - u) * k / n for u, v in zip(a, b)] for k in range(1, n + 1)]
    return full, R if max(turn, default=0.0) > 0.02 else 400.0, sum(math.dist(a, b) for a, b in zip(full, full[1:]))


def corridors():
    """Boxes of the hoses with 10 mm round them, for the rails of the electronics, which look for a free place by themselves."""
    import numpy as np

    out = []
    for P in WAYS.values():
        L = np.array(line(P)[0])
        out += [
            [L[i : i + 6].min(0) - HOSE / 2 - 10, L[i : i + 6].max(0) + HOSE / 2 + 10] for i in range(0, len(L) - 1, 5)
        ]
    return np.array(out)


def facts():
    import numpy as np
    import guard
    import neighbours
    import rails

    d, M = rails.mounts()
    g = json.loads((H / 'data/source.json').read_text())
    B, N = [], []
    for m in d:
        if m not in g or m not in M:
            continue
        V = neighbours.full(m)
        i, j = np.array(g[m]['moves'] or [(0, 0)]).T
        B.append(np.stack([np.minimum(V[i, :, 0], V[j, :, 0]).min(0), np.maximum(V[i, :, 1], V[j, :, 1]).max(0)], 1))
        N += [m] * len(B[-1])
    B.append(rails.frame())
    N += ['frame'] * len(B[-1])
    R = rd('Electrical/rails.csv')
    lo = [[float(r[k]) for k in 'xyz'] for r in R]
    B.append(np.array([[a, [u + float(v) for u, v in zip(a, r['box'].split('x'))]] for a, r in zip(lo, R)]))
    N += [f"rail {r['rail']}" for r in R]
    G = [b for b in guard.bodies()]
    B.append(np.array([[b[1], b[2]] for b in G], float))
    N += [f'guard: {b[0]}' for b in G]
    price = next(r for r in rd('inputs/prices.csv') if r['match'] == 'Extraction')
    return dict(
        boxes=np.concatenate(B), names=N, ways={k: list(v) for k, v in WAYS.items()},
        fumes=rd('inputs/fumes.csv'), watch=[r for r in rd('inputs/watches.csv') if r['duty'] == 'exhaust'],
        holes=rd('Units/feeds_holes.csv'), kit={r['item']: r for r in rd('inputs/kits_to_buy.csv') if r['kit'] == 'Extraction'},
        plate=next((r for r in rd('inputs/guard_openings.csv') if r['id'] == PLATE), None), price=' '.join(price.values()),
        waits={r['place'] for r in rd('../planning/first_line.csv') if r['state'] != 'works'}, inside=guard.outline()[3], low=guard.LOW, panels=guard.panels(),
        made={r['name'] for r in rd('Units/feeds.csv')}, high=guard.HIGH,
        steps={m: rd(f'FirstLine/Assembly/{m}.csv') if (H / f'FirstLine/Assembly/{m}.csv').exists() else [] for m in WAYS},
    )  # fmt: skip


def rows(F):
    """What the net needs: name, pieces for the first line, pieces for every line, and how. Collars on machines come with their units."""
    hosed = [r['machine'] for r in F['watch'] if r['decision'] == 'duct' or r['machine'] == 'N09']
    chips = [m for m in hosed if m not in {p['place'] for p in F['fumes']}]
    fumes = [m for m in hosed if m not in chips]
    now = lambda L: [m for m in L if m not in F['waits']]  # noqa: E731
    count = lambda f, c: max(f + 2 - 1, 0) + max(c - 1, 0)  # noqa: E731  two benches more, one piece less than ends
    through = sum(m != 'N09' for m in F['ways'])
    n = {}
    n['collar of the guard and the benches'] = (2 * through + 2, 2 * through + 2, 'ASA, printed', 'two back to back for each hose in the plate of the guard, one behind each bench hood, four M4x16 with nut each pair')  # fmt: skip
    n['branch piece'] = (count(len(now(fumes)), len(now(chips))), count(len(fumes), len(chips)), 'ASA, printed', 'one less than there are ends on an extractor. The straight pipe points to the extractor')  # fmt: skip
    n['bench hood'] = (2, 2, 'EN AW-5754, sheet 2 mm', 'its foot is held by two wood screws 5x20 in the table top, the work lies within 120 mm of its face')  # fmt: skip
    n['gate'] = (len(now(hosed)) + 2, len(hosed) + 2, 'bought', 'one behind the collar of every machine and bench. The two gates of the benches keep only ONE slide between them: whoever opens one bench shuts the other')  # fmt: skip
    return [dict(piece=k, first_line=a, every_line=b, material=m, note=t) for k, (a, b, m, t) in n.items()]


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def pressure(q, d=OPEN):
    """Pa behind a hole of d mm in a thin wall, q in m3/h, flow number 0.61."""
    return 0.6 * (q / 3600 / (math.pi / 4 * (d / 1000) ** 2) / 0.61) ** 2


def errors(F, R=None):
    import numpy as np

    bad, R = [], R or rows(F)
    B, N = F['boxes'], F['names']
    L = {k: line(P) for k, P in F['ways'].items()}
    for k, (pts, least, _) in L.items():
        p = np.array(pts)
        if least < BEND - 0.5:
            bad.append(f'{k}: the hose bends with {least:.0f} mm, it needs {BEND:.0f}')
        # the nearest point of every box to every point of the middle line
        gap = np.linalg.norm(np.maximum(0, np.maximum(B[None, :, 0] - p[:, None], p[:, None] - B[None, :, 1])), axis=2)
        gap[:8, [i for i, n in enumerate(N) if n == k]] = 1e9  # it begins on its own collar
        for i in sorted({int(i) for i in np.where(gap.min(0) < HOSE / 2)[0]}):
            bad.append(f'{k}: the hose is {HOSE / 2 - gap[:, i].min():.0f} mm deep in {N[i]}')
    K = list(L)
    for i, a in enumerate(K):
        for b in K[i + 1 :]:
            near = np.linalg.norm(np.array(L[a][0])[:, None] - np.array(L[b][0])[None], axis=2).min()
            if near < HOSE:
                bad.append(f'the hoses of {a} and {b} meet: {near:.0f} mm between their middles')
    # every place that has to be drawn off has an end here
    ends = set(F['ways']) | {'Solder bench', 'Glue bench'}
    want = {p['place'] for p in F['fumes'] if not p['place'].endswith('epoxy')} | {r['machine'] for r in F['watch'] if r['decision'] == 'duct'}  # fmt: skip
    bad += [f'{m} is drawn off, and no hose begins there' for m in sorted(want - F['waits'] - ends)]
    bad += [f'a hose begins at {m}, and nothing is drawn off there' for m in sorted(ends - want)]
    # the plate in the guard
    g = F['plate']
    if not g:
        bad.append(f'inputs/guard_openings.csv has no plate {PLATE}')
    else:
        x0, x1, z0, z1 = (float(g[k]) for k in ('from', 'to', 'z0', 'z1'))
        C = [F['ways'][m][-1] for m in F['ways'] if m != 'N09']
        for c in C:
            if min(c[0] - x0, x1 - c[0]) < WIDE / 2 + 10 or min(c[2] - z0, z1 - c[2]) < HIGH / 2 + 10:
                bad.append(f'the collar at x {c[0]}, z {c[2]} does not fit on the plate {PLATE}')
            if abs(F['inside'] - LONG - c[1]) > 1:
                bad.append(
                    f'the hose at x {c[0]} ends {F["inside"] - LONG - c[1]:.0f} mm before its collar on the guard'
                )
        if any(
            abs(a[0] - b[0]) < WIDE + 5 and abs(a[2] - b[2]) < HIGH + 5 for i, a in enumerate(C) for b in C[i + 1 :]
        ):
            bad.append('two collars lie on each other on the plate')
        if z0 < F['low'] + 25 or not any(p['side'] == 'back' and p['kind'] == 'panel' and p['a'] + 30 < x0 and x1 < p['b'] - 30 for p in F['panels']):  # fmt: skip
            bad.append(f'the plate {PLATE} does not lie in the clear part of one panel')
    over = [p for p in L.get('N09', ([], 0, 0))[0] if F['inside'] <= p[1] <= F['inside'] + 25]
    if any(p[2] - HOSE / 2 < F['high'] for p in over):
        bad.append('N09: the hose cuts the upper edge of the guard')
    # air
    q = next(float(p['air_m3_h']) for p in F['fumes'] if p['place'] == 'H-Polymer')
    w = next(r for r in F['watch'] if r['machine'] == 'H-Polymer')
    if pressure(q) < 1.8 * float(w['limit']):
        bad.append(f"H-Polymer: {pressure(q):.0f} Pa behind the hole, the switch wants {w['limit']} Pa and some room")
    hole = [h for h in F['holes'] if h['machine'] == 'H-Polymer' and h['what'].startswith('opening, through: outlet')]
    if len(hole) != 1 or abs(float(hole[0]['diameter']) - OPEN) > 0.1 or f'outlet {OPEN:g} mm' not in w['holes']:
        bad.append('H-Polymer: wall, switch and this program do not name the same hole')
    for p in F['fumes']:
        if p['place'].endswith('bench') and (abs(float(p['opening_m2']) - math.pi / 4 * (BORE / 1000) ** 2) > 1e-4 or float(p['distance_m']) * 1000 > BENCH['reach']):  # fmt: skip
            bad.append(f"{p['place']}: inputs/fumes.csv counts with another hood")
    for u in (
        'feeds_H-Stock-saw_hood_hood',
        'feeds_H-Polymer_outlet_collar',
        'feeds_N09_canopy_canopy',
        'feeds_N09_canopy_pipe',
    ):
        if u not in F['made']:
            bad.append(f'{u} is not drawn: run feeds.py')
    bad += [f'FirstLine/Assembly/{m}.csv has no step for the suction hose' for m, s in F['steps'].items() if not any(r['do'] == STEP for r in s)]  # fmt: skip
    # what is bought and made
    R = {r['piece']: r for r in R}
    for k, item in (('gate', 'gate'), ('branch piece', 'branch piece'), ('bench hood', 'bench hood'), ('collar of the guard and the benches', 'collar')):  # fmt: skip
        have = float(F['kit'].get(item, {}).get('quantity') or 0)
        if have != R[k]['every_line']:
            bad.append(f"inputs/kits_to_buy.csv: {have:g} x {item}, {R[k]['every_line']} are needed")
    if not re.search(rf"\b{R['gate']['every_line']} gates at ", F['price']):
        bad.append('inputs/prices.csv: another number of gates in the price of the extraction')
    return bad


def solids(folder):
    """The pieces that no unit of feeds.py has, as STEP."""
    import FreeCAD
    import Part
    import math  # noqa: F401  its start wipes the names of this file
    from pathlib import Path

    V = FreeCAD.Vector
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    b, w, h = BRANCH, BENCH['wide'], BENCH['high']
    n, a = V(0.5**0.5, 0.5**0.5, 0), V(b['at'], 0, 0)
    tube = lambda d, e=0.0: Part.makeCylinder(d / 2, b['long'] + 2 * e, V(-e, 0, 0), V(1, 0, 0)).fuse(
        Part.makeCylinder(d / 2 - 0.02, b['arm'] + e, a, n)
    )  # noqa: E731  two tubes of the same size touch along a line, and the saved solid was not closed there. So the arm is 0.04 mm thinner
    branch = tube(PIPE).cut(tube(BORE, 1)).removeSplitter()
    t = BENCH['thick']
    hood = Part.makeBox(t, w, h).fuse(Part.makeBox(BENCH['foot'], w, t))
    off = [Part.makeCylinder(BORE / 2, 4, V(-1, w / 2, BENCH['middle']), V(1, 0, 0))]
    off += [Part.makeCylinder(2.25, 4, V(-1, w / 2 + u, BENCH['middle'] + v), V(1, 0, 0)) for u, v in CORNERS]
    off += [Part.makeCylinder(2.75, 4, V(BENCH['foot'] - 20, y, -1)) for y in (40, w - 40)]
    hood = hood.cut(off).removeSplitter()
    for name, s in (('extraction_collar', collar(Part, V, (0, 0, 0), (1, 0, 0))), ('extraction_branch_piece', branch), ('extraction_bench_hood', hood)):  # fmt: skip
        assert s.isValid() and len(s.Solids) == 1, name
        s.exportStep(str(out / f'{name}.step'))
        back = Part.Shape()
        back.read(str(out / f'{name}.step'))
        assert (
            back.isValid() and len(back.Solids) == 1 and back.isClosed()
        ), f'{name}: the saved file is not one closed solid'
        print(name, round(s.Volume / 1000, 1), 'cm3')


def made():
    """The pieces that are made here: name, pieces, material, page of the sheet. Also for the folder of solid models, partmodels.py."""
    R = {r['piece']: r for r in rd('Frame/extraction_parts.csv')}
    return [
        dict(part=f'extraction_{k}', place='extraction', pieces=R[n]['first_line'], material=R[n]['material'], drawing='Frame/extraction.pdf', page='2', note=R[n]['note'])  # fmt: skip
        for k, n in (
            ('collar', 'collar of the guard and the benches'),
            ('branch_piece', 'branch piece'),
            ('bench_hood', 'bench hood'),
        )
    ]


def draw(F, R):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle, Polygon, Rectangle

    note = 'Issue A. Not released: checked by calculation only, to be signed by a competent person. Nothing has been built.'

    def page(title, sub):
        fig = plt.figure(figsize=(16.54, 11.69))
        fig.text(0.04, 0.945, title, fontsize=17, weight='bold')
        fig.text(0.04, 0.918, sub, fontsize=10)
        fig.text(0.04, 0.025, note, fontsize=9, color='0.35')
        return fig

    def flat(fig, box, x, y, title=''):
        a = fig.add_axes(box)
        a.set_aspect('equal')
        a.axis('off')
        a.set_xlim(*x)
        a.set_ylim(*y)
        a.set_title(title, fontsize=10, loc='left')
        return a

    def size(a, p, q, t, off=(0, 3), **k):
        a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', lw=0.7, shrinkA=0, shrinkB=0))
        a.text(
            (p[0] + q[0]) / 2 + off[0],
            (p[1] + q[1]) / 2 + off[1],
            t,
            fontsize=8,
            ha='center',
            va='bottom',
            bbox=dict(fc='w', ec='none', pad=0.6),
            **k,
        )

    def say(fig, x, y, L, step=0.021, **k):
        for i, t in enumerate(L):
            fig.text(x, y - i * step, t, fontsize=k.get('fontsize', 9.5), va='top')

    C = {'H-Stock-saw': 'tab:orange', 'H-Polymer': 'tab:blue', 'N09': 'tab:green'}
    g = {k: float(F['plate'][k]) for k in ('from', 'to', 'z0', 'z1')}
    L = {k: line(P) for k, P in F['ways'].items()}
    with PdfPages(SHEET, metadata={'CreationDate': None, 'ModDate': None}) as pdf:
        # 1: where the hoses run
        fig = page('Extraction: the hoses behind the machines', 'All figures in mm of the line: x along it from its left end, y from the front, z above the floor. Hose 100 mm inside, 112 outside.')  # fmt: skip
        for box, k, lim, name in (((0.04, 0.5, 0.56, 0.38), (0, 1), ((500, 1650), (2540, 3200)), 'From above'), ((0.04, 0.07, 0.56, 0.4), (0, 2), ((500, 1650), (900, 2420)), 'From behind the line, seen through the guard: x runs to the left there. Here it is drawn as from the front')):  # fmt: skip
            a = flat(fig, box, *lim, name)
            for (lo, hi), n in zip(F['boxes'], F['names']):
                if (
                    n.startswith(('guard', 'rail'))
                    or any(hi[i] < l[0] or lo[i] > l[1] for i, l in zip(k, lim))
                    or hi[1] < 2500
                ):
                    continue
                near = n in F['ways'] or n == 'frame'
                a.add_patch(
                    Rectangle(
                        (lo[k[0]], lo[k[1]]),
                        *(hi[i] - lo[i] for i in k),
                        fc='none',
                        ec='0.55' if near else '0.85',
                        lw=0.4,
                    )
                )
            for m, (p, _, _) in L.items():
                u, v = zip(*((q[k[0]], q[k[1]]) for q in p))
                a.plot(u, v, color=C[m], lw=1, ls='--')
                for s in (-1, 1):
                    w = [(x + s * HOSE / 2 * -(v[min(i + 1, len(v) - 1)] - v[max(i - 1, 0)]) / (math.hypot(u[min(i + 1, len(u) - 1)] - u[max(i - 1, 0)], v[min(i + 1, len(v) - 1)] - v[max(i - 1, 0)]) or 1),
                          y + s * HOSE / 2 * (u[min(i + 1, len(u) - 1)] - u[max(i - 1, 0)]) / (math.hypot(u[min(i + 1, len(u) - 1)] - u[max(i - 1, 0)], v[min(i + 1, len(v) - 1)] - v[max(i - 1, 0)]) or 1)) for i, (x, y) in enumerate(zip(u, v))]  # fmt: skip
                    if k == (0, 1):
                        a.plot(*zip(*w), color=C[m], lw=1.3)
                if k == (0, 2):
                    a.add_patch(Circle((u[0], v[0]), HOSE / 2, fc='none', ec=C[m], lw=1.3))
                    a.add_patch(Circle((u[-1], v[-1]), HOSE / 2, fc='none', ec=C[m], lw=1.3))
                a.text(u[-1] + 70, v[-1], m, color=C[m], fontsize=9, va='center', bbox=dict(fc='w', ec='none', pad=0.6))
            if k == (0, 1):
                a.axhline(F['inside'], color='k', lw=1)
                a.text(520, F['inside'] + 8, 'inner face of the guard', fontsize=8)
            else:
                a.add_patch(
                    Rectangle((g['from'], g['z0']), g['to'] - g['from'], g['z1'] - g['z0'], fc='none', ec='k', lw=1)
                )
                a.text(g['from'], g['z0'] - 30, f'plate {PLATE} in the guard', fontsize=8, va='top')
                a.axhline(F['high'], color='k', lw=0.6, ls=':')
                a.text(520, F['high'] + 8, 'upper edge of the guard', fontsize=8)
        over = min(p[2] for p in L['N09'][0] if F['inside'] <= p[1] <= F['inside'] + 25) - HOSE / 2 - F['high']
        T = ['WAY OF EACH HOSE, its middle line, x / y / z']
        for m, P in F['ways'].items():
            _, r, n = L[m]
            T += [
                '',
                f'{m}: {n / 1000:.2f} m, bends of {r:.0f} mm' if r < 399 else f'{m}: {n / 1000:.2f} m, nearly straight',
            ]
            T += ['    ' + ' / '.join(f'{v:g}' for v in p) for p in P]
        T += ['', 'The hose of H-Stock-saw goes on to the extractor for CHIPS, all others to the', 'extractor for FUMES. Never join the two.', '',
              'H-Stock-saw and H-Polymer leave the guard through its plate, N09 over its upper edge, above', f'a door: hang it with a band from the frame so that {over:.0f} mm stay free and the door can open.', 'Outside, the hoses go up the guard, above the line and down to the extractors:', 'data/floor.csv and Papers/Floor_plan.md.', '',
              f'Take a hose that bears a bend of {BEND:.0f} mm at its middle without a kink. One clamp at each end.', 'Bend 10 mm of its steel wire under a screw of the metal part beside it: that earths the hose.', '',
              f'The plate is a part of the guard: clamps and plate come off only with a tool, and only when', 'the machine is switched off and locked.']  # fmt: skip
        say(fig, 0.62, 0.9, T)
        pdf.savefig(fig)
        plt.close(fig)
        # 2: the pieces
        fig = page('Extraction: collar, branch piece, bench hood', 'The collar on the machines is the same part. Solids: the folder of models, tools/package.py. ASA printed with four walls, 40 % filled.')  # fmt: skip
        a = flat(fig, (0.04, 0.5, 0.3, 0.38), (-95, 190), (-95, 90), 'Collar, from the side of the hose, and cut')
        a.add_patch(Rectangle((-WIDE / 2, -HIGH / 2), WIDE, HIGH, fc='none', ec='k'))
        for d in (PIPE, BORE):
            a.add_patch(Circle((0, 0), d / 2, fc='none', ec='k'))
        for u, v in CORNERS:
            a.add_patch(Circle((u, v), 2.25, fc='none', ec='k'))
        size(a, (-50, -HIGH / 2 - 8), (50, -HIGH / 2 - 8), '100')
        size(a, (-WIDE / 2, -HIGH / 2 - 24), (WIDE / 2, -HIGH / 2 - 24), f'{WIDE:g}')
        size(a, (-WIDE / 2 - 8, -43), (-WIDE / 2 - 8, 43), '86', (-3, 0), rotation=90)
        size(a, (-WIDE / 2 - 22, -HIGH / 2), (-WIDE / 2 - 22, HIGH / 2), f'{HIGH:g}', (-3, 0), rotation=90)
        for s in (-1, 1):
            a.add_patch(Rectangle((90, min(s * BORE / 2, s * PIPE / 2)), LONG, (PIPE - BORE) / 2, fc='0.8', ec='k'))
            a.add_patch(Rectangle((90, min(s * PIPE / 2, s * HIGH / 2)), FLANGE, (HIGH - PIPE) / 2, fc='0.8', ec='k'))
        a.add_patch(Rectangle((95, PIPE / 2), 14, 3.5, fc='0.8', ec='k'))
        size(a, (90, -HIGH / 2 - 8), (90 + LONG, -HIGH / 2 - 8), f'{LONG:g}')
        size(a, (90 + LONG + 8, -BORE / 2), (90 + LONG + 8, BORE / 2), f'Ø{BORE:g} inside', (10, 0), rotation=90)
        size(a, (90 + LONG + 24, -PIPE / 2), (90 + LONG + 24, PIPE / 2), f'Ø{PIPE:g} outside', (10, 0), rotation=90)
        a.text(98, HIGH / 2 + 4, 'boss, drill 4.2, M5', fontsize=8)
        b = BRANCH
        a = flat(fig, (0.36, 0.5, 0.3, 0.38), (-40, 260), (-90, 165), 'Branch piece, from above')
        c = 0.5**0.5
        for d in (PIPE, BORE):
            a.add_patch(Rectangle((0, -d / 2), b['long'], d, fc='none', ec='k', lw=1 if d == PIPE else 0.5))
            q = [
                (b['at'] + t * c + s * d / 2 * -c, t * c + s * d / 2 * c)
                for t, s in ((PIPE / 2 / c + d / 2, -1), (b['arm'], -1), (b['arm'], 1), (PIPE / 2 / c - d / 2, 1))
            ]
            a.add_patch(Polygon(q, closed=False, fc='none', ec='k', lw=1 if d == PIPE else 0.5))
        size(a, (0, -PIPE / 2 - 10), (b['long'], -PIPE / 2 - 10), f"{b['long']:g}")
        size(a, (0, -PIPE / 2 - 26), (b['at'], -PIPE / 2 - 26), f"{b['at']:g} to the crossing of the middle lines")
        size(a, (b['at'], 0), (b['at'] + b['arm'] * c, b['arm'] * c), f"{b['arm']:g}", (8, -12))
        a.text(-38, 0, 'air', fontsize=8, va='center')
        a.annotate('', (-4, 0), (-22, 0), arrowprops=dict(arrowstyle='->'))
        a.text(b['at'] + 20, 20, '45°', fontsize=8)
        h = BENCH
        a = flat(fig, (0.68, 0.5, 0.3, 0.38), (-40, 470), (-50, 350), 'Bench hood, from the front and from the side')
        a.add_patch(Rectangle((0, 0), h['wide'], h['high'], fc='none', ec='k'))
        a.add_patch(Circle((h['wide'] / 2, h['middle']), BORE / 2, fc='none', ec='k'))
        for u, v in CORNERS:
            a.add_patch(Circle((h['wide'] / 2 + u, h['middle'] + v), 2.25, fc='none', ec='k'))
        size(a, (0, -14), (h['wide'], -14), f"{h['wide']:g}")
        size(a, (-10, 0), (-10, h['high']), f"{h['high']:g}", (-4, 0), rotation=90)
        size(
            a,
            (h['wide'] / 2, 0),
            (h['wide'] / 2, h['middle'] - BORE / 2),
            f"middle {h['middle']:g} high, Ø{BORE:g}",
            (60, 0),
        )
        a.add_patch(Polygon([(390, 0), (390 + h['foot'], 0), (390 + h['foot'], h['thick']), (390 + h['thick'], h['thick']), (390 + h['thick'], h['high']), (390, h['high'])], fc='0.6', ec='k'))  # fmt: skip
        size(a, (390, -14), (390 + h['foot'], -14), f"{h['foot']:g}")
        a.text(396, 120, 'work on this side,\nat most 120 mm\nfrom the plate', fontsize=8)
        say(fig, 0.68, 0.47, [f"Blank {h['wide']:g} x {h['high'] + h['foot'] - 3:g}, 2 mm, one fold. Flat part of the foot: two holes Ø5.5,", '40 from the sides and 20 from the front edge.', 'The collar stands behind, four M4x12 with nut.', 'A strip of thin paper glued to the upper edge of the hole shows that it draws.'], 0.019, fontsize=8.5)  # fmt: skip
        fig.text(
            0.04, 0.47, f'{"Piece":38}{"first line":>11}{"every line":>11}   Material', fontsize=9, family='monospace'
        )
        y = 0.45
        for r in R:
            fig.text(
                0.04,
                y,
                f"{r['piece']:38}{r['first_line']:>11}{r['every_line']:>11}   {r['material']}",
                fontsize=9,
                family='monospace',
            )
            fig.text(0.06, y - 0.017, r['note'], fontsize=8.5, color='0.3')
            y -= 0.043
        v = 0.6 * 850 / 3600 / (math.pi / 4 * (BORE / 1000) ** 2)
        q = {p['place']: p['air_m3_h'] for p in F['fumes']}
        say(fig, 0.04, y - 0.01, [
            'SET THE AIR ONCE, with an air meter at the open end of each collar or in front of each hood (test V10):',
            f"    oven N09 {q['N09']} m3/h, printer H-Polymer {q['H-Polymer']} m3/h, the bench that is open {q['Solder bench']} m3/h. Close each gate until its figure is right, then mark it with paint.",
            f'    Saw: leave its gate fully open. The air then runs with about {v:.0f} m/s, and chips of a saw want 18 m/s or more. Calculated with 60 % of what the maker of the extractor promises.',
            '    A later machine on the same extractor: open only the gate of the machine that cuts.',
            'THE TWO BENCHES share one branch piece. Screw their two gates side by side to the wall between the benches, take one of the two slides out for good and hang the other',
            '    on a chain of 300 mm between them. It can shut only one gate, so nobody solders with the air that the glue needs. The open slot of 2 mm takes about 3 % of the air.',
            'THE PRESSURE SWITCH of H-Polymer listens in the collar behind the wall, that of H-Stock-saw in the pipe of the hood: thread M5 in the boss, hose end M5, hose 6 mm to the minus side.',
        ], 0.022)  # fmt: skip
        pdf.savefig(fig)
        plt.close(fig)
        # 3: the plate in the guard
        fig = page(
            f'Extraction: plate {PLATE} in the guard, and the two hoods on the machines',
            'Seen from outside. The frame round the window and the folded edges: Frame/guard_extra.csv.',
        )
        a = flat(fig, (0.04, 0.42, 0.55, 0.46), (g['from'] - 80, g['to'] + 60), (g['z0'] - 80, g['z1'] + 40))
        a.invert_xaxis()
        a.add_patch(Rectangle((g['from'], g['z0']), g['to'] - g['from'], g['z1'] - g['z0'], fc='none', ec='k'))
        for m in F['ways']:
            if m == 'N09':
                continue
            x, _, z = F['ways'][m][-1]
            a.add_patch(Circle((x, z), BORE / 2, fc='none', ec='k'))
            for u, v in CORNERS:
                a.add_patch(Circle((x + u, z + v), 2.25, fc='none', ec='k'))
            a.text(x, z, f"{m}\nØ{BORE:g}\nx {x:g}, z {z:g}", fontsize=9, ha='center', va='center')
            size(
                a,
                (g['from'], g['z0'] - (18 if x < 1300 else 42)),
                (x, g['z0'] - (18 if x < 1300 else 42)),
                f"{x - g['from']:g}",
            )
            size(
                a,
                (x + (-75 if x < 1300 else 75), g['z0']),
                (x + (-75 if x < 1300 else 75), z),
                f"{z - g['z0']:g}",
                (0, 0),
            )
        size(a, (g['from'], g['z0'] - 66), (g['to'], g['z0'] - 66), f"window {g['to'] - g['from']:g}")
        size(a, (g['to'] + 20, g['z0']), (g['to'] + 20, g['z1']), f"{g['z1'] - g['z0']:g}", (0, 0))
        say(fig, 0.62, 0.86, [
            'Steel sheet 1.5 mm. Four holes Ø4.5 round each opening, 100 x 86.',
            'One collar inside and one outside, flange on flange through the plate:',
            'four M4x16 with nut for each pair.',
            '',
            'ON THE MACHINES, drawn in Units/feeds.pdf:',
            '    H-Stock-saw_hood: printed hood on a folded stand, screwed to the bed.',
            '        Blade: its lower side must run into the hood. Look at it before the first cut.',
            '    H-Polymer_outlet: collar on the rear wall, in front of a hole of 59 mm.',
            '    N09_canopy: sheet canopy above the mouth of the oven, duct over the header,',
            '        pipe with the flow meter EE575.',
            '',
            'Order of work, when the machines stand in the frame and before the guard is closed:',
            '    1  hoods, collars and canopy are on their machines already (assembly lists)',
            '    2  hoses behind the machines, cut to the lengths of page 1, one clamp at each end',
            '    3  guard panel with its plate, then the inner hose ends on the plate',
            '    4  hoses outside, branch pieces, gates, extractors, way out of the fumes',
            '    5  air as on page 2, then the switches: Papers/Fumes.md',
        ])  # fmt: skip
        pdf.savefig(fig)
        plt.close(fig)


def test():
    """Planted faults: each one has to be noticed."""
    import copy

    F = facts()
    F['steps'] = {m: [dict(do=STEP)] for m in WAYS}
    free = errors(F)
    if free:
        print('the lists are not clean before a fault is planted:', *free, sep='\n  ')
        return 1
    find = lambda k, **w: next(r for r in X[k] if all(r[a] == b for a, b in w.items()))  # noqa: E731
    move = lambda m, i, p: X['ways'][m].__setitem__(i, p)  # noqa: E731
    cases = {
        ('a hose through a rail', 'deep in rail'): lambda: X['ways'].update({'N09': [(970, 2746, 2238), (970, 2820, 2200), (970, 2980, 2236), (970, 3170, 2290)]}),
        ('a hose through the printer', 'deep in H-Polymer'): lambda: X['ways'].update({'H-Stock-saw': [(825.4, 2741.4, 1120), (1000, 2800, 1060), (1250, 2700, 1040), (1300, 2996, 1120)]}),
        ('a hose with a kink', 'bends with'): lambda: X['ways'].update({'H-Stock-saw': [(825.4, 2741.4, 1120), (954, 2870, 1120), (1188, 2870, 1120), (1188, 2996, 1120)]}),
        ('two hoses through each other', 'meet:'): lambda: X['ways'].update({'H-Polymer': [(1466, 2694, 1225), (1188, 2996, 1150)]}),
        ('a hose that ends before the plate', 'before its collar'): lambda: move('H-Polymer', 1, (1455, 2950, 1225)),
        ('a plate that is too small', 'does not fit'): lambda: X['plate'].update(to='1480'),
        ('no plate', 'has no plate'): lambda: X.update(plate=None),
        ('a plate across two panels', 'clear part of one panel'): lambda: X['plate'].update({'from': '900'}),
        ('a hose that the edge of the guard cuts', 'upper edge'): lambda: move('N09', 2, (970, 3050, 2240)),
        ('a place without a hose', 'no hose begins there'): lambda: X['fumes'].append(dict(X['fumes'][0], place='N08')),
        ('a hose for nothing', 'nothing is drawn off'): lambda: X['watch'].remove(find('watch', machine='H-Stock-saw')),
        ('less air through the printer', 'Pa behind the hole'): lambda: find('fumes', place='H-Polymer').update(air_m3_h='40'),
        ('another hole in the wall', 'the same hole'): lambda: next(h for h in X['holes'] if h['what'].startswith('opening, through: outlet')).update(diameter='70'),
        ('a bench hood farther away', 'another hood'): lambda: find('fumes', place='Solder bench').update(distance_m='0.2'),
        ('a canopy that nobody drew', 'is not drawn'): lambda: X['made'].remove('feeds_N09_canopy_canopy'),
        ('a gate too few', '10 x gate'): lambda: X['kit']['gate'].update(quantity='10'),
        ('branch pieces that nobody makes', '0 x branch piece'): lambda: X['kit'].pop('branch piece'),
        ('a machine whose hose nobody fits', 'no step'): lambda: X['steps']['N09'].clear(),
        ('an old price', 'price of the extraction'): lambda: X.update(price=X['price'].replace(' gates at ', ' valves at ')),
    }  # fmt: skip
    missed = []
    for (name, word), do in cases.items():
        X = copy.deepcopy(F)
        globals()['X'] = X
        do()
        got = errors(X)
        hit = [b for b in got if word in b]
        print(('found ' if hit else 'MISSED'), name, '|', (hit or got or [''])[0][:110])
        missed += [] if hit else [name]
    print(f'{len(cases)} faults planted, {len(missed)} missed')
    return bool(missed)


def main(a):
    if a == ['--test']:
        return test()
    if a[:1] == ['--solids'] and len(a) == 2:
        return solids(a[1])
    F = facts()
    R = rows(F)
    if not a:  # the assembly lists are made after this list: only --check looks at them
        F['steps'] = {}
    bad = errors(F, R)
    if a == ['--check']:
        if not TABLE.exists() or TABLE.read_text(encoding='utf-8') != text(R) or not SHEET.exists():
            bad.append('Frame/extraction_parts.csv is old: run design/src/hoods.py')
    elif a:
        raise SystemExit(__doc__)
    elif F['plate']:
        TABLE.write_text(text(R), encoding='utf-8', newline='\n')
        draw(F, R)
    L = {k: line(P) for k, P in F['ways'].items()}
    print(
        f"{len(L)} hoses behind the machines, {sum(v[2] for v in L.values()) / 1000:.2f} m, smallest bend {min(v[1] for v in L.values()):.0f} mm, {len(bad)} faults",
        *bad,
        sep='\n  ',
    )
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
