"""Where every device of the four cells sits: in the cabinet that the cell has, or in the fourth big cabinet beside the line, the cells cabinet.

Breakers, contactors, 24 V supplies and the safety circuit go into the cells cabinet: only there they stand together behind a door with a key. The rest goes into the cabinet of the cell, row by row, as long as there is room. What finds no room goes to the cells cabinet as well.
"""

import csv
import functools
import pathlib
import re

import cellsets
from cabinets import DEEP, FAN_M3H, PLATE, ROOM_C, SIZE, limit

MARGIN = 15  # mm between the wall of a cell cabinet and its plate. Assumption
WALL = 10  # mm lost in depth for sheet, plate and door
SIDE = 30  # mm for the duct at the side
DUCT = 40  # height of a duct under a row
# width, height, depth, free above, free below, W of loss, source
SIZES = SIZE | {
    'clamps of the feed': (72, 85, 70, 5, 5, 0, 'five terminals of 10 mm2 with their end stops'),
    'DC breaker 1P': (18, 86, 78, 5, 5, 2, 'one pole in the plus wire, Chint data sheet of the NB1-63'),
    'NDR-120': (40, 125.2, 113.5, 40, 20, None, 'Mean Well data sheet'),
    'NDR-240': (63, 125.2, 113.5, 40, 20, None, 'Mean Well data sheet'),
    'UHP-500-48': (81, 233, 31, 10, 10, None, 'Mean Well brochure, upright'),
    'UHP-500-48 lying': (233, 81, 31, 15, 15, None, 'the same on its side'),
    'UHP-1000-48': (115, 240, 41, 10, 10, None, 'Mean Well catalogue, upright'),
    'UHP-1500-48': (140, 310, 41, 10, 10, None, 'the larger one of two sources, 310 x 115 and 290 x 140, upright'),
    'D4': (39, 160, 135, 10, 10, None, 'electronics/D4/README.md, upright on an angle'),
    'D4 flat': (120, 160, 30, 10, 10, None, 'electronics/D4/README.md, flat on spacers'),
    'ODrive Pro': (70, 100, 45, 15, 15, None, 'assumption, with its heat sink'),
    'ODrive S1': (70, 80, 40, 15, 15, None, 'assumption, with its heat sink'),
    'small drive': (76, 118, 35, 5, 5, 3, 'assumption'),
    'current source': (
        25,
        60,
        40,
        5,
        5,
        2,
        'a module of 22 x 13 mm with wires, glued on a foot for the rail. Foot: assumption',
    ),
    'LC1D09BD': (45, 77, 95, 10, 10, 5.4, 'Schneider data sheet'),
    'AF09': (45, 86, 77, 10, 10, 2, 'ABB data sheet'),
    'electronic relay': (45, 100, 90, 20, 20, 9, 'assumption, with its heat sink'),
    'module': (71, 91, 60, 5, 5, 2, 'assumption, as DIO8 module'),
    'limit resistor': (
        12,
        30,
        15,
        10,
        10,
        2.3,
        'cement resistor of 22 x 10 x 9 mm on a foot for the rail. Foot: assumption',
    ),
    'coil diode': (12, 30, 15, 5, 5, 0, 'a diode of 9 x 5 mm with wires, on a foot for the rail. Foot: assumption'),
    'input board': (
        160,
        30,
        120,
        5,
        5,
        1,
        'electronics/C1, flat on spacers of 12 mm, its parts up to 14 mm high. The rail of the terminals is on the wall above it',
    ),
    'temperature controller': (48, 48, 90, 5, 5, 2, 'usual size'),
    'relay board 4': (75, 90, 60, 5, 5, 2, 'assumption'),
    'converter': (32, 125, 102, 20, 20, 1, 'usual size of a 60 W converter'),
    'brake resistor': (50, 100, 30, 40, 15, None, 'assumption'),
    'USB hub 4 ports': (90, 40, 15, 10, 10, 1, 'assumption, held by a cable tie'),
    'USB network adapter': (70, 25, 16, 10, 10, 1, 'assumption, held by a cable tie'),
    'fuse terminal': (8.2, 62, 57, 5, 5, 0.3, 'usual size of a terminal for a blade fuse'),
    'fuse terminal 230 V': (
        8.2,
        62,
        73,
        5,
        5,
        0.3,
        'Phoenix Contact UT 4-HESI (5X20): 6.2 wide in a shop, the rest assumed',
    ),
    'bus terminal': (12, 60, 45, 5, 5, 0, 'usual size'),
}


