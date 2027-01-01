"""Everything that must be true before a push. The git hook runs this for you.

python tools/preflight.py            files, format, models, planted faults and quick checks. Some six minutes
python tools/preflight.py --files    only the file rules, a few seconds
python tools/preflight.py --full     also the slow checks and FreeCAD, about a quarter of an hour. Use it before a release
python tools/preflight.py --no-checks   for GitHub, where the jobs standard and faults run the checks at the same time

One-time set-up:  git config core.hooksPath .githooks
It needs Rust, https://rustup.rs. The checks in verify/ are written in it.

Some computers do not start a program that nobody knows yet, and a program that was just built is one. We do not go round such a rule.
Then the steps that need the program say LATER, the Python checks run without it, and GitHub runs the rest for the pull request.
"""

import argparse
import ast
import csv
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAX_MB = 6
RELEASE_ONLY = {'.step', '.stl', '.nc', '.zip', '.fcstd'}
RELEASE_ALLOWED = ('roller/', 'tooling/', 'docs/media/')  # small test pieces and the models of the first page
CONTACT = {'contact@rekursion.co'}
SECRET = re.compile(
    r'ghp_[A-Za-z0-9]{20}|github_pat_\w{20}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{24}|xox[abp]-\w+|-----BEGIN [A-Z ]*PRIVATE KEY'  # keys
)
MAIL = re.compile(r'[\w.+-]+@[\w-]+\.[a-z]{2,}(?:\.[a-z]{2,})?', re.I)
HOME = re.compile(r'[A-Z]:[\\/]Users[\\/](?!Public)\w+|/home/(?!runner|user\b)\w+/|/Users/(?!Shared)\w+/')
TEXT = {
    '.py',
    '.md',
    '.csv',
    '.json',
    '.yml',
    '.yaml',
    '.txt',
    '.sh',
    '.svg',
    '.scad',
    '.patch',
    '.html',
    '.css',
    '.js',
    '.rs',
    '.toml',
    '.lock',
    '',
}
PRIVATE = (
    ROOT / '.private_words'
)  # optional and never committed: one word per line that must not appear in the repository
REFUSED = re.compile(r'could not execute process.*?os error (?:4551|1260)\)', re.S)  # rules of Windows about programs
LATER = []  # steps that this computer was not allowed to run
ALONE = 'realtime', 'realpath', 'cellstart'  # must have the computer for themselves, as in verify/src/runner.rs
SLOW = 'cellseams_bad', 'celllists_bad', 'longbed', 'cellbridge_bad', 'celllists'  # begin first
GENERATED = [
    'design/data',
    'design/Control',
    'design/Electrical',
    'design/Papers',
    'design/Stages',
    'evals/selfbuild.csv',
    'physics/results.csv',
    'verify/results.csv',
    'docs/machines.md',
    'docs/media/solder-curve.svg',
    'README.md',
]


def files():
    out = subprocess.run(
        ['git', 'ls-files', '-co', '--exclude-standard', '-z'],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding='utf-8',
    ).stdout
    return [f for f in out.split('\0') if f and (ROOT / f).is_file()]


def file_rules():
    bad = []
    csv.field_size_limit(10**7)  # a round part of the gauge cell is hundreds of boxes in one field
    words = (
        [w.strip().lower() for w in PRIVATE.read_text(encoding='utf-8').splitlines() if w.strip()]
        if PRIVATE.exists()
        else []
    )
    for f in files():
        p, ext = ROOT / f, pathlib.Path(f).suffix.lower()
        size = p.stat().st_size / 1e6
        if size > MAX_MB:
            bad.append(f'{f}: {size:.1f} MB, the limit is {MAX_MB} MB')
        if ext in RELEASE_ONLY and not f.startswith(RELEASE_ALLOWED):
            bad.append(f'{f}: belongs in the release pack and not in git')
        if ext not in TEXT:
            continue
        t = p.read_text(encoding='utf-8-sig', errors='replace')
        if SECRET.search(t):
            bad.append(f'{f}: looks like it holds a key or password')
        bad += [
            f'{f}: e-mail address {m}'
            for m in sorted(
                {
                    m
                    for m in MAIL.findall(t)
                    if m.lower() not in CONTACT and not m.lower().endswith(('example.com', 'example.org'))
                }
            )
        ]
        if HOME.search(t):
            bad.append(f'{f}: path of a personal computer: {HOME.search(t)[0]}')
        low = t.lower()
        bad += [f'{f}: private word (see .private_words)' for w in words if w in low][:1]
        if ext == '.json':
            try:
                json.loads(t)
            except ValueError as e:
                bad.append(f'{f}: not valid JSON, {e}')
        if ext == '.csv' and not f.startswith('design/study/'):
            try:
                n = {len(r) for r in csv.reader(t.splitlines(keepends=True)) if r}
                if len(n) > 1:
                    bad.append(f'{f}: rows have different numbers of columns {sorted(n)}')
            except csv.Error as e:
                bad.append(f'{f}: not a valid table, {e}')
    return bad


