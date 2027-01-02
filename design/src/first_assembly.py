"""One list in one order for each machine of the first line and for the frame: FirstLine/Assembly/<place>.csv. It says what to pick up, where it goes, with which screws, tool, torque and glue, how heavy
it is, and which drawing shows it. The order of the screws is the order of Machines/<machine>/brackets.csv. first_shape.py plays the build with the bodies of the machine: every key gets to its screw,
every part gets to its place. Parts without a screw go on as early as they stand in no key's way.

python src/first_assembly.py [place ...]   writes the lists, and for each machine a PDF with its bodies as they come in (--no-pictures: only the lists)
python src/first_assembly.py --check       compares the lists on disk with their sources, without the bodies (quick). --play does it with the bodies
python src/first_assembly.py --test        plants faults: each one has to be noticed
"""

import collections as C
import csv
import functools
import io
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
import turnedends
import joinparts
import hoods
import vacuum

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'FirstLine/Assembly'
COLS = 'step,group,do,part,item,pieces,onto,with_parts,comes_from,screws,screw_pieces,screw_rows,side,tool,torque_Nm,thread_lock,glue,belt,kg,lift,drawing,page,minutes,note'.split(',')  # fmt: skip
BUILD = (
    'step',
    'do',
    'part',
    'onto',
    'screws',
    'torque_Nm',
    'driver',
    'at',
    'note',
)  # brackets.csv has to have them. The new form has also a column tool
TOGETHER = 'put the drive together'
PAIR = ('fix the first rail', 'run the travel', 'tighten the second rail', 'shim', 'glue')
BENCH = (
    'glue on the bench',
    'join on the bench',
    'glue in the machine',
    'join in the machine',
    'screw on the bench',
    'clamp on the bench',
)
SCREW = ('screw on', 'screws of the machine parts')
NOW = 'put together now'  # two parts without a screw between them, at this place of the order and not earlier
KNOWN = {*PAIR, *BENCH, *SCREW, TOGETHER, NOW}
DOWEL = 'drill, ream and press in the dowels'
PUT = 'put it in as one piece'
WORD = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6}
WAY = {('x', 1): 'from the left (towards +x)', ('x', -1): 'from the right (towards -x)', ('y', 1): 'from the front (towards +y)', ('y', -1): 'from the back (towards -y)', ('z', 1): 'from below', ('z', -1): 'from above'}  # fmt: skip
KEY = {'cap': {1.6: 1.5, 2: 1.5, 2.5: 2, 3: 2.5, 4: 3, 5: 4, 6: 5, 8: 6, 10: 8, 12: 10}, 'flat': {2: 1.3, 2.5: 1.5, 3: 2, 4: 2.5, 5: 3, 6: 4, 8: 5, 10: 6}, 'grub': {3: 1.5, 4: 2, 5: 2.5, 6: 3, 8: 4}}  # fmt: skip
HEAD = {
    'counterbore': 'cap',
    'on the surface': 'cap',
    'vendor flange': 'cap',
    'countersunk': 'flat',
    'pan head': 'flat',
}
WORK = {  # joints of a machine that somebody has to make although they have no screw. The other types only touch
    'bond': 'glue', 'press spigot': 'press in', 'probe seat': 'press in', 'shaft fit': 'push onto the shaft', 'ball bearing': 'press in', 'threaded stud': 'screw in by its own thread',
    'threaded body': 'screw in by its own thread', 'soldered': 'solder', 'stretch fit': 'stretch over', 'clamp bar': 'clamp',
}  # fmt: skip
EPOXY = 'toughened epoxy (3M DP420). Leave it overnight before it carries'
RETAIN = 'retaining compound for shafts. Leave it 24 h before it turns'
MID, LOW = '243 (medium)', '222 (low)'
STEEL = {  # drive parts in the order in which they go together on the bench
    r: i for i, r in enumerate(('rail bar', 'rail', 'carriage', 'linear unit', 'fixed block', 'screw bearing', 'ball screw and nut', 'nut', 'free block', 'free screw bearing', 'shaft bearing', 'line shaft', 'motor plate', 'centring ring', 'bearing sleeve', 'pulley bearing', 'pulley shaft', 'coupling housing', 'gearbox', 'gearhead ring', 'reducing bush', 'motor', 'second brake', 'whole actuator', 'control board', 'coupling', 'rack', 'pinion', 'idler bearing', 'idler pulley', 'pulley', 'belt', 'belt clamp', 'small part', 'belt cover'))
}  # fmt: skip
INSIDE = {
    'ball screw and nut',
    'belt',
    'belt cover',
    'coupling',
    'carriage',
}  # these go in last if the drive is put together in the machine
NODE = {'rail bar': 'rail', 'motor plate': 'motor', 'belt cover': 'cover', 'pulley shaft': 'motor', 'bearing sleeve': 'motor', 'coupling housing': 'motor', 'centring ring': 'motor', 'reducing bush': 'motor', 'gearhead ring': 'motor', 'gearbox': 'motor', 'ball screw and nut': 'screw line', 'linear unit': 'unit', 'line shaft': 'pulley block'}  # fmt: skip
RHO = (
    ('PETG', 1.27),
    ('PA12', 1.01),
    ('POM', 1.41),
    ('acrylic', 1.19),
    ('AW-', 2.70),
    ('alumin', 2.70),
    ('EPDM', 0.6),
    ('G10', 1.85),
    ('bronze', 8.8),
    ('polyurethane', 1.2),
)
STRAND = 50  # N in each run of a belt S3M 10 mm: the force that fixings.py calculates the brackets with
OVERRIDE = {}  # tables of the made-up machine of --test


class Fault(SystemExit):
    pass


@functools.lru_cache(maxsize=None)
def _read(path):
    p = H / path
    if not p.exists():
        return None
    return list(csv.DictReader(io.StringIO(p.read_text(encoding='utf-8-sig'))))


def table(path, *cols, optional=False):
    T = OVERRIDE[path] if path in OVERRIDE else _read(path)
    if T is None:
        if optional:
            return []
        raise Fault(f'{path} is missing')
    if T:
        no = [c for c in cols if c not in T[0]]
        if no:
            raise Fault(f"{path} has no column {', '.join(no)}. It has {', '.join(T[0])}")
    return T


def of(path, m, *cols, key='machine', **k):
    return [r for r in table(path, key, *cols, **k) if r[key] == m]


def num(x):
    return float(x) if x not in ('', None) else 0.0


def size(t):
    v = re.search(r'\bM(\d+(?:\.\d+)?)', t)
    return float(v[1]) if v else 0.0


def screws(t):
    """'4 x M3x12 with washers 1 mm, 1 x M5x16' -> [(4, 'M3x12 with washers 1 mm'), (1, 'M5x16')]"""
    out = []
    for q in re.split(r',\s+(?=\d+ x )', t) if t else ():
        v = re.fullmatch(r'(\d+) x (M\d.*)', q.strip())
        if not v:
            raise Fault(f'cannot read the screws "{t}"')
        out.append((int(v[1]), v[2]))
    return out


@functools.lru_cache(maxsize=None)
def limit():
    """The torque of a thread in steel is the most that any screw may get."""
    t = (H / 'src/release.py').read_text(encoding='utf-8')
    return {
        float(k): float(v)
        for k, v in re.findall(r'([\d.]+): ([\d.]+)', re.search(r'^TORQUE = \{(.*?)\}', t, re.M | re.S)[1])
    }


def rail_torque(r):
    """What the maker of the rails allows on steel for the screws of this row, or None. It counts only while the order asks for screws of class 12.9."""
    k = r['screws'].split(' x ')[-1]
    if r['screw_rows'] != 'rails and nuts' or not r['note'].startswith('rail onto its bar'):
        return None
    rule = next(
        (
            q
            for q in table('inputs/buy_as.csv', 'group', 'match', 'specification')
            if q['group'] == 'material' and re.fullmatch(q['match'], f'ISO 4762 {k}')
        ),
        None,
    )
    if not rule or 'class 12.9 only' not in rule['specification']:
        return None
    return max((v[3] for v in joinparts.RAIL.values() if v[1] == k), default=None)


def tool(M, torque, head='cap', hand=''):
    """Key size and the tool that gives the torque. hand: what brackets.csv says about the room for the tool."""
    key = KEY[head].get(M)
    if key is None:
        raise Fault(f'no key size for M{M:g} {head}')
    if 'hand key' in hand:
        more = re.search(r'for (\d+ of \d+)', hand)
        return f"hex key {key:g} mm by hand" + (
            f' for {more[1]}, torque screwdriver for the rest' if more else ', no room for a torque tool'
        )
    kind = (
        'torque wrench'
        if M >= 6 or torque > 7.9
        else (
            'torque screwdriver 0.05 to 0.6 Nm'
            if torque < 0.3
            else 'torque screwdriver 0.3 to 1.2 Nm' if torque <= 1.2 else 'torque screwdriver 1.1 to 7.9 Nm'
        )
    )
    return f'{kind}, hex bit {key:g} mm'


def lift(kg):
    return 'crane' if kg > 30 else 'two people or crane' if kg > 16 else ''


def time(kg, n, M, do):
    """The minutes of release.py: to place a part, and for each screw."""
    place = 0 if not kg else 1 if kg < 5 else 3 if kg < 20 else 10
    extra = 4 if do.startswith(('glue', 'press', 'solder')) else 0
    return round(place + n * 0.35 * (1.5 if 0 < M < 3 else 1) + extra + (2 if not n and not extra else 0), 1)


# ---------------------------------------------------------------- drawings


def fastened(m):
    """Names that brackets.csv screws on. A part called loose in parts.csv whose screws stand in the order of the build is not laid in at the end."""
    return {
        n for r in table(f'Machines/{m}/brackets.csv', optional=True) if r['screws'] for n in (r['part'], r['onto'])
    }


@functools.lru_cache(maxsize=None)
def pages(pdf):
    """Part -> page of a drawing file that data/sheets.csv does not have."""
    import fitz

    out = {}
    m = pathlib.Path(pdf).parts[-2]
    for n, p in enumerate(fitz.open(H / pdf), 1):
        t = p.get_text()
        if pdf.endswith('light_drawings.pdf'):
            v = re.search(r'Part numbers: ((?:\d+\s+)+)', t)
            q = v[1].split() if v else []
            k = re.match(r'L\d+  (.+): (\d+) off', t)
            if k and int(k[2]) > len(q):  # the sheet cuts a long row of numbers off. The name says the rest
                q.pop()
                if k[1] in out:
                    raise Fault(f'{pdf}: two sheets of {k[1]} do not show all their numbers')
                out[k[1]] = n
            for i in q:
                out.setdefault(f'Frame_{i.zfill(3)}', n)
        elif pdf.endswith('weldments.pdf'):
            v = re.search(r'^(\S+) (\w{3}) .*, welded$', t, re.M)
            if v:
                out.setdefault(f'{v[1]}_{v[2]}', n)
        elif pdf.startswith('../electronics'):
            v = re.search(r'^([TGI]\d+), (tray)?', t, re.M)  # one tray for all places, or a holder for its own place
            if v:
                out.setdefault(f"{pathlib.Path(pdf).parts[2]}-{v[2] or v[1]}", n)
        elif pdf == 'Programs/jigs.pdf':
            v = re.search(r'^(J\d+) drill jig$', t, re.M)
            if v:
                out.setdefault(f'Jigs_{v[1]}', n)
        else:
            v = re.search(r'^(.+?) / (\w+)  (.*)$', t, re.M)
            if v:
                same = re.search(r'^Also for items ((?:[\w]+ ?|\n(?=[\d ]+$))+)', t, re.M)
                for q in [v[2]] + (re.findall(r'\b\w\d\d\b', same[1]) if same else []):
                    out.setdefault(f'{m}_{q}', n)
    return out


@functools.lru_cache(maxsize=None)
def sheet_index():
    out = {}
    for r in table('data/sheets.csv', 'part', 'file', 'page'):
        out[r['part'], r['file']] = int(r['page'])
        v = re.match(r'([JH]\d+)_', r['part'])
        if v:
            out[v[1], r['file']] = int(r['page'])
    return out


def drawing(r):
    """(file, page) of a row of FirstLine/Making/parts.csv. Printed holders have no sheet: the shape is the drawing."""
    part, f = r['part'], r['drawing']
    if not f.endswith('.pdf'):
        return f, ''
    page = sheet_index().get((part, f)) or pages(f).get(re.sub(r'-tray-\w+$', '-tray', part))
    if not page and r['place'] == 'frame':
        name = next(q['name'] for q in table('Frame/parts.csv', 'no', 'name') if q['no'] == part[6:])
        page = pages(f).get(name)
        if name == 'Floor slab':
            return 'Papers/Floor_plan.md', ''  # the floor of the hall is there already
    if (
        not page
        and f == 'Holders/holders.pdf'
        and 'printed' in r['material'] + r.get('cut', '')
        or not page
        and re.match(r'H\d+$', part)
    ):
        return 'Holders/shapes.json', part
    return f, str(page or '')


# ---------------------------------------------------------------- everything that belongs to one machine


class Thing(dict):
    """name, item (Making part or part number), n, kg, file, page, made, node (body that carries it or ''), group, role, note"""

    __getattr__ = dict.__getitem__


def density(t):
    return next((v for k, v in RHO if k in t), 7.85)


def drives(m):
    """(axis, item) of every drive with its parts of Parts/mechanics.csv."""
    D = C.defaultdict(list)
    for r in of(
        'Parts/mechanics.csv', m, 'axis', 'item', 'role', 'part_number', 'quantity', 'made_here', 'detail', 'note'
    ):
        D[r['axis'], r['item']].append(r)
    return D


def own_drive(no, axis=''):
    """The own part that takes the place of a bought motor, actuator or gripper: 'A15', '' for the control board that nobody needs then, or None when it stays bought. Motors/inputs/replaces.csv"""
    R = [r for r in table('Motors/inputs/replaces.csv', 'made', 'kind', 'price_line', 'note', 'first_line') if r['first_line'] != 'buy']  # fmt: skip
    if no == 'LAC':
        return ''
    if no == '24 V worm gearmotor':
        no = 'RM-ASMO-05Y'  # the same motor under another name, see fit.py
    if no.startswith('Actuonix L12'):
        if 'L12-50-50' in no:
            return None  # Motors/inputs/still_bought.csv
        strong = {w.strip(',.()') for r in R if r['made'] == 'A15L' for w in r['note'].split() if '/' in w}
        return 'A15L' if axis in strong else 'A15'
    return next(
        (r['made'] for r in R if r['price_line'] == no and r['kind'].startswith(('CS-', 'gripper', 'gear motor'))),
        None,
    )


def gone():
    """{part number: what stays in its place} of the bought parts that the first line leaves out: planning/swaps.csv."""
    return {r['name']: r['new_part'] for r in table('../planning/swaps.csv', 'state', 'list', 'name', 'new_part') if r['state'] == 'planned' and r['list'] == 'line' and r['new_part'].startswith('left out')}  # fmt: skip


def elsewhere(r):
    """A row of Parts/mechanics.csv whose pieces stand in the list of a unit: counting them here too would fit them twice."""
    return not num(r['quantity']) and 'counted in the list there' in r['note']


@functools.lru_cache(maxsize=None)
def flanged(m):
    """Axes whose own linear unit has the motor on its end, so that our own flange holds it."""
    return {r['axis'] for r in of('FirstLine/Making/own_units.csv', m, 'axis', 'motor', key='place') if r['motor'] == 'on the end'}  # fmt: skip


@functools.lru_cache(maxsize=None)
def screw_numbers():
    """{(axis, drive): number of its ball screw in Stages/ball_screws.pdf}."""
    out = {}
    for r in table('Stages/ball_screws.csv', 'no', 'used_for'):
        for t in r['used_for'].split('; '):
            out[tuple(t.split(' ', 1))] = r['no']
    return out


def homes(m):
    """{group: row of inputs/unit_places.csv} for the units and drives whose place no list tells."""
    return {r['unit']: r for r in table('inputs/unit_places.csv', 'machine', 'unit', 'onto', 'body', 'note') if r['machine'] == m}  # fmt: skip


OWN_NUT = 'for our own nut, Stages/own_nuts.pdf'
ORDERED = {'HTD5M 25 mm PU steel': 'HTD5M-25'}  # name in the calculation: name on the order
CUT_OFF = {
    ('C-Board-production/X1', 'X guide motor'),
    ('N10/Z6', 'guided lift-1'),
}  # a bracket stands beside the motor: Linear/src/cell.py


@functools.lru_cache(maxsize=None)
def flange_page():
    return next(r['page'] for r in table('Linear/build/holes.csv', 'part', 'page') if r['part'] == 'Motor flange')


