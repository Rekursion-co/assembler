"""The way of the air in every machine of the first line that holds something by vacuum: pump, check valve, tank, valve, hose, tool.

python design/src/vacuum.py [--check | --test | --solids FOLDER]. Writes Electrical/vacuum_parts.csv, the list that the order and the assembly
lists read, and Electrical/vacuum_lines.pdf: the circuit, the tank, the foot of the valve and the list of each machine. Sizes in mm.
inputs/vacuum_lines.csv says where the hose of each machine ends. --solids needs the Python of FreeCAD.
"""

import csv
import io
import json
import math
import sys
import textwrap
from pathlib import Path

sys.dont_write_bytecode = True
H = Path(__file__).resolve().parents[1]
TABLE, SHEET = H / 'Electrical/vacuum_parts.csv', H / 'Electrical/vacuum_lines.pdf'
FILE = 'Electrical/vacuum_lines.pdf'
# what the order calls it: maker, number. The prices: inputs/first_more.csv, use 'vacuum'
PIECE = {
    'elbow fitting G1/8 for hose 6': ('SMC', 'KQ2L06-G01A'),
    'push-in fitting R1/8 for hose 6': ('SMC', 'KQ2H06-01AS'),
    'silencer R1/8': ('SMC', 'AN10-01'),
    'T fitting, three hoses of 6 mm': ('SMC', 'KQ2T06-00A'),
    'T fitting, three hoses of 4 mm': ('SMC', 'KQ2T04-00A'),
    'reducer, plug 6 mm for hose 4': ('SMC', 'KQ2R04-06A'),
}
HOSE = {
    '6x4': ('hose 6 x 4, polyurethane', 15, 4.0, 6.0),
    '4x2.5': ('hose 4 x 2.5, polyurethane', 10, 2.5, 4.0),
}  # least bend, bore, outside: SMC TU
SOFT = 'silicone hose, 3 mm bore'
ROLL = 20.0  # m of hose on a roll
TANK = dict(
    wide=60.0,
    wall=3.0,
    tube=93.0,
    cap=14.0,
    lid=3.0,
    pocket=(50.0, 40.0, 10.0),
    port=8.8,
    port_x=(17.0, 43.0),
    port_up=7.5,
)
FOOT = dict(
    wide=36.0, high=47.5, thick=12.5, holes=((5.5, 14.7), (30.5, 14.7), (5.5, 33.3), (30.5, 33.3)), claw=(18.0, 4.0)
)
THREADS = ((14.5, 41.5), (45.5, 41.5), (14.5, 61.5), (45.5, 61.5))  # M4 in the back wall of the tank, for its foot
AIR, START, NEED = 101.3, 58.0, 50.0  # kPa: outside, tank before the valve opens, what the forces are counted with
FLOW, LATE = 2.05, 1.0  # L/min of our pump at START, Motors/README.md; s that it may take after the valve has opened
STEP = 'run the air hoses'  # in the assembly lists
# The machine with the gauge: its block in Units/ has two ports, a hose of LONG m on each, and a hole of HOLE mm between two sensors
GAUGE, GAUGE_END, LONG, HOLE = 'S-Utility-witness', 'elbow fitting G1/8, 6 mm hose', 6.0, 0.8


