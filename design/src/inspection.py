"""Inspection plan: which sizes are measured, with what tool, inside which limits, how many of them, and what happens when one is wrong. Made from the drawings' own data.

    python inspection.py           Parts/inspection.csv, Parts/gauges.csv and Papers/Inspection_plan.md
    python inspection.py --check   reads the plan back against the sheets and hole tables
    python inspection.py --test    plants faults, each must be noticed

Order: 1 bearing seats, 2 rail faces, 3 dowels and reamed holes, 4 shafts and spigots, 5 bearing depths, 6 slide gaps, 7 welded parts, 8 ball screw ends. All other sizes follow the rule for
the first piece in the text. Limits come from fits.py (ISO 286) and from the notes of the parts. How far a tool can be off are usual figures of DIN 863 and DIN 878, taken as assumptions
until the tools are bought. A tool may use up a third of the limits at most. Not reviewed by a machinist yet."""

import collections as C, csv, math, pathlib, re, sys

sys.dont_write_bytecode = True
import fits, turnedends

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
f = lambda v: f'{float(v):.3f}'.rstrip('0').rstrip('.')
# tool: what it can be off, in mm, and the sizes it takes. 0: the gauge itself is made to the limits
TOOL = {
    'plug gauge, go and no-go': (0.0, 0, 50),
    'bore gauge set with a ring': (0.0025, 6, 60),
    'inner micrometer with three points': (0.004, 6, 60),
    'outside micrometer': (0.002, 0, 100),
    'depth micrometer': (0.004, 0, 50),
    'dial indicator on the surface plate': (0.005, 0, 1000),
    'feeler gauges': (0.01, 0, 1),
    'height gauge on the surface plate': (0.03, 0, 1000),
    'thread ring gauge': (0.0, 2, 20),
    'ground rod through both bores': (0.0, 3, 40),
}
SHARE = 1 / 3
GROUP = {
    1: 'Bearing seats',
    2: 'Rail faces',
    3: 'Dowels and reamed holes',
    4: 'Shafts and spigots',
    5: 'Bearing depths',
    6: 'Slide gaps',
    7: 'Welded parts',
    8: 'Ball screw ends',
}
MINUTES = {1: 2.0, 2: 4.0, 3: 0.5, 4: 1.0, 5: 1.0, 6: 2.0, 7: 5.0, 8: 3.0}  # for one place. Assumed
WRONG = {
    'seat': 'Too small: bore again. Up to 0.015 too wide: fix the bearing with retaining compound and write it down. Wider: bore 4 mm over, glue in a ring, bore that. Second fault in a row: stop, set the boring head again',
    'loose': 'Too small: bore or ream again. Too wide: the bearing would turn in it, make the part again. Second fault in a row: stop, set the boring head again',
    'dowel': 'Too small: ream again. Too wide: ream for the next dowel size in both parts and mark them as a pair. Second fault in a row: new reamer',
    'shaft': 'Too thick: turn or polish again. Too thin: make it again. Bought ground rod outside the limits: send the lot back',
    'rail': 'High spots: scrape or mill again. More than 0.05 off: shim with foil only under the whole length, else mill again. Then measure the run of the carriage',
    'depth': 'Too shallow: bore deeper. Too deep: put a shim ring under the bearing, so that the cover still clamps it',
    'gap': 'Too tight: mill the channel again. Too wide: foil under the keeper, up to 0.2 mm. More: new slider, made to the channel',
    'weld': 'Further than its metal to spare: bend it cold in the press and measure again. Still too far: weld on metal or make the piece again. A crack: grind out, weld again',
    'screw': 'Send it back to the maker with the sheet. Do not grind it here',
}
B_IN = (13, 16, 17, 19, 21, 22, 24, 26, 28, 30, 32, 35, 37, 42, 47, 52, 55, 62)  # outside diameters of ball bearings


def tool(size, upper, lower, inside):
    """The simplest tool that takes at most a third of the limits."""
    w = upper - lower
    for t in (
        ('inner micrometer with three points', 'bore gauge set with a ring', 'plug gauge, go and no-go')
        if inside
        else ('outside micrometer',)
    ):
        off, a, b = TOOL[t]
        if a <= size <= b and off <= SHARE * w + 1e-9:
            return t
    return None


