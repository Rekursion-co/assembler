"""How long a stator stands on the grinding table until the wheel may touch its bore: data/cooling.csv. program.py writes it.

python design/Motors/src/cooling.py          shows the times, and what a fan would give
python design/Motors/src/cooling.py --test   plants mistakes, each has to be noticed

A stator leaves the oven with 200 °C. Steel is then 0.2 % larger, so the bore of an M42 has 0.027 mm more radius than cold, and its whole air gap is 0.06 mm. A bore that
is ground to its size hot is too tight when it is cold. So the program waits on the grinding table until the stack is within 5 K of the air, and only then asks for a person.

The stack cools in still air, by the air that rises along it and by radiation, and it heats the ring and the disc below it, which cool in the same air. The ring is still warm from the
stator before: the time counts after some motors in a row. If the rim lies badly on its ring, no heat goes there at all. The longer of both times counts, in full minutes.
The way from the oven to the table, about a minute, is not counted. The air of the cell is assumed at 25 °C. In warmer air the stack ends as many degrees warmer, and so do wheel and table.

No fan of the cell can blow here. Its only one, the filter fan, takes the smoke out of the laser box and stands behind the shelf. One more fan with 2 m/s at the stack would halve the
time, but it would also blow the dust of the wheel through the cell. So there is none. Nobody has measured this: a thermometer on the first stators shows whether the times are right.
"""

import math
import sys

from kit import table

STEEL = 490.0  # J/kgK, mean between 25 and 200 °C
SIGMA = 5.67e-8
SWELL = 12e-6  # of steel for each degree
CONTACT = 600.0  # W/m2K between the coated rim and the turned ring. Assumption
RING = 44e-3, 14e-3  # m: radius and height of a ring for the grinding table
DISC = 45e-3, 9e-3  # the disc below it
BARE = 0.3  # share of radiation that turned steel sends out. Assumption
OPEN = 0.6  # share of a face with slots that sees the air
MOTORS_IN_A_ROW = 4


def film(over, high, air, skin, wind=0.0, wide=0.05):
    """W/m2K of a body so many degrees over the air: rising air, or a wind of so many m/s, and radiation."""
    h = 1.42 * (max(over, 0.01) / high) ** 0.25
    if wind:  # across a cylinder
        h = max(h, 0.193 * (wind * wide / 1.6e-5) ** 0.618 * 0.89 * 0.026 / wide)
    a, b = air + 273.15, air + 273.15 + over
    return h + skin * SIGMA * (a * a + b * b) * (a + b)


def wait(q, P, wind=0.0, ring=True):
    """Seconds until this stator may be ground. q: its row of pieces.csv with yoke in mm. ring False: no heat goes into the ring."""
    half, high, bore, air = float(q['half']) / 1e3, float(q['high']) / 1e3, float(q['inner']) / 1e3, P['cell_C']
    face = (math.pi if q['shape'] == 'round' else 4 * 0.97) * half * half
    inside = half - q['yoke'] / 1e3 + 0.6e-3
    side = (2 * math.pi if q['shape'] == 'round' else 8) * half * high
    # the inside of the bore sees mostly itself: half of it counts
    skin = side + OPEN * (face - math.pi * bore * bore) * (1 if ring else 2) + math.pi * bore * high
    heat = float(q['kg']) * STEEL
    below = 7850 * math.pi * ((RING[0] ** 2 - inside**2) * RING[1] + DISC[0] ** 2 * DISC[1]) * STEEL
    bare = 2 * math.pi * (RING[0] * RING[1] + DISC[0] * DISC[1]) + math.pi * (RING[0] ** 2 - half**2 + DISC[0] ** 2)
    touch = CONTACT * max(face - math.pi * inside**2, 0.0) if ring else 0.0
    table_, t = air, 0
    for _ in range(MOTORS_IN_A_ROW if ring else 1):
        stack, t = P['bond_C'], 0
        while stack > P['grind_C'] and t < 86400:
            into = touch * (stack - table_)
            stack -= (into + film(stack - air, high, air, P['skin_e'], wind) * skin * (stack - air)) / heat
            table_ += (into - film(max(table_ - air, 0.0), RING[1], air, BARE, wind, 0.09) * bare * (table_ - air)) / below  # fmt: skip
            t += 1
    return t


