"""How warm the cabinets get with new and with full filter mats and with a fan that stands, at which temperature the program has to warn and to stop, and when the mats have to be cleaned.

python cabinetwarm.py          writes Motors/made/cabinet_warm.csv and Motors/made/cabinet_mats.csv
python cabinetwarm.py --check  are both up to date, and do the numbers of Control/air.csv fit to them, to the lowest limit of the parts in each cabinet and to the wiring?
python cabinetwarm.py --test   plants mistakes that the check has to notice

Heat from the heat.csv of the cabinets, walls 5.5 W/m2K, air from ownduty.py, limits of the parts from Motors/inputs/cabinet_limits.csv.
A cabinet counts as one body of air: the warmest place may be a few K over it, so the thermometer hangs beside the part with the lowest limit or where the air leaves.
Nobody has measured a cabinet, a mat or the dust in the room.
"""

import csv
import functools
import io
import math
import pathlib
import re
import sys

import ownduty
import ownheads

H = pathlib.Path(__file__).resolve().parents[1]
WARM, MATS = H / 'Motors/made/cabinet_warm.csv', H / 'Motors/made/cabinet_mats.csv'
rd = lambda p: list(csv.DictReader(open(H / p, encoding='utf-8-sig', newline='')))
ROOM, AIR, WALL = 30.0, 0.34, 5.5  # °C of the hottest room as in cabinets.py, Wh/m3K, W/m2K
BIG = WALL * (
    1.2 * 0.8 + 2 * 1.2 * 0.3 + 0.8 * 0.3
)  # W/K of the cabinets power, D1 and D2 of 1200 x 800 x 300, without the back
ERROR = {
    '10k': 0.9,
    'PT1000': 1.0,
}  # K, all tolerances together. 10k: thermistor 1 % and its B 1 %, resistor 1 %, board R1 trimmed. PT1000: class B, transmitter 0.3 K (assumption)
KJ_K = 40.0  # heat that a big cabinet with all in it takes, kJ/K. Guess: 45 kg of steel, 25 kg of devices
# mats: a G3 mat of its shop goes from 35 to 250 Pa at 1.5 m/s with 400 g/m2, https://uk.rs-online.com/web/p/hvac-air-filters/2560524 read in a search result 2026-12-31. A straight line is the bad case
PER_G = (250 - 35) / 1.5 / 400  # Pa at 1 m/s for each g/m2
KEEPS = 0.45  # share of the dust of a room that such a mat holds, class ISO coarse 45 % of the same shop
DUST = (
    0.02,
    0.05,
    0.1,
)  # mg/m3 in the room. Guess: clean room, limit of the outer air for PM10, workshop where somebody grinds
MONTH = 730.0  # h
CLEANINGS = 3  # then a new mat, inputs/maintenance.csv
MATS_ROW = 'Filter mats of the cabinets'


@functools.cache
def flow(kind, dust):
    return ownduty.flows(kind, ownheads.FAN[kind]['rpm'], *ownduty.way(kind), dust=dust) if kind else 0.0


def tables():
    X = dict(
        air=rd('Control/air.csv'), limits=rd('Motors/inputs/cabinet_limits.csv'), fans={r['cabinet']: r for r in rd('Motors/inputs/cabinet_air.csv')},
        first={r['cabinet']: r for r in rd('FirstLine/Electrical/heat.csv')}, whole={r['cabinet']: r for r in rd('Electrical/Cabinets/heat.csv')},
        cells={r['cabinet']: r for p in ('Cells', 'LongMillCabinet') for r in rd(f'Electrical/{p}/heat.csv')},
        maintenance=rd('inputs/maintenance.csv'), words=rd('Electrical/cabinet_board.csv'), site=(H / 'Control/run.py').read_text(encoding='utf-8'),
        wires=[r for r in rd('Electrical/Cabinets/connections.csv') if 'A4' in (r['from_device'], r['to_device'])],
        signals={(r['cell'], r['signal']): r for r in rd('Control/cells/signals.csv')},
        devices={(c, r['name']): r for c in ('Motors', 'Mill', 'Lathe', 'Gauge', 'LongMill') for r in rd(f'{c}/electrical/devices.csv')},
    )  # fmt: skip
    kinds = {}
    for r in rd('FirstLine/Electrical/layout.csv'):
        if r['state'] == 'in place':
            kinds.setdefault(r['cabinet'], set()).add(r['kind'])
    for p in ('Electrical/Cells', *(f'{c}/electrical' for c in ('Motors', 'Mill', 'Lathe', 'Gauge', 'LongMill'))):
        for r in rd(f'{p}/layout.csv'):
            kinds.setdefault(re.sub(', (left|right) wall$', '', r['cabinet']), set()).add(r['kind'])
    return X | dict(kinds=kinds)


