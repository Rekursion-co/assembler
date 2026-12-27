"""The options of the machine: what can be added to the first line, what it costs and what comes with it. Writes docs/options.md.

python tools/options.py                    writes the page
python tools/options.py --add E-Storage    puts a machine into the first line. --drop takes it out again
python tools/options.py --check            says whether the page is up to date

An option is a row of planning/first_line.csv with the state "option". Its drawings, wiring and moves stay in design/Machines, and its place
in the frame and the cabinets stays free.
"""

import csv
import io
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINE = ROOT / 'planning/first_line.csv'
PAGE = ROOT / 'docs/options.md'


def read(path):
    with open(ROOT / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def needs(m):
    """What a machine brings along: motors, power, wires, a place in the frame, a dock for its tray."""
    size = next(r for r in read('design/data/machines.csv') if r['module'] == m)
    drives = [r for r in read('design/Electrical/drives.csv') if r['machine'] == m]
    rail = [r for r in read('design/Electrical/rails.csv') if r['rail'] == m]
    motion = ROOT / f'design/study/motion/{m}.json'
    return dict(
        kg=float(size['kg']),
        hours=float(size['assembly_h']) + float(size['mech_h']) + float(size['wire_h']),
        made=int(size['make']),
        motors=len(drives),
        boards=len({r['drive'].rsplit('.', 1)[0] for r in drives if '.' in r['drive']}),
        watts=sum(float(r['watts']) for r in drives) + sum(float(r['W_24V']) for r in rail),
        wires=int(float(size['wires'])),
        tray='N02' in motion.read_text(encoding='utf-8'),
    )


def page():
    names = {r['id']: r for r in read('planning/machines.csv')}
    plan = read('planning/price_plan.csv')
    usd = {r['what'].rsplit('(', 1)[1][:-1]: int(r['change_USD']) for r in plan if r['state'] == 'option'}
    line = [r for r in plan if r['state'] in ('planned', 'proof first')][-1]
    rows = [r for r in read('planning/first_line.csv') if r['state'] == 'option']
    out = [
        '# Options',
        '',
        'Made by `python tools/options.py`. Change [first_line.csv](../planning/first_line.csv) and not this file.',
        '',
        'The first line is built without these machines, because its first product needs none of them. Each one is fully drawn. '
        'You can add it when you order the line, or later: its place in the frame, its drawings and its wiring stay as they are.',
        '',
        f'**Everything here is calculated. Nothing has been built.** Prices are for parts with freight and 20 % reserve, on top of US${int(line["line_USD"]):,} for the first line.',
        '',
        '| Option | What it adds | Without it | Adds, US$ |',
        '|---|---|---|---:|',
    ]
    for r in rows:
        m = r['place']
        out.append(
            f'| [{names[m]["name"]}](../design/Machines/{m}/README.md) `{m}` | {names[m]["does"]} | {r["what_gets_worse"]} | {usd[m]:,} |'
        )
    out += [
        '',
        '## What comes with each one',
        '',
        '| Option | Mass, kg | Parts made here | Motors | Drive boards | Power at most, W | Wires | Hours to build and wire | Dock for a tray |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---|',
    ]
    for r in rows:
        n = needs(r['place'])
        out.append(
            f'| `{r["place"]}` | {n["kg"]:.0f} | {n["made"]} | {n["motors"]} | {n["boards"]} | {math.ceil(n["watts"])} | {n["wires"]} | {n["hours"]:.1f} | {"yes" if n["tray"] else "no"} |'
        )
    out += [
        '',
        'A drive board moves four motors, and neighbours share one. So an option often needs only the free places of a board that is there.',
        '',
        '## How to add one',
        '',
        '1. `python tools/options.py --add E-Storage` puts it into the plan of the line. `--drop` takes it out again.',
        '2. `cargo run --release -- price` in `verify/` writes the new price, and `python tools/options.py` this page.',
        '3. If the line runs already: build and wire the machine as in its folder, then add its name to `installed` in `site.json`. '
        '[START.md](../design/Control/START.md) says how each machine is started for the first time.',
        '',
        'The other machines that are missing in the first line are no options: a cell does their job, or nothing uses them. '
        '[first_line.csv](../planning/first_line.csv) gives the reason for each.',
    ]
    return '\n'.join(out) + '\n'


def turn(places, old, new):
    rows = read('planning/first_line.csv')
    for p in places:
        hit = [r for r in rows if r['place'] == p and r['state'] == old and r['what_gets_worse']]
        if not hit:
            sys.exit(f'{p} is not a place with the state "{old}" that can be an option')
        hit[0]['state'] = new
    f = io.StringIO()
    w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    LINE.write_text(f.getvalue(), encoding='utf-8', newline='\n')
    print(', '.join(places), 'is now', new, '- write the price and the page next, see docs/options.md')


def main(a):
    if a[:1] in (['--add'], ['--drop']) and a[1:]:
        return turn(a[1:], *(('option', 'works') if a[0] == '--add' else ('works', 'option')))
    text = page()
    old = PAGE.read_text(encoding='utf-8') if PAGE.exists() else ''
    if a[:1] == ['--check']:
        print('docs/options.md is', 'up to date' if text == old else 'old: python tools/options.py')
        return text != old
    PAGE.write_text(text, encoding='utf-8', newline='\n')
    print('docs/options.md:', text.count('](../design/Machines/'), 'options')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]) or 0)
