"""Casting sheet of the bed of the mill cell: mould, inserts, order, cure, tie rods and the sums behind them.

    python design/Mill/src/bed.py            writes ../bed/casting.pdf, inserts.csv and README.md
    python design/Mill/src/bed.py --check    reads them back and says what does not fit
    python design/Mill/src/bed.py --test     plants faults, and each has to be noticed

Every place comes from the model of the cell (../data), so the sheet cannot show another bed than the one that is drawn. The bed is cast
upside down on the granite plate of the workshop. Places are given in the mould: u along the long side, v from its rear wall, h up from the plate.
"""

import csv
import hashlib
import io
import math
import pathlib
import sys

sys.dont_write_bytecode = True
CELL = pathlib.Path(__file__).resolve().parents[1]
HERE = CELL / 'bed'
F = lambda v, n=1: f'{v:.{n}f}'.rstrip('0').rstrip('.') if '.' in f'{v:.{n}f}' else f'{v:.{n}f}'
AS, PITCH, D2, HEAD = 157.0, 2.0, 14.701, 20.75  # M16: area under tension, pitch, flank, mean circle below the nut
E_STEEL = 210000.0
ANCHOR = dict(off=12.0, end=24.0, screw=40.0, deep=8.0, head=4.0, count=7)  # M6 x 40 below the seats: two rows of seven
SPACE = 10.0  # least cover of casting beside an insert that does not come to the surface
KINDS = {  # insert: how it stands in the mould, how far it may be off, what measures it
    'Y rail seat': ('upper face down on the film. A screw M6 x 40 through the wall into each end, with a sleeve of {end} mm between, tightened by hand while the four spacers of {gap} mm lie between seat and core', 0.2, 'caliper: {span} mm between the outer edges of the two seats, at both ends'),
    'Y drive seat': ('on the core. Four screws M5 x 35 through the core from below into its own threads, heads 5 mm deep in the core', 0.3, 'caliper from the seats beside it'),
    'Tie rod anchor': ('on two waxed plugs of Ø18, {plug} mm long, each with a pin M16 of 20 mm that is screwed into its thread. A screw M6 x 45 through the end wall into its edge, with a sleeve of {side} mm between', 0.5, 'height gauge on the plate, square and steel rule'),
    'Foot nut': ('hangs on a greased screw M16 x 50 from a batten across the mould, pulled up against it. Tape over its lower end', 1.0, 'steel rule'),
}  # fmt: skip


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class Box:
    """A shape in the coordinates of the mould: the bed turned over round its long side."""

    def __init__(s, r, o):
        x0, y0, z0, x1, y1, z1 = (float(r[k]) for k in ('x0', 'y0', 'z0', 'x1', 'y1', 'z1'))
        s.r = float(r['r'] or 0) if r['shape'] == 'rod' else 0.0
        if s.r and x0 == x1:
            x0, x1 = x0 - s.r, x1 + s.r
        if s.r and y0 == y1:
            y0, y1 = y0 - s.r, y1 + s.r
        s.lo, s.hi = (x0 - o[0], o[1] - y1, o[2] - z1), (x1 - o[0], o[1] - y0, o[2] - z0)
        s.mid = [(a + b) / 2 for a, b in zip(s.lo, s.hi)]


def load():
    P = {r['name']: r for r in rows(CELL / 'data/parts.csv')}
    S = {}
    for r in rows(CELL / 'data/shapes.csv'):
        S.setdefault(r['name'], []).append(r)
    held = rows(CELL / 'data/held.csv')
    b = next(r for r in S['Bed'] if r['what'] == 'add')
    o = float(b['x0']), float(b['y1']), float(b['z1'])
    turn = lambda n, what='add': [Box(r, o) for r in S[n] if r['what'] == what]
    names = [r['part'] for r in held if r['by'] == 'Bed' and r['how'].startswith('cast in')]
    q = dict(
        size=turn('Bed')[0].hi, kg=float(P['Bed']['kg']), cuts=turn('Bed', 'cut'),
        inserts=[dict(name=n, item=P[n]['material'] if P[n]['make'] == 'buy' else f"{P[n]['size'].replace('x', ' x ')}, {P[n]['material']}", box=turn(n)[0]) for n in names],
        rods=[turn(n)[0] for n in S if n.split(' 0')[0].rstrip('0123456789 ') == 'Tie rod'],
        legs=[turn(n)[0] for n in ('Leg left', 'Leg right')], hollow=[turn(n, 'cut')[0] for n in ('Leg left', 'Leg right')],
        threads=[(*o_, r['size']) for r in rows(CELL / 'data/screws.csv') if r['parts'].split(' + ')[-1] in names for o_ in [(float(r['x']) - o[0], o[1] - float(r['y']))]],
        nuts=[r['how'] for r in held if base(r['by']) == 'Tie rod'],
        own={r['name']: float(r['value']) for r in rows(HERE / 'inputs.csv')}, why=rows(HERE / 'inputs.csv'),
    )  # fmt: skip
    return q


