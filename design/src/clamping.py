"""How much metal the vice holds in every outline program. Reads Outlines/*.nc, which are not kept in git, and saves Outlines/clamping.csv, which is."""

import csv
import pathlib
import re

OUT = pathlib.Path(__file__).resolve().parents[1] / 'Outlines'


def one(path, thick):
    t = path.read_text(encoding='utf-8', errors='replace')
    x, y, z = map(float, re.search(r'BLOCK (\S+) X (\S+) X (\S+)\)', t).groups())
    cut = -min((float(v) for v in re.findall(r'Z(-[\d.]+)', t)), default=0.0)
    cutter = max((float(v) for v in re.findall(r'MILL ([\d.]+)', t)), default=0.0)
    return dict(
        program=path.name,
        block=f'{x:g}x{y:g}x{z:g}',
        cut_deep_mm=round(cut, 1),
        cutter_mm=cutter,
        grip_mm=round(z - cut + thick, 1),
    )


def main():
    rows = []
    for r in csv.DictReader(open(OUT / 'index.csv', encoding='utf-8-sig')):
        for p in r['programs'].split():
            if '_o_' in p:
                k, s = re.search(r'_o_(\w)([pn])\.nc', p).groups()
                more = re.search(rf"side {k}{'[+]' if s == 'p' else '-'}: take the block ([\d.]+) mm", r['note'])
                rows.append(one(OUT / p, float(more[1]) if more else 0.0))
    with open(OUT / 'clamping.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    print(len(rows), 'clampings, held on less than 8 mm:', sum(r['grip_mm'] < 7.99 for r in rows))


if __name__ == '__main__':
    main()
