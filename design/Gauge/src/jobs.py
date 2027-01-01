"""What the gauge cell can do for every made part of the line. Writes data/jobs.csv and data/proved.csv.

python design/Gauge/src/jobs.py [--procs 2] [--every 97] [--fresh] [--no-proof] [--check [--share 1/3]] [--play] [--lists [folder [part ...]]] [--test]. Every different
part gets its list of moves from plan.py, and proof.py replays the list over the true shape. That is some hours of one processor for the whole line.
What was found is kept outside the project under the content of the shape, the tables of the cell and the programs, so a second run only repeats what has
changed. Times in inputs/process.csv change no move, so they do not count there. --every takes each n-th list by name, a sample that nobody has
chosen, --fresh forgets what was kept. --check says whether the saved tables are those of today, without proving again. The hardest lists are saved in
data/worst_moves.csv and data/worst_pieces.csv, and --play sends them through design/src/cellclash.py too.
--share lets several computers check, each one its part.

--lists writes the lists for the control program into design/Gauge/lists or another folder, two files for each: <list>.csv has the columns of data/moves.csv,
feed, the mm/s on a way that cuts, size, the line of design/Parts/inspection.csv for which a touch is made, and raised, the mm that the part stays over
the ring from this row on, so that the height of the arm sets the chamfer. <list>.pieces.csv has the columns of data/pieces.csv. A list is only written if data/proved.csv has the sum of
these two files, and was proved with the tables and programs of today. --test plants faults there.

takes: yes if the cell breaks all edges but a few millimetres and measures all sizes that the inspection plan asks for. partly if something stays for a person.
"""

import collections as C
import concurrent.futures as cf
import contextlib
import csv
import hashlib
import io
import json
import pathlib
import sys
import tempfile
import time
import traceback

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME / 'src'))  # every cell has a file cell.py, and this one has to come first
JOBS, PROVED = HOME / 'data/jobs.csv', HOME / 'data/proved.csv'
OTHER = 'it is not the list that was proved'
WORST = {'data/moves.csv': 'data/worst_moves.csv', 'data/pieces.csv': 'data/worst_pieces.csv'}
FEW, SHARE = 3.0, 0.01  # mm and share of the edges that may stay without calling the part partly done. Assumption
KEEP = pathlib.Path(tempfile.gettempdir()) / 'assembler_gauge_jobs'
PLANNER, CELL = ('src/plan.py', 'src/posed.py', 'src/steady.py'), (
    'src/cell.py',
    'data/shapes.csv',
    'data/parts.csv',
    'data/axes.csv',
    'data/around.csv',
)
TESTS = 'src/proof.py', 'data/loops.csv'


def keep_in(folder):
    """The start of each helper process."""
    global KEEP
    KEEP = folder
    # On Linux a helper gets the search path that the first process has by now, with the other cells in front. Every cell has a file cell.py
    sys.path.insert(0, str(HOME / 'src'))


def save(path, what):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(what), encoding='utf8')


def text(paths, read=None):
    """read: gives the text of a file of another version of the project, for added.py."""
    if read:
        return ''.join(read(p) for p in paths)
    return ''.join((HOME / p).read_text(encoding='utf-8-sig') for p in paths if (HOME / p).exists())


def digest(*parts):
    return hashlib.sha256('|'.join(parts).encode()).hexdigest()[:24]


def pieces_of(read=None):
    """Two pieces of programs of which planner and proof need only these: which sizes the cell takes, and how a part may lie."""
    cut = lambda path, begin, end: text([path], read).split(begin)[1].split(end)[0]  # noqa: E731
    return cut('src/work.py', '\ndef errors(', '\ndef kind('), cut('src/shapes.py', '\ndef lays(', '\ndef outside(')


def playing(code):
    """design/src/cellclash.py without what no proof uses: how the cell stands still, its screws, what holds its parts, and the planted faults at the end."""
    begin, rest = code.split('\ndef standing(')
    return begin + rest.split('\ndef piece(')[1].split('\ndef test(')[0]


def numbers_read(process, read=None):
    """The lines of inputs/process.csv that planner or proof read. Times and prices are read by pace.py and work.py only."""
    code = text(PLANNER + CELL[:1] + TESTS[:1], read) + ''.join(pieces_of(read))
    return ';'.join(
        f'{q["name"]}={q["value"]}' for q in csv.DictReader(io.StringIO(process)) if f"'{q['name']}'" in code
    )