BOARD = {  # part of a machine: folder of Boards/ with the data of its circuit board
    'receiver card': 'A-Lead-comb-receiver',
    'Passive reference bank': 'C-Passive-reference-bank',
    'Reader': 'S-Utility-reader',
    'golden bridge': 'C-Forge-golden-bridge',
    'Spring connector': 'C-Offline-spring-connector',
    'interposer': 'C-Receiver-interposer',
    'Contact board 0': 'C-Receiver-contact-0',
    'Contact board 1': 'C-Receiver-contact-1',
}
SPACE = 'Leadshine 42CME06, or'  # what purchased.csv says of a body of the space plan that stands for a whole drive


def planned(m):
    """{body: its axis} of the space plan whose work a drive or a unit of the same axis does. Nobody buys or fits them."""
    drive = drives(m)
    inside = {i for f in ('units', 'feeds') for u in json_table(f'Units/{f}.json') if u['machine'] == m for i in u['replaces']}  # fmt: skip
    names = {i for _, i in drive} | {re.sub(r'(?<=\D)-?\d+$', '', i) for _, i in drive} | inside
    names |= {r['item'] for r in of('Parts/choice.csv', m, 'item', 'part_number') if r['part_number']}
    return {r['name']: r['role'].removeprefix('axis ') for r in table(f'Machines/{m}/purchased.csv', 'name', 'role', 'vendor_part', optional=True) if r['vendor_part'].startswith(SPACE) and r['name'] not in names}  # fmt: skip


def bare(axis):
    return re.sub(r'(?<=\d)[a-z]$', '', axis)


def often(m):
    """How many of these machines the first line has. The lists of what to make count all of them, an assembly list is for one."""
    return next(
        (
            int(r['count'])
            for r in table('FirstLine/Making/machines.csv', 'place', 'count')
            if r['place'] == m and m != 'frame'
        ),
        1,
    )


def each(m, r):
    n, rest = divmod(int(r['pieces']), often(m))
    if rest:
        raise Fault(f"{m}: {r['pieces']} pieces of {r['part']} for {often(m)} machines")
    return n


def M_(m):
    return [r['part'] for r in table('FirstLine/Making/parts.csv', 'part', 'place') if r['place'] == m]


def one_part(m):
    """{number: number of the part that is made} for the brackets that are milled together with another one. Such a bracket has no size in Stages/adapters.csv, it is only a place on the other one."""
    R = {r['no']: r for r in of('Stages/adapters.csv', m, 'no', 'size', 'solid') if r['no']}
    out = {}
    for n, r in R.items():
        if r['size']:
            continue
        v = re.search(r'one part with (J\d+)', r['solid'])
        if not v or v[1] not in R or not R[v[1]]['size']:
            raise Fault(
                f"{m}: bracket {n} of Stages/adapters.csv has no size, and \"{r['solid']}\" names no part that is made"
            )
        out[n] = v[1]
    return out


def things(m, X=None):
    """Everything that a person holds in the hand to build machine m. X: undo.model, to name the body of each part."""
    out = []
    left = C.Counter()
    M = {}
    for r in table('FirstLine/Making/parts.csv', 'part', 'place', 'pieces', 'material', 'drawing'):
        if r['place'] == m:
            M[r['part']] = r
            left[r['part']] += each(m, r)
    bodies = {b[0] for b in X.B} if X else set()

    def add(name, item, n, kg=0.0, made='', node='', group='', role='', note='', file='', page=''):
        if made:
            if made not in M:
                return  # waits, or is not made for the first line
            file, page = drawing(M[made])
            left[made] -= n
        out.append(
            Thing(
                name=name,
                item=made or item,
                n=n,
                kg=kg,
                made=bool(made),
                node=node if node in bodies else '',
                group=group,
                role=role,
                note=note,
                file=file,
                page=page,
            )
        )

    drive = drives(m)
    known = {i for _, i in drive} | {re.sub(r'(?<=\D)-?\d+$', '', i) for _, i in drive}
    choice = {r['item']: r for r in of('Parts/choice.csv', m, 'item', 'part_number', 'quantity')}
    bought = {
        r['item']: r
        for r in table(f'Machines/{m}/purchased.csv', 'item', 'name', 'vendor_part', 'maker', optional=True)
    }
    ours = {
        r['item']: r
        for r in of('../planning/first_sensors.csv', m, 'item', 'kind', 'first_line', key='place')
        if r['first_line'] == 'ours'
    }
    holder = {r['item']: r['no'] for r in of('Holders/holders.csv', m, 'no', 'item')}
    out_, home = gone(), homes(m)
    drawn = {
        b for r in home.values() for b in r['body'].split('; ')
    }  # bodies that a unit is, see inputs/unit_places.csv
    units = [dict(e, source=f) for f in ('units', 'feeds') for e in json_table(f'Units/{f}.json') if e['machine'] == m]
    inside = {i: u['name'] for u in units for i in u['replaces']}
    first = {}
    screwed = fastened(m)
    for r in table(f'Machines/{m}/parts.csv', 'no', 'name', 'ids', 'make', 'kg', 'role'):
        node = 'p' + (r['ids'].split() or ['?'])[0]
        first[r['name']] = node
        if r['make'] == 'MAKE':
            add(
                r['name'],
                '',
                left[f"{m}_{r['no']}"] or 1,
                num(r['kg']),
                f"{m}_{r['no']}",
                node,
                'loose' if 'loose' in r['role'] and r['name'] not in screwed else '',
                r['role'],
            )
        elif r['make'] == 'BUY':
            p, c = bought.get(r['no'], {}), choice.get(r['name'], {})
            if (
                p.get('vendor_part') == 'MADE HERE'
                or (r['name'] in known or r['name'] in inside)
                and not c.get('part_number')
            ):
                continue  # its parts stand below, with the unit or the drive
            if r['name'] in ours:
                add(
                    r['name'],
                    f"own head {ours[r['name']]['kind']}",
                    1,
                    num(r['kg']),
                    '',
                    node,
                    '',
                    r['role'],
                    file=f"../electronics/{ours[r['name']]['kind']}/README.md",
                )
            else:
                work = p.get('vendor_part') == 'WORK PIECE' and node not in bodies
                no = c.get('part_number') or p.get('vendor_part', '')
                if no.startswith(SPACE) or r['name'] in drawn:
                    continue  # planned() and inputs/unit_places.csv say what does its work
                if no in out_:
                    hold = holder.get(r['name'], '')
                    hold = hold if hold in M else ''
                    add(r['name'], '', 0, num(r['kg']) if hold else 0.0, '', node, '', r['role'] if hold else 'left out', f'only its holder {hold}, which stays empty: {no} is {out_[no]}' if hold else f'nothing is fitted here: {no} is {out_[no]}')  # fmt: skip
                    continue
                if no == 'Boards/' or no.startswith('Boards/'):
                    no, board = f"circuit board {BOARD[r['name']]}", True
                else:
                    board = False
                mk = own_drive(no)
                add(
                    r['name'],
                    f'own {mk}' if mk else no,
                    int(num(c.get('quantity')) or 1),
                    num(r['kg']),
                    '',
                    node,
                    'loose' if work else '',
                    r['role'],
                    file=f'Motors/made/{mk}.pdf' if mk else 'Boards/boards.pdf' if board else '',
                )
    with_ = one_part(m)
    for r in of('Stages/adapters.csv', m, 'no', 'item', 'to', 'volume_cm3', 'material', 'role'):
        made = next((p for p in M if p == r['no'] or p.startswith(r['no'] + '_')), '')
        if made and r['no'] not in with_:
            all_ = [r] + [q for q in of('Stages/adapters.csv', m) if with_.get(q['no']) == r['no']]
            add(
                f"bracket {r['no']} ({r['role']} of {r['item']})",
                '',
                left[made],
                sum(num(q['volume_cm3']) for q in all_) * density(r['material']) / 1000,
                made,
                r['no'],
                '',
                'bracket',
                f"one part with the places {' and '.join(q['no'] for q in all_[1:])}" if all_[1:] else '',
            )
    own = {}
    for r in of(
        'FirstLine/Making/own_units.csv', m, 'axis', 'kind', 'size', 'long_mm', 'screw', 'drawing', 'motor', key='place'
    ):
        own.setdefault((r['axis'], r['kind']), r)
        own[r['axis'], r['kind'], r['screw']] = r
    for r in table('Stages/stageparts.csv', 'name', 'axis', 'item', 'role', 'kg', 'note'):
        if r['name'] in M:
            role = 'rail bar' if r['role'] == 'rail' else r['role']
            note = r['note']
            if role == 'nut' and (r['axis'], 'ground screw') in own:
                note = note.replace('thread pattern of the flange to be taken from the first nut', OWN_NUT)
            add(
                f"{role} of {r['item']}",
                '',
                left[r['name']],
                num(r['kg']),
                r['name'],
                f"{NODE.get(role, role)} of {r['item']}",
                f"drive {r['item']}",
                role,
                note,
            )
    for (axis, item), R in sorted(drive.items()):
        for r in R:
            if r['made_here'] or r['part_number'].startswith(('inside the purchased', 'see order')) or elsewhere(r):
                continue
            role, no, note, file, page = r['role'], ORDERED.get(r['part_number'], r['part_number']), r['detail'], '', ''
            mk = own_drive(no, axis)
            if mk == '':
                continue
            if mk:
                no, file, note = f'own {mk}', f'Motors/made/{mk}.pdf', 'from the motor cell, with its board inside'
            u = own.get((axis, {'linear unit': 'linear unit', 'ball screw and nut': 'ground screw'}.get(role, '')))
            if u and role == 'ball screw and nut':
                u = own.get((axis, 'ground screw', screw_numbers().get((axis, item))))
            if u:
                no = (
                    f"own unit {u['size']}, {u['long_mm']} mm"
                    if role == 'linear unit'
                    else f"own screw {u['screw']}, {u['size']}, {u['long_mm']} mm"
                )
                file = u['drawing']
                note = 'made in the cells'
            if role == 'ball screw and nut' and u is None and (axis, item) in screw_numbers():
                no, file = f'ball screw {screw_numbers()[axis, item]} with its nut', 'Stages/ball_screws.pdf'
            if role == 'motor plate' and axis in flanged(m):
                no, file, page = 'own motor flange', 'Linear/build/drawings.pdf', flange_page()
                less = (axis, item) in CUT_OFF
                note = f"8 mm aluminium{', cut off 20.5 mm from the middle beside the bracket' if less else ''}. First onto the motor, heads under the face, then with its ring into the block of the unit. The key reaches the screws of the coupling through the slot in the block"  # fmt: skip
                for size_, n, onto in (('M3x8', 4, 'motor'), ('M4x16', 2 if less else 4, 'block of the unit')):
                    add(f'screw of the motor flange of {item}', f'screw ISO 4762 {size_}, for our own units', n, role='small part', group=f'drive {item}', note=f'flange onto the {onto}')  # fmt: skip
            add(
                f'{role} of {item}' + (f': {no}' if role == 'small part' else ''),
                no,
                int(num(r['quantity']) or 1),
                0.0,
                '',
                f'{NODE.get(role, role)} of {item}',
                f'drive {item}',
                role,
                note,
                file,
                page,
            )
    weigh = {
        r['name']: r
        for f in ('units', 'feeds')
        for r in of(f'Units/{f}.csv', m, 'name', 'material', 'volume_cm3', 'number')
    }
    for r in of('FirstLine/Electrical/drives.csv', m, 'axis', 'motor_label', 'motor', 'kit', 'brake'):
        item = r['motor_label'].split(' ', 1)[1]
        u = inside.get(item)
        node = next((f'motor of {i}' for a, i in drive if i == item), '')
        mk = own_drive(r['kit'])
        add(
            f'motor of {item}',
            f'own {mk}' if mk else f"{r['motor']} ({r['kit']})",
            1,
            0.0,
            '',
            node,
            f'drive {item}' if node or not u else f'unit {u}',
            'motor',
            ', '.join(
                filter(
                    None, ('with brake' if r['brake'] == 'yes' else '', f"in the place of a {r['kit']}" if mk else '')
                )
            ),
            f'Motors/made/{mk}.pdf' if mk else 'Motors/README.md',
        )
    for u in units:
        for p in u['boxes']:
            made = f"{u['source']}_{u['name']}_{p['name']}".replace('units_', 'units_', 1)
            if p['buy'] or made not in M:
                continue
            w = weigh.get(made, {})
            add(
                f"{p['name'].replace('_', ' ')}",
                '',
                left[made],
                num(w.get('volume_cm3')) * density(w.get('material', '')) / 1000,
                made,
                f"{u['name']} {p['name']}",
                f"unit {u['name']}",
                'piece',
            )
        for k, n in u['small'].items():
            mk = own_drive(k)
            add(k, f'own {mk}' if mk else k, int(n), 0.0, '', '', f"unit {u['name']}", 'small', file=f'Motors/made/{mk}.pdf' if mk else '')  # fmt: skip
    for f in ('Slides/slides.csv', 'Slides/own.csv'):
        for r in of(f, m, 'name', 'item', 'material', 'volume_cm3', 'note'):
            if r['name'] in M:
                short = r['name'].split(r['item'].replace(' ', '_') + '_')[-1].replace('_', ' ')
                add(
                    f"{short} of {r['item']}",
                    '',
                    left[r['name']],
                    num(r['volume_cm3']) * density(r['material']) / 1000,
                    r['name'],
                    first.get(r['item'], ''),
                    f"drive {r['item']}",
                    'slide',
                    r['note'],
                )
    for r in of('Slides/small_by_machine.csv', m, 'part', 'quantity'):
        add(r['part'], r['part'], int(num(r['quantity'])), 0.0, '', '', 'small parts of the actuators', 'small')
    sensor = {r['no']: r for r in of('Holders/holders.csv', m, 'no', 'item', 'fixing', 'volume_cm3', 'material')}
    for p in sorted(M):
        if p in sensor:
            r = sensor[p]
            add(
                f"holder {p} of {r['item']}",
                '',
                left[p],
                num(r['volume_cm3']) * density(r['material']) / 1000,
                p,
                first.get(r['item'], ''),
                'sensors',
                'holder',
                r['fixing'],
            )
        elif re.match(r'[TGI]1-', p):
            add(
                f"{'tray' if '-tray-' in p else 'holder'} {p}",
                '',
                left[p],
                0.05,
                p,
                '',
                'sensors',
                'holder',
                'own sensor head, see its README',
            )
        elif p.startswith('Jigs_'):
            add(f'jig {p[5:]}', '', left[p], 0.0, p, '', 'loose', 'jig', 'stays with the machine, not fastened')
    lost = {k: v for k, v in left.items() if v}
    if lost:
        raise Fault(f'{m}: these pieces of FirstLine/Making/parts.csv have no place in the assembly: {lost}')
    return out


def json_table(path):
    return OVERRIDE[path] if path in OVERRIDE else _json(path)


@functools.lru_cache(maxsize=None)
def _json(path):
    return json.loads((H / path).read_text(encoding='utf-8'))


# ---------------------------------------------------------------- the rows of brackets.csv


def bracket_screws(m, live):
    """The screws of fixings.csv for this machine that do not stand in screws.csv as well. A screw of a bracket on the holes of a drawn part may stand in both: it is one screw."""
    A = [r for r in live if r.get('replaced')]
    out, used = [], set()
    for q in of('Stages/fixings.csv', m, 'clear_part', 'thread_part', 'M', 'length', 'along', 'x', 'y', 'z'):
        for i, r in enumerate(A):
            if i in used or r['replaced'] not in (q['clear_part'], q['thread_part']):
                continue
            if r['axis'] != q['along'] or num(r['M']) != num(q['M']):
                continue
            off = {k: abs(num(q[k]) - num(r[k])) for k in 'xyz'}
            if off.pop(r['axis']) < 25 and max(off.values()) < 0.3:
                used.add(i)
                break
        else:
            out.append(q)
    return out


