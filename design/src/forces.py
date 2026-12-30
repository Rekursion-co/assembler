"""The process forces that the study never stated, worked out one by one, and what each fitted drive can really give. Writes forces.csv.
kc1 and mc from the ISCAR materials table: soft non-alloy steel 1350 N/mm2 and 0.21, wrought aluminium 700 N/mm2 and 0.25.
"""

import csv, math, pathlib, re, sys

sys.dont_write_bytecode = True
from drives import MOTOR, MOTOR2, GEAR, RACK, MICRO, avail

H = pathlib.Path(__file__).resolve().parents[1]
g = 9.81
kc = lambda k, m, h: k * h**-m
steel, alu = kc(1350, 0.21, 0.2), kc(700, 0.25, 0.04)
edge = 2 * steel * 0.5 * 0.3**2
part = alu * 2 * 0.04
grip = 2 * part * 0.010 / (0.15 * 0.010)
draw = grip * math.tan(math.radians(8 + 8.5))
sheet = 48 * 200e3 * (155 * 0.4**3 / 12) * 12 / 180**3
C = {
    ('H-Finishing', 'X screw'): (
        edge,
        f'0.3 mm x 45 degree chamfer in steel: {steel:.0f} N/mm2 x 0.045 mm2, doubled for a worn cutter',
    ),
    ('H-Finishing', 'Servo way'): (edge, 'as the X axis'),
    ('H-Finishing', 'Braked plunge'): (edge / 2, 'half the cutting force pushes the cutter away'),
    ('H-Polymer', 'dry feed'): (
        81,
        '30 N at the nozzle, assumed, and the friction of a dirty tube with 380 degrees of bends: filamentway.py. Trial P36 measures it',
    ),
    ('H-Turning', 'Guided electric lift'): (
        1.2 * draw,
        f'parting force {part:.0f} N (2 mm wide, 0.04 mm/rev), grip {grip:.0f} N for twice that torque at friction 0.15, 8 degree collet, 20% over the spring preload',
    ),
    ('N04', 'encoded belt'): (
        2.92 * g * 0.18 + 1.5 + 14,
        '2.92 kg at friction 0.18 (study), 1.5 N to accelerate, 14 N detent',
    ),
    ('N07', 'shear'): (
        0.5 * 200 + 2.6 * 40,
        '0.5 mm2 copper strand at 200 N/mm2 plus 2.6 mm2 of insulation at 40 N/mm2',
    ),
    ('N07', 'strip slide'): (
        2.6 * 40 / 4 + 5,
        'two blades cut at most 2.6 mm2 of insulation at 40 N/mm2, over a 1:4 ramp, plus 5 N to draw it off',
    ),
    ('N07', 'strip indexer'): (10, 'terminal strip through its guide and brake'),
    ('N07', 'drive base'): (20, 'two rollers on 2 mm wire, 20 N nip at friction 0.5, doubled'),
    ('N01', 'jaw drive-1'): (
        12 * 5 / (2 * 0.5),
        '12 kg tray stopped at 5 m/s2 between two rubber faces at friction 0.5',
    ),
    ('N01', 'jaw drive1'): (12 * 5 / (2 * 0.5), 'as the other jaw'),
    ('N01', 'fork drive'): (12 * 1 + 2 * 10, '12 kg moved at 1 m/s2 plus 10 N of drag in each belt'),
    ('E-Winder', 'Shear body'): (math.pi / 4 * 0.5**2 * 200, '0.5 mm copper wire at 200 N/mm2'),
    ('N10', 'force gripper'): (g * 1 / 0.5, '1 kg nest between two faces at friction 0.5'),
    ('N08', 'index peel'): (8 * 1.3, 'eight tapes at the EIA-481 upper limit of 1.3 N each, all peeled at once'),
    ('N10', 'braked shoe'): (
        sheet + 44,
        f'{sheet:.0f} N bends the 0.4 mm spring sheet by 12 mm over 180 mm, plus 44 N to peel a 100 mm wide print',
    ),
    ('N16', 'Backup jack'): (
        0.35 * g + 10,
        '0.35 kg of pins and plate plus 10 N against the board. The blade force stands on the flat of the wedge',
    ),
    ('N16', 'Lift stage'): (180 * 0.5, '180 mm blade at 0.5 N/mm, the upper end of normal practice'),
    ('N16', 'Theta table'): (9 * g * 0.15 * 2, '9 kg table at friction 0.15, doubled'),
    ('N17', 'Powered belt'): (3 * g * 0.3 + 10, '3 kg tote at friction 0.3 plus 10 N belt drag'),
    ('N18', 'Powered track'): (
        12 * g * 0.3 + 12 * 0.25 + 10,
        '12 kg deck at friction 0.3, acceleration and 10 N belt drag',
    ),
    ('N18', 'Receiver belt'): (12 * g * 0.3 + 12 * 0.25 + 10, 'as the powered track'),
    ('N20', 'Bucket'): (1 * g + 15, '1 kg of chips lifted plus 15 N chain and seal drag'),
}
WORK = {
    'N07/Z5': 300,
    'N07/Z6': 300,
    'H-Turning/Z4': 1.875 * 2 / 0.152 / 2 * 60,
}  # rpm at which the force is really needed: the chuck opens over the last 2 mm, and the move list gives them 0.152 s
GONE = [
    ('N01', 'fork drive'),
    ('N20', 'Bucket'),
]  # the belts of the forks are N01/F4 now, the bucket conveyor is left out
C['N01', 'transfer belt'] = C['N01', 'fork drive']
[C.pop(k) for k in GONE]
BOTH = {
    'N01/F4',
    'N18/F6',
    'N18/F7',
}  # a deck lies on two belts, left and right, each with its own motor. The need of a feed includes its own drag, so nothing is taken off for friction