def rd(path):
    with open(H / path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def line():
    """Machines of the first line, without its options."""
    return {r['place'] for r in rd('../planning/first_line.csv') if r['state'] == 'works'}


def pages():
    """{machine: page of SHEET with its list}."""
    L = [r['machine'] for r in rd('inputs/vacuum_lines.csv')]
    return {m: 3 + i // 2 for i, m in enumerate(L)} | {GAUGE: 3 + (len(L) + 1) // 2}


def leak(d, vac=NEED):
    """L/min of the air outside that run through the hole of the gauge: d kPa between its two sensors, vac kPa below the air outside at sensor A. 0.8 for the hole is assumed."""
    a, b, k, t = (AIR - vac) * 1000, (AIR - vac - d) * 1000, 1.4, 293.0
    r = b / a
    flow = math.sqrt(2 * k / (k - 1) / 287 / t * (r ** (2 / k) - r ** ((k + 1) / k)))
    return 0.8 * math.pi / 4 * (HOLE / 1000) ** 2 * a * flow / 1.204 * 60000


def volume():
    """L inside the tank."""
    t = TANK
    a = t['wide'] - 2 * t['wall']
    return (a * a * t['tube'] + math.prod(t['pocket'])) / 1e6


def cups(M):
    """The suction cups of these machines: what is ordered for each, and the screws that go into it."""
    C = {(r['machine'], r['item']): r for r in rd('Parts/choice.csv')}
    out = []
    for m in sorted(M):
        S = rd(f'Machines/{m}/screws.csv')
        for p in rd(f'Machines/{m}/parts.csv'):
            if p['grade'] == 'vacuum cup':
                c, n = C.get((m, p['name']), {}), p['no']
                out.append(
                    dict(
                        machine=m,
                        cup=p['name'],
                        how=c.get('how', ''),
                        part_number=c.get('part_number', ''),
                        screws=sum(n in (s['head_item'], s['thread_item']) for s in S),
                    )
                )
    return out


def facts():
    """Everything from other lists that this one has to agree with."""
    L = rd('inputs/vacuum_lines.csv')
    small = {}
    for f in ('units', 'feeds'):
        for u in json.loads((H / f'Units/{f}.json').read_text(encoding='utf-8')):
            for k, n in u['small'].items():
                small[u['machine'], k] = small.get((u['machine'], k), 0) + n
    return dict(
        lines=L,
        small=small,
        supply=rd('Electrical/vacuum.csv'),
        loops=rd('data/cable_loops.csv'),
        wires={r['machine']: rd(f"Machines/{r['machine']}/wires.csv") for r in L},
        board={r['rail'] for r in rd('../electronics/R1/use.csv') if r['variant'] == 'MV' and r['net'] == 'VAC'},
        first=line(),
        cups=cups({r['machine'] for r in L}),
        order=rd('FirstLine/order.csv') if (H / 'FirstLine/order.csv').exists() else [],
        steps={
            m: rd(p) for m in [GAUGE, *(r['machine'] for r in L)] if (H / (p := f'FirstLine/Assembly/{m}.csv')).exists()
        },
    )


def pumps(F, m):
    return next((int(r['pump'].split(' x')[0]) for r in F['supply'] if r['machine'] == m), 0)


def way(F, r):
    """Loops of the cable plan from the machine's frame to the group of the tool."""
    at = {x['group']: x for x in F['loops'] if x['machine'] == r['machine']}
    out, g = [], r['group']
    while g in at and len(out) < 9:
        out.append(at[g])
        g = at[g]['carried_by']
    return out[::-1]


def metres(F, r):
    """Hose from the valve to the tool: the longest small lead of the machine, the loops on the way, and a reserve."""
    lead = max(float(w['length_m']) for w in F['wires'][r['machine']] if w['cable'] != 'motor cable')
    return round(lead + sum(float(x['wrap_mm'] or 0) for x in way(F, r)) / 1000 + float(r['reserve_m']), 1)


def rows(F):
    """The list: one line for each piece of the way, in the order in which the air passes it backwards."""
    out = []
    for r in F['lines']:
        m, n, k = r['machine'], pumps(F, r['machine']), 0

        def add(a, b, what, pieces, long='', note=''):
            nonlocal k
            k += 1
            mk, no = PIECE.get(what, ('', ''))
            out.append(dict(machine=m, no=k, where=a, to=b, piece=what, pieces=pieces, metres=long, maker=mk, part_number=no, note=note))  # fmt: skip

        h6, h4 = HOSE['6x4'][0], HOSE['4x2.5'][0]
        tool = HOSE[r['hose']][0]
        add(
            'pump' if n == 1 else 'each pump',
            'check valve' if n == 1 else 'T-piece',
            h6,
            n,
            0.3,
            'into the push-in fitting at the inlet. The silencer is at the outlet',
        )
        if n > 1:
            add('the pumps', 'check valve', 'T fitting, three hoses of 6 mm', n - 1)
            add('T-piece', 'check valve', h6, 1, 0.1)
        add('check valve', 'tank, port A', h6, 1, 0.1, 'SMC AKH06-00. Its arrow points to the pump')
        add('tank', 'both ports', 'elbow fitting G1/8 for hose 6', 2)
        add('tank, port B', 'valve, port 1', h6, 1, 0.3)
        add(
            'valve', 'ports 1 and 2', 'push-in fitting R1/8 for hose 6', 2, '', 'port 1 to the tank, port 2 to the tool'
        )
        add(
            'valve',
            'port 3',
            'silencer R1/8',
            1,
            '',
            'here the air comes in that lets the part go. The silencer keeps dust out',
        )
        add('valve, port 2', 'T-piece', h6, 1, 0.1)
        add('T-piece', 'sensor and tool', 'T fitting, three hoses of 6 mm', 1)
        add('T-piece', 'sensor', 'reducer, plug 6 mm for hose 4', 1)
        add('T-piece', 'sensor', h4, 1, 0.4)
        add(
            'hose of the sensor',
            'B1 on the board R1-MV',
            SOFT,
            1,
            0.04,
            'pushed 15 mm over the hose and over the nose of the sensor',
        )
        if r['hose'] != '6x4':
            add('T-piece', 'tool', 'reducer, plug 6 mm for hose 4', 1)
        add('T-piece', r['tool'], tool, 1, metres(F, r), r['note'])
        if int(r['outlets']) > 1:
            add(
                'hose at the tool',
                r['tool'],
                f"T fitting, three hoses of {HOSE[r['hose']][3]:g} mm",
                int(r['outlets']) - 1,
            )
            add(
                'T-pieces',
                f"{r['outlets']} fittings",
                tool,
                int(r['outlets']),
                round(float(r['between_m']) / int(r['outlets']), 2),
            )
    if GAUGE in F['first']:
        for i, (a, b) in enumerate((('port A', 'T-piece behind the valve'), ('port B', 'valve, port 2')), 1):
            out.append(dict(machine=GAUGE, no=i, where=a, to=b, piece=HOSE['6x4'][0], pieces=1, metres=LONG, maker='', part_number='', note='both ends marked. Coiled at the machine until somebody measures'))  # fmt: skip
    return out


def need(R=None):
    """What the order has to hold: pieces by name, and the rolls of hose."""
    R = rd('Electrical/vacuum_parts.csv') if R is None else R
    out, long = {}, {}
    for r in R:
        if r['metres'] not in ('', None):
            long[r['piece']] = long.get(r['piece'], 0.0) + int(r['pieces']) * float(r['metres'])
        else:
            out[r['piece']] = out.get(r['piece'], 0) + int(r['pieces'])
    for k, v in long.items():
        out[k] = 1 if k == SOFT else math.ceil(v * 1.1 / ROLL)
    return out


def metre(R):
    return {
        k: round(sum(int(r['pieces']) * float(r['metres']) for r in R if r['piece'] == k), 1) for k, *_ in HOSE.values()
    }


def after(F, r):
    """kPa below the air outside when the valve has opened and the tank has shared its vacuum with hose and tool, and the seconds until the pumps have brought it to NEED."""
    d = HOSE[r['hose']][2]
    hose = (metres(F, r) + float(r['between_m'])) * math.pi / 4 * d * d / 1000 + 0.005 * int(
        r['outlets']
    )  # L, 5 cm3 for each cup
    v = volume()
    p = v * START / (v + hose)
    return p, max(0.0, NEED - p) / AIR * (v + hose) / (pumps(F, r['machine']) * FLOW / 60 or 1e-9)


def errors(F, R=None):
    bad = []
    L = {r['machine']: r for r in F['lines']}
    want = {r['machine'] for r in F['supply'] if r['machine'] in F['first']}
    bad += [f'{m}: it has a vacuum pump, and no list says where its air goes' for m in sorted(want - set(L))]
    bad += [
        f'{m}: a list for its air, but no vacuum pump' for m in sorted(set(L) - {r["machine"] for r in F["supply"]})
    ]
    for m, r in L.items():
        end, size = r['ends_at'], HOSE[r['hose']]
        have = F['small'].get((m, end), 0)
        if have != int(r['outlets']):
            bad.append(f"{m}: {r['outlets']} places suck, and the tool has {have} x {end}")
        if 'tube' in end:
            ok = r['hose'] == '4x2.5'  # a brass tube of 3 mm goes into a bore of 2.5
        else:
            ok = f'{size[3]:g} mm hose' in end
        if not ok:
            bad.append(f"{m}: the hose {r['hose']} does not fit the {end}")
        W = way(F, r)
        if r['group'] != 'hand' and (not W or W[0]['carried_by'] != 'fixed'):  # hand: a person carries the tool
            bad.append(f"{m}: no way for the hose from the frame to {r['group']} in data/cable_loops.csv")
        for x in W:
            if 'air hose' not in x['what']:
                bad.append(f"{m}: the loop of {x['group']} has no room for the air hose")
            if not x['result'].startswith('free'):
                bad.append(f"{m}: the loop of {x['group']} has no free place")
            elif x['bend_mm'] and float(x['bend_mm']) < size[1]:
                bad.append(
                    f"{m}: the loop of {x['group']} bends the hose round {x['bend_mm']} mm, {size[1]} is the least"
                )
        if m not in F['board']:
            bad.append(f'{m}: its rail board has no vacuum sensor')
        if (p := after(F, r))[1] > LATE:
            bad.append(f'{m}: {p[0]:.0f} kPa are left when the valve opens, and it takes {p[1]:.1f} s to {NEED:g}')
        if pumps(F, m) not in (1, 2):
            bad.append(f'{m}: {pumps(F, m)} pumps, the circuit is drawn for one or two')
        if F['steps'] and not any(s['do'] == STEP for s in F['steps'].get(m, [])):
            bad.append(f'{m}: its assembly list has no step for the hoses')
    for c in F['cups']:
        if not c['part_number'] and c['how'] != 'make':
            bad.append(f"{c['machine']}: nobody orders or makes the {c['cup']}")
        if c['screws']:
            bad.append(f"{c['machine']}: {c['screws']} screws go into the rubber of the {c['cup']}")
    if GAUGE in F['first']:
        if (n := F['small'].get((GAUGE, GAUGE_END), 0)) != 2:
            bad.append(f'{GAUGE}: its block has {n} fittings for the two hoses')
        if F['steps'] and not any(s['do'] == STEP for s in F['steps'].get(GAUGE, [])):
            bad.append(f'{GAUGE}: its assembly list has no step for the hoses')
    if F['order']:
        got = {}
        for o in F['order']:
            got[o['item']] = got.get(o['item'], 0) + float(o['quantity'])
        for k, n in need(rows(F) if R is None else R).items():
            if got.get(k, 0) < n:
                bad.append(f'the order has {got.get(k, 0):g} x {k}, {n} are needed')
    return bad


HEAD = 'machine no where to piece pieces metres maker part_number note'.split()


def text(R):
    f = io.StringIO()
    w = csv.DictWriter(f, HEAD, lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


RULES = (
    'What to do, and what the pieces need',
    '1. Hang the tank, the valve and the pumps on the mounting rail of the machine, each on its foot. The screw of the claw draws it tight.',
    '2. Cut the hose square with a hose cutter. Push it in until it stops: 17 mm for the hose 6 x 4, 16 mm for the hose 4 x 2.5. Pull at it once.',
    '3. The fittings with G1/8 seal at their face: 3 to 5 Nm. Those with R1/8 have sealant on the thread: hand-tight, then two turns with the key.',
    '4. The hose to the tool runs in the same wrap as the cables of that group, and is clamped with them. Never bend the hose 6 x 4 round less than 15 mm, the hose 4 x 2.5 round less than 10.',
    '5. The check valve hangs in the hose. Its arrow points to the pump. Turned round, it lets no air out of the tank and the sensor shows nothing.',
    '6. The pumps run as long as the machine may hold something. Tank and check valve only bridge the seconds after a pump fails. The valve leaks a little: its maker does not allow it to keep a vacuum for hours with the pump off.',
    'Test before the first part is held: close the tool with a flat glass plate, run the pump, open the valve. The sensor has to show 50 kPa below the air outside after 10 s. Switch the pumps off: after 5 s more than 30 kPa have to be left.',
    'Then take the glass away: the sensor has to fall below 10 kPa. Write both values into the log of the machine.',
)


GAUGE_RULES = (
    '1. Valve and pumps off. Pull out the short hose between port 2 of the valve and the T-piece. Hose A of the gauge goes into the T-piece, hose B into port 2.',
    f'2. Both sensors show about 1000 mV now: python design/Control/bench.py {GAUGE} CARD PORT. Write both values down, they are the zero. 1 kPa is 40 mV more.',
    '3. Close the tool with the part that it holds, not with a glass plate. Run the pumps, open the valve, wait 30 s.',
    '4. A is the vacuum at the tool. B minus A, each without its zero, gives the leak: see the table. It is calculated, 15 % too much or too little are possible.',
    '5. The pumps are chosen for a leak of 1.0 L/min. With more, look for the place: close one cup after the other. Above 1.5 L/min for a pump stop and ask: finding F294.',
    '6. Put the short hose back, pull at it once, and test as on page 1. Write the leak into the log of the machine.',
)


def draw(F, R):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle, FancyArrow, Polygon, Rectangle

    note = 'Issue A. Not released: checked by calculation only, to be signed by a competent person. Nothing has been built.'

    def page(title, sub):
        fig = plt.figure(figsize=(16.54, 11.69))
        fig.text(0.04, 0.945, title, fontsize=17, weight='bold')
        fig.text(0.04, 0.918, sub, fontsize=10)
        fig.text(0.04, 0.025, note, fontsize=9, color='0.35')
        return fig

    def flat(fig, box, x, y):
        a = fig.add_axes(box)
        a.set_aspect('equal')
        a.axis('off')
        a.set_xlim(*x)
        a.set_ylim(*y)
        return a

    def size(a, p, q, t, off=(0, 2)):
        a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', lw=0.7))
        a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], t, ha='center', va='center', fontsize=9, rotation=90 if p[0] == q[0] else 0)  # fmt: skip

    with PdfPages(SHEET, metadata={'CreationDate': None, 'ModDate': None}) as pdf:
        # 1: the circuit
        fig = page('Vacuum of the machines: the way of the air', f"For {', '.join(r['machine'] for r in F['lines'])}. The list of each machine is on the pages behind.")  # fmt: skip
        a = flat(fig, [0.03, 0.44, 0.94, 0.46], (0, 200), (0, 66))
        box = lambda x, y, w, h, t, **k: (a.add_patch(Rectangle((x, y), w, h, fill=False, lw=1.3, **k)), a.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=10))  # noqa: E731  # fmt: skip
        pipe = lambda *P: a.plot([p[0] for p in P], [p[1] for p in P], 'C0', lw=2.2, zorder=0)  # noqa: E731
        box(4, 40, 22, 14, 'pump M36P')
        box(4, 14, 22, 14, 'second pump\nonly with more\nthan 3 cups', ls='--')
        a.text(15, 57, 'outlet with silencer', ha='center', fontsize=9)
        pipe((26, 47), (40, 47), (52, 47))
        a.plot([26, 40, 40], [21, 21, 47], 'C0', lw=2.2, ls='--', zorder=0)
        a.add_patch(Circle((40, 47), 1.2, fc='C0'))
        a.text(40, 50, 'T', ha='center', fontsize=10)
        box(52, 43, 18, 8, 'check valve\nAKH06-00')
        a.add_patch(FancyArrow(69, 40.5, -14, 0, width=0.3, head_width=1.6, color='k'))
        a.text(61, 37, 'arrow to the pump', ha='center', fontsize=9)
        pipe((70, 47), (82, 47))
        box(82, 36, 20, 22, f'tank\n{volume():.2f} L\nport A      port B')
        pipe((102, 47), (116, 47))
        box(116, 38, 24, 18, 'valve\nVT307V-5G1-01\n1                 2\n3')
        pipe((128, 38), (128, 31))
        box(121, 25, 14, 6, 'silencer')
        a.text(128, 21, 'without current 2 is open to 3:\nthe part is let go', ha='center', va='top', fontsize=9)
        pipe((140, 47), (156, 47), (178, 47))
        a.add_patch(Circle((156, 47), 1.2, fc='C0'))
        a.text(156, 50, 'T', ha='center', fontsize=10)
        pipe((156, 47), (156, 30))
        box(146, 20, 20, 10, 'sensor B1 on the\nrail board R1-MV')
        a.text(158, 38, 'reducer, hose 4 x 2.5,\n30 mm of silicone hose', fontsize=9, va='center')
        box(178, 38, 18, 18, 'tool\nT-pieces\nfor two cups\nand more')
        a.text(
            111,
            62,
            'hose 6 x 4 everywhere but at the sensor and to the tools of '
            + ', '.join(r['machine'] for r in F['lines'] if r['hose'] != '6x4'),
            ha='center',
            fontsize=10,
        )
        y = 0.40
        for i, t in enumerate(RULES):
            q = textwrap.wrap(t, 170, subsequent_indent='    ')
            fig.text(
                0.04, y, '\n'.join(q), fontsize=12 if not i else 10.5, weight='bold' if not i else 'normal', va='top'
            )
            y -= 0.03 + 0.017 * (len(q) - 1)
        pdf.savefig(fig)
        plt.close(fig)

        # 2: tank and foot of the valve
        t = TANK
        W, w, c, lid = t['wide'], t['wall'], t['cap'], t['lid']
        all_ = c + t['tube'] + lid
        fig = page('Vacuum tank and foot of the valve', f"{len(F['lines'])} of each, one for each machine. All sizes in mm, general tolerance ISO 2768-mK, edges broken 0.2 to 0.5.")  # fmt: skip
        a = flat(fig, [0.03, 0.40, 0.62, 0.50], (-22, 250), (-26, 128))
        a.text(0, 122, 'Tank from the front', fontsize=10, weight='bold')
        for y0, h in ((0, c), (c, t['tube']), (c + t['tube'], lid)):
            a.add_patch(Rectangle((0, y0), W, h, fill=False, lw=1.3))
        for x, n in zip(t['port_x'], 'AB'):
            a.add_patch(Circle((x, t['port_up']), t['port'] / 2, fill=False, lw=1.2))
            a.text(x, c + 4, n, ha='center', fontsize=10)
        for x, y0 in THREADS:
            a.add_patch(Circle((x, y0), 2, fill=False, lw=0.7, ls='--'))
        size(a, (0, -9), (t['port_x'][0], -9), f"{t['port_x'][0]:g}", (0, -3))
        size(a, (0, -18), (t['port_x'][1], -18), f"{t['port_x'][1]:g}", (0, -3))
        size(a, (-6, 0), (-6, t['port_up']), f"{t['port_up']:g}", (-4, 0))
        size(a, (-13, 0), (-13, all_), f'{all_:g}', (-4, 0))
        a.annotate('2 x thread G1/8, drill 8.8,\n10 deep into the pocket,\nface 14 mm wide, flat', (t['port_x'][1], t['port_up']), (88, -12), fontsize=9, ha='center', arrowprops=dict(arrowstyle='-', lw=0.6))  # fmt: skip
        X = 78
        a.text(X, 122, 'Cut through port A', fontsize=10, weight='bold')
        pw, pl, pd = t['pocket']
        f0 = (W - pl) / 2
        cap = [
            (0, 0),
            (W, 0),
            (W, c),
            (f0 + pl, c),
            (f0 + pl, c - pd),
            (f0, c - pd),
            (f0, t['port_up'] - 4.4),
            (0, t['port_up'] - 4.4),
        ]
        a.add_patch(Polygon([(X + x, y) for x, y in cap], closed=True, fill=False, hatch='///', lw=1.2))
        a.add_patch(Polygon([(X, t['port_up'] + 4.4), (X + f0, t['port_up'] + 4.4), (X + f0, c), (X, c)], closed=True, fill=False, hatch='///', lw=1.2))  # fmt: skip
        for x in (0, W - w):
            a.add_patch(Rectangle((X + x, c), w, t['tube'], fill=False, hatch='///', lw=1.2))
        a.add_patch(Rectangle((X, c + t['tube']), W, lid, fill=False, hatch='///', lw=1.2))
        size(a, (X + W + 6, 0), (X + W + 6, c), f'{c:g}', (5, 0))
        size(a, (X + W + 6, c), (X + W + 6, c + t['tube']), f"{t['tube']:g}", (5, 0))
        size(a, (X, 116), (X + W, 116), f'{W:g}', (0, 3))
        size(a, (X + f0, c + 5), (X + f0 + pl, c + 5), f'{pl:g}, pocket {pd:g} deep', (0, 3))
        X = 168
        a.text(X, 122, 'Port cap from inside', fontsize=10, weight='bold')
        a.add_patch(Rectangle((X, 30), W, W, fill=False, lw=1.3))
        px = (W - pw) / 2
        a.add_patch(Rectangle((X + px, 30 + f0), pw, pl, fill=False, lw=1.1))
        for x in t['port_x']:
            for s in (-1, 1):
                a.plot([X + x + s * 4.4] * 2, [30, 30 + f0], 'k--', lw=0.7)
        size(a, (X, 22), (X + px, 22), f'{px:g}', (0, -3.5))
        size(a, (X + px, 22), (X + px + pw, 22), f'{pw:g}', (0, -3.5))
        size(a, (X + W + 6, 30), (X + W + 6, 30 + f0), f'{f0:g}', (5, 0))
        a.text(X, 97, 'corners of the pocket R4 to R6', fontsize=9)
        lines = (
            'Tank',
            'Tube 60 x 60 x 3, EN AW-6060-T66, sawn and faced to 93. Port cap EN AW-6082-T6 from flat 60 x 15. Lid 60 x 60 x 3, EN AW-5754 or 6082.',
            'Four threads M4 through the back wall for the foot, 14.5 and 45.5 from the side, 41.5 and 61.5 above the lower edge. Dashed in the view from the front.',
            'Roughen all joints with grit 120, wipe with acetone, glue with toughened epoxy DP420, clamp for a night. Dip the four screws M4 x 8 of the foot in the same epoxy.',
            'Foot and claw: the printed foot no. 23 and the claw no. 25 of the pump M36P, Motors/made/M36P.pdf, with the screw M4 x 12. No rubber washers here.',
            'Test: 60 kPa below the air outside, both ports closed: after 10 minutes at least 55 are left.',
            '',
            'Foot of the valve',
            'ASA, printed lying on its side, 100 % filled. The same section as the foot of the pump: hook over one edge of the rail, claw no. 25 and screw M4 x 12 behind the other.',
            'The valve has two threads M4 in its underside, 25 x 18.6 apart, on a diagonal. Two screws M4 x 10 hold it. Which diagonal it is shows when it lies there: there are four holes.',
        )
        y = 0.36
        for i, q in enumerate(lines):
            fig.text(
                0.04,
                y,
                q,
                fontsize=12 if q in ('Tank', 'Foot of the valve') else 10,
                weight='bold' if q in ('Tank', 'Foot of the valve') else 'normal',
                wrap=True,
            )
            y -= 0.029
        k = FOOT
        a = flat(fig, [0.66, 0.42, 0.32, 0.46], (-16, 72), (-12, 66))
        a.text(0, 62, 'Foot of the valve: from the valve, and its section', fontsize=10, weight='bold')
        a.add_patch(Rectangle((0, 0), k['wide'], k['high'], fill=False, lw=1.3))
        for x, y0 in k['holes']:
            a.add_patch(Circle((x, y0), 2.25, fill=False, lw=1.1))
            a.add_patch(Circle((x, y0), 4.2, fill=False, lw=0.7, ls='--'))
        a.add_patch(Circle(k['claw'], 2.25, fill=False, lw=1.1))
        a.add_patch(Circle(k['claw'], 4.0, fill=False, lw=0.7))
        size(a, (0, 52), (k['wide'], 52), f"{k['wide']:g}", (0, 2.5))
        size(a, (k['holes'][0][0], -4), (k['holes'][1][0], -4), '25', (0, -2.5))
        size(a, (-5, k['holes'][0][1]), (-5, k['holes'][2][1]), '18.6', (-3, 0))
        size(a, (-10, 0), (-10, k['high']), f"{k['high']:g}", (-3, 0))
        a.text(
            1,
            -11,
            '4 holes 4.5, head 8.4 and 4.4 deep from the rail\nclaw: hole 4.5 at 18 and 4, head 8.4 from the valve, 4.4 deep',
            fontsize=8.5,
        )
        X = 50
        P = [(4.5, 0), (12.5, 0), (12.5, 47.5), (0, 47.5), (0, 40.5), (3.1, 40.5), (3.1, 43.3), (4.5, 43.3)]
        a.add_patch(Polygon([(X + x, y0) for x, y0 in P], closed=True, fill=False, hatch='///', lw=1.2))
        size(a, (X, 52), (X + 12.5, 52), '12.5', (0, 2.5))
        a.text(X + 14, 41, 'hook: 7 high,\n3.1 thick,\ngap 1.4 x 2.8', fontsize=8.5, va='center')
        pdf.savefig(fig)
        plt.close(fig)

        # 3 and on: the lists
        for i in range(0, len(F['lines']), 2):
            two = F['lines'][i : i + 2]
            fig = page('Vacuum: pieces in the order of the way', ' and '.join(r['machine'] for r in two) + '. Push them together in this order, from the pump to the tool.')  # fmt: skip
            for j, r in enumerate(two):
                a = fig.add_axes([0.04, 0.47 - 0.43 * j, 0.92, 0.41])
                a.axis('off')
                n = pumps(F, r['machine'])
                a.set_title(f"{r['machine']}: {n} pump{'s' if n > 1 else ''}, tool {r['tool']}, {r['outlets']} x {r['ends_at']}", fontsize=11, loc='left', weight='bold')  # fmt: skip
                body = [[x['no'], x['where'], x['to'], x['piece'], x['pieces'], f"{float(x['metres']):g}" if x['metres'] != '' else '', x['part_number'], x['note']] for x in R if x['machine'] == r['machine']]  # fmt: skip
                q = a.table(cellText=body, colLabels=['no', 'from', 'to', 'piece', 'pieces', 'm each', 'number', 'note'], loc='upper left', cellLoc='left', colWidths=[0.025, 0.1, 0.13, 0.17, 0.04, 0.045, 0.08, 0.41])  # fmt: skip
                q.auto_set_font_size(False)
                q.set_fontsize(8.5)
                q.scale(1, 1.25)
            pdf.savefig(fig)
            plt.close(fig)
        fig = page('How much air leaks into a machine', f'With the gauge of {GAUGE}: two sensors, and a hole of {HOLE:g} mm between them. Its block: Units/feeds.pdf')  # fmt: skip
        y = 0.86
        for t in GAUGE_RULES:
            q = textwrap.wrap(t, 170, subsequent_indent='    ')
            fig.text(0.04, y, '\n'.join(q), fontsize=10.5, va='top')
            y -= 0.03 + 0.017 * (len(q) - 1)
        a = fig.add_axes([0.04, y - 0.32, 0.5, 0.3])
        a.axis('off')
        D = (0.5, 1, 2, 3, 5, 7, 10, 15, 20)
        q = a.table(cellText=[[f'{d:g}', f'{d * 4000 / 101:.0f}', f'{leak(d):.1f}'] for d in D], colLabels=['B minus A, kPa', 'the same in mV', f'leak, L/min of the air outside, at {NEED:g} kPa'], loc='upper left', cellLoc='center', colWidths=[0.25, 0.25, 0.5])  # fmt: skip
        q.auto_set_font_size(False)
        q.set_fontsize(10)
        q.scale(1, 1.5)
        pdf.savefig(fig)
        plt.close(fig)