def build_rows(m, X=None):
    """The rows of brackets.csv, each with: n (its number), list [(pieces, screw, M, torque, head)]. The old form has no screws of the machine parts: they come from screws.csv then."""
    path = f'Machines/{m}/brackets.csv'
    J = table(
        f'Machines/{m}/joints.csv',
        'key',
        'a',
        'b',
        'part_a',
        'part_b',
        'name_a',
        'name_b',
        'type',
        'screw',
        'n',
        'dowels',
        'clamp_N',
    )
    S = table(
        f'Machines/{m}/screws.csv',
        'joint',
        'head_part',
        'thread_part',
        'x',
        'y',
        'z',
        'axis',
        'driver_side',
        'M',
        'L',
        'style',
    )
    marked = bool(S) and 'replaced' in S[0]
    to = {r['no']: r['to'] for r in of('Stages/adapters.csv', m, 'no', 'to', 'joint')}
    unsure = 0
    if marked:
        dead = lambda r: r['replaced'] == 'yes'
        J = [dict(j) for j in J]
        for (
            j
        ) in (
            J
        ):  # a bracket that uses the holes of the drawn part: its screws are real, and the bracket is the other part now
            v = j['replaced']
            if v in ('', 'yes'):
                continue
            if to.get(v) not in (j['name_a'], j['name_b']):
                raise Fault(
                    f"Machines/{m}/joints.csv: joint {j['key']} belongs to \"{v}\". That is no bracket of Stages/adapters.csv on {j['name_a']} or {j['name_b']}"
                )
            j['name_a' if to[v] == j['name_b'] else 'name_b'] = v
    else:
        import bodies

        ghost = bodies.replaced().get(m, set())
        dead = lambda r: bool(
            ghost & {r.get('head_part'), r.get('thread_part')} or ghost & {r.get('part_a'), r.get('part_b')}
        )
        unsure = sum(
            r['joint'] == 'planned holes' for r in of('Stages/adapters.csv', m, 'joint')
        )  # brackets on the holes of a drawn part: the old lists do not tell which screws are theirs
    J = [j for j in J if not dead(j)]
    live = [s for s in S if not dead(s)]
    key = {j['key']: j for j in J}
    pair = C.defaultdict(list)
    for s in live:
        j = key.get(s['joint'])
        if j is None:
            j = next((k for k in J if {k['part_a'], k['part_b']} == {s['head_part'], s['thread_part']}), None)
        if j is None:
            raise Fault(f"{m}: screw of joint {s['joint']} is alive, its joint is not")
        pair[frozenset((j['name_a'], j['name_b']))].append((s, j))
    head = {}
    for k, v in pair.items():
        for s, _ in v:
            head[k, float(s['M']), num(s['L'])] = HEAD.get(s['style'], 'cap')
    T = table(path, *BUILD, optional=True)
    new = bool(T) and 'tool' in T[0]
    if not T:
        import undo

        T = [
            dict(dict.fromkeys(BUILD, ''), step=str(i + 1), do='screws of the machine parts', part=j[0], onto=j[1])
            for i, j in enumerate(j for r in reversed(undo.machine(m)[5]) for j in r if j[0] != 'later')
        ]
    out, filled, given = [], set(), C.Counter()
    fixed = C.Counter(frozenset((r['clear_part'], r['thread_part'])) for r in bracket_screws(m, live))
    loose = {r['name'] for r in table(f'Machines/{m}/parts.csv', 'name', 'role') if 'loose' in r['role']}
    for r in T:
        r = dict(r)
        if r['do'] not in KNOWN:
            raise Fault(
                f"{path} step {r['step']}: I do not know what to do with \"{r['do']}\". Known: {', '.join(sorted(KNOWN))}"
            )
        r['n'] = int(r['step'])
        r['tool'] = r.get('tool', '')
        k = frozenset((r['part'], r['onto']))
        r['list'] = []
        if r['do'] in SCREW and r['screws']:
            q = screws(r['screws'])
            t = [float(x) for x in r['torque_Nm'].split(' / ')] if r['torque_Nm'] else []
            Ms = list(dict.fromkeys(size(x) for _, x in q))
            if not t:
                raise Fault(f"{path} step {r['step']}: no torque")
            if len(t) not in (1, len(Ms), len(q)):
                raise Fault(f"{path} step {r['step']}: {len(t)} torques for {len(q)} kinds of screws")
            for i, (n, x) in enumerate(q):
                M = size(x)
                v = t[0] if len(t) == 1 else t[i] if len(t) == len(q) else t[Ms.index(M)]
                L = float(re.search(r'x(\d+(?:\.\d+)?)', x)[1])
                r['list'].append((n, x, M, v, 'flat' if 'countersunk' in x else head.get((k, M, L), 'cap')))
        elif r['do'] in SCREW:
            if new:
                raise Fault(f"{path} step {r['step']}: {r['part']} onto {r['onto']} has no screws")
            if k in filled or k not in pair:
                raise Fault(f"{path} step {r['step']}: {r['part']} onto {r['onto']} has no screws in screws.csv")
            r.update(from_screws(pair[k]), note='')
            filled.add(k)
        # dowels: joints.csv has those of the drawn parts, the note of the row has those of the brackets
        r['dowels'] = pins(j for j in J if frozenset((j['name_a'], j['name_b'])) == k) if r['do'] in SCREW else []
        n, note = told(r['note'], f"{path} step {r['step']}")
        if n and r['dowels'] and n != r['dowels']:
            raise Fault(f"{path} step {r['step']}: the note has the dowels {n}, joints.csv has {r['dowels']}")
        r['dowels'] = r['dowels'] or n
        if r['do'] in SCREW:
            r['note'] = note
        if r['do'] in SCREW:
            given[k] += sum(q[0] for q in r['list'])
        if r['do'] == TOGETHER and (r['onto'] or r['screws']):
            raise Fault(f"{path} step {r['step']}: a drive that is put together has no screws and nothing to go onto")
        out.append(r)
    late = {}  # a pair with several rows gets its dowels once, after the last one
    for r in out:
        if r['dowels']:
            k = frozenset((r['part'], r['onto']))
            if k in late:
                late[k]['dowels'] = []
            late[k] = r
    # screws of tools and test pieces: nobody needs an order for them, they go together on the bench. Any other pair without a row is a gap of brackets.csv
    gaps = []
    for k in sorted(pair, key=sorted):
        lack = len(pair[k]) + fixed[k] - given[k]
        if lack <= 0:
            continue
        a, b = next((j['name_a'], j['name_b']) for _, j in pair[k])
        free = a in loose or b in loose
        gaps += [] if free else [(a, b, lack)]
        if lack != len(pair[k]):
            continue
        step = 1000 + len([r for r in out if r['n'] >= 1000])
        note = (
            'tool or test piece, not in the order of the machine'
            if free
            else 'brackets.csv has no row for these screws'
        )
        out.append(
            dict(
                dict.fromkeys(BUILD, ''),
                step=str(step),
                n=step,
                tool='',
                do='loose' if free else 'gap',
                dowels=pins(j for j in J if frozenset((j['name_a'], j['name_b'])) == k),
                part=a,
                onto=b,
                **from_screws(pair[k]),
                note=note,
            )
        )
    return out, J, live, new, gaps, unsure


def pins(J):
    """[(pieces, size)] of the dowels of these joints: joints.csv says 2x5."""
    return [(int(n), f'{float(d):g} mm') for j in J if j['dowels'] for n, d in [j['dowels'].split('x')]]


def told(note, where):
    """The dowels that a note of brackets.csv asks for as [(pieces, size)], and the note without them."""
    v = re.search(r'[;.,]?\s*\b(?:Then )?(\w+) dowels? (\d+(?:\.\d+)?) mm[^;]*', note, re.I)
    if v:
        out, note = v[1], (note[: v.start()] + note[v.end() :]).strip(' ;')
        size_ = f'{float(v[2]):g} mm'
    elif v := re.search(
        r'\b(\w+) (\d+) mm dowel pins? drilled through both after curing where the face is (\d+) mm', note
    ):
        out, size_ = v[1], f'{v[2]} mm'
        face = re.search(r'Face (\d+)x(\d+) mm', note)
        if not face:
            raise Fault(f'{where}: the dowels depend on the face, and the note has no face')
        if min(int(face[1]), int(face[2])) < int(v[3]):
            return [], note
    elif v := re.search(r'\b(\w+) dowel pins? (\d+) m6 x (\d+)', note):
        out, size_ = v[1], f'{v[2]}x{v[3]}'
    elif re.search('dowel pin|dowels', note):
        raise Fault(f'{where}: cannot read the dowels in "{note}"')
    else:
        return [], note
    n = WORD.get(out.lower()) or (int(out) if out.isdigit() else 0)
    if not n:
        raise Fault(f'{where}: how many dowels are "{out}"?')
    return [(n, size_)], note


def from_screws(v):
    """The screws of one pair of parts out of screws.csv, with the torque for the clamping force of joints.csv."""
    c = C.Counter()
    side = []
    for s, j in v:
        M = float(s['M'])
        c[f"M{s['M']}x{s['L']}", M, float(f"{0.2 * num(j['clamp_N']) * M / 1000:.2g}"), HEAD[s['style']]] += 1
        side.append(WAY[s['axis'], int(s['driver_side'])])
    return dict(list=[(n, x, M, t, h) for (x, M, t, h), n in c.items()], driver=', '.join(dict.fromkeys(side)))


# ---------------------------------------------------------------- the list


def small_torque(M):
    """Nm for the screws of the bought and small parts, which nobody has calculated one by one: the force that fixings.py uses for the brackets, else 60 % of the value for steel."""
    from fixings import GRIP

    M = float(M)
    return float(f'{0.2 * GRIP[M] * M / 1000 if M in GRIP else 0.6 * limit().get(M, 0.05 * M**2.6):.2g}')


def is_screw(t):
    return bool(re.match(r'(screw |set screw |grub screw |shoulder screw |thumb screw )?M\d', t))


def belt(t):
    """What to do with a belt. Only the belts S3M of the drives have a force in the calculation."""
    if t.role != 'belt' and not re.match(r'(flat )?belt ', t.item):
        return ''
    if 'S3M' in t.item:
        v = re.search(r'centre distance ([\d.]+)', t.note)
        press = f'. Pressed with 5 N in the middle it gives {5 * float(v[1]) / 4 / STRAND:.1f} mm' if v else ''
        return f'{STRAND} N in each run{press}'
    return 'tight enough not to skip under the full load by hand: no force is calculated'


def bench(name, T, row):
    """The rows of one group that is put together before it goes into the machine."""
    role = lambda t: STEEL.get(t.role, 90)
    plain = [t for t in T if t.made and t.role in ('rail bar', 'nut') and re.search(r'\d+ threads M\d', t.note)]
    T = sorted(T, key=lambda t: (is_screw(t.item) and not t.made, t.role == 'small', role(t), -t.kg))
    for i, t in enumerate(T):
        k = dict(
            group=name,
            part=t.name,
            item=t.item,
            pieces=t.n,
            kg=t.kg,
            drawing=t.file,
            page=t.page,
            note=t.note,
            onto=T[0].name if i else '',
        )
        if not t.made and is_screw(t.item):
            M = size(t.item)
            grub = t.item.startswith(('set', 'grub'))
            h = 'grub' if grub else 'flat' if 'countersunk' in t.item or '10642' in t.item else 'cap'
            n = float(f'{small_torque(M) * (0.6 if grub else 1):.2g}')  # a grub screw has the smaller key
            k.update(
                do='screw together',
                screws=f"{t.n} x {t.item.removeprefix('screw ')}",
                screw_pieces=t.n,
                screw_rows='small parts',
                torque_Nm=n,
                tool=tool(M, n, h) if M in KEY[h] else f'by hand, M{M:g}',
                thread_lock=MID if grub and M >= 3 else LOW if M < 3 else '',
                onto=name,
            )
            row(**k)
            continue
        b = belt(t)
        do = 'lay down' if not i else 'put the belt on' if b else 'fit'
        g = ''
        if t.role in ('bearing sleeve', 'reducing bush'):
            do, g = 'glue in', RETAIN
        elif 'bearing' in t.role and i:
            do = 'press in'
        row(**dict(k, do=do, glue=g, belt=b))
    for (
        t
    ) in (
        plain
    ):  # the rail on its bar, the flange of the ball nut on its block: joinparts.py puts their screws on the order
        n, M = re.search(r'(\d+) threads (M\d(?:\.\d)?)', t.note).groups()
        v = small_torque(size(M))
        if t.role == 'rail bar':
            n, name, M, v = joinparts.rail(t.note)
            what = 'rail onto its bar, from the middle to both ends. Torque of the rail maker for this bar, with screws of class 12.9'
            if name in joinparts.PACKED:
                what += '. The screws come in the bag of the rail: their heads are flat'
        else:
            short, long = joinparts.NUT[M.removeprefix('M')]
            what = f'flange of the ball nut onto its block. Take {long}. Where it touches the bottom of the thread, take {short}: both are on the order'
            if OWN_NUT in t.note:
                what = f'flange of our own nut onto its block. Take {long}: the flange is 5.5 mm thick'
        row(
            group=name,
            do='screw together',
            part=t.name,
            onto=name,
            screws=f'{n} x {M}',
            screw_pieces=int(n),
            screw_rows='rails and nuts',
            torque_Nm=v,
            tool=tool(size(M), v),
            thread_lock=LOW if size(M) < 3 else '',
            note=what,
        )