def lines():
    out = []

    def add(group, where, part, pieces, what, size, upper, lower, tool_, many, wrong, place=''):
        out.append(
            dict(
                group=group,
                sheet=where,
                part=part,
                pieces=pieces,
                what=what,
                size=f(size) if size != '' else '',
                upper_mm=f(upper),
                lower_mm=f(lower),
                tool=tool_ or 'NO TOOL',
                how_many=many,
                if_wrong=WRONG[wrong],
                place=place,
                minutes=round(MINUTES[group] * pieces, 1),
            )
        )

    note = {}
    for t in ('Units/units', 'Units/feeds', 'Slides/slides', 'Slides/own', 'Stages/stageparts'):
        for r in rd(t + '.csv'):
            note[r['name']] = r['note']
    # every fit on the sheets
    for r in rd('data/fits.csv'):
        d, up, low, inside = float(r['size']), float(r['upper_mm']), float(r['lower_mm']), r['inside'] == '1'
        t = note.get(r['part'], '')
        seat = inside and (
            d in B_IN and 'bearing' in t.lower() or re.search(rf'(?<![\d.]){f(d)} ?{r["fit"]}[^.]*bearing', t)
        )
        g = 1 if seat else 3 if inside else 4
        kind = 'seat' if seat and r['fit'][0] == 'H' else 'loose' if seat else 'dowel' if inside else 'shaft'
        many = (
            'all'
            if seat
            else (
                'all of the first part, then the first and last of each part'
                if inside
                else (
                    'all'
                    if up - low <= 0.013 and 'ground' not in t and 'pin' not in t
                    else 'one in five of the bought rod, all that were turned here'
                )
            )
        )
        add(
            g,
            f"{r['file']}, page {r['page']}, line {r['line']}",
            r['part'],
            int(r['quantity']),
            f"{'bore' if inside else 'outside'} Ø{f(d)} {r['fit']}",
            d,
            up,
            low,
            tool(d, up, low, inside),
            many,
            kind,
            f"{r['a']} to {r['b']}",
        )
    # fits of the machine parts and of the frame
    for d in sorted((H / 'Machines').iterdir()) + [H / 'Frame']:
        by = C.Counter()
        for h in rd(f'{d.relative_to(H)}/holes.csv'):
            if h['kind'] in ('reamed', 'bearing bore', 'spigot'):
                code = {'reamed': 'H7', 'bearing bore': 'N7'}.get(h['kind']) or turnedends.table()[
                    d.name, h['item'], h['joint']
                ][0]
                by[h['item'], h['kind'], float(h['dia']), h['depth'], code] += 1
        for (no, kind, s, deep, code), n in sorted(by.items()):
            up, low = (v / 1000 for v in fits.limits(s, code))
            inside = kind != 'spigot'
            add(
                1 if kind == 'bearing bore' else 3 if inside else 4,
                f"{d.relative_to(H).as_posix()}/drawings.pdf, part {no}",
                f'{d.name} {no}',
                n,
                f"{'bore' if inside else 'spigot'} Ø{f(s)} {code} x {f(deep)}",
                s,
                up,
                low,
                tool(s, up, low, inside),
                'all',
                'loose' if kind == 'bearing bore' else 'dowel' if inside else 'shaft',
            )
        for j in rd(f'{d.relative_to(H)}/joints.csv'):
            m = re.match(r'(\d+)x([\d.]+)', j['dowels'] or '')
            if m and j.get('replaced') != 'yes':  # nobody reams a joint that is gone
                s = float(m[2])
                up, low = (v / 1000 for v in fits.limits(s, 'H7'))
                add(
                    3,
                    f"{d.relative_to(H).as_posix()}/drawings.pdf, joint {j['key']}",
                    f"{d.name} {j['a']} and {j['b']}",
                    int(m[1]),
                    f"dowel holes Ø{f(s)} H7, reamed together at assembly",
                    s,
                    up,
                    low,
                    tool(s, up, low, True),
                    'the first and last of each joint',
                    'dowel',
                )
    # faces under rails
    seen = C.OrderedDict()
    for r in rd('Stages/fixings.csv'):
        m = re.match(r'rail of (.*)', r['clear_part'])
        if m:
            seen.setdefault((r['axis'], m[1], r['thread_part']), r)
    for (axis, item, on), r in seen.items():
        add(
            2,
            'Stages/brackets.pdf' if on.startswith('J') else f"Machines/{r['machine']}/drawings.pdf",
            f'{on}, under the rail of {axis} {item}',
            1,
            'face under the rail: flat over its whole length',
            '',
            0.02,
            0,
            'dial indicator on the surface plate',
            'all',
            'rail',
        )
    for r in rd('Stages/stageparts.csv'):
        if r['role'] == 'rail':
            add(
                2,
                'Stages/drives.pdf',
                r['name'],
                1,
                'face under the rail: flat over its whole length',
                '',
                0.02,
                0,
                'dial indicator on the surface plate',
                'all',
                'rail',
            )
    for t in ('Units/feeds', 'Units/units', 'Slides/own'):
        for r in rd(t + '.csv'):
            if re.search(r'for the rail|rail seats|flat within', r['note']):
                m = re.search(r'(?:flat|level) within ([\d.]+\d)', r['note'])
                add(
                    2,
                    ('Slides/drawings' if t == 'Slides/own' else t) + '.pdf',
                    r['name'],
                    int(float(r.get('number') or 1)),
                    'face under the rail or the table: flat over its whole length',
                    '',
                    float(m[1]) if m else 0.02,
                    0,
                    'dial indicator on the surface plate',
                    'all',
                    'rail',
                )
    # depth of the bearing pockets: the cover must press on the bearing, not on the block
    for r in rd('Stages/stageparts.csv'):
        m = re.search(r'pocket ([\d.]+) H6 x ([\d.]+) mm', r['note'])
        if m:
            add(
                5,
                'Stages/drives.pdf',
                r['name'],
                1,
                f'depth of the pocket Ø{m[1]}: 0.05 less than the two bearings together. Measure those first',
                float(m[2]) - 0.05,
                0.02,
                -0.02,
                'depth micrometer',
                'all',
                'depth',
            )
        m = re.search(r'bore ([\d.]+) H7 x ([\d.]+) mm for two (\d+)', r['note'])
        if m:
            add(
                5,
                'Stages/drives.pdf',
                r['name'],
                1,
                f'depth of the bore Ø{m[1]} for two bearings {m[3]}',
                float(m[2]),
                0.05,
                -0.05,
                'depth micrometer',
                'all',
                'depth',
            )
    for r in rd('Slides/slides.csv'):
        if '+0.1/+0.2' in r['note']:
            add(
                6,
                'Slides/drawings.pdf',
                r['name'],
                1,
                'gap between channel and slider, both sides together',
                '',
                0.2,
                0.1,
                'feeler gauges',
                'all',
                'gap',
            )
    # welded parts: before the milling and after it
    for r in rd('data/weldments.csv'):
        w = f"{r['machine']} {r['part']}"
        face = f"face {r['axis']}{r['side']} at {r['at']}"
        if r['way'] == 'mill':
            add(
                7,
                'Parts/weldments.pdf',
                w,
                1,
                f'{face}, before milling: how far it has moved',
                r['at'],
                float(r['to_spare_mm']),
                -float(r['to_spare_mm']),
                'height gauge on the surface plate',
                'all',
                'weld',
            )
        if r['datum'] == '1':
            add(
                7,
                'Parts/weldments.pdf',
                w,
                1,
                f'{face}, the datum, after milling: flat',
                '',
                0.05,
                0,
                'dial indicator on the surface plate',
                'all',
                'rail',
            )
    bores = C.defaultdict(set)
    for w in {(r['machine'], r['part']) for r in rd('data/welds.csv')}:
        for h in rd(f'Machines/{w[0]}/holes.csv'):
            if h['item'] == w[1] and h['kind'] == 'bearing bore':
                k = h['axis']
                bores[(*w, k, *(h[v] for v in 'xyz' if v != k))].add(h['into'])
    for (m, no, k, *_), s in sorted(bores.items()):
        if len(s) > 1:
            add(
                1,
                f'Machines/{m}/drawings.pdf, part {no}',
                f'{m} {no}',
                1,
                f'the two bores along {k} for one shaft: in line',
                '',
                0.02,
                0,
                'ground rod through both bores',
                'all',
                'loose',
            )
    if (H / 'Stages/ball_screws.csv').exists():
        for r in rd('Stages/ball_screws.csv'):
            d = float(r['journal_h6'])
            up, low = (v / 1000 for v in fits.limits(d, 'h6'))
            add(
                8,
                f"Stages/ball_screws.pdf, {r['no']}",
                f"screw {r['no']} {r['part_number']}",
                int(r['pieces']),
                f"journal Ø{f(d)} h6 for the bearings, thread {r['thread']} with a ring gauge",
                d,
                up,
                low,
                tool(d, up, low, False),
                'all',
                'screw',
            )
    names = sorted((r['module'] for r in rd('data/machines.csv')), key=len, reverse=True)
    own = {r['no']: r['machine'] for r in [*rd('Stages/adapters.csv'), *rd('Holders/holders.csv')] if r['no']} | {
        r['no']: r['used_for'] for r in rd('Stages/ball_screws.csv')
    }
    for r in out:
        t = f"{own.get(re.split(r'[_, ]', r['part'].replace('screw ', ''))[0], '')} {r['part']} {r['sheet']}"
        r['machine'] = next((n for n in names if n in t), 'Frame')
    out.sort(key=lambda r: r['group'])
    return [dict(no=f'I{n:04d}', **r) for n, r in enumerate(out, 1)]