def kind_of(d):
    """Which line of SIZES a device takes. None: it does not sit on a plate."""
    i, n = d['item'], d['name']
    if d['kind'] == 'supply':
        if 'converter' in n:
            return 'converter'
        return d['part_number'] if d['part_number'].startswith('UHP') else d['part_number'].rsplit('-', 1)[0]
    if d['kind'] == 'drive':
        if d['part']:
            return None  # the drawings have it beside its motor
        return 'current source' if i.startswith('current source') else 'small drive' if n.endswith(' drive') else i
    if d['kind'] == 'module':
        return {'IB': 'input board', 'TC1': 'temperature controller', 'BUS': 'bus terminal', 'USB': None}.get(i, 'module')  # fmt: skip
    if n in ('KB', 'KM'):  # brakes, and the motors M36 with a board of their own
        return 'relay board 4' if d['item'].endswith('4 relays') else 'relay board 16'
    if n.startswith('Heater contactor'):
        return 'AF09'
    if n.endswith('heater relay'):
        return 'electronic relay'
    if n.endswith('brake resistor'):
        return 'brake resistor'
    if n == 'Wire limit resistor':
        return 'limit resistor'
    if n.endswith((' diode', ' arrester')):
        return 'coil diode'
    return None


class Shelves:
    """Rows from the top, each with a duct below. A thing goes into the first row with room."""

    def __init__(s, name, width, height, depth, keep=0, duct=DUCT):
        s.name, s.width, s.height, s.depth, s.keep, s.duct = name, width, height, depth, keep, duct
        s.y, s.rows, s.items = height, [], []
        s.side = SIDE if height > 200 else SIDE / 2  # a small box has no ducts

    def put(s, name, kind, gap=5):
        w, h, d, up, down = SIZES[kind][:5]
        if d > s.depth:
            if kind == 'D4':
                return s.put(name, 'D4 flat', gap)
            return False
        need = h + up + down
        gap = 0 if kind in ('breaker 1P+N', 'residual current breaker', 'terminal', 'mains terminal') else gap
        row = next((r for r in s.rows if need <= r['high'] and r['x'] + w <= s.width - s.side), None)
        if not row:
            if w > s.width - 2 * s.side or s.y - need < s.keep:
                return s.above(name, kind)
            row = dict(x=s.side, top=s.y, high=need)
            s.rows.append(row)
            s.y -= need + s.duct
        s.items.append(dict(cabinet=s.name, device=name, kind=kind, x=round(row['x'], 1), y=round(row['top'] - row['high'] + down, 1), width=w, height=h, depth=d))  # fmt: skip
        row['x'] += w + gap
        return True

    def above(s, name, kind, wires=20):
        """The last way: over a low thing that stands beside a tall one in the same row. wires: mm for the wires between the two."""
        w, h, d, up, down = SIZES[kind][:5]
        for i in s.items:
            row = next((r for r in s.rows if r['top'] - r['high'] <= i['y'] < r['top']), None)
            x, y = i['x'], i['y'] + i['height'] + max(wires, down)
            if not row or y + h + up > row['top'] or x + w > s.width - s.side:
                continue
            if any(
                x < j['x'] + j['width'] + 5 and j['x'] < x + w + 5 and y < j['y'] + j['height'] and j['y'] < y + h + up
                for j in s.items
            ):
                continue
            s.items.append(dict(cabinet=s.name, device=name, kind=kind, x=x, y=round(y, 1), width=w, height=h, depth=d))
            return True
        return False

    def terminals(s, names):
        """Terminals and fuse terminals, [(name, kind)], on rows of 70 mm at the bottom. Returns how many found no room."""
        x, y = s.side, s.keep - 66
        if not s.keep and s.rows:  # small box: on its wall above a board that lies flat, or beside the boards
            high = SIZES['terminal'][1]
            low = next((i for i in s.items if i['y'] + i['height'] + 15 + high <= s.height), None)
            x, y = (low['x'], low['y'] + low['height'] + 15) if low else (s.rows[-1]['x'], 10)
        for i, (n, kind) in enumerate(names):
            w, h, d = SIZES[kind][:3]
            if x + w > s.width - s.side:
                x, y = s.side, y - 70
            if y < 0:
                return len(names) - i
            s.items.append(dict(cabinet=s.name, device=n, kind=kind, x=round(x, 1), y=y, width=w, height=h, depth=d))
            x += w
        return 0


