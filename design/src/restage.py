"""Puts the 48 V step motors into the stages that stages.py has placed, without searching new places. The motor, its speed and its margins change, the mechanics stay.
The step motor is shorter than the servo and 2.3 mm wider: the drawn body keeps its length (room for plugs) and grows to 42.3 mm. stagecheck.py and joins.py then test the wider body.
Changes stages.csv and stages.json in place and can be repeated; Stages/servo_stages.csv keeps the list as it was before.
"""

import csv, json, pathlib, re, sys, shutil, collections as C

sys.dont_write_bytecode = True
from drives import MOTOR, avail, slowest, CONT, PEAK

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
OLD = {'A6-100W': (0.32, 1.12), 'A6-400W': (1.27, 4.45)}
RAISE = 0.85  # a longer pitch costs this much efficiency
KEEP = {}
FACE = {  # flange for a 42 mm and a 57 mm step motor. Only size 60 is used: it is the size with a filed sheet
    'JKK60': {'42': 'F5', '57': 'F4'},
}
SHEET = 'https://static.jlcfa.com/Serial/B16/BQD-JKK60/536097441468813314.pdf'  # maker's sheet of the size 60: flanges F1 and F5, shaft end 8h7 x 9 mm
# No gearbox fits a 57 mm step motor and a pinion of 20 mm. These axes take the 42 mm motor with its gearbox, in a ring that fills the drawn 60 mm
SMALL = ('H-Datum-fixture/Z2', 'N16/Z6')


def main():
    src = H / 'Stages/servo_stages.csv'
    if not src.exists():
        shutil.copy(H / 'data/stages.csv', src)
    R = rd(H / 'data/stages.csv')
    X = {x['axis']: x for x in rd(H / 'data/axes.csv')}
    n = C.Counter()
    slow = []
    by = C.defaultdict(list)
    [by[r['axis']].append(r) for r in R]
    for ax, L in by.items():
        if not L[0]['motor'].startswith('A6'):
            continue
        need = []
        for r in L:
            if not r['motor']:
                continue
            w = float(r['rpm'])
            fall = min(1.0, 3000 / max(w * 1.2, 1))
            T0, Tp = OLD[r['motor']]
            need.append((w, T0 * fall / float(r['torque_SF']), Tp * fall / float(r['peak_SF']), r['motor']))
        w, T, P, was = (
            max(q[0] for q in need),
            max(q[1] for q in need),
            max(q[2] for q in need),
            max(q[3] for q in need),
        )
        new = None
        for name in ('CS-42', 'CS-57') if was == 'A6-100W' else ('CS-57',):
            if name == 'CS-57' and was == 'A6-100W':
                continue  # no room for the bigger flange
            v = slowest(name, w, T, P, 0.33)
            if v:
                new = name, v
                break
        name, v = new or (was, w)
        n[was, name] += len(L)
        if v < 0.99 * w:
            slow.append((ax, round(w), round(v), r['stroke']))
        for r in L:
            if not r['motor']:
                continue
            a, b = avail(name, v)
            r.update(motor=name, rpm=str(round(v)), torque_SF=str(round(a / T, 1)), peak_SF=str(round(b / P, 1)))
            if name == 'CS-42':
                r['motor_box'] = re.sub(r'\b40\.0\b', '42.3', r['motor_box'])
                r['pieces'] = ' | '.join(
                    (
                        re.sub(r'\b40\.0(?=x|\s*@|$)', '42.3', p.split('@')[0])
                        + ('@' + p.split('@')[1] if '@' in p else '')
                        if p.startswith('motor')
                        else p
                    )
                    for p in r['pieces'].split(' | ')
                )
    for r in R:
        if r['axis'] in SMALL and r['motor'] == 'CS-57':
            (a0, b0), (a1, b1) = avail('CS-57', float(r['rpm'])), avail('CS-42', float(r['rpm']))
            r.update(
                motor='CS-42',
                torque_SF=str(round(float(r['torque_SF']) * a1 / a0, 1)),
                peak_SF=str(round(float(r['peak_SF']) * b1 / b0, 1)),
            )
            assert min(float(r['torque_SF']), float(r['peak_SF'])) >= 1.5, r['axis']
    for r in R:  # the maker has a flange for each motor. Beside a belt the motor sits on its own plate
        for size, faces in FACE.items():
            if r['part_number'].startswith(size):
                f = 'F0' if 'folded' in r['arrangement'] else faces['57' if '57' in r['motor'] else '42']
                r['part_number'] = re.sub(r'-F\d$', '-' + f, r['part_number'])
        if r['part_number'].startswith('JKK60'):
            r['source_url'] = SHEET
    with open(H / 'data/stages.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, R[0], lineterminator='\n')
        w.writeheader()
        w.writerows(R)
    J = json.loads((H / 'data/stages.json').read_text())
    small = {(r['axis'], r['item']) for r in R if r['motor'] == 'CS-42'}
    wide = 0
    for r in J:  # the boxes that every other script keeps clear of
        for s in r['_solids']:
            if s['role'] == 'motor' and (r['axis'], r['item']) in small:
                for i in range(3):
                    if abs(s['hi'][i] - s['lo'][i] - 40) < 0.01:
                        s['lo'][i] -= 1.15
                        s['hi'][i] += 1.15
                        wide += 1
    (H / 'data/stages.json').write_text(json.dumps(J))
    print('motor boxes widened to 42.3 mm', wide // 2)
    print(dict(n))
    print(
        'slower than before',
        len(slow),
        'axes, on average',
        round(100 - 100 * sum(q[2] / q[1] for q in slow) / max(1, len(slow))),
        '% | most',
        sorted(slow, key=lambda q: q[2] / q[1])[:6],
    )
    print('servo kept', [a for a, L in by.items() if L[0]['motor'].startswith('A6')])


if __name__ == '__main__':
    main()
