"""How long a stator cools on the block in front of the oven until the wheel may touch its bore: data/cooling.csv. program.py writes it.

python design/Motors/src/cooling.py          shows the times
python design/Motors/src/cooling.py --test   plants mistakes, each has to be noticed

A stator leaves the oven with 200 °C. Steel is then 0.2 % larger, so the bore of an M42 has 0.027 mm more radius than cold, and its whole air gap is 0.06 mm. A bore that
is ground to its size hot is too tight when it is cold. So the stack cools to within 5 K of the air before it goes to the grinding table.

It stands on a cold block of aluminium, 1.2 kg on the shelf panel. Most of the heat goes down into the block, the rest into the air that rises along the stack, and by radiation.
The block gives its heat to the air and to the steel sheet of the shelf. It is still warm from the stators before: the time counts for the last of six in a row, each put
down as soon as the one before is gone.

Assumptions on the safe side: below the whole stack lies 0.2 mm of still air and 0.15 mm of epoxy, although it comes flat out of a press. Across its sheets it carries 2.5 W/mK,
and the shelf takes 0.5 W for each degree. A fin of 2 mm steel sheet round the block takes 0.7 by calculation. The air of the cell has 25 °C. In warmer air the stack ends
as many degrees warmer, and so do wheel and table. The way from the oven to the block, about a minute, is not counted.

hot_s: so long the stack is hotter than 60 °C, and nobody is asked to open the cell. table_s: so long it would take on the ring of the grinding table, where it stood before.
Nobody has measured any of this: a thermometer on the first stators shows whether the times are right.
"""

import math
import sys

from kit import table

STEEL = 490.0  # J/kgK, mean between 25 and 200 °C
ALUMINIUM = 900.0, 2700.0  # J/kgK, kg/m3
SIGMA = 5.67e-8
SWELL = 12e-6  # of steel for each degree
STILL = 0.028  # W/mK of the air below a stack
EPOXY = 0.15e-3 / 0.25  # m2K/W of its powder coat
FILL = 7650 * 0.96  # kg/m3 of a stack
CONTACT = 600.0  # W/m2K between the coated rim and the turned ring of the grinding table. Assumption
RING = 44e-3, 14e-3  # m: radius and height of a ring for the grinding table
DISC = 45e-3, 9e-3  # the disc below it
BARE = 0.3  # share of radiation that bare metal sends out. Assumption
OPEN = 0.6  # share of a face with slots that sees the air
IN_A_ROW = 6


def film(over, high, air, skin):
    """W/m2K of a body so many degrees over the air: rising air, and radiation."""
    a, b = air + 273.15, air + 273.15 + over
    return 1.42 * (max(over, 0.01) / high) ** 0.25 + skin * SIGMA * (a * a + b * b) * (a + b)


def sizes(q):
    """(half, high, bore, whole face, skin with one face, heat of one degree) of a stator in m, m2 and J/K. q: its row of pieces.csv."""
    half, high, bore = (float(q[k]) / 1e3 for k in ('half', 'high', 'inner'))
    face = (math.pi if q['shape'] == 'round' else 4 * 0.97) * half * half
    side = (2 * math.pi if q['shape'] == 'round' else 8) * half * high
    # the inside of the bore sees mostly itself: half of it counts
    skin = side + OPEN * (face - math.pi * bore * bore) + math.pi * bore * high
    return half, high, bore, face, skin, float(q['kg']) * STEEL


def on_block(q, P, row=IN_A_ROW):
    """Seconds on the block: (until the wheel may touch the bore, until a person may touch the stack)."""
    _, high, _, face, skin, heat = sizes(q)
    air, (x, y, z) = P['cell_C'], (P[f'block_{k}'] / 1e3 for k in 'xyz')
    below = ALUMINIUM[0] * ALUMINIUM[1] * x * y * z
    bare = 2 * (x + y) * z + x * y - face
    down = P['under_mm'] / 1e3 / STILL + EPOXY + high / 3 / P['through_W_mK']
    touch = float(q['kg']) / FILL / high / down
    block, t, hot = air, 0, 0
    for _ in range(row):
        stack, t, hot = P['bond_C'], 0, 0
        while stack > P['grind_C'] and t < 86400:
            into = touch * (stack - block)
            stack -= (into + film(stack - air, high, air, P['skin_e']) * skin * (stack - air)) / heat
            over = max(block - air, 0.0)
            block += (into - (film(over, z, air, BARE) * bare + P['shelf_W_K']) * over) / below
            t += 1
            hot += stack > P['touch_C']
    return t, hot