def plate(cell):
    n = next((n for n in ('Cell cabinet', 'Cabinet', 'Control box') if n in cell.box), None)
    if not n:
        return None  # all its devices stand in the cabinet of its set
    (lo, hi), own = cell.box[n], 0
    if n == 'Cabinet' and (
        lid := cell.box.get('Cabinet lid')
    ):  # our own one: its lid closes it like the door of a bought one
        lo, hi = [min(p) for p in zip(lo, lid[0])], [max(p) for p in zip(hi, lid[1])]
        own = 1  # its plate stands 1 mm further in than the one of a bought cabinet
    a, b, c = (hi[i] - lo[i] for i in range(3))
    m = MARGIN if c > 200 else 5  # a small box: the boards stand on its floor
    return n, max(a, b) - 2 * m, c - 2 * m, min(a, b) - WALL - own


def big(set_=cellsets.CELLS):
    return Shelves(set_.cabinet, PLATE[0], PLATE[1], DEEP, keep=3 * 70)


def arrange(cells, front, set_=cellsets.CELLS):
    """front: {cell: part beside its buttons}. Returns {cell: {device: 'cabinet' or CF or point}} and the shelves by name. CF is the cabinet of the set."""
    CF, big_ = set_.cabinet, big(set_)
    # flat things go to the two side walls, which are 300 mm deep, as in the power cabinet
    walls = [Shelves(f'{CF}, {x} wall', 250, PLATE[1], 100, duct=25) for x in ('left', 'right')]
    out, shelves = {}, {CF: big_} | {s.name: s for s in walls}

    def cf(n, k):
        flat = SIZES[k][2] <= 60 and not k.startswith(('fuse', 'terminal'))
        ways = [k, k + ' lying'] if k + ' lying' in SIZES else [k]
        return any(s.put(n, w) for w in ways for s in ([*walls, big_] if flat else [big_, *walls]))

    big_.put('XP', 'clamps of the feed' if set_.line else 'breaker 1P+N')
    big_.put('FB00', 'breaker 1P+N')
    big_.put('R0', 'residual current breaker')
    for n, c in zip(set_.numbers, cells):
        big_.put(f'FB{n}0', 'breaker 1P+N')
        big_.put(f'R{n}', 'residual current breaker')
        k = sum(d['kind'] == 'supply' and float(d['volts']) == 230 or 'servo' in d['item'] and d['kind'] == 'drive' for d in cells[c].devices)  # fmt: skip
        for i in range(k):
            big_.put(f'FB{n}{i + 1}', 'breaker 1P+N')
        if 'Laser source' in {d['name'] for d in cells[c].devices}:
            big_.put('FB50', 'breaker 1P+N')
            big_.put('R5', 'residual current breaker')
    for n, c in zip(set_.numbers, cells):
        laser = 'Laser source' in {d['name'] for d in cells[c].devices}
        for i in (1, 2, 3, 4) if laser else (1, 2):
            big_.put(f'K{n}{i}', 'LC1D09BD')
    for m, _ in set_.modules:
        big_.put(m, 'MOSAIC M1S')
    for n, c in zip(set_.numbers, cells):
        laser = 'Laser source' in {d['name'] for d in cells[c].devices}
        for i in (5,) if laser else (3, 4, 5):
            big_.put(f'K{n}{i}', 'relay 4 changeover')
    big_.put('G0', 'NDR-240')
    if set_.host == set_.cabinet:
        cf(set_.computer, 'small computer')
        cf('G12', 'converter')
        if set_.line:
            cf('H4', 'USB hub 4 ports')
            cf('N4', 'USB network adapter')
        cf('A20', 'RS485 port 8 lines')
    for c, cell in cells.items():
        box, own = plate(cell), None
        if box:
            name, w, h, deep = box
            own = Shelves(f'{c}: {name}', w, h, deep, keep=70 if h > 200 else 0)
            shelves[own.name] = own
        here = 'cabinet' if own else CF
        at = {}
        far = [d['name'] for d in cell.devices if d['item'] == 'CAN' and set_.host != set_.cabinet]
        at |= dict.fromkeys(
            far, 'host'
        )  # 5 m is the most for USB, so the adapter lies beside the computer and the CAN cable goes to the drives
        things = [(d['name'], kind_of(d)) for d in cell.devices if d['name'] not in far]
        if any(d['kind'] == 'heater' for d in cell.devices):
            things += [('Q1', 'DC breaker 1P'), ('Q2', 'DC breaker 1P')]
        mains = lambda k: k and (k.startswith('NDR') or k == 'AF09')
        # first the drives and the 48 V supplies: their cables are the thick ones
        order = lambda t: (0 if t[1] in ('CL57E-4A', 'D4', 'A6-EC servo drive') else 1 if t[1].startswith(('UHP', 'ODrive')) else 2, -SIZES[t[1]][1] - SIZES[t[1]][3])  # fmt: skip
        for n, k in sorted((t for t in things if t[1]), key=order):
            if not own or mains(k) or not own.put(n, k):
                if not cf(f'{c} {n}', k):
                    raise SystemExit(f'{c}: no room for {n} ({k}) in the {CF}')
                at[n] = CF
            else:
                at[n] = 'cabinet'
        for d in cell.devices:
            n = d['name']
            if n in at:
                continue
            near = d['near']
            if near == 'control' or d['kind'] == 'module':
                at[n] = here
                continue
            if near == 'front':
                near = front[c]
            if near == CF:  # beside the residual current breakers, Control/air.csv
                at[n] = CF
                continue
            p = (cell.place(d['part']) if d['part'] else None) or cell.place(near)
            if p is None:
                raise SystemExit(f'{c}: "{n}" stands near "{near}", and data/shapes.csv has no such part')
            at[n] = p
        for f in ('F1', 'F2', 'F3'):  # fuse terminals stand on the rows of the terminals
            at[f] = 'cabinet' if own and h > 200 else CF
        at['F4'] = CF  # 230 V: beside its breaker, before the cable
        lo, hi = (min(b[0][i] for b in cell.box.values()) for i in range(3)), (max(b[1][i] for b in cell.box.values()) for i in range(3))  # fmt: skip
        lo, hi = tuple(lo), tuple(hi)
        at |= {'cell frame': tuple(lo), 'cell frame 2': (hi[0], hi[1], lo[2]), 'PE': here, 'PEC': CF}
        out[c] = at
    return out, shelves


