"""The lists of moves for real parts in the gauge cell, tried with a made up one: the played bearing block with edges that are cut without the ring, a way round a corner,
and sizes of the inspection plan. design/Gauge/src/jobs.py writes real ones in the same form. Everything runs against simcell.py, nothing here has seen a real cell.

python test_lists.py          lists that must be refused, chamfers without the ring, sizes, stops on the way. --long: many more stops
python test_lists.py FOLDER   runs the lists of this folder from start to end, 20 of them or with --long all, without asking for their proof. About 5 s for each
"""

import copy, csv, io, json, math, multiprocessing, pathlib, re, sys, tempfile, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import cellbench, cells, lie, partlists, shop, simcell
import test_cells as T
import workers

NAME = 'Smadeupa'
HEAD = 'motor,step,station,what,to,act,piece,by,feed,size,raised'.split(',')
CARD = 'today'
BLOCK = 'A-Datum-press_Y2_Linear_motor_fixed_block'
PLAN = list(csv.DictReader(open(partlists.GAUGE.parent / 'Parts/inspection.csv', encoding='utf-8-sig')))
# the numbers move when the plan of the line gets shorter, so each line is found by what it says
BORE = next(r['no'] for r in PLAN if r['part'] == BLOCK and r['what'] == 'bore Ø22 H6')
DEPTH = next(r['no'] for r in PLAN if r['part'] == BLOCK and r['what'].startswith('depth of the pocket Ø22'))
FLAT = next(r['no'] for r in PLAN if r['what'].startswith('face under the rail'))
SIZES = f'{BORE} {DEPTH} {FLAT}'
LOWS = [(15, 160 + u) for u in (-33, -16, 0, 16, 33)]


def made_up(floor=-69.95):
    """Rows like those of the planner, as dicts of texts. floor: where the list looks for the floor of the pocket."""
    old = [r for r in csv.DictReader(open(partlists.GAUGE / 'data/moves.csv', encoding='utf-8-sig')) if r['motor'] == 'bearing block']  # fmt: skip
    L = []

    def add(station, what, to='', **more):
        L.append(dict.fromkeys(HEAD, '') | dict(motor=NAME, step=str(len(L) + 1), station=station, what=what, to=to) | more)  # fmt: skip

    def below(what, x, y, z, size=''):
        add('probe', 'over the ball', f'X={x};Y={y}')
        add('probe', 'down', f'Z={z + 3:g}')
        add('probe', what, f'Z={z:g}', size=size)
        add('probe', 'back', f'Z={z + 3:g}')
        add('probe', 'up', 'Z=-46')

    grip, feed = 1, dict(feed='20.0')
    for i, r in enumerate(old):
        what, to, k = r['what'], r['to'], int(r['step'])
        if grip == 1 and what == 'up' and old[i - 1]['what'] == 'to the middle':
            add('probe', what, to)
            for x, y in LOWS:
                below('touches the lower side', x, y, -56, FLAT)
            grip = 1.5
            continue
        if what == 'pads turn back':
            grip = 2
        if grip == 2 and r['station'] == 'cutter' and what == 'over the cone':  # before the first cut
            for x, y in LOWS:
                below('touches the lower side', x, y, -56, FLAT)
            grip = 3
        if (
            what == 'over the cone' and to == 'X=199.7;Y=117'
        ):  # one edge without the ring, in both grips, and round the corner
            add('cutter', what, 'X=198.8;Y=117')
            add('cutter', 'down beside the edge', 'Z=-52.1', raised='0.9', **feed)
            for q in ('X=198.8;Y=203', 'X=198.273;Y=204.273', 'X=197;Y=204.8', 'X=153;Y=204.8'):
                add('cutter', 'along the edge', q, **feed)
            skip = k + 2
            continue
        if what in ('down on the ring', 'along the edge') and k <= locals().get('skip', 0):
            continue
        more = {k: r[k] for k in ('act', 'piece', 'by')}
        if what.startswith('along') or what == 'down on the ring':
            what, more = what.replace('the end', 'the edge'), more | feed
        if what == 'into the hole':
            to, more = 'Z=-52.5', more | dict(feed='3.5', raised='0.5')
        if what == 'down along the corner':
            more['feed'] = '8.0'
        if grip == 3 and what == 'touches the hole':
            if to == 'X=0;Y=170':
                for j in range(8):
                    add('probe', what, f'X=0;Y={150 if j % 2 else 170}', size=BORE)
            continue
        add(r['station'], what, to, **more)
        if grip == 3 and what == 'up' and L[-2]['what'] == 'to the middle':
            for z, w in ((floor, 'floor'), (-56, 'lower side')) * 2:
                below(f'touches the {w}', 0, 160, z, DEPTH)
            grip = 4
    return L