def limits(X, cabinet):
    """[(°C, part)] of the parts in this cabinet that have a figure, lowest first, and the names of those without one."""
    K, known, none = X['kinds'].get(cabinet, ()), [], []
    for r in X['limits']:
        if any(re.fullmatch(r['kind'], k) for k in K):
            if r['counts'] == 'limit':
                known.append((float(r['high_C']), r['part'], r['kind']))
            elif r['counts'] == 'unknown':
                none.append(r['part'])
    return sorted(known), none


def case(X, c, whole=False):
    """W, W/K of the walls, fans, kind of the fan"""
    f = X['fans'].get(c)
    if c in X['cells']:
        r = X['cells'][c]
        return (
            float(r['loss_W']),
            float(r['walls_W_K']),
            int(r['fans']),
            f['fan'] if f else 'M36C',
        )  # the second line still has bought fans of the same size
    return float(X['whole' if whole else 'first'][c]['loss_W']), BIG, int(f['fans']), f['fan']


def rise(q, dust, dead=0):
    """K over the room at full work. dead: fans that stand."""
    loss, wall, n, kind = q
    return loss / (wall + max(n - dead, 0) * flow(kind, dust) * AIR)


def warm(X):
    out = []
    for r in X['air']:
        if not r['stop_C']:
            continue
        c = r['cabinet']
        q, (known, none) = case(X, c), limits(X, c)
        new, full, dead = rise(q, ownduty.CLEAN), rise(q, ownduty.FULL), rise(q, ownduty.CLEAN, 1)
        later = f'{rise(case(X, c, True), ownduty.FULL):.1f}' if c in X['whole'] else ''
        out.append(dict(cabinet=c, loss_W=round(q[0]), walls_W_K=round(q[1], 1), fans=q[2], rise_new_mats_K=round(new, 1), rise_full_mats_K=round(full, 1), rise_one_fan_dead_K=round(dead, 1), rise_no_fan_K=round(q[0] / q[1], 1), rise_full_mats_whole_line_K=later, lowest_limit_C=round(known[0][0]), its_part=known[0][1], warn_C=r['warn_C'], stop_C=r['stop_C'], warn_rise_K=r['rise_K'], room_at_stop_new_mats_C=round(float(r['stop_C']) - new, 1), room_at_stop_full_mats_C=round(float(r['stop_C']) - full, 1), room_day_mean_new_mats_C=round(float(r['day_C']) - new, 1) if r['day_C'] else '', room_day_mean_full_mats_C=round(float(r['day_C']) - full, 1) if r['day_C'] else '', parts_without_a_figure='; '.join(none)))  # fmt: skip
    return out


def mats(X):
    """Months until the mats of a cabinet make its program warn, for a few guesses of the dust in the room. The first mat holds a share of the dust, the second one the same share of the rest."""
    out = []
    for r in X['air']:
        if not r['stop_C'] or r['cabinet'] == 'LongMill: Cabinet':
            continue
        q = case(X, r['cabinet'])
        kind = q[3]
        area = math.prod(ownheads.GRILLE[kind]['mat'][:2]) * 1e-6
        new = rise(q, ownduty.CLEAN)
        for what, most in (
            ('its warning by the rise', float(r['rise_K'])),
            (f'the limit in a room of {ROOM:.0f} °C', float(r['limit_C']) - ROOM),
        ):
            lo, hi = ownduty.CLEAN, 2000.0
            if rise(q, lo) >= most:
                hi = lo
            for _ in range(40):
                m = (lo + hi) / 2
                lo, hi = (m, hi) if rise(q, m) < most else (lo, m)
            grams = (
                2 * (lo - ownduty.CLEAN) / PER_G / (2 - KEEPS)
            )  # g/m2 in the first mat, so that both together resist as two of lo
            row = dict(
                cabinet=r['cabinet'],
                until=what,
                rise_new_K=round(new, 1),
                rise_then_K=round(rise(q, lo), 1),
                m3_h_new=round(flow(kind, ownduty.CLEAN), 1),
                m3_h_then=round(flow(kind, lo), 1),
                g_m2_in_the_first_mat=round(grams),
            )
            for d in DUST:
                per = (flow(kind, ownduty.CLEAN) + flow(kind, lo)) / 2 * MONTH * d * 1e-3 * KEEPS / area
                row[f'months_at_{d:g}_mg_m3'] = f'{grams / per:.1f}' if grams / per < 24 else 'over 24'
            out.append(row)
    return out


