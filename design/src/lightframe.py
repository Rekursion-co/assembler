"""Lighter parts for the shared frame, from stock steel instead of solid aluminium and solid steel. Same places, same outside size to 4 mm, same screw places at the ends.
Every part is checked with the weight of the machines that really stand on it. Writes Frame/light.csv (one row per part), Frame/light_cuts.csv (one row for each length and
size to saw, with its parts) and Frame/light_stock.csv (what to buy). The screws of these parts are in lightparts.py. --check: do the saved pieces give every part? --test: does that look notice planted mistakes?

Why: 108 shelf panels of 22 mm aluminium plate weighed 2.1 t to carry about 20 kg each. The study chose the plate, not a load.
"""

import csv, json, math, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
from money import AUD
import numpy as np

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8')))
base = lambda n: re.sub(r'[-\d. ]+$', '', n)
num = lambda s: re.findall(r'\d+(?:\.\d+)?', s)
E = 210e3
FY = dict(flat=250.0, sheet=250.0, tube=350.0)
G = 9.81
# prices: shops in Australia without GST, seen 28 December 2026: ezimetal.com.au (75x50x3, 30x30x3, 40x40x3, 40x20), steelmart.com.au (100x100x9, 100x50x6, 20x5). Nobody stocks 40x20: this is the price of 50x20, sawn to 40
# stock: name -> (kg per m or per m2, bar length m, AUD per m or per m2, area mm2, second moment mm4, half height mm)
STOCK = {
    'SHS 100x100x9': (23.5, 8.0, 91.48, 3000, 4.08e6, 50.0),
    'RHS 100x50x6': (12.0, 8.0, 44.43, 1530, 1.71e6, 50.0),
    'RHS 75x50x3': (5.42, 8.0, 16.85, 690, 0.56e6, 37.5),
    'SHS 30x30x3': (2.36, 8.0, 7.34, 301, 3.5e4, 15.0),
    'SHS 40x40x3': (3.30, 8.0, 10.26, 421, 9.3e4, 20.0),
    'flat 40x20': (6.28, 6.0, 23.27, 800, 2.67e4, 10.0),
    'flat 20x5': (0.785, 6.0, 2.74, 100, 3.3e3, 10.0),
    'sheet 2': (15.7, 0, 47.1, 0, 0, 0),
    'sheet 5': (39.25, 0, 117.8, 0, 0, 0),
    'plate 6': (47.1, 0, 141.3, 0, 0, 0),
    'plate 8': (62.8, 0, 188.4, 0, 0, 0),
    'angle 50x50x5': (3.77, 6.0, 9.8, 480, 1.1e5, 14.0),  # price assumed: 2.60 AUD per kg like the tubes
}
# One grade for each kind of stock, in Australia or in Europe: the same words in the drawings, in the lists and in the order. FY above is what the calculation needs of it
TUBE, BAR = 'AS/NZS 1163 C350 or EN 10219 S355J2H', 'AS/NZS 3679.1 grade 300 or EN 10025-2 S275JR'
GRADE = {'SHS': TUBE, 'RHS': TUBE, 'flat': BAR, 'angle': BAR, 'sheet': 'AS/NZS 1594 HA250 or EN 10025-2 S275JR', 'plate': 'AS/NZS 3678 grade 250 or EN 10025-2 S275JR'}  # fmt: skip
SAID = 'steel: tubes C350 or S355J2H, sheet, plate, bar and angle grade 250 or S275JR'  # for a part that is welded from several
SHEET_KG = 3.0  # AUD per kg: whole sheets at 2.55 to 2.70 in the same shops, and 15 % left over between the pieces
KEEP = {
    54: 3
}  # ribs of a panel that stay where they are: the decks of the motor cell are screwed to it between them. Its sag is checked like all others
SHEET = f'sheet, bought cut to size, {SHEET_KG * AUD:.2f} USD per kg'


def whole_bars(lengths, bar):
    """How many bars of this length give the pieces: longest first into the bar with the least room left, 3 mm for each saw cut."""
    left = []
    for L in sorted(lengths, reverse=True):
        j = min((j for j, r in enumerate(left) if r >= L + 3), key=lambda j: left[j], default=None)
        if j is None:
            left.append(bar - L - 3)
        else:
            left[j] -= L + 3
    return len(left)


