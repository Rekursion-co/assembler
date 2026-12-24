"""The way back after a job. The finished work stays done: nothing is cut, pressed, wound or screwed a second time.

Way 1  The machine stands where it began: no way back at all.
Way 2  Straight home with all axes together, when nothing is touched on the way. The finished work stands where the job has put it.
Way 3  Back over places where the machine has been, the shortest way, without the loops of the job.
A list that stops half way with a piece in the air goes back exactly the way it came and puts the piece back. Only the simulation runs those.

A spindle or a winder does not turn back. It counts from zero again once the other axes are home: inputs/turning.csv, by whole turns when its angle matters.

python src/returns.py       tests every way back for contact, with the finished work in its place
python src/returns.py -v    also names the contacts of the lists that only the computer plays through
"""

import collections as C, concurrent.futures as cf, csv, heapq, json, pathlib, re, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(H / 'src'), str(H / 'Control')]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
TURNING = {r['axis']: r['angle'] for r in rd(H / 'inputs/turning.csv')}
HOLDS = rd(H / 'inputs/holds.csv')
LIES_ON = {'N01': {'load': 'cart'}}  # the finished tray stays on the truck and drives home with it


def half(m, events):
    """Does this list stop with a piece still held?"""
    import actions

    ev = ['', *events]
    return any(j is None for r in HOLDS if r['machine'] == m for _, j in actions.holding(r, ev, len(ev), lambda i: i))


def key(pose):
    """Where the machine stands. The angle of a free roller does not count, that of a spindle counts within its turn."""
    out = []
    for a, v in sorted(pose.items()):
        if TURNING.get(a) == 'whole':
            out.append(round(v % 360, 1) % 360)
        elif a not in TURNING:
            out.append(round(v, 2) + 0.0)
    return tuple(out)


def shortest(steps):
    """steps: list of (number, rows). Numbers of the steps to run backwards, in order."""
    axes = {r['axis'] for _, L in steps for r in L}
    pose = dict.fromkeys(axes, 0.0)
    P = [key(pose)]
    for _, L in steps:
        pose.update({r['axis']: r['target'] for r in L})
        P.append(key(pose))
    into = C.defaultdict(list)
    for i, (_, L) in enumerate(steps):
        into[P[i + 1]].append((i, max(r['seconds'] for r in L) + 0.4))
    best = {P[-1]: (0.0, None, None)}
    todo = [(0.0, P[-1])]
    while todo:
        d, x = heapq.heappop(todo)
        if d > best[x][0]:
            continue
        for i, sec in into[x]:
            if d + sec < best.get(P[i], (1e9,))[0]:
                best[P[i]] = d + sec, i, x
                heapq.heappush(todo, (d + sec, P[i]))
    way, x = [], P[0]
    while best[x][1] is not None:
        way.append(best[x][1])
        x = best[x][2]
    return way[::-1]


class Room:
    """One machine with its parts, for the test of a way back against the finished work."""

    def __init__(s, m, lists):
        import sweep

        s.m, s.sweep = m, sweep
        q = json.loads((H / 'data/source.json').read_text(encoding='utf-8'))[m]
        gone = sweep.built().get(m, ())
        s.q = dict(q, parts=[p for p in q['parts'] if p['id'] not in gone])
        s.name = {p['id']: p for p in q['parts']}
        s.work = {p['group'] for p in q['parts'] if p['payload']} | {
            g for r in HOLDS if r['machine'] == m for g in r['piece'].split()
        }
        by = C.defaultdict(
            lambda: C.defaultdict(set)
        )  # a group that stands elsewhere although all axes stand the same is work too
        flat = lambda v: tuple(round(float(z), 1) for z in (list(v or []) + [0.0] * 3)[:3])
        for rows, poses, _ in lists.values():
            at, steps = {}, C.defaultdict(list)
            [steps[r['step']].append(r) for r in rows if r['axis'].split('/')[1][0] != 'F']
            for k, v in enumerate(poses):
                at.update({r['axis']: r['target'] for r in steps.get(k, ())})
                stand = tuple(sorted((a, round(z, 1)) for a, z in at.items() if abs(z) > 0.05))
                [by[g][stand].add(flat(z)) for g, z in v.items()]
        s.lies_on = {g: c for g, c in LIES_ON.get(m, {}).items()}
        s.work |= {g for g, K in by.items() if any(len(z) > 1 for z in K.values())}

    def touches(s, states):
        """New contacts on the way through these poses: those of the first pose are the finished work itself."""
        go = lambda L: s.sweep.run((s.m, s.q, 0.3, dict(traces=dict(way=[dict(move=v) for v in L]))))[1]
        was, now = go(states[:1]), go(states)
        out = []
        for (a, b), d in now.items():
            A, B = s.name[a], s.name[b]
            known = any(
                mm == s.m and (x in A['name'] and y in B['name'] or x in B['name'] and y in A['name'])
                for mm, x, y, _ in s.sweep.EXPECT
            )
            same = A['material'] == B['material'] == 'bought' and A.get('family') and A.get('family') == B.get('family')
            if d > was.get((a, b), 0) + 0.2 and not known and not same:
                out.append((A['name'], B['name'], d))
        return out

    def states(s, end, later):
        """Poses along a way back: the machine as in the study, the work where the job has left it."""
        at = lambda v, g: [float(z) for z in (list(v.get(g) or []) + [0.0] * 3)[:3]]
        turn = lambda z: [*z[:4], float(z[4]) % 360, *z[5:]] if len(z) > 7 and abs(float(z[4])) > 360 else z
        out = []
        for v in later:
            q = {g: z for g, z in v.items() if g not in s.work}
            for g, z in end.items():
                if g in s.work:
                    on = s.lies_on.get(g)
                    way = [a - b for a, b in zip(at(v, on), at(end, on))] if on else [0.0] * 3
                    q[g] = [*(a + b for a, b in zip(at(end, g), way)), *z[3:]]
            out.append({g: turn(z) for g, z in q.items()})
        return out