def minutes(X, c='power', start=None, to=45.0):
    """Minutes until the air of a big cabinet passes a temperature after all its fans have stopped at once, at full work and in the hottest room."""
    loss, wall, n, kind = case(X, c)
    t, x = 0.0, rise((loss, wall, n, kind), ownduty.CLEAN) if start is None else start - ROOM
    while x < to - ROOM and t < 600:
        x += (loss - wall * x) / (KJ_K * 1e3) * 6
        t += 0.1
    return t


def faults(X):
    bad = []
    rows = {(r['program'], r['cabinet']): r for r in X['air']}
    watched = {r['cabinet']: r for r in X['air'] if r['stop_C']}
    for c, r in X['fans'].items():
        if r['fan'] and c not in watched:
            bad.append(f'{c} has a fan and nobody looks at its air')
    for c, K in X['kinds'].items():
        for k in sorted(K):
            if c in watched and not any(re.fullmatch(r['kind'], k) for r in X['limits']):
                bad.append(f'{c}: {k} has no row in cabinet_limits.csv')
    for c, r in watched.items():
        q, (known, _) = case(X, c), limits(X, c)
        warn, stop, most, step = (float(r[k]) for k in ('warn_C', 'stop_C', 'limit_C', 'rise_K'))
        new, full, dead = rise(q, ownduty.CLEAN), rise(q, ownduty.FULL), rise(q, ownduty.CLEAN, 1)
        if most != known[0][0]:
            bad.append(
                f'{c}: air.csv says that its parts take {most:g} °C, the lowest limit is {known[0][0]:g} °C of {known[0][1]}'
            )
        if not any(
            k in r['part'] or k in r['part'].replace('breakers', 'breaker').replace('drives', 'drive')
            for k in ('residual current breaker', 'braking clamp', 'step drive D4')
        ):
            bad.append(f'{c}: {r["part"]} is not a part that sets a limit')
        err = ERROR['10k' if r['reads'] == '10k' else 'PT1000']
        if stop + err > most + 0.01:
            bad.append(
                f'{c}: with {err:g} K of error the program stops at {stop + err:.1f} °C, its parts take {most:g}'
            )
        heat = X['cells'].get(c) or X['first'].get(c) or X['whole'][c]
        if float(heat['limit_C']) != known[0][0]:
            bad.append(f'{c}: its heat.csv compares with {heat["limit_C"]} °C, the weakest part takes {known[0][0]:g}')
        if warn > stop - 1:
            bad.append(f'{c}: warning and stop are {stop - warn:g} K apart')
        if ROOM + new >= stop:
            bad.append(f'{c}: with new mats the line stops in a room of {ROOM:g} °C')
        if not new + 0.5 <= step:
            bad.append(f'{c}: the warning by the rise comes with new mats, {new:.1f} K')
        if step > dead - 1.5:
            bad.append(f'{c}: a dead fan gives {dead:.1f} K, the warning comes at {step:g}')
        if c in (*X['first'], 'cells cabinet') and step > full + 0.15:
            bad.append(f'{c}: full mats give {full:.1f} K, the warning comes at {step:g}')
        if (r['day_C'] != '') != any(
            L['day_C'] and re.fullmatch(L['kind'], k) for L in X['limits'] for k in X['kinds'][c]
        ):
            bad.append(f'{c}: the limit for the mean of a day is missing or stands there for nothing')
        if r['program'] not in r['stops'].split():
            bad.append(f'{c}: the program that reads it does not stop')
    if set(watched.get('cells cabinet', {}).get('stops', '').split()) != {'Motors', 'Mill', 'Lathe', 'Gauge'}:
        bad.append('cells cabinet: not all four cells stop when it gets too warm')
    # what the programs read
    want = {'power': 'AI7', 'D1': 'AI8', 'D2': 'AI9', 'room': 'AI10', '5 V': 'AI1'}
    pin = {'AI7': 'J10: 3', 'AI8': 'J10: 8', 'AI9': 'J11: 3', 'AI10': 'J11: 8', 'AI1': 'J7: 3'}
    w = [int(v, 16) for v in X['words'][0]['words'].split()]
    line, address = (int(v) for v in re.search(r'air=dict\(\s*line=(\d+),\s*address=(\d+)', X['site']).groups())
    if len(w) != 12 or w[:2] != [0x5231, 0x1E01] or w[2] != 0x300 + address:
        bad.append(f'cabinet_board.csv: the board does not answer as AI8 at address {address}')
    ends = {(r['from_device'], r['from_terminal'], r['to_device'], r['to_terminal']) for r in X['wires']}
    ends |= {(c, d, a, b) for a, b, c, d in ends}
    for r in X['air']:
        if r['program'] == 'line':
            n, ai = int(r['channel']), want.get(r['cabinet'], '')
            if w[2 + n : 3 + n] != [int(ai[2:] or 0)]:
                bad.append(f"{r['cabinet']}: channel {n} of the board does not read {ai}")
            other = ('A4', 'J10: 4') if r['cabinet'] == '5 V' else (f"{r['cabinet']} thermometer", '1')
            if ('A4', pin.get(ai), *other) not in ends:
                bad.append(f"{r['cabinet']}: no wire goes from {' '.join(other)} to pin {pin.get(ai)} of A4")
            if r['reads'] == '10k' and not any(
                a == 'A4' and b in ('J10: 2', 'J10: 7', 'J11: 2', 'J11: 7') and (c, d) == (other[0], '2')
                for a, b, c, d in ends
            ):
                bad.append(f"{r['cabinet']}: the thermometer has no way back to 0 V")
        else:
            if not any((c, r['reads']) in X['signals'] for c in (r['program'], '*')):
                bad.append(f"{r['cabinet']}: the {r['program']} cell has no signal {r['reads']}")
            d = X['devices'].get((r['program'], r['reads']))
            if not d or 'AI8' not in str(d.values()):
                bad.append(f"{r['cabinet']}: {r['reads']} hangs on no input of the {r['program']} cell")
    for a, b in ((f'{line}A', 'J2: 1'), (f'{line}B', 'J2: 2')):
        if ('A4', b, 'A2', a[-1]) not in ends:
            bad.append(f'the bus of line {line} does not reach A4, {b}')
    if ('A4', 'J1: 1') not in {e[:2] for e in ends} or ('A4', 'J1: 3') not in {e[:2] for e in ends}:
        bad.append('A4 has no supply')
    if ('line', 'room') not in rows or ('Gauge', 'room') not in rows:
        bad.append('nobody reads the temperature of the room')
    m = next((r for r in X['maintenance'] if r['what'] == MATS_ROW), None)
    if not m or m['every'] != '1 month' or 'page' not in m['how'] or m['stands_in'] != 'Control/air.py#DAYS = 30':
        bad.append(f'inputs/maintenance.csv: {MATS_ROW} has to be cleaned each month and when the page asks for it')
    return bad