def pieces(cuts):
    """Rows of light_cuts.csv. cuts: {stock: [(width or None, length, number of the part)]}."""
    out = []
    for s, v in cuts.items():
        same = C.defaultdict(C.Counter)
        for w, L, no in v:
            same[w or 0, L][no] += 1
        for (w, L), who in sorted(same.items(), key=lambda q: (-q[0][1], -q[0][0])):
            k, bar, *_ = STOCK[s]
            n, kind = sum(who.values()), s.split()[0]
            one = k * L / 1000 if bar else k * w * L / 1e6
            out.append(dict(no=f'FC{len(out) + 1:03d}', stock=s, grade=GRADE[kind], thickness_mm=num(s)[-1], width_mm=f'{w:g}' if w else '', length_mm=f'{L:g}', pieces=n, kg=round(one * n, 3), parts=' '.join(p if q == 1 else f'{p}*{q}' for p, q in sorted(who.items()))))  # fmt: skip
    return out


def tables():
    return rd('Frame/light_cuts.csv'), rd('Frame/light.csv'), rd('Frame/light_stock.csv'), rd('Frame/light_holes.csv')


def look(cuts, light, stock, holes):
    """Does the list of the pieces give every light part, with its weight, one grade for each stock and enough to buy?"""
    bad, kg, n, grade, whole = [], C.Counter(), C.Counter(), {}, C.Counter()
    for r in cuts:
        many = [(w.partition('*')[0], int(w.partition('*')[2] or 1)) for w in r['parts'].split()]
        if sum(q for _, q in many) != int(r['pieces']):
            bad.append(f"{r['no']}: {r['pieces']} pieces, and its parts need {sum(q for _, q in many)}")
        if grade.setdefault(r['stock'].split()[0], r['grade']) != r['grade'] or not r['grade']:
            bad.append(f"{r['no']}: {r['stock']} has two grades")
        k, bar, *_ = STOCK[r['stock']]
        size = float(r['length_mm']) / 1000 * (1 if bar else float(r['width_mm'] or 0) / 1000)
        whole[r['stock']] += size * int(r['pieces'])
        for no, q in many:
            kg[no] += k * size * q
            n[no] += q
    for r in light:
        if abs(kg[r['no']] - float(r['kg'])) > 0.6 + 0.02 * float(
            r['kg']
        ):  # light.csv rounds the end plates and rivet nuts
            bad.append(f"{r['no']} {r['name']}: its pieces weigh {kg[r['no']]:.1f} kg and the part {r['kg']}")
    bad += [f'{no} is no light part' for no in kg if no not in {r['no'] for r in light}]
    for r in stock:
        if whole[r['stock']] > float(r['buy']) + 0.006:
            bad.append(f"{r['stock']}: {whole[r['stock']]:.2f} {r['unit']} are sawn and {r['buy']} bought")
    foot = {w for r in cuts if r['stock'] == 'plate 8' and r['length_mm'] == '120' for w in r['parts'].split()}
    name = {r['no']: r['name'] for r in light}
    floor = {
        h['no'] for h in holes if h['how'].startswith('anchor') and name.get(h['no'], '').startswith('Edge standard')
    }
    return bad + [f'{no}: its foot plate and its anchor holes do not agree' for no in sorted(foot ^ floor)]


def test():
    """Does the look notice planted mistakes?"""
    import copy

    T = tables()
    blind = [f'the lists themselves: {b}' for b in look(*T)]

    def put(k, i, **new):
        Y = copy.deepcopy(T)
        Y[k][i].update(new)
        return Y

    at = lambda s: next(i for i, r in enumerate(T[0]) if r['stock'] == s)
    F = (
        ('a sill too short', put(0, at('RHS 75x50x3'), length_mm='100')),
        ('a rib too few', put(0, at('flat 20x5'), pieces='3')),
        ('two grades for one stock', put(0, at('sheet 2'), grade='EN 10025-2 S235JR')),
        ('a bar too few', put(2, next(i for i, r in enumerate(T[2]) if r['unit'] == 'm'), buy='8')),
        ('a part without its sheet', ([r for r in T[0] if r['stock'] != 'sheet 5'], *T[1:])),
        (
            'a foot plate is forgotten',
            ([r for r in T[0] if (r['stock'], r['length_mm']) != ('plate 8', '120')], *T[1:]),
        ),
    )
    blind += [what for what, Y in F if not look(*Y)]
    print(f'{len(F)} planted mistakes, not noticed: {len(blind)}', *blind[:20], sep='\n   ')
    return bool(blind)


def ribbed(b, L, n, t=2.0, h=20.0, w=5.0):
    """Sheet with n ribs: stiffness and lower-edge distance."""
    A = [(b * t, h + t / 2, b * t**3 / 12), *[(h * w, h / 2, w * h**3 / 12)] * n]
    S = sum(a for a, _, _ in A)
    y = sum(a * c for a, c, _ in A) / S
    return sum(i + a * (c - y) ** 2 for a, c, i in A), max(y, h + t - y)


