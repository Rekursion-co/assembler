"""Price of a module: bought parts, material and screws. Writes price.csv into its folder. python price.py N21

A board that the factory makes takes its price from the table of that board. As long as that table is missing the price says NO DATA.
"""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = ROOT / 'design/Modules' / sys.argv[1]
# US dollars per kg and the share that is cut away, both as in design/data/cost_lines.csv. PEEK and glass are guesses
KG = [('EN AW-6082', 5.25), ('steel', 2.5932), ('stainless', 97.2447), ('PETG', 15.6), ('PEEK or FR4', 97.2447), ('polycarbonate', 9.6207), ('glass', 97.2447)]
WASTE = 1.25
SCREW = 0.0778


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def board(name, row):
    for table in ('savings.csv', 'price.csv'):  # a board that takes the place of nothing has only a price
        path = ROOT / 'electronics' / name / table
        if path.exists():
            return next(float(r['value']) for r in read(path) if r['name'] == row)
    return None


def lines():
    for r in read(HERE / 'purchased.csv'):
        own, _, row = r['each_USD'].partition(' ')
        each = board(r['name'].split()[0], row) if own == 'BOARD' else float(own)
        yield 'bought', r['name'], float(r['quantity']), each, r['basis'] or 'board'
    for r in read(HERE / 'parts.csv'):
        rate = next(v for k, v in KG if r['material'].startswith(k))
        yield 'material', r['name'], int(r['quantity']), float(r['kg_each']) * WASTE * rate, 'similar'
    yield 'material', 'screws', sum(int(r['count']) for r in read(HERE / 'joints.csv')), SCREW, 'similar'


def main():
    out, total = [], {'bought': 0.0, 'material': 0.0}
    for group, name, n, each, basis in lines():
        cost = None if each is None else n * each
        total[group] = None if cost is None or total[group] is None else total[group] + cost
        out.append([group, name, f'{n:g}', 'NO DATA' if each is None else f'{each:.4f}', 'NO DATA' if cost is None else f'{cost:.2f}', basis])
    with open(HERE / 'price.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['group', 'name', 'quantity', 'each_USD', 'USD', 'basis'])
        w.writerows(out)
        for g, v in total.items():
            w.writerow(['total', g, '', '', 'NO DATA' if v is None else f'{v:.2f}', ''])
    print(total)
    print('without the boards:', round(sum(float(r[4]) for r in out if r[4] != 'NO DATA'), 2))


if __name__ == '__main__':
    main()
