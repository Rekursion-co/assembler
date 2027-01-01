"""How warm the hall of the first line may be: one sentence for every paper that somebody reads before choosing a hall. The numbers come from Motors/made/cabinet_warm.csv, see cabinetwarm.py.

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


if __name__ == '__main__':
    print(sentence())
