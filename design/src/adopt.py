"""Puts the mechanics chosen in stages.csv back into axes.csv: lead, motor size, number of motors, speed, torque and current of every driven stage.
Run after stages.py. It starts from the plain list of drives.py each time, so it can be repeated in any number of rounds.
"""

import csv, pathlib, sys, collections as C

sys.dont_write_bytecode = True
from drives import MOTOR, TERM, avail

H = pathlib.Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
PI2 = 6.28318
GEARED = 1900.0  # rpm of the motor. The gearheads EG17 allow 2,000, see the drawing of the maker


def text(s):
    """Gearing in the words the other scripts read."""
    if 'rack' in s['unit']:
        return f"rack module 1 with 20 tooth pinion and {s['arrangement'].split()[0]} gearbox"
    d = {'8 x 5': 8, '8 x 2': 8, '8 x 10': 8, '10 x 10': 10}.get(s['line'], '')
    return f"ball screw {float(s['lead']):g} mm lead" + (f', {d} mm screw' if d else '')


def main():
    X = rd(H / 'Stages/plain.csv')
    M = {m[0]: m for m in MOTOR}
    by = C.defaultdict(list)
    n = 0
    order = [m[0] for m in MOTOR]
    changed = []
    for s in rd(H / 'data/stages.csv'):
        if s['motor']:
            by[s['axis']].append(s)
    for x in X:
        L = by.get(x['axis'])
        if not L:
            continue
        s = max(L, key=lambda s: (order.index(s['motor']), -float(s['torque_SF'])))
        m = M[s['motor']]
        T0, Tn, rn, Tp, I0, Ip = m[1:7]
        term, It, Itp = TERM[s['motor']]
        w = float(s['rpm'])
        a, b = avail(s['motor'], w)
        T = a / float(s['torque_SF'])
        P = b / float(s['peak_SF'])
        n += 1
        if x['motor'] != s['motor'] or int(x['motors']) != len(L):
            changed.append((x['axis'], x['motor'], x['motors'], '->', s['motor'], len(L)))
        x.update(
            motor=s['motor'],
            terminal=term,
            motors=len(L),
            gearing=text(s),
            motor_rpm=round(w),
            torque_Nm=round(T, 3),
            peak_Nm=round(P, 3),
            torque_SF=s['torque_SF'],
            peak_SF=s['peak_SF'],
            speed_SF=round(rn / max(w, 1), 1),
            run_A=round(I0 * T / T0, 2),
            peak_A=round(Ip * P / Tp, 1),
            watts=round(
                T * w * PI2 / 60 / 0.8 + {'CS-42': 11.0, 'CS-57': 22.0}.get(s['motor'], 3 * (I0 * T / T0) ** 2 * 0.3), 1
            ),
        )
    for x in X:
        if '5:1 gearbox' in x['gearing'] and x['motor'] == 'CS-42' and float(x['motor_rpm']) > 2000:
            x['speed_SF'] = round(float(x['speed_SF']) * float(x['motor_rpm']) / GEARED, 1)
            changed.append((x['axis'], x['motor_rpm'], 'rpm ->', GEARED))
            x['motor_rpm'] = round(GEARED)
    with open(H / 'data/axes.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, X[0], lineterminator='\n')
        w.writeheader()
        w.writerows(X)
    return n, changed


if __name__ == '__main__':
    n, c = main()
    print(n, 'axes take the drive of their stage; motor size or number changed:', *c, sep='\n   ')