def rows():
    """One row for each core. The same core with a brake or another tail takes the same time."""
    P = {r['name']: float(r['value']) for r in table('inputs/process.csv')}
    yoke = {r['motor']: float(r['yoke']) for n in ('step', 'magnet') for r in table(f'inputs/{n}_motors.csv')}
    out = []
    for q in table('data/pieces.csv'):
        if q['piece'] == 'stator' and q['motor'] in yoke:
            q = q | dict(yoke=yoke[q['motor']])
            row, alone = wait(q, P), wait(q, P, ring=False)
            fan = max(wait(q, P, 2.0), wait(q, P, 2.0, ring=False))
            wide = lambda c, q=q: round(SWELL * (c - P['cell_C']) * float(q['inner']) * 1e3, 1)
            out.append(dict(motor=q['motor'], seconds=60 * math.ceil(max(row, alone) / 60), on_the_ring_s=row, no_ring_s=alone, with_fan_s=fan, hot_um=wide(P['bond_C']), ground_um=wide(P['grind_C'])))  # fmt: skip
    return out


def wrong(L, P, gap):
    """What a table of these times must not say. gap: motor -> mm of air between rotor and stator."""
    out = []
    for r in L:
        if r['ground_um'] > 0.05 * gap[r['motor']] * 1e3:
            out.append(f"{r['motor']}: ground at {P['grind_C']:g} °C its bore is {r['ground_um']} µm too tight when it is cold")  # fmt: skip
        if r['seconds'] < max(r['on_the_ring_s'], r['no_ring_s']):
            out.append(f"{r['motor']}: {r['seconds']} s are too short, it needs {max(r['on_the_ring_s'], r['no_ring_s'])}")  # fmt: skip
    most = max(L, key=lambda r: r['seconds'])
    if P['cool_s'] < most['seconds']:
        out.append(
            f"process.csv: cool_s {P['cool_s']:g} is shorter than the {most['seconds']} s of the {most['motor']}"
        )
    if P['grind_C'] <= P['cell_C']:
        out.append('process.csv: a stack never gets colder than the air of the cell')
    return out


def gaps():
    out = {r['motor']: float(r['gap']) for r in table('inputs/step_motors.csv')}
    f = lambda r, k: float(r[k])
    return out | {r['motor']: f(r, 'bore') - math.hypot(f(r, 'flat'), f(r, 'block') / 2) - f(r, 'band') for r in table('inputs/magnet_motors.csv')}  # fmt: skip


def main():
    L, P, gap = rows(), {r['name']: float(r['value']) for r in table('inputs/process.csv')}, gaps()
    if '--test' in sys.argv:
        half = [r | dict(seconds=r['seconds'] // 2) for r in L]
        warm = [r | dict(ground_um=r['hot_um']) for r in L]
        plants = [
            ('half of the time', half, P, 'too short'),
            ('ground hot from the oven', warm, P, 'too tight'),
            ('a time that fits only the small motors', L, P | dict(cool_s=1800.0), 'cool_s'),
            ('colder than the air', L, P | dict(grind_C=25.0), 'never gets colder'),
        ]
        bad = [n for n, l, p, word in plants if not any(word in x for x in wrong(l, p, gap))]
        print(f'cooling.py: {len(plants)} planted mistakes, {len(bad)} not noticed', *bad)
        return bool(bad)
    for r in L:
        print(f"{r['motor']:5}{r['seconds'] / 60:4.0f} min, with a fan {r['with_fan_s'] / 60:3.0f}. Its bore is {r['hot_um']:4.1f} µm larger at {P['bond_C']:g} °C and {r['ground_um']} at {P['grind_C']:g} °C, on the radius")  # fmt: skip
    bad = wrong(L, P, gap)
    print(*bad, sep='\n') if bad else None
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
