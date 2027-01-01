"""Puts everything that a build partner needs into one plain folder: this repository as it was committed, and a solid model of each made part.

    python tools/package.py FOLDER            makes the folder. Needs FreeCAD, takes about an hour
    python tools/package.py FOLDER --models M  takes the models of a folder that design/src/partmodels.py has made and checked already
    python tools/package.py FOLDER --check    is every file there and unchanged, has every part a model and a sheet, and is nothing in it that is held back?

The folder does not belong in git. Milling programs are held back until a machinist has read them (finding F04): the packer stops when it finds one.
"""

import collections
import csv
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIST = 'MANIFEST.csv'
HELD = ('.nc', '.tap', '.gcode')
START = """# Start here

This folder is the Assembler, version {name}, commit {commit}. **It is designed, calculated and simulated. Nothing has been built, and nobody has signed it.**

1. Read [docs/build-partner.md](docs/build-partner.md): what v1 is, what you may start when, what it costs, and who closes each open concern.
2. Then [design/FirstLine/README.md](design/FirstLine/README.md): the steps from an empty hall to a running line, with the list for each step.
3. [Models/index.csv](Models/index.csv) has one row for each made part: pieces, material, drawing with page, solid model, size and weight. Quote from this list.
4. `python tools/package.py . --check` compares every file with [MANIFEST.csv](MANIFEST.csv). Do it before you order, so that both sides work from the same version.

The milling programs are not in here. They are held back until a machinist has read them ({f04}).
"""


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def files(to):
    return sorted(p for p in to.rglob('*') if p.is_file() and p.name != LIST and '__pycache__' not in p.parts)


def make(to):
    if to.exists() and any(to.iterdir()):
        sys.exit(f'{to} is not empty. Name a new folder')
    if to.resolve().is_relative_to(ROOT):
        sys.exit('The folder has to lie outside the repository')
    if git('status', '--porcelain', '--untracked-files=no'):
        sys.exit('There are changes that are not committed. A partner needs a version with a name')
    to.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tar = pathlib.Path(t) / 'all.tar'
        subprocess.run(['git', 'archive', '--format=tar', '-o', str(tar), 'HEAD'], cwd=ROOT, check=True)
        with tarfile.open(tar) as a:
            a.extractall(to, filter='data')
    if '--models' in sys.argv:
        shutil.copytree(sys.argv[sys.argv.index('--models') + 1], to / 'Models')
    else:
        subprocess.run([sys.executable, '-B', 'design/src/partmodels.py', str(to / 'Models')], cwd=ROOT, check=True)
    f04 = '[F04](planning/findings.csv)'
    (to / 'START_HERE.md').write_text(START.format(name=git('describe', '--tags', '--always'), commit=git('rev-parse', '--short=8', 'HEAD'), f04=f04), encoding='utf-8', newline='\n')  # fmt: skip
    with open(to / LIST, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['file', 'bytes', 'sha256'])
        w.writerows([p.relative_to(to).as_posix(), p.stat().st_size, digest(p)] for p in files(to))


def check(to):
    bad = []
    R = {r['file']: r for r in csv.DictReader(open(to / LIST, encoding='utf-8', newline=''))}
    here = {p.relative_to(to).as_posix(): p for p in files(to)}
    bad += [f'{k} is missing' for k in R.keys() - here.keys()]
    bad += [f'{k} is not in the manifest' for k in here.keys() - R.keys()]
    bad += [f'{k} has changed' for k in R.keys() & here.keys() if digest(here[k]) != R[k]['sha256']]
    bad += [f'{k} is held back and must not be in here' for k in here if k.lower().endswith(HELD)]
    index = list(csv.DictReader(open(to / 'Models/index.csv', encoding='utf-8', newline='')))
    for r in index:
        if f'Models/{r["model"]}' not in here:
            bad.append(f'{r["part"]}: its model is missing')
        if not r['drawing']:
            if not r['note'].startswith('printed'):
                bad.append(f'{r["part"]}: no drawing')
            continue
        if (to / 'design' / r['drawing']).resolve().relative_to(to.resolve()).as_posix() not in here:
            bad.append(f'{r["part"]}: its drawing {r["drawing"]} is missing')
        if r['drawing'].endswith('.pdf') and not re.fullmatch(r'\d+', r['page']):
            bad.append(f'{r["part"]}: no page in {r["drawing"]}')
    made = {r['part'] for r in csv.DictReader(open(to / 'design/FirstLine/Making/parts.csv', encoding='utf-8-sig'))}
    bad += [f'{k} has no model' for k in sorted(made - {r['part'] for r in index})]
    cells = {
        r['no']
        for f in (to / 'design').glob('*/**/build/cut_list.csv')
        for r in csv.DictReader(open(f, encoding='utf-8-sig'))
    }
    bad += [
        f"{r['part']} has a model, but no list of the first line asks for it"
        for r in index
        if r['part'] not in made | cells
    ]
    twice = [k for k, n in collections.Counter(r['part'] for r in index).items() if n > 1]
    bad += [f'{k} is the number of two different parts' for k in twice]
    size = sum(p.stat().st_size for p in here.values()) / 1e6
    kinds = collections.defaultdict(list)
    for b in bad:  # the same fault of many parts is one line
        kinds[re.sub(r'\d+', '#', b)].append(b)
    for L in kinds.values():
        print(L[0], f'and {len(L) - 1} more like this' if len(L) > 1 else '')
    print(f'{len(here)} files, {size:,.0f} MB, {len(index)} kinds of made parts, wrong {len(bad)}')
    return bad


def main():
    to = pathlib.Path(sys.argv[1])
    if '--check' not in sys.argv:
        make(to)
    raise SystemExit(bool(check(to)))


if __name__ == '__main__':
    main()