def make(m, X=None):
    """(rows, facts) of machine m."""
    import first_shape

    if X is None:
        import undo

        X = undo.model(m)
    T = things(m, X)
    R, J, live, new, gaps, unsure = build_rows(m)
    items = {p['of'][1] for p in X.new.values()}
    apart = [r['part'] for r in R if r['do'] == TOGETHER]
    for a in apart:
        if a not in items:
            raise Fault(f'{m}: brackets.csv puts the drive "{a}" together, but no drive has that name')
    s = first_shape.Shape(m, X, apart, whole=new)
    known = C.Counter()
    for t in T:
        if t.node:
            known[t.node] += t.kg
    for b in X.B:  # a bought part without a weight: half of its box, in steel
        if not known.get(b[0]):
            known[b[0]] += 0
            a, z = [x[2] for x in X.B if x[0] == b[0]], [x[3] for x in X.B if x[0] == b[0]]
            known[b[0]] = sum(
                float((q[0] * q[1] * q[2]) * 7.85e-6 / 2) for q in ([w - v for v, w in zip(c, d)] for c, d in zip(a, z))
            )
    for n, k in known.items():
        s.kg[s.g(n)] = s.kg.get(s.g(n), 0) + k
    spot = lambda name: next(iter(X.nodes(name)), None) if name else None

    bodies = {b[0] for b in X.B}
    # what the bodies are asked: the screws in their order, and the links without a screw
    by = C.defaultdict(list)
    for (a, b, x, y), S in X.J.items():
        by[frozenset((x, y))].append((a, b, S))
    events, seen, blind = [], set(), []
    for r in R:
        if r['do'] == TOGETHER:
            h = s.halves[r['part']]
            events.append((r['n'], [(h[0], x, []) for x in h[1:]]))
        elif r['do'] == NOW:
            a, b = spot(r['part']), spot(r['onto'])
            events.append((r['n'], [(a, b, [])] if a in bodies and b in bodies else []))
        elif r['do'] in SCREW:
            k = frozenset((r['part'], r['onto']))
            link = by.get(k)
            if link is None:
                a, b = spot(r['part']), spot(r['onto'])
                if not a or not b:
                    raise Fault(f"{m}: brackets.csv step {r['n']}: no body for {r['part']} onto {r['onto']}")
                link = [(a, b, [])]
                blind.append(r['n'])
            events.append((r['n'], [] if k in seen else link))
            seen.add(k)
    left = {k for k in by if k not in seen}
    work = []
    for r in R:
        if r['do'] in BENCH:
            g = EPOXY if 'epoxy' in r['note'] or r['do'].startswith('glue') else ''
            work.append(
                dict(
                    a=spot(r['part']),
                    b=spot(r['onto']),
                    part=r['part'],
                    onto=r['onto'],
                    do=r['do'].replace(' on the bench', '').replace(' in the machine', ''),
                    glue=g,
                    note=r['note'],
                    src=f"brackets {r['n']}",
                    early=r['do'].endswith('on the bench'),
                )
            )
    have = {frozenset((w['part'], w['onto'])) for w in work}
    grades = {r['no']: r['grade'] for r in table(f'Machines/{m}/parts.csv', 'no', 'grade')}
    for j in J:
        if j['type'] in WORK and frozenset((j['name_a'], j['name_b'])) not in have:
            held = turnedends.glued(m, j['key'], j['type'], [grades[j[k]] for k in 'ab' if j[k] in grades])
            work.append(
                dict(
                    a='p' + j['part_a'],
                    b='p' + j['part_b'],
                    part=j['name_a'],
                    onto=j['name_b'],
                    do='glue in' if held else WORK[j['type']],
                    glue=EPOXY if j['type'] == 'bond' else turnedends.GLUE if held else '',
                    note=j['fit'],
                    src=f"joint {j['key']}",
                )
            )
    glue = [(a, b, '') for a, b in sorted(X.free)]  # sorted: the list has to come out the same each time
    for w in work:
        w['done'] = False
        w['ok'] = bool(w['a'] and w['b'] and w['a'] in bodies and w['b'] in bodies)
        if w['ok']:
            glue.append((w['a'], w['b'], ''))
            if w.get('early'):  # before the drive of the bracket is put together
                s.bench[frozenset((s.g(w['a']), s.g(w['b'])))] = s.f(w['a']), s.f(w['b'])
    ev, steps, bad, moved = first_shape.settle(s, events, glue)

    rows, when = [], {}
    src = lambda r: f"brackets {r['n']}" if r['n'] < 1000 else f"not in brackets.csv {r['n'] - 1000}"
    move = {n for n, g in zip(s.fine, s.group) if g != 'fixed'}
    of_node = C.defaultdict(list)
    for t in T:
        if t.group == '' and t.node:
            of_node[s.g(t.node)].append(t)
    raw = C.defaultdict(list)
    for b in X.B:
        if b[0] not in raw[s.g(b[0])]:
            raw[s.g(b[0])].append(b[0])
    name = {t.node: t.name for t in T if t.node and t.group == ''}
    for r in table(f'Machines/{m}/parts.csv', 'ids', 'name'):
        for i in r['ids'].split():
            name.setdefault('p' + i, r['name'])
    half = {s.g(h): f"{h.split(' of ')[0]} of drive {a}" for a, v in s.halves.items() for h in v}
    drive_of = lambda n: next(
        (f"drive {n.split(' of ', 1)[1]}" for _ in (0,) if ' of ' in n), f'unit {s.unit(n)}' if s.unit(n) else ''
    )

    with_ = one_part(m)

    def row(**k):
        r = dict.fromkeys(COLS, '')
        r.update({a: b for a, b in k.items() if b is not None})
        for c in ('part', 'onto'):
            if r[c] in with_:
                r[c] = f'{with_[r[c]]} at the place {r[c]}'
        kg = float(r['kg'] or 0)
        n = int(r['screw_pieces'] or 0)
        r['lift'] = lift(kg)
        r['minutes'] = (
            r['minutes']
            if r['minutes'] != ''
            else time(kg if not n or r['do'] == 'screw on' else 0, n, size(r['screws']), r['do'])
        )
        r['kg'] = f'{kg:.2f}' if kg else ''
        r['step'] = len(rows) + 1
        rows.append(r)

    label = (
        lambda g: half.get(g)
        or name.get(next((n for n in raw[g] if n in name), ''), '')
        or drive_of(raw[g][0])
        or raw[g][0]
    )

    # 1 the bench
    for t in [t for t in T if t.group == 'sensors']:
        row(
            group='bench: sensors',
            do='sensor into its holder',
            part=t.name,
            item=t.item,
            pieces=t.n,
            onto=t.name.split(' of ')[-1],
            kg=t.kg,
            drawing=t.file,
            page=t.page,
            note=t.note,
            screw_rows='',
        )
    groups = list(dict.fromkeys(t.group for t in T if t.group not in ('', 'loose', 'sensors')))
    late = C.defaultdict(list)
    for g in sorted(groups, key=lambda g: (not g.startswith('drive'), g)):
        mine = [t for t in T if t.group == g]
        if g[6:] in apart:
            late[g[6:]] = [t for t in mine if t.role in INSIDE or t.item.startswith('nut ') and t.role == 'small part']
            mine = [t for t in mine if t not in late[g[6:]]]
            if mine:
                bench('bench: ' + g, mine, row)
            continue
        if mine:
            bench('bench: ' + g, mine, row)
        if g.startswith(('drive', 'unit')):
            row(
                group='bench: ' + g,
                do=g.split()[0] + ' complete',
                part=g,
                note='move it by hand from end to end: it runs evenly. It goes into the machine as one piece',
                minutes=2,
            )

    # 2 the machine
    up, together = set(), {}
    cell = lambda g: together.setdefault(g, {g})

    def first(g):
        """The rows of a part that is there for the first time without going onto anything."""
        if g in up:
            return
        up.add(g)
        when[g] = len(rows) + 1
        for t in of_node[g]:
            row(
                group='machine',
                do='lay down',
                part=t.name,
                item=t.item,
                pieces=t.n,
                kg=t.kg,
                drawing=t.file,
                page=t.page,
                note=t.note,
            )
        if not of_node[g]:
            row(group='machine', do='take from the bench', part=label(g), kg=round(s.kg.get(g, 0), 2))

    def join(S, y, frm, x):
        """S goes onto y. Returns the fields of its row, or None if S is on already."""
        base = cell(y)
        first(y) if len(base) == 1 else None
        news = [g for g in S if g not in up]
        up.update(news)
        when.update({g: len(rows) + 1 for g in news})
        t = [t for g in news for t in of_node[g]]
        rest = sorted({label(g) for g in S if g != s.g(x)} - {label(s.g(x))})
        f = dict(
            group='machine',
            part=name.get(x, x),
            onto=name.get(y, label(y)),
            with_parts=', '.join(rest),
            comes_from=frm,
            kg=round(sum(s.kg.get(g, 0) for g in S), 2),
        )
        if t:
            f.update(part=t[0].name, item=t[0].item, pieces=t[0].n, drawing=t[0].file, page=t[0].page, note=t[0].note)
        A = set().union(*(cell(g) for g in S)) | cell(y)
        for g in A:
            together[g] = A
        return f, t[1:]

    def extra(t):
        for q in t:
            row(
                group='machine',
                do='with it',
                part=q.name,
                item=q.item,
                pieces=q.n,
                kg=q.kg,
                drawing=q.file,
                page=q.page,
                note=q.note,
            )

    def links():
        """Glued, pressed and soldered joints whose two sides are together now."""
        for w in work:
            if not w['done'] and w['ok'] and s.g(w['b']) in cell(s.g(w['a'])):
                w['done'] = True
                row(
                    group='machine',
                    do=w['do'],
                    part=w['part'],
                    onto=w['onto'],
                    glue=w['glue'],
                    note=w['note'],
                    screw_rows=w['src'],
                )

    row_of = {r['n']: r for r in R}
    order = [n for n, _ in ev]
    alone = [r for r in R if r['do'] in PAIR]
    done = set()
    why = {n: f'{how} step {o} of brackets.csv, or a part would stand in the way' for n, how, o in moved}
    for q in steps:
        if q[0] == 'put':
            _, _, S, y, frm, x = q
            f, t = join(S, y, frm, x)
            w = next(
                (
                    w
                    for w in work
                    if not w['done']
                    and w['ok']
                    and {s.g(w['a']), s.g(w['b'])} <= S | cell(y)
                    and (s.g(w['a']) in S) != (s.g(w['b']) in S)
                ),
                None,
            )
            if w:
                w['done'] = True
                f.update(
                    do=w['do'],
                    glue=w['glue'],
                    screw_rows=w['src'],
                    note='; '.join(v for v in (f.get('note', ''), w['note']) if v),
                )
            row(**dict({'do': 'put in place'}, **f))
            extra(t)
            links()
            continue
        r = row_of[q[1]]
        base = dict(
            group='machine',
            part=r['part'],
            onto=r['onto'],
            side=r['driver'],
            screw_rows=f"brackets {r['n']}",
            note='; '.join(v for v in (r['note'], why.get(r['n'], '')) if v),
        )
        f, more = {}, []
        for i, (S, y, frm, (x, y_)) in enumerate(q[2]):
            f, t = join(S, y, frm, x)
            f['onto'] = name.get(y_, y_)
            more += t
            if i < len(q[2]) - 1 or r['do'] == TOGETHER:
                if r['do'] != TOGETHER:
                    row(**dict(f, do='hold in place'))
        if r['do'] == TOGETHER:
            d = late[r['part']]
            sheet = next((t for t in T if t.group == f"drive {r['part']}" and t.made), None)
            b = next((belt(t) for t in d if belt(t)), '')
            row(
                **dict(
                    base,
                    do=TOGETHER,
                    onto='',
                    with_parts=', '.join(t.name for t in d),
                    belt=b,
                    drawing=sheet.file if sheet else '',
                    page=sheet.page if sheet else '',
                    minutes=10,
                    comes_from=f.get('comes_from', ''),
                    note='; '.join(
                        v
                        for v in ('the carriage goes onto the rail and the screw or the belt goes in', base['note'])
                        if v
                    ),
                )
            )
            bench(f"machine: drive {r['part']}", d, row) if d else None
            row(
                group=f"machine: drive {r['part']}",
                do='drive complete',
                part=f"drive {r['part']}",
                note='move it by hand from end to end: it runs evenly',
                minutes=2,
            )
        elif r['do'] == NOW:
            row(
                **dict(
                    {a: v for a, v in base.items() if a != 'side'},
                    **{a: v for a, v in f.items() if a != 'note'},
                    do=NOW,
                )
            )
            extra(more)
        else:
            moves = any(s.f(n) in move for n in (spot(r['part']), spot(r['onto'])) if n)
            for i, (n, x, M, t, h) in enumerate(r['list']):
                k = dict(
                    base,
                    screws=f'{n} x {x}',
                    screw_pieces=n,
                    torque_Nm=f'{t:g}',
                    tool=tool(M, t, h, r['tool']),
                    thread_lock=LOW if M < 3 else MID if moves else '',
                )
                if f and not i:
                    k.update(
                        {a: v for a, v in f.items() if a != 'note'},
                        do='screw on',
                        note='; '.join(v for v in (f.get('note', ''), base['note']) if v),
                    )
                    k['part'] = f['part']
                else:
                    k['do'] = 'more screws'
                row(**k)
                if not i:
                    extra(more)
        links()
        done.add(r['n'])
        for a in list(alone):
            if all(n in done for n in order if n < a['n']):
                alone.remove(a)
                row(
                    group='machine',
                    do=a['do'],
                    part=a['part'],
                    onto=a['onto'],
                    glue=EPOXY if a['do'] == 'glue' else '',
                    screw_rows=f"brackets {a['n']}",
                    note=a['note'],
                    minutes=15 if a['do'] != 'glue' else 5,
                )
    links()

    # 3 what no screw and no link of the bodies brings in
    tools = {t.name for t in T if t.group == 'loose'}
    for w in work:
        if not w['done'] and not {w['part'], w['onto']} & tools:
            w['done'] = True
            row(
                group='bench: small joints',
                do=w['do'],
                part=w['part'],
                onto=w['onto'],
                glue=w['glue'],
                note=w['note'],
                screw_rows=w['src'],
            )
    said = {(r['part'], r['item']) for r in rows if r['pieces'] != ''}
    air = next(iter(of('inputs/vacuum_lines.csv', m, 'tool', 'ends_at')), None)
    cup = {r['item'] for r in of('Parts/choice.csv', m, 'item', 'how') if r['how'] == 'cup'} if air else ()
    for t in T:
        if t.group == '' and (t.name, t.item) not in said:
            said.add((t.name, t.item))
            if t.name in cup:
                row(
                    group='machine',
                    do='screw in by hand',
                    part=t.name,
                    item=t.item,
                    pieces=t.n,
                    onto=air['tool'],
                    kg=t.kg,
                    drawing='Electrical/vacuum_lines.pdf',
                    note=(
                        'from below through the plate. The hose fitting above is its nut, the sealing washer lies between: turn until the seal touches, then a quarter turn'
                        if 'female' in air['ends_at']
                        else 'from below into the thread of the block: until the seal touches, then a quarter turn'
                    ),
                )
                continue
            row(
                group='machine',
                do='fit after its drawing',
                part=t.name,
                item=t.item,
                pieces=t.n,
                kg=t.kg,
                drawing=t.file,
                page=t.page,
                note=t.note,
            )
    for r in [r for r in R if r['do'] == 'gap']:
        for n, x, M, t, h in r['list']:
            row(
                group='machine',
                do='more screws',
                part=r['part'],
                onto=r['onto'],
                side=r['driver'],
                screws=f'{n} x {x}',
                screw_pieces=n,
                torque_Nm=f'{t:g}',
                tool=tool(M, t, h),
                thread_lock=LOW if M < 3 else '',
                screw_rows=src(r),
                note=r['note'],
            )
    for t in [t for t in T if t.group == 'loose']:
        row(
            group='tools and test pieces',
            do='lay in',
            part=t.name,
            item=t.item,
            pieces=t.n,
            kg=t.kg,
            drawing=t.file,
            page=t.page,
            note=t.note if t.role == 'jig' else 'not fastened to the machine',
        )
    for w in [w for w in work if not w['done']]:
        row(
            group='tools and test pieces',
            do=w['do'],
            part=w['part'],
            onto=w['onto'],
            glue=w['glue'],
            note=w['note'],
            screw_rows=w['src'],
        )
    for r in [r for r in R if r['do'] == 'loose']:
        for n, x, M, t, h in r['list']:
            row(
                group='tools and test pieces',
                do='screw together',
                part=r['part'],
                onto=r['onto'],
                side=r['driver'],
                screws=f'{n} x {x}',
                screw_pieces=n,
                torque_Nm=f'{t:g}',
                tool=tool(M, t, h),
                screw_rows=src(r),
                note=r['note'],
            )
    # the dowels are a step of their own, when the screws hold or the glue has cured
    for r in R:
        i = max((i for i, q in enumerate(rows) if q['screw_rows'] == src(r)), default=None)
        for n, d in r['dowels'] if i is not None else ():
            row(
                group=rows[i]['group'],
                do=DOWEL,
                part=r['part'],
                onto=r['onto'],
                item=f'dowel pin {d}',
                pieces=n,
                screw_rows=src(r),
                tool=f"drill, reamer {re.match(r'[0-9.]+', d)[0]} H7",
                note='through both parts, '
                + (
                    'after the screws have their torque'
                    if r['list'] or 'screw' in r['note']
                    else 'after the glue has cured overnight'
                )
                + (
                    ''
                    if 'x' in d
                    else f". The order has the {joinparts.PIN[re.match('[0-9]+', d)[0]]}: grind it flush where it stands out"
                ),
                minutes=3 * n,
            )
            rows.insert(i + 1, rows.pop())
            when.update({g: k + 1 for g, k in when.items() if k > i + 1})
    real = {b: g for g, r in homes(m).items() if g.startswith('drive') for b in r['body'].split('; ')}
    for r in rows if real else ():  # the body of the plan is this drive
        for c in ('part', 'onto', 'with_parts'):
            r[c] = ', '.join(real.get(x, x) for x in r[c].split(', '))
    for i in put_in(m, rows, T, row):
        when.update({g: k + 1 for g, k in when.items() if k > i})
    for i, r in enumerate(rows):
        r['step'] = i + 1
    nothing = {t.name for t in T if t.role == 'left out'}
    for r in rows:
        if r['part'] in nothing and r['group'] == 'machine':
            r.update(
                do='leave out', glue='', kg='', lift='', minutes=0, note=next(t.note for t in T if t.name == r['part'])
            )
    empty = {t.name for t in T if t.n == 0 and t.role != 'left out'}
    for r in rows:
        if r['do'] == 'sensor into its holder' and r['onto'] in empty:
            r.update(do='holder without its sensor', note='; '.join(x for x in (r['note'], 'the first line leaves the sensor out') if x))  # fmt: skip
    if _read(f'Machines/{m}/wires.csv') and m not in OVERRIDE:
        row(
            group='wiring',
            do='run and connect the wires',
            part=m,
            drawing=f'Machines/{m}/schematic.pdf',
            page='1',
            note=f'wire by wire after Machines/{m}/wires.csv. Pull and prove each one',
            minutes=0,
        )
    if (air := vacuum.pages().get(m)) and m not in OVERRIDE:
        row(
            group='wiring',
            do=vacuum.STEP,
            part=m,
            drawing=vacuum.FILE,
            page=str(air),
            note=(
                'two hoses of 6 m on the block of the gauge, both ends marked A and B'
                if m == vacuum.GAUGE
                else 'piece by piece after the list of this machine, from the pump to the tool. Page 1 has the rules and the test'
            ),
            minutes=10 if m == vacuum.GAUGE else 30,
        )
    if m in hoods.WAYS:
        where = 'over the upper edge of the guard' if m == 'N09' else f'to the plate {hoods.PLATE} in the guard'
        row(
            group='wiring',
            do=hoods.STEP,
            part=m,
            drawing=hoods.FILE,
            page='1',
            note=f"{hoods.line(hoods.WAYS[m])[2] / 1000:.1f} m behind the machine, {where}, one clamp at each end, its steel wire under a screw of the metal beside it. Then the air, page 2",
            minutes=20,
        )
    fact = dict(
        machine=m,
        new=new,
        bad=bad,
        moved=moved,
        gaps=gaps,
        left=sorted(map(sorted, left)),
        screws=len(live),
        T=T,
        R=R,
        s=s,
        events=dict(events),
        glue=glue,
        order=order,
        when=when,
        blind=blind,
        unsure=unsure,
    )
    return rows, fact


def names(r):
    """Every part that a row names, without the words round it."""
    out = set()
    for t in [r['part'], r['onto'], *r['with_parts'].split(', '), *r['onto'].split(' and ')]:
        out |= {t, t.removeprefix('unit '), t.removeprefix('drive ')}
        v = re.search(r'\bof (?:drive )?([^)]*)\)?$', t)
        out |= {v[1]} if v else set()
        v = re.match(r'(.*) body \d+$', t)
        out |= {v[1]} if v else set()
    return out - {''}


