"""Write the Build32 detail pack for every machine: Machines/<name>/*.csv, drawings.pdf, plus machines.csv and parts_all.csv."""

import os, sys, textwrap, types

sys.dont_write_bytecode = True
from finalise import *
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib.backends.backend_pdf import PdfPages

OUT = HERE / 'Machines'
DRAW = '--draw' in sys.argv
GRADE = dict(
    aluminium='EN AW-6082-T6',
    acetal='POM-C natural',
    g10='G10/FR-4 glass laminate',
    pc='polycarbonate sheet',
    copper='CW004A half hard',
    rubber='NBR 70 Shore A',
    pcb='FR-4 assembly',
    bought='purchased',
)
TORQUE = {
    2: 0.35,
    2.5: 0.7,
    3: 1.2,
    4: 2.8,
    5: 5.5,
    6: 9.5,
    8: 23.0,
}  # Nm, class 8.8 in steel. The cells read this table, the machines and the frame of the line use tight()


def tight(q):
    """Nm for the clamping force that the strength of this joint was calculated with, friction 0.2. Aluminium, plastic and thin washers have already lowered that force."""
    return float(f"{0.2 * q['Fv'] * q['M'] / 1000:.2g}")


def grade(p):
    if p.mat == 'steel':
        if min(p.size) < 1:
            return 'EN 1.4310 spring strip'
        return 'C45 ground, h6' if p.shape in 'xyz' else 'S275JR'
    if p.mat == 'glass':
        return 'polycarbonate 6 mm guard' if max(p.size) > 120 else 'borosilicate, ground edge'
    return GRADE[p.mat]


from devices import classify, CLASS
import bodies, corners, finish, slidein
import turnedends

SRC = json.loads((pathlib.Path(__file__).resolve().parents[1] / 'data/source.json').read_text())
CARRIED = {(x_['machine'], x_['part']): float(x_['kg']) for x_ in csv.DictReader(open(HERE / 'inputs/carried.csv', encoding='utf-8'))}  # fmt: skip
WELDED = {(x_['machine'], x_['part']) for x_ in csv.DictReader(open(HERE / 'data/welds.csv', encoding='utf-8'))}
MARKS = corners.marks()
SHAPES = json.loads((HERE / 'Stages/shapes.json').read_text(encoding='utf-8'))
BRACKET = {x_['no']: x_['machine'] for x_ in csv.DictReader(open(HERE / 'Stages/adapters.csv', encoding='utf-8'))}
AX = collections.defaultdict(list)
for x_ in csv.DictReader(open(HERE / 'data/axes.csv', encoding='utf-8')):
    AX[x_['machine']].append(x_)
PART = {'valve': '24 V valve with position switch', 'none': ''}


def role(m, name):
    """axis, device class or mechanical, from the same tables the wiring uses."""
    for x in AX[m]:
        if name in re.split(r', | \+ ', x['items']):
            return 'axis ' + x['axis']
    try:
        c = classify(name, machine=m)
    except KeyError:
        c = 'none'  # made part swapped for a bought one after the wiring table was written
    return 'mechanical' if c in ('none', 'motor') else c


REAL = bodies.replaced()  # drawn parts whose place a real drive has taken
PLAN = bodies.planned()  # and the brackets that took over the screws of such a part
CHOICE = {
    (x['machine'], x['item']): x
    for x in reversed(list(csv.DictReader(open(HERE / 'Parts/choice.csv', encoding='utf-8'))))
    if x['how'] != 'added'
}
WORD = dict(
    none='NOT NEEDED',
    make='MADE HERE',
    board='Boards/',
    test='WORK PIECE',
    same='PART OF ANOTHER ITEM',
    custom='TO OUR DRAWING',
    stage='SEE Parts/mechanics.csv and Units',
    open='OPEN',
)


def part(m, name, ax, more=()):
    """The real part for a bought item: its motor, or what choice.txt and fit.py settled."""
    if ax and ax[0]['motor'].startswith(('A6-', 'CS-', 'Actuonix')):
        return dict(
            vendor_part={
                'CS-42S': '17HS19-2004-ME1K',
                'CS-42P': '17HS08-1004-ME1K',
                'CS-20H': 'NEMA 8 hollow shaft',
                'CS-57S': '23HS30-5004-ME1K',
                'CS-42': 'Leadshine 42CME06, or 42CME08 with brake',
                'CS-57': '57 mm closed-loop step motor 2 Nm, 1000 lines, 8 mm shaft',
            }.get(ax[0]['motor'], ax[0]['motor']),
            maker=(
                'Leadshine or StepperOnline'
                if ax[0]['motor'].startswith('CS-')
                else 'StepperOnline' if ax[0]['motor'].startswith('A6-') else 'Actuonix'
            ),
            also='guide, screw, belt or gearbox: see Parts/mechanics.csv' if ax[0]['motor'].startswith('AM8') else '',
        )
    x = next((CHOICE[m, n] for n in (name, *more) if (m, n) in CHOICE), None)
    if m == 'FRAME' and name.startswith('Walkway panel'):
        return dict(
            vendor_part='240235BP305 cut to size',
            maker='F H Brundle',
            also='4x 2400600 flooring clip with M8 screw',
            fit='30 mm deep, bars along the long side of the room',
            note='Cut ends banded. 1,194 mm clear span at most; the table of the maker allows 1,575 mm at 5 kN/m2.',
        )
    if not x and name in slidein.bought(m):
        return dict(
            vendor_part=WORD['stage'],
            fit='stands in a unit of our own',
            note='Ordered with that unit: Units/feeds_small.csv',
        )
    if not x and name in slidein.replaced(m):  # a mechanism of our own stands there
        return dict(
            vendor_part='MADE HERE', maker='made here', also='drawings and parts: Units/units.pdf, Units/feeds.csv'
        )
    if not x:
        return dict(vendor_part='OPEN')
    return dict(
        vendor_part=x['part_number'] + (f" x{x['quantity']}" if x['quantity'] not in ('1', '') else '')
        or WORD.get(x['how'], 'OPEN'),
        maker=x['maker'],
        also=x['also'],
        fit=x['result'],
        note=x['note'],
    )


