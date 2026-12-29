"""What has to be looked at now and then in the cells, because no sensor shows it all the time. The table is cells/care.csv, the answers are kept with their dates in the list of the cell.

kind   job     the cell does it by itself: a list of moves that ends well only when all is well
       look    a person looks and presses Yes or No on the page
       signal  a person moves something, and the program sees the signal go away and come back
days: so often. first: "now" asks before the first job, "later" counts from the first job on.
From three quarters of that time on the page asks. When the time is over, or after a No, the job on the way is finished and no new one begins.

python care.py --test   plays 200 days with a made up clock, then plants mistakes that have to be noticed
"""

import csv, pathlib, sys, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
DAY = 86400.0
EARLY = 0.75  # share of the time after which the page begins to ask
AWAY = 0.5  # s that a signal has to be away before its coming back counts: a wave in the tank is shorter
KINDS = ('job', 'look', 'signal')


def table(path=H / 'cells/care.csv'):
    return list(csv.DictReader(open(path, encoding='utf-8-sig', newline='')))


def wrong(rows, cells):
    """What is wrong with the table. cells: name -> what cells/<Cell>.json holds."""
    out, seen = [], set()
    for r in rows:
        n = f"{r['cell']}, {r['name']}"
        if n in seen:
            out.append(f'{n}: stands there twice')
        seen.add(n)
        q = cells.get(r['cell'])
        if q is None:
            out.append(f'{n}: no such cell')
            continue
        try:
            if not 0 < float(r['days']) <= 366:
                raise ValueError
        except ValueError:
            out.append(f"{n}: {r['days']!r} is no number of days")
        if r['kind'] not in KINDS or r['first'] not in ('now', 'later'):
            out.append(f"{n}: {r['kind']} and {r['first']} are not known")
        if r['kind'] == 'job' and r['what'] not in q['played']:
            out.append(f"{n}: the list {r['what']} was never played")
        if r['kind'] == 'signal' and q['signals'].get(r['what'], {}).get('kind') != 'di':
            out.append(f"{n}: {r['what']} is no signal with two states")
        if r['kind'] != 'job' and not r['ask']:
            out.append(f'{n}: nobody knows what to do')
        if r['kind'] != 'signal' and not r['no']:
            out.append(f'{n}: nobody knows what to do after a No')
    return out


