"""Small bought parts of the made mechanisms, for each machine. Slides/small.csv and Slides/own_small.csv only hold the sum, and the first line needs its own share.
Run with FreeCAD's Python. Writes Slides/small_by_machine.csv and stops if its sums are not those of the two lists."""

import FreeCAD, Part
import sys, csv, json, pathlib, collections as C  # after FreeCAD: its start wipes earlier names

H = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(H / 'src'))
sys.dont_write_bytecode = True
import slides, slideown

slides.FreeCAD, slides.Part = FreeCAD, Part  # slides.py only loads them when it is started for building

rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig')))


def main():
    N = C.Counter()
    slides.load_holders()
    for E in json.loads((H / 'Slides/plan.json').read_text()):
        out, bad, notes, screws = slides.build(E)
        for part, n in screws:
            N[E['machine'], 'small', part] += n
    for f in (slideown.head, slideown.polymer, slideown.jaws, slideown.jack, slideown.table):
        for m in f():
            for part, n in m.screws.items():
                N[m.machine, 'own_small', part] += n
    for book in ('small', 'own_small'):
        old = {r['part']: int(r['quantity']) for r in rd(f'Slides/{book}.csv')}
        new = C.Counter()
        [new.update({p: n}) for (m, b, p), n in N.items() if b == book]
        if old != dict(new):
            return f'{book}: {set(old.items()) ^ set(new.items())}'
    with open(H / 'Slides/small_by_machine.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['machine', 'list', 'part', 'quantity'])
        w.writerows([*k, n] for k, n in sorted(N.items()))
    print(f'{len(N)} lines, {sum(N.values())} pieces')


if __name__ == '__main__':
    sys.exit(main())
