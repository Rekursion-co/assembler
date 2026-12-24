"""Runs every engineering model and writes models/results.csv.

python models/run.py             all models
python models/run.py heat        one area
python models/run.py --json      for other programs
"""

import argparse
import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
from models import cost, electrical, guides, heat, making, motion, process, safety, structure, vision  # noqa: E402

MODELS = dict(
    motion=motion,
    structure=structure,
    heat=heat,
    electrical=electrical,
    safety=safety,
    tolerance=guides,
    making=making,
    process=process,
    vision=vision,
    cost=cost,
)
OUT = pathlib.Path(__file__).with_name('results.csv')


def calculate(areas=None):
    return [r for a, m in MODELS.items() if not areas or a in areas for r in m.run()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('area', nargs='*', choices=[[], *MODELS])
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    found = calculate(a.area)
    if a.json:
        print(json.dumps([r.row() for r in found], ensure_ascii=False, indent=1))
        return
    for r in found:
        value = '-' if r.value is None else f'{r.value:g} {r.unit}'
        limit = '' if r.limit is None else f"{'≤' if r.better == 'lower' else '≥'} {r.limit:g}"
        print(f'{r.status:8}{r.id:32}{value:>20}  {limit:10}{r.worst[:80]}')
    if not a.area:
        with open(OUT, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, found[0].row())
            w.writeheader()
            w.writerows(r.row() for r in found)
    n = {s: sum(r.status == s for r in found) for s in ('PASS', 'FAIL', 'NO DATA')}
    print(f"\n{n['PASS']} pass, {n['FAIL']} fail, {n['NO DATA']} have no data yet")


if __name__ == '__main__':
    main()