class Care:
    def __init__(s, cell, keep=lambda r: None, rows=None, clock=time.time):
        s.rows = [r for r in (table() if rows is None else rows) if r['cell'] == cell]
        s.keep, s.clock = keep, clock
        s.last = {}  # name -> the last answer
        s.off = {}  # signal -> since when it is away

    def heard(s, r):
        """An answer from the list on the disk."""
        s.last[r['care']] = r

    def note(s, name, ok, by):
        r = dict(care=name, at=round(s.clock(), 1), date=time.strftime('%Y-%m-%d %H:%M', time.localtime(s.clock())), ok=bool(ok), by=by)  # fmt: skip
        s.heard(r)
        s.keep(r)

    def rest(s):
        """Everything counts as done just now. For tests and trials without hardware."""
        for r in s.rows:
            s.note(r['name'], True, 'trial')

    def left(s, r):
        """Days until it is due. 0 or less: no new job begins. None: nothing was asked for yet, and it may wait for the first job."""
        q = s.last.get(r['name'])
        if q is None:
            return 0.0 if r['first'] == 'now' else None
        gone = (s.clock() - q['at']) / DAY
        # a clock that was set back would never ask again
        return 0.0 if not q['ok'] or gone < -1.0 else float(r['days']) - gone

    def begins(s):
        """The first job begins: what may wait counts from now on."""
        for r in s.rows:
            if s.left(r) is None:
                s.note(r['name'], True, 'the first job began')

    def bad(s, r):
        return not s.last.get(r['name'], {'ok': True})['ok']

    def open(s):
        """What the page asks for now, as (number in the table of this cell, row, days left)."""
        out = []
        for i, r in enumerate(s.rows):
            n = s.left(r)
            if n is not None and (s.bad(r) or r['kind'] != 'job' and n <= (1 - EARLY) * float(r['days'])):
                out.append((i, r, n))
        return out

    def job(s):
        """The row of a job that the cell has to do by itself now, or None. After a bad end a person has to repair something first."""
        return next((r for r in s.rows if r['kind'] == 'job' and (s.left(r) or 0) <= 0 and not s.bad(r) and s.left(r) is not None), None)  # fmt: skip

    def stops(s, but=None):
        """'' or why no new job may begin. but: the name of the look that this job is for."""
        for _, r, n in s.open():
            if n <= 0 and r['name'] != but:
                return r['no'] if s.bad(r) and r['no'] else r['ask']
        return ''

    def watch(s, sees):
        """In every round. sees: name of a signal -> True, False or None."""
        for r in s.rows:
            if r['kind'] != 'signal':
                continue
            v, t = sees(r['what']), s.clock()
            if v is None:
                s.off.pop(r['what'], None)  # a broken wire is no answer
            elif not v:
                s.off.setdefault(r['what'], t)
            elif r['what'] in s.off and t - s.off.pop(r['what']) >= AWAY and any(q[1] is r for q in s.open()):
                s.note(r['name'], True, 'signal')

    def may(s, x):
        """'' or why the answer is not taken. x: number of the row."""
        if not isinstance(x, int) or isinstance(x, bool) or not 0 <= x < len(s.rows):
            return 'nobody asked for that'
        r = s.rows[x]
        if r['kind'] != 'look':
            return 'the cell sees that by itself'
        return '' if any(i == x for i, *_ in s.open()) else 'that was answered already'

    def answer(s, x, ok):
        why = s.may(x)
        if not why:
            s.note(s.rows[x]['name'], ok, 'person')
        return why

    def view(s):
        return [
            dict(
                nr=i,
                name=r['name'],
                ask=(r['no'] if s.bad(r) and r['no'] else r['ask']),
                buttons=r['kind'] == 'look',
                due=n <= 0,
                days=round(max(n, 0.0), 1),
                last=s.last.get(r['name'], {}).get('date', ''),
            )
            for i, r, n in s.open()
        ]


# --- test ---
ROWS = [
    dict(cell='X', name='springs', days='30', first='now', kind='job', what='block', ask='', no='change the springs'),
    dict(cell='X', name='glue', days='1', first='later', kind='look', what='', ask='look at the glue', no='clean it'),
    dict(cell='X', name='float', days='30', first='now', kind='signal', what='Level', ask='push the float', no=''),
]
CELL = dict(played=['block'], signals={'Level': dict(kind='di'), 'Volts': dict(kind='ai')})


def play(made=Care, days=200.0, lazy=()):
    """A cell with a job every two hours and a person who answers in the morning. lazy: names that nobody looks at. Gives what went wrong."""
    now, disk, bad = [1.8e9], [], []
    c = made('X', disk.append, ROWS, lambda: now[0])
    jobs, made_, asked, done = 0, 0, dict.fromkeys(('springs', 'glue', 'float'), 0), {}
    level = True
    for h in range(int(days * 24)):
        now[0] += 3600.0
        if h % 24 == 8:
            for i, r, _ in c.open():
                if r['name'] in lazy:
                    continue
                asked[r['name']] += 1
                done[r['name']] = now[0]
                if r['kind'] == 'look':
                    c.answer(i, True)
                elif r['kind'] == 'signal':
                    for level in (True, False, False, True):
                        c.watch(lambda n: level)  # noqa: B023
                        now[0] += 1.0
        c.watch(lambda n: level)  # noqa: B023
        if h % 100 == 50:  # a new start of the program
            c = made('X', disk.append, ROWS, lambda: now[0])
            [c.heard(r) for r in disk]
        if h % 2:
            continue
        r = c.job()
        if r:
            made_ += 1
            done['springs'] = now[0]
            c.note('springs', True, 'job')
        if c.stops():
            continue
        c.begins()
        jobs += 1
        done.setdefault('glue', now[0])
        for r in ROWS:
            if now[0] - done.get(r['name'], 0.0) > float(r['days']) * DAY + 7200:
                bad.append(f"a job began although {r['name']} was too old")
                return bad, jobs
    if not lazy and jobs < 0.9 * days * 12:
        bad.append(f'only {jobs} jobs in {days:g} days')
    if not lazy and not (days / 30 <= made_ + 1 and made_ <= days / 25 and days * 0.9 <= asked['glue'] <= days * 1.1):
        bad.append(f'{made_} blocks and {asked} asked in {days:g} days')
    if any(not {'at', 'date', 'ok', 'by'} <= r.keys() for r in disk):
        bad.append('an answer without its date')
    return bad, jobs


