"""Draws the shop drawings and the pictures of N21 from look.json, which build.py --write leaves behind: python draw.py [--sheets | --pictures]"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(OUT.parent / 'tools'))
sys.dont_write_bytecode = True
from sheets import block, colour, picture, sheets  # noqa: E402


def main():
    if '--pictures' not in sys.argv:
        sheets(OUT, 'N21 board finisher, shop drawings')
    if '--sheets' not in sys.argv:
        look = json.loads((HERE / 'look.json').read_text(encoding='utf-8'))['solids'].items()
        own = [(p, q, colour(n, stuff, g), 0.35 if n.endswith('_chain') else 1.0) for n, (p, q, g, stuff) in look if n != 'window']
        near = []
        for r in csv.DictReader(open(OUT / 'neighbours.csv', encoding='utf-8')):
            if r['when'] == 'lowered':
                near.append((*block(r), '#1e7a46' if 'PCB' in r['name'] else '#e3e7eb', 1.0))
        picture(own + near, OUT / 'module.png', (-38, 32), 3)
        picture([(p, q, colour(n, stuff, g), 1.0) for n, (p, q, g, stuff) in look if g == 'z'], OUT / 'head.png', (28, -14), 8)


if __name__ == '__main__':
    main()
