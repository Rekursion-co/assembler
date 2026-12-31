"""The floor plan: what stands round the line, which floor has to stay free, how much hose the extractors need. Writes data/floor.csv, Papers/Floor_plan.md and docs/media/floor.jpg.
Places that people chose stand in inputs/floor.csv. Guard, doors, cabinets and machines come from the programs that draw them.
Checks: nothing stands in the way of a door, a cabinet door or a person at a hatch, and the hoses on the buying list are long enough. --check writes nothing and says what would change.
"""

import csv, io, itertools, json, pathlib, sys

sys.dont_write_bytecode = True
import guard
import hall
from electrical import CAB, POWER

H = pathlib.Path(__file__).resolve().parents[1]
CABINET = (800, 300, 1200)  # wide, deep, high
PASS = 600  # free beside an open cabinet door, so that a person can always get out. The electrician confirms it
WALK = 800  # free beside an open door of the guard, or in front of a hatch
TRUNK = 2850  # hoses run above the frame of the line
INLET = 1000  # height of the inlet of an extractor, assumed
SPARE = 1.1
FUMES = ('N09', 'H-Polymer', 'C-Board-production', 'N06', 'N18', 'Solder bench', 'Glue bench')
CHIPS = ('H-Stock-saw', 'H-Mill-drill', 'H-Turning', 'H-Finishing', 'N20')
GUARD_HIGH = 2200  # what lies higher passes over the guard
LONGEST = 10.0  # m of hose from a hood to its extractor, assumed in fumes.py


def rd(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def extent(cell, below=GUARD_HIGH, only=''):
    """Low and high corner of what a machine has below a height."""
    q = [r for r in rd(f'{cell}/data/shapes.csv') if r['what'] == 'add' and float(r['z0']) < below and r['name'].startswith(only)]  # fmt: skip
    return [min(float(r[k + e]) for r in q for e in '01') for k in 'xyz'], [
        max(float(r[k + e]) for r in q for e in '01') for k in 'xyz'
    ]


def places(second=False):
    """Name, low and high corner, side to keep free, how far, why, basis. second: with the machines of the second line."""
    out = []

    def add(name, x, y, w, d, high, side, free, why, basis):
        lo, hi = (x - w / 2, y - d / 2), (x + w / 2, y + d / 2)
        a, b = list(lo), list(hi)
        k = 'xy'.index(side[1])
        if side[0] == '+':
            a[k], b[k] = hi[k], hi[k] + free
        else:
            a[k], b[k] = lo[k] - free, lo[k]
        out.append(dict(name=name, lo=lo, hi=hi, high=high, keep=(tuple(a), tuple(b)), why=why, basis=basis))

    w, d, h = CABINET
    for n, at in (*((f'Cabinet {k}', v[:3]) for k, v in CAB.items()), ('Power cabinet', POWER)):
        add(
            n,
            *at[:2],
            w,
            d,
            at[2] + h / 2,
            '+y',
            w + PASS,
            'its door opens away from the line and is as wide as the cabinet',
            'src/electrical.py',
        )
    for r in rd('inputs/floor.csv'):
        if r['needed_by'] == 'second line' and not second:
            continue
        size = [float(r[k] or 0) for k in ('x', 'y', 'wide', 'deep', 'high')]
        if r['basis'].endswith('shapes.csv'):  # the machine says how large it is
            lo, hi = extent(r['basis'].split('/')[0], only='Hatch' if 'hatch' in r['name'] else '')
            # the long mill stands turned half round, its doors look at the line
            turn = -1 if 'mill' in r['name'] else 1
            size = [size[k] + turn * (lo[k] + hi[k]) / 2 for k in (0, 1)] + [hi[k] - lo[k] for k in (0, 1)] + [hi[2]]
        add(
            r['name'],
            *size,
            r['free_side'],
            float(r['free_mm']),
            r['why'],
            r['basis'],
        )
    return out


def doors():
    """Floor that a door of the guard sweeps, and room beside it."""
    x0, x1, y0, y1 = guard.outline()
    out = []
    for p in guard.panels():
        if p['kind'] == 'door':
            w = p['b'] - p['a']
            far = guard.T + w + WALK
            box = {
                'front': ((p['a'], y0 - far), (p['b'], y0 - guard.T)),
                'back': ((p['a'], y1 + guard.T), (p['b'], y1 + far)),
                'left end': ((x0 - far, p['a']), (x0 - guard.T, p['b'])),
            }[p['side']]
            out.append((f"door {p['side']}", *box, p))
    return out


def meets(a, b):
    return all(min(a[1][k], b[1][k]) - max(a[0][k], b[0][k]) > 0.5 for k in (0, 1))


def tree(points, start):
    """Shortest net of hoses along the axes: every point joins the net at its nearest point. Gives the length and the way of each point to the start."""
    far = lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1])
    way, todo, total = {None: (start, 0.0)}, dict(points), 0.0
    while todo:
        d, n, k = min((far(p, way[k][0]), n, k) for n, p in todo.items() for k in way if k is None or k in points)
        way[n] = (todo.pop(n), way[k][1] + d)
        total += d
    return total, {n: v[1] for n, v in way.items() if n}