def test():
    import cells

    bad = wrong(table(), {c: cells.load(c) for c in cells.CELLS})
    b, jobs = play()
    bad += b
    for n in ('glue', 'float'):  # nobody answers: the work ends by itself
        b, few = play(lazy=(n,))
        bad += b + ([f'nobody looks at {n}, and {few} jobs are made'] if few > (40 * 12 if n != 'glue' else 24) else [])
    t = [1.8e9]
    c = Care('X', rows=ROWS, clock=lambda: t[0])
    c.rest()
    if c.open() or c.stops() or c.job():
        bad.append('asks although everything was done')
    c.note('glue', False, 'person')
    if c.stops() != 'clean it' or c.may(1) or c.stops('glue'):
        bad.append(f'after a No: {c.stops()}')
    c.answer(1, True)
    c.note('springs', False, 'job')
    if c.job() or c.stops() != 'change the springs' or c.stops('springs') or not c.may(0):
        bad.append('after a bad block the cell tries again by itself or goes on')
    c.rest()
    t[0] -= 40 * DAY  # the battery of the clock is empty
    if not c.stops():
        bad.append('a clock that was set back is not noticed')
    t[0] += 80 * DAY
    for x in (True, None, 1.5, 9, -1, 0, 2):
        if not c.may(x):
            bad.append(f'takes the answer {x}')
    c.watch(lambda n: False)
    c.watch(lambda n: True)  # too short
    c.watch(lambda n: None)
    t[0] += 9
    c.watch(lambda n: True)
    if not any(r['name'] == 'float' for _, r, _ in c.open()):
        bad.append('a wave or a broken wire counts as an answer')

    # planted: each has to be noticed
    def broken(**more):
        return type('Broken', (Care,), more)

    P = {
        'the answers are not kept': lambda: play(broken(note=lambda s, n, ok, by: s.heard(dict(care=n, at=s.clock(), ok=ok, by=by))))[0],
        'nothing ever gets old': lambda: play(broken(left=lambda s, r: 30.0))[0],
        'the days count as hours': lambda: play(broken(left=lambda s, r: Care.left(s, dict(r, days=float(r['days']) / 24))))[0],
        'the days count twice': lambda: play(broken(left=lambda s, r: Care.left(s, dict(r, days=float(r['days']) * 2))), lazy=('glue',))[0],
        'late answers stop nothing': lambda: play(broken(stops=lambda s, but=None: ''), lazy=('float',))[0],
        'the block is never made': lambda: play(broken(job=lambda s: None))[0],
    }  # fmt: skip
    for k, v in (
        ('an unknown cell', dict(cell='Y')), ('no number of days', dict(days='often')), ('0 days', dict(days='0')), ('an unknown kind', dict(kind='smell')),
        ('a list that was never played', dict(what='other')), ('no sentence after a No', dict(no='')),
    ):  # fmt: skip
        P[f'the table: {k}'] = lambda v=v: wrong([dict(ROWS[0], **v)], dict(X=CELL))
    P['the table: a signal with volts'] = lambda: wrong([dict(ROWS[2], what='Volts')], dict(X=CELL))
    P['the table: no question'] = lambda: wrong([dict(ROWS[1], ask='')], dict(X=CELL))
    P['the table: the same twice'] = lambda: wrong([ROWS[1], ROWS[1]], dict(X=CELL))
    missed = [k for k, f in P.items() if not f()]
    bad += [f'planted and not noticed: {k}' for k in missed] + wrong(ROWS, dict(X=CELL))
    print(*bad, sep='\n')
    print(f'care.py: {len(table())} looks, 200 days with {jobs} jobs played, planted {len(P) - len(missed)} of {len(P)} noticed, wrong {len(bad)}')  # fmt: skip
    return 1 if bad else 0


if __name__ == '__main__':
    if '--test' not in sys.argv:
        print(__doc__)
    sys.exit(test() if '--test' in sys.argv else 1)
