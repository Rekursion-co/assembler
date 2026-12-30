"""Makes nests and moves for the axes of a line from their model, and the lists of the axis cell for its control program.

python design/Axis/src/lists.py            writes data/trays.csv (every tray of a line and for which axes it is) and data/axes_on_trays.csv (what the cell does for each axis, and why not)
python design/Axis/src/lists.py --play     plays every tray in both places of the table beside a full tray, looks for bodies that meet, and signs the trays that are free of it.
                                          Only new and changed ones. With --again all, and then it also says which line of may_touch.csv no tray needs
python design/Axis/src/lists.py --check    says whether the files are old and whether a tray or the shapes of the cell were changed after it was played
python design/Axis/src/lists.py --test     plants faults, and makes and plays trays for ten axes that nobody chose
python design/Axis/src/lists.py --stl DIR  writes the nests of all trays as STL for the printer, never into the repository

The model of an axis is design/data/stages.csv: rail, screw, rack and motor with their sizes. The moves come from program.py, with other lengths.
What is new here: the camera looks at each hole before the driver goes there, and each tray also works in the second place.
design/Control/build_cells.py takes only trays that were signed.
"""

import collections
import csv
import hashlib
import itertools
import json
import math
import pathlib
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HOME / 'src'), str(HOME.parent / 'src')]
import cell

sys.path.insert(0, str(HOME / 'src'))  # cell.py puts the folder of the Motor cell first, and that has a program.py too
import program as pr
from cell import CY, PALLET, PLACE, TIP, XL, YN, YS

sys.path.append(str(HOME.parent / 'Control'))
from holes import DOTS, FAR, HIGH, LEVEL, RIM, VIEW  # what finds the holes later says how much a picture shows

CAMERA, LENS = 1095.0, 56.0  # x of its lens in the factory, and how far it stands behind the upright driver
seen = lambda h: 1.0 - (h - LEVEL) / HIGH  # the picture shows less of what lies higher
NEAR = 190.0  # least y of the lens: there its carriage ends
SECOND = 2 * PLACE  # mm from the first place of the table to the second one
SIDE = 146.0  # mm on each side of the middle of a tray that its load may take
RACK, END = pr.RACK, pr.END
# rail: half of its width is wide / 2. holes every step mm. half: of its block, roof: over the bar, four: holes of the block
RAILS = {
    'MGN9': dict(wide=9.0, high=6.5, step=20.0),
    'MGN12': dict(wide=12.0, high=8.0, step=25.0),
    'MGN15': dict(wide=15.0, high=10.0, step=40.0),
}
COLUMNS = [
    'name',
    'template',
    'values',
    'moves',
    'pictures',
    'holes',
    'nests',
    'for',
    'places',
    'sign',
    'cell',
    'set',
]  # set: trays with the same name here stand on the same nests


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class Listed(pr.Program):
    """A program with pictures. Each hole that a picture has shown gets a number, and the moves over it name that number."""

    def __init__(s, name):
        super().__init__(name)
        s.holes, s.at_hole, s.turns = [], {}, {}

    def look(s, station, holes):
        left = sorted(holes, key=lambda h: (h[1], h[0]))
        share = seen(max(h[2] for h in holes))
        wide, deep = VIEW[0] * share - 2 * RIM, VIEW[1] * share - 2 * RIM
        while left:
            low = left[0][1]
            one = [h for h in left if h[1] - low <= deep]
            x = [h[0] for h in one]
            if max(x) - min(x) > wide:
                one = [h for h in one if h[0] - min(x) <= wide]
            left = [h for h in left if h not in one]
            x, y = ((min(h[i] for h in one) + max(h[i] for h in one)) / 2 for i in (0, 1))
            y = max(y, NEAR)
            s.do('camera over the holes', station, {'X': CAMERA - XL - x, 'Y': y - LENS - CY}, by='')
            at = len(s.rows)
            for h in sorted(one, key=lambda h: (h[1], h[0])):
                assert abs(h[1] - y) <= VIEW[1] / 2 * share - RIM + 0.01 and abs(h[0] - x) <= VIEW[0] / 2 * share - RIM + 0.01, f'{s.name}: a hole at y {h[1]:g} is not in the picture'  # fmt: skip
                s.holes.append(dict(motor=s.name, hole=len(s.holes) + 1, step=at, x=round(h[0], 3), y=round(h[1], 3), z=round(h[2], 3), mm=h[3], beside_x=round(h[0] - x, 3), beside_y=round(h[1] - y, 3)))  # fmt: skip

    def turn(s, tool, station, turns):
        super().turn(
            tool, station, turns, [len(s.turns)]
        )  # its own count, or a tray would depend on what was made before it
        s.turns[len(s.rows)] = turns

    def bit_back(s, tool, station):
        s.bit(tool, station, leave=2, take=0)

    def go(s, what, station, tool, x, y, **more):
        super().go(what, station, tool, x, y, **more)
        if tool == 'Upright' and what.startswith('over the ') and what not in ('over the next screw', *pr.AT_RACK):  # fmt: skip
            hit = [h for h in s.holes if math.hypot(h['x'] - x, h['y'] - y) < 0.05]
            assert hit, f'{s.name}: no picture shows the hole at {x:g} {y:g}'
            s.at_hole[len(s.rows)] = hit[-1]['hole']


def beside(p, way):
    """The tray in the other place is as full as it may be."""
    x = XL + way * SECOND
    p.lay('tray beside', [pr.box(x - 150, x + 150, YS, YN, cell.STRIP, PALLET), pr.box(x - SIDE, x + SIDE, YS, END, PALLET, TIP - 0.2)], 11.5)  # fmt: skip


