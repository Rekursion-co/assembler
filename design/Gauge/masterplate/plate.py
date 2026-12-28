"""Sheet, inspection lines and instructions of the master plate: what the gauge cell compares bores and depths with.

    python design/Gauge/masterplate/plate.py            writes drawing.pdf, inspection.csv and README.md. Needs FreeCAD
    python design/Gauge/masterplate/plate.py --check    reads them back and says what does not fit. Needs no FreeCAD
    python design/Gauge/masterplate/plate.py --test     plants faults, and each has to be noticed

The shape comes from the job of the cell (../src/program.py, masters()), so the sheet cannot show another plate than the one that the moves
were played with. The plate is no body of the cell: it lies loose on the Master stand, like a part.
"""

import csv
import hashlib
import io
import math
import pathlib
import sys

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
CELL = HERE.parent
sys.path[:0] = [str(CELL.parent / 'Control'), str(CELL / 'src'), str(CELL.parent / 'src')]

STEEL = 7.85e-6  # kg/mm3
F = lambda v, n=4: f'{v:.{n}f}'.rstrip('0').rstrip('.')
FILES = 'inspection.csv', 'README.md'


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def load():
    """All that the sheet hangs on: the job, the stand, the numbers of the cell and those of the plate."""
    import program  # before the cell: that one puts the folder of another cell in front
    import cell

    p = program.masters()
    # how low the arm brings the plate over the ball, so where in the bores the ball touches
    first = next(i for i, r in enumerate(p.rows) if r['what'] == 'touches the ring')
    low = float(p.rows[first - 1]['to'].split('Z=')[1])
    u, v, wide = program.NOTCH
    stand = [
        float(r['y1']) - float(r['y0'])
        for r in rows(CELL / 'data/shapes.csv')
        if r['name'] == 'Master stand' and r['what'] == 'add'
    ]
    return dict(
        long=p.long, wide=p.wide, thick=p.thick, bores=[(u_, v_, d) for u_, v_, d in p.holes], slot=(u, v, wide), step=program.STEP,
        beside=program.BESIDE, ball=cell.BALL, jaw=cell.JW, deep=cell.TIP - cell.BALL - (low - p.grip + cell.JAW), kg=p.kg, stand=stand[0],
        cell={r['name']: float(r['value']) for r in rows(CELL / 'inputs/process.csv')},
        own={r['name']: float(r['value']) for r in rows(HERE / 'inputs.csv')},
    )  # fmt: skip


def weight(q):
    u, v, w = q['slot']
    gone = sum(math.pi / 4 * d**2 * q['thick'] for *_, d in q['bores'])
    return STEEL * (q['long'] * q['wide'] * q['thick'] - gone - w * (q['wide'] / 2 - v + w / 2) * q['step'])


def chord(q, d, beside):
    """How much too small a bore looks when its middle lies so far beside the line of the two touches, um."""
    a = d / 2 - q['ball']
    return 2000 * (a - math.sqrt(a * a - beside * beside))


def certificate(q):
    """Largest uncertainty of the certificate at two sigma, um."""
    return 2 * q['cell']['master_um']


def places(q):
    """The three places of the micrometer and of the ball: (name of cellbench.py, u, v, drawn thickness)."""
    u, v, _ = q['slot']
    return [
        ('on the left', u - q['beside'], v, q['thick']),
        ('on the right', u + q['beside'], v, q['thick']),
        ('slot', u, v, q['thick'] - q['step']),
    ]


