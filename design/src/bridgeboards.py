"""The small boards at the hatches of the gauge cell. Writes design/Gauge/bridge.

    python design/src/bridgeboards.py            write the files again
    python design/src/bridgeboards.py --check    are they up to date, and does every board join the right springs?
    python design/src/bridgeboards.py --test     plant faults, each has to be noticed

Each hatch carries a bridge board. Six springs of the front press on it, and it joins two pairs of them, see inputs/cell_codes.csv. The
springs count from the left for a person in the aisle. The copper looks into the machine, so on the drawing spring 1 stands on the right.
The boards are pieces of laminate with copper on one side. The mill cell cuts gaps of 0.8 mm into the copper, nothing is etched.
Places in the files are mm on the copper side, from its lower left corner: x = width - (place in the cell - left edge of the board).
"""

import csv, io, json, pathlib, sys  # noqa: E401

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from shapely.geometry import LineString, Point, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Gauge/bridge'
GAP, DEEP = 0.8, 0.1  # cutter for the copper, and how deep it goes into the laminate
SLACK = (1.0, 1.0)  # a hatch may hang this much beside its place, along and up. The hinges allow 0.5 mm
TIP = 0.5  # radius of the tip of a spring
EDGE = 0.7  # the rail is on earth: no live copper so near to the edge of the board
THICK = 1.6
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))


def drawn():
    """Boards and springs as design/Gauge/src/cell.py draws them."""
    S = {}
    for r in rd('Gauge/data/shapes.csv'):
        if r['what'] == 'add' and r['name'].startswith(('Bridge board', 'Spring contact', 'Contact board')):
            S.setdefault(r['name'], []).append(r)
    span = lambda r: [sorted((float(r[a]), float(r[b]))) for a, b in (('x0', 'x1'), ('z0', 'z1'))]
    pick = lambda n: sorted((span(q[0]) for k, q in S.items() if k.rstrip(' 0123456789') == n), key=lambda v: v[0])
    springs = [((x[0] + x[1]) / 2, (z[0] + z[1]) / 2) for x, z in pick('Spring contact')]
    out = []
    for kind, n in (('bridge', 'Bridge board'), ('contact', 'Contact board')):
        for i, (x, z) in enumerate(pick(n), 1):
            here = sorted(p for p in springs if x[0] < p[0] < x[1])
            at = [(round(x[1] - a, 3), round(b - z[0], 3)) for a, b in here]
            out.append(dict(kind=kind, hatch=i, wide=round(x[1] - x[0], 3), high=round(z[1] - z[0], 3), springs=at))
    return out


def bridge(b, codes):
    """Islands of copper: six pads in a row, one pair joined above the row and the other one below it, so nothing has to cross."""
    P, W, h = b['springs'], b['wide'], b['high']
    pitch = abs(P[0][0] - P[1][0])
    half, tall = (pitch - GAP) / 2, 1.7
    v = P[0][1]
    pads = [box(x - half, v - tall, x + half, v + tall) for x, _ in P]
    nets = {}
    for k, r in enumerate(sorted((r for r in codes if int(r['hatch']) == b['hatch']), key=lambda r: r['channel'])):
        i, j = int(r['spring_a']) - 1, int(r['spring_b']) - 1
        lo, hi = sorted((P[i][0], P[j][0]))
        a, z = (v + tall + GAP, h - EDGE - 0.3) if k == 0 else (EDGE + 0.3, v - tall - GAP)
        legs = [box(x - half, min(a, v), x + half, max(z, v)) for x in (P[i][0], P[j][0])]
        nets[f'channel {r["channel"]}'] = unary_union([box(lo - half, a, hi + half, z), *legs, pads[i], pads[j]])
        pads[i] = pads[j] = None
    return nets | {f'free {i + 1}': p for i, p in enumerate(pads) if p is not None}


