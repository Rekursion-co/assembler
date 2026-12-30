"""Puts the work of the long mill on its bed, load by load. Writes data/loads_of_the_bed.csv, data/sheet.csv, data/parts_in_reach.csv and data/reach.csv.

python design/LongMill/src/plan.py [--check | --test]. Needs data/work.csv of work.py, data/near_sides.csv of bed.py, data/room.csv of design/Mill/src/space.py and data/proof.csv of
`verify mill proof long`. sides.csv says which side of a part comes before which one. Without a row there outlines come before holes.
A part belongs to the long mill only if it can make all its sides. A load holds one metal and needs no more cutters than the disc holds.
Each piece has a number, lies in one place only, and each of its sides comes in a later load than the one before (finding F214). data/sheet.csv says which piece goes where, and in which load it comes back.
The spindle is wider than the gap between two blanks. So before a blank gets its place, the bodies of the spindle look with every cutter at all blanks and clamps beside it, and at the ends of the axes.
Every clamp gets its place: data/bed_clamps.csv for the strips of the bed, data/pallets.csv and data/clamps.csv for the pallets, as in the mill cell.
Control/bedfits.py is asked too, with the functions of the control program: does the probe find this blank and its neighbours, and do the angle heads pass what stands beside a bar?
The spindle does not come down to thin blanks with a short cutter. These stand on second strips, 30 mm higher, and share no load with high ones (finding F211).
Four kinds of load:
bed: blanks beside each other on the strips, their long sides along the bed. Small ones stand on pallets of the mill cell.
vice: like bed, but in two vices. Three strips come off for them.
end: bars side by side. Their ends stand free, so that an angle head comes at them from the front and from the back.
pit: one tall base, the last plate of the table is out.
"""

import collections
import csv
import functools
import itertools
import math
import pathlib
import re
import sys

