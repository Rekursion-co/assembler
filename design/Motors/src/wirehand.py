"""Can a person thread the wire of the winder and change its spools through the cover in the guard?

python design/Motors/src/wirehand.py [--check] [--test]
Writes design/Motors/data/wire_hand.csv. The cover stands in design/inputs/guard_openings.csv as the one for the Motors.
A cube of 30 mm is two fingers that hold the end of the wire, one of 60 mm is a flat hand. Both look for their shortest way from the
window to each place, on a grid of 10 mm between all bodies of the cell, of the frame and of what stands beside. Everything that
moves stands at home. The fingers have to touch the place, and the hand has to come so near that its fingers reach it.
The last rows show the same from the bay of the lift, where a person changes the needle. The wheel of the brake is too deep there.
--check says whether the saved file is old. --test plants mistakes, each has to be noticed.
"""

import csv
import io
import itertools
import pathlib
import re
import sys

import numpy as np

HOME = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HOME / 'src'))
import cellreach  # noqa: E402
import rails  # noqa: E402

FINGERS, HAND = 30.0, 60.0  # mm
REACH, LONG = 560.0, 90.0  # mm: as deep as an arm works well through a window, and the fingers beyond a flat hand. Assumed
GRID = 10.0
LOW, HIGH = np.array([5000.0, -50.0, 900.0]), np.array([5950.0, 870.0, 1420.0])  # the cell round the winder. The guard stands at y -56
PLACES = {
    'Wire spool': 'puts a new spool on',
    'Wire spool 2': 'puts a new spool on',
    'Spool eye arm': 'takes it off with its two screws',
    'Felt cap': 'opens the felts',
    'Wheel ring 2': 'lays the wire three times round the wheel',
    'Wire pulley': 'over the pulley on the leaf',
    'Wire pulley 2': 'round the second pulley',
    'Wire eye 4': 'through this eye',
    'Wire eye': 'through the eye on the head',
    'Needle': 'through the needle',
    'Cutter pad': 'into the open cutter',
}
OUT = HOME / 'Motors/data/wire_hand.csv'


def window():
    r = next(r for r in cellreach.rows(HOME / 'inputs/guard_openings.csv') if r['kind'] == 'cover' and r['for'] == 'Motors')
    return [float(r[k]) for k in ('from', 'to', 'z0', 'z1')]


def bay():
    """The open front of the cell, to the bay of the lift."""
    r = next(r for r in cellreach.rows(HOME / 'FirstLine/Frame/openings.csv') if r['cell'] == 'Motors')
    return [float(r[k]) for k in ('x0', 'x1', 'z0', 'z1')]


def bodies():
    c = cellreach.Cell('Motors')
    own = {n: c.boxes(n, True) for n in c.group}
    beside = [cellreach.six(r) for r in c.T['around']] + [np.array(b, float) for b in rails.frame()]
    return own, [b for b in beside if (b[0] < HIGH + 100).all() and (b[1] > LOW - 100).all()]


def near(b, half):
    """Cells whose middle lies in this box when it is grown by half."""
    a = np.floor((b[0] - half - LOW) / GRID + 0.5).astype(int)
    e = np.ceil((b[1] + half - LOW) / GRID - 0.5).astype(int)
    return tuple(slice(max(0, i), max(0, j)) for i, j in zip(a, e))


def ways(size, hole, back, own, beside):
    """Shortest way of a cube from the window to every free cell, in mm."""
    n = np.ceil((HIGH - LOW) / GRID).astype(int)
    shut = np.zeros(n, bool)
    for b in itertools.chain(*own.values(), beside):
        shut[near(b, size / 2)] = True
    x0, x1, z0, z1 = hole
    cells = lambda a, b, k: slice(max(0, round((a + size / 2 - LOW[k]) / GRID)), max(0, round((b - size / 2 - LOW[k]) / GRID)))
    far = np.full(n, np.inf, np.float32)
    start = far[cells(x0, x1, 0), -1 if back else 0, cells(z0, z1, 2)]
    start[:] = 0
    far[shut] = np.inf
    S = [(v, GRID * float(np.linalg.norm(v))) for v in itertools.product((-1, 0, 1), repeat=3) if any(v)]
    while True:
        old, pad = far.copy(), np.pad(far, 1, constant_values=np.inf)
        for v, step in S:
            far = np.minimum(far, pad[tuple(slice(1 + q, 1 + q + k) for q, k in zip(v, n))] + step)
        far[shut] = np.inf
        if (far == old).all():
            return far