def links():
    """Every link inside the repository leads somewhere."""
    bad = []
    for f in files():
        if not f.endswith('.md') or f.startswith(('design/study/', 'manufacturing-specification/')):
            continue
        t = re.sub(r'```.*?```', '', (ROOT / f).read_text(encoding='utf-8'), flags=re.S)
        for url in re.findall(r'\]\(([^)\s]+)\)', t):
            if re.match(r'https?:|mailto:|#', url):
                continue
            goal = (ROOT / f).parent / url.split('#')[0]
            if not goal.exists() and pathlib.Path(url.split('#')[0]).suffix.lower() not in RELEASE_ONLY:
                bad.append(f'{f}: broken link {url}')
    return bad


def planning():
    """Machines, findings, missed faults and evidence must fit together."""
    read = lambda p: list(csv.DictReader(open(ROOT / p, encoding='utf-8-sig')))
    bad = []
    machines = {r['id'] for r in read('planning/machines.csv')}
    design = {r['module'] for r in read('design/data/machines.csv')}
    bad += [f'planning/machines.csv: {m} is missing or unknown' for m in sorted(machines ^ design)]
    finding = {r['id'] for r in read('planning/findings.csv')}
    known = {r['id'] for r in read('evals/baseline.csv')}
    for r in read('planning/findings.csv'):
        if r['state'] not in ('open', 'proof', 'fixed'):
            bad.append(f"findings.csv {r['id']}: state is open, proof or fixed, not {r['state']}")
        bad += [f"findings.csv {r['id']}: unknown machine {m}" for m in r['machines'].split() if m not in machines]
        bad += [f"findings.csv {r['id']}: unknown check {c}" for c in r['check'].split() if c not in known]
    bad += [
        f"escapes.csv: unknown finding {r['finding']}" for r in read('evals/escapes.csv') if r['finding'] not in finding
    ]
    danger = {r['id'] for r in read('planning/findings.csv') if r['severity'] == 'danger' and r['state'] != 'fixed'}
    listed = set(re.findall(r'^\| (F\d+) ', (ROOT / 'SECURITY.md').read_text(encoding='utf-8'), re.M))
    bad += [f'SECURITY.md: the table of open dangers is wrong about {x}' for x in sorted(danger ^ listed)]
    for r in read('evals/evidence.csv'):
        if r['machine'] not in machines:
            bad.append(f"evidence.csv: unknown machine {r['machine']}")
        if r['level'] not in ('E0', 'E1', 'E2', 'E3', 'E4', 'E5'):
            bad.append(f"evidence.csv {r['machine']}: unknown level {r['level']}")
        if r['level'] in ('E3', 'E4', 'E5') and not r['evidence'].startswith(('attempts/', 'https://github.com/')):
            bad.append(f"evidence.csv {r['machine']}: level {r['level']} needs a link to a recorded attempt")
    if not bad:
        import board  # the cards of the project board are made from these tables

        board.cards()
    return bad


def twice(tree):
    """[(name, lines)] of names that a file gives twice at its top, while a function uses them: the function sees only the last one."""
    given = {}
    for x in tree.body:
        if isinstance(x, ast.Assign):
            for y in (z for t in x.targets for z in (t.elts if isinstance(t, ast.Tuple) else [t])):
                if isinstance(y, ast.Name) and y.id not in {z.id for z in ast.walk(x.value) if isinstance(z, ast.Name)}:
                    given.setdefault(y.id, []).append(x.lineno)
        elif isinstance(x, (ast.FunctionDef, ast.ClassDef)):
            given.setdefault(x.name, []).append(x.lineno)
    inside = [y for x in ast.walk(tree) if isinstance(x, ast.FunctionDef) for y in ast.walk(x)]
    used = {y.id for y in inside if isinstance(y, ast.Name) and isinstance(y.ctx, ast.Load)}
    return [(n, L) for n, L in given.items() if len(L) > 1 and n in used] + twice_in_self(tree)


