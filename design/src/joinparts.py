"""Screws and pins that hold the made drives and brackets together and that no other list counts.

The bar under a rail and the block round a ball nut have their threads in Stages/stageparts.csv, and a glued bracket gets two pins,
but nothing bought the screws and the pins for them. first_order.py, buying.py (price of the whole line) and first_assembly.py take them from here.

    python -B src/joinparts.py          what the whole line needs
    python -B src/joinparts.py --test   planted faults
"""

import collections as C, csv, functools, glob, pathlib, re, sys

H = pathlib.Path(__file__).resolve().parents[1]

# Rail by thread and pitch of its holes: (rail, screw, torque on aluminium, torque on steel in Nm).
# HIWIN, MG Series, catalogue of 2025, tables 2-4-14 (screws and torque) and those of the rails, read 2026-12-31.
# The rail MGN5 has holes only 0.8 mm deep for the heads. HIWIN packs its own flat screws with it, so nobody orders them.
RAIL = {
    ('2', '15'): ('MGN5', 'M2x6', 0.29, 0.57),
    ('3', '20'): ('MGN9', 'M3x8', 0.98, 1.86),
    ('3', '25'): ('MGN12', 'M3x8', 0.98, 1.86),
    ('3', '40'): ('MGN15', 'M3x10', 0.98, 1.86),
}
PACKED = {'MGN5'}
# Flange of the ball nut: no maker's drawing says how thick it is, so two lengths are bought for each screw. Take the longer one that does not
# touch the bottom of the thread: 6 mm deep for M3, 8 mm for M4.
NUT = {'3': ('M3x8', 'M3x10'), '4': ('M4x10', 'M4x12')}
# Pin for a joint: long enough for twice the diameter in both parts. Where one part is thinner, grind the pin flush.
PIN = {'3': 'dowel pin 3x16', '4': 'dowel pin 4x24', '5': 'dowel pin 5x20', '6': 'dowel pin 6x30'}
WORD = {'one': 1, 'two': 2, 'three': 3, 'four': 4}


