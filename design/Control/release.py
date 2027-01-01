"""May this line or this cell run? The control program asks here before it opens the real drives. Without the signatures it stays off.

The tests come from FirstLine/Papers: validation.csv (V1 to V11), validation_cells.csv, Electrician/tests.csv and the hazard list. The answers belong to one line that somebody has built,
so they stand in release.csv next to this file and never in the repository. The computer of the cells has a release.csv of its own.

python release.py [CELL]     what is still unsigned, for the line or for one cell
python release.py --write    writes release.csv, to be filled in at the line. Answers that are already there stay
python release.py --test     tries wrong, old, missing and changed answers. None of them may open the line or a cell

before = power: needed before the line or the cell gives power to a motor at all. These allow only python run.py [CELL] --validation, for the person who does the tests of the second group
before = work: needed before anybody works with it
"""

import csv, datetime as dt, hashlib, pathlib, sys

H = pathlib.Path(__file__).resolve().parent
P = H.parent / 'FirstLine/Papers'
FILE = H / 'release.csv'
HEAD = ['no', 'before', 'what', 'passes_if', 'result', 'name', 'date']
FIRST = ('V6', 'V8')  # guard and instruction: they need no power
LATE = ('E10',)  # needs the line and the cells at full load, so it cannot come before the power
CELLS = ('Motors', 'Mill', 'Lathe', 'Gauge', 'Axis', 'Lift', 'LongMill')
CELL_FIRST = (
    'MO-3',
    'MI-5',
    'LA-8',
)  # laser box without the laser, strength of the two housings: before a spindle turns or the laser has mains
CELL_GUARD = dict(
    V3='work', V6='power'
)  # the cells stand inside the guard of the line, and the motor cell has an open front. So doors and guard are proven before the first cell runs
CELL_ELECTRIC = (
    'E1',
    'E2',
    'E3',
    'E4',
    'E5',
    'E6',
    'E7',
    'E8',
    'E9',
)  # each cell is wired at another time than the line, so it has its own answers
SHARED = (
    'CC-1',
    'CC-3',
    'CC-6',
)  # tests at the cabinet of the cells that every cell needs. CC-2 needs all four and stands with the line
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
short = lambda text: hashlib.sha256(text.encode()).hexdigest()[:8]


def hazards(no, where=None):
    """One signature for the hazards of a place, or for the whole list. It ends when a line changes."""
    h = [r for r in rd(P / 'hazards.csv') if where is None or r['where'] in where]
    said = '\n'.join('|'.join(r[k] for k in ('no', 'where', 'hazard', 'how_it_can_happen', 'measure')) for r in h)
    name = '' if where is None else f' at {" and ".join(where)}'
    return dict(
        no=no,
        before='power',
        what=f'{len(h)} hazards{name} of FirstLine/Papers/hazards.csv, list {short(said)}',
        passes_if='A competent person has checked every line on this line and signed it',
    )


def settings(no, file):
    return dict(
        no=no,
        before='power',
        what=f"Settings of the safety controller, {file}, list {short((H.parent / file).read_text(encoding='utf-8'))}",
        passes_if='Two people have compared every value, the report is printed and its checksum noted',
    )