def twice_in_self(tree):
    """The same for what __init__ gives to an object: two things with one name, as when two branches each add one. A value that is read in between is no fault."""
    out = []
    for c in ast.walk(tree):
        if not isinstance(c, ast.ClassDef):
            continue
        for f in (x for x in c.body if isinstance(x, ast.FunctionDef) and x.name == '__init__' and x.args.args):
            me, given = f.args.args[0].arg, {}
            mine = lambda y: isinstance(y, ast.Attribute) and isinstance(y.value, ast.Name) and y.value.id == me
            for x in f.body:
                read = {y.attr for y in ast.walk(x) if mine(y) and isinstance(y.ctx, ast.Load)}
                calls = any(isinstance(y, ast.Call) and (mine(y.func) or any(isinstance(a, ast.Name) and a.id == me for a in y.args)) for y in ast.walk(x))  # fmt: skip
                for n in [*given] if calls else read & given.keys():
                    del given[n]  # somebody may have used it
                if isinstance(x, ast.Assign):
                    for y in (z for t in x.targets for z in (t.elts if isinstance(t, ast.Tuple) else [t])):
                        if mine(y):
                            if y.attr in given:
                                out.append((f'{c.name}.{y.attr}', [given[y.attr], y.lineno]))
                            given[y.attr] = y.lineno
    return out


def code():
    """Code compiles, no name is given twice, and it is formatted when black is installed."""
    bad = []
    py = [f for f in files() if f.endswith('.py')]
    for f in py:
        try:
            text = (ROOT / f).read_text(encoding='utf-8-sig')
            compile(text, f, 'exec')
            bad += [
                f'{f}: {n} is given in the lines {L}, a function sees only the last' for n, L in twice(ast.parse(text))
            ]
        except SyntaxError as e:
            bad.append(f'{f}: line {e.lineno}: {e.msg}')
    ours = [f for f in py if f.startswith(('design/src/', 'design/Control/', 'physics/', 'evals/', 'tools/'))]
    try:
        import black  # noqa: F401
    except ImportError:
        print('        black is not installed, format not checked (pip install -r requirements.txt)')
        return bad
    p = subprocess.run(
        [sys.executable, '-m', 'black', '-q', '--check', '--diff', *ours],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding='utf-8',
        env=os.environ | {'PYTHONIOENCODING': 'utf-8'},
    )
    if p.returncode:
        bad.append('code is not formatted, run: python -m black design/src design/Control physics evals tools')
        bad += p.stdout.splitlines() or p.stderr.splitlines()
    return bad


def changes(file):
    """What is new in a generated file, against the last commit. On GitHub as a patch that can be taken from the log."""
    p = subprocess.run(
        ['git', 'diff', '--no-color', '-U0', '--', file], cwd=ROOT, capture_output=True, text=True, encoding='utf-8'
    )
    if 'GITHUB_ACTIONS' in os.environ:
        return p.stdout.splitlines()
    lines = [x for x in p.stdout.splitlines() if x[:1] in '+-' and x[:3] not in ('+++', '---')]
    return [f'  {x[:300]}' for x in lines[:20]]


