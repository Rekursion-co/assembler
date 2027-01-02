"""What people and cells of the first line make: which parts, from which piece of the cut list, with which drawing. Called by firstline.py.

The lists of the study describe 56 machines. Nobody may make a part for a machine that waits, so every name in them is traced to its place.
"""

import collections as C
import functools
import math
import re

import cutlist
import lightdraw
from first_places import GROUP, STATIONS, f, owner, say, table, there

SHARED = {  # drawings of parts that do not stand on the sheets of their machine
    'bracket ': 'Stages/brackets.pdf',
    'holder ': 'Holders/holders.pdf',
    'units_': 'Units/units.pdf',
    'feeds_': 'Units/feeds.pdf',
    'own_': 'Slides/drawings.pdf',
    'Frame ': 'Frame/drawings.pdf',
}


@functools.lru_cache(maxsize=None)
def heads():
    """The heads of our own sensors in the first line: number -> its row, with the holder it replaces and its sheet."""
    ours = {(r['place'], r['item']) for r in table('../planning/first_sensors.csv') if r['first_line'] == 'ours'}
    out = {}
    pair = {('N02', 'Beam sender'): 'Beam sender and receiver', ('N02', 'Beam receiver'): 'Beam sender and receiver', ('N13', 'Gap eye0'): 'Gap eye0 and Gap eye1', ('N13', 'Gap eye1'): 'Gap eye0 and Gap eye1'}  # fmt: skip
    for k in ('G1', 'T1', 'I1'):
        for r in table(f'../electronics/{k}/holders/holders.csv'):
            if (r['machine'], pair.get((r['machine'], r['item']), r['item'])) in ours:
                out[f"{k}-{r['no']}"] = {**r, 'file': f'../electronics/{k}/holders/holders.pdf'}
                if k == 'I1':  # its board lies in a tray, one drawing for all places
                    out[f"I1-tray-{r['no']}"] = {**r, 'instead_of': '', 'result': 'tray for the board', 'quantity': r['boards'], 'file': '../electronics/I1/holder.pdf'}  # fmt: skip
    return out


@functools.lru_cache(maxsize=None)
def known():
    """name in the cut list -> (place, pieces in the whole line, drawing)"""
    K = {}
    for r in table('Stages/adapters.csv'):
        K[f"bracket {r['no']}"] = r['machine'], 1, SHARED['bracket ']
    for r in table('Holders/holders.csv'):
        K[f"holder {r['no']}"] = r['machine'], int(r['quantity']), SHARED['holder ']
    for no, r in heads().items():
        K[f'head {no}'] = r['machine'], int(r['quantity']), r['file']
    for p, d in (('Slides/slides.csv', 'Slides/drawings.pdf'), ('Slides/own.csv', 'Slides/drawings.pdf'), ('Units/units.csv', 'Units/units.pdf'), ('Units/feeds.csv', 'Units/feeds.pdf')):  # fmt: skip
        for r in table(p):
            K[r['name']] = r['machine'], int(float(r.get('number') or 1)), d
    for r in table('Stages/stageparts.csv'):
        K[r['name']] = r['axis'].split('/')[0], 1, 'Stages/drives.pdf'
    for r in table('Programs/index.csv'):  # a drill jig goes to the place whose part it guides the drill for
        if m := re.match(r'drill jig for (\S+) (\S+)', r['name']):
            K[f"Jigs {r['part']}"] = 'frame' if m[1] == 'Frame' else m[1], 1, 'Programs/jigs.pdf'
    return K


@functools.lru_cache(maxsize=None)
def light():
    return {r['no'] for r in table('Frame/light.csv')}


def trace(name):
    """(place, pieces in the whole line, drawing) of one name of the cut list."""
    if (whole := name.split('/')[0]) in known():  # a box, a welded part or a roller with rubber has several pieces
        return known()[whole]
    m = re.fullmatch(r'(\S+) \w+(/\w+)?', name)
    if not m:
        raise KeyError(f'{name}: nobody knows this part')
    if m[1] == 'Frame':
        return 'frame', 1, 'Frame/light_drawings.pdf' if name[6:] in light() else SHARED['Frame ']
    return (
        m[1],
        STATIONS if m[1] == 'N02' else 1,
        f'Machines/{m[1]}/drawings.pdf' if not m[2] else 'Parts/weldments.pdf',
    )