def second(p):
    """The same tray in the second place: the table goes 310 mm further. Only the rack of the bits stands on the table itself."""
    q = Listed(p.name)
    q.holes, q.at_hole, q.turns, q.ways, q.nut = p.holes, p.at_hole, p.turns, p.ways, p.nut
    for r in p.rows:
        to = dict(t.split('=') for t in r['to'].split(';') if t)
        if 'X' in to and r['what'] not in ('home', *pr.AT_RACK):
            to['X'] = f'{float(to["X"]) - SECOND:g}'
        q.rows.append(r | dict(to=';'.join(f'{k}={v}' for k, v in to.items())))
    move = lambda t: ' '.join(
        f'{float(v) + SECOND:g}' if i in (0, 3) else v for i, v in enumerate(t.split()[1:])
    )  # noqa: E731
    q.sizes = [r | dict(bodies='|'.join(f'{t.split()[0]} {move(t)}' for t in r['bodies'].split('|'))) for r in p.sizes]
    return q


OUT_AGAIN = {  # what the way out is called, so that the control program can tell it from the way in
    'table to the lift': 'finished tray to the lift',
    'hook down over the bar': 'hook down over the finished tray',
    'shutter opens': 'shutter opens for the finished tray',
    'shutter closes': 'shutter closes behind it',
}


AWAY = 'shutter closes', 'carriage to the hook'


def fetch(place):
    """A full tray comes from the lift into this place, the table goes to both ends, and the tray goes back. The other place is full as well."""
    by = SECOND * (place - 1)
    p = pr.full_tray()
    p.name = f'tray of place {place}'
    for r in p.rows + p.sizes:
        r['motor'] = p.name
    i = next(i for i, r in enumerate(p.rows) if r['what'] == 'shutter opens')
    head = [r for r in p.rows[:i]]
    q = Listed(p.name)
    q.sizes = p.sizes
    q.rows = head
    beside(q, 2 - place)  # laid down while the table stands at home, as all pieces
    if by:
        q.do('table to the lift', 'load', {'X': -by})
    back = False
    for r in p.rows[i:]:
        back = back or r['what'] == 'table to the lift'
        what, there = OUT_AGAIN.get(r['what'], r['what']) if back else r['what'], by and r[
            'what'
        ] == 'table to the lift'
        q.rows.append(r | dict(step=len(q.rows) + 1, what=what, to=f'X={-by:g}' if there else r['to']))
        if what == AWAY[0]:  # a finished tray may go out from the other place now: the hook takes it there
            q.do(AWAY[1], 'load', {'Y': 298})
    return q


# --- which trays a line needs ---
LANE = pr.EDGE - 8  # mm: a longer rail does not fit beside others


