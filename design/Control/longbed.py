"""How a load of the long mill is put together from played moves: a person loads both halves of the bed, then one cutter after the other works.

The lists of design/LongMill/data/moves.csv hold every cutter over the largest blank, once for each height of blank. A job takes the lowest of these heights that is
enough, because a long cutter only fits over a low blank, and may only use ways that were played at this height.
Between aluminium and steel stands a step of its own (finding F154): a person cleans both halves, changes trays and chip bin and confirms it. What lay on the bed last
stands in the records of the unit, so neither the list of jobs nor a new start of the program can leave the step out.
Low blanks for short cutters stand on second strips (finding F211). No switch sees these, so a person confirms them too, and the records keep whether they are on.
"""

import math, re
import disc

ANGLE = 22.5  # degrees between two places of the disc
FULL = disc.FULL
OWN = (
    'bed swept',
    'strips looked at',
    'trays looked at',
    'cutters changed',
)  # steps without a move, which no played list has
METALS = dict(alu='aluminium', steel='steel')
WHY = dict(
    end='the programs for the ends of bars are not converted yet (finding F155)',
    pit='the programs for tall bases in the pit are not converted yet (finding F155)',
    vice='it stands in a vice, and nobody has written down where in the vice (finding F155)',
    long='it is longer than the bed and has to be turned end for end: its programs are not split yet (finding F155)',
)


def words(moves):
    """The mill cell and this one do the same with a tool, and say it with other words. From here on they are the words of the mill cell."""
    for r in moves:
        if r['what'] == 'changes hands' and r['act'] == 'gone':
            r['what'] = 'spindle lets go' if ' in the spindle ' in r['piece'] else 'spindle clamps'


def made(name):
    return bool(re.fullmatch(r'bed at \d+ mm', name))


def heights(q):
    return sorted({int(m[1]) for n in q['played'] if (m := re.fullmatch(r'tools \d+ at (\d+) mm', n))})


def name_for(q, high):
    """The list for blanks of this height. None: so high a blank was not played."""
    return next((f'bed at {h} mm' for h in heights(q) if high <= h), None)


def of(q, name):
    """The played lists whose ways this one may use."""
    if not made(name):
        return [name]
    return [n for n in q['played'] if n.startswith('tools ') and n.endswith(name.removeprefix('bed '))] + ['loading']


def params(q, spec, p):
    metal = p['metal']
    other = 'steel' if metal == 'alu' else 'alu'
    was = p.get('was')
    p.update(code=1 if metal == 'alu' else 2, other=2 if metal == 'alu' else 1, new=METALS[metal], old=METALS[other])
    p.update(clean=was != metal, head_rpm=min(p.get('rpm', q['values']['head_rpm']), q['values']['head_rpm']))
    p.setdefault('load', spec['list'])
    p.setdefault('rpm', q['values']['spindle_rpm_min'])
    before = 'Nobody knows what was cut last' if was is None else f'The last work was {METALS[other]}'
    half = 'Take the finished blanks out of the {} half and clamp there what belongs to {}: every place stands in data/bed_clamps.csv of the long mill. Pull at each blank. What is longer than 1.6 m comes in through the hatch: shut it and press the button beside it'
    sweep = f'{before}, and now comes {METALS[metal]}. Take the finished blanks out of the {{}} half. Clean it with the vacuum cleaner for {METALS[other]}: strips, grooves, table, rails and corners. Never use water or compressed air'
    p.setdefault('at front', half.format('front', p['load']))
    p.setdefault('at back', half.format('back', p['load']))
    p.update({'clean front': sweep.format('front'), 'clean back': sweep.format('back') + f'. Then put the four trays and the chip bin for {METALS[metal]} in'})  # fmt: skip
    up = p.setdefault('up', 0)
    on, p['strips'] = p.get('raised'), up
    p['restrip'] = on != up
    if p['restrip']:
        know = 'Nobody knows whether second strips lie on the bed. ' if on is None else ''
        for half in ('front', 'back'):
            p[f'at {half}'] += f'. {know}' + (
                f'Before that screw the second strips of {up:g} mm onto the strips of this half on which blanks of this load lie, with two pins and four screws each'
                if up
                else 'Before that take every second strip off this half, clean below it and look for screws that stand out'
            )
        p['strips sure'] = (
            f'Look once more, at both halves: does every blank of this load lie on second strips of {up:g} mm, and are their screws tight? Then press Done. A blank that lies lower is cut in the wrong place'
            if up
            else 'Look once more, at both halves: is the last second strip off the bed? Then press Done. On such a strip a blank stands too high, and the spindle runs into it'
        )
    p.setdefault('do', p['at front'])
    p['sure'] = (
        f'The next work is {METALS[metal]}. Look once more: are both halves of the bed, the table and the rails free of chips of {METALS[other]}, and are the four trays and the chip bin for {METALS[metal]} in? Then press Done. Two metals in one bin make the chips worthless, and chips of aluminium with those of steel can burn'
    )
    return p