def left_out(F):
    """Numbers of the frame parts that nobody needs now: they carry only places that wait, or nobody. F: the tables of first_frame.py, or the files Frame/*.csv."""
    return frozenset(r['no'] for r in F['loose'] if r['first_line'] == 'can be left out')


def made_frame(r):
    """A row of Frame/parts.csv that somebody makes. The floor slab belongs to the building."""
    return r['make'] == 'MAKE' and f(r['kg']) > 0


@functools.lru_cache(maxsize=None)
def jig_of():
    """Drill jig -> number of the frame part whose holes it guides the drill for."""
    L = ((r, re.match(r'drill jig for Frame (\S+)', r['name'])) for r in table('Programs/index.csv'))
    return {f"Jigs_{r['part']}": m[1] for r, m in L if m}


def share(P, place, n, name='', out=()):
    """Pieces that the places need which work. out: frame parts that the first line leaves out. A drill jig goes with its part."""
    if place == 'frame':
        return 0 if jig_of().get(key(name), key(name).removeprefix('Frame_')) in out else n
    if place == 'N02':
        return n * P.stations() // STATIONS
    return 0 if place in P.wait or place == 'Winding' else n


def cut_list(P, away=()):
    """The cut list of the study without the pieces of places that wait. The numbers stay as they are."""
    out, gone = [], []
    for r in table('Parts/cut_list.csv'):
        N = [(n, *trace(n)) for n in r['for'].split('; ')]
        if sum(n[2] for n in N) != int(r['pieces']):
            raise ValueError(f"{r['no']}: the names do not give the {r['pieces']} pieces")
        keep = [(n, share(P, pl, k, n, away)) for n, pl, k, _ in N]
        n = sum(k for _, k in keep)
        gone += [(r['no'], a, pl, k - b) for (a, pl, k, _), (_, b) in zip(N, keep) if k > b]
        if n:
            out.append({**r, 'pieces': n, 'kg': round(f(r['kg']) * n / int(r['pieces']), 3), 'for': '; '.join(a for a, k in keep if k)})  # fmt: skip
    return out, gone


def frame_cuts(away=()):
    """Tubes, bars and sheets of the light frame, one line for each length, for the frame parts that the first line has. The numbers stay as in Frame/light_cuts.csv."""
    out = []
    for r in table('Frame/light_cuts.csv'):
        keep = [w for w in r['parts'].split() if w.partition('*')[0] not in away]
        n = sum(int(w.partition('*')[2] or 1) for w in keep)
        if n:
            out.append({**r, 'pieces': n, 'kg': round(f(r['kg']) * n / int(r['pieces']), 3), 'parts': ' '.join(keep)})
    return out


def key(name):
    """The other lists write the same part in three ways."""
    return re.sub(r'^(bracket|holder|head) ', '', name).split('/')[0].replace(' ', '_')


def number(r):
    """The programs themselves are held back, finding F04. A list may only name their numbers."""
    return r['program'].split('/')[-1].split('.')[0]


