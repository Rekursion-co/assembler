"""The sizes of our linear unit that change with its length. The sheets of build/ show the unit of 300 mm, this table gives all others that the first line makes.

python design/Linear/src/lengths.py [--check]. Writes build/lengths.csv and build/lengths.pdf. Everything comes from cell.py, built once for each length: what this table does not
name is the same as on the sheets. Places are along the unit, from the face of the motor block.
"""

import csv
import pathlib
import sys

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HOME / 'src'), str(HOME.parent / 'src')]
import cell  # noqa: E402
from choose import STARTS  # noqa: E402

DRAWN = cell.LONG
UNIT = {r['name']: r['value'] for r in csv.DictReader(open(HOME / 'inputs/unit.csv', encoding='utf-8'))}
N = lambda v: f'{v:.1f}'.rstrip('0').rstrip('.')  # noqa: E731


def sizes(nominal):
    """What differs in a unit of this length: {name: value}"""
    cell.LONG, keep = float(nominal), cell.LONG
    try:
        c = cell.build(float(nominal))
    finally:
        cell.LONG = keep
    P = c.names
    long = lambda n: N(P[n]['hi'][0] - P[n]['lo'][0])  # noqa: E731
    at = lambda a, b: ' '.join(dict.fromkeys(N(s['at'][0]) for s in c.screws if s['parts'] == [a, b]))  # noqa: E731
    base = sorted({q[1] for q in P['Base']['cut'] if q[0] == 'rod'})
    seats = [q for q in P['Screw']['shapes'] if q[0] == 'rod']
    return dict(
        travel_mm=N(nominal - 90),
        base_mm=long('Base'),
        base_holes_at=' '.join(N(v) for v in base),
        way_mm=long('Way left'),
        way_screws_at=at('Base', 'Way left'),
        way_screws=2 * len([s for s in c.screws if s['parts'] == ['Base', 'Way left']]),
        screw_mm=long('Screw'),
        thread_from_to=f'{N(seats[1][1])} to {N(seats[1][4])}',
        end_seat_from_to=f'{N(seats[2][1])} to {N(seats[2][4])}',
        end_block_from=N(P['End block']['lo'][0]),
        end_block_screws_at=at('Base', 'End block'),
        kg=f"{sum(float(p['kg'] or 0) for n, p in P.items() if n != cell.FLANGE):.2f}",
    )


def rows():
    """One row for every length and lead that the first line makes."""
    need = {}
    for r in csv.DictReader(open(HOME.parent / 'FirstLine/Making/own_units.csv', encoding='utf-8')):
        if r['kind'] == 'linear unit':
            k = float(r['long_mm']), int(r['size'].split('x')[1])
            need[k] = need.get(k, 0) + 1
    out = []
    for (long, lead), n in sorted(need.items()):
        out.append(dict(long_mm=N(long), lead_mm=lead, pieces=n, thread=f'10 x {lead}, {STARTS[lead]} starts, pitch {lead / STARTS[lead]:g}', **sizes(long)))
    return out


NAMES = dict(
    long_mm='Length by name',
    lead_mm='Lead of the thread',
    pieces='Units in the first line',
    thread='Thread of screw and nut',
    travel_mm='Travel',
    base_mm='Base: length',
    base_holes_at='Base: holes for the screws of the machine at, 15 each side',
    way_mm='Ways: length, from 47',
    way_screws_at='Ways and base: screws M3 at, 27.5 each side',
    way_screws='Ways: screws M3',
    screw_mm='Screw: whole length',
    thread_from_to='Screw: 10 h6 with thread',
    end_seat_from_to='Screw: seat 8 h7 at the end',
    end_block_from='End block: starts at',
    end_block_screws_at='End block and base: screws M5 at, 22 each side',
    kg='Mass, kg',
)


def draw(R, file):
    import fitz
    import finish

    doc = fitz.open()
    page = doc.new_page(width=1190.6, height=841.9)
    sh = page.new_shape()
    say = lambda x, y, t, fs=8, bold=False: sh.insert_text((x, y), t, fontsize=fs, fontname='hebo' if bold else 'helv')  # noqa: E731
    say(40, 44, 'Linear unit: sizes for every length and lead', 14, True)
    say(40, 62, f'mm, along the unit from the face of the motor block. The sheets in drawings.pdf show the unit of {N(DRAWN)} mm with a lead of 5 mm. What this table does not name is the same for all.', 8.5)  # fmt: skip
    wide = (1190.6 - 40 - 250 - 20) / len(R)
    y = 92
    for k, name in NAMES.items():
        cells = [wrap(str(r[k]), int(wide / 4.3)) for r in R]
        say(40, y, name, 8, True)
        for i, w in enumerate(cells):
            for j, t in enumerate(w):
                say(290 + i * wide, y + 10 * j, t, 8, k == 'long_mm')
        y += 10 * max(map(len, cells)) + 5
        sh.draw_line((40, y - 10), (1165, y - 10))
        sh.finish(width=0.25, color=(0.6, 0.6, 0.6))
    for t in (
        f'The thread: ground {UNIT["thread_deep"]} deep with flanks of {UNIT["thread_flank"]} degrees. The pitch is the same for both leads, so the wheel stays the same.',
        'The nut is cast round the screw that belongs to it. Mark screw, carriage and unit with one number.',
        'Issue B. Not released: checked by calculation only, to be signed by a competent person.',
    ):
        say(40, y + 6, t)
        y += 12
    sh.commit()
    finish.page(doc)
    doc.set_metadata(dict(title='Linear unit, sizes by length', creationDate='', modDate=''))
    doc.save(file, garbage=3, deflate=True, no_new_id=True)


def wrap(t, n):
    out = ['']
    for w in t.split():
        if out[-1] and len(out[-1]) + len(w) + 1 > n:
            out.append('')
        out[-1] += (' ' if out[-1] else '') + w
    return out


def main():
    R, f = rows(), HOME / 'build/lengths.csv'
    if '--check' in sys.argv:
        old = list(csv.DictReader(open(f, encoding='utf-8'))) if f.exists() else []
        bad = old != [{k: str(v) for k, v in r.items()} for r in R]
        print('linear unit: table of lengths', 'is old' if bad else f'fits {len(R)} kinds, {sum(r["pieces"] for r in R)} units')  # fmt: skip
        return bad
    with open(f, 'w', newline='', encoding='utf-8') as g:
        w = csv.DictWriter(g, R[0], lineterminator='\n')
        w.writeheader()
        w.writerows(R)
    draw(R, HOME / 'build/lengths.pdf')
    print(f'linear unit: {len(R)} kinds, {sum(r["pieces"] for r in R)} units of the first line')
    return False


if __name__ == '__main__':
    sys.exit(main())
