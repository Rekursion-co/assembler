"""The monitoring duties of all machines, one row for each in inputs/watches.csv: is the part held, is the air drawn off, is the energy off, is it the right part, is it too hot.
The table is the only place where a duty is decided. amend.py draws the eyes that stand on a machine, aim.py gives them their place, electrical.py wires what needs a wire,
safety.py writes Electrical/process_watch.csv and Control/build_plant.py tells the program which levels to compare. verify/src/models/electrical.rs reads the table by itself.

decision: existing signal (nothing new is bought), duct (switch on the rail, hose to a tap in the pipe), on the machine (a new sensor with a place)
kind: input (all of them on), level (each within the limit, or outside it), level mean (the mean of them), vacuum, look, meter, position, heat, safety: how the program sees it
"""

import csv
import pathlib
import re

H = pathlib.Path(__file__).resolve().parents[1]
EYE = dict(body=(3.5, 14.5, 13), fold=False)  # Panasonic EX-14A: depth, length, width. It looks out of its wide side
RAIL = 70  # mm of the machine rail for one air pressure switch, assumed: the listing gives no size


def rows():
    with open(H / 'inputs/watches.csv', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def of(m):
    return [r for r in rows() if r['machine'] == m]


def ducts(m):
    """Duties of this machine with a switch on its rail that needs a wire of its own. The eyes are bought parts of the machine and are wired like all others."""
    return [r for r in of(m) if r['decision'] == 'duct']


def eyes():
    return [r for r in rows() if r['decision'] == 'on the machine']


def foot(r):
    """The block that is screwed to the machine: low corner, high corner, the part that carries it, axis of its screws."""
    box, on, k = re.fullmatch(r'([-\d. ]+) > (.+) \(([xyz])\)', r['foot']).groups()
    v = [float(x) for x in box.split()]
    return v[:3], v[3:], on, 'xyz'.index(k)


def drawn(src):
    """{machine: [parts for amend.py]}: the foot of each eye. It moves with the part that carries it."""
    out = {}
    for r in eyes():
        lo, hi, on, k = foot(r)
        out.setdefault(r['machine'], []).append(
            dict(
                id='W1',
                name=r['signal'],
                size=[b - a for a, b in zip(lo, hi)],
                centre=[(a + b) / 2 for a, b in zip(lo, hi)],
                material='bought',
                group=next(p['group'] for p in src[r['machine']]['parts'] if p['name'] == on),
                to=[on],
                axis=k,
                why='Monitoring sensor with a place of its own, see inputs/watches.csv. ' + r['proves'] + '.',
            )
        )
    return out


def holders():
    """For holders.py: {(machine, item): (blocks beside the foot, two M2 threads for the eye)}. Sizes from sheet EX-10 of Panasonic, page 13: the holes are 11 mm apart
    along the long side and stand 4.75 mm beside the middle of the short side, the cable leaves at one end of the long side.
    """
    out = {}
    for r in eyes():
        v = [[float(x) for x in b.split()] for b in r['arm'].split(';')]
        k, s = 'xyz'.index(r['axis'][1]), 1 if r['axis'][0] == '+' else -1
        out[r['machine'], r['signal']] = [(b[:3], b[3:]) for b in v], [(p, k, -s) for p in bolts(r)]
    return out


def bolts(r):
    """Where the two screws of the eye go into its holder."""
    k, s = 'xyz'.index(r['axis'][1]), 1 if r['axis'][0] == '+' else -1
    u, w = 'xyz'.index(r['cable'][1]), 'xyz'.index(r['screws'][1])
    out = []
    for d in (-5.5, 5.5):
        p = [float(r[c]) for c in 'xyz']
        p[k] -= s * EYE['body'][0]
        p[u] += d
        p[w] += 4.75 if r['screws'][0] == '+' else -4.75
        out.append(p)
    return out


def aims():
    """Rows for aim.AIM: from where, which way and at what each eye looks. The place is given, so a machine part that comes into its way later is found and not walked round."""
    return {
        (r['machine'], r['signal']): (
            dict(EYE, near=float(r['gap_mm']), far=float(r['gap_mm']), face=tuple(float(r[k]) for k in 'xyz')),
            r['axis'],
            r['target'],
            '',
            (0, 0, 0),
        )
        for r in eyes()
    }


def levels(m):
    """What the program compares at every standstill beside the inputs: name, signals, low, high, inside or outside, each or the mean."""
    out = []
    for r in of(m):
        if r['kind'] in ('level', 'level mean'):
            a, b = re.fullmatch(r'(?:outside )?([\d.]+) to ([\d.]+)', r['limit']).groups()
            out.append(
                dict(
                    use=f"{r['duty']} watch",
                    signals=[v.strip() for v in r['signal'].split(' + ')],
                    low=float(a),
                    high=float(b),
                    outside=r['limit'].startswith('outside'),
                    mean=r['kind'] == 'level mean',
                )
            )
    return out