def blocks(q, name):
    """The played moves of one height: how a person loads the bed, each cutter from its place in the disc and back, and the places of the disc."""
    key = 'blocks ' + name
    if key in q:
        return q[key]
    out = dict(load=q['lists']['loading'], front=None, tool={}, place=[], span=None, turns=9e9)
    y = []
    for n in of(q, name):
        if n == 'loading':
            continue
        L = q['lists'][n]
        out['front'] = out['front'] or next(r for r in L if r[2] == 'bridge to the front')
        at = {}
        for r in L:
            new = at | {k[-1]: v for k, v in r[3].items()}
            if r[2] == 'over the tool' and at.get('X') == new['X']:  # from one place of the disc to the next
                out['turns'] = min(out['turns'], at['Y'])
            at = new
        at = [i for i, r in enumerate(L) if r[2] == 'spindle to the disc'] + [len(L)]
        for a, b in zip(at, at[1:]):
            B = [r for r in L[a:b] if r[1] not in ('store', 'load')]
            t = next(r[5] for r in B if r[2] == 'spindle clamps' and r[4] == 'gone').removeprefix('tool ')
            out['tool'].setdefault(t, B)
            y += [r[3][k] for r in B if r[1] == 'mill' for k in r[3] if k.endswith('/Y')]
    unit = out['front'][7]
    out['span'] = min(y), max(
        y
    )  # the bed looks the same from its front to its back: only some cutters were played along all of it
    first = next(B for B in out['tool'].values())
    out['first'] = next(r[3] for r in first if f'{unit}/Disc' in r[3])
    begin = out['first'][f'{unit}/Disc']
    out['place'] = [round((begin - ANGLE * k) % 360.0, 3) for k in range(FULL)]
    q[key] = out
    return out


def lies(name, f, at, block, thick):
    """Where a point of this program comes to on the bed, and how much higher its blank stands than one on the strips.
    at: corner of the blank, how wide it stands across the bed and how long along it. On a pallet of the mill cell comes the corner on the pallet first, then that of the pallet.
    thick: of such a pallet. It lies on the bare strips and has boards of its own under its blanks, as thick as those of the bed.
    """
    import jobs

    mine, _, pallet = at.partition('@')
    if pallet:
        x1, y1, wide, _ = (float(v) for v in pallet.split(','))
        on = jobs.on_pallet(mine, block)
        # its long side lies along the bed, and its zero corner is the one on the right in front
        return (lambda x, y: (lambda u, v: (x1 + wide - v, y1 + u))(*on(x, y))), thick
    x0, y0, a, b = (float(v) for v in mine.split(','))
    if sorted((a, b)) != sorted(round(v, 1) for v in block[:2]):
        raise ValueError(
            f'{name}, {f}: the blank of the program is {block[0]:g} x {block[1]:g} mm, and the list of loads has {a:g} x {b:g}'
        )
    if abs(a - block[0]) > 0.05:
        return (lambda x, y: (x0 + block[1] - y, y0 + x)), 0.0
    return (lambda x, y: (x0 + x, y0 + y)), 0.0


def visit(B, unit, words):
    """The bridge goes to the back, a person works at door 1, the bridge goes to the front, the person works at door 2."""
    out = []
    for r in B['load']:
        if r[1] != 'load':
            continue
        say = words[0] if r[2] == 'door 1 opens' else words[1] if r[2] == 'door 2 opens' else ''
        if r[2].startswith('door 2') and not words[1]:
            continue
        out.append([*r[:8], None, dict(do=say)] if say else list(r[:8]))
    return out


