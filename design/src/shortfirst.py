"""Does the short end mill come before the long one of its diameter in every outline program, and does none go deeper than it reaches?

    shortfirst.py          reads the programs in Outlines/. They are not in the repository (finding F04), outlines.py asks the same when it writes them
    shortfirst.py --test   plants mistakes in small programs

A long end mill bends more, so it takes thinner layers. outlines.py cuts the upper layers with a shorter one of the same diameter where that saves two minutes or more.
"""

import pathlib, random, sys, types

H = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / 'src'))
for name in ('FreeCAD', 'Part'):  # only its rules are asked here, and they need no solids
    sys.modules.setdefault(name, types.SimpleNamespace(Vector=None))
import outlines

MILL = '(T{no} MILL {d} {long})\nT{no} M6\nG0 X0. Y0.\nG0 Z5.\nG1 Z-{z} F300\nG1 X50. F900\nG0 Z5.\n'


def test():
    mill = lambda no, d, z, long='': MILL.format(no=no, d=d, z=z, long=long).replace(' )', ')')
    right = [
        ('a short one alone, down to its reach', mill(1, 16, 32)),
        (
            'short, then long, then extra long',
            mill(1, 16, 32) + mill(2, 16, 65, 'LONG') + mill(3, 16, 100, 'EXTRA LONG'),
        ),
        ('a wide one down deep, then a short thin one', mill(1, 16, 65, 'LONG') + mill(2, 6, 13)),
    ]
    wrong = [
        ('a short one goes 1 mm deeper than it reaches', mill(1, 16, 33)),
        ('the last cutter of a program goes too deep', mill(1, 16, 32) + mill(2, 10, 46, 'LONG')),
        ('an extra long one goes too deep', mill(1, 6, 61, 'EXTRA LONG')),
        ('the long one comes first', mill(1, 16, 65, 'LONG') + mill(2, 16, 32)),
        ('the same one twice', mill(1, 16, 32) + mill(2, 16, 20)),
        ('the long one comes first, with another cutter between them', mill(1, 16, 65, 'LONG') + mill(2, 6, 13) + mill(3, 16, 32)),  # fmt: skip
    ]
    out = [f'{n}: {outlines.too_deep(t)}' for n, t in right if outlines.too_deep(t)]
    seen = sum(bool(outlines.too_deep(t)) for _, t in wrong)
    out += [f'{n}: not noticed' for n, t in wrong if not outlines.too_deep(t)]
    # the layers of a part, shared among one to three lengths: nothing twice, nothing left out, nobody below his reach
    draw = random.Random(7)
    for _ in range(300):
        z = sorted({0.0, *(round(draw.uniform(0, 100), 1) for _ in range(draw.randint(1, 6)))})
        layers = [(a, b, n) for n, (a, b) in enumerate(zip(z, z[1:]))]
        reach = [r for r in (32, 65) if draw.random() < 0.6 and r < z[-1]] + [100]
        got = outlines.shares(layers, reach)
        deep = [q[1] for r, L in zip(reach, got) for q in L if q[1] > r + 0.01]
        cut = sorted(q for L in got for q in L)
        whole = all(abs(a[1] - b[0]) < 0.02 for a, b in zip(cut, cut[1:])) and cut[0][0] == 0 and cut[-1][1] == z[-1]
        same = all(any(q[2] == n and a - 0.01 <= q[0] and q[1] <= b + 0.01 for a, b, n in layers) for q in cut)
        if deep or not whole or not same:
            out.append(f'layers {z} with reaches {reach}: {got}')
            break
    print('\n'.join([*out, f'short cutters first: planted mistakes noticed: {seen} of {len(wrong)}']))
    return bool(out)


def main():
    if '--test' in sys.argv:
        return test()
    P = sorted((H / 'Outlines').glob('*_o_*.nc'))
    bad = [(p.name, b) for p in P if (b := outlines.too_deep(p.read_text(encoding='utf-8')))]
    for n, b in bad[:20]:
        print(f'  {n}: {b[0]}')
    print(f'short cutters first: {len(P)} programs read, {len(bad)} with a cutter that goes too deep or comes too late')
    return bool(bad) or not P


if __name__ == '__main__':
    sys.exit(main())
