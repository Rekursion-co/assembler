"""Files for a board house that puts the parts on our boards: one list of places and one list of parts for each board, in the usual form.

    python positions.py            writes electronics/board_house
    python positions.py --check    are they up to date and right? Exit code 1 if not
    python positions.py --test     plants mistakes and looks whether the check finds them

The lists made/place*.csv of a board are written for our own placing machine N08. Here stands the same with the words that board houses use: designator, value, package, side, x, y, rotation.
x and y are mm from the middle of the board or panel, like the Gerber and drill files, y up, seen from the side with the parts. Rotation is anticlockwise in degrees.
No board house has seen these files yet. What 0 degrees means for a part with a mark depends on how it lies in the tape: the first board has to be compared with the drawing.
"""

import collections as C
import csv
import io
import math
import pathlib
import re
import sys

E = pathlib.Path(__file__).resolve().parent
OUT = E / 'board_house'
BOARDS = {  # name: folder, list of places, column with the number of parts in parts.csv
    'R1-M': ('R1', 'place_M', 'each_M'),
    'R1-MV': ('R1', 'place_MV', 'each_MV'),
    'R1-N': ('R1', 'place_N', 'each_N'),
    'D4': ('D4', 'place', 'quantity'),
    'C1': ('C1', 'place', 'quantity'),
    'G1-panel': ('G1', 'place', ''),
    'T1-panel': ('T1', 'place', ''),
    'I1-panel': ('I1', 'place', ''),
    'F1-panel': ('F1', 'place', ''),
    'A15-panel': ('A15', 'place', ''),
    'M36-panel': ('M36', 'place', ''),
    'E1-panel': ('E1', 'place', ''),
}
SIZE = (80.0, 60.0)  # half of the board
PACKAGE = {  # name of the shape in circuit.py -> usual name
    'SO-8': 'SOIC-8', 'SOP8': 'SOIC-8', 'SO-8-EP': 'SOIC-8-EP', 'ESOP8': 'SOIC-8-EP', 'SO-16': 'SOIC-16', 'SOT23': 'SOT-23', 'SOT235': 'SOT-23-5', 'SOT223': 'SOT-223',
    'SOD123': 'SOD-123', 'LQFP48': 'LQFP-48', 'LQFP100': 'LQFP-100', 'QFN64': 'QFN-64', 'TSSOP14': 'TSSOP-14', 'TSSOP16': 'TSSOP-16', 'PDFN33': 'PDFN-8 3.3x3.3', 'X3225': 'crystal 3.2x2.5',
}  # fmt: skip
OWN = r'MF|IND|GZP|LAN4532|COIL8|CAN10|WIRE3|POKE|EYE|2835|S13131'  # sizes of one maker: the number of the maker counts, not a name
ROUND = {
    'R',
    'C',
    'F',
    'L',
    'J',
    'X',
}  # letters of parts that do not mind half a turn or that show their side by themselves
COLS = ('Designator', 'Value', 'Package', 'Side', 'X_mm', 'Y_mm', 'Rotation_deg')


def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as q:
        return list(csv.DictReader(q))


