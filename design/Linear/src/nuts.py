"""The nut of our own ground screws, where the screw runs in a bracket of a machine: a housing of aluminium with the flange of the ball nut whose place it takes, and plastic cast round the screw inside it.

python design/Linear/src/nuts.py [--check | --test]. Writes data/nuts.csv and design/Stages/own_nuts.pdf. Sizes in mm.
The blocks that hold the nuts are in design/Stages/drives.pdf: errors() compares bore, circle and depth of their threads with the nut.
"""

import csv
import io
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
H = Path(__file__).resolve().parents[2]
TABLE, SHEET = H / 'Linear/data/nuts.csv', H / 'Stages/own_nuts.pdf'
LONG, FLANGE = 28.0, 5.5  # the whole nut and its flange. 28: loose_nut_mm of inputs/unit.csv, as the life of the plastic was calculated
STARTS = {2: 1, 5: 2, 10: 4}
# kind: screws, body, flange, circle of the screws, their size, their length, bore for the plastic
KIND = {
    'NA': (('8 x 2',), 16.0, 28.0, 21.4, 3, 10, 12.4),
    'NB': (('8 x 5', '8 x 10'), 18.0, 31.0, 24.4, 3, 10, 13.0),
    'NC': (('10 x 10',), 24.0, 39.5, 32.4, 4, 12, 16.0),
}