def on_table(q, P):
    """Seconds on the ring of the grinding table, for the last of four in a row, or without any heat into the ring if that takes longer."""
    half, high, bore, face, skin, heat = sizes(q)
    air, out = P['cell_C'], []
    inside = half - q['yoke'] / 1e3 + 0.6e-3
    below = 7850 * math.pi * ((RING[0] ** 2 - inside**2) * RING[1] + DISC[0] ** 2 * DISC[1]) * STEEL
    bare = 2 * math.pi * (RING[0] * RING[1] + DISC[0] * DISC[1]) + math.pi * (RING[0] ** 2 - half**2 + DISC[0] ** 2)
    for ring in (True, False):
        touch = CONTACT * max(face - math.pi * inside**2, 0.0) if ring else 0.0
        more = 0.0 if ring else OPEN * (face - math.pi * bore * bore)
        warm, t = air, 0
        for _ in range(4 if ring else 1):
            stack, t = P['bond_C'], 0
            while stack > P['grind_C'] and t < 86400:
                into = touch * (stack - warm)
                stack -= (into + film(stack - air, high, air, P['skin_e']) * (skin + more) * (stack - air)) / heat
                warm += (into - film(max(warm - air, 0.0), RING[1], air, BARE) * bare * (warm - air)) / below
                t += 1
        out.append(t)
    return max(out)


def rows():
    """One row for each core. The same core with a brake or another tail takes the same time. Full minutes."""
    P = {r['name']: float(r['value']) for r in table('inputs/process.csv')}
    yoke = {r['motor']: float(r['yoke']) for n in ('step', 'magnet') for r in table(f'inputs/{n}_motors.csv')}
    out, full = [], lambda s: 60 * math.ceil(s / 60)
    for q in table('data/pieces.csv'):
        if q['piece'] == 'stator' and q['motor'] in yoke:
            cold, hot = on_block(q, P)
            wide = lambda c, q=q: round(SWELL * (c - P['cell_C']) * float(q['inner']) * 1e3, 1)
            out.append(dict(motor=q['motor'], seconds=full(cold), hot_s=full(hot), table_s=full(on_table(q | dict(yoke=yoke[q['motor']]), P)), hot_um=wide(P['bond_C']), ground_um=wide(P['grind_C'])))  # fmt: skip
    return out


def wrong(L, P, gap):
    """What a table of these times must not say. gap: motor -> mm of air between rotor and stator."""
    out, Q = [], {q['motor']: q for q in table('data/pieces.csv') if q['piece'] == 'stator'}
    for r in L:
        k = r['motor']
        if r['ground_um'] > 0.05 * gap[k] * 1e3:
            out.append(f"{k}: ground at {P['grind_C']:g} °C its bore is {r['ground_um']} µm too tight when it is cold")
        cold, hot = on_block(Q[k], P)
        if r['seconds'] < cold:
            out.append(f"{k}: {r['seconds']} s are too short on a block that is still warm, it needs {cold}")
        if r['hot_s'] < hot:
            out.append(f"{k}: after {r['hot_s']} s a person may come in, and it has more than {P['touch_C']:g} °C")
    for n, s in (('cool_s', 'seconds'), ('hot_s', 'hot_s')):
        most = max(L, key=lambda r: r[s])
        if P[n] < most[s]:
            out.append(f"process.csv: {n} {P[n]:g} is shorter than the {most[s]} s of the {most['motor']}")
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
        Q = {q['motor']: q for q in table('data/pieces.csv') if q['piece'] == 'stator'}
        first = [r | dict(seconds=on_block(Q[r['motor']], P, 1)[0]) for r in L]
        plants = [
            ('half of the time', [r | dict(seconds=r['seconds'] // 2) for r in L], P, 'too short'),
            ('a block that is always as cold as for the first stator', first, P, 'still warm'),
            ('ground hot from the oven', [r | dict(ground_um=r['hot_um']) for r in L], P, 'too tight'),
            ('a person comes in after five minutes', [r | dict(hot_s=300) for r in L], P, 'a person may come in'),
            ('a time that fits only the small motors', L, P | dict(cool_s=1200.0), 'cool_s'),
            ('colder than the air', L, P | dict(grind_C=25.0), 'never gets colder'),
        ]
        bad = [n for n, l, p, word in plants if not any(word in x for x in wrong(l, p, gap))]
        print(f'cooling.py: {len(plants)} planted mistakes, {len(bad)} not noticed', *bad)
        return bool(bad)
    for r in L:
        print(f"{r['motor']:5}{r['seconds'] / 60:4.0f} min, the first {r['hot_s'] / 60:2.0f} over {P['touch_C']:g} °C. On the grinding table {r['table_s'] / 60:3.0f}. Its bore is {r['hot_um']:4.1f} µm larger at {P['bond_C']:g} °C and {r['ground_um']} at {P['grind_C']:g} °C, on the radius")  # fmt: skip
    bad = wrong(L, P, gap)
    print(*bad, sep='\n') if bad else None
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
