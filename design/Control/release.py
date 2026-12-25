"""May this line run? The control program asks here before it opens the real drives. Without the signatures it stays off.

The tests come from Papers/validation.csv (V1 to V10), Papers/Electrician/tests.csv (E1 to E8) and the hazard list. The answers belong to one line that somebody has built, so they stand
in release.csv next to this file and never in the repository.

python release.py            what is still unsigned
python release.py --write    writes release.csv, to be filled in at the line. Answers that are already there stay
python release.py --test     tries wrong, old, missing and changed answers. None of them may open the line

before = power: needed before the line gives power to a motor at all. These allow only python run.py --validation, for the person who does the tests of the second group
before = work: needed before anybody works with the line
An answer counts when the result is "passed", with a name and a date. If the text of a test or the hazard list changes afterwards, it counts no more.
This is a reminder that cannot be overlooked and not a safety device. It does not know whether a signature is true.
"""

import csv, datetime as dt, hashlib, pathlib, sys

H = pathlib.Path(__file__).resolve().parent
P = H.parent / 'Papers'
FILE = H / 'release.csv'
HEAD = ['no', 'before', 'what', 'passes_if', 'result', 'name', 'date']
FIRST = ('V6', 'V8')  # guard and instruction: they need no power
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def wanted():
    """Every signature that this line needs, with the text as it stands today."""
    h = rd(P / 'hazards.csv')
    said = '\n'.join('|'.join(r[k] for k in ('no', 'where', 'hazard', 'how_it_can_happen', 'measure')) for r in h)
    R = [
        dict(
            no='HZ',
            before='power',
            what=f'{len(h)} hazards of Papers/hazards.csv, list {hashlib.sha256(said.encode()).hexdigest()[:8]}',
            passes_if='A competent person has checked every line on this line and signed it',
        ),
        dict(
            no='SC',
            before='power',
            what='Settings of the safety controller, Electrical/Safety/settings.md',
            passes_if='Two people have compared every value, the report is printed and its checksum noted',
        ),
    ]
    R += [
        dict(no=r['no'], before='power', what=f"{r['test']}: {r['where']}", passes_if=r['passes_if'])
        for r in rd(P / 'Electrician/tests.csv')
    ]
    R += [
        dict(
            no=r['no'],
            before='power' if r['no'] in FIRST else 'work',
            what=f"{r['function']}: {r['how']}",
            passes_if=r['passes_if'],
        )
        for r in rd(P / 'validation.csv')
    ]
    return R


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


def unsigned(validation=False, file=FILE, today=None):
    """What stands in the way, as (number, reason). validation: only what is needed before the tests under power."""
    file = pathlib.Path(file)
    have = {}
    for r in rd(file) if file.exists() else []:
        have[r.get('no')] = None if r.get('no') in have else r  # a number that stands there twice counts for nothing
    out = [(w, good(w, have.get(w['no']), today or dt.date.today())) for w in wanted()]
    return [(w['no'], why) for w, why in out if why and (w['before'] == 'power' or not validation)]


def write(file=FILE):
    file = pathlib.Path(file)
    old = {r['no']: r for r in rd(file)} if file.exists() else {}
    with open(file, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, HEAD, lineterminator='\n')
        w.writeheader()
        for r in wanted():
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
    ok({k for k, _ in unsigned(False, F, day)} == whole, 'a line without the file may run')
    write(F)
    ok({k for k, _ in unsigned(False, F, day)} == whole, 'an empty form lets the line run')
    ok({'E1', 'E8', 'V1', 'V10', 'HZ', 'SC'} <= whole, 'a test is not asked for')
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
        put(one('HZ', what='143 hazards of Papers/hazards.csv, list 00000000'))[1] == {'HZ'},
        'an old hazard list counts',
    )
    write(F)
    ok([k for k, _ in unsigned(False, F, day)] == ['HZ'], 'writing the form again loses answers or keeps an old one')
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
    left = unsigned()
    first = {k for k, _ in unsigned(True)}
    for k, why in left:
        print(f"{k:4} {'before any power' if k in first else 'before work':17} {why}")
    print(f'{len(left)} of {len(wanted())} signatures missing' if left else 'all signatures are there')
    return 1 if left else 0


if __name__ == '__main__':
    sys.exit(main())