def hoses(P):
    import numpy as np, rails

    W = rails.world()
    at = {n: tuple(float(v) for v in np.mean(list(W[n][1].values()), 0)) for n in FUMES + CHIPS if n in W}
    for p in P:
        if p['name'].endswith('bench'):
            at[p['name']] = ((p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2, 1300.0)
    waits = {r['place'] for r in rd('../planning/first_line.csv') if r['state'] == 'waits'}
    out = []
    for name, L in (('Extractor for fumes', FUMES), ('Extractor for chips', CHIPS)):
        p = next(p for p in P if p['name'] == name)
        start = ((p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2)
        for line, use in (('every line', L), ('the first line', [n for n in L if n not in waits])):
            total, way = tree({n: at[n][:2] for n in use}, start)
            up = {n: TRUNK - at[n][2] for n in use}
            down = TRUNK - INLET
            total = (total + sum(up.values()) + down) * SPARE / 1000
            far = max(((way[n] + up[n] + down) * SPARE / 1000, n) for n in use)
            out.append(
                dict(
                    extractor=name,
                    line=line,
                    hoods=len(use),
                    hose_m=round(total, 1),
                    longest_m=round(far[0], 1),
                    to=far[1],
                )
            )
    return out


def same(a, b):
    """The long mill has free floor on three sides, so it stands in the list three times."""
    return a['name'][:9] == b['name'][:9] == 'Long mill'


def faults(P, D, G, hose):
    bad = []
    x0, x1, y0, y1 = guard.outline()
    walls = [((lo[0], lo[1]), (hi[0], hi[1])) for _, lo, hi in G]
    line = ((x0 - guard.T, y0 - guard.T), (x1 + guard.T, y1 + guard.T))
    for a, b in itertools.combinations(P, 2):
        if meets((a['lo'], a['hi']), (b['lo'], b['hi'])) and not same(a, b):
            bad.append(f"{a['name']} stands in {b['name']}")
    if any(p['name'] == 'Axis cabinet' for p in P):
        at = {r['key']: float(r['value']) for r in rd('inputs/cell_electric.csv') if r['cell'] == 'axis cabinet'}
        p = next(p for p in P if p['name'] == 'Axis cabinet')
        if any(abs((p['lo'][k] + p['hi'][k]) / 2 - at['cabinet_' + 'xy'[k]]) > 0.5 for k in (0, 1)):
            bad.append('inputs/cell_electric.csv has another place for the axis cabinet')
    for a in P:
        if meets((a['lo'], a['hi']), line) or any(meets((a['lo'], a['hi']), w) for w in walls):
            bad.append(f"{a['name']} stands in the guard")
        if meets(a['keep'], line):
            bad.append(f"{a['name']}: its free floor lies in the guard")
        for b in P:
            if a is not b and not same(a, b) and meets(a['keep'], (b['lo'], b['hi'])):
                bad.append(f"{b['name']} stands on the floor that {a['name']} needs")
        for n, lo, hi, p in D:
            if meets((lo, hi), (a['lo'], a['hi'])) and p['z0'] < a['high']:
                bad.append(f"{n} does not open: {a['name']}")
    # the lifting table has to reach the hatch that it serves
    table = next(p for p in P if p['name'] == 'Lifting table')
    hatch = next(r for r in rd('Mill/data/shapes.csv') if r['name'] == 'Pallet hatch')
    if table['lo'][0] > float(hatch['x0']) or table['hi'][0] < float(hatch['x1']) or table['lo'][1] - y1 > 60:
        bad.append('the lifting table does not stand before the pallet hatch')
    listed = hose_listed()
    need = sum(h['hose_m'] for h in hose if h['line'] == 'every line')
    if need > listed:
        bad.append(f'{need:.0f} m of hose are needed and {listed:.0f} m are on the list')
    for h in hose:
        if h['extractor'] == 'Extractor for fumes' and h['longest_m'] > LONGEST:
            bad.append(f"{h['line']}: {h['longest_m']} m of hose to {h['to']}, fumes.py counts with {LONGEST:.0f}")
    return bad


def hose_listed():
    return next(
        float(r['quantity']) for r in rd('inputs/kits_to_buy.csv') if (r['kit'], r['item']) == ('Extraction', 'hose')
    )


def around(P, D):
    """Corners of the floor that everything needs together."""
    low = [min(p['lo'][k] for p in P) for k in (0, 1)]
    a = [min(low[k], *(p['keep'][0][k] for p in P), *(d[1][k] for d in D)) for k in (0, 1)]
    b = [max(*(p['hi'][k] for p in P), *(p['keep'][1][k] for p in P), *(d[2][k] for d in D)) for k in (0, 1)]
    return a, b


def table(P, D, hose, Q):
    rows = [dict(what=p['name'], x0=round(p['lo'][0]), x1=round(p['hi'][0]), y0=round(p['lo'][1]), y1=round(p['hi'][1]), high=round(p['high']),
                 free_x0=round(p['keep'][0][0]), free_x1=round(p['keep'][1][0]), free_y0=round(p['keep'][0][1]), free_y1=round(p['keep'][1][1]), basis=p['basis'], why=p['why']) for p in P + Q]  # fmt: skip
    rows += [dict(what=n, x0='', x1='', y0='', y1='', high='', free_x0=round(lo[0]), free_x1=round(hi[0]), free_y0=round(lo[1]), free_y1=round(hi[1]), basis='src/guard.py', why='sweep of the door and room beside it') for n, lo, hi, _ in D]  # fmt: skip
    f = io.StringIO()
    w = csv.DictWriter(f, rows[0], lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    a, b = around(P, D)
    size = [(b[k] - a[k]) / 1000 for k in (0, 1)]
    side = lambda p: next(
        s
        for s, k, e in (('right', 0, 1), ('left', 0, 0), ('back', 1, 1), ('front', 1, 0))
        if (p['keep'][0][k] == p['hi'][k] if e else p['keep'][1][k] == p['lo'][k])
    )

    def line(p):
        far = max(p['keep'][1][k] - p['keep'][0][k] for k in ((0,) if side(p) in ('left', 'right') else (1,)))
        return f"| {p['name']} | {p['lo'][0]:,.0f} to {p['hi'][0]:,.0f} | {p['lo'][1]:,.0f} to {p['hi'][1]:,.0f} | {p['high']:,.0f} | {far:,.0f} mm on its {side(p)} side: {p['why']} |"

    x0, x1, y0, y1 = guard.outline()
    md = [
        '# Floor plan',
        '',
        'Made by `python design/src/floor.py`. Nothing has been built, and nobody has measured a room. Change the places in [inputs/floor.csv](../inputs/floor.csv).',
        '',
        '![The line from above, with its guard, doors, cabinets, extractors and benches](../../docs/media/floor.jpg)',
        '',
        f'The guard takes {(x1 - x0) / 1000 + 0.05:.1f} x {(y1 - y0) / 1000 + 0.05:.1f} m. With everything round it and the floor that has to stay free the line needs **{size[0]:.1f} x {size[1]:.1f} m**. '
        'The workshop with its saws and welding table and the store for material need their own room.',
        '',
        'x runs along the line, y across it, both in mm from the corner of the frame. The back is where the cabinets stand.',
        '',
        '| What | x | y | Height | Keep free |',
        '|---|---|---|---:|---|',
    ]
    md += [line(p) for p in P]
    md += ['', '## Doors of the guard', '', '| Door | Leads to | Free floor before it |', '|---|---|---|']
    to = dict(
        front='the front racks',
        back='the back racks',
        **{
            'left end': 'the floor of the aisle, over the steps. It starts 954 mm above the slab, and the guard is 3,124 mm high there'
        },
    )
    for n, lo, hi, p in D:
        md.append(
            f"| {p['side']} | {to[p['side']]} | {hi[0] - lo[0]:,.0f} x {hi[1] - lo[1]:,.0f} mm{', on the platform' if p['z0'] > 100 else ''} |"
        )
    md += ['', 'The mouth in the back is no door. There the back wall of the mill cell closes the line, and its hatches have locks of their own.', '',
           '## Hoses of the extractors', '', '| Extractor | For | Hoods | Hose, m | Longest way, m |', '|---|---|---:|---:|---|']  # fmt: skip
    for h in hose:
        md.append(f"| {h['extractor']} | {h['line']} | {h['hoods']} | {h['hose_m']} | {h['longest_m']} to {h['to']} |")
    if Q:
        c, d = around(P + Q, D)
        more = [(d[k] - c[k]) / 1000 for k in (0, 1)]
        md += ['', '## Room for the second line', '',
               f'The first line does not have these machines. Whoever looks for a hall now should know that they need **{more[0]:.1f} x {more[1]:.1f} m** together with the line.', '',
               '![The same plan with tray lift, axis cabinet, platform and long mill](../../docs/media/floor-second.jpg)', '',
               '| What | x | y | Height | Keep free |', '|---|---|---|---:|---|', *(line(p) for p in Q), '',
               'The axis cell takes no floor: it hangs over the crane of N18, and the tray lift passes the trays over the guard. The doors of the long mill look at the line, and the cells cabinet opens onto the same floor. Nobody works at that cabinet while the mill is being loaded.']  # fmt: skip
    md += ['', f'The hoses go up to {TRUNK / 1000:.2f} m, run above the frame and come down outside the guard. Lengths are calculated along the axes with 10 % more. The buying list has {hose_listed():.0f} m. [Fumes.md](Fumes.md) says what each hood needs.', '',
           '## Before anybody chooses a hall', '', hall.sentence() + ' Somebody measures the hottest week of the hall, or it gets cooling.', '',
           '## Before anybody drills the floor', '',
           '- An electrician confirms the free floor before the cabinets.',
           '- Look for the way out in a fire, for windows near the outlet of the fumes, and for the load that the floor may carry: [frame drawings](../Frame/README.md) say what stands on each foot.',
           '- Measure both extractors. Their sizes are assumed.', '']  # fmt: skip
    return f.getvalue(), '\n'.join(md), a, b


def draw(P, D, G, a, b, path):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Wedge

    fig, ax = plt.subplots(figsize=(12, 12 * (b[1] - a[1] + 500) / (b[0] - a[0] + 500)), dpi=120)
    rect = lambda lo, hi, **k: ax.add_patch(Rectangle(lo, hi[0] - lo[0], hi[1] - lo[1], **k))
    for p in P:
        rect(*p['keep'], fc='#e8eef4', ec='#9db2c6', lw=0.8, ls='--')
    for _, lo, hi, p in D:
        rect(lo, hi, fc='#fdf1d8', ec='#c9a24a', lw=0.8, ls='--')
    for r in json.loads((H / 'data/frame_source.json').read_text()):
        if r[0].startswith(('Shelf panel', 'Deck beam')):
            rect((r[1], r[2]), (r[1] + r[4], r[2] + r[5]), fc='#f3f3f3', ec='#cfcfcf', lw=0.4)
    for cell, name in (('Motors', 'motor cell,\nlathe cell above'), ('Mill', 'mill cell,\ngauge cell above')):
        q = [r for r in rd(f'{cell}/data/shapes.csv') if r['what'] == 'add']
        lo = [min(float(r[k + e]) for r in q for e in '01') for k in 'xy']
        hi = [max(float(r[k + e]) for r in q for e in '01') for k in 'xy']
        rect(lo, hi, fc='#d9e8dc', ec='#5b8a66', lw=0.8)
        ax.text((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, name, ha='center', va='center', fontsize=9)
    for n, lo, hi in G:
        rect(lo[:2], hi[:2], fc='#c9a24a' if n.startswith('door') else '#333333', ec='#333333', lw=0.6)
    for _, lo, hi, p in D:
        w = p['b'] - p['a']
        c, t = {
            'front': ((p['a'], hi[1]), (270, 360)),
            'back': ((p['a'], lo[1]), (0, 90)),
            'left end': ((hi[0], p['a']), (90, 180)),
        }[p['side']]
        ax.add_patch(Wedge(c, w, *t, fc='none', ec='#c9a24a', lw=1))
        if p['z0'] < 100:
            ax.text(
                (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 'door', ha='center', va='center', fontsize=8, color='#7a5d17'
            )
    for p in P:
        if ',' in p['name']:  # only free floor on another side of a machine that is drawn already
            continue
        rect(p['lo'], p['hi'], fc='#5b7f9f' if 'abinet' in p['name'] else '#a9bccd', ec='#24384a', lw=0.9)
        x, y = ((p['lo'][k] + p['hi'][k]) / 2 for k in (0, 1))
        tall = p['hi'][1] - p['lo'][1] > 1.8 * (p['hi'][0] - p['lo'][0])
        ax.text(
            x,
            y,
            p['name']
            .replace(' for ', '\nfor ')
            .replace('Water ', 'Water\n')
            .replace('Lifting ', 'Lifting\n')
            .replace('Power ', 'Power\n')
            .replace('Cabinet ', 'Cabinet\n'),
            ha='center',
            va='center',
            fontsize=7,
            rotation=90 if tall else 0,
            color='white' if 'abinet' in p['name'] else 'black',
        )
    ax.text(2200, 1500, 'aisle', ha='center', va='center', fontsize=10, color='#666666')
    ax.annotate('', (a[0], a[1] - 200), (a[0] + 1000, a[1] - 200), arrowprops=dict(arrowstyle='|-|', lw=1))
    ax.text(a[0] + 500, a[1] - 150, '1 m', ha='center', va='bottom', fontsize=8)
    ax.set_xlim(a[0] - 200, b[0] + 200)
    ax.set_ylim(a[1] - 300, b[1] + 200)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.savefig(path, bbox_inches='tight', pil_kwargs=dict(quality=85))


def main(check):
    P, D, G = places(), doors(), guard.bodies()
    both = places(second=True)
    Q = both[len(P) :]
    hose = hoses(P)
    bad = faults(P, D, G, hose)
    bad += [f'second line: {f}' for f in faults(both, D, G, hose) if f not in bad]
    text, md, a, b = table(P, D, hose, Q)
    for path, new in (('data/floor.csv', text), ('Papers/Floor_plan.md', md)):
        f = H / path
        if check:
            if not f.exists() or f.read_text(encoding='utf-8') != new:
                bad.append(f'{path} is old, run src/floor.py')
        else:
            f.write_text(new, encoding='utf-8', newline='\n')
    if not check:
        draw(P, D, G, a, b, H.parent / 'docs/media/floor.jpg')
        draw(both, D, G, *around(both, D), H.parent / 'docs/media/floor-second.jpg')
    print(
        f'floor plan: {len(P)} places, {len(D)} doors, {(b[0] - a[0]) / 1000:.1f} x {(b[1] - a[1]) / 1000:.1f} m, hose',
        [(h['extractor'][14:], h['line'], h['hose_m'], h['longest_m'], h['to']) for h in hose],
        '| faults',
        len(bad),
        *bad,
        sep='\n' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main('--check' in sys.argv) else 0)
