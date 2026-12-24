"""Does the program move the part that a drive is bolted to? The brackets and slides say which part sits on which, the study says where every part stands at each step.
A target that belongs to another part, for example to a jaw with its own actuator, moves the machine to a wrong place although every other check passes.

python src/bolted.py          all axes
python src/bolted.py --test   also plants a mistake and must find it
"""

import collections as C, csv, json, math, pathlib, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H / 'src'), str(H / 'Control')]
import control

rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
NEAR = 0.3  # mm
GIVES = {'N10/Z6': 1.0}  # mm that a part gives way by itself: the magnets slide while the sheet bends
SPINDLE = {
    'H-Stock-saw/Z5',
    'H-Turning/X1',
}  # their feed is spread over the turns of the spindle: test_process.py checks it


def mounts():
    """axis -> pairs of parts between which it works, from the brackets and from the small slides."""
    role = C.defaultdict(lambda: C.defaultdict(set))
    for r in rd(H / 'Stages/adapters.csv'):
        role[r['axis']][r['role']].add(r['group'])
    out = C.defaultdict(set)
    first = lambda R, *names: next((R[n] for n in names if n in R), set())
    for a, R in role.items():
        for up in first(R, 'carriage', 'nut', 'motor'):
            for lo in first(R, 'unit', 'fixed block', 'rail', 'rack', 'motor') or {'fixed'}:
                up != lo and out[a].add((up, lo))
    for e in json.loads((H / 'Slides/plan.json').read_text(encoding='utf-8')):
        [out[e['axis']].add((s['group'], e['group'])) for s in e['sliders']]
    return out


def wrong(lists, axes, on):
    """Axes whose target differs from the way between the two parts they are bolted to."""
    at = lambda pose, g: [float(z) for z in (list(pose.get(g) or []) + [0.0] * 3)[:3]]
    out, n = [], 0
    for a, pairs in sorted(on.items()):
        x = axes.get(a)
        if not x or x['dir'] not in 'xyz' or a in SPINDLE:
            continue
        n += 1
        best = None
        for up, lo in pairs:
            for scale in (1, 2):  # a belt loop moves the second stage twice as far
                far = 0.0, ''
                for name, (rows, poses, events) in lists[x['machine']].items():
                    go = {r['step']: r['target'] for r in rows if r['axis'] == a}
                    z = 0.0
                    for k in range(1, len(poses)):
                        z = go.get(k, z)
                        d = [p - q for p, q in zip(at(poses[k], up), at(poses[k], lo))]
                        w = math.hypot(*d)  # in any direction: an actuator may sit on a head that turns
                        if abs(w * scale - abs(z)) > far[0]:
                            far = (
                                abs(w * scale - abs(z)),
                                f'{name}, {events[k - 1][:40]}: program {z:.1f}, part {w * scale:.1f}',
                            )
                if best is None or far[0] < best[0]:
                    best = *far, up, lo
        if best[0] > NEAR + GIVES.get(a, 0):
            out.append((a, *best[2:], round(best[0], 1), best[1]))
    return out, n


def main():
    lists, _ = control.recorded()
    axes = {r['axis']: r for r in rd(H / 'data/axes.csv')}
    on = mounts()
    bad, n = wrong(lists, axes, on)
    [print('  ', *b) for b in bad]
    print(f'{n} axes compared with the part they are bolted to, wrong {len(bad)}')
    left = [a for a, r in axes.items() if r['type'] in ('servo', 'micro') and r['dir'] in 'xyz' and a not in on]
    print('not compared:', *left)
    if '--test' in sys.argv:
        control.CARRIAGE.clear()
        found = {b[0] for b in wrong(control.recorded()[0], axes, on)[0]}
        want = {r['axis'] for r in rd(H / 'inputs/carriages.csv')}
        print(f'without carriages.csv it finds {len(found & want)} of {len(want)} axes')
        bad += [] if want <= found else [('planted mistakes missed', want - found)]
    return 1 if bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