base = lambda n: n.rstrip('0123456789 ')


def pull(q, mu, torque=None):
    """Newton in the rod for a torque on its nut."""
    t = torque or q['own']['torque_Nm']
    return 1000 * t / (PITCH / (2 * math.pi) + mu * (0.577 * D2 + HEAD / 2))


def sums(q):
    o = q['own']
    low, high = pull(q, o['mu_high'], o['torque_Nm'] * (1 - o['torque_error'])), pull(q, o['mu_low'], o['torque_Nm'] * (1 + o['torque_error']))  # fmt: skip
    mid = pull(q, (o['mu_low'] + o['mu_high']) / 2)
    bar = next(i['box'] for i in q['inserts'] if base(i['name']) == 'Tie rod anchor')
    top = min(r.lo[2] for r in q['rods'])  # above the beam: the end of the rod, 17 mm of nut and washer below it
    free = bar.lo[2] - top - 20
    area = (bar.hi[0] - bar.lo[0]) * (bar.hi[1] - bar.lo[1]) - 2 * math.pi / 4 * 18**2
    leg, hol = q['legs'][0], q['hollow'][0]
    tube = (leg.hi[0] - leg.lo[0]) * (leg.hi[1] - leg.lo[1]) - (hol.hi[0] - hol.lo[0]) * (hol.hi[1] - hol.lo[1])
    fill = (hol.hi[0] - hol.lo[0]) * (hol.hi[1] - hol.lo[1]) - 2 * math.pi / 4 * 17.2**2
    share = tube * E_STEEL / (tube * E_STEEL + fill * o['stiff_MPa'])  # the filling of the leg stands on the bed as well
    long = mid * free / (E_STEEL * AS)
    return dict(
        low=low, high=high, mid=mid, rod=high / AS, bar=2 * high / area, leg=share * 2 * high / tube, free=free, long=long,
        angle=360 * long / PITCH, strip=0.577 * 275 * math.pi * 13.5 * 0.75 * (bar.hi[2] - bar.lo[2]),
        resin=q['kg'] * (1 + o['waste']) * o['resin_share'], sand=q['kg'] * (1 + o['waste']) * (1 - o['resin_share']),
        mixes=math.ceil(q['kg'] * (1 + o['waste']) / o['batch_kg']),
        thread=bar.hi[2] - bar.lo[2],
    )  # fmt: skip


def words(q):
    """What the lines of the table need: distances between seats, core and walls."""
    R = sorted((i['box'] for i in q['inserts'] if base(i['name']) == 'Y rail seat'), key=lambda b: b.lo[0])
    core = max((c for c in q['cuts'] if not c.r and c.lo[1] < 0 and c.hi[1] > q['size'][1]), key=lambda c: c.hi[2])
    bar = next(i['box'] for i in q['inserts'] if base(i['name']) == 'Tie rod anchor')
    return dict(
        end=F(R[0].lo[1]), gap=F(core.lo[0] - R[0].hi[0]), gap2=F(R[1].lo[0] - core.hi[0]), span=F(R[1].hi[0] - R[0].lo[0]),
        plug=F(bar.lo[2]), side=F(min(bar.lo[0], q['size'][0] - bar.hi[0])), core=core,
    )  # fmt: skip


def table(q):
    w, out = words(q), []
    for n, i in enumerate(q['inserts'], 1):
        b, (how, off, tool) = i['box'], KINDS[base(i['name'])]
        out.append(
            dict(no=n, insert=i['name'], item=i['item'], u_mm=F(b.mid[0]), v_mm=F(b.mid[1]), h_from=F(b.lo[2]), h_to=F(b.hi[2]), long_u=F(b.hi[0] - b.lo[0]), long_v=F(b.hi[1] - b.lo[1]),
                 off_by_mm=F(off), stands=how.format(**w), measure=tool.format(**w), measured='', name_and_date='')
        )  # fmt: skip
    return out


def anchors(q):
    """The screws M6 x 40 below each seat, as boxes."""
    a, out = ANCHOR, []
    for i in q['inserts']:
        if not base(i['name']).endswith('seat'):
            continue
        b = i['box']
        off = a['off'] if b.hi[0] - b.lo[0] < 60 else 3 * a['off']
        step = (b.hi[1] - b.lo[1] - 2 * a['end']) / (a['count'] - 1)
        for s in (-1, 1):
            for k in range(a['count']):
                u, v = b.mid[0] + s * off, b.lo[1] + a['end'] + k * step
                out.append((i['name'], u, v, b.hi[2] - a['deep'], b.hi[2] - a['deep'] + a['screw'] + a['head']))
    return out


def gap(a, b):
    return math.sqrt(sum(max(0.0, b.lo[k] - a.hi[k], a.lo[k] - b.hi[k]) ** 2 for k in range(3)))