def rd(path):
    with open(H / path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def unit():
    return {r['name']: float(r['value']) for r in rd('Linear/inputs/unit.csv')}


def rows():
    """One line for each size of nut, with the screws that the lathe cell grinds for it."""
    own = [r for r in rd('Linear/data/bill.csv') if r['kind'] == 'screw']
    deep = unit()['thread_deep']
    out = []
    for k, (screws, body, flange, circle, M, long, bore) in KIND.items():
        for s in screws:
            d, lead = map(float, s.split(' x '))
            out.append(
                dict(
                    nut=k,
                    screw=s,
                    body_mm=body,
                    flange_mm=flange,
                    flange_thick_mm=FLANGE,
                    long_mm=LONG,
                    circle_mm=circle,
                    holes_mm={3: 3.4, 4: 4.5}[M],
                    screws=f'M{M}x{long}',
                    bore_mm=bore,
                    groove_mm=bore + 2,
                    bar_mm=d,
                    core_mm=round(d - 2 * deep, 2),
                    lead_mm=lead,
                    starts=STARTS[int(lead)],
                    pitch_mm=lead / STARTS[int(lead)],
                    flank_deg=unit()['thread_flank'],
                    pieces_all=sum(r['size'] == s for r in own),
                )
            )
    return out


def errors(R):
    """Every way in which a nut does not fit its block, its screw or its place."""
    bad, N = [], {r['screw']: r for r in R}
    block = {}
    for r in rd('Stages/stageparts.csv'):
        if r['role'] == 'nut':
            v = re.search(r'bore ([\d.]+) mm for the nut.*?(\d) threads M(\d) x (\d+) on a ([\d.]+) mm circle', r['note'])
            block[r['axis'], r['item']] = [float(x) for x in v.groups()] + [max(map(float, r['size'].split('x')))]
    need = {}
    for r in rd('Stages/ball_screws.csv'):
        for u in r['used_for'].split('; '):
            need[tuple(u.split(' ', 1))] = float(r['E_screw_thread'])
    travel = {(r['axis'], r['item']): float(r['stroke'] or 0) for r in rd('data/stages.csv')}
    for r in rd('Linear/data/bill.csv'):
        if r['kind'] != 'screw':
            continue
        k, n = (r['axis'], r['item']), N.get(r['size'])
        at = ' '.join(k)
        if not n:
            bad.append(f"{at}: no nut for a screw {r['size']}")
            continue
        if k not in block:
            bad.append(f'{at}: no block for its nut')
            continue
        bore, _, M, deep, circle, wide = block[k]
        if not 0.1 <= bore - n['body_mm'] <= 0.3:
            bad.append(f"{at}: body {n['body_mm']:g} in a bore of {bore:g}")
        if abs(circle - n['circle_mm']) > 0.05 or n['screws'] != f"M{M:g}x{n['screws'].split('x')[1]}":
            bad.append(f"{at}: {n['screws']} on a circle of {n['circle_mm']:g}, the block has M{M:g} on {circle:g}")
        into = float(n['screws'].split('x')[1]) - n['flange_thick_mm']
        if not 1.2 * M <= into <= deep - 0.5:
            bad.append(f'{at}: the screws go {into:g} into a thread of {deep:g}')
        if n['flange_mm'] > wide + 0.01:
            bad.append(f"{at}: flange {n['flange_mm']:g} on a block of {wide:g}")
        if need[k] - travel[k] < n['long_mm'] + 2:
            bad.append(f'{at}: {need[k] - travel[k]:g} mm of thread are left for the nut')
    for s, n in N.items():
        if n['long_mm'] != unit()['loose_nut_mm']:
            bad.append(f"nut for {s}: {n['long_mm']:g} long, its life was calculated for {unit()['loose_nut_mm']:g}")
        if (n['body_mm'] - n['groove_mm']) / 2 < 0.79:
            bad.append(f'nut for {s}: no wall is left behind the grooves')
        if (n['bore_mm'] - n['bar_mm']) / 2 < 2:
            bad.append(f'nut for {s}: less than 2 mm of plastic')
        if n['circle_mm'] - n['holes_mm'] < n['body_mm'] + 0.5:
            bad.append(f'nut for {s}: the holes cut into the body')
    return bad


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


HOW = """How to make it
1  Turn the body from the sawn block 40 x 40 x 30: bore, body and flange face in one clamping, run-out 0.02. Mill or drill the holes of the flange and the two holes for the casting.
2  Take the grease off the bore and roughen it with paper of grain 120. Wax the screw three times and polish it: no plastic may stick to it.
3  Put the two casting rings on, one over the flange, one over the body. They hold the screw in the middle. Seal their edges with modelling clay.
4  Lay the screw level, one casting hole below, the other above. Press the mix in from below with a syringe until it comes out above without bubbles.
5  Leave it overnight at 20 degrees or more. Then warm it to 50 degrees, turn the nut off and take the rings away. File the two casting holes flush.
6  Oil the screw and turn the nut over the whole thread. It runs by hand everywhere, without a tight place. Play along the screw at most 0.02, measured with a dial gauge.
The mix is an epoxy for casting with powder of PTFE and graphite. Trial P23 decides how much of each, and measures the wear."""


def draw(R):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle, Polygon

    n = next(r for r in R if r['nut'] == 'NB')
    with PdfPages(SHEET, metadata={'CreationDate': None, 'ModDate': None}) as pdf:
        fig = plt.figure(figsize=(16.54, 11.69))
        ax = fig.add_axes([0.03, 0.47, 0.56, 0.42])
        ax.set_aspect('equal')
        ax.axis('off')
        b, fl, core = n['body_mm'] / 2, n['flange_mm'] / 2, n['bore_mm'] / 2
        g = n['groove_mm'] / 2
        for s in (1, -1):  # the cut through the housing, and the plastic in it
            P = [(0, core), (0, fl), (FLANGE, fl), (FLANGE, b), (LONG, b), (LONG, core), (22, core), (22, g), (19, g), (19, core), (10, core), (10, g), (7, g), (7, core)]  # fmt: skip
            ax.add_patch(Polygon([(x, s * y) for x, y in P], closed=True, fill=False, hatch='///', lw=1.3))
            Q = [(0, 4), (0, core), (7, core), (7, g), (10, g), (10, core), (19, core), (19, g), (22, g), (22, core), (LONG, core), (LONG, 4)]  # fmt: skip
            ax.add_patch(Polygon([(x, s * y) for x, y in Q], closed=True, fc='0.85', ec='k', lw=0.8))
        for x, s in ((8.5, 1), (20.5, -1)):  # clear of the flange and of the ring over the body
            ax.add_patch(Polygon([(x - 2, s * core), (x - 2, s * b), (x + 2, s * b), (x + 2, s * core)], closed=True, fc='0.85', ec='k', lw=0.8))  # fmt: skip
        for x in range(-6, 36, 2):  # the screw
            for s in (1, -1):
                ax.plot([x, x + 1, x + 1.2, x + 1.8, x + 2], [s * 4, s * 4, s * 3.2, s * 3.2, s * 4], 'k', lw=0.6)
        ax.plot([-9, 41], [0, 0], 'k-.', lw=0.5)

        def size(x0, x1, y, t):
            ax.annotate('', (x0, y), (x1, y), arrowprops=dict(arrowstyle='<->', lw=0.7))
            ax.text((x0 + x1) / 2, y + 0.3, t, ha='center', va='bottom', fontsize=9)
            for x in (x0, x1):
                ax.plot([x, x], [y - 0.5, -b if x else -fl], 'k', lw=0.3)

        size(0, FLANGE, -18.5, f'{FLANGE:g}')
        size(0, LONG, -22, f'{LONG:g}')
        for t, p, q in (
            ('two grooves 3 wide, diameter G\nfrom 7 to 10 and from 19 to 22', (20.5, g), (31, 20)),
            ('casting hole 4, 8.5 from the face\non the other side 20.5 from the face', (8.5, b - 0.3), (9, 20)),
            ('plastic, cast round the screw', (26, 5.3), (37, 13)),
            ('bore P, rough', (16, -core), (36, -14)),
            ('body B, 0/-0.05', (24, -b), (36, -18)),
        ):
            ax.annotate(t, p, q, fontsize=9, ha='center', arrowprops=dict(arrowstyle='-', lw=0.6))
        cx = 62
        ax.add_patch(Circle((cx, 0), fl, fill=False, lw=1.3))
        ax.add_patch(Circle((cx, 0), b, fill=False, lw=0.8, ls='--'))
        ax.add_patch(Circle((cx, 0), core, fill=False, lw=0.8))
        ax.add_patch(Circle((cx, 0), 4, fill=False, lw=0.8))
        ax.add_patch(Circle((cx, 0), n['circle_mm'] / 2, fill=False, lw=0.5, ls='-.'))
        r = n['circle_mm'] / 2 * 0.5**0.5
        for x in (-r, r):
            for y in (-r, r):
                ax.add_patch(Circle((cx + x, y), n['holes_mm'] / 2, fill=False, lw=1.0))
        ax.annotate('4 holes H on the circle K', (cx + r, r), (cx + 6, 20), fontsize=9, ha='center', arrowprops=dict(arrowstyle='-', lw=0.6))  # fmt: skip
        ax.annotate('flange F, +/-0.1', (cx + fl * 0.7, -fl * 0.72), (cx + 8, -21), fontsize=9, ha='center', arrowprops=dict(arrowstyle='-', lw=0.6))  # fmt: skip
        ax.set_xlim(-12, 82)
        ax.set_ylim(-25, 24)
        fig.text(0.04, 0.945, 'Nuts of our own ground screws', fontsize=17, weight='bold')
        fig.text(0.04, 0.917, 'Housing EN AW-6082-T6, turned from the sawn block 40 x 40 x 30. Not to scale, the picture shows NB. All sizes in mm, general tolerance ISO 2768-mK, edges broken 0.2 to 0.5.', fontsize=10)  # fmt: skip

        def tab(box, title, head, body):
            a = fig.add_axes(box)
            a.axis('off')
            a.set_title(title, fontsize=11, loc='left', weight='bold')
            t = a.table(cellText=body, colLabels=head, loc='upper left', cellLoc='center')
            t.auto_set_font_size(False)
            t.set_fontsize(9.5)
            t.scale(1, 1.5)
            t.auto_set_column_width(range(len(head)))

        v = lambda x: f'{x:g}'  # noqa: E731
        one = list({r['nut']: r for r in R}.values())
        tab([0.63, 0.73, 0.35, 0.14], 'Housing', ['nut', 'for screws', 'B', 'F', 'K', 'H', 'P', 'G', 'fixed with'],
            [[r['nut'], ' and '.join(KIND[r['nut']][0]), v(r['body_mm']), v(r['flange_mm']), v(r['circle_mm']), v(r['holes_mm']), v(r['bore_mm']), v(r['groove_mm']), f"4 {r['screws']}"] for r in one])  # fmt: skip
        tab([0.63, 0.54, 0.35, 0.14], 'Thread of the screws, ground into a hard bar h6 by the lathe cell', ['screw', 'bar', 'core', 'lead', 'starts', 'pitch', 'flank'],
            [[r['screw'], v(r['bar_mm']), v(r['core_mm']), v(r['lead_mm']), v(r['starts']), v(r['pitch_mm']), f"{r['flank_deg']:g} degrees"] for r in R])  # fmt: skip
        tab([0.63, 0.37, 0.35, 0.12], 'Casting rings, PETG, 9 high, 4 deep over the edge', ['for nut', 'hole', 'over the flange', 'over the body'],
            [[r['nut'], f"{r['bar_mm'] + 0.05:.2f}", f"inside {r['flange_mm'] + 0.1:.1f}, outside {r['flange_mm'] + 8:g}", f"inside {r['body_mm'] + 0.1:.1f}, outside {r['body_mm'] + 8:g}"] for r in one])  # fmt: skip
        y = 0.415
        for i, line in enumerate(HOW.split('\n')):
            fig.text(0.04, y, line, fontsize=10.5 if i else 12, weight='normal' if i else 'bold', wrap=True)
            y -= 0.03
        fig.text(0.04, 0.12, 'Lengths of the screws and their ends: Stages/ball_screws.pdf. Which nut and screw go where: FirstLine/Making/own_units.csv. The blocks that hold the nuts: Stages/drives.pdf, parts "nut".', fontsize=9.5)  # fmt: skip
        fig.text(0.04, 0.095, 'The nut goes into its block from the side of the threads, flange against the block, screws from the flange. Turn it until its holes meet the threads.', fontsize=9.5)  # fmt: skip
        fig.text(0.04, 0.03, 'Issue A. Not released: checked by calculation only, to be signed by a competent person. Nothing has been built.', fontsize=9, color='0.35')  # fmt: skip
        pdf.savefig(fig)
        plt.close(fig)


def test():
    """Planted faults: each has to be found."""
    good, missed = rows(), []
    if errors(good):
        raise SystemExit('the real nuts have faults: ' + '; '.join(errors(good)[:3]))
    n = 0
    for what, k, v in (
        ('body of the next size', 'body_mm', 24.0),
        ('another circle', 'circle_mm', 26.0),
        ('another screw', 'screws', 'M4x10'),
        ('a screw that touches the bottom', 'screws', 'M3x12'),
        ('a screw that hardly holds', 'screws', 'M3x8'),
        ('a flange wider than its block', 'flange_mm', 33.0),
        ('a nut longer than its thread', 'long_mm', 34.0),
        ('a shorter nut than calculated', 'long_mm', 20.0),
        ('grooves through the wall', 'groove_mm', 17.0),
        ('thin plastic', 'bore_mm', 11.0),
        ('holes in the body', 'holes_mm', 6.5),
    ):
        R = [dict(r) for r in good]
        next(r for r in R if r['screw'] == '8 x 5')[k] = v
        n += 1
        if not errors(R):
            missed.append(what)
    n += 1
    if not errors([r for r in good if r['screw'] != '8 x 2']):
        missed.append('a screw without a nut')
    print(f'{n} planted faults, {len(missed)} missed', *missed, sep='\n  ')
    return bool(missed)


def main(a):
    if a == ['--test']:
        return test()
    R = rows()
    bad = errors(R)
    if a == ['--check']:
        if not TABLE.exists() or TABLE.read_text(encoding='utf-8') != text(R) or not SHEET.exists():
            bad.append('Linear/data/nuts.csv is old: run design/Linear/src/nuts.py')
    elif a:
        raise SystemExit(__doc__)
    elif not bad:
        TABLE.write_text(text(R), encoding='utf-8', newline='\n')
        draw(R)
    print(f'{len(KIND)} nuts for {sum(r["pieces_all"] for r in R)} ground screws, {len(bad)} faults', *bad, sep='\n  ')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
