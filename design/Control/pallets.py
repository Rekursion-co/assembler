"""Runs every pallet of the mill cell through the control program, with the real milling programs. Writes cells/pallets.csv.

python pallets.py DESIGN [--test]   DESIGN: a design folder that holds the milling programs. They are not in the repository (finding F04)
python pallets.py --check           without the programs: was each pallet of the newest plan run, by the newest reader, and without a fault? And a second look at the plan itself
python pallets.py --test            plants mistakes in the plan, and each has to be noticed

The first real run of a machine must not be the first time that its control program meets a real milling program. It was so before 30 December 2026: the tests used
small programs that somebody had made up, and the reader refused every real drilling program (finding F214). So a program that cannot be found or read is a fault here,
and never "nothing to do".

The second look reads design/Mill/data/pallets.csv, clamps.csv and work.csv as they are and takes nothing from plan.py: does each blank stand on the pallet and beside no
other one, do the axes reach all its places, and does the spindle with all that hangs on it pass its neighbours, the bars and the jaws?
Does each blank lean on a bar, and is it held (leaning(), for the pallets of the long mill as well)?
And it follows every piece from pallet to pallet through sheet.csv: is each side cut once, in an order that sides.csv allows, and has a person the time to turn it over between two of them?
"""

import collections as C, inspect, os, pathlib, re, sys, zlib

H = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(H), str(H.parent / 'Mill/src')]
import cells, disc, jobs, neighbours, probing  # noqa: E402
import build_cells as B  # noqa: E402

D, OUT = H.parent, H / 'cells/pallets.csv'
WIDE = 13.9  # mm that two blanks stand apart at least, for the cutter between them
NEAR = 0.03  # share by which the hours of the plan may differ from those of the control program
TOUCH_S = 3.0  # s for the slow part of one touch of the probe, seen in the simulated runs of test_cells.py


def reader():
    """A mark of all lines that decide what a milling program becomes. When one of them changes, every pallet has to be run again."""
    L = [
        jobs._gcode,
        jobs.drilled,
        jobs.found,
        jobs.on_pallet,
        jobs.stands,
        jobs.along_top,
        jobs.cutting,
        jobs.quick,
        jobs.touching,
        jobs.found_first,
        jobs.turns,
        disc.visits,
    ]
    return (
        ''.join(inspect.getsource(f) for f in L)
        + inspect.getsource(neighbours)
        + inspect.getsource(probing)
        + repr((jobs.ZERO, jobs.NEAR, jobs.CYCLES))
    )


def marks(q):
    """{pallet: sign} of the plan: its blanks and bars, the programs themselves, and what the control program knows about the machine."""
    crc = {r['program']: r['crc'] for r in B.rd(D / 'Mill/data/room.csv')}
    v = {k: q['values'][k] for k in ('corner_x', 'corner_y', 'deck', 'spoil', 'cutters', 'holder', 'heads', 'carriage', 'setter_Z', 'reach', 'free_side', 'free_up', 'bar_side', 'bar_up', 'probe')}  # fmt: skip
    rooms = {c: jobs.room(played(q, c)) for c in v['cutters']}
    rooms['axes'] = [(a, z['v'], z['a']) for a, z in sorted(q['units']['Mill'].items()) if a[-2:] in ('/X', '/Y', '/Z')]
    base = zlib.crc32((reader() + repr(sorted(v.items())) + repr(sorted(rooms.items()))).encode())
    out = {}
    for name, _, par, *_ in q['work']:
        what = [par[k] for k in ('metal', 'order', 'programs', 'thicker', 'bars', 'touch')]
        out[name] = f"{zlib.crc32(repr((what, [crc.get(p.partition('@')[0]) for p in par['programs']])).encode(), base):08x}"  # fmt: skip
    return out


def played(q, c):
    T = jobs.blocks(q)['tool'][disc.kind(c)]
    at = [i for i, r in enumerate(T) if r[1] == 'mill']
    return T[at[0] : at[-1] + 1]