def gauges(L):
    """What has to be on the bench: tools, and the fixed gauges by size."""
    need = C.OrderedDict()
    for r in L:
        k = (
            r['tool']
            if 'plug' not in r['tool'] and 'ring' not in r['tool']
            else (
                r['tool'] + ', ' + re.search(r'Ø[\d.]+ \w\d', r['what'])[0]
                if re.search(r'Ø[\d.]+ \w\d', r['what'])
                else r['tool']
            )
        )
        e = need.setdefault(k, [0, 9e9, 0.0])
        e[0] += int(r['pieces'])
        if r['size']:
            e[1], e[2] = min(e[1], float(r['size'])), max(e[2], float(r['size']))
    return [
        dict(
            tool=k,
            smallest=f(v[1]) if v[1] < 9e9 else '',
            largest=f(v[2]) if v[2] else '',
            places=v[0],
            can_be_off_mm=TOOL[next(t for t in TOOL if k.startswith(t))][0],
        )
        for k, v in sorted(need.items())
    ]


TEXT = """# Inspection plan

Made by `src/inspection.py` from the sheets, the hole tables and the notes of the parts. The list is `Parts/inspection.csv`, one line for each size that decides whether a machine runs. The tools are in `Parts/gauges.csv`. **Not reviewed yet. A machinist has to read it and sign below before the first part is made.**

## Order

{groups}

{n} lines, {p} places, about {h:.0f} hours at the inspection bench.

## Rules

1. Clean the part, let it lie at the bench until it is as warm as the tool. Aluminium grows by 0.0005 mm for each 22 mm and degree.
2. Set the micrometer or the bore gauge with its ring or block at the start of each shift. Write the date on the card of the tool.
3. Measure a bore in two directions and at both ends. The worst of the four counts.
4. A tool may be off by a third of the limits at most. The column `tool` names one that keeps to this.
5. **First piece of each program:** all sizes of its sheet, with the caliper to ISO 2768-m, threads with the screw or the thread gauge. The program is free after that.
6. **Every tenth piece after that, and the last one:** the outside sizes and one hole of each kind.
7. Lines of this plan that say "all" are measured on every piece.

## A wrong part

1. Put it into the red box. Write part number, size found and date on a label. It does not go back into the lot.
2. Look at the column `if_wrong`: it says what may be done again and when the part is made new.
3. Check the last good piece and everything made after it.
4. Two wrong ones in a row: stop the machine. Look at the tool, its length and the clamping before the next part.
5. A part that is used although it is off needs a line in the record with the name of the person who allowed it.

## Record

`Parts/inspection.csv` is the form. Print it by machine and add: size found, good or not, name, date. Keep it with the papers of the machine.

## Review

| | |
|---|---|
| Machinist | |
| Date | |
| Changes | |
"""


