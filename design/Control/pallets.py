"""Runs every pallet of the mill cell through the control program, with the real milling programs. Writes cells/pallets.csv.

python pallets.py DESIGN [--test]   DESIGN: a design folder that holds the milling programs. They are not in the repository (finding F04)
python pallets.py --check           without the programs: was each pallet of the newest plan run, by the newest reader, and without a fault? And a second look at the plan itself
python pallets.py --test            plants mistakes in the plan, and each has to be noticed

The first real run of a machine must not be the first time that its control program meets a real milling program. It was so before 30 December 2026: the tests used
small programs that somebody had made up, and the reader refused every real drilling program (finding F214). So a program that cannot be found or read is a fault here,
and never "nothing to do".

The second look reads design/Mill/data/pallets.csv, clamps.csv and work.csv as they are and takes nothing from plan.py: does each blank stand on the pallet and beside no
other one, do the axes reach all its places, and does the spindle with all that hangs on it pass its neighbours, the bars and the jaws?
"""

import collections as C, inspect, pathlib, sys, zlib

H = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(H), str(H.parent / 'Mill/src')]
import cells, disc, jobs, neighbours  # noqa: E402
import build_cells as B  # noqa: E402

D, OUT = H.parent, H / 'cells/pallets.csv'
WIDE = 13.9  # mm that two blanks stand apart at least, for the cutter between them


def reader():
    """A mark of all lines that decide what a milling program becomes. When one of them changes, every pallet has to be run again."""
    L = [jobs._gcode, jobs.drilled, jobs.found, jobs.on_pallet, jobs.stands, jobs.cutting]
    return (
        ''.join(inspect.getsource(f) for f in L)
        + inspect.getsource(neighbours)
        + repr((jobs.ZERO, jobs.NEAR, jobs.CYCLES))
    )


def marks(q):
    """{pallet: sign} of the plan: its blanks and bars, the programs themselves, and what the control program knows about the machine."""
    crc = {r['program']: r['crc'] for r in B.rd(D / 'Mill/data/room.csv')}
    v = {k: q['values'][k] for k in ('corner_x', 'corner_y', 'deck', 'spoil', 'cutters', 'holder', 'heads', 'carriage', 'setter_Z', 'reach', 'free_side', 'free_up', 'bar_side', 'bar_up')}  # fmt: skip
    rooms = {c: jobs.room(played(q, c)) for c in v['cutters']}
    base = zlib.crc32((reader() + repr(sorted(v.items())) + repr(sorted(rooms.items()))).encode())
    out = {}
    for name, _, par, *_ in q['work']:
        what = [par[k] for k in ('metal', 'cutters', 'programs', 'thicker', 'bars')]
        out[name] = f"{zlib.crc32(repr((what, [crc.get(p.partition('@')[0]) for p in par['programs']])).encode(), base):08x}"  # fmt: skip
    return out


def played(q, c):
    T = jobs.blocks(q)['tool'][c]
    at = [i for i, r in enumerate(T) if r[1] == 'mill']
    return T[at[0] : at[-1] + 1]


def run(job):
    """One pallet, each cutter of it, by the function that the machine itself uses."""
    name, par, folder = job
    q = cells.load('Mill')
    one, bad, points, seconds = par | dict(name=name, nc=folder), [], 0, 0.0
    import track

    for c in one['cutters']:
        try:
            way, more = jobs.cutting(q, one, c, played(q, c))
            points += len(way['points'])
            seconds += track.Track(way['names'], way['points'], way['feeds'], way['accel'], way['corner']).seconds
        except ValueError as e:
            bad.append(str(e))
    return dict(name=name, points=points, seconds=round(seconds), fault=' | '.join(bad))