def faults(q):
    o, bad, L = q['own'], [], q['size']
    for k, side in ((0, 'plate_long_mm'), (1, 'plate_wide_mm')):
        need = L[k] + 2 * o['wall_mm']
        if need > o[side] - 20:
            bad.append(f'the mould is {F(need)} mm wide and the granite plate {F(o[side])}: less than 10 mm stay on each side')
    I = q['inserts']
    kinds = {base(i['name']) for i in I}
    bad += [f'no line says how the insert {k} stands in the mould' for k in kinds - set(KINDS)]
    bad += [f'the model has no insert {k} any more' for k in set(KINDS) - kinds]
    if bad and set(KINDS) != kinds:
        return bad
    for i in I:
        b, k = i['box'], base(i['name'])
        if min(b.lo[0], L[0] - b.hi[0]) < SPACE or min(b.lo[1], L[1] - b.hi[1]) < 8:
            bad.append(f"{i['name']} has less than {F(SPACE)} mm of casting beside it")
        if k == 'Y rail seat' and abs(b.lo[2]) > 0.01:
            bad.append(f"{i['name']} does not lie on the plate, {F(b.lo[2])} mm are below it")
        if k == 'Foot nut' and abs(b.hi[2] - L[2]) > 0.01:
            bad.append(f"{i['name']} is not flush with the underside of the bed")
        for j in I:
            if j is not i and gap(b, j['box']) < 3 * o['grain_mm']:
                bad.append(f"no sand of {F(o['grain_mm'])} mm gets between {i['name']} and {j['name']}")
        if k == 'Y drive seat' and abs(b.lo[2] - words(q)['core'].hi[2]) > 0.01:
            bad.append('the drive seat does not lie on the core')
    w = words(q)
    if w['gap'] != w['gap2']:
        bad.append(f"the spacers between seats and core are not alike: {w['gap']} and {w['gap2']}")
    for n, u, v, h0, h1 in anchors(q):
        near = min((math.dist((u, v), t[:2]) for t in q['threads']), default=99)
        if near < 8:
            bad.append(f'an anchor screw of {n} meets a thread of the model, {near:.1f} mm between their middles')
        if h1 > L[2] - SPACE:
            bad.append(f'the anchor screws of {n} come through the underside')
    s = sums(q)
    if s['rod'] > 0.75 * o['proof_MPa']:
        bad.append(f"the tie rods get {s['rod']:.0f} N/mm2, more than three quarters of {F(o['proof_MPa'])}")
    if s['strip'] < 1.25 * o['proof_MPa'] * AS:
        bad.append(f"the thread in the anchor strips at {s['strip'] / 1000:.0f} kN, before the rod is at {o['proof_MPa'] * AS / 1000:.0f} kN")
    for k, where in (('bar', 'over the anchor bar'), ('leg', 'below the leg')):
        if s[k] * o['safety'] > o['strong_MPa']:
            bad.append(f"the casting gets {s[k]:.0f} N/mm2 {where}, it bears {F(o['strong_MPa'])} and shall have a margin of {F(o['safety'])}")
    if s['low'] < 30000:
        bad.append(f"a tie rod may hold with {s['low'] / 1000:.0f} kN only, the frame of the cell counts on 30")
    if o['batch_kg'] * 5 > 200:
        bad.append('a mix is too large for one person and a drill')
    if o['load_days'] * 24 < o['demould_h']:
        bad.append('the bed would carry load before it leaves its mould')
    if any(f"with {F(o['torque_Nm'])} Nm" not in how for how in q['nuts']) or not q['nuts']:
        bad.append('the model names another torque for the tie rods')
    return sorted(set(bad))