def contact(b):
    """One strip of copper for each spring, with a hole for the spring and one for its wire."""
    P = b['springs']
    half = (abs(P[0][0] - P[1][0]) - GAP) / 2
    lo, hi = EDGE + 0.1, b['wide'] - EDGE - 0.1
    return {
        f'spring {i + 1}': box(max(x - half, lo), 1, min(x + half, hi), b['high'] - 1) for i, (x, _) in enumerate(P)
    }


def cuts(nets):
    """Ways of the middle of the cutter: once round every island."""
    return {n: LineString(g.buffer(GAP / 2, join_style='mitre').exterior.coords) for n, g in nets.items()}


def left(b, ways):
    """The copper that the cutter leaves on a full sheet, as pieces that no longer touch each other."""
    g = box(0, 0, b['wide'], b['high']).difference(unary_union([w.buffer(GAP / 2, 32) for w in ways.values()]))
    return [p for p in getattr(g, 'geoms', [g]) if p.area > 0.02]


def faults(b, codes, ways):
    """Looks only at the copper that is left and at the springs, not at how it was drawn."""
    bad, name = [], f'{b["kind"]} board {b["hatch"]}'
    copper = left(b, ways)
    if len(b['springs']) != 6:
        return [f'{name}: {len(b["springs"])} springs in front of it and not six']
    slack = SLACK if b['kind'] == 'bridge' else (0.0, 0.0)
    want = {frozenset((int(r['spring_a']), int(r['spring_b']))) for r in codes if int(r['hatch']) == b['hatch']}
    want = want if b['kind'] == 'bridge' else set()
    for dx in {-slack[0], 0.0, slack[0]}:
        for dy in {-slack[1], 0.0, slack[1]}:
            on = []
            for i, (x, y) in enumerate(b['springs'], 1):
                tip = Point(x + dx, y + dy).buffer(TIP)
                on.append([k for k, p in enumerate(copper) if p.intersects(tip)])
                if len(on[-1]) != 1 or not copper[on[-1][0]].contains(tip.centroid):
                    bad.append(
                        f'{name}: spring {i} moved by {dx:g} and {dy:g} mm touches {len(on[-1])} pieces of copper'
                    )
            pairs = {frozenset((i + 1, j + 1)) for i in range(6) for j in range(i) if set(on[i]) & set(on[j])}
            if pairs != want:
                text = lambda q: ', '.join(' and '.join(map(str, sorted(p))) for p in sorted(q, key=sorted)) or 'none'
                bad.append(f'{name}: joins the springs {text(pairs)}, it should join {text(want)}')
    live = [p for p in copper if any(p.contains(Point(q)) for q in b['springs'])]
    for i, p in enumerate(live):
        if p.distance(box(0, 0, b['wide'], b['high']).exterior) < EDGE:
            bad.append(
                f'{name}: live copper {p.distance(box(0, 0, b["wide"], b["high"]).exterior):.2f} mm from its edge'
            )
        for q in live[:i]:
            if p.distance(q) < GAP - 0.05:
                bad.append(f'{name}: a gap of only {p.distance(q):.2f} mm')
    return sorted(set(bad))


def codes_faults(codes):
    bad, seen = [], {}
    for r in codes:
        a, b = sorted((int(r['spring_a']), int(r['spring_b'])))
        if b - a < 2:
            bad.append(f'hatch {r["hatch"]}: springs {a} and {b} are neighbours, a chip could join them')
        if (a, b) in seen:
            bad.append(f'springs {a} and {b} belong to hatch {seen[a, b]} and to hatch {r["hatch"]}')
        seen[a, b] = r['hatch']
    return bad


def build(codes=None, boards=None):
    codes, boards = codes or rd('inputs/cell_codes.csv'), boards or drawn()
    sets = [(b, bridge(b, codes) if b['kind'] == 'bridge' else contact(b)) for b in boards]
    seen, once = set(), []  # the four contact boards are alike: one drawing
    for b, nets in sets:
        same = json.dumps([b['kind'], b['hatch'] if b['kind'] == 'bridge' else 0, b['springs']])
        if same not in seen:
            seen.add(same)
            once.append((b, nets, cuts(nets)))
    return codes, boards, once


