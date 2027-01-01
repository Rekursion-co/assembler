"""Metal of the brackets and of the made parts of the stages, as sawn blanks: Parts/stage_metal.csv, one line for each place and price line.

    python -B src/stagemetal.py [--check]   --check: is the saved table still the one that comes out? Exit code 1 if not

The weights come from Parts/cut_list.csv, so nobody has to type one in. The price reads this table: cost.py, first_order.py and
verify/src/models/first_line.rs, which leaves out the places that wait. A bracket that is one part with another has no blank of its own.
"""

import collections as C
import csv
import io
import pathlib
import re
import sys

H = pathlib.Path(__file__).resolve().parents[1]
TABLE = 'Parts/stage_metal.csv'
SAWN = 1.08  # what the saw takes and what is left of a plate, the same share as for "aluminium cut to size" in cost.py
WHAT = 'brackets and made parts of the stages, sawn blanks'  # begins the text of these lines in data/cost_lines.csv


def rd(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def line(material):
    """The line of prices.csv. 7075 costs more than its line says, but there are 2.5 kg of it."""
    if material.startswith('EN AW'):
        return 'aluminium bar'
    return (
        'S275JR'
        if material.startswith('S275')
        else 'steel' if material[:3] in ('C45', '42C', 'S35') or material == 'S235 bright flat' else material
    )


def rows():
    """[(place, price line, kg, blanks)]"""
    brackets = {r['no']: r['machine'] for r in rd('Stages/adapters.csv') if r['no']}
    made = {r['name']: r['axis'].split('/')[0] for r in rd('Stages/stageparts.csv')}
    kg, n, seen = C.Counter(), C.Counter(), set()
    for r in rd('Parts/cut_list.csv'):
        if 'rack' in r['material']:  # cut from the rack bars of the order, which are paid there
            continue
        whose = [x.strip() for x in r['for'].split(';')]
        for x in whose:
            no = re.fullmatch(r'bracket (J\d+)', x)
            place = brackets[no[1]] if no else made.get(x)
            if place:
                assert x not in seen or not no, (x, 'has two blanks')
                seen.add(x)
                kg[place, line(r['material'])] += float(r['kg']) / len(whose)
                n[place, line(r['material'])] += float(r['pieces']) / len(whose)
    return [(*k, round(v, 3), round(n[k])) for k, v in sorted(kg.items())]


def main():
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['place', 'line', 'kg', 'blanks'])
    w.writerows(R := rows())
    path = H / TABLE
    if '--check' in sys.argv:
        old = not path.exists() or path.read_text(encoding='utf-8') != f.getvalue()
        print(TABLE, 'is OLD: run src/stagemetal.py' if old else 'is up to date')
        return old
    path.write_text(f.getvalue(), encoding='utf-8', newline='')
    sums = C.Counter()
    for _, name, kg, _ in R:
        sums[name] += kg
    print(TABLE, {k: round(v, 1) for k, v in sums.items()}, 'kg in', len({r[0] for r in R}), 'places')
    return False


if __name__ == '__main__':
    sys.exit(main())