def command(*args, cwd=ROOT):
    def run():
        p = subprocess.run(
            [sys.executable, *args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace'
        )
        return [] if p.returncode == 0 else (p.stdout + p.stderr).splitlines()[-40:]

    return run


def faulty(lines):
    """Without the lines of checks that pass, or they push the one that fails out of the list."""
    return [x for x in lines if not x.startswith('PASS ')]


def cargo(*args):
    """Rust code: cargo stands in the path, or where rustup puts it."""
    at = shutil.which('cargo') or shutil.which('cargo', path=pathlib.Path.home() / '.cargo/bin')

    def run():
        if not at:
            return ['Rust is missing. Install it from https://rustup.rs']
        p = subprocess.run(
            [str(at), *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace'
        )
        if p.returncode and REFUSED.search(p.stderr) and 'GITHUB_ACTIONS' not in os.environ:
            return None
        return [] if p.returncode == 0 else faulty((p.stdout + p.stderr).splitlines())[-60:]

    return run


def python_checks(tiers):
    """The checks of evals/registry.csv that need no Rust, against the accepted state, for a computer that may not start verify."""
    rows = lambda f: list(csv.DictReader(open(ROOT / f, encoding='utf-8', newline='')))  # noqa: E731
    known = {r['id']: r['status'] for r in rows('evals/baseline.csv')}
    todo = [r for r in rows('evals/registry.csv') if r['tier'] in tiers and r['needs'] == 'python']
    todo.append(dict(id='stages', command='src/stagecheck.py'))  # the older reader of the same collisions, in Python
    todo.sort(key=lambda r: r['id'] not in SLOW)
    built = pathlib.Path(os.environ.get('CARGO_TARGET_DIR', ROOT / 'target')) / 'release'
    lib = next((p for p in (built / x for x in ('factory.dll', 'libfactory.so', 'libfactory.dylib')) if p.exists()), '')
    env = {'FACTORY_LIB': str(lib)} | os.environ | {'OPENBLAS_NUM_THREADS': '1', 'PYTHONIOENCODING': 'utf-8'}

    def one(r):
        p = subprocess.run(
            [sys.executable, '-B', *r['command'].split()],
            cwd=ROOT / 'design',
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=env,
        )
        if p.returncode == 0 or known.get(r['id'], 'PASS') != 'PASS':
            return []
        end = (p.stdout + p.stderr).splitlines()[-12:]
        return [f"{r['id']}: worse than the accepted state", *('  ' + x for x in end)]

    def run():
        # the first writes the control plan that the others read
        turns = ((1, lambda i: i == 'plant'), (6, lambda i: i != 'plant' and i not in ALONE), (1, lambda i: i in ALONE))
        bad = []
        for workers, mine in turns:
            with ThreadPoolExecutor(workers) as pool:
                bad += [x for b in pool.map(one, [r for r in todo if mine(r['id'])]) for x in b]
        return bad

    return len(todo), run


def state():
    """Fingerprint of all generated files, without the difference between Windows and Linux line ends."""
    out = {}
    for f in files():
        if f.startswith(tuple(GENERATED)):
            out[f] = hashlib.sha256((ROOT / f).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    return out


def step(name, f):
    t = time.time()
    bad = f()
    if bad is None:
        LATER.append(name)
        print(f'LATER   {name}: this computer does not let the new program start')
        return True
    print(f"{'FAIL' if bad else 'ok':8}{name} ({time.time() - t:.0f} s)")
    most = len(bad) if 'GITHUB_ACTIONS' in os.environ else 40  # all of it there, for people without the tool
    if len(bad) > most:
        print(f'        {len(bad) - most} lines before these')
    for b in bad[-most:]:  # the end, where programs say what is wrong
        print('        ' + b)
    return not bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--files', action='store_true')
    ap.add_argument('--full', action='store_true')
    ap.add_argument(
        '--no-checks',
        action='store_true',
        help='for GitHub, where other jobs run the checks and the Rust tests at the same time',
    )
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    jobs = [
        ('files: size, type, keys, personal data, tables', file_rules),
        ('links', links),
        ('planning tables', planning),
        ('code', code),
    ]
    if not a.files:
        kit = 'manufacturing-specification/'
        jobs += [
            ('self-build measure', command('-B', 'evals/selfbuild.py')),
        ]
        if (ROOT / kit).exists():  # not part of every copy
            jobs += [
                (f'workshop record checker, {x} example', command('-I', '-B', kit + 'check.py', kit + 'examples/' + x))
                for x in ('third-party', 'wire')
            ]
    before = state()
    with ThreadPoolExecutor(4) as pool:
        good = list(pool.map(lambda j: step(*j), jobs))
    if not a.files:
        verify = ('run', '--release', '--locked', '--quiet', '--')
        good.append(step('Rust: format', cargo('fmt', '--check')))
        good.append(
            step('Rust: hints of clippy', cargo('clippy', '--release', '--locked', '--quiet', '--', '-D', 'warnings'))
        )
        good.append(step('Rust: build', cargo('build', '--release', '--locked')))
        if not a.no_checks:
            good.append(step('Rust: tests of the checks', cargo('test', '--release', '--locked', '--quiet')))
            good.append(
                step(
                    'checks, models and planted faults against the accepted state',
                    cargo(*verify, 'run', '--tier', 'full' if a.full else 'quick'),
                )
            )
            if LATER:
                n, run = python_checks(('quick', 'standard', 'full') if a.full else ('quick',))
                good.append(step(f'the {n} checks that need no Rust, against the accepted state', run))
        good.append(step('verify/results.csv', cargo(*verify, 'models')))
        good.append(step('docs/media/solder-curve.svg', cargo(*verify, 'oven', '--picture')))
        if a.full:
            good.append(step('physics/results.csv', cargo(*verify, 'scenes')))
        after = state()
        stale = sorted(f for f in before.keys() | after.keys() if before.get(f) != after.get(f))
        good.append(
            step(
                'generated files are up to date',
                lambda: [
                    x
                    for f in stale
                    for x in (f'{f}: changed when it was generated again, commit the new version', *changes(f))
                ],
            )
        )
    print(
        ('\nFine so far, without the checks.' if a.no_checks else '\nReady to push.')
        if all(good)
        else '\nNot ready. Fix the lines marked FAIL.'
    )
    if LATER:
        print(
            f'{len(LATER)} steps marked LATER have not run. GitHub runs them for the pull request: '
            'merge only when all its checks are green. If verify/results.csv is old, take it from the job tables there.'
        )
    return 0 if all(good) else 1


if __name__ == '__main__':
    sys.exit(main())
