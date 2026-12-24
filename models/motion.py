"""Motion: can every motor move its load, do the screws run quietly, do vertical loads stay up without power?"""

import math
import re

from models.lib import judge, rows, num

AREA = 'motion'
G = 9.81
# Rated torque Nm, from the maker's data sheets as listed in design/src/drives.py
MOTORS = {
    'CS-42': 0.60,
    'CS-42S': 0.56,
    'CS-42P': 0.16,
    'CS-57': 1.9,
    'CS-57S': 1.9,
    'CS-20H': 0.018,
    'A6-100W': 0.32,
    'A6-400W': 1.27,
}
SCREW_EFFICIENCY = 0.85  # rolled ball screw, C7. Makers state 0.9 when new
GUIDE_FRICTION = 0.01  # recirculating ball guide with seals


def screw_torque():
    """T = F * lead / (2 pi * efficiency). F is process force, weight on vertical axes and guide friction."""
    worst = (9e9, '')
    for x in rows('data/axes.csv'):
        lead = re.match(r'ball screw (\d+) mm lead', x['gearing'])
        if x['type'] != 'servo' or not lead or x['motor'] not in MOTORS:
            continue
        weight = num(x['moved_kg']) * G
        force = num(x['force_N']) + (weight if x['dir'] == 'z' else weight * GUIDE_FRICTION)
        gear = re.search(r'(\d+):1', x['gearing'])
        torque = (
            force * float(lead[1]) / 1000 / (2 * math.pi * SCREW_EFFICIENCY) / (float(gear[1]) * 0.9 if gear else 1)
        )
        shared = max(num(x['motors'], 1), 1) if 'ganged' in x['note'] else 1
        margin = MOTORS[x['motor']] * shared / max(torque, 1e-6)
        worst = min(worst, (margin, x['axis']))
    return judge(
        'motion.screw_torque',
        AREA,
        'Rated motor torque over the torque the screw needs',
        worst[0],
        'x',
        1.5,
        'higher',
        worst[1],
        'T = F·lead/(2π·η), η 0.85',
        'Step motors lose torque with speed, so 1.5 is the least that makes sense. Trial T1 measures it.',
    )


def pinions():
    """Force on the teeth of every pinion against the maker's rating of the tooth flank for continuous running, or of the tooth root if that is lower."""
    rating = {
        r['part_number']: 2000 * min(num(r['flank_Nm']), num(r['bending_Nm'])) / (num(r['module']) * num(r['teeth']))
        for r in rows('inputs/pinions.csv')
    }
    axes = {x['axis']: x for x in rows('data/axes.csv')}
    seen = []
    for r in rows('Parts/mechanics.csv'):
        if r['role'] not in ('pinion', 'rack and pinion'):
            continue
        x = axes[r['axis']]
        weight = num(x['moved_kg']) * G
        least = (num(x['force_N']) + weight * (1 if x['dir'] == 'z' else 0.15)) / max(num(x['motors'], 1), 1)
        push = max(least, num(r['load']))  # the parts list must not claim less than the weight and the process need
        part = 'SSG2-25E20' if r['role'] == 'rack and pinion' else r['part_number']
        seen.append((push / rating[part] if rating.get(part) else 9.9, r['axis'], part))
    worst = max(seen)
    return judge(
        'motion.pinion_load',
        AREA,
        'Force on a pinion over the force its teeth take for continuous running',
        worst[0],
        'x',
        1.0,
        'lower',
        worst[1],
        "maker's flank and bending ratings in design/inputs/pinions.csv",
        f'{len(seen)} pinions, {sum(v > 1 for v, _, _ in seen)} above their rating',
    )


def whip():
    """Critical speed of a screw: n = f * d / L^2 * 1e7 (1/min, mm). f = 15.1 for one end fixed and one end supported."""
    speed = {x['axis']: num(x['motor_rpm']) for x in rows('data/axes.csv')}
    worst = (0, '')
    dn = (0, '')
    for s in rows('data/stages.csv'):
        size = re.match(r'(\d+) x (\d+)$', s['line'])
        rpm = speed.get(s['axis'], 0) or num(s['rpm'])
        if not size or not rpm:
            continue
        core = float(size[1]) * 0.85
        free = max(num(s['rail_mm']), 1)
        worst = max(worst, (rpm / (15.1 * core / free**2 * 1e7), s['axis']))
        dn = max(dn, (float(size[1]) * rpm, s['axis']))
    return [
        judge(
            'motion.screw_whip',
            AREA,
            'Screw speed as a share of its critical speed',
            worst[0],
            '',
            0.8,
            'lower',
            worst[1],
            'n = 15.1·d/L²·10⁷, 80 % rule of the screw makers',
        ),
        judge(
            'motion.screw_dn',
            AREA,
            'Diameter times speed of the ball screws',
            dn[0],
            'mm/min',
            70000,
            'lower',
            dn[1],
            'DN limit 70,000 for rolled miniature screws',
        ),
    ]


def hold_up():
    """Every vertical axis with a load needs a brake or a drive that cannot be pushed back."""
    open_, n = [], 0
    for x in rows('data/axes.csv'):
        if x['dir'] != 'z' or num(x['moved_kg']) <= 0 or x['type'] in ('passive', 'hand'):
            continue
        n += 1
        if num(x['moved_kg']) * G < 5:  # too light to hurt or to fall against its own friction
            continue
        if x['brake'] not in ('brake', 'self-locking') and x['type'] not in ('micro', 'solenoid', 'vendor'):
            open_.append(x['axis'])
    return judge(
        'motion.vertical_brake',
        AREA,
        'Vertical axes without a brake',
        len(open_),
        'axes',
        0,
        'lower',
        ' '.join(open_[:6]) or f'0 of {n}',
        'IEC 60204-1, ISO 13849-2: gravity load must be held without power',
    )


def brakes():
    worst = (9e9, '')
    for s in rows('Electrical/stopping.csv'):
        need, has = num(s['brake_torque_needed_Nm']), num(s['motor_brake_Nm'])
        if need > 0 and s['brake'] == 'yes':
            worst = min(worst, (has / need, s['axis']))
    return judge(
        'motion.brake_margin',
        AREA,
        'Brake torque over the torque of twice the hanging load',
        worst[0],
        'x',
        1.0,
        'higher',
        worst[1],
        'stopping.csv already doubles the load',
    )


def run():
    return [screw_torque(), pinions(), *whip(), hold_up(), brakes()]