def wanted(place='line'):
    """Every signature that the line or this cell needs, with the text as it stands today."""
    tests, cells = rd(P / 'Electrician/tests.csv'), rd(P / 'validation_cells.csv')
    row = lambda r, no, before: dict(no=no, before=before, what=f"{r['what']}: {r['how']}", passes_if=r['passes_if'])
    if place == 'line':
        R = [hazards('HZ'), settings('SC', 'Electrical/Safety/settings.md')]
        for r in tests:
            when = 'work' if r['no'] in LATE else 'power'
            R += [dict(no=r['no'], before=when, what=f"{r['test']}: {r['where']}", passes_if=r['passes_if'])]
        for r in rd(P / 'validation.csv'):
            when = 'power' if r['no'] in FIRST else 'work'
            R += [dict(no=r['no'], before=when, what=f"{r['function']}: {r['how']}", passes_if=r['passes_if'])]
        return R
    if place not in CELLS:
        raise ValueError(f'no cell {place}')
    own = [r for r in cells if r['where'] == place and r['kind'] == 'safety']
    R = [hazards(f'HZ-{place}', (place, 'Cells cabinet')), settings(f'SC-{place}', 'Electrical/Cells/settings.md')]
    for r in rd(P / 'validation.csv'):  # signed once for all cells, and again when the machines are in
        if r['no'] in CELL_GUARD:
            what = f"{r['function']}, before the first cell runs: {r['how']}"
            R += [dict(no=f"{r['no']}-cells", before=CELL_GUARD[r['no']], what=what, passes_if=r['passes_if'])]
    for r in tests:
        if r['no'] in CELL_ELECTRIC:
            what = f"{r['test']}, only this cell and its cabinets: {r['where']}"
            R += [dict(no=f"{r['no']}-{place}", before='power', what=what, passes_if=r['passes_if'])]
    if not own:  # an option: it may not run only because nobody wrote its tests
        what = 'Safety tests of this cell: the papers have none'
        R += [dict(no=f'NT-{place}', before='power', what=what, passes_if='A competent person has written them, done them and signed them')]  # fmt: skip
    for r in cells:
        if r['where'] == 'Cells cabinet' and r['no'] in SHARED:
            R += [row(r, f"{r['no']}-{place}", 'work')]
    return R + [row(r, r['no'], 'power' if r['no'] in CELL_FIRST else 'work') for r in own]


def everything():
    return [*{r['no']: r for place in ('line', *CELLS) for r in wanted(place)}.values()]


def good(w, r, today):
    """'' or why this answer does not count."""
    if r is None:
        return 'not in release.csv'
    if any((r.get(k) or '') != w[k] for k in ('what', 'passes_if')):
        return 'the test has changed since it was signed'
    if (r.get('result') or '').strip().lower() != 'passed':
        return 'not passed'
    if not (r.get('name') or '').strip():
        return 'no name'
    try:
        d = dt.date.fromisoformat((r.get('date') or '').strip())
    except ValueError:
        return 'no date like 2027-01-31'
    return 'the date lies in the future' if d > today else ''


def unsigned(validation=False, file=FILE, today=None, place='line'):
    """What stands in the way, as (number, reason). validation: only what is needed before the tests under power."""
    file = pathlib.Path(file)
    have = {}
    for r in rd(file) if file.exists() else []:
        have[r.get('no')] = None if r.get('no') in have else r  # a number that stands there twice counts for nothing
    out = [(w, good(w, have.get(w['no']), today or dt.date.today())) for w in wanted(place)]
    return [(w['no'], why) for w, why in out if why and (w['before'] == 'power' or not validation)]


def write(file=FILE):
    file = pathlib.Path(file)
    old = {r['no']: r for r in rd(file)} if file.exists() else {}
    with open(file, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, HEAD, lineterminator='\n')
        w.writeheader()
        for r in everything():
            o = old.get(r['no'], {})
            same = all(o.get(k) == r[k] for k in ('what', 'passes_if'))
            w.writerow(r | {k: o.get(k, '') if same else '' for k in ('result', 'name', 'date')})