def sums(process, read=None):
    """Of all that a plan hangs on, of all that a proof hangs on besides its list, and of both."""
    numbers = numbers_read(process, read)
    plan = digest(text(PLANNER, read), *pieces_of(read), numbers, text(CELL, read))
    # the planted faults at the end of proof.py and cellclash.py do not change what a proof says
    proof = digest(numbers, text(CELL, read), *(q.split('\ndef put(')[0] for q in (text(TESTS[:1], read), text(TESTS[1:], read))), playing(text(['../src/cellclash.py'], read)))  # fmt: skip
    return plan, proof, digest(plan, proof)[:12]


CODE, TEST, TABLES = sums(text(['inputs/process.csv']))
sys.path.insert(1, str(HOME.parent / 'src'))
STAGE = None


def plan_name(key, form, sizes, code=None):
    return f'{digest("plan 2", code or CODE, key, json.dumps(form), repr([(q.no, q.key) for q in sizes]))}.json'


def proof_name(q, form, test=None):
    return f'{digest("proof 3", test or TEST, digest(json.dumps(q["rows"]), json.dumps(q["pieces"])), json.dumps(form))}.json'


def planned(key):
    """The plan of one list in numbers. Kept by its content."""
    import plan
    import shapes

    form = plan.tables()[1][key[:-1]]
    sizes = plan.all_sizes(key)
    p = KEEP / plan_name(key, form, sizes)
    if p.exists():
        return json.loads(p.read_text(encoding='utf8'))
    metal = dict(a='aluminium', s='steel')[key[-1]]
    began = time.process_time()
    try:
        q = plan.best(key, shapes.body_of(form), metal, sizes)
    except plan.No as e:
        out = dict(key=key, why=str(e))
    except Exception:
        # not kept: a full memory is no fault of the list
        return dict(key=key, why='FAULT ' + traceback.format_exc().splitlines()[-1], cpu=0)
    else:
        side = q.A.rims()
        up = sum(c[3] - c[2] for c in q.corners)
        out = dict(key=key, why='', lies=q.lies, metal=metal, size=[round(float(v), 2) for v in q.A.size], kg=round(q.A.kg(), 3), edges=round(float(q.total), 1),
                   cone=round(float(q.reached['edges']), 1), brush=round(float(q.reached['corners']), 1), rims=round(side, 1), upright=round(float(up), 1),
                   under=round(float(sum(e.length for _, e in q.left)), 1), note='; '.join(q.why), sizes=[list(v.key) for v in q.done_sizes],
                   touches=q.p.touches, holes=len(q.felt), regrips=q.regrips, rows=q.p.rows, pieces=q.p.sizes, meant={str(k): ' '.join(v.no for v in L) for k, L in q.p.meant.items()}, raised={str(k): v for k, v in q.p.raised.items()})  # fmt: skip
    out['cpu'] = round(time.process_time() - began, 1)
    save(p, out)
    return out


def numbers(r):
    """What the proof has seen, as numbers that can be kept."""
    return dict(places=r.places, edges=round(float(r.total), 1), cone=round(float(r.done), 1), brush=round(float(r.brushed), 1), narrow=round(float(r.narrow), 2), wide=round(float(r.wide), 2), friction=round(float(getattr(r, 'safe', 0)), 1), across=[[float(k), v] for k, v in r.wide_as.items()], down=[[float(k), v] for k, v in r.high_as.items()], bad=r.bad)  # fmt: skip


def proved(key, q):
    """The proof of one list in numbers. Kept by the content of the list and of the proof."""
    global STAGE
    import plan
    import proof

    form = plan.tables()[1][key[:-1]]
    sum_ = digest(json.dumps(q['rows']), json.dumps(q['pieces']))
    p = KEEP / proof_name(q, form)
    if p.exists():
        return json.loads(p.read_text(encoding='utf8'))
    STAGE = STAGE or proof.Stage()
    began = time.process_time()
    try:
        out = numbers(proof.Replay(STAGE, q['rows'], q['pieces'], proof.Solid(form), q['lies'], q['metal']))
    except Exception:
        return dict(bad=['FAULT ' + traceback.format_exc().splitlines()[-1]], places=0, sum=sum_[:12], cpu=0)
    out |= dict(sum=sum_[:12], cpu=round(time.process_time() - began, 1))
    save(p, out)
    return out