def steps(q):
    o, s, w = q['own'], sums(q), words(q)
    n = sum(1 for i in q['inserts'] if base(i['name']).endswith('seat')) * 2 * ANCHOR['count']
    return [
        f"Make all inserts of the table. Drill and tap {n} blind threads M6 in the undersides of the three seats: two rows of {ANCHOR['count']} in each, the first {F(ANCHOR['end'])} mm from an end, {F(ANCHOR['off'])} mm beside the middle in the rail seats and {F(3 * ANCHOR['off'])} mm in the drive seat, 8 mm of thread in the rail seats and 6 in the drive seat. Turn a screw M6 x 40 into each until it sits tight.",
        'Rub all steel that will touch the casting with paper of grain 80, wash it with alcohol, touch it with clean gloves only. Fill the threads that stay open with mould wax.',
        f"Clean the granite plate, lay polyester film of 0.1 mm on it without a fold, wax walls, core and plugs twice. Screw the four walls together, {F(q['size'][0])} x {F(q['size'][1])} x {F(q['size'][2])} mm inside, both diagonals alike within 0.5 mm. Set them on the film and seal them outside with modelling clay.",
        f"Screw the drive seat on the core ({F(w['core'].hi[0] - w['core'].lo[0])} x {F(w['core'].hi[2])} mm, as long as the mould is wide, of three strips with the middle one as a wedge) and set both in the middle of the mould.",
        f"Lay the rail seats on the film, set the four spacers of {w['gap']} mm between them and the core, turn the end screws hand tight, take the spacers out. The seats have to lie flat by their own weight: feeler gauge of {F(o['rough_mm'], 2)} mm below them all round.",
        'Set the two anchor bars on their plugs and screw them to the end walls. Screw the two battens with the foot nuts across the mould.',
        'Measure every line of inserts.csv, write the values in, sign. Take pictures. **Only now mix.**',
        f"Room, sand and plate have {F(o['warm_C'])} °C or more for a day. Mix {s['mixes']} times {F(o['batch_kg'])} kg at most: {s['resin']:.1f} kg of resin with its hardener and {s['sand']:.0f} kg of dry sand in all. Resin and hardener first, two minutes, then the sand. Each mix is in the mould within {F(o['pot_min'])} minutes, and the next one goes on while it is still wet.",
        f"Pour in layers of {F(o['layer_mm'])} mm. Push the first one with a stick below the seats, between their screws and round the plugs. Shake the walls with a sander without paper until no more bubbles come. Strike the last layer off along the walls: this is the underside.",
        f"Leave it alone for {F(o['demould_h'])} hours. Take out all screws that go through walls, battens and core, then battens and walls. Lift the bed by two eye bolts M16 in the foot nuts of one long side: it weighs {q['kg']:.0f} kg, so hoist or four people. Turn it over on wood, pull the wedge, the core and the plugs.",
        f"Write the date on it. It carries load after {F(o['load_days'])} days at 20 °C, not before.",
        f"Test: clean the plate, lay the bed on it as it was cast, without film. A feeler gauge of {F(o['rough_mm'], 2)} mm does not go below a rail seat at any place, and the bed does not rock. If it does: the rail concerned is set on epoxy with steel, on the same plate, as the rails of the beam are. More than 0.3 mm: cast again.",
    ]


def rods_text(q):
    o, s = q['own'], sums(q)
    return [
        'Legs and beam are filled and cured before. The layer of filled epoxy between bed and legs sets for a day under their own weight.',
        f"Oil thread and washer, put the hard washers below the nuts. Turn each rod into its anchor bar until it is flush below ({F(s['thread'])} mm of thread), then the nuts by hand.",
        f"Torque wrench 20 to 200 Nm with a socket of 24. Tighten crosswise in three steps: 40, 80, {F(o['torque_Nm'])} Nm. That is {s['mid'] / 1000:.0f} kN in each rod, between {s['low'] / 1000:.0f} and {s['high'] / 1000:.0f} with the friction of an oiled thread from {F(o['mu_low'], 2)} to {F(o['mu_high'], 2)}.",
        f"Cross-check by the angle: from the first 40 Nm to the last step a nut turns by about {s['angle'] * (1 - 40 / o['torque_Nm']):.0f} degrees, because the rod gets {s['long'] * (1 - 40 / o['torque_Nm']):.2f} mm longer. Less than half of that: the thread rubs, oil it again. More than twice: the anchor gives way, stop.",
        f"An indicator of 0.001 mm on the bed, against the foot of the leg, watches the first time: more than 0.1 mm of way in ten minutes at {F(o['torque_Nm'])} Nm says that the casting is still soft. Loosen the nuts and wait another week.",
        f"Again {F(o['torque_Nm'])} Nm after a day and after a week, because resin creeps (usual practice).",
    ]


