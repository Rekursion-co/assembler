"""Can a piece go from one machine to the next? Two machines that hand it over have to hold it at the same place of the hall, and a person or a robot needs a free way from the aisle.
python src/handover.py            both questions for the line, inputs/line.csv: the boards come from the aisle (inputs/aisle.csv). Writes data/aisle.csv and tries the planted faults too
python src/handover.py --loader   the same for inputs/line_loader.csv, where N18 carries the board to N16, N08 and N09. It says how far they miss each other (F226)
All bodies are upright boxes. A machine that does not work stands at rest.
"""

import csv, json, pathlib, re, sys

sys.dont_write_bytecode = True
import numpy as np, openings, rails, trace

H = pathlib.Path(__file__).resolve().parents[1]
NEAR = 5.0  # mm: so far a piece may stand beside the place where the other machine takes it
SIDE = 5.0  # mm of air on each side of the carrier on its way out
LIFTS = range(10, 81, 5)  # mm: so far it is lifted before it goes out
LOW, HAND = (
    40.0,
    60.0,
)  # mm of height that the carrier needs all the way, and that fingers around its handle need in front of it
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))


def boxes(g, n, step, of, shift=(0, 0, 0)):
    """The parts `of` machine n as it stands at a step of its record, in the hall: name, low corner, high corner."""
    f = openings.transform(n)
    at = lambda p: np.array((step.get(p['group']) or [0, 0, 0])[:3], float)
    return [
        (
            p['name'],
            *(
                q + np.array(shift, float)
                for q in f(
                    *(np.array(p['centre'], float) + at(p) + s * np.array(p['size'], float) / 2 for s in (-1, 1))
                )
            ),
        )
        for p in of
    ]


def stands(n, event):
    """The groups of machine n when its study has come to this step."""
    s = next((s for s in trace.run(n)['traces']['nominal'] if 'move' in s and re.search(event, s['event'], re.I)), None)
    assert s, f'{n} has no step {event}'
    return s['move']


def ready(r):
    """The groups of a machine that waits for the carrier: a step of its record, and what the list has parked elsewhere."""
    return {
        **stands(r['machine'], r['stands as in']),
        **{k: [float(v) for v in p] for k, *p in (q.split() for q in r['parked'].split('|') if q)},
    }


def piece(g, n, step, shift=(0, 0, 0)):
    """The work piece on its carrier or tray: the heaviest group of what the machine holds."""
    P, w = [p for p in g[n]['parts'] if p['payload']], {}
    for p in P:
        w[p['group']] = w.get(p['group'], 0) + p['product_g']
    B = boxes(g, n, step, [p for p in P if p['group'] == max(w, key=w.get)], shift)
    return np.min([b[1] for b in B], 0), np.max([b[2] for b in B], 0)


def apart(a, b):
    """How far piece b stands outside of tray a, in each direction of the hall."""
    return np.maximum(np.maximum(a[0] - b[0], b[1] - a[1]), 0.0)


def given(g, rows, shift=()):
    """Machines that stand at a neighbour's place (column at): does it hold the piece where the other one takes it?"""
    out = []
    for r in rows:
        if r['at']:
            host, event = r['at'].split('@')
            a = piece(g, host, stands(host, event), dict(shift).get(host, (0, 0, 0)))
            b = piece(g, r['machine'], {})  # as it comes to take it: before its first move
            out.append((host, r['machine'], apart(a, b)))
    return out


def room(g, kept={}):
    """Everything that stands still: the frame and the control rails, every machine at rest, and what a machine is made of, all at their real size. Worked out once."""
    if not kept:
        EX, GONE = openings.real_bodies(g)
        mine = lambda m: [p for p in g[m]['parts'] if not p['payload'] and p['id'] not in GONE.get(m, ())] + EX.get(
            m, []
        )
        kept['solid'] = [
            (r[0], np.array(r[1:4], float), np.array(r[1:4], float) + np.array(r[4:7], float))
            for r in openings.frame_rows()
        ] + openings.control_rails()
        kept['rest'], kept['mine'] = {}, mine
        for n in rails.world():
            m = 'N02' if n.startswith('N02') else n
            B = boxes(dict(g, **{n: g[m]}), n, (g[m]['poses'] or [{}])[0], mine(m))
            kept['rest'][n] = [(f'{n} {b[0]}', *b[1:]) for b in B]
        kept['at'] = {r['machine']: ready(r) for r in rd('inputs/aisle.csv')}
        kept['own'] = {n: boxes(g, n, step, mine(n)) for n, step in kept['at'].items()}
    return kept


