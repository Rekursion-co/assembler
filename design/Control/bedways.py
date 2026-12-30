"""Runs every load of the long mill through the control program, with the real milling programs, and follows every piece from load to load.

python bedways.py DESIGN [load ...]  runs the loads and writes cells/bedways.csv. DESIGN: a design folder that holds the milling programs. They are not in the repository (finding F04)
python bedways.py --check            without the programs: was each load of the newest plan run, by the newest reader, and without a fault? And is the way of each piece right?
python bedways.py --test             plants mistakes in the tables and in the loads, and each has to be noticed

The run asks longbed.rows(), the same function that the machine asks when a job begins: the probe finds each blank, each cutter and each angle head passes all blanks and clamps,
and no axis leaves the room in which its list was played. The other half reads design/LongMill/data/sheet.csv, which tells a person which piece lies where,
and compares it with what the control program cuts there: is each side cut once, on the right piece, lying the right way round, in an order that sides.csv allows?
The planner of the bed keeps this order by itself (design/LongMill/src/plan.py). This look takes nothing from it, only its tables. pallets.py does the same for the mill cell.
A load lies on the whole bed, so its pieces may come back in the next load. A pallet is filled while the load before it is cut. Its pieces cannot lie in that load.
"""

import collections as C, copy, inspect, os, pathlib, sys, zlib

import build_cells as B, cells, disc, ends, jobs, longbed, pallets, track

P, OUT = B.D / 'LongMill/data', B.H / 'cells/bedways.csv'
NAMES = 'loads_of_the_bed', 'bed_clamps', 'pallets', 'sheet', 'sides', 'halves', 'work'


def tables():
    return {n: B.rd(P / f'{n}.csv') for n in NAMES}


def run(job):
    """One load, by the function that the machine itself uses: every way of the probe, of the cutters and of the angle heads."""
    (name, key, par), folder = job
    q = cells.load('LongMill')
    try:
        moves, why = cells.unplayed(q, 'LongMill', dict(list=key, par=par | dict(nc=folder)))
    except ValueError as e:
        return dict(name=name, points=0, seconds=0, fault=str(e))
    L = [m['way'] for m in moves if 'way' in m]
    seconds = sum(track.Track(w['names'], w['points'], w['feeds'], w['accel'], w['corner']).seconds for w in L)
    return dict(
        name=name, points=sum(len(w['points']) for w in L), seconds=round(seconds), fault=why and f'{name}: {why}'
    )


def marks(q):
    """{load: sign}: its blanks and clamps, the programs themselves, the room of its list, and every line that decides what a program becomes."""
    crc = {r['program']: r['crc'] for r in B.rd(P / 'room.csv')} | {r['program']: r['heads'] for r in B.rd(P / 'end_holes.csv')}  # fmt: skip
    v = {k: w for k, w in q['values'].items() if k not in ('wear_h_steel', 'wear_h_soft')}
    axes = [(a, z['limits'], z['v'], z['a']) for a, z in sorted(q['units']['LongMill'].items()) if a[-2:] in ('/X', '/Y', '/Z')]  # fmt: skip
    text = pallets.reader() + inspect.getsource(ends) + inspect.getsource(longbed) + repr((sorted(v.items()), axes))
    base, lists, out = zlib.crc32(text.encode()), {}, {}
    for name, key, par, *_ in q['work']:
        if key not in lists:
            lists[key] = zlib.crc32(repr([q['lists'][n] for n in longbed.of(q, key)]).encode())
        what = [par.get(k) for k in ('metal', 'order', 'cutters', 'programs', 'thicker', 'bars', 'touch', 'up', 'stands')]  # fmt: skip
        own_ = [crc.get(f) for p in par['programs'] for f in p.partition('@')[0].split('+')]
        out[name] = f'{zlib.crc32(repr((key, lists[key], what, own_)).encode(), base):08x}'
    return out


def check(q=None, runs=None):
    """Was all that is planned now run, and without a fault?"""
    bad, have = [], {r['name']: r for r in runs or (B.rd(OUT) if OUT.exists() else [])}
    want = marks(q or cells.load('LongMill'))
    for n, sign in want.items():
        if n not in have:
            bad.append(f'{n} was never run with its real programs')
        elif have[n]['sign'] != sign:
            bad.append(f'{n} was run with other programs, another reader or at other places')
        elif have[n]['fault']:
            bad.append(have[n]['fault'])
    return bad + [f'{n} is not in the plan' for n in have if n not in want]