def check(L, X=None):
    """Every fit of the sheets and hole tables stands in the plan with its limits, a tool that is good enough, and an answer for a wrong part."""
    bad = []
    X = X or rd('data/fits.csv')
    have = C.Counter()
    for r in L:
        have[r['part'], r['sheet'], r['what'].split(' x ')[0].split(',')[0]] += 1
        w = float(r['upper_mm']) - float(r['lower_mm'])
        t = next((t for t in TOOL if r['tool'] == t), None)
        if not t:
            bad.append((r['part'], 'no tool for ' + r['what']))
        elif TOOL[t][0] > SHARE * w + 1e-9:
            bad.append((r['part'], f"{r['what']}: {t} is too coarse for {w:.3f} mm"))
        elif r['size'] and not (TOOL[t][1] <= float(r['size']) <= TOOL[t][2]):
            bad.append((r['part'], f"{r['what']}: {t} does not take this size"))
        if not r['if_wrong'] or not r['how_many']:
            bad.append((r['part'], r['what'] + ': nobody knows how many, or what to do with a wrong one'))
        if w <= 0:
            bad.append((r['part'], r['what'] + ': limits upside down'))
    for r in X:
        k = (
            r['part'],
            f"{r['file']}, page {r['page']}, line {r['line']}",
            f"{'bore' if r['inside'] == '1' else 'outside'} Ø{f(r['size'])} {r['fit']}",
        )
        if not have[k]:
            bad.append((r['part'], f'{k[2]} on the sheet is not in the plan'))
    n = sum(
        h['kind'] in ('reamed', 'bearing bore', 'spigot')
        for p in [*sorted((H / 'Machines').glob('*/holes.csv')), H / 'Frame/holes.csv']
        for h in rd(p.relative_to(H))
    )
    m = sum(int(r['pieces']) for r in L if 'part ' in r['sheet'] and r['size'])
    if n != m:
        bad.append(('machines', f'{n} fits in the hole tables, {m} in the plan'))
    g = [int(r['group']) for r in L]
    if g != sorted(g) or g[:1] != [1]:
        bad.append(('plan', 'does not start with the bearing seats'))
    for k in GROUP:
        if k not in g and k != 8:
            bad.append(('plan', f'group {GROUP[k]} is empty'))
    return bad


