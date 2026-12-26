"""Decides for every axis with a bought linear unit or ball screw whether our own one does the work.

python design/Linear/src/choose.py [--check]. Writes data/choice.csv (one line for each axis, with the reason if it stays bought)
and data/bill.csv (what the own ones need). The checks in verify/ work out all numbers again on their own.
"""

import math
import re
import sys
from collections import defaultdict

from cell import HOME
from kit import csv, table, write

DESIGN = HOME.parent
U = {r['name']: float(r['value']) for r in table('inputs/unit.csv')}
RATED = {'CS-42': 'M42', 'CS-57': 'M57'}  # the own motors that stand there, design/Motors
STARTS = {2: 1, 5: 2, 10: 4}


def read(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def number(text):
    try:
        return float(text)
    except ValueError:
        return 0.0


def torque(motor, rpm):
    """What the own motor gives without pause, unlucky build."""
    points = [tuple(map(float, p.split(':'))) for p in CURVE[motor].split()]
    for (a, x), (b, y) in zip(points, points[1:]):
        if rpm <= b:
            return x + (y - x) * (rpm - a) / (b - a)
    return points[-1][1]


CURVE = {r['motor']: r['curve_unlucky'] for r in read('Motors/data/motors.csv')}


def travel():
    """mm that each axis runs in a cycle, and the seconds of the cycle."""
    out = {}
    for m in sorted({r['machine'] for r in read('data/stages.csv')}):
        if not (DESIGN / f'Machines/{m}/moves.csv').exists():
            continue
        rows = [r for r in read(f'Machines/{m}/moves.csv') if r['sequence'] == 'nominal']
        steps = defaultdict(float)
        for r in rows:
            steps[r['step']] = max(steps[r['step']], number(r['seconds']))
        for r in rows:
            a = out.setdefault(r['axis'], [0.0, sum(steps.values())])
            a[0] += abs(number(r['target']) - number(r['start']))
    return out


def thread(d, lead):
    """Middle diameter, lead angle and efficiency of a ground screw in a plastic nut."""
    mid = d - U['thread_deep']
    angle = math.atan(lead / math.pi / mid)
    rub = math.atan(U['nut_mu'] / math.cos(math.radians(U['thread_flank'])))
    return mid, angle, math.tan(angle) / math.tan(angle + rub)


def gives(push):
    """mm that a pair of wheels moves sideways. First both hold, then only the one with the soft stud."""
    a, b, p = U['stiff_N_um'], U['soft_N_um'], U['preload_N']
    first = p * (a + b) / a
    return (push / (a + b) if push <= first else p / a + (push - first) / b) / 1000


def look(m, s, a, run):
    """Numbers of one axis, and what speaks against an own part."""
    unit = s['unit'].startswith('KK60')
    kg, lead = number(m['load_kg']), number(s['lead'])
    up = a['dir'] == 'z'
    weight = kg * 9.81
    d = 10 if unit or s['line'].startswith('10') else 8
    out, why = {}, []
    rub = 0.01 * weight + 3  # rail with balls
    if unit:
        lift = (
            (0 if up else weight / 4)
            + 1e3 * number(m['pitch_Nm']) / 4 / U['wheel_x']
            + 1e3 * number(m['roll_Nm']) / 4 / U['wheel_y']
        )
        turn = 1e3 * number(m['yaw_Nm']) / 2 / U['wheel_x']  # one wheel of a pair may have to carry it alone
        side = max(U['preload_N'] * U['preload_more'] + turn, lift)
        give = gives(turn) + max(0.0, lift - U['preload_N']) / U['soft_N_um'] / 1000
        flank = (lift + side) / math.sqrt(2)
        press = 0.418 * math.sqrt(flank * 2.1e5 / U['flank_mm'] / (U['contact_r'] * math.sqrt(2)))
        radial = side / 2 + lift * U['contact_r'] / U['bearing_apart']
        load = max(radial, 0.56 * radial + 1.6 * lift)
        km = (U['bearing_C'] / load) ** 3 * 2 * math.pi * U['contact_r']
        km = min(
            km, U['dualvee_km'] / (lift / U['dualvee_axial_N'] + side / U['dualvee_radial_N']) ** 3
        )  # rule of a maker
        rub = 4 * U['roll_mu'] * side * 2 + 4 * U['wiper_N']
        out |= dict(lift_N=round(lift, 1), side_N=round(side, 1), press_MPa=round(press), wheel_km=round(min(km, 1e6)), give_mm=round(give, 3))  # fmt: skip
        if press > U['rolling_MPa']:
            why.append('load on the wheels')
        if km < U['min_km']:
            why.append('life of the wheels')
        if give > U['give_mm']:
            why.append('carriage gives way')
    share = max(1, number(a['motors'])) if 'ganged' in a['note'] else 1
    steady = (weight / share if up else 0) + rub
    work = number(a['force_N']) / share
    most = steady + work + kg / share * U['accel']
    mid, angle, eta = thread(d, lead)
    nm = most * lead / 2000 / math.pi / eta
    rpm = number(s['rpm'])
    has = torque(RATED[s['motor']], rpm)
    long = U['nut_mm'] if unit else U['loose_nut_mm']
    area = math.pi * mid * U['thread_deep'] * long / lead * STARTS[int(lead)] / 2  # half of the threads carry
    way, cycle = run.get(a['axis'], (0.0, 1.0))
    slide = way / cycle / 1000 / math.sin(angle)  # m/s on the thread, mean over the cycle
    rate = U['nut_wear'] * (steady + work / 2) / area * slide * 3600  # mm an hour
    hours = min(U['nut_backlash'] / rate, 99999) if rate else 99999
    free = number(s['rail_mm']) or 300
    whip = rpm / (15.1 * (d - 2 * U['thread_deep']) / free**2 * 1e7)
    out |= dict(force_N=round(most), torque_Nm=round(nm, 3), motor_Nm=round(has, 3), nut_MPa=round(most / area, 2), nut_h=round(hours), whip=round(whip, 2))  # fmt: skip
    if has < 1.5 * nm:
        why.append('torque')
    if most / area > U['nut_MPa']:
        why.append('pressure on the nut')
    if hours < U['min_hours']:
        why.append('wear of the nut')
    if whip > 0.8:
        why.append('critical speed')
    return d, lead, unit, out, why


def old_prices():
    """US$ for each bought unit (lead, length) and each screw S.., from the cost lines of the project."""
    units, screws = {}, {}
    for r in read('data/cost_lines.csv'):
        text, usd = ' '.join(v for v in r.values() if v), number(r['each_USD'])
        if m := re.search(r'JKK60-(\d+)-C-(\d+)', text):
            units[m[1], m[2]] = usd
        elif 'Stages/ball_screws' in text:
            screws |= {n: usd for n in re.findall(r'\b(S\d\d) ', text)}
    return units, screws


def bill(rows):
    """What the own ones need in material and bought parts, against the price of the bought ones. Work is counted in design/Lathe."""
    units, screws = old_prices()
    price = {r['what']: r for r in table('inputs/material.csv')}
    small = {r['item']: float(r['usd']) for r in table('inputs/prices.csv')}
    drawn = table('data/parts.csv')
    usd = lambda what, mm3: mm3 * 1e-6 * float(price[what]['density']) * float(price[what]['usd_kg'])  # noqa: E731
    ends = {}
    for r in read('Stages/ball_screws.csv'):
        for name in re.split(r'[;,] ?', r['used_for']):
            ends[name.strip()] = r
    out = []
    for r in rows:
        if r['own'] != 'yes':
            continue
        d, lead = (float(v) for v in r['size'].split(' x '))
        if r['kind'] == 'unit':
            long = number(r['rail_mm'])
            shaft = long + 38  # with 16 mm that are cut off
            alu = sum(float(p['kg']) for p in drawn if p['material'].startswith('EN AW')) * 1.8  # with chips
            steel = (long + 70) * 480 + 2 * (long - 16) * 80 + 4 * 340 * 14 + 4 * 50 * 30  # base, ways, wheels, studs
            parts = 8 * small['bearing MR106'] + 3 * small['bearing 688'] + small['retaining ring 8'] + 22 * 0.03
            was = units.get((f'{lead:g}', f'{long:g}'), 0.0)
            cost = usd('steel', steel) + usd('shaft', shaft * math.pi * d * d / 4) + alu * float(price['aluminium']['usd_kg']) + usd('plastic', 5000) + parts  # fmt: skip
            no = ''
        else:
            s = ends.get(f"{r['axis']} {r['item']}")
            no, long = (s['no'], number(s['A_whole'])) if s else ('', 0.0)
            shaft = long + 16
            was = screws.get(no, 0.0)
            cost = (
                usd('shaft', shaft * math.pi * d * d / 4) + usd('aluminium', 40 * 40 * 30) + usd('plastic', 4000) + 0.5
            )
        out.append(dict(axis=r['axis'], item=r['item'], kind=r['kind'], size=r['size'], screw=no, long_mm=f'{long:g}',
                        shaft_mm=f'{shaft:g}', material_usd=round(cost, 2), bought_usd=round(was, 2)))  # fmt: skip
    write('data/bill.csv', out)
    for kind in ('unit', 'screw'):
        k = [q for q in out if q['kind'] == kind]
        print(kind, len(k), 'material', round(sum(q['material_usd'] for q in k)), 'bought', round(sum(q['bought_usd'] for q in k)), 'without price or length', [(q['axis'], q['item']) for q in k if not q['bought_usd'] or q['long_mm'] == '0'])  # fmt: skip


def main():
    axes = {r['axis']: r for r in read('data/axes.csv')}
    stages = {(r['axis'], r['item']): r for r in read('data/stages.csv')}
    run = travel()
    rows = []
    for m in read('Stages/moments.csv'):
        s = stages.get((m['axis'], m['item']))
        if not s or not (s['unit'].startswith('KK60') or re.fullmatch(r'\d+ x \d+', s['line'])):
            continue
        d, lead, unit, out, why = look(m, s, axes[m['axis']], run)
        head = dict(axis=m['axis'], item=m['item'], kind='unit' if unit else 'screw', size=f'{d} x {lead:g}',
                    rail_mm=s['rail_mm'], own='no' if why else 'yes', why=', '.join(why))  # fmt: skip
        blank = dict.fromkeys(('lift_N', 'side_N', 'press_MPa', 'wheel_km', 'give_mm'), '')
        rows.append(head | blank | out)
    write('data/choice.csv', rows)
    bill(rows)
    for kind in ('unit', 'screw'):
        own = [r for r in rows if r['kind'] == kind and r['own'] == 'yes']
        print(kind, len(own), 'of', sum(r['kind'] == kind for r in rows), 'are our own')
    for r in rows:
        if r['why']:
            print(
                '  bought',
                r['axis'],
                '|',
                r['item'],
                '|',
                r['size'],
                '|',
                r['why'],
                {k: r[k] for k in ('press_MPa', 'wheel_km', 'torque_Nm', 'motor_Nm', 'nut_MPa', 'nut_h', 'whip')},
            )
    return rows


if __name__ == '__main__':
    main()
