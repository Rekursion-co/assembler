"""run.py --backup and --restore on a folder of its own: every file of a built line comes back, byte by byte, and nothing is lost on the way.
python test_backup.py    returns 1 if a file is missing"""

import contextlib, fnmatch, io, pathlib, re, sys, tempfile

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import run

LINE = ('site.json', 'cameras.csv', 'release.csv', 'pace.json', 'pace_Motors.json', 'bench_N01.json', 'bench_Gauge.json', 'learned/zero.json', 'learned/N16/top.png', 'records/journal.jsonl', 'records/Mill.list', 'registers.json', 'ring.json')  # fmt: skip
OTHER = ('bench_trials.json', 'run.py', 'address.csv')  # of the repository: they come with it


def fill(folder, names, word):
    for n in names:
        (folder / n).parent.mkdir(parents=True, exist_ok=True)
        (folder / n).write_bytes(f'{word} {n}'.encode() + bytes(range(256)))


def test():
    bad, look = [], lambda p: {str(f.relative_to(p)).replace('\\', '/'): f.read_bytes() for f in p.rglob('*') if f.is_file()}  # fmt: skip
    ask = lambda ok, what: ok or bad.append(what)
    # every file that git leaves out here belongs to one line, so it must be in the copy
    for g in re.findall(r'^design/Control/(\S+)$', (H.parents[1] / '.gitignore').read_text(encoding='utf-8'), re.M):
        ask(
            any(fnmatch.fnmatch(g.strip('/'), o.split('/')[0]) for o in run.OURS),
            f'.gitignore names {g}, and --backup does not copy it',
        )
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        a, b, new = d / 'old computer', d / 'stick', d / 'new computer'
        fill(a, LINE + OTHER, 'first')
        z = run.backup(b, a)
        ask(set(look(z)) == set(LINE), f'the copy has other files: {sorted(set(look(z)) ^ set(LINE))}')
        new.mkdir()
        ask(run.restore(z, new) == 0, 'the copy does not come back on an empty computer')
        ask(look(new) == look(z), 'on the new computer something differs')
        fill(a, LINE, 'later')
        fill(a, ('bench_N16.json',), 'later')
        was = look(a)
        ask(run.restore(z, a) == 0, 'the copy does not come back over a line that works')
        now = look(a)
        ask({k: now[k] for k in LINE} == look(z), 'the old state is not back')
        ask(now['bench_N16.json'] == was['bench_N16.json'], 'a younger file is gone')
        ask(all(now[k] == was[k] for k in OTHER), 'a file of the repository was changed')
        kept = list((b / 'before_restore').iterdir())
        ask(len(kept) == 1 and look(kept[0]) == {k: v for k, v in was.items() if k not in OTHER}, 'the state before is not kept')  # fmt: skip
        ask(len({run.backup(b, a) for _ in range(3)}) == 3, 'two copies in one second fall into one folder')
        before = look(a)
        ask(run.restore(b, a) == 1 and look(a) == before, 'a folder that is no copy was taken')
    return bad


if __name__ == '__main__':
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        bad = test()
    print(f'backup and restore: {len(LINE)} files of a line, {len(bad)} faults')
    [print('  ', b) for b in bad]
    sys.exit(bool(bad))
