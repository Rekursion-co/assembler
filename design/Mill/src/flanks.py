"""How low does any tool come beside each blank? Writes data/flanks.csv. Bars and clamps must stay below that.

python design/Mill/src/flanks.py [DESIGN]. DESIGN is a design folder that holds the milling programs, which are held back
(finding F04), so they may lie elsewhere. The table keeps no moves, only heights in mm above the underside of the blank:
thicker: 0, because work.csv and the programs of this cell name the blank as it stands on the pallet. The long mill takes it from the notes of design/Outlines/index.csv
long, short: the lowest tool that reaches past the two long sides and past the two short ones. 99: none does
"""

import csv
import math
import pathlib
import re
import sys

import work

POINT = 10.0  # mm, C10
OVER = 0.3  # mm that a tool may wander: runout, probing, the saw


def thicker(name, notes):
    side = re.search(r'_o_([xyz])([pn])\.nc$', name)
    if not side:
        return 0
    found = re.search(rf'side {side[1]}\{"+" if side[2] == "p" else "-"}: take the block (\d+) mm thicker', notes)
    return int(found[1]) if found else 0


def of_outline(text, size):
    """Lowest tool past the sides across x and across y, over the underside. Reads the moves of a proof program."""
    radius, at, r, low = {}, [-20.0, -20.0, 50.0], 0.0, [99.0, 99.0]
    for line in text.splitlines():
        if t := re.match(r'\(T(\d+) \w+ ([\d.]+)', line):
            radius[int(t[1])] = float(t[2]) / 2
        elif t := re.match(r'T(\d+) M6', line):
            r, at[2] = radius[int(t[1])], 50.0
        elif line.startswith(('G0', 'G1')):
            new = list(at)
            for axis, v in re.findall(r'([XYZ])(-?[\d.]+)', line):
                new['XYZ'.index(axis)] = float(v)
            z = size[2] + min(at[2], new[2])
            for k in (0, 1):
                if min(at[k], new[k]) - r < -0.05 or max(at[k], new[k]) + r > size[k] + 0.05:
                    low[k] = min(low[k], z)
            at = new
    return low


def of_holes(text, size):
    """The same for a drilling program. The cell spots and sinks with one cutter of 10 mm and 90 degrees, C10. It is
    as wide as it is high above its point."""
    block, tools = work.read(text)
    if any(abs(a - b) > 0.1 for a, b in zip(block, size)):
        return None
    low = [99.0, 99.0]
    for (kind, dia), _, moves, holes in tools:
        point = kind in ('spot', 'countersink')
        if point:
            dia = POINT  # the program names 6 mm for a spot and the angle for a countersink
        spots = [(h[0], h[1], h[3], h[4] if len(h) == 5 else 0.0) for h in holes]
        spots += [(m[1], m[2], m[3], 0.0) for m in moves if m[3] < 0]
        for x, y, z, orbit in spots:
            for k, v in ((0, x), (1, y)):
                free = min(v, size[k] - v) - OVER  # from the axis of the hole to the side
                if orbit + dia / 2 <= free:
                    continue
                up = max(0.0, free) if point else 0.0
                low[k] = min(low[k], size[2] + z + up)
    return low


def main(design):
    rows, unread = [], []
    for r in work.table(work.HOME / 'data/work.csv'):
        if r['hand'] == 'too big' or float(r['seconds']) == 0:
            continue
        name, size, face = r['program'], [float(r[k]) for k in 'xyz'], float(r['face'])
        outline = r['kind'] == 'outline'
        file = design / ('Mill/proof/' + name.split('/')[-1] if outline else name)
        low = None
        if file.exists():
            text = file.read_text(encoding='ascii', errors='replace')
            low = of_outline(text, size) if outline else of_holes(text, [*size[:2], size[2] - face])
        if low and face:
            low = [min(v, size[2] - face) for v in low]  # the cutter that takes the rest off runs over all sides
        if low and min(low) < -8:
            low = None  # a program of another issue of the part
        if low is None:
            unread.append(name)
        else:
            low = [f'{math.floor(min(99.0, v) * 10) / 10:g}' for v in low]
        wide = size[0] >= size[1]  # then the tools that pass over y come past the long sides
        rows.append(dict(program=name, thicker=0, long=low[wide] if low else '', short=low[not wide] if low else ''))
    with open(work.HOME / 'data/flanks.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print(len(rows), 'programs,', len(unread), 'not at hand or of another issue:', ' '.join(unread[:4]))


if __name__ == '__main__':
    where = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else work.DESIGN
    if not (where / 'Mill/proof').is_dir():  # else it would write an empty table over a good one
        sys.exit(f'flanks.py: {where} holds no milling programs')
    main(where)