def test():
    import tempfile

    F = pathlib.Path(tempfile.mkdtemp()) / 'release.csv'
    bad, n = [], 0
    day = dt.date(2027, 3, 1)

    def ok(v, what):
        nonlocal n
        n += 1
        v or bad.append(what)

    def put(change=lambda R: None):
        write(F)
        R = [r | dict(result='passed', name='A. Tester', date='2027-02-01') for r in rd(F)]
        R = change(R) or R
        with open(F, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, HEAD, lineterminator='\n')
            w.writeheader()
            w.writerows(R)
        return {k for k, _ in unsigned(False, F, day)}, {k for k, _ in unsigned(True, F, day)}

    whole = {w['no'] for w in wanted()}
    numbers = {w['no'] for w in everything()}
    texts = {tuple(w.values()) for place in ('line', *CELLS) for w in wanted(place)}
    ok(len(numbers) == len(texts), 'two different signatures have the same number')
    ok(all({'V3-cells', 'V6-cells'} <= {w['no'] for w in wanted(c)} for c in CELLS), 'a cell may run without the guard')
    asked = {r['no'] for r in rd(P / 'validation_cells.csv') if r['kind'] == 'safety' and r['where'] in CELLS}
    ok(asked <= numbers, f'safety tests that nobody is asked for: {asked - numbers}')
    ok({*CELL_FIRST} <= asked, 'a test that has to come first is not in the papers')
    ok({k for k, _ in unsigned(False, F, day)} == whole, 'a line without the file may run')
    write(F)
    ok({k for k, _ in unsigned(False, F, day)} == whole, 'an empty form lets the line run')
    ok({'E1', 'E8', 'V1', 'V10', 'V11', 'HZ', 'SC'} <= whole, 'a test is not asked for')
    ok(put() == (set(), set()), 'a complete form is refused')
    F.unlink()

    def one(no, **new):
        def change(R):
            [r.update(new) for r in R if r['no'] == no]

        return change

    for what, change in (
        ('failed', one('V1', result='failed')),
        ('open', one('V1', result='')),
        ('no name', one('V1', name=' ')),
        ('no date', one('V1', date='')),
        ('a date that is none', one('V1', date='last week')),
        ('a date in the future', one('V1', date='2027-04-01')),
        ('another text', one('V1', passes_if='looks good')),
        ('a missing line', lambda R: [r for r in R if r['no'] != 'V1']),
        ('two lines', lambda R: R + [r for r in R if r['no'] == 'V1']),
    ):
        ok(put(change) == ({'V1'}, set()), f'V1 with {what}: the line may run')
        F.unlink()
    for no in ('HZ', 'SC', 'E5', 'V6'):
        ok(put(one(no, result='')) == ({no}, {no}), f'without {no} there is power for the motors')
        F.unlink()
    ok(
        put(one('HZ', what='143 hazards of FirstLine/Papers/hazards.csv, list 00000000'))[1] == {'HZ'},
        'an old hazard list counts',
    )
    write(F)
    ok([k for k, _ in unsigned(False, F, day)] == ['HZ'], 'writing the form again loses answers or keeps an old one')
    F.unlink()
    for c in CELLS:  # each cell alone: the signatures of the line or of another cell do not open it
        mine = {w['no'] for w in wanted(c)}
        early = {w['no'] for w in wanted(c) if w['before'] == 'power'}
        look = lambda trial=False, c=c: {k for k, _ in unsigned(trial, F, day, c)}
        ok(look() == mine and look(True) == early, f'{c} without the file may run')
        put()
        ok(look() == set(), f'{c}: a complete form is refused')
        F.unlink()
        put(lambda R, mine=mine: [r | dict(result='') if r['no'] in mine else r for r in R])
        ok(look() == mine and look(True) == early, f'{c} runs with the signatures of others')
        ok({k for k, _ in unsigned(False, F, day)} == set(), f'the line asks for the signatures of {c}')
        F.unlink()
        for no in sorted(mine):
            put(one(no, result='failed'))
            ok(look() == {no} and look(True) == {no} & early, f'{c} runs although {no} has failed')
            F.unlink()
    print(
        f'release of a line: {len(whole)} signatures, {n} checks, wrong {len(bad)}', *bad, sep='\n   ' if bad else ' '
    )
    return bad


def main():
    if '--test' in sys.argv:
        return 1 if test() else 0
    if '--write' in sys.argv:
        write()
        print(f'{FILE.name} written. Fill in result, name and date at the line')
    place = next((a for a in sys.argv[1:] if a in CELLS), 'line')
    left = unsigned(place=place)
    first = {k for k, _ in unsigned(True, place=place)}
    for k, why in left:
        print(f"{k:12} {'before any power' if k in first else 'before work':17} {why}")
    print(
        f'{len(left)} of {len(wanted(place))} signatures for {place} missing'
        if left
        else f'all signatures for {place} are there'
    )
    return 1 if left else 0


if __name__ == '__main__':
    sys.exit(main())