def claims(q, r):
    """Is less done than the plan says?"""
    if 'edges' not in r:
        return []
    bad, slack = [], 1.5 + 0.01 * q['edges']
    done = q['cone'] + q['brush'], r['cone'] + r['brush']
    left = q['edges'] - done[0], r['edges'] - done[1]
    # edges that the plan does not know, for example where two bores meet, have their own limit below
    if left[1] > left[0] + slack and done[1] < done[0] - 1.5:
        bad.append(f'4 the plan leaves {left[0]:.0f} mm of the edges, but {left[1]:.0f} are not broken')
    if r['edges'] > q['edges'] + 4 + slack:
        bad.append(f'4 the plan knows {q["edges"]:.0f} mm of edges, there are {r["edges"]:.0f}')
    for kind, _, size, *_ in q['sizes']:
        see, off, two = dict(bore=(r['across'], 0.11, 1), depth=(r['down'], 0.2, 2), flat=(r['down'], 0.01, 1))[kind]
        got = two * max((v for k, v in see if abs(k - (0.0 if kind == 'flat' else float(size))) < off), default=0)
        if got < 8:
            bad.append(f'5 the plan counts the {kind} {size}, but it has only {got} touches')
    return bad


def one(job):
    key, proof = job
    q = planned(key)
    r = proved(key, q) if proof and not q['why'] else None
    if r:
        r['bad'] = r['bad'] + claims(q, r)
    return key, q, r


def by_hand():
    """Seconds that people spend on the edges and on the look at each job in the plan of the line, the jobs of each part, and the seconds of
    a part that the plan knows only as one of its small added parts."""
    sys.path.insert(0, str(HOME.parent / 'src'))
    import schedule

    D = schedule.data()
    h = schedule.run(D, schedule.alt(), log='by hand')
    own, jobs = {}, C.defaultdict(list)
    for m, path in [(m.name, m) for m in sorted((HOME.parent / 'Machines').iterdir())] + [
        ('SYSTEM', HOME.parent / 'Frame')
    ]:
        for r in schedule.rd(path / 'parts.csv'):
            for i in r['ids'].split():
                own[m, i] = f'{"Frame" if m == "SYSTEM" else m}_{r["no"]}'
    for i, x in D[1].items():
        t = x['part'].split('/')[-1].strip()
        n = own.get((x['module'], t)) or own.get((x['module'], t.split('#')[0]))
        if i in h and n:
            jobs[n].append(i)
    return h, jobs, next(v for k, v in h.items() if k.startswith('X'))