def text(rows, head=HEAD):
    f = io.StringIO()
    w = csv.DictWriter(f, head, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


PIECES = f'motor,piece,shape,bodies,kg\n{NAME},part,bodies,box 4841.5 2197 1445 4885.5 2283 1489,0.45\n'


def table(rows, folder=None, looks=True, **proof):
    """The table of the gauge cell with this one list, as if the planner had written and proved it."""
    d = pathlib.Path(folder or tempfile.mkdtemp(prefix='lists-'))
    moves = rows if isinstance(rows, str) else text(rows)
    (d / f'{NAME}.csv').write_text(moves, encoding='utf-8', newline='\n')
    (d / f'{NAME}.pieces.csv').write_text(PIECES, encoding='utf-8', newline='\n')
    p = dict(list=NAME, faults='', sum=partlists.sum_of(moves, PIECES), tables=CARD) | proof
    (d / 'proved.csv').write_text(text([p], list(p)), encoding='utf-8', newline='\n')
    q = cells.load('Gauge')
    q['lists'] = partlists.Lists({**q, 'lists': PLAYED}, d, d / 'proved.csv', CARD)
    q['lists'].q = q
    if looks:
        q['lists'].look()
    return q


PLAYED = dict(cells.load('Gauge')['lists'].items())
SPEC = dict(list=NAME, par=dict(metal='alu', part='the made up part', sizes=SIZES))


# --- lists that must not run ---
def refused():
    """Mistakes in the list, in its proof and in what belongs to it. Each has to be named, and the sound list has to pass."""
    rows, bad = made_up(), []
    moves = text(rows)

    def changed(step, nth=0, **to):
        L = copy.deepcopy(rows)
        [r for r in L if r['what'] == step][nth].update(to)
        return L

    def without(what, nth=None):
        at = [i for i, r in enumerate(rows) if r['what'] == what]
        return [r for i, r in enumerate(rows) if i not in (at if nth is None else at[nth : nth + 1])]

    def size(no, **to):
        def do(q):
            q['sizes'] = q['sizes'] | {no: q['sizes'][no] | to}

        return do

    old = partlists.sum_of(moves, PIECES)
    F = [
        ('a sum that the proof does not know', rows, dict(sum='0' * 12), 'not the one that was proved'),
        ('one place was changed after the proof', moves.replace('X=198.8;Y=203', 'X=198.9;Y=203'), dict(sum=old), 'not the one that was proved'),
        ('one feed was changed after the proof', moves.replace(',3.5,', ',35,'), dict(sum=old), 'not the one that was proved'),
        ('one line is missing', text(rows[:200] + rows[201:]), dict(sum=old), 'not the one that was proved'),
        ('the proof has found a fault', rows, dict(faults='step 7: the arm meets the probe'), 'found a fault'),
        ('the tables of the cell have changed', rows, dict(tables='yesterday'), 'have changed'),
        ('a proof without the sum of the tables', rows, dict(tables=''), 'have changed'),
        ('another part has the proof', rows, dict(list='Sother1a'), 'nobody has proved'),
        ('an axis goes too far', changed('over the ball', to='X=900;Y=160'), {}, 'X goes to 900'),
        ('an axis that the cell does not have', changed('turns the part', to='B=90'), {}, 'no axis B'),
        ('one jaw goes alone', changed('lets go', to='Grip=54;Grip B=50'), {}, 'does not move together'),
        ('a step that no rule knows', changed('into the hole', what='into the slot'), {}, 'does not know'),
        ('a cut without a feed', changed('along the edge', feed=''), {}, '0 mm/s'),
        ('a cut ten times as fast', changed('along the edge', 3, feed='200'), {}, '200 mm/s'),
        ('nobody says how far a part stays over the ring', changed('down beside the edge', raised=''), {}, 'over the ring'),
        ('a part stays higher than the cone', changed('down beside the edge', raised='3.5'), {}, 'over the ring'),
        ('nobody touches the lower side', without('touches the lower side'), {}, 'has not touched the lower side'),
        ('nobody touches it again after the pads', [r for i, r in enumerate(rows) if r['what'] != 'touches the lower side' or i < 90], {}, 'has not touched the lower side'),
        ('a size that the inspection plan does not have', changed('touches the hole', 2, size='I9999'), {}, 'no size I9999'),
        ('a bore is touched at a side', changed('touches a side', size=BORE), {}, 'touches hole, side for the size'),
        ('a bore is touched on one side only', changed('touches the hole', 3, size=''), {}, 'opposite sides'),
        ('a depth without its floor', [r | dict(size='') if r['what'] == 'touches the floor' else r for r in rows], {}, 'touches side for the size'),
        ('the list begins in the middle', rows[3:], {}, 'begin at home'),
        ('the arm stays down at the end', rows[:-1], {}, 'high up'),
        ('a place that is no number', changed('down', to='Z=-6 4'), {}, 'could not convert'),
        ('a list without its column for the feed', text([{k: v for k, v in r.items() if k != 'feed'} for r in rows], [h for h in HEAD if h != 'feed']), {}, "KeyError 'feed'"),
    ]  # fmt: skip
    for name, L, proof, word in F:
        q = table(L, **proof)
        why = shop.fits(q, SPEC)
        if word not in why:
            bad.append(f'{name}: {why or "nobody notices"}')
    G = [
        ('the inspection plan has another size on this line', lambda q: size(BORE, size=17.0)(q), 'was the inspection plan changed'),
        ('the inspection plan has another depth on this line', lambda q: size(DEPTH, size=11.95)(q), 'was the inspection plan changed'),
        ('the inspection plan asks for a depth there now', lambda q: size(BORE, kind='depth')(q), 'touches hole'),
        ('the moves are not on this computer', lambda q: (q['lists'].folder / f'{NAME}.csv').unlink(), 'not on this computer'),
        ('the pieces are not on this computer', lambda q: (q['lists'].folder / f'{NAME}.pieces.csv').unlink(), 'not on this computer'),
    ]  # fmt: skip
    for name, plant, word in G:
        q = table(rows, looks=False)
        keep = q['sizes']
        plant(q)
        q['lists'].look()
        why = shop.fits(q, SPEC)
        q['sizes'] = keep
        if word not in why:
            bad.append(f'{name}: {why or "nobody notices"}')
    n = len(F) + len(G) + 6
    q = table(rows, looks=False)
    if 'has not looked at its list' not in shop.fits(q, SPEC):
        bad.append('a list that nobody has looked at is taken')
    q = table(rows)
    if why := shop.fits(q, SPEC):
        bad.append(f'the sound list: {why}')
    again = partlists.Lists({**q, 'lists': PLAYED}, q['lists'].folder, q['lists'].folder / 'proved.csv', CARD)
    if again.why(NAME):
        bad.append('after a new start of the program somebody has to look at the lists again')
    again.q['values'] = q['values'] | dict(feed_alu=30.0)
    again.known()
    if 'has not looked' not in again.why(NAME):
        bad.append('the cell has other numbers than when somebody looked at the lists, and nobody notices')
    # the file was changed after somebody has looked at it: the job must stop before its first move
    f = q['lists'].folder / f'{NAME}.csv'
    f.write_text(moves.replace('Z=-52.1', 'Z=-50.1'), encoding='utf-8', newline='\n')
    q['lists'].last = {}
    rig = T.Rig('Gauge')
    rig.add('job', SPEC)
    rig.S.going = True
    rig.run()
    if rig.S.L[-1]['state'] != 'refused' or 'not the one' not in rig.S.L[-1]['why']:
        bad.append(f"a list that was changed after somebody has looked: {rig.S.L[-1]['state']} {rig.S.L[-1]['why']}")
    if (partlists.GAUGE / 'src/jobs.py').exists() and not partlists.tables():
        bad.append('the planner of the gauge cell does not say with which tables it has worked')
    return n, bad


# --- edges without the ring, and sizes ---
def one(lies=None, spec=SPEC, before=None, rig=None):
    """(rig, '' or why it stopped, how much less deep the cone has cut at most, how far beside)."""
    rig = rig or T.Rig('Gauge')
    rig.w.lies.update(T.LIE | (lies or {}))
    rig.w.offs, rig.w.deep, rig.S.going = {}, {}, True
    before and before(rig)
    rig.add('job', spec)
    why = rig.run() or rig.S.L[-1]['why'] * (rig.S.L[-1]['state'] == 'refused')
    P = rig.cell.q['stand']
    out = (
        P['wide'] - P['aim']
    )  # so much farther from a touched edge than drawn, on purpose. Where nobody has touched it stays as drawn
    far = lambda q, more: max((max(-lo, hi - more) for lo, hi in q.values()), default=9.0)
    return rig, why, far(rig.w.deep, 0.0), far(rig.w.offs, out)


def measured(q):
    """A cell that has done its first two jobs: the master rings with the slot, and the ground bar."""
    rig = T.Rig('Gauge')
    for w in q['work'][:2]:
        rig.add(w[0], dict(list=w[1], par=w[2]))
    rig.S.going = True
    why = rig.run()
    m = rig.cell.m['Gauge']
    if why or not m.ring or not m.chart or not m.deep:
        raise ValueError(f'the masters: {why or [r["results"] for r in rig.S.L]}')
    return rig


def raised():
    """Parts that hang higher, lower or askew, and programs that count wrongly, which have to spoil a chamfer."""
    table(made_up())
    bad, n, under, level, near = [], 0, lie.under, lie.level, lie.near
    for lies in (
        dict(low=0.25, tilt=0.001), dict(low=-0.25, tilt=-0.001), dict(low=0.1, tilt=0.003, across=0.2, long=0.2),
        dict(low=-0.1, tilt=-0.003, wide=0.3, long=-0.3), dict(across=-0.2, along=0.2, askew=0.001, low=0.3),
    ):  # fmt: skip
        n += 1
        _, why, deep, off = one(lies)
        if why or deep > 0.03 or off > 0.03:  # the ball touches where the arm runs a little higher than at the cutter
            bad.append(f'a part with {lies}: {why}, the cone cut {deep:.3f} mm too deep or not deep enough, {off:.3f} mm beside its place')  # fmt: skip

    def wrong(name, plant, lies, word='chamfer'):
        nonlocal n
        n += 1
        plant()
        try:
            _, why, *_ = one(lies)
        finally:
            lie.under, lie.level, lie.near = under, level, near
        if not any(w in why for w in word.split('|')):
            bad.append(f'planted: {name}, {lies}: {why or "nobody notices"}')

    for k in (1, -1):
        low = dict(low=0.2 * k)
        wrong('the height has the wrong sign', lambda: setattr(lie, 'under', lambda L, h, high, s=0.08: 2 * high - under(L, h, high, s)), low)  # fmt: skip
        wrong('nobody corrects the height', lambda: setattr(lie, 'under', lambda L, h, high, s=0.08: high), low)
        wrong('nobody looks how askew the part hangs', lambda: setattr(lie, 'level', lambda L: (level(L)[0], 0.0, 0.0)), dict(tilt=0.0045 * k), 'chamfer|from flat')  # fmt: skip
        wrong('the nearer cone is taken for the usual one', lambda: setattr(lie, 'near', lambda P, cut, apart: near(P, {k: v for k, v in cut.items() if k != 'raised'}, apart)), dict(wide=0.36 * k))  # fmt: skip
    wrong('nobody counts how high the ring stands', lambda: setattr(lie, 'under', lambda L, h, high, s=0.08: under(L, h, 0.0, s)), {})  # fmt: skip
    for lies, word in (
        (dict(low=0.7), 'Probe body'), (dict(low=-0.7), 'too low'), (dict(tilt=0.007), 'degrees down'), (dict(tilt=-0.007), 'degrees down'),
    ):  # fmt: skip
        wrong('the part hangs wrong', lambda: None, lies, word)

    n += (
        1  # at the very end of an axis a cut may follow the real edge, and nothing else goes farther than it was played
    )
    m, a = T.Rig('Gauge').cell.m['Gauge'], dict(kind='servo', unit='mm')
    got = [m.over(axis, a, move, ()) for axis, move in (('Gauge/Y', dict(cut={})), ('Gauge/Z', dict(cut={})), ('Gauge/Y', {}))]  # fmt: skip
    if got != [lie.SHIFT, 0.0, 0.0]:
        bad.append(f'past the end of the ways of cut, height and any other move: {got} mm')
    n += 3
    _, why, *_ = one(before=lambda rig: setattr(rig.B, 'cal', rig.B.cal | dict(place=dict(ball=simcell.STAR, cone=simcell.CONE))))  # fmt: skip
    if 'how high the ring stands' not in why:
        bad.append(f'nobody has measured the height of the ring: {why or "it cuts"}')
    _, why, *_ = one(before=lambda rig: setattr(rig.w, 'high', 0.1))
    if 'chamfer' not in why:
        bad.append(f'the stop of the cutter slide has slipped by 0.2 mm: {why or "nobody notices"}')
    _, why, *_ = one(dict(low=0.2), dict(list='bearing block', par=dict(metal='alu')), lambda rig: setattr(rig.w, 'high', 0.0))  # fmt: skip
    if 'chamfer' not in why:
        bad.append(f'the ring stands as low as it is drawn, and a part hangs 0.2 mm higher: {why or "nobody notices"}')
    return n, bad


def joined(long):
    """The pieces along an edge go as one way: through every place of the list, beside the real edge in between too, and on again after a stop in the middle."""
    L = made_up()
    q = table(L)
    bad, n, follow = [], 1, cells.Unit.follow
    at, want, run = {}, [], []
    for r in [*L, dict(what='', to='')]:
        old, at = dict(at), at | {k: float(v) for k, v in (x.split('=') for x in r['to'].split(';') if x)}
        if r['what'] == 'along the edge':
            run = run or [old]
            run.append(dict(at))
        elif run:
            want.append([[p[k] for k in 'XYZ'] for p in run])
            run = []
    M = cells.make(q, 'Gauge', SPEC)['moves']
    got = [m['way']['points'] if 'way' in m else [m['to']] for m in M if m['what'] == 'cutter: along the edge']
    if [len(w) if len(w) > 2 else 1 for w in want] != [len(g) for g in got] or max(map(len, got)) < 5:
        bad.append(f'other ways than in the list: {[len(g) for g in got]}')
    if any(g != w for g, w in zip(got, want) if len(w) > 2):
        bad.append('a way does not go through the places of the list')
    for name, plant in (
        ('only the end of the way follows the real edge', lambda s, m, i=None: follow(s, m, i) if i is None or i == len(m['way']['points']) - 1 else dict(zip(m['way']['names'], m['way']['points'][i]))),
        ('each point takes the correction of the first', lambda s, m, i=None: follow(s, m, i) if not i else {k: v + z - y for (k, v), z, y in zip(zip(m['way']['names'], m['way']['points'][i]), follow(s, m, 0).values(), m['way']['points'][0])}),
    ):  # fmt: skip
        for k in (1, -1):
            n += 1
            cells.Unit.follow = plant
            try:
                _, why, *_ = one(dict(wide=0.36 * k, long=0.4 * k))
            finally:
                cells.Unit.follow = follow
            if 'chamfer' not in why:
                bad.append(f'planted: {name}, {0.36 * k:+} mm wider: {why or "nobody notices"}')
    film = T.Film('Gauge', SPEC, 1, 0.5)
    here = lambda rig: 'cuts' in (rig.cell.m['Gauge'].cfg['moves'].get(rig.cell.m['Gauge'].job) or [{}] * 999)[rig.cell.m['Gauge'].k]  # fmt: skip
    when = [(t, t + 0.5) for t, rig in film.at if rig.cell.m['Gauge'].run and here(rig)]
    a, more = T.stops(film, 60 if long else 12, 3, when)
    return n + a, bad + more


def sizes():
    """What the cell says about the sizes of the inspection plan: good, bad, or for a person."""
    q, bad, n = table(made_up()), [], 0
    T_ = q['sizes'][BORE]
    now = lambda: round(time.time())

    first = next(int(r['step']) for r in made_up() if r['size'] == BORE)
    base = {}

    def rig_at(metal, floor=-69.95, across=0.0):
        """The cell just before the first touch of the bore."""
        if (metal, floor, across) not in base:
            table(made_up(floor))
            rig, m = T.Rig('Gauge'), None
            rig.w.lies.update(T.LIE | dict(across=across))
            rig.w.tray = 2 if metal == 'steel' else 1
            rig.add('job', dict(list=NAME, par=dict(SPEC['par'], metal=metal)))
            rig.S.going, m = True, rig.cell.m['Gauge']
            bad.extend(filter(None, [rig.run(until=lambda: m.job and m.k < len(L := m.cfg['moves'][m.job]) and L[m.k]['step'] >= first - 1)]))  # fmt: skip
            base[metal, floor, across] = rig
        return copy.deepcopy(base[metal, floor, across])

    def run(what, size, word, *, ring=0.0, minutes=0.0, warm=(20.0, 20.0), par=None, metal='alu', kind='bore', deeper=0.0, deep=0.0, hours=0.0, masters=True, found=None, **more):  # fmt: skip
        nonlocal n
        n += 1
        rig = rig_at(metal, **more)
        rig.w.deeper = deeper
        rig.B.cal['masters'] = simcell.MASTERS if masters else None
        m = rig.cell.m['Gauge']
        m.spec = m.spec | dict(par=m.spec['par'] | (par or {}))
        rig.w.size = size / 2  # on each side, and what the probe shows too much of everything
        rig.w.temp = dict(Part=warm[0], Master=warm[1])
        m.ring = (
            None if ring is None else dict(by=ring, at=now() - 60 * minutes) | (dict(typed=True) if masters else {})
        )
        m.deep = None if deep is None else dict(by=deep, at=now() - 3600 * hours)
        why = rig.run()
        r = next((r for r in rig.S.L[-1]['results'] if kind in r['what'] and '(I' in r['what']), None)
        got = why or ('nothing' if r is None else 'by hand' if 'hand' in r else 'good' if r['ok'] else 'bad')
        if got != word:
            bad.append(f'{what}: the cell says {got}, right is {word}. {r}')
        if found is not None and (r is None or abs(r['off'] - found) > 0.0006):
            bad.append(f'{what}: the cell finds {r}, right is {found} mm')
        if word == 'bad' and rig.S.L[-1]['state'] != 'scrap' or word == 'by hand' and 'measure by hand' not in rig.S.L[-1]['why']:  # fmt: skip
            bad.append(f"{what}: the list says {rig.S.L[-1]['state']} {rig.S.L[-1]['why']}")

    grows = lambda t, a: 22 * a * (t - 20)
    run('a bore in the middle of its limits', 0.0065, 'good')
    run('a bore just inside its limits', 0.0125, 'by hand')
    run('a bore just outside its limits', 0.0138, 'by hand')
    run('a bore 5 um too large', 0.018, 'bad')
    run('a bore 5 um too small', -0.005, 'bad')
    run('the probe shows 10 um too much of everything', 0.0165, 'good', ring=0.01)
    run('the probe shows 10 um too much, and the bore is bad', 0.028, 'bad', ring=0.01)
    run('nobody has measured the master rings', 0.0065, 'by hand', ring=None)
    run('the master rings were measured an hour ago', 0.0065, 'by hand', minutes=60)
    run('a warm room, a good bore', 0.0065 + grows(29, 23e-6) - grows(29, 11.5e-6), 'good', warm=(29.0, 29.0))
    run('a warm part, a bad bore that looks good', 0.0065, 'bad', warm=(34.0, 13.0))
    run('a warm part of steel', 0.0065 + grows(30, 11.5e-6), 'good', warm=(30.0, 20.0), metal='steel')
    run('this part has no such size', 0.03, 'nothing', par=dict(sizes=DEPTH))
    run('nobody has typed what the certificates of the rings say', 0.0065, 'by hand', masters=False)
    pocket = lambda what, deeper, word, **k: run(what, 0.0065, word, kind='depth', deeper=deeper, **k)
    pocket('a pocket as deep as drawn', 0.0, 'good')
    pocket('a pocket just inside its limits', 0.0185, 'by hand')
    pocket('a pocket just outside its limits', -0.0215, 'by hand')
    pocket('a pocket 5 um too deep', 0.025, 'bad')
    pocket('a pocket 5 um too shallow', -0.025, 'bad')
    pocket('the arm shows 10 um too much of every depth', 0.022, 'good', deep=0.01)
    pocket('the arm shows 10 um too much, and the pocket is bad', 0.035, 'bad', deep=0.01)
    pocket('nobody has measured the step in the plate', 0.0, 'by hand', deep=None)
    pocket('the step was measured two days ago', 0.0, 'by hand', hours=48)
    pocket('a warm part looks deeper than it is', 0.0215, 'good', warm=(35.0, 20.0))
    # the ball goes along a line and the bore is round: 0.25 mm beside the middle it finds 6 um less
    lateral, chord = lie.lateral, lie.chord
    beside = lambda what, across, word='good', **k: run(what, 0.0065, word, across=across, **k)
    beside('a part 0.25 mm to the right', 0.25, found=0.0065)
    beside('a part 0.25 mm to the left', -0.25, found=0.0065)
    seen = len(bad)
    for what, plant in (
        ('nobody counts that a bore is round', lambda: setattr(lie, 'chord', lambda *a: 0.0)),
        ('the place of the ball counts with the wrong sign', lambda: setattr(lie, 'lateral', lambda F, l, star: lateral(F, l, [-v for v in star]))),
        ('nobody looks where the part lies', lambda: setattr(lie, 'lateral', lambda F, l, star: lateral([q for q in F if q['hole']] + [q | dict(got=0.0) for q in F if not q['hole']], l, star))),
    ):  # fmt: skip
        plant()
        beside('planted', 0.25, found=0.0065)
        lie.lateral, lie.chord = lateral, chord
        if len(bad) > seen:
            del bad[seen:]
        else:
            bad.append(f'planted: {what}, and nothing shows it')
            seen += 1
    lie.lateral = lambda *a: None
    beside('no side was touched before the bore', 0.0, 'by hand')
    lie.lateral = lateral

    # solid and list have 14.00, the inspection plan and the milling program 13.95: the plan counts, and the ball meets the floor 0.05 mm sooner
    pocket('a pocket as deep as the plan wants, less deep than the solid', -0.05, 'good', floor=-70)
    pocket('a pocket milled as deep as the solid', 0.0, 'bad', floor=-70)
    seen, judged = len(bad), cells.Unit.judged

    def by_solid(s):
        """Planted: the size of the solid counts and not that of the plan."""
        T = s.q['sizes']
        s.q['sizes'] = T | {DEPTH: T[DEPTH] | dict(size=14.0)}
        try:
            return judged(s)
        finally:
            s.q['sizes'] = T

    cells.Unit.judged = by_solid
    pocket('planted', -0.05, 'good', floor=-70)
    pocket('planted', 0.0, 'bad', floor=-70)
    cells.Unit.judged = judged
    if len(bad) - seen < 2:
        bad.append('planted: a pocket is judged by the solid and not by the inspection plan, and nothing shows it')
    else:
        del bad[seen:]
    table(made_up())
    assert T_ == cells.load('Gauge')['sizes'][BORE]
    return n, bad


def flats():
    """How flat a face is, with an arm that does not run straight: the ground bar has shown it before, in the same cell and by its own list."""
    q, bad, n = table(made_up()), [], 0
    rig = T.Rig('Gauge')
    rig.w.arm, rig.w.wave = 0.02, 40.0
    for w in q['work'][:2]:
        rig.add(w[0], dict(list=w[1], par=w[2]))
    rig.S.going = True
    lines, was = {}, cells.Unit._chart

    def look(s, r, new):
        at = [s.planned(s.job, q[0]) for q in s.sized.get('master', ())]
        for m_, turned in (('X', False), ('Y', True)):
            lines[m_] = [p[f'Gauge/{m_}'] for p in at if (abs(p['Gauge/C']) > 45) == turned]
        return was(s, r, new)

    cells.Unit._chart = look
    why = rig.run()
    cells.Unit._chart = was
    m = rig.cell.m['Gauge']
    if why or not m.chart or not m.deep:
        return 1, [f'the masters: {why or [r["results"] for r in rig.S.L]}']
    # the bar lies askew in the jaws, so each touch has another place across. A face near any of them was seen
    for n_, m_ in (('Y', 'X'), ('X', 'Y')):
        far = max(abs(v - m.chart[n_][1]) for v in lines[m_])
        if far > cells.CROSS - 10:
            bad.append(
                f'the ground bar was touched {far:.0f} mm beside the line that the chart along {n_} counts from, and {cells.CROSS:g} are allowed'
            )
    wide = max(max(L) - min(L) for L in lines.values())
    again = copy.deepcopy(rig)
    again.anew()
    if not again.cell.m['Gauge'].chart or not again.cell.m['Gauge'].deep:
        bad.append('after a new start of the program the masters are forgotten')
    rig.w.tray = 1
    rig.add('job', SPEC)
    rig.S.going = True
    keep, ends = lie.read, {}
    last = int(made_up()[-1]['step']) - 3

    def play(hollow):
        """The cell with a part of this shape, near the end of its list. All its faces were touched."""
        if hollow not in ends:
            r_ = ends[hollow] = copy.deepcopy(rig)
            r_.w.hollow, m = hollow, r_.cell.m['Gauge']
            why = r_.run(until=lambda: r_.S.L[-1]['state'] == 'runs' and m.k < len(L := m.cfg['moves'][m.job]) and L[m.k]['step'] >= last)  # fmt: skip
            bad.extend([f'a part with {hollow}: {why}'] if why else [])
        return copy.deepcopy(ends[hollow])

    def run(what, hollow, word, off, change=None, masters=True, played=(0.0, 0.0)):
        """played: the shape of the part that was really touched. What the asked shape has more is added to the touches: a whole play for each would take minutes."""
        nonlocal n
        n += 1
        r_ = play(played)
        r_.B.cal['masters'] = simcell.MASTERS if masters else None
        m = r_.cell.m['Gauge']
        L = m.sized[FLAT]
        for i, q in enumerate(L):
            side = i >= len(L) / 2
            L[i] = [*q[:2], q[2] + (hollow[side] - played[side]) * (1 - abs(q[4][1]) / 40.0), *q[3:]]
        if change:
            change(m)
        why = r_.run()
        lie.read = keep
        r = next((r for r in r_.S.L[-1]['results'] if f'({FLAT})' in r['what']), None)
        got = why or ('nothing' if r is None else 'by hand' if 'hand' in r else 'good' if r['ok'] else 'bad')
        if got != word or r is None or off is not None and abs(r['off'] - off) > 0.0015:
            bad.append(f'{what}: the cell says {got} and {r}, right is {word} and {off} mm')

    true = lambda h: 0.825 * h  # of the hollow, what the five touched places show
    side, both = (0.014, 0.0), (0.04, -0.04)
    run('a part with one side hollow, and still good', side, 'good', true(0.014), played=side)
    run('both sides are bad', both, 'bad', true(0.04), played=both)
    run('a flat part', (0.0, 0.0), 'good', 0.0, played=side)
    run('a part that is round and not hollow', (0.0, -0.014), 'good', true(0.014), played=side)
    run('near the limit', (0.0235, 0.0), 'by hand', true(0.0235), played=side)
    run('one side is bad', (0.0, 0.04), 'by hand', true(0.04), played=side)
    hand = lambda what, change=None, **k: run(what, side, 'by hand', None, change, played=side, **k)
    hand('nobody has measured with the ground bar', lambda m: setattr(m, 'chart', None))
    hand('nobody has typed how flat the bar is', masters=False)
    hand('the ground bar was measured 40 days ago', lambda m: m.chart.update(at=m.chart['at'] - 40 * 86400))
    hand('it was touched beside the ground bar', lambda m: m.chart.update(Y=[m.chart['Y'][0][-4:], 0.0]))
    hand('it was touched far aside of the ground bar', lambda m: m.chart.update(Y=[m.chart['Y'][0], 60.0]))
    for what, wrong in (('has the wrong sign', lambda *a: -keep(*a)), ('is left out', lambda *a: 0.0)):
        seen = len(bad)
        run('planted', side, 'good', true(0.014), lambda m, w=wrong: setattr(lie, 'read', w), played=side)
        if len(bad) > seen:
            bad.pop()
        else:
            bad.append(f'planted: what the ground bar has shown {what}, and nothing shows it')
    print(f'the ground bar lies askew: its touches are {wide:.0f} mm apart across')
    return n, bad


def masters():
    """The master rings, the slot and the ground bar: what a person types, and what the cell says when one of them is not right."""
    q, bad, n = table(made_up()), [], 0
    T_ = simcell.MASTERS
    fair = T_['rings'] | {'on the left': 20.003, 'on the right': 20.005, 'slot': 7.0, 'micro': T_['micro'], 'bar': T_['bar']}  # fmt: skip
    for what, more in (
        ('', {}),
        ('a certificate was read wrong', {'40': 40.12}),
        ('the rings were mixed up', {'16': 24.9991, '25': 16.0014}),
        ('a number was left out', {'slot': None}),
        ('dirt beside the slot', {'on the left': 20.02}),
        ('the slot was measured from the wrong side', {'slot': 13.0}),
        ('a caliper and not a micrometer', {'micro': 0.02}),
        ('a bar that is not ground', {'bar': 0.05}),
        ('nobody knows how flat the bar is', {'bar': 0.0}),
    ):
        n += 1
        has = {}
        no = cellbench.masters(has, lambda kind, text, k: (fair | more)[k], q['stand'])  # noqa: B023
        if bool(no) != bool(what) or bool(has) == bool(what):
            bad.append(f'what a person types about the masters, {what or "all right"}: {no} {has}')
        if not what and any(has['masters'][k] != T_[k] for k in T_):
            bad.append(f'the masters were written down as {has}, right is {T_}')

    def run(what, at, cal=None, change=None, when=None, plate=(0.06, 0.15)):
        """One of the first two jobs of the list. change: something happens to the cell after this step."""
        nonlocal n
        n += 1
        rig = T.Rig('Gauge')
        rig.B.cal['masters'], rig.w.plate = T_ | (cal or {}), plate
        rig.add(what, dict(list=q['work'][at][1], par=q['work'][at][2]))
        rig.S.going, m = True, rig.cell.m['Gauge']
        if change:
            rig.run(until=lambda: m.job and m.k >= when)
            change(rig)
        return rig.run(), rig, m

    why, rig, m = run('sound', 0)
    if why or not m.ring or not m.deep or not all(r['ok'] for r in rig.S.L[0]['results']):
        bad.append(f'the master rings: {why} {rig.S.L[0]}')
    chord = lie.chord
    for plate in ((0.0, 0.0), (0.3, -0.3), (-0.2, 0.15)):
        why, rig, m = run('the plate lies beside its place', 0, plate=plate)
        if why or not m.ring or abs(m.ring['by']) > 0.0003:
            bad.append(f'the plate of the masters lies {plate} mm beside its place: {why} {m.ring}')
    for plate in ((0.06, 0.15), (0.3, -0.3)):
        lie.chord = lambda *a: 0.0
        why, rig, m = run('planted', 0, plate=plate)
        lie.chord = chord
        if m.ring and abs(m.ring['by']) < 0.0006:
            bad.append(
                f'planted: nobody counts that a bore is round, the plate lies {plate} mm beside its place: {m.ring}'
            )
    for k, v in (('16', 16.0074), ('25', 24.9931), ('40', 40.0072)):  # 6 um: a digit that was read wrong
        why, rig, m = run('typed wrong', 0, dict(rings=T_['rings'] | {k: v}))
        if m.ring or rig.S.L[0]['state'] != 'look' or 'certificate' not in rig.S.L[0]['why']:
            bad.append(f'the certificate of ring {k} was typed 6 um wrong: {why or "nobody notices"}')
    why, rig, m = run('the slot is deeper than anybody has typed', 0, dict(step=T_['step'] - 0.03))
    if m.deep or rig.S.L[0]['state'] != 'look' or 'micrometer' not in rig.S.L[0]['why']:
        bad.append(f'the slot is 0.03 mm deeper than typed: {why or "nobody notices"}')
    why, rig, m = run('slips', 1, change=lambda rig: rig.w.lies.update(low=rig.w.lies['low'] + 0.008), when=40)
    if 'moved in the jaws' not in why or m.chart:
        bad.append(f'the ground bar slips by 0.008 mm: {why or "nobody notices"}')
    n += 1
    rig = T.Rig('Gauge')
    rig.w.arm = 0.08
    rig.add('bar', dict(list=q['work'][1][1], par=q['work'][1][2]))
    rig.S.going = True
    why = rig.run()
    if rig.cell.m['Gauge'].chart or rig.S.L[0]['state'] != 'look' or 'from straight' not in rig.S.L[0]['why']:
        bad.append(f'the arm runs 0.1 mm from straight: {why or "nobody notices"}')
    return n, bad


# --- the queue ---
def queue():
    """The jobs of the plan with this list: what is offered, in which order, and what a person is told."""
    bad, slim = [], [dict.fromkeys(HEAD, '') | dict(motor=NAME, step='0', station='load', what=partlists.NARROW, act='fit', piece='Jaw')]  # fmt: skip
    q = table(made_up())
    old = q['work']
    alu, steel = dict(metal='alu', part='a part'), dict(metal='steel', part='a part')
    q['work'] = [
        *old[:3],
        ['job 1', '', {}, 5.0, 5.0],
        ['job 2', NAME, steel, 5.0, 5.0],
        ['job 3', NAME, alu, 5.0, 5.0],
        ['job 4', NAME, alu | dict(sizes=SIZES), 5.0, 5.0],
        ['job 5', 'Sother1a', alu, 5.0, 5.0],
        ['job 6', NAME, alu | dict(sizes=DEPTH), 5.0, 5.0],
    ]
    try:
        rig = T.Rig('Gauge')
        got = rig.S.first_line()
        L = [(r['name'], r['state']) for r in rig.S.L]
        want = [
            ('master rings', 'waits'),
            ('ground bar', 'waits'),
            ('first piece', 'waits'),
            ('job 3', 'waits'),
            ('master rings', 'waits'),
        ]
        want += [('job 4', 'waits'), ('job 6', 'waits'), ('job 5', 'refused'), ('job 1', 'refused'), ('job 2', 'waits')]  # fmt: skip
        if L != want:
            bad.append(f'the list has another order: {L}')
        why = {r['name']: r['why'] for r in rig.S.L if r['state'] == 'refused'}
        if got['can'] != 8 or 'no list' not in why.get('job 1', '') or 'nobody has proved' not in why.get('job 5', ''):
            bad.append(f'the list says {got}, {why}')
        table(slim + made_up())
        rig, said = T.Rig('Gauge'), []
        rig.add('wide', dict(list='bearing block', par=alu))
        rig.add('narrow', SPEC)
        rig.S.going = True
        rig.run(until=lambda: said.append(rig.cell.visit and rig.cell.visit['say']))
        said = ' '.join(dict.fromkeys(filter(None, said)))
        if 'The wide jaws have to' not in said or 'The narrow jaws have to' not in said:
            bad.append(f'nobody is told to change the jaws: {said}')
    finally:
        q['work'] = old
    return 3, bad


# --- stops ---
def ways(long, seed):
    """Stops, new starts and dropped jobs on the way of such a list."""
    table(made_up())
    film = T.Film('Gauge', SPEC, 1, 2.0)
    a, bad = T.stops(film, 60 if long else 16, seed)
    b, bad2 = T.drops(film, 15 if long else 4, seed + 1)
    return a + b, ([film.why] if film.why else []) + bad + bad2


def real(folder, name):
    """A list of the planner from start to end, on a part that lies beside its place."""
    d = pathlib.Path(folder)
    moves, pieces = ((d / f'{name}{e}').read_text(encoding='utf-8') for e in ('.csv', '.pieces.csv'))
    q = cells.load('Gauge')
    p = pathlib.Path(tempfile.mkdtemp(prefix='lists-')) / 'proved.csv'
    p.write_text(text([dict(list=name, faults='', sum=partlists.sum_of(moves, pieces), tables=CARD)], ['list', 'faults', 'sum', 'tables']), encoding='utf-8')  # fmt: skip
    q['lists'] = partlists.Lists({**q, 'lists': PLAYED}, d, p, CARD)
    q['lists'].q = q
    try:
        rows = q['lists'].read(name)
        q['lists'].seen = {name: dict(sum=q['lists'].proof[name]['sum'], why='', narrow=False)}
        no = ' '.join(dict.fromkeys(r[9]['size'] for r in rows if 'size' in r[9]))
        par = dict(metal='steel' if name.endswith('s') else 'alu', part=name, sizes=no)
        want, mid = {}, lambda k: q['sizes'][k]['size'] + (q['sizes'][k]['low'] + q['sizes'][k]['high']) / 2
        for r in rows:
            if r[9].get('drawn'):
                want.setdefault(q['sizes'][r[9]['size']]['kind'], {})[r[9]['size']] = mid(r[9]['size']) - r[9]['drawn']
        mean = lambda k: sum(want[k].values()) / len(want[k]) if k in want else 0.0

        def part(rig):
            """In the middle of the limits of the plan, which is not always what the solid has."""
            rig.w.tray = 2 if name.endswith('s') else 1
            rig.w.size, rig.w.deeper = mean('bore') / 2, mean('depth')

        rig, why, deep, off = one(dict(simcell.LIES), dict(list=name, par=par), part, measured(q))
    except ValueError as e:
        return 1, [f'{name}: {e}'], ''
    r = rig.S.L[-1]
    if not why and (deep > 0.05 or off > 0.1):
        why = f'the cone cuts {deep:.3f} mm too deep or not deep enough, or {off:.3f} mm beside its place'
    # sound parts: the cell judges all sizes of the plan itself, as far as the ground bar reaches
    hand = [w for w in r['results'] if 'hand' in w and re.search(r'\(I\d+\)', w['what'])]
    left = [w for w in hand if 'bar has not shown' not in w['why']]
    return 1, [f"{name}: {why or r['why']}"] if why or r['state'] != 'done' or left else [], f"{name}, {len(rows)} steps, {r['seconds'] / 60:.1f} minutes, depth {deep:.3f}, beside {off:.3f} mm. {r['why']}"  # fmt: skip


def work(job):
    t, (what, *more) = time.time(), job
    n, bad, *said = globals()[what](*more)
    return what, n, bad, ' '.join(said), time.time() - t


def main():
    args = [a for a in sys.argv[1:] if a[0] != '-']
    long = '--long' in sys.argv
    if args:
        L = sorted(p.stem for p in pathlib.Path(args[0]).glob('*.csv') if not p.stem.endswith('.pieces'))
        J = [('real', args[0], n) for n in L[:: 1 if long else max(1, len(L) // 20)]]
    else:
        J = [
            ('raised',),
            ('sizes',),
            ('flats',),
            ('masters',),
            ('joined', long),
            ('ways', long, 5),
            ('refused',),
            ('queue',),
        ] + [('ways', True, 6)] * long
    bad, n = [], 0
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        for what, k, b, said, s in workers.results(pool, work, J):
            print(f'{what}: {k} looks, {len(b)} wrong ({s:.0f} s) {said}', flush=True)
            bad += [f'{what}, {x}' for x in b]
            n += k
    print(*bad, sep='\n')
    print(f"test_lists.py: {n} looks, {'all fine' if not bad else f'{len(bad)} wrong'}")
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
