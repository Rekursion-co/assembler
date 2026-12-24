"""Heat: does the oven get hot enough, do cabinets stay cool, what does a warm day do to long parts?"""

import re

from models.lib import bill, data, judge, missing, num, rows

AREA = 'heat'
OVEN_W = 600.0  # design/src/electrical.py, HEATER
OVEN_V = 48.0
OVEN_J_PER_K = 270.0  # heat capacity of plate, tray and board (study)
OVEN_LOSS_W_PER_K = 1.0  # study
COOLING_W_PER_K = 5.0  # with the cooling fan on, assumption: a third of what 50 m³/h could carry away
PASTE_PEAK_C = 235.0  # SAC305 pastes ask for 228 to 260 °C
ROOM_C = 25.0
DRIVE_LOSS = 0.10  # share of motor power lost in step drives, typical
SUPPLY_LOSS = 0.08  # NDR-480-48 has 92.5 % efficiency
TOGETHER = 0.7  # share of the motors at full load at one moment, assumption of the design
FAN_M3_H = 50.0  # a 120 mm fan behind a filter mat, two in each cabinet. Assumption: the fan has no maker yet
ALUMINIUM, STEEL = 23.1e-6, 12.0e-6
WARM = 10.0  # K between setting up in the morning and a hot afternoon


def curve():
    """The solder curve that the recipe asks for, followed exactly: (temperature, rate, seconds) of each piece."""
    T, out = ROOM_C, []
    for r in rows('inputs/recipes.csv'):
        if r['machine'] != 'N09' or r['do'] not in ('heat', 'cool'):
            continue
        to = num(r['value'])
        rate = (
            num(r['rate_K_s'])
            if r['do'] == 'heat'
            else -(OVEN_LOSS_W_PER_K + COOLING_W_PER_K) * (T - ROOM_C) / OVEN_J_PER_K
        )
        out.append((T, to, rate, abs(to - T) / abs(rate), num(r['hold_s'])))
        T = to
    return out


def oven_program():
    """Power for the steepest pieces of the curve, and whether the curve fits the window of the paste."""
    C = curve()
    need = max((OVEN_J_PER_K * rate + OVEN_LOSS_W_PER_K * (to - ROOM_C), to) for _, to, rate, _, _ in C if rate > 0)
    within = lambda a, b: sum(
        sec * max(0.0, min(max(x, y), b) - max(min(x, y), a)) / max(abs(y - x), 1e-9) + (hold if a <= y <= b else 0)
        for x, y, _, sec, hold in C
    )
    peak = max(to for _, to, *_ in C)
    up = max(rate for _, _, rate, *_ in C)
    liquid = within(217, 400)
    soak = sum(sec * (min(y, 180) - max(x, 150)) / (y - x) for x, y, r, sec, _ in C if r > 0 and y > 150 and x < 180)
    off = [
        name
        for name, v, lo, hi in (
            ('peak', peak, PASTE_PEAK_C, 250),
            ('liquid', liquid, 40, 90),
            ('soak', soak, 60, 120),
            ('rise', up, 0, 3),
        )
        if not lo <= v <= hi
    ]
    return [
        judge(
            'heat.oven_program',
            AREA,
            'Power of the oven heater over the power that the steepest piece of the curve needs',
            OVEN_W / need[0],
            'x',
            1.1,
            'higher',
            f'N09 at {need[1]:.0f} °C',
            'P = C·dT/dt + loss·ΔT',
            'Heat capacity and loss are estimates of the study. The first heating of the real oven gives both.',
        ),
        judge(
            'heat.solder_curve',
            AREA,
            'Figures of the solder curve outside the usual window for SAC305 paste',
            len(off),
            'figures',
            0,
            'lower',
            ', '.join(off),
            f'peak {peak:.0f} °C, {liquid:.0f} s above 217 °C, {soak:.0f} s from 150 to 180 °C, {up:.1f} K/s',
            'The data sheet of the paste that is bought decides.',
        ),
    ]