def plan(a):
    """The way back of every list of one machine. lists: name -> (rows, study poses with the place of rest in front, events). Gives name -> (kind, rows, contacts)."""
    m, lists, speed, test = a
    room = []
    out = {}

    def touched(end, later):
        room or room.append(Room(m, lists))
        return room[0].touches(room[0].states(end, [end, *later]))

    for name, (rows, poses, events) in lists.items():
        steps = C.defaultdict(list)
        [steps[r['step']].append(r) for r in rows if r['axis'].split('/')[1][0] != 'F']  # what was fed in stays
        steps = sorted(steps.items())
        if not steps:
            continue
        before = lambda i: poses[steps[i - 1][0]] if i else poses[0]
        pos = {}
        [pos.update({r['axis']: r['target']}) for _, L in steps for r in L]
        n, end, new, hit = steps[-1][0], poses[-1], [], []
        stuck = half(m, events)
        way = list(range(len(steps)))[::-1] if stuck else shortest(steps)
        kind = 'the way it came' if stuck else 'over known places' if way else 'none'
        if len(way) > 1 and not stuck and not touched(end, [poses[0]]):
            kind = 'straight'
            for x, v in pos.items():
                to = v if TURNING.get(x) == 'free' else 360.0 * round(v / 360) if x in TURNING else 0.0
                if abs(to - v) > 0.002:
                    new.append(dict(step=n + 1, axis=x, start=v, target=round(to, 3), seconds=speed(x, abs(to - v))))
        elif way:
            for k, i in enumerate(way, 1):
                for r in steps[i][1]:
                    x = r['axis']
                    if TURNING.get(x) == 'free' and not stuck:
                        continue
                    to = round(pos[x] + r['start'] - r['target'], 3) if x in TURNING else r['start']
                    new.append(dict(step=n + k, axis=x, start=pos[x], target=to, seconds=r['seconds']))
                    pos[x] = to
            if test and not stuck:
                hit = touched(end, [before(i) for i in way])
        out[name] = kind, [dict(sequence=name + ' (way back)', **r) for r in new], hit
    return m, out


def every(lists, speed, test=False):
    """lists: machine -> lists of plan(). speed: axis and way -> seconds."""
    with cf.ProcessPoolExecutor(8) as ex:
        return dict(ex.map(plan, [(m, q, speed, test) for m, q in lists.items()]))


def main():
    import control

    n = C.Counter()
    bad = []
    for m, L in every(*control.recorded(), test=True).items():
        for name, (kind, rows, hit) in L.items():
            n[kind] += 1
            bad += [(m, name, *h) for h in hit]
    job = [b for b in bad if b[1] == 'nominal']
    [print('  ', *b) for b in (bad if '-v' in sys.argv else job)]
    lists = len({b[:2] for b in bad}) - len({b[:2] for b in job})
    print(f'ways back: {dict(n)}, contacts with the finished work after a job: {len(job)}')
    print(f'{lists} lists that only the computer plays through touch something on their way back')
    return 1 if job else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