def text(rows):
    s = io.StringIO()
    w = csv.DictWriter(s, rows[0], lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()


def test():
    import copy

    X0 = tables()
    if said := faults(X0):
        print(*said, sep='\n')
        return 1
    missed = []
    row = lambda X, c, p='': next(r for r in X['air'] if r['cabinet'] == c and p in r['program'])
    P = {
        'the old limit of 45 °C for the power cabinet': (lambda X: row(X, 'power').update(limit_C='45'), 'lowest limit'),
        'a stop at 40 °C without room for the error': (lambda X: row(X, 'D2').update(stop_C='40'), 'of error'),
        'warning and stop at the same temperature': (lambda X: row(X, 'D2').update(warn_C='39'), 'apart'),
        'a stop that comes with new mats': (lambda X: row(X, 'power').update(stop_C='35.5', warn_C='34'), 'with new mats the line stops'),
        'a warning that comes with new mats': (lambda X: row(X, 'D2').update(rise_K='4'), 'comes with new mats'),
        'a warning that does not see a dead fan': (lambda X: row(X, 'cells cabinet').update(rise_K='14'), 'a dead fan'),
        'a warning that does not see full mats': (lambda X: row(X, 'D1').update(rise_K='7.5'), 'full mats'),
        'a cabinet with a fan that nobody reads': (lambda X: X['air'].remove(row(X, 'Lathe: Cabinet')), 'nobody looks'),
        'a new kind of part without a limit': (lambda X: X['kinds']['D1'].add('coffee machine'), 'no row in cabinet_limits'),
        'a part that takes less than all others': (lambda X: X['limits'].append(dict(X['limits'][0], kind='NDR-480', high_C='35', part='weak supply')), 'weak supply'),
        'more heat in the power cabinet': (lambda X: X['first']['power'].update(loss_W='520'), 'power'),
        'heat.csv compares with 45 °C again': (lambda X: X['first']['power'].update(limit_C='45'), 'its heat.csv compares'),
        'two fans in the power cabinet, as before': (lambda X: X['fans']['power'].update(fans='2'), 'power'),
        'only one fan in D1': (lambda X: X['fans']['D1'].update(fans='1'), 'D1'),
        'the mean of a day is forgotten': (lambda X: row(X, 'power').update(day_C=''), 'mean of a day'),
        'only the motor cell stops': (lambda X: row(X, 'cells cabinet').update(stops='Motors'), 'not all four'),
        'the reader itself goes on': (lambda X: row(X, 'Mill: Cabinet').update(stops='Lathe'), 'does not stop'),
        'two channels changed over in the board': (lambda X: X['words'][0].update(words=X['words'][0]['words'].replace('0007 0008', '0008 0007')), 'channel'),
        'the board at another address': (lambda X: X['words'][0].update(words=X['words'][0]['words'].replace('033D', '033E')), 'address'),
        'the wire of D2 is missing': (lambda X: X['wires'].remove(next(r for r in X['wires'] if 'D2 thermometer' in (r['from_device'], r['to_device']) and '1' in (r['from_terminal'], r['to_terminal']))), 'no wire'),
        'no way back to 0 V': (lambda X: X['wires'].remove(next(r for r in X['wires'] if 'D1 thermometer' in (r['from_device'], r['to_device']) and '2' in (r['from_terminal'], r['to_terminal']))), 'no way back'),
        'the bus ends before the board': (lambda X: X['wires'].remove(next(r for r in X['wires'] if 'J2: 1' in (r['from_terminal'], r['to_terminal']))), 'bus of line'),
        'the board has no supply': (lambda X: X['wires'].remove(next(r for r in X['wires'] if 'J1: 1' in (r['from_terminal'], r['to_terminal']))), 'no supply'),
        'a signal that the cell does not have': (lambda X: X['signals'].pop(('Gauge', 'Cells cabinet thermometer')), 'has no signal'),
        'a thermometer without an input': (lambda X: X['devices'].pop(('Gauge', 'Cells cabinet thermometer')), 'hangs on no input'),
        'nobody reads the room': (lambda X: X['air'].remove(row(X, 'room', 'Gauge')), 'temperature of the room'),
        'the mats once a year': (lambda X: next(r for r in X['maintenance'] if r['what'] == MATS_ROW).update(every='12 months'), 'each month'),
    }  # fmt: skip
    for name, (do, word) in P.items():
        X = copy.deepcopy(X0)
        do(X)
        if not any(word in t for t in faults(X)):
            missed.append(name)
    print(*(f'planted and not noticed: {n}' for n in missed), sep='\n', end='\n' * bool(missed))
    print(f'cabinetwarm: planted {len(P) - len(missed)} of {len(P)} noticed')
    return bool(missed)


def main():
    if '--test' in sys.argv:
        return test()
    X = tables()
    W, M = warm(X), mats(X)
    bad = faults(X)
    if '--check' in sys.argv:
        for p, rows in ((WARM, W), (MATS, M)):
            if not p.exists() or p.read_text(encoding='utf-8') != text(rows):
                bad.append(f'{p.name} is old: run src/cabinetwarm.py')
    else:
        for p, rows in ((WARM, W), (MATS, M)):
            p.write_text(text(rows), encoding='utf-8', newline='\n')
        for r in W:
            print(
                f"{r['cabinet']:22} {r['loss_W']:4} W  over the room: new mats {r['rise_new_mats_K']:4}  full {r['rise_full_mats_K']:4}  one fan dead {r['rise_one_fan_dead_K']:4} K | limit {r['lowest_limit_C']} {r['its_part'][:34]:34} warns {r['warn_C']} or +{r['warn_rise_K']}, stops {r['stop_C']} °C | room at the stop {r['room_at_stop_new_mats_C']}, full mats {r['room_at_stop_full_mats_C']}, mean of a day {r['room_day_mean_new_mats_C'] or '-'}"
            )
        for r in M:
            print(
                f"{r['cabinet']:22} {r['until']:34} {r['rise_then_K']:4} K, {r['m3_h_then']} m3/h, months: "
                + ', '.join(f'{v} at {k[10:-6]} mg/m3' for k, v in r.items() if k.startswith('months'))
            )
        print(
            f'all fans of the power cabinet stand at once: 39 °C after {minutes(X, to=39.0):.0f} min, 45 °C after {minutes(X):.0f} min, 50 °C after {minutes(X, to=50.0):.0f} min'
        )
    print(*bad, sep='\n', end='\n' * bool(bad))
    print(f'cabinetwarm: {len(W)} cabinets, faults {len(bad)}')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