@functools.lru_cache(maxsize=None)
def routes():
    """part -> what else has to be done to it: programs, turning, welding, anodising, measuring."""
    R = C.defaultdict(lambda: C.defaultdict(list))
    for r in table('Programs/index.csv'):
        if r['program']:  # a side without a program is worked by hand
            R[f"{r['machine']}_{r['part']}"]['programs'].append(number(r))
    for r in table('Parts/lathe.csv'):
        R[r['part']]['turned'] = ['yes']
    for k in cutlist.thin_ends():
        R[k]['turned'] = ['yes']
    for r in table('Parts/weld_route.csv'):
        R[f"{r['machine']}_{r['part']}"]['welded'] = ['yes']
    for r in table('Frame/light.csv'):
        if not lightdraw.WELD[lightdraw.base(r['name'])].startswith('No welding'):
            R[f"Frame_{r['no']}"]['welded'] = ['yes']
    for r in table('inputs/sheet_notes.csv'):
        if r['throat_mm']:
            R[r['part']]['welded'] = ['yes']
    for r in table('Parts/anodise.csv'):  # what is not in a machine folder stands there with its whole name
        R[f"{r['machine']}_{r['no']}" if r['no'].isdigit() else re.sub(r'^([JH]\d{3})_.*', r'\1', r['no'])]['anodised'] = ['yes']  # fmt: skip
    for r in table('Programs/by_hand.csv'):
        R[f"{r['machine']}_{r['part']}"]['holes_by_hand'].append('1')
    for r in table('Parts/inspection.csv'):
        R[key(r['part'])]['measured'].append(r['no'])
    return R


def others():
    """Parts that are made but are on no saw: printed, cast, or from stock that is bought in its shape. (name, material)"""
    for m in sorted({r['module'] for r in table('data/machines.csv')}):
        for r in table(f'Machines/{m}/parts.csv'):
            if r['make'] == 'MAKE':
                yield f"{m} {r['no']}", r['grade']
    for r in table('Frame/parts.csv'):
        if made_frame(r):
            yield f"Frame {r['no']}", r['grade']
    old = {r['instead_of'] for r in heads().values()}
    for r in table('Holders/holders.csv'):
        if r['no'] not in old and not r['solid'].startswith('no file'):  # taped, or a unit of its own
            yield f"holder {r['no']}", r['material']
    for no, r in heads().items():
        yield f'head {no}', r['material']
    for r in table('Stages/stageparts.csv'):
        yield r['name'], r['note'].split(',')[0]
    for p in ('Slides/slides.csv', 'Slides/own.csv', 'Units/units.csv', 'Units/feeds.csv'):
        for r in table(p):
            yield r['name'], r['material']


def parts(P, cut, bars=(), away=()):
    """Every part with its place, its piece of the cut list and its way through the workshop. bars: the pieces of the light frame."""
    G = C.OrderedDict()

    def put(n, no, material):
        place, k, d = trace(n)
        k = share(P, place, k, n, away)
        if k:
            g = G.setdefault(key(n), dict(part=key(n), place=place, pieces=k, material=material, cut=C.Counter(), drawing=d))  # fmt: skip
            if no:
                g['cut'][no] += 1

    for r in cut:
        for n in r['for'].split('; '):
            put(n, r['no'], r['material'])
    for n, material in others():
        if key(n) not in G:
            put(n, '', material)
    for r in bars:
        for w in r['parts'].split():
            no, _, n = w.partition('*')
            G[f'Frame_{no}']['cut'][r['no']] += int(n or 1)
    out = []
    for k, g in G.items():
        q = routes().get(k, {})
        g['cut'] = ' '.join(
            no if n == 1 else f'{no}*{n}' for no, n in g['cut'].items()
        )  # a welded part has several pieces
        flag = {c: ''.join(q.get(c, [])) for c in ('turned', 'welded', 'anodised')}
        out.append(dict(**g, programs=' '.join(q.get('programs', [])), **flag, holes_by_hand=len(q.get('holes_by_hand', [])) or '', measured=' '.join(q.get('measured', []))))  # fmt: skip
    return sorted(out, key=lambda r: (r['place'] != 'frame', r['place'], r['part']))