def look(rows, clamps, work, room=None):
    """The second look: what is wrong with this plan. It uses the table of heights, but neither plan.py nor the control program."""
    import space

    size = {r['program']: (float(r['x']), float(r['y']), float(r['z'])) for r in work}
    metal, cut = {r['program']: r['metal'] for r in work}, {r['program']: {q.split(':')[0] for q in r['cutters'].split()} for r in work}  # fmt: skip
    room, bad = room if room is not None else space.room(), []
    P_ = {r['name']: float(r['value']) for r in B.rd(D / 'Mill/inputs/pallet.csv')}
    m, air = space.moves('Mill'), space.process()
    _, carriage = space.heads('Mill')
    bars = C.defaultdict(list)
    for r in clamps:
        bars[r['pallet']].append(r)
    for r in rows:
        name, blanks = f"pallet {r['pallet']}", []
        for q in r['programs'].split('|'):
            f, _, at = q.partition('@')
            u, v, *turn = (float(w) for w in at.split(','))
            if f not in size or f not in room:
                bad.append(f'{name}, {f}: nobody has read this program')
                continue
            x, y, z = size[f]
            a, b = (y, x) if turn else (x, y)
            if u < -0.01 or v < P_['stop_deep'] - 0.01 or u + a > P_['long'] + 0.01 or v + b > P_['wide'] + 0.01:
                bad.append(f'{name}, {f}: stands over the edge of the pallet')
            if metal[f] != r['metal'] or not cut[f] <= set(r['cutters'].split()):
                bad.append(f'{name}, {f}: another metal or a cutter that is not on the list')
            to = (lambda x, y, u=u, v=v, w=size[f][1]: (u + w - y, v + x)) if turn else (lambda x, y, u=u, v=v: (u + x, v + y))  # fmt: skip
            blanks.append((f, to, (f, u, v, u + a, v + b, z + room[f][0])))
        own = [(f"the bar at {q['bar']}", 20.0, float(q['bar']) - P_['bar_deep'], 480.0, float(q['bar']), P_['bar_high'] - P_['board']) for q in bars[r['pallet']]]  # fmt: skip
        own.append(('the front stop', 20.0, 0.0, 480.0, P_['stop_deep'], P_['bar_high'] - P_['board']))
        high = max([b[2][5] for b in blanks], default=0.0)
        flies = min([m.rooms[c][5] for c in r['cutters'].split() if c in m.rooms], default=0.0)
        if high > min(flies, carriage) - air['free_up'] + 0.01:
            bad.append(f'{name}: a blank of {high:g} mm, and the spindle passes over {min(flies, carriage) - air["free_up"]:g} mm')  # fmt: skip
        for i, (f, to, box) in enumerate(blanks):
            others = [b[2] for j, b in enumerate(blanks) if j != i]
            for o in others:
                if max(o[1] - box[3], box[1] - o[3], o[2] - box[4], box[2] - o[4]) < WIDE:
                    bad.append(f'{name}, {f}: stands closer than {WIDE:g} mm to {o[0]}')
            for c, L in room[f][1].items():
                L, body = [neighbours.laid(q, to) for q in L], space.bodies('Mill', c)
                R = m.rooms[c]
                if any(q[1] < R[0] - 0.11 or q[2] < R[1] - 0.11 or q[3] > R[3] + 0.11 or q[4] > R[4] + 0.11 for q in L):
                    bad.append(f'{name}, {f}: {c} has to go where no axis has brought it')
                hit = neighbours.meets(L, 0.0, body, others, air['free_side'], air['free_up'])
                hit += neighbours.meets(L, 0.0, body, own, 0.2, P_['clear'] - 0.11)
                bad += [f'{name}, {f}: {c}, {a} is {low:g} mm too low beside {o}' for a, o, low in hit]
    return bad


def plan():
    p = D / 'Mill/data'
    return B.rd(p / 'pallets.csv'), B.rd(p / 'clamps.csv'), B.rd(p / 'work.csv')


def check():
    q, bad = cells.load('Mill'), look(*plan())
    have = {r['name']: r for r in B.rd(OUT)} if OUT.exists() else {}
    want = marks(q)
    names = {f"pallet {r['pallet']}" for r in plan()[0]}
    if names != set(want):
        bad.append('the control program has other pallets than the plan: run build_cells.py')
    for n, sign in want.items():
        if n not in have:
            bad.append(f'{n} was never run with its real programs')
        elif have[n]['sign'] != sign:
            bad.append(f'{n} was run with other programs, another reader or at other places')
        elif have[n]['fault']:
            bad.append(have[n]['fault'])
    bad += [f'{n} is not in the plan' for n in have if n not in want]
    print(f'pallets.py: {len(want)} pallets, {len(bad)} faults', *bad[:8], sep='\n  ')
    return bad