def ways(g, extra=()):
    """For each machine loaded from the aisle: how far the carrier has to be lifted, and how much height is free above its underside all the way out."""
    R = room(g)
    out = []
    for r in rd('inputs/aisle.csv'):
        n = r['machine']
        lo, hi = piece(g, n, R['at'][n])
        north = (lo[1] + hi[1]) / 2 > 1500
        B = [*R['solid'], *extra, *R['own'][n], *(b for k, L in R['rest'].items() if k != n for b in L)]
        a, b = lo - (SIDE, 0, 0), hi + (SIDE, 0, 0)
        a[1], b[1] = (
            (openings.AISLE[1][1], b[1]) if north else (a[1], openings.AISLE[0][1])
        )  # to the edge of the floor of the aisle
        best = (0.0, 0, '', 0.0)
        for dz in LIFTS:
            floor, top, what, front = lo[2] + dz, 9e3, '', 9e3
            for name, p, q in B:
                over = np.all(p[:2] < b[:2]) and np.all(q[:2] > a[:2])
                up = np.all(p[:2] < hi[:2]) and np.all(q[:2] > lo[:2])  # above the place itself it is lifted
                if over and q[2] > floor and p[2] < top:
                    top, what = p[2], name
                if over and q[2] > floor and (p[1] < lo[1] if north else q[1] > hi[1]):
                    front = min(front, p[2])
                if up and hi[2] - 1 < q[2] and p[2] < top:
                    top, what = p[2], name
            if top - floor > best[0] + 1:
                best = (top - floor, dz, what, front - floor)
        high, dz, what, front = best
        out.append(
            dict(
                machine=n,
                step=r['line step'],
                side='north' if north else 'south',
                **{k: round(float(v), 1) for k, v in zip(('x0', 'y0', 'z0', 'x1', 'y1', 'z1'), (*lo, *hi))},
                lift_mm=dz,
                free_height_mm=round(min(high, 999.0)),
                under=what if high < 999 else '',
                free_in_front_mm=round(min(front, 999.0)),
                above_floor_mm=round(lo[2] - openings.FLOOR),
            )
        )
    return out


def wrong(g, rows, shift=(), extra=()):
    G, W = given(g, rows, shift), ways(g, extra)
    bad = [
        f'{a} holds the piece {" ".join(f"{v:.0f}" for v in d)} mm (x y z) away from where {b} takes it'
        for a, b, d in G
        if max(d) > NEAR
    ]
    bad += [
        f"{w['machine']}: only {w['free_height_mm']} mm of height for the carrier on its way out, {w['free_in_front_mm']} mm in front of it"
        for w in W
        if w['free_height_mm'] < LOW or w['free_in_front_mm'] < HAND
    ]
    asked = {r['machine'] for r in rows if r['job'].endswith(' aisle')}
    if asked and asked != {w['machine'] for w in W}:
        bad.append('inputs/aisle.csv and the list do not name the same machines')
    return bad, G, W


def main():
    g = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))
    missed = 0
    if '--loader' not in sys.argv:  # move machines, put things in the way: each must be noticed
        A, L = rd('inputs/line.csv'), rd('inputs/line_loader.csv')
        W = {w['machine']: w for w in ways(g)}
        beam = lambda n, y: (
            'planted',
            np.array([W[n]['x0'] - 50, y, W[n]['z0'] + 30.0]),
            np.array([W[n]['x1'] + 50, y + 20, W[n]['z0'] + 90.0]),
        )
        away = {a: -d for a, b, d in given(g, L) if b == 'N16'}
        cases = {
            'a beam before N16': len(wrong(g, A, extra=[beam('N16', 800.0)])[0]) == 1,
            'a beam before N09': len(wrong(g, A, extra=[beam('N09', 2125.0)])[0]) == 1,
            'one machine not in the table': bool(wrong(g, [r for r in A if r['machine'] != 'N08'])[0]),
            'N18 hands over a board': len(given(g, L)) == 3 and all(max(d) > NEAR for *_, d in given(g, L)),
        }
        a = piece(g, 'N18', stands('N18', '^Present for N16'))
        b = piece(g, 'N16', {})
        right = (b[0] + b[1]) / 2 - (a[0] + a[1]) / 2  # with N18 moved there the same check has to be content
        cases['content when both meet'] = not any('N16' in t for t in wrong(g, L, {'N18': right})[0])
        [print('ok   ' if v else 'WRONG', k) for k, v in cases.items()]
        missed = sum(not v for v in cases.values())
    name = 'line_loader' if '--loader' in sys.argv else 'line'
    bad, G, W = wrong(g, rd(f'inputs/{name}.csv'))
    if name == 'line':
        with open(H / 'data/aisle.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, W[0].keys(), lineterminator='\n')
            w.writeheader()
            w.writerows(W)
    print(
        f"{name}: {len(G)} hand-overs from machine to machine, {len(W)} machines loaded from the aisle |",
        '; '.join(
            f"{w['machine']} lift {w['lift_mm']} mm, {w['free_height_mm']} mm high under {w['under'] or 'nothing'}"
            for w in W
        ),
    )
    print(f'hand-over: wrong {len(bad) + missed}', *bad, sep='\n   ')
    return len(bad) + missed


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