@functools.cache
def air_table():
    p = pathlib.Path(__file__).resolve().parents[1] / 'Motors/inputs/cabinet_air.csv'
    return {r['cabinet']: r for r in csv.DictReader(open(p, encoding='utf-8'))}


def air(cabinet):
    """(own fan, how many, own exhaust filter, how many) of a cabinet, from the one table that every list takes them from. None: nobody has decided yet, as in the second line."""
    r = air_table().get(cabinet)
    return r and (r['fan'], int(r['fans']), r['filter'], int(r['filters']))


def openings(cabinet):
    """Openings in the door, lid or end wall of a small cabinet: [(own part, x and y of the middle, width, height)], mm from its lower left corner, seen from outside."""
    import ownheads

    r = air_table().get(cabinet) or {}
    out = []
    for k in ('fan', 'filter'):
        if r.get(f'{k}_x') and ' ' not in r[f'{k}_x']:
            own = r[k] or r['fan']
            out.append(
                (
                    own,
                    float(r[f'{k}_x']),
                    float(r[f'{k}_y']),
                    *(
                        ownheads.CHANNEL['fan' if k == 'fan' else 'outlet']
                        if own == 'M36D'
                        else ownheads.GRILLE[own]['sheet']
                    ),
                )
            )
    return out


FLOW = {'M36D': 47}  # m3/h of a fan that gives less than FAN_M3H with half the dust in its mats, src/ownduty.py
OWN_FAN, OWN_FILTER = 'own fan {}', 'own exhaust filter {}'  # their names in inputs/cell_prices.csv


def heat(loss, shelf, fans):
    """Air inside at full work: loss in W, outer walls 5.5 W/m2K, fans of FAN_M3H or FLOW."""
    b, h, t = shelf.width / 1000 + 0.05, shelf.height / 1000 + 0.05, max(shelf.depth / 1000, 0.1)
    wall = 5.5 * (b * h + 2 * h * t + b * t)
    one = FLOW.get((air(shelf.name) or [''])[0], FAN_M3H)
    way = fans * one * 0.34  # Wh/m3K
    return dict(cabinet=shelf.name, loss_W=round(loss), walls_W_K=round(wall, 1), fans=fans, air_m3_h=fans * one, inside_C=round(ROOM_C + loss / (wall + way), 1), limit_C=limit({i['kind'] for i in shelf.items}))  # fmt: skip
