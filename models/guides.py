"""Guides and fits: does a slide stay in its guide, does it stick, do sizes on both sides of a joint agree?"""

import re

from models.lib import data, judge, missing, num, rows

AREA = 'tolerance'
FRICTION = 0.15  # steel in aluminium or bronze, dry
ROLLING = 0.01  # carriage with balls on a rail, with seals
HOUSING_LOSS = 9.5  # mm of housing depth the guide pins cannot use, from design/src/slides.py

BUSH = 10.0  # mm, length of the bronze bushes
STEPS = ('fix the first rail', 'run the travel', 'tighten the second rail', 'shim', 'glue')
PLAY = 0.2  # mm a rail can move sideways in its screw holes
FOIL = 0.02  # mm, thinnest gap that is worth filling


def overlap(a, b, k):
    """Common length of two boxes along one axis."""
    return max(0.0, min(a[1][k], b[1][k]) - max(a[0][k], b[0][k]))


def moved(box, k, way):
    lo, hi = list(box[0]), list(box[1])
    lo[k] += way
    hi[k] += way
    return lo, hi


def guided(s, q):
    """What guides a slider at the worst end of its way: length still in the guide, length that is there to be guided, friction."""
    k = s['k']
    body = q['body']
    if s.get('rail'):  # carriage on a small rail that moves with the slider
        part = {n: b for n, _, b in s['rail']}
        run = part['carriage'][1][k] - part['carriage'][0][k]
        on = min(overlap(moved(part['rail'], k, w), part['carriage'], k) for w in q['way'])
        return on, run, ROLLING
    if q['kind'] == 'side':
        return (
            min(guide_length(s, moved(body, k, w), w, q) for w in q['way']),
            body[1][k] - body[0][k],
            FRICTION,
        )
    # the slider hangs on pins that slide in one or two bushes. At the end of the way the pins still reach (pins - way) deep
    if 'pins' not in q:  # plan of an older design: one bush, pins as long as the housing allows
        deep = max(s['box'][1][k] - s['box'][0][k] - HOUSING_LOSS, 1)
        left = max(deep - max(abs(w) for w in q['way']), 0)
        return min(left, BUSH), min(deep, BUSH), FRICTION
    left = q['pins'] - max(abs(w) for w in q['way'])
    held = [min(b, left) - a for a, b in q['bushes'] if left > a]
    span = max((min(b, left) for a, b in q['bushes'] if left > a), default=0.0) - q['bushes'][0][0]
    whole = q['bushes'][-1][1] - q['bushes'][0][0]
    return (span if sum(held) > 0 else 0.0), whole, FRICTION


def guide_length(s, body, way, q):
    """Length of a flat slider inside the housing, or of its lug inside the longer nose of the housing, whichever holds it further apart."""
    k = s['k']
    inside = overlap(body, s['box'], k)
    if not s.get('nose'):
        return inside
    lug = moved(q['lug'][-1], k, way)
    if overlap(lug, s['nose'], k) <= 0:
        return inside
    ends = [(max(lug[0][k], g[0][k]), min(lug[1][k], g[1][k])) for g in (s['box'], s['nose']) if overlap(lug, g, k) > 0]
    return max(e[1] for e in ends) - min(e[0] for e in ends)


def engagement():
    """Share of a slider that is still inside its guide at the worst end of the stroke."""
    worst = []
    for s in data('Slides/plan.json'):
        for q in s['sliders']:
            if q['kind'] == 'direct':  # the actuator moves something that has its own guide
                continue
            on, whole, _ = guided(s, q)
            least = 0.999 if s.get('rail') else 0.35  # the balls of a small carriage must all stay on the rail
            worst.append((on / whole, s['name'], least))
    worst.sort()
    out = [n for v, n, least in worst if v < least]
    plain = min(v for v, _, least in worst if least < 0.9)
    rails = min((v for v, _, least in worst if least > 0.9), default=None)
    return [
        judge(
            'tolerance.guide_engagement',
            AREA,
            'Slides with less than 35 % of their length left in the guide at the end of the stroke',
            len(out),
            'slides',
            0,
            'lower',
            ', '.join(out[:4]),
            'geometry from Slides/plan.json',
            f'smallest share {plain:.2f}'
            + (
                f'. Carriages on a rail must stay on it with their whole length, smallest share {rails:.2f}'
                if rails is not None
                else ''
            ),
        )
    ]


def sticking():
    """A slide pushed beside its guide locks itself when 2 * friction * offset / guide length reaches 1. The guide length is the one left at the worst end of the way."""
    out = []
    for s in data('Slides/plan.json'):
        k = s['k']
        o = [i for i in range(3) if i != k]
        for q in s['sliders']:
            if not q.get('lug') or q['kind'] == 'direct':
                continue
            on, _, friction = guided(s, q)
            mid = [(q['body'][0][i] + q['body'][1][i]) / 2 for i in range(3)]
            if s.get('rail'):
                rail = next(b for n, _, b in s['rail'] if n == 'rail')
                mid = [(rail[0][i] + rail[1][i]) / 2 for i in range(3)]
            rod = [(q['lug'][0][0][i] + q['lug'][0][1][i]) / 2 for i in range(3)]
            away = sum((mid[i] - rod[i]) ** 2 for i in o) ** 0.5
            out.append((2 * friction * away / max(on, 0.1), s['name']))
    out.sort(reverse=True)
    n = [b for a, b in out if a > 0.7]
    return judge(
        'tolerance.guide_sticking',
        AREA,
        'Slides pushed so far off centre that they may stick',
        len(n),
        'slides',
        0,
        'lower',
        ', '.join(n[:4]),
        '2·µ·e/L ≤ 0.7, µ 0.15 for sliding and 0.01 for a rail with balls',
        f'highest value {out[0][0]:.2f} at {out[0][1]}' if out else '',
    )