def first_row(rows, n, units=()):
    """Number of the first row of the machine that names the part n, or None. units: names whose single pieces count as well."""
    n = n.removeprefix('unit ').removeprefix('drive ')
    short = re.sub(r' body \d+$', '', n)
    for want in dict.fromkeys((n, short)):
        for i, r in enumerate(rows):
            if r['group'] == 'machine' and r['do'] != PUT:
                N = names(r)
                if want in N or want in units and any(t.startswith(want + ' ') for t in N):
                    return i
    return None


def bench_groups(rows):
    """The units and drives that are called complete on the bench."""
    return [
        r['part'] for r in rows if r['do'] in ('unit complete', 'drive complete') and r['group'].startswith('bench')
    ]


def put_in(m, rows, T, row):
    """A unit that no step of the machine names gets one: behind the last of the parts that it is fastened to. Returns the rows that are new, as their numbers in the list."""
    U = {u['name']: u for f in ('units', 'feeds') for u in json_table(f'Units/{f}.json') if u['machine'] == m}
    home, new = homes(m), []
    slide = C.defaultdict(list)
    for j in of_machine(m):
        for a, b in ((j['name_a'], j['name_b']), (j['name_b'], j['name_a'])):
            slide[a].append(b)
    stand = {
        i: n for n, u in U.items() for i in [*u['replaces'], u['item']]
    }  # a unit that takes the place of this body
    todo = [g for g in bench_groups(rows) if first_row(rows, g, U) is None]
    todo += [g for g, r in home.items() if r['onto'] and g not in todo and first_row(rows, g, U) is None]
    here = {}  # unit: its new row
    while todo:
        rest = []
        for g in todo:
            kind, n = g.split(' ', 1)
            h = home.get(g, {})
            if h.get('onto') == '-':
                row(group='tools and test pieces', do='lay in', part=g, note=h['note'])
                continue
            onto = [x for x in h.get('onto', '').split('; ') if x]
            if not onto and kind == 'drive' and stand.get(n):
                onto = [f'unit {stand[n]}']
            onto = onto or (U[n]['holes'] if n in U else slide[n])
            if not onto:
                raise Fault(f'{m}: nobody knows where the {g} goes. Name it in inputs/unit_places.csv')
            at = []
            for x in onto:
                i = first_row(rows, x, U)
                k = x.removeprefix('unit ') if x.startswith('unit ') else stand.get(x)
                if i is None and k and k != n:
                    i = next((i for i, r in enumerate(rows) if r is here.get(k)), None)
                at.append(i)
            if None in at:
                rest.append(g)
                continue
            mine = [t for t in T if t.group == g]
            sheet = next((t for t in mine if t.file), None)
            label = [re.sub(r' body \d+$', '', x) for x in onto]
            row(
                group='machine',
                do=PUT,
                part=g,
                onto=' and '.join(dict.fromkeys(label)),
                kg=round(sum(t.kg * max(t.n, 1) for t in mine if not is_screw(t.item)), 2),
                drawing=sheet.file if sheet else 'Units/feeds.pdf' if h else '',
                page=sheet.page if sheet else '',
                minutes=10,
                note='; '.join(x for x in (h.get('note', ''), 'after its drawing, with the screws of its list. Nobody has played this step') if x),  # fmt: skip
            )
            i = max(at) + 1
            while i < len(rows) - 1 and rows[i]['do'] == PUT:  # the first ones stay in front
                i += 1
            rows.insert(i, rows.pop())
            here[n] = rows[i]
            new.append(i)
        if len(rest) == len(todo):
            raise Fault(f"{m}: no step brings in what these units are fastened to: {', '.join(rest)}")
        todo = rest
    return new


def of_machine(m):
    return [j for j in table(f'Machines/{m}/joints.csv', 'name_a', 'name_b', 'type') if j['type'] == 'plain slide']


def orders():
    """Every name that FirstLine/order.csv gives to something that is bought."""
    R = table('FirstLine/order.csv', 'item', 'what', 'part_number')
    screws = {f'ball screw {n} with its nut' for r in R if 'Stages/ball_screws.pdf' in r['what'] for n in re.findall(r'\bS\d\d\b', r['what'])}  # fmt: skip
    return {r[k] for r in R for k in ('item', 'part_number')} - {''} | screws


def on_order(item, O):
    """Does the order have this part? Names with a second name in brackets count for both, a rail has two ways to write its length."""
    v = re.match(r'(.*?) \((.*)\)$', item)
    w = re.match(r'(MGN\d+) rail (\d+) mm$', item)
    b = re.match(r'circuit board (.*)$', item)
    if b and (H / 'Boards' / b[1]).is_dir():
        item = 'Circuit boards'
    return bool(O & {item, *(v.groups() if v else ()), f'rail {w[1]}, {w[2]} mm' if w else item})


NOT_BOUGHT = ('own ', 'dowel pin', 'WORK PIECE', 'PART OF ANOTHER ITEM')


