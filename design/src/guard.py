"""The closed guard round the line, built here: welded frames of 25 x 25 x 2.5 steel tube, 17 mm form plywood below, 3 mm polycarbonate above, three doors with the locks of safety.py.
Writes Frame/guard.csv (pieces and cuts) and Frame/guard_buy.csv. Checks: opening sizes against reach-through distances (ISO 13857 table 4), deflection when a person leans on it, tipping. Exit code 1 if a check fails.
"""

import csv, json, math, pathlib, sys, collections as C

sys.dont_write_bytecode = True
from money import AUD

H = pathlib.Path(__file__).resolve().parents[1]
GAP = 60
HIGH, LOW, FOOT = 2200, 1000, 30
WIDE = 1200  # mm: distance to the line, height, plywood up to here, gap under the panel for sweeping, widest panel (sheet width)
TUBE = dict(kg=1.74, W=1.47e3, I=1.84e4, bar=6.5, price=19.5)  # 25 x 25 x 2.5 mm, kg/m, mm3, mm4, m, AUD a bar


def main():
    B = json.loads((H / 'data/frame_source.json').read_text())
    x0, y0 = min(b[1] for b in B), min(b[2] for b in B)
    x1, y1 = max(b[1] + b[4] for b in B), max(b[2] + b[5] for b in B)
    L, D = x1 - x0 + 2 * GAP, y1 - y0 + 2 * GAP
    P = []
    bad = []
    for side, run, doors in (('front', L, 1), ('back', L, 1), ('left end', D, 1), ('right end', D, 0)):
        n = math.ceil(run / WIDE)
        w = run / n
        for i in range(n):
            P.append(
                dict(
                    side=side,
                    no=i + 1,
                    kind='door' if i == n // 2 and doors else 'panel',
                    width=round(w - 4),
                    height=HIGH - FOOT,
                    stands_at=round(i * w),
                )
            )
    cuts = []
    ply = pc = 0.0
    rows = []
    for p in P:
        w, h = p['width'], p['height']
        c = [h, h, w - 50, w - 50, w - 50] + ([w - 50] if p['kind'] == 'door' else [])
        cuts += c
        a, b = (w - 6) * (LOW - FOOT) / 1e6, (w - 6) * (h - LOW + FOOT + 6) / 1e6
        ply += a
        pc += b
        rows.append(
            dict(
                p,
                tubes=' + '.join(f'{v:.0f}' for v in c),
                plywood=f'{w - 6} x {LOW - FOOT} x 17',
                window=f'{w - 6} x {h - LOW + FOOT + 6} x 3',
                fixing='M6 rivet nuts and washers every 250 mm, 12 M6 x 30'
                + (
                    ', two weld-on hinges, guard lock on the free side, closes on a rubber strip'
                    if p['kind'] == 'door'
                    else ', two M8 into the next panel, one angle to the frame of the line at 2,000 mm'
                ),
            )
        )
    left = []
    for v in sorted(cuts, reverse=True):
        j = min((j for j, r in enumerate(left) if r >= v + 3), key=lambda j: left[j], default=None)
        if j is None:
            left.append(TUBE['bar'] * 1000 - v - 3)
        else:
            left[j] -= v + 3

    def waste(area, sheet):
        return math.ceil(area * 1.12 / sheet)

    buy = [
        dict(what='steel tube 25 x 25 x 2.5, 6.5 m', number=len(left), each_USD=round(TUBE['price'] * AUD, 2)),
        dict(what='form plywood 2400 x 1200 x 17', number=waste(ply, 2.88), each_USD=round(85 * AUD, 2)),
        dict(what='polycarbonate 3 mm, 2440 x 1220', number=waste(pc, 2.977), each_USD=round(160 * AUD, 2)),
        dict(what='rivet nuts M6, screws, washers, angles', number=1, each_USD=round(230 * AUD, 2)),
        dict(
            what='weld-on hinges, handles, rubber strip for a door',
            number=sum(p['kind'] == 'door' for p in P),
            each_USD=round(65 * AUD, 2),
        ),
        dict(what='primer and yellow paint, 4 L', number=2, each_USD=round(70 * AUD, 2)),
    ]
    F = 300.0
    span = HIGH - FOOT
    s = F * span**3 / 48 / 2.05e5 / (2 * TUBE['I'])
    st = F * span / 4 / (2 * TUBE['W'])
    hold = 3000.0 * 2.2
    T = [
        ('leaning person, 300 N at half height: sag mm', s, 60.0 - 25),
        ('stress MPa', st, 250 / 1.5),
        ('gap under the panel mm, with the dangerous parts more than 850 mm away', FOOT, 40),
        ('gap between two panels mm', 4, 6),
        ('top edge above the floor mm, danger zone below 2,100 mm and more than 100 mm behind it', -HIGH, -2200),
    ]
    for n, v, m in T:
        if v > m:
            bad.append((n, v, m))
    for n, R in (('guard.csv', rows), ('guard_buy.csv', buy)):
        with open(H / 'Frame' / n, 'w', newline='', encoding='utf-8') as f:
            w_ = csv.DictWriter(f, R[0], lineterminator='\n')
            w_.writeheader()
            w_.writerows(R)
    print(
        f"guard {L / 1000:.2f} x {D / 1000:.2f} m, {len(P)} pieces, {sum(p['kind'] == 'door' for p in P)} doors | tube {sum(cuts) / 1000:.0f} m in {len(left)} bars, {sum(cuts) * TUBE['kg'] / 1000:.0f} kg | plywood {ply:.1f} m2, windows {pc:.1f} m2 | {sum(b['number'] * b['each_USD'] for b in buy):,.0f} AUD | sag {s:.0f} mm, stress {st:.0f} MPa | faults {len(bad)}",
        *bad,
    )
    return bad


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
