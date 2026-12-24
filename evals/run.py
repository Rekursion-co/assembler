"""Runs the checks and models and compares them with the last accepted state.

python evals/run.py                  quick checks and all models, about 20 seconds
python evals/run.py --tier standard  adds the slower checks, about a minute
python evals/run.py --tier full      adds the checks that need FreeCAD or real time, about five minutes
python evals/run.py --only sweep     one check
python evals/run.py --accept         writes evals/baseline.csv. Explain every changed line in your pull request

The command fails when something got worse than evals/baseline.csv. A fault that is listed there does not
stop you, because it was there before. It has an issue on the board and waits for somebody to fix it.
"""

import argparse
import csv
import os
import pathlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from models.run import calculate  # noqa: E402

TIERS = ['quick', 'standard', 'full']
BASE = HERE / 'baseline.csv'
RANK = {'PASS': 0, 'NO DATA': 1, 'FAIL': 2}
FREECAD = os.environ.get('FREECAD_PYTHON', 'C:/Program Files/FreeCAD 26.3/bin/python.exe')


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def missing(needs):
    """Why a check cannot run on this computer, or an empty text."""
    if needs == 'freecad' and not pathlib.Path(FREECAD).exists():
        return 'FreeCAD not found, set FREECAD_PYTHON'
    if needs in ('freecad', 'release') and not any((ROOT / 'design/Machines/N07').glob('*.step')):
        return 'needs the release pack, see design/README.md'
    return ''


def one(c):
    why = missing(c['needs'])
    if why:
        return dict(id=c['id'], status='SKIPPED', value='', seconds=0, last=why)
    python = [FREECAD, '-B', '-W', 'ignore'] if c['needs'] == 'freecad' else [sys.executable, '-B']
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', PYTHONIOENCODING='utf-8')
    t = time.time()
    p = subprocess.run(
        [*python, *c['command'].split()],
        cwd=ROOT / 'design',
        env=env,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    lines = [x for x in (p.stdout + p.stderr).splitlines() if x.strip()]
    if p.returncode:
        print(f"\n--- {c['id']} failed\n" + '\n'.join(lines[-25:]) + '\n---', flush=True)
    return dict(
        id=c['id'],
        status='FAIL' if p.returncode else 'PASS',
        value='',
        seconds=round(time.time() - t),
        last=lines[-1][:110] if lines else '',
    )


def worse(now, old):
    if old is None:
        return now['status'] != 'PASS'
    if RANK[now['status']] > RANK[old['status']]:
        return True
    if now['status'] == old['status'] == 'FAIL' and now['value'] not in ('', None) and old['value']:
        a, b = float(now['value']), float(old['value'])
        slack = 0.005 * abs(b) + 1e-6
        return a > b + slack if now['better'] == 'lower' else a < b - slack
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tier', choices=TIERS, default='quick')
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--accept', action='store_true')
    ap.add_argument('--accept-worse', nargs='*', default=[], metavar='ID', help='say in the pull request why')
    ap.add_argument('--workers', type=int, default=max(2, min(6, (os.cpu_count() or 4) // 2)))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    wanted = TIERS[: TIERS.index(a.tier) + 1]
    checks = [c for c in table(HERE / 'registry.csv') if (c['id'] in a.only if a.only else c['tier'] in wanted)]

    t = time.time()
    first = [c for c in checks if c['id'] == 'plant']  # other checks read the control plan that this one writes
    timed = [c for c in checks if c['id'] in ('realtime', 'realpath')]  # must have the computer for itself
    rest = [c for c in checks if c not in first + timed]
    rest.sort(key=lambda c: c['id'] not in ('bench', 'drivers', 'vision', 'feeds'))  # the long ones first

    def loud(c):
        d = one(c)
        print(f"  {d['status']:8}{d['id']:14}{d['seconds']:>4} s", flush=True)
        return d

    done = [loud(c) for c in first]
    with ThreadPoolExecutor(a.workers) as pool:
        done += pool.map(loud, rest)
    done += [loud(c) for c in timed]
    if not a.only:
        done += [
            dict(id=r.id, status=r.status, value=r.value, better=r.better, seconds=0, last=r.worst[:110])
            for r in calculate()
        ]

    old = {r['id']: r for r in table(BASE)} if BASE.exists() else {}
    bad = [d for d in done if d['status'] != 'SKIPPED' and worse(d, old.get(d['id']))]
    fixed = [d for d in done if d['status'] == 'PASS' and old.get(d['id'], d)['status'] != 'PASS']
    print()
    for d in done:
        if '.' not in d['id'] or d in bad or d in fixed:
            print(
                f"{'NEW' if d['id'] not in old and d in bad else 'WORSE' if d in bad else 'FIXED' if d in fixed else d['status']:8}{d['id']:32}{d['last']}"
            )
    n = {s: sum(d['status'] == s for d in done) for s in ('PASS', 'FAIL', 'NO DATA', 'SKIPPED')}
    print(
        f"\n{n['PASS']} pass, {n['FAIL']} fail, {n['NO DATA']} without data, {n['SKIPPED']} skipped. {time.time() - t:.0f} s"
    )

    if a.accept or a.accept_worse:
        no = {d['id'] for d in bad if d['id'] in old and d['id'] not in a.accept_worse}
        keep = {d['id']: d for d in done if d['status'] != 'SKIPPED' and d['id'] not in no}
        issue = {c: f['id'] for f in table(ROOT / 'planning/findings.csv') for c in f['check'].split()}
        ids = [i for i in old if i not in keep] + list(keep)
        with open(BASE, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['id', 'status', 'value', 'better', 'finding'])
            for i in sorted(ids):
                d = keep.get(i) or old[i]
                w.writerow(
                    [
                        i,
                        d['status'],
                        '' if d['value'] is None else d['value'],
                        d.get('better', ''),
                        issue.get(i, '') if d['status'] != 'PASS' else '',
                    ]
                )
        print('baseline written:', len(ids), 'lines')
        if no:
            print('NOT accepted, because worse than before:', ', '.join(sorted(no)))
        return 1 if no else 0
    if fixed:
        print(
            'Better than before:',
            ', '.join(d['id'] for d in fixed),
            '\nRun again with --accept so that it stays that way.',
        )
    if bad:
        print('Worse than the accepted state:', ', '.join(d['id'] for d in bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