def wcsv(p, rows, head=None):
    head = head or list(rows[0]) if rows else head or ['none']
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, head, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def spacers(m, r):
    """The spacers that are really needed: a joint that turned out to slide has none, and where a bracket of Stages/ stands in the gap, the bracket carries."""
    P, J, out = r['parts'], {j['key']: j for j in r['joints']}, []
    B = [
        q for no, s in SHAPES.items() if BRACKET[no] == m for q in s['add']
    ]  # all machines are drawn in one place: only those of this machine count
    for s in r['spacers']:
        j = J.get(s['key'])
        if not j or j['joint']['type'] not in ('screw', 'bond'):
            continue
        a, b = P[j['a']], P[j['b']]
        lo, hi = [max(u, v) for u, v in zip(a.lo, b.lo)], [min(u, v) for u, v in zip(a.hi, b.hi)]
        k = 'xyz'.index(s['axis']) if isinstance(s['axis'], str) else s['axis']
        lo[k], hi[k] = sorted((lo[k], hi[k]))  # the gap between both
        size = [h - l for l, h in zip(lo, hi)]
        part = lambda q: math.prod(max(0, min(h, q[i + 3]) - max(l, q[i])) for i, (l, h) in enumerate(zip(lo, hi)))
        if max(map(part, B)) < 0.01 * math.prod(size):  # both cannot be in one place
            out.append(s)
    return out


def spacer(P, r, s, name):
    """A spacer as a part of its own: the gap between both parts, with the hole for the screw where it really goes through."""
    j = next(q for q in r['joints'] if q['key'] == s['key'])
    a, b = P[j['a']], P[j['b']]
    k = 'xyz'.index(s['axis']) if isinstance(s['axis'], str) else s['axis']
    lo, hi = [max(u, v) for u, v in zip(a.lo, b.lo)], [min(u, v) for u, v in zip(a.hi, b.hi)]
    lo[k], hi[k] = sorted((lo[k], hi[k]))
    size = [h - l for l, h in zip(lo, hi)]
    holes = []
    for h in {
        tuple(round(v, 3) for i, v in enumerate(q['p']) if i != k): q
        for p in (a, b)
        for q in p.holes
        if q['key'] == s['key']
    }.values():
        p = list(h['p'])
        p[k] = lo[k]
        holes.append(
            dict(
                key=s['key'],
                kind='clearance',
                M=h['M'],
                d=SCREW[h['M']][1],
                p=p,
                k=k,
                s=1,
                depth=size[k],
                through=True,
                style='',
            )
        )
    return types.SimpleNamespace(
        name=name,
        shape='box',
        ax=-1,
        lo=lo,
        hi=hi,
        size=size,
        c=[(u + v) / 2 for u, v in zip(lo, hi)],
        bore=0,
        holes=holes,
        spigots=[],
        note=[],
    )