class Plan:
    """What of_the_load() of build_cells.py asks for."""

    def __init__(s, T):
        s.T, s.said = T, []

    def bed(s, name):
        return s.T[name]

    def wrong(s, text):
        s.said.append(text)


def look(T):
    t, work = Plan(T), {r['program']: r for r in T['work']}
    size = {f: (float(r['x']), float(r['y'])) for f, r in work.items()}
    side, twice = {r['program']: r for r in T['sides']}, {r['program'] for r in T['halves']}
    # what is not in sides.csv: outlines come before holes
    side = {f: side.get(f) or dict(stage='3' if r['kind'] == 'outline' else '4', after='') for f, r in work.items()}
    lies, way, metal = {}, C.defaultdict(list), {}
    for r in T['loads_of_the_bed']:
        n = int(r['load'])
        metal[n] = r['metal']
        for f, at in B.of_the_load(t, r, size):
            one = f.split('+')[0]
            spot, _, pallet = at.partition('@')
            if pallet or r['stands'] != 'end':
                block = (*size[one], 1.0)
                to, turn = longbed.lies('', f, at, block, 0.0)[0], longbed.turned(f, at, block)
                x, y = (min(a, b) for a, b in zip(to(0.0, 0.0), to(*block[:2])))
            else:  # a bar that stands with its ends to the drills
                (x, y), turn = (float(v) for v in spot.split(',')[:2]), None
            key = n, f, longbed.half(at), round(x), round(y)
            lies[key] = turn, bool(pallet)
    bad, open_ = t.said, dict(lies)
    for r in T['sheet']:
        n, (f, _, half) = int(r['load']), r['program'].partition('#')
        name = f"load {n}, piece {r['piece']}: {f}"
        near = [k for k in open_ if k[:2] == (n, f) and abs(k[3] - float(r['x'])) <= 1 and abs(k[4] - float(r['y'])) <= 1]  # fmt: skip
        want = int(half or 1) if f in twice else 0
        k = next((k for k in near if k[2] == want), None)
        if not k:
            bad.append(f'{name} at {r["x"]}, {r["y"]} is on the sheet, and the control program does not cut it there')
            continue
        turn, pallet = open_.pop(k)
        if turn is not None and turn != int(r['turned']):
            bad.append(f'{name} lies turned by {r["turned"]} degrees on the sheet, and the control program cuts it as if by {turn}')  # fmt: skip
        if work[f.split('+')[0]]['part'] != r['part'] or work[f.split('+')[0]]['metal'] not in (metal[n], ''):
            bad.append(f'{name} is not a side of {r["part"]}, or of another metal than its load')
        way[r['piece'], r['part']].append((n, [(q, want) for q in f.split('+')], pallet))
    bad += [f'load {k[0]}: nobody says which piece {k[1]} is' for k in open_]
    if len({k[0] for k in way}) != len(way):
        bad.append('two parts have a piece with the same number')
    each, sets = C.Counter(), C.defaultdict(set)
    for (piece, part), L in way.items():
        L.sort(key=lambda q: q[0])
        for (a, _, _), (b, _, pallet) in zip(L, L[1:]):
            if a == b:
                bad.append(f'piece {piece} lies twice in load {a}')
            elif pallet and b - a < 2:
                bad.append(f'piece {piece} lies on a pallet of load {b}, which is filled while load {a} still has it')
        names = [f for _, F, _ in L for f in F]
        for i, (f, _) in enumerate(names):
            for g, _ in names[:i]:
                if int(side[g]['stage']) > int(side[f]['stage']):
                    bad.append(f'piece {piece}: {f} has to be cut before {g}')
            if side[f]['after'] and side[f]['after'] in {g for g, _ in names[i:]}:
                bad.append(f'piece {piece}: {f} comes before {side[f]["after"]}')
        each.update(names)
        sets[part].add(frozenset(names))
    for (f, half), n in each.items():
        if n != int(work[f]['pieces']):
            bad.append(f"{f}{f', half {half}' if half else ''} is cut {n} times, and the line needs {work[f]['pieces']}")  # fmt: skip
    for f in twice:
        need = {(f, int(r['half'])) for r in T['halves'] if r['program'] == f and int(r['holes'])}
        if (got := {k for k in each if k[0] == f}) and got != need:
            bad.append(f'{f}: not every half of it that has holes is drilled')
    bad += [f'{p}: its pieces do not all get the same sides' for p, q in sets.items() if len(q) != 1]
    return bad, len(lies), len(way)