def rows(q, unit, spec, cutting, again, home):
    """One load. cutting, again and home come from jobs.py: the mill cell uses them too."""
    name = spec['list']
    if why := refused(q, spec):
        raise ValueError(why)
    p = params(q, spec, dict(spec['par']))
    B = blocks(q, name)
    look = [0, 'load', 'trays looked at', {}, '', '', '', unit]
    out = []
    life = q['values']['wear_h_steel' if p['metal'] == 'steel' else 'wear_h_soft']
    stand, new, now = disc.fill([p], p.get('disc'), p.get('worn'), life, disc.often(q))[0]
    if new:  # on the same visit in which the bridge stands at the back
        k = 'clean front' if p['clean'] else 'at front'
        p[k] += '. ' + disc.say('LongMill', new, p.get('disc'))
    if p['clean']:
        out += [*visit(B, unit, (p['clean front'], p['clean back'])), [0, 'load', 'bed swept', {}, '', '', '', unit]]
    out += visit(B, unit, (p['at front'], p['at back']))
    if p['restrip']:
        out.append([0, 'load', 'strips looked at', {}, '', '', '', unit])
    out += (
        [[0, 'load', 'cutters changed', {}, '', '', '', unit, None, dict(now=now, fresh=[c for *_, c, f in new if f])]]
        if new
        else []
    )
    out += [look, B['front'][:8]]
    C_, stops = p.get('cutters', ()), int(p.get('stops', 0))
    pause = {math.ceil(len(C_) * (i + 1) / (stops + 1)) for i in range(stops)}
    for k, c in enumerate(C_):
        if k in pause:
            say = f'The chip trays are full. Empty all four into the bin for {METALS[p["metal"]]} and put them back'
            out += [B['front'][:8], *home(q, unit, 'loading'), *visit(B, unit, (say, '')), look, B['front'][:8]]
        T = [[*r[:3], dict(r[3]), *r[4:8]] for r in B['tool'][c]]
        if k == 0 or k in pause:  # from the middle of the beam, as the first cutter of a played list
            i = next(i for i, r in enumerate(T) if f'{unit}/Disc' in r[3])
            T[i][3] = B['first'] | T[i][3]
        turn = f'{unit}/Disc'
        by = B['place'][stand[c] - 1] - next(r[3][turn] for r in T if turn in r[3])
        for r in T:
            if turn in r[3]:
                r[3][turn] = round((r[3][turn] + by) % 360.0, 3)
        at = [i for i, r in enumerate(T) if r[1] == 'mill']
        way, more = cutting(q, p | dict(name=p['load']), c, T[at[0] : at[-1] + 1], unit, B['span'])
        if way:
            T[at[0] + 1 : at[-1] + 1] = [[T[at[0]][0], 'mill', 'cuts', way['to'], '', '', '', unit, way]]
        if p.get('check_again', True) and c != disc.PROBE:
            T = again(T)
            # from the setter the bridge goes to the first place behind it where the disc has turned
            i = max(i for i, r in enumerate(T) if r[2] == 'beside the disc')
            T[i] = [*T[i][:3], T[i][3] | {f'{unit}/Y': B['turns']}, *T[i][4:]]
        out += [[*r, *[None] * (9 - len(r)), more | dict(cutter=c)] for r in T]
    out.append(B['front'][:8])
    return [[i + 1, *r[1:]] for i, r in enumerate(out)] + home(q, unit, 'loading')


def refused(q, spec):
    """'' or why this load cannot run."""
    p, name = spec.get('par', {}), spec['list']
    if p.get('stands', 'bed') in WHY:
        return WHY[p['stands']]
    if int(name.split()[2]) not in heights(q):
        return f'blanks as high as in "{name}" were not played, the highest are {max(heights(q))} mm: the bed is planned anew (finding F211)'
    C_ = p.get('cutters', ())
    if p.get('metal') not in METALS:
        return 'the load does not say its metal'
    if not C_:
        return 'the load names no cutter'
    if len(C_) > FULL:
        return f'the load needs {len(C_)} cutters and the disc holds {FULL}'
    if len(set(C_)) < len(C_):
        return 'the load names a cutter twice'
    have = blocks(q, name)['tool']
    gone = [c for c in C_ if c not in have]
    return (
        f'cutter {gone[0]} is too long for blanks of {name.split()[2]} mm, or the long mill does not have it'
        if gone
        else ''
    )