def look(own, beside, hole, back=False):
    mid = [LOW[k] + GRID * (np.arange(int(np.ceil((HIGH[k] - LOW[k]) / GRID))) + 0.5) for k in range(3)]
    far = {s: ways(s, hole, back, own, beside) for s in (FINGERS, HAND)}
    hand = np.argwhere(far[HAND] <= REACH)
    at = np.stack([mid[k][hand[:, k]] for k in range(3)], 1)
    out = []
    for name, does in PLACES.items():
        L = own[name]
        touch = [far[FINGERS][near(b, FINGERS / 2 + GRID)] for b in L]
        way = min((float(a.min()) for a in touch if a.size), default=np.inf)
        # from the palm of the hand, 60 mm wide, to the surface of the place
        gap = min((float(np.linalg.norm(np.maximum(0, np.maximum(b[0] - at, at - b[1])), axis=1).min()) for b in L if len(at)), default=np.inf) - HAND / 2  # fmt: skip
        good = way <= REACH and gap <= LONG
        text = lambda v: f'{max(v, 0):.0f}' if v < np.inf else 'no way'
        out.append(dict(from_='bay of the lift' if back else 'cover in the guard', place=name, person=does, fingers_way_mm=text(way), hand_stays_away_mm=text(gap), good='yes' if good else 'no'))  # fmt: skip
    return out


def text(R):
    o = io.StringIO()
    w = csv.DictWriter(o, [k.strip('_') for k in R[0]], lineterminator='\n')
    w.writeheader()
    w.writerows({k.strip('_'): v for k, v in r.items()} for r in R)
    return o.getvalue()


def test(own, beside):
    """Planted mistakes: what each of them has to spoil."""
    x0, x1, z0, z1 = window()
    lid = np.array([[5000, 60, 900], [5950, 75, 1420]], float)
    T = (
        ('a back wall on the cell', own, [*beside, lid], (x0, x1, z0, z1), 'Wheel ring 2'),
        ('a window for one finger', own, beside, (5300, 5325, 1150, 1175), 'Cutter pad'),
        ('a window at the wrong end of the cell', own, beside, (5890, 5945, z0, z1), 'Wheel ring 2'),
        ('a window below the deck', own, beside, (x0, x1, 900, 925), 'Wire pulley'),
    )
    bad = 0
    for name, a, b, hole, place in T:
        r = next(r for r in look(a, b, hole) if r['place'] == place)
        bad += r['good'] == 'yes'
        print(f"  {name}: {place} {'is not noticed' if r['good'] == 'yes' else 'noticed'}")
    return bad, len(T)


def main():
    own, beside = bodies()
    if '--test' in sys.argv:
        bad, n = test(own, beside)
        print(f'wirehand.py: {n - bad} of {n} planted mistakes noticed')
        return bad
    R = look(own, beside, window())
    wrong = [r['place'] for r in R if r['good'] != 'yes']
    R += look(own, beside, bay(), True)
    new = text(R)
    old = OUT.exists() and OUT.read_text(encoding='utf-8') == new
    if '--check' not in sys.argv:
        OUT.write_text(new, encoding='utf-8', newline='\n')
    elif not old:
        print('Motors/data/wire_hand.csv is old: run python design/Motors/src/wirehand.py')
    print(f'wirehand.py: {len(PLACES)} places of the wire, out of reach through the cover {len(wrong)}', *wrong)
    return len(wrong) + ('--check' in sys.argv and not old)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