def test():
    T = tables()
    none = look(T)[0]
    print(f'without a planted one: {len(none)}', *none[:3], sep='\n  ')
    many = C.Counter(r['piece'] for r in T['sheet'])
    stages = C.defaultdict(list)
    for r in T['sheet']:
        stages[r['piece']].append(r['stage'])
    who = next(p for p, n in many.items() if n > 2 and stages[p][0] != stages[p][-1])
    own = lambda L: sorted((r for r in L['sheet'] if r['piece'] == who), key=lambda r: int(r['load']))  # noqa: E731
    lying = lambda L, kind: next(
        r for r in L['sheet'] if r['lies'].startswith(kind) and '#' not in r['program']
    )  # noqa: E731

    def swap(L):
        a, b = own(L)[0]['load'], own(L)[-1]['load']
        for n in ('loads_of_the_bed', 'bed_clamps', 'sheet'):
            for r in L[n]:
                r['load'] = {a: b, b: a}.get(r['load'], r['load'])

    def close(L):  # a pallet comes one load after the one that still has its piece
        for r in L['sheet']:
            if r['lies'].startswith('pallet') and r['side'][0] != '1':
                q = [w for w in L['sheet'] if w['piece'] == r['piece'] and int(w['load']) < int(r['load'])]
                if q and int(r['load']) - (a := max(int(w['load']) for w in q)) >= 2:
                    b, c = r['load'], str(a + 1)
                    for n in ('loads_of_the_bed', 'bed_clamps', 'sheet'):
                        for w in L[n]:
                            w['load'] = {b: c, c: b}.get(w['load'], w['load'])
                    return

    def other(L):  # both pieces of the same size, so nobody would see it at the blank
        a, b = L['sheet'][:2]
        a['piece'], b['piece'] = b['piece'], a['piece']

    def half(L):
        r = next(r for r in L['sheet'] if r['program'].endswith('#2'))
        L['sheet'].remove(r)
        q = next(q for q in L['loads_of_the_bed'] if q['load'] == r['load'])
        q['programs'] = '|'.join(p for p in q['programs'].split('|') if not p.startswith(r['program'][:-2] + '@'))

    seen = []
    for what, change in {
        'the last side of a piece comes first': swap,
        'a pallet is filled while its piece still lies on the bed': close,
        'a blank turned by half a turn': lambda L: lying(L, 'clamps').update(turned='270'),
        'a blank on a pallet the other way round': lambda L: lying(L, 'pallet').update(turned='180' if lying(L, 'pallet')['turned'] == '90' else '90'),  # fmt: skip
        'a blank 20 mm beside its place on the sheet': lambda L: lying(L, 'clamps').update(x=str(float(lying(L, 'clamps')['x']) + 20)),  # fmt: skip
        'a pallet at another place than the load says': lambda L: next(r for r in L['bed_clamps'] if r['what'].startswith('pallet')).update(y='900'),  # fmt: skip
        'a side that nobody cuts': lambda L: L['sheet'].remove(own(L)[-1]),
        'two parts change their numbers': other,
        'one number for two pieces': lambda L: [r.update(piece=who) for r in L['sheet'] if r['piece'] == next(p for p in many if p != who)],  # fmt: skip
        'the second half of a bar is forgotten': half,
        'steel in a load of aluminium': lambda L: L['loads_of_the_bed'][0].update(metal='soft' if L['loads_of_the_bed'][0]['metal'] == 'steel' else 'steel'),  # fmt: skip
    }.items():
        L = copy.deepcopy(T)
        change(L)
        got = look(L)[0]
        seen.append(len(got) > len(none))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {len(got) - len(none)} more, {got[0] if got else ''}")
    q = cells.load('LongMill')
    runs = [dict(name=n, sign=s, fault='') for n, s in marks(q).items()]  # as if all had been run
    print(f'  loads as they were run: {len(check(q, runs))} faults')
    par = lambda q: q['work'][-1][2]  # noqa: E731
    first = lambda q, f: par(q)['programs'].__setitem__(0, f(par(q)['programs'][0]))  # noqa: E731
    for what, change in {
        'a load that was never run': lambda q, L: L.pop(),
        'a load that is no longer planned': lambda q, L: q['work'].pop(),
        'a load with a fault': lambda q, L: L[-1].update(fault='the shank comes too low'),
        'a blank that lies at another place since': lambda q, L: first(q, lambda p: p.replace('@', '@1')),
        'a clamp that is 3 mm higher since': lambda q, L: par(q)['bars'][0].__setitem__(5, par(q)['bars'][0][5] + 3),
        'a cutter that comes in another order': lambda q, L: par(q)['order'].reverse(),
        'a longer cutter': lambda q, L: q['values']['cutters'].update({k: [w[0] + 5, *w[1:]] for k, w in q['values']['cutters'].items()}),  # fmt: skip
        'the list of a height was played anew': lambda q, L: [r[3].update({k: r[3][k] + 1}) for r in q['lists'][longbed.of(q, q['work'][-1][1])[0]] for k in r[3]],  # fmt: skip
    }.items():
        q2, L = copy.deepcopy(q), copy.deepcopy(runs)
        change(q2, L)
        seen.append(bool(got := check(q2, L)))
        print(f"  {'yes' if seen[-1] else 'NO '} {what}: {len(got)} loads, {got[0] if got else ''}")
    # without programs: each cutter comes from the disc, is measured, and goes back
    dry = dict(list='bed at 130 mm', par=dict(metal='alu', rpm=6000, dry=True, cutters=['E10', 'D3.3'], programs=[]))
    for what, change in {
        '': lambda B: None,
        'between two cutters the bridge goes where nobody has played': lambda B: B.update(turns=B['turns'] - 30),
        'the bridge comes to the bed from a place that nobody has played': lambda B: B['front'][3].update({k: z + 9 for k, z in B['front'][3].items()}),  # fmt: skip
    }.items():
        q2 = cells._load.__wrapped__('LongMill', None)  # a fresh one, because the lists of the other were changed above
        change(longbed.blocks(q2, dry['list']))
        why = cells.unplayed(q2, 'LongMill', dry)[1]
        if what:
            seen.append(bool(why))
            print(f"  {'yes' if seen[-1] else 'NO '} {what}: {why[:120]}")
        else:
            none = none or [why] * bool(why)
            print(f'  a dry load: {why}')
    print(f'bedways.py: {sum(seen)} of {len(seen)} planted mistakes noticed')
    return none or not all(seen)