def rd(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def rail(note):
    """(pieces, rail, screw, Nm) of the bar under a rail."""
    m = re.search(r'(\d+) threads M([\d.]+) every ([\d.]+) mm for the rail', note)
    if not m:
        raise ValueError(f'no threads for the rail in "{note[:90]}"')
    if (m[2], m[3]) not in RAIL:
        raise ValueError(f'no rail has holes M{m[2]} every {m[3]} mm')
    name, screw, soft, hard = RAIL[m[2], m[3]]
    return int(m[1]), name, screw, hard if 'steel' in note else soft


def nut(note):
    """(pieces, two screws to choose from) of the block round a ball nut, or None where a bearing sits in it."""
    m = re.search(r'(\d) threads M([\d.]+) x [\d.]+ on a [\d.]+ mm circle', note)
    return (int(m[1]), NUT[m[2]]) if m else None


def note_pins(note):
    """(pieces, pin) that a note of brackets.csv asks for. The pin of a turning idler is an axle: the lists of the small parts have it."""
    if not re.search(r'\bdowels?\b', note, re.I):
        return None
    m = (
        re.search(r'\b(\w+) (\d+) mm dowel pins?', note)
        or re.search(r'\b(\w+) dowel pins? (\d+) m', note)
        or re.search(r'\b(\w+) dowels? (\d+) mm', note)
    )
    if not m or m[1].lower() not in WORD or m[2] not in PIN:
        raise ValueError(f'cannot read the pins in "{note[:140]}"')
    long = re.search(r'dowel pins? \d+ m6 x (\d+)', note)
    return WORD[m[1].lower()], f'dowel pin {m[2]}x{long[1]}' if long else PIN[m[2]]


def screws(parts=None):
    """[(machine, screw as in the price list, pieces)]"""
    out = []
    for r in parts if parts is not None else rd('Stages/stageparts.csv'):
        m = r['axis'].split('/')[0]
        if r['role'] == 'rail':
            n, name, s, _ = rail(r['note'])
            if name not in PACKED:
                out.append((m, f'ISO 4762 {s}', n))
        elif r['role'] == 'nut' and (q := nut(r['note'])):
            out += [(m, f'ISO 4762 {s}', q[0]) for s in q[1]]
    return out


def pins(joints=None, brackets=None):
    """[(machine, dowel pin, pieces)]. A joint that is gone needs none, and a joint that both files name counts once."""
    out = []
    of = lambda name: [
        (pathlib.Path(p).parent.name, r) for p in sorted(glob.glob(str(H / f'Machines/*/{name}.csv'))) for r in rd(p)
    ]
    seen = C.Counter()
    for m, r in joints if joints is not None else of('joints'):
        if r['dowels'] and r.get('replaced') != 'yes':
            n, d = r['dowels'].split('x')
            out.append((m, PIN[d], int(n)))
            seen[m, frozenset((r['name_a'], r['name_b']))] += 1
    for m, r in brackets if brackets is not None else of('brackets'):
        if (q := note_pins(r.get('note') or '')) and not seen[m, frozenset((r['part'], r['onto']))]:
            out.append((m, q[1], q[0]))
    return out


@functools.lru_cache
def total():
    """What the whole line of 56 kinds needs: two counters."""
    many = lambda m: 32 if m == 'N02' else 1
    a, b = C.Counter(), C.Counter()
    for m, k, n in screws():
        a[k] += n * many(m)
    for m, k, n in pins():
        b[k] += n * many(m)
    return a, b


def test():
    bar = dict(axis='N04/Y1', role='rail', note='drawn steel, 22 threads M3 every 20 mm for the rail, first at 5.0 mm')
    block = dict(
        axis='N04/Y1',
        role='nut',
        note='aluminium 7075, bore 18.2 mm for the nut, thread pattern to be taken from the first nut. 4 threads M3 x 6 on a 24.4 mm circle, turned 0',
    )
    joint = dict(name_a='A', name_b='B', dowels='2x5')
    say = 'two 3 mm dowel pins drilled through both after curing where the face is 10 mm or wider. Face 14x48 mm'

    def fails(f):
        try:
            f()
        except (ValueError, KeyError):
            return True
        return False

    T = {
        'rail screws': screws([bar]) == [('N04', 'ISO 4762 M3x8', 22)],
        'torque on steel': rail(bar['note'])[3] == 1.86,
        'torque on aluminium': rail(bar['note'].replace('drawn steel', 'aluminium 6082'))[3] == 0.98,
        'size 15 has longer ones': screws([dict(bar, note=bar['note'].replace('20 mm', '40 mm'))])[0][1]
        == 'ISO 4762 M3x10',
        'size 5 brings its own': screws([dict(bar, note=bar['note'].replace('M3 every 20', 'M2 every 15'))]) == [],
        'an unknown rail': fails(lambda: screws([dict(bar, note=bar['note'].replace('20 mm', '60 mm'))])),
        'a bar without threads': fails(lambda: screws([dict(bar, note='drawn steel')])),
        'nut screws in two lengths': screws([block]) == [('N04', 'ISO 4762 M3x8', 4), ('N04', 'ISO 4762 M3x10', 4)],
        'a block with a bearing': screws([dict(block, note='The bearing is held on the shaft by a circlip')]) == [],
        'pins of a joint': pins([('N03', joint)], []) == [('N03', 'dowel pin 5x20', 2)],
        'a joint that is gone': pins([('N03', dict(joint, replaced='yes'))], []) == [],
        'a joint with a bracket number': len(pins([('N03', dict(joint, replaced='J011'))], [])) == 1,
        'pins of a glued bracket': pins([], [('N04', dict(part='J1', onto='arm', note='glue only, ' + say))])
        == [('N04', 'dowel pin 3x16', 2)],
        'pins after the screws': note_pins('see joints.csv. Then two dowels 5 mm, drilled and reamed through both')
        == (2, 'dowel pin 5x20'),
        'pins with a length': note_pins(
            'drill and ream through both parts for two dowel pins 4 m6 x 14 (ISO 8734) at 728.5'
        )
        == (2, 'dowel pin 4x14'),
        'the axle of an idler': note_pins('the idler turns on a hardened pin 5 h6 x 22') is None,
        'the same joint in both files': len(
            pins([('N03', joint)], [('N03', dict(part='B', onto='A', note='Then two dowels 5 mm, drilled'))])
        )
        == 1,
        'pins that nobody can read': fails(lambda: note_pins('with dowels')),
        'a pin that nobody buys': fails(lambda: pins([('N03', dict(joint, dowels='2x7'))], [])),
    }
    bad = [k for k, v in T.items() if not v]
    print(f'screws and pins of the drives: {len(T) - len(bad)} of {len(T)} tests passed', *bad)
    return not bad


if __name__ == '__main__':
    if '--test' in sys.argv:
        sys.exit(not test())
    for c in total():
        print(sum(c.values()), dict(c))