def test(L):
    missed = []
    n = next(i for i, r in enumerate(L) if r['what'].startswith('bore') and 'micrometer' in r['tool'])
    for name, new in (
        ('a bearing seat missing', L[:n] + L[n + 1 :]),
        (
            'a caliper for a bearing seat',
            [dict(r, tool='height gauge on the surface plate') if i == n else r for i, r in enumerate(L)],
        ),
        ('a wrong fit', [dict(r, what=r['what'].replace(' H', ' N')) if i == n else r for i, r in enumerate(L)]),
        ('no answer for a wrong part', [dict(r, if_wrong='') if i == n else r for i, r in enumerate(L)]),
        ('another order', L[::-1]),
        ('no rail faces', [r for r in L if int(r['group']) != 2]),
    ):
        if not check(new):
            missed.append(('not noticed', name))
    print(f'faults planted 6, not noticed {len(missed)}')
    return missed


def main():
    if '--check' in sys.argv or '--test' in sys.argv:
        L = rd('Parts/inspection.csv')
        bad = check(L)
        if '--test' in sys.argv:
            bad += test(L)
    else:
        L = lines()
        for p, R in (('Parts/inspection.csv', L), ('Parts/gauges.csv', gauges(L))):
            with open(H / p, 'w', newline='', encoding='utf-8') as g:
                w = csv.DictWriter(g, R[0], lineterminator='\n')
                w.writeheader()
                w.writerows(R)
        by = {k: [r for r in L if r['group'] == k] for k in GROUP}
        t = '\n'.join(
            f"{k}. {v}: {len(by[k])} lines, {sum(r['pieces'] for r in by[k])} places. {'Tools: ' + ', '.join(sorted({r['tool'] for r in by[k]})) + '.' if by[k] else ''}"
            for k, v in GROUP.items()
        )
        (H / 'Papers/Inspection_plan.md').write_text(
            TEXT.format(groups=t, n=len(L), p=sum(r['pieces'] for r in L), h=sum(r['minutes'] for r in L) / 60),
            encoding='utf-8',
            newline='\n',
        )
        bad = check([{k: str(v) for k, v in r.items()} for r in L])
    print(
        f"inspection plan: {len(L)} lines, {sum(int(r['pieces']) for r in L)} places, {sum(float(r['minutes']) for r in L) / 60:.0f} h | faults {len(bad)}"
    )
    [print('  ', *b) for b in bad[:30]]
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