def oven_power():
    top = ROOM_C + OVEN_W / OVEN_LOSS_W_PER_K
    return judge(
        'heat.oven_reach',
        AREA,
        'Temperature the oven could reach',
        top,
        '°C',
        260,
        'higher',
        'N09',
        'steady state P / loss',
    )


def cutout():
    """The heat limits have to switch their contactor coils and open above the soldering temperature."""
    heaters = rows('Electrical/heaters.csv')
    two = [h for h in heaters if h['first_opens'] != h['second_opens'] and h['second_limit']]
    if len(two) < len(heaters):
        worst = [0.0, next(h['machine'] for h in heaters if h not in two)]
    else:
        worst = min([num(h['contact_A']) / num(h['contact_carries_A']), h['machine']] for h in heaters)
    oven = next(h for h in heaters if h['machine'] == 'N09')
    a = judge(
        'heat.cutout_current',
        AREA,
        'Rating of the contact of each heat limit over the current it switches',
        worst[0],
        'x',
        1.25,
        'higher',
        worst[1],
        'two limits for each heater, each opens the coil of its own contactor. Zero if one is missing',
    )
    b = judge(
        'heat.cutout_temperature',
        AREA,
        'Opening temperature of the cut-out above the soldering peak',
        num(oven['limit_C']) - PASTE_PEAK_C,
        'K',
        20,
        'higher',
        'N09',
        'must stay closed at the peak of the paste',
    )
    return [a, b]


def cabinets():
    """Heat of the drives and their 48 V supplies in the two drive cabinets, carried away by two filter fans."""
    watts = {}
    for d in rows('Electrical/drives.csv'):
        c = d['drive'].split('-')[0]
        watts[c] = watts.get(c, 0) + num(d['watts']) * (DRIVE_LOSS + SUPPLY_LOSS) * TOGETHER
    c, w = max(watts.items(), key=lambda kv: kv[1])
    rise = 3.1 * w / (2 * FAN_M3_H)
    return judge(
        'heat.cabinet_rise',
        AREA,
        'Warming of the air in the fuller drive cabinet with two fans',
        rise,
        'K',
        15,
        'lower',
        f'{c}, {w:.0f} W',
        'ΔT = 3.1·P/V, V in m³/h',
        'Losses and air flow are typical values. The fans have no maker yet and must keep running when a stop takes 24 V away.',
    )


def growth():
    """Aluminium beds on a steel frame grow by the difference of both materials."""
    worst = (0, '')
    for m in {r['module'] for r in rows('data/machines.csv')}:
        for p in rows(f'Machines/{m}/parts.csv'):
            if 'AW' not in p['grade'] or not re.match(r'(?i)bed|base|foot|sole|frame', p['name']):
                continue
            length = max(num(v) for v in p['size'].split('x'))
            worst = max(worst, (length * (ALUMINIUM - STEEL) * WARM, f"{m} {p['name']} {length:.0f} mm"))
    return judge(
        'heat.bed_growth',
        AREA,
        'Growth of the longest aluminium bed against the steel frame, 10 K warmer',
        worst[0],
        'mm',
        0.25,
        'lower',
        worst[1],
        'ΔL = L·(α₁−α₂)·ΔT',
        'The limit is half the play of a 5.5 mm hole for M5.',
    )


def run():
    return [
        *oven_program(),
        oven_power(),
        *cutout(),
        cabinets(),
        growth(),
        missing(
            'heat.small_actuators',
            AREA,
            'Temperature of the 51 small actuators in their guides',
            'trial T7',
            'The maker allows 20 % running time in free air. They sit in aluminium housings here. Measure one.',
        ),
        missing(
            'heat.room',
            AREA,
            'Room temperature after a day of running',
            'heat balance of the room',
            'About 3 kW of drives, heaters and people. No room is chosen yet.',
        ),
    ]