def run(job):
    """One pallet, each cutter of it, by the function that the machine itself uses."""
    name, par, folder = job
    q = cells.load('Mill')
    one, bad, points, seconds = par | dict(name=name, nc=folder), [], 0, 0.0
    import track

    try:
        work = jobs.turns(q, one)
    except ValueError as e:
        return dict(name=name, points=0, seconds=0, fault=str(e))
    if one.get('order', [''])[0] != disc.PROBE:
        bad.append(f'{name}: the probe does not look for its blanks first')
    for c, blocks in work:
        try:
            if c == disc.PROBE:
                T = jobs.blocks(q)['tool'][c]
                L = jobs.found_first(q, one, T, [i for i, r in enumerate(T) if r[1] == 'mill'])
                ways_ = [r[7] for r in L if len(r) > 7]
                points += sum(len(w['points']) for w in ways_)
                seconds += sum(track.Track(w['names'], w['points'], w['feeds'], w['accel'], w['corner']).seconds for w in ways_)  # fmt: skip
                seconds += TOUCH_S * sum(len(r) > 8 for r in L)
                continue
            way, more = jobs.cutting(q, one, c, played(q, c), blocks=blocks)
            points += len(way['points'])
            seconds += track.Track(way['names'], way['points'], way['feeds'], way['accel'], way['corner']).seconds
        except ValueError as e:
            bad.append(str(e))
    bad = list(dict.fromkeys(bad))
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
        flies = min([m.rooms[c][5] for c in ('P', *r['cutters'].split()) if c in m.rooms], default=0.0)
        if high > min(flies, carriage) - air['free_up'] + 0.01:
            bad.append(f'{name}: a blank of {high:g} mm, and the spindle passes over {min(flies, carriage) - air["free_up"]:g} mm')  # fmt: skip
        for i, (f, to, box) in enumerate(blanks):
            others = [b[2] for j, b in enumerate(blanks) if j != i]
            for o in others:
                if max(o[1] - box[3], box[1] - o[3], o[2] - box[4], box[2] - o[4]) < WIDE:
                    bad.append(f'{name}, {f}: stands closer than {WIDE:g} mm to {o[0]}')
            touch = space.touches('Mill', f, to)
            if why := probing.enough(touch):
                bad.append(f'{name}, {f}: {why}, so the probe cannot find this blank')
            R = m.rooms['P']  # one end of a long blank is enough
            touch = [q for n, q in touch.items() if n != 'right' or 'left' not in touch or q[3] <= R[3] + 0.11]
            for c, L in [*((c, [neighbours.laid(q, to) for q in L]) for c, L in room[f][1].items()), ('P', touch)]:
                body, R = space.bodies('Mill', c), m.rooms[c]
                if any(q[1] < R[0] - 0.11 or q[2] < R[1] - 0.11 or q[3] > R[3] + 0.11 or q[4] > R[4] + 0.11 for q in L):
                    bad.append(f'{name}, {f}: {c} has to go where no axis has brought it')
                hit = neighbours.meets(L, 0.0, body, others, air['free_side'], air['free_up'])
                hit += neighbours.meets(L, 0.0, body, own, 0.2, P_['clear'] - 0.11)
                bad += [f'{name}, {f}: {c}, {a} is {low:g} mm too low beside {o}' for a, o, low in hit]
    return bad