def name_of(b):
    return f'bridge_{b["hatch"]}' if b['kind'] == 'bridge' else 'contact'


def holes(b):
    if b['kind'] == 'bridge':
        return []
    return [(x, y, 1.4, 'spring') for x, y in b['springs']] + [
        (x, b['high'] - 2.5, 1.2, 'wire') for x, _ in b['springs']
    ]


def table(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def files():
    from product import gerber

    codes, boards, once = build()
    bad = codes_faults(codes) + [q for b, _, w in once for q in faults(b, codes, w)]
    n = {'bridge': 1, 'contact': sum(b['kind'] == 'contact' for b in boards)}
    F, spring, way = {}, [], []
    for b, nets, ways in once:
        k = name_of(b)
        for i, (x, y) in enumerate(b['springs'], 1):
            net = next(m for m, g in nets.items() if g.contains(Point(x, y)))
            spring.append(dict(board=k, spring=i, x_mm=x, y_mm=y, copper=net))
        for m, w in ways.items():
            for i, (x, y) in enumerate(w.coords, 1):
                way.append(dict(board=k, copper=m, point=i, x_mm=round(x, 3), y_mm=round(y, 3), cutter_mm=GAP, depth_mm=DEEP))  # fmt: skip
        F[f'{k}.copper.gbr'] = gerber(left(b, ways), 'Copper,L1,Bot').replace('product.py', 'bridgeboards.py')
        F[f'{k}.edge.gbr'] = gerber([box(0, 0, b['wide'], b['high'])], 'Profile,NP').replace('product.py', 'bridgeboards.py')  # fmt: skip
    F['springs.csv'], F['paths.csv'] = table(spring), table(way)
    F['boards.csv'] = table(
        [dict(board=name_of(b), pieces=n[b['kind']], wide_mm=b['wide'], high_mm=b['high'], thick_mm=THICK, material='FR-4, 35 um copper on one side', holes=len(holes(b)), gaps_m=round(sum(w.length for w in ways.values()) / 1000, 3)) for b, _, ways in once]  # fmt: skip
    )
    F['README.md'] = readme(codes, once)
    return F, bad, (codes, boards, once)


def readme(codes, once):
    b = once[0][0]
    pair = lambda h, c: next(
        f'{r["spring_a"]} and {r["spring_b"]}' for r in codes if (r['hatch'], r['channel']) == (h, c)
    )
    T = ['# Boards at the hatches of the gauge cell', '', 'Four different bridge boards and four equal contact boards, calculated by [bridgeboards.py](../../src/bridgeboards.py) from the drawings of the cell and from [cell_codes.csv](../../inputs/cell_codes.csv). **Nothing has been built.**', '']  # fmt: skip
    T += ['| Board | Channel 1 joins springs | Channel 2 joins springs |', '|---|---|---|']
    T += [f'| `bridge_{h}`, hatch {h} from the left | {pair(h, "1")} | {pair(h, "2")} |' for h in sorted({r['hatch'] for r in codes})]  # fmt: skip
    T += ['', 'Springs and hatches count from the left for a person in the aisle. **The drawings show the copper side, and that looks into the machine: there spring 1 stands on the right.**', '']  # fmt: skip
    T += ['- [boards.pdf](boards.pdf): one drawing for each board, five times its size.', '- `*.copper.gbr`, `*.edge.gbr`: copper and outline as Gerber files, for a board house or for a look.', '- [paths.csv](paths.csv): ways of the middle of the cutter. [springs.csv](springs.csv): which copper each spring touches. [boards.csv](boards.csv): sizes and pieces.', '']  # fmt: skip
    T += ['## Make them', '']
    steps = [
        f'Take laminate FR-4 of {THICK} mm with 35 um of copper on one side, 100 x 70 mm for all eight. Fix it flat with double sided tape, copper up.',
        f'The mill cell cuts the gaps: cutter of {GAP} mm, {DEEP} mm deep, 24,000 rpm. It drills the holes of the contact boards, then it cuts the outlines with a cutter of 2 mm. The programs are not here (finding F04). **The dust of glass fibre is bad for the lungs: suction on, and a mask for the person who takes the boards out.** N08 cannot do this work, it is the placing machine.',
        'Take the burr off with a fine stone. Bare copper turns dark and then no longer conducts well: tin it in a bath for boards, or send the Gerber files to a board house and ask for gold.',
        'Write the number of the hatch on the bare side.',
        'Measure with an ohmmeter: the pairs of the table above and no others. More than 1 megaohm between the two channels, and from each to the edge.',
        'Glue each bridge board into the pocket of its rail, copper to the inside, flush with the lower edge. Two part epoxy, no metal in it.',
        'Contact board: push it over the six springs behind the contact block, solder springs and wires.',
        'Hold each hatch in front of the springs of the next one: the cell must not start.',
    ]
    T += [f'{i}. {s}' for i, s in enumerate(steps, 1)]
    T += ['', '## What the check knows', '', f'It takes a full sheet of copper, removes what the cutter removes and follows the copper that is left. Every spring has to touch exactly one piece, also when a hatch hangs {SLACK[0]:g} mm beside its place or {SLACK[1]:g} mm too high or low. Live copper stays {EDGE} mm away from the edge, because the rail is on earth. Gaps are {GAP} mm wide.', '', f'Not checked: how the tin wears under the springs. The boards are {b["wide"]:g} x {b["high"]:g} mm.', '']  # fmt: skip
    return '\n'.join(T)


def pdf(once, path):
    A4, k = (297 / 25.4, 210 / 25.4), 5.0
    with PdfPages(path, metadata={'CreationDate': None, 'Title': 'Boards at the hatches of the gauge cell'}) as doc:
        for b, nets, ways in once:
            f = plt.figure(figsize=A4)
            a = f.add_axes((0, 0, 1, 1))
            a.set(xlim=(0, 297), ylim=(0, 210))
            a.axis('off')
            ox, oy = (297 - k * b['wide']) / 2, 105
            fill = lambda p, c, z: a.fill(*zip(*[(ox + k * x, oy + k * y) for x, y in p.exterior.coords]), color=c, lw=0, zorder=z)  # noqa: B023, E731, E501  # fmt: skip
            fill(box(0, 0, b['wide'], b['high']), '#e9e2c8', 1)
            tone = {'channel 1': '#d08020', 'channel 2': '#3070b0'}
            for p in left(b, ways):
                m = next((m for m, g in nets.items() if p.intersection(g).area > 0.5 * p.area), None)
                fill(p, tone.get(m, '#c9a36a' if m else '#d9d2b8'), 2)
            for i, (x, y) in enumerate(b['springs'], 1):
                a.add_patch(plt.Circle((ox + k * x, oy + k * y), k * (0.66 if b['kind'] == 'bridge' else 0.7), fc='white', ec='black', lw=0.6, zorder=3))  # fmt: skip
                a.text(ox + k * x, oy + k * y, str(i), ha='center', va='center', fontsize=7, zorder=4)
                a.text(ox + k * x, oy - 9, f'{x:g}', ha='center', fontsize=7)
            for x, y, d, what in holes(b):
                if what == 'wire':
                    a.add_patch(
                        plt.Circle((ox + k * x, oy + k * y), k * d / 2, fc='white', ec='black', lw=0.6, zorder=3)
                    )
            a.text(
                ox + k * b['wide'] + 4, oy + k * b['springs'][0][1], f'{b["springs"][0][1]:g}', va='center', fontsize=7
            )
            title = f'Bridge board of hatch {b["hatch"]}' if b['kind'] == 'bridge' else 'Contact board, four pieces'
            a.text(20, 190, title, fontsize=15, weight='bold')
            a.text(20, 182, f'Copper side, 5:1. {b["wide"]:g} x {b["high"]:g} x {THICK} mm, FR-4 with copper on one side. Spring 1 is the left one for a person in the aisle.', fontsize=8)  # fmt: skip
            note = 'orange: channel 1. blue: channel 2. The other pads touch nothing' if b['kind'] == 'bridge' else 'one strip for each spring. Holes 1.4 mm for the springs, 1.2 mm for the wires'  # fmt: skip
            a.text(20, 176, f'{note}. Gaps {GAP} mm wide, {DEEP} mm deep, see paths.csv. Outline +0 / -0.1 mm.', fontsize=8)  # fmt: skip
            a.text(20, 15, 'design/src/bridgeboards.py. Calculated, nothing has been built.', fontsize=7)
            doc.savefig(f)
            plt.close(f)


def test():
    """Plants faults. Each one has to be noticed."""
    codes, boards, once = build()
    some, blind, n = [dict(r) for r in codes], [], 0

    def see(what, bad):
        nonlocal n
        n += 1
        if not bad:
            blind.append(what)

    every = lambda c, sets: codes_faults(c) + [q for b, _, w in sets for q in faults(b, c, w)]
    if every(codes, once):
        blind.append('the boards as they are have faults')
    see('two neighbours in one channel', codes_faults([some[0] | dict(spring_a='2'), *some[1:]]))
    see('one pair at two hatches', codes_faults([*some, dict(hatch='5', channel='1', spring_a='1', spring_b='3')]))
    b, nets, ways = once[0]
    see('the board of another hatch', faults(b, codes, once[1][2]))
    see('drawn from the wrong side', faults(b | dict(springs=[(b['wide'] - x, y) for x, y in b['springs']]), codes, ways))  # fmt: skip
    for k in ways:
        see(f'the gap round {k} is missing', faults(b, codes, {m: w for m, w in ways.items() if m != k}))
    cut = lambda dx, dy: {m: LineString([(x + dx, y + dy) for x, y in w.coords]) for m, w in ways.items()}
    see('cut 2 mm beside its place', faults(b, codes, cut(2, 0)))
    see('cut 1.5 mm too high', faults(b, codes, cut(0, 1.5)))
    see('a spring is missing', faults(b | dict(springs=b['springs'][:5]), codes, ways))
    see('a spring bent by 3 mm', faults(b | dict(springs=[(b['springs'][0][0] - 3, b['springs'][0][1]), *b['springs'][1:]]), codes, ways))  # fmt: skip
    extra = dict(ways, slip=LineString([(25, 0), (25, b['high'])]))
    see('a cut across the board', faults(b, codes, extra))
    c, _, w = once[-1]
    see('a gap of the contact board is missing', faults(c, codes, {m: q for m, q in w.items() if m not in ('spring 3', 'spring 4')}))  # fmt: skip
    print(f'planted faults found: {n - len(blind)} of {n}')
    [print('  not noticed:', q) for q in blind]
    return bool(blind)


def main():
    if '--test' in sys.argv:
        return test()
    F, bad, (_, _, once) = files()
    old = []
    if '--check' in sys.argv:
        old = [k for k, t in F.items() if not (OUT / k).exists() or (OUT / k).read_text(encoding='utf-8') != t]
        old += [] if (OUT / 'boards.pdf').exists() else ['boards.pdf']
        there = {p.name for p in OUT.glob('*')} if OUT.exists() else set()
        old += [f'{k}, nobody writes it' for k in sorted(there - set(F) - {'boards.pdf'})]
    else:
        OUT.mkdir(exist_ok=True)
        for k, t in F.items():
            (OUT / k).write_text(t, encoding='utf-8', newline='\n')
        pdf(once, OUT / 'boards.pdf')
    [print('  fault:', q) for q in bad]
    [print('  old:', q) for q in old]
    print(f'boards of the hatches: {len(once)} drawings, {len(bad)} faults, {len(old)} old files')
    return bool(bad or old)


if __name__ == '__main__':
    sys.exit(main())