def lines(q):
    """The table of the sheet, from the lowest corner of the plate: x across, y along, z up."""
    o, L = q['own'], []
    at = lambda u, v: [q['wide'] / 2 + v, q['long'] / 2 + u, None]
    for u, v, d in sorted(q['bores']):
        L.append(dict(kind='bore', axis='z', at=at(u, v), a=0, b=q['thick'], what=f"Ø{F(d)} ±{F(o['bore_tol_mm'])}, honed last, Ra {F(o['rough_bore_um'])}, round and straight within {F(o['round_mm'])}, square to the lower side within {F(o['square_mm'])}, both ends broken 0.5"))  # fmt: skip
    u, v, w = q['slot']
    L.append(dict(kind='pocket', axis='z', at=at(u, v), a=0, b=q['step'], what=f"slot, open to the side: {F(w)} +{F(o['slot_wide_tol_mm'])} wide, {F(q['wide'] / 2 - v + w / 2)} +{F(o['slot_wide_tol_mm'])} in from the side, {F(q['step'])} ±{F(o['depth_tol_mm'])} deep from the lower side, corners R {F(o['corner_mm'])} at most"))  # fmt: skip
    L.append(dict(kind='face', what=f"lower side (z 0): ground, flat within {F(o['flat_mm'])}, Ra 0.2"))
    L.append(dict(kind='face', what=f"floor of the slot (z {F(q['step'])}): ground or lapped, flat within {F(o['flat_mm'])}, parallel to the lower side within {F(o['parallel_mm'])}, Ra 0.2"))  # fmt: skip
    L.append(dict(kind='face', what=f"upper side (z {F(q['thick'])}): ground, flat within {F(o['flat_mm'])}, parallel to the lower side within {F(o['parallel_mm'])}, Ra 0.2"))  # fmt: skip
    L.append(dict(kind='face', what=f"long sides (x 0 and x {F(q['wide'])}): ground, parallel within 0.01. The jaws take the plate here. Middles of the bores within {F(o['place_mm'])} of the middle between them, and ±{F(o['along_mm'])} along y"))  # fmt: skip
    L.append(dict(kind='face', what=f"length {F(q['long'])}, width {F(q['wide'])}, thickness {F(q['thick'])}: each ±{F(o['thick_tol_mm'])}"))  # fmt: skip
    L.append(dict(kind='face', what=f"laser or etch on the upper side, no stamp: UP, FRONT at the end y 0, a number, and the names {', '.join(F(d) for *_, d in sorted(q['bores']))}. Not within 10 mm of the slot, and not at the long sides"))  # fmt: skip
    return [dict(r, n=n) for n, r in enumerate(L, 1)]


def text(q):
    o = q['own']
    return (
        f"Mass {weight(q):.3g} kg. In this order: mill with 0.3 mm to spare, take the stress out, harden and temper twice to {F(o['hard_HRC'])} ±2 HRC, "
        'grind with 0.02 to spare, age for some hours just below the last tempering heat, grind and lap all faces, hone the bores last, take the magnetism out, clean, oil. '
        f"With a certificate of a calibration laboratory: size of each bore at 20 degrees, {F(q['deep'])} mm over the lower side, along x and along y, "
        f"uncertainty {F(certificate(q))} um or less at two sigma (k = 2). "
        f"Flatness and thickness: three places over the slot, y {', '.join(F(q['long'] / 2 + u) for _, u, _, _ in places(q))}, x {F(q['wide'] / 2 + q['slot'][1])}, see inspection.csv."
    )


def plan(q):
    """Lines for the inspection plan, in the columns of ../build/inspection.csv."""
    o, L = q['own'], []

    def add(group, line, what, size, up, low, tool, wrong, place, minutes):
        L.append(dict(no=f'M{len(L) + 1:02d}', group=group, sheet=f'drawing.pdf, page 1, line {line}', part='Master plate', pieces=1, what=what, size=F(size) if size != '' else '', upper_mm=F(up), lower_mm=F(low), tool=tool, how_many='all', if_wrong=wrong, place=place, minutes=F(minutes)))  # fmt: skip

    B = sorted(q['bores'])
    for n, (u, v, d) in enumerate(B, 1):
        for along in 'xy':
            add('master', n, f"bore Ø{F(d)}, width along {along}. The certificate says it", d, o['bore_tol_mm'], -o['bore_tol_mm'], f"calibration laboratory, {F(certificate(q))} um or less at two sigma", 'Back to the maker. A bore that is too wide cannot be saved', f"{F(q['deep'])} mm over the lower side", 0)  # fmt: skip
        add('master', n, f"bore Ø{F(d)}: difference between its two widths", 0, o['round_mm'], 0, 'the same certificate', 'Back to the maker: hone again', '', 0)  # fmt: skip
    n = len(B) + 1
    for line, what in ((n + 1, 'lower side: flat'), (n + 2, 'floor of the slot: flat'), (n + 3, 'upper side: flat')):
        add('master', line, what, '', o['flat_mm'], 0, 'optical flat, or an indicator of 0.001 on the surface plate' if 'floor' not in what else 'lever indicator of 0.001 on the surface plate', 'Back to the maker: lap again', 'whole face', 3)  # fmt: skip
    for name, u, v, t in places(q):
        where = f"y {F(q['long'] / 2 + u)}, x {F(q['wide'] / 2 + v)}"
        what = 'in the slot' if name == 'slot' else f'beside the slot, {name}'
        add('master', n if name == 'slot' else n + 5, f'thickness {what}. Write it down to 0.001, cellbench.py asks for it', t, o['thick_tol_mm'], -o['thick_tol_mm'], f"outside micrometer, {F(o['micrometer_um'])} um at most by its paper", 'Wipe and measure again. If it stays so, back to the maker', where, 2)  # fmt: skip
    add('master', n + 3, 'thickness on the left less thickness on the right of the slot, without sign', 0, o['parallel_mm'], 0, 'the same micrometer', 'Wipe and measure again. If it stays so, the plate has to be ground', '', 0)  # fmt: skip
    add('master', n, 'depth of the slot: mean of left and right, less the thickness in the slot', q['step'], o['depth_tol_mm'], -o['depth_tol_mm'], 'the same micrometer', 'More than 0.1 beside: cellbench.py does not take the plate', '', 0)  # fmt: skip
    return L