def text(R):
    q = io.StringIO()
    w = csv.DictWriter(q, list(R[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return q.getvalue()


def shapes(folder):
    """Function (designator, kind) -> name of the shape, read from the circuit of the board."""
    t = (E / folder / 'circuit.py').read_text(encoding='utf-8')
    shop = E / 'tools_drive/shop.csv' if 'core.SHOP' in t else E / folder / 'shop.csv'  # the drive boards share one list of parts
    if shop.exists() and 'package' in (R := rd(shop))[0]:
        K = {r['kind']: r['package'] for r in R}
        return lambda ref, kind: K.get(kind, '')
    body = re.search(r'^KIND = \{(.+?)^\}', t, re.S | re.M)
    if body:
        a, b = (1, 2) if folder != 'R1' else (1, 3)
        K = {m[a]: m[b] for m in re.finditer(r"'(\w+)': \('([^']+)', '([^']+)'\)", body[1])} | {f'J2x{n}': f'MF2x{n}' for n in range(2, 7)}  # fmt: skip
        return lambda ref, kind: K.get(kind, '')
    named = {m[1]: m[2] for m in re.finditer(r"u\.add\(\s*'(\w+)',\s*'\w+',\s*'([^']+)'", t)}
    some = dict(re.findall(r"'(\w+)': '(\d{4})'", (re.search(r'^SHAPE = \{(.*?)\}', t, re.S | re.M) or [0, ''])[1]))
    usual = re.search(r"SHAPE\.get\(ref, '(\d+)'\)", t)[1]
    return lambda ref, kind: (
        'POKE' if kind == 'POKE' else named.get(ref.split('-')[0]) or some.get(ref.split('-')[0], usual)
    )


def build():
    """{board: (places, parts, lands)}"""
    D = {}
    for name, (folder, place, _) in BOARDS.items():
        shape = shapes(folder)
        parts = C.defaultdict(list)
        for r in rd(E / folder / 'parts.csv'):
            if r['group'] == 'board':
                parts[r['kind']].append(r)
        lands = C.defaultdict(dict)
        for r in rd(E / folder / 'made/netlist.csv'):
            if name[:2] != 'R1' or name[3:] in r['variants'].split():
                lands[r.get('ref') or r['part']][r['pin']] = (float(r['x_mm']), float(r['y_mm']))
        P, L = [], C.defaultdict(list)
        for r in rd(E / folder / f'made/{place}.csv'):
            if r['kind'] == 'CAP':
                continue  # the metal cap of F1 is soldered on here, after the board house
            ref = r.get('ref') or r['part']
            s = shape(ref, r['kind'])
            own = re.match(OWN, s)
            n = (parts[r['kind']] or [{}])[0]
            P.append(dict(zip(COLS, (ref, n.get('value') or n.get('maker_number') or r['value'], n.get('maker_number', '') if own else PACKAGE.get(s, s), 'top', r['x_mm'], r['y_mm'], f"{float(r['turn_deg']) % 360:g}"))) | dict(kind=r['kind']))  # fmt: skip
            L[r['kind']].append(ref)
        order = lambda ref: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', ref)]
        P.sort(key=lambda r: order(r['Designator']))
        B = []
        for k in sorted(L, key=lambda k: order(min(L[k], key=order))):
            n = (parts[k] or [{}])[0]
            pack = next(r['Package'] for r in P if r['kind'] == k)
            turn = '' if re.match(r'[A-Z]+', L[k][0])[0] in ROUND and k != 'CAN' else 'look at the mark'
            B.append(dict(Quantity=len(L[k]), Value=n.get('value') or n.get('maker_number', ''), What=n.get('what', ''), Package=pack, Maker=n.get('maker', ''), Maker_number=n.get('maker_number', ''), LCSC_number=n['shop_number'] if re.fullmatch(r'C\d+', n.get('shop_number', '')) else '', Turn=turn, Designators=' '.join(sorted(L[k], key=order)), kind=k))  # fmt: skip
        D[name] = (P, B, lands)
    return D


def errors(D):
    bad = []
    for name, (P, B, lands) in D.items():
        folder, _, each = BOARDS[name]
        seen = C.Counter(r['Designator'] for r in P)
        bad += [f'{name}: {k} stands there {n} times' for k, n in seen.items() if n > 1]
        turn = C.defaultdict(C.Counter)
        for r in P:
            ref, x, y, a = r['Designator'], float(r['X_mm']), float(r['Y_mm']), float(r['Rotation_deg'])
            if not r['Package'] or not r['Value']:
                bad.append(f'{name}: {ref} has no package or no value')
            if abs(x) > SIZE[0] or abs(y) > SIZE[1]:
                bad.append(f'{name}: {ref} stands beside the board')
            Q = lands.get(ref)
            if not Q:
                bad.append(f'{name}: {ref} has no copper')
                continue
            if len(Q) == 2:  # both lands of a small part: is it in the middle, and turned like all others of its kind?
                (_, a1), (_, b1) = sorted(Q.items())
                if math.hypot((a1[0] + b1[0]) / 2 - x, (a1[1] + b1[1]) / 2 - y) > 1.2 and not re.match(OWN + '|7092', r['Package']) and r['kind'] != 'POKE':  # fmt: skip
                    bad.append(f'{name}: {ref} does not stand in the middle of its copper')
                turn[r['kind']][round(math.degrees(math.atan2(b1[1] - a1[1], b1[0] - a1[0])) - a) % 360, ref] += 1
            elif math.dist((x, y), [sum(c) / len(Q) for c in zip(*Q.values())]) > 6:
                bad.append(f'{name}: {ref} stands far from its copper')
        for k, T in turn.items():
            ways = C.Counter(w for w, _ in T)
            usual = ways.most_common(1)[0][0]
            bad += [f'{name}: {ref} is turned another way than the others of its kind' for w, ref in T if w != usual]
        for r in B:
            if not r['Maker_number']:
                bad.append(f"{name}: nobody says which part {r['kind']} is")
            if r['Quantity'] != sum(p['kind'] == r['kind'] for p in P):
                bad.append(f"{name}: {r['kind']} is counted wrong")
        if each:
            want = {
                r['kind']: int(float(r[each] or 0))
                for r in rd(E / folder / 'parts.csv')
                if r['group'] == 'board' and r['kind'] != 'bare'
            }
            have = C.Counter(r['kind'] for r in P)
            bad += [
                f'{name}: {k} stands on {have[k]} places, parts.csv says {n}' for k, n in want.items() if have[k] != n
            ]
    return bad


def files(D):
    F = {}
    rows = []
    for name, (P, B, _) in D.items():
        F[f'{name}_positions.csv'] = text([{k: r[k] for k in COLS} for r in P])
        F[f'{name}_parts.csv'] = text([{k: v for k, v in r.items() if k != 'kind'} for r in B])
        no = [r['Maker_number'] for r in B if not r['LCSC_number']]
        rows.append(f"| {name} | [{name}_positions.csv]({name}_positions.csv), {len(P)} parts | [{name}_parts.csv]({name}_parts.csv), {len(B)} kinds | [{BOARDS[name][0]}/made](../{BOARDS[name][0]}/made): `*.gbr`, `holes*.drl` | {', '.join(no) or 'none'} |")  # fmt: skip
    F['README.md'] = f"""# Files for a board house

Made by `python electronics/positions.py`. Do not edit. **No board house has seen these files, and no board has been built.**

| Board | Places | Parts | Copper and holes | Parts without a number of the shop LCSC |
|---|---|---|---|---|
{chr(10).join(rows)}

The first line needs these boards. How many: [order.csv](../../design/FirstLine/order.csv), group *own boards*. The letter: [Letter.md](../../design/FirstLine/Papers/Quotes/Letter.md).

- Four layers, 160 x 120 mm, 2.0 mm thick. All parts are on top. G1, T1, I1, F1, A15, M36 and E1 are panels with many small boards.
- F1: the metal caps are not on the list of the board house. They are soldered on here, see [F1](../F1/README.md).
- x and y are mm from the middle of the board, like in the Gerber and drill files. Rotation is anticlockwise, seen from the side with the parts.
- **The turn of a part with a mark has to be checked.** Each board house counts from the way in which the part lies in its tape. The list of parts says *look at the mark* for each of them. Ask for the picture that the house makes before it starts, and compare it with the white print and with `made/netlist.csv`.
- R1-M, R1-MV and R1-N are the same bare board with other parts.
- C1 for the probe of the gauge cell: take R49 off after its test, see [C1/gauge](../C1/gauge/README.md).
- Numbers of the shop were read in December 2026. Stock and price change.

Then load the programs: [PROGRAMS.md](../PROGRAMS.md).
"""
    return F


def test(D):
    import copy

    def change(board, i, **k):
        X = copy.deepcopy(D)
        X[board][0][i].update(k)
        return X

    n = next(i for i, r in enumerate(D['D4'][0]) if r['kind'] == 'DS')
    half = f"{(float(D['D4'][0][n]['Rotation_deg']) + 180) % 360:g}"
    gone, twice, count, nobody, bare = (copy.deepcopy(D) for _ in range(5))
    gone['C1'][0].pop(3)
    twice['T1-panel'][0].append(dict(twice['T1-panel'][0][0]))
    count['R1-M'][1][0]['Quantity'] += 1
    nobody['G1-panel'][1][2]['Maker_number'] = ''
    bare['D4'][2].pop(D['D4'][0][5]['Designator'])
    X = {
        'a diode is turned by half a turn': (change('D4', n, Rotation_deg=half), 'turned another way'),
        'x has the wrong sign': (change('R1-N', 40, X_mm=str(-float(D['R1-N'][0][40]['X_mm']) or 9)), 'copper'),
        'a part stands beside the board': (change('C1', 0, X_mm='95'), 'beside the board'),
        'a part has no package': (change('G1-panel', 0, Package=''), 'no package'),
        'a part is missing': (gone, 'parts.csv says'),
        'a part stands there twice': (twice, '2 times'),
        'a kind is counted wrong': (count, 'counted wrong'),
        'a kind has no maker': (nobody, 'nobody says'),
        'a part has no copper': (bare, 'has no copper'),
    }
    blind = [k for k, (d, says) in X.items() if not any(says in b for b in errors(d))]
    print(f'planted faults found: {len(X) - len(blind)} of {len(X)}')
    [print('  not noticed:', b) for b in blind]
    return bool(blind)


def main():
    D = build()
    if '--test' in sys.argv:
        return test(D)
    F, bad = files(D), errors(D)
    if '--check' in sys.argv:
        there = {p.name for p in OUT.iterdir()} if OUT.exists() else set()
        bad += [
            f'{k} is not up to date'
            for k, t in F.items()
            if k not in there or (OUT / k).read_text(encoding='utf-8') != t
        ]
        bad += [f'{k}: nobody writes this file' for k in sorted(there - set(F))]
    else:
        OUT.mkdir(exist_ok=True)
        for k, t in F.items():
            (OUT / k).write_text(t, encoding='utf-8', newline='\n')
    print(f'board house: {len(D)} boards, {sum(len(P) for P, _, _ in D.values())} places, {len(bad)} faults')
    [print('  ', b) for b in bad[:40]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
