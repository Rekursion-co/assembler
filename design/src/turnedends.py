"""The turned ends of made parts: which fit an end gets, and what holds it. One rule for the sheet, the cut list, the inspection plan and the assembly list.

An end in a ball bearing is the ground rod itself, h6: the ring slides on by hand.
An end in metal or glass laminate is held by retaining compound, and the strength of these joints is calculated with it. Compound needs a little play. So an end as thick as its rod stays
the rod itself, h6, and a thinner one is turned to f7. Before, every end was p6, and nobody can turn a 4 mm end with p6 from a rod of 4 mm h6: it would have to be thicker than the rod.
Compound does not hold on acetal. An end in acetal is p6 and pressed in dry. When it is as thick as the part, the part is turned from the next thicker bar.
"""

import csv
import functools
import json
import pathlib
import re

H = pathlib.Path(__file__).resolve().parents[1]
GLUE = 'retaining compound for shafts. Leave it 24 h before it carries'


def rule(kind, host, d, size, grade):
    """(fit, glued, is it the rod as it comes) of one end. kind: type of the joint, host: what the end goes into, d: its diameter, size and grade: of the part itself."""
    across = [(size[(k + 1) % 3], size[(k + 2) % 3]) for k in range(3)]
    rod = 'h6' in grade and any(
        abs(a - d) < 0.02 and abs(b - d) < 0.02 for a, b in across
    )  # as thick as the whole part
    if kind == 'ball bearing':
        return 'h6', False, rod
    if 'acetal' in host or 'POM' in host:
        return 'p6', False, False
    return ('h6', True, True) if rod else ('f7', True, False)


def stepped(bodies):
    """The axis of a part that is a row of round bodies on one line, else None. Such a part is turned from round bar. Milled from a block it would need a second machine for its round end anyway."""
    k = 'xyz'.find(bodies[0]['shape'][0]) if len(bodies) > 1 else -1
    if k < 0 or any(b['shape'] != bodies[0]['shape'] for b in bodies):
        return None
    beside = (abs(b['centre'][i] - bodies[0]['centre'][i]) for b in bodies for i in range(3) if i != k)
    return k if max(beside) < 0.02 else None


@functools.lru_cache(maxsize=None)
def rows_of_steps():
    """(machine, item) -> (axis, bodies) of every made part that is turned in steps."""
    with open(H / 'data/source.json', encoding='utf-8') as f:
        drawn = {m: {p['id']: p for p in v['parts']} for m, v in json.load(f).items()}
    out = {}
    for f in sorted((H / 'Machines').glob('*/parts.csv')):
        m = f.parent.name
        with open(f, encoding='utf-8') as g:
            for r in csv.DictReader(g):
                ids = re.split(r'[ ;,]+', r['ids'])
                B = [drawn[m][i] for i in ids if i in drawn.get(m, {})]
                if r['make'] == 'MAKE' and len(B) == len(ids) and (k := stepped(B)) is not None:
                    out[m, r['no']] = k, B
    return out


@functools.lru_cache(maxsize=None)
def table():
    """(machine, item, joint) -> (fit, glued, rod as it comes, diameter) for every end of a made part in Machines/."""
    rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
    out = {}
    for f in sorted((H / 'Machines').glob('*/holes.csv')):
        ends = [h for h in rd(f) if h['kind'] == 'spigot']
        if not ends:
            continue
        P = {r['no']: r for r in rd(f.parent / 'parts.csv')}
        J = {j['key']: j for j in rd(f.parent / 'joints.csv')}
        for h in ends:
            p, j = P[h['item']], J[h['joint']]
            host = P.get(j['b'] if j['a'] == h['item'] else j['a'], {}).get('grade', '')
            out[f.parent.name, h['item'], h['joint']] = (
                *rule(j['type'], host, float(h['dia']), [float(v) for v in p['size'].split('x')], p['grade']),
                float(h['dia']),
            )
    return out


def glued(machine, joint, kind, hosts):
    """Does compound hold this joint of a machine? kind: its type, hosts: the grades of both parts. A pin that is pushed into a hole without a turned end is held the same way."""
    if kind == 'press spigot':
        return any(v[1] for (m, _, j), v in table().items() if (m, j) == (machine, joint))
    return kind == 'shaft fit' and not any('POM' in g or 'acetal' in g for g in hosts)
