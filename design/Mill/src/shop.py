"""The outlined parts that neither the mill cell nor the long mill finishes, as an order list for a shop with a wire: data/shop.csv.
Every outlined part has to be in parts_in_reach.csv of one of the two mills, on this list, or in inputs/used_mill.csv, which the first used mill makes. --check writes nothing and says what would change.
"""

import csv, io, pathlib, re, sys

D = pathlib.Path(__file__).resolve().parents[2]
F = 'Mill/data/shop.csv'
WHY = (  # words of the simulation, what the shop does about it
    ('no cutter is so slim', 'deep narrow hole or slot: start hole and wire'),
    ('no cutter reaches it', 'narrow slot: wire'),
    ('cutter too long', 'deep corner: wire, or a spark with an electrode where the floor is closed'),
    ('too slim to hold', 'thin part: wire it out of a thicker block, then no clamp has to hold it'),
    ('by hand', 'thread or hole at an awkward place: mill, then tap by hand'),
    ('too big', 'larger or taller than our beds take: a mill with 1,000 mm of travel'),
)


def rd(p):
    with open(D / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main(check):
    done = {
        r['part'] for m in ('Mill', 'LongMill') for r in rd(f'{m}/data/parts_in_reach.csv') if r['source'] == 'Outlines'
    }
    waits = {r['place'] for r in rd('../planning/first_line.csv') if r['state'] != 'works'}
    names = sorted(
        {r['place'] for r in rd('../planning/first_line.csv')} | {r['id'] for r in rd('../planning/machines.csv')},
        key=len,
        reverse=True,
    )
    said = {}
    for m in ('LongMill', 'Mill'):
        for r in rd(f'{m}/data/work.csv'):
            if r['program'].startswith('Outlines/') and r['hand']:
                said.setdefault(r['part'], []).append(r['hand'])
    # block, pieces and metal as the mill cell knows them
    size = {r['part']: r for r in rd('Mill/data/work.csv') if r['program'].startswith('Outlines/')}
    out, bad = [], []
    used = {r['part'] for r in rd('Mill/inputs/used_mill.csv')}
    known = {r['key'] for r in rd('Outlines/index.csv') if r['programs']}
    bad += [f'inputs/used_mill.csv: {k} is not drawn, or a mill of ours makes it now' for k in sorted(used) if k in done or k not in known]  # fmt: skip
    for r in rd('Outlines/index.csv'):
        k = r['key']
        if k in done or k in used or not r['programs'] and k not in size:
            continue
        text = ' | '.join(said.get(k, []))
        how = [h for w, h in WHY if w in text]
        if not how and k in size:  # every pass runs, but the simulation leaves metal in corners
            how = ['corner that no cutter fills: wire']
        place = next((n for n in names if re.search(rf'(^|[_ ]){re.escape(n)}([_ ]|$)', k)), 'Frame or shared')
        if not how:
            bad.append(f'{k}: no reason in work.csv')
            continue
        q = size.get(k, {})
        out.append(
            dict(
                part=k,
                place=place,
                first_line='no' if place in waits else 'yes',
                pieces=q.get('pieces', '1'),
                metal={'soft': 'aluminium or plastic: see the cut list'}.get(q.get('metal'), q.get('metal', '')),
                block_mm=r['block'],
                solid=f'outline and solid {k}',
                what_for_the_shop=how[0],
                left_mm3=round(float(r['left'] or 0)),
            )
        )
    f = io.StringIO()
    w = csv.DictWriter(f, out[0], lineterminator='\n')
    w.writeheader()
    w.writerows(out)
    if check:
        if not (D / F).exists() or (D / F).read_text(encoding='utf-8') != f.getvalue():
            bad.append(f'{F} is old, run Mill/src/shop.py')
    else:
        (D / F).write_text(f.getvalue(), encoding='utf-8', newline='\n')
    first = [r for r in out if r['first_line'] == 'yes']
    print(
        f"for a shop: {len(out)} parts, {len(first)} of them in the first line, {sum(int(r['pieces']) for r in first)} pieces | faults {len(bad)}",
        *bad[:12],
        sep='\n' if bad else ' ',
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main('--check' in sys.argv) else 0)