def made():
    """The pieces that are made here: name, pieces, material, page of SHEET. Also for the folder of solid models, partmodels.py."""
    n = str(len(rd('inputs/vacuum_lines.csv')))
    return [
        dict(part=f'vacuum_{k}', place='vacuum supply', pieces=n, material=m, drawing=FILE, page='2', note=t)
        for k, m, t in (
            ('tank_tube', 'EN AW-6060-T66', 'square tube 60 x 60 x 3'),
            ('tank_port_cap', 'EN AW-6082-T6', 'flat bar 60 x 15'),
            ('tank_lid', 'EN AW-5754-H22', 'sheet 3 mm'),
            ('valve_foot', 'ASA, printed', 'lying on its side, 100 % filled'),
        )
    ]


def solids(folder):
    """The pieces of made(), as STEP."""
    import FreeCAD
    import Part
    import math  # noqa: F401  its start wipes the names of this file
    from pathlib import Path

    V = FreeCAD.Vector
    box = lambda a, b: Part.makeBox(*(q - p for p, q in zip(a, b)), V(*a))  # noqa: E731
    t, k = TANK, FOOT
    W, c = t['wide'], t['cap']
    pw, pl, pd = t['pocket']
    cap = box((0, 0, 0), (W, W, c)).cut(box(((W - pw) / 2, (W - pl) / 2, c - pd), ((W + pw) / 2, (W + pl) / 2, c + 1)))
    for x in t['port_x']:
        cap = cap.cut(Part.makeCylinder(t['port'] / 2, (W - pl) / 2 + 2, V(x, -1, t['port_up']), V(0, 1, 0)))
    i = W - t['wall']
    tube = box((0, 0, 0), (W, W, t['tube'])).cut(box((t['wall'], t['wall'], -1), (i, i, t['tube'] + 1)))
    for x, z in THREADS:
        tube = tube.cut(Part.makeCylinder(1.65, 2 * t['wall'], V(x, i - 1, z - c), V(0, 1, 0)))
    P = [(4.5, 0), (12.5, 0), (12.5, 47.5), (0, 47.5), (0, 40.5), (3.1, 40.5), (3.1, 43.3), (4.5, 43.3)]
    w = [V(x, 0, z) for x, z in P]
    foot = Part.Face(Part.makePolygon(w + w[:1])).extrude(V(0, k['wide'], 0))
    hole = lambda y, z, d, a, b: Part.makeCylinder(d / 2, b - a, V(a, y, z), V(1, 0, 0))  # noqa: E731
    for y, z in k['holes']:
        foot = foot.cut(hole(y, z, 4.5, 4, 13)).cut(hole(y, z, 8.4, 4, 8.9))
    y, z = k['claw']
    foot = foot.cut(hole(y, z, 4.5, 4, 13)).cut(hole(y, z, 8.4, 8.1, 13))
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for name, s in (('vacuum_tank_tube', tube), ('vacuum_tank_port_cap', cap), ('vacuum_tank_lid', box((0, 0, 0), (W, W, t['lid']))), ('vacuum_valve_foot', foot)):  # fmt: skip
        assert s.isValid() and len(s.Solids) == 1, name
        s.exportStep(str(out / f'{name}.step'))
        print(name, round(s.Volume / 1000, 2), 'cm3')