def leaning(rows, clamps, work, thicker, what='pallet'):
    """Does every blank lean on a bar or on the stop, with a jaw that reaches it, and does every bar find its groove and its threads? The same rule as in verify (milling.clamp_places), for the pallets of both mills.
    A row that stands before no bar is pushed forwards into the air by its own clamps. That happened when all blanks in front of a row went to another machine and their bar went with them.
    """
    P_ = {r['name']: float(r['value']) for r in B.rd(D / 'Mill/inputs/pallet.csv')}
    size, bad, bars = {r['program']: [float(r[k]) for k in 'xyz'] for r in work}, [], C.defaultdict(list)
    whole = lambda v: abs(v - round(v)) < 1e-6  # noqa: E731
    half = P_['jaw_wide'] / 2
    for r in clamps:
        bars[r['pallet']].append(r)
    for r in rows:
        name, own, stop = f"{what} {r['pallet']}", {}, P_['stop_deep']
        for q in bars.pop(r['pallet'], ()):
            row, front, screws = float(q['row']), float(q['bar']), [float(u) for u in q['screws'].split()]
            if abs(row - stop) > 1e-6:
                bad.append(f'{name}: the row at {row:g} leans on no bar')
            stop = front
            step = (front - P_['bar_deep'] / 2 - P_['hole_first_v']) / P_['raster']
            C_ = [(u - P_['hole_first_u']) / P_['hole_each'] for u in screws]
            if not whole(step) or step < 0 or front > P_['wide']:
                bad.append(f'{name}: no groove for a bar at {front:g}')
            elif len(C_) < 5 or not all(whole(c) and 0 <= c < P_['holes'] and round(c - step) % P_['families'] == 0 for c in C_):  # fmt: skip
                bad.append(f'{name}: no threads for the bar at {front:g}')
            jaws = [(int(i), float(u)) for i, u in (w.split(':') for w in q['clamps'].split())]
            if len({u for _, u in jaws}) < len(jaws) or len(jaws) > P_['row_clamps']:
                bad.append(f'{name}: {len(jaws)} clamps in the bar at {front:g}')
            own[row] = front, jaws
        blanks = []
        for q in r['programs'].split('|'):
            f, _, at = q.partition('@')
            u, v, *turn = (float(w) for w in at.split(','))
            x, y, z = size[f]
            blanks.append((f, u, v, *((min(x, y), max(x, y)) if turn else (max(x, y), min(x, y))), z + thicker.get(f, 0.0)))  # fmt: skip
        for i, (f, u, v, a, b, high) in enumerate(blanks, 1):
            front, jaws = next((own[k] for k in own if abs(k - v) < 1e-6), (None, ()))
            if front is None:
                bad.append(f'{name}, {f}: stands behind no bar')
                continue
            if not P_['play'] - 1e-6 <= front - P_['bar_deep'] - v - b <= P_['stroke']:
                bad.append(f'{name}, {f}: a jaw would have to stand out {front - P_["bar_deep"] - v - b:.1f} mm')
            top = P_['board'] + high
            if r['empty_above'] != '1' and (top > 100 or v < 32 and top > 72):
                bad.append(f'{name}, {f}: is too high for the store')
            mine = [c for k, c in jaws if k == i]
            if not mine:
                bad.append(f'{name}, {f}: no clamp holds it')
            for c in mine:
                k = (c - P_['clamp_first']) / P_['clamp_each']
                on = u + half + 0.9 <= c <= u + a - half - 0.9 if a >= 2 * half + 2 else abs(c - u - a / 2) < 1.6
                other = any(o[2] == v and j != i and c + half + 0.5 > o[1] and c - half - 0.5 < o[1] + o[3] for j, o in enumerate(blanks, 1))  # fmt: skip
                if not whole(k) or not 0 <= k < P_['clamps'] or not on or other:
                    bad.append(f'{name}, {f}: the clamp at {c:g} misses it')
    return bad + [f'{what} {n} has bars and no blanks' for n in bars]


def enough(rows, clamps):
    """Are there bars for six pallets that follow each other, three in the cell and three that a person fills?"""
    have = next(int(float(r['pieces'])) for r in B.rd(D / 'Mill/inputs/more.csv') if r['item'] == 'bars with clamps')
    n = C.Counter(r['pallet'] for r in clamps)
    L = [n[r['pallet']] for r in rows]
    bad = [f"pallet {r['pallet']} has {n[r['pallet']]} bars, and pallets.csv says {r['bars']}" for r in rows if int(r['bars']) != n[r['pallet']]]  # fmt: skip
    return bad + [f"from pallet {rows[i]['pallet']} on, six pallets need {sum(L[i : i + 6])} bars, and there are {have}" for i in range(len(L)) if sum(L[i : i + 6]) > have]  # fmt: skip


def held():
    """leaning() for the pallets of the mill cell and for those that go on the bed of the long mill."""
    out = []
    for cell in ('Mill', 'LongMill'):
        p = D / cell / 'data'
        T = [B.rd(p / f'{n}.csv') for n in ('pallets', 'clamps', 'work')]
        f = p / 'flanks.csv'
        thicker = {r['program']: float(r['thicker'] or 0) for r in (B.rd(f) if f.exists() else ())}
        out += leaning(*T, thicker, 'pallet' if cell == 'Mill' else 'long mill, pallet')
    return out + enough(*plan()[:2])