def test():
    """Mistakes in the finished plan. The programs are not needed for that."""
    import copy

    import space

    rows, clamps, work = plan()
    seen, none = [], look(rows, clamps, work)
    print(f'without a planted one: {len(none)}', *none[:3], sep='\n  ')
    size = {r['program']: r for r in work}
    part = lambda r: [q.partition('@') for q in r['programs'].split('|')]  # noqa: E731
    put = lambda r, L: r.update(programs='|'.join(f'{f}@{at}' for f, _, at in L))  # noqa: E731
    i = next(i for i, r in enumerate(rows) if len(part(r)) > 4)

    def shift(L, by):
        q = part(L[0][i])
        u, rest = q[1][2].split(',', 1)
        q[1] = q[1][0], '@', f'{float(u) + by:g},{rest}'
        put(L[0][i], q)

    def taller(L):
        # the neighbour of a flat blank grows to 95 mm: its own program does not mind, the spindle over the flat one does
        for r in L[0]:
            q = part(r)
            flat = [f for f, _, _ in q if float(size[f]['z']) < 12 and size[f]['kind'] == 'outline']
            if flat and len(q) > 3:
                for f, _, _ in q:
                    if f not in flat:
                        next(w for w in L[2] if w['program'] == f).update(z='95')
                return

    cases = {
        'a blank 30 mm further to the right': lambda L: shift(L, 30),
        'a blank 300 mm to the left': lambda L: shift(L, -300),
        'high blanks beside a flat one': taller,
        'a blank that stands turned': lambda L: put(L[0][i], [(f, s, at + ',90' if k == 0 and at.count(',') == 1 else at) for k, (f, s, at) in enumerate(part(L[0][i]))]),  # fmt: skip
        'a program that nobody has read': lambda L: put(L[0][i], [('Programs/new_zp.nc', '@', '16,10'), *part(L[0][i])]),  # fmt: skip
        'a cutter that is not on the list': lambda L: L[0][i].update(cutters=L[0][i]['cutters'].split(' ', 1)[1]),
        'a bar 4 mm further in front': lambda L: [r.update(bar=f"{float(r['bar']) - 4:g}") for r in L[1]],
        'steel among aluminium': lambda L: L[0][i].update(metal='soft' if L[0][i]['metal'] == 'steel' else 'steel'),
    }
    for what, change in cases.items():
        L = copy.deepcopy([rows, clamps, work])
        change(L)
        got = look(*L)
        seen.append(len(got) > len(none))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {len(got) - len(none)} more")
    # a head that hangs lower, and an old mark
    kept = space.heads
    space.bodies.cache_clear()
    space.heads = lambda cell='Mill': (
        (*kept(cell)[0], ('hood', 'box', -90.0, -90.0, 90.0, 90.0, -20.0)),
        kept(cell)[1],
    )
    got = look(rows, clamps, work)
    space.heads = kept
    space.bodies.cache_clear()
    seen.append(len(got) > len(none))
    print(
        f"  {'yes' if seen[-1] else 'NO '} a hood of 180 x 180 mm that hangs 20 mm below the nose: {len(got) - len(none)} more"
    )
    q = cells.load('Mill')
    old, kept = marks(q), jobs.NEAR
    jobs.NEAR = 0.7
    new = marks(q)
    jobs.NEAR = kept
    q['values']['corner_x'] += 16
    moved = marks(q)
    for what, m in (('another reader', new), ('another corner of the pallet', moved)):
        seen.append(all(m[n] != old[n] for n in old))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: every pallet has to be run again")
    print(f'planted faults noticed: {sum(seen)} of {len(seen)}')
    return none or not all(seen)


def main():
    where = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--check' in sys.argv:
        return bool(check())
    if '--test' in sys.argv:
        return bool(test())
    if not where:
        return print(__doc__)
    import concurrent.futures as cf

    q = cells.load('Mill')
    folder = str(pathlib.Path(where[0]) / 'Mill')
    with cf.ProcessPoolExecutor(4) as ex:
        R = list(ex.map(run, [(w[0], w[2], folder) for w in q['work']]))
    sign = marks(q)
    rows = [dict(name=r['name'], sign=sign[r['name']], points=r['points'], seconds=r['seconds'], fault=r['fault']) for r in R]  # fmt: skip
    OUT.write_text(disc.text(rows), encoding='utf-8', newline='')
    bad = [r for r in R if r['fault']]
    print(f"{len(R)} pallets, {sum(r['points'] for r in R)} points, {sum(r['seconds'] for r in R) / 3600:.1f} h of moves, {len(bad)} with a fault")  # fmt: skip
    for r in bad[:12]:
        print('  ', r['fault'][:300])
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