def test():
    """Planted faults: each one has to be noticed."""
    import copy

    F = facts()
    R = rows(F)
    F['order'] = [dict(item=k, quantity=n) for k, n in need(R).items()]
    F['steps'] = {m: [dict(do=STEP)] for m in (GAUGE, *(r['machine'] for r in F['lines']))}
    for x in F['loops']:  # as the plan of the loops is with the hoses in it
        if 'air hose' not in x['what']:
            x['what'] = 'air hose, ' + x['what']
    free = errors(F)
    if free:
        print('the lists are not clean before a fault is planted:', *free, sep='\n  ')
        return 1

    def find(k, **w):
        return next(r for r in F_[k] if all(r[a] == b for a, b in w.items()))

    cases = {
        'a machine with a pump and no hose': lambda: F_['lines'].pop(),
        'a hose without a pump': lambda: F_['supply'].remove(find('supply', machine='N13')),
        'a cup without a fitting': lambda: F_['small'].update({('N03', 'push-in fitting G1/8 female, 6 mm hose'): 3}),
        'a cup that nobody orders': lambda: find('cups', machine='L-Issue-rack').update(how='', part_number=''),
        'screws into a rubber cup': lambda: find('cups', machine='L-Issue-rack').update(screws=2),
        'the wrong hose for the fitting': lambda: find('lines', machine='N11').update(hose='6x4'),
        'a tube too thick for the hose': lambda: find('lines', machine='N08').update(hose='6x4'),
        'a moving tool without a loop': lambda: F_['loops'].remove(find('loops', machine='N14', group='head')),
        'a loop cut off from the frame': lambda: F_['loops'].remove(find('loops', machine='N14', group='Y')),
        'a loop without the hose in it': lambda: find('loops', machine='N11', group='Z').update(what='camera'),
        'a loop without a place': lambda: find('loops', machine='N03', group='Y').update(result='OPEN: no room'),
        'a loop that kinks the hose': lambda: find('loops', machine='N17', group='arm').update(bend_mm='9.0'),
        'a board without the sensor': lambda: F_['board'].discard('N08'),
        'a hose so long that the tank is too small': lambda: find('lines', machine='N17').update(reserve_m='30'),
        'three pumps': lambda: find('supply', machine='N17').update(pump='3 x a pump'),
        'an assembly list without the hoses': lambda: F_['steps']['N17'].clear(),
        'a gauge without its block': lambda: F_['small'].pop((GAUGE, GAUGE_END)),
        'a T-piece missing on the order': lambda: find('order', item='T fitting, three hoses of 6 mm').update(
            quantity=3
        ),
        'no hose on the order': lambda: F_['order'].remove(find('order', item=HOSE['6x4'][0])),
    }
    missed = []
    for name, f in cases.items():
        F_ = copy.deepcopy(F)
        f()
        if not errors(F_):
            missed.append(name)
    print(f'{len(cases)} faults planted, {len(cases) - len(missed)} noticed', *missed, sep='\n  ')
    return bool(missed)


def main(a):
    if a == ['--test']:
        return test()
    if a[:1] == ['--solids'] and len(a) == 2:
        return solids(a[1])
    F = facts()
    R = rows(F)
    if not a:  # order and assembly lists are made after this list: only --check looks at them
        F |= dict(order=[], steps={})
    bad = errors(F)
    if a == ['--check']:
        if not TABLE.exists() or TABLE.read_text(encoding='utf-8') != text(R) or not SHEET.exists():
            bad.append('Electrical/vacuum_parts.csv is old: run design/src/vacuum.py')
    elif a:
        raise SystemExit(__doc__)
    else:
        TABLE.write_text(text(R), encoding='utf-8', newline='\n')
        draw(F, R)
    for r in F['lines'] if not a else ():
        print(
            f"{r['machine']:14} {pumps(F, r['machine'])} pumps, {metres(F, r):4} m to the tool, {after(F, r)[0]:.0f} kPa when the valve opens, {NEED:g} after {after(F, r)[1]:.1f} s"
        )
    print(
        f"{len(F['lines'])} machines hold by vacuum, {metre(R)} m of hose, tank {volume():.2f} L, {len(bad)} faults",
        *bad,
        sep='\n  ',
    )
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