def text_of(L):
    f = io.StringIO()
    w = csv.DictWriter(f, list(L[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(L)
    return f.getvalue()


def readme(q):
    o, s, w = q['own'], sums(q), words(q)
    line = lambda k: next(r for r in q['why'] if r['name'] == k)
    usual = '\n'.join(f"| {r['name']} | {r['value']} {r['unit']} | {r['why']} |" for r in q['why'] if r['basis'] == 'usual')
    nl = '\n'
    return f"""# Bed of the mill cell: casting sheet

Written by `python design/Mill/src/bed.py` from the model of the cell. `--check` reads it back, `--test` plants faults. Nothing has been cast yet: places and forces are calculated, the values in the last table are usual practice.

| File | What |
|---|---|
| [casting.pdf](casting.pdf) | The mould from above with all inserts, the two sections that matter, the table of places |
| [inserts.csv](inserts.csv) | {len(q['inserts'])} inserts with place, limit and tool, and empty columns for what was measured |
| [inputs.csv](inputs.csv) | Every number that does not come from the model, with its reason |

The bed is one casting of {q['kg']:.0f} kg, {F(q['size'][0])} x {F(q['size'][1])} x {F(q['size'][2])} mm. It is cast **upside down on the granite plate of the workshop** ({F(o['plate_long_mm'])} x {F(o['plate_wide_mm'])} mm, grade 1), so the plate makes the two rail seats flat and level with each other. No other setting tool is needed: four spacers of {w['gap']} mm, a height gauge, a caliper and a feeler gauge do the rest. The rail setting jig of the line does not exist yet when this cell is built, and nothing here waits for it.

**When:** together with the other parts of the mill cell, at the latest {F(o['load_days'])} days before the cell is put together. The inserts go into the mould first and the casting is poured round them, see build/sequence.csv.

## The mould

- Four walls of coated plywood of {F(o['wall_mm'])} mm, {F(q['size'][2])} mm high, outside {F(q['size'][0] + 2 * o['wall_mm'])} x {F(q['size'][1] + 2 * o['wall_mm'])} mm: it fits on the plate.
- Holes of 7 mm in the long walls for the end screws of the rail seats, 6 mm above the plate, and in the end walls for the anchor bars, {F(float(w['plug']) + 12.5)} mm above it. The play lets the seats lie down flat.
- A thread M6, 12 deep, in the middle of both ends of each rail seat and in the outer edge of each anchor bar.
- Core, four plugs, two battens and four spacers as the steps say. All of it is used once.

## Casting

{nl.join(f'{n}. {t}' for n, t in enumerate(steps(q), 1))}

## The tie rods

{nl.join(f'{n}. {t}' for n, t in enumerate(rods_text(q), 1))}

| Sum | Value | Limit |
|---|---:|---:|
| Pull of the rod at the least friction | {s['rod']:.0f} N/mm² | {F(o['proof_MPa'])}, class 8.8 |
| Thread in the anchor bar strips at | {s['strip'] / 1000:.0f} kN | the rod yields at {o['proof_MPa'] * AS / 1000:.0f} kN |
| Casting over the anchor bar | {s['bar']:.0f} N/mm² | {F(o['strong_MPa'])}, usual value for a hand made casting |
| Casting below the leg, with the filling of the leg taking its part | {s['leg']:.0f} N/mm² | the same |
| Longer by, over {s['free']:.0f} mm | {s['long']:.2f} mm | |

## Safety

Resin and hardener burn the skin and can make it allergic for good: gloves of nitrile, long sleeves, goggles, moving air. The dust of quartz sand harms the lungs: mask P3 while it is poured and mixed. A mix that gets hot in its bucket goes outside, on stone. The bed is lifted by a hoist, nobody reaches below it.

## Values from usual practice

No maker of the resin is chosen. Its sheet decides over these values, and it is read before the first mix:

| Name | Value | What |
|---|---:|---|
{usual}
"""


def fingerprint(q):
    return hashlib.sha256((text_of(table(q)) + repr(sums(q)) + repr(anchors(q)) + repr(steps(q))).encode()).hexdigest()[:16]


def draw(q, to):
    import fitz

    mm = 72 / 25.4
    doc = fitz.open()
    pg = doc.new_page(width=420 * mm, height=297 * mm)
    L, o, w = q['size'], q['own'], words(q)
    GREY, STEEL, SAND, WOOD = (0.45,) * 3, (0.80, 0.86, 0.94), (0.95, 0.93, 0.87), (0.90, 0.78, 0.60)
    P = lambda x, y: fitz.Point(x * mm, y * mm)

    def box(x0, y0, x1, y1, fill=None, dash=None, wide=0.7, col=(0, 0, 0)):
        pg.draw_rect(fitz.Rect(min(x0, x1) * mm, min(y0, y1) * mm, max(x0, x1) * mm, max(y0, y1) * mm), color=col, fill=fill, width=wide, dashes=dash)

    def say(x, y, t, size=7.0, col=(0, 0, 0), bold=False, mid=False):
        f = 'hebo' if bold else 'helv'
        n = fitz.get_text_length(t, f, size) / mm
        pg.insert_text(P(x - n / 2 if mid else x, y), t, fontname=f, fontsize=size, color=col)

    def line(a, b, wide=0.4, col=GREY, dash=None):
        pg.draw_line(P(*a), P(*b), color=col, width=wide, dashes=dash)

    def dim(a, b, y, t, up=1):
        """A size along the sheet."""
        line((a, y), (b, y))
        for x in (a, b):
            line((x, y - 1.2), (x, y + 1.2))
        say((a + b) / 2, y - 0.8, t, 6, GREY, mid=True)

    say(12, 14, 'Mill cell, bed: the mould from above, casting upside down on the granite plate', 13, bold=True)
    say(12, 19, 'Scale 1:4. u along the long side, v from the rear wall, h up from the plate. The numbers are the lines of the table.', 7)
    # ---- plan
    k, X0, Y0 = 0.25, 22.0, 32.0
    at = lambda u, v: (X0 + u * k, Y0 + v * k)
    W = o['wall_mm']
    box(*at(-W, -W), *at(L[0] + W, L[1] + W), WOOD)
    box(*at(0, 0), *at(L[0], L[1]), SAND)
    c = w['core']
    box(*at(c.lo[0], 0), *at(c.hi[0], L[1]), WOOD)
    say(c.mid[0] * k + X0, at(0, L[1])[1] - 1, 'core', 6, mid=True)
    for i in q['inserts']:  # the screws that hold the rail seats and the bars through the walls
        b = i['box']
        if base(i['name']) == 'Y rail seat':
            line(at(b.mid[0], -W - 6), at(b.mid[0], b.lo[1] + 8), 1.0, (0.2, 0.2, 0.2))
            line(at(b.mid[0], b.hi[1] - 8), at(b.mid[0], L[1] + W + 6), 1.0, (0.2, 0.2, 0.2))
        if base(i['name']) == 'Tie rod anchor':
            left = b.mid[0] < L[0] / 2
            line(at(-W - 6 if left else L[0] + W + 6, b.mid[1]), at(b.lo[0] + 7 if left else b.hi[0] - 7, b.mid[1]), 1.0, (0.2, 0.2, 0.2))
    for n, i in enumerate(q['inserts'], 1):
        b = i['box']
        if b.r:
            pg.draw_circle(P(*at(b.mid[0], b.mid[1])), b.r * k * mm, color=(0, 0, 0), fill=STEEL, width=0.7)
            pg.draw_circle(P(*at(b.mid[0], b.mid[1])), 8 * k * mm, color=(0, 0, 0), width=0.4)
            u0 = -W - 34 if b.mid[0] < L[0] / 2 else L[0] + W + 12
            line(at(b.mid[0], b.mid[1]), at(u0 + (26 if u0 < 0 else -2), b.mid[1]))
            say(at(u0, 0)[0], at(0, b.mid[1])[1] + 1, str(n), 9, bold=True)
        else:
            box(*at(b.lo[0], b.lo[1]), *at(b.hi[0], b.hi[1]), STEEL)
            if b.hi[1] - b.lo[1] > 300:
                say(*at(b.mid[0], b.mid[1]), str(n), 9, bold=True, mid=True)
            else:
                v = b.hi[1] + 26
                say(at(b.mid[0], 0)[0], at(0, v)[1], str(n), 9, bold=True, mid=True)
    for p in q['rods']:
        pg.draw_circle(P(*at(p.mid[0], p.mid[1])), 9 * k * mm, color=(0, 0, 0), fill=WOOD, width=0.5)
    for _, u, v, _, _ in anchors(q):
        pg.draw_circle(P(*at(u, v)), 3 * k * mm, color=GREY, width=0.4)
    for u in sorted({i['box'].mid[0] for i in q['inserts'] if i['box'].r}):
        box(*at(u - 30, -W), *at(u + 30, L[1] + W), None, '[3 2] 0', 0.5, GREY)
    say(at(L[0] / 2, 0)[0], at(0, -W)[1] - 6.2, 'rear wall (v 0)', 6, GREY, mid=True)
    dim(at(0, 0)[0], at(L[0], 0)[0], at(0, -W)[1] - 2.5, f'{F(L[0])} inside')
    R = sorted((i['box'] for i in q['inserts'] if base(i['name']) == 'Y rail seat'), key=lambda b: b.lo[0])
    y = at(0, L[1] + W)[1] + 5
    dim(at(R[0].lo[0], 0)[0], at(R[1].hi[0], 0)[0], y + 5, f"{w['span']} between the outer edges")
    dim(at(R[0].hi[0], 0)[0], at(c.lo[0], 0)[0], y, f"spacer {w['gap']}")
    dim(at(c.hi[0], 0)[0], at(R[1].lo[0], 0)[0], y, f"spacer {w['gap']}")
    # ---- sections
    top = y + 17
    say(12, top, 'Section along u, all inserts one behind the other. Scale 1:4', 8, bold=True)
    base_y = top + 6 + L[2] * k
    sec = lambda u, h: (X0 + u * k, base_y - h * k)
    box(*sec(-W, 0), *sec(L[0] + W, L[2]), WOOD)
    box(*sec(0, 0), *sec(L[0], L[2]), SAND)
    box(*sec(c.lo[0], 0), *sec(c.hi[0], c.hi[2]), WOOD)
    for i in q['inserts']:
        box(*sec(i['box'].lo[0], i['box'].lo[2]), *sec(i['box'].hi[0], i['box'].hi[2]), STEEL)
    bar = next(i['box'] for i in q['inserts'] if base(i['name']) == 'Tie rod anchor')
    for p in {round(p.mid[0], 1) for p in q['rods']}:
        box(*sec(p - 9, 0), *sec(p + 9, bar.lo[2]), WOOD)
    for _, u, _, h0, h1 in {(0, a[1], 0, a[3], a[4]) for a in anchors(q)}:
        line(sec(u, h0), sec(u, h1), 1.0, (0.3, 0.3, 0.3))
    box(X0 - 12, base_y, X0 + L[0] * k + 12, base_y + 6, (0.7, 0.7, 0.72))
    say(X0 + L[0] * k / 2, base_y + 4.3, f"granite plate {F(o['plate_long_mm'])} x {F(o['plate_wide_mm'])}, film of 0.1 mm on it", 7, mid=True)
    # ---- detail of anchor and foot nut, 1:1.25
    dx, dy, m = 290.0, 184.0, 0.72
    say(262, dy - (L[2] + 18) * m - 3, 'Anchor bar, plug and foot nut. Scale 1:1.4', 8, bold=True)
    det = lambda u, h: (dx + u * m, dy - h * m)
    box(*det(-W, 0), *det(0, L[2]), WOOD)
    box(*det(0, 0), *det(95, L[2]), SAND, wide=0.3)
    nut = min((i['box'] for i in q['inserts'] if base(i['name']) == 'Foot nut'), key=lambda b: b.lo[0])
    p = min(q['rods'], key=lambda p: p.mid[0]).mid[0]
    box(*det(p - 9, 0), *det(p + 9, bar.lo[2]), WOOD)
    box(*det(bar.lo[0], bar.lo[2]), *det(bar.hi[0], bar.hi[2]), STEEL)
    box(*det(p - 8, bar.lo[2]), *det(p + 8, bar.lo[2] + 20), WOOD, '[2 1.5] 0', 0.5)
    box(*det(nut.lo[0], nut.lo[2]), *det(nut.hi[0], nut.hi[2]), STEEL)
    box(*det(-W, L[2]), *det(80, L[2] + 18), WOOD)
    box(*det(nut.mid[0] - 8, L[2] - 30), *det(nut.mid[0] + 8, L[2] + 18), None, '[2 1.5] 0', 0.5)
    h = bar.mid[2]
    line(det(-W - 6, h), det(bar.lo[0] + 12, h), 1.2, (0.2, 0.2, 0.2))
    line(det(-40, 0), det(110, 0), 1.2, (0, 0, 0))
    for u, hh, t in (
        (99, L[2] + 8, 'batten'), (99, nut.mid[2] + 4, f"foot nut, h {F(nut.lo[2])} to {F(nut.hi[2])}, screw M16 x 50 greased"),
        (99, h, f"anchor bar, h {F(bar.lo[2])} to {F(bar.hi[2])}, screw M6 x 45"), (99, bar.lo[2] / 2, f'plug of 18, {F(bar.lo[2])} long, waxed, pin M16 x 20'), (99, 2, 'plate'),
    ):  # fmt: skip
        say(*det(u, hh), t, 6.5)
    # ---- table
    T = table(q)
    y = 32.0
    x = [262, 270, 306, 322, 337, 352, 367, 382]
    say(262, 25, 'Inserts and their places, mm', 8, bold=True)
    for a, t in zip(x, ('no', 'insert', 'u', 'v', 'h from', 'h to', 'off by', 'measured')):
        say(a, y, t, 6.5, bold=True)
    for r in T:
        y += 4.4
        line((262, y - 3.1), (408, y - 3.1), 0.3)
        for a, t in zip(x, (r['no'], r['insert'], r['u_mm'], r['v_mm'], r['h_from'], r['h_to'], r['off_by_mm'])):
            say(a, y, str(t), 6.5)
    line((262, y + 1.3), (408, y + 1.3), 0.3)
    # ---- words
    s = sums(q)
    notes = [
        f"{q['kg']:.0f} kg of mineral casting: {s['resin']:.1f} kg epoxy with hardener, {s['sand']:.0f} kg dry quartz sand, {s['mixes']} mixes. {len(anchors(q))} anchor screws M6 x 40 in the seats (small circles).",
        f"Out of the mould after {F(o['demould_h'])} hours, load after {F(o['load_days'])} days at 20 °C (usual practice, the sheet of the resin decides).",
        f"Test: on the clean plate without film, no feeler gauge of {F(o['rough_mm'], 2)} mm goes below a rail seat.",
        f"Tie rods M16, class 8.8: {F(o['torque_Nm'])} Nm, thread and washer oiled, crosswise in three steps, again after a day and after a week. About {s['mid'] / 1000:.0f} kN each.",
        'All steps, the sums and the rules for resin and dust: README.md beside this sheet.',
    ]
    yy = 205.0
    say(262, yy, 'Notes', 8, bold=True)
    for t in notes:
        r = fitz.Rect(262 * mm, (yy + 1.5) * mm, 408 * mm, (yy + 24) * mm)
        left = pg.insert_textbox(r, t, fontname='helv', fontsize=7.2)
        yy += (r.height - left) / mm + 1.2
    box(8, 8, 412, 289)
    box(262, 262, 412, 289)
    say(265, 268, 'Assembler, mill cell: bed, casting sheet', 9, bold=True)
    say(265, 273.5, 'Issue A. Not released: checked by calculation only, to be signed by a competent person.', 6.5)
    say(265, 279, 'mould measured by, date:', 6.5)
    say(340, 279, 'poured by, date:', 6.5)
    say(265, 285.5, f'made from the model by bed.py, {fingerprint(q)}', 6, GREY)
    doc.set_metadata(dict(title='Mill cell, casting sheet of the bed', subject=fingerprint(q), creationDate='', modDate=''))
    doc.save(to, garbage=3, deflate=True, no_new_id=True)


FILES = {'inserts.csv': lambda q: text_of(table(q)), 'README.md': readme}


def look(q, at=HERE):
    import fitz

    bad = faults(q)
    if any('no line says how' in t or 'has no insert' in t for t in bad):
        return bad
    for name, make in FILES.items():
        f = at / name
        if not f.exists() or f.read_text(encoding='utf-8') != make(q):
            bad.append(f'{name} is old')
    f = at / 'casting.pdf'
    if not f.exists():
        return [*bad, 'there is no casting.pdf']
    with fitz.open(f) as doc:
        if doc.metadata['subject'] != fingerprint(q):
            bad.append('casting.pdf is old')
        seen = ' '.join(doc[0].get_text().split())
    bad += [f"the sheet does not show {r['insert']}" for r in table(q) if r['insert'] not in seen]
    return bad


def test(q):
    import copy

    def own(name, v):
        return lambda q: q['own'].update({name: v})

    def move(name, k, by):
        def go(q):
            b = next(i['box'] for i in q['inserts'] if i['name'] == name)
            b.lo, b.hi = [v + by * (n == k) for n, v in enumerate(b.lo)], [v + by * (n == k) for n, v in enumerate(b.hi)]
            b.mid = [(u + v) / 2 for u, v in zip(b.lo, b.hi)]

        return go

    planted = [
        ('a smaller granite plate', own('plate_wide_mm', 500), 'the granite plate'),
        ('a rail seat 1 mm above the plate', move('Y rail seat', 2, 1), 'does not lie on the plate'),
        ('a rail seat 3 mm further to the side', move('Y rail seat', 0, 3), 'spacers between seats and core'),
        ('the drive seat 2 mm above the core', move('Y drive seat', 2, 2), 'does not lie on the core'),
        ('a foot nut deep in the casting', move('Foot nut', 2, -4), 'not flush with the underside'),
        ('an anchor bar at the wall', move('Tie rod anchor', 0, -15), 'casting beside it'),
        ('an anchor bar that touches the foot nut', move('Tie rod anchor', 2, 5), 'gets between'),
        ('a new insert that no line knows', lambda q: q['inserts'].append(dict(name='Pipe', item='pipe', box=copy.deepcopy(q['inserts'][0]['box']))), 'how the insert Pipe'),
        ('no tie rod anchors any more', lambda q: q.update(inserts=[i for i in q['inserts'] if not i['name'].startswith('Tie rod')]), 'has no insert Tie rod anchor'),
        ('a thread of a rail at an anchor screw', lambda q: q['threads'].append((*[(a[1] + 1, a[2]) for a in anchors(q)][0], 'M5')), 'meets a thread'),
        ('200 Nm on the tie rods', own('torque_Nm', 200), 'more than three quarters'),
        ('60 Nm on the tie rods', own('torque_Nm', 60), 'counts on 30'),
        ('a softer casting', own('strong_MPa', 40), 'shall have a margin'),
        ('a filling of the legs that carries nothing', own('stiff_MPa', 1), 'below the leg'),
        ('an anchor bar of 10 mm', lambda q: [setattr(i['box'], 'hi', [*i['box'].hi[:2], i['box'].lo[2] + 10]) for i in q['inserts'] if i['name'].startswith('Tie rod')], 'strips at'),
        ('load on the first day', own('load_days', 0.5), 'before it leaves its mould'),
        ('a bed that is 20 mm longer', lambda q: q.update(size=(q['size'][0] + 20, *q['size'][1:])), 'is old'),
        ('another torque than the model', own('torque_Nm', 125), 'names another torque'),
    ]  # fmt: skip
    good = 0
    for what, change, word in planted:
        p = copy.deepcopy(q)
        change(p)
        seen = any(word in t for t in look(p))
        good += seen
        print(f"  {'yes' if seen else 'NO '} {what}")
    sound = not look(q)
    print(f"  {'yes' if sound else 'NO '} the bed as it is has no fault")
    print(f'{good} of {len(planted)} planted faults noticed')
    return not (sound and good == len(planted))


def main(args):
    q = load()
    if '--test' in args:
        return test(q)
    if '--check' not in args:
        bad = faults(q)
        if bad:
            print(*bad, sep='\n')
            return 1
        for name, make in FILES.items():
            (HERE / name).write_text(make(q), encoding='utf-8', newline='\n')
        draw(q, HERE / 'casting.pdf')
    bad, s = look(q), sums(q)
    print(*bad, sep='\n', end='\n' if bad else '')
    print(f"bed: {q['kg']:.0f} kg, {len(q['inserts'])} inserts, {len(anchors(q))} anchor screws, tie rods {s['low'] / 1000:.0f} to {s['high'] / 1000:.0f} kN at {F(q['own']['torque_Nm'])} Nm, {len(bad)} faults")  # fmt: skip
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
