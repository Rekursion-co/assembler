"""Writes docs/machines.md from planning/machines.csv, the evidence ledger and the design tables.

python tools/docs.py
"""

import csv
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
FAMILY = {
    'N': 'The line itself. Trays travel past these stations.',
    'H': 'Turn raw metal and plastic into parts.',
    'C': 'Make and test circuit boards.',
    'E': 'Make and test wiring, coils, motors and power modules.',
    'A': 'Put things together and look after the tools.',
    'L': 'Bring parts in and send finished work out.',
    'S': 'Keep everything comparable: gauges, dry air and service packs.',
}


def read(path):
    with open(ROOT / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main():
    machines = read('planning/machines.csv')
    size = {r['module']: r for r in read('design/data/machines.csv')}
    level = {r['machine']: r['level'] for r in read('evals/evidence.csv')}
    findings = {}
    for f in (f for f in read('planning/findings.csv') if f['state'] != 'fixed'):
        for m in f['machines'].split():
            findings.setdefault(m, []).append(f['id'])
    out = [
        '# The 56 machines',
        '',
        'Made by `python tools/docs.py`. Change [planning/machines.csv](../planning/machines.csv) and not this file.',
        '',
        'The [level](../evals/README.md#evidence) says how far a machine is proven. E1 means simulated only.',
    ]
    for key, text in FAMILY.items():
        group = [m for m in machines if m['id'].startswith(key)]
        out += [
            '',
            f"## {group[0]['family']}",
            '',
            text,
            '',
            '| Machine | What it does | Parts | Axes | Level | Findings |',
            '|---|---|---:|---:|---|---|',
        ]
        for m in group:
            s = size[m['id']]
            open_ = ', '.join(findings.get(m['id'], []))
            out.append(
                f"| [{m['id']}](../design/Machines/{m['id']}/README.md) {m['name']} | {m['does']} | {s['items']} | {s['axes']} | {level[m['id']]} | {open_} |"
            )
    (ROOT / 'docs/machines.md').write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')
    print('docs/machines.md:', len(machines), 'machines')
    state()


def state():
    """Numbers on the first page that would otherwise grow old."""
    F = read('planning/findings.csv')
    n = {s: sum(f['state'] == s for f in F) for s in ('open', 'proof', 'fixed')}
    danger = sum(f['state'] != 'fixed' and f['severity'] == 'danger' for f in F)
    total = next(r['mid_USD'] for r in read('design/data/cost_parts_only.csv') if r['what'] == 'Total')
    lines = read('design/data/cost_lines.csv')
    bought = ('order', 'slides', 'control', 'central', 'material', 'contract')
    money = lambda b: sum(float(r['mid_USD']) for r in lines if r['group'] in bought and b in ('', r['basis']))
    # the price after the last planned step, and after the last one that a finding still forbids
    plan = {
        r['state']: round(float(r['line_USD']), -3) for r in read('planning/price_plan.csv') if r['state'] != 'open'
    }
    plan = {k: int(v) for k, v in plan.items()}
    share = money('guess') / money('')
    guess = f'{share:.0%}' if share > 0.01 else 'Less than 1 %'
    d = next(r for r in read('design/data/schedule_cases.csv') if r['case'].startswith('Plan with'))
    ours = {r['what']: r for r in read('planning/price_with_boards.csv')}
    ours = next((r for w, r in ours.items() if w.startswith('The same, with our own sensors')), None) or next(
        r for w, r in ours.items() if w.startswith('With our own boards')
    )
    what = 'boards and sensors' if 'sensors' in ours['what'] else 'two boards'
    own = {r['id']: f"{float(r['share']) * 100:.0f} %" for r in read('evals/selfbuild.csv')}
    new = dict(
        fit=own['parts_in_reach'],
        screws=own['screws_in_reach'],
        raw=own['money_as_material'],
        findings=f"[{len(F)} findings](planning/findings.csv) from reviews: {n['open']} open, {n['proof']} solved on paper and waiting for a test, {n['fixed']} solved. {danger} that are not solved could hurt somebody",
        price=f"About US${plan['planned']:,} for the first line with the boards that our findings allow today, with freight and 20 % reserve. The limit is US$150,000. US${plan['proof first']:,} once our step drive may also move axes that can fall. [Every step](planning/price_plan.csv). With all machines and everything bought it would be US${int(total):,}. {guess} of the money for parts rests on guesses, the rest on prices from shops. Nobody has quoted",
        boards=f"With our own {what} the parts of a line without our cells cost US${int(ours['parts_USD']):,}, {float(ours['less_pct']):.0f} % less. [How that is worked out](planning/price_with_boards.csv)",
        days=f"{d['median_days']} days in the middle and {d['worst_days']} in the worst of {d['runs']} calculated runs with breakdowns, scrap and repeated tests",
    )
    for name, keys in {
        'README.md': ['findings', 'price', 'boards', 'days', 'fit'],
        'simulation/README.md': ['days'],
        'docs/self-build.md': ['fit', 'screws', 'raw'],
    }.items():
        p = ROOT / name
        text = p.read_text(encoding='utf-8')
        for k in keys:
            text, hits = re.subn(rf'(<!-- {k} -->).*?(<!-- /{k} -->)', lambda m: m[1] + new[k] + m[2], text)
            assert hits == 1, f'{name} needs one place for {k}'
        p.write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