def loads(each=None):
    """Weight on each shelf panel, from the place and weight of every machine. each: a dictionary that takes the kg of every machine on every panel."""
    import rails, layout as LY

    kg = {r['module']: float(r['kg']) for r in rd('data/machines.csv')}
    d, M = (dict(v) for v in rails.mounts(False))
    g = json.loads((H / 'data/source.json').read_text())
    fr = json.loads((H / 'data/frame_source.json').read_text())
    P = [r for r in fr if r[0].startswith('Shelf panel')]
    T = [r for r in fr if r[0].startswith('Tunnel divider')]
    W = C.Counter()
    lost = []
    [q.setdefault('room', []) for q in g.values()]
    for n in d:
        k = 'N02' if n.startswith('N02') else n
        if k not in g or n not in M or n == 'N01':
            continue
        f, _ = LY.local(g[k])
        f = LY.world(M[n], d[n], f)
        z0 = f[:, 0, 2].min()
        b = f[f[:, 0, 2] < z0 + 1]
        lo, hi = b[:, 0].min(0), b[:, 1].max(0)
        ov = {}
        for r in P:
            if abs(r[3] + r[6] - z0) > 2:
                continue
            a = max(0, min(hi[0], r[1] + r[4]) - max(lo[0], r[1])) * max(0, min(hi[1], r[2] + r[5]) - max(lo[1], r[2]))
            if a:
                ov[r[9]] = a
        if not ov:  # stands on a stack or on the tunnel: goes to the next shelf or tunnel floor below
            low = [
                r
                for r in P + T
                if r[3] + r[6] < z0 + 2
                and min(hi[0], r[1] + r[4]) > max(lo[0], r[1])
                and min(hi[1], r[2] + r[5]) > max(lo[1], r[2])
            ]
            z1 = max((r[3] + r[6] for r in low), default=0)
            ov = {
                r[9]: max(
                    1.0, (min(hi[0], r[1] + r[4]) - max(lo[0], r[1])) * (min(hi[1], r[2] + r[5]) - max(lo[1], r[2]))
                )
                for r in low
                if abs(r[3] + r[6] - z1) < 2
            }
        if not ov:
            lost.append((n, round(kg[k]), round(z0)))
            continue
        for i, a in ov.items():
            W[i] += kg[k] * a / sum(ov.values())
            if each is not None:
                each.setdefault(n, {})[i] = kg[k] * a / sum(ov.values())
    # the motor cell, the lathe cell and the gauge cell stand on two shelves of the north-east bay, the axis cell on the tunnel in the south-west
    for cell, top in (('Motors', 915), ('Lathe', 1384), ('Gauge', 1384), ('Axis', 1970)):
        for q in rd(f'{cell}/data/on_shelf.csv'):
            x, y, w = float(q['x']), float(q['y']), float(q['kg'])
            # a part that reaches over the edge hangs on the nearest panel
            off = lambda r: max(r[1] - x, x - r[1] - r[4], r[2] - y, y - r[2] - r[5], 0)
            far, i = min((off(r), r[9]) for r in P + T if abs(r[3] + r[6] - top) < 2)
            assert far < 20, f'{cell}: {q["name"]} stands {far:.0f} mm beside the shelf'
            W[i] += w
            if each is not None:
                of = each.setdefault(cell, {})
                of[i] = of.get(i, 0) + w
    return W, lost