def gearheads():
    """The small gearheads: does the centring fit into its bore, and does the motor turn within the limit of the maker?"""
    G = [g for f in ('units', 'feeds') for g in rows(f'Units/{f}_gearheads.csv')]
    wrong = [
        f"{g['axis']} {g['bore_mm']} {g['fit']}"
        for g in G
        if (float(g['bore_mm']), g['fit']) != (25.0, 'H7') or float(g['deep_mm']) < 2.0
    ]
    small = {r['axis'] for r in rows('Parts/mechanics.csv') if r['part_number'].startswith('EG17')}
    fast = [(float(a['motor_rpm']), a['axis']) for a in rows('data/axes.csv') if a['axis'] in small]
    n, axis = max(fast)
    return [
        judge(
            'tolerance.gearhead_pilot',
            AREA,
            'Plates whose bore does not take the 25 mm centring of the gearhead',
            len(wrong),
            'plates',
            0,
            'lower',
            ', '.join(wrong),
            'EG17-G5 drawing: 25 h7, 2 mm high',
            f'{len(G)} plates. EG17-G10 and G20 are taken to have the same front',
        ),
        judge(
            'motion.gearhead_speed',
            'motion',
            'Fastest motor in front of a small gearhead',
            n,
            'rpm',
            2000,
            'lower',
            axis,
            'EG17-G5 drawing: 2,000 rpm at most, 1,000 rpm all the time',
            f'{len(fast)} axes. All moves are short',
        ),
    ]


def motor_ends():
    """Result of trying every screw, shaft and motor in the finished solids (design/src/motorend.py --check). A drive without a result counts as wrong."""
    S = rows('data/stages.csv')
    need = [r for r in S if r['unit'].endswith('screw') or 'folded' in r['arrangement'] and r['part_number']]
    R = {(r['axis'], r['item']): r for r in rows('Stages/motor_ends.csv')}
    bad = [r['axis'] for r in need if R.get((r['axis'], r['item']), dict(fault='not tried'))['fault']]
    return judge(
        'tolerance.motor_ends',
        AREA,
        'Drives whose motor end cannot be bolted together',
        len(bad),
        'drives',
        0,
        'lower',
        ', '.join(sorted(set(bad))[:4]),
        'tried in the solids, Stages/motor_ends.csv',
        f'{len(need)} drives',
    )


def rail_pairs():
    """Every axis on two rails needs five steps in the assembly list, in this order, after the last screw of either rail. The second rail may not be tight before them."""
    pairs = {}
    for r in rows('Stages/moments.csv'):
        if r['rails_sharing'] == '2':
            pairs.setdefault((r['machine'], r['axis'], r['item'].endswith(' second stage')), []).append(r['item'])
    if not pairs:
        return missing('tolerance.rail_pairs', AREA, 'Axes on two rails', 'Stages/moments.csv', 'No pair in the table.')
    bad = []
    lists = {}
    for (machine, axis, _), items in pairs.items():
        if machine not in lists:
            lists[machine] = rows(f'Machines/{machine}/brackets.csv')
        B = lists[machine]
        mine = [r for r in B if f'pair {axis}:' in r['note'] and r['part'] in items and r['onto'] in items]
        touch = lambda r, i: r not in mine and any(r[k] == i or r[k].endswith(' of ' + i) for k in ('part', 'onto'))
        why = ''
        if [r['do'] for r in mine] != list(STEPS):
            why = f"{len(mine)} of {len(STEPS)} steps, or not in order"
        elif int(mine[0]['step']) < max((int(r['step']) for r in B for i in items if touch(r, i)), default=0):
            why = 'steps come before the last screw of a rail'
        else:
            second = mine[0]['part']
            tight = [r for r in B if r['do'] == 'screw on' and touch(r, second) and 'finger tight' not in r['note']]
            why = f"{second} is tightened in step {tight[0]['step']}, before the travel has run" if tight else ''
        if why:
            bad.append(f'{axis}: {why}')
    foil = [r for r in rows('inputs/prices.csv') if re.search(r'shim foil', r['match'], re.I)]
    if not foil or num(foil[0]['quantity']) < 1:
        bad.append('no shim foil on the buying list')
    elif not re.search(rf'\b{FOIL}\b', foil[0]['match']):
        bad.append(f'no foil of {FOIL} mm on the buying list')
    return judge(
        'tolerance.rail_pairs',
        AREA,
        'Rail pairs that nobody is told how to set parallel',
        len(bad),
        'axes',
        0,
        'lower',
        bad[0] if bad else '',
        'five steps in Machines/*/brackets.csv: fix one, run, tighten the other, shim, glue',
        f'{len(pairs)} pairs. Holes allow {PLAY} mm, the rails 0.004 to 0.010 mm (HIWIN MG series). Whether each pair runs free is measured when it is built',
    )


def run():
    return [
        *engagement(),
        sticking(),
        rail_pairs(),
        motor_ends(),
        *gearheads(),
        missing(
            'tolerance.stack',
            AREA,
            'Sum of tolerances from bed to tool for each precise task',
            'root sum square per machine',
            'Only the drawing tolerances are known. Needed first for N08 placing, N16 printing and N07 crimping.',
        ),
        missing(
            'tolerance.camera_offset',
            AREA,
            'Offset between camera and tool on N08, N11 and N14',
            'teaching routine, trial T13',
            'The teaching routine works in the simulation: every tool ends within 0.05 mm with cameras tilted by one degree (Control/aims.py --test). Trial T13 on the real machines is left.',
        ),
    ]