def faults(q):
    """What does not fit between plate, cell and program."""
    import cellbench

    o, bad = q['own'], []
    u, v, w = q['slot']
    for a, b, d in q['bores']:
        if min(q['wide'] / 2 - abs(b), q['long'] / 2 - abs(a)) - d / 2 < 5:
            bad.append(f'bore {F(d)} leaves less than 5 mm to the side')
        gap = math.hypot(max(abs(u - a) - w / 2, 0), max(abs(v - b) - w / 2, 0)) - d / 2
        if gap < 5:
            bad.append(f'only {gap:.1f} mm between the slot and bore {F(d)}')
        for name, x, y, _ in places(q)[:2]:
            if math.hypot(x - a, y - b) - d / 2 < o['micrometer_mm'] / 2 + 1:
                bad.append(f'the micrometer has no room {name}, beside bore {F(d)}')
        for a2, b2, d2 in q['bores']:
            if (a2, b2) > (a, b) and math.hypot(a - a2, b - b2) - (d + d2) / 2 < 5:
                bad.append(f'less than 5 mm between the bores {F(d)} and {F(d2)}')
    if u - w / 2 - o['slot_wide_tol_mm'] < q['jaw'] + 2:
        bad.append('the slot lies below a jaw')
    if any(abs(x) + o['micrometer_mm'] / 2 > q['long'] / 2 for _, x, *_ in places(q)):
        bad.append('a place of the micrometer lies beside the plate')
    if w - 2 * o['corner_mm'] < o['micrometer_mm'] + 2:
        bad.append('the spindle of the micrometer does not stand flat in the slot')
    if q['beside'] - w / 2 - o['slot_wide_tol_mm'] < q['ball'] + 1:
        bad.append('the ball comes down on the edge of the slot')
    if not 2 <= q['deep'] - q['ball'] <= q['thick'] - 4:
        bad.append('the ball touches a bore near its end')
    if abs(q['stand'] - q['long']) > 0.01:
        bad.append(f"the stand is {F(q['stand'])} long and the plate {F(q['long'])}: their ends show no longer where it has to lie")  # fmt: skip
    if weight(q) > q['kg'] or weight(q) < 0.8 * q['kg']:
        bad.append(f"the plate weighs {weight(q):.2f} kg, the moves were played with {q['kg']}")
    if o['rubs'] * 9810 < 5 * o['shaken_mms2']:
        bad.append('a hard start of a neighbour can move the plate')
    heat = max(d for *_, d in q['bores']) * q['cell']['room_K'] * abs(o['grows'] - o['grows_cell']) / 1000
    if heat > q['cell']['master_um'] / 2:
        bad.append(f'the steel grows {heat:.2f} um more than the program takes off in a warm room')
    if o['round_mm'] * 1000 > certificate(q):
        bad.append('the bores may be less round than the certificate can say')
    more = math.hypot(q['cell']['z_um'], 1000 * o['flat_mm'] / math.sqrt(12) * math.sqrt(2))
    if more > 1.2 * q['cell']['z_um']:
        bad.append(f"the two faces of the slot are so uneven that a depth is {more:.2f} um wrong and not {q['cell']['z_um']}")  # fmt: skip
    # what the plan lets pass, the program has to take, at both ends of the limits
    P = dict(rings=q['bores'], step=q['step'])
    I = {r['what']: r for r in plan(q)}
    for s in (-1, 1):
        t, side = q['thick'] + s * o['thick_tol_mm'], s * o['parallel_mm']
        say = {F(d): d + s * o['bore_tol_mm'] for *_, d in q['bores']}
        say |= {'on the left': t, 'on the right': t + side, 'slot': t + side / 2 - q['step'] + s * o['depth_tol_mm'], 'micro': o['micrometer_um'] / 1000, 'bar': 0.005}  # fmt: skip
        asked = []
        no = cellbench.masters({}, lambda kind, words, k: asked.append((k, words)) or say.get(k), P)  # noqa: B023
        bad += [f'the plan lets a plate pass that the program refuses: {t_}' for t_ in no]
        for k, _ in asked:
            here = [w for w in I if (w.startswith(f'bore Ø{k},') or k == 'slot' and w.startswith('thickness in the slot') or k.startswith('on ') and k in w)]  # fmt: skip
            if k not in ('micro', 'bar') and not here:
                bad.append(f'cellbench.py asks for "{k}", and no line of the plan measures it')
    return sorted(set(bad))


