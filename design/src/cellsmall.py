"""Small things of the cells: glue, grease, felt, keys, pins, O-rings, lock nuts and the like. Does all that a joint needs stand on the order list?

    python design/src/cellsmall.py           writes data/cell_small.csv: what is needed, where, how much, and who buys it
    python design/src/cellsmall.py --check   the table is up to date, each word has a line and enough of it is bought
    python design/src/cellsmall.py --test    plants faults, and each has to be noticed

inputs/cell_small.csv says which words in <cell>/data/held.csv, the notes of <cell>/data/parts.csv, inputs/cell_fixings.csv and the steps of
<cell>/build/sequence.csv need which small thing. It is bought by a line with how = cell in Mill, Lathe or Gauge/inputs/more.csv or
Motors/inputs/material.csv, which the prices and the order list read, or it is drawn as a part with its own line in <cell>/inputs/prices.csv.
"""

import collections as C
import copy
import csv
import fnmatch
import io
import math
import pathlib
import re
import sys

import cellsets

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'data/cell_small.csv'
CELLS = cellsets.DRAWN
HEAD = ('cell', 'item', 'needed', 'unit', 'bought_by', 'bought', 'used_at')

# kind of small thing: the words that ask for it, and what a line for it may be called
KINDS = {
    'retaining compound': (r'retaining compound', r'retaining compound'),
    'thread lock': (r'thread lock', r'thread lock'),
    'epoxy': (r'\bepoxy\b(?! powder)', r'epoxy|glue and steel sheet for the probe'),
    'glue': (
        r'\bglued?\b(?! (on the shaft )?with (retaining|thread|epoxy))|soft glue',
        r'glue|epoxy|silicone|retaining',
    ),
    'silicone': (r'silicone(?! wires)', r'silicone'),
    'heat paste': (r'heat paste|film of paste', r'heat paste'),
    'solder': (r'\bsolder(ed)?\b', r'solder'),
    'grease': (r'\bgrease', r'grease'),
    'tape': (r'(aluminium|double-sided) tape', r'tape'),
    'felt': (r'\bfelt\b', r'felt'),
    'rubber': (r'\b(on|with|foam) rubber\b|rubber (feet|washers|plugs|mat)|Rubber (of|plugs)', r'rubber'),
    'paint': (r'matt black paint', r'paint'),
    'cord': (r'\bcord of \d', r'cord'),
    'cable tie': (r'cable ties?\b', r'cable tie'),
    'O-ring': (r'O-rings?\b', r'O-ring'),
    'wave spring': (r'wave spring', r'wave spring'),
    'key': (r'\bkey \d+ x \d+', r'^key'),
    'pin': (r'\bpins? \d+ x \d+', r'pin'),
    'lock nut': (r'\block nut\b(?! bar)', r'^nut|lock nut'),
    'nut': (r'shoulder and nut|nut on the springs|between two nuts', r'nut'),
    'clamp ring': (r'band clip|clamp ring under', r'band clip|clamp ring'),
    'washer': (r'\b(sealing|rubber) washers?\b|with (a washer|washers)', r'washer'),
    'shim': (r'\bshims?\b', r'shim'),
    'glass fibre': (r'glass fibre|wound round', r'glass fibre'),
    'small spring': (r'light (wave )?spring|against a spring|a spring lifts', r'spring'),
    'mesh': (r'wire mesh', r'mesh'),
    'liquid': (r'inhibitor|concentrate', r'coolant'),
    'wire ring': (r'wire rings?\b', r'wire ring'),
    'bush': (r'runs in a bush', r'bush'),
    'ball bearing': (r'ball bearings? inside', r'bearing'),
    'ring': (r'shoulder and ring', r'ring'),
    'stud': (r'\bwith a stud M\d', r'set screw|stud'),
    'magnet ring': (r'magnet ring', r'magnet'),
}


