"""Finds the constants of a real probe from pushes that a person has measured, and says how well they fit.

The cell moves a flat face against the ball by known steps of its glass scales, and somebody writes down what the registers 0x000E to 0x0013 show:
way,mm,arm_1,arm_2,arm_3
free,0,107422,-53021,8820
x,0.05,97021,...
Ways: x, -x, y, -y as the ball is pushed, and -z for straight down. mm counts from the first contact. At least four depths for each axis, up to 0.5 mm.

python fit.py pushes.csv   prints the registers to write
python fit.py --test       makes up a probe, measures it with small errors, and plants mistakes in the list
"""

import csv
import random
import sys

import numpy as np

AXES = 'xyz'
FAR_OFF = 2.0  # um that a row may lie off. Rows of a simulated probe lie off by up to 0.7


def fit(rows):
    """Slopes, bends, zeros, and for each row how far it lies off in um."""
    free = [[float(r[f'arm_{k}']) for k in (1, 2, 3)] for r in rows if r['way'] == 'free']
    if not free:
        raise ValueError('no row "free": the zero is missing')
    zero = np.mean(free, axis=0)
    push = [r for r in rows if r['way'] != 'free']
    want = np.zeros((len(push), 3))
    for i, r in enumerate(push):
        way = r['way'].lstrip('-')
        if way not in AXES or not 0 < float(r['mm']) <= 0.6:
            raise ValueError(f'row {r} is no push of up to 0.6 mm along x, y or z')
        want[i, AXES.index(way)] = (-1 if r['way'][0] == '-' else 1) * float(r['mm']) * 1e6
    for a in range(3):
        if len({abs(v) for v in want[:, a] if v}) < 4:
            raise ValueError(f'fewer than four depths along {AXES[a]}')
    raw = np.array([[float(r[f'arm_{k}']) for k in (1, 2, 3)] for r in push]) - zero
    slope, bend, got = np.zeros((3, 3)), np.zeros(3), np.zeros_like(want)
    for a in range(3):
        v = want[:, a]
        for _ in range(8):  # the bend is a power of what the slopes give, so both are found in turns
            A = np.column_stack([raw / 65536, -(v**3) / 2**64])
            scale = np.maximum(np.abs(A).max(0), 1e-300)
            x = np.linalg.lstsq(A / scale, want[:, a], rcond=None)[0] / scale
            v = raw @ x[:3] / 65536
        slope[a], bend[a] = x[:3], x[3]
        got[:, a] = v - x[3] * v**3 / 2**64
    return np.round(slope), np.round(bend), np.round(zero), np.linalg.norm(got - want, axis=1) / 1000


def judge(rows):
    """What is wrong with this list. Empty: the constants can be written."""
    try:
        slope, bend, zero, off = fit(rows)
    except ValueError as e:
        return [str(e)], None
    push = [r for r in rows if r['way'] != 'free']
    bad = [f'{r["way"]} {r["mm"]} mm lies {o:.1f} um off' for r, o in zip(push, off) if o > FAR_OFF]
    if np.abs(slope).max() > 2e6 or np.abs(bend).max() > 5e7 or np.abs(zero).max() > 2**23 - 1:
        bad.append('a constant is larger than its register allows: look at the wiring')
    return bad, (slope, bend, zero)


def test():
    import chain
    import star

    t, r = chain.Truth(star.inputs()), random.Random(4)
    off = [r.randrange(-300_000, 300_000) for _ in range(3)]

    def row(way, mm):
        name = {'x': 'x', '-x': 'x back', 'y': 'y', '-y': 'y back', '-z': 'down', 'free': 'x'}[way]
        v = (
            t.arms(name, mm + r.gauss(0, 0.0003) * (mm > 0)) * chain.STEPS * 1.02
        )  # a gauge factor 2 % off, and a scale that is 0.3 um off
        return dict(way=way, mm=mm, **{f'arm_{k + 1}': round(v[k] + off[k] + r.gauss(0, 60)) for k in range(3)})

    good = [row('free', 0)] + [
        row(w, mm) for w in ('x', '-x', 'y', '-y', '-z') for mm in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5)
    ]
    bad, found = judge(good)
    for b in bad:
        print('WRONG:', b)
    ok = not bad
    print('rows of a good list lie off by', ' '.join(f'{o:.1f}' for o in fit(good)[3]), 'um')
    # the constants have to give the right place in the program of the card
    chain.CONST = [[int(v) for v in a] for a in found[0]], [int(v) for v in found[1]]
    p = chain.P.Probe(chain.P.Constants(*chain.CONST, [0] * 3))
    for way, axis in (('x', 0), ('y back', 1), ('down', 2)):
        for mm in (0.15, 0.35):
            v = p.nm([round(a * chain.STEPS * 1.02 * 256) for a in t.arms(way, mm)], [0] * 3)[axis] / 1e6
            print(f'{way} {mm} mm is shown as {abs(v):.4f} mm')
            ok &= abs(abs(v) - mm) < 0.0015

    def change(i, **new):
        return [r | new if k == i else r for k, r in enumerate(good)]

    cases = {
        'one digit typed wrong': change(9, arm_2=good[9]['arm_2'] + 100_000),
        'x and y mixed up in one row': change(4, way='y'),
        'sign of a push forgotten': change(20, way='y') if good[20]['way'] == '-y' else change(21, way='y'),
        'no row with a free ball': good[1:],
        'only two depths straight down': [r for r in good if r['way'] != '-z' or r['mm'] in (0.1, 0.2)],
        'a push of 0.9 mm': change(30, mm=0.9),
        'arm 3 not connected': [r | dict(arm_3=0) for r in good],
        'ball had slipped in one push': change(28, mm=0.31),
    }
    seen = 0
    for name, rows in cases.items():
        bad, _ = judge(rows)
        seen += bool(bad)
        print(('noticed' if bad else 'NOT NOTICED') + f': {name}' + (f' ({bad[0]})' if bad else ''))
    print(f'{seen} of {len(cases)} planted mistakes noticed')
    return ok and seen == len(cases)


def main():
    if '--test' in sys.argv:
        sys.exit(not test())
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding='utf-8') as f:
        bad, found = judge(list(csv.DictReader(f)))
    for b in bad:
        print('WRONG:', b)
    if found:
        for i, v in enumerate(np.concatenate([found[0].ravel(), found[1], found[2]])):
            high, low = divmod(int(v) & 0xFFFFFFFF, 65536)
            print(f'0x{0x600 + 2 * i:04X}  {high:5d} {low:5d}   {int(v)}')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
