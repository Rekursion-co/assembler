"""Every machine screw: does its head sit on material in front of the part that holds the thread, and does the screw length fit? Thread of 0.7 of the screw size is enough: 2 mm plates give an M2.5 four turns, and those joints carry a few newtons. python gripcheck.py, exit code 1 if not."""

import csv, pathlib, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))


def main():
    bad = C.OrderedDict()
    n = 0
    for f in sorted((H / 'Machines').glob('*/joints.csv')):
        m = f.parent.name
        J = {j['key']: j for j in rd(f)}
        T = C.defaultdict(list)
        K = C.defaultdict(list)
        for h in rd(f.parent / 'holes.csv'):
            if '-BR' in h['joint'] or '-OH' in h['joint'] or h['joint'] not in J:
                continue
            (T if h['kind'] == 'tapped' else K if h['kind'] == 'clearance' else C.defaultdict(list))[h['joint']].append(
                h
            )
        for k, L in K.items():
            for h in L:
                a = 'xyz'.index(h['axis'])
                o = [c for c in 'xyz' if c != h['axis']]
                t = [v for v in T[k] if v['axis'] == h['axis'] and all(abs(float(v[c]) - float(h[c])) < 0.2 for c in o)]
                if not t:
                    continue
                n += 1
                d = int(h['into'])
                grip = (float(t[0][h['axis']]) - float(h[h['axis']])) * d - (
                    float(h['cbore_depth'] or 0) if h['style'].startswith('counterb') else 0
                )
                s = J[k]['screw']
                ln = float(s.split('x')[1]) if 'x' in s else 99
                bite = ln - max(grip, 0)
                M = float(h['M'] or 4)
                if grip < 1.0 or (bite < 0.7 * M and 'x' in s) or bite > float(t[0]['depth']) + 0.6:
                    bad.setdefault(
                        (m, J[k]['name_a'], J[k]['name_b'], s, h['style']),
                        (round(grip, 1), round(bite, 1), t[0]['depth']),
                    )
    print(n, 'screws | with a wrong grip or length:', len(bad), 'joints')
    [print('  ', *k, '| grip, thread used, hole depth', *v) for k, v in bad.items()]
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