import bed

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
MILL = HOME.parent / 'Mill'
POCKETS = 15
BARS = (1370.0, 3524.0)  # where bars may stand whose ends are drilled, from program.py
FRONT = 1192.0  # where the other blanks begin, WORK in machine.py
# free length between two rows of bars, as program.py plays it: an angle head has a drill at both ends, so it is as long beside one end of a bar as between two. NUT 54, 12 mm of air
TIP = 2 * (54.0 + max(float(r['out']) for r in csv.DictReader(open(HOME / 'inputs/heads.csv', encoding='utf-8')))) + 12


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with open(HOME / 'data' / name, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


P = {r['name']: float(r['value']) for r in table(MILL / 'inputs/process.csv')}
P |= {r['name']: float(r['value']) for r in table(HOME / 'inputs/process.csv')}
PROOF = {r['program']: r for r in table(HOME / 'data/proof.csv')}
KG = dict(steel=7.85e-6, soft=2.75e-6)
S = bed.S
sys.path[:0] = [str(MILL / 'src'), str(HOME.parent / 'Control')]
import bedfits  # noqa: E402
import ends as heads_of  # noqa: E402
import space  # noqa: E402


def planner(name, under):
    """The planner of the pallets, with the programs and cutters of this mill. under: mm by which a blank on a pallet stands higher than one on the strips."""
    m = bed.load(name, MILL / 'src/plan.py')
    m.CELL, m.UNDER = 'LongMill', under
    m.FLANKS = {k: dict(r, thicker=0, long=r['long'] if r['read'] == '1' else '', short=r['short'] if r['read'] == '1' else '') for k, r in bed.NEAR.items()}  # fmt: skip
    m.TALL_ROOM = m.LOW = 1e9  # no store and no arm here
    m.P['clamp_N'] = P['clamp_N']
    m.FINDS = lambda rows: not unseen(rows, under - LIFT)
    return m


LIFT = 25.0  # mm, a pallet with its board on the strips instead of the board of a strip
PALLETS = {up: planner(f'mill_plan_{up:g}', LIFT + up) for up in (0.0, S['riser_high'])}
cell = PALLETS[0.0]
TUBES = {f'Frame_{r["no"]}': float(r['kg']) for r in table(HOME.parent / 'Frame/light.csv')}  # hollow


def level(cutters, high, base=0.0):
    """On which strips a blank can stand: (0, 30) for both, (30,) if a cutter does not come down to it, (0,) if it is too high. base: what a pallet lifts it."""
    up, tip = S['riser_high'], lambda q: 30 + OUT[q] + base  # noqa: E731
    low = [q for q in cutters if tip(q) + max(-P['through'], high - REACH[q]) < P['nose_low']]
    fits = base + high <= P['riser_blank'] and all(base + high + up + OUT[q] <= P['tall'] for q in cutters)
    if low and not fits:
        sys.exit(f'{high} mm high, too deep for {low} and too high for a second strip')
    return (up,) if low else (0.0, up) if fits else (0.0,)


def over(r, base=0.0):
    """Do all cutters of this side pass over its blank, on the lowest strips on which it can stand? base: what a pallet lifts it."""
    cut, high = [q.split(':')[0] for q in r['cutters'].split()], float(r['z'])
    return base + level(cut, high, base)[0] + high <= flies(frozenset(cut))


def why_not(r):
    """The reason why the long mill cannot take this side, or nothing."""
    if SIDES.get(r['program'], {}).get('where'):
        return SIDES[r['program']]['where']
    if r['hand'] in ('too big', 'too slim to hold', 'cutter too long over so high a blank'):
        return r['hand']
    if r['stands'] == 'hand':
        return ''
    if r['stands'] == 'bed' and float(r['seconds']):
        if float(r['z']) > P['high']:  # the carriage and the ball of the probe would not pass it
            return 'too big'
        if not over(r):
            return 'cutter too long over so high a blank'
    if float(r['seconds']) == 0:
        # a side with holes by hand only never comes on the bed
        return 'nothing to cut' if r['kind'] == 'holes' else 'no cutter reaches it'
    if r['kind'] == 'outline':  # what the second reader saw
        saw = PROOF[r['program']]
        if saw['faults'] or float(saw['over_mm3']) > 5:
            return 'its program failed the test'
        if float(saw['left_mm3']) > max(20, 0.03 * float(saw['cut_mm3'])):
            return 'metal stays behind'
    return ''


LEFT, YS = S['left'] + S['start'], FRONT  # x of the spindle and y of the machine where the first blank begins
ENDS = {r['axis']: (float(r['low']), float(r['high'])) for r in table(HOME / 'data/axes.csv')}
VICE, PIT = 'only a vice holds it', 'only the pit holds it'
PROBED = 30.0  # mm from an end that gets holes: the probe touches a long side of the bar there, so no clamp may stand in its way
BESIDE = 14.0  # mm of air that the probe needs there
AIR = 8.0  # mm that a blank moves on while the spindle still meets something beside it. A groove of the strips
ROOM = space.room('LongMill')
SIDES = {r['program']: r for r in table(HOME / 'data/sides.csv')} if (HOME / 'data/sides.csv').exists() else {}
HALF = (1.0, 0.0), (1.0, 0.0)  # (holes, mm along the bar up to which this half goes, 0: the middle)
HALVES = {}  # {program: the same for a bar that is longer than the bed}
if (HOME / 'data/halves.csv').exists():
    for r in table(HOME / 'data/halves.csv'):
        HALVES.setdefault(r['program'], list(HALF))[int(r['half']) - 1] = float(r['holes']), float(r['to'] or 0)
BLOCKS = {r['program']: [n for n, _ in space.blocks(r)] for r in table(HOME / 'data/room.csv')}


def lies(size, turn):
    """Way of a point of a program, seen from the left front corner of its blank. turn: 0 as the program has it, 90 with its x along the bed, 180 and 270 the same end for end."""
    x, y = size
    return {0: lambda u, v: (u, v), 90: lambda u, v: (y - v, u), 180: lambda u, v: (x - u, y - v), 270: lambda u, v: (v, x - u)}[turn]  # fmt: skip


@functools.cache
def reach(program, size, turn, under, long=0.0):
    """Within which rectangle of the bed the corner of this blank may stand, or words why there is none. The bridge is the same everywhere along the bed,
    so along it the ends of its axis count, and not how far program.py has played this cutter. long: a blank that is turned end for end gets its holes only up to here now (mm), and the others when it lies the other way round.
    """
    to, out, m = lies(size, turn), [-9e9, -9e9, 9e9, 9e9], space.moves('LongMill')
    ys = [v + space.module('LongMill', 'program').YS for v in ENDS['Y']]
    for c, L in ROOM[program][1].items():
        low = min(q[0] for q in L) + under
        if low < 1.0 - S['board'] - 0.01:
            return f'{c} comes {-low:.1f} mm below the blank'
        if low < space.nose_low('LongMill') - m.long[c]:
            return f'{c} is too short for so thin a blank'
        R = m.rooms.get(c) or m.rooms['E10']
        for q in (space.nb.laid(q, to) for q in L):
            if long and q[2] > long:
                continue
            if long:
                q = *q[:4], min(q[4], long)
            out = [
                max(out[0], R[0] - q[1]),
                max(out[1], ys[0] - q[2]),
                min(out[2], R[3] - q[3]),
                min(out[3], ys[1] - q[4]),
            ]
    if out[0] > out[2] + 1e-6 or out[1] > out[3] + 1e-6:
        return 'an axis ends before the hole or the edge'
    return out[0] - LEFT, out[1] - YS, out[2] - LEFT, out[3] - YS


@functools.cache
def hits(program, size, turn, under, box, own=False):
    """Would the spindle hit a body that stands so beside the corner of this blank? box: x0, y0, x1, y1, top over the board of the strips.
    own: a clamp of this blank. Where the cutter itself passes stands to the millimetre in data/near_sides.csv, and seat() keeps clamps away from there. data/room.csv only knows rectangles,
    so it would forbid a finger between two holes. It is asked for all that is wider than the cutter. near_sides.csv counts each hole as wide as C10 that marks it, with its shank of 10 mm.
    """
    words = space.meets('LongMill', (program, lies(size, turn), under), [('beside', *box)])
    slim = lambda w: ': cutter ' in w or ': shank ' in w and space.moves('LongMill').cutters[w.split(' on ')[0]][4] <= bed.flanks.POINT / 2  # fmt: skip  # noqa: E731
    return any(not (own and slim(w)) for w in words)


@functools.cache
def flies(cutters):
    """The highest blank over which all these cutters still pass on their way, and over which program.py has played them."""
    m = space.moves('LongMill')
    return min((space.flies('LongMill', c) for c in cutters if c in m.rooms), default=9e9)


def ups(s, base=0.0):
    """On which strips this blank can stand: 0 on the strips, 30 on second ones. base: what a pallet lifts it."""
    under = {up: base + up - s['below'] for up in level(s['cut'], s['high'], base)}
    return tuple(
        up for up, q in under.items() if not isinstance(reach(s['program'], s['size'], s['turn'], q, s['twice']), str)
    )


def tasks(s, x, y, up):
    """[(program, size, turn, its underside over the board, x, y)] of all that is cut on this blank or pallet at this place."""
    if 'no' not in s:
        return [(s['program'], s['size'], s['turn'], up - s['below'], x, y)] if s['looks'] else []
    return [(t['program'], t['size'], t['turn'], LIFT + up - t['below'], x + t['at'][0], y + t['at'][1]) for t in s['sides']]  # fmt: skip


def bodies(s, x, y, on, up):
    """[(x0, y0, x1, y1, top over the board)] of a blank or pallet at this place and of the clamps that hold it."""
    if 'no' in s:
        out = [(x + a, y + b, x + c, y + d, up + top) for a, b, c, d, top in s['stand']]
    else:
        out = [(x, y, x + s['a'], y + s['b'], up + s['high'])]
    kind, wide = s['how'][0], S['block_wide'] / 2
    for c in on:
        if kind == 'block':
            top = up + S['block_high'] - S['board']
            out += [(x - S['block_deep'], c - wide, x, c + wide, top), (x + s['a'] + S['play'], c - wide, x + s['a'] + S['play'] + S['block_deep'], c + wide, top)]  # fmt: skip
        elif kind == 'finger':
            half, lip, top = S['strip_wide'] / 2, S['finger_wide'] / 2, up + s['high'] + S['finger_high']
            out += [(x - S['finger_out'], c - half, x - 1, c + half, top), (x + s['a'] + 1, c - half, x + s['a'] + S['finger_out'], c + half, top),
                    (x - 1, c - lip, x + S['finger_lip'], c + lip, top), (x + s['a'] - S['finger_lip'], c - lip, x + s['a'] + 1, c + lip, top)]  # fmt: skip
    return out


def tops(s, x, y, up):
    """The blanks alone, without what holds them."""
    if 'no' not in s:
        return [(x, y, x + s['a'], y + s['b'], up + s['high'])]
    return [(x + a, y + b, x + c, y + d, up + top) for i, (a, b, c, d, top) in enumerate(s['stand']) if i not in s['bars']]  # fmt: skip


def boxes(s, up):
    """held_by() in words: `x0:y0:x1:y1:top`."""
    if s['held'] == 'vice' or s['stands'] == 'pit':
        return ''
    return ' '.join(':'.join(f'{round(v, 2):g}' for v in b) for b in held_by(s, *s['at'], s['strips'], up))


def clear(T, B, own=False):
    """Does the spindle pass all these bodies while it does these tasks? own: they are the clamps of the blank. What stands further away than the spindle is wide needs no look."""
    for program, size, turn, under, x, y in T:
        a, b = size if turn in (0, 180) else size[::-1]
        for x0, y0, x1, y1, top in B:
            if x0 < x + a + 130 and x1 > x - 130 and y0 < y + b + 130 and y1 > y - 130:
                if hits(
                    program, size, turn, under, tuple(round(v, 2) for v in (x0 - x, y0 - y, x1 - x, y1 - y, top)), own
                ):
                    return False
    return True


def beside_ends(s, x, y):
    """Where the probe needs air beside a bar whose ends are drilled: [(x0, y0, x1, y1)]."""
    if s['stands'] != 'end':
        return []
    far, free = y + s['b'], probed('+' in s['program'], s['b'])
    return [
        (x - BESIDE, a, x + s['a'] + BESIDE, b)
        for a, b in [(far - PROBED, far)] * bool(free[1]) + [(y, y + PROBED)] * bool(free[0])
    ]


def turned_pallet(rows):
    """(sides with their places, the bodies, which of these are bars) of a pallet. Its long side lies along the bed, its front on the right."""
    sides, stand, bars, wide = [], [], [], cell.B['wide']
    for row in rows:
        for q in row['sides']:
            x, y = wide - row['v'] - q['b'], q['u']
            sides.append(q | dict(a=q['b'], b=q['a'], at=(x, y), turn=180 if q['turned'] else 90))
            stand.append((x, y, x + q['b'], y + q['a'], LIFT + q['high']))
        front = row['v'] + cell.behind(row['deep'])
        d, top = (cell.B['long'] - cell.B['bar_long']) / 2, LIFT + cell.B['bar_high'] - cell.B['board']
        bars.append(len(stand))
        stand.append((wide - front, d, wide - front + cell.B['bar_deep'], cell.B['long'] - d, top))
    bars.append(len(stand))
    stand.append((wide - cell.B['stop_deep'], d, wide, cell.B['long'] - d, top))
    return sides, stand, bars


def as_seen(s, x, y, clamps):
    """This blank, or each one of a pallet, as Control/bedfits.py asks for it. clamps: [(x0, y0, x1, y1, top over the board)]."""
    one = lambda q, x, y, under: dict(program=q['program'], x=x, y=y, wide=q['a'], long=q['b'], high=q['high'], turn=q['turn'], under=under, half=1 + q['key'].endswith('#2'), clamps=[])  # fmt: skip  # noqa: E731
    out = [one(q, x + q['at'][0], y + q['at'][1], LIFT) for q in s['sides']] if 'no' in s else [one(s, x, y, 0.0)]
    out[0]['clamps'] = clamps
    return out


def held_by(s, x, y, on, up):
    """The clamps, bars and stops that hold this blank or pallet, as the spindle meets them: [(x0, y0, x1, y1, top over the board of the first strips)]."""
    B = bodies(s, x, y, on, up)
    n = len(s['stand']) if 'no' in s else 1
    return [b for i, b in enumerate(B[:n]) if i in s.get('bars', ())] + B[n:]


def refused(fits, new):
    """'' or why these blanks cannot lie on this bed together: the probe does not find one of them, or an angle head meets something."""
    trial = bedfits.Bed('end' if fits.ends else 'bed', fits.up)
    trial.blanks = list(fits.blanks)
    for b in new:
        trial.add(b)
    for b in new:
        if why := trial.refuses(b):
            return why
    return ''


def unseen(rows, up):
    """'' or why the probe does not find every blank of a pallet with these rows, with nothing beside it."""
    sides, stand, bars = turned_pallet(rows)
    y = P['behind']  # high ones lie there
    boxes = [(a, b + y, c, d + y, up + top) for i, (a, b, c, d, top) in enumerate(stand) if i in bars]
    return refused(bedfits.Bed('bed', up), as_seen(dict(no=0, sides=sides), 0.0, y, boxes))


def on_pallets(small):
    """Small blanks on pallets of the mill cell, by its own planner. Each pallet comes on the bed like one blank. All small sides of a part go on pallets of one height."""
    out = []
    for up, m in PALLETS.items():
        L = [s for s in small if s['base'] == up]
        discs = {k: m.fillings([s['cut'] for s in L if s['metal'] == k]) for k in sorted({s['metal'] for s in L})}
        for metal, _, p in m.pack(L, discs) if L else ():
            sides, stand, bars = turned_pallet(p.rows)
            i = len(out) + 1
            s = dict(program=f'pallet {i}', metal=metal, stands='bed', held='clamps', a=cell.B['wide'], b=cell.B['long'], high=LIFT + p.high, room=P['width'], along=P['length_holes'], cut=p.cut, heads=set(), kg=p.kg,
                     how=('block', 2), near=dict(below=[[], []], top=[[], []]), first=S['first'], gap=P['gap'], sides=sides, rows=p.rows, stand=stand, bars=bars, no=i, looks=True, twice=False, sized=sizes_of(sides), pieces={q['piece'] for q in sides})  # fmt: skip
            free = [v for v in (0.0, S['riser_high']) if v >= up and all(v in ups(q, LIFT) for q in sides)]
            s['up'] = tuple(v for v in free if v + s['high'] <= flies(frozenset(p.cut)))
            if not s['up']:
                sys.exit(f'{s["program"]} with {sides[0]["program"]} stands on no strips')
            out.append(s)
    return out


def sizes_of(sides):
    """The one size of reamer and boring head that these sides need. Two sizes of one kind never come together."""
    return {k: v for q in sides for k, v in q['sized'].items()}


class Load:
    """What lies on the bed at a time. It only takes what stands well there."""

    def __init__(self, stands, held, metal, up):
        self.stands, self.held, self.metal, self.up = stands, held, metal, up
        self.cutters, self.pieces, self.sized = set(), set(), {}
        self.rows, self.sides, self.bodies, self.tasks, self.probed = [], [], [], [], []
        self.deep, self.kg, self.vices, self.pallets, self.under, self.top = 0.0, 0.0, 0, 0, set(), 0.0
        self.set = collections.Counter()
        self.fits, self.why = (
            bedfits.Bed('end' if stands == 'end' else 'bed', up),
            '',
        )  # what the probe and the heads say, and why they refused the last blank
        self.late = False  # its pallets carry pieces of the load before, so the machine waits while a person fills them

    def may(self, s):
        """Everything but the place."""
        if self.sides and s['stands'] == 'pit':
            return False
        if s['pieces'] & self.pieces or self.kg + s['kg'] > P['kg_most'] and self.sides:
            return False
        if len(self.cutters | s['cut']) > POCKETS or any(self.sized.get(k, v) != v for k, v in s['sized'].items()):
            return False
        if s['held'] == 'vice' and self.vices >= P['vices'] or 'no' in s and self.pallets >= S['pallets']:
            return False
        return s['stands'] != 'bed' or s['held'] == 'vice' or max(self.top, self.up + s['high']) <= flies(frozenset(self.cutters | s['cut']))  # fmt: skip

    def place(self, s):
        """(row or nothing, x, (y, strips)): the first place where the blank is held and where the spindle meets nothing, or nothing."""
        side = P['vice_in'] if s['held'] == 'vice' else 0.0
        front = P['behind'] if s['stands'] == 'bed' and self.top_of(s) > P['usual_high'] else 0.0
        for row in (*self.rows, None):
            if row:
                x, start, last = row['x'] + bed.beside(max(row['how'], s['how'][0]), row['a']), max(front, row['y']), row['y'] + row['deep']  # fmt: skip
            else:
                x, start, last = side, self.deep + s['gap'] if self.rows else front, s['along']
            for _ in range(6):
                at, away = seat(s, start, last), 0
                while at and x + s['a'] <= s['room']:
                    if self.set[s['how'][0]] + pieces(s, row, at[1]) > S.get(s['how'][0] + 's', 1e9):
                        break  # no blocks or fingers left
                    if s['stands'] == 'end' and len(self.under | set(at[1])) > S['riser_strips']:
                        break
                    if self.free(s, x, *at):
                        return row, x, at
                    away += 1
                    if away > 5:
                        break
                    at = seat(s, at[0] + AIR, last)
                if s['held'] == 'vice' or s['stands'] != 'bed':
                    break
                x += AIR  # further to the right, where the row or the room below the bridge leaves it
        return None

    def top_of(self, s):
        """mm over the board of the first strips: the highest point of this blank or pallet and of what holds it."""
        return max(b[4] for b in bodies(s, 0.0, 0.0, [0.0], self.up))

    def free(self, s, x, y, on):
        if s['stands'] == 'bed' and any(q['stands'] == 'bed' and (cell.hides(a, b) or cell.hides(b, a)) for q in self.sides for a in tops(q, *q['at'], self.up) for b in tops(s, x, y, self.up)):  # fmt: skip
            return False
        T = tasks(s, x, y, self.up)
        for program, size, turn, under, u, v in T:
            R = reach(program, size, turn, under, s['twice'])
            if isinstance(R, str) or not (R[0] - 1e-6 <= u <= R[2] + 1e-6 and R[1] - 1e-6 <= v <= R[3] + 1e-6):
                return False
        B = bodies(s, x, y, on, self.up)
        own = B[1:] if 'no' not in s else B[len(s['stand']) :]
        for Z, L in (beside_ends(s, x, y), self.bodies), (self.probed, B):
            if any(
                b[0] < z[2] - 1e-6 and z[0] < b[2] - 1e-6 and b[1] < z[3] - 1e-6 and z[1] < b[3] - 1e-6
                for z in Z
                for b in L
            ):
                return False
        if not (clear(T, self.bodies) and clear(self.tasks, B) and clear(T, own, True)):
            return False
        self.why = refused(self.fits, as_seen(s, x, y, held_by(s, x, y, on, self.up)))
        return not self.why

    def put(self, s, row, x, at):
        y, on = at
        self.set[s['how'][0]] += pieces(s, row, on)
        if row is None:
            row = dict(y=self.deep + s['gap'] if self.rows else 0.0)
            row['deep'] = y + s['b'] - row['y']
            self.rows.append(row)
            self.deep = y + s['b']
        row |= dict(x=x, a=s['a'], how=s['how'][0])
        self.bodies += bodies(s, x, y, on, self.up)
        self.fits.blanks += as_seen(s, x, y, held_by(s, x, y, on, self.up))
        self.tasks += tasks(s, x, y, self.up)
        self.probed += beside_ends(s, x, y)
        self.under |= set(on)
        self.cutters |= s['cut']
        self.pieces |= s['pieces']
        self.sized |= s['sized']
        self.kg += s['kg']
        self.top = max(self.top, self.up + s['high'])
        self.vices += s['held'] == 'vice'
        self.pallets += 'no' in s
        self.sides.append(s | dict(at=(x, y), strips=on))

    def worth(self):
        """How well the bed is used: 1 if it is full along its length."""
        if self.stands == 'pit':
            return 1.0
        if self.held == 'vice':
            return self.vices / P['vices']
        return self.deep / (P['length_holes'] if self.stands == 'bed' else BARS[1] - BARS[0])


def filled(group, pool):
    """One load of this kind from the sides that can come now. First the piece with the most sides to come, then what needs the fewest new cutters."""
    q, dead = Load(*group), set()
    while True:
        best = None
        for i, s in enumerate(pool):
            if i in dead:
                continue
            if not q.may(s):
                if not (len(q.cutters | s['cut']) > POCKETS and 'no' not in s):
                    dead.add(i)
                continue
            new = len(s['cut'] - q.cutters) if q.sides else 0
            if best and best[0] <= new:
                continue
            if at := q.place(s):
                best = new, i, s, at
                if not new:
                    break
            else:
                dead.add(i)  # a load only gets fuller
        if best is None:
            return q
        dead.add(best[1])
        q.put(best[2], *best[3])


HOME_WORTH = 0.35  # so much less full a load may be before the machine changes metal or strips for another one


def pack(items):
    """All loads one after the other. A side comes when all sides of its piece that have to be before it are done. A pallet is filled while the load before is cut, so its pieces rest for one load."""
    left = collections.defaultdict(
        list
    )  # piece -> [(stage, program and half, program that has to be before)] that are still to come
    for s in items:
        for q in s.get('sides', [s]):
            left[q['piece']].append((q['stage'], q['key'], q['after']))
    last, loads, now = {}, [], None

    def ready(s):
        for q in s.get('sides', [s]):
            L = left[q['piece']]
            if (
                q['stage'] > min(v[0] for v in L)
                or q['after']
                and any(q['after'] in v[1] for v in L if v[1] != q['key'])
            ):
                return False
            if 'no' in s and last.get(q['piece'], -9) > len(loads) - 2:
                return False
        return True

    todo = list(items)
    wait = 0
    while todo:
        chain = lambda s: max(len(left[p]) for p in s['pieces'])  # noqa: E731
        pool = sorted((s for s in todo if ready(s)), key=lambda s: (-(s['held'] == 'vice'), -s['b'], -chain(s), -s['a'], s['program'], min(s['pieces'])))  # fmt: skip
        if not pool:
            if wait > 2:
                sys.exit(f'{len(todo)} sides wait for each other, among them {todo[0]["program"]}')
            wait += 1
            loads.append(None)  # nothing can come before a person has turned the pieces of the last load
            continue
        wait = 0
        groups = collections.defaultdict(list)
        for s in pool:
            for up in s['up']:
                groups[s['stands'], s['held'], s['metal'], up].append(s)
        q = filled(now, groups[now]) if now in groups else None
        if q is None or q.worth() < 1 - HOME_WORTH and len(groups) > 1:
            every = {g: q if g == now else filled(g, L) for g, L in sorted(groups.items())}
            now = max(
                every,
                key=lambda g: every[g].worth()
                + HOME_WORTH * (g == now)
                + HOME_WORTH / 2 * bool(now and g[2:] == now[2:]),
            )
            q = every[now]
        if not q.sides:
            sys.exit(f'{groups[now][0]["program"]} finds no place on an empty bed')
        q.late = bool(loads) and loads[-1] is None
        for s in q.sides:
            for v in s.get('sides', [s]):
                left[v['piece']].remove((v['stage'], v['key'], v['after']))
                last[v['piece']] = len(loads)
        got = {s['id'] for s in q.sides}
        todo = [s for s in todo if s['id'] not in got]
        loads.append(q)
    return [q for q in loads if q]


def pieces(s, row, on):
    """Blocks or fingers for this blank. A block stands on both sides of the first one of a row, and between two blanks one is enough."""
    return len(on) * (1 if row and s['how'][0] == 'block' else 2)


def seat(s, start, last):
    """Where this blank begins along the bed, and the strips that hold it. Nothing if it does not fit before `last`."""
    if s['stands'] == 'bed' and s['high'] > P['usual_high']:
        start = max(start, P['behind'])
    if s['stands'] == 'pit' or s['held'] == 'vice':
        return (start, []) if start + s['b'] <= last + 1e-6 else None
    if s['b'] > P['length_holes']:  # turned end for end, its tail stands in the hatch
        return bed.seat(*s['how'], s['near'], 0.0, s['b'], s['first'], 1e9) if start == 0 else None
    return bed.seat(*s['how'], s['near'], start, s['b'], s['first'], last)


def probed(both, long):
    """mm that the probe needs free of clamps near the front end of a bar and near its far one. A bar that is drilled at one end has it behind, so that the spindle turns the usual way round.
    One that is longer than the room for both ends has it in front: its other end reaches beyond the way of the bridge.
    """
    ahead = not both and not heads_of.behind(bedfits.known()[0], long)
    return PROBED * (both or ahead), PROBED * (not ahead)


def held(r):
    """How a side is held: ('pallet', ways), ('block' or 'finger', strips), ('vice', 0), ('pit', 0), or a reason why it cannot be."""
    if r['stands'] == 'pit' and not P['pits']:
        return PIT, 0
    if (
        r['held'] == 'vice' and not P['vices']
    ):  # inputs/process.csv: a used mill makes these parts in fewer hours of a person
        return VICE, 0
    if r['stands'] == 'pit' or r['held'] == 'vice':
        return ('pit' if r['stands'] == 'pit' else 'vice'), 0
    near, slim = bed.NEAR[r['program']], ('no place for the clamps', 0)
    x, y, z = float(r['x']), float(r['y']), float(r['z'])
    if r['stands'] == 'end':
        how = bed.wants(r, end=True)
        return how if how[1] and bed.seat(*how, dict(near, free=probed(r['both'], z)), 0.0, z, S['first_end'], 1e9) else ('no place for the clamps', 0)  # fmt: skip
    small = max(x, y) <= 468 and min(x, y) <= 236 and x * y * z * KG[r['metal']] < 15
    if (
        small
        and z <= P['high'] - LIFT
        and over(r, LIFT)
        and all(z + OUT[q.split(':')[0]] <= cell.TALL for q in r['cutters'].split())
    ):
        if ways := {up: q for up, m in PALLETS.items() if (q := m.places(r))}:
            return 'pallet', ways
    # a small or slim piece that only gets holes: a vice, on a spacer, so that every tool stays over the jaws. Without one the part leaves
    grip = min(P['vice_mm'], z - 1, min(float(near['long']), float(near['short'])) - S['clear'])
    if max(x, y) <= P['vice_long'] and min(x, y) <= 125 and r['kind'] == 'holes' and grip >= P['vice_least']:
        foot = (
            P['vice_floor'] if z > P['vice_high'] - P['vice_floor'] else P['vice_high']
        )  # a high one stands on the floor of the vice
        if foot + z + max(OUT[q.split(':')[0]] for q in r['cutters'].split()) <= P['tall'] + 25:
            slim = ('vice' if P['vices'] else VICE), 0
    if min(x, y) > (P['width'] if r['kind'] == 'outline' else P['width_holes']):
        return 'no place for the clamps', 0
    if min(x, y) > P['spindle_right'] and near['top'][1]:  # a hole that the spindle does not reach
        return 'no place for the clamps', 0
    how = bed.wants(r)
    if (
        how[0] == 'finger' and S['start'] + min(x, y) + 30 > 2 * S['strip_long']
    ):  # its heel would stand beside the strip
        return slim
    last = 1e9 if max(x, y) > P['length_holes'] else P['length_holes']
    if how[1] and bed.seat(*how, near, P['behind'] if z > P['usual_high'] else 0.0, max(x, y), S['first'], last):
        return how
    return slim


def axis_of(r):
    """The axis along which the holes in the end of a bar go."""
    return re.search(r'_([xyz])[np]\.\w+$', r['program'])[1]


def sides_of(rows, n, number):
    """What one part asks for: each side once for each piece. a lies across the bed, b along it. number: of its first piece."""
    out = []
    ends = collections.defaultdict(
        list
    )  # axis -> its ends. n lies in front, p behind. A bar with one end has it behind, so that the spindle turns the usual way round
    for r in sorted((r for r in rows if r['stands'] == 'end'), key=lambda r: r['program']):
        ends[axis_of(r)].append(r)
    for r in rows:
        if r['why'] or r['stands'] == 'hand' or r['stands'] == 'end' and r is not ends[axis_of(r)][0]:
            continue
        x, y, z = float(r['x']), float(r['y']), float(r['z'])
        cut = {q.split(':')[0]: float(q.split(':')[1]) for q in r['cutters'].split()}
        names = [r['program']]
        near = bed.NEAR.get(r['program'], dict(below=[[], []], top=[[], []]))
        # turned end for end, its tail stands in the hatch
        twice = r['stands'] == 'bed' and max(x, y) > P['length_holes']
        room, along, gap, first = P['width'], P['length_holes'], P['gap'], S['first']
        if r['kind'] == 'holes':  # one with holes near its right side has to end where the spindle does
            room = P['spindle_right'] if near['top'][1] or twice and near['top'][0] else P['width_holes']
        if r['stands'] == 'end':  # both ends in one clamping. The bar lies along the bed on its wider side
            a, b, high = max(x, y), z, min(x, y)
            room, along, gap, first = P['width'], BARS[1] - BARS[0], TIP, S['first_end']
            both = ends[axis_of(r)][1:]
            near = dict(near, free=probed(bool(both), b))  # the probe touches a long side near each end that is drilled
            for e in both:
                names.append(e['program'])
                for q in e['cutters'].split():
                    cut[q.split(':')[0]] = cut.get(q.split(':')[0], 0.0) + float(q.split(':')[1])
        else:
            a, b, high = min(x, y), max(x, y), z
            if r['held'] == 'vice':  # one vice, 125 mm wide, 330 mm long with its screw
                a, b = max(b, 125.0), 330.0
            if r['stands'] == 'pit':
                room, along = 1e9, 1e9
        kg = x * y * high * KG[r['metal']] if r['stands'] != 'end' else x * y * z * KG[r['metal']]
        if r['stands'] == 'pit':
            kg = 60.0  # a welded frame, not a block
        elif r['part'] in TUBES:
            kg = TUBES[r['part']]
        one = dict(program='+'.join(names), part=r['part'], kind=r['kind'], metal=r['metal'], stands=r['stands'], held=r['held'], a=a, b=b, high=high, room=room, along=along, gap=gap, first=first,
                   seconds=sum(cut.values()), cut={k for k in cut if not k.startswith('H') or k in FAST}, heads={k for k in cut if k.startswith('H') and k not in FAST},
                   up=(S['riser_high'],) if r['stands'] == 'end' else (0.0,), kg=kg, near=near, how=r['how'], chips=float(r['cut_mm3']) / 1e6 * P[f'chips_{r["metal"]}'], hand=sum(int(e['hand'].split(' ')[0]) for e in rows if e['program'] in names and e['hand'][:1].isdigit()))  # fmt: skip
        q = SIDES.get(r['program'], dict(stage='3' if r['kind'] == 'outline' else '4', after=''))
        one |= dict(stage=int(q['stage']), after=q['after'], size=(x, y), turn=90 if x >= y else 0, twice=twice, face=float(q.get('face') or 0), short=min(x, y), times=cut,
                    below=0.0, looks=r['stands'] == 'bed' and r['held'] != 'vice', sized={c[0]: c for c in BLOCKS.get(r['program'], ()) if c[0] in 'RB'})  # fmt: skip
        if one['looks'] and r['how'][0] != 'pallet':
            one['up'] = ups(one)
        if r['how'][0] == 'pallet':
            one |= dict(ways=r['how'][1], held='pallet')
        halves = HALVES.get(r['program'], HALF) if twice else ()
        for k in range(2 * n if twice else n):
            if twice and not halves[k % 2][0]:
                continue  # no hole in this half, so nobody turns the bar
            piece = number + (k // 2 if twice else k)
            half = dict(near=dict(below=bed.turned(near['below'], b), top=bed.turned(near['top'], b)), turn=one['turn'] + 180) if twice and k % 2 else {}  # fmt: skip
            if twice:
                share, upto = halves[k % 2][0] / (halves[0][0] + halves[1][0]), halves[k % 2][1]
                half |= dict(
                    twice=upto or b / 2,
                    times={c: v * share for c, v in one['times'].items()},
                    seconds=one['seconds'] * share,
                )
            out.append(
                one | half | dict(piece=piece, pieces={piece}, key=one['program'] + ('#2' if twice and k % 2 else ''))
            )
    return out


SEEN = {'no flat spot on top': 'the probe finds no flat spot on top', 'no flat face at its ends': 'the probe finds no flat face at its ends',
        'an angle head': 'an angle head does not pass', 'too high': 'too big'}  # fmt: skip


def reached(r):
    """Why the spindle, the probe or an angle head cannot come to every place of this side on the bed, or nothing."""
    words = lambda why: next(
        (v for k, v in SEEN.items() if why.startswith(k)), 'the spindle meets its clamps'
    )  # noqa: E731
    if r['stands'] not in ('bed', 'end') or r['how'][0] in ('vice', 'pit'):
        return ''
    if r['stands'] == 'bed' and r['program'] not in ROOM:
        return 'nobody knows how low the spindle comes'
    if r['stands'] == 'end' and r['first'] is None:
        return ''  # it lies on the bed with the other end of its bar
    q = sides_of([r, *r['first']] if r['stands'] == 'end' else [r], 1, 0)[0]
    if (
        r['how'][0] == 'pallet'
    ):  # the probe has to find it at least alone on a pallet, in one of the two ways that it can lie
        one = dict(q, u=100.0, high=q['high'])
        why = [unseen([dict(v=cell.B['stop_deep'], deep=b, sides=[dict(one, a=a, b=b, turned=bool(marks))])], up) for up, L in r['how'][1].items() for a, b, _, marks, _ in L]  # fmt: skip
        return words(why[0]) if all(why) else ''
    if q['up']:
        beds = [Load(q['stands'], q['held'], q['metal'], up) for up in q['up']]
        beds = [b for b in beds if b.may(q)]
        if not beds:
            return 'cutter too long over so high a blank'
        return '' if any(b.place(q) for b in beds) else words(beds[0].why)
    why = [reach(q['program'], q['size'], q['turn'], up - q['below'], q['twice']) for up in level(q['cut'], q['high'])]
    return next((w for w in why if isinstance(w, str)), 'no place for the clamps')


def half(s):
    """A blank longer than the way of the bridge comes twice: ,1 for the half that is cut first, ,2 for the other one, when it is turned end for end."""
    return (',2' if s['key'].endswith('#2') else ',1') if s['twice'] else ''


def loose(s):
    """How many free ends of a thin blank need a loose block under them, so that a drill does not bend them down."""
    if 'no' in s or s['stands'] != 'bed':
        return 0
    under = [c for c in bed.strips(s['first']) if s['at'][1] < c < s['at'][1] + s['b']]
    out = 0
    for free in (min(under) - s['at'][1], s['at'][1] + min(s['b'], P['length_holes']) - max(under)):
        free -= S['strip_wide'] / 2
        stiff = bed.E_MOD[s['metal']] * min(s['a'], 50 + 2 * free) * s['high'] ** 3 / 12
        out += free > 0 and S['drill_N'] * free**3 / (3 * stiff) > S['sag']
    return out


# H10 is a cutter in the disc, H4.2 a head in the rack
FAST = {r['id'] for home in (MILL, HOME) for r in table(home / 'inputs/cutters.csv')}
OUT = {r['id']: float(r['out']) for home in (HOME, MILL) for r in table(home / 'inputs/cutters.csv')}
REACH = {r['id']: float(r['reach']) for home in (HOME, MILL) for r in table(home / 'inputs/cutters.csv')}


def plan(every=1):
    """(loads, how often each side comes, pallets, all sides, the parts, results, holes by hand, parts that leave). every: only each so many-th part, for test()."""
    of, known = collections.defaultdict(list), table(HOME / 'data/work.csv')
    ends = collections.defaultdict(list)
    for r in known:
        if r['stands'] == 'end':
            ends[r['part'], axis_of(r)].append(r)
    for r in known:
        L = sorted(ends[r['part'], axis_of(r)], key=lambda q: q['program']) if r['stands'] == 'end' else []
        r['both'] = len(L) > 1  # both ends of a bar in one clamping
        r['first'] = L[1:] if L and L[0] is r else None  # the other end, which lies on the bed with this one
        r['why'] = why_not(r)
        r['how'] = held(r) if not r['why'] and r['stands'] != 'hand' else ('', 0)
        if r['how'][0] == 'vice':
            r['held'] = 'vice'
        if r['how'][0] and not r['how'][1] and r['how'][0] not in ('vice', 'pit'):
            r['why'] = r['how'][0]
        # the outline of a machine part comes from Outlines and its holes from Programs, and it is one piece of metal
        of[r['part']].append(r)
    for L in of.values():
        if all(
            r['why'] in ('', 'nothing to cut') for r in L
        ):  # a part that leaves for another reason has no touches of the probe either
            for r in L:
                r['why'] = r['why'] or reached(r)
    good, small, gone, count, jig = [], [], [], collections.Counter(), collections.Counter()
    number = 1  # what a person writes on the blank
    for part, rows in sorted(of.items())[::every]:
        source = min(r['program'].split('/')[0] for r in rows)
        bad = [r['why'] for r in rows if r['why'] not in ('', 'nothing to cut')]
        n = int(rows[0]['pieces'])
        cuts = any(float(r['seconds']) for r in rows)
        why = max(set(bad), key=lambda w: (w == 'too big', bad.count(w), w)) if bad else 'made in the long mill' if cuts else 'only holes by hand'  # fmt: skip
        count[source, why] += n
        if bad:
            size = sorted((float(rows[0][k]) for k in 'xyz'), reverse=True)
            gone.append(
                dict(
                    source=source,
                    part=part,
                    pieces=n,
                    blank=' x '.join(f'{v:g}' for v in size),
                    sides=len(rows),
                    why=why,
                )
            )
        if not bad:
            L = sides_of(rows, n, number)
            number += n
            bases = [set(q['ways']) for q in L if q['held'] == 'pallet']
            same = set.intersection(*bases) if bases else ()
            for q in L:
                if q['held'] == 'pallet':
                    q['base'] = min(same or q['ways'])
                    q['ways'] = q['ways'][q['base']]
                    small.append(q)
                else:
                    good.append(q)
            for r in rows:
                if r['stands'] == 'hand' or r['why'] and r['hand'][:1].isdigit():
                    jig[r['program'].split('/')[0], part] += (
                        int(r['holes'] or 0) if r['stands'] == 'hand' else int(r['hand'].split(' ')[0])
                    )
    on = on_pallets(small)
    for i, q in enumerate(good + on):
        q['id'] = i
    want = collections.Counter(q['key'] for q in good + small)
    return pack(good + on), want, on, good + small, of, count, jig, gone


def look(loads, want):
    """Goes over a finished plan once more and says all that is wrong: [words]. want: how often each side has to come. It asks the places only, not how pack() came to them."""
    out, seen, way = [], collections.Counter(), collections.defaultdict(list)
    for i, q in enumerate(loads, 1):
        here, sizes, cut = collections.Counter(), collections.defaultdict(set), set()
        tops = [q.up + s['high'] for s in q.sides if s['stands'] == 'bed' and s['held'] != 'vice']
        for s in q.sides:
            cut |= s['cut']
            for v in s.get('sides', [s]):
                seen[v['key']] += 1
                here[v['piece']] += 1
                way[v['piece']].append((i, v, 'no' in s))
                for k, size in v['sized'].items():
                    sizes[k].add(size)
        out += [f'load {i}: two sides of piece {p} lie on the bed together' for p, n in here.items() if n > 1]
        out += [f'load {i}: {" and ".join(sorted(v))} have one pocket' for v in sizes.values() if len(v) > 1]
        if len(cut) > POCKETS:
            out.append(f'load {i}: {len(cut)} cutters for {POCKETS} pockets')
        if tops and max(tops) > flies(frozenset(cut)) + 1e-6:
            out.append(f'load {i}: the cutters do not pass over a blank of {max(tops):g} mm')
        parts = []
        for s in q.sides:
            B = bodies(s, *s['at'], s['strips'], q.up)
            n = len(s['stand']) if 'no' in s else 1
            parts.append((s, tasks(s, *s['at'], q.up), B, n))
        for s, T, B, n in parts:
            own = B[n:]
            for program, size, turn, under, u, v in T:
                R = reach(program, size, turn, under, s['twice'])
                if isinstance(R, str) or not (R[0] - 1e-6 <= u <= R[2] + 1e-6 and R[1] - 1e-6 <= v <= R[3] + 1e-6):
                    why = R if isinstance(R, str) else 'an axis ends before the last place'
                    out.append(f'load {i}: {why}, {program}')
            if not clear(T, own, True):
                out.append(f'load {i}: the spindle meets the clamps of {s["program"]}')
            if s['stands'] == 'end':  # the probe comes to a long side near every end that an angle head drills
                (x, y), far, free = s['at'], s['at'][1] + s['b'], probed('+' in s['program'], s['b'])
                for y0, y1 in [(far - PROBED, far)] * bool(free[1]) + [(y, y + PROBED)] * bool(free[0]):
                    zone = x - BESIDE, y0, x + s['a'] + BESIDE, y1
                    near = [b for t, _, C, k in parts for b in (C[k:] if t is s else C)]
                    if any(
                        b[0] < zone[2] - 1e-6
                        and zone[0] < b[2] - 1e-6
                        and b[1] < zone[3] - 1e-6
                        and zone[1] < b[3] - 1e-6
                        for b in near
                    ):
                        out.append(f'load {i}: no room for the probe beside an end of {s["program"]}')
            for t, one in zip(s.get('sides', ()), T):  # the planner of the pallets saw them from another side
                me = round(one[4], 6), round(one[5], 6)
                near = [b for b in B[:n] if (round(b[0], 6), round(b[1], 6)) != me]
                bars = [
                    b for b in near if b[3] - b[1] > 400
                ]  # how near a cutter may come to its bar says the mill cell
                if not clear([one], [b for b in near if b not in bars]) or not clear([one], bars, True):
                    out.append(f'load {i}: the spindle meets something on {s["program"]} while it cuts {t["program"]}')
            for t, _, C, _ in parts:
                if t is s:
                    continue
                if not clear(T, C):
                    out.append(f'load {i}: the spindle meets {t["program"]} while it cuts {s["program"]}')
                a, b = s['at'], t['at']
                free = b[1] - a[1] - s['b']
                if (
                    s['stands'] == 'end' == t['stands'] and 0 <= free < 196
                ):  # a head with two drills, 2 mm off both bars
                    out.append(
                        f'load {i}: {free:g} mm are left for the angle heads between {s["program"]} and {t["program"]}'
                    )
                if a < b and all(a[k] < b[k] + t['ab'[k]] - 1e-6 and b[k] < a[k] + s['ab'[k]] - 1e-6 for k in (0, 1)):
                    out.append(f'load {i}: {s["program"]} and {t["program"]} lie in each other')
        fits = bedfits.Bed('end' if q.stands == 'end' else 'bed', q.up)
        out += [f'load {i}: {s["program"]} stands on the wrong bed' for s in q.sides if s['stands'] != q.stands]
        every = [b for s in q.sides if s['held'] != 'vice' and s['stands'] == q.stands != 'pit' for b in as_seen(s, *s['at'], held_by(s, *s['at'], s['strips'], q.up))]  # fmt: skip
        for b in every:
            fits.add(b)
        out += [f'load {i}: {why}, {b["program"]}' for b in every if (why := fits.reason(b, fits.near(b, every)))]
    for p, L in way.items():
        for (i, v, _), (j, w, on) in itertools.combinations(sorted(L, key=lambda q: q[0]), 2):
            if v['stage'] > w['stage'] or v['after'] and v['after'] in w['key']:
                out.append(f'piece {p}: {v["key"]} comes before {w["key"]}')
            if on and j - i < 2 and not loads[j - 1].late:
                out.append(f'piece {p}: goes on a pallet while it still lies in load {i}')
    out += [f'{k} comes {seen[k]} times and not {want[k]}' for k in want | seen if seen[k] != want[k]]
    return out


def test():
    """Plans every seventh part, plants faults in the finished plan, and look() has to notice each one."""
    loads, want = plan(7)[:2]
    clean = look(loads, want)
    print(f'{len(loads)} loads without a planted fault:', clean or 'nothing found')

    def copy():
        out = []
        for q in loads:
            n = object.__new__(Load)
            n.__dict__ |= q.__dict__ | dict(sides=[dict(s) for s in q.sides])
            out.append(n)
        return out

    def pick(L, good):
        return next((q, s) for q in L for s in q.sides if 'no' not in s and s['stands'] == 'bed' and s['held'] != 'vice' and good(q, s))  # fmt: skip

    def beside(q, s):
        """The next blank to the right in the same row."""
        L = [t for t in q.sides if t['at'][0] > s['at'][0] and abs(t['at'][1] - s['at'][1]) < s['b'] / 2 and 'no' not in t]  # fmt: skip
        return min(L, key=lambda t: t['at'][0], default=None)

    def later(L):
        L.reverse()

    def together(L):
        i, s = next((i, s) for i, q in enumerate(L) for s in q.sides for r in L[i + 1 :] for t in r.sides if 'no' not in s and s['pieces'] & t['pieces'])  # fmt: skip
        j = next(j for j in range(i + 1, len(L)) if any(s['pieces'] & t['pieces'] for t in L[j].sides))
        L[j].sides.append(s)
        L[i].sides.remove(s)

    def forgotten(L):
        L[len(L) // 2].sides.pop()

    def moved(L):
        q, s = pick(L, lambda q, s: s['cut'] and beside(q, s))
        s['at'] = beside(q, s)['at'][0] - s['a'] + 2, s['at'][1]

    def higher(L):
        # which of them the spindle would meet depends on where the holes are, so it is planted beside every low blank
        for t in [t for q in L for s in q.sides if 'no' not in s and s['stands'] == 'bed' and s['high'] < 30 and (t := beside(q, s))]:  # fmt: skip
            t['high'] = 130.0

    def beyond(L):
        q, s = pick(L, lambda q, s: s['kind'] == 'outline' and s['a'] > 60)
        s['at'] = P['width'] - s['a'] / 2, s['at'][1]

    def pocket(L):
        q, s = pick(L, lambda q, s: len(q.sides) > 1)
        q.sides[0]['sized'], q.sides[1]['sized'] = {'B': 'B10'}, {'B': 'B22'}

    def many(L):
        q, s = pick(L, lambda q, s: True)
        s['cut'] = {f'E{k}' for k in range(POCKETS + 1)}

    def hurried(L):
        i = next(i for i, q in enumerate(L) if i and any('no' in s for s in q.sides) and L[i - 1].sides)
        s = next(s for s in L[i].sides if 'no' in s)
        t = dict(s['sides'][0], stage=0, after='', key='the side before', program='the side before', looks=False, high=1.0, stands='pit', at=(9e3, 0.0), strips=[], cut=set(), sized={})  # fmt: skip
        L[i - 1].sides.append(t)

    def clamped(L):
        q, s = pick(
            L,
            lambda q, s: s['how'][0] == 'block'
            and q.up == 0
            and any(v[0] < 14 for V in ROOM[s['program']][1].values() for v in V),
        )
        s['below'] += 25.0  # its program would come so much deeper

    def narrow(L):
        q, s, t = next((q, s, t) for q in L for s in q.sides for t in q.sides if s['stands'] == 'end' and abs(t['at'][1] - s['at'][1] - s['b'] - TIP) < 1)  # fmt: skip
        t['at'] = t['at'][0], t['at'][1] - 12

    def blocked(L):
        s = next(s for q in L for s in q.sides if s['stands'] == 'end' and probed('+' in s['program'], s['b'])[1])
        s['strips'] = [*s['strips'], s['at'][1] + s['b'] - 20]

    def front(L):
        q, s = pick(L, lambda q, s: q.up + s['high'] > P['usual_high'])
        s['at'] = s['at'][0], 0.0

    def walled(L):
        # the probe touches a long side of each bar, so a high one 3 mm beside it is in its way
        q, s, t = next(
            (q, s, t) for q in L if q.stands == 'end' for s in q.sides if s['high'] < 40 and (t := beside(q, s))
        )
        t['at'], t['high'] = (s['at'][0] + s['a'] + 3, t['at'][1]), 100.0

    faults = [('a high blank lies at the front, where nobody played the highest list', front, 'too high for the front'), ('a bar 100 mm high stands 3 mm beside a thin one', walled, 'no flat'), ('a clamp stands where the probe touches the end of a bar', blocked, 'no room for the probe'), ('two rows of bars 12 mm nearer to each other', narrow, 'for the angle heads'), ('the loads come in the other order', later, 'comes before'), ('two sides of a piece on the bed together', together, 'lie on the bed together'), ('a side is forgotten', forgotten, 'times and not'),
              ('a blank lies 2 mm in its neighbour', moved, 'lie in each other'), ('a high blank stands beside a low one', higher, 'the spindle meets'), ('a blank hangs over the end of an axis', beyond, 'an axis ends'),
              ('two boring heads for one pocket', pocket, 'have one pocket'), ('a cutter too many', many, 'pockets'), ('a pallet waits for a piece that is still being cut', hurried, 'goes on a pallet while'),
              ('a blank stands 25 mm too low between its blocks', clamped, 'below the blank')]  # fmt: skip
    good = 0
    for words, plant, says in faults:
        L = copy()
        try:
            plant(L)
        except StopIteration:
            print('NOT TRIED ', words)
            continue
        new = [w for w in look(L, want) if w not in clean and says in w]
        good += bool(new)
        print('noticed   ' if new else 'NOT SEEN  ', words, new[:1])
    print(f'planted faults noticed: {good} of {len(faults)}')
    return bool(clean) or good < len(faults)


def besides(q, blanks, heads):
    """Seconds of a load without a cut: cutters changed and measured, angle heads fetched, blanks probed. The rack and the setter stand in front, so the bridge goes there from the farthest blank and back each time."""
    far = lambda s: s['at'][1] + s['b']  # noqa: E731
    way = lambda y: 2 * max(y, 0.0) / P['bridge_mm_s']  # noqa: E731
    s = P['change_s']  # the last cutter goes back
    s += sum(P['change_s'] + way(max((far(b) for b in blanks if c in b['cut']), default=0.0)) for c in q.cutters)
    s += sum(P['head_s'] + way(max(far(b) for b in blanks if h in b['heads']) + P['head_way_mm']) for h in heads)
    s += P['heads_s'] * bool(heads) + way(max(map(far, blanks)))  # the last one: the probe on its way
    for b in blanks:
        if q.stands != 'end':
            s += P['probe_s']
        elif '+' in b['program']:
            s += P['probe_ends_s']
        else:
            s += P['probe_end_s']
    return s


def main():
    loads, want, on, sides, of, count, jig, gone = plan()
    if wrong := look(loads, want):
        print(*wrong[:40], sep='\n')
        sys.exit(f'{len(wrong)} faults in the plan of the bed. Nothing was written')
    hours = collections.Counter()
    raised = set()  # strips that carry a second one
    rows, clamps, sheet, each = [], [], [], collections.defaultdict(lambda: [0.0, 0.0, 0, 0])
    way = collections.defaultdict(list)  # piece -> its loads one after the other
    for i, q in enumerate(loads, 1):
        for s in q.sides:
            for v in s.get('sides', [s]):
                way[v['piece']].append(i)
    for i, q in enumerate(loads, 1):
        blanks, still = [], 60 * P['bed_min']  # the machine stands still
        now = (
            {c + BARS[0] - FRONT for c in q.under}
            if q.stands == 'end'
            else {*bed.strips(S['first'])} if q.up else set()
        )
        strips = 60 * P['riser_min'] * len(raised ^ now)
        raised = now
        still += strips
        for s in q.sides:
            if s['stands'] != 'pit':  # a vice has its own jaws and stands on no strip
                clamps.append(dict(load=i, what=s['program'], half=half(s)[1:], held='vice' if s['held'] == 'vice' else s['how'][0], x=f'{s["at"][0]:g}', y=f'{s["at"][1]:g}', wide=round(s['a'], 2), long=round(s['b'], 2), up=f'{q.up:g}', high=round(s['high'], 2),
                                   strips=' '.join(f'{c:g}' for c in s['strips'] if s['held'] != 'vice'), loose=0 if s['held'] == 'vice' else loose(s), boxes=boxes(s, q.up)))  # fmt: skip
            for v in s.get('sides', [s]):
                L = way[v['piece']]
                sheet.append(dict(load=i, lies=s['program'] if 'no' in s else s['stands'] if s['stands'] != 'bed' else s['held'], piece=v['piece'], part=v['part'], program=v['key'], x=f'{s["at"][0] + ("no" in s) * v["at"][0]:g}', y=f'{s["at"][1] + ("no" in s) * v["at"][1]:g}',
                                  turned=v['turn'], stage=v['stage'], side=f'{L.index(i) + 1} of {len(L)}', next=L[L.index(i) + 1] if L[-1] != i else ''))  # fmt: skip
            if (
                'no' in s
            ):  # clamped beside the machine while it still cuts the load before. Only the pallets are changed
                still += P['pallet_s'] + q.late * 60 * P['turn_min'] * len(s['sides'])
                blanks += [t | dict(at=(s['at'][0] + t['at'][0], s['at'][1] + t['at'][1]), by=60 * P['turn_min']) for t in s['sides']]  # fmt: skip
            else:
                by = 60 * (P['heavy_min'] if s['kg'] > 20 else P['turn_min']) + 60 * P['clamp_min'] * len(s['strips'])
                if (
                    s['stands'] == 'end' and s['b'] > s['along'] and '+' in s['program']
                ):  # too long for both ends at once: turned end for end
                    by *= 2
                still += by
                blanks.append(s | dict(by=by))
        cut = sum(s['seconds'] for s in blanks)
        heads = set().union(*(s['heads'] for s in blanks))
        fixed = besides(q, blanks, heads)
        litres = sum(s['chips'] for s in blanks)
        # once more between two loads, while the bed is loaded
        empty = max(0, math.ceil(litres / (P['tray_l'] * P['tray_use'])) - 1)
        still += 60 * P['tray_min'] * empty
        people = strips + 60 * P['bed_min'] + sum(s['by'] for s in blanks) + P['pallet_s'] * q.pallets + 60 * P['tray_min'] * (empty + 1)  # fmt: skip
        rows.append(dict(load=i, stands=q.stands, up=f'{q.up:g}', metal=q.metal, blanks=len(blanks), pallets=q.pallets, cutters=' '.join(sorted(q.cutters)), heads=' '.join(sorted(heads)),
                         kg=round(q.kg), cut_s=round(cut), other_s=round(fixed), people_s=round(people), still_s=round(still), waits=int(q.late), chips_l=round(litres), stops_for_chips=empty,
                         programs='|'.join(f'{s["program"]}@{s["at"][0]:.1f},{s["at"][1]:.1f},{s["a"]:.1f},{s["b"]:.1f}{half(s)}' for s in blanks)))  # fmt: skip
        hours[q.metal] += cut / 3600
        for s in blanks:
            e = each[s['program'].split('/')[0], s['part']]
            e[0] += s['seconds'] + (fixed + still) / len(blanks)
            e[1] += people / len(blanks)
            e[2] += 1
            e[3] += s['hand']
    bars, boards = [], []
    for p in on:
        k = 0
        boards.append(dict(pallet=p['no'], metal=p['metal'], blanks=len(p['sides']), bars=len(p['rows']), cutters=' '.join(sorted(p['cut'])), high=max(t['high'] for t in p['sides']), kg=round(p['kg'], 1), empty_above=1,
                           programs='|'.join(f'{t["program"]}@{t["u"]:g},{row["v"]:g}{t["marks"]}' for row in p['rows'] for t in row['sides'])))  # fmt: skip
        for row in p['rows']:
            front = row['v'] + cell.behind(row['deep'])
            tight = ' '.join(f'{k + j}:{u:g}' for j, t in enumerate(row['sides'], 1) for u in t['on'])
            k += len(row['sides'])
            bars.append(dict(pallet=p['no'], row=row['v'], bar=front, screws=' '.join(f'{u:g}' for u in cell.threads(front)), clamps=tight))  # fmt: skip
    for (
        k,
        v,
    ) in jig.items():  # holes that a person drills in the ends of thick bars and on sides that never see the machine
        if v:
            each[k][1] += 60 * P['hand_min'] * v
            each[k][3] += v
    write('loads_of_the_bed.csv', rows)
    write('bed_clamps.csv', clamps)
    write('sheet.csv', sheet)
    write('clamps.csv', bars)
    write('pallets.csv', boards)
    write('parts_in_reach.csv', [dict(source=k[0], part=k[1], pieces=int(of[k[1]][0]['pieces']), sides=v[2], cell_s=round(v[0]), people_s=round(v[1]), holes_by_hand=v[3]) for k, v in sorted(each.items())])  # fmt: skip
    write('leaves.csv', gone)
    write('reach.csv', [dict(source=k[0], result=k[1], pieces=v) for k, v in sorted(count.items())])
    total = sum(r['cut_s'] + r['other_s'] + r['still_s'] for r in rows) / 3600
    need = collections.Counter()
    for r in clamps:  # a block stands on both sides of a blank, and between two blanks one is enough
        need[r['load'], r['held']] += len(r['strips'].split()) * (1 if r['held'] == 'block' and r['x'] != '0' else 2)
    for kind in ('block', 'finger'):
        print(kind + 's in one load, at most', max((v for k, v in need.items() if k[1] == kind), default=0), end=', ')
    print('loose blocks', max(collections.Counter(r['load'] for r in clamps for _ in range(r['loose'])).values(), default=0),
          '| pallets', len(on), 'with', len(bars), 'bars, in one load at most', max(r['pallets'] for r in rows))  # fmt: skip
    print(len(sides), 'set-ups in', len(rows), 'loads |', {k: round(v) for k, v in hours.items()}, 'h of cutting,', round(total), 'h with everything |',
          f'{total / 24 / P["stops"]:.1f} days | people {sum(r["people_s"] for r in rows) / 3600:.0f} h')  # fmt: skip
    print(collections.Counter((r['stands'], r['metal']) for r in rows))
    for k, v in sorted(count.items()):
        print(k, v)


def check():
    """Plans again and says which saved table was old. Leaves the newest tables."""
    names = [HOME / 'data' / f'{n}.csv' for n in ('loads_of_the_bed', 'bed_clamps', 'sheet', 'clamps', 'pallets', 'parts_in_reach', 'leaves', 'reach')]  # fmt: skip
    before = {n: n.read_bytes().replace(b'\r', b'') if n.exists() else b'' for n in names}
    main()
    old = [n.name for n in names if n.read_bytes().replace(b'\r', b'') != before[n]]
    print('tables of the bed that were old:', ', '.join(old) or 'none')
    return bool(old)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else check() if '--check' in sys.argv else main())
