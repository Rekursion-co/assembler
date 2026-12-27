"""The electric design of the four cells: devices, wires, terminals, circuits, earth, places in the cabinet, drawings.

python design/src/cellwires.py           writes design/<cell>/electrical/
python design/src/cellwires.py --check   says whether the saved tables are old. Exit code 1 if one is
"""

import csv
import io
import pathlib
import sys

sys.dont_write_bytecode = True
import celldevices

H = pathlib.Path(__file__).resolve().parents[1]


def text(rows, head=None):
    f = io.StringIO()
    w = csv.DictWriter(f, head or list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def channels(cell):
    return [
        dict(module=f'M{i}', type=m['type'], channel=k, direction='in' if kind in celldevices.IN else 'out' if kind != 'can' else 'both', kind=kind, device=dev, signal=t)  # fmt: skip
        for i, m in enumerate(cell.modules, 1)
        for k, (dev, kind, t) in sorted(m['used'].items())
    ]


def files():
    """{path below design/: text of the file}"""
    out = {}
    for name in celldevices.CELLS:
        cell = celldevices.build(name)
        out[f'{name}/electrical/devices.csv'] = text(cell.devices)
        out[f'{name}/electrical/channels.csv'] = text(channels(cell))
    return out


def main():
    old = 0
    for path, t in files().items():
        p = H / path
        if '--check' in sys.argv:
            if not p.exists() or p.read_text(encoding='utf-8') != t:
                print('old:', path)
                old += 1
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding='utf-8', newline='\n')
        print(path, t.count('\n') - 1)
    return old


if __name__ == '__main__':
    sys.exit(bool(main()))