def rail(r):
    """A rail of an axis on its bar, or why the cell cannot do it. Rails MGN9 go together on trays with three lanes, see lanes()."""
    size = r['rail'].split()[0] if r['rail'] else ''
    k = re.match(r'MGN(\d+)([CH]?)', size)
    long = round(float(r['rail_mm']))
    if not k or f'MGN{k[1]}' not in RAILS:
        return f'rail {size or "without a size"}: its screws are M2, and no bit for them is planned'
    q = dict(RAILS[f'MGN{k[1]}'])
    if k[1] == '15':
        return 'rail MGN15: its carriage is 32 mm wide and no nest was made for it yet'
    if k[1] == '9' and long <= LANE:
        return 'lane', long
    n = int((long - 10) // q['step']) + 1
    q |= dict(long=float(long), first=round((long - (n - 1) * q['step']) / 2, 2))
    y0 = min(200.0, END - long)
    if y0 + q['first'] < NEAR - VIEW[1] / 2 + RIM:
        return f'a rail of {long} mm is too long: the camera does not reach its first hole. {END - NEAR + VIEW[1] / 2 - RIM:.0f} from there to its end are the most'
    return f'rail {size[: len(k[0]) - len(k[2])]} {long} mm', 'rail_unit', q | dict(y0=y0)


def boxes(r):
    """Size of each drawn piece of an axis, sorted from thin to long."""
    out = {}
    for t in r['pieces'].split(' | '):
        if ': ' in t:
            out.setdefault(t.split(':')[0], sorted(float(v) for v in t.split(': ')[2].split(' @')[0].split('x')))
    return out


AT = float(next(r['value'] for r in rows(HOME / 'inputs/process.csv') if r['name'] == 'home_at_mm'))


def meets(stroke):
    """So far from its home mark an axis meets the ball. One with a short way meets it earlier, and goes on a little after it."""
    return min(AT, stroke - 4)


def screws():
    """The drawn end of each ball screw: (axis and item) -> whole length, how far it comes out of its block, thread of the lock nut."""
    out = {}
    for r in rows(HOME.parent / 'Stages/ball_screws.csv'):
        for n in r['used_for'].split('; '):
            out[n] = dict(long=float(r['A_whole']), out=float(r['B_end']) + float(r['C_fine_thread']), thread=r['thread'])  # fmt: skip
    return out


SCREWS, SIZES = screws(), {'M6x0.75': 8, 'M8x1': 10}  # thread of the nut -> size of the screw, as in ENDS of program.py


def drive(r):
    """Ball screw with its motor beside it, or in line with it."""
    B, folded, stroke = boxes(r), 'folded' in r['arrangement'], float(r['stroke'])
    if r['motor'] != 'CS-42':
        return f'motor {r["motor"]}: its plate is wider than the jaws open' if r['motor'] else 'no motor of its own'
    if 'screw' not in B or ('cover' if folded else 'motor') not in B:
        return 'its drawing names no screw, or no cover and no motor'
    b, long = B['screw'][0] / 2, B['screw'][2]  # long: from the face of its block to its end
    f = 326 if folded else 332
    if f + long > END:
        return (
            f'a screw of {long:.0f} mm is too long for the tray: {END - f:.0f} from the face of its block are the most'
        )
    if stroke < 8:
        return f'a stroke of {stroke:g} mm is too short: the probe meets the nut holder 4 mm behind its home mark at the least'
    if long < 20 + pr.ROOM + pr.runs(stroke, meets(stroke)) + pr.NUT / 2:
        return f'a screw of {long:.0f} mm is too short for its stroke: the nut holder does not find room'
    s = r.get('its screw') or SCREWS.get(f'{r["axis"]} {r["item"]}')
    if not s:
        return 'its screw has no drawing in design/Stages/ball_screws.csv'
    assert abs(s['long'] - long - s['out']) < 0.6 and s['out'] == (pr.STICKS if folded else pr.STICKS_IN_LINE), f'{r["axis"]} {r["item"]}: its screw is drawn with other ends than its tray'  # fmt: skip
    way = dict(stroke=stroke, at=meets(stroke), size=SIZES[s['thread']])
    if not folded:
        return f'drive in line {s["long"]:.0f} mm, block {2 * b:g}, motor {B["motor"][2]:.0f}, stroke {stroke:g}', 'inline_drive', dict(long=s['long'], b=b, motor=B['motor'][2]) | way  # fmt: skip
    apart = B['cover'][2] - b - 20
    if (apart + 20 + b) / 2 + 1 > cell.OPEN:
        return 'its motor plate is wider than the jaws open'
    return f'screw drive {s["long"]:.0f} mm, block {2 * b:g}, motor {apart:g} aside', 'screw_drive', dict(long=s['long'], b=b, apart=round(apart, 2)) | way  # fmt: skip


def unit(r):
    """A bought linear unit."""
    long, folded = float(r['rail_mm']), 'folded' in r['arrangement']
    if r['motor'] != 'CS-42':
        return f'motor {r["motor"]}: no nest was made for it yet'
    if long > (402 if folded else 470):
        return f'a unit with a rail of {long:.0f} mm is too long for the tray: {402 if folded else 470} is the most'
    stroke = float(r['stroke'])
    if stroke < 8:
        return f'a stroke of {stroke:g} mm is too short: the probe meets the carriage 4 mm behind its home mark at the least'
    name = f'linear unit {long:.0f} mm' + ('' if folded else ', motor in line') + (f', stroke {stroke:g}' if meets(stroke) < AT else '')  # fmt: skip
    return name, 'bought_unit' if folded else 'inline_unit', dict(long=long, stroke=stroke, at=meets(stroke))


def rack(r):
    B = boxes(r)
    long = B['rack'][2] if 'rack' in B else float(r['rail_mm'])
    if long > 552:
        return f'a rack of {long:.0f} mm is too long for the tray: 552 is the most'
    if long < 60:
        return f'a rack of {long:.0f} mm is too short for two feet of a nest'
    n = max(2, int((long - 24) // 72.5) + 1)
    step = 72.5 if long >= 24 + 72.5 else long - 24
    return f'rack {long:g} mm', 'rack_unit', dict(xr=RACK, long=long, step=round(step, 2), first=round((long - (n - 1) * step) / 2, 2))  # fmt: skip


def lanes(rails):
    """Rails for trays with three lanes: [(axis, item, mm)] -> [[three of them]]. A machine keeps its rails together, and what is left over goes with the rails of the machines next to it."""
    by = collections.defaultdict(list)
    for q in rails:
        by[q[0].split('/')[0]].append(q)
    full, rest = [], []
    for m, Q in by.items():
        n = len(Q) - len(Q) % 3
        full += [Q[i : i + 3] for i in range(0, n, 3)]
        if Q[n:]:
            rest.append(Q[n:])
    while rest:  # two of one machine and one of the next, then what stays
        a = rest.pop(0)
        while len(a) < 3 and rest:
            k = next((i for i, q in enumerate(rest) if len(q) == 3 - len(a)), None)
            k = next((i for i, q in enumerate(rest) if len(q) < 3 - len(a)), None) if k is None else k
            if k is None:  # only pairs are left: one of them is parted
                a, rest[0] = a + rest[0][: 3 - len(a)], rest[0][3 - len(a) :]
                break
            a = a + rest.pop(k)
        full.append(a)
    return full


def wanted(line=None):
    """(trays: name -> (template, values, axes), what the cell does for each axis, every tray of a line: name and [(axis, item, mm)] for each lane)."""
    R = {(r['axis'], r['item']): r for r in rows(HOME.parent / 'data/stages.csv')}
    trays, out, on, rails, single = {}, [], collections.defaultdict(list), [], []
    if line is None:
        line = [(k, R.get(k)) for k in ((r['axis'], r['item']) for r in rows(HOME / 'data/line_axes.csv'))]  # fmt: skip
    for key, r in line:
        if r is None:
            out.append(dict(axis=key[0], item=key[1], trays='', lead='', stroke='', people='this drive is no longer in the model of the machine'))  # fmt: skip
            continue
        A = []
        if r['unit'].startswith(('KK', 'MIS')):
            A.append(unit(r))
        else:
            if float(r['rail_mm']) and r['rail']:
                A += [rail(r)] * (2 if 'pair' in r['rail'] else 1)
            if 'rack' in r['unit']:
                A.append(rack(r))
            if 'screw' in r['unit']:
                A.append(drive(r))
            if 'belt' in r['unit']:
                A.append('its belt loop: people lay it round its rolls')
        good = [a for a in A if not isinstance(a, str)]
        for a in good:
            if a[0] == 'lane':
                rails.append((*key, a[1]))
            else:
                single.append(((*key, float(a[2].get('long', r['rail_mm']))), a))
        left = [a for a in A if isinstance(a, str)] + ['the four screws of its motor, they are reached from the other side of the block only'] * any(a[1] == 'inline_drive' for a in good)  # fmt: skip
        out.append(dict(axis=key[0], item=key[1], lead=r['lead'], stroke=r['stroke'], people='; '.join(left)))
    for Q in lanes(rails):
        same = [(a, b) for a, b in itertools.combinations([q[2] for q in Q], 2) if a != b and alike(a, b)]
        assert not same, f'rails of {same[0]} mm on one tray: the camera cannot say which is which'
        L = [float(q[2]) for q in Q] + [0.0] * (3 - len(Q))
        single.append((Q, (f'rails MGN9 {" + ".join(f"{v:g}" for v in L if v)} mm', 'rail_lanes', dict(longs=L))))
    loads, first = [], {(q['axis'], q['item']): n for n, q in enumerate(out)}
    for who, (name, template, values) in single:
        who = [who] if isinstance(who, tuple) else who
        q = trays.setdefault(name, (template, values, []))
        if 'unit' in name:  # one tray for all axes with this unit: the longest stroke counts
            values['stroke'] = q[1]['stroke'] = max(values['stroke'], q[1]['stroke'])
        assert q[1] == values, f'{name}: two axes ask for the same tray with other sizes'
        q[2].extend(w[0] for w in who)
        loads.append((name, who))
    loads.sort(key=lambda q: (min(first[w[:2]] for w in q[1]), q[0]))
    for name, who in loads:
        for w in who:
            on[w[:2]].append(name)
    for q in out:
        q['trays'] = '; '.join(on[q['axis'], q['item']])
    return trays, out, loads


def nests_of(name, template, values):
    """The name of the nests under a tray. Trays that differ only in lengths stand on the same ones."""
    v = values
    if template == 'rail_lanes':
        return 'rails MGN9, three lanes'
    if template == 'inline_drive':
        return f'drive in line, block {2 * v.get("b", 20.0):g}'
    if template == 'screw_drive':
        return f'screw drive, block {2 * v.get("b", 20.0):g}, motor {round(2 * v.get("apart", 45.0)) / 2:g} aside'  # a tenth more or less is less than the play of a nest
    return name


SHOWN = {  # the trays of program.py. The first one is played with every place
    'rail 472 mm': ('rail_unit', {}),
    'screw drive 368 mm': ('screw_drive', {}),
    'linear unit 300 mm': ('bought_unit', {}),
    'rack 459 mm': ('rack_unit', dict(xr=RACK)),
    'own unit 370 mm': ('own_unit', {}),
    'rails MGN9 472 + 472 + 472 mm': ('rail_lanes', {}),
    'drive in line 426 mm, block 40': ('inline_drive', {}),
}


def card():
    """The camera learns its place, for cellbench.py: the upright driver has a felt pen in place of its bit, makes its dots on a white card with two steps, and the camera looks at them."""
    p, x, y = pr.start('camera card'), 0.0, 330.0
    p.lay('camera card', [pr.box(XL - 45, XL + 45, y - 32, y + 32, PALLET, LEVEL), pr.box(XL - 18, XL + 18, y - 12, y + 12, LEVEL, LEVEL + max(d[2] for d in DOTS))], 0.2)  # fmt: skip
    for dx, dy, up in DOTS:
        p.go('pen over the card', 'card', 'Upright', x + dx, y + dy)
        p.down('pen on the card', 'card', 'Upright', LEVEL + up)
        p.up('Upright', 'card')
    p.do('camera over the card', 'card', {'X': CAMERA - XL - x, 'Y': y - LENS - CY})
    p.do('home', 'card', {'X': 0.0, 'Y': 0.0})
    return p


def card_():
    return make('camera card', 'card', {})


def make(name, template, values, place=1):
    """The program of a tray, in the first place or in the second one."""
    pr.MADE[0] = Listed
    try:
        f = card if template == 'card' else getattr(pr, template)
        p = (
            f(**values)
            if not values and (template == 'card' or SHOWN.get(name) == (template, {}))
            else f(name=name, **values)
        )
        beside(p, 1)
    finally:
        pr.MADE[0] = pr.Program
    # everything lies on the tray before the table moves, also what the program names later
    order = sorted(range(len(p.rows)), key=lambda i: (i > 0) + (p.rows[i]['what'] != 'lies ready' and i > 0))
    new = {old + 1: k + 1 for k, old in enumerate(order)}
    p.rows = [p.rows[i] | dict(step=k + 1) for k, i in enumerate(order)]
    for h in p.holes:
        h['step'] = new[h['step']]
    p.at_hole, p.turns = ({new[k]: n for k, n in q.items()} for q in (p.at_hole, p.turns))
    if place == 2:
        q = second(p)
        for r in q.sizes:  # what lies beside the second place lies in the first one
            if r['piece'] == 'tray beside':
                r['bodies'] = '|'.join(' '.join(f'{float(v) - 2 * SECOND:g}' if i in (1, 4) else v for i, v in enumerate(t.split())) for t in r['bodies'].split('|'))  # fmt: skip
        return q
    return p


NM = {  # which torque and which thread a screw has, by station, by turns, and by the driver where that matters
    ('rail', 10): ('rail_Nm', 'M3_mm'),
    ('rail', 8): ('soft_Nm', 'M3_mm'),
    ('rack', 10): ('rail_Nm', 'M3_mm'),
    ('rack', 14): ('soft_Nm', 'M3_mm'),
    ('drive', 14): ('soft_Nm', 'M3_mm'),
    ('drive', 20): ('cover_Nm', 'M3_mm'),
    ('unit', 14): ('soft_Nm', 'M3_mm'),
    ('own unit', 16): ('most_Nm', 'M4_mm'),
}


def orders(p):
    """Step -> what the control program has to know of this row alone: the holes that a picture shows, the hole to go to, the number of a screw, its turns, its torque and its thread."""
    out, W, n = collections.defaultdict(dict), {r['step']: r for r in p.rows}, 0
    for h in p.holes:
        q = out[h['step']]
        q.setdefault('see', []).append([h['hole'], h['beside_x'], h['beside_y'], h['mm'], round(h['z'] - LEVEL, 3)])
        q['first'] = h['step'] == p.holes[0]['step']
    for k, h in p.at_hole.items():
        out[k]['hole'] = h
    for k, turns in sorted(p.turns.items()):
        n += 1
        nut = W[k + 1]['what'] == 'follows the nut'
        clamp = turns == 1
        nm, pitch = (
            (('nut_Nm', 'M8_mm') if p.nut == 10 else ('small_nut_Nm', 'M6_mm'))
            if nut
            else ('clamp_Nm', 'M3_mm') if clamp else NM[W[k]['station'], turns]
        )
        at = k + 1 if nut else k - 1  # the order that does the turning stands at the row that goes down or along
        assert nut or W[at]['what'] in ('follows the screw', 'bit into the clamp screw', 'bit through the window'), W[at]['what']  # fmt: skip
        out[at] |= dict(nr=n, turns=turns, nm=nm, pitch=pitch)
    return dict(out)


def sign(p):
    """Changes with every move, hole and nest."""
    t = json.dumps([[r[k] for k in ('station', 'what', 'to', 'act', 'piece', 'by')] for r in p.rows] + [[r['piece'], r['bodies']] for r in p.sizes] + p.holes + p.ways)  # fmt: skip
    return hashlib.sha256(t.encode()).hexdigest()[:12]


def shapes():
    """Changes with every body and axis of the cell. A tray that was played on older shapes counts as not played."""
    t = b''.join((HOME / 'data' / n).read_bytes().replace(b'\r', b'') for n in ('shapes.csv', 'axes.csv'))
    return hashlib.sha256(t).hexdigest()[:12]


def width(p):
    """Mistakes in a layout that no played move would show: load over the edge of its tray, or higher than a tray may be."""
    bad = []
    for r in p.sizes:
        if r['piece'] in ('tray', 'tray beside'):
            continue
        for t in r['bodies'].split('|'):
            k, *v = t.split()
            v = [float(q) for q in v]
            e = v[6] if k == 'rod' else 0.0
            lo, hi = min(v[0], v[3]) - e * (v[0] == v[3]) - XL, max(v[0], v[3]) + e * (v[0] == v[3]) - XL
            if lo < -SIDE - 0.01 or hi > SIDE + 0.01 or max(v[1], v[4]) > END + 0.01 or min(v[1], v[4]) < YS - 0.01:
                bad.append(f'{p.name}: {r["piece"]} stands over the edge of its load')
            if max(v[2], v[5]) + e * (v[2] == v[5]) > TIP - 0.2:
                bad.append(f'{p.name}: {r["piece"]} is higher than a tray may be')
    return sorted(set(bad)) + in_the_way(p)


def solids(text):
    """The boxes round the bodies of a piece: low and high corner."""
    for t in text.split('|'):
        k, *v = t.split()
        v = [float(q) for q in v]
        e = [v[6] * (v[i] == v[i + 3]) if k == 'rod' else 0.0 for i in range(3)]
        yield [min(v[i], v[i + 3]) - e[i] for i in range(3)], [max(v[i], v[i + 3]) + e[i] for i in range(3)]


def swept(p):
    """The room that the run-in of the control program takes on the tray: (piece, low corner, high corner). It looks for the home mark far beyond the stroke, so only the own end of the axis may stop it there."""
    at = {r['piece']: r['bodies'] for r in p.sizes}
    for piece, stroke, mark, on, end in p.ways:
        B = [*solids(at[piece])]
        back = min(min(lo[1] for lo, _ in B) - end, mark + stroke + pr.SEEKS)
        for lo, hi in B:
            yield piece, [lo[0], lo[1] - back, lo[2]], [hi[0], hi[1] + on, hi[2]]


def in_the_way(p):
    """The axis runs over its whole stroke and further while it lies in the tray. Whatever stands there would be hit, and no move of the cell shows it."""
    bad, at = set(), {r['piece']: [*solids(r['bodies'])] for r in p.sizes}
    for piece, lo, hi in swept(p):
        for n, B in at.items():
            if n not in (piece, 'tray', 'tray beside', 'screw', 'unit') and any(min(min(b[i], hi[i]) - max(a[i], lo[i]) for i in range(3)) > 0.01 for a, b in B):  # fmt: skip
                bad.add(f'{p.name}: the {piece} runs into the {n} when the axis runs in')
        if 'unit' in at and hi[1] > max(b[1] for _, b in at['unit']) - 5 + 0.01:
            bad.add(f'{p.name}: the {piece} runs against the far end of its unit')
        if 'screw' in at and hi[1] - pr.NUT / 2 > max(b[1] for _, b in at['screw']):
            bad.add(f'{p.name}: the {piece} leaves its screw')
        y = min(a[1] for a, _ in at[piece]) - next(w[2] for w in p.ways if w[0] == piece)
        if y - next(w[4] for w in p.ways if w[0] == piece) < 2:
            bad.add(f'{p.name}: the {piece} stands at its end before its home mark comes')
    if any('touches the nut' in r['what'] or 'touches the carriage' in r['what'] for r in p.rows) != bool(p.ways):
        bad.add(f'{p.name}: nobody has said where its run-in goes')
    return sorted(bad)


def asked():
    """What the control program asks of an axis in the tray, against the numbers that these trays were made for."""
    import re

    t = (HOME.parent / 'Control/trays.py').read_text(encoding='utf-8')
    want = [(r"way = r\['stroke'\] \+ ([\d.]+)", pr.SEEKS, 'so far beyond the stroke it looks for the home mark'), (r'(?m)^NEARBY = ([\d.]+)', pr.SLOWS, 'so far before the ball it slows down')]  # fmt: skip
    bad = [f'Control/trays.py says something else than program.py: {why}' for w, v, why in want if [float(q) for q in re.findall(w, t)] != [v]]  # fmt: skip
    if '4 * NEARBY, 2.0' not in t or pr.BEYOND != 4 * pr.SLOWS:
        bad.append('Control/trays.py says something else than program.py: so far it goes on without a ball')
    return bad


def moves(p):
    return [r | dict(step=str(r['step'])) for r in p.rows]


def bare():
    """The cell without the tray that its model shows in the second place: the lists lay down their own trays."""
    import cellclash

    c = cellclash.Cell('Axis')
    c.parts = [
        b for b in c.parts if not b.name.startswith('Tray') or b.name.startswith('Tray ball')
    ]  # the balls belong to the table
    return c


def played(job):
    """Plays one tray in one place: (name, place, what meets, moves beyond an end, positions, how deep the bodies stand in each other that may touch)."""
    import celltouch

    name, template, values, place = job
    p = fetch(place) if template == 'tray' else make(name, template, values, place)
    q = celltouch.Play(bare(), p.name, False, moves(p), [{k: str(v) for k, v in r.items()} for r in p.sizes])  # fmt: skip
    return name, place, [f'{k} ({v})' for k, v in q.hits.items()], sorted(q.beyond), q.poses, q.rules.seen


def all_trays():
    """name -> (template, values, axes), first the shown ones."""
    T, out, on = wanted()
    A = {n: (t, v, []) for n, (t, v) in SHOWN.items()} | {'camera card': ('card', {}, [])}
    for n, q in T.items():
        A[n] = q
    return A, out, on


def table(signs):
    A, out, on = all_trays()
    now = shapes()
    L = [dict(zip(COLUMNS, (f'tray of place {i}', 'tray', '{}', len(fetch(i).rows), 0, 0, 0, '', '', sign(fetch(i))))) for i in (1, 2)]  # fmt: skip
    for n, (t, v, axes) in A.items():
        p = make(n, t, v)
        bad = width(p)
        assert not bad, bad[0]
        nests = sum('nest' in r['piece'] or r['piece'] in HOLDS for r in p.sizes)
        L.append(dict(name=n, template=t, values=json.dumps(v), moves=len(p.rows), pictures=sum(r['what'] == 'camera over the holes' for r in p.rows), holes=len(p.holes), nests=nests, sign=sign(p), set=nests_of(n, t, v)) | {'for': '; '.join(axes)})  # fmt: skip
    for r in L:
        r['places'], r['cell'] = signs.get((r['name'], r['sign']), ''), now
    on = [dict(load=n, tray=name, lane=k, axis=w[0], item=w[1], long=f'{w[2]:g}') for n, (name, who) in enumerate(on, 1) for k, w in enumerate(who, 1)]  # fmt: skip
    return L, out, on


HOLDS = ('camera card', 'straight edge', 'spring clips', 'screw plate', 'screw comb', 'stand of the lock nut')


def text(R, columns):
    import io

    f = io.StringIO()
    w = csv.DictWriter(f, columns, lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return f.getvalue()


def known():
    f = HOME / 'data/trays.csv'
    now = shapes()
    return {(r['name'], r['sign']): r['places'] for r in rows(f) if r.get('cell') == now} if f.exists() else {}


def files(signs):
    L, out, on = table(signs)
    return (
        {
            'trays.csv': text(L, COLUMNS),
            'axes_on_trays.csv': text(out, ['axis', 'item', 'trays', 'lead', 'stroke', 'people']),
            'loads.csv': text(on, ['load', 'tray', 'lane', 'axis', 'item', 'long']),
        },
        L,
        out,
    )


def play(again=False, only=()):
    """only: templates. Without them everything that is new."""
    import celltouch

    signs, bad, poses, rules = {} if again else known(), [], 0, celltouch.Rules('Axis')
    _, L, _ = files(signs)
    todo = [(r['name'], r['template'], json.loads(r['values']), i) for r in L if r['places'] != '1 and 2' and (not only or r['template'] in only) for i in ((1, 2) if r['template'] != 'tray' else (int(r['name'][-1]),))]  # fmt: skip
    good = collections.Counter()
    with ProcessPoolExecutor(3) as pool:
        for name, place, hits, beyond, n, seen in pool.map(played, todo):
            poses += n
            rules.add(seen)
            bad += [f'{name}, place {place}: {t}' for t in hits + beyond]
            good[name] += not hits + beyond
            if hits + beyond:
                print(bad[-1][:300], flush=True)
    for r in L:
        if good[r['name']] == (1 if r['template'] == 'tray' else 2):
            signs[r['name'], r['sign']] = '1 and 2'
    save(files(signs)[0])
    if not only and all(r['places'] != '1 and 2' for r in L):  # only all trays together say what no tray needs
        celltouch.standing(bare(), rules)
        rules.table()
        bad += rules.idle()
        print(*rules.idle(), sep='\n')
    print(
        f'lists.py: {len(todo)} programs played, {poses} positions, {len(bad)} bodies that meet or moves beyond an end'
    )
    return len(bad)


def save(F):
    for n, t in F.items():
        (HOME / 'data' / n).write_text(t, encoding='utf-8', newline='\n')


def stl(folder):
    """Each nest as a solid made of its boxes. The printer takes boxes that overlap."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    A, *_ = all_trays()
    n = 0
    for name, (t, v, _) in A.items():
        for r in make(name, t, v).sizes:
            if 'nest' not in r['piece'] and r['piece'] not in HOLDS:
                continue
            L = [f'solid {r["piece"]}']
            for b in r['bodies'].split('|'):
                x = [float(q) for q in b.split()[1:7]]
                c = [[x[0] - XL, x[3] - XL], [x[1] - YS, x[4] - YS], [x[2] - PALLET, x[5] - PALLET]]
                for k in range(3):
                    i, j = (k + 1) % 3, (k + 2) % 3
                    for e in (0, 1):
                        q = [(0, 0), (1, 0), (1, 1), (0, 1)] if e else [(0, 0), (0, 1), (1, 1), (1, 0)]
                        P = []
                        for a, d in q:
                            w = [0.0] * 3
                            w[k], w[i], w[j] = c[k][e], c[i][a], c[j][d]
                            P.append(w)
                        for f in ((0, 1, 2), (0, 2, 3)):
                            L += ['facet normal 0 0 0', 'outer loop', *('vertex ' + ' '.join(f'{z:.3f}' for z in P[m]) for m in f), 'endloop', 'endfacet']  # fmt: skip
            L.append(f'endsolid {r["piece"]}')
            (folder / f'{name}, {r["piece"]}.stl').write_text('\n'.join(L), encoding='utf-8')
            n += 1
    print(f'lists.py: {n} nests written')


def stranger(dice):
    """An axis that nobody chose: sizes as a designer would draw them."""
    kind = dice.choice(('rail and screw', 'rail and screw', 'KK60 lead 5', 'rail and rack'))
    long = dice.randint(60, 380)
    line = dict(axis=f'X{dice.randint(1, 999)}', item='drive', unit=kind, rail_mm=str(long), rail=dice.choice(('MGN9C', 'MGN9H', 'MGN12C', 'MGN12H')), motor='CS-42', arrangement='motor folded beside it', pieces='', lead='5', stroke=str(long - 40))  # fmt: skip
    if kind.startswith('KK'):
        line.update(rail='', arrangement=dice.choice(('motor folded beside it', 'motor on the end')))
    elif 'rack' in kind:
        line['pieces'] = f'rack: a: 10x12x{long - 13}.5 @ 0 0 0'
    else:
        b, on = dice.choice((28, 31, 40)), long + dice.randint(20, 40)
        line['its screw'] = dict(long=on + pr.STICKS, out=pr.STICKS, thread='M8x1' if b == 40 else 'M6x0.75')
        line['stroke'] = str(max(on - 60, 5))
        line['pieces'] = f'screw: a: {b}x{b}x{on} @ 0 0 0 | cover: a: 28x40x{round(b / 2 + 20 + dice.uniform(38, 48), 1)} @ 0 0 0'  # fmt: skip
    return line


def camera_says(p, lies):
    """What the camera does not find on tray p, when the holes lie as on tray `lies`: [(step, words)], and the step of the first screw that is turned. The pictures are drawn and searched by Control/holes.py."""
    import holes
    import numpy as np

    out, rng = [], np.random.default_rng(3)
    first = min(p.turns)
    for step, q in sorted(orders(p).items()):
        if 'see' not in q:
            continue
        x, y = next((h['x'] - h['beside_x'], h['y'] - h['beside_y']) for h in p.holes if h['step'] == step)
        real = [[n, h['x'] - x, h['y'] - y, h['mm'], h['z'] - LEVEL] for n, h in enumerate(lies.holes) if abs(h['x'] - x) < VIEW[0] / 2 and abs(h['y'] - y) < VIEW[1] / 2]  # fmt: skip
        got = holes.find(holes.draw(holes.CAL, real, rng=rng), holes.CAL, q['see'])
        out += [(step, f'hole {n}: {w}') for n, w in got.items() if isinstance(w, str)]
    return out, first


def alike(a, b):
    """Two rails MGN9 that the camera cannot tell from each other: as many holes, and the first one within what a rail may lie beside its place."""
    n, at = zip(*((int((v - 10) // 20) + 1, (v - int((v - 10) // 20) * 20) / 2) for v in (a, b)))
    return n[0] == n[1] and abs(at[0] - at[1]) <= FAR


def test():
    """Faults in made trays: each has to be found. Then ten axes that nobody chose."""
    import celltouch

    A, *_ = all_trays()
    c = bare()

    def found(p):
        try:
            q = celltouch.Play(c, p.name, False, moves(p), [{k: str(v) for k, v in r.items()} for r in p.sizes])
        except (KeyError, StopIteration) as e:
            return [str(e)]
        return width(p) + list(q.hits) + sorted(q.beyond)

    def tray(name, place=1, **more):
        t, v, _ = A.get(name) or (*SHOWN[name], [])
        return make(name, t, v | more, place) if not more else make(name + ' changed', t, v | more, place)

    row = lambda p, what, n=0: [r for r in p.rows if r['what'] == what][n]  # noqa: E731

    def change(p, f):
        f(p)
        return p

    def shift(p, what, axis, by, n=0):
        r = row(p, what, n)
        r['to'] = ';'.join(f'{k}={float(v) + by * (k == axis):g}' for k, v in (t.split('=') for t in r['to'].split(';')))  # fmt: skip

    def grow(p, piece, i, by):
        r = next(r for r in p.sizes if r['piece'] == piece)
        L = r['bodies'].split('|')
        w = L[0].split()
        w[i] = f'{float(w[i]) + by:g}'
        r['bodies'] = '|'.join([' '.join(w), *L[1:]])

    F = [
        ('the driver goes down beside its hole', lambda: change(tray('rail 472 mm'), lambda p: shift(p, 'follows the screw', 'Upright', -9))),
        ('the jaws come down on the rail', lambda: change(tray('rail 472 mm'), lambda p: shift(p, 'jaws beside the rail', 'Gripper', -8))),
        ('a neighbour that is too high', lambda: change(tray('rail 472 mm'), lambda p: grow(p, 'other axis in the tray', 6, 30))),
        ('the gripper over the tray beside', lambda: change(tray('screw drive 368 mm'), lambda p: shift(p, 'over the bearing pair', 'X', -60))),
        ('a nest over the edge of the tray', lambda: change(tray('rack 459 mm'), lambda p: grow(p, 'screw plate', 4, 40))),
        ('a tray in the second place that forgets the way of the table', lambda: change(tray('own unit 370 mm', 2), lambda p: shift(p, 'over the next screw', 'X', 310))),
        ('the socket is pushed 4 mm further, and the end of the shaft meets its bottom', lambda: change(tray('screw drive 368 mm'), lambda p: shift(p, 'follows the nut', 'Y', 4))),
        ('the lying driver goes 5 mm too far into the head of a screw', lambda: change(tray('screw drive 368 mm'), lambda p: shift(p, 'bit into the screw', 'Y', 5))),
        ('a table that goes too far', lambda: change(tray('rail 472 mm', 2), lambda p: shift(p, 'over the next screw', 'X', -40))),
        ('the hook comes before the shutter is open', lambda: change(fetch(1), lambda p: p.rows.remove(row(p, 'shutter opens')))),
        ('a rail with a carriage that is wider than its nest', lambda: tray('rail 472 mm', wide=30.0)),
    ]  # fmt: skip
    miss = [n for n, f in F if not found(f())]
    try:  # a hole that no picture has shown
        p = tray('rail 472 mm')
        p.holes.pop(3)
        p.go('over the hole', 'rail', 'Upright', p.holes[2]['x'], p.holes[2]['y'] + 20)
        miss.append('a hole that no picture has shown')
    except AssertionError:
        pass
    # the camera has to notice these before the first screw is turned
    lane = lambda *longs: make('rails', 'rail_lanes', dict(longs=[float(v) for v in longs]))  # noqa: E731
    drive_ = tray('drive in line 426 mm, block 40')

    def moved(by):
        q = tray('drive in line 426 mm, block 40')
        q.holes[-1] = q.holes[-1] | dict(y=q.holes[-1]['y'] + by)
        return q

    C = [
        ('the list names two rails the wrong way round', lane(472, 104, 346), lane(104, 472, 346), True),
        ('a rail in the wrong lane', lane(472, 104, 0), lane(472, 0, 104), True),
        ('a rail that is 20 mm shorter than the list says', lane(472, 472, 472), lane(472, 452, 472), True),
        ('a coupling whose screw stands 2 mm beside the middle of the window', drive_, moved(2.0), False),
        ('a coupling that is turned, so its screw does not look up', drive_, moved(200.0), False),
    ]
    for name, p, q, before in C:
        said, first = camera_says(p, q)
        if not said or before and min(s for s, _ in said) > first:
            miss.append(name)
    miss += [f'the camera does not find a sound tray: {camera_says(p, p)[0][:1]}' for p in (C[0][1], drive_) if camera_says(p, p)[0]]  # fmt: skip
    # the run-in

    def blocked(name, f):
        p = tray(name)
        f(p)
        return width(p)

    wall = [pr.box(XL + 30, XL + 34, 500, 504, PALLET, 2470)]
    was = pr.SLOWS
    pr.SLOWS = 2.0
    W = [
        ('a wall in the way of the nut holder', blocked('screw drive 368 mm', lambda p: p.lay('nest of a stranger', wall, 0.1))),
        ('a wall in the way of a carriage', blocked('linear unit 300 mm', lambda p: p.lay('nest of a stranger', [pr.box(XL + 50, XL + 60, 480, 484, PALLET, 2484)], 0.1))),
        ('an axis whose stroke is longer than its screw', blocked('drive in line 426 mm, block 40', lambda p: p.ways.__setitem__(0, (*p.ways[0][:3], p.ways[0][3] + 60, p.ways[0][4])))),
        ('a home mark behind the end of the axis', blocked('linear unit 300 mm', lambda p: p.ways.__setitem__(0, (*p.ways[0][:2], 40.0, *p.ways[0][3:])))),
        ('a drive that says nothing about its run-in', blocked('screw drive 368 mm', lambda p: p.ways.clear())),
        ('a control program that slows down at another place', asked()),
    ]  # fmt: skip
    pr.SLOWS = was
    miss += [n for n, found_ in W if not found_]
    one = sign(tray('rail 472 mm'))
    if sign(change(tray('rail 472 mm'), lambda p: shift(p, 'follows the screw', 'Upright', 0.1, 7))) == one:
        miss.append('a move that was changed after the tray was played')
    tray('rack 459 mm')  # one screw, and then the same tray again
    bad = [] if sign(tray('rail 472 mm')) == one else ['a tray changes with the tray that was made before it']
    more = 2 + len(C) + len(W)
    n, dice, made, refused = 0, random.Random(12), [], 0
    while n < 10:
        r = stranger(dice)
        T, out, _ = wanted([((r['axis'], r['item']), r)])
        if not T:
            refused += 1
            continue
        n += 1
        made += [(name, t, v, place) for name, (t, v, _) in T.items() for place in (1, 2)]
    with ProcessPoolExecutor(3) as pool:
        bad += [f'{name}, place {place}: {t}' for name, place, hits, beyond, *_ in pool.map(played, made) for t in hits + beyond]  # fmt: skip
    for name, t, v, _ in made[::2]:
        bad += width(make(name, t, v))
    print(*(miss + bad), sep='\n')
    print(f'lists.py: {len(F) + more - len(miss)} of {len(F) + more} planted faults found. {n} axes that nobody chose, {len(made) // 2} trays, {refused} refused with a reason, {len(bad)} faults')  # fmt: skip
    return len(miss) + len(bad)


def main():
    if '--test' in sys.argv:
        return test()
    if '--play' in sys.argv:
        return play('--again' in sys.argv, [a for a in sys.argv[1:] if a[0] != '-'])
    if '--stl' in sys.argv:
        return stl(sys.argv[sys.argv.index('--stl') + 1])
    F, L, out = files(known())
    if '--check' in sys.argv:
        old = [n for n, t in F.items() if not (HOME / 'data' / n).exists() or (HOME / 'data' / n).read_text(encoding='utf-8') != t]  # fmt: skip
        raw = [r['name'] for r in L if r['places'] != '1 and 2']
        print(
            'lists.py: old files:', ', '.join(old) or 'none', '| trays that were not played:', ', '.join(raw) or 'none'
        )
        print(*asked(), sep='\n', end='')
        return bool(old or raw or asked())
    save(F)
    n = collections.Counter('all' if not r['people'] else 'part' if r['trays'] else 'none' for r in out)
    print(f'lists.py: {len(L) - 2} kinds of trays with {sum(r["moves"] for r in L)} moves. Of {len(out)} axes the cell does {n["all"]} as far as planned, {n["part"]} in part, {n["none"]} not at all')  # fmt: skip


if __name__ == '__main__':
    sys.exit(main())