def machines(P, made):
    """The papers of every place that works: drawings, circuit, sequence."""
    M = {r['module']: r for r in table('data/machines.csv')}
    pr, n = C.Counter(), C.Counter()
    for r in made:
        pr[r['place']] += len(r['programs'].split())
        n[r['place']] += r['pieces']
    out = []
    name = lambda f_: f_ if there(f_) else ''
    for m in ['frame'] + [m for m in M if m in P.work]:
        if m == 'frame':
            S = table('Frame/sequence.csv')
            out.append(dict(place='frame', what='frame, floor, crane and guard', count=1, drawings=name('Frame/drawings.pdf'), light_parts=name('Frame/light_drawings.pdf'), circuit='', parts=name('Frame/parts.csv'), screws=name('Frame/screws.csv'), sequence=name('Frame/sequence.csv'), steps=len(S), assembly_h='', pieces_made=n['frame'], programs=pr['frame'] or sum(r['machine'] == 'Frame' for r in table('Programs/index.csv'))))  # fmt: skip
            continue
        d, k = f'Machines/{m}/', P.stations() if m == 'N02' else 1
        wires = [name(d + 'schematic.pdf')] if m != 'N02' else [name(d + f'schematic_{x}.pdf') for x in ('A', 'B', 'C', 'D')[: P.stations() // GROUP]]  # fmt: skip
        out.append(dict(place=m, what=P.name.get(m, m), count=k, drawings=name(d + 'drawings.pdf'), light_parts='', circuit=' '.join(wires), parts=name(d + 'parts.csv'), screws=name(d + 'screws.csv'), sequence=name(d + 'sequence.csv'), steps=int(M[m]['steps']), assembly_h=f"{f(M[m]['assembly_h']) * k:g}", pieces_made=n[m], programs=pr[m]))  # fmt: skip
    return out


FLANGE = 'Motor flange'  # the part of Linear/build that only a unit with its motor on the end needs


def motor_at():
    """(axis, item) of a linear unit -> where its motor stands. The bought one comes with a flange for a motor on the end, ours gets its own."""
    return {(r['axis'], r['item']): 'on the end' if r['arrangement'] == 'motor on the end' else 'beside it' for r in table('data/stages.csv') if r['part_number'].startswith('JKK60')}  # fmt: skip


def own_units(B):
    at = motor_at()
    return [dict(axis=r['axis'], place=owner(r['axis'].split('/')[0]), kind={'unit': 'linear unit'}.get(r['kind'], 'ground screw'), size=r['size'], long_mm=r['long_mm'], screw=r['screw'], drawing='Linear/build/drawings.pdf Linear/build/lengths.pdf' if r['kind'] == 'unit' else 'Stages/ball_screws.pdf Stages/own_nuts.pdf', motor=at[r['axis'], r['item']] if r['kind'] == 'unit' else '') for r in B.own]  # fmt: skip


NUT = (
    40,
    40,
    30,
)  # mm of aluminium round the nut of a ground screw that runs in a bracket: Linear/src/choose.py pays for this block


def units_cut(own):
    """Every piece of metal for the linear units and ground screws: Linear/build shows the unit of 300 mm, its table of lengths all others.

    own: rows of own_units. The plastic of the nuts and the small screws are lines of their own on the order."""
    size = {(r['long_mm'], r['lead_mm']): r for r in table('Linear/build/lengths.csv')}
    drawn = next(r for r in size.values() if r['long_mm'] == '300')
    long = {'Base': 'base_mm', 'Way left': 'way_mm', 'Way right': 'way_mm', 'Screw': 'screw_mm'}
    G = C.OrderedDict()

    def add(material, form, t, w, ln, n, cut, dens, who):
        g = G.setdefault((material, form, f(t), f(w), round(f(ln), 1), cut), dict(pieces=0, dens=dens, who=C.Counter()))
        g['pieces'] += n
        g['who'][who] += n

    kg = lambda form, t, w, ln, d: (math.pi / 4 * t * t if form == 'round' else t * w) * ln * d * 1e-6
    for r in own:
        if r['kind'] == 'linear unit':
            s = size[r['long_mm'], r['size'].split(' x ')[1]]
            for p in table('Linear/build/cut_list.csv'):
                if p['material'].startswith('plastic'):
                    continue
                name = p['parts'].split(' + ')[0]
                if name == FLANGE and r['motor'] != 'on the end':
                    continue
                more = f(s[long[name]]) - f(drawn[long[name]]) if name in long else 0
                d = 2.7 if p['material'].startswith('EN AW') else 7.85
                cut = re.sub(r'(finished size [\d.]+ x [\d.]+ x )[\d.]+', lambda m: m[1] + f"{f(s[long[name]]):g}" if name in long else m[0], p['cut'])  # fmt: skip
                add(p['material'], p['form'], p['thickness_or_diameter_mm'], p['width_mm'], f(p['length_mm']) + more, int(p['pieces']), cut, d, f"{p['no']} {name}")  # fmt: skip
        else:
            d = r['size'].split(' x ')[0]
            add('Cf53 induction hardened, ground h6', 'round', d, 0, f(r['long_mm']) + 2, 1, 'cut 2 mm longer with a grinding disc, a saw does not take it. Then ground, not turned', 7.85, f"{r['screw'] or 'screw'} {r['axis']}")  # fmt: skip
            add('EN AW-6082-T6', 'flat', NUT[2], NUT[0], NUT[1], 1, 'sawn to size, 0/+0.5: housing of the nut, Stages/own_nuts.pdf', 2.7, f"nut of {r['axis']}")  # fmt: skip
    out = []
    for (m, form, t, w, ln, cut), g in sorted(G.items()):
        out.append(dict(no=f'UC{len(out) + 1:03d}', material=m, form=form, thickness_or_diameter_mm=say(t), width_mm=say(w) if w else '', length_mm=say(ln), pieces=g['pieces'], kg=round(g['pieces'] * kg(form, t, w, ln, g['dens']), 3), cut=cut, **{'for': '; '.join(f'{n} x {k}' for k, n in g['who'].items())}))  # fmt: skip
    return out


MORE = dict(
    M36P=', vacuum pump',
    M36A=', pump for water, coolant or compressed air',
    M36F=' with fan wheel',
    M36C=', fan for the door of a cabinet with grille and filter mat',
    M36D=', fan and outlet for the narrow end of a cabinet, with grilles and filter mats',
    M36B=', fan 60 mm with filter mat',
    M36H=', fan for the hot air of an oven',
    M20G=' with worm gear',
    M20F=' with the feed roller of the labels',
    M20A=', its hollow shaft stands out at both ends',
)
MOTOR = dict(  # motor of Motors/inputs -> what it is
    M42='step motor 42 mm',
    M42P='flat step motor 42 mm',
    M57='step motor 57 mm',
    M20='magnet motor 20 mm, hollow shaft, with drive board',
    M36='magnet motor 36 mm',
    M60='servo motor 60 mm',
    M60F='fast motor 60 mm, for suction and for the work of the lathe cell',
    M60S='inside of a spindle motor 60 mm',
    M15='actuator 15 x 18 mm: magnet motor M15, screw M2, drive board, end switches',
    M15L='actuator 15 x 18 mm: longer magnet motor M15L, screw M2, drive board, end switches',
)


def own_motors(B):
    """The sheets of a kind are drawn by ownmotors.py. A kind without them has only the table of sizes that the motor cell reads."""
    out = []
    for mk in dict.fromkeys([*B.motors, *B.cell_motors]):
        n = B.motors[mk] + B.cell_motors[mk]
        m = mk.replace('A15', 'M15')
        core = m if m in MOTOR else m[:-1]
        kind = 'gripper with two jaws: motor M15, screw M3, drive board' if mk == 'A15G' else MOTOR[core] + ('' if core == m else MORE.get(m, ' with brake'))  # fmt: skip
        file = next(p for p in ('Motors/inputs/step_motors.csv', 'Motors/inputs/magnet_motors.csv') if core in {r['motor'] for r in table(p)})  # fmt: skip
        sheet = f'Motors/made/{mk}.pdf'
        out.append(
            dict(
                motor=mk,
                pieces=say(n),
                for_the_cells=say(B.cell_motors[mk]) if B.cell_motors[mk] else '',
                kind=kind,
                sizes_of=core,
                drawing=sheet if there(sheet) else file,
            )
        )
    for k, n in B.vents.items():
        out.append(
            dict(
                motor=k,
                pieces=say(n),
                for_the_cells='',
                kind='exhaust filter of a cabinet with grille and filter mat, no motor',
                sizes_of='',
                drawing=f'Motors/made/{k}.pdf',
            )
        )
    return sorted(out, key=lambda r: r['motor'])


WIRE = 'Mill/data/shop.csv'  # Mill/src/shop.py: the outlined parts that no cutter of ours finishes
LEFT = (
    'Mill/data/elsewhere.csv'  # there too: every part that the mill cell leaves, who makes it and how long that takes
)


METAL = re.compile(r'EN AW|S\d|C\d|X\d|\d+Cr')


def bare(name):
    """Brackets and holders carry only their number in parts.csv: J031_C-Board-production_Brake_lift_stage-1 is J031."""
    return re.sub(r'^([JH]\d{3})_.*', r'\1', name)


def wire_shop(P, made):
    """What leaves the workshop for a shop with a wire."""
    M, out = {r['part']: r for r in made}, []
    for r in table(WIRE):
        m = M.get(bare(r['part']))
        if m:
            # a wire cuts with sparks, so the part has to carry current
            plastic = 'wire' in r['what_for_the_shop'] and not METAL.match(m['material'])
            who = 'mill cell and hand' if plastic else 'shop with a wire'
            out.append(dict(part=m['part'], name=r['part'], place=m['place'], pieces=m['pieces'], material=m['material'], cut=m['cut'], block_mm=r['block_mm'], made_by=who, what='plastic, so no wire cuts it. The mill cell cuts it with the E4, then a person squares the inner corners with a chisel, 0.5 mm at a time' if plastic else r['what_for_the_shop'], drawing=m['drawing']))  # fmt: skip
    return sorted(out, key=lambda r: (r['made_by'], r['place'], r['part']))


def flat_blank(cut, cuts):
    """Length x width x thickness of the sheets that a folded or welded part begins with, '' if it begins as one block."""
    L = [cuts[no] for no in (w.partition('*')[0] for w in cut.split()) if no in cuts]
    return ' + '.join(f"{r['length_mm']}x{r['width_mm']}x{r['thickness_or_diameter_mm']}" for r in L) if L and all(r['form'] == 'sheet' for r in L) else ''  # fmt: skip


def used_mill(P, made, cuts):
    """What the used mills make, because the mill cell cannot hold it or does not reach it. A person clamps it there, and its hours are in the plan of the line."""
    M, out = {r['part']: r for r in made}, []
    for r in table(LEFT):
        m = M.get(bare(r['part']))
        if m and r['who'] != 'a shop with a wire':
            many = int(m['pieces']) / int(r['pieces'])
            out.append(dict(part=m['part'], name=r['part'], place=m['place'], pieces=m['pieces'], material=m['material'], cut=m['cut'], block_mm=flat_blank(m['cut'], cuts) or r['blank'].replace(' ', ''), programs=r['source'], made_by=r['who'], held=r['held'], why=r['why'], clampings=round(int(r['clampings']) * many), mill_h=f"{f(r['mill_h']) * many:.2f}", people_h=f"{f(r['people_h']) * many:.2f}", drawing=m['drawing']))  # fmt: skip
    return sorted(out, key=lambda r: (r['made_by'], r['place'], r['part']))


WEAR = {3.0: 4, 4.0: 4, 6.0: 14, 10.0: 8}  # end mills to buy: about 15 h of cutting for each. Assumed
COMMON = (2.5, 3.3, 4.2, 4.5, 5.0, 5.5, 6.5, 6.6, 8.0, 10.0, 11.0, 12.5)  # drills that get a second one


def cutters():
    """Every tool of the programs for the used mills as a shop wants it: quantity, standard, cutting material, flutes and coating."""
    R = []

    def add(number, what, size, n, text, note=''):
        R.append(dict(tool=number, what=what, size=size, quantity=n, specification=text, note=note))

    for r in table('Programs/tools.csv'):
        d, k, long = f(r['dia_mm']), r['kind'], r['length']
        how = '' if long in ('', 'normal') else f', {long}'
        flat = 'flat drill' in k
        if k.endswith('drill'):
            std = 'DIN 338' if not how else 'DIN 340' if long == 'long' else 'DIN 1869'
            over = re.search(r'\d{3}', long)
            text = f"HSS-Co 5 or better, {std}, 118 to 135 degrees, TiAlN or bright for aluminium" + (f', {over[0]} mm long in all at least' if over else '')  # fmt: skip
            add(r['T'], 'drill' + how, f'{d:g} mm', 2 if d in COMMON and not how and not flat else 1, text, 'its point ground flat here, for holes that end flat' if flat else '')  # fmt: skip
        elif k == 'mill':
            add(r['T'], 'end mill', f'{d:g} mm', WEAR[d], 'solid carbide for aluminium, 3 flutes, 45 degrees, polished, without coating, corner sharp, shank h6. Cuts 3 times its diameter deep with a neck')  # fmt: skip
        elif k == 'tap':
            add(r['T'], 'machine tap', f'M{d:g}', 2, 'HSS-E, DIN 371 to M6 and DIN 376 above, 6H, spiral flutes 35 to 45 degrees for blind holes, for aluminium and steel')  # fmt: skip
        elif k == 'spot':
            add(r['T'], 'spot drill', f'{d:g} mm', 2, 'HSS-Co or carbide, 90 degrees')
        elif k == 'countersink':
            add(r['T'], 'countersink', '90 degrees, 6 to 25 mm', 1, 'set of six, HSS, DIN 335 C, three edges')
        elif k == 'reamer':
            add(r['T'], 'machine reamer', f'{d:g} H7', 1, 'HSS-E, DIN 212, spiral flutes, straight shank')
        elif k == 'bore':
            add(r['T'], 'boring head, set to size', f'{d:g} mm', 0, 'see the boring head below')
        else:
            raise ValueError(f'Programs/tools.csv: nobody knows how to buy a {k}')
    if any(r['what'].startswith('boring') for r in R):
        add('', 'fine boring head', '18 to 55 mm', 1, 'reads 0.01 mm on the diameter, BT40, with bars for 18 to 55 mm and ten inserts for aluminium')  # fmt: skip
    add(
        '',
        'cutter with inserts',
        '25 mm',
        3,
        'two inserts APKT 1003, straight shank 25 mm, for facing and for rough work',
    )
    add('', 'inserts APKT 1003', '', 30, 'carbide, polished, for aluminium. Ten more in grade P30 for welded steel')
    return R


def cell_screws():
    """The cap screws of the four cells by size. Their drawings count them, the price plan has one sum for each cell. Pins, nuts, set screws and rivets are parts with a line of their own."""
    R = []
    for c in ('Motors', 'Mill', 'Gauge', 'Lathe'):
        N = C.Counter((f(r['size'][1:]), f(r['long'])) for r in table(f'{c}/data/screws.csv'))
        for (d, long), n in sorted(N.items()):
            R.append(dict(cell=c, screw=f'M{d:g}x{long:g}', standard='ISO 4762 (DIN 912), 8.8, zinc', pieces=n, buy=n + max(2, math.ceil(n / 10))))  # fmt: skip
    return R


def jigs(P):
    """Drill jigs of the study, for the places that work."""
    out = []
    for r in table('Programs/index.csv'):
        if r['machine'] != 'Jigs':
            continue
        m = re.match(r'drill jig for (\S+) (\S+)', r['name'])
        if m and not (m[1] in P.wait):
            out.append(dict(jig=r['part'], for_place=m[1], for_part=m[2], block=r['block'], program=number(r)))  # fmt: skip
    return out


def design(P, B, F):
    away = left_out(F)
    cut, gone = cut_list(P, away)
    bars = frame_cuts(away)
    made = parts(P, cut, bars, away)
    return dict(cut=cut, bars=bars, gone=gone, parts=made, machines=machines(P, made), own_units=own_units(B), units_cut=units_cut(own_units(B)), own_motors=own_motors(B), jigs=jigs(P), wire_shop=wire_shop(P, made), used_mill=used_mill(P, made, {r['no']: r for r in cut}), cutters=cutters(), cell_screws=cell_screws())  # fmt: skip