def table(L):
    f = io.StringIO()
    w = csv.DictWriter(f, list(L[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(L)
    return f.getvalue()


def readme(q):
    import cellbench

    alike = cellbench.cells.ALIKE * 1000
    # from here on the smallest bore looks so much smaller at 90 degrees than all others at 0 that the program sees it
    least = next(e / 100 for e in range(1, 100) if chord(q, min(d for *_, d in q['bores']), e / 100) > alike)
    o, B = q['own'], sorted(q['bores'])
    off = (0.05, 0.1, 0.15, 0.2)
    head = ' | '.join(f'{F(d)} mm' for d in off)
    body = '\n'.join(f"| Bore {F(d)} | " + ' | '.join(f'{chord(q, d, e):.1f} µm' for e in off) + ' |' for *_, d in B)
    return f"""# Master plate of the gauge cell

One hardened plate, {F(q['long'])} x {F(q['wide'])} x {F(q['thick'])} mm, {weight(q):.2f} kg, with three honed bores and a slot. The gauge cell touches it before the first part of a day and again during the day. Only the difference between part and plate counts. So the plate decides how true every bore and every depth is that the cell measures.

**It does not exist yet.** The sheet is calculated, and no competent person has signed it. The price is a guess, the question to a shop is ready in [first_numbers.csv](../../inputs/first_numbers.csv).

| File | What |
|---|---|
| [drawing.pdf](drawing.pdf) | The sheet for the maker |
| [inspection.csv](inspection.csv) | {len(plan(q))} lines to measure before the plate is used, with the three thicknesses that `cellbench.py Gauge masters` asks for |
| [inputs.csv](inputs.csv) | Every tolerance with its reason. Many are assumptions |

`python design/Gauge/masterplate/plate.py` writes these files, also this page. `--check` reads them back.

## Why no bought rings

Setting rings are wider than they look: one for 40 mm is about 71 mm wide outside, and the plate is {F(q['wide'])} mm wide because the jaws have to hold it. One plate with one certificate needs no glue and no seat for three rings.

## The certificate

A calibration laboratory measures each bore along the plate and across it, {F(q['deep'])} mm over the lower side: there the ball touches. **Its uncertainty has to be {F(certificate(q))} µm or less at two sigma (k = 2).** That is twice `master_um` in [process.csv](../inputs/process.csv), the number with which the errors of the cell are calculated. Type the mean of the two widths of a bore into `cellbench.py Gauge masters`, with all digits.

The three thicknesses at the slot are measured by a person with an outside micrometer that is wrong by {F(o['micrometer_um'])} µm at most. Put its spindle into the slot. Left and right count as you look at the open side of the slot. If the certificate names them too, take its numbers and its uncertainty instead.

## How it lies in the cell

- It lies loose on the *Master stand*, by its own weight. Nothing clamps it: the arm lifts it away and brings it back. A hard start of a neighbour shakes the shelf with {F(o['shaken_mms2'])} mm/s², and the plate would slide from about {F(round(o['rubs'] * 9810, -1))} mm/s² on (friction {F(o['rubs'])} is an assumption).
- UP looks up, FRONT looks to the front wall. The {F(B[0][2])} mm bore is then in front and the slot on the right, at the back.
- Plate and stand are both {F(q['long'])} mm long. **Lay it so that both ends are flush**: push a straight block against the front end. The same width stands over on both sides. Across, the jaws bring it to the middle.
- Along its length nobody corrects it. If the plate lies beside its place, the ball touches the bores beside their middle, and they look too small:

| Beside its place by | {head} |
|---|{'---:|' * len(off)}
{body}

The program does not take this off yet, as far as we have read it. From about {F(least)} mm on it says that the rings do not agree. Below that nobody notices.

## Rust and care

- Take it with cotton gloves or a cloth. Fingers leave salt, and this steel rusts.
- Before a job: wipe bores, slot, both sides and the stand with a lint-free cloth and alcohol. Oil in a bore makes it look smaller.
- After the last job of a day: a thin film of oil without acid. When the cell rests for more than {F(o['rests_days'])} days: oil, paper that protects against rust, and into its box.
- Rust in a bore or on a face that is touched: do not polish it. The plate goes back to the maker and then to the laboratory.
- It must not be magnetic. If chips of steel stick to it, have the magnetism taken out.

## Once a year

Bores wear from wiping and from dirt. **Send the plate to the laboratory every {'year' if o['years'] == 1 else F(o['years']) + ' years'}**, and at once after a fall or after rust. Type the new numbers in. Until it is back every bore, depth and face is measured by hand.

- A bore more than 0.01 mm from its name is not taken by the program: a new plate.
- Two widths of one bore that differ by more than {F(o['round_mm'] * 1000)} µm: hone it again, all other lines stay.
- Between two certificates the program compares the three bores with each other each day. It notices when one of them changes by more than {F(alike)} µm. It cannot notice when all three wear alike.
"""


def fingerprint(q):
    return hashlib.sha256(repr((lines(q), text(q))).encode()).hexdigest()[:16]


def draw(q, to):
    import cellsheets
    import fitz
    import sheets

    u, v, w = q['slot']
    x, y = q['wide'] / 2, q['long'] / 2
    solid = dict(add=[['box', [0, 0, 0], [q['wide'], q['long'], q['thick']], 0, 0]], cut=[['rod', [x + b, y + a, 0], [x + b, y + a, q['thick']], d / 2, 0] for a, b, d in q['bores']])  # fmt: skip
    solid['cut'].append(['box', [x + v - w / 2, y + u - w / 2, 0], [q['wide'], y + u + w / 2, q['step']], 0, 0])
    G = cellsheets.solids({'plate': solid})['plate']
    if abs(G['volume'] * STEEL - weight(q)) > 1e-4 or G['pieces'] != 1:
        sys.exit(f"the solid weighs {G['volume'] * STEEL:.4f} kg and the sum says {weight(q):.4f}")
    sheets.ISSUE = sheets.ISSUE.replace('Issue B', 'Issue A')
    doc = fitz.open()
    d = dict(key='Gauge master plate', mat='1.2842 (90MnCrV8), hardened', qty=1, use='Lies loose on the Master stand of the gauge cell. The ball of the probe touches the bores, the lower side and the floor of the slot.', text=text(q), file='cells', kind='cell', kg=weight(q))  # fmt: skip
    sheets.sheet(doc, d, G, lines(q), [])
    doc.set_metadata(dict(title='Gauge cell, master plate', subject=fingerprint(q), creationDate='', modDate=''))
    doc.save(to, garbage=3, deflate=True, no_new_id=True)


def look(q, at=HERE):
    """Reads the files back."""
    import fitz

    bad = faults(q)
    for name, right in ((FILES[0], table(plan(q))), (FILES[1], readme(q))):
        f = at / name
        if not f.exists() or f.read_text(encoding='utf-8') != right:
            bad.append(f'{name} is old')
    f = at / 'drawing.pdf'
    if not f.exists():
        return [*bad, 'there is no drawing.pdf']
    with fitz.open(f) as doc:
        if doc.metadata['subject'] != fingerprint(q):
            bad.append('drawing.pdf is old')
        words = ' '.join(' '.join(p.get_text() for p in doc).replace('|', ' ').split())
    want = [r['what'] for r in lines(q)] + [text(q), f"Size {F(q['wide'])} x {F(q['long'])} x {F(q['thick'])}"]
    # each word in its order: the sheet breaks lines where it likes
    bad += [f'the sheet does not say: {w[:70]}' for w in want if ' '.join(w.split()) not in words]
    return bad


def main(args):
    q = load()
    if '--test' in args:
        return test(q)
    if '--check' not in args:
        bad = faults(q)
        if bad:
            print(*bad, sep='\n')
            return 1
        (HERE / FILES[0]).write_text(table(plan(q)), encoding='utf-8', newline='\n')
        (HERE / FILES[1]).write_text(readme(q), encoding='utf-8', newline='\n')
        draw(q, HERE / 'drawing.pdf')
    bad = look(q)
    print(*bad, sep='\n', end='\n' if bad else '')
    print(f"master plate: {weight(q):.3f} kg, {len(lines(q))} lines on the sheet, {len(plan(q))} lines to measure, certificate {F(certificate(q))} um or less at two sigma, {len(bad)} faults")  # fmt: skip
    return bool(bad)


def test(q):
    import copy

    good = 0

    def own(name, v):
        return lambda q: q['own'].update({name: v})

    planted = [
        ('bores with a tolerance that the program refuses', own('bore_tol_mm', 0.012), 'program refuses'),
        ('a slot with a depth that the program refuses', own('depth_tol_mm', 0.15), 'program refuses'),
        ('a plate that may be thicker on one side', own('parallel_mm', 0.006), 'program refuses'),
        ('a micrometer for a workbench', own('micrometer_um', 10), 'program refuses'),
        ('a slot floor that is not flat', own('flat_mm', 0.005), 'so uneven'),
        ('bores that are not round', own('round_mm', 0.003), 'less round'),
        ('stainless steel of another kind, that grows much more', own('grows', 17.0), 'grows'),
        ('a slot with round corners', own('corner_mm', 3.0), 'stand flat'),
        ('a stand as smooth as ice', own('rubs', 0.01), 'can move the plate'),
        ('the errors of the cell are calculated with a better master', lambda q: q['cell'].update(master_um=0.25), 'is old'),
        ('a longer stand', lambda q: q.update(stand=150.0), 'their ends'),
        ('the job goes to a slot at another place', lambda q: q.update(slot=(24.0, 24.0, 12.0)), 'below a jaw'),
        ('the job uses another bore', lambda q: q['bores'].__setitem__(2, (40, 0, 30)), 'between the slot'),
        ('a bore of the job has moved by 1 mm', lambda q: q['bores'].__setitem__(0, (-44, 0, 40)), 'drawing.pdf is old'),
        ('a bore that breaks through the end of the plate', lambda q: q['bores'].__setitem__(0, (-50, 0, 40)), 'to the side'),
        ('a heavier plate than the moves know', lambda q: q.update(kg=0.9), 'were played with'),
        ('the ball goes to the end of a bore', lambda q: q.update(deep=1.5), 'near its end'),
    ]  # fmt: skip
    for what, change, word in planted:
        p = copy.deepcopy(q)
        change(p)
        seen = any(word in t for t in look(p))
        good += seen
        print(f"  {'yes' if seen else 'NO '} {what}")
    keep = globals()['plan']
    globals()['plan'] = lambda q: [r for r in keep(q) if 'in the slot.' not in r['what']]
    seen = any('no line of the plan' in t for t in faults(q))
    globals()['plan'] = keep
    good += seen
    print(f"  {'yes' if seen else 'NO '} the thickness in the slot is missing in the plan")
    sound = not look(q)
    print(f"  {'yes' if sound else 'NO '} the plate as it is has no fault")
    print(f'{good} of {len(planted) + 1} planted faults noticed')
    return not (sound and good == len(planted) + 1)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