def main():
    parts = {r['ids'].split()[0]: r for r in rd('data/frame_solid/parts.csv')}
    fr = {str(r[9]): r for r in json.loads((H / 'data/frame_source.json').read_text())}
    W, lost = loads()
    out = []
    cuts = C.defaultdict(list)
    weak = []

    def put(i, what, kg, cut, load, sag, sig, lim, sag_lim, note):
        r = parts[i]
        sf = lim / max(sig, 1e-6)
        out.append(
            dict(
                id=i,
                no=r['no'],
                name=r['name'],
                was=f"{r['size']} {r['grade'].split('-')[0]}",
                was_kg=r['kg'],
                now=what,
                kg=round(kg, 2),
                load_N=round(load),
                sag_mm=round(sag, 2),
                stress_MPa=round(sig, 1),
                safety=round(min(sf, 99), 1),
                note=note,
            )
        )
        [cuts[k].append((*v, r['no']) if isinstance(v, tuple) else (None, v, r['no'])) for k, v in cut]
        if sf < 1.5 or sag > sag_lim:
            weak.append((r['name'], what, round(load), round(sag, 2), round(sig)))

    level = C.Counter()
    feet = {
        q[1] for q in fr.values() if base(q[0]) == 'Deck foot'
    }  # every other edge standard is anchored to the floor itself, lightparts.py bolts it
    for i, q in fr.items():
        if i not in parts:
            continue
        n, (x, y, z, a, b, c) = base(q[0]), q[1:7]
        kg = lambda s, L: STOCK[s][0] * L / 1000
        if n == 'Shelf panel':
            F = max(300.0, W[q[9]] * G * 1.5 + 100)
            m = KEEP.get(q[9]) or (2 if a < 250 else 6 if F > 900 else 4 if F > 600 else 3)
            L = b - 40
            I, e = ribbed(a, L, m)
            sag = F * L**3 / 48 / E / I
            sig = F * L / 4 / I * e
            level[z, y] += F
            put(
                i,
                f'2 mm sheet {a:g}x{b:g} on {m} ribs 20x5 and two end bars 40x20, welded',
                a * b * 15.7e-6 + kg('flat 20x5', m * (b - 80)) + kg('flat 40x20', 2 * a),
                [('sheet 2', (a, b)), *[('flat 20x5', b - 80)] * m, *[('flat 40x20', a)] * 2],
                F,
                sag,
                sig,
                FY['flat'],
                1.0,
                'screws at both ends stay where they were, in the end bars. The rows of screws in the middle are left out',
            )
        # the five tunnel floors stay 20 mm aluminium: N18 stands on them with 340 kg, and a ribbed sheet of the same height would sag 8 mm
        elif n == 'Nest plate':
            F = 400.0
            I = a * 125 / 12
            put(
                i,
                f'5 mm sheet {a:g}x{b:g}',
                a * b * 39.25e-6,
                [('sheet 5', (a, b))],
                F,
                F * 375**3 / 48 / E / I,
                F * 375 / 4 / I * 2.5,
                FY['sheet'],
                1.0,
                'three M5 rivet nuts in each sill, levelled with the sill screws',
            )
        elif n == 'Bed sill':
            put(
                i,
                f'RHS 75x50x3, {a:g} long, on two M10 levelling screws',
                kg('RHS 75x50x3', a) + 0.2,
                [('RHS 75x50x3', a)],
                4100.0,
                4100 * a**3 / 48 / E / 0.56e6,
                4100 * a / 4 / 0.56e6 * 37.5,
                FY['tube'],
                1.0,
                'top at 95 mm, set with a level. The nut of each anchor sits on the lower wall, the spanner goes through the 18 mm hole above it',
            )
    deck = sum(v for (z, y), v in level.items() if True)
    nb = sum(base(q[0]) == 'Deck beam' for i, q in fr.items() if i in parts)
    for i, q in fr.items():
        if i not in parts:
            continue
        n, (x, y, z, a, b, c) = base(q[0]), q[1:7]
        kg = lambda s, L: STOCK[s][0] * L / 1000
        if n == 'Deck beam':
            L = 2888.0
            aa = 809.0
            I = STOCK['SHS 100x100x9'][4]
            own = sum(float(o['kg']) for o in out if o['name'].startswith(('Shelf', 'Tunnel')))
            Q = (sum(W.values()) + own) * G / 2 / nb / 2 * 1.8
            mid = 1500.0 + 340 * G / 5 * 0.65
            # Q: the walls carry the rear half of every shelf, the beams the front half, 0.8 m from each foot, with 1.8 times the even share. mid: two people and one bay of walkway in the middle
            put(
                i,
                f'SHS 100x100x9, {b:g} long, caps on both ends',
                kg('SHS 100x100x9', b) + 1.0,
                [('SHS 100x100x9', b), *[('plate 6', (100, 100))] * 2],
                2 * Q + mid,
                Q * aa * (3 * L * L - 4 * aa * aa) / 24 / E / I + mid * L**3 / 48 / E / I,
                (Q * aa + mid * L / 4) / I * 50,
                FY['tube'],
                4.0,
                'Threads M6 straight in the 9 mm wall. The machines are levelled after loading, so only changes count: a person in the aisle moves the shelf front by about 0.7 mm, and nobody is there while it runs. 2 mm wider on each side than the solid beam',
            )
        elif n == 'Deck foot':
            F = deck * 2 / 16 + 3000
            r = math.sqrt(0.49e6 / 1530)
            lam = c / r
            put(
                i,
                f'RHS 100x50x6, {c - 16:g} long, 8 mm plates on both ends',
                kg('RHS 100x50x6', c - 16) + 0.8,
                [('RHS 100x50x6', c - 16), ('plate 8', (50, 96)), ('plate 8', (50, 180))],
                F,
                0,
                F / 1530,
                min(350, math.pi**2 * E / lam**2),
                9.0,
                'top plate 96x50x8 threaded M6, foot plate 180x50x8 with two anchors',
            )
        elif n == 'Sill':
            F = 4100.0
            L = max(a, b)
            put(
                i,
                f'RHS 100x50x6, {L - 4:g} long, angle 50x50x5 on both ends',
                kg('RHS 100x50x6', L - 4) + 0.5,
                [('RHS 100x50x6', L - 4), *[('angle 50x50x5', 90)] * 2],
                F,
                F * L**3 / 48 / E / 1.71e6,
                F * L / 4 / 1.71e6 * 50,
                FY['tube'],
                1.0,
                '10 mm wider towards the middle of the shelf, 2 mm shorter at both ends',
            )
        elif n == 'Edge standard':
            F = 4100.0 + deck / 18 * 2
            r = math.sqrt(3.5e4 / 301)
            lam = 893 / r
            put(
                i,
                f'SHS 30x30x3, {c:g} long',
                kg('SHS 30x30x3', c),
                [('SHS 30x30x3', c), ('plate 8', (30, 30)), *[('plate 8', (30, 120))] * (x not in feet)],
                F,
                0,
                F / 301,
                min(350, math.pi**2 * E / lam**2),
                9.0,
                'held sideways at every shelf. M5 rivet nuts. Those that no deck foot holds stand on a foot plate 120x30x8',
            )
        elif n == 'Roof tie':
            F = 500.0
            L = max(a, b)
            put(
                i,
                f'SHS 40x40x3, {L:g} long',
                kg('SHS 40x40x3', L),
                [('SHS 40x40x3', L)],
                F,
                5 * 0.0324 * L**4 / 384 / E / 9.3e4 + F * L**3 / 48 / E / 9.3e4,
                F * L / 4 / 9.3e4 * 20,
                FY['tube'],
                20.0,
                'ties the two walls. Nothing hangs on it, checked with 50 kg in the middle',
            )

    def save(n, R):
        with open(H / 'Frame' / n, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, R[0], lineterminator='\n')
            w.writeheader()
            w.writerows(R)

    save('light.csv', out)
    save('light_cuts.csv', pieces(cuts))
    buy = []
    for s, v in cuts.items():
        k, bar, price, *_ = STOCK[s]
        if bar:
            n = whole_bars([L for _, L, _ in v], bar * 1000)
            need, amount, unit, each, basis = sum(L for _, L, _ in v) / 1000, n * bar, 'm', price * AUD, f'{n} bars of {bar:g} m'  # fmt: skip
        else:
            need = amount = sum(w * L for w, L, _ in v) / 1e6
            unit, each, basis = 'm2', k * SHEET_KG * AUD, SHEET
        buy.append(
            dict(
                stock=s,
                pieces=len(v),
                needed=round(need, 1 if bar else 2),
                unit=unit,
                buy=round(amount, 1 if bar else 2),
                kg=round(amount * k),
                each_USD=round(each, 2),
                total_USD=round(amount * each),
                basis=basis,
            )
        )
    save('light_stock.csv', buy)
    [weak.append(('light_cuts.csv', w)) for w in look(*tables())]
    was, now = sum(float(r['was_kg']) for r in out), sum(r['kg'] for r in out)
    print(
        f"light frame: {len(out)} parts | {was:.0f} kg before, {now:.0f} kg now | buy {sum(r['total_USD'] for r in buy)} USD | heaviest shelf panel load {max(W.values()):.0f} kg | all machines on shelves {sum(W.values()):.0f} kg | largest sag of a panel {max(r['sag_mm'] for r in out if r['name'].startswith('Shelf'))} mm | lowest safety {min(r['safety'] for r in out)} | too weak {len(weak)} | machines not on a shelf {lost}"
    )
    [print('  ', *w) for w in weak[:8]]
    [print('  ', r['stock'], r['basis'], r['total_USD']) for r in buy]
    return bool(weak)


if __name__ == '__main__':
    if '--check' in sys.argv:
        faults = look(*tables())
        print(f'pieces of the light frame: {len(faults)} faults', *faults[:20], sep='\n   ')
        sys.exit(bool(faults))
    sys.exit(test() if '--test' in sys.argv else main())