def main():
    if '--test' in sys.argv:
        return bool(test())
    bad, n, pieces = look(tables())
    print(f'bedways.py: {n} blanks of {pieces} pieces, {len(bad)} faults', *bad[:8], sep='\n  ')
    if '--check' in sys.argv:
        old = check()
        print(f'  {len(old)} loads are not in order', *old[:8], sep='\n  ')
        return bool(bad or old)
    if len(sys.argv) < 2:
        return print(__doc__) or bool(bad)
    import concurrent.futures as cf

    q, folder, only = cells.load('LongMill'), str(pathlib.Path(sys.argv[1]) / 'LongMill'), sys.argv[2:]
    work = [w[:3] for w in q['work'] if not only or w[0].split()[1] in only]
    with cf.ProcessPoolExecutor(int(os.environ.get('WORKERS', 4))) as ex:
        R = list(ex.map(run, [(w, folder) for w in work]))
    wrong = [r for r in R if r['fault']]
    print(f"{len(R)} loads, {sum(r['points'] for r in R)} points, {sum(r['seconds'] for r in R) / 3600:.1f} h of moves, {len(wrong)} with a fault")  # fmt: skip
    for r in wrong if only else wrong[:20]:
        print('  ', r['fault'][:300])
    if not only:
        sign = marks(q)
        OUT.write_text(disc.text([dict(name=r['name'], sign=sign[r['name']], points=r['points'], seconds=r['seconds'], fault=r['fault']) for r in R]), encoding='utf-8', newline='')  # fmt: skip
    return bool(bad or wrong)


if __name__ == '__main__':
    sys.exit(main())