def write(name, rows):
    f = io.StringIO()
    w = csv.DictWriter(f, COLS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    OUT.mkdir(exist_ok=True)
    (OUT / f'{name}.csv').write_text(f.getvalue(), encoding='utf-8', newline='\n')


FIXINGS = 'Frame/fixings.pdf'  # written by framekit.py


@functools.lru_cache(maxsize=None)
def numbers():
    """Part of data/frame_source.json, as the joints name it, -> its number in Frame/parts.csv. Some parts stand there in no line of their own, so nobody can count."""
    return {i: r['no'] for r in table('Frame/parts.csv', 'no', 'ids') for i in r['ids'].split()}


def number(x):
    return numbers()[x]


def spare_parts():
    """Parts of the frame that the first line does not make."""
    return {r['no'] for r in table('FirstLine/Frame/loose.csv', 'no', 'first_line') if r['first_line'] != 'stays'}


def frame():
    """The rows of the frame: Frame/sequence.csv is its one order already. This adds tool, torque, weight, page and what goes along."""
    P = {r['no']: r for r in table('Frame/parts.csv', 'no', 'name', 'kg')}
    light = {r['no']: r for r in table('Frame/light.csv', 'no', 'kg')}
    M = {
        r['part']: r
        for r in table('FirstLine/Making/parts.csv', 'part', 'place', 'pieces', 'drawing', 'material')
        if r['place'] == 'frame'
    }
    J = {
        j['key']: j for j in table('Frame/joints.csv', 'key', 'clamp_N', 'torque_Nm', 'type', 'name_a', 'name_b', 'fit')
    }
    S = C.defaultdict(C.Counter)
    side = C.defaultdict(list)
    for r in table('Frame/screws.csv', 'joint', 'M', 'L', 'style', 'axis', 'driver_side'):
        S[r['joint']][f"M{r['M']}x{r['L']}", float(r['M']), HEAD[r['style']]] += 1
        side[r['joint']].append(WAY[r['axis'], int(r['driver_side'])])
    free = spare_parts()
    SP = {
        k: r for r in table('Frame/splices.csv', 'no', 'kind', 'joints', 'screws', 'side') for k in r['joints'].split()
    }
    rows, seen, tied, plate = [], set(), set(), set()

    def row(**k):
        r = dict.fromkeys(COLS, '')
        r.update(k)
        kg = float(r['kg'] or 0)
        n = int(r['screw_pieces'] or 0)
        if r['minutes'] == '':
            r['minutes'] = time(kg if not n else 0, n, size(r['screws']), r['do'])
        r.update(lift=lift(kg), kg=f'{kg:.2f}' if kg else '', step=len(rows) + 1)
        rows.append(r)

    for q in table('Frame/sequence.csv', 'step', 'fit', 'members', 'path', 'joints'):
        no = q['fit'][:3]
        here = [number(x) for x in q['members'].split()]
        sub = re.search(r'\((.*)\)$', q['fit'])
        part = f'Frame_{no}'
        k = dict(
            group='frame',
            part=P[no]['name'],
            comes_from=q['path'] if q['path'].startswith('place') else f"moves {q['path']}",
            note=sub[1] if sub else '',
        )
        kg = float(light[no]['kg'] if no in light else P[no]['kg'])
        if P[no]['name'] == 'Floor slab':
            seen.add(no)
            row(group='frame', do='measure', part='Floor slab', minutes=60, drawing=FIXINGS, page='3', note='height of the concrete at every foot, the highest one is zero. Packers, limits and the order of work are on this page')  # fmt: skip
        elif no in free or sub and no in seen and not set(here) - free:
            pass  # the first line does without it: FirstLine/Frame/loose.csv
        elif no in seen:  # a group of parts that is ready
            row(
                **dict(
                    k,
                    do='mount the group',
                    kg=round(
                        sum(float((light.get(i) or P[i])['kg']) for i in set(here) - free if i in P) or kg,
                        2,
                    ),
                )
            )
        elif part in M:
            seen.add(no)
            file, page = drawing(M[part])
            row(**dict(k, do='put in place', item=part, pieces=int(M[part]['pieces']), kg=kg, drawing=file, page=page))
        else:
            seen.add(no)
            row(
                **dict(
                    k,
                    do='put in place',
                    item=(
                        'grating, cut from a sheet' if P[no]['name'].startswith('Walkway') else 'bought, see order.csv'
                    ),
                    kg=0,
                    drawing=FIXINGS if P[no]['name'].startswith('Walkway') else 'FirstLine/order.csv',
                    page='2' if P[no]['name'].startswith('Walkway') else '',
                )
            )
        for t in q['joints'].split('; ') if q['joints'] else ():
            key = t.split(':')[0]
            j = J[key]
            if key in tied or {number(x) for x in key.split('-')[1:]} & free:
                continue
            tied.add(key)
            if key in SP:
                s = SP[key]
                note = f"{s['no']} of Frame/splices.csv: {s['where']}"
                k_ = dict(group='frame', part=j['name_a'], onto=j['name_b'], screw_rows=f'joint {key}', note=note, drawing=FIXINGS, page='1')  # fmt: skip
                if not s['screws']:
                    row(**k_, do='look', minutes=0.5)
                elif s['size'] and s['no'] not in plate:
                    row(**k_, do='fit the plate, drill and tap', pieces=1, item=f"splice plate {s['size']}", minutes=5)
                elif not s['size']:
                    row(**k_, do='drill and tap through both', minutes=3)
                for v in s['screws'].split(', ') if s['screws'] else ():
                    n, x = v.split(' x ')
                    n = int(n)
                    if x == 'M5x8':
                        n //= len(s['joints'].split())  # two screws in each strap
                    elif s['no'] in plate:
                        continue  # the screws in the panel went in with the other strap
                    d, h = size(x), 'cap' if s['kind'] == 'web' else 'flat'
                    v = num(j['torque_Nm'])
                    row(**k_ | dict(minutes=''), do='screw on', screws=f'{n} x {x}', screw_pieces=n, side=WAY[s['side'][1], int(s['side'][0] + '1')], tool=tool(d, v, h), torque_Nm=f'{v:g}', kg=0)  # fmt: skip
                plate.add(s['no'])
                continue
            if not S[key]:
                row(
                    group='frame',
                    do=j['type'],
                    part=j['name_a'],
                    onto=j['name_b'],
                    screw_rows=f'joint {key}',
                    note=j['fit'],
                    minutes=5,
                    drawing=FIXINGS,
                    page='2' if j['type'] == 'grating clip' else '3',
                )
            for (x, d, h), n in S[key].items():
                v = (
                    float(f"{0.2 * num(j['clamp_N']) * d / 1000:.2g}")
                    if j['clamp_N']
                    else num(j['torque_Nm']) if size(j['screw'] or x) == d else small_torque(d)
                )
                row(
                    group='frame',
                    do='screw on',
                    part=j['name_a'],
                    onto=j['name_b'],
                    screws=f'{n} x {x}',
                    screw_pieces=n,
                    screw_rows=f'joint {key}',
                    side=', '.join(dict.fromkeys(side[key])),
                    tool=tool(d, v, h),
                    torque_Nm=f'{v:g}',
                    note=j['fit'],
                    kg=0,
                )
    for p, r in M.items():
        if p.startswith('Jigs_'):
            row(
                group='tools and test pieces',
                do='lay in',
                part=f'jig {p[5:]}',
                item=p,
                pieces=int(r['pieces']),
                drawing=r['drawing'],
                page=pages(r['drawing']).get(p, ''),
                note='stays with the frame, not fastened',
            )
    return rows


# ---------------------------------------------------------------- the checks: they count again from the sources


def bracket(t):
    """The number of a row of build_rows() that a row of the list stands for, or None."""
    v = re.fullmatch(r'(brackets|not in brackets\.csv) (\d+)', t)
    return int(v[2]) + (1000 if v[1] != 'brackets' else 0) if v else None


def disk(m):
    p = OUT / f'{m}.csv'
    if not p.exists():
        return None
    return list(csv.DictReader(io.StringIO(p.read_text(encoding='utf-8'))))


def differ(what, want, have):
    return [
        f'{what}: {k} {have[k]} instead of {want[k]}' for k in sorted({*want, *have}, key=str) if want[k] != have[k]
    ]


OWN_KINDS = ('A15', 'A15L', 'A15G', 'M20F', 'M20G', 'M42', 'M42B', 'M42P', 'M57', 'M57B')


def own_count(lists):
    """The actuators, grippers and gear motors of the motor cell: as many in the lists of all machines as FirstLine/Making/own_motors.csv has made, and no bought one that ours replaces."""
    have, bad = C.Counter(), []
    for m, rows in lists.items():
        for r in rows:
            if r['item'].startswith('own ') and int(r['pieces'] or 0):
                have[r['item'][4:]] += int(r['pieces']) * often(m)
            if own_drive(r['item']) is not None:
                bad.append(f"{m}: step {r['step']} fits a bought {r['item']}, and the motor cell makes that part")
    want = {r['motor']: int(float(r['pieces'])) - int(float(r['for_the_cells'] or 0)) for r in table('FirstLine/Making/own_motors.csv', 'motor', 'pieces', 'for_the_cells')}  # fmt: skip
    for k in OWN_KINDS:
        if have[k] != want.get(k, 0):
            bad.append(f'{k}: the assembly lists fit {have[k]}, the motor cell makes {want.get(k, 0)} for them')
    return bad


def bought_pieces(m):
    """Bought part -> pieces, straight from the lists. A unit or screw that is made in the cells counts under its role."""
    out = C.Counter()
    D = drives(m)
    for (axis, item), R in D.items():
        for r in R:
            if not r['made_here'] and not r['part_number'].startswith(('inside the purchased', 'see order')) and not elsewhere(r):  # fmt: skip
                own, mk = r['role'] in ('linear unit', 'ball screw and nut'), own_drive(r['part_number'], axis)
                if r['role'] == 'motor plate' and axis in flanged(m):
                    out['own motor flange'] += 1
                    out['screw ISO 4762 M3x8, for our own units'] += 4
                    out['screw ISO 4762 M4x16, for our own units'] += 2 if (axis, item) in CUT_OFF else 4
                elif mk != '':
                    no = ORDERED.get(r['part_number'], r['part_number'])
                    out[r['role'] if own else f'own {mk}' if mk else no] += int(num(r['quantity']) or 1)
    out['motors'] = len(of('FirstLine/Electrical/drives.csv', m, 'motor_label'))
    for f in ('units', 'feeds'):
        for u in json_table(f'Units/{f}.json'):
            if u['machine'] == m:
                out.update({f'own {own_drive(k)}' if own_drive(k) else k: int(n) for k, n in u['small'].items()})
    for r in of('Slides/small_by_machine.csv', m, 'part', 'quantity'):
        out[r['part']] += int(num(r['quantity']))
    return out


def errors(m, rows, play=None):
    """Every fault of one list. rows: as they stand on disk. play: facts of make(), then the order is played with the bodies too."""
    bad = []
    say = lambda t: bad.append(f'{m}: {t}')
    if rows is None:
        return [f'{m}: FirstLine/Assembly/{m}.csv is missing']
    n_ = lambda r: int(r['pieces'] or 0)
    want = C.Counter()
    for r in table('FirstLine/Making/parts.csv', 'part', 'place', 'pieces'):
        if r['place'] == m:
            want[r['part']] += each(m, r)
    have = C.Counter()
    for r in rows:
        if r['item'] in want:
            have[r['item']] += n_(r)
    [say(t) for t in differ('made part', want, have)]
    if [int(r['step']) for r in rows] != list(range(1, len(rows) + 1)):
        say('the steps are not numbered one after the other')
    if m in vacuum.pages() and not any(r['do'] == vacuum.STEP for r in rows):
        say('no step for the hoses of its vacuum')
    if m in hoods.WAYS and not any(r['do'] == hoods.STEP for r in rows):
        say('no step for its suction hose')
    for r in rows:
        at = f"step {r['step']}"
        if n_(r) and r['item'] in want and r['drawing'].endswith('.pdf') and not r['page']:
            say(f"{at}: {r['part']} has no page in {r['drawing']}")
        if n_(r) and not r['drawing'] and not r['item']:
            say(f"{at}: {r['part']} has neither a drawing nor a part number")
        if r['lift'] != lift(num(r['kg'])):
            say(f"{at}: {r['kg']} kg and \"{r['lift']}\"")
        if r['do'].startswith('glue') and ' h ' not in r['glue'] and 'overnight' not in r['glue']:
            say(f'{at}: glue without its time')
        if r['do'] == 'put the belt on' and not r['belt']:
            say(f'{at}: belt without its tension')
        k = int(r['screw_pieces'] or 0)
        if k:
            M = size(r['screws'])
            t = num(r['torque_Nm'])
            if not t:
                say(f"{at}: {r['screws']} without a torque")
            elif t > limit().get(M, 1e9) + 1e-6 and t != rail_torque(r):
                say(f"{at}: {r['screws']} gets {t:g} Nm, a thread in steel may get {limit()[M]:g}")
            if not r['tool']:
                say(f'{at}: screws without a tool')
            elif t and 'by hand' not in r['tool']:
                fit = (
                    'wrench' in r['tool']
                    if M >= 6 or t > 7.9
                    else (
                        '0.05' in r['tool']
                        if t < 0.3
                        else ' 0.3 to' in r['tool'] if t <= 1.2 else ' 1.1 to' in r['tool']
                    )
                )
                if not fit:
                    say(f"{at}: {t:g} Nm with a {r['tool']}")
            if not r['screws'].startswith(f'{k} x '):
                say(f"{at}: {r['screws']} counted as {k}")
            if r['screw_rows'] not in ('small parts', 'rails and nuts') and not r['side']:
                say(f'{at}: nobody knows from which side the screws go in')
    if m == 'frame':
        free = spare_parts()
        ends = {j['key']: {j['a'], j['b']} for j in table('Frame/joints.csv', 'key', 'a', 'b')}
        here = lambda key: not ends[key] & free  # noqa: E731
        S = C.Counter(f"M{r['M']}x{r['L']}" for r in table('Frame/screws.csv', 'joint', 'M', 'L') if here(r['joint']))
        for r in table('Frame/splices.csv', 'screws'):
            for v in r['screws'].split(', ') if r['screws'] else ():
                S[v.split(' x ')[1]] += int(v.split(' x ')[0])
        [say(f"{r['part']} is not made for the first line") for r in rows if r['item'][6:] in free]
        H_ = C.Counter()
        for r in rows:
            if r['screw_pieces']:
                H_[r['screws'].split(' x ')[1]] += int(r['screw_pieces'])
        [say(t) for t in differ('screw', S, H_)]
        order = {q['joints']: i for i, q in enumerate(table('Frame/sequence.csv', 'joints'))}
        keys = [r['screw_rows'][6:] for r in rows if r['screw_rows']]
        want_ = list(
            dict.fromkeys(t.split(':')[0] for q in order for t in q.split('; ') if t and here(t.split(':')[0]))
        )
        if list(dict.fromkeys(keys)) != want_:
            say('the joints do not stand in the order of Frame/sequence.csv')
        return bad

    # bought parts
    want, have = bought_pieces(m), C.Counter()
    for r in rows:
        role = r['part'].split(' of ')[0]
        if (
            n_(r)
            and r['item']
            and (r['group'].startswith(('bench: drive', 'bench: unit', 'bench: small parts', 'machine: drive')))
        ):
            have[
                'motors' if role == 'motor' else role if role in ('linear unit', 'ball screw and nut') else r['item']
            ] += n_(r)
    [
        say(t)
        for t in differ(
            'bought part', want, C.Counter({k: v for k, v in have.items() if k in want or not re.search('_', k)})
        )
    ]
    O, made = orders(), {r['part'] for r in table('FirstLine/Making/parts.csv', 'part')}
    flange = {f'drive {i}' for (_, i), R in drives(m).items() if any('JKK' in q['part_number'] and q['role'] == 'linear unit' for q in R)}  # fmt: skip
    for r in rows:
        x = r['item']
        if not x or not n_(r) or x in made or x.startswith(NOT_BOUGHT) or on_order(x, O):
            continue
        if 'comes with the unit' in x and r['group'].split(': ')[-1] in flange:
            continue
        say(f"step {r['step']}: {r['part']} is \"{x}\", and the order has no such part")

    # what was finished on the bench goes into the machine, and not before the parts that carry it
    U = {u['name']: u for f in ('units', 'feeds') for u in json_table(f'Units/{f}.json') if u['machine'] == m}
    for g in bench_groups(rows):
        if not any(r['part'] == g and r['do'] in (PUT, 'lay in') for r in rows) and first_row(rows, g, U) is None:
            say(f'{g} is finished on the bench, and no step puts it into the machine')
    for i, r in enumerate(rows):
        if r['do'] == PUT:
            for x in r['onto'].split(' and '):
                k = next((n for n, u in U.items() if x in u['replaces'] or x == u['item']), '')
                if first_row(rows[:i], x, U) is None and not any(q['do'] == PUT and q['part'] in (x, f'unit {k}') for q in rows[:i]):  # fmt: skip
                    say(f"step {r['step']}: {r['part']} goes onto {x} before that is there")
    axes = {a for a, _ in drives(m)} | {u['axis'] for u in U.values()}
    [
        say(f'{b} of the space plan belongs to {a}, and no drive does its work')
        for b, a in planned(m).items()
        if a not in axes
    ]
    P = {r['name']: r for r in table(f'Machines/{m}/parts.csv', 'name', 'make')}
    B = C.Counter(
        r['part'] for r in rows if n_(r) and r['group'] == 'machine' and P.get(r['part'], {}).get('make') == 'BUY'
    )
    [say(f'bought part {k} stands {v} times in the list') for k, v in B.items() if v > 1]

    # screws: row by row of brackets.csv, then all together
    R, J, live, new, gaps, unsure = build_rows(m)
    have, at = C.defaultdict(C.Counter), {}
    for i, r in enumerate(rows):
        v = bracket(r['screw_rows'])
        if v is not None and r['do'] != DOWEL:
            at.setdefault(v, i)
            if r['screw_pieces']:
                have[v][r['screws'].split(' x ', 1)[1], num(r['torque_Nm'])] += int(r['screw_pieces'])
    for r in R:
        want = C.Counter()
        for n, x, M, t, h in r['list']:
            want[x, float(f'{t:g}')] += n
        [say(t) for t in differ(f"screws of brackets.csv step {r['step']}", want, have[r['n']])]
        if r['do'] != 'gap' and r['do'] != 'loose' and r['n'] not in at:
            say(f"brackets.csv step {r['step']} ({r['do']}) is not in the list")
    [say(f'step {n} is not in brackets.csv') for n in at if n not in {r['n'] for r in R}]
    cut = lambda x: re.match(r'M[\d.]+x[\d.]+', x)[0]
    want = C.Counter(cut(f"M{r['M']}x{r['L']}") for r in live) + C.Counter(
        cut(f"M{r['M']}x{r['length']}") for r in bracket_screws(m, live)
    )
    total = C.Counter()
    for c in have.values():
        for (x, _), n in c.items():
            total[cut(x)] += n
    [say(t) for t in differ('screws in all', want, total)]
    want, total = C.Counter(), C.Counter()
    for r in R:
        for n, d in r['dowels']:
            want[d] += n
    ask = C.Counter()
    for n, d in pins(J):
        ask[d] += n
    [say(f'dowels {d}: joints.csv has {n}, the rows have {want[d]}') for d, n in ask.items() if want[d] < n]
    for i, r in enumerate(rows):
        if r['do'] == DOWEL:
            total[r['item'].removeprefix('dowel pin ')] += n_(r)
            if any(q['screw_rows'] == r['screw_rows'] and q['do'] != DOWEL for q in rows[i + 1 :]):
                say(f"step {r['step']}: the dowels go in before the joint holds")
    [say(t) for t in differ('dowels', want, total)]
    if not new:
        say(
            f'Machines/{m}/brackets.csv has the old form: {sum(g[2] for g in gaps)} screws have no row in it'
            + (
                f', and nobody can tell which screws belong to the {unsure} brackets on the holes of a drawn part'
                if unsure
                else ''
            )
        )
    else:
        [say(f'brackets.csv has no row for the {n} screws of {a} and {b}') for a, b, n in gaps]

    # two brackets that the calculation has as one block, and that are made as two
    made = {p.split('_')[0] for p in M_(m)}
    joined = {frozenset((r['part'], r['onto'])) for r in R}
    for a, b, *_ in json_table('Stages/one_piece.json'):
        if {a, b} <= made and frozenset((a, b)) not in joined:
            say(
                f'{a} and {b} are one piece in Stages/one_piece.json, and FirstLine/Making/parts.csv makes two. Nothing joins them'
            )

    # a drive is complete before it goes in, or exactly where brackets.csv puts it together
    apart = {r['part']: r['n'] for r in R if r['do'] == TOGETHER}
    text = [' | '.join((r['part'], r['onto'], r['with_parts'])) for r in rows]
    for item in {i for _, i in drives(m)} | set(apart):
        whole = [i for i, r in enumerate(rows) if r['do'] == 'drive complete' and r['part'] == f'drive {item}']
        parts = [i for i, r in enumerate(rows) if r['group'].endswith(f': drive {item}') and r['pieces']]
        if not parts and item not in apart:
            continue
        if len(whole) != 1:
            say(f'drive {item} is called complete {len(whole)} times')
            continue
        if max(parts, default=0) > whole[0]:
            say(f'drive {item} is called complete before all its parts are on')
        mine = [
            i
            for i, r in enumerate(rows)
            if r['group'] == 'machine'
            and r['do'] != TOGETHER
            and re.search(rf'(^| )(of|drive) {re.escape(item)}($|[ ,|])', text[i])
        ]
        if item in apart:
            t = [i for i, r in enumerate(rows) if r['do'] == TOGETHER and r['part'] == item]
            if len(t) != 1:
                say(f'drive {item} is put together {len(t)} times')
            elif whole[0] < t[0]:
                say(f'drive {item} is called complete before it is put together')
            else:
                r = rows[t[0]]
                belts = [q for q in rows if q['group'].endswith(f': drive {item}') and q['belt']]
                if not r['with_parts'] or not r['drawing']:
                    say(f'drive {item} is put together without its parts or its drawing')
                if belts and not r['belt']:
                    say(f'drive {item} is put together without its belt tension')
        elif new and mine and mine[0] < whole[0]:
            say(f'drive {item} goes in before it is complete')

    # no part takes a screw before it is there
    there = set()
    for r in rows:
        there |= {r['part'], r['part'].removeprefix('bracket ').split(' ')[0]} if n_(r) else set()
        if r['screw_rows'].startswith('brackets') and r['screw_pieces'] and r['group'] == 'machine':
            for n in (r['part'], r['onto']):
                n = re.sub(r'^(J\d{3}) at the place J\d{3}$', r'\1', n)
                q = P.get(n)
                if (q and q['make'] == 'MAKE' or re.fullmatch(r'J\d{3}', n)) and n not in there:
                    say(f"step {r['step']}: {n} takes a screw before it is there")
    with_ = one_part(m)
    for r in rows:
        for c in ('part', 'onto', 'item'):
            v = re.match(r'(?:bracket )?(J\d{3})\b', r[c])
            if v and v[1] in with_:
                say(f"step {r['step']}: {v[1]} is a place on {with_[v[1]]} and no part of its own")
    if play:
        [say(f'{t}') for t in replay(rows, play)]
    return bad


def replay(rows, fact):
    """Plays the list as it stands: every key gets to its screw and every part to its place."""
    import first_shape

    order = []
    for r in rows:
        v = bracket(r['screw_rows'])
        if v in fact['events'] and v not in order:
            order.append(v)
    s = fact['s']
    steps, bad = first_shape.play(s, [(n, fact['events'][n]) for n in order], fact['glue'])
    say = {'key': 'the key does not get to the screws of', 'way': 'no way in for'}
    out = [
        f"{say[k]} {f'brackets.csv step {n}' if isinstance(n, int) else n}: {', '.join(s.boxes and hit)} is in the way"
        for k, n, x, hit in bad
    ]
    out += [
        f"brackets.csv step {n}: undo.py does not know these screws, so nobody has looked whether the key gets to them"
        for n in fact['blind']
    ] * bool(fact['new'])
    return out + [
        f'the screws between {a} and {b} have no step'
        for a, b in (v if len(v) == 2 else (v[0], v[0]) for v in fact['left'])
    ] * bool(fact['new'])


def pictures(m, rows, fact):
    """A PDF for one machine: the boxes of its bodies as they come in, eight at a time, with the step numbers of the list. Every part is drawn in its last place."""
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.collections import PolyCollection

    s, when = fact['s'], fact['when']
    lo, hi = s.lo, s.hi
    flat = lambda p: np.stack(
        [(p[..., 0] + p[..., 1]) * 0.7071, p[..., 2] * 0.8165 + (p[..., 1] - p[..., 0]) * 0.4082], -1
    )  # seen from the front, the right and above
    near = (lo + hi)[:, 0] - (lo + hi)[:, 1] + (lo + hi)[:, 2]
    # i is behind j if a plane between them says so. Painted from the back to the front
    behind = (
        (hi[:, None, 0] <= lo[None, :, 0] + 0.05)
        | (lo[:, None, 1] >= hi[None, :, 1] - 0.05)
        | (hi[:, None, 2] <= lo[None, :, 2] + 0.05)
    )
    behind &= ~behind.T
    deep, rest = [], set(range(len(lo)))
    while rest:
        k = np.array(sorted(rest))
        free = k[~behind[np.ix_(k, k)].any(0)]
        i = int(min(free if len(free) else k, key=lambda i: near[i]))
        deep.append(i)
        rest.remove(i)
    S = (
        ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
        ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
        ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
    )
    face = {
        i: [flat(np.array([[(lo, hi)[c[k]][i][k] for k in range(3)] for c in q])) for q in S] for i in range(len(lo))
    }
    COLOUR = ('#4C78A8', '#F58518', '#54A24B', '#E45756', '#72B7B2', '#B279A2', '#9D755D', '#EECA3B')
    shade = lambda c, f: tuple(min(1, f * v) for v in matplotlib.colors.to_rgb(c))
    order = sorted((n, g) for g, n in when.items() if g in s.boxes)
    group = [order[i : i + 8] for i in range(0, len(order), 8)]
    all_ = np.concatenate([q for v in face.values() for q in v])
    a, b = all_.min(0), all_.max(0)
    OUT.mkdir(exist_ok=True)
    with PdfPages(
        OUT / f'{m}.pdf',
        metadata={
            'CreationDate': None,
            'Title': f'{m}: assembly in pictures',
            'Producer': 'first_assembly.py',
            'Creator': '',
        },
    ) as pdf:
        for page in range(0, len(group), 4):
            fig, ax = plt.subplots(2, 2, figsize=(16.5, 11.7))
            for x in ax.flat:
                x.axis('off')
            for x, k in zip(ax.flat, range(page, min(page + 4, len(group)))):
                now = {g: i for i, (_, g) in enumerate(group[k])}
                old = {g for q in group[:k] for _, g in q}
                poly, col, edge = [], [], []
                for i in deep:
                    g = s.node[i]
                    if g in now or g in old:
                        c = COLOUR[now[g]] if g in now else '#E8E8E8'
                        poly += face[i]
                        col += [shade(c, f) for f in (1.08, 0.92, 0.76)]
                        edge += ['#202020' if g in now else '#B8B8B8'] * 3
                x.add_collection(PolyCollection(poly, facecolors=col, edgecolors=edge, linewidths=0.35))
                x.set_xlim(a[0] - 0.45 * (b[0] - a[0]), b[0])
                x.set_ylim(a[1], b[1])
                x.set_aspect('equal')
                x.set_title(f'Steps {group[k][0][0]} to {group[k][-1][0]}', fontsize=10, loc='left')
                for j, (n, g) in enumerate(group[k]):
                    i = max(s.boxes[g], key=lambda i: np.prod(hi[i] - lo[i]))
                    x.annotate(
                        str(n),
                        np.mean(np.concatenate(face[i]), 0),
                        fontsize=8,
                        ha='center',
                        va='center',
                        bbox=dict(boxstyle='round,pad=0.15', fc='white', ec=COLOUR[j], lw=1),
                    )
                    x.text(
                        0,
                        0.96 - 0.05 * j,
                        f"{n}  {str(rows[n - 1]['part'])[:52]}",
                        transform=x.transAxes,
                        fontsize=7.5,
                        color=shade(COLOUR[j], 0.75),
                        va='top',
                    )
            fig.text(
                0.02,
                0.015,
                f'{m}: the numbers are the steps of FirstLine/Assembly/{m}.csv. Boxes of the model, every part in its last place, seen from the front, the right and above. Grey is there already. A number without a colour near it is a part behind another one. Nothing has been built.',
                fontsize=8,
            )
            fig.tight_layout(rect=(0, 0.03, 1, 1))
            pdf.savefig(fig)
            plt.close(fig)


def places():
    return [r['place'] for r in table('FirstLine/Making/machines.csv', 'place')]


def summary(m, rows):
    S = sum(int(r['screw_pieces'] or 0) for r in rows)
    kg = [num(r['kg']) for r in rows]
    return dict(
        place=m,
        steps=len(rows),
        pieces=sum(int(r['pieces'] or 0) for r in rows if not (r['screw_pieces'] and r['screw_rows'] == 'small parts')),
        screws=S,
        hours=sum(num(r['minutes']) for r in rows) / 60,
        heaviest=max(kg, default=0),
        cranes=sum(r['lift'] == 'crane' for r in rows),
    )


README = """# Assembly of the first line

Written by `design/src/first_assembly.py`. Calculated and played on paper with the bodies of the model, nothing has been built.

There is one list for each machine and one for the frame. **Follow this list, from the first step to the last.** It is for one machine. The table below says how many of them the line has. The files `sequence.csv` and `brackets.csv` in `design/Machines/` are its sources: other programs read them. A person who assembles does not need them.

## What the list says

- `group`: first the groups `bench: ...`. Each is put together on the bench. Then `machine`, in the order in which every key gets to its screw. Then tools and test pieces, then the wiring and, where a machine holds by vacuum or is drawn off, its hoses.
- `part`, `item`, `pieces`: what you pick up. `item` is the number of the made part, or the part number of the bought part. A row without pieces moves something that you already have in your hands, or adds screws.
- `onto`, `with_parts`, `comes_from`: where it goes, what hangs on it already, and from which side it gets in.
- `screws`, `side`, `tool`, `torque_Nm`: one size of screw in each row. `side` is the side of the key. The torque is 0.2 x clamping force x diameter. The clamping force is the one that the strength of the joint was calculated with.
- `screw_rows`: the step of `brackets.csv` that the screws come from. It proves that every screw stands here once.
- `kg` and `lift`: the weight that you hold in this step. Above 16 kg two people or the crane, above 30 kg the crane.
- `drawing`, `page`: where the part is drawn. Printed holders have no sheet, their shape stands in `Holders/shapes.json`.

## What is missing

- The thickness of the flange of a bought ball nut: no maker's drawing at hand says it. The order has two lengths of screw for each (`rails and nuts` in `screw_rows`). The nuts of our own ground screws have a drawing, `Stages/own_nuts.pdf`.
- Sensors that the first line leaves out (`FirstLine/changes.csv`). Their holders are made and fitted, and stay empty: the step says `holder without its sensor`. Where no holder is needed the step says `leave out`.
- Steps that say `put it in as one piece`: the unit is finished on the bench and its place is on its drawing. The step stands behind the parts that carry it. Nobody has played whether a key gets to its screws there.
- {planned}
- The length of the pins of glued brackets is chosen by rule, 16 mm for 3 mm pins (`src/joinparts.py`). Where a part is thinner, the pin is ground flush.

## Pictures

`<place>.pdf` shows the machine as it grows, eight bodies in each picture. The numbers are the steps of the list. The bodies are the boxes of the model and not the finished shapes: the drawing page of the step shows the part. The frame has no pictures here, see `Frame/drawings.pdf`.

## What is assumed

- Thread lock: 243 for screws on parts that move, and for grub screws from M3. 222 below M3. None anywhere else. This is usual practice, no calculation asks for it.
- Belts S3M: 50 N in each run, the force that the brackets are calculated with. Other belts have no calculated force.
- Screws of units, actuators and drives (`small parts`): the force that the brackets use for this size, 60 % of the value for steel for the sizes below M3. Nobody has calculated them one by one. A grub screw gets 60 % of that.
- Bought drives and motors have no weight of their own in the lists. Where a group with them is lifted, half of their box in steel is taken.
- The order inside a unit of `Units/` is not played. The drawing of the unit governs.
- Parts that touch or stand in each other in the model count as a shaft in its bore. They do not block each other.
- Minutes: the rule of `src/release.py`, without looking for parts, without a break.

## The lists

"""


def old_form():
    """Machines whose brackets.csv does not have every screw yet."""
    T = {m: table(f'Machines/{m}/brackets.csv', optional=True) for m in places() if m != 'frame'}
    return [m for m, r in T.items() if not r or 'tool' not in r[0]]


def readme(done):
    old = old_form()
    plan = {m: sorted(planned(m)) for m in places() if m != 'frame' and planned(m)}
    say = 'Bodies of the space plan that are no parts. The drive of the same axis does their work, nobody buys or fits them: ' + '; '.join(f"{m}: {', '.join(v)}" for m, v in plan.items()) + '.'  # fmt: skip
    README_ = README.replace('{planned}', say)
    t = (
        README_.replace(
            '\n\n',
            f"\n\n**Not complete, do not build from these lists yet.** The files `brackets.csv` of {len(old)} machines have the old form, in which screws are missing. `first_assembly.py` has to run again when they are new.\n\n",
            1,
        )
        if old
        else README_
    )
    t += '| List | Machines | Steps | Pieces | Screws | Hours for one | Heaviest step, kg | Steps with the crane |\n|---|---|---|---|---|---|---|---|\n'
    for q in done:
        t += (
            f"| [{q['place']}]({q['place']}.csv)"
            + ('' if q['place'] == 'frame' else f", [pictures]({q['place']}.pdf)")
            + f" | {often(q['place'])} | {q['steps']} | {q['pieces']} | {q['screws']} | {q['hours']:.1f} | {q['heaviest']:.1f} | {q['cranes']} |\n"
        )
    return t


def check(names, play=False):
    bad = []
    for m in names:
        try:
            rows = disk(m)
            fact = None
            if play and m != 'frame':
                fresh, fact = make(m)
                if rows and [{k: str(v) for k, v in r.items()} for r in fresh] != rows:
                    bad.append(f'{m}: the list on disk is not the newest one. Run src/first_assembly.py')
            bad += errors(m, rows, fact)
        except Fault as e:
            bad.append(str(e))
    bad += [f'FirstLine/Assembly/{m}.pdf is missing' for m in names if m != 'frame' and not (OUT / f'{m}.pdf').exists()]
    bad += [
        f'Machines/{m}/README.md does not name the assembly list. Run src/first_assembly.py'
        for m in names
        if m != 'frame' and not link(m, say=True)
    ]
    if set(names) >= set(places()):
        bad += own_count({m: disk(m) or [] for m in names})
    p = OUT / 'README.md'
    if not bad and (not p.exists() or p.read_text(encoding='utf-8') != readme([summary(m, disk(m)) for m in places()])):
        bad.append('FirstLine/Assembly/README.md is not the newest one')
    return bad


# ---------------------------------------------------------------- planted faults


def made_up():
    """A small machine in the new form of brackets.csv: a plate, a post, a lid over the last screw, and a drive with a belt that is put together in the machine."""
    import types

    import numpy as np

    m = 'TEST'
    box = {
        'p1': ('fixed', (0, 0, 0), (200, 100, 10)), 'p2': ('fixed', (0, 0, 10), (20, 100, 160)), 'p3': ('z', (45, 40, 60), (60, 60, 80)), 'p4': ('fixed', (61, 20, 10), (70, 80, 160)),
        'J001': ('fixed', (20, 30, 20), (30, 70, 140)), 'rail of Z drive': ('fixed', (30, 45, 20), (36, 55, 140)), 'motor of Z drive': ('fixed', (30, 45, 141), (50, 60, 160)),
        'carriage of Z drive': ('z', (34, 40, 60), (45, 60, 80)), 'belt loop of Z drive': ('fixed', (38, 48, 20), (42, 52, 140)),
    }  # fmt: skip
    names = {'p1': 'Plate', 'p2': 'Post', 'p3': 'Slide', 'p4': 'Lid'}
    B = [(n, g, np.array(a, float), np.array(b, float)) for n, (g, a, b) in box.items()]
    q = lambda at, k, d, a, b: (np.array(at, float), k, d, 3.0, 45.0, (a, b))
    J = {}
    say = lambda n: names.get(n, n)
    for a, b, at, k, d in (
        ('p1', 'p2', (10, 50, 0), 2, 1),
        ('J001', 'p2', (30, 35, 100), 0, -1),
        ('rail of Z drive', 'J001', (36, 50, 30), 0, -1),
        ('p3', 'carriage of Z drive', (60, 50, 70), 0, -1),
        ('p1', 'p4', (65, 50, 0), 2, 1),
    ):
        J[a, b, say(a), say(b)] = [q(at, k, d, a, b)]
    new = {
        (m, f'~{i}'): dict(role=n.split(' of ')[0], of=('TEST/Z1', 'Z drive'), name=n)
        for i, n in enumerate(box)
        if ' of ' in n
    }
    X = types.SimpleNamespace(
        q=dict(poses=[]),
        new=new,
        B=B,
        f=lambda x: x,
        nodes=lambda t: ['J001'] if t == 'J002' else [n for n in box if say(n) == t],
        J=J,
        free={
            ('rail of Z drive', 'motor of Z drive'),
            ('rail of Z drive', 'belt loop of Z drive'),
            ('carriage of Z drive', 'rail of Z drive'),
        },
    )
    row = lambda *v: dict(zip(('step', 'do', 'part', 'onto', 'screws', 'torque_Nm', 'driver', 'tool', 'at', 'note'), v))
    T = {
        f'Machines/{m}/parts.csv': [dict(no=f'00{i}', name=n, ids=str(i), make='MAKE', grade='EN AW-6082-T6', kg=k, role='mechanical') for i, (n, k) in enumerate((('Plate', '40'), ('Post', '2'), ('Slide', '0.1'), ('Lid', '0.5')), 1)],
        f'Machines/{m}/purchased.csv': [],
        f'Machines/{m}/joints.csv': [dict(key=k, a=f'00{a}', b=f'00{b}', part_a=a, part_b=b, name_a=names.get('p' + a, ''), name_b=names.get('p' + b, 'ghost rail'), type='screw', screw='M4x12', n='1', dowels='2x5' if k == 'T4' else '', clamp_N='4800', fit='', replaced=r) for k, a, b, r in (('T1', '1', '2', ''), ('T2', '1', '4', ''), ('T3', '2', '9', 'yes'), ('T4', '2', '9', 'J001'))],
        f'Machines/{m}/screws.csv': [dict(joint=k, head_part=a, thread_part=b, x=x, y=y, z=z, axis=v, driver_side='1', M='4', L='12', style='counterbore', replaced=r) for k, a, b, r, v, x, y, z in (('T1', '1', '2', '', 'z', '10', '50', '0'), ('T2', '1', '4', '', 'z', '65', '50', '0'), ('T3', '2', '9', 'yes', 'x', '30', '40', '90'), ('T4', '2', '9', 'J001', 'x', '30', '65', '100'))],
        f'Machines/{m}/brackets.csv': [
            row('1', 'screws of the machine parts', 'Plate', 'Post', '1 x M4x12', '1.6', 'from below', 'screwdriver', '(10, 50, 0)', ''),
            row('2', 'screw on', 'J001', 'Post', '1 x M5x16', '4.8', 'from the right (towards -x)', 'screwdriver', '(30, 35, 100)', ''),
            row('3', 'screw on', 'rail of Z drive', 'J001', '1 x M3x12', '1.0', 'from the right (towards -x)', 'hand key', '(36, 50, 30)', ''),
            row('4', TOGETHER, 'Z drive', '', '', '', '', '', '', ''),
            row('5', 'screw on', 'Slide', 'carriage of Z drive', '1 x M2x6', '0.2', 'from the right (towards -x)', 'screwdriver', '(60, 50, 70)', ''),
            row('6', 'screws of the machine parts', 'Plate', 'Lid', '1 x M4x12', '1.6', 'from below', 'screwdriver', '(65, 50, 0)', ''),
            row('7', 'screw on', 'J001', 'Post', '1 x M4x12', '1.6', 'from the right (towards -x)', 'hand key', '(30, 65, 100)', 'parts of the machine: joints.csv, screws.csv. Then two dowels 5 mm, drilled and reamed through both'),
            row('8', NOW, 'motor of Z drive', 'Post', '', '', '', '', '', ''),
        ],
        'FirstLine/Making/parts.csv': [dict(part=p, place=m, pieces='1', material='EN AW-6082', drawing=f) for p, f in [(f'{m}_00{i}', 'test.pdf') for i in (1, 2, 3, 4)] + [('J001', 'test.pdf'), ('TEST_plate', 'test.pdf')]],
        'data/sheets.csv': [dict(part=p, file='test.pdf', page=str(i)) for i, p in enumerate([f'{m}_00{i}' for i in (1, 2, 3, 4)] + ['J001', 'TEST_plate'], 1)],
        'Stages/adapters.csv': [dict(machine=m, no='J001', item='Z drive', to='Post', volume_cm3='40', material='aluminium', role='rail', joint='planned holes', size='10x40x120', solid='clean')],
        'Stages/stageparts.csv': [dict(name='TEST_plate', axis='TEST/Z1', item='Z drive', role='motor plate', kg='0.1', note='')],
        'Stages/fixings.csv': [dict(machine=m, M=a, length=b, clear_part=c, thread_part=d, along='x', x=x, y=y, z=z) for a, b, c, d, x, y, z in (('5', '16', 'J001', 'Post', '30', '35', '100'), ('3', '12', 'rail of Z drive', 'J001', '36', '50', '30'), ('2', '6', 'Slide', 'carriage of Z drive', '60', '50', '70'))],
        'Stages/one_piece.json': [['J001', 'J002']],
        'Parts/mechanics.csv': [dict(machine=m, axis='TEST/Z1', item='Z drive', role=r, part_number=n, quantity='1', made_here='', detail=d, note='') for r, n, d in (('rail', 'MGN9 rail 120 mm', ''), ('carriage', 'MGN9C carriage', ''), ('belt', 'CDTC-P1-S3M-100-150', 'closed, S3M, centre distance 45 mm'))],
        'FirstLine/Electrical/drives.csv': [dict(machine=m, axis='TEST/Z1', motor_label='TEST/Z1 Z drive', motor='CS-42', kit='42CME06', brake='')],
        'FirstLine/order.csv': [dict(item=i, what='', part_number='') for i in ('MGN9 rail 120 mm', 'MGN9C carriage', 'CDTC-P1-S3M-100-150', 'CS-42', '42CME06', 'M4x10', 'FX29')],
        'inputs/unit_places.csv': [],
        'Units/units.json': [],
        'Units/feeds.json': [],
    }  # fmt: skip
    return m, X, T


def test():
    """Each fault has to be noticed, and the good machine has to pass."""
    import contextlib
    import copy

    m, _, T = made_up()
    missed, n = [], 0
    text = lambda rows: [{k: str(v) for k, v in r.items()} for r in rows]

    @contextlib.contextmanager
    def tables(change=None):
        Y = copy.deepcopy(T)
        if change:
            change(Y)
        OVERRIDE.clear()
        OVERRIDE.update(Y)
        sheet_index.cache_clear()
        try:
            yield
        finally:
            OVERRIDE.clear()
            sheet_index.cache_clear()

    def built():
        X = made_up()[1]
        if len(OVERRIDE['Stages/adapters.csv']) > 1:  # undo.py takes the names of fixings.csv
            X.J = {
                tuple('J002' if i == 3 and k[2] == 'rail of Z drive' else v for i, v in enumerate(k)): q
                for k, q in X.J.items()
            }
        rows, fact = make(m, X)
        return text(rows), fact

    def expect(what, word, change=None, spoil=None, raw=False, good=False):
        nonlocal n
        n += not good
        try:
            with tables(change if not raw else None):
                rows, fact = built()
                if raw:
                    OVERRIDE.clear()
                    Y = copy.deepcopy(T)
                    change(Y)
                    OVERRIDE.update(Y)
                    sheet_index.cache_clear()
                if spoil:
                    rows = spoil(rows) or rows
                    for i, r in enumerate(rows):
                        r['step'] = str(i + 1)
                bad = errors(m, rows, fact)
        except Fault as e:
            bad = [str(e)]
        if bad if good else not any(word in b for b in bad):
            missed.append(f'{what}: expected "{word}", found {bad[:3] or "nothing"}')

    with tables():
        rows, fact = built()
        bad = errors(m, rows, fact) + [str(b) for b in fact['bad']] + [str(b) for b in fact['moved']]
    if bad:
        missed.append(f'the good machine does not pass: {bad[:4]}')
    B, P, S = f'Machines/{m}/brackets.csv', 'FirstLine/Making/parts.csv', f'Machines/{m}/screws.csv'
    at = lambda rows, **k: next(i for i, r in enumerate(rows) if all(r[a] == b for a, b in k.items()))

    def put(**k):
        """Changes fields of the first row that fits. where: what to look for."""
        where = k.pop('where')
        return lambda rows: rows[at(rows, **where)].update(k)

    def drop(**k):
        return lambda rows: rows.pop(at(rows, **k)) and None

    def twice(**k):
        return lambda rows: rows.insert(at(rows, **k), dict(rows[at(rows, **k)]))

    def shift(where, to):
        def f(rows):
            r = rows.pop(at(rows, **where))
            rows.insert(at(rows, **to), r)

        return f

    joint = dict(do=TOGETHER)
    whole = dict(do='drive complete')
    step = lambda i, **k: lambda Y: Y[B][i].update(k)
    U_, W_ = 'Units/units.json', 'inputs/unit_places.csv'
    guide = dict(name='TEST_guide', machine=m, axis='', item='Guide', group='z', free=False, why='', replaces=[], holes=['Slide'], boxes=[], small={'M4x10': 2}, notes=[])  # fmt: skip
    unit = lambda **k: lambda Y: Y[U_].append(dict(guide, **k))
    into = dict(do=PUT)
    expect('a unit that goes onto the slide', '', unit(), good=True)
    expect('a unit that goes nowhere', 'nobody knows where the unit TEST_guide goes', unit(holes=[]))
    expect('a unit on a part that never comes', 'no step brings in what these units', unit(holes=['Shelf']))
    expect('a place that a person names', '', lambda Y: [unit(holes=[])(Y), Y[W_].append(dict(machine=m, unit='unit TEST_guide', onto='Slide', body='', note=''))], good=True)  # fmt: skip
    expect('a unit laid aside by intent', '', lambda Y: [unit(holes=[])(Y), Y[W_].append(dict(machine=m, unit='unit TEST_guide', onto='-', body='', note='spare'))], good=True)  # fmt: skip
    expect('a finished unit that stays on the bench', 'no step puts it into the machine', unit(), drop(**into))
    expect('a unit before the part that carries it', 'before that is there', unit(), lambda rows: rows.insert(at(rows, group='machine'), rows.pop(at(rows, **into))))  # fmt: skip
    expect('a unit that names another carrier', 'before that is there', unit(), put(where=into, onto='Shelf'))
    expect('a small part that nobody orders', 'the order has no such part', unit(small={'M4x11': 2}))
    expect('a rail that nobody orders', 'the order has no such part', lambda Y: Y['FirstLine/order.csv'].pop(0))
    body = lambda axis: lambda Y: Y[f'Machines/{m}/purchased.csv'].append(dict(item='9', maker='', name='Plunger', role=f'axis {axis}', vendor_part=SPACE + ' 42CME08 with brake'))  # fmt: skip
    expect('a body of the plan whose drive does the work', '', body('TEST/Z1'), good=True)
    expect('a body of the plan that nothing drives', 'no drive does its work', body('TEST/Y9'))
    expect('an unknown word in do', 'I do not know what to do with "weld it on"', step(1, do='weld it on'))
    expect('a missing column', 'has no column driver', lambda Y: [r.pop('driver') for r in Y[B]])
    expect('a row without screws', 'has no screws', step(1, screws=''))
    expect('a row without torque', 'no torque', step(1, torque_Nm=''))
    expect('screws that nobody can read', 'cannot read the screws', step(1, screws='four M5'))
    expect('a drive that does not exist', 'no drive has that name', step(3, part='Y drive'))
    expect(
        'a drive with screws where it is put together',
        'has no screws and nothing to go onto',
        step(3, screws='1 x M3x8'),
    )
    expect('no body for a part', 'no body for', step(1, onto='Pillar'))
    expect('a live screw without a row', 'has no row for the 1 screws', lambda Y: Y[B].pop(5))
    expect('the screw of a bracket on old holes has no row', 'has no row for the 1 screws of', lambda Y: Y[B].pop(6))
    expect(
        'the screw of a bracket on old holes is not in the list',
        'brackets.csv step 7 (screw on) is not in the list',
        None,
        drop(screw_rows='brackets 7'),
    )
    expect(
        'the same screw is missing in the sum',
        'screws in all: M4x12 2 instead of 3',
        None,
        drop(screw_rows='brackets 7'),
    )
    expect(
        'the screw of a bracket on old holes twice in the list',
        'screws in all: M4x12 4 instead of 3',
        None,
        twice(screw_rows='brackets 7'),
    )
    expect(
        'the screw of a bracket on old holes twice in brackets.csv',
        'screws in all: M4x12 4 instead of 3',
        lambda Y: Y[B].insert(7, dict(Y[B][6], step='9')),
    )
    F = 'Stages/fixings.csv'
    double = lambda Y: Y[F].append(dict(Y[F][0], M='4', length='12', y='65'))
    expect('one screw in both files is one screw', '', double, good=True)
    expect(
        'a screw in both files, and twice in the list',
        'screws in all: M4x12 4 instead of 3',
        double,
        twice(screw_rows='brackets 7'),
    )
    expect(
        'a second screw at another place of the same bracket',
        'has no row for the 1 screws',
        lambda Y: Y[F].append(dict(Y[F][0], M='4', length='12', y='55')),
    )
    expect('the dowels are lost', 'dowels: 5 mm 0 instead of 2', None, drop(do=DOWEL))
    expect(
        'the dowels before the screws',
        'the dowels go in before the joint holds',
        None,
        shift(dict(do=DOWEL), dict(screw_rows='brackets 7')),
    )
    expect('other dowels in the note', 'joints.csv has', step(6, note='Then three dowels 5 mm, drilled'))
    glue3 = 'glue only, two 3 mm dowel pins drilled through both after curing where the face is 10 mm or wider. '
    joint8 = lambda note: lambda Y: Y[B][7].update(do='glue in the machine', note=note)
    expect('the dowels of a glued joint', '', joint8(glue3 + 'Face 14x48 mm'), good=True)
    expect(
        'they are lost',
        'dowels: 3 mm 0 instead of 2',
        joint8(glue3 + 'Face 14x48 mm'),
        drop(do=DOWEL, item='dowel pin 3 mm'),
    )
    expect('no face for them', 'the note has no face', joint8(glue3))
    expect('dowels that nobody can read', 'cannot read the dowels', joint8('with dowels'))
    expect('the row put together now is lost', 'brackets.csv step 8', None, drop(do=NOW))
    expect(
        'one block made as two',
        'Nothing joins them',
        lambda Y: [
            Y[P].append(dict(Y[P][4], part='J002')),
            Y['Stages/adapters.csv'].append(dict(Y['Stages/adapters.csv'][0], no='J002')),
            Y['data/sheets.csv'].append(dict(Y['data/sheets.csv'][4], part='J002')),
        ],
    )
    A = 'Stages/adapters.csv'

    def block(Y, solid='one part with J001', size=''):
        """J002 is milled together with J001: the slide of the rail stands on it in brackets.csv."""
        Y[A].append(dict(Y[A][0], no='J002', size=size, solid=solid, volume_cm3='10', joint='same piece'))
        Y[B][2].update(onto='J002', note='J002 is one part with J001')
        Y[F][1].update(thread_part='J002')

    expect('a bracket that is one part with another one', '', block, good=True)
    expect(
        'such a bracket as a part of its own',
        'J002 is a place on J001 and no part of its own',
        block,
        lambda rows: rows.insert(
            at(rows, item='J001') + 1, dict(rows[at(rows, item='J001')], part='bracket J002 (rail)', item='J002')
        ),
    )
    expect('a bracket without a size', 'names no part that is made', lambda Y: block(Y, solid='clean'))
    expect(
        'one part with a bracket that does not exist',
        'names no part that is made',
        lambda Y: block(Y, solid='one part with J009'),
    )
    expect(
        'the part that is made is lost',
        'made part: J001 0 instead of 1',
        block,
        put(where=dict(item='J001'), pieces=''),
    )
    expect(
        'a mark that is no bracket',
        'That is no bracket',
        lambda Y: [r.update(replaced='J099') for r in Y[f'Machines/{m}/joints.csv'] if r['replaced'] == 'J001'],
    )
    expect('lists of the old form', 'has the old form', lambda Y: [r.pop('tool') for r in Y[B]])
    expect(
        'a ghost screw that came alive',
        'has no row for the 1 screws',
        lambda Y: [
            r.update(replaced='') for k in (S, f'Machines/{m}/joints.csv') for r in Y[k] if r['replaced'] == 'yes'
        ],
    )
    expect('a torque above the value for steel', 'a thread in steel may get', step(1, torque_Nm='9'))
    expect(
        'a post called loose that the order screws on',
        '',
        lambda Y: [
            r.update(role='loose tool or test piece') for r in Y[f'Machines/{m}/parts.csv'] if r['name'] == 'Post'
        ],
        good=True,
    )
    for what, k, want in (
        ('screws of the rail with the torque of the maker', {}, 1.86),
        ('the same torque on another screw', dict(screw_rows='small parts'), None),
        ('the same torque on the ball nut', dict(note='flange of the ball nut onto its block'), None),
        ('a rail screw that may be stainless', dict(screws='24 x M3x12'), None),
    ):
        n += want is None
        got = rail_torque(dict(dict(screws='24 x M3x8', screw_rows='rails and nuts', note='rail onto its bar, x'), **k))
        if got != want:
            missed.append(f'{what}: {got} and not {want}')
    expect(
        'the lid in front of the last screw',
        'is in the way',
        None,
        lambda rows: rows.insert(at(rows, screw_rows='brackets 5'), rows.pop(at(rows, screw_rows='brackets 6'))),
    )
    expect(
        'a drive complete before it is put together', 'complete before it is put together', None, shift(whole, joint)
    )
    expect(
        'a drive complete before its parts are on',
        'complete before all its parts are on',
        None,
        shift(whole, dict(do='put the belt on')),
    )
    expect('a drive never complete', 'called complete 0 times', None, drop(**whole))
    expect('the row that puts the drive together is lost', 'is put together 0 times', None, drop(**joint))
    expect('a drive put together without its belt tension', 'without its belt tension', None, put(where=joint, belt=''))
    expect(
        'a drive put together without its parts',
        'without its parts or its drawing',
        None,
        put(where=joint, with_parts=''),
    )
    expect(
        'a drive put together without its drawing',
        'without its parts or its drawing',
        None,
        put(where=joint, drawing=''),
    )
    expect(
        'a whole drive that goes in too early',
        'goes in before it is complete',
        lambda Y: Y[B].pop(3),
        lambda rows: rows.append(rows.pop(at(rows, **whole))),
    )
    expect('a belt without tension', 'belt without its tension', None, put(where=dict(do='put the belt on'), belt=''))
    expect('a made part lost', 'made part: TEST_004 0 instead of 1', None, put(where=dict(item='TEST_004'), pieces=''))
    expect('a made part twice', 'made part: TEST_003 2 instead of 1', None, twice(item='TEST_003'))
    expect(
        'one more piece to make', 'made part: TEST_002 1 instead of 2', lambda Y: Y[P][1].update(pieces='2'), raw=True
    )
    expect(
        'a bought part lost', 'bought part: MGN9C carriage 0', None, put(where=dict(item='MGN9C carriage'), pieces='')
    )
    expect('a screw row lost', 'is not in the list', None, drop(screw_rows='brackets 6'))
    expect(
        'one screw too many',
        'screws in all: M5x16 2 instead of 1',
        None,
        put(where=dict(screw_rows='brackets 2'), screws='2 x M5x16', screw_pieces='2'),
    )
    expect(
        'the wrong screw',
        'screws of brackets.csv step 2',
        None,
        put(where=dict(screw_rows='brackets 2'), screws='1 x M5x20'),
    )
    expect('no tool', 'without a tool', None, put(where=dict(screw_rows='brackets 1'), tool=''))
    expect(
        '0.2 Nm with a big tool',
        '0.2 Nm with a',
        None,
        put(where=dict(screw_rows='brackets 5'), tool='torque screwdriver 0.3 to 1.2 Nm, hex bit 1.5 mm'),
    )
    expect('no side', 'from which side', None, put(where=dict(screw_rows='brackets 1'), side=''))
    expect('no page', 'has no page', None, put(where=dict(item='J001'), page=''))
    expect('40 kg without a crane', '40.', None, put(where=dict(item='TEST_001'), lift=''))
    expect(
        'glue without its time', 'glue without its time', None, put(where=dict(item='J001'), do='glue', glue='epoxy')
    )
    expect(
        'a bracket that takes a screw too early',
        'takes a screw before it is there',
        None,
        lambda rows: rows.insert(0, dict(rows[at(rows, screw_rows='brackets 2')], pieces='', item='')),
    )
    # our own motors: lists that fit just what the motor cell makes, then each with one fault
    made = {r['motor']: int(float(r['pieces'])) - int(float(r['for_the_cells'] or 0)) for r in table('FirstLine/Making/own_motors.csv', 'motor', 'pieces', 'for_the_cells')}  # fmt: skip
    good = [dict(step=str(i), item=f'own {k}', pieces=str(made[k])) for i, k in enumerate(OWN_KINDS, 1) if made.get(k)]
    more = lambda item: [*good, dict(step='99', item=item, pieces='1')]
    if own_count({'TEST': good}):
        missed.append(f"own motors, no fault planted: {own_count({'TEST': good})}")
    for what, L in (
        ('one motor too few', [dict(good[0], pieces=str(int(good[0]['pieces']) - 1)), *good[1:]]),
        ('one motor too many', more('own M42B')),
        ('a bought actuator that ours replaces', more('Actuonix L12-30-50-12-I')),
        ('a bought step motor that ours replaces', more('42CME06')),
        ('the control board that nobody needs', more('LAC')),
        ('a bought gear motor that ours replaces', more('label roll motor')),
    ):
        n += 1
        if not own_count({'TEST': L}):
            missed.append(what)
    if own_count({'TEST': more('Actuonix L12-50-50-12-I')}):
        missed.append('own motors: the actuator with 50 mm that stays bought is called a fault')
    # the frame: its real list, then with each fault
    global numbers
    real, steps = numbers, lambda: text(frame())
    R = steps()
    if bad := errors('frame', R):
        missed.append(f'frame, no fault planted: {bad[0]}')
    post = next(j['key'] for j in table('Frame/joints.csv', 'key', 'name_a') if j['name_a'].startswith('Tunnel riser'))
    try:
        numbers = lambda: {k: f'{int(k) + 1:03d}' if k.isdigit() else v for k, v in real().items()}  # noqa: E731
        wrong = steps()
    finally:
        numbers = real
    for what, L in (
        ('the number of a part is its place in the list plus one', wrong),
        ('a step for a post that the first line does not have', [*R, dict(R[-1], screw_rows=f'joint {post}')]),
        ('a joint of the frame is forgotten', [r for r in R if r['screw_rows'] != 'joint FRAME-42-503']),
    ):
        n += 1
        if not errors('frame', L):
            missed.append(what)
    print(f'{n} faults planted, {n - len(missed)} noticed')
    [print('MISSED', t) for t in missed]
    return not missed


def link(m, say=False):
    """The README of the machine names this list first. release.py writes that README without it. say: only look."""
    p = H / f'Machines/{m}/README.md'
    t = p.read_bytes().decode('utf-8')  # bytes: some of these files have the line ends of Windows, and keep them
    there = f'](../../FirstLine/Assembly/{m}.csv)' in t
    a = '[Assembly sequence](sequence.csv)'
    if not say and not there:
        if t.count(a) != 1:
            raise Fault(f'Machines/{m}/README.md does not name sequence.csv once')
        p.write_bytes(
            t.replace(a, f'**[To assemble it, follow this list](../../FirstLine/Assembly/{m}.csv)** · {a}').encode(
                'utf-8'
            )
        )
    return there


def main(a):
    if '--test' in a:
        return 0 if test() else 1
    names = [x for x in a if not x.startswith('-')] or places()
    if '--check' in a or '--play' in a:
        bad = check(names, '--play' in a)
        [print(t) for t in bad]
        print(f'{len(names)} assembly lists, {len(bad)} faults')
        return 1 if bad else 0
    stay = 0
    for m in names:
        if m == 'frame':
            write(m, frame())
            continue
        rows, fact = make(m)
        write(m, rows)
        link(m)
        if '--no-pictures' not in a:
            pictures(m, rows, fact)
        for t in replay(disk(m), fact):
            print(f'{m}: {t}')
            stay += 1
        print(
            f"{m}: {len(rows)} steps, {len(fact['moved'])} elsewhere than in brackets.csv, {sum(g[2] for g in fact['gaps'])} screws without a row there"
            + ('' if fact['new'] else f", old form, {fact['unsure']} brackets on old holes that nobody can tell"),
            flush=True,
        )
    if all(disk(m) for m in places()):
        (OUT / 'README.md').write_text(readme([summary(m, disk(m)) for m in places()]), encoding='utf-8', newline='\n')
    return 1 if stay else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
