"""How warm the hall of the first line may be: and how much cooling it needs, for every paper that somebody reads before choosing a hall. The warmth comes from Motors/made/cabinet_warm.csv, see cabinetwarm.py.

python hall.py    prints it
"""

import csv
import math
import pathlib

H = pathlib.Path(__file__).resolve().parents[1]
WAITS = ('LongMill',)  # its cabinet comes with the second line


def numbers():
    """{column: (whole °C, cabinet that sets it)}: the smallest number of all cabinets of the first line, rounded down."""
    R = [
        r
        for r in csv.DictReader(open(H / 'Motors/made/cabinet_warm.csv', encoding='utf-8', newline=''))
        if not r['cabinet'].startswith(WAITS)
    ]
    out = {}
    for k in (
        'room_day_mean_full_mats_C',
        'room_at_stop_full_mats_C',
        'room_day_mean_new_mats_C',
        'room_at_stop_new_mats_C',
    ):
        v, c = min((float(r[k]), r['cabinet']) for r in R if r[k])
        out[k] = math.floor(v), c
    return out


def sentence():
    N = numbers()
    (day, c), (most, d), (day_new, _), (most_new, _) = N.values()
    called = lambda x: (
        f"cabinet of the {x.split(':')[0].lower()} cell" if ':' in x else x if 'cabinet' in x else f'cabinet {x}'
    )
    who = called(c) if c == d else f'{called(c)} and the {called(d)}'
    return (
        f'The hall may have at most {day} °C in the mean of a day (the residual current breakers take 35 °C in the mean, and the air in their cabinet is warmer than the hall) '
        f'and at most {most} °C in its hottest hour (above it the program lets the line stand still), calculated at full work with full filter mats in the {who}, the closest to {"its limit" if c == d else "their limits"}; with new mats {day_new} and {most_new} °C.'
    )


# The two days that the cooling has to master: mean of a hot day, and its hottest hour. (outside °C, warmth of the sun on a light roof as K more)
DAYS = {'mean': (30, 7), 'hottest hour': (35, 20)}
LENGTH, WIDTH, HIGH = 11.3, 6.8, 3.0  # m, closed room round the line, see Papers/Floor_plan.md
AREA, TALL = 350, 4.0  # m2 and m, hall of the cost table, nearly square
SHEET = 5.0  # W/m2K, bare sheet steel


def watts():
    """(heat of line, cells, two people without lights in W, air drawn out in m3/h, values of physics/parameters.csv)"""
    rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
    P = {r['name']: float(r['likely']) for r in rd('../physics/parameters.csv') if r['name'].startswith('room.')}
    line = max(2000.0, sum(float(r['loss_W']) for r in rd('Electrical/Cabinets/heat.csv')))
    cells = sum(float(r['load_A'] or 0) * 230 * 0.95 for r in rd('Electrical/Cells/circuits.csv'))
    air = max(float(r['air_m3_h']) for r in rd('inputs/fumes.csv'))
    return line + cells + P['room.people_W'], air, P


def cooling():
    """{which: (kW for the mean of a day, kW for the hottest hour)}: what keeps each kind of room as cool as numbers() asks."""
    heat, air, P = watts()
    (day, _), (most, _) = list(numbers().values())[:2]
    lamps = P['room.lights_W'] / (LENGTH * WIDTH)  # W/m2
    skin = lambda a, b, h: 2 * (a + b) * h + a * b
    side = math.sqrt(AREA)
    some = P['room.wall_W_K'] / skin(LENGTH, WIDTH, HIGH)  # W/m2K, some insulation
    out = {}
    for name, a, b, h, u, sun in (
        ('room', LENGTH, WIDTH, HIGH, some, 0),
        ('hall', side, side, TALL, some, 1),
        ('sheet', side, side, TALL, SHEET, 1),
    ):
        out[name] = tuple(
            (heat + lamps * a * b + (air * 0.33 + u * skin(a, b, h)) * (outside - inside) + sun * u * a * b * roof)
            / 1000
            for inside, (outside, roof) in zip((day, most), DAYS.values(), strict=True)
        )
    return out


def needed():
    """{which: whole kW of cooling, the larger of both days, rounded up}"""
    return {k: math.ceil(max(v)) for k, v in cooling().items()}


def advice():
    """What to choose, for the same papers."""
    N = needed()
    return (
        f'An insulated hall of {AREA} m2 needs about {N["hall"]} kW of cooling, by calculation: 35 °C outside in the hottest hour, sun on a light roof, line and all cells at work. '
        f'A closed, insulated room of {LENGTH} x {WIDTH} m round the line inside a hall needs {N["room"]} kW. '
        f'A hall of bare sheet steel would need {N["sheet"]} kW: insulate its roof first, or do not choose it. '
        f'Heat of the workshop (compressor, used mills, welder) is not in these numbers. '
        f'The cooling takes about a third of them from the mains, on a circuit of its own.'
    )


def faults():
    """Does the calculation of verify say the same for the closed room?"""
    worst = next(
        r['worst']
        for r in csv.DictReader(open(H.parent / 'verify/results.csv', encoding='utf-8'))
        if r['id'] == 'physics.room'
    )
    return [
        f'hall.py needs {kw:.1f} kW for the closed room, physics.room says: {worst}'
        for kw in cooling()['room']
        if f'{kw:.1f} kW' not in worst
    ]


if __name__ == '__main__':
    print(sentence())
    print(advice())
    print(*faults(), sep='\n')
