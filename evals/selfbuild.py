"""How much of itself could the factory make? Counts parts, joints and money.

The answer is an upper limit. It asks only whether a part fits into the machine that would make it,
not whether that machine would make it well. Nothing has been made yet.

python evals/selfbuild.py
"""

import collections
import csv
import pathlib
import re
import sys

DESIGN = pathlib.Path(__file__).resolve().parents[1] / 'design'
OUT = pathlib.Path(__file__).with_name('selfbuild.csv')
# largest part each machine of the factory can make, in mm, sorted from long to short. From the travels in design/data/axes.csv
MILL = (84, 70, 35)
CELL = (468, 236, 100)  # the mill cell of design/Mill, the room for blanks on its pallet
LONG = (2400, 600, 135)  # the long mill of design/LongMill, beside the line
BAR = (3000, 120, 120)  # holes in a bar that is turned end for end there
PRINTER = (100, 80, 60)
FOLDER = (180, 140, 1)
SCREW = 3  # largest thread the screwdriver N11 has a bit for
TRAY = 290  # mm, longest assembly on a tray


def rows(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def num(text):
    try:
        return float(text)
    except ValueError:
        return 0.0


def sides(size):
    return tuple(sorted((num(v) for v in str(size).split('x')), reverse=True))


def fits(part, machine):
    return len(part) == 3 and all(p <= m for p, m in zip(part, machine))


def parts():
    """Every made part: name, sides, material."""
    for f in sorted(DESIGN.glob('Machines/*/parts.csv')) + [DESIGN / 'Frame/parts.csv']:
        for p in rows(f.relative_to(DESIGN)):
            if p['make'] == 'MAKE':
                yield p['name'], sides(p['size']), p['grade']
    for r in rows('Stages/stageparts.csv'):
        yield r['name'], sides(r['size']), r['note']
    for r in rows('Slides/slides.csv') + rows('Units/units.csv') + rows('Units/feeds.csv'):
        yield r['name'], sides(r['size']), r['material']


def way(size, material):
    m = material.lower()
    if re.search(r'\b(petg|pla|pa12|nylon|asa)\b|print', m):  # whole words: 'plates' is steel
        return 'printer H-Polymer' if fits(size, PRINTER) else 'too big for H-Polymer'
    if size and size[-1] <= FOLDER[2]:
        return 'folding press H-Form-press' if fits(size, FOLDER) else 'too big for H-Form-press'
    if fits(size, MILL):
        return 'mill H-Mill-drill'
    if fits(size, CELL):
        return 'mill cell'
    if fits(size, LONG) or fits(size, BAR):
        return 'long mill'
    return 'too big for every mill'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    count = collections.Counter(way(s, m) for _, s, m in parts())
    total = sum(count.values())
    inside = sum(n for k, n in count.items() if not k.startswith('too'))

    small = every = 0
    for f in sorted(DESIGN.glob('Machines/*/joints.csv')) + [DESIGN / 'Frame/joints.csv']:
        for j in rows(f.relative_to(DESIGN)):
            m = re.match(r'M([\d.]+)', j['screw'])
            if (
                j['type'] == 'screw' and m and j.get('replaced') != 'yes'
            ):  # yes: a bought drive took the place of the drawn part
                every += num(j['n'])
                small += num(j['n']) if float(m[1]) <= SCREW and 'Frame' not in str(f) else 0

    money = collections.Counter()
    for r in rows('data/cost_lines.csv'):
        money[r['part']] += num(r['mid_USD'])
    raw = money['Material and fasteners']
    bought = money['Bought parts of the machines'] + money['Motors, control and wiring'] + money['Contract-made parts']

    result = [
        ('parts_in_reach', 'Made parts that fit into a machine of the factory', inside / total, f'{inside} of {total}'),
        (
            'screws_in_reach',
            f'Screws up to M{SCREW}, the size N11 can drive',
            small / every,
            f'{small:.0f} of {every:.0f}',
        ),
        (
            'money_as_material',
            'Money for parts that is spent on raw material',
            raw / (raw + bought),
            f'US${raw:,.0f} of US${raw + bought:,.0f}',
        ),
        ('proven', 'Parts of itself the factory has really made', 0.0, 'nothing has been built'),
    ]
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['id', 'question', 'share', 'detail'])
        w.writerows([a, b, round(c, 4), d] for a, b, c, d in result)
    for _, q, share, detail in result:
        print(f'{share:6.1%}  {q}: {detail}')
    print('\nMade parts by the machine that would make them:')
    for k, n in count.most_common():
        print(f'{n:6}  {k}')


if __name__ == '__main__':
    main()
