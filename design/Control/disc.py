"""Which cutter stands in which place of the tool disc of a mill, and what a person has to change there.

The disc holds 16 cutters, and the mill cell has 32 of them, the long mill 37. So before a pallet or a load somebody takes some out and puts others in.
The records of the unit keep what stands where, and how long each holder was at the setter the last time. No two holders are set equally by hand,
so another length means another holder in this place, or a new cutter in the old one.

python disc.py    counts what a person changes for the pallets of the first line and the loads of the long mill
"""

import collections as C

FULL = 16  # places
OPEN = dict(  # where the hand reaches the disc. The disc turns by hand while a hatch is open, and looks for its home afterwards
    Mill='Open the chip hatch',
    LongMill='The bridge stands at the back now: open the hatch in the back wall',
)


def often(q):
    """How many pallets or loads of the line want each cutter."""
    if 'often' not in q:
        q['often'] = C.Counter(c for w in q['work'] for p in [w[2]] for c in p.get('cutters', ()))
    return q['often']


def fill(sets, has=None, use=None):
    """[(cutter -> place from 1, [(place, what goes out, what comes in)], the whole disc)] for one set of cutters after the other.
    What is in its place stays there. When all places are full, the cutter goes that is wanted latest, and of those that nobody wants here the rarest one. use: see often().
    """
    at, out, use = list(has or [''] * FULL), [], use or {}
    for i, S in enumerate(sets):
        S = list(dict.fromkeys(S))
        if len(S) > FULL:
            raise ValueError(f'{len(S)} cutters are needed and the disc holds {FULL}')
        late = lambda c: next((k for k, L in enumerate(sets[i:]) if c in L), 9e9) if c else 9e10
        new = []
        for c in S:
            if c in at:
                continue
            k = max((k for k in range(FULL) if at[k] not in S), key=lambda k: (late(at[k]), -use.get(at[k], 0), -k))
            new.append((k + 1, at[k], c))
            at[k] = c
        out.append(({c: at.index(c) + 1 for c in S}, sorted(new), at[:]))
    return out


def say(cell, new, known):
    """What the person reads."""
    t = ', '.join(f'place {k}: {c}' + (f' in place of {a}' if a else '') for k, a, c in new)
    rest = '' if known else ' Nobody knows what stands there now: whatever is in one of these places goes out.'
    return f'{OPEN[cell]} and change these cutters in the disc. {t}.{rest} The numbers stand on the disc and on the holders'


def main():
    import cells

    for c, sets in (('Mill', lambda q: [w[2]['cutters'] for w in q['work']]), ('LongMill', lambda q: [w[2]['cutters'] for w in q['work'] if 'stands' not in w[2]])):  # fmt: skip
        L = sets(cells.load(c))
        q, has, times, n, step = cells.load(c), None, 0, 0, 3 if c == 'Mill' else 1
        for i in range(0, len(L), step):  # one job knows what itself needs, not what comes after it
            for _, new, has in fill(L[i : i + step], has, often(q)):
                times, n = times + bool(new), n + len(new)
        print(
            f'{c}: {len(L)} pallets or loads, {times} times somebody changes cutters, {n} cutters, {n / len(L):.1f} for each'
        )


if __name__ == '__main__':
    main()