def follow(rows, sheet, sides, work):
    """What is wrong with the ways of the pieces. sheet: which piece stands in which place of which pallet, sides: the order in which its sides have to be cut."""
    bad, way = [], C.defaultdict(list)
    side, size = {r['program']: r for r in sides}, {r['program']: r for r in work}
    job, put = {r['pallet']: int(r['job']) for r in rows}, {r['pallet']: r['programs'].split('|') for r in rows}
    seen = C.Counter()
    for r in sheet:
        L, i = put.get(r['pallet'], ()), int(r['place']) - 1
        if not 0 <= i < len(L):
            bad.append(f"pallet {r['pallet']} has no place {r['place']}, but a piece for it")
            continue
        f, _, at = L[i].partition('@')
        seen[r['pallet'], i] += 1
        if [float(v) for v in at.split(',')[:2]] != [float(r['u']), float(r['v'])] or size[f]['part'] != r['part']:
            bad.append(
                f"pallet {r['pallet']}, place {r['place']}: the sheet says {r['part']} at {r['u']}, {r['v']}, and the control program cuts {L[i]}"
            )
        way[r['piece'], size[f]['part']].append((int(r['pallet']), f))
    for p, L in put.items():
        bad += [
            f'pallet {p}, place {i + 1}: {seen[p, i]} pieces for one place' for i in range(len(L)) if seen[p, i] != 1
        ]
    if len({k[0] for k in way}) != len(way):
        bad.append('two parts have a piece with the same number')
    each = C.Counter()
    for (piece, _), L in way.items():
        L.sort()
        for (a, f), (b, g) in zip(L, L[1:]):
            if job[str(b)] - job[str(a)] < 2:
                bad.append(f'piece {piece}: {g} on pallet {b} comes before a person could take it off pallet {a}')
            if int(side[g]['stage']) < int(side[f]['stage']):
                bad.append(f'piece {piece}: {g} on pallet {b} has to be cut before {f} on pallet {a}')
        names = [f for _, f in L]
        bad += [
            f'piece {piece}: {f} comes before {side[f]["after"]}'
            for i, f in enumerate(names)
            if side[f]['after'] in names[i:]
        ]
        each.update(names)
    for f, n in each.items():
        if n != int(size[f]['pieces']):
            bad.append(f"{f} is cut {n} times, and the line needs {size[f]['pieces']}")
    known = C.defaultdict(set)
    for (_, part), L in way.items():
        known[part].add(frozenset(f for _, f in L))
    bad += [f'{part}: its pieces do not all get the same sides' for part, L in known.items() if len(L) != 1]
    return bad


def plan():
    p = D / 'Mill/data'
    return [B.rd(p / f'{n}.csv') for n in ('pallets', 'clamps', 'work')]


def ways():
    p = D / 'Mill/data'
    return [B.rd(p / f'{n}.csv') for n in ('pallets', 'sheet', 'sides', 'work')]


def times(rows, have):
    """The hours of the plan come from space.lasts(), with a mean way from blank to blank. Here they stand against what the control program needed for the same pallets."""
    P_ = {r['name']: float(r['value']) for r in B.rd(D / 'Mill/inputs/process.csv')}
    plan_ = sum(float(r['cut_s']) + int(r['blanks']) * P_['probe_s'] for r in rows)
    real = sum(float(r['seconds']) for r in have)
    if abs(plan_ / max(real, 1) - 1) <= NEAR:
        return []
    return [f'the plan counts {plan_ / 3600:.1f} h of moves, and the control program needs {real / 3600:.1f} h']