def sheet(pdf, m, no, item, qty):
    """Three-view dimensioned drawing with hole table. First-angle, millimetres."""
    ps = item['parts']
    lo = [min(p.lo[i] for p in ps) for i in range(3)]
    hi = [max(p.hi[i] for p in ps) for i in range(3)]
    sz = [h - l for l, h in zip(lo, hi)]
    fig = plt.figure(figsize=(11.69, 8.27))
    views = [
        (0, 2, 1, 'Front (X-Z)', [0.05, 0.55, 0.4, 0.37]),
        (0, 1, 2, 'Plan (X-Y)', [0.05, 0.12, 0.4, 0.37]),
        (1, 2, 0, 'Side (Y-Z)', [0.49, 0.55, 0.22, 0.37]),
    ]
    H = [(p, h) for p in ps for h in p.holes + p.spigots]
    for a, b, n, t, rect in views:
        ax = fig.add_axes(rect)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title(t, fontsize=7, loc='left')
        for p in ps:
            if p.shape in 'xyz' and p.ax == n and abs(p.size[a] - p.size[b]) < 0.01:
                ax.add_patch(Circle((p.c[a] - lo[a], p.c[b] - lo[b]), p.size[a] / 2, fill=False, lw=1))
            elif p.shape == 'ring' and p.size[n] == min(p.size):
                [
                    ax.add_patch(Circle((p.c[a] - lo[a], p.c[b] - lo[b]), p.size[a] / 2 * k, fill=False, lw=1))
                    for k in (1, 0.62)
                ]
            else:
                ax.add_patch(Rectangle((p.lo[a] - lo[a], p.lo[b] - lo[b]), p.size[a], p.size[b], fill=False, lw=1))
        for i, (p, h) in enumerate(H, 1):
            x, y = h['p'][a] - lo[a], h['p'][b] - lo[b]
            if h['k'] == n:
                ax.add_patch(Circle((x, y), h['d'] / 2, fill=False, lw=0.6, color='tab:red'))
                if h.get('cb'):
                    ax.add_patch(Circle((x, y), h['cb'] / 2, fill=False, lw=0.4, color='tab:red'))
                if len(H) <= 60:
                    ax.annotate(str(i), (x, y), fontsize=5, xytext=(2, 2), textcoords='offset points', color='tab:red')
            else:
                e = h['p'][:]
                e[h['k']] += h['s'] * h['depth'] * (-1 if h['kind'] in ('spigot', 'stud') else 1)
                ax.plot([x, e[a] - lo[a]], [y, e[b] - lo[b]], color='tab:red', lw=0.5, ls=':')
        pad = 0.06 * max(sz[a], sz[b]) + 1
        ax.annotate('', (0, -pad), (sz[a], -pad), arrowprops=dict(arrowstyle='<->', lw=0.5))
        ax.text(sz[a] / 2, -pad, f'{sz[a]:.4g}', fontsize=7, ha='center', va='bottom')
        ax.annotate('', (-pad, 0), (-pad, sz[b]), arrowprops=dict(arrowstyle='<->', lw=0.5))
        ax.text(-pad, sz[b] / 2, f'{sz[b]:.4g}', fontsize=7, rotation=90, ha='right', va='center')
        ax.set_xlim(-3 * pad, sz[a] + pad)
        ax.set_ylim(-3 * pad, sz[b] + pad)
    rows = [('No', 'Face', 'X', 'Y', 'Z', 'Feature')]
    for i, (p, h) in enumerate(H, 1):
        q = [round(v - l, 2) for v, l in zip(h['p'], lo)]
        f = 'xyz'[h['k']].upper() + (
            '-' if (h['s'] > 0) != (h['kind'] in ('spigot', 'stud')) else '+'
        )  # a spigot stands out of its face, a hole goes into it
        if h['kind'] == 'tapped':
            t = f"M{h['M']}-6H x {h['thread']:.3g}, drill {h['d']} x {h['depth']:.3g}" + (
                ' thru' if h['through'] else ''
            )
        elif h['kind'] == 'reamed':
            t = f"ream {h['d']:.4g} H7 x {h['depth']:.3g}" + (' thru' if h['through'] else '')
        elif h['kind'] == 'bearing bore':
            t = f"bore {h['d']} N7 x {h['depth']:.3g} for bearing"
        elif h['kind'] == 'spigot':
            code, glue, rod = h['end']
            t = f"SPIGOT dia {h['d']:.4g} {code} x {h['depth']:.3g} long, " + (
                'the rod as it comes' if rod else 'turned on this end'
            )
            t += (
                ', held by retaining compound'
                if glue
                else ', pressed in dry' if code == 'p6' else ', for a ball bearing'
            )
        elif h['kind'] == 'stud':
            t = f"M{h['M']} stud x {h['depth']:.3g}"
        elif h.get('style', '').startswith('G'):
            t = f"{h['style']} x {h['thread']:.3g}, drill {h['d']} x {h['depth']:.3g}"
        else:
            t = (
                f"dia {h['d']} "
                + ('thru' if h.get('through', True) else f"x {h['depth']:.3g}")
                + (
                    f", cbore {h['cb']} x {h['cbd']:.3g}"
                    if h.get('style') == 'counterbore'
                    else f", csk 90 to {h['cb']:.3g}" if h.get('style') == 'countersunk' else ''
                )
            )
        rows.append((i, f, *q, t))
    if len(rows) <= 45:
        for r, row in enumerate(rows):
            fig.text(0.73, 0.93 - r * 0.0185, '  '.join(str(v) for v in row), fontsize=5, family='monospace')
    else:
        fig.text(0.73, 0.93, f'{len(H)} holes: see table on the next page', fontsize=7)
    p = ps[0]
    al = item.get('same', [])
    disc = [q for q in ps if q.shape in 'xyz' and len({round(v, 2) for i, v in enumerate(q.size) if i != q.ax}) > 1]
    say = []
    if disc:
        say.append(
            f'Round disc: turn the outside to dia {max(v for i, v in enumerate(sz) if i != disc[0].ax):.4g}, the lines show the square opening'
        )
    if any(q.shape in ('x', 'y', 'z', 'ring') for q in ps) and any(q.shape == 'box' for q in ps):
        say.append('Flats that touch a round body run on into it')
    if len(ps) > 1:
        say += [
            f'Ring, bore {q.bore:.4g} through {q.name[:24]}, middle at {q.c[0] - lo[0]:.4g}, {q.c[1] - lo[1]:.4g}, {q.c[2] - lo[2]:.4g}'
            for q in ps
            if q.shape == 'ring'
        ]
    for q, v in enumerate(say):
        fig.text(0.73, 0.05 - q * 0.015, v, fontsize=6)
    for q in range(0, len(al), 24):
        fig.text(
            0.49, 0.455 - q / 24 * 0.009, ('Also for items ' if not q else '') + ' '.join(al[q : q + 24]), fontsize=5
        )
    fig.text(0.49, 0.47, f"{m} / {item['no']}  {item['name'][:60]}", fontsize=10, weight='bold')
    fig.text(
        0.49,
        0.13,
        '\n'.join(
            [
                f'Material {item["grade"]}',
                f'Quantity per machine {qty}',
                'Finish ' + item['finish'],
                'General tolerance ISO 2768-mK',
                'Hole position dia 0.2 to datum corner (0,0,0)',
                'Mating faces flat within 0.05, Ra 3.2',
                'Dowels H7, reamed at assembly',
                'Remove burrs, break edges 0.2 to 0.5, general notes on the last page',
                'Coordinates from the lower left front corner',
                'Issue A, checked by calculation only',
                'This sheet governs for size, depth, fit, thread and finish,',
                'the STEP model of this part for the shape (src/partmodels.py)',
                'NOT RELEASED until signed by a competent person',
            ]
            + [n[:80] for n in p.note]
            + textwrap.wrap(item.get('marks', ''), 80)
        ),
        fontsize=6.5,
        va='bottom',
    )
    if len(ps) > 1:
        fig.text(
            0.49,
            0.44 - len(al) // 24 * 0.009,
            (
                'Welded, route and seams on its sheet in Parts/weldments.pdf. No hole before the welding. Finished extent of each piece:'
                if (m, item['no']) in WELDED
                else 'Machined from one piece. Extent of each feature from the datum corner:'
            ),
            fontsize=6,
        )
        for q, p in enumerate(ps[:26]):
            fig.text(
                0.49,
                0.425 - q * 0.0108,
                f"{p.name[:26]:26} X {p.lo[0] - lo[0]:.4g} to {p.hi[0] - lo[0]:.4g}   Y {p.lo[1] - lo[1]:.4g} to {p.hi[1] - lo[1]:.4g}   Z {p.lo[2] - lo[2]:.4g} to {p.hi[2] - lo[2]:.4g}"
                + (' round' if p.shape in 'xyz' else f' ring, bore {p.bore:.4g}' if p.shape == 'ring' else ''),
                fontsize=4.4,
                family='monospace',
            )
    elif ps[0].shape == 'ring':
        fig.text(0.49, 0.44, f'Ring, bore {ps[0].bore:.4g}', fontsize=7)
    pdf.savefig(fig)
    plt.close(fig)
    if len(rows) > 45:
        for q in range(0, len(rows) - 1, 150):
            fig = plt.figure(figsize=(11.69, 8.27))
            fig.text(0.04, 0.96, f"{m} / {item['no']}  {item['name'][:60]}: hole table", fontsize=10, weight='bold')
            for r, row in enumerate(rows[1:][q : q + 150]):
                fig.text(
                    0.04 + 0.32 * (r // 50),
                    0.925 - (r % 50) * 0.0178,
                    '  '.join(str(v) for v in row),
                    fontsize=4.8,
                    family='monospace',
                )
            pdf.savefig(fig)
            plt.close(fig)


def taken(m, r, old):
    """Joints of a drawn part whose screws now go into the bracket that stands in its place: {joint: bracket}. The bracket has other metal under the head than the drawn part,
    so the screw may need another length, and holds less or more."""
    out = {}
    for j in r['joints']:
        q = j['joint']
        if not {j['a'], j['b']} & old or q['type'] != 'screw':
            continue
        o, k = q['o'], q['axis']
        own = r['parts'][q['head'] if q['thread'] in old else q['thread']]
        mine = next((h for h in own.holes if h['key'] == j['key']), None)
        if not mine:
            continue
        face = mine['p'][k] + (
            mine['s'] * mine['depth'] if mine['kind'] == 'clearance' else 0
        )  # where the two parts meet
        hit = {}
        for pt in q['pts']:
            c = [0.0] * 3
            c[o[0]], c[o[1]], c[k] = *pt, face
            to = bodies.HIDDEN.get((m, *(round(float(v), 2) for v in c)), c)
            if to is None:  # nobody can reach this one: no hole for it
                own.holes = [
                    h for h in own.holes if h['key'] != j['key'] or max(abs(h['p'][i] - c[i]) for i in o) > 0.01
                ]
                continue
            for h in own.holes:
                if h['key'] == j['key'] and max(abs(h['p'][i] - c[i]) for i in o) <= 0.01:
                    h['p'] = [to[i] if i in o else h['p'][i] for i in range(3)]
            pt = to[o[0]], to[o[1]]
            h = next(
                (
                    h
                    for h in PLAN.get(m, ())
                    if h[3] == k
                    and abs(h[2][k] - face) < 0.3
                    and abs(h[2][o[0]] - pt[0]) < 0.3
                    and abs(h[2][o[1]] - pt[1]) < 0.3
                ),
                None,
            )
            if h:
                hit[tuple(pt)] = h
        if not hit:
            continue
        no = {h[0] for h in hit.values()}
        assert len(no) == 1 and {h[5] for h in hit.values()} == {q['M']}, (
            j['key'],
            no,
            'one bracket and one thread for a joint',
        )
        out[j['key']] = no.pop()
        left = sum(
            p is None
            and n[0] == m
            and abs(n[1 + k] - face) < 0.01
            and any(abs(n[1 + o[0]] - x) + abs(n[1 + o[1]] - y) < 0.02 for x, y in q['pts'])
            for n, p in bodies.HIDDEN.items()
        )
        assert len(hit) + left == q['n'], (j['key'], 'the bracket takes all screws of the joint or none')
        was = q['n'] * q['Fv']
        q['pts'], q['n'] = list(hit), len(hit)
        away = r['parts'][q['head'] if q['head'] in old else q['thread']]
        away.holes = [h for h in away.holes if h['key'] != j['key']]  # that part does not exist
        _, _, p, _, into, M, deep, under = next(iter(hit.values()))
        if q['head'] in old:
            tap = next(h for h in own.holes if h['key'] == j['key'])
            room = tap.get('thread') or tap['depth']
            L = q['L'] if q['L'] - under <= room + 0.01 else max(v for v in LENGTHS if v - under <= room + 0.01)
            strip = SHEAR[own.mat] * math.pi * M * (L - under) * 0.5
            As = {2: 2.07, 2.5: 3.39, 3: 5.03, 4: 8.78, 5: 14.2, 6: 20.1}[M]
            q.update(
                L=L,
                Fv=round(min(0.6 * 450 * As, strip / SF_THREAD)),
                face=p[k] + into * under,
                dir=into,
                style='counterbore',
            )
        else:
            q['Fv'] = min(q['Fv'], round(SHEAR['aluminium'] * math.pi * M * deep * 0.5 / SF_THREAD))
        if not q.get('dowel'):
            q['SF'] *= q['n'] * q['Fv'] / was
            if (
                q['n'] * MU * q['Fv'] < SF_SLIP * j['load']
            ):  # two dowels carry the shear, by the same rule as in finalise.py
                D = min(8, max(4, M))
                q['dowel'] = D
                q['SF'] = 2 * min(0.6 * 600 * math.pi * D * D / 4, 160 * D * min(1.5 * D, 8.0)) / j['load']
                assert q['SF'] >= SF_SLIP, j['key']
    return out


def make(args, r=None, d=None):
    r = r or solve(args)
    m = r['module']
    P = r['parts']
    gone = (
        slidein.holes(m, P, [dict(key=j['key'], names=(P[j['a']].name, P[j['b']].name)) for j in r['joints']])
        if m != 'FRAME'
        else {}
    )
    for j in r['joints']:  # drawn as fixed, moves in the real mechanism
        if j['key'] in gone:
            j['joint'] = dict(type='plain slide', n=0, SF=9, fit=gone[j['key']])
            [
                setattr(p, 'holes', [h for h in p.holes if h['key'] != j['key']]) for p in P.values()
            ]  # and its stud or screw holes
    for p in P.values():
        p.holes[:] = [h for h in p.holes if h['key'] not in gone]
    d = d or OUT / m
    d.mkdir(parents=True, exist_ok=True)
    par = {i: i for i in P}

    def f(i):
        while par[i] != i:
            i = par[i]
        return i

    for j in r['joints']:
        j.setdefault('joint', dict(type='rests', n=0))
    for j in r['joints']:
        if (j['joint']['type'] == 'one piece' or j['joint']['type'] == 'workpiece' and m == 'H-Form-press') and f(
            j['a']
        ) != f(j['b']):
            par[f(j['b'])] = f(j['a'])
    solid = {i: f(i) for i in P}
    (
        [
            solid.update({i: solid[a]})
            for l in SRC[m]['links']
            if l['kind'] == 'same unit'
            for a, b in [l['parts']]
            if a in P and b in P and P[a].mat == P[b].mat
            for i in P
            if solid[i] == solid[b]
        ]
        if m in SRC
        else None
    )  # what is really one piece
    for u, v in r['units'].items():
        for i in v[1:]:
            if f(v[0]) != f(i):
                par[f(i)] = f(v[0])
    items = collections.OrderedDict()
    for i, p in P.items():
        items.setdefault((f(i), solid[i]) if p.mat == 'steel' and made_here(m, p.name) else f(i), []).append(p)
    I = []
    owner = {}
    away = slidein.replaced(m)
    # The drawn drives are only stand-ins: a real one has taken their place, and brackets hold it. Some brackets use the screws that were planned for the stand-in:
    # these joints get the number of the bracket. The others stay in the lists, because the order of assembly is proved with them, but they get the mark yes,
    # and nobody drills or buys anything for them. data/drawn_holes keeps their holes, because joins.py and holders.py look for free patterns there
    old = REAL.get(m, set())
    by_bracket = taken(m, r, old)
    gone = {j['key'] for j in r['joints'] if {j['a'], j['b']} & old and j['key'] not in by_bracket}
    drawn = [(p, h) for p in P.values() for h in p.holes + p.spigots if h['key'] in gone]
    for p in P.values():
        p.holes = [h for h in p.holes if h['key'] not in gone]
        p.spigots = [h for h in p.spigots if h['key'] not in gone]
    for j in r['joints']:  # which fit an end gets, and what holds it
        q = j['joint']
        for h in (h for i in (j['a'], j['b']) for h in P[i].spigots if h['key'] == j['key']):
            pin, host = P[q['pin']], P[q['host']]
            h['end'] = turnedends.rule(
                q['type'], grade(host) if host.mat != 'bought' else '', h['d'], pin.size, grade(pin)
            )
    load = collections.Counter()
    for j in r['joints']:
        load[j['a']] = max(load[j['a']], j['load'])
        load[j['b']] = max(load[j['b']], j['load'])
    for n, ps in enumerate(items.values(), 1):
        big = max(ps, key=lambda p: p.kg)
        buy = big.mat in ('bought', 'pcb')
        lo = [min(p.lo[i] for p in ps) for i in range(3)]
        hi = [max(p.hi[i] for p in ps) for i in range(3)]
        ends = 0  # kg of turned ends that stand out of the body: the stock has to be that much longer
        for h in (h for p in ps for h in p.spigots):
            k_, e = h['k'], h['p'][h['k']] + h['s'] * h['depth']
            out_ = max(lo[k_] - e, e - hi[k_], 0)
            ends += math.pi / 4 * h['d'] ** 2 * out_ * RHO.get(big.mat, 0) * 1e-6
            lo[k_], hi[k_] = min(lo[k_], e), max(hi[k_], e)
        loose = big.id in r['loose']
        k = (
            'loose tool or test piece'
            if loose
            else (
                'mechanical'
                if m == 'FRAME' or not buy
                else next(
                    (
                        v
                        for v in (role(m, re.sub(r' wall ?\d', '', p.name)) for p in sorted(ps, key=lambda p: -p.kg))
                        if v != 'mechanical'
                    ),
                    'mechanical',
                )
            )
        )
        it = dict(
            no=f'{n:03d}',
            name=re.sub(r' wall ?\d', '', big.name),
            ids=' '.join(p.id for p in ps),
            parts=ps,
            make='BUY' if buy else 'MAKE',
            grade=('' if big.family == 'slide plate' else big.family) or grade(big),
            size='x'.join(f'{h - l:.4g}' for l, h in zip(lo, hi)),
            kg=round(sum(p.kg - CARRIED.get((m, p.name), 0) for p in ps) + ends, 4),
            finish='none',
            role=k,
            load=round(max(load[p.id] for p in ps), 1),
            holes=sum(len(p.holes) for p in ps),
            op='assembly' if big.mat == 'pcb' else '',
        )
        if not buy and m != 'FRAME' and any(p.name in away or slidein.bare(p.name) in away for p in ps):
            assert all(p.name in away or slidein.bare(p.name) in away for p in ps), (
                m,
                'one piece with a part that a unit replaces',
                [p.name for p in ps],
            )
            it.update(make='UNIT', finish='', name=it['name'] + ' (drawn in Units/)')
        if m == 'N16' and it['name'] == 'Foil':  # src/stencil.py draws it with its folded ends and openings
            it.update(name='Foil (drawn in Stencils/)', size='330.5x240x0.12', finish='none')
        for p in ps:
            owner[p.id] = it
        I.append(it)
    touch = [j for j in r['joints'] if j['joint']['type'] in finish.TOUCH] + [
        q for q in r['freed'] if q['why'] in finish.TOUCH
    ]
    slide = {owner[j[k]]['no'] for j in touch if m != 'FRAME' for k in 'ab'}
    for it in I:
        if it['make'] == 'MAKE' and it['name'] != 'Floor slab':
            it['finish'] = finish.of(it['grade'], it['no'] in slide)
            it['marks'] = MARKS.get(f"{m}_{it['no']}", '')
    extra = []
    # only between two parts that a screw of this machine still pulls together
    gaps = [s for s in spacers(m, r) if s['key'] not in gone and s['key'] not in slidein.DROP]
    for n, s in enumerate(gaps, 1):
        extra.append(
            dict(
                no=f'S{n:02d}',
                name='Spacer ' + s['key'],
                ids='',
                make='MAKE',
                grade=GRADE.get(s['material'], s['material']),
                size='x'.join(f'{v:.4g}' for v in spacer(P, r, s, '').size),
                kg=round(math.prod(s['size']) * 2.7e-6, 4),
                finish=finish.of(GRADE.get(s['material'], s['material'])),
                role='spacer',
                load='',
                holes=1,
            )
        )
    fields = ['no', 'name', 'ids', 'make', 'grade', 'size', 'kg', 'finish', 'role', 'load', 'holes']
    wcsv(d / 'parts.csv', [{k: x.get(k, '') for k in fields} for x in I + extra])
    hole = lambda p, h: dict(
        item=owner[p.id]['no'],
        joint=h['key'],
        part=p.id,
        name=p.name,
        x=round(h['p'][0], 3),
        y=round(h['p'][1], 3),
        z=round(h['p'][2], 3),
        axis='xyz'[h['k']],
        into=h['s'] if h['kind'] not in ('spigot', 'stud') else h['s'],
        dia=h['d'],
        depth=round(h['depth'], 3),
        kind=h['kind'],
        M=h['M'],
        style=h.get('style', ''),
        cbore=h.get('cb', 0),
        cbore_depth=round(h.get('cbd', 0), 3),
        thread=round(h.get('thread', 0), 2),
    )
    cols = [
        'item',
        'joint',
        'part',
        'name',
        'x',
        'y',
        'z',
        'axis',
        'into',
        'dia',
        'depth',
        'kind',
        'M',
        'style',
        'cbore',
        'cbore_depth',
        'thread',
    ]
    wcsv(d / 'holes.csv', [hole(p, h) for p in P.values() for h in p.holes + p.spigots], cols)
    if m != 'FRAME' and d == OUT / m:
        (HERE / 'data/drawn_holes').mkdir(exist_ok=True)
        wcsv(HERE / f'data/drawn_holes/{m}.csv', [hole(p, h) for p, h in drawn], cols)
    mark = lambda j: {} if m == 'FRAME' else dict(replaced=by_bracket.get(j['key'], 'yes' if j['key'] in gone else ''))
    scr = []
    for j in r['joints']:
        q = j['joint']
        if q['type'] != 'screw':
            continue
        for x, y in q['pts']:
            c = [0, 0, 0]
            c[q['o'][0]], c[q['o'][1]] = x, y
            c[q['axis']] = q['face']
            scr.append(
                dict(
                    joint=j['key'],
                    head_item=owner[q['head']]['no'],
                    head_part=q['head'],
                    thread_item=owner[q['thread']]['no'],
                    thread_part=q['thread'],
                    x=round(c[0], 3),
                    y=round(c[1], 3),
                    z=round(c[2], 3),
                    axis='xyz'[q['axis']],
                    driver_side=q['dir'],
                    M=q['M'],
                    L=q['L'],
                    head_dia=q['headd'],
                    style=q['style'],
                    slides=' '.join(sorted(P[q['head']].slides)),
                    **mark(j),
                )
            )
    wcsv(d / 'screws.csv', scr)
    wcsv(
        d / 'joints.csv',
        [
            dict(
                key=j['key'],
                a=owner[j['a']]['no'],
                b=owner[j['b']]['no'],
                part_a=j['a'],
                part_b=j['b'],
                name_a=P[j['a']].name,
                name_b=P[j['b']].name,
                type=j['joint']['type'],
                screw=f"M{j['joint']['M']}x{j['joint']['L']}" if 'M' in j['joint'] else '',
                n=j['joint']['n'],
                style=j['joint'].get('style', ''),
                dowels=f"2x{j['joint']['dowel']}" if j['joint'].get('dowel') else '',
                torque_Nm=tight(j['joint']) if 'M' in j['joint'] else '',
                clamp_N=j['joint'].get('Fv', ''),
                static_N=j['reaction_N'],
                design_N=round(j['load'], 1),
                SF=round(j['joint'].get('SF', 0), 2) or '',
                fit=j['joint'].get('fit', ''),
                **mark(j),
            )
            for j in r['joints']
        ]
        + [
            dict(
                key=f'free-{n}',
                a=owner[q['a']]['no'],
                b=owner[q['b']]['no'],
                part_a=q['a'],
                part_b=q['b'],
                name_a=P[q['a']].name,
                name_b=P[q['b']].name,
                type=q['why'],
            )
            for n, q in enumerate(r['freed'])
        ],
        [
            'key',
            'a',
            'b',
            'part_a',
            'part_b',
            'name_a',
            'name_b',
            'type',
            'screw',
            'n',
            'style',
            'dowels',
            'torque_Nm',
            'clamp_N',
            'static_N',
            'design_N',
            'SF',
            'fit',
            'replaced',
        ],
    )
    seq = []
    T = 0
    uname = {u: owner[u]['no'] + ' ' + owner[u]['name'] if u in owner else P[u].name for u in r['units']}
    seq.append(
        dict(
            step=0,
            fit=uname[r['root']],
            units=1,
            members=' '.join(r['units'][r['root']]),
            route='',
            path='place on levelled granite, datum corner to stops',
            joints='',
            minutes=5,
        )
    )
    begun = set()
    for n, (u, sub, path, js, ch) in enumerate(reversed(r['steps']), 1):
        if path is None:
            # a group that no joint ties to the machine comes twice: when it is begun and when it is ready
            ready = u in begun
            begun.add(u)
            track = P[u].group == 'fixed'  # the rails in the floor, on which a whole machine drives
            seq.append(
                dict(
                    step=n,
                    fit=uname[u]
                    + (
                        ' (start a bench sub-assembly)'
                        if not ready
                        else ' (floor track, ready)' if track else ' (work piece, ready)'
                    ),
                    units=1,
                    members=' '.join(r['units'][u]),
                    route='',
                    path=(
                        'place in bench vice or on datum plate'
                        if not ready
                        else (
                            'bolt it to the floor, the machine drives on it'
                            if track
                            else 'put it aside: it goes into the machine when the machine runs, after its last screw'
                        )
                    ),
                    joints='',
                    minutes=0 if ready else 2,
                )
            )
            T += 0 if ready else 2
            continue
        kg = sum(P[i].kg for x in sub for i in r['units'][x])
        real = [(j, q) for j, q in ch if q['type'] not in ('one piece',)]
        mn = (
            0
            if not real and len(sub) == 1
            else (1 if kg < 5 else 3 if kg < 20 else 10)
            + sum(
                (
                    (0 if j_['key'] in gone else 0.35 * q['n'] * (1.5 if q['M'] < 3 else 1))
                    if q['type'] == 'screw'
                    else (
                        4 * q['n']
                        if q['type'] == 'grating clip'
                        else (
                            4
                            if q['type']
                            in (
                                'ball bearing',
                                'shaft fit',
                                'press spigot',
                                'clevis pin',
                                'soldered',
                                'keyed shaft end',
                                'bond',
                            )
                            else 0 if q['type'] in ('contact land', 'rests', 'one piece', 'workpiece') else 2
                        )
                    )
                )
                for j_, q in ch
            )
            + sum(3 for _, q in ch if q.get('dowel'))
            + (8 if any(P[i].family == 'linear guide' for x in sub for i in r['units'][x]) else 0)
        )
        T += mn
        seq.append(
            dict(
                step=n,
                fit=uname[u] + (f' (sub-assembly of {len(sub)})' if len(sub) > 1 else ''),
                units=len(sub),
                members=' '.join(i for x in sorted(sub) for i in r['units'][x]),
                route=json.dumps(path),
                path=(
                    ' then '.join(
                        f"{'-' if s > 0 else '+'}{'xyz'[k]}" + (f' last {dd} mm' if dd else '')
                        for k, s, dd in reversed(path)
                    )
                    if real or len(sub) > 1
                    else 'integral, no fitting'
                ),
                joints='; '.join(
                    j['key']
                    + ':'
                    + q['type']
                    + (f" {q['n']}xM{q['M']}x{q['L']} {tight(q)} Nm" if 'M' in q else '')
                    + (' (gone, see brackets.csv)' if j['key'] in gone else '')
                    for j, q in ch
                ),
                minutes=round(mn, 1),
            )
        )
    wcsv(d / 'sequence.csv', seq)
    io = []
    for x in I:
        if x['make'] != 'BUY':
            continue
        ax = [a for a in AX[m] if x['role'] == 'axis ' + a['axis']]
        c = 'motor' if ax else x['role'] if x['role'] in CLASS else 'none'
        io.append(
            dict(
                item=x['no'],
                name=x['name'],
                role=x['role'],
                needs=(ax[0]['motor'] + ', ' + ax[0]['gearing']).strip(', ') if ax else CLASS[c][11],
                envelope=x['size'],
                mount_load_N=x['load'],
                **part(m, x['name'], ax, [re.sub(r' wall ?\d', '', p.name) for p in x['parts']]),
            )
        )
    wcsv(
        d / 'purchased.csv',
        io,
        ['item', 'name', 'role', 'needs', 'envelope', 'mount_load_N', 'vendor_part', 'maker', 'also', 'fit', 'note'],
    )
    if (d / 'io.csv').exists():
        (d / 'io.csv').unlink()  # written by the earlier issue of this script
    if AX[m]:
        wcsv(d / 'axes.csv', AX[m])
    if not DRAW:
        return summary(r, m, P, d, I, extra, io, T, gone, len(gaps))
    with PdfPages(d / 'drawings.pdf', metadata={'CreationDate': None, 'Title': m}) as pdf:
        light = (
            {q['no'] for q in csv.DictReader(open(HERE / 'Frame/light.csv', encoding='utf-8'))}
            if m == 'FRAME' and (HERE / 'Frame/light.csv').exists()
            else set()
        )
        same = collections.OrderedDict()  # identical parts share one drawing
        for x in I:
            if x['make'] != 'MAKE' or x['name'] == 'Floor slab' or m == 'FRAME' and x['no'] in light:
                continue  # these have a lighter shape and their own sheets: light_drawings.pdf
            lo = [min(p.lo[i] for p in x['parts']) for i in range(3)]
            sig = (
                x['grade'],
                x['finish'],
                x['marks'],
                tuple(
                    sorted(
                        (p.shape, *[round(v, 2) for v in p.size], *[round(a - b, 2) for a, b in zip(p.c, lo)])
                        for p in x['parts']
                    )
                ),
                tuple(
                    sorted(
                        (
                            h['kind'],
                            h['k'],
                            h['s'],
                            h['d'],
                            round(h['depth'], 2),
                            *[round(a - b, 2) for a, b in zip(h['p'], lo)],
                        )
                        for p in x['parts']
                        for h in p.holes
                    )
                ),
            )
            same.setdefault(sig, []).append(x)
        for v in same.values():
            sheet(pdf, m, v[0]['no'], dict(v[0], same=[x['no'] for x in v[1:]]), len(v))
        for s, x in zip(gaps, extra):
            sheet(pdf, m, x['no'], x | dict(parts=[spacer(P, r, s, x['name'])]), 1)
        finish.figure(pdf)
    return summary(r, m, P, d, I, extra, io, T, gone, len(gaps))


def summary(r, m, P, d, I, extra, io, T, gone, spacers):
    real = [j for j in r['joints'] if j['key'] not in gone]
    c = collections.Counter(j['joint']['type'] for j in real)
    sf = [j['joint']['SF'] for j in real if j['joint'].get('SF') and j['joint']['type'] == 'screw']
    W = [
        x
        for n in ([''] if m != 'N02' else ['_A', '_B', '_C', '_D'])
        for x in (rd(d / f'wires{n}.csv') if (d / f'wires{n}.csv').exists() else [])
    ]
    share = 32 if m == 'N02' else 1
    nt = len({(x['terminal'], x['slot']) for x in W})
    wire = (
        sum(6 + 0.8 * int(x['cores']) for x in W) + (40 * (4 if m == 'N02' else 1) + 2 * nt if W else 0)
    ) / share  # minutes: run and mark a cable, terminate both ends, prove it
    added = sum(x['make'] == 'MAKE' and any(i[0] in 'AKI' and not i.isdigit() for i in x['ids'].split()) for x in I)
    hrs = T / 60 + wire / 60
    H_ = [h for p in P.values() for h in p.holes]
    ax = [a for a in AX[m] if a['type'] not in ('passive', 'hand')]
    row = dict(
        module=m,
        study_parts=len(P),
        loose_parts=len(r['loose']),
        items=len(I) + len(extra),
        make=sum(x['make'] == 'MAKE' for x in I + extra),
        buy=sum(x['make'] == 'BUY' for x in I),
        drawings=sum(x['make'] == 'MAKE' for x in I),
        screw_joints=c['screw'],
        screws=sum(j['joint'].get('n', 0) for j in real if j['joint']['type'] == 'screw'),
        tapped=sum(h['kind'] == 'tapped' for h in H_),
        clearance=sum(h['kind'] == 'clearance' for h in H_),
        reamed=sum(h['kind'] in ('reamed', 'bearing bore') for h in H_),
        spigots=sum(len(p.spigots) for p in P.values()),
        one_piece=c['one piece'],
        bonds=c['bond'],
        added_parts=added,
        spacers=spacers,
        min_screw_SF=round(min(sf), 2),
        steps=len(r['steps']),
        unplaced=len(r['open']),
        axes=len(ax),
        motors=sum(int(a['motors']) for a in ax),
        wires=round(len(W) / share, 1),
        mech_h=round(T / 60, 2),
        wire_h=round(wire / 60, 2),
        assembly_h=round(hrs, 2),
        kg=round(sum(p.kg for p in P.values()), 2),
    )
    note = (
        [
            f'# {m}: Build32 detail',
            '',
            f"Digital detail is complete: {row['items']} items ({row['make']} made, {row['buy']} bought), {row['screw_joints']} screwed joints, lowest screw safety factor {row['min_screw_SF']}, {row['steps']} assembly steps with clear insertion. **Not released for manufacture or operation.**",
            '',
            '[Parts](parts.csv) · [Hole table](holes.csv) · [Screws](screws.csv) · [Joints and torque](joints.csv) · [Assembly sequence](sequence.csv) · [Purchased items](purchased.csv) · [Drawings](drawings.pdf)'
            + (
                ''
                if m == 'FRAME'
                else ' · [Axes and motors](axes.csv) · [Recorded moves](moves.csv) · '
                + (
                    '[Schematic](schematic.pdf) · [Wires](wires.csv) · [Terminals](terminals.csv)'
                    if m != 'N02'
                    else 'schematic_A to D.pdf, wires_A to D.csv, terminals_A to D.csv: one control rail serves eight locks'
                )
            ),
            '',
            '## Decisions',
            '',
        ]
        + [f'- {x}' for x in dict.fromkeys(r['log'])]
        + (
            [
                f"- {len(r['joints']) - len(real)} joints belong to drawn drives. Real drives on brackets have taken their place. They have a mark in the lists, their holes are not drilled and their screws are not bought."
            ]
            if len(real) < len(r['joints'])
            else []
        )
        + (
            [
                f"- {len(r['loose'])} parts are the work, a sample or a loose tool. They rest in the machine and are not fastened to it."
            ]
            if r['loose']
            else []
        )
        + (
            [f"- {c['one piece']} joints between touching parts of the same material become single machined pieces."]
            if c['one piece']
            else []
        )
        + [
            '',
            '## Still needs physical or vendor evidence',
            '',
            f"- {sum(x['vendor_part'] == 'OPEN' for x in io)} purchased items have a specification but no vendor part number. Their real mounting holes must replace the assumed pattern.",
            '- Motion, stiffness, EMC, guarding and emergency stop need tests on the built machine.',
            '- A competent person must sign the drawings and the machine risk assessment.',
        ]
    )
    for u, why in r['open'].items():
        print('   without a joint:', m, '|', ', '.join(P[i].name for i in r['units'][u]), '|', why)
    (d / 'README.md').write_text('\n'.join(note) + '\n', encoding='utf-8', newline='\n')
    return row


if __name__ == '__main__':
    import time

    t = time.time()
    g, force, proc = load_inputs()
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 10))) as ex:
        rows = list(ex.map(make, [(n, g[n], force, proc) for n in g]))
    wcsv(HERE / 'data/machines.csv', rows)
    s = collections.Counter()
    for r in rows:
        for k, v in r.items():
            if k != 'module':
                s[k] += v
    print({k: round(v, 1) for k, v in s.items()})
    print('min SF', min(r['min_screw_SF'] for r in rows), 'unplaced', s['unplaced'], round(time.time() - t, 1), 's')