def table(p):
    with open(H / p, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def read():
    """All tables that the check looks at, so that a fault can be planted in a copy."""
    X = {'small': table('inputs/cell_small.csv')}
    fix = table('inputs/cell_fixings.csv')
    for c in CELLS:
        T = [f"{r['part']}: {r['how']}" for r in table(f'{c}/data/held.csv')]
        T += [f"{r['name']}: {r['note']}" for r in table(f'{c}/data/parts.csv')]
        T += [
            f"{r['part']}: " + ', '.join(filter(None, (r['free'], r['behind'], r['measure'])))
            for r in fix
            if fnmatch.fnmatchcase(c, r['cell'])
        ]
        X[c, 'words'] = T
        # a step repeats the words of these tables: only what it says beyond them is looked at
        known = '\n'.join(T)
        S = [
            (r['part'], v)
            for r in table(f'{c}/build/sequence.csv')
            for k in ('held_by', 'note')
            for v in re.split(r' \+ |; ', r[k])
            if v
        ]
        X[c, 'steps'] = [f'{p}: {v}' for p, v in S if v.split(': ', 1)[-1] not in known]
        L = table(f'{c}/inputs/' + ('material.csv' if c == 'Motors' else 'more.csv'))
        # the table of the motor cell gives a price for all pieces together and says how many in its first words
        many = lambda r: (
            float(re.match(r'(?:(\d+) pieces\. )?', r['source'])[1] or 1) if c == 'Motors' else float(r['pieces'])
        )
        X[c, 'bought'] = {r['item']: (many(r), 'order') for r in L if r['how'] in ('cell', 'own')}
        for m, n in C.Counter(r['material'] for r in table(f'{c}/data/parts.csv') if r['make'] == 'buy').items():
            X[c, 'bought'].setdefault(m, (n, 'part'))
    return X


def needs(X):
    """(cell, item) -> amount, unit, how much one piece holds, who buys it, where it is used."""
    N, bad = C.OrderedDict(), []
    for i, r in enumerate(X['small'], 2):
        T = [t for t in X[r['cell'], 'words'] if re.search(r['words'], t, re.I)]
        if not T:
            bad.append(f"inputs/cell_small.csv line {i}: no joint of {r['cell']} has the words {r['words']}")
        q = N.setdefault(
            (r['cell'], r['item']),
            dict(n=0.0, unit=r['unit'], holds=float(r['holds']), by=r['from'] or r['cell'], at=[]),
        )
        q['n'] += float(r['each']) * len(T)
        q['at'] += [t.split(':')[0] for t in T]
    return N, bad


def check(X):
    N, bad = needs(X)
    for c in CELLS:
        rules = [r for r in X['small'] if r['cell'] == c]
        for t in dict.fromkeys(X[c, 'words'] + X[c, 'steps']):
            for kind, (words, item) in KINDS.items():
                if re.search(words, t) and not any(
                    re.search(item, r['item'], re.I) and re.search(r['words'], t, re.I) for r in rules
                ):
                    # a part that is itself this small thing, and is bought as one
                    own = t.split(':')[0]
                    if not re.search(item, own, re.I):
                        bad.append(f'{c}: {t[:110]}: no line for {kind}')
    use = C.Counter()
    for (c, item), q in N.items():
        if item not in X[q['by'], 'bought']:
            bad.append(f"{c}: {item} is not bought by {q['by']}")
        use[q['by'], item] += q['n'] / q['holds']
    for (c, item), n in use.items():
        have = X[c, 'bought'].get(item, (0, ''))[0]
        if 0 < have < n - 0.001:
            bad.append(f'{c}: {item}: {n:.2f} needed, {have:g} bought')
    return bad


def text(X):
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(HEAD)
    for (c, item), q in needs(X)[0].items():
        n = math.ceil(q['n'] - 0.05) if q['unit'] == 'pieces' else round(q['n'], 2)
        at = C.Counter(re.sub(r' \d+$', '', a) for a in dict.fromkeys(q['at']))
        w.writerow([c, item, f'{n:g}', q['unit'], q['by'], f"{X[q['by'], 'bought'].get(item, (0,))[0]:g}", ', '.join(k + (f' ({v})' if v > 1 else '') for k, v in at.items())])  # fmt: skip
    return f.getvalue()


def test(X):
    """Faults of the kinds that this check is for."""

    def lose(Y, c, item):
        del Y[c, 'bought'][item]

    def say(Y, c, t):
        Y[c, 'words'].append(t)

    plants = [
        ('the keys of the mill are not bought', lambda Y: lose(Y, 'Mill', 'key 5 x 5 x 10')),
        (
            'the thread lock that three cells share is not bought',
            lambda Y: lose(Y, 'Motors', 'thread lock 222, low strength, 10 ml'),
        ),
        ('one lock nut is missing', lambda Y: Y['Lathe', 'bought'].update({'nut M10': (8, 'order')})),
        (
            'a new joint needs an O-ring that no line has',
            lambda Y: say(Y, 'Lathe', 'Coolant pump: pushed into the tray, one O-ring'),
        ),
        (
            'a new step needs a key that no line has',
            lambda Y: Y['Motors', 'steps'].append('Door drum: on the shaft with a key 3 x 3 x 10'),
        ),
        ('a new joint is glued', lambda Y: say(Y, 'Gauge', 'Nose: glued into its hole')),
        ('a line whose joint is gone', lambda Y: Y['small'].append(dict(Y['small'][0], words='pressed in with tar'))),
        (
            'two more cams than pins',
            lambda Y: [say(Y, 'Mill', f'Clamp cam {i}: one pin 3 x 20 through both') for i in (8, 9)],
        ),
    ]
    old, seen = set(check(X)), 0
    for name, plant in plants:
        Y = copy.deepcopy(X)
        plant(Y)
        new = [b for b in check(Y) if b not in old]
        seen += bool(new)
        print(f"{'yes' if new else 'NO':>7} {name}  ->  {new[0] if new else 'nothing'}")
    print(f'planted faults noticed: {seen} of {len(plants)}')
    return seen < len(plants)


def main():
    X = read()
    if '--test' in sys.argv:
        return test(X)
    bad, new = check(X), text(X)
    if '--check' in sys.argv:
        if not OUT.exists() or OUT.read_bytes().decode() != new:
            bad.append('data/cell_small.csv is not up to date, run design/src/cellsmall.py')
    else:
        OUT.write_bytes(new.encode())
    print(*bad, sep='\n', end='\n' if bad else '')
    print(f'{len(X["small"])} rules, {new.count(chr(10)) - 1} small things in {len(CELLS)} cells, {len(bad)} open')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
