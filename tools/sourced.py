"""Sorts everything that the line buys into families and writes the sums into planning/sourced.csv. The words in that table are written by hand.
Then works out what one factory costs with our own boards and sensors, and with the modules that make them: planning/price_with_boards.csv.

parts_USD is the price of the parts, today_USD the same with freight, duty, spare parts and reserve, as in design/data/cost_parts_only.csv.
"""

import csv
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
GROUPS = ('order', 'slides', 'control', 'central', 'material', 'contract')
RESERVE, FREIGHT = 1.2, 1.14  # freight, duty and spare parts, only on what is bought ready-made: planning/freight.csv


def read(path):
    with open(ROOT / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def families():
    rules = [
        (r['family'], r['group'], re.compile(r['match']), re.compile(r['except'] or '$^'))
        for r in read('planning/sourced_rules.csv')
    ]
    out = {}
    for r in read('design/data/cost_lines.csv'):
        if r['group'] not in GROUPS:
            continue
        hit = {f for f, g, m, no in rules if g == r['group'] and m.search(r['name']) and not no.search(r['name'])}
        assert len(hit) == 1, f"{r['group']} {r['name']}: belongs to {sorted(hit) or 'no family'}"
        usd = float(r['mid_USD'] or 0)
        q = out.setdefault(hit.pop(), [0, 0.0, 0.0])
        q[0] += 1
        q[1] += usd
        q[2] += usd * RESERVE * (1.0 if r['group'] in ('material', 'contract') else FREIGHT)
    return out


def saving(path, where='first_factory'):
    """What our own boards or sensors save for one factory, from their own tables, several with + between them. first_factory: a board house assembles them. made_here: the line does."""
    out = 0.0
    for p in path.split(' + '):
        if not (ROOT / p).exists():
            return None
        out += next(float(r['value']) for r in read(p) if r['name'] == f'saving.{where}_USD')
    return out


def module(name):
    """Price of an added module with freight and reserve, None while a part has no price."""
    t = [r for r in read(f'design/Modules/{name}/price.csv') if r['group'] != 'total']
    return (
        None
        if any(r['USD'] == 'NO DATA' for r in t)
        else sum(float(r['USD']) * RESERVE * (FREIGHT if r['group'] == 'bought' else 1.0) for r in t)
    )


def with_boards(rows):
    """The price of the parts of one factory step by step. Freight, duty, spare parts and reserve count for the boards as for all that is bought."""
    today = next(float(r['mid_USD']) for r in read('design/data/cost_parts_only.csv') if r['what'] == 'Total')
    by = lambda m, w: [saving(r['saves_from'], w) for r in rows if r['state'] == 'now' and r['made_by'] == m]
    n21, n22 = module('N21'), module('N22')
    save = {(m, w): by(m, w) for m in ('N21', 'N22') for w in ('first_factory', 'made_here')}
    if None in (n21, n22, *sum(save.values(), [])):
        print('no price with boards yet: a board, a sensor or a module has no price')
        return
    save = {k: sum(v) * RESERVE * FREIGHT for k, v in save.items()}
    boards = today - save['N21', 'first_factory']
    sensors = boards - save['N22', 'first_factory'] + n22
    later = today - save['N21', 'made_here'] - save['N22', 'made_here']
    out = [
        ('As it stands, everything bought', today, 'design/data/cost_parts_only.csv'),
        ('With our own boards R1 and D4, assembled by a board house', boards, 'no new machine is needed for this'),
        (
            'The same, with our own sensors, and N22 on a bench to calibrate them',
            sensors,
            'boards of the sensors from a board house too. N22 counts in full',
        ),
        (
            'The same, and N21 added to the line',
            sensors + n21,
            'from then on the line makes such boards and sensors itself',
        ),
        ('The next factory, boards and sensors made by the first one', later, 'without a second N21 and N22'),
        ('The next factory with its own N21 and N22', later + n21 + n22, ''),
    ]
    with open(ROOT / 'planning/price_with_boards.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['what', 'parts_USD', 'less_USD', 'less_pct', 'note'])
        w.writerows((n, round(v), round(today - v), round(100 * (today - v) / today, 1), t) for n, v, t in out)
    for n, v, _ in out:
        print(f'{v:8.0f} USD  {n}')


def main():
    S = families()
    rows = read('planning/sourced.csv')
    assert {r['family'] for r in rows} == set(S), {r['family'] for r in rows} ^ set(S)
    whole = sum(q[2] for q in S.values())
    for r in rows:
        n, parts, today = S[r['family']]
        r.update(lines=n, parts_USD=round(parts), today_USD=round(today), share_pct=round(100 * today / whole, 1))
        if r['state'] == 'now':
            v = saving(r['saves_from'])
            r['saves_parts_USD'] = 'NO DATA' if v is None else round(v)
    rows.sort(key=lambda r: -r['today_USD'])
    with open(ROOT / 'planning/sourced.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    for s in ('now', 'next', 'later', 'bought'):
        q = [r for r in rows if r['state'] == s]
        print(
            f"{s:7} {len(q):2} families, {sum(r['today_USD'] for r in q):7} USD with freight and reserve, {sum(r['parts_USD'] for r in q):7} USD parts"
        )
    print(f'all     {whole:.0f} USD')
    with_boards(rows)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