def check():
    q, bad = cells.load('Mill'), look(*plan()) + held() + follow(*ways())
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
    bad += times(plan()[0], have.values())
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

    def turned(L):  # a long blank with its corner where it was, and now it lies across the pallet and over its edge
        for r in L[0]:
            q = part(r)
            for k, (f, s, at) in enumerate(q):
                if at.count(',') == 1 and float(at.split(',')[1]) + float(size[f]['x']) > 250:
                    q[k] = f, s, at + ',90'
                    return put(r, q)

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
        'a blank that stands turned': turned,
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
    # what holds the blanks
    thicker = {r['program']: float(r['thicker'] or 0) for r in B.rd(D / 'Mill/data/flanks.csv')}
    plain = held()
    print(f'bars and clamps of both mills without a planted mistake: {len(plain)}', *plain[:3], sep='\n  ')
    three = next(p for p, n in C.Counter(r['pallet'] for r in clamps).items() if n > 2)
    bar = lambda L, k=1: [r for r in L[1] if r['pallet'] == three][k]  # noqa: E731
    first = lambda text, by: re.sub(r':(\d+)', lambda m: f':{int(m[1]) + by}', text, count=1)  # noqa: E731

    def idle(L):  # a bar without clamps, as a plan has one when the blanks in front of it went to another machine
        if there := next((r for r in L[1] if not r['clamps']), None):
            return there
        q, r = bar(L, 0), next(r for r in L[0] if r['pallet'] == three)
        places = r['programs'].split('|')
        keep = [n for n, f in enumerate(places, 1) if float(f.split('@')[1].split(',')[1]) != float(q['row'])]
        r.update(programs='|'.join(places[n - 1] for n in keep))
        q.update(clamps='')
        for c in L[1]:  # the places that stay have other numbers now
            if c['pallet'] == three and c['clamps']:
                own = [w.split(':') for w in c['clamps'].split()]
                c.update(clamps=' '.join(f'{keep.index(int(n)) + 1}:{u}' for n, u in own))
        return q

    L = copy.deepcopy([rows, clamps, work])
    idle(L)
    seen.append(not leaning(*L, thicker))
    print(f"  {'yes' if seen[-1] else 'NO '} a bar without clamps in front of a row is no mistake")
    for what, change in {
        'a bar taken away in front of a row': lambda L: L[1].remove(bar(L, 0)),
        'a bar without clamps taken away in front of a row': lambda L: L[1].remove(idle(L)),
        'a bar 2 mm beside its groove': lambda L: bar(L).update(bar=f"{float(bar(L)['bar']) + 2:g}"),
        'a bar that has lost its clamps': lambda L: bar(L).update(clamps=''),
        'the screws of a bar in the columns of another one': lambda L: bar(L).update(screws=' '.join(str(int(u) + 20) for u in bar(L)['screws'].split())),  # fmt: skip
        'a clamp 10 mm beside its place': lambda L: bar(L).update(clamps=first(bar(L)['clamps'], 10)),
        'six pallets with more bars than there are': lambda L: [L[1].append(dict(r, pallet=p)) for r in L[1][:3] for p in ('200', '201')],  # fmt: skip
        'two clamps in one place': lambda L: bar(L).update(clamps=bar(L)['clamps'] + ' ' + bar(L)['clamps'].split()[0]),
        'a blank that is 6 mm thinner than its row': lambda L: [r.update(y=str(float(r['y']) - 6), x=str(float(r['x']) - 6)) for r in L[2]],  # fmt: skip
    }.items():
        L = copy.deepcopy([rows, clamps, work])
        change(L)
        got = enough(*L[:2]) if what.startswith('six') else leaning(*L, thicker)
        seen.append(len(got) > len(plain))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {len(got) - len(plain)} more")
    # pieces on their way from pallet to pallet
    L = ways()
    plain = follow(*L)
    print(f'the ways of the pieces without a planted mistake: {len(plain)}', *plain[:3], sep='\n  ')
    many = C.Counter(r['piece'] for r in L[1])
    who = next(n for n, k in many.items() if k > 2)
    own = lambda S: sorted((r for r in S if r['piece'] == who), key=lambda r: int(r['pallet']))  # noqa: E731

    def swap(L):  # the pallets with its first and its last side change their places in the line
        a, b = own(L[1])[0]['pallet'], own(L[1])[-1]['pallet']
        for r in (*L[0], *L[1]):
            r['pallet'] = {a: b, b: a}.get(r['pallet'], r['pallet'])
        r, s = (next(r for r in L[0] if r['pallet'] == p) for p in (a, b))
        r['job'], s['job'] = s['job'], r['job']

    def soon(L):  # the pallet with its second side comes with the job of its first one
        a, b = (next(r for r in L[0] if r['pallet'] == q['pallet']) for q in own(L[1])[:2])
        b['job'] = a['job']

    for what, change in {
        'the last side of a piece comes first': swap,
        'the second side comes in the same job': soon,
        'nobody says which piece belongs to a place': lambda L: L[1].remove(own(L[1])[1]),
        'a side that nobody cuts': lambda L: (
            L[1].remove(own(L[1])[-1]),
            L[0].remove(next(r for r in L[0] if r['pallet'] == own(ways()[1])[-1]['pallet'])),
        ),
        'one number for two pieces': lambda L: [r.update(piece=who) for r in L[1] if r['piece'] == str(int(who) + 1)],
        'two pieces change their places on the sheet': lambda L: [
            r.update(u=str(float(r['u']) + 40)) for r in own(L[1])[:1]
        ],
    }.items():
        L = copy.deepcopy(ways())
        change(L)
        got = follow(*L)
        seen.append(len(got) > len(plain))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {len(got) - len(plain)} more")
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
    spots = space.spots
    f = rows[0]['programs'].split('@')[0]
    for what, new in (
        ('a blank without a flat face at its ends', dict(x0='', x1='', y0='', y1='')),
        ('a blank that nobody has looked at for the probe', None),
        ('a face that the probe finds 60 mm beside the blank', dict(x0='', x1='', top='-60:-60')),
    ):
        have = {k: (r | (new or {}), s) for k, (r, s) in spots().items() if new or k != f}
        space.spots = lambda have=have: have
        got = look(rows, clamps, work)
        seen.append(len(got) > len(none))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {len(got) - len(none)} more")
    space.spots = spots
    ran = B.rd(OUT)
    for what, L in (
        ('the plan counts half of the time', [r | dict(cut_s=float(r['cut_s']) / 2) for r in rows]),
        ('the plan forgets the probe', [r | dict(blanks=0) for r in rows]),
    ):
        seen.append(bool(times(L, ran)))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}")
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
    with cf.ProcessPoolExecutor(int(os.environ.get("WORKERS", 4))) as ex:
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