def main():
    # motor axes: lasting torque at the travel speed of the axis, although the work is done slower
    M = {m[0]: m for m in MOTOR} | MOTOR2
    G = {
        n: (l, e)
        for n, l, e in GEAR
        + [y for v in RACK.values() for y in v]
        + [('rack module 1 with 20 tooth pinion and 10:1 gearbox', 6.283, 0.88)]
    }
    out = []
    for x in csv.DictReader(open(H / 'data/axes.csv', encoding='utf-8')):
        k = next((k for k in C if k[0] == x['machine'] and k[1] in x['items']), None)
        if not k:
            continue
        need, how = C[k]
        if x['motor'] in M:
            m = M[x['motor']]
            lead, eta = next(
                (v for k_, v in G.items() if k_ == re.sub(r', \d+ mm screw.*$', '', x['gearing'])), None
            ) or (float(re.search(r'([\d.]+) mm(?: lead|/rev)', x['gearing'])[1]), 0.85)
            Tc = avail(x['motor'], WORK.get(x['axis'], float(x['motor_rpm'] or 0)))[0]
            av = (
                (Tc * eta * 2 * math.pi * 1000 / lead)
                * (int(x['motors']) if 'ganged' in x['note'] else 2 if x['axis'] in BOTH else 1)
                - (0 if x['dir'] == 'feed' else 20)
                - (float(x['moved_kg']) * g if x['dir'] == 'z' else 0)
            )
        elif x['motor'].startswith('24 V'):
            av = (
                0.5 * 0.88 / 0.013
            )  # JGY-370, 30 rpm: a reseller gives 0.88 Nm for a moment, half of it counted, at the spool of 26 mm. The O-rings slip long before
        else:
            av = (
                next(n for k, n, _ in MICRO if k == x['motor']) * int(x['motors']) / len(x['items'].split(', '))
                - 10
                - float(x['moved_kg']) * g * (1 if x['dir'] == 'z' else 0.05)
            )
        out.append(
            dict(
                axis=x['axis'],
                item=x['items'],
                needed_N=round(need),
                designed_for_N=(
                    float(x['force_N']) * (2 if x['axis'] in BOTH else 1) if x['type'] != 'gear' else round(av / 2)
                ),
                drive_can_give_N=round(av),
                margin=round(av / need, 1),
                how=how,
                first_run='raise the current limit in steps from 30% and record the force where the job is done',
            )
        )
    with open(H / 'data/forces.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, out[0], lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    return out


if __name__ == '__main__':
    o = main()
    [print(x['axis'], x['needed_N'], x['designed_for_N'], x['drive_can_give_N'], x['margin']) for x in o]
    low = [x['axis'] for x in o if x['margin'] < 1.5 or float(x['designed_for_N'] or 0) < x['needed_N'] - 0.5]
    print(len(o), 'of', len(C), 'lowest margin', min(x['margin'] for x in o), 'short', low)
    sys.exit(1 if low or len(o) < len(C) else 0)
