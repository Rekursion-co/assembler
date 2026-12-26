"""Draws the shop drawings and the pictures of N22 from look.json, which build.py --write leaves behind: python draw.py [--sheets | --pictures]"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(OUT.parent / 'tools'))
sys.dont_write_bytecode = True
from sheets import colour, picture, sheets  # noqa: E402

CLEAR = {'cover_south', 'cover_front', 'cover_back', 'lid'}
OWN = {'white': '#ffffff', 'card': '#f6f6f2', 'metal_rod': '#2b2f36', 'lamp_ref': '#1f7a3f', 'eye_ref': '#1f7a3f', 'lever': '#e07a2f', 'rail': '#8a929b', 'scale': '#4c5a68', 'cell_1000': '#d5a63a', 'cell_50': '#d5a63a', 'contacts': '#d5a63a', 'metal_target': '#c0392b', 'step_drive_parts': '#2b2f36', 'calibrator_parts': '#2b2f36'}


def solids(look, without=()):
    for n, (p, q, g, stuff) in look.items():
        if n not in without:
            yield p, q, OWN.get(n) or colour(n, stuff, {'sled': 'y', 'press': 'x', 'lever': 'y'}.get(g, 'fixed')), 0.12 if n in CLEAR else 1.0


def main():
    if '--pictures' not in sys.argv:
        sheets(OUT, 'N22 sensor maker, shop drawings')
    if '--sheets' not in sys.argv:
        look = json.loads((HERE / 'look.json').read_text(encoding='utf-8'))['solids']
        picture(list(solids(look, {'lid'})), OUT / 'module.png', (48, 24), 4)
        near = {n: v for n, v in look.items() if v[2] in ('sled', 'lever', 'press') or n in ('white', 'target_arm', 'post', 'cam', 'rail', 'rail_bar', 'scale', 'end_block')}
        picture(list(solids(near)), OUT / 'nest.png', (52, 22), 7)


if __name__ == '__main__':
    main()