def files(q):
    """The two texts of a list for the control program."""
    import pace

    out = []
    moves = [dict(r, feed=v, size=q['meant'].get(str(r['step']), ''), raised=q['raised'].get(str(r['step']), '')) for r, v in zip(q['rows'], pace.feeds(q['rows'], q['metal']))]  # fmt: skip
    for L in (moves, q['pieces']):
        f = io.StringIO()
        w = csv.DictWriter(f, list(L[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(L)
        out.append(f.getvalue())
    return out


def sum_of(moves, pieces):
    return hashlib.sha256(f'{moves}|{pieces}'.encode()).hexdigest()[:12]


def table(path):
    with open(path, encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def refused(row, moves, pieces, tables=TABLES):
    """Why this list must not be given to the cell, or an empty text. row: its line in data/proved.csv."""
    if row is None:
        return 'it has not been proved'
    if row['faults']:
        return 'its proof found a fault'
    if row['tables'] != tables:
        return 'the cell or its programs have changed since it was proved'
    return '' if row['sum'] == sum_of(moves, pieces) else OTHER


def lists(folder, parts, procs):
    """Writes the lists of these parts, or of all parts that the cell takes."""
    want = sorted({r['list'] for r in table(JOBS) if r['list'] and (not parts or r['part'] in parts)})
    know, big, no = {r['list']: r for r in table(PROVED)}, 0, 0
    folder.mkdir(parents=True, exist_ok=True)
    with cf.ProcessPoolExecutor(procs, initializer=keep_in, initargs=(KEEP,)) as pool:
        for k, q in zip(want, pool.map(planned, want, chunksize=4)):
            text_ = ['', ''] if q['why'] else files(q)
            why = q['why'] or refused(know.get(k), *text_)
            for name, t in zip((f'{k}.csv', f'{k}.pieces.csv'), text_):
                if why:
                    (folder / name).unlink(missing_ok=True)  # an old one must not stay
                else:
                    (folder / name).write_text(t, encoding='utf8', newline='\n')
                    big += len(t)
            if why:
                no += 1
                print(f'{k}: {why}')
    print(f'{len(want) - no} lists in {folder}, {big / 1e6:.0f} MB, {no} refused')
    return bool(no or not want)


def test():
    """Plants faults in one list and in the tables. Each has to be noticed, and a new time must not make a proved list worthless."""
    process = text(['inputs/process.csv'])

    def other(name):
        L = process.split('\n')
        i = next(i for i, v in enumerate(L) if v.startswith(name + ','))
        v = L[i].split(',')
        L[i] = ','.join([v[0], f'{float(v[1]) * 1.1:g}', *v[2:]])
        return sums('\n'.join(L))[2]

    # two short lists, to be quick
    key, more = (
        r['list']
        for r in sorted(table(PROVED), key=lambda r: (float(r['cone_mm']) < 1, int(r['moves']), r['list']))[:2]
    )
    q = planned(key)
    m, p = files(q)
    row = dict(faults='', tables=TABLES, sum=sum_of(m, p))
    line = m.split('\n')
    i = next(i for i, v in enumerate(line) if 'along the edge' in v)
    edge = '\n'.join([*line[:i], line[i].replace('X=', 'X=1'), *line[i + 1 :]])
    fast = '\n'.join([*line[:i], line[i] + '0', *line[i + 1 :]])
    csv.field_size_limit(10**7)
    # the piece with the fewest boxes, and a twentieth of the positions, to be quick
    hard = min(table(HOME / WORST['data/pieces.csv']), key=lambda r: (r['bodies'].count('|'), r['motor']))['motor']
    low = lambda r: dict(r, to='Z=-108') if r['what'] == 'up' else r  # noqa: E731

    def checked(lists_, **column):
        """What --check says when these lists come out here, and a column of data/jobs.csv does too."""
        saved = [r for r in table(JOBS) if r['list'] in lists_]
        now = [r | {k: f(r[k]) for k, f in column.items()} for r in saved]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            bad = told(now, saved, lists_, list(lists_))
        return said.getvalue().strip().split('\n')[-1] if bad else ''

    def moved(q, what, **to):
        """The same list with another place in its first move of this name."""
        q = json.loads(json.dumps(q))
        v = next(r for r in q['rows'] if r['what'] == what and all(f'{k}=' in r['to'] for k in to))
        v['to'] = ';'.join(f'{k}={float(x) + to.get(k, 0):g}' for k, x in (t.split('=') for t in v['to'].split(';')))
        return q

    longer = lambda share: lambda v: str(float(v) * share)  # noqa: E731
    noticed = {
        'another place in a move': refused(row, edge, p),
        'a feed ten times as fast': refused(row, fast, p),
        'a move is missing': refused(row, '\n'.join(line[:i] + line[i + 1 :]), p),
        'another body of the part': refused(row, m, p.replace('box ', 'box 1', 1)),
        'a list that nobody has proved': refused(None, m, p),
        'a proof that found a fault': refused(dict(row, faults='6 the arm hits the wall'), m, p),
        'proved with other tables of the cell': refused(dict(row, tables='0' * 12), m, p),
        'another list that hits something': checked({key: moved(q, 'down', Z=-9)}),
        'another list, and its time is 2 % longer': checked({key: moved(q, 'along the edge', X=0.001)}, cell_s=longer(1.02)),
        'the same list, but more edges stay': checked({key: q}, left_mm=lambda v: str(int(v) + 1)),
        'two of two lists are other ones': checked({k: moved(planned(k), 'along the edge', X=0.001) for k in (key, more)}),
        'the arm does not go up in a hard list': next(iter(played((hard, 0, 20), low)[2]), ''),
        **{f'another {n} in process.csv': other(n) != TABLES for n in ('grip_N', 'friction', 'beside_mm', 'probe_um', 'heavy_kg')},
    }  # fmt: skip
    for k, v in noticed.items():
        print(f'  {"yes" if v else "NO "} {k}: {v}')
    sound = {'the list as it is': not refused(row, m, p), 'the check of this list': not checked({key: q}), 'one other list without a fault, a little longer': not checked({key: moved(q, 'along the edge', X=0.001)}, cell_s=longer(1.001)), 'the hard list as it is': not played((hard, 0, 20))[2]} | {f'another {n} changes no proof': other(n) == TABLES for n in ('settle_s', 'read_s', 'touch_s', 'feed_steel', 'brush_s', 'people_s', 'usd_h')}  # fmt: skip
    for k, v in sound.items():
        print(f'  {"yes" if v else "NO "} {k}')
    good, fine = sum(map(bool, noticed.values())), sum(sound.values())
    print(f'planted faults noticed: {good} of {len(noticed)}, sound cases that pass: {fine} of {len(sound)}')
    return good < len(noticed) or fine < len(sound)


def key_of(r):
    """The name of the list for a part of data/shape_of.csv, empty if it cannot have one."""
    import plan

    metal = plan.metal_of(r['material'])
    return r['shape'] + metal[0] if r['shape'] and metal else ''


def rows(found):
    """data/jobs.csv from what was found."""
    import pace
    import plan

    h, study, added = by_hand()
    out = []
    for n, r in plan.tables()[0].items():
        key = key_of(r)
        hand = sum(h[i] for i in study[n]) / len(study[n]) if study.get(n) else added
        q = found.get(key)
        asked = plan.sizes_of(n)
        row = dict(part=n, list='', lies='', place=r['place'], pieces=r['pieces'], line=r['line'], size=r['size'], takes='no', why=r['why'], edges_mm='', left_mm='', sizes=len(asked), sizes_left=len(asked), inspected='', cell_s='', hand_s=round(hand, 1), rest_s='')  # fmt: skip
        if not key:
            row['why'] = (
                r['why']
                or f'{r["material"] or "no material on the list"}: brush, feed and filter are for aluminium and steel'
            )
        elif q is None:
            row['why'] = 'not looked at yet'
        elif q['why']:
            row['why'] = q['why']
        else:
            done = C.Counter(tuple(v) for v in q['sizes'])
            open_ = []
            for v in asked:
                if done[v.key]:
                    done[v.key] -= 1
                else:
                    open_.append(v)
            left = max(q['edges'] - q['cone'] - q['brush'], 0.0)
            why = [f'{q[k]:.0f} mm {t}' for k, t in (('rims', 'of rims of holes in its sides'), ('under', 'of edges in corners, slots and beside steps'), ('upright', 'of upright corners')) if q[k] > 1]  # fmt: skip
            why += [q['note']] * bool(q['note']) + [f'{v.what.split(":")[0]}' for v in open_]
            whole = left <= max(FEW, SHARE * q['edges']) and not open_
            row |= dict(list=key, lies=q['lies'], takes='yes' if whole else 'partly', why='' if whole else ', '.join(why).replace(';', ','), edges_mm=round(q['edges']), left_mm=round(left), sizes_left=len(open_), inspected=' '.join(v.no for v in asked if v not in open_), cell_s=round(pace.lasts(q['rows'], q['metal'])), rest_s=0 if whole else round(hand * left / max(q['edges'], 1), 1))  # fmt: skip
        out.append(row)
    return out


def write(path, out):
    with open(path, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)


def worst(found, tests):
    """The lists that ask most of the cell, one for each way to be hard."""
    good = [k for k, q in found.items() if not q['why'] and not tests[k]['bad']]
    size = lambda k: sorted(found[k]['size'])  # noqa: E731
    hard = dict(
        friction=lambda k: tests[k]['friction'],
        long=lambda k: -found[k]['size'][1],
        wide=lambda k: -found[k]['size'][0],
        thick=lambda k: -found[k]['size'][2],
        thin=lambda k: size(k)[0],
        small=lambda k: size(k)[2],
        heavy=lambda k: -found[k]['kg'],
        moves=lambda k: -len(found[k]['rows']),
        regrips=lambda k: -found[k]['regrips'],
        narrow=lambda k: tests[k]['narrow'],
    )
    return list(dict.fromkeys(min(good, key=lambda k: (f(k), k)) for f in hard.values()))


def played(what, spoil=lambda r: r):
    """Some of the positions of one list of data/worst_moves.csv in design/src/cellclash.py: every of-th fifty of them, from the mine-th on.
    spoil: changes a move, for the planted fault."""
    import cellclash as cc

    motor, mine, of = what
    csv.field_size_limit(10**7)  # a round part is hundreds of boxes in one field

    class Some(cc.Play):
        n = -1

        def look(s, at, when):
            s.n += 1
            if s.n // 50 % of == mine:
                super().look(at, when)

    read = cc.rows
    cc.rows = lambda cell, name: [spoil(r) if 'moves' in name else r for r in read(cell, WORST.get(name, name))]
    try:
        p = Some(cc.Cell('Gauge'), motor, False)
    finally:
        cc.rows = read
    return p.poses, p.n + 1, p.hits, p.beyond


def play(procs):
    """A second opinion on the hardest lists: the program that also plays the sample moves of the four cells. One piece has thousands of boxes, so all
    helpers share the positions of each list."""
    lists_ = list(dict.fromkeys(r['motor'] for r in table(HOME / WORST['data/moves.csv'])))
    bad = 0
    with cf.ProcessPoolExecutor(procs, initializer=keep_in, initargs=(KEEP,)) as pool:
        got = pool.map(played, [(m, i, procs) for m in lists_ for i in range(procs)])
        for m in lists_:
            some = [next(got) for _ in range(procs)]
            seen, all_, hits = sum(q[0] for q in some), some[0][1], {}
            for q in some:
                hits = q[2] | hits  # the same two bodies may meet in the share of more than one helper
            said = [f'{a} ({b})' for a, b in hits.items()] + sorted(set().union(*(q[3] for q in some)))
            if seen != all_:
                said.append(f'only {seen} of {all_} positions were looked at')
            bad += bool(said)
            print(f'{m}: {seen} positions, {said or "nothing meets"}', flush=True)
    print(f'{len(lists_)} hard lists played, {bad} of them meet something')
    return bool(bad or not lists_)


def told(out, saved, found, good):
    """The answer of --check. out: the rows of data/jobs.csv as they are now, saved: those of the file.

    A list hangs on thousands of comparisons, so a last digit that another computer works out in another way can give another list. steady.py stands
    against that. If it still happens, the list is proved here, and it passes if nothing but its time differs, by less than 1 %. More than one in a
    hundred are no chance any more. The control program takes only the list that was proved, on every computer."""
    know, wrong = {r['list']: r for r in table(PROVED)}, 0
    why = {k: refused(know.get(k), *files(found[k])) for k in good}
    here = {}
    for k in [k for k in good if why[k]]:
        if why[k] != OTHER:
            print(f'  {k}: {why[k]}')
            wrong += 1
            continue
        here[k] = proved(k, found[k])['bad']
        wrong += bool(here[k])
        folder = HOME / 'lists/other'
        folder.mkdir(parents=True, exist_ok=True)
        for end, t in zip(('.csv', '.pieces.csv'), files(found[k])):
            (folder / f'{k}{end}').write_text(t, encoding='utf8', newline='\n')
        print(f'  {k}: another list than the saved one, with {len(found[k]["rows"])} moves instead of {know[k]["moves"]}. Proved here: {here[k] or "no fault"}. It lies in {folder.relative_to(HOME.parents[1]).as_posix()}')  # fmt: skip
    old = 0
    saved = {r['part']: r for r in saved}
    now = {r['part']: {k: str(v) for k, v in r.items()} for r in out}
    for n in dict.fromkeys([*saved, *now]):
        p, q = saved.get(n, {}), now.get(n, {})
        differs = {k: (p.get(k), q.get(k)) for k in {**p, **q} if p.get(k) != q.get(k)}
        if set(differs) == {'cell_s'} and q['list'] in here:
            a, b = map(float, differs['cell_s'])
            if abs(a - b) < 0.01 * a:
                continue
        if differs:
            old += 1
            if old <= 20:
                print(f'  {n}: ' + ', '.join(f'{k} was {a!r}, is {b!r}' for k, (a, b) in differs.items()))
    many = len(here) > max(1, len(good) // 100)
    print(f'{len(found)} different parts planned again, {len(good)} have moves. {old} rows of data/jobs.csv are old, {wrong} lists are not proved, {len(here)} came out differently here{", too many" if many else ""}')  # fmt: skip
    return bool(old or wrong or many)


def main():
    if '--test' in sys.argv:
        return test()
    import plan

    arg = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d  # noqa: E731
    global KEEP
    if '--play' in sys.argv:
        return play(arg('--procs', 2))
    if '--fresh' in sys.argv:
        KEEP = pathlib.Path(tempfile.mkdtemp())
    KEEP.mkdir(exist_ok=True)
    if '--lists' in sys.argv:
        more = []
        for v in sys.argv[sys.argv.index('--lists') + 1 :]:
            if v.startswith('--'):
                break
            more.append(v)
        return lists(pathlib.Path(more[0]) if more else HOME / 'lists', set(more[1:]), arg('--procs', 2))
    keys = sorted(plan.equal_parts())
    every, proof = arg('--every', 1), '--no-proof' not in sys.argv
    if '--check' in sys.argv:
        proof = False
    keys = keys[::every]
    share, of = map(int, sys.argv[sys.argv.index('--share') + 1].split('/')) if '--share' in sys.argv else (1, 1)
    if not 1 <= share <= of or of > 1 and '--check' not in sys.argv:
        raise SystemExit('--share 2/3 is the second of three shares, and only for --check')
    keys = keys[share - 1 :: of]
    began, found, tests = time.time(), {}, {}
    with cf.ProcessPoolExecutor(arg('--procs', 2), initializer=keep_in, initargs=(KEEP,)) as pool:
        for i, (key, q, r) in enumerate(pool.map(one, [(k, proof) for k in keys], chunksize=4)):
            found[key], tests[key] = q, r
            if q['why'].startswith('FAULT'):
                print(key, plan.equal_parts()[key][0], q['why'], flush=True)
            for b in (r or dict(bad=[]))['bad']:
                print(key, plan.equal_parts()[key][0], b, flush=True)
            if i % 50 == 49:
                print(f'   {i + 1} of {len(keys)}, {time.time() - began:.0f} s', flush=True)
    good = [k for k, q in found.items() if not q['why']]
    if proof:
        wrong = [k for k in good if tests[k]['bad']]
        print(f'{len(keys)} different parts, {len(good)} with moves, {sum(len(found[k]["rows"]) for k in good)} moves, {sum(tests[k]["places"] for k in good)} places looked at, {len(wrong)} lists with a fault')  # fmt: skip
    if every > 1:
        return bool(proof and wrong)
    out = rows(found)
    if of > 1:  # parts whose list belongs to another share are looked at there
        mine = {n for n, r in plan.tables()[0].items() if (k := key_of(r)) in found or not k}
        return told(*([r for r in L if r['part'] in mine] for L in (out, table(JOBS))), found, good)
    for what, col in (('pieces of the first line', 'pieces'), ('pieces of the whole line', 'line')):
        n = C.Counter()
        for r in out:
            if not r['place'].startswith('cell'):
                n[r['takes']] += int(r[col])
        print(what, dict(n))
    print(
        'parts of the cells and the linear unit',
        dict(C.Counter(r['takes'] for r in out if r['place'].startswith('cell'))),
    )
    if '--check' in sys.argv:
        return told(out, table(JOBS), found, good)
    write(JOBS, out)
    if proof:
        write(PROVED, [dict(list=k, sum=sum_of(*files(found[k])), tables=TABLES, moves=len(found[k]['rows']), places=t['places'], edges_mm=t.get('edges', ''), cone_mm=t.get('cone', ''), brush_mm=t.get('brush', ''), narrow=t.get('narrow', ''), wide=t.get('wide', ''), friction=t.get('friction', ''), faults='; '.join(t['bad'])) for k in good for t in [tests[k]]])  # fmt: skip
        hard = worst(found, tests)
        write(HOME / WORST['data/moves.csv'], [r for k in hard for r in found[k]['rows']])
        write(HOME / WORST['data/pieces.csv'], [r for k in hard for r in found[k]['pieces']])
        return bool(wrong)


if __name__ == '__main__':
    sys.exit(main())
